"""TASlation's see-through layer in a Wayland session - the `layer` service there (X11's: `capture.x11.layer`, whose
`SeeThrough` this one is, with the session's surfaces and what a Wayland program can know in place of X11's answers).

* The surfaces: the lettering's and the two side panes', all three of the one kind the session gives
  (`shell.overlay_kind`: layer-shell surfaces where the compositor offers the layer shell, else the X11 overlay under
  XWayland, nudged after each change of its input region - `shell.NudgedOverlay`). Each is placed on the output the
  shared window is full screen on (`desktop.placed`), at the factor 1: the page is read at the output's logical size
  (`desktop.logical`), so a picture's pixels are the output's logical units.
* The viewer is the shared window (`desktop.SHARED_WINDOW`), on the screen only while it is shared and its newest
  frame shows it full screen (`desktop.viewer_state`): otherwise the lettering and the panes hide - the window made
  smaller, the share stopped or declined, the person asked to choose in the desktop's dialog. Whether its frames stop
  says nothing: a still page sends none.
* Every question the layer asks of the viewer is this module's (`_viewer_state`, `_viewer_boxes`, `_peek`,
  `_frames`, `_cursor`, `_button`, `_in_front`, `_dpi_of`, `_covers_of`, `_wake_viewer`, `_sizing_tick`): X11's would
  ask the X server of the shared window, which it has not - every look would end there, the lettering left hidden
  (ci/linux-53) -, or wait for X11's frames (tests/test_wayland_desktop.py).
* What cannot be known, and the answer: the pointer over the viewer and its buttons (`_cursor` None, `_button`
  False: the hover modes and the panes' hiding while the viewer is sized have nothing to go by), the windows over the
  viewer (none: a window stream keeps sending the window's own pixels while another window covers it, so the
  lettering stays on show over a window that covers the viewer - a known limit, docs/DEVELOPMENT.md), the viewer in
  front (`_in_front`: one of TASlation's own surfaces has the keyboard; see the keys). The viewer is never activated by
  TASlation here (`_wake_viewer`: never asked).
* The keys of the actions on the page: a Wayland client is given no key wherever the keyboard's focus is. So they work
  while one of TASlation's surfaces holds the keyboard - a layer surface gets it on demand, at a press on it (the layer
  shell's version 4 on; never exclusive), as a window does -, read from that surface's keys (`_key_pump`) by the
  key's place (`EVDEV_CODES`: Insert, Delete and the function keys are the same on every keyboard; a letter is read at
  its place on a US keyboard). Under XWayland TASlation's override-redirect windows are never focused: no action key,
  the pane's buttons and the menus do it all. Nothing else is taken: the viewer keeps every key it is given."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

from ... import seethrough as st
from ...messages import Message
from ..windowinfo import CaptureError
from ..x11 import layer as _x11layer
from ..x11 import xlib
from ..x11.keys import x_modifiers
from ..x11.overlay import NO_KEY
from . import desktop, shell, stream

LOG = logging.getLogger(__name__)

# the action keys' places (Linux's input event codes, X's keycodes less 8) by Windows' virtual-key codes: Insert,
# Delete, F1-F24, and the letters at their places on a US keyboard
EVDEV_CODES: dict[int, int] = {0x2D: 110, 0x2E: 111, **{0x70 + i: 59 + i for i in range(10)}, 0x7A: 87, 0x7B: 88,
                               **{0x7C + i: 183 + i for i in range(12)}}
EVDEV_CODES.update({ord(letter): code for letter, code in zip("QWERTYUIOP", range(16, 26))})
EVDEV_CODES.update({ord(letter): code for letter, code in zip("ASDFGHJKL", range(30, 39))})
EVDEV_CODES.update({ord(letter): code for letter, code in zip("ZXCVBNM", range(44, 51))})
X_KEYCODE_OFFSET = 8


def __getattr__(name: str) -> Any:
    """Any other name of the `layer` service: X11's layer's (the same answers: its screen is XWayland's)."""
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(_x11layer, name)


def window_facts(hwnd: int) -> dict[str, Any] | None:
    """How the window *hwnd* is on the screen (`desktop.window_facts`: the shared window's, or X11's)."""
    return desktop.window_facts(hwnd)


def button_down() -> bool:
    """Whether the pointer's primary button is held down over the viewer: never known here (False)."""
    return False


def viewer_in_front(viewer: int) -> bool:
    """Whether the viewer is the window in front: not known here; taken to be while it is on the screen."""
    return bool(viewer) and desktop.viewer_state(viewer) == ""


def start_failure() -> str:
    """Why the last `SeeThrough.start` gave None (X11's layer keeps it)."""
    return _x11layer.start_failure()


class SeeThrough(_x11layer.SeeThrough):
    """X11's see-through window and its thread with the session's surfaces (see the module)."""

    def __init__(self) -> None:
        super().__init__()
        self.kind = ""  # the surfaces' kind (`shell.overlay_kind`)
        self._output: Any = None  # the output the surfaces are placed on

    # ------------------------------------------------------------------ the surfaces
    def _overlay(self, name: str, title: str) -> Any:
        if not self.kind:
            self.kind = shell.overlay_kind()
        try:
            overlay = shell.overlay_class(self.kind)(title)
        except OSError as e:  # (no compositor, no X server: the layer is not made, and says why)
            raise xlib.XUnavailable(f"the {self.kind} surfaces cannot be made: {e}") from e
        if name in _x11layer.PANES and hasattr(overlay, "keyboard") and not overlay.keyboard(True):
            LOG.info("the side panes cannot take the keyboard here (the layer shell before version 4): no action key")
        return overlay

    def _make(self) -> dict[str, Any]:
        made: dict[str, Any] = {}
        try:
            for name, title in (("lettering", _x11layer.TITLE), ("left", _x11layer.PANE_TITLE),
                                ("right", _x11layer.PANE_TITLE)):
                made[name] = self._overlay(name, title)
            if not made["lettering"].composited():
                raise xlib.XUnavailable("no compositing manager runs (a window's clear pixels would show black)")
            for name in ("lettering", *_x11layer.PANES):
                if not made[name].listen(moves=name == "lettering"):
                    LOG.info("the %s surface hears no pointer yet (the seat has none): it is asked again as one "
                             "comes", name)
        except BaseException:
            for overlay in made.values():
                overlay.close()
            raise
        LOG.info("see-through surfaces: %s", self.kind)
        return made

    def _place(self, overlay: Any) -> None:
        """The surface put on the output the shared window is full screen on (at the factor 1: see the module)."""
        output = desktop.placed(stream.peek(desktop.SHARED_WINDOW))
        if output is not None:
            self._output = output
        if self._output is not None:
            overlay.place(self._output, 1.0)

    def _put(self, dc: int, pixels: np.ndarray, origin: tuple[int, int], size: tuple[int, int], first: bool,
             moved: bool) -> bool:
        lettering = self._overlays.get("lettering")
        if lettering is not None:
            self._place(lettering)
        return super()._put(dc, pixels, origin, size, first, moved)

    def _pane_put(self, side: str, hwnd: int, bgra: np.ndarray, at: tuple[int, int], size: tuple[int, int],
                  new: bool, first: bool) -> None:
        pane = self._overlays.get(side)
        if pane is not None:
            self._place(pane)
        super()._pane_put(side, hwnd, bgra, at, size, new, first)

    # ------------------------------------------------------------------ what a Wayland program can know
    def _viewer_state(self, viewer: int) -> str:
        return desktop.viewer_state(viewer)

    def _viewer_boxes(self, viewer: int) -> tuple[tuple[int, int, int, int], st.Box]:
        """The shared window's area and its frames' rectangle: its output's (`desktop.viewer_boxes`); viewer.gone
        where there is none. (X11's would ask the X server of a window it has not: every look would end there.)"""
        found = desktop.viewer_boxes(viewer)
        if found is None:
            raise CaptureError(Message("viewer.gone"))
        return found

    def _frames(self) -> Any:
        return stream

    def _peek(self, viewer: int) -> Any:
        """The shared window's newest frame at its output's logical size (`desktop.logical`)."""
        frame = stream.peek(viewer)
        output = desktop.placed(frame) if frame is not None else None
        return desktop.logical(frame, output) if output is not None else frame

    def _cursor(self) -> tuple[int, int] | None:
        return None

    def _button(self) -> bool:
        return False

    def _in_front(self, viewer: int) -> bool:
        """Whether one of TASlation's surfaces has the keyboard (see the module: the action keys)."""
        return any(getattr(overlay, "focused", False) for overlay in self._overlays.values())

    def _dpi_of(self, viewer: int) -> int:
        return _x11layer.viewer_dpi(viewer)

    def _covers_of(self, viewer: int, client: st.Box, hwnds: list[int]) -> list[st.Box]:
        return []

    def _wake_viewer(self, why: str) -> bool:
        return False

    def _sizing_tick(self, viewer: int, point: tuple[int, int] | None, held: bool, bounds: st.Box) -> bool:
        return False

    # ------------------------------------------------------------------ the keys of the actions on the page
    KEY_ERRORS = "no key at its place"  # (`_hold_key`'s log: NO_KEY)

    def _take_key(self, ident: int, mods: int, vk: int) -> int | None:
        """The key of the action *ident* (*vk* with exactly *mods*) read from the surface that has the keyboard, by
        its place (`EVDEV_CODES`); NO_KEY for a key that has none there. Nothing is grabbed."""
        code = EVDEV_CODES.get(int(vk))
        if code is None:
            return NO_KEY
        self._key_grabs[ident] = (code + X_KEYCODE_OFFSET, x_modifiers(mods), ())
        return None

    def _let_key(self, ident: int) -> None:
        found = self._key_grabs.pop(ident, None)
        if found is not None:
            self._repeats.forget(found[0])

    def _key_pump(self) -> None:
        """The keys every surface was given since the last call (the one with the keyboard's), each press with the
        very modifiers of a key held - Caps Lock and Num Lock aside, the compositor's repeats left out - the action's
        (`_hot_key`, Windows' own)."""
        for overlay in list(self._overlays.values()):
            events = overlay.key_events()
            if not events:
                continue
            numlock = overlay.numlock()
            for kind, keycode, state, at in events:
                if kind == xlib.KEY_RELEASE:
                    self._repeats.release(keycode, at)
                    continue
                if not self._repeats.press(keycode, at):
                    continue
                mods = xlib.without_locks(state, numlock)
                ident = next((i for i, (code, held, _sets) in self._key_grabs.items()
                              if code == keycode and held == mods), None)
                if ident is not None:
                    self._hot_key(ident)
