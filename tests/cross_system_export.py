"""The export that carries a reader's translations from one system to another (tests/test_cross_system_export.py): an
invented book made the same way on every system, and the maker that writes its encrypted export once on a system for
the repository - tests/fixtures/export-from-<system>.taslation-cache, with what it was made with beside it in
export-from-<system>.json (the system, the versions of Python, NumPy and OpenCV, each page's pixels' SHA-256 and the
fingerprint OpenCV computed of them there).

The saved files themselves never move to another system: Windows seals them with DPAPI for one Windows user on one
computer, Linux and macOS with a key that user's secret store keeps (`taslation.protect`). An export is what moves:
this one is the earlier encrypted export (`taslation.backup`: scrypt and AES-256-GCM, its passphrase its only
protection), which TASlation no longer writes - a book's translations go out as mangamod files (`taslation.packs`) -
but still imports; its writer is the tests' own, `tests/old_export.py`, byte for byte that version's format. An import
saves what the file holds through the stores, sealed again in the importing system's way. So each system's file is
made on that system and read by the other's: a test on the same system would only show the code agrees with itself.

Made once on each system, from the repository's folder, with a state folder of its own (nothing of a reader's is read:
the stores it fills lie in a temporary folder of its own, deleted afterwards)::

    python tests/cross_system_export.py --out tests/fixtures/export-from-windows.taslation-cache

The Linux one is made by the Linux workflow at each run and the macOS one by the macOS workflow, each kept with that
run's output (docs/DEVELOPMENT.md, "An export between systems", says how it is fetched and committed).

The book is invented (`SERIES`, `BOOK`), and so are its lines and its series sheet. Its pages are drawn with NumPy
alone: rectangles, filled ellipses and their rings, stripes - whole numbers only, no font, no smoothing - so their
pixels are the same on every system and with every version of the libraries; what differs between systems, if
anything, is what OpenCV computes of them: the fingerprint (`taslation.fingerprint`), which the cache finds a page by.
The salt and the nonce of the file are random, as in every export; everything else made here is fixed. The
passphrase is a test's, named here (`TEST_PASSPHRASE`), and the file is written with it as typed with a Japanese
input method (`TYPED_WHEN_MADE`: full-width spaces, the accent typed apart), so that opening it with the plain one
shows the passphrase is read alike on both systems (`backup._normal`)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np

SERIES = "Saltmarsh Lamplighters"  # an invented series: no book of a store, no sample set's
BOOK = f"{SERIES} 2"
MODEL = "fixture-translator:2b"
LANGUAGE = "English"
SUFFIX = ".taslation-cache"  # (not .stcache, which .gitignore keeps out of the repository as a reader's own export)
SYSTEMS = ("windows", "linux", "macos")  # the systems a file is made on, as its name says it (`fixture_path`)

# the passphrase the files are opened with, and as it was typed when they were written: the same words with a Japanese
# input method's full-width spaces and the accent typed apart (NFD) - one key (`backup._normal`: spaces, then NFC)
TEST_PASSPHRASE = "Saltmarsh café lamplighters 潮見"
FULL_WIDTH_SPACE, NO_BREAK_SPACE = chr(0x3000), chr(0xA0)  # (written so: no invisible character in the source)
TYPED_WHEN_MADE = unicodedata.normalize("NFD", TEST_PASSPHRASE.replace(" ", FULL_WIDTH_SPACE))

GROUND = 43  # the viewer's dark ground round the page
PAPER = 255
INK = 0
PAGE_SIZE = (600, 848)  # width, height of a page (both even: the half-size drawing is a mean of 2 x 2 pixels)
FRAME_SIZE = (1000, 900)  # the viewer's frame the page is shown in
PAGE_AT = (200, 26)  # where the page's top left corner lies in the frame (even: the half size keeps it whole)


@dataclass(frozen=True)
class Bubble:
    """A bubble drawn on a page (*box* in the page's pixels) and what the cache keeps for it: the translation, and the
    marks a bubble of a reader's cache may carry."""

    box: tuple[int, int, int, int]
    text: str
    note: str = ""
    angle: float = 0.0
    edited: bool = False
    reused: bool = False
    sfx: bool = False
    large: tuple[int, int, float] | None = None


@dataclass(frozen=True)
class Page:
    seed: int  # the page's art (`_Numbers`)
    bubbles: tuple[Bubble, ...]


# the invented book's three pages and their invented lines (some letters outside ASCII among them)
PAGES = (
    Page(11, (Bubble((70, 90, 250, 230), "The lamps of Saltmarsh are lit — every one!"),
              Bubble((330, 330, 520, 470), "Mina… the tide is turning.", edited=True))),
    Page(23, (Bubble((90, 110, 280, 250), "The café closes at the third bell.",
                     note="The third bell's name is a pun on a fish."),
              Bubble((350, 520, 530, 640), "CLANG", angle=12.5, sfx=True),
              Bubble((60, 620, 240, 780), "Wait for me, Lampwarden — NOW!", large=(25, 29, 1.4)))),
    Page(37, (Bubble((320, 70, 530, 220), "Mina!", reused=True),
              Bubble((70, 430, 280, 600), "Saltmarsh never sleeps, not while one lamp still burns."))),
)

# the short lines the book keeps for reuse (`linememo`: never the Japanese, a keyed hash of it), with a secret of the
# book's own that is fixed here (a reader's is random) and the translator's scope
LINE_SECRET = bytes(range(32))
LINE_TRANSLATOR = SimpleNamespace(name="plamo", model=MODEL)
KEPT_LINES = (("ミナ！", "Mina!"), ("灯守さま", "Lampwarden!"))

# the series sheet: terms, a character, a name declined as no person's, the style guide
TERMS = (("潮見ミナ", "Mina Shiomi", "the lamplighters' apprentice"), ("塩沼", "Saltmarsh", "the town"))
CHARACTER = dict(name="灯守", rendering="the Lampwarden", gender="male", age="elderly", pronoun="わし",
                 style="slow, old-fashioned", role="Mina's teacher", addresses={"潮見ミナ": "Mina"})
NOT_NAMES = ("三番鐘",)
DETAILS = dict(title=SERIES, volume="2")


class _Numbers:
    """Whole numbers from a seed, the same on every system: a linear congruential generator (the constants of
    Numerical Recipes), never Python's or NumPy's generators, whose algorithms a version may change."""

    def __init__(self, seed: int) -> None:
        self.state = seed & 0xFFFFFFFF

    def below(self, n: int) -> int:
        self.state = (1664525 * self.state + 1013904223) & 0xFFFFFFFF
        return (self.state >> 8) % n


def _ellipse(box: tuple[int, int, int, int]) -> tuple[slice, slice, np.ndarray]:
    """The filled ellipse inscribed in *box* (x0, y0, x1, y1; x1 and y1 past its last pixel): its rows and columns and
    the mask over them, computed in whole numbers (the centre and the radii doubled; int64 on every system)."""
    x0, y0, x1, y1 = box
    yy = np.arange(y0, y1, dtype=np.int64)[:, None]
    xx = np.arange(x0, x1, dtype=np.int64)[None, :]
    rx2, ry2 = x1 - x0, y1 - y0  # the diameters: twice the radii
    dx, dy = 2 * xx - (x0 + x1 - 1), 2 * yy - (y0 + y1 - 1)  # twice the distance from the centre
    return slice(y0, y1), slice(x0, x1), (dx * ry2) ** 2 + (dy * rx2) ** 2 <= (rx2 * ry2) ** 2


def _fill_ellipse(page: np.ndarray, box: tuple[int, int, int, int], value: int) -> None:
    rows, cols, mask = _ellipse(box)
    page[rows, cols][mask] = value


def _frame_rect(page: np.ndarray, box: tuple[int, int, int, int], width: int, value: int) -> None:
    """The outline of *box*, *width* pixels wide, inside it."""
    x0, y0, x1, y1 = box
    page[y0:y0 + width, x0:x1] = value
    page[y1 - width:y1, x0:x1] = value
    page[y0:y1, x0:x0 + width] = value
    page[y0:y1, x1 - width:x1] = value


def page_pixels(index: int) -> np.ndarray:
    """The page *index* of `PAGES` as the book draws it (grey levels, PAGE_SIZE): four framed panels whose borders the
    seed moves, blots and screen tones in them, and the page's bubbles - white, with a black ring - over them."""
    page_def = PAGES[index]
    numbers = _Numbers(page_def.seed)
    w, h = PAGE_SIZE
    page = np.full((h, w), PAPER, np.uint8)
    split_y = 280 + numbers.below(40)  # the panels' rows and the second row's two columns
    split_x = 280 + numbers.below(60)
    low_y = 560 + numbers.below(30)
    panels = ((20, 20, w - 20, split_y), (20, split_y + 16, split_x, low_y),
              (split_x + 16, split_y + 16, w - 20, low_y), (20, low_y + 16, w - 20, h - 20))
    for x0, y0, x1, y1 in panels:
        page[y0:y1, x0:x1] = 235 - 10 * numbers.below(3)  # the panel's ground
        for _ in range(4):  # blots of art
            bw, bh = 30 + numbers.below(70), 25 + numbers.below(60)
            bx = x0 + 8 + numbers.below(max(1, x1 - x0 - bw - 16))
            by = y0 + 8 + numbers.below(max(1, y1 - y0 - bh - 16))
            _fill_ellipse(page, (bx, by, bx + bw, by + bh), 60 + 10 * numbers.below(14))
        tx, ty = x0 + 10 + numbers.below(40), y0 + 10 + numbers.below(30)  # a screen tone: stripes
        tone = page[ty:min(y1 - 10, ty + 60), tx:min(x1 - 10, tx + 120)]
        tone[(np.arange(tone.shape[0]) % 6) < 2, :] = 90
        _frame_rect(page, (x0, y0, x1, y1), 3, INK)
    for bubble in page_def.bubbles:
        x0, y0, x1, y1 = bubble.box
        _fill_ellipse(page, bubble.box, INK)  # the ring: the ellipse in ink, then the inner one white
        _fill_ellipse(page, (x0 + 3, y0 + 3, x1 - 3, y1 - 3), PAPER)
    return page


def frame_pixels(index: int) -> np.ndarray:
    """The viewer's frame showing the page *index* alone on its dark ground: RGB (each channel the same grey, which
    the pipeline's conversion to grey keeps exactly), FRAME_SIZE."""
    w, h = FRAME_SIZE
    gray = np.full((h, w), GROUND, np.uint8)
    pw, ph = PAGE_SIZE
    x, y = PAGE_AT
    gray[y:y + ph, x:x + pw] = page_pixels(index)
    return np.repeat(gray[:, :, None], 3, axis=2)


def half_size(rgb: np.ndarray) -> np.ndarray:
    """*rgb* at half its size: the mean of each 2 x 2 pixels, rounded half up (the viewer showing the page in a
    smaller window; whole numbers, the same everywhere)."""
    a = rgb.astype(np.uint16)
    return ((a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2] + 2) // 4).astype(np.uint8)


def frame_box(box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """A box of the page's pixels in the frame's."""
    x, y = PAGE_AT
    return box[0] + x, box[1] + y, box[2] + x, box[3] + y


def pixels_sha256(rgb: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(rgb).tobytes()).hexdigest()


def unit_of(index: int, rgb: np.ndarray | None = None) -> Any:
    """The page unit the pipeline finds in the frame of page *index* (or in *rgb*, that frame as shown elsewhere): its
    content box, fingerprint and aspect, computed here (`fingerprint.analyze`)."""
    from taslation import fingerprint

    units = fingerprint.analyze(frame_pixels(index) if rgb is None else rgb)
    if len(units) != 1:
        raise AssertionError(f"page {index}: {len(units)} page units found, one drawn")
    return units[0]


def build(stores: Any) -> list[Any]:
    """The invented book written into *stores* (`rename.Stores`) as a reader's TASlation keeps it: its translations
    (the cache: pages fingerprinted here, bubbles with their marks, the colophon's details, the short lines kept for
    reuse), its page information (regions added and ignored, notes with speaker, kind, subject and formatting, the
    book's settings, reading direction, an area ignored on every page, the order the pages were seen in), its series
    sheet and its series' defaults - every part of an export's payload (`backup.PAYLOAD_SCHEMA` 2). Returns the pages'
    units, in the book's order."""
    from taslation import linememo
    from taslation.annotations import BookArea, CharacterSheet, LetteringStyle, RegionStyle
    from taslation.cache import CachedBubble, CachedPage
    from taslation.locate_large import checked

    units = [unit_of(i) for i in range(len(PAGES))]
    cache = stores.cache.open(BOOK, MODEL, LANGUAGE)
    cache.set_details(**DETAILS)
    cache.lines.rings.append(linememo.Ring(LINE_SECRET))
    for seq, (page, unit) in enumerate(zip(PAGES, units)):
        bubbles = []
        for b in page.bubbles:
            if b.large is not None and checked(b.text, b.large) != b.large:
                raise AssertionError(f"{b.text!r}: {b.large} is no part of it to set larger")
            bubbles.append(CachedBubble(box=unit.normalize(frame_box(b.box)), text=b.text, note=b.note, angle=b.angle,
                                        edited=b.edited, reused=b.reused, sfx=b.sfx, large=b.large))
        cache.add(CachedPage(fingerprint=unit.fingerprint, aspect=unit.aspect, seq=seq, bubbles=bubbles))
    scope = linememo.scope(LINE_TRANSLATOR, LANGUAGE)
    for japanese, english in KEPT_LINES:
        key = linememo.material(japanese)
        if key is None or not cache.lines.put(scope, key, english, edited=english == "Lampwarden!"):
            raise AssertionError(f"{japanese!r} is no line kept for reuse")
    cache.save()

    ann = stores.annotations.open(BOOK)
    first, second = units[0], units[1]
    ann.add_box(first.fingerprint, first.aspect, (0.05, 0.9, 0.3, 0.97), "ignore")
    ann.add_box(second.fingerprint, second.aspect, (0.6, 0.05, 0.9, 0.15), "add")
    talk = first.normalize(frame_box(PAGES[0].bubbles[1].box))
    ann.page(first.fingerprint, first.aspect).set_note(talk, speaker="Mina", kind="speech", subject="she",
                                                        style=RegionStyle(align="left", italic=True))
    shout = second.normalize(frame_box(PAGES[1].bubbles[2].box))
    ann.page(second.fingerprint, second.aspect).set_note(shout, speaker="Mina", kind="shout",
                                                         note="She calls him by his title, not his name.")
    ann.set_settings({"text_scale": 1.1, "detect_dark_bubbles": True})
    ann.reading_direction = "rtl"
    ann.add_area(BookArea.around((0.45, 0.95, 0.55, 0.985), "", first.aspect))
    for unit in units:
        ann.record_sequence(unit.fingerprint, unit.aspect)
    ann.save()

    sheet = stores.sheets.open(SERIES, LANGUAGE)
    for term, rendering, note in TERMS:
        sheet.set(term, rendering, note)
    sheet.set_character(CharacterSheet(**CHARACTER))
    sheet.not_names.extend(NOT_NAMES)
    sheet.style.honorifics = "keep"
    sheet.style.tone = "a quiet seaside drama"
    sheet.style.rules = ["The bells keep their Japanese names."]
    sheet.style.lettering = {"shout": LetteringStyle(bold=True, colour="#802020")}
    sheet.save()

    defaults = stores.annotations.series.open(SERIES)
    defaults.settings = {"text_scale": 1.1, "translate_sfx": False}
    defaults.reading_direction = "rtl"
    defaults.areas = [BookArea.around((0.45, 0.95, 0.55, 0.985), "", first.aspect)]
    defaults.save()
    return units


def stores_in(root: Path) -> Any:
    """The stores a state folder at *root* has (`rename.Stores`)."""
    from taslation.annotations import AnnotationStore, GlossaryStore
    from taslation.cache import CacheStore
    from taslation.rename import Stores

    return Stores(CacheStore(root / "cache"), AnnotationStore(root / "annotations"), GlossaryStore(root / "glossary"))


def _named(value: Any, names: dict[str, str]) -> Any:
    """*value* (a store's JSON) with each fingerprint of *names* replaced by the page it is ("page 0"), and the times a
    save writes ("updated", "created") left out."""
    if isinstance(value, str):
        return names.get(value, value)
    if isinstance(value, list):
        return [_named(v, names) for v in value]
    if isinstance(value, dict):
        return {k: _named(v, names) for k, v in value.items() if k not in ("updated", "created")}
    return value


def facts(stores: Any) -> dict[str, Any]:
    """What *stores* hold of the invented book, read through the stores as any part of TASlation reads them, in plain
    values: its pages by their order rather than by their fingerprints (those a test compares on their own), so that
    the book imported on another system and the book made here compare equal when they hold the same."""
    from taslation import linememo

    cache = stores.cache.open(BOOK, MODEL, LANGUAGE)
    pages = sorted(cache.pages, key=lambda p: p.seq)
    names = {p.fingerprint: f"page {i}" for i, p in enumerate(pages)}
    scope = linememo.scope(LINE_TRANSLATOR, LANGUAGE)
    kept = {japanese: cache.lines.find(scope, linememo.material(japanese) or "") for japanese, _english in KEPT_LINES}
    return {
        "cache": {"book": cache.book, "model": cache.model, "language": cache.language, "details": dict(cache.details),
                  "pages": [_named(p.to_json(), names) for p in pages],
                  "lines": {j: (e.text, e.edited) if e is not None else None for j, e in kept.items()}},
        "annotations": _named(stores.annotations.open(BOOK).to_json(), names),
        "sheet": _named(stores.sheets.open(SERIES, LANGUAGE).to_json(), names),
        "defaults": _named(stores.annotations.series.open(SERIES).to_json(), names),
    }


def fixture_path(system: str, folder: Path | None = None) -> Path:
    """The export file made on *system* ("windows", "linux", "macos") as the repository keeps it."""
    return (folder or Path(__file__).resolve().parent / "fixtures") / f"export-from-{system}{SUFFIX}"


def this_system() -> str:
    """This system as a file's name says it: "windows", "linux", "macos" or another family (`osys.family`)."""
    from taslation import osys

    return osys.family()


def make(out: Path) -> dict[str, Any]:
    """Write the invented book's export to *out*, made here: its stores filled in a temporary folder of their own
    (sealed as this system seals saved files), exported with the real scrypt parameters (`backup.KDF`) under
    `TYPED_WHEN_MADE` by the earlier version's writer (`old_export`); and beside it, *out* with ``.json`` for its
    suffix, what it was made with. Returns that."""
    import cv2
    import old_export

    import taslation
    from taslation import backup

    with tempfile.TemporaryDirectory(prefix="taslation-fixture-") as folder:
        stores = stores_in(Path(folder))
        units = build(stores)
        done = old_export.export_books(stores, [(BOOK, LANGUAGE)], out, TYPED_WHEN_MADE)
    if (done.books, done.pages, done.annotations, done.sheets, done.defaults, done.left_out) != (1, len(PAGES), 1, 1,
                                                                                                    1, 0):
        raise AssertionError(f"the export holds less than the book has: {done}")
    made = {
        "made_on": this_system(),
        "platform": f"{platform.system()} {platform.release()}",
        "machine": platform.machine(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "opencv": cv2.__version__,
        "taslation": taslation.__version__,
        "kdf": dict(backup.KDF),
        "passphrase": "TEST_PASSPHRASE of tests/cross_system_export.py, typed as TYPED_WHEN_MADE",
        "book": BOOK,
        "pages": [{"pixels_sha256": pixels_sha256(frame_pixels(i)), "fingerprint": u.fingerprint,
                   "aspect": round(u.aspect, 4), "box": list(u.box)} for i, u in enumerate(units)],
    }
    out.with_suffix(".json").write_text(json.dumps(made, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                                        newline="\n")
    return made


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the invented book's encrypted export, made on this system, "
                                                 "for tests/test_cross_system_export.py.")
    parser.add_argument("--out", type=Path, required=True, help="the export file to write (export-from-<system>"
                                                                f"{SUFFIX}); what it was made with goes beside it")
    parser.add_argument("--force", action="store_true", help="write over a file there")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:  # (this checkout's code first: another checkout's editable install comes after it)
        sys.path.insert(0, str(root))
    import taslation

    if Path(taslation.__file__).resolve().parent != root / "taslation":
        parser.error(f"taslation is imported from {Path(taslation.__file__).parent}, not from this checkout: the file "
                     f"is made by the code beside it")
    want = f"export-from-{this_system()}{SUFFIX}"
    if args.out.name != want:
        parser.error(f"made on this system, the file is named {want}")
    if args.out.exists() and not args.force:
        parser.error(f"{args.out} exists (--force to write over it)")
    if not os.environ.get("TASLATION_STATE_DIR"):
        parser.error("set TASLATION_STATE_DIR to a folder of its own (nothing of a reader's is to be read)")
    made = make(args.out)
    print(f"{args.out}: {len(made['pages'])} pages, made on {made['made_on']} ({made['platform']}, Python "
          f"{made['python']}, NumPy {made['numpy']}, OpenCV {made['opencv']})")
    for i, page in enumerate(made["pages"]):
        print(f"  page {i}: fingerprint {page['fingerprint']} aspect {page['aspect']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
