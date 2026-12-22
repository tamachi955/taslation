"""The page pipeline: fingerprint -> cache? -> detect -> OCR -> translate -> erase -> typeset.

Everything here works on in-memory images. The only things that persist are
the text-only translation cache (see ``taslation.cache``) and the reader's own
annotations and series sheet (see ``taslation.annotations``). A page that is
already in the cache is composited straight away without OCR or the language
model.

Two ways of working:

* ``process()``: one page now (live reading). Translates with the series sheet and
  the last pages as context.
* ``scan()`` + ``commit_unit()``: used by the work behind the reader
  (`backlog`). ``scan()`` reads a page turned past (detection + OCR) and keeps
  only text and geometry; the backlog translates its lines, and
  ``commit_unit()`` stores each result in the cache.

What was translated is always kept: a page unit with one real translation or
more is stored even when a bubble got none. The entry is then marked
(`CachedPage.incomplete`), the bubble stays untranslated on the page, and the
next reading of the page (``process()`` or ``scan()``) asks for what is
missing, and only that.

``process(events=...)`` also tells a window how the page fills in while it is
translated (``PageFill``): the regions as soon as they are found, each one as
it is read, each one lettered as its translation arrives, then the finished
page.

Shown again: a page from the cache that this session lettered before comes back from memory
(``shown_pages``, `render.memo.ShownPages`) while its capture area has the very same pixels and nothing its
lettering is made from changed (`_shown_key`): no detection, no erase, no typesetting. A region's live erase is kept
too (``erased_regions``, by `erase_key`), so a page whose pixels changed elsewhere erases only what changed; a
page from the cache that must wait for the inpainting model is sent first as an early look (`_early_look`). All
of it in memory only.

What the pipeline says is a `taslation.messages.Message` (a ``str`` with a
``code`` and ``params``): the progress callback gets the stages of a page
(``pipeline.stage_finding``, ``pipeline.stage_reading`` {done, total},
``pipeline.stage_translating`` {bubbles, translator}, ``pipeline.stage_rendering``), ``PageResult.error`` is the Message of what went
wrong, and `summary` is a finished page's line (``pipeline.from_cache`` /
``pipeline.translated``). ``process(cancel=...)`` and ``scan(cancel=...)`` stop
between regions while reading, before and during the request to the model and
before rendering, and raise `Cancelled`; a page cancelled before its
translation came back leaves nothing in the cache. ``process`` (and ``scan``
of a page behind the reader) also stops in the detection - before the layout
model's pass, between its page units, never waiting for the classical
detectors beside it once cancelled, between and within the classical
detectors -, before the other readers read a region, while the rooms of the
translations are measured and between the regions of the render; never between
a translation that came back and its storing (a page unit is stored whole, or
not at all), and nothing of a detection stopped is kept (a page is detected
whole or not at all).
"""

from __future__ import annotations

import copy
import functools
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from difflib import SequenceMatcher
import hashlib
import inspect
import logging
import math
import os
import re
import threading
import time
import unicodedata
import weakref
from collections import Counter, OrderedDict, deque
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any, Callable, Iterator, Sequence

import cv2
import numpy as np
from PIL import Image

from . import analysis
from . import budget
from . import fingerprint as fp
from . import linememo
from . import locate_large
from . import protect
from . import size_mix
from . import soundwords
from .size_mix import SizeMix
from .pageimages import ErasedRegion, packed_mask, region_digest
from .render.memo import Detections, ErasedRegions, ShownPages, changed_pixels, pixels_digest, rows_digest, signature
from .devices import StageTimes
from .gpuwake import GpuWake
from . import layers as line_layers
from .cache import INDEXED_WITHIN, SAME_BOX, BookCache, CachedBubble, CachedPage, seal_of
from .name_variants import RunLine
from .colophon import AUTHOR_LABELS, LABELS
from .headings import heading, labels_in, printed
from .detect import layout as layout_model
from .detect import prose as prose_lines
from .detect.beyond import ocr_view
from .detect.bubbles import fill_holes, sides_of
from .detect.dashes import glyph_in, line_dashes
from .detect.layout import LayoutModel, Shaper, cover_of, covered, model_regions, take_shape
from .detect.textblocks import block_mask
from .detect.tilt import Tilt, Upright, ink_frame, lettering_tilt, region_ink
from .annotations import (ERASE_ONLY, READING_DIRECTIONS, BookAnnotations, BookArea, Glossary, StyleGuide,
                          clean_book_settings, join_premises, unit_side)
from .review import OCR_UNSURE, flags_for
from .terms import spelt_right
from .textclean import clean_reading, clean_text
from .config import Settings
from PIL import ImageOps

from .detect import (
    BubbleDetector,
    DetectorConfig,
    TextBlockConfig,
    TextBlockDetector,
    drop_nested,
    focus_oversized,
    is_dark,
    merge_regions,
    order_on_page,
)
from .ocr.charspot import (CharspotReading, OcrEngine, charspot_accepts, looks_japanese, read_crop, size_sample,
                           usual_size)
from .regions import (ERASED, NESTED, PAPER_TIER, apply_order_hints, region_meta, Box, PageResult, TextRegion, box_iou,
                      nested_share)
from .render import artwork, layerdraw, own_erase, pagescale, recorder, tone
from .render import route as erase_route
from .render import (FontSpec, Lettering, balance_marks, erase_region, find_font, layout_text, make_lettering,
                     resolve_font, text_room)
from .annotations import LetteringStyle, RegionStyle, effects_of, ink_of
from .render import covers, drawable, strip_marks
from .render.erase import LINK_LEVELS, MANUAL_KINDS, erase_strokes
from .render.fonts import script_of
from .render.rooms import holds_text, in_own_room, room_mask, shifted, share_rooms
from .render.typeset import (FIT_KINDS, OVERRUN_PX, QUARTER_TURNS, TURN_TALL, UNCAPPED_KINDS, Lettered, TextFormat,
                              fitted_frame, frames_for, ink_rgb, letter_text, overrun_region, page_caps, region_cap,
                              tried)
from .render import plate as plates
from .render.vertical import layout_stacked, stacked_room
from .subjects import KEYS as SUBJECT_KEYS
from .subjects import known as known_subject
from .translate import TranslationError, Translator
from .translate import base as _base
from .translate.base import (GrowingContext, accepts, ask_again_romanised, ask_for_missing, context_fits, grows_context,
                             uses_room, worth_asking_again)
from .translate.continuation import facts_of
from .translate.renderings import BookNames, NamedPremises
from .messages import Cancelled, Message, check_cancel, message_of  # (check_cancel: raise Cancelled once set)
from . import streaming
from .streaming import LineStream

ProgressFn = Callable[[str], None]  # gets a Message (a str with .code and .params): the stage of the page
EventFn = Callable[[str, dict[str, Any]], None]  # (kind, data): how the page fills in, see PageFill
SlowFn = Callable[[float], None]  # the model has said nothing for this many seconds (once per request)


def turn_away(cancel: threading.Event) -> None:
    """*cancel* set for a page the reader turned away from (the window: the viewer shows another page): the lines its
    request answered by then are kept, the page marked as lacking the rest (`keeps_answered`), so that its next reading
    asks only for the rest; Stop's cancel (set alone) keeps nothing of the page. When it was turned away from is kept
    on it (``turned_at``, `time.monotonic`: the analysis log's ms of a page turned past, `backlog.Tracking`)."""
    if getattr(cancel, "turned_at", None) is None:
        cancel.turned_at = time.monotonic()  # type: ignore[attr-defined]
    cancel.keeps_answered = True  # type: ignore[attr-defined]
    cancel.set()


def keeps_answered(cancel: threading.Event | None) -> bool:
    """Whether *cancel* was set by `turn_away`."""
    return cancel is not None and bool(getattr(cancel, "keeps_answered", False))


class _NoAnswer(Exception):
    """A request beside a page's failed (`Pipeline.large_part`): the look ends with nothing found."""


class _Timer:
    def __init__(self) -> None:
        self.t = time.perf_counter()
        self.timings: dict[str, float] = {}

    def lap(self, name: str) -> None:
        now = time.perf_counter()
        self.timings[name] = self.timings.get(name, 0.0) + (now - self.t)
        self.t = now


TITLE_SCALE = 3.0  # characters this many times the book's usual size, loose and without a mark of speech, are a title ...
TITLE_LINES = 3  # a title page: the title, the author's name, a badge or a line of credit
TITLE_SHARE = 0.03  # ... and so are characters this share of their page's height (dialogue a hundredth or so)
BIG_UNSURE = 2.5  # loose lettering this many times the body lettering's size (`big_size`) ...
BODY_SHARE = 1 / 30  # ... the body's taken as this share of its unit's height at the most (a cover has none)
PRINT_LINES = 4  # lines set across in one block of the layout model's: print (a blurb), not lettering
SAME_BLOCK = 0.8  # ... a line this much inside the block's text box is one of its lines
GLYPH_REACH_ERASE = 4.0  # glyphs: ink a bubble's text box holds outside its mask is lettering up to this long ...
EDGE_KEEP = 4  # ... and off the box's edge by this many px (there, it is the outline)
LEFT_OUT_LEAST = 8  # px of a piece at 24 px glyphs, at the least (with the glyph's square)
CHAR_GROW = 0.15  # of a glyph: how far past the reading's character box the lettering of a plain box is painted out
WHOLE_GLYPH = 0.5  # ... and the rest of a dark piece it holds part of that lies within this much of a glyph past it
WHOLE_SIZE = 2.0  # ... and is no longer than this many glyphs (`Pipeline._whole_glyphs`; a strand of hair is longer)
HOLE_LINES = 2.5  # glyphs: a dark piece longer than this in a plain box's bubble is its outline (`Pipeline._off_lines`)
HOLE_RUN = 1.2  # ... and of it, within a character's box, what runs straight on this many glyphs (no glyph's stroke)
RING_OWN = 0.75  # of the pixels round ink joined to a line (dark or light, but the line's straight run): the bubble's
#                  own paper and its other lettering make it lettering (`_left_out`) ...
LINE_SIDE = 0.35  # ... unless more than this share of them is that straight run (a sliver of the line along it: a
#                   glyph joined to the outline had at most 0.26 of it, the outline's inner edge 0.48)
JOINED_HELD = 0.25  # ... and at least this share of it lies in the model's text box (a glyph its edge cut had 0.46
#                     of it there, a tail's tip by its foot 0.04),
JOINED_LONGEST = 1.5  # ... it is no longer than this many glyphs (the made-up column's glyphs 1.0, stretches of an
#                       outline whose gap let the page in 2.1 and 2.3) ...
JOINED_STROKE = 0.4  # ... and no stroke of it is wider than this much of a glyph (the widest disc in it: the made-up
#                      column's glyphs 0.24, a tail's tip or root at the outline 0.43 to 0.48);
JOINED_CHAR = 0.5  # ... and where the reading gave its characters' boxes, this share of it lies in one of them (a
#                    quarter glyph grown: a curved stretch of a thin outline, a tail's tip, lay outside them all)
ROOM_JOIN = 0.35  # of a glyph: the closing that joins what `_left_out` took to a bubble's room (`_room_with`)
LINE_DASHES = True  # a long dash opening or closing a line past its lettering box is taken into it (`_take_dashes`)
DASH_GROW = 0.2  # of a glyph (3 px at the least) round such a dash: the box it adds (its white ring, off the edge)
LOOSE_KINDS = ("text", "text-dark")  # lettering with nothing round it (a closed block is "text-on-page", "text-on-dark")
ON_ART_KINDS = ("text", "text-dark", "text-on-page", "text-on-dark")  # lettering set on the page's ground
DISPLAY_KIND = "shout"  # (one of `UNCAPPED_KINDS`) the kind display lettering on the art is capped as
OWN_PART: Any = object()  # `Pipeline._set_text`: the region's own part set larger (`TextRegion.large`), if any
ROOM_GLYPHS = 2.0  # a model's single line of lettering on the page is lettered in a room grown by this many glyphs
ONE_LINE = 0.5  # a glyph this share of its lettering box's short side: the lettering is one column (or row)
LARGE_LETTERING = 2.0  # glyphs this many times the book's usual size (the readable one at least) are display lettering
ENCLOSED_LARGE = 2.0  # ... and this many times that again in a closed block (its enclosure is mostly a bubble's)
PANEL_SURE = 0.8  # a region this much inside the box of the panel it was put in is in that panel (its room stays in it)
# Large lettering (the display size or more, `Pipeline._display_size`) set on the page in a bubble's paper
# (`Pipeline._shell_of`): hand lettering in a bubble - a cry in brush strokes, a stroke run on through its characters -
# that the classical detectors took for a drawing (one piece too large for a glyph) and the layout model for lettering
# of its own, not a bubble's text. Left as lettering set on the page it was a sound word, its translation set at its
# slant in its own narrow box (a column: a fifth of the original's size) and its erase the one of lettering on the
# drawing. A bubble's paper is light (dark) paper closed all round the lettering box (`artwork.closed_interior`) that
# its lettering fills - no more than SHELL_ROOM_MOST times the box, and a bubble's largest share of the page
# (`Settings.max_bubble_area_ratio`) -, as round as a bubble (its area SHELL_SOLID of its convex hull at least), whose
# ink lies within SHELL_INK_REACH glyphs of the box all but SHELL_FOREIGN of the lettering's own (more: the paper holds
# a drawing, a panel's, never painted over as a bubble's paper is). Measured on the sample set's pages at full size
# (the 16 regions a first version took a bubble for, at 12 times the box and any shape): the two cries filling round
# bubbles had paper 1.0 and 1.1 times their box, round 0.95 and 0.93; the rest - lines in paper drawn round them
# irregularly (left as before), white grounds round sound words and drawings - were rounder than 0.85 three times,
# their paper 1.8 to 4.0 times the box (two of them, 1.8 and 2.2, still pass)
SHELL_ROOM_MOST = 3.0
SHELL_SOLID = 0.85
SHELL_INK_REACH = 1.0  # glyphs (the lettering box's short side where none was measured: a column's width)
SHELL_FOREIGN = 0.05
# The original lettering left as it is (`TextRegion.plate`, `render.plate`): an erase that left this share of the
# lettering's ink (its reading's characters' boxes, else its lettering box) as it was, within PLATE_SAME levels, failed
# (the paper fill takes only the lettering next to a stroke on a ground that is not flat, or nothing it took for a
# line), and its strokes stood under the translation; the drawing is put back as it was and the translation goes on a
# plate. The lettering's ink is what its box holds past its ground's own: the share of ink in a ring GROUND_RING glyphs
# wide round the box (a tone's lines, a drawing's, which a right erase keeps, counted as lettering judged a page's
# lettering on a tone a failure). Lettering of fewer than PLATE_INK_LEAST ink pixels (at the page's scale) is not judged
ERASE_LEFT_MOST = 0.5
PLATE_SAME = 8
PLATE_INK_LEAST = 40
GROUND_RING = 1.0
PLATE_FAILED = True  # an erase of lettering on the page judged so: its translation on a plate (False: as erased)
PAPER_ROOM = True  # a model bubble whose shape leaves out the lettering its paper holds takes that paper, all of it,
# for its room and its erase (`artwork.bubble_paper`, `_detect`; False: the shape as before)
# A page in colour (`artwork.colour_page`): its lettering on the art stays as drawn and its translation goes on a plate
# beside it (`_colour_kept`; False: as before, display lettering alone, by `_display_kept`). Erased, it came out on the
# owner's colour pages as a logo not erased under its translation, a saturated glyph half dissolved beside two left
# whole (the inpainting's hole was the glow alone: saturated blue is no ink by its grey), a column filled flat yellow,
# glyph fragments under outlined lines, and on a computer without the inpainting the paper fill paints a flat patch on
# the picture; the ring round each region, which `_display_kept` and `_big_unsure` ask for its colour, is a dark
# ground on a cover (no colour), so neither acted. Kept, the picture stays whole and the translation reads on its plate.
COLOUR_KEPT = True
PLATE_BODY = 24  # px at the page's scale: the body lettering's size, the least a plate on a page in colour is set from
PLATE_COLOUR_INK = 64  # levels in a channel off the ground's colour: lettering's ink on a page in colour, in place of
#                        its grey (`_erase_failed`)


def detector_from_settings(settings: Settings) -> BubbleDetector:
    return BubbleDetector(
        DetectorConfig(
            white_threshold=settings.white_threshold,
            dark_threshold=settings.dark_threshold,
            min_area_ratio=settings.min_bubble_area_ratio,
            max_area_ratio=settings.max_bubble_area_ratio,
            min_size=settings.min_bubble_size,
            take_columns_beyond=settings.take_columns_beyond,
            split_lobes=settings.split_joined_bubbles,
        )
    )


def mask_polygon(mask: np.ndarray) -> list[tuple[float, float]]:
    """Coarse outline of the mask (local pixel coordinates), used to re-create it later."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []
    contour = max(contours, key=cv2.contourArea)
    approx = cv2.approxPolyDP(contour, 0.01 * cv2.arcLength(contour, True), True)
    return [(float(p[0][0]), float(p[0][1])) for p in approx]


def polygon_mask(poly: Sequence[tuple[int, int]], width: int, height: int) -> np.ndarray:
    mask = np.zeros((max(1, height), max(1, width)), np.uint8)
    if len(poly) >= 3:
        pts = np.array([[int(x), int(y)] for x, y in poly], dtype=np.int32).reshape(-1, 1, 2)
        cv2.fillPoly(mask, [pts], 255)
    return mask


# (not ・ and ー, full or half width: dots and a dash in a line of any language)
_KANA_RE = re.compile(r"[぀-ヺヽ-ヿｦ-ｯｱ-ﾟ]")
_HAN_RE = re.compile(r"[㐀-䶿一-鿿豈-\ufaff\U00020000-\U0003ffff]")
_HANGUL_RE = re.compile(r"[ᄀ-ᇿ\u3130-\u318fꥠ-\ua97f가-\ud7ff]")
# The targets written without Han and Hangul (`ui/constants.LANGUAGES` but Chinese and Korean; the alphabets and
# abugidas alike): those two scripts in a reply are the model not having translated. A target not named here, a
# Cantonese or a 日本語 a reader typed in, is not judged: Korean may hold hanja, Chinese names may hold anything.
_TARGETS_WITHOUT_HAN = frozenset({
    "english", "spanish", "portuguese", "french", "german", "italian", "polish", "dutch", "turkish", "indonesian",
    "vietnamese", "russian", "thai", "arabic", "hebrew", "hindi", "bengali"})
_SFX_RE = re.compile(r"^[ァ-ヺーヽヾｦ-ﾟっ！!？?…・、。ッー〜~ ]{1,6}$")
_LATIN_RE = re.compile(r"[A-Za-zＡ-Ｚａ-ｚ]")
_DIGIT_RE = re.compile(r"[0-9０-９]")
_SPEECH_MARK_RE = re.compile(r"[!?！？…‥。、〜～~―—ー]")


_JA_STANDARD_RE = re.compile(
    r"[぀-ヿ㐀-䶿一-鿿ｦ-ﾟ"  # kana, kanji
    r"、-〃「-』〜‥…—―・ー"  # 、。〃「」『』〜‥…―ー・
    r"！（），．？～!?.,'\"\-~() ]"  # ！（），．？～ and ASCII punctuation
)


def is_sound_effect(text: str) -> bool:
    """Short katakana-only text (e.g. a drawn onomatopoeia) rather than dialogue."""
    return bool(_SFX_RE.match(text.strip()))


def japanese_share(text: str) -> float:
    """Share of characters that belong in Japanese dialogue (kana, kanji, usual punctuation)."""
    if not text:
        return 0.0
    return len(_JA_STANDARD_RE.findall(text)) / len(text)


WORDS_CARRY = 2  # kana and kanji read ...
WORDS_SURE = 0.8  # ... this surely carry a reading whose digits and Latin letters keep its Japanese share low ...
WRITTEN_SHARE = 0.6  # ... when this share of it is kana, kanji, digits, Latin letters or the usual punctuation


def words_carry(text: str, confidence: float) -> bool:
    """Whether a reading that is not mostly Japanese (`japanese_share`) is lettering all the same: digits and Latin
    letters beside its Japanese (3年B組, 100万円, OKです, 第1話 and a title in Latin letters), not a drawing read as
    symbols. It holds `WORDS_CARRY` kana and kanji or more, read with `WORDS_SURE` or more, and `WRITTEN_SHARE` of it
    is written (kana, kanji, digits, Latin letters, the usual punctuation); a drawing's reading is mostly symbols, or
    unsure (on the test volume and OpenMantra the readings it lets through were lines of lettering; see the
    benchmark's notes in the architecture). What it lets through is judged on as any reading: set across with Latin
    letters or digits it is still print (`looks_like_print`)."""
    if not text or confidence < WORDS_SURE or len(_WORDS_RE.findall(text)) < WORDS_CARRY:
        return False
    written = len(_JA_STANDARD_RE.findall(text)) + len(_LATIN_RE.findall(text)) + len(_DIGIT_RE.findall(text))
    return written >= WRITTEN_SHARE * len(text)


PRINT_WORDS = 4  # kana and kanji of a heading read with its subtitle in Latin letters after it: lettering, not print


def subtitled(text: str) -> bool:
    """Whether a reading is a Japanese heading and its subtitle in Latin letters read after it, as one: `PRINT_WORDS`
    kana and kanji or more and no Latin letter or digit before the first Latin letter, no kana or kanji after it, fewer
    than three digits, nothing that only print holds (`headings.printed`). A viewer's panel that names a store or a
    format in Latin letters names it first or in its sentence (a Latin word, then Japanese): print, as before; so is a
    subtitle set above its heading, read first."""
    first = _LATIN_RE.search(text)
    if first is None:
        return False
    head, tail = text[:first.start()], text[first.start():]
    return (len(_WORDS_RE.findall(head)) >= PRINT_WORDS and not _DIGIT_RE.search(head) and not _WORDS_RE.search(tail)
            and len(_DIGIT_RE.findall(text)) < 3 and not printed(text))


def looks_like_print(text: str, text_box: Box) -> bool:
    """Horizontal text with Latin letters or several digits: viewer widgets, colophons, prices, URLs.

    Manga dialogue is almost always vertical and almost never mixes in Latin
    letters or strings of digits; the reader's own panels (ratings, store
    buttons) and the imprint page do. Those are not worth translating. A
    Japanese heading read with its subtitle in Latin letters (`subtitled`) is
    lettering.
    """
    w, h = text_box[2] - text_box[0], text_box[3] - text_box[1]
    if w <= 1.5 * h:
        return False
    if not (len(_LATIN_RE.findall(text)) >= 2 or len(_DIGIT_RE.findall(text)) >= 3):
        return False
    return not subtitled(text)


def over_budget(spending: budget.PageBudget, result: Any, line: dict[str, Any] | None) -> None:
    """A page over its time budget (`budget`: S1, reading fails) said in the log: its seconds and budget, its slowest
    stage and, with the analysis log on, its slowest helper (else "not timed"), and what LaMa was refused."""
    stages = dict(getattr(result, "timings", None) or {})
    stage = max(stages.items(), key=lambda kv: kv[1]) if stages else ("none", 0.0)
    helpers = {k: v for k, v in ((line or {}).get("helpers") or {}).items() if isinstance(v, list) and v}
    helper = max(helpers.items(), key=lambda kv: kv[1][0]) if helpers else None
    logging.getLogger(__name__).warning(
        "a page over its time budget (S1): %.1f s of %.0f s; slowest stage %s %.1f s; slowest helper %s; LaMa "
        "refused %s", spending.spent(), spending.seconds, stage[0], float(stage[1]),
        f"{helper[0]} {helper[1][0]:.0f} ms" if helper else "not timed (the analysis log is off)",
        ", ".join(f"{k} {v}" for k, v in sorted(spending.refused.items())) or "nothing")


def loose(r: TextRegion) -> bool:
    """Lettering with nothing round it: set on the page, or a model's bubble the classical detectors found no outline
    for (its classical shape, taken after the reading, is the plain box)."""
    return r.kind in LOOSE_KINDS or (r.after is not None and r.after.tier == 3) or (r.from_model and r.tier == 3)


def big_size(sizes: Sequence[float], usual: float, unit_box: Box) -> float:
    """The character size from which loose lettering is large (`Pipeline._big_unsure`, `Pipeline._display_kept`):
    `BIG_UNSURE` times the body lettering's size - the least of the page's usual size (*usual*), the book's so far (the
    median of *sizes*) and `BODY_SHARE` of its unit's height (*unit_box*); 0 with none of them."""
    body = [v for v in (float(usual), float(np.median(sizes)) if sizes else 0.0,
                        BODY_SHARE * (unit_box[3] - unit_box[1])) if v > 0]
    return BIG_UNSURE * min(body) if body else 0.0


def title_unit(read: Sequence[TextRegion], usual: float, height: int = 0) -> bool:
    """Whether the regions *read* as text on a page unit (*height* px tall) are its titles: a title page or a chapter's
    opening page (the title, its badge, the author's name). Every one is loose lettering (`loose`: set on the page, or
    a model's region the classical detectors found no outline for) with no mark of speech and no sound effect, and one
    at least is set far above the book's lettering (its largest character, a title's furigana aside): `TITLE_SCALE`
    times its *usual* size, or `TITLE_SHARE` of the unit's height (a book's first pages, with no lettering of its own
    to compare yet). A title stands nearly alone: at most
    `TITLE_LINES` lines on the unit. A unit with one line of speech is no title page (a shout set large on a page of
    dialogue stays), nor is a page of narration."""
    if not read or len(read) > TITLE_LINES or any(not loose(r) or _SPEECH_MARK_RE.search(r.source_text) or is_sound_effect(r.source_text)
                       for r in read):
        return False
    return any(r.char_size >= TITLE_SCALE * usual or (height and r.char_size >= TITLE_SHARE * height) for r in read)


def printed_lines(regions: Sequence[TextRegion]) -> list[TextRegion]:
    """The regions read as text that are lines of a printed block: `PRINT_LINES` or more horizontal lines (`looks_like_
    print`'s shape) lying in one text box of the layout model, which saw them as one block (a back cover's blurb, an
    advertisement, a colophon), with the model's region itself. Manga lettering runs down; a block of lines set across
    is print. Without the layout model there is no such box, and nothing changes. A heading (`headings.heading`: a
    contents list's rows) is never print, nor counted as a line of print."""
    read = [r for r in regions if r.status == "untranslated" and r.source_text and not r.kind.startswith("manual")
            and not heading(r.source_text)]
    out: list[TextRegion] = []
    for m in regions:
        if not m.from_model or m.kind in ("bubble", "dark-bubble"):
            continue
        t = m.text_box
        lines = [r for r in read if r is not m and _across(r.text_box)
                 and _box_inter(r.text_box, t) >= SAME_BLOCK * max(1, _box_area(r.text_box))]
        lines_in = sum(max(1, round((r.text_box[3] - r.text_box[1]) / max(1.0, r.char_size or 1.0))) for r in lines)
        if lines_in >= PRINT_LINES:
            out.extend(r for r in [*lines, m] if r not in out and r in read)
    return out


def _across(box: Box) -> bool:
    return box[2] - box[0] > 1.5 * (box[3] - box[1])


def _box_area(b: Box) -> int:
    return max(0, b[2] - b[0]) * max(0, b[3] - b[1])


def _box_inter(a: Box, b: Box) -> int:
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def looks_like_credit(text: str, text_box: Box) -> bool:
    """Lettering loose on the page that names rather than says: no kana and no mark of speech, set horizontally, or
    with a colophon's label in it (publisher, author, ...) whichever way it runs. Japanese speech carries kana or a
    mark; a name, a title or a publisher's line on a cover or a title page has neither. A caption in a box of its own
    is not asked (`Pipeline._judge`), and a reader's rectangle reads whatever it holds."""
    if _KANA_RE.search(text) or _SPEECH_MARK_RE.search(text):
        return False
    flat = unicodedata.normalize("NFKC", text).upper()
    if any(label in flat for label in (*LABELS, *AUTHOR_LABELS)):
        return True
    return text_box[2] - text_box[0] > 1.5 * (text_box[3] - text_box[1])


_WORDS_RE = re.compile(r"[぀-ヺヽ-ヿ㐀-䶿一-鿿々〆ｦ-ｯｱ-ﾟ]")  # kana and kanji: what a line has to translate


def sheet_renderings(sheet: Glossary | None) -> list[str]:
    """Every rendering *sheet* writes down: terms, names, forms of address. Longest first, for taking them out."""
    if sheet is None:
        return []
    found = {e.rendering for e in sheet.entries} | {c.rendering for c in sheet.characters}
    found |= {form for c in sheet.characters for form in c.addresses.values()}
    return sorted((r.strip() for r in found if r.strip()), key=len, reverse=True)


def foreign_script(output: str, target_language: str, sheet: Glossary | None = None) -> bool:
    """Whether *output* holds Han or Hangul in a target written without them (`_TARGETS_WITHOUT_HAN`), outside the
    renderings of *sheet* (a reader who wants 剣 kept in the English says so there)."""
    if target_language.split("(")[0].strip().lower() not in _TARGETS_WITHOUT_HAN:
        return False
    if not (_HAN_RE.search(output) or _HANGUL_RE.search(output)):
        return False
    for rendering in sheet_renderings(sheet):
        output = output.replace(rendering, "")
    return bool(_HAN_RE.search(output) or _HANGUL_RE.search(output))


def is_real_translation(source: str, output: str, target_language: str = "English",
                        sheet: Glossary | None = None) -> bool:
    """Reject outputs that are no translation: those must never reach the cache.

    The source again is a copy when the source has words in it (kana or kanji); a line without any (punctuation
    alone, "……" or "!?"; a number) is its own translation, as professional translations keep it. Kana in the
    output means the Japanese was copied (Chinese targets legitimately contain Han characters, so only kana
    counts); so does Han or Hangul in a target written without them, unless *sheet* has that rendering
    (`foreign_script`). A reply running in a loop is no translation either (`looping_reply`).
    """
    if output.replace(" ", "") == source.replace(" ", "") and (not output.strip() or _WORDS_RE.search(source)):
        return False
    lang = target_language.strip().lower()
    if _KANA_RE.search(output) and not lang.startswith(("japanese", "ja", "日本")):
        return False
    return not foreign_script(output, target_language, sheet) and not looping_reply(output, source)


def lettering_size(text_box: Box, source_text: str, lo: int, hi: int) -> int:
    """Size of the original lettering, from its box and its character count, within [lo, hi]."""
    area = max(1, (text_box[2] - text_box[0]) * (text_box[3] - text_box[1]))
    glyph = (area / max(1, len(source_text.replace(" ", "")))) ** 0.5
    return int(max(lo, min(hi, round(glyph))))


def direction_of(region: Any) -> str:
    """The text direction the reader set for *region* (`RegionStyle.direction`; "" for none)."""
    style = getattr(region, "style", None)
    return getattr(style, "direction", "") or ""


def translation_room(mask: np.ndarray, text_box: Box, source_text: str, settings: Settings, kind: str = "bubble",
                     x0: int = 0, y0: int = 0, font: str = "", direction: str = "") -> int:
    """Characters of translation a region has room for at the size of its original lettering (readable at
    least), or 0 when it has plenty (more than the translation of *source_text* is likely to need). *font* is
    the family name the series sheet suggests, if any; *direction* the region's text direction (turned a quarter:
    the room of the mask turned, its width and height swapped; stacked: the cells its columns hold). A tall, narrow
    bubble with an Auto direction (`TURN_TALL`) whose lettering may be turned (``fit_tries``) has the larger of its
    rooms across and turned: what it holds either way, as its lettering takes the one that sets it larger."""
    s = settings
    if not s.readable_font_size:
        return 0
    size = lettering_size(text_box, source_text, s.readable_font_size, max(s.readable_font_size, 18))
    spec = find_font(s.font_path, s.fonts_dir, "", s.target_language, font)
    centre = None
    if kind in ("text", "text-dark"):
        centre = ((text_box[0] + text_box[2]) / 2.0 - x0, (text_box[1] + text_box[3]) / 2.0 - y0)
    if direction in QUARTER_TURNS:
        mask = np.ascontiguousarray(mask.T)
        centre = (centre[1], centre[0]) if centre is not None else None
    if direction == "stacked":
        room = stacked_room(mask, size, s.line_spacing, centre)
    else:
        room = text_room(mask, spec.path, size, s.line_spacing, spec.bold_variation, centre)
        if (not direction and kind in FIT_KINDS and "turn" in s.fit_tries
                and mask.shape[0] >= TURN_TALL * mask.shape[1]):
            room = max(room, text_room(np.ascontiguousarray(mask.T), spec.path, size, s.line_spacing,
                                       spec.bold_variation, None))
    likely = 2 * len(source_text.replace(" ", ""))  # a translation runs to about twice the characters
    return max(4, room) if room < likely else 0


# --- scan results (text + geometry only; no pixels) -------------------------------

@dataclass
class ScannedRegion:
    bbox: Box
    text_box: Box
    poly: list[tuple[float, float]]  # bubble interior outline, local to bbox
    source_text: str
    status: str  # untranslated (= Japanese text) | not-japanese | ocr-empty | ocr-unavailable | erase (`ERASED`)
    order: int = 0
    kind: str = "bubble"
    ocr_confidence: float = 1.0
    pieces: int = 0  # dark pieces the detector counted in the region
    speaker: str = ""  # reader-made facts, handed to the model with the text
    tag: str = ""
    continues: bool = False
    remark: str = ""
    subject: str = ""  # the subject the line leaves out (`TextRegion.subject`), written into the line for the model
    room: int = 0  # characters of translation the region has room for at the size of its lettering (0 = plenty)
    aliases: tuple[Box, ...] = ()  # the boxes of the regions it was read in place of (a classical repeat of its lettering)
    angle: float = 0.0  # degrees its lettering is turned counter-clockwise (`TextRegion.angle`)
    reused_text: str = ""  # the translation kept for an identical line before it (`TextRegion.reused_text`)
    # the part of its Japanese lettered larger than the rest (`TextRegion.size_mix`); memory only: it indexes the Japanese
    size_mix: Any = None
    joined: bool = False  # a paragraph the reading made of pieces (`TextRegion.joined`)
    kept: str = ""  # its original lettering stays as drawn, its translation on a plate (`TextRegion.kept`)
    hand: bool = False  # large lettering in a bubble's paper (`TextRegion.hand`)

    @property
    def is_japanese(self) -> bool:
        return self.status == "untranslated"

    @property
    def mask(self) -> np.ndarray:
        """The erase mask rebuilt from the outline (for fitting a translation without the page image)."""
        return polygon_mask([(int(x), int(y)) for x, y in self.poly], self.bbox[2] - self.bbox[0],
                            self.bbox[3] - self.bbox[1])


CARRY_IOU = 0.7  # (see-through mode) a unit read with bars painted over is the one on show when their boxes meet so
CARRY_SAME_BITS = 6  # ... and its entry is the same one within so many bits (`BookCache.add`'s *replace_within*)
CORRECTIONS_HELD = 500  # readings a person corrected that a session keeps (`Pipeline.corrected_readings`)


@dataclass
class CorrectedReading:
    """A reading a person corrected in the region editor (`Pipeline.correct_reading`): on the page of *fingerprint*,
    in the box *box* (normalised to its page unit), where the OCR read *misread* ("" when it read nothing), *text* is
    read. For the rest of the session only: memory, never stored, never logged."""

    fingerprint: str
    box: tuple[float, float, float, float]
    misread: str
    text: str


@dataclass
class ScannedUnit:
    index: int
    box: Box  # content box in capture coordinates
    fingerprint: str
    aspect: float
    regions: list[ScannedRegion] = field(default_factory=list)  # regions still to translate
    cached: bool = False  # every text region is already in the translation cache: nothing to translate
    kept: list[CachedBubble] = field(default_factory=list)  # cached bubbles confirmed by the current detection
    dropped: int = 0  # cached bubbles no current text region corresponds to (removed from the cache)
    stored_fingerprint: str = ""  # fingerprint of the cache entry this unit matched ("" = not in the cache yet)

    def japanese(self) -> list[ScannedRegion]:
        return [r for r in self.regions if r.is_japanese]

    def normalize(self, box: Box) -> tuple[float, float, float, float]:
        return fp.PageUnit(self.box, self.fingerprint, self.index).normalize(box)


@dataclass
class PageScan:
    width: int
    height: int
    units: list[ScannedUnit] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)  # (s: fingerprint, detect, ocr - the read behind the reader's)

    @property
    def fingerprints(self) -> list[str]:
        return [u.fingerprint for u in self.units]

    @property
    def bubbles(self) -> int:
        return sum(len(u.japanese()) for u in self.units)


def scanned_bubble(unit: ScannedUnit, region: ScannedRegion, text: str, flags: Sequence[str] = (),
                   large: tuple[int, int, float] | None = None) -> CachedBubble:
    """The cached bubble of *region*, a region of the scanned *unit*, translated as *text* (*large*: the part of it set
    larger, `CachedBubble.large`): its box and its outline in the unit's terms, as `Pipeline.commit_unit` stores it."""
    pu = fp.PageUnit(unit.box, unit.fingerprint, unit.index)
    x0, y0 = region.bbox[0], region.bbox[1]
    poly = [pu.normalize((int(x) + x0, int(y) + y0, int(x) + x0, int(y) + y0))[:2] for x, y in region.poly]
    return CachedBubble(box=pu.normalize(region.bbox), text=text, poly=poly, flags=list(flags), angle=region.angle,
                        reused=bool(region.reused_text) and region.reused_text == text,
                        large=locate_large.checked(text, large), joined=region.joined, sfx=region.tag == "sfx",
                        kept=region.kept, hand=region.hand)


def erases(region: Any) -> bool:
    """Whether the render erases *region*: a translation to letter in its place, or "erase only"."""
    return (region.status == "translated" and bool(region.translated_text)) or region.status == ERASED


@dataclass
class _Done:
    """How `PageFill` finished a region for good (`_finish_group`): what its pixels hung on then, checked again at the
    page's end (`PageFill._stands`)."""

    seq: int  # its group's number, in the order the groups were finished
    text: str  # its translation ("": erased only)
    read: Box  # the parts of the page its erase and lettering read and write (`Pipeline.finish_bounds`)
    write: Box
    room: tuple[bool, Box]  # whether it was lettered in a room of its own (`_art_room`), and that room's box
    cap: int
    mask_before: np.ndarray  # its mask before its erase, and after it (the very array)
    mask: np.ndarray
    ceded: Any  # the part of its room it gave up (the very object)
    large: Any
    style: str
    tag: str
    erased: bool  # erased only (`ERASED`)
    box: tuple[Any, Any, Any]  # its box, text box and lettering box


class PageFill:
    """How a page fills in while it is translated, told through *emit*(kind, data) for a window to draw:

    * ``regions``: {"boxes": [(x0, y0, x1, y1), ...], "size": (width, height)} - the text regions about to be read,
      in capture coordinates, as soon as detection is done and the cache has had its say (a page that comes from
      the cache announces none);
    * ``read``: {"index", "status", "box"} - a region has been read; "untranslated" means Japanese to translate,
      any other status that it is left as it is; *box* is where it is now (reading can take back a column the
      detection had taken in);
    * ``translated``: {"index", "text", "box", "patch"} - a region lettered: *patch* is the page in *box* with the
      region erased and *text* typeset in it. A translation that arrives while the model is still writing the
      others is lettered at once; one that changes afterwards (shortened to fit, given the series sheet's
      renderings) comes again, and one that is dropped comes with "" and the region as it was. With ``"final":
      True`` the region is finished for good (`final_text`): *patch* is the finished page's in *box*;
    * ``page``: {"image"} - the finished page, rendered from scratch exactly as without the events. A page from the
      cache whose lettering waits for the inpainting model on the art comes twice (`Pipeline._early_look`): first
      with {"image", "early": True}, lettered at once with the paper fill there (after a ``regions`` with no boxes,
      so that a window takes it as a page filling in), then finished.

    The indices count the announced regions. The patches come from a working copy of the page on which each region
    is erased and lettered as its translation comes, in the finished page's order where it meets regions lettered
    before it (`_letter`: those are lettered anew with it, every one erased before any is lettered, as
    `Pipeline._render` letters a page), so that a region's erase never takes a neighbour's lettering away - a joined
    bubble's patch would cover its neighbour's first letters until the finished page came; ``page`` is exact. Nothing
    here is written anywhere: the events carry pixels from memory to memory.

    A translation handed over while the model writes on is lettered on the drafts' thread (`DRAFTS_BESIDE`,
    `_drafts_pool`), in the order they came, so that the model's next line is asked for at once; `wait` waits for
    them, and `settle` and `finish` do so first: the regions are what the drafts left them (an erase may cut a mask
    back) before anything else of the page looks at them. The sizes the drafts measure are kept for the page while
    nothing a measure depends on changed (`Pipeline.cap_sizes`' *measured*).

    With ``size_caps = "original"`` and the fill erase (`FINISH_PER_REGION`) a region is finished for good on the
    drafts' thread as soon as its final translation is handed over (`final_text`) and what its pixels hang on is there
    (`_next_group`: its unit and the units near it read, the regions before it that it hangs on finished, its original
    lettering measured), with the regions whose parts written meet; the page's end does only what is left
    (`complete`), or renders the page whole where what was finished cannot stand (`_stands`)."""

    def __init__(self, pipeline: "Pipeline", rgb: np.ndarray, emit: EventFn, cancel: threading.Event | None = None):
        self.pipeline = pipeline
        self.rgb = rgb
        self.emit = emit
        self.cancel = cancel  # (the page's: a region being finished stops at its next erase or lettering once set)
        self._dropped = False  # (`wait` with *drop*: the page stopped, nothing more of it is finished)
        self.analysed = analysis.current()  # (the page's record in the analysis log: its drafts timed on it)
        self.spending = budget.current()  # (the page's time budget: its drafts spend of it)
        self.regions: list[TextRegion] = []  # the announced regions (held, so their ids stay theirs)
        self.index: dict[int, int] = {}  # id(region) -> its index
        self.shown: dict[int, str] = {}  # index -> the text lettered on the working copy
        self.boxes: dict[int, Box] = {}  # index -> the part of the page its lettering changed
        self.work: np.ndarray | None = None
        self._pending: list[Future[Any]] = []  # what was handed to the drafts' thread and not waited for
        self._measured: dict[int, Any] = {}  # the sizes the drafts measured (`Pipeline.cap_sizes`' *measured*)
        # the drafts layer (`early_draft`): lines answered before their unit was read to its end, lettered on copies
        # of their regions on a copy of the page; index -> (the copy, its text), and where each one changed the page
        self.early: dict[int, tuple[TextRegion, str]] = {}
        self.early_boxes: dict[int, Box] = {}
        self.early_work: np.ndarray | None = None
        self._early_since: dict[int, float] = {}
        self._early_off = False
        self._early_count = {"early_lettered": 0, "early_withdrawn": 0, "withdrawn_ms": []}
        # each region finished for good as soon as it may be (`FINISH_PER_REGION`, `page_plan`): the page with the
        # finished regions erased (`fin_erased`: what an erase reads, as `_render` erases every region before it letters
        # any) and with them lettered too (`fin_page`: the finished page as far as it goes)
        s = pipeline.settings
        self.finishing = False
        self.units: list[list[TextRegion]] = []  # the page's units' regions in their order (the plans' very lists)
        self.unit_ready: list[bool] = []  # whether a unit's regions are read and in their order (`ready`)
        self.blocks: dict[int, list[Box]] = {}  # a unit not ready -> the parts of the page its regions may change
        self.finals: dict[int, str] = {}  # id(region) -> its final translation ("": none), as `final_text` gave it
        self.done: dict[int, _Done] = {}  # id(region) -> how it was finished
        self.final_boxes: dict[int, Box] = {}  # announced index -> the part of the page its final patch covers
        self.fin_erased: np.ndarray | None = None
        self.fin_page: np.ndarray | None = None
        self.spoiled = ""  # why what was finished cannot stand for the page's render ("": it stands)
        self._closing = False  # (`complete`: every status final)
        self._groups = 0
        self._finish_wanted = (FINISH_PER_REGION and getattr(s, "size_caps", "original") != "page"
                               and getattr(s, "erase_mode", "fill") == "fill")

    def link(self, scanned: "ScannedRegion", region: TextRegion) -> None:
        """A scan's *scanned* region is the announced *region*: a translation of the one letters the other."""
        i = self.index.get(id(region))
        if i is not None:
            self.index[id(scanned)] = i

    def announce(self, regions: Sequence[TextRegion]) -> None:
        """*regions* announced (``regions``: the boxes of all announced so far). Announced again with more (a paragraph
        set across that the reading made, `Pipeline._prose`), a window takes the boxes afresh: what it was told of the
        regions before (each one read, each one lettered) is told again."""
        again = bool(self.regions)
        for r in regions:
            if id(r) not in self.index:
                self.index[id(r)] = len(self.regions)
                self.regions.append(r)
        if self.regions:
            h, w = self.rgb.shape[:2]
            self.emit("regions", {"boxes": [r.bbox for r in self.regions], "size": (w, h)})
        if again:
            for r in list(self.regions):
                if r.status not in ("detected", "unmatched"):
                    self.read(r)
            if self.work is not None:
                for i, text in sorted(dict(self.shown).items()):
                    if i in self.boxes:
                        self._send(i, text, self.boxes[i])
                for i, box in sorted(dict(self.final_boxes).items()):  # (and the finished ones, as finished)
                    self._send(i, self._done_text(i), box, final=True)
            if self.early:  # (and the drafts layer's, from its thread)
                self._pending.append(_drafts_pool().submit(self._early_resend))

    def read(self, region: TextRegion) -> None:
        i = self.index.get(id(region))
        if i is not None:
            self.emit("read", {"index": i, "status": region.status, "box": region.bbox})

    def draft(self, region: "TextRegion | ScannedRegion", text: str) -> None:
        """A translation that came in while the model is still writing: lettered now, when it is a real one - on the
        drafts' thread with `DRAFTS_BESIDE`, after those that came before it (`wait`). A failure here costs only the
        early look; it never reaches the translation."""
        if DRAFTS_BESIDE:
            self._pending.append(_drafts_pool().submit(self._draft, region, text))
        else:
            self._draft(region, text)

    def beside(self, task: Callable[[], None]) -> None:
        """*task* done on the drafts' thread, after what was handed to it before; an error of it comes out of `wait`."""
        self._pending.append(_drafts_pool().submit(task))

    def wait(self, drop: bool = False) -> None:
        """Every draft handed to the drafts' thread lettered and every task done; with *drop* (the page stops), those
        not begun are dropped and nothing is raised; else the first error of a task is raised here. A page that stops
        ends its drafts layer here (`early_end`, whose task may have been among those dropped): nothing it lettered
        stays on show that the page's own lettering does not show."""
        pending, self._pending = self._pending, []
        if drop:
            self._dropped = True  # (a region being finished stops at its next erase or lettering, `_halt`)
            for job in pending:
                job.cancel()
        error: BaseException | None = None
        for job in pending:
            if job.cancelled():
                continue
            try:
                job.result()
            except BaseException as e:  # noqa: BLE001 - a draft raises nothing (`_draft`): a task's, said below
                error = error or e
        if drop:
            self._early_end()  # (the drafts' thread has nothing left of the page: done on this one)
        if error is not None and not drop:
            raise error

    def _draft(self, region: "TextRegion | ScannedRegion", text: str) -> None:
        """`draft`, done."""
        with analysis.adopt(self.analysed), budget.adopt(self.spending):
            self._drafted(region, text)

    def _drafted(self, region: "TextRegion | ScannedRegion", text: str) -> None:
        try:
            i = self.index.get(id(region))
            text = balance_marks((text or "").strip())
            if i is None or not text or self.shown.get(i) == text or id(region) in self.done:  # (finished for good)
                return
            if not self.pipeline.real_translation(region.source_text, text):
                return
            if i in self.shown:  # the model wrote the bubble twice: the page is lettered again with the new one
                self._reletter({i: text})
            else:
                self._letter(i, text)
        except Exception:  # noqa: BLE001 - the finished page is rendered on its own
            pass

    def settle(self, regions: Sequence[TextRegion]) -> None:
        """The final translations of *regions* (after `tighten`): the ones not lettered yet are lettered; when one
        that is lettered changed or went, the working copy is lettered again and the changed ones are sent."""
        self.settle_texts([(r, r.translated_text if r.status == "translated" and r.translated_text else "")
                           for r in regions])

    def settle_texts(self, finals: Sequence[tuple["TextRegion | ScannedRegion", str]]) -> None:
        """`settle` with the final text of each region given ("": none), once the drafts are done (`wait`). While the
        page finishes region by region (`finishing`), those that may be are finished first (`_advance`); a finished
        one whose final text is another spoils what was finished (`complete` renders the page whole)."""
        self.wait()
        if self.finishing:
            for r, text in finals:
                done = self.done.get(id(r))
                if done is not None and done.text != text:
                    self.spoiled = self.spoiled or "text"
                self.finals[id(r)] = text
            with analysis.adopt(self.analysed), budget.adopt(self.spending):
                self._advance()
            finals = [(r, text) for r, text in finals if id(r) not in self.done]
        final = {self.index[id(r)]: text for r, text in finals if id(r) in self.index}
        changed = {i: t for i, t in final.items() if i in self.shown and self.shown[i] != t}
        new = {i: t for i, t in final.items() if t and i not in self.shown}
        if changed:
            self._reletter({**changed, **new})
            return
        for i in sorted(new):
            self._letter(i, new[i])

    def finish(self, image: Image.Image) -> None:
        self.wait(drop=True)  # (none waits by now: every page that drafts waits for its drafts before it is stored)
        self.emit("page", {"image": image})

    def _cap_shown(self) -> None:
        h, w = self.rgb.shape[:2]
        # (the same parts as before, the very objects, while unchanged; a region finished keeps the part it has)
        self.pipeline.share_rooms([r for r in self.regions if id(r) not in self.done], (w, h),
                                  [r for r in self.regions if id(r) in self.done])
        self.pipeline.cap_sizes([self.regions[i] for i in self.shown], list(self.shown.values()),
                                measured=self._measured if DRAFT_SIZES_KEPT else None, pool=self.regions)

    def _letter(self, i: int, text: str) -> None:
        """Region *i* lettered with *text* on the working copy and sent. Where its box meets the part of the page a
        region lettered before changed (`_meeting`, and those in turn), all of them are lettered anew with it
        (`_redraw`: erased first, then lettered, as the finished page is) and each is sent: its erase never takes their
        lettering away."""
        if self.work is None:
            self.work = self.rgb.copy()
        self.shown[i] = text
        self._cap_shown()
        group = sorted({i, *_meeting([self.regions[i].bbox], {j: b for j, b in self.boxes.items()
                                                                if j != i and j in self.shown})})
        if group == [i]:
            self.boxes[i] = self.pipeline.letter_region(self.work, self.regions[i], text, quick=True)
            self._send(i, text, self.boxes[i])
            return
        before = dict(self.boxes)
        self.boxes.update(zip(group, self._redraw(self.work, [(self.regions[j], self.shown[j], before.get(j))
                                                               for j in group])))
        for j in group:
            self._send(j, self.shown[j], _union(before[j], self.boxes[j]) if j in before else self.boxes[j])

    def _redraw(self, page: np.ndarray, members: Sequence[tuple[TextRegion, str, Box | None]]) -> list[Box]:
        """*members* ((region, text, the part of *page* it changed so far, or None)) lettered anew on *page*: the page
        as captured put back where each one changed it, then every one erased and each one lettered
        (`Pipeline.letter_regions`); the part of the page each one changed, in their order."""
        base = self.fin_page if self.fin_page is not None else self.rgb  # (the page with what is finished on it)
        for _r, _t, box in members:
            if box is not None:
                x0, y0, x1, y1 = box
                page[y0:y1, x0:x1] = base[y0:y1, x0:x1]
        return self.pipeline.letter_regions(page, [(r, t) for r, t, _b in members], quick=True)

    def _reletter(self, texts: dict[int, str]) -> None:
        """The working copy lettered again from the page as captured, with *texts* (index -> text, "" = none) in
        place of what was shown (every region erased before any is lettered, `_redraw`); each of them is sent with the
        part of the page it changes now or changed before."""
        before = dict(self.boxes)
        for i, t in texts.items():
            if t:
                self.shown[i] = t
            else:
                self.shown.pop(i, None)
        self.work = (self.fin_page if self.fin_page is not None else self.rgb).copy()  # (what is finished stays)
        self._cap_shown()
        order = sorted(self.shown)
        self.boxes = dict(zip(order, self._redraw(self.work, [(self.regions[i], self.shown[i], None) for i in order])))
        for i in sorted(texts):
            box = before.get(i, self.regions[i].bbox)
            if i in self.boxes:
                box = _union(box, self.boxes[i])
            self._send(i, texts[i], box)

    def _send(self, i: int, text: str, box: Box, final: bool = False) -> None:
        assert self.work is not None
        x0, y0, x1, y1 = box
        patch = Image.fromarray(self.work[y0:y1, x0:x1].copy())
        analysis.lettered(self.analysed)
        data = {"index": i, "text": text, "box": box, "patch": patch}
        if final:  # (a region finished for good: its patch is the finished page's, `_finish_group`)
            data["final"] = True
        self.emit("translated", data)

    # --- each region finished for good as soon as it may be (`FINISH_PER_REGION`) ------------------------------------
    # A region's final patch is its erase and its lettering as the page's render (`Pipeline._render`) does them: every
    # region erased in the page's order on the page, then each lettered in that order. So it hangs on (1) its final
    # translation; (2) the parts of the room it shares with its neighbours (`share_rooms`: only those whose rooms meet
    # its own, and their statuses); (3) the pixels its erase reads (`Pipeline.finish_bounds`: with LaMa its window,
    # whose fill changes where a neighbour erased first inside it changed the picture - 81-89 % of a hole's pixels, by
    # up to 137 grey levels, on made-up drawings -, the same fill twice the very pixels), as the regions before it in
    # the page's order left them and none after it; (4) every erase that writes where it is lettered (its neighbours'
    # stray-lettering and ground fills among them, which stay within their own box and hole); (5) the lettering of the
    # regions before it where it is lettered; (6) its cap (`cap_sizes`, `size_caps = "original"`: its own original
    # lettering, the display size); nothing else. So regions whose parts written meet are finished together (all of
    # them erased, then each lettered, in the page's order: a group), a group waits for every region before it in the
    # page's order whose writes meet what it reads or whose reads meet what it writes, and for the units not read yet
    # (`blocks`) where it may meet them; everything is checked again at the page's end (`complete`).

    def page_plan(self, units: Sequence[tuple[Box, list[TextRegion]]], ready: Sequence[bool]) -> None:
        """(`Pipeline._process`, once the page's units are known) The page's units (their boxes and their regions, the
        very lists the page is lettered from, in the page's order) and which are read and in their order already: the
        page finishes region by region from now on (`FINISH_PER_REGION`, with ``size_caps = "original"`` and the fill
        erase). A unit not read yet keeps the regions that may be finished off the parts of the page its own regions,
        as found, may change (`FINISH_GROW_PX` round them and its box, and round each the part `_around` letters in)."""
        if not self._finish_wanted:
            return
        self.finishing = True
        self.units = [regions for _box, regions in units]
        self.unit_ready = [bool(ok) for ok in ready]
        h, w = self.rgb.shape[:2]
        grow = FINISH_GROW_PX
        for u, ((box, regions), ok) in enumerate(zip(units, ready)):
            if not ok:
                self.blocks[u] = [_grow(tuple(int(v) for v in box), grow, w, h)] + [
                    _grow(_union(r.bbox, _around(r, self.rgb.shape)), grow, w, h) for r in regions]

    def ready(self, regions: list[TextRegion]) -> None:
        """(the worker) The unit whose regions are *regions* (that very list) is read and in its order: what of the
        page may be finished now is, on the drafts' thread."""
        if not self.finishing:
            return
        for u, held in enumerate(self.units):
            if held is regions:
                self.unit_ready[u] = True
                self.blocks.pop(u, None)
        self.beside(self._advance_task)

    def final_text(self, region: "TextRegion | ScannedRegion", text: str) -> None:
        """The final translation of *region* (as the page will keep it: spelt as the sheet spells it, its marks
        balanced; "" none), handed over while the model writes the others: finished for good on the drafts' thread
        when what it hangs on is there, else lettered as a draft until it is. Without finishing, a draft."""
        if not self.finishing:
            self.draft(region, text)
            return
        self._pending.append(_drafts_pool().submit(self._final, region, text))

    def _final(self, region: "TextRegion | ScannedRegion", text: str) -> None:
        with analysis.adopt(self.analysed), budget.adopt(self.spending):
            done = self.done.get(id(region))
            if done is not None:
                if done.text != text:  # (the model wrote the bubble twice: the page's end renders it whole)
                    self.spoiled = self.spoiled or "text"
                return
            self.finals[id(region)] = text
            self._advance()
            if id(region) not in self.done and text and self.spoiled != "cancelled":
                self._drafted(region, text)  # (a draft until what it hangs on is there)

    def _advance_task(self) -> None:
        with analysis.adopt(self.analysed), budget.adopt(self.spending):
            self._advance()

    def _writes(self, r: TextRegion) -> bool:
        """Whether *r* is, or may still be, erased (and lettered) on the page."""
        if self._closing:
            return erases(r)
        if r.status == ERASED:
            return True
        final = self.finals.get(id(r))
        if final is not None:
            return bool(final) and r.status in ("untranslated", "translated")
        return r.status == "untranslated" or (r.status == "translated" and bool(r.translated_text))

    def _final_of(self, r: TextRegion) -> str | None:
        """What *r* is finished with ("": erased only), None while that is not known yet."""
        if r.status == ERASED:
            return ""
        if self._closing:
            return r.translated_text
        final = self.finals.get(id(r))
        if final is not None:
            return final
        return r.translated_text if r.status == "translated" and r.translated_text else None

    def _done_text(self, i: int) -> str:
        r = self.regions[i]
        done = self.done.get(id(r))
        return done.text if done is not None else ""

    def _advance(self) -> None:
        """Every group of regions that may be finished now finished, in the page's order (`_next_group`). A failure
        spoils what was finished: the page's end renders it whole. So does the page's stop (`_halt`), with nothing
        raised here: the page's own thread stops where it looks at its cancel, as without finishing (a page whose
        translation came back is stored whole first; an erase kept is a whole one)."""
        if not self.finishing or self.spoiled:
            return
        try:
            while not self.spoiled:
                self._halt()
                group = self._next_group()
                if group is None:
                    return
                self._finish_group(group)
        except Cancelled:
            self.spoiled = self.spoiled or "cancelled"
        except Exception as e:  # noqa: BLE001 - the page's render does it all then
            self.spoiled = self.spoiled or f"error:{type(e).__name__}"

    def _halt(self) -> None:
        """`Cancelled` once the page stopped (its cancel set, or its drafts dropped): nothing more of it is finished."""
        if self._dropped:
            raise Cancelled()
        check_cancel(self.cancel)

    def _placed(self) -> list[tuple[tuple[int, int], TextRegion]]:
        """The regions of the units read and in their order, with their places in the page's order."""
        return [((u, k), r) for u, regions in enumerate(self.units) if self.unit_ready[u]
                for k, r in enumerate(regions)]

    def _next_group(self) -> list[tuple[tuple[int, int], TextRegion]] | None:
        """The first group (in the page's order) of regions not finished yet that may be finished now, with their
        places; None when none may."""
        large = self.pipeline._display_size()
        writers = [(pos, r) for pos, r in self._placed() if id(r) not in self.done and self._writes(r)]
        if not writers:
            return None
        bounds = [self.pipeline.finish_bounds(self.rgb, r, large) for _pos, r in writers]
        n = len(writers)
        parent = list(range(n))

        def find(a: int) -> int:
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        for a in range(n):
            for b in range(a + 1, n):
                if _meets(bounds[a][1], bounds[b][1]):  # (their writes meet: finished together)
                    parent[find(a)] = find(b)
        groups: dict[int, list[int]] = {}
        for a in range(n):
            groups.setdefault(find(a), []).append(a)
        blocks = [b for u, boxes in self.blocks.items() if not self.unit_ready[u] for b in boxes]
        for members in sorted(groups.values(), key=lambda g: writers[g[0]][0]):
            if any(self._final_of(writers[m][1]) is None for m in members):
                continue
            if not self._closing and any(_glyph_of(writers[m][1]) <= 0 for m in members):
                continue  # (a cap that stands in for an original not measured hangs on the book: at the page's end)
            if any(_meets(bounds[m][1], b) for m in members for b in blocks):
                continue
            inside = set(members)
            if any(writers[p][0] < writers[m][0] and (_meets(bounds[p][1], bounds[m][0])
                                                     or _meets(bounds[p][0], bounds[m][1]))
                   for m in members for p in range(n) if p not in inside):
                continue  # (a region before it that it hangs on, or that hangs on it, is not finished yet)
            return [writers[m] for m in members]
        return None

    @analysis.timed("finish")
    def _finish_group(self, group: Sequence[tuple[tuple[int, int], TextRegion]]) -> None:
        """*group* (regions with their places, in the page's order) finished for good as `_render` does a page: every
        one erased on `fin_erased` (from this session's erases where they hold it), then each lettered on `fin_page`,
        its size, flags and frame kept on it; the patch of each announced one sent (``translated`` with ``final``) from
        the working copy, which takes the finished pixels. What an erase or a lettering changed outside the parts
        `Pipeline.finish_bounds` gives spoils what was finished (`complete` renders the page whole)."""
        p = self.pipeline
        rgb = self.rgb
        h, w = rgb.shape[:2]
        if self.fin_erased is None or self.fin_page is None:
            self.fin_erased, self.fin_page = rgb.copy(), rgb.copy()
        if self.work is None:
            self.work = rgb.copy()
        regions = [r for _pos, r in group]
        texts = [self._final_of(r) or "" for r in regions]
        large = p._display_size()
        analysis.traced(regions)
        held = [r for _pos, r in self._placed() if holds_text(r) and all(r is not q for q in regions)]
        p.share_rooms(regions, (w, h), held)
        bounds = [p.finish_bounds(rgb, r, large) for r in regions]
        keys = [p.erase_key(rgb, r) for r in regions]
        masks = [r.mask for r in regions]
        takes = not p.foreign_cache()
        backgrounds: dict[int, tuple[int, int, int]] = {}
        for k, (r, key, (read, _write, erase)) in enumerate(zip(regions, keys, bounds)):
            self._halt()  # (the page stopped: what was erased so far is whole, and kept; nothing more is done)
            x0, y0, x1, y1 = read
            before = self.fin_erased[y0:y1, x0:x1].copy()
            bg = p._erase_one(self.fin_erased, r, key, takes)
            if not _within(_changed_part(read, before, self.fin_erased), erase):
                self.spoiled = self.spoiled or "erase_reach"
            if r.status != ERASED and texts[k]:
                backgrounds[k] = bg
            else:
                r.letter_flags, r.fitted = (), ""
        for _read, write, _erase in bounds:  # (the erases on the finished page; nothing else of the page is there)
            x0, y0, x1, y1 = write
            self.fin_page[y0:y1, x0:x1] = self.fin_erased[y0:y1, x0:x1]
        lettered = sorted(backgrounds)
        if lettered:
            p.cap_sizes([regions[k] for k in lettered], [texts[k] for k in lettered],
                        pool=[r for regions_ in self.units for r in regions_])
            pil = Image.fromarray(self.fin_page)
            for k in lettered:
                self._halt()
                r = regions[k]
                done = p._set_text(pil, r, texts[k], backgrounds[k], r.style)
                r.font_size, r.letter_flags, r.fitted = done.size, done.flags, done.frame
            after = np.asarray(pil)
            reach = functools.reduce(_union, [b[1] for b in bounds])  # (what the group's lettering may change)
            for k in lettered:
                read, write, _erase = bounds[k]
                window = _union(read, _around(regions[k], rgb.shape))
                x0, y0, x1, y1 = window
                if not _within(_changed_part(window, self.fin_page[y0:y1, x0:x1], after), reach):
                    self.spoiled = self.spoiled or "ink_reach"
            for _read, write, _erase in bounds:
                x0, y0, x1, y1 = write
                self.fin_page[y0:y1, x0:x1] = after[y0:y1, x0:x1]
        self._groups += 1
        analysis.count("finish.groups")
        analysis.count("finish.regions", len(regions))
        if self._closing:
            analysis.count("finish.at_end", len(regions))
        for k, r in enumerate(regions):
            room = _art_room(r, (w, h), large)
            self.done[id(r)] = _Done(seq=self._groups, text=texts[k], read=bounds[k][0], write=bounds[k][1],
                                     room=(room is not r, room.bbox), cap=r.size_cap, mask_before=masks[k],
                                     mask=r.mask, ceded=r.ceded, large=r.large, style=repr(r.style), tag=r.tag,
                                     erased=r.status == ERASED, box=(r.bbox, r.text_box, r.letter_box))
        for k, r in enumerate(regions):  # (the working copy and the drafts layer's take the finished pixels)
            i = self.index.get(id(r))
            x0, y0, x1, y1 = write = bounds[k][1]
            # (its box grown where its erase or lettering changed the page past it, as a draft's: what lies within its
            # part written beyond that is the page as captured, or the finished lettering of another of the group's)
            box = _changed_box(r.bbox, write, rgb[y0:y1, x0:x1], self.fin_page)
            if i is not None and i in self.boxes:
                box = _union(box, self.boxes.pop(i))
            if i is not None:
                self.shown.pop(i, None)
            x0, y0, x1, y1 = box
            self.work[y0:y1, x0:x1] = self.fin_page[y0:y1, x0:x1]
            if self.early_work is not None:
                self.early_work[y0:y1, x0:x1] = self.fin_page[y0:y1, x0:x1]
            if i is not None and not self._closing:
                self.final_boxes[i] = box
                self._send(i, texts[k], box, final=True)
                analysis.count("finish.sent")

    def complete(self, out: np.ndarray, regions: list[TextRegion], cancel: threading.Event | None = None) -> bool:
        """(`Pipeline._process`, at the page's end, *regions* the page's in its order) What is left of the page
        finished (every status final now) and *out* made the finished page, where the regions finished one by one
        stand for the page's render: True. False - `_render` does the page whole, as without finishing - when nothing
        was finished before the page's end, or what was cannot stand (`_stands`: what a region's pixels hang on
        changed since, or the page's order put it after one it went before); the analysis log tells why
        (``finish_redone``)."""
        if not self.finishing:
            return False
        self.wait()
        if not self.done:
            return False
        self._closing = True
        self.unit_ready = [True] * len(self.units)
        self.blocks.clear()
        with analysis.adopt(self.analysed), budget.adopt(self.spending):
            check_cancel(cancel)
            self._advance()
            check_cancel(cancel)
            if not self.spoiled:
                self.spoiled = self._stands(regions)
            if self.spoiled:
                analysis.count("finish.redone")
                analysis.fact("finish_redone", self.spoiled.split(":")[0])
                return False
        assert self.fin_page is not None and self.fin_erased is not None
        h, w = self.rgb.shape[:2]
        rest = [r for r in regions if id(r) not in self.done]
        self.pipeline.share_rooms(rest, (w, h), [r for r in regions if id(r) in self.done])  # (as `_render` sets)
        for r in rest:
            r.letter_flags, r.fitted = (), ""
        analysis.traced(regions)
        analysis.erased(self.fin_erased)
        out[:] = self.fin_page
        return True

    def masks_before(self) -> dict[int, np.ndarray]:
        """id(region) -> the mask each region finished for good was erased with (`_Done.mask_before`): what the page's
        render reads of it (`Pipeline.render_key`), its own mask now being what that erase left it."""
        return {key: done.mask_before for key, done in self.done.items()}

    def _stands(self, regions: list[TextRegion]) -> str:
        """"" when the regions finished one by one give the very page `_render` would make of *regions* now, else
        why not: every region the render erases was finished, as it is now (its translation, status, boxes, style,
        kind, larger part, mask, cap, room, the display size's call and the parts it reads and writes) and in the
        page's order (*regions* the units' very regions); those whose writes meet were finished together; one before
        another whose writes meet what the other reads, or the other way round, was finished first; and the parts of
        their rooms each gave up are those `share_rooms` gives the page whole (with each mask as before its erase)."""
        p = self.pipeline
        h, w = self.rgb.shape[:2]
        placed = [r for regions_ in self.units for r in regions_]
        if len(placed) != len(regions) or any(a is not b for a, b in zip(placed, regions)):
            return "order"
        large = p._display_size()
        erasing = [r for r in regions if erases(r)]
        if any(id(r) not in self.done for r in erasing):
            return "left"
        for r in regions:
            done = self.done.get(id(r))
            if done is None:
                continue
            if (not erases(r) or (r.status == ERASED) != done.erased
                    or (r.status != ERASED and r.translated_text != done.text)):
                return "text"
            room = _art_room(r, (w, h), large)
            if ((r.bbox, r.text_box, r.letter_box) != done.box or repr(r.style) != done.style or r.tag != done.tag
                    or r.large != done.large or r.mask is not done.mask or (room is not r, room.bbox) != done.room):
                return "region"
            read, write, _erase = p.finish_bounds(self.rgb, r, large)
            if (read, write) != (done.read, done.write):
                return "bounds"
            if r.status != ERASED:
                q = copy.copy(r)
                p.cap_sizes([q], [done.text], pool=regions)
                if q.size_cap != done.cap or r.size_cap != done.cap:
                    return "cap"
        for a in range(len(erasing)):
            da = self.done[id(erasing[a])]
            for b in range(a + 1, len(erasing)):
                db = self.done[id(erasing[b])]
                if _meets(da.write, db.write) and da.seq != db.seq:
                    return "apart"
                if (_meets(da.write, db.read) or _meets(da.read, db.write)) and da.seq > db.seq:
                    return "late"
        finished = [r for r in regions if id(r) in self.done]
        masks = [r.mask for r in finished]
        parts = [r.ceded for r in finished]
        try:
            for r in finished:
                r.mask = self.done[id(r)].mask_before
            p.share_rooms(regions, (w, h))  # (as `_render` shares them out first, before any erase)
            same = all(r.ceded is part for r, part in zip(finished, parts))
        finally:
            for r, mask, part in zip(finished, masks, parts):
                r.mask = mask
                r.ceded = part
        return "" if same else "rooms"

    # --- the drafts layer: lines answered before their unit was read to its end (`streaming.LineStream`) -----------
    def early_draft(self, region: TextRegion, shaped: TextRegion, text: str) -> None:
        """The answer *text* to the announced *region*'s line, asked before its unit was read to its end, lettered on
        the drafts' thread on *shaped* (a copy of *region*, shaped as it will be) on a copy of the page: shown as a
        draft is (``translated``, with ``early``), while the region itself, the working copy and what the page's
        drafts measure stay as they are. `early_end` hands the page over to the drafts proper."""
        self._pending.append(_drafts_pool().submit(self._early_draft, region, shaped, text))

    def early_withdraw(self, regions: Sequence[TextRegion]) -> None:
        """The drafts layer's lettering of *regions* taken back (their lines were asked too soon): each sent again as
        the page shows it without it (``translated`` with "" and ``withdrawn``)."""
        self._pending.append(_drafts_pool().submit(self._early_withdraw, list(regions)))

    def early_end(self) -> None:
        """The drafts layer ends, after the drafts handed over before (the lines that stood, lettered on the regions
        themselves): each part of the page it lettered is sent again from the working copy, so that nothing of it
        stays on show - a line taken back shows as read, without its lettering, until its own draft comes."""
        self._pending.append(_drafts_pool().submit(self._early_end))

    def early_begin(self) -> None:
        """(the worker, a unit's stream begins) The drafts layer takes drafts again (`early_end` closed it for the unit
        before), its counts from nothing."""
        self._early_off = False
        self._early_count = {"early_lettered": 0, "early_withdrawn": 0, "withdrawn_ms": []}

    def early_log(self) -> dict[str, Any]:
        """What the drafts layer did, as counts and times (no text): lines lettered on it, those taken back off it and
        how long each was on show (ms), and what it still shows (0 once it ended)."""
        return {"early_lettered": self._early_count["early_lettered"],
                "early_withdrawn": self._early_count["early_withdrawn"],
                "withdrawn_ms": [round(ms, 1) for ms in self._early_count["withdrawn_ms"]],
                "early_left": len(self.early_boxes)}

    def _early_base(self) -> np.ndarray:
        return (self.work if self.work is not None else self.rgb).copy()

    def _early_cap(self) -> None:
        h, w = self.rgb.shape[:2]
        order = sorted(self.early)
        shaped = [self.early[i][0] for i in order]
        among = [r for r in list(self.regions) if self.index.get(id(r)) not in self.early]
        self.pipeline.share_rooms(shaped, (w, h), among)
        self.pipeline.cap_sizes(shaped, [self.early[i][1] for i in order], pool=list(self.regions))

    def _early_parts(self, skip: int = -1) -> dict[tuple[str, int], Box]:
        """The parts of the drafts layer's page (`early_work`) its regions changed (("early", index)) and those the
        drafts proper changed that it shows as they are (("draft", index): lettered on the working copy, not on the
        layer), but for the layer's region *skip*."""
        parts: dict[tuple[str, int], Box] = {("early", k): b for k, b in self.early_boxes.items() if k != skip}
        parts.update({("draft", j): b for j, b in self.boxes.items() if j in self.shown and j not in self.early})
        return parts

    def _early_members(self, keys: Sequence[tuple[str, int]]) -> list[tuple[TextRegion, str, Box | None]]:
        """The (region, text, part changed so far) of the drafts layer's and the drafts proper's *keys*, in their
        order."""
        out: list[tuple[TextRegion, str, Box | None]] = []
        for layer, k in keys:
            if layer == "early":
                out.append((self.early[k][0], self.early[k][1], self.early_boxes.get(k)))
            else:
                out.append((self.regions[k], self.shown[k], self.boxes.get(k)))
        return out

    def _early_send(self, i: int, text: str, box: Box, **marks: Any) -> None:
        assert self.early_work is not None
        x0, y0, x1, y1 = box
        patch = Image.fromarray(self.early_work[y0:y1, x0:x1].copy())
        self.emit("translated", {"index": i, "text": text, "box": box, "patch": patch, "early": True, **marks})

    def _early_draft(self, region: TextRegion, shaped: TextRegion, text: str) -> None:
        try:
            i = self.index.get(id(region))
            text = balance_marks((text or "").strip())
            if self._early_off or i is None or not text or self.early.get(i, (None, ""))[1] == text:
                return
            if not self.pipeline.real_translation(region.source_text, text):
                return
            again = i in self.early_boxes
            self.early[i] = (shaped, text)
            self._early_since[i] = time.monotonic()
            self._early_count["early_lettered"] += 1
            if again:
                self._early_reletter([i])
                return
            if self.early_work is None:
                self.early_work = self._early_base()
            self._early_cap()
            met = _meeting([shaped.bbox], self._early_parts(skip=i))
            if not met:
                self.early_boxes[i] = self.pipeline.letter_region(self.early_work, shaped, text, quick=True)
                self._early_send(i, text, self.early_boxes[i])
                return
            # (lettered anew with those it meets, the drafts proper among them, every one erased first: `_letter`)
            before = dict(self.early_boxes)
            members = sorted([*met, ("early", i)], key=lambda m: m[1])
            for (layer, k), box in zip(members, self._redraw(self.early_work, self._early_members(members))):
                if layer == "early":
                    self.early_boxes[k] = box
            for layer, k in members:
                if layer == "early":
                    box = _union(before[k], self.early_boxes[k]) if k in before else self.early_boxes[k]
                    self._early_send(k, self.early[k][1], box)
        except Exception:  # noqa: BLE001 - the drafts layer is a look only; the page is lettered on its own
            pass

    def _early_reletter(self, changed: Sequence[int]) -> None:
        """The drafts layer lettered again over the page as the working copy has it, each of *changed* sent with the
        part of the page it changes now or changed before ("" and ``withdrawn``: no longer on the layer)."""
        before = dict(self.early_boxes)
        self.early_work = self._early_base()
        self._early_cap()
        self.early_boxes = {}  # (the layer's page is the working copy's again: nothing of the layer on it yet)
        drafts = {key: box for key, box in self._early_parts().items() if key[0] == "draft"}
        met = _meeting([self.early[i][0].bbox for i in sorted(self.early)], drafts)  # (the drafts proper they meet)
        members = sorted([*(("early", i) for i in self.early), *met], key=lambda m: m[1])
        for (layer, k), box in zip(members, self._redraw(self.early_work, self._early_members(members))):
            if layer == "early":
                self.early_boxes[k] = box
        for i in changed:
            box = before.get(i, self.regions[i].bbox)
            if i in self.early_boxes:
                box = _union(box, self.early_boxes[i])
                self._early_send(i, self.early[i][1], box)
            else:
                self._early_send(i, "", box, withdrawn=True)

    def _early_withdraw(self, regions: Sequence[TextRegion]) -> None:
        try:
            if self._early_off:
                return
            gone = [i for i in (self.index.get(id(r)) for r in regions) if i is not None and i in self.early]
            if not gone:
                return
            now = time.monotonic()
            for i in gone:
                self.early.pop(i)
                self._early_count["early_withdrawn"] += 1
                self._early_count["withdrawn_ms"].append((now - self._early_since.pop(i, now)) * 1000.0)
            self._early_reletter(gone)
        except Exception:  # noqa: BLE001 - as `_early_draft`
            pass

    def _early_resend(self) -> None:
        try:
            if not self._early_off and self.early_work is not None:
                for i in sorted(self.early_boxes):
                    if i in self.early:
                        self._early_send(i, self.early[i][1], self.early_boxes[i])
        except Exception:  # noqa: BLE001 - as `_early_draft`
            pass

    def _early_end(self) -> None:
        try:
            if self._early_off:
                return
            self._early_off = True
            work = self.work if self.work is not None else self.rgb
            now = time.monotonic()
            for i in sorted(self.early_boxes):
                box = _union(self.early_boxes[i], self.boxes[i]) if i in self.boxes else self.early_boxes[i]
                if i in self.final_boxes:  # (finished for good meanwhile: as finished)
                    box = _union(box, self.final_boxes[i])
                text = self.shown.get(i, "") or (self._done_text(i) if i in self.final_boxes else "")
                marks: dict[str, Any] = {"early_end": True}
                if i in self.early and text != self.early[i][1]:
                    marks["withdrawn"] = True
                    self._early_count["early_withdrawn"] += 1
                    self._early_count["withdrawn_ms"].append((now - self._early_since.get(i, now)) * 1000.0)
                x0, y0, x1, y1 = box
                self.emit("translated", {"index": i, "text": text, "box": box,
                                         "patch": Image.fromarray(work[y0:y1, x0:x1].copy()), **marks})
        except Exception:  # noqa: BLE001 - as `_early_draft`
            pass
        finally:
            self.early.clear()
            self.early_boxes.clear()
            self._early_since.clear()
            self.early_work = None


WARM_JOIN_S = 2.0  # how long a release waits for the warming's step under way (`Pipeline.stop_warm`; 0.25 s as a rule)
PAGE_WARM_THREAD = "taslation-warm-page"  # the thread of a page job's own warming of a cut (`Pipeline.warm_for_page`)
GATE_STEP_S = 0.01  # how often a page job waiting at its gate looks at its cancel (`PageGate.wait`, `on_show`)
GATE_LIMIT_S = 15.0  # a frame neither seen on show, kept nor dropped within this is taken as never kept (a guard: the
# window looks at the frame of every gate it opens within tens of ms; a page job never waits for nothing)
# How long the window's close waits for a page job whose frame it dropped to put back what it did itself
# (`Pipeline.drop_unconfirmed`): at its gate the job sees the drop within GATE_STEP_S, while it reads at its next check
# (between two crops, two regions, two stages); a job held longer (a model's load) is put back from the close's thread
CLOSE_WAIT_S = 1.0
_LOCKS = (type(threading.Lock()), type(threading.RLock()))


class PageGate:
    """Whether the frame a page job on show in the window reads is the page the viewer shows (`ui.live`: a job started
    on the first frame of a new page, before that frame settled). Pending until the window keeps it (`confirm`: the
    frame stayed as it is for a fixed time) or drops it (the frame changed, the follow ended); the first of the two
    holds, and so does the worker closing a gate it gives up on (`close`: cancelled, failed, waited too long): a
    confirm after that says False. Nothing the job stores lasts until it is kept (`Pipeline.page_on_show`,
    `PageWork`). Its requests do not wait for that: before the first one (`Pipeline._translate_regions`) and before
    the translator's model is loaded for it (`LoadAhead`), the job asks whether its frame is on show still
    (`on_show`), and the window answers at its next look at the viewer that finds it so (`seen`: a capture of the same
    picture, or the viewer's frame count unchanged since that frame was captured) - tens of ms, the time to the next
    frame step. A frame that changes meanwhile, or while the request runs, is dropped, and its job cancelled.

    A confirmation can be taken back (`take_back`: a sharper picture of the page came after it, a viewer that draws
    a soft picture first) until the worker has made what the job stored last for good (`seal`): while the job runs,
    and - *open_for* seconds after the confirmation, the window's choice for a viewer seen to draw soft first - once
    it is done (`Provisional.keep`, `Pipeline.decide_kept`)."""

    def __init__(self, open_for: float = 0.0, soft: bool = False) -> None:
        self._cond = threading.Condition()
        self._state = "pending"  # "pending", "confirmed", "dropped"
        self._seen = float("-inf")  # the last moment the window knew the frame on show (`seen`)
        self._until = float("-inf")  # the last moment the capture still held it as its latest frame (`shown_until`)
        self._sealed = False  # what the job stored lasts for good: no confirmation is taken back (`seal`)
        self.open_for = max(0.0, open_for)
        self.open_until = float("-inf")  # the confirmation plus *open_for* (`confirm`)
        # the frame looked soft on a viewer seen to draw a page soft first (`ui.live`'s early start of a page low in
        # detail): what its job keeps lasts as ever, but a page turned past on it never goes on being read
        # (`backlog`)
        self.soft = bool(soft)
        self.settled = True  # (False: confirmed while the frames still changed - pages flipped through without a stop
        # (`ui.live`) -: its page is not caught once turned past, unless a look at *settled_by* or later still saw it)
        self.settled_by: float | None = None
        self.shown_since = time.monotonic()  # (when the job was started on the frame)
        # (when the look whose capture the job reads began, `ui.live.Look.at`: before *shown_since* by the window's own
        # work on the frame - its thumbnail, its detail, the live view, the take -; the analysis log's, `backlog`)
        self.frame_at: float | None = None
        # (when that very frame came to the capture, `ui.live.Look.came`: `capture.frame_arrived` of the look's frame
        # count, known only where the count was the same right after the capture as before it - so that the capture is
        # that frame -; before *frame_at* by as long as the window took to look at the new frame, a frame step and more
        # while it worked out the frame before. From then on it was the capture's latest frame: what `frame_held_ms`
        # counts from; None where not known)
        self.arrived_at: float | None = None
        self.confirmed_since: float | None = None  # (when confirmed: the analysis log's ms of a page turned past)
        self.gone_at: float | None = None  # (when it was dropped: how long the frame was on show, `backlog`)
        self.gone_by = ""  # (who dropped it: "window" - its frame changed, the follow ended -, "worker", "taken back")
        self.seen_count = 0  # (how many looks after the job's start found its frame on show still: `seen`)
        # (the frame as the window judged it as the job began on it, `ui.live._early_start`: the mean of its fine detail
        # - `frames.detail` -, its crispness and the crispness under which that viewer's frame looks soft - None: not
        # judged, a viewer not seen to draw a page soft first -; the analysis log's, `backlog`)
        self.detail: float | None = None
        self.crisp: float | None = None
        self.soft_below: float | None = None
        # (the following of the turns, `ui.turnfollow`: "keys" - its page turned past is caught for good from the frame
        # the turn secured, never on sight -; *still*: whether the viewer has drawn no other picture since the frame
        # the job reads, asked in memory - `on_show` answers from it, no look of the window's needed -; never raises)
        self.follows = ""
        self.still: Callable[[], bool] | None = None
        self._kept_calls: list[Callable[[], None]] = []  # (`on_kept`)

    @property
    def state(self) -> str:
        return self._state

    @property
    def confirmed(self) -> bool:
        return self._state == "confirmed"

    @property
    def sealed(self) -> bool:
        """Whether the confirmation lasts for good (`seal`: the worker made what the job stored last; no `take_back`
        from now on)."""
        return self._sealed and self._state == "confirmed"

    def _decide(self, state: str, by: str = "") -> bool:
        with self._cond:
            if self._state == "pending":
                self._state = state
                if state == "dropped":
                    self.gone_at, self.gone_by = time.monotonic(), by
                self._cond.notify_all()
            return self._state == state

    def confirm(self) -> bool:
        """(the window) The frame stayed as it is: the job keeps what it stores. False when the job gave the page up
        first (nothing of it was kept). What waits for the confirmation (`on_kept`) is called then, on this thread."""
        with self._cond:  # (a re-entrant lock: `_decide` takes it again)
            if self._state == "pending":
                self.confirmed_since = time.monotonic()
                self.open_until = self.confirmed_since + self.open_for
            kept = self._decide("confirmed")
            calls, self._kept_calls = (self._kept_calls, []) if kept else ([], self._kept_calls)
        for call in calls:
            try:
                call()
            except Exception:  # noqa: BLE001 - a listener never stops the confirmation
                logging.getLogger(__name__).exception("a listener of a page's confirmation failed")
        return kept

    def on_kept(self, call: Callable[[], None]) -> None:
        """*call*() once the frame is confirmed (`confirm`, on the window's thread; at once, here, when it is already):
        never when it is dropped. Quick, and never raises into the window (`backlog`: the page's first events)."""
        with self._cond:
            if self._state == "pending":
                self._kept_calls.append(call)
                return
            kept = self._state == "confirmed"
        if kept:
            call()

    def drop(self) -> None:
        """(the window) The frame changed, or is followed no further: nothing the job did lasts."""
        self._decide("dropped", "window")

    def close(self) -> bool:
        """(the worker) The job gives up waiting: whether the gate was confirmed before that (and not taken back)."""
        self._decide("dropped", "worker")
        return self.confirmed

    def take_back(self) -> bool:
        """(the window) A sharper picture of the page came after the frame was confirmed: nothing the job did lasts,
        unless the worker has made it last for good (`seal`) - then False, and nothing changes. A gate still pending is
        dropped. True: the job keeps nothing (its worker puts it back, or the worker before its next job)."""
        with self._cond:
            if self._sealed and self._state == "confirmed":
                return False
            if self._state != "dropped":
                self.gone_at, self.gone_by = time.monotonic(), "taken back"
            self._state = "dropped"
            self._cond.notify_all()
            return True

    def seal(self) -> bool:
        """(the worker) What the job stored lasts for good, when the gate is confirmed: no `take_back` from now on.
        False when it is not (dropped, or taken back first)."""
        with self._cond:
            self._sealed = True
            return self._state == "confirmed"

    def seen(self, at: float) -> None:
        """(the window) The frame the job reads was on show at *at* (`time.monotonic`): a look at the viewer then
        found the same picture, or no new frame since that picture was captured - before the frame's confirmation, and
        after it in the recheck that follows it (`ui.live._mark_stayed`)."""
        with self._cond:
            if at > self._seen:
                self._seen = at
                self.seen_count += 1
                self._cond.notify_all()

    def shown_until(self, at: float) -> None:
        """(the window) The frame the job reads was the capture's latest until *at*: the viewer's next frame came then
        (`capture.frame_arrived`), found by a look that may now find another picture and drop the gate
        (`ui.live._frame_left`). What `frame_held_ms` and `held_ms` count to - the frame was on show that long, as a
        look of the window's at that moment would have found -, never what `on_show` answers: by now another picture
        may be on show."""
        with self._cond:
            if at > self._until:
                self._until = at

    @property
    def seen_at(self) -> float | None:
        """The last moment a look of the window's found the frame on show (`seen`), None when none did."""
        seen = self._seen
        return None if seen == float("-inf") else seen

    @property
    def until_at(self) -> float | None:
        """The last moment the capture still held the frame as its latest (`shown_until`), None when not told."""
        until = self._until
        return None if until == float("-inf") else until

    @property
    def held_ms(self) -> float:
        """How long after the job began on its frame (``shown_since``) that frame was last known on show, in ms: a look
        of the window's that found it (`seen`), or the viewer's next frame after the last capture that showed it
        (`shown_until`: up to then it was the capture's latest frame); 0 when neither says so. The analysis log's
        ``held_ms``, counted as it was before 2026-11-29's second change, so that sessions before and after compare;
        what decides a catch on sight is `frame_held_ms`, counted from the frame's own arrival."""
        known = max(self._seen, self._until)
        return max(0.0, (known - self.shown_since) * 1000.0) if known != float("-inf") else 0.0

    @property
    def held_since(self) -> float:
        """The moment from which `frame_held_ms` counts: when the frame itself came to the capture (``arrived_at``),
        else when the look that captured it began (``frame_at``: after the frame came, by as long as the window took to
        look at it), else the job's start on it (``shown_since``: a gate no look of the window's told of its frame's
        capture)."""
        for at in (self.arrived_at, self.frame_at):
            if isinstance(at, (int, float)) and not isinstance(at, bool):
                return float(at)
        return self.shown_since

    @property
    def held_from(self) -> str:
        """Which moment `held_since` is: "arrival" (``arrived_at``), "capture" (``frame_at``) or "job"
        (``shown_since``) - the analysis log's ``held_from``."""
        for at, name in ((self.arrived_at, "arrival"), (self.frame_at, "capture")):
            if isinstance(at, (int, float)) and not isinstance(at, bool):
                return name
        return "job"

    @property
    def frame_held_ms(self) -> float:
        """How long the viewer held the frame the job reads, in ms: from the moment that frame came to the capture
        (`held_since`: its arrival, else the look that captured it, else the job's start) to the last moment it was
        known on show (as `held_ms`: a look of the window's that found it, or the viewer's next frame after the last
        capture that showed it); 0 when neither says so. A frame a turn's animation passes through is followed by
        another at the viewer's next refresh, which drops it; a page at rest is seen again (`backlog`: caught on sight
        once it is HELD_AT_LEAST_MS). Unlike `held_ms`, the window's own work on the frame before the job began on it -
        51-60 ms on an owner's viewer of 2026-11-29 - counts: the viewer held the frame all that time too."""
        known = max(self._seen, self._until)
        return max(0.0, (known - self.held_since) * 1000.0) if known != float("-inf") else 0.0

    def seen_since(self, at: float) -> bool:
        """Whether the frame is known on show at *at* or later (`seen`), or kept; never once it is dropped."""
        return self._state == "confirmed" or (self._state == "pending" and self._seen >= at)

    def on_show(self, cancel: Any = None, limit: float = GATE_LIMIT_S, close: bool = True) -> bool:
        """(the worker, before it asks the translator anything) Whether the frame the job read is the viewer's still:
        True once a look the window took after this call found it on show (`seen`), or once it is kept - or, for a gate
        with *still* (the following of the turns), as soon as *still*() says the viewer has drawn no other picture
        since that frame, asked at once and every GATE_STEP_S (a picture that changed is the window's to judge: it
        tells `seen` or drops the gate) -; False once it is dropped. Once *cancel* is set, or after *limit* seconds,
        the gate is closed (with *close* False it is left as it is) and False said."""
        asked = time.monotonic()
        end = asked + limit
        while True:
            still = self.still
            if still is not None and self._state == "pending" and self._seen < asked:
                try:
                    on = bool(still())
                except Exception:  # noqa: BLE001 - not known: the window's look decides
                    on = False
                if on:
                    self.seen(time.monotonic())
            with self._cond:
                if self._state != "pending" or self._seen >= asked:
                    break
                if (cancel is not None and cancel.is_set()) or time.monotonic() >= end:
                    break
                self._cond.wait(GATE_STEP_S)
        with self._cond:
            if self.seen_since(asked):
                return True
        if close:
            self.close()
        return False

    def wait(self, cancel: Any = None, limit: float = GATE_LIMIT_S, close: bool = True) -> bool:
        """(the worker) Until the gate is decided: whether it was kept. Once *cancel* is set, or after *limit*
        seconds, the gate is closed (`close`; with *close* False it is left as it is) and what it is is said."""
        end = time.monotonic() + limit
        with self._cond:
            while self._state == "pending":
                if (cancel is not None and cancel.is_set()) or time.monotonic() >= end:
                    break
                self._cond.wait(GATE_STEP_S)
            if self._state != "pending":
                return self.confirmed
        return self.close() if close else self.confirmed


def _held_state(obj: Any) -> dict[str, Any]:
    """*obj*'s attributes, each container copied (its own lock taken while they are read, and left out)."""
    lock = getattr(obj, "_lock", None)
    with lock if isinstance(lock, _LOCKS) else nullcontext():
        return {k: copy.copy(v) for k, v in vars(obj).items() if not isinstance(v, _LOCKS)}


def _put_back(obj: Any, state: dict[str, Any]) -> None:
    """*obj*'s attributes as `_held_state` took them: copies, so that *state* stays as it was whatever is done to
    *obj* afterwards."""
    lock = getattr(obj, "_lock", None)
    with lock if isinstance(lock, _LOCKS) else nullcontext():
        for k, v in state.items():
            setattr(obj, k, copy.copy(v))


def _rings_copy(rings: Sequence[Any]) -> list[Any]:
    """The rings of a book's kept lines (`linememo.Ring`), each with scopes of its own (a page job never changes an
    entry: it puts a new one in its place, `LineMemo.put`)."""
    out = []
    for ring in rings:
        held = copy.copy(ring)
        held.scopes = {name: dict(entries) for name, entries in ring.scopes.items()}
        out.append(held)
    return out


class Provisional:
    """What a page job on a frame not kept yet (`PageGate`) may change that lasts, as it was before the job: the
    book's cache (its pages, what waits to be saved, the header, the lines kept for reuse), where the book was read
    last, the book's sizes, the earlier pages' pairs (the pages' and the pairs that only grow, `GrowingContext`) and
    the names held for the translator, the lines the translator
    counts as asked for before (a line asked for again is drawn anew: `PlamoTranslator.draws`), the series' lines, the
    session's line tally and stage times, and the pages kept lettered for showing again. `restore` puts it all back
    (the frame changed: nothing of the job lasts, and a line its request asked for is drawn on the sharp frame as if it
    never had been); `commit` keeps it (the frame kept). A job kept while the window may still take its confirmation
    back (`keep`) leaves it held after the job, its saves waiting, until the pipeline decides it - before the worker's
    next job, once that time is up, at the close (`Pipeline.decide_kept`): one page's snapshot at most, for at most the
    window's TAKE_BACK_MS after the confirmation. The memos keyed by the very pixels
    (the OCR's readings, the erases) are left as they are: the same pixels read the same. While it is held, a save of
    the cache waits and leaves the cache marked as it was (`Pipeline._save_store`), so that neither another save nor
    the window's close writes any of it; the close writes the cache and the stage times as they were before the job
    (`before`, `Pipeline.to_save`) until the job's worker has decided it (`settled`).

    What it took is never handed out: `restore` and `before` give copies of it, so that it stays as it was before the
    job whatever is done to the live objects afterwards - by the worker still on the job after the window's close put
    it back (`Pipeline.drop_unconfirmed`), or by the next job."""

    def __init__(self, pipeline: "Pipeline", gate: PageGate | None = None):
        self.pipeline = pipeline
        self.gate = gate  # (the job's: dropped by the window's close, `Pipeline.drop_unconfirmed`)
        self.kept: bool | None = None  # None while it is held; then whether the job's changes last (`commit`)
        self.over = threading.Event()  # the job's worker decided it (`settled`): the worker changes nothing more of it
        cache = self.cache = pipeline.cache
        self.dirty = bool(cache.dirty) if cache is not None else False
        self.stored = False  # a save of the cache waited while it was held
        self.cache_state: dict[str, Any] | None = None
        self.lines_state: tuple[list[Any], dict[Any, Any]] | None = None
        if cache is not None:
            with cache._save_lock:
                self.cache_state = {k: copy.copy(v) for k, v in vars(cache).items()
                                    if k not in ("_save_lock", "lines") and not isinstance(v, _LOCKS)}
                self.cache_state["_index"] = None  # (indexed anew from the list put back)
                lines = getattr(cache, "lines", None)
                if lines is not None:
                    self.lines_state = (_rings_copy(lines.rings), dict(lines.touched))
        self.last_seq = pipeline.last_seq
        self.book_sizes = pipeline._book_sizes  # (replaced on each write, never changed in place: `_add_sizes`)
        self.context = copy.copy(pipeline._context)
        self.series_lines = pipeline.series_lines
        self.save_due = pipeline._save_due
        # (the pairs that only grow, `_grown`, among them: what the translator's next prompt is built from, so that a
        # line asked again on the sharp frame never follows its own answer on the frame that changed)
        self.held = [(obj, _held_state(obj)) for obj in (pipeline.book_names, pipeline.line_tally, pipeline.stage_times,
                                                         pipeline.shown_pages, getattr(pipeline, "large_tally", None),
                                                         getattr(pipeline, "_grown", None))
                     if obj is not None]
        self.translator = pipeline.translator
        draws = getattr(self.translator, "draws", None)
        self.draws = draws() if draws is not None else None
        pipeline._held_for = pipeline._provisional = self

    def restore(self) -> None:
        """Everything as it was before the job (the cache when it is still the pipeline's). Called again (the worker
        after the window's close: `Pipeline.drop_unconfirmed`), the same state again."""
        p = self.pipeline
        self.kept = False
        if p._held_for is self:
            p._held_for = None
        cache = self.cache
        if cache is not None and p.cache is cache and self.cache_state is not None:
            with cache._save_lock:
                for k, v in self.cache_state.items():
                    setattr(cache, k, copy.copy(v))
                if self.lines_state is not None:
                    cache.lines.rings, cache.lines.touched = _rings_copy(self.lines_state[0]), dict(self.lines_state[1])
        p.last_seq = self.last_seq
        with p._sizes_lock:
            p._book_sizes = self.book_sizes
        p._context = copy.copy(self.context)
        p.series_lines = self.series_lines
        for obj, state in self.held:
            _put_back(obj, state)
        p._save_due = self.save_due
        if self.draws is not None and p.translator is self.translator:
            self.translator.set_draws(self.draws)

    def commit(self) -> None:
        """What the job stored lasts: the cache marked as changed, and saved with the page (`Pipeline.flush_saves`)."""
        p = self.pipeline
        self.kept = True
        if p._held_for is self:
            p._held_for = None
        if self.stored and self.cache is not None:
            self.cache.dirty = True

    def keep(self) -> bool:
        """(the worker, the job's frame confirmed) What the job did lasts: for good (`commit`, the gate sealed) - or,
        while the window may still take the confirmation back (`PageGate.open_until`: a viewer that draws soft first),
        for now: held as it is, the cache's saves waiting, until the pipeline decides it (`Pipeline.decide_kept`:
        before the worker's next job, and once that time is up). False when the confirmation was taken back first."""
        gate = self.gate
        if gate is not None and gate.confirmed and time.monotonic() < gate.open_until:
            with self.pipeline._open_lock:
                self.pipeline._kept_open = self
            return True
        if gate is not None and not gate.seal():
            return False
        self.commit()
        return True

    def settled(self) -> None:
        """(the worker, once `PageWork` has kept or put back what the job did) Nothing more of the job changes what
        this holds: the window's close waits for this (`Pipeline.drop_unconfirmed`), and writes the stores as they are
        from then on (`Pipeline.to_save`)."""
        p = self.pipeline
        if p._provisional is self:
            p._provisional = None
        self.over.set()

    def before(self, obj: Any) -> Any:
        """A copy of *obj* - the book's cache, or one of the objects held (the stage times among them) - as it was
        before the job, with containers of its own: nothing the job's worker does reaches it. The cache's copy saves
        under the cache's own save lock (one save of its file at a time) and leaves the cache as it is. *obj* itself
        when this holds nothing of it."""
        cache = self.cache
        if cache is not None and obj is cache and self.cache_state is not None:
            twin = copy.copy(cache)  # (`BookCache.__setstate__`: a save lock of its own, the cache's taken below)
            for k, v in self.cache_state.items():
                setattr(twin, k, copy.copy(v))
            twin._save_lock = cache._save_lock
            if self.lines_state is not None:
                lines = twin.lines = copy.copy(cache.lines)
                lines.rings, lines.touched = _rings_copy(self.lines_state[0]), dict(self.lines_state[1])
                lines.on_change = getattr(twin, "_lines_changed", None)  # (the copy's, not the cache's)
            return twin
        for held, state in self.held:
            if held is obj:
                twin = copy.copy(obj)
                for k, v in state.items():
                    setattr(twin, k, copy.copy(v))
                return twin
        return obj


class PageWork:
    """A page job on show in the window (`Pipeline.page_on_show`): the page units it stored anew (``stored``: their
    fingerprints and aspects, what the window forgets when the page comes again sharper; ``replaced``: the entries of
    them it added to, as they were, which the window puts back then) and, while its frame is not
    kept (*gate*), what goes back should it never be (`Provisional`) - one confirmed before the job began too, for its
    confirmation may be taken back while the job runs (`PageGate.take_back`). ``kept``: None while that is not
    decided, then whether what the job did lasts."""

    def __init__(self, pipeline: "Pipeline", gate: PageGate | None):
        self.gate = gate
        self.stored: list[tuple[str, float]] = []
        # (the cached pages a reading added to, as they were before it - `Pipeline._complete_page` -: what a sharper
        # picture of the page puts back once it has dropped what ``stored`` names)
        self.replaced: list[CachedPage] = []
        self.provisional = Provisional(pipeline, gate) if gate is not None else None
        self.kept: bool | None = None if self.provisional is not None else True
        # how far `process` came with the page, for a page the reader turns past (`backlog`): the capture's page units,
        # those it reads (no cache entry, or one this reading completes: by index), and those read in full - their
        # regions read, ordered and given their rooms, no cache entry before - with those regions (by index)
        self.units: list[fp.PageUnit] = []
        self.needs: set[int] = set()
        # (with a listener, ``on_units``: copies of the regions as read, before the translation changes them - what a
        # page turned past keeps, `backlog`)
        self.read: dict[int, tuple[fp.PageUnit, list[TextRegion]]] = {}
        self.size: tuple[int, int] = (0, 0)  # (the capture's pixel size)
        # what the backlog read of the page before, the page on show again (`backlog.Backlog.lend`, set by
        # ``on_units``): by unit index, copies of its regions as read - read, ordered, their rooms shared - that this
        # job takes in place of a reading of the frame (``lent``: the same regions as kept, never changed: what this
        # job keeps of them in ``read``); ``found``: the detection of a read the backlog stopped half-way, the units
        # it had not read read from it
        self.reuse: dict[int, list[TextRegion]] = {}
        self.lent: dict[int, list[TextRegion]] = {}
        self.found: list[TextRegion] | None = None
        # (the window's: called on the worker as the capture's units are known, before anything is asked of the model,
        # and once every unit it reads is read; never raise)
        self.on_units: Callable[["PageWork"], None] | None = None
        self.on_read: Callable[["PageWork"], None] | None = None

    def told(self, call: Callable[["PageWork"], None] | None) -> None:
        """*call*(self), when there is one (`on_units`, `on_read`); a failure of it is logged, never raised."""
        if call is None:
            return
        try:
            call(self)
        except Exception:  # noqa: BLE001 - the window's listener never stops the page
            logging.getLogger(__name__).exception("a listener of a page job failed")

    @property
    def read_all(self) -> bool:
        """Whether every page unit the reading reads was read in full (`read`)."""
        return self.needs <= set(self.read)

    @property
    def waits(self) -> bool:
        """Whether what the job did waits for its frame to be kept."""
        return self.provisional is not None

    def _decided(self, keep: bool) -> bool:
        held, self.provisional = self.provisional, None
        if held is not None:
            if keep:
                keep = held.keep()  # (False: the window took the confirmation back meanwhile)
            if not keep:
                held.restore()  # (again, when the window's close put it back first: the same state)
                self.stored.clear()
            held.settled()
        self.kept = keep
        return keep

    def settle(self, cancel: Any = None) -> bool:
        """(the worker, the page shown) The frame waited for until it is kept (`PageGate.wait`): True when it is -
        what the job stored lasts, and `flush_saves` saves it (or, kept for now, the pipeline once it is decided:
        `Provisional.keep`) -, False when it is not (cancelled, dropped, too long, the confirmation taken back):
        everything the job changed goes back. A page done before its frame stayed as it is for the window's fixed
        time (every line reused, a short page) waits here for it."""
        if self.provisional is None or self.gate is None:
            return self._decided(True) if self.kept is None else bool(self.kept)
        return self._decided(self.gate.wait(cancel))

    def give_up(self) -> None:
        """(the worker) The job raised (Stop, a new page, a failure): what it did goes back unless its frame was kept
        first (then a page unit it stored is kept, and saved, as ever)."""
        if self.provisional is not None and self.gate is not None:
            self._decided(self.gate.close())


class LoadAhead:
    """The translator's model loaded on a thread of its own while a page on show in the window is read
    (`Pipeline.page_on_show`): started once the reading finds the first line to translate, so that a load (seconds, when
    the engine does not serve the model) is done while the rest of the page is read, and the request finds the model
    served (`ChatTranslator.ensure_loaded`: one start at a time; the page models and the OCR readers stay where they
    are, the judgement at the start counted the model whole beside them). The page's cancel ends it; `join` waits for
    it, so that the page lets go of the worker with no load of its own under way. A load that fails is left to the
    request, which says what is wrong as ever. A page whose frame is not kept yet (*gate*, `PageGate`) loads nothing
    before the window has seen that frame on show after the load asked (`PageGate.on_show`), as its request does; a page
    done before that (every line reused) loads nothing, and a frame that changes meanwhile cancels the load with the
    page."""

    def __init__(self, pipeline: "Pipeline", cancel: threading.Event, gate: PageGate | None = None):
        self.pipeline, self.cancel, self.gate = pipeline, cancel, gate
        self.done = threading.Event()  # (`join`: the page is done; a load still waiting at the gate is not begun)
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        """The load begun (once; nothing for a translator without a model to load, nor with a ``keep_alive`` of 0: the
        engine's idle timer of 0 would stop the server started ahead before the request came, which starts it again)."""
        from .translate.chat import KEEP_ALIVE, unloads_at_once

        translator = self.pipeline.translator
        if self.thread is not None or getattr(translator, "ensure_loaded", None) is None:
            return
        if unloads_at_once(getattr(translator, "keep_alive", KEEP_ALIVE)):
            return
        self.thread = threading.Thread(target=self._run, args=(translator,), name="taslation-load-ahead", daemon=True)
        self.thread.start()

    def _run(self, translator: Any) -> None:
        pipeline = self.pipeline
        if self.gate is not None and not self.gate.confirmed:
            if not self.gate.on_show(_Either(self.cancel, self.done), close=False) or self.cancel.is_set():
                return  # (the job decides the gate: its own wait closes it)
        began = time.monotonic()
        try:
            translator.ensure_loaded(self.cancel)
        except BaseException as e:  # noqa: BLE001 - Stop, or a load that failed: the request says it, as ever
            if getattr(getattr(e, "message", None), "code", "") == "ollama.not_answering":
                # (a load ends by its bounds - the engine's start waited for at most `llama_server.LOAD_WAIT_S` -, and
                # so does `join`; the page's request takes it up under the rule for a request without an answer)
                logging.getLogger(__name__).warning("no answer: the load ahead of the page's request ended after "
                                                    "%.1f s", time.monotonic() - began)
            return

    def join(self) -> None:
        self.done.set()
        if self.thread is not None:
            self.thread.join()


class _HeldFill:
    """A page's `PageFill` as a unit read beside sees it (`ReadBeside`): each region read, and the regions the reading
    makes (`Pipeline._prose`) to announce, are held, to be told in the unit's turn."""

    def __init__(self, fill: PageFill, held: list[tuple[Any, ...]]):
        self.held = held

    def read(self, region: TextRegion) -> None:
        self.held.append(("read", region))

    def announce(self, regions: Sequence[TextRegion]) -> None:
        self.held.append(("announce", list(regions)))


class ReadBeside:
    """A spread's next page unit read on a thread of its own while the unit before it is translated (the window's page
    job, `Pipeline.process`, within `Pipeline.page_on_show`; `SPREAD_READ`): the reading of it (`_ocr_regions`) is what
    the worker would have done after the translation, for nothing it reads is changed by a translation - the page's
    pixels, the settings, the readers and their memos - but the book's sizes, which it sees as they were when it began,
    with its own samples added (`_HeldSizes`): those join the book's in its turn (`take`), so that the drafts of the unit
    being translated letter at the sizes they had. What it would have told (the progress, the regions read) is held and
    told in its turn, in its order; an error of it is raised there. The OCR has one user at a time: the worker reads no
    region while it translates. The thread runs at normal priority, as the page's worker does (`READ_BESIDE_PRIORITY`):
    below normal, behind the page's other work at normal (the drafts' lettering, the window's look, the viewer's own
    process), its reading on the processor crawled - CPT, on the processor always, 5.6 s a call against 0.96 s at
    normal while the translator answered, 11.3 s against 2.2 s with the drafts and the window's look beside (measured
    2026-11-28, a made-up unit of 44 crops; torch's own threads, at normal priority, wait at each step for the thread
    that called them); torch keeps its threads, for their number could change a reading. The page's cancel ends it, and
    so does `drop` (the unit before it stopped or failed)."""

    def __init__(self, pipeline: "Pipeline", rgb: np.ndarray, index: int, unit: fp.PageUnit,
                 regions: list[TextRegion], fill: PageFill | None, cancel: threading.Event):
        self.pipeline, self.rgb, self.index, self.unit, self.regions = pipeline, rgb, index, unit, regions
        self.held: list[tuple[Any, ...]] = []  # ("report", message) / ("emit", kind, data), in the order they came
        self.fill = _HeldFill(fill, self.held) if fill is not None else None
        self.sizes = _HeldSizes(pipeline._book_sizes)
        self.cancel, self.stop = cancel, threading.Event()
        self.error: BaseException | None = None
        self.analysed = analysis.current()  # (the page's record in the analysis log: this reading timed on it)
        self.spending = budget.current()  # (the page's time budget: this reading spends of it)
        self.thread = threading.Thread(target=self._run, name="taslation-read-beside", daemon=True)

    def start(self) -> "ReadBeside":
        self.thread.start()
        return self

    def _run(self) -> None:
        if READ_BESIDE_PRIORITY is not None:
            try:
                from .threads import set_priority

                set_priority(READ_BESIDE_PRIORITY)
            except Exception:  # noqa: BLE001 - only a matter of speed
                pass
        _SIZES.held = self.sizes
        try:
            with analysis.adopt(self.analysed), budget.adopt(self.spending), \
                    analysis.unit_span(self.index, beside=True):
                self.pipeline._ocr_regions(self.rgb, self.regions, lambda m: self.held.append(("report", m)),
                                           self.fill, _Either(self.cancel, self.stop),  # type: ignore[arg-type]
                                           unit_box=self.unit.box)
        except BaseException as e:  # noqa: BLE001 - raised in the unit's turn
            self.error = e
        finally:
            _SIZES.held = None

    def take(self, report: ProgressFn, fill: PageFill | None) -> None:
        """(the worker, the unit's turn) The reading waited for; what it told told now, its samples added to the
        book's sizes, and its error raised."""
        self.thread.join()
        for item in self.held:
            if item[0] == "report":
                report(item[1])
            elif fill is None:
                continue
            elif item[0] == "read":
                fill.read(item[1])
            elif item[0] == "announce":
                fill.announce(item[1])
            else:
                fill.emit(item[1], item[2])
        self.held.clear()
        if self.sizes.samples:
            self.pipeline._add_sizes(self.sizes.samples)
        if self.error is not None:
            raise self.error

    def drop(self) -> None:
        """The reading ended and left: nothing of it is told or kept."""
        self.stop.set()
        self.thread.join()


class _HeldSizes:
    """The book's sizes as a unit read beside sees them (`ReadBeside`): as they were, with its own samples added."""

    def __init__(self, base: deque[float]):
        self.view, self.samples = base, []  # type: ignore[var-annotated]

    def add(self, samples: Sequence[float]) -> None:
        view = deque(self.view, maxlen=self.view.maxlen)
        view.extend(samples)
        self.view = view
        self.samples.extend(samples)


class _UsualLater:
    """A page unit's usual character size (`usual_size`) as `Pipeline._usual` gives it, taken only once a gate needs it
    (`JUDGE_AT_READ`; called: `charspot_accepts`), so that a region read surely is judged - and settled by the other
    readers - right after its own reading, not after all the page's regions were read. Each region gives its sample
    as it begins to be judged (`sample`: as it was before any region was judged, for a judgement changes only its own
    region); the size takes the rest as they are then (none judged yet), in the order of *regions*, and adds them to
    the book's sizes as `_usual` does. The same samples, in the same order, the same size and the same book's sizes as
    reading them all first: no region's fate changes, only when it is decided. Taken at the latest before the regions'
    shapes change (`Pipeline._ocr_regions`). On the thread that reads the unit only (a unit read beside has its own
    book's sizes there, `_HeldSizes`)."""

    def __init__(self, pipeline: "Pipeline", rgb: np.ndarray, regions: Sequence[TextRegion],
                 cancel: threading.Event | None = None):
        self.pipeline, self.rgb, self.regions, self.cancel = pipeline, rgb, list(regions), cancel
        self.samples: dict[int, float | None] = {}  # id(region) -> its sample (None: too short or unsure)
        self.value: float | None = None

    def sample(self, r: TextRegion) -> None:
        """*r*'s sample taken now, unless taken already or the size is known."""
        if self.value is not None or id(r) in self.samples:
            return
        check_cancel(self.cancel)
        p = self.pipeline
        p._measure_slants(self.rgb, [r])  # (one sampled before its turn: its slant first, `SLANTS_AS_READ`)
        size = size_sample(p._read(self.rgb, r, r.text_box, p._ocr_view(self.rgb, r)))
        self.samples[id(r)] = size
        if size is not None:
            ahead = getattr(_ON_SHOW, "ahead", None)
            if ahead is not None:
                ahead.start()  # (a line read surely: the model loads while the rest is read, `LoadAhead`)

    def __call__(self) -> float:
        if self.value is None:
            for r in self.regions:
                self.sample(r)
            samples = [size for r in self.regions if (size := self.samples[id(r)]) is not None]
            self.value = usual_size(samples, self.pipeline._sizes_seen())
            self.pipeline._add_sizes(samples)
        return self.value

    def so_far(self) -> float:
        """The size as far as it is known now, nothing read for it: taken, or from the samples taken so far (the book's
        sizes without one), as `usual_size` gives it (the line stream's reach of lettering set across,
        `streaming.HOLD_FOR_PROSE`)."""
        if self.value is not None:
            return self.value
        return usual_size([s for s in self.samples.values() if s is not None], self.pipeline._sizes_seen())


def _taken(usual: "float | _UsualLater") -> float:
    """The usual size *usual* gives (`_UsualLater` taken now)."""
    return usual() if callable(usual) else usual


class _Either:
    """Set once either of two events is (`check_cancel` asks it)."""

    def __init__(self, a: threading.Event, b: threading.Event):
        self.a, self.b = a, b

    def is_set(self) -> bool:
        return self.a.is_set() or self.b.is_set()


def layout_wanted(settings: Settings) -> bool:
    """Whether *settings* use the layout model (`Pipeline._build_models`' rule, asked before there is a pipeline: the
    window's start imports its code ahead, `ui.jobs.prepare_layout_code`): installed, and detect_model "on", or "auto"
    with the erase on the art (``erase_mode`` "fill", `artwork.available`). Nothing is loaded for it."""
    s = settings
    if s.detect_model not in ("on", "auto") or not layout_model.available(s.models_dir):
        return False
    return s.detect_model == "on" or (s.erase_mode == "fill" and artwork.available(s.models_dir, s.art_erase))


class Pipeline:
    def __init__(
        self,
        settings: Settings,
        ocr: OcrEngine | None = None,
        translator: Translator | None = None,
        detector: BubbleDetector | None = None,
        cache: BookCache | None = None,
        annotations: "BookAnnotations | None" = None,
    ):
        self._base_settings = settings
        self._save_errors: dict[str, str] = {}  # store ("cache", "annotations") -> why its last save failed
        self._unprotected: set[str] = set()  # ... those of them whose save failed for want of protection
        self._saves_held = 0  # > 0: within `saves_held`, a save of the cache waits for `flush_saves`
        self._save_due: BookCache | None = None  # the cache whose save waits
        self._held_for: Provisional | None = None  # a page job's frame not confirmed yet: what goes back if never
        self._provisional: Provisional | None = None  # ... until the job's worker decided it (`Provisional.settled`)
        self._kept_open: Provisional | None = None  # a page job kept for now (`Provisional.keep`, `decide_kept`)
        self._open_lock = threading.Lock()  # (`decide_kept`: the worker's, or the window's close)
        self._overrides: dict[str, Any] = {}  # the book's own detection/OCR settings (from its annotations)
        self.annotations: BookAnnotations | None = None  # reader-made premises for the current book
        self.glossary_text: str = ""  # the series sheet (characters, glossary, style), rendered for the prompt
        self.glossary: Glossary | None = None  # the sheet itself, for checking the renderings in translations
        self._detector_given = detector
        self.detector: BubbleDetector = detector or detector_from_settings(settings)
        self.text_detector: TextBlockDetector | None = None
        # this session's lettered pages from the cache and live erases, in memory only (`render.memo`): a page shown
        # again comes back without detection, erase or typesetting
        self.shown_pages = ShownPages()
        self.erased_regions = ErasedRegions()
        # the last captures' detections, geometry alone (`_detect_kept`): the same pixels detected again take copies
        self.detections = Detections()
        self.stage_times = StageTimes()  # the seconds of each stage on the last pages lettered (Settings > System)
        # developer measuring (`taslation.devmeasure`, a source checkout only): the pipeline reads as in normal reading
        # over the measuring session's own stores (*measure_stores*: the folder of the cache the window gave it,
        # `ui.measure`) - the cache read and written, lines reused, pages lettered ahead, erases taken again, pages read
        # behind the reader (`backlog`) -; a cache that is not the session's own is never read or written while
        # measuring (`foreign_cache`: every page then read afresh, as the mode first had it)
        self.measuring = False
        self.measure_stores: Path | None = None
        self.art_eraser: artwork.ArtEraser | None = None
        self.layout: LayoutModel | None = None
        self._warming: threading.Thread | None = None  # `warm_page_models`, while it loads
        # what the page's models' checks on a GPU through ggml call once one passed (`ggml.pages`; the window's: it has
        # its worker make the page models anew), and their thread
        self.page_models_passed: Callable[[], Any] | None = None
        self._proving: threading.Thread | None = None
        # the graphics card kept ready (``wake_gpu``, `gpuwake.GpuWake`): kept warm while nothing of TASlation's uses it
        # ("on"; the window starts it and says whether the viewer is in front), woken at a turn input ("turn", or "on"
        # where it is not kept warm); `process` and `_detect` stop it as their work begins, `_detect` puts what it did
        # on the page's line
        self.gpu_wake = GpuWake(self)
        self.shaper = Shaper()
        self._models_for: tuple[Any, ...] | None = None  # the settings `art_eraser` and `layout` were made for
        self._build_detectors()
        self.set_annotations(annotations)
        self.ocr = ocr
        self.translator = translator
        self.cache = cache
        self._ocr_memo: dict[str, CharspotReading] = {}  # crop hash -> reading, memory only
        self._unanimous_memo: dict[str, bool] = {}  # crop hash and text -> all readers read it (`_unanimous`)
        self._book_sizes: deque[float] = deque(maxlen=400)  # usual-size samples of the pages so far (`_ocr_regions`)
        self._sizes_lock = threading.Lock()  # (`_add_sizes`: one writer at a time; readers take the deque as it is)
        self._context: deque[list[tuple[str, str]]] = deque(maxlen=max(0, settings.context_pages))
        # the same pages' pairs for a translator that `grows_context` (PLaMo): they only grow, cut back rarely, so that
        # the first request of a page extends the last prompt of the page before (`context_pairs`)
        self._grown = GrowingContext()
        # the beginning of the next page's first request computed while the reader reads (`warm_soon`): its thread,
        # what ends it, and what the last one did (for the tools)
        self._warm_lock = threading.Lock()
        self._warm_thread: threading.Thread | None = None
        self._warm_stop: threading.Event | None = None
        # the step of work behind the reader under way (`backlog`): `stop_warm` stops it as it stops the warming
        self.behind_stop: threading.Event | None = None
        self.behind_paused = False  # (the model let go before a release: the backlog waits for the next page job)
        self.warm_facts: dict[str, Any] | None = None
        # the beginning after a cut of the pairs last warmed by the work behind the reader (`warm_cut`: the premises'
        # text and the pairs cut back), so that a cut still pending is not warmed twice
        self._cut_warmed: tuple[str, tuple[tuple[str, str], ...]] | None = None
        # what ends the page job's own warming of a cut pending while its page is read (`warm_for_page`), until the
        # job's end (`end_page_warm`)
        self._page_warm: threading.Event | None = None
        self.book_names = BookNames()  # the book's names and the renderings they keep (memory only, `premises`)
        self.last_seq: int | None = None
        # the lines its book reuses with its series' other volumes, when the window or the command line read them for
        # the cache at hand (`linememo.series_lines`; else the cache's own: `linememo.held_lines`), and this session's
        # count of the lines reused and asked (Settings > System)
        self.series_lines: linememo.SeriesLines | None = None
        self.line_tally = linememo.Tally()
        # this session's looks for the part of a translation to set larger (`large_part`): counts and time only
        self.large_tally = locate_large.Tally()
        # each unit's lines sent as they were read (`streaming.LineStream`): counts and times only, the newest last
        self.stream_log: deque[dict[str, Any]] = deque(maxlen=200)
        # the window's page job's render, kept for the lettering of the same page after it (`_keep_render`): the
        # thread, the key of what it was made from (`render_key`), the page as rendered, what it wrote on each region
        self._rendered: tuple[int, bytes, np.ndarray, list[tuple[Any, ...]]] | None = None
        self._reuse_render = False  # (`keep_shown`, `kept_page`: that render taken where the key is the same)
        # the readings a person corrected this session (`correct_reading`), newest last: taken wherever the same
        # misreading is read at the same place again (`_take_corrections`). Memory only: never stored, never logged
        self.corrected_readings: deque[CorrectedReading] = deque(maxlen=CORRECTIONS_HELD)
        # (a computer without a GPU, the inpainting model's fill after the page is shown: `refine`) the erases whose
        # model fill is owed (`artwork.LATER`), was given up (`artwork.DROPPED`) or done (`artwork.FILLED`), by erase
        # key, and each page's budget for the model in the pass with the windows charged to it, by the page's key in
        # `shown_pages`
        self._owed: OrderedDict[bytes, str] = OrderedDict()
        self._refine_budgets: OrderedDict[bytes, tuple[budget.PageBudget, set[bytes]]] = OrderedDict()
        self._owed_lock = threading.Lock()
        # the rectangles the person just drew (`add_region`: capture coordinates, when), whose erase the page read
        # again for them makes as the region editor's (`_erase_one`, `artwork.editing`)
        self._framed: list[tuple[Box, float]] = []

    # ------------------------------------------------------------------
    def forget_shown(self) -> None:
        """Let go of this session's lettered pages, live erases and detections kept (`shown_pages`, `erased_regions`,
        `detections`): another book, developer measuring begun or ended (its pages detected afresh). The erases owed
        the inpainting model (`refine`) go with them."""
        self.shown_pages.clear()
        self.erased_regions.clear()
        self.detections.clear()
        with self._owed_lock:
            self._owed.clear()
            self._refine_budgets.clear()

    def foreign_cache(self) -> bool:
        """(developer measuring, `taslation.devmeasure`) Whether the pipeline holds a cache that is not the measuring
        session's own: while measuring, a cache is read and written only when its file lies in the folder of the
        session's stores (`measure_stores`, given by the window with the cache of the session's own: `ui.measure`).
        With any other - which the window never gives while measuring - every page is read afresh, nothing of the
        cache is read or written, nothing is lettered ahead and nothing is read behind the reader (`process`,
        `keep_shown`, `backlog`), so that the normal cache stays untouched whatever came to the pipeline. False outside
        measuring and with no cache."""
        cache = self.cache
        if not self.measuring or cache is None:
            return False
        stores = self.measure_stores
        if stores is None:
            return True
        try:
            return not Path(os.path.abspath(cache.path)).is_relative_to(os.path.abspath(stores))
        except (AttributeError, TypeError, ValueError, OSError):
            return True


    def warm_page_models(self) -> threading.Thread | None:
        """The layout model and LaMa loaded ahead, on a thread of their own at a lower priority (but for what holds a
        model's lock: `_warm`), when the settings in force use them (`_build_models`: detect_model "on", or "auto"
        with the inpainting; art_erase on), each where
        the session's plan has it (`ocr.place.on_gpu`): the window calls it at its start, with the other models, so
        that the first page waits for neither (a fresh start's first cached page 5.3 s with "auto", 3.3 s without).
        Nothing is lettered or kept but the models. The first page that comes meanwhile waits only for what is still
        loading (each model's own lock). On a Mac with Apple silicon, after them, the checks of LaMa and the layout
        model on its GPU that are due (`mpscheck.due`, `mpscheck.Behind`: once a session each, on models of their
        own, a pass counting from the next start; a page reading on that GPU meanwhile waits at most for one model's
        run there, `torchdev.serial`) - nothing anywhere else. The thread, or None when there is nothing to warm (or
        it is warming already)."""
        self._prove_page_models()
        running = self._warming
        if running is not None and running.is_alive():
            return None
        layout, eraser = self.layout, self.art_eraser
        s = self.settings
        if eraser is not None and (getattr(eraser, "later", False) or eraser.failed or not eraser.ready()):
            eraser = None  # (one whose fill comes after the page, `refine`: loaded by the pass, on its own thread)
        if layout is not None and (getattr(layout, "failed", False)
                                   or (s.detect_model == "auto" and eraser is None)):
            layout = None  # ("auto" only runs it with the inpainting: `_detect`)
        models: list[Any] = [m for m in (layout, eraser) if m is not None and hasattr(m, "warm")]
        from . import mpscheck

        if mpscheck.due(s):  # ([] off a Mac with Apple silicon's GPU usable, nothing asked)
            models.append(mpscheck.Behind(s))
        if not models:
            return None
        thread = threading.Thread(target=self._warm, args=(models,), name="taslation-warm-models", daemon=True)
        self._warming = thread
        thread.start()
        return thread

    def _prove_page_models(self) -> None:
        """The layout model's and LaMa's checks on the graphics card through ggml, where they are due (`ggml.pages.due`:
        torch has no GPU and the session's plan put them there), on a thread of their own below normal priority, behind
        the start and every page: nothing waits for it. Only with someone to tell (`page_models_passed`)."""
        from .ocr.ggml import pages

        if self.page_models_passed is None or (self._proving is not None and self._proving.is_alive()):
            return
        if not pages.due():
            return
        wake = self.gpu_wake
        behind = pages.Behind(self.settings, wake.busy, lambda: wake.closed, self.page_models_passed)

        def run() -> None:
            from .threads import lower_priority

            lower_priority(for_good=True)
            try:
                behind.run()
            except Exception:  # noqa: BLE001 - the page goes on as without a GPU
                LOG.info("the page's models could not be checked on the GPU through Vulkan", exc_info=True)

        self._proving = threading.Thread(target=run, name="taslation-page-models", daemon=True)
        self._proving.start()

    def _warm(self, models: Sequence[Any]) -> None:
        """(the warm-up's thread) Below normal, as work beside the reader runs - but for each model's load and first
        run, which hold the model's lock that a page waits for: those are raised to normal within it
        (`threads.at_least_normal`, `LayoutModel.detect`, `ArtEraser._fill`), so that a page that comes meanwhile waits
        for the load at its own priority, not for as long as a busy processor leaves a low thread time."""
        try:
            from .threads import lower_priority

            lower_priority()
        except Exception:  # noqa: BLE001 - only a matter of speed
            pass
        for model in models:
            model.warm()
            if model is not self.layout and model is not self.art_eraser:
                model.release()  # the settings changed meanwhile: this one is not used any more

    def set_translator(self, translator: Translator | None) -> None:
        """Translate with *translator* from now on (the window's, when the target language needs another model:
        `taslation.translate.models`): the one before lets its model go (`release_translator`)."""
        if translator is self.translator:
            return
        self.release_translator()
        self.translator = translator

    def release_translator(self) -> None:
        """The translator's model leaves memory now (`ChatTranslator.release`: its engine's server stopped), for a
        translator that has one, a
        warming under way ended first (`stop_warm`). Never raises: the work it follows is done."""
        self.stop_warm(wait=True)
        release = getattr(self.translator, "release", None)
        if release is not None:
            try:
                release()
            except Exception:  # noqa: BLE001 - the engine's idle timer and TASlation's end stop it all the same
                pass

    def set_cache(self, cache: BookCache | None) -> None:
        self.flush_saves()  # (a save held back goes to the cache it was for)
        self.cache = cache
        self.last_seq = None
        with self._sizes_lock:
            self._book_sizes = deque(maxlen=self._book_sizes.maxlen)  # (a new one: see `_add_sizes`)
        self._save_errors.pop("cache", None)
        self._unprotected.discard("cache")

    @property
    def pages_not_saved(self) -> str:
        """Why the last save of the translation cache failed ("": it went well). What was not written stays in
        memory, and the next save that works writes it."""
        return self._save_errors.get("cache", "")

    @property
    def save_error(self) -> str:
        """Why the last save of the cache, or of the book's annotations, failed ("": all is written). The operating
        system's words for it (no space left, permission denied), no path and nothing of the book."""
        return self.pages_not_saved or self._save_errors.get("annotations", "")

    @property
    def save_unprotected(self) -> bool:
        """Whether the save `save_error` names failed for want of protection (`protect.Unavailable`: on Linux no
        secret store answered, on Windows its data protection refused): nothing was written, plain or otherwise, and
        no disk space freed or file closed helps - the window says so in words of their own (`ui.jobs`)."""
        name = "cache" if self.pages_not_saved else "annotations"
        return name in self._unprotected and bool(self._save_errors.get(name))

    def _save_store(self, name: str, store: Any) -> bool:
        """*store*.save(); a failure (a full disk, a locked file; files that cannot be protected now, which are never
        written unprotected instead: `save_unprotected`) is no reason to lose the page at hand, so it does
        not raise: it is kept in `save_error` for the window to say, until a save of *name* works.
        Within `saves_held`, a save of the cache waits for `flush_saves` (True); so does one while a page job's frame
        is not confirmed (`Provisional`), the cache left marked as it was before the job - and one while the window's
        close has put such a job back and its worker is still on it (`_holding`)."""
        held = self._holding()
        if name == "cache" and held is not None and store is held.cache:
            held.stored = True
            store.dirty = held.dirty  # (the window's close writes none of it: `ui.app.last_save`)
            self._save_due = store
            return True
        if name == "cache" and self._saves_held:
            self._save_due = store
            return True
        try:
            store.save()
        except OSError as e:
            self._save_errors[name] = str(e.strerror or type(e).__name__)
            if isinstance(e, protect.Unavailable):
                self._unprotected.add(name)
            else:
                self._unprotected.discard(name)
            return False
        self._save_errors.pop(name, None)
        self._unprotected.discard(name)
        return True

    @contextmanager
    def page_on_show(self, gate: PageGate | None = None) -> Iterator[PageWork]:
        """(the window's page job, on its worker) Within it, the page `process` reads is the one on show: its cache
        saves wait for it to be shown (`saves_held`), and the translator's model loads while it is read, with the
        page's cancel (`LoadAhead`). Nothing of this thread's is changed for another thread (the backlog's).

        With *gate* pending (a frame not confirmed yet: `PageGate`), the job asks nothing of the translator before the
        window has found its frame on show after it asked (`PageGate.on_show`: `_translate_regions`, `LoadAhead`), and
        what it changes that lasts is held (`Provisional`): the job shows the page, then calls the `PageWork`'s
        ``settle`` - kept once the frame is confirmed, all of it put back when it is not. A job that raises before that
        puts it all back (unless the frame was confirmed first), before the save `saves_held` makes. What it yields
        says which page units the job stored anew. A page job kept for now before it is decided first
        (`decide_kept`)."""
        self.decide_kept()
        before = getattr(_ON_SHOW, "window", False)
        held_work = getattr(_ON_SHOW, "work", None)
        work = PageWork(self, gate)
        _ON_SHOW.window, _ON_SHOW.work = True, work
        try:
            with self.saves_held():
                try:
                    yield work
                except BaseException:
                    work.give_up()  # (before the save `saves_held` makes as the exception goes on)
                    raise
        finally:
            _ON_SHOW.window, _ON_SHOW.work = before, held_work

    @contextmanager
    def saves_held(self) -> Iterator[None]:
        """(the worker) Within it, the saves of the cache that reading a page makes (a page unit stored: `_store_regions`,
        `_save_page`) wait, and are one save, made by `flush_saves` - which the page job calls once the page is
        shown, on this same thread, before any other job can read the cache; the window's close saves a cache left
        unsaved (`ui.app.last_save`). When what runs within raises (Stop, a new page, a failure after a unit was
        stored), the save is made at once, before the exception goes on: a page stored is saved whole as ever."""
        self._saves_held += 1
        try:
            yield
        except BaseException:
            self._saves_held -= 1
            if not self._saves_held:
                self.flush_saves()
            raise
        self._saves_held -= 1

    def flush_saves(self) -> bool:
        """The save of the cache `saves_held` held back, made now (`_save_store`: a failure is kept in `save_error`);
        False when none waited, or the cache was saved since (nothing in it is unsaved); nothing is saved while a page
        job's frame is not confirmed (`Provisional`), nor while the window's close has put such a job back and its
        worker is still on it (`_holding`)."""
        if self._saves_held or self._holding() is not None:
            return False
        cache, self._save_due = self._save_due, None
        if cache is None or not cache.dirty:
            return False
        return self._save_store("cache", cache)

    def _holding(self) -> Provisional | None:
        """The page job whose changes no save writes now: one whose frame is not confirmed (`_held_for`), or one the
        window's close put back while its worker is still on it (`drop_unconfirmed`: what the worker stores until it
        decides the job itself is the job's too). None when there is neither."""
        held = self._held_for
        if held is None:
            late = self._provisional
            held = late if late is not None and late.kept is False else None
        return held

    def drop_unconfirmed(self, wait: float | None = None) -> bool:
        """(the window, as it closes, before anything is saved: `ui.app.App._on_close`) A page job whose frame is not
        confirmed (`Provisional`) leaves nothing: its gate is dropped - one the window confirmed first stays so, and
        its page is kept, marked for the close's save as a page that needed no confirmation is - and what it changed
        goes back. The job's worker puts it back itself once it sees the drop or its cancel (at its gate within
        `GATE_STEP_S`, while it reads at its next check: `PageWork`); the close waits *wait* seconds at most for that
        (`CLOSE_WAIT_S`), then puts it back from this thread. A worker held on the job longer (a model's load) may store
        more of the page meanwhile, in memory alone: until it has decided the job, the close writes the cache and the
        stage times as they were before the job (`to_save`), and the worker's own save comes after it has put the job
        back itself (`PageWork.give_up`, `settle`; `flush_saves`). A page job kept for now is decided (`decide_kept`).
        Whether a page was given up."""
        if self.decide_kept() is False:
            return True
        held = self._provisional
        if held is None:
            return False
        gate = held.gate
        if gate is not None:
            gate.drop()  # (nothing when the window confirmed it first, or the worker gave it up: the first holds)
            if gate.confirmed:
                if not held.over.is_set():
                    held.commit()
                return False
        if not held.over.wait(max(0.0, CLOSE_WAIT_S if wait is None else wait)):
            held.restore()
        return True

    def decide_kept(self) -> bool | None:
        """(the worker: before each of its jobs, and once the time is up, `ui.jobs`; the window's close) The page job
        kept for now (`Provisional.keep`) decided: put back whole when the window took its confirmation back meanwhile
        (`PageGate.take_back`: a sharper picture of its page came) - False -, else kept for good, its gate sealed,
        and saved (`flush_saves`) - True. None when there was none. Before any other job, so that no job changes the
        stores a put-back would take back: a job that is not the one on the sharper picture keeps the page."""
        with self._open_lock:  # (held until it is decided and saved: the close's decision waits for the worker's)
            held = self._kept_open
            if held is None:
                return None
            try:
                if held.gate is not None and not held.gate.seal():
                    held.restore()
                    return False
                held.commit()
                self.flush_saves()
                return True
            finally:
                self._kept_open = None

    def kept_open_left(self) -> float | None:
        """The seconds until the page job kept for now is to be decided (`decide_kept`), 0 when that time is up; None
        when there is none."""
        held = self._kept_open
        if held is None:
            return None
        until = held.gate.open_until if held.gate is not None else float("-inf")
        return max(0.0, until - time.monotonic())

    def to_save(self, store: Any) -> Any:
        """(the window, as it closes: `ui.app.last_save`, `devices.save_times`) What is written of *store* - the
        book's cache, the stage times: *store* itself, or - while a page job whose frame was not confirmed may still
        change it (`Provisional`: held, or put back by the close while its worker is still on the job) - a copy of it
        as it was before that job (`Provisional.before`): what an earlier save left unsaved is written, nothing of the
        job. A job kept (its frame confirmed) is written with *store* as ever."""
        held = self._provisional
        if held is None or held.kept:
            return store
        return held.before(store)

    @property
    def settings(self) -> Settings:
        """The settings in force: the reader's, with the current book's own detection/OCR values on top."""
        base = self._base_settings
        return base.with_overrides(**self._overrides) if self._overrides else base

    def set_margins(self, margins: Sequence[int]) -> None:
        """The capture area read from here on (left, top, right, bottom): the margins of the settings the pipeline was
        given - in the window, the window's own, which it shows the page by. Each step of a page's reading takes the
        margins afresh."""
        self._base_settings.margins = tuple(int(m) for m in margins)  # type: ignore[assignment]

    def _build_detectors(self) -> None:
        s = self.settings
        self.detector = self._detector_given or detector_from_settings(s)
        self.text_detector = (
            TextBlockDetector(TextBlockConfig(white_threshold=s.white_threshold, dark_threshold=s.dark_threshold))
            if s.detect_text_blocks else None
        )
        self.shaper = Shaper(s.white_threshold, s.dark_threshold)
        self._build_models()

    def _build_models(self) -> None:
        """The layout model and the erase on the art, as the settings in force ask and as far as they are installed;
        nothing is loaded here. The erase follows `artwork.available` (its rule, `artwork.runs_here`: art_erase "auto"
        only where torch has a CUDA GPU - or, on a Mac, where LaMa runs on Apple silicon's GPU this session after this
        Mac's own check of it, `artwork.on_apple_gpu` -, "lama" on the CPU too). The layout model finds more on the
        art than the classical detectors do, and the paper fill damages the art there, so on "auto" it only comes with
        the inpainting. On a computer without a GPU, art_erase "auto" with the inpainting model installed
        (`artwork.later_here`) makes an erase whose model fill comes after the page is shown (`ArtEraser.later`,
        `refine`); the layout model does not come with that one on "auto": on the processor it adds some 0.8 s to
        each page before its first line is read (docs/DEVELOPMENT.md), so the regions the pass fills there are those
        the classical detectors find on the art."""
        s = self.settings
        from .ocr import place

        # (and whether each has the graphics card through ggml: a check that passed behind the start, `ggml.pages`)
        key = (str(s.models_dir), s.erase_mode, s.art_erase, s.detect_model, place.page_gpu(place.LAMA),
               place.page_gpu(place.LAYOUT))
        if key == self._models_for:
            return
        self._models_for = key
        for old in (self.layout, self.art_eraser):  # models made for other settings: let go
            if old is not None:
                old.release()
        # (not with the layout model asked for: its regions are erased from the reading's character boxes, which the
        # cache does not keep, so the page a step of the pass letters again from the cache is erased otherwise than
        # the page shown and finds none of its owed erases - measured on series 1 page 1, 0 of 6; such a computer
        # erases with no model on "auto", as before)
        later = (s.erase_mode == "fill" and s.detect_model != "on"
                 and artwork.later_here(s.models_dir, s.art_erase))
        self.art_eraser = (artwork.ArtEraser(s.models_dir, s.art_erase, self._paper_erase, later=later, mend=True)
                           if s.erase_mode == "fill" and (later or artwork.available(s.models_dir, s.art_erase))
                           else None)
        wanted = s.detect_model == "on" or (s.detect_model == "auto" and self.art_eraser is not None
                                            and not self.art_eraser.later)
        self.layout = (LayoutModel(s.models_dir)
                       if wanted and self._detector_given is None and layout_model.available(s.models_dir) else None)

    def set_annotations(self, annotations: "BookAnnotations | None") -> None:
        self.annotations = annotations
        self._save_errors.pop("annotations", None)
        self._unprotected.discard("annotations")
        self._overrides = clean_book_settings(annotations.settings) if annotations is not None else {}
        self._build_detectors()

    def set_book_settings(self, overrides: dict[str, Any] | None) -> dict[str, Any]:
        """Detection/OCR settings for the current book (kept with its annotations)."""
        if self.annotations is None:
            return {}
        applied = self.annotations.set_settings(overrides)
        self.save_annotations()
        self._overrides = dict(applied)
        self._build_detectors()
        return applied

    def save_annotations(self) -> None:
        if self.annotations is not None:
            self._save_store("annotations", self.annotations)

    @property
    def rtl(self) -> bool:
        """Whether the current book is read right to left (a Japanese book; also while it has no annotations, or its
        direction was never set): the order of a spread's two pages (`fingerprint.analyze`) and of a page's bubbles
        (`order_on_page`)."""
        return self.annotations.rtl if self.annotations is not None else True

    def page_scale(self, rgb: np.ndarray) -> float:
        """The scale of the page(s) the capture *rgb* shows, at which the erase takes its measures in px
        (`pagescale.page_scale`): the height of the paper on a viewer with a dark background (`fp.paper_box`), else
        of the capture area - a page shown whole is about as high, a spread's pages too. (Not a page unit's: a unit is
        cropped to the ink.) Where the capture area has no background at its sides - it hugs the page, as the
        see-through mode's does (`ui.live._find_page`) - the paper is looked for on the whole capture, within the
        area: such an area may still take in the viewer's bar above the page or its foot below, and its height was
        then the page's: on a stand-in page 859 px high under the viewer's bar, an area 960 px high, the erase's
        measures some 12 % too large. The last capture's is kept for the next ask (a page's reading asks it more than
        once; the paper is looked for in some 18 ms on a large capture)."""
        margins = tuple(self.settings.margins)
        seen = _SCALE_SEEN[0]
        if seen is not None and seen[0]() is rgb and seen[1] == margins:
            return seen[2]
        area = fp.capture_area(rgb.shape[1], rgb.shape[0], margins)
        box = fp.paper_box(rgb, margins)
        if box is None and any(margins):
            whole = fp.paper_box(rgb)
            if whole is not None:
                box = (max(whole[0], area[0]), max(whole[1], area[1]), min(whole[2], area[2]),
                       min(whole[3], area[3]))
                box = box if box[2] > box[0] and box[3] > box[1] else None
        box = box or area
        scale = pagescale.page_scale(box[3] - box[1])
        try:
            _SCALE_SEEN[0] = (weakref.ref(rgb), margins, scale)
        except TypeError:  # (no weak reference to it)
            pass
        return scale

    def units_of(self, rgb: np.ndarray) -> list[fp.PageUnit]:
        """The page units of the capture *rgb* in the capture area (`fingerprint.analyze`), a spread's two pages in
        the book's reading direction: the boxes and the fingerprints are the same either way; a book read right to
        left is analyzed exactly as before there was a direction to set."""
        margins = self.settings.margins
        return fp.analyze(rgb, margins) if self.rtl else fp.analyze(rgb, margins, rtl=False)

    def set_reading_direction(self, direction: str) -> bool:
        """The current book read in *direction* ("rtl" or "ltr") from now on, kept with its annotations (saved). The
        next reading of a page takes a spread's pages and the bubbles in that order, a page from the cache too (its
        translations stay as they were made); a page lettered before is lettered again (the direction is in
        `_shown_key`). Pages cached before keep their sequence numbers. Whether the direction changed: False without
        a book's annotations, for a direction that is none, or for the one in force ("" and "rtl" read alike)."""
        if self.annotations is None or direction not in READING_DIRECTIONS or not direction:
            return False
        if (direction != "ltr") == self.annotations.rtl:
            return False
        self.annotations.reading_direction = direction
        self.save_annotations()
        return True

    def check_sheet(self) -> Glossary | None:
        """The sheet translations are checked against: the reader's series sheet (None when there is none)."""
        return self.glossary

    def real_translation(self, source: str, output: str) -> bool:
        """`is_real_translation` for the book at hand: the sheet is looked at only for a reply that would fail."""
        language = self.settings.target_language
        return is_real_translation(source, output, language) or is_real_translation(source, output, language,
                                                                                     self.check_sheet())

    def _takes_pair(self, source: str, answer: str) -> bool:
        """Whether a line's answer as the model wrote it is an earlier pair for the requests after it (`grown_pairs`):
        a real translation, not the bare romanisation a short kana line is asked for again over
        (`ask_again_romanised`)."""
        return (bool(answer) and self.real_translation(source, answer)
                and not (_base.REASK_ROMANISED and _base.bare_romanisation(source, answer)))

    def premises(self) -> str:
        """What the model is told before translating: the reader's series sheet as text, carrying the sheet itself
        (`annotations.Premises`: the PLaMo translator takes its glossary from it, the chat prompt the entries the text
        was cut short of) and the book's names held so far (`renderings.NamedPremises`), which the translators add
        to each line's glossary and learn from."""
        return NamedPremises(join_premises("", self.glossary_text), self.check_sheet(), self.book_names)

    def reset_context(self) -> None:
        """Another book, or its translations forgotten: the earlier pages' pairs and the names held go, and so do the
        pairs the translator kept for each line it was asked (`PlamoTranslator.forget_read`: Ask again)."""
        self._context.clear()
        self._grown.clear()
        self._cut_warmed = None
        self.book_names.clear()
        forget = getattr(self.translator, "forget_read", None)
        if callable(forget):
            forget()

    def context_pairs(self) -> list[tuple[str, str]]:
        """The earlier (Japanese, translation) pairs a page's request starts from: for a translator that
        `grows_context` (PLaMo) the pairs of the pages before since the book began or the last cut
        (`translate.base.GrowingContext`: grown to 60, then cut back to the newest 20, earlier when a request would not
        fit after them), the lines the model was asked alone (`_translate_regions`); for the others the last 40 pairs
        of the last ``context_pages`` pages. None with ``context_pages`` 0."""
        if grows_context(self.translator):
            return self._grown.take(context_fits(self.translator, self.premises()))
        pairs: list[tuple[str, str]] = []
        for page in self._context:
            pairs.extend(page)
        return pairs[-40:]

    def warm_soon(self) -> bool:
        """(the window, while nothing of it runs: no page job, no request waiting) The beginning of
        the next page's first request - the premises and the pairs `context_pairs` will give it, as they are now
        (`GrowingContext.peek`: cut back where it will cut them) - computed by the server on a thread of its own
        while the reader reads (`PlamoTranslator.warm_prefix`, which does nothing when the server holds it already),
        so that the page the reader turns to next does not wait for it. Nothing of the book is read for it, nothing
        is kept and nothing is shown: the next request is what it is without it. Not while a page job's changes are
        held (`Provisional`), and one at a time. Whether a warming started; `stop_warm` ends it."""
        warm = getattr(self.translator, "warm_prefix", None)
        if warm is None or not grows_context(self.translator):
            return False
        if self._provisional is not None or self._kept_open is not None or self._held_for is not None:
            return False
        with self._warm_lock:
            if self._warm_thread is not None and self._warm_thread.is_alive():
                return False
            notes = self.premises()
            pairs = self._grown.peek(context_fits(self.translator, notes))
            stop = threading.Event()
            text = str(notes)  # (taken here, while nothing changes the book's names)

            def run() -> None:
                self.warm_facts = warm(text, pairs, stop)

            thread = threading.Thread(target=run, name="taslation-warm", daemon=True)
            self._warm_stop, self._warm_thread = stop, thread
            thread.start()
        return True

    def stop_warm(self, wait: bool = False) -> None:
        """The warming under way (`warm_soon`) sends no more steps; with *wait* (before the model is let go, the
        window's close), until its step under way is answered (`WARM_JOIN_S` at most), so that nothing loads the model
        again after a release. A page job never waits for it: its request comes after its page is read."""
        with self._warm_lock:
            stop, thread = self._warm_stop, self._warm_thread
        if stop is not None:
            stop.set()
        behind = self.behind_stop
        if behind is not None:
            behind.set()  # (and the step of work behind the reader under way: `backlog`)
        if wait:
            self.behind_paused = True  # (the model is let go: nothing behind the reader loads it again for now)
        if wait and thread is not None and thread is not threading.current_thread():
            thread.join(WARM_JOIN_S)

    def cut_pending(self) -> bool:
        """Whether the next request will begin with the earlier pairs cut back (`GrowingContext.cuts_next`: past
        `CONTEXT_GROWS_TO`, or no room left after them) - known once the last request's pairs were added: the next
        request starts from what `GrowingContext.peek` gives now, unless pairs are added before it. After a cut the
        server holds nothing of the prompt past the premises (about 570 to 800 tokens, 1.5 to 2 s on a 6 GB card,
        about once in 50 requests: docs/DEVELOPMENT.md). False for a translator that does not grow its pairs."""
        if not grows_context(self.translator) or not isinstance(self._grown, GrowingContext):
            return False
        return self._grown.cuts_next(context_fits(self.translator, self.premises()))

    def _cut_key(self) -> tuple[str, tuple[tuple[str, str], ...]] | None:
        """(`cut_to_warm`, `warm_cut`) The beginning a cut pending leaves the next request - the premises' text and the
        pairs cut back -, or None with no cut pending, ``warm_cut`` "off", or a translator that warms nothing on the
        GPU now (none that warms, a model not served or served on the processor: there nothing changes)."""
        if getattr(self.settings, "warm_cut", "off") != "on":
            return None
        translator = self.translator
        if getattr(translator, "warm_prefix", None) is None or not self.cut_pending():
            return None
        share = getattr(translator, "gpu_share", None)
        try:
            on_gpu = callable(share) and share() == 1.0
        except Exception:  # noqa: BLE001 - not known: nothing warmed
            on_gpu = False
        if not on_gpu:
            return None
        notes = self.premises()
        pairs = self._grown.peek(context_fits(translator, notes))
        return str(notes), tuple(pairs)  # (the pairs as they are: a `SentPair` keeps its line breaks in the prompt)

    def cut_to_warm(self) -> bool:
        """Whether a cut of the earlier pairs is pending whose beginning was not warmed yet (`warm_cut`): what the work
        behind the reader computes first, before its next step (`backlog.Backlog._step`)."""
        key = self._cut_key()
        return key is not None and key != self._cut_warmed

    def cut_beginning(self) -> tuple[str, tuple[tuple[str, str], ...]] | None:
        """The beginning a cut of the earlier pairs pending leaves the next request (`_cut_key`: the premises' text and
        the pairs cut back) while it was not warmed yet; else None. Taken on the thread that then hands it to
        `warm_cut` on another (`backlog._CutWarming`), as `warm_soon` takes its own: while nothing changes the book's
        names."""
        key = self._cut_key()
        return key if key is not None and key != self._cut_warmed else None

    def warm_cut(self, stop: Any, key: tuple[str, tuple[tuple[str, str], ...]] | None = None) -> dict[str, Any] | None:
        """(the work behind the reader, ``warm_cut`` "on": a step of its own, `backlog.Backlog._warm`, or as a
        translation whose pairs left the cut pending ends, `backlog._CutWarming`) The beginning the next request will
        start from after a cut of the earlier pairs that is pending (`cut_pending`) - the premises and the pairs cut
        back; *key*, `cut_beginning` as the caller took it, else taken here - computed now, on this thread, by the
        warming of the page the reader reads (`PlamoTranslator.warm_prefix`: nothing when the server holds it, in steps,
        *stop* - the step's `backlog.Preempt`, which a turn or any job sets - looked at before each, so that a turn
        waits for one step at the most), whoever asks next: the page the reader turns to (whose job goes on with it as
        its page is read, `warm_for_page`), or the work behind the reader. The window's own warming (`warm_soon`) does
        the same only while nothing of it runs, which is never while the work behind the reader has pages to do. None
        with nothing to warm (`cut_to_warm`); else what the warming did. A warming not stopped is not done again for
        the same cut."""
        key = key if key is not None else self._cut_key()
        if key is None or key == self._cut_warmed:
            return None
        notes, pairs = key
        facts = self.translator.warm_prefix(notes, list(pairs), stop)
        if facts.get("why") != "stopped":
            self._cut_warmed = key
        return facts

    def warm_for_page(self) -> bool:
        """(a page job on show that translates, ``warm_cut`` "on": `_process`, right after `stop_warm`) A cut of the
        earlier pairs pending whose beginning was not warmed yet (`cut_beginning`: the model wholly on the GPU) - the
        very beginning the page's first request starts from, as its lines' sender takes the same pairs
        (`GrowingContext.peek`, `streaming.LineStream`) - computed on a thread of its own while the page is found and
        read (`PlamoTranslator.warm_prefix`, from what the server holds of it: what a warming the turn stopped did is
        not done again), so that the page's first request computes only what is left. The cuts a turn finds this way:
        the one its own stop left pending (the lines a translation of the work behind the reader answered by then kept
        as earlier pairs: `translate.sequence`, ``kept_when_stopped``), and one whose warming it stopped (2026-12-03:
        the first request then computed 450 to 600 tokens, 1.4 to 1.6 s, after the page's reading of 0.2 to 0.4 s with
        the server idle). Any request of the translator ends it (`PlamoTranslator._generate` sets its stop: the step
        then in the server is the request's own beginning), and so do the job's end (`end_page_warm`) and the next page
        (`stop_warm`); one that ran to its end is not done again. The prompts are what they are without it; the
        readers share the GPU with its steps meanwhile. Whether a warming started."""
        key = self.cut_beginning()
        translator = self.translator
        if key is None or translator is None:
            return False
        notes, pairs = key
        stop = threading.Event()

        def run() -> None:
            facts = translator.warm_prefix(notes, list(pairs), stop)
            self.warm_facts = facts
            if facts.get("why") != "stopped":
                self._cut_warmed = key

        thread = threading.Thread(target=run, name=PAGE_WARM_THREAD, daemon=True)
        with self._warm_lock:
            self._warm_stop, self._warm_thread, self._page_warm = stop, thread, stop
        thread.start()
        return True

    def end_page_warm(self) -> None:
        """(a page job's end: `process`) Its own warming (`warm_for_page`), if still under way, sends no more steps: a
        cut still pending is the work behind the reader's to warm, from what the server holds of it (`backlog.Backlog`:
        its next step warms it first)."""
        with self._warm_lock:
            stop, self._page_warm = self._page_warm, None
        if stop is not None:
            stop.set()

    @property
    def font_path(self) -> str | None:
        """Font used for Latin text (informational)."""
        return self.font_for().path

    @property
    def suggested_font(self) -> str:
        """The lettering font the series sheet suggests (a family name), or ""."""
        return self.glossary.style.font if self.glossary is not None else ""

    def font_for(self, text: str = "") -> FontSpec:
        """The font *text* is set in: the series sheet's suggestion where it is installed and has the glyphs,
        else the reader's font file, else the automatic choice for the text's script."""
        s = self.settings
        return find_font(s.font_path, s.fonts_dir, text, s.target_language, self.suggested_font)

    def lettering_for(self, text: str = "", kind: str = "") -> Lettering:
        """How a region's text is set: the font the sheet names for its *kind* (the reader's thought, shout,
        narration, handwritten or sfx, and the sfx of a sound word the reading found: `_sound_word`, kept with the
        cached page: `CachedBubble.sfx`), else the sheet's lettering font, where installed and covering *text*;
        with the kind's italic and bold (thoughts italic, shouts heavier unless the sheet says otherwise)."""
        s = self.settings
        style = self.glossary.style if self.glossary is not None else StyleGuide()
        ls = style.lettering_for(kind)
        spec = find_font(s.font_path, s.fonts_dir, text, s.target_language, (ls.font, style.font))
        return make_lettering(spec, str(s.fonts_dir), ls.italic, ls.bold)

    def kind_lettering(self, kind: str = "") -> LetteringStyle:
        """What the series sheet says of the lettering of *kind* (`StyleGuide.lettering_for`: its font, faces and
        ink), a copy; the built-in default without a sheet."""
        return (self.glossary.style if self.glossary is not None else StyleGuide()).lettering_for(kind)

    def font_status(self) -> tuple[str, str | None]:
        """(the font the series sheet suggests, the installed file it resolves to, or None when this computer
        lacks it); ("", None) when the sheet suggests none."""
        name = self.suggested_font
        if not name:
            return "", None
        return name, resolve_font(name, self.settings.fonts_dir).path

    # ------------------------------------------------------------------ live
    def process(self, image: Image.Image, *, use_cache: bool = True, translate: bool = True,
                progress: ProgressFn | None = None, complete: bool = False,
                events: EventFn | None = None, cancel: threading.Event | None = None,
                on_slow: SlowFn | None = None, reuse: bool = True, timed: bool = True) -> PageResult:
        """`_process`, its line in the session's analysis log written round it (`taslation.analysis`: numbers only,
        while the log is on) and its time budget kept round it (`taslation.budget`: what LaMa may still spend of it; a
        page read for the window over it is said in the log, `over_budget`). With developer measuring on
        (`measuring`) the cache is read and written as ever when it is the session's own, never when it is another
        (`foreign_cache`: the page is then read afresh). The graphics card's keep-warm runs no pass while it is under
        way (`gpuwake.GpuWake.job_began`, `job_ended`), and a page on show (*timed*) that ends stops a turn's wake asked
        before it began (a page done without a detection)."""
        if self.foreign_cache():
            use_cache = False
        wake = getattr(self, "gpu_wake", None)
        began = wake.clock() if wake is not None else 0.0
        page = analysis.begin(None, self.settings.margins, ahead=not timed)
        size = getattr(image, "size", None)
        spending = budget.begin(int(size[0]) * int(size[1]) if isinstance(size, tuple) and len(size) == 2 else 0)
        if wake is not None:
            wake.job_began()
        try:
            result = self._process(image, use_cache=use_cache, translate=translate, progress=progress,
                                   complete=complete, events=events, cancel=cancel, on_slow=on_slow, reuse=reuse,
                                   timed=timed)
        except BaseException as e:
            analysis.end(page, None, outcome=type(e).__name__.lower())
            raise
        finally:
            if wake is not None:  # (the page a turn brought done without a detection - from the cache -: a turn's
                wake.job_ended(began if timed else None)  # wake stopped; the keep-warm resumes after it)
            budget.end(spending)
            self.end_page_warm()  # (its own warming of a cut, `warm_for_page`, if still under way)
        line = None
        if page is not None:
            result.analysis_n = page.n
            line = analysis.end(page, result)
        if timed and spending.over():
            over_budget(spending, result, line)
        return result

    def _process(self, image: Image.Image, *, use_cache: bool = True, translate: bool = True,
                 progress: ProgressFn | None = None, complete: bool = False,
                 events: EventFn | None = None, cancel: threading.Event | None = None,
                 on_slow: SlowFn | None = None, reuse: bool = True, timed: bool = True) -> PageResult:
        """Translate one capture. Every text region found goes to a page unit (`unit_for`), a region below or beside
        a unit that stops short of its page too; only what lies outside the capture area is left out. A unit the
        cache does not hold as it is found now is looked for as the capture reads at another window size first
        (`_resolve`): a page translated at one size is drawn from the cache at another. With
        *complete* (translator mode), a cached page is also completed: live text regions the cache has no bubble
        for are read, translated and added to it; so is a cached page marked `CachedPage.incomplete`, in any mode and
        at each reading until the translation that is missing comes. What was translated is kept whatever else failed,
        the entry marked while a bubble lacks a translation. With *events*, the page is told as it fills in
        (`PageFill`): the regions to read once they are found, each one read, each one lettered as its translation
        arrives (while the model is still writing, with a translator that hands its translations over one by one),
        and the finished page last; a page from the cache gets only the finished page. With *cancel* (the window's
        page job, the lettering ahead of its next showing) a capture whose very pixels were detected whole before,
        with nothing it depends on changed, takes copies of that detection in place of one (`_detect_kept`: the stage
        "detect held" in place of "detect").

        *progress* gets the stages as Messages (see the module's docstring). Once *cancel* is set, `Cancelled` is
        raised: between the detectors, between regions while reading (and before the other readers read one), while
        the rooms are measured, before and during the request to the model, before and while rendering; a page
        cancelled before its translation came back leaves nothing in the cache, and one whose translation came back
        is stored whole before it stops - but for a page the reader turned away from (`turn_away`): the lines answered
        by then are stored, the page marked `CachedPage.incomplete`, so that its next reading reads and asks only for
        the rest (`_complete_page`). *on_slow*(seconds) is called
        (once per request) when the model has said nothing for a while, with a translator that can tell (it takes
        an ``on_slow`` argument). A short line translated before in the book or its series is given that translation
        (`linememo`, with the cache and ``reuse_lines``); *reuse* False ("Translate again") asks the model for every
        line, and keeps its answers for the lines to come. *timed* False: the page's stage times are not counted in
        `stage_times` (a page lettered ahead of its next showing, `keep_shown`).

        In a step of the refinement pass (`refine`), the page is lettered afresh from the cache - never laid over from
        `shown_pages`, and kept there anew - with one region's inpainting done now (`_erase_one`), and only when the
        page is kept there (its key, `_shown_key`, is one): else nothing is done. Such a step stops nothing else."""
        step: _RefineStep | None = getattr(_REFINE, "step", None)
        if step is None:
            self.stop_warm()  # (a page: the warming while the reader read sends no more steps; never waited for)
        if translate and timed and getattr(self.settings, "warm_cut", "off") == "on":
            self.warm_for_page()  # (a cut pending not warmed yet: its beginning computed while the page is read)
        s = self.settings
        timer = _Timer()
        report = progress or (lambda _msg: None)
        original = image.convert("RGB")
        rgb = np.asarray(original)
        analysis.frame(rgb, s.margins)  # (the analysis log: the page's coarse look)
        result = PageResult(image=original, original=original, regions=[])
        fill = PageFill(self, rgb, events, cancel) if events is not None else None

        units = self.units_of(rgb)  # (a spread: the page read first first)
        if use_cache and self.cache is not None:
            units = self._resolve(rgb, units)  # (a page cached as it was read at another window size: read so again)
        result.fingerprints = [u.fingerprint for u in units]
        result.units = list(units)
        timer.lap("fingerprint")
        on_show: PageWork | None = getattr(_ON_SHOW, "work", None) if getattr(_ON_SHOW, "window", False) else None
        if on_show is not None:  # (the window's page job: what it reads, as it goes, for a page turned past; what the
            # backlog read of it before, `reuse`)
            on_show.units = list(units)
            on_show.size = (int(rgb.shape[1]), int(rgb.shape[0]))
            on_show.told(on_show.on_units)
        # the page units the backlog read before, as it read them (`PageWork.reuse`): taken in place of a reading of
        # this frame - nothing found or read on it, the lettering alone goes over it
        lend = on_show is not None and use_cache and translate
        reused: dict[int, list[TextRegion]] = dict(on_show.reuse) if lend and on_show is not None else {}
        found = on_show.found if lend and on_show is not None else None
        keeps = on_show is not None and on_show.on_units is not None  # (copies of what is read: `PageWork.read`)
        if not units:
            result.notes.append("no page content found in the capture")
            result.timings = timer.timings
            if fill is not None:
                fill.finish(result.image)
            return result

        shown_key = self._shown_key(rgb, units, translate, complete) if use_cache and self.cache is not None else None
        if step is not None:  # (a step of the refinement pass: only a page kept whole, lettered afresh)
            if shown_key is None:
                result.timings = timer.timings
                return result
            step.whole = True
            step.budget, step.charged = self._refine_budget(shown_key, int(rgb.shape[0]) * int(rgb.shape[1]))
        elif shown_key is not None:
            got = self.shown_pages.get(shown_key)
            if got is not None:  # shown before this session, from the very pixels: its lettering laid over them
                regions, shown = got
                result.image = Image.fromarray(shown.lay_over(rgb))
                result.regions = regions
                result.notes.extend(shown.notes)
                result.cache_hits = len(units)
                if shown.seq is not None:
                    self.last_seq = shown.seq
                timer.lap("shown before")
                result.timings = timer.timings
                if fill is not None:
                    fill.finish(result.image)
                return result
        check_cancel(cancel)
        report(Message("pipeline.stage_finding"))
        held = False  # (the detection kept of the same pixels taken: `_detect_kept`)
        if reused and all(u.index in reused for u in units):
            regions: list[TextRegion] = []  # (every unit as the backlog read it)
        elif found is not None:
            regions = found  # (the detection of the backlog's read stopped half-way, its regions as found)
        else:
            # (`_detect`: a page on show, its units known, and what cancels it: looked at between the detectors)
            _ON_SHOW.units, _ON_SHOW.rgb, _ON_SHOW.cancel = units, rgb, cancel
            try:
                if cancel is not None:  # (the window's page job, the lettering ahead of its next showing: `keep_shown`)
                    detected, held = self._detect_kept(rgb, units)
                else:
                    detected = self._detect(rgb)
                regions = self._annotate(rgb, detected, units)
            finally:
                _ON_SHOW.units = _ON_SHOW.rgb = _ON_SHOW.cancel = None
        timer.lap("detect held" if held else "detect")  # (a detection taken is no detection: its own stage)
        check_cancel(cancel)

        # every unit's regions in reading order and its cache entry first, so that the regions to read are known
        # (and can be shown) before the first of them is read
        owners = self._owners(rgb, regions, units)
        before = _units_before(rgb, s.margins)
        scale = self.page_scale(rgb)

        def completes(page: CachedPage) -> bool:
            """This reading adds what the cached *page* lacks: in translator mode, and a page marked as lacking it."""
            return translate and (complete or (page.incomplete and self.translator is not None))

        plans: list[tuple[fp.PageUnit, list[TextRegion], CachedPage | None]] = []
        for unit in units:
            check_cancel(cancel)  # (a unit's cache entry taken: some ms each)
            page: CachedPage | None = None
            if unit.index in reused:  # read behind the reader: its regions as read, held to the cache as it is now
                unit_regions = reused[unit.index]
                for r in unit_regions:
                    _place(r, unit, scale)
                self._take_corrections(unit, unit_regions)  # (a misreading corrected since it was read)
                cached = self._lookup(unit, before) if self.cache is not None else None
                if cached is not None:
                    page, distance = cached
                    self.last_seq = page.seq
                    unit_regions = self._apply_read(unit, page, unit_regions, rgb, self._areas_of(units, unit),
                                                    completes(page))
                    result.cache_hits += 1
                    result.notes.append(f"unit {unit.index}: cache hit (seq {page.seq}, distance {distance}), read before")
                else:
                    result.cache_misses += 1
                plans.append((unit, unit_regions, page))
                continue
            unit_regions = [r for r in regions if owners[id(r)] is unit]
            unit_regions = apply_order_hints(order_on_page(rgb, unit.box, unit_regions, self.rtl))
            for r in unit_regions:
                _place(r, unit, scale)
            cached = self._lookup(unit, before) if use_cache and self.cache is not None else None
            if cached is not None:
                page, distance = cached
                self.last_seq = page.seq
                unit_regions = self._apply_cached(unit, page, unit_regions, rgb, self._areas_of(units, unit))
                result.cache_hits += 1
                result.notes.append(f"unit {unit.index}: cache hit (seq {page.seq}, distance {distance})")
            else:
                result.cache_misses += 1
            plans.append((unit, unit_regions, page))
        check_cancel(cancel)
        if fill is not None:
            # (a cached page marked as lacking some, which this reading completes - one the reader turned away from
            # before its end among them -: the translations it holds are lettered at once, beside the regions still
            # to read, which fill in after; a unit read behind the reader is told read at once, its translations held
            # lettered at once too)
            held = [r for unit, unit_regions, page in plans
                    if page is not None and (unit.index in reused or (page.incomplete and completes(page)))
                    for r in unit_regions if r.status == "translated" and r.translated_text]
            done = [r for unit, unit_regions, page in plans if unit.index in reused and (page is None or completes(page))
                    for r in unit_regions if r.status not in ("translated", "unmatched")]
            fill.announce([r for unit, unit_regions, page in plans if unit.index not in reused for r in unit_regions
                           if page is None or (completes(page) and r.status == "unmatched")] + done + held)
            # (each region finished for good as soon as it may be: a unit is ready once read and in its order - one
            # read behind the reader, or cached with nothing to add, at once)
            fill.page_plan([(unit.box, unit_regions) for unit, unit_regions, _page in plans],
                           [unit.index in reused or not unit_regions
                            or (page is not None and not (completes(page)
                                                          and any(r.status == "unmatched" for r in unit_regions)))
                            for unit, unit_regions, page in plans])
            for r in done:
                fill.read(r)
            for r in held:
                fill.read(r)
                fill.final_text(r, r.translated_text)

        out = rgb.copy()
        all_regions: list[TextRegion] = []
        # a page on show in the window that is read to be translated: the model loads while it is read (`LoadAhead`)
        reads = any((page is None and unit_regions) or (page is not None and completes(page))
                    for _unit, unit_regions, page in plans)
        if on_show is not None:
            on_show.needs = {unit.index for unit, unit_regions, page in plans
                             if (page is None and unit_regions) or (page is not None and completes(page))}
            if not on_show.needs:  # (nothing to read: a page the cache holds - its read is done, before it is drawn)
                on_show.told(on_show.on_read)
        work: PageWork | None = getattr(_ON_SHOW, "work", None)
        ahead = (LoadAhead(self, cancel, work.gate if work is not None else None)
                 if getattr(_ON_SHOW, "window", False) and cancel is not None and translate
                 and reads and self.translator is not None else None)
        held_ahead, _ON_SHOW.ahead = getattr(_ON_SHOW, "ahead", None), ahead
        beside: ReadBeside | None = None  # the next unit of a spread, read while this one is translated
        streams: list[LineStream] = []  # (a unit's lines sent as they are read, until its request is made)
        try:
            for n, (unit, unit_regions, page) in enumerate(plans):
                if unit.index in reused:  # read behind the reader: nothing read here, the rest of it asked for
                    if on_show is not None:
                        lent = on_show.lent.get(unit.index)
                        on_show.read[unit.index] = (unit, lent if lent is not None else copy.deepcopy(unit_regions))
                        if on_show.read_all:
                            on_show.told(on_show.on_read)
                    asks = translate and (page is None or completes(page))
                    if asks and n + 1 < len(plans) and plans[n + 1][0].index not in reused:
                        beside = self._read_beside(rgb, plans, n, fill, cancel)
                    if asks:
                        with _read_on(rgb):  # (the frame its lines' masks are made on: `_mask_record`)
                            err = self._translate_read(unit, unit_regions, page, report, fill, cancel, on_slow, reuse)
                        timer.lap("translate")
                        if err:
                            result.error = err
                    all_regions.extend(unit_regions)
                    continue
                if page is not None:
                    if completes(page):
                        err = self._complete_page(rgb, unit, page, unit_regions, report, fill, cancel, on_slow,
                                                  reuse=reuse)
                        if err:
                            result.error = err
                elif unit_regions:
                    stream: LineStream | None = None
                    if beside is not None and beside.index == n:
                        taken, beside = beside, None
                        with analysis.unit_span(n, "wait"):  # (the worker waits for the reading beside to end)
                            taken.take(report, fill)  # (read beside: what it told told now, in its order)
                    else:
                        # (the window's page job: each line goes to the translator as soon as it is read)
                        stream = self._line_stream(unit, unit_regions, fill, cancel, on_slow, translate,
                                                   reuse if use_cache else None)
                        if stream is not None:
                            streams.append(stream)
                        with analysis.unit_span(n):  # (the analysis log: this unit's reading, its readers' calls)
                            self._ocr_regions(rgb, unit_regions, report, fill, cancel, unit_box=unit.box,
                                              stream=stream)
                    self._take_corrections(unit, unit_regions)
                    self._order_read(rgb, unit.box, unit_regions)
                    self.share_rooms(unit_regions, (rgb.shape[1], rgb.shape[0]))  # (each translation's room: its part)
                    if fill is not None:
                        fill.ready(unit_regions)  # (its regions may be finished for good from now on)
                    timer.lap("ocr")
                    if on_show is not None:  # (as read: copies, with a listener - the translation changes them)
                        on_show.read[unit.index] = (unit, copy.deepcopy(unit_regions) if keeps else unit_regions)
                        if on_show.read_all:
                            on_show.told(on_show.on_read)
                    if translate:
                        if not (n + 1 < len(plans) and plans[n + 1][0].index in reused):
                            beside = self._read_beside(rgb, plans, n, fill, cancel)
                        try:
                            try:
                                with analysis.unit_span(n, "translate"):
                                    err = self._translate_regions(unit_regions, report, fill, cancel, on_slow,
                                                                  unit.box, reuse=reuse if use_cache else None,
                                                                  stream=stream)
                            finally:
                                if stream is not None:
                                    streams.remove(stream)
                                    self._close_stream(stream)
                        except Cancelled:
                            # (the reader turned away: the lines answered by then are kept, the unit marked as lacking
                            # the rest, `_keep_answered`; nothing with Stop, nor from a frame never kept: `Provisional`)
                            if (keeps_answered(cancel) and use_cache and self.cache is not None
                                    and self._cacheable(unit_regions)):
                                with _read_on(rgb):
                                    self._store_regions(unit, unit_regions)
                            raise
                        timer.lap("translate")
                        if err:
                            result.error = err
                        if use_cache and self.cache is not None and self._cacheable(unit_regions):
                            with _read_on(rgb):
                                self._store_regions(unit, unit_regions)
                all_regions.extend(unit_regions)
        finally:
            for stream in streams:  # (the unit stopped or failed before its request: nothing it sent lasts)
                self._close_stream(stream)
            if beside is not None:
                beside.drop()  # (the unit before it stopped or failed: the reading ends, nothing of it told)
            _ON_SHOW.ahead = held_ahead
            if ahead is not None:
                ahead.join()  # (the page lets go of the worker with no load of its own under way)

        for i, r in enumerate(all_regions):
            r.order = i
        check_cancel(cancel)
        report(Message("pipeline.stage_rendering"))
        if fill is not None and not fill.regions and self._erases_on_art(out, all_regions):
            self._early_look(rgb, all_regions, fill, cancel)  # a page from the cache: lettered at once, the art after
            timer.lap("early look")
        # (the page job's render taken where this lettering is made from the very same - `keep_shown`, `kept_page`:
        # `render_key`, `_take_render` -; else the regions finished one by one while the model wrote stand for the
        # render, what is left finished now: `PageFill.complete`; else - nothing finished, or what was cannot stand -
        # the page rendered whole. The window's page job (the one that tells its page as it fills in) keeps its
        # render, under the key of what it was made from, for the lettering of the same page after it)
        reusing = self._reuse_render and self._rendered is not None
        keeps = events is not None
        given: dict[int, np.ndarray] = {}  # (the job's: the masks its render is given, its key worked out after)
        if keeps:
            if fill is not None:
                fill.wait()  # (nothing on the drafts' thread changes the regions from here on)
            given = {id(r): r.mask.copy() for r in all_regions}
            if fill is not None:
                given.update(fill.masks_before())  # (a region finished on its own: the mask it was erased with)
        if reusing and self._take_render(self.render_key(out, all_regions), out, all_regions):
            analysis.count("render.reused")
        else:
            if reusing:
                analysis.count("render.again")
            if fill is None or not fill.complete(out, all_regions, cancel):
                if keeps:  # (rendered whole after all: from the masks as they are now)
                    given = {id(r): r.mask.copy() for r in all_regions}
                self._render(out, all_regions, cancel=cancel)
        timer.lap("render")

        result.image = Image.fromarray(out)
        result.regions = all_regions
        self._keep_layers(result)
        result.timings = timer.timings
        if timed:
            self.stage_times.add(timer.timings)
        eraser = self.art_eraser
        if getattr(eraser, "later", False) or _mends(eraser):  # (the page as lettered: its regions whose inpainting is
            #                                                     owed, given up)
            owed = sum(1 for r in all_regions if isinstance(r.inpainted, str) and r.inpainted == artwork.LATER)
            given_up = sum(1 for r in all_regions if isinstance(r.inpainted, str) and r.inpainted == artwork.DROPPED)
            for name, n in (("refine.pending", owed), ("refine.given_up", given_up)):
                if n:
                    analysis.count(name, n)
            if step is not None:
                step.pending = owed
        if shown_key is not None and not result.error and (step is None or step.refined or step.dropped):
            # (a step that found none of the page's owed erases changed nothing: the page as shown stays kept)
            self.shown_pages.put(shown_key, rgb, out, all_regions, result.notes, self.last_seq)
        if fill is not None:
            fill.finish(result.image)
        if keeps:  # (once the window has the page: the key of what its render was made from, and the render, kept)
            self._keep_render(self.render_key(rgb, all_regions, given), out, all_regions)
        return result

    def _shown_key(self, rgb: np.ndarray, units: Sequence[fp.PageUnit], translate: bool,
                   complete: bool) -> bytes | None:
        """The key of this capture's lettering in `shown_pages`: the digest of its pixels in the capture area and the
        signature of all the lettering is made from besides them - every unit's cache entry (its translations, notes,
        flags, boxes and shapes) and the reader's annotations of it (the areas ignored on every page that apply to it
        among them), the settings in force, the series sheet's lettering, the reading direction, which models erase
        and detect. None (the page is lettered from scratch, and not kept) when a unit is not in the cache, or the
        reading adds to a cached page (`process`'s *complete*, a page marked incomplete with a translator). Any change
        of these, or of one pixel, is another key: a page whose translation changed never comes back with the old
        text."""
        assert self.cache is not None
        s = self.settings
        seq = self.last_seq
        parts: list[Any] = []
        for unit in units:
            hit = self.cache.lookup(unit.fingerprint, unit.aspect, s.fingerprint_max_distance, seq)
            if hit is None:
                return None
            page, distance = hit
            if translate and (complete or (page.incomplete and self.translator is not None)):
                return None
            seq = page.seq
            notes = (self.annotations.lookup(unit.fingerprint, unit.aspect, s.fingerprint_max_distance)
                     if self.annotations is not None else None)
            parts.append((unit.index, unit.box, unit.fingerprint, distance, page, notes, self._areas_of(units, unit)))
        eraser, layout = self.art_eraser, self.layout
        sheet = self.glossary.style if self.glossary is not None else None
        sig = signature(parts, s, sheet, self.rtl, layout is not None and not getattr(layout, "failed", False),
                        (eraser.setting, eraser.failed) if eraser is not None else None, self._detector_given is None)
        return _capture_digest(rgb, self._capture(rgb)) + sig

    def keep_shown(self, image: Image.Image, *, complete: bool = False,
                   cancel: threading.Event | None = None) -> bool:
        """A page just translated afresh and on show (*image*, the capture it was read from) lettered once more as its
        next showing letters it - from the cache, as `process` with *complete* does it - and kept in `shown_pages`:
        that showing (the viewer drew the page again, the reader came back to it) is laid over from memory at once,
        the very page it would letter. Nothing is done when the page is not in the cache whole, is kept already, or
        its next reading adds to its cache entry (`_shown_key` is none); its stage times are not counted. The page
        job's own detection of *image* is taken in place of one (`_detect_kept`: the very pixels). *cancel* set (a new
        page, Stop) ends it where `process` stops, and nothing is kept; so does a failure. Whether the page is kept
        now. Nothing while measuring with a cache that is not the session's own (`foreign_cache`: every showing is
        read afresh). Where the regions and translations it letters from the cache are what the page job has just
        rendered - the same key of what a render depends on (`render_key`) -, the job's render is taken
        (`_take_render`): no second render, the page kept all the same."""
        if self.cache is None or self.foreign_cache():
            return False
        try:
            check_cancel(cancel)
            rgb = np.asarray(image.convert("RGB"))
            units = self.units_of(rgb)
            key = self._shown_key(rgb, units, True, complete) if units else None
            if key is None or self.shown_pages.has(key):
                return False
            check_cancel(cancel)
            self._reuse_render = True
            self.process(image, complete=complete, cancel=cancel, timed=False)
            return self.shown_pages.has(key)
        except Exception:  # noqa: BLE001 - Cancelled, or a failure: the next showing letters the page as ever
            return False
        finally:
            self._reuse_render = False
            self._rendered = None  # (the page job's render, kept for this lettering: let go)

    def kept_page(self, image: Image.Image) -> PageResult:
        """(the window's page job: "Translate again" that brought nothing new, the page's translations put back) The
        page as it is kept, `process` of *image* with nothing translated, the page job's render taken where it is
        made from the very same (`render_key`, `_take_render`): nothing rendered a second time when nothing changed."""
        self._reuse_render = True
        try:
            return self.process(image, translate=False)
        finally:
            self._reuse_render = False
            self._rendered = None

    def refines(self) -> bool:
        """Whether the inpainting model fills in after the page is shown here (`refine`): a computer without a GPU,
        art_erase "auto", the model installed and able to run (`artwork.ArtEraser.later`, `refines`); on a computer with
        a GPU only while an erase asked for in the region editor owes its fill at its size (`artwork.ArtEraser.mends`,
        `_owes_any`), and for nothing else."""
        eraser = self.art_eraser
        if bool(getattr(eraser, "later", False)):
            return eraser.refines()
        return _mends(eraser) and eraser.refines() and self._owes_any()

    def refine(self, image: Image.Image, cancel: Any = None) -> tuple[PageResult | None, _RefineStep]:
        """(the window's worker, a page on show finished and nothing else to do) A step of the refinement pass on the
        capture *image*: on a computer without a GPU (`refines`) a page is erased and lettered with no wait for the
        inpainting model - every region the model would fill gets the fill there is without it (`artwork.ArtEraser`'s
        *later*: the tone fill or the paper fill, all else erased as with the model), its inpainting owed
        (`artwork.LATER`) -, and each step fills the first region in reading order still owed with the model, on the
        processor, from the page as it was (`_refine_one`), and letters the page again from the cache (`process`, as
        `keep_shown` letters it: the same lettering, the region's ground changed) and keeps it in `shown_pages` in
        place of the page shown, so that the page shown next, and the window now, show it. The model runs on a thread
        of its own at below-normal priority on few of the processor's threads (`ArtEraser._forward_later`); *cancel*
        (a turn, a job for the worker) stops the step at once between regions and while the model runs
        (`messages.Cancelled`; the run pauses after the network's layer at work and goes on at the next step for the
        same window, `ArtEraser._fill_later`). Nothing is written to disk: a page
        left before it was filled keeps its owed regions in memory (`erased_regions`, `shown_pages`) and the pass goes
        on when it is shown again, as long as these still hold it. The page's budget for the model applies across its
        steps (`_refine_budget`). The page lettered by the step, None where nothing could be (no pass here, not kept
        whole in the cache) or the step changed nothing (none of the page's erases owed under the keys of its regions
        as the cache gives them: a region whose erase hangs on what the reading found that the cache does not keep),
        and the step (what it filled, gave up, what is still owed). On a computer with a GPU the pass exists only for
        the erases asked for in the region editor whose fill at their size a page read along owes (`refines`,
        `artwork.ArtEraser.mends`): the model's copy it runs on the processor is its own, never the GPU's."""
        step = _RefineStep(cancel)
        if not self.refines() or self.cache is None or self.foreign_cache():
            return None, step
        _REFINE.step = step
        try:
            result = self.process(image, cancel=cancel, timed=False)
        finally:
            _REFINE.step = None
        return (result if step.whole and (step.refined or step.dropped) else None), step

    def _detect_kept(self, rgb: np.ndarray, units: Sequence[fp.PageUnit]) -> tuple[list[TextRegion], bool]:
        """`_detect` of the capture *rgb* (its page units *units*) for the window's work - a page job, the lettering
        ahead of its next showing (`keep_shown`), a read behind the reader (`scan`'s *behind*) -, and whether it was
        taken from `detections`: copies of a whole detection of the very same pixels in the capture area (its
        `pixels_digest`) with the very models, detectors and settings it depends on (`_detect_inputs`), so the same
        regions with no layout-model pass (some 110 ms a page unit on a mid-range GPU, more on the processor) and no
        classical detectors (some 100 ms a page). Else detected, and a detection that ended whole (not stopped by the
        cancel, nothing it depends on changed meanwhile) kept for the next look at the same pixels: the digest is
        computed on the detection pool beside it (some 12 ms on a 1920 x 1080 capture, 20 ms on 2560 x 1440), and
        asked of a lookup only when a detection kept fits its quick look (`rows_digest`, the units' boxes and
        fingerprints, the inputs) - a page another frame of a page detected before shows (a sharper picture, the pointer
        moved) costs that quick look, some 1 ms, and the digest only when its quick look is the same. Nothing of the
        page's pixels is kept, nor anything read (`memo.Detections`). The analysis log counts ``detect_memo.hit`` and
        ``detect_memo.miss`` on the page (a hit is no detection: `process` laps it as "detect held") and times
        ``detect_memo.look``, ``capture_digest`` and ``detect_memo.keep``."""
        box = self._capture(rgb)
        objects, values = self._detect_inputs(units)
        with analysis.timing("detect_memo.look"):
            coarse = (rows_digest(rgb, box), tuple((tuple(u.box), u.fingerprint) for u in units))
            held, digest = self.detections.get(coarse, objects, values, lambda: _capture_digest(rgb, box))
        if held is not None:
            analysis.count("detect_memo.hit")
            return held, True
        analysis.count("detect_memo.miss")
        beside = (_detect_pool().submit(_for_page(analysis.current(), _capture_digest), rgb, box)
                  if digest is None else None)
        try:
            regions = self._detect(rgb)  # (one argument: a stand-in of the tests' takes no more)
        except BaseException:
            if beside is not None:
                beside.cancel()  # (nothing to keep: the digest is not wanted, when it has not begun)
            raise
        with analysis.timing("detect_memo.keep"):
            now_objects, now_values = self._detect_inputs(units)
            if now_values == values and all(a is b for a, b in zip(now_objects, objects)):
                try:
                    digest = digest if digest is not None else beside.result() if beside is not None else None
                except Exception:  # noqa: BLE001 - only a matter of speed: the next look detects
                    digest = None
                if digest is not None:
                    self.detections.put(digest, coarse, objects, values, regions)
        return regions, False

    def _detect_inputs(self, units: Sequence[fp.PageUnit]) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
        """What `_detect` of a capture depends on besides its pixels: the objects that detect (the layout model, the
        erase whose readiness lets it work on "auto", the classical detectors, the shaper), compared by identity, and
        the values (whether the model failed, the erase is ready, every setting in force - of which the detection reads
        margins, detect_model and detect_dark_bubbles, through the detectors made for them (`_build_detectors`,
        `detector_from_settings`) detect_text_blocks, white_threshold, dark_threshold, min_bubble_area_ratio,
        max_bubble_area_ratio, min_bubble_size, take_columns_beyond and split_joined_bubbles, through the models
        (`_build_models`) erase_mode, art_erase and models_dir: all of them are compared, so that a setting the
        detection comes to read is never left out -, the units' boxes in their order). Not the reader's annotations,
        areas, notes or reading direction: they are put on the regions after the detection (`_annotate`), the
        direction only through the units' order."""
        s = self.settings
        layout, eraser = self.layout, self.art_eraser
        objects = (layout, eraser, self.detector, self.text_detector, self.shaper)
        values = (bool(getattr(layout, "failed", False)), eraser is not None and bool(eraser.ready()),
                  tuple(getattr(s, f.name) for f in fields(s)), tuple(tuple(u.box) for u in units))
        return objects, values

    def _erases_on_art(self, page: np.ndarray, regions: Sequence[TextRegion]) -> bool:
        """Whether rendering *regions* on *page* (untouched) takes the inpainting model for one of them: a region
        on the art (or light lettering on a dark ground the drawing crosses, `artwork.dark_crossed`) that this
        session's erases do not hold. Never with an erase whose model fill comes after the page (`ArtEraser.later`):
        nothing waits for the model there."""
        eraser = self.art_eraser
        if eraser is None or eraser.failed or getattr(eraser, "later", False):
            return False
        todo = [r for r in regions if erases(r)]
        if not todo:
            return False
        return any(not self.erased_regions.has(self.erase_key(page, r))
                   and (artwork.on_art(page, r) or artwork.dark_crossed(page, r)) for r in todo)

    def _early_look(self, rgb: np.ndarray, regions: Sequence[TextRegion], fill: "PageFill",
                    cancel: threading.Event | None = None) -> None:
        """The page lettered with the paper fill where the inpainting model will fill in the art, sent as an early
        ``page`` (`PageFill`): a page from the cache shows at once, the finished page follows. Made on copies of
        *regions*: nothing of them changes. A failure costs only the early look; *cancel* set stops it (`Cancelled`)."""
        try:
            quick = rgb.copy()
            self._render(quick, copy.deepcopy(list(regions)), quick=True, cancel=cancel)
            h, w = rgb.shape[:2]
            fill.emit("regions", {"boxes": [], "size": (w, h)})
            fill.emit("page", {"image": Image.fromarray(quick), "early": True})
        except Cancelled:
            raise
        except Exception:  # noqa: BLE001 - the finished page is rendered on its own
            pass

    # ------------------------------------------------------------------ behind the reader
    def scan(self, image: Image.Image, *, skip_cached: bool = True, progress: ProgressFn | None = None,
             cancel: threading.Event | None = None, behind: bool = False, keep: Any = None,
             apart: Any = None) -> PageScan:
        """Detect and read a page; keep text and geometry only (the image is not retained). Once *cancel* is set,
        `Cancelled` is raised between regions.

        A page that is already in the cache is re-synchronised with the current
        detection: cached bubbles that no text region corresponds to any more are
        dropped (they were false detections of an earlier reading), text regions the
        cache does not have yet are returned for translation, and the rest is kept
        with its translation.

        With *behind* (a page the reader turned past, read from its capture: `backlog`), *cancel* stops it between
        the detectors too, as it stops a page on show. *keep* (an object, `backlog`) is told the reading as it goes,
        for a page job that takes it in place of a reading of its own (`PageWork.reuse`): ``units`` (the page units),
        ``found`` (copies of the regions as detected, before the reading changes them), ``read`` (by unit index,
        the unit and its regions once read, ordered and given their rooms, as `process` reads them) and, when it has
        one, ``aliases`` (by unit index, for each of those regions the boxes of the regions read in place of it, which
        `ScannedRegion.aliases` gives) - so far, when it is stopped. A *keep* with a ``resume`` (`Backlog._resume_of`:
        the page units -> copies of a read of the same frame stopped before, as ``found``, ``read`` and ``aliases``
        were then, or None) takes that read up: its detection in place of one, its units read as they were then (a
        misreading corrected since taken: `_take_corrections`), the rest read from its detection - what the read
        would have been had it never stopped. Its stages' seconds are kept on what it gives (``timings``: fingerprint,
        detect - "detect held" for a capture whose very pixels a page job detected, `_detect_kept` -, ocr - the last
        with the units held to the cache).

        With *apart* (`backlog`: the frame of a page caught on sight, never confirmed) nothing that lasts changes: the
        cache is only looked up (`BookCache.lookup`: no page another process saved is picked up, none re-keyed, none
        pruned), the page units are not recorded in the book's order, and the character sizes the read samples are
        held to it (``apart.sizes``, the book's sizes as they were plus those: `_HeldSizes`) - what the check at the
        page's next showing adds to the stores or throws away (`Pipeline.adopt_apart`).
        """
        if apart is None:
            return self._scan(image, skip_cached, progress, cancel, behind, keep, False)
        held = getattr(_SIZES, "held", None)
        sizes = _HeldSizes(held.view if held is not None else self._book_sizes)
        _SIZES.held = sizes
        try:
            return self._scan(image, skip_cached, progress, cancel, behind, keep, True)
        finally:
            _SIZES.held = held
            apart.sizes.extend(sizes.samples)

    def _scan(self, image: Image.Image, skip_cached: bool, progress: ProgressFn | None,
              cancel: threading.Event | None, behind: bool, keep: Any, held_apart: bool) -> PageScan:
        """`scan`'s reading; *held_apart*: nothing that lasts changes (`scan`'s *apart*). Its regions are placed on
        their page units at the page's scale before they are read (`_place`), as a page read live places them: the
        OCR's views (`_shell_of`, `_ocr_view`), its judge's least size of a short bubble and its look at the art
        (`_on_the_art`) take their measures in px at it. (They were read at the measures of a page 1170 px high, and
        placed only when the reader came to them: a page read behind the reader could be read otherwise than live.)"""
        s = self.settings
        report = progress or (lambda _msg: None)
        timer = _Timer()
        rgb = np.asarray(image.convert("RGB"))
        scan = PageScan(width=rgb.shape[1], height=rgb.shape[0], timings=timer.timings)
        units = self.units_of(rgb)  # (a spread: the page read first first, and so recorded)
        timer.lap("fingerprint")
        if not units:
            return scan
        resume = getattr(keep, "resume", None) if keep is not None else None
        prior = resume(units) if callable(resume) else None
        prior_read: dict[int, list[TextRegion]] = {}  # (by unit index: the regions the read stopped before had read)
        prior_aliases: dict[int, list[tuple[Box, ...]]] = {}
        aliases = getattr(keep, "aliases", None) if keep is not None else None
        report(Message("pipeline.stage_finding"))
        held = False  # (the detection kept of the same pixels taken: `_detect_kept`)
        if prior is not None:
            found_before, read_before, aliases_before = prior
            by_index = {u.index: u for u in units}
            prior_read = {i: list(rs) for i, (_u, rs) in read_before.items() if i in by_index}
            prior_aliases = {i: list(a) for i, a in (aliases_before or {}).items() if i in prior_read}
            regions = list(found_before)  # (the detection of the read stopped before)
            if keep is not None:  # (told at once: a stop before its units come again keeps them all the same)
                keep.read.update({i: (by_index[i], rs) for i, rs in prior_read.items()})
                if isinstance(aliases, dict):
                    aliases.update(prior_aliases)
        elif behind and cancel is not None:
            check_cancel(cancel)
            _ON_SHOW.units, _ON_SHOW.rgb, _ON_SHOW.cancel = units, rgb, cancel  # (`_detect`: stopped between detectors)
            try:
                detected, held = self._detect_kept(rgb, units)  # (a page a job detected: taken)
                regions = self._annotate(rgb, detected, units)
            finally:
                _ON_SHOW.units = _ON_SHOW.rgb = _ON_SHOW.cancel = None
        else:
            regions = self._annotate(rgb, self._detect(rgb), units)
        if keep is not None:
            keep.units, keep.found = list(units), copy.deepcopy(regions)
        timer.lap("detect held" if held else "detect")
        owners = self._owners(rgb, regions, units)
        before = _units_before(rgb, s.margins)
        if self.annotations is not None and not held_apart:
            for unit in units:
                self.annotations.record_sequence(unit.fingerprint, unit.aspect)
        plans: list[tuple[fp.PageUnit, list[TextRegion], tuple[CachedPage, int] | None]] = []
        scale = self.page_scale(rgb)  # (read at the page's measures, as `_process` reads: `_place`)
        for unit in units:
            hit = None
            if skip_cached and self.cache is not None and held_apart:
                hit = self.cache.lookup(unit.fingerprint, unit.aspect, s.fingerprint_max_distance, self.last_seq)
            elif skip_cached and self.cache is not None:
                hit = self._lookup(unit, before)
            if unit.index in prior_read:  # (read before, ordered then)
                plans.append((unit, prior_read[unit.index], hit))
                continue
            plans.append((unit, apply_order_hints(
                order_on_page(rgb, unit.box, [r for r in regions if owners[id(r)] is unit], self.rtl)), hit))
        for unit, unit_regions, hit in plans:
            su = ScannedUnit(index=unit.index, box=unit.box, fingerprint=unit.fingerprint, aspect=unit.aspect)
            taken = unit.index in prior_read  # (read by the read stopped before: as it read it, ordered and roomed)
            for r in unit_regions:  # (the OCR's views, its judge's sizes, the art's look: at the page's measures)
                _place(r, unit, scale)
            left_out = (self._ocr_regions(rgb, unit_regions, report, None, cancel, unit_box=unit.box)
                        if unit_regions and not taken else [])
            self._take_corrections(unit, unit_regions)
            if not taken:
                self._order_read(rgb, unit.box, unit_regions)
            stands_for: dict[int, list[Box]] = {}  # a region's id -> the boxes of the regions it repeated
            if taken:
                for r, boxes in zip(unit_regions, prior_aliases.get(unit.index) or ()):
                    if boxes:
                        stands_for[id(r)] = list(boxes)
            for gone in left_out or []:
                stands_for.setdefault(id(gone.repeats), []).append(gone.bbox)
            if not taken:
                self.share_rooms(unit_regions, (rgb.shape[1], rgb.shape[0]))  # (the room hint: its own part of a room)
            if keep is not None:
                keep.read[unit.index] = (unit, unit_regions)  # (read: nothing below changes them)
                if isinstance(aliases, dict):
                    aliases[unit.index] = [tuple(stands_for.get(id(r), ())) for r in unit_regions]
            scanned = self._scanned_regions(unit_regions, stands_for)
            if hit is None:
                su.regions = scanned
                scan.units.append(su)
                continue
            page, _distance = hit
            su.stored_fingerprint = page.fingerprint
            japanese = [r for r in scanned if r.is_japanese]
            matched = self._matched_bubbles(unit.normalize, japanese, page.bubbles)
            su.kept.extend(cb for _i, cb in matched)
            matched_at = {i for i, _cb in matched}
            answered = {id(cb) for cb in su.kept}
            left = [cb for cb in page.bubbles if id(cb) not in answered]
            held = self._bubbles_held(unit, left, scanned)
            held_ids = {id(cb) for cb in held}
            held.extend(self._kept_in_areas(units, unit, [cb for cb in left if id(cb) not in held_ids]))
            su.kept.extend(held)
            su.dropped = len(left) - len(held)
            su.regions = [r for i, r in enumerate(japanese) if i not in matched_at]
            su.cached = not su.regions
            if su.cached and (su.dropped or page.incomplete) and not held_apart:  # prune now; nothing to translate
                self._save_page(page.fingerprint, unit.aspect, list(su.kept))
            scan.units.append(su)
        timer.lap("ocr")
        return scan

    def _scanned_regions(self, regions: Sequence[TextRegion],
                         stands_for: dict[int, list[Box]] | None = None) -> list[ScannedRegion]:
        """*regions* of a page unit read, ordered and given their rooms (`share_rooms`), as `scan` keeps them: text
        and geometry, the room of each Japanese one measured (`translation_room`). *stands_for*: by a region's id,
        the boxes of the regions it was read in place of (`ScannedRegion.aliases`)."""
        stands_for = stands_for or {}
        return [ScannedRegion(bbox=r.bbox, text_box=r.letter_box or r.text_box, poly=mask_polygon(r.mask),
                              source_text=r.source_text, status=r.status, order=r.order,
                              kind=r.kind, ocr_confidence=r.ocr_confidence, pieces=r.pieces,
                              speaker=r.speaker, tag=r.tag, continues=r.continues, remark=r.remark,
                              subject=r.subject,
                              room=translation_room(room_mask(r), r.letter_box or r.text_box, r.source_text,
                                                    self.settings, r.kind, r.x0, r.y0, self.suggested_font,
                                                    direction_of(r))
                              if r.status == "untranslated" else 0,
                              aliases=tuple(stands_for.get(id(r), ())), angle=r.angle,
                              size_mix=r.size_mix if r.status == "untranslated" else None, joined=r.joined,
                              kept=r.kept, hand=r.hand)
                for r in regions]

    def _matched_bubbles(self, normalize: Callable[[Box], Any], japanese: Sequence[ScannedRegion],
                         bubbles: Sequence[CachedBubble]) -> list[tuple[int, CachedBubble]]:
        """The cached *bubbles* that a region of *japanese* corresponds to (`bubble_scores`: by its box and the boxes
        it was read in place of, *normalize*d to its page unit), each with that region's index: every bubble takes
        the best region no bubble before it took, as `scan` matches a cached page."""
        matched: list[tuple[int, CachedBubble]] = []
        taken: set[int] = set()
        scores = bubble_scores([[normalize(b) for b in (r.bbox, *r.aliases)] for r in japanese],
                               [cb.box for cb in bubbles], self.settings.match_min_iou)
        for j, cb in enumerate(bubbles):
            best_i, best_iou = -1, 0.0
            for i, _r in enumerate(japanese):
                if i in taken:
                    continue
                score = scores[i][j]
                if score > best_iou:
                    best_i, best_iou = i, score
            if best_i >= 0 and best_iou > 0:
                taken.add(best_i)
                matched.append((best_i, cb))
        return matched

    def scanned_of(self, unit: fp.PageUnit, regions: Sequence[TextRegion]) -> ScannedUnit:
        """(`backlog`: a page the reader turned past once `process` had read it) The page unit *unit* whose *regions*
        `process` read in full - read, ordered, their rooms shared - as `scan` gives a unit, held to the cache as it
        is now (`resync`): what is still to translate of it. Text and geometry only, nothing of the picture; a region
        translated by then counts as Japanese and is matched to its cached bubble like any other."""
        scanned = self._scanned_regions(regions)
        for kept, r in zip(scanned, regions):
            if r.status == "translated" and r.source_text:
                kept.status = "untranslated"  # (its bubble, stored, is matched to it: `resync`)
                kept.size_mix = r.size_mix
        su = ScannedUnit(index=unit.index, box=unit.box, fingerprint=unit.fingerprint, aspect=unit.aspect,
                         regions=[r for r in scanned if r.is_japanese])
        return self.resync(su)

    def resync(self, unit: ScannedUnit) -> ScannedUnit:
        """*unit* (a page unit read ahead) held to the cache as it is now, as `scan` holds a cached page: the cached
        page it is (`BookCache.lookup`, within ``fingerprint_max_distance``) - every bubble of it kept - and its
        Japanese regions no bubble corresponds to (`_matched_bubbles`), which are what is still to translate; all its
        Japanese regions and nothing kept when the cache has no such page. So a translation stored meanwhile - the
        page shown again and completed - is never asked for again, nor overwritten by the unit's store
        (`commit_unit` stores what is kept and what is new). *unit* itself, changed."""
        japanese = [r for r in unit.regions if r.is_japanese]
        hit = (self.cache.lookup(unit.fingerprint, unit.aspect, self.settings.fingerprint_max_distance, self.last_seq)
               if self.cache is not None else None)
        if hit is None:
            unit.kept, unit.stored_fingerprint, unit.regions = [], "", japanese
        else:
            page = hit[0]
            at = {i for i, _cb in self._matched_bubbles(unit.normalize, japanese, page.bubbles)}
            unit.kept, unit.stored_fingerprint = list(page.bubbles), page.fingerprint
            unit.regions = [r for i, r in enumerate(japanese) if i not in at]
        unit.cached = not unit.regions
        return unit

    def adopt_apart(self, units: Sequence[ScannedUnit], apart: Any) -> int:
        """(`backlog`: a page caught on sight whose next showing found the very picture it was caught from, in that
        showing's page job, before it reads anything) What the work on the page held apart (*apart*, `backlog._Apart`)
        stored as that work would have stored it, caught for good: each of *units* held to the cache as it is now
        (`resync`) and stored with the translations held for its regions (`commit_unit`; the page job on show told of
        the unit stored and of the entry it replaced, as `_add_completed` tells it, which a sharper picture of the page
        drops and puts back); the lines kept for reuse; the names the translator learnt (`BookNames.learn`); the
        character sizes read; the pairs its requests answered, after the pages' pairs as a request of the backlog's
        adds them; the line tally; the lines the translator counts as asked for (`PlamoTranslator.draws`, the same
        translator only); the page units in the book's order. Everything under the page job's `Provisional`, as
        anything that job stores: it lasts once that job's frame is kept, and goes back with the rest should it never
        be. A page whose every translation held apart the cache holds already (given before, and lasting) is given
        nothing more. How many of *units* were stored complete."""
        work: PageWork | None = getattr(_ON_SHOW, "work", None)
        s = self.settings
        complete = stored = 0
        for unit in units:
            unit = self.resync(unit)
            texts: dict[int, str] = {}
            flags: dict[int, list[str]] = {}
            large: dict[int, tuple[int, int, float]] = {}
            for i, r in enumerate(unit.japanese()):
                got = apart.texts.get(id(r))
                if got is not None and got[0] is r:
                    texts[i], flags[i] = got[1], list(got[2])
                    if got[3] is not None:
                        large[i] = got[3]
            if not texts or self.cache is None:
                complete += bool(unit.cached)
                continue
            key = unit.stored_fingerprint or unit.fingerprint
            before = self.cache.lookup(key, unit.aspect, s.fingerprint_max_distance, self.last_seq)
            done = self.commit_unit(unit, texts, flags, large or None)
            stored += 1
            if work is not None:
                work.stored.append((key, unit.aspect))
                if before is not None:
                    work.replaced.append(copy.deepcopy(before[0]))
            complete += bool(done)
        if apart.texts and not stored:
            return complete  # (the cache holds every one of them: given before)
        held = linememo.held_lines(self)
        if held is not None:
            for (scope_name, key), text in list(apart.lines.items()):
                held.put(scope_name, key, text)
        for source, translation in list(apart.names):
            self.book_names.learn(source, translation)
        if apart.sizes:
            self._add_sizes(list(apart.sizes))
        if apart.pairs and getattr(self._context, "maxlen", 0):
            if grows_context(self.translator) and isinstance(self._grown, GrowingContext):
                self._grown.extend(list(apart.pairs))
            else:
                self._context.append(list(apart.pairs))
        self.line_tally.reused += int(apart.reused)
        self.line_tally.asked += int(apart.asked)
        draws = getattr(self.translator, "draws", None)
        if apart.draws and callable(draws) and id(self.translator) == apart.translator:
            now = draws()
            for line, n in apart.draws.items():
                now[line] = now.get(line, 0) + int(n)
            self.translator.set_draws(now)
        if self.annotations is not None:
            for unit in units:
                self.annotations.record_sequence(unit.fingerprint, unit.aspect)
        return complete

    def behind_allowed(self) -> bool:
        """Whether work behind the reader (`backlog`) may run now: no page job's changes held for its frame
        (`Provisional`), none kept for now (`decide_kept`) - what `warm_soon` waits for too."""
        return self._provisional is None and self._kept_open is None and self._held_for is None

    def behind_reads_allowed(self) -> bool:
        """Whether the work behind the reader that asks the translator nothing - a page turned past read from its
        capture, its regions made units (`backlog.Backlog._next` with *reads_only*) - may run now: whenever
        `behind_allowed`, and in the hold of a page job kept for now (`Provisional.keep`: its job over, the window
        able to take its confirmation back until its time is up, `kept_open_left`). A read changes nothing that job
        stored (the cache's pruning of a cached page the read finds changed goes back with the rest, should the window
        take it back) and adds nothing to the requests' history; a translation would, and waits for the decision
        (`decide_kept`). The read holds the decision off while it runs (`holding_decision`) and stops as the time is
        up."""
        if self.behind_allowed():
            return True
        held = self._kept_open
        if held is None or self._provisional is not None or self._held_for not in (None, held):
            return False
        left = self.kept_open_left()
        return left is not None and left > 0.0

    @contextmanager
    def holding_decision(self) -> Iterator[None]:
        """(the backlog's read in a page job's hold, on the worker: `backlog.Backlog.step`) The decision of the page
        job kept for now waits while the read runs (`decide_kept` takes the same lock): the window's close, which
        decides it on its own thread (`drop_unconfirmed`, after the read was told to stop: `stop_warm`), neither puts
        that job's stores back nor seals them under the read. The worker decides it itself only between its jobs."""
        with self._open_lock:
            yield

    def _kept_in_areas(self, units: Sequence[fp.PageUnit], unit: fp.PageUnit,
                       bubbles: Sequence[CachedBubble]) -> list[CachedBubble]:
        """Those of *bubbles* (cached, no region found for them) that lie mostly inside an area ignored on every page
        (`_areas_of`): not stale - the area hides them (`_apply_cached` draws none) and kept in the cache, so that the
        area taken back brings their translations back."""
        areas = self._areas_of(units, unit)
        return [cb for cb in bubbles if areas and any(a.holds(cb.box) for a in areas)]

    def _bubbles_held(self, unit: fp.PageUnit, bubbles: Sequence[CachedBubble],
                      scanned: Sequence[ScannedRegion]) -> list[CachedBubble]:
        """Those of *bubbles* a scanned region that is not text to translate lies on (`match_min_iou`), each region
        taking one: a translation typed in the reader's own region the OCR reads nothing in, or one of a region a gate
        turns down this time (`usual_size` hangs on the sizes of the book so far). It stands: what a gate says of a
        reading is no word on a stored translation, and without a Japanese text no pass can make it again. A region
        lies on a bubble by its box or a box it stands for (`bubble_scores`: a page stored with the layout model's boxes
        and read now without it, or the other way round, loses nothing). Only a bubble no region of the page
        corresponds to at all is stale."""
        s = self.settings
        others = [r for r in scanned if not r.is_japanese]
        scores = bubble_scores([[unit.normalize(b) for b in (r.bbox, *r.aliases)] for r in others],
                               [cb.box for cb in bubbles], s.match_min_iou)
        held: list[CachedBubble] = []
        taken: set[int] = set()
        for j, cb in enumerate(bubbles):
            best, best_iou = -1, 0.0
            for i in range(len(others)):
                if i not in taken and scores[i][j] > best_iou:
                    best, best_iou = i, scores[i][j]
            if best >= 0:
                taken.add(best)
                held.append(cb)
        return held

    def _resolve(self, rgb: np.ndarray, units: list[fp.PageUnit]) -> list[fp.PageUnit]:
        """*units* (the capture's, as `units_of` finds them), each one the cache does not hold replaced by its
        counterpart in another reading of the capture (`fingerprint.readings`, the first that the cache holds within
        ``fingerprint_max_distance``, as strict as any lookup): the page as it was read at another window size, whose
        content box came out otherwise there. The counterpart keeps the unit's place (its index) and brings its own
        box - the one the cached page's bubbles are placed by - and fingerprint, which finds the cached entry from then
        on (the lookups, a reader's corrections, `result.units`); nothing is stored or re-keyed. A unit a reading
        does not have (no box of it overlapping the unit's by `RESOLVE_IOU`), and the units of an empty cache, stay as
        they are; the readings stop once every unit is found. Pages another process saved meanwhile are picked up
        first (`BookCache.refresh`)."""
        assert self.cache is not None
        s = self.settings

        def held(unit: fp.PageUnit) -> bool:
            assert self.cache is not None
            found = self.cache.lookup(unit.fingerprint, unit.aspect, s.fingerprint_max_distance, self.last_seq)
            return found is not None

        missed = [u for u in units if not held(u)]
        if missed and self.cache.refresh():
            missed = [u for u in missed if not held(u)]
        if not missed or not len(self.cache):
            return units
        found: dict[int, fp.PageUnit] = {}
        for reading in fp.readings(rgb, s.margins, self.rtl):
            for unit in missed:
                other = None if unit.index in found else _counterpart(unit, reading)
                if other is not None and other.fingerprint != unit.fingerprint and held(other):
                    found[unit.index] = fp.PageUnit(other.box, other.fingerprint, unit.index)
            if len(found) == len(missed):
                break
        return [found.get(u.index, u) for u in units]

    def _lookup(self, unit: fp.PageUnit,
                before: Callable[[], list[fp.PageUnit]] | None = None) -> tuple[CachedPage, int] | None:
        """Find the unit's page in the cache; on a miss, pick up pages another process saved meanwhile,
        then look for the page as a cache kept before 2026-10-31 holds it (*before*: the capture's units as analyze
        found them then, `_units_before`; `_lookup_before`)."""
        assert self.cache is not None
        s = self.settings
        hit = self.cache.lookup(unit.fingerprint, unit.aspect, s.fingerprint_max_distance, self.last_seq)
        if hit is None and self.cache.refresh():
            hit = self.cache.lookup(unit.fingerprint, unit.aspect, s.fingerprint_max_distance, self.last_seq)
        if hit is None and before is not None:
            hit = self._lookup_before(unit, before())
        return hit

    def _lookup_before(self, unit: fp.PageUnit, before: list[fp.PageUnit]) -> tuple[CachedPage, int] | None:
        """The unit's page in a cache kept before 2026-10-31, when the paper on a dark viewer was the large blobs
        alone (`fingerprint.analyze(grow=False)`): a page whose black panels the paper now grows through has another
        unit, and another fingerprint, than the cache kept for it. Each unit of *before* that lies in this one
        (`_inside_unit`) and has another fingerprint is looked for within INDEXED_WITHIN bits (the distance at which
        a page replaces another: at the window size it was read at, the unit as found then gives the very
        fingerprint kept, and two different pages come no closer than some 20 bits). The pages found are re-keyed:
        their bubbles moved from the old unit's box to this unit's (both in this capture), under this unit's
        fingerprint, with the first one's sequence number, in place of the old entries (`BookCache.remove`, which
        a merging save keeps), and saved; from then on the page is found as any other. None when nothing is found."""
        assert self.cache is not None
        found: list[tuple[CachedPage, int, fp.PageUnit]] = []
        for old in before:
            if not _inside_unit(old.box, unit.box) or fp.hamming(old.fingerprint, unit.fingerprint) <= INDEXED_WITHIN:
                continue
            hit = self.cache.lookup(old.fingerprint, old.aspect, INDEXED_WITHIN, self.last_seq)
            if hit is not None and all(hit[0] is not page for page, _d, _old in found):
                found.append((hit[0], hit[1], old))
        if not found:
            return None
        bubbles = [_moved(b, old.box, unit.box) for page, _d, old in found for b in page.bubbles]
        rekeyed = CachedPage(fingerprint=unit.fingerprint, aspect=unit.aspect, bubbles=bubbles,
                             seq=min(page.seq for page, _d, _old in found),
                             incomplete=any(page.incomplete for page, _d, _old in found))
        for page, _d, _old in found:
            self.cache.remove(page.fingerprint)
        rekeyed = self.cache.add(rekeyed)
        self._save_store("cache", self.cache)  # (a failure: kept in memory; saved with the next save)
        return rekeyed, min(d for _page, d, _old in found)

    def _save_page(self, fingerprint: str, aspect: float, bubbles: list[CachedBubble], incomplete: bool = False) -> None:
        """Store a page under *fingerprint*: the entry it matched when it is already cached (so that entry is
        replaced, never duplicated), otherwise the live one; *incomplete*: it lacks a translation
        (`CachedPage.incomplete`)."""
        assert self.cache is not None
        page = self.cache.add(CachedPage(fingerprint=fingerprint, aspect=aspect, bubbles=list(bubbles), seq=-1,
                                         incomplete=incomplete))
        self.last_seq = page.seq
        self._save_store("cache", self.cache)

    def commit_unit(self, unit: ScannedUnit, translations: dict[int, str],
                    flags: dict[int, list[str]] | None = None,
                    large: dict[int, tuple[int, int, float]] | None = None) -> bool:
        """Store translations (keyed by region index, with their review flags and the parts of them set larger,
        *large*: `CachedBubble.large`) for a scanned page unit. What is
        translated is always kept: whatever the unit has is stored, seen before or not, and a region without a
        translation stays untranslated. Only what `is_real_translation` accepts becomes a bubble. Returns True if
        complete: every region has its bubble; else the entry is marked `CachedPage.incomplete`, and the next reading
        asks for the rest."""
        if self.cache is None:
            return False
        new: list[CachedBubble] = []
        complete = True
        for i, r in enumerate(unit.japanese()):
            raw = translations.get(i) or ""
            text = raw.strip()
            if text and self.real_translation(r.source_text, text):
                part = (large or {}).get(i)
                part = locate_large.follow(raw, text, part) if part is not None else None  # (as stripped)
                new.append(scanned_bubble(unit, r, text, (flags or {}).get(i, []), part))
            else:
                complete = False  # that bubble stays untranslated; the next reading or run picks it up
        bubbles = list(unit.kept) + new
        if bubbles:
            self._save_page(unit.stored_fingerprint or unit.fingerprint, unit.aspect, bubbles, incomplete=not complete)
        return complete

    # ------------------------------------------------------------------ stages
    def _capture(self, rgb: np.ndarray) -> Box:
        """The capture area of *rgb*: what the margins leave of it, where text is looked for."""
        return fp.capture_area(rgb.shape[1], rgb.shape[0], self.settings.margins)

    def _bounds(self, rgb: np.ndarray) -> Box | None:
        """The capture area of *rgb* where the frame goes on beyond it on a side (margins left something there), whose
        edges close a bubble cut by them (`TextRegion.bounds`); None where it is the whole frame."""
        box = self._capture(rgb)
        return None if box == (0, 0, rgb.shape[1], rgb.shape[0]) else box

    def _owners(self, rgb: np.ndarray, regions: Sequence[TextRegion],
                units: Sequence[fp.PageUnit]) -> dict[int, fp.PageUnit | None]:
        """The page unit each region (by id) belongs to (`unit_for`): None only outside the capture area."""
        capture = self._capture(rgb)
        return {id(r): unit_for(units, r.bbox, capture, stored_unit(r)) for r in regions}

    def _detect(self, rgb: np.ndarray, units: Sequence[fp.PageUnit] | None = None,
                parallel: bool = False) -> list[TextRegion]:
        """The regions of the page: the layout model's first, each with the classical shape it takes once read, then
        the classical detectors'. Those alone when the model cannot be used, or the erase it needs cannot. *units*:
        the page units of *rgb* (`fingerprint.analyze`, found again when not given). With *parallel* (a page on show:
        `process` says so for its capture on this thread, with its units) the classical detectors run beside the
        layout model, in a worker thread of their own, timed as the page's own work (`_for_page`: the page the
        analysis log times on this thread is theirs there too). A page on show - and a read behind the reader, which
        comes this way too (`scan`'s *behind*) - stops once its cancel event is set (`Cancelled`): before the layout
        model's pass and between its page units, once it waited for the model (`LayoutModel.boxes`), while the classical
        detectors beside it are waited for (`_beside`: never once the event is set - they stop on their own thread at
        their next look at it, and what they found is dropped), between the model's regions while their classical
        shapes are rebuilt, between the classical detectors and within them (`_detect_classical`). Nothing is kept of a
        detection stopped: a page is detected whole or not at all, as `process` and `scan` take it (only a whole one
        is kept for the next look at the same pixels, `_detect_kept`). The graphics card's keep-warm and a turn's wake
        (`gpuwake.GpuWake`) are stopped right before the model's pass - which then waits for their pass in flight at
        the most - and none begins until it is over; what the wake did goes on the page's line (``wake_*``,
        ``warm_at_turn``, ``keep_warm_s``, ...)."""
        cancel = None
        if getattr(_ON_SHOW, "rgb", None) is rgb:
            parallel = True
            units = units if units is not None else _ON_SHOW.units
            cancel = getattr(_ON_SHOW, "cancel", None)
        s = self.settings
        layout, eraser = self.layout, self.art_eraser  # (the window may build others meanwhile)
        # (a stand-in of one argument, as tests use, is called with that one)
        classical_of = (functools.partial(self._detect_classical, cancel=cancel)
                        if cancel is not None and accepts(self._detect_classical, "cancel") else self._detect_classical)
        if layout is None or (s.detect_model == "auto" and not (eraser is not None and eraser.ready())):
            return classical_of(rgb)
        check_cancel(cancel)  # (nothing begun for a page turned past already)
        beside = _detect_pool().submit(_for_page(analysis.current(), classical_of), rgb) if parallel else None
        boxes = [u.box for u in (units if units is not None else fp.analyze(rgb, s.margins))]
        wake = getattr(self, "gpu_wake", None)
        # (the GPU's wake at the turn: no pass of its own from now on, `gpuwake`)
        woken = wake.stop_for_detection() if wake is not None else None
        try:
            found = (layout.boxes(rgb, boxes, cancel=cancel) if cancel is not None and accepts(layout.boxes, "cancel")
                     else layout.boxes(rgb, boxes))
        finally:
            if wake is not None:
                wake.detection_ended()
                for key, value in wake.facts(woken).items():  # (what it did, on this page's line)
                    analysis.fact(key, value)
            # (waited for whatever happened - but for no page turned past: `_beside`)
            classical = _beside(beside, cancel) if beside is not None else None
        check_cancel(cancel)
        if classical is None:
            classical = classical_of(rgb)
        if found is None:
            return classical
        model = model_regions(rgb, found, boxes)
        scale = self.page_scale(rgb)
        bounds = self._bounds(rgb)
        for r in model:
            check_cancel(cancel)  # (a shape rebuilt: the classical detectors over the region's crop, some ms each)
            r.bounds = bounds
            r.after = self.shaper.rebuilt(rgb, r, classical, scale, bounds)
        claimed = Counter(id(r.after.adopted) for r in model if r.after.adopted is not None)
        for r in model:  # a classical region two model regions claim joined two bubbles: neither takes its shape
            if r.after.adopted is not None and claimed[id(r.after.adopted)] > 1:
                r.after = self.shaper.rebuilt(rgb, r, (), scale, bounds)
        for r in model:  # a bubble with no shape of its own on paper closed round it: that paper is its room
            if r.after.tier == 3 and r.after.kind in ("bubble", "dark-bubble"):
                room = artwork.closed_room(rgb, r.after, scale)
                if room is not None:
                    r.after.mask = room
                    analysis.acted(r, "closed_room")
            if PAPER_ROOM and r.after.kind in ("bubble", "dark-bubble"):
                # a bubble whose shape leaves out the lettering its paper holds (a cry run to the outline cuts the
                # paper up): its paper, all of it, is its room and what is erased (`artwork.bubble_paper`)
                room = artwork.bubble_paper(rgb, r.after, scale, s.dark_threshold)
                if room is not None:
                    r.after.mask, r.after.tier = room, PAPER_TIER
                    analysis.acted(r, "bubble_paper")
        return [*model, *classical]

    def _detect_classical(self, rgb: np.ndarray, cancel: threading.Event | None = None) -> list[TextRegion]:
        """The classical detectors' regions of *rgb* (in the capture area, whose edges close a bubble cut by them where
        the frame goes on beyond: `_bounds`); `Cancelled` once *cancel* is set: before the first (a turn on the
        detection pool that came after its page was turned past), between two of them, and within them where they
        take it (`BubbleDetector.detect`: between its white areas; `TextBlockDetector.detect`: between its steps and
        its blocks) - the bubbles' pass alone is some 60 ms of the 100 ms of the sample page on the processor."""
        check_cancel(cancel)
        x0, y0, x1, y1 = self._capture(rgb)
        sub = rgb[y0:y1, x0:x1]
        gray = cv2.cvtColor(sub, cv2.COLOR_RGB2GRAY)
        dark = self.detector.cfg.dark_threshold
        scale = self.page_scale(rgb)  # (the detectors' measures in px at the page's scale)
        bounds = self._bounds(rgb)
        sides = sides_of((x0, y0, x1, y1), bounds, (rgb.shape[1], rgb.shape[0]))
        edges = {"closed": sides} if any(sides) and accepts(self.detector.detect, "closed") else {}
        if cancel is not None and accepts(self.detector.detect, "cancel"):  # (a stand-in without it: between them)
            edges["cancel"] = cancel
        regions = drop_nested(focus_oversized(self.detector.detect(sub, scale=scale, **edges)), gray, dark,
                              scale=scale)
        if self.settings.detect_dark_bubbles:
            check_cancel(cancel)
            regions = merge_regions(regions, drop_nested(focus_oversized(
                self.detector.detect(sub, inverted=True, scale=scale, **edges)), 255 - gray, dark, scale=scale))
        if self.text_detector is not None:
            # text blocks are looked for outside the lettering of the regions found so far: bubbles (closed by an
            # outline), and the text a white or dark area too large for a bubble was cut down to (`focus_oversized`),
            # whose glyphs a block would read and letter a second time
            check_cancel(cancel)
            stop = ({"cancel": cancel} if cancel is not None and accepts(self.text_detector.detect, "cancel")
                    else {})
            bubbles = list(regions)
            regions = merge_regions(regions, self.text_detector.detect(sub, taken=bubbles, scale=scale, **stop))
            if self.settings.detect_dark_bubbles:
                check_cancel(cancel)
                regions = merge_regions(regions, self.text_detector.detect(sub, inverted=True, taken=bubbles,
                                                                           scale=scale, **stop))
        for r in regions:
            r.bounds = bounds
        if x0 or y0:
            for r in regions:
                r.x0 += x0
                r.x1 += x0
                r.y0 += y0
                r.y1 += y0
                tb = r.text_box
                r.text_box = (tb[0] + x0, tb[1] + y0, tb[2] + x0, tb[3] + y0)
                if r.core_box is not None:
                    cb = r.core_box
                    r.core_box = (cb[0] + x0, cb[1] + y0, cb[2] + x0, cb[3] + y0)
                if r.letter_box is not None:
                    lb = r.letter_box
                    r.letter_box = (lb[0] + x0, lb[1] + y0, lb[2] + x0, lb[3] + y0)
        return regions

    def _areas_of(self, units: Sequence[fp.PageUnit], unit: fp.PageUnit) -> list[BookArea]:
        """The areas the reader ignores on every page of the book (`annotations.BookArea`) that apply to *unit* of a
        capture of *units*: those of its side of a two-page spread (`unit_side`) and of its shape."""
        if self.annotations is None or not self.annotations.areas:
            return []
        return self.annotations.areas_for(unit_side(unit, units), unit.aspect)

    def _annotate(self, rgb: np.ndarray, regions: list[TextRegion], units: list[fp.PageUnit]) -> list[TextRegion]:
        """Apply the reader's rectangles: drop detections mostly inside an area ignored on every page of the book
        (`BookArea.holds`, in the terms of the region's page unit) and inside an "ignore" box of the page, add a region
        for every "add" box (it belongs to the page unit it was stored under, wherever that unit's box now ends; an
        area leaves it alone), each region given the reader's note and place in the order its box has. Then one
        bubble's two regions, the layout model's and a classical detector's, become one (`_one_region_each`), each
        with what the reader gave it. A page on show and the backlog's scan both come this way, with or without the
        reader's rectangles."""
        if self.annotations is None:
            return self._one_region_each(regions)
        s = self.settings
        h, w = rgb.shape[:2]
        scale = self.page_scale(rgb)
        capture = self._capture(rgb)
        out = list(regions)
        if self.annotations.areas:
            def in_area(r: TextRegion) -> bool:
                unit = unit_for(units, r.bbox, capture, stored_unit(r))
                return unit is not None and any(a.holds(unit.normalize(r.bbox)) for a in self._areas_of(units, unit))

            out = [r for r in out if not in_area(r)]
        for unit in units:
            page = self.annotations.lookup(unit.fingerprint, unit.aspect, s.fingerprint_max_distance)
            if page is None:
                continue
            if page.skip:
                out = [r for r in out if unit_for(units, r.bbox, capture, stored_unit(r)) is not unit]
                continue
            for nbox in page.ignore:
                box = unit.denormalize(nbox)
                out = [r for r in out if not _inside(box, _center(r.text_box))]
            for nbox in page.add:
                bx0, by0, bx1, by1 = unit.denormalize(nbox)
                box = (max(0, bx0), max(0, by0), min(w, bx1), min(h, by1))
                if box[2] - box[0] < 6 or box[3] - box[1] < 6:
                    continue
                out = [r for r in out if box_iou(r.bbox, box) < 0.3 and not _inside(box, _center(r.text_box))]
                region = manual_region(rgb, box, s.dark_threshold)
                _place(region, unit, scale)
                out.append(region)
            if not page.notes and not page.order:
                continue
            for r in out:
                if unit_for(units, r.bbox, capture, stored_unit(r)) is not unit:
                    continue
                nb = unit.normalize(r.bbox)
                note = page.note_at(nb, s.match_min_iou) if page.notes else None
                if note is not None:
                    _take_note(r, note)
                if page.order:
                    best = max(range(len(page.order)), key=lambda i: box_iou(page.order[i], nb))  # type: ignore[arg-type]
                    if box_iou(page.order[best], nb) >= s.match_min_iou:  # type: ignore[arg-type]
                        r.order_hint = best
        return self._one_region_each(out)

    def _one_region_each(self, regions: list[TextRegion]) -> list[TextRegion]:
        """*regions* with one region for each bubble that the layout model and a classical detector both found: the
        classical one taken off the list and kept as the model's `TextRegion.spare`, read in the model region's turn
        only when the model region is not read as text (`_ocr_regions`). Before, both were read where the model's region
        read as no text (a box over an outline, a crop that a reader took for a drawing), and the page kept both: the
        model's left as drawn - a bubble left in Japanese for the analysis log, its outline drawn in editing - in the
        same place as the classical one lettered, two outlines round one bubble.

        A layout model's region *m* and a classical region *c* are nested (`_nested_pair`) when *m* took its shape
        from *c* (tier 0, `detect.layout.Shaper`), or `NESTED` of the smaller box lies in the larger; one bubble's
        when, further (`_apart` finds nothing against it): one
        of them is a bubble ("bubble", "dark-bubble": lettering on the art, sound words among it, is the readers' to
        sort out, `Pipeline._sound_word`), their text boxes share `COVERED` of the smaller one (the same lettering),
        and the text box of the one with the smaller box lies `SAME_LETTERING` on the other's shape (its mask, or the
        classical shape a model region is to take: an aside in the corner of a large bubble's box, outside its outline,
        is its own). Even then only when the pairing is the one of either: two bubbles joined at a neck that one box
        holds, one bubble the model cut in two, a classical region over two bubbles stay as they are, each read in its
        turn. A reader's rectangle ("manual") is never one. Nothing else is merged: two of the model's regions of one
        lettering, or two classical ones, keep their rules (`_ocr_regions`, `detect.textblocks.merge_regions`).

        The analysis log's page line counts the pairs nested as above (``regions.nested``; and those among the model's
        regions and among the classical ones alone, ``regions.nested_mm``, ``regions.nested_cc``, counted only), those
        made one (``regions.merged``, and ``effect.one_region``) and why the others stayed apart
        (``regions.apart.``: ``kind``, ``lettering``, ``outside``, ``several``)."""
        model = [r for r in regions if r.from_model]
        classical = [r for r in regions if not r.from_model]
        self._count_nested(model, classical)
        if not model or not classical:
            return regions
        pairs: list[tuple[TextRegion, TextRegion]] = []
        apart: Counter[str] = Counter()
        nested = 0
        for m in model:
            if m.kind.startswith("manual"):
                continue
            for c in classical:
                if c.kind.startswith("manual") or not _nested_pair(m, c):
                    continue
                nested += 1
                why = _apart(m, c)
                if why:
                    apart[why] += 1
                else:
                    pairs.append((m, c))
        of_model = Counter(id(m) for m, _c in pairs)
        of_classical = Counter(id(c) for _m, c in pairs)
        gone: set[int] = set()
        for m, c in pairs:
            if of_model[id(m)] > 1 or of_classical[id(c)] > 1:
                apart["several"] += 1
                continue
            m.spare = c
            gone.add(id(c))
            analysis.acted(m, "one_region")
        if nested:
            analysis.count("regions.nested", nested)
        if gone:
            analysis.count("regions.merged", len(gone))
        for why, n in apart.items():
            analysis.count(f"regions.apart.{why}", n)
        return [r for r in regions if id(r) not in gone] if gone else regions

    @staticmethod
    def _count_nested(model: Sequence[TextRegion], classical: Sequence[TextRegion]) -> None:
        """The pairs among the layout model's regions alone and among the classical ones alone whose boxes lie one in
        the other (`NESTED`), counted in the analysis log (``regions.nested_mm``, ``regions.nested_cc``): numbers only,
        nothing changes."""
        for name, group in (("regions.nested_mm", model), ("regions.nested_cc", classical)):
            n = sum(1 for i, a in enumerate(group) for b in group[i + 1:] if nested_share(a.bbox, b.bbox) >= NESTED)
            if n:
                analysis.count(name, n)

    def _complete_page(self, rgb: np.ndarray, unit: fp.PageUnit, page: CachedPage, regions: list[TextRegion],
                       report: ProgressFn, fill: PageFill | None = None, cancel: threading.Event | None = None,
                       on_slow: SlowFn | None = None, reuse: bool = True) -> str:
        """Translator mode, and a page marked `CachedPage.incomplete`: read and translate the live regions a cached
        page has no bubble for, and add what the model gave, also when it failed for the others, or when the reader
        turned away meanwhile (`turn_away`: what was answered by then). The mark goes once no text is left without a
        translation, and comes when one is; a reading that added nothing to a marked page leaves it as it was. *reuse* False ("Translate again" of a page whose corrected lines stayed,
        `forget_page`'s *keep_edited*): every line asked of the model (`linememo`). Returns "" or the Message of what
        went wrong."""
        todo = [r for r in regions if r.status == "unmatched"]
        err: str = ""
        if todo:
            self._ocr_regions(rgb, todo, report, fill, cancel, [r for r in regions if r.status == "translated"],
                              unit_box=unit.box)
            regions.extend(r for r in todo if not any(r is q for q in regions))  # (a paragraph made of pieces, `_prose`)
            self._take_corrections(unit, todo)
            regions[:] = [r for r in regions if r.status != "repeated"]
            self._order_read(rgb, unit.box, regions)  # what was read now, in its place among the translations
            if fill is not None:
                fill.ready(regions)  # (its regions may be finished for good from now on)
            todo = [r for r in regions if any(r is t for t in todo)]
            try:
                err = self._translate_regions(todo, report, fill, cancel, on_slow, unit.box, reuse=reuse)
            except Cancelled:
                if keeps_answered(cancel):  # (the reader turned away: the lines answered by then are added)
                    self._add_completed(unit, page, todo)
                raise
        self._add_completed(unit, page, todo)
        return err

    def _apply_read(self, unit: fp.PageUnit, page: CachedPage, read: list[TextRegion], rgb: np.ndarray,
                    areas: Sequence[BookArea], completes: bool) -> list[TextRegion]:
        """(a page unit the backlog read, `PageWork.reuse`) The regions *read* behind the reader held to the cached
        *page* as a live page's are (`_apply_cached`): a region a cached bubble corresponds to takes its translation;
        with *completes* (a page marked as lacking some, translator mode) the others keep what their reading said -
        those read as Japanese are what is still to translate -, else they stay unmatched as on a cached page."""
        status = {id(r): r.status for r in read}
        regions = self._apply_cached(unit, page, read, rgb, areas)
        if completes:
            for r in regions:
                if r.status == "unmatched" and id(r) in status:
                    r.status = status[id(r)]
            self._erase_only(regions)
            self._order_read(rgb, unit.box, regions)
        return regions

    def _translate_read(self, unit: fp.PageUnit, regions: list[TextRegion], page: CachedPage | None,
                        report: ProgressFn, fill: PageFill | None, cancel: threading.Event | None,
                        on_slow: SlowFn | None, reuse: bool) -> str:
        """(a page unit the backlog read, `PageWork.reuse`) What is still to translate of its *regions* asked for and
        stored as a page read on show stores it: added to the cached *page* (`_add_completed`), or the unit stored
        (`_store_regions`); the lines answered by then kept when the reader turns away. "" or what went wrong."""
        todo = [r for r in regions if r.status == "untranslated"]

        def store() -> None:
            if self.cache is None:
                return
            if page is not None:
                self._add_completed(unit, page, todo)
            elif self._cacheable(regions):
                self._store_regions(unit, regions)

        try:
            err = self._translate_regions(regions, report, fill, cancel, on_slow, unit.box, reuse=reuse)
        except Cancelled:
            if keeps_answered(cancel):  # (the reader turned away: what was answered by then, `_keep_answered`)
                store()
            raise
        store()
        return err

    def read_signature(self, units: Sequence[fp.PageUnit]) -> bytes:
        """What a reading of a capture whose page units are *units* depends on besides its pixels: the settings in
        force, the capture area among them, the reader's annotations of each unit (the areas ignored on every page that
        apply to it among them), the reading direction, which detectors and which OCR read (`backlog`: a page read
        behind the reader is taken as read only while this is the same) - the digest of `read_parts`."""
        return signature(*self.read_parts(units).items())

    def read_parts(self, units: Sequence[fp.PageUnit]) -> dict[str, Any]:
        """`read_signature`'s parts by name, each a digest (`render.memo.signature`) but the capture area: every setting
        in force but the capture area, each by its own name (``setting.<name>``); the capture area itself (``area``,
        the margins, left, top, right, bottom: in the window no setting of the reader's alone - it is set from the page
        panels found in the viewer's frames so far, their union, `ui.live._apply_found_margins`, and the strips along
        its edges, `ui.seethrough.strip_margins`, while no job runs, and so may be another at a page's next showing
        with nothing changed by anyone); the reader's annotations of each unit (``notes``); the areas ignored on every
        page that apply to each (``areas``); the reading direction (``direction``); whether the layout model reads
        (``layout``); whether the detectors are the program's own (``detector``); which OCR reads (``ocr``). The check
        of a page caught on sight at its next showing compares them one by one (`backlog.Backlog.check_shown`: the
        area apart only where it now leaves out more than the box slack along a side, `backlog._parts_apart`) and its
        line in the analysis log names those that differ - names only, never a value."""
        s = self.settings
        parts: dict[str, Any] = {f"setting.{name}": signature(value) for name, value in _setting_items(s)}
        parts["area"] = tuple(int(m) for m in s.margins)
        annotations = self.annotations
        parts["notes"] = signature([annotations.lookup(u.fingerprint, u.aspect, s.fingerprint_max_distance)
                                    if annotations is not None else None for u in units])
        parts["areas"] = signature([self._areas_of(units, u) for u in units])
        parts["direction"] = signature(self.rtl)
        layout = self.layout
        parts["layout"] = signature(layout is not None and not getattr(layout, "failed", False))
        parts["detector"] = signature(self._detector_given is None)
        ocr = self.ocr
        parts["ocr"] = signature(type(ocr).__name__ if ocr is not None else None, getattr(ocr, "name", None))
        return parts

    def _add_completed(self, unit: fp.PageUnit, page: CachedPage, todo: list[TextRegion]) -> None:
        """`_complete_page`'s translations of *todo* added to the cached *page*, its mark set while one lacks a
        translation; nothing when nothing changes. The page job on show is told (`PageWork`): the unit among those it
        stored, and the entry as it was, which a sharper picture of the page puts back. Read on a frame (`_read_on`),
        each new line gets its lettering mask and lock (`_mask_record`)."""
        rgb = getattr(_READ_FRAME, "rgb", None)
        new = [r for r in todo if r.status == "translated"]
        lacking = any(r.status in ("untranslated", "ocr-unavailable") for r in todo)
        if self.cache is None or (not new and lacking == page.incomplete):
            return
        bubbles = list(page.bubbles)  # (the cached page itself is never changed: its entry is replaced, `_save_page`,
        # so that a page job whose frame is never confirmed leaves it as it was, `Provisional`)
        grey_once: list[np.ndarray | None] = [None]
        for r in new:
            poly = [unit.normalize((int(x) + r.x0, int(y) + r.y0, int(x) + r.x0, int(y) + r.y0))[:2]
                    for x, y in mask_polygon(r.mask)]
            bubbles.append(CachedBubble(box=unit.normalize(r.bbox), text=r.translated_text, poly=poly, flags=list(r.flags),
                                        note=r.reader_note, angle=r.angle,
                                        large=locate_large.checked(r.translated_text, r.large), joined=r.joined,
                                        sfx=r.tag == "sfx", kept=r.kept, hand=r.hand,
                                        layers=self._mask_record(rgb, unit, r, grey_once)))
            r.from_cache = not page.incomplete  # (a marked page's are new to the reader)
        work: PageWork | None = getattr(_ON_SHOW, "work", None)
        if work is not None:
            work.stored.append((page.fingerprint, page.aspect))
            work.replaced.append(copy.deepcopy(page))
        self._save_page(page.fingerprint, page.aspect, bubbles, lacking)

    # ------------------------------------------------------------------ translator mode
    def rerender(self, result: PageResult) -> None:
        """Draw the result's regions again over its original image (after an edit)."""
        out = np.asarray(result.original).copy()
        # an edit of one region leaves the others' sizes alone: their caps are their own (``size_caps = "original"``:
        # each worked out again from its region alone, the edited one's from its new text), or kept as the page had them
        self._render(out, result.regions, recap=getattr(self.settings, "size_caps", "original") != "page")
        result.image = Image.fromarray(out)
        self._keep_layers(result)

    def _page_for(self, unit: fp.PageUnit) -> CachedPage:
        assert self.cache is not None
        hit = self.cache.lookup(unit.fingerprint, unit.aspect, self.settings.fingerprint_max_distance, None)
        if hit is not None:
            return hit[0]
        return CachedPage(fingerprint=unit.fingerprint, aspect=unit.aspect, bubbles=[], seq=-1)

    def set_translation(self, result: PageResult, region: TextRegion, text: str, edited: bool = True,
                        large: Any = ...) -> bool:
        """Store *text* as the translation of *region* (on its cached page) and redraw the result. A short line's is
        kept as a person's translation for the identical lines to come (`linememo.remember_edit`). *edited*: the person
        wrote it (`CachedBubble.edited`: kept when the page is translated again, listed in "Corrected translations");
        False for the model's answer the person took as it came (the editor's Ask again). *large*: the part of *text* to
        set larger (`TextRegion.large`; None: none); by default the region's part follows the change of its text
        (`locate_large.follow`: moved, or gone where the change touched it)."""
        text = text.strip()
        if self.cache is None or region.unit >= len(result.units) or not text:
            return False
        large = (locate_large.follow(region.translated_text or "", text, region.large) if large is ...
                 else locate_large.checked(text, large))
        linememo.remember_edit(self, result, region, text)  # (saved with the page, below)
        region.reused_text = ""
        unit = result.units[region.unit]
        page = self._page_for(unit)
        nbox = unit.normalize(region.bbox)
        best = max(page.bubbles, key=lambda b: box_iou(b.box, nbox), default=None)  # type: ignore[arg-type]
        if best is not None and box_iou(best.box, nbox) >= self.settings.match_min_iou:  # type: ignore[arg-type]
            best.text = text
            best.flags = []  # the reader has looked at it
            best.reused = False
            best.edited = edited
            best.large = large
            best.sfx = region.tag == "sfx"
            best.kept, best.hand = region.kept, region.hand
        else:
            poly = [unit.normalize((int(x) + region.x0, int(y) + region.y0, int(x) + region.x0, int(y) + region.y0))[:2]
                    for x, y in mask_polygon(region.mask)]
            page.bubbles.append(CachedBubble(box=nbox, text=text, poly=poly, note=region.reader_note, angle=region.angle,
                                             edited=edited, large=large, joined=region.joined,
                                             sfx=region.tag == "sfx", kept=region.kept, hand=region.hand))
        # a page that enters the cache with this one line alone may lack the others: the next reading sees
        self._save_page(page.fingerprint, page.aspect, page.bubbles, page.incomplete or page.seq < 0)
        region.translated_text = text
        region.large = large
        region.status = "translated"
        region.from_cache = True
        region.flags = []
        self._erase_only([region])  # (kept in the cache, set again once the region is no longer "erase only")
        self.rerender(result)
        return True

    def cached_line(self, result: PageResult, region: TextRegion) -> CachedBubble | None:
        """*region*'s line on its cached page, found as `set_translation` finds the one it stores: on the cached page
        of its unit (`fingerprint_max_distance`), the line whose box overlaps the region's most, `match_min_iou` at
        least; None without a cache, a cached page or a line there. Read only."""
        if self.cache is None or not 0 <= region.unit < len(result.units):
            return None
        unit = result.units[region.unit]
        hit = self.cache.lookup(unit.fingerprint, unit.aspect, self.settings.fingerprint_max_distance, None)
        if hit is None:
            return None
        nbox = unit.normalize(region.bbox)
        best = max(hit[0].bubbles, key=lambda b: box_iou(b.box, nbox), default=None)  # type: ignore[arg-type]
        if best is None or box_iou(best.box, nbox) < self.settings.match_min_iou:  # type: ignore[arg-type]
            return None
        return best

    def corrected(self, result: PageResult, region: TextRegion) -> bool:
        """Whether *region*'s translation on its cached page is the person's own (`CachedBubble.edited`; the line as
        `cached_line` finds it); False without a cache or a line there."""
        line = self.cached_line(result, region)
        return bool(line is not None and line.edited)

    def set_large(self, result: PageResult, region: TextRegion, large: Any) -> bool:
        """Store *large* as the part of *region*'s translation to set larger (the region editor's Larger and One
        size, the text itself unchanged: `TextRegion.large`, checked against the text; None: none) on its cached
        page, and redraw the result. The translation stays whose it was (`CachedBubble.edited` untouched). False
        without a cache, a translation, or the bubble in the cache."""
        text = region.translated_text or ""
        if self.cache is None or region.unit >= len(result.units) or not text.strip():
            return False
        large = locate_large.checked(text, large) if large is not None else None
        unit = result.units[region.unit]
        page = self._page_for(unit)
        nbox = unit.normalize(region.bbox)
        best = max(page.bubbles, key=lambda b: box_iou(b.box, nbox), default=None)  # type: ignore[arg-type]
        if best is None or box_iou(best.box, nbox) < self.settings.match_min_iou or best.text != text:  # type: ignore[arg-type]
            return False
        best.large = large
        self._save_page(page.fingerprint, page.aspect, page.bubbles, page.incomplete or page.seq < 0)
        region.large = large
        self.rerender(result)
        return True

    def page_context(self, result: PageResult, region: TextRegion, limit: int = 12) -> list[tuple[str, str]]:
        """The page's translated lines before *region* in reading order, as (Japanese, translation)."""
        pairs: list[tuple[str, str]] = []
        for r in result.regions:
            if r is region:
                break
            if r.status == "translated" and r.source_text and r.translated_text:
                pairs.append((r.source_text, r.translated_text))
        return pairs[-limit:]

    def read_with(self, result: PageResult, region: TextRegion) -> list[tuple[str, str]] | None:
        """The earlier pairs the reading asked *region*'s line after, as the translator kept them
        (`PlamoTranslator.read_after`: the pairs that only grow as the line's page request was given them - the
        bounds and cut-backs of `context_pairs` -, then the page's lines before it as their requests computed them),
        looked up by the line as read (its reading, or the OCR's before the person corrected it) and the line before
        it on the page; None where the translator keeps none: one that does not (the chat translator), a line no
        reading of this session asked (a page shown from the cache of another session, a line the line memo
        answered), another book since (`reset_context`)."""
        read = getattr(self.translator, "read_after", None)
        if not callable(read) or not callable(getattr(self.translator, "translate_again", None)):
            return None
        before = self.page_context(result, region, 1)
        last = before[-1][0] if before else ""
        for line in dict.fromkeys(t for t in (region.source_text, getattr(region, "ocr_reading", None)) if t):
            pairs = read(line, last)
            if pairs is not None:
                return pairs
        return None

    def ask_again(self, result: PageResult, region: TextRegion, source: str | None = None,
                  subject: str | None = None) -> str:
        """One more translation of *region* from the model, after the earlier pairs the reading asked its line after
        (`read_with`: the pairs of the earlier pages and the page's lines before it as its request had them, so that
        the line is asked as the reading asked it - Ask again with only the page's lines gave worse answers than the
        reading's in the measurement of 2026-12-12 - and the server takes the beginning of the prompt from what it
        holds of the reading), else, where nothing earlier is known, after the page's earlier lines (`page_context`),
        with the premises and the reader-made facts, spelt as the series sheet spells (`terms.spelt_right`, as every
        fresh translation is: the editor shows it before anything is saved); "" when none came. Nothing of it is kept
        for the reading's next request. *source*: the Japanese to translate as the person corrected it in the editor
        ("Read as:", `textclean.clean_reading`; nothing of it is kept here); the region's own reading when None or
        empty. *subject*: the subject the line leaves out as the editor shows it (a key of `subjects.KEYS`, "" none:
        the translator writes it into the line it is sent), in place of the region's own (`TextRegion.subject`, which
        Save stores) when not None; nothing of it is kept here."""
        source = clean_reading(source) if source else ""
        source = source or region.source_text
        if self.translator is None or not source or region.tag == ERASE_ONLY:
            return ""
        meta = region_meta(region)
        if subject is not None:  # (the editor's, not saved yet: Ask again asks with what it shows)
            meta.pop("subject", None)
            if known_subject(subject):
                meta["subject"] = known_subject(subject)
        pairs = self.read_with(result, region)
        if pairs is not None:
            outs = [self.translator.translate_again(source, pairs, self.premises(), meta or None)]
        else:
            outs = self.translator.translate_page([source], self.page_context(result, region), self.premises(),
                                                  meta=[meta] if meta else None)
        text = spelt_right(self.check_sheet(), source, ((outs[0] if outs else "") or "").strip(), region.speaker)
        text = balance_marks(text)
        return text if text and self.real_translation(source, text) else ""

    def ask_subjects(self, result: PageResult, region: TextRegion, source: str | None = None,
                     stop: Callable[[], bool] | None = None) -> list[tuple[str, str]]:
        """The region editor's Compare: *region*'s line asked of the model once for each subject of `subjects.KEYS`
        (I, we, you familiar and polite, he, she, they, in that order), each exactly as `ask_again` asks it with that
        subject - the reading *source* (the editor's "Read as:"; the region's own when None or empty), after the same
        earlier pairs, spelt as the series sheet spells and its marks balanced -, as (key, answer), "" where none came:
        a region whose kind is erase only, no translator or no Japanese have "" for every key, as `ask_again` gives
        them. Nothing of it is kept: not for the reading's next requests, and not for the region, whose own subject
        stays (Save stores the one the person picks). *stop*: looked at before each request (in the worker); once
        True, the subjects not asked yet answer "" (the editor closed meanwhile, on a computer where a request takes
        seconds). A request that fails raises as `ask_again`'s does, and nothing comes of the others.

        In the measurement of 2026-12-13 (docs/OFFLINE_VERIFICATION.md, "The subject a line leaves out": three
        subjects asked a line, 私は, 君は and 彼は) a request took 0.13 s on the GPU, and an answer with the right person
        and a sound meaning was among a line's for 14 of the 17 lines whose person the reading got wrong."""
        answers: list[tuple[str, str]] = []
        for key in SUBJECT_KEYS:
            if stop is not None and stop():
                answers.append((key, ""))
                continue
            answers.append((key, self.ask_again(result, region, source, subject=key)))
        return answers

    def large_of(self, result: PageResult, region: TextRegion, text: str, source: str | None = None
                 ) -> tuple[int, int, float] | None:
        """The part of *text*, an answer of `ask_again` for *region*, to set larger where the region's Japanese
        lettering set a part larger (`TextRegion.size_mix`, read again for a page from the cache by `read_source`):
        found as a page's is (`large_part`), after the page's earlier lines; None when there is none. *source*: the
        reading the answer was asked for, as `ask_again` takes it (the part mapped onto it)."""
        mix = region.size_mix
        source = clean_reading(source) if source else ""
        if mix is not None and source and source != region.source_text:
            mix = mix.on(source)
        return self.large_part(source or region.source_text, mix, text, region_meta(region),
                               self.page_context(result, region))

    def read_source(self, result: PageResult, region: TextRegion) -> str:
        """The Japanese of *region* read again from the capture *result* was made from, as a page's reading reads it
        (charspot, then what all the readers settle on; memoised by the crop's pixels, in memory only): for the region
        editor of a page shown from the cache, whose regions carry no Japanese since the cache keeps none. The
        region's `source_text` and `ocr_confidence` take the reading - the person's reading where they corrected this
        misreading here this session (`_take_corrections`); its status and translation stay, and nothing is stored.
        "" without the OCR, or when nothing is read there."""
        if self.ocr is None:
            return ""
        rgb = np.asarray(result.original)
        view = self._ocr_view(rgb, region)
        reading = self._read(rgb, region, region.text_box, view)
        reading = self._settle(rgb, region, region.text_box, reading, view)
        region.source_text = reading.text
        region.size_mix = self._size_mix(rgb, region, region.text_box, reading, view)
        region.ocr_reading = None
        region.ocr_confidence = min(reading.score, SPLIT_CONFIDENCE) if reading.split else reading.score
        if region.unit < len(result.units):
            self._take_corrections(result.units[region.unit], [region], keep_status=True)
        return region.source_text

    def correct_reading(self, result: PageResult, region: TextRegion, text: str) -> bool:
        """The person's reading *text* of *region* in place of the OCR's (the region editor's "Read as:", cleaned by
        `textclean.clean_reading`): `source_text` takes it, `ocr_reading` keeps what the OCR read, and wherever the
        same misreading is read at the same place this session it is read as *text* (`_take_corrections`: the page
        translated again, read again from the cache, its region moved, read behind the reader). The OCR's reading given
        back undoes it. A region the OCR read nothing in, or nothing it took for Japanese, is Japanese to translate now.
        Held in memory only, as every reading is: nothing is stored or logged, nothing translated (Ask again and Save do
        that). False when *text* is empty or the reading already is *text*."""
        text = clean_reading(text)
        if not text or text == region.source_text:
            return False
        misread = region.source_text if region.ocr_reading is None else region.ocr_reading
        unit = result.units[region.unit] if region.unit < len(result.units) else None
        if unit is not None:
            self._forget_correction(unit, unit.normalize(region.bbox))
        if text == misread:  # back to what the OCR read
            region.source_text, region.ocr_reading = misread, None
            region.size_mix = region.size_mix.on(misread) if region.size_mix is not None else None
            return True
        region.source_text, region.ocr_reading = text, misread
        region.size_mix = region.size_mix.on(text) if region.size_mix is not None else None
        region.ocr_confidence, region.ocr_split = 1.0, False  # (the person's reading is no unsure one)
        if region.status in ("ocr-empty", "not-japanese"):
            region.status = "untranslated"
        if unit is not None:
            self.corrected_readings.append(CorrectedReading(unit.fingerprint, unit.normalize(region.bbox), misread, text))
        return True

    def _forget_correction(self, unit: fp.PageUnit, nbox: tuple[float, float, float, float]) -> None:
        """The corrected readings held for the place *nbox* on *unit*'s page go (a new one takes their place)."""
        s = self.settings
        gone = [c for c in self.corrected_readings
                if fp.hamming(c.fingerprint, unit.fingerprint) <= s.fingerprint_max_distance
                and box_iou(c.box, nbox) >= s.match_min_iou]  # type: ignore[arg-type]
        for c in gone:
            self.corrected_readings.remove(c)

    def _take_corrections(self, unit: fp.PageUnit, regions: Sequence[TextRegion], keep_status: bool = False) -> None:
        """*regions* of *unit*, just read: one whose reading is a misreading a person corrected at the same place this
        session (`correct_reading`; the same page within ``fingerprint_max_distance`` bits, the box ``match_min_iou``)
        is read as they corrected it, a sure reading, and Japanese to translate (unless *keep_status*: a region read
        again for the editor, `read_source`). Nothing is stored."""
        if not self.corrected_readings or not regions:
            return
        s = self.settings
        held = [c for c in self.corrected_readings
                if fp.hamming(c.fingerprint, unit.fingerprint) <= s.fingerprint_max_distance]
        if not held:
            return
        for r in regions:
            if r.ocr_reading is not None or r.status in (ERASED, "repeated", "dropped") or r.tag == ERASE_ONLY:
                continue
            nbox = unit.normalize(r.bbox)
            hit = next((c for c in reversed(held) if c.misread == r.source_text
                        and box_iou(c.box, nbox) >= s.match_min_iou), None)  # type: ignore[arg-type]
            if hit is None:
                continue
            r.source_text, r.ocr_reading = hit.text, hit.misread
            r.size_mix = r.size_mix.on(hit.text) if r.size_mix is not None else None
            r.ocr_confidence, r.ocr_split = 1.0, False
            if not keep_status and r.status in ("ocr-empty", "not-japanese"):
                r.status = "untranslated"

    def set_reader_note(self, result: PageResult, region: TextRegion, note: str) -> bool:
        """Store *note* (a note for the reader; "" for none) with the region's cached translation."""
        note = clean_text(note, 120)
        if self.cache is None or region.unit >= len(result.units):
            return False
        unit = result.units[region.unit]
        page = self._page_for(unit)
        nbox = unit.normalize(region.bbox)
        best = max(page.bubbles, key=lambda b: box_iou(b.box, nbox), default=None)  # type: ignore[arg-type]
        if best is None or box_iou(best.box, nbox) < self.settings.match_min_iou:  # type: ignore[arg-type]
            return False
        best.note = note
        self._save_page(page.fingerprint, page.aspect, page.bubbles, page.incomplete)
        region.reader_note = note
        return True

    def drop_region(self, result: PageResult, region: TextRegion) -> bool:
        """Forget *region*: its bubble leaves the cached page and the spot is remembered as not text."""
        if region.unit >= len(result.units):
            return False
        unit = result.units[region.unit]
        nbox = unit.normalize(region.bbox)
        if self.annotations is not None:
            removed = self.annotations.remove_box(unit.fingerprint, unit.aspect, nbox)  # an "add" box of the reader's own
            if not removed and not region.kind.startswith("manual"):
                self.annotations.add_box(unit.fingerprint, unit.aspect, nbox, "ignore")
            self.save_annotations()
        if self.cache is not None:
            page = self._page_for(unit)
            keep = [b for b in page.bubbles if box_iou(b.box, nbox) < self.settings.match_min_iou]  # type: ignore[arg-type]
            if len(keep) != len(page.bubbles) or page.seq >= 0:
                self._save_page(page.fingerprint, page.aspect, keep, page.incomplete)
        region.status = "dropped"
        region.translated_text = ""
        result.regions = [r for r in result.regions if r is not region]
        self.rerender(result)
        return True

    def set_region_note(self, result: PageResult, region: TextRegion, speaker: str = "", kind: str = "",
                        continues: bool = False, note: str = "", subject: str | None = None) -> bool:
        """Record who says the region's text, what kind of text it is, whether it continues, and a remark, and the
        subject its line leaves out (*subject*, a key of `subjects.KEYS`, "" none; None: the region's own as it is,
        for a caller that does not set it). A region made "erase only" (`ERASE_ONLY`) is erased and nothing set
        (`_erase_only`); made something else again, it is lettered with its translation, or waits for one. No kind
        ("(not set)") leaves a sound effect the program found (the kind "sfx" no note of the reader's gave:
        `_sound_word`, `_apply_cached`) one, as it finds it again. The translation stays as it is: a subject chosen
        reaches the model when the line is asked (Ask again, the page translated again)."""
        if self.annotations is None or region.unit >= len(result.units):
            return False
        unit = result.units[region.unit]
        page = self.annotations.page(unit.fingerprint, unit.aspect)
        nbox = unit.normalize(region.bbox)
        before = page.note_at(nbox, self.settings.match_min_iou)
        found = region.tag == "sfx" and (before is None or before.kind != "sfx")
        subject = known_subject(region.subject if subject is None else subject)
        page.set_note(nbox, speaker, kind, continues, note, self.settings.match_min_iou, subject=subject)
        self.save_annotations()
        region.speaker, region.continues, region.remark = speaker.strip(), continues, note.strip()
        region.subject = subject
        region.tag = kind or ("sfx" if found else "")
        if kind == ERASE_ONLY:
            self._erase_only([region])
        elif region.status == ERASED:
            region.status = "translated" if region.translated_text else "untranslated"
        return True

    def set_region_style(self, result: PageResult, region: TextRegion, style: RegionStyle) -> bool:
        """Record how the reader formatted the region's lettering (*style*; an empty one: automatic again) with its
        other premises, and keep it on the region; the caller letters the page again. False without the book's
        premises (no name): nothing is recorded."""
        if self.annotations is None or region.unit >= len(result.units):
            return False
        unit = result.units[region.unit]
        page = self.annotations.page(unit.fingerprint, unit.aspect)
        nbox = unit.normalize(region.bbox)
        note = page.note_at(nbox, self.settings.match_min_iou)
        if (note.style if note is not None else RegionStyle()) != style:
            page.set_style(nbox, style, self.settings.match_min_iou)
            self.save_annotations()
        region.style = None if style.is_empty else style
        return True

    def set_reading_order(self, result: PageResult, ordered: list[TextRegion]) -> bool:
        """Remember the reading order the reader clicked (per page unit)."""
        if self.annotations is None or not ordered:
            return False
        by_unit: dict[int, list[TextRegion]] = {}
        for r in ordered:
            by_unit.setdefault(r.unit, []).append(r)
        for index, regions in by_unit.items():
            if index >= len(result.units):
                continue
            unit = result.units[index]
            page = self.annotations.page(unit.fingerprint, unit.aspect)
            page.order = [unit.normalize(r.bbox) for r in regions]
            for i, r in enumerate(regions):
                r.order_hint = i
        self.save_annotations()
        result.regions = apply_order_hints(result.regions)
        return True

    def set_page_skip(self, result: PageResult, skip: bool) -> bool:
        """Mark every page unit of this capture as skipped (nothing translated there) or not."""
        if self.annotations is None or not result.units:
            return False
        for unit in result.units:
            self.annotations.page(unit.fingerprint, unit.aspect).skip = skip
        self.save_annotations()
        return True

    def is_skipped(self, result: PageResult) -> bool:
        if self.annotations is None:
            return False
        s = self.settings
        pages = [self.annotations.lookup(u.fingerprint, u.aspect, s.fingerprint_max_distance) for u in result.units]
        return bool(pages) and all(p is not None and p.skip for p in pages)

    def forget_page(self, result: PageResult, keep_edited: bool = False) -> int:
        """Drop the cached translations of this capture's page units (the premises stay); returns how many pages.
        With *keep_edited* ("Translate again", unless the person asks for theirs to go too) a translation a person
        wrote (`CachedBubble.edited`) stays: its page keeps those alone, its place in the book and the mark that it
        lacks the rest (`CachedPage.incomplete`), so that the next reading translates only the others."""
        if self.cache is None:
            return 0
        gone = 0
        for unit in result.units:
            hit = self.cache.lookup(unit.fingerprint, unit.aspect, self.settings.fingerprint_max_distance, None)
            if hit is None:
                continue
            page = hit[0]
            mine = [copy.deepcopy(b) for b in page.bubbles if b.edited] if keep_edited else []
            if mine:
                self.cache.add(CachedPage(fingerprint=page.fingerprint, aspect=page.aspect, bubbles=mine, seq=page.seq,
                                          incomplete=True))
                gone += 1
            else:
                gone += self.cache.remove(page.fingerprint)
        if gone:
            self._save_store("cache", self.cache)
        self.reset_context()
        return gone

    def carry_over(self, result: PageResult, image: Image.Image, rows: Sequence[tuple[int, int]],
                   near: int = 3) -> tuple[int, int]:
        """(see-through mode) The page *result* read from a frame with a viewer's bars painted over
        (`ui.seethrough.reading_frame`: the bars' *rows*, frame pixels), on show again without them in *image*: its
        cached pages are carried over to the units *image* gives - the painted frame's units have fingerprints of
        their own, and on a dark ground boxes of their own (the painted rows are ground there) -, each bubble's box and
        outline taken from the painted unit's terms into the new unit's; the bubbles that reach the painted rows
        (within *near* px: cut by a bar) are left out and the page marked as lacking them (`CachedPage.incomplete`),
        so that its next reading reads and asks for those alone (`_complete_page`), and for a bubble the bars hid
        whole with them. The painted unit's own entry goes. Returns (pages carried over, bubbles left out)."""
        if self.cache is None or not result.units:
            return 0, 0
        new_units = self.units_of(np.asarray(image.convert("RGB")))
        distance = self.settings.fingerprint_max_distance
        carried = dropped = 0
        for old in result.units:
            hit = self.cache.lookup(old.fingerprint, old.aspect, distance, None)
            match = max(new_units, key=lambda u: box_iou(u.box, old.box), default=None)
            if hit is None or match is None or box_iou(match.box, old.box) < CARRY_IOU:
                continue
            page = hit[0]

            def moved(x: float, y: float) -> tuple[float, float]:  # (the old unit's terms into the new one's)
                fx = old.box[0] + x * max(1, old.width)
                fy = old.box[1] + y * max(1, old.height)
                return (fx - match.box[0]) / max(1, match.width), (fy - match.box[1]) / max(1, match.height)

            kept: list[CachedBubble] = []
            for b in page.bubbles:
                top = old.box[1] + b.box[1] * old.height
                bottom = old.box[1] + b.box[3] * old.height
                if any(top < end + near and bottom > start - near for start, end in rows):
                    dropped += 1
                    continue
                bubble = copy.deepcopy(b)
                bubble.box = (*moved(b.box[0], b.box[1]), *moved(b.box[2], b.box[3]))
                bubble.poly = [moved(x, y) for x, y in b.poly]
                kept.append(bubble)
            if fp.hamming(page.fingerprint, match.fingerprint) > CARRY_SAME_BITS:
                self.cache.remove(page.fingerprint)
            self.cache.add(CachedPage(fingerprint=match.fingerprint, aspect=match.aspect, bubbles=kept, seq=page.seq,
                                      incomplete=page.incomplete or len(kept) < len(page.bubbles)))
            carried += 1
        if carried:
            self._save_store("cache", self.cache)
        return carried, dropped

    def corrections_on(self, result: PageResult) -> int:
        """How many translations of this capture's page units a person wrote (`CachedBubble.edited`)."""
        if self.cache is None:
            return 0
        hits = [self.cache.lookup(u.fingerprint, u.aspect, self.settings.fingerprint_max_distance, None)
                for u in result.units]
        return sum(1 for hit in hits if hit is not None for b in hit[0].bubbles if b.edited)

    def pages_of(self, result: PageResult) -> list[CachedPage]:
        """Copies of the cached pages of this capture's units, for `restore_pages` once they are forgotten."""
        if self.cache is None:
            return []
        hits = [self.cache.lookup(u.fingerprint, u.aspect, self.settings.fingerprint_max_distance, None)
                for u in result.units]
        return [copy.deepcopy(hit[0]) for hit in hits if hit is not None]

    def page_lines(self, result: PageResult) -> list[RunLine]:
        """The lines of the page *result* as the cache holds them now, for the name check of the pages read one by one
        (`name_variants.PageLines`, `jobs.keep_page_names`): each translated region's Japanese, the text of the
        stored bubble it is drawn from and where that is (the cached page's fingerprint and the bubble's box, as
        `cache.TextEdit` finds it); a real translation only. A
        region drawn from the cache alone has no Japanese (the cache never holds it) and gives none. In memory only,
        never written nor logged; the worker's, as the cache is."""
        if self.cache is None or not result.units:
            return []
        distance, iou = self.settings.fingerprint_max_distance, self.settings.match_min_iou
        out: list[RunLine] = []
        for unit in result.units:
            mine = [r for r in result.regions if r.unit == unit.index and r.status == "translated"
                    and (r.source_text or "").strip()]
            hit = self.cache.lookup(unit.fingerprint, unit.aspect, distance, None) if mine else None
            if hit is None:
                continue
            page = hit[0]
            for r in mine:
                nbox = unit.normalize(r.bbox)
                text = (r.translated_text or "").strip()
                best = max(page.bubbles, default=None,
                           key=lambda b: (box_iou(b.box, nbox), (b.text or "").strip() == text))  # type: ignore[arg-type]
                if best is None or box_iou(best.box, nbox) < iou:  # type: ignore[arg-type]
                    continue
                stored = best.text or ""  # (as stored: what a TextEdit finds there)
                if stored.strip() and self.real_translation(r.source_text, stored.strip()):
                    out.append(RunLine(r.source_text, stored, (page.fingerprint, tuple(best.box))))
        return out

    def stored_text(self) -> Callable[[Any], str | None]:
        """What the cache holds now at the place of a line (`name_variants.PageLines.retext`): the text of the bubble at
        its box on the page of its fingerprint, as `BookCache.put_texts` finds it; None when there is none."""
        pages = {page.fingerprint: page for page in self.cache.pages} if self.cache is not None else {}

        def text_at(where: Any) -> str | None:
            page = pages.get(where[0])
            if page is None:
                return None
            for bubble in page.bubbles:
                if all(abs(a - b) <= SAME_BOX for a, b in zip(bubble.box, where[1])):
                    return bubble.text
            return None

        return text_at

    def restore_pages(self, pages: Sequence[CachedPage]) -> None:
        """Put back pages `forget_page` took away (`pages_of`), but for one that has an entry again meanwhile: "Translate
        again" that came to nothing. The translations are the reader's until new ones take their place. An entry that
        holds only what `forget_page` kept of it (the person's translations, marked as lacking the rest) is no new
        one: the page is put back whole."""
        cache = self.cache
        if cache is None:
            return

        def left_alone(page: CachedPage) -> bool:
            hit = cache.lookup(page.fingerprint, page.aspect, self.settings.fingerprint_max_distance, None)
            if hit is None:
                return True
            now = hit[0]
            return now.incomplete and all(any(b.text == h.text and list(b.box) == list(h.box)
                                              for h in page.bubbles if h.edited) for b in now.bubbles)

        back = [p for p in pages if left_alone(p)]
        for page in back:
            self.cache.put_back(page)
        if back:
            self._save_store("cache", self.cache)

    def add_region(self, result: PageResult, box: Box) -> bool:
        """Remember *box* (capture coordinates) as text on its page (`unit_for`: below a page unit cut short, it is
        that unit's); the next processing reads and translates it."""
        if self.annotations is None or not result.units:
            return False
        unit = unit_for(result.units, box)
        if unit is None:
            return False
        self.annotations.add_box(unit.fingerprint, unit.aspect, unit.normalize(box), "add")
        with self._owed_lock:  # (its erase is one the person waits for: `_erase_one`)
            now = time.monotonic()
            self._framed = [f for f in self._framed if now - f[1] < self.FRAMED_HELD_S][-7:] + [(tuple(box), now)]
        return self._save_store("annotations", self.annotations)

    FRAMED_HELD_S = 300.0  # s: a rectangle just drawn whose page was not read again within it is no longer waited for

    def _framed_now(self, r: TextRegion) -> bool:
        """Whether *r* is a rectangle the person just drew (`add_region`), whose erase they wait for: taken from those
        once (a box that matches it, `match_min_iou`), and those older than `FRAMED_HELD_S` let go of."""
        framed = getattr(self, "_framed", None)
        if not framed or r.kind not in MANUAL_KINDS:
            return False
        with self._owed_lock:
            now = time.monotonic()
            held = [f for f in self._framed if now - f[1] < self.FRAMED_HELD_S]
            hit = next((f for f in held if box_iou(f[0], r.bbox) >= self.settings.match_min_iou), None)
            self._framed = [f for f in held if f is not hit]
        return hit is not None

    def move_region(self, result: PageResult, region: TextRegion, box: Box, progress: ProgressFn | None = None) -> bool:
        """Translator mode: *region* resized or moved to *box* (capture coordinates). It becomes a rectangle of the
        reader's, as `add_region` makes, and keeps its premises (speaker, kind, remark, place in the reading order)
        and its translation. Where the box now takes in more of the page it is read again, and translated again
        when the reading changed. False without the book's premises (no name) or for a box too small."""
        if self.annotations is None or region.unit >= len(result.units):
            return False
        s = self.settings
        report = progress or (lambda _msg: None)
        rgb = np.asarray(result.original)
        h, w = rgb.shape[:2]
        box = (max(0, int(box[0])), max(0, int(box[1])), min(w, int(box[2])), min(h, int(box[3])))
        if box[2] - box[0] < 6 or box[3] - box[1] < 6:
            return False
        old_unit = result.units[region.unit]
        unit = unit_for(result.units, box) or old_unit
        old_box, old_nbox, nbox = region.bbox, old_unit.normalize(region.bbox), unit.normalize(box)
        ann = self.annotations
        old_page = ann.page(old_unit.fingerprint, old_unit.aspect)
        if region.kind.startswith("manual"):  # the reader's own rectangle moves
            best = max(range(len(old_page.add)), key=lambda i: box_iou(old_page.add[i], old_nbox), default=None)  # type: ignore[arg-type]
            if best is not None and box_iou(old_page.add[best], old_nbox) >= 0.3:  # type: ignore[arg-type]
                del old_page.add[best]
        else:  # the detection is not looked for there again
            ann.add_box(old_unit.fingerprint, old_unit.aspect, old_unit.normalize(region.text_box), "ignore")
        new_page = ann.add_box(unit.fingerprint, unit.aspect, nbox, "add")
        note = old_page.note_at(old_nbox, s.match_min_iou)
        if note is not None:
            old_page.notes.remove(note)
            new_page.set_note(nbox, note.speaker, note.kind, note.continues, note.note, s.match_min_iou, note.style,
                              subject=note.subject)
        if old_page.order:
            best = max(range(len(old_page.order)), key=lambda i: box_iou(old_page.order[i], old_nbox))  # type: ignore[arg-type]
            if box_iou(old_page.order[best], old_nbox) >= s.match_min_iou:  # type: ignore[arg-type]
                if new_page is old_page:
                    old_page.order[best] = nbox
                else:
                    del old_page.order[best]
        self.save_annotations()

        kept = (region.source_text, region.translated_text, region.status, list(region.flags), region.ocr_confidence)
        misread = region.ocr_reading  # (a reading the person corrected: the OCR's reading of it again is no change)
        translated = region.status == "translated" and bool(region.translated_text)
        fresh = manual_region(rgb, box, s.dark_threshold)
        region.x0, region.y0, region.x1, region.y1 = box
        region.mask, region.text_box, region.kind = fresh.mask, fresh.text_box, fresh.kind
        region.core_box = region.letter_box = region.beyond_box = region.before_beyond = region.after = None
        region.from_model, region.tier, region.joined = False, 0, False
        region.pieces = region.edge_pieces = 0
        region.glyph = 0.0
        _place(region, unit, self.page_scale(rgb))
        region.angle, region.tilt, region.char_quads = 0.0, None, []
        self._measure_slants(rgb, [region])  # (its lettering's slant in its new box)
        grew = box[0] < old_box[0] or box[1] < old_box[1] or box[2] > old_box[2] or box[3] > old_box[3]
        if self.ocr is not None and (grew or not translated):
            self._ocr_regions(rgb, [region], report)
            region.ocr_reading = None
            if misread is not None and region.source_text == misread:  # the same misreading: read as corrected
                region.source_text, region.ocr_reading, region.ocr_confidence = kept[0], misread, 1.0
                if region.status in ("ocr-empty", "not-japanese"):
                    region.status = "untranslated"
            if translated and (region.status != "untranslated" or region.source_text == kept[0]):
                # nothing new came in: the translation stays
                region.source_text, region.translated_text, region.status, region.flags, region.ocr_confidence = kept
                region.ocr_reading = misread
            elif region.status == "untranslated":
                region.translated_text = ""
                err = self._translate_regions([region], report)
                if err:
                    result.error = err
        if misread is not None:
            self._forget_correction(old_unit, old_nbox)
        if region.ocr_reading is not None:  # the person's reading goes with the region to its new place
            self.corrected_readings.append(CorrectedReading(unit.fingerprint, nbox, region.ocr_reading,
                                                            region.source_text))

        if self.cache is not None:
            page = self._page_for(old_unit)
            rest = [b for b in page.bubbles if box_iou(b.box, old_nbox) < s.match_min_iou]  # type: ignore[arg-type]
            # a translation the person wrote that the region keeps stays theirs (`CachedBubble.edited`)
            edited = region.translated_text == kept[1] and any(
                b.edited and b.text == kept[1] for b in page.bubbles if not any(b is r for r in rest))
            if len(rest) != len(page.bubbles):
                self._save_page(page.fingerprint, page.aspect, rest, page.incomplete)
            if region.status == "translated" and region.translated_text:
                page = self._page_for(unit)
                poly = [unit.normalize((int(x) + box[0], int(y) + box[1], int(x) + box[0], int(y) + box[1]))[:2]
                        for x, y in mask_polygon(region.mask)]
                bubbles = [b for b in page.bubbles if box_iou(b.box, nbox) < s.match_min_iou]  # type: ignore[arg-type]
                bubbles.append(CachedBubble(box=nbox, text=region.translated_text, poly=poly, flags=list(region.flags),
                                            note=region.reader_note, angle=region.angle, edited=edited,
                                            large=locate_large.checked(region.translated_text, region.large),
                                            sfx=region.tag == "sfx", kept=region.kept, hand=region.hand))
                self._save_page(page.fingerprint, page.aspect, bubbles, page.incomplete)
                region.from_cache = True
        with artwork.editing(region):  # (the person waits for its erase: at its own size, at once, `asked_in_editor`)
            self.rerender(result)
        return True

    def _ocr_regions(self, rgb: np.ndarray, regions: list[TextRegion], report: ProgressFn,
                     fill: PageFill | None = None, cancel: threading.Event | None = None,
                     read: Sequence[TextRegion] = (), unit_box: Box | None = None,
                     stream: LineStream | None = None) -> list[TextRegion]:
        """Read *regions*. Where the layout model found some, those first and together (one that repeats another of
        them read as text before it is left out; one that holds the classical region of its bubble, `TextRegion.spare`
        from `_one_region_each`, has it read in its own turn when it reads as no text itself, and takes its reading
        when that is text: one region for the bubble either way, the other left out as repeating it); then the
        classical ones, each read only if it does not repeat what
        was read as text so far (or *read*, regions read before), all judged on the page's usual size - each as soon
        as it is read, the size taken only when a gate needs it (`JUDGE_AT_READ`, `_UsualLater`: the same size, the
        same fates as reading all the regions first). The model's
        regions then take their classical shape, and of two that took the same one only the first stays. Lettering set
        across that was read in pieces, or within a region that holds more, is read again a paragraph a region
        (`_prose`). What was left out leaves *regions* and is returned (each with the region it repeats in
        ``repeats``). A region the reader made "erase only" is read too (its reading shapes its erase) and then takes
        the status `ERASED`. *stream* (`streaming.LineStream`) is told each region judged and the end of the reading:
        the lines known go to the translator meanwhile. Each region's slant is measured as its turn comes
        (`SLANTS_AS_READ`; a region the usual size samples first is measured then, `_UsualLater.sample`), or all of
        them first: the same slants either way, for each is measured from its own pixels alone."""
        one_by_one = SLANTS_AS_READ and JUDGE_AT_READ and self.ocr is not None
        measure: Callable[[TextRegion], None] = ((lambda r: self._measure_slants(rgb, [r])) if one_by_one
                                                 else (lambda _r: None))
        # (the regions as detected, each model region's spare after it: the usual size samples them all, a short line
        # may lie on any of them - the same size and fates as before a bubble's two regions were one)
        whole = [q for r in regions for q in (r, r.spare) if q is not None]
        if not one_by_one:
            self._measure_slants(rgb, whole)
        if stream is not None:
            stream.rgb = rgb  # (the order its lines will have once the unit is read: `streaming.ORDER_AS_READ`)
        judged: Callable[[TextRegion], None] = stream.judged if stream is not None else (lambda _r: None)
        usual: float | _UsualLater
        if self.ocr is None:
            usual = 0.0
        elif JUDGE_AT_READ:  # (from all its regions, each judged as soon as it is read: `_UsualLater`)
            usual = _UsualLater(self, rgb, whole, cancel)
        else:
            usual = self._usual(rgb, whole, cancel)  # (from all its regions, read first)
        if stream is not None:
            stream.usual = usual  # (as far as known: the reach of lettering set across, `streaming.HOLD_FOR_PROSE`)
        first = [r for r in regions if r.from_model]
        later = [r for r in regions if not r.from_model]  # (as listed now: a model region may take a classical reading)
        among = [*whole, *read]  # (what a short line may lie on: `_on_lettering`)
        if not first:
            if JUDGE_AT_READ:
                for i, r in enumerate(regions):
                    measure(r)
                    self._read_regions(rgb, [r], report, fill, cancel, done=i, total=len(regions), usual=usual,
                                       among=among)
                    judged(r)
            else:
                self._read_regions(rgb, regions, report, fill, cancel, usual=usual, among=among)
            if stream is not None:
                stream.read_done()
            usual = _taken(usual)
            left = self._prose(rgb, regions, usual, report, fill, cancel, among, read)
            self._titles(regions, usual, fill, unit_box or (0, 0, rgb.shape[1], rgb.shape[0]))
            self._colour_kept(rgb, regions, unit_box or (0, 0, rgb.shape[1], rgb.shape[0]))
            self._big_unsure(rgb, regions, usual, fill, unit_box or (0, 0, rgb.shape[1], rgb.shape[0]))
            self._display_kept(rgb, regions, usual, unit_box or (0, 0, rgb.shape[1], rgb.shape[0]))
            self._erase_only(regions, fill)
            self._take_dashes(rgb, regions)
            return left
        total = len(regions)
        got = list(read)
        repeated: list[TextRegion] = []

        def twin_of(r: TextRegion) -> None:
            """The model's boxes of one lettering (two texts, a bubble and its text): the first read stays. Decided on
            *r* and the regions before it alone, as read: the same whenever it is asked."""
            if r.status != "untranslated" or not r.source_text:
                return
            same = next((q for q in got if q.from_model and _same_lettering(q, r)), None)
            if same is not None:
                r.status, r.repeats = "repeated", same
                repeated.append(r)
                if fill is not None:
                    fill.read(r)
                return
            got.append(r)

        def spare_of(r: TextRegion, i: int) -> bool:
            """The other region of *r*'s bubble (`TextRegion.spare`: the classical one, `_one_region_each`) once *r*
            is read: left out as repeating *r* when *r* reads as text, or as repeating what was read as text before
            when that covers it (`cover_of`, as at its turn among the classical regions it was); read otherwise, in
            *r*'s turn (*i*), and when it reads as text *r* takes its reading and its shape - the classical region in
            *r*'s place, on the page, in the lines sent and in what the window was told -, else it is left out as
            repeating *r*. Whether *r* took it."""
            spare, r.spare = r.spare, None
            if spare is None:
                return False
            cover = r if r.status == "untranslated" and r.source_text else cover_of(spare, got)
            if cover is None:
                analysis.count("regions.spare_read")
                spare.order, spare.unit, spare.scale, spare.panel = r.order, r.unit, r.scale, r.panel
                measure(spare)
                self._read_regions(rgb, [spare], report, None, cancel, done=i, total=total, usual=usual, among=among)
                if spare.status == "untranslated" and spare.source_text:
                    analysis.count("regions.spare_took")
                    for k, q in enumerate(among):  # (what a short line may lie on stays as it was read: both)
                        if q is r:
                            among[k] = copy.copy(r)
                            break
                    trace = r.trace
                    vars(r).update(vars(spare))
                    if isinstance(trace, dict) and "one_region" in trace.get("acted", ()):  # (still told on the case)
                        r.trace = r.trace if r.trace is not None else {}
                        if isinstance(r.trace, dict):
                            r.trace.setdefault("acted", set()).add("one_region")
                    return True
                cover = r
            spare.status, spare.repeats = "repeated", cover
            repeated.append(spare)
            return False

        def model_read(r: TextRegion, i: int, held: bool) -> None:
            """The layout model's region *r* read (the *i*th of them): its spare's fate decided where it was *held*
            (the window told of *r* once that is known: its reading may be its spare's), then whether *r* repeats
            another of them (`twin_of`) - a spare left out as repeating *r* then repeats what *r* repeats."""
            if held:
                took = spare_of(r, i)
                if fill is not None:
                    fill.read(r)
                if took:  # (the classical region's reading, as at its turn among them)
                    if r.status == "untranslated" and r.source_text:
                        got.append(r)
                    return
            twin_of(r)
            if r.status == "repeated":
                for gone in repeated:
                    if gone.repeats is r:
                        gone.repeats = r.repeats

        if JUDGE_AT_READ:
            for i, r in enumerate(first):
                measure(r)
                held = r.spare is not None
                self._read_regions(rgb, [r], report, None if held else fill, cancel, done=i, total=total, usual=usual,
                                   among=among)
                model_read(r, i, held)
                judged(r)
        else:
            spared = {id(r) for r in first if r.spare is not None}
            self._read_regions(rgb, first, report, None if spared else fill, cancel, total=total, usual=usual,
                               among=among)
            for i, r in enumerate(first):
                if spared and id(r) not in spared and fill is not None:
                    fill.read(r)
                model_read(r, i, id(r) in spared)

        def repeats(r: TextRegion) -> bool:
            r.repeats = cover_of(r, got)
            if r.repeats is None:
                return False
            r.status = "repeated"
            repeated.append(r)
            if fill is not None:
                fill.read(r)
            return True

        for i, r in enumerate(later):
            measure(r)
            if repeats(r):
                judged(r)
                continue
            self._read_regions(rgb, [r], report, fill, cancel, done=len(first) + i, total=total, usual=usual,
                               among=among)
            if r.status == "untranslated" and r.source_text:
                got.append(r)
            judged(r)
        if stream is not None:
            stream.read_done()
        usual = _taken(usual)  # (all read: before the shapes change, as `_usual` took it before any reading)
        for r in first:
            take_shape(r)
        lettered: list[TextRegion] = []
        for r in regions:  # two regions lettering one place: the first stays, and a shaped one before a plain box
            if r.status != "untranslated" or not r.source_text:
                continue
            twin = next((q for q in lettered if _same_lettering(q, r)), None)
            if twin is not None and _plain(twin) and not _plain(r):
                lettered[lettered.index(twin)] = r
                r, twin = twin, r
            if twin is not None:
                r.status, r.repeats = "repeated", twin
                repeated.append(r)
                continue
            lettered.append(r)
        regions[:] = [r for r in regions if r.status != "repeated"]
        repeated.extend(self._prose(rgb, regions, usual, report, fill, cancel, among, read))
        for r in printed_lines(regions):
            r.status = "print"
            if fill is not None:
                fill.read(r)
        self._titles(regions, usual, fill, unit_box or (0, 0, rgb.shape[1], rgb.shape[0]))
        self._colour_kept(rgb, regions, unit_box or (0, 0, rgb.shape[1], rgb.shape[0]))
        self._big_unsure(rgb, regions, usual, fill, unit_box or (0, 0, rgb.shape[1], rgb.shape[0]))
        self._display_kept(rgb, regions, usual, unit_box or (0, 0, rgb.shape[1], rgb.shape[0]))
        self._erase_only(regions, fill)
        self._take_dashes(rgb, regions)  # (the shapes taken: a model region's lettering box is its classical one's)
        return repeated

    def _read_beside(self, rgb: np.ndarray, plans: Sequence[tuple[fp.PageUnit, list[TextRegion], CachedPage | None]],
                     n: int, fill: PageFill | None, cancel: threading.Event | None) -> ReadBeside | None:
        """The unit after the *n*th of *plans* (read, about to be translated) read beside while it is translated
        (`ReadBeside`): in the window's page job (`page_on_show`) with a cancel, `SPREAD_READ` and the OCR, when the
        *n*th has a line to translate and the next is to be read afresh. None otherwise: it is read in its turn."""
        if not (SPREAD_READ and getattr(_ON_SHOW, "window", False) and cancel is not None and self.ocr is not None
                and n + 1 < len(plans)):
            return None
        unit, regions, page = plans[n + 1]
        if page is not None or not regions or not any(r.status == "untranslated" and r.source_text
                                                       for r in plans[n][1]):
            return None
        return ReadBeside(self, rgb, n + 1, unit, regions, fill, cancel).start()

    def _line_stream(self, unit: fp.PageUnit, regions: Sequence[TextRegion], fill: PageFill | None,
                     cancel: threading.Event | None, on_slow: SlowFn | None, translate: bool,
                     reuse: bool | None) -> LineStream | None:
        """The stream that sends the lines of *unit* (its *regions*, about to be read in their turn) to the translator
        as they are read (`streaming.LineStream`): in the window's page job (`page_on_show`) with a cancel and the
        page's fill, `streaming.STREAM_LINES`, the OCR and a translator that hands its lines over one by one and asks
        a page's runs one by one (``page_session``: PLaMo). None otherwise: the lines are asked once the unit is
        read."""
        t = self.translator
        if not (streaming.STREAM_LINES and translate and fill is not None and cancel is not None and regions
                and getattr(_ON_SHOW, "window", False) and self.ocr is not None and t is not None
                and hasattr(t, "page_session") and takes_items(t) and grows_context(t)):
            return None
        work: PageWork | None = getattr(_ON_SHOW, "work", None)
        stream = LineStream(self, unit, regions, fill, cancel, on_slow, reuse, work.gate if work is not None else None)
        fill.early_begin()
        return stream

    def _close_stream(self, stream: LineStream) -> None:
        """*stream* ended (`LineStream.close`), its counts kept in `stream_log`; a failure here is the stream's alone."""
        try:
            self.stream_log.append(stream.close())
        except Exception:  # noqa: BLE001 - the counts only: the page goes on
            logging.getLogger(__name__).exception("a line stream did not close")

    @staticmethod
    def _erase_only(regions: Sequence[TextRegion], fill: PageFill | None = None) -> None:
        """The regions the reader made "erase only" (their kind `ERASE_ONLY`, from the book's annotations) take the
        status `ERASED`, whatever their reading said: the render erases their lettering and sets nothing (`erases`),
        and they are never translated (only "untranslated" regions are), flagged, or counted as untranslated."""
        for r in regions:
            if r.tag == ERASE_ONLY and r.status not in ("dropped", "repeated"):
                r.status, r.flags = ERASED, []
                if fill is not None:
                    fill.read(r)

    @staticmethod
    @analysis.timed("line_dashes")
    def _take_dashes(rgb: np.ndarray, regions: Sequence[TextRegion]) -> None:
        """The long dashes that open or close a line of the lettering of *regions* past its box
        (`detect.dashes.line_dashes`: ――それなら, a column whose box the layout model drew round its characters alone)
        taken into the region's lettering box (`TextRegion.letter_box`, the box of the lettering that is erased; the
        strokes as found kept in `TextRegion.dashes`) and, where its reading gave its characters' boxes, among them
        (`char_boxes`), each `DASH_GROW` round: the erase takes such a dash with its white ring as it takes the glyphs
        (`artwork.box_of`, `art_mask`; the plain box's paper erase, `_paper_erase`, past the region's box too; the
        fills that paint the pieces of the hole holding the reading's characters, `artwork._lettering_pieces`).
        Before, the line was erased and lettered over and the dash stood among the translation, a dark stroke in a
        white ring (or a darker patch where the inpainting saw it). The inpainting's hole takes it whatever
        its ring (`artwork._dashes_in`: lettering on the reading's word). For the regions whose
        lettering is erased - read as text, translated (a page from the cache), "erase only" - but a
        reader's own rectangle (its box is the reader's), a sound word (hand lettering: no set dash) and one kept as
        drawn; each judged at its glyph (`_glyph_of`; a model region from the cache, whose reading is not kept, at the
        size its box's ink gives, `detect.dashes.glyph_in`). A region whose box took its dashes finds none again.
        `LINE_DASHES` off: none taken. Acted ``line_dash``, counted ``line_dash.found``."""
        if not LINE_DASHES:
            return
        gray: np.ndarray | None = None
        h, w = rgb.shape[:2]
        for r in regions:
            erased = r.status in ("translated", ERASED) or (r.status == "untranslated" and bool(r.source_text))
            if not erased or r.kind.startswith("manual") or r.tag == "sfx" or r.kept:
                continue
            if gray is None:
                gray = cv2.cvtColor(np.ascontiguousarray(rgb[..., :3]), cv2.COLOR_RGB2GRAY)
            box = artwork.box_of(rgb, r)
            dark = is_dark(r)
            glyph = _glyph_of(r) or glyph_in(gray, box, dark)
            found = line_dashes(gray, box, glyph, dark)
            if not found:
                continue
            g = max(3, int(round(DASH_GROW * glyph)))
            grown = [(max(0, x0 - g), max(0, y0 - g), min(w, x1 + g), min(h, y1 + g)) for x0, y0, x1, y1 in found]
            lb = r.letter_box or r.text_box
            for b in grown:
                lb = (min(lb[0], b[0]), min(lb[1], b[1]), max(lb[2], b[2]), max(lb[3], b[3]))
            r.letter_box = lb
            r.dashes = [*r.dashes, *found]
            if r.char_boxes and not r.char_quads:
                r.char_boxes = [*r.char_boxes, *grown]
            analysis.acted(r, "line_dash")
            analysis.count("line_dash.found", len(found))

    def _order_read(self, rgb: np.ndarray, unit_box: Box, regions: list[TextRegion]) -> None:
        """*regions* of the page unit *unit_box* put in reading order again once they are read, in place: the regions
        read as text (or translated: a cached page's) ordered among themselves (`order_on_page`: the panels found with
        only their lettering as what may sit on a gutter, the rows made of them alone), the others after them as they
        were; the reader's order first (`apply_order_hints`). Ordered before the reading, every candidate counted (the
        layout model's boxes, the classical regions of the same bubbles, a drawing read as nothing): a tall one that
        is no text joined two rows into one. A fresh page, a page from the cache and a marked page completed
        (`_complete_page`) are ordered alike."""
        text = [r for r in regions if (r.status == "untranslated" and r.source_text) or r.status == "translated"]
        if not text and not any(r.order_hint >= 0 for r in regions):
            return
        chosen = {id(r) for r in text}
        ordered = apply_order_hints(order_on_page(rgb, unit_box, text, self.rtl)
                                    + [r for r in regions if id(r) not in chosen])
        regions[:] = ordered
        for i, r in enumerate(regions):
            r.order = i

    def _titles(self, regions: list[TextRegion], usual: float, fill: PageFill | None,
                unit_box: Box = (0, 0, 0, 0)) -> None:
        """The regions read as text of a page unit (*unit_box*) that holds only its titles (`title_unit`) become print;
        their size is held to the book's usual one so far (the page's own, on a title page, is the title's). A chapter's
        label among them (`headings.heading`: 第3話 above a chapter's title) counts for the unit as ever, and stays to
        translate."""
        read = [r for r in regions if r.status == "untranslated" and r.source_text and not r.kind.startswith("manual")]
        sizes = self._sizes_seen()
        book = float(np.median(sizes)) if sizes else usual
        if title_unit(read, min(usual, book), unit_box[3] - unit_box[1]):
            for r in read:
                if heading(r.source_text):
                    continue
                r.status = "print"
                if fill is not None:
                    fill.read(r)

    def _big_unsure(self, rgb: np.ndarray, regions: list[TextRegion], usual: float, fill: PageFill | None,
                    unit_box: Box) -> None:
        """Loose lettering (`loose`) read with a confidence under `review.OCR_UNSURE` whose largest character is
        `BIG_UNSURE` times the body lettering's size or more (the least of the page's usual size, the book's so far
        and `BODY_SHARE` of the unit's height), on a picture in colour (`artwork.on_colour_picture`), is left as
        drawn ("low-confidence"): a cover's or a colour page's large lettering read so unsure is mostly the picture
        read as lettering, and erasing it on the drawing took the most time a page spent (LaMa's windows the size
        of the lettering) and could destroy the drawing (S2); left as drawn it is S3 at the most. Read with
        confidence, or on paper, it stays to translate."""
        read = [r for r in regions if r.status == "untranslated" and r.source_text and not r.kind.startswith("manual")
                and float(r.ocr_confidence) < OCR_UNSURE and r.char_size > 0 and loose(r) and not r.kept]
        if not read:
            return
        least = big_size(self._sizes_seen(), usual, unit_box)
        if least <= 0:
            return
        for r in read:
            if r.char_size >= least and artwork.on_colour_picture(rgb, r):
                r.status = "low-confidence"
                analysis.acted(r, "big_unsure")
                if fill is not None:
                    fill.read(r)

    def _display_kept(self, rgb: np.ndarray, regions: list[TextRegion], usual: float, unit_box: Box) -> None:
        """Display lettering on a picture in colour - a cover's title, a colour page's large lettering - read with
        confidence (what is read unsure is left as drawn, `_big_unsure`) stays as drawn, its translation set on a plate
        beside it (``kept`` "display", `render.plate`): loose lettering (`loose`) with no kind of the reader's whose
        largest character is large (`big_size`) on a picture in colour (`artwork.on_colour_picture`). Erased, the
        inpainting of a hole the size of such lettering on a picture left a smear (and past the page's budget OpenCV's
        fill a worse one), the paper fill left saturated strokes it did not take for ink, and the translation set over
        what was left, white and outlined, read as neither (S2); kept, the picture stays whole and the translation
        reads on its plate (S4 at the most: a plate over the picture)."""
        read = [r for r in regions if r.status == "untranslated" and r.source_text and not r.kind.startswith("manual")
                and not r.tag and r.char_size > 0 and loose(r) and not r.kept]
        if not read:
            return
        least = big_size(self._sizes_seen(), usual, unit_box)
        if least <= 0:
            return
        for r in read:
            if r.char_size >= least and artwork.on_colour_picture(rgb, r):
                r.kept = "display"
                analysis.acted(r, "display_kept")

    def _colour_kept(self, rgb: np.ndarray, regions: Sequence[TextRegion], unit_box: Box,
                     status: str = "untranslated") -> None:
        """On a page in colour (*unit_box* of *rgb*, `artwork.colour_page`: a cover, a colour page of a black-and-white
        book) every region learns where its plate may go (`TextRegion.beside`: the page, the other regions' boxes), and
        its lettering on the art (`_on_the_art`: lettering set on the page whose ground round it is not flat, or a
        model's bubble with no shape and no paper closed round its lettering) read as text (*status*: "untranslated"
        as a page is read, "translated" on a page from the cache with nothing kept) stays as drawn, its translation on
        a plate beside it (``kept`` "colour", `render.plate.place_beside`): whatever its size and however sure its
        reading (one read unsure is no longer left as drawn untranslated by `_big_unsure`: the picture is untouched,
        and a plate read wrong costs little). Lettering in a bubble or a closed box, a region the reader drew or gave a
        kind of their own (but a sound word's), and one made "erase only" are as before (`COLOUR_KEPT`)."""
        if not COLOUR_KEPT or not regions or not artwork.colour_page(rgb, unit_box):
            return
        page = tuple(int(v) for v in unit_box)
        for r in regions:
            r.beside = (page, _beside_boxes(r, regions, page))  # type: ignore[assignment]
        for r in regions:
            if (r.status == status and (r.source_text or r.translated_text) and not r.kept
                    and not r.kind.startswith("manual") and r.tag in ("", "sfx") and _on_the_art(rgb, r)):
                r.kept = "colour"
                analysis.acted(r, "colour_kept")

    # Lettering set across (`detect.prose`): looked for round every region read with `WORDS_CARRY` kana and kanji or
    # more, in the ink of its box grown by PROSE_GROW glyphs (its reading's largest character), the area grown again as
    # far as a paragraph found in it goes (PROSE_ROUNDS times at most); a paragraph counts when it lies on that
    # region's text box (PROSE_ON of the smaller of the two). The regions with PROSE_PIECE of their text box in it are
    # its pieces; those whose text box holds PROSE_HOLDS of it hold it.
    PROSE_GROW = 3.0
    PROSE_ROUNDS = 3
    PROSE_EDGE = 2.0  # glyphs: a paragraph this near the edge of the area may go on past it
    PROSE_ON = 0.3
    PROSE_PIECE = 0.6
    PROSE_HOLDS = 0.9
    PROSE_SAME = 0.6  # a region read as text whose text box and the paragraph's box overlap this much (IoU) is it
    PROSE_ALIKE = 0.5  # two paragraphs found round two regions that share this much of the smaller are one
    PROSE_PAD = 0.4  # glyphs round a paragraph's lettering: its region (where it is erased and lettered)
    PROSE_LIST = 2  # a block that reads this many chapter labels or more is a contents list, read row by row, and
    #                 its rows are regions when this many of them or more read as headings
    PROSE_PAGE = 2  # paragraphs of prose (two lines or more) read on one ground: a page of prose, looked at beside them
    PROSE_BESIDE = 8.0  # glyphs over and under them (`_prose_beside`)
    PROSE_SCALES = 1.35  # the page's usual size this many times off a region's reading's is looked at too
    PROSE_HEADING = 1.6  # ... and beside a page's paragraphs, this many times their size too (`_prose_beside`)
    PROSE_LONG = 20  # characters: a reading this long not taken as text is looked round (`_prose_anchor`)

    @staticmethod
    def _prose_live(r: TextRegion) -> bool:
        """Whether `_prose` may change region *r*: not left out already, not the reader's own, not "erase only"."""
        return r.status not in ("dropped", "repeated") and not r.kind.startswith("manual") and r.tag != ERASE_ONLY

    @classmethod
    def prose_anchor(cls, r: TextRegion) -> bool:
        """Whether `_prose` looks round region *r* for lettering set across - one of its anchors: a region it may change
        (`_prose_live`) read with `WORDS_CARRY` kana and kanji or more, as no sound word and no empty or failed reading,
        round which lines set across may lie (`_prose_anchor`). The line stream asks it too (`prose_reach`)."""
        return (cls._prose_live(r) and bool(r.source_text) and r.status not in ("sfx", "ocr-empty", "ocr-unavailable")
                and len(_WORDS_RE.findall(r.source_text)) >= WORDS_CARRY and cls._prose_anchor(r))

    @classmethod
    def prose_reach(cls, a: TextRegion, usual: float = 0.0) -> Box | None:
        """Where `_prose` may leave a region read as text out round its anchor *a* (`prose_anchor`): *a*'s box grown
        by `PROSE_GROW` glyphs `PROSE_ROUNDS` times, as far as `_paragraphs_round` looks round it, the glyph the
        largest of the sizes it looks at there (`_prose_scales`; *usual*: the page's usual size). None for an anchor
        that is a column in a closed bubble or box (neither `loose` nor running across, `_across`), an anchor for its
        digits, Latin letters or a chapter's label alone ("OK", "10年" in a bubble): `_prose` leaves nothing read as
        text out round it (`prose_may_take`; on the sample pages it found nothing there to take), so that such a line
        and the lines round it leave as early as any."""
        if not (loose(a) or _across(a.text_box)):
            return None
        grow = cls.PROSE_GROW * cls.PROSE_ROUNDS * max(cls._prose_scales(a, usual))
        return (int(a.x0 - grow), int(a.y0 - grow), int(a.x1 + grow), int(a.y1 + grow))

    @staticmethod
    def prose_may_take(r: TextRegion, reaches: Sequence[Box]) -> bool:
        """Whether `_prose` may leave region *r* out at the reading's end, its anchors' reaches being *reaches*
        (`prose_reach`): a region not read as text, wherever it lies; one read as text where its text box meets a
        reach, but for a column in a bubble (`OUTLINED`, neither `loose` nor running across: the bubble's own
        lettering - the pieces `_prose` took on the sample pages were lines across, the anchors themselves nearly all,
        and once a closed block's column on the page). What the line stream foresees with it: it holds a line this
        says yes to, and the lines after it, until the unit's final request (`streaming.HOLD_FOR_PROSE`). `_prose`
        itself is not bound by it (a paragraph worth joining is joined wherever it lies): on the sample pages and the
        pages of tests/test_prose.py it took nothing this says no to, and a line it does take outside it is taken
        back as before 2026-12-05."""
        if not (r.status == "untranslated" and r.source_text):
            return True
        if r.kind in OUTLINED and not (loose(r) or _across(r.text_box)):
            return False
        return any(_box_inter(r.text_box, b) > 0 for b in reaches)

    def _prose(self, rgb: np.ndarray, regions: list[TextRegion], usual: float, report: ProgressFn,
               fill: PageFill | None, cancel: threading.Event | None, among: Sequence[TextRegion] = (),
               read: Sequence[TextRegion] = ()) -> list[TextRegion]:
        """Lettering set across, read once a paragraph: the paragraphs of lines set across (`detect.prose`) round the
        regions of *regions* read with words (see above), each read as a region of its own (a plain block on the
        page's ground, `_paragraph_region`) where the regions read so far do not read it already: where the pieces of
        it were read as regions of their own (the classical text blocks cut lines set across into pieces), where it
        lies in a region not read as text (a band the reading of which its Latin title spoilt), or in a loose region
        that holds more than it (a heading and its subtitle in Latin letters; read as text, such a region gives way
        only when the paragraphs made in it read `PROSE_HOLDS` of its kana and kanji, else it stays and they go: a line
        of it that no paragraph found). A region read as text whose text box is
        the paragraph's stays as it is, and so does a closed one (a bubble) that holds it read as text. When the
        paragraph's own region is read as text, it takes their place: they are left out as repeats of it (returned,
        ``repeats`` set) and it joins *regions* where the first of them was; read as anything else, nothing changes.
        A block read with `PROSE_LIST` chapter labels or more (a contents list, its rows one under the other) is read
        row by row too, and when `PROSE_LIST` rows or more read as headings (`headings.heading`), each row is a region
        of its own, its translation lettered in its row. Never on what was read before (*read*: a page's translated
        regions), never on a region the reader drew or made "erase only". Which regions read as text it may leave out
        the line stream foresees (`prose_may_take`, `streaming.HOLD_FOR_PROSE`)."""
        if self.ocr is None:
            return []
        live = [r for r in regions if self._prose_live(r)]
        anchors = [r for r in live if self.prose_anchor(r)]
        if not anchors:
            return []
        h, w = rgb.shape[:2]
        bound = (0, 0, w, h)  # (not the unit's box: a dark page beside a light one may lie outside every unit's)
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        found: list[tuple[prose_lines.Paragraph, prose_lines.Ink, float, bool, TextRegion]] = []
        for a, scale in ((a, g) for a in anchors for g in self._prose_scales(a, usual)):
            check_cancel(cancel)
            dark = is_dark(a)
            for para, ink in self._paragraphs_round(gray, a, scale, dark, bound):
                box = ink.on_page(para.box)
                glyph = prose_lines.glyph_of(para, scale)
                same = next((k for k, (p, i, _g, d, _a) in enumerate(found) if d == dark and _box_inter(
                    box, i.on_page(p.box)) >= self.PROSE_ALIKE * max(1, min(_box_area(box), _box_area(i.on_page(p.box)))
                )), None)
                if same is None:
                    found.append((para, ink, glyph, dark, a))
                elif _box_area(box) > _box_area(found[same][1].on_page(found[same][0].box)):
                    found[same] = (para, ink, glyph, dark, a)  # (the same paragraph found whole)
        replaced: list[TextRegion] = []
        gone_ids: set[int] = set()  # (by identity: two regions may share a box, and a region's mask is an array)
        was: dict[int, tuple[str, Any]] = {}
        made: list[tuple[TextRegion, Box]] = []
        held: list[TextRegion] = []  # loose regions read as text that hold paragraphs made: decided at the end
        taken: list[tuple[Box, float, bool, TextRegion]] = []  # paragraphs of prose read: as they were, or anew

        def replace(r: TextRegion, by: TextRegion) -> None:
            was.setdefault(id(r), (r.status, r.repeats))
            r.status, r.repeats = "repeated", by
            replaced.append(r)
            gone_ids.add(id(r))

        def take(para: prose_lines.Paragraph, ink: prose_lines.Ink, glyph: float, dark: bool, a: TextRegion,
                 beside: bool = False) -> None:
            box = ink.on_page(para.box)
            if any(_box_inter(box, q.text_box) >= layout_model.COVERED * max(1, min(_box_area(box), _box_area(q.text_box)))
                   for q in read):
                return  # read before (a translated region of the page): left as it is
            near = [r for r in live if id(r) not in gone_ids]
            pieces = [r for r in near if _box_inter(r.text_box, box) >= self.PROSE_PIECE * max(1, _box_area(r.text_box))]
            piece_ids = {id(r) for r in pieces}
            holders = [r for r in near if id(r) not in piece_ids
                       and _box_inter(r.text_box, box) >= self.PROSE_HOLDS * max(1, _box_area(box))]
            holder_ids = {id(r) for r in holders}
            around = (*pieces, *holders)
            print_ = [r for r in around if r.status == "print"]
            if print_ and not any(labels_in(r.source_text) for r in print_):
                return  # print stays print (a credit, a price set across: what was left as it is stays so)
            if beside and any(box_iou(r.text_box, box) >= self.PROSE_SAME or (
                    len(_WORDS_RE.findall(r.source_text)) >= WORDS_CARRY and _box_inter(r.text_box, box)
                    >= self.PROSE_ON * max(1, min(_box_area(box), _box_area(r.text_box)))) for r in near):
                return  # (read there already: as it is, or Japanese, the paragraphs round which were looked at)
            listed = any(labels_in(r.source_text) >= self.PROSE_LIST for r in around)
            as_text = [r for r in around if r.status == "untranslated" and r.source_text]
            if not listed and any(box_iou(r.text_box, box) >= self.PROSE_SAME for r in as_text):
                if len(para.lines) >= 2 and not para.rows:
                    taken.append((box, glyph, dark, a))
                return  # read as it is
            if not listed and any(id(r) in holder_ids and not loose(r) for r in as_text):
                return  # a bubble's lettering, read as text: the bubble's
            # lines that may be the rows of lettering set down are read only as a contents list's rows: where a reading
            # round them holds a chapter's label or digits (a contents list's page numbers or the numerals of its
            # labels, read as a column), else they are left as found
            rows_ok = listed or any(labels_in(r.source_text) or len(_DIGIT_RE.findall(r.source_text)) >= 2
                                    for r in (a, *around))
            new = self._paragraph_regions(rgb, para, ink, glyph, dark, a, listed, usual, report, cancel, among,
                                          len(regions), rows_ok)
            if print_:  # in print, only a heading: the chapter's label beside a title in Latin letters on a band
                new = [n for n in new if n.status == "untranslated" and heading(n.source_text)]
            if not any(r.status == "untranslated" and r.source_text for r in new):
                return
            if len(new) == 1 and len(para.lines) >= 2:
                taken.append((box, glyph, dark, a))
            text_ids = {id(r) for r in as_text}
            gone = [*pieces, *(r for r in holders if id(r) not in text_ids)]
            held.extend(r for r in holders if id(r) in text_ids and not any(r is q for q in held))
            spots = {id(r) for r in around}
            at = min((k for k, q in enumerate(regions) if id(q) in spots), default=len(regions))
            for r in gone:
                replace(r, max(new, key=lambda n: _box_inter(n.text_box, r.text_box)))
            regions[at:at] = new
            made.extend((n, n.text_box) for n in new)

        for para, ink, glyph, dark, a in found:
            check_cancel(cancel)
            take(para, ink, glyph, dark, a)
        if made:  # (a page whose prose came apart: its heading may lie beside it, read by no region)
            for para, ink, glyph, dark, a in self._prose_beside(gray, taken, [b for _n, b in made], bound):
                check_cancel(cancel)
                take(para, ink, glyph, dark, a, beside=True)
        for hr in held:  # a loose region read as text round paragraphs made: theirs when they read its Japanese
            if id(hr) in gone_ids:
                continue
            inside = [(n, b) for n, b in made if _box_inter(b, hr.text_box) >= self.PROSE_PIECE * max(1, _box_area(b))]
            words = sum(len(_WORDS_RE.findall(n.source_text)) for n, _b in inside if n.status == "untranslated")
            if inside and words >= self.PROSE_HOLDS * len(_WORDS_RE.findall(hr.source_text)):
                replace(hr, max(inside, key=lambda nb: _box_inter(nb[1], hr.text_box))[0])
                continue
            # it reads more Japanese than they do (a line of it no paragraph found): it stays as it was read, they go,
            # and what they took the place of comes back
            out = {id(n) for n, _b in inside}
            made[:] = [(n, b) for n, b in made if id(n) not in out]
            regions[:] = [q for q in regions if id(q) not in out]
            for r in replaced:
                if id(r.repeats) in out:
                    r.status, r.repeats = was[id(r)]
                    gone_ids.discard(id(r))
            replaced[:] = [r for r in replaced if id(r) in gone_ids]
        for r in live:  # a region read in two paragraphs' pieces, or not read as text where they are: theirs
            if id(r) in gone_ids or not made:
                continue
            shares = [(_box_inter(r.text_box, b), n) for n, b in made]
            if sum(s for s, _n in shares) >= self.PROSE_PIECE * max(1, _box_area(r.text_box)):
                replace(r, max(shares, key=lambda sn: sn[0])[1])
        if not made:
            return []
        regions[:] = [r for r in regions if id(r) not in gone_ids]
        if fill is not None:  # (announced again, a window is told again what it was told: `PageFill.announce`)
            fill.announce([n for n, _b in made])
            for r in (*replaced, *(n for n, _b in made)):
                fill.read(r)
        return replaced

    @classmethod
    def _prose_anchor(cls, r: TextRegion) -> bool:
        """Whether lettering set across may lie round region *r* (`_prose`): its reading holds a chapter's label or
        digits and Latin letters (two or more) beside its Japanese, or, read as text, its text box runs across, or, not
        read as text, it is a reading of `PROSE_LONG` characters or more (a plate's, unsure). A column's region read as
        text, as nearly all of a manga's lettering, is not looked round: no line across lies there, and looking costs
        readings; nor is a short unsure or noisy reading that runs across (a drawing's, as a rule)."""
        t = r.source_text
        if labels_in(t) > 0 or len(_DIGIT_RE.findall(t)) + len(_LATIN_RE.findall(t)) >= 2:
            return True
        return _across(r.text_box) if r.status == "untranslated" else len(t) >= cls.PROSE_LONG

    @classmethod
    def _prose_scales(cls, a: TextRegion, usual: float) -> list[float]:
        """The glyph sizes lettering set across is looked for at round region *a* (`_prose`): its reading's largest
        character's, and the page's *usual* size too where the two are `PROSE_SCALES` times apart or more (an unsure
        reading of a large region, a plate's, sizes its characters wrong: on an explanation page read without the
        layout model, the plate's reading made its largest character more than twice the paragraphs' lettering)."""
        first = max(4.0, a.char_size or usual)
        if usual and max(first, usual) >= cls.PROSE_SCALES * min(first, usual):
            return [first, max(4.0, usual)]
        return [first]

    def _prose_beside(self, gray: np.ndarray, taken: Sequence[tuple[Box, float, bool, TextRegion]],
                      made: Sequence[Box], bound: Box
                      ) -> list[tuple[prose_lines.Paragraph, prose_lines.Ink, float, bool, TextRegion]]:
        """The other lettering set across in the column of a page of prose: where `PROSE_PAGE` paragraphs or more of
        prose were read (*taken*: their boxes, glyph sizes, grounds and the regions they were found round), the
        paragraphs (`detect.prose`) on the same ground over and under them, as far as `PROSE_BESIDE` glyphs, across
        their width and `PROSE_GROW` glyphs either side, that are none of them nor of *made* (the regions `_prose`
        made): the heading that no reading found (the layout model scored it too low, or a classical block that held
        its subtitle in Latin letters read only that). They are looked for at the paragraphs' size and at
        `PROSE_HEADING` times it (a heading set larger, its glyphs touching in a heavy face, comes apart at the
        paragraphs' size); of what both find the larger stays. Each with the region of *taken* nearest to it."""
        out: list[tuple[prose_lines.Paragraph, prose_lines.Ink, float, bool, TextRegion]] = []
        for dark in (False, True):
            group = [t for t in taken if t[2] == dark]
            if len(group) < self.PROSE_PAGE:
                continue
            body = float(np.median([g for _b, g, _d, _a in group]))
            boxes = [b for b, _g, _d, _a in group]
            x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
            x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
            grow, reach = self.PROSE_GROW * body, self.PROSE_BESIDE * body
            margin = reach + 2 * self.PROSE_HEADING * body  # (the ink of a line near the limit is not cut by the area)
            area = (int(max(bound[0], x0 - grow)), int(max(bound[1], y0 - margin)), int(min(bound[2], x1 + grow)),
                    int(min(bound[3], y1 + margin)))
            if area[2] - area[0] < 8 or area[3] - area[1] < 8:
                continue
            ink = prose_lines.ink_of(gray, area, dark, self.settings.dark_threshold)
            known = [*boxes, *made]
            seen: list[tuple[prose_lines.Paragraph, Box, float]] = []
            for scale in (body, self.PROSE_HEADING * body):
                for para in prose_lines.paragraphs(prose_lines.lines_across(ink, scale)):
                    b = ink.on_page(para.box)
                    if b[3] < y0 - reach or b[1] > y1 + reach:
                        continue  # (further from them than PROSE_BESIDE glyphs)
                    if any(_box_inter(b, k) >= self.PROSE_ON * max(1, min(_box_area(b), _box_area(k))) for k in known):
                        continue
                    glyph = prose_lines.glyph_of(para, scale)
                    alike = [k for k, (_p, q, _g) in enumerate(seen)
                             if _box_inter(b, q) >= self.PROSE_ALIKE * max(1, min(_box_area(b), _box_area(q)))]
                    if alike and all(_box_area(seen[k][1]) >= _box_area(b) for k in alike):
                        continue  # (found already, as large)
                    seen = [s for k, s in enumerate(seen) if k not in alike] + [(para, b, glyph)]
            for para, b, glyph in seen:
                middle = (b[1] + b[3]) / 2
                a = min(group, key=lambda t: abs((t[0][1] + t[0][3]) / 2 - middle))[3]
                out.append((para, ink, glyph, dark, a))
        return out

    def _paragraphs_round(self, gray: np.ndarray, a: TextRegion, glyph: float, dark: bool,
                          bound: Box) -> list[tuple[prose_lines.Paragraph, prose_lines.Ink]]:
        """The paragraphs set across that lie on region *a*'s text box (`_prose`), found in the ink round it (*gray*:
        the page's grey; *bound*: its unit's box) for lettering of *glyph* px, light on dark with *dark*."""
        grow = self.PROSE_GROW * glyph
        edge = self.PROSE_EDGE * glyph

        def clip(b: Sequence[float]) -> Box:
            return (int(max(bound[0], b[0])), int(max(bound[1], b[1])), int(min(bound[2], b[2])),
                    int(min(bound[3], b[3])))

        area = clip((a.x0 - grow, a.y0 - grow, a.x1 + grow, a.y1 + grow))
        out: list[tuple[prose_lines.Paragraph, prose_lines.Ink]] = []
        for _round in range(self.PROSE_ROUNDS):
            if area[2] - area[0] < 8 or area[3] - area[1] < 8:
                return []
            ink = prose_lines.ink_of(gray, area, dark, self.settings.dark_threshold)
            out = []
            want = area
            for para in prose_lines.paragraphs(prose_lines.lines_across(ink, glyph)):
                b = ink.on_page(para.box)
                if _box_inter(b, a.text_box) < self.PROSE_ON * max(1, min(_box_area(b), _box_area(a.text_box))):
                    continue
                out.append((para, ink))
                if ((b[0] - area[0] < edge and area[0] > bound[0]) or (b[1] - area[1] < edge and area[1] > bound[1])
                        or (area[2] - b[2] < edge and area[2] < bound[2]) or (area[3] - b[3] < edge and area[3] < bound[3])):
                    grown = clip((b[0] - grow, b[1] - grow, b[2] + grow, b[3] + grow))
                    want = (min(want[0], grown[0]), min(want[1], grown[1]), max(want[2], grown[2]),
                            max(want[3], grown[3]))
            if want == area:
                break
            area = want
        return out

    def _paragraph_regions(self, rgb: np.ndarray, para: prose_lines.Paragraph, ink: prose_lines.Ink, glyph: float,
                           dark: bool, a: TextRegion, listed: bool, usual: float, report: ProgressFn,
                           cancel: threading.Event | None, among: Sequence[TextRegion], total: int,
                           rows_ok: bool = True) -> list[TextRegion]:
        """*para*'s region read (`_read_regions`, judged as any region), or, for a block read as a contents list
        (*listed*, or its own reading with `PROSE_LIST` labels or more), its rows' regions when `PROSE_LIST` of them
        or more read as headings. Lines that may be the rows of lettering set down (`Paragraph.rows`: their gaps
        between the lines no wider than between their characters) are a contents list or nothing: with *rows_ok* (a
        reading round them holds a label or digits, `_prose`) their rows are read, and kept when `PROSE_LIST` of them
        or more read as headings, else none of them (the lettering is a column's, as it was found). Rows are read top
        first, and no further once the first two read no heading. Their unit is *a*'s (the region it was found
        round)."""

        def read(regions: list[TextRegion]) -> list[TextRegion]:
            self._measure_slants(rgb, regions)
            self._read_regions(rgb, regions, report, None, cancel, done=max(0, total - 1), total=total, usual=usual,
                               among=among)
            return regions

        whole: list[TextRegion] = []
        if not para.rows:
            whole = read([self._paragraph_region(para.lines, ink, glyph, dark, a)])
            if len(para.lines) < 2 or not (listed or labels_in(whole[0].source_text) >= self.PROSE_LIST):
                return whole
        elif not rows_ok:
            return []
        rows: list[TextRegion] = []
        for line in para.lines:
            rows.extend(read([self._paragraph_region((line,), ink, glyph, dark, a)]))
            if len(rows) == 2 and not any(r.status == "untranslated" and heading(r.source_text) for r in rows):
                return whole  # (no contents list: its first rows would be headings)
        if sum(r.status == "untranslated" and heading(r.source_text) for r in rows) >= self.PROSE_LIST:
            return rows
        return whole

    def _paragraph_region(self, lines: Sequence[prose_lines.Line], ink: prose_lines.Ink, glyph: float, dark: bool,
                          a: TextRegion) -> TextRegion:
        """A region for *lines* (of *ink*): loose lettering ("text", "text-dark" light on dark) whose text box is the
        lines' box, erased and lettered within `PROSE_PAD` glyphs round it as a classical text block is
        (`detect.textblocks.block_mask`: its own pieces of ink, the marks set next to them, the ground they lie on).
        It is in *a*'s unit, at its page's scale. It counts no dark pieces (``pieces`` 0): the rule that tells a drawing
        read as a few characters by its many pieces (`_judge`) is the detectors'; here the lines found in the ink tell
        lettering, and at 13 px a kanji is three to five pieces of ink, which the rule would take for a drawing."""
        members = [p for line in lines for p in line.parts]
        st = ink.stats
        boxes = [(int(st[p, 0]), int(st[p, 1]), int(st[p, 0] + st[p, 2]), int(st[p, 1] + st[p, 3])) for p in members]
        tb = (min(line.box[0] for line in lines), min(line.box[1] for line in lines),
              max(line.box[2] for line in lines), max(line.box[3] for line in lines))
        hh, ww = ink.labels.shape
        pad = int(self.PROSE_PAD * glyph) + 2
        room = (max(0, tb[0] - pad), max(0, tb[1] - pad), min(ww, tb[2] + pad), min(hh, tb[3] + pad))
        mask, letter_box = block_mask(ink.gray, ink.labels, st, members, boxes, tb, room, glyph,
                                      self.settings.white_threshold, TextBlockConfig().max_glyph, scale=pagescale.of(a))
        x0, y0, x1, y1 = ink.on_page(room)
        return TextRegion(x0=x0, y0=y0, x1=x1, y1=y1, mask=mask, text_box=ink.on_page(tb),
                          kind="text-dark" if dark else "text", unit=a.unit, scale=a.scale,
                          letter_box=ink.on_page(letter_box), joined=True)

    def _usual(self, rgb: np.ndarray, regions: list[TextRegion], cancel: threading.Event | None = None) -> float:
        """The usual character size of the page from all of *regions* (`usual_size`), kept with the book's."""
        samples: list[float] = []
        for r in regions:
            check_cancel(cancel)
            size = size_sample(self._read(rgb, r, r.text_box, self._ocr_view(rgb, r)))
            if size is not None:
                samples.append(size)
                ahead = getattr(_ON_SHOW, "ahead", None)
                if ahead is not None:
                    ahead.start()  # (a line read surely: the model loads while the rest is read, `LoadAhead`)
        usual = usual_size(samples, self._sizes_seen())
        self._add_sizes(samples)
        return usual

    def _sizes_seen(self) -> deque[float]:
        """The book's sizes as this thread sees them: `_book_sizes`, or a unit read beside's (`_HeldSizes`)."""
        held = getattr(_SIZES, "held", None)
        return held.view if held is not None else self._book_sizes

    def _add_sizes(self, samples: Sequence[float]) -> None:
        """*samples* kept with the book's sizes (`_book_sizes`): a new deque in place of the old one, never the old one
        changed, so that whoever reads the sizes meanwhile (the drafts' thread, the window) reads a whole one. A unit
        read beside keeps them to itself until its turn (`ReadBeside.take`)."""
        held = getattr(_SIZES, "held", None)
        if held is not None:
            held.add(samples)
            return
        with self._sizes_lock:
            sizes = deque(self._book_sizes, maxlen=self._book_sizes.maxlen)
            sizes.extend(samples)
            self._book_sizes = sizes

    def _read_regions(self, rgb: np.ndarray, regions: list[TextRegion], report: ProgressFn,
                      fill: PageFill | None = None, cancel: threading.Event | None = None, done: int = 0,
                      total: int = 0, usual: "float | _UsualLater | None" = None,
                      among: Sequence[TextRegion] = ()) -> None:
        """Read *regions*: all of them first, for the page's usual character size (`usual_size`; *usual* when given,
        a `_UsualLater` too: each region gives it its sample as it begins), then each is judged on it, so that a region's
        fate does not hang on the order of reading. *done* of *total*
        went before them; *among* are the page unit's regions, read or not, that a short line may lie on
        (`_on_lettering`). A model region without a measured glyph size takes its reading's (what its lettering is sized
        from)."""
        if self.ocr is None:
            for r in regions:
                r.status = "ocr-unavailable"
                if fill is not None:
                    fill.read(r)
            return
        n = total or len(regions)
        if usual is None:
            usual = self._usual(rgb, regions, cancel)
        for i, r in enumerate(regions):
            check_cancel(cancel)
            report(Message("pipeline.stage_reading", done=done + i + 1, total=n))
            if isinstance(usual, _UsualLater):
                usual.sample(r)  # (as it is before its judgement changes it)
            if r.beyond_box is not None and r.before_beyond is not None:
                # a column the detector took in past a dark bubble's interior is kept when the reading with it is the
                # reading without it plus more text; a drawing adds nothing, or garbles the rest
                a = self._read(rgb, r, r.text_box)
                b = self._read(rgb, r, r.before_beyond[1])
                if (not extends_reading(a.text, b.text) or a.score < b.score - BEYOND_CONFIDENCE_DROP
                        or self._verdict(r, a, r.pieces, usual) != "untranslated"):
                    self._revert_beyond(r)
            view = self._ocr_view(rgb, r)
            box, pieces = r.text_box, r.pieces
            reading = self._read(rgb, r, box, view)
            status = self._verdict(r, reading, pieces, usual)
            if r.core_box is not None and r.core_box != r.text_box:
                # Lettering against the outline was taken in: it completes the text, it does not decide whether
                # this is text. That is judged on the text box as detected before (artwork that was read as junk
                # stays junk); the completed reading is used when both readings pass.
                core = self._read(rgb, r, r.core_box, view)
                core_status = self._verdict(r, core, r.pieces - r.edge_pieces, usual)
                if core_status != "untranslated" or status != "untranslated":
                    reading, status, box, pieces = core, core_status, r.core_box, pieces - r.edge_pieces
            unanimous = False
            if (status == "ocr-noise" and self._short_line(r, reading.text, reading.score, pieces, unanimous=True)
                    and not self._on_lettering(r, among)):
                # a short line charspot alone does not carry (one character, or less sure): the others are asked
                check_cancel(cancel)
                unanimous = self._unanimous(rgb, r, box, reading, view)
                if unanimous:
                    status = self._verdict(r, reading, pieces, usual, unanimous=True)
            if status == "untranslated" or r.kind.startswith("manual"):  # the gate is charspot's: the others read the rest
                ahead = getattr(_ON_SHOW, "ahead", None)
                if ahead is not None:
                    ahead.start()  # (a line to translate: the model loads while the rest is read, `LoadAhead`)
                check_cancel(cancel)  # (the other readers take most of a region's time)
                reading = self._settle(rgb, r, box, reading, view)
                status = self._verdict(r, reading, pieces, usual, unanimous)
            r.char_size = max((max(c.box[2] - c.box[0], c.box[3] - c.box[1]) for c in reading.chars), default=0.0)
            large = status == "untranslated" and _glyph_of(r) >= self._display_size()
            shell = self._shell_of(rgb, r) if large else None
            if shell is None:
                reading, status = self._sound_word(r, reading, status)
            else:  # large lettering in a bubble's paper: a line of the bubble, no sound word, set upright in it
                r.sound = ""
                r.angle = 0.0
                if isinstance(r.tilt, Tilt):
                    r.tilt = replace(r.tilt, angle=0.0)
            self._doubtful_slant(rgb, r, box, view)
            r.source_text = reading.text
            boxes = None
            if r.from_model:
                if not r.glyph and reading.chars:
                    r.glyph = float(reading.size)
                r.char_boxes, r.char_quads = self._char_boxes(rgb, r, box, reading.chars, view)
                boxes = r.char_boxes
            r.size_mix = self._size_mix(rgb, r, box, reading, view, boxes) if status == "untranslated" else None
            r.ocr_split = reading.split
            r.ocr_confidence = min(reading.score, SPLIT_CONFIDENCE) if reading.split else reading.score
            r.status = status
            if shell is not None:
                self._take_shell(r, shell)
            analysis.note(r, "readings", {"readings": list(reading.readings or (reading.text,)),
                                          "score": float(reading.score), "settled": reading.text})
            if fill is not None:
                fill.read(r)

    @analysis.timed("sound_word")
    def _sound_word(self, r: TextRegion, reading: CharspotReading, status: str) -> tuple[CharspotReading, str]:
        """The reading of lettering set on the page (`LOOSE_KINDS`: nothing round it, on the drawing) as a sound word
        (`taslation.soundwords`), with its status: where a reading to translate is short kana
        (`soundwords.candidate`), the readers' readings (``readings``, `Readers.settle`) are looked for a sound word of
        the list (`soundwords.find`: the one they read alike, else - where each read another thing - one of theirs,
        or one with a kana they mix up in hand lettering changed); one found stands as the reading and makes the
        region's kind "sfx" where the reader gave it none (left as drawn without `Settings.translate_sfx`). None
        found: where two readers read alike the reading stands; where each read another thing the region is left as
        drawn (status "sfx": neither erased nor lettered), for a wrong reading of hand lettering, erased and lettered as
        dialogue, spoilt the drawing. A region in a bubble (a model's bubble with no outline found too: there a short
        cry is dialogue), one the reader gave another kind, and a reading the gate dropped are as they were read:
        asked of the other readers, 66 of the 82 short kana two of them read alike where the gate had dropped the
        reading on the sample set's pages were hair, hatching, speed lines and faces, 14 sound words.

        A rectangle the reader drew (`MANUAL_KINDS`) to which they gave no kind takes the kind "sfx" where a sound word
        of the list is found in it as on the art (its reading as found), so that it is asked as a sound effect (its
        rendering as the line's glossary: `PlamoTranslator._sound`); its status stays as it is - the reader asked for
        it to be lettered: never left as drawn, neither where none is found nor where `Settings.translate_sfx` is off.
        One they gave a kind, and one in which none is found, are as they were read.
        ``sound`` says what was found (`TextRegion.sound`)."""
        r.sound = ""
        manual = r.kind in MANUAL_KINDS
        if ((r.kind not in LOOSE_KINDS and not (manual and not r.tag)) or r.tag not in ("", "sfx")
                or status != "untranslated" or not soundwords.candidate(reading.text)):
            return reading, status
        readings = reading.readings or (reading.text,)
        found = soundwords.find(readings)
        if manual:
            if found is None:
                return reading, status
            r.tag = "sfx"
            if soundwords.skeleton(found.text) == soundwords.skeleton(reading.text):
                r.sound = "read"
                return reading, status
            r.sound = "corrected"
            return replace(reading, text=found.text), status
        if found is None:
            if r.tag == "sfx" or soundwords.agree(readings):
                r.sound = "none"
                return reading, status
            r.sound = "unsure"
            return reading, "sfx"
        r.tag = "sfx"
        status = status if self.settings.translate_sfx else "sfx"
        if soundwords.skeleton(found.text) == soundwords.skeleton(reading.text):
            r.sound = "read"  # (the reading settled on, its marks as they are)
            return reading, status
        r.sound = "corrected"
        return replace(reading, text=found.text), status

    @analysis.timed("hand_shell")
    def _shell_of(self, rgb: np.ndarray, r: TextRegion) -> tuple[Box, np.ndarray] | None:
        """The bubble whose paper holds lettering set on the page (`LOOSE_KINDS`; none the reader gave a kind): light
        paper closed all round its lettering box (dark paper for light lettering, `artwork.closed_interior`) that the
        lettering fills (`SHELL_ROOM_MOST` of the box at most, ``max_bubble_area_ratio`` of the page), as round as a
        bubble (`SHELL_SOLID`) and holding no ink of a drawing (`SHELL_INK_REACH`, `SHELL_FOREIGN`), as (its box on
        the page, its interior: the paper closed over by
        `artwork.ROOM_CLOSE` of a glyph, its holes filled, drawn in as a bubble's interior is, uint8 of that box);
        None for any other. Measured from the detection alone (the glyph a classical block measured, else the lettering
        box's short side): a page from the cache finds the same bubble (`_apply_cached`)."""
        if r.kind not in LOOSE_KINDS or r.tag:
            return None
        s = self.settings
        h, w = rgb.shape[:2]
        scale = pagescale.of(r)
        bx0, by0, bx1, by1 = r.letter_box or r.text_box
        if bx1 - bx0 < 4 or by1 - by0 < 4:
            return None
        closed = artwork.closed_interior(rgb, (bx0, by0, bx1, by1), r.dark, scale, r.bounds)
        if closed is None:
            return None
        (wx0, wy0, wx1, wy1), inside, _far = closed
        glyph = float(r.glyph or min(bx1 - bx0, by1 - by0))
        reach = max(1, int(artwork.ROOM_CLOSE * glyph))
        paper = cv2.copyMakeBorder(inside.astype(np.uint8) * 255, reach, reach, reach, reach, cv2.BORDER_CONSTANT,
                                   value=0)
        paper = cv2.morphologyEx(paper, cv2.MORPH_CLOSE, pagescale.disc(2 * reach + 1, 1.0))[reach:-reach, reach:-reach]
        sides = sides_of((wx0, wy0, wx1, wy1), r.bounds, (w, h))
        filled = fill_holes(np.ascontiguousarray(paper), sides) > 0
        area = int(filled.sum())
        if area > SHELL_ROOM_MOST * (bx1 - bx0) * (by1 - by0) or area > s.max_bubble_area_ratio * w * h:
            return None
        outer, _ = cv2.findContours(filled.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        hull = max((cv2.contourArea(cv2.convexHull(c)) for c in outer), default=0.0)
        if area < SHELL_SOLID * hull:  # (paper drawn round irregularly: a panel's ground between its drawings)
            return None
        gray = cv2.cvtColor(np.ascontiguousarray(rgb[wy0:wy1, wx0:wx1, :3]), cv2.COLOR_RGB2GRAY)
        ink = filled & ((gray > 255 - s.dark_threshold) if r.dark else (gray < s.dark_threshold))
        near = np.zeros_like(filled)
        g = int(math.ceil(SHELL_INK_REACH * glyph))
        near[max(0, by0 - g - wy0):max(0, by1 + g - wy0), max(0, bx0 - g - wx0):max(0, bx1 + g - wx0)] = True
        own = int((ink[max(0, by0 - wy0):max(0, by1 - wy0), max(0, bx0 - wx0):max(0, bx1 - wx0)]).sum())
        if not own or int((ink & ~near).sum()) > SHELL_FOREIGN * own:
            return None
        erosion = pagescale.disc(2 * self.shaper.bubbles.cfg.outline_erosion + 1, scale)  # (`Shaper._white_area`)
        room = cv2.erode(filled.astype(np.uint8) * 255, erosion)
        ys, xs = np.nonzero(room)
        if not xs.size:
            return None
        x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
        box = (wx0 + x0, wy0 + y0, wx0 + x1, wy0 + y1)
        if not (box[0] <= bx0 and box[1] <= by0 and box[2] >= bx1 and box[3] >= by1):
            # (the lettering reaches over the interior's edge, drawn in: the box takes it in, the interior stays)
            box = (min(box[0], bx0), min(box[1], by0), max(box[2], bx1), max(box[3], by1))
        mask = np.zeros((box[3] - box[1], box[2] - box[0]), np.uint8)
        part = room[box[1] - wy0:box[3] - wy0, box[0] - wx0:box[2] - wx0]
        mask[:part.shape[0], :part.shape[1]] = part
        return box, mask

    @staticmethod
    def _take_shell(r: TextRegion, shell: tuple[Box, np.ndarray]) -> None:
        """*r* takes the bubble `_shell_of` found round its large lettering: its box and interior, the kind of a bubble
        (a dark one for light lettering), as the layout model's bubble with a white area for its shape (tier 2), and
        the look of hand lettering (`TextRegion.hand`)."""
        box, mask = shell
        dark = r.dark
        r.x0, r.y0, r.x1, r.y1 = box
        r.mask = mask
        r.kind = "dark-bubble" if dark else "bubble"
        if r.from_model:
            r.tier, r.adopted, r.after = 2, None, None
        r.hand = True
        analysis.acted(r, "hand_shell")

    @analysis.timed("slant_doubtful")
    def _doubtful_slant(self, rgb: np.ndarray, r: TextRegion, box: Box, view: np.ndarray | None = None) -> None:
        """A doubtful slant (`Tilt.doubtful`: a short word's, or one the long lines' search is unsure of that one
        glyph-sized piece alone gives) stands only where the reading of *box* turned upright is surer than as cut
        (`_chosen`, both read already); otherwise the lettering stands upright after all (its ``tilt`` kept, its angle
        0). Upright lettering whose dash, small kana or one glyph sits off its column measures as slanted as slanted
        lettering does, and mostly reads as surely as cut. On OpenMantra's lettering read as text (its 214 pages at full
        size and at 1000 px high, 40 as JPEG and 40 blurred) that sets upright five of the seven upright lines lettered
        at a slant before (at 5.5 to 11 degrees; the two left, a hand-lettered column at 4 degrees at two sizes, read
        surer turned by a hair), and four of the fifteen slanted ones (three hand-lettered sound marks read surer as
        cut, and a small bubble's word at 1000 px whose slant the full size does not show); the slanted signs and
        captions keep their slants. Of the slant test's made-up words turned by 5 to 20 degrees, 59 of the 66 whose
        slant the short word's measure finds read surer turned, and 44 of the 50 whose slant the long lines' search
        finds (a slant missed, set upright, never a wrong one). A sound effect (the kind "sfx": `_sound_word`, or
        the reader's) keeps its slant: those three sound marks are lettered at the slant the art gives them."""
        tilt = r.tilt
        if not r.angle or not isinstance(tilt, Tilt) or not tilt.doubtful or r.tag == "sfx":
            return
        chosen = self._chosen(rgb, r, box, view)
        if chosen is not None and not chosen[2]:
            r.angle = 0.0
            r.tilt = replace(tilt, angle=0.0)

    @staticmethod
    def _revert_beyond(r: TextRegion) -> None:
        """The region as it was before the detector took a column in past the interior (the OCR saw no text there)."""
        (r.x0, r.y0, r.x1, r.y1), r.text_box, r.mask, taken = r.before_beyond
        r.pieces -= taken
        r.edge_pieces -= taken
        if r.core_box == r.text_box:
            r.core_box = None
        r.beyond_box = None
        r.before_beyond = None

    def _ocr_view(self, rgb: np.ndarray, r: TextRegion) -> np.ndarray | None:
        """For a light bubble whose text box reaches over the drawing (outlined glyphs on the hair): its pixels
        with everything outside the mask white and those glyphs' strokes black, so the OCR reads them."""
        if r.kind != "bubble":
            return None
        s = self.settings
        mask = r.mask
        if mask.shape != (r.height, r.width):
            mask = cv2.resize(mask, (r.width, r.height), interpolation=cv2.INTER_NEAREST)
        tb = r.text_box
        local = (tb[0] - r.x0, tb[1] - r.y0, tb[2] - r.x0, tb[3] - r.y0)
        return ocr_view(rgb[r.y0:r.y1, r.x0:r.x1], mask, local, s.dark_threshold, s.white_threshold,
                        pagescale.of(r))

    def _measure_slants(self, rgb: np.ndarray, regions: Sequence[TextRegion]) -> None:
        """The slant of the lettering of each of *regions* not measured yet (`lettering_tilt` of the ink in its text
        box, within its mask), with `Settings.slant_text`; a region whose slant came with it (``tilt`` set: the
        cache's, the reader's) keeps it. Without the setting nothing is measured and every region stays upright."""
        s = self.settings
        if not s.slant_text:
            return
        for r in regions:
            if r.tilt is not None:
                continue
            ink = region_ink(rgb, self._region_mask(r), r.text_box, (r.x0, r.y0), s.dark_threshold, is_dark(r))
            r.tilt = lettering_tilt(ink)
            r.angle = r.tilt.angle

    @staticmethod
    def _region_mask(r: TextRegion) -> np.ndarray:
        """The region's mask at the size of its box."""
        if r.mask.shape == (r.height, r.width):
            return r.mask
        return cv2.resize(r.mask, (r.width, r.height), interpolation=cv2.INTER_NEAREST)

    def _upright(self, rgb: np.ndarray, r: TextRegion, crop: Box) -> tuple[Upright, Box]:
        """For a slanted region: the turn that sets the page part *crop* (page box) upright (`Upright`), and the part
        of the turned picture the OCR reads - the frame of the ink of its text box in it (within the region's mask),
        padded as an upright crop is."""
        s = self.settings
        x0, y0, x1, y1 = crop
        turn = Upright((y1 - y0, x1 - x0), r.angle, (x0, y0))
        tb = r.text_box
        inside = (max(x0, tb[0]), max(y0, tb[1]), min(x1, tb[2]), min(y1, tb[3]))
        ink = np.zeros((y1 - y0, x1 - x0), bool)
        if inside[2] > inside[0] and inside[3] > inside[1]:
            ink[inside[1] - y0:inside[3] - y0, inside[0] - x0:inside[2] - x0] = region_ink(
                rgb, self._region_mask(r), inside, (r.x0, r.y0), s.dark_threshold, is_dark(r))
        fx0, fy0, fx1, fy1 = ink_frame(ink, r.angle)
        pad = max(4, int(0.08 * min(fx1 - fx0, fy1 - fy0)))
        frame = (max(0, int(fx0) - pad), max(0, int(fy0) - pad), min(turn.width, int(math.ceil(fx1)) + pad),
                 min(turn.height, int(math.ceil(fy1)) + pad))
        return turn, frame

    def _char_boxes(self, rgb: np.ndarray, r: TextRegion, box: Box, chars: Sequence[Any],
                    view: np.ndarray | None = None) -> tuple[list[Box], list[list[tuple[float, float]]]]:
        """Where the reading of *box* of *r* found each of *chars* on the page: their boxes, and for a slanted region
        read turned upright (`_chosen`) also the boxes as turned on the page (four corners each; the boxes are the
        upright boxes round them)."""
        ox, oy = self._crop_origin(r, box)
        chosen = self._chosen(rgb, r, box, view) if r.angle else None
        if chosen is None or not chosen[2]:
            return [(int(ox + c.box[0]), int(oy + c.box[1]), int(ox + c.box[2] + 0.999), int(oy + c.box[3] + 0.999))
                    for c in chars], []
        x1, y1 = self._crop_end(r, box)
        turn, (fx0, fy0, _fx1, _fy1) = self._upright(rgb, r, (ox, oy, x1, y1))
        quads = [[turn.back(fx0 + x, fy0 + y) for x, y in ((c.box[0], c.box[1]), (c.box[2], c.box[1]),
                                                           (c.box[2], c.box[3]), (c.box[0], c.box[3]))]
                 for c in chars]
        boxes = [(int(math.floor(min(p[0] for p in q))), int(math.floor(min(p[1] for p in q))),
                  int(math.ceil(max(p[0] for p in q))), int(math.ceil(max(p[1] for p in q)))) for q in quads]
        return boxes, quads

    def _size_mix(self, rgb: np.ndarray, r: TextRegion, box: Box, reading: CharspotReading,
                  view: np.ndarray | None = None, boxes: Sequence[Box] | None = None) -> SizeMix | None:
        """The part of *r*'s lettering set larger than the rest, as its reading of *box* tells it (`size_mix.measure`
        on the first reader's characters, their boxes on the page *boxes* when known); None for lettering of one size
        or a reading too short to tell."""
        if len(reading.chars) < size_mix.MIN_CHARS or not reading.text:
            return None
        if boxes is None or len(boxes) != len(reading.chars):
            boxes, _quads = self._char_boxes(rgb, r, box, reading.chars, view)
        return size_mix.measure(size_mix.glyphs_of(reading.chars, boxes), reading.text)

    @staticmethod
    def _crop_origin(r: TextRegion, box: Box) -> tuple[int, int]:
        """The page position of the corner of the crop `_ocr_crop` reads for *box* of *r*."""
        pad = max(4, int(0.08 * min(r.width, r.height)))
        return max(r.x0, box[0] - pad), max(r.y0, box[1] - pad)

    @staticmethod
    def _crop_end(r: TextRegion, box: Box) -> tuple[int, int]:
        """The page position of the far corner of that crop."""
        pad = max(4, int(0.08 * min(r.width, r.height)))
        return min(r.x1, box[2] + pad), min(r.y1, box[3] + pad)

    def _ocr_crop(self, rgb: np.ndarray, r: TextRegion, box: Box, view: np.ndarray | None = None,
                  turned: bool = False) -> tuple[Image.Image, str] | None:
        """The crop the OCR reads for the region's *box* (padded, within the region; from *view*, the region's
        prepared pixels, when given) and its memo key (the crop's pixels); None when nothing of the box lies in the
        region. *turned*: a slanted region's crop turned upright (`_upright`)."""
        s = self.settings
        pad = max(4, int(0.08 * min(r.width, r.height)))
        if view is None:
            crop = r.crop(rgb, box=box, pad=pad)
        else:
            bx0, by0, bx1, by1 = box
            x0, y0, x1, y1 = max(r.x0, bx0 - pad), max(r.y0, by0 - pad), min(r.x1, bx1 + pad), min(r.y1, by1 + pad)
            crop = Image.fromarray(view[y0 - r.y0:y1 - r.y0, x0 - r.x0:x1 - r.x0])
        if crop.width < 2 or crop.height < 2:
            return None
        if turned and r.angle:  # slanted lettering turned upright (the OCR's readers take upright text)
            ox, oy = self._crop_origin(r, box)
            turn, (fx0, fy0, fx1, fy1) = self._upright(rgb, r, (ox, oy, ox + crop.width, oy + crop.height))
            ground = (0, 0, 0) if is_dark(r) else (255, 255, 255)
            crop = Image.fromarray(turn.turn(np.asarray(crop), ground)[fy0:fy1, fx0:fx1])
            if crop.width < 2 or crop.height < 2:
                return None
        if is_dark(r):
            crop = ImageOps.invert(crop)  # the OCR model reads dark-on-light
        return crop, hashlib.sha1(crop.tobytes()).hexdigest() + f"{crop.size}"

    def _read(self, rgb: np.ndarray, r: TextRegion, box: Box, view: np.ndarray | None = None) -> CharspotReading:
        """OCR the region's *box* (`_chosen`); memoised by the crop's pixels (memory only)."""
        chosen = self._chosen(rgb, r, box, view)
        if chosen is None:
            return CharspotReading()  # nothing of the box lies in the region
        return self._memo_read(*chosen[:2])

    def _memo_read(self, crop: Image.Image, key: str) -> CharspotReading:
        memo = self._ocr_memo.get(key)
        if memo is None:
            memo = read_crop(self.ocr, crop)
            if len(self._ocr_memo) > 2000:
                self._ocr_memo.clear()
            self._ocr_memo[key] = memo
        return memo

    def _chosen(self, rgb: np.ndarray, r: TextRegion, box: Box,
                view: np.ndarray | None = None) -> tuple[Image.Image, str, bool] | None:
        """The crop the OCR reads for *box* of *r* (`_ocr_crop`), its key, and whether it is turned upright. A slanted
        region is read both ways, as cut and turned upright, and the reading charspot is surer of wins (a tie: as cut).
        The readers were trained on lettering turned a little, and read most slants as well as cut, some better (on
        the volume's slanted lettering, 24 lines, no line read better turned, five worse); turned by 12 degrees or
        more, real lettering is read far worse as cut (CER 6 to 22 % against about 4 % turned upright)."""
        straight = self._ocr_crop(rgb, r, box, view)
        if straight is None or not r.angle:
            return None if straight is None else (*straight, False)
        turned = self._ocr_crop(rgb, r, box, view, turned=True)
        if turned is None or self._memo_read(*turned).score <= self._memo_read(*straight).score:
            return (*straight, False)
        return (*turned, True)

    def _settle(self, rgb: np.ndarray, r: TextRegion, box: Box, reading: CharspotReading,
                view: np.ndarray | None = None) -> CharspotReading:
        """Charspot's *reading* of the region's *box* with the text all the readers settle on (`Readers.settle`), for
        an engine that has others; memoised like `_read`."""
        settle = getattr(self.ocr, "settle", None)
        prepared = self._chosen(rgb, r, box, view)
        if settle is None or prepared is None:
            return reading
        crop, key, _turned = prepared
        key += "|settled"
        memo = self._ocr_memo.get(key)
        if memo is None:
            memo = settle(crop, reading)
            self._ocr_memo[key] = memo
        return memo

    def _unanimous(self, rgb: np.ndarray, r: TextRegion, box: Box, reading: CharspotReading,
                   view: np.ndarray | None = None) -> bool:
        """Whether all the readers read charspot's *reading* of the region's *box* (`Readers.unanimous`), memoised
        like `_read`; False for an engine that reads alone."""
        unanimous = getattr(self.ocr, "unanimous", None)
        prepared = self._chosen(rgb, r, box, view)
        if unanimous is None or prepared is None or not reading.text:
            return False
        crop, key, _turned = prepared
        key += "|" + reading.text
        memo = self._unanimous_memo.get(key)
        if memo is None:
            memo = bool(unanimous(crop, reading.text))
            if len(self._unanimous_memo) > 2000:
                self._unanimous_memo.clear()
            self._unanimous_memo[key] = memo
        return memo

    def _verdict(self, r: TextRegion, reading: CharspotReading, pieces: int, usual: "float | _UsualLater",
                 unanimous: bool = False) -> str:
        """`_judge` of *reading*, and a reading that passed held to the page's lettering (`charspot_accepts`), but for
        a region the reader added and a short line all the readers read (*unanimous*, `_short_line`): one character
        is too short for the gate, and its size says nothing about a bubble's single word. (The short line is looked
        at first: a page's usual size still to take, `_UsualLater`, is taken only where it decides.)"""
        status = self._judge(r, reading.text, reading.score, pieces, unanimous)
        if status != "untranslated" or not reading.chars or r.kind.startswith("manual"):
            return status
        if unanimous and self._short_line(r, reading.text, reading.score, pieces, unanimous=True):
            return status
        if not charspot_accepts(reading, usual):
            return "ocr-noise"
        return status

    def _judge(self, r: TextRegion, text: str, confidence: float, pieces: int, unanimous: bool = False) -> str:
        """What a reading of region *r* is: dialogue to translate ("untranslated") or why it is not.

        One or two characters from a region of many dark pieces, or from one smaller than `min_short_bubble` (px at
        the page's scale, `pagescale.of`: as set on a page as high as the sample set's, less on a smaller one), are
        noise (a face, a highlight, a fleck of the drawing) unless they read as a short line in a region with an
        outline of its own (`_short_line`, *unanimous*: all the readers read *text*): a small bubble with an
        exclamation or a one-word reply is cut down to its lettering and ends up as small as a highlight."""
        s = self.settings
        if not text:
            return "ocr-empty"
        if not looks_japanese(text):
            return "not-japanese"
        if r.kind.startswith("manual"):
            return "untranslated"  # the reader marked this spot as text: no second-guessing
        if confidence < s.ocr_min_confidence:
            return "low-confidence"  # the model was guessing: probably not text at all
        if heading(text):
            return "untranslated"  # a chapter's label, a contents word: lettering, whatever its shape (`headings`)
        if (r.kind in ("text", "text-dark") or r.from_model) and not s.translate_sfx and is_sound_effect(text):
            return "sfx"  # hand-lettered onomatopoeia outside bubbles: left as drawn
        short_line = self._short_line(r, text, confidence, pieces, unanimous)
        if pieces and not short_line and len(text) < max(2, pieces // (4 if r.kind in ("text", "text-dark") else 5)):
            return "ocr-noise"  # many dark pieces but hardly any text: a face or artwork, not lettering
        if japanese_share(text) < 0.6 and not words_carry(text, confidence):
            return "ocr-noise"  # mostly symbols: the model was shown something that is not text
        if (len(text) <= 2 and max(r.width, r.height) < pagescale.px(s.min_short_bubble, pagescale.of(r))
                and not short_line):
            return "ocr-noise"  # a tiny blob read as one or two characters: a highlight, not a bubble
        if looks_like_print(text, r.text_box) or (loose(r) and looks_like_credit(text, r.text_box)):
            return "print"  # viewer widgets, imprint pages, prices, credits: not dialogue
        return "untranslated"

    # A short line: one or two characters the OCR is sure of, in a region with an outline of its own. Measured on the
    # OpenMantra pages and the test volume: 53 of the 55 such readings led by a hiragana or a kanji were a small
    # bubble's whole line (the 46 with a gold box read exactly; the other two began a longer column); hiragana read in
    # small regions without a line scored 0.94 at most, and katakana in small regions were pieces of sound effects.
    # One character never passed: charspot's gate wants two (`charspot_accepts`). A short line all three readers read
    # (`Readers.unanimous`) needs neither the two characters nor more than SHORT_LINE_UNANIMOUS_CONFIDENCE: in the
    # official OpenMantra runs that took the worded gold lines of one or two characters lost from 15 to 9 of 93 (10 to
    # 2 with the layout model) and added no reading where no gold line is (41 and 44, before and after); below 0.9 all
    # three read one where none is. Never on more lettering (`_on_lettering`): on the test volume all three read alike
    # two characters of a longer line, a small white area in its lettering.
    SHORT_LINE_KINDS = ("bubble", "dark-bubble", "text-on-page", "text-on-dark")  # closed (the detector or the model)
    SHORT_LINE_CONFIDENCE = 0.95
    SHORT_LINE_UNANIMOUS_CONFIDENCE = 0.9
    SHORT_LINE_ON_LETTERING = 0.5  # ... and never on another region's lettering (`_on_lettering`): a piece of its line
    SHORT_LINE_PIECES = 3  # dark pieces per character at most: a glyph and a mark, never a face
    _SHORT_LINE_LEAD = re.compile(r"[ぁ-ゖ㐀-䶿一-鿿]")  # a hiragana or a kanji ...
    _SMALL_KANA = frozenset("ぁぃぅぇぉっゃゅょゎゕゖ")  # ... but not a small kana (a gasp or a fragment)

    @classmethod
    def _on_lettering(cls, r: TextRegion, among: Sequence[TextRegion]) -> bool:
        """Whether *r*'s lettering lies on more lettering of another region of *among* (`SHORT_LINE_ON_LETTERING` of
        its text box or more inside a text box at least twice as large): then it is a piece of a longer line, which all
        the readers may read alike. (The other detector's region of the same lettering is about as large.)"""
        x0, y0, x1, y1 = r.text_box
        area = max(1, (x1 - x0) * (y1 - y0))
        for q in among:
            qx0, qy0, qx1, qy1 = q.text_box
            if (q is not r and (qx1 - qx0) * (qy1 - qy0) >= 2 * area
                    and (max(0, min(x1, qx1) - max(x0, qx0)) * max(0, min(y1, qy1) - max(y0, qy0))
                         >= cls.SHORT_LINE_ON_LETTERING * area)):
                return True
        return False

    @classmethod
    def _short_line(cls, r: TextRegion, text: str, confidence: float, pieces: int, unanimous: bool = False) -> bool:
        """Whether a one- or two-character reading of *r* is a short line of dialogue (see above): read with
        `SHORT_LINE_CONFIDENCE` or more (`SHORT_LINE_UNANIMOUS_CONFIDENCE` when all the readers read it, *unanimous*)
        in a region of one of `SHORT_LINE_KINDS`, led by a hiragana (not a small one) or a kanji, all of it standard
        Japanese, from at most `SHORT_LINE_PIECES` dark pieces a character."""
        bar = cls.SHORT_LINE_UNANIMOUS_CONFIDENCE if unanimous else cls.SHORT_LINE_CONFIDENCE
        return (1 <= len(text) <= 2 and r.kind in cls.SHORT_LINE_KINDS and confidence >= bar
                and bool(cls._SHORT_LINE_LEAD.match(text)) and text[0] not in cls._SMALL_KANA
                and japanese_share(text) == 1.0 and pieces <= cls.SHORT_LINE_PIECES * len(text))

    def _translate_regions(self, regions: list[TextRegion], report: ProgressFn, fill: PageFill | None = None,
                           cancel: threading.Event | None = None, on_slow: SlowFn | None = None,
                           unit_box: Box | None = None, reuse: bool | None = True,
                           stream: LineStream | None = None) -> str:
        """Translate the regions to translate (one request for all of them, in reading order), spell them as the
        series sheet spells (`terms.spelt_right`, as the backlog spells its replies: a name or term the model
        wrote another way near enough, no model request), check and tighten the translations, and set the regions'
        texts, statuses and flags; "" or the Message of what went wrong. Lines the reply left without a usable
        translation (missing, empty, the Japanese copied) are asked for again, a few consecutive ones at a time with
        their neighbours as context, then each on its own (`ask_for_missing`); so are all of them when the request
        failed with an error that another request may not repeat (`worth_asking_again`), and the error is what comes
        back only when that does not translate them all. With *fill*, each translation is lettered as the translator
        hands it over (when it can, `takes_items`), and the final ones (some respelt, some changed by `tighten`) are
        settled on the page afterwards. Only these fresh translations are respelt: a page's translations from the
        cache are never changed here. With *cancel*, `Cancelled` before the request, during it (a translator that
        takes ``cancel``) and after it; once the reader turned away from the page (`turn_away`), the lines answered
        by then are set first, as the page done whole would have set them (`_keep_answered`). A short line the book or its series translated before is not sent: it takes
        that translation, held to the series sheet as it is now (`linememo.plan_for`), and what the model answers is
        kept, respelt, for the lines to come; *reuse* False asks every line and keeps the answers ("Translate again"),
        None neither reuses nor keeps. Once the translations are final, one whose Japanese lettering set a part larger
        than the rest (`TextRegion.size_mix`) gets the part of it to set larger (`_locate_large`: requests beside the
        page's, its words never changed). With *stream* (`streaming.LineStream`: the unit's lines sent as they were
        read), the request is made through it: the runs it sent that the request begins with stand, the rest are
        taken back and asked now - the same requests, answers handed over in the same order, the same pairs."""
        todo = [r for r in regions if r.status == "untranslated"]
        if not todo:
            if stream is not None:
                stream.discard("no line")  # (nothing to translate after all: what it sent goes back)
            return ""
        if self.translator is None:
            return Message("pipeline.no_translator")
        check_cancel(cancel)
        texts = [r.source_text for r in todo]
        # the room of each translation (`translation_room`), from the regions as they are now, before a draft's erase
        # cuts a mask back: measured before the request for a translator that puts it in its request (`uses_room`),
        # else while the model writes (on the drafts' thread, before the drafts) or once it has answered - the same
        # rooms on the regions either way
        later = not uses_room(self.translator)
        sizing = [(r, (room_mask(r).copy() if later else room_mask(r), r.letter_box or r.text_box, r.source_text,
                       self.settings,
                       r.kind, r.x0, r.y0, self.suggested_font, direction_of(r))) for r in todo]
        measured = [False]

        def measure_rooms() -> None:
            for r, args in sizing:
                check_cancel(cancel)
                r.room = translation_room(*args)
            measured[0] = True

        if not later:
            measure_rooms()
        meta = facts_of(todo, [(r.unit, unit_box) for r in todo])  # with the page, a sentence going on
        report(Message("pipeline.stage_translating", bubbles=len(texts),
                       translator=str(getattr(self.translator, "name", "translator"))))
        call: dict[str, Any] = cancel_args(self.translator.translate_page, cancel, on_slow)
        extra = dict(call)
        on_item: Callable[[int, str], None] | None = None
        # the lines the model answered so far (as handed over, by index into *todo*): kept should the reader turn away
        # from the page before its end (`turn_away`, `_keep_answered`)
        answered: dict[int, str] = {}
        settled: set[int] = set()  # (those of them asked again for a bare romanisation: final as they are)

        def reasked(index: int, text: str) -> None:
            answered[index] = text
            settled.add(index)

        def final_line(index: int, text: str) -> str | None:
            """(a page finished region by region, `PageFill.finishing`) The line the model just handed over for
            *index* as the page will keep it - spelt as the sheet spells it (a reused line as it is) and its marks
            balanced, as below -, or None where that is not known yet: no real translation, a bare romanisation that is
            asked for again, or a region with a part set larger (`_locate_large`, once all are answered)."""
            r = todo[index]
            if r.size_mix is not None or not text:
                return None
            if _base.REASK_ROMANISED and _base.bare_romanisation(texts[index], text):
                return None
            out = text if index in plan.served else spelt_right(self.check_sheet(), texts[index], text,
                                                                str(meta[index].get("speaker", "")))
            out = self.tighten([{"text": out}])[0]
            return out if out and self.real_translation(r.source_text, out) else None

        if fill is not None and takes_items(self.translator):
            def on_item(index: int, text: str) -> None:
                if 0 <= index < len(todo):
                    answered[index] = text
                    final = final_line(index, text) if fill.finishing else None
                    if final is not None:
                        fill.final_text(todo[index], final)  # (finished for good as soon as it may be)
                    else:
                        fill.draft(todo[index], text)

            extra["on_item"] = on_item
        # the earlier pairs the page's request computed, as its translator says (a joined run as one pair, the
        # answers as the model wrote them): what the pairs that only grow take, so that the next page's first prompt
        # extends this page's last one (`_base.grown_pairs`)
        computed: list[tuple[str, str]] | None = [] if _base.tells_computed(self.translator) else None
        if computed is not None:
            extra["computed"] = computed
        plan = linememo.plan_for(self, texts, meta, todo, serve=bool(reuse), learn=reuse is not None)
        if stream is not None and not plan.asked:
            stream.discard("every line reused")  # (nothing is asked, and what it sent goes back)
            stream = None
        # (the unit's lines sent as they were read: the request is made through the stream)
        translate = stream.translate_page if stream is not None else self.translator.translate_page

        def ask() -> tuple[list[str], Message | str, bool]:
            """The model asked (the lines reused filled in): its translations, what went wrong, and whether that
            ends the page's translation here."""
            failure: Message | str = ""
            try:
                outputs = plan.ask(translate, self.context_pairs(), self.premises(),
                                   meta=meta if any(meta) else None, **extra)
            except TranslationError as e:
                failure = message_of(e)
                if not worth_asking_again(failure) and not plan.served:
                    return [], failure, True
                outputs = []  # every line is asked for again below, a few at a time
                if computed is not None:
                    computed.clear()  # (none of its answers is taken: the lines asked again come after)
            check_cancel(cancel)
            outputs = plan.fill(outputs)  # (the lines reused in their places)

            def usable(i: int, text: str) -> bool:
                return bool(text) and self.real_translation(texts[i], text)

            missing = [i for i in range(len(todo)) if not usable(i, outputs[i])]
            if missing and (not failure or worth_asking_again(failure)):
                again = ask_for_missing(self.translator, texts, outputs, usable, context=self.context_pairs(),
                                        notes=self.premises(), meta=meta, call_args=call, cancel=cancel,
                                        on_error=worth_asking_again, on_item=on_item)
                outputs = again.texts
                check_cancel(cancel)
            if _base.REASK_ROMANISED:  # a short kana line answered with its romaji alone: asked once more, with its
                # neighbours (a reused line was looked at when first answered)
                outputs = plan.served_back(ask_again_romanised(
                    self.translator, texts, plan.unserved(outputs), context=self.context_pairs(),
                    notes=self.premises(), meta=meta, call_args=call, cancel=cancel, on_answer=reasked)[0])
            return outputs, failure, False

        work: PageWork | None = getattr(_ON_SHOW, "work", None)
        if (work is not None and work.gate is not None and plan.asked and not (stream is not None and stream.gated)
                and not work.gate.on_show(cancel)):
            # (a page on show whose frame is not the viewer's any more - it changed, the follow ended: `PageGate` -
            # asks the model nothing; its job puts back what it did. A stream that sent a line asked it before that)
            check_cancel(cancel)
            raise Cancelled()
        if stream is not None:
            stream.gate_passed()
        if later and fill is not None and DRAFTS_BESIDE:
            fill.beside(measure_rooms)  # (while the model writes; before the drafts, which may cut a mask back)
        def keep(cancelled: BaseException) -> None:
            """(the page cancelled) What was answered by then kept, when the reader turned away (`turn_away`)."""
            if isinstance(cancelled, Cancelled) and keeps_answered(cancel) and computed is not None:
                self._keep_answered(todo, texts, meta, plan, answered, computed, settled)

        try:
            outputs, failure, stop = ask()
        except BaseException as e:
            if fill is not None:
                fill.wait(drop=True)  # (nothing of the page is lettered after it stopped)
            keep(e)
            raise
        answered.update({i: out for i, out in enumerate(outputs) if out})  # (every line, should it be cancelled below)
        try:
            if fill is not None:
                fill.wait()  # the drafts lettered, and the rooms measured beside them: the regions as they are kept
            if not measured[0]:
                measure_rooms()
        except BaseException as e:
            keep(e)
            raise
        if stop:
            return failure
        sheet = self.check_sheet()  # spelt as the series sheet spells, as the backlog's replies are; a reused
        # line was held to the sheet already (`linememo.held_to`), and the memo keeps the answers as spelt here
        outputs = [out if i in plan.served else spelt_right(sheet, texts[i], out, str(meta[i].get("speaker", "")))
                   for i, out in enumerate(outputs)]
        entries = [{"ja": r.source_text, "text": out, "mask": r.mask, "kind": r.kind, "anchor": r.letter_box or r.text_box,
                    "x0": r.x0, "y0": r.y0, "meta": region_meta(r), "confidence": r.ocr_confidence,
                    "direction": direction_of(r)}
                   for r, out in zip(todo, outputs)]
        outputs = self.tighten(entries)
        try:
            flags = self.review(entries, outputs, cancel=cancel)  # (stopped there, nothing of the page is kept ...)
        except BaseException as e:
            keep(e)  # (... but what was answered, when the reader turned away)
            raise
        pairs: list[tuple[str, str]] = []
        asked: list[tuple[str, str]] = []  # (the lines the model was asked: what its request's history holds of them)
        sent = set(plan.asked)
        for i, (r, out, fl) in enumerate(zip(todo, outputs, flags)):
            if out and self.real_translation(r.source_text, out):
                r.translated_text = out
                r.status = "translated"
                r.flags = list(fl)
                pairs.append((r.source_text, out))
                if i in sent:
                    asked.append((r.source_text, out))
            else:
                r.status = "untranslated"
        if computed is not None:  # (the pairs as the request computed them, the lines filled by asking again after)
            asked = _base.grown_pairs(computed, asked, self._takes_pair)
        # the part of each final translation to set larger where its lettering had one (the words stay as they are;
        # cancelled here, nothing of the page is kept, as in the review, but what `keep` keeps)
        try:
            self._locate_large(todo, asked if grows_context(self.translator) else pairs, cancel, on_slow)
        except BaseException as e:
            keep(e)
            raise
        plan.learn_regions(todo)  # (kept for the lines to come; saved with the page)
        if pairs and self._context.maxlen:
            self._context.append(pairs)
            # a line reused without a request (`linememo`) is not in the request's history: left out here too, so that
            # the next page's prompt extends this page's last one
            self._grown.extend(asked)
        if fill is not None:  # (also when cancelled by now: a draft's erase may cut a region's mask back, as stored)
            fill.settle(todo)
        if failure and any(r.status != "translated" for r in todo):
            return failure  # the request failed and asking again did not make up for it all
        return ""

    def _keep_answered(self, todo: list[TextRegion], texts: list[str], meta: list[dict[str, Any]], plan: Any,
                       answered: dict[int, str], computed: list[tuple[str, str]],
                       settled: set[int] | frozenset[int] = frozenset()) -> list[TextRegion]:
        """(`_translate_regions`, the reader turned away from the page: `turn_away`; a translator that hands its lines
        over one by one and says what its prompts computed: PLaMo) The lines of *todo* the model answered by then
        (*answered*, by index; the lines reused from the book, *plan*'s, among them) set as the page done whole sets
        them: spelt as the series sheet spells, tightened and reviewed (never cancelled: a few milliseconds), kept for
        the lines to come, and the history grown with them as the request computed them (*computed*), so that it
        holds what was translated and the next prompt extends the last one. Left untranslated, and asked again when
        the page comes again: a line not answered, one whose answer is no translation or its bare romanisation (asked
        again with its neighbours on a page done whole) not yet asked again (*settled*: those asked again, whose answer
        is final as it is), and one whose lettering set a part larger (that part is asked for beside the page, once
        its lines are final). The regions kept."""
        sheet = self.check_sheet()
        at: list[int] = []
        for i in sorted(answered):
            r, text = todo[i], answered[i]
            if r.size_mix is not None or not text or not self.real_translation(texts[i], text):
                continue
            if (i not in plan.served and i not in settled and _base.REASK_ROMANISED
                    and _base.bare_romanisation(texts[i], text)):
                continue
            at.append(i)
        kept: list[TextRegion] = []
        pairs: list[tuple[str, str]] = []
        asked: list[tuple[str, str]] = []
        if at:
            outs = [answered[i] if i in plan.served else spelt_right(sheet, texts[i], answered[i],
                                                                     str(meta[i].get("speaker", "")))
                    for i in at]
            entries = [{"ja": todo[i].source_text, "text": out, "mask": todo[i].mask, "kind": todo[i].kind,
                        "anchor": todo[i].letter_box or todo[i].text_box, "x0": todo[i].x0, "y0": todo[i].y0,
                        "meta": region_meta(todo[i]), "confidence": todo[i].ocr_confidence,
                        "direction": direction_of(todo[i])}
                       for i, out in zip(at, outs)]
            outs = self.tighten(entries)
            flags = self.review(entries, outs)
            sent = set(plan.asked)
            for i, out, fl in zip(at, outs, flags):
                r = todo[i]
                if out and self.real_translation(r.source_text, out):
                    r.translated_text, r.status, r.flags, r.large = out, "translated", list(fl), None
                    kept.append(r)
                    pairs.append((r.source_text, out))
                    if i in sent:
                        asked.append((r.source_text, out))
        for r in todo:
            if not any(r is k for k in kept):
                r.status = "untranslated"
        if not kept:
            return []
        asked = _base.grown_pairs(computed, asked, self._takes_pair)
        plan.learn_regions(todo)  # (the kept ones: saved with the page)
        if self._context.maxlen:
            self._context.append(pairs)
            self._grown.extend(asked)
        return kept

    def review(self, entries: list[dict[str, Any]], texts: Sequence[str], *,
               cancel: threading.Event | None = None) -> list[list[str]]:
        """The flags each translation gets for the reader (`taslation.review.REASONS`): set under the readable
        size, missing a rendering from the sheet, far longer or shorter than the Japanese, the OCR unsure. Once
        *cancel* is set, `Cancelled` before the next one is measured (nothing is kept of a review)."""
        s = self.settings
        sheet = self.check_sheet() if s.enforce_terms else None
        out: list[list[str]] = []
        for e, t in zip(entries, texts):
            check_cancel(cancel)
            t = str(t or "")
            if not t:
                out.append([])
                continue
            size = (self.set_size(e["mask"], t, e["kind"], e["anchor"], e["x0"], e["y0"], _tag(e), e.get("direction", ""))
                    if s.readable_font_size else 0)
            meta = dict(e.get("meta") or {})
            out.append(flags_for(str(e.get("ja", "")), t, size, s, sheet, str(meta.get("speaker", "")),
                                 float(e.get("confidence", 1.0))))
        return out

    def set_size(self, mask: np.ndarray, text: str, kind: str, anchor: Box, x0: int, y0: int, tag: str = "",
                 direction: str = "") -> int:
        """Font size *text* would be set at in a region (its mask, kind and lettering box in page coordinates;
        *tag* is the reader's kind, which chooses the lettering; *direction* its text direction: turned a quarter,
        the mask turned; stacked, the size of its columns; Auto, in a bubble, the room its lettering takes by
        ``fit_tries``, `typeset.fitted_frame`)."""
        s = self.settings
        if not text:
            return 0
        local = (anchor[0] - x0, anchor[1] - y0, anchor[2] - x0, anchor[3] - y0)
        if direction in QUARTER_TURNS:
            mask = np.ascontiguousarray(mask.T)
            local = (local[1], local[0], local[3], local[2])
        if direction == "stacked":
            on_page = kind in ("text", "text-dark")
            centre = ((local[0] + local[2]) / 2.0, (local[1] + local[3]) / 2.0) if on_page else None
            size = layout_stacked(mask, text, self.lettering_for(text, tag), s.min_font_size, s.max_font_size,
                                  s.line_spacing, False, centre).size
        else:
            size = self._size_in(mask, text, kind, local, (x0, y0), anchor, tag, direction)
        if float(s.text_scale) < 1.0 and size:  # set smaller by the lettering size (`_scaled_top`)
            size = max(s.min_font_size, round(size * float(s.text_scale)))
        return size

    def _size_in(self, mask: np.ndarray, text: str, kind: str, local: Box, corner: tuple[int, int], anchor: Box,
                 tag: str, direction: str) -> int:
        """`set_size` set across (*local*: the lettering box in the mask's frame): the size `layout_text` gives with
        the set tries of ``fit_tries``, or, for a bubble with an Auto direction, the size in the room
        `typeset.fitted_frame` takes (the mask turned, or grown over the outline)."""
        s = self.settings
        lettering = self.lettering_for(text, tag)
        on_page = kind in ("text", "text-dark")

        def fit_in(m: np.ndarray, a: Box, sets: Sequence[str]) -> Any:
            h, c, first = tried(sets)
            return layout_text(m, text, lettering, s.min_font_size, s.max_font_size, s.line_spacing, False, None,
                               on_page, a, h, c, "", first)

        tries = s.fit_tries
        size = fit_in(mask, local, tries).size
        probe = TextRegion(corner[0], corner[1], corner[0] + mask.shape[1], corner[1] + mask.shape[0], mask, anchor,
                           kind=kind)
        frames = frames_for(probe, text, s.target_language, tries) if not direction else ()
        if not frames:
            return size

        def sized(frame: str, sets: Sequence[str]) -> tuple[int, bool, bool]:
            m, a = mask, local
            if frame == "turn":
                m, a = np.ascontiguousarray(mask.T), (local[1], local[0], local[3], local[2])
            elif frame == "overrun":
                grown = overrun_region(probe)
                d = probe.x0 - grown.x0
                m, a = grown.mask, (local[0] + d, local[1] + d, local[2] + d, local[3] + d)
            fit = fit_in(m, a, sets)
            return fit.size, fit.hyphens > 0, fit.split + fit.whole > 0

        frame = fitted_frame(tries, sized, s.readable_font_size, s.min_font_size, frames)
        return sized(frame, tries)[0] if frame else size

    def tighten(self, entries: list[dict[str, Any]]) -> list[str]:
        """The translations of *entries* (per bubble "text", "" when there is none) as they are set: stray emphasis
        markers (an asterisk without its pair) dropped. Nothing is asked of the model: a line too long for its bubble
        is set smaller (down to ``min_font_size``) and flagged (`review`); one that misses a rendering of the series
        sheet is flagged too."""
        return [balance_marks(str(e.get("text", ""))) for e in entries]

    def large_part(self, source: str, mix: Any, translation: str, facts: dict[str, Any] | None = None,
                   context: Sequence[tuple[str, str]] = (), notes: str | None = None,
                   cancel: threading.Event | None = None, on_slow: SlowFn | None = None,
                   lock: Any = None) -> tuple[int, int, float] | None:
        """The part of *translation* to set larger, as (start, end, ratio): the counterpart of the part of the Japanese
        *source* its lettering set larger (*mix*, a `size_mix.SizeMix`), found as `locate_large.locate` finds it, the
        translation never changed. None when there is nothing to look for (no *mix*, ``size_emphasis`` off, a
        translator that cannot be asked beside a page: no ``translate_aside``) or nothing was found. Its requests start
        from the pairs *context* with the premises *notes* (the page's, `premises`, when None) and stop as a page's
        request does (*cancel* set: `Cancelled`); a request that fails ends the look with nothing found. A part the
        book translated before as a short line of its own is not asked for (`linememo`, with the facts *facts* of the
        region, `region_meta`; under *lock* when given), and
        nothing is kept of any answer. Counted in `large_tally`."""
        if mix is None or not getattr(self.settings, "size_emphasis", True) or not translation.strip():
            return None
        aside = getattr(self.translator, "translate_aside", None)
        if aside is None:
            return None
        notes = self.premises() if notes is None else notes
        call = cancel_args(aside, cancel, on_slow)
        pairs = list(context)
        facts = {"speaker": str((facts or {}).get("speaker", "") or ""), "kind": str((facts or {}).get("kind", "") or "")}
        asked = [0]

        def ask(text: str) -> str:
            check_cancel(cancel)
            asked[0] += 1
            try:
                return str(aside(text, pairs, notes, **call) or "")
            except TranslationError:
                raise _NoAnswer() from None

        def known(part: str) -> str | None:
            key = linememo.material(part, facts)
            if key is None:
                return None
            with lock if lock is not None else nullcontext():
                lines = linememo.held_lines(self)
                entry = (lines.find(linememo.scope(self.translator, self.settings.target_language), key)
                         if lines is not None else None)
            if entry is None:
                return None
            return linememo.held_to(entry.text, part, self.check_sheet(), facts["speaker"]) or None

        t0 = time.perf_counter()
        try:
            found = locate_large.locate(source, (mix.start, mix.end), translation, ask, known)
        except _NoAnswer:
            found = locate_large.Located(None, "", asked[0])
        self.large_tally.add(found, (time.perf_counter() - t0) * 1000.0)
        if found.at is None:
            return None
        return locate_large.checked(translation, (found.at[0], found.at[1], float(mix.ratio)))

    def _locate_large(self, regions: Sequence[TextRegion], page_pairs: Sequence[tuple[str, str]],
                      cancel: threading.Event | None = None, on_slow: SlowFn | None = None) -> None:
        """Each of *regions* just translated gets the part of its translation to set larger (`TextRegion.large`,
        `large_part`) where its Japanese lettering had one (`TextRegion.size_mix`); the others none. The requests start
        from the pairs the next page's request would (*page_pairs*: this page's, after the pages' before it, read
        without cutting them: `context_pairs` does that for the next page as it would have)."""
        for r in regions:
            r.large = None
        mixed = [r for r in regions if r.status == "translated" and r.size_mix is not None and r.translated_text]
        if not mixed or not getattr(self.settings, "size_emphasis", True):
            return
        if grows_context(self.translator):
            context = [*self._grown, *page_pairs]
        else:
            context = [pair for page in self._context for pair in page]
            context = [*context, *page_pairs][-40:]
        notes = self.premises()
        for r in mixed:
            r.large = self.large_part(r.source_text, r.size_mix, r.translated_text, region_meta(r), context, notes,
                                      cancel, on_slow)

    def _cacheable(self, regions: list[TextRegion]) -> bool:
        """A page with a genuine translation goes to the cache, marked while a bubble lacks one (`_store_regions`).

        One read without the OCR engine, or without any translation, must be looked at again next time.
        """
        return self.ocr is not None and any(r.status == "translated" for r in regions)

    def _store_regions(self, unit: fp.PageUnit, regions: list[TextRegion]) -> None:
        """*regions*' translations stored as the cached page of *unit*; read on a frame (`_read_on`), each line gets its
        lettering mask and lock (`_mask_record`)."""
        if self.cache is None:
            return
        rgb = getattr(_READ_FRAME, "rgb", None)
        bubbles: list[CachedBubble] = []
        grey_once: list[np.ndarray | None] = [None]
        for r in regions:
            if r.status != "translated":
                continue
            poly = [unit.normalize((int(x) + r.x0, int(y) + r.y0, int(x) + r.x0, int(y) + r.y0))[:2]
                    for x, y in mask_polygon(r.mask)]
            bubbles.append(CachedBubble(box=unit.normalize(r.bbox), text=r.translated_text, poly=poly, flags=list(r.flags),
                                        note=r.reader_note, angle=r.angle, reused=r.reused,
                                        large=locate_large.checked(r.translated_text, r.large), joined=r.joined,
                                        sfx=r.tag == "sfx", kept=r.kept, hand=r.hand,
                                        layers=self._mask_record(rgb, unit, r, grey_once)))
        page = CachedPage(fingerprint=unit.fingerprint, aspect=unit.aspect, bubbles=bubbles, seq=-1,
                          incomplete=any(r.status == "untranslated" for r in regions))
        page = self.cache.add(page)
        self.last_seq = page.seq
        work: PageWork | None = getattr(_ON_SHOW, "work", None)
        if work is not None:
            work.stored.append((unit.fingerprint, unit.aspect))  # (a page unit read anew and stored: `PageWork`)
        self._save_store("cache", self.cache)

    def _mask_record(self, rgb: np.ndarray | None, unit: fp.PageUnit, region: TextRegion,
                     grey_once: list[np.ndarray | None]) -> dict[str, Any] | None:
        """The lettering mask and lock of *region* on the frame *rgb* (`render.layerdraw.mask_record`: what a
        translation file made later holds of it, `taslation.layers`), *grey_once* holding the page's grey once made;
        None without a frame, or where it cannot be made (the line is stored without it)."""
        if rgb is None:
            return None
        h, w = rgb.shape[:2]
        x0, y0, x1, y1 = unit.box
        box = (max(0, x0), max(0, y0), min(w, x1), min(h, y1))
        if box[2] - box[0] < 2 or box[3] - box[1] < 2:
            return None
        try:
            if grey_once[0] is None:
                grey_once[0] = layerdraw.grey(rgb[box[1]:box[3], box[0]:box[2]])
            return layerdraw.mask_record(rgb, region, box, is_dark(region), self.settings.dark_threshold,
                                         grey_once[0])
        except Exception:  # (a line is stored all the same: the file made from it lacks the mask)
            logging.getLogger(__name__).exception("the lettering mask of a region could not be recorded")
            return None

    def _placed_layers(self, rgb: np.ndarray, unit: fp.PageUnit, cb: CachedBubble,
                       grey_once: list[np.ndarray | None]) -> layerdraw.Placed | None:
        """A cached line's layers from a translation file placed on this page (`layerdraw.placed`: registered where
        both its lock and this page's are sure), for its erase and its lettering (`_layer_erase`, `_layer_lettering`);
        None for a line with none - every line made here, so that a page with no imported layers never comes here."""
        if not (cb.layers and cb.origin.startswith(IMPORT_ORIGIN)):
            return None
        h, w = rgb.shape[:2]
        x0, y0, x1, y1 = unit.box
        content = (max(0, x0), max(0, y0), min(w, x1), min(h, y1))
        if content[2] - content[0] < 8 or content[3] - content[1] < 8:
            return None
        try:
            if grey_once[0] is None:
                grey_once[0] = layerdraw.grey(rgb[content[1]:content[3], content[0]:content[2]])
            return layerdraw.placed(grey_once[0], cb.layers, cb.box, content, bool(cb.seal) and cb.seal == seal_of(cb),
                                    cb.text)
        except Exception:  # (the line is shown as any cached line is)
            logging.getLogger(__name__).exception("a translation file's layers could not be placed")
            return None

    def _layer_erase(self, out: np.ndarray, region: TextRegion, style: RegionStyle | None
                     ) -> tuple[int, int, int] | None:
        """*region*'s lettering taken away on *out* where a translation file gave its mask (`TextRegion.layers`), in
        place, and the colour its translation is lettered against; None (nothing changed: the erase goes on as for
        any region) without a mask, or where none of these holds. The hole is the file's (the area the writer erased)
        placed as the mask was, else the mask as placed grown into the ground (`layerdraw.Placed`,
        `layerdraw.grown_hole`). A plain fill where the person chose one (`RegionStyle.erase` "fill"), or where the
        ground round the hole is flat (`layerdraw.flat_colour`); on a sure grey tone the tile rebuilt from this page's
        own ring (`render.tone.fill`); else the file's erase layer, only where the mask's placement was trusted: a
        tile TASlation wrote refitted to this page's ring (`layerdraw.refit_tile`), another drawn as it is inside the
        hole (`layerdraw.draw_item`). Over either tile the lines the file's layer carries are drawn where the
        placement was trusted (`_layer_lines`)."""
        lay: layerdraw.Placed | None = region.layers
        if lay is None or lay.hole is None:
            return None
        hole = lay.frame_hole(out.shape)
        if hole is None or not hole.any():
            return None
        scale = pagescale.of(region)
        if lay.grow:
            hole = layerdraw.grown_hole(out, hole, scale)
        ground = own_erase.round_colour(out, hole, scale)
        if style is not None and style.erase == "fill":
            colour = ink_rgb(style.erase_colour) or ground
            own_erase.paint_flat(out, hole, colour)
            analysis.acted(region, "layer_fill")
            return colour
        flat = layerdraw.flat_colour(out, hole, scale)
        if flat is not None:
            own_erase.paint_flat(out, hole, flat)
            analysis.acted(region, "layer_flat")
            erase_route.begin(region).way = "fill"
            return flat
        if tone.fill(out, hole, scale):
            tone.last()
            analysis.acted(region, "layer_tile_own")
            self._layer_lines(out, region, lay, hole)
            erase_route.begin(region).way = "tone"
            return ground
        item = line_layers.layer(lay.record, "erase")
        if item is None or not lay.place.trusted:
            return None
        box = layerdraw.moved_box(layerdraw.box_px(item["box"], lay.content), lay.place, lay.crop, lay.content)
        if layerdraw.refit_tile(out, hole, item, box, scale):
            analysis.acted(region, "layer_tile_stored")
            self._layer_lines(out, region, lay, hole)
            erase_route.begin(region).way = "tone"
            return ground
        if layerdraw.draw_item(out, item, box, hole):
            analysis.acted(region, "layer_erase")
            erase_route.begin(region).way = "file"
            return ground
        return None

    @staticmethod
    def _layer_lines(out: np.ndarray, region: TextRegion, lay: layerdraw.Placed, hole: np.ndarray) -> None:
        """The lines a file's erase layer carries over its tile (`layerdraw.stored_lines`: the lines the writer's
        inpainting drew in the hole on a tone) drawn on *out* over the tile just laid in *hole*, at the layer's box as
        the mask was placed, only where that placement was trusted: a line drawn a little off would be one the page
        does not have, where the tile alone leaves a gap."""
        item = line_layers.layer(lay.record, "erase")
        if item is None or not lay.place.trusted:
            return
        lines = layerdraw.stored_lines(item)
        if lines is None:
            return
        box = layerdraw.moved_box(layerdraw.box_px(item["box"], lay.content), lay.place, lay.crop, lay.content)
        if layerdraw.draw_item(out, lines, box, hole):
            analysis.acted(region, "layer_lines")

    def _layer_lettering(self, image: Image.Image, region: TextRegion, text: str) -> Lettered | None:
        """*text* lettered from the lettering layer a translation file gave its region (`TextRegion.layers`), drawn at
        its box as the mask was placed (`layerdraw.draw_item`), while the line is as the file had it (its seal holds
        and *text* is its text); None otherwise (the program letters it itself)."""
        lay: layerdraw.Placed | None = region.layers
        if lay is None or not lay.intact or text != lay.text:
            return None
        item = line_layers.layer(lay.record, "lettering")
        if item is None:
            return None
        box = layerdraw.moved_box(layerdraw.box_px(item["box"], lay.content), lay.place, lay.crop, lay.content)
        page = np.asarray(image.convert("RGB")).copy()
        if not layerdraw.draw_item(page, item, box):
            return None
        image.paste(Image.fromarray(page))
        analysis.acted(region, "layer_lettering")
        lines = max(1, text.count("\n") + 1)
        return Lettered(max(1, int(round((box[3] - box[1]) / lines * 0.8))), (), "")

    def _keep_layers(self, result: PageResult) -> None:
        """The layers the render made for a translation file (`TextRegion.made_layers`: a tone's tile the program's
        own erase drew; the calls that drew the lettering of a region the person formatted as drawn, `layers.DRAWN`,
        from which the export makes its layer) kept with each region's cached line (`CachedBubble.layers`, found as
        `set_translation` finds it), the page saved where one changed; never on a line a file brought that is still as
        it came (its own layers stand). Nothing is traced or fitted here. Every lettering of a line formatted as drawn
        records its calls (`_set_text`: references, nothing drawn twice), whatever brought the page - read afresh, from
        the cache, an edit, a paste -, so the calls kept are those of the lettering as last drawn, also after a change
        the line's text and formatting do not show (the series sheet's lettering, the sizes); where they are as kept
        nothing is saved (about 0.7 ms a line on the processor)."""
        made = [r for r in result.regions if r.made_layers]
        if self.cache is None or not made:
            return
        changed: dict[str, CachedPage] = {}
        for r in made:
            got, r.made_layers = r.made_layers, None
            if r.unit >= len(result.units):
                continue
            unit = result.units[r.unit]
            page = changed.get(unit.fingerprint) or self._page_for(unit)
            nbox = unit.normalize(r.bbox)
            best = max(page.bubbles, key=lambda b: box_iou(b.box, nbox), default=None)  # type: ignore[arg-type]
            if best is None or box_iou(best.box, nbox) < self.settings.match_min_iou:  # type: ignore[arg-type]
                continue
            if best.origin.startswith(IMPORT_ORIGIN) and best.seal and best.seal == seal_of(best):
                continue
            content = unit.box
            record = best.layers
            try:
                if "erase" in got:
                    found, found_box, *lines = got["erase"]
                    item = layerdraw.erase_item(found, found_box, content, lines[0] if lines else None)
                    record = line_layers.with_layer(record, item, "erase")
                if "lettering" in got:
                    calls, text, style = got["lettering"]
                    kept = recorder.to_json(calls)
                    if text == best.text:
                        drawn = None if kept is None else {"for": line_layers.made_for(text, style),
                                                           "content": [int(v) for v in content], **kept}
                        record = line_layers.with_layer(line_layers.with_drawn(record, drawn), None, "lettering")
            except Exception:  # (the line is kept without the layer)
                logging.getLogger(__name__).exception("a region's layer could not be made")
                continue
            record = line_layers.checked(record)
            if record != best.layers:
                best.layers = record
                changed[unit.fingerprint] = page
        for page in changed.values():
            self._save_page(page.fingerprint, page.aspect, page.bubbles, page.incomplete or page.seq < 0)

    def _apply_cached(self, unit: fp.PageUnit, page: CachedPage, live: list[TextRegion],
                      rgb: np.ndarray, areas: Sequence[BookArea] = ()) -> list[TextRegion]:
        """Attach cached translations to live bubbles (or rebuild bubbles from cached geometry - a paragraph the reading
        joined, a line a translation file placed by its mask -, each given the reader's facts and formatting at its box
        as `_annotate` gives a detection them: `_note_at`, `_take_note`); a cached bubble
        mostly inside one of *areas* (ignored on every page: `_areas_of`) is not drawn, its translation kept. A live
        region's spare (`TextRegion.spare`, the classical region of its bubble: `_one_region_each`) is matched as a
        region of its own, as before the two were one: the one of them that matches is drawn, the other goes; where
        neither does and both are to be read, the region holds its spare as on a page read afresh."""
        s = self.settings
        height, width = rgb.shape[:2]
        scale = self.page_scale(rgb)
        holder = {id(r.spare): r for r in live if r.spare is not None}  # a spare's id -> the region holding it
        live = [q for r in live for q in (r, r.spare) if q is not None]
        used: set[int] = set()
        regions: list[TextRegion] = []
        scores = bubble_scores([[unit.normalize(r.bbox)] for r in live], [cb.box for cb in page.bubbles], s.match_min_iou)
        grey_once: list[np.ndarray | None] = [None]  # (the page's grey, made once for the lines with layers)
        notes: list[Any] = []  # (the reader's annotations of the unit, looked up once for the lines rebuilt)
        shown = [cb for cb in page.bubbles if not (areas and any(a.holds(cb.box) for a in areas))]
        for cb in shown:
            if cb.joined:  # a paragraph the reading made of pieces (`_prose`): the pieces the live page has are its own
                whole = unit.denormalize(cb.box)
                for i, q in enumerate(live):
                    if i not in used and _box_inter(q.text_box, whole) >= self.PROSE_PIECE * max(1, _box_area(q.text_box)):
                        used.add(i)
        for j, cb in enumerate(page.bubbles):
            if not any(cb is c for c in shown):
                continue
            best_i, best_iou = -1, 0.0
            for i, r in enumerate(live):
                if i in used or cb.joined:  # (a paragraph is no detection's: drawn as stored, never one piece's box)
                    continue
                score = scores[i][j]
                if score > best_iou:
                    best_i, best_iou = i, score
            if best_i >= 0 and best_iou > 0:
                r = live[best_i]
                r.spare = None  # (drawn from the cache: its spare goes, or stands on its own below)
                used.add(best_i)
            elif not (s.render_unmatched_cached or cb.joined or _placeable(cb)):
                continue  # nothing on the live page where the cache has a bubble: a stale detection, not drawn
                # (but a line a translation file placed by its lettering's mask: shown where the mask is)
            else:
                bx0, by0, bx1, by1 = unit.denormalize(cb.box)
                x0, y0 = max(0, bx0), max(0, by0)
                x1, y1 = min(width, bx1), min(height, by1)
                if x1 - x0 < 4 or y1 - y0 < 4:
                    continue
                box = (x0, y0, x1, y1)
                if cb.poly:
                    pts = [(unit.denormalize((px, py, px, py))[0] - x0, unit.denormalize((px, py, px, py))[1] - y0)
                           for px, py in cb.poly]
                    mask = polygon_mask(pts, x1 - x0, y1 - y0)
                else:
                    mask = np.full((y1 - y0, x1 - x0), 255, np.uint8)
                r = TextRegion(x0=x0, y0=y0, x1=x1, y1=y1, mask=mask, text_box=box, kind="cached", joined=cb.joined)
                # (no detection's: the reader's facts and formatting at its box, as a detection is given them)
                note = self._note_at(unit, r, notes)
                if note is not None:
                    _take_note(r, note)
            take_shape(r)  # (a model's region: it was read when it was translated)
            # (large lettering read in a bubble's paper: that bubble again, as the page read found it)
            shell = self._shell_of(rgb, r) if cb.hand else None
            if shell is not None:
                self._take_shell(r, shell)
            r.hand = cb.hand
            r.kept = cb.kept
            r.translated_text = cb.text
            r.status = "translated"
            r.from_cache = True
            _place(r, unit, scale)
            r.flags = list(cb.flags)
            r.reader_note = cb.note
            r.reused_text = cb.text if cb.reused else ""
            r.large = locate_large.checked(cb.text, cb.large)  # (the part set larger as it was: no request for it)
            r.angle, r.tilt = cb.angle, "set"  # (the slant it was lettered at: the cache's, never measured again)
            if shell is not None:  # (upright in the bubble and no sound word, as the page read set it)
                r.angle = 0.0
            elif cb.sfx and not r.tag:  # (a sound effect as the reading found it; the reader's kind, if any, stands)
                r.tag = "sfx"
            r.layers = self._placed_layers(rgb, unit, cb, grey_once)
            regions.append(r)
        known = [r for r in regions if r.status == "translated" and any(q.from_model for q in live)]
        # (the layout model's and the classical region of one bubble: one that a cached bubble's covers goes)
        left = [r for i, r in enumerate(live) if i not in used and not covered(r, known)]
        stays = {id(r) for r in left}
        for r in left:
            held = holder.get(id(r))
            if held is not None and id(held) in stays:
                continue  # (read with the region that holds it, if it is read)
            if r.spare is not None and id(r.spare) not in stays:
                r.spare = None
            r.status = "unmatched"
            regions.append(r)
        self._erase_only(regions)  # (its translation, if the cache has one, kept for when it is lettered again)
        self._take_dashes(rgb, regions)  # (as a page read now takes them: from its pixels alone)
        # (a page in colour: its lettering on the art stays as drawn, as a page read now would keep it)
        self._colour_kept(rgb, regions, unit.box, status="translated")
        self._order_read(rgb, unit.box, regions)  # (the translations among themselves, as a fresh page's)
        return regions

    def _note_at(self, unit: fp.PageUnit, region: TextRegion, notes: list[Any]) -> Any:
        """(`_apply_cached`) The reader's note (`annotations.RegionNote`) at the box of *region* in *unit*, matched as
        `_annotate` matches a detection's (`PageAnnotations.note_at`); None without one. *notes*: the unit's annotations
        looked up once (empty before the first call: looked up and kept there)."""
        if self.annotations is None:
            return None
        if not notes:
            notes.append(self.annotations.lookup(unit.fingerprint, unit.aspect, self.settings.fingerprint_max_distance))
        page = notes[0]
        if page is None or not page.notes:
            return None
        return page.note_at(unit.normalize(region.bbox), self.settings.match_min_iou)

    def _erase_or_plate(self, out: np.ndarray, region: TextRegion, quick: bool = False,
                        style: RegionStyle | None = None) -> tuple[int, int, int]:
        """*region* erased on the page *out* (`_erase`) for its translation to be lettered in its place, its paper's
        colour - or its original kept as drawn and its translation set on a plate beside it (`TextRegion.plate`,
        `render.plate`): a region kept so as it was read (`TextRegion.kept`: nothing erased, the colour of the ground
        round it), and lettering set on the page whose erase failed (`_erase_failed`) or whose inpainting the page's
        budget refused (OpenCV's fill in its place smears the drawing: `TextRegion.refused`): the part of the page the
        erase may change put back as it was, ``plate`` "failed". "Erase only" is always erased.
        Where the person chose how its lettering is taken away (`RegionStyle.erase`: *style*, the region editor's not
        saved yet, else the region's own), that goes first: left as drawn ("none") as a region kept is, ``plate``
        `OWN_PLATE` (an "erase only" region is erased all the same); a flat colour or the picture drawn again
        (`_own_erase`), never judged failed nor put back, and whatever the erase would have kept."""
        region.plate = ""
        region.erase_route = None  # (the automatic erase's way: `_erase` writes it anew)
        if _left_as_drawn(region, style):  # (the person's: its translation on a plate, the original as drawn)
            region.toned = False
            region.plate = OWN_PLATE
            analysis.acted(region, "plate_own")
            return plates.ground_colour(out, region)
        if region.layers is not None:  # (a line a translation file gave its mask)
            colour = self._layer_erase(out, region, style if style is not None else region.style)
            if colour is not None:
                return colour
        own = _erased_as_set(region, style)
        if own is not None:
            return self._own_erase(out, region, own, quick)
        if region.kept and region.status != ERASED:  # (kept as drawn: its translation on a plate)
            region.toned = False
            region.plate = region.kept
            analysis.acted(region, "plate_" + region.kept)
            return plates.ground_colour(out, region)
        if not (PLATE_FAILED and region.kind in ON_ART_KINDS and region.status != ERASED):
            return self._erase(out, region, quick)
        wx0, wy0, wx1, wy1 = window = self._erase_reach(out, region)
        before = out[wy0:wy1, wx0:wx1].copy()
        bg = self._erase(out, region, quick)
        # (the inpainting refused by the page's budget: OpenCV's fill smears the drawing, so it is put back too)
        if region.refused or self._erase_failed(before, out, region, window):
            out[wy0:wy1, wx0:wx1] = before  # (the drawing as it was: the translation goes beside it)
            region.toned = False
            region.plate = "failed"
            analysis.acted(region, "plate_refused" if region.refused else "plate_failed")
        return bg

    @analysis.timed("erase")
    def _erase(self, out: np.ndarray, region: TextRegion, quick: bool = False) -> tuple[int, int, int]:
        """Erase *region* on the page *out*, by the inpainting model on the art (unless *quick*: an early look, soon
        replaced by the finished page), and return its paper's colour. With no model (LaMa not set to run here, as on
        a computer without a GPU), lettering on a ground that repeats itself is still painted over with that ground
        (`artwork.tone_erase`), and the paper fill takes the rest."""
        s = self.settings
        eraser = self.art_eraser  # (the window may build another meanwhile)
        dark = is_dark(region)
        region.toned = region.refused = False
        if eraser is not None and not quick:
            return eraser.erase(out, region, s.erase_mode, s.white_threshold, s.dark_threshold, dark)
        route = erase_route.begin(region)
        if not quick and s.erase_mode == "fill":
            toned = artwork.tone_erase(out, region, dark)
            if toned is not None:
                region.toned = True
                route.way = "tone"
                return toned
        route.way = "fill"
        return self._paper_erase(out, region, s.erase_mode, s.white_threshold, s.dark_threshold, dark)

    @analysis.timed("erase")
    def _own_erase(self, out: np.ndarray, region: TextRegion, style: RegionStyle, quick: bool = False
                   ) -> tuple[int, int, int]:
        """*region*'s lettering taken away on the page *out* as the person set it (*style*: `RegionStyle.erase`
        "fill" or "inpaint", `render.own_erase`), in place; the colour its translation is lettered against. The hole -
        its lettering (`own_erase.lettering_hole`), widened or narrowed by `RegionStyle.erase_grow` of its height
        (`own_erase.grown`) - is painted in one colour ("fill": `RegionStyle.erase_colour`, else the colour of the
        ground round the hole), or the picture is drawn again there ("inpaint"): by the inpainting model where it runs
        here (`art_eraser`, `artwork.ArtEraser.fill_hole`: on a computer without a GPU in the pass after the page is
        shown, `refine`, the page showing the fill below until then), else - no model installed, inpainting off, the
        model failed or refused by the page's budget, an early look (*quick*) - without it (`own_erase.redraw`: a sure
        tone's tile, the tone, the plain ground, the fine tone, else OpenCV's fill)."""
        s = self.settings
        dark = is_dark(region)
        region.toned = region.refused = False
        scale = pagescale.of(region)
        hole = own_erase.grown(out, own_erase.lettering_hole(out, region, dark, s.dark_threshold), region,
                               style.erase_grow, dark, s.dark_threshold)
        ground = own_erase.round_colour(out, hole, scale)
        if style.erase == "fill":
            colour = ink_rgb(style.erase_colour) or ground
            own_erase.paint_flat(out, hole, colour)
            analysis.acted(region, "own_fill")
            return colour
        eraser = self.art_eraser
        if eraser is not None and not quick and eraser.fill_hole(out, region, hole) == "filled":
            analysis.acted(region, "own_lama")
            self._keep_redrawn_tone(out, region, hole, scale)
            return ground
        how = own_erase.redraw(out, hole, scale)
        if how:
            analysis.acted(region, "own_" + how)
        found = tone.last()
        if how == "tile" and found is not None and not quick:  # (kept for a translation file: `_keep_layers`)
            ys, xs = np.nonzero(hole)
            bounds = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
            region.made_layers = {**(region.made_layers or {}), "erase": (found, bounds)}
        return ground

    @staticmethod
    def _keep_redrawn_tone(out: np.ndarray, region: TextRegion, hole: np.ndarray, scale: float) -> None:
        """(for a translation file's erase layer: `_keep_layers`) Where the inpainting drew *region*'s *hole* again on
        a sure grey tone: the tone's tile from the ground round the hole (`tone.ring_tile`) and the lines the
        inpainting drew inside the hole (`layerdraw.tone_lines`), which the layer carries over the tile; nothing
        where the ground is no sure tone."""
        got = tone.ring_tile(out, hole, scale)
        if got is None:
            return
        local, (x0, y0, _x1, _y1), _taken = got
        found = tone.Tile(local.tile, local.v, local.c + np.array([x0, y0], np.float64), local.conf, local.r2_out)
        try:
            lines = layerdraw.tone_lines(out, hole, found, scale)
        except Exception:  # (the tile alone)
            logging.getLogger(__name__).exception("the lines of a redrawn tone could not be traced")
            lines = None
        ys, xs = np.nonzero(hole)
        bounds = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
        region.made_layers = {**(region.made_layers or {}), "erase": (found, bounds, lines)}

    def _erase_failed(self, before: np.ndarray, out: np.ndarray, region: TextRegion, window: Box) -> bool:
        """Whether the erase of *region* (lettering set on the page) on *out* failed: of the ink its lettering adds to
        its ground (`render.plate.ink_of` in its lettering box, `artwork.box_of`, within its reading's characters' boxes
        where it has them, less the share of ink `GROUND_RING` glyphs round the box has: a tone's, a drawing's, which
        an erase keeps), `ERASE_LEFT_MOST` or more is as it was (*before*: *window* of the page before it, `PLATE_SAME`
        levels), and that ink is `PLATE_INK_LEAST` pixels or more at the page's scale. On a page in colour
        (`TextRegion.beside`) the ink is instead what lies `PLATE_COLOUR_INK` levels or more off its ground's colour
        (the median of that ring) in a channel: saturated lettering is no darker nor lighter by its grey than `ink_of`
        asks (an inpainting that took its glow alone left it whole, judged erased), and lettering read as dark on a
        dark picture would take the picture itself for its ink (all of it the ground's: nothing judged). All of it is
        judged within the box and the ring round it: the window is cut to them first (pixel by pixel all the same;
        LaMa's window is many times the box, and judging all of it cost 23 ms a page of the sample set on the
        processor)."""
        wx0, wy0, wx1, wy1 = window
        x0, y0, x1, y1 = artwork.box_of(out, region)
        x0, y0, x1, y1 = max(x0, wx0), max(y0, wy0), min(x1, wx1), min(y1, wy1)
        if x1 <= x0 or y1 <= y0:
            return False
        g = max(2, int(round(GROUND_RING * (_glyph_of(region) or min(x1 - x0, y1 - y0)))))
        kx0, ky0, kx1, ky1 = max(wx0, x0 - g), max(wy0, y0 - g), min(wx1, x1 + g), min(wy1, y1 + g)
        before = before[ky0 - wy0:ky1 - wy0, kx0 - wx0:kx1 - wx0]
        wx0, wy0, wx1, wy1 = kx0, ky0, kx1, ky1
        ink = plates.ink_of(before, is_dark(region), self.settings.dark_threshold)  # (the window's, before the erase)
        ring = np.zeros(ink.shape, bool)
        ring[max(0, y0 - g - wy0):y1 + g - wy0, max(0, x0 - g - wx0):x1 + g - wx0] = True
        ring[y0 - wy0:y1 - wy0, x0 - wx0:x1 - wx0] = False
        if region.beside is not None and ring.any():  # (a page in colour: ink by its colour off the ground's)
            ink = plates.colour_ink(before, np.median(before[ring][:, :3], axis=0), PLATE_COLOUR_INK)
        held = np.zeros(ink.shape, bool)
        if region.char_boxes:
            for cx0, cy0, cx1, cy1 in region.char_boxes:  # (within the lettering box)
                top, foot = max(int(cy0), y0) - wy0, max(0, min(int(cy1), y1) - wy0)
                held[top:foot, max(int(cx0), x0) - wx0:max(0, min(int(cx1), x1) - wx0)] = True
        else:
            held[y0 - wy0:y1 - wy0, x0 - wx0:x1 - wx0] = True
        ground = float(ink[ring].mean()) if ring.any() else 0.0  # (the ground's own ink: a tone, a drawing)
        expected = ground * int(held.sum())
        ink &= held
        own = int(ink.sum()) - expected
        if own < pagescale.area(PLATE_INK_LEAST, pagescale.of(region)):
            return False
        same = plates.unchanged(before, out[wy0:wy1, wx0:wx1], PLATE_SAME)
        return int((same & ink).sum()) - expected >= ERASE_LEFT_MOST * own

    @staticmethod
    def _paper_erase(image: np.ndarray, region: TextRegion, mode: str = "fill", white_threshold: int = 225,
                     dark_threshold: int = 140, dark: bool = False) -> tuple[int, int, int]:
        """`erase_region`; for a model region with no shape of its own (tier 3: its plain box, which holds the drawing
        as much as the lettering) only the lettering is painted out: where its reading found characters (`char_boxes`,
        a little grown, and the rest of a glyph a box cut off: `_whole_glyphs`; a dash of its line its box took in,
        `_take_dashes`, past the box too: `_with_dashes`), as lettering set on the page is, never the box, and a
        bubble's on the drawing (`artwork.on_art`) keeps the straight lines through its lettering box
        (`artwork._keep_lines`); a model bubble's with paper under its lettering
        (`artwork.on_paper`) also loses the lettering its text box holds that the characters leave out (`_left_out`:
        ruby beside a column). A model bubble with a classical shape also loses
        the lettering its text box holds that the shape left out (`_left_out`): a large glyph, a line by the outline.
        (Also a model region's text: a classical block may hold only part of it.) A rectangle of the reader's on the
        drawing (`artwork.drawn_on_art`, where LaMa does not fill it in) loses its strokes alone, filled in from the
        drawing round them (`erase_strokes`: what is far darker than the drawing, in pieces of a glyph's size, and its
        lettering as LaMa would take it, `artwork.art_mask`), and is never wiped whole in one colour."""
        if mode == "fill" and region.kind in MANUAL_KINDS and artwork.drawn_on_art(image, region,
                                                                                  dark_threshold=dark_threshold):
            return erase_strokes(image, region, artwork.art_mask(image, region), dark)
        if not (region.from_model and mode == "fill"):
            return erase_region(image, region, mode, white_threshold, dark_threshold, dark)
        if region.tier != 3:
            extra = Pipeline._left_out(image, region, dark_threshold, dark)
            bg = erase_region(image, region, mode, white_threshold, dark_threshold, dark)
            if extra is not None:  # in the bubble's own paper colour (the outline guard would take a big glyph for a line)
                crop = image[region.y0:region.y1, region.x0:region.x1]
                crop[extra] = bg
                analysis.acted(region, "left_out")
                gray = cv2.cvtColor(np.ascontiguousarray(crop[..., :3]), cv2.COLOR_RGB2GRAY)
                linked = (gray > 255 - dark_threshold - LINK_LEVELS) if dark else (gray < dark_threshold + LINK_LEVELS)
                region.mask = _room_with(region.mask, extra, region.glyph or 20.0 * pagescale.of(region),
                                         _own_ground(linked, region.mask))
            return bg
        whole = region  # (as judged: on the art, on paper, the lines through its box kept)
        # (a dash of its line past its box, `_take_dashes`, is painted out with its characters: the box grown for it)
        region = Pipeline._with_dashes(image, region)
        q = copy.copy(region)
        q.kind = "text-dark" if dark else "text"  # lettering on the page: its strokes and the ground right round them
        mask = np.zeros((region.height, region.width), np.uint8)
        grow = max(2, int(CHAR_GROW * (region.glyph or 20.0 * pagescale.of(region))))
        if region.char_quads:  # slanted lettering: each character's own box as it is turned on the page, grown
            for quad in region.char_quads:
                pts = np.array(quad, np.float64) - (region.x0, region.y0)
                along = (pts[1] - pts[0]) / max(1e-6, float(np.hypot(*(pts[1] - pts[0]))))
                down = (pts[3] - pts[0]) / max(1e-6, float(np.hypot(*(pts[3] - pts[0]))))
                grown = pts + grow * np.array([-along - down, along - down, along + down, -along + down])
                cv2.fillPoly(mask, [np.round(grown).astype(np.int32)], 255)
        for x0, y0, x1, y1 in (() if region.char_quads else region.char_boxes):
            mask[max(0, y0 - grow - region.y0):max(0, y1 + grow - region.y0),
                 max(0, x0 - grow - region.x0):max(0, x1 + grow - region.x0)] = 255
        if region.char_boxes:
            before = cv2.countNonZero(mask) if analysis.on() else 0
            mask = Pipeline._whole_glyphs(image, region, mask, dark_threshold, dark)
            if analysis.on() and cv2.countNonZero(mask) > before:
                analysis.acted(region, "whole_glyphs")
                analysis.count("whole_glyphs.px", cv2.countNonZero(mask) - before)
            if region.kind in ("bubble", "dark-bubble"):
                mask = Pipeline._off_lines(image, region, mask, dark_threshold, dark)
        q.mask = mask if region.char_boxes else region.mask
        if region.char_boxes and region.kind in ("bubble", "dark-bubble") and artwork.on_paper(image, whole):
            # a bubble with paper under its lettering after all: the lettering its text box holds that the reading's
            # characters leave out (ruby beside a column, a mark the reading dropped) goes too, as a shaped bubble's
            # does (`_left_out`; on paper, so no drawing is taken for it)
            read = copy.copy(region)
            read.mask = mask
            extra = Pipeline._left_out(image, read, dark_threshold, dark)
            if extra is not None:
                q.mask = np.where(extra, np.uint8(255), mask)
        # a bubble on the drawing (no paper closed round it, or the drawing seen through it): the straight lines through
        # its lettering box stay, as lettering set on the page keeps those through its box (`artwork._keep_lines`)
        kept = (artwork._keep_lines(image, whole, dark, dark_threshold)
                if whole.kind in ("bubble", "dark-bubble") and artwork.on_art(image, whole) else None)
        bg = erase_region(image, q, mode, white_threshold, dark_threshold, dark)
        artwork._put_back(image, kept, whole)
        return bg

    @staticmethod
    def _with_dashes(image: np.ndarray, region: TextRegion) -> TextRegion:
        """*region* as its plain box's paper erase paints it (`_paper_erase`): where a dash of its line that its box
        took in (`TextRegion.dashes`, `_take_dashes`) lies past its box, a copy whose box is grown to hold it (and
        `DASH_GROW` round it, within the page), its mask kept where it was and none past it; else *region* itself."""
        if not region.dashes:
            return region
        h, w = image.shape[:2]
        g = max(3, int(round(DASH_GROW * (_glyph_of(region) or 20.0 * pagescale.of(region)))))
        x0, y0, x1, y1 = region.bbox
        for dx0, dy0, dx1, dy1 in region.dashes:
            x0, y0 = min(x0, max(0, dx0 - g)), min(y0, max(0, dy0 - g))
            x1, y1 = max(x1, min(w, dx1 + g)), max(y1, min(h, dy1 + g))
        if (x0, y0, x1, y1) == region.bbox:
            return region
        grown = copy.copy(region)
        mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
        own = region.mask
        if own.shape != (region.height, region.width):
            own = cv2.resize(own, (region.width, region.height), interpolation=cv2.INTER_NEAREST)
        mask[region.y0 - y0:region.y1 - y0, region.x0 - x0:region.x1 - x0] = own
        grown.x0, grown.y0, grown.x1, grown.y1, grown.mask = x0, y0, x1, y1, mask
        return grown

    @staticmethod
    @analysis.timed("whole_glyphs")
    def _whole_glyphs(image: np.ndarray, region: TextRegion, mask: np.ndarray, dark_threshold: int = 140,
                      dark: bool = False) -> np.ndarray:
        """*mask* (uint8, the region's box: the reading's characters grown) with the rest of each dark piece it holds
        part of that lies wholly within `WHOLE_GLYPH` of a glyph of it and is no longer than `WHOLE_SIZE` glyphs, and
        its anti-aliasing: the end of a glyph its character box cut off, which the paper fill left as a speck past the
        box. A piece that runs on further, joined `LINK_LEVELS` past the dark threshold too (a line of the drawing the
        lettering crosses, the outline, one that leaves the box), or a longer one (a strand of hair between two
        columns) stays as it is past the boxes."""
        crop = image[region.y0:region.y1, region.x0:region.x1]
        gray = cv2.cvtColor(np.ascontiguousarray(crop[..., :3]), cv2.COLOR_RGB2GRAY)
        if gray.shape != mask.shape:
            return mask
        if dark:
            gray = 255 - gray
        ink = gray < dark_threshold
        n, labels, stats, _ = cv2.connectedComponentsWithStats((gray < dark_threshold + LINK_LEVELS).astype(np.uint8),
                                                                connectivity=8)
        glyph = region.glyph or 20.0 * pagescale.of(region)
        reach = max(1, int(WHOLE_GLYPH * glyph))
        near = cv2.dilate((mask > 0).astype(np.uint8), np.ones((2 * reach + 1,) * 2, np.uint8)) > 0
        near[0, :] = near[-1, :] = near[:, 0] = near[:, -1] = False  # (what leaves the box runs on past it)
        whole = np.bincount(labels[(mask > 0) & ink], minlength=n) > 0
        whole &= np.bincount(labels[~near & (labels > 0)], minlength=n) == 0
        whole &= np.maximum(stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT]) <= WHOLE_SIZE * glyph
        whole[0] = False
        rest = whole[labels] & (mask == 0)
        if not rest.any():
            return mask
        rest = cv2.dilate(rest.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        return np.where(rest, np.uint8(255), mask)

    @staticmethod
    def _off_lines(image: np.ndarray, region: TextRegion, mask: np.ndarray, dark_threshold: int = 140,
                   dark: bool = False) -> np.ndarray:
        """*mask* (uint8, the region's box: the hole of a plain box's lettering, the reading's characters grown) less
        the lines it took past the characters' own boxes: the dark pieces, joined `LINK_LEVELS` past the dark
        threshold, longer than `HOLE_LINES` glyphs (the bubble's outline, the one it shares with a bubble joined to it,
        a tail), and their anti-aliasing. A column set close by the outline had its hole grown over it, and the paper
        fill thinned or cut the outline there (the more where a bubble joined to it lettered its own column by the same
        outline); a glyph that touches the outline is part of such a piece, and goes within its own box."""
        crop = image[region.y0:region.y1, region.x0:region.x1]
        gray = cv2.cvtColor(np.ascontiguousarray(crop[..., :3]), cv2.COLOR_RGB2GRAY)
        if gray.shape != mask.shape or not mask.any():
            return mask
        if dark:
            gray = 255 - gray
        glyph = region.glyph or 20.0 * pagescale.of(region)
        boxes = [(x0 - region.x0, y0 - region.y0, x1 - region.x0, y1 - region.y0)
                 for x0, y0, x1, y1 in region.char_boxes]
        piece, straight = _line_runs(gray < dark_threshold + LINK_LEVELS, glyph, boxes=boxes)
        if not piece.any():
            return mask
        own = np.zeros(gray.shape, bool)
        for x0, y0, x1, y1 in boxes:
            own[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = True
        lines = piece & (~own | straight)  # (within a character's box, only the line that runs straight on through it)
        if not lines.any():
            return mask
        lines = cv2.dilate(lines.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        return np.where(lines, np.uint8(0), mask)

    @staticmethod
    def _left_out(image: np.ndarray, region: TextRegion, dark_threshold: int = 140, dark: bool = False) -> np.ndarray | None:
        """The lettering of a model region its classical mask leaves out (bool, the region's box): glyph-sized ink (at
        most `GLYPH_REACH_ERASE` glyphs long, also when it is joined `LINK_LEVELS` past the dark threshold: a thin
        outline broken by its anti-aliasing) that the model's text box holds, off the box's edge (`EDGE_KEEP` px: an
        outline); None when there is none. Ink joined to a line there - the outline, one shared with a bubble joined
        to it - is cut from what of the line runs straight on (`_line_runs`) and taken where what is round it, dark or
        light, is the bubble's own paper or its other lettering (`RING_OWN`, its own counters and that straight run
        left out of that ring: a glyph of a column set by the outline, whose classical shape went round it, not a
        stretch of the outline with the page, a tone or the neighbour's paper beyond it) and that run is not much of
        what is round it (`LINE_SIDE`: not a sliver of the line along it), when the text box holds enough of it (and
        a character's box of the reading's, where it gave them), it is about a glyph long and its strokes are thin
        (`JOINED_HELD`, `JOINED_CHAR`, `JOINED_LONGEST`, `JOINED_STROKE`: not a tail's tip or root, nor a stretch of
        the outline); the line stays. A piece taken takes its counters with it (`_counters`)."""
        crop = image[region.y0:region.y1, region.x0:region.x1]
        gray = cv2.cvtColor(np.ascontiguousarray(crop[..., :3]), cv2.COLOR_RGB2GRAY)
        ink = (gray > 255 - dark_threshold) if dark else (gray < dark_threshold)
        mask = region.mask if region.mask.shape == gray.shape else cv2.resize(region.mask, gray.shape[::-1], interpolation=cv2.INTER_NEAREST)
        linked = (gray > 255 - dark_threshold - LINK_LEVELS) if dark else (gray < dark_threshold + LINK_LEVELS)
        scale = pagescale.of(region)  # (the measures in px at the page's scale)
        glyph = region.glyph or 20.0 * scale
        longest = GLYPH_REACH_ERASE * glyph
        # (the lines: pieces longer than the longest lettering, not a big glyph alone)
        lines, straight = _line_runs(linked, glyph, longer=longest)
        cut = cv2.dilate(straight.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        n, labels, stats, _ = cv2.connectedComponentsWithStats((ink & (mask == 0) & ~cut).astype(np.uint8),
                                                               connectivity=8)
        tb = region.text_box
        tx0, ty0, tx1, ty1 = tb[0] - region.x0, tb[1] - region.y0, tb[2] - region.x0, tb[3] - region.y0
        h, w = gray.shape
        edge = pagescale.px(EDGE_KEEP, scale)
        # the least piece, 8 px at 24 px glyphs: the dots of an ellipsis set small are smaller (an ellipsis of 15 px
        # glyphs on a page shown 1000 px high stayed as three dots)
        least = max(2.0, LEFT_OUT_LEAST * (glyph / 24.0) ** 2)
        # a thin line's anti-aliasing breaks it at the dark threshold, not a little above it: a piece of a longer line
        # there is a stretch of the outline (or of the drawing), however short - unless the paper round it is the
        # bubble's own
        nl, joined, joined_stats, _ = cv2.connectedComponentsWithStats((linked & (mask == 0)).astype(np.uint8),
                                                                        connectivity=8)
        line = np.zeros(nl, bool)
        line[1:] = np.maximum(joined_stats[1:, 2], joined_stats[1:, 3]) > longest
        xs, ys, bws, bhs, areas = (stats[:, k] for k in range(5))
        maybe = ((areas >= least) & (np.maximum(bws, bhs) <= longest) & (xs >= edge) & (ys >= edge)
                 & (xs + bws <= w - edge) & (ys + bhs <= h - edge) & (xs + bws > tx0) & (xs < tx1) & (ys + bhs > ty0)
                 & (ys < ty1))
        maybe[0] = False
        letters = maybe[labels]  # (the pieces that may be lettering: glyph-sized, in the text box, off its edge)
        out = np.zeros(gray.shape, bool)
        paper: np.ndarray | None = None
        chars: np.ndarray | None = None  # (where the reading found characters, if it gave their boxes)
        if region.char_boxes:
            chars = np.zeros(gray.shape, bool)
            pad = max(2, int(glyph / 4))
            for cx0, cy0, cx1, cy1 in region.char_boxes:
                chars[max(0, cy0 - pad - region.y0):max(0, cy1 + pad - region.y0),
                      max(0, cx0 - pad - region.x0):max(0, cx1 + pad - region.x0)] = True
        for i in np.nonzero(maybe)[0]:
            x, y, bw, bh = (int(v) for v in stats[i, :4])
            piece = labels == i
            counters = _counters(piece, (x, y, bw, bh))  # (a glyph's own: painted with it, no paper of anyone's)
            if line[joined[piece]].any():
                # (a glyph of a column the model's text box holds: in it - where the reading found characters, in
                # one of theirs -, about a glyph long, of thin strokes; not a tail's tip or root, solid, nor a stretch
                # of the outline)
                area = int(areas[i])
                held = int(piece[max(0, ty0):max(0, ty1), max(0, tx0):max(0, tx1)].sum())
                stroke = cv2.distanceTransform(np.pad(piece[y:y + bh, x:x + bw], 1).astype(np.uint8), cv2.DIST_L2, 3)
                if (held < JOINED_HELD * area or max(bw, bh) > JOINED_LONGEST * glyph
                        or 2 * float(stroke.max()) > JOINED_STROKE * glyph
                        or (chars is not None and int((piece & chars).sum()) < JOINED_CHAR * area)):
                    continue
                if paper is None:
                    paper = _own_ground(linked, mask)
                # (all round it but the line it was cut from, dark or light: the bubble's paper and its other
                # lettering are its own; a stretch of the outline has the page, a tone or the neighbour's paper beyond
                # it - a tone is dark, and its light alone left the paper most of the ring -, and a sliver of the line
                # along what of it runs straight on has that line for much of what is round it)
                around = (cv2.dilate(piece.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & ~piece & ~counters
                ring = around & ~cut
                if (not ring.any() or int((ring & (paper | (letters & ~piece))).sum()) < RING_OWN * int(ring.sum())
                        or int((around & cut).sum()) > LINE_SIDE * int(around.sum())):
                    continue
            out |= piece | counters
        if not out.any():
            return None
        # (with its anti-aliasing, but not the line it touches: what of the line is no part of it stays)
        return (cv2.dilate(out.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & ~(lines & ~out)

    def letter_region(self, out: np.ndarray, region: TextRegion, text: str, style: RegionStyle | None = None,
                      quick: bool = False) -> Box:
        """Erase *region* on the page *out* and letter *text* in it, in place, as `_render` does for each region
        (for a page that fills in region by region); returns the part of the page that changed: the region's box,
        grown where the lettering runs past it. *style* formats the lettering in place of the region's own (the
        region editor's preview; an empty one: automatic). *quick*: see `_erase`."""
        return self._letter_region(out, region, text, style, quick)[0]

    def _letter_region(self, out: np.ndarray, region: TextRegion, text: str,
                       style: RegionStyle | None = None, quick: bool = False,
                       part: Any = OWN_PART) -> tuple[Box, Lettered]:
        """`letter_region`, and what the lettering did (its size, what it could not do as formatted); *part* as
        `_set_text` takes it. *style* also says how the region is erased (`RegionStyle.erase`) and how far its
        lettering's effects reach (`_around`)."""
        x0, y0, x1, y1 = window = _around(region, out.shape, style)
        before = out[y0:y1, x0:x1].copy()
        bg = self._erase_or_plate(out, region, quick, style)
        done = self._set_around(out, region, text, bg, region.style if style is None else style, window, part)
        return _changed_box(region.bbox, window, before, out), done

    def _set_around(self, out: np.ndarray, region: TextRegion, text: str, bg: tuple[int, int, int],
                    style: RegionStyle | None, window: Box, part: Any = OWN_PART) -> Lettered:
        """*text* lettered in *region* on the page *out* (erased already, *bg* its paper), in place: on the part of
        the page *window* round it (`_around`), the region as seen from that part's corner."""
        x0, y0, x1, y1 = window
        local = copy.copy(region)  # the region as seen from the corner of the part of the page around it
        local.x0, local.y0, local.x1, local.y1 = region.x0 - x0, region.y0 - y0, region.x1 - x0, region.y1 - y0
        local.text_box = _shift(region.text_box, -x0, -y0)
        local.letter_box = _shift(region.letter_box, -x0, -y0) if region.letter_box is not None else None
        local.panel = _shift(region.panel, -x0, -y0) if region.panel is not None else None
        local.ceded = shifted(region.ceded, -x0, -y0)
        local.char_boxes = [_shift(b, -x0, -y0) for b in region.char_boxes]  # (what a plate covers least of)
        if region.beside is not None:  # (where a plate may go on a page in colour)
            page, others = region.beside
            local.beside = (_shift(page, -x0, -y0), tuple(_shift(b, -x0, -y0) for b in others))
        around = Image.fromarray(out[y0:y1, x0:x1].copy())
        local.made_layers = None
        done = self._set_text(around, local, text, bg, style, part=part)
        out[y0:y1, x0:x1] = np.asarray(around)
        got = (local.made_layers or {}).get("lettering")
        if got is not None:  # (the calls drawn on the part of the page, moved onto the page)
            region.made_layers = {**(region.made_layers or {}), "lettering": (_moved_calls(got[0], x0, y0), *got[1:])}
        return done

    def letter_regions(self, out: np.ndarray, items: Sequence[tuple[TextRegion, str]],
                       quick: bool = False) -> list[Box]:
        """`letter_region` of several regions of one page at once (*items*: (region, text) pairs), in the order the
        finished page letters them (`_render`): every one erased first, then each one's text lettered in its own
        style, so that where two meet the erase of one never takes the other's lettering away (two joined bubbles,
        a box reaching into a neighbour's lettering). The part of the page each one changed - its box, grown where its
        erase or its lettering ran past it -, in their order. *quick* as for `letter_region`."""
        windows = [_around(region, out.shape) for region, _text in items]
        boxes = []
        backgrounds = []
        for (region, _text), window in zip(items, windows):
            x0, y0, x1, y1 = window
            before = out[y0:y1, x0:x1].copy()
            backgrounds.append(self._erase_or_plate(out, region, quick))
            boxes.append(_changed_box(region.bbox, window, before, out))
        for k, ((region, text), window, bg) in enumerate(zip(items, windows, backgrounds)):
            x0, y0, x1, y1 = window
            held = out[y0:y1, x0:x1].copy()
            self._set_around(out, region, text, bg, region.style, window)
            boxes[k] = _changed_box(boxes[k], window, held, out)
        return boxes

    def region_lettering(self, text: str, kind: str = "", style: RegionStyle | None = None) -> tuple[Lettering, tuple[str, ...]]:
        """The lettering a region of *kind* is set in (`lettering_for`) as *style* formats it - its font family,
        where this computer has it and it has the glyphs of *text*, bold and italic forced on or off, the letter
        spacing - and what could not be done as asked: "font-missing" (the family is not installed here) or
        "font-glyphs" (it lacks letters of *text*); the lettering's own font is used then."""
        lettering = self.lettering_for(text, kind)
        if style is None or style.formats_nothing:
            return lettering, ()
        s = self.settings
        flags: tuple[str, ...] = ()
        if style.font:
            spec = resolve_font(style.font, s.fonts_dir)
            if not spec:
                flags = ("font-missing",)
            elif not covers(spec.path, strip_marks(text)):
                flags = ("font-glyphs",)
            else:
                lettering = make_lettering(spec, str(s.fonts_dir), lettering.italic, lettering.bold)
        return lettering.formatted(style.italic, style.bold, style.letter_spacing), flags

    @analysis.timed("letter")
    def _set_text(self, image: Image.Image, region: TextRegion, text: str, background: tuple[int, int, int],
                  style: RegionStyle | None, scaled: bool = True, part: Any = OWN_PART) -> Lettered:
        """Letter *text* in *region* on *image* (erased already, *background* its colour): the one place a region's
        text is typeset, in the lettering of its kind as the series sheet gives it, formatted as the reader set it
        in the region editor (*style*; None or an empty one: the automatic lettering), at the slant the reader set
        there or else its own (`TextRegion.angle`: the lines in the region's own frame, `render.slant`), in the text
        direction set there (`RegionStyle.direction`: across, turned a quarter, or stacked), in the ink set there or
        else the one the sheet gives its kind (`annotations.ink_of`: the text colour, the outline and its colour, each
        automatic when neither sets it); with *scaled* at the lettering size (`_scaled_top`; `cap_sizes` measures the
        page's sizes without it, as they fit). *part*: the part of *text* set larger (`TextRegion.large`; by default
        the region's own when *text* is its translation; None: none; none at all with ``size_emphasis`` off), the rest
        never under the readable size nor under `render.emphasis.BASE_SHARE` of its size without the part. A region
        whose original stays as drawn (`TextRegion.plate`, set by its erase) has its translation set on a plate
        (`_set_plate`); large hand lettering in a bubble (`TextRegion.hand`) is set in the lettering of `_look_of`.
        The style's pixel sizes are those of the page they were set on, scaled to the region's
        (`RegionStyle.at_height`, `TextRegion.page_height`), and its effects (`RegionStyle.effects`) draw the lines
        (`typeset.letter_text`'s *effects*; never on a plate, whose look is its own)."""
        s = self.settings
        own = region  # (the region as given: the fit taken is counted on it, `analysis.acted`)
        given, said = style, text  # (what a kept lettering was drawn for: `_keep_layers`)
        if style is not None and region.page_height:
            style = style.at_height(region.page_height)
        look = self._look_of(region)
        colour, outline, outline_colour = ink_of(style, self.kind_lettering(look))
        lettering, flags = self.region_lettering(text, look, style)
        if region.plate:
            return self._set_plate(image, region, drawable(lettering.path, text), lettering, flags)
        if region.layers is not None:
            stored = self._layer_lettering(image, region, text)
            if stored is not None:
                return stored
        if part is OWN_PART:
            part = region.large if text == region.translated_text else None
        if part and not getattr(s, "size_emphasis", True):  # (the setting off: every translation at one size)
            part = None
        if part:  # each piece drawable on its own, the part's offsets kept on the text drawn
            a, b, ratio = part
            pieces = [drawable(lettering.path, t) for t in (text[:a], text[a:b], text[b:])]
            text = "".join(pieces)
            part = (len(pieces[0]), len(pieces[0]) + len(pieces[1]), ratio)
        else:
            part = None
            text = drawable(lettering.path, text)
        large = self._display_size()
        region = in_own_room(_art_room(region, image.size if image is not None else None, large))
        fmt = None if style is None or style.formats_nothing else TextFormat(style.align, style.valign, style.size,
                                                                           style.line_spacing, style.condense)
        if style is not None and style.slant is not None and style.slant != region.angle:
            region = copy.copy(region)
            region.angle = style.slant
        capped = region.size_cap and region.tag not in UNCAPPED_KINDS  # the reader may just have called it a shout
        top = min(s.max_font_size, region.size_cap) if capped else s.max_font_size
        direction = style.direction if style is not None else ""
        if scaled and (fmt is None or not fmt.size):  # (a size the reader set is kept as set)
            top = self._scaled_top(region, text, lettering, top, background, fmt, direction, part)
        keeps = image is not None and _styled_lettering(own, given)  # (kept as calls for a translation file)
        with recorder.recorded(image) if keeps else nullcontext([]) as calls:
            done = letter_text(image, region, text, lettering, s.min_font_size, top, s.line_spacing, s.uppercase,
                               background, False, s.target_language, outline, fmt=fmt, direction=direction,
                               color=ink_rgb(colour), outline_color=ink_rgb(outline_colour), large=part,
                               floor=s.readable_font_size, tries=s.fit_tries, effects=effects_of(style))
        if calls:
            own.made_layers = {**(own.made_layers or {}), "lettering": (calls, said, given)}
        elif image is not None and own.made_layers and "lettering" in own.made_layers:  # (a preview's, now plain)
            own.made_layers = {k: v for k, v in own.made_layers.items() if k != "lettering"} or None
        if image is not None and analysis.on():  # (what the fit took: `typeset.letter_text`'s frame and layout)
            for name, took in (("fit_turned", done.frame == "turned"), ("fit_overrun", done.frame == "overrun"),
                               ("fit_condensed", "+condensed" in done.won), ("fit_hyphenated", "+hyphens" in done.won),
                               ("fit_box", done.won.startswith("box"))):
                if took:
                    analysis.acted(own, name)
        return Lettered(done.size, flags + done.flags, done.won, done.frame, done.broken)

    def _look_of(self, region: TextRegion) -> str:
        """The kind whose lettering *region*'s translation is set in: its own (`TextRegion.tag`), and for large hand
        lettering in a bubble with none (`TextRegion.hand`) the series sheet's hand lettering ("handwritten") where it
        styles one, else a shout's (heavier, `annotations.DEFAULT_LETTERING`). Only the look: its size is capped as its
        kind's is (`cap_sizes`), at its own original's size."""
        if region.tag or not region.hand:
            return region.tag
        style = self.glossary.style if self.glossary is not None else None
        return "handwritten" if style is not None and "handwritten" in style.lettering else "shout"

    def _plate_top(self, region: TextRegion) -> int:
        """The largest size a plate's lettering is set at (`render.plate.PLATE_SIZE` of the book's usual character size
        so far, else of `PLATE_BODY` px at the page's scale; on a page in colour, `TextRegion.beside`, of the larger of
        the two: a book's first pages give too few sizes, a title page's or a credits page's, to tell its dialogue's),
        within the readable size and ``max_font_size``."""
        s = self.settings
        sizes = self._book_sizes
        body = PLATE_BODY * pagescale.of(region)
        usual = float(np.median(sizes)) if sizes else body
        if region.beside is not None:
            usual = max(usual, body)
        return max(s.readable_font_size, min(s.max_font_size, int(round(plates.PLATE_SIZE * usual))))

    def _set_plate(self, image: Image.Image | None, region: TextRegion, text: str, lettering: Lettering,
                   flags: tuple[str, ...]) -> Lettered:
        """*text* set on a plate beside *region*'s original, which stays as drawn (`render.plate`): never under the
        readable size, at most `_plate_top`, upright, in the region's lettering (its kind's face; its ink is the
        plate's). On no *image*: the largest size it may take."""
        s = self.settings
        top = self._plate_top(region)
        if image is None:
            return Lettered(top, flags, plates.PLATE_FRAME, plates.PLATE_FRAME)
        placed = plates.place_plate(image, region, text, lettering, s.readable_font_size, top, s.line_spacing,
                                    s.uppercase, s.target_language, list(region.char_boxes))
        if placed is None:
            return Lettered(0, flags)
        plates.draw_plate(image, placed)
        return Lettered(placed.size, flags, plates.PLATE_FRAME, plates.PLATE_FRAME)

    def _scaled_top(self, region: TextRegion, text: str, lettering: Any, top: int, background: tuple[int, int, int],
                    fmt: TextFormat | None, direction: str, part: tuple[int, int, float] | None = None) -> int:
        """The largest size *text* may be set at in *region* with the lettering size (`Settings.text_scale`, the
        book's own when it has one) applied to *top*, the largest it may be set at as it fits: under 1.0 the size it
        would be set at (found without drawing) times the scale, over 1.0 *top* times the scale (the bubble still
        holds it to what fits), within ``min_font_size`` and ``max_font_size``. At 1.0 *top* itself, nothing done."""
        s = self.settings
        scale = float(s.text_scale)
        if scale == 1.0:
            return top
        if scale > 1.0:
            return max(s.min_font_size, min(s.max_font_size, round(top * scale)))
        size = letter_text(None, region, text, lettering, s.min_font_size, top, s.line_spacing, s.uppercase,
                           background, False, s.target_language, fmt=fmt, direction=direction, large=part,
                           floor=s.readable_font_size, tries=s.fit_tries).size
        return max(s.min_font_size, min(top, round(size * scale))) if size else top

    def _display_size(self) -> float:
        """The glyph size from which lettering on the page is display lettering (`_art_room`): `LARGE_LETTERING` times
        the book's usual character size so far (`_book_sizes`), and never under that many times the readable size."""
        s = self.settings
        sizes = self._book_sizes  # (read once: `_add_sizes` puts a new one in its place)
        usual = float(np.median(sizes)) if sizes else 0.0
        return LARGE_LETTERING * max(usual, s.readable_font_size, s.min_font_size)

    @analysis.timed("page_caps")
    def cap_sizes(self, regions: Sequence[TextRegion], texts: Sequence[str],
                  cancel: threading.Event | None = None, measured: dict[int, Any] | None = None,
                  pool: Sequence[TextRegion] = ()) -> None:
        """Each of *regions* (with *texts*, their translations) gets the largest size it may be set at, kept on the
        region (`TextRegion.size_cap`), so that one lettered on its own later comes out as on its page; a size the
        reader set is never capped. Display lettering on the art that takes a room of its own (`_art_room`) counts as a
        shout: as large as it fits.

        With ``size_caps = "original"`` (the default) a region's cap is the size of its own original lettering
        (`_glyph_of`) times the ratio of the script its translation is set in (`typeset.region_cap`), never under the
        readable size: nothing else of the page counts, so a region's cap is the same lettered alone, as a draft and on
        the finished page, and nothing is measured for it. Where its lettering was not measured, the figure in its
        place is the book's usual character size so far (`_book_sizes`), and with none yet the median of the page's
        regions measured (*pool*: the page's regions, *regions* themselves when empty; `original_figure`); with none
        either it has no cap.

        With ``size_caps = "page"`` (the rule before 2026-11-29, kept for the comparison) the sizes of the page are kept
        alike: the caps come from what all of *regions* fit at in automatic lettering (`page_caps`). *measured* (the
        drafts of a page, `PageFill`): what a region was measured at is kept there, and taken again while nothing it is
        measured from changed - its text, every field of the region (its mask the very array), the display size, the
        settings and the series sheet (`_measure_key`) - so that a page's next draft measures only its new line.

        *cancel* set: `Cancelled` between two regions, before any cap is set."""
        for r in regions:
            r.size_cap = 0
        large = self._display_size()
        if getattr(self.settings, "size_caps", "original") != "page":
            least = self.settings.readable_font_size
            language = self.settings.target_language
            fallback: float | None = None  # (worked out once, for the first region that needs it)
            caps = []
            for r, t in zip(regions, texts):
                check_cancel(cancel)
                kind = DISPLAY_KIND if _art_room(r, None, large) is not r else r.tag
                original = _glyph_of(r)
                if original <= 0:
                    if fallback is None:
                        fallback = self.original_figure(pool or regions)
                    original = fallback
                caps.append(region_cap(kind, original, script_of(t, language), least))
            for r, cap in zip(regions, caps):
                r.size_cap = cap
            return
        held: list[Any] = []
        around = self._measure_context(large, held) if measured is not None else None
        sized = []
        for r, t in zip(regions, texts):
            check_cancel(cancel)
            key = None
            if measured is not None:
                key = (t, around, _measure_key(r, held))
                kept = measured.get(id(r))
                if kept is not None and kept[0] == key:
                    sized.append(kept[2])
                    continue
            # (at one size, a part set larger or not: the page's caps are what they were, and the cap of a region with
            # such a part holds its base)
            one = (DISPLAY_KIND if _art_room(r, None, large) is not r else r.tag,
                   self._set_text(None, _in_its_box(r), t, (255, 255, 255), None, scaled=False, part=None).size,
                   r.glyph)
            if measured is not None:
                measured[id(r)] = (key, (r, held), one)  # (what the key names by identity is held with it)
            sized.append(one)
        for r, cap in zip(regions, page_caps(sized, self.settings.readable_font_size)):
            r.size_cap = cap

    def original_figure(self, pool: Sequence[TextRegion]) -> float:
        """(``size_caps = "original"``, `cap_sizes`) The size that stands for the original lettering of a region whose
        own was not measured: the book's usual character size so far (the median of `_book_sizes`), else the median of
        what the regions of *pool* (its page's) measured, else 0 (no cap)."""
        sizes = self._book_sizes  # (read once: `_add_sizes` puts a new one in its place)
        if sizes:
            return float(np.median(sizes))
        measured = [g for g in (_glyph_of(r) for r in pool) if g > 0]
        return float(np.median(measured)) if measured else 0.0

    def _measure_context(self, large: float, held: list[Any]) -> tuple[Any, ...]:
        """What a region's measure in `cap_sizes` hangs on besides the region and its text, as a key: the display
        size, the settings in force (their values), the series sheet and its lettering (the very ones: kept in
        *held*, so that their ids stay theirs) and the font it suggests."""
        sheet = self.glossary
        style = getattr(sheet, "style", None)
        held.extend((sheet, style))
        return large, tuple(sorted(vars(self.settings).items())), id(sheet), id(style), self.suggested_font

    def share_rooms(self, regions: Sequence[TextRegion], page: tuple[int, int] | None,
                    among: Sequence[TextRegion] = ()) -> int:
        """The rooms of *regions*, regions of one page (*page*: its width and height), shared out where they overlap
        (`render.rooms.share_rooms`: each region's `TextRegion.ceded`), each room as `_set_text` letters in it (grown
        for display lettering on the art, `_art_room`), so that no two translations of the page are set over each
        other. *among*: more regions of the page whose text is lettered, or stays, beside them (not changed here).
        Returns the number of regions that gave part of their room up."""
        large = self._display_size()
        rooms: dict[int, TextRegion] = {}
        for r in (*regions, *among):
            grown = _art_room(r, page, large)
            if grown is not r:
                rooms[id(r)] = grown
        return share_rooms(regions, rooms, among)

    def render_key(self, page: np.ndarray, regions: Sequence[TextRegion],
                   masks: dict[int, np.ndarray] | None = None) -> bytes:
        """What `_render` of *regions* on *page* depends on, as a key: the page's pixels; every field of each region the
        render reads (`RENDER_READS`: all but `NOT_RENDERED` and what it writes, `RENDER_WRITES`, with the mask it is
        given - *masks*: another by id(region), the one a region finished on its own was erased with,
        `PageFill.masks_before`; of `adopted` whether there is one, all `artwork.as_judged` asks), in their order; the
        settings in force, the series sheet's lettering (`lettering_for`, `kind_lettering`) and the font it suggests;
        the inpainting model's setting and whether it failed; whether this session's erases are taken (`foreign_cache`);
        and the book's sizes as the render takes them (the display size, the figure for an original not measured,
        `original_figure`). Two renders under one key letter the very same page: an erase kept this session is taken by
        its own key (`erase_key`), and LaMa fills the same window with the very same pixels (what it is refused on a
        page whose budget is spent, the quicker fill, is never kept on the region)."""
        h = hashlib.blake2b(digest_size=20)
        h.update(repr((page.shape, page.dtype.str)).encode())
        h.update(np.ascontiguousarray(page).data)
        sheet = self.glossary.style if self.glossary is not None else None
        eraser = self.art_eraser
        h.update(repr((sorted(vars(self.settings).items()), sheet, self.suggested_font,
                       (eraser.setting, eraser.failed) if eraser is not None else None, self.foreign_cache(),
                       self._display_size(), self.original_figure(regions), len(regions))).encode("utf-8", "replace"))
        for r in regions:
            for name in RENDER_READS:
                value = getattr(r, name)
                if name == "mask" and masks:
                    value = masks.get(id(r), value)
                elif name == "adopted":
                    value = value is not None
                if isinstance(value, np.ndarray):
                    h.update(repr((name, value.shape, value.dtype.str)).encode())
                    h.update(np.ascontiguousarray(value).data)
                else:
                    h.update(repr((name, value)).encode("utf-8", "replace"))
            h.update(b"\x00")
        return h.digest()

    def _keep_render(self, key: bytes, out: np.ndarray, regions: Sequence[TextRegion]) -> None:
        """(the window's page job) Its page as rendered (*out*) and what the render wrote on each of *regions*
        (`RENDER_WRITES`: copies of the masks and the parts given up), kept under *key* (`render_key`) for the
        lettering of the same page after it on this thread (`keep_shown`, `kept_page`): one page in memory, let go when
        that is over or the job ends (`forget_render`), or the next page job keeps its own."""
        writes = [tuple(copy.deepcopy(getattr(r, name)) if name in ("mask", "ceded") else getattr(r, name)
                        for name in RENDER_WRITES) for r in regions]
        self._rendered = (threading.get_ident(), key, out.copy(), writes)

    def _take_render(self, key: bytes, out: np.ndarray, regions: Sequence[TextRegion]) -> bool:
        """The page job's render kept (`_keep_render`) taken for *regions* on *out* - its page put on *out*, what it
        wrote set on each region - when it was kept on this thread under the very *key*: True; else nothing done."""
        kept = self._rendered
        if (kept is None or kept[0] != threading.get_ident() or kept[1] != key or kept[2].shape != out.shape
                or len(kept[3]) != len(regions)):
            return False
        out[:] = kept[2]
        for r, values in zip(regions, kept[3]):
            for name, value in zip(RENDER_WRITES, values):
                setattr(r, name, copy.deepcopy(value) if name in ("mask", "ceded") else value)
        return True

    def forget_render(self) -> None:
        """The page job's render kept for the lettering after it (`_keep_render`) let go (`ui.jobs`, the job's end)."""
        self._rendered = None

    def _render(self, out: np.ndarray, regions: list[TextRegion], record: bool = True, recap: bool = True,
                quick: bool = False, cancel: threading.Event | None = None,
                among: Sequence[TextRegion] = ()) -> None:
        """Erase every translated region of *regions* on the page *out* and letter its translation, in place (a region
        made "erase only", `ERASED`, is erased and nothing set), each in its own part of a room it shares with another
        (`share_rooms`; *among*: regions of the page left as they are, whose rooms count all the same); with *record*,
        each region keeps the size it was set at and what its lettering could not do as formatted, and with *recap* too
        the sizes of the page are kept alike anew (`cap_sizes`). A region's erase comes from this session's erases
        (`erased_regions`) when they hold it (its `erase_key`), else it is done here and kept in `erased_regions`;
        *quick*: the paper fill in place of the inpainting model (`_erase`; an early look, not kept). Once *cancel* is
        set, `Cancelled` before the next region's erase or lettering: *out* is then half done (the caller drops it), and
        each erase kept is whole."""
        s = self.settings
        backgrounds: dict[int, tuple[int, int, int]] = {}
        analysis.traced(regions)
        self.share_rooms(regions, (out.shape[1], out.shape[0]), among)
        every = [*regions, *among]
        for r in regions:  # (a page in colour: the ground its plate keeps off, as the regions are now - an edit's too)
            if r.beside is not None:
                r.beside = (r.beside[0], _beside_boxes(r, every, r.beside[0]))
        todo = [i for i, r in enumerate(regions) if erases(r)]
        keys = [self.erase_key(out, regions[i]) for i in todo]
        place = {i: n for n, i in enumerate(todo)}
        takes = not self.foreign_cache()  # (developer measuring with a cache not the session's own: erased afresh)
        for i, r in enumerate(regions):
            if i in place:
                check_cancel(cancel)
                backgrounds[i] = self._erase_one(out, r, keys[place[i]], takes, quick)
                if r.status == ERASED:  # erased, nothing set
                    del backgrounds[i]
                    if record:
                        r.letter_flags, r.fitted = (), ""
            elif record:
                r.letter_flags, r.fitted = (), ""
        analysis.erased(out)  # (developer measuring: the page erased, before its lettering)
        if not backgrounds:
            return
        if record and recap:
            self.cap_sizes([regions[i] for i in backgrounds], [regions[i].translated_text for i in backgrounds],
                           cancel, pool=regions)
        pil = Image.fromarray(out)
        for i, bg in backgrounds.items():
            check_cancel(cancel)
            r = regions[i]
            done = self._set_text(pil, r, r.translated_text, bg, r.style)
            if record:
                r.font_size, r.letter_flags, r.fitted = done.size, done.flags, done.frame
        out[:] = np.asarray(pil)

    def _erase_one(self, out: np.ndarray, r: TextRegion, key: bytes, takes: bool, quick: bool = False
                   ) -> tuple[int, int, int]:
        """(`_render`, `PageFill._finish_group`) *r* erased on *out* in place, its paper colour: from this session's
        erases when *takes* and they hold *key* (its `erase_key` on the page before any erase: the same erase), else
        done here and kept (`_erase_kept`); *quick*: the paper fill, not kept. A region whose inpainting is owed, was
        given up or was done by the pass (`refine`) is marked so (`TextRegion.inpainted`: `artwork.LATER`,
        `artwork.DROPPED`, `artwork.FILLED`). In a step of the
        refinement pass (`refine`), the first region in order whose inpainting is owed is filled by the model now
        (`_refine_one`), and a region after it whose erase may read what that fill changed is erased again. A region
        whose erase the person asked for in the region editor (`artwork.asked_in_editor`), when the editor asks for it
        now (`artwork.editing`: its Save, a resize or a move), does not take a first fill whose inpainting is owed or
        was given up: it is erased again, and the eraser makes the model's fill at once (`artwork.ArtEraser._now`); so
        is a rectangle the person just drew (`add_region`, `_framed_now`) in the page read again for it. So on a
        computer with a GPU for an erase whose fill at its size is owed (`artwork.ArtEraser.mends`)."""
        later = bool(getattr(self.art_eraser, "later", False)) or _mends(self.art_eraser)
        if later and not quick and not artwork.edited_now(r) and self._framed_now(r):
            with artwork.editing(r):
                return self._erase_one(out, r, key, takes, quick)
        step: _RefineStep | None = getattr(_REFINE, "step", None)
        if step is not None and takes and not quick:
            if step.done is None and self._owed_state(key) == artwork.LATER:
                return self._refine_one(out, r, key, step)
            if step.touched and any(_meets(self._erase_reach(out, r), box) for box in step.touched):
                return self._erase_kept(out, r, key)  # (after the fill, as it would have been erased)
        if (later and takes and not quick and artwork.edited_now(r) and artwork.asked_in_editor(r)
                and self._owed_state(key) in (artwork.LATER, artwork.DROPPED)):
            return self._erase_kept(out, r, key)  # (the person waits for the model's fill: made now, kept in its place)
        kept = self.erased_regions.take(key, out) if takes else None
        if kept is not None:  # erased so before this session: the same erase
            kept.settle(r)
            state = self._owed_state(key)
            if state and not (state == artwork.FILLED and isinstance(r.inpainted, tuple)):  # (pixels kept: they stay)
                r.inpainted = state
            return kept.background
        if quick:
            return self._erase_or_plate(out, r, quick=True)
        return self._erase_kept(out, r, key)

    OWED_HELD = 4096  # erase keys whose inpainting is owed, given up or done in the pass, kept at the most (oldest go)

    def _owed_state(self, key: bytes) -> str:
        """What the refinement pass has of the erase under *key*: `artwork.LATER` (its inpainting owed),
        `artwork.DROPPED` (given up), `artwork.FILLED` (filled by the model in the pass), or "" (never owed)."""
        with self._owed_lock:
            return self._owed.get(key, "")

    def _owes_any(self) -> bool:
        """Whether an erase of this session still owes its inpainting (`artwork.LATER`)."""
        with self._owed_lock:
            return any(state == artwork.LATER for state in self._owed.values())

    def _owe(self, key: bytes) -> str:
        """The erase under *key* gave its region its first fill, the inpainting owed (`artwork.ArtEraser.owes`): kept
        as owed - one filled before whose erase the session's erases let go of too - but one given up stays given up.
        Its state."""
        with self._owed_lock:
            state = artwork.DROPPED if self._owed.get(key) == artwork.DROPPED else artwork.LATER
            self._owed[key] = state
            self._owed.move_to_end(key)
            while len(self._owed) > self.OWED_HELD:
                self._owed.popitem(last=False)
        return state

    def _filled_now(self, key: bytes, owed_only: bool = False) -> None:
        """The erase under *key* had the model's fill made at once, for the region editor (`artwork.ArtEraser._now`):
        kept as filled (`artwork.FILLED`), as the pass keeps what it filled - owed or given up before, it is no longer
        (its showings from the session's erases say so: `_erase_one`). *owed_only* (a computer with a GPU, where every
        such erase is made at once at its size but those owed): only where it was owed or given up."""
        with self._owed_lock:
            if owed_only and key not in self._owed:
                return
            self._owed[key] = artwork.FILLED
            self._owed.move_to_end(key)
            while len(self._owed) > self.OWED_HELD:
                self._owed.popitem(last=False)

    def _refine_budget(self, key: bytes, area: int) -> tuple[budget.PageBudget, set[bytes]]:
        """The budget for the inpainting model in the refinement pass of the page kept under *key* in `shown_pages`
        (*area*: its pixels), and the windows charged to it so far: one for the page, kept across the pass's steps and
        the page's showings (`REFINE_PAGES_HELD` pages, the oldest go first), with no time limit."""
        with self._owed_lock:
            held = self._refine_budgets.get(key)
            if held is None:
                held = (budget.PageBudget(float("inf"), int(area)), set())
                self._refine_budgets[key] = held
                while len(self._refine_budgets) > self.REFINE_PAGES_HELD:
                    self._refine_budgets.popitem(last=False)
            else:
                self._refine_budgets.move_to_end(key)
        return held

    REFINE_PAGES_HELD = 64

    def _refine_one(self, out: np.ndarray, r: TextRegion, key: bytes, step: "_RefineStep") -> tuple[int, int, int]:
        """(`_erase_one` in a step of the refinement pass) *r*, whose inpainting is owed, erased on *out* (the page
        before its erase, every region before it erased as it is kept) with the model now: from the page as it was,
        not from its first fill (`artwork.ArtEraser.refining`, on a copy of *out* and of *r*). The model's erase is
        kept under *key* in place of the first fill and put on *out* - with the first fill's paper colour and the
        region's mask as the first fill left it, which its lettering was set against and in, so that the lettering
        stays as shown - unless the two differ in whether the translation goes on a plate beside the original (a
        first fill judged failed, or the model's: `_erase_or_plate`); then, and where the page's budget for the model
        in the pass is spent (`artwork.ArtEraser._refine`), the first fill stays and the region is given up
        (`artwork.DROPPED`; counted ``refine.dropped.<why>``: "plate", the budget's reason). One region filled by the
        model a step (``step.done``); a region refused by the budget costs nothing, and the next one owed is taken in
        the same step. A region that needs the model no more once the regions before it were filled (its ground is
        now one the tone or ground fill paints) takes that erase, as the model's would be taken (``refine.redone``).
        The region's paper colour as its lettering is set against it."""
        eraser = self.art_eraser
        assert eraser is not None
        first = self.erased_regions.peek(key)
        work = out.copy()
        trial = copy.copy(r)
        trial.mask = r.mask.copy()
        refining = artwork.Refining(step.budget, step.cancel, step.charged)
        with eraser.refining(refining):
            _bg, record, part = self._erased_record(work, trial, key)
        outcome = refining.outcome
        if outcome in ("lama", "") and first is None:  # (the first fill let go meanwhile: made again, to compare)
            other = copy.copy(r)
            other.mask = r.mask.copy()
            _bg, first, _part = self._erased_record(out.copy(), other, key)
        if outcome in ("lama", "") and first is not None and record.plate == first.plate:
            # (lettered as it was shown: in its ink against the first fill's paper colour, in the room the first fill
            # left it - a paper fill that took lettering the box left out grew the region's room, `_left_out`)
            record = replace(record, background=first.background, new_mask=first.new_mask, mask_shape=first.mask_shape)
            self.erased_regions.put(record, work, part)
            with self._owed_lock:  # (its showings from the session's erases say so: `_erase_one`)
                if outcome == "lama" and key in self._owed:
                    self._owed[key] = artwork.FILLED
                else:
                    self._owed.pop(key, None)
            if part is not None:
                x0, y0, x1, y1 = record.box
                out[y0:y1, x0:x1][part] = work[y0:y1, x0:x1][part]
                step.touched.append(record.box)
            record.settle(r)
            r.inpainted, r.toned = trial.inpainted, trial.toned
            step.refined += 1
            if outcome == "lama":
                step.done = key
                analysis.count("refine.refined")
            else:
                analysis.count("refine.redone")
            return first.background
        why = "plate" if outcome in ("lama", "") else outcome
        if outcome != "failed":  # (a model that cannot run ends the pass: `ArtEraser.later_failed`)
            with self._owed_lock:
                if key in self._owed:
                    self._owed[key] = artwork.DROPPED
            step.dropped.append(why)
            analysis.count(f"refine.dropped.{why}")
        if outcome in ("lama", "failed"):
            step.done = key  # (the model ran for it: the step is over after this region)
        kept = self.erased_regions.take(key, out)
        if kept is not None:
            kept.settle(r)
            r.inpainted = self._owed_state(key) or r.inpainted
            return kept.background
        return self._erase_kept(out, r, key)

    def finish_bounds(self, page: np.ndarray, r: TextRegion, large: float) -> tuple[Box, Box, Box]:
        """(`PageFill`: a region finished on its own) The parts of the page (*page*'s size; *large*, the display size
        `_art_room` takes) that *r*'s erase and lettering read and write, as `_render` does them: (read, write, the
        erase's write). The erase reads `_erase_reach` (with LaMa the window it sees) and writes its box and the most
        its hole takes (`artwork.around` its lettering box, grown by `artwork.TONE_GROW` and a pixel: what the
        inpainting, the ground and tone fills paint; the paper fill and the stray lettering's stay in the box); the
        lettering reads and writes its room (`_art_room`) and its box grown by `OVERRUN_PX` at the page's scale and
        `FINISH_INK_PX`, and as far as its lettering's effects may draw past it (`_effects_reach`); a region kept as
        drawn (`TextRegion.kept`, or by the person: `RegionStyle.erase` "none") also its plate's frame
        (`render.plate.plate_frame`: a plate past its box); a region erased as the person set it the most its hole
        takes (`_own_reach`). A finish checks what it changed against these (`PageFill._finish_group`)."""
        h, w = page.shape[:2]
        scale = pagescale.of(r)
        ax0, ay0, ax1, ay1 = artwork.around(page, artwork.box_of(page, r), scale)
        g = artwork.TONE_GROW + 1
        erase = _union(r.bbox, (max(0, ax0 - g), max(0, ay0 - g), min(w, ax1 + g), min(h, ay1 + g)))
        own = _own_reach(page, r)
        if own is not None:
            erase = _union(erase, own)
        room = _art_room(r, (w, h), large)
        ink = _grow(_union(r.bbox, room.bbox), pagescale.px(OVERRUN_PX, scale) + FINISH_INK_PX + _effects_reach(r),
                    w, h)
        if r.kept or _left_as_drawn(r) or _plated_beside(r):  # (a page in colour: an erase judged failed goes on a
            #                                                   plate beside it too)
            ink = _union(ink, plates.plate_frame(r, w, h, self._plate_top(r), self.settings.line_spacing))
        return _union(self._erase_reach(page, r), ink), _union(erase, ink), erase

    def _erase_reach(self, out: np.ndarray, r: TextRegion) -> tuple[int, int, int, int]:
        """The part of the page *out* erasing *r* may change: `ERASE_REACH` round its box, and with the inpainting
        model the window it sees and may fill in; with none, the most the tone fill's hole takes (`artwork.around` its
        lettering box, grown by `artwork.TONE_GROW` and a pixel); with the erase the person set, the most its hole
        takes (`_own_reach`) and the window LaMa sees round it."""
        h, w = out.shape[:2]
        reach = self.ERASE_REACH
        x0, y0 = max(0, r.x0 - reach), max(0, r.y0 - reach)
        x1, y1 = min(w, r.x1 + reach), min(h, r.y1 + reach)
        bx0, by0, bx1, by1 = artwork.box_of(out, r)
        if self.art_eraser is not None:  # what LaMa sees, and may fill in
            wx0, wy0, wx1, wy1 = artwork.window(out.shape, bx0, by0, by1 - by0, bx1 - bx0)
        else:  # (a large box follows its lettering further than ERASE_REACH)
            g = artwork.TONE_GROW + 1
            ax0, ay0, ax1, ay1 = artwork.around(out, (bx0, by0, bx1, by1), pagescale.of(r))
            wx0, wy0, wx1, wy1 = max(0, ax0 - g), max(0, ay0 - g), min(w, ax1 + g), min(h, ay1 + g)
        x0, y0, x1, y1 = min(x0, wx0), min(y0, wy0), max(x1, wx1), max(y1, wy1)
        own = _own_reach(out, r)
        if own is not None:
            x0, y0, x1, y1 = _union((x0, y0, x1, y1), own)
            if self.art_eraser is not None:
                ox0, oy0, ox1, oy1 = own
                x0, y0, x1, y1 = _union((x0, y0, x1, y1), artwork.window(out.shape, ox0, oy0, oy1 - oy0, ox1 - ox0))
        lay = r.layers
        if lay is not None and lay.hole is not None:  # (a file's hole as placed, grown into the ground and the fills)
            g = pagescale.px(layerdraw.HOLE_GROW, pagescale.of(r)) + artwork.TONE_GROW + 2
            hx, hy = lay.at
            hh, hw = lay.hole.shape
            x0, y0, x1, y1 = _union((x0, y0, x1, y1), (max(0, hx - g), max(0, hy - g), min(w, hx + hw + g),
                                                       min(h, hy + hh + g)))
        return x0, y0, x1, y1

    def _erased_record(self, out: np.ndarray, r: TextRegion, key: bytes
                       ) -> tuple[tuple[int, int, int], ErasedRegion, np.ndarray | None]:
        """Erase *r* on *out* in place (`_erase`), and what that did (`ErasedRegion` under *key*, its `erase_key` on the
        page before any erase), with the mask of the pixels it changed in its box (None: none); *r* itself is erased as
        the render erases it (its mask may be cut back)."""
        x0, y0, x1, y1 = self._erase_reach(out, r)
        before = out[y0:y1, x0:x1].copy()
        mask = r.mask
        eraser = self.art_eraser
        later = bool(getattr(eraser, "later", False))
        owing = later or _mends(eraser)  # (a computer with a GPU: the editor's erases' fills at their size alone)
        if owing:
            eraser.owes()  # (what an erase before it left forgotten: a region kept as drawn is not erased at all)
        background = self._erase_or_plate(out, r)
        if owing and eraser.owes():  # (its first fill: the model's owed, `refine`)
            r.inpainted = self._owe(key)
        elif owing and eraser.made_now():  # (the model's fill the region editor waited for: as the pass's; the region
            self._filled_now(key, not later)  # keeps its pixels, `TextRegion.inpainted`)
        (cx0, cy0, cx1, cy1), part = changed_pixels(before, out[y0:y1, x0:x1])
        box = (x0 + cx0, y0 + cy0, x0 + cx1, y0 + cy1) if part is not None else (0, 0, 0, 0)
        changed = np.packbits(part.ravel()).tobytes() if part is not None else b""
        new_mask, shape = packed_mask(mask, r.mask)
        bg = tuple(int(c) for c in background)
        record = ErasedRegion(key, bg, box, changed, new_mask, shape, r.plate,  # type: ignore[arg-type]
                              getattr(r, "erase_route", None))
        return bg, record, part

    def _erase_kept(self, out: np.ndarray, r: TextRegion, key: bytes) -> tuple[int, int, int]:
        """Erase *r* on *out* (`_erased_record`) and keep what that did in `erased_regions`; its paper colour."""
        background, record, part = self._erased_record(out, r, key)
        self.erased_regions.put(record, out, part)
        return background

    ERASE_KEY_MARGIN = 16  # px round a region's box (and a tenth of its short side) whose pixels its erase key holds
    ERASE_REACH = 64  # px past a region's box its paper fill is looked for changes in (it stays inside the box)

    def erase_key(self, page: np.ndarray, region: TextRegion) -> bytes:
        """What a region's erase depends on, as a key: the settings of the erase (the mode, the thresholds, whether LaMa
        erases on the art), the region (its boxes, kind, shape, mask, a model region's characters) and the page's
        pixels in its box and `ERASE_KEY_MARGIN` round it. Two regions with one key erase alike (LaMa also looks further
        out, as context: a toolbar there changes nothing of what it fills in that matters)."""
        s = self.settings
        eraser = self.art_eraser
        m = self.ERASE_KEY_MARGIN + min(region.width, region.height) // 10
        h, w = page.shape[:2]
        crop = page[max(0, region.y0 - m):min(h, region.y1 + m), max(0, region.x0 - m):min(w, region.x1 + m)]
        return region_digest(page.shape, s.erase_mode, s.white_threshold, s.dark_threshold,
                             eraser.setting if eraser is not None and not eraser.failed else "",
                             region.bbox, region.text_box, region.letter_box, region.kind, region.tier,
                             region.from_model, region.glyph, region.scale, list(region.char_boxes), is_dark(region),
                             np.asarray(region.mask), crop, region.kept, region.status == ERASED,
                             *(("slant", region.angle, region.char_quads) if region.char_quads else ()),
                             *_own_erase_key(region))

    def page_without(self, result: PageResult, region: TextRegion) -> np.ndarray:
        """*result*'s page lettered as `rerender` letters it, but for *region*, which is left as it was captured:
        what the region editor's preview letters the region on (nothing on the regions is changed but the parts of
        their rooms they give up to each other, `share_rooms`: *region* keeps its part, as on the page)."""
        out = np.asarray(result.original).copy()
        self.share_rooms(result.regions, (out.shape[1], out.shape[0]))
        self._render(out, [r for r in result.regions if r is not region], record=False, among=[region])
        return out

    def preview_region(self, page: np.ndarray, region: TextRegion, text: str,
                       style: RegionStyle | None, part: Any = OWN_PART) -> tuple[np.ndarray, Lettered]:
        """A copy of *page* (`page_without`) with *region* erased and *text* lettered in it as *style* formats it
        (an empty style: automatic), *part* of it set larger (the editor's: a range of *text* and a ratio, or None;
        by default the region's own while *text* is its translation), and what the lettering did: the region
        editor's live preview. Nothing is stored, and the region is not changed but for its erase's record
        (`TextRegion.erase_route`, which the line under the editor's Erase row says). Its erase is the one the editor
        asks for now (`artwork.editing`): one the person asked for there (`artwork.asked_in_editor`) is made at the
        page's own resolution, and at once on a computer without a GPU."""
        out = page.copy()
        part = locate_large.checked(text, part) if part is not OWN_PART and part is not None else part
        with artwork.editing(region):
            _box, done = self._letter_region(out, region, text, RegionStyle() if style is None else style, part=part)
        return out, done


# A reply's own loop. A translation may stretch a word
# ("Aaaaaah", seven letters in a row at most in the 11,604 lines stored on the test machine, 29 of them past the
# reading's limit of four) and a line said over and over stays that in any language.
REPLY_RUN = 12  # one character repeated more than this, and more than twice as often as in the Japanese
REPLY_LOOP_CHARS = 30  # the shortest reply judged by its repeated pieces ("Ha ha ha ha" is a laugh)


def repeated_pieces(text: str) -> bool:
    """Whether more than half of *text*'s three-character pieces are repeats."""
    t = "".join(ch for ch in text if not ch.isspace())
    if len(t) < 6:
        return False
    grams = [t[i:i + 3] for i in range(len(t) - 2)]
    return len(set(grams)) < 0.5 * len(grams)


def looping_reply(output: str, source: str = "") -> bool:
    """Whether a translation of *source* is the model running in a loop: one character repeated far past any
    stretched word and past the Japanese, or a long reply mostly of repeated pieces that the Japanese does not
    repeat itself."""
    t = "".join(ch for ch in output if not ch.isspace())
    if _longest_run(t) > max(REPLY_RUN, 2 * _longest_run(source)):
        return True
    return len(t) >= REPLY_LOOP_CHARS and repeated_pieces(t) and not repeated_pieces(source)


def _longest_run(text: str) -> int:
    best = run = 0
    last = ""
    for ch in text:
        run = run + 1 if ch == last else 1
        last = ch
        best = max(best, run)
    return best
SPLIT_CONFIDENCE = OCR_UNSURE - 0.01  # a region's confidence when the readers gave three different lines: flagged "ocr"
BEYOND_CONFIDENCE_DROP = 0.1  # how much the OCR's confidence may fall when a column taken in past the interior is read too


def extends_reading(with_column: str, without: str) -> bool:
    """True when the reading *with_column* is the reading *without* it plus at least two more characters: the
    column added text, and the rest still reads the same."""
    if len(with_column) < len(without) + 2:
        return False
    if not without:
        return True
    match = SequenceMatcher(None, with_column, without, autojunk=False).find_longest_match(0, len(with_column), 0, len(without))
    return match.size >= 0.7 * len(without)


def _tag(entry: dict[str, Any]) -> str:
    """The reader's kind of a tighten/review entry (its "meta" carries the facts given to the model)."""
    return str((entry.get("meta") or {}).get("kind", ""))


def manual_region(rgb: np.ndarray, box: Box, dark_threshold: int = 140) -> TextRegion:
    """A text region for a rectangle the reader drew: the whole rectangle is erased and lettered."""
    x0, y0, x1, y1 = box
    crop = rgb[y0:y1, x0:x1]
    gray = crop.mean(axis=2) if crop.ndim == 3 else crop
    dark = float(gray.mean()) < dark_threshold if gray.size else False
    mask = np.full((y1 - y0, x1 - x0), 255, np.uint8)
    return TextRegion(x0=x0, y0=y0, x1=x1, y1=y1, mask=mask, text_box=box, kind="manual-dark" if dark else "manual")


_POOL: list[ThreadPoolExecutor] = []
_SCALE_SEEN: list[Any] = [None]  # (a weak reference to the last capture, its margins, its scale): `page_scale`
_DIGEST_SEEN: list[Any] = [None]  # (a weak reference to the last capture digested, its box, its digest)
_ON_SHOW = threading.local()  # the capture `process` detects on this thread now, and its units
# (`Pipeline.refine`, on this thread now) .step: the page's step of the refinement pass (`_RefineStep`), or none
_REFINE = threading.local()


def _mends(eraser: Any) -> bool:
    """Whether *eraser* owes, on a computer with a GPU, the fills at their size of the erases asked for in the region
    editor that a page read along shows first with a page's own fill (`artwork.ArtEraser.mends`)."""
    mends = getattr(eraser, "mends", None)
    return bool(callable(mends) and mends())


@dataclass
class _RefineStep:
    """A step of the refinement pass (`Pipeline.refine`): what stops it (*cancel*), the page's budget for the model in
    the pass and the windows charged to it (`Pipeline._refine_budget`), the region the model filled (its erase key,
    *done*: one a step) and the parts of the page that fill changed (*touched*), the regions filled and given up (with
    why), the regions whose inpainting is still owed on the page as lettered (*pending*), and whether the page could be
    lettered from the cache whole (*whole*: else nothing was done)."""

    cancel: Any = None
    budget: budget.PageBudget | None = None
    charged: set[bytes] = field(default_factory=set)
    done: bytes | None = None
    touched: list[Box] = field(default_factory=list)
    refined: int = 0
    dropped: list[str] = field(default_factory=list)
    pending: int = 0
    whole: bool = False
_POOL_LOCK = threading.Lock()


def _detect_pool() -> ThreadPoolExecutor:
    """The workers the classical detectors of a page on show run in beside the layout model (`Pipeline._detect`),
    and the digest of its pixels for the detections kept (`Pipeline._detect_kept`): three, so that neither waits for
    the other, nor for what a read behind the reader stopped still finishes."""
    with _POOL_LOCK:
        if not _POOL:
            _POOL.append(ThreadPoolExecutor(max_workers=3, thread_name_prefix="taslation-detect"))
        return _POOL[0]


def _capture_digest(rgb: np.ndarray, box: Box) -> bytes:
    """`pixels_digest` of the capture *rgb* in *box* (its capture area), timed as ``capture_digest`` on the page the
    analysis log times on this thread. The last one is kept for the next ask of the same capture object and box - the
    lettering of a page from the cache asks it for its lettering kept (`Pipeline._shown_key`), then for its detection
    (`Pipeline._detect_kept`) -, but only for a capture that cannot change: an array that is not writeable (a PIL
    image's, as `process` and `scan` take it); any other is digested at each ask."""
    seen = _DIGEST_SEEN[0]
    fixed = not rgb.flags.writeable
    if fixed and seen is not None and seen[0]() is rgb and seen[1] == box:
        return seen[2]
    with analysis.timing("capture_digest"):
        digest = pixels_digest(rgb, box)
    if fixed:
        try:
            _DIGEST_SEEN[0] = (weakref.ref(rgb), box, digest)
        except TypeError:  # (no weak reference to it)
            pass
    return digest


def _for_page(page: analysis.Page | None, fn: Callable[..., Any]) -> Callable[..., Any]:
    """*fn* to be run on a thread of `_detect_pool` as part of *page* (`analysis.current` of the thread that hands it
    over, None while the log is off or no page is timed there): what it times and counts goes to that page
    (`analysis.adopt`, as the spread's next unit read beside and the drafts' lettering do), where it went to the
    session's own before - the classical detectors' "bubbles" and "text_blocks" of every page on show were "timed
    outside the pages" (some 25 s of 78 s of quick flips on the owner's viewer) and missing from the page's line."""
    def run(*args: Any, **kwargs: Any) -> Any:
        with analysis.adopt(page):
            return fn(*args, **kwargs)

    return run


BESIDE_LOOK_S = 0.01  # s: how often the wait for the classical detectors beside the layout model looks at the cancel


def _beside(future: Future, cancel: Any) -> list[TextRegion]:
    """The classical detectors' regions a page's detection ran beside the layout model (`Pipeline._detect`), waited
    for - but never once the page's *cancel* is set: `Cancelled` is raised then, and the detectors stop on their own
    thread at their next look at the same event (`Pipeline._detect_classical`), what they found dropped with the
    future. Before, a page turned past waited for the end of every detector, then stopped. The wait wakes the moment
    they are done (`Future.result`): looking at the cancel every `BESIDE_LOOK_S` costs nothing while they run."""
    if cancel is None:
        return future.result()
    while True:
        check_cancel(cancel)
        try:
            return future.result(timeout=BESIDE_LOOK_S)
        except FutureTimeout:
            continue


def _place(region: TextRegion, unit: Any, scale: float) -> None:
    """*region* placed on the page unit *unit* (`fp.PageUnit`, `ScannedUnit`): its index, *scale*, the scale of
    its page (`Pipeline.page_scale`) at which the erase takes its measures in px, and the unit's height, to which the
    reader's pixel sizes are scaled (`TextRegion.page_height`); the other region of its bubble that it holds
    (`TextRegion.spare`) with it."""
    region.unit = unit.index
    region.scale = scale
    region.page_height = max(0, int(unit.box[3] - unit.box[1]))
    spare = getattr(region, "spare", None)
    if spare is not None:
        _place(spare, unit, scale)


def _measure_key(region: TextRegion, held: list[Any]) -> tuple[Any, ...]:
    """Every field of *region* as a key (`Pipeline.cap_sizes`' *measured*): plain values as they are, boxes and lists
    of them as tuples, anything else - its mask, a style, a shape taken after the reading - by identity, the object
    kept in *held* so that its id stays its own: a mask an erase cut back is another array, and another key. Not the
    record of its last erase's way (`erase_route`: each erase writes a new one, and nothing is measured from it)."""

    def part(value: Any) -> Any:
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, (tuple, list)):
            return type(value).__name__, tuple(part(v) for v in value)
        held.append(value)
        return "id", id(value)

    return tuple(part(getattr(region, f.name)) for f in fields(region) if f.name != "erase_route")


DRAFTS_BESIDE = True  # the drafts of a page are lettered on a thread of their own while the model writes (`PageFill`)
DRAFT_SIZES_KEPT = True  # the sizes the drafts of a page measure are kept for its next drafts (`Pipeline.cap_sizes`)
# each region of a page is erased and lettered for good as soon as its translation is final and what its pixels hang
# on is there (`PageFill.final_text`, `_finish_group`), its patch sent then, and the page's end does what is left
# (`PageFill.complete`); only with ``size_caps = "original"`` (a cap of the page's median hangs on the whole page) and
# ``erase_mode = "fill"``. False: every region finished in the page's one render at its end, as before 2026-11-29
FINISH_PER_REGION = True
FINISH_INK_PX = 8  # px past a region's room (and `OVERRUN_PX` past it) its lettering's ink is taken to reach at most
FINISH_GROW_PX = 64  # px round the regions of a unit not read yet (and its box) that a region to finish must keep off
# What the render (`Pipeline._render`) never reads of a region, left out of the key of what a render depends on
# (`Pipeline.render_key`): named nowhere in `_render`, `share_rooms`, the erase (`_erase_one` and what it calls:
# `_erase`, `_paper_erase`, `_left_out`, `_whole_glyphs`, `_off_lines`), `cap_sizes`, the lettering (`_set_text`,
# `_scaled_top`, `kind_lettering`, `region_lettering`, `_art_room`, `_glyph_of`) or anywhere under taslation/render
# (looked for by name, 2026-11-29; the detection's helpers the erase calls are handed arrays and boxes alone): what the
# reading and the translation knew of it, its place in the page's order (the list's order is in the key), the slant as
# measured (`angle` is what is lettered), the cache's marks, the analysis log's trace and the classical region of its
# bubble the reading held for it (`spare`, `_one_region_each`: read in its turn by `_ocr_regions`, matched by
# `_apply_cached`, placed by `_place`; None once read - looked for by name again after it came). A page from the cache
# differs from the page job's in `source_text`, `from_cache` and `tilt` (the fixture pages): none of them is read.
NOT_RENDERED = frozenset({
    "order", "source_text", "from_cache", "unit", "ocr_confidence", "ocr_split", "speaker", "continues", "remark",
    "order_hint", "core_box", "edge_pieces", "beyond_box", "before_beyond", "reader_note", "after", "repeats",
    "reused_text", "ocr_reading", "size_mix", "joined", "sound", "trace", "tilt", "spare", "subject"})
# What the render writes on a region (the mask also read: as given, in the key): its size, its cap, what its lettering
# could not do and the room it took, the parts of its room it gave up (`share_rooms` sets them anew, the old ones kept
# only as the very objects of the same parts), whether its ground's pattern painted it, what LaMa filled in for it (the
# fill of the same window kept by what LaMa saw: the same pixels), its mask as its erase left it, why its translation
# went on a plate (`plate`: its ``kept``, read, or its erase's) and the way its erase went (`erase_route`)
RENDER_WRITES = ("font_size", "size_cap", "letter_flags", "fitted", "ceded", "toned", "inpainted", "mask", "plate",
                 "erase_route")
RENDER_READS = tuple(f.name for f in fields(TextRegion)
                     if f.name not in NOT_RENDERED and (f.name == "mask" or f.name not in RENDER_WRITES))
SPREAD_READ = True  # a spread's next page unit is read while the one before it is translated (`ReadBeside`)
READ_BESIDE_PRIORITY: int | None = None  # its thread's Windows priority (`threads.set_priority`); None: normal, as any
# new thread's (a tool's switch: `threads.BELOW_NORMAL` is how it ran before 2026-11-28)
# each region of a page unit is judged (and settled by the other readers) as soon as it is read, the page's usual size
# taken only when a gate needs it (`_UsualLater`); False: all its regions read for that size first (the same fates)
JUDGE_AT_READ = True
# with it, each region's slant is measured as its turn to be read comes (`Pipeline._ocr_regions`), not all of a unit's
# first: its first line goes to the translator that much sooner (the same slants; False: all measured first)
SLANTS_AS_READ = True
_SIZES = threading.local()  # the book's sizes as a unit read beside sees them (`_HeldSizes`), on its thread
_DRAFTS: list[ThreadPoolExecutor] = []


def _drafts_pool() -> ThreadPoolExecutor:
    """The one thread the drafts of the page being read are lettered on, in the order they came (`PageFill.draft`)."""
    with _POOL_LOCK:
        if not _DRAFTS:
            _DRAFTS.append(ThreadPoolExecutor(max_workers=1, thread_name_prefix="taslation-drafts"))
        return _DRAFTS[0]


def _units_before(rgb: np.ndarray, margins: tuple[int, int, int, int]) -> Callable[[], list[fp.PageUnit]]:
    """The units of the capture *rgb* as analyze found them before 2026-10-31 (``grow=False``), made the first time
    they are asked for (a unit's lookup that missed: `Pipeline._lookup`) and kept for the capture's other units."""
    return functools.cache(lambda: fp.analyze(rgb, margins, grow=False))


RESOLVE_IOU = 0.6  # a unit's counterpart in another reading of its capture overlaps it this much (`_counterpart`)


def _counterpart(unit: fp.PageUnit, reading: Sequence[fp.PageUnit]) -> fp.PageUnit | None:
    """The unit of *reading* (another reading of the capture of *unit*: `fingerprint.readings`) that is the same page
    as *unit*: the one overlapping it most, by RESOLVE_IOU of their union at least; None when none does."""
    best = max(reading, key=lambda u: box_iou(u.box, unit.box), default=None)
    return best if best is not None and box_iou(best.box, unit.box) >= RESOLVE_IOU else None


def _inside_unit(old: Box, unit: Box) -> bool:
    """Whether the box *old* (a unit as found before 2026-10-31) lies in *unit*: its centre within it, and at least
    80 % of its area."""
    cx, cy = (old[0] + old[2]) / 2, (old[1] + old[3]) / 2
    if not (unit[0] <= cx <= unit[2] and unit[1] <= cy <= unit[3]):
        return False
    w, h = max(0, min(old[2], unit[2]) - max(old[0], unit[0])), max(0, min(old[3], unit[3]) - max(old[1], unit[1]))
    area = max(1, (old[2] - old[0]) * (old[3] - old[1]))
    return w * h >= 0.8 * area


def _moved(bubble: CachedBubble, old: Box, unit: Box) -> CachedBubble:
    """*bubble*, normalised to the box *old*, normalised to *unit* instead (both boxes in one capture)."""
    ow, oh = old[2] - old[0], old[3] - old[1]
    uw, uh = max(1, unit[2] - unit[0]), max(1, unit[3] - unit[1])

    def point(x: float, y: float) -> tuple[float, float]:
        return (old[0] + x * ow - unit[0]) / uw, (old[1] + y * oh - unit[1]) / uh

    x0, y0 = point(bubble.box[0], bubble.box[1])
    x1, y1 = point(bubble.box[2], bubble.box[3])
    return replace(bubble, box=(x0, y0, x1, y1), poly=[point(x, y) for x, y in bubble.poly],
                   flags=list(bubble.flags))


def unit_for(units: Sequence[fp.PageUnit], box: Box, capture: Box | None = None,
             named: int | None = None) -> fp.PageUnit | None:
    """The page unit a region at *box* (capture coordinates) belongs to.

    A region that names its unit (*named*: the index of the unit a reader's rectangle was stored under) keeps it.
    Otherwise it is the unit whose box holds the region's centre. A unit is cropped to the page's ink and can stop
    short of the page (the page's black panels at the viewer's own level), so a centre anywhere else in the capture
    area *capture* (None: anywhere at all) goes to the unit whose columns hold it, else to the nearest unit sideways.
    None outside the capture area, where only the viewer's own lettering is, and without units."""
    if not units:
        return None
    if named is not None:
        for unit in units:
            if unit.index == named:
                return unit
    centre = _center(box)
    for unit in units:
        if _inside(unit.box, centre):
            return unit
    if capture is not None and not _inside(capture, centre):
        return None
    x = centre[0]
    for unit in units:
        if unit.box[0] <= x < unit.box[2]:
            return unit
    return min(units, key=lambda u: max(u.box[0] - x, x - u.box[2]))


def _plain(r: TextRegion) -> bool:
    """A model region with no shape of its own: its plain box."""
    return r.from_model and r.tier == 3


def _on_the_art(rgb: np.ndarray, r: TextRegion) -> bool:
    """Whether *r*'s lettering lies on the art (`Pipeline._colour_kept`): lettering set on the page (`LOOSE_KINDS`)
    whose ground round it is not one flat colour (`artwork.on_art`; on a flat ground the erase paints that ground), or
    a model's bubble with no shape of its own (`_plain`) and no paper closed round its lettering (a bubble drawn
    see-through over the art is a bubble still)."""
    if r.kind in LOOSE_KINDS:
        return artwork.on_art(rgb, r)
    if r.kind in ("bubble", "dark-bubble") and (_plain(r) or (r.after is not None and r.after.tier == 3)):
        return artwork.closed_interior(rgb, artwork.box_of(rgb, r), r.dark, pagescale.of(r), r.bounds) is None
    return False


def _beside_boxes(r: TextRegion, regions: Sequence[TextRegion], page: Box) -> tuple[Box, ...]:
    """The boxes of *regions* but *r* (and one repeating another's lettering) that lie on the page unit *page* (their
    centre in it): the ground *r*'s plate keeps off (`TextRegion.beside`)."""
    out = []
    for q in regions:
        if q is r or q.status == "repeated":
            continue
        cx, cy = (q.x0 + q.x1) / 2.0, (q.y0 + q.y1) / 2.0
        if page[0] <= cx < page[2] and page[1] <= cy < page[3]:
            out.append(tuple(int(v) for v in q.bbox))
    return tuple(out)  # type: ignore[return-value]


OUTLINED = frozenset({"bubble", "dark-bubble"})  # a bubble closed by its outline, the kind a detector gives (`_apart`)


def _nested_pair(m: TextRegion, c: TextRegion) -> bool:
    """Whether the layout model's region *m* and the classical region *c* lie one in the other: *m* took its shape
    from *c* (tier 0, `detect.layout.Shaper`), or `NESTED` of the smaller box lies in the larger."""
    after = m.after
    return (after is not None and after.adopted is c) or nested_share(m.bbox, c.bbox) >= NESTED


def _apart(m: TextRegion, c: TextRegion) -> str:
    """Why the nested regions *m* (the layout model's) and *c* (a classical detector's) are not one bubble's
    (`Pipeline._one_region_each`); "" when they are. "kind": neither is a bubble (`OUTLINED`: lettering on the art,
    sound words among it); "lettering": their text boxes share less than `COVERED` (`detect.layout`) of the smaller
    one; "outside": the text box of the one with the smaller box lies less than `SAME_LETTERING` on the other's shape
    (an aside within a large bubble's box, outside its outline)."""
    if m.kind not in OUTLINED and c.kind not in OUTLINED:
        return "kind"
    a, b = m.text_box, c.text_box
    if _box_inter(a, b) < layout_model.COVERED * max(1, min(_box_area(a), _box_area(b))):
        return "lettering"
    small, large = (m, c) if _box_area(m.bbox) <= _box_area(c.bbox) else (c, m)
    if _on_shape(small.text_box, large) < layout_model.SAME_LETTERING:
        return "outside"
    return ""


def _on_shape(box: Box, r: TextRegion) -> float:
    """The share of *box* (page coordinates) that lies on *r*'s shape: its mask, or the classical shape it is to take
    after the reading (`TextRegion.after`); a mask not of its box's size counts whole."""
    mask = (r.after or r).mask
    x0, y0, x1, y1 = max(box[0], r.x0), max(box[1], r.y0), min(box[2], r.x1), min(box[3], r.y1)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    area = max(1, _box_area(box))
    if not isinstance(mask, np.ndarray) or mask.shape != (r.height, r.width):
        return (x1 - x0) * (y1 - y0) / area
    return int((mask[y0 - r.y0:y1 - r.y0, x0 - r.x0:x1 - r.x0] > 0).sum()) / area


def _in_its_box(r: TextRegion) -> TextRegion:
    """*r* as its size counts among its page's (`Pipeline.cap_sizes`): a model bubble with no shape of its own set in
    the paper closed round its lettering (`artwork.closed_room`: its mask is not its plain box) as in its plain box, as
    every such bubble counted before it had a room - its smaller size in a narrow room took the page's median and its
    neighbours' sizes down with it (three bubbles 38, 30 and 32 px set at 22); it is lettered in its room all the same,
    under the page's cap. Any other region as it is."""
    mask = r.mask
    if not (_plain(r) and isinstance(mask, np.ndarray) and mask.size and not bool((mask == 255).all())):
        return r
    boxed = copy.copy(r)
    boxed.mask = np.full((r.height, r.width), 255, np.uint8)
    return boxed


def _same_lettering(a: TextRegion, b: TextRegion) -> bool:
    """Whether two regions read as text letter the same place: one took its shape from the other, or their lettering
    boxes share `LETTERING_SHARED` of the smaller; `COVERED` (`detect.layout`) is enough between a plain box and a
    shaped region (the plain box is the same lettering seen roughly)."""
    if a.adopted is b or b.adopted is a:
        return True
    la, lb = a.letter_box or a.text_box, b.letter_box or b.text_box
    ix0, iy0, ix1, iy1 = max(la[0], lb[0]), max(la[1], lb[1]), min(la[2], lb[2]), min(la[3], lb[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return False
    shared = (ix1 - ix0) * (iy1 - iy0)
    need = layout_model.COVERED if _plain(a) != _plain(b) else LETTERING_SHARED
    return shared >= need * min(max(1, (la[2] - la[0]) * (la[3] - la[1])), max(1, (lb[2] - lb[0]) * (lb[3] - lb[1])))


LETTERING_SHARED = 0.5  # of the smaller lettering box: two lettering boxes this much on each other letter one place
SHARED_MOST = 0.5  # IoU: a pairing that shares more than half the union is the one bubble, whatever else lies near
CONTAINED = 0.9  # of the smaller box: a stored bubble and a live region one of which lies this much in the other


def _contains(a: Any, b: Any) -> bool:
    """Whether the smaller of two boxes lies all but wholly (`CONTAINED`) in the larger."""
    ix0, iy0, ix1, iy1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return False
    smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return smaller > 0 and (ix1 - ix0) * (iy1 - iy0) >= CONTAINED * smaller


def bubble_scores(live: Sequence[Sequence[Any]], stored: Sequence[Any], least_iou: float) -> list[list[float]]:
    """How well each live region (its box and those of the regions it stands for, normalised as the stored boxes)
    matches each stored bubble: the IoU where it reaches *least_iou*. Below it, one box lying within the other (the
    layout model's box of a bubble and a classical detector's, either way round) is the same bubble only when it is
    the one pairing of either: neither the live region nor the stored bubble lies so on another (two bubbles the
    detector now takes for one, one bubble it now cuts in two, are other bubbles than were stored: read again). Such
    a match scores below every IoU match; 0 is none. Where either has more than one such counterpart, only an IoU of
    `SHARED_MOST` counts (more than half of the two boxes' union is shared: that one is the bubble)."""
    iou = [[max((box_iou(b, s) for b in boxes), default=0.0) for s in stored] for boxes in live]
    inside = [[iou[i][j] < least_iou and any(_contains(b, s) for b in boxes) for j, s in enumerate(stored)]
              for i, boxes in enumerate(live)]
    related_live = [sum(1 for j in range(len(stored)) if inside[i][j] or iou[i][j] >= least_iou) for i in range(len(live))]
    related_stored = [sum(1 for i in range(len(live)) if inside[i][j] or iou[i][j] >= least_iou) for j in range(len(stored))]
    def score(i: int, j: int) -> float:
        alone = related_live[i] == 1 and related_stored[j] == 1
        if iou[i][j] >= least_iou:
            return iou[i][j] if alone or iou[i][j] >= SHARED_MOST else 0.0
        return least_iou * 1e-3 * (1 + iou[i][j]) if inside[i][j] and alone else 0.0

    return [[score(i, j) for j in range(len(stored))] for i in range(len(live))]


def stored_unit(region: TextRegion) -> int | None:
    """The page unit a reader's rectangle (a "manual" region) was stored under, as `Pipeline._annotate` and
    `Pipeline.move_region` set it; None for a region the detection found."""
    return region.unit if region.kind.startswith("manual") else None


def takes_items(translator: Any) -> bool:
    """Whether the translator's translate_page hands each translation over as it comes (an `on_item` argument)."""
    try:
        return "on_item" in inspect.signature(translator.translate_page).parameters
    except (AttributeError, TypeError, ValueError):
        return False


def cancel_args(method: Any, cancel: threading.Event | None, on_slow: SlowFn | None) -> dict[str, Any]:
    """The ``cancel`` and ``on_slow`` arguments for a translator's *method*, those of them it takes (a translator
    may leave them out) and that are given."""
    out: dict[str, Any] = {}
    if cancel is not None and accepts(method, "cancel"):
        out["cancel"] = cancel
    if on_slow is not None and accepts(method, "on_slow"):
        out["on_slow"] = on_slow
    return out


def summary(result: PageResult) -> Message:
    """A finished page's line: ``pipeline.from_cache`` (every page unit came from the cache) or
    ``pipeline.translated``, {bubbles, seconds, cached, new (page units from the cache / read now), review (the
    regions flagged for review), error (the Message of what went wrong, or "")}; ``pipeline.no_content`` when the
    capture showed no page, ``pipeline.no_text`` when the page has nothing to translate."""
    if not result.fingerprints:
        return Message("pipeline.no_content")
    if not result.translated and not result.error:
        if any(r.status == "ocr-unavailable" for r in result.regions):  # text was found, and nothing can read it
            return Message("ocr.model_missing", path="")
        return Message("pipeline.no_text")
    cached = bool(result.cache_hits and not result.cache_misses)
    return Message("pipeline.from_cache" if cached else "pipeline.translated", bubbles=len(result.translated),
                   seconds=round(sum(result.timings.values()), 1), cached=result.cache_hits, new=result.cache_misses,
                   review=sum(1 for r in result.regions if getattr(r, "flags", None)), error=result.error or "")


def _glyph_of(r: TextRegion) -> float:
    """The size of a region's original lettering: the detector's measure, and for a layout model's region its
    reading's largest character too (a classical block it took its shape from may have measured a dot or a mark)."""
    return max(r.glyph, r.char_size) if r.from_model else r.glyph


def _art_room(r: TextRegion, page: tuple[int, int] | None = None, large: float = 0.0) -> TextRegion:
    """The room a layout model's single line of lettering set on the page is lettered in (one column or row: its
    glyph, `_glyph_of`, at least `ONE_LINE` of the lettering box's short side): its box with the short side grown
    towards the long one by up to `ROOM_GLYPHS` glyphs, each side by no more than its own width and within *page*
    (width, height) when given, so that a column of big lettering takes its translation, set across, at a size near
    its own, when its glyph is *large* px or more (display lettering: a column of small lettering stays in its room,
    which the drawing holds close); a closed block (lettering in an enclosure of its own: a bubble's interior, a
    caption's frame, or big lettering ringed by white) only at `ENCLOSED_LARGE` times that. The room grows no further
    than the edge of the region's panel either (`TextRegion.panel`), when the region lies at least `PANEL_SURE` inside
    that panel's box: lettering grown past a frame lies on the next panel's drawing. Only the lettering's room grows:
    its erase is done. Any other region is returned as it is (a bubble has its interior)."""
    if not r.from_model or r.kind not in ON_ART_KINDS:
        return r
    glyph = _glyph_of(r)
    lb = r.letter_box or r.text_box
    if glyph < ONE_LINE * min(lb[2] - lb[0], lb[3] - lb[1]) or glyph < max(1.0, large) * (
            1.0 if r.kind in LOOSE_KINDS else ENCLOSED_LARGE):
        return r
    w, h = r.width, r.height
    grow = ROOM_GLYPHS * glyph
    gx = int(min(max(0, h - w), grow) / 2) if h > w else 0
    gy = int(min(max(0, w - h), grow) / 2) if w > h else 0
    gx, gy = min(gx, w), min(gy, h)
    x0, y0, x1, y1 = r.x0 - gx, r.y0 - gy, r.x1 + gx, r.y1 + gy
    if page is not None:
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(page[0], x1), min(page[1], y1)
    p = r.panel
    if p is not None and _area(_meet(r.bbox, p)) >= PANEL_SURE * _area(r.bbox):  # grown up to the panel's edge
        x0, y0 = max(x0, min(r.x0, p[0])), max(y0, min(r.y0, p[1]))
        x1, y1 = min(x1, max(r.x1, p[2])), min(y1, max(r.y1, p[3]))
    if (x0, y0, x1, y1) == r.bbox:
        return r
    q = copy.copy(r)
    q.x0, q.y0, q.x1, q.y1 = x0, y0, x1, y1
    mask = r.mask if r.mask.shape == (h, w) else cv2.resize(r.mask, (w, h), interpolation=cv2.INTER_NEAREST)
    q.mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
    q.mask[r.y0 - y0:r.y1 - y0, r.x0 - x0:r.x1 - x0] = mask
    # the room's band across the lettering: its own rows (columns), the full width
    band = (x0, lb[1], x1, lb[3]) if h > w else (lb[0], y0, lb[2], y1)
    q.mask[band[1] - y0:band[3] - y0, band[0] - x0:band[2] - x0] = 255
    return q


def _setting_items(settings: Any) -> list[tuple[str, Any]]:
    """The settings in force by name but the capture area (`Pipeline.read_parts`): a dataclass's fields its repr shows,
    else its attributes; the capture area, ``margins``, is a part of its own."""
    try:
        items = [(f.name, getattr(settings, f.name, None)) for f in fields(settings) if f.repr]
    except TypeError:
        items = sorted(vars(settings).items()) if hasattr(settings, "__dict__") else [("", settings)]
    return [(name, value) for name, value in items if name != "margins"]


def _shift(box: Box, dx: int, dy: int) -> Box:
    return (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy)


def _meet(a: Box, b: Box) -> Box:
    return (max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]))


def _area(box: Box) -> int:
    return max(0, box[2] - box[0]) * max(0, box[3] - box[1])


def _line_runs(linked: np.ndarray, glyph: float, longer: float | None = None,
               boxes: Sequence[Box] = ()) -> tuple[np.ndarray, np.ndarray]:
    """The lines among the dark pieces *linked* (bool: ink joined `LINK_LEVELS` past the dark threshold): the pieces
    longer than `HOLE_LINES` glyphs (or *longer* px), but for one within a character's box of *boxes* (in *linked*'s
    px, a quarter glyph grown: a big glyph), and what of them runs straight on one way - horizontally, vertically or
    slanted by half - longer than `HOLE_RUN` glyphs and as long as `HOLE_LINES` glyphs in all: the outline, a tail,
    not a glyph that touches it, nor strokes of two glyphs in line across it (`Pipeline._off_lines`,
    `Pipeline._left_out`)."""
    n, labels, stats, _ = cv2.connectedComponentsWithStats(linked.astype(np.uint8), connectivity=8)
    long_ = np.maximum(stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT]) > (
        HOLE_LINES * glyph if longer is None else longer)
    long_[0] = False
    pad = max(2.0, glyph / 4)
    for i in np.nonzero(long_)[0] if boxes else ():
        x, y, bw, bh = (int(v) for v in stats[i, :4])
        if any(bx0 - pad <= x and by0 - pad <= y and x + bw <= bx1 + pad and y + bh <= by1 + pad
               for bx0, by0, bx1, by1 in boxes):
            long_[i] = False
    piece = long_[labels]
    straight = np.zeros(linked.shape, bool)
    if not piece.any():
        return piece, straight
    run = max(5, int(round(HOLE_RUN * glyph)))
    for kernel in (np.ones((run, 1)), np.ones((1, run)), np.eye(run), np.eye(run)[::-1]):
        opened = cv2.morphologyEx(piece.astype(np.uint8), cv2.MORPH_OPEN, kernel.astype(np.uint8))
        _k, parts, part_stats, _ = cv2.connectedComponentsWithStats(opened, connectivity=8)
        on = np.maximum(part_stats[:, cv2.CC_STAT_WIDTH], part_stats[:, cv2.CC_STAT_HEIGHT]) > HOLE_LINES * glyph
        on[0] = False
        straight |= on[parts]
    return piece, straight


def _room_with(mask: np.ndarray, extra: np.ndarray, glyph: float, own: np.ndarray | None = None) -> np.ndarray:
    """*mask* (uint8, a model bubble's classical shape) with the lettering its shape left out and its erase took
    (*extra*, bool: a column set by the outline), closed over by `ROOM_JOIN` of a glyph and its holes filled: the room
    its translation is set in reaches the outline there too, as the rest of the bubble's does (it was set beside the
    column's place, squeezed). With *own* (bool: the bubble's own paper on the erased page, `_own_ground`) it grows
    over that paper alone: not over the outline to a piece taken beyond it, which the next erase of the region
    wiped."""
    if mask.shape != extra.shape or (own is not None and own.shape != mask.shape):
        return mask
    grown = ((mask > 0) | extra).astype(np.uint8) * 255
    size = 2 * max(1, int(ROOM_JOIN * glyph)) + 1
    # (closed with nothing beyond the box: a closing at its edge took that edge for the room's and filled in up to it,
    # over the outline or a panel's border lying there)
    closed = cv2.morphologyEx(cv2.copyMakeBorder(grown, size, size, size, size, cv2.BORDER_CONSTANT, value=0),
                              cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
    closed = np.ascontiguousarray(closed[size:-size, size:-size])
    grew = (fill_holes(closed) > 0) | extra
    if own is not None:
        grew &= own
    return np.where((mask > 0) | grew, np.uint8(255), np.uint8(0))


def _counters(piece: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
    """The pixels *piece* (bool, whose x, y, width and height are *box*) closes round by itself: a glyph's counters
    (`Pipeline._left_out`: painted with the glyph - the erase of the classical shape's stray lettering, `erase_stray`,
    filled a large one dark, which stayed as a dark square)."""
    x, y, w, h = box
    out = np.zeros(piece.shape, bool)
    part = piece[y:y + h, x:x + w]
    out[y:y + h, x:x + w] = (fill_holes(part.astype(np.uint8) * 255) > 0) & ~part
    return out


def _own_ground(linked: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """The light pixels (off *linked*) four-connected to those of *mask* (the region's own interior) without crossing
    the ink: the bubble's own paper, whatever its classical shape went round (`Pipeline._left_out`). (Not past the ink
    grown by a pixel: the paper of a glyph a pixel or two from the outline or from its neighbours was cut off from
    the bubble's, and the glyph left as the outline's; a gap a thin outline's anti-aliasing leaves lets the page beyond
    in, and the stretch of the outline it holds is too long for a glyph, `JOINED_LONGEST`.)"""
    light = ~linked
    _n, labels = cv2.connectedComponents(light.astype(np.uint8), connectivity=4)
    seeds = np.unique(labels[light & (mask > 0)])
    return np.isin(labels, seeds[seeds > 0])


def _around(region: TextRegion, shape: tuple[int, ...], style: RegionStyle | None = None) -> Box:
    """The part of the page (of *shape*) a region's erase and lettering may change (`Pipeline.letter_region`): its box
    grown by its own width and height and by as far as its lettering's effects may draw past it (`_effects_reach`),
    and where its plate may go on a page in colour (`render.plate.plate_reach`). *style*: the one it is lettered in
    (the region editor's), else its own."""
    h, w = shape[:2]
    reach = _effects_reach(region, style)
    gx, gy = region.width + reach, region.height + reach
    box = (max(0, region.x0 - gx), max(0, region.y0 - gy), min(w, region.x1 + gx), min(h, region.y1 + gy))
    return _union(box, plates.plate_reach(region, w, h)) if _plated_beside(region, style) else box


OWN_PLATE = "own"  # `TextRegion.plate` of a region the person had left as drawn (`RegionStyle.erase` "none")


def _style_of(region: TextRegion, style: RegionStyle | None = None) -> RegionStyle | None:
    """The style *region* is erased and lettered in: *style* (the region editor's, not saved yet), else its own."""
    return style if style is not None else getattr(region, "style", None)


def _left_as_drawn(region: TextRegion, style: RegionStyle | None = None) -> bool:
    """Whether the person had *region*'s original lettering left as drawn (`RegionStyle.erase` "none", in *style* or
    its own: `_style_of`): its translation goes on a plate beside it, as lettering the erase keeps does. An "erase
    only" region is erased all the same."""
    own = _style_of(region, style)
    return own is not None and own.erase == "none" and region.status != ERASED


def _erased_as_set(region: TextRegion, style: RegionStyle | None = None) -> RegionStyle | None:
    """The style (`_style_of`) where the person set how *region*'s lettering is erased ("fill", "inpaint":
    `RegionStyle.own_erase`, `Pipeline._own_erase`); None for the automatic erase."""
    own = _style_of(region, style)
    return own if own is not None and own.own_erase else None


def _own_erase_key(region: TextRegion) -> tuple[Any, ...]:
    """What of the person's own erase (`RegionStyle.erase` and its colour and growth) the region's erase depends on,
    for its key (`Pipeline.erase_key`); nothing for the automatic erase, whose key is as it was. A region a translation
    file gave its mask (`TextRegion.layers`) adds the hole as placed and its erase layer."""
    own = getattr(region, "style", None)
    lay = getattr(region, "layers", None)
    extra: tuple[Any, ...] = ()
    if lay is not None and lay.hole is not None:
        item = line_layers.layer(lay.record, "erase")
        extra = ("layers", lay.at, lay.hole.shape, hashlib.sha256(np.packbits(lay.hole).tobytes()).hexdigest(),
                 lay.place.trusted, hashlib.sha256(item["svg"].encode("utf-8")).hexdigest() if item else "")
    if own is None or not own.erase:
        return extra
    return ("own", own.erase, own.erase_colour, own.erase_grow) + extra


IMPORT_ORIGIN = "import:"  # what a line a translation file brought has as its origin (`packs.ORIGIN`)
_READ_FRAME = threading.local()  # rgb: the frame this thread's page was read on (`_read_on`)


@contextmanager
def _read_on(rgb: np.ndarray | None) -> Iterator[None]:
    """Within: the lines this thread stores were read on the frame *rgb* (`Pipeline._store_regions`,
    `_add_completed`: their lettering masks, `_mask_record`). Passed beside the calls, not through them, so that
    the stores' call shape stays as it was."""
    saved = getattr(_READ_FRAME, "rgb", None)
    _READ_FRAME.rgb = rgb
    try:
        yield
    finally:
        _READ_FRAME.rgb = saved


def _take_note(region: TextRegion, note: Any) -> None:
    """The reader's facts about a region and its formatting (*note*: `annotations.RegionNote`) put on *region*: who says
    it, its kind, whether its sentence goes on, the remark, the subject it leaves out, the region editor's formatting
    (None where it formats nothing)."""
    region.speaker, region.tag, region.continues, region.remark = note.speaker, note.kind, note.continues, note.note
    region.subject = note.subject
    region.style = None if note.style.is_empty else note.style


def _placeable(cb: CachedBubble) -> bool:
    """Whether a cached line a translation file brought carries its lettering's mask: then it is shown where the mask
    lies, found by the page's reading or not (`Pipeline._apply_cached`)."""
    return bool(cb.layers and cb.layers.get("mask") and cb.origin.startswith(IMPORT_ORIGIN))


def _styled_lettering(region: TextRegion, style: RegionStyle | None = None) -> bool:
    """Whether *region*'s lettering formatted as *style* (None: its own, `TextRegion.style`) is the person's drawn
    lettering - effects set, or the erase chosen (`RegionStyle.effects`, `RegionStyle.erase` "fill" or "inpaint") -,
    which a translation file holds as outlines (`Pipeline._set_text` keeps the calls that draw it); never a line a file
    brought that is still as it came."""
    style = style if style is not None else getattr(region, "style", None)
    lay = getattr(region, "layers", None)
    if lay is not None and lay.intact:
        return False
    return line_layers.drawn_style(style)


def _moved_calls(calls: Sequence[recorder.Call], dx: int, dy: int) -> list[recorder.Call]:
    """*calls* drawn on a part of the page whose corner is (*dx*, *dy*), as drawn on the page."""
    shift = np.array([[1.0, 0.0, dx], [0.0, 1.0, dy]])
    out = []
    for c in calls:
        frame = shift if c.frame is None else np.hstack([c.frame[:, :2], c.frame[:, 2:] + shift[:, 2:]])
        clip = None if c.clip is None else tuple(np.asarray(ring) + (dx, dy) for ring in c.clip)
        out.append(replace(c, frame=frame, clip=clip))
    return out


def _own_reach(page: np.ndarray, r: TextRegion) -> Box | None:
    """The most of the page (*page*'s size) that *r*'s erase as the person set it ("fill", "inpaint":
    `Pipeline._own_erase`) may paint: its box and its lettering's (`artwork.around`, what `artwork.art_mask` follows),
    grown by the hole's widening (`RegionStyle.erase_grow`) and what the fills take past a hole (`artwork.TONE_GROW`
    and a pixel); None for the automatic erase and a region left as drawn."""
    own = _erased_as_set(r)
    if own is None:
        return None
    h, w = page.shape[:2]
    d = int(round(max(0.0, own.erase_grow) * max(0, r.height))) + artwork.TONE_GROW + 1
    x0, y0, x1, y1 = _union(r.bbox, artwork.around(page, artwork.box_of(page, r), pagescale.of(r)))
    return max(0, x0 - d), max(0, y0 - d), min(w, x1 + d), min(h, y1 + d)


EFFECTS_EXTRA_EMS = 0.2  # em past the effects' own reach: the automatic outline their stroke stands in for, rounding


def _effects_reach(region: TextRegion, style: RegionStyle | None = None) -> int:
    """How far (px) past *region*'s box its lettering's effects may draw (`RegionStyle.effects`, in *style* or its own:
    `_style_of`): their strokes, shadow and treatments at the largest size it may be set at - its fixed size at its
    page's height, else its box's longer side -, `EFFECTS_EXTRA_EMS` more, half of what the spaces of its text widen by
    (`compose.word_room`: a line keeps its middle; at most the longer side), and its box's longer side again where the
    letters are moved one by one, leant or made wider, or the word is bent; 0 without effects.
    (`render.effects.Picture.bounds` holds what they drew; this is the room they are drawn in.)"""
    own = _style_of(region, style)
    effects = effects_of(own)
    if own is None or effects is None:
        return 0
    from .render.effects import compose, sizing  # (the effects' own reach: what the drawing's canvas takes)

    longer = max(region.width, region.height, 1)
    size = own.at_height(region.page_height).size or longer
    reach = (compose._margin(effects, effects.strokes) + EFFECTS_EXTRA_EMS) * size
    widen = compose.word_room(effects)
    if widen > 0:
        spaces = sum(1 for ch in (region.translated_text or "").strip() if ch.isspace())
        room = widen * size + 2.0 * sizing.EDGE_PX * len(effects.strokes)  # (each ring at least its floor)
        reach += min(longer, room * spaces / 2.0)
    if effects.warp.active or effects.per_letter or effects.shaped:
        reach += longer
    return int(math.ceil(reach))


def _plated_beside(region: TextRegion, style: RegionStyle | None = None) -> bool:
    """Whether *region* may be set on a plate beside it on a page in colour (`TextRegion.beside`): kept as drawn (by
    the erase, `TextRegion.kept`, or by the person: `_left_as_drawn`), or lettering set on the page whose erase may be
    judged failed; never where the person set how it is erased (`_erased_as_set`). *style* as for `_style_of`."""
    if region.beside is None:
        return False
    if _left_as_drawn(region, style):
        return True
    if _erased_as_set(region, style) is not None:
        return False
    return bool(region.kept) or (PLATE_FAILED and region.kind in ON_ART_KINDS)


def _changed_box(box: Box, window: Box, before: np.ndarray, page: np.ndarray) -> Box:
    """*box* grown over the pixels of *page* in *window* that differ from *before* (that part as it was)."""
    x0, y0, x1, y1 = window
    ys, xs = np.nonzero(np.any(page[y0:y1, x0:x1] != before, axis=2))
    if not xs.size:
        return box
    return _union(box, (x0 + int(xs.min()), y0 + int(ys.min()), x0 + int(xs.max()) + 1, y0 + int(ys.max()) + 1))


def _meets(a: Box, b: Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _changed_part(window: Box, before: np.ndarray, page: np.ndarray) -> Box:
    """The box of the pixels of *page* in *window* that differ from *before* (that part as it was); (0, 0, 0, 0)."""
    x0, y0, x1, y1 = window
    ys, xs = np.nonzero(np.any(page[y0:y1, x0:x1] != before, axis=2))
    if not xs.size:
        return 0, 0, 0, 0
    return x0 + int(xs.min()), y0 + int(ys.min()), x0 + int(xs.max()) + 1, y0 + int(ys.max()) + 1


def _within(a: Box, b: Box) -> bool:
    """Whether the box *a* lies within *b* (an empty *a* does)."""
    return a[2] <= a[0] or a[3] <= a[1] or (b[0] <= a[0] and b[1] <= a[1] and a[2] <= b[2] and a[3] <= b[3])


def _grow(box: Box, d: int, w: int, h: int) -> Box:
    return max(0, box[0] - d), max(0, box[1] - d), min(w, box[2] + d), min(h, box[3] + d)


def _meeting(start: Sequence[Box], parts: dict[Any, Box]) -> list[Any]:
    """The keys of *parts* (key -> a part of the page) whose part meets one of *start*, or in turn the part of one
    found so (`PageFill._letter`): those a change within *start* reaches, in their order in *parts*."""
    reach = list(start)
    found: list[Any] = []
    grew = True
    while grew:
        grew = False
        for key, box in parts.items():
            if key not in found and any(_meets(box, b) for b in reach):
                found.append(key)
                reach.append(box)
                grew = True
    return found


def _union(a: Box, b: Box) -> Box:
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _center(box: Box) -> tuple[float, float]:
    return ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)


def _inside(box: Box, point: tuple[float, float]) -> bool:
    return box[0] <= point[0] < box[2] and box[1] <= point[1] < box[3]
