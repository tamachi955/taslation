"""Undo and Redo on the page (`ui.shortcuts`' page_undo and page_redo, Ctrl+Z and Ctrl+Y at first): rows of the key
table on the page, changed, stored and loaded again as the others; hot keys of the lettering's window
(`capture.seethrough.SeeThrough.set_edit_keys`) held only while the page is edited with the translation shown
(`ui.see_edit.undo_keys_wanted`) and the viewer in front - let go of in Reader mode, with the translation hidden, with
TASlation's own window or a dialog of its own in front -, whatever the history holds; a press lets go of a box held
and does Edit's Undo or Redo (`TranslatorMixin.undo_edit`, `redo_edit`), which says "Nothing to undo." with nothing
to take back; the menus name the keys, "(not available)" while another program holds one; Find and replace's own
Ctrl+Z and Ctrl+Y and the region editor's keys unchanged. Fake user32s only: no key is taken from this machine, no
window of it is looked at, no dialog is shown."""

from __future__ import annotations

import json
import logging
import os
import tkinter as tk
from types import SimpleNamespace

import pytest
from conftest import SEE_THROUGH_CALLS, needs_windows

from taslation.capture import seethrough as window
from taslation.capture import windows
from taslation.ui import groups, see_edit, see_menu, shortcuts
from taslation.ui import seethrough as ui
from taslation.ui.dialogs import shortcut_keys as dialog_mod
from taslation.ui.history import EditHistory
from taslation.ui.shortcuts import Keymap
from taslation.ui.translator import TranslatorMixin

# (taken before the suite's stand-in for it, `conftest.no_real_hot_key`: here the real one, on fake user32s)
REAL_VIEWER_IN_FRONT = window.viewer_in_front
VIEWER, POPUP, DIALOG, OTHER = 77, 88, 501, 600  # the viewer, a popup it owns, a dialog of TASlation's, a program
VIEWER_PID, OTHER_PID = 4242, 999
NOREPEAT, CTRL = window.MOD_NOREPEAT, window.MOD_CONTROL
VK_Z, VK_Y = 0x5A, 0x59
UNDO_ID, REDO_ID = 0x0A16, 0x0A17


@pytest.fixture(autouse=True)
def table_keys_in_force():
    shortcuts.set_current(Keymap())
    yield
    shortcuts.set_current(Keymap())


# ------------------------------------------------------------------ the table
def test_undo_and_redo_are_rows_of_the_table_on_the_page():
    assert shortcuts.EDITING_ACTIONS == ("page_undo", "page_redo")
    for name, label, key in (("page_undo", "Undo", "Control-z"), ("page_redo", "Redo", "Control-y")):
        action = shortcuts.BY_NAME[name]
        assert (action.label, action.keys, action.where) == (label, (key,), shortcuts.ON_PAGE), name
        assert action.on_page and name in shortcuts.PAGE_ACTIONS
    keymap = Keymap()
    assert keymap.shown("page_undo") == "Ctrl+Z" and keymap.shown("page_redo") == "Ctrl+Y"
    assert keymap.page_specs()["page_undo"] == (CTRL, VK_Z) and keymap.page_specs()["page_redo"] == (CTRL, VK_Y)
    assert window.EDIT_KEY_IDS == {"page_undo": UNDO_ID, "page_redo": REDO_ID}
    assert set(window.HELD_IDS) == set(window.ACTION_IDS) | set(shortcuts.EDITING_ACTIONS)
    ids = [window.HOTKEY_ID, window.DELETE_ID, *window.HELD_IDS.values()]
    assert len(set(ids)) == len(ids) and all(0 <= ident <= 0xBFFF for ident in ids)  # (an application's hot keys)
    assert set(ui.KEY_ACTIONS) >= set(shortcuts.EDITING_ACTIONS)
    # (one key each on the page: Find and replace's Redo has Ctrl+Shift+Z too, the page's Ctrl+Y alone)
    assert keymap.of("redo") == ("Control-y", "Control-Shift-z") and keymap.of("page_redo") == ("Control-y",)


