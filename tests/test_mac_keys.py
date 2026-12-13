"""The keys of the actions on the page on a Mac (`ui.shortcuts`: `Action.mac_keys`, `mac_keyboard`, `for_keyboard`;
`capture.macos.keys`: `ActionKeys`, `letter_of`, `spec_key`; the macOS layer's `_take_key`, `_let_key`, `_pump`), on
every system with a Mac stood in (`shortcuts.mac_keyboard` True: conftest.py's `keys_of_windows` says Windows' for
every other test): the table's keys there and why, the rule a key on the page follows there, the keys as a Mac names
them, a Tk key press read there, the window's sentences that name a key in a Mac's words in every language and
Windows' byte for byte, a key of an action swallowed by the tap with its repeats and its key up and its press handed
to the layer's thread - and nothing else swallowed. No tap is made, no key is sent: the tap's events are stood in
(tests/test_macos_keys.py `FakeCG`; its runner test posts the keys to the runner's own stand-in)."""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from test_macos_keys import PID, VIEWER, FakeCG, _hooks

from taslation import capture
from taslation.capture import seethrough as windows_layer
from taslation.capture.macos import desktop, keys
from taslation.capture.macos import layer as mac_layer
from taslation.i18n import CATALOGS, FEATURES
from taslation.ui import see_edit, shortcuts
from taslation.ui.dialogs import help as help_dialog
from taslation.ui.dialogs import settings as settings_dialog
from taslation.ui.shortcuts import ACTIONS, PAGE_ACTIONS, REASONS, Keymap

MAC_TABLE = {"translate": "Control-Alt-t", "show_translation": "Control-Alt-s", "open_menu": "Control-Alt-m",
             "add_area": "Control-Alt-a", "drop_chosen": "Control-Alt-d", "page_undo": "Control-Alt-z",
             "page_redo": "Control-Alt-Shift-z"}
CONTROL, OPTION, SHIFT, COMMAND = keys.CONTROL, keys.OPTION, keys.SHIFT, keys.COMMAND
TK_CONTROL, TK_OPTION, TK_SHIFT, TK_COMMAND = 0x4, 0x10, 0x1, 0x8  # Tk's states on macOS (Option Mod2, Command Mod1)
# the names Windows' sentences give Insert and Delete in the window's languages (`locales`): none in a Mac's
WINDOWS_KEY_NAMES = re.compile(r"\b(Insert|Inser|Einfg|Ins|Delete|Suppr|Supr|Entf|Canc)\b")


@pytest.fixture
def a_mac(monkeypatch):
    monkeypatch.setattr(shortcuts, "mac_keyboard", lambda: True)


# ------------------------------------------------------------------ the table and its rule
def test_on_a_mac_the_keys_on_the_page_are_control_and_option_with_the_letter_of_the_action(a_mac):
    keymap = Keymap()
    assert {name: keymap.of(name)[0] for name in PAGE_ACTIONS} == MAC_TABLE
    for action in ACTIONS:  # (the dialogs' keys stay as they are: Tk's Control is the ⌃ key there)
        if not action.on_page:
            assert action.mac_keys is None and keymap.of(action.name) == action.keys
    for name, key in MAC_TABLE.items():
        assert keymap.problem(name, key) is None, name  # (each may be its own and is no other's)
    assert len(set(MAC_TABLE.values())) == len(MAC_TABLE)


def test_off_a_mac_the_table_is_windows_as_it_always_was():
    keymap = Keymap()
    assert [keymap.of(name)[0] for name in PAGE_ACTIONS] == ["Shift-F2", "F2", "Control-F2", "Insert", "Delete",
                                                             "Control-z", "Control-y"]
    assert all(shortcuts.for_keyboard(key) == key for key in shortcuts.MAC_KEYBOARD_TEXTS)


@pytest.mark.parametrize("key", ["F2", "Shift-F2", "Insert", "Delete", "Control-z", "Control-y", "Alt-t", "Control-t",
                                 "Control-Alt-F2", "Control-Alt-Up", "Control-Alt-1", "Control-Shift-t", "t"])
