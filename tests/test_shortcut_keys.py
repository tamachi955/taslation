"""The keys of the actions on the page (`ui.shortcuts`, ``ON_PAGE``) as hot keys of the lettering's window
(`capture.seethrough.SeeThrough`): Translate's, Show translation's and Open the menu's held only while wanted
(TASlation's own window hidden) and the viewer in front, each on the key the reader gave it, taken again on a new one
at once; a key another program holds refused, logged once and shown "(not available)" - in the menus and in Tools >
Shortcut keys... - with no box; their presses handed to the Tk thread and done there as the left pane's rows do them
(`ui.seethrough`'s `keys_tick`, `KEY_ACTIONS`); the menu that Open the menu's key opens (`see_menu.menu_by_key`); the
menus naming the keys and underlining a letter of each entry; the Shortcut keys dialog (`dialogs.shortcut_keys`) and
the window taking its keys (`App.keys_changed`); the words in 16 languages. A fake user32 only: no key is taken from
this machine, nothing is sent to another program, no dialog is shown."""

from __future__ import annotations

import json
import logging
import tkinter as tk
import tkinter.font as tkfont
from types import SimpleNamespace

import pytest
from conftest import SEE_THROUGH_CALLS, needs_windows

from taslation.capture import seethrough as window
from taslation.i18n import CATALOGS, FEATURE_LANGUAGES, set_language
from taslation.locales.features import shortcut_keys as key_words
from taslation.ui import groups, see_menu, shortcuts
from taslation.ui import seethrough as ui
from taslation.ui.dialogs import shortcut_keys as dialog_mod
from taslation.ui.shortcuts import Keymap

VIEWER = 77
NOREPEAT = window.MOD_NOREPEAT
F2 = 0x71


@pytest.fixture(autouse=True)
def table_keys_in_force():
    shortcuts.set_current(Keymap())
    yield
    shortcuts.set_current(Keymap())


# ------------------------------------------------------------------ the keys (the see-through window's side)
@pytest.fixture
def keyed(monkeypatch):
    """A see-through window with a fake user32 that records the hot keys' registrations; *front* says whether the
    viewer is in front, *refused* the (modifiers, virtual key) another program holds."""
    needs_windows(SEE_THROUGH_CALLS)
    calls = []
    state = SimpleNamespace(front=True, refused=set(), calls=calls)

    def register(hwnd, ident, mods, vk):
        calls.append(("register", ident, mods, vk))
        return 0 if (mods & ~NOREPEAT, vk) in state.refused else 1

    monkeypatch.setattr(window, "IS_WINDOWS", True)
    monkeypatch.setattr(window, "_user32", SimpleNamespace(
        RegisterHotKey=register,
        UnregisterHotKey=lambda hwnd, ident: calls.append(("unregister", ident)) or 1,
        PostMessageW=lambda hwnd, message, w, l: 1,
        GetCapture=lambda: 0,
        ReleaseCapture=lambda: 1))
    monkeypatch.setattr(window, "viewer_in_front", lambda viewer: state.front and viewer == VIEWER)
    monkeypatch.setattr(window.ctypes, "get_last_error", lambda: 1409)  # (ERROR_HOTKEY_ALREADY_REGISTERED)
    see = window.SeeThrough()
    see.hwnd = 9
    see.set_key_specs(Keymap().page_specs())
    state.see = see
    return state


ACTIONS = tuple(window.ACTION_IDS)


