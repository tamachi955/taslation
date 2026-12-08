"""The viewer's frames on macOS (`taslation.capture.macos.stream`, stage 3b of the port): what needs no
ScreenCaptureKit on every system - a frame's bytes read where the buffer holds them, the frames that hold a picture,
ScreenCaptureKit's answers waited for, the stream made (the window found among those it shares, the filter of it
alone, the configuration, the output, the start), followed (a new size and a new interval taken up by the running
stream, its end with the window), its frames taken from their sample buffers, a frame asked for anew waited for, the
counts in memory, a session for another window closing the one before, and the answers where there is no
ScreenCaptureKit, no bridge or no permission - with ScreenCaptureKit and pyobjc stood in; and - on macOS with its window
server (the `mac_desktop` fixture of tests/conftest.py) - the stand-in viewer of tests/test_macos_desktop.py read as the
viewer is: its frames as it draws, a change told, the same picture drawn again, the capture cut from a frame, a frame of
a resized window, and the session's end with the window. Nothing is sent to the window server but the stand-in's own
requests: no key, no click."""

from __future__ import annotations

import contextlib
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest
from test_macos_desktop import BLUE, GREEN, RED, _close, _halves, _until, canvas_in, mac_standin  # noqa: F401

from taslation import capture
from taslation.capture import wgc
from taslation.capture.macos import desktop, quartz, stream


# ------------------------------------------------------------------ on every system
def test_the_stream_shares_windows_classes_and_listeners():
    assert stream.Frame is wgc.Frame and stream.Held is wgc.Held and stream.crop_box is wgc.crop_box
    assert stream.add_listener is wgc.add_listener and stream.add_change_listener is wgc.add_change_listener
    assert issubclass(stream._Session, wgc._Session)
    for seam, own in stream.PROVIDES.items():
        assert callable(getattr(stream, own)) and callable(getattr(wgc, own)), seam


def test_a_frame_s_bytes_are_read_where_the_buffer_holds_them():
    rows = np.zeros((2, 16), np.uint8)  # 3 pixels of 4 bytes a row, and 4 bytes of padding
    rows[1, 8:12] = [10, 20, 30, 255]
    view = stream.bgra_view(rows.ctypes.data, 16, 3, 2)
    assert view.shape == (2, 3, 4) and np.shares_memory(view, rows)  # (the buffer itself: copied by the session)
    assert view[1, 2].tolist() == [10, 20, 30, 255]
    rows[0, 0] = 99
    assert view[0, 0, 0] == 99


def test_only_a_frame_with_a_picture_is_taken():
    assert stream.taken(None) and stream.taken(stream.COMPLETE) and stream.taken(stream.STARTED)
    assert not any(stream.taken(status) for status in (1, 2, 3, 5))  # (idle, blank, suspended, stopped)


def test_screencapturekit_s_answer_is_waited_for():
    assert stream._answered(lambda one, two: two("content", None)) == ("content", None)
    later = threading.Timer(0.05, lambda: box[0]("error"))
    box: list = []

    def ask(one, _two):
        box.append(one)
        later.start()

    assert stream._answered(ask, 5.0) == ("error",)
    started = time.monotonic()
    assert stream._answered(lambda one, two: None, 0.1) is None and time.monotonic() - started >= 0.09


def test_without_screencapturekit_there_is_no_frame_and_the_route_says_why(monkeypatch):
    monkeypatch.setattr(stream, "_session", None)
    monkeypatch.setattr(stream, "ON_MACOS", False)
    assert stream.latest(5, timeout=0.0) is None and stream._session is None
    assert stream.route() == f"{stream.FALLBACK} (not macOS)"
    monkeypatch.setattr(stream, "ON_MACOS", True)
    monkeypatch.setattr(quartz, "screen_capture_allowed", lambda: False)
    assert "Screen Recording" in stream.route() and stream.latest(5, timeout=0.0) is None
    monkeypatch.setattr(quartz, "screen_capture_allowed", lambda: True)
    monkeypatch.setattr(stream, "bridge", lambda: None)
    monkeypatch.setattr(stream, "_bridge_why", "pyobjc's bridge is not installed (the test's)")
    assert stream.route() == f"{stream.FALLBACK} (pyobjc's bridge is not installed (the test's))"
    assert stream.latest(5, timeout=0.0) is None and stream._session is None
    assert stream.count(5) is None and not stream.live(5) and stream.peek(5) is None and stream.secure(5) is None
    assert stream.last_change(5) is None and stream.arrived(5, 1) is None and stream.changed_at(5) is None
    assert not stream.restart(5, (8, 6))