def test_on_a_mac_a_key_on_the_page_is_a_letter_with_control_and_option(a_mac, key):
    assert Keymap().why("translate", key) == ("mac_page", None)


def test_on_a_mac_any_letter_with_control_and_option_may_be_the_page_s_but_another_action_s(a_mac):
    keymap = Keymap()
    assert keymap.why("translate", "Control-Alt-q") is None and keymap.why("translate", "Control-Alt-Shift-q") is None
    assert keymap.why("translate", "Control-Alt-s") == ("taken", "show_translation")
    assert keymap.why("page_undo", "Control-Alt-Shift-z") == ("taken", "page_redo")
    # a dialog's keys keep their rules: Control alone with a letter there, never a plain key
    assert keymap.why("find", "Control-g") is None and keymap.why("find", "g") == ("plain", None)
    moved = keymap.with_key("translate", "Control-Alt-q")
    assert moved.of("translate") == ("Control-Alt-q",) and moved.own == {"translate": ("Control-Alt-q",)}


def test_on_a_mac_a_keymap_file_keeps_a_mac_s_key_and_leaves_out_a_key_of_windows(a_mac, tmp_path):
    Keymap({"translate": ("Control-Alt-q",), "show_translation": ("F4",)}).save(tmp_path)
    loaded = Keymap.load(tmp_path)
    assert loaded.of("translate") == ("Control-Alt-q",) and loaded.of("show_translation") == ()


def test_on_a_mac_the_page_s_keys_reach_the_layer_as_letters_with_control_and_option(a_mac):
    specs = Keymap().page_specs()
    taken = {name: keys.spec_key(*spec) for name, spec in specs.items()}
    assert taken == {"translate": ("t", CONTROL | OPTION), "show_translation": ("s", CONTROL | OPTION),
                     "open_menu": ("m", CONTROL | OPTION), "add_area": ("a", CONTROL | OPTION),
                     "drop_chosen": ("d", CONTROL | OPTION), "page_undo": ("z", CONTROL | OPTION),
                     "page_redo": ("z", CONTROL | OPTION | SHIFT)}
    assert keys.spec_key(0, 0x2D) is None  # (Insert: no Mac's key)
    assert keys.spec_key(0x0004, 0x54) is None  # (Shift+T alone: neither Control nor Option)
    assert keys.spec_key(0x0003, 0x71) is None  # (an F key: no letter)


# ------------------------------------------------------------------ the keys as a Mac names them
def test_on_a_mac_a_key_is_named_with_a_mac_s_symbols_and_a_menu_has_tk_s_words_for_it(a_mac):
    named = {key: shortcuts.key_text(key) for key in ("Control-Alt-t", "Control-Alt-Shift-z", "Alt-Up",
                                                      "Control-Return", "F5", "Escape", "Control-Shift-c", "Delete")}
    assert named == {"Control-Alt-t": "⌃⌥T", "Control-Alt-Shift-z": "⌃⌥⇧Z", "Alt-Up": "⌥↑", "Control-Return": "⌃↩",
                     "F5": "F5", "Escape": "⎋", "Control-Shift-c": "⌃⇧C", "Delete": "⌦"}
    assert shortcuts.accelerator("translate") == "Control-Option-t"
    assert shortcuts.accelerator("page_redo") == "Control-Option-Shift-z"
    assert shortcuts.accelerator("translate", "refused") == "⌃⌥T (not available)"
    assert shortcuts.with_keys("Region editor: save and go to the next region", "editor_next").endswith("(⌥↓)")


def test_off_a_mac_a_key_is_named_as_it_always_was():
    assert shortcuts.key_text("Control-Shift-z") == "Ctrl+Shift+Z" and shortcuts.accelerator("translate") == "Shift+F2"


