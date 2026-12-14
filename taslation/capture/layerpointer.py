"""The pointer on the see-through layer of the ports, one code for X11's (`capture.x11.layer`) and macOS's
(`capture.macos.layer`). Both are Windows' `SeeThrough` (`capture.seethrough`), whose window procedures read Windows'
messages themselves (`_pane_proc`, `_edit_message`), with the system's events of the pointer in their place: each
system puts its own event in one form in a few lines of its own (its `_pane_event` and `_edit_event`) - PRESS,
RELEASE or MOVE; the button by X11's numbers, FIRST_BUTTON the primary one and SECOND_BUTTON the secondary one (any
other - the middle one, the wheel, the side buttons - reaches nothing); Shift held or not; the point in the layer's
units, the pixels of the window's picture -, and what the event does is this module's:

* a click on a side pane (`pane_event`): a press of the first button on the pane and its release within the part of
  it that takes the pointer (`pane_takes`: where that is, set with each picture of the pane);
* editing on the page (`edit_event`): Windows' own `_edit_press`, `_edit_move` and `_edit_release` underneath;
* before either does anything at a press, the viewer made the window in front by Windows' rule (`wake_viewer`:
  `wakes_viewer`, with the system's `desktop` the layer hands it);
* and which of the windows over the viewer meet its page (`covers`: each system's `cover_rects` finds them its way).

Each function takes the layer (the system's `SeeThrough`) and asks the system only through the layer's methods or the
`desktop` module the layer hands it (`wake_viewer`); the button and whether the viewer is in front (`button_down`,
`viewer_in_front`, whose stand-ins tests/conftest.py puts in the layer's module) are read by the layer's own module,
never here."""

from __future__ import annotations

import os
import time
from collections.abc import Iterable
from types import ModuleType
from typing import Any

import numpy as np

from .. import seethrough as st
from .layerinput import _meets, alpha_boxes, wakes_viewer
from .windowinfo import CaptureError

PRESS, RELEASE, MOVE = 1, 2, 3  # an event of the pointer's on a window of the layer (macOS's views queue these)
WHEEL_UP, WHEEL_DOWN = 4, 5  # the wheel's two ways as X11's buttons (a press each notch; macOS's views give the same)
# its button, by X11's numbers (macOS's views give AppKit's in them): the primary one and the secondary one
FIRST_BUTTON, SECOND_BUTTON = 1, 3


def pane_event(layer: Any, side: str, kind: int | None, x: int, y: int, button: int) -> None:
    """(the window's thread: the layer's `_pane_event`) A press, a release or a move (*kind*) of *button* at (*x*,
    *y*) on the side pane *side*: a press of any button (the wheel too) first makes the viewer the window in front
    where Windows' rule says so (`_wake_viewer`); a release of the first button pressed on the pane, within the part of
    it that takes the pointer (`pane_takes`), is a click (`_clicked`: Windows' own, kept for `take_clicks`). On the
    right pane the first button's press, its moves while it is held and its release, and a notch of the wheel
    (WHEEL_UP, WHEEL_DOWN) over its column while that scrolls, are kept for its scrollbar as Windows' window procedure
    keeps them (`_scrolled`, `wheel_in_pane`); elsewhere the wheel does nothing."""
    if kind == PRESS:
        layer._wake_viewer("pane")
    if side == "right":
        if kind == PRESS and button in (WHEEL_UP, WHEEL_DOWN):
            layer.wheel_in_pane(x, y, 120 if button == WHEEL_UP else -120)
        elif button == FIRST_BUTTON and kind in (PRESS, RELEASE):
            layer._scrolled("down" if kind == PRESS else "up", x, y)
        elif kind == MOVE and side in layer._pane_pressed:
            layer._scrolled("move", x, y)
    if button != FIRST_BUTTON or kind == MOVE:
        return
    if kind == PRESS:
        layer._pane_pressed[side] = time.monotonic()
        return
    pressed = layer._pane_pressed.pop(side, None)
    if pressed is not None and any(b[0] <= x < b[2] and b[1] <= y < b[3] for b in layer._pane_input.get(side, ())):
        layer._clicked(side, x, y)


