"""The turn inputs on macOS (`taslation.capture.macos.keys`, the `keys` service there, stage 3b of the port): what needs
no window server on every system (the turn keys by macOS's key codes as Windows names them, the wheel's ticks of a
mouse and a gesture's one, an event the tap holds stamped as Windows' hooks stamp it and always given on unchanged,
the tap made where it is wanted, enabled and disabled as it is, never asked for without the Accessibility permission
and the permission named once, the thread's whole life), and - on GitHub's macOS runner, where the macOS workflow
allows input (conftest.py `MAC_KEYS`) - the tap itself on the stand-in viewer of tests/test_macos_desktop.py: turn
keys posted to the stand-in in front held while the page is secured (the stand-in has not had them then) and given on
to it, once each and in order, and a tick of the wheel over it a turn, given on to it once. Nothing is sent elsewhere:
no key, no tick and no click but those posted to the runner's own stand-in."""

from __future__ import annotations

import ctypes
import logging
import time
from types import SimpleNamespace

import pytest
from conftest import mac_sends_keys
from standins import _until
from test_macos_desktop import mac_standin  # noqa: F401 (the fixture)
from test_macos_layer import _warp

from taslation.capture import turnkeys
from taslation.capture.macos import desktop, keys, quartz
from taslation.capture.turnkeys import TURN_VKS, TurnKeys
from taslation.osys import macos as mac

REAL_START = keys.Hooks.start  # (the tests' fixture keeps the thread from starting: the tests on macOS start it here)
VIEWER, PID = 77, 4242


# ------------------------------------------------------------------ on every system
def test_the_turn_keys_are_windows_turn_keys_by_macos_s_key_codes():
    assert sorted(keys.TURN_KEYCODES.values()) == sorted(TURN_VKS)  # (each of Windows' turn keys, once)
    named = {0x7B: "left", 0x7C: "right", 0x7D: "down", 0x7E: "up", 0x31: "space", 0x74: "page_up",
             0x79: "page_down", 0x73: "home", 0x77: "end"}  # (kVK_LeftArrow, ..., kVK_End)
    assert {code: TURN_VKS[vk] for code, vk in keys.TURN_KEYCODES.items()} == named
    assert keys.Turn is turnkeys.Turn and keys.TurnKeys is TurnKeys
    # (left down and up, key down and up - the key up for the keys of the actions alone -, scroll)
    assert keys.MASK == (1 << 1) | (1 << 2) | (1 << 10) | (1 << 11) | (1 << 22)


def test_a_mouse_s_wheel_ticks_each_time_and_a_gesture_once():
    assert keys.direction(1, 0) == 120 and keys.direction(-3, 0) == -120  # (up, down)
    assert keys.direction(0, 2) == -120 and keys.direction(0, -1) == 120 and keys.direction(0, 0) == 0  # (left, right)
    wheel = keys.Wheel()
    assert wheel.delta((-1, 0), (-10, 0), False, 0, 0) == -120  # (a mouse's tick)
    assert wheel.delta((-1, 0), (-10, 0), False, 0, 0) == -120  # (and the next)
    assert wheel.delta((0, 0), (0, 0), False, 0, 0) == 0  # (no movement)
    gesture = [((0, 0), (0, 0), keys.BEGAN), ((0, 0), (-3, 0), 2), ((-1, 0), (-8, 0), 2), ((0, 0), (0, 0), keys.ENDED)]
    assert [wheel.delta(lines, points, True, phase, 0) for lines, points, phase in gesture] == [0, -120, 0, 0]
    assert wheel.delta((-1, 0), (-20, 0), True, 0, 1) == 0  # (its momentum after: none)
    assert wheel.delta((0, 0), (4, 0), True, keys.BEGAN, 0) == 120  # (the next gesture: its first movement)
    assert wheel.delta((0, 0), (4, 0), True, 2, 0) == 0
    assert wheel.delta((0, 0), (0, 0), True, keys.CANCELLED, 0) == 0
    assert wheel.delta((1, 0), (9, 0), True, 0, 0) == 120  # (continuous without a phase: as a mouse's)


class FakeCG:
    """CoreGraphics as the tap asks it, stood in: each event a number, its fields and flags and place in *events*; the
    tap made (`made`: what was asked) or refused (`refuse`), enabled and disabled (`enabled`)."""

    def __init__(self, events=None, refuse=False):
        self.events = events or {}
        self.refuse = refuse
        self.made: list[tuple] = []
        self.enabled: list[tuple] = []
        self.written: list[tuple] = []  # (anything written to an event: what, the event, the value)

    def CGEventGetIntegerValueField(self, event, field):  # noqa: N802
        return self.events[event].get(field, 0)

    def CGEventGetFlags(self, event):  # noqa: N802
        return self.events[event].get("flags", 0)

    def CGEventGetLocation(self, event):  # noqa: N802
        x, y = self.events[event].get("at", (0.0, 0.0))
        return SimpleNamespace(x=x, y=y)

    def CGEventKeyboardGetUnicodeString(self, event, most, count, units):  # noqa: N802
        """(a key's characters as the layout read them: the event's "chars")"""
        data = self.events[event].get("chars", "").encode("utf-16-le")[: 2 * int(most)]
        ctypes.memmove(units, data, len(data))
        count._obj.value = len(data) // 2

    def CGEventSetFlags(self, event, flags):  # noqa: N802
        self.written.append(("flags", event, flags))

    def CGEventSetType(self, event, kind):  # noqa: N802
        self.written.append(("type", event, kind))

    def CGEventSetIntegerValueField(self, event, field, value):  # noqa: N802
        self.written.append((field, event, value))

    def CGEventTapCreate(self, *args):  # noqa: N802
        self.made.append(args)
        return 0 if self.refuse else 501

    def CGEventTapEnable(self, tap, on):  # noqa: N802
        self.enabled.append((tap, bool(on)))