@pytest.mark.parametrize("event, key", [
    (dict(keysym="dagger", char="\x14", state=TK_CONTROL | TK_OPTION, keycode=(0x11 << 24) | 0x2020), "Control-Alt-t"),
    (dict(keysym="dagger", char="†", state=TK_CONTROL | TK_OPTION, keycode=(0x11 << 24) | 0x2020), "Control-Alt-t"),
    (dict(keysym="t", char="", state=TK_CONTROL | TK_OPTION, keycode=0), "Control-Alt-t"),
    (dict(keysym="Z", char="\x1a", state=TK_CONTROL | TK_OPTION | TK_SHIFT, keycode=0), "Control-Alt-Shift-z"),
    (dict(keysym="z", char="\x1a", state=TK_CONTROL, keycode=0), "Control-z"),
    (dict(keysym="t", char="t", state=TK_COMMAND | TK_CONTROL | TK_OPTION, keycode=0), None),  # (⌘: none of ours)
    (dict(keysym="Up", char="", state=TK_OPTION, keycode=0), "Alt-Up"),
    (dict(keysym="Option_L", char="", state=TK_OPTION, keycode=0), None)])
def test_on_a_mac_a_key_pressed_in_the_shortcut_keys_dialog_is_read_by_its_letter(a_mac, event, key):
    assert shortcuts.key_of_event(SimpleNamespace(**event)) == key


# ------------------------------------------------------------------ the window's sentences
def test_every_mac_sentence_stands_for_one_the_window_says_and_names_a_mac_s_keys():
    shown = {p for _heading, paragraphs in help_dialog.TOPICS for p in paragraphs}
    shown |= {settings_dialog.ADD_KEY_TIP, see_edit.EDIT_ON}
    said = shown | {text for _log, text in REASONS.values()}
    for windows, mac in shortcuts.MAC_KEYBOARD_TEXTS.items():
        assert windows in said, windows  # (Windows' sentence as the window says it: changed on one side alone if not)
        assert windows != mac and not WINDOWS_KEY_NAMES.search(mac) and re.search("[⌃⌥]|macOS", mac), mac
        assert "Ctrl" not in mac and "Alt" not in mac, mac
    # the help's, the tips' and the status line's sentences that name Insert or Delete as a key on the page are all
    # there (the reasons of Windows' rule are never said on a Mac: it has its own, "mac_page")
    naming = {p for p in shown if re.search(r"\b(Insert|press Delete|and Delete)\b", p)}
    assert len(naming) == 5 and naming <= set(shortcuts.MAC_KEYBOARD_TEXTS), sorted(naming)


def test_a_mac_s_sentences_are_in_every_language_with_a_mac_s_keys_and_their_placeholders(a_mac):
    texts = FEATURES["mac_keys"]
    wanted = set(shortcuts.MAC_KEYBOARD_TEXTS.values()) | {REASONS["mac_page"][1]}
    assert set(texts) == wanted
    for english, translations in texts.items():
        assert len(translations) == 16, english
        for code, text in translations.items():
            assert CATALOGS[code][english] == text
            assert set(re.findall(r"{\w+}", text)) == set(re.findall(r"{\w+}", english)), (code, english)
            assert not WINDOWS_KEY_NAMES.search(text) and re.search("[⌃⌥]|macOS", text), (code, text)
            for symbol in ("⌃⌥A", "⌃⌥D"):
                assert (symbol in english) == (symbol in text), (code, symbol, text)


def test_on_a_mac_the_window_says_a_mac_s_sentence_and_elsewhere_windows_byte_for_byte(monkeypatch):
    windows = {key: CATALOGS["de"][key] for key in shortcuts.MAC_KEYBOARD_TEXTS}
    for key, text in windows.items():
        assert shortcuts.for_keyboard(key) == key and CATALOGS["de"][shortcuts.for_keyboard(key)] == text
    monkeypatch.setattr(shortcuts, "mac_keyboard", lambda: True)
    for key, mac in shortcuts.MAC_KEYBOARD_TEXTS.items():
        assert shortcuts.for_keyboard(key) == mac
    assert shortcuts.for_keyboard("Translate") == "Translate"  # (a sentence that names no key: the same)
    keymap = Keymap()
    assert keymap.problem_text("translate", "F2") == REASONS["mac_page"][1].format(key="F2")
    assert keymap.problem_text("find", "Tab") == "⇥ is a key of macOS."


