"""The reader's turn keys and wheel on X11, seen before the viewer gets them - the `keys` service of
`taslation.capture` (Windows': `capture.turnkeys`, whose `Turn` and `TurnKeys` - what a turn input is, its queue to the
Tk thread, its counters - are this service's too): what the following of the page turns starts from (`ui.turnfollow`:
``follow_turns = "keys"``).

X11 has no hook that sees every key before the programs do: a program sees a key of another's window only by grabbing
it. So the turn inputs are passive grabs on the viewer's own window, each one SYNCHRONOUS (`Hooks`):

* A turn key (`TURN_KEYSYMS`: the arrows, Space, Page Up and Page Down, Home and End - the keys of Windows' TURN_VKS)
  pressed alone or with Shift (Shift+Space turns back in many viewers; Caps Lock and Num Lock either way) while the
  viewer's window has the keyboard's focus, or a tick of the wheel (buttons 4 to 7) alone or with Shift with the
  pointer over it, activates its grab: the server freezes the keyboard (the pointer, for the wheel) and hands the
  event to this connection alone. The thread takes the capture's newest frame of the viewer by reference and stamps
  the turn (`TurnKeys.on_input`: the very code Windows' hooks call), then lets the event go on at once as if there had
  been no grab (XAllowEvents with ReplayKeyboard or ReplayPointer: the server delivers it where it would have gone, to
  the viewer) - the key is taken first and passed on, as on Windows. Nothing is sent to the viewer: the server gives it
  the very event it froze. A key held down repeats as the server repeats it, each press a turn, as the viewer takes
  it.
* With Ctrl, Alt or the Windows key held nothing is grabbed: the key is another command, the wheel with Ctrl zooms,
  and the viewer gets them as ever, no turn (Windows' hooks see them and let them be; the wheel with Alt or the
  Windows key, a turn there, is left to the window manager here, which binds such keys).
* A CLICK is no turn input on X11 (Windows' hooks see the left button too: a click some viewers turn the page for):
  the first button would be grabbed on the viewer's own window, where a window manager grabs it to give an unfocused
  window the focus at a click - a grab of TASlation's there would be refused, or would make the window manager's
  refused and take that click-to-focus from the viewer. Such a viewer's page is followed by its frames alone.
* A grab of the viewer's window holds only while that window has the keyboard's focus (a key) or the pointer (the
  wheel): a key typed into a window of TASlation's or of another program never comes here, and nothing has to watch
  which window is in front - Windows' *wanted* is not asked, and its count of the turn keys pressed while the viewer
  was not in front (`TurnKeys.not_front`) stays 0. In editing (once the port has it) the lettering's window takes the
  mouse over the page, which is then not the viewer's: the wheel there is no turn, as on Windows. The grabs are made
  when the following names the viewer (`Hooks.refresh`, at a change of viewer) and let go when it names none and when
  the following ends (`Hooks.stop`); a window that is gone takes its grabs with it. A change of the keyboard's mapping
  (MappingNotify) has them made anew by the keys' symbols.
* A grab another client holds on the same key or button, modifiers and window cannot be made: counted
  (`Hooks.refused`) and logged once; that input is the viewer's then, unseen here.

The risk of a synchronous grab is a keyboard or a pointer frozen while the thread does not answer. Between the event
and its release the thread does nothing but the frame's look and the turn's stamp - a lock of the capture's taken for
a few attribute reads, and Python's interpreter lock, which another thread may hold up to its switch interval -; it
lets every event go on in a ``finally``; the X lock (`xlib.X_LOCK`, held by another thread while it puts or takes a
page's pixels) may delay that by some milliseconds. If the thread or the process ends, its connection closes and the
server lets everything go with it. What it costs is measured as on Windows (`TurnKeys.counters`)."""

from __future__ import annotations

import ctypes
import logging
import os
import select
import threading
import time
from typing import Any, Callable

from ..turnkeys import TURN_VKS, TURNS_KEPT, Turn, TurnKeys  # noqa: F401 (the same on X11)
from . import ON_X11, desktop, xlib

LOG = logging.getLogger(__name__)

