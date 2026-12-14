"""The right pane's column scrolled by the reader (`ui.side_model.ColumnScroll`, `ui.seethrough.scroll_input`, the
see-through layer's `wheel_at` / `wheel_in_pane` / `take_scrolls`, Windows' pane procedure, the ports' pane events,
the hook's `turnkeys.wheel_taken`): the wheel over the column scrolls it and reaches no window - the viewer turns no
page for it -, a press on the thumb and the drag after it move it, a press on the track pages it; what the reader
looks at stays where it is as pages come above it; back at the top a while after the reader last scrolled it, or at a
turn after a grace. No window: the layer's state, the model and the column's picture."""
from __future__ import annotations

from collections import deque
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from taslation import panes as pn
from taslation.capture import layerpointer
from taslation.capture import seethrough as cs
from taslation.capture import turnkeys
from taslation.frames import Thumb
from taslation.ui import seethrough
from taslation.ui import side_model as sm
from taslation.ui.side import SideState
from taslation.ui.side_model import ColumnScroll, SideModel

DPI = 96
ALIKE = seethrough.stack_words_alike(10)


def solid(k: int) -> Thumb:
    return Thumb(300, 210, bytes((40 + 6 * k, 90, 90)) * (300 * 210))


def column(n: int = 30, at=(0, 0), height: int = 400):
    """A right pane of *n* pages (a spread each) that scrolls: its picture and the column's screens in its order."""
    pages = tuple(pn.Card(solid(k), "done", f"done {k}") for k in range(n))
    row = pn.Row("", "", "stack", cards=pages, alike=ALIKE, at=at)
    width = pn.scaled(pn.INDICATORS_W, DPI)
    return pn.render_column([], [row], [], width, pn.scaled(height, DPI), "en", DPI, pn.DARK), list(range(101, 101 + n))


# ------------------------------------------------------------------ the scroll's model
def test_the_wheel_scrolls_a_page_s_step_a_notch_and_the_top_lets_the_anchor_go():
    picture, seqs = column()
    scroll = picture.scroll
    model = ColumnScroll()
    assert model.at(seqs, 0.0) == (0, 0)
    model.wheel(scroll, seqs, -120, 1.0)  # (a notch towards the reader: the list up, the pages further down shown)
    index, within = model.at(seqs, 1.1)
    assert scroll.offset_at(index, within) == scroll.step and model.anchor[0] == seqs[index]
    model.wheel(replace(scroll, offset=scroll.step), seqs, -360, 1.2)  # (three notches)
    assert scroll.offset_at(*model.at(seqs, 1.3)) == 4 * scroll.step
    model.wheel(replace(scroll, offset=4 * scroll.step), seqs, 120 * 10, 1.4)  # (far up: the top, nothing held)
    assert model.anchor is None and model.at(seqs, 1.5) == (0, 0)
    model.wheel(scroll, seqs, -120 * 1000, 2.0)  # (far down: the end, kept in reach)
    assert scroll.offset_at(*model.at(seqs, 2.1)) == scroll.most


def test_a_press_on_the_track_pages_and_the_thumb_follows_the_pointer_while_held():
    picture, seqs = column()
    scroll = picture.scroll
    view = scroll.view[3] - scroll.view[1]
    model = ColumnScroll()
    model.press_track(scroll, seqs, scroll.thumb[3] + 5, 1.0)  # (below the thumb: a view less a page down)
    assert scroll.offset_at(*model.at(seqs, 1.0)) == max(scroll.step, view - scroll.step)
    lower = column(at=model.at(seqs, 1.0))[0].scroll  # (the column drawn there: its thumb lower down)
    model.press_track(lower, seqs, lower.track[1], 1.1)
    assert model.at(seqs, 1.2) == (0, 0)  # (above it: back up as far)
    model.press_thumb(scroll, scroll.thumb[1] + 4, 2.0)  # (taken 4 px into the thumb)
    middle = (scroll.track[1] + scroll.track[3]) // 2
    assert model.drag(scroll, seqs, middle + 4, 2.1)
    assert scroll.offset_at(*model.at(seqs, 2.1)) == scroll.thumb_to(middle)
    assert model.at(seqs, 2.1 + sm.SCROLL_HOLD_S + 1) != (0, 0)  # (held: never back at the top under the pointer)
    model.release(20.0)
    assert not model.drag(scroll, seqs, scroll.track[1], 20.1)  # (let go: a move moves nothing)
    assert model.at(seqs, 20.0 + sm.SCROLL_HOLD_S - 0.1) != (0, 0)
    assert model.at(seqs, 20.0 + sm.SCROLL_HOLD_S) == (0, 0)  # (left alone SCROLL_HOLD_S: the top)


