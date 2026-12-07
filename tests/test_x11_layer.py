"""TASlation's see-through window on X11 (`taslation.capture.x11.layer`, stage 2 of the port): what needs no X server on
every system (the left pane's opaque pixels as boxes, Windows' class with X11's answers in place of the system's, a
click on a pane told from its press and release, the panes' input regions, the windows over the viewer, no window
without an X server, and Windows' own drawing kept as it was), and - on the Linux workflow's Xvfb with openbox and
picom - the window over the stand-in viewer of tests/test_x11_desktop.py: a page's patch shown where the viewer shows
that page, left out under a window over the viewer, gone when the viewer shows another page; the side panes beside it
taking the pointer on their plates alone; the windows kept over the viewer brought to the front, and gone at the close.
Nothing is sent to the X server but the tests' own windows' requests and a request for the foreground: no key, no
click (where a press would go is asked of the server, not tried)."""

from __future__ import annotations

import tkinter as tk
from types import SimpleNamespace

import numpy as np
import pytest
from test_x11_desktop import (  # noqa: F401 (standin: the fixture)
    GREEN,
    RED,
    _close,
    _colour,
    _until,
    needs_x,
    standin,
)

from taslation import seethrough as st
from taslation.capture import seethrough as windows_layer
from taslation.capture.x11 import desktop, layer, stream, xlib

YELLOW = (250, 250, 50)
# what the system answers and does for the window: Windows' in the base class, X11's in its own
SEAMS = ("_viewer_state", "_viewer_boxes", "_peek", "_cursor", "_button", "_in_front", "_dpi_of", "_covers_of", "_put",
         "_unput", "_pane_put", "_pane_unput", "_hot_keys_here", "_take_key", "_let_key")


# ------------------------------------------------------------------ on every system
def test_a_pictures_opaque_pixels_as_boxes():
    picture = np.zeros((9, 12, 4), np.uint8)
    picture[1:4, 2:10, 3] = 255  # a plate ...
    picture[1, 2, 3] = picture[1, 9, 3] = 0  # ... with its top corners rounded
    picture[6:8, 0:5, 3] = 128  # another, half clear
    picture[6:8, 7:12, 3] = 255  # and one beside it
    boxes = layer.alpha_boxes(picture)
    covered = np.zeros((9, 12), bool)
    for left, top, right, bottom in boxes:
        assert not covered[top:bottom, left:right].any()  # (no two boxes share a pixel)
        covered[top:bottom, left:right] = True
    assert np.array_equal(covered, picture[:, :, 3] > 0) and len(boxes) == 4
    assert layer.alpha_boxes(np.zeros((3, 4, 4), np.uint8)) == []


def test_x11_s_window_is_windows_class_with_x11_s_answers():
    for name in SEAMS:
        assert callable(getattr(windows_layer.SeeThrough, name, None)), name  # (Windows' own, in the base class)
        assert name in layer.SeeThrough.__dict__, name  # (X11's in its place)
    assert issubclass(layer.SeeThrough, windows_layer.SeeThrough)
    assert layer.PaneWatch is windows_layer.PaneWatch and layer.describe_cover is windows_layer.describe_cover


def test_without_an_x_server_no_window_is_made_and_why_is_told(monkeypatch):
    monkeypatch.setattr(xlib, "_shared", None)
    monkeypatch.delenv("DISPLAY", raising=False)
    assert layer.SeeThrough.start() is None
    assert "DISPLAY" in layer.start_failure() or "libX11" in layer.start_failure()
    assert layer.cursor_pos() is None and not layer.button_down() and not layer.viewer_in_front(5)
    assert layer.virtual_screen() == (0, 0, 0, 0) and layer.viewer_dpi(5) == st.BASE_DPI


