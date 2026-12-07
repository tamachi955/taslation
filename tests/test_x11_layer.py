"""TASlation's see-through window on X11 (`taslation.capture.x11.layer`, stage 2 of the port): what needs no X server on
every system (the left pane's opaque pixels as boxes, Windows' class with X11's answers in place of the system's, a
click on a pane told from its press and release, the panes' input regions, the windows over the viewer, no window
without an X server, Windows' own drawing kept as it was, and editing on the page: where the page takes the pointer,
the presses, drags, releases and other buttons of the lettering's window, a press left held, the thread's wait), and -
on the Linux workflow's Xvfb with openbox and picom - the window over the stand-in viewer of tests/test_x11_desktop.py:
a page's patch shown where the viewer shows that page, left out under a window over the viewer, gone when the viewer
shows another page; the side panes beside it taking the pointer on their plates alone; the windows kept over the viewer
brought to the front, and gone at the close; while editing, the whole page taking the pointer but a window over it.
Nothing is sent to the X server but the tests' own windows' requests and a request for the foreground: no key, no
click (where a press would go is asked of the server, not tried)."""

from __future__ import annotations

import os
import time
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
         "_unput", "_pane_put", "_pane_unput", "_hot_keys_here", "_take_key", "_let_key", "_mouse_take", "_set_cursor",
         "_edit_held", "_wait", "_poke", "_pump", "_wake_viewer", "_sizing_tick")
A, B = (100, 100, 200, 160), (300, 100, 380, 160)  # two regions' boxes on a page (as tests/test_see_edit.py's)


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
    assert over._overlays["lettering"].calls == [("take", ()), ("show", (10, 10, 4), (5, 6))]  # (click-through)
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


def test_the_viewer_s_dpi_is_the_desktop_s_for_the_whole_screen(monkeypatch):
    dpi = {"now": 144}
    monkeypatch.setattr(desktop, "screen_dpi", lambda: dpi["now"])
    assert layer.viewer_dpi(5) == 144 and layer.viewer_dpi(0) == st.BASE_DPI  # (no window: as on Windows)
    dpi["now"] = None  # (the desktop sets none: what the programs draw at then)
    assert layer.viewer_dpi(5) == st.BASE_DPI


def test_a_press_on_the_viewer_s_frame_edge_hides_the_panes_until_the_release(monkeypatch):
    """Windows' rule on X11's frame (`desktop.sized_at`, asked as the first look finds the button down: the window
    manager takes that press itself): the panes hide from the press on and are placed again at the release."""
    asked = []
    edge = {"on": True}
    monkeypatch.setattr(desktop, "sized_at",
                        lambda hwnd, point, inner: asked.append((hwnd, point, inner)) or edge["on"])
    over = layer.SeeThrough()
    over._dpi = 192
    bounds = (0, 0, 10, 10)
    assert not over._sizing_tick(5, (300, 81), False, bounds) and asked == []  # (no button: nothing asked)
    assert over._sizing_tick(5, (300, 81), True, bounds)  # (pressed on the frame's edge)
    assert asked == [(5, (300, 81), st.scaled(windows_layer.SIZING_IN_PX, 192))]
    assert over._sizing_tick(5, (360, 200), True, bounds) and len(asked) == 1  # (held: the edge goes with the pointer)
    assert over.report_facts()["sizing"]
    over._geometry = ("as it was",)
    assert not over._sizing_tick(5, (360, 200), False, bounds) and over._geometry is None  # (let go: placed again)
    edge["on"] = False
    assert not over._sizing_tick(5, (300, 300), True, bounds)  # (pressed on the page, or the title bar)
    edge["on"] = True
    assert not over._sizing_tick(5, (300, 81), True, bounds) and len(asked) == 2  # (held onto the edge: no sizing)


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


def _covered(boxes, size) -> np.ndarray:
    covered = np.zeros((size[1], size[0]), bool)
    for left, top, right, bottom in boxes:
        assert not covered[top:bottom, left:right].any()  # (no two boxes share a pixel)
        covered[top:bottom, left:right] = True
    return covered


