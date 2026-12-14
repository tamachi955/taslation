"""TASlation's see-through window on X11 - the `layer` service's window, Windows': `capture.seethrough`: the lettering
laid over the viewer's own window and the side panes beside its page, the viewer going on taking every click and key
itself.

* The class is Windows' `SeeThrough` with what the system answers and does in its place (`_viewer_state`,
  `_viewer_boxes`, `_peek`, `_cursor`, `_button`, `_in_front`, `_dpi_of`, `_covers_of`, `_put`, `_unput`, `_pane_put`,
  `_pane_unput`, `_hot_keys_here`, `_take_key`, `_let_key`, `_mouse_take`, `_set_cursor`, `_edit_held`,
  `_wake_viewer`; its thread,
  `_run`, `_wait`, `_poke`, `_pump`): what a look decides from the viewer's frame, where the panes go and when they
  hide, the patch under the pointer, editing, the records and all that the Tk thread hands it are the very same code.
* Three windows of `capture.x11.overlay`, each with a connection of its own, made and used by the window's thread: the
  lettering's, click-through all over but while the page is edited; the left pane's, taking the pointer on its opaque
  pixels (Windows' layered window takes a click wherever its alpha is not 0: `alpha_boxes`); the right pane's, on the
  plates the Tk thread names (`set_panes`; Windows makes the whole window take the click while the pointer is on one
  of them, an input region says where at once).
* A click on a pane is a press of the first button on it and its release within it, read as they come (`_wait`,
  `_pump`): the server gives the pane every event of a press until its release (an automatic grab), so a
  press let go elsewhere is seen and is no click, and a press that began on the viewer never comes to the pane. The
  right pane's column, while it scrolls, is one of its plates: its scrollbar takes the first button's press, its
  moves and its release, and the wheel over it - the server's buttons 4 and 5, a press each notch; Wayland's axis put
  in that form, `wayland.shell` - scrolls it and never reaches the viewer (the pane's window is the one under the
  pointer there; X11 has no hook of the wheel such as Windows' `turnkeys.wheel_taken`, and needs none). The wheel
  anywhere else on a pane and the other buttons do nothing. What a press, a release or a move on a pane or on the
  page does is the code macOS's layer shares (`capture.layerpointer`), X11's events put in its form (`_pane_event`,
  `_edit_event`: `KINDS`, the buttons by their own numbers, Shift from the event's state).
* Over the viewer: the windows are raised over the viewer's window when a look finds one of them under it (a window
  manager raises the window the person clicks over every other window, override-redirect ones too) - not over every
  window: a window over the viewer leaves out the patches and the panes it meets (`cover_rects`), as on Windows.
* The keys of the actions on the page (Windows' hot keys: Insert, Delete, the F2 family, Ctrl+Z and Ctrl+Y at first,
  each held while it is wanted and the viewer is in front, `_key_tick`, Windows' own) are passive grabs on the root
  window by the lettering's connection (`_take_key`, `Overlay.grab_key`): the key with exactly its modifiers, Caps
  Lock and Num Lock either way, is TASlation's wherever the keyboard's focus is while it is held - what RegisterHotKey
  does -, and a grab another program holds on it is refused as Windows refuses a hot key another program registered
  (`key_state`: "refused"). Its presses are read as they come (`_key_pump`), a key held down one press
  (`keys.Repeats`: Windows' MOD_NOREPEAT); a new mapping of the keyboard has them grabbed anew by their symbols.
* Editing on the page (`set_ground`, `set_edit`: Windows' own, its picture drawn at EDIT_ALPHA with the holes clear):
  the lettering's window takes the pointer where its picture is not clear - all of the page but the windows over the
  viewer and a bar's rows, `edit_input` -, as Windows' layered window takes it where its alpha is not 0; its input
  region is set with each picture (`_draw`, `_put`) and emptied at once when editing ends (`_mouse_take`). Its
  presses, releases and the pointer's moves over it are read on its connection (`_edit_event`: Windows'
  `_edit_message`): the first button presses, drags and lets go (`_edit_press`, `_edit_move`, `_edit_release`: the
  same code), the second gives a press up (and a region to add), the middle one, the wheel and the side buttons reach
  nothing. A press is the window's until it is let go wherever the pointer goes (the server's automatic grab: what
  SetCapture does there); a press held while the button is up after all is given up (`_edit_held`). The thread waits
  on the windows' connections and an `xlib.Waker` of its own (`_wait`, `_poke`: Windows' MsgWaitForMultipleObjectsEx),
  so a drag follows the pointer at once, and a pane's click and a key's press are taken as they come. The cursor over
  the page says what a press there does (`_set_cursor`: the X server's cursor font, `CURSOR_SHAPES`). The window,
  being override-redirect, is never focused: the viewer keeps the keys.
* A press on a side pane or on the page while editing - a button, the wheel - while another program has the keys, or
  none does, first makes the viewer the window in front (`_wake_viewer`: Windows' rule, `wakes_viewer`; not while a
  dialog, the region editor or a menu of TASlation's is): the window manager is asked as a pager asks, and the press
  goes on at once; one on the empty ground of the page does nothing else (Windows' "woke_only"). The see-through
  windows themselves are never in front, being override-redirect.
* The viewer's DPI, which sizes the panes and the marks as on Windows, is the desktop's for the whole screen
  (`viewer_dpi`: ``Xft.dpi``, 96 where the desktop sets none): X11 has one for every monitor.
* The viewer's window sized by its border hides the side panes from the press on (Windows' `_sizing_tick`): the
  window manager's frame takes that press, which no other program gets, so a look that finds the first button down
  asks where the pointer is (`desktop.sized_at`: on the frame's edge, not on the window's own area; never while
  maximised); they come back at the release.
* Without a compositing manager nothing is made: a window of depth 32 would show black where it is clear (`start`
  gives None, `start_failure` why)."""