def _hooks(events=None) -> tuple[keys.Hooks, TurnKeys, list]:
    """Hooks on the viewer VIEWER of the process PID, in front, with the TurnKeys they hand to and a CoreGraphics
    stood in (`FakeCG`); the frames the turns took."""
    held: list = []
    turns = TurnKeys(secure=lambda: held.append("frame") or "frame", clock=lambda: 10.0)
    hooks = keys.Hooks(lambda: True, lambda: VIEWER, turns)
    hooks._cg = FakeCG(events)
    hooks.on, hooks._viewer_pid, hooks._front = VIEWER, PID, VIEWER
    hooks._viewer_box = (100.0, 50.0, 800.0, 600.0)  # (its bounds at the last look: points)
    return hooks, turns, held


def test_an_event_the_tap_holds_is_stamped_as_windows_hooks_stamp_it_and_always_given_on():
    right, cmd_right, other, elsewhere = 1, 2, 3, 4
    events = {right: {keys.KEYCODE: 0x7C, keys.TARGET_PID: PID},
              cmd_right: {keys.KEYCODE: 0x7C, keys.TARGET_PID: PID, "flags": keys.COMMAND},
              other: {keys.KEYCODE: 0x00, keys.TARGET_PID: PID},  # (kVK_ANSI_A: no turn key)
              elsewhere: {keys.KEYCODE: 0x7B, keys.TARGET_PID: 99}}  # (a key that goes to another program)
    hooks, turns, held = _hooks(events)
    for event in (right, cmd_right, other, elsewhere):
        assert hooks._on_event(None, keys.KEY_DOWN, event, None) == event  # (given on, unchanged)
    taken = turns.take()
    assert [(t.by, t.key, t.held) for t in taken] == [("key", "right", "frame")] and held == ["frame"]
    assert turns.not_front == 1 and turns.calls == 3  # (the A key: nothing kept, not even timed)
    hooks._front = 5  # (another window of the viewer's program in front)
    assert hooks._on_event(None, keys.KEY_DOWN, right, None) == right and turns.take() == []
    hooks._cg = None  # (whatever goes wrong: the event given on, nothing raised)
    assert hooks._on_event(None, keys.KEY_DOWN, right, None) == right
    hooks.turns = None
    assert hooks._on_event(None, keys.KEY_DOWN, right, None) == right


def test_a_turn_key_is_held_until_the_page_is_secured_and_then_the_very_event_given_on():
    """The hold is the tap's function itself (the window server gives the session's input on only when it returns):
    the frame is secured inside the call, and what the call returns is the event it was given - never NULL, never
    another event (nothing is posted again). A held key's auto-repeats are turns each, Shift is let through (Shift+Space
    turns back), and the event's flags are read, never changed."""
    down, repeat, shifted, option = 1, 2, 3, 4
    events = {down: {keys.KEYCODE: 0x31, keys.TARGET_PID: PID},
              repeat: {keys.KEYCODE: 0x31, keys.TARGET_PID: PID, keys.AUTOREPEAT: 1},
              shifted: {keys.KEYCODE: 0x31, keys.TARGET_PID: PID, "flags": keys.SHIFT},
              option: {keys.KEYCODE: 0x31, keys.TARGET_PID: PID, "flags": keys.OPTION}}
    hooks, _turns, _held = _hooks(events)
    calls: list = []
    in_call = [False]
    turns = TurnKeys(secure=lambda: calls.append(("secured", in_call[0])) or "frame")
    hooks.turns = turns
    for event in (down, repeat, shifted, option):
        in_call[0] = True
        given = hooks._on_event(None, keys.KEY_DOWN, event, None)
        in_call[0] = False
        calls.append(("given on", given))
    assert calls == [("secured", True), ("given on", down), ("secured", True), ("given on", repeat),
                     ("secured", True), ("given on", shifted), ("given on", option)]
    assert [(t.by, t.key) for t in turns.take()] == [("key", "space")] * 3  # (Option+Space: another command)
    assert [e.get("flags", 0) for e in events.values()] == [0, 0, keys.SHIFT, keys.OPTION]  # (as they came)


