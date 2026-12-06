"""Pages and erases lettered in this session, and the last detections, kept in memory so that a page shown again comes
back at once.

Nothing here is written anywhere: the pixels and regions stay in RAM, within a byte budget, and go with the process
(or `clear`).

* `ShownPages`: a page from the cache, lettered (`Pipeline.process`), by the digest of the capture's pixels in its
  capture area and a signature of everything its lettering was made from (the cache entries and the reader's
  annotations of its units, the settings, the series sheet's lettering, the models in use). Shown again - the same
  pixels, nothing of that changed - the page is the stored lettering laid over the new capture: no detection, no
  erase, no typesetting. Any change of a translation, a note, a style, a setting or a single pixel of the capture
  area gives another key, and the page is lettered from scratch.
* `ErasedRegions`: what erasing a region did (the inpainting model on the art, most of all), by `Pipeline.erase_key`
  (the region, the settings of the erase and the pixels round it, `pageimages.ErasedRegion`): a page shown again whose
  pixels changed elsewhere (the pointer over another bubble) takes the erase of every other region from here.
* `Detections`: the last few captures' detections (`Pipeline._detect_kept`), geometry alone - no pixel of the page,
  nothing read -, by the digest of the capture's pixels in its capture area and what the detection depends on besides
  them: the same pixels detected again (the lettering ahead of a page's next showing, a page job of a frame read
  before, the backlog's read of a page a job detected) take copies of them in place of a detection.
"""

from __future__ import annotations

import copy
import hashlib
import threading
import weakref
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Sequence

import cv2
import numpy as np

SHOWN_BUDGET = 96 * 1024 * 1024  # bytes of lettering kept for the pages shown (a page is a few MB at most)
ERASED_BUDGET = 64 * 1024 * 1024  # bytes of erased pixels kept for the regions erased live
# the detections kept (`Detections`): at most this many captures, within this many bytes of their regions' masks and
# shapes - a page of the sample set is some 0.3 MB, a full-screen spread dense with text a few MB
DETECTED_ENTRIES = 4
DETECTED_BUDGET = 16 * 1024 * 1024
REGION_BYTES = 512  # bytes counted for a region kept besides its arrays (the object, its boxes and fields)
ROWS_STEP = 16  # `rows_digest`: one row of the capture area in this many


def pixels_digest(rgb: np.ndarray, box: tuple[int, int, int, int]) -> bytes:
    """A digest of *rgb*'s pixels in *box* (and of its shape): what tells one capture of a page from another."""
    x0, y0, x1, y1 = box
    h = hashlib.blake2b(digest_size=20)
    h.update(repr((rgb.shape, box)).encode())
    h.update(np.ascontiguousarray(rgb[y0:y1, x0:x1]).data)
    return h.digest()


def rows_digest(rgb: np.ndarray, box: tuple[int, int, int, int]) -> bytes:
    """A digest of one row in `ROWS_STEP` of *rgb*'s pixels in *box* (and of its shape): what tells most captures
    apart (another page, a picture drawn sharper, the page moved) in a sixteenth of `pixels_digest`'s time (some 1.3 ms
    on a 2560 x 1440 capture, against 20). Never the proof that two captures are the same: `pixels_digest` is."""
    x0, y0, x1, y1 = box
    h = hashlib.blake2b(digest_size=16)
    h.update(repr((rgb.shape, box, ROWS_STEP)).encode())
    h.update(np.ascontiguousarray(rgb[y0:y1:ROWS_STEP, x0:x1]).data)
    return h.digest()


def signature(*parts: Any) -> bytes:
    """A digest of the reprs of *parts*: the inputs of a page's lettering besides its pixels."""
    h = hashlib.blake2b(digest_size=20)
    for part in parts:
        h.update(repr(part).encode("utf-8", "replace"))
        h.update(b"\x00")
    return h.digest()


@dataclass
class ShownPage:
    """A lettered page: where it differs from its capture (*box*, the packed *changed* mask in it, the *pixels*
    there) and its regions as the render left them (copies: a page handed out is never the one kept)."""

    box: tuple[int, int, int, int]
    changed: np.ndarray  # np.packbits of the changed mask in box, row-major
    pixels: np.ndarray  # (n, 3) uint8: the lettered page's pixels where it changed
    regions: list[Any]
    notes: list[str]
    seq: int | None

    @property
    def nbytes(self) -> int:
        return int(self.changed.nbytes + self.pixels.nbytes) + sum(_region_bytes(r) for r in self.regions)

    def lay_over(self, rgb: np.ndarray) -> np.ndarray:
        """The lettering on a copy of the capture *rgb* (of the page's size)."""
        out = rgb.copy()
        x0, y0, x1, y1 = self.box
        if x1 > x0 and y1 > y0:
            n = (x1 - x0) * (y1 - y0)
            mask = np.unpackbits(self.changed, count=n).reshape(y1 - y0, x1 - x0).astype(bool)
            out[y0:y1, x0:x1][mask] = self.pixels
        return out


