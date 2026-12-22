"""The seven groups of the left pane and of the taskbar button's menu (`ui.groups`): each group's entries in their
order, which are greyed while they cannot act (Reader mode, nothing chosen, nothing copied, the reading order being
clicked), what each entry does and whether it counts as the reader asking; the taskbar button's menu as the pane's
controls and the same seven groups; every entry the menus had before the groups once in each menu; the left pane's
rows; the settings dialog's three parts (`dialogs.settings.PARTS`) and the window's openers; the words in the 16
languages. Menus on the shared hidden root, never posted; every command stands in for the window's."""

from __future__ import annotations

import tkinter as tk
from types import SimpleNamespace

import pytest
from conftest import windows_part

from taslation import devmeasure
from taslation.config import Settings
from taslation.i18n import FEATURE_LANGUAGES, _, set_language
from taslation.locales.features import menu_groups as words
from taslation.ui import app as app_mod
from taslation.ui import groups, report, see_edit, see_menu, seethrough
from taslation.ui.book_areas import IGNORE_EVERYWHERE, USE_FOR_SERIES
from taslation.ui.dialogs import settings as dlg
from taslation.ui.formats import FormatClip

COMMANDS = ("set_area", "open_book_settings", "open_caches", "_on_close", "undo_edit", "redo_edit", "copy_region",
            "paste_region", "_drop_chosen", "ignore_area_everywhere", "place_in_order", "toggle_skip",
            "use_areas_for_series_now", "open_find_replace", "set_kind_of_selection", "set_size_of_selection",
            "copy_format", "paste_format", "paste_format_on_kind", "open_review", "open_lines_to_review",
            "open_corrections", "open_glossary", "review_names", "open_shortcut_keys", "open_settings_file",
            "open_help", "open_notice",
            "open_updates", "open_about", "_on_ui_language", "translate_now", "toggle_order")


def fake_app(root, editing=False, chosen=0, ordering=False, **more):
    """The window as the groups see it: each command records its name and whether the reader asked first."""
    done = []
    app = SimpleNamespace(done=done, _see_hidden=True, _see_through=None, _see_asked=None,
                          ui_lang_var=tk.StringVar(root, value="en"), auto_var=tk.BooleanVar(root, value=False),
                          role_var=tk.StringVar(root, value="translator" if editing else "reader"),
                          settings=SimpleNamespace(see_through_indicators=True), _format_clip=None,
                          _ordering=object() if ordering else None, series_areas_ready=lambda: True,
                          _chosen_region=None, _also_chosen=[])
    if chosen:  # (the regions chosen, all of them on the page on show: `translator.chosen_regions`)
        app._chosen_region = object()
        app._also_chosen = [object() for _i in range(chosen - 1)]
        app.last_result = SimpleNamespace(regions=[app._chosen_region, *app._also_chosen])
    for name in COMMANDS:
        setattr(app, name, lambda *a, _n=name: done.append((_n, *a, app._see_asked is not None)))
    app.open_settings = lambda part: done.append(("open_settings", part, app._see_asked is not None))
    for key, value in more.items():
        setattr(app, key, value)
    return app


@pytest.fixture
def stand_ins(monkeypatch):
    """The parts the entries reach outside the window: each records its call."""
    calls = []
    monkeypatch.setattr(devmeasure, "available", lambda root=None: False)  # (an installed copy: no Developer measuring)
    monkeypatch.setattr(see_menu, "open_viewer", lambda a, by_itself=False: calls.append("viewer"))
    monkeypatch.setattr(see_menu, "open_book", lambda a: calls.append("book"))
    monkeypatch.setattr(seethrough, "toggle", lambda a: calls.append("lettering"))
    monkeypatch.setattr(seethrough, "flip_indicators", lambda a: calls.append("indicators"))
    monkeypatch.setattr(see_edit, "toggle_adding", lambda a: calls.append("adding"))
    monkeypatch.setattr(see_edit, "cancel_order", lambda a: calls.append("cancel_order"))
    monkeypatch.setattr(report, "copy_report", lambda a, regions=None, with_text=False: calls.append(
        ("report", None if regions is None else len(regions), with_text)))
    return calls


def editing_as(monkeypatch, editing: bool) -> None:
    """The page edited (Reader mode off, see-through mode on) or not, as `see_edit.on` says."""
    monkeypatch.setattr(see_edit, "on", lambda app: editing)