# ------------------------------------------------------------------ the tap: a key of an action swallowed
def test_a_key_s_letter_is_the_layout_s_and_else_its_place():
    assert keys.letter_of("\x14", 0x00) == "t"  # (Control: a control character, whatever the place)
    assert keys.letter_of("T", 0x00) == "t" and keys.letter_of("q", 0x0C) == "q"
    assert keys.letter_of("†", 0x11) == "t" and keys.letter_of("", 0x06) == "z"  # (Option's character: the place)
    assert keys.letter_of("é", 0x13) is None and keys.letter_of("", 0x7B) is None  # (no letter's key)
    assert len(set(keys.ANSI_LETTERS.values())) == 26 and set(keys.ANSI_LETTERS.values()) == set(shortcuts.MAC_LETTERS)
    # (the window's code asks the table through the seam: tests/test_capture_seam.py)
    assert capture.mac_letter_at(0x11) == "t" and capture.mac_letter_at(0x7B) is None


def _taker(pressed=None) -> keys.ActionKeys:
    taker = keys.ActionKeys(pressed)
    taker.viewer, taker.pid = VIEWER, PID
    return taker


def test_a_key_held_is_swallowed_with_its_repeats_and_its_key_up_and_its_press_queued_once():
    calls: list[int] = []
    taker = _taker(lambda: calls.append(1))
    asked: list[int] = []

    def letter(found="t"):
        return lambda: asked.append(1) or found

    taker.take(7, "t", CONTROL | OPTION)
    taker.take(8, "z", CONTROL | OPTION | SHIFT)
    flags = CONTROL | OPTION | 0x10000 | 0x100  # (Caps Lock and a device's bits aside)
    assert taker.on_key(True, 0x11, flags, False, PID, letter())  # (⌃⌥T to the viewer: a press)
    assert taker.on_key(True, 0x11, flags, True, PID, letter())  # (its auto-repeat: swallowed, no press)
    assert taker.on_key(False, 0x11, 0, False, PID, letter())  # (its key up: swallowed)
    assert not taker.on_key(False, 0x11, 0, False, PID, letter())  # (the next key up of it: not ours)
    assert taker.presses() == [7] and taker.presses() == [] and calls == [1]
    assert taker.counts == {"pressed": 1, "repeats": 1, "released": 1} and len(asked) == 1
    assert taker.on_key(True, 0x06, CONTROL | OPTION | SHIFT, False, PID, letter("z"))  # (⌃⌥⇧Z)
    assert taker.presses() == [8]
    # given on: other modifiers (the letter not even read), another letter, another process, no letter
    asked.clear()
    assert not taker.on_key(True, 0x11, CONTROL, False, PID, letter())
    assert not taker.on_key(True, 0x11, CONTROL | OPTION | COMMAND, False, PID, letter())
    assert not taker.on_key(True, 0x11, OPTION, False, PID, letter()) and asked == []
    assert not taker.on_key(True, 0x0C, CONTROL | OPTION, False, PID, letter("q"))
    assert not taker.on_key(True, 0x11, CONTROL | OPTION, False, 99, letter())
    assert not taker.on_key(True, 0x7B, CONTROL | OPTION, False, PID, letter(None))
    assert taker.presses() == []


def test_a_key_let_go_of_keeps_its_key_up_swallowed_and_a_key_up_missed_is_forgotten():
    taker = _taker()
    taker.take(7, "t", CONTROL | OPTION)
    assert taker.on_key(True, 0x11, CONTROL | OPTION, False, PID, lambda: "t")
    taker.let(7)  # (the viewer no longer in front, say, with the key still down)
    assert taker.on_key(True, 0x11, CONTROL | OPTION, True, PID, lambda: "t")  # (its repeat: still not the viewer's)
    assert taker.on_key(False, 0x11, 0, False, PID, lambda: "t")  # (nor its key up: the viewer never had its down)
    assert not taker.on_key(True, 0x11, CONTROL | OPTION, False, PID, lambda: "t")  # (let go of: the viewer's)
    taker.take(7, "t", CONTROL | OPTION)
    assert taker.on_key(True, 0x11, CONTROL | OPTION, False, PID, lambda: "t")
    # its key up missed (the tap disabled meanwhile): the next key down of that key that is no key held forgets it,
    # and its own key up goes on to the viewer
    assert not taker.on_key(True, 0x11, 0, False, PID, lambda: "t")
    assert not taker.on_key(False, 0x11, 0, False, PID, lambda: "t")


