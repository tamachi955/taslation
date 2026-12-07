"""The see-through layer's window on X11: a picture with an alpha channel laid over the screen, which lets the pointer
through wherever it is not told to take it - what Windows' layered windows are to the see-through layer
(`capture.seethrough`), which draws its lettering and its side panes into them.

* A window of depth 32 (the screen's ARGB TrueColor visual, with a colormap of its own): the compositing manager
  blends it over what lies under it by its pixels' alpha, premultiplied as Windows' `UpdateLayeredWindow` takes it, so
  the picture is the very BGRA one the layer composes. Without a compositing manager (`composited`) the X server shows
  its colour bytes as they are - black where nothing is drawn -: whoever shows it asks first.
* Override-redirect: the window manager neither frames, places, stacks nor focuses it - it is never in the list of
  windows (`desktop.list_windows`), never in front, and never asks for the keyboard. It lies over the windows that were
  there when it was shown or raised (`raise_`); one raised later lies over it, as over a topmost window on Windows.
  No window type is given, so that no rule of a compositing manager's for menus or tooltips (a fade) applies to it,
  and `_NET_WM_BYPASS_COMPOSITOR` asks that it be composited always: a window of depth 32 shown unredirected would be
  black where it is clear.
* The picture is put once into a pixmap of the window's depth, which the server keeps as the window's background
  (`show`): whatever exposes the window - a move, a window above it gone - is painted again from it by the server
  itself, with no round trip to this process and nothing kept here. The put copies the picture through the connection
  (some 8 MB for a page of 1920 x 1080); MIT-SHM would spare that copy and is left for the measuring on a real desktop.
* Click-through by its input region (Shape 1.1): empty unless boxes are given (`take`), so that every press, wheel
  and pointer move goes to the window under it - the server's own hit test (`Connection.child_at`) passes it by, as
  ``WindowFromPoint`` passes Windows' WS_EX_TRANSPARENT window - and only the boxes given take them.
* A connection of its own, used under the X lock (`xlib.X_LOCK`) by any thread; it asks for no event but the presses
  and releases of the pointer's buttons where it takes the pointer, and its moves there if asked, when told to
  (`listen`, `presses`: a side pane's clicks; the lettering's presses, drags and moves while the page is edited), and
  the keys it is told to make its own (`grab_key`, `key_events`: the lettering's, the keys of the actions on the
  page). Whether any is waiting is asked without waiting (`pending`), and the connection's descriptor (`fileno`) is
  there for a wait on several. The pointer over it shows a cursor of the X server's cursor font (`set_cursor`).
  Closing it destroys the window with it and lets its keys go.
"""

from __future__ import annotations

import ctypes
import os
import socket
from typing import Sequence

import numpy as np

from . import xlib

TITLE = "TASlation"
CLASS = b"taslation\0TASlation\0"  # WM_CLASS: the instance and the class, each ended by a NUL
BYPASS_NEVER = 2  # _NET_WM_BYPASS_COMPOSITOR: the window is always composited
MAX_SIDE = 32767  # the X protocol's coordinates are 16-bit: no picture is wider or taller
NO_KEY = -1  # `Overlay.grab_key`'s error where no key of the keyboard has the symbol


