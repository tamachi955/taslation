"""The turn inputs and the keys of the actions on the page on X11 (`taslation.capture.x11.keys`, the `keys` service
there, and the layer's keys: `capture.x11.layer`, stage 2 of the port): what needs no X server on every system (the
turn keys by their symbols as Windows names them, the grabs' modifiers with Caps Lock and Num Lock either way, a press a
grab froze on stamped as Windows' hooks stamp it and always let go on to the viewer, the grabs made on the viewer named
and let go, no thread's waker before its thread, the keys of the actions held and pressed as Windows' hot keys are),
and - on the Linux workflow's Xvfb - the grabs themselves on the stand-in viewer's window and on the root, seen by a
second connection's grab of the same input being refused while they are held and made once they are let go. Nothing
is sent to the X server but grabs: no key and no click is pressed."""

from __future__ import annotations

import logging
import threading
from types import SimpleNamespace

import pytest
from conftest import needs_x
from standins import _until
from test_x11_desktop import standin  # noqa: F401 (the fixture)
from test_x11_layer import see_through  # noqa: F401 (the fixture)

from taslation.capture import turnkeys
from taslation.capture.turnkeys import TURN_VKS, TurnKeys
from taslation.capture.x11 import desktop, keys, layer, xlib
from taslation.ui import shortcuts

REAL_START = keys.Hooks.start  # (the tests' fixture keeps the thread from starting: the tests on X start it here)
VIEWER = 77


# ------------------------------------------------------------------ on every system
def test_the_turn_keys_are_windows_turn_keys_by_their_symbols():
    assert sorted(keys.TURN_KEYSYMS.values()) == sorted(TURN_VKS)  # (each of Windows' turn keys, once)
    named = {0xFF51: "left", 0xFF53: "right", 0xFF52: "up", 0xFF54: "down", 0x20: "space", 0xFF55: "page_up",
             0xFF56: "page_down", 0xFF50: "home", 0xFF57: "end"}  # (X's Left, Right, Up, Down, space, Prior, ...)
    assert {keysym: TURN_VKS[vk] for keysym, vk in keys.TURN_KEYSYMS.items()} == named
    codes = {0xFF51: 113, 0xFF53: 114, 0x20: 65, 0xFF55: 112}  # (a keyboard with no Home, End, Up, Down, Page Down)
    assert keys.turn_codes(lambda keysym: codes.get(keysym, 0)) == {113: 0x25, 114: 0x27, 65: 0x20, 112: 0x21}
    assert keys.WHEEL_DELTAS == {4: 120, 5: -120, 6: -120, 7: 120}  # (up, down, left, right as Windows' deltas)
    assert keys.Turn is turnkeys.Turn and keys.TurnKeys is TurnKeys


def test_a_grab_is_made_with_caps_lock_and_num_lock_either_way():
    assert xlib.lock_variants(0) == (0, xlib.LOCK_MASK)
    assert xlib.lock_variants(1 << 4) == (0, xlib.LOCK_MASK, 1 << 4, (1 << 4) | xlib.LOCK_MASK)  # (Num Lock: Mod2)
    rows = [[50, 62], [66, 0], [37, 105], [64, 108], [77, 0], [0, 0], [133, 134], [92, 0]]  # (a common mapping)
    assert xlib.modifier_mask(rows, 77) == 1 << 4 and xlib.modifier_mask(rows, 99) == 0
    assert xlib.modifier_mask(rows, 0) == 0  # (no key is Num Lock: 0 is no keycode)
    state = xlib.CONTROL_MASK | xlib.LOCK_MASK | (1 << 4) | xlib.BUTTON1_MASK
    assert xlib.without_locks(state, 1 << 4) == xlib.CONTROL_MASK  # (the locks and the buttons held left aside)
    assert keys.GRABBED_MODIFIERS == (0, xlib.SHIFT_MASK)  # (Ctrl, Alt, the Windows key: the viewer's command)