from __future__ import annotations

import logging
import select
import threading
import time
from typing import Any

import numpy as np

from ... import seethrough as st
from ...messages import Message
from .. import seethrough as _windows
from ..seethrough import (  # noqa: F401 (the names of the `layer` service that are the same on X11)
    IS_WINDOWS,
    LOOK_S,
    PANES,
    REPORT_FPS_S,
    SIZING_IN_PX,
    START_S,
    WATCHED,
    PaneWatch,
    describe_cover,
    double_click,
    own_menu,
    tk_scale,
)
from ..layerinput import alpha_boxes, edit_input, wakes_viewer  # noqa: F401 (the same on every system)
from .. import layerpointer
from ..layerpointer import MOVE, PRESS, RELEASE
from ..windowinfo import CaptureError
from . import desktop, stream, xlib
from .keys import Repeats, keysym_of, x_modifiers
from .overlay import NO_KEY, Overlay

LOG = logging.getLogger(__name__)

TITLE, PANE_TITLE = "TASlation see-through", "TASlation pane"  # (as Windows' windows are titled)
# X11's events of the pointer in the layer's form (`capture.layerpointer`); their buttons are its numbers already - 1
# the primary one, as the pointer's mapping makes it the left one or the right one, 3 the secondary one (while editing
# a press of it gives a drag up: Windows' WM_RBUTTONDOWN)
KINDS = {xlib.BUTTON_PRESS: PRESS, xlib.BUTTON_RELEASE: RELEASE, xlib.MOTION_NOTIFY: MOVE}
# The cursor over the page while editing, by what a press there does (`_cursor_name`, Windows' CURSOR_IDS): shapes of
# the X server's cursor font (X11/cursorfont.h), which a cursor theme shows in its own pictures - XC_hand2 on a box,
# XC_fleur while one is dragged, the corners' own on a corner, XC_crosshair for a rectangle to draw, XC_xterm on a
# number plate, XC_left_ptr on the empty ground
XC_LEFT_PTR = 68
CURSOR_SHAPES = {"move": 60, "drag": 52, "nw": 134, "ne": 136, "se": 14, "sw": 12, "add": 34, st.PLATE: 152,
                 None: XC_LEFT_PTR}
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
    """The DPI the viewer's window *viewer* draws at, which is how much larger than at 100 % its frames show what it
    draws (Windows': the DPI of the viewer's monitor): the desktop's own for the whole screen, every monitor alike
    (`desktop.screen_dpi`, ``Xft.dpi``: what the browsers scale their pages by on X11); st.BASE_DPI where it sets
    none, and for no window (as on Windows)."""
    if not viewer:
        return st.BASE_DPI
    return desktop.screen_dpi() or st.BASE_DPI


