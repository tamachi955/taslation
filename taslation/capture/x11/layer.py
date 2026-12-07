"""TASlation's see-through window on X11 - the `layer` service's window, Windows': `capture.seethrough`: the lettering
laid over the viewer's own window and the side panes beside its page, the viewer going on taking every click and key
itself.

* The class is Windows' `SeeThrough` with what the system answers and does in its place (`_viewer_state`,
  `_viewer_boxes`, `_peek`, `_cursor`, `_button`, `_in_front`, `_dpi_of`, `_covers_of`, `_put`, `_unput`, `_pane_put`,
  `_pane_unput`; its thread, `_run`): what a look decides from the viewer's frame, where the panes go and when they
  hide, the patch under the pointer, the records and all that the Tk thread hands it are the very same code.
* Three windows of `capture.x11.overlay`, each with a connection of its own, made and used by the window's thread: the
  lettering's, click-through all over; the left pane's, taking the pointer on its opaque pixels (Windows' layered
  window takes a click wherever its alpha is not 0: `alpha_boxes`); the right pane's, on the plates the Tk thread
  names (`set_panes`; Windows makes the whole window take the click while the pointer is on one of them, an input
  region says where at once).
* A click on a pane is a press of the first button on it and its release within it, read at every look (`_pump`,
  LOOK_S at the most): the server gives the pane every event of a press until its release (an automatic grab), so a
  press let go elsewhere is seen and is no click, and a press that began on the viewer never comes to the pane. The
  wheel and the other buttons on a pane do nothing.
* Over the viewer: the windows are raised over the viewer's window when a look finds one of them under it (a window
  manager raises the window the person clicks over every other window, override-redirect ones too) - not over every
  window: a window over the viewer leaves out the patches and the panes it meets (`cover_rects`), as on Windows.
* Not on X11 yet, each its own step of the port: editing on the page (the lettering's window taking the mouse: it
  stays click-through), the keys of the actions on the page, the viewer made the window in front at a press on a pane
  while another program has the keys, the sizing of the viewer's window by its border (the window manager's frame,
  whose presses no other program sees: the panes hide as at any change of the viewer's place or size), the viewer's
  DPI (96 until the step with RandR and the desktop's settings).
* Without a compositing manager nothing is made: a window of depth 32 would show black where it is clear (`start`
  gives None, `start_failure` why)."""

from __future__ import annotations

import threading
import time
from typing import Any

import numpy as np

from ... import seethrough as st
from ...messages import Message
from .. import seethrough as _windows
from ..seethrough import (  # noqa: F401 (the names of the `layer` service that are the same on X11)
    IS_WINDOWS,
    PANES,
    REPORT_FPS_S,
    START_S,
    WATCHED,
    PaneWatch,
    describe_cover,
    double_click,
    own_menu,
)
from ..windows import CaptureError
from . import desktop, stream, xlib
from .overlay import Overlay

TITLE, PANE_TITLE = "TASlation see-through", "TASlation pane"  # (as Windows' windows are titled)
FIRST_BUTTON = 1  # the pointer's primary button (the pointer's mapping makes it the left one, or the right one)
# TASlation's own window, never on the screen (`ui.seethrough.hidden`), is an override-redirect window here: a window
# manager keeps the windows it handles at least partly on a monitor, where one at alpha 0 would take the clicks it
# lies under, and it frames, lists and focuses them; an override-redirect window it leaves alone, wherever it is put
# (`ui.seethrough.quiet_start`). It has no taskbar button then: the left pane and the menu's key are the way to the
# program (Windows' window: `capture.seethrough.UNMANAGED_ROOT`)
UNMANAGED_ROOT = True

_start_failure = ""


def start_failure() -> str:
    """Why the last `SeeThrough.start` gave None ("" after one that worked): no X server, no visual with an alpha
    channel, no input regions, no compositing manager."""
    return _start_failure


def _shared() -> xlib.Connection | None:
    try:
        return xlib.shared()
    except xlib.XUnavailable:
        return None