def test_the_actions_keys_are_held_only_while_wanted_and_the_viewer_in_front(keyed):
    see = keyed.see
    assert ACTIONS == ("translate", "show_translation", "open_menu")
    see._key_tick(VIEWER)
    assert keyed.calls == []  # (TASlation's own window shown: none wanted)
    see.set_action_keys(True)
    see._key_tick(VIEWER)
    assert keyed.calls == [("register", 0x0A13, NOREPEAT | window.MOD_SHIFT, F2), ("register", 0x0A14, NOREPEAT, F2),
                           ("register", 0x0A15, NOREPEAT | window.MOD_CONTROL, F2)]
    assert [see.key_state(n) for n in ACTIONS] == ["held"] * 3 and see.key_state("add_area") == ""
    see._key_tick(VIEWER)
    assert len(keyed.calls) == 3  # (held: not again at every look)
    keyed.front = False  # (another program, or a dialog or a menu of TASlation's, in front)
    see._key_tick(VIEWER)
    assert keyed.calls[3:] == [("unregister", 0x0A13), ("unregister", 0x0A14), ("unregister", 0x0A15)]
    assert [see.key_state(n) for n in ACTIONS] == [""] * 3
    keyed.front = True
    see._key_tick(VIEWER)
    assert see.counts["show_translation_registered"] == 2 and see.key_state("open_menu") == "held"
    see.set_action_keys(False)  # (TASlation's window in front: the keys the viewer's again)
    see._key_tick(VIEWER)
    assert see.counts["translate_released"] == 2 and not any(see.key_state(n) for n in ACTIONS)
    assert see.report_facts()["action_keys"] == {n: "" for n in ("add_area", "drop_chosen", *window.HELD_IDS)}


def test_a_key_changed_is_let_go_of_and_taken_on_the_new_one_at_once_and_no_key_is_never_taken(keyed):
    see = keyed.see
    see.set_action_keys(True)
    see.set_add_key(True)
    see._key_tick(VIEWER)
    assert ("register", window.HOTKEY_ID, NOREPEAT, window.VK_INSERT) in keyed.calls
    keyed.calls.clear()
    keymap = Keymap().with_key("open_menu", "Alt-F8").with_key("add_area", "Alt-Insert").with_key("translate", None)
    see.set_key_specs(keymap.page_specs())
    see._key_tick(VIEWER)
    assert keyed.calls == [("unregister", window.HOTKEY_ID),
                           ("register", window.HOTKEY_ID, NOREPEAT | window.MOD_ALT, window.VK_INSERT),
                           ("unregister", 0x0A13), ("unregister", 0x0A15),
                           ("register", 0x0A15, NOREPEAT | window.MOD_ALT, 0x77)]
    assert see.key_state("translate") == "" and see.key_state("open_menu") == "held" and see.key_held()
    keyed.calls.clear()
    see.set_key_specs(keymap.page_specs())  # (the same keys again, every tick: nothing changes)
    see._key_tick(VIEWER)
    assert keyed.calls == []


def test_a_key_another_program_holds_is_refused_logged_once_and_stays_not_available_until_taken(keyed, caplog):
    see = keyed.see
    keyed.refused.add((window.MOD_CONTROL, F2))
    see.set_action_keys(True)
    with caplog.at_level(logging.INFO, logger=window.__name__):
        see._key_tick(VIEWER)
        see._key_tick(VIEWER)
        assert see.key_state("open_menu") == "refused" and see.key_state("translate") == "held"
        assert see.counts["open_menu_failed"] == 1 and len(keyed.calls) == 3  # (not tried at every look)
        keyed.front = False
        see._key_tick(VIEWER)
        assert ("unregister", 0x0A15) not in keyed.calls  # (none held: none let go of)
        assert see.key_state("open_menu") == "refused"  # (as it was the last time it was tried)
        keyed.front = True
        see._key_tick(VIEWER)
        assert see.counts["open_menu_failed"] == 2
    lines = [r.getMessage() for r in caplog.records if "could not be taken" in r.getMessage()]
    assert len(lines) == 1 and "open_menu" in lines[0] and "1409" in lines[0]
    see.set_key_specs({"open_menu": (window.MOD_ALT, 0x77)})  # (another key: tried at once)
    see._key_tick(VIEWER)
    assert keyed.calls[-1] == ("register", 0x0A15, NOREPEAT | window.MOD_ALT, 0x77)
    assert see.key_state("open_menu") == "held"
    see.set_key_specs({"open_menu": (window.MOD_CONTROL, F2)})
    keyed.refused.clear()  # (that program let it go)
    see._key_tick(VIEWER)
    assert see.key_state("open_menu") == "held" and see.report_facts()["action_keys"]["open_menu"] == "held"


