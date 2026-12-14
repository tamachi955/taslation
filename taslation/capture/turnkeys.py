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
gets the key and the wheel as it always did, TASlation only sees them first. The one exception: a tick of the wheel
with the pointer over the right pane's column while that scrolls (`Hooks.wheel_claim`, the see-through layer's
`wheel_at`: a look at two entries and a box) is the pane's - it scrolls the column, is no turn, and goes to no window,
so that the viewer never turns a page for it whatever window Windows would give the wheel (with "scroll inactive
windows" off, the one with the keyboard: the viewer). It never blocks and never raises: a key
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
them at all.

What a turn input is and its queue (`Turn`, `TurnKeys`, `TURN_VKS`, DRAG_PX, TURNS_KEPT) are `capture.turns`', the
same on every system; this module hands them on under their names, the very same objects. The hooks are Windows'."""

from __future__ import annotations

import logging
import sys
import threading
import time
from typing import Any, Callable

from .turns import DRAG_PX, TURN_VKS, TURNS_KEPT, Turn, TurnKeys  # noqa: F401 (`capture.turns`, handed on)

LOG = logging.getLogger(__name__)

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
WM_QUIT, WM_TIMER, WM_APP = 0x0012, 0x0113, 0x8000
EVENT_SYSTEM_FOREGROUND = 0x0003
FALLBACK_MS = 100  # the window in front looked at so often where Windows gives no foreground notice (never seen)
WINEVENT_OUTOFCONTEXT = 0x0000
GA_ROOT = 2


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


def wheel_taken(claim: Callable[[int, int, int], bool] | None, message: int, x: int, y: int, delta: int) -> bool:
    """(the hooks' thread) Whether the mouse's *message* at (*x*, *y*) on the screen is a tick of the wheel the right
    pane's column takes (*claim*: `Hooks.wheel_claim`): the hook then ends it there - no turn, and no window gets it.
    The horizontal wheel and every other message go on as ever."""
    return message == WM_MOUSEWHEEL and claim is not None and bool(claim(x, y, delta))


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
        # (x, y on the screen, the wheel's delta) -> whether the tick is the right pane's and was taken (then it goes
        # no further); None: none is
        self.wheel_claim: Callable[[int, int, int], bool] | None = None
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
                    if wheel_taken(self.wheel_claim, wparam, m.pt.x, m.pt.y, delta):
                        return 1  # (the right pane's column took it: no turn, and no window gets it)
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
