"""The viewer's frames through Windows.Graphics.Capture (the `windows-capture` package; a native extension, no network).

What the compositor holds of a window is taken as it changes, so a viewer is read while it lies fully behind other
windows, which `PrintWindow` could not do for a Chromium page even in front. Measured (docs/OFFLINE_VERIFICATION.md):

* a frame comes only when the window presents its picture anew: an unchanged window gives one frame and then none, so
  the latest frame is the window as it is now, however old it is. A window that draws its picture again unchanged
  gives a frame each time, of the very bytes of the one before (`Frame.same`): a page's canvas drawn again at every
  animation frame gave 60 a second, a window painting the same pixels on a timer 38 (`tools/still_frames.py`, the
  pointer, the cursor option, the update interval but for its limit, the dirty region mode and layered windows over it
  changing nothing; an owner's viewer standing still gave some 43 a second), so the frame count is the window's
  presents, not its changes (`same_count`, `changed_at`);
* frames hold the window's own title bar and borders: they are the size of the DWM extended frame bounds (`crop_box`
  takes the client area out of them);
* a window that is resized may give no frame of its new size until it draws again: the package makes its frames anew
  at the new size and drops the one that showed it, and a browser drawing a still page gave none for 1.1-1.25 s; a new
  session's first frame is the window as it is, 48-61 ms after its start (a browser, measured), so a frame of another
  size than the window's starts the session over (`restart`), once for every size - and once more for a size it had
  before, once a frame has fitted another size meanwhile (`fitted`: a window restored from maximised to the size it was
  given before);
* the package takes a window by handle, so windows that share a title do not matter, and a title that changes page by
  page does not touch a session.

One session runs at a time, for the viewer in use (a session for another window closes it; `close` at a change of
viewer and at exit). Only the latest frame is kept, in memory, with the moments its last ARRIVALS_KEPT frames came
(`arrived`: a number each, no pixel); nothing here writes a file. The session is kept by a daemon thread of its own,
the only one to call the package's control object; the package runs the capture on its thread and calls
`on_frame_arrived` there, which only copies the frame - or, for a frame of the very bytes of the one before
(`same_bytes`: one memcmp, cheaper than the copy), keeps that one's copy. Listeners are told of each frame there
(`add_listener`), or of each frame of bytes of its own alone (`add_change_listener`: what the following of the page
turns wakes on, `ui.turnfollow`); the newest frame may be taken by reference (`secure`: what a turn key secures as the
page it leaves, on the thread of the low-level hooks, `turnkeys`), its array never written to.

When the package is missing or will not load, or a session fails, `latest` gives None and the caller goes on with
`PrintWindow`; `route` says which one is in use (`taslation doctor`). A session that fails is tried again after
RETRY_S: a session that ended while its window lives (a graphics driver reset) comes back.
"""

from __future__ import annotations

import atexit
import ctypes
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
from PIL import Image

ROUTE = "Windows.Graphics.Capture"
MIN_BUILD = 18362  # Windows 10 1903, the first with capture of a window by handle
START_WAIT_S = 0.6  # how long a new session is waited for: its first frame took 281 ms on the test machine
RETRY_S = 5.0  # a session that ended is started again this long later at the earliest
CHECK_S = 0.25  # how often the session's thread looks at Stop and at whether the capture still runs
JOIN_S = 1.0  # at exit, how long the session's thread is given to end the capture
SIZE_SLACK = 1  # a frame this many pixels off the window's bounds is the window's (rounding at fractional scaling)
MIN_UPDATE_MS = 50  # the system sends at most one frame in so many ms, the last one of a change included
FAST_UPDATE_MS = 16  # ... while TASlation's lettering lies over the viewer (see-through mode: `set_update_ms`)
# The moments the session's last so many frames came are kept (`arrived`): the window's look that finds a new frame
# since the one it knew tells a page job until when that one was still the latest (`ui.live._frame_left`), and the look
# that captured the job's frame when that one came (`ui.live._came`: how long the viewer held it is counted from then);
# a turn's animation draws some 60 frames a second, and the look comes FRAME_STEP_MS after the one before as a rule, a
# few hundred ms at worst while the window works out a frame
ARRIVALS_KEPT = 64
# What a session asks for, best first: an older system refuses the first ones, and the capture then runs with the
# border the system draws round a captured window rather than not at all.
OPTIONS: tuple[dict[str, Any], ...] = ({"draw_border": False, "minimum_update_interval": MIN_UPDATE_MS},
                                       {"draw_border": False}, {})
