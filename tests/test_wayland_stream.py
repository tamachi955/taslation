"""The shared window's frames in a Wayland session (`capture.wayland.stream`) and GStreamer's part of them
(`capture.wayland.gst`), with a share and a pipeline of the tests' own: no portal, no PipeWire, no GStreamer."""

from __future__ import annotations

import ast
import logging
import os
import threading
from pathlib import Path

import numpy as np
import pytest

import taslation
from taslation.capture.wayland import gst, portal, stream
from wayland_fakes import wait

WINDOW = stream.SHARED_WINDOW


class FakeSource:
    """A share as `portal.ScreenCast` gives it: `start` (Refused where *refuse* says why), `closed`, `close`, `remote`
    (a new connection: a pipe's end of its own, kept in *remotes*). *fd*: the share's own connection (-1: none)."""

    made: list["FakeSource"] = []
    refuse = ""
    fd = -1
    remotes: list[int] = []

    def __init__(self) -> None:
        self.shared: portal.Shared | None = None
        self.starts = 0
        self.ended = False
        self.closed_by_us = False
        FakeSource.made.append(self)

    def start(self, stop=None) -> portal.Shared:
        if self.shared is not None and not self.ended:
            return self.shared
        self.starts += 1
        if FakeSource.refuse:
            raise portal.Refused(FakeSource.refuse)
        self.shared = portal.Shared(42, FakeSource.fd, (640, 480))
        return self.shared

    def remote(self) -> int:
        read, write = os.pipe()
        os.close(write)
        FakeSource.remotes.append(read)
        return read

    def closed(self) -> bool:
        return self.ended

    def close(self) -> None:
        self.closed_by_us = True
        self.shared = None


class FakePipeline:
    """A pipeline as `gst.Pipeline` is: frames handed out as the test queues them, an end said where it is set; the
    format its source negotiates as *formats* says, asked for an alpha or not ("": none, and no frame); with
    *refuse_alpha*, a pipeline asking for an alpha ends so before any frame."""

    made: list["FakePipeline"] = []
    frames: list[np.ndarray] = []
    why = ""
    formats = {True: "BGRA", False: "BGRx"}
    refuse_alpha = ""

    def __init__(self, node: int, fd: int = -1, alpha: bool = False) -> None:
        self.node, self.fd, self.alpha, self.closed = node, fd, alpha, False
        self.lock = threading.Lock()
        FakePipeline.made.append(self)

    def _refused(self) -> bool:
        return self.alpha and bool(FakePipeline.refuse_alpha or not FakePipeline.formats[True])

    def pull(self, timeout: float, take) -> bool:
        with self.lock:
            frame = FakePipeline.frames.pop(0) if FakePipeline.frames and not self._refused() else None
        if frame is None:
            threading.Event().wait(min(timeout, 0.01))
            return False
        take(frame)
        return True

    def ended(self) -> str:
        return (FakePipeline.refuse_alpha if self.alpha else "") or FakePipeline.why

    def source_format(self) -> str:
        return FakePipeline.formats[self.alpha]

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def share(monkeypatch, tmp_path):
    monkeypatch.setattr(stream, "SOURCE", FakeSource)
    monkeypatch.setattr(stream.gst, "Pipeline", FakePipeline)
    monkeypatch.setattr(stream.gst, "missing", lambda: [])
    monkeypatch.setattr(stream, "_update_ms", 1)
    monkeypatch.setattr(stream, "_state_dir", lambda: tmp_path)
    FakeSource.made, FakeSource.refuse, FakeSource.fd, FakeSource.remotes = [], "", -1, []
    FakePipeline.made, FakePipeline.frames, FakePipeline.why = [], [], ""
    FakePipeline.formats, FakePipeline.refuse_alpha = {True: "BGRA", False: "BGRx"}, ""
    yield
    stream.close(wait=True)
    stream.close_share()
    stream._set_state(stream.IDLE)
    stream._fresh, stream._restarted = False, None
    stream._share_of, stream._no_alpha, stream._fd_taken, stream._format = None, "", False, ""
    stream._format_noted = False