def test_a_press_of_an_actions_key_is_handed_to_the_tk_thread_in_order(keyed):
    see = keyed.see
    window._key_hooks[see.hwnd] = see._hot_key
    try:
        for ident in (0x0A14, 0x0A15, 0x0A13, 0x0A20):  # (the last: no key of TASlation's)
            assert window._proc(see.hwnd, window.WM_HOTKEY, ident, 0) == 0
    finally:
        window._key_hooks.pop(see.hwnd, None)
    assert see.take_actions() == ["show_translation", "open_menu", "translate"] and see.take_actions() == []
    assert see.counts["actions"] == 3 and see.take_keys() == [] and see.take_deletes() == []


# ------------------------------------------------------------------ the Tk side
class Over:
    def __init__(self, pressed=()):
        self.specs, self.wanted, self.pressed = [], [], list(pressed)

    def set_key_specs(self, specs):
        self.specs.append(specs)

    def set_action_keys(self, wanted):
        self.wanted.append(wanted)

    def take_actions(self):
        out, self.pressed = self.pressed, []
        return out


def test_the_tick_hands_the_readers_keys_and_does_each_press_as_the_left_pane_does(monkeypatch):
    done = []
    over = Over(["translate", "show_translation", "open_menu", "nothing"])
    app = SimpleNamespace(_see_through=over, _see_hidden=True, keymap=Keymap().with_key("show_translation", "F8"),
                          translate_now=lambda: done.append("translate"))
    monkeypatch.setitem(ui.KEY_ACTIONS, "show_translation", lambda a: done.append("lettering"))
    monkeypatch.setattr(see_menu, "menu_by_key", lambda a: done.append("menu") or True)
    ui.keys_tick(app, over)
    assert over.specs == [app.keymap.page_specs()] and over.specs[0]["show_translation"] == (0, 0x77)
    assert over.wanted == [True] and done == ["translate", "lettering", "menu"]
    assert [what for _t, what in app._see_acts] == ["the key of translate", "the key of show_translation",
                                                    "the key of open_menu"]
    app._see_hidden = False
    ui.keys_tick(app, over)
    assert over.wanted == [True, False]


def test_the_actions_are_the_left_panes_and_a_press_after_quit_does_nothing_more(monkeypatch):
    assert ui.KEY_ACTIONS["show_translation"] is ui.PANE_ACTIONS["lettering"] is ui.toggle
    done = []
    over = Over(["open_menu", "translate"])
    app = SimpleNamespace(_see_through=over, _see_hidden=True, translate_now=lambda: done.append("translate"))

    def quit_from_menu(a):
        done.append("menu")
        a._see_through = None  # (File > Quit: the window has gone)

    monkeypatch.setattr(see_menu, "menu_by_key", quit_from_menu)
    ui.keys_tick(app, over)
    assert done == ["menu"]


def test_open_the_menu_opens_the_panes_controls_and_the_groups_beside_the_left_pane_or_at_the_pointer(monkeypatch):
    opened = []
    monkeypatch.setattr(see_menu, "popup", lambda app, x, y, kind: opened.append((x, y, kind)))
    hits = SimpleNamespace(hits=[("translate", (0, 10, 150, 40)), ("group_file", (0, 300, 150, 330))])
    app = SimpleNamespace(_see_through=SimpleNamespace(pane_shown=lambda side: (20, 100, 170, 900)),
                          _see_pane_memo={"left": (None, hits)}, winfo_pointerxy=lambda: (640, 480))
    assert see_menu.menu_by_key(app) and opened == [(170, 400, "key")]  # (level with File's row)
    app._see_through = SimpleNamespace(pane_shown=lambda side: None)  # (no room for the pane)
    assert see_menu.menu_by_key(app) and opened[-1] == (640, 480, "key")


