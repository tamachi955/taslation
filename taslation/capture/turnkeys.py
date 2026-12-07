"""The reader's turn keys and wheel, seen before the viewer gets them (Windows' low-level hooks): what the following of
the page turns starts from (`ui.turnfollow`: ``follow_turns = "keys"``), and what developer measuring's input record
rides on (`devmeasure.InputWatch`).

A key that turns the page (`TURN_VKS`: the arrows, Space, Page Up and Page Down, Home and End) pressed while the
viewer's window is the foreground window, with no Ctrl, Alt or Windows key held (those make it another command:
Shift is let through, Shift+Space turns back in many viewers), and a tick of the wheel with the pointer over the
viewer's window (its top-level window under the pointer: in Reader mode the lettering's window is click-through and
the viewer is found under it; while editing the lettering's window takes the mouse and the wheel reaches nothing, so
it is no turn), with no Ctrl held (zoom), is a TURN (`TurnKeys.on_input`); so is a CLICK of the left button on the
viewer's window (pressed and let go over it within DRAG_PX of where it went down: a drag is none; no Ctrl or Windows
key held), its frame secured as the button went down (`TurnKeys.on_press`, `on_release`) - a click on a page some
viewers turn for, or on their side arrows; one that turns nothing (a click that shows the viewer's bars) is no
boundary unless the viewer draws another picture after it, as with a key. Its callback takes the capture's newest
frame of the viewer BY REFERENCE (`wgc.secure`: nothing copied - the frame's array is never written to -, the
moment it came, the newest change of the picture and when it came), stamps the turn (`Turn`: its kind, the moment,
how long the picture had stood still by then) and hands it to the Tk thread through a queue of its own and a wake
(`TurnKeys.wake`: an event set, never a call into Tk). An auto-repeated key is a turn each time, as the viewer takes it.
A key typed into a window of TASlation's (a dialog, the place entry of a number plate, the region editor) is none:
the viewer is not the foreground window then.

The callback never holds anything back and never changes anything: every event goes on to the next hook unchanged
(``CallNextHookEx``, at once, whatever happened before it), nothing is swallowed and nothing is sent again - the viewer
gets the key and the wheel as it always did, TASlation only sees them first. It never blocks and never raises: a key
that is no turn key costs a dictionary look-up and a return (nothing of which key it was is kept anywhere), a turn
key the window in front (two calls of user32) and, for a turn, a lock of the capture's taken for a few attribute reads;
a move of the mouse - every other message of the mouse - one look-up in a set of the messages it takes (`MOUSE_SEEN`)
and the call on to the next hook, nothing else.
Windows removes a low-level hook whose callback keeps it waiting longer than its limit (LowLevelHooksTimeout) without a
word, so the callback does nothing that could wait - but for Python's interpreter lock, which another thread of
TASlation's may hold up to its switch interval (5 ms) - and the hooks are installed afresh at each change of the
window in front that brings the viewer or TASlation there. What it costs is measured (`TurnKeys.counters`: how many
calls, how many turns, the longest and the mean of each in ms, the turn keys pressed while the viewer was not in
front).

The hooks run on a thread of their own with a message loop (`Hooks`), installed only while the viewer's window or one
of TASlation's is the foreground window and removed otherwise. Nothing polls for that: the thread sets an
out-of-context WinEvent hook for the foreground's changes on itself (``EVENT_SYSTEM_FOREGROUND``), which Windows
calls in that thread's message loop, and looks again whenever the Tk thread asks it to (`Hooks.refresh`: a message
posted to it, when the viewer chosen changes). While they are not installed, no event of the desktop passes through
them at all."""

from __future__ import annotations

import logging
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable

LOG = logging.getLogger(__name__)

# the keys that turn a page in the viewers TASlation reads in, by their virtual-key codes (the names are developer
# measuring's, `devmeasure.KEY_NAMES`)
TURN_VKS: dict[int, str] = {0x25: "left", 0x27: "right", 0x26: "up", 0x28: "down", 0x20: "space", 0x21: "page_up",
                            0x22: "page_down", 0x24: "home", 0x23: "end"}