def test_the_page_s_keys_are_refused_among_themselves_and_the_dialogs_may_have_the_same():
    keymap = Keymap()
    for page, dialog, key in (("page_undo", "undo", "Control-z"), ("page_redo", "redo", "Control-y")):
        assert keymap.problem(page, key) is None and keymap.problem(dialog, key) is None
        assert keymap.owner(key) == page and keymap.owner(key, True) == page and keymap.owner(key, False) == dialog
    assert keymap.problem("page_undo", "F2") == "already the key of show_translation"
    assert keymap.problem_text("page_redo", "Insert") == "Insert is already the key of Add a place to translate."
    assert "the viewer's or the browsers'" in keymap.problem("translate", "Control-z")  # (theirs alone)
    assert "the viewer's or the browsers'" in keymap.problem("page_undo", "Control-Shift-z")
    moved = keymap.with_key("page_undo", "F8")
    assert moved.problem("translate", "F8") == "already the key of page_undo"
    assert moved.problem("page_undo", "Control-z") is None  # (its own key again)
    assert moved.problem("copy_format", "F8") is None  # (a dialog's: never held while the viewer is in front)


def test_a_changed_key_is_stored_and_loaded_again(tmp_path):
    keymap = Keymap().with_key("page_undo", "F8").with_key("page_redo", None)
    keymap.save(tmp_path)
    assert json.loads((tmp_path / shortcuts.SHORTCUTS_FILE).read_text(encoding="utf-8")) == {
        "keys": {"page_redo": [], "page_undo": ["F8"]}}
    loaded = Keymap.load(tmp_path)
    assert loaded == keymap and loaded.of("page_undo") == ("F8",) and loaded.of("page_redo") == ()
    assert loaded.page_specs()["page_undo"] == (0, 0x77) and loaded.page_specs()["page_redo"] is None
    assert loaded.of("undo") == ("Control-z",) and loaded.of("redo") == ("Control-y", "Control-Shift-z")
    Keymap().with_key("page_undo", "Control-z").save(tmp_path)  # (the table's key again: nothing stored)
    assert json.loads((tmp_path / shortcuts.SHORTCUTS_FILE).read_text(encoding="utf-8")) == {"keys": {}}
    assert Keymap.load(tmp_path).of("page_undo") == ("Control-z",)


# ------------------------------------------------------------------ the keys (the see-through window's side)
@pytest.fixture
def keyed(monkeypatch):
    """A see-through window with fake user32s: its hot keys' registrations recorded, *front* the window in front
    (the viewer, a popup of its own, a dialog of TASlation's process, another program's), *iconic* the viewer
    minimised, *refused* the (modifiers, virtual key) another program holds; `viewer_in_front` the real one."""
    needs_windows(SEE_THROUGH_CALLS)
    calls = []
    state = SimpleNamespace(front=VIEWER, iconic=False, refused=set(), calls=calls)
    pids = {VIEWER: VIEWER_PID, POPUP: VIEWER_PID, DIALOG: os.getpid(), OTHER: OTHER_PID}
    # (GetAncestor: GA_ROOT 2 itself; GA_ROOTOWNER 3 the viewer for its popup - and for the dialog, which a dialog
    # owned by the viewer's window would be: TASlation's all the same)
    owners = {POPUP: VIEWER, DIALOG: VIEWER}

    def register(hwnd, ident, mods, vk):
        calls.append(("register", ident, mods, vk))
        return 0 if (mods & ~NOREPEAT, vk) in state.refused else 1

    def process_of(hwnd, ref):
        ref._obj.value = pids.get(hwnd, 0)
        return 1

    monkeypatch.setattr(window, "IS_WINDOWS", True)
    monkeypatch.setattr(windows, "IS_WINDOWS", True)
    monkeypatch.setattr(window, "_user32", SimpleNamespace(
        RegisterHotKey=register,
        UnregisterHotKey=lambda hwnd, ident: calls.append(("unregister", ident)) or 1,
        PostMessageW=lambda hwnd, message, w, l: 1, GetCapture=lambda: 0, ReleaseCapture=lambda: 1,
        IsWindow=lambda hwnd: True, IsIconic=lambda hwnd: state.iconic, GetForegroundWindow=lambda: state.front))
    monkeypatch.setattr(windows, "user32", SimpleNamespace(
        GetWindowThreadProcessId=process_of,
        GetAncestor=lambda hwnd, how: owners.get(hwnd, hwnd) if how == windows.GA_ROOTOWNER else hwnd))
    monkeypatch.setattr(window, "viewer_in_front", REAL_VIEWER_IN_FRONT)
    monkeypatch.setattr(window.ctypes, "get_last_error", lambda: 1409)  # (ERROR_HOTKEY_ALREADY_REGISTERED)
    see = window.SeeThrough()
    see.hwnd = 9
    see.set_key_specs(Keymap().page_specs())
    state.see = see
    return state