def test_the_keys_of_the_actions_on_the_page_have_their_symbols_and_modifiers_on_x():
    for name, vk in shortcuts.VK.items():
        keysym = keys.keysym_of(vk)
        assert keysym is not None, name
    assert keys.keysym_of(shortcuts.VK["Insert"]) == 0xFF63 and keys.keysym_of(shortcuts.VK["Delete"]) == 0xFFFF
    assert keys.keysym_of(shortcuts.VK["F2"]) == 0xFFBF and keys.keysym_of(shortcuts.VK["F24"]) == 0xFFD5
    assert keys.keysym_of(shortcuts.VK["z"]) == ord("z") and keys.keysym_of(0x25) is None  # (no arrow on the page)
    alt, ctrl, shift = (shortcuts.MOD_BITS[m] for m in ("Alt", "Control", "Shift"))
    assert keys.x_modifiers(ctrl | shift) == xlib.CONTROL_MASK | xlib.SHIFT_MASK
    assert keys.x_modifiers(alt) == xlib.MOD1_MASK and keys.x_modifiers(0) == 0
    assert keys.x_modifiers(shortcuts.hot_key_spec("Control-F2")[0]) == xlib.CONTROL_MASK


def test_a_key_held_down_is_one_press_with_and_without_detectable_repeat():
    r = keys.Repeats()
    assert r.press(70, 1000)
    assert not r.press(70, 1030) and not r.press(70, 1060)  # (detectable repeat: presses alone)
    r.release(70, 1100)
    assert r.press(70, 1300)  # (pressed again)
    r.release(70, 1330)
    assert not r.press(70, 1330)  # (a release and a press at the very same time: the server's repeat)
    r.release(70, 1400)
    assert r.press(71, 1400) and r.press(70, 1500)
    r.forget(71)  # (let go of while held: its release goes elsewhere)
    assert r.press(71, 1600)


class _Conn:
    """A fake connection: what the thread asks of `xlib.Connection` for its events and its grabs."""

    def __init__(self, refuse=()):
        self.lock = threading.RLock()
        self.dpy = 1
        self.root = 2
        self.calls: list[tuple] = []
        self.refuse = set(refuse)  # (what, code) the server refuses
        codes = {0xFF51: 113, 0xFF53: 114, 0x20: 65}
        self.x11 = SimpleNamespace(
            XAllowEvents=lambda dpy, mode, at: self.calls.append(("allow", mode, at)),
            XFlush=lambda dpy: None,
            XKeysymToKeycode=lambda dpy, keysym: codes.get(keysym, 0))

    def grab_key(self, code, mods, window, sync):
        self.calls.append(("grab key", code, mods, window, sync))
        return (xlib.BAD_ACCESS, ()) if ("key", code) in self.refuse else (0, (mods, mods | xlib.LOCK_MASK))

    def grab_button(self, button, mods, window):
        self.calls.append(("grab button", button, mods, window))
        return (xlib.BAD_ACCESS, ()) if ("button", button) in self.refuse else (0, (mods, mods | xlib.LOCK_MASK))

    def ungrab_key(self, code, sets, window):
        self.calls.append(("ungrab key", code, tuple(sets), window))

    def ungrab_button(self, button, sets, window):
        self.calls.append(("ungrab button", button, tuple(sets), window))


def _hooks(clock=lambda: 100.0):
    held = SimpleNamespace(change=3, change_at=99.5)
    turns = TurnKeys(secure=lambda: held, clock=clock)
    hooks = keys.Hooks(lambda: True, lambda: VIEWER, turns)
    return hooks, turns, held


def test_the_grabs_are_made_on_the_viewer_named_and_let_go_with_a_refusal_counted_and_logged_once(caplog):
    hooks, _turns, _held = _hooks()
    c = _Conn(refuse={("button", 6)})  # (another program's grab of the wheel's left tilt on the viewer's window)
    with caplog.at_level(logging.INFO, logger=keys.__name__):
        hooks._look(c)
        hooks._look(c)  # (made afresh: the old ones let go first)
    grabs = [call for call in c.calls if call[0].startswith("grab")]
    assert len(grabs) == 2 * (3 * 2 + 4 * 2)  # (the three keys this keyboard has, the wheel's four buttons)
    assert {call[1:] for call in grabs if call[0] == "grab key"} == {
        (code, mods, VIEWER, True) for code in (113, 114, 65) for mods in (0, xlib.SHIFT_MASK)}  # (synchronous)
    assert {call[1] for call in grabs if call[0] == "grab button"} == {4, 5, 6, 7}  # (never the first: a click)
    assert hooks.hooked and hooks.on == VIEWER and hooks.installs == 2 and hooks.refused == 4 and hooks.notices == 2
    assert hooks._codes == {113: 0x25, 114: 0x27, 65: 0x20}
    ungrabs = [call for call in c.calls if call[0].startswith("ungrab")]
    assert len(ungrabs) == 3 * 2 + 3 * 2  # (each grab made, with the modifier sets it gave)
    assert ("ungrab key", 113, (xlib.SHIFT_MASK, xlib.SHIFT_MASK | xlib.LOCK_MASK), VIEWER) in ungrabs
    lines = [r.getMessage() for r in caplog.records if "turn keys" in r.getMessage()]
    assert len(lines) == 1 and "2 of 14 refused (X error 10" in lines[0]
    hooks.viewer_root = lambda: 0  # (no viewer: every grab let go, none made)
    c.calls.clear()
    hooks._look(c)
    assert not hooks.hooked and hooks.on == 0 and not [call for call in c.calls if call[0].startswith("grab")]
    assert len(c.calls) == 3 * 2 + 3 * 2


