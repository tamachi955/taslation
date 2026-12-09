"""TASlation's keys in one table (`ui.shortcuts`): on the page (Translate, Show translation, Open the menu, Add a place
to translate, Drop the chosen regions: hot keys while the viewer is in front), in Find and replace (Undo, Redo, Find)
and in the region editor (Copy format, Paste format, Previous, Next). The table's keys bound as they always were, the
defaults on the page none of the browsers' keys, a key named as the keyboard does, what a key may not be (in a dialog,
on the page) and why in the window's language, a key as Windows' RegisterHotKey takes it, a key press read, the reader's
keys kept in the state folder (only those that differ; unknown actions left out), the keys bound on a dialog but left to
its text boxes where they edit with them, and what a menu shows beside an entry."""

from __future__ import annotations

import json
import tkinter as tk

import pytest

from taslation.i18n import FEATURE_LANGUAGES, set_language
from taslation.ui import shortcuts
from taslation.ui.shortcuts import ACTIONS, BY_NAME, Keymap, key_text, normal, sequences


@pytest.fixture(autouse=True)
def table_keys_in_force():
    shortcuts.set_current(Keymap())
    yield
    shortcuts.set_current(Keymap())


# ------------------------------------------------------------------ the table
def test_every_action_is_named_in_every_language():
    from taslation import i18n
    from taslation.locales.keys import KEYS

    assert [a.name for a in ACTIONS] == ["translate", "show_translation", "open_menu", "add_area", "drop_chosen",
                                         "page_undo", "page_redo", "undo", "redo", "find", "copy_format",
                                         "paste_format", "editor_previous", "editor_next"]
    assert [a.where for a in ACTIONS] == [shortcuts.ON_PAGE] * 7 + [shortcuts.FIND_REPLACE] * 3 + [
        shortcuts.REGION_EDITOR] * 4
    assert shortcuts.PAGE_ACTIONS == ("translate", "show_translation", "open_menu", "add_area", "drop_chosen",
                                      "page_undo", "page_redo")
    words = [a.label for a in ACTIONS] + [shortcuts.ON_PAGE, shortcuts.FIND_REPLACE, shortcuts.REGION_EDITOR,
                                          shortcuts.NOT_AVAILABLE] + [text for _log, text in shortcuts.REASONS.values()]
    for english in words:
        homes = [found for found in i18n.FEATURES.values() if english in found]
        assert english in KEYS or (homes and sorted(homes[0][english]) == sorted(FEATURE_LANGUAGES)), english


def test_the_table_s_keys_are_bound_as_they_always_were():
    keymap = Keymap()
    bound = {a.name: [s for key in keymap.of(a.name) for s in sequences(key)] for a in ACTIONS}
    assert bound == {"translate": ["<Shift-F2>"], "show_translation": ["<F2>"], "open_menu": ["<Control-F2>"],
                     "add_area": ["<Insert>"], "drop_chosen": ["<Delete>"],
                     "page_undo": ["<Control-Key-z>", "<Control-Lock-Key-Z>"],
                     "page_redo": ["<Control-Key-y>", "<Control-Lock-Key-Y>"],
                     "undo": ["<Control-Key-z>", "<Control-Lock-Key-Z>"],
                     "redo": ["<Control-Key-y>", "<Control-Lock-Key-Y>", "<Control-Key-Z>", "<Control-Shift-Key-z>"],
                     "find": ["<Control-Key-f>", "<Control-Lock-Key-F>"],
                     "copy_format": ["<Control-Key-C>", "<Control-Shift-Key-c>"],
                     "paste_format": ["<Control-Key-V>", "<Control-Shift-Key-v>"],
                     "editor_previous": ["<Alt-Up>"], "editor_next": ["<Alt-Down>"]}
    assert all(keymap.problem(a.name, key) is None for a in ACTIONS for key in a.keys)