def entries(menu):
    out = []
    end = menu.index("end")
    for i in range(0 if end is None else int(end) + 1):
        out.append("-" if menu.type(i) == "separator" else menu.entrycget(i, "label"))
    return out


def states(menu):
    """Each entry's label and whether it can act (separators left out)."""
    end = menu.index("end")
    return {menu.entrycget(i, "label"): menu.entrycget(i, "state") == "normal"
            for i in range(0 if end is None else int(end) + 1) if menu.type(i) != "separator"}


def built(app, group, root):
    menu = tk.Menu(root, tearoff=0)
    groups.build(app, group, menu)
    return menu


def index_of(menu, label):
    return entries(menu).index(label)


FILE = ["Viewer...", groups.SET_AREA, "Series and Volume...", "Book settings...", "-", groups.BOOKSHELF, "-",
        report.COPY_REPORT, report.COPY_CHOSEN, report.COPY_WITH_TEXT, "-", "Quit"]
EDIT = ["Undo", "Redo", "-", "Copy the Japanese", "Copy the translation", "Ask again", "-", "Copy region",
        "Paste region", see_edit.DROP_CHOSEN, IGNORE_EVERYWHERE, "-",
        see_edit.ADD_AREA, "-", "Reading order", see_edit.CANCEL_ORDER, "Place in reading order...",
        "Skip page", USE_FOR_SERIES, "-", "Find and replace..."]
FORMAT = ["Set kind...", "Set text size...", "-", "Copy format", "Paste format",
          "Paste format on every region of this kind...", "-", "Lettering settings..."]
VIEW = ["Show translation", "Indicators", "-", "Language", "-", "Appearance..."]
REVIEW = ["Check translations (page)...", "Check translations (whole book)...", "Corrected translations...", "-",
          "Series dictionary...", "Check name spellings...", "New names..."]
TOOLS = ["System...", "Shortcut keys...", "Open settings file"]
HELP = ["How to use...", "Legal notice...", "-", "Check for updates...", "About TASlation"]
ORDER = {"file": FILE, "edit": EDIT, "format": FORMAT, "view": VIEW, "review": REVIEW, "tools": TOOLS, "help": HELP}


# ------------------------------------------------------------------ each group's entries
def test_the_groups_are_the_seven_of_an_office_program_in_order():
    assert groups.NAMES == ("file", "edit", "format", "view", "review", "tools", "help")
    assert [groups.label(n) for n in groups.NAMES] == ["File", "Edit", "Format", "View", "Review", "Tools", "Help"]
    assert [groups.row_name(n) for n in groups.NAMES][0] == "group_file"
    assert groups.group_of("group_view") == "view" and groups.group_of("view") is None
    assert groups.group_of("group_nothing") is None


@pytest.mark.parametrize("group", groups.NAMES)
def test_each_group_has_its_entries_in_order_whatever_the_mode(hidden_root, stand_ins, monkeypatch, group):
    for editing in (False, True):
        editing_as(monkeypatch, editing)
        app = fake_app(hidden_root, editing=editing)
        assert entries(built(app, group, hidden_root)) == ORDER[group]  # (nothing comes or goes with the mode)


def test_in_reader_mode_what_edits_the_page_is_greyed_and_the_rest_acts(hidden_root, stand_ins, monkeypatch):
    editing_as(monkeypatch, False)
    app = fake_app(hidden_root, chosen=1)  # (a region chosen before Reader mode: none counts now)
    live = {name: states(built(app, name, hidden_root)) for name in groups.NAMES}
    assert {k for k, v in live["file"].items() if not v} == {"Book settings...", report.COPY_CHOSEN,
                                                               report.COPY_WITH_TEXT}
    assert not any(v for k, v in live["edit"].items() if k != see_edit.ADD_AREA)  # (as the Insert key)
    assert live["edit"][see_edit.ADD_AREA]
    assert {k for k, v in live["format"].items() if v} == {"Lettering settings..."}
    assert all(live["view"].values()) and all(live["tools"].values()) and all(live["help"].values())
    # (the page's lines worth a look in Reader mode too: the right pane's plate opens the same list)
    assert {k for k, v in live["review"].items() if v} == {"Check translations (page)...", "Check name spellings..."}