def picture(value: int) -> np.ndarray:
    return np.full((480, 640, 4), value, np.uint8)


def test_the_shared_windows_frames_come_into_the_session(share):
    FakePipeline.frames = [picture(10), picture(10), picture(20)]
    first = stream.latest(WINDOW, timeout=2.0)
    assert first is not None and first.bgra.shape == (480, 640, 4)
    assert wait(lambda: stream.count(WINDOW) == 3)
    assert stream.same_count(WINDOW) == 1 and stream.peek(WINDOW).bgra[0, 0, 0] == 20
    assert stream.sharing() == (stream.SHARING, "") and stream.shared().size == (640, 480)
    assert FakePipeline.made[0].node == 42 and FakePipeline.made[0].fd == -1
    assert stream.live(WINDOW) and stream.route() == stream.ROUTE
    # a session closed (a change of viewer) and started again reads the same share: no new start, no dialog
    stream.close(WINDOW, wait=True)
    assert FakePipeline.made[0].closed
    FakePipeline.frames = [picture(30)]
    assert stream.latest(WINDOW, timeout=2.0) is not None
    assert len(FakeSource.made) == 1 and FakeSource.made[0].starts == 1


def test_a_declined_share_waits_for_the_person_to_ask_again(share):
    FakeSource.refuse = portal.DECLINED
    assert stream.latest(WINDOW, timeout=0.5) is None
    assert wait(lambda: stream.sharing()[0] == stream.DECLINED)
    starts = FakeSource.made[0].starts
    stream._session.ended_at = float("-inf")  # (whatever time has passed: no new start without the person)
    assert stream.latest(WINDOW, timeout=0.2) is None and FakeSource.made[0].starts == starts
    assert "did not share" in stream.route()
    FakeSource.refuse = ""
    FakePipeline.frames = [picture(5)]
    stream.share_again()
    assert stream.sharing()[0] == stream.IDLE
    assert stream.latest(WINDOW, timeout=2.0) is not None
    assert FakeSource.made[0].closed_by_us and len(FakeSource.made) == 2  # (a new share)


def test_a_share_the_person_stopped_ends_the_session_and_is_not_started_again(share):
    FakePipeline.frames = [picture(1)]
    assert stream.latest(WINDOW, timeout=2.0) is not None
    FakeSource.made[0].ended = True  # (the portal's Closed)
    assert wait(lambda: stream.sharing()[0] == stream.STOPPED)
    assert wait(lambda: not stream.live(WINDOW))
    assert stream._session.error == "the window is no longer shared"
    assert "no longer shared" in stream.route()


def test_a_stream_that_ends_just_before_its_share_is_told_ended_is_a_stopped_share(share):
    FakePipeline.frames = [picture(1)]
    assert stream.latest(WINDOW, timeout=2.0) is not None
    FakePipeline.why = "the stream ended"  # (the stream's end first, the portal's Closed a moment later)
    threading.Timer(0.15, lambda: setattr(FakeSource.made[0], "ended", True)).start()
    assert wait(lambda: not stream.live(WINDOW))
    assert stream.sharing()[0] == stream.STOPPED and stream._session.error == "the window is no longer shared"


def test_a_refusal_says_why_and_a_pipeline_that_ends_is_tried_again_on_the_same_share(share, monkeypatch):
    FakeSource.refuse = portal.NO_WINDOW_SOURCE
    assert stream.latest(WINDOW, timeout=0.3) is None
    assert wait(lambda: stream.sharing() == (stream.REFUSED, portal.NO_WINDOW_SOURCE))
    stream.share_again()
    FakeSource.refuse = ""
    FakePipeline.frames = [picture(1)]
    assert stream.latest(WINDOW, timeout=2.0) is not None
    FakePipeline.why = "the stream ended"
    assert wait(lambda: not stream.live(WINDOW))
    assert stream.sharing()[0] == stream.SHARING  # (the share itself goes on)
    monkeypatch.setattr(stream, "RETRY_S", 0.0)
    FakePipeline.why, FakePipeline.frames = "", [picture(2)]
    assert stream.latest(WINDOW, timeout=2.0) is not None and FakeSource.made[-1].starts == 1


