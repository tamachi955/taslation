"""The Settings dialog: the settings a reader changes most, written into taslation.toml with the file's notes and other
lines kept (`config.write_settings`) and applied at once (`on_saved`, `App._settings_saved`); an "Open settings file"
button for all the others, which makes the file first where there is none (`config.create_settings_file`, at the place
the settings are read from: `config.settings_file`; Tools > Open settings file does the same, `open_settings_file`).

It opens on one part of the settings (`PARTS`, `App.open_settings`), each from its own entry of the menus
(`ui.groups`) and titled as it: "lettering" (Format > Lettering settings...: the lettering's largest size and the
size under which a translation is listed for review, the lettering size - `text_scale`, `TEXT_SCALES`, 80-200 %; a
book may have its own: `book_settings` -, capitals, slanted lettering, the rows of `EXTRA_ROWS` and `NUMBER_ROWS` in
the section "lettering", which change the lettered page; Fitting lettering into bubbles - ``fit_tries``, `FIT_ROWS`:
the line turned 90 degrees, narrower letters, hyphens and running over the bubble's outline, each ticked or not, in
the order tried, moved with the arrows beside it - with the smallest size under them), "appearance" (View >
Appearance...: the dialogs' text size - `ui_scale`, `ui.scaling` - and colours - `theme`, `ui.theme`: as Windows is
set, light or dark, said to wait while Windows' high contrast is on -, and the rows of the section "window": the
indicators and the delay under the pointer, the key of Add a place to translate, the start in Reader mode, reusing
short lines) and
"system" (Tools > System...: what each stage of a page runs on and with which models, `system_page.SystemPage`,
looked at when first shown; what a start short of GPU memory does, ``gpu_short``; whether the window looks for a new
version at its start, ``update_check``; where the translation program translates, ``translator_device``, as Translate
on - Automatic or The processor -, from the next start of TASlation: `NEXT_START_KEYS`). With no part (None) it has
them all, as one dialog had them before the
menus' groups - General (lettering and window) and System in a notebook: the tests' and the tools' view. Save writes
only what was changed among the settings the dialog shows, so a choice never made is never written and a later
default applies to it; the parts never share a setting (`PART_KEYS`), so two of them open at once save apart. Each
page scrolls where the whole dialog would be taller than the screen leaves room for (`ScrolledPage`), so that Save
and Close stay on the screen.

The optional page models (``detect_model``, ``art_erase``) are not chosen here: the program uses them where the
computer has a GPU TASlation can use and they are installed (the defaults, "auto"), and the settings file may say
otherwise (taslation.toml.example). Nor are the translation engine's load at the start (``load_model_at_start``),
where the OCR readers run (``ocr_runs_on``) and the engine's window cache (``translator_window_cache``), nor
``translator_device`` "gpu" (the System page keeps it while its choice is left alone): the file alone holds them,
and a file that has them loads as ever.

Another part's setting is one line in `EXTRA_ROWS` (a `SettingRow`: a checkbox, or a list of choices), shown where
`Settings` has the key, written and applied like the others; its *section* says the dialog's part ("lettering": the
lettering part, "window": the appearance part, `SECTION_PART`). A whole number is one line in `NUMBER_ROWS` (a
`NumberRow`: a box with arrows, checked on Save), in its section likewise: the delay under the pointer
(``hover_delay_ms``), under the indicators' row.

`warn_ignored`: the keys of the file this version does not know, named once in a box of the window's own (the names
only; the same names are not named again: ``ui.json``).
"""

from __future__ import annotations

import os
import subprocess
import sys
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass, fields, replace
from pathlib import Path
from tkinter import ttk
from typing import Any, Callable

from ...config import (
    FIT_TRIES,
    HOVER_DELAY_RANGE,
    ConfigError,
    Settings,
    create_settings_file,
    settings_file,
    write_settings,
)
from ...i18n import _, load_ui_table, save_ui_entry
from ...render.typeset import CONDENSE_STEPS
from ...systemtexts import for_system, on_windows
from .. import theme
from ..layout import dialog_area, frame_extents, place_window, work_area
from ..scaling import UI_SCALES, clamp_scale
from ..shortcuts import for_keyboard
from ..tooltip import tip
from .caches import box_chars, in_lines
from .system_page import SystemPage


@dataclass(frozen=True)
class SettingRow:
    """One more setting in the dialog (`EXTRA_ROWS`): the `Settings` field *key*; *label* and *tip* in English, keys
    of the window's catalogs (the 16 languages in a ``locales/features`` module, as every string of the window); in
    the *section* "lettering" or "window", under the rows there; a checkbox, or with *choices* ((value, label), ...)
    a list to choose from; *page*: a change letters the page on show again (`PAGE_SETTINGS`). *values*: a checkbox
    of a setting that is one of two words, (the word unticked, the word ticked) - ticked for the second only."""

    key: str
    label: str
    tip: str = ""
    section: str = "window"
    choices: tuple[tuple[str, str], ...] = ()
    page: bool = False
    values: tuple[str, ...] = ()

    def ticked(self, value: Any) -> bool:
        """Whether the checkbox of this row is ticked for the setting's *value*."""
        return value == self.values[1] if self.values else bool(value)

    def value_of(self, ticked: bool) -> Any:
        """The setting's value for the checkbox *ticked* or not."""
        return self.values[1 if ticked else 0] if self.values else bool(ticked)


# ---------------------------------------------------------------- other parts' settings: one line each
# A part's setting is added here in one line; nothing else in this file changes. It shows only where `Settings` has
# the key (a part not merged yet shows nothing), Save writes it into taslation.toml with the others and sets it on the
# window's settings at once (`App._settings_saved`), and the part reads ``settings.<key>`` whenever it acts. Its label
# and tip need the 16 languages (`locales/features/settings_dialog.py`; `tests/test_settings_rows.py` checks them).
SEE_INDICATORS_TIP = ("The pane at the right of the viewer's page: the bubble last under the pointer (its Japanese "
                      "and its translation, to copy or to ask the model again), what TASlation is doing, how far the "
                      "page on show is, the pages turned past. Off: none of these. Also View > Indicators.")