def test_editing_with_nothing_chosen_greys_what_acts_on_regions(hidden_root, stand_ins, monkeypatch):
    editing_as(monkeypatch, True)
    app = fake_app(hidden_root, editing=True)
    edit, form = states(built(app, "edit", hidden_root)), states(built(app, "format", hidden_root))
    assert edit["Undo"] and edit["Redo"] and edit["Reading order"] and edit["Skip page"] and edit[USE_FOR_SERIES]
    assert edit["Find and replace..."] and edit[see_edit.ADD_AREA]
    for name in ("Copy region", "Paste region", see_edit.DROP_CHOSEN, IGNORE_EVERYWHERE, see_edit.CANCEL_ORDER,
                 "Place in reading order..."):
        assert not edit[name], name
    assert {k for k, v in form.items() if v} == {"Lettering settings..."}
    app.series_areas_ready = lambda: False  # (no area to share yet)
    assert not states(built(app, "edit", hidden_root))[USE_FOR_SERIES]
    del app.series_areas_ready
    assert not states(built(app, "edit", hidden_root))[USE_FOR_SERIES]


def test_regions_chosen_and_something_copied_light_their_entries(hidden_root, stand_ins, monkeypatch):
    editing_as(monkeypatch, True)
    app = fake_app(hidden_root, editing=True, chosen=2)
    edit, form = states(built(app, "edit", hidden_root)), states(built(app, "format", hidden_root))
    file = states(built(app, "file", hidden_root))
    assert edit["Copy region"] and edit[see_edit.DROP_CHOSEN] and edit[IGNORE_EVERYWHERE]
    assert edit["Place in reading order..."] and not edit["Paste region"]  # (nothing copied yet)
    assert form["Set kind..."] and form["Set text size..."] and form["Copy format"] and not form["Paste format"]
    assert file[report.COPY_CHOSEN] and not file[report.COPY_WITH_TEXT]  # (two chosen: not one region's text)
    app._format_clip = FormatClip(style=object(), region=object())
    edit, form = states(built(app, "edit", hidden_root)), states(built(app, "format", hidden_root))
    assert edit["Paste region"] and form["Paste format"] and form["Paste format on every region of this kind..."]
    app._chosen_region, app._also_chosen = object(), []
    assert states(built(app, "file", hidden_root))[report.COPY_WITH_TEXT]


def test_while_the_reading_order_is_clicked_finish_and_cancel_act_and_the_dialogs_on_regions_wait(
        hidden_root, stand_ins, monkeypatch):
    editing_as(monkeypatch, True)
    app = fake_app(hidden_root, editing=True, chosen=1, ordering=True)
    edit = built(app, "edit", hidden_root)
    assert "Finish order" in entries(edit) and "Reading order" not in entries(edit)
    live, form = states(edit), states(built(app, "format", hidden_root))
    assert live["Finish order"] and live[see_edit.CANCEL_ORDER] and not live["Place in reading order..."]
    assert not form["Set kind..."] and not form["Set text size..."] and form["Copy format"]


def test_the_bubble_last_under_the_pointer_has_edits_three_entries_named_by_its_line_in_either_mode(
        hidden_root, stand_ins, monkeypatch):
    from taslation.i18n import set_language as language

    done = []
    monkeypatch.setattr(seethrough, "copy_source", lambda a: done.append("source"))
    monkeypatch.setattr(seethrough, "copy_translation", lambda a: done.append("translation"))
    monkeypatch.setattr(seethrough, "ask_again_bubble", lambda a: done.append("again"))
    monkeypatch.setattr(seethrough, "bubble_again_enabled", lambda a, found: True)
    region = SimpleNamespace(source_text="おい、待てよ！ 置いていくな", translated_text="*Hey*, wait! Don't leave me")
    for editing in (False, True):
        editing_as(monkeypatch, editing)
        app = fake_app(hidden_root, editing=editing)
        monkeypatch.setattr(seethrough, "bubble_target", lambda a: None)
        live = states(built(app, "edit", hidden_root))  # (no bubble yet: the three greyed, unnamed)
        assert not live["Copy the Japanese"] and not live["Copy the translation"] and not live["Ask again"]
        monkeypatch.setattr(seethrough, "bubble_target", lambda a: (object(), region))
        edit = built(app, "edit", hidden_root)
        named = entries(edit)[3:6]
        assert named == ["Copy the Japanese: \u201cおい、待てよ！ 置いてい…\u201d",  # (its first 12 characters, the marks
                         "Copy the translation: \u201cHey, wait! D…\u201d",  # of the lettering left out)
                         "Ask again: \u201cHey, wait! D…\u201d"]
        assert all(states(edit)[label] for label in named)  # (in Reader mode too: nothing of the page is edited)
        for label in named:
            app._see_asked = None
            edit.invoke(index_of(edit, label))
            assert app._see_asked is None  # (no dialog: the keys stay the viewer's)
        assert done[-3:] == ["source", "translation", "again"]
    language("ja")
    try:
        assert entries(built(app, "edit", hidden_root))[4] == "訳文をコピー: 「Hey, wait! D…」"
    finally:
        language("en")


