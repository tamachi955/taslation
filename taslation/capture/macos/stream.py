"""The viewer's frames on macOS - the `stream` service of `taslation.capture` (Windows': `capture.wgc`):
ScreenCaptureKit's stream of the window alone (an ``SCContentFilter`` of one desktop-independent window: its own pixels
whatever lies over it), through pyobjc's bridge (`pyobjc-framework-ScreenCaptureKit`, MIT-licensed, which brings
pyobjc's core and its Cocoa and CoreMedia bridges) for the Objective-C classes, their completion blocks and the
protocols the frames and the stream's end come by;
the frames' bytes are read through ctypes, from CoreMedia's and CoreVideo's C functions (`osys.macos`'s loading), and
copied before the frame's buffer goes back to the system.

What Windows' module says of its frames holds here, through its classes and its way of keeping and counting them
(`wgc.Frame`, `wgc.Held`, `wgc.crop_box`, the session's frame, count, changes and arrivals, the listeners - one list
for every system's sessions):

* a frame comes when the window's picture changed (ScreenCaptureKit sends a complete frame then, and between them frames
  without a picture, "idle", which are no frames here), at most one in `update_ms` (the stream's minimum frame interval:
  MIN_UPDATE_MS, FAST_UPDATE_MS while the lettering lies over the viewer; a running stream takes a new one up at
  once); the session's first frame is the window as it is when the stream starts;
* a frame is all of the window, title bar included, without its shadow, at its display's backing scale (the stream is
  made to the window's points times that scale, `quartz.display_for` as the desktop takes it): `desktop` takes it whole
  when it is the size the window's pictures have now (`crop_box` with those bounds);
* a window that is not on the screen (minimised, on another Space, its program hidden) gives none until it is shown
  and draws again; a frame of another size than the window's pictures (resized, the stream still made to the old size)
  has the stream made anew to the new size at once (`restart`: the running stream's configuration updated, its count
  going on - once for every size, as Windows' is started over); `latest` waits for the next frame then;
* a window that is gone ends its session (the window server lists it no more, or the stream stops with an error); a
  session that ended is tried again after RETRY_S, as on Windows.

One session runs at a time, for the viewer in use (a session for another window closes it; `close` at a change of
viewer and at exit), on a daemon thread of its own that makes the stream, starts it, looks every CHECK_S whether the
window is still there and takes up a new size or update interval, and stops it; the frames come on a queue of
ScreenCaptureKit's own, where each is copied (`wgc._Session._arrived`: a copy, or the one before's for the very same
bytes). Only the latest frame is kept, in memory; nothing is written to a file, and nothing is sent to the window.

The stream needs the Screen Recording permission: without it no session is started at all (ScreenCaptureKit would show
macOS's dialog asking the person for it, which is the window's to bring about, at its start, and never the stream's) and
`latest` gives None, as where pyobjc's bridge is not installed or this is not macOS: the desktop then takes the
window's picture itself (CGWindowListCreateImage). `route` says which is in use, and why (`taslation doctor`)."""

from __future__ import annotations

import atexit
import ctypes
import threading
import time
from types import SimpleNamespace
from typing import Any, Callable

import numpy as np

from ...osys import macos as mac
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
from . import ON_MACOS, quartz

ROUTE = "ScreenCaptureKit"
FALLBACK = "CGWindowListCreateImage"  # the desktop's own way to a window's picture now
BRIDGE = "pyobjc-framework-ScreenCaptureKit"  # the package of pyobjc's that brings the bridge
ANSWER_S = 10.0  # how long ScreenCaptureKit is given to answer a question (the windows it shares, the stream's start)
SCREEN_OUTPUT = 0  # SCStreamOutputTypeScreen
BGRA = 0x42475241  # kCVPixelFormatType_32BGRA ('BGRA')
READ_ONLY = 1  # kCVPixelBufferLock_ReadOnly
COMPLETE, STARTED = 0, 4  # SCFrameStatus of a frame with a picture (idle 1, blank 2, suspended 3, stopped 5 have none)
QUEUE_DEPTH = 3  # the frames ScreenCaptureKit keeps ready at most (each copied at once here)
SRGB = "kCGColorSpaceSRGB"  # the frames' colours: sRGB, whatever the display's own colour space
# the names of the seam (`taslation.capture`) this service's functions are given by, and their names here
PROVIDES = {"stop_capture": "close", "frame_arrived": "arrived", "frame_count": "count", "frames_come": "live",
            "capture_route": "route"}

