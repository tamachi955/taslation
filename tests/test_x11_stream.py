"""The viewer's frames on X11 (`taslation.capture.x11.stream`, stage 2 of the port): what needs no X server on every
system (an image's pixels as a frame's, the pipe that wakes a session's thread, the wait for the next frame, a frame
asked for anew, the answers where there is no X server), and - on the Linux workflow's Xvfb with openbox and picom - the
stand-in viewer of tests/test_x11_desktop.py read as the viewer is: its frames as it draws, a change told, the same
picture drawn again, a frame of a resized window, the capture cut from a frame, and its end with the window. Nothing is
sent to the X server but the tests' own windows' requests: no key, no click. (What it does as macOS's stream does - the
classes shared with Windows', the counts in memory, a frame asked anew once a size, a new interval taken up - is
tested for both in tests/test_capture_seam.py.)"""

from __future__ import annotations

import os
import threading
import time
import tkinter as tk

import numpy as np
import pytest
from conftest import needs_x
from standins import BLUE, GREEN, RED, _close, _colour, _halves, _until, quiet_count
from test_x11_desktop import standin  # noqa: F401 (the fixture)

from taslation import capture
from taslation.capture.x11 import desktop, stream, xlib


# ------------------------------------------------------------------ on every system
def test_an_image_s_pixels_as_a_frame_s():
    rows = np.zeros((2, 16), np.uint8)  # 3 pixels of 4 bytes a row, and 4 bytes of padding
    rows[0, 0:4] = [10, 20, 30, 7]
    image = xlib.XImage(width=3, height=2, bits_per_pixel=32, bytes_per_line=16, byte_order=xlib.LSB_FIRST,
                        data=rows.ctypes.data)
    bgra = xlib.bgra_of(image)  # (blue, green, red and the padding: a frame's order already)
    assert bgra.shape == (2, 3, 4) and np.shares_memory(bgra, rows)  # (the image's own buffer: no copy)
    assert bgra[0, 0].tolist() == [10, 20, 30, 255] and rows[0, 3] == 255  # (opaque: the padding made 255)
    rows[0, 3] = 7
    assert xlib.bgra_of(image, opaque=False)[0, 0].tolist() == [10, 20, 30, 7]  # (a 32-bit window's own alpha)
    image.byte_order = xlib.MSB_FIRST
    turned = xlib.bgra_of(image)
    assert not np.shares_memory(turned, rows) and turned[0, 0].tolist() == [7, 30, 20, 255]
    assert turned.flags.c_contiguous and rows[0, 3] == 7  # (a copy: the image left as it was)


def test_the_waker_s_pipe_is_poked_drained_and_closed_once():
    waker = xlib.Waker()
    waker.poke()
    waker.poke()
    assert os.read(waker.fileno(), 4096) == b"!!"
    waker.poke()
    waker.drain()  # (what came read: the next wait waits)
    waker.close()
    assert waker.fileno() == -1
    waker.close()  # (closed already: nothing)
    waker.poke()  # (nothing written anywhere)


def test_a_draw_is_taken_once_the_update_interval_is_past():
    assert stream.next_wait(False, 10.0, 10.0, 50) == stream.CHECK_S  # (nothing to take: Stop looked at)
    assert stream.next_wait(True, float("-inf"), 10.0, 50) == 0.0  # (the first frame: at once)
    assert stream.next_wait(True, 10.0, 10.02, 50) == pytest.approx(0.03)
    assert stream.next_wait(True, 10.0, 10.06, 50) == 0.0
    assert stream.next_wait(True, 10.0, 10.0, 1000) == stream.CHECK_S  # (Stop looked at meanwhile)


def test_without_an_x_server_there_is_no_frame_and_the_route_says_why(monkeypatch):
    monkeypatch.setattr(xlib, "_shared", None)
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.setattr(stream, "_session", None)
    assert stream.latest(5, timeout=0.0) is None and stream._session is None
    why = stream.route()
    assert why.startswith("XGetImage (") and ("DISPLAY" in why or "libX11" in why), why
    assert stream.count(5) is None and not stream.live(5) and stream.peek(5) is None and stream.secure(5) is None
    assert stream.last_change(5) is None and stream.arrived(5, 1) is None and stream.changed_at(5) is None
    assert not stream.restart(5, (8, 6))


def test_a_frame_asked_anew_is_waited_for_as_a_session_s_first(monkeypatch):
    """(The session's thread stood in for: it takes a first frame, then one each time it is asked.)"""

    def watch(self):
        self._arrived(np.zeros((2, 2, 4), np.uint8))
        while not self._stop.is_set():
            if self._now:
                self._now = False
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
    session.wake()  # (its pipe closed: nothing written anywhere)


def test_a_session_that_cannot_begin_ends_and_says_why(monkeypatch):
    monkeypatch.setattr(xlib, "_shared", None)
    monkeypatch.delenv("DISPLAY", raising=False)
    session = stream._Session(9)
    assert session.latest(2.0) is None and session.ended
    assert "DISPLAY" in session.error or "libX11" in session.error