def virtual_screen() -> tuple[int, int, int, int]:
    """(left, top, width, height) of the screen, every monitor on it; (0, 0, 0, 0) without an X server."""
    c = _shared()
    if c is None:
        return 0, 0, 0, 0
    with c.use():
        width, height = c.screen_size()
    return 0, 0, width, height


def cursor_pos() -> tuple[int, int] | None:
    """Where the pointer is on the screen, read only (XQueryPointer: nothing taken); None where it cannot be told."""
    c = _shared()
    if c is None:
        return None
    with c.use():
        found = c.pointer()
    return (found[0], found[1]) if found is not None else None


def button_down() -> bool:
    """Whether the pointer's primary button is held down now, read only (XQueryPointer's state)."""
    c = _shared()
    if c is None:
        return False
    with c.use():
        return bool(c.buttons() & xlib.BUTTON1_MASK)


def viewer_in_front(viewer: int) -> bool:
    """Whether the viewer's window *viewer* is the window in front - it, or a window of its own - and on the screen,
    read only (`_NET_ACTIVE_WINDOW`); False while a window of TASlation's or another program's is."""
    if not viewer or desktop.viewer_state(viewer):
        return False
    front = desktop.foreground_window()
    return bool(front) and desktop.foreground_owner(front, viewer) == "viewer"


def window_facts(hwnd: int) -> dict[str, Any] | None:
    """How the top-level window *hwnd* is on the screen, read only (`desktop.window_facts`: Windows' keys)."""
    return desktop.window_facts(hwnd)


def shell_at(point: tuple[int, int] | None) -> bool:
    """Whether a press at *point* was one on TASlation's taskbar button: never here - its own window has none on X11
    (UNMANAGED_ROOT)."""
    del point
    return False


def no_peek(hwnd: int) -> bool:
    """Windows leaves the window out of its taskbar's peek; X11 has no such peek (and the window no button). False:
    nothing was set."""
    del hwnd
    return False


def viewer_dpi(viewer: int) -> int:
    """The DPI the viewer draws at: 96 (`seethrough.BASE_DPI`) until the port's step with RandR and the desktop's
    settings."""
    del viewer
    return st.BASE_DPI


