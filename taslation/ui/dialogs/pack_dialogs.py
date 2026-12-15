"""The Translation bookshelf's export and import of translations and dictionaries as mangamod files (`packs.py`,
docs/MANGAMOD.md), opened from its buttons (`caches.CachesDialog`):

* `ExportTranslationsDialog`: before a book's translations in one language are written, what the file will hold (the
  book, its language, its pages and lines; the translations with their places and the person's settings, no page
  image and no Japanese text), a Translator field the person may fill in (empty at first, never filled from the
  system's account), and the sentence the translation model's licence asks to go with its translations, which goes
  into the file, as plain information;
* `PackImportDialog`: what a file holds (its kind, book or series, language, translators, counts, the licence's
  sentence, the fonts its lettering asks for that this computer does not have), the book its translations go into -
  the one on the bookshelf of the file's series and volume at first, any other or a new one as the person types it in
  the Series and Volume fields -, what importing them would do there (`packs.plan_translations`, made again as the
  name changes: pages matched, added, left out; lines added, replaced, kept as the person's, already there; page
  information), and for a dictionary what joining it would do (`packs.plan_dictionary`), with a row for each value
  the two say otherwise (`conflicts.ConflictRows`, Keep yours at first). Nothing is written until Import;
* `ExportProgressDialog`: the export at work in a thread of its own, the window going on meanwhile: what it writes, a
  moving bar and Cancel, which stops it before anything is written;
* `ImportsDialog`: the imports made into a book in one language (`packs.imports_of`: date, kind, translators, pages,
  lines), each of which Take back... takes back after one question (`packs.take_back`), saying what it did.

What they say is made by window-free functions (`summary_lines`, `plan_lines`, `imported_lines`,
`dictionary_plan_line`, `dictionary_lines`, `exported_lines`, `exported_dictionary_lines`, `taken_back_lines`,
`import_row`, `pack_error_text`), which the bookshelf's line under its buttons uses too. None of it speaks of anything
but what the file holds and what an import does here."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass, field
from pathlib import Path
from tkinter import ttk
from typing import Any, Callable, Iterable, Sequence

from ... import packs
from ...backup import BackupError, NameClash, TooLarge
from ...bookname import clean_series
from ...i18n import _
from ...mangamod import DICTIONARY, TRANSLATION, NewerFormat
from .. import theme
from ..book_fields import BookFields, refused_line
from ..layout import fit_columns, place_window
from .caches import WARNING_CHARS, ask, in_lines
from .conflicts import ConflictRows, conflict_texts

REPLAN_MS = 300  # what an import would do is counted again so long after the book's name last changed
POLL_MS = 100  # how often the export's dialog looks whether the export has ended
FONTS_LEFT_OUT = ("{n} font name(s) in the file were left out: only a font's family name is taken, never a file or a "
                  "path. The automatic font is used there.")  # (the earlier export's import says it too)
LAYERS_LEFT_OUT = ("{n} part(s) of the file's erasing or lettering could not be read and were left out; TASlation "
                   "erases and letters those lines itself.")  # (`packs.Summary.layers_left_out`; said only when any)
LETTERING_NOT_KEPT = ("{n} line(s) with lettering effects or an erase you chose went into the file without their "
                      "lettering as outlines: show their pages once, then export again.")  # (`packs.Exported`'s)


# ------------------------------------------------------------------ what is said (no window)
def the_book(info: packs.Summary, file: str) -> str:
    """The book a file's translations are of, as the import names it: the name its series and volume make, else its
    title, else the file's name."""
    return info.book or info.title or Path(file).stem


def the_series(info: packs.Summary, file: str) -> str:
    """The series a file's dictionary is of: its series, else its title, else the file's name."""
    return info.series or info.title or Path(file).stem


def the_language(info: packs.Summary) -> str:
    """The language of a file: TASlation's name for it, else its tag as the file has it."""
    return info.language or info.language_tag


def missing_fonts_line(families: Sequence[str]) -> str:
    """The fonts a file's lettering asks for that this computer does not have, named, and what is done meanwhile."""
    return _("Fonts this file asks for that this computer does not have: {fonts}. The lettering uses another font until they are installed.").format(
        fonts=", ".join(families))