# (``add_area_key``: the key of Add a place to translate, whichever the reader gave it in Tools > Shortcut keys...)
ADD_KEY_LABEL = "The key that adds a place to translate"
ADD_KEY_TIP = ("While the viewer is in front, this key (Insert at first) starts adding a text area, as Edit > Add a "
               "place to translate does; the key again gives it up. Off: the key stays the viewer's. Tools > Shortcut "
               "keys... gives it another key and lists TASlation's other keys.")
START_READER_TIP = ("TASlation starts in Reader mode, every click going to the viewer, for a book you have not "
                    "switched Reader mode on or off for; a book keeps the choice you made for it. Off: it starts "
                    "editing, the page's bubbles taking the mouse and the viewer the keys. From the next start.")
EXTRA_ROWS: tuple[SettingRow, ...] = (
    SettingRow("reuse_lines", "Reuse the translation of a short line seen before",
               "A short line already translated in this book or its series (a cry, a reply) gets the same translation again without asking the model: faster, and alike each time. A correction of yours comes first. The book's cache keeps a keyed hash of the line, never the Japanese."),
    SettingRow("size_emphasis", "Set larger what the original sets larger",
               "Where the original letters part of a bubble larger than the rest, that part is looked for in the translation (one or two short requests beside the page's; the words never change) and lettered larger too, where the bubble holds both sizes. Off: every translation at one size.",
               section="lettering", page=True),
    SettingRow("see_through_indicators", "Indicators at the right of the viewer", SEE_INDICATORS_TIP),
    SettingRow("add_area_key", ADD_KEY_LABEL, ADD_KEY_TIP),
    SettingRow("role", "Start in Reader mode", START_READER_TIP, values=("translator", "reader")),
)
FIELDS = frozenset(f.name for f in fields(Settings))


def shown_rows(rows: tuple[SettingRow, ...] = EXTRA_ROWS) -> tuple[SettingRow, ...]:
    """The rows of *rows* whose setting this version has (`Settings`' fields)."""
    return tuple(row for row in rows if row.key in FIELDS)


@dataclass(frozen=True)
class NumberRow:
    """A setting the dialog asks for as a whole number in a box (`NUMBER_ROWS`): the `Settings` field *key*; *label*
    and *tip* in English (the 16 languages in `locales/features/panel_size.py`); *bounds* (lowest, highest) and, with
    *zero*, 0 besides (automatic), checked on Save (`number_problem`, which *problem* says them in); *step*: the box's
    arrows; in *section*, right under the row of the setting *after* (at the section's end where that row is not
    shown)."""

    key: str
    label: str
    tip: str
    bounds: tuple[int, int]
    problem: str
    zero: bool = False
    step: int = 1
    section: str = "window"
    after: str = "see_through_indicators"

    def fits(self, value: Any) -> bool:
        """Whether *value* is a whole number this row takes."""
        if not isinstance(value, int) or isinstance(value, bool):
            return False
        return (self.zero and value == 0) or self.bounds[0] <= value <= self.bounds[1]


SEE_DELAY_TIP = ("How long the pointer rests on a bubble before its translation gives way to the original under it, and "
                 "the pane at the right shows that bubble. 0: at once.")
# the delay before a bubble under the pointer gives way to the original (`ui.seethrough.hover_delay`)
NUMBER_ROWS: tuple[NumberRow, ...] = (
    NumberRow("hover_delay_ms", "Delay under the pointer (milliseconds):", SEE_DELAY_TIP,
              HOVER_DELAY_RANGE, "The delay under the pointer: a whole number from {low} to {high} milliseconds.",
              step=50),
)


def number_problem(row: NumberRow, value: Any) -> str | None:
    """What is wrong with *value* for the number row *row* (in the window's language), None when nothing is."""
    return None if row.fits(value) else _(row.problem).format(low=row.bounds[0], high=row.bounds[1])


def whole_number(text: str) -> int | str:
    """A number box's text as a whole number; the text itself when it is none (`number_problem` says so on Save)."""
    try:
        return int(str(text).strip())
    except ValueError:
        return str(text).strip()


SHOWN_ROWS = shown_rows()
SHOWN_NUMBERS = tuple(row for row in NUMBER_ROWS if row.key in FIELDS)
SIZE_KEYS = ("min_font_size", "max_font_size", "readable_font_size")
# the dialog's parts, each opened from its own entry of the menus (`ui.groups`) and titled as it (the window's words)
PART_LETTERING, PART_APPEARANCE, PART_SYSTEM = "lettering", "appearance", "system"
PARTS: dict[str, str] = {PART_LETTERING: "Lettering settings", PART_APPEARANCE: "Appearance", PART_SYSTEM: "System"}
SECTION_PART = {"lettering": PART_LETTERING, "window": PART_APPEARANCE}  # an extra row's or number row's section
# what each part holds and saves (gpu_short, update_check and translator_device: on the System page,
# `system_page.SystemPage.gpu_short`, `update_check` and `device_var`)
PART_KEYS: dict[str, tuple[str, ...]] = {
    PART_LETTERING: (*SIZE_KEYS, "text_scale", "uppercase", "slant_text", "fit_tries",
                     *(row.key for row in SHOWN_ROWS if SECTION_PART[row.section] == PART_LETTERING),
                     *dict.fromkeys(row.key for row in SHOWN_NUMBERS if SECTION_PART[row.section] == PART_LETTERING)),
    PART_APPEARANCE: ("ui_scale", "theme",
                      *(row.key for row in SHOWN_ROWS if SECTION_PART[row.section] == PART_APPEARANCE),
                      *dict.fromkeys(row.key for row in SHOWN_NUMBERS
                                     if SECTION_PART[row.section] == PART_APPEARANCE)),
    PART_SYSTEM: ("gpu_short", "update_check", "translator_device"),
}
KEYS = tuple(key for part in PARTS for key in PART_KEYS[part])  # (every part's: the dialog with no part)
# the settings a Save writes for the next start of TASlation alone: the window's settings keep the value the session
# started with (`App._settings_saved`; the one judgement of the GPU at the start counted the translator where that value
# put it, `ocr.place`, and the translator's launch was made from it), and the dialog compares the field with the value
# saved last this session instead (`SettingsDialog.kept`, `saved`)
NEXT_START_KEYS = frozenset({"translator_device"})
# what Save says where one of them was saved: with other settings, after "Saved. The changes apply now."; alone, as
# the whole message (the 16 languages: `locales/features/engine_facts.py`)
NEXT_START_TEXT = '"Translate on" takes effect from the next start of TASlation.'
SAVED_NEXT_START = 'Saved. "Translate on" takes effect from the next start of TASlation.'
# what changes the page: the page on show is lettered again (from the cache, nothing translated anew) once they are set
PAGE_SETTINGS = frozenset({*SIZE_KEYS, "text_scale", "uppercase", "slant_text", "fit_tries",
                           *(row.key for row in SHOWN_ROWS if row.page)})
