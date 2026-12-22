"""TASlation's commands in seven groups, as an office program has them (`GROUPS`): File, Edit, Format, View, Review,
Tools and Help. Each group is a row of the left pane (`seethrough.left_rows`: ``group_<name>``, a row that opens a
list) whose click opens the group's menu at the pane's right edge, level with the row (`see_menu.group_at_pane`), and
a cascade of the menu TASlation's taskbar button opens while the left pane has no room beside the page
(`see_menu.build_button`). Both are filled by the one builder of the group here (`build`), anew before each opening.

* File: the setup banner's buttons first while it has some (in an installed package without the layout model and LaMa,
  Download model for them: `package_setup.page_models_missing`; `see_menu.banner_actions`: Start translator again,
  Download model, Show viewer, Close - their lines are in the right pane), Viewer..., Set the reading area by
  hand... (`SET_AREA`), Series and Volume..., Book settings..., Translation bookshelf... (`BOOKSHELF`), Copy a report
  and its two entries for the regions chosen (`report.menu_entries`), Quit.
* Edit: Undo, Redo, Copy the Japanese, Copy the translation and Ask again of the bubble last under the pointer (or
  the region in the editor: `seethrough.bubble_target`), each named by its line's first characters
  (`seethrough.bubble_line`; greyed while there is none), Copy region, Paste region, Drop the chosen regions, Ignore
  this area on all pages of this book,
  Add a place to translate (`see_edit.ADD_AREA`: the one entry that adds a region - ticked while one is to be added,
  editing or in Reader mode, as its key on the page), Reading order (Finish order while the order is clicked) and Cancel
  the reading order, Place in reading order..., Skip page, Use these areas for the series, Find and replace....
* Format: Set kind..., Set text size..., Copy format, Paste format, Paste format on every region of this kind...,
  Lettering settings... (the Settings dialog's part on the lettering: `dialogs.settings`, `PART_LETTERING`).
* View: Show translation and Indicators (switches: the left pane's Show translation, the right pane shown or not),
  Language (TASlation's own, a cascade), Appearance... (the Settings dialog's part on the dialogs and the panes).
* Review: Check translations (page)... (in Reader mode too, as the right pane's plate of the lines worth a look),
  Check translations (whole book)..., Corrected translations..., Series dictionary... (the series sheet), Check name
  spellings..., New names... (the right pane's plate of the names new to the series sheet: greyed while none waits)
  (`REVIEW_ENTRIES`, `SERIES_DICTIONARY`, `NAME_SPELLINGS`, `NEW_NAMES`: the owner's names; each dialog is titled as
  its entry).
* Tools: System... (the Settings dialog's System page), Shortcut keys... (`dialogs.shortcut_keys`), Open settings
  file, and in a source checkout alone the cascade Developer measuring (`measure.menu_entries`).
* Help: How to use..., Legal notice..., Check for updates... (not in an installed package, TRIAL:
  `packaged.packaged`), About TASlation.

The entries of the actions on the page name their keys beside them (`keyed`: Show translation F2, Add a place to
translate Insert - unless the settings file keeps it the viewer's, ``add_area_key = false`` -, Drop the chosen
regions Delete, Undo Ctrl+Z and Redo Ctrl+Y - TASlation's while the page is edited -, and the taskbar menu's
Translate Shift+F2, as the reader has them in
Tools > Shortcut keys...; "(not available)" after a key another program holds).
The other keys work in their dialogs alone (`shortcuts`): on the page the viewer has every other key, so no entry
names them. Each entry of a menu in a language of letters has a letter underlined, which chooses it from the keyboard
(`underline`: the first of its words' first letters free in that menu, else any letter free in it).

Every entry is always there, in its place: one that acts only while the page is edited (Reader mode off:
`see_edit.on`), on regions chosen or on something copied is greyed while it cannot act, so that nothing moves between
the modes; each command checks again as it acts (a menu is up while Tk's timers run: the page may have changed
meanwhile). An entry that opens a dialog counts as the reader asking (`seethrough.asked`: the dialog takes the keys);
one that acts at once does not (the foreground goes back to the viewer as the menu ends). Nothing here imports the
window's parts at its start (`seethrough` builds its rows from `GROUPS`)."""

from __future__ import annotations

from typing import Any, Callable

from ..i18n import UI_LANGUAGES, _