def summary_lines(info: packs.Summary, file: str) -> list[str]:
    """What the file *file* holds (`packs.summary`), a sentence each: its translations (book, language, pages and
    lines) and its dictionary (series, language, characters and terms), who translated it when it says, what reading
    it left out (regions, and layers of a region's erasing or lettering: TASlation erases and letters those lines
    itself), and the fonts it asks for that are not installed here. (The licence's sentence is shown apart.)"""
    said = []
    if TRANSLATION in info.kinds:
        said.append(_("Translations of {book} in {language}: {pages} page(s), {lines} line(s).").format(
            book=the_book(info, file), language=the_language(info), pages=info.pages, lines=info.lines))
    if DICTIONARY in info.kinds:
        said.append(_("The dictionary of the series {series} in {language}: {cast} character(s), {terms} term(s).").format(
            series=the_series(info, file), language=the_language(info), cast=info.cast, terms=info.terms))
    if info.translators:
        said.append(_("Translated by {names}.").format(names=", ".join(info.translators)))
    if info.regions_left_out:
        said.append(_("{n} region(s) of the file that TASlation cannot read were left out.").format(
            n=info.regions_left_out))
    if info.layers_left_out:
        said.append(_(LAYERS_LEFT_OUT).format(n=info.layers_left_out))
    if info.fonts_left_out:
        said.append(_(FONTS_LEFT_OUT).format(n=info.fonts_left_out))
    if info.fonts_missing:
        said.append(missing_fonts_line(info.fonts_missing))
    return said


def counts_line(plan: packs.TranslationPlan) -> str:
    """The pages and lines of an import of translations (`packs.TranslationPlan`), as planned or as done."""
    return _("Pages: {matched} found in the book, {added} added, {left} left out. Lines: {new} added, {replaced} replaced, {kept} kept as yours, {same} already there.").format(
        matched=plan.pages_matched, added=plan.pages_added, left=plan.pages_left_out, new=plan.lines_added,
        replaced=plan.lines_replaced, kept=plan.lines_kept, same=plan.lines_same)


def _facts_line(plan: packs.TranslationPlan) -> list[str]:
    if not (plan.facts_added or plan.facts_kept):
        return []
    return [_("Page information: {added} taken from the file, {kept} kept as yours.").format(
        added=plan.facts_added, kept=plan.facts_kept)]


def _marks_line(left_out: bool) -> list[str]:
    return [_("The page information of this book cannot be read on this computer; it was left out.")] if left_out else []


def plan_lines(plan: packs.TranslationPlan, exists: bool) -> list[str]:
    """What importing a file's translations into a book would do (`packs.plan_translations`): whether they join the
    book's translations on the bookshelf (*exists*) or make a new one, the pages and lines, the page information,
    whether the file was imported into it before, and that the book's page information cannot be read here."""
    where = (_("Joins {book} in {language} on your bookshelf.") if exists
             else _("New on your bookshelf: {book} in {language}."))
    said = [where.format(book=plan.book, language=plan.language), counts_line(plan), *_facts_line(plan)]
    if plan.again:
        said.append(_("This file was imported into this book before."))
    return said + _marks_line(plan.marks_left_out)


def imported_lines(plan: packs.TranslationPlan, file: str) -> list[str]:
    """What an import of a file's translations did (`packs.apply_translations`): into which book, its pages and lines,
    its page information, the font names and the page information left out; or that it changed nothing."""
    if not plan.wrote:
        said = [_("Nothing in {book} in {language} was changed by {file}.").format(
            book=plan.book, language=plan.language, file=file), counts_line(plan)]
    else:
        said = [_("Imported {file} into {book} in {language}.").format(file=file, book=plan.book,
                                                                       language=plan.language),
                counts_line(plan), *_facts_line(plan)]
    if plan.fonts_left_out:
        said.append(_(FONTS_LEFT_OUT).format(n=plan.fonts_left_out))
    return said + _marks_line(plan.marks_left_out)


def dictionary_plan_line(plan: Any) -> str:
    """What importing a file's dictionary would do (`packs.plan_dictionary`, a `backup.SheetPlan`): added where the
    series has none here, nothing where the one here holds all of it, else joined, with how many items it adds."""
    if plan.state == "new":
        return _("The series {series} has no dictionary in {language} here; the file's is added.").format(
            series=plan.series, language=plan.language)
    if plan.state == "same":
        return _("The dictionary of {series} here already holds everything in the file.").format(series=plan.series)
    return _("It joins the dictionary of {series} here: {n} item(s) added.").format(series=plan.series,
                                                                                     n=plan.review.terms)


