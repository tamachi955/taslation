"""Export and import of a book's translations and of a series' dictionary as mangamod files (`mangamod.py`, the
format), against TASlation's stores: the caches, the annotations (the person's facts about regions and pages) and
the series sheets. Nothing here needs a window; the window's dialogs and the command line call it.

Export (`exportable`, `export_translations`, `export_dictionary`): one book in one language, or one series' sheet in
one language, per file; whatever the book has is written (every cached page with its lines, the person's facts about
its regions and pages), nothing else (no line memo, no settings, no page image, no text of the book in the original
language). A translator's name goes in only when the person types it (*translators*). The file is checked by reading
it back before it is written, all or nothing (`atomic.write_atomic`); it is not protected for this Windows user
(`protect.py`): it is made to go elsewhere.

Import (`open_pack`, then `plan_translations` / `plan_dictionary` to see what it would do, then `apply_translations`
/ `apply_dictionary`): the file is read and checked whole first (`mangamod.read_bytes`); nothing is written for a file
it refuses. Translations go into the book the person chooses (the manifest's series and volume suggest one,
`Summary.book`), in the file's language unless another is given:

* a page of the file is the book's page whose fingerprint is nearest, MATCH_WITHIN bits at most (each page of the
  book taken once), else a page added to the book (unless it would take the place of a page within
  `cache.INDEXED_WITHIN` bits that another page of the file took: left out, counted);
* within a page, a line of the file is the line here its box overlaps most (`backup.MATCH_IOU` at least, each once):
  a line a person wrote here (`CachedBubble.edited`, not one an import brought and nothing changed since) stays; any
  other is replaced, the replaced line kept under the new one (`CachedBubble.was`); a line of the file with none here
  is added. A line already there as this file brought it, or alike in everything, is left as it is (an import of the
  same file again adds nothing). Every line the import writes says where it came from (`CachedBubble.origin`,
  "import:<id>") with its seal (`cache.seal_of`); a page it adds says so too (`CachedPage.origin`);
* the person's facts about the file's regions and pages (a speaker, a kind, a remark, the formatting; a region drawn
  by hand, a place ignored, a skipped page, a reading order; the book's reading direction) are written only where
  the person has none there, and each one written is recorded in the book's annotations under the import's id
  (`BookAnnotations.imports`), as written;
* the cache's header lists the import (`BookCache.note_import`: its id, date, the translators' names, counts).

Every store file the import changes is kept beside it first as it was (``<file>.before-import.<date>.json``,
`backup._keep_copy`).

Taking an import back (`take_back`, after `imports_of`): each line of it nothing changed since goes, the line it
replaced back in its place; a line changed since (a person's edit, a translation made again) stays, as the person's
now, and is counted; a page the import added goes when none of its lines is left, else it is marked to be
translated further (`CachedPage.incomplete`); each fact it wrote goes where it is still as written, the others stay
and are counted; the import leaves the header's list and the book's record. Each file is kept beside first
(``<file>.before-undo.<date>.json``).

A dictionary joins the series' sheet as a rename joins two sheets (`annotations.compare_sheets`, `apply_review`): what
it adds is taken, and where the two say otherwise the sheet here keeps its value unless the person answers to take
the file's (`backup.SheetPlan.key`); the sheet is kept beside first. A dictionary's import is not recorded: the copy
beside is the way back.
"""

from __future__ import annotations

import copy
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

from . import backup, mangamod
from .annotations import (
    AnnotationStore, BookAnnotations, Glossary, GlossaryStore, PageAnnotations, apply_review, compare_sheets,
    import_record, series_of,
)
from .atomic import write_atomic
from .backup import NameClash, SheetPlan, _keep_copy, _LeftOut, _marks_here, _parts, _sheet_here
from .bookname import compose, split_name
from . import layers as line_layers
from .cache import INDEXED_WITHIN, BookCache, CachedBubble, CachedPage, CacheStore, language_key, seal_of
from .fingerprint import hamming
from .mangamod import (
    DICTIONARY, TRANSLATION, Fonts, FontRole, Pack, PackError, Page, Region, line_json,
)
from .regions import box_iou

MATCH_WITHIN = 16  # bits: a page of the file is the book's page this near (`bookid.AGREE_WITHIN`, a page told apart)
ASPECT_TOLERANCE = 0.12  # and of a width / height within this share of it (`BookCache.lookup`'s)
ORIGIN = "import:"  # what an import's lines' origin starts with (`CachedBubble.origin`)


# --- what can be exported -----------------------------------------------------------------------------------------

@dataclass
class Exportable:
    """Something of a book that can be exported: its translations in one *language* (*pages* and *lines* cached), or
    its series' dictionary in one *language* (*series*: the sheet's; *lines*: its terms and people)."""

    kind: str  # mangamod.TRANSLATION or mangamod.DICTIONARY
    book: str
    series: str
    language: str
    pages: int = 0
    lines: int = 0


def exportable(stores: Any, book: str) -> list[Exportable]:
    """What of *book* can be exported (*stores*: `rename.Stores`): its translations in each language it has a cache
    in, then its series' sheet in each language it has one in (`notes.sheet_key`: the sheet the book reads). Read
    only."""
    from .notes import sheet_key

    cache_store, _marks_store, sheet_store = _parts(stores)
    out: list[Exportable] = []
    series = sheet_key(sheet_store, book) if sheet_store is not None else series_of(book)
    for entry in cache_store.list():
        if entry["book"] == book:
            out.append(Exportable(TRANSLATION, book, series, entry["language"], entry["pages"], entry["bubbles"]))
    if sheet_store is not None:
        for entry in sheet_store.list():
            if entry["series"] == series and (entry["entries"] or entry["characters"] or entry["style"]):
                out.append(Exportable(DICTIONARY, book, series, entry["language"], 0,
                                      entry["entries"] + entry["characters"]))
    return out