def test_off_macos_the_bridge_is_not_looked_for(monkeypatch):
    monkeypatch.setattr(stream, "_bridge", None)
    monkeypatch.setattr(stream, "_bridge_why", "")
    monkeypatch.setattr(stream, "ON_MACOS", False)
    assert stream.bridge() is None and stream._bridge_why == "not macOS"


def test_the_counts_are_the_running_session_s_in_memory(monkeypatch):
    session = SimpleNamespace(hwnd=5, ended=False, has_frame=True, seq=7, same=2, changed_at=1.5)
    monkeypatch.setattr(stream, "_session", session)
    assert stream.count(5) == 7 and stream.same_count(5) == 2 and stream.changed_at(5) == 1.5 and stream.live(5)
    assert stream.count(6) is None and stream._session is session  # (none started for the asking)
    session.has_frame = False
    assert stream.count(5) is None and not stream.live(5) and stream.changed_at(5) == 1.5
    session.ended = True
    assert stream.changed_at(5) is None


def test_a_frame_is_asked_anew_once_for_every_size(monkeypatch):
    asked: list[int] = []
    session = SimpleNamespace(hwnd=3, ended=False, again=lambda: asked.append(1))
    monkeypatch.setattr(stream, "_session", session)
    monkeypatch.setattr(stream, "_restarted", None)
    assert stream.restart(3, (8, 6)) and not stream.restart(3, (8, 6)) and asked == [1]
    assert not stream.restart(4, (8, 6))  # (another window's: none runs)
    stream.fitted(3, (8, 6))  # (the size asked for: kept)
    assert not stream.restart(3, (8, 6))
    stream.fitted(3, (9, 9))  # (another size meanwhile: back at the first, once more)
    assert stream.restart(3, (8, 6)) and asked == [1, 1]


def test_a_new_update_interval_is_taken_up_by_the_running_session(monkeypatch):
    woken: list[int] = []
    monkeypatch.setattr(stream, "_session", SimpleNamespace(wake=lambda: woken.append(1)))
    monkeypatch.setattr(stream, "_update_ms", stream.MIN_UPDATE_MS)
    assert not stream.set_update_ms(stream.FAST_UPDATE_MS) and stream.update_ms() == stream.FAST_UPDATE_MS
    assert woken == [1] and not stream.set_update_ms(stream.FAST_UPDATE_MS) and woken == [1]


def _quiet_watch(self):
    """(A session's thread stood in for: it waits for Stop, taking no frame.)"""
    self._stop.wait()
    return ""


def test_a_frame_asked_anew_is_waited_for_as_a_session_s_first(monkeypatch):
    """(The session's thread stood in for: it takes a first frame, then one each time it is asked.)"""

    def watch(self):
        self._arrived(np.zeros((2, 2, 4), np.uint8))
        while not self._stop.is_set():
            if self._resize:
                self._resize = False
                time.sleep(0.05)
                self._arrived(np.ones((3, 2, 4), np.uint8))
            time.sleep(0.005)
        return ""

    monkeypatch.setattr(stream._Session, "_watch", watch)
    session = stream._Session(7, seq=10)
    try:
        assert session.latest(2.0).size == (2, 2) and session.seq == 11
        session.again()
        started = time.monotonic()
        assert session.latest(2.0).size == (2, 3) and time.monotonic() - started >= 0.04
        started = time.monotonic()
        assert session.latest(2.0).size == (2, 3) and time.monotonic() - started < 0.04  # (not waited for again)
        assert session.seq == 12 and session.same == 0
    finally:
        session.close(wait=True)
    assert session.ended and session.error == "" and not session._thread.is_alive()
    assert session._thread.name == "mac-stream-7"


def test_a_session_that_cannot_begin_ends_and_says_why(monkeypatch):
    monkeypatch.setattr(stream, "bridge", lambda: None)
    monkeypatch.setattr(stream, "_bridge_why", "no bridge here (the test's)")
    session = stream._Session(9)
    assert session.latest(2.0) is None and session.ended and session.error == "no bridge here (the test's)"


