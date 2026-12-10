"""Cleaning of short texts kept beside the book: no control characters, no links, bounded length.

Everything a reader types into the premises goes through ``clean_text``, and
so do a colophon's details and the model's notes for the reader; a note that
reads like a line of the book is left out (`looks_like_a_line`). Nothing here
reads or judges the book.

What comes in a file made elsewhere (an imported backup, `backup.py`; one day a file made by someone else) is cleaned
more strictly before anything of it is kept: ``clean_incoming`` drops every control and format character but the two
joiners some scripts need, and ``font_family`` takes a font's family name only, never a path or a file, which the font
lookup would open (`render.fonts.resolve_font` takes a path to a font file as a name too, for what the reader types on
their own computer).
"""

from __future__ import annotations

import functools
import re
import sys
import unicodedata
from typing import Any

# C0/C1 controls, zero-width and bidi-control characters, BOM; tab and newline are handled by split()
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f​-‏ -‮⁠-⁤﻿]")
URL_RE = re.compile(r"(?i)(?:https?://|ftp://|file://|www\.)\S+")
# a run of Japanese long enough to be a line of the book rather than a name or a term
JAPANESE_LINE_RE = re.compile(r"[぀-ヿ㐀-䶿一-鿿ー々]{30,}")


def clean_text(value: Any, limit: int) -> str:
    """One line of plain text: controls and links removed, whitespace collapsed, at most *limit* characters."""
    s = str(value or "")
    s = CONTROL_RE.sub("", s)
    s = URL_RE.sub("", s)
    s = " ".join(s.split())
    return s[:limit]


def looks_like_a_line(value: str) -> bool:
    return bool(JAPANESE_LINE_RE.search(value))


READING_LIMIT = 500  # characters of a reading a person types (a bubble's Japanese is far shorter)


def clean_reading(value: Any, limit: int = READING_LIMIT) -> str:
    """A reading of a region's Japanese as a person typed it (the region editor's "Read as:"): one line, as the OCR
    gives it (line breaks dropped, no space put in their place), controls removed, the ends trimmed, at most *limit*
    characters. Held in memory only, as every reading is."""
    s = CONTROL_RE.sub("", "".join(str(value or "").splitlines()))
    return s.strip()[:limit]


# --- what a file made elsewhere brings ----------------------------------------------------------------------------

# The format characters a text from a file made elsewhere keeps (`clean_incoming`): ZWNJ and ZWJ. Hindi and Bengali,
# target languages whose lettering HarfBuzz shapes (`render.shaping`), choose with them whether two letters make a
# conjunct or a half form (Bengali writes ra with ya-phala as RA ZWJ VIRAMA YA, and ZWNJ keeps a conjunct apart);
# Arabic may join a letter so too; ZWJ joins an emoji sequence, which the lettering keeps together
# (`render.lettering.clusters`). Every other one goes: the bidirectional embeddings, overrides and isolates
# (U+202A-202E, U+2066-2069) and marks (LRM, RLM, ALM), which can make a text show in another order than it is
# kept, the zero-width space and word joiner, the BOM, the soft hyphen, the invisible tag characters (U+E0000 on),
# which can carry text no one sees. The lettering does not use those: it lays Arabic and Hebrew out right to left
# itself, without the bidirectional algorithm (`render.typeset.display_form`), Thai is broken into words by Windows'
# break iterator (`render.breaks.thai_words`), and no line breaks at a soft hyphen.
KEPT_JOINERS = "\u200c\u200d"


@functools.cache
def _format_spans() -> str:
    """The characters of the Unicode categories Cf (format; but KEPT_JOINERS), Cs (half a character: a lone
    surrogate, which no file can be written with) and Zl, Zp (the line and paragraph separators), as ranges of a
    regular expression's class, from the Unicode database of this Python (looked up once, in some 0.2 s)."""
    spans: list[list[int]] = []
    for code in range(sys.maxunicode + 1):
        if unicodedata.category(chr(code)) in ("Cf", "Cs", "Zl", "Zp") and chr(code) not in KEPT_JOINERS:
            if spans and spans[-1][1] == code - 1:
                spans[-1][1] = code
            else:
                spans.append([code, code])
    return "".join(f"\\U{a:08x}-\\U{b:08x}" for a, b in spans)


@functools.cache
def _incoming(lines: bool) -> re.Pattern[str]:
    """The characters `clean_incoming` drops: the C0 controls (tab and newline kept with *lines*), DEL and the C1
    controls, and those of `_format_spans`."""
    controls = r"\x00-\x08\x0b-\x1f\x7f-\x9f" if lines else r"\x00-\x1f\x7f-\x9f"
    return re.compile("[" + controls + _format_spans() + "]")


def clean_incoming(value: str, lines: bool = False) -> str:
    """*value*, a text that came in a file made elsewhere, as it may be kept: without the control characters (with
    *lines* a tab and a newline stay: a translation's own line breaks), the format characters but KEPT_JOINERS (the
    bidirectional controls, the zero-width ones, the invisible tag characters ...), half characters and the line and
    paragraph separators. Nothing else changes: every letter, mark, space and sign stays, a private-use character too
    (`speakers.MARK`). Text that has none of those is returned as it is."""
    return _incoming(lines).sub("", value)


FONT_NAME_LIMIT = 60  # characters of a font family name (the sheet's and the region editor's fields keep as many)
# what a font file's name ends in (more than `render.fonts.FONT_SUFFIXES`, which the lookup opens: every kind)
FONT_FILE_SUFFIXES = (".ttf", ".otf", ".ttc", ".otc", ".woff", ".woff2", ".eot", ".fon", ".fnt", ".pfa", ".pfb",
                      ".pfm", ".afm", ".dfont", ".bdf", ".pcf")
_FONT_NAME_SIGNS = frozenset(".,'&+()-_")


def font_family(value: Any) -> str | None:
    """A font family name that came in a file made elsewhere, as it may be kept: the name, its ends trimmed, when it
    is a plain family name ("Comic Neue", "Noto Sans JP", "ＭＳ ゴシック") - letters of any script with their marks,
    digits, spaces and ``. , ' & + ( ) - _`` alone, at most FONT_NAME_LIMIT characters, not ending in a font file's
    suffix (FONT_FILE_SUFFIXES); "" for no name (none, or spaces); None for anything else, which is to be left out:
    a path (``\\\\host\\share\\x.ttf``, ``C:\\Fonts\\x.ttf``, ``~/x.ttf``), a file's name, a control or format
    character, a longer text, what is no text at all. The font lookup takes a path to a font file as a name too, on
    this computer (`render.fonts.resolve_font`, for what the reader types there): a name from someone else's file
    would have Windows contact the host a UNC path names, and hand it the Windows user's NTLM hash, and the font
    library read a file of theirs."""
    if value is None:
        return ""
    if not isinstance(value, str):
        return None
    name = value.strip()
    if not name:
        return ""
    if len(name) > FONT_NAME_LIMIT or name.casefold().endswith(FONT_FILE_SUFFIXES):
        return None
    for ch in name:
        kind = unicodedata.category(ch)
        if not (kind[0] in "LM" or kind in ("Nd", "Zs") or ch in _FONT_NAME_SIGNS):
            return None
    return name


__all__ = ["FONT_FILE_SUFFIXES", "FONT_NAME_LIMIT", "KEPT_JOINERS", "READING_LIMIT", "clean_incoming", "clean_reading",
           "clean_text", "font_family", "looks_like_a_line"]
