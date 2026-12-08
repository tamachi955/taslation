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
Nothing is sent to the viewer: the window server delivers the very event it held.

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
has the key only after it. The function swallows nothing and posts nothing: every event is given on as it came - the
very event, its target, its modifiers, a held key's auto-repeats (each a key down, each a turn, as the viewer takes
each) and its key up (not even looked at: not in the tap's mask) - and TASlation sends the viewer nothing. An event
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
measured as on Windows (`TurnKeys.counters`). *recorder* (developer measuring's) is Windows' only."""

from __future__ import annotations

import ctypes
import logging
import threading
import time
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
# CoreGraphics' numbers: the events (kCGEventLeftMouseDown, ...LeftMouseUp, ...KeyDown, ...ScrollWheel, the tap disabled
# by its time or by the person's input), the fields read of them, the modifier flags
LEFT_DOWN, LEFT_UP, KEY_DOWN, SCROLL = 1, 2, 10, 22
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
BEGAN, ENDED, CANCELLED, MAY_BEGIN = 1, 4, 8, 128  # kCGScrollPhase...
ANNOTATED_SESSION, HEAD_INSERT, ACTIVE = 2, 0, 0  # kCGAnnotatedSessionEventTap, kCGHeadInsertEventTap, ...OptionDefault
MASK = (1 << LEFT_DOWN) | (1 << LEFT_UP) | (1 << KEY_DOWN) | (1 << SCROLL)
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
    none); *wanted*() whether the viewer's window or one of TASlation's is in front - the tap enabled then alone."""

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
        """The thread started (macOS only); whether it was."""
        if not ON_MACOS or self._thread is not None:
            return False
        self._thread = threading.Thread(target=self._run, name="taslation-turn-keys", daemon=True)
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
            if not self._said:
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
        """An event the window server holds for the tap: looked at (`_turn`) and given on unchanged, at once, whatever
        happened. A notice that macOS disabled the tap: enabled again while it is wanted."""
        del proxy, refcon
        try:
            if kind in (DISABLED_BY_TIMEOUT, DISABLED_BY_INPUT):
                self._disabled("timeout" if kind == DISABLED_BY_TIMEOUT else "input")
            elif event:
                self._turn(int(kind), event)
        except Exception:  # noqa: BLE001 - never in the way of an input
            pass
        return event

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