def test_the_editor_s_keys_and_the_formats_keys_are_apart_and_each_refused_to_the_other():
    keymap = Keymap()
    assert keymap.owner("Alt-Down") == "editor_next" and keymap.owner("Control-Shift-c") == "copy_format"
    assert keymap.owner("Control-c") is None  # (the boxes' own Ctrl+C: no action's)
    assert "already the key of paste_format" in keymap.problem("editor_next", "Control-Shift-v")
    assert "already the key of editor_next" in keymap.with_key("editor_next", "Alt-n").problem("copy_format", "Alt-n")
    assert keymap.problem("editor_next", "Alt-n") is None and keymap.problem("editor_next", "F8") is None
    assert "plain key" in keymap.problem("editor_next", "Down")  # its text box would take it
    assert "plain key" in keymap.problem("copy_format", "c")
    assert "editing the text" in keymap.problem("editor_next", "Control-v")
    assert keymap.problem("editor_next", "F1") is None


def test_a_key_is_bound_in_both_cases_and_with_the_keypad_s_enter():
    assert sequences("1") == ["<Key-1>"] and sequences("t") == ["<Key-t>", "<Key-T>"]
    # Caps Lock turns the letter: Ctrl+Z and Ctrl+Shift+Z are told apart with it on too
    assert sequences("Control-z") == ["<Control-Key-z>", "<Control-Lock-Key-Z>"]
    assert sequences("Control-Shift-z") == ["<Control-Key-Z>", "<Control-Shift-Key-z>"]
    assert normal("Shift-Control-Z") == "Control-Shift-z" and sequences("Alt-F2") == ["<Alt-F2>"]
    assert normal("KP_Enter") == "Return" and sequences("Return") == ["<Return>", "<KP_Enter>"]
    assert normal("T") == "t" and normal("Shift-t") == "t"  # (Shift belongs to a letter only with Ctrl or Alt)


def test_a_key_is_named_as_the_keyboard_names_it_in_the_window_s_language():
    assert [key_text(k) for k in ("Control-Shift-z", "Return", "t", "Delete", "Prior", "Left", "Alt-F4")] == [
        "Ctrl+Shift+Z", "Enter", "T", "Del", "Page Up", "←", "Alt+F4"]
    assert shortcuts.keys_text(("F5", "Control-r")) == "F5, Ctrl+R" and shortcuts.keys_text(()) == ""
    set_language("de")
    try:
        assert key_text("Control-z") == "Strg+Z" and key_text("Delete") == "Entf"
    finally:
        set_language("en")


@pytest.mark.parametrize("name, key, why", [
    ("copy_format", "Escape", "Esc closes the dialogs"), ("copy_format", "Tab", "the system's own key"),
    ("editor_next", "F10", "the system's own key"), ("editor_next", "Alt-F4", "the system's own key"),
    ("editor_next", "s", "plain key"), ("copy_format", "Control-c", "editing the text"),
    ("paste_format", "Control-x", "editing the text"), ("editor_next", "Alt-Up", "already the key of editor_previous")])
def test_what_a_key_may_not_be(name, key, why):
    assert why in Keymap().problem(name, key)


@pytest.mark.parametrize("system", ("windows", "linux", "macos"))
def test_the_system_s_own_keys_are_said_by_system(monkeypatch, system):
    """A key the system keeps for itself (`shortcuts.system_key`), in the Shortcut keys dialog's words: Windows' as
    ever; the desktop's on Linux (Tab, F10, Alt+F4: the same keys, no Windows named, `systemtexts.WORDS`); macOS's on
    a Mac - Tab and macOS's own shortcuts (Mission Control, the Spaces, Show Desktop, the input sources, the keyboard's
    focus), not Windows' F10 and Alt+F4 there - in every language."""
    from taslation import osys
    from taslation.i18n import CATALOGS
    from taslation.systemtexts import WINDOWS_WORDS, WORDS

    monkeypatch.setattr(osys, "family", lambda platform=None: system)
    monkeypatch.setattr(shortcuts, "mac_keyboard", lambda: system == "macos")  # (conftest.py says Windows' keys)
    keymap = Keymap()
    windows_text = shortcuts.REASONS["windows"][1]
    if system == "macos":
        for key in ("Tab", "Control-Up", "Control-Right", "F11", "Control-F2", "Control-space", "Control-Alt-space"):
            assert keymap.why("copy_format", key) == ("windows", None), key
            assert keymap.problem_text("copy_format", key) == f"{key_text(key)} is a key of macOS.", key
        for key in ("F10", "Alt-F4"):  # (nothing of macOS's: a dialog may have them)
            assert keymap.why("copy_format", key) is None, key
        return
    for key in ("Tab", "F10", "Alt-F4"):
        assert keymap.why("copy_format", key) == ("windows", None), key
    assert keymap.why("copy_format", "Control-Up") is None and keymap.why("copy_format", "F11") is None
    said = keymap.problem_text("copy_format", "Alt-F4")
    if system == "windows":
        assert said == "Alt+F4 is a key of Windows."
        return
    assert said == WORDS[windows_text].format(key="Alt+F4") and not WINDOWS_WORDS.search(said)
    assert keymap.problem_text("translate", "Alt-F4") == said  # (on the page: Alt+F4 alone, the same words)
    for lang, texts in CATALOGS.items():
        if lang == "en":
            continue
        set_language(lang)
        try:
            text = keymap.problem_text("copy_format", "Tab")
            assert text == texts[WORDS[windows_text]].format(key=key_text("Tab")) and not WINDOWS_WORDS.search(text)
        finally:
            set_language("en")