def test_the_menu_of_the_key_is_the_taskbar_buttons(hidden_root, monkeypatch):
    shown = []
    monkeypatch.setattr(see_menu, "_track", lambda app, menu, x, y, kind: shown.append((menu, kind)))
    built = []
    monkeypatch.setattr(see_menu, "build_button", lambda app, menu: built.append(menu))
    app = SimpleNamespace()
    monkeypatch.setattr(see_menu, "menu_for", lambda a, kind: tk.Menu(hidden_root, tearoff=0))
    see_menu.popup(app, 1, 2, "key")
    assert built == [shown[0][0]] and shown[0][1] == "key"


# ------------------------------------------------------------------ the menus
def menu_of(root, build):
    menu = tk.Menu(root, tearoff=0)
    build(menu)
    return menu


def accelerators(menu):
    end = menu.index("end")
    return {menu.entrycget(i, "label"): menu.entrycget(i, "accelerator")
            for i in range(0 if end is None else int(end) + 1) if menu.type(i) != "separator"}


def test_the_menus_name_the_keys_on_the_page_and_none_other(hidden_root):
    states = {}
    app = SimpleNamespace(_see_through=SimpleNamespace(key_state=lambda name: states.get(name, ""), on=True),
                          settings=SimpleNamespace(add_area_key=True, see_through_indicators=True), _see_hidden=True,
                          keymap=Keymap(), role_var=None, _format_clip=None, _ordering=None, _chosen_region=None,
                          _also_chosen=[], ui_lang_var=tk.StringVar(hidden_root, value="en"),
                          auto_var=tk.BooleanVar(hidden_root, value=False))
    edit = accelerators(menu_of(hidden_root, lambda m: groups.build(app, "edit", m)))
    view = accelerators(menu_of(hidden_root, lambda m: groups.build(app, "view", m)))
    assert edit["Drop the chosen regions"] == "Del" and edit["Add a place to translate"] == "Insert"
    assert view["Show translation"] == "F2"
    assert edit["Undo"] == "Ctrl+Z" and edit["Redo"] == "Ctrl+Y"  # (TASlation's while the page is edited)
    assert edit["Copy region"] == "" and edit["Find and replace..."] == ""  # (no key on the page)
    button = accelerators(menu_of(hidden_root, lambda m: see_menu.build_button(app, m)))
    assert button["Translate"] == "Shift+F2"
    states["show_translation"] = "refused"
    app.keymap = Keymap().with_key("translate", "Alt-F9")
    view = accelerators(menu_of(hidden_root, lambda m: groups.build(app, "view", m)))
    button = accelerators(menu_of(hidden_root, lambda m: see_menu.build_button(app, m)))
    assert view["Show translation"] == "F2 (not available)" and button["Translate"] == "Alt+F9"
    app.settings.add_area_key = False  # (the settings file's add_area_key = false: its key adds no text area)
    assert accelerators(menu_of(hidden_root, lambda m: groups.build(app, "edit", m)))["Add a place to translate"] == ""