def dictionary_lines(result: packs.DictionaryResult, file: str) -> list[str]:
    """What an import of a file's dictionary did (`packs.apply_dictionary`)."""
    if not (result.added or result.joined):
        return [_("The dictionary of {series} here already holds everything in the file.").format(series=result.series)]
    said = [_("Imported the dictionary from {file} into the series {series} in {language}.").format(
        file=file, series=result.series, language=result.language)]
    if result.joined:
        said.append(_("Dictionary: {terms} item(s) added, {taken} value(s) taken from the file, {kept} kept as yours.").format(
            terms=result.terms, taken=result.taken, kept=result.kept))
    if result.fonts_left_out:
        said.append(_(FONTS_LEFT_OUT).format(n=result.fonts_left_out))
    return said


def exported_lines(done: packs.Exported, book: str, language: str, file: str) -> list[str]:
    """What an export of a book's translations wrote (`packs.export_translations`): the file, its pages and lines,
    and what it left out (regions the file cannot hold, the lettering as outlines of lines formatted as drawn whose
    pages were not lettered since - `LETTERING_NOT_KEPT` -, the book's page information when it cannot be read here,
    font names that are a file or a path)."""
    said = [_("Exported the translations of {book} in {language} to {file}: {pages} page(s), {lines} line(s).").format(
        book=book, language=language, file=file, pages=done.pages, lines=done.lines)]
    if done.left_out:
        said.append(_("{n} region(s) that the file cannot hold were left out.").format(n=done.left_out))
    if done.lettering_not_kept:
        said.append(_(LETTERING_NOT_KEPT).format(n=done.lettering_not_kept))
    if done.fonts_left_out:
        said.append(_("{n} font name(s) were left out: only a font's family name goes into the file, never a file or a path.").format(
            n=done.fonts_left_out))
    return said + _marks_line(done.marks_left_out)


def exported_dictionary_lines(done: packs.Exported, series: str, language: str, file: str) -> list[str]:
    """What an export of a series' dictionary wrote (`packs.export_dictionary`)."""
    said = [_("Exported the dictionary of {series} in {language} to {file}: {cast} character(s), {terms} term(s).").format(
        series=series, language=language, file=file, cast=done.cast, terms=done.terms)]
    if done.fonts_left_out:
        said.append(_("{n} font name(s) were left out: only a font's family name goes into the file, never a file or a path.").format(
            n=done.fonts_left_out))
    return said


def taken_back_lines(done: packs.TakenBack) -> list[str]:
    """What taking an import back did (`packs.take_back`): its lines and pages, and its page information."""
    said = [_("Taken back: {removed} line(s) removed, {restored} put back, {kept} kept because you changed them; {dropped} page(s) removed, {again} to translate again.").format(
        removed=done.lines_removed, restored=done.lines_restored, kept=done.lines_kept, dropped=done.pages_dropped,
        again=done.pages_to_translate)]
    if done.facts_removed or done.facts_kept:
        said.append(_("Page information: {removed} removed, {kept} kept because you changed it.").format(
            removed=done.facts_removed, kept=done.facts_kept))
    return said


def import_row(record: packs.ImportRecord) -> tuple[str, str, str, int, str]:
    """An import as the list of a book's imports shows it (`packs.imports_of`): its date, its kind, the translators
    its file names, its pages (matched and added) and its lines (added, replaced)."""
    counts = record.counts or {}
    kind = _("Translations") if record.kind == TRANSLATION else record.kind
    pages = int(counts.get("pages_matched", 0) or 0) + int(counts.get("pages_added", 0) or 0)
    lines = _("{added} added, {replaced} replaced").format(added=int(counts.get("lines_added", 0) or 0),
                                                         replaced=int(counts.get("lines_replaced", 0) or 0))
    return record.date, kind, ", ".join(record.translators), pages, lines


# where a line came from, as the region editor says it under its header (`origin_line`)
ORIGIN_NAMED = "From an imported file: {names}, {date}"
ORIGIN_DATED = "From an imported file: {date}"
ORIGIN_PLAIN = "From an imported file"
ORIGIN_CHANGED = "From an imported file, changed here"
ORIGIN_NAMES = 80  # characters of the names the line shows at most (more: cut, "...")


def _field(record: Any, name: str) -> Any:
    """A field of an import as `packs.imports_of` gives it (`packs.ImportRecord`) or the cache's header keeps it (a
    dict of `BookCache.imports`)."""
    return record.get(name) if isinstance(record, dict) else getattr(record, name, None)