GROUPS: tuple[tuple[str, str], ...] = (("file", "File"), ("edit", "Edit"), ("format", "Format"), ("view", "View"),
                                       ("review", "Review"), ("tools", "Tools"), ("help", "Help"))
NAMES = tuple(name for name, _label in GROUPS)
ROW_PREFIX = "group_"  # a group's row in the left pane: ``group_file`` ...
# the entries that open the Settings dialog's parts (`dialogs.settings.PARTS`)
LETTERING_SETTINGS, APPEARANCE, SYSTEM = "Lettering settings...", "Appearance...", "System..."
OPEN_FILE = "Open settings file"
# the two switches' names (the left pane's rows, the taskbar button's menu, View): new pages translated as they are
# turned (``auto_var``), and the translation shown over the page or the page as the viewer has it (`seethrough.toggle`)
AUTO_TRANSLATE, SHOW_TRANSLATION = "Auto-translate", "Show translation"
# File's entries for the capture area set by hand (`viewers.ViewerMixin.set_area`) and for the saved translations of
# every book (`dialogs.caches`: its title is this without the dots)
SET_AREA, BOOKSHELF = "Set the reading area by hand...", "Translation bookshelf..."
# Review's entries: the lines worth a look on the page on show (`dialogs.review`) and in the whole book
# (`dialogs.review_list`), the reader's own translations (`dialogs.corrections`); the series sheet (`dialogs.glossary`)
# and the names the pages read rendered in more than one way (`dialogs.names`; the band's button too)
REVIEW_ENTRIES: tuple[tuple[str, str], ...] = (
    ("Check translations (page)...", "open_review"), ("Check translations (whole book)...", "open_lines_to_review"),
    ("Corrected translations...", "open_corrections"))
SERIES_DICTIONARY, NAME_SPELLINGS, NEW_NAMES = "Series dictionary...", "Check name spellings...", "New names..."
# Edit's entries of the bubble last under the pointer, named by its line's first characters (without them while the
# line is not known: a page from the cache keeps no Japanese, read as the entry is chosen)
COPY_JAPANESE_OF = "Copy the Japanese: \u201c{line}\u201d"
COPY_TRANSLATION_OF = "Copy the translation: \u201c{line}\u201d"
ASK_AGAIN, ASK_AGAIN_OF = "Ask again", "Ask again: \u201c{line}\u201d"
SHORTCUT_KEYS = "Shortcut keys..."


def row_name(group: str) -> str:
    """The left pane's row of *group*."""
    return ROW_PREFIX + group


def group_of(row: str) -> str | None:
    """The group whose row is *row*, None for another row."""
    name = row[len(ROW_PREFIX):] if row.startswith(ROW_PREFIX) else ""
    return name if name in NAMES else None


def label(group: str) -> str:
    """*group*'s name (English, a key of the window's catalogs)."""
    return dict(GROUPS)[group]


def asking(app: Any, command: Callable[[], Any]) -> Callable[[], None]:
    """*command* as an entry that opens a dialog runs it: the reader asked (`seethrough.asked`) first."""
    def run() -> None:
        from . import seethrough

        seethrough.asked(app)
        command()
    return run


def state(on: Any) -> str:
    """A Tk entry's state: normal while it can act, else greyed."""
    return "normal" if on else "disabled"


def kept(menu: Any, key: str) -> Any:
    """The cascade *key* of *menu*, made once and filled anew by its builder: a menu is never destroyed while one of
    its commands may still be on its way."""
    import tkinter as tk

    cascades = menu.__dict__.setdefault("_see_cascades", {})
    sub = cascades.get(key)
    if sub is None:
        sub = cascades[key] = tk.Menu(menu, tearoff=0)
    return sub


def _var(menu: Any, key: str, value: bool) -> Any:
    """A Tk variable of a ticked entry, kept with *menu* (Tk's variable goes with its object)."""
    import tkinter as tk

    variables = menu.__dict__.setdefault("_see_vars", {})
    var = variables[key] = tk.BooleanVar(menu, value=bool(value))
    return var


def keyed(app: Any, name: str) -> dict[str, str]:
    """The option that names the key of the action on the page *name* beside its entry (Tk's ``accelerator``: only
    a text, the key itself is the see-through window's), "(not available)" after it while another program holds it
    (`SeeThrough.key_state`); none for an action with no key."""
    from . import shortcuts

    state_of = getattr(getattr(app, "_see_through", None), "key_state", None)
    try:
        state = state_of(name) if state_of is not None else ""
    except Exception:  # noqa: BLE001 - (not known: the key alone)
        state = ""
    text = shortcuts.accelerator(name, state, getattr(app, "keymap", None))
    return {"accelerator": text} if text else {}


