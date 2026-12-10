"""The viewer's frames on X11 - the `stream` service of `taslation.capture` (Windows': `capture.wgc`): the window's own
pixels taken each time it draws, as the Damage extension reports it, from the pixmap Composite keeps of it (the window
redirected for it, automatically: the server shows it as ever), so that a viewer is read while other windows lie over
it, as Windows.Graphics.Capture reads it on Windows.

What Windows' module says of its frames holds here, through its classes and its way of keeping and counting them
(`wgc.Frame`, `wgc.Held`, `wgc.crop_box`, the session's frame, count, changes and arrivals, the listeners - one list
for both systems' sessions):

* a frame comes each time the window draws, whether or not its picture changed (a frame of the very bytes of the one
  before is `Frame.same`), at most one in `update_ms` (`set_update_ms`: MIN_UPDATE_MS, FAST_UPDATE_MS while the
  lettering lies over the viewer; a running session takes a new one up at once), the last draw of a burst taken too;
  the session's first frame is the window as it is when it begins;
* a frame is the window's own area with its border, all of its pixmap: `desktop` cuts it to the window's area without
  a drawn shadow (`crop_box` with the window's bounds);
* a window that is unmapped, minimised or hidden with its parent gives none until it is shown and draws again; a frame
  of another size than the window's (resized, the next frame not taken yet) is taken anew at once (`restart`: the
  running session takes one now, its count going on - once for every size, as Windows' is started over);
* a window that is gone ends its session (DestroyNotify); a session that ended is tried again after RETRY_S, as on
  Windows.

One session runs at a time, for the viewer in use (a session for another window closes it; `close` at a change of
viewer and at exit: the module's functions over it are macOS's too, `capture.onesession`), on a daemon thread with a
connection of its own to the X server: it listens for the window's events (its damage, its size, its being mapped or
destroyed) and for its `xlib.Waker` (a frame asked for, a new update interval, Stop), keeps the window redirected while
it runs - the server gives it back when the connection closes - and takes its pixels by XGetImage of its pixmap, under
`xlib.X_LOCK` as every call to Xlib of TASlation's; the image is made the frame after the lock is let go
(`wgc._Session._arrived`: a copy, or the one before's for the very same bytes). Only the latest frame is kept, in
memory; nothing is written to a file, and nothing is sent to the window.

Where the X server has no Composite or no Damage, or there is no X server, `latest` gives None and the desktop goes on
with the window's XGetImage while nothing lies over it; `route` says which is in use (`taslation doctor`)."""

from __future__ import annotations

import atexit
import ctypes
import select
import sys
import threading
import time
from typing import Any

from .. import onesession
from ..frames import (  # noqa: F401 - the names the window's part asks of the stream, the same as Windows'
    ARRIVALS_KEPT,
    CHECK_S,
    FAST_UPDATE_MS,
    JOIN_S,
    MIN_UPDATE_MS,
    RETRY_S,
    START_WAIT_S,
    Frame,
    Held,
    add_change_listener,
    add_listener,
    crop_box,
    remove_change_listener,
    remove_listener,
    same_bytes,
)
from . import xlib

ROUTE = "X11 Composite"
FALLBACK = "XGetImage"  # the desktop's own way to a window's pixels, while nothing lies over it
NEEDED = {"Xcomposite": "Composite", "Xdamage": "Damage"}  # the extensions a session needs, by their names
# the names of the seam (`taslation.capture`) this service's functions are given by, and their names here
PROVIDES = {"stop_capture": "close", "frame_arrived": "arrived", "frame_count": "count", "frames_come": "live",
            "capture_route": "route"}

_update_ms = MIN_UPDATE_MS  # the least time between two frames of a session (`set_update_ms`)


def next_wait(pending: bool, taken_at: float, now: float, update_ms: int, check_s: float = CHECK_S) -> float:
    """How long a session waits for the window's events before it looks again (seconds; 0: take a frame now): a draw
    not taken yet (*pending*) is taken *update_ms* after the last frame was (*taken_at*), at once where that is past;
    else the session looks at its Stop every *check_s*."""
    if not pending:
        return check_s
    return min(check_s, max(0.0, taken_at + update_ms / 1000 - now))


