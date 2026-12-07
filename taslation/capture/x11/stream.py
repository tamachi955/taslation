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
viewer and at exit), on a daemon thread with a connection of its own to the X server: it listens for the window's
events (its damage, its size, its being mapped or destroyed), keeps it redirected while it runs - the server gives it
back when the connection closes - and takes its pixels by XGetImage of its pixmap, under `xlib.X_LOCK` as every call
to Xlib of TASlation's; the image is made the frame after the lock is let go (`wgc._Session._arrived`: a copy, or the
one before's for the very same bytes). Only the latest frame is kept, in memory; nothing is written to a file, and
nothing is sent to the window.

Where the X server has no Composite or no Damage, or there is no X server, `latest` gives None and the desktop goes on
with the window's XGetImage while nothing lies over it; `route` says which is in use (`taslation doctor`)."""

from __future__ import annotations

import atexit
import ctypes
import os
import select
import threading
import time
from typing import Any

from .. import wgc
from ..wgc import (  # noqa: F401 - the names the window's part asks of the stream, the same as Windows'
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


class _Session(wgc._Session):
    """The frames of one window, kept by a daemon thread (see the module); counted on from *seq*, as Windows' are."""

    def __init__(self, hwnd: int, seq: int = 0):
        self._wake_r, self._wake_w = os.pipe()  # (what makes the thread look at once: `again`, `wake`, `close`)
        os.set_blocking(self._wake_w, False)
        self._pipe_lock = threading.Lock()
        self._now = False  # (a frame asked for now, whatever the update interval: `again`)
        self._wanted: tuple[float, int] | None = None  # (when the last frame asked for was, and the count then)
        super().__init__(hwnd, None, seq)
        self._thread.name = f"x11-stream-{hwnd:x}"

    def _run(self) -> None:
        try:
            self.error = self._watch()
        except Exception as e:  # noqa: BLE001 - whatever ends it, the session ends and says why
            self.error = str(e) or type(e).__name__
        finally:
            with self._pipe_lock:
                os.close(self._wake_r)
                os.close(self._wake_w)
                self._wake_r = self._wake_w = -1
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
            readable = select.select([fd, self._wake_r], [], [], wait)[0]
            if self._wake_r in readable:
                try:
                    os.read(self._wake_r, 4096)
                except OSError:
                    pass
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
        with self._pipe_lock:
            if self._wake_w >= 0:
                try:
                    os.write(self._wake_w, b"!")
                except OSError:  # (woken many times over already: the pipe is full)
                    pass

    def again(self) -> None:
        """A frame taken now, whatever the update interval (`restart`); `latest` waits for it as for a session's
        first."""
        with self._changed:
            self._wanted = (time.monotonic(), self._seq)
            self._now = True
        self.wake()

    def latest(self, timeout: float) -> Frame | None:
        """The newest frame; the one asked for (the session's first, or `again`'s) not come yet: waited for until
        *timeout* after it was asked for (never again later: an unchanged window gives none, and every look would
        wait)."""
        with self._changed:
            since, after = self._wanted if self._wanted is not None else (self.started, self._first - 1)
            left = since + timeout - time.monotonic()
            if left > 0 and self._seq <= after and not self.ended:
                self._changed.wait_for(lambda: self._seq > after or self.ended, left)
            return self._frame

    def close(self, wait: bool = False) -> None:
        self._stop.set()
        self.wake()
        if wait:
            self._thread.join(JOIN_S)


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


def _session_for(hwnd: int) -> _Session | None:
    """`wgc._session_for` here: the running session of *hwnd*, started when needed (any other window's closes); None
    when there can be none, or the last one ended less than RETRY_S ago; a session of the same window started again
    goes on from the count of the one that ended."""
    global _session
    with _lock:
        session = _session
        seq = 0
        if session is not None and session.hwnd == hwnd:
            if session.ended_at is None:
                return session
            if time.monotonic() - session.ended_at < RETRY_S:
                return None
            seq = session.seq
        if session is not None:
            session.close()
            _session = None
        if not _available():
            return None
        _session = _Session(hwnd, seq)
        return _session


def latest(hwnd: int, timeout: float = START_WAIT_S) -> Frame | None:
    """The newest frame of the window *hwnd*, however old (a frame comes only when the window draws). A session is
    started when there is none; it is given until *timeout* after its start to take its first frame. None: no frame to
    be had (the desktop goes on with the window's XGetImage)."""
    session = _session_for(hwnd)
    return session.latest(timeout) if session is not None else None


def restart(hwnd: int, size: tuple[int, int]) -> bool:
    """A frame of the window *hwnd* asked of its running session now (its frame there is not of its size *size*,
    width and height of its bounds: resized, the next frame not taken yet), its count going on; `latest` waits for
    it. Once for every size, as Windows' `wgc.restart`. Whether it was asked for."""
    global _restarted
    with _lock:
        session = _session
        if session is None or session.hwnd != hwnd or session.ended or _restarted == (hwnd, tuple(size)):
            return False
        _restarted = (hwnd, (int(size[0]), int(size[1])))
    session.again()
    return True


def fitted(hwnd: int, size: tuple[int, int]) -> None:
    """A frame of the window *hwnd* fitted its size *size*: a size a frame was asked anew for that is another one may
    be asked for again (`restart`), as Windows' `wgc.fitted`."""
    global _restarted
    with _lock:
        if _restarted is not None and _restarted[0] == hwnd and _restarted[1] != tuple(size):
            _restarted = None


def _running(hwnd: int, with_frame: bool = False) -> _Session | None:
    session = _session  # (read once: the module's lock is not needed for a reference)
    if session is None or session.hwnd != hwnd or session.ended or (with_frame and not session.has_frame):
        return None
    return session


def count(hwnd: int) -> int | None:
    """As `wgc.count`: how many frames the session of the window *hwnd* has taken so far, in memory; None when no
    session of it runs that has taken a frame."""
    session = _running(hwnd, with_frame=True)
    return session.seq if session is not None else None


def same_count(hwnd: int) -> int | None:
    """As `wgc.same_count`: how many of them held the very bytes of the frame before; None as `count`."""
    session = _running(hwnd, with_frame=True)
    return session.same if session is not None else None


def changed_at(hwnd: int) -> float | None:
    """As `wgc.changed_at`: when the newest frame of bytes of its own came; None for none but the first, or no
    session."""
    session = _running(hwnd)
    return session.changed_at if session is not None else None


def arrived(hwnd: int, seq: int) -> float | None:
    """As `wgc.arrived`: when the frame *seq* of the running session of the window *hwnd* came, in memory."""
    session = _running(hwnd)
    return session.arrived(int(seq)) if session is not None else None


def live(hwnd: int) -> bool:
    """Whether a session of the window *hwnd* runs and has taken a frame."""
    return _running(hwnd, with_frame=True) is not None


def close(hwnd: int | None = None, wait: bool = False) -> None:
    """End the session of the window *hwnd*, or the one there is. *wait*: until its thread has ended it."""
    global _session
    with _lock:
        session = _session
        if session is None or (hwnd is not None and session.hwnd != hwnd):
            return
        _session = None
    session.close(wait)


def peek(hwnd: int) -> Frame | None:
    """The newest frame of the running session of the window *hwnd*, if there is one; nothing started or waited for."""
    session = _running(hwnd)
    return session.peek() if session is not None else None


def secure(hwnd: int) -> Held | None:
    """As `wgc.secure`: the newest frame of the running session of the window *hwnd* by reference, with when it came
    and the newest change; None when no session of it runs or it has taken no frame."""
    session = _running(hwnd)
    return session.secure() if session is not None else None


def last_change(hwnd: int) -> tuple[int, float | None] | None:
    """As `wgc.last_change`: the count of the newest frame of bytes of its own and when it came; None as `count`."""
    session = _running(hwnd, with_frame=True)
    if session is None:
        return None
    with session._changed:
        return session.change_seq, session.change_at


def set_update_ms(ms: int) -> bool:
    """The least time between two frames of a session from now on (MIN_UPDATE_MS; FAST_UPDATE_MS while the lettering
    lies over the viewer); a running session takes it up at once, as it is (no session is started over for it here,
    so False: whether one was)."""
    global _update_ms
    ms = max(1, int(ms))
    with _lock:
        if ms == _update_ms:
            return False
        _update_ms = ms
        session = _session
    if session is not None:
        session.wake()
    return False


def update_ms() -> int:
    return _update_ms


def route() -> str:
    """Which way to a window's pixels is in use, for `taslation doctor`: ROUTE, or XGetImage and why."""
    with _lock:
        ok = _available()
    return ROUTE if ok else f"{FALLBACK} ({_why})"


atexit.register(close, wait=True)