def test_the_own_tap_is_wanted_while_a_key_is_held_and_no_following_tap_is_enabled(monkeypatch):
    taker = _taker()
    assert not taker.tap_wanted()
    taker.take(7, "t", CONTROL | OPTION)
    assert taker.tap_wanted() and taker._tap is None  # (no tap started here: the tests' fixture, or not macOS)
    following = keys.Hooks(lambda: True, lambda: VIEWER, keys.TurnKeys())
    monkeypatch.setattr(keys, "_FOLLOWING", [following])
    assert taker.tap_wanted()  # (the following tap not enabled: the own one is)
    following.hooked = True
    assert not taker.tap_wanted()  # (the following tap sees the keys first)
    taker.close()
    assert taker.held() == {} and taker not in keys._TAKERS


def test_the_tap_swallows_a_key_held_and_gives_every_other_event_on(monkeypatch):
    t_down, t_up, right, plain_t = 1, 2, 3, 4
    events = {t_down: {keys.KEYCODE: 0x11, keys.TARGET_PID: PID, "flags": CONTROL | OPTION, "chars": "\x14"},
              t_up: {keys.KEYCODE: 0x11, keys.TARGET_PID: PID, "chars": "t"},
              right: {keys.KEYCODE: 0x7C, keys.TARGET_PID: PID},
              plain_t: {keys.KEYCODE: 0x11, keys.TARGET_PID: PID, "chars": "t"}}
    hooks, turns, _held = _hooks(events)
    taker = _taker()
    monkeypatch.setattr(keys, "_TAKERS", [taker])
    taker.take(7, "t", CONTROL | OPTION)
    assert hooks._on_event(None, keys.KEY_DOWN, t_down, None) is None  # (swallowed: NULL given back)
    assert hooks._on_event(None, keys.KEY_UP, t_up, None) is None
    assert hooks._on_event(None, keys.KEY_DOWN, right, None) == right  # (a turn key: given on, a turn)
    assert hooks._on_event(None, keys.KEY_UP, right, None) == right
    assert hooks._on_event(None, keys.KEY_DOWN, plain_t, None) == plain_t  # (T alone: the viewer's)
    assert hooks._on_event(None, keys.KEY_UP, plain_t, None) == plain_t
    assert taker.presses() == [7] and hooks.taken == 2
    assert [(t.by, t.key) for t in turns.take()] == [("key", "right")]
    taker.close()
    hooks.turns = None  # (the keys' own tap: no turn, the same keys)
    taker2 = _taker()
    monkeypatch.setattr(keys, "_TAKERS", [taker2])
    taker2.take(9, "t", CONTROL | OPTION)
    assert hooks._on_event(None, keys.KEY_DOWN, t_down, None) is None and taker2.presses() == [9]