def test_without_gstreamer_no_session_and_the_route_says_what_is_missing(monkeypatch):
    monkeypatch.setattr(stream.gst, "missing", lambda: ["pipewiresrc"])
    assert not stream._available() and stream._why == "GStreamer's pipewiresrc missing"
    monkeypatch.setattr(stream.gst, "missing", lambda: ["GStreamer's library libgstreamer-1.0.so.0 is not installed"])
    assert stream.route() == "no frames (GStreamer's library libgstreamer-1.0.so.0 is not installed)"


def test_the_pipeline_reads_the_portals_remote_or_the_sessions_daemon_and_asks_for_an_alpha_first():
    assert gst.description(42, 7) == ("pipewiresrc name=source path=42 always-copy=true fd=7 ! videoconvert ! "
                                      "video/x-raw,format=BGRA ! appsink name=sink max-buffers=1 drop=true sync=false "
                                      "emit-signals=false")
    assert " fd=" not in gst.description(42, -1)
    assert gst.description(42, -1, alpha=True) == (
        "pipewiresrc name=source path=42 always-copy=true ! video/x-raw,format=(string){BGRA,RGBA,ARGB,ABGR} ! "
        "videoconvert ! video/x-raw,format=BGRA ! appsink name=sink max-buffers=1 drop=true sync=false "
        "emit-signals=false")
    assert all(stream.carries_alpha(name) for name in gst.ALPHA_FORMATS)


# ------------------------------------------------------------------ the format, the alpha, the pipeline made anew
def test_the_format_is_told_before_the_frame_is_delivered_logged_once_and_kept_for_doctor(share, tmp_path, caplog):
    caplog.set_level(logging.INFO, logger=stream.LOG.name)
    told: list[str] = []

    def listener(hwnd: int, seq: int) -> None:
        told.append(stream.source_format())

    stream.add_listener(listener)
    try:
        FakePipeline.frames = [picture(10), picture(20)]
        first = stream.latest(WINDOW, timeout=2.0)
        assert first is not None and stream.source_format() == "BGRA"  # (no frame before its format: no race)
        assert wait(lambda: len(told) == 2)
    finally:
        stream.remove_listener(listener)
    assert told == ["BGRA", "BGRA"] and FakePipeline.made[0].alpha
    lines = [r.getMessage() for r in caplog.records if "the shared window's frames" in r.getMessage()]
    assert lines == ["the shared window's frames: BGRA - with an alpha: the full-screen rule looks at the window's "
                     "edges too"]
    assert stream.kept_format() == "BGRA" and (tmp_path / stream.FORMAT_FILE).read_text("ascii") == "BGRA\n"
    (tmp_path / stream.FORMAT_FILE).write_text("BGRA; rm -rf\n", "ascii")
    assert stream.kept_format() == ""  # (a name alone is read back)
    assert stream.alpha_line("BGRx") == "no alpha: the full-screen rule judges the frame's size alone"


