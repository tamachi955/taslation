"""Adding a region in the one mode (Edit > Add a place to translate) (`ui.see_edit`'s adding,
`capture.seethrough.SeeThrough`'s Insert key): the key held as the lettering's window's hot key only while it is wanted
and the viewer is in front (`_key_tick`, `viewer_in_front`), let go otherwise, a registration that fails counted and
logged once; a press of it handed to the Tk thread (``WM_HOTKEY``, `take_keys`), which starts or gives up adding; a
right click while adding gives it up; adding with in Reader mode (marks of no box, the rectangle stored and read);
Edit's Add a place to translate switch; the settings file's ``add_area_key = false`` (no dialog's: kept by a Save)
and View > Appearance...'s Start in Reader mode. A fake user32 only: no key is taken from this machine and nothing is sent to another
program."""

from __future__ import annotations

import logging
import tkinter as tk
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import SEE_THROUGH_CALLS, needs_windows
from PIL import Image

from taslation import panes as pn
from taslation import seethrough as st
from taslation.config import Settings
from taslation.i18n import CATALOGS, FEATURE_LANGUAGES
from taslation.capture import seethrough as window
from taslation.locales.features import see_edit as edit_texts
from taslation.locales.features import settings_dialog as settings_texts
from taslation.ui import see_edit
from taslation.ui import seethrough as ui
from taslation.ui.dialogs import settings as dlg

VIEWER = 77
SIZE = (900, 800)


# ------------------------------------------------------------------ the key (the see-through window's side)
@pytest.fixture
def keyed(monkeypatch):
    """A see-through window with a fake user32 that records the hot key's registrations; *front* says whether the
    viewer is in front, *takes* whether a registration succeeds."""
    needs_windows(SEE_THROUGH_CALLS)
    calls = []
    state = SimpleNamespace(front=True, takes=True, calls=calls)

    def register(hwnd, ident, mods, vk):
        calls.append(("register", hwnd, ident, mods, vk))
        return 1 if state.takes else 0

    monkeypatch.setattr(window, "IS_WINDOWS", True)
    monkeypatch.setattr(window, "_user32", SimpleNamespace(
        RegisterHotKey=register,
        UnregisterHotKey=lambda hwnd, ident: calls.append(("unregister", hwnd, ident)) or 1,
        PostMessageW=lambda hwnd, message, w, l: 1,
        GetCapture=lambda: 0,
        ReleaseCapture=lambda: 1))
    monkeypatch.setattr(window, "viewer_in_front", lambda viewer: state.front and viewer == VIEWER)
    monkeypatch.setattr(window.ctypes, "get_last_error", lambda: 1409)  # (ERROR_HOTKEY_ALREADY_REGISTERED)
    see = window.SeeThrough()
    see.hwnd = 9
    state.see = see
    return state


def test_the_key_is_held_only_while_wanted_and_the_viewer_in_front_and_let_go_otherwise(keyed):
    see = keyed.see
    see._key_tick(VIEWER)
    assert keyed.calls == [] and not see.key_held()  # (not wanted yet: Settings' row off, or the window shown)
    see.set_add_key(True)
    see._key_tick(VIEWER)
    assert keyed.calls == [("register", 9, window.HOTKEY_ID, window.MOD_NOREPEAT, window.VK_INSERT)]
    assert see.key_held() and see.counts["key_registered"] == 1
    see._key_tick(VIEWER)
    assert len(keyed.calls) == 1  # (held: not registered again at every look)
    keyed.front = False  # (another program or a dialog of ours in front, or the viewer minimised)
    see._key_tick(VIEWER)
    assert keyed.calls[-1] == ("unregister", 9, window.HOTKEY_ID) and not see.key_held()
    assert see.counts["key_released"] == 1
    see._key_tick(VIEWER)
    assert len(keyed.calls) == 2  # (let go of once)
    keyed.front = True
    see._key_tick(VIEWER)
    assert see.key_held() and see.counts["key_registered"] == 2
    see._key_tick(0)  # (no viewer chosen, or it has gone)
    assert not see.key_held() and see.counts["key_released"] == 2
    see._key_tick(VIEWER)
    see.set_add_key(False)  # (Settings' row unticked: let go of at the next look)
    assert see.key_held()
    see._key_tick(VIEWER)
    assert not see.key_held() and see.counts["key_released"] == 3
    assert [n["on"] for n in see.notes if n["ev"] == "key_held"] == [1, 0, 1, 0, 1, 0]


