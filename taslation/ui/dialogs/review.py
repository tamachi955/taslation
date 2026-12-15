"""Translator mode's dialogs on the page's regions: the list of those worth a look (`ReviewDialog`, `review_rows`)
and the region editor (`EditBubbleDialog`), whose formatting bar sets a region's lettering as a word processor's text
box does: bold and italic, the font family and size, the alignment, the line and letter spacing, the slant, the text
direction, the text colour and the outline (`InkChoice`), and on its first screen how the original lettering is taken
off (the Erase row, with the line under it that says how it was this time); the page behind it shows each change a
moment later. The editor shows the region as the page has it (a crop of the frame in memory, never written anywhere),
reads its Japanese again on demand where the page came from the cache (which keeps none),
goes to the region before or after it in reading order, and asks before it drops what was typed."""

from __future__ import annotations

import re
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import replace
from tkinter import colorchooser, ttk
from typing import Any, Callable

from PIL import Image, ImageTk

from ...annotations import (ALIGNS, DIRECTIONS, ERASE_ONLY, INK_NAMES, LETTER_SPACINGS, REGION_KINDS, SLANTS,
                             STYLE_SIZES, VALIGNS, RegionStyle, ink_code)
from ...drawn_lettering import ERASED_BY, erased_by
from ...i18n import _
from ...locate_large import checked, follow
from ...regions import ERASED
from ...render import route as erase_route
from ...review import reason_label
from ...speakers import choices as speaker_choices
from ...speakers import shown as shown_speaker
from ...speakers import stored as stored_speaker
from ...subjects import choices as subject_choices
from ...subjects import grouped as subject_rows
from ...subjects import joined as joined_subjects
from ...subjects import row_subject
from ...subjects import shown as shown_subject
from ...subjects import stored as stored_subject
from ...systemtexts import for_system
from ...textclean import clean_reading
from ...translate.base import accepts
from .. import shortcuts, theme
from ..layout import FlowBar, dialog_area, fit_combobox, frame_extents, frame_rect, place_window, work_area, wrap_label
from ..font_memory import StarButton, font_choices
from ..progress import status_word
from ..tooltip import tip
from . import caches
from .drawn import DrawnLettering
from .fitting import FittedBar, ScrolledPage, wheel_scrolls
from .help import explain_button

# The kinds of text a region holds, as the editor's Kind list names them (the annotations keep the codes).
REGION_KIND_WORDS = {"": "(not set)", "speech": "Speech", "thought": "Thought", "shout": "Shout",
                     "narration": "Narration", "sfx": "Sound effect", "handwritten": "Handwritten",
                     ERASE_ONLY: "Erase only"}  # (erase only: the lettering is erased and nothing is set there)
ERASE_ONLY_TIP = ("Erase only: the lettering is erased and nothing is set in its place; the region is not translated "
                  "and not counted as untranslated.")
# ... and how a sound effect is lettered, and that the program finds the ones on the drawing (`Pipeline._sound_word`)
SFX_TIP = ("Sound effect: lettered at the slant the drawing gives it, as large as it fits, in the series dictionary's "
           "lettering for sound effects. The program finds the sound words lettered on the drawing itself: (not set) "
           "keeps what it found, and another kind turns it off.")
ASKING = {"again": "Asking the model for a new translation...", "compare": "Asking the model with each subject..."}
# the subject the line leaves out (`taslation.subjects`; `locales.features.subjects`): its field and the field's tip
SUBJECT_LABEL = "Subject:"
SUBJECT_TIP = ("Who does what the line says, where the Japanese leaves it out and the translation gets the person "
               "wrong. Ask again then translates the line with it.")
# ... and Compare beside it: the line asked with every subject, the answers listed under the Subject row, one per
# distinct translation (`subjects.grouped`; `locales.features.subject_compare`), what the line says once they are
# there, and how wide the row's subjects and its translation wrap (in widths of a digit of the window's font)
COMPARE_WORD = "Compare"
COMPARE_TIP = ("Ask the model for this line with each subject and show the translations side by side. Pick the one "
               "that fits the picture.")
COMPARED = "The translations with each subject are under the Subject list: click the one that fits the picture."
COMPARE_WHO_CHARS, COMPARE_TEXT_CHARS = 18, 40
NO_ROW = "none"  # the rows' mark on none of them (no subject chosen, or none of theirs)
# under the hint for the model, when the translation model in use follows a hint only now and then
# (`translate.base.hint_support` "sometimes": PLaMo, followed in about half of the answers of a test)
HINT_SOMETIMES = ("This model follows a hint only sometimes (about half the time in a test), best for how a name or "
                  "term is read and who or how many are meant. Names and terms that must always come out the same "
                  "belong in the series dictionary.")
FLASH = theme.LIGHT["flash"]  # the translation box, for a moment, when the model's new translation is put in it (light)
FLASH_MS = 1200
# the formatting bar
PREVIEW_MS = 300  # after the last change in the editor, this long until the page behind it shows the region again
FACE_TIPS = {"bold": "Set this text in bold.", "italic": "Set this text in italic."}
SLANT_TIP = ("How far the lines are turned, in degrees counter-clockwise. Auto keeps the slant of the original lettering; "
             "0 sets them straight.")
AUTO = "Auto"  # B and I as the series sheet says, the size that fits, the line spacing of the settings
# the text direction, in a word processor's words ("": Auto, across)
DIRECTION_WORDS = {"": AUTO, "horizontal": "Horizontal", "down": "Rotate all text 90°", "up": "Rotate all text 270°",
                   "stacked": "Stacked"}
DIRECTION_TIP = ("Which way the lines run. Horizontal: across. Rotate all text 90°: turned to read from the top down, "
                 "as an English book's spine. Rotate all text 270°: turned to read from the bottom up. Stacked: "
                 "vertical writing, the letters one below the other in columns from right to left. Auto: across, or "
                 "turned 90° in a tall, narrow bubble where across would be small (Format > Lettering settings...).")
AUTOMATIC_FONT = "(automatic)"  # the font list's first entry: the lettering the series sheet gives the region's kind
# the ink: the text colour and the outline's, each Auto, black, white or a colour of the reader's (`InkChoice`), and
# the outline Auto, on or off; the region's own Auto is its kind's in the series sheet, else the automatic one
INK_WORDS = {"": AUTO, "black": "Black", "white": "White"}
CUSTOM_INK = "Custom..."
CHOOSE_INK = "Choose a colour"
OUTLINE_WORDS = {None: AUTO, True: "With outline", False: "No outline"}
INK_TIPS = {"colour": "The colour of the letters. Auto: as the series dictionary says for this kind of text, else "
                      "black or white to suit the ground.",
            "outline": "A rim round the letters. Auto: as the series dictionary says for this kind of text, else only "
                       "on a drawing or a tone.",
            "outline_colour": "The colour of the rim. Auto: as the series dictionary says for this kind of text, else "
                              "the opposite of the letters."}
# the formatting copied (Ctrl+Shift+C) and pasted (Ctrl+Shift+V) as a word processor's, shared with Format's
# Copy format and Paste format (`formats.FormatClip`)
FORMAT_TIPS = {"copy": "Copy the formatting on this bar (Ctrl+Shift+C), to paste it on another region.",
               "paste": "Put the formatting copied last on this bar (Ctrl+Shift+V); Save keeps it."}
ALIGN_WORDS = {"left": "Left", "center": "Centre", "right": "Right"}
VALIGN_WORDS = {"top": "Top", "middle": "Middle", "bottom": "Bottom"}
LINE_SPACING_STEPS = ("0.8", "0.9", "1.0", "1.1", "1.2", "1.3", "1.4", "1.5", "1.75", "2.0", "2.5", "3.0")
# what the lettering could not do as formatted: the line under the bar ({font}: the family asked for) ...
FIT_LINES = {"no-fit": "The text does not fit at this size: it runs to the edge of the bubble and is cut off there.",
             "font-missing": "The font \"{font}\" is not installed on this computer: the automatic font is used instead.",
             "font-glyphs": "The font \"{font}\" has no letters for this text: the automatic font is used instead."}
# ... and the review list's reasons, with what the checks of an automatic lettering found (`typeset.LETTER_CHECKS`)
FIT_REASONS = {"no-fit": "text does not fit", "font-missing": "font not installed",
               "font-glyphs": "font lacks these letters", "tight": "letters touch the bubble's edge",
               "off-centre": "text set off the bubble's centre", "hyphenated": "a word split with a hyphen",
               "lone-word": "a short word alone on a line", "hourglass": "a line much narrower than those round it",
               "low-contrast": "letters hard to see on their ground"}
FIT_COLOUR = theme.LIGHT["warning"]  # what the lettering could not do as formatted (light: `theme.colour("warning")`)
# the region as the page has it, at the top of the editor: at most this many pixels across and down, enlarged at most so
CROP_ROOM, CROP_ENLARGE = (460, 200), 2.0
# ... and to the left of it the region as TASlation draws it (erased and lettered: `EditBubbleDialog.show_lettered`), at
# the same size, both within the width the rest of the editor takes: this far apart, each in a frame this much wider
# than its picture (px); one above the other for a region so wide that they show larger so (`picture_room`)
PICTURE_GAP, PICTURE_FRAME = 8, 4
LETTERED_TIP = "The region as TASlation draws it."
READING = "Reading the Japanese..."
# the tip of "Read as:", the reading a person may correct (`ReadingField`; `locales.features.corrections`)
READING_TIP = ("What was read here. Correct it where it was misread: Ask again then translates your reading, and so "
               "does this page translated again in this session. Your reading is never saved.")
NOT_READ = {"none": "No Japanese was read in this region.",
            "no-ocr": "The reading model is not loaded yet. Try again in a moment."}
# (see-through mode) the editor's Show original, held: the viewer's original under the region
SHOW_ORIGINAL_TIP = "Hold to see the original under this region."
# the editor's way to the region before (-1) or after (+1) it in reading order, and its key
STEP_WORDS = {-1: "Previous", 1: "Next"}  # named with their keys (`shortcuts.with_keys`: "Previous (Alt+↑)")
STEP_ACTIONS = {-1: "editor_previous", 1: "editor_next"}
STEP_TIPS = {-1: "Go to the region before this one in reading order. What you changed here is saved first.",
             1: "Go to the region after this one in reading order. What you changed here is saved first."}
DISCARD = "Discard your changes to this region?"
# the part of the translation set larger (`TextRegion.large`, `render.emphasis`): larger in the translation's box, set
# on the words selected there or cleared on the bar (`locales.features.size_emphasis`)
LARGER_WORDS = {"set": "Set larger", "clear": "One size"}
LARGER_TIPS = {"set": "Letter the words selected in the translation larger than the rest, as the original letters part "
                      "of this bubble larger. The box shows them larger.",
               "clear": "Letter the whole translation at one size."}
LARGER_SELECT = "Select the words to set larger in the translation first (not all of it)."
LARGER_RATIO = 1.5  # how many times larger a part the person sets is, where the original's lettering gives no ratio
LARGER_SHOWN = 1.4  # how many times larger the box shows it
# the editor on the screen: the room round its content (px), what is kept free of the work area's height besides its
# title bar and border (px), and how tall its middle part, which scrolls on a low screen, is at least (`body_room`)
EDITOR_PAD = 10
EDITOR_MARGIN = 24
BODY_LEAST = 160


def body_room(screen_height: int, others: int, frame: int, margin: int = EDITOR_MARGIN, least: int = BODY_LEAST) -> int:
    """How tall the region editor's middle part (from the region's picture to the translation's box and the
    formatting bar) may be: the height of the screen's work area (*screen_height*) less the window's frame (*frame*:
    its title bar and border), *margin*, and the rest of the editor (*others*: the header, the buttons under the
    middle part and the room round them); *least* at least, however low the screen. What is taller scrolls."""
    return max(int(least), int(screen_height) - int(frame) - int(margin) - int(others))


def top_within(top: int, height: int, area_top: int, area_bottom: int) -> int:
    """Where a window *height* tall whose frame's top is at *top* goes so that its bottom stays on the work area from
    *area_top* to *area_bottom*: moved up as far as needed, never above *area_top*."""
    return max(int(area_top), min(int(top), int(area_bottom) - int(height)))


def kind_words() -> list[str]:
    """The Kind list's entries in the window's language, in the order of `REGION_KINDS`."""
    return [_(REGION_KIND_WORDS.get(k, k)) for k in REGION_KINDS]


def kind_of(word: str) -> str:
    """The code (`REGION_KINDS`) of a Kind list entry; an entry it does not know is taken as a code."""
    return next((k for k in REGION_KINDS if _(REGION_KIND_WORDS.get(k, k)) == word), word)


def review_rows(regions: list[Any]) -> list[tuple[Any, str, str]]:
    """The regions worth a look on a page, in reading order: (region, why, its translation), *why* in the window's
    language (`review.reason_label`; the regions keep the codes). A region made "erase only" is never one."""
    rows: list[tuple[Any, str, str]] = []
    for r in regions:
        if r.status in ("dropped", ERASED):
            continue
        why = [reason_label(f) for f in getattr(r, "flags", [])]
        if r.status not in ("translated", "not-japanese", "ocr-empty"):
            why.append(_("untranslated"))
        if getattr(r, "reader_note", ""):
            why.append(_("note for the reader"))
        why.extend(_(FIT_REASONS[f]) for f in getattr(r, "letter_flags", ()) if f in FIT_REASONS)
        if why:
            rows.append((r, "; ".join(why), r.translated_text))
    return rows