@dataclass
class Exported:
    """What an export wrote: the file, its *kind* and *id* (`mangamod.Pack.id`), its pages, regions and lines (a
    dictionary: its people and terms), the regions left out (a box the file cannot hold), whether the person's facts
    could not be read here (*marks_left_out*: the file has the lines alone), the font families it names, the lines
    with their lettering mask (*masks*), the SVG layers written (*layers*) and those left out past the file's caps
    (*layers_left_out*), the lettering layers written with a part of the look an outline cannot carry drawn as its
    plain shape (*approximated*: a glow, a blurred shadow, the shake's ghosts, a fill of tone, lines or hatch), the
    lettering layers not made because a font they were drawn with is no longer on this computer
    (*lettering_fonts_missing*), and the lines formatted as drawn lettering that went without one because no calls
    were kept for their text and formatting as they are now (*lettering_not_kept*: their pages not lettered since,
    `Pipeline._keep_layers`)."""

    path: Path
    kind: str
    id: str = ""
    pages: int = 0
    regions: int = 0
    lines: int = 0
    left_out: int = 0
    marks_left_out: bool = False
    fonts_left_out: int = 0
    cast: int = 0
    terms: int = 0
    fonts: list[str] = field(default_factory=list)
    masks: int = 0
    layers: int = 0
    layers_left_out: int = 0
    approximated: int = 0
    lettering_fonts_missing: int = 0
    lettering_not_kept: int = 0


class Stopped(Exception):
    """An export stopped as its *stop* asked (`export_translations`), before its file was written: nothing written."""


def _stop_here(stop: Callable[[], bool] | None) -> None:
    if stop is not None and stop():
        raise Stopped()


def _today() -> str:
    return time.strftime("%Y-%m-%d")


def _write(path: Path | str, data: bytes) -> Path:
    out = Path(path)
    if out.is_dir():
        raise PackError(f"{out} is a folder; give the name of the file to write")
    write_atomic(out, data)
    return out


def _clean_line(bubble: CachedBubble) -> CachedBubble:
    """*bubble* without where it came from (`mangamod.PROVENANCE`): what a file holds of it."""
    return CachedBubble.from_json(line_json(bubble))


def _plain_note(note: Any, left_out: list[int]) -> Any:
    """A copy of the region note *note* whose formatting names a font only by a plain family name: a path or a font
    file's name the person typed on this computer is never written in a file (`mangamod.plain_family`), and is
    counted in *left_out*."""
    from dataclasses import replace

    kept = copy.deepcopy(note)
    family = mangamod.plain_family(note.style.font)
    if family != note.style.font:
        left_out[0] += 1
        kept.style = replace(note.style, font=family)
    return kept


def _plain_sheet(sheet: Glossary, left_out: list[int]) -> Glossary:
    """A copy of the series sheet *sheet* whose fonts are plain family names alone (`_plain_note`)."""
    kept = copy.deepcopy(sheet)
    family = mangamod.plain_family(sheet.style.font)
    if family != sheet.style.font:
        left_out[0] += 1
        kept.style.font = family
    for style in kept.style.lettering.values():
        family = mangamod.plain_family(style.font)
        if family != style.font:
            left_out[0] += 1
            style.font = family
    return kept


def _attach(regions: list[Region], marks: PageAnnotations, left_out: list[int],
            styles: dict[int, Any] | None = None) -> None:
    """The person's regions drawn by hand and facts of the page *marks* on the page's *regions*: each on the region its
    box overlaps most (`backup.MATCH_IOU` at least, once each), else a region of its own. *styles* gets each region's
    formatting as the person has it, by the region's id (its note's copy names a font by its family alone)."""
    for box in marks.add:
        best = max((r for r in regions if r.added is None), key=lambda r: box_iou(r.box, box), default=None)
        if best is not None and box_iou(best.box, box) >= backup.MATCH_IOU:
            best.added = box
        else:
            regions.append(Region(box=box, added=box))
    for note in marks.notes:
        best = max((r for r in regions if r.note is None), key=lambda r: box_iou(r.box, note.box), default=None)
        if best is None or box_iou(best.box, note.box) < backup.MATCH_IOU:
            best = Region(box=note.box)
            regions.append(best)
        best.note = _plain_note(note, left_out)
        if styles is not None:
            styles[id(best)] = note.style


def book_pages(cache: BookCache, marks: BookAnnotations | None, fonts_left_out: list[int] | None = None,
               styles: dict[int, Any] | None = None) -> list[Page]:
    """The pages of a book as a file holds them: every cached page in the order they were first seen, its lines and
    the person's facts about it (the annotations' page within `cache.INDEXED_WITHIN` bits, nearest first, each once),
    then the pages the person's facts alone know (a skipped page, a page marked before it was translated). A font
    that is no plain family name is left out (`_plain_note`), counted in *fonts_left_out*; *styles* gets each
    region's formatting as the person has it (`_attach`)."""
    left_out = fonts_left_out if fonts_left_out is not None else [0]
    facts = [p for p in (marks.pages if marks is not None else []) if not p.is_empty]
    used: set[int] = set()
    out: list[Page] = []
    for cached in sorted(cache.pages, key=lambda p: p.seq):
        regions = [Region(box=b.box, bubble=_clean_line(b)) for b in cached.bubbles]
        near = [(hamming(cached.fingerprint, m.fingerprint), i) for i, m in enumerate(facts) if i not in used]
        near = [(d, i) for d, i in near if d <= INDEXED_WITHIN]
        page = Page(cached.fingerprint, cached.aspect, regions, cached=True, seq=cached.seq,
                    incomplete=cached.incomplete)
        if near:
            _d, i = min(near)
            used.add(i)
            found = facts[i]
            _attach(regions, found, left_out, styles)
            page.skip, page.ignore, page.order = found.skip, list(found.ignore), list(found.order)
            if found.fingerprint != cached.fingerprint:
                page.marks_fingerprint = found.fingerprint
            if round(found.aspect, 4) != round(cached.aspect, 4):
                page.marks_aspect = found.aspect
        out.append(page)
    for i, found in enumerate(facts):
        if i in used:
            continue
        regions = []
        _attach(regions, found, left_out, styles)
        out.append(Page(found.fingerprint, found.aspect, regions, skip=found.skip, ignore=list(found.ignore),
                        order=list(found.order), cached=False, seq=len(out)))
    return out