def test_a_session_for_another_window_closes_the_one_before(monkeypatch):
    monkeypatch.setattr(stream._Session, "_watch", _quiet_watch)
    monkeypatch.setattr(stream, "_available", lambda: True)
    monkeypatch.setattr(stream, "_session", None)
    first = stream._session_for(5)
    try:
        assert first is not None and stream._session_for(5) is first  # (the running one)
        second = stream._session_for(6)
        assert second is not first and stream._session is second and _until(lambda: first.ended, 3.0)
        stream.close(5)  # (not the running one's window: nothing)
        assert stream._session is second
        stream.close(wait=True)
        assert stream._session is None and second.ended
        third = stream._session_for(6)  # (closed, not ended by itself: none is held back, a new one starts)
        assert third is not None and third is not second
    finally:
        stream.close(wait=True)


# ------------------------------------------------------------------ ScreenCaptureKit and pyobjc stood in
class _Made:
    """An object of a stood-in class: made by ``alloc().init()``."""

    @classmethod
    def alloc(cls):
        return cls()

    def init(self):
        return self


class _Configuration(_Made):
    """SCStreamConfiguration stood in: every ``set...:`` noted in `facts`."""

    def init(self):
        self.facts = {}
        return self

    def __getattr__(self, name: str):
        if name.startswith("set") and name.endswith("_"):
            return lambda value: self.facts.__setitem__(name[3:-1], value)
        raise AttributeError(name)


class _Stream:
    """SCStream stood in: what it was asked, in order (`calls`), and its output and delegate."""

    def __init__(self, start_error=None) -> None:
        self.calls: list = []
        self.start_error = start_error

    def initWithFilter_configuration_delegate_(self, content_filter, config, delegate):  # noqa: N802
        self.filter, self.config, self.delegate = content_filter, config, delegate
        return self

    def addStreamOutput_type_sampleHandlerQueue_error_(self, output, kind, queue, error):  # noqa: N802
        self.output = output
        self.calls.append(("output", kind, queue))
        return True, None

    def startCaptureWithCompletionHandler_(self, done):  # noqa: N802
        self.calls.append("start")
        done(self.start_error)

    def stopCaptureWithCompletionHandler_(self, done):  # noqa: N802
        self.calls.append("stop")
        done(None)

    def updateConfiguration_completionHandler_(self, config, done):  # noqa: N802
        self.calls.append(("update", dict(config.facts)))
        done(None)


def _error(code: int) -> SimpleNamespace:
    return SimpleNamespace(domain=lambda: "SCStreamErrorDomain", code=lambda: code,
                           localizedDescription=lambda: "the test's error")


def _bridge(shared=(7,), list_error=None, start_error=None) -> SimpleNamespace:
    """pyobjc's modules stood in (`stream.bridge`'s answer): ScreenCaptureKit sharing the windows *shared*, the streams
    it made (`streams`), CoreMedia's CMTimeMake, an autorelease pool that does nothing."""
    streams: list[_Stream] = []

    def shared_content(exclude_desktop, on_screen_only, done):
        assert (exclude_desktop, on_screen_only) == (True, False)
        content = SimpleNamespace(windows=lambda: [SimpleNamespace(windowID=lambda n=n: n) for n in shared])
        done(None if list_error else content, list_error)

    def new_stream():
        streams.append(_Stream(start_error))
        return streams[-1]

    sck = SimpleNamespace(
        SCShareableContent=SimpleNamespace(
            getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_=shared_content),
        SCContentFilter=SimpleNamespace(alloc=lambda: SimpleNamespace(
            initWithDesktopIndependentWindow_=lambda w: ("filter of", w.windowID()))),
        SCStreamConfiguration=_Configuration, SCStream=SimpleNamespace(alloc=new_stream))
    return SimpleNamespace(objc=SimpleNamespace(autorelease_pool=contextlib.nullcontext), sck=sck, streams=streams,
                           media=SimpleNamespace(CMTimeMake=lambda value, scale: (value, scale)),
                           Output=type("Output", (_Made,), {}), Delegate=type("Delegate", (_Made,), {}))


@pytest.fixture
def window_7(monkeypatch) -> dict:
    """The window 7 of 400 x 300 points on a display of 2 pixels a point, as `quartz` gives it; gone once the dict
    is emptied."""
    windows = {7: quartz.Window(7, 0, (10.0, 20.0, 400.0, 300.0), 1.0, 501, "Reader", "A tab", True)}
    monkeypatch.setattr(quartz, "window", lambda number: windows.get(number))
    monkeypatch.setattr(quartz, "displays", lambda: [quartz.Display(1, (0.0, 0.0, 1440.0, 900.0), 2.0)])
    return windows