def _meets(a: st.Box, b: st.Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def cover_rects(viewer: int, client: st.Box, own: int | frozenset[int] | set[int] = 0,
                hwnds: list[int] | None = None) -> list[st.Box]:
    """The screen rectangles of the windows over the viewer's window *viewer* that meet its client area *client*
    (`desktop.windows_above`: shown, taking the pointer somewhere; the see-through windows, *own* - one or a set -,
    never count). Their windows are appended to *hwnds* as well, one for each rectangle, when it is given."""
    mine = {int(own)} if isinstance(own, int) else {int(h) for h in own}
    out: list[st.Box] = []
    for window, rect in desktop.windows_above(viewer, frozenset(mine)):
        if _meets(rect, client):
            out.append(rect)
            if hwnds is not None:
                hwnds.append(window)
    return out


def alpha_boxes(bgra: np.ndarray) -> list[st.Box]:
    """Boxes (left, top, right, bottom) that together hold exactly the pixels of the picture *bgra* whose alpha is not
    0: each row's runs of them, a run of rows with the very same runs one box (a pane's plates: a few boxes each)."""
    opaque = np.asarray(bgra)[:, :, 3] > 0
    height, width = opaque.shape
    boxes: list[st.Box] = []
    open_runs: dict[tuple[int, int], int] = {}  # (left, right) -> the row it began at
    padded = np.zeros(width + 2, np.int8)
    for y in range(height + 1):
        runs: set[tuple[int, int]] = set()
        if y < height:
            padded[1:-1] = opaque[y]
            edges = np.flatnonzero(np.diff(padded))
            runs = {(int(edges[k]), int(edges[k + 1])) for k in range(0, len(edges), 2)}
        for run in [r for r in open_runs if r not in runs]:
            boxes.append((run[0], open_runs.pop(run), run[1], y))
        for run in runs:
            open_runs.setdefault(run, y)
    boxes.sort(key=lambda b: (b[1], b[0]))
    return boxes


class SeeThrough(_windows.SeeThrough):
    """Windows' see-through window and its thread (`capture.seethrough.SeeThrough`: made with `start`, told which
    viewer to lie over, handed the patches and the panes) on X11's windows (see the module)."""

    def __init__(self) -> None:
        super().__init__()
        self._overlays: dict[str, Overlay] = {}  # "lettering", "left", "right" -> its window (the window thread's)
        self._failure = ""  # why the windows could not be made
        self._picture: np.ndarray | None = None  # the lettering's picture, composed in place (`_surface`)
        self._pane_input: dict[str, tuple[st.Box, ...]] = {}  # side -> where its window takes the pointer
        self._pane_pressed: dict[str, float] = {}  # side -> when the first button was pressed on it, until released

    @classmethod
    def start(cls) -> "SeeThrough | None":
        """The window's thread started and its windows made; None where they cannot be (`start_failure`: why)."""
        global _start_failure
        self = cls()
        self._thread = threading.Thread(target=self._run, name="taslation-see-through", daemon=True)
        self._thread.start()
        if not self._ready.wait(START_S) or not self.hwnd:
            self.close()
            _start_failure = self._failure or "the see-through windows were not made in time"
            return None
        _start_failure = ""
        return self

    # ------------------------------------------------------------------ the window's thread
    def _make(self) -> dict[str, Overlay]:
        made: dict[str, Overlay] = {}
        try:
            for name, title in (("lettering", TITLE), ("left", PANE_TITLE), ("right", PANE_TITLE)):
                made[name] = Overlay(title)
            if not made["lettering"].composited():
                raise xlib.XUnavailable("no compositing manager runs (a window's clear pixels would show black)")
            for side in PANES:
                if not made[side].listen():
                    raise xlib.XUnavailable("a side pane's presses cannot be read")
        except BaseException:
            for overlay in made.values():
                overlay.close()
            raise
        return made

    def _run(self) -> None:
        try:
            self._overlays = self._make()
        except xlib.XUnavailable as e:
            self._failure = str(e)
            self._ready.set()
            return
        self.hwnd = self._overlays["lettering"].window
        self.panes = {side: self._overlays[side].window for side in PANES}
        self._ready.set()
        stream.add_listener(self._on_frame)
        try:
            while not self._stop.is_set():
                self._wait()
                self._pump()
                try:
                    self._step()
                except Exception as e:  # noqa: BLE001 - one look's fault: noted, the next look goes on
                    self.counts["errors"] += 1
                    self._note("error", why=type(e).__name__)
        finally:
            stream.remove_listener(self._on_frame)
            self._edit_cancel("closed")
            self._hide("closed")
            self._panes_hide("closed")
            for overlay in self._overlays.values():
                overlay.close()
            self._overlays = {}
            self.panes = {}
            self.hwnd = 0

    def _pump(self) -> None:
        """The side panes' presses and releases since the last look, each taken (`_pane_event`)."""
        for side in PANES:
            overlay = self._overlays.get(side)
            for kind, x, y, button in overlay.presses() if overlay is not None else ():
                self._pane_event(side, kind, x, y, button)

    def _pane_event(self, side: str, kind: int, x: int, y: int, button: int) -> None:
        """A press or a release of *button* at (*x*, *y*) on the side pane *side*: a release of the first button
        pressed on the pane, within the part of it that takes the pointer, is a click (`take_clicks`)."""
        if button != FIRST_BUTTON:
            return
        if kind == xlib.BUTTON_PRESS:
            self._pane_pressed[side] = time.monotonic()
            return
        pressed = self._pane_pressed.pop(side, None)
        if pressed is not None and any(b[0] <= x < b[2] and b[1] <= y < b[3] for b in self._pane_input.get(side, ())):
            self._clicked(side, x, y)

    # ---------------------------------------- what X11 answers and does for the window (Windows': the base class's)
    def _viewer_state(self, viewer: int) -> str:
        return desktop.viewer_state(viewer)

    def _viewer_boxes(self, viewer: int) -> tuple[tuple[int, int, int, int], st.Box]:
        found = desktop.viewer_boxes(viewer)
        if found is None:
            raise CaptureError(Message("viewer.gone"))
        return found

    def _peek(self, viewer: int) -> Any:
        return stream.peek(viewer)

    def _cursor(self) -> tuple[int, int] | None:
        return cursor_pos()

    def _button(self) -> bool:
        return button_down()

    def _in_front(self, viewer: int) -> bool:
        return viewer_in_front(viewer)

    def _dpi_of(self, viewer: int) -> int:
        return viewer_dpi(viewer)

    def _covers_of(self, viewer: int, client: st.Box, hwnds: list[int]) -> list[st.Box]:
        """`cover_rects`; the windows shown raised over the viewer's again when one of them lies under it."""
        covers = cover_rects(viewer, client, self.own_windows(), hwnds)
        shown = [overlay.window for overlay in self._overlays.values() if overlay.shown]
        if shown and desktop.any_under(shown, viewer):
            self._raise_all()
        return covers

    def _raise_all(self) -> None:
        """The lettering's window raised, and the panes on show over it."""
        for name in ("lettering", *PANES):
            overlay = self._overlays.get(name)
            if overlay is not None:
                overlay.raise_()
        self._note("raised")

    def _surface(self, size: tuple[int, int]) -> tuple[int, np.ndarray]:
        width, height = size
        if self._picture is None or self._picture.shape[:2] != (height, width):
            self._picture = np.zeros((height, width, 4), np.uint8)
        return 0, self._picture

    def _free_dib(self) -> None:
        self._picture = None

    def _put(self, dc: int, pixels: np.ndarray, origin: tuple[int, int], size: tuple[int, int], first: bool,
             moved: bool) -> bool:
        del dc, size
        lettering = self._overlays.get("lettering")
        if lettering is None:
            return False
        ok = lettering.move(origin) if moved and lettering.shown else lettering.show(pixels, origin)
        if first:
            for side in PANES:  # (the panes on show over it)
                pane = self._overlays.get(side)
                if pane is not None and pane.shown:
                    pane.raise_()
        return ok

    def _unput(self) -> None:
        lettering = self._overlays.get("lettering")
        if lettering is not None:
            lettering.hide()

    def _pane_put(self, side: str, hwnd: int, bgra: np.ndarray, at: tuple[int, int], size: tuple[int, int],
                  new: bool, first: bool) -> None:
        del hwnd, size, first  # (shown, an overlay is raised over every window)
        pane = self._overlays.get(side)
        if pane is None:
            return
        if not new and pane.shown:
            pane.move(at)
            return
        pane.show(bgra, at)
        if side == "left":
            takes = tuple(alpha_boxes(bgra))
        else:  # (the plates of the picture the Tk thread handed with it)
            want = self._pane_want.get(side)
            takes = tuple(want[3]) if want is not None and want[1] is bgra else ()
        pane.take(takes)
        self._pane_input[side] = takes

    def _pane_unput(self, side: str, hwnd: int) -> None:
        del hwnd
        pane = self._overlays.get(side)
        if pane is not None:
            pane.hide()
        self._pane_pressed.pop(side, None)

    def _right_plates(self, point: tuple[int, int] | None, panes: dict[str, Any], held: bool = False) -> None:
        """(nothing to do: the right pane's input region holds its plates, `_pane_put`)"""

    def _right_take(self, takes: bool) -> None:
        """(as `_right_plates`)"""

    def _edit_take(self, wanted: bool, sets: list[st.PatchSet]) -> None:
        """Which page's marks have no patch (Windows' own); the lettering's window stays click-through - editing on
        the page is a later step of the port."""
        del wanted
        super()._edit_take(False, sets)

    def _sizing_tick(self, viewer: int, point: tuple[int, int] | None, held: bool, bounds: st.Box) -> bool:
        """No sizing is told (see the module): the window manager sizes the viewer by its own frame."""
        del viewer, point, bounds
        self._was_held = held
        return False