def typed_letter(ch: str) -> bool:
    """Whether *ch* is a letter or digit a keyboard of that language types, which an underline can name: Latin,
    Greek and Cyrillic, not the scripts typed through an input method (Japanese, Chinese, Korean) nor Thai."""
    code = ord(ch)
    return ch.isalnum() and (code < 0x0250 or 0x0370 <= code < 0x0530 or 0x1E00 <= code < 0x1F00)


def underlines(labels: list[str | None]) -> list[int | None]:
    """For the entries *labels* of one menu (None: a separator), the index of each one's underlined letter: the
    first of its words' first letters not taken by an entry before it, else its first letter not taken; None where
    every letter is taken or the label has none a keyboard types (`typed_letter`)."""
    taken: set[str] = set()
    out: list[int | None] = []
    for label in labels:
        if not label:
            out.append(None)
            continue
        starts = [i for i, ch in enumerate(label) if typed_letter(ch) and (i == 0 or not typed_letter(label[i - 1]))]
        rest = [i for i, ch in enumerate(label) if typed_letter(ch) and i not in starts]
        index = next((i for i in (*starts, *rest) if label[i].casefold() not in taken), None)
        if index is not None:
            taken.add(label[index].casefold())
        out.append(index)
    return out


def underline(menu: Any) -> None:
    """*menu*'s entries each given their underlined letter (`underlines`), which Windows' menu chooses on that
    letter's key. A menu that is no Tk menu (the tests' stand-ins) is left as it is."""
    try:
        last = menu.index("end")
    except Exception:  # noqa: BLE001 - (no Tk menu)
        return
    if last is None:
        return
    entries = []
    for i in range(int(last) + 1):
        kind = menu.type(i)
        entries.append((i, str(menu.entrycget(i, "label")) if kind != "separator" else None))
    for (i, _label), index in zip(entries, underlines([label for _i, label in entries])):
        if index is not None:
            menu.entryconfigure(i, underline=index)


def copied(app: Any, what: str) -> bool:
    """Whether the window holds a formatting (*what* "style") or a region ("region") copied (`formats.FormatClip`)."""
    clip = getattr(app, "_format_clip", None)
    return getattr(clip, what, None) is not None


class Facts:
    """What the entries' states go by, read once as a menu is built: whether the page is edited (`see_edit.on`), the
    regions chosen (none in Reader mode) and whether the reading order is being clicked."""

    def __init__(self, app: Any):
        from . import see_edit
        from .translator import chosen_regions

        self.editing = bool(see_edit.on(app))
        self.chosen = list(chosen_regions(app)) if self.editing else []
        self.ordering = getattr(app, "_ordering", None) is not None


# ------------------------------------------------------------------ the groups
def file_entries(app: Any, menu: Any, facts: Facts) -> None:
    from .. import package_setup
    from . import report, see_menu

    actions = see_menu.banner_actions(app)
    # (an installed package without the layout model and LaMa, which its GPU would run: its setup window again)
    download = _("Download model")
    if download not in [text for text, _command in actions] and package_setup.page_models_missing(app.settings):
        actions.append((download, app.download_page_models))
    for text, command in actions:
        menu.add_command(label=text, command=asking(app, command))
    if actions:
        menu.add_separator()
    menu.add_command(label=_("Viewer..."), command=asking(app, lambda: see_menu.open_viewer(app)))
    menu.add_command(label=_(SET_AREA), command=asking(app, lambda: app.set_area()))
    menu.add_command(label=_("Series and Volume..."), command=asking(app, lambda: see_menu.open_book(app)))
    menu.add_command(label=_("Book settings..."), command=asking(app, lambda: app.open_book_settings()),
                     state=state(facts.editing))
    menu.add_separator()
    menu.add_command(label=_(BOOKSHELF), command=asking(app, lambda: app.open_caches()))
    menu.add_separator()
    report.menu_entries(app, menu, facts.chosen)  # (Copy a report...: the clipboard alone, no dialog)
    menu.add_separator()
    menu.add_command(label=_("Quit"), command=lambda: app._on_close())