def test_while_editing_the_page_takes_the_pointer_where_its_picture_is_not_clear():
    """`edit_input`: exactly the pixels `edit_compose` leaves at an alpha above 0 - all of the page but the holes (the
    windows over the viewer, a bar's rows), the holes overlapping, beyond the page, empty."""
    size = (120, 90)
    for holes in ((), ((20, 10, 50, 40),), ((20, 10, 50, 40), (40, 30, 80, 60), (0, 0, 120, 8)),
                  ((-10, -10, 30, 200), (100, 50, 400, 70), (60, 60, 60, 80)), ((0, 0, 120, 90),)):
        picture = np.zeros((size[1], size[0], 4), np.uint8)
        st.edit_compose(picture, st.Marks(key=1, boxes=((10, 10, 40, 40),)), None, None, 96, holes=holes)
        boxes = layer.edit_input(size, holes)
        assert np.array_equal(_covered(boxes, size), picture[:, :, 3] > 0), holes
    assert layer.edit_input(size, ()) == [(0, 0, 120, 90)]  # (one box for the page with no hole)
    assert layer.edit_input(size, ((0, 0, 120, 30),)) == [(0, 30, 120, 90)]  # (a bar's rows)
    assert layer.edit_input((0, 0), ()) == []


def test_the_lettering_s_input_region_is_set_with_each_picture_while_editing_and_emptied_when_it_ends():
    over = layer.SeeThrough()
    over.hwnd = 9
    lettering = _Window(9)
    over._overlays = {"lettering": lettering}
    over._covers = [(520, 310, 540, 330)]  # (a window over the viewer, on the screen)
    over.set_ground(True)
    over._edit_take(True, [])
    assert over._edit_takes and lettering.calls == []  # (with the picture of the look that follows)
    over._last_look = (None, (), st.Seen(), 1, 0.0, (500, 300), (90, 80), False)
    over._show_look(*over._last_look)  # (Windows' drawing itself: the page with no marks, the window's hole in it)
    takes = [call[1] for call in lettering.calls if call[0] == "take"]
    assert takes == [tuple(layer.edit_input((90, 80), ((20, 10, 40, 30),)))] and lettering.shown
    assert np.array_equal(_covered(takes[0], (90, 80)), over._picture[:, :, 3] > 0)
    over.set_ground(False)
    over._edit_take(False, [])
    assert lettering.calls[-1] == ("take", ())  # (click-through at once)
    over._show_look(*over._last_look)  # (Reader mode, nothing on the page to show: hidden)
    assert lettering.calls[-1] == ("hide",)


class _Lettering(_Window):
    """The lettering's window as the layer uses it while editing: its pointer's events, the button's state, its
    cursor."""

    def __init__(self, window: int) -> None:
        super().__init__(window)
        self.events: list[tuple[int, int, int, int, int]] = []
        self.held, self.shape = xlib.BUTTON1_MASK, None

    def presses(self):
        out, self.events = self.events, []
        return out

    def pending(self):
        return bool(self.events)

    def fileno(self):
        return -1

    def buttons(self):
        return self.held

    def set_cursor(self, shape):
        self.shape = shape
        return True

    def key_events(self):
        return []

    remapped = False


def _editing() -> tuple[layer.SeeThrough, _Lettering]:
    """X11's window editing a page with the boxes A and B (its drawing kept, not made)."""
    over = layer.SeeThrough()
    over.hwnd = 9
    lettering = _Lettering(9)
    over._overlays = {"lettering": lettering}
    over.drawn = []

    def draw(chosen, shown, origin, size, *rest):
        over.drawn.append((shown, rest[3] if len(rest) > 3 else None))
        over._shown = (chosen.serial if chosen is not None else -1, shown, origin, size, rest[4] if len(rest) > 4
                       else None)

    over._draw = draw
    chosen = SimpleNamespace(serial=7, key=5, patches=[SimpleNamespace(box=A), SimpleNamespace(box=B)])
    over.set_edit(st.Marks(key=5, boxes=(A, B), serial=4))
    over._edit_take(True, [chosen])
    over._last_look = (chosen, (0, 1), st.Seen(), 1, 0.0, (500, 300), (900, 800), True)
    over._show_look(*over._last_look)
    return over, lettering


PRESS, RELEASE, MOVE = xlib.BUTTON_PRESS, xlib.BUTTON_RELEASE, xlib.MOTION_NOTIFY