class _Session(onesession.Session):
    """The frames of one window, kept by a daemon thread (see the module); counted on from *seq*, as Windows' are."""

    def __init__(self, hwnd: int, seq: int = 0):
        self._waker = xlib.Waker()  # (what makes the thread look at once: `again`, `wake`, `close`)
        self._now = False  # (a frame asked for now, whatever the update interval: `again`)
        super().__init__(hwnd, None, seq)
        self._thread.name = f"x11-stream-{hwnd:x}"

    def _run(self) -> None:
        try:
            self.error = self._watch()
        except Exception as e:  # noqa: BLE001 - whatever ends it, the session ends and says why
            self.error = str(e) or type(e).__name__
        finally:
            self._waker.close()
        self._ended()

    def _watch(self) -> str:
        """The session (see the module) until it is stopped (""), or why it ended."""
        c = xlib.Connection()
        lib, damage = None, 0
        try:
            with c.use():
                lib = c.extension("Xdamage")
                missing = [NEEDED[name] for name in NEEDED if c.extension(name) is None]
                if missing:
                    return f"the X server has no {' and no '.join(missing)}"
                attrs = c.attributes(self.hwnd)
                if attrs is None:
                    return "the window is gone"
                c.x11.XSelectInput(c.dpy, self.hwnd, xlib.STRUCTURE_NOTIFY)
                if not c.redirect(self.hwnd, keep=1):
                    return "the window cannot be redirected"
                damage = int(lib.XDamageCreate(c.dpy, self.hwnd, xlib.DAMAGE_REPORT_NON_EMPTY) or 0)
                if c.errors() or not damage:
                    return "the window's damage cannot be followed"
                masks, opaque = c.masks(attrs), attrs.depth != 32
                damaged = c.event_bases["Xdamage"] + xlib.DAMAGE_NOTIFY
            return self._follow(c, lib, damage, damaged, masks, opaque)
        finally:
            with c.lock:
                if damage and lib is not None and c.dpy:
                    lib.XDamageDestroy(c.dpy, damage)  # (gone with its window already: an error, noted)
                c.close()

    def _follow(self, c: xlib.Connection, lib: Any, damage: int, damaged: int, masks: tuple[int, int, int],
                opaque: bool) -> str:
        """The window's events taken and its frames with them (see the module), until the session is stopped ("")
        or the window is gone."""
        event = xlib.XEvent()
        fd = int(c.x11.XConnectionNumber(c.dpy))
        pending, taken_at = True, float("-inf")  # (the first frame: the window as it is)
        while not self._stop.is_set():
            with c.lock:
                while c.x11.XPending(c.dpy) > 0:
                    c.x11.XNextEvent(c.dpy, ctypes.byref(event))
                    if event.type == xlib.DESTROY_NOTIFY:
                        return "the window is gone"
                    if event.type in (damaged, xlib.CONFIGURE_NOTIFY, xlib.MAP_NOTIFY):
                        pending = True
            if self._now:
                self._now, pending, taken_at = False, True, float("-inf")
            wait = next_wait(pending, taken_at, time.monotonic(), _update_ms)
            if wait <= 0:
                pending, taken_at = False, time.monotonic()
                self._take(c, lib, damage, masks, opaque)
                continue
            readable = select.select([fd, self._waker], [], [], wait)[0]
            if self._waker in readable:
                self._waker.drain()
        return ""

    def _take(self, c: xlib.Connection, lib: Any, damage: int, masks: tuple[int, int, int], opaque: bool) -> bool:
        """The window's pixels now made its newest frame; whether there were any (none while it is not shown)."""
        with c.lock:
            lib.XDamageSubtract(c.dpy, damage, 0, 0)  # (first: a draw from here on is told anew)
            geometry = c.geometry(self.hwnd)
            if geometry is None:
                c.errors()
                return False
            _x, _y, width, height, border, _depth = geometry
            image = c.window_grab(self.hwnd, (0, 0, width + 2 * border, height + 2 * border))
        if image is None:
            return False
        try:
            self._arrived(xlib.bgra_of(image.contents, masks, opaque))
        finally:
            xlib.free_image(image)
        return True

    def wake(self) -> None:
        """The thread made to look at once (a new update interval, a frame asked for, Stop)."""
        self._waker.poke()

    def again(self) -> None:
        """A frame taken now, whatever the update interval (`restart`); `latest` waits for it as for a session's
        first."""
        with self._changed:
            self._wanted = (time.monotonic(), self._seq)
            self._now = True
        self.wake()


_lock = threading.Lock()
_session: _Session | None = None
_restarted: tuple[int, tuple[int, int]] | None = None  # the window and its size a frame was last asked anew for
_why = ""  # why there can be no session (`route`)


def _available() -> bool:
    """Whether a session can run here: an X server to reach with Composite and Damage; `_why` says why not."""
    global _why
    try:
        c = xlib.shared()
    except xlib.XUnavailable as e:
        _why = str(e)
        return False
    with c.use():
        missing = [NEEDED[name] for name in NEEDED if c.extension(name) is None]
    _why = f"the X server or this computer has no {' and no '.join(missing)}" if missing else ""
    return not missing


# the module's functions over its one session, the same as macOS's (`capture.onesession`): each finds `_Session`,
# `_available`, `_why`, `_lock`, `_session`, `_restarted` and `_update_ms` here, at each call
_one = onesession.OneSession(sys.modules[__name__])
_session_for, latest, restart, fitted, close = _one.session_for, _one.latest, _one.restart, _one.fitted, _one.close
count, same_count, changed_at, arrived, live = _one.count, _one.same_count, _one.changed_at, _one.arrived, _one.live
peek, secure, last_change, route = _one.peek, _one.secure, _one.last_change, _one.route
set_update_ms, update_ms = _one.set_update_ms, _one.update_ms

atexit.register(close, wait=True)
