"""The reader's turn keys, wheel and clicks on macOS, seen before the viewer gets them - the `keys` service of
`taslation.capture` (Windows': `capture.turnkeys`, whose `Turn` and `TurnKeys` - what a turn input is, its queue to
the Tk thread, its counters - are this service's too): what the following of the page turns starts from
(`ui.turnfollow`: ``follow_turns = "keys"``).

macOS's way to see an input before the program it goes to is an EVENT TAP of CoreGraphics' (`Hooks`): a function the
window server calls with each event of the kinds asked for, on the run loop of the thread that made the tap, and that
gives the event on - this one always gives it on, unchanged. The tap is ACTIVE (it filters, though it filters nothing
out): the event waits in the window server until the function returns, so the frame of the page as the key came is
secured first (`TurnKeys.on_input`: the very code Windows' hooks call; the capture's newest frame by reference) and the
key, the wheel's tick or the click goes on to the viewer after - the key is taken first and passed on, as on Windows.
Nothing is sent to the viewer: the window server delivers the very event it held. (The keys of TASlation's actions on
the page are the one thing the tap takes out: see the end.)

* It is placed where the window server has annotated each event with the program it goes to
  (``kCGAnnotatedSessionEventTap``, the head of that place): a key's target process is known there.
* A turn key (`TURN_KEYCODES`: the arrows, Space, Page Up and Page Down, Home and End - the keys of Windows'
  TURN_VKS) pressed while the viewer's program is the one the key goes to and the viewer's window is the one in front
  (as the tap's thread last looked: `WANTED_S`), is a turn; with Command, Control or Option held it is another command
  and none (Windows' Ctrl, Alt, Windows key). A key held down repeats as macOS repeats it, each press a turn, as the
  viewer takes it.
* A tick of the wheel over the viewer's window (the window the window server names as the one that takes the event
  there: in Reader mode the see-through layer lets every press through and the viewer is found under it; while
  editing the lettering's window takes the mouse and the wheel is no turn, as on Windows; where the window server
  names no window for the event, one that goes to the viewer's program at a place within the viewer's window:
  `Hooks._over`) with neither Control nor Command held (zoom) is a turn - a mouse's wheel each tick; a trackpad's or a
  smooth wheel's gesture once, at its first movement (`Wheel`), its momentum none.
* A CLICK of the primary button on the viewer's window (pressed and let go over it within DRAG_PX, neither Control -
  macOS's secondary click - nor Command held) is a turn input as on Windows (`TurnKeys.on_press`, `on_release`).
* The tap is made once and ENABLED only while it is wanted (*wanted*: the viewer's window or one of TASlation's in
  front - Windows' rule) and a viewer is named; disabled, no event passes through it. macOS gives no notice of the
  window in front that is cheap to have on this thread, so the thread looks every WANTED_S (the windows in front asked
  of the window server: `desktop.foreground_window`) and at once at each `refresh` (the viewer chosen changed) and
  `stop`; it waits in its run loop meanwhile, which runs the tap's function as events come.
* The permission. macOS lets a program filter the keys of other programs only with the ACCESSIBILITY permission, which
  the person grants in System Settings (Privacy & Security): without it the tap is never asked for (no dialog of the
  system's is ever brought up: `quartz.accessibility_allowed` looks), counted as refused (`Hooks.refused`) and the
  permission named in the log once; the turns are followed by the frames alone then. It is looked at again every
  RETRY_S while the tap is wanted, so a permission granted meanwhile is taken up.
* macOS disables a tap whose function keeps the event waiting too long (`DISABLED_BY_TIMEOUT`), or "by user input"
  (`DISABLED_BY_INPUT`: kCGEventTapDisabledByUserInput, of which Apple's header says no more - the secure input of a
  password field, say, whose keys a tap never sees anyway): the function is told by a notice in place of an event, the
  tap is enabled again at it while wanted, each kind counted (`Hooks.disabled`) and said in the log once, the last
  notice kept as it came (`Hooks.last_disabled`: with the time since TASlation's own last disabling and enabling of the
  tap). A disabled tap is passed by: the events meanwhile go on to their programs, none lost, unseen by it - a turn
  among them is followed by the frames.
* The notice of the "input" kind is ALSO the window server's echo of TASlation's own disabling: on GitHub's macOS
  runner, where no one types, the one such notice of the keys test came 0.1 ms after the tap was disabled at its
  making (ci/linux-29: the tap was made enabled, as CGEventTapCreate makes every tap - it has no option to make one
  disabled -, disabled at once and enabled by the same look). So the tap is made only where it is wanted and left
  enabled as it is made - enabled once, never disabled and enabled again -, and an "input" notice within ECHO_S of
  TASlation's own disabling (the tap no longer wanted) is counted apart (``own``) and not said.

HELD, NOT SWALLOWED. The hold of a turn input until the page on show is secured is the function's own call, as on
Windows (the low-level hook's callback, `CallNextHookEx` after the frame is secured) and on X11 (a synchronous grab,
`XAllowEvents` with ReplayKeyboard after it): the window server delivers nothing of the session's input until the
function returns, so the frame secured in it (`TurnKeys.on_input`, `on_press`: the capture's newest frame by
reference - nothing copied, nothing waited for) is the page as it was on show when the key went down, and the viewer
has the key only after it. The function swallows no turn input and posts nothing: every such event is given on as it
came - the very event, its target, its modifiers, a held key's auto-repeats (each a key down, each a turn, as the
viewer takes each) and its key up (looked at only for the keys of the actions, below) - and TASlation sends the viewer
nothing. An event
is NOT taken out (NULL returned) to be posted again when the page is secured: that is the design the following of the
turns refused on Windows (docs/DEVELOPMENT.md "Following the page turns by the reader's keys": nothing swallowed,
nothing sent again), and on macOS it would be worse - an event posted again is a new event of TASlation's process,
its target decided anew when it is posted (another program, should the person have switched meanwhile) and its source
TASlation's (a viewer may ignore keys a program posts); one held for later is lost should TASlation stall or end, or
should macOS disable the tap for its time (below) while holding it. What bounds the hold is macOS's own limit on a
tap's function: one that keeps an event longer has its tap disabled (`DISABLED_BY_TIMEOUT`) and the events go on
without it - never lost -, and it is enabled again at the notice. Secure input (a password field) gives the tap no key
at all: the key goes to its program unseen, a turn missed and the page followed by its frames.

Whatever happens in the function, an exception is swallowed, never raised into the window server's call. It never
blocks: a key that is no turn key costs a dictionary look-up, a turn a lock of the capture's taken for a few attribute
reads and Python's interpreter lock, which another thread may hold up to its switch interval. What it costs is
measured as on Windows (`TurnKeys.counters`). *recorder* (developer measuring's) is Windows' only.

THE KEYS OF THE ACTIONS ON THE PAGE - Windows' hot keys (RegisterHotKey: Translate, Show translation, Open the menu,
Add a place to translate, Drop the chosen regions, Undo and Redo; on a Mac Control and Option with a letter,
`ui.shortcuts`) - are taken by the same tap: the see-through layer (`capture.macos.layer`) holds them in an
`ActionKeys` of its own while the viewer is in front, as Windows' `_key_tick` holds its hot keys, and every tap of this
module's looks there first (`_TAKERS`). A key down of one of them - its letter (`letter_of`: the character the window
server read from the keyboard's layout, else the key's place) with exactly its modifiers (Caps Lock aside), going to
the viewer's process - IS SWALLOWED, as a hot key is on Windows: the function returns NULL, the viewer never has it,
and the press goes to the layer's thread (`ActionKeys.presses`), which does the action as Windows' WM_HOTKEY does
(`_hot_key`). Its auto-repeats and its key up are swallowed too (Windows' MOD_NOREPEAT: a key held is one press), and
nothing is ever posted. The turn keys stay as they are above: given on, never swallowed. The tap that sees them is the
following of the turns' while it runs and is enabled (`ui.turnfollow`, its *wanted* the viewer or a window of
TASlation's in front); else the layer's `ActionKeys` has a tap of its own (*turns* None: it sees no turn), enabled only
while it holds a key and no following tap is enabled (`ActionKeys.tap_wanted`), so that a key goes through one tap of
TASlation's, not two."""