# Fitting lettering into bubbles (``fit_tries``, `render.typeset.fitted_frame`): a row for each try there is (label,
# tip), ticked where it is tried, in the order tried (the arrows beside it move it), and the smallest size under them;
# the words: `locales/features/fitting.py`
FIT_TITLE = "Fitting lettering into bubbles"
FIT_TEXT = ("Where a translation would be lettered small or with a hyphen, these are tried from the top down (the "
            "arrows change the order). The translation itself is never shortened.")
FIT_ROWS: dict[str, tuple[str, str]] = {
    "turn": ("Turn the line 90 degrees",
             "In a tall, narrow bubble, the line is set across and turned to read from the top down, the tops of the "
             "letters to the right, as on an English book's spine, where that letters it clearly larger. Only where "
             "the text direction is Auto."),
    "condense": ("Narrower letters (down to {percent} %)",
                 "The letters are set a little narrower, down to {percent} % of their width, so that the lines fit at "
                 "a larger size."),
    "hyphenate": ("Hyphens (at most one in a word)",
                  "A long word may be broken with a hyphen, once at most, leaving three letters or more on each line. "
                  "Off: no hyphens at all; a word too wide for its bubble even at the smallest size is set whole and "
                  "runs past it."),
    "overrun": ("Run over the bubble's outline",
                "Where the lettering would still be small, it may run a few pixels over the bubble's outline, edged in "
                "the paper's colour so that it stays readable. Off by default."),
}
FIT_PERCENT = round(min(CONDENSE_STEPS) * 100)  # the narrowest the letters are set (`render.typeset.CONDENSE_STEPS`)
MOVE_UP, MOVE_DOWN = "Move up", "Move down"  # the arrows' tips
MIN_SIZE_TIP = "The translation is never lettered smaller than this, however small its bubble."
MAX_SIZE_TIP = "The translation is lettered as large as its bubble allows, up to this size."
READABLE_TIP = "A translation lettered smaller than this is listed for a second look (Review)."


def fit_order(tries: tuple[str, ...]) -> list[str]:
    """Every try there is (`config.FIT_TRIES`) in the order the rows show them: those of *tries* in their order, then
    the others in theirs."""
    return [*(t for t in tries if t in FIT_TRIES), *(t for t in FIT_TRIES if t not in tries)]
# the lettering sizes offered: 80 % to 130 % by 5, then on to 200 % by 10 (`config.TEXT_SCALE_RANGE`)
TEXT_SCALES = (*(round(0.8 + 0.05 * i, 2) for i in range(11)), *(round(1.4 + 0.1 * i, 2) for i in range(7)))
SIZE_RANGE = (0, 200)  # what a size box steps through (the bounds are checked on Save: `size_problem`)
# the dialogs' colours (`theme`: applied at once by `App._settings_saved`; the panes take the viewer's); the words:
# `locales/features/window_theme.py`
THEME_CHOICES = (("system", "As Windows is set"), ("light", "Light"), ("dark", "Dark"))
THEME_TIP = ("The dialogs' colours: light, dark, or as Windows has them for apps (the app mode in Windows' colour "
             "settings). The side panes take theirs from the ground of the page in the viewer. While Windows' high "
             "contrast is on, the dialogs take Windows' colours.")
CONTRAST_TEXT = "Windows' high contrast is on: the dialogs take Windows' colours."
# (Linux) the tip where the desktop tells programs nothing of its light or dark: the choices are Light and Dark alone
THEME_TIP_FIXED = ("The dialogs' colours: light or dark. This desktop does not tell programs whether it is set light "
                   "or dark, so the dialogs cannot follow it. The side panes take theirs from the ground of the page "
                   "in the viewer.")


def theme_choices(system: str | None = None, follows: bool | None = None) -> tuple[tuple[str, str], ...]:
    """The colours offered on *system* (`osys.family`'s name; the one that runs when None): `THEME_CHOICES` on
    Windows; on Linux and macOS the same with the first choice in words of their own ("As the system is set":
    `systemtexts.WORDS`, so that no choice names Windows) where the system's light or dark can be read (*follows*;
    None: `theme.follows_system`), else Light and Dark alone - a setting of "system" shows as Light there and stays
    as it is until another choice is made (`SettingsDialog.values`)."""
    if on_windows(system):
        return THEME_CHOICES
    if follows is None:
        follows = theme.follows_system()
    if not follows:
        return THEME_CHOICES[1:]
    value, label = THEME_CHOICES[0]
    return ((value, for_system(label, windows=False)), *THEME_CHOICES[1:])


def theme_tip(system: str | None = None, follows: bool | None = None) -> str:
    """The colours row's tip (a key of the window's) on *system*: Windows' own (`THEME_TIP`); elsewhere its words of
    Linux and macOS where the choices follow the system (`theme_choices`), else that the desktop tells nothing of its
    light or dark (`THEME_TIP_FIXED`)."""
    if on_windows(system):
        return THEME_TIP
    if follows is None:
        follows = theme.follows_system()
    return for_system(THEME_TIP, windows=False) if follows else THEME_TIP_FIXED


def theme_setting(shown: str, at_open: tuple[str, str], system: str | None = None,
                  follows: bool | None = None) -> str:
    """The colours setting the box's label *shown* stands for: while it shows what it showed when the dialog opened,
    the setting it had then (*at_open*: that label and the setting, "" for a setting the choices do not know); else the
    choice of `theme_choices` it names (the first for none)."""
    label_then, setting = at_open
    if setting and shown == label_then:
        return setting
    choices = theme_choices(system, follows)
    return next((value for value, label in choices if _(label) == shown), choices[0][0])


