"""mangamod: an open file format for the translations of a book's pages and for a series' dictionary, and its mapping
to what TASlation keeps (the cache's lines, the person's facts about regions and pages, the series sheet).

A ``.mangamod`` file is a ZIP archive (entries stored or deflated) whose first entry is ``mimetype``, stored, holding
exactly ``application/vnd.mangamod+zip``; then ``manifest.json``, and by its kind either ``pages/0001.json``,
``pages/0002.json`` ... (translations: one entry per page, in reading order as known) or ``dictionary.json`` (a series'
dictionary). Everything is UTF-8 JSON (RFC 8259: no NaN, no Infinity), unencrypted, meant to be read and edited by
hand and by other programs; docs/MANGAMOD.md describes it field by field. No page image, no font file and no text of
the book in the original language is ever in it; a font is named by its family, never carried.

Positions are whole numbers, 1/10000 of the page's content box (the page as drawn, without the viewer's margins), x of
its width and y of its height, from its top left; lengths 1/10000 of its height; angles degrees, clockwise. TASlation's
own positions are fractions of that box (`fingerprint.PageUnit.normalize`) kept with four decimals, so they travel
exactly. A page is found by its fingerprint (``dhash16+ahash8``, 320 bits, `fingerprint.py`).

Reading (`read_bytes`, `open_file`) trusts nothing in the file and builds everything before anything is written:
the file at most MAX_FILE bytes, at most MAX_ENTRIES entries, no entry whose name is a path (``..``, a drive, a
leading slash, a NUL), no two of one name, the first entry ``mimetype`` as above; only the entries named above are
read (any other is never opened nor unpacked: a later kind's, a program's own), each at most MAX_ENTRY bytes unpacked
and all of them MAX_INFLATED; JSON with no duplicate key and no number that is not finite; at most MAX_PAGES pages
of MAX_REGIONS regions, MAX_TEXT characters in any text, MAX_POINTS points in an outline. A manifest whose
``version`` has a major number above 1 is refused as a newer program's (`NewerFormat`). Keys this version does not
know are ignored (a later kind's fields, ``lines``, ``panels``, a program's own ``x-...``), and so is a kind it does
not know: such a file opens, and what it holds of translations or a dictionary is what an import takes. Every string
is cleaned as one from a file made elsewhere (`textclean.clean_incoming`: no control character but a translation's
tabs and line breaks, no format character but the joiners Hindi and Bengali need, no half character); every font
family name must be a plain family name (`textclean.font_family`: a path, a font file's name and the like are left
out, the rest of their line taken, and counted).

What TASlation keeps that has no field of the format's own travels under the key ``x-taslation`` (a region's, a
page's, the manifest's, the dictionary's), as the difference between what TASlation keeps and what reading the
format's fields alone gives (`_diff`): a file of another program has none, and one whose fields were changed by hand
since TASlation wrote them has one that no longer fits them, which is then left aside (`region_in`: the format's
fields alone are read). So a file TASlation wrote reads back into exactly what TASlation kept, and any other file
into what its fields say.

The mapping is in one place each way: `_neutral_of` (a region as TASlation keeps it -> the format's fields) and
`_region_of` (the format's fields -> a region as TASlation keeps it), `page_out` / `page_in` around them, and
`dictionary_out` / `dictionary_in` for the series sheet. A field added to the format later is added there.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import io
import json
import math
import re
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from . import backup, layers as line_layers
from .annotations import (
    ERASE_GROWS, ERASE_ONLY, LETTER_SPACINGS, LETTERING_KINDS, MAX_CHARACTERS, MAX_NOT_NAMES, MAX_TERMS, PAGE_HEIGHTS,
    STYLE_SIZES, CharacterSheet, Glossary, GlossaryEntry, HONORIFIC_POLICIES, LetteringStyle, RegionNote, RegionStyle,
    StyleGuide, effects_code,
)
from .cache import CachedBubble, NBox
from .fingerprint import FINGERPRINT_HEX_LEN
from .locate_large import checked
from .regions import box_iou
from .speakers import MARK as SPEAKER_MARK, is_unnamed
from .subjects import known as known_subject
from .textclean import clean_incoming, clean_text, font_family

MIMETYPE = "application/vnd.mangamod+zip"
SUFFIX = ".mangamod"
FORMAT = "mangamod"
VERSION = "1.0"  # the version this one writes; it reads every 1.x
TRANSLATION = "translation"
DICTIONARY = "dictionary"
X = "x-taslation"  # the key of what TASlation keeps that the format has no field for
UNIT = 10_000  # a position or a length in the file: this many to the page's content box (its width, its height)
COORD_RANGE = (-10_000, 20_000)  # a position may lie this far outside the page (the cache keeps such boxes)
OWN_ERASES = ("fill", "inpaint")  # the erases the format names that a person may set on a region (and "none")
FINGERPRINT_KIND = "dhash16+ahash8"
FINGERPRINT_NOTE = {"kind": FINGERPRINT_KIND, "bits": 320, "of": "page content box, grey"}
UNITS_NOTE = {"position": "1/10000 of the page's content box: x of its width, y of its height, from its top left",
              "length": "1/10000 of the content box's height", "angle": "degrees clockwise"}

MAX_FILE = 32 << 20
MAX_ENTRY = 8 << 20
MAX_INFLATED = 64 << 20  # all the entries read, unpacked
MAX_ENTRIES = 10_000
MAX_PAGES = 2_000
MAX_REGIONS = 500
MAX_TEXT = backup.MAX_TEXT
MAX_POINTS = backup.MAX_POINTS
MAX_FLAGS = backup.MAX_FLAGS
MAX_LIST = 10_000  # any other list
MAX_FINGERPRINTS = 16
MAX_FONTS = 200  # roles in the fonts' map, entries of the required fonts
MAX_ADDRESSES = 200  # how one person of the cast calls others
NAME_LIMIT = 200  # characters of a name in the manifest (the series, a translator, a font's source)

# the kinds of region the format names; TASlation keeps fewer (`annotations.REGION_KINDS`)
KINDS = ("speech", "thought", "shout", "whisper", "narration", "caption", "sfx", "sign", "handwriting", "title",
         "credit", "note")
ROLES = ("speech", "thought", "shout", "narration", "sfx", "sign", "hand")  # the font roles the format names
GENERIC = {"speech": "comic", "thought": "comic", "shout": "comic", "narration": "comic", "sfx": "display",
           "sign": "sans", "hand": "hand"}
BY = ("person", "machine", "machine-edited")
WRITING_MODES = ("horizontal-tb", "vertical-rl", "vertical-lr", "sideways-rl", "sideways-lr")
ALIGNMENTS = ("start", "center", "end", "justify")
ORIENTATIONS = ("upright", "sideways")
SCALE_RANGE = (0.5, 3.0)  # a run's size as a multiple of the region's

# TASlation's target languages (`ui.constants.LANGUAGES`) and their BCP 47 tags
LANGUAGE_TAGS = {
    "English": "en", "Spanish": "es", "Portuguese (Brazil)": "pt-BR", "French": "fr", "German": "de", "Italian": "it",
    "Russian": "ru", "Polish": "pl", "Dutch": "nl", "Turkish": "tr", "Indonesian": "id", "Vietnamese": "vi",
    "Thai": "th", "Chinese (Simplified)": "zh-Hans", "Chinese (Traditional)": "zh-Hant", "Korean": "ko",
    "Arabic": "ar", "Hebrew": "he", "Hindi": "hi", "Bengali": "bn",
}
# tags read as one of them as well
_MORE_TAGS = {"pt": "Portuguese (Brazil)", "zh": "Chinese (Simplified)", "zh-cn": "Chinese (Simplified)",
              "zh-sg": "Chinese (Simplified)", "zh-hans-cn": "Chinese (Simplified)", "zh-tw": "Chinese (Traditional)",
              "zh-hk": "Chinese (Traditional)", "zh-mo": "Chinese (Traditional)", "zh-hant-tw": "Chinese (Traditional)",
              "iw": "Hebrew", "in": "Indonesian"}

# a PLaMo model's licence asks, when its translations are given to someone or made public for training or in a form
# usable for training, that the recipients be told that a model trained on them falls under it
# (`translator_install.PLAMO_TERMS`, article 5 (4) as revised on November 17, 2026); every mangamod file of PLaMo's
# translations carries it
PLAMO_NOTICE = ("Machine translation made with {name} (PLaMo Community License: {url}). A model trained on these "
                "translations falls under that licence.")


class PackError(backup.BackupError):
    """A file this version cannot take as a mangamod file, with a sentence that says why (a ValueError, as the
    earlier encrypted export's errors are)."""


class TooLarge(PackError, backup.TooLarge):
    """A file, or something in it, larger than TASlation reads (or writes)."""


class NewerFormat(PackError, backup.UnreadableExport):
    """A file of a later major version of the format, which this version cannot read."""


def language_tag(language: str) -> str:
    """The BCP 47 tag of TASlation's target language *language*; "und" for one it does not know."""
    key = language.strip().casefold()
    return next((tag for name, tag in LANGUAGE_TAGS.items() if name.casefold() == key), "und")


def language_name(tag: Any) -> str:
    """TASlation's target language for the BCP 47 tag *tag* (letter case aside; a region subtag it does not know
    falls back to the language); "" for one it has none for, "und" among them."""
    if not isinstance(tag, str):
        return ""
    key = tag.strip().replace("_", "-").casefold()
    for name, known in LANGUAGE_TAGS.items():
        if known.casefold() == key:
            return name
    if key in _MORE_TAGS:
        return _MORE_TAGS[key]
    primary = key.split("-", 1)[0]
    if primary == "zh" and ("-hant" in key or key.endswith(("-tw", "-hk", "-mo"))):
        return "Chinese (Traditional)"
    matches = [name for name, known in LANGUAGE_TAGS.items() if known.split("-", 1)[0].casefold() == primary]
    return matches[0] if matches else _MORE_TAGS.get(primary, "")


def license_notice(model: str) -> str:
    """The sentence the licence of the translation model *model* (an id or a name, as a cache's header keeps it) asks
    to go with its translations; "" for a model whose licence asks none (or one TASlation does not know)."""
    from .translate.models import PLAMO, by_id
    from .translator_install import PLAMO_LICENCE_URLS

    known = by_id(model)
    if known is PLAMO or (model or "").strip() == PLAMO.display_name:
        return PLAMO_NOTICE.format(name=PLAMO.display_name, url=PLAMO_LICENCE_URLS[0])
    return ""


def engine_name(model: str) -> str:
    """What the manifest calls the translation model *model* (a cache's): its name as TASlation shows it, else as
    kept."""
    from .translate.models import by_id

    known = by_id(model)
    return known.display_name if known is not None else clean_text(model, NAME_LIMIT)


# --- TASlation's side: a page and its regions as the stores keep them ---------------------------------------------

@dataclass
class Region:
    """One region of a page as TASlation keeps it, wherever that is: its line in the cache (*bubble*: its
    translation, outline and marks), the person's facts about it (*note*: speaker, kind, subject, a remark, the
    formatting), and the box the person drew for it (*added*: a region no detector finds). *box* is where it is: the
    line's box, else the drawn box, else the note's."""

    box: NBox
    bubble: CachedBubble | None = None
    note: RegionNote | None = None
    added: NBox | None = None


@dataclass
class Page:
    """One page as TASlation keeps it: its fingerprint and aspect (the cache's), its regions in the cache's order and
    then those the person's facts alone know, whether it is skipped, the places the person had ignored, the reading
    order the person set (boxes in order; [] none), whether the cache has it (*cached*), its sequence number
    (-1: none yet) and whether it is to be translated further (*incomplete*), and where the person's facts sit under
    another fingerprint or aspect of the same page (*marks_fingerprint*, *marks_aspect*; "" and None: the page's)."""

    fingerprint: str
    aspect: float
    regions: list[Region] = field(default_factory=list)
    skip: bool = False
    ignore: list[NBox] = field(default_factory=list)
    order: list[NBox] = field(default_factory=list)
    cached: bool = True
    seq: int = -1
    incomplete: bool = False
    marks_fingerprint: str = ""
    marks_aspect: float | None = None


@dataclass
class FontRole:
    """What the manifest's map of fonts says of one role: the family names wanted, first the most (*families*), the
    kind of face to fall back on (*generic*), the weight (100-900) and italic where they are set."""

    families: list[str] = field(default_factory=list)
    generic: str = ""
    weight: int | None = None
    italic: bool | None = None

    def to_json(self) -> dict[str, Any]:
        d: dict[str, Any] = {"families": list(self.families)}
        if self.generic:
            d["generic"] = self.generic
        if self.weight is not None:
            d["weight"] = self.weight
        if self.italic is not None:
            d["italic"] = self.italic
        return d


@dataclass
class RequiredFont:
    """A font family the file's lettering asks for (``required_fonts``): its *styles* ("regular", "bold", "italic",
    "bold italic"), the *roles* that use it, what the writer knew of it (*version*, *license*, *source*: plain text,
    never fetched) and whether only it will do (*needed*: "exact") or another may stand in ("preferred")."""

    family: str
    styles: list[str] = field(default_factory=list)
    roles: list[str] = field(default_factory=list)
    version: str = ""
    license: str = ""
    source: str = ""
    needed: str = "preferred"

    def to_json(self) -> dict[str, Any]:
        return {"family": self.family, "styles": list(self.styles), "roles": list(self.roles),
                "version": self.version, "license": self.license, "source": self.source, "needed": self.needed}


class Fonts:
    """The roles a file's regions are lettered in and the family names behind them (the manifest's ``fonts``). A role
    is one of ROLES, or a family a region's own formatting names (`RegionStyle.font`), which gets a role of its own
    named after it (``family:<name>`` when the name is a role's). *growing*: a role is made for a family not met yet
    (writing); else a family with no role here has none (reading)."""

    def __init__(self, roles: dict[str, FontRole] | None = None, growing: bool = False) -> None:
        self.roles: dict[str, FontRole] = dict(roles or {})
        self.growing = growing

    def role_for(self, family: str) -> str:
        for role, entry in self.roles.items():
            if role not in ROLES and entry.families and entry.families[0] == family:
                return role
        if not self.growing:
            return ""
        role = f"family:{family}" if family.casefold() in ROLES else family
        self.roles[role] = FontRole([family], "comic")
        return role

    def family_for(self, role: str) -> str:
        """The family a region of *role* is lettered in by its own formatting: the first of a role of a family's;
        "" for one of ROLES (the series sheet's lettering) and for a role the map does not have."""
        if role in ROLES:
            return ""
        entry = self.roles.get(role)
        return entry.families[0] if entry is not None and entry.families else ""

    def use(self, role: str) -> None:
        """Mark *role* as one a region is lettered in (writing: a role of ROLES gets an entry too)."""
        if role and role not in self.roles and self.growing:
            self.roles[role] = FontRole([], GENERIC.get(role, "comic"))


# --- the conversions of one region --------------------------------------------------------------------------------

_KIND_OUT = {"speech": "speech", "thought": "thought", "shout": "shout", "narration": "narration", "sfx": "sfx",
             "handwritten": "handwriting"}
_KIND_IN = {"thought": "thought", "shout": "shout", "narration": "narration", "caption": "narration",
            "handwriting": "handwritten"}
_ROLE_OF_KIND = {"thought": "thought", "shout": "shout", "narration": "narration", "sfx": "sfx", "handwritten": "hand"}
_KIND_OF_ROLE = {role: kind for kind, role in _ROLE_OF_KIND.items()}
_MODE_OUT = {"horizontal": "horizontal-tb", "stacked": "vertical-rl", "down": "sideways-rl", "up": "sideways-lr"}
_MODE_IN = {"horizontal-tb": "horizontal", "vertical-rl": "stacked", "vertical-lr": "stacked", "sideways-rl": "down",
            "sideways-lr": "up"}
_ALIGN_OUT = {"left": "start", "right": "end"}
_ALIGN_IN = {"start": "left", "center": "center", "end": "right", "justify": "center"}
_VALIGN_OUT = {"top": "start", "bottom": "end"}
_VALIGN_IN = {"start": "top", "center": "middle", "end": "bottom", "justify": "middle"}
_INK_OUT = {"black": "#000000", "white": "#ffffff"}
_INK_IN = {"#000000": "black", "#ffffff": "white"}
LITERAL_ASTERISK = "∗"  # what a literal asterisk of a file's text is kept as where "*" would stress a word


def _u(value: float) -> int:
    return int(round(value * UNIT))


def _ubox(box: Sequence[float]) -> list[int]:
    return [_u(v) for v in box]


def _fits(box: Sequence[float]) -> bool:
    """Whether *box* (TASlation's, a fraction of the page) is a box the file can hold."""
    lo, hi = COORD_RANGE
    u = _ubox(box)
    return len(u) == 4 and all(lo <= v <= hi for v in u) and u[2] > u[0] and u[3] > u[1]


def _clamp(value: float) -> int:
    return max(COORD_RANGE[0], min(COORD_RANGE[1], _u(value)))


def _nbox(values: Sequence[int]) -> NBox:
    return tuple(v / UNIT for v in values)  # type: ignore[return-value]


def _cw(degrees: float) -> float:
    """Degrees counter-clockwise (TASlation's) as clockwise (the file's), and back; never -0.0."""
    turned = 0.0 - degrees
    return 0.0 if turned == 0 else turned


def _ink_out(code: str) -> str:
    return _INK_OUT.get(code, code)


def _ink_in(code: Any) -> str:
    return _INK_IN.get(code, code) if isinstance(code, str) else ""


def _erase_out(style: RegionStyle, box: Sequence[float]) -> dict[str, Any]:
    """The format's ``erase`` of a region erased as the person set it (`RegionStyle.erase`): its ``method``, a flat
    colour's ``color`` (none: the colour right round it) and the hole widened or narrowed, ``grow``, a length (the
    share of the region's height it is kept as, of the height of its box *box*)."""
    out: dict[str, Any] = {"method": style.erase}
    if style.erase == "fill" and style.erase_colour:
        out["color"] = _ink_out(style.erase_colour)
    if style.erase in OWN_ERASES and style.erase_grow:
        grow = _u(style.erase_grow * (box[3] - box[1]))
        if grow:
            out["grow"] = grow
    return out


def _erase_in(erase: dict[str, Any], box: NBox) -> dict[str, Any]:
    """The style's erase fields the format's ``erase`` (`_canon_region`'s) gives a region of box *box*; "none" gives
    none here (the region's line kept as drawn, `CachedBubble.kept`, as before the person could set it)."""
    method = erase.get("method", "")
    if method not in OWN_ERASES:
        return {}
    height = box[3] - box[1]
    grow = erase.get("grow", 0) / UNIT / height if height > 0 else 0.0
    return {"erase": method, "erase_colour": _ink_in(erase.get("color")) if method == "fill" else "",
            "erase_grow": min(max(grow, ERASE_GROWS[0]), ERASE_GROWS[1])}


def _length_height(size: float, tracking: float) -> int:
    """The height of the page a style's font size and letter spacing read as the format's lengths (*size*, *tracking*:
    1/10000 of the page's height) are kept at as pixels (`RegionStyle.page_height`; drawn at the height of the page they
    go on, `RegionStyle.at_height`): as high as the style's pixel bounds (`STYLE_SIZES`, `LETTER_SPACINGS`) let them
    be, at most the format's own unit, so that they lose as little as they can to whole pixels."""
    limits = [float(UNIT)]
    if size > 0:
        limits.append(STYLE_SIZES[1] * UNIT / size)
    if tracking > 0:
        limits.append(LETTER_SPACINGS[1] * UNIT / tracking)
    elif tracking < 0:
        limits.append(LETTER_SPACINGS[0] * UNIT / tracking)
    return int(min(max(min(limits), PAGE_HEIGHTS[0]), PAGE_HEIGHTS[1]))


def runs_of(text: str, large: Any = None) -> list[dict[str, Any]]:
    """The runs a stored translation *text* is set in: its stressed words (``*like this*``, `render.lettering`) as
    runs with ``"em": true``, its part set larger (*large*, `CachedBubble.large`) as runs with ``"scale"``; adjacent
    runs alike are one, empty ones none."""
    from .render.lettering import emphasis_marks, split_runs

    big = checked(text, large)
    marks = emphasis_marks(text)
    spans: list[tuple[int, int]] = []
    pos = 0
    for i in [*marks, len(text)]:
        if i > pos:
            spans.append((pos, i))
        pos = i + 1
    stressed = split_runs(text)
    if len(spans) != len(stressed):  # (split_runs keeps each stretch between two marks: never so)
        spans, stressed = [(0, len(text))], [(text, False)]
    out: list[dict[str, Any]] = []
    for (start, end), (_t, on) in zip(spans, stressed):
        cuts = {start, end}
        if big is not None:
            cuts |= {c for c in (big[0], big[1]) if start < c < end}
        points = sorted(cuts)
        for a, b in zip(points, points[1:]):
            run: dict[str, Any] = {"t": text[a:b]}
            if on:
                run["em"] = True
            if big is not None and big[0] <= a and b <= big[1]:
                run["scale"] = round(big[2], 3)
            out.append(run)
    return _merged_runs(out)


def _merged_runs(runs: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for run in runs:
        if not run.get("t"):
            continue
        if out and out[-1].get("em", False) == run.get("em", False) and out[-1].get("scale") == run.get("scale"):
            out[-1] = {**out[-1], "t": out[-1]["t"] + run["t"]}
        else:
            out.append(dict(run))
    return out


def _stress_only(runs: Iterable[tuple[str, bool]]) -> list[tuple[str, bool]]:
    """(text, stressed) runs with the spaces at either end of a stressed one moved out of it, alike ones joined: what
    two ways of marking the same stress have in common."""
    flat: list[tuple[str, bool]] = []
    for text, on in runs:
        if on:
            core = text.strip()
            lead, tail = text[: len(text) - len(text.lstrip())], text[len(text.rstrip()):]
            flat += [(lead, False), (core, bool(core)), (tail, False)] if core else [(text, False)]
        else:
            flat.append((text, False))
    out: list[tuple[str, bool]] = []
    for text, on in flat:
        if not text:
            continue
        if out and out[-1][1] == on:
            out[-1] = (out[-1][0] + text, on)
        else:
            out.append((text, on))
    return out


def markup_of(runs: Sequence[dict[str, Any]]) -> tuple[str, tuple[int, int, float] | None]:
    """The stored text (`CachedBubble.text`) the runs *runs* make, and the part of it set larger (the first stretch of
    runs of one ``scale`` over 1, `locate_large.checked`). A stressed run is marked ``*so*`` (the spaces at its ends
    outside the marks); a literal asterisk stays one where it stresses nothing, else it is kept as LITERAL_ASTERISK
    (which looks alike and stresses nothing); where even so the marks would not give the stress the runs have, the text
    is kept without stress."""
    from .render.lettering import split_runs

    for literal, stress in (("*", True), (LITERAL_ASTERISK, True), (LITERAL_ASTERISK, False)):
        want = _stress_only((r["t"].replace("*", literal), bool(r.get("em"))) for r in runs)
        parts: list[str] = []
        places: list[tuple[int, int]] = []
        at = 0
        for run in runs:
            t = run["t"].replace("*", literal)
            core = t.strip()
            if stress and run.get("em") and core:
                lead, tail = t[: len(t) - len(t.lstrip())], t[len(t.rstrip()):]
                piece = f"{lead}*{core}*{tail}"
                places.append((at + len(lead) + 1, at + len(lead) + 1 + len(core)))
            else:
                piece = t
                places.append((at, at + len(t)))
            parts.append(piece)
            at += len(piece)
        text = "".join(parts)
        if not stress or _stress_only(split_runs(text)) == want:
            break
    large = None
    first = next((i for i, r in enumerate(runs) if isinstance(r.get("scale"), (int, float)) and r["scale"] > 1), None)
    if first is not None:
        last = first
        while last + 1 < len(runs) and runs[last + 1].get("scale") == runs[first]["scale"]:
            last += 1
        large = checked(text, (places[first][0], places[last][1], float(runs[first]["scale"])))
    return text, large


def _role_of(region: Region, fonts: Fonts) -> str:
    note, bubble = region.note, region.bubble
    family = note.style.font if note is not None else ""
    if family:
        return fonts.role_for(family)
    kind = note.kind if note is not None else ""
    if kind in _ROLE_OF_KIND:
        return _ROLE_OF_KIND[kind]
    if bubble is not None and bubble.hand:
        return "hand"
    if bubble is not None and bubble.sfx:
        return "sfx"
    return "speech"


def _neutral_of(region: Region, fonts: Fonts) -> dict[str, Any]:
    """The format's fields of *region* (TASlation's), in the one shape a file read back gives them (`_canon_region`),
    its line's note for the reader under ``"note"`` (which a page holds in its ``notes``)."""
    bubble, note = region.bubble, region.note
    style = note.style if note is not None else RegionStyle()
    ts_kind = note.kind if note is not None else ""
    out: dict[str, Any] = {"kind": _KIND_OUT.get(ts_kind) or ("sfx" if bubble is not None and bubble.sfx
                                                              else "speech")}
    if bubble is not None or ts_kind == ERASE_ONLY:
        out["by"] = "person" if bubble is not None and bubble.edited else "machine"
        out["text"] = [] if bubble is None or ts_kind == ERASE_ONLY else runs_of(bubble.text, bubble.large)
    if note is not None:
        if note.speaker and not is_unnamed(note.speaker):
            out["speaker"] = note.speaker
        if note.subject:
            out["subject"] = note.subject
        if note.note:
            out["context"] = note.note
    if region.added is not None:
        out["placed"] = True
    if bubble is not None and bubble.poly:
        out["container"] = {"shape": [[_clamp(x), _clamp(y)] for x, y in bubble.poly]}
    if style.erase:  # (the person's choice goes before what the erase kept)
        out["erase"] = _erase_out(style, region.box)
    elif bubble is not None and bubble.kept:
        out["erase"] = {"method": "none"}
    record = bubble.layers if bubble is not None else None
    if record:
        if record.get("mask"):
            mask: dict[str, Any] = {"shapes": [[list(p) for p in shape] for shape in record["mask"]]}
            if record.get("lock"):
                mask["lock"] = dict(record["lock"])
            out.setdefault("erase", {})["mask"] = mask
        if record.get("hole"):
            out.setdefault("erase", {})["hole"] = {"shapes": [[list(p) for p in shape] for shape in record["hole"]]}
        made = line_layers.made_for(bubble.text, note.style if note is not None else None)  # type: ignore[union-attr]
        own_erase = out.get("erase", {}).get("method") not in ("fill", "none")
        drawn = [{"role": i["role"], "box": list(i["box"]), "svg": i["svg"]} for i in record.get("svg", [])
                 if i.get("for") in (None, made) and (i["role"] != "erase" or own_erase)]
        # (left out: a layer drawn for another text or formatting, an erase where the person chose a plain fill)
        if drawn:
            out["layers"] = drawn
    role = _role_of(region, fonts)
    fonts.use(role)
    lettering: dict[str, Any] = {"font": role}
    if style.bold is not None:
        lettering["weight"] = 700 if style.bold else 400
    if style.italic is not None:
        lettering["italic"] = style.italic
    if style.line_spacing:
        lettering["line_height"] = style.line_spacing
    if style.colour:
        lettering["color"] = _ink_out(style.colour)
    if style.outline is False:
        lettering["strokes"] = []
    elif style.outline:
        lettering["strokes"] = [{"color": _ink_out(style.outline_colour)} if style.outline_colour else {}]
    if style.page_height:  # (a size in pixels with the height of the page it was set on: a length of the format's)
        if style.size:
            lettering["size"] = _u(style.size / style.page_height)
        if style.letter_spacing:
            lettering["tracking"] = _u(style.letter_spacing / style.page_height)
    if style.effects:
        lettering["effects"] = json.loads(style.effects)
    out["style"] = lettering
    placement: dict[str, Any] = {"box": _ubox(region.box)}
    if style.direction:
        placement["writing_mode"] = _MODE_OUT[style.direction]
        if style.direction == "stacked":
            placement["orientation"] = "upright"
    if style.align in _ALIGN_OUT:
        placement["align"] = _ALIGN_OUT[style.align]
    if style.valign in _VALIGN_OUT:
        placement["valign"] = _VALIGN_OUT[style.valign]
    if style.slant is not None:
        placement["rotate"] = _cw(style.slant)
    elif bubble is not None and bubble.angle:
        placement["rotate"] = _cw(bubble.angle)
    out["placement"] = placement
    if bubble is not None and bubble.note:
        out["note"] = bubble.note
    return out


def _region_of(content: dict[str, Any], fonts: Fonts) -> Region:
    """The region as TASlation keeps it that the format's fields *content* (`_canon_region`'s shape) say, and nothing
    else: what an import of another program's file takes."""
    placement = content["placement"]
    box = _nbox(placement["box"])
    kind = content.get("kind", "speech")
    runs = content.get("text")
    lettering = content.get("style", {})
    role = lettering.get("font", "")
    erase_none = content.get("erase", {}).get("method") == "none"
    ts_kind = _KIND_IN.get(kind, "")
    if runs is not None and not runs and not erase_none:
        ts_kind = ERASE_ONLY
    elif kind == "sfx" and runs is None:
        ts_kind = "sfx"
    weight = lettering.get("weight")
    strokes = lettering.get("strokes")
    rotate = placement.get("rotate")
    values: dict[str, Any] = {
        "align": _ALIGN_IN.get(placement.get("align"), "center"),
        "valign": _VALIGN_IN.get(placement.get("valign"), "middle"),
        "font": fonts.family_for(role),
        "bold": None if weight is None else weight >= 600,
        "italic": lettering.get("italic"),
        "line_spacing": lettering.get("line_height", 0.0),
        "direction": _MODE_IN.get(placement.get("writing_mode"), ""),
        "colour": _ink_in(lettering.get("color")),
        "outline": None if strokes is None else bool(strokes),
        "outline_colour": _ink_in(strokes[0].get("color")) if strokes else "",
    }
    if rotate is not None and runs is None:
        values["slant"] = _cw(rotate)
    values.update(_erase_in(content.get("erase", {}), box))
    size, tracking = lettering.get("size", 0), lettering.get("tracking", 0)
    if size or tracking:  # (lengths of the page's height: pixels of a page, drawn at the height of the page they go on)
        height = _length_height(size, tracking)
        values.update(size=max(1, round(size * height / UNIT)) if size else 0,
                      letter_spacing=round(tracking * height / UNIT), page_height=height)
    if lettering.get("effects"):
        values["effects"] = lettering["effects"]
    style = RegionStyle.make(**values)
    speaker = content.get("speaker", "").replace(SPEAKER_MARK, "")
    note = RegionNote.from_json({"box": list(box), "speaker": speaker, "kind": ts_kind,
                                 "note": content.get("context", "")})
    note.style, note.subject = style, known_subject(content.get("subject"))
    bubble = None
    if runs is not None:
        text, large = markup_of(runs)
        angle = _cw(rotate) if rotate is not None and abs(rotate) < 90 else 0.0
        bubble = CachedBubble(box=box, text=text, poly=[(x / UNIT, y / UNIT) for x, y in
                                                        content.get("container", {}).get("shape", [])],
                              note=content.get("note", ""), angle=angle,
                              edited=content.get("by") in ("person", "machine-edited"), large=large,
                              sfx=kind == "sfx", kept="display" if erase_none else "",
                              hand=role == "hand" and kind != "handwriting",
                              layers=_layers_in(content, line_layers.made_for(text, style)))
    return Region(box=box, bubble=bubble, note=None if note.is_empty else note,
                  added=box if content.get("placed") else None)


def _layers_in(content: dict[str, Any], made: str) -> dict[str, Any] | None:
    """A line's layers (`taslation.layers`) from a region's fields (`_canon_region`'s shape): its ``erase.mask``
    (outlines and lock), its ``erase.hole`` and its ``layers`` with their SVG read (`read_bytes`), a lettering layer
    marked as drawn for the line's text and formatting as the file gives them (*made*, `layers.made_for`), so that an
    edit of either leaves it out of a file made later."""
    record: dict[str, Any] = {}
    mask = content.get("erase", {}).get("mask")
    if mask:
        record["mask"] = mask["shapes"]
        if mask.get("lock"):
            record["lock"] = mask["lock"]
    hole = content.get("erase", {}).get("hole")
    if hole:
        record["hole"] = hole["shapes"]
    if content.get("layers"):
        record["svg"] = [{"role": i["role"], "box": i["box"], "svg": i["svg"],
                          **({"for": made} if i["role"] == "lettering" else {})}
                         for i in content["layers"] if "svg" in i]
    return line_layers.checked(record) if record else None


# what a line's JSON has when a key is missing (`CachedBubble.to_json` writes only what is set); never its layers,
# which travel in the format's own fields (``erase.mask``, ``layers``) and never in ``x-taslation``
_BUBBLE_DEFAULTS: dict[str, Any] = {"text": "", "poly": [], "flags": [], "note": "", "angle": 0, "reused": False,
                                    "edited": False, "large": None, "joined": False, "sfx": False, "kept": "",
                                    "hand": False}
_NOTE_DEFAULTS: dict[str, Any] = {"speaker": "", "subject": "", "kind": "", "continues": False, "note": ""}
PROVENANCE = ("origin", "seal", "was")  # a line's: never in a file


def line_json(bubble: CachedBubble) -> dict[str, Any]:
    """A line's JSON as the cache keeps it, without where it came from (`PROVENANCE`)."""
    return {k: v for k, v in bubble.to_json().items() if k not in PROVENANCE}


def _style_fields(style: RegionStyle) -> dict[str, Any]:
    """*style*'s fields as ``x-taslation`` keeps them: its effects as the object they are (`RegionStyle.to_json`),
    not as one long text."""
    fields = dataclasses.asdict(style)
    fields["effects"] = json.loads(style.effects) if style.effects else {}
    return fields


def _diff(region: Region, guess: Region) -> dict[str, Any]:
    """What ``x-taslation`` keeps of *region*: where it is otherwise than *guess*, the region the format's fields of it
    alone give (`_region_of`). Empty when they say it all."""
    x: dict[str, Any] = {}
    if region.bubble is None:
        if guess.bubble is not None:
            x["bubble"] = None
    else:
        mine = line_json(region.bubble)
        theirs = line_json(guess.bubble) if guess.bubble is not None else {"box": mine["box"]}
        if guess.bubble is None:
            theirs = {**theirs, "text": None}  # (never a line there: every field of this one is kept)
        changed = {k: mine.get(k, d) for k, d in _BUBBLE_DEFAULTS.items() if mine.get(k, d) != theirs.get(k, d)}
        if mine["box"] != theirs["box"]:
            changed["box"] = mine["box"]
        if changed:
            x["bubble"] = changed
    if region.note is None:
        if guess.note is not None:
            x["note"] = None
    else:
        mine = region.note.to_json()
        theirs = guess.note.to_json() if guess.note is not None else {"box": [round(v, 4) for v in region.box]}
        changed = {k: mine.get(k, d) for k, d in _NOTE_DEFAULTS.items() if mine.get(k, d) != theirs.get(k, d)}
        if mine["box"] != theirs["box"]:
            changed["box"] = mine["box"]
        own = _style_fields(region.note.style)
        other = _style_fields(guess.note.style) if guess.note is not None else _style_fields(RegionStyle())
        style = {k: v for k, v in own.items() if other[k] != v}
        if style:
            changed["style"] = style
        if changed or guess.note is None:
            x["note"] = changed
    if region.added != guess.added:
        x["added"] = None if region.added is None else [round(v, 4) for v in region.added]
    return x


def _apply(guess: Region, x: dict[str, Any], fonts_left_out: list[int]) -> Region:
    """*guess* with what *x* (`_diff`'s) keeps put back; ValueError (TypeError, KeyError) for an *x* of another
    shape."""
    if not isinstance(x, dict):
        raise ValueError("not an object")
    region = Region(guess.box, copy.deepcopy(guess.bubble), copy.deepcopy(guess.note), guess.added)
    if "bubble" in x:
        if x["bubble"] is None:
            region.bubble = None
        else:
            if not isinstance(x["bubble"], dict) or len(x["bubble"].get("flags") or []) > MAX_FLAGS:
                raise ValueError("bad line")
            base = line_json(region.bubble) if region.bubble is not None else {"box": list(region.box), "text": ""}
            merged = {**base, **{k: v for k, v in x["bubble"].items() if k in _BUBBLE_DEFAULTS or k == "box"}}
            if not isinstance(merged.get("text"), str) or len(merged["text"]) > MAX_TEXT:
                raise ValueError("bad text")
            region.bubble = CachedBubble.from_json(merged)
            region.box = region.bubble.box
    if "note" in x:
        if x["note"] is None:
            region.note = None
        else:
            if not isinstance(x["note"], dict):
                raise ValueError("bad note")
            base_note = region.note.to_json() if region.note is not None else {"box": list(region.box)}
            merged_note = {**base_note, **{k: v for k, v in x["note"].items() if k in _NOTE_DEFAULTS or k == "box"}}
            note = RegionNote.from_json(merged_note)
            style_fields = _style_fields(region.note.style if region.note is not None else RegionStyle())
            own = x["note"].get("style")
            if own is not None:
                if not isinstance(own, dict):
                    raise ValueError("bad style")
                style_fields.update({k: v for k, v in own.items() if k in style_fields})
                if "font" in own:
                    family = font_family(own["font"])
                    if family is None:
                        fonts_left_out[0] += 1
                    style_fields["font"] = family or ""
            note.style = RegionStyle.from_json(style_fields)
            region.note = None if note.is_empty else note
    if "added" in x:
        region.added = None if x["added"] is None else tuple(float(v) for v in x["added"])  # type: ignore[assignment]
        if region.added is not None and (len(region.added) != 4 or not all(math.isfinite(v) for v in region.added)):
            raise ValueError("bad box")
    return region


def region_out(region: Region, fonts: Fonts) -> tuple[dict[str, Any], dict[str, Any]]:
    """The format's fields of *region* (`_neutral_of`, its note for the reader under "note") and its ``x-taslation``
    (`_diff`): what a file holds of it."""
    content = _neutral_of(region, fonts)
    return content, _diff(region, _region_of(content, fonts))


def region_in(content: dict[str, Any], x: Any, fonts: Fonts, fonts_left_out: list[int]) -> Region:
    """The region a file's *content* (`_canon_region`) and *x* (its ``x-taslation``) give: with *x* put back
    (`_apply`) when the format's fields of the region so made are exactly *content* (the file is as TASlation wrote
    it), else the fields alone (`_region_of`: another program's file, or one changed by hand since)."""
    guess = _region_of(content, fonts)
    if not x:
        return guess
    try:
        exact = _apply(guess, x, fonts_left_out)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, OverflowError, RecursionError):
        return guess
    if exact.bubble is not None and exact.bubble.layers:  # (its lettering layer drawn for the line as put back)
        made = line_layers.made_for(exact.bubble.text, exact.note.style if exact.note is not None else None)
        exact.bubble.layers = line_layers.checked(
            {**exact.bubble.layers, "svg": [{**i, "for": made} if i["role"] == "lettering" else i
                                            for i in exact.bubble.layers.get("svg", [])]})
    probe = Fonts(fonts.roles)
    if _neutral_of(exact, probe) != content:
        return guess
    return exact


# --- a page --------------------------------------------------------------------------------------------------------

def _ranks(page: Page, regions: Sequence[Region]) -> list[int]:
    """Each region's place in the reading order, from 1: the person's order (*page.order*: each of its boxes the
    region it overlaps most, `backup.MATCH_IOU` at least, once each) first, the others after it in the page's order;
    without one, the page's order itself."""
    if not page.order:
        return list(range(1, len(regions) + 1))
    placed: dict[int, int] = {}
    for at, box in enumerate(page.order):
        best, best_iou = -1, 0.0
        for i, region in enumerate(regions):
            if i not in placed:
                iou = box_iou(box, region.box)  # type: ignore[arg-type]
                if iou > best_iou:
                    best, best_iou = i, iou
        if best >= 0 and best_iou >= backup.MATCH_IOU:
            placed[best] = at
    keys = sorted(range(len(regions)), key=lambda i: (0, placed[i]) if i in placed else (1, i))
    ranks = [0] * len(regions)
    for rank, i in enumerate(keys, 1):
        ranks[i] = rank
    return ranks


def _order_of(regions: Sequence[Region], ranks: Sequence[int]) -> list[NBox]:
    """The person's reading order the ranks *ranks* of *regions* say: their boxes in that order; [] when it is the
    regions' own order (no order of the person's)."""
    keys = sorted(range(len(regions)), key=lambda i: (ranks[i], i))
    return [] if keys == list(range(len(regions))) else [regions[i].box for i in keys]


def page_out(page: Page, ordinal: int, fonts: Fonts) -> tuple[dict[str, Any], int]:
    """The JSON of *page*'s entry (``pages/NNNN.json``) as the *ordinal*-th page of the file, and how many of its
    regions were left out (a box the file cannot hold: further than COORD_RANGE off the page, or of no size)."""
    kept = [r for r in page.regions if _fits(r.box)]
    ranks = _ranks(page, kept)
    regions: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []
    for i, region in enumerate(kept):
        content, x = region_out(region, fonts)
        rid = f"r{i + 1}"
        reader = content.pop("note", "")
        if reader:
            notes.append({"region": rid, "text": reader})
        entry: dict[str, Any] = {"id": rid, "order": ranks[i], **content}
        if x:
            entry[X] = x
        regions.append(entry)
    out: dict[str, Any] = {"ordinal": ordinal, "fingerprints": [page.fingerprint], "aspect": round(page.aspect, 4),
                           "skip": page.skip, "ignore": [_ubox(b) for b in page.ignore if _fits(b)],
                           "regions": regions}
    if notes:
        out["notes"] = notes
    guess_order = _order_of(kept, ranks)
    px: dict[str, Any] = {}
    if page.seq != ordinal - 1:
        px["seq"] = page.seq
    if page.incomplete:
        px["incomplete"] = True
    if [list(b) for b in page.order] != [list(b) for b in guess_order]:
        px["order"] = [[round(v, 4) for v in b] for b in page.order]
    if page.cached != any(r.bubble is not None for r in kept):
        px["cached"] = page.cached
    if page.marks_fingerprint and page.marks_fingerprint != page.fingerprint:
        px["marks"] = {"fp": page.marks_fingerprint}
    if page.marks_aspect is not None and round(page.marks_aspect, 4) != round(page.aspect, 4):
        px.setdefault("marks", {})["aspect"] = round(page.marks_aspect, 4)
    if px:
        out[X] = px
    return out, len(page.regions) - len(kept)


def page_in(canon: dict[str, Any], ordinal: int, fonts: Fonts, fonts_left_out: list[int]) -> Page:
    """The page a file's entry (`_canon_page`) gives, as the *ordinal*-th of the file: its regions (`region_in`), and
    from its ``x-taslation`` what has no field of the format's, where it fits the page (a reading order of the
    person's only when it gives the regions the ranks the file has)."""
    regions = [region_in(c, x, fonts, fonts_left_out) for c, x in canon["regions"]]
    ranks = canon["ranks"]
    page = Page(fingerprint=canon["fingerprint"], aspect=canon["aspect"], regions=regions, skip=canon["skip"],
                ignore=[_nbox(b) for b in canon["ignore"]], order=_order_of(regions, ranks),
                cached=any(r.bubble is not None for r in regions), seq=ordinal - 1)
    px = canon["x"]
    if not isinstance(px, dict):
        return page
    seq = px.get("seq")
    if type(seq) is int and -1 <= seq < 10 ** 9:
        page.seq = seq
    if px.get("incomplete") is True:
        page.incomplete = True
    if isinstance(px.get("cached"), bool):
        page.cached = px["cached"]
    order = px.get("order")
    if isinstance(order, list) and len(order) <= MAX_REGIONS:
        try:
            boxes = [_checked_nbox(b) for b in order]
        except (TypeError, ValueError):
            boxes = None
        if boxes is not None and _ranks(Page("", 0.0, order=boxes), regions) == list(ranks):
            page.order = boxes
    marks = px.get("marks")
    if isinstance(marks, dict):
        fp = marks.get("fp")
        if isinstance(fp, str) and re.fullmatch(f"[0-9a-f]{{{FINGERPRINT_HEX_LEN}}}", fp) \
                and (int(fp, 16) ^ int(page.fingerprint, 16)).bit_count() <= 6:
            page.marks_fingerprint = fp
        aspect = marks.get("aspect")
        if isinstance(aspect, (int, float)) and not isinstance(aspect, bool) and 0 < aspect <= 100:
            page.marks_aspect = float(aspect)
    return page


def _checked_nbox(values: Any) -> NBox:
    from .annotations import _nbox as annotation_box

    return annotation_box(values)


def role_fonts(sheet: Glossary | None, roles: dict[str, FontRole]) -> dict[str, FontRole]:
    """The manifest's map of fonts for the roles *roles* a file's regions are lettered in: a role of ROLES with the
    family names, weight and italic the series sheet *sheet* letters it in (its kind's lettering font, then the
    sheet's font; the built-in defaults where the sheet says nothing, `StyleGuide.lettering_for`), a family's own role
    as it is. A name that is no plain family name (a path the person typed on this computer) is left out."""
    out: dict[str, FontRole] = {}
    for role, entry in roles.items():
        if role not in ROLES:
            out[role] = entry
            continue
        generic = GENERIC.get(role, "comic")
        if sheet is None:
            out[role] = FontRole([], generic)
            continue
        kind = _KIND_OF_ROLE.get(role)
        if kind is None:  # (speech, a sign: the sheet's font)
            out[role] = FontRole([f for f in (plain_family(sheet.style.font),) if f], generic)
            continue
        lettering = sheet.style.lettering_for(kind)
        families = [f for f in dict.fromkeys(plain_family(v) for v in (lettering.font, sheet.style.font)) if f]
        out[role] = FontRole(families, generic, 700 if lettering.bold else 400, lettering.italic)
    return out


def plain_family(value: Any) -> str:
    """*value* as a font family name a file may hold (`textclean.font_family`); "" for none and for what is no plain
    family name (a path or a font file's name the person typed on this computer: never written in a file)."""
    return font_family(value) or ""


# --- the dictionary ------------------------------------------------------------------------------------------------

def _lettering_role(kind: str) -> str:
    return _ROLE_OF_KIND.get(kind, kind)


def dictionary_out(sheet: Glossary) -> tuple[dict[str, Any], dict[str, FontRole]]:
    """The JSON of ``dictionary.json`` for the series sheet *sheet*, and the map of fonts its lettering gives the
    manifest (the sheet's font for speech; per kind of lettering its font, weight and italic)."""
    cast = []
    for c in sheet.characters:
        person: dict[str, Any] = {"source": c.name}
        for key, value in (("name", c.rendering), ("sex", c.gender), ("age", c.age), ("pronoun", c.pronoun),
                           ("speech", c.style), ("role", c.role)):
            if value:
                person[key] = value
        if c.addresses:
            person["addresses"] = [{"to": k, "as": v} for k, v in c.addresses.items()]
        cast.append(person)
    terms = [{"source": e.term, "target": e.rendering, **({"note": e.note} if e.note else {})} for e in sheet.entries]
    out: dict[str, Any] = {"cast": cast, "terms": terms}
    guide = {k: v for k, v in (("honorifics", sheet.style.honorifics), ("tone", sheet.style.tone),
                               ("rules", list(sheet.style.rules))) if v}
    if guide:
        out["style"] = guide
    fonts: dict[str, FontRole] = {}
    if plain_family(sheet.style.font):
        fonts["speech"] = FontRole([plain_family(sheet.style.font)], GENERIC["speech"])
    lettering: dict[str, Any] = {}
    exact: dict[str, Any] = {}
    for kind, style in sheet.style.lettering.items():
        role = _lettering_role(kind)
        family = plain_family(style.font)
        fonts[role] = FontRole([family] if family else [], GENERIC.get(role, "comic"), 700 if style.bold else 400,
                               style.italic)
        ink: dict[str, Any] = {}
        if style.colour:
            ink["color"] = _ink_out(style.colour)
        if style.outline is False:
            ink["strokes"] = []
        elif style.outline:
            ink["strokes"] = [{"color": _ink_out(style.outline_colour)} if style.outline_colour else {}]
        if ink:
            lettering[role] = ink
        if _lettering_in(fonts[role], ink) != style:
            exact[kind] = style.to_json()
    if lettering:
        out["lettering"] = lettering
    x: dict[str, Any] = {}
    if sheet.not_names:
        x["not_names"] = list(sheet.not_names)
    if exact:
        x["lettering"] = exact
    if x:
        out[X] = x
    return out, fonts


def _lettering_in(role: FontRole | None, ink: dict[str, Any]) -> LetteringStyle:
    strokes = ink.get("strokes")
    return LetteringStyle(font=role.families[0] if role is not None and role.families else "",
                          italic=bool(role is not None and role.italic),
                          bold=bool(role is not None and role.weight is not None and role.weight >= 600),
                          colour=_ink_in(ink.get("color")), outline=None if strokes is None else bool(strokes),
                          outline_colour=_ink_in(strokes[0].get("color")) if strokes else "")


def dictionary_in(canon: dict[str, Any], fonts: dict[str, FontRole], series: str, language: str,
                  fonts_left_out: list[int]) -> Glossary:
    """The series sheet a file's dictionary (`_canon_dictionary`) and its manifest's fonts give, for *series* in
    *language* (kept nowhere yet: `Path()`)."""
    sheet = Glossary(Path(), series, language)
    for term in canon["terms"]:
        try:
            sheet.entries.append(GlossaryEntry.from_json({"term": term.get("source"), "rendering": term.get("target"),
                                                          "note": term.get("note", "")}))
        except (ValueError, TypeError):
            continue
    seen: set[str] = set()
    for person in canon["cast"]:
        try:
            c = CharacterSheet.from_json({
                "name": person.get("source"), "rendering": person.get("name", ""), "gender": person.get("sex", ""),
                "age": person.get("age", ""), "pronoun": person.get("pronoun", ""), "style": person.get("speech", ""),
                "role": person.get("role", ""),
                "addresses": {a.get("to"): a.get("as") for a in person.get("addresses", [])}})
        except (ValueError, TypeError, AttributeError):
            continue
        if c.name not in seen:
            seen.add(c.name)
            sheet.characters.append(c)
    guide = canon["style"]
    honorifics = guide.get("honorifics", "")
    rules = [r for r in (clean_text(r, 200) for r in guide.get("rules", [])) if r]
    rules += [r for r in (clean_text(line, 200) for line in canon["notes"].splitlines()) if r and r not in rules]
    speech = fonts.get("speech")
    sheet.style = StyleGuide(honorifics=honorifics if honorifics in HONORIFIC_POLICIES else "",
                             tone=clean_text(guide.get("tone", ""), 200), rules=rules[:40],
                             font=speech.families[0] if speech is not None and speech.families else "")
    lettering = canon["lettering"]
    for kind in LETTERING_KINDS:
        role = _lettering_role(kind)
        if role in fonts or role in lettering:
            sheet.style.lettering[kind] = _lettering_in(fonts.get(role), lettering.get(role, {}))
    x = canon["x"]
    if isinstance(x, dict):
        names = x.get("not_names")
        if isinstance(names, list):
            for name in names[:MAX_NOT_NAMES]:
                if isinstance(name, str):
                    sheet.decline(name)
        exact = x.get("lettering")
        if isinstance(exact, dict):
            for kind, raw in exact.items():
                if kind in sheet.style.lettering and isinstance(raw, dict):
                    family = font_family(raw.get("font"))
                    if family is None:
                        fonts_left_out[0] += 1
                    style = LetteringStyle.from_json({**raw, "font": family or ""})
                    sheet.style.lettering[kind] = style
    return sheet


# --- reading a file ------------------------------------------------------------------------------------------------

_PAGE_ENTRY = re.compile(r"pages/([0-9]{4})\.json")
_PATH_LIKE = re.compile(r"(^|[/\\])\.\.([/\\]|$)|^[/\\]|^[A-Za-z]:|\x00")
_HEX_FP = re.compile(f"[0-9a-f]{{{FINGERPRINT_HEX_LEN}}}")


def _damaged(what: str) -> PackError:
    return PackError(f"damaged file: {what}; nothing was imported")


def _too_large(what: str) -> TooLarge:
    return TooLarge(f"the file holds {what} than TASlation reads; nothing was imported")


def _refuse_constant(name: str) -> Any:
    raise _damaged(f"a number that is not finite ({name})")


def _finite_float(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise _damaged("a number that is not finite")
    return value


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [k for k, _v in pairs]
    if len(set(keys)) != len(keys):
        raise _damaged("an object with a key twice")
    return dict(pairs)


def _json(raw: bytes, what: str) -> Any:
    try:
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_no_duplicates, parse_constant=_refuse_constant,
                          parse_float=_finite_float)
    except PackError:
        raise
    except (ValueError, RecursionError):  # UnicodeDecodeError and JSONDecodeError among them
        raise _damaged(f"{what} is no JSON") from None
    except MemoryError:
        raise _too_large("more") from None


def _read_file(path: Path | str) -> bytes:
    """The bytes of the file at *path*, refused unread when it is larger than MAX_FILE."""
    chunks: list[bytes] = []
    total = 0
    with open(path, "rb") as f:
        while total <= MAX_FILE:
            chunk = f.read(min(1 << 20, MAX_FILE + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
    if total > MAX_FILE:
        raise TooLarge(f"the file is larger than a mangamod file TASlation reads ({MAX_FILE >> 20} MiB); nothing was "
                       f"imported")
    return b"".join(chunks)


def sniff(path: Path | str) -> str:
    """What the file at *path* is by its first bytes: "mangamod" (a ZIP archive: `open_file` says whether it is
    one), "stcache" (an earlier version's encrypted export, `backup.open_export`), else "". OSError when it cannot be
    read."""
    with open(path, "rb") as f:
        head = f.read(32)
    if head.startswith(b"PK\x03\x04"):
        return "mangamod"
    if head.startswith(backup.MAGIC) or any(head.startswith(m) for m in backup.OLD_MAGICS) or \
            head.startswith(b"TASLATION-CACHE-"):
        return "stcache"
    return ""


def _entries(data: bytes) -> tuple[dict[str, bytes], Callable[[Iterable[str]], dict[str, bytes]]]:
    """The entries of the archive *data* this version reads (`mimetype`, ``manifest.json``, ``dictionary.json``,
    ``pages/NNNN.json``), each checked as the module's docstring says, and a reader of further entries by name (the
    SVG layers a page names, `read_bytes`) checked alike and within the same budget of unpacked bytes (a name that is
    no entry is not given); the others are never opened."""
    mime = MIMETYPE.encode("ascii")
    if not (data.startswith(b"PK\x03\x04") and data[8:10] == b"\x00\x00" and data[26:28] == b"\x08\x00"
            and data[30:38] == b"mimetype"):
        raise PackError("not a mangamod file: it does not begin with its mimetype entry; nothing was imported")
    extra = int.from_bytes(data[28:30], "little")
    if data[38 + extra: 38 + extra + len(mime)] != mime or int.from_bytes(data[18:22], "little") != len(mime):
        raise PackError("not a mangamod file: its mimetype is another; nothing was imported")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        infos = archive.infolist()
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, ValueError, EOFError, NotImplementedError):
        raise _damaged("not a whole ZIP archive") from None
    if len(infos) > MAX_ENTRIES:
        raise _too_large(f"more entries ({len(infos)})")
    names: set[str] = set()
    for info in infos:
        if _PATH_LIKE.search(info.orig_filename) or _PATH_LIKE.search(info.filename):
            raise _damaged("an entry whose name is a path")
        if info.filename in names:
            raise _damaged("two entries of one name")
        names.add(info.filename)
    first = min(infos, key=lambda i: i.header_offset)
    if first.filename != "mimetype" or first.header_offset != 0 or first.compress_type != zipfile.ZIP_STORED:
        raise PackError("not a mangamod file: its first entry is not its mimetype; nothing was imported")
    pages = sorted(i.filename for i in infos if _PAGE_ENTRY.fullmatch(i.filename))
    if len(pages) > MAX_PAGES:
        raise _too_large(f"more pages ({len(pages)}; at most {MAX_PAGES})")
    budget = [0]

    def read(wanted: Iterable[str]) -> dict[str, bytes]:
        wanted = set(wanted)
        out: dict[str, bytes] = {}
        for info in infos:
            if info.filename not in wanted:
                continue
            if info.flag_bits & 0x1:
                raise _damaged("an encrypted entry")
            if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise _damaged("an entry packed in a way the format does not use")
            if info.file_size > MAX_ENTRY:
                raise _too_large(f"an entry larger ({MAX_ENTRY >> 20} MiB at most)")
            try:
                with archive.open(info) as f:
                    raw = f.read(MAX_ENTRY + 1)
            except (zipfile.BadZipFile, OSError, ValueError, EOFError, NotImplementedError, RuntimeError):
                raise _damaged(f"the entry {info.filename} cannot be unpacked") from None
            except MemoryError:
                raise _too_large("more") from None
            if len(raw) > MAX_ENTRY:
                raise _too_large(f"an entry larger ({MAX_ENTRY >> 20} MiB at most)")
            budget[0] += len(raw)
            if budget[0] > MAX_INFLATED:
                raise _too_large(f"more ({MAX_INFLATED >> 20} MiB unpacked at most)")
            out[info.filename] = raw
        return out

    out = read({"mimetype", "manifest.json", "dictionary.json", *pages})
    if out.get("mimetype") != mime:
        raise PackError("not a mangamod file: its mimetype is another; nothing was imported")
    if "manifest.json" not in out:
        raise _damaged("no manifest")
    return out, read


def _check_tree(value: Any, depth: int = 0) -> None:
    """TooLarge for a string longer than MAX_TEXT or a list longer than MAX_LIST anywhere in *value*; damaged for one
    nested deeper than anything the format has."""
    if depth > 40:
        raise _damaged("objects nested too deep")
    if isinstance(value, str):
        if len(value) > MAX_TEXT:
            raise _too_large(f"a text longer ({MAX_TEXT} characters at most)")
    elif isinstance(value, list):
        if len(value) > MAX_LIST:
            raise _too_large(f"a list longer ({MAX_LIST} items at most)")
        for v in value:
            _check_tree(v, depth + 1)
    elif isinstance(value, dict):
        for k, v in value.items():
            _check_tree(k, depth + 1)
            _check_tree(v, depth + 1)


def _obj(value: Any, what: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise _damaged(f"{what} is not an object")
    return value


def _lst(value: Any, what: str, cap: int = MAX_LIST) -> list[Any]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise _damaged(f"{what} is not a list")
    if len(value) > cap:
        raise _too_large(f"more {what} ({cap} at most)")
    return value


def _str(value: Any, what: str, lines: bool = False) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise _damaged(f"{what} is not a text")
    return clean_incoming(value, lines)


def _num(value: Any, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise _damaged(f"{what} is not a number")
    return float(value)


def _bool(value: Any, what: str) -> bool:
    if value is None:
        return False
    if not isinstance(value, bool):
        raise _damaged(f"{what} is not true or false")
    return value


def _coord(value: Any) -> int:
    number = _num(value, "a position")
    lo, hi = COORD_RANGE
    if not lo <= number <= hi:
        raise _damaged("a position far off the page")
    return int(round(number))


def _box(value: Any) -> list[int]:
    values = _lst(value, "a box")
    if len(values) != 4:
        raise _damaged("a box that is not four numbers")
    box = [_coord(v) for v in values]
    if box[2] <= box[0] or box[3] <= box[1]:
        raise _damaged("a box of no size")
    return box


def _points(value: Any) -> list[list[int]]:
    points = _lst(value, "an outline's points", MAX_POINTS)
    out = []
    for p in points:
        pair = _lst(p, "a point")
        if len(pair) != 2:
            raise _damaged("a point that is not two numbers")
        out.append([_coord(pair[0]), _coord(pair[1])])
    return out


def _hex_colour(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    code = value.strip().lower()
    if re.fullmatch(r"#[0-9a-f]{6}([0-9a-f]{2})?", code):
        return code[:7]
    return None


def _canon_runs(value: Any) -> list[dict[str, Any]]:
    runs = _lst(value, "a text's runs", MAX_TEXT)
    out = []
    total = 0
    for raw in runs:
        run = _obj(raw, "a run")
        t = _str(run.get("t"), "a run's text", lines=True)
        if run.get("break") == "hard":
            t += "\n"
        total += len(t)
        if total > MAX_TEXT:
            raise _too_large(f"a text longer ({MAX_TEXT} characters at most)")
        item: dict[str, Any] = {"t": t}
        if run.get("em") is True or run.get("strong") is True:
            item["em"] = True
        scale = run.get("scale")
        if isinstance(scale, (int, float)) and not isinstance(scale, bool) and math.isfinite(scale) \
                and SCALE_RANGE[0] <= scale <= SCALE_RANGE[1] and scale != 1:
            item["scale"] = scale
        out.append(item)
    return _merged_runs(out)


def _canon_style(value: Any) -> dict[str, Any]:
    raw = _obj(value, "a region's style")
    out: dict[str, Any] = {}
    font = _str(raw.get("font"), "a style's font").strip()
    out["font"] = font[:NAME_LIMIT] or "speech"
    if raw.get("weight") is not None:
        out["weight"] = int(min(1000, max(1, round(_num(raw["weight"], "a weight")))))
    if raw.get("italic") is not None:
        out["italic"] = _bool(raw["italic"], "italic")
    if raw.get("line_height") is not None:
        height = _num(raw["line_height"], "a line height")
        if height > 0:
            out["line_height"] = height
    colour = _hex_colour(raw.get("color"))
    if colour is not None:
        out["color"] = colour
    if raw.get("strokes") is not None:
        strokes = []
        for stroke in _lst(raw["strokes"], "strokes", 100):
            stroke = _obj(stroke, "a stroke")
            colour = _hex_colour(stroke.get("color"))
            strokes.append({"color": colour} if colour is not None else {})
        out["strokes"] = strokes
    for key, low in (("size", 1), ("tracking", -UNIT)):  # (lengths: whole numbers of 1/10000 of the page's height)
        if raw.get(key) is not None:
            length = int(round(min(max(_num(raw[key], f"a style's {key}"), -UNIT), UNIT)))
            if length and length >= low:
                out[key] = length
    if raw.get("effects") is not None:  # (anything a file holds read as `render.effects` reads it: within bounds)
        code = effects_code(_obj(raw["effects"], "a style's effects"))
        if code:
            out["effects"] = json.loads(code)
    return out


def _clean_x(value: Any, left_out: list[int]) -> Any:
    """A file's ``x-taslation`` with every string cleaned as one from a file made elsewhere (a translation's line
    breaks kept) and every font name (under "font") a plain family name or none, counted in *left_out*
    (`backup._clean_tree`); {} for one that is no object."""
    if not isinstance(value, dict):
        return {}
    return backup._clean_tree(value, left_out, lines=True)


def _bounds(points: list[list[int]]) -> list[int] | None:
    if not points:
        return None
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    box = [min(xs), min(ys), max(xs), max(ys)]
    return box if box[2] > box[0] and box[3] > box[1] else None


def _canon_region(raw: Any, left_out: list[int]) -> tuple[str, int | None, dict[str, Any], Any] | None:
    """A file's region in the one shape `_neutral_of` gives (its id, its rank, its fields, its ``x-taslation``);
    None for one with no place on the page (no box, no outline, no shape to erase). Damaged for a field of another
    type; a value the format does not name is its default (a kind: speech; who wrote it: a machine)."""
    region = _obj(raw, "a region")
    rid = _str(region.get("id"), "a region's id")[:100]
    order = region.get("order")
    rank = int(_num(order, "a region's order")) if order is not None else None
    out: dict[str, Any] = {}
    kind = _str(region.get("kind"), "a region's kind")
    out["kind"] = kind if kind in KINDS else "speech"
    if region.get("text") is not None:
        by = _str(region.get("by"), "who wrote a region")
        out["by"] = by if by in BY else "machine"
        out["text"] = _canon_runs(region["text"])
    for key in ("speaker", "subject", "context"):
        value = " ".join(_str(region.get(key), f"a region's {key}").split())
        if value:
            out[key] = value
    if _bool(region.get("placed"), "placed"):
        out["placed"] = True
    container = _obj(region.get("container"), "a region's container")
    shape = _points(container.get("shape"))
    if shape:
        out["container"] = {"shape": shape}
    erase = _obj(region.get("erase"), "a region's erase")
    method = _str(erase.get("method"), "an erase method")
    kept: dict[str, Any] = {}
    if method == "none" or method in OWN_ERASES:
        kept["method"] = method
        colour = _hex_colour(erase.get("color")) if method == "fill" else None
        if colour is not None:
            kept["color"] = colour
        if method in OWN_ERASES and erase.get("grow") is not None:
            grow = int(round(min(max(_num(erase["grow"], "an erase's growth"), -UNIT), UNIT)))
            if grow:
                kept["grow"] = grow
    mask = _obj(erase.get("mask"), "an erase mask")
    shapes = [_points(s) for s in _lst(mask.get("shapes"), "an erase mask's shapes", line_layers.MAX_SHAPES)]
    mask_points = [p for s in shapes for p in s]
    shapes = [s for s in shapes if len(s) >= 3]
    if shapes and len(mask_points) <= line_layers.MAX_MASK_POINTS:  # (a larger one only bounds the region)
        kept["mask"] = {"shapes": shapes}
        try:  # (TASlation's addition: the writer's registration; one of another shape is ignored)
            if mask.get("lock") is not None:
                kept["mask"]["lock"] = line_layers.lock_of(mask["lock"])
        except (ValueError, TypeError, OverflowError):
            pass
    hole = _obj(erase.get("hole"), "an erase hole")
    hole_shapes = [_points(s) for s in _lst(hole.get("shapes"), "an erase hole's shapes", line_layers.MAX_SHAPES)]
    hole_points = sum(len(s) for s in hole_shapes)
    hole_shapes = [s for s in hole_shapes if len(s) >= 3]
    if hole_shapes and hole_points <= line_layers.MAX_MASK_POINTS:  # (a larger one is left out)
        kept["hole"] = {"shapes": hole_shapes}
    if kept:
        out["erase"] = kept
    refs = []
    for item in _lst(region.get("layers"), "a region's layers", 2 * len(line_layers.ROLES)):
        try:
            src = item.get("src") if isinstance(item, dict) else None
            if (item.get("role") not in line_layers.ROLES or not isinstance(src, str) or not src.endswith(".svg")
                    or len(src) > 200 or _PATH_LIKE.search(src) or any(r["role"] == item["role"] for r in refs)):
                raise ValueError("not a layer this version draws")
            refs.append({"role": item["role"], "box": line_layers.box_of(item.get("box")), "src": src})
        except (ValueError, TypeError, AttributeError, OverflowError):
            left_out[1] += 1
    if refs:
        out["layers"] = refs
    out["style"] = _canon_style(region.get("style"))
    placement = _obj(region.get("placement"), "a region's placement")
    box = _box(placement["box"]) if placement.get("box") is not None else _bounds(shape) or _bounds(mask_points)
    if box is None:
        return None
    where: dict[str, Any] = {"box": box}
    mode = _str(placement.get("writing_mode"), "a writing mode")
    if mode in WRITING_MODES:
        where["writing_mode"] = mode
    orientation = _str(placement.get("orientation"), "an orientation")
    if orientation in ORIENTATIONS:
        where["orientation"] = orientation
    for key in ("align", "valign"):
        value = _str(placement.get(key), f"an {key}")
        if value in ALIGNMENTS:
            where[key] = value
    if placement.get("rotate") is not None:
        where["rotate"] = _num(placement["rotate"], "a rotation")
    out["placement"] = where
    return rid, rank, out, _clean_x(region.get(X), left_out)


def _canon_page(raw: Any, fingerprint_kind: str, left_out: list[int]) -> dict[str, Any] | None:
    """A file's page in the shape `page_in` reads; None for one with no fingerprint TASlation can find a page by."""
    page = _obj(raw, "a page")
    fingerprints = []
    for value in _lst(page.get("fingerprints"), "fingerprints", MAX_FINGERPRINTS):
        if isinstance(value, dict):
            kind, value = value.get("kind"), value.get("value")
        else:
            kind = fingerprint_kind
        if kind != FINGERPRINT_KIND:
            continue
        fp = _str(value, "a fingerprint").lower()
        if not _HEX_FP.fullmatch(fp):
            raise _damaged("a fingerprint that is not one")
        fingerprints.append(fp)
    aspect = _num(page["aspect"], "a page's aspect") if page.get("aspect") is not None else 0.0
    if not 0 <= aspect <= 100:
        raise _damaged("a page's aspect that is none")
    regions_raw = _lst(page.get("regions"), "regions", MAX_REGIONS)
    ignore = [_box(b) for b in _lst(page.get("ignore"), "a page's ignored places", MAX_REGIONS)]
    skip = _bool(page.get("skip"), "skip")
    regions = [r for r in (_canon_region(r, left_out) for r in regions_raw) if r is not None]
    notes: dict[str, list[str]] = {}
    for raw_note in _lst(page.get("notes"), "a page's notes", MAX_LIST):
        note = _obj(raw_note, "a note")
        text = _str(note.get("text"), "a note's text", lines=True)
        rid = _str(note.get("region"), "a note's region")
        if text.strip() and rid:
            notes.setdefault(rid, []).append(text)
    contents: list[tuple[dict[str, Any], Any]] = []
    ranks: list[int] = []
    taken: set[str] = set()
    for index, (rid, rank, content, x) in enumerate(regions):
        if rid in notes and rid not in taken and content.get("text") is not None:
            taken.add(rid)
            content["note"] = "\n".join(notes[rid])[:MAX_TEXT]
        contents.append((content, x))
        ranks.append(rank if rank is not None else index + 1)
    if not fingerprints:
        return None
    return {"fingerprint": fingerprints[0], "aspect": aspect, "skip": skip, "ignore": ignore, "regions": contents,
            "ranks": ranks, "x": _clean_x(page.get(X), left_out), "left_out": len(regions_raw) - len(regions)}


def _canon_dictionary(raw: Any, left_out: list[int]) -> dict[str, Any]:
    data = _obj(raw, "the dictionary")
    cast = _lst(data.get("cast"), "people in the cast", MAX_CHARACTERS)
    terms = _lst(data.get("terms"), "terms", MAX_TERMS)
    out_cast = []
    for raw_person in cast:
        person = _obj(raw_person, "a person of the cast")
        item = {k: _str(person.get(k), f"a person's {k}") for k in ("source", "name", "sex", "age", "pronoun",
                                                                     "speech", "role")}
        item["addresses"] = [{"to": _str(_obj(a, "an address").get("to"), "an address"),
                              "as": _str(_obj(a, "an address").get("as"), "an address")}
                             for a in _lst(person.get("addresses"), "addresses", MAX_ADDRESSES)]
        out_cast.append(item)
    out_terms = [{k: _str(_obj(t, "a term").get(k), f"a term's {k}") for k in ("source", "target", "note")}
                 for t in terms]
    style = _obj(data.get("style"), "the dictionary's style")
    guide = {"honorifics": _str(style.get("honorifics"), "honorifics"), "tone": _str(style.get("tone"), "a tone"),
             "rules": [_str(r, "a rule") for r in _lst(style.get("rules"), "rules", 100)]}
    lettering: dict[str, Any] = {}
    for role, raw_ink in _obj(data.get("lettering"), "the dictionary's lettering").items():
        ink = _obj(raw_ink, "a role's lettering")
        kept: dict[str, Any] = {}
        colour = _hex_colour(ink.get("color"))
        if colour is not None:
            kept["color"] = colour
        if ink.get("strokes") is not None:
            kept["strokes"] = [({"color": c} if (c := _hex_colour(_obj(s, "a stroke").get("color"))) else {})
                               for s in _lst(ink["strokes"], "strokes", 100)]
        lettering[clean_incoming(role)] = kept
    return {"cast": out_cast, "terms": out_terms, "style": guide, "lettering": lettering,
            "notes": _str(data.get("notes"), "the dictionary's notes", lines=True),
            "x": _clean_x(data.get(X), left_out)}


@dataclass
class Manifest:
    """What a file's ``manifest.json`` says, checked and cleaned (`_manifest`)."""

    version: str
    kinds: list[str]
    generator: str = ""
    created: str = ""
    work: dict[str, str] = field(default_factory=dict)
    language_tag: str = "und"
    language: str = ""  # TASlation's name for it ("" none)
    translators: list[str] = field(default_factory=list)
    engine: str = ""
    license_notice: str = ""
    fingerprint_kind: str = FINGERPRINT_KIND
    fonts: dict[str, FontRole] = field(default_factory=dict)
    required_fonts: list[RequiredFont] = field(default_factory=list)
    x: dict[str, Any] = field(default_factory=dict)


WORK_FIELDS = ("series", "volume", "title", "author", "publisher", "isbn", "source_language", "reading_direction")


def _family(value: Any, left_out: list[int]) -> str:
    family = font_family(value)
    if family is None:
        left_out[0] += 1
    return family or ""


def _manifest(raw: Any, entries: dict[str, bytes], left_out: list[int]) -> Manifest:
    data = _obj(raw, "the manifest")
    if data.get("format") != FORMAT:
        raise PackError("not a mangamod file: its manifest names another format; nothing was imported")
    version = data.get("version")
    match = re.fullmatch(r"([0-9]{1,4})(?:\.[0-9]{1,4})*", version) if isinstance(version, str) else None
    if match is None:
        raise _damaged("the manifest's version is none")
    if int(match.group(1)) > 1:
        raise NewerFormat(f"the file is made by a newer program (mangamod {version}; this version of TASlation reads "
                          f"1.x); nothing was imported")
    if int(match.group(1)) < 1:
        raise _damaged("the manifest's version is none")
    kinds = [clean_incoming(k) for k in _lst(data.get("kinds"), "kinds", 20) if isinstance(k, str)]
    if not kinds and isinstance(data.get("kind"), str):
        kinds = [clean_incoming(data["kind"])]
    if not kinds:
        kinds = ([TRANSLATION] if any(_PAGE_ENTRY.fullmatch(n) for n in entries) else []) + \
                ([DICTIONARY] if "dictionary.json" in entries else [])
    work_raw = _obj(data.get("work"), "the manifest's work")
    work = {k: clean_text(_str(work_raw.get(k), f"the work's {k}"), NAME_LIMIT) for k in WORK_FIELDS}
    translation = _obj(data.get("translation"), "the manifest's translation")
    tag = clean_text(_str(translation.get("language"), "a language"), 40) or "und"
    translators = []
    for item in _lst(translation.get("translators"), "translators", 100):
        name = item.get("name") if isinstance(item, dict) else item
        name = clean_text(_str(name, "a translator's name"), NAME_LIMIT)
        if name:
            translators.append(name)
    fingerprint = _obj(data.get("fingerprint"), "the manifest's fingerprint")
    fonts: dict[str, FontRole] = {}
    for role, raw_role in list(_obj(data.get("fonts"), "the manifest's fonts").items())[:MAX_FONTS]:
        entry = _obj(raw_role, "a font role")
        families = [f for f in (_family(v, left_out) for v in _lst(entry.get("families"), "families", 20)) if f]
        weight = entry.get("weight")
        fonts[clean_text(role, NAME_LIMIT)] = FontRole(
            families, clean_text(_str(entry.get("generic"), "a generic font"), 40),
            None if weight is None else int(min(1000, max(1, round(_num(weight, "a weight"))))),
            None if entry.get("italic") is None else _bool(entry["italic"], "italic"))
    required = []
    for raw_font in _lst(data.get("required_fonts"), "required fonts", MAX_FONTS):
        entry = _obj(raw_font, "a required font")
        family = _family(entry.get("family"), left_out)
        if not family:
            continue
        needed = _str(entry.get("needed"), "needed")
        required.append(RequiredFont(
            family, [clean_text(_str(s, "a style"), 40) for s in _lst(entry.get("styles"), "styles", 20)],
            [clean_text(_str(r, "a role"), NAME_LIMIT) for r in _lst(entry.get("roles"), "roles", MAX_FONTS)],
            clean_text(_str(entry.get("version"), "a version"), NAME_LIMIT),
            clean_text(_str(entry.get("license"), "a licence"), NAME_LIMIT),
            " ".join(_str(entry.get("source"), "a source").split())[:NAME_LIMIT],
            needed if needed in ("exact", "preferred") else "preferred"))
    x = _clean_x(data.get(X), left_out)
    return Manifest(version=version, kinds=kinds, generator=clean_text(_str(data.get("generator"), "a generator"), 100),
                    created=clean_text(_str(data.get("created"), "a date"), 40), work=work, language_tag=tag,
                    language=language_name(tag), translators=translators,
                    engine=clean_text(_str(translation.get("engine"), "an engine"), NAME_LIMIT),
                    license_notice=" ".join(_str(translation.get("license_notice"), "a licence notice").split())[:1000],
                    fingerprint_kind=clean_text(_str(fingerprint.get("kind"), "a fingerprint's kind"), 60)
                    or FINGERPRINT_KIND,
                    fonts=fonts, required_fonts=required, x=x if isinstance(x, dict) else {})


@dataclass
class Pack:
    """A mangamod file read and checked whole (`read_bytes`), nothing written: its id (the first twelve hex digits of
    its SHA-256: what an import's lines carry, `CachedBubble.origin`), its manifest, its pages as TASlation keeps a
    page (`Page`), its dictionary as a series sheet (None: it holds none), and what reading it left out: pages with no
    fingerprint TASlation finds a page by, regions with no place on their page, font names that are no family name."""

    id: str
    sha256: str
    manifest: Manifest
    pages: list[Page] = field(default_factory=list)
    sheet: Glossary | None = None
    pages_left_out: int = 0
    regions_left_out: int = 0
    fonts_left_out: int = 0
    layers_left_out: int = 0  # SVG layers a page names that were not taken: no such entry, or refused by the profile

    @property
    def layers(self) -> int:
        """The SVG layers taken, each checked against the profile (`svglayer.check`)."""
        return sum(len((r.bubble.layers or {}).get("svg", [])) for p in self.pages for r in p.regions
                   if r.bubble is not None)

    @property
    def kinds(self) -> list[str]:
        return list(self.manifest.kinds)

    @property
    def has_translations(self) -> bool:
        return TRANSLATION in self.manifest.kinds

    @property
    def has_dictionary(self) -> bool:
        return self.sheet is not None

    @property
    def regions(self) -> int:
        return sum(len(p.regions) for p in self.pages)

    @property
    def lines(self) -> int:
        return sum(1 for p in self.pages for r in p.regions if r.bubble is not None)


def read_bytes(data: bytes, check_layers: bool = True) -> Pack:
    """The mangamod file *data*, read and checked whole (see the module's docstring); PackError (TooLarge,
    NewerFormat) for one this version does not take, with a sentence that says why. The SVG layers its regions name
    (``layers``) are read and each checked against the profile (`svglayer.check`): one that is no entry, or that the
    profile refuses, is left out and counted (`Pack.layers_left_out`), the rest of the file taken; without
    *check_layers* (a file this version has just written, `write_translation`) none is read."""
    if len(data) > MAX_FILE:
        raise TooLarge(f"the file is larger than a mangamod file TASlation reads ({MAX_FILE >> 20} MiB); nothing was "
                       f"imported")
    entries, more = _entries(data)
    left_out = [0, 0]
    raws: dict[str, Any] = {}
    for name, raw in entries.items():
        if name != "mimetype":
            raws[name] = _json(raw, name)
            _check_tree(raws[name])
    manifest = _manifest(raws["manifest.json"], entries, left_out)
    digest = hashlib.sha256(data).hexdigest()
    pack = Pack(id=digest[:12], sha256=digest, manifest=manifest)
    if TRANSLATION in manifest.kinds:
        fonts = Fonts(manifest.fonts)
        canons = []
        for ordinal, name in enumerate(sorted(n for n in raws if _PAGE_ENTRY.fullmatch(n)), 1):
            canon = _canon_page(raws[name], manifest.fingerprint_kind, left_out)
            if canon is None:
                pack.pages_left_out += 1
                continue
            pack.regions_left_out += canon["left_out"]
            canons.append((ordinal, canon))
        _read_layers([c for _o, c in canons], more if check_layers else None, left_out)
        for ordinal, canon in canons:
            pack.pages.append(page_in(canon, ordinal, fonts, left_out))
    if DICTIONARY in manifest.kinds and "dictionary.json" in raws:
        canon_dict = _canon_dictionary(raws["dictionary.json"], left_out)
        series = manifest.work.get("series", "")
        pack.sheet = dictionary_in(canon_dict, manifest.fonts, series, manifest.language, left_out)
    pack.fonts_left_out = left_out[0]
    pack.layers_left_out = left_out[1]
    return pack


def _read_layers(canons: Sequence[dict[str, Any]], more: Callable[[Iterable[str]], dict[str, bytes]] | None,
                 left_out: list[int]) -> None:
    """The SVG layers the regions of the pages *canons* name read (*more*: `_entries`' reader) and each checked
    against the profile (`svglayer.check`), in place: a region's ``layers`` then hold each layer's text (``svg``) in
    place of its entry's name; one that is no entry, is not UTF-8 or that the profile refuses is left out and
    counted in *left_out*[1], as is a layer of a region with no text (no line keeps it). *more* None: none is read
    and every one left out uncounted (a file just written, read back to check it)."""
    from . import svglayer

    wanted = {i["src"] for c in canons for content, _x in c["regions"] for i in content.get("layers", ())}
    got = more(sorted(wanted)) if more is not None and wanted else {}
    seen: dict[str, str | None] = {}
    for canon in canons:
        for content, _x in canon["regions"]:
            refs = content.pop("layers", [])
            if more is None or not refs:
                continue
            taken = []
            for ref in refs:
                name = ref["src"]
                if name not in seen:
                    raw = got.get(name)
                    try:
                        if raw is None:
                            raise ValueError("no such entry")
                        svglayer.check(raw)
                        seen[name] = raw.decode("utf-8")
                    except (svglayer.Refused, ValueError, UnicodeDecodeError, MemoryError, RecursionError):
                        seen[name] = None
                text = seen[name]
                if text is None or content.get("text") is None:
                    left_out[1] += 1
                    continue
                taken.append({"role": ref["role"], "box": ref["box"], "svg": text})
            if taken:
                content["layers"] = taken


def open_file(path: Path | str) -> Pack:
    """The mangamod file at *path* (`read_bytes`); OSError when it cannot be read."""
    return read_bytes(_read_file(path))


# --- writing a file ------------------------------------------------------------------------------------------------

def _flat(value: Any) -> bool:
    """Whether *value* is written on one line: a number, a text, true, false, null, or a list of them or of such
    lists (a box, an outline's points)."""
    if isinstance(value, list):
        return all(not isinstance(v, (dict, list)) or (isinstance(v, list) and _flat(v) and
                                                       not any(isinstance(w, list) for w in v)) for v in value)
    return not isinstance(value, dict)


def _pretty(value: Any, depth: int = 0) -> str:
    """*value* as JSON for a person to read: two spaces a level, a box or a list of points on one line."""
    if _flat(value):
        return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(", ", ": "))
    pad, inner = "  " * depth, "  " * (depth + 1)
    if isinstance(value, dict):
        if not value:
            return "{}"
        items = [f"{inner}{json.dumps(k, ensure_ascii=False)}: {_pretty(v, depth + 1)}" for k, v in value.items()]
        return "{\n" + ",\n".join(items) + "\n" + pad + "}"
    return "[\n" + ",\n".join(f"{inner}{_pretty(v, depth + 1)}" for v in value) + "\n" + pad + "]"


def _dumps(value: Any) -> bytes:
    return (_pretty(value) + "\n").encode("utf-8")


def _archive(entries: Sequence[tuple[str, Any]], created: str, files: Sequence[tuple[str, bytes]] = ()) -> bytes:
    """The archive of *entries* (name, JSON) and *files* (name, bytes as they are), after its mimetype; every entry
    dated *created* (YYYY-MM-DD), so that the same content makes the same bytes."""
    try:
        stamp = time.strptime(created[:10], "%Y-%m-%d")
        date_time = (max(1980, stamp.tm_year), stamp.tm_mon, stamp.tm_mday, 0, 0, 0)
    except ValueError:
        date_time = (1980, 1, 1, 0, 0, 0)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        info = zipfile.ZipInfo("mimetype", date_time)
        info.compress_type = zipfile.ZIP_STORED
        info.external_attr = 0o644 << 16
        archive.writestr(info, MIMETYPE.encode("ascii"))
        for name, value in [(n, _dumps(v)) for n, v in entries] + list(files):
            info = zipfile.ZipInfo(name, date_time)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, value)
    return buffer.getvalue()


def _style_name(bold: bool, italic: bool) -> str:
    return "bold italic" if bold and italic else "bold" if bold else "italic" if italic else "regular"


def styles_used(pages: Iterable[dict[str, Any]], fonts: dict[str, FontRole]) -> dict[str, list[str]]:
    """The styles ("regular", "bold", "italic", "bold italic") each role of *fonts* is set in on the pages' entries
    *pages* (`page_out`): a region's own weight and italic, else its role's; with "bold italic" for a region with
    stressed words (TASlation sets them so)."""
    used: dict[str, list[str]] = {}
    for page in pages:
        for region in page.get("regions", []):
            style = region.get("style", {})
            role = style.get("font", "")
            entry = fonts.get(role, FontRole())
            weight = style.get("weight", entry.weight)
            italic = style.get("italic", entry.italic)
            names = [_style_name(weight is not None and weight >= 600, bool(italic))]
            if any(run.get("em") for run in region.get("text") or []):
                names.append("bold italic")
            kept = used.setdefault(role, [])
            kept += [n for n in names if n not in kept]
    return used


def required_fonts(fonts: dict[str, FontRole], styles: dict[str, list[str]] | None = None) -> list[RequiredFont]:
    """The families the map of fonts *fonts* names, each with the styles its roles are set in (*styles*: per role,
    `styles_used`; a role with none there, its own weight and italic) and the roles; what TASlation does not know of
    a font is left empty, and any other font may stand in ("preferred")."""
    found: dict[str, RequiredFont] = {}
    for role, entry in fonts.items():
        own = [_style_name(entry.weight is not None and entry.weight >= 600, bool(entry.italic))]
        for family in entry.families:
            item = found.setdefault(family.casefold(), RequiredFont(family))
            for name in (styles or {}).get(role) or own:
                if name not in item.styles:
                    item.styles.append(name)
            if role not in item.roles:
                item.roles.append(role)
    return list(found.values())


def manifest_json(kind: str, *, created: str, work: dict[str, str], language: str, translators: Sequence[str] = (),
                  engine: str = "", notice: str = "", fonts: dict[str, FontRole] | None = None,
                  required: Sequence[RequiredFont] = (), counts: dict[str, int] | None = None,
                  x: dict[str, Any] | None = None) -> dict[str, Any]:
    """The JSON of a file's ``manifest.json`` (the version this one writes, `VERSION`)."""
    from . import __version__

    out: dict[str, Any] = {"format": FORMAT, "version": VERSION, "kind": kind, "generator": f"TASlation {__version__}",
                           "created": created, "work": {k: work.get(k, "") for k in WORK_FIELDS if k in work or
                                                        k in ("series", "volume") or kind == TRANSLATION},
                           "translation": {"language": language_tag(language) if language else "und"}}
    if kind == TRANSLATION:
        out["translation"].update({"translators": [{"name": n} for n in translators], "engine": engine,
                                   "license_notice": notice})
        out["fingerprint"] = dict(FINGERPRINT_NOTE)
        out["units"] = dict(UNITS_NOTE)
    out["fonts"] = {role: entry.to_json() for role, entry in (fonts or {}).items()}
    out["required_fonts"] = [f.to_json() for f in required]
    if counts is not None:
        out["counts"] = dict(counts)
    if x:
        out[X] = x
    return out


def write_translation(manifest: dict[str, Any], pages: Sequence[dict[str, Any]],
                      layers_left_out: list[int] | None = None) -> bytes:
    """The bytes of a translations' file: *manifest* (`manifest_json`) and the pages' entries (`page_out`), checked
    by reading them back (`read_bytes`) before they are given. A region's SVG layers (its ``layers``, each with its
    text) become entries of their own, ``layers/NNNN/<region id>-<role>.svg`` beside the page's ``pages/NNNN.json``,
    the region naming each by ``src``; past `MAX_ENTRIES` entries, or `MAX_INFLATED` bytes in all, the rest are left
    out (counted in *layers_left_out*[0])."""
    if len(pages) > MAX_PAGES:
        raise TooLarge(f"the book has more pages than a mangamod file holds ({MAX_PAGES} at most); nothing was "
                       f"exported")
    files: list[tuple[str, bytes]] = []
    room = MAX_ENTRIES - 2 - len(pages)  # (the mimetype, the manifest, the pages)
    size = len(_dumps(manifest)) + sum(len(_dumps(p)) for p in pages)
    written = []
    for i, page in enumerate(pages, 1):
        regions = []
        for region in page.get("regions", []):
            drawn = region.get("layers")
            if drawn:
                region = dict(region)
                refs = []
                for item in drawn:
                    raw = item["svg"].encode("utf-8")
                    if len(files) >= room or size + len(raw) > MAX_INFLATED - MAX_ENTRY:
                        if layers_left_out is not None:
                            layers_left_out[0] += 1
                        continue
                    name = f"layers/{i:04d}/{region['id']}-{item['role']}.svg"
                    files.append((name, raw))
                    size += len(raw)
                    refs.append({"role": item["role"], "box": item["box"], "src": name})
                if refs:
                    region["layers"] = refs
                else:
                    region.pop("layers")
            regions.append(region)
        written.append({**page, "regions": regions})
    entries = [("manifest.json", manifest), *((f"pages/{i:04d}.json", page) for i, page in enumerate(written, 1))]
    data = _archive(entries, manifest["created"], files)
    _check_written(data)
    return data


def write_dictionary(manifest: dict[str, Any], dictionary: dict[str, Any]) -> bytes:
    """The bytes of a dictionary's file, checked by reading them back (`read_bytes`) before they are given."""
    data = _archive([("manifest.json", manifest), ("dictionary.json", dictionary)], manifest["created"])
    _check_written(data)
    return data


def _check_written(data: bytes) -> None:
    try:
        read_bytes(data, check_layers=False)  # (its layers were checked when they were drawn)
    except TooLarge as e:
        raise TooLarge(str(e).replace("the file holds", "the book holds").replace("nothing was imported",
                                                                                 "nothing was exported")) from None


__all__ = [
    "DICTIONARY", "FORMAT", "LANGUAGE_TAGS", "MIMETYPE", "SUFFIX", "TRANSLATION", "VERSION", "X", "FontRole", "Fonts",
    "Manifest", "NewerFormat", "Pack", "PackError", "Page", "Region", "RequiredFont", "TooLarge", "dictionary_in",
    "dictionary_out", "engine_name", "language_name", "language_tag", "license_notice", "line_json", "manifest_json",
    "markup_of", "open_file", "page_in", "page_out", "plain_family", "read_bytes", "region_in", "region_out",
    "required_fonts", "role_fonts", "runs_of", "sniff", "styles_used", "write_dictionary", "write_translation",
]