_update_ms = MIN_UPDATE_MS  # what the sessions started from now on ask for (`set_update_ms`)

Box = tuple[int, int, int, int]  # left, top, right, bottom


@dataclass(frozen=True)
class Frame:
    """One frame of the window: *bgra* (height, width, 4), a copy of its own - the one before's array where *same*
    (the window drew again what it showed: the very bytes of the frame before) -; *seq* counts the session's frames;
    *change* is the count of the newest frame of bytes of its own up to this one (this one's, or for a frame of the
    very bytes of the one before, that of the frame whose bytes it repeats): two frames of one *change* hold the very
    same picture. Its array is never written to: a frame may be held by reference (`secure`)."""

    bgra: np.ndarray
    seq: int
    same: bool = False
    change: int = 0

    @property
    def size(self) -> tuple[int, int]:
        return self.bgra.shape[1], self.bgra.shape[0]

    def image(self, box: Box | None = None) -> Image.Image:
        """The frame, or the part of it in *box* (`crop_box`), as an RGB image."""
        left, top, right, bottom = box if box is not None else (0, 0, *self.size)
        return Image.fromarray(np.ascontiguousarray(self.bgra[top:bottom, left:right, 2::-1]))


@dataclass(frozen=True)
class Held:
    """The newest frame of a session as `secure` took it, by reference (nothing copied): the frame, when it came
    (`time.monotonic`; None for none known), the count of the newest frame of bytes of its own (*change*: the frame's
    own `Frame.change`) and when that one came (*change_at*: the session's first frame counts, when it is the newest
    of bytes of its own)."""

    frame: Frame
    at: float | None
    change: int
    change_at: float | None

    @property
    def nbytes(self) -> int:
        """What holding the frame keeps in memory (its pixels)."""
        return int(self.frame.bgra.nbytes)


def crop_box(size: tuple[int, int], bounds: Box, client: tuple[int, int, int, int] | None = None) -> Box | None:
    """Where the client area lies in a frame of *size* (width, height) of a window with the extended frame bounds
    *bounds* (screen pixels, which is what a frame shows: without the invisible resize borders), *client* being
    (x, y, width, height) on the screen; the whole frame when *client* is None. None when the frame is not of this
    window's size (a resize on its way) or holds nothing of the client area. Only what lies inside the bounds is
    taken."""
    width, height = size
    if abs(width - (bounds[2] - bounds[0])) > SIZE_SLACK or abs(height - (bounds[3] - bounds[1])) > SIZE_SLACK:
        return None
    if client is None:
        return (0, 0, width, height) if width > 0 and height > 0 else None
    x, y, w, h = client
    left, top = x - bounds[0], y - bounds[1]
    box = max(0, left), max(0, top), min(width, left + w), min(height, top + h)
    return box if box[0] < box[2] and box[1] < box[3] else None


if sys.platform == "win32":
    try:  # (`same_bytes`: the C library's memcmp, called without the GIL)
        _memcmp: Any = ctypes.CDLL("msvcrt").memcmp
        _memcmp.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
        _memcmp.restype = ctypes.c_int
    except (OSError, AttributeError):  # pragma: no cover - numpy compares instead
        _memcmp = None
else:
    _memcmp = None


def same_bytes(held: np.ndarray, buffer: np.ndarray) -> bool:
    """Whether *buffer* (the package's frame: its rows may lie a pitch apart wider than a row) holds the very bytes of
    *held* (a frame's own copy), both of one shape and type: one memcmp where both are C-contiguous, one a row where the
    rows lie apart, numpy elsewhere - 1.1 ms for a frame of 1920 x 1032 and 1.6 ms for one of 1906 x 1009 whose rows lie
    apart, where their copy took 1.9 and 2.1 ms (measured on the owner's machine); a frame that differs ends at its
    first row that does."""
    if held.shape != buffer.shape or held.dtype != buffer.dtype:
        return False
    if held is buffer:
        return True
    if _memcmp is None or not held.flags.c_contiguous or held.ndim != 3 or buffer.strides[1:] != held.strides[1:]:
        return bool(np.array_equal(held, buffer))
    if buffer.flags.c_contiguous:
        return int(_memcmp(held.ctypes.data, buffer.ctypes.data, held.nbytes)) == 0
    a, b, row, step = held.ctypes.data, buffer.ctypes.data, held.strides[0], buffer.strides[0]
    for i in range(held.shape[0]):
        if _memcmp(a + i * row, b + i * step, row):
            return False
    return True