def test_each_entry_has_a_letter_of_its_own_underlined_where_the_keyboard_types_its_letters(hidden_root):
    assert groups.underlines(["System...", "Shortcut keys...", "Open settings file"]) == [
        0, 9, 0]  # (the first of its words' first letters not taken, then any letter not taken)
    assert groups.underlines(["Set kind...", "Set text size...", None, "Copy format"]) == [0, 4, None, 0]
    assert groups.underlines(["Copy format", "Copy region", "Cancel"]) == [0, 5, 1]
    assert groups.underlines(["ファイル", "Отмена", "Ок"]) == [None, 0, 1]
    assert groups.underlines(["Aa", "a", "A"]) == [0, None, None]  # (casefolded: every letter taken)
    app = SimpleNamespace(_see_through=None, settings=SimpleNamespace(), keymap=Keymap())
    menu = menu_of(hidden_root, lambda m: groups.build(app, "help", m))
    assert [menu.entrycget(i, "underline") for i in (0, 1, 3, 4)] == [0, 0, 0, 0]  # How, Legal, Check, About
    set_language("ja")
    try:
        menu = menu_of(hidden_root, lambda m: groups.build(app, "help", m))
        # (typed through the input method: none; "TASlation について" its T)
        assert [menu.entrycget(i, "underline") for i in (0, 1, 3, 4)] == [-1, -1, -1, 0]
    finally:
        set_language("en")


# ------------------------------------------------------------------ Tools > Shortcut keys...
@pytest.fixture
def opened(hidden_root, monkeypatch):
    """The dialog on the hidden root, never shown; what it hands to the window and what Windows says of the keys."""
    monkeypatch.setattr(dialog_mod, "place_window", lambda win, master: None)
    monkeypatch.setattr(dialog_mod.ShortcutKeysDialog, "deiconify", lambda self: None)
    handed, states = [], {}
    result = SimpleNamespace(error="")
    dialog = dialog_mod.ShortcutKeysDialog(hidden_root, Keymap(), lambda keymap: handed.append(keymap) or result.error,
                                           lambda name: states.get(name, ""))
    return SimpleNamespace(dialog=dialog, handed=handed, states=states, result=result)


def test_the_dialog_lists_every_action_with_its_key_and_where_it_works(opened):
    tree = opened.dialog.tree
    assert list(tree.get_children()) == [a.name for a in shortcuts.ACTIONS]
    assert [tree.item(n, "text") for n in shortcuts.PAGE_ACTIONS] == ["Translate", "Show translation", "Open the menu",
                                                                       "Add a place to translate",
                                                                       "Drop the chosen regions", "Undo", "Redo"]
    assert tree.set("show_translation", "key") == "F2" and tree.set("redo", "key") == "Ctrl+Y, Ctrl+Shift+Z"
    assert tree.set("translate", "where") == "On the page" and tree.set("find", "where") == "Find and replace"
    assert tree.set("editor_next", "where") == "Region editor" and opened.dialog.title() == "Shortcut keys"


def test_a_key_changed_refused_or_cleared_and_the_defaults_again(opened):
    d = opened.dialog
    d.change()
    assert d.capturing is None and "Choose an action" in d.message_var.get()  # (no row chosen)
    d.tree.selection_set("open_menu")
    d.change()
    assert d.capturing == "open_menu" and "Open the menu" in d.capture_var.get()
    assert d.press(None) is False and d.capturing == "open_menu"  # (a modifier alone: waits on)
    assert d.press("F5") is False and d.message_var.get().startswith("F5 is the viewer's or the browsers'.")
    assert d.press("Shift-F2") is False and "already the key of Translate" in d.message_var.get()
    assert opened.handed == []  # (nothing changed)
    assert d.press("Alt-F8") is True and d.capturing is None
    assert opened.handed[-1].of("open_menu") == ("Alt-F8",) and d.tree.set("open_menu", "key") == "Alt+F8"
    d.tree.selection_set("translate")
    d.clear()
    assert opened.handed[-1].of("translate") == () and d.tree.set("translate", "key") == ""
    d.tree.selection_set("open_menu")
    d.default()
    assert opened.handed[-1].of("open_menu") == ("Control-F2",)
    d.tree.selection_set("undo")
    d.change()
    assert d.press("Escape") is True and d.capturing is None and opened.handed[-1].of("undo") == ("Control-z",)
    d.reset()
    assert opened.handed[-1].own == {} and d.tree.set("translate", "key") == "Shift+F2"