def test_a_registration_that_fails_is_counted_logged_once_and_tried_again_only_after_a_let_go(keyed, caplog):
    see = keyed.see
    keyed.takes = False  # (another program holds Insert)
    see.set_add_key(True)
    with caplog.at_level(logging.INFO, logger=window.__name__):
        see._key_tick(VIEWER)
        see._key_tick(VIEWER)
        assert not see.key_held() and see.counts["key_failed"] == 1 and len(keyed.calls) == 1  # (not at every look)
        keyed.front = False
        see._key_tick(VIEWER)
        assert ("unregister", 9, window.HOTKEY_ID) not in keyed.calls  # (none held: none let go of)
        keyed.front = True
        see._key_tick(VIEWER)
        assert see.counts["key_failed"] == 2 and len(keyed.calls) == 2
    lines = [r for r in caplog.records if "key of Add a place to translate could not be taken" in r.getMessage()]
    assert len(lines) == 1 and "1409" in lines[0].getMessage()
    assert [n["error"] for n in see.notes if n["ev"] == "key_failed"] == [1409, 1409]
    keyed.takes = True
    keyed.front = False
    see._key_tick(VIEWER)
    keyed.front = True
    see._key_tick(VIEWER)
    assert see.key_held()  # (free again: taken)


def test_a_press_of_the_key_is_handed_to_the_tk_thread_and_another_hot_key_is_not(keyed):
    see = keyed.see
    window._key_hooks[see.hwnd] = see._hot_key
    try:
        assert window._proc(see.hwnd, window.WM_HOTKEY, window.HOTKEY_ID, 0) == 0
        assert window._proc(see.hwnd, window.WM_HOTKEY, 12, 0) == 0  # (another id: nothing)
        assert window._proc(1234, window.WM_HOTKEY, window.HOTKEY_ID, 0) == 0  # (another window: nothing)
    finally:
        window._key_hooks.pop(see.hwnd, None)
    taken = see.take_keys()
    assert len(taken) == 1 and see.counts["keys"] == 1 and see.take_keys() == []


def test_the_key_or_a_right_click_while_a_rectangle_is_drawn_gives_the_adding_up(keyed):
    see = keyed.see
    marks = st.Marks(key=5, boxes=(), adding=True, serial=1)
    see._marks_live = marks
    see._last_look = (None, (), st.Seen(), 1, 0.0, (0, 0), SIZE, True)
    see._edit_redraw = lambda: None
    see._edit_takes = True  # (marks handed: the window takes the mouse)
    see._press = {"adding": True, "start": (10, 10), "now": (40, 40), "moved": True, "marks": marks}
    see._hot_key(window.HOTKEY_ID)
    assert see._press is None and see.take_edits() == [] and len(see.take_keys()) == 1  # (the Tk side gives it up)
    see._press = {"adding": True, "start": (10, 10), "now": (40, 40), "moved": True, "marks": marks}
    see._edit_message(window.WM_RBUTTONDOWN, 0, 0)
    (event,) = see.take_edits()
    assert see._press is None and event["kind"] == "add" and event["box"] is None and event["marks"] == 1
    see._marks_live = st.Marks(key=5, boxes=((1, 1, 30, 30),), serial=2)  # (Edit, nothing to add: a right click
    see._edit_message(window.WM_RBUTTONDOWN, 0, 0)  # only gives up a drag)
    assert see.take_edits() == []