def _sheet_of(stores: Any, book: str, language: str) -> tuple[str, Glossary | None]:
    """The series *book*'s sheet is kept under and the sheet in *language* (None: none, or it cannot be read here)."""
    from .notes import sheet_key

    _cache, _marks, sheet_store = _parts(stores)
    if sheet_store is None:
        return series_of(book), None
    series = sheet_key(sheet_store, book)
    try:
        _path, sheet = _sheet_here(sheet_store, series, language)
    except _LeftOut:
        sheet = None
    return series, sheet


def _style_of(region: Region, styles: Mapping[int, Any] | None) -> Any:
    """*region*'s formatting as the person has it (*styles*, by the region's id: `book_pages`), else its note's."""
    if styles is not None and id(region) in styles:
        return styles[id(region)]
    return region.note.style if region.note is not None else None


def _lettering_layers(pages: Sequence[Page], done: Exported, stop: Callable[[], bool] | None = None,
                      styles: Mapping[int, Any] | None = None) -> None:
    """The lettering layer of each line whose lettering the person formatted as drawn, made from the calls kept with
    it (`layers.DRAWN`, `render.layerdraw.lettering_layer`) where they were drawn for the line's text and formatting
    as they are now (*styles*: `book_pages`'), put into the line as the file is to hold it (the cache itself is not
    changed). A line whose calls name a font no longer on this computer is counted (*done*.lettering_fonts_missing)
    and goes without one; so does a line formatted as drawn with no calls kept for its text and formatting as they
    are now (*done*.lettering_not_kept: its page not lettered since the formatting was set or the text changed - set
    in an earlier version, pasted on pages not shown -), but for a line a file brought whose own lettering layer
    still fits. *stop*: asked before each layer (`Stopped`)."""
    from .render import layerdraw

    for page in pages:
        for region in page.regions:
            line = region.bubble
            if line is None:
                continue
            style = _style_of(region, styles)
            drawn = (line.layers or {}).get(line_layers.DRAWN)
            made_for = line_layers.made_for(line.text, style) if drawn or line_layers.drawn_style(style) else ""
            if not drawn or drawn["for"] != made_for:
                own = line_layers.layer(line.layers, "lettering")
                if line.text and line_layers.drawn_style(style) and not (own and own.get("for") == made_for):
                    done.lettering_not_kept += 1
                continue
            _stop_here(stop)
            try:
                item, approx = layerdraw.lettering_layer(drawn)
            except FileNotFoundError:
                done.lettering_fonts_missing += 1
                continue
            except Exception:  # (the line goes without it)
                logging.getLogger(__name__).exception("a line's lettering layer could not be made")
                continue
            if item is None:
                continue
            if approx:
                item["approx"] = approx
            region.bubble = copy.copy(line)
            region.bubble.layers = line_layers.with_layer(line.layers, item, "lettering")
    for page in pages:  # (a font named by a path: the layers of the formatting as the file gives it, `_plain_note`)
        for region in page.regions:
            _plain_for(region, _style_of(region, styles))


def _plain_for(region: Region, style: Any) -> None:
    """*region*'s layers drawn for its line's text and the formatting *style* as the person has it marked as drawn for
    the formatting its note in the file has (`mangamod.page_out` writes a layer drawn for the text and formatting as
    the file gives them), where the two differ: a font the person named by a file or a path, which the file names by
    its family alone (`_plain_note`)."""
    line = region.bubble
    plain = region.note.style if region.note is not None else None
    if line is None or not line.layers or not line.layers.get("svg") or style == plain:
        return
    was, now = line_layers.made_for(line.text, style), line_layers.made_for(line.text, plain)
    region.bubble = copy.copy(line)
    region.bubble.layers = {**line.layers, "svg": [{**i, "for": now} if i.get("for") == was else i
                                                   for i in line.layers["svg"]]}


def export_translations(stores: Any, book: str, language: str, path: Path | str,
                        translators: Iterable[str] = (), stop: Callable[[], bool] | None = None) -> Exported:
    """Write the translations of *book* in *language* to *path* as a mangamod file (*stores*: `rename.Stores`, or a
    `CacheStore` alone: then the lines alone): every cached page with its lines and the person's facts about its
    regions and pages, the series sheet's lettering fonts in the manifest, *translators* (names the person typed; none
    by default) and the translation model with the sentence its licence asks to go with its output. BackupError when
    the book has no cache in *language* or it cannot be read; TooLarge for a book larger than the format holds;
    OSError when the file cannot be written. *stop* (the window's Cancel) is asked before each lettering layer, each
    page and the writing: `Stopped` once it says so, nothing written. The file is made in memory and written whole or
    not at all (`atomic.write_atomic`)."""
    cache_store, marks_store, _sheets = _parts(stores)
    source = backup.cache_file(cache_store, book, language)
    try:
        cache = BookCache.load(source)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as e:
        raise PackError(f"the cache of {book!r} cannot be read: {e}") from None
    done = Exported(Path(path), TRANSLATION)
    marks = None
    if marks_store is not None:
        try:
            _where, marks = _marks_here(marks_store, book)
        except _LeftOut:
            done.marks_left_out = True
    fonts_left_out = [0]
    styles: dict[int, Any] = {}
    pages = book_pages(cache, marks, fonts_left_out, styles)
    _lettering_layers(pages, done, stop, styles)
    fonts = Fonts(growing=True)
    entries = []
    for ordinal, page in enumerate(pages, 1):
        _stop_here(stop)
        entry, regions_left_out = mangamod.page_out(page, ordinal, fonts)
        entries.append(entry)
        done.left_out += regions_left_out
    series, sheet = _sheet_of(stores, book, cache.language)
    roles = mangamod.role_fonts(sheet, fonts.roles)
    done.fonts_left_out = fonts_left_out[0]
    parts = split_name(book)
    work = {"series": parts.series, "volume": parts.volume, "title": cache.details.get("title", ""),
            "author": cache.details.get("author", ""), "publisher": cache.details.get("publisher", ""),
            "isbn": cache.details.get("isbn", ""), "source_language": "ja",
            "reading_direction": "ltr" if marks is not None and marks.reading_direction == "ltr" else "rtl"}
    x: dict[str, Any] = {}
    if cache.details != _details_from(work, {}):
        x["details"] = dict(cache.details)
    own = marks.own_direction if marks is not None else ""
    if own != _direction_from(work, {}):
        x["reading_direction"] = own
    done.pages = len(entries)
    done.regions = sum(len(e["regions"]) for e in entries)
    done.lines = sum(1 for e in entries for r in e["regions"] if r.get("text"))
    required = mangamod.required_fonts(roles, mangamod.styles_used(entries, roles))
    manifest = mangamod.manifest_json(
        TRANSLATION, created=_today(), work=work, language=cache.language,
        translators=[n for n in (" ".join(str(t).split()) for t in translators) if n],
        engine=mangamod.engine_name(cache.model), notice=mangamod.license_notice(cache.model), fonts=roles,
        required=required, counts={"pages": done.pages, "regions": done.regions}, x=x)
    left = [0]
    data = mangamod.write_translation(manifest, entries, left)
    done.id = mangamod.read_bytes(data, check_layers=False).id
    done.masks = sum(1 for e in entries for r in e["regions"] if "mask" in r.get("erase", {}))
    done.layers_left_out = left[0]
    done.layers = sum(len(r.get("layers", [])) for e in entries for r in e["regions"]) - left[0]
    for page in pages:
        for region in page.regions:
            line = region.bubble
            item = line_layers.layer(line.layers if line is not None else None, "lettering")
            style = region.note.style if region.note is not None else None
            if item and item.get("approx") and item.get("for") == line_layers.made_for(line.text, style):
                done.approximated += 1
    done.fonts = [f.family for f in required]
    _stop_here(stop)
    done.path = _write(path, data)
    return done