def test_the_wheel_and_a_click_over_the_viewer_are_turns_and_the_layer_s_window_takes_them_while_editing():
    tick, zoom, editing, under_only, down, up, far = 1, 2, 3, 4, 5, 6, 7
    events = {tick: {keys.LINES_Y: -1, keys.UNDER_TAKING: VIEWER, keys.UNDER: 900},  # (the layer under the pointer)
              zoom: {keys.LINES_Y: 1, keys.UNDER_TAKING: VIEWER, "flags": keys.CONTROL},
              editing: {keys.LINES_Y: -1, keys.UNDER_TAKING: 900, keys.UNDER: 900},  # (the lettering takes the mouse)
              under_only: {keys.LINES_Y: 1, keys.UNDER: VIEWER},  # (the window server names no taker)
              down: {keys.UNDER_TAKING: VIEWER, "at": (300.4, 200.0)},
              up: {keys.UNDER_TAKING: VIEWER, "at": (302.0, 201.0)},  # (within DRAG_PX: a click)
              far: {keys.UNDER_TAKING: VIEWER, "at": (340.0, 200.0)}}  # (further: a drag)
    hooks, turns, _held = _hooks(events)
    for event in (tick, zoom, editing, under_only):
        assert hooks._on_event(None, keys.SCROLL, event, None) == event
    assert [(t.by, t.key) for t in turns.take()] == [("wheel", "down"), ("wheel", "up")]
    # a tick the window server names no window for: the viewer's when it goes to the viewer's program at a place
    # within the viewer's window (100, 50, 800 x 600 points), else none
    named_none = {8: {keys.LINES_Y: -1, keys.TARGET_PID: PID, "at": (150.0, 100.0)},
                  9: {keys.LINES_Y: -1, keys.TARGET_PID: PID, "at": (950.0, 100.0)},  # (beside the viewer)
                  10: {keys.LINES_Y: 1, keys.TARGET_PID: 99, "at": (150.0, 100.0)},  # (another program's window)
                  11: {keys.LINES_Y: 0, keys.TARGET_PID: PID, "at": (150.0, 100.0)}}  # (no movement)
    hooks._cg.events.update(named_none)
    for event in named_none:
        assert hooks._on_event(None, keys.SCROLL, event, None) == event
    assert [(t.by, t.key) for t in turns.take()] == [("wheel", "down")]
    assert hooks.last_scroll == {"lines": (0, 0), "points": (0, 0), "continuous": False, "phase": 0, "momentum": 0,
                                 "delta": 0, "under": 0, "taking": 0, "target": PID, "at": (150.0, 100.0),
                                 "over": None, "viewer": VIEWER, "viewer_pid": PID,
                                 "viewer_box": (100.0, 50.0, 800.0, 600.0)}  # (as read: the tests' to say)
    hooks._viewer_box = None  # (its place not known: none)
    hooks._on_event(None, keys.SCROLL, 8, None)
    assert turns.take() == [] and hooks.last_scroll["over"] is False
    hooks._viewer_box = (100.0, 50.0, 800.0, 600.0)
    for event in (down, up, down, far):
        assert hooks._on_event(None, keys.LEFT_DOWN if event == down else keys.LEFT_UP, event, None) == event
    assert [(t.by, t.key, t.held) for t in turns.take()] == [("click", "left", "frame")] and turns.drags == 1
    hooks.on = 0  # (no viewer named: nothing is a turn)
    hooks._on_event(None, keys.SCROLL, tick, None)
    assert turns.take() == []


def test_the_viewer_s_bounds_are_the_window_server_s_list_s_and_none_where_it_has_no_answer(monkeypatch):
    listed = {VIEWER: SimpleNamespace(bounds=(100, 50, 800, 600))}

    def window(hwnd):
        if hwnd == 13:
            raise OSError("no answer")
        return listed.get(hwnd)

    monkeypatch.setattr(quartz, "window", window)  # (stood in: never the real window server's)
    assert keys._bounds(VIEWER) == (100.0, 50.0, 800.0, 600.0)
    assert keys._bounds(0) is None and keys._bounds(5) is None and keys._bounds(13) is None


def test_a_tap_macos_disabled_is_enabled_again_while_wanted(caplog):
    hooks, _turns, _held = _hooks()
    hooks._tap, hooks.hooked = 501, True
    assert hooks.last_disabled is None
    with caplog.at_level(logging.INFO, logger=keys.__name__):
        assert hooks._on_event(None, keys.DISABLED_BY_TIMEOUT, None, None) is None
        assert hooks.last_disabled == {"why": "timeout", "wanted": True, "own_disable_ms": None, "own_enable_ms": None}
        assert hooks._on_event(None, keys.DISABLED_BY_INPUT, 0, None) == 0
        assert hooks._cg.enabled == [(501, True), (501, True)]
        assert hooks.disabled == {"timeout": 1, "input": 1, "own": 0}  # (counted: the tests' notice says them)
        last = hooks.last_disabled  # (as it came: TASlation had enabled the tap again at the notice before)
        assert last["why"] == "input" and last["wanted"] and last["own_disable_ms"] is None
        assert 0.0 <= last["own_enable_ms"] < 1000.0
        hooks._on_event(None, keys.DISABLED_BY_INPUT, 0, None)
        hooks.hooked = False  # (not wanted now: left disabled)
        hooks._switch(501, False)  # (as `_look` disables it: a notice after it is TASlation's own disabling's)
        hooks._on_event(None, keys.DISABLED_BY_TIMEOUT, None, None)
    assert len(hooks._cg.enabled) == 4 and hooks._cg.enabled[-1] == (501, False)  # (not enabled again)
    assert hooks.disabled == {"timeout": 2, "input": 2, "own": 0}  # (a timeout is never an echo)
    assert not hooks.last_disabled["wanted"] and 0.0 <= hooks.last_disabled["own_disable_ms"] < 1000.0
    said = [(r.levelno, r.getMessage()) for r in caplog.records if "disabled the event tap" in r.getMessage()]
    assert [level for level, _ in said] == [logging.WARNING, logging.INFO]  # (each kind said once)
    assert "kept an event too long" in said[0][1] and "kCGEventTapDisabledByUserInput" in said[1][1]
    assert "ms after TASlation's own last disabling" in said[1][1]