def test_the_delete_key_is_held_only_while_a_region_is_chosen_and_the_viewer_in_front_apart_from_insert(keyed):
    see = keyed.see
    assert window.VK_DELETE == 0x2E and window.DELETE_ID != window.HOTKEY_ID
    see.set_delete_key(True)  # (the Tk thread: editing, a region chosen)
    see._key_tick(VIEWER)
    assert keyed.calls == [("register", 9, window.DELETE_ID, window.MOD_NOREPEAT, window.VK_DELETE)]
    assert see.delete_held() and not see.key_held() and see.counts["delete_registered"] == 1  # (Insert not wanted)
    see.set_add_key(True)
    see._key_tick(VIEWER)
    assert keyed.calls[-1] == ("register", 9, window.HOTKEY_ID, window.MOD_NOREPEAT, window.VK_INSERT)
    assert len(keyed.calls) == 2 and see.delete_held() and see.key_held()  # (each its own, Delete not again)
    see.set_delete_key(False)  # (the choice dropped: let go of at the next look, Insert kept)
    see._key_tick(VIEWER)
    assert keyed.calls[-1] == ("unregister", 9, window.DELETE_ID) and not see.delete_held() and see.key_held()
    see.set_delete_key(True)
    see._key_tick(VIEWER)
    keyed.front = False  # (another program in front: both let go of)
    see._key_tick(VIEWER)
    assert keyed.calls[-2:] == [("unregister", 9, window.HOTKEY_ID), ("unregister", 9, window.DELETE_ID)]
    assert not see.delete_held() and see.counts["delete_released"] == 2
    assert [n["on"] for n in see.notes if n["ev"] == "delete_held"] == [1, 0, 1, 0]
    assert see.report_facts()["delete_held"] is False


def test_a_delete_key_held_by_another_program_is_logged_once_and_insert_still_taken(keyed, caplog):
    see = keyed.see
    keyed.takes = False
    see.set_delete_key(True)
    with caplog.at_level(logging.INFO, logger=window.__name__):
        see._key_tick(VIEWER)
        see._key_tick(VIEWER)
        assert not see.delete_held() and see.counts["delete_failed"] == 1 and len(keyed.calls) == 1
        keyed.front = False
        see._key_tick(VIEWER)
        keyed.front = True
        see._key_tick(VIEWER)
        assert see.counts["delete_failed"] == 2
    lines = [r for r in caplog.records if "key of Drop the chosen regions could not be taken" in r.getMessage()]
    assert len(lines) == 1 and "1409" in lines[0].getMessage()
    assert "Edit > Drop the chosen regions still works" in lines[0].getMessage()
    assert not any("Add a place to translate could not" in r.getMessage() for r in caplog.records)
    keyed.takes = True
    see.set_add_key(True)
    see._key_tick(VIEWER)
    assert see.key_held() and not see.delete_held()  # (Delete not tried again until let go of; Insert its own)


def test_a_press_of_delete_is_handed_to_the_tk_thread_and_gives_a_box_held_up(keyed):
    see = keyed.see
    window._key_hooks[see.hwnd] = see._hot_key
    try:
        assert window._proc(see.hwnd, window.WM_HOTKEY, window.DELETE_ID, 0) == 0
    finally:
        window._key_hooks.pop(see.hwnd, None)
    assert len(see.take_deletes()) == 1 and see.counts["deletes"] == 1 and see.take_deletes() == []
    assert see.take_keys() == []  # (not Insert's)
    marks = st.Marks(key=5, boxes=((10, 10, 60, 60),), serial=1)
    see._marks_live = marks
    see._last_look = (None, (), st.Seen(), 1, 0.0, (0, 0), SIZE, True)
    see._edit_redraw = lambda: None
    see._edit_takes = True
    see._press = {"index": 0, "grip": "move", "start": (20, 20), "now": (40, 40), "moved": True, "marks": marks}
    see._last_click = (5, 0, (10, 10, 60, 60), 0.0, (20, 20))
    see._hot_key(window.DELETE_ID)  # (while a box is dragged: given up, nothing moved)
    assert see._press is None and see._last_click is None and see.take_edits() == [] and len(see.take_deletes()) == 1


def test_viewer_in_front_is_the_viewer_or_a_window_of_its_own_and_not_minimised(monkeypatch):
    needs_windows(SEE_THROUGH_CALLS)
    from taslation.capture import windows

    monkeypatch.undo()  # (the suite's stand-in for it gone, `conftest.no_real_hot_key`: the real one, on fakes)
    real = window.viewer_in_front
    monkeypatch.setattr(window, "IS_WINDOWS", True)
    shown = SimpleNamespace(front=500, iconic=False, alive=True)
    monkeypatch.setattr(window, "_user32", SimpleNamespace(
        IsWindow=lambda hwnd: shown.alive, IsIconic=lambda hwnd: shown.iconic,
        GetForegroundWindow=lambda: shown.front))
    owners = {500: "viewer", 600: "own", 700: "other"}
    monkeypatch.setattr(windows, "foreground_owner", lambda front, viewer: owners[front])
    assert real(VIEWER) is True
    for front in (600, 700, 0):
        shown.front = front
        assert real(VIEWER) is False, front
    shown.front, shown.iconic = 500, True
    assert real(VIEWER) is False
    shown.iconic, shown.alive = False, False
    assert real(VIEWER) is False
    assert real(0) is False