def test_a_click_on_a_pane_is_a_press_and_its_release_on_the_part_that_takes_the_pointer():
    over = layer.SeeThrough()
    over._pane_input = {"left": ((0, 0, 60, 20), (0, 40, 60, 60))}
    press, release = xlib.BUTTON_PRESS, xlib.BUTTON_RELEASE
    over._pane_event("left", press, 10, 10, 1)
    over._pane_event("left", release, 12, 11, 1)  # (on the plate it was pressed on)
    over._pane_event("left", press, 10, 10, 1)
    over._pane_event("left", release, 10, 30, 1)  # (let go between the plates: the viewer's there)
    over._pane_event("left", press, 10, 10, 1)
    over._pane_event("left", release, 500, 10, 1)  # (let go far off: the press's events are the pane's all along)
    over._pane_event("left", release, 10, 45, 1)  # (a release with no press on the pane: one begun on the viewer)
    over._pane_event("left", press, 10, 45, 3)
    over._pane_event("left", release, 10, 45, 3)  # (another button)
    over._pane_event("left", press, 10, 45, 4)  # (the wheel)
    over._pane_event("right", press, 10, 10, 1)
    over._pane_event("right", release, 10, 10, 1)  # (the right pane takes the pointer nowhere yet)
    assert [(side, x, y) for side, x, y, _at in over.take_clicks()] == [("left", 12, 11)]


class _Window:
    """An overlay window as the layer uses it, its calls kept."""

    def __init__(self, window: int) -> None:
        self.window, self.shown, self.calls = window, False, []

    def show(self, picture, at):
        self.shown = True
        self.calls.append(("show", picture.shape, tuple(at)))
        return True

    def move(self, at):
        self.calls.append(("move", tuple(at)))
        return True

    def hide(self):
        self.shown = False
        self.calls.append(("hide",))

    def raise_(self):
        self.calls.append(("raise",))

    def take(self, boxes):
        self.calls.append(("take", tuple(boxes)))
        return True


def test_the_panes_take_the_pointer_where_windows_would_and_move_with_the_viewer():
    over = layer.SeeThrough()
    over._overlays = {name: _Window(k) for k, name in enumerate(("lettering", "left", "right"), 1)}
    left = np.zeros((40, 30, 4), np.uint8)
    left[5:15, :, 3] = 255  # (one plate)
    over._pane_put("left", 2, left, (100, 50), (30, 40), True, True)
    assert over._overlays["left"].calls == [("show", (40, 30, 4), (100, 50)), ("take", ((0, 5, 30, 15),))]
    right = np.full((20, 20, 4), 255, np.uint8)
    over._pane_want["right"] = (7, right, (0, 0, 20, 20), ((2, 2, 8, 8),))
    over._pane_put("right", 3, right, (300, 50), (20, 20), True, True)
    assert over._overlays["right"].calls[-1] == ("take", ((2, 2, 8, 8),))  # (its plates alone)
    over._pane_put("right", 3, right, (310, 60), (20, 20), False, False)
    assert over._overlays["right"].calls[-1] == ("move", (310, 60))  # (the same picture: moved)
    over._pane_unput("right", 3)
    assert over._overlays["right"].calls[-1] == ("hide",)
    picture = np.zeros((10, 10, 4), np.uint8)
    assert over._put(0, picture, (5, 6), (10, 10), True, False)
    assert over._overlays["lettering"].calls == [("show", (10, 10, 4), (5, 6))]
    assert over._overlays["left"].calls[-1] == ("raise",)  # (the pane on show over the lettering shown anew)
    assert over._put(0, picture, (7, 8), (10, 10), False, True)
    assert over._overlays["lettering"].calls[-1] == ("move", (7, 8))
    over._unput()
    assert over._overlays["lettering"].calls[-1] == ("hide",)


def test_the_windows_over_the_viewer_that_meet_its_page(monkeypatch):
    above = [(11, (0, 0, 50, 50)), (12, (400, 400, 500, 500)), (13, (90, 90, 120, 120))]
    asked = []
    monkeypatch.setattr(desktop, "windows_above", lambda hwnd, own: asked.append((hwnd, own)) or above)
    hwnds: list[int] = []
    assert layer.cover_rects(5, (40, 40, 300, 300), {7, 8}, hwnds) == [(0, 0, 50, 50), (90, 90, 120, 120)]
    assert hwnds == [11, 13] and asked == [(5, frozenset({7, 8}))]