# ------------------------------------------------------------------ what each entry does
def run_all(app, menu):
    """Every entry that can act invoked, top first (a cascade is not an entry that acts), each looked at on its own:
    the reader's asking of the one before forgotten."""
    end = menu.index("end")
    for i in range(0 if end is None else int(end) + 1):
        if menu.type(i) not in ("separator", "cascade") and menu.entrycget(i, "state") == "normal":
            app._see_asked = None
            menu.invoke(i)


def test_each_entry_reaches_its_command_and_the_ones_that_open_a_dialog_are_the_readers_asking(
        hidden_root, stand_ins, monkeypatch):
    editing_as(monkeypatch, True)
    app = fake_app(hidden_root, editing=True, chosen=1)
    app._format_clip = FormatClip(style=object(), region=object())
    seen = {}
    for name in groups.NAMES:
        menu = built(app, name, hidden_root)
        before = len(app.done)
        run_all(app, menu)
        seen[name] = app.done[before:]
    assert seen["file"] == [("set_area", True), ("open_book_settings", True), ("open_caches", True),
                            ("_on_close", False)]
    assert seen["edit"] == [("undo_edit", False), ("redo_edit", False), ("copy_region", False),
                            ("paste_region", False), ("_drop_chosen", False), ("ignore_area_everywhere", True),
                            ("toggle_order", False), ("place_in_order", True), ("toggle_skip", False),
                            ("use_areas_for_series_now", False), ("open_find_replace", True)]
    assert seen["format"] == [("set_kind_of_selection", True), ("set_size_of_selection", True), ("copy_format", False),
                              ("paste_format", False), ("paste_format_on_kind", True),
                              ("open_settings", "lettering", True)]
    assert seen["view"] == [("open_settings", "appearance", True)]
    assert seen["review"] == [("open_review", True), ("open_lines_to_review", True), ("open_corrections", True),
                              ("open_glossary", True), ("review_names", True)]
    assert seen["tools"] == [("open_settings", "system", True), ("open_shortcut_keys", True),
                             ("open_settings_file", True)]
    assert seen["help"] == [("open_help", True), ("open_notice", True), ("open_updates", True), ("open_about", True)]
    assert stand_ins == ["viewer", "book", ("report", None, False), ("report", 1, False), ("report", 1, True),
                         "adding", "lettering", "indicators"]


def test_the_language_cascade_takes_the_window_language_as_asked(hidden_root, stand_ins, monkeypatch):
    editing_as(monkeypatch, False)
    app = fake_app(hidden_root)
    view = built(app, "view", hidden_root)
    language = view.nametowidget(view.entrycget(index_of(view, "Language"), "menu"))
    assert len(entries(language)) == len(groups.UI_LANGUAGES)
    language.invoke(1)
    assert app.ui_lang_var.get() == list(groups.UI_LANGUAGES)[1] and app.done == [("_on_ui_language", True)]
    built(app, "view", hidden_root)  # (filled anew: the same cascade, the same entries once)
    assert len(entries(language)) == len(groups.UI_LANGUAGES)


def test_the_switches_show_how_things_are(hidden_root, stand_ins, monkeypatch):
    editing_as(monkeypatch, True)
    app = fake_app(hidden_root, editing=True, _see_adding=True,
                   _see_through=SimpleNamespace(on=False))
    app.settings.see_through_indicators = False
    view, edit = built(app, "view", hidden_root), built(app, "edit", hidden_root)
    assert view._see_vars["lettering"].get() is False and view._see_vars["indicators"].get() is False
    assert edit._see_vars["adding"].get() is True