def test_the_echo_of_taslation_s_own_disabling_is_counted_apart_and_never_said(caplog):
    """GitHub's macOS runner (ci/linux-29), where no one types: the keys test's one notice of the "input" kind came 0.1
    ms after TASlation's own disabling of the tap - the window server's echo of that call. One within ECHO_S of
    TASlation's own disabling is counted as "own" and not said, and changes nothing that is done; one with no own
    disabling before it (or that long after it) is the "input" kind, said once."""
    hooks, _turns, _held = _hooks()
    hooks._tap, hooks.hooked = 501, True
    with caplog.at_level(logging.INFO, logger=keys.__name__):
        hooks._switch(501, False)  # (the tap no longer wanted: `_look` disables it)
        hooks.hooked = False
        assert hooks._on_event(None, keys.DISABLED_BY_INPUT, 0, None) == 0  # (its echo, at once)
        assert hooks.disabled == {"timeout": 0, "input": 0, "own": 1} and hooks._cg.enabled == [(501, False)]
        last = hooks.last_disabled
        assert last["why"] == "own" and not last["wanted"] and 0.0 <= last["own_disable_ms"] < 1000.0 * keys.ECHO_S
        hooks._switch(501, False)
        hooks._switch(501, True)  # (wanted again at once: `_look` enabled it before the echo came)
        hooks.hooked = True
        hooks._on_event(None, keys.DISABLED_BY_INPUT, 0, None)
        assert hooks.disabled["own"] == 2 and hooks._cg.enabled[-1] == (501, True)  # (enabled, as wanted)
        assert not [r for r in caplog.records if "disabled the event tap" in r.getMessage()]  # (an echo: not said)
        hooks._own[False] -= keys.ECHO_S  # (that disabling ECHO_S ago: a notice now is none of its echo)
        hooks._on_event(None, keys.DISABLED_BY_INPUT, 0, None)
        hooks._on_event(None, keys.DISABLED_BY_INPUT, 0, None)
    assert hooks.disabled == {"timeout": 0, "input": 2, "own": 2} and hooks.last_disabled["why"] == "input"
    said = [r.getMessage() for r in caplog.records if "disabled the event tap" in r.getMessage()]
    assert len(said) == 1 and "kCGEventTapDisabledByUserInput" in said[0]  # (said once)


class FakeLoop:
    """CoreFoundation's run loop as the tap's thread asks it, stood in: its calls kept; a run waits *run_s*."""

    def __init__(self, run_s: float = 0.0):
        self.calls: list[tuple] = []
        self.run_s = run_s

    def CFMachPortCreateRunLoopSource(self, alloc, port, order):  # noqa: N802
        self.calls.append(("source", port))
        return 601

    def CFRunLoopGetCurrent(self):  # noqa: N802
        return 701

    def CFRunLoopAddSource(self, loop, source, mode):  # noqa: N802
        self.calls.append(("add", loop, source, mode))

    def CFRunLoopRemoveSource(self, loop, source, mode):  # noqa: N802
        self.calls.append(("remove", loop, source, mode))

    def CFMachPortInvalidate(self, port):  # noqa: N802
        self.calls.append(("invalidate", port))

    def CFRunLoopRunInMode(self, mode, seconds, once):  # noqa: N802
        time.sleep(min(self.run_s, seconds))
        return 3

    def CFRunLoopStop(self, loop):  # noqa: N802
        self.calls.append(("stop", loop))


@pytest.fixture
def stood_in(monkeypatch):
    """The window server stood in for the thread's looks: the viewer's process and its bounds (`box`; `bounded`: the
    windows asked for), the window in front (`front`), the Accessibility permission (`allowed`), CoreFoundation's
    constants and releases. Nothing of these tests reaches a real window server - on a Mac the real one would answer
    the look at the viewer's bounds, its lists let go through the stood-in release (ci/linux-28)."""
    state = SimpleNamespace(front=VIEWER, allowed=True, released=[], box=(100.0, 50.0, 800.0, 600.0), bounded=[])

    def bounds(hwnd):
        state.bounded.append(hwnd)
        return state.box if hwnd == VIEWER else None

    monkeypatch.setattr(desktop, "window_pid", lambda hwnd: {VIEWER: PID}.get(hwnd, 0))
    monkeypatch.setattr(keys, "_bounds", bounds)
    monkeypatch.setattr(desktop, "foreground_window", lambda: state.front)
    monkeypatch.setattr(quartz, "accessibility_allowed", lambda: state.allowed)
    monkeypatch.setattr(mac, "constant", lambda lib, name: name)
    monkeypatch.setattr(mac, "release", lambda ref: state.released.append(ref))
    return state


