"""The see-through layer's surfaces in a Wayland session - what `capture.x11.overlay` is on X11 - of one of two kinds,
chosen by one question to the compositor and by nothing else (`overlay_kind`):

* LAYER_SHELL, where the compositor offers the layer shell (wlr-layer-shell-unstable-v1's ``zwlr_layer_shell_v1``):
  `LayerOverlay`, a layer surface of TASlation's own spoken over a connection of its own (`wire.Wire`, pure Python);
* XWAYLAND, where it does not: `NudgedOverlay`, the X11 port's override-redirect window under XWayland, made a pixel
  wider and given its size back after every change of its input region - the compositor takes an X window's new
  input region only with a new commit of its surface, which a change of the region alone does not make.

The lettering's surface and both side panes are always of the same kind. Both kinds have the X11 overlay's interface
(`show`, `move`, `hide`, `raise_`, `take`, `listen`, `presses`, `pending`, `fileno`, `buttons`, `set_cursor`,
`key_events`, `grab_key`, `ungrab_key`, `numlock`, `close`, `window`, `shown`, `placed`), and one more call,
`place(output, factor)`: the output the viewer is on and its frames' pixels to one of the compositor's logical units
(1 at scale 100 %). A picture is given in the frames' pixels and placed by a point of the desktop's coordinates - the
output's logical place plus a distance in those pixels (`capture.wayland.desktop`) -; a box `take` is given and a
press `presses` reads are in the picture's pixels.

A layer surface (`LayerOverlay`):

* lies on the overlay layer of the output it is placed on (`place`), named explicitly, never the one the compositor
  would choose; it is the picture's own size, anchored to the output's top and left edges and placed by its margins
  from them, with exclusive zone -1 - placed from the output's edges whatever panels reserve, reserving nothing (the
  probe's round 6: zone 0 is placed beside some panels and not beside others);
* is shown by a commit without a picture, the compositor's configure acknowledged, then its picture (premultiplied
  BGRA: wl_shm's ARGB8888 as it lies in memory) in a memory file of its own (memfd) shared through wl_shm, a new one
  at each `show`, the one before destroyed once the compositor lets it go (wl_buffer.release); where the frames'
  pixels are not the compositor's logical units, wp_viewporter gives the surface its logical size (an integer factor
  without it: the buffer's scale);
* is hidden by being destroyed with its role, and made anew at the next `show` - a compositor of the probe's round 6
  did not draw a layer surface shown again after it had been unmapped;
* lets every press through but in the boxes of its input region (`take`: wl_surface.set_input_region, applied at
  the surface's next commit, made at once while it is shown);
* tells the pointer's enter, moves, presses and releases on it as the X11 overlay does (`presses`, X's kinds, buttons
  and masks: `button_event`), the compositor's implicit grab keeping a press its own until it is released, and shows
  a cursor of cursor-shape-v1 where the compositor has it (`set_cursor`, by the X cursor font's shapes);
* gets keys only while the keyboard's focus is its own (`keyboard`: on demand - a press on it gives the focus, as a
  window's -, from the layer shell's version 4 on; never exclusive, which would take every key from every window):
  a Wayland client is given no key wherever the focus is, so `grab_key` never holds one (NO_GRAB).

What a compositor does with a layer surface beyond the protocol is not asked: nothing here names one."""

from __future__ import annotations

import itertools
import math
import os
import threading
import time
from typing import Any, Sequence

import numpy as np

from ..x11 import overlay as x11_overlay
from ..x11.overlay import MAX_SIDE, NO_KEY, picture_size  # noqa: F401 (the same names for both kinds)
from . import wire as wl
from .wire import Args, Output, WireError, i32, u32, wstring