def test_the_stream_is_made_of_the_window_alone_at_its_pixels(monkeypatch, window_7):
    monkeypatch.setattr(stream._Session, "_watch", _quiet_watch)
    monkeypatch.setattr(stream, "_update_ms", stream.MIN_UPDATE_MS)
    session = stream._Session(7)
    try:
        b = _bridge()
        made_stream, config, output, delegate, size = session._made(b)
        assert made_stream is b.streams[0] and size == (800, 600)  # (400 x 300 points at 2 pixels a point)
        assert made_stream.filter == ("filter of", 7) and made_stream.config is config
        assert made_stream.delegate is delegate and made_stream.output is output
        assert output.session is session and delegate.session is session
        assert made_stream.calls == [("output", stream.SCREEN_OUTPUT, None), "start"]
        assert config.facts == {"Width": 800, "Height": 600, "PixelFormat": stream.BGRA, "ShowsCursor": False,
                                "QueueDepth": stream.QUEUE_DEPTH, "MinimumFrameInterval": (stream.MIN_UPDATE_MS, 1000),
                                "ColorSpaceName": stream.SRGB, "IgnoreShadowsSingleWindow": True}
        assert session._made(_bridge(shared=(8,))) == "ScreenCaptureKit cannot take it"
        window_7.clear()
        assert session._made(_bridge(shared=(8,))) == "the window is gone"
        said = session._made(_bridge(list_error=_error(-3801)))
        assert said == "ScreenCaptureKit lists no windows (SCStreamErrorDomain -3801: the test's error)"
        window_7[7] = quartz.Window(7, 0, (10.0, 20.0, 400.0, 300.0), 1.0, 501, "Reader", "A tab", True)
        said = session._made(_bridge(start_error=_error(-3802)))
        assert said == "the stream did not start (SCStreamErrorDomain -3802: the test's error)"
    finally:
        session.close(wait=True)


def test_the_running_stream_takes_up_a_new_size_and_interval_and_ends_with_the_window(monkeypatch, window_7):
    monkeypatch.setattr(stream._Session, "_watch", lambda self: "")  # (its thread ends at once: _follow is run here)
    monkeypatch.setattr(stream, "CHECK_S", 0.01)
    monkeypatch.setattr(stream, "_update_ms", stream.MIN_UPDATE_MS)
    session = stream._Session(7)
    session._thread.join(2.0)
    b, made = _bridge(), _Stream()
    ended: list[str] = []

    def follow() -> threading.Thread:
        thread = threading.Thread(target=lambda: ended.append(session._follow(b, made, None, (800, 600))))
        thread.start()
        return thread

    thread = follow()
    window_7[7] = quartz.Window(7, 0, (10.0, 20.0, 500.0, 400.0), 1.0, 501, "Reader", "A tab", True)
    session.again()  # (a frame of the old size came: `restart`)
    assert _until(lambda: [c for c in made.calls if c[0] == "update"], 3.0)
    assert made.calls[-1][1]["Width"] == 1000 and made.calls[-1][1]["Height"] == 800
    monkeypatch.setattr(stream, "_update_ms", stream.FAST_UPDATE_MS)
    session.wake()  # (`set_update_ms`)
    assert _until(lambda: made.calls[-1][1]["MinimumFrameInterval"] == (stream.FAST_UPDATE_MS, 1000), 3.0)
    assert len(made.calls) == 2  # (nothing more asked while nothing changes)
    window_7.clear()
    thread.join(3.0)
    assert ended == ["the window is gone"]
    window_7[7] = quartz.Window(7, 0, (10.0, 20.0, 500.0, 400.0), 1.0, 501, "Reader", "A tab", True)
    thread = follow()
    session._stopped("SCStreamErrorDomain -3815: the test's error")  # (the stream's delegate, the window still there)
    thread.join(3.0)
    assert ended[-1] == "SCStreamErrorDomain -3815: the test's error"
    session._why_stopped = ""
    thread = follow()
    session.close()
    thread.join(3.0)
    assert ended[-1] == ""


def test_a_whole_session_made_followed_and_stopped(monkeypatch, window_7):
    b = _bridge()
    monkeypatch.setattr(stream, "bridge", lambda: b)
    session = stream._Session(7)
    try:
        assert _until(lambda: b.streams and "start" in b.streams[0].calls, 3.0)
        assert not session.ended and session.latest(0.05) is None  # (no frame yet: none came)
    finally:
        session.close(wait=True)
    made = b.streams[0]
    assert made.calls[-1] == "stop" and made.output.session is None and made.delegate.session is None
    assert session.ended and session.error == ""