VK_CONTROL, VK_LWIN, VK_RWIN = 0x11, 0x5B, 0x5C
LLKHF_ALTDOWN = 0x20  # (a key's flags: Alt held)
WM_KEYDOWN, WM_SYSKEYDOWN = 0x0100, 0x0104
WM_LBUTTONDOWN, WM_RBUTTONDOWN, WM_MBUTTONDOWN = 0x0201, 0x0204, 0x0207
WM_LBUTTONUP = 0x0202
WM_MOUSEWHEEL, WM_MOUSEHWHEEL = 0x020A, 0x020E
BUTTONS = {WM_LBUTTONDOWN: "left", WM_RBUTTONDOWN: "right", WM_MBUTTONDOWN: "middle"}
# the mouse's messages the callback looks at; every other one - a move above all, some hundred a second while the
# mouse moves - goes on to the next hook after one look-up in this set, with nothing else done
MOUSE_SEEN = frozenset((*BUTTONS, WM_LBUTTONUP, WM_MOUSEWHEEL, WM_MOUSEHWHEEL))
DRAG_PX = 4  # a left button let go further than this from where it went down (either way) is a drag, no click
#              (Windows' own drag rectangle, SM_CXDRAG and SM_CYDRAG, is 4 px each way by default)
WM_QUIT, WM_TIMER, WM_APP = 0x0012, 0x0113, 0x8000
EVENT_SYSTEM_FOREGROUND = 0x0003
FALLBACK_MS = 100  # the window in front looked at so often where Windows gives no foreground notice (never seen)
WINEVENT_OUTOFCONTEXT = 0x0000
GA_ROOT = 2
TURNS_KEPT = 64  # turns waiting for the Tk thread at most (a key held down repeats some 30 times a second)


@dataclass(frozen=True)
class Turn:
    """A turn input (`TurnKeys.on_input`, `on_release`): *by* "key", "wheel" or "click", *key* the key's name
    (`TURN_VKS`), the wheel's way ("up", "down") or the button ("left"), *at* the callback's moment (`time.monotonic`;
    a click's: its release), *held* the capture's newest frame of the viewer then (a click's: as it was pressed)
    by reference (`wgc.Held`; None: no frame to be had), *still_ms* how long its picture had stood still by then - the
    ms from the newest frame of bytes of its own to the input (None: not known)."""

    by: str
    key: str
    at: float
    held: Any = None
    still_ms: float | None = None