def test_what_the_reader_looks_at_stays_as_pages_come_and_a_turn_takes_the_list_to_the_top_after_a_grace():
    picture, seqs = column()
    model = ColumnScroll()
    model.wheel(picture.scroll, seqs, -120 * 3, 10.0)
    index, within = model.at(seqs, 10.0)
    seen = seqs[index]
    more = [99, 100, *seqs]  # (two pages came above it: the page on show and one more to do)
    assert more[model.at(more, 10.1)[0]] == seen and model.at(more, 10.1)[1] == within
    model.turned(10.0 + sm.SCROLL_GRACE_S - 0.1)  # (a turn while the reader scrolls: kept)
    assert more[model.at(more, 11.0)[0]] == seen
    model.turned(10.0 + sm.SCROLL_GRACE_S)
    assert model.at(more, 11.6) == (0, 0)
    model.wheel(picture.scroll, seqs, -120, 20.0)
    gone = [s for s in seqs if s != model.anchor[0]]  # (the page at the top gone - another book's: the top)
    assert model.at(gone, 20.1) == (0, 0) and model.anchor is None


def test_the_side_model_s_turn_takes_the_column_to_the_top_and_its_list_keeps_the_anchor():
    model = SideModel()
    for seq in range(1, 31):
        model.update(seq, "", "read", "done", now=1.0)
        model.update(seq, "", "translate", "done", now=1.0)
    model.show(30, 1.0)
    picture, _ = column()
    seqs = model.column()
    model.scroll.wheel(picture.scroll, seqs, -240, 5.0)
    assert model.scroll.anchor is not None
    model.show(29, 5.5)  # (a turn half a second after a scroll: the grace)
    assert model.scroll.anchor is not None
    model.show(28, 5.0 + sm.SCROLL_GRACE_S + 0.5)
    assert model.scroll.anchor is None


# ------------------------------------------------------------------ the window's part
def window(picture, seqs, events):
    clock = SimpleNamespace(t=50.0)
    side = SideState(SideModel(), now=lambda: clock.t)
    app = SimpleNamespace(_side=side, _see_pane_memo={"right": (None, picture)}, _see_column_seqs=seqs)
    over = SimpleNamespace(take_scrolls=lambda: [events.popleft() for _ in range(len(events))])
    return app, over, clock