def origin_line(line: Any, imports: Iterable[Any] = ()) -> str:
    """Where a cached line (`cache.CachedBubble`) came from, as the region editor says it: for a line an import
    brought (`CachedBubble.origin` "import:<id>") that nothing changed since (`packs.intact`), the file's
    translators as the import's entry among *imports* names them (else the work's title, else its series and
    volume) and the import's date; once it changed here, only that it came from an imported file and changed. ""
    for the program's own lines and for an earlier version's export of the person's own ("backup")."""
    origin = str(getattr(line, "origin", "") or "")
    if not origin.startswith(packs.ORIGIN):
        return ""
    if not packs.intact(line):
        return _(ORIGIN_CHANGED)
    found = origin[len(packs.ORIGIN):]
    record = next((r for r in imports if _field(r, "id") == found), None)
    if record is None:  # (no longer in the header's list: the line says no more than where it came from)
        return _(ORIGIN_PLAIN)
    translators = [str(n) for n in (_field(record, "translators") or []) if str(n).strip()]
    names = ", ".join(translators) or str(_field(record, "title") or "").strip()
    if not names:
        series, volume = str(_field(record, "series") or ""), str(_field(record, "volume") or "")
        names = f"{series} {volume}".strip()
    if len(names) > ORIGIN_NAMES:
        names = names[:ORIGIN_NAMES - 3].rstrip() + "..."
    date = str(_field(record, "date") or "").strip()
    if names and date:
        return _(ORIGIN_NAMED).format(names=names, date=date)
    return _(ORIGIN_DATED).format(date=date) if date else _(ORIGIN_PLAIN)


def pack_error_text(error: BaseException) -> str:
    """What the window says when a file of exported translations or of a dictionary cannot be imported, by why."""
    if isinstance(error, NewerFormat):
        return _("This file was written in a newer version of its format; update TASlation to import it.")
    if isinstance(error, TooLarge):
        return _("The file is larger than TASlation reads; nothing was imported.")
    if isinstance(error, NameClash):
        return _("Not imported: the file for this book already holds another book's translations (their names give the same file name). Move that file out of its folder, then import again.")
    if isinstance(error, BackupError):
        return _("Could not import: the file is damaged or holds no translations or dictionary that TASlation can read.")
    return _("Could not import: {error}").format(error=error)


def unknown_language_text(info: packs.Summary) -> str:
    """What is said of a file in a language TASlation does not translate into (nothing is imported of it)."""
    return _("This file is in a language TASlation does not translate into ({language}); nothing was imported.").format(
        language=info.language_tag)


# ------------------------------------------------------------------ the dialogs
def export_counts_line(book: str, language: str, pages: int, lines: int) -> str:
    """The book, the language and the counts an export of translations writes (`ExportTranslationsDialog`, and
    `ExportProgressDialog` while it writes them)."""
    return _("{book} in {language}: {pages} page(s), {lines} line(s).").format(book=book, language=language,
                                                                             pages=pages, lines=lines)


def _text_width() -> int:
    """The width the dialogs' sentences are broken at: as many words at any DPI (`caches.WARNING_CHARS`)."""
    return WARNING_CHARS * max(1, tkfont.nametofont("TkDefaultFont").measure("0"))


def _modal(dialog: tk.Toplevel, master: tk.Misc) -> None:
    place_window(dialog, master)
    try:
        dialog.grab_set()
    except tk.TclError:  # not on the screen (yet): no grab
        pass


class ExportTranslationsDialog(tk.Toplevel):
    """Before the translations of *book* in *language* (*pages* pages, *lines* lines) are exported: what the file
    holds, the Translator field (empty; what is typed goes into the file as the translator's name) and, when the
    translation model's licence asks a sentence to go with its translations (*notice*), that sentence, which goes into
    the file. Export... (or Enter) gives ``translators`` (the name typed, or none); Cancel, Esc and closing it leave it
    None."""

    def __init__(self, master: tk.Misc, book: str, language: str, pages: int, lines: int, notice: str = ""):
        super().__init__(master)
        self.translators: list[str] | None = None
        self.title(_("Export translations"))
        self.transient(master)
        self.resizable(False, False)
        width = _text_width()
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)
        self.what = ttk.Label(frm, justify="left", text=in_lines("\n".join((
            export_counts_line(book, language, pages, lines),
            _("The file holds the translations, where each goes on its page and your settings for them; no page image and no Japanese text."))),
            width))
        self.what.pack(anchor="w")
        row = ttk.Frame(frm)
        row.pack(fill="x", pady=(10, 0))
        ttk.Label(row, text=_("Translator (optional):")).pack(side="left")
        self.translator_var = tk.StringVar(self, value="")
        self.translator = ttk.Entry(row, textvariable=self.translator_var, width=34)
        self.translator.pack(side="left", fill="x", expand=True, padx=(6, 0))
        self.notice: ttk.Label | None = None
        if notice:
            ttk.Label(frm, justify="left", text=in_lines(_("The file carries this notice of the translation model's licence:"), width)).pack(
                anchor="w", pady=(10, 0))
            self.notice = ttk.Label(frm, justify="left", text=in_lines(notice, width - 12))
            self.notice.pack(anchor="w", padx=(12, 0), pady=(2, 0))
        btns = ttk.Frame(frm)
        btns.pack(fill="x", pady=(12, 0))
        ttk.Button(btns, text=_("Cancel"), command=self.destroy).pack(side="right")
        self.export_btn = ttk.Button(btns, text=_("Export..."), command=self.apply, default="active")
        self.export_btn.pack(side="right", padx=(0, 6))
        self.bind("<Return>", lambda _e: self.apply())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.translator.focus_set()
        _modal(self, master)

    def apply(self) -> None:
        """Export...: the name typed (spaces tidied), or none, and the dialog closed."""
        name = " ".join(self.translator_var.get().split())
        self.translators = [name] if name else []
        self.destroy()


