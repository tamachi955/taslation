"""The viewer's frames in a Wayland session - the `stream` service of `taslation.capture` there (Windows':
`capture.wgc`; X11's: `capture.x11.stream`): the window the person shared through the ScreenCast portal (`portal`),
its PipeWire stream read through GStreamer's libraries (`gst`) as the compositor sends a frame - each time the window
draws, none while it is still -, on the sessions' common ground (`capture.onesession`, `capture.frames`: a frame of
the very bytes of the one before is `Frame.same`, the counts, the arrivals, the listeners).

* There is one window to read, the one shared (`SHARED_WINDOW`): a Wayland program sees no other program's windows.
  A session's thread asks the portal for it the first time (the person chooses it in the desktop's dialog; a kept
  restore token may spare it) and keeps the share open across sessions - a session closed at a change of viewer and
  started again reads the same share, no dialog -; `close_share` ends it, at exit too.
* A frame comes as the compositor sends one, at most one in `update_ms` (`set_update_ms`: the appsink keeps the newest
  alone, so the last draw of a burst is taken too); `again` waits for the next one as for a first.
* What ends sharing - the person stopping it in the desktop's own way, the window gone (the portal's Session.Closed) -
  ends the session and leaves the state STOPPED; the person declining the dialog leaves DECLINED; a portal without a
  window source, or none, REFUSED (`sharing`). In those states no session is started and no dialog shown again until
  the person asks for it (`share_again`). A session that ended for another reason (the stream's pipeline) is started
  again after RETRY_S on the share still open.
* Only the latest frame is kept, in memory; nothing is written to a file, and nothing is sent to the window.

Where GStreamer's libraries or its PipeWire source are missing, `latest` gives None and `route` says what is missing
(`taslation doctor`). *SOURCE* makes the share's source - the portal's (`portal.ScreenCast`, the token in the state
folder); a runner's test puts a stand-in of its own there, never the program."""

from __future__ import annotations

import atexit
import sys
import threading
import time
from typing import Any, Callable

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
from . import gst, portal

ROUTE = "the ScreenCast portal (PipeWire, through GStreamer)"
FALLBACK = "no frames"  # (a Wayland program has no other way to another program's pixels)
# the names of the seam (`taslation.capture`) this service's functions are given by, and their names here
PROVIDES = {"stop_capture": "close", "frame_arrived": "arrived", "frame_count": "count", "frames_come": "live",
            "capture_route": "route"}
# the one window a Wayland session reads: the one the person shared (`desktop`) - a number no X window has (X's
# are of 29 bits), so that TASlation's own windows under XWayland are never taken for it
SHARED_WINDOW = 1 << 30
# the share's states (`sharing`)
IDLE, ASKING, SHARING, STOPPED, DECLINED, REFUSED = "", "asking", "sharing", "stopped", "declined", "refused"
WAITING = (STOPPED, DECLINED, REFUSED)  # (no session started, no dialog shown, until `share_again`)
# how long a stream that ended is given for its share's end to be told too: the person stopping the share ends the
# stream as well, and the portal's Closed may come a moment after the pipeline's end
CLOSED_WAIT_S = 0.5

_update_ms = MIN_UPDATE_MS  # the least time between two frames of a session (`set_update_ms`)


def _state_dir() -> Any:
    from ...config import default_state_dir  # (late: the window's part reads no setting at its import)

    return default_state_dir()


def portal_source() -> portal.ScreenCast:
    """The share's source of the program: the portal, the restore token kept in the state folder."""
    return portal.ScreenCast(_state_dir())


SOURCE: Callable[[], Any] = portal_source

_share_lock = threading.Lock()
_source: Any = None  # the share's source in use (`SOURCE`'s): a session's thread's, one at a time
_fresh = False  # the next session drops the source before (`share_again`)
_state, _state_why = IDLE, ""  # (`sharing`)
_shared: portal.Shared | None = None  # what the portal told of the share in use (`shared`)
_format = ""  # the pixel format the compositor sends (`source_format`)


def _set_state(state: str, why: str = "") -> None:
    global _state, _state_why
    with _share_lock:
        _state, _state_why = state, why


def sharing() -> tuple[str, str]:
    """The share's state (IDLE, ASKING, SHARING, STOPPED, DECLINED, REFUSED: see the module) and, for REFUSED, why
    (`portal.Refused.why`)."""
    with _share_lock:
        return _state, _state_why


def source_format() -> str:
    """The pixel format the compositor sends the shared window's frames in ("BGRx", "BGRA", ...: `gst.Pipeline.
    source_format`), as the newest session negotiated it; "" before its first frame. A format with an alpha carries
    what a window stream leaves out of the window as clear (`desktop.full_screen_output`)."""
    return _format


def shared() -> portal.Shared | None:
    """What the portal told of the share in use - the stream's size and place where it tells them -; None for none."""
    with _share_lock:
        return _shared if _state == SHARING else None


def share_again() -> None:
    """(the person's asking) A new share: the one before dropped by the next session's thread, which asks the portal
    again - the dialog, or none where a kept token is taken -, whatever ended the one before."""
    global _fresh, _restarted
    with _share_lock:
        _fresh = True
    _set_state(IDLE)
    with _lock:
        _restarted = None
        session = _session
    if session is not None and session.ended:  # (the next look starts one at once: no RETRY_S to wait for)
        session.ended_at = float("-inf")