def test_windows_own_drawing_of_the_panes_and_the_lettering_is_as_it_was(monkeypatch):
    """(Windows' class: the system's part of the drawing moved to methods of their own, `SEAMS`, unchanged.)"""
    done = []
    monkeypatch.setattr(windows_layer, "_make_dib", lambda size: (1, 2, 3, np.zeros((size[1], size[0], 4), np.uint8)))
    monkeypatch.setattr(windows_layer, "_free_dib", lambda dib: done.append("free"))
    monkeypatch.setattr(windows_layer, "_layered", lambda hwnd, dc, at, size: done.append(("layered", hwnd, at)) or 1)
    monkeypatch.setattr(windows_layer, "_raise", lambda hwnd, at=None: done.append(("raise", hwnd, at)))
    user32 = SimpleNamespace(ShowWindow=lambda h, how: done.append(("show", h)) or 1)
    monkeypatch.setattr(windows_layer, "_user32", user32, raising=False)
    over = windows_layer.SeeThrough()
    over.hwnd, over.panes = 5, {"left": 6}
    over._pane_shown = {"left": (1, (0, 0), (2, 2)), "right": None}
    over._pane_put("left", 6, np.zeros((2, 2, 4), np.uint8), (10, 20), (2, 2), True, True)
    assert done == [("layered", 6, (10, 20)), "free", ("show", 6), ("raise", 6, None)]
    done.clear()
    over._pane_put("left", 6, np.zeros((2, 2, 4), np.uint8), (30, 20), (2, 2), False, False)
    assert done == [("raise", 6, (30, 20))]
    done.clear()
    assert over._put(9, np.zeros((2, 2, 4), np.uint8), (1, 2), (2, 2), True, False)
    assert done == [("layered", 5, (1, 2)), ("show", 5), ("raise", 5, None), ("raise", 6, None)]
    done.clear()
    over._unput()
    over._pane_unput("left", 6)
    assert done == [("show", 5), ("show", 6)]


# ------------------------------------------------------------------ on an X server: over the stand-in viewer
def _on_screen(f: dict, box: st.Box) -> tuple[int, ...]:
    """The colour on the screen of *box* of the stand-in's canvas (its edges left out)."""
    left, top, right, bottom = box
    pixels = np.asarray(desktop.capture_screen_rect(f["x"] + left, f["y"] + top, right - left, bottom - top))
    return _colour(pixels[3:-3, 3:-3])


@pytest.fixture
def see_through(standin):
    """The stand-in's frames coming (`stream`) and the see-through window following it."""
    canvas = standin.facts["canvas"]
    assert stream.latest(canvas) is not None
    over = layer.SeeThrough.start()
    assert over is not None, layer.start_failure()
    try:
        over.follow(canvas)
        yield SimpleNamespace(over=over, canvas=canvas, facts=standin.facts, standin=standin)
    finally:
        over.close()


def _present_patch(see) -> st.Box:
    """A yellow patch of the page the stand-in shows now, handed over; its box."""
    rgb = np.asarray(desktop.capture_window(see.canvas))
    height, width = rgb.shape[:2]
    box = (20, 40, 60, 70)
    bgra = np.zeros((box[3] - box[1], box[2] - box[0], 4), np.uint8)
    bgra[:] = (YELLOW[2], YELLOW[1], YELLOW[0], 255)
    see.over.present(1, (width, height), (st.Patch(box, bgra),), True, st.page_sign(rgb, (0, 0, width, height)))
    return box