LAYER_SHELL, XWAYLAND = "layer shell", "XWayland"  # `overlay_kind`'s answers
LAYER_SHELL_INTERFACE = "zwlr_layer_shell_v1"  # (the global whose offer makes the layer-shell kind)
NAMESPACE = "taslation"  # the layer surfaces' namespace (a compositor's rules may name it)
LAYER_OVERLAY = 3  # wlr-layer-shell's layer over every window, a full-screen one too
EDGE_TOP, EDGE_LEFT = 1, 4
KEYBOARD_NONE, KEYBOARD_ON_DEMAND = 0, 2  # (EXCLUSIVE, 1, is never asked for)
SHM_ARGB8888 = 0  # wl_shm's format: premultiplied B, G, R, A bytes as they lie in memory - the picture's own
CONFIGURE_S = 2.0  # how long `show` waits for the compositor's configure of a new surface
# `presses`' and `key_events`' kinds, X's (ButtonPress, ButtonRelease, MotionNotify, KeyPress, KeyRelease), and X's
# buttons for evdev's (BTN_LEFT, BTN_RIGHT, BTN_MIDDLE): what the layer reads of the X11 overlay
PRESS, RELEASE, MOVE, KEY_PRESS, KEY_RELEASE = 4, 5, 6, 2, 3
AXIS_NOTCH = 10.0  # a notch of the wheel in wl_pointer.axis's units (the compositors' step for one)
X_BUTTONS = {0x110: 1, 0x111: 3, 0x112: 2}
# the X cursor font's shapes (X11/cursorfont.h) the layer asks for -> cursor-shape-v1's: left_ptr default, hand2
# pointer, xterm text, fleur move, watch wait, crosshair, and the four corners' resizes
CURSOR_SHAPES = {68: 1, 60: 4, 152: 9, 52: 13, 150: 6, 34: 8, 134: 21, 136: 20, 14: 23, 12: 24}
NO_GRAB = -2  # `grab_key`'s error: a Wayland client is given no key wherever the keyboard's focus is
NUDGE_S = 0.1  # how long the XWayland window stays a pixel wider after its input region changed (`NudgedOverlay`)
WINDOW_IDS = itertools.count(0x7A000001)  # the surfaces' numbers (`LayerOverlay.window`): no window of anyone's


def overlay_kind(path: str | None = None) -> str:
    """Which kind of surface the layer uses in this session (see the module): LAYER_SHELL where the compositor offers
    zwlr_layer_shell_v1, else XWAYLAND; WireError where no compositor answers."""
    return LAYER_SHELL if LAYER_SHELL_INTERFACE in wl.offered(path) else XWAYLAND


def overlay_class(kind: str) -> type:
    """The class of the surfaces of *kind* (`overlay_kind`'s answer)."""
    return LayerOverlay if kind == LAYER_SHELL else NudgedOverlay


def region_rects(boxes: Sequence[tuple[int, int, int, int]], factor: float = 1.0) -> list[tuple[int, int, int, int]]:
    """`take`'s boxes (left, top, right, bottom in the picture's pixels) as wl_region.add's rectangles (x, y, width,
    height in the surface's logical units: each box's pixels divided by *factor*, widened to whole units); an empty
    box leaves nothing."""
    out = []
    for left, top, right, bottom in boxes:
        if right <= left or bottom <= top:
            continue
        x, y = math.floor(left / factor), math.floor(top / factor)
        out.append((x, y, math.ceil(right / factor) - x, math.ceil(bottom / factor) - y))
    return out


def button_event(code: int, pressed: bool, held: int) -> tuple[int, int, int, int]:
    """A wl_pointer.button in `presses`' form: (PRESS or RELEASE, X's button - 0 for one X has no number for -, the
    state as X gives it - the buttons held before the event, Button1Mask and on -, the buttons held after)."""
    button = X_BUTTONS.get(int(code), 0)
    mask = 1 << (7 + button) if button else 0
    after = (held | mask) if pressed else (held & ~mask)
    return (PRESS if pressed else RELEASE), button, held, after