def test_the_setup_banners_buttons_come_first_in_file(hidden_root, stand_ins, monkeypatch):
    editing_as(monkeypatch, False)
    pressed = []
    app = fake_app(hidden_root, _see_banner_rows=[("The translator is not running.", None,
                                                   ("Start translator again", lambda: pressed.append(1))),
                                                  ("A line", None, None)])
    file = built(app, "file", hidden_root)
    assert entries(file)[:2] == ["Start translator again", "-"] and entries(file)[2:] == FILE
    file.invoke(0)
    assert pressed == [1] and app._see_asked is not None


def test_developer_measuring_is_in_tools_in_a_source_checkout_only(hidden_root, stand_ins, monkeypatch):
    editing_as(monkeypatch, False)
    monkeypatch.setattr(devmeasure, "available", lambda root=None: True)
    app = fake_app(hidden_root)
    from taslation.ui import measure

    assert entries(built(app, "tools", hidden_root)) == [*TOOLS, measure.word("menu")]


# ------------------------------------------------------------------ the taskbar button's menu
def test_the_buttons_menu_is_the_panes_controls_then_the_same_seven_groups(hidden_root, stand_ins, monkeypatch):
    editing_as(monkeypatch, True)
    app = fake_app(hidden_root, editing=True, chosen=1)
    menu = tk.Menu(hidden_root, tearoff=0)
    see_menu.build_button(app, menu)
    labels = entries(menu)
    assert labels == ["Translate", "Auto-translate", see_menu.TRANSLATE_INTO, see_edit.READER_MODE, "-",
                      "File", "Edit", "Format", "View", "Review", "Tools", "Help"]
    for name, label in groups.GROUPS:  # (each cascade filled by the group's one builder: as the pane's)
        sub = menu.nametowidget(menu.entrycget(labels.index(label), "menu"))
        assert entries(sub) == entries(built(app, name, hidden_root))
        assert states(sub) == states(built(app, name, hidden_root))
    menu.invoke(0)
    assert app.done == [("translate_now", True)]
    menu.invoke(1)
    assert app.auto_var.get() is True
    app._see_hidden = False  # (the window shown: no Reader mode switch, as the left pane has none)
    see_menu.build_button(app, menu)
    assert see_edit.READER_MODE not in entries(menu)


def every_label(menu, seen=None):
    """Every entry's label in *menu* and its cascades, depth first."""
    seen = [] if seen is None else seen
    end = menu.index("end")
    for i in range(0 if end is None else int(end) + 1):
        if menu.type(i) == "separator":
            continue
        seen.append(menu.entrycget(i, "label"))
        if menu.type(i) == "cascade":
            every_label(menu.nametowidget(menu.entrycget(i, "menu")), seen)
    return seen


# what the menus held before the groups (the pane's Menu with its Page and Help cascades, the taskbar button's
# controls, the pane's rows Indicators, Add area and Quit): each is in each menu once; Settings... is now its three
# parts, Open settings file is also an entry, and the switches Auto and Lettering are Auto-translate and Show
# translation
BEFORE = ("Viewer...", groups.SET_AREA, "Series and Volume...", groups.BOOKSHELF,
          "Check name spellings...", report.COPY_REPORT, report.COPY_CHOSEN,
          report.COPY_WITH_TEXT, "Language", "How to use...", "Legal notice...", "Check for updates...",
          "About TASlation", "Undo", "Redo", "Reading order", "Skip page", "Set kind...",
          "Set text size...", "Place in reading order...", "Copy format", "Paste format",
          "Paste format on every region of this kind...", "Copy region", "Paste region", see_edit.DROP_CHOSEN,
          IGNORE_EVERYWHERE, USE_FOR_SERIES, "Check translations (page)...", "Corrected translations...",
          "Check translations (whole book)...",
          "Find and replace...", "Series dictionary...", "Book settings...", "Show translation", "Indicators",
          see_edit.ADD_AREA,
          "Quit", "Lettering settings...", "Appearance...", "System...", "Open settings file")