class _Session:
    """The capture of one window, kept by a daemon thread (see the module's notes); its frames are counted on from
    *seq* (a session started over goes on from the count of the one before)."""

    def __init__(self, hwnd: int, api: Any, seq: int = 0):
        self.hwnd = hwnd
        self.started = time.monotonic()
        self.ended_at: float | None = None
        self.error = ""
        self._api = api
        self._changed = threading.Condition()
        self._frame: Frame | None = None
        self._seq = seq
        self._first = seq + 1  # (its first frame: the window as it is as the session begins, no change of it)
        self._arrivals: deque[tuple[int, float]] = deque(maxlen=ARRIVALS_KEPT)  # (frame count, when it came)
        self.same = 0  # its frames of the very bytes of the frame before (`Frame.same`)
        self.changed_at: float | None = None  # when its newest frame of bytes of its own came (None: its first)
        # (the count of its newest frame of bytes of its own and when it came, its first frame counted: `secure`,
        # `last_change` - what the following of the turns waits for, `ui.turnfollow`)
        self.change_seq = 0
        self.change_at: float | None = None
        self._frame_at: float | None = None  # (when its newest frame came)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name=f"wgc-{hwnd:x}", daemon=True)
        self._thread.start()

    @property
    def ended(self) -> bool:
        return self.ended_at is not None

    @property
    def seq(self) -> int:
        return self._seq

    @property
    def has_frame(self) -> bool:
        return self._frame is not None

    def _run(self) -> None:
        for options in _options():
            try:
                self._capture(options)
                self.error = ""
                break
            except Exception as e:  # whatever the package raises (it has no error classes of its own)
                self.error = str(e)
                if self.has_frame or self._stop.is_set():
                    break
        self._ended()

    def _capture(self, options: dict[str, Any]) -> None:
        session = self

        def on_frame_arrived(frame: Any, _control: Any) -> None:
            session._arrived(frame.frame_buffer)

        def on_closed() -> None:
            session._ended()

        capture = self._api(cursor_capture=False, window_hwnd=self.hwnd, **options)
        capture.event(on_frame_arrived)
        capture.event(on_closed)
        control = capture.start_free_threaded()
        while not self._stop.wait(CHECK_S):
            if control.is_finished():
                control.wait()  # (raises what ended it)
                return
        control.stop()

    def _arrived(self, buffer: np.ndarray) -> None:
        held = self._frame  # (set on this thread alone)
        same = held is not None and same_bytes(held.bgra, buffer)
        # the package's buffer lives for this call only; the very bytes of the frame before keep that one's copy
        frame = held.bgra if same and held is not None else np.array(buffer, copy=True)
        with self._changed:
            # (the last moment the count said the frame before: what a look at the count just then would have found)
            at = time.monotonic()
            self._seq += 1
            seq = self._seq
            change = held.change if same and held is not None else seq
            self._frame = Frame(frame, seq, same, change)
            self._frame_at = at
            self._arrivals.append((seq, at))
            if same:
                self.same += 1
            else:
                self.change_seq, self.change_at = seq, at
                if held is not None:
                    self.changed_at = at
            self._changed.notify_all()
        for listener in tuple(_listeners) + (() if same else tuple(_change_listeners)):
            try:  # (told on the capture's own thread: a listener only takes a note)
                listener(self.hwnd, seq)
            except Exception:  # noqa: BLE001 - a listener's fault never stops the capture
                pass

    def peek(self) -> Frame | None:
        with self._changed:
            return self._frame

    def secure(self) -> Held | None:
        """The newest frame by reference with when it came and the newest change (`Held`); None before the first."""
        with self._changed:
            frame = self._frame
            if frame is None:
                return None
            return Held(frame, self._frame_at, self.change_seq, self.change_at)

    def arrived(self, seq: int) -> float | None:
        """When the frame *seq* came (`time.monotonic`: the moment the count went on to it), None when it is not one
        of the last ARRIVALS_KEPT or is the session's first."""
        if seq <= self._first:
            return None
        with self._changed:
            for got, at in reversed(self._arrivals):
                if got == seq:
                    return at
                if got < seq:
                    break
        return None

    def _ended(self) -> None:
        with self._changed:
            if self.ended_at is None:
                self.ended_at = time.monotonic()
            self._changed.notify_all()

    def latest(self, timeout: float) -> Frame | None:
        """The newest frame; none yet: waits for the first until *timeout* after the session's start (never again
        later: an unchanged minimised window gives none, and every look would wait)."""
        with self._changed:
            left = self.started + timeout - time.monotonic()
            if self._frame is None and left > 0:
                self._changed.wait_for(lambda: self._frame is not None or self.ended, left)
            return self._frame

    def close(self, wait: bool = False) -> None:
        self._stop.set()
        if wait:
            self._thread.join(JOIN_S)