def export_dictionary(stores: Any, series: str, language: str, path: Path | str) -> Exported:
    """Write the series sheet of *series* in *language* to *path* as a mangamod file (kind "dictionary"): its people,
    terms, style guide and lettering (the fonts by family name in the manifest). BackupError when there is no such
    sheet or it cannot be read here; OSError when the file cannot be written."""
    _cache, _marks, sheet_store = _parts(stores)
    if sheet_store is None:
        raise PackError("no series sheets here")
    try:
        _where, sheet = _sheet_here(sheet_store, series, language)
    except _LeftOut:
        raise PackError(f"the series sheet of {series!r} in {language} cannot be read here") from None
    if sheet is None or sheet.is_empty:
        raise PackError(f"no series sheet of {series!r} in {language}")
    left_out = [0]
    body, fonts = mangamod.dictionary_out(_plain_sheet(sheet, left_out))
    required = mangamod.required_fonts(fonts)
    manifest = mangamod.manifest_json(DICTIONARY, created=_today(), work={"series": series, "volume": ""},
                                      language=sheet.language or language, fonts=fonts, required=required,
                                      counts={"cast": len(body["cast"]), "terms": len(body["terms"])})
    data = mangamod.write_dictionary(manifest, body)
    done = Exported(Path(path), DICTIONARY, id=mangamod.read_bytes(data).id, cast=len(body["cast"]),
                    terms=len(body["terms"]), fonts=[f.family for f in required], fonts_left_out=left_out[0])
    done.path = _write(path, data)
    return done


# --- opening a file -----------------------------------------------------------------------------------------------

@dataclass
class Summary:
    """What a file holds, for the person to see before anything is imported: its id, kinds and version, what the
    manifest says of the book (*book*: the name its series and volume make, else its title) and of the translation,
    the counts, and the font families its lettering asks for (*fonts*), those not installed on this computer among
    them (*fonts_missing*), and what reading it left out; its SVG layers taken (*layers*, each checked against the
    profile) and left out (*layers_left_out*: no such entry, or refused by the profile)."""

    id: str
    kinds: list[str]
    version: str
    generator: str
    created: str
    book: str
    series: str
    volume: str
    title: str
    language: str  # TASlation's name for it, "" for one it has none for
    language_tag: str
    translators: list[str]
    engine: str
    license_notice: str
    pages: int
    regions: int
    lines: int
    cast: int
    terms: int
    fonts: list[str]
    fonts_missing: list[str]
    pages_left_out: int
    regions_left_out: int
    fonts_left_out: int
    layers: int = 0
    layers_left_out: int = 0


def missing_fonts(families: Iterable[str], fonts_dir: Path | None = None) -> list[str]:
    """The families of *families* no font installed on this computer (or in *fonts_dir*) has, as the lettering looks
    them up (`render.fonts.resolve_font`; each a plain family name already, `textclean.font_family`)."""
    from .render.fonts import resolve_font

    return [f for f in families if not resolve_font(f, fonts_dir).path]


def summary(pack: Pack, fonts_dir: Path | None = None, check_fonts: bool = True) -> Summary:
    """What *pack* holds (`Summary`); with *check_fonts*, which of its fonts are not installed here."""
    m = pack.manifest
    series, volume, title = m.work.get("series", ""), m.work.get("volume", ""), m.work.get("title", "")
    try:
        book = compose(series, volume) or title
    except ValueError:
        book = " ".join(p for p in (series, volume) if p) or title
    families = [f.family for f in m.required_fonts]
    sheet = pack.sheet
    return Summary(id=pack.id, kinds=list(m.kinds), version=m.version, generator=m.generator, created=m.created,
                   book=book, series=series, volume=volume, title=title, language=m.language,
                   language_tag=m.language_tag, translators=list(m.translators), engine=m.engine,
                   license_notice=m.license_notice, pages=len(pack.pages), regions=pack.regions, lines=pack.lines,
                   cast=len(sheet.characters) if sheet is not None else 0,
                   terms=len(sheet.entries) if sheet is not None else 0, fonts=families,
                   fonts_missing=missing_fonts(families, fonts_dir) if check_fonts and families else [],
                   pages_left_out=pack.pages_left_out, regions_left_out=pack.regions_left_out,
                   fonts_left_out=pack.fonts_left_out, layers=pack.layers, layers_left_out=pack.layers_left_out)


def open_pack(path: Path | str) -> Pack:
    """The mangamod file at *path*, read and checked whole (`mangamod.open_file`); nothing is written. PackError
    (`mangamod.TooLarge`, `mangamod.NewerFormat`) for a file it refuses; OSError when it cannot be read."""
    return mangamod.open_file(path)


# --- importing translations ---------------------------------------------------------------------------------------