_update_ms = MIN_UPDATE_MS  # the least time between two frames of a session (`set_update_ms`)


# ------------------------------------------------------------------ what needs no ScreenCaptureKit (on every system)
def bgra_view(base: int, row_bytes: int, width: int, height: int) -> np.ndarray:
    """The pixels of a 32-bit BGRA buffer at the address *base* (its rows *row_bytes* apart) as an array (height,
    width, 4) over the very buffer - no copy: it is read while the buffer is locked, and copied before that ends."""
    raw = (ctypes.c_ubyte * (row_bytes * height)).from_address(base)
    rows = np.ctypeslib.as_array(raw).reshape(height, row_bytes)
    return rows[:, : width * 4].reshape(height, width, 4)


def taken(status: int | None) -> bool:
    """Whether a frame of the stream with the status *status* (SCFrameStatus; None: not said) holds a picture to
    take."""
    return status is None or status in (COMPLETE, STARTED)


# ------------------------------------------------------------------ the frameworks
def _declare_media(lib: Any) -> None:
    mac.sig(lib.CMSampleBufferGetImageBuffer, ctypes.c_void_p, ctypes.c_void_p)
    mac.sig(lib.CMSampleBufferGetSampleAttachmentsArray, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ubyte)


def _declare_video(lib: Any) -> None:
    vp, size = ctypes.c_void_p, ctypes.c_size_t
    mac.sig(lib.CVPixelBufferLockBaseAddress, ctypes.c_int32, vp, ctypes.c_uint64)
    mac.sig(lib.CVPixelBufferUnlockBaseAddress, ctypes.c_int32, vp, ctypes.c_uint64)
    mac.sig(lib.CVPixelBufferGetBaseAddress, vp, vp)
    mac.sig(lib.CVPixelBufferGetBytesPerRow, size, vp)
    mac.sig(lib.CVPixelBufferGetWidth, size, vp)
    mac.sig(lib.CVPixelBufferGetHeight, size, vp)
    mac.sig(lib.CVPixelBufferGetPixelFormatType, ctypes.c_uint32, vp)


def _media() -> tuple[Any, Any] | None:
    """CoreMedia and CoreVideo with the functions a frame's bytes are read by; None where they do not load."""
    media = mac.declare("coremedia", f"{mac.FRAMEWORKS}/CoreMedia.framework/CoreMedia", _declare_media)
    video = mac.declare("corevideo", f"{mac.FRAMEWORKS}/CoreVideo.framework/CoreVideo", _declare_video)
    return (media, video) if media is not None and video is not None else None


_bridge: SimpleNamespace | None = None
_bridge_why = ""  # why there is no bridge (`bridge`)
_bridge_lock = threading.Lock()


def bridge() -> SimpleNamespace | None:
    """pyobjc's modules the stream needs (``objc``, ``ScreenCaptureKit``, ``CoreMedia``) with the two classes of
    TASlation's that ScreenCaptureKit calls (the frames' output and the stream's delegate), made once; None off macOS,
    where the bridge is not installed or the frameworks do not load (`_bridge_why` says which)."""
    global _bridge, _bridge_why
    with _bridge_lock:
        if _bridge is not None or _bridge_why:
            return _bridge
        if not ON_MACOS:
            _bridge_why = "not macOS"
            return None
        try:
            import CoreMedia  # noqa: F401 - (its types first: a frame's sample buffer is one of them)
            import objc
            import ScreenCaptureKit
        except ImportError as e:
            _bridge_why = f"pyobjc's ScreenCaptureKit bridge is not installed ({BRIDGE}: {e})"
            return None
        if _media() is None:
            _bridge_why = "CoreMedia or CoreVideo does not load"
            return None
        output, delegate = _classes(objc)
        _bridge = SimpleNamespace(objc=objc, sck=ScreenCaptureKit, media=CoreMedia, Output=output, Delegate=delegate)
        return _bridge