@pytest.mark.parametrize("how", ["ended", "nothing negotiated"])
def test_a_compositor_that_sends_no_alpha_is_read_in_its_own_format_for_the_rest_of_the_share(share, monkeypatch,
                                                                                             caplog, how):
    caplog.set_level(logging.INFO, logger=stream.LOG.name)
    monkeypatch.setattr(stream, "NEGOTIATE_S", 0.2)
    if how == "ended":
        FakePipeline.refuse_alpha = "Internal data stream error: not-negotiated"
    else:
        FakePipeline.formats = {True: "", False: "BGRx"}
    FakePipeline.frames = [picture(10)]
    assert stream.latest(WINDOW, timeout=3.0) is not None
    assert [p.alpha for p in FakePipeline.made] == [True, False] and FakePipeline.made[0].closed
    assert stream.source_format() == "BGRx" and stream.kept_format() == "BGRx"
    why = "Internal data stream error: not-negotiated" if how == "ended" else "no format negotiated within 0.2 s"
    assert stream._no_alpha == why
    assert f"BGRx - no alpha: the full-screen rule judges the frame's size alone (the compositor sends no format " \
           f"with an alpha: {why})" in caplog.text
    assert FakeSource.made[0].starts == 1  # (the same share: no dialog)
    # the share's next session asks for the alpha no more; a new share asks again
    stream.close(WINDOW, wait=True)
    FakePipeline.frames = [picture(11)]
    assert stream.latest(WINDOW, timeout=2.0) is not None and FakePipeline.made[-1].alpha is False
    stream.close(WINDOW, wait=True)
    FakePipeline.refuse_alpha, FakePipeline.formats = "", {True: "BGRA", False: "BGRx"}
    stream.share_again()
    FakePipeline.frames = [picture(12)]
    assert stream.latest(WINDOW, timeout=2.0) is not None and FakePipeline.made[-1].alpha is True
    assert stream.source_format() == "BGRA" and len(FakeSource.made) == 2


def test_a_pipeline_without_a_first_frame_is_made_anew_and_one_with_frames_never_is(share, monkeypatch):
    """A compositor sends a new consumer a frame at once: a pipeline with none FIRST_FRAME_S after it was made is made
    anew on the same share - no dialog, the session going on. A pipeline that has taken frames is kept however long
    the window stands still (a still window sends none, by design)."""
    monkeypatch.setattr(stream, "FIRST_FRAME_S", 0.3)
    before, without = stream.renewals(), stream.renewals(stream.NO_FIRST_FRAME, had_frames=False)
    with_frames = stream.renewals(had_frames=True)
    assert stream.latest(WINDOW, timeout=0.1) is None  # (the stream gives nothing yet)
    session = stream._session
    assert wait(lambda: len(FakePipeline.made) == 2)  # (none FIRST_FRAME_S after it was made: made anew)
    assert wait(lambda: stream.renewals() == before + 1)
    assert FakePipeline.made[0].closed and stream._session is session
    assert stream.renewals(stream.NO_FIRST_FRAME, had_frames=False) == without + 1  # (counted by why)
    FakePipeline.frames = [picture(10)]
    assert wait(lambda: stream.count(WINDOW) == 1)
    threading.Event().wait(1.0)  # (the window still for over three times FIRST_FRAME_S: the pipeline kept)
    assert len(FakePipeline.made) == 2 and stream.renewals() == before + 1 and not FakePipeline.made[1].closed
    assert stream.renewals(had_frames=True) == with_frames  # (no pipeline with frames made anew)
    assert len(FakeSource.made) == 1 and FakeSource.made[0].starts == 1 and stream.sharing()[0] == stream.SHARING