@dataclass
class TranslationPlan:
    """What importing a file's translations into *book* in *language* does (`plan_translations`) or did
    (`apply_translations`): the pages matched to the book's and added (and left out: the file's own as
    `mangamod.Pack` counts them, and those that would take the place of another), the lines added, replaced, kept as
    the person's (a line a person wrote here) and already there; the person's facts written, kept as the person's
    where theirs say otherwise, already there; *again*: the file was imported into this book before."""

    book: str
    language: str
    import_id: str
    target: Path
    again: bool = False
    pages_matched: int = 0
    pages_added: int = 0
    pages_left_out: int = 0
    lines_added: int = 0
    lines_replaced: int = 0
    lines_kept: int = 0
    lines_same: int = 0
    facts_added: int = 0
    facts_kept: int = 0
    facts_same: int = 0
    fonts_left_out: int = 0
    marks_left_out: bool = False  # the book's page information cannot be read here: the file's facts are not taken
    # (`apply_translations`) whether anything was written: an import that changes nothing writes nothing
    wrote: bool = False

    @property
    def yours(self) -> int:
        """What of the person's stays where the file says otherwise (lines and facts)."""
        return self.lines_kept + self.facts_kept

    def counts(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in ("pages_matched", "pages_added", "pages_left_out",
                                                       "lines_added", "lines_replaced", "lines_kept", "facts_added",
                                                       "facts_kept")}


def intact(bubble: CachedBubble) -> bool:
    """Whether *bubble*, a line an import wrote, is as it wrote it (`cache.seal_of`): False for a line with no seal
    and for one changed since."""
    return bool(bubble.seal) and bubble.seal == seal_of(bubble)


def _own(bubble: CachedBubble) -> bool:
    """Whether *bubble* is a line a person wrote here: marked edited, and not a line an import brought that nothing
    changed since."""
    return bubble.edited and not (bubble.origin.startswith(ORIGIN) and intact(bubble))


def _line(bubble: CachedBubble, origin: str) -> CachedBubble:
    line = _clean_line(bubble)
    line.origin = origin
    line.seal = seal_of(line)
    return line


def _under(bubble: CachedBubble) -> CachedBubble:
    """*bubble* as kept under the line that replaces it (`CachedBubble.was`): a copy, its own chain cut at
    `cache.MAX_WAS` lines."""
    from .cache import MAX_WAS

    kept = copy.deepcopy(bubble)
    link, depth = kept, 1
    while link.was is not None:
        if depth >= MAX_WAS - 1:
            link.was = None
            break
        link, depth = link.was, depth + 1
    return kept


def _nearest(pages: Sequence[CachedPage], page: Page, taken: set[int]) -> CachedPage | None:
    best: tuple[int, int] | None = None
    for i, here in enumerate(pages):
        if id(here) in taken:
            continue
        if page.aspect and here.aspect and abs(here.aspect - page.aspect) / max(here.aspect, page.aspect) \
                > ASPECT_TOLERANCE:
            continue
        d = hamming(page.fingerprint, here.fingerprint)
        if d <= MATCH_WITHIN and (best is None or d < best[0]):
            best = (d, i)
    return None if best is None else pages[best[1]]


def _merge_lines(here: CachedPage, page: Page, origin: str, plan: TranslationPlan) -> bool:
    """The file's lines of *page* into the book's page *here* (in place), as the module's docstring says; whether
    anything changed."""
    taken: set[int] = set()
    changed = False
    for region in page.regions:
        if region.bubble is None:
            continue
        line = _line(region.bubble, origin)
        best, best_iou = -1, 0.0
        for i, other in enumerate(here.bubbles):
            if i not in taken:
                iou = box_iou(other.box, line.box)  # type: ignore[arg-type]
                if iou > best_iou:
                    best, best_iou = i, iou
        if best < 0 or best_iou < backup.MATCH_IOU:
            here.bubbles.append(line)
            taken.add(len(here.bubbles) - 1)
            plan.lines_added += 1
            changed = True
            continue
        taken.add(best)
        there = here.bubbles[best]
        if (there.origin == origin and intact(there)) or line_json(there) == line_json(line):
            plan.lines_same += 1
        elif _own(there):
            plan.lines_kept += 1
        else:
            line.was = _under(there)
            here.bubbles[best] = line
            plan.lines_replaced += 1
            changed = True
    return changed


def _remember(record: dict[str, Any], name: str, item: Any) -> None:
    items = record.setdefault(name, [])
    if item not in items:
        items.append(item)


def _merge_facts(marks: BookAnnotations, page: Page, fp: str, aspect: float, record: dict[str, Any],
                 plan: TranslationPlan) -> None:
    """The person's facts of the file's *page* into the book's annotations *marks* at the page *fp*, each only where
    the person has none there, each one written recorded in *record* (`annotations.import_record`)."""
    from .annotations import _same_box

    found = marks.lookup(fp, aspect, INDEXED_WITHIN)
    had = found is not None and not found.is_empty

    def target() -> PageAnnotations:
        nonlocal found
        if found is None:
            found = PageAnnotations(fingerprint=fp, aspect=aspect)
            marks.pages.append(found)
        return found

    for region in page.regions:
        note = region.note
        if note is not None:
            there = found.note_at(note.box, backup.MATCH_IOU) if found is not None else None
            if there is None:
                target().notes.append(copy.deepcopy(note))
                _remember(record, "notes", [target().fingerprint, note.to_json()])
                plan.facts_added += 1
            elif there.to_json() == note.to_json():
                plan.facts_same += 1
            else:
                plan.facts_kept += 1
        for name, box in (("add", region.added),):
            if box is None:
                continue
            boxes = getattr(found, name) if found is not None else []
            if any(_same_box(box, b) for b in boxes):
                plan.facts_same += 1
            else:
                getattr(target(), name).append(box)
                _remember(record, name, [target().fingerprint, [round(v, 4) for v in box]])
                plan.facts_added += 1
    for box in page.ignore:
        if found is not None and any(_same_box(box, b) for b in found.ignore):
            plan.facts_same += 1
        else:
            target().ignore.append(box)
            _remember(record, "ignore", [target().fingerprint, [round(v, 4) for v in box]])
            plan.facts_added += 1
    if page.skip:
        if found is not None and found.skip:
            plan.facts_same += 1
        elif had:
            plan.facts_kept += 1
        else:
            target().skip = True
            _remember(record, "skip", target().fingerprint)
            plan.facts_added += 1
    if page.order:
        mine = found.order if found is not None else []
        if [list(b) for b in mine] == [list(b) for b in page.order]:
            plan.facts_same += 1
        elif mine:
            plan.facts_kept += 1
        else:
            target().order = list(page.order)
            _remember(record, "order", [target().fingerprint, [[round(v, 4) for v in b] for b in page.order]])
            plan.facts_added += 1