# the turn keys by their keysyms (Left, Right, Up, Down, space, Prior, Next, Home, End), each with the virtual-key code
# of Windows' that `TurnKeys.on_input` takes (`TURN_VKS`: the names the turns are given by)
TURN_KEYSYMS: dict[int, int] = {0xFF51: 0x25, 0xFF53: 0x27, 0xFF52: 0x26, 0xFF54: 0x28, 0x0020: 0x20, 0xFF55: 0x21,
                                0xFF56: 0x22, 0xFF50: 0x24, 0xFF57: 0x23}
# the wheel's buttons (up, down, left, right) as Windows' wheel deltas (a tick: 120; to the right is positive there)
WHEEL_DELTAS = {4: 120, 5: -120, 6: -120, 7: 120}
GRABBED_MODIFIERS = (0, xlib.SHIFT_MASK)  # each input grabbed alone and with Shift (Caps Lock, Num Lock: either way)
COMMANDS = xlib.CONTROL_MASK | xlib.MOD1_MASK | xlib.MOD4_MASK  # held, they make a key another command
JOIN_S = 2.0


def foreground_root() -> int:
    """The program's window in front (`_NET_ACTIVE_WINDOW`; 0: none, or no X): what the following of the turns
    compares with the viewer's (`root_of`)."""
    return desktop.foreground_window()


def root_of(hwnd: int) -> int:
    """The program's top-level window the window *hwnd* belongs to (`desktop.program_window`; *hwnd* itself where X
    names none; 0 for none): the viewer's, which the grabs are made on (`TurnKeys.viewer_root`)."""
    return desktop.program_window(hwnd) or int(hwnd or 0)


def keysym_of(vk: int) -> int | None:
    """The keysym of a key of the actions on the page, given as Windows' virtual-key code (`ui.shortcuts.VK`: Insert,
    Delete, F1-F24, the letters - their small letter's keysym, as X names the key); None for any other."""
    if vk == 0x2D:
        return 0xFF63  # Insert
    if vk == 0x2E:
        return 0xFFFF  # Delete
    if 0x70 <= vk <= 0x87:
        return 0xFFBE + vk - 0x70  # F1-F24
    if 0x41 <= vk <= 0x5A:
        return vk + 0x20  # a-z
    return None


def x_modifiers(mods: int) -> int:
    """RegisterHotKey's modifiers (MOD_ALT 1, MOD_CONTROL 2, MOD_SHIFT 4, MOD_WIN 8: `ui.shortcuts.MOD_BITS`) as X's
    masks (Mod1, Control, Shift, Mod4)."""
    out = 0
    for bit, mask in ((1, xlib.MOD1_MASK), (2, xlib.CONTROL_MASK), (4, xlib.SHIFT_MASK), (8, xlib.MOD4_MASK)):
        if mods & bit:
            out |= mask
    return out


class Repeats:
    """Which presses of a key of TASlation's are its first and which the server's repeats of it while it is held
    (Windows' MOD_NOREPEAT: a key held down is one press): a press of a key not let go of since (the repeats of a
    server with detectable auto-repeat), or one at the very time of the key's release (the release and press pairs of
    one without), is a repeat."""

    def __init__(self) -> None:
        self._down: set[int] = set()
        self._released: dict[int, int] = {}  # keycode -> the server's time of its last release

    def press(self, keycode: int, at: int) -> bool:
        """A press of *keycode* at the server's time *at*: whether it is a first press (not a repeat)."""
        first = keycode not in self._down and self._released.get(keycode) != at
        self._down.add(keycode)
        return first

    def release(self, keycode: int, at: int) -> None:
        self._down.discard(keycode)
        self._released[keycode] = at

    def forget(self, keycode: int) -> None:
        """*keycode* no longer TASlation's: its release, if it is held now, will go elsewhere."""
        self._down.discard(keycode)
        self._released.pop(keycode, None)


def turn_codes(keycode_of: Callable[[int], int]) -> dict[int, int]:
    """keycode -> Windows' virtual-key code (`TURN_KEYSYMS`) of each turn key the keyboard has (*keycode_of*: a
    keysym's keycode as the server maps it, 0 for none: that key is not grabbed)."""
    out: dict[int, int] = {}
    for keysym, vk in TURN_KEYSYMS.items():
        code = int(keycode_of(keysym) or 0)
        if code and code not in out:
            out[code] = vk
    return out