TEXT_CHARS = 58  # the dialog's sentences are broken at so many "0" widths of its font: as many words at any scale
PAGE_LEAST = 160  # the least height a page keeps on a screen too low for the rest of the dialog (pixels)
IGNORED_TABLE, IGNORED_ENTRY = "settings", "ignored"  # where ui.json keeps the unknown keys named last


def scale_label(scale: float) -> str:
    """A UI scale as the Text size box shows it: "125 %"."""
    return f"{round(clamp_scale(scale) * 100)} %"


def scale_of(label: str) -> float:
    """The UI scale a Text size entry stands for ("125 %" -> 1.25); ValueError for what is none."""
    return clamp_scale(float(label.replace("%", "").strip()) / 100.0)


def text_scale_choices(current: float) -> list[str]:
    """The lettering sizes a box offers (`TEXT_SCALES`), with *current* among them where the file has another."""
    shown = [percent(s) for s in TEXT_SCALES]
    if percent(current) not in shown:
        shown = sorted(set(shown) | {percent(current)}, key=percent_of)
    return shown


def percent(scale: float) -> str:
    """A lettering size as its box shows it: "90 %"."""
    return f"{round(float(scale) * 100)} %"


def percent_of(label: str) -> float:
    """The lettering size a box entry stands for ("90 %" -> 0.9); ValueError for what is none."""
    return round(float(label.replace("%", "").strip()) / 100.0, 4)


def size_problem(low: int, high: int, readable: int) -> str | None:
    """What is wrong with the three lettering sizes (in the window's language), None when nothing is: as
    `Settings.validate` checks them."""
    if low < 4 or high < low or (readable and not low <= readable <= high) or readable < 0:
        return _("The sizes do not fit together: the smallest at least 4, the largest at least the smallest, and the review size 0 or between the two.")
    return None


def open_in_editor(path: Path) -> None:
    """*path* opened with the program Windows has for it, else with Notepad (a .toml file often has none)."""
    if sys.platform == "win32":
        try:
            os.startfile(str(path))  # type: ignore[attr-defined]
            return
        except OSError:
            pass
        subprocess.Popen(["notepad.exe", str(path)])
        return
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    subprocess.Popen([opener, str(path)])


class ScrolledPage(ttk.Frame):
    """A page of the dialog's notebook: its content (`hold`, made with ``canvas`` as its master so that the canvas
    cuts it off) as tall as it is, or as tall as ``limit`` with a bar at the side for the rest (`fit`, again whenever
    the content's size changes). `SettingsDialog._fit` sets the limit from the screen's height."""

    def __init__(self, master: tk.Misc):
        super().__init__(master)
        background = ttk.Style(self).lookup("TFrame", "background") or self.winfo_toplevel().cget("background")
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, background=background,
                                yscrollincrement=tkfont.nametofont("TkDefaultFont").metrics("linespace"))
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.limit: int | None = None
        self.content: tk.Misc | None = None

    def hold(self, content: tk.Misc) -> None:
        self.content = content
        self.canvas.create_window(0, 0, window=content, anchor="nw")
        content.bind("<Configure>", lambda _e: self.fit(), add="+")
        self.fit()

    def scrolls(self) -> bool:
        """Whether part of the content is out of sight (the bar shows)."""
        return bool(self.bar.winfo_manager())

    def fit(self) -> None:
        if self.content is None:
            return
        try:
            width, height = self.content.winfo_reqwidth(), self.content.winfo_reqheight()
            shown = height if self.limit is None else min(height, self.limit)
            self.canvas.configure(width=width, height=shown, scrollregion=(0, 0, width, height))
            if shown < height:
                if not self.scrolls():
                    self.bar.pack(side="right", fill="y")
            elif self.scrolls():
                self.bar.pack_forget()
                self.canvas.yview_moveto(0)
        except tk.TclError:
            pass

    def show(self, widget: tk.Misc) -> None:
        """*widget* (in the content, on the screen) scrolled into sight with a line of room around it, as when the
        keyboard goes to it."""
        if self.content is None or not self.scrolls():
            return
        try:
            room = int(self.canvas.winfo_fpixels(self.canvas.cget("yscrollincrement")))
            top = widget.winfo_rooty() - self.content.winfo_rooty() - room
            bottom = top + widget.winfo_height() + 2 * room
            seen, height = int(self.canvas.canvasy(0)), max(1, self.content.winfo_reqheight())
            if top < seen:
                self.canvas.yview_moveto(max(0, top) / height)
            elif bottom > seen + self.canvas.winfo_height():
                self.canvas.yview_moveto((bottom - self.canvas.winfo_height()) / height)
        except tk.TclError:
            pass