@needs_x
def test_a_page_s_patch_shows_over_the_page_it_was_made_for(hidden_root, see_through):
    over, f = see_through.over, see_through.facts
    windows = over.own_windows()
    assert len(windows) == 3 and over.hwnd in windows
    assert not any(w.hwnd in windows for w in desktop.list_windows(True))  # (no window of the list)
    box = _present_patch(see_through)
    assert _until(lambda: over.shown() is not None), over.why_not_shown()
    serial, drawn, origin, size = over.shown()
    assert drawn == (0,) and origin == (f["x"], f["y"]) and size == (f["width"], f["height"])
    assert _until(lambda: _close(_on_screen(f, box), YELLOW)), _on_screen(f, box)
    assert _close(_on_screen(f, (80, 40, 140, 100)), RED)  # (clear elsewhere: the viewer shows)
    with xlib.shared().use() as c:  # (click-through: a press there would reach the stand-in)
        assert c.child_at(f["x"] + 30, f["y"] + 50) not in windows

    cover = tk.Toplevel(hidden_root, background="#000000")  # (a window over the viewer, on the patch)
    cover.geometry(f"60x60+{f['x'] + 10}+{f['y'] + 30}")
    cover.attributes("-topmost", True)
    cover.update()
    try:
        assert _until(lambda: over.why_not_shown().get("covered") == (0,)), over.why_not_shown()
        assert over.shown() is None
    finally:
        cover.destroy()
        hidden_root.update()
    assert _until(lambda: over.shown() is not None), over.why_not_shown()

    see_through.standin.send("recolour")  # (another page: the patch is not of it)
    assert _until(lambda: over.shown() is None), over.why_not_shown()
    assert _until(lambda: _close(_on_screen(f, box), GREEN)), _on_screen(f, box)
    assert over.why_not_shown().get("hidden") == "" and over.look_key() is None


@needs_x
def test_the_panes_lie_beside_the_page_taking_the_pointer_on_their_plates_alone(see_through):
    over, f = see_through.over, see_through.facts
    left = np.zeros((80, 60, 4), np.uint8)
    left[0:20] = (40, 40, 40, 255)  # two plates, a clear row between them
    left[40:60] = (40, 40, 40, 255)
    right = np.full((50, 50, 4), 255, np.uint8)  # (white all over, taking the pointer on its plate alone)
    over.set_panes((left, (200, 20, 260, 100)), (right, (100, 150, 150, 200), ((0, 0, 20, 20),)))
    assert _until(lambda: over.pane_shown("left") is not None and over.pane_shown("right") is not None)
    x, y = f["x"], f["y"]
    assert over.pane_shown("left") == (x + 200, y + 20, x + 260, y + 100)
    assert _until(lambda: _close(_on_screen(f, (200, 20, 260, 40)), (40, 40, 40)))
    with xlib.shared().use() as c:
        assert c.child_at(x + 210, y + 30) == over.panes["left"]  # (a plate)
        assert c.child_at(x + 210, y + 50) not in over.own_windows()  # (between the plates: the viewer's)
        assert c.child_at(x + 105, y + 155) == over.panes["right"]  # (the right pane's plate)
        assert c.child_at(x + 140, y + 190) not in over.own_windows()  # (the rest of it: the viewer's)
    over.set_panes(None, None)
    assert _until(lambda: over.pane_shown("left") is None and over.pane_shown("right") is None)
    with xlib.shared().use() as c:
        assert c.child_at(x + 210, y + 30) not in over.own_windows()


@needs_x
def test_the_windows_stay_over_the_viewer_brought_to_the_front_and_go_at_the_close(see_through):
    over, f = see_through.over, see_through.facts
    box = _present_patch(see_through)
    assert _until(lambda: over.shown() is not None), over.why_not_shown()
    viewer = see_through.standin.window.hwnd
    desktop.give_foreground(viewer)  # (the window manager raises its frame: over every window, perhaps)
    assert _until(lambda: desktop.foreground_window() == viewer)
    assert _until(lambda: not desktop.any_under([over.hwnd], see_through.canvas))
    assert _until(lambda: _close(_on_screen(f, box), YELLOW)), _on_screen(f, box)
    windows = over.own_windows()
    over.close()
    assert over.hwnd == 0 and over.panes == {}

    def gone() -> bool:
        with xlib.shared().use() as c:
            return all(c.attributes(w) is None for w in windows)  # (gone with their connections)

    assert _until(gone)
    assert _until(lambda: _close(_on_screen(f, box), RED)), _on_screen(f, box)