def test_a_turn_key_and_a_wheel_tick_are_stamped_and_always_let_go_on_to_the_viewer():
    hooks, turns, held = _hooks()
    c = _Conn()
    hooks._codes = {113: 0x25, 65: 0x20}
    hooks._event(c, (xlib.KEY_PRESS, 113, 0, 5000))
    hooks._event(c, (xlib.KEY_PRESS, 65, xlib.SHIFT_MASK, 5010))  # (Shift+Space: a turn back)
    hooks._event(c, (xlib.BUTTON_PRESS, 5, 0, 5020))
    hooks._event(c, (xlib.BUTTON_PRESS, 4, xlib.CONTROL_MASK, 5030))  # (a zoom: no turn)
    taken = turns.take()
    assert [(t.by, t.key, t.held, t.still_ms) for t in taken] == [("key", "left", held, 500.0),
                                                                    ("key", "space", held, 500.0),
                                                                    ("wheel", "down", held, 500.0)]
    assert c.calls == [("allow", xlib.REPLAY_KEYBOARD, 5000), ("allow", xlib.REPLAY_KEYBOARD, 5010),
                       ("allow", xlib.REPLAY_POINTER, 5020), ("allow", xlib.REPLAY_POINTER, 5030)]
    assert turns.counters()["calls"] == 4 and turns.counters()["turns"] == 3 and turns.not_front == 0

    def broken(*_a, **_k):
        raise RuntimeError("a fault of the stamp's")

    turns.on_input = broken
    hooks._event(c, (xlib.KEY_PRESS, 113, 0, 5040))
    hooks.turns = None  # (the following ended meanwhile)
    hooks._event(c, (xlib.BUTTON_PRESS, 4, 0, 5050))
    assert c.calls[-2:] == [("allow", xlib.REPLAY_KEYBOARD, 5040), ("allow", xlib.REPLAY_POINTER, 5050)]
    assert turns.clicks == 0  # (no click is a turn input on X11: see the module)


def test_the_hooks_start_only_on_x11_and_the_windows_in_front_are_named_by_x11(monkeypatch):
    if not keys.ON_X11:
        assert REAL_START(keys.Hooks(lambda: True)) is False  # (Windows has its own)
    monkeypatch.setattr(keys.desktop, "foreground_window", lambda: 41)
    monkeypatch.setattr(keys.desktop, "program_window", lambda hwnd: {77: 40, 78: 0}.get(hwnd, 0))
    assert keys.foreground_root() == 41 and keys.root_of(77) == 40  # (a widget's window: its program's window)
    assert keys.root_of(78) == 78 and keys.root_of(0) == 0  # (X names none: the window itself)


def test_a_thread_s_waker_is_made_with_its_thread_alone(monkeypatch):
    """The turn keys', the window events' and the see-through window's `xlib.Waker` is made as their thread starts:
    one never started has no pipe to leave open, and a wake or a close of it writes and closes nothing."""
    made: list[int] = []
    monkeypatch.setattr(xlib, "Waker", lambda: made.append(1))
    hooks = keys.Hooks(lambda: True)
    hooks.refresh()
    hooks.stop()
    events = desktop.WindowEvents(None)
    events._poke()
    events.close()
    over = layer.SeeThrough()  # (hwnd 0: Windows' own poke posts to no window)
    over._poke()
    assert made == [] and hooks._waker is None and events._waker is None and over._waker is None