class SettingsDialog(tk.Toplevel):
    """The settings of *part* (`PARTS`; None: all of them, General and System in a notebook) for *settings* (the
    window's own object: what is saved is set on it by *on_saved*, the changed settings by name): the lettering's, the
    appearance's, or where the stages run (the System page: *pipeline* gives the window's pipeline, for its translator
    and its OCR readers); under them the file the settings are written to (`config.settings_file`) in a read-only
    line, Open settings file, Save and Close. ``message`` holds what the last Save or Open said. Not modal: the window
    goes on behind it. Where the whole dialog would be taller than the screen's work area under the window, the pages
    scroll (`ScrolledPage`, `_fit`), so that the buttons stay on the screen. *saved*: the values of `NEXT_START_KEYS`
    saved this session (the window's record, `App.open_settings`; the dialog's own when None), which their fields
    start from and are compared with (`kept`), and which a Save adds to."""

    def __init__(self, master: tk.Misc, settings: Settings, on_saved: Callable[[dict[str, Any]], None] | None = None,
                 pipeline: Callable[[], Any] | None = None, part: str | None = None,
                 saved: dict[str, Any] | None = None):
        super().__init__(master)
        self.withdraw()  # measured and placed before it first shows
        self._room = self._others = 0  # (`_fit`)
        self.settings = settings
        self.saved: dict[str, Any] = saved if saved is not None else {}
        self.on_saved = on_saved
        self.part = part
        if part is not None and part not in PARTS:
            raise ValueError(f"no such part of the settings: {part}")
        self.shows: tuple[str, ...] = tuple(PARTS) if part is None else (part,)  # (the parts it holds)
        self.path = settings_file(settings)
        self.title(_("Settings") if part is None else _(PARTS[part]))
        self.transient(master)
        self.resizable(False, False)
        zero = max(1, tkfont.nametofont("TkDefaultFont").measure("0"))
        self.text_width = TEXT_CHARS * zero
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)
        self.sizes: dict[str, tk.StringVar] = {}
        self.extra: dict[str, tk.Variable] = {}
        self.numbers: dict[str, tk.StringVar] = {}  # (the boxes of `SHOWN_NUMBERS`)
        self.pages: ttk.Notebook | None = None  # (the dialog with no part: General and System)
        self.general_tab: ScrolledPage | None = None
        self.system_tab: ScrolledPage | None = None
        self.system: SystemPage | None = None
        if part is None:
            self.pages = ttk.Notebook(frm)
            self.pages.pack(fill="both", expand=True)
            self.general_tab, self.system_tab = (ScrolledPage(self.pages) for _i in range(2))
        elif part == PART_SYSTEM:
            self.system_tab = ScrolledPage(frm)
            self.system_tab.pack(fill="both", expand=True)
        else:
            self.general_tab = ScrolledPage(frm)
            self.general_tab.pack(fill="both", expand=True)
        if self.general_tab is not None:
            general = ttk.Frame(self.general_tab.canvas, padding=8)
            if self.pages is not None:
                self.pages.add(self.general_tab, text=_("General"))
            if PART_LETTERING in self.shows:
                self._lettering_frames(general)
            if PART_APPEARANCE in self.shows:
                self._window_frame(general)
            self.general_tab.hold(general)
        if self.system_tab is not None:
            self.system = SystemPage(self.system_tab.canvas, settings, self.text_width, pipeline=pipeline,
                                     device=self.kept("translator_device"))
            self.system_tab.hold(self.system)
        if self.pages is not None:
            self.pages.add(self.system_tab, text=_("System"))
            self.pages.bind("<<NotebookTabChanged>>", self._page_shown)

        where = ttk.Frame(frm)
        where.pack(fill="x", pady=(10, 0))
        ttk.Label(where, text=_("Settings file:")).pack(anchor="w")
        self.path_field = ttk.Entry(where, width=TEXT_CHARS)
        self.path_field.insert(0, str(self.path))
        self.path_field.configure(state="readonly")
        self.path_field.pack(fill="x", pady=(2, 0))

        self.message_var = tk.StringVar(self, value="")
        self.message_label = ttk.Label(frm, textvariable=self.message_var, justify="left")
        self.message_label.pack(anchor="w", fill="x", pady=(8, 0))
        btns = ttk.Frame(frm)
        btns.pack(fill="x", pady=(8, 0))
        self.open_btn = ttk.Button(btns, text=_("Open settings file"), command=self.open_file)
        self.open_btn.pack(side="left")
        tip(_("Open the file with every setting in your text editor (it is made first when there is none). Changes made there apply at the next start."), self.open_btn)
        ttk.Button(btns, text=_("Close"), command=self.destroy).pack(side="right")
        self.save_btn = ttk.Button(btns, text=_("Save"), command=self.save, default="active")
        self.save_btn.pack(side="right", padx=(0, 6))
        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<MouseWheel>", self._wheel, add="+")
        self.bind("<FocusIn>", self._focus_shown, add="+")
        self._fit(master)
        place_window(self, master)
        if master.winfo_viewable():  # (a window not on the screen, as the tests' root: it stays out of sight)
            self.deiconify()
            if part == PART_SYSTEM:  # (the System page alone: shown at once, it looks)
                self.system.shown()

    def _lettering_frames(self, general: ttk.Frame) -> None:
        """The lettering's frame and Fitting lettering into bubbles (`PART_LETTERING`)."""
        letters = ttk.LabelFrame(general, text=_("Lettering"), padding=8)
        letters.pack(fill="x")
        self._size_row(letters, 0, "max_font_size", "Largest size (pixels):", MAX_SIZE_TIP)
        self._size_row(letters, 1, "readable_font_size", "List for review below (pixels, 0: never):", READABLE_TIP)
        name = ttk.Label(letters, text=_("Lettering size:"))
        name.grid(row=2, column=0, sticky="w", pady=1)
        self.text_scale = tk.StringVar(self, value=percent(self.settings.text_scale))
        box = ttk.Combobox(letters, textvariable=self.text_scale, values=text_scale_choices(self.settings.text_scale),
                           state="readonly", width=7)
        box.grid(row=2, column=1, sticky="w", padx=(8, 0), pady=1)
        tip(_("Every translation lettered smaller or larger by so much (100 %: as large as its bubble allows), never past its bubble or the largest size. A book can have its own: File > Book settings..., while editing."), name, box)
        self.uppercase = tk.BooleanVar(self, value=bool(self.settings.uppercase))
        check = ttk.Checkbutton(letters, text=_("Capital letters"), variable=self.uppercase)
        check.grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))
        tip(_("Letter the translations in capitals, as many comics in English are."), check)
        self.slant = tk.BooleanVar(self, value=bool(self.settings.slant_text))
        check = ttk.Checkbutton(letters, text=_("Slanted lettering: read upright and lettered at its slant"),
                                variable=self.slant)
        check.grid(row=4, column=0, columnspan=2, sticky="w", pady=(2, 0))
        tip(_("Lettering set at a slant is turned upright to be read, and the translation is lettered at the same slant. Off: everything upright."), check)
        self._extra_rows(letters, "lettering", 5)

        fitting = ttk.LabelFrame(general, text=_(FIT_TITLE), padding=8)
        fitting.pack(fill="x", pady=(10, 0))
        ttk.Label(fitting, text=in_lines(_(FIT_TEXT), self.text_width), justify="left").grid(
            row=0, column=0, columnspan=2, sticky="w")
        self.fit_frame = ttk.Frame(fitting)
        self.fit_frame.grid(row=1, column=0, columnspan=2, sticky="we", pady=(4, 0))
        self.fit_order = fit_order(tuple(self.settings.fit_tries))  # (the rows' order, top first)
        self.fit_ticked: dict[str, tk.BooleanVar] = {}
        self.fit_rows: dict[str, tuple[ttk.Frame, ttk.Checkbutton, ttk.Button, ttk.Button]] = {}
        for key in FIT_TRIES:
            label, hint = FIT_ROWS[key]
            line = ttk.Frame(self.fit_frame)
            self.fit_ticked[key] = tk.BooleanVar(self, value=key in self.settings.fit_tries)
            check = ttk.Checkbutton(line, text=_(label).format(percent=FIT_PERCENT), variable=self.fit_ticked[key])
            down = ttk.Button(line, text="▼", width=2, command=lambda k=key: self.move_try(k, 1))
            up = ttk.Button(line, text="▲", width=2, command=lambda k=key: self.move_try(k, -1))
            down.pack(side="right")
            up.pack(side="right", padx=(8, 2))
            check.pack(side="left")
            tip(_(hint).format(percent=FIT_PERCENT), check)
            tip(_(MOVE_UP), up)
            tip(_(MOVE_DOWN), down)
            self.fit_rows[key] = (line, check, up, down)
        self._lay_tries()
        self._size_row(fitting, 2, "min_font_size", "Smallest size (pixels):", MIN_SIZE_TIP, pady=(6, 1))

    def _window_frame(self, general: ttk.Frame) -> None:
        """The dialogs' frame: their text size and colours, and the rows of the section "window" (`PART_APPEARANCE`)."""
        window = ttk.LabelFrame(general, text=_("Dialogs"), padding=8)
        window.pack(fill="x", pady=(10, 0) if PART_LETTERING in self.shows else 0)
        name = ttk.Label(window, text=_("Text size:"))
        name.grid(row=0, column=0, sticky="w")
        scales = [scale_label(s) for s in UI_SCALES]
        current = scale_label(self.settings.ui_scale)
        if current not in scales:
            scales = sorted(set(scales) | {current}, key=scale_of)
        self.scale = tk.StringVar(self, value=current)
        box = ttk.Combobox(window, textvariable=self.scale, values=scales, state="readonly", width=7)
        box.grid(row=0, column=1, sticky="w", padx=(8, 0))
        tip(_(for_system("The size of the dialogs' text, times what Windows sets for the monitor (100 %: as Windows has it).")), name, box)
        name = ttk.Label(window, text=_("Colours:"))
        name.grid(row=1, column=0, sticky="w", pady=(4, 0))
        self._colours_follow = theme.follows_system()  # (off Windows: whether the system's light or dark is read)
        choices = theme_choices(follows=self._colours_follow)
        setting = getattr(self.settings, "theme", "system")
        self.colours_var = tk.StringVar(self, value=self._shown(choices, setting))
        # (kept as it is while the box shows what it showed: off Windows "system" shows as Light: `theme_setting`)
        self._colours_at_open = (self.colours_var.get(), setting if setting in dict(THEME_CHOICES) else "")
        shown = [_(label) for _value, label in choices]
        box = ttk.Combobox(window, textvariable=self.colours_var, values=shown, state="readonly",
                           width=box_chars(shown))
        box.grid(row=1, column=1, sticky="w", padx=(8, 0), pady=(4, 0))
        tip(_(theme_tip(follows=self._colours_follow)), name, box)
        if theme.high_contrast():  # the choice waits while Windows' high contrast is on (`theme.effective`)
            ttk.Label(window, text=in_lines(_(CONTRAST_TEXT), self.text_width), justify="left").grid(
                row=2, column=0, columnspan=2, sticky="w", pady=(2, 0))
        self._extra_rows(window, "window", 4)

    # ------------------------------------------------------------------ the pages' height
    def _fit(self, master: tk.Misc) -> None:
        """How tall the pages may be (`ScrolledPage.limit`): what the work area of the monitor under *master* (where
        `place_window` puts the dialog, or the primary one) leaves once the title bar, the border and the rest of the
        dialog are counted. The message line is counted as it is (`_limit_pages`, again whenever it changes)."""
        try:
            self.update_idletasks()
            if master.winfo_viewable():  # (where `place_window` puts it: over the window, or where it says)
                (_left, top, _right, bottom), centre = dialog_area(self, master)
            else:
                (_left, top, _right, bottom), centre = work_area(self), None
            border, caption = frame_extents(centre)
            self._room = bottom - top - caption - border
            tallest = max(page.canvas.winfo_reqheight() for page in self.scrolled_pages())
            self._others = self.winfo_reqheight() - tallest - self.message_label.winfo_reqheight()
        except tk.TclError:
            return
        self._limit_pages()

    def _limit_pages(self) -> None:
        if not self._room:
            return
        limit = max(PAGE_LEAST, self._room - self._others - self.message_label.winfo_reqheight())
        for page in self.scrolled_pages():
            page.limit = limit
            page.fit()

    def scrolled_pages(self) -> tuple[ScrolledPage, ...]:
        return tuple(page for page in (self.general_tab, self.system_tab) if page is not None)

    def _wheel(self, event: tk.Event) -> None:
        """The mouse wheel anywhere over the dialog scrolls the page in front where it scrolls; not over a box, a list
        or a bar, which take the wheel themselves."""
        widget = event.widget
        try:
            if isinstance(widget, tk.Misc) and widget.bind_class(widget.winfo_class(), "<MouseWheel>"):
                return
            page = (self.nametowidget(self.pages.select()) if self.pages is not None  # (a part: its one page)
                    else self.scrolled_pages()[0])
        except (tk.TclError, KeyError, IndexError):
            return
        if isinstance(page, ScrolledPage) and page.scrolls() and event.delta:
            steps = max(1, abs(int(event.delta)) // 40)  # (three lines a notch, as Windows has it)
            page.canvas.yview_scroll(-steps if event.delta > 0 else steps, "units")

    def _focus_shown(self, event: tk.Event) -> None:
        """A field the keyboard goes to on a page that scrolls is scrolled into sight."""
        widget = event.widget
        if not isinstance(widget, tk.Misc):
            return
        for page in self.scrolled_pages():
            if page.content is not None and str(widget).startswith(str(page.content) + "."):
                page.show(widget)

    # ------------------------------------------------------------------ the fields
    def _page_shown(self, _event: Any = None) -> None:
        """A page came to the front: the System page looks the first time."""
        try:
            if self.pages is not None and self.system is not None and self.pages.select() == str(self.system_tab):
                self.system.shown()
        except tk.TclError:
            pass

    def _extra_rows(self, frame: ttk.LabelFrame, section: str, row: int) -> None:
        """The rows of `SHOWN_ROWS` in *section*, in *frame* from grid row *row* on (`self.extra`: their variables),
        each number row of the section (`SHOWN_NUMBERS`) under the row it goes after, else at the end."""
        numbers = [spec for spec in SHOWN_NUMBERS if spec.section == section]
        for spec in SHOWN_ROWS:
            if spec.section != section:
                continue
            value = getattr(self.settings, spec.key)
            var: tk.Variable
            if spec.choices:
                name = ttk.Label(frame, text=_(spec.label))
                name.grid(row=row, column=0, sticky="w", pady=(4, 0))
                var = tk.StringVar(self, value=self._shown(spec.choices, value))
                shown = [_(label) for _value, label in spec.choices]
                box = ttk.Combobox(frame, textvariable=var, values=shown, state="readonly",
                                   width=box_chars(shown))
                box.grid(row=row, column=1, sticky="w", padx=(8, 0), pady=(4, 0))
                widgets: tuple[tk.Misc, ...] = (name, box)
            else:
                var = tk.BooleanVar(self, value=spec.ticked(value))
                check = ttk.Checkbutton(frame, text=_(spec.label), variable=var)
                check.grid(row=row, column=0, columnspan=2, sticky="w", pady=(4, 0))
                widgets = (check,)
            if spec.tip:
                tip(_(for_keyboard(spec.tip)), *widgets)  # (ADD_KEY_TIP names Insert: a Mac's names its own key)
            self.extra[spec.key] = var
            row += 1
            for number in [n for n in numbers if n.after == spec.key]:
                numbers.remove(number)
                self._number_row(frame, number, row)
                row += 1
        for number in numbers:
            self._number_row(frame, number, row)
            row += 1

    def _number_row(self, frame: ttk.LabelFrame, spec: NumberRow, row: int) -> None:
        """The number row *spec* in *frame* at grid row *row*: its label and a box with arrows (`self.numbers`)."""
        name = ttk.Label(frame, text=_(spec.label))
        name.grid(row=row, column=0, sticky="w", pady=(4, 0))
        var = tk.StringVar(self, value=str(getattr(self.settings, spec.key)))
        low, high = spec.bounds
        if spec.zero:  # (0 and then the bounds: the arrows skip what Save would refuse)
            box = ttk.Spinbox(frame, values=(0, *range(low, high + 1, spec.step)), textvariable=var, width=6)
        else:
            box = ttk.Spinbox(frame, from_=low, to=high, increment=spec.step, textvariable=var, width=6)
        var.set(str(getattr(self.settings, spec.key)))  # (as the file has it, also where the arrows do not stop)
        box.grid(row=row, column=1, sticky="w", padx=(8, 0), pady=(4, 0))
        tip(_(spec.tip), name, box)
        self.numbers[spec.key] = var

    def _size_row(self, frame: ttk.LabelFrame, row: int, key: str, label: str, hint: str,
                  pady: Any = 1) -> None:
        """A lettering size's row (`SIZE_KEYS`) in *frame* at grid row *row*: its label and a box with arrows."""
        name = ttk.Label(frame, text=_(label))
        name.grid(row=row, column=0, sticky="w", pady=pady)
        var = tk.StringVar(self, value=str(getattr(self.settings, key)))
        box = ttk.Spinbox(frame, from_=SIZE_RANGE[0], to=SIZE_RANGE[1], textvariable=var, width=5)
        box.grid(row=row, column=1, sticky="w", padx=(8, 0), pady=pady)
        tip(_(hint), name, box)
        self.sizes[key] = var

    def _lay_tries(self) -> None:
        """The fitting rows in `fit_order`, top first; the first one's up arrow and the last one's down arrow off."""
        for line, *_widgets in self.fit_rows.values():
            line.pack_forget()
        for i, key in enumerate(self.fit_order):
            line, _check, up, down = self.fit_rows[key]
            line.pack(fill="x", pady=1)
            up.state(["disabled"] if i == 0 else ["!disabled"])
            down.state(["disabled"] if i == len(self.fit_order) - 1 else ["!disabled"])

    def move_try(self, key: str, step: int) -> None:
        """The fitting row *key* moved up (*step* -1) or down (+1) by one, where it can be."""
        i = self.fit_order.index(key)
        j = i + step
        if 0 <= j < len(self.fit_order):
            self.fit_order[i], self.fit_order[j] = self.fit_order[j], self.fit_order[i]
            self._lay_tries()

    def fit_tries(self) -> tuple[str, ...]:
        """The tries ticked, in the order the rows show them (``fit_tries``)."""
        return tuple(key for key in self.fit_order if self.fit_ticked[key].get())

    @staticmethod
    def _shown(choices: tuple[tuple[str, str], ...], value: str) -> str:
        return next((_(label) for v, label in choices if v == value), _(choices[0][1]))

    @staticmethod
    def _value(choices: tuple[tuple[str, str], ...], shown: str) -> str:
        return next((v for v, label in choices if _(label) == shown), choices[0][0])

    def values(self) -> dict[str, Any]:
        """What the fields of the parts the dialog holds say, by setting (`PART_KEYS` of `shows`: nothing of another
        part, which another dialog may be changing); ValueError for a size that is no whole number."""
        out: dict[str, Any] = {key: int(var.get().strip()) for key, var in self.sizes.items()}
        if PART_LETTERING in self.shows:
            out["text_scale"] = percent_of(self.text_scale.get())
            out["uppercase"] = bool(self.uppercase.get())
            out["slant_text"] = bool(self.slant.get())
            out["fit_tries"] = self.fit_tries()
        if PART_APPEARANCE in self.shows:
            out["ui_scale"] = scale_of(self.scale.get())
            out["theme"] = theme_setting(self.colours_var.get(), getattr(self, "_colours_at_open", ("", "")),
                                         follows=getattr(self, "_colours_follow", None))
        for spec in SHOWN_ROWS:  # (a row of a part held but not shown: as it is in force)
            if SECTION_PART[spec.section] not in self.shows:
                continue
            var = self.extra.get(spec.key)
            if var is None:
                out[spec.key] = getattr(self.settings, spec.key)
                continue
            out[spec.key] = self._value(spec.choices, var.get()) if spec.choices else spec.value_of(bool(var.get()))
        for spec in SHOWN_NUMBERS:  # (as typed when it is no whole number: `number_problem` says so on Save)
            if SECTION_PART[spec.section] not in self.shows:
                continue
            var = self.numbers.get(spec.key)
            out[spec.key] = getattr(self.settings, spec.key) if var is None else whole_number(var.get())
        if self.system is not None:
            out["gpu_short"] = self.system.gpu_short_value()
            out["update_check"] = self.system.update_check_value()
            out["translator_device"] = self.system.translator_device_value()
        return out

    def kept(self, key: str) -> Any:
        """What the field of *key* is compared with to say whether it changed: the value saved this session for a
        setting of `NEXT_START_KEYS` (*saved*), else the one in force."""
        return self.saved[key] if key in NEXT_START_KEYS and key in self.saved else getattr(self.settings, key)

    def number_problem(self, values: dict[str, Any]) -> str | None:
        """What is wrong with the number boxes' *values* (`number_problem`), the first one; None when nothing is."""
        return next((p for p in (number_problem(spec, values[spec.key]) for spec in SHOWN_NUMBERS
                                 if spec.key in values) if p), None)

    def changed(self) -> dict[str, Any]:
        """The fields that differ from the settings in force (`kept`: for a setting of `NEXT_START_KEYS`, from the value
        saved this session)."""
        return {key: value for key, value in self.values().items() if self.kept(key) != value}

    def _say(self, text: str, error: bool = False) -> None:
        self.message_var.set(in_lines(text, self.text_width) if text else "")
        self.message_label.configure(foreground=theme.colour("error") if error else "")
        self._limit_pages()  # (a longer message: the pages give it room, so that the buttons stay on the screen)

    # ------------------------------------------------------------------ Save and Open
    def save(self) -> bool:
        """The changed fields written into the settings file and handed to *on_saved*; what happened in the message
        line. Whether they were saved (nothing to save counts)."""
        problem = None
        try:
            values = self.values()
        except ValueError:
            problem = size_problem(-1, -1, -1)
        else:
            sizes = all(key in values for key in SIZE_KEYS)  # (the lettering's part only)
            problem = ((sizes and size_problem(values["min_font_size"], values["max_font_size"],
                                               values["readable_font_size"]))
                       or self.number_problem(values))
        if problem:
            self._say(problem, error=True)
            return False
        changed = {key: value for key, value in values.items() if self.kept(key) != value}
        if not changed:
            self._say(_("Nothing changed."))
            return True
        try:
            replace(self.settings, **changed).validate()
            write_settings(self.path, changed)
        except (ConfigError, OSError) as e:
            why = getattr(e, "strerror", None) or str(e)
            self._say(_("Not saved: {error}").format(error=why), error=True)
            return False
        self.saved.update({key: value for key, value in changed.items() if key in NEXT_START_KEYS})
        if self.on_saved is not None:
            self.on_saved(dict(changed))
        later = set(changed) & NEXT_START_KEYS  # (from the next start alone: said so, never "apply now" for them only)
        text = _(SAVED_NEXT_START) if later == set(changed) else _("Saved. The changes apply now.")
        if "ui_scale" in changed:
            text += " " + _("The new text size shows in full after a restart.")
        if later and later != set(changed):
            text += " " + _(NEXT_START_TEXT)
        self._say(text)
        return True

    def open_file(self) -> Path | None:
        """The settings file in the reader's editor, made from the example first when there is none; the file, None
        when it could not be made or opened (said in the message line: `open_settings_file`)."""
        text, failed = open_settings_file(self.path)
        self._say(text, error=failed)
        return None if failed else self.path


def open_settings_file(path: Path) -> tuple[str, bool]:
    """The settings file *path* in the reader's editor, made from the example first when there is none (the dialog's
    Open settings file, and Tools > Open settings file: `App.open_settings_file`): what to say of it, in the window's
    language, and whether it failed."""
    try:
        made = create_settings_file(path)
        open_in_editor(path)
    except OSError as e:
        return _("Could not open the file: {error}").format(error=e.strerror or type(e).__name__), True
    return (_("The file was made: every setting in it is a note until you delete its \"#\".") if made
            else _("Changes made in the file apply at the next start.")), False


def ignored_note(settings: Settings) -> str | None:
    """What the window says of the keys in the settings file this version does not know (by name only), or None."""
    names = tuple(getattr(settings, "ignored_keys", ()) or ())
    if not names:
        return None
    return _("TASlation does not know these settings in taslation.toml and leaves them out: {names}. Tools > Open settings file opens it.").format(
        names=", ".join(names))


def warn_ignored(master: tk.Misc, settings: Settings, tell: Callable[..., Any]) -> bool:
    """The unknown keys of the settings file named once (`ignored_note`) with *tell* (`caches.tell`, not waited for);
    the same names are not named again on later starts (``ui.json``). Whether it was said."""
    note = ignored_note(settings)
    if note is None:
        return False
    state = Path(settings.state_dir)
    names = ",".join(settings.ignored_keys)
    if load_ui_table(state, IGNORED_TABLE).get(IGNORED_ENTRY) == names:
        return False
    tell(master, note, icon="info", wait=False)
    save_ui_entry(state, IGNORED_TABLE, IGNORED_ENTRY, names)
    return True