def test_a_default_another_action_has_now_is_said_and_nothing_changes(opened):
    d = opened.dialog
    d.tree.selection_set("translate")
    d.clear()
    d.tree.selection_set("open_menu")
    d.change()
    d.press("Shift-F2")
    count = len(opened.handed)
    d.tree.selection_set("translate")
    d.default()
    assert len(opened.handed) == count and "already the key of Open the menu" in d.message_var.get()


def test_a_key_another_program_holds_is_shown_not_available_with_no_box(opened, monkeypatch):
    from tkinter import messagebox

    boxes = []
    for name in ("showerror", "showwarning", "showinfo"):
        monkeypatch.setattr(messagebox, name, lambda *a, **k: boxes.append(a))
    d = opened.dialog
    opened.states["show_translation"] = "refused"
    d.show()
    assert d.tree.set("show_translation", "key") == "F2 (not available)"
    assert d.tree.set("translate", "key") == "Shift+F2"
    d.tree.selection_set("show_translation")
    d._chosen_line()
    assert d.message_var.get().replace("\n", " ").startswith("Another program holds F2:")
    opened.states["copy_format"] = "refused"  # (a dialog's key: never a hot key, never "not available")
    d.show()
    assert d.tree.set("copy_format", "key") == "Ctrl+Shift+C" and boxes == []


def test_a_save_that_failed_is_said_and_the_keys_apply_all_the_same(opened):
    d = opened.dialog
    opened.result.error = "Access is denied"
    d.tree.selection_set("translate")
    d.clear()
    assert opened.handed[-1].of("translate") == ()
    assert "could not be saved (Access is denied)" in d.message_var.get().replace("\n", " ")


def test_a_key_the_settings_file_keeps_the_viewer_s_is_said_and_can_still_be_changed_or_taken_away(hidden_root,
                                                                                                       monkeypatch):
    """``add_area_key = false`` (an earlier version's checkbox; no dialog's now): the list shows the key "(off in the
    settings file)", its row's line names the setting, a key given to it is said the same way, and No key leaves it
    none - then nothing is said."""
    monkeypatch.setattr(dialog_mod, "place_window", lambda win, master: None)
    monkeypatch.setattr(dialog_mod.ShortcutKeysDialog, "deiconify", lambda self: None)
    handed = []
    d = dialog_mod.ShortcutKeysDialog(hidden_root, Keymap(), lambda keymap: handed.append(keymap) or "",
                                      lambda name: "", off={"add_area": "add_area_key"})
    assert d.tree.set("add_area", "key") == "Insert (off in the settings file)"
    assert d.tree.set("drop_chosen", "key") == "Del"  # (the others as ever: Delete is shown "Del")
    font = tkfont.nametofont("TkDefaultFont")  # (the key column holds it whole)
    assert int(d.tree.column("key", "width")) >= font.measure("Insert (off in the settings file)")
    d.tree.selection_set("add_area")
    d._chosen_line()
    line = ("The settings file has add_area_key = false: this key stays the viewer's. Without that line it is "
            "TASlation's again from the next start (Tools > Open settings file).")
    assert d.message_var.get().replace("\n", " ") == line
    d.change()
    assert d.press("Alt-Insert") is True and handed[-1].of("add_area") == ("Alt-Insert",)
    assert d.tree.set("add_area", "key") == "Alt+Insert (off in the settings file)"
    assert d.message_var.get().replace("\n", " ") == line
    d.clear()
    assert handed[-1].of("add_area") == () and d.tree.set("add_area", "key") == "" and d.message_var.get() == ""


def test_the_settings_file_s_off_is_read_from_add_area_key(tmp_path):
    from taslation.config import Settings

    assert shortcuts.off_by_file(Settings()) == {} and shortcuts.off_by_file(SimpleNamespace()) == {}
    assert shortcuts.off_by_file(Settings(add_area_key=False)) == {"add_area": "add_area_key"}
    path = tmp_path / "taslation.toml"
    path.write_text("add_area_key = false  # written by an earlier version's checkbox\n", encoding="utf-8")
    settings = Settings.from_toml(path)
    settings.validate()
    assert settings.add_area_key is False and settings.ignored_keys == ()
    assert shortcuts.off_by_file(settings) == {"add_area": "add_area_key"}
    assert set(shortcuts.OFF_SETTINGS) <= set(shortcuts.PAGE_ACTIONS)