HELD_BOTH = [("register", UNDO_ID, NOREPEAT | CTRL, VK_Z), ("register", REDO_ID, NOREPEAT | CTRL, VK_Y)]
LET_GO_BOTH = [("unregister", UNDO_ID), ("unregister", REDO_ID)]


def test_a_dialog_of_taslation_s_in_front_is_its_own_and_the_viewer_s_popup_the_viewer_s(keyed):
    assert windows.front_owner(os.getpid(), (DIALOG, DIALOG, VIEWER), os.getpid(), VIEWER) == "own"
    for front, owner in ((VIEWER, "viewer"), (POPUP, "viewer"), (DIALOG, "own"), (OTHER, "other")):
        assert windows.foreground_owner(front, VIEWER) == owner, front
        keyed.front = front
        assert window.viewer_in_front(VIEWER) is (owner == "viewer"), front


def test_undo_and_redo_are_held_only_while_wanted_and_the_viewer_in_front(keyed):
    see, calls = keyed.see, keyed.calls
    see._key_tick(VIEWER)
    assert calls == []  # (not wanted: the viewer's keys)
    see.set_action_keys(True)  # (the F2 family: TASlation's own window hidden, Reader mode or not)
    see._key_tick(VIEWER)
    assert [c[1] for c in calls] == [0x0A13, 0x0A14, 0x0A15] and see.key_state("page_undo") == ""
    calls.clear()
    see.set_edit_keys(True)  # (the page edited, the translation shown)
    see._key_tick(VIEWER)
    assert calls == HELD_BOTH and see.key_state("page_undo") == see.key_state("page_redo") == "held"
    see._key_tick(VIEWER)
    keyed.front = POPUP  # (a popup of the viewer's own: still the viewer)
    see._key_tick(VIEWER)
    assert calls == HELD_BOTH  # (held: not again at every look)
    for front in (DIALOG, OTHER):  # (a dialog of TASlation's - Find and replace, the region editor -, a program)
        keyed.front = VIEWER
        see._key_tick(VIEWER)
        calls.clear()
        keyed.front = front
        see._key_tick(VIEWER)
        assert calls[-2:] == LET_GO_BOTH, front  # (after the F2 family's)
        assert see.key_state("page_undo") == see.key_state("page_redo") == "", front
    keyed.front, keyed.iconic = VIEWER, True  # (the viewer minimised)
    see._key_tick(VIEWER)
    assert see.key_state("page_undo") == ""
    keyed.iconic = False
    calls.clear()
    see._key_tick(VIEWER)
    assert calls == [("register", 0x0A13, NOREPEAT | window.MOD_SHIFT, 0x71), ("register", 0x0A14, NOREPEAT, 0x71),
                     ("register", 0x0A15, NOREPEAT | CTRL, 0x71)] + HELD_BOTH
    calls.clear()
    see.set_edit_keys(False)  # (Reader mode, or the translation hidden: the viewer's again)
    see._key_tick(VIEWER)
    assert calls == LET_GO_BOTH and see.key_state("show_translation") == "held"
    assert see.counts["page_undo_registered"] == 3 and see.counts["page_redo_released"] == 3
    assert see.report_facts()["action_keys"]["page_undo"] == ""