def forget_share() -> bool:
    """The kept restore token dropped (`portal.forget_token`): the next share asks the person in the dialog."""
    return portal.forget_token(_state_dir())


def _take_source() -> Any:
    """(a session's thread) The share's source to use: the one in use, or a new one (`SOURCE`)."""
    global _source, _fresh
    with _share_lock:
        old, fresh = _source, _fresh
        _fresh = False
    if fresh and old is not None:
        old.close()
        old = None
    if old is None:
        old = SOURCE()
    with _share_lock:
        _source = old
    return old


def close_share() -> None:
    """The share ended and let go (the portal's session closed): at exit, after the session's thread has ended."""
    global _source, _shared
    with _share_lock:
        source, _source, _shared = _source, None, None
    if source is not None:
        source.close()


class _Session(onesession.Session):
    """The frames of the shared window, kept by a daemon thread (see the module); counted on from *seq*."""

    def __init__(self, hwnd: int, seq: int = 0):
        self._poke = threading.Event()  # (what makes the thread look at once: `again`, `wake`, `close`)
        self._now = False  # (a frame asked for now: `again`)
        super().__init__(hwnd, None, seq)
        self._thread.name = "wayland-stream"

    def _run(self) -> None:
        try:
            self.error = self._watch()
        except Exception as e:  # noqa: BLE001 - whatever ends it, the session ends and says why
            self.error = str(e) or type(e).__name__
        self._ended()

    def _watch(self) -> str:
        """The session (see the module) until it is stopped (""), or why it ended."""
        global _shared, _format
        source = _take_source()
        if not (source.shared is not None and not source.closed()):
            _set_state(ASKING)
        try:
            got = source.start(stop=self._stop.is_set)
        except portal.Refused as e:
            if self._stop.is_set():
                _set_state(IDLE)
                return ""
            _set_state(DECLINED if e.why == portal.DECLINED else REFUSED, e.why)
            return f"no window shared ({e})"
        with _share_lock:
            _shared = got
        _set_state(SHARING)
        _format = ""
        try:
            pipeline = gst.Pipeline(got.node, got.fd)
        except gst.GstUnavailable as e:
            return str(e)
        try:
            return self._follow(pipeline, source)
        finally:
            pipeline.close()

    def _follow(self, pipeline: gst.Pipeline, source: Any) -> str:
        """The stream's frames taken (see the module) until the session is stopped (""), the share ends or the
        pipeline does."""
        global _format
        taken_at, checked_at = float("-inf"), time.monotonic()
        while not self._stop.is_set():
            if self._now:
                self._now, taken_at = False, float("-inf")
            now = time.monotonic()
            wait = taken_at + _update_ms / 1000 - now
            if wait > 0:
                self._poke.wait(min(wait, CHECK_S))
                self._poke.clear()
                continue
            if pipeline.pull(CHECK_S, self._arrived):
                taken_at = time.monotonic()
                if not _format:  # (negotiated once the first frame came: `source_format`)
                    _format = getattr(pipeline, "source_format", lambda: "")() or ""
            if time.monotonic() - checked_at >= CHECK_S:
                checked_at = time.monotonic()
                why = pipeline.ended()
                if source.closed() or (why and _closed_soon(source)):
                    _set_state(STOPPED)
                    return "the window is no longer shared"
                if why:
                    return why
        return ""

    def wake(self) -> None:
        """The thread made to look at once (a new update interval, a frame asked for, Stop)."""
        self._poke.set()

    def again(self) -> None:
        """The next frame taken as soon as it comes, whatever the update interval (`restart`); `latest` waits for it
        as for a session's first."""
        with self._changed:
            self._wanted = (time.monotonic(), self._seq)
            self._now = True
        self.wake()


def _closed_soon(source: Any) -> bool:
    """Whether the share's end is told within CLOSED_WAIT_S."""
    end = time.monotonic() + CLOSED_WAIT_S
    while not source.closed():
        if time.monotonic() >= end:
            return False
        time.sleep(0.05)
    return True


_lock = threading.Lock()
_session: _Session | None = None
_restarted: tuple[int, tuple[int, int]] | None = None  # the window and its size a frame was last asked anew for
_why = ""  # why there can be no session (`route`)


def _available() -> bool:
    """Whether a session can run now: the share not stopped, declined or refused (`sharing`), and GStreamer with its
    PipeWire source on the system; `_why` says why not."""
    global _why
    state, why = sharing()
    if state in WAITING:
        _why = {STOPPED: "the window is no longer shared", DECLINED: "the person did not share a window"}.get(
            state, f"no window can be shared ({why})")
        return False
    lacking = gst.missing()
    elements = [name for name in lacking if name in gst.ELEMENTS]
    _why = (f"GStreamer's {', '.join(elements)} missing" if elements else lacking[0]) if lacking else ""
    return not lacking


# the module's functions over its one session, the same as X11's and macOS's (`capture.onesession`)
_one = onesession.OneSession(sys.modules[__name__])
_session_for, latest, restart, fitted, close = _one.session_for, _one.latest, _one.restart, _one.fitted, _one.close
count, same_count, changed_at, arrived, live = _one.count, _one.same_count, _one.changed_at, _one.arrived, _one.live
peek, secure, last_change, route = _one.peek, _one.secure, _one.last_change, _one.route
set_update_ms, update_ms = _one.set_update_ms, _one.update_ms


def _shutdown() -> None:
    close(wait=True)
    close_share()


atexit.register(_shutdown)