from __future__ import annotations

import ctypes
import logging
import threading
import time
from collections import deque
from typing import Any, Callable

from ...osys import macos as mac
from ..turnkeys import TURN_VKS, TURNS_KEPT, Turn, TurnKeys  # noqa: F401 (the same on macOS)
from . import ON_MACOS, desktop, quartz

LOG = logging.getLogger(__name__)
_vp = ctypes.c_void_p

# the turn keys by macOS's virtual key codes (kVK_LeftArrow, ...RightArrow, ...DownArrow, ...UpArrow, kVK_Space,
# kVK_PageUp, kVK_PageDown, kVK_Home, kVK_End), each with Windows' virtual-key code `TurnKeys.on_input` takes
TURN_KEYCODES: dict[int, int] = {0x7B: 0x25, 0x7C: 0x27, 0x7D: 0x28, 0x7E: 0x26, 0x31: 0x20, 0x74: 0x21, 0x79: 0x22,
                                 0x73: 0x24, 0x77: 0x23}
# the letters by the places of the ANSI keyboard (kVK_ANSI_A ... kVK_ANSI_M): a key's letter where the window server
# read none from the keyboard's layout (`letter_of`; Tk's Shortcut keys dialog too, `ui.shortcuts._mac_letter`)
ANSI_LETTERS: dict[int, str] = {
    0x00: "a", 0x01: "s", 0x02: "d", 0x03: "f", 0x04: "h", 0x05: "g", 0x06: "z", 0x07: "x", 0x08: "c", 0x09: "v",
    0x0B: "b", 0x0C: "q", 0x0D: "w", 0x0E: "e", 0x0F: "r", 0x10: "y", 0x11: "t", 0x1F: "o", 0x20: "u", 0x22: "i",
    0x23: "p", 0x25: "l", 0x26: "j", 0x28: "k", 0x2D: "n", 0x2E: "m"}