def changed_pixels(before: np.ndarray, after: np.ndarray) -> tuple[tuple[int, int, int, int], np.ndarray | None]:
    """Where two pages of one size (H x W x 3, uint8) differ: the box of the pixels that differ and the mask of them
    in it (bool), or ((0, 0, 0, 0), None) when none does. (OpenCV's: a third of numpy's time on a full-screen frame.)"""
    diff = cv2.absdiff(np.ascontiguousarray(before), np.ascontiguousarray(after))
    if diff.ndim == 3:
        channels = cv2.split(diff)
        diff = channels[0]
        for c in channels[1:]:
            diff = cv2.max(diff, c)
    x, y, w, h = cv2.boundingRect(diff)
    if w == 0 or h == 0:
        return (0, 0, 0, 0), None
    return (x, y, x + w, y + h), diff[y:y + h, x:x + w] > 0


def _copied(regions: Sequence[Any], keep_inpainted: bool = True) -> list[Any]:
    """Deep copies of *regions*: a page handed out shares nothing with the one kept, so that what is done to its
    regions (an edit, an erase that cuts a mask back) never reaches the next showing. Without *keep_inpainted*,
    without what the inpainting model filled in for them (its erase is kept by `ErasedRegions`): the mark that it
    shows the model's fill stays (`artwork.FILLED`), as does a mark that its fill is owed or was given up
    (`artwork.LATER`, `artwork.DROPPED`: no pixels)."""
    out = [copy.deepcopy(r) for r in regions]
    if not keep_inpainted:
        from .artwork import FILLED

        for r in out:
            if isinstance(getattr(r, "inpainted", None), tuple):
                r.inpainted = FILLED
    return out


def _region_bytes(r: Any) -> int:
    mask = getattr(r, "mask", None)
    return int(mask.nbytes) if isinstance(mask, np.ndarray) else 0


class ShownPages:
    """The pages lettered from the cache this session (`ShownPage`), by key, within *budget* bytes (the oldest
    shown goes first). Safe to use from several threads."""

    def __init__(self, budget: int = SHOWN_BUDGET):
        self.budget = int(budget)
        self._pages: OrderedDict[bytes, ShownPage] = OrderedDict()
        self._used = 0
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def __len__(self) -> int:
        return len(self._pages)

    def get(self, key: bytes) -> tuple[list[Any], ShownPage] | None:
        """The page kept under *key* (marked as shown last) and copies of its regions; None when none is."""
        with self._lock:
            page = self._pages.get(key)
            if page is None:
                self.misses += 1
                return None
            self._pages.move_to_end(key)
            self.hits += 1
        return _copied(page.regions), page

    def has(self, key: bytes) -> bool:
        """Whether a page is kept under *key* (not counted, nor marked as shown)."""
        with self._lock:
            return key in self._pages

    def put(self, key: bytes, original: np.ndarray, lettered: np.ndarray, regions: Sequence[Any],
            notes: Sequence[str], seq: int | None) -> None:
        """Keep the page *lettered* from the capture *original* under *key*, with copies of its *regions*."""
        box, part = changed_pixels(original, lettered)
        if part is not None:
            changed = np.packbits(part.ravel())
            pixels = lettered[box[1]:box[3], box[0]:box[2]][part].copy()
        else:
            changed, pixels = np.zeros(0, np.uint8), np.zeros((0, 3), np.uint8)
        page = ShownPage(box, changed, pixels, _copied(regions, keep_inpainted=False), list(notes), seq)
        size = page.nbytes
        if size > self.budget:
            return
        with self._lock:
            old = self._pages.pop(key, None)
            if old is not None:
                self._used -= old.nbytes
            while self._pages and self._used + size > self.budget:
                _k, gone = self._pages.popitem(last=False)
                self._used -= gone.nbytes
            self._pages[key] = page
            self._used += size

    def clear(self) -> None:
        with self._lock:
            self._pages.clear()
            self._used = 0


@dataclass(frozen=True)
class _Erased:
    record: Any  # pageimages.ErasedRegion
    pixels: np.ndarray  # (n, 3): the erased page's pixels where the erase changed it, in its box