def cover_rects(viewer: int, client: st.Box, own: int | frozenset[int] | set[int] = 0,
                hwnds: list[int] | None = None) -> list[st.Box]:
    """The screen rectangles of the windows over the viewer's window *viewer* that meet its client area *client*
    (`desktop.windows_above`: shown, taking the pointer somewhere; the see-through windows, *own* - one or a set -,
    never count). Their windows are appended to *hwnds* as well, one for each rectangle, when it is given
    (`layerpointer.covers`)."""
    mine = {int(own)} if isinstance(own, int) else {int(h) for h in own}
    return layerpointer.covers(desktop.windows_above(viewer, frozenset(mine)), client, hwnds)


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
        # the keys of the actions on the page held now: the hot key's id -> (its keycode, X's modifiers, the modifier
        # sets grabbed), and which of their presses are the server's repeats (`_key_pump`)
        self._key_grabs: dict[int, tuple[int, int, tuple[int, ...]]] = {}
        self._repeats = Repeats()
        self._edit_input: tuple[st.Box, ...] = ()  # where the lettering's window takes the pointer (editing: `_draw`)
        # what ends the thread's wait at once (`_poke`, `_wait`): made by the thread once its windows are, closed by it
        # as it ends
        self._waker: xlib.Waker | None = None
        self._failed: set[str] = set()  # the kinds of fault a look has ended with (each logged once: `_run`)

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
    def _overlay(self, name: str, title: str) -> Overlay:
        """The window of *name* ("lettering", "left", "right"), titled *title*: an X11 overlay here; a subclass
        makes another kind with the same interface (`capture.wayland.layer`: the session's surfaces)."""
        del name
        return Overlay(title)

    def _make(self) -> dict[str, Overlay]:
        made: dict[str, Overlay] = {}
        try:
            for name, title in (("lettering", TITLE), ("left", PANE_TITLE), ("right", PANE_TITLE)):
                made[name] = self._overlay(name, title)
            if not made["lettering"].composited():
                raise xlib.XUnavailable("no compositing manager runs (a window's clear pixels would show black)")
            for name in ("lettering", *PANES):  # (the lettering's moves too: a drag while editing; the right pane's:
                if not made[name].listen(moves=name in ("lettering", "right")):  # a drag of its scrollbar's thumb)
                    raise xlib.XUnavailable("the presses on the see-through windows cannot be read")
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
        self._waker = xlib.Waker()
        self._ready.set()
        frames = self._frames()
        frames.add_listener(self._on_frame)
        try:
            while not self._stop.is_set():
                self._wait()
                self._pump()
                try:
                    self._step()
                except Exception as e:  # noqa: BLE001 - one look's fault: noted, the next look goes on
                    self.counts["errors"] += 1
                    self._note("error", why=type(e).__name__)
                    if type(e).__name__ not in self._failed:  # (said once for each kind, with where it came from)
                        self._failed.add(type(e).__name__)
                        LOG.warning("see-through: a look ended with %s: %s (the next looks go on; a look that ends "
                                    "so changes nothing on the screen)", type(e).__name__, e, exc_info=True)
        finally:
            frames.remove_listener(self._on_frame)
            self._key_tick(0)  # (the keys let go of)
            self._edit_cancel("closed")
            self._hide("closed")
            self._panes_hide("closed")
            for overlay in self._overlays.values():
                overlay.close()
            self._overlays = {}
            self.panes = {}
            self.hwnd = 0
            self._waker.close()

    def _poke(self) -> None:
        """(any thread) The window thread looks again at once: its event set, and a byte written to its pipe (its
        `xlib.Waker`), which ends its wait on the windows' connections (`_wait`)."""
        super()._poke()
        if self._waker is not None:  # (none before the thread has made it)
            self._waker.poke()

    def _wait(self) -> None:
        """Until something is to be looked at, LOOK_S at the most (Windows' wait for the thread's messages, on X11's
        connections): the event (`_poke`, its pipe), or an event on one of the windows' connections. A side pane's
        press and a key's are taken as they come (`_pump`) and the wait goes on; while editing, an event of the
        lettering's window (a press, the pointer's moves over the page) ends it, so that a drag follows the pointer at
        once (`_step` after `_pump`)."""
        end = time.monotonic() + LOOK_S
        while not self._wake.is_set() and not self._stop.is_set():
            left = end - time.monotonic()
            if left <= 0:
                break
            if any(overlay.pending() for overlay in self._overlays.values()):
                if self._edit_takes:
                    break
                self._pump()
                continue
            fds = [fd for fd in (overlay.fileno() for overlay in self._overlays.values()) if fd >= 0]
            if self._waker is not None:
                fds.append(self._waker)
            if not fds:
                self._wake.wait(left)
                continue
            readable = select.select(fds, [], [], left)[0]
            if self._waker is not None and self._waker in readable:
                self._waker.drain()
        self._wake.clear()

    def _pump(self) -> None:
        """The side panes' presses and releases since the last call, each taken (`_pane_event`), the lettering's
        presses, releases and moves while editing (`_edit_event`), and the presses of the keys of the actions on the
        page (`_key_pump`)."""
        for side in PANES:
            overlay = self._overlays.get(side)
            for kind, x, y, button, _state in overlay.presses() if overlay is not None else ():
                self._pane_event(side, kind, x, y, button)
        lettering = self._overlays.get("lettering")
        for kind, x, y, button, state in lettering.presses() if lettering is not None else ():
            self._edit_event(kind, x, y, button, state)
        self._key_pump()

    def _key_pump(self) -> None:
        """The presses of the keys held (`_take_key`) since the last call, each the hot key it is (`_hot_key`, Windows'
        own: kept for the Tk thread) - a press with the very modifiers of a key held, Caps Lock and Num Lock aside, and
        not a repeat of the server's while the key is held (`keys.Repeats`: Windows' MOD_NOREPEAT). A new mapping of
        the keyboard has every key held let go of and taken anew by its symbol at this look's `_key_tick`."""
        lettering = self._overlays.get("lettering")
        if lettering is None:
            return
        events = lettering.key_events()
        if lettering.remapped:
            lettering.remapped = False
            for ident in list(self._key_grabs):
                self._registered.pop(ident, None)  # (held on a keycode that may be another key's now)
            self._tried.clear()  # (a key no key of the keyboard had may have one now)
        if not events:
            return
        numlock = lettering.numlock()
        for kind, keycode, state, at in events:
            if kind == xlib.KEY_RELEASE:
                self._repeats.release(keycode, at)
                continue
            if not self._repeats.press(keycode, at):
                continue
            mods = xlib.without_locks(state, numlock)
            ident = next((i for i, (code, held, _sets) in self._key_grabs.items() if code == keycode and held == mods),
                         None)
            if ident is not None:
                self._hot_key(ident)

    def _pane_event(self, side: str, kind: int, x: int, y: int, button: int) -> None:
        """A press or a release (X11's *kind*: `KINDS`) of *button* at (*x*, *y*) on the side pane *side*: a click
        there, and the viewer first made the window in front at a press (`layerpointer.pane_event`)."""
        layerpointer.pane_event(self, side, KINDS.get(kind), x, y, button)

    def _wake_viewer(self, why: str) -> bool:
        """(the window's thread: a press of the person's on the lettering's window while editing, `_edit_event`, or on
        a side pane, `_pane_event`) The viewer's window made the window in front when Windows' own rule says so
        (`layerpointer.wake_viewer`): the window manager is asked as a pager asks, the press not held for its answer
        (`desktop.give_foreground` without its wait) - it decides meanwhile; "woke_failed" where it could not be asked
        (the viewer minimised or hidden). Whether it was asked for."""
        return layerpointer.wake_viewer(self, why, desktop)

    def _edit_event(self, kind: int, x: int, y: int, button: int, state: int) -> None:
        """(the window's thread, `_pump`, `_edit_held`) A press, a release or a move of the pointer's (X11's *kind*:
        `KINDS`) at (*x*, *y*) in the lettering's window, which takes the pointer while editing: Windows' editing
        (`layerpointer.edit_event`), Shift held where *state*, the event's, has SHIFT_MASK."""
        layerpointer.edit_event(self, KINDS.get(kind), x, y, button, bool(state & xlib.SHIFT_MASK))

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

    def _frames(self) -> Any:
        """The `stream` service whose frames of the viewer wake the window thread (`_on_frame`): X11's here; a
        subclass's own (`capture.wayland.layer`: the shared window's)."""
        return stream

    def _cursor(self) -> tuple[int, int] | None:
        return cursor_pos()

    def _button(self) -> bool:
        return button_down()

    def _in_front(self, viewer: int) -> bool:
        return viewer_in_front(viewer)

    def _dpi_of(self, viewer: int) -> int:
        return viewer_dpi(viewer)

    KEY_ERRORS = "X error"  # (`_hold_key`'s log: "X error 10" - BadAccess -, or -1: no key has the symbol)

    def _hot_keys_here(self) -> bool:
        return True

    def _take_key(self, ident: int, mods: int, vk: int) -> int | None:
        """The key of the action *ident* (*vk* with exactly *mods*: RegisterHotKey's, `ui.shortcuts.hot_key_spec`)
        made TASlation's: a passive grab on the root window by the lettering's connection (`Overlay.grab_key`: Caps
        Lock and Num Lock either way) - Windows' hot key; held, as there, only while the viewer is in front
        (`_key_tick`). None where it was; else the error (BAD_ACCESS: another program holds the key; NO_KEY: no key of
        the keyboard has it)."""
        lettering = self._overlays.get("lettering")
        keysym = keysym_of(vk)
        if lettering is None or keysym is None:
            return NO_KEY
        held = x_modifiers(mods)
        keycode, error, sets = lettering.grab_key(keysym, held)
        if error:
            return error
        self._key_grabs[ident] = (keycode, held, sets)
        return None

    def _let_key(self, ident: int) -> None:
        """The key of the action *ident* let go of: the viewer's again."""
        found = self._key_grabs.pop(ident, None)
        lettering = self._overlays.get("lettering")
        if found is None:
            return
        self._repeats.forget(found[0])
        if lettering is not None:
            lettering.ungrab_key(found[0], found[2])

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
        lettering.take(self._edit_input)  # (editing: the page but its holes; else nowhere)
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
        takes = layerpointer.pane_takes(self, side, bgra)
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

    def _mouse_take(self, wanted: bool) -> None:
        """(`_edit_take`) Editing: the lettering's window takes the pointer where its picture is not clear, set with
        each picture (`_draw`, `_put`: the page of the look that follows at once); not editing: click-through again
        at once - its input region empty."""
        if wanted:
            return
        self._edit_input = ()
        lettering = self._overlays.get("lettering")
        if lettering is not None:
            lettering.take(())

    def _draw(self, chosen: st.PatchSet | None, shown: tuple[int, ...], origin: tuple[int, int],
              size: tuple[int, int], seq: int, compare_ms: float, seen: st.Seen,
              edit: tuple[Any, ...] | None = None, edit_key: Any = None) -> None:
        """Windows' own drawing; while editing (*edit*: `edit_compose`'s, its holes the seventh) the lettering's window
        takes the pointer all over the page but the holes (`edit_input`), set with the picture (`_put`)."""
        self._edit_input = tuple(edit_input(size, edit[6])) if edit is not None and self._edit_takes else ()
        super()._draw(chosen, shown, origin, size, seq, compare_ms, seen, edit, edit_key)

    def _edit_held(self) -> None:
        """(every look) A press the window holds while the button is up after all is given up (Windows' own check).
        Here the server's automatic grab brings the release to the window wherever it is let go: only a grab ended
        without it (the window hidden meanwhile) leaves a press so. The button is asked on the lettering's own
        connection, so that what the server sent before its answer - the release itself, perhaps - is taken first."""
        lettering = self._overlays.get("lettering")
        if self._press is None or lettering is None:
            return
        held = lettering.buttons() & xlib.BUTTON1_MASK
        for event in lettering.presses():
            self._edit_event(*event)
        if self._press is not None and not held:
            self._edit_cancel("let go elsewhere")

    def _set_cursor(self) -> None:
        """The cursor over the page while editing (`_cursor_name`, Windows' own: CURSOR_SHAPES of the cursor font)."""
        lettering = self._overlays.get("lettering")
        if lettering is not None:
            lettering.set_cursor(CURSOR_SHAPES.get(self._cursor_name(), XC_LEFT_PTR))

    def _step(self) -> None:
        """Windows' look; while editing, the cursor said anew at its end - the boxes under the pointer may be others
        (Windows sets it at every move of the pointer's over the window, WM_SETCURSOR)."""
        super()._step()
        if self._edit_takes:
            self._set_cursor()

    def _sizing_tick(self, viewer: int, point: tuple[int, int] | None, held: bool, bounds: st.Box) -> bool:
        """Whether the viewer's window is being sized with the pointer, as Windows' tells it: the button pressed on
        the edge of its frame (`desktop.sized_at`, as the first look that finds the button down finds the pointer -
        the window manager's frame, whose presses no other program gets, or the shadow of a program that draws its
        own; never while maximised) and held since. Meanwhile the side panes hide (`_step`); they come back with the
        release, at once."""
        del bounds  # (the frame is read as the press is found: the window manager's is not the frame's pixels)
        if not held:
            if self._sizing:
                self._sizing = False
                self._geometry = None  # (the next look places the panes again, whatever else changed)
                self._note("sizing", on=0)
        elif not self._was_held:
            self._sizing = desktop.sized_at(viewer, point, st.scaled(SIZING_IN_PX, self._dpi))
            if self._sizing:
                self._note("sizing", on=1)
        self._was_held = held
        return self._sizing