def test_the_tap_is_made_where_wanted_enabled_while_wanted_and_never_asked_for_without_the_permission(stood_in,
                                                                                                     caplog):
    wanted = [True]
    hooks = keys.Hooks(lambda: wanted[0], lambda: VIEWER, TurnKeys())
    hooks._cg, loop = FakeCG(), FakeLoop()
    stood_in.allowed = False  # (no Accessibility permission: nothing asked of the system, the permission named once)
    with caplog.at_level(logging.INFO, logger=keys.__name__):
        hooks._look(loop)
        hooks._tried_at = float("-inf")
        hooks._look(loop)
    assert hooks._cg.made == [] and hooks.refused == 2 and not hooks.hooked and hooks.on == VIEWER
    lines = [r.getMessage() for r in caplog.records if "turn keys" in r.getMessage()]
    assert len(lines) == 1 and "Accessibility permission" in lines[0] and keys.missing_permission() == "Accessibility"
    stood_in.allowed = True  # (granted meanwhile: taken up once RETRY_S has gone by)
    hooks._look(loop)
    assert hooks._cg.made == [] and hooks.refused == 2  # (within RETRY_S: not asked again yet)
    hooks._tried_at = float("-inf")
    hooks._look(loop)
    (made,) = hooks._cg.made
    assert made[:4] == (keys.ANNOTATED_SESSION, keys.HEAD_INSERT, keys.ACTIVE, keys.MASK) and made[4] is hooks._callback
    assert ("add", 701, 601, "kCFRunLoopCommonModes") in loop.calls
    # made enabled, as CGEventTapCreate makes it, and left so: enabled once, never disabled and enabled again (that
    # disabling's echo was the one "input" notice on the runner, ci/linux-29)
    assert hooks._cg.enabled == [] and hooks.hooked and hooks.installs == 1
    assert hooks._own[True] > float("-inf") and hooks._own[False] == float("-inf")  # (its own enabling, kept)
    assert hooks._viewer_pid == PID and hooks._front == VIEWER
    assert hooks._viewer_box == stood_in.box and set(stood_in.bounded) == {VIEWER}  # (where it lies: each look)
    hooks._look(loop)
    assert hooks._cg.enabled == [] and hooks.installs == 1  # (wanted still: nothing asked)
    wanted[0] = False  # (another program in front: disabled, no event passes through it)
    hooks._look(loop)
    assert hooks._cg.enabled == [(501, False)] and not hooks.hooked
    hooks._look(loop)
    assert len(hooks._cg.enabled) == 1  # (as it was: nothing asked)
    wanted[0] = True  # (the viewer in front again: enabled by the look)
    hooks._look(loop)
    assert hooks._cg.enabled == [(501, False), (501, True)] and hooks.hooked and hooks.installs == 2
    hooks.viewer_root = lambda: 0  # (no viewer named: not wanted)
    hooks._look(loop)
    assert hooks._cg.enabled[-1] == (501, False) and not hooks.hooked and hooks.on == 0
    assert hooks.notices == 4  # (wanted; not wanted; wanted; no viewer)
    assert hooks._viewer_box is None and stood_in.bounded[-1] == 0  # (no viewer: no place)
    hooks._unmake(loop)
    assert ("remove", 701, 601, "kCFRunLoopCommonModes") in loop.calls and ("invalidate", 501) in loop.calls
    assert stood_in.released == [601, 501] and hooks._tap is None


def test_the_thread_s_whole_life(stood_in, monkeypatch):
    """`start` (here with macOS's libraries stood in): the thread looks, makes the tap (enabled as it is made), waits
    in its run loop; `refresh` and `stop` stop the run loop at once; at the end the tap is disabled and let go."""
    cg, loop = FakeCG(), FakeLoop(run_s=0.01)
    monkeypatch.setattr(keys, "ON_MACOS", True)
    monkeypatch.setattr(keys, "_tap_lib", lambda: cg)
    monkeypatch.setattr(keys, "_loop_lib", lambda: loop)
    hooks = keys.Hooks(lambda: True, lambda: VIEWER, TurnKeys())
    assert REAL_START(hooks) and REAL_START(hooks) is False  # (once)
    try:
        assert _until(lambda: hooks.hooked, 5.0) and hooks.installs == 1
        hooks.refresh()
        assert ("stop", 701) in loop.calls
    finally:
        hooks.stop()
    assert not hooks.hooked and hooks._thread is None and ("invalidate", 501) in loop.calls
    assert cg.enabled == [(501, False)] and hooks._loop is None  # (made enabled; disabled once, at the end)