# ------------------------------------------------------------------ the layer's keys (on every system)
class _Lettering:
    """A fake lettering overlay: its grabs of keys on the root and the key events read."""

    def __init__(self, refuse=False):
        self.grabbed: dict[tuple[int, int], tuple[int, ...]] = {}
        self.calls: list[tuple] = []
        self.events: list[tuple[int, int, int, int]] = []
        self.remapped = False
        self.refuse = refuse
        self.codes = {0xFFBF: 68, 0xFF63: 118, ord("z"): 52}

    def grab_key(self, keysym, mods):
        code = self.codes.get(keysym, 0)
        self.calls.append(("grab", keysym, mods))
        if not code:
            return 0, layer.NO_KEY, ()
        if self.refuse:
            return code, xlib.BAD_ACCESS, ()
        sets = (mods, mods | xlib.LOCK_MASK, mods | 16, mods | 16 | xlib.LOCK_MASK)
        self.grabbed[(code, mods)] = sets
        return code, 0, sets

    def ungrab_key(self, code, sets):
        self.calls.append(("ungrab", code, tuple(sets)))
        self.grabbed = {k: v for k, v in self.grabbed.items() if k[0] != code}

    def key_events(self):
        out, self.events = self.events, []
        return out

    def numlock(self):
        return 16

    def close(self):
        pass


@pytest.fixture
def keyed(monkeypatch):
    """X11's see-through window with a fake lettering overlay (no thread, no X), the viewer in front."""
    front = [True]
    monkeypatch.setattr(layer, "viewer_in_front", lambda viewer: front[0] and viewer == VIEWER)
    over = layer.SeeThrough()
    over._poke = lambda: None  # (no thread to wake; nothing posted to a window of this machine's)
    over.hwnd = 9
    lettering = _Lettering()
    over._overlays = {"lettering": lettering}
    return SimpleNamespace(over=over, lettering=lettering, front=front)


def test_the_keys_of_the_actions_are_held_as_grabs_while_wanted_and_the_viewer_in_front(keyed):
    over, lettering = keyed.over, keyed.lettering
    over.set_key_specs({"show_translation": (0, 0x71), "translate": (shortcuts.MOD_BITS["Shift"], 0x71),
                        "page_undo": (shortcuts.MOD_BITS["Control"], ord("Z"))})
    over._key_tick(VIEWER)
    assert lettering.calls == [] and over.key_state("show_translation") == ""  # (not wanted yet)
    over.set_action_keys(True)
    over._key_tick(VIEWER)
    assert ("grab", 0xFFBF, 0) in lettering.calls and ("grab", 0xFFBF, xlib.SHIFT_MASK) in lettering.calls
    assert over.key_state("show_translation") == "held" and over.key_state("translate") == "held"
    assert over.key_state("page_undo") == ""  # (Undo's only while the page is edited)
    over.set_edit_keys(True)
    over._key_tick(VIEWER)
    assert ("grab", ord("z"), xlib.CONTROL_MASK) in lettering.calls and over.key_state("page_undo") == "held"
    keyed.front[0] = False  # (another program in front: the viewer's keys again)
    over._key_tick(VIEWER)
    assert lettering.grabbed == {} and over.key_state("show_translation") == ""
    assert over.counts["show_translation_released"] == 1 and over.counts["page_undo_released"] == 1


def test_a_press_of_a_key_held_is_its_action_once_whatever_the_locks_and_another_is_none(keyed):
    over, lettering = keyed.over, keyed.lettering
    over.set_key_specs({"show_translation": (0, 0x71), "translate": (shortcuts.MOD_BITS["Shift"], 0x71)})
    over.set_action_keys(True)
    over._key_tick(VIEWER)
    press, release = xlib.KEY_PRESS, xlib.KEY_RELEASE
    lettering.events = [(press, 68, 0, 100), (press, 68, 0, 130), (release, 68, 0, 160),  # (held: one press)
                        (press, 68, xlib.SHIFT_MASK | 16 | xlib.LOCK_MASK, 200), (release, 68, 0, 230),
                        (press, 68, xlib.CONTROL_MASK, 300), (release, 68, 0, 330),  # (Ctrl+F2: none held)
                        (press, 99, 0, 400)]
    over._key_pump()
    assert over.take_actions() == ["show_translation", "translate"] and over.counts["actions"] == 2