class TurnKeys:
    """The turn inputs for the following of the turns: `on_input` is the body of the hooks' callback for a key down
    and a wheel tick, a plain function of what Windows said (testable with fakes); a turn is queued for the Tk thread
    (`take`), *on_turn*(turn) called (the GPU's wake: it only sets an event) and *wake*() called (it only sets an
    event). *secure*() gives the capture's newest frame of the viewer (`wgc.secure` of the viewer chosen).
    ``viewer_root`` is the viewer's top-level window, set by the Tk thread."""

    def __init__(self, secure: Callable[[], Any] | None = None, wake: Callable[[], None] | None = None,
                 clock: Callable[[], float] = time.monotonic, on_turn: Callable[[Turn], None] | None = None):
        self.secure = secure or (lambda: None)
        self.wake = wake or (lambda: None)
        # (each turn as it is queued, on the hooks' thread: the GPU's wake, `gpuwake.GpuWake.ask_turn` - which only
        # sets an event; None: nothing)
        self.on_turn = on_turn
        self.clock = clock
        self.viewer_root = 0
        self._turns: deque[Turn] = deque(maxlen=TURNS_KEPT)
        self._lock = threading.Lock()
        # (the measurements: `counters`)
        self.calls = 0  # the callback's calls for a turn key down or a wheel tick (`timed`)
        self.turns = 0  # turns
        self.not_front = 0  # turn keys pressed while the viewer was not the window in front
        self.call_ms_total = 0.0
        self.call_ms_max = 0.0
        self.turn_calls = 0  # ... of them for a turn
        self.turn_ms_total = 0.0
        self.turn_ms_max = 0.0
        self.clicks = 0  # turns by a click
        self.drags = 0  # left presses over the viewer let go further than DRAG_PX: no click
        self._press: tuple[int, int, float, Any, float | None] | None = None  # (a left press over the viewer)

    def _held(self, at: float) -> tuple[Any, float | None]:
        """The capture's newest frame by reference, and how long its picture had stood still by *at* (ms; None: not
        known)."""
        held = self.secure()
        change_at = getattr(held, "change_at", None)
        return held, (round(1000.0 * (at - change_at), 1) if isinstance(change_at, (int, float)) else None)

    def _queue(self, turn: Turn) -> Turn:
        with self._lock:
            self._turns.append(turn)
            self.turns += 1
        on_turn = self.on_turn
        if on_turn is not None:
            try:
                on_turn(turn)  # (the GPU woken at the turn: an event set, the earliest moment the page is known to go)
            except Exception:  # noqa: BLE001 - never in the way of a key
                pass
        self.wake()
        return turn

    def on_press(self, x: int, y: int, at_viewer: bool, now: float | None = None) -> None:
        """The left button down at (*x*, *y*) on the screen; *at_viewer*: the pointer over the viewer's window (in
        Reader mode the lettering's window is click-through: the viewer under it). The capture's newest frame is
        secured by reference (the page on show as the press began: the one a click leaves), held until the button is
        let go (`on_release`). Never raises."""
        try:
            self._press = None
            if at_viewer:
                at = self.clock() if now is None else float(now)
                held, still = self._held(at)
                self._press = (int(x), int(y), at, held, still)
        except Exception:  # noqa: BLE001 - never in the way of the mouse
            self._press = None

    def on_release(self, x: int, y: int, at_viewer: bool, now: float | None = None,
                   modifiers: bool = False) -> Turn | None:
        """The left button let go at (*x*, *y*): a CLICK on the viewer - pressed and let go over it, within DRAG_PX of
        where it went down, no Ctrl, Alt or Windows key held (*modifiers*) - is a turn input like a key (`Turn` by
        "click", *at* the release - when a viewer turns for a click -, *held* and *still_ms* the press's), a boundary
        only if the viewer draws another picture after it (`ui.turnfollow`); a drag (a page some viewers slide along
        with the pointer) is none, nor is a click with Ctrl or a Windows key held. The frame the press held let go
        either way. Never raises."""
        try:
            press, self._press = self._press, None
            if press is None or not at_viewer or modifiers:
                return None
            if abs(int(x) - press[0]) > DRAG_PX or abs(int(y) - press[1]) > DRAG_PX:
                self.drags += 1
                return None
            at = self.clock() if now is None else float(now)
            self.clicks += 1
            return self._queue(Turn("click", "left", at, press[3], press[4]))
        except Exception:  # noqa: BLE001 - never in the way of the mouse
            return None

    def on_input(self, kind: str, code: int, at_viewer: bool, now: float | None = None,
                 modifiers: bool = False) -> Turn | None:
        """A key down (*kind* "key", *code* its virtual-key code) or a wheel tick (*kind* "wheel", *code* its delta,
        120 a tick) as the hook saw it: *at_viewer* - for a key, the viewer's window is the foreground window; for the
        wheel, the pointer is over it -; *modifiers*: a key that makes it another command was held (Ctrl, Alt or a
        Windows key for a key; Ctrl for the wheel). The turn it is, queued and woken for, or None (nothing kept of a
        key that is no turn key). Never raises."""
        try:
            if kind == "key":
                name = TURN_VKS.get(int(code))
                if name is None:
                    return None
                if not at_viewer:
                    self.not_front += 1
                    return None
            elif kind == "wheel":
                if not at_viewer or not int(code):
                    return None
                name = "up" if int(code) > 0 else "down"
            else:
                return None
            if modifiers:
                return None
            at = self.clock() if now is None else float(now)
            held, still = self._held(at)
            return self._queue(Turn(kind, name, at, held, still))
        except Exception:  # noqa: BLE001 - never in the way of a key
            return None

    def due(self) -> bool:
        """Whether turns wait for the Tk thread (any thread: a look, no lock)."""
        return bool(self._turns)

    def take(self) -> list[Turn]:
        """(the Tk thread) The turns queued since the last take, oldest first."""
        with self._lock:
            turns = list(self._turns)
            self._turns.clear()
        return turns

    def timed(self, ms: float, turn: bool) -> None:
        """The callback took *ms* for one event (*turn*: it was a turn)."""
        self.calls += 1
        self.call_ms_total += ms
        self.call_ms_max = max(self.call_ms_max, ms)
        if turn:
            self.turn_calls += 1
            self.turn_ms_total += ms
            self.turn_ms_max = max(self.turn_ms_max, ms)

    def counters(self) -> dict[str, float]:
        """What the callback has done and cost so far (the analysis log's numbers: `ui.measure`)."""
        calls, turns = self.calls, self.turn_calls
        return {"calls": calls, "turns": self.turns, "not_front": self.not_front, "clicks": self.clicks,
                "drags": self.drags,
                "call_ms_total": round(self.call_ms_total, 3), "turn_ms_total": round(self.turn_ms_total, 3),
                "call_ms_max": round(self.call_ms_max, 3),
                "call_ms_mean": round(self.call_ms_total / calls, 4) if calls else 0.0,
                "turn_ms_max": round(self.turn_ms_max, 3),
                "turn_ms_mean": round(self.turn_ms_total / turns, 4) if turns else 0.0}