def test_every_entry_of_before_is_in_each_menu_once(hidden_root, stand_ins, monkeypatch):
    editing_as(monkeypatch, True)
    app = fake_app(hidden_root, editing=True, chosen=1)
    pane = [label for name in groups.NAMES for label in every_label(built(app, name, hidden_root))]
    button = tk.Menu(hidden_root, tearoff=0)
    see_menu.build_button(app, button)
    button_labels = every_label(button)
    for label in BEFORE:
        assert pane.count(label) == 1, label
        assert button_labels.count(label) == 1, label
    assert "Settings..." not in pane + button_labels and "Menu" not in pane + button_labels
    assert button_labels[:3] == ["Translate", "Auto-translate", see_menu.TRANSLATE_INTO]
    assert "Auto" not in pane + button_labels and "Lettering" not in pane + button_labels  # (the switches' old names)
    for gone in ("Set area...", "Saved translations...", "Add area", "Add a text area", "Review...",  # (the owner's
                 "Lines to review...", "My corrections...", "Series sheet...",  # names)
                 "Names rendered in more than one way..."):
        assert gone not in pane + button_labels, gone
    assert pane.count(see_edit.ADD_AREA) == 1 and button_labels.count(see_edit.ADD_AREA) == 1


# ------------------------------------------------------------------ the left pane
def test_the_left_pane_is_its_controls_then_a_row_for_each_group(monkeypatch):
    app = SimpleNamespace(_see_hidden=True, _see_through=None, auto_var=None, last_result=None,
                          role_var=None, settings=SimpleNamespace(see_through_indicators=True))
    monkeypatch.setattr(seethrough, "_language_shown", lambda a: "English")
    rows = seethrough.left_rows(app)
    assert [r.name for r in rows] == ["translate", "auto", "language", "lettering", "edit", "group_file",
                                      "group_edit", "group_format", "group_view", "group_review", "group_tools",
                                      "group_help"]
    assert [r.text for r in rows[:5]] == ["Translate", "Auto-translate", "English", "Show translation",
                                         "Reader mode"]
    assert [r.text for r in rows[5:]] == ["File", "Edit", "Format", "View", "Review", "Tools", "Help"]
    assert all(r.kind == "list" for r in rows[5:])  # (a row that opens a list: its arrowhead)
    app._see_hidden = False
    assert "edit" not in [r.name for r in seethrough.left_rows(app)]
    for gone in ("menu", "settings", "quit", "indicators", "add_area"):
        assert gone not in seethrough.PANE_ACTIONS
    for name in groups.NAMES:
        assert groups.row_name(name) in seethrough.PANE_ACTIONS


def test_a_group_row_that_quits_ends_the_panes_tick(monkeypatch):
    """File > Quit chosen in a group's menu opened by a pane's click: the window has gone, nothing more is done."""
    order = []
    app = SimpleNamespace(_see_through=SimpleNamespace(take_clicks=lambda: [("left", 20, 300, 0.0),
                                                                            ("left", 20, 340, 0.0)]))
    monkeypatch.setattr(seethrough, "on", lambda a: a._see_through is not None)
    monkeypatch.setattr(seethrough, "hidden", lambda a: True)

    def click(a, side, x, y):
        order.append((side, x, y))
        a._see_through = None  # (Quit: `seethrough.close` as the window goes)

    monkeypatch.setattr(seethrough, "pane_click", click)
    monkeypatch.setattr(seethrough, "bubble_tick", lambda a, over: order.append("bubble"))
    seethrough.panes_tick(app)
    assert order == [("left", 20, 300)]  # (the second click and the panes: not with the window gone)


def test_the_groups_in_japanese(hidden_root, stand_ins, monkeypatch):
    set_language("ja")
    editing_as(monkeypatch, False)
    menu = tk.Menu(hidden_root, tearoff=0)
    see_menu.build_button(fake_app(hidden_root), menu)
    assert entries(menu)[-7:] == ["ファイル", "編集", "書式", "表示", "レビュー", "ツール", "ヘルプ"]
    assert entries(menu)[1] == "自動翻訳" and entries(built(fake_app(hidden_root), "view", hidden_root))[0] == "訳文を表示"
    assert entries(built(fake_app(hidden_root), "tools", hidden_root))[0] == "システム..."