def test_no_key_is_kept_in_the_state_folder_and_never_taken(tmp_path):
    """No key (the dialog's `clear`): the action has none, the see-through window takes none for it, and it stays so
    from the next start (shortcuts.json keeps the empty list)."""
    keymap = Keymap().with_key("add_area", None)
    assert keymap.of("add_area") == () and keymap.shown("add_area") == "" and keymap.customised
    assert keymap.page_specs()["add_area"] is None and keymap.page_specs()["drop_chosen"] is not None
    keymap.save(tmp_path)
    assert json.loads((tmp_path / shortcuts.SHORTCUTS_FILE).read_text(encoding="utf-8")) == {"keys": {"add_area": []}}
    loaded = Keymap.load(tmp_path)
    assert loaded == keymap and loaded.of("add_area") == () and loaded.page_specs()["add_area"] is None
    assert Keymap.load(tmp_path / "none").of("add_area") == ("Insert",)  # (no file: the table's)
    assert keymap.with_default("add_area").of("add_area") == ("Insert",)


def test_the_window_takes_the_keys_at_once_binds_them_in_find_and_replace_and_saves_what_differs(tmp_path):
    from taslation.ui.app import App

    bound = []
    find = SimpleNamespace(winfo_exists=lambda: True, bind_keys=bound.append)
    window_ = SimpleNamespace(keymap=Keymap(), _find=find, settings=SimpleNamespace(state_dir=str(tmp_path)))
    keymap = Keymap().with_key("find", "Alt-f")
    assert App.keys_changed(window_, keymap) == ""
    assert window_.keymap is keymap and shortcuts.current() is keymap and bound == [keymap]
    assert json.loads((tmp_path / shortcuts.SHORTCUTS_FILE).read_text(encoding="utf-8")) == {"keys": {
        "find": ["Alt-f"]}}
    window_.settings.state_dir = str(tmp_path / "a file" / "below")
    (tmp_path / "a file").write_text("", encoding="utf-8")  # (no folder can be made there)
    assert App.keys_changed(window_, Keymap()) and shortcuts.current().own == {}  # (said; in force all the same)


# ------------------------------------------------------------------ the words
def test_the_words_are_in_every_language():
    used = {dialog_mod.TITLE, dialog_mod.NOTE, dialog_mod.REFUSED, dialog_mod.NOT_SAVED, dialog_mod.OFF_IN_FILE,
            dialog_mod.OFF_LINE, groups.SHORTCUT_KEYS,
            shortcuts.ON_PAGE, shortcuts.NOT_AVAILABLE, "Works in", "Open the menu", "Find"}
    # (a Mac's own reason is with a Mac's sentences: locales/features/mac_keys.py, tests/test_mac_keys.py)
    used |= {text for code, (_log, text) in shortcuts.REASONS.items()
             if code not in ("windows", "taken", "editing", "mac_page")}
    assert used <= set(key_words.TEXTS)
    # (the region editor's name is the editor's own title, in the lists: locales/keys.py, one name in every place)
    assert shortcuts.REGION_EDITOR not in key_words.TEXTS
    assert all(CATALOGS[code].get(shortcuts.REGION_EDITOR, "").strip() for code in FEATURE_LANGUAGES)
    for english, texts in key_words.TEXTS.items():
        assert sorted(texts) == sorted(FEATURE_LANGUAGES), english
        for language, text in texts.items():
            assert text.strip(), (english, language)
            for field in ("{key}", "{action}", "{error}", "{setting}"):
                assert (field in english) == (field in text), (english, language)