def test_an_editor_key_may_be_an_f_key_or_with_ctrl_or_alt():
    keymap = Keymap()
    assert keymap.problem("editor_next", "F4") is None and keymap.problem("editor_next", "Alt-s") is None
    assert keymap.problem("editor_previous", "Control-comma") is None
    assert keymap.problem("copy_format", "Control-Alt-c") is None  # (not the boxes' Ctrl+C)


# ------------------------------------------------------------------ the keymap and its file
def test_the_keymap_keeps_what_differs_from_the_table_and_its_file_holds_that_alone(tmp_path):
    keymap = Keymap().with_key("copy_format", "F6").with_key("editor_next", "Alt-n").with_key("paste_format", None)
    assert keymap.of("copy_format") == ("F6",) and keymap.of("paste_format") == () and keymap.customised
    assert keymap.shown("copy_format") == "F6" and keymap.shown("paste_format") == ""
    assert keymap.owner("Alt-n") == "editor_next"
    assert keymap.with_default("copy_format").of("copy_format") == ("Control-Shift-c",)
    assert Keymap().with_key("copy_format", "Control-Shift-C") == Keymap() and not Keymap.reset().customised
    path = keymap.save(tmp_path)
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "keys": {"copy_format": ["F6"], "editor_next": ["Alt-n"], "paste_format": []}}
    assert Keymap.load(tmp_path) == keymap


def test_a_damaged_file_or_a_key_that_cannot_be_is_left_out(tmp_path):
    assert Keymap.load(tmp_path) == Keymap()  # no file
    (tmp_path / shortcuts.SHORTCUTS_FILE).write_text("{not json", encoding="utf-8")
    assert Keymap.load(tmp_path) == Keymap()
    (tmp_path / shortcuts.SHORTCUTS_FILE).write_text(json.dumps(["not", "a", "table"]), encoding="utf-8")
    assert Keymap.load(tmp_path) == Keymap()
    (tmp_path / shortcuts.SHORTCUTS_FILE).write_text(json.dumps({"keys": {
        "editor_next": ["Alt-Up"], "editor_previous": ["F6"], "copy_format": ["Left"], "gone": ["F7"],
        "paste_format": "x"}}), encoding="utf-8")
    keymap = Keymap.load(tmp_path)  # Alt+Up moved: the keys let go first
    assert keymap.of("editor_next") == ("Alt-Up",) and keymap.of("editor_previous") == ("F6",)
    assert keymap.of("copy_format") == () and keymap.of("paste_format") == ("Control-Shift-v",)


def test_the_keys_an_earlier_version_kept_for_actions_this_one_has_not_are_left_out(tmp_path):
    (tmp_path / shortcuts.SHORTCUTS_FILE).write_text(json.dumps({"keys": {
        "read_whole_book": ["Control-b"], "translate_now": ["F6"], "reading_mode": [], "copy_format": ["F6"]}}),
        encoding="utf-8")
    keymap = Keymap.load(tmp_path)
    assert not {"read_whole_book", "translate_now", "reading_mode"} & set(BY_NAME) and keymap.owner("Control-b") is None
    assert keymap == Keymap().with_key("copy_format", "F6") and keymap.of("copy_format") == ("F6",)