def test_a_pipeline_asked_for_without_a_first_frame_is_made_anew_once_more_within_the_capture_s_wait(share,
                                                                                                      monkeypatch):
    """A pipeline made anew when asked (Translate) that takes no first frame - its source took a buffer without memory
    (ci/linux-56) - is made anew once more ASKED_FIRST_FRAME_S after it was made, counted as one without a first
    frame; the one after it waits FIRST_FRAME_S again, and its first frame is the one `latest` waited for."""
    monkeypatch.setattr(stream, "ASKED_FIRST_FRAME_S", 0.3)
    monkeypatch.setattr(stream, "FIRST_FRAME_S", 30.0)
    FakePipeline.frames = [picture(10)]
    assert stream.latest(WINDOW, timeout=2.0) is not None
    without = stream.renewals(stream.NO_FIRST_FRAME, had_frames=False)
    asked = stream.renewals(stream.ASKED, had_frames=True)
    assert stream.renew(WINDOW)
    assert wait(lambda: len(FakePipeline.made) == 2)
    threading.Event().wait(0.1)
    assert len(FakePipeline.made) == 2  # (not before ASKED_FIRST_FRAME_S)
    assert wait(lambda: len(FakePipeline.made) == 3)  # (none ASKED_FIRST_FRAME_S after: made anew once more)
    assert wait(lambda: stream.renewals(stream.NO_FIRST_FRAME, had_frames=False) == without + 1)
    assert stream.renewals(stream.ASKED, had_frames=True) == asked + 1 and FakePipeline.made[1].closed
    threading.Event().wait(0.8)  # (the third waits FIRST_FRAME_S: kept)
    assert len(FakePipeline.made) == 3 and not FakePipeline.made[2].closed
    threading.Timer(0.1, lambda: FakePipeline.frames.append(picture(20))).start()
    newest = stream.latest(WINDOW, timeout=2.0)  # (`renew`'s ask, waited for from then on: within SHARE_WAIT_S)
    assert newest is not None and newest.seq == 2 and int(newest.bgra[0, 0, 0]) == 20
    assert len(FakeSource.made) == 1 and FakeSource.made[0].starts == 1


def test_a_pipeline_is_made_anew_when_asked_the_session_and_its_newest_frame_going_on(share):
    """`renew` (the person's Translate, `capture.frames_anew`; the tests where a compositor sends a running stream no
    frame): the running session's pipeline made anew on the same share, counted as asked, with frames, its count going
    on, its first frame waited for by `latest`, one of the very bytes of the newest the same frame (no change), another
    picture a change; nothing where no session runs."""
    changes: list[int] = []

    def changed(hwnd: int, seq: int) -> None:
        changes.append(seq)

    assert not stream.renew(WINDOW)  # (no session yet)
    stream.add_change_listener(changed)
    try:
        FakePipeline.frames = [picture(10)]
        assert stream.latest(WINDOW, timeout=2.0) is not None
        session, before = stream._session, stream.renewals(stream.ASKED, had_frames=True)
        assert stream.renew(WINDOW) and not stream.renew(WINDOW + 1)
        assert wait(lambda: len(FakePipeline.made) == 2)
        assert wait(lambda: stream.renewals(stream.ASKED, had_frames=True) == before + 1)
        assert FakePipeline.made[0].closed and stream._session is session
        threading.Timer(0.3, lambda: FakePipeline.frames.append(picture(10))).start()  # (the window still: the new
        newest = stream.latest(WINDOW, timeout=2.0)  # pipeline's first frame is the same picture, waited for)
        assert newest is not None and newest.seq == 2 and stream.count(WINDOW) == 2
        assert stream.same_count(WINDOW) == 1 and changes == [1]
        assert stream.renew(WINDOW)
        assert wait(lambda: len(FakePipeline.made) == 3)
        FakePipeline.frames = [picture(20)]  # (another picture: a change)
        assert wait(lambda: changes == [1, 3])
    finally:
        stream.remove_change_listener(changed)
    assert len(FakeSource.made) == 1 and FakeSource.made[0].starts == 1 and stream.sharing()[0] == stream.SHARING
    stream.close(WINDOW, wait=True)
    assert not stream.renew(WINDOW)  # (none running)


def drawn(box: tuple[int, int, int, int], value: int) -> np.ndarray:
    """A frame of an output-sized stream with an alpha: the window's pixels *value* opaque in *box*, the rest clear."""
    frame = np.zeros((480, 640, 4), np.uint8)
    left, top, right, bottom = box
    frame[top:bottom, left:right] = (value, value, value, 255)
    return frame