def test_a_key_changed_is_taken_on_the_new_one_and_none_is_never_taken(keyed):
    see, calls = keyed.see, keyed.calls
    see.set_edit_keys(True)
    see._key_tick(VIEWER)
    calls.clear()
    see.set_key_specs(Keymap().with_key("page_undo", "F8").with_key("page_redo", None).page_specs())
    see._key_tick(VIEWER)
    assert calls == [("unregister", UNDO_ID), ("register", UNDO_ID, NOREPEAT, 0x77), ("unregister", REDO_ID)]
    assert see.key_state("page_undo") == "held" and see.key_state("page_redo") == ""


def test_a_refused_key_is_not_available_logged_once_and_edit_still_does_it(keyed, caplog):
    see = keyed.see
    keyed.refused.add((CTRL, VK_Z))
    see.set_edit_keys(True)
    with caplog.at_level(logging.INFO, logger=window.__name__):
        see._key_tick(VIEWER)
        see._key_tick(VIEWER)
    assert see.key_state("page_undo") == "refused" and see.key_state("page_redo") == "held"
    assert see.counts["page_undo_failed"] == 1 and see.report_facts()["action_keys"]["page_undo"] == "refused"
    lines = [r.getMessage() for r in caplog.records if "could not be taken" in r.getMessage()]
    assert len(lines) == 1 and "page_undo" in lines[0] and "Edit > Undo still does it" in lines[0]
    app = SimpleNamespace(_see_through=see, keymap=Keymap())
    assert groups.keyed(app, "page_undo") == {"accelerator": "Ctrl+Z (not available)"}
    assert groups.keyed(app, "page_redo") == {"accelerator": "Ctrl+Y"}


def test_a_press_of_undo_or_redo_is_handed_to_the_tk_thread_in_order(keyed):
    see = keyed.see
    window._key_hooks[see.hwnd] = see._hot_key
    try:
        for ident in (REDO_ID, UNDO_ID, 0x0A14):
            assert window._proc(see.hwnd, window.WM_HOTKEY, ident, 0) == 0
    finally:
        window._key_hooks.pop(see.hwnd, None)
    assert see.take_actions() == ["page_redo", "page_undo", "show_translation"] and see.take_actions() == []
    see._press = {"index": 0, "grip": "move", "start": (20, 20), "now": (40, 40), "moved": True}
    see._hot_key(window.ACTION_IDS["show_translation"])
    assert see._press is not None  # (the F2 family's: a box held stays held)
    see._hot_key(UNDO_ID)  # (as Delete: a box held is let go of, so that no drag lands on regions put back)
    assert see._press is None and see.take_edits() == [] and see.take_actions() == ["show_translation", "page_undo"]


# ------------------------------------------------------------------ the Tk side
class Var:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Over:
    """The see-through window as the Tk thread sees it: the lettering's switch, whether the keys of Undo and Redo
    were wanted at each tick, the presses to hand over."""

    def __init__(self, pressed=()):
        self.on, self.edit_wanted, self.pressed = True, [], list(pressed)

    def set_on(self, on):
        self.on = bool(on)

    def set_key_specs(self, specs):
        self.specs = specs

    def set_action_keys(self, wanted):
        self.acts_wanted = wanted

    def set_edit_keys(self, wanted):
        self.edit_wanted.append(wanted)

    def take_actions(self):
        out, self.pressed = self.pressed, []
        return out


class Window(TranslatorMixin):
    """TASlation's window as far as Edit's Undo and Redo go: editing the page, the translation shown, nothing at work,
    an empty history."""

    def __init__(self, over):
        self._see_through, self._see_hidden, self._role_job = over, True, None
        self.role_var = Var("translator")
        self.pipeline = SimpleNamespace(annotations=None, cache=None)
        self.busy, self._ordering, self.last_result = False, None, None
        self.history = EditHistory()
        self.said = []

    def say(self, key, /, **values):
        self.said.append(key)

    def _on_role_changed(self):
        pass