def _options() -> tuple[dict[str, Any], ...]:
    """OPTIONS with the update interval asked for now (`set_update_ms`)."""
    if _update_ms == MIN_UPDATE_MS:
        return OPTIONS
    return ({**OPTIONS[0], "minimum_update_interval": _update_ms}, *OPTIONS[1:])


_lock = threading.Lock()
_session: _Session | None = None
_listeners: list[Callable[[int, int], None]] = []  # told of every frame: (window, its frame count)
_change_listeners: list[Callable[[int, int], None]] = []  # ... of every frame of bytes of its own (`Frame.same` False)
_restarted: tuple[int, tuple[int, int]] | None = None  # the window and its size the session was last started over for
_api: Any = None
_why = ""  # why the package cannot be used


def _load() -> Any:
    """The package's capture class, imported on first use; None (with `_why` set) when it cannot be used."""
    global _api, _why
    if _api is None and not _why:
        if sys.platform != "win32":
            _why = "Windows only"
        elif sys.getwindowsversion().build < MIN_BUILD:
            _why = "needs Windows 10 version 1903 or later"
        else:
            try:
                from windows_capture import WindowsCapture

                _api = WindowsCapture
            except ImportError as e:
                _why = "the windows-capture package is not installed" if e.name == "windows_capture" else str(e)
            except Exception as e:  # a native extension that will not load
                _why = f"the windows-capture package does not load: {e}"
    return _api


def _session_for(hwnd: int) -> _Session | None:
    """The running session of *hwnd*, started when needed (any other window's closes); None when there can be none,
    or the last one ended less than RETRY_S ago. A session of the same window started again goes on from the count of
    the one that ended, as `restart` has it (a count never goes back: the following of the turns takes a frame for new
    by its count, `last_change`)."""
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
        api = _load()
        if api is None:
            return None
        _session = _Session(hwnd, api, seq)
        return _session


def latest(hwnd: int, timeout: float = START_WAIT_S) -> Frame | None:
    """The newest frame of the window *hwnd*, however old (a frame comes only when the window changes). A session is
    started when there is none; it is given until *timeout* after its start to send its first frame. None: no frame
    to be had (the caller goes on with PrintWindow)."""
    session = _session_for(hwnd)
    return session.latest(timeout) if session is not None else None


def restart(hwnd: int, size: tuple[int, int]) -> bool:
    """The running session of the window *hwnd* started over, its frame count going on from there (a count never goes
    back): the window's frame there is not of its size *size* (width, height of its bounds), and a new session's first
    frame is the window as it is (see the module's notes; `latest` waits for it). Once for every size: a window whose
    frames never fit is not started over at every look. Whether it was."""
    global _session, _restarted
    with _lock:
        session = _session
        if session is None or session.hwnd != hwnd or session.ended or _restarted == (hwnd, size):
            return False
        session.close()
        _session = _Session(hwnd, session._api, session.seq)
        _restarted = (hwnd, size)
        return True


def fitted(hwnd: int, size: tuple[int, int]) -> None:
    """A frame of the window *hwnd* fitted its size *size* (width, height of its bounds): a size it was started over
    for that is another one may be started over for again (`restart`) - the window had another size meanwhile, and
    back at that size (restored from maximised, say) its session may give no frame of it until it draws again."""
    global _restarted
    with _lock:
        if _restarted is not None and _restarted[0] == hwnd and _restarted[1] != tuple(size):
            _restarted = None


def count(hwnd: int) -> int | None:
    """How many frames the session of the window *hwnd* has delivered so far, in memory: nothing is captured or started
    for it. None when no session of it runs that has sent a frame (`PrintWindow` is the route then)."""
    with _lock:
        session = _session
    if session is None or session.hwnd != hwnd or session.ended or not session.has_frame:
        return None
    return session.seq


def same_count(hwnd: int) -> int | None:
    """How many of the frames the running session of the window *hwnd* delivered held the very bytes of the frame
    before (`Frame.same`: the window drew again what it showed), in memory; None as `count`. Of a session begun over,
    its own."""
    with _lock:
        session = _session
    if session is None or session.hwnd != hwnd or session.ended or not session.has_frame:
        return None
    return session.same