class Overlay:
    """A see-through, click-through window of depth 32 over the screen (see the module), hidden until a picture is
    shown in it. `XUnavailable` where it cannot be made: no X server, no visual of depth 32, no input regions."""

    def __init__(self, title: str = TITLE) -> None:
        self.c = xlib.Connection()
        self.window = 0
        self.shown = False
        self.placed: tuple[int, int, int, int] | None = None  # (x, y, width, height) on the screen of the picture shown
        self._colormap, self._gc, self._visual = 0, 0, 0
        self._input: tuple[tuple[int, int, int, int], ...] | None = None  # the boxes that take the pointer
        self._buttons: list[tuple[int, int, int, int, int]] = []  # read, not taken yet (`presses`)
        self._keys: list[tuple[int, int, int, int]] = []  # ... (`key_events`)
        self._cursors: dict[int, int] = {}  # a shape of the cursor font -> the cursor made of it (`set_cursor`)
        self._shape: int | None = None  # the shape the window's cursor is now (None: the parent's, as made)
        self.remapped = False  # the keyboard's mapping changed since the holder last looked (`key_events`)
        try:
            with self.c.lock:
                self._make(title)
        except BaseException:
            self.c.close()  # (what was made goes with the connection)
            raise

    def _make(self, title: str) -> None:
        c = self.c
        if c.extension("Xext") is None or c.versions.get("Xext", (0, 0)) < (1, 1):
            raise xlib.XUnavailable("the X server has no input regions (the Shape extension 1.1)")
        info = c.argb_visual()
        if info is None:
            raise xlib.XUnavailable("the X server has no visual with an alpha channel (TrueColor of depth 32)")
        self.masks = (int(info.red_mask), int(info.green_mask), int(info.blue_mask))
        self.byte_order = int(c.x11.XImageByteOrder(c.dpy))
        try:
            xlib.channel_bytes(self.masks, self.byte_order)
        except ValueError as e:
            raise xlib.XUnavailable(f"the X server's visual of depth 32 is not one of 8-bit channels: {e}") from None
        self._visual = int(info.visual)
        c.errors()  # (an earlier request's error is not these')
        self._colormap = int(c.x11.XCreateColormap(c.dpy, c.root, info.visual, xlib.ALLOC_NONE) or 0)
        attrs = xlib.XSetWindowAttributes()
        attrs.background_pixel = 0  # (clear: alpha 0)
        attrs.border_pixel = 0  # (a window of another depth than its parent's must be given one)
        attrs.override_redirect = 1
        attrs.colormap = self._colormap
        mask = xlib.CW_BACK_PIXEL | xlib.CW_BORDER_PIXEL | xlib.CW_OVERRIDE_REDIRECT | xlib.CW_COLORMAP
        self.window = int(c.x11.XCreateWindow(c.dpy, c.root, 0, 0, 1, 1, 0, 32, xlib.INPUT_OUTPUT, info.visual, mask,
                                              ctypes.byref(attrs)) or 0)
        self._gc = int(c.x11.XCreateGC(c.dpy, self.window, 0, None) or 0) if self.window else 0
        if c.errors() or not self.window or not self._gc:
            raise xlib.XUnavailable("the X server made no window of depth 32")
        self._name(title)
        if not self.take(()):
            raise xlib.XUnavailable("the X server cannot make the window click-through")

    def _name(self, title: str) -> None:
        """The window's names (a compositing manager's rules and the tools that list windows read them) and its
        process (EWMH: with the computer's name)."""
        c, w = self.c, self.window
        c.set_prop(w, "WM_NAME", xlib.XA_STRING, title.encode("latin-1", "replace"))
        c.set_prop(w, "_NET_WM_NAME", c.atom("UTF8_STRING"), title.encode("utf-8"))
        c.set_prop(w, "WM_CLASS", xlib.XA_STRING, CLASS)
        try:
            host = socket.gethostname()  # (as Xlib and Tk take it; not `platform.node`, which may start a program)
        except OSError:
            host = ""
        if host:
            c.set_prop(w, "WM_CLIENT_MACHINE", xlib.XA_STRING, host.encode("latin-1", "replace"))
        c.set_prop(w, "_NET_WM_PID", xlib.XA_CARDINAL, [os.getpid()])
        c.set_prop(w, "_NET_WM_BYPASS_COMPOSITOR", xlib.XA_CARDINAL, [BYPASS_NEVER])

    def composited(self) -> bool:
        """Whether a compositing manager runs, which shows the window see-through (`Connection.compositing`)."""
        with self.c.lock:
            return bool(self.window) and self.c.compositing()

    def show(self, picture: np.ndarray, at: tuple[int, int]) -> bool:
        """*picture* (premultiplied BGRA, height x width x 4) shown with its top-left corner at *at* on the screen,
        over the windows there (mapped and raised when it was hidden). Whether it is shown: False where the server
        could not take it (no memory for its pixmap), or the window is closed."""
        width, height = picture_size(picture)
        data = xlib.in_server_order(picture, self.masks, self.byte_order)
        c = self.c
        x, y = int(at[0]), int(at[1])
        with c.lock:
            if not self.window:
                return False
            c.errors()  # (an earlier request's error is not these')
            pixmap = int(c.x11.XCreatePixmap(c.dpy, self.window, width, height, 32) or 0)
            image = c.x11.XCreateImage(c.dpy, self._visual, 32, xlib.Z_PIXMAP, 0, data.ctypes.data, width, height, 32,
                                       width * 4)
            if not pixmap or not image:
                if pixmap:
                    c.x11.XFreePixmap(c.dpy, pixmap)
                c.errors()
                return False
            try:
                c.x11.XPutImage(c.dpy, pixmap, self._gc, image, 0, 0, 0, 0, width, height)
            finally:
                image.contents.data = None  # (the pixels are the picture's, not Xlib's to free)
                c.x11.XDestroyImage(image)
            c.x11.XSetWindowBackgroundPixmap(c.dpy, self.window, pixmap)
            c.x11.XFreePixmap(c.dpy, pixmap)  # (the server keeps it as long as it is the background)
            c.x11.XMoveResizeWindow(c.dpy, self.window, x, y, width, height)
            if self.shown:
                c.x11.XClearWindow(c.dpy, self.window)  # (painted again from the new background)
            else:
                c.x11.XMapRaised(c.dpy, self.window)
            if c.errors():
                return False
            self.shown, self.placed = True, (x, y, width, height)
            return True

    def move(self, at: tuple[int, int]) -> bool:
        """The picture shown moved to *at* on the screen (the server paints it there from the background). Whether
        it was moved: False with none shown."""
        with self.c.lock:
            if not self.window or self.placed is None:
                return False
            x, y = int(at[0]), int(at[1])
            self.c.x11.XMoveWindow(self.c.dpy, self.window, x, y)
            if self.c.errors():
                return False
            self.placed = (x, y) + self.placed[2:]
            return True

    def hide(self) -> None:
        """The window taken off the screen (unmapped); `show` brings it back."""
        with self.c.lock:
            if self.window and self.shown:
                self.c.x11.XUnmapWindow(self.c.dpy, self.window)
                self.c.errors()
            self.shown = False

    def raise_(self) -> None:
        """The window shown laid over every other window again (one raised after it lies over it)."""
        with self.c.lock:
            if self.window and self.shown:
                self.c.x11.XRaiseWindow(self.c.dpy, self.window)
                self.c.errors()

    def take(self, boxes: Sequence[tuple[int, int, int, int]]) -> bool:
        """The pointer taken in *boxes* (left, top, right, bottom in the window) alone - presses, the wheel, moves -,
        let through everywhere else; with none, let through everywhere. Whether the window's input region is so."""
        wanted = tuple((int(left), int(top), int(right), int(bottom)) for left, top, right, bottom in boxes)
        with self.c.lock:
            if not self.window:
                return False
            if wanted == self._input:
                return True
            if not self.c.set_input(self.window, wanted):
                return False
            self._input = wanted
            return True

    def listen(self, moves: bool = False) -> bool:
        """The presses and releases of the pointer's buttons on the window (where it takes the pointer: `take`) asked
        for - and the pointer's moves over it, with *moves* -, to be read with `presses`. Whether they were."""
        mask = xlib.BUTTON_PRESS_MASK | xlib.BUTTON_RELEASE_MASK | (xlib.POINTER_MOTION_MASK if moves else 0)
        with self.c.lock:
            if not self.window:
                return False
            self.c.x11.XSelectInput(self.c.dpy, self.window, mask)
            return not self.c.errors()

    def presses(self) -> list[tuple[int, int, int, int, int]]:
        """The presses, releases and moves on the window since the last call (`listen`), the oldest first:
        (BUTTON_PRESS, BUTTON_RELEASE or MOTION_NOTIFY, x, y in the window, the button - 0 for a move -, the buttons
        and modifier keys held as it came: the event's state, Shift's SHIFT_MASK among them). A press is the window's
        until every button is released, wherever the pointer goes meanwhile (the server's automatic grab, Windows'
        capture): the moves and the release beyond the window come here too, their places outside it."""
        with self.c.lock:
            self._read()
            out, self._buttons = self._buttons, []
        return out

    def pending(self) -> bool:
        """Whether a press, a release, a move or a key of `presses` and `key_events` is waiting to be taken: what the
        connection has received is read, without waiting for more."""
        with self.c.lock:
            self._read()
            return bool(self._buttons or self._keys)

    def fileno(self) -> int:
        """The connection's descriptor, for a wait on it with others (``select``) - readable when the server has
        sent something; -1 once it is closed. Ask `pending` first: what Xlib has read already is no longer there."""
        with self.c.lock:
            return int(self.c.x11.XConnectionNumber(self.c.dpy)) if self.c.dpy else -1

    def buttons(self) -> int:
        """The pointer's buttons and the modifier keys held now (XQueryPointer's state, asked on this connection: the
        events the server sent before its answer are read on the way, `presses` gives them); 0 where it cannot be
        told."""
        with self.c.lock:
            return self.c.buttons() if self.c.dpy else 0

    def set_cursor(self, shape: int) -> bool:
        """The cursor the pointer shows over the window (where it takes the pointer) made the cursor font's *shape*
        (X11/cursorfont.h: XC_left_ptr, XC_hand2, ...; a cursor theme shows its own picture of it), each shape made
        once. Whether the window has it."""
        with self.c.lock:
            c = self.c
            if not self.window or not c.dpy:
                return False
            if shape == self._shape:
                return True
            cursor = self._cursors.get(shape)
            if cursor is None:
                cursor = self._cursors[shape] = int(c.x11.XCreateFontCursor(c.dpy, shape) or 0)
            if cursor:
                c.x11.XDefineCursor(c.dpy, self.window, cursor)
            if c.errors() or not cursor:
                return False
            self._shape = shape
            return True

    def key_events(self) -> list[tuple[int, int, int, int]]:
        """The presses and releases of the keys this connection grabbed (`grab_key`) since the last call, the oldest
        first: (KEY_PRESS or KEY_RELEASE, the keycode, the modifiers held - the event's state -, the server's time). A
        grabbed key's press makes the keyboard this connection's until the key is let go, so its release comes here
        too. A change of the keyboard's mapping met on the way sets ``remapped``: the keys are to be grabbed anew by
        their symbols."""
        with self.c.lock:
            self._read()
            out, self._keys = self._keys, []
        return out

    def _read(self) -> None:
        """(under the lock) The connection's events read and kept by kind (`presses`, `key_events`)."""
        c = self.c
        if not self.window or not c.dpy:
            return
        event = xlib.XEvent()
        while c.x11.XPending(c.dpy):
            c.x11.XNextEvent(c.dpy, ctypes.byref(event))
            kind = int(event.type)
            if kind in (xlib.BUTTON_PRESS, xlib.BUTTON_RELEASE) and int(event.xbutton.window) == self.window:
                button = event.xbutton
                self._buttons.append((kind, int(button.x), int(button.y), int(button.button), int(button.state)))
            elif kind == xlib.MOTION_NOTIFY and int(event.xmotion.window) == self.window:
                move = event.xmotion
                self._buttons.append((kind, int(move.x), int(move.y), 0, int(move.state)))
            elif kind in (xlib.KEY_PRESS, xlib.KEY_RELEASE):
                key = event.xkey
                self._keys.append((kind, int(key.keycode), int(key.state), int(key.time)))
            elif kind == xlib.MAPPING_NOTIFY:
                c.x11.XRefreshKeyboardMapping(ctypes.byref(event))
                self.remapped = True
        del self._buttons[:-256], self._keys[:-256]  # (no one taking them: the newest kept)

    def grab_key(self, keysym: int, modifiers: int) -> tuple[int, int, tuple[int, ...]]:
        """The key of the symbol *keysym* pressed with exactly *modifiers* (X's masks) made this connection's
        wherever the keyboard's focus is (a passive grab on the root window, Caps Lock and Num Lock either way: what
        Windows' RegisterHotKey is), its presses read with `key_events`. (its keycode, 0, the modifier sets grabbed)
        where it was; (0 or its keycode, the error, ()) where not: NO_KEY - no key of the keyboard has the symbol -, or
        the server's (BAD_ACCESS: another program holds the key)."""
        with self.c.lock:
            c = self.c
            if not self.window or not c.dpy:
                return 0, NO_KEY, ()
            keycode = int(c.x11.XKeysymToKeycode(c.dpy, keysym) or 0)
            if not keycode:
                return 0, NO_KEY, ()
            error, sets = c.grab_key(keycode, modifiers, c.root, False)
            return keycode, error, sets

    def ungrab_key(self, keycode: int, sets: Sequence[int]) -> None:
        """A key of `grab_key` let go (*sets*: the modifier sets it gave)."""
        with self.c.lock:
            if self.c.dpy and keycode:
                self.c.ungrab_key(keycode, sets, self.c.root)

    def numlock(self) -> int:
        """The modifier Num Lock is now (`xlib.Connection.numlock_mask`; 0: none)."""
        with self.c.lock:
            return self.c.numlock_mask() if self.c.dpy else 0

    def close(self) -> None:
        """The window destroyed and the connection closed; nothing of it is left on the server."""
        with self.c.lock:
            c = self.c
            if self.window and c.dpy:
                c.x11.XDestroyWindow(c.dpy, self.window)
                if self._gc:
                    c.x11.XFreeGC(c.dpy, self._gc)
                if self._colormap:
                    c.x11.XFreeColormap(c.dpy, self._colormap)
                for cursor in self._cursors.values():
                    if cursor:
                        c.x11.XFreeCursor(c.dpy, cursor)
            self.window, self._gc, self._colormap = 0, 0, 0
            self._cursors, self._shape = {}, None
            self.shown, self.placed, self._input = False, None, None
            c.close()


def picture_size(picture: np.ndarray) -> tuple[int, int]:
    """(width, height) of a picture the window can show: BGRA bytes (height x width x 4), neither side empty nor
    beyond the X protocol's coordinates; ValueError for any other."""
    if picture.dtype != np.uint8 or picture.ndim != 3 or picture.shape[2] != 4:
        raise ValueError(f"not a BGRA picture: {picture.dtype} {picture.shape}")
    height, width = int(picture.shape[0]), int(picture.shape[1])
    if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE):
        raise ValueError(f"a picture of {width} x {height} pixels cannot be shown")
    return width, height