class ErasedRegions:
    """What the live erases of this session did (`pageimages.ErasedRegion` and the pixels it changed), by erase key,
    within *budget* bytes (the oldest first). Safe to use from several threads. ``reused`` counts the regions taken
    from here."""

    def __init__(self, budget: int = ERASED_BUDGET):
        self.budget = int(budget)
        self._items: OrderedDict[bytes, _Erased] = OrderedDict()
        self._used = 0
        self._lock = threading.Lock()
        self.reused = 0

    def __len__(self) -> int:
        return len(self._items)

    def put(self, record: Any, erased: np.ndarray, mask: np.ndarray | None = None) -> None:
        """Keep *record* (an `ErasedRegion`) with the pixels it changed on *erased* (the page after its erase; *mask*:
        `record.mask()`, when it is at hand)."""
        x0, y0, x1, y1 = record.box
        if x1 <= x0 or y1 <= y0:
            pixels = np.zeros((0, 3), np.uint8)
        else:
            pixels = erased[y0:y1, x0:x1][record.mask() if mask is None else mask].copy()
        item = _Erased(record, pixels)
        size = int(pixels.nbytes) + len(record.changed) + len(record.new_mask) + 64
        if size > self.budget:
            return
        with self._lock:
            old = self._items.pop(record.key, None)
            if old is not None:
                self._used -= int(old.pixels.nbytes) + len(old.record.changed) + len(old.record.new_mask) + 64
            while self._items and self._used + size > self.budget:
                _k, gone = self._items.popitem(last=False)
                self._used -= int(gone.pixels.nbytes) + len(gone.record.changed) + len(gone.record.new_mask) + 64
            self._items[record.key] = item
            self._used += size

    def has(self, key: bytes) -> bool:
        with self._lock:
            return key in self._items

    def take(self, key: bytes, out: np.ndarray) -> Any | None:
        """The erase kept under *key* put on *out* (only the pixels it changed); its `ErasedRegion`, or None when
        none is kept (or it does not fit on *out*)."""
        with self._lock:
            item = self._items.get(key)
            if item is not None:
                self._items.move_to_end(key)
        if item is None:
            return None
        x0, y0, x1, y1 = item.record.box
        if x1 > out.shape[1] or y1 > out.shape[0]:
            return None
        if x1 > x0 and y1 > y0:
            out[y0:y1, x0:x1][item.record.mask()] = item.pixels
        self.reused += 1
        return item.record

    def peek(self, key: bytes) -> Any | None:
        """The `ErasedRegion` kept under *key*, put on no page and not marked as used (None when none is)."""
        with self._lock:
            item = self._items.get(key)
        return item.record if item is not None else None

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._used = 0


# ------------------------------------------------------------------ the detections of the last captures
_LINKS = ("after", "adopted", "repeats")  # (a region's own regions: its classical shape, the region it took it from)


def _regions_in(regions: Sequence[Any]) -> list[Any]:
    """*regions* and the regions they hold (`_LINKS`), each once."""
    out: list[Any] = []
    seen: set[int] = set()
    todo = list(regions)
    while todo:
        r = todo.pop()
        if r is None or id(r) in seen or not hasattr(r, "mask"):
            continue
        seen.add(id(r))
        out.append(r)
        todo.extend(getattr(r, name, None) for name in _LINKS)
    return out


def _geometry(regions: Sequence[Any]) -> list[Any]:
    """Copies of *regions* as `Pipeline._detect` gave them, to keep: what they share among themselves shared as ever
    (one deep copy), and of what the session's analysis log keeps on them (`TextRegion.trace`) only the names of the
    helpers that changed them (``acted``: what the page line counts of the regions it shows) - nothing a reader read."""
    kept = copy.deepcopy(list(regions))
    traces: dict[int, Any] = {}
    for r in _regions_in(kept):
        trace = getattr(r, "trace", None)
        if not isinstance(trace, dict):
            continue
        if id(trace) not in traces:
            acted = trace.get("acted")
            traces[id(trace)] = {"acted": set(acted)} if acted else None
        r.trace = traces[id(trace)]
    return kept


def _held_bytes(regions: Sequence[Any]) -> int:
    """The bytes *regions* hold: the arrays of each region and of the regions it holds (its mask, its shape's, the
    column taken in beyond it), each once, and `REGION_BYTES` a region."""
    arrays: dict[int, int] = {}
    found = _regions_in(regions)
    for r in found:
        for value in vars(r).values():
            for v in (value if isinstance(value, tuple) else (value,)):
                if isinstance(v, np.ndarray):
                    arrays[id(v)] = int(v.nbytes)
    return sum(arrays.values()) + REGION_BYTES * len(found)