def changed_at(hwnd: int) -> float | None:
    """When the newest frame of bytes of its own of the running session of the window *hwnd* came (`time.monotonic`):
    the picture has stood still since, however many frames of its very bytes came after it (`same_count`; `arrived`
    of `count` says when the newest of them came); None when no session of it runs or it has sent no other frame
    than its first."""
    with _lock:
        session = _session
    if session is None or session.hwnd != hwnd or session.ended:
        return None
    return session.changed_at


def arrived(hwnd: int, seq: int) -> float | None:
    """When the frame *seq* (`count`) of the running session of the window *hwnd* came (`time.monotonic`, in memory:
    nothing is captured or started for it) - until then the frame before it was the window's latest -; None when no
    session of it runs, or that frame is not one of its last ARRIVALS_KEPT, or is its first (the window as it was when
    the session began or began over, which tells nothing of a change)."""
    with _lock:
        session = _session
    if session is None or session.hwnd != hwnd or session.ended:
        return None
    return session.arrived(int(seq))


def live(hwnd: int) -> bool:
    """Whether a session of the window *hwnd* runs and has sent a frame."""
    with _lock:
        session = _session
    return session is not None and session.hwnd == hwnd and not session.ended and session.has_frame


def close(hwnd: int | None = None, wait: bool = False) -> None:
    """End the session of the window *hwnd*, or the one there is. *wait*: until its thread has ended the capture."""
    global _session
    with _lock:
        session = _session
        if session is None or (hwnd is not None and session.hwnd != hwnd):
            return
        _session = None
    session.close(wait)


def peek(hwnd: int) -> Frame | None:
    """The newest frame of the running session of the window *hwnd*, if there is one; nothing is started or waited
    for (what another thread than Tk's - the see-through window's - may ask)."""
    with _lock:
        session = _session
    if session is None or session.hwnd != hwnd or session.ended:
        return None
    return session.peek()


def secure(hwnd: int) -> Held | None:
    """The newest frame of the running session of the window *hwnd*, by reference - nothing copied, nothing started or
    waited for -, with when it came and the newest change (`Held`): what a turn of the page secures as the page it
    leaves (`turnkeys`, on the thread of the low-level hooks: a lock taken for a few attribute reads). None when no
    session of it runs or it has sent no frame."""
    session = _session  # (read once: the module's lock is not needed for a reference)
    if session is None or session.hwnd != hwnd or session.ended:
        return None
    return session.secure()


def last_change(hwnd: int) -> tuple[int, float | None] | None:
    """The count of the newest frame of bytes of its own of the running session of the window *hwnd* and when it came
    (`time.monotonic`; its first frame counts), in memory; None when no session of it runs that has sent a frame."""
    session = _session
    if session is None or session.hwnd != hwnd or session.ended or not session.has_frame:
        return None
    with session._changed:
        return session.change_seq, session.change_at


def add_listener(listener: Callable[[int, int], None]) -> None:
    """*listener* told of every frame that comes, as (window, frame count), on the capture's thread: it must only take
    a note (set an event) and return."""
    if listener not in _listeners:
        _listeners.append(listener)


def remove_listener(listener: Callable[[int, int], None]) -> None:
    if listener in _listeners:
        _listeners.remove(listener)


def add_change_listener(listener: Callable[[int, int], None]) -> None:
    """*listener* told as `add_listener`'s, of the frames of bytes of their own alone: none of the frames a window
    standing still presents anew with the very bytes of the one before (some 43 a second on an owner's viewer)."""
    if listener not in _change_listeners:
        _change_listeners.append(listener)


def remove_change_listener(listener: Callable[[int, int], None]) -> None:
    if listener in _change_listeners:
        _change_listeners.remove(listener)


def set_update_ms(ms: int) -> bool:
    """The least time between two frames the sessions ask the system for, from now on (MIN_UPDATE_MS; FAST_UPDATE_MS
    while the lettering lies over the viewer); a running session of another interval is started over with it (its
    frame count goes on). Whether one was."""
    global _update_ms, _session
    ms = max(1, int(ms))
    with _lock:
        if ms == _update_ms:
            return False
        _update_ms = ms
        session = _session
        if session is None or session.ended:
            return False
        session.close()
        _session = _Session(session.hwnd, session._api, session.seq)
        return True


def update_ms() -> int:
    return _update_ms


def route() -> str:
    """Which capture is in use, for `taslation doctor`: its name, or PrintWindow and why."""
    with _lock:
        api = _load()
    return ROUTE if api is not None else f"PrintWindow ({_why})"


atexit.register(close, wait=True)  # before the interpreter goes, while the package's thread can still call back