def test_the_hooks_start_only_on_macos_and_the_window_in_front_is_the_desktop_s(monkeypatch):
    if not keys.ON_MACOS:
        assert REAL_START(keys.Hooks(lambda: True)) is False  # (Windows and X11 have their own)
    monkeypatch.setattr(desktop, "foreground_window", lambda: 41)
    assert keys.foreground_root() == 41 and keys.root_of(77) == 77 and keys.root_of(0) == 0


# ------------------------------------------------------------------ on macOS: the tap on the stand-in viewer
def test_the_accessibility_permission_as_this_runner_has_it(mac_desktop, capsys):
    """Said in the run's log, not checked: whether the tests' process has the permission the tap needs."""
    with capsys.disabled():
        print(f"\n::notice title=The turn keys' permission::Accessibility for the tests' process: "
              f"{quartz.accessibility_allowed()} (missing: {keys.missing_permission() or 'none'})", flush=True)


FLAGS_CHANGED = 12  # kCGEventFlagsChanged: a modifier key pressed or let go of
KVK_CONTROL = 0x3B
COMBINED, HID_SYSTEM = 0, 1  # kCGEventSourceStateCombinedSessionState, ...HIDSystemState
# what Tk names the modifier keys themselves (a flags-changed event may be one to it): not a key typed
MODIFIER_KEYSYMS = {"Control_L", "Control_R", "Alt_L", "Alt_R", "Option_L", "Option_R", "Shift_L", "Shift_R",
                    "Meta_L", "Meta_R", "Super_L", "Super_R", "Command_L", "Command_R"}


def _poster() -> ctypes.CDLL:
    lib = ctypes.CDLL(quartz.CORE_GRAPHICS)
    lib.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
    lib.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
    lib.CGEventGetFlags.argtypes = [ctypes.c_void_p]
    lib.CGEventGetFlags.restype = ctypes.c_uint64
    lib.CGEventSetFlags.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
    lib.CGEventSetType.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    lib.CGEventSourceFlagsState.argtypes = [ctypes.c_int32]
    lib.CGEventSourceFlagsState.restype = ctypes.c_uint64
    lib.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
    return lib


def _held_now() -> tuple[int, int]:
    """The modifiers the session takes as held now: its combined state's and the HID system's
    (CGEventSourceFlagsState)."""
    lib = _poster()
    return (int(lib.CGEventSourceFlagsState(COMBINED)) & keys.MODIFIERS,
            int(lib.CGEventSourceFlagsState(HID_SYSTEM)) & keys.MODIFIERS)


def _mods(flags: int) -> str:
    """Modifier flags in a Mac's symbols ("none" for none)."""
    names = ((keys.CONTROL, "⌃"), (keys.OPTION, "⌥"), (keys.SHIFT, "⇧"), (keys.COMMAND, "⌘"))
    return "".join(symbol for bit, symbol in names if flags & bit) or "none"


def _post_key(code: int, flags: int = 0) -> int:
    """The key *code* pressed and let go, as a keyboard's (CGEventPost at the HID level: through the session's taps,
    to the program in front), with exactly the modifiers *flags* held (macOS's, `keys.CONTROL`, ...) - on the runner's
    own stand-in alone (`MAC_KEYS`). Its events are made without a source, which may give them modifiers the session
    takes as held: each one's modifiers are set to *flags*, its other bits (the arrows' numeric pad and function bits)
    kept. After a key posted with modifiers they are let go of, as a keyboard lets go of its modifier keys - one
    flags-changed event, none held -, so that none is left held for the next key. Returns the modifiers the key's down
    was made with, before they were set (what the session held for it)."""
    lib = _poster()
    made = 0
    for down in (True, False):
        event = lib.CGEventCreateKeyboardEvent(None, code, down)
        try:
            got = int(lib.CGEventGetFlags(event))
            if down:
                made = got & keys.MODIFIERS
            lib.CGEventSetFlags(event, (got & ~keys.MODIFIERS) | (flags & keys.MODIFIERS))
            lib.CGEventPost(0, event)  # (kCGHIDEventTap)
        finally:
            mac.release(event)
    if flags & keys.MODIFIERS:
        event = lib.CGEventCreateKeyboardEvent(None, KVK_CONTROL, False)
        try:
            lib.CGEventSetType(event, FLAGS_CHANGED)
            lib.CGEventSetFlags(event, int(lib.CGEventGetFlags(event)) & ~keys.MODIFIERS)
            lib.CGEventPost(0, event)
        finally:
            mac.release(event)
    return made


def _post_wheel(lines: int) -> None:
    """A tick of a mouse's wheel (*lines*: up positive), at the pointer (CGEventCreateScrollWheelEvent2, posted at the
    HID level) - on the runner's own stand-in alone (`MAC_KEYS`)."""
    lib = ctypes.CDLL(quartz.CORE_GRAPHICS)
    lib.CGEventCreateScrollWheelEvent2.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_int32,
                                                   ctypes.c_int32, ctypes.c_int32]
    lib.CGEventCreateScrollWheelEvent2.restype = ctypes.c_void_p
    lib.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
    event = lib.CGEventCreateScrollWheelEvent2(None, 1, 1, lines, 0, 0)  # (kCGScrollEventUnitLine, one wheel)
    try:
        lib.CGEventPost(0, event)
    finally:
        mac.release(event)