def _classes(objc: Any) -> tuple[Any, Any]:
    """TASlation's two Objective-C classes (one each in a process: the runtime's names are the process's): the frames'
    output (SCStreamOutput) and the stream's delegate (SCStreamDelegate), each holding the session it serves
    (``session``: None once the session let go of it - a frame still on its way then is dropped)."""
    NSObject = objc.lookUpClass("NSObject")

    def protocols(name: str) -> list[Any]:
        try:
            return [objc.protocolNamed(name)]
        except Exception:  # noqa: BLE001 - (objc.ProtocolError: the methods' types come from the bridge's metadata)
            return []

    class TASlationFrameOutput(NSObject, protocols=protocols("SCStreamOutput")):
        def stream_didOutputSampleBuffer_ofType_(self, _stream, buffer, kind):  # noqa: N802 - (the selector)
            session = getattr(self, "session", None)
            if session is not None and buffer is not None and int(kind) == SCREEN_OUTPUT:
                session._sample(_address_of(objc, buffer))

    class TASlationStreamEnd(NSObject, protocols=protocols("SCStreamDelegate")):
        def stream_didStopWithError_(self, _stream, error):  # noqa: N802 - (the selector)
            session = getattr(self, "session", None)
            if session is not None:
                session._stopped(_error_text(error) or "the stream stopped")

    return TASlationFrameOutput, TASlationStreamEnd


def _address_of(objc: Any, value: Any) -> int:
    """Where the CoreFoundation value pyobjc hands a method stands for lies (a frame's ``CMSampleBufferRef``, which
    pyobjc wraps as an object of its own): what the C functions are given; 0 where it does not say."""
    try:
        return int(objc.pyobjc_id(value))
    except (TypeError, ValueError, AttributeError):
        pointer = getattr(value, "__c_void_p__", None)
        return int(pointer().value or 0) if pointer is not None else 0


def _error_text(error: Any) -> str:
    """What an NSError says (its domain, code and description), "" for none."""
    if error is None:
        return ""
    try:
        return f"{error.domain()} {error.code()}: {error.localizedDescription()}"
    except Exception:  # noqa: BLE001 - (an error that does not describe itself)
        return str(error)


def _answered(ask: Callable[[Callable[..., None]], None], timeout: float = ANSWER_S) -> tuple | None:
    """What ScreenCaptureKit gives the completion handler that *ask* passes it (each value as it came); None where it
    gave no answer within *timeout*. The answer comes on a queue of ScreenCaptureKit's: this thread only waits."""
    came, box = threading.Event(), []

    def one(first):  # (a handler of one value: an error, or nothing)
        box.append((first,))
        came.set()

    def two(first, second):  # (... of two: a value and an error)
        box.append((first, second))
        came.set()

    ask(one, two)
    return box[0] if came.wait(timeout) else None