# CoreGraphics' numbers: the events (kCGEventLeftMouseDown, ...LeftMouseUp, ...KeyDown, ...KeyUp, ...ScrollWheel, the
# tap disabled by its time or by the person's input), the fields read of them, the modifier flags
LEFT_DOWN, LEFT_UP, KEY_DOWN, KEY_UP, SCROLL = 1, 2, 10, 11, 22
DISABLED_BY_TIMEOUT, DISABLED_BY_INPUT = 0xFFFFFFFE, 0xFFFFFFFF
KEYCODE, AUTOREPEAT = 9, 8  # kCGKeyboardEventKeycode, ...Autorepeat (a held key's repeat: a turn each, as on Windows)
LINES_Y, LINES_X = 11, 12  # kCGScrollWheelEventDeltaAxis1, ...Axis2 (lines: a mouse's wheel)
POINTS_Y, POINTS_X = 96, 97  # kCGScrollWheelEventPointDeltaAxis1, ...Axis2 (a gesture's movement)
CONTINUOUS = 88  # kCGScrollWheelEventIsContinuous (a trackpad, a smooth wheel)
PHASE, MOMENTUM = 99, 123  # kCGScrollWheelEventScrollPhase, kCGScrollWheelEventMomentumPhase
TARGET_PID = 40  # kCGEventTargetUnixProcessID: the process the event goes to (annotated)
UNDER, UNDER_TAKING = 91, 92  # kCGMouseEventWindowUnderMousePointer, ...ThatCanHandleThisEvent
SHIFT, CONTROL, OPTION, COMMAND = 0x20000, 0x40000, 0x80000, 0x100000  # kCGEventFlagMask...
COMMANDS = CONTROL | OPTION | COMMAND  # held, they make a key another command
ZOOM = CONTROL | COMMAND  # held, the wheel zooms
MODIFIERS = SHIFT | CONTROL | OPTION | COMMAND  # what a key of an action is held with (Caps Lock, Fn aside)
BEGAN, ENDED, CANCELLED, MAY_BEGIN = 1, 4, 8, 128  # kCGScrollPhase...
ANNOTATED_SESSION, HEAD_INSERT, ACTIVE = 2, 0, 0  # kCGAnnotatedSessionEventTap, kCGHeadInsertEventTap, ...OptionDefault
# the key up too: a key of an action's (swallowed with its key down, `ActionKeys`); a turn key's is given on unread
MASK = (1 << LEFT_DOWN) | (1 << LEFT_UP) | (1 << KEY_DOWN) | (1 << KEY_UP) | (1 << SCROLL)
# Windows' RegisterHotKey modifiers (`ui.shortcuts.MOD_BITS`: a key of an action as the layer is handed it) as macOS's
# flags: Alt is Option on a Mac's keyboard
HOT_KEY_FLAGS = {0x0001: OPTION, 0x0002: CONTROL, 0x0004: SHIFT}
NO_KEY = -1  # (`spec_key`, the layer's `_take_key`) a key of Windows' no Mac's key stands for: not taken
WANTED_S = 0.25  # the windows in front looked at this often (see the module)
RETRY_S = 5.0  # a tap refused (no permission) is asked for again this often while it is wanted
# a notice of the "input" kind this soon after TASlation's own disabling of the tap is the window server's echo of that
# call (0.1 ms after it on GitHub's macOS runner, ci/linux-29), counted apart ("own") and not said: the thread handles
# it as soon as it is back in its run loop - at once after `_look`, unless events held before it are given on first, a
# few milliseconds each -, so the bound is far beyond the echo yet short enough that a person's input in it is
# unlikely; a notice taken for an echo wrongly changes only the count and the log, never what is done (`_disabled`)
ECHO_S = 0.25
JOIN_S = 2.0
ACCESSIBILITY = "Accessibility"  # the permission as System Settings names it (Privacy & Security)

# the tap's function: (the tap's proxy, the event's type, the event, the refcon) -> the event given on
TAP_CALLBACK = ctypes.CFUNCTYPE(_vp, _vp, ctypes.c_uint32, _vp, _vp)


def _declare_tap(lib: Any) -> None:
    u32 = ctypes.c_uint32
    mac.sig(lib.CGEventTapCreate, _vp, u32, u32, u32, ctypes.c_uint64, TAP_CALLBACK, _vp)
    mac.sig(lib.CGEventTapEnable, None, _vp, ctypes.c_bool)
    mac.sig(lib.CGEventGetIntegerValueField, ctypes.c_int64, _vp, u32)
    mac.sig(lib.CGEventGetFlags, ctypes.c_uint64, _vp)
    mac.sig(lib.CGEventGetLocation, quartz.CGPoint, _vp)
    mac.sig(lib.CGEventKeyboardGetUnicodeString, None, _vp, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
            ctypes.POINTER(ctypes.c_uint16))


def _tap_lib() -> Any:
    """CoreGraphics' functions of the event tap, or None."""
    return mac.declare("event-tap", quartz.CORE_GRAPHICS, _declare_tap)


def _declare_loop(lib: Any) -> None:
    mac.sig(lib.CFMachPortCreateRunLoopSource, _vp, _vp, _vp, ctypes.c_long)
    mac.sig(lib.CFMachPortInvalidate, None, _vp)
    mac.sig(lib.CFRunLoopGetCurrent, _vp)
    mac.sig(lib.CFRunLoopAddSource, None, _vp, _vp, _vp)
    mac.sig(lib.CFRunLoopRemoveSource, None, _vp, _vp, _vp)
    mac.sig(lib.CFRunLoopRunInMode, ctypes.c_int32, _vp, ctypes.c_double, ctypes.c_bool)
    mac.sig(lib.CFRunLoopStop, None, _vp)


def _loop_lib() -> Any:
    """CoreFoundation's functions of a thread's run loop, or None."""
    if mac.cf() is None:
        return None
    return mac.declare("event-tap-loop", f"{mac.FRAMEWORKS}/CoreFoundation.framework/CoreFoundation", _declare_loop)


def foreground_root() -> int:
    """The window in front (`desktop.foreground_window`; 0: none, or no window server): what the following of the
    turns compares with the viewer's (`root_of`)."""
    return desktop.foreground_window()