class ExportProgressDialog(tk.Toplevel):
    """An export at work (*work*, given the stop it is to ask: `packs.export_translations`' *stop*) in a thread of
    its own, so that the window goes on meanwhile - a volume with drawn lettering takes some seconds -, as a model's
    install runs (`translator_model.InstallDialog`): the export's title (*title*), what it writes (*lines*), a moving
    bar and Cancel. Cancel, Esc and closing it ask the export to stop; it stops before anything is written
    (`packs.Stopped`; the file is written whole or not at all), and the dialog closes once the work has ended.
    ``result`` holds what the work returned, ``error`` what it raised, ``stopped`` whether it stopped as asked. The
    thread is not a daemon, and the dialog's end (the window closed under it) asks the stop too: the program ends
    once the export has stopped, never with a file half written."""

    def __init__(self, master: tk.Misc, title: str, lines: Sequence[str], work: Callable[[Callable[[], bool]], Any]):
        super().__init__(master)
        self.title(title)
        self.transient(master)
        self.resizable(False, False)
        self.result: Any = None
        self.error: BaseException | None = None
        self.stopped = False
        self._stop = threading.Event()
        self._ended: queue.Queue = queue.Queue()
        width = _text_width()
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)
        self.what = ttk.Label(frm, justify="left", text=in_lines("\n".join(lines), width))
        self.what.pack(anchor="w")
        self.bar = ttk.Progressbar(frm, mode="indeterminate", length=360)
        self.bar.pack(fill="x", pady=(10, 0))
        self.cancel_btn = ttk.Button(frm, text=_("Cancel"), command=self.cancel)
        self.cancel_btn.pack(anchor="e", pady=(12, 0))
        self.bind("<Escape>", lambda _e: self.cancel())
        self.bind("<Destroy>", self._gone, add="+")
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.cancel_btn.focus_set()
        self.worker = threading.Thread(target=self._work, args=(work,), name="taslation-export")
        _modal(self, master)
        self.bar.start(15)
        self.worker.start()
        self.after(POLL_MS, self._poll)

    def _work(self, work: Callable[[Callable[[], bool]], Any]) -> None:
        """(the export's thread) The work, and how it ended for the window's thread to read."""
        try:
            ended: tuple[str, Any] = ("done", work(self._stop.is_set))
        except packs.Stopped:
            ended = ("stopped", None)
        except BaseException as e:  # noqa: BLE001 - said by the bookshelf (`CachesDialog._export_failed`)
            ended = ("failed", e)
        self._ended.put(ended)

    def cancel(self) -> None:
        """Cancel (Esc, closing it): the export asked to stop; the dialog closes once it has."""
        self._stop.set()
        try:
            self.cancel_btn.configure(state="disabled")
        except tk.TclError:
            pass

    def _gone(self, event: Any) -> None:
        if event.widget is self:  # (the dialog itself destroyed, the window closed under it: the export stops)
            self._stop.set()

    def _poll(self) -> None:
        try:
            how, value = self._ended.get_nowait()
        except queue.Empty:
            if self.winfo_exists():
                self.after(POLL_MS, self._poll)
            return
        if how == "done":
            self.result = value
        elif how == "failed":
            self.error = value
        else:
            self.stopped = True
        self.bar.stop()
        self.destroy()


@dataclass
class PackChoice:
    """What the person chose in `PackImportDialog`: the book the file's translations go into (None: the file has
    none), the series its dictionary joins (None: it has none) and, per value the two dictionaries say otherwise, True
    to take the file's (`backup.SheetPlan.key`)."""

    book: str | None = None
    series: str | None = None
    answers: dict[tuple[str, ...], bool] = field(default_factory=dict)