def test_a_sample_buffer_s_picture_is_taken_as_the_newest_frame(monkeypatch):
    monkeypatch.setattr(stream._Session, "_watch", _quiet_watch)
    rows = np.zeros((2, 16), np.uint8)
    rows[0, 0:4] = [10, 20, 30, 255]
    status, kind, locks = [stream.COMPLETE], [stream.BGRA], []
    media = SimpleNamespace(CMSampleBufferGetImageBuffer=lambda sample: 77 if sample else None)
    video = SimpleNamespace(CVPixelBufferGetPixelFormatType=lambda image: kind[0],
                            CVPixelBufferLockBaseAddress=lambda image, flags: locks.append(("lock", flags)) or 0,
                            CVPixelBufferUnlockBaseAddress=lambda image, flags: locks.append(("unlock", flags)) or 0,
                            CVPixelBufferGetBaseAddress=lambda image: rows.ctypes.data,
                            CVPixelBufferGetBytesPerRow=lambda image: 16, CVPixelBufferGetWidth=lambda image: 3,
                            CVPixelBufferGetHeight=lambda image: 2)
    monkeypatch.setattr(stream, "_media", lambda: (media, video))
    monkeypatch.setattr(stream, "_status_of", lambda m, address: status[0])
    session = stream._Session(7)
    try:
        session._sample(5)
        frame = session.peek()
        assert frame is not None and frame.size == (3, 2) and frame.bgra[0, 0].tolist() == [10, 20, 30, 255]
        assert locks == [("lock", stream.READ_ONLY), ("unlock", stream.READ_ONLY)]
        rows[0, 0] = 99
        assert frame.bgra[0, 0, 0] == 10  # (a copy of its own: the buffer went back to the system)
        status[0] = 1  # (idle: no picture)
        session._sample(5)
        kind[0] = 0x34323076  # (another pixel format: not taken)
        status[0] = stream.COMPLETE
        session._sample(5)
        session._sample(0)
        assert session.seq == 1
        kind[0] = stream.BGRA
        session._sample(5)
        assert session.seq == 2 and session.peek().bgra[0, 0, 0] == 99
        session._taking = False  # (the session let go of the stream: a frame still on its way is dropped)
        session._sample(5)
        assert session.seq == 2
    finally:
        session.close(wait=True)


def test_an_objective_c_value_s_address():
    objc = SimpleNamespace(pyobjc_id=lambda value: value.address)
    assert stream._address_of(objc, SimpleNamespace(address=1234)) == 1234
    pointer = SimpleNamespace(__c_void_p__=lambda: SimpleNamespace(value=5678))
    assert stream._address_of(SimpleNamespace(pyobjc_id=lambda value: value.address), pointer) == 5678
    assert stream._address_of(objc, object()) == 0
    assert stream._error_text(None) == ""
    assert stream._error_text(_error(-1)) == "SCStreamErrorDomain -1: the test's error"


# ------------------------------------------------------------------ on macOS: the stand-in viewer
def _until_frame(hwnd: int, test, seconds: float = 8.0) -> bool:
    return _until(lambda: (frame := stream.peek(hwnd)) is not None and test(frame), seconds)


def test_the_stand_in_s_frames_come_as_it_draws(mac_standin):
    hwnd, facts = mac_standin.hwnd, mac_standin.facts
    changes: list[tuple[int, int]] = []

    def changed(window: int, seq: int) -> None:
        changes.append((window, seq))

    frame = stream.latest(hwnd, 10.0)
    assert frame is not None, stream.route()
    left, top, right, bottom = desktop.window_rect(hwnd)
    assert frame.size == quartz.pixels_of((right - left, bottom - top), desktop.backing_scale(hwnd))
    shown_left, shown_right = _halves(canvas_in(frame.image(), hwnd, facts))
    assert _close(shown_left, RED) and _close(shown_right, BLUE), (shown_left, shown_right)
    assert stream.live(hwnd) and capture.frames_come(hwnd) == (capture.stream is stream)
    assert stream.route() == stream.ROUTE and stream.count(hwnd) >= 1
    stream.add_change_listener(changed)
    try:
        before = stream.last_change(hwnd)
        mac_standin.send("recolour")
        assert _until_frame(hwnd, lambda f: _close(_halves(canvas_in(f.image(), hwnd, facts))[0], GREEN))
        assert _until(lambda: any(window == hwnd for window, _seq in changes))
        assert stream.last_change(hwnd)[0] > before[0]
        held = stream.secure(hwnd)
        assert held is not None and held.frame.seq <= stream.count(hwnd) and held.change <= held.frame.seq
        time.sleep(0.5)
        seen, count = len(changes), stream.count(hwnd)
        for _ in range(3):  # (the same picture drawn again: no change told, whether a frame comes for it or not)
            mac_standin.send("redraw")
            time.sleep(0.1)
        time.sleep(0.5)
        assert len(changes) == seen
        assert stream.count(hwnd) == count or stream.peek(hwnd).same
    finally:
        stream.remove_change_listener(changed)