# ------------------------------------------------------------------ a session
class _Session(wgc._Session):
    """The frames of one window, kept by a daemon thread and ScreenCaptureKit's queue (see the module); counted on from
    *seq*, as Windows' are."""

    def __init__(self, hwnd: int, seq: int = 0):
        self._wake = threading.Event()  # (what makes the thread look at once: `again`, `wake`, `close`)
        self._resize = False  # (the stream to be made to the window's present size: `again`)
        self._wanted: tuple[float, int] | None = None  # (when the last frame asked for was, and the count then)
        self._why_stopped = ""  # (what the stream's delegate said as it stopped)
        self._take_lock = threading.Lock()  # (one frame at a time, and none once the session let go of the stream)
        self._taking = True
        super().__init__(hwnd, None, seq)
        self._thread.name = f"mac-stream-{hwnd:x}"

    def _run(self) -> None:
        try:
            self.error = self._watch()
        except Exception as e:  # noqa: BLE001 - whatever ends it, the session ends and says why
            self.error = str(e) or type(e).__name__
        self._ended()

    def _watch(self) -> str:
        """The session (see the module) until it is stopped (""), or why it ended."""
        b = bridge()
        if b is None:
            return _bridge_why
        with b.objc.autorelease_pool():
            made = self._made(b)
        if isinstance(made, str):
            return made
        stream, config, output, delegate, size = made
        try:
            return self._follow(b, stream, config, size)
        finally:
            with self._take_lock:
                self._taking = False
            output.session = delegate.session = None
            with b.objc.autorelease_pool():
                _answered(lambda one, _two: stream.stopCaptureWithCompletionHandler_(one), JOIN_S)

    def _made(self, b: SimpleNamespace) -> tuple | str:
        """The stream of the window made and started: (the stream, its configuration, its output, its delegate, the
        size it is made to), or why it could not be."""
        listed = _answered(lambda _one, two: b.sck.SCShareableContent.
                           getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(
                               True, False, two))
        if listed is None:
            return f"ScreenCaptureKit gave no list of the windows within {ANSWER_S:.0f} s"
        content, error = listed
        if error is not None or content is None:
            return f"ScreenCaptureKit lists no windows ({_error_text(error)})"
        target = next((w for w in content.windows() if int(w.windowID()) == self.hwnd), None)
        if target is None:
            return "the window is gone" if quartz.window(self.hwnd) is None else "ScreenCaptureKit cannot take it"
        content_filter = b.sck.SCContentFilter.alloc().initWithDesktopIndependentWindow_(target)
        size = self._size()
        if size is None:
            return "the window is gone"
        config = self._configuration(b, size, _update_ms)
        delegate = b.Delegate.alloc().init()
        output = b.Output.alloc().init()
        delegate.session = output.session = self
        stream = b.sck.SCStream.alloc().initWithFilter_configuration_delegate_(content_filter, config, delegate)
        ok, error = stream.addStreamOutput_type_sampleHandlerQueue_error_(output, SCREEN_OUTPUT, None, None)
        if not ok:
            return f"the stream takes no output ({_error_text(error)})"
        started = _answered(lambda one, _two: stream.startCaptureWithCompletionHandler_(one))
        if started is None:
            return f"the stream did not start within {ANSWER_S:.0f} s"
        if started[0] is not None:
            return f"the stream did not start ({_error_text(started[0])})"
        return stream, config, output, delegate, size

    def _size(self) -> tuple[int, int] | None:
        """The pixels of a picture of all of the window now: its points at its display's backing scale
        (`quartz.display_for`, as the desktop takes it); None for a window that is gone."""
        w = quartz.window(self.hwnd)
        if w is None:
            return None
        display = quartz.display_for(w.bounds, quartz.displays() or [])
        return quartz.pixels_of(w.bounds[2:], display.scale if display is not None else 1.0)

    @staticmethod
    def _configuration(b: SimpleNamespace, size: tuple[int, int], update_ms: int) -> Any:
        config = b.sck.SCStreamConfiguration.alloc().init()
        config.setWidth_(size[0])
        config.setHeight_(size[1])
        config.setPixelFormat_(BGRA)
        config.setShowsCursor_(False)
        config.setQueueDepth_(QUEUE_DEPTH)
        config.setMinimumFrameInterval_(b.media.CMTimeMake(max(1, int(update_ms)), 1000))
        try:
            config.setColorSpaceName_(SRGB)
        except Exception:  # noqa: BLE001 - (the display's own colours then)
            pass
        if hasattr(config, "setIgnoreShadowsSingleWindow_"):
            config.setIgnoreShadowsSingleWindow_(True)
        return config

    def _follow(self, b: SimpleNamespace, stream: Any, config: Any, size: tuple[int, int]) -> str:
        """The stream kept (see the module) until the session is stopped ("") or the window is gone."""
        update_ms = _update_ms
        while not self._stop.is_set():
            self._wake.wait(CHECK_S)
            self._wake.clear()
            if self._stop.is_set():
                break
            if self._why_stopped:
                return "the window is gone" if quartz.window(self.hwnd) is None else self._why_stopped
            if quartz.window(self.hwnd) is None:
                return "the window is gone"
            resize, self._resize = self._resize, False
            now = self._size() if resize else size
            if now is not None and (now != size or update_ms != _update_ms):
                size, update_ms = now, _update_ms
                with b.objc.autorelease_pool():
                    config = self._configuration(b, size, update_ms)
                    _answered(lambda one, _two: stream.updateConfiguration_completionHandler_(config, one))
        return ""

    def _sample(self, address: int) -> None:
        """A sample buffer of the stream (on ScreenCaptureKit's queue): its picture, where it has one, made the
        newest frame (`_arrived` copies it while the buffer is locked)."""
        media_video = _media()
        if media_video is None or not address:
            return
        media, video = media_video
        with self._take_lock:
            if not self._taking:
                return
            if not taken(_status_of(media, address)):
                return
            image = media.CMSampleBufferGetImageBuffer(address)
            if not image or video.CVPixelBufferGetPixelFormatType(image) != BGRA:
                return
            if video.CVPixelBufferLockBaseAddress(image, READ_ONLY) != 0:
                return
            try:
                base = video.CVPixelBufferGetBaseAddress(image)
                row = video.CVPixelBufferGetBytesPerRow(image)
                width, height = video.CVPixelBufferGetWidth(image), video.CVPixelBufferGetHeight(image)
                if base and width and height and row >= width * 4:
                    self._arrived(bgra_view(base, row, width, height))
            finally:
                video.CVPixelBufferUnlockBaseAddress(image, READ_ONLY)

    def _stopped(self, why: str) -> None:
        """The stream's delegate: the stream stopped by itself (the window closed, the permission taken back)."""
        self._why_stopped = why
        self.wake()

    def wake(self) -> None:
        """The thread made to look at once (a new update interval, a new size, Stop)."""
        self._wake.set()

    def again(self) -> None:
        """The stream made anew to the window's present size (`restart`); `latest` waits for its next frame as for a
        session's first."""
        with self._changed:
            self._wanted = (time.monotonic(), self._seq)
            self._resize = True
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
            self._thread.join(JOIN_S + 1.0)