def test_the_tick_wants_the_key_only_with_the_window_hidden_and_the_setting_on(tmp_path, monkeypatch):
    wanted = []
    over = SimpleNamespace(follow=lambda hwnd: None, set_hover_delay=lambda ms: None, set_add_key=wanted.append)
    for name in ("present", "panes_tick", "keep_hidden", "front_tick"):
        monkeypatch.setattr(ui, name, lambda app: None)
    monkeypatch.setattr(see_edit, "tick", lambda app, over: None)
    from taslation.ui import see_menu

    monkeypatch.setattr(see_menu, "chooser_tick", lambda app: None)
    monkeypatch.setattr(window, "viewer_dpi", lambda hwnd: 96)
    settings = Settings(state_dir=tmp_path / "state", config_path=tmp_path / "taslation.toml")
    app = SimpleNamespace(_see_through=over, selected=None, settings=settings, _see_hidden=False)
    ui.tick(app)
    app._see_hidden = True
    ui.tick(app)
    settings.add_area_key = False
    ui.tick(app)
    assert wanted == [False, True, False]


# ------------------------------------------------------------------ the Tk side
class Over:
    def __init__(self, on=True):
        self.on, self.edits, self.marks, self.keys = on, [], [], []

    def take_edits(self):
        out, self.edits = self.edits, []
        return out

    def take_keys(self):
        out, self.keys = self.keys, []
        return out

    def set_edit(self, marks):
        self.marks.append(marks)


class Var:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


def add_app(role="reader", tmp_path=None):
    result = SimpleNamespace(original=Image.new("RGB", SIZE), regions=[], image=None)
    calls, said = [], []
    app = SimpleNamespace(_see_hidden=True, _see_through=Over(), role_var=Var(role), last_result=result, busy=False,
                          _ordering=None, _chosen_region=None, _also_chosen=[], _see_dpi=96, calls=calls, said=said,
                          pipeline=SimpleNamespace(annotations=object()), settings=SimpleNamespace(add_area_key=True))
    app._editing = lambda: role == "translator"
    app._result_on_show = lambda: True
    app._page_regions = lambda: list(result.regions)
    app.say = lambda text, **k: said.append(text)
    app._add_region = lambda box: (calls.append(("add", box)), setattr(app, "busy", True))
    return app


def test_the_key_starts_adding_with_edit_off_and_a_rectangle_is_stored_and_read():
    app = add_app()
    over = app._see_through
    see_edit.tick(app, over)
    assert over.marks[-1] is None  # (Reader mode, nothing to add: no marks, every click the viewer's)
    over.keys.append(1.0)  # (Insert pressed with the viewer in front)
    see_edit.tick(app, over)
    marks = over.marks[-1]
    assert see_edit.adding(app) and app.said == [see_edit.ADDING]
    assert marks is not None and marks.adding and marks.boxes == () and marks.key == id(app.last_result.original)
    over.edits.append({"press": 1, "marks": marks.serial, "key": marks.key, "kind": "add", "box": (10, 20, 90, 70)})
    see_edit.tick(app, over)
    assert app.calls == [("add", (10, 20, 90, 70))] and not see_edit.adding(app)
    app.busy = False
    see_edit.tick(app, over)
    assert over.marks[-1] is None  # (stored: back to reading, the page the viewer's again)