class Hooks:
    """The grabs of the turn inputs on the viewer's window, on a thread of their own with a connection of its own (see
    the module), named as Windows' low-level hooks are (`capture.turnkeys.Hooks`) and used the same way: each key
    press and wheel tick goes to *turns* (`TurnKeys.on_input`, timed); *viewer_root*() is the viewer's window (0:
    none). *wanted* is Windows' (whether the viewer or TASlation is in front) and not asked here: a grab of the
    viewer's window holds only where the viewer has the keyboard or the pointer. *recorder* (developer measuring's) is
    Windows' only."""

    def __init__(self, wanted: Callable[[], bool], viewer_root: Callable[[], int] | None = None,
                 turns: TurnKeys | None = None) -> None:
        self.wanted = wanted
        self.viewer_root = viewer_root or (lambda: 0)
        self.turns = turns
        self.recorder: Any = None
        self.hooked = False  # the grabs are made on a viewer's window
        self.installs = 0  # how many times they were made
        self.notices = 0  # the looks at the viewer named (`refresh`, a change of the keyboard's mapping)
        self.refused = 0  # grabs the server refused (another client holds the input)
        self.on = 0  # the window the grabs are made on (0: none)
        self._grabs: list[tuple[str, int, tuple[int, ...]]] = []  # ("key" or "button", its code, the modifier sets)
        self._codes: dict[int, int] = {}  # the turn keys' keycodes -> Windows' virtual-key codes
        self._logged = False
        self._again = False  # the viewer to be looked at again (`refresh`, a new keyboard mapping)
        self._thread: threading.Thread | None = None
        self._started = threading.Event()
        self._stop = threading.Event()
        self._pipe_lock = threading.Lock()
        self._wake_r = self._wake_w = -1  # (what makes the thread look at once: `refresh`, `stop`)

    def start(self) -> bool:
        """The thread started (X11 only); whether it was."""
        if not ON_X11 or self._thread is not None:
            return False
        self._wake_r, self._wake_w = os.pipe()
        os.set_blocking(self._wake_w, False)
        self._thread = threading.Thread(target=self._run, name="taslation-turn-keys", daemon=True)
        self._thread.start()
        self._started.wait(2.0)
        return True

    def refresh(self) -> None:
        """(any thread) The thread looks again at the viewer named (it changed): its grabs made on the new one."""
        self._again = True
        self._poke()

    def stop(self) -> None:
        """The grabs let go and the thread ended."""
        self._stop.set()
        self._poke()
        if self._thread is not None:
            self._thread.join(timeout=JOIN_S)
        self._thread = None

    def _poke(self) -> None:
        with self._pipe_lock:
            if self._wake_w >= 0:
                try:
                    os.write(self._wake_w, b"!")
                except OSError:  # (woken many times over already: the pipe is full)
                    pass

    def _close_pipe(self) -> None:
        with self._pipe_lock:
            for fd in (self._wake_r, self._wake_w):
                if fd >= 0:
                    os.close(fd)
            self._wake_r = self._wake_w = -1

    # ------------------------------------------------------------------ the thread
    def _run(self) -> None:
        try:
            c = xlib.Connection()
        except xlib.XUnavailable as e:
            LOG.info("turn keys: no connection to the X server (%s): the turns are not seen", e)
            self._started.set()
            self._close_pipe()
            return
        try:
            self._started.set()
            self._look(c)
            self._loop(c)
        finally:
            with c.lock:
                self._ungrab(c)
                c.close()  # (and whatever was left the server lets go of with the connection)
            self._close_pipe()

    def _loop(self, c: xlib.Connection) -> None:
        """The events taken as they come and the viewer looked at again when asked (see the module), until `stop`:
        nothing is done between them (the thread waits for its connection and its pipe, no timer)."""
        fd = int(c.x11.XConnectionNumber(c.dpy))
        while not self._stop.is_set():
            events = self._read(c)
            if events:
                for event in events:
                    self._event(c, event)
                continue  # (a round trip of the event's may have read more: none waits unseen in Xlib's queue)
            if self._again:
                self._again = False
                self._look(c)
                continue
            readable = select.select([fd, self._wake_r], [], [])[0]
            if self._wake_r in readable:
                try:
                    os.read(self._wake_r, 4096)
                except OSError:
                    pass

    def _read(self, c: xlib.Connection) -> list[tuple[int, int, int, int]]:
        """The grabs' events come so far: (KEY_PRESS or BUTTON_PRESS, the keycode or the button, the state, the
        server's time), the oldest first; a new keyboard mapping taken in on the way."""
        out = []
        event = xlib.XEvent()
        with c.lock:
            while c.x11.XPending(c.dpy) > 0:
                c.x11.XNextEvent(c.dpy, ctypes.byref(event))
                kind = int(event.type)
                if kind == xlib.MAPPING_NOTIFY:
                    c.x11.XRefreshKeyboardMapping(ctypes.byref(event))
                    self._again = True  # (the keys grabbed anew by their symbols)
                elif kind == xlib.KEY_PRESS:
                    k = event.xkey
                    out.append((kind, int(k.keycode), int(k.state), int(k.time)))
                elif kind == xlib.BUTTON_PRESS:
                    b = event.xbutton
                    out.append((kind, int(b.button), int(b.state), int(b.time)))
        return out

    def _event(self, c: xlib.Connection, event: tuple[int, int, int, int]) -> None:
        """A press a grab froze on: the turn it is stamped (`TurnKeys.on_input`), timed, and the press let go on to
        the viewer whatever happened (`_let_go`)."""
        kind, detail, state, at = event
        try:
            turns = self.turns
            if turns is None:
                return
            t0 = time.perf_counter()
            if kind == xlib.KEY_PRESS:
                vk = self._codes.get(detail)
                if vk is None:
                    return
                turn = turns.on_input("key", vk, True, modifiers=bool(state & COMMANDS))
            elif detail in WHEEL_DELTAS:
                turn = turns.on_input("wheel", WHEEL_DELTAS[detail], True,
                                      modifiers=bool(state & xlib.CONTROL_MASK))
            else:
                return
            turns.timed(1000.0 * (time.perf_counter() - t0), turn is not None)
        except Exception:  # noqa: BLE001 - never in the way of a key
            pass
        finally:
            self._let_go(c, kind, at)

    def _let_go(self, c: xlib.Connection, kind: int, at: int) -> None:
        """The press the grab froze on given on as if there had been no grab (the server delivers it to the viewer),
        the keyboard or the pointer free again."""
        mode = xlib.REPLAY_KEYBOARD if kind == xlib.KEY_PRESS else xlib.REPLAY_POINTER
        with c.lock:
            c.x11.XAllowEvents(c.dpy, mode, at)
            c.x11.XFlush(c.dpy)

    def _look(self, c: xlib.Connection) -> None:
        """The grabs made afresh on the viewer named now (none: let go of)."""
        self.notices += 1
        try:
            window = int(self.viewer_root() or 0)
        except Exception:  # noqa: BLE001 - not known: none
            window = 0
        with c.lock:
            self._ungrab(c)
            if window:
                self._grab(c, window)

    def _grab(self, c: xlib.Connection, window: int) -> None:
        """(under the lock) The turn keys and the wheel grabbed on *window* (see the module)."""
        self._codes = turn_codes(lambda keysym: int(c.x11.XKeysymToKeycode(c.dpy, keysym) or 0))
        wanted = [("key", code) for code in self._codes] + [("button", button) for button in WHEEL_DELTAS]
        refused, error = 0, 0
        for what, code in wanted:
            for mods in GRABBED_MODIFIERS:
                if what == "key":
                    failed, sets = c.grab_key(code, mods, window, True)
                else:
                    failed, sets = c.grab_button(code, mods, window)
                if failed:
                    refused, error = refused + 1, error or failed
                else:
                    self._grabs.append((what, code, sets))
        self.on = window if self._grabs else 0
        self.hooked = bool(self._grabs)
        self.installs += 1
        self.refused += refused
        if not self._logged:  # (said once: whether the grabs can work on this desktop)
            self._logged = True
            LOG.info("turn keys: grabs on the viewer's window %s", "made" if not refused else
                     f"made, {refused} of {len(wanted) * len(GRABBED_MODIFIERS)} refused (X error {error}: another "
                     "program holds them)")

    def _ungrab(self, c: xlib.Connection) -> None:
        """(under the lock) Every grab let go."""
        for what, code, sets in self._grabs:
            if what == "key":
                c.ungrab_key(code, sets, self.on)
            else:
                c.ungrab_button(code, sets, self.on)
        self._grabs = []
        self.on = 0
        self.hooked = False