# ------------------------------------------------------------------ on a dialog
def test_a_dialog_binds_its_keys_on_its_widgets_and_its_buttons_name_them(hidden_root):
    window, text = tk.Frame(hidden_root), tk.Text(hidden_root)
    calls = []
    handlers = {"editor_previous": lambda e: calls.append("previous"), "editor_next": lambda e: calls.append("next")}
    shortcuts.bind_on((window, text), Keymap(), handlers)
    assert set(window.bind()) == set(text.bind()) == {"<Alt-Key-Up>", "<Alt-Key-Down>"}
    keymap = Keymap().with_key("editor_next", "F8").with_key("editor_previous", None)
    other = tk.Frame(hidden_root)
    shortcuts.bind_on((other,), keymap, handlers)
    assert set(other.bind()) == {"<Key-F8>"}
    assert shortcuts.with_keys("Previous", "editor_previous") == "Previous (Alt+↑)"
    assert shortcuts.with_keys("Next", "editor_next", keymap) == "Next (F8)"
    assert shortcuts.with_keys("Previous", "editor_previous", keymap) == "Previous"  # no key: the label alone
    shortcuts.set_current(keymap)  # the reader's keys, in force for the dialogs made from now on
    assert shortcuts.with_keys("Next", "editor_next") == "Next (F8)"


def test_the_buttons_name_the_keys_in_the_window_s_language():
    from taslation.i18n import _

    set_language("de")
    try:
        shown = key_text("Control-Shift-c")
        assert shown.startswith("Strg+") and shown.endswith("+C")
        assert shortcuts.with_keys("Copy format", "copy_format") == f"{_('Copy format')} ({shown})"
        assert _("Copy format") != "Copy format"
    finally:
        set_language("en")


# ------------------------------------------------------------------ the keys on the page
def test_the_keys_on_the_page_at_first_are_none_of_the_browsers_keys():
    """The defaults on the page: the F2 family (F2, Shift+F2, Ctrl+F2) - no browser of Chrome, Edge and Firefox takes
    F2 -, Insert and Delete alone, as before. None is a plain letter, digit, arrow, space or page key, none has Ctrl
    and Alt together, none is F1, F3, F5, F6, F7, F10, F11 or F12; each is what the table's rules let a reader choose
    too, and each one key alone. Undo and Redo (`EDITING_ACTIONS`, held only while the page is edited) keep the keys
    every editor has, Ctrl+Z and Ctrl+Y: theirs again after another key, no other action's on the page."""
    keymap = Keymap()
    plain = {"space", "Prior", "Next", "Home", "End", "Up", "Down", "Left", "Right", "Return", "Tab", "BackSpace"}
    assert shortcuts.EDITING_ACTIONS == ("page_undo", "page_redo")
    assert [keymap.of(n) for n in shortcuts.EDITING_ACTIONS] == [("Control-z",), ("Control-y",)]
    for name in shortcuts.EDITING_ACTIONS:
        (key,) = keymap.of(name)
        assert keymap.with_key(name, "F8").problem(name, key) is None  # (its own again)
        assert "the viewer's or the browsers'" in keymap.problem("translate", key)
    for name in (n for n in shortcuts.PAGE_ACTIONS if n not in shortcuts.EDITING_ACTIONS):
        (key,) = keymap.of(name)
        mods, base = shortcuts.split(key)
        assert not (len(base) == 1 or base in plain), key
        assert not ("Control" in mods and "Alt" in mods), key
        assert base not in shortcuts.BROWSER_F_KEYS and key not in shortcuts.BROWSER_KEYS, key
        assert base in ("F2", "Insert", "Delete"), key
        assert Keymap().with_key(name, None).problem(name, key) is None
    assert [keymap.shown(n) for n in shortcuts.PAGE_ACTIONS] == ["Shift+F2", "F2", "Ctrl+F2", "Insert", "Del",
                                                                  "Ctrl+Z", "Ctrl+Y"]


@pytest.mark.parametrize("key, why", [
    ("Control-Alt-F2", "AltGr"), ("Control-Alt-Insert", "AltGr"), ("F5", "browsers"), ("Shift-F5", "browsers"),
    ("F12", "browsers"), ("F1", "browsers"), ("F10", "browsers"), ("a", "browsers"), ("Control-f", "browsers"),
    ("Alt-d", "browsers"), ("space", "browsers"), ("Next", "browsers"), ("Home", "browsers"), ("Right", "browsers"),
    ("1", "browsers"), ("Control-Insert", "a key of the browsers"), ("Shift-Insert", "a key of the browsers"),
    ("Shift-Delete", "a key of the browsers"), ("Control-Shift-Delete", "a key of the browsers"),
    ("Control-F4", "a key of the browsers"), ("Alt-F4", "the system's own key"), ("Escape", "Esc closes the dialogs"),
    ("F2", "already the key of show_translation"), ("Insert", "already the key of add_area")])