_USER32: Any = None


def _user32() -> Any:
    """user32 of this module's own for the two functions below (their signatures set here, not on ``ctypes.windll``'s
    shared ones; the hooks' thread sets its own)."""
    global _USER32
    if _USER32 is None:
        import ctypes

        user32 = ctypes.WinDLL("user32")
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        user32.GetAncestor.restype = ctypes.c_void_p
        _USER32 = user32
    return _USER32


def foreground_root() -> int:
    """The top-level window of the window in front (0: none, or not Windows): what the following of the turns
    compares with the viewer's (`root_of`) to tell whether the hooks are wanted."""
    if sys.platform != "win32":
        return 0
    user32 = _user32()
    fg = user32.GetForegroundWindow() or 0
    return int(user32.GetAncestor(fg, GA_ROOT) or fg) if fg else 0


def root_of(hwnd: int) -> int:
    """The top-level window of the window *hwnd* (itself off Windows; 0 for none): the viewer's, which a turn key is
    pressed in and the wheel turned over (`TurnKeys.viewer_root`)."""
    if not hwnd or sys.platform != "win32":
        return int(hwnd or 0)
    return int(_user32().GetAncestor(hwnd, GA_ROOT) or hwnd)


def _modifiers_held(user32: Any, flags: int = 0) -> bool:  # pragma: no cover - Windows' key state
    """Whether Ctrl, Alt (the key's own flag) or a Windows key is held."""
    if flags & LLKHF_ALTDOWN:
        return True
    return any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in (VK_CONTROL, VK_LWIN, VK_RWIN))