def test_a_window_frame_drawn_cut_by_the_frame_s_edge_is_held_and_the_stream_made_anew(share, caplog):
    """A frame whose drawn part is the last one's cut by the frame's edge (ci/linux-63 and -65: GNOME's first frame of
    an X11 client's still window after a move) is not handed on - neither the newest nor counted -: the pipeline is
    made anew (counted as CUT, with frames), `latest` waits for its first frame, which is handed on whatever it is, so
    that a cut is never waited out. A window made smaller, maximised or back is handed on as it comes."""
    caplog.set_level(logging.INFO, logger=stream.LOG.name)
    whole = (14, 12, 414, 312)
    FakePipeline.frames = [drawn(whole, 10)]
    assert stream.latest(WINDOW, timeout=2.0) is not None
    session, cut = stream._session, stream.renewals(stream.CUT, had_frames=True)
    FakePipeline.frames.append(drawn((0, 0, 380, 285), 10))  # (its top left cut: drawn at the frame's corner)
    assert wait(lambda: len(FakePipeline.made) == 2)
    assert wait(lambda: stream.renewals(stream.CUT, had_frames=True) == cut + 1)
    assert stream.count(WINDOW) == 1 and int(stream.peek(WINDOW).bgra[20, 20, 0]) == 10  # (held: the whole one stays)
    assert session.cuts == 1 and stream._session is session and FakePipeline.made[0].closed
    assert any("cut by the frame's edge" in r.getMessage() for r in caplog.records)
    threading.Timer(0.2, lambda: FakePipeline.frames.append(drawn((0, 0, 380, 285), 20))).start()
    newest = stream.latest(WINDOW, timeout=2.0)  # (waited for: the new pipeline's first frame, handed on as it is)
    assert newest is not None and newest.seq == 2 and int(newest.bgra[5, 5, 0]) == 20 and session.cuts == 1
    FakePipeline.frames.append(drawn((0, 0, 400, 300), 30))  # (grown again from the cut: handed on)
    assert wait(lambda: stream.count(WINDOW) == 3)
    for box, value in (((0, 0, 300, 200), 40), ((0, 0, 640, 460), 50), ((4, 4, 500, 400), 60)):
        FakePipeline.frames.append(drawn(box, value))  # (smaller away from the edges, maximised, back: as they come)
        assert wait(lambda: int(stream.peek(WINDOW).bgra[100, 100, 0]) == value), box
    assert session.cuts == 1 and len(FakePipeline.made) == 2 and stream.renewals(stream.CUT) == cut + 1


def test_each_pipeline_after_the_shares_first_gets_a_connection_of_its_own(share):
    own_read, own_write = os.pipe()
    FakeSource.fd = own_read
    try:
        FakePipeline.frames = [picture(10)]
        assert stream.latest(WINDOW, timeout=2.0) is not None
        stream.close(WINDOW, wait=True)  # (a change of viewer: the session started again on the same share)
        FakePipeline.frames = [picture(11)]
        assert stream.latest(WINDOW, timeout=2.0) is not None
        assert FakePipeline.made[0].fd == own_read and FakePipeline.made[1].fd == FakeSource.remotes[0]
        stream.close(WINDOW, wait=True)
        assert all(p.closed for p in FakePipeline.made)
        for fd in FakeSource.remotes:  # (each the pipeline's own: closed with it)
            with pytest.raises(OSError):
                os.fstat(fd)
        os.fstat(own_read)  # (the share's own stays the source's, closed with the share)
    finally:
        stream.close(wait=True)
        stream.close_share()
        for fd in (own_read, own_write):
            try:
                os.close(fd)
            except OSError:
                pass


def test_the_wayland_parts_import_no_binding_of_glib_or_wayland():
    """The program runs in a virtual environment, which sees no system package: GLib's and libwayland's bindings
    (PyGObject's ``gi``, ``dbus``, ``pywayland``, ``jeepney``) are never imported by these modules."""
    folder = Path(taslation.__file__).parent / "capture" / "wayland"
    banned = {"gi", "dbus", "pywayland", "jeepney", "pydbus", "dasbus"}
    found = []
    for path in sorted(folder.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) and node.level == 0 else []
            found += [f"{path.name}: {n}" for n in names if n.split(".")[0] in banned]
    assert len(list(folder.glob("*.py"))) >= 7 and found == []
