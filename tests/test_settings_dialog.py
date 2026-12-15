"""The Settings dialog (Settings... in the left pane) and the settings file it writes: the writer keeps the file's notes and
other lines, a new file is the example with every setting a note, the keys this version does not know are named once
(by name only), what Save and Open settings file do, and how the window applies what was saved. Dialogs on the shared
hidden root, never mapped where it can be helped."""

from __future__ import annotations

import re
import tkinter as tk
import tkinter.font as tkfont
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

from taslation import cli
from taslation.config import (NEW_FILE_HEADER, ConfigError, Settings, create_settings_file, edit_settings_text,
                              new_settings_text, setting_names, settings_file, toml_value, write_settings)
from taslation.devices import EngineFacts, StageDevice
from taslation.i18n import UI_LANGUAGES, _, set_language
from taslation.pipeline import Pipeline
from taslation.render import artwork
from taslation.ui import app as app_mod
from taslation.ui.dialogs import settings as dlg
from taslation.ui.dialogs.caches import ERROR_COLOUR

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "taslation.toml.example"


# ------------------------------------------------------------------ the writer
def test_a_setting_s_own_line_takes_the_new_value_and_keeps_its_note_where_it_was():
    text = 'translator_model = "mine"  # mine\nmin_font_size = 9         # the smallest\n'
    out = edit_settings_text(text, {"min_font_size": 14}).splitlines()
    assert out[0] == 'translator_model = "mine"  # mine'
    assert out[1].startswith("min_font_size = 14 ") and out[1].endswith("# the smallest")
    assert out[1].index("#") == text.splitlines()[1].index("#")


def test_a_setting_that_is_a_note_becomes_the_setting_and_a_missing_one_goes_at_the_end_of_the_settings():
    text = 'translator_model = "mine"\n# min_font_size = 9   # note\n\n[other]\nx = 1\n'
    out = edit_settings_text(text, {"min_font_size": 14, "uppercase": True})
    lines = out.splitlines()
    assert lines[1].startswith("min_font_size = 14") and lines[1].endswith("# note")
    assert lines[2] == "uppercase = true" and lines[3] == "" and lines[4] == "[other]"
    assert tomllib.loads(out) == {"translator_model": "mine", "min_font_size": 14, "uppercase": True, "other": {"x": 1}}


def test_a_file_with_a_taslation_table_is_written_in_that_table():
    text = '[taslation]\nmin_font_size = 9 # n\n\n[other]\nmin_font_size = 5\n'
    data = tomllib.loads(edit_settings_text(text, {"min_font_size": 14, "uppercase": True}))
    assert data == {"taslation": {"min_font_size": 14, "uppercase": True}, "other": {"min_font_size": 5}}


def test_strings_with_quotes_and_hashes_and_arrays_are_written_as_toml():
    text = 'target_language = "a#b"   # c\nmargins = [0, 0, 0, 0]  # m\n'
    out = edit_settings_text(text, {"target_language": 'x"y #z', "margins": (1, 2, 3, 4)})
    assert tomllib.loads(out) == {"target_language": 'x"y #z', "margins": [1, 2, 3, 4]}
    assert out.splitlines()[0].endswith("# c") and out.splitlines()[1].endswith("# m")
    assert [toml_value(v) for v in (True, 3, 1.25, 2.0, "日本", [1, 2])] == [
        "true", "3", "1.25", "2.0", '"日本"', "[1, 2]"]


def test_write_settings_changes_the_lines_of_its_settings_alone(tmp_path):
    path = tmp_path / "taslation.toml"
    before = EXAMPLE.read_text(encoding="utf-8")
    path.write_text(before, encoding="utf-8")
    values = {"min_font_size": 10, "uppercase": True, "ui_scale": 1.25, "see_through_indicators": False,
              "detect_model": "on", "art_erase": "lama"}
    assert write_settings(path, values) == path
    old, new = before.splitlines(), path.read_text(encoding="utf-8").splitlines()
    assert len(old) == len(new)
    differ = [(a, b) for a, b in zip(old, new) if a != b]
    assert {b.split("=")[0].strip() for _a, b in differ} == set(values)
    for a, b in differ:
        if "#" in a:
            assert b.split("#", 1)[1] == a.split("#", 1)[1]  # the note stays
    loaded = Settings.from_toml(path)
    assert {key: getattr(loaded, key) for key in values} == values and loaded.ignored_keys == ()