def _details_from(work: dict[str, str], x: dict[str, Any]) -> dict[str, str]:
    """The cache's header details (`cache.DETAIL_FIELDS`) a file's manifest gives: its ``x-taslation`` ones where it
    has them, else the work's title, author, publisher and ISBN."""
    from .cache import DETAIL_FIELDS, clean_detail

    raw = x.get("details") if isinstance(x.get("details"), dict) else \
        {k: work.get(k, "") for k in ("title", "author", "publisher", "isbn")}
    return {k: v for k in DETAIL_FIELDS if (v := clean_detail(k, raw.get(k)))}


def _direction_from(work: dict[str, str], x: dict[str, Any]) -> str:
    """The book's own reading direction a file's manifest gives ("" for none of its own: right to left)."""
    own = x.get("reading_direction")
    if own in ("", "rtl", "ltr"):
        return own
    return "ltr" if work.get("reading_direction") == "ltr" else ""


def _merge(cache: BookCache, marks: BookAnnotations | None, pack: Pack, plan: TranslationPlan) -> dict[str, Any]:
    """The file *pack*'s translations into the book's *cache* and annotations *marks* (in memory), counted in *plan*;
    returns the record of what it wrote into *marks* (`annotations.import_record`)."""
    origin = ORIGIN + pack.id
    record = import_record(marks.imports.get(pack.id)) if marks is not None else {}
    plan.again = any(e["id"] == pack.id for e in cache.imports) or (marks is not None and pack.id in marks.imports)
    plan.pages_left_out = pack.pages_left_out
    plan.fonts_left_out = pack.fonts_left_out
    here = list(cache.pages)
    taken: set[int] = set()
    for page in pack.pages:
        match = _nearest(here, page, taken)
        if match is not None:
            taken.add(id(match))
            plan.pages_matched += 1
            if _merge_lines(match, page, origin, plan):
                cache.add(match, 0)
            fp, aspect = match.fingerprint, match.aspect
        elif any(hamming(p.fingerprint, page.fingerprint) <= INDEXED_WITHIN for p in cache.pages):
            plan.pages_left_out += 1  # (it would take the place of a page another of the file's took)
            continue
        elif page.cached:
            plan.pages_added += 1
            lines = [_line(r.bubble, origin) for r in page.regions if r.bubble is not None]
            cache.add(CachedPage(page.fingerprint, page.aspect, lines, seq=page.seq, incomplete=page.incomplete,
                                 origin=origin))
            plan.lines_added += len(lines)
            fp = page.marks_fingerprint or page.fingerprint
            aspect = page.marks_aspect if page.marks_aspect is not None else page.aspect
        else:  # a page the person's facts alone know: the book's page of facts it is, else one added
            fp = page.marks_fingerprint or page.fingerprint
            aspect = page.marks_aspect if page.marks_aspect is not None else page.aspect
            found = marks.lookup(fp, aspect, MATCH_WITHIN) if marks is not None else None
            if marks is None:
                plan.pages_left_out += 1
                continue
            if found is not None:
                plan.pages_matched += 1
                fp, aspect = found.fingerprint, found.aspect
            else:
                plan.pages_added += 1
        if marks is not None:
            _merge_facts(marks, page, fp, aspect, record, plan)
    if marks is not None:
        own = _direction_from(pack.manifest.work, pack.manifest.x)
        if own:
            if marks.own_direction == own:
                plan.facts_same += 1
            elif marks.own_direction:
                plan.facts_kept += 1
            else:
                marks.reading_direction = own
                record["direction"] = own
                plan.facts_added += 1
    if not cache.details:
        details = _details_from(pack.manifest.work, pack.manifest.x)
        if details:
            cache.set_details(**details)
    return record


def _entry(pack: Pack, plan: TranslationPlan) -> dict[str, Any]:
    m = pack.manifest
    return {"id": pack.id, "kind": TRANSLATION, "date": _today(), "translators": list(m.translators),
            "engine": m.engine, "language": m.language_tag, "series": m.work.get("series", ""),
            "volume": m.work.get("volume", ""), "title": m.work.get("title", ""), "counts": plan.counts()}


def _language(pack: Pack, language: str | None) -> str:
    chosen = language or pack.manifest.language
    if not chosen:
        raise PackError(f"the file's language ({pack.manifest.language_tag}) is none TASlation translates into; "
                        f"choose the language to import it as")
    return chosen


def _cache_target(store: CacheStore, book: str, language: str) -> Path:
    try:
        return store.path_for(book, language)
    except FileExistsError as e:
        raise NameClash(str(e)) from None


def _book_marks_new(path: Path, book: str) -> BookAnnotations:
    """New annotations of *book* as `AnnotationStore.open` makes them (a book of a series follows it)."""
    marks = BookAnnotations(path, book)
    if series_of(book):
        marks.follows_series, marks.own_areas = True, None
    return marks


def _book_now(stores: Any, pack: Pack, book: str, language: str, plan: TranslationPlan,
              writing: bool) -> tuple[BookCache, BookAnnotations | None]:
    """The cache of *book* in *language* and its annotations as an import into them starts from: opened from the
    stores when *writing* (`CacheStore.open`, `AnnotationStore.open`), else read without a change anywhere (a new
    empty one where there is none). Annotations that cannot be read here are left as they are, and none (the file's
    facts are not taken: *plan.marks_left_out*)."""
    cache_store, marks_store, _sheets = _parts(stores)
    if writing:
        cache = cache_store.open(book, pack.manifest.engine or "import", language)
    else:
        try:
            cache = BookCache.load(plan.target)
            if cache.owner != (book, language_key(language)):
                raise ValueError("another book's")
        except (FileNotFoundError, ValueError):
            cache = BookCache(plan.target, book, pack.manifest.engine or "import", language)
    if marks_store is None:
        return cache, None
    try:
        where, marks = _marks_here(marks_store, book)
    except _LeftOut:
        plan.marks_left_out = True
        return cache, None
    if writing:
        return cache, marks_store.open(book)
    return cache, marks if marks is not None else _book_marks_new(where or Path(), book)