def wanted_after_tick(app, over):
    ui.keys_tick(app, over)
    return over.edit_wanted[-1]


def test_the_keys_are_wanted_only_while_the_page_is_edited_with_the_translation_shown():
    over = Over()
    app = Window(over)
    assert see_edit.undo_keys_wanted(app) and wanted_after_tick(app, over) is True
    see_edit.toggle(app)  # (Reader mode, from the left pane)
    assert app.role_var.get() == "reader" and wanted_after_tick(app, over) is False
    see_edit.toggle(app)
    assert wanted_after_tick(app, over) is True
    ui.toggle(app)  # (Show translation: the translation hidden)
    assert over.on is False and wanted_after_tick(app, over) is False
    ui.toggle(app)
    assert wanted_after_tick(app, over) is True
    app._see_hidden = False  # (TASlation's own window on the screen)
    assert wanted_after_tick(app, over) is False and over.acts_wanted is False
    app._see_hidden, app._role_job = True, object()  # (the book's role still to be decided)
    assert wanted_after_tick(app, over) is False
    app._role_job = None
    assert wanted_after_tick(app, over) is True
    assert over.edit_wanted == [True, False, True, False, True, False, False, True]


def test_a_press_does_edit_s_undo_or_redo_and_nothing_once_the_keys_are_the_viewer_s(monkeypatch):
    done = []
    monkeypatch.setattr(Window, "undo_edit", lambda self: done.append("undo"))
    monkeypatch.setattr(Window, "redo_edit", lambda self: done.append("redo"))
    over = Over(["page_undo", "page_redo", "page_undo"])
    app = Window(over)
    ui.keys_tick(app, over)
    assert done == ["undo", "redo", "undo"]
    assert [what for _t, what in app._see_acts] == ["the key of page_undo", "the key of page_redo",
                                                    "the key of page_undo"]
    app.role_var.set("reader")
    over.pressed = ["page_undo"]  # (pressed as Reader mode was chosen: on its way all the same)
    ui.keys_tick(app, over)
    app.role_var.set("translator")
    over.on, over.pressed = False, ["page_redo"]  # (and as the translation was hidden)
    ui.keys_tick(app, over)
    assert done == ["undo", "redo", "undo"] and over.edit_wanted == [True, False, False]


def test_with_nothing_to_undo_the_keys_stay_taslation_s_and_the_status_line_says_so():
    over = Over(["page_undo", "page_redo"])
    app = Window(over)
    assert len(app.history) == 0
    ui.keys_tick(app, over)
    assert over.edit_wanted == [True] and app.said == ["Nothing to undo.", "Nothing to redo."]
    app.busy, over.pressed = True, ["page_undo"]  # (a page at work: the key held, the press does nothing, as Edit's)
    ui.keys_tick(app, over)
    assert over.edit_wanted == [True, True] and app.said == ["Nothing to undo.", "Nothing to redo."]


# ------------------------------------------------------------------ the menus
def menu_of(root, build):
    menu = tk.Menu(root, tearoff=0)
    build(menu)
    return menu


def accelerators(menu):
    end = menu.index("end")
    return {menu.entrycget(i, "label"): menu.entrycget(i, "accelerator")
            for i in range(0 if end is None else int(end) + 1) if menu.type(i) != "separator"}


def cascade(menu, label):
    end = int(menu.index("end"))
    index = next(i for i in range(end + 1) if menu.type(i) == "cascade" and menu.entrycget(i, "label") == label)
    return menu.nametowidget(menu.entrycget(index, "menu"))