def fit_line(flags: Any, font: str = "") -> str:
    """The editor's line on what the lettering could not do as formatted (*font*: the family asked for); "" for
    nothing."""
    return " ".join(_(for_system(FIT_LINES[f])).format(font=font) for f in flags if f in FIT_LINES)


def fitted_crop(crop: Image.Image, room: tuple[int, int] = CROP_ROOM, enlarge: float = CROP_ENLARGE) -> Image.Image:
    """*crop* (the region as the page has it) at the size the editor shows it: within *room*, a small one enlarged at
    most *enlarge* times. In memory only."""
    w, h = max(1, crop.width), max(1, crop.height)
    scale = min(room[0] / w, room[1] / h, enlarge)
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    return crop if size == crop.size else crop.resize(size, Image.LANCZOS)


def picture_room(size: tuple[int, int], across: int, room: tuple[int, int] = CROP_ROOM, gap: int = PICTURE_GAP,
                 frame: int = PICTURE_FRAME, enlarge: float = CROP_ENLARGE) -> tuple[bool, tuple[int, int]]:
    """How the region editor's two pictures of a region (its crop *size*: width, height) go in *across* pixels, the
    width the rest of the editor takes: (one above the other, the room each is fitted in: `fitted_crop`). Side by side
    each has half of it less the gap and its frame, and *room*'s height; one above the other each has the whole of it
    less its frame and half of *room*'s height less the gap, so that both take no more height than the page's picture
    alone did; neither is given more than *room*'s width. One above the other where they show larger so (a wide
    region)."""
    w, h = max(1, int(size[0])), max(1, int(size[1]))
    side = (max(1, min(room[0], (int(across) - gap) // 2 - frame)), room[1])
    above = (max(1, min(room[0], int(across) - frame)), max(1, (room[1] - gap) // 2))

    def scale(r: tuple[int, int]) -> float:
        return min(r[0] / w, r[1] / h, enlarge)

    return (True, above) if scale(above) > scale(side) else (False, side)


class SelectableLine(tk.Text):
    """A line of text that looks like a label (no border, the dialog's ground, wrapping at *wraplength* pixels, as
    many lines high as its text takes) but can be selected with the mouse and copied with Ctrl+C (Tk's own Text
    bindings); it cannot be edited (disabled: typing, pasting and deleting change nothing) and Tab passes it by. Its
    text is *variable*'s, kept in memory only."""

    def __init__(self, master: tk.Misc, variable: tk.StringVar, wraplength: int = 480):
        font = tkfont.nametofont("TkDefaultFont")
        ground = ttk.Style(master).lookup("TFrame", "background") or str(master.winfo_toplevel().cget("background"))
        super().__init__(master, width=max(10, wraplength // max(1, font.measure("0"))), height=1, wrap="char",
                         font=font, relief="flat", borderwidth=0, highlightthickness=0, padx=0, pady=0,
                         background=ground, takefocus=0, cursor="xterm", exportselection=True)
        self.configure(inactiveselectbackground=self.cget("selectbackground"))
        self.variable = variable
        self._trace = variable.trace_add("write", lambda *_a: self._show())
        self.bind("<Configure>", lambda _e: self._fit())
        self._show()

    def _show(self) -> None:
        self.configure(state="normal")
        self.delete("1.0", "end")
        self.insert("1.0", self.variable.get())
        self.configure(state="disabled")
        self._fit()

    def _fit(self) -> None:
        """As many lines high as the text takes at the width it has."""
        try:
            counted = self.count("1.0", "end-1c", "displaylines")
        except tk.TclError:
            return
        if isinstance(counted, tuple):
            counted = counted[0]
        lines = max(1, int(counted or 0) + 1)
        if int(self.cget("height")) != lines:
            self.configure(height=lines)

    def text(self) -> str:
        return self.get("1.0", "end-1c")

    def destroy(self) -> None:
        try:
            self.variable.trace_remove("write", self._trace)
        except (tk.TclError, ValueError):
            pass
        super().destroy()


class ReadingField(tk.Text):
    """The region editor's reading of the Japanese ("Read as:"), which the person may correct: one line of text
    (Enter adds no line break, pasting drops them; the line wraps at *wraplength* pixels and the field is as many
    lines high as it takes), Tab and Shift+Tab move on as in an entry. In memory only: what it holds goes nowhere
    but to the model asked (Ask again) and to the region (Save)."""

    def __init__(self, master: tk.Misc, value: str = "", wraplength: int = 480):
        font = tkfont.nametofont("TkDefaultFont")
        super().__init__(master, width=max(10, wraplength // max(1, font.measure("0"))), height=1, wrap="char",
                         font=font, relief="solid", borderwidth=1, padx=2, pady=1, undo=True, exportselection=True)
        for key in ("<Return>", "<KP_Enter>"):
            self.bind(key, lambda _e: "break")
        self.bind("<Tab>", lambda _e: self._move(True))
        self.bind("<Shift-Tab>", lambda _e: self._move(False))
        self.bind("<<Paste>>", self._paste)
        self.bind("<Configure>", lambda _e: self._fit())
        self.bind("<<Modified>>", self._modified)
        self.set_text(value)

    def set_text(self, value: str) -> None:
        self.delete("1.0", "end")
        self.insert("1.0", "".join(str(value or "").splitlines()))
        self.edit_reset()  # Ctrl+Z in the field takes back typing, not the reading it was given
        self.edit_modified(False)
        self._fit()

    def text(self) -> str:
        return self.get("1.0", "end-1c")

    def _move(self, forward: bool) -> str:
        """Tab (*forward*) and Shift+Tab: the focus to the next or the previous field, never a tab character."""
        try:
            widget = self.tk_focusNext() if forward else self.tk_focusPrev()
        except tk.TclError:  # (Tk's focus order not to be had: the focus stays)
            widget = None
        if widget is not None:
            widget.focus_set()
        return "break"

    def _paste(self, _event: tk.Event) -> str:
        try:
            pasted = self.clipboard_get()
        except tk.TclError:
            return "break"
        try:
            self.delete("sel.first", "sel.last")
        except tk.TclError:  # nothing selected
            pass
        self.insert("insert", "".join(pasted.splitlines()))
        return "break"

    def _modified(self, _event: tk.Event) -> None:
        if self.edit_modified():
            self.edit_modified(False)
            self._fit()

    def _fit(self) -> None:
        """As many lines high as the text takes at the width it has."""
        try:
            counted = self.count("1.0", "end-1c", "displaylines")
        except tk.TclError:
            return
        if isinstance(counted, tuple):
            counted = counted[0]
        lines = max(1, int(counted or 0) + 1)
        if int(self.cget("height")) != lines:
            self.configure(height=lines)


def _number(text: str) -> float | None:
    try:
        return float(str(text).strip().replace(",", "."))
    except ValueError:
        return None


def choose_colour(parent: tk.Misc, initial: str = "") -> str:
    """The colour the reader picks in the system's colour chooser (`tkinter.colorchooser`: nothing online), as
    "#rrggbb"; "" when they cancel."""
    try:
        _rgb, chosen = colorchooser.askcolor(color=initial or "#000000", parent=parent, title=_(CHOOSE_INK))
    except tk.TclError:
        return ""
    return ink_code(chosen) if isinstance(chosen, str) and chosen.startswith("#") else ""


def ink_word(code: str) -> str:
    """A colour code as its list names it: Auto, Black, White, or Custom... for a colour of the reader's."""
    return _(INK_WORDS[code]) if code in INK_WORDS else _(CUSTOM_INK)


def outline_words() -> list[str]:
    return [_(OUTLINE_WORDS[v]) for v in (None, True, False)]


def outline_of(word: str) -> bool | None:
    """The outline a word of the Outline list sets (Auto: None)."""
    return next((v for v in (True, False) if _(OUTLINE_WORDS[v]) == word), None)


class InkChoice:
    """A colour as a word processor's colour button gives it: a list (Auto, Black, White, Custom...) and, for a
    colour of the reader's, a swatch with its code that opens the colour chooser again (`choose_colour`). Choosing
    Custom... opens it; cancelled, the list shows what it showed before. *on_change* is called for each change the
    reader makes (not for `set`). In memory only."""

    def __init__(self, parent: tk.Misc, code: str = "", on_change: Callable[[], None] | None = None,
                 chooser: Callable[[tk.Misc, str], str] | None = None):
        self.frame = ttk.Frame(parent)
        self.code = ink_code(code)
        self.on_change = on_change
        self.chooser = chooser or choose_colour
        words = [_(INK_WORDS[c]) for c in INK_NAMES] + [_(CUSTOM_INK)]
        self.var = tk.StringVar(self.frame, value=ink_word(self.code))
        self.box = ttk.Combobox(self.frame, textvariable=self.var, values=words, state="readonly")
        fit_combobox(self.box, words, min_chars=6)
        self.box.pack(side="left")
        self.box.bind("<<ComboboxSelected>>", lambda _e: self._picked())
        # (named `theme.SWATCH`: it shows the colour chosen in every theme)
        self.swatch = tk.Label(self.frame, name=theme.SWATCH, width=8, relief="solid", borderwidth=1, cursor="hand2")
        self.swatch.bind("<Button-1>", lambda _e: self.choose())
        self._show()

    def get(self) -> str:
        """The colour code shown ("", "black", "white" or "#rrggbb")."""
        return self.code

    def set(self, code: str) -> None:
        self.code = ink_code(code)
        self._show()

    def _show(self) -> None:
        self.var.set(ink_word(self.code))
        if self.code.startswith("#"):
            light = sum(int(self.code[i:i + 2], 16) * w for i, w in ((1, 0.299), (3, 0.587), (5, 0.114))) >= 128
            # (by name: Tk's black on X11 is "#000000", a label's own text colour, which a change to the dark mode
            # takes for one - `theme.X11_DEFAULTS`; the swatch's stays)
            self.swatch.configure(text=self.code, background=self.code, foreground="black" if light else "white")
            if not self.swatch.winfo_manager():
                self.swatch.pack(side="left", padx=(4, 0))
        elif self.swatch.winfo_manager():
            self.swatch.pack_forget()

    def _picked(self) -> None:
        word = self.var.get()
        if word == _(CUSTOM_INK):
            self.choose()
            return
        code = next((c for c in INK_NAMES if _(INK_WORDS[c]) == word), "")
        if code != self.code:
            self.code = code
            self._show()
            self._changed()
        self.box.selection_clear()

    def choose(self) -> None:
        """The colour chooser, from the colour shown (black for none of the reader's); the editor keeps its grab."""
        top = self.frame.winfo_toplevel()
        try:
            grabbed = top.grab_current() is top
        except (tk.TclError, KeyError):
            grabbed = False
        chosen = ink_code(self.chooser(top, self.code if self.code.startswith("#") else ""))
        try:
            if grabbed and top.winfo_exists():
                top.grab_set()
        except tk.TclError:
            pass
        if chosen and chosen != self.code:
            self.code = chosen
            self._show()
            self._changed()
        else:
            self._show()  # cancelled: the list shows what it showed

    def _changed(self) -> None:
        if self.on_change is not None:
            self.on_change()


class ReviewDialog(tk.Toplevel):
    """Translator mode: the page's regions worth a look; a double-click opens the editor on one. A page with none
    says so in the list's place."""

    def __init__(self, master: tk.Misc, rows: list[tuple[Any, str, str]], on_edit: Callable[[Any], None]):
        super().__init__(master)
        self.title(_("Check translations (page)"))
        self.transient(master)
        self.geometry("780x380")
        self.on_edit = on_edit
        self.rows: list[tuple[Any, str, str]] = []
        frm = ttk.Frame(self, padding=8)
        frm.pack(fill="both", expand=True)
        self.body = ttk.Frame(frm)  # the list, or the line that says there is nothing to look at
        self.body.pack(fill="both", expand=True, pady=(0, 6))
        self.tree = ttk.Treeview(self.body, columns=("why", "text"), show="tree headings", height=12)
        self.tree.heading("#0", text=_("Region"))
        self.tree.heading("why", text=_("Why"))
        self.tree.heading("text", text=_("Translation"))
        self.tree.column("#0", width=70)
        self.tree.column("why", width=250)
        self.tree.column("text", width=430)
        self.tree.bind("<Double-1>", lambda _e: self._edit())
        self.empty = ttk.Label(self.body, text=_("Nothing on this page needs a look."), anchor="center", justify="center")
        btns = ttk.Frame(frm)
        btns.pack(fill="x")
        self.edit_btn = ttk.Button(btns, text=_("Edit..."), command=self._edit)
        self.edit_btn.pack(side="left")
        explain_button(btns, _("Regions flagged for a look, untranslated, or with a note for the reader. Double-click one to edit it.")).pack(
            side="left", padx=(6, 0))
        ttk.Button(btns, text=_("Close"), command=self.destroy).pack(side="right")
        self.hint_var = tk.StringVar(self, value="")  # Edit... with nothing selected says what to do
        ttk.Label(btns, textvariable=self.hint_var).pack(side="left", padx=(8, 0))
        self.fill(rows)
        place_window(self, master)

    def fill(self, rows: list[tuple[Any, str, str]]) -> None:
        self.rows = list(rows)
        self.tree.delete(*self.tree.get_children())
        for i, (r, why, text) in enumerate(self.rows):
            self.tree.insert("", "end", iid=str(i), text=str(r.order + 1), values=(why, text))
        shown, hidden = (self.tree, self.empty) if self.rows else (self.empty, self.tree)
        hidden.pack_forget()
        if not shown.winfo_manager():
            shown.pack(fill="both", expand=True)
        self.edit_btn["state"] = "normal" if self.rows else "disabled"

    def _edit(self) -> None:
        sel = self.tree.selection()
        self.hint_var.set("" if sel else _("Select one in the list first."))
        if sel:
            self.on_edit(self.rows[int(sel[0])][0])


class EditBubbleDialog(tk.Toplevel):
    """Translator mode: who says it, what kind of text it is, whether it continues, a remark, the translation and
    how it is lettered; the model can be asked for one more translation, or for others to pick from. Who says it is
    typed, or picked from the series sheet's names (*speakers*) and then a woman, a man, a genderless being - someone the
    line does not name -, which the region keeps as fixed keys and the field shows in the window's language
    (`taslation.speakers`: `choices`, `shown`, `stored`). The subject the line leaves out is picked from a list
    ((not set), I, we, you familiar or polite, he, she, they: `taslation.subjects`), kept as a fixed key too; Ask again
    asks with the one the list shows (in *on_ask*'s answer as "subject"), and the translator writes it into the line
    it is sent. Compare beside the list asks the model for the line once with each subject (*on_ask*'s mode
    "compare"; the window hands the answers back with the subjects that gave them, `show_answers`' *subjects*) and
    lists the answers under the Subject row, one row per distinct translation labelled with the window's words of its
    subjects (`subjects.grouped`, `subjects.joined`), the row of the subject chosen marked; a click on a row puts its
    translation in the box as Ask again's answer is put there and sets the list to its subject (`subjects.row_subject`),
    nothing saved; the rows go when the reading in "Read as:" changes, and Compare pressed again asks again. The
    header names the bubble by its place on the page (*place*: its number and how many there are)
    and its state. While the model is asked, a line says so and the buttons wait (Cancel closes all the same); the
    line says when the answer came.

    On the screen it stays whole: the header's lines and the buttons under the middle part (`foot`: the line of the
    model, Drop, Ask again, Save, Cancel, Previous and Next, the report) always show, and the middle part (`body`: the
    region's picture, the fields, the translation and the formatting bar) scrolls - the mouse wheel over the editor,
    and a field the keyboard goes to scrolled into sight - where the whole editor would be taller than the work area of
    its monitor (`fit_height`, `body_room`); grown at the screen's bottom (Formatting or Adjust... opened), it moves
    up (`_keep_on_screen`). The formatting bar is never narrower than its widest group (`fitting.FittedBar`): its
    groups flow into rows within the editor's width, and one wider than that widens the editor.

    The formatting bar above the translation (`style`, `set_style`), folded away behind one button unless the region
    has a formatting of its own: bold and italic, each forced on or off or as the
    series sheet says ("Auto"; *faces*: whether the region's automatic lettering is bold, italic), the font family
    (*families*: the installed ones, asked for when the list is first opened; any family name may be typed; with
    *font_memory*, `font_memory.FontMemory`, the starred and recently used families come first, a star beside the
    list stars the one it names, and the family a Save or a step sets is the newest of those used), the
    size (Auto: the largest that fits) and whether the text may be condensed to fit (as the size goes until it is
    clicked: with an automatic size only), the alignment left, centre or right and top, middle or bottom, the line
    spacing (Auto: the setting) and the room between characters, the slant the lines are set at (Auto: the one
    measured on the original lettering), the text direction (Auto: across, or turned in a tall, narrow bubble as
    ``fit_tries`` says, `render.typeset.fitted_frame`; `DIRECTION_WORDS`), the text colour, the
    outline and its colour (`InkChoice`, the system's colour chooser for a colour of the reader's; Auto: as the series
    sheet says for the region's kind, else the automatic ink), for drawn lettering re-lettered how its original is
    erased and the lettering effects (`drawn.DrawnLettering`: Erase, Wider, Narrower, Erase again; Effects, Adjust...
    with one letter of the line moved, turned or sized alone - the letters as the translation's box and the text
    direction have them, counted in capitals with *uppercase*, the setting -, Another variation), Reset formatting,
    and Copy format and Paste format
    (Ctrl+Shift+C, Ctrl+Shift+V; *clip*: what the window copied, `formats.FormatClip`). Enter in the translation
    starts a new line, which the lettering keeps; Ctrl+Enter saves. A moment (`PREVIEW_MS`) after the last change of
    the text or of the formatting, *on_preview*(text, style) is called: the window letters the region again on the
    page behind the editor, and says what could not be done as formatted (`show_fit`). Closing the editor any other
    way than Save (Cancel, Esc, the window's close button, Drop) calls *on_cancel*: the page as it was; Esc and the
    close button ask first when something was changed (`changed`, `close_asked`).

    At the top, *crop* (the region as the page has it, a picture in memory) - with *lettered* to the left of it (the
    region as TASlation draws it: the page's lettering there, cut out the same way, a picture in memory; one above the
    other for a wide region, `picture_room`), which the window replaces with the region as each preview draws it
    (`show_lettered`); without *lettered* the page's picture alone, as large as before - and the Japanese read there
    ("Read as:", a field the person may correct a misreading in: `ReadingField`; Ask again hands the model the reading
    as it stands there, in *on_ask*'s answer as "source", and Save hands it on as the data's "source": memory only,
    never stored);
    where there is none (a page shown from the cache, which keeps no Japanese), "Read the Japanese" asks *on_read*
    (called with `show_reading`, which it calls once the reading is done; False: it cannot read now) and Ask again reads
    it first; once a reading came to nothing, the field is there to type it in. Previous and Next (Alt+Up, Alt+Down, or the keys the reader gave `shortcuts`' editor_previous and
    editor_next, bound with Copy format and Paste format's: `shortcuts.bind_on`; the first and the last region of
    *place* have no way on) hand *on_step*(-1 or 1, what is to be saved or None when nothing changed, the editor's
    place on the screen) the way to
    the region before or after this one; the editor closes without *on_cancel* (the window ends its preview). *at*:
    where the editor opens on the screen (the place the one before it had, or a function of its width and height that
    gives it), else over *master*. *on_original*: Show original under the picture, held, calls it with True (the
    window shows the original under the region) and let go with False. *on_report*: Copy a report of this region,
    with the box With this region's text (unchecked when the editor opens) beside it, calls it with whether that box
    is checked (the window puts the report on the clipboard: `ui.report`), and the button says Copied. *note*: a line the
    window has to say once (the spellcheck that cannot run), under the header. *came_from*: a quiet line under it on
    where the line came from (`pack_dialogs.origin_line`: a line of an imported file; "" none). *hint_support*: how
    far the translation model in use follows the hint for the model (`translate.base.hint_support`); when only
    sometimes, a line under the hint says so (`HINT_SOMETIMES`); for a model that follows it, nothing is said.

    The part of the translation set larger (`TextRegion.large`: where the original lettering set a part of the
    bubble larger, found in the translation, or set here) shows larger in the translation's box and follows the
    edits there; an edit that touches it drops it (`locate_large.follow`). On the bar, Set larger sets it on the words
    selected in the box (at the original's ratio where it was measured, else `LARGER_RATIO`) and One size clears it;
    the preview, Save ("large": a range of the saved text and its ratio, or None) and Ask again's answers (their parts
    found by the window) take it. With *sizes* False (the setting ``size_emphasis`` off) the box shows it no larger
    and the bar has neither button."""

    def __init__(self, master: tk.Misc, region: Any, speakers: list[str], on_save: Callable[[dict[str, Any]], None],
                 on_drop: Callable[[], None], on_ask: Callable[[str, dict[str, str]], bool] | None = None,
                 place: tuple[int, int] | None = None,
                 on_preview: Callable[[str, RegionStyle], None] | None = None,
                 on_cancel: Callable[[], None] | None = None,
                 families: Callable[[], list[str]] | None = None, faces: tuple[bool, bool] = (False, False),
                 crop: Image.Image | None = None,
                 on_read: Callable[[Callable[[str, str], None]], bool] | None = None,
                 on_step: Callable[[int, dict[str, Any] | None, tuple[int, int]], None] | None = None,
                 at: Any = None, note: str = "", clip: Any = None, font_memory: Any = None,
                 hint_support: str = "follows", sizes: bool = True,
                 on_original: Callable[[bool], None] | None = None,
                 on_report: Callable[[bool], Any] | None = None, came_from: str = "", uppercase: bool = False,
                 lettered: Image.Image | None = None):
        super().__init__(master)
        self.on_original = on_original
        self.on_report = on_report
        self._uppercase = bool(uppercase)  # the setting that letters Latin, Greek and Cyrillic in capitals
        self.title(_("Region editor"))
        self.transient(master)
        self.region = region
        self._sizes = bool(sizes)  # the part set larger shown, and Set larger and One size on the bar
        # the text in the box as the part set larger last followed it, and that part (a range of it and a ratio)
        self._raw = str(getattr(region, "translated_text", "") or "")
        self._large = checked(self._raw, getattr(region, "large", None))
        mix = getattr(region, "size_mix", None)
        self._ratio = self._large[2] if self._large is not None else float(getattr(mix, "ratio", 0.0) or LARGER_RATIO)
        self.clip = clip  # what the window copied (`formats.FormatClip`: its `style`); None: no Copy and Paste format
        self.on_ask, self.on_save, self.on_preview, self.on_cancel = on_ask, on_save, on_preview, on_cancel
        self.on_read, self.on_step = on_read, on_step
        self.families = families
        self.font_memory = font_memory  # the starred and recent families (`font_memory.FontMemory`), or None
        self._family_names: list[str] = []  # the installed families, once looked up
        # the reading the model is asked to translate ("source"), and what went wrong meanwhile ("error", filled by the
        # worker)
        self.answer: dict[str, str] = {}
        self._answer_text: str | None = None  # the model's last answer put in the box (Save: its line as it came)
        self._flash_job: str | None = None
        self._preview_job: str | None = None
        self._saved = self._closed = False
        self._handed = False  # gone to the region before or after it: the window ends the preview
        self._ready = False  # the controls are set: their changes are the reader's
        self._reading = False  # the Japanese is being read
        self._drawing = False  # the running bar is the region's drawing's (`show_drawing`)
        self._ask_after: str | None = None  # Ask again pressed with no Japanese yet: asked once it is read
        self._asking: str | None = None  # the question the model is asked now ("again", "compare"; `set_asking`)
        # Compare's rows: (their subjects' keys, the translation, its part to set larger or None), the reading they
        # were asked for, and each row's button (`_show_compared`)
        self._compared: list[tuple[tuple[str, ...], str, Any]] = []
        self._compared_source = ""
        self._compare_radios: list[ttk.Radiobutton] = []
        self._auto_size = int(getattr(region, "font_size", 0) or 0)  # the size the automatic lettering has now
        self._auto_slant = float(getattr(region, "angle", 0.0) or 0.0)  # the slant measured on its lettering
        number, total = place if place is not None else (region.order + 1, region.order + 1)
        self._place = (number, total)
        self._screen: tuple[int, int] | None = None  # the work area's height and the window frame's (`fit_height`)
        self._keep_job: str | None = None
        self._height = 0  # the editor's height when last laid out (`_grown`)
        frm = self._outer = ttk.Frame(self, padding=EDITOR_PAD)
        frm.pack(fill="both", expand=True)
        # the header's lines; under them the part that scrolls on a low screen (`body`, `fit_height`); the buttons
        # below it, always shown (`foot`)
        ttk.Label(frm, text=_("Bubble {n} of {total} · {state}").format(
            n=number, total=total, state=status_word(region.status))).pack(anchor="w")
        self.note_label: ttk.Label | None = None
        if note:
            self.note_label = ttk.Label(frm, text=note, foreground=theme.colour("hint"), justify="left", wraplength=480)
            self.note_label.pack(anchor="w", fill="x", pady=(2, 0))
            self.note_label.bind("<Configure>", lambda e: wrap_label(self.note_label, e.width))
        self.origin_label: ttk.Label | None = None  # where the line came from (`pack_dialogs.origin_line`)
        if came_from:
            self.origin_label = ttk.Label(frm, text=came_from, foreground=theme.colour("hint"), justify="left",
                                          wraplength=480)
            self.origin_label.pack(anchor="w", fill="x", pady=(2, 0))
            self.origin_label.bind("<Configure>", lambda e: wrap_label(self.origin_label, e.width))
        self.body = ScrolledPage(frm, stretch=True)  # (made larger by hand: the translation's box takes the room)
        frm = self.content = ttk.Frame(self.body.canvas)
        self._build_original(frm, crop, lettered)
        grid = ttk.Frame(frm)
        grid.pack(fill="x", pady=(8, 0))
        label = ttk.Label(grid, text=_("Speaker:"))
        label.grid(row=0, column=0, sticky="w")
        # the sheet's names, then a woman, a man, a genderless being (`speakers.choices`): the window's words for the keys
        # a region keeps (`speakers.stored`, in `_data`), so that the field shows a key in the window's language
        self._speakers = [str(n) for n in speakers]
        self.speaker_var = tk.StringVar(value=shown_speaker(region.speaker))
        listed = speaker_choices(self._speakers)
        speaker_box = ttk.Combobox(grid, textvariable=self.speaker_var, values=listed)
        fit_combobox(speaker_box, [*listed, shown_speaker(region.speaker)], min_chars=24, max_chars=40)
        self.speaker_box = speaker_box
        speaker_box.grid(row=0, column=1, sticky="w", padx=(4, 12))
        tip(_("Who says this line. It helps the translation keep their way of speaking."), label, speaker_box)
        label = ttk.Label(grid, text=_("Kind:"))
        label.grid(row=0, column=2, sticky="w")
        words = kind_words()
        self.kind_var = tk.StringVar(value=_(REGION_KIND_WORDS.get(region.tag, region.tag)))
        self.kind_box = ttk.Combobox(grid, textvariable=self.kind_var, values=words, state="readonly")
        fit_combobox(self.kind_box, words, min_chars=8)
        self.kind_box.grid(row=0, column=3, sticky="w", padx=(4, 0))
        tip(_("What sort of text this is; the lettering follows it.") + " " + _(SFX_TIP) + " " + _(ERASE_ONLY_TIP),
            label, self.kind_box)
        self.kind_box.bind("<<ComboboxSelected>>", lambda _e: self._changed())  # (erase only: the page shows it)
        # the subject the line leaves out (`taslation.subjects`): none, I, we, you (familiar), you (polite), he, she,
        # they in the window's words, the region keeping a fixed key (`_data`); Ask again asks with the one it shows,
        # Save stores it
        label = ttk.Label(grid, text=_(SUBJECT_LABEL))
        label.grid(row=1, column=0, sticky="w", pady=(6, 0))
        words = subject_choices()
        self.subject_var = tk.StringVar(value=shown_subject(getattr(region, "subject", "")))
        self.subject_box = ttk.Combobox(grid, textvariable=self.subject_var, values=words, state="readonly")
        fit_combobox(self.subject_box, words, min_chars=8)
        self.subject_box.grid(row=1, column=1, sticky="w", padx=(4, 12), pady=(6, 0))
        tip(_(SUBJECT_TIP), label, self.subject_box)
        self.subject_box.bind("<<ComboboxSelected>>", lambda _e: self._mark_compared(), add="+")
        # Compare beside it, where Ask again is (a region with no Japanese yet has it read first), and its rows under
        # the Subject row while there are some (`_show_compared`)
        self.compare_btn: ttk.Button | None = None
        if on_ask is not None and (region.source_text or on_read is not None):
            self.compare_btn = ttk.Button(grid, text=_(COMPARE_WORD), command=lambda: self._ask("compare"))
            self.compare_btn.grid(row=1, column=2, columnspan=2, sticky="w", pady=(6, 0))
            tip(_(COMPARE_TIP), self.compare_btn)
        self.compare_var = tk.StringVar(self, value=NO_ROW)  # the row marked: the subject chosen's
        self.compare_frame = ttk.Frame(grid)
        self.compare_frame.columnconfigure(2, weight=1)
        # how the original lettering is taken off: its controls (`drawn.DrawnLettering`, made with the formatting bar)
        # on a bar of their own in the Erase row, no part of the formatting, and under them the line that says how it
        # was taken off this time (`show_erased`: not a control, always there, one line)
        self.erase_label_box = ttk.Frame(grid)
        self.erase_label_box.grid(row=3, column=0, sticky="nw", pady=(6, 0))
        self.erase_bar = FittedBar(grid, padding=(0, 0), gap=(6, 4))
        self.erase_bar.grid(row=3, column=1, columnspan=3, sticky="we", padx=(4, 0), pady=(6, 0))
        self.erased_var = tk.StringVar(self, value="")
        self.erased_label = ttk.Label(grid, textvariable=self.erased_var, foreground=theme.colour("hint"))
        self.erased_label.grid(row=4, column=1, columnspan=3, sticky="w", padx=(4, 0), pady=(2, 0))
        self.cont_var = tk.BooleanVar(value=bool(region.continues))
        ttk.Checkbutton(grid, text=_("Sentence continues in the next bubble"), variable=self.cont_var).grid(
            row=5, column=0, columnspan=4, sticky="w", pady=(6, 0))
        ttk.Label(grid, text=_("Hint for the model (a pun, who is addressed):")).grid(row=6, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.note_var = tk.StringVar(value=region.remark)
        ttk.Entry(grid, textvariable=self.note_var, width=64).grid(row=7, column=0, columnspan=4, sticky="we")
        self.hint_line: ttk.Label | None = None  # said when the translation model in use follows a hint sometimes
        if hint_support == "sometimes":
            self.hint_line = ttk.Label(grid, text=_(HINT_SOMETIMES), foreground=theme.colour("hint"), justify="left",
                                       wraplength=480)
            self.hint_line.grid(row=8, column=0, columnspan=4, sticky="we")
            self.hint_line.bind("<Configure>", lambda e: wrap_label(self.hint_line, e.width))
        ttk.Label(grid, text=_("Note to the reader (a pun, a reference the translation cannot carry):")).grid(
            row=9, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.reader_var = tk.StringVar(value=getattr(region, "reader_note", ""))
        ttk.Entry(grid, textvariable=self.reader_var, width=64).grid(row=10, column=0, columnspan=4, sticky="we")
        # (a reading changed in "Read as:" is not the one Compare's rows answer: they go, `_reading_changed`)
        self.source_field.bind("<<Modified>>", lambda _e: self._reading_changed(), add="+")
        ttk.Label(frm, text=_("Translation (what is drawn in the region):")).pack(anchor="w", pady=(8, 0))
        style = getattr(region, "style", None) or RegionStyle()
        # the reader's pixel sizes as this page shows them (`RegionStyle.at_height`: set on a page of another height,
        # brought to this one's, `TextRegion.page_height`), and what the bar keeps with them (`style`)
        self._page_height = int(getattr(region, "page_height", 0) or 0) or style.page_height
        style = style.at_height(self._page_height)
        self._build_bar(frm, style, faces)
        self.drawn.erase_label.pack(anchor="nw")  # (level with its list once both are laid out: `_align_erase_label`)
        self.show_erased()
        self.fit_var = tk.StringVar(value="")  # what the lettering could not do as formatted
        self.fit_label = ttk.Label(frm, textvariable=self.fit_var, foreground=theme.colour("warning"), justify="left", wraplength=480)
        self.fit_label.pack(anchor="w", fill="x")
        self.fit_label.bind("<Configure>", lambda e: wrap_label(self.fit_label, e.width))
        self.show_fit(getattr(region, "letter_flags", ()))
        self.text = tk.Text(frm, width=62, height=5, wrap="word", font="TkDefaultFont", undo=True)
        self.text.pack(fill="both", expand=True)
        self.text.insert("1.0", region.translated_text)
        self.text.edit_reset()  # Ctrl+Z in the box takes back typing, not the text it opened with
        self.text.edit_modified(False)
        shown = tkfont.nametofont("TkDefaultFont")
        self._large_font = shown.copy()  # the part set larger, in the box
        self._large_font.configure(size=round(int(shown.actual("size")) * LARGER_SHOWN))
        self.text.tag_configure("large", font=self._large_font)
        self._show_large()
        self.text.bind("<<Modified>>", self._text_changed)
        self.text.bind("<Control-Return>", lambda _e: (self._save(), "break")[1])
        ttk.Label(frm, text=_("Enter starts a new line; Ctrl+Enter saves."), foreground=theme.colour("hint")).pack(anchor="w")
        self.body.hold(frm)
        frm = self.foot = ttk.Frame(self._outer)
        self.foot.pack(side="bottom", fill="x")  # (packed before the middle: a window made lower keeps the buttons)
        self.body.pack(fill="both", expand=True)
        line = ttk.Frame(frm)  # while the model is asked: a running bar and a line; then what came
        line.pack(fill="x", pady=(6, 0))
        self.busy_bar = ttk.Progressbar(line, mode="indeterminate", length=80)
        self.busy_var = tk.StringVar(value="")
        self.busy_label = ttk.Label(line, textvariable=self.busy_var, wraplength=240, justify="left")
        self.busy_label.pack(side="left", fill="x", expand=True)
        # the line wraps at the width the editor has, never widening it
        self.busy_label.bind("<Configure>", lambda e: wrap_label(self.busy_label, e.width))
        btns = ttk.Frame(frm)
        btns.pack(fill="x", pady=(8, 0))
        self.drop_btn = ttk.Button(btns, text=_("Drop this region"), command=lambda: (self.destroy(), on_drop()))
        self.drop_btn.pack(side="left")
        tip(_("Take this box off the page: the book shows as it is here. Edit > Undo brings it back."), self.drop_btn)
        self.ask_btns: list[ttk.Button] = []
        if on_ask is not None and (region.source_text or on_read is not None):  # (with no Japanese: read first)
            for text, mode, explanation in ((_("Ask again"), "again", _("Ask the model for this line once more.")),):
                button = ttk.Button(btns, text=text, command=lambda m=mode: self._ask(m))
                button.pack(side="left", padx=(6, 0))
                tip(explanation, button)
                self.ask_btns.append(button)
        ttk.Button(btns, text=_("Cancel"), command=self.destroy).pack(side="right")
        self.save_btn = ttk.Button(btns, text=_("Save"), command=self._save)
        self.save_btn.pack(side="right", padx=(0, 6))
        self.step_btns: dict[int, ttk.Button] = {}
        if on_step is not None:  # the region before and after this one, in reading order
            steps = ttk.Frame(frm)
            steps.pack(fill="x", pady=(6, 0))
            for delta in (-1, 1):
                button = ttk.Button(steps, text=shortcuts.with_keys(STEP_WORDS[delta], STEP_ACTIONS[delta]),
                                    command=lambda d=delta: self.step(d))
                button.pack(side="left", padx=(6 if delta > 0 else 0, 0))
                tip(_(STEP_TIPS[delta]), button)
                self.step_btns[delta] = button
            self._sync_steps()
        self.report_btn: ttk.Button | None = None
        self.report_text_var = tk.BooleanVar(self, value=False)  # (the region's text in the report: unchecked first)
        if on_report is not None:  # a report of this region for the person to paste (`ui.report`), the clipboard alone
            from ..report import COPY_REGION, REPORT_TIP, WITH_TEXT, WITH_TEXT_TIP

            row = ttk.Frame(frm)
            row.pack(fill="x", pady=(6, 0))
            self.report_btn = ttk.Button(row, text=_(COPY_REGION), command=self._report)
            self.report_btn.pack(side="left")
            tip(_(REPORT_TIP), self.report_btn)
            box = ttk.Checkbutton(row, text=_(WITH_TEXT), variable=self.report_text_var)
            box.pack(side="left", padx=(8, 0))
            tip(_(WITH_TEXT_TIP), box)
        self.bind("<Escape>", lambda _e: self.close_asked())
        self.protocol("WM_DELETE_WINDOW", self.close_asked)
        self.bind("<Control-Return>", lambda _e: self._save())
        # the middle part on a low screen: the wheel scrolls it, a field the keyboard goes to is scrolled into sight,
        # and the editor grown at the screen's bottom moves up (`fit_height`, `_keep_on_screen`)
        self.bind("<MouseWheel>", lambda e: wheel_scrolls(self.body, e), add="+")
        self.bind("<FocusIn>", self._focus_shown, add="+")
        self.bind("<Configure>", self._grown, add="+")
        for part in (self.note_label, self.origin_label, self.foot):  # (the lines that wrap, the buttons' rows)
            if part is not None:
                part.bind("<Configure>", lambda _e: self._fit_body(), add="+")
        # Previous and Next, and Copy format and Paste format on their keys, as the keymap has them (`shortcuts`; the
        # steps on the translation's box too, ahead of its own arrow keys; the formats' anywhere but where a box edits
        # with the key)
        keymap = shortcuts.current()
        steps = {"editor_previous": lambda e: self._step_key(e, -1), "editor_next": lambda e: self._step_key(e, 1)}
        shortcuts.bind_on((self, self.text), keymap, steps)
        if clip is not None:
            shortcuts.bind_dialog(self, keymap, {"copy_format": self.copy_format, "paste_format": self.paste_format})
        self._ready = True
        self._initial = self._data()  # what `changed` compares with
        self.text.focus_set()
        self._lay_bar()
        self._lay_pictures()  # (in the width the rest takes, the bar laid out)
        self.fit_height()
        if callable(at):  # (its place from its size: beside a region over the viewer, see-through mode)
            self.update_idletasks()
            at = at(self.winfo_reqwidth(), self.winfo_reqheight())
        if at is not None:
            self.geometry(f"+{int(at[0])}+{int(at[1])}")
        else:
            place_window(self, master)
        self.grab_set()

    # ------------------------------------------------------------------ the editor on the screen
    def _lay_bar(self) -> None:
        """The formatting bar's groups laid out for the width the editor has (its content's, before it is on the
        screen); twice, as the bar asks for its widest group and the content may widen with it (`FittedBar`). The
        Erase row's bar likewise, in the width its columns leave."""
        for _round in range(2):
            try:
                self.update_idletasks()
                self._align_erase_label()
                self.bar.relayout(max(self.bar.winfo_width(), self.content.winfo_reqwidth()))
                room = self.content.winfo_reqwidth() - self.erase_label_box.winfo_reqwidth() - 4
                self.erase_bar.relayout(max(self.erase_bar.winfo_width(), room))
            except tk.TclError:
                return

    def _align_erase_label(self) -> None:
        """The Erase row's label level with its list's text (the list is taller than a label): moved down by half
        the difference, at the top of its cell where the row's bar takes two rows."""
        try:
            gap = max(0, (self.drawn.erase_box.winfo_reqheight() - self.drawn.erase_label.winfo_reqheight()) // 2)
        except tk.TclError:
            return
        self.drawn.erase_label.pack(anchor="nw", pady=(gap, 0))

    def show_erased(self) -> None:
        """The line under the Erase row: how the region's original lettering is taken off (`drawn_lettering.erased_by`)
        - the person's own choice where the row has one, else the way the automatic erase went the last time the
        region was erased (`render.route.way_of`: the page's erase, a preview's, or the pass's after the page; a page
        from the cache is erased anew as it is shown). Called at each preview (`show_fit`) and at each change."""
        way = erase_route.way_of(self.region)
        self.erased_var.set(_(ERASED_BY).format(way=_(erased_by(self.drawn.erase, way))))

    def fit_height(self, height: int | None = None) -> int:
        """The editor kept within the screen's height: its middle part (`body`, from the region's picture to the
        formatting bar) as tall as `body_room` leaves for it on the work area of the monitor it goes on - or on a
        screen *height* tall, as a test tells it -, the rest scrolled (`ScrolledPage`), so that the header and the
        buttons under it, Save and Cancel, always show. Kept for every later change of its content. The middle part's
        greatest height."""
        try:
            centre = None
            if height is None:  # (the monitor `place_window` puts it on: under the window, or where it says)
                master = self.master
                says = master is not None and callable(getattr(master.winfo_toplevel(), "dialog_centre", None))
                parent = master if master is not None and (master.winfo_viewable() or says) else None
                (_left, top, _right, bottom), centre = dialog_area(self, parent)
                height = bottom - top
            border, caption = frame_extents(centre)
        except (tk.TclError, TypeError, ValueError):
            return 0
        self._screen = (int(height), int(caption) + int(border))
        try:
            self.update_idletasks()
        except tk.TclError:
            return 0
        return self._fit_body()

    def _fit_body(self) -> int:
        """The middle part's limit for the screen `fit_height` was given, from the height of the rest of the editor
        (the header's lines, the buttons' rows, the room round them) as it is now."""
        if self._screen is None:
            return 0
        try:
            others = self._outer.winfo_reqheight() - self.body.winfo_reqheight()
        except tk.TclError:
            return 0
        limit = body_room(self._screen[0], others, self._screen[1])
        if limit != self.body.limit:
            self.body.limit = limit
            self.body.fit()
        return limit

    def _focus_shown(self, event: tk.Event) -> None:
        """A field of the middle part the keyboard goes to is scrolled into sight."""
        if self.body.holds(event.widget):
            self.body.show(event.widget)

    def _grown(self, event: tk.Event) -> None:
        """The editor laid out again: grown taller (Formatting or Adjust... opened, the reading shown; first on the
        screen), it is kept on the screen; moved by the person, or made lower, it is left where it is put."""
        if event.widget is not self:
            return
        grown = int(event.height) > self._height
        self._height = int(event.height)
        if grown:
            self._keep_later()

    def _keep_later(self) -> None:
        if self._keep_job is None and not self._closed:
            try:
                self._keep_job = self.after_idle(self._keep_on_screen)
            except tk.TclError:
                pass

    def _keep_on_screen(self) -> None:
        """The editor grown at the bottom of the screen (Formatting or Adjust... opened, the reading shown, or opened
        where an editor of another size was) moved up so that the whole of it, Save and Cancel too, stays on the work
        area there (`top_within`); left where it is otherwise, and while it is not on the screen."""
        self._keep_job = None
        try:
            if self._closed or self.state() != "normal":
                return
            rect = frame_rect(self)
            if rect is None:
                return
            area = work_area(self, (rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2)
            top = top_within(rect[1], rect[3] - rect[1], area[1], area[3])
            if top != rect[1]:
                self.geometry(f"+{rect[0]}+{top}")
        except tk.TclError:
            pass

    def _report(self) -> None:
        """Copy a report of this region: *on_report* (with the region's text only while With this region's text is
        checked) puts it on the clipboard; the button then says Copied."""
        if self.on_report is None:
            return
        self.on_report(bool(self.report_text_var.get()))
        try:
            if self.report_btn is not None:
                self.report_btn.configure(text=_("Copied"))
        except tk.TclError:  # (the editor closed meanwhile)
            pass

    # ------------------------------------------------------------------ the region as the page has it
    def _build_original(self, parent: tk.Misc, crop: Image.Image | None, lettered: Image.Image | None = None) -> None:
        """The region's pictures - as TASlation draws it (*lettered*) to the left of the page's (*crop*), laid out once
        the rest of the editor is (`_lay_pictures`); the page's alone at once, fitted as it always was
        (`fitted_crop`) -, the Japanese read there ("Read as:") and, while there is none and it can be read, "Read the
        Japanese"."""
        box = ttk.Frame(parent)
        box.pack(anchor="w", fill="x", pady=(4, 0))
        self._crop_photo: ImageTk.PhotoImage | None = None
        self._lettered_photo: ImageTk.PhotoImage | None = None
        self.crop_label: ttk.Label | None = None
        self.lettered_label: ttk.Label | None = None
        self.pictures = ttk.Frame(box)  # (the two side by side, or one above the other)
        self.pictures.pack(anchor="w")
        whole = lambda p: p is not None and p.width > 1 and p.height > 1  # noqa: E731
        self._crop = crop.convert("RGB") if whole(crop) else None
        self._lettered = lettered.convert("RGB") if whole(lettered) and self._crop is not None else None
        self._across: int | None = None  # the width the rest of the editor takes (`_lay_pictures`)
        self._picture_size: tuple[int, int] | None = None  # the size both are shown at, once both are laid out
        self.stacked = False  # one above the other
        if self._crop is not None:
            self.crop_label = ttk.Label(self.pictures, relief="solid", borderwidth=1)
            tip(_("The region as it is on the page."), self.crop_label)
            if self._lettered is None:  # (alone: as large as it always was)
                self._crop_photo = ImageTk.PhotoImage(fitted_crop(self._crop), master=self)
                self.crop_label.configure(image=self._crop_photo)
                self.crop_label.grid(row=0, column=0, sticky="nw")
        self.original_btn: ttk.Button | None = None
        if self.on_original is not None:  # held, the page shows the original under the region (see-through mode)
            self.original_btn = ttk.Button(box, text=_("Show original"))
            self.original_btn.pack(anchor="w", pady=(4, 0))
            self.original_btn.bind("<ButtonPress-1>", lambda _e: self._show_original(True))
            self.original_btn.bind("<ButtonRelease-1>", lambda _e: self._show_original(False))
            self.original_btn.bind("<Leave>", lambda _e: self._show_original(False))
            tip(_(SHOW_ORIGINAL_TIP), self.original_btn)
        # "Read as:" and the reading, which the person may correct (`ReadingField`); in memory only
        self.source_label = ttk.Frame(box)
        ttk.Label(self.source_label, text=_("Read as: ").strip()).pack(side="left", anchor="n", padx=(0, 4))
        self.source_field = ReadingField(self.source_label, self._region_reading(), wraplength=440)
        self.source_field.pack(side="left", fill="x", expand=True)
        self.source_field.bind("<Control-Return>", lambda _e: (self._save(), "break")[1])
        tip(_(READING_TIP), self.source_field)
        # where the OCR read nothing it may be typed in: the field is there once a reading was tried
        self._tried = getattr(self.region, "status", "") == "ocr-empty"
        self.read_btn = ttk.Button(box, text=_("Read the Japanese"), command=self.read)
        tip(_("Read the Japanese of this region from the page again, to see it here and to ask the model again. Nothing of it is kept."),
            self.read_btn)
        self._show_source()

    def show_drawing(self, on: bool) -> None:
        """The region as TASlation draws it is still being made, a while after the change (*on*; an erase made at the
        page's own resolution on the processor takes seconds: `artwork.asked_in_editor`): the running bar the reading
        and the model's question run, alone, no words; off once it is there. Nothing while the reading or the question
        has the bar (theirs to stop), nor in an editor closed."""
        if self._closed:
            return
        try:
            if self._reading or str(self.save_btn["state"]) == "disabled":
                return
            if on:
                if not self.busy_bar.winfo_manager():
                    self.busy_bar.pack(side="left", padx=(0, 8), before=self.busy_label)
                    self.busy_bar.start(15)
                self._drawing = True
            elif self._drawing:
                self._drawing = False
                self.busy_bar.stop()
                self.busy_bar.pack_forget()
        except tk.TclError:  # (closed meanwhile)
            pass

    def show_lettered(self, picture: Image.Image | None) -> None:
        """The region as TASlation draws it now (the window's cut of the page's preview: `translator.editor_crop`),
        shown to the left of the page's picture - above it for a wide region - at the same size (`_lay_pictures`).
        Nothing changes for None or a picture of nothing, nor in an editor closed or without the page's picture."""
        if self._closed or self._crop is None or picture is None or picture.width < 2 or picture.height < 2:
            return
        self._lettered = picture.convert("RGB")
        try:
            self._lay_pictures()
        except tk.TclError:  # (closed meanwhile)
            pass

    def _lay_pictures(self) -> None:
        """Both pictures at the top, fitted alike in the room `picture_room` gives them in the width the rest of the
        editor takes (measured once, with neither shown: the editor never grows wider for them), side by side - as
        TASlation draws the region on the left - or one above the other, that one on top; the page's alone when there
        is nothing drawn to show (as `_build_original` laid it out)."""
        crop, lettered, label = self._crop, self._lettered, self.crop_label
        if crop is None or lettered is None or label is None:
            return
        if self._picture_size is None:  # (first: the room, the layout and the page's picture at its size)
            probe = ImageTk.PhotoImage(Image.new("RGB", (1, 1)), master=self)
            label.configure(image=probe)  # (what the label's frame takes round a picture, as the theme draws it)
            self.update_idletasks()
            if self._across is None:
                self._across = self._width_besides_pictures()
            frame = max(PICTURE_FRAME, int(label.winfo_reqwidth()) - 1)
            self.stacked, room = picture_room(crop.size, self._across, frame=frame)
            shown = fitted_crop(crop, room)
            self._picture_size = shown.size
            self._crop_photo = ImageTk.PhotoImage(shown, master=self)
            label.configure(image=self._crop_photo)
            self.lettered_label = ttk.Label(self.pictures, relief="solid", borderwidth=1)
            tip(_(LETTERED_TIP), self.lettered_label)
            if self.stacked:  # (the region as drawn on top)
                self.lettered_label.grid(row=0, column=0, sticky="nw", pady=(0, PICTURE_GAP))
                label.grid(row=1, column=0, sticky="nw")
            else:  # (the region as drawn on the left)
                self.lettered_label.grid(row=0, column=0, sticky="nw", padx=(0, PICTURE_GAP))
                label.grid(row=0, column=1, sticky="nw")
        size = self._picture_size
        shown = lettered if lettered.size == size else lettered.resize(size, Image.LANCZOS)
        self._lettered_photo = ImageTk.PhotoImage(shown, master=self)
        if self.lettered_label is not None:
            self.lettered_label.configure(image=self._lettered_photo)

    def _width_besides_pictures(self) -> int:
        """The width the editor's content asks for but for the pictures: its widest row, and the widest of the rows
        that share the pictures' part (the reading, Show original), with what they are packed apart by."""
        box = self.pictures.master
        rows = [w for w in self.content.pack_slaves() if w is not box]
        rows += [w for w in box.pack_slaves() if w is not self.pictures]
        widths = [0]
        for w in rows:
            pads = [int(float(p)) for p in re.findall(r"\d+(?:\.\d+)?", str(w.pack_info().get("padx", 0)))]
            widths.append(int(w.winfo_reqwidth()) + (pads[0] + pads[-1] if pads else 0))  # (one: both sides)
        return max(widths)

    def _show_original(self, shown: bool) -> None:
        """Show original held (*shown*) or let go: the window shows the original under the region, or its lettering
        again."""
        if self.on_original is None or getattr(self, "_original_shown", False) == shown:
            return
        self._original_shown = shown
        try:
            self.on_original(shown)
        except tk.TclError:
            pass

    def _region_reading(self) -> str:
        return str(getattr(self.region, "source_text", "") or "")

    def _source(self) -> str:
        """The reading the editor holds: the region's, as the person may have corrected it (`clean_reading`)."""
        return clean_reading(self.source_field.text())

    def _show_source(self) -> None:
        """"Read as:" with the region's Japanese (to correct), or "Read the Japanese" while it has none (when it can be
        read), and the field to type it in once a reading came to nothing."""
        text = self._source()
        if text or self._tried:
            if not self.source_label.winfo_manager():
                self.source_label.pack(anchor="w", fill="x", pady=(4, 0), before=self.read_btn
                                       if self.read_btn.winfo_manager() else None)
        else:
            self.source_label.pack_forget()
        if text:
            self.read_btn.pack_forget()
        elif self.on_read is not None and not self.read_btn.winfo_manager():
            self.read_btn.pack(anchor="w", pady=(4, 0))

    def read(self) -> None:
        """Read the Japanese (the button, and Ask again with none yet): the window reads it in its worker and hands
        it back (`show_reading`); the buttons wait meanwhile."""
        if self._closed or self._reading or self.on_read is None:
            return
        self._reading = True
        self.busy_var.set(_(READING))
        if not self.busy_bar.winfo_manager():
            self.busy_bar.pack(side="left", padx=(0, 8), before=self.busy_label)
        self.busy_bar.start(15)
        self._set_buttons("disabled")
        if self.on_read(self.show_reading) is False:  # it cannot be read now
            self.show_reading("", "no-ocr")

    def show_reading(self, text: str, error: str = "") -> None:
        """The Japanese read (*text*; the window has given it to the region too), or nothing and why (*error*: a key
        of `NOT_READ`, or the error's own words): "Read as:" shows it, and an Ask again that waited for it asks now."""
        if self._closed:
            return
        self._reading = False
        self.busy_bar.stop()
        self.busy_bar.pack_forget()
        self._set_buttons("normal")
        mode, self._ask_after = self._ask_after, None
        self._tried = True
        if text and not self._source():
            if not self._region_reading():
                self.region.source_text = text
            self.source_field.set_text(text)
            if isinstance(getattr(self, "_initial", None), dict):
                self._initial["source"] = self._source()  # (read, not changed: nothing to keep)
        self._show_source()
        if not self._source():
            self.busy_var.set(_(NOT_READ[error]) if error in NOT_READ else (error or _(NOT_READ["none"])))
            return
        self.busy_var.set("")
        if mode is not None:
            self._ask(mode)

    # ------------------------------------------------------------------ the region before or after, and closing
    def _sync_steps(self) -> None:
        """Previous and Next: no way on before the first region or after the last; neither while the buttons wait."""
        number, total = self._place
        for delta, button in self.step_btns.items():
            last = number <= 1 if delta < 0 else number >= total
            busy = str(self.save_btn.cget("state")) == "disabled"
            button["state"] = "disabled" if last or busy else "normal"

    def changed(self) -> bool:
        """Whether anything the editor shows differs from what it opened with (the text, a field, the formatting, the
        reading)."""
        initial = getattr(self, "_initial", None)
        if not isinstance(initial, dict):
            return True
        now = self._data()
        return any(now[k] != initial.get(k) for k in now if k != "asked")

    def step(self, delta: int) -> None:
        """Previous (-1) or Next (+1), or Alt+Up and Alt+Down: what was changed is handed on to be saved (as Save
        would), and the window opens the editor on the region before or after this one."""
        button = self.step_btns.get(delta)
        if self._closed or button is None or str(button.cget("state")) == "disabled":
            return
        data = self._data() if self.changed() else None
        if data is not None:
            self._remember_font()
        at = self.place_on_screen()
        self._handed = True
        self.destroy()
        if self.on_step is not None:
            self.on_step(delta, data, at)

    def _step_key(self, event: tk.Event, delta: int) -> str | None:
        """Alt+Up, Alt+Down: Previous, Next - but in a list, whose own Alt+Down opens it."""
        if isinstance(getattr(event, "widget", None), (ttk.Combobox, ttk.Spinbox)):
            return None
        self.step(delta)
        return "break"

    def place_on_screen(self) -> tuple[int, int]:
        """Where the editor is on the screen, as its geometry sets it (the next one opens there)."""
        try:
            x, y = self.geometry().split("+", 1)[1].split("+")[:2]
            return int(x), int(y)
        except (tk.TclError, ValueError, IndexError):
            return (0, 0)

    def close_asked(self) -> None:
        """Esc and the window's close button: with something changed, the reader is asked before it is dropped;
        "Keep editing" (the button that has the focus) leaves the editor as it is."""
        if self._closed:
            return
        if self.changed() and not caches.ask(self, _(DISCARD), _("Discard"), _("Keep editing"), no_first=True):
            try:
                if self.winfo_exists():
                    self.grab_set()  # the question's box took the grab with it
                    self.text.focus_set()
            except tk.TclError:
                pass
            return
        self.destroy()

    # ------------------------------------------------------------------ the formatting bar
    def _build_bar(self, parent: tk.Misc, style: RegionStyle, faces: tuple[bool, bool]) -> None:
        """Bold, italic and their Auto; the font; the size and its Auto; the alignment; the line and letter spacing;
        the slant; the text direction; the ink (`_build_ink`); Reset formatting: groups that flow into as many rows as
        the editor's width needs."""
        self._faces_auto = {"bold": faces[0], "italic": faces[1]}
        self._faces: dict[str, bool | None] = {"bold": style.bold, "italic": style.italic}
        base = tkfont.nametofont("TkDefaultFont")
        self._bold_font = base.copy()
        self._bold_font.configure(weight="bold")
        self._italic_font = base.copy()
        self._italic_font.configure(slant="italic")
        theme.style(self, "FormatBold.TCheckbutton", font=self._bold_font)  # (set again in a new theme)
        theme.style(self, "FormatItalic.TCheckbutton", font=self._italic_font)
        self.format_btn = ttk.Button(parent, style="Toolbutton", command=self._toggle_bar)
        self.format_btn.pack(anchor="w")
        self.bar = bar = FittedBar(parent, padding=(0, 4), gap=(12, 4))
        # (unfolded where the region has formatting of its own; its erase is no part of it)
        self._show_bar(replace(style, erase="", erase_colour="", erase_grow=0.0) != RegionStyle())
        g = bar.group()
        self.face_vars: dict[str, tk.BooleanVar] = {}
        self.face_boxes: dict[str, ttk.Checkbutton] = {}
        for name, word, look_name in (("bold", "Bold", "FormatBold.TCheckbutton"),
                                      ("italic", "Italic", "FormatItalic.TCheckbutton")):
            forced = self._faces[name]
            var = tk.BooleanVar(value=self._faces_auto[name] if forced is None else forced)
            box = ttk.Checkbutton(g, text=_(word), variable=var, style=look_name, command=lambda n=name: self._face(n))
            box.pack(side="left", padx=(0, 6))
            if forced is None:
                box.state(["alternate"])
            self.face_vars[name], self.face_boxes[name] = var, box
            tip(_(FACE_TIPS[name]), box)
        self.faces_auto_btn = ttk.Button(g, text=_(AUTO), width=6, command=self._faces_to_auto)
        self.faces_auto_btn.pack(side="left")
        tip(_("Bold and italic as the series dictionary says."), self.faces_auto_btn)
        g = bar.group()
        ttk.Label(g, text=_("Font:")).pack(side="left")
        self.font_var = tk.StringVar(value=style.font or _(AUTOMATIC_FONT))
        self.font_box = ttk.Combobox(g, textvariable=self.font_var, width=24, postcommand=self._fill_families,
                                     values=font_choices(self.font_memory, (),
                                                         [_(AUTOMATIC_FONT), *([style.font] if style.font else [])]))
        self.font_box.pack(side="left", padx=(4, 0))
        self.font_star: StarButton | None = None
        if self.font_memory is not None:  # ☆ / ★: the family the list names starred, first in every font list
            self.font_star = StarButton(g, self.font_var, self.font_memory, blank=(_(AUTOMATIC_FONT),),
                                        on_toggle=self._fill_families)
            self.font_star.pack(side="left", padx=(2, 0))
        self._families_shown = False
        g = bar.group()
        ttk.Label(g, text=_("Size:")).pack(side="left")
        self.size_var = tk.StringVar(value=str(style.size or self._auto_size or 24))
        self.size_spin = ttk.Spinbox(g, from_=STYLE_SIZES[0], to=STYLE_SIZES[1], increment=1, width=5,
                                     textvariable=self.size_var)
        self.size_spin.pack(side="left", padx=(4, 4))
        self.size_auto = tk.BooleanVar(value=not style.size)
        check = ttk.Checkbutton(g, text=_(AUTO), variable=self.size_auto, command=self._size_mode)
        check.pack(side="left")
        tip(_("The size that fits the bubble."), check)
        self._condense: bool | None = style.condense  # None: as the size goes (an automatic size may be condensed)
        self.condense_var = tk.BooleanVar(value=self._condense_shown())
        self.condense_box = ttk.Checkbutton(g, text=_("Condense to fit"), variable=self.condense_var,
                                            command=self._condense_clicked)
        self.condense_box.pack(side="left", padx=(8, 0))
        tip(_("Squeeze the letters a little so that the text fits."), self.condense_box)
        if self._condense is None:
            self.condense_box.state(["alternate"])
        if self._sizes:  # the part set larger: on the words selected in the box, or none
            g = bar.group()
            self.larger_btn = ttk.Button(g, text=_(LARGER_WORDS["set"]), command=self.set_larger)
            self.larger_btn.pack(side="left")
            tip(_(LARGER_TIPS["set"]), self.larger_btn)
            self.one_size_btn = ttk.Button(g, text=_(LARGER_WORDS["clear"]), command=self.one_size)
            self.one_size_btn.pack(side="left", padx=(6, 0))
            tip(_(LARGER_TIPS["clear"]), self.one_size_btn)
        g = bar.group()
        self.align_var = tk.StringVar(value=style.align)
        self.align_btns = []
        for code in ALIGNS:
            button = ttk.Radiobutton(g, text=_(ALIGN_WORDS[code]), value=code, variable=self.align_var, style="Toolbutton")
            button.pack(side="left")
            self.align_btns.append(button)
        g = bar.group()
        self.valign_var = tk.StringVar(value=style.valign)
        self.valign_btns = []
        for code in VALIGNS:
            button = ttk.Radiobutton(g, text=_(VALIGN_WORDS[code]), value=code, variable=self.valign_var, style="Toolbutton")
            button.pack(side="left")
            self.valign_btns.append(button)
        g = bar.group()
        label = ttk.Label(g, text=_("Line spacing:"))
        label.pack(side="left")
        self.line_var = tk.StringVar(value=self._spacing_word(style.line_spacing))
        self.line_spin = ttk.Spinbox(g, values=(_(AUTO), *LINE_SPACING_STEPS), width=6, textvariable=self.line_var,
                                     wrap=False)
        self.line_spin.pack(side="left", padx=(4, 0))
        tip(_("The space between the lines. Auto keeps your setting."), label, self.line_spin)
        g = bar.group()
        label = ttk.Label(g, text=_("Letter spacing:"))
        label.pack(side="left")
        self.letter_var = tk.StringVar(value=str(style.letter_spacing))
        self.letter_spin = ttk.Spinbox(g, from_=LETTER_SPACINGS[0], to=LETTER_SPACINGS[1], increment=1, width=5,
                                       textvariable=self.letter_var)
        self.letter_spin.pack(side="left", padx=(4, 0))
        tip(_("Pixels added between the letters."), label, self.letter_spin)
        g = bar.group()
        label = ttk.Label(g, text=_("Slant:"))
        label.pack(side="left")
        self.slant_var = tk.StringVar(value=self._slant_word(style.slant))
        self.slant_spin = ttk.Spinbox(g, from_=SLANTS[0], to=SLANTS[1], increment=1, width=5, textvariable=self.slant_var)
        self.slant_spin.pack(side="left", padx=(4, 4))
        self.slant_auto = tk.BooleanVar(value=style.slant is None)
        check = ttk.Checkbutton(g, text=_(AUTO), variable=self.slant_auto, command=self._slant_mode)
        check.pack(side="left")
        tip(_(SLANT_TIP), label, self.slant_spin, check)
        g = bar.group()
        label = ttk.Label(g, text=_("Text direction:"))
        label.pack(side="left")
        words = [_(DIRECTION_WORDS[code]) for code in DIRECTIONS]
        self.direction_var = tk.StringVar(value=_(DIRECTION_WORDS.get(style.direction, AUTO)))
        self.direction_box = ttk.Combobox(g, textvariable=self.direction_var, values=words, state="readonly")
        fit_combobox(self.direction_box, words, min_chars=8)
        self.direction_box.pack(side="left", padx=(4, 0))
        tip(_(DIRECTION_TIP), label, self.direction_box)
        self._build_ink(bar, style)
        # drawn lettering re-lettered: how its original is erased, and the lettering effects (`drawn.DrawnLettering`),
        # one letter of the line moved alone among them (the letters as the box's text has them: `_follow_text`)
        self.drawn = DrawnLettering(bar, style, InkChoice, self._changed, self._erase_again, text=self._raw,
                                    uppercase=self._uppercase, erase_bar=self.erase_bar,
                                    label_parent=self.erase_label_box)
        g = bar.group()
        self.reset_btn = ttk.Button(g, text=_("Reset formatting"), command=self.reset_format)
        self.reset_btn.pack(side="left")
        if self.clip is not None:  # (a group of their own: the bar may put them on the next row)
            g = bar.group()
            self.copy_btn = ttk.Button(g, text=_("Copy format"), command=self.copy_format)
            self.paste_btn = ttk.Button(g, text=_("Paste format"), command=self.paste_format)
            for i, (button, which) in enumerate(((self.copy_btn, "copy"), (self.paste_btn, "paste"))):
                button.pack(side="left", padx=(6 if i else 0, 0))
                tip(_(FORMAT_TIPS[which]), button)
            self._sync_paste()
        self.drawn.put_last()  # (Adjust... opens under these: Reset formatting stays beside Another variation)
        self._size_mode(quiet=True)
        self._slant_mode(quiet=True)
        for var in (self.font_var, self.size_var, self.align_var, self.valign_var, self.line_var, self.letter_var,
                    self.slant_var, self.direction_var, self.outline_var):
            var.trace_add("write", lambda *_a: self._changed())
        self.direction_var.trace_add("write", lambda *_a: self._direction_changed())

    def _build_ink(self, bar: FlowBar, style: RegionStyle) -> None:
        """The bar's ink: the text colour, the outline (Auto, On, Off) and the outline's colour (`InkChoice`); Auto
        is what the series sheet says for the region's kind, else the automatic lettering."""
        g = bar.group()
        label = ttk.Label(g, text=_("Text colour:"))
        label.pack(side="left")
        self.colour_choice = InkChoice(g, style.colour, self._changed)
        self.colour_choice.frame.pack(side="left", padx=(4, 0))
        tip(_(INK_TIPS["colour"]), label, self.colour_choice.box)
        g = bar.group()
        label = ttk.Label(g, text=_("Outline:"))
        label.pack(side="left")
        words = outline_words()
        self.outline_var = tk.StringVar(self, value=_(OUTLINE_WORDS[style.outline]))
        self.outline_box = ttk.Combobox(g, textvariable=self.outline_var, values=words, state="readonly")
        fit_combobox(self.outline_box, words, min_chars=5)
        self.outline_box.pack(side="left", padx=(4, 0))
        tip(_(INK_TIPS["outline"]), label, self.outline_box)
        g = bar.group()
        label = ttk.Label(g, text=_("Outline colour:"))
        label.pack(side="left")
        self.outline_choice = InkChoice(g, style.outline_colour, self._changed)
        self.outline_choice.frame.pack(side="left", padx=(4, 0))
        tip(_(INK_TIPS["outline_colour"]), label, self.outline_choice.box)

    def reset_format(self) -> None:
        """Reset formatting: the lettering as the automatic one sets it; the erase (the Erase row, no part of the
        formatting) stays as it is."""
        self.set_style(RegionStyle.make(**self.drawn.erase_fields()))

    def copy_format(self) -> None:
        """Copy format (Ctrl+Shift+C): the formatting on the bar kept in the window's clip, for Paste format here, in
        another editor or on the page."""
        if self.clip is not None:
            self.clip.style = self.style()
            self._sync_paste()

    def paste_format(self) -> None:
        """Paste format (Ctrl+Shift+V): the formatting copied last on the bar, unfolded; the page follows a moment
        later and Save keeps it. With nothing copied, nothing happens."""
        style = getattr(self.clip, "style", None)
        if style is None:
            return
        self._show_bar(True)
        self.set_style(style)

    def _sync_paste(self) -> None:
        if hasattr(self, "paste_btn"):
            self.paste_btn.state(["!disabled"] if getattr(self.clip, "style", None) is not None else ["disabled"])

    def _show_bar(self, shown: bool) -> None:
        """The formatting bar on the editor or folded away; the button says which, and opens or folds it."""
        if shown and not self.bar.winfo_manager():
            self.bar.pack(fill="x", pady=(2, 0), after=self.format_btn)
        elif not shown and self.bar.winfo_manager():
            self.bar.pack_forget()
        self.format_btn.configure(text=("▾ " if shown else "▸ ") + _("Formatting"))

    def _toggle_bar(self) -> None:
        self._show_bar(not self.bar.winfo_manager())
        self._lay_bar()

    @staticmethod
    def _spacing_word(value: float) -> str:
        """The line spacing as its box shows it: Auto, a step of its list, or the number."""
        if not value:
            return _(AUTO)
        return next((step for step in LINE_SPACING_STEPS if float(step) == value), f"{value:g}")

    def _fill_families(self) -> None:
        """The font list as it opens: the automatic font, the name typed, the starred and recently used families
        (*font_memory*), then the installed ones (looked up the first time the list opens: it takes a moment)."""
        if self.families is None and self.font_memory is None:
            return
        if not self._families_shown and self.families is not None:
            self._families_shown = True
            try:
                self._family_names = list(self.families())
            except Exception:  # noqa: BLE001 - a typed name still works
                self._family_names = []
        names = self._family_names
        current = self.font_var.get().strip()
        extra = [current] if current and current != _(AUTOMATIC_FONT) and current not in names else []
        self.font_box.configure(values=font_choices(self.font_memory, names, [_(AUTOMATIC_FONT), *extra]))

    def _remember_font(self) -> None:
        """The family the bar sets (none: automatic) is the newest of the fonts used last (*font_memory*)."""
        if self.font_memory is not None:
            self.font_memory.used(self.style().font)

    def _face(self, name: str) -> None:
        """B or I clicked: forced on or off from now on, no longer as the series sheet says."""
        self._faces[name] = bool(self.face_vars[name].get())
        self.face_boxes[name].state(["!alternate"])
        self._changed()

    def _faces_to_auto(self) -> None:
        """Auto beside B and I: both as the series sheet says for the region's kind again."""
        for name in ("bold", "italic"):
            self._faces[name] = None
            self.face_vars[name].set(self._faces_auto[name])
            self.face_boxes[name].state(["alternate"])
        self._changed()

    def _size_mode(self, quiet: bool = False) -> None:
        """The size's Auto: the box shows the size the lettering has and waits; unticked, it is the size to keep.
        Condense to fit, while it is automatic, follows: on with an automatic size, off at a fixed one."""
        self.size_spin.configure(state="disabled" if self.size_auto.get() else "normal")
        if self._condense is None:
            self.condense_var.set(self._condense_shown())
            self.condense_box.state(["alternate"])  # setting the box's variable clears it
        if not quiet:
            self._changed()

    def _slant_word(self, slant: float | None) -> str:
        """The slant as its box shows it: the reader's, or the measured one while it is automatic."""
        value = self._auto_slant if slant is None else slant
        return f"{value:g}"

    def _slant_mode(self, quiet: bool = False) -> None:
        """The slant's Auto: the box shows the slant measured on the lettering and waits; unticked, it is the slant
        to set the lines at."""
        if self.slant_auto.get():
            ready, self._ready = self._ready, False
            try:
                self.slant_var.set(self._slant_word(None))
            finally:
                self._ready = ready
        self.slant_spin.configure(state="disabled" if self.slant_auto.get() else "normal")
        if not quiet:
            self._changed()

    def _direction(self) -> str:
        """The text direction the box shows, as its code (`annotations.DIRECTIONS`)."""
        shown = self.direction_var.get()
        return next((code for code in DIRECTIONS if _(DIRECTION_WORDS[code]) == shown), "")

    def _condense_shown(self) -> bool:
        return self._condense if self._condense is not None else bool(self.size_auto.get())

    def _condense_clicked(self) -> None:
        """Condense to fit clicked: allowed or not from now on, whatever the size."""
        self._condense = bool(self.condense_var.get())
        self.condense_box.state(["!alternate"])
        self._changed()

    def style(self) -> RegionStyle:
        """The formatting the bar shows, checked as a file's is (`RegionStyle.make`)."""
        font = self.font_var.get().strip()
        size = _number(self.size_var.get()) if not self.size_auto.get() else 0
        line = _number(self.line_var.get())
        letter = _number(self.letter_var.get())
        slant = None if self.slant_auto.get() else _number(self.slant_var.get())
        return RegionStyle.make(align=self.align_var.get(), valign=self.valign_var.get(),
                                font="" if font == _(AUTOMATIC_FONT) else font, size=size or 0,
                                bold=self._faces["bold"], italic=self._faces["italic"], line_spacing=line or 0,
                                letter_spacing=letter or 0, condense=self._condense,
                                slant=0.0 if slant is None and not self.slant_auto.get() else slant,
                                direction=self._direction(), colour=self.colour_choice.get(),
                                outline=outline_of(self.outline_var.get()), outline_colour=self.outline_choice.get(),
                                page_height=self._page_height, **self.drawn.get())

    def set_style(self, style: RegionStyle) -> None:
        """Show *style* on the bar (Reset formatting: the automatic one; a style copied from a region of a page of
        another height, its pixel sizes brought to this one's); the page follows a moment later."""
        style = style.at_height(self._page_height)
        self._ready = False
        try:
            self.drawn.set(style)
            self._faces = {"bold": style.bold, "italic": style.italic}
            for name in ("bold", "italic"):
                forced = self._faces[name]
                self.face_vars[name].set(self._faces_auto[name] if forced is None else forced)
                self.face_boxes[name].state(["alternate" if forced is None else "!alternate"])
            self.font_var.set(style.font or _(AUTOMATIC_FONT))
            self.size_auto.set(not style.size)
            self.size_var.set(str(style.size or self._auto_size or 24))
            self._condense = style.condense
            self.condense_var.set(self._condense_shown())
            self.condense_box.state(["alternate" if style.condense is None else "!alternate"])
            self._size_mode(quiet=True)
            self.align_var.set(style.align)
            self.valign_var.set(style.valign)
            self.line_var.set(self._spacing_word(style.line_spacing))
            self.letter_var.set(str(style.letter_spacing))
            self.slant_auto.set(style.slant is None)
            self.slant_var.set(self._slant_word(style.slant))
            self._slant_mode(quiet=True)
            self.direction_var.set(_(DIRECTION_WORDS.get(style.direction, AUTO)))
            self.colour_choice.set(style.colour)
            self.outline_var.set(_(OUTLINE_WORDS[style.outline]))
            self.outline_choice.set(style.outline_colour)
        finally:
            self._ready = True
        self._changed()

    def show_fit(self, flags: Any, size: int | None = None) -> None:
        """What the lettering could not do as formatted, under the bar (nothing: an empty line); *size* is the size
        the lettering came to, which the size box shows while it is automatic. Each preview calls it, after the region
        was erased again: the line under the Erase row says how (`show_erased`)."""
        self.fit_var.set(fit_line(flags, self.style().font))
        if hasattr(self, "erased_var"):
            self.show_erased()
        if size and self.size_auto.get():
            self._auto_size = int(size)
            ready, self._ready = self._ready, False
            try:
                self.size_var.set(str(size))
            finally:
                self._ready = ready

    # ------------------------------------------------------------------ the page behind the editor
    def _text_changed(self, _event: Any = None) -> None:
        if self.text.edit_modified():
            self.text.edit_modified(False)
            self._follow_text()
            self._changed()

    # ------------------------------------------------------------------ the part set larger
    def _follow_text(self) -> None:
        """The part set larger after a change of the text in the box: moved with it, or gone where the change touched
        it (`locate_large.follow`); and the letters moved alone with it (`_follow_letters`)."""
        now = self.text.get("1.0", "end-1c")
        if now != self._raw:
            self._large = follow(self._raw, now, self._large)
            self._raw = now
            self._show_large()
            self._follow_letters()

    def _follow_letters(self) -> None:
        """The letters moved alone (`drawn.DrawnLettering.set_line`) after a change of the text or of its direction:
        counted again on the box's text as it is (stacked: a cell per character), an adjustment of a letter no longer
        there dropped."""
        if hasattr(self, "drawn"):
            self.drawn.set_line(self._raw, self._direction() == "stacked")

    def _direction_changed(self) -> None:
        if hasattr(self, "text"):  # (the box's text as it is now, then the letters in the new direction)
            self._follow_text()
            self._follow_letters()

    def _show_large(self) -> None:
        """The part set larger shown larger in the box (with *sizes*)."""
        self.text.tag_remove("large", "1.0", "end")
        if self._sizes and self._large is not None:
            a, b, _ratio = self._large
            self.text.tag_add("large", f"1.0 + {a} chars", f"1.0 + {b} chars")

    def part(self) -> tuple[int, int, float] | None:
        """The part set larger as a range of the translation Save keeps (the box's text without the spaces round
        it) and its ratio; None for none."""
        self._follow_text()  # (a change whose event has not come yet)
        if self._large is None:
            return None
        lead = len(self._raw) - len(self._raw.lstrip())
        a, b, ratio = self._large
        return checked(self._raw.strip(), (a - lead, b - lead, ratio))

    def set_larger(self) -> None:
        """Set larger: the words selected in the box (the spaces round them left out) are the part set larger, at
        the original's ratio where it was measured; with nothing selected, or all of it, a line says what to do."""
        self._follow_text()
        try:
            a, b = len(self.text.get("1.0", "sel.first")), len(self.text.get("1.0", "sel.last"))
        except tk.TclError:  # nothing selected
            a = b = 0
        raw = self._raw
        while a < b and raw[a].isspace():
            a += 1
        while b > a and raw[b - 1].isspace():
            b -= 1
        large = checked(raw, (a, b, self._ratio)) if b > a else None
        if large is None or not (raw[:a] + raw[b:]).strip():
            self.busy_var.set(_(LARGER_SELECT))
            return
        self.busy_var.set("")
        self._large = large
        self._show_large()
        self._changed()

    def one_size(self) -> None:
        """One size: no part set larger."""
        self._follow_text()
        if self._large is None:
            return
        self._large = None
        self._show_large()
        self._changed()

    def _changed(self) -> None:
        """A change of the text, of the erase or of the formatting: the page shows it once the reader pauses (the line
        under the Erase row says a choice of the person's at once)."""
        if self._ready and not self._closed:
            self.show_erased()
        if not self._ready or self._closed or self.on_preview is None:
            return
        if self._preview_job is not None:
            self.after_cancel(self._preview_job)
        self._preview_job = self.after(PREVIEW_MS, self._preview)

    def _erase_again(self) -> None:
        """Erase again: what was kept of the region's erase is forgotten (`TextRegion.inpainted`, the inpainting's
        fill), and the page shows the region erased afresh from the page as it is now."""
        if hasattr(self.region, "inpainted"):
            self.region.inpainted = None
        self._preview()

    def _preview(self) -> None:
        if self._preview_job is not None:  # called before its time: the waiting one goes
            try:
                self.after_cancel(self._preview_job)
            except tk.TclError:
                pass
        self._preview_job = None
        if self.on_preview is not None and not self._closed:
            erase_only = kind_of(self.kind_var.get().strip()) == ERASE_ONLY  # erased, nothing set
            text = "" if erase_only else self.text.get("1.0", "end").strip()
            if accepts(self.on_preview, "large"):  # (the part set larger as the box has it)
                self.on_preview(text, self.style(), large=None if erase_only else self.part())
            else:
                self.on_preview(text, self.style())

    def _save(self) -> None:
        """Save (the button, Ctrl+Enter): what the editor shows is kept; not while the model is asked."""
        if self._closed or str(self.save_btn.cget("state")) == "disabled":
            return
        self._saved = True
        self._remember_font()
        self._hand_back()
        self.on_save(self._data())
        self.destroy()

    def _hand_back(self) -> None:
        """(see-through mode) The editor closing at the person's own act: the foreground given back to the viewer in
        this same call, before the editor goes (`seethrough.closing`) - a key pressed as it closes goes to the book.
        Not for Previous and Next (the next editor takes the keys)."""
        if getattr(self, "_handed_back", False) or getattr(self, "_handed", False):
            return
        self._handed_back = True
        try:
            from .. import seethrough

            seethrough.closing(self.master._root(), self)
        except Exception:  # noqa: BLE001 - (the window going: the editor closes all the same)
            pass

    # ------------------------------------------------------------------ the model asked
    def _ask(self, mode: str) -> None:
        """Ask again ("again") and Compare ("compare"): the model asked for the line; a region with no Japanese yet
        has it read first (`read`). Compare's rows of before go (pressed again, it asks again)."""
        if self.on_ask is None or self._closed:
            return
        if not self._source():
            if self.on_read is not None:
                self._ask_after = mode
                self.read()
            return
        # the reading to translate, as the person may have corrected it, and the subject as the field shows it (asked
        # with it before Save stores it, as the reading is; Compare asks with every subject)
        self.answer = {"source": self._source(), "subject": self._subject()}
        if mode == "compare":
            self._compared_source = self.answer["source"]
            self._show_compared([])
        self.set_asking(mode)
        if self.on_ask(mode, self.answer) is False:  # the model cannot be asked now
            self.show_answers(mode, [])

    def set_asking(self, mode: str) -> None:
        """The model is asked: a running bar and a line say so, and the buttons wait (Cancel still closes)."""
        self._asking = mode
        self.busy_var.set(_(ASKING.get(mode, ASKING["again"])))
        if not self.busy_bar.winfo_manager():
            self.busy_bar.pack(side="left", padx=(0, 8), before=self.busy_label)
        self.busy_bar.start(15)
        self._set_buttons("disabled")

    def show_answers(self, mode: str, texts: list[str], larges: list[Any] | None = None,
                     subjects: list[str] | None = None) -> None:
        """What the model gave: one more translation replaces the text (the box lights up for a moment), with the
        part of it to set larger the window found (*larges*, one per text: a range of it and a ratio, or None); the
        line says so, or that nothing came, and why. Compare's answers (*mode* "compare", *subjects* the key each
        text was asked with) are listed under the Subject row instead (`_show_compared`), nothing put in the box; they
        are taken only by an editor that asked for them (one opened meanwhile on another region takes none)."""
        if self._closed or (mode == "compare" and self._asking != "compare"):
            return
        self._asking = None
        self.busy_bar.stop()
        self.busy_bar.pack_forget()
        self._set_buttons("normal")
        self._show_source()  # (read for the question when there was none)
        error = self.answer.get("error", "")
        if not texts:
            self.busy_var.set(_("No answer from the model: {error}").format(error=error) if error
                              else _("The model gave no other translation."))
            return
        if mode == "compare":
            self._show_compared(texts, larges, subjects)
            self.busy_var.set(_(COMPARED) if self._compared else _("The model gave no other translation."))
            return
        self._put_answer(texts[0], larges[0] if larges else None)

    def _put_answer(self, text: str, large: Any = None) -> None:
        """A translation of the model's in the box (Ask again's answer, a row of Compare's), *large* its part set
        larger: the box lights up for a moment, Save keeps it as the model's line as it came (`_answer_text`), and the
        line says so."""
        self._use(text, large)
        self._answer_text = self.text.get("1.0", "end").strip()
        self._flash()
        self.busy_var.set(_("The model's new translation is in the box: Save keeps it, Cancel keeps the old one."))

    # ------------------------------------------------------------------ Compare's rows
    def _show_compared(self, texts: list[str], larges: list[Any] | None = None,
                       subjects: list[str] | None = None) -> None:
        """Compare's answers under the Subject row (*texts*, the key of the subject each was asked with in *subjects*,
        the part of each to set larger in *larges*): one row per distinct translation (`subjects.grouped`) - a button
        that marks the row of the subject chosen (`_mark_compared`), the window's words of the row's subjects
        (`subjects.joined`) and the translation, wrapped in the editor's width; a click on any of them takes the row
        (`_take_compared`). None (no texts): the rows go, and the part of the editor they took with them."""
        found: dict[str, Any] = {}
        for i, text in enumerate(texts):
            found.setdefault(str(text).strip(), larges[i] if larges and i < len(larges) else None)
        self._compared = [(keys, text, found.get(text)) for keys, text in subject_rows(zip(subjects or (), texts))]
        for child in self.compare_frame.winfo_children():
            child.destroy()
        self._compare_radios = []
        self.compare_var.set(NO_ROW)
        if not self._compared:
            self.compare_frame.grid_remove()
            return
        digit = max(1, tkfont.nametofont("TkDefaultFont").measure("0"))
        for i, (keys, text, _large) in enumerate(self._compared):
            radio = ttk.Radiobutton(self.compare_frame, variable=self.compare_var, value=str(i),
                                    command=lambda i=i: self._take_compared(i))
            radio.grid(row=i, column=0, sticky="nw", pady=(2, 0))
            who = ttk.Label(self.compare_frame, text=joined_subjects(keys), justify="left", cursor="hand2",
                            wraplength=digit * COMPARE_WHO_CHARS)
            who.grid(row=i, column=1, sticky="nw", padx=(0, 8), pady=(2, 0))
            said = ttk.Label(self.compare_frame, text=text, justify="left", cursor="hand2",
                             wraplength=digit * COMPARE_TEXT_CHARS)
            said.grid(row=i, column=2, sticky="nwe", pady=(2, 0))
            said.bind("<Configure>", lambda e, w=said: wrap_label(w, e.width))
            for part in (who, said):
                part.bind("<Button-1>", lambda _e, r=radio: r.invoke())
            self._compare_radios.append(radio)
        self.compare_frame.grid(row=2, column=0, columnspan=4, sticky="we", pady=(6, 0))
        self._mark_compared()

    def _mark_compared(self) -> None:
        """The row of the subject the list shows marked, or none (no subject chosen, or one of no row's)."""
        current = self._subject()
        row = next((i for i, (keys, _text, _large) in enumerate(self._compared) if current in keys), None)
        self.compare_var.set(NO_ROW if row is None else str(row))

    def _take_compared(self, index: int) -> None:
        """A row of Compare's clicked: its translation in the box as Ask again's answer is put there (`_put_answer`,
        with its part to set larger), and the Subject list set to the row's subject - the one chosen where it is the
        row's, else the row's first (`subjects.row_subject`). The page behind shows it a moment later; nothing is
        saved."""
        if self._closed or not 0 <= index < len(self._compared):
            return
        keys, text, large = self._compared[index]
        self.subject_var.set(shown_subject(row_subject(keys, self._subject())))
        self._put_answer(text, large)
        self._mark_compared()

    def _reading_changed(self) -> None:
        """The reading in "Read as:" changed: Compare's rows, the answers to another reading, go."""
        try:
            if self._compared and self._source() != self._compared_source:
                if self.busy_var.get() == _(COMPARED):
                    self.busy_var.set("")
                self._show_compared([])
        except tk.TclError:  # (closed meanwhile)
            pass

    def _set_buttons(self, state: str) -> None:
        for button in (self.drop_btn, self.save_btn, *self.ask_btns, self.compare_btn, *self._compare_radios,
                       self.read_btn):
            if button is None:
                continue
            try:
                button["state"] = state
            except tk.TclError:
                pass
        if getattr(self, "step_btns", None):
            self._sync_steps()

    def _flash(self) -> None:
        if self._flash_job is not None:
            self.after_cancel(self._flash_job)
        self.text.configure(background=theme.colour("flash"))

        def back() -> None:
            self._flash_job = None
            try:
                # (a text box's ground in the colours in force: they may have changed since the box was made)
                self.text.configure(background=theme.colour("field"))
            except tk.TclError:  # the editor is gone
                pass

        self._flash_job = self.after(FLASH_MS, back)

    def destroy(self) -> None:
        """The editor closes: without Save (or a step to the region before or after it, whose preview the window
        ends), the page shows the region as it was (*on_cancel*); the viewer gets the foreground back at once
        (`_hand_back`)."""
        if not getattr(self, "_closed", True):
            self._hand_back()
        if isinstance(getattr(self, "answer", None), dict):  # (Compare still asking stops: `_ask_model`'s *stop*)
            self.answer["closed"] = "yes"
        self._show_original(False)
        for job in ("_flash_job", "_preview_job", "_keep_job"):
            if getattr(self, job, None) is not None:
                try:
                    self.after_cancel(getattr(self, job))
                except tk.TclError:
                    pass
                setattr(self, job, None)
        closed, self._closed = getattr(self, "_closed", True), True
        if not closed and not self._saved and not getattr(self, "_handed", False) and self.on_cancel is not None:
            try:
                self.on_cancel()
            except tk.TclError:  # the window is going too
                pass
        super().destroy()

    def _use(self, text: str, large: Any = None) -> None:
        """*text* in the box in place of what was there, *large* its part set larger (None: none)."""
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self._raw = self.text.get("1.0", "end-1c")  # (the change's own event then finds nothing to follow)
        self._large = checked(self._raw, large) if large is not None else None
        if self._large is not None:
            self._ratio = self._large[2]
        self._show_large()
        self._follow_letters()  # (the letters moved alone: those found in the new text keep their own)

    def _subject(self) -> str:
        """The subject the field shows, as the region keeps it: a key of `subjects.KEYS`, "" for none."""
        return stored_subject(self.subject_var.get())

    def _data(self) -> dict[str, Any]:
        """What Save keeps: the fields (the subject as its key, "subject"), the formatting, the reading ("source", as
        the person may have corrected it), the part of the translation set larger ("large": `part`) and whether the
        translation is the model's answer to Ask again as it came ("asked": not the person's own,
        `CachedBubble.edited`)."""
        text = self.text.get("1.0", "end").strip()
        speaker = stored_speaker(self.speaker_var.get(), str(getattr(self.region, "speaker", "") or ""), self._speakers)
        return {"text": text, "speaker": speaker, "subject": self._subject(),
                "kind": kind_of(self.kind_var.get().strip()), "continues": bool(self.cont_var.get()),
                "note": self.note_var.get().strip(), "reader_note": self.reader_var.get().strip(),
                "style": self.style(), "source": self._source(), "large": self.part(),
                "asked": self._answer_text is not None and text == self._answer_text}