@mac_sends_keys
def test_turn_keys_posted_to_the_stand_in_are_held_until_secured_then_given_on_once_in_order(mac_standin, capsys):
    hwnd = mac_standin.hwnd
    missing = keys.missing_permission()
    if missing:
        with capsys.disabled():
            print(f"\n::notice title=The turn keys' tap::not tried: the tests' process has no {missing} permission "
                  f"on this runner", flush=True)
        pytest.skip(f"no {missing} permission for the tests' process on this runner")
    mac_standin.send("front")
    if not _until(lambda: desktop.foreground_window() == hwnd, 5.0):
        desktop.give_foreground(hwnd)
    if not _until(lambda: desktop.foreground_window() == hwnd, 5.0):
        pytest.skip(f"the stand-in did not come in front (in front: {desktop.foreground_window()}, process "
                    f"{quartz.front_pid()}): a key posted would go to another program")
    # (the page "secured" is what the stand-in had been given when the tap's function secured it: asked of the stand-in
    # from inside the function - the window server holds the key meanwhile, so the stand-in has not had it yet. Asked
    # by "given", which the stand-in answers without a turn of Tk's event loop: its "facts" turn the loop, and Tk asks
    # the window server for events then, which holds the session's input for the tap meanwhile - one call of the tap's
    # function took 560 ms on the runner with "facts" (ci/linux-27); `secure_ms` says the securing's own share now. The
    # App's own securing is a reference to the newest frame, `stream.secure`: a lock taken for an assignment.)
    typed_then: list[list[str]] = []
    secure_ms: list[float] = []

    def secure() -> str:
        t0 = time.perf_counter()
        typed_then.append(list(mac_standin.send("given")["typed"]))
        secure_ms.append(round(1000.0 * (time.perf_counter() - t0), 1))
        return "frame"

    turns = TurnKeys(secure=secure)
    hooks = keys.Hooks(lambda: desktop.foreground_window() == hwnd, lambda: hwnd, turns)
    before = list(mac_standin.send("facts")["typed"])
    assert REAL_START(hooks)
    try:
        assert _until(lambda: hooks.hooked, 5.0), (hooks.refused, hooks.installs, hooks.notices)
        assert hooks.on == hwnd and hooks._viewer_pid == mac_standin.pid
        for code, name in ((0x7C, "right"), (0x7B, "left")):  # (the right arrow, then the left: one at a time)
            _post_key(code)
            assert _until(lambda: turns.due(), 5.0), turns.counters()
            assert [(t.by, t.key, t.held) for t in turns.take()] == [("key", name, "frame")]
        assert typed_then == [before, before + ["Right"]]  # (each held while secured: not the stand-in's yet)
        assert _until(lambda: len(mac_standin.send("facts")["typed"]) >= len(before) + 2, 5.0)
        time.sleep(0.3)  # (nothing more comes: each key given on once)
        assert mac_standin.send("facts")["typed"] == before + ["Right", "Left"]  # (once each, in order)
        # a tick of the wheel over the stand-in's canvas: a turn (held while secured as the keys), then given on to it
        f = mac_standin.facts
        wheeled = list(mac_standin.send("facts")["wheeled"])
        assert _warp((f["x"] + 80, f["y"] + 120)), quartz.pointer()  # (the pointer onto the stand-in's canvas)
        assert _until(lambda: hooks._viewer_box is not None, 5.0)  # (the stand-in's place, as the tap last looked)
        _post_wheel(-1)
        came = _until(lambda: turns.due(), 3.0)
        given = _until(lambda: len(mac_standin.send("facts")["wheeled"]) > len(wheeled), 3.0)
        scroll = hooks.last_scroll
        with capsys.disabled():  # (what the window server named for the tick: whether it named the viewer's window)
            print(f"\n::notice title=The turn keys' tap::two keys held while secured, then given on once each, in "
                  f"order; a wheel's tick: a turn {came}, given on {given}, as read {scroll}; the securing (asking "
                  f"the stand-in) took {secure_ms} ms; the tap disabled by macOS {hooks.disabled}, the last notice "
                  f"{hooks.last_disabled}; {turns.counters()}", flush=True)
        assert came and [(t.by, t.key, t.held) for t in turns.take()] == [("wheel", "down", "frame")], scroll
        assert given and mac_standin.send("facts")["wheeled"][len(wheeled):] == [-1], scroll  # (given on, once)
        assert hooks.disabled["timeout"] == 0, (secure_ms, turns.counters())  # (no hold past macOS's limit)
        # no notice of the "input" kind where no one types: the one of ci/linux-29 was the echo of the tap's disabling
        # at its making (0.1 ms after it), which is no longer done; one after TASlation's own disabling is "own"
        assert hooks.disabled["input"] == 0, (hooks.disabled, hooks.last_disabled)
    finally:
        hooks.stop()
    assert not hooks.hooked