class PackImportDialog(tk.Toplevel):
    """What importing *pack* (`mangamod.Pack`, read from *file*; *info* its `packs.Summary`) into *stores* would do,
    before anything is written (see the module). *books* are the books on the bookshelf, offered in the Series field's
    list; *resolve* gives the name a typed book is kept under (the store's `kept_name`); *series_of(book)* the series
    whose dictionary a book reads (`notes.sheet_key`); *series* the series the bookshelf keeps dictionaries of.
    ``choice`` is the person's `PackChoice` once Import is pressed, None otherwise."""

    def __init__(self, master: tk.Misc, stores: Any, pack: Any, info: packs.Summary, file: str, *,
                 books: Sequence[str] = (), resolve: Callable[[str], str] | None = None,
                 series_of: Callable[[str], str] | None = None, series: Sequence[str] = ()):
        super().__init__(master)
        self.stores, self.pack, self.info, self.file = stores, pack, info, file
        self.resolve = resolve or (lambda name: name)
        self.series_of = series_of or (lambda book: book)
        self.choice: PackChoice | None = None
        self.plan: packs.TranslationPlan | None = None
        self.sheet_plan: Any = None
        self.choices: list[tuple[tuple[str, ...], tk.StringVar]] = []
        self.rows: list[tuple[str, str, str]] = []
        self._replan_job: str | None = None
        self.title(_("Import from {file}").format(file=file))
        self.transient(master)
        self.width = _text_width()
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)
        self._frame = frm
        self.what = ttk.Label(frm, justify="left", text=in_lines("\n".join(summary_lines(info, file)), self.width))
        self.what.pack(anchor="w")
        self.notice: ttk.Label | None = None
        if info.license_notice:
            ttk.Label(frm, justify="left", text=in_lines(_("The file carries this notice of the translation model's licence:"), self.width)).pack(
                anchor="w", pady=(8, 0))
            self.notice = ttk.Label(frm, justify="left", text=in_lines(info.license_notice, self.width - 12))
            self.notice.pack(anchor="w", padx=(12, 0), pady=(2, 0))
        self.name_var = tk.StringVar(self, value="")
        self.fields: BookFields | None = None
        self.plan_line: ttk.Label | None = None
        if pack.has_translations:
            ttk.Label(frm, text=_("Import into:")).pack(anchor="w", pady=(12, 2))
            first = self.resolve(the_book(info, file)) if (info.book or info.title) else ""
            self.name_var.set(first)
            matches = list(dict.fromkeys([first, *books] if first else books))
            self.fields = BookFields(frm, self.name_var, series_chars=34, matches=[m for m in matches if m],
                                     resolve=self.resolve, on_commit=lambda _name: self.replan(),
                                     on_refused=lambda text: self._refused(text))
            self.fields.pack(fill="x")
            self.plan_line = ttk.Label(frm, justify="left")
            self.plan_line.pack(anchor="w", pady=(6, 0))
            self.name_var.trace_add("write", lambda *_a: self._replan_soon())
        self.series_var = tk.StringVar(self, value=clean_series(the_series(info, file)))
        self.series_box: ttk.Combobox | None = None
        self.sheet_frame: ttk.Frame | None = None
        if pack.has_dictionary:
            if not pack.has_translations:  # (else the dictionary joins the chosen book's series)
                row = ttk.Frame(frm)
                row.pack(fill="x", pady=(12, 0))
                ttk.Label(row, text=_("Series:")).pack(side="left")
                self.series_box = ttk.Combobox(row, textvariable=self.series_var, width=34,
                                               values=list(dict.fromkeys([self.series_var.get(), *series])))
                self.series_box.pack(side="left", fill="x", expand=True, padx=(6, 0))
                self.series_box.bind("<<ComboboxSelected>>", lambda _e: self.replan(), add="+")
                for key in ("<FocusOut>", "<Return>", "<KP_Enter>"):
                    self.series_box.bind(key, lambda _e: self.replan(), add="+")
            self.sheet_frame = ttk.Frame(frm)
            self.sheet_frame.pack(fill="both", expand=True, pady=(10, 0))
        self.hint_var = tk.StringVar(self, value="")  # why Import waits: the name, or a file in the way
        ttk.Label(frm, textvariable=self.hint_var, foreground=theme.colour("error"), justify="left",
                  wraplength=self.width).pack(anchor="w", pady=(6, 0))
        btns = ttk.Frame(frm)
        btns.pack(fill="x", pady=(12, 0))
        self.import_btn = ttk.Button(btns, text=_("Import"), command=self.apply, default="active")
        self.import_btn.pack(side="right")
        self.cancel_btn = ttk.Button(btns, text=_("Cancel"), command=self.cancel)
        self.cancel_btn.pack(side="right", padx=(0, 6))
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.bind("<Escape>", lambda _e: self.cancel())
        self.replan()
        self.import_btn.focus_set()
        _modal(self, master)

    # ------------------------------------------------------------------ what it would do
    def target_series(self) -> str | None:
        """The series the file's dictionary joins: the chosen book's (`notes.sheet_key`) when the file has translations
        too, else the Series field's; None when the file has no dictionary or no series is named."""
        if not self.pack.has_dictionary:
            return None
        if self.pack.has_translations:
            book = self.book()
            return self.series_of(book) if book else None
        return clean_series(self.series_var.get()) or None

    def book(self) -> str:
        """The book the translations go into, as the fields name it."""
        return " ".join(self.name_var.get().split())

    def _replan_soon(self) -> None:
        self._cancel_replan()
        self._replan_job = self.after(REPLAN_MS, self.replan)

    def _cancel_replan(self) -> None:
        if self._replan_job is not None:
            try:
                self.after_cancel(self._replan_job)
            except tk.TclError:
                pass
            self._replan_job = None

    def _refused(self, text: str) -> None:
        self.hint_var.set(refused_line(text))

    def replan(self) -> None:
        """What importing would do into the book and the series as named now (nothing written), shown; Import waits
        while there is no book, or a file of it is in the way."""
        self._cancel_replan()
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        problem = ""
        if self.pack.has_translations:
            self.plan = None
            book = self.book()
            if not book:
                said: list[str] = []
                problem = " "  # (no sentence: the empty fields say it)
            else:
                try:
                    self.plan = packs.plan_translations(self.stores, self.pack, book)
                except (BackupError, OSError) as e:
                    said, problem = [], pack_error_text(e)
                else:
                    said = plan_lines(self.plan, self.plan.target.is_file())
            assert self.plan_line is not None
            self.plan_line.configure(text=in_lines("\n".join(said), self.width))
        if self.pack.has_dictionary:
            problem = self._replan_sheet() or problem
        self.hint_var.set(problem.strip())
        self.import_btn.configure(state="disabled" if problem else "normal")

    def _replan_sheet(self) -> str:
        """The dictionary's part shown anew (its rows of values the two say otherwise among them); what keeps Import
        waiting, or ""."""
        assert self.sheet_frame is not None
        series = self.target_series()
        before = {key: var.get() for key, var in self.choices}
        for child in self.sheet_frame.winfo_children():
            child.destroy()
        self.unbind("<MouseWheel>")  # (the rows' list bound it: `ConflictRows`)
        self.choices, self.rows, self.sheet_plan = [], [], None
        if not series:
            return " "
        try:
            self.sheet_plan = packs.plan_dictionary(self.stores, self.pack, series)
        except (BackupError, OSError) as e:
            return pack_error_text(e)
        plan = self.sheet_plan
        ttk.Label(self.sheet_frame, justify="left",
                  text=in_lines(dictionary_plan_line(plan), self.width)).pack(anchor="w")
        conflicts = plan.review.conflicts if plan.review is not None else []
        if conflicts:
            ttk.Label(self.sheet_frame, justify="left", text=in_lines(_("Your series dictionaries say otherwise than the file's here; choose for each one:"), self.width)).pack(
                anchor="w", pady=(8, 4))
            keys = [plan.key(c) for c in conflicts]
            listed = ConflictRows(self, self.sheet_frame, [conflict_texts(c) for c in conflicts],
                                  [before.get(key) == "theirs" for key in keys],
                                  (_("What"), _("Yours here"), _("The file's")),
                                  (_("Keep yours"), _("Take the file's")))
            self.rows = listed.rows
            self.choices = list(zip(keys, listed.choices))
        return ""

    def answers(self) -> dict[tuple[str, ...], bool]:
        """Each value the two dictionaries say otherwise, by its key: True where the row says take the file's."""
        return {key: var.get() == "theirs" for key, var in self.choices}

    def apply(self) -> None:
        """Import: the person's choice, the dialog closed (the fields left first: a refused volume keeps it open)."""
        if self.fields is not None and not self.fields.commit():
            return
        if self._replan_job is not None:  # (the name changed since it was last counted)
            self.replan()
        if str(self.import_btn.cget("state")) == "disabled":
            return
        self.choice = PackChoice(self.book() if self.pack.has_translations else None, self.target_series(),
                                 self.answers())
        self.destroy()

    def cancel(self) -> None:
        """Cancel: nothing is imported."""
        self.choice = None
        self.destroy()

    def destroy(self) -> None:
        self._cancel_replan()
        super().destroy()