def shm_buffer(w: wl.Wire, shm: int, picture: np.ndarray, released: Any = None) -> int:
    """A wl_buffer of *picture* (premultiplied BGRA, height x width x 4) in a memory file of its own (memfd_create)
    shared with the compositor through a pool made for it alone; *released* told the buffer's id when the compositor
    lets it go (wl_buffer.release). The buffer's id; this process keeps no descriptor of the file."""
    width, height = picture_size(picture)
    data = memoryview(np.ascontiguousarray(picture)).cast("B")
    size = len(data)
    fd = os.memfd_create("taslation-layer", getattr(os, "MFD_CLOEXEC", 1))
    try:
        os.ftruncate(fd, size)
        os.lseek(fd, 0, os.SEEK_SET)
        done = 0
        while done < size:
            done += os.write(fd, data[done:])
        pool = w.new_id()
        w.send(shm, 0, u32(pool) + i32(size), fds=[fd])  # create_pool(id, fd, size)
    finally:
        os.close(fd)  # (sent: the compositor has a descriptor of its own)
    buffer = w.new_id()
    if released is not None:
        w.handlers[buffer] = lambda opcode, _args: released(buffer) if opcode == 0 else None
    w.send(pool, 0, u32(buffer) + i32(0) + i32(width) + i32(height) + i32(width * 4) + u32(SHM_ARGB8888))
    w.send(pool, 1)  # destroy: the buffer keeps the memory as long as it lives
    return buffer