def test_a_key_another_program_holds_is_refused_and_a_new_keyboard_mapping_takes_the_keys_anew(keyed, caplog):
    over, lettering = keyed.over, keyed.lettering
    lettering.refuse = True
    over.set_key_specs({"open_menu": (shortcuts.MOD_BITS["Control"], 0x71)})
    over.set_action_keys(True)
    with caplog.at_level(logging.INFO, logger=layer._windows.__name__):
        over._key_tick(VIEWER)
        over._key_tick(VIEWER)
    assert over.key_state("open_menu") == "refused" and over.counts["open_menu_failed"] == 1  # (not at every look)
    lines = [r.getMessage() for r in caplog.records if "could not be taken" in r.getMessage()]
    assert len(lines) == 1 and "X error 10" in lines[0]
    lettering.refuse = False
    lettering.remapped = True  # (the keyboard's mapping changed: every key taken anew by its symbol)
    over._key_pump()
    over._key_tick(VIEWER)
    assert over.key_state("open_menu") == "held" and not lettering.remapped
    lettering.codes[0xFFBF] = 69
    lettering.remapped = True
    over._key_pump()
    over._key_tick(VIEWER)
    assert ("ungrab", 68, (xlib.CONTROL_MASK, xlib.CONTROL_MASK | xlib.LOCK_MASK, xlib.CONTROL_MASK | 16,
                           xlib.CONTROL_MASK | 16 | xlib.LOCK_MASK)) in lettering.calls
    assert list(lettering.grabbed) == [(69, xlib.CONTROL_MASK)] and over.key_state("open_menu") == "held"


# ------------------------------------------------------------------ on an X server: the grabs themselves
def _refused(window: int, key: int | None = None, button: int | None = None, mods: int = 0) -> bool:
    """Whether another client's grab of *key* (a keysym) or *button* with *mods* on *window* is refused now (an input
    a grab of TASlation's holds); one that was made is let go at once."""
    c = xlib.Connection()
    try:
        with c.lock:
            if key is not None:
                code = int(c.x11.XKeysymToKeycode(c.dpy, key))
                error, sets = c.grab_key(code, mods, window or c.root, False)
                if not error:
                    c.ungrab_key(code, sets, window or c.root)
            else:
                error, sets = c.grab_button(button, mods, window)
                if not error:
                    c.ungrab_button(button, sets, window)
            return error == xlib.BAD_ACCESS
    finally:
        c.close()


@needs_x
def test_the_turn_inputs_are_grabbed_on_the_viewer_s_window_and_let_go(standin):
    viewer = keys.root_of(standin.facts["canvas"])
    assert viewer == standin.window.hwnd  # (the program's window the canvas belongs to)
    turns = TurnKeys()
    hooks = keys.Hooks(lambda: True, lambda: viewer, turns)
    assert not _refused(viewer, key=0xFF51)
    assert REAL_START(hooks)
    try:
        assert _until(lambda: hooks.hooked), (hooks.refused, hooks.installs)
        assert hooks.on == viewer and hooks.refused == 0
        assert _refused(viewer, key=0xFF51) and _refused(viewer, key=0x20, mods=xlib.SHIFT_MASK)  # (Left, Shift+Space)
        assert _refused(viewer, button=5) and _refused(viewer, button=7, mods=xlib.SHIFT_MASK)  # (the wheel)
        assert not _refused(viewer, key=0xFF51, mods=xlib.CONTROL_MASK)  # (Ctrl+Left: the viewer's alone)
    finally:
        hooks.stop()
    assert not hooks.hooked and not _refused(viewer, key=0xFF51) and not _refused(viewer, button=5)


@needs_x
def test_the_keys_of_the_actions_are_grabbed_on_the_root_while_the_viewer_is_in_front(monkeypatch, see_through):
    over = see_through.over
    monkeypatch.setattr(layer, "viewer_in_front", lambda viewer: True)
    over.set_key_specs({"show_translation": (0, 0x71)})
    assert not _refused(0, key=0xFFBF)
    over.set_action_keys(True)
    assert _until(lambda: over.key_state("show_translation") == "held"), over.report_facts()["action_keys"]
    assert _refused(0, key=0xFFBF) and not _refused(0, key=0xFFBF, mods=xlib.CONTROL_MASK)  # (F2 alone: Ctrl+F2 not)
    over.set_action_keys(False)
    assert _until(lambda: over.key_state("show_translation") == "")
    assert not _refused(0, key=0xFFBF)