def edit_entries(app: Any, menu: Any, facts: Facts) -> None:
    from . import see_edit, seethrough
    from .book_areas import IGNORE_EVERYWHERE, USE_FOR_SERIES

    editing, chosen = facts.editing, bool(facts.chosen)
    # (their keys on the page, Ctrl+Z and Ctrl+Y at first, named beside them: TASlation's while the page is edited)
    menu.add_command(label=_("Undo"), command=lambda: app.undo_edit(), state=state(editing),
                     **keyed(app, "page_undo"))
    menu.add_command(label=_("Redo"), command=lambda: app.redo_edit(), state=state(editing),
                     **keyed(app, "page_redo"))
    menu.add_separator()
    # (the bubble last under the pointer: what the right pane's three buttons did, in Reader mode too; no dialog)
    line = seethrough.bubble_line(app)
    found, source, translation = line if line is not None else (None, "", "")
    readable = found is not None and found[0] is not None  # (its Japanese read: from the page, or from the cache)
    menu.add_command(label=_(COPY_JAPANESE_OF).format(line=source) if source else _(seethrough.COPY_JAPANESE),
                     command=lambda: seethrough.copy_source(app), state=state(readable))
    menu.add_command(label=_(COPY_TRANSLATION_OF).format(line=translation) if translation
                     else _(seethrough.COPY_TRANSLATION), command=lambda: seethrough.copy_translation(app),
                     state=state(bool(translation)))
    menu.add_command(label=_(ASK_AGAIN_OF).format(line=translation) if translation else _(ASK_AGAIN),
                     command=lambda: seethrough.ask_again_bubble(app),
                     state=state(found is not None and seethrough.bubble_again_enabled(app, found)))
    menu.add_separator()
    menu.add_command(label=_("Copy region"), command=lambda: app.copy_region(), state=state(chosen))
    menu.add_command(label=_("Paste region"), command=lambda: app.paste_region(),
                     state=state(editing and copied(app, "region")))
    menu.add_command(label=_(see_edit.DROP_CHOSEN), command=lambda: app._drop_chosen(), state=state(chosen),
                     **keyed(app, "drop_chosen"))
    menu.add_command(label=_(IGNORE_EVERYWHERE), command=asking(app, lambda: app.ignore_area_everywhere()),
                     state=state(chosen))
    menu.add_separator()
    # (the one entry that adds a region, as its key on the page has it, editing or in Reader mode, ticked while one
    # is to be added; no dialog, so not the reader asking: the foreground goes back to the viewer as the menu ends)
    # (its key taken at all: not with the settings file's add_area_key false, `shortcuts.off_by_file`)
    insert = bool(getattr(getattr(app, "settings", None), "add_area_key", True))
    menu.add_checkbutton(label=_(see_edit.ADD_AREA), variable=_var(menu, "adding", see_edit.adding(app)),
                         command=lambda: see_edit.toggle_adding(app), **(keyed(app, "add_area") if insert else {}))
    menu.add_separator()
    menu.add_command(label=_("Finish order") if facts.ordering else _("Reading order"),
                     command=lambda: see_edit.toggle_order(app), state=state(editing))
    menu.add_command(label=_(see_edit.CANCEL_ORDER), command=lambda: see_edit.cancel_order(app),
                     state=state(editing and facts.ordering))
    menu.add_command(label=_("Place in reading order..."), command=asking(app, lambda: app.place_in_order()),
                     state=state(chosen and not facts.ordering))
    menu.add_command(label=_("Skip page"), command=lambda: app.toggle_skip(), state=state(editing))
    ready = getattr(app, "series_areas_ready", None)
    menu.add_command(label=_(USE_FOR_SERIES), command=lambda: app.use_areas_for_series_now(),
                     state=state(editing and ready is not None and ready()))
    menu.add_separator()
    menu.add_command(label=_("Find and replace..."), command=asking(app, lambda: app.open_find_replace()),
                     state=state(editing))