class LayerOverlay:
    """A see-through, click-through layer surface (see the module), hidden until a picture is shown in it.
    WireError where it cannot be made: no compositor, no layer shell, no wl_shm."""

    def __init__(self, title: str = x11_overlay.TITLE, path: str | None = None) -> None:
        self.title = title
        self.window = next(WINDOW_IDS)
        self.shown = self.closed = False
        self.placed: tuple[int, int, int, int] | None = None  # (x, y, width, height) of the picture, the desktop's
        self.remapped = False  # (the X11 overlay's: a Wayland client never has its keys taken anew)
        self.focused = False  # the keyboard's focus is the surface's (wl_keyboard.enter, leave)
        self.output: Output | None = None  # the output it lies on (`place`)
        self.factor = 1.0  # the frames' pixels to one logical unit there (`place`)
        self.surface = self.role = self.viewport = 0
        self.seat = self.shapes = self.viewporter = self.pointer = self.keyboard_id = self.cursor = 0
        self.compositor_version = self.shell_version = self.seat_version = 0
        self._outputs: dict[str, int] = {}  # an output's name -> its wl_output on this connection
        self._configured: int | None = None  # a configure's serial not acknowledged yet
        self._input: tuple[tuple[int, int, int, int], ...] = ()
        self._buttons: list[tuple[int, int, int, int, int]] = []
        self._keys: list[tuple[int, int, int, int]] = []
        self._held = 0  # the buttons held, as X's state has them (Button1Mask and on)
        self._axis = 0.0  # the wheel's turn not yet a notch (`_pointer_event`: axis)
        self._mods = 0  # the modifiers (wl_keyboard.modifiers: depressed, latched and locked, X's masks)
        self._at = (0, 0)  # the pointer's last place on the surface, in its logical units
        self._moves = self._listening = False
        self._keyboard = KEYBOARD_NONE
        self._caps = 0
        self._enter_serial: int | None = None
        self._shape = 0
        self._buffers: set[int] = set()
        self._let_go: set[int] = set()
        self._current = 0
        self.wire = wl.Wire(path)
        try:
            self._bind()
        except BaseException:
            self.wire.close()
            raise

    def _bind(self) -> None:
        w = self.wire
        found = {name: w.find(name) for name in ("wl_compositor", "wl_shm", "zwlr_layer_shell_v1", "wl_seat",
                                                  "wp_cursor_shape_manager_v1", "wp_viewporter")}
        if found["zwlr_layer_shell_v1"] is None:
            raise WireError("the compositor has no layer shell (zwlr_layer_shell_v1)")
        if found["wl_compositor"] is None or found["wl_shm"] is None:
            raise WireError("the compositor has no wl_compositor or no wl_shm")
        self.compositor_version = min(found["wl_compositor"][1], 4)
        self.compositor = w.bind(found["wl_compositor"][0], "wl_compositor", self.compositor_version)
        self.shm = w.bind(found["wl_shm"][0], "wl_shm", 1)
        self.shell_version = min(found["zwlr_layer_shell_v1"][1], 4)
        self.shell = w.bind(found["zwlr_layer_shell_v1"][0], "zwlr_layer_shell_v1", self.shell_version)
        if found["wl_seat"] is not None:
            self.seat_version = min(found["wl_seat"][1], 5)
            self.seat = w.bind(found["wl_seat"][0], "wl_seat", self.seat_version, self._seat_event)
        if found["wp_cursor_shape_manager_v1"] is not None:
            self.shapes = w.bind(found["wp_cursor_shape_manager_v1"][0], "wp_cursor_shape_manager_v1", 1)
        if found["wp_viewporter"] is not None:
            self.viewporter = w.bind(found["wp_viewporter"][0], "wp_viewporter", 1)
        for out in wl.read_outputs(w):
            self._outputs[out.name] = out.proxy

    # ------------------------------------------------------------------ the compositor's events
    def _seat_event(self, opcode: int, args: Args) -> None:
        if opcode == 0:  # capabilities: a pointer or a keyboard that came since is asked for now
            self._caps = args.u32()
            self._devices()

    def _devices(self) -> None:
        w = self.wire
        if self._listening and self._caps & 1 and not self.pointer:
            self.pointer = w.new_id()
            w.handlers[self.pointer] = self._pointer_event
            w.send(self.seat, 0, u32(self.pointer))  # get_pointer
            if self.shapes:
                self.cursor = w.new_id()
                w.send(self.shapes, 1, u32(self.cursor) + u32(self.pointer))  # get_pointer
        if self._keyboard != KEYBOARD_NONE and self._caps & 2 and not self.keyboard_id:
            self.keyboard_id = w.new_id()
            w.handlers[self.keyboard_id] = self._keyboard_event
            w.send(self.seat, 1, u32(self.keyboard_id))  # get_keyboard

    def _role_event(self, opcode: int, args: Args) -> None:
        if opcode == 0:  # configure(serial, width, height)
            serial = args.u32()
            if self.shown:  # (a new configure while shown: acknowledged, applied at the next commit)
                self.wire.send(self.role, 6, u32(serial))  # ack_configure
                self.wire.send(self.surface, 6)  # commit
            else:
                self._configured = serial
        elif opcode == 1:  # closed: the compositor took the surface away (its output gone, say)
            self._forget_surface(destroy=True)

    def _pixel(self, x: float, y: float) -> tuple[int, int]:
        return int(round(x * self.factor)), int(round(y * self.factor))

    def _pointer_event(self, opcode: int, args: Args) -> None:
        if opcode == 0:  # enter(serial, surface, x, y)
            self._enter_serial = args.u32()
            args.u32()
            self._at = (args.fixed(), args.fixed())
            if self._shape and self.cursor:
                self.wire.send(self.cursor, 1, u32(self._enter_serial) + u32(self._shape))  # set_shape
            if self._moves:
                self._buttons.append((MOVE, *self._pixel(*self._at), 0, self._held | self._mods))
        elif opcode == 2:  # motion(time, x, y)
            args.u32()
            self._at = (args.fixed(), args.fixed())
            if self._moves:
                self._buttons.append((MOVE, *self._pixel(*self._at), 0, self._held | self._mods))
        elif opcode == 3:  # button(serial, time, button, state)
            args.u32()
            args.u32()
            code, state = args.u32(), args.u32()
            kind, button, before, self._held = button_event(code, state == 1, self._held)
            self._buttons.append((kind, *self._pixel(*self._at), button, before | self._mods))
        elif opcode == 4:  # axis(time, axis, value): the wheel, told as X11 tells it - a press of button 4 (up) or 5
            args.u32()  # (down) for each AXIS_NOTCH of its turn
            axis, value = args.u32(), args.fixed()
            if axis == 0:  # (vertical_scroll; positive: down)
                self._axis += value
                while abs(self._axis) >= AXIS_NOTCH:
                    down = self._axis > 0
                    self._axis -= AXIS_NOTCH if down else -AXIS_NOTCH
                    self._buttons.append((PRESS, *self._pixel(*self._at), 5 if down else 4, self._held | self._mods))
        del self._buttons[:-256]  # (no one taking them: the newest kept)

    def _keyboard_event(self, opcode: int, args: Args) -> None:
        if opcode == 0:  # keymap(format, fd, size): not needed - X's keycodes are evdev's and 8
            args.u32()
            fd = args.fd()
            if fd >= 0:
                os.close(fd)
        elif opcode == 1:  # enter(serial, surface, keys)
            self.focused = True
        elif opcode == 2:  # leave(serial, surface)
            self.focused = False
        elif opcode == 3:  # key(serial, time, key, state)
            args.u32()
            when, key, state = args.u32(), args.u32(), args.u32()
            self._keys.append((KEY_PRESS if state == 1 else KEY_RELEASE, key + 8, self._mods, when))
            del self._keys[:-256]
        elif opcode == 4:  # modifiers(serial, depressed, latched, locked, group)
            args.u32()
            self._mods = args.u32() | args.u32() | args.u32()

    def _released(self, buffer: int) -> None:
        self._let_go.add(buffer)
        if buffer != self._current:
            self._destroy_buffer(buffer)

    def _destroy_buffer(self, buffer: int) -> None:
        if buffer in self._buffers:
            self.wire.send(buffer, 0)  # destroy
            self._buffers.discard(buffer)
        self._let_go.discard(buffer)
        self.wire.handlers.pop(buffer, None)

    # ------------------------------------------------------------------ the requests
    def place(self, output: Output | None, factor: float = 1.0) -> None:
        """The output the surface lies on from its next `show` (None: the first the compositor has) and how many of
        the frames' pixels make one of its logical units there; a shown surface on another output is made anew."""
        changed = output is not None and (self.output is None or output.name != self.output.name)
        self.output, self.factor = output, float(factor) if factor > 0 else 1.0
        if changed and self.shown:
            self._forget_surface(destroy=True)

    def _logical(self, at: tuple[int, int]) -> tuple[int, int]:
        """The desktop's point *at* as the surface's margins from its output's top and left edges."""
        ox, oy = (self.output.x, self.output.y) if self.output is not None else (0, 0)
        return int(round((at[0] - ox) / self.factor)), int(round((at[1] - oy) / self.factor))

    def _set_input(self) -> None:
        w = self.wire
        region = w.new_id()
        w.send(self.compositor, 1, u32(region))  # create_region
        for x, y, width, height in region_rects(self._input, self.factor):
            w.send(region, 1, i32(x) + i32(y) + i32(width) + i32(height))  # add
        w.send(self.surface, 5, u32(region))  # set_input_region (empty: every press goes through)
        w.send(region, 0)  # destroy (the surface keeps its own copy)

    def _size_of(self, width: int, height: int) -> tuple[int, int]:
        return max(1, int(round(width / self.factor))), max(1, int(round(height / self.factor)))

    def _make(self, width: int, height: int, at: tuple[int, int]) -> bool:
        """A new surface with its role - output, layer, edges, zone, keyboard, size, margins, input region -
        committed without a picture, the compositor's configure waited for (CONFIGURE_S) and acknowledged. Whether it
        came."""
        w = self.wire
        output = self._outputs.get(self.output.name, 0) if self.output is not None else 0
        self.surface = w.new_id()
        w.send(self.compositor, 0, u32(self.surface))  # create_surface
        if self.factor != 1.0:
            if self.viewporter:
                self.viewport = w.new_id()
                w.send(self.viewporter, 1, u32(self.viewport) + u32(self.surface))  # get_viewport
            elif self.factor == int(self.factor) and self.compositor_version >= 3:
                w.send(self.surface, 8, i32(int(self.factor)))  # set_buffer_scale
            else:
                raise WireError(f"the compositor cannot show a picture at {self.factor:g} of its units "
                                "(no wp_viewporter)")
        self.role = w.new_id()
        w.handlers[self.role] = self._role_event
        w.send(self.shell, 0, u32(self.role) + u32(self.surface) + u32(output) + u32(LAYER_OVERLAY)
               + wstring(NAMESPACE))  # get_layer_surface(id, surface, output, layer, namespace)
        self._set_input()
        size = self._size_of(width, height)
        x, y = self._logical(at)
        w.send(self.role, 1, u32(EDGE_TOP | EDGE_LEFT))  # set_anchor
        w.send(self.role, 2, i32(-1))  # set_exclusive_zone
        w.send(self.role, 4, u32(self._keyboard))  # set_keyboard_interactivity
        w.send(self.role, 0, u32(size[0]) + u32(size[1]))  # set_size
        w.send(self.role, 3, i32(y) + i32(0) + i32(0) + i32(x))  # set_margin(top, right, bottom, left)
        self._configured = None
        w.send(self.surface, 6)  # commit without a picture: the compositor answers with a configure
        end = time.monotonic() + CONFIGURE_S
        while self._configured is None and self.role and time.monotonic() < end:
            w.pump(end - time.monotonic())
        if self._configured is None or not self.role:
            self._forget_surface(destroy=True)
            return False
        w.send(self.role, 6, u32(self._configured))  # ack_configure
        self._configured = None
        return True

    def _forget_surface(self, destroy: bool = False) -> None:
        """The surface and its role gone - destroyed here with *destroy*, else the compositor's doing - and every
        picture of it with them: not shown."""
        w = self.wire
        try:
            if destroy:
                if self.role:
                    w.send(self.role, 7)  # destroy
                if self.viewport:
                    w.send(self.viewport, 0)  # destroy
                if self.surface:
                    w.send(self.surface, 0)  # destroy
            for buffer in list(self._buffers):
                w.send(buffer, 0)  # destroy
        except WireError:
            self.closed = True
        for obj in (self.role, *self._buffers):
            w.handlers.pop(obj, None)
        self.surface = self.role = self.viewport = self._current = 0
        self._buffers, self._let_go = set(), set()
        self.shown, self.placed, self.focused = False, None, False

    def _put(self, picture: np.ndarray) -> None:
        """*picture* attached, damaged whole and committed: the surface shown."""
        w = self.wire
        width, height = picture_size(picture)
        buffer = shm_buffer(w, self.shm, picture, self._released)
        self._buffers.add(buffer)
        w.send(self.surface, 1, u32(buffer) + i32(0) + i32(0))  # attach
        if self.viewport:
            logical = self._size_of(width, height)
            w.send(self.viewport, 2, i32(logical[0]) + i32(logical[1]))  # set_destination
        if self.compositor_version >= 4:
            w.send(self.surface, 9, i32(0) + i32(0) + i32(width) + i32(height))  # damage_buffer
        else:
            w.send(self.surface, 2, i32(0) + i32(0) + i32(width) + i32(height))  # damage
        w.send(self.surface, 6)  # commit
        before, self._current = self._current, buffer
        if before and before in self._let_go:
            self._destroy_buffer(before)
        self.shown = True

    def _guarded(self, step: Any) -> bool:
        """*step* done; a connection the compositor closed or broke makes the surface closed: False."""
        if self.closed:
            return False
        try:
            return bool(step())
        except (OSError, WireError):
            self.closed, self.shown, self.placed = True, False, None
            return False

    def composited(self) -> bool:
        """Always: a Wayland compositor blends every surface by its alpha."""
        return True

    def show(self, picture: np.ndarray, at: tuple[int, int]) -> bool:
        """*picture* (premultiplied BGRA, height x width x 4, the frames' pixels) shown with its top-left corner at
        *at* (the desktop's point) on the output it is placed on, over every window. Whether it is shown: False where
        the compositor gave no configure within CONFIGURE_S, took the surface away, or closed the connection."""
        width, height = picture_size(picture)
        x, y = int(at[0]), int(at[1])

        def step() -> bool:
            if not self.shown:
                if not self._make(width, height, (x, y)):
                    return False
            elif self.placed is not None:
                if (width, height) != self.placed[2:]:
                    size = self._size_of(width, height)
                    self.wire.send(self.role, 0, u32(size[0]) + u32(size[1]))  # set_size
                if (x, y) != self.placed[:2]:
                    lx, ly = self._logical((x, y))
                    self.wire.send(self.role, 3, i32(ly) + i32(0) + i32(0) + i32(lx))  # set_margin
            self._put(picture)
            self.wire.roundtrip()
            if self.shown:
                self.placed = (x, y, width, height)
            return self.shown
        return self._guarded(step)

    def move(self, at: tuple[int, int]) -> bool:
        """The picture shown moved to *at* (its margins, applied at the commit). Whether it was: False with none."""
        if not self.shown or self.placed is None:
            return False
        x, y = int(at[0]), int(at[1])

        def step() -> bool:
            lx, ly = self._logical((x, y))
            self.wire.send(self.role, 3, i32(ly) + i32(0) + i32(0) + i32(lx))  # set_margin
            self.wire.send(self.surface, 6)  # commit
            self.wire.roundtrip()
            if self.placed is not None:
                self.placed = (x, y) + self.placed[2:]
            return self.shown
        return self._guarded(step)

    def hide(self) -> None:
        """The surface destroyed (see the module); `show` makes it anew."""
        def step() -> bool:
            self._forget_surface(destroy=True)
            self.wire.roundtrip()
            return True

        if self.shown or self.surface:
            self._guarded(step)
        self.shown = False

    def raise_(self) -> None:
        """Nothing to do: a surface of the overlay layer lies over every window."""

    def take(self, boxes: Sequence[tuple[int, int, int, int]]) -> bool:
        """The pointer taken in *boxes* (left, top, right, bottom in the picture's pixels) alone, let through
        everywhere else; with none, let through everywhere - at once where the surface is shown, else as it is made.
        Whether it is so."""
        wanted = tuple((int(a), int(b), int(c), int(d)) for a, b, c, d in boxes)
        if self.closed:
            return False
        if wanted == self._input:
            return True
        self._input = wanted
        if not self.surface:
            return True

        def step() -> bool:
            self._set_input()
            if self.shown:
                self.wire.send(self.surface, 6)  # commit
            self.wire.roundtrip()
            return True
        return self._guarded(step)

    def listen(self, moves: bool = False) -> bool:
        """The pointer's presses and releases where the surface takes it - and its moves over it, with *moves* -, to be
        read with `presses`. Whether the seat has a pointer (it is asked for as soon as the seat has one)."""
        self._listening, self._moves = True, moves

        def step() -> bool:
            self._devices()
            self.wire.roundtrip()
            return True

        if self.seat:
            self._guarded(step)
        return bool(self.pointer)

    def keyboard(self, wanted: bool) -> bool:
        """The keyboard's focus given to the surface by a press on it, as a window's (on demand, the layer shell's
        version 4 on), or never (*wanted* False); applied at the surface's next commit. Whether the compositor has
        it. Never exclusive (see the module)."""
        mode = KEYBOARD_ON_DEMAND if wanted else KEYBOARD_NONE
        if wanted and self.shell_version < 4:
            return False
        if mode == self._keyboard:
            return True
        self._keyboard = mode

        def step() -> bool:
            if self.seat:
                self._devices()
            if self.role:
                self.wire.send(self.role, 4, u32(mode))  # set_keyboard_interactivity
                if self.shown:
                    self.wire.send(self.surface, 6)  # commit
            self.wire.roundtrip()
            return True
        return self._guarded(step)

    def _read(self) -> None:
        def step() -> bool:
            self.wire.dispatch()
            return True

        self._guarded(step)

    def presses(self) -> list[tuple[int, int, int, int, int]]:
        """The presses, releases and moves since the last call, the oldest first, as the X11 overlay gives them:
        (PRESS, RELEASE or MOVE, x, y in the picture's pixels, X's button - 0 for a move -, the buttons and modifiers
        held as it came, X's masks)."""
        self._read()
        out, self._buttons = self._buttons, []
        return out

    def pending(self) -> bool:
        """Whether a press, a move or a key is waiting (`presses`, `key_events`): what came is read, not waited for."""
        self._read()
        return bool(self._buttons or self._keys)

    def fileno(self) -> int:
        """The connection's descriptor, for a wait on it with others; -1 once closed."""
        return -1 if self.closed else self.wire.fileno()

    def buttons(self) -> int:
        """The buttons and modifiers held as the last events told them (X's masks): a Wayland client cannot ask."""
        self._read()
        return self._held | self._mods

    def set_cursor(self, shape: int) -> bool:
        """The cursor over the surface made the X cursor font's *shape*, as cursor-shape-v1 names it (`CURSOR_SHAPES`),
        now where the pointer is over it, else as it comes. Whether the compositor has the protocol and the shape."""
        named = CURSOR_SHAPES.get(int(shape), 0)
        if not named or not self.shapes:
            return False
        if named == self._shape:
            return True
        self._shape = named
        if self.cursor and self._enter_serial is not None:
            serial = self._enter_serial

            def step() -> bool:
                self.wire.send(self.cursor, 1, u32(serial) + u32(named))  # set_shape(serial, shape)
                return True
            return self._guarded(step)
        return True

    def key_events(self) -> list[tuple[int, int, int, int]]:
        """The keys that came while the surface had the keyboard's focus (`keyboard`), as the X11 overlay gives them:
        (KEY_PRESS or KEY_RELEASE, X's keycode, the modifiers held, the compositor's time in ms)."""
        self._read()
        out, self._keys = self._keys, []
        return out

    def grab_key(self, keysym: int, modifiers: int) -> tuple[int, int, tuple[int, ...]]:
        """Never: a Wayland client is given no key wherever the keyboard's focus is - (0, NO_GRAB, ())."""
        del keysym, modifiers
        return 0, NO_GRAB, ()

    def ungrab_key(self, keycode: int, sets: Any) -> None:
        """Nothing to let go (`grab_key`)."""

    def numlock(self) -> int:
        """Num Lock's mask among the modifiers: X's Mod2, as the standard keymaps have it."""
        return 1 << 4

    def close(self) -> None:
        """The surface and everything of it destroyed, the connection closed: nothing of it is left."""
        w = self.wire
        try:
            if not self.closed:
                self._forget_surface(destroy=True)
                if self.cursor:
                    w.send(self.cursor, 0)  # destroy
                if self.seat_version >= 3:
                    if self.pointer:
                        w.send(self.pointer, 1)  # release
                    if self.keyboard_id:
                        w.send(self.keyboard_id, 0)  # release
                w.roundtrip(2.0)
        except (OSError, WireError):
            pass
        finally:
            w.close()
            self.closed, self.shown, self.placed = True, False, None