def test_the_reader_s_wheel_press_drag_and_release_reach_the_column_s_scroll():
    picture, seqs = column()
    scroll = picture.scroll
    events = deque()
    app, over, clock = window(picture, seqs, events)
    model = app._side.model
    seethrough.scroll_input(app, over)  # (nothing: nothing changes)
    assert model.scroll.anchor is None
    mid = ((scroll.view[0] + scroll.view[2]) // 2, (scroll.view[1] + scroll.view[3]) // 2)
    events.extend([("wheel", *mid, -120, 0.0), ("wheel", *mid, -120, 0.0)])
    seethrough.scroll_input(app, over)
    assert scroll.offset_at(*model.scroll.at(seqs, clock.t)) == 2 * scroll.step  # (the second from the first's)
    model.scroll.top()
    thumb = ((scroll.thumb[0] + scroll.thumb[2]) // 2, scroll.thumb[1] + 2)
    to = (scroll.track[1] + scroll.track[3]) // 2
    events.extend([("down", *thumb, 0, 0.0), ("move", thumb[0], to + 2, 0, 0.0), ("up", thumb[0], to + 2, 0, 0.0)])
    seethrough.scroll_input(app, over)
    assert scroll.offset_at(*model.scroll.at(seqs, clock.t)) == scroll.thumb_to(to) and model.scroll.grab is None
    model.scroll.top()
    events.extend([("down", scroll.track[0], scroll.track[3] - 2, 0, 0.0), ("up", scroll.track[0], 0, 0, 0.0)])
    seethrough.scroll_input(app, over)
    assert model.scroll.anchor is not None  # (the track: a page down)
    model.scroll.top()
    events.extend([("down", *mid, 0, 0.0), ("move", mid[0], mid[1] + 80, 0, 0.0), ("up", *mid, 0, 0.0)])
    seethrough.scroll_input(app, over)  # (a press on a page: nothing scrolls - the column is no drag area)
    assert model.scroll.anchor is None


def test_no_scroll_while_the_column_does_not_scroll():
    picture, seqs = column(n=2)
    assert picture.scroll is None
    events = deque([("wheel", 10, 10, -120, 0.0), ("down", 10, 10, 0, 0.0), ("up", 10, 10, 0, 0.0)])
    app, over, _clock = window(picture, seqs, events)
    seethrough.scroll_input(app, over)
    assert app._side.model.scroll.anchor is None and not events


# ------------------------------------------------------------------ the layer: the wheel never reaches the viewer
def layer_with_column(box=(0, 100, 200, 500)):
    over = cs.SeeThrough()
    bgra = np.zeros((600, 200, 4), np.uint8)
    over._pane_want["right"] = (7, bgra, (1300, 0, 1500, 600), (), box)
    over._pane_shown["right"] = (7, (1300, 50), (200, 600))
    return over


def test_the_layer_takes_a_tick_of_the_wheel_over_the_column_alone_and_keeps_it_for_the_tk_thread():
    over = layer_with_column()
    assert over.wheel_at(1300 + 50, 50 + 200, -120)  # (the screen's point over the column: the pane's)
    assert not over.wheel_at(1300 + 50, 50 + 50, -120)  # (over the pane above the column: not)
    assert not over.wheel_at(100, 200, 120)  # (over the viewer's page)
    assert [(k, x, y, d) for k, x, y, d, _t in over.take_scrolls()] == [("wheel", 50, 200, -120)]
    over._pane_want["right"] = (8, over._pane_want["right"][1], (1300, 0, 1500, 600), (), None)
    assert not over.wheel_at(1350, 250, -120)  # (a column that does not scroll: the wheel goes on as ever)
    over._pane_want["right"] = (9, over._pane_want["right"][1], (1300, 0, 1500, 600), (), (0, 100, 200, 500))
    assert not over.wheel_at(1350, 250, -120)  # (a picture not on show yet: its box is not where the pointer is)
    over._pane_shown["right"] = None
    assert not over.wheel_at(1350, 250, -120) and over.take_scrolls() == []


def test_a_move_after_a_move_replaces_it_and_the_presses_keep_their_order():
    over = layer_with_column()
    for kind, y in (("down", 10), ("move", 20), ("move", 30), ("move", 40), ("up", 40)):
        over._scrolled(kind, 5, y)
    assert [(k, y) for k, _x, y, _d, _t in over.take_scrolls()] == [("down", 10), ("move", 40), ("up", 40)]


def test_the_hook_ends_a_tick_of_the_wheel_the_column_takes_and_lets_every_other_go_on():
    over = layer_with_column()
    claim = over.wheel_at
    assert turnkeys.wheel_taken(claim, turnkeys.WM_MOUSEWHEEL, 1350, 250, -120)  # (ended in the hook: no turn,
    assert not turnkeys.wheel_taken(claim, turnkeys.WM_MOUSEWHEEL, 100, 250, -120)  # no window gets it)
    assert not turnkeys.wheel_taken(claim, turnkeys.WM_MOUSEHWHEEL, 1350, 250, -120)  # (the horizontal wheel)
    assert not turnkeys.wheel_taken(claim, 0x0201, 1350, 250, 0)  # (a press)
    assert not turnkeys.wheel_taken(None, turnkeys.WM_MOUSEWHEEL, 1350, 250, -120)  # (no column: as ever)
    hooks = turnkeys.Hooks(lambda: True)
    assert hooks.wheel_claim is None


def test_the_window_s_claim_asks_the_layer_and_never_raises():
    from taslation.ui.turnfollow import TurnFollowMixin as TurnFollow

    over = layer_with_column()
    app = SimpleNamespace(_see_through=over)
    assert TurnFollow._wheel_claim(app, 1350, 250, -120) is True
    assert TurnFollow._wheel_claim(app, 100, 250, -120) is False
    assert TurnFollow._wheel_claim(SimpleNamespace(_see_through=None), 1350, 250, -120) is False
    broken = SimpleNamespace(_see_through=SimpleNamespace(wheel_at=lambda x, y, d: 1 / 0))
    assert TurnFollow._wheel_claim(broken, 1350, 250, -120) is False


def _lp(x, y):
    return (int(y) & 0xFFFF) << 16 | (int(x) & 0xFFFF)


def test_windows_right_pane_takes_the_wheel_the_press_the_drag_and_the_release_and_passes_none_on(monkeypatch):
    got = []
    monkeypatch.setitem(cs._pane_scrolls, 4343, lambda kind, x, y, delta=0: got.append((kind, x, y, delta)))
    monkeypatch.setitem(cs._pane_wakes, 4343, lambda why: None)
    monkeypatch.setitem(cs._pane_clicks, 4343, lambda x, y: got.append(("click", x, y, 0)))
    assert cs._pane_proc(4343, cs.WM_MOUSEWHEEL, (-120 & 0xFFFF) << 16, _lp(1350, 250)) == 0  # (never passed on)
    assert cs._pane_proc(4343, cs.WM_LBUTTONDOWN, cs.MK_LBUTTON, _lp(190, 120)) == 0
    assert cs._pane_proc(4343, cs.WM_MOUSEMOVE, cs.MK_LBUTTON, _lp(190, 200)) == 0  # (the drag: answered here)
    assert cs._pane_proc(4343, cs.WM_LBUTTONUP, 0, _lp(190, 210)) == 0
    assert got == [("wheel", 1350, 250, -120), ("down", 190, 120, 0), ("move", 190, 200, 0), ("up", 190, 210, 0),
                   ("click", 190, 210, 0)]
    # (the button let go away from the pane - no capture: no release here -, the pointer back over it unpressed: the
    # drag ends there, with no click and no move after it)
    got.clear()
    assert cs._pane_proc(4343, cs.WM_LBUTTONDOWN, cs.MK_LBUTTON, _lp(190, 120)) == 0
    assert cs._pane_proc(4343, cs.WM_MOUSEMOVE, 0, _lp(150, 300)) == 0
    assert 4343 not in cs._pane_downs and got == [("down", 190, 120, 0), ("up", 150, 300, 0)]


def test_a_port_s_pane_event_gives_the_wheel_over_the_column_and_the_first_button_to_the_scroll():
    from taslation.capture.x11 import layer

    over = layer.SeeThrough()  # (X11's and Wayland's layer; macOS's takes the same events from its views)
    over._pane_want["right"], over._pane_shown["right"] = layer_with_column()._pane_want["right"], (7, (0, 0), (0, 0))
    over._wake_viewer = lambda why: None
    over._pane_input = {"right": ()}
    press, release, move = layerpointer.PRESS, layerpointer.RELEASE, layerpointer.MOVE
    layerpointer.pane_event(over, "right", press, 50, 200, layerpointer.WHEEL_DOWN)  # (a notch towards the reader)
    layerpointer.pane_event(over, "right", press, 50, 50, layerpointer.WHEEL_UP)  # (above the column: nothing)
    layerpointer.pane_event(over, "right", press, 190, 120, layerpointer.FIRST_BUTTON)
    layerpointer.pane_event(over, "right", move, 190, 220, 0)
    layerpointer.pane_event(over, "right", release, 190, 230, layerpointer.FIRST_BUTTON)
    layerpointer.pane_event(over, "left", press, 50, 200, layerpointer.WHEEL_DOWN)  # (the left pane: nothing)
    assert [(k, x, y, d) for k, x, y, d, _t in over.take_scrolls()] == [
        ("wheel", 50, 200, -120), ("down", 190, 120, 0), ("move", 190, 220, 0), ("up", 190, 230, 0)]


def test_wayland_s_axis_is_told_as_x11_s_wheel_buttons_one_press_a_notch():
    import struct

    from taslation.capture.wayland import shell, wire

    overlay = object.__new__(shell.LayerOverlay)  # (its connection never made: no compositor)
    overlay._axis, overlay._buttons, overlay._at, overlay._held, overlay._mods = 0.0, [], (40.0, 200.0), 0, 0
    overlay.factor = 1.0

    def axis(which, value):
        overlay._pointer_event(4, wire.Args(struct.pack("<IIi", 0, which, round(value * 256))))

    axis(0, 15.0)  # (positive: down - a notch, and half of one kept)
    axis(0, 5.0)  # (the other half: a second notch)
    axis(1, 30.0)  # (horizontal: nothing)
    axis(0, -10.0)  # (up)
    assert [(kind, x, y, button) for kind, x, y, button, _state in overlay._buttons] == [
        (shell.PRESS, 40, 200, layerpointer.WHEEL_DOWN), (shell.PRESS, 40, 200, layerpointer.WHEEL_DOWN),
        (shell.PRESS, 40, 200, layerpointer.WHEEL_UP)]
    assert overlay._axis == 0.0 and shell.AXIS_NOTCH == 10.0