def test_the_key_again_a_right_click_or_another_page_gives_the_adding_up():
    app = add_app()
    over = app._see_through
    see_edit.toggle_adding(app)
    over.keys.append(1.0)
    see_edit.tick(app, over)
    assert not see_edit.adding(app) and app.said[-1] == see_edit.ADD_GIVEN_UP and over.marks[-1] is None
    see_edit.toggle_adding(app)
    marks = over.marks[-1]
    over.edits.append({"press": 1, "marks": marks.serial, "key": marks.key, "kind": "add", "box": None})
    see_edit.tick(app, over)  # (a right click, or a click without a drag)
    assert not see_edit.adding(app) and app.said[-1] == see_edit.ADD_GIVEN_UP and app.calls == []
    see_edit.toggle_adding(app)
    app._result_on_show = lambda: False  # (the viewer turned to a page not translated yet)
    see_edit.tick(app, over)
    assert not see_edit.adding(app) and over.marks[-1] is None


def test_with_edit_on_the_marks_keep_the_regions_while_adding():
    app = add_app(role="translator")
    app.last_result.regions = [SimpleNamespace(bbox=(100, 100, 200, 160), status="translated", kind="speech",
                                               flags=None, x0=100, y0=100)]
    see_edit.toggle_adding(app)
    marks = app._see_through.marks[-1]
    assert marks.adding and marks.boxes == ((100, 100, 200, 160),)


@pytest.mark.parametrize("change, said", [
    (lambda app: setattr(app, "_see_hidden", False), see_edit.ADD_NOT_NOW),
    (lambda app: setattr(app._see_through, "on", False), see_edit.ADD_NO_LETTERING),
    (lambda app: setattr(app, "busy", True), see_edit.ADD_NOT_NOW),
    (lambda app: setattr(app, "_result_on_show", lambda: False), see_edit.ADD_NOT_NOW),
    (lambda app: setattr(app, "last_result", None), see_edit.ADD_NOT_NOW),
    (lambda app: setattr(app.pipeline, "annotations", None), see_edit.ADD_NO_BOOK),
])
def test_where_no_area_can_be_added_the_status_says_why_and_nothing_begins(change, said):
    app = add_app()
    change(app)
    assert see_edit.start_adding(app) is False
    assert app.said == [said] and not see_edit.adding(app) and app._see_through.marks == []


# ------------------------------------------------------------------ Edit > Add a place to translate
def test_add_area_is_edits_switch_ticked_while_adding_and_no_row_of_the_left_pane(tmp_path, hidden_root):
    from test_see_panes import fake_app

    from taslation.ui import groups

    app = fake_app(tmp_path, role_var=Var("reader"), _see_hidden=True)
    assert "add_area" not in [r.name for r in ui.left_rows(app)] and "add_area" not in ui.PANE_ACTIONS
    app.ui_lang_var = tk.StringVar(hidden_root, value="en")
    menu = tk.Menu(hidden_root, tearoff=0)
    groups.build(app, "edit", menu)
    labels = [menu.entrycget(i, "label") if menu.type(i) != "separator" else "-"
              for i in range(int(menu.index("end")) + 1)]
    at = labels.index(see_edit.ADD_AREA)
    assert menu.type(at) == "checkbutton" and menu.entrycget(at, "state") == "normal"  # (in Reader mode too)
    assert menu._see_vars["adding"].get() is False
    app._see_adding = True
    groups.build(app, "edit", menu)
    assert menu._see_vars["adding"].get() is True  # (ticked while a text area is to be added)


def test_a_pressed_button_is_drawn_on_the_accent_plate():
    rows = [pn.Row("lettering", "Show translation"), pn.Row("lettering", "Show translation", on=True)]
    picture = pn.render(rows, 160, "en", 96, pn.DARK)
    (_n, plain), (_m, pressed) = picture.hits
    colour = []
    for box in (plain, pressed):
        x, y = box[2] - 4, (box[1] + box[3]) // 2  # (the plate's right end: no words there)
        colour.append(tuple(int(v) for v in picture.bgra[y, x, :3][::-1]))  # (premultiplied RGB)
    alpha = pn.ALPHA / 255
    for got, wanted in zip(colour, (pn.DARK.plate, pn.DARK.accent)):
        assert all(abs(g - w * alpha) <= 2 for g, w in zip(got, wanted)), (got, wanted)