def root_of(hwnd: int) -> int:
    """The window *hwnd* itself (0 for none): macOS names no window another belongs to, and the viewer's window is the
    one the wheel and the clicks are looked for over (`TurnKeys.viewer_root`)."""
    return int(hwnd or 0)


def _bounds(hwnd: int) -> tuple[float, float, float, float] | None:
    """The window *hwnd*'s bounds (x, y, width, height: points) as the window server lists it; None for none, a window
    that is gone, or no answer."""
    if not hwnd:
        return None
    try:
        w = quartz.window(int(hwnd))
    except Exception:  # noqa: BLE001 - not known this look
        return None
    return None if w is None else tuple(float(v) for v in w.bounds)


def missing_permission() -> str:
    """The permission the tap needs that this program does not have ("" where it has it, or where it cannot be told):
    ACCESSIBILITY."""
    return ACCESSIBILITY if quartz.accessibility_allowed() is False else ""


def letter_of(chars: str, keycode: int) -> str | None:
    """The letter of a key pressed (small, a to z): *chars*, what the window server read from the keyboard's layout for
    the event (CGEventKeyboardGetUnicodeString) - with Control held a control character (Control+T: 0x14, the letter
    T), else the letter itself -, and where that is no letter (Option makes another character of it: †) the letter of
    the key's place *keycode* on the ANSI keyboard (`ANSI_LETTERS`); None for a key that is no letter's."""
    if len(chars) == 1:
        code = ord(chars)
        if 1 <= code <= 26:
            return chr(0x60 + code)
        if chars.isascii() and chars.isalpha():
            return chars.lower()
    return ANSI_LETTERS.get(int(keycode))


def spec_key(mods: int, vk: int) -> tuple[str, int] | None:
    """A key of an action as the layer is handed it - Windows' RegisterHotKey's (*mods*, *vk*:
    `ui.shortcuts.hot_key_spec`) - as the tap takes it: (its letter, macOS's flags held with it); None for a key no
    Mac's key of an action stands for (not a letter, or with neither Control nor Option: `ui.shortcuts`' rule on a
    Mac)."""
    if not 0x41 <= int(vk) <= 0x5A:
        return None
    flags = 0
    for bit, flag in HOT_KEY_FLAGS.items():
        if mods & bit:
            flags |= flag
    if not flags & (CONTROL | OPTION):
        return None
    return chr(int(vk)).lower(), flags


_TAKERS: list["ActionKeys"] = []  # the keys of the actions held now, each holder's (`ActionKeys.take`)
_FOLLOWING: list["Hooks"] = []  # the taps of the following of the turns running (`Hooks.start` with *turns*)
_SHARED = threading.Lock()


class ActionKeys:
    """The keys of the actions on the page that TASlation holds while the viewer is in front (the macOS layer's,
    `capture.macos.layer.SeeThrough._take_key`, `_let_key`: Windows' RegisterHotKey and UnregisterHotKey): each key
    *ident* a letter with macOS's flags, swallowed by the tap when it goes to the viewer's process (`on_key`); its
    presses queued for the layer's thread (`presses`), *pressed* called at each (the layer's `_poke`). The tap is the
    following of the turns' while one is enabled, else one of its own (see the module)."""

    def __init__(self, pressed: Callable[[], None] | None = None) -> None:
        self.pressed = pressed or (lambda: None)
        self.viewer = 0  # the viewer's window (`watch`)
        self.pid = 0  # its process: the one a key taken goes to
        self.counts = {"pressed": 0, "repeats": 0, "released": 0}  # the key downs, repeats and ups swallowed
        self._lock = threading.Lock()
        self._keys: dict[int, tuple[str, int]] = {}  # ident -> (its letter, its flags)
        self._down: dict[int, int] = {}  # a key taken, held down now: its key code -> its ident
        self._presses: deque[int] = deque(maxlen=64)
        self._tap: Hooks | None = None

    def watch(self, viewer: int) -> None:
        """(the layer's thread, each look) The viewer the keys are taken from: its process looked up when it changes."""
        viewer = int(viewer or 0)
        if viewer == self.viewer:
            return
        try:
            pid = desktop.window_pid(viewer) if viewer else 0
        except Exception:  # noqa: BLE001 - not known: no key taken
            pid = 0
        self.viewer, self.pid = viewer, int(pid or 0)

    def take(self, ident: int, letter: str, flags: int) -> None:
        """The key *ident* held: *letter* with exactly *flags* (macOS's: `spec_key`)."""
        with self._lock:
            self._keys[int(ident)] = (str(letter), int(flags))
        with _SHARED:
            if self not in _TAKERS:
                _TAKERS.append(self)
        if self._tap is None and ON_MACOS:
            tap = Hooks(self.tap_wanted, lambda: self.viewer)
            if tap.start():
                self._tap = tap
        if self._tap is not None:
            self._tap.refresh()

    def let(self, ident: int) -> None:
        """The key *ident* let go of: the viewer's again (a key held down now keeps its key up swallowed)."""
        with self._lock:
            self._keys.pop(int(ident), None)
        if self._tap is not None:
            self._tap.refresh()

    def held(self) -> dict[int, tuple[str, int]]:
        with self._lock:
            return dict(self._keys)

    def tap_wanted(self) -> bool:
        """(its own tap's look) Whether its own tap is to be enabled: a key held, and no tap of the following of the
        turns enabled - that one sees the keys first."""
        with self._lock:
            if not self._keys:
                return False
        with _SHARED:
            following = list(_FOLLOWING)
        return not any(hooks.hooked for hooks in following)

    def presses(self) -> list[int]:
        """(the layer's thread) The keys pressed since the last call, oldest first."""
        out: list[int] = []
        while True:
            try:
                out.append(self._presses.popleft())
            except IndexError:
                return out

    def close(self) -> None:
        """Every key let go of, none taken any more, its own tap ended."""
        with self._lock:
            self._keys.clear()
        with _SHARED:
            if self in _TAKERS:
                _TAKERS.remove(self)
        tap, self._tap = self._tap, None
        if tap is not None:
            tap.stop()

    def on_key(self, down: bool, keycode: int, flags: int, repeat: bool, target: int,
               letter: Callable[[], str | None]) -> bool:
        """(a tap's function) Whether the key event is one of the keys held - to be swallowed: a key down (*down*) of
        *keycode* with exactly a key's flags (*flags*, Caps Lock aside) going to the viewer's process (*target*), its
        letter (*letter*(), read only then) the key's - a press, queued for the layer's thread -; an auto-repeat
        (*repeat*) of a key so taken, or its key up. A key down that is none of them: given on, and its key up too."""
        held = int(flags) & MODIFIERS
        with self._lock:
            ident = self._down.get(keycode)
            if not down:
                if ident is None:
                    return False
                del self._down[keycode]
                self.counts["released"] += 1
                return True
            if ident is not None and repeat:
                self.counts["repeats"] += 1
                return True
            self._down.pop(keycode, None)  # (a key up missed - the tap was disabled meanwhile - forgotten)
            if not self.pid or int(target) != self.pid:
                return False
            wanted = [(i, key) for i, key in self._keys.items() if key[1] == held]
        if not wanted:
            return False
        found = letter()
        ident = next((i for i, (key_letter, _flags) in wanted if key_letter == found), None)
        if ident is None:
            return False
        with self._lock:
            self._down[keycode] = ident
            self._presses.append(ident)
            self.counts["pressed"] += 1
        try:
            self.pressed()
        except Exception:  # noqa: BLE001 - (the press is queued all the same)
            pass
        return True