class ImportsDialog(tk.Toplevel):
    """The imports made into *book* in *language* (`packs.imports_of`, oldest first): a row each with its date, kind,
    the translators its file names, its pages and its lines. Take back... takes the one chosen back after a question
    (`packs.take_back`), says what it did on the line under the list, lists the imports again and hands the result to
    *on_taken_back*. Close (Esc) closes it."""

    def __init__(self, master: tk.Misc, stores: Any, book: str, language: str,
                 on_taken_back: Callable[[packs.TakenBack], None] | None = None):
        super().__init__(master)
        self.stores, self.book, self.language = stores, book, language
        self.on_taken_back = on_taken_back
        self.records: dict[str, packs.ImportRecord] = {}  # tree item -> the import it lists
        self.title(_("Imports of {book} ({language})").format(book=book, language=language))
        self.transient(master)
        self.width = _text_width()
        frm = ttk.Frame(self, padding=10)
        frm.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(frm, columns=("kind", "translators", "pages", "lines"), show="tree headings",
                                 height=6, selectmode="browse")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._sync(), add="+")
        self.empty_var = tk.StringVar(self, value="")
        ttk.Label(frm, textvariable=self.empty_var).pack(anchor="w", pady=(2, 0))
        self.result_var = tk.StringVar(self, value="")  # what the last Take back did
        ttk.Label(frm, textvariable=self.result_var, justify="left", wraplength=self.width).pack(anchor="w",
                                                                                             pady=(4, 0))
        btns = ttk.Frame(frm)
        btns.pack(fill="x", pady=(8, 0))
        self.back_btn = ttk.Button(btns, text=_("Take back..."), command=self.take_back, state="disabled")
        self.back_btn.pack(side="left")
        ttk.Button(btns, text=_("Close"), command=self.destroy).pack(side="right")
        self.bind("<Escape>", lambda _e: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.fill()
        _modal(self, master)

    def fill(self) -> None:
        """The list from the book's cache as it is now."""
        self.tree.delete(*self.tree.get_children())
        self.records = {}
        rows = []
        for record in packs.imports_of(self.stores, self.book, self.language):
            date, *values = import_row(record)
            item = self.tree.insert("", "end", text=date, values=values)
            self.records[item] = record
            rows.append((date, *values))
        fit_columns(self.tree, (("#0", _("Date"), ["2026-12-31"], 160), ("kind", _("Kind"), [_("Translations")], 200),
                                ("translators", _("Translator"), ["A translator's name"], 300),
                                ("pages", _("Pages"), ["9999"], 120),
                                ("lines", _("Lines"), [_("{added} added, {replaced} replaced").format(added=999, replaced=999)], 320)),
                    rows)
        self.empty_var.set("" if rows else _("No imports into {book} in {language}.").format(book=self.book,
                                                                                            language=self.language))
        self._sync()

    def chosen(self) -> packs.ImportRecord | None:
        items = self.tree.selection()
        return self.records.get(items[0]) if items else None

    def _sync(self) -> None:
        self.back_btn.configure(state="normal" if self.chosen() is not None else "disabled")

    def take_back(self) -> None:
        """Take back...: the import chosen, after the question (Cancel has the focus), taken back."""
        record = self.chosen()
        if record is None:
            return
        if not ask(self, _("Take back the import of {date}? Its lines that nothing changed since go and the lines they replaced come back; what you changed since stays.").format(
                date=record.date), no_first=True):
            return
        try:
            done = packs.take_back(self.stores, self.book, self.language, record.id)
        except BackupError:  # (taken back meanwhile: the list as it is now)
            self.fill()
            return
        except OSError as e:
            self.result_var.set(_("Could not write the file: {error}").format(error=e))
            return
        self.result_var.set(" ".join(taken_back_lines(done)))
        self.fill()
        if self.on_taken_back is not None:
            self.on_taken_back(done)


__all__ = [
    "ExportProgressDialog", "ExportTranslationsDialog", "ImportsDialog", "PackChoice", "PackImportDialog",
    "counts_line", "export_counts_line",
    "dictionary_lines", "dictionary_plan_line", "exported_dictionary_lines", "exported_lines", "import_row",
    "imported_lines", "missing_fonts_line", "pack_error_text", "plan_lines", "summary_lines", "taken_back_lines",
    "the_book", "the_language", "the_series", "unknown_language_text",
]