def plan_translations(stores: Any, pack: Pack, book: str, language: str | None = None) -> TranslationPlan:
    """What importing *pack*'s translations into *book* in *language* (None: the file's) would do, nothing written
    (see the module's docstring). PackError when the file holds no translations or its language is none TASlation
    has (and none is given); NameClash when the book's file names both hold other books."""
    if not pack.has_translations:
        raise PackError("the file holds no translations")
    language = _language(pack, language)
    plan = TranslationPlan(book, language, pack.id, _cache_target(_parts(stores)[0], book, language))
    cache, marks = _book_now(stores, pack, book, language, plan, writing=False)
    _merge(cache, marks, pack, plan)
    return plan


def apply_translations(stores: Any, pack: Pack, book: str, language: str | None = None) -> TranslationPlan:
    """Import *pack*'s translations into *book* in *language* (None: the file's), as `plan_translations`, made again
    on the files as they are now, says; each file changed is kept beside first (``.before-import.<date>``), and an
    import that changes nothing writes nothing (*wrote*). Returns what was done. NameClash, and nothing written, when
    a file it would write holds another book; OSError when a file cannot be written."""
    if not pack.has_translations:
        raise PackError("the file holds no translations")
    language = _language(pack, language)
    _cache_store, marks_store, _sheets = _parts(stores)
    plan = TranslationPlan(book, language, pack.id, _cache_target(_parts(stores)[0], book, language))
    if marks_store is not None:
        try:
            marks_store.path_for(book)
        except FileExistsError as e:
            raise NameClash(str(e)) from None
    cache, marks = _book_now(stores, pack, book, language, plan, writing=True)
    before = json_of(marks)
    record = _merge(cache, marks, pack, plan)
    marks_changed = marks is not None and json_of(marks) != before
    if not (cache.dirty or marks_changed):
        return plan
    cache.note_import(_entry(pack, plan))
    _keep_copy(cache.path)
    cache.save()
    if marks is not None and marks_changed:
        marks.imports[pack.id] = record
        _keep_copy(marks.path)
        marks.save()
    plan.wrote = True
    return plan


def json_of(marks: BookAnnotations | None) -> Any:
    """What a book's annotations file would hold (its date aside): to tell whether an import changed it."""
    if marks is None:
        return None
    return {k: v for k, v in marks.to_json().items() if k != "updated"}


# --- the imports made, and taking one back ------------------------------------------------------------------------

@dataclass
class ImportRecord:
    """An import made into a book's cache in one language, as the header lists it (`BookCache.note_import`)."""

    id: str
    kind: str = TRANSLATION
    date: str = ""
    translators: list[str] = field(default_factory=list)
    engine: str = ""
    language: str = ""
    series: str = ""
    volume: str = ""
    title: str = ""
    counts: dict[str, int] = field(default_factory=dict)


def imports_of(stores: Any, book: str, language: str) -> list[ImportRecord]:
    """The imports made into *book*'s cache in *language*, oldest first; read only ([] for a book with no cache
    there, or one that cannot be read)."""
    cache_store, _marks, _sheets = _parts(stores)
    try:
        cache = BookCache.load(cache_store.path_for(book, language))
    except (OSError, ValueError, FileExistsError):
        return []
    if cache.owner != (book, language_key(language)):
        return []
    return [ImportRecord(**{k: copy.deepcopy(v) for k, v in e.items() if k in ImportRecord.__dataclass_fields__})
            for e in cache.imports]


@dataclass
class TakenBack:
    """What taking an import back did (`take_back`): lines removed, lines put back (the ones an import's line had
    replaced), lines kept (changed since: the person's now), pages dropped (none of their lines left), pages to be
    translated further, facts removed and facts kept (changed since)."""

    import_id: str
    lines_removed: int = 0
    lines_restored: int = 0
    lines_kept: int = 0
    pages_dropped: int = 0
    pages_to_translate: int = 0
    facts_removed: int = 0
    facts_kept: int = 0


def _keep_before_undo(path: Path) -> None:
    """A dated copy of the store file at *path* beside it before taking an import back changes it (as
    `backup._keep_copy`, under ``.before-undo``)."""
    from . import protect

    if path.is_file():
        copy_path = path.with_suffix(time.strftime(".before-undo.%Y%m%d-%H%M%S.json"))
        if not copy_path.exists():
            write_atomic(copy_path, protect.protected(path.read_bytes()))


def _unlinked(bubble: CachedBubble, origin: str) -> bool:
    """*bubble*'s chain of replaced lines without the lines of the import *origin* that nothing changed (each takes
    the place of the line it had replaced); whether anything was taken out."""
    changed = False
    link = bubble
    while link.was is not None:
        under = link.was
        if under.origin == origin and intact(under):
            link.was = under.was
            changed = True
            continue
        link = under
    return changed


def take_back(stores: Any, book: str, language: str, import_id: str) -> TakenBack:
    """Take the import *import_id* (`imports_of`) back from *book* in *language*, as the module's docstring says.
    PackError when the book has no such import; OSError when a file cannot be written."""
    cache_store, marks_store, _sheets = _parts(stores)
    path = _cache_target(cache_store, book, language)
    if not path.is_file():
        raise PackError(f"no cache for {book!r} in {language}")
    cache = cache_store.open(book, "import", language)
    marks = marks_store.open(book) if marks_store is not None else None
    if not any(e["id"] == import_id for e in cache.imports) and not (marks is not None and import_id in marks.imports):
        raise PackError(f"{book!r} in {language} has no import {import_id!r} (see the list of its imports)")
    origin = ORIGIN + import_id
    done = TakenBack(import_id)
    for page in list(cache.pages):
        kept: list[CachedBubble] = []
        changed = removed = False
        for bubble in page.bubbles:
            if bubble.origin == origin and intact(bubble):
                changed = True
                if bubble.was is not None:
                    kept.append(bubble.was)
                    done.lines_restored += 1
                else:
                    removed = True
                    done.lines_removed += 1
                continue
            if bubble.origin == origin:
                bubble.origin, bubble.seal, bubble.was = "", "", None
                done.lines_kept += 1
                changed = True
            elif _unlinked(bubble, origin):
                changed = True
            kept.append(bubble)
        if page.origin == origin:
            if not kept:
                cache.remove(page.fingerprint, 0)
                done.pages_dropped += 1
                continue
            page.origin = ""
            if removed and not page.incomplete:
                page.incomplete = True
                done.pages_to_translate += 1
            changed = True
        if changed:
            page.bubbles = kept
            cache.add(page, 0)
    cache.drop_import(import_id)
    _keep_before_undo(cache.path)
    cache.save()
    if marks is not None and import_id in marks.imports:
        record = marks.imports.pop(import_id)
        _take_facts_back(marks, record, done)
        _keep_before_undo(marks.path)
        marks.save()
    return done