_status_key: list[int | None] = []  # (ScreenCaptureKit's SCStreamFrameInfoStatus key, read once)


def _status_of(media: Any, address: int) -> int | None:
    """The SCFrameStatus of the sample buffer at *address* (its first attachments' dictionary); None where it says
    none."""
    if not _status_key:
        lib = mac.framework("ScreenCaptureKit")
        try:
            _status_key.append(mac.constant(lib, "SCStreamFrameInfoStatus") if lib is not None else None)
        except ValueError:
            _status_key.append(None)
    attachments = media.CMSampleBufferGetSampleAttachmentsArray(address, 0)
    first = mac.items_of(attachments)[:1]
    if not first or _status_key[0] is None:
        return None
    found = mac.number_of(mac.value_in(first[0], _status_key[0]))
    return int(found) if found is not None else None


# ------------------------------------------------------------------ the one session
_lock = threading.Lock()
_session: _Session | None = None
_restarted: tuple[int, tuple[int, int]] | None = None  # the window and its size the stream was last made anew for
_why = ""  # why there can be no session (`route`)


def _available() -> bool:
    """Whether a session can run here: macOS, pyobjc's bridge, the Screen Recording permission; `_why` says why not."""
    global _why
    if not ON_MACOS:
        _why = "not macOS"
        return False
    if quartz.screen_capture_allowed() is not True:
        _why = "no Screen Recording permission (System Settings, Privacy & Security, Screen & System Audio Recording)"
        return False
    if bridge() is None:
        _why = _bridge_why
        return False
    _why = ""
    return True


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
    be had (the desktop takes the window's picture itself)."""
    session = _session_for(hwnd)
    return session.latest(timeout) if session is not None else None


def restart(hwnd: int, size: tuple[int, int]) -> bool:
    """The stream of the window *hwnd* made anew to its present size (its frames are not of the size *size* its
    pictures have now: resized), its count going on; `latest` waits for its next frame. Once for every size, as Windows'
    `wgc.restart`. Whether it was asked for."""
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
    lies over the viewer); a running stream takes it up at once, its configuration updated (no session is started over
    for it, so False: whether one was)."""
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
    """Which way to a window's pixels is in use, for `taslation doctor`: ROUTE, or CGWindowListCreateImage and why."""
    with _lock:
        ok = _available()
    return ROUTE if ok else f"{FALLBACK} ({_why})"


atexit.register(close, wait=True)