class Hooks:
    """Windows' low-level keyboard and mouse hooks on a thread of their own with a message loop (see the module's
    notes), installed while *wanted*() (the viewer or TASlation is the foreground window: looked at at each change of
    the foreground and at each `refresh`), removed otherwise. Each key down and wheel tick goes to *turns*
    (`TurnKeys.on_input`, timed), each left press and release to its `on_press` and `on_release` (timed), and they
    and the other buttons' presses to *recorder* (developer measuring's `devmeasure.InputWatch`: its ``key``,
    ``press`` and ``wheel``), either of which may be None; both may be set or changed while the thread runs.
    *viewer_root*() is the viewer's top-level window (0: none)."""

    def __init__(self, wanted: Callable[[], bool], viewer_root: Callable[[], int] | None = None,
                 turns: TurnKeys | None = None) -> None:
        self.wanted = wanted
        self.viewer_root = viewer_root or (lambda: 0)
        self.turns = turns
        self.recorder: Any = None
        self.hooked = False
        self.installs = 0  # how many times they were installed
        self.notices = 0  # the foreground's changes and refreshes looked at
        self.refused = 0  # installs Windows refused (a hook it would not set)
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._started = threading.Event()
        self._stop = threading.Event()

    def start(self) -> bool:
        """The thread started (Windows only); whether it was."""
        if sys.platform != "win32" or self._thread is not None:
            return False
        self._thread = threading.Thread(target=self._run, name="taslation-turn-keys", daemon=True)
        self._thread.start()
        self._started.wait(2.0)
        return True

    def refresh(self) -> None:
        """(any thread) The thread looks again at whether the hooks are wanted (the viewer chosen changed)."""
        if self._thread_id and sys.platform == "win32":
            import ctypes

            ctypes.WinDLL("user32").PostThreadMessageW(self._thread_id, WM_APP, 0, 0)

    def stop(self) -> None:
        """The hooks removed and the thread ended."""
        self._stop.set()
        if self._thread is not None and self._thread_id:
            import ctypes

            ctypes.WinDLL("user32").PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            self._thread.join(timeout=2)
        self._thread = None

    def _run(self) -> None:  # pragma: no cover - Windows' hooks
        import ctypes
        from ctypes import wintypes

        user32, kernel32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")  # (signatures of their own: below)
        self._thread_id = kernel32.GetCurrentThreadId()
        LRESULT = ctypes.c_ssize_t
        HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        WINEVENTPROC = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG,
                                          wintypes.LONG, wintypes.DWORD, wintypes.DWORD)
        user32.CallNextHookEx.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.CallNextHookEx.restype = LRESULT
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = wintypes.HANDLE
        user32.UnhookWindowsHookEx.argtypes = [wintypes.HANDLE]
        user32.SetWinEventHook.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.HMODULE, WINEVENTPROC,
                                           wintypes.DWORD, wintypes.DWORD, wintypes.DWORD]
        user32.SetWinEventHook.restype = wintypes.HANDLE
        user32.UnhookWinEvent.argtypes = [wintypes.HANDLE]
        user32.WindowFromPoint.argtypes = [wintypes.POINT]
        user32.WindowFromPoint.restype = wintypes.HWND
        user32.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
        user32.GetAncestor.restype = wintypes.HWND
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        user32.GetAsyncKeyState.restype = ctypes.c_short
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE

        class KBD(ctypes.Structure):
            _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

        class MOUSE(ctypes.Structure):
            _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

        hooks: list[Any] = []
        perf = time.perf_counter

        def front_root() -> int:
            fg = user32.GetForegroundWindow() or 0
            return int(user32.GetAncestor(fg, GA_ROOT) or fg) if fg else 0

        def on_key(code: int, wparam: int, lparam: int) -> int:
            if code >= 0 and wparam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                t0 = perf()
                turn = None
                try:
                    k = ctypes.cast(lparam, ctypes.POINTER(KBD)).contents
                    vk = int(k.vkCode)
                    turns = self.turns
                    if turns is not None and vk in TURN_VKS:
                        root = self.viewer_root()
                        turn = turns.on_input("key", vk, bool(root) and front_root() == root,
                                              modifiers=wparam == WM_SYSKEYDOWN or _modifiers_held(user32, k.flags))
                    recorder = self.recorder
                    if recorder is not None:
                        recorder.key(vk)
                    if turns is not None and vk in TURN_VKS:
                        turns.timed(1000.0 * (perf() - t0), turn is not None)
                except Exception:  # noqa: BLE001 - never in the way of a key
                    pass
            return user32.CallNextHookEx(None, code, wparam, lparam)

        def on_mouse(code: int, wparam: int, lparam: int) -> int:
            if code >= 0 and wparam in MOUSE_SEEN:  # (a move: nothing but this look-up)
                t0 = perf()
                turn = None
                try:
                    m = ctypes.cast(lparam, ctypes.POINTER(MOUSE)).contents
                    under = int(user32.GetAncestor(user32.WindowFromPoint(m.pt), GA_ROOT) or 0)
                    wheel = wparam in (WM_MOUSEWHEEL, WM_MOUSEHWHEEL)
                    delta = ctypes.c_short((m.mouseData >> 16) & 0xFFFF).value if wheel else 0
                    turns = self.turns
                    root = self.viewer_root() if turns is not None else 0
                    if turns is not None and wheel:
                        turn = turns.on_input("wheel", delta, bool(root) and under == root,
                                              modifiers=bool(user32.GetAsyncKeyState(VK_CONTROL) & 0x8000))
                    elif turns is not None and wparam == WM_LBUTTONDOWN:
                        turns.on_press(m.pt.x, m.pt.y, bool(root) and under == root)
                    elif turns is not None and wparam == WM_LBUTTONUP:
                        turn = turns.on_release(m.pt.x, m.pt.y, bool(root) and under == root,
                                                modifiers=_modifiers_held(user32))
                    recorder = self.recorder
                    if recorder is not None:
                        if wparam == WM_MOUSEWHEEL:
                            recorder.wheel(delta, under)
                        elif wparam in BUTTONS:
                            recorder.press(BUTTONS[wparam], m.pt.x, m.pt.y, under)
                    if turns is not None and (wheel or wparam in (WM_LBUTTONDOWN, WM_LBUTTONUP)):
                        turns.timed(1000.0 * (perf() - t0), turn is not None)
                except Exception:  # noqa: BLE001 - never in the way of the mouse
                    pass
            return user32.CallNextHookEx(None, code, wparam, lparam)

        key_proc, mouse_proc = HOOKPROC(on_key), HOOKPROC(on_mouse)  # (kept alive while the thread runs)

        def remove() -> None:
            for h in hooks:
                user32.UnhookWindowsHookEx(h)
            hooks.clear()
            self.hooked = False

        def removed() -> None:  # (removed while not wanted: the recorder's lines written out)
            remove()
            flush = getattr(self.recorder, "flush", None)
            if flush is not None:
                try:
                    flush()
                except Exception:  # noqa: BLE001
                    pass

        def install() -> None:
            remove()  # (afresh: a hook Windows removed without a word for a callback that kept it waiting comes back)
            hmod = kernel32.GetModuleHandleW(None)
            k = user32.SetWindowsHookExW(13, key_proc, hmod, 0)  # WH_KEYBOARD_LL
            m = user32.SetWindowsHookExW(14, mouse_proc, hmod, 0)  # WH_MOUSE_LL
            hooks[:] = [h for h in (k, m) if h]
            self.hooked = bool(hooks)
            self.installs += 1
            self.refused += 2 - len(hooks)
            if self.installs == 1:  # (said once: whether the hooks can work on this computer)
                LOG.info("turn keys: input hooks %s", "installed" if len(hooks) == 2 else
                         f"not installed ({2 - len(hooks)} of 2 refused)")

        def look() -> None:
            self.notices += 1
            try:
                want = bool(self.wanted())
            except Exception:  # noqa: BLE001 - not known: none
                want = False
            if want:
                install()
            elif self.hooked:
                removed()

        def on_front(_hook: Any, _event: int, _hwnd: Any, _obj: int, _child: int, _thread: int, _time: int) -> None:
            look()

        front_proc = WINEVENTPROC(on_front)
        front_hook = user32.SetWinEventHook(EVENT_SYSTEM_FOREGROUND, EVENT_SYSTEM_FOREGROUND, None, front_proc, 0, 0,
                                            WINEVENT_OUTOFCONTEXT)
        # (no foreground notice to be had - never seen -: the window in front looked at every FALLBACK_MS instead)
        timer = user32.SetTimer(None, 0, FALLBACK_MS, None) if not front_hook else 0
        if not front_hook:
            LOG.info("turn keys: no foreground notice; the window in front is looked at every %d ms", FALLBACK_MS)
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # (the thread's message queue made: refresh reaches it)
        self._started.set()
        look()
        try:
            while not self._stop.is_set() and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_APP or (timer and msg.message == WM_TIMER):
                    look()
                    continue
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            remove()
            if front_hook:
                user32.UnhookWinEvent(front_hook)
            if timer:
                user32.KillTimer(None, timer)
            self._thread_id = 0