def _page_at(marks: BookAnnotations, fp: str) -> PageAnnotations | None:
    return next((p for p in marks.pages if p.fingerprint == fp), None)


def _take_facts_back(marks: BookAnnotations, record: dict[str, Any], done: TakenBack) -> None:
    from .annotations import RegionNote

    for fp, raw in record.get("notes", []):
        page = _page_at(marks, fp)
        note = RegionNote.from_json(raw)
        there = next((n for n in page.notes if n.to_json() == note.to_json()), None) if page is not None else None
        if there is not None:
            page.notes.remove(there)  # type: ignore[union-attr]
            done.facts_removed += 1
        else:
            done.facts_kept += 1
    for name in ("add", "ignore"):
        for fp, box in record.get(name, []):
            page = _page_at(marks, fp)
            boxes = getattr(page, name) if page is not None else []
            there = next((b for b in boxes if [round(v, 4) for v in b] == box), None)
            if there is not None:
                boxes.remove(there)
                done.facts_removed += 1
            else:
                done.facts_kept += 1
    for fp in record.get("skip", []):
        page = _page_at(marks, fp)
        if page is not None and page.skip:
            page.skip = False
            done.facts_removed += 1
        else:
            done.facts_kept += 1
    for fp, order in record.get("order", []):
        page = _page_at(marks, fp)
        if page is not None and [[round(v, 4) for v in b] for b in page.order] == order:
            page.order = []
            done.facts_removed += 1
        else:
            done.facts_kept += 1
    if "direction" in record:
        if marks.own_direction == record["direction"]:
            marks.reading_direction = ""
            done.facts_removed += 1
        else:
            done.facts_kept += 1


# --- importing a dictionary ---------------------------------------------------------------------------------------

@dataclass
class DictionaryResult:
    """What importing a dictionary did: the sheet added (none was there) or joined, the items the join added, the
    conflicts where the file's value was taken and those kept as the person's."""

    series: str
    language: str
    added: bool = False
    joined: bool = False
    terms: int = 0
    taken: int = 0
    kept: int = 0
    fonts_left_out: int = 0


def plan_dictionary(stores: Any, pack: Pack, series: str | None = None, language: str | None = None) -> SheetPlan:
    """What importing *pack*'s dictionary as the sheet of *series* (None: the file's) in *language* (None: the
    file's) would do, nothing written: a `backup.SheetPlan` (new, same, or joining the sheet here with its
    conflicts, each answered "keep mine" until the person says otherwise). PackError when the file holds no
    dictionary, or no series is named; NameClash when the series' file names both hold other series."""
    from .bookname import clean_series

    if pack.sheet is None:
        raise PackError("the file holds no dictionary")
    language = _language(pack, language)
    series = clean_series(series if series is not None else pack.sheet.series)
    if not series:
        raise PackError("the file names no series; choose the series to import its dictionary into")
    _cache, _marks, sheet_store = _parts(stores)
    if sheet_store is None:
        raise PackError("no series sheets here")
    try:
        target = sheet_store.path_for(series, language)
    except FileExistsError as e:
        raise NameClash(str(e)) from None
    try:
        _where, here = _sheet_here(sheet_store, series, language)
    except _LeftOut:
        here = None
    theirs = _sheet_for(pack, series, language)
    review = None if here is None else compare_sheets(here, theirs)
    return SheetPlan(series, language, 0, target, review, here)


def _sheet_for(pack: Pack, series: str, language: str) -> Glossary:
    assert pack.sheet is not None
    sheet = copy.deepcopy(pack.sheet)
    sheet.series, sheet.language = series, language
    return sheet


def apply_dictionary(stores: Any, pack: Pack, series: str | None = None, language: str | None = None,
                     answers: Mapping[tuple[str, ...], bool] | None = None) -> DictionaryResult:
    """Import *pack*'s dictionary as `plan_dictionary`, made again on the files as they are now, says: added where the
    series has no sheet in *language*, else joined (*answers*: a conflict's key, `backup.SheetPlan.key`, to True for
    "take the file's"; any other keeps the sheet's value), the sheet kept beside first. OSError when it cannot be
    written."""
    plan = plan_dictionary(stores, pack, series, language)
    result = DictionaryResult(plan.series, plan.language, fonts_left_out=pack.fonts_left_out)
    if plan.review is None or plan.here is None:
        sheet = _sheet_for(pack, plan.series, plan.language)
        sheet.path = plan.target
        sheet.save()
        result.added = True
        return result
    if plan.state == "same":
        return result
    for c in plan.review.conflicts:
        c.take = bool((answers or {}).get(plan.key(c), False))
    counts = apply_review(plan.review, plan.here)
    _keep_copy(plan.target)
    plan.here.path = plan.target
    plan.here.save()
    result.joined = True
    result.terms, result.taken = counts["terms"], counts["taken"]
    result.kept = len(plan.review.conflicts) - counts["taken"]
    return result


__all__ = [
    "ASPECT_TOLERANCE", "DictionaryResult", "Exportable", "Exported", "ImportRecord", "MATCH_WITHIN", "Stopped",
    "Summary",
    "TakenBack", "TranslationPlan", "apply_dictionary", "apply_translations", "book_pages", "export_dictionary",
    "export_translations", "exportable", "imports_of", "intact", "missing_fonts", "open_pack", "plan_dictionary",
    "plan_translations", "summary", "take_back",
]