class NudgedOverlay(x11_overlay.Overlay):
    """The X11 port's overlay (`capture.x11.overlay.Overlay`) under XWayland (see the module): after each change of its
    input region while it is shown, the window is made a pixel wider and, NUDGE_S later, given its size back - each a
    new commit of its surface, at which the compositor takes the region. *path* is not used: XWayland is reached
    through $DISPLAY. Its pictures are drawn at the X server's units (`place`: the factor must be 1)."""

    factor = 1.0
    output: Output | None = None

    def __init__(self, title: str = x11_overlay.TITLE, path: str | None = None) -> None:
        del path
        super().__init__(title)

    def place(self, output: Output | None, factor: float = 1.0) -> None:
        """The output and the frames' pixels to one of its units: the X server's units are the compositor's logical
        ones here, so a picture at another factor is shown at its own pixels' size (noted in `factor`)."""
        self.output, self.factor = output, float(factor) if factor > 0 else 1.0

    def take(self, boxes: Sequence[tuple[int, int, int, int]]) -> bool:
        before = self._input
        ok = super().take(boxes)
        if ok and self._input != before and self.shown and self.placed is not None:
            self._nudge()
        return ok

    def _nudge(self) -> None:
        """The window a pixel wider now, and its own size - its place as it is then - again NUDGE_S later on a timer's
        thread of its own (`_unnudge`): two commits of its surface, the caller (the layer's thread) never held. While
        a size is still to be given back, a nudge only makes the window wider again: the one timer gives the newest
        size back."""
        c = self.c
        x, y, width, height = self.placed
        with c.lock:
            if not self.window or not c.dpy:
                return
            c.x11.XMoveResizeWindow(c.dpy, self.window, x, y, width + 1, height)
            c.x11.XFlush(c.dpy)
        lock = self.__dict__.setdefault("_nudge_lock", threading.Lock())
        with lock:
            if self.__dict__.get("_restore") is not None:
                return
            timer = threading.Timer(NUDGE_S, self._unnudge)
            timer.daemon = True
            self._restore = timer
        timer.start()

    def _unnudge(self) -> None:
        """(the timer's thread) The window's own size given back, at its place as it is now."""
        with self.__dict__.setdefault("_nudge_lock", threading.Lock()):
            self._restore = None
        c = self.c
        with c.lock:
            if self.window and c.dpy and self.placed is not None:
                c.x11.XMoveResizeWindow(c.dpy, self.window, *self.placed)
                c.x11.XFlush(c.dpy)
                c.errors()

    def close(self) -> None:
        """The size to be given back forgotten (the window goes), then the X11 overlay's own close."""
        timer = self.__dict__.get("_restore")
        if timer is not None:
            timer.cancel()
            self._restore = None
        super().close()