# ------------------------------------------------------------------ on an X server: the stand-in viewer
def _until_frame(canvas: int, test, seconds: float = 8.0) -> bool:
    return _until(lambda: (frame := stream.peek(canvas)) is not None and test(frame), seconds)


@needs_x
def test_the_stand_in_s_frames_come_as_it_draws(standin):
    canvas = standin.facts["canvas"]
    changes: list[tuple[int, int]] = []

    def changed(hwnd: int, seq: int) -> None:
        changes.append((hwnd, seq))

    frame = stream.latest(canvas)
    assert frame is not None and frame.size == (standin.facts["width"], standin.facts["height"])
    left, right = _halves(frame.image())
    assert _close(left, RED) and _close(right, BLUE), (left, right)
    assert stream.live(canvas) and capture.frames_come(canvas) == (capture.stream is stream)
    assert stream.route() == stream.ROUTE and stream.count(canvas) >= 1
    stream.add_change_listener(changed)
    try:
        before = stream.last_change(canvas)
        standin.send("recolour")
        assert _until_frame(canvas, lambda f: _close(_halves(f.image())[0], GREEN))
        assert _until(lambda: any(hwnd == canvas for hwnd, _seq in changes))
        assert stream.last_change(canvas)[0] > before[0]
        held = stream.secure(canvas)
        assert held is not None and held.frame.seq <= stream.count(canvas) and held.change <= held.frame.seq
        same, seen = stream.same_count(canvas), len(changes)
        for _ in range(3):  # (the same picture drawn again: frames of the very bytes of the one before)
            standin.send("redraw")
            time.sleep(0.1)
        assert _until(lambda: stream.same_count(canvas) > same)
        assert stream.peek(canvas).same and len(changes) == seen  # (no change told for them)
    finally:
        stream.remove_change_listener(changed)


@needs_x
def test_the_capture_is_cut_from_the_newest_frame(standin):
    canvas = standin.facts["canvas"]
    image = desktop.capture_window(canvas)
    frame = desktop.captured_frame(canvas)
    assert frame is not None and desktop.captured_frame(canvas + 1) is None
    assert np.array_equal(np.asarray(desktop.frame_image(canvas, frame)), np.asarray(image))
    quiet = quiet_count(lambda: stream.count(canvas), lambda seq: desktop.fresh_frame(canvas, seq))
    assert quiet is not None and quiet >= frame.seq  # (none newer than the newest, where none came in between)
    standin.send("recolour")
    assert _until(lambda: desktop.fresh_frame(canvas, quiet))
    assert _close(_halves(desktop.capture_window(canvas))[0], GREEN)
    assert desktop.captured_frame(canvas).seq > quiet


@needs_x
def test_a_resized_stand_in_gives_frames_of_its_new_size(standin):
    canvas = standin.facts["canvas"]
    assert desktop.capture_window(canvas).size == (320, 240)
    standin.send("grow")
    assert _until(lambda: desktop.client_rect_on_screen(canvas)[2:] == (400, 300))

    def grown(image) -> bool:  # (red up to x 160, blue from there, once the stand-in has drawn its new area)
        pixels = np.asarray(image)
        return (image.size == (400, 300) and _close(_colour(pixels[:, :150]), RED)
                and _close(_colour(pixels[:, 170:]), BLUE))

    assert _until(lambda: grown(desktop.capture_window(canvas)))
    assert stream.peek(canvas).size == (400, 300)


@needs_x
def test_the_stand_in_s_session_ends_with_it(standin):
    canvas = standin.facts["canvas"]
    assert stream.latest(canvas) is not None
    session = stream._session
    standin.proc.stdin.write("quit\n")
    standin.proc.stdin.flush()
    standin.proc.wait(10)
    assert _until(lambda: session.ended)
    assert session.error == "the window is gone" and not stream.live(canvas) and stream.count(canvas) is None
    assert stream.latest(canvas, timeout=0.0) is None  # (not tried again at once)
    assert _until(lambda: not session._thread.is_alive())


@needs_x
def test_a_session_for_another_window_closes_the_one_before(standin, hidden_root):
    canvas = standin.facts["canvas"]
    assert stream.latest(canvas) is not None
    first = stream._session
    top = tk.Toplevel(hidden_root)
    top.withdraw()
    top.update()
    own = int(top.winfo_id())  # (a window of the test's own, never shown: its session takes no frame)
    try:
        assert stream.latest(own, timeout=0.2) is None
        assert _until(lambda: first.ended) and not stream.live(canvas) and stream._session.hwnd == own
        assert not stream._session.ended  # (it runs, waiting for the window to draw)
        stream.close(wait=True)
        assert stream._session is None
    finally:
        top.destroy()


def test_the_threads_of_ended_sessions_are_gone():
    """(Run last of the file: no session thread of these tests is left behind.)"""
    stream.close(wait=True)
    assert _until(lambda: not any(t.name.startswith("x11-stream-") and t.is_alive() for t in threading.enumerate()),
                  3.0)