def test_write_settings_refuses_what_does_not_fit_and_leaves_the_file_as_it_was(tmp_path):
    path = tmp_path / "taslation.toml"
    path.write_text("# mine\nmin_font_size = 9\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        write_settings(path, {"no_such_setting": 1})
    with pytest.raises(ConfigError):
        write_settings(path, {"min_font_size": 30, "max_font_size": 20})
    with pytest.raises(ConfigError):
        write_settings(path, {"ui_scale": 9.0})
    assert path.read_text(encoding="utf-8") == "# mine\nmin_font_size = 9\n"


def test_a_file_with_windows_line_ends_keeps_them(tmp_path):
    path = tmp_path / "taslation.toml"
    path.write_bytes(b"# mine\r\nmin_font_size = 9\r\n")
    write_settings(path, {"min_font_size": 10, "uppercase": True})
    assert path.read_bytes() == b"# mine\r\nmin_font_size = 10\r\nuppercase = true\r\n"


# ------------------------------------------------------------------ a new file
def test_a_new_file_is_the_example_with_every_setting_a_note(tmp_path):
    path = tmp_path / "state" / "taslation.toml"
    assert create_settings_file(path, EXAMPLE) is True
    text = path.read_text(encoding="utf-8")
    assert text.startswith(NEW_FILE_HEADER)
    assert tomllib.loads(text) == {}  # nothing is held at a default
    active = [line for line in EXAMPLE.read_text(encoding="utf-8").splitlines() if re.match(r"^[a-z_]+ *=", line)]
    assert len(active) > 40 and all("# " + line in text.splitlines() for line in active)
    loaded = Settings.from_toml(path)
    assert loaded.changed_from_defaults() == {} and loaded.ignored_keys == ()
    path.write_text("min_font_size = 12\n", encoding="utf-8")
    assert create_settings_file(path, EXAMPLE) is False  # an existing file is never replaced
    assert path.read_text(encoding="utf-8") == "min_font_size = 12\n"
    assert new_settings_text(tmp_path / "no example") == NEW_FILE_HEADER


def test_the_example_names_every_setting_of_the_dialog_and_no_key_this_version_does_not_know():
    keys = set(re.findall(r"^([a-z_]+) *=", EXAMPLE.read_text(encoding="utf-8"), re.M))
    assert set(dlg.KEYS) <= keys and keys <= setting_names()


def test_the_settings_file_is_the_one_read_else_the_one_found_else_in_the_state_folder(tmp_path, monkeypatch):
    read = tmp_path / "read.toml"
    assert settings_file(Settings(state_dir=tmp_path, config_path=read)) == read
    found = tmp_path / "found.toml"
    monkeypatch.setattr(Settings, "config_file", staticmethod(lambda *a, **k: found))
    assert settings_file(Settings(state_dir=tmp_path)) == found
    monkeypatch.setattr(Settings, "config_file", staticmethod(lambda *a, **k: None))
    assert settings_file(Settings(state_dir=tmp_path / "state")) == tmp_path / "state" / "taslation.toml"


# ------------------------------------------------------------------ the keys this version does not know
def test_unknown_keys_are_named_once_by_name_alone(tmp_path, hidden_root):
    path = tmp_path / "taslation.toml"
    path.write_text('b_key = "a title of mine"\na_key = 1\nmin_font_size = 10\n', encoding="utf-8")
    settings = Settings.from_toml(path).with_overrides(state_dir=tmp_path / "state")
    assert settings.ignored_keys == ("a_key", "b_key") and settings.min_font_size == 10
    told = []

    def tell(master, text, **kw):
        told.append((text, kw))

    assert dlg.warn_ignored(hidden_root, settings, tell) is True
    assert told == [("TASlation does not know these settings in taslation.toml and leaves them out: a_key, b_key. "
                     "Tools > Open settings file opens it.", {"icon": "info", "wait": False})]
    assert "a title of mine" not in told[0][0]
    assert dlg.warn_ignored(hidden_root, settings, tell) is False and len(told) == 1  # (the next start too)
    other = settings.with_overrides(ignored_keys=("c_key",))
    assert dlg.warn_ignored(hidden_root, other, tell) is True and "c_key" in told[-1][0]
    assert dlg.warn_ignored(hidden_root, Settings(state_dir=tmp_path), tell) is False
    set_language("ja")
    note = dlg.ignored_note(settings)
    assert "「ツール」>「設定ファイルを開く」" in note and "a_key, b_key" in note


def test_the_command_line_names_unknown_keys_and_not_their_values(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TASLATION_STATE_DIR", str(tmp_path / "state"))
    path = tmp_path / "taslation.toml"
    path.write_text('no_such = "a title of mine"\n', encoding="utf-8")
    settings = cli.load_settings(cli.build_parser().parse_args(["--config", str(path), "doctor"]))
    err = capsys.readouterr().err
    assert settings.ignored_keys == ("no_such",)
    assert "no_such" in err and "a title of mine" not in err


def test_the_old_window_s_settings_in_a_file_load_and_are_left_out(tmp_path, caplog):
    path = tmp_path / "taslation.toml"
    path.write_text("always_on_top = true\nsee_through = false\nmin_font_size = 10\n", encoding="utf-8")
    with caplog.at_level("INFO", logger="taslation.config"):
        loaded = Settings.from_toml(path)
    assert loaded.min_font_size == 10 and loaded.ignored_keys == () and not hasattr(loaded, "always_on_top")
    said = [r.getMessage() for r in caplog.records if "former window" in r.getMessage()]
    assert said == ["settings of TASlation's former window left out (they do nothing now): always_on_top, see_through"]


# ------------------------------------------------------------------ the dialog
@pytest.fixture
def in_force(tmp_path, monkeypatch):
    monkeypatch.setattr(dlg, "place_window", lambda win, parent=None: None)
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", config_path=tmp_path / "taslation.toml")


def test_the_dialog_shows_the_settings_in_force(hidden_root, in_force):
    d = dlg.SettingsDialog(hidden_root, in_force)
    assert d.title() == "Settings" and d.resizable() == (False, False)
    assert d.values() == {key: getattr(in_force, key) for key in dlg.KEYS}
    assert d.path == in_force.config_path and d.path_field.get() == str(in_force.config_path)
    assert d.scale.get() == "100 %" and dlg.scale_of("125 %") == 1.25 and dlg.scale_label(1.75) == "175 %"
    frames = [str(w.cget("text")) for w in _all(d.general_tab.content) if w.winfo_class() == "TLabelframe"]
    assert frames == ["Lettering", "Fitting lettering into bubbles", "Dialogs"]  # (no box of the page models)


def test_save_writes_what_changed_and_hands_it_on(hidden_root, in_force):
    got = []

    def saved(changed):
        got.append(changed)
        for key, value in changed.items():  # as App._settings_saved does
            setattr(in_force, key, value)

    d = dlg.SettingsDialog(hidden_root, in_force, on_saved=saved)
    d.sizes["min_font_size"].set("10")
    d.uppercase.set(True)
    d.extra["see_through_indicators"].set(False)
    d.system.gpu_short.set(True)
    assert d.save() is True
    changed = {"min_font_size": 10, "uppercase": True, "see_through_indicators": False, "gpu_short": "processor"}
    assert got == [changed] and d.message_var.get() == "Saved. The changes apply now."
    text = in_force.config_path.read_text(encoding="utf-8")
    assert text.startswith(NEW_FILE_HEADER) and '# state_dir = "~/.taslation"' in text
    loaded = Settings.from_toml(in_force.config_path)
    assert {key: getattr(loaded, key) for key in changed} == changed
    assert d.save() is True and d.message_var.get() == "Nothing changed." and len(got) == 1
    d.scale.set("125 %")
    assert d.save() is True and got[-1] == {"ui_scale": 1.25}
    assert d.message_var.get().replace("\n", " ") == (
        "Saved. The changes apply now. The new text size shows in full after a restart.")


@pytest.mark.parametrize("low, high, readable", [("30", "20", "0"), ("3", "20", "0"), ("9", "64", "70"),
                                                  ("x", "64", "11")])
def test_save_refuses_sizes_that_do_not_fit_together(hidden_root, in_force, low, high, readable):
    got = []
    d = dlg.SettingsDialog(hidden_root, in_force, on_saved=got.append)
    for key, value in zip(dlg.SIZE_KEYS, (low, high, readable)):
        d.sizes[key].set(value)
    assert d.save() is False and got == [] and not in_force.config_path.exists()
    assert d.message_var.get().replace("\n", " ") == dlg.size_problem(-1, -1, -1)
    assert str(d.message_label.cget("foreground")) == ERROR_COLOUR


def test_open_settings_file_makes_the_file_first_and_opens_it(hidden_root, in_force, monkeypatch):
    opened = []
    monkeypatch.setattr(dlg, "open_in_editor", opened.append)
    d = dlg.SettingsDialog(hidden_root, in_force)
    assert d.open_file() == in_force.config_path and opened == [in_force.config_path]
    assert in_force.config_path.read_text(encoding="utf-8").startswith(NEW_FILE_HEADER)
    assert d.message_var.get().replace("\n", " ") == (
        'The file was made: every setting in it is a note until you delete its "#".')
    assert d.open_file() == in_force.config_path and len(opened) == 2
    assert d.message_var.get() == "Changes made in the file apply at the next start."

    def refused(path):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(dlg, "open_in_editor", refused)
    assert d.open_file() is None and d.message_var.get() == "Could not open the file: Access is denied"


def test_the_dialog_in_japanese(hidden_root, in_force):
    set_language("ja")
    d = dlg.SettingsDialog(hidden_root, in_force)
    assert d.title() == "設定" and [d.pages.tab(t, "text") for t in d.pages.tabs()] == ["全般", "システム"]
    headings = [str(w.cget("text")) for w in d.system.table.grid_slaves(row=0)]
    assert sorted(headings) == sorted(["段階", "実行場所", "モデル"])
    d.system.update_check.set(True)
    assert d.values()["update_check"] == "daily"


def test_the_look_for_a_new_version_is_off_until_its_box_is_ticked_and_saved(hidden_root, in_force):
    got = []
    d = dlg.SettingsDialog(hidden_root, in_force, on_saved=got.append)
    assert d.values()["update_check"] == "off" and not d.system.update_check.get()
    d.system.update_check.set(True)
    assert d.save() is True and got == [{"update_check": "daily"}]
    loaded = Settings.from_toml(in_force.config_path)
    assert loaded.update_check == "daily"
    again = dlg.SettingsDialog(hidden_root, loaded)
    assert again.system.update_check.get() and again.changed() == {}


# ------------------------------------------------------------------ Translate on (``translator_device``)
def test_translate_on_is_saved_for_the_next_start_and_read_back(hidden_root, in_force):
    """The processor is written as ``translator_device = "cpu"`` and Save says it takes effect from the next start;
    the settings in force keep the session's value (the window's `App._settings_saved` leaves it out), the dialog
    compares with what it saved, a dialog opened later in the session (the window's record) and one at the next start
    (the file) show it, and Automatic writes it empty again."""
    window = SimpleNamespace(settings=in_force)
    got = []

    def saved(changed):
        got.append(changed)
        app_mod.App._settings_saved(window, changed)

    d = dlg.SettingsDialog(hidden_root, in_force, on_saved=saved)
    assert d.values()["translator_device"] == "" and d.changed() == {}
    d.system.device_var.set("The processor")
    assert d.changed() == {"translator_device": "cpu"}
    assert d.save() is True and got == [{"translator_device": "cpu"}]
    assert d.message_var.get().replace("\n", " ") == (
        'Saved. "Translate on" takes effect from the next start of TASlation.')
    assert in_force.translator_device == ""  # (this session goes on as it started)
    assert d.saved == {"translator_device": "cpu"} and d.changed() == {}
    assert d.save() is True and d.message_var.get() == "Nothing changed." and len(got) == 1
    assert Settings.from_toml(in_force.config_path).translator_device == "cpu"
    later = dlg.SettingsDialog(hidden_root, in_force, on_saved=saved, saved=d.saved)
    assert later.system.device_var.get() == "The processor" and later.changed() == {}
    loaded = Settings.from_toml(in_force.config_path).with_overrides(state_dir=in_force.state_dir,
                                                                    models_dir=in_force.models_dir)
    next_start = dlg.SettingsDialog(hidden_root, loaded)
    assert next_start.system.device_var.get() == "The processor" and next_start.changed() == {}
    later.system.device_var.set("Automatic")
    later.system.gpu_short.set(True)  # (with another setting: that one applies now, Translate on at the next start)
    assert later.save() is True and later.saved == {"translator_device": ""}
    assert later.message_var.get().replace("\n", " ") == (
        'Saved. The changes apply now. "Translate on" takes effect from the next start of TASlation.')
    assert Settings.from_toml(in_force.config_path).translator_device == ""
    assert (in_force.translator_device, in_force.gpu_short) == ("", "processor")


def test_a_file_s_gpu_is_kept_until_translate_on_is_changed(hidden_root, in_force):
    """``translator_device = "gpu"`` (the file's alone: not offered) is shown as it is and never written by a Save of
    another setting; choosing The processor writes "cpu"."""
    in_force.config_path.write_text('translator_device = "gpu"  # mine\n', encoding="utf-8")
    loaded = Settings.from_toml(in_force.config_path).with_overrides(state_dir=in_force.state_dir,
                                                                    models_dir=in_force.models_dir)
    window, got = SimpleNamespace(settings=loaded), []
    d = dlg.SettingsDialog(hidden_root, loaded,
                           on_saved=lambda changed: got.append(changed) or app_mod.App._settings_saved(window, changed))
    assert d.system.device_var.get() == "The GPU (as the settings file says)" and d.changed() == {}
    d.system.gpu_short.set(True)
    assert d.save() is True and got == [{"gpu_short": "processor"}]
    assert in_force.config_path.read_text(encoding="utf-8").startswith('translator_device = "gpu"  # mine\n')
    d.system.device_var.set("The processor")
    assert d.save() is True and got[-1] == {"translator_device": "cpu"}
    assert Settings.from_toml(in_force.config_path).translator_device == "cpu" and loaded.translator_device == "gpu"


# the settings the dialog no longer holds: the file alone has them (taslation.toml.example; ``translator_device`` is
# the System page's Translate on: tests/test_stage_devices.py)
FILE_ONLY = {"detect_model": "off", "art_erase": "lama", "load_model_at_start": False, "ocr_runs_on": "cpu",
             "translator_window_cache": "off"}


def test_a_file_with_the_settings_the_dialog_no_longer_holds_loads_and_keeps_them(hidden_root, in_force):
    """The page models' choice, the translation model's load at the start, where the OCR runs and the window cache
    left the dialog: a file that sets them loads as before (none of them unknown), the dialog neither shows nor writes
    them, and a Save of another setting leaves their lines as they were."""
    assert not set(FILE_ONLY) & set(dlg.KEYS) and not set(FILE_ONLY) & dlg.PAGE_SETTINGS
    lines = "".join(f"{key} = {toml_value(value)}  # mine\n" for key, value in FILE_ONLY.items())
    in_force.config_path.write_text(lines, encoding="utf-8")
    loaded = Settings.from_toml(in_force.config_path).with_overrides(state_dir=in_force.state_dir,
                                                                    models_dir=in_force.models_dir)
    assert loaded.ignored_keys == () and {key: getattr(loaded, key) for key in FILE_ONLY} == FILE_ONLY
    got = []
    d = dlg.SettingsDialog(hidden_root, loaded, on_saved=got.append)
    assert not set(FILE_ONLY) & set(d.values()) and d.changed() == {}
    d.uppercase.set(True)
    assert d.save() is True and got == [{"uppercase": True}]
    text = in_force.config_path.read_text(encoding="utf-8")
    assert text.startswith(lines) and text.endswith("uppercase = true\n")
    again = Settings.from_toml(in_force.config_path)
    assert {key: getattr(again, key) for key in FILE_ONLY} == FILE_ONLY and again.uppercase


def test_the_page_models_are_left_to_their_default_where_nobody_chose(hidden_root, in_force, monkeypatch):
    """"auto" since 0.2.0: a file the dialog made, or Open settings file made, holds the page models' lines as notes
    while nobody chose them, also after other settings were saved; a note sets nothing."""
    assert Settings().detect_model == "auto" and Settings().art_erase == "auto"
    d = dlg.SettingsDialog(hidden_root, in_force)
    d.scale.set("125 %")
    assert d.save() is True
    text = in_force.config_path.read_text(encoding="utf-8")
    for key in ("detect_model", "art_erase"):
        assert not re.search(rf"^{key}\s*=", text, re.M) and re.search(rf'^# {key} = "auto"', text, re.M)
    loaded = Settings.from_toml(in_force.config_path)
    assert (loaded.detect_model, loaded.art_erase) == ("auto", "auto")
    opened = in_force.config_path.with_name("opened.toml")
    monkeypatch.setattr(dlg, "open_in_editor", lambda path: None)
    d.path = opened
    assert d.open_file() == opened and Settings.from_toml(opened).detect_model == "auto"
    old = in_force.config_path.with_name("old.toml")
    old.write_text(NEW_FILE_HEADER + '\n# detect_model = "off"          # (opt-in for now)\nui_scale = 1.25\n',
                   encoding="utf-8")
    assert Settings.from_toml(old).detect_model == "auto"


# ------------------------------------------------------------------ on a low screen
LOW = (0, 0, 1366, 728)  # the work area of a 1366 x 768 screen with its taskbar
FRAME = (8, 31)  # a window frame's border and its title bar with the top border


@pytest.fixture
def screen(monkeypatch):
    """The work area the dialog lands on: *area[0]* (left, top, right, bottom), a low one at first."""
    area = [LOW]
    monkeypatch.setattr(dlg, "work_area", lambda widget, x=None, y=None: area[0])
    monkeypatch.setattr(dlg, "frame_extents", lambda *_a: FRAME)
    return area


def _outer_height(d) -> int:
    d.update_idletasks()
    return d.winfo_reqheight() + FRAME[1] + FRAME[0]


def _shown_rows():
    return [StageDevice("detect", "gpu", ("comic-text-and-bubble-detector", "The classical detectors"),
                        "NVIDIA Test GPU"),
            StageDevice("ocr", "gpu", ("manga-ocr-charspot-small (GPU)", "manga-ocr-nar-small (GPU)",
                                       "manga-ocr-base-CPT (Processor)"), "NVIDIA Test GPU"),
            StageDevice("translate", "", ("PLaMo 3 Translate 2B",), note="Not loaded now"),
            StageDevice("erase", "cpu", ("The paper fill",))]


# the translation program's group with every row and the longest note: a driver the GPU could not be used with
SHOWN_FACTS = EngineFacts("C:/app/engine/llama-server.exe", "b1", "cuda", "b2", "NVIDIA Test GPU", 6144, "610.88",
                          True, "13", "processor", "unusable",
                          "CUDA error: the provided PTX was compiled with an unsupported toolchain.")


@pytest.mark.parametrize("code", sorted(UI_LANGUAGES))
def test_on_a_low_screen_the_pages_scroll_and_the_dialog_with_its_buttons_stays_on_it(hidden_root, in_force, screen,
                                                                                       code):
    set_language(code)
    d = dlg.SettingsDialog(hidden_root, in_force)
    assert d.state() == "withdrawn"  # (out of sight: the tests' root is not on the screen)
    assert _outer_height(d) <= LOW[3]
    for page in (d.general_tab, d.system_tab):  # the content whole, the canvas showing part of it where it is taller
        height = page.content.winfo_reqheight()
        assert page.scrolls() == (page.canvas.winfo_reqheight() < height)
        assert d.tk.splitlist(page.canvas.cget("scrollregion"))[3] == str(height)
    assert d.general_tab.scrolls()  # (the System page, two settings under its list, may fit whole)
    d.system.look = _shown_rows  # the System page with its rows, as when it is shown
    d.system.engine_look = lambda: SHOWN_FACTS  # ... and the translation program's group at its tallest
    d.system.refresh(wait=True)
    assert len(d.system.shown_rows) == 4 and len(d.system.engine_rows) == 6 and _outer_height(d) <= LOW[3]
    d._say(" ".join(["A message that takes several lines."] * 8), error=True)
    assert str(d.message_var.get()).count("\n") >= 3 and _outer_height(d) <= LOW[3]
    font = tkfont.nametofont("TkDefaultFont")  # every box of choices shows its longest choice whole
    zero = font.measure("0")
    boxes = [w for page in d.scrolled_pages() for w in _all(page.content) if w.winfo_class() == "TCombobox"]
    assert len(boxes) >= 3
    for box in boxes:
        longest = max(font.measure(str(v)) for v in d.tk.splitlist(box.cget("values")))
        assert longest <= int(box.cget("width")) * zero, (code, d.tk.splitlist(box.cget("values")))


def test_on_a_screen_with_room_nothing_scrolls(hidden_root, in_force, screen):
    screen[0] = (0, 0, 1920, 2400)
    d = dlg.SettingsDialog(hidden_root, in_force)
    for page in d.scrolled_pages():
        assert not page.scrolls() and page.canvas.winfo_reqheight() == page.content.winfo_reqheight()
    general = d.general_tab.content.winfo_reqheight()
    assert d.pages.winfo_reqheight() > general and _outer_height(d) > LOW[3]  # (taller than a low screen has room for)


def test_the_wheel_scrolls_the_page_in_front_but_not_over_a_box_that_takes_it(hidden_root, in_force, screen):
    d = dlg.SettingsDialog(hidden_root, in_force)
    d.update_idletasks()
    canvas = d.general_tab.canvas
    label = next(w for w in _all(d.general_tab.content) if w.winfo_class() == "TLabel")
    box = next(w for w in _all(d.general_tab.content) if w.winfo_class() == "TCombobox")
    d._wheel(SimpleNamespace(widget=box, delta=-120))
    assert canvas.yview()[0] == 0.0  # (the box changes its own choice)
    d._wheel(SimpleNamespace(widget=label, delta=-120))
    down = canvas.yview()[0]
    assert down > 0.0
    d._wheel(SimpleNamespace(widget=label, delta=120))
    assert canvas.yview()[0] == 0.0


def _all(widget):
    found, stack = [], [widget]
    while stack:
        w = stack.pop(0)
        found.append(w)
        stack.extend(w.winfo_children())
    return found


# ------------------------------------------------------------------ the window
def _window(hidden_root, tmp_path):
    done = []
    w = SimpleNamespace(
        settings=Settings(state_dir=tmp_path), _dpi_watch=SimpleNamespace(rescale=lambda: done.append("scale")),
        _jobs=SimpleNamespace(put=lambda job: done.append(("job", job))), _job_settings_changed="rebuild",
        last_result=SimpleNamespace(original="the page"), busy=False,
        _start_translate=lambda original, complete=False: done.append(("again", original, complete)))
    return w, done


def test_saved_settings_are_set_on_the_window_and_applied_at_once(hidden_root, tmp_path):
    w, done = _window(hidden_root, tmp_path)
    app_mod.App._settings_saved(w, {"ui_scale": 1.25, "uppercase": True})
    assert w.settings.ui_scale == 1.25 and w.settings.uppercase
    assert done == ["scale", ("job", "rebuild"), ("again", "the page", True)]
    done.clear()
    app_mod.App._settings_saved(w, {"hover_delay_ms": 900})  # nothing on the page changes
    assert w.settings.hover_delay_ms == 900 and done == []
    w.busy = True
    app_mod.App._settings_saved(w, {"uppercase": False})
    assert done == [("job", "rebuild")]  # a page under way: the next one is lettered with the new settings


def test_the_worker_makes_the_page_models_for_the_new_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(artwork, "available", lambda models_dir, setting="auto", cuda=None: setting != "off")
    settings = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", art_erase="off")
    pipeline = Pipeline(settings, translator=None, cache=None)
    assert pipeline.art_eraser is None
    warmed = []
    w = SimpleNamespace(pipeline=pipeline, _warm_page_models=lambda: warmed.append(True))
    settings.art_erase = "lama"  # as App._settings_saved sets it: the pipeline shares the window's settings
    app_mod.App._job_settings_changed(w)
    assert pipeline.art_eraser is not None and warmed == [True] and len(pipeline.shown_pages) == 0
    app_mod.App._job_settings_changed(SimpleNamespace(pipeline=None))  # no pipeline yet: nothing to do


def test_settings_opens_one_dialog(tmp_path, monkeypatch):
    made = []

    def dialog(master, settings, on_saved=None, pipeline=None, part=None, saved=None):
        made.append((on_saved, pipeline().stage_times))
        return SimpleNamespace(winfo_exists=lambda: True, lift=lambda: made.append("lift"))

    monkeypatch.setattr(app_mod, "SettingsDialog", dialog)
    w = SimpleNamespace(settings=Settings(state_dir=tmp_path), _settings_saved="saved",
                        pipeline=SimpleNamespace(stage_times="times"))
    app_mod.App.open_settings(w)
    app_mod.App.open_settings(w)
    assert made == [("saved", "times"), "lift"]  # the System page reads the window's pipeline


def test_the_window_gives_each_settings_dialog_its_record_of_what_was_saved_for_the_next_start(tmp_path, monkeypatch):
    given = []

    def dialog(master, settings, on_saved=None, pipeline=None, part=None, saved=None):
        given.append(saved)
        return SimpleNamespace(winfo_exists=lambda: False)  # (closed before the next one is asked for)

    monkeypatch.setattr(app_mod, "SettingsDialog", dialog)
    w = SimpleNamespace(settings=Settings(state_dir=tmp_path), _settings_saved="saved", pipeline=None)
    app_mod.App.open_settings(w, "system")
    app_mod.App.open_settings(w, "system")
    assert given[0] is given[1] is w._next_start and w._next_start == {}


def test_the_window_names_unknown_keys_once_no_dialog_holds_it(tmp_path, monkeypatch):
    held = [True]
    later, said = [], []
    monkeypatch.setattr(app_mod, "modal_up", lambda w: held[0])
    monkeypatch.setattr(app_mod, "warn_ignored", lambda master, settings, tell: said.append(tell))
    w = SimpleNamespace(settings=Settings(state_dir=tmp_path), reading=False, after=lambda ms, fn: later.append(ms))
    w._warn_ignored = lambda: app_mod.App._warn_ignored(w)
    app_mod.App._warn_ignored(w)
    assert later == [app_mod.LATER_RETRY_MS] and said == []
    held[0] = False
    app_mod.App._warn_ignored(w)
    assert said == [app_mod.boxes.tell]