def test_the_tap_gives_the_keys_it_does_not_take_on_as_they_came_writing_nothing_to_them(monkeypatch):
    """The keys' own tap (no following of the turns, as in the runner's test of tests/test_macos_keys.py) given ⌃⌥T held,
    then ⌃T and the right arrow as macOS hands them to it: ⌃⌥T swallowed, the others given on as the very events, none
    of their flags, type or fields written - a modifier they carry is the one they came with and none is added or
    left on, the right arrow's numeric pad and function bits kept. (The right arrow posted after ⌃T that never reached
    the runner's stand-in, ci/linux-55 and 58, was not changed on the tap's way.)"""
    arrow_bits = 0x800000 | 0x200000  # (kCGEventFlagMaskSecondaryFn, ...NumericPad: an arrow key's)
    combo_down, combo_up, ctrl_down, ctrl_up, right_down, right_up = 1, 2, 3, 4, 5, 6
    events = {combo_down: {keys.KEYCODE: 0x11, keys.TARGET_PID: PID, "flags": CONTROL | OPTION, "chars": "\x14"},
              combo_up: {keys.KEYCODE: 0x11, keys.TARGET_PID: PID, "flags": CONTROL | OPTION, "chars": "\x14"},
              ctrl_down: {keys.KEYCODE: 0x11, keys.TARGET_PID: PID, "flags": CONTROL, "chars": "\x14"},
              ctrl_up: {keys.KEYCODE: 0x11, keys.TARGET_PID: PID, "flags": CONTROL, "chars": "\x14"},
              right_down: {keys.KEYCODE: 0x7C, keys.TARGET_PID: PID, "flags": arrow_bits},
              right_up: {keys.KEYCODE: 0x7C, keys.TARGET_PID: PID, "flags": arrow_bits}}
    flags_before = {event: dict(fields) for event, fields in events.items()}
    hooks, _turns, _held = _hooks(events)
    hooks.turns = None  # (the keys' own tap)
    taker = _taker()
    monkeypatch.setattr(keys, "_TAKERS", [taker])
    taker.take(7, "t", CONTROL | OPTION)
    assert hooks._on_event(None, keys.KEY_DOWN, combo_down, None) is None  # (swallowed)
    assert hooks._on_event(None, keys.KEY_UP, combo_up, None) is None
    for event, kind in ((ctrl_down, keys.KEY_DOWN), (ctrl_up, keys.KEY_UP), (right_down, keys.KEY_DOWN),
                        (right_up, keys.KEY_UP)):
        assert hooks._on_event(None, kind, event, None) == event  # (the very event given on)
    assert hooks._cg.written == [] and events == flags_before  # (nothing written to any event: read alone)
    assert hooks.taken == 2 and taker.presses() == [7]
    taker.close()


# ------------------------------------------------------------------ the layer: Windows' hot keys on the tap
def test_the_layer_holds_the_keys_while_the_viewer_is_in_front_and_does_their_presses(monkeypatch, a_mac):
    monkeypatch.setattr(mac_layer, "viewer_in_front", lambda viewer: viewer == VIEWER)
    monkeypatch.setattr(desktop, "window_pid", lambda hwnd: {VIEWER: PID}.get(hwnd, 0))
    see = mac_layer.SeeThrough()
    see.hwnd = 900  # (its window made: the class's test needs no window server)
    see.set_key_specs(Keymap().page_specs())
    see.set_add_key(True)
    see.set_action_keys(True)
    see._key_tick(VIEWER)
    held = see._action_keys.held()
    assert sorted(held.values()) == [("a", CONTROL | OPTION), ("m", CONTROL | OPTION), ("s", CONTROL | OPTION),
                                     ("t", CONTROL | OPTION)]
    assert see.key_state("translate") == "held" and see.key_state("page_undo") == ""  # (not editing: not held)
    assert see._action_keys.pid == PID
    taker = see._action_keys
    assert taker.on_key(True, 0x11, CONTROL | OPTION, False, PID, lambda: "t")  # (⌃⌥T: Translate)
    assert taker.on_key(True, 0x00, CONTROL | OPTION, False, PID, lambda: "a")  # (⌃⌥A: Add a place to translate)
    see._pump()
    assert see.take_actions() == ["translate"] and len(see.take_keys()) == 1
    see._key_tick(0)  # (the viewer no longer in front: every key let go of)
    assert see._action_keys.held() == {} and see.key_state("translate") == ""
    see.set_key_specs({"translate": (0, 0x71)})  # (a key of Windows' - F2 - no Mac's key stands for)
    see._key_tick(VIEWER)
    assert see.key_state("translate") == "refused" and see.counts["translate_failed"] == 1
    see._action_keys.close()


def test_the_layer_s_keys_are_windows_class_s_own_with_the_tap_in_place_of_registerhotkey():
    for name in ("_take_key", "_let_key", "_key_tick", "_hot_keys_here"):
        assert name in mac_layer.SeeThrough.__dict__, name
    assert mac_layer.SeeThrough._hot_key is windows_layer.SeeThrough._hot_key  # (the presses: Windows' own)
    assert mac_layer.SeeThrough._hold_key is windows_layer.SeeThrough._hold_key


def test_the_fake_core_graphics_reads_the_layout_s_characters():
    cg = FakeCG({1: {"chars": "\x14"}})
    hooks, _turns, _held = _hooks()
    hooks._cg = cg
    assert hooks._chars(1) == "\x14"