# ------------------------------------------------------------------ the words
def test_the_new_words_are_in_every_language_and_name_the_controls_as_the_window_does():
    new = (see_edit.ADD_AREA, see_edit.ADDING, see_edit.ADD_NOT_NOW, see_edit.ADD_NO_LETTERING)
    for english in new:
        assert sorted(edit_texts.TEXTS[english]) == sorted(FEATURE_LANGUAGES), english
    for gone in ("Add area (Insert)", "Add area", "Add a text area"):  # (no key named; the two entries one now)
        assert gone not in edit_texts.TEXTS, gone
    for code in FEATURE_LANGUAGES:
        catalog = CATALOGS[code]
        area = catalog[see_edit.ADD_AREA]
        assert area.lower() in catalog[see_edit.ADDING].lower(), code
        assert catalog["Show translation"].lower() in catalog[see_edit.ADD_NO_LETTERING].lower(), code
    for english in ("Start in Reader mode", dlg.START_READER_TIP):
        assert sorted(settings_texts.TEXTS[english]) == sorted(FEATURE_LANGUAGES), english
    # (the checkbox of the key that adds a place to translate is gone: the settings file's add_area_key alone)
    assert "The key that adds a place to translate" not in settings_texts.TEXTS
    for code in FEATURE_LANGUAGES:
        catalog = CATALOGS[code]
        assert catalog[see_edit.READER_MODE].lower() in catalog["Start in Reader mode"].lower(), code


# ------------------------------------------------------------------ Settings
@pytest.fixture
def in_force(tmp_path, monkeypatch):
    monkeypatch.setattr(dlg, "place_window", lambda win, parent=None: None)
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", config_path=tmp_path / "taslation.toml")


def test_the_key_that_adds_a_text_area_is_no_dialog_s_and_a_file_s_off_is_kept(hidden_root, in_force):
    """No checkbox for it (Tools > Shortcut keys... gives the action no key); a file an earlier version wrote with
    ``add_area_key = false`` keeps it, and a Save of another setting leaves its line as it was."""
    in_force.config_path.write_text("add_area_key = false\n", encoding="utf-8")
    loaded = Settings.from_toml(in_force.config_path).with_overrides(state_dir=in_force.state_dir,
                                                                    models_dir=in_force.models_dir)
    assert loaded.add_area_key is False
    got = []
    d = dlg.SettingsDialog(hidden_root, loaded, on_saved=got.append)
    assert "add_area_key" not in d.extra and "add_area_key" not in d.values()
    d.extra["role"].set(True)
    assert d.save() is True and got == [{"role": "reader"}]
    assert in_force.config_path.read_text(encoding="utf-8").startswith("add_area_key = false\n")
    assert Settings.from_toml(in_force.config_path).add_area_key is False


def test_start_in_reader_mode_is_off_by_default_and_is_the_reader_role(hidden_root, in_force):
    got = []
    d = dlg.SettingsDialog(hidden_root, in_force, on_saved=got.append)
    assert in_force.role == "translator" and d.extra["role"].get() is False and d.values()["role"] == "translator"
    d.extra["role"].set(True)
    assert d.save() is True and got == [{"role": "reader"}]
    assert Settings.from_toml(in_force.config_path).role == "reader"
    in_force.role = "reader"
    d.destroy()
    d = dlg.SettingsDialog(hidden_root, in_force, on_saved=got.append)
    assert d.extra["role"].get() is True
    d.extra["role"].set(False)
    assert d.save() is True and got[-1] == {"role": "translator"}
    row = next(row for row in dlg.EXTRA_ROWS if row.key == "role")
    assert row.ticked("reader") and not row.ticked("translator") and row.value_of(True) == "reader"


def test_a_settings_file_of_before_keeps_the_role_it_says(tmp_path):
    for role in ("reader", "translator"):
        path = tmp_path / f"{role}.toml"
        path.write_text(f'role = "{role}"\n', encoding="utf-8")
        assert Settings.from_toml(path).role == role
    path = tmp_path / "none.toml"
    path.write_text("", encoding="utf-8")
    assert Settings.from_toml(path).role == "translator"  # (none said: editing, the default)


def test_the_row_leaves_the_page_alone():
    rows = {row.key: row for row in dlg.SHOWN_ROWS}
    assert "role" in rows and not rows["role"].page and "add_area_key" not in rows
    assert not {"add_area_key", "role"} & dlg.PAGE_SETTINGS