def direction(y: float, x: float) -> int:
    """A scroll's movement (*y* up, *x* to the left: CoreGraphics' axes) as Windows' wheel delta: a tick up 120, down
    -120; across, to the right 120, to the left -120 (Windows' horizontal wheel); 0 for none."""
    if y:
        return 120 if y > 0 else -120
    if x:
        return -120 if x > 0 else 120
    return 0


class Wheel:
    """Which scroll events are a tick of the wheel (a turn input): a mouse's wheel each event that moves by lines; a
    gesture (a trackpad, a smooth wheel: continuous events with phases) once, at its first event that moves - not at
    its momentum, nor again before it has ended; a continuous event without a phase as a mouse's."""

    def __init__(self) -> None:
        self.turned = False  # the gesture under way has given its turn

    def delta(self, lines: tuple[float, float], points: tuple[float, float], continuous: bool, phase: int,
              momentum: int) -> int:
        """Windows' wheel delta of this event as a turn input (0: none): *lines* and *points* (y, x) its movement,
        *continuous* a gesture's, *phase* and *momentum* where in it."""
        if momentum:
            return 0
        if continuous and phase:
            if phase & (BEGAN | MAY_BEGIN):
                self.turned = False
            if phase & (ENDED | CANCELLED):
                self.turned = False
                return 0
            if self.turned:
                return 0
            delta = direction(*points) or direction(*lines)
            self.turned = bool(delta)
            return delta
        return direction(*lines)