# ------------------------------------------------------------------ the words
def test_the_words_are_in_every_language_and_none_is_left_over():
    used = {label for _name, label in groups.GROUPS} - {"Help"}  # (Help: worded before the groups)
    used |= {groups.LETTERING_SETTINGS, groups.APPEARANCE, groups.SYSTEM, groups.AUTO_TRANSLATE,
             groups.SHOW_TRANSLATION, groups.SET_AREA, groups.BOOKSHELF, groups.SERIES_DICTIONARY,
             "Check translations (page)", "Series dictionary - {series} [{language}]"}
    used |= {label for label, _step in groups.REVIEW_ENTRIES[:1]}  # (the other two: worded with their dialogs)
    used |= set(dlg.PARTS.values()) - {"System"}  # (System: the System page's name)
    assert sorted(words.TEXTS) == sorted(used)
    for key, table in words.TEXTS.items():
        assert sorted(table) == sorted(FEATURE_LANGUAGES), key
        assert all(text.strip() for text in table.values()), key
        assert all(text.endswith("...") == key.endswith("...") for text in table.values()), key
    for code in FEATURE_LANGUAGES:  # (two groups never alike in one language, nor View and Appearance)
        set_language(code)
        names = [_(label) for _name, label in groups.GROUPS] + [_("Appearance")]
        assert len(set(names)) == len(names), code
    set_language("en")


@windows_part("the panes' fonts (Segoe UI and the scripts' own: `panes.FONTS`), whose widths the room is reckoned in")
@pytest.mark.parametrize("dpi", [96, 144])
def test_the_left_pane_stays_narrow_enough_to_fit_beside_a_spread_in_every_language(monkeypatch, dpi):
    """The switches' names and the groups' rows: the left pane needs some 150 px at 100 % at the most (de), so that
    it still fits on the ground beside a spread on a full 1920 x 1080 screen (some 198 px, less two gaps)."""
    from taslation import panes as pn
    from taslation.seethrough import scaled

    monkeypatch.setattr(seethrough, "_language_shown", lambda a: "English")
    app = SimpleNamespace(_see_hidden=True, _see_through=None, auto_var=None, last_result=None, role_var=None)
    for code in ("en", *FEATURE_LANGUAGES):
        set_language(code)
        rows = seethrough.left_rows(app)
        room = scaled(150, dpi)
        assert pn.width_for(rows, code, dpi, room=room) is not None, code
    set_language("en")


# ------------------------------------------------------------------ the settings' parts
@pytest.fixture
def in_force(tmp_path, monkeypatch):
    monkeypatch.setattr(dlg, "place_window", lambda win, parent=None: None)
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models",
                    config_path=tmp_path / "taslation.toml")


def test_the_parts_share_no_setting_and_together_are_the_whole_dialog(hidden_root, in_force):
    parts = [set(dlg.PART_KEYS[p]) for p in dlg.PARTS]
    assert sum(len(p) for p in parts) == len(set().union(*parts)) == len(dlg.KEYS)
    whole = dlg.SettingsDialog(hidden_root, in_force)
    assert set(whole.values()) == set(dlg.KEYS)
    whole.destroy()
    with pytest.raises(ValueError):
        dlg.SettingsDialog(hidden_root, in_force, part="nothing")


@pytest.mark.parametrize("part, title", [("lettering", "Lettering settings"), ("appearance", "Appearance"),
                                         ("system", "System")])
def test_each_part_shows_and_saves_its_own_settings_alone(hidden_root, in_force, part, title):
    d = dlg.SettingsDialog(hidden_root, in_force, part=part)
    assert d.title() == title and d.pages is None and d.part == part
    assert set(d.values()) == set(dlg.PART_KEYS[part]) and d.changed() == {}
    assert (d.system is not None) == (part == "system")
    assert (d.general_tab is None) == (part == "system")
    assert len(d.scrolled_pages()) == 1
    assert d.save() is True and d.message_var.get() == "Nothing changed." and not in_force.config_path.exists()
    d.destroy()