def edit_event(layer: Any, kind: int | None, x: int, y: int, button: int, shift: bool) -> None:
    """(the window's thread: the layer's `_edit_event`) A press, a release or a move of the pointer's (*kind*) at
    (*x*, *y*) in the lettering's window, which takes the pointer while editing (Windows' `_edit_message`; nothing
    while it does not): a press of any button first makes the viewer the window in front where Windows' rule says so
    (`_wake_viewer`); the first button's press takes hold of a box or of the empty ground (`_edit_press`; *shift*
    held adds to the choice), the moves while it is held follow it (`_edit_move`), its release ends it
    (`_edit_release`) - each Windows' own -; the second button's press gives a press up, and a region to add too; the
    middle button, the wheel and the side buttons do nothing (the window takes them: no window gets them). Then the
    cursor says what a press there does (`_set_cursor`)."""
    if not layer._edit_takes:
        return
    point = (int(x), int(y))
    if kind == MOVE:
        layer._edit_move(point)
    elif kind == PRESS:
        woke = layer._wake_viewer("press")  # (another program in front: the viewer first)
        if button == FIRST_BUTTON:
            layer._edit_press(point, shift, woke)
        elif button == SECOND_BUTTON:
            marks = layer._marks_live
            layer._edit_cancel("right")
            if marks is not None and marks.adding:
                layer._add_given_up(marks)
    elif kind == RELEASE and button == FIRST_BUTTON:
        layer._edit_release(point)
    layer._set_cursor()


def wake_viewer(layer: Any, why: str, desktop: ModuleType) -> bool:
    """(the window's thread: the layer's `_wake_viewer`, at a press of the person's on the lettering's window while
    editing, `edit_event`, or on a side pane, `pane_event`) The viewer's window made the window in front when Windows'
    own rule says so (`wakes_viewer`: neither it nor a window of its is in front, nor a window of TASlation's the
    person types in - a dialog, the region editor, a menu -; the windows in front read with the system's *desktop*,
    `front_facts`), before the press does what it does: the system is asked (`desktop.give_foreground` without its
    wait), the press not held for its answer. Counted ("woke"; "woke_failed" where it could not be asked) and noted
    (Windows' "woke"). Whether it was asked for."""
    viewer = layer._viewer
    if not viewer:
        return False
    try:
        front = desktop.foreground_window()
        pid, tops = desktop.front_facts(front) if front else (0, ())
        own = layer.own_windows() | ({layer._root} if layer._root else set())
        if not wakes_viewer(front, pid, tops, viewer, os.getpid(), own):
            return False
        ok = desktop.give_foreground(viewer, wait=False)
    except (OSError, CaptureError):
        ok = False
    layer.counts["woke" if ok else "woke_failed"] += 1
    layer._note("woke", why=why, ok=int(bool(ok)))
    return True


def pane_takes(layer: Any, side: str, bgra: np.ndarray) -> tuple[st.Box, ...]:
    """(the window's thread: the layer's `_pane_put`, a new picture *bgra* of the side pane *side*) Where the pane
    takes the pointer, in the picture's pixels: the left one on its opaque pixels (`alpha_boxes`: where Windows'
    layered window takes it), the right one on the plates the Tk thread named with that very picture; nowhere for a
    picture it named none with."""
    if side == "left":
        return tuple(alpha_boxes(bgra))
    want = layer._pane_want.get(side)  # (the plates of the picture the Tk thread handed with it)
    return tuple(want[3]) if want is not None and want[1] is bgra else ()


def covers(found: Iterable[tuple[int, st.Box]], client: st.Box, hwnds: list[int] | None) -> list[st.Box]:
    """(each system's `cover_rects`) The rectangles of the windows over the viewer *found* - (a window, its rectangle
    in the layer's space), in the order the system found them - that meet the viewer's client area *client*; their
    windows appended to *hwnds* as well, one for each rectangle, when it is given."""
    out: list[st.Box] = []
    for window, rect in found:
        if _meets(rect, client):
            out.append(rect)
            if hwnds is not None:
                hwnds.append(window)
    return out