def test_editing_on_x11_a_click_a_drag_and_a_corner_drag_go_to_the_tk_thread_as_on_windows():
    over, lettering = _editing()
    assert over._edit_takes
    over._edit_event(PRESS, 150, 130, 1, 0)  # (on A: a click)
    assert over.pressing() and lettering.shape == layer.CURSOR_SHAPES["move"]  # (the hand: a click chooses it)
    over._edit_event(RELEASE, 151, 131, 1, xlib.BUTTON1_MASK)
    over._edit_event(PRESS, 150, 130, 1, xlib.SHIFT_MASK)  # (with Shift: a drag all the same)
    over._edit_event(MOVE, 170, 140, 0, xlib.BUTTON1_MASK | xlib.SHIFT_MASK)
    assert lettering.shape == layer.CURSOR_SHAPES["drag"]
    over._edit_event(RELEASE, 170, 140, 1, xlib.BUTTON1_MASK)
    over._edit_event(PRESS, 200, 160, 1, 0)  # (A's corner)
    over._edit_event(MOVE, 220, 180, 0, xlib.BUTTON1_MASK)
    over._edit_event(RELEASE, 220, 180, 1, xlib.BUTTON1_MASK)
    over._edit_event(PRESS, 150, 130, 1, xlib.SHIFT_MASK)
    over._edit_event(RELEASE, 150, 130, 1, xlib.BUTTON1_MASK | xlib.SHIFT_MASK)
    events = over.take_edits()
    assert [e["kind"] for e in events] == ["click", "move", "resize", "click"]
    assert events[0]["shift"] is False and events[3]["shift"] is True
    assert events[1]["boxes"] == {0: (120, 110, 220, 170)} and events[2]["boxes"] == {0: (100, 100, 220, 180)}
    assert all(e["marks"] == 4 and e["key"] == 5 for e in events)
    over._edit_event(PRESS, 250, 130, 1, 0)  # (the empty ground between them: a rectangle drawn)
    over._edit_event(MOVE, 290, 170, 0, xlib.BUTTON1_MASK)
    assert lettering.shape == layer.CURSOR_SHAPES["add"]
    over._edit_event(RELEASE, 290, 170, 1, xlib.BUTTON1_MASK)
    (drawn,) = over.take_edits()
    assert drawn["kind"] == "draw" and drawn["box"] == (250, 130, 290, 170)


def test_editing_on_x11_the_second_button_gives_a_press_up_and_the_others_reach_nothing():
    over, lettering = _editing()
    over._edit_event(PRESS, 150, 130, 1, 0)
    over._edit_event(MOVE, 190, 150, 0, xlib.BUTTON1_MASK)
    over._edit_event(PRESS, 190, 150, 3, xlib.BUTTON1_MASK)  # (the second button: the drag given up)
    over._edit_event(RELEASE, 190, 150, 1, xlib.BUTTON1_MASK)  # (its release: nothing more)
    assert over._press is None and over.take_edits() == []
    over._edit_event(PRESS, 150, 130, 1, 0)
    for button in (2, 4, 5, 6, 7, 8, 9):  # (the middle one, the wheel, the side buttons: taken, nothing done)
        over._edit_event(PRESS, 150, 130, button, xlib.BUTTON1_MASK)
        over._edit_event(RELEASE, 150, 130, button, xlib.BUTTON1_MASK)
    assert over._press is not None and over.take_edits() == []
    over._edit_event(RELEASE, 150, 130, 1, xlib.BUTTON1_MASK)
    assert [e["kind"] for e in over.take_edits()] == ["click"]
    over.set_edit(st.Marks(key=5, boxes=(A, B), adding=True, serial=5))
    over._show_look(*over._last_look)
    over._edit_event(PRESS, 400, 300, 3, 0)  # (a region to add: the second button gives the adding up)
    (given_up,) = over.take_edits()
    assert given_up["kind"] == "add" and given_up["box"] is None
    over._edit_take(False, [])  # (Reader mode: the window's events are no edits)
    assert lettering.calls[-1] == ("take", ())  # (click-through at once)
    over._edit_event(PRESS, 150, 130, 1, 0)
    assert over._press is None


def test_editing_on_x11_a_press_held_with_the_button_up_is_given_up_but_not_before_its_release_is_read():
    over, lettering = _editing()
    over._edit_event(PRESS, 150, 130, 1, 0)
    over._edit_event(MOVE, 170, 140, 0, xlib.BUTTON1_MASK)
    lettering.held = 0  # (the button up: its release sent before the answer, read on the way)
    lettering.events = [(RELEASE, 170, 140, 1, xlib.BUTTON1_MASK)]
    over._edit_held()
    assert [e["kind"] for e in over.take_edits()] == ["move"] and over._press is None
    over._edit_event(PRESS, 150, 130, 1, 0)
    over._edit_held()  # (no release came: the grab ended without it)
    assert over._press is None and over.take_edits() == []
    lettering.held = xlib.BUTTON1_MASK
    over._edit_event(PRESS, 150, 130, 1, 0)
    over._edit_held()  # (held: kept)
    assert over._press is not None