class _Held:
    """An object that takes no weak reference (a test's stand-in), held itself: called, it gives it as a weak
    reference gives its object."""

    __slots__ = ("thing",)

    def __init__(self, thing: Any):
        self.thing = thing

    def __call__(self) -> Any:
        return self.thing


def _refs(objects: Sequence[Any]) -> tuple[Any, ...]:
    """*objects* held for a check of identity that keeps none of them alive - a model let go stays let go: a weak
    reference to each (None for None; `_Held` for one that takes none)."""
    out: list[Any] = []
    for thing in objects:
        if thing is None:
            out.append(None)
            continue
        try:
            out.append(weakref.ref(thing))
        except TypeError:
            out.append(_Held(thing))
    return tuple(out)


@dataclass
class _Detected:
    coarse: Any
    refs: tuple[Any, ...]
    values: Any
    regions: list[Any]
    nbytes: int

    def fits(self, coarse: Any, objects: Sequence[Any], values: Any) -> bool:
        return (self.coarse == coarse and len(self.refs) == len(objects) and self.values == values
                and all(thing is None if ref is None else thing is not None and ref() is thing  # (gone: never)
                        for ref, thing in zip(self.refs, objects)))


class Detections:
    """The detections of the last captures this session (`Pipeline._detect_kept`), at most *entries* of them within
    *budget* bytes (`_held_bytes`; the oldest used goes first, one larger than the budget is not kept). Each is the
    regions `Pipeline._detect` found on a capture - copies, geometry alone (`_geometry`): boxes, masks, kinds, the
    classical shapes of the layout model's regions; no pixel of the page, nothing read - under the digest of the
    capture's pixels in its capture area (`pixels_digest`), with what it depends on besides them: *coarse* (what tells
    captures apart at a glance: `rows_digest`, the page units' boxes and fingerprints), *objects* (the models and
    detectors that detected, by identity, never kept alive by it: `_refs`) and *values* (the settings, the models'
    states). A detection stopped half-way is never given here. Safe to use from several threads. ``hits``,
    ``misses`` (captures looked up that none fits) and ``kept`` count the session's looks."""

    def __init__(self, entries: int = DETECTED_ENTRIES, budget: int = DETECTED_BUDGET):
        self.entries = int(entries)
        self.budget = int(budget)
        self._items: OrderedDict[bytes, _Detected] = OrderedDict()
        self._used = 0
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0
        self.kept = 0

    def __len__(self) -> int:
        return len(self._items)

    @property
    def nbytes(self) -> int:
        """The bytes held now (`_held_bytes`)."""
        return self._used

    def get(self, coarse: Any, objects: Sequence[Any], values: Any,
            digest_of: Any) -> tuple[list[Any] | None, bytes | None]:
        """Copies of the regions kept for the capture that *coarse*, *objects* and *values* describe, and its digest:
        *digest_of*() (`pixels_digest` of the capture) is asked only when a detection kept fits the rest - most
        captures looked up are told apart without it. (None, None) when none fits but the digest; (None, digest)
        when one fit the rest and its pixels were others."""
        with self._lock:
            if not any(d.fits(coarse, objects, values) for d in self._items.values()):
                self.misses += 1
                return None, None
        digest = digest_of()  # (unlocked: some ms, and another thread's look goes on meanwhile)
        with self._lock:
            held = self._items.get(digest)
            if held is None or not held.fits(coarse, objects, values):
                self.misses += 1
                return None, digest
            self._items.move_to_end(digest)
            self.hits += 1
        return copy.deepcopy(held.regions), digest  # (what is kept is never handed out, nor changed: copied unlocked)

    def put(self, digest: bytes, coarse: Any, objects: Sequence[Any], values: Any, regions: Sequence[Any]) -> bool:
        """Keep copies of *regions* - a whole detection of the capture whose pixels' digest is *digest* - with what
        it depends on besides them (`get`). Whether they are kept (not when they alone are larger than the budget)."""
        kept = _geometry(regions)
        size = _held_bytes(kept)
        if size > self.budget or self.entries <= 0:
            return False
        item = _Detected(coarse, _refs(objects), values, kept, size)
        with self._lock:
            old = self._items.pop(digest, None)
            if old is not None:
                self._used -= old.nbytes
            while self._items and (len(self._items) >= self.entries or self._used + size > self.budget):
                _k, gone = self._items.popitem(last=False)
                self._used -= gone.nbytes
            self._items[digest] = item
            self._used += size
            self.kept += 1
        return True

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._used = 0