@mac_sends_keys
def test_a_key_of_an_action_posted_to_the_stand_in_is_swallowed_and_its_press_handed_on(mac_standin, monkeypatch,
                                                                                       capsys):
    """The keys of the actions on the page (`keys.ActionKeys`, the macOS layer's: Windows' hot keys): ⌃⌥T posted to the
    stand-in in front, its key held by an `ActionKeys` with a tap of its own (no following of the turns runs here),
    never reaches the stand-in - neither its key down nor its key up - and its press is handed on once; a key with other
    modifiers (⌃T) and a turn key after it go on to the stand-in as they came (tests/test_mac_keys.py has the rest,
    the tap writing nothing to the events it gives on among it). The right arrow, posted with no modifier set, never
    reached the stand-in on macOS 26.7.3 (ci/linux-55 and 58; it did on 26.7.2, ci/linux-54, the code on its way the
    same); a Control the session still took as held would have made it Control-Right, macOS's own key (Mission
    Control's "Move right a space"): each key is now posted with exactly its modifiers, let go of after it (`_post_key`),
    and the notice says what the session held at each post."""
    hwnd = mac_standin.hwnd
    missing = keys.missing_permission()
    if missing:
        with capsys.disabled():
            print(f"\n::notice title=The keys of the actions::not tried: the tests' process has no {missing} "
                  f"permission on this runner", flush=True)
        pytest.skip(f"no {missing} permission for the tests' process on this runner")
    mac_standin.send("front")
    if not _until(lambda: desktop.foreground_window() == hwnd, 5.0):
        desktop.give_foreground(hwnd)
    if not _until(lambda: desktop.foreground_window() == hwnd, 5.0):
        pytest.skip(f"the stand-in did not come in front (in front: {desktop.foreground_window()}, process "
                    f"{quartz.front_pid()}): a key posted would go to another program")
    # (the keys' own tap starts here: the tests' fixture keeps every other from starting)
    monkeypatch.setattr(keys.Hooks, "start", REAL_START)
    pressed: list[float] = []
    taker = keys.ActionKeys(lambda: pressed.append(time.perf_counter()))
    taker.watch(hwnd)
    assert taker.pid == mac_standin.pid
    try:
        taker.take(0x0A13, "t", keys.CONTROL | keys.OPTION)  # (Translate's, as the layer holds it: `_take_key`)
        tap = taker._tap
        assert tap is not None and _until(lambda: tap.hooked, 5.0), (tap and (tap.refused, tap.notices))
        before = list(mac_standin.send("facts")["typed"])
        session: list[str] = []  # (for each key posted: the modifiers the session held, and its down was made with)

        def since() -> list[str]:  # (the keys typed since, the modifier keys themselves aside)
            return [k for k in mac_standin.send("facts")["typed"][len(before):] if k not in MODIFIER_KEYSYMS]

        def post(name: str, code: int, flags: int = 0) -> None:
            combined, hid = _held_now()
            made = _post_key(code, flags)
            session.append(f"{name}: held {_mods(combined)} (HID {_mods(hid)}), made with {_mods(made)}")

        def where() -> str:  # (what a failure says: who has the front, what the tap counted, what was held)
            combined, hid = _held_now()
            return (f"typed {since()}; in front {desktop.foreground_window()} (the stand-in {hwnd}), process "
                    f"{quartz.front_pid()}; counts {taker.counts}, the tap swallowed {tap.taken}, disabled by macOS "
                    f"{tap.disabled}; the session at each post: {session}; held now {_mods(combined)} (HID "
                    f"{_mods(hid)})")

        posted = time.perf_counter()
        post("⌃⌥T", 0x11, keys.CONTROL | keys.OPTION)  # (kVK_ANSI_T with ⌃⌥)
        assert _until(lambda: bool(pressed), 5.0), taker.counts
        # ⌃T next (not a key held, the stand-in's): keys reach the stand-in in the order they were posted, so anything
        # of ⌃⌥T that got through would be typed before ⌃T's "t" - waited for, no time allowed on the clock
        post("⌃T", 0x11, keys.CONTROL)
        assert _until(lambda: "t" in since(), 5.0), where()
        after_t = since()
        post("Right", 0x7C)  # (the right arrow, posted once "t" has come: the stand-in's, as ever)
        given = _until(lambda: "Right" in since(), 5.0)
        typed = since()
        with capsys.disabled():
            print(f"\n::notice title=The keys of the actions::⌃⌥T posted to the stand-in: its press handed on "
                  f"{round(1000.0 * (pressed[0] - posted), 1)} ms after it was posted, the stand-in typed "
                  f"{after_t[:-1]} of it before ⌃T's t (nothing: swallowed); then Right typed {typed[len(after_t):]}; "
                  f"counts {taker.counts}, the tap swallowed {tap.taken}, disabled by macOS {tap.disabled}; the "
                  f"session at each post: {session}", flush=True)
        assert after_t == ["t"], where()  # (neither ⌃⌥T's key down nor its key up reached the stand-in)
        assert taker.presses() == [0x0A13] and taker.counts == {"pressed": 1, "repeats": 0, "released": 1}
        assert given and typed[-1] == "Right" and tap.taken == 2, where()  # (⌃T and Right: given on, not taken)
    finally:
        taker.close()
    assert taker._tap is None