def test_the_edit_menu_names_the_keys_beside_undo_and_redo_in_both_menus(hidden_root):
    states = {}
    app = SimpleNamespace(_see_through=SimpleNamespace(key_state=lambda name: states.get(name, ""), on=True),
                          settings=SimpleNamespace(add_area_key=True, see_through_indicators=True), _see_hidden=True,
                          keymap=Keymap(), role_var=None, _format_clip=None, _ordering=None, _chosen_region=None,
                          _also_chosen=[], ui_lang_var=tk.StringVar(hidden_root, value="en"),
                          auto_var=tk.BooleanVar(hidden_root, value=False))

    def both():
        pane = accelerators(menu_of(hidden_root, lambda m: groups.build(app, "edit", m)))
        button = accelerators(cascade(menu_of(hidden_root, lambda m: see_menu.build_button(app, m)), "Edit"))
        return [(pane["Undo"], pane["Redo"]), (button["Undo"], button["Redo"])]

    assert both() == [("Ctrl+Z", "Ctrl+Y")] * 2
    states["page_redo"] = "refused"
    assert both() == [("Ctrl+Z", "Ctrl+Y (not available)")] * 2
    states.clear()
    app.keymap = Keymap().with_key("page_undo", "Alt-F9").with_key("page_redo", None)
    assert both() == [("Alt+F9", "")] * 2


# ------------------------------------------------------------------ Tools > Shortcut keys...
@pytest.fixture
def opened(hidden_root, monkeypatch):
    monkeypatch.setattr(dialog_mod, "place_window", lambda win, master: None)
    monkeypatch.setattr(dialog_mod.ShortcutKeysDialog, "deiconify", lambda self: None)
    handed, states = [], {}
    dialog = dialog_mod.ShortcutKeysDialog(hidden_root, Keymap(), lambda keymap: handed.append(keymap) or "",
                                           lambda name: states.get(name, ""))
    return SimpleNamespace(dialog=dialog, handed=handed, states=states)


def test_the_shortcut_keys_dialog_shows_and_changes_them(opened):
    d, tree = opened.dialog, opened.dialog.tree
    rows = [(tree.item(n, "text"), tree.set(n, "key"), tree.set(n, "where")) for n in ("page_undo", "page_redo",
                                                                                         "undo", "redo")]
    assert rows == [("Undo", "Ctrl+Z", "On the page"), ("Redo", "Ctrl+Y", "On the page"),
                    ("Undo", "Ctrl+Z", "Find and replace"), ("Redo", "Ctrl+Y, Ctrl+Shift+Z", "Find and replace")]
    opened.states["page_undo"] = "refused"
    d.show()
    assert tree.set("page_undo", "key") == "Ctrl+Z (not available)" and tree.set("undo", "key") == "Ctrl+Z"
    d.tree.selection_set("page_undo")
    d.change()
    assert d.press("F2") is False and "already the key of Show translation" in d.message_var.get()
    assert d.press("Control-Shift-z") is False and "the viewer's or the browsers'" in d.message_var.get()
    assert d.press("F8") is True and opened.handed[-1].of("page_undo") == ("F8",)
    assert opened.handed[-1].of("undo") == ("Control-z",)  # (Find and replace's own: unchanged)
    d.default()
    assert opened.handed[-1].of("page_undo") == ("Control-z",)


# ------------------------------------------------------------------ the dialogs' own keys
def test_find_and_replace_and_the_region_editor_keep_their_own_keys(hidden_root):
    """A dialog of TASlation's in front lets the page's keys go (`viewer_in_front`, above); its own Ctrl+Z and Ctrl+Y
    are Tk bindings of its window, the same whatever the page's keys are."""
    top = tk.Toplevel(hidden_root)
    top.withdraw()
    for keymap in (Keymap(), Keymap().with_key("page_undo", "F8").with_key("page_redo", None)):
        bound = shortcuts.bind_dialog(top, keymap, {"undo": lambda: None, "redo": lambda: None})
        assert {seq for _w, seq in bound} == {"<Control-Key-z>", "<Control-Lock-Key-Z>", "<Control-Key-y>",
                                              "<Control-Lock-Key-Y>", "<Control-Key-Z>", "<Control-Shift-Key-z>"}
        shortcuts.unbind(bound)
        assert keymap.of("copy_format") == ("Control-Shift-c",) and keymap.of("editor_next") == ("Alt-Down",)
    top.destroy()