def test_a_press_on_the_page_or_a_pane_makes_the_viewer_the_window_in_front_by_windows_rule(monkeypatch):
    # the windows that may be in front: another program's (50), a dialog of TASlation's over its hidden window 3 (60),
    # the viewer's (7)
    facts = {50: (4242, (50, 50, 0)), 60: (os.getpid(), (60, 60, 3)), 7: (4343, (7, 7, 0))}
    front, asked, ok = [50], [], [True]
    monkeypatch.setattr(desktop, "foreground_window", lambda: front[0])
    monkeypatch.setattr(desktop, "front_facts", lambda hwnd: facts.get(hwnd, (0, ())))
    monkeypatch.setattr(desktop, "give_foreground", lambda hwnd, wait=True: asked.append((hwnd, wait)) or ok[0])
    over, _lettering = _editing()
    over._viewer, over._root = 7, 3
    over._edit_event(PRESS, 250, 130, 1, 0)  # (the empty ground, another program in front: the way back to the book)
    assert asked == [(7, False)] and over._press is None  # (asked, not waited for; the press does nothing else)
    assert [n["ev"] for n in over.notes][-2:] == ["woke", "woke_only"] and over.counts["woke"] == 1
    over._edit_event(PRESS, 150, 130, 1, 0)  # (on a box: it takes hold of it all the same)
    assert len(asked) == 2 and over._press is not None
    over._edit_event(RELEASE, 150, 130, 1, xlib.BUTTON1_MASK)
    assert [e["kind"] for e in over.take_edits()] == ["click"]
    for in_front in (7, 60):  # (the viewer in front; a dialog of TASlation's, where the person types)
        front[0] = in_front
        over._edit_event(PRESS, 250, 130, 1, 0)
        over._edit_event(RELEASE, 250, 130, 1, xlib.BUTTON1_MASK)
        assert len(asked) == 2
    assert [e["kind"] for e in over.take_edits()] == ["ground", "ground"]
    front[0] = 0  # (none in front)
    over._pane_event("left", PRESS, 10, 10, 4)  # (the wheel on a pane: the viewer first too)
    assert asked[-1] == (7, False) and len(asked) == 3
    ok[0] = False  # (it could not be asked: minimised)
    over._pane_event("right", PRESS, 10, 10, 1)
    assert over.counts["woke_failed"] == 1 and over.notes[-1]["ok"] == 0
    over._viewer = 0  # (no viewer followed: nothing)
    over._pane_event("left", PRESS, 10, 10, 1)
    assert len(asked) == 4


def test_the_wait_ends_at_the_lettering_s_events_while_editing_and_takes_a_pane_s_press_as_it_comes():
    over, lettering = _editing()
    lettering.events = [(MOVE, 170, 140, 0, 0)]
    over._wake.clear()
    started = time.monotonic()
    over._wait()
    assert time.monotonic() - started < layer.LOOK_S and lettering.events  # (at once, for `_step` after `_pump`)
    over._edit_take(False, [])
    left = _Lettering(10)
    over._overlays["left"] = left
    over._pane_input = {"left": ((0, 0, 60, 20),)}
    left.events = [(PRESS, 10, 10, 1, 0), (RELEASE, 12, 11, 1, xlib.BUTTON1_MASK)]
    lettering.events = []
    over._wake.clear()
    over._wait()  # (not editing: the press taken, the wait goes on)
    assert [(side, x, y) for side, x, y, _at in over.take_clicks()] == [("left", 12, 11)]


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


def _under(x: int, y: int) -> int:
    """The top-level window a press at (*x*, *y*) on the screen would go to (the server's own hit test: asked, not
    tried)."""
    with xlib.shared().use() as c:
        return c.child_at(x, y)


@needs_x
def test_while_editing_the_lettering_takes_the_pointer_over_the_page_but_a_window_over_it(hidden_root, see_through):
    over, f = see_through.over, see_through.facts
    x, y = f["x"], f["y"]
    _present_patch(see_through)
    assert _until(lambda: over.shown() is not None), over.why_not_shown()
    assert _under(x + 30, y + 50) not in over.own_windows()  # (Reader mode: click-through)
    over.set_ground(True)  # (editing)
    assert _until(lambda: _under(x + 30, y + 50) == over.hwnd), over.why_not_shown()
    assert _under(x + 150, y + 120) == over.hwnd  # (all of the page, the ground with no patch too)
    assert _until(lambda: over._overlays["lettering"]._shape == layer.XC_LEFT_PTR)  # (its cursor: the arrow)
    cover = tk.Toplevel(hidden_root, background="#000000")  # (a window over the viewer)
    cover.geometry(f"60x60+{x + 100}+{y + 30}")
    cover.attributes("-topmost", True)
    cover.update()
    try:
        assert _until(lambda: _under(x + 130, y + 60) not in over.own_windows())  # (a press there is its own)
        assert _under(x + 30, y + 50) == over.hwnd
    finally:
        cover.destroy()
        hidden_root.update()
    over.set_ground(False)  # (Reader mode: click-through again)
    assert _until(lambda: _under(x + 30, y + 50) not in over.own_windows())