class Hooks:
    """The event tap of the turn inputs on a thread of its own with its run loop (see the module), named as Windows'
    low-level hooks are (`capture.turnkeys.Hooks`) and used the same way: each turn key, wheel tick and primary click
    goes to *turns* (`TurnKeys.on_input`, `on_press`, `on_release`; timed); *viewer_root*() is the viewer's window (0:
    none); *wanted*() whether the viewer's window or one of TASlation's is in front - the tap enabled then alone. The
    keys of the actions held (`ActionKeys`) are swallowed by it; with *turns* None it is a tap for those alone (an
    `ActionKeys`' own, *wanted* its `tap_wanted`)."""

    def __init__(self, wanted: Callable[[], bool], viewer_root: Callable[[], int] | None = None,
                 turns: TurnKeys | None = None) -> None:
        self.wanted = wanted
        self.viewer_root = viewer_root or (lambda: 0)
        self.turns = turns
        self.recorder: Any = None
        self.hooked = False  # the tap enabled now
        self.installs = 0  # how many times it was enabled
        self.notices = 0  # the looks at what is wanted after a change (`refresh`, the window in front, the viewer)
        self.refused = 0  # taps not had: no Accessibility permission, or macOS gave none
        self.taken = 0  # the key events of the actions' keys swallowed (`_taken`)
        # the times macOS told the tap's function it disabled the tap: its function kept an event too long, "by user
        # input" (kCGEventTapDisabledByUserInput), or that kind within ECHO_S of TASlation's own disabling (its echo) -
        # each enabled again at the notice while wanted
        self.disabled = {"timeout": 0, "input": 0, "own": 0}
        # the last such notice as it came (`_disabled`): why, whether the tap was wanted then, the ms since TASlation
        # itself last disabled and enabled it (None: never) - the tests' notice says it
        self.last_disabled: dict[str, Any] | None = None
        self._own = {False: float("-inf"), True: float("-inf")}  # when TASlation last disabled and enabled the tap
        self.on = 0  # the viewer's window the wheel and the clicks are looked for over (0: none)
        self._viewer_pid = 0  # its process: the one a turn key goes to
        self._viewer_box: tuple[float, float, float, float] | None = None  # its bounds (points) at the last look
        self._front = 0  # the window in front at the last look
        # the last scroll event the tap saw, as read (its movement, phase, the windows and the process the window
        # server named for it, its place, whether it was over the viewer): the tests' and a developer's to look at
        self.last_scroll: dict[str, Any] | None = None
        self._seen: tuple[Any, ...] | None = None  # (wanted, the viewer, the window in front) at the last look
        self._wheel = Wheel()
        self._cg: Any = None  # CoreGraphics' functions of the tap (the thread's)
        self._tap: int | None = None
        self._source: int | None = None
        self._tried_at = float("-inf")
        self._said = False  # the log said once what became of the tap
        self._callback = TAP_CALLBACK(self._on_event)  # (kept alive while the tap is)
        self._again = False
        self._loop: int | None = None  # the thread's run loop while it runs (`_wake`)
        self._loop_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._started = threading.Event()
        self._stop = threading.Event()

    def start(self) -> bool:
        """The thread started (macOS only); whether it was. A tap of the following of the turns (*turns* given) is
        one the keys of the actions are looked for in first (`ActionKeys.tap_wanted`)."""
        if not ON_MACOS or self._thread is not None:
            return False
        if self.turns is not None:
            with _SHARED:
                _FOLLOWING.append(self)
        name = "taslation-turn-keys" if self.turns is not None else "taslation-action-keys"
        self._thread = threading.Thread(target=self._run, name=name, daemon=True)
        self._thread.start()
        self._started.wait(2.0)
        return True

    def refresh(self) -> None:
        """(any thread) The thread looks again at once at what is wanted (the viewer chosen changed)."""
        self._again = True
        self._wake()

    def stop(self) -> None:
        """The tap disabled and let go, and the thread ended."""
        self._stop.set()
        self._wake()
        if self._thread is not None:
            self._thread.join(timeout=JOIN_S)
        self._thread = None
        with _SHARED:
            if self in _FOLLOWING:
                _FOLLOWING.remove(self)

    def _wake(self) -> None:
        """(any thread) The thread's run loop stopped: it looks at once (CFRunLoopStop may be called from any thread;
        one that comes while the thread is not in its run loop ends its next wait at once)."""
        with self._loop_lock:
            loop = self._loop
            lib = _loop_lib() if loop else None
            if lib is not None:
                lib.CFRunLoopStop(loop)

    # ------------------------------------------------------------------ the thread
    def _run(self) -> None:
        cf, cg = _loop_lib(), _tap_lib()
        if cf is None or cg is None:
            LOG.info("turn keys: CoreGraphics' event taps cannot be had here: the turns are not seen")
            self._started.set()
            return
        self._cg = cg
        mode = mac.constant(cf, "kCFRunLoopDefaultMode")
        with self._loop_lock:
            self._loop = cf.CFRunLoopGetCurrent()
        self._started.set()
        try:
            while not self._stop.is_set():
                self._look(cf)
                if self._stop.is_set():
                    break
                cf.CFRunLoopRunInMode(mode, WANTED_S, False)  # (the tap's function runs in it as events come)
        finally:
            with self._loop_lock:
                self._loop = None
            self._unmake(cf)

    def _look(self, cf: Any) -> None:
        """What is wanted looked at (see the module): the viewer named, its process, the window in front; the tap made
        where it is wanted and not had yet (at most every RETRY_S), enabled while it is wanted, disabled otherwise."""
        again, self._again = self._again, False
        try:
            viewer = int(self.viewer_root() or 0)
        except Exception:  # noqa: BLE001 - not known: none
            viewer = 0
        if viewer != self.on or again:
            self._viewer_pid = desktop.window_pid(viewer) if viewer else 0
            self.on = viewer
        self._viewer_box = _bounds(viewer)  # (where it lies now: for a tick the window server names no window for)
        try:
            want = bool(viewer) and bool(self.wanted())
        except Exception:  # noqa: BLE001 - not known: not wanted
            want = False
        try:
            self._front = foreground_root()
        except Exception:  # noqa: BLE001
            self._front = 0
        seen = (want, viewer, self._front)
        if seen != self._seen or again:
            self.notices += 1
            self._seen = seen
        if want and self._tap is None and time.monotonic() - self._tried_at >= RETRY_S:
            self._make(cf)
        if self._tap is None:
            return
        if want and not self.hooked:
            self._switch(self._tap, True)
            self.hooked = True
            self.installs += 1
        elif not want and self.hooked:
            self._switch(self._tap, False)
            self.hooked = False

    def _switch(self, tap: int, on: bool) -> None:
        """The tap enabled (*on*) or disabled by TASlation, the time of it kept: what tells a notice of macOS's that
        follows TASlation's own disabling from one of the person's input (`_disabled`)."""
        self._cg.CGEventTapEnable(tap, on)
        self._own[bool(on)] = time.monotonic()

    def _make(self, cf: Any) -> None:
        """(Only where the tap is wanted: `_look`) The tap made, its source on this thread's run loop, and left enabled
        as CGEventTapCreate makes it - enabled once (`hooked`, `installs`), not disabled and enabled again: that
        disabling's echo was the one notice of the "input" kind on GitHub's macOS runner (ci/linux-29, see the module).
        Where the Accessibility permission is missing nothing is asked of the system (no dialog of its), the tap counted
        refused and the permission named in the log once."""
        self._tried_at = time.monotonic()
        missing = missing_permission()
        tap = None
        if not missing:
            tap = self._cg.CGEventTapCreate(ANNOTATED_SESSION, HEAD_INSERT, ACTIVE, MASK, self._callback, None)
        if not tap:
            self.refused += 1
            if not self._said and self.turns is None:  # (the keys of the actions' own tap)
                self._said = True
                LOG.warning("the keys of the actions on the page: %s; they stay the viewer's, the left pane and the "
                            "menus do the actions", f"TASlation needs the {missing} permission (System Settings, "
                            "Privacy & Security) to take them" if missing else "macOS gave no event tap")
            elif not self._said:
                self._said = True
                LOG.warning("turn keys: %s; the page turns are followed by the viewer's frames alone",
                            f"TASlation needs the {missing} permission (System Settings, Privacy & Security) to see "
                            "the reader's turn keys first" if missing else "macOS gave no event tap")
            return
        source = cf.CFMachPortCreateRunLoopSource(None, tap, 0)
        if not source:
            cf.CFMachPortInvalidate(tap)
            mac.release(tap)
            self.refused += 1
            return
        cf.CFRunLoopAddSource(cf.CFRunLoopGetCurrent(), source, mac.constant(cf, "kCFRunLoopCommonModes"))
        self._tap, self._source = int(tap), int(source)
        self.hooked = True  # (made enabled: TASlation's own enabling, once)
        self.installs += 1
        self._own[True] = time.monotonic()
        if not self._said:
            self._said = True
            LOG.info("turn keys: event tap made")

    def _unmake(self, cf: Any) -> None:
        """The tap disabled, taken off the run loop and let go."""
        tap, source, self._tap, self._source = self._tap, self._source, None, None
        self.hooked = False
        if tap:
            self._switch(tap, False)
            if source:
                cf.CFRunLoopRemoveSource(cf.CFRunLoopGetCurrent(), source, mac.constant(cf, "kCFRunLoopCommonModes"))
                mac.release(source)
            cf.CFMachPortInvalidate(tap)
            mac.release(tap)

    # ------------------------------------------------------------------ the tap's function (the window server's call)
    def _on_event(self, proxy: Any, kind: int, event: Any, refcon: Any) -> Any:
        """An event the window server holds for the tap: a key of an action held (`_taken`) swallowed - NULL given
        back -, any other looked at (`_turn`) and given on unchanged, at once, whatever happened. A notice that macOS
        disabled the tap: enabled again while it is wanted."""
        del proxy, refcon
        try:
            if kind in (DISABLED_BY_TIMEOUT, DISABLED_BY_INPUT):
                self._disabled("timeout" if kind == DISABLED_BY_TIMEOUT else "input")
            elif event:
                if kind in (KEY_DOWN, KEY_UP) and _TAKERS and self._taken(int(kind), event):
                    return None  # (a key of an action: the viewer never has it, as with Windows' hot key)
                self._turn(int(kind), event)
        except Exception:  # noqa: BLE001 - never in the way of an input
            pass
        return event

    def _taken(self, kind: int, event: Any) -> bool:
        """Whether the key event is a key of an action held (`ActionKeys.on_key`, each holder's): counted (`taken`)."""
        cg = self._cg
        keycode = int(cg.CGEventGetIntegerValueField(event, KEYCODE))
        flags = int(cg.CGEventGetFlags(event))
        repeat = bool(cg.CGEventGetIntegerValueField(event, AUTOREPEAT))
        target = int(cg.CGEventGetIntegerValueField(event, TARGET_PID))

        def letter() -> str | None:
            return letter_of(self._chars(event), keycode)

        with _SHARED:
            takers = list(_TAKERS)
        for taker in takers:
            if taker.on_key(kind == KEY_DOWN, keycode, flags, repeat, target, letter):
                self.taken += 1
                return True
        return False

    def _chars(self, event: Any) -> str:
        """What the window server read from the keyboard's layout for the key event (at most four UTF-16 units; "" for
        none or where it cannot be read)."""
        units = (ctypes.c_uint16 * 4)()
        count = ctypes.c_ulong(0)
        self._cg.CGEventKeyboardGetUnicodeString(event, 4, ctypes.byref(count), units)
        n = max(0, min(int(count.value), 4))
        return bytes(units)[: 2 * n].decode("utf-16-le", "replace")

    def _disabled(self, why: str) -> None:
        """macOS's notice that it disabled the tap (*why*: "timeout", the function kept an event past macOS's limit;
        "input", kCGEventTapDisabledByUserInput): counted, kept as it came (`last_disabled`), the first of each kind
        said in the log, and the tap enabled again while it is wanted. An "input" notice within ECHO_S of TASlation's
        own disabling (`_switch`: the tap no longer wanted, `_look`) is that disabling's echo (see the module): counted
        as "own" and not said. The events that came while the tap was disabled went on to their programs without it -
        none lost to the viewer, but unseen by the tap: a turn among them is followed by the viewer's frames. The notice
        comes on this thread's run loop, where this thread waits but for its looks (`_look`) and the function's calls,
        so the gap is the window server's time to tell it. An echo finds `hooked` False and leaves the tap disabled as
        TASlation set it - or True where `_look` has enabled it again meanwhile, and enabling it again changes
        nothing: what is done never depends on the kind a notice is counted as."""
        now = time.monotonic()

        def since(t: float) -> float | None:
            return None if t == float("-inf") else round(1000.0 * (now - t), 1)

        if why == "input" and now - self._own[False] < ECHO_S:
            why = "own"  # (the echo of TASlation's own disabling: no person's input, nothing to say)
        self.disabled[why] += 1
        self.last_disabled = {"why": why, "wanted": self.hooked, "own_disable_ms": since(self._own[False]),
                              "own_enable_ms": since(self._own[True])}
        if self.disabled[why] == 1 and why == "timeout":  # (a hold that went past macOS's limit: said once)
            LOG.warning("turn keys: macOS disabled the event tap, its function having kept an event too long (the "
                        "events went on without it); enabled again while wanted")
        elif self.disabled[why] == 1 and why == "input":  # (said once, with the times since TASlation's own switches)
            LOG.info("turn keys: macOS disabled the event tap by input (kCGEventTapDisabledByUserInput), %s ms after "
                     "TASlation's own last disabling of it and %s ms after its enabling; the events went on without "
                     "it; enabled again while wanted (wanted now: %s)", self.last_disabled["own_disable_ms"],
                     self.last_disabled["own_enable_ms"], self.hooked)
        if self.hooked and self._tap:
            self._switch(self._tap, True)

    def _under(self, event: Any) -> int:
        """The window the mouse's event goes to: the one the window server names as taking it there (the see-through
        layer's windows letting it through are passed over), else the one under the pointer; 0 where it names none."""
        cg = self._cg
        return int(cg.CGEventGetIntegerValueField(event, UNDER_TAKING) or cg.CGEventGetIntegerValueField(event, UNDER))

    def _over(self, event: Any) -> bool:
        """Whether the mouse's event (a wheel's tick, a button's press or release) goes to the viewer's window: the
        window the window server names for it (`_under`) is the viewer's. Where it names none - its two fields are a
        mouse event's, and a scroll event need not carry them (GitHub's macOS runner: a tick posted at the HID level
        reached the stand-in, the tap took it for one beside the viewer) -, the event goes to the viewer's program (the
        process the window server annotated it for, as a key's) at a place within the viewer's window (its bounds at
        the last look, `_look`): a window of another program's over the viewer there, or the see-through layer's while
        it takes the mouse, has the event go to that program instead."""
        if not self.on:
            return False
        under = self._under(event)
        if under:
            return under == self.on
        cg, box = self._cg, self._viewer_box
        if not self._viewer_pid or int(cg.CGEventGetIntegerValueField(event, TARGET_PID)) != self._viewer_pid:
            return False
        at = cg.CGEventGetLocation(event)
        return box is not None and box[0] <= at.x < box[0] + box[2] and box[1] <= at.y < box[1] + box[3]

    def _turn(self, kind: int, event: Any) -> None:
        """The turn input the event is, if any (see the module), handed to `TurnKeys` and timed."""
        turns, cg = self.turns, self._cg
        if turns is None:
            return
        t0 = time.perf_counter()
        turn = None
        if kind == KEY_DOWN:
            vk = TURN_KEYCODES.get(int(cg.CGEventGetIntegerValueField(event, KEYCODE)))
            if vk is None:
                return  # (no turn key: nothing kept of it)
            target = int(cg.CGEventGetIntegerValueField(event, TARGET_PID))
            at_viewer = bool(self.on) and target == self._viewer_pid and self._front in (0, self.on)
            turn = turns.on_input("key", vk, at_viewer, modifiers=bool(cg.CGEventGetFlags(event) & COMMANDS))
        elif kind == SCROLL:
            field = cg.CGEventGetIntegerValueField
            lines = (field(event, LINES_Y), field(event, LINES_X))
            points = (field(event, POINTS_Y), field(event, POINTS_X))
            continuous, phase = bool(field(event, CONTINUOUS)), int(field(event, PHASE))
            momentum = int(field(event, MOMENTUM))
            delta = self._wheel.delta(lines, points, continuous, phase, momentum)
            over = self._over(event) if delta else None
            at = cg.CGEventGetLocation(event)
            self.last_scroll = {"lines": lines, "points": points, "continuous": continuous, "phase": phase,
                                "momentum": momentum, "delta": delta, "under": int(field(event, UNDER)),
                                "taking": int(field(event, UNDER_TAKING)), "target": int(field(event, TARGET_PID)),
                                "at": (float(at.x), float(at.y)), "over": over, "viewer": self.on,
                                "viewer_pid": self._viewer_pid, "viewer_box": self._viewer_box}
            if not delta:
                return
            turn = turns.on_input("wheel", delta, bool(over), modifiers=bool(cg.CGEventGetFlags(event) & ZOOM))
        elif kind in (LEFT_DOWN, LEFT_UP):
            at = cg.CGEventGetLocation(event)
            over = self._over(event)
            if kind == LEFT_DOWN:
                turns.on_press(int(at.x), int(at.y), over)
            else:
                turn = turns.on_release(int(at.x), int(at.y), over,
                                        modifiers=bool(cg.CGEventGetFlags(event) & (CONTROL | COMMAND)))
        else:
            return
        turns.timed(1000.0 * (time.perf_counter() - t0), turn is not None)