def test_the_capture_is_cut_from_the_newest_frame(mac_standin):
    hwnd = mac_standin.hwnd
    assert stream.latest(hwnd, 10.0) is not None, stream.route()
    image = desktop.capture_window(hwnd)
    frame = desktop.captured_frame(hwnd)
    assert frame is not None and desktop.captured_frame(hwnd + 1) is None
    assert np.array_equal(np.asarray(desktop.frame_image(hwnd, frame)), np.asarray(image))
    assert not desktop.fresh_frame(hwnd, stream.count(hwnd))  # (none newer than the newest)
    mac_standin.send("recolour")
    assert _until(lambda: desktop.fresh_frame(hwnd, frame.seq))
    assert _until(lambda: _close(_halves(canvas_in(desktop.capture_window(hwnd), hwnd, mac_standin.facts))[0], GREEN))
    assert desktop.captured_frame(hwnd).seq > frame.seq


def test_a_resized_stand_in_gives_frames_of_its_new_size(mac_standin, capsys):
    hwnd, facts = mac_standin.hwnd, mac_standin.facts
    assert stream.latest(hwnd, 10.0) is not None, stream.route()
    bar = facts["y"] - desktop.window_rect(hwnd)[1]  # (the title bar's height, the same after the resize)
    mac_standin.send("grow")
    assert _until(lambda: desktop.client_rect_on_screen(hwnd)[2:] == (400, 300 + bar))
    scale = desktop.backing_scale(hwnd)
    size = quartz.pixels_of((400, 300 + bar), scale)

    def grown(image) -> bool:  # (red up to x 160 of the canvas, blue from there, once it has drawn its new area)
        if image.size != size:
            return False
        pixels = np.asarray(image)[round(bar * scale):]
        return (_close(_colour(pixels[:, : round(150 * scale)]), RED)
                and _close(_colour(pixels[:, round(170 * scale):]), BLUE))

    assert _until(lambda: grown(desktop.capture_window(hwnd)))
    # (the stream made anew to the new size, `restart`: whether a frame comes for that alone, or with the next draw)
    alone = _until(lambda: stream.peek(hwnd).size == size, 3.0)
    if not alone:
        mac_standin.send("recolour")
    assert _until(lambda: stream.peek(hwnd).size == size), (stream.peek(hwnd).size, size)
    with capsys.disabled():
        print(f"\n::notice title=A resized window's frames::the stream made anew to {size} gave a frame of that size "
              f"{'by itself' if alone else 'only with the next draw'}", flush=True)


def _colour(pixels: np.ndarray) -> tuple[int, ...]:
    return tuple(int(v) for v in pixels.reshape(-1, 3).mean(0).round())


def test_the_stand_in_s_session_ends_with_it(mac_standin):
    hwnd = mac_standin.hwnd
    assert stream.latest(hwnd, 10.0) is not None, stream.route()
    session = stream._session
    mac_standin.proc.stdin.write("quit\n")
    mac_standin.proc.stdin.flush()
    mac_standin.proc.wait(10)
    assert _until(lambda: session.ended)
    assert session.error == "the window is gone" and not stream.live(hwnd) and stream.count(hwnd) is None
    assert stream.latest(hwnd, timeout=0.0) is None  # (not tried again at once)
    assert _until(lambda: not session._thread.is_alive())


def test_the_threads_of_ended_sessions_are_gone():
    """(Run last of the file: no session thread of these tests is left behind.)"""
    stream.close(wait=True)
    assert _until(lambda: not any(t.name.startswith("mac-stream-") and t.is_alive() for t in threading.enumerate()),
                  3.0)