def format_entries(app: Any, menu: Any, facts: Facts) -> None:
    chosen = bool(facts.chosen)
    acting = chosen and not facts.ordering  # (`SelectionMixin._acting_on`: not while the order is clicked)
    menu.add_command(label=_("Set kind..."), command=asking(app, lambda: app.set_kind_of_selection()),
                     state=state(acting))
    menu.add_command(label=_("Set text size..."), command=asking(app, lambda: app.set_size_of_selection()),
                     state=state(acting))
    menu.add_separator()
    menu.add_command(label=_("Copy format"), command=lambda: app.copy_format(), state=state(chosen))
    menu.add_command(label=_("Paste format"), command=lambda: app.paste_format(),
                     state=state(chosen and copied(app, "style")))
    menu.add_command(label=_("Paste format on every region of this kind..."),
                     command=asking(app, lambda: app.paste_format_on_kind()),
                     state=state(chosen and copied(app, "style")))
    menu.add_separator()
    menu.add_command(label=_(LETTERING_SETTINGS), command=asking(app, lambda: app.open_settings("lettering")))


def view_entries(app: Any, menu: Any, facts: Facts) -> None:
    from . import seethrough

    over = getattr(app, "_see_through", None)
    menu.add_checkbutton(label=_(SHOW_TRANSLATION), variable=_var(menu, "lettering", over is None or over.on),
                         command=lambda: seethrough.toggle(app), **keyed(app, "show_translation"))
    menu.add_checkbutton(label=_("Indicators"), variable=_var(menu, "indicators", seethrough.indicators_on(app)),
                         command=lambda: seethrough.flip_indicators(app))
    menu.add_separator()
    language = kept(menu, "language")
    language.delete(0, "end")
    for code, name in UI_LANGUAGES.items():
        language.add_radiobutton(label=name, value=code, variable=app.ui_lang_var,
                                 command=asking(app, lambda: app._on_ui_language()))
    menu.add_cascade(label=_("Language"), menu=language)
    menu.add_separator()
    menu.add_command(label=_(APPEARANCE), command=asking(app, lambda: app.open_settings("appearance")))


def review_entries(app: Any, menu: Any, facts: Facts) -> None:
    from . import new_names

    for text, step in REVIEW_ENTRIES:  # (the page's list in Reader mode too: the right pane's plate opens it there)
        menu.add_command(label=_(text), command=asking(app, lambda s=step: getattr(app, s)()),
                         state=state(facts.editing or step == "open_review"))
    menu.add_separator()
    menu.add_command(label=_(SERIES_DICTIONARY), command=asking(app, lambda: app.open_glossary()),
                     state=state(facts.editing))
    menu.add_command(label=_(NAME_SPELLINGS), command=asking(app, lambda: app.review_names()))
    try:
        waiting = bool(new_names.waiting(app))
    except Exception:  # noqa: BLE001 - (a window as the tests make it: none waits)
        waiting = False
    menu.add_command(label=_(NEW_NAMES), command=asking(app, lambda: new_names.open_offer(app)), state=state(waiting))


def tools_entries(app: Any, menu: Any, facts: Facts) -> None:
    from . import measure

    menu.add_command(label=_(SYSTEM), command=asking(app, lambda: app.open_settings("system")))
    menu.add_command(label=_(SHORTCUT_KEYS), command=asking(app, lambda: app.open_shortcut_keys()))
    # (the file opens in the reader's own editor: the foreground is left to it a moment, `seethrough.hand_back`)
    menu.add_command(label=_(OPEN_FILE), command=asking(app, lambda: app.open_settings_file()))
    measure.menu_entries(app, menu, lambda command: asking(app, command))  # (a source checkout only)


def help_entries(app: Any, menu: Any, facts: Facts) -> None:
    from ..packaged import packaged
    from . import updates

    menu.add_command(label=_("How to use..."), command=asking(app, lambda: app.open_help()))
    menu.add_command(label=_("Legal notice..."), command=asking(app, lambda: app.open_notice()))
    menu.add_separator()
    if not packaged():  # (an installed package, TRIAL: its updates come with the package)
        menu.add_command(label=updates.menu_label(app), command=asking(app, lambda: app.open_updates()))
    menu.add_command(label=_("About TASlation"), command=asking(app, lambda: app.open_about()))


BUILDERS: dict[str, Callable[[Any, Any, Facts], None]] = {
    "file": file_entries, "edit": edit_entries, "format": format_entries, "view": view_entries,
    "review": review_entries, "tools": tools_entries, "help": help_entries}


def build(app: Any, group: str, menu: Any, facts: Facts | None = None) -> None:
    """*menu* filled anew with *group*'s entries (see the module's notes), their states as the window is now
    (*facts*: read once for several groups built together, the taskbar button's menu)."""
    menu.delete(0, "end")
    BUILDERS[group](app, menu, facts if facts is not None else Facts(app))
    underline(menu)