def test_two_parts_open_at_once_save_apart(hidden_root, in_force):
    got = []

    def saved(changed):
        got.append(changed)
        for key, value in changed.items():  # (as App._settings_saved does)
            setattr(in_force, key, value)

    letters = dlg.SettingsDialog(hidden_root, in_force, on_saved=saved, part="lettering")
    looks = dlg.SettingsDialog(hidden_root, in_force, on_saved=saved, part="appearance")
    system = dlg.SettingsDialog(hidden_root, in_force, on_saved=saved, part="system")
    letters.sizes["min_font_size"].set("10")
    letters.uppercase.set(True)
    looks.scale.set("125 %")
    looks.extra["see_through_indicators"].set(False)
    system.system.update_check.set(True)
    assert looks.save() is True and got == [{"ui_scale": 1.25, "see_through_indicators": False}]
    assert letters.save() is True and got[-1] == {"min_font_size": 10, "uppercase": True}
    assert system.save() is True and got[-1] == {"update_check": "daily"}
    loaded = Settings.from_toml(in_force.config_path)
    assert (loaded.ui_scale, loaded.see_through_indicators, loaded.min_font_size, loaded.uppercase,
            loaded.update_check) == (1.25, False, 10, True, "daily")
    letters.sizes["max_font_size"].set("3")  # (the sizes are checked in the lettering's part, as before)
    assert letters.save() is False and letters.message_var.get().replace("\n", " ") == dlg.size_problem(-1, -1, -1)
    assert not hasattr(looks, "numbers") and "hover_delay_ms" not in looks.values()  # (the settings file's alone)
    assert len(got) == 3
    for each in (letters, looks, system):
        each.destroy()


def test_the_window_opens_one_dialog_a_part_and_brings_an_open_one_to_the_front(tmp_path, monkeypatch):
    made = []

    def dialog(master, settings, on_saved=None, pipeline=None, part=None):
        made.append((part, on_saved, pipeline().stage_times))
        return SimpleNamespace(winfo_exists=lambda: True, lift=lambda: made.append(("lift", part)))

    monkeypatch.setattr(app_mod, "SettingsDialog", dialog)
    w = SimpleNamespace(settings=Settings(state_dir=tmp_path), _settings_saved="saved",
                        pipeline=SimpleNamespace(stage_times="times"))
    app_mod.App.open_settings(w, "lettering")
    app_mod.App.open_settings(w, "system")
    app_mod.App.open_settings(w, "lettering")
    app_mod.App.open_settings(w)  # (no part named: the lettering's)
    assert made == [("lettering", "saved", "times"), ("system", "saved", "times"), ("lift", "lettering"),
                    ("lift", "lettering")]


def test_tools_open_settings_file_makes_the_file_and_says_so(tmp_path, monkeypatch):
    opened, said, boxes = [], [], []
    monkeypatch.setattr(dlg, "open_in_editor", opened.append)
    monkeypatch.setattr(app_mod.boxes, "tell", lambda master, text, **k: boxes.append(text))
    settings = Settings(state_dir=tmp_path / "state", config_path=tmp_path / "taslation.toml")
    w = SimpleNamespace(settings=settings, status=said.append)
    app_mod.App.open_settings_file(w)
    assert opened == [settings.config_path] and settings.config_path.exists()
    assert said == ['The file was made: every setting in it is a note until you delete its "#".']
    app_mod.App.open_settings_file(w)
    assert said[-1] == "Changes made in the file apply at the next start." and boxes == []

    def refused(path):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(dlg, "open_in_editor", refused)
    app_mod.App.open_settings_file(w)
    assert boxes == ["Could not open the file: Access is denied"] and len(said) == 2


def test_file_offers_the_page_models_a_package_lacks(hidden_root, stand_ins, monkeypatch):
    from taslation import package_setup

    def first(**more):
        app = fake_app(hidden_root, **more)
        app.download_page_models = lambda: app.done.append("download")
        menu = tk.Menu(hidden_root, tearoff=0)
        groups.build(app, "file", menu)
        return app, menu, menu.entrycget(0, "label")

    assert first()[2] == "Viewer..."  # (no package)
    monkeypatch.setattr(package_setup, "page_models_missing", lambda _settings: True)
    app, menu, label = first()
    assert label == "Download model"
    menu.invoke(0)
    assert app.done == ["download"]
    asked = []
    app, menu, label = first(_see_banner_rows=[("a line", None, ("Download model", lambda: asked.append(1)))])
    labels = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1) if menu.type(i) == "command"]
    assert labels.count("Download model") == 1  # (the setup banner's: its window offers the translation model)