def test_what_a_key_on_the_page_may_not_be(key, why):
    assert why in Keymap().problem("translate", key)


def test_a_key_on_the_page_may_be_a_free_f_key_insert_or_delete_with_ctrl_shift_or_alt():
    keymap = Keymap()
    for key in ("F4", "F8", "F9", "F13", "F24", "Alt-F8", "Shift-F9", "Control-F8", "Alt-Insert", "Alt-Delete",
                "Control-Shift-F4", "Alt-Shift-F2"):
        assert keymap.problem("open_menu", key) is None, key
    assert keymap.with_key("drop_chosen", None).problem("translate", "Delete") is None  # (let go of: free)
    assert keymap.problem("undo", "Control-Shift-z") == "already the key of redo"  # (one place: one key, one action)


def test_why_is_said_in_the_window_s_language():
    from taslation.i18n import _

    keymap = Keymap()
    assert keymap.problem_text("translate", "F2") == "F2 is already the key of Show translation."
    assert keymap.problem_text("editor_next", "s") == (
        "S alone would be taken from the boxes you type in: a key in a dialog needs Ctrl or Alt, or is an F key.")
    assert keymap.problem_text("open_menu", "F5").startswith("F5 is the viewer's or the browsers'.")
    assert keymap.problem_text("open_menu", "F8") is None
    set_language("ja")
    try:
        said = keymap.problem_text("translate", "F2")
        assert said == _("{key} is already the key of {action}.").format(key="F2", action=_("Show translation"))
        assert said != "F2 is already the key of Show translation." and "F2" in said
        assert keymap.problem_text("copy_format", "Escape") == _("Esc is fixed: it closes the dialogs.")
    finally:
        set_language("en")


def test_a_key_on_the_page_as_registerhotkey_takes_it():
    assert shortcuts.hot_key_spec("F2") == (0, 0x71) and shortcuts.hot_key_spec("Shift-F2") == (0x4, 0x71)
    assert shortcuts.hot_key_spec("Control-F2") == (0x2, 0x71) and shortcuts.hot_key_spec("Alt-F24") == (0x1, 0x87)
    assert shortcuts.hot_key_spec("Insert") == (0, 0x2D) and shortcuts.hot_key_spec("Control-Shift-Delete") == (6, 0x2E)
    assert shortcuts.hot_key_spec("Control-z") == (2, 0x5A) and shortcuts.hot_key_spec("Control-Shift-y") == (6, 0x59)
    assert shortcuts.hot_key_spec("Alt-Up") is None and shortcuts.hot_key_spec("Control-1") is None
    keymap = Keymap()
    assert keymap.page_specs() == {"translate": (4, 0x71), "show_translation": (0, 0x71), "open_menu": (2, 0x71),
                                   "add_area": (0, 0x2D), "drop_chosen": (0, 0x2E), "page_undo": (2, 0x5A),
                                   "page_redo": (2, 0x59)}
    changed = keymap.with_key("open_menu", "Alt-F8").with_key("translate", None)
    assert changed.page_specs()["open_menu"] == (1, 0x77) and changed.page_specs()["translate"] is None


def test_a_key_press_is_read_as_the_keymap_writes_it():
    from types import SimpleNamespace as Event

    alt = shortcuts.ALT_MASK
    assert shortcuts.key_of_event(Event(keysym="F2", state=0)) == "F2"
    assert shortcuts.key_of_event(Event(keysym="F2", state=0x1 | 0x4)) == "Control-Shift-F2"
    assert shortcuts.key_of_event(Event(keysym="Z", state=0x1 | 0x4)) == "Control-Shift-z"
    assert shortcuts.key_of_event(Event(keysym="Insert", state=alt)) == "Alt-Insert"
    assert shortcuts.key_of_event(Event(keysym="Control_L", state=0x4)) is None  # (a modifier alone: wait on)
    assert shortcuts.key_of_event(Event(keysym="", state=0)) is None


def test_a_file_of_an_earlier_version_keeps_what_this_one_has(tmp_path):
    (tmp_path / shortcuts.SHORTCUTS_FILE).write_text(json.dumps({"keys": {
        "undo": ["Control-z"], "translate_now": ["F5"], "show_translation": ["F5"], "open_menu": ["Alt-F8"]}}),
        encoding="utf-8")
    keymap = Keymap.load(tmp_path)  # (F5 cannot be a key on the page: left out, no key)
    assert keymap.of("undo") == ("Control-z",) and keymap.of("open_menu") == ("Alt-F8",)
    assert keymap.of("show_translation") == () and "translate_now" not in keymap.own
    keymap.save(tmp_path)
    assert json.loads((tmp_path / shortcuts.SHORTCUTS_FILE).read_text(encoding="utf-8")) == {
        "keys": {"open_menu": ["Alt-F8"], "show_translation": []}}


# ------------------------------------------------------------------ in a dialog: the text boxes keep their keys
class _Box:
    def __init__(self, kind):
        self.kind = kind

    def winfo_class(self):
        return self.kind


@pytest.mark.parametrize("kind, key, kept", [
    ("Text", "Control-z", True), ("Text", "Control-y", True), ("Text", "Control-Shift-z", True),
    ("TEntry", "Control-z", False), ("TEntry", "Control-y", False),  # (a ttk entry has no Undo: the dialog's)
    ("TEntry", "Control-c", True), ("Text", "Control-v", True), ("TCombobox", "Control-x", True),
    ("Entry", "Control-a", True), ("TEntry", "Delete", True), ("Text", "a", True), ("TSpinbox", "Shift-Insert", True),
    ("Text", "Control-Shift-c", False), ("Text", "Alt-Up", False), ("TEntry", "Control-f", False),
    ("TEntry", "F2", False), ("Treeview", "Control-c", False), ("TButton", "Control-z", False)])
def test_a_text_box_keeps_the_keys_it_edits_with(kind, key, kept):
    assert shortcuts.box_keeps(_Box(kind), key) is kept


def test_a_dialog_s_keys_act_but_where_a_box_edits_with_them_and_are_bound_anew_on_a_change():
    from types import SimpleNamespace as Event

    class Dialog:
        def __init__(self):
            self.bound, self.gone = {}, []

        def bind(self, seq, func):
            self.bound[seq] = func

        def unbind(self, seq):
            self.gone.append(seq)
            self.bound.pop(seq, None)

    dialog, did = Dialog(), []
    bound = shortcuts.bind_dialog(dialog, Keymap(), {"undo": lambda: did.append("undo"),
                                                     "redo": lambda: did.append("redo")})
    assert sorted(seq for _w, seq in bound) == sorted(dialog.bound) and "<Control-Shift-Key-z>" in dialog.bound
    assert dialog.bound["<Control-Key-z>"](Event(widget=_Box("Text"))) is None and did == []  # (the box's own Undo)
    assert dialog.bound["<Control-Key-z>"](Event(widget=_Box("TEntry"))) == "break" and did == ["undo"]
    assert dialog.bound["<Control-Shift-Key-z>"](Event(widget=_Box("Treeview"))) == "break" and did[-1] == "redo"
    shortcuts.unbind(bound)
    assert dialog.bound == {} and len(dialog.gone) == len(bound)
    shortcuts.bind_dialog(dialog, Keymap().with_key("undo", "Alt-BackSpace").with_key("redo", None),
                          {"undo": lambda: did.append("undo"), "redo": lambda: did.append("redo")})
    assert list(dialog.bound) == ["<Alt-BackSpace>"]


def test_a_menu_names_a_key_on_the_page_and_says_when_another_program_holds_it():
    keymap = Keymap()
    assert shortcuts.accelerator("show_translation", keymap=keymap) == "F2"
    assert shortcuts.accelerator("translate", "held", keymap) == "Shift+F2"
    assert shortcuts.accelerator("open_menu", "refused", keymap) == "Ctrl+F2 (not available)"
    assert shortcuts.accelerator("add_area", keymap=keymap.with_key("add_area", None)) == ""
    set_language("ja")
    try:
        from taslation.i18n import _

        assert shortcuts.accelerator("drop_chosen", "refused", keymap) == _("{key} (not available)").format(
            key=key_text("Delete"))
    finally:
        set_language("en")
