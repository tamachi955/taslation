"""A long dash that opens or closes a line of lettering, found past the end of the line's box.

Lettering often opens a line with a long dash (a pause: ――だったら) or closes it with one. The readers seldom write it
(the sample set's transcription holds it, the readings of the same lines leave it out), and a box drawn round the
characters - the layout model's text box above all - may stop short of it, so that its region's erase left it on the
page as drawn while the rest of the line was erased and lettered over: a dark stroke and its white ring standing among
the translation. `line_dashes` finds such a stroke past either end of the lines of a region's lettering box, so that the
box takes it in (`Pipeline._take_dashes`) and the erase takes it with its ring, as it takes the glyphs.

The lines run as the box does: a box at least as high as it is wide holds columns (a single glyph's too: a page's
dialogue is mostly set in columns), a wider one rows. A dash is a straight stroke of the lettering's ink lying on its
own (no other ink joined to it), along the line, thin across it (`THIN` of a glyph at most) and long along it (`LEAST`
of a glyph at least, `MOST` glyphs at most), solid (`SOLID` of its box), and as thick as the strokes of the glyphs
(`STROKE_LEAST` to `STROKE_MOST` of the end glyph's: a speed line, a hatching's line, is thinner) all along its middle
(`_even`: a brush's stroke of hand lettering tapers). Its axis lies
within `OFF_AXIS` of a glyph of the centre of the line's end glyph (a glyph-sized piece in the box within `END_GLYPHS`
glyphs of its end; a stroke shaped as a dash is none), it begins past the box's end (or crosses it: a box that cut it)
and within `GAP` of a glyph of that glyph, with nothing longer than a glyph between them (`_clear`: a bubble's outline
the line of the drawing beyond it crosses), on the ground its glyphs stand on (`GROUND` of the pixels round it light:
the paper, or its white ring on a drawing), with no stroke of its kind beside it (`ALONE`: speed lines and hatching
come in many). A dash set as two strokes (――) is followed from one stroke to the next in line, `GAP` apart at most.
Memory only, no model; the measures are in glyphs, so a page at any scale is judged alike.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

Box = tuple[int, int, int, int]

THIN = 0.3  # of a glyph: a dash is no thicker than this across the line ...
LEAST = 0.6  # ... and at least this long along it ...
MOST = 4.0  # ... and at most this many glyphs long (a line of the drawing runs on)
SLIM = 3.0  # ... and at least this many times as long as it is thick
SOLID = 0.6  # of its box: the stroke's own pixels (a straight bar, no curve)
STROKE_LEAST, STROKE_MOST = 0.55, 2.0  # of the end glyph's stroke width (`_stroke_width`): a dash's thickness ...
EVEN_MIDDLE, EVEN_PX, EVEN_SHARE = 0.7, 2, 0.3  # ... the same all along the middle of it (`_even`)
OFF_AXIS = 0.35  # of a glyph: its axis lies this near the centre of the line's glyph at that end of the box ...
END_GLYPHS = 1.6  # ... a glyph (a piece of ink LEAST of a glyph long at least) lying within this many glyphs of the end
INSIDE = 0.25  # of a glyph: ... and in the box, or no further out of it than this (a box drawn tight round the glyphs)
GAP = 1.0  # of a glyph: it begins this near that glyph (a stroke of a broken dash this near the last)
ALONE = 1.0  # of a glyph: no other stroke shaped as a dash, along the line, lies this near beside it
GROUND = 0.55  # of the pixels right round it light (the paper, or its white ring on a drawing)
DARK, LIGHT = 150, 190  # grey levels: the lettering's ink, and the light ground round it (light lettering: inverted)
SEGMENTS = 3  # strokes of one dash followed at most


@dataclass
class _Piece:
    """A piece of ink of the window, along and across the line."""

    i: int
    a0: float
    a1: float
    b0: float
    b1: float

    @property
    def mid(self) -> float:
        return (self.b0 + self.b1) / 2


def _strokes(ink: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
    return labels, stats


def line_dashes(gray: np.ndarray, box: Box, glyph: float, dark: bool = False) -> list[Box]:
    """The boxes (page pixels of *gray*, the page in grey) of the long dashes that open or close the lines of the
    lettering box *box* past its ends (see the module's docstring), its glyphs about *glyph* px; light lettering on a
    dark ground with *dark*. Empty where there is none, or the box is too small to tell."""
    h, w = gray.shape[:2]
    x0, y0, x1, y1 = (int(v) for v in box)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    if glyph < 4 or x1 - x0 < 2 or y1 - y0 < 2:
        return []
    reach = int(np.ceil((MOST + GAP) * glyph)) + 2
    wx0, wy0, wx1, wy1 = max(0, x0 - reach), max(0, y0 - reach), min(w, x1 + reach), min(h, y1 + reach)
    part = gray[wy0:wy1, wx0:wx1]
    level = 255 - part if dark else part
    labels, stats = _strokes(level < DARK)
    inner = (x0 - wx0, y0 - wy0, x1 - wx0, y1 - wy0)
    vertical = y1 - y0 >= x1 - x0
    found: list[Box] = []
    for at_start in (True, False):
        for sx, sy, sw, sh in _dashes_at(labels, stats, level, inner, glyph, vertical, at_start):
            found.append((wx0 + sx, wy0 + sy, wx0 + sx + sw, wy0 + sy + sh))
    return found


def _dashes_at(labels: np.ndarray, stats: np.ndarray, level: np.ndarray, box: Box, glyph: float, vertical: bool,
               at_start: bool) -> list[tuple[int, int, int, int]]:
    """The strokes of a dash past one end of *box* (window pixels): above it or below it (*vertical*), left of it or
    right of it, each (x, y, w, h)."""
    x0, y0, x1, y1 = box
    wh, ww = labels.shape

    def piece(i: int) -> _Piece:
        x, y, w, h = (float(v) for v in stats[i][:4])
        return _Piece(i, y, y + h, x, x + w) if vertical else _Piece(i, x, x + w, y, y + h)

    lo, hi, c0, c1 = (y0, y1, x0, x1) if vertical else (x0, x1, y0, y1)
    slack = INSIDE * glyph
    # (every piece at once: a toned page's window holds thousands of them)
    sx, sy, sw, sh, sa = (stats[1:, k].astype(np.float64) for k in range(5))
    a0, a1, b0, b1 = (sy, sy + sh, sx, sx + sw) if vertical else (sx, sx + sw, sy, sy + sh)
    long, thin = np.maximum(sw, sh), np.minimum(sw, sh)
    dashy = ((long >= LEAST * glyph) & (thin <= max(2.0, THIN * glyph)) & (long >= SLIM * thin)
             & (sa >= SOLID * sw * sh))
    # the glyphs at that end of the box: pieces of ink a glyph's size at the least, inside the box near its end, none
    # shaped as a dash (a dash the box took in already: nothing more is followed from it, so that a box that took its
    # dashes finds none again)
    near_end = (a0 - lo if at_start else hi - a1) <= END_GLYPHS * glyph
    is_end = ((long >= LEAST * glyph) & (long <= 1.6 * glyph) & ~dashy & (b0 >= c0 - slack) & (b1 <= c1 + slack)
              & (a0 >= lo - slack) & (a1 <= hi + slack) & near_end)
    ends = [piece(int(k) + 1) for k in np.flatnonzero(is_end)]
    if not ends:
        return []
    # strokes shaped as a dash along the line, not running past the window (longer than any dash)
    inside = (sx > 0) & (sy > 0) & (sx + sw < ww) & (sy + sh < wh)
    along = dashy & inside & (a1 - a0 <= MOST * glyph) & (b1 - b0 < a1 - a0)
    strokes = [piece(int(k) + 1) for k in np.flatnonzero(along)]
    taken: list[tuple[int, int, int, int]] = []
    last: _Piece | None = None  # (the glyph at the line's end, then the last stroke taken)
    width = 0.0
    for _ in range(SEGMENTS):
        best: _Piece | None = None
        best_gap = 0.0
        used = {t[4] for t in taken}
        for p in strokes:
            if p.i in used:
                continue
            if at_start and p.a0 >= lo or not at_start and p.a1 <= hi:
                continue  # (inside the box: the box's already)
            near = [last] if last is not None else [e for e in ends if abs(p.mid - e.mid) <= OFF_AXIS * glyph]
            if not near or abs(p.mid - near[0].mid) > OFF_AXIS * glyph:
                continue
            # the glyph (or stroke) it goes on from: the line's last one at that end, on its axis
            src = min(near, key=lambda e: e.a0) if at_start else max(near, key=lambda e: e.a1)
            gap = src.a0 - p.a1 if at_start else p.a0 - src.a1
            if gap > GAP * glyph or gap < -slack:
                continue
            thick = p.b1 - p.b0
            if last is None:
                width = _stroke_width(labels, stats, src.i)
            if width > 0 and not (STROKE_LEAST * width <= thick <= max(2.0, STROKE_MOST * width)):
                continue
            if not _even(labels, stats, p.i, vertical):
                continue
            if not _clear(labels, stats, p, src, vertical, glyph):
                continue
            if not _alone(p, strokes, glyph):
                continue
            x, y, w, h = (int(v) for v in stats[p.i][:4])
            if not _on_ground(labels, level, p.i, (x, y, w, h)):
                continue
            if best is None or gap < best_gap:
                best, best_gap = p, gap
        if best is None:
            break
        x, y, w, h = (int(v) for v in stats[best.i][:4])
        taken.append((x, y, w, h, best.i))
        last = best
    return [t[:4] for t in taken]


def _dash_shaped(st: np.ndarray, glyph: float) -> bool:
    """Whether the piece of a stats row *st* is shaped as a dash's stroke, whichever way it runs: thin across
    (`THIN`), long along (`LEAST`, `SLIM`), solid (`SOLID`)."""
    w, h, area = int(st[2]), int(st[3]), int(st[4])
    length, thick = max(w, h), min(w, h)
    return (length >= LEAST * glyph and thick <= max(2.0, THIN * glyph) and length >= SLIM * thick
            and area >= SOLID * w * h)


def _stroke_width(labels: np.ndarray, stats: np.ndarray, i: int) -> float:
    """The width of the strokes of the piece *i*: the median, over its pixels, of the shorter of the two runs of ink
    (across and down) each lies on."""
    x, y, w, h = (int(v) for v in stats[i][:4])
    own = labels[y:y + h, x:x + w] == i
    if not own.any():
        return 0.0

    def runs(m: np.ndarray) -> np.ndarray:
        """Each pixel's run length along the rows of *m*."""
        out = np.zeros(m.shape, np.int32)
        for r, row in enumerate(m):
            k = 0
            while k < row.size:
                if not row[k]:
                    k += 1
                    continue
                e = k
                while e < row.size and row[e]:
                    e += 1
                out[r, k:e] = e - k
                k = e
        return out

    across, down = runs(own), runs(own.T).T
    return float(np.median(np.minimum(across, down)[own]))


def _even(labels: np.ndarray, stats: np.ndarray, i: int, vertical: bool) -> bool:
    """Whether the stroke *i* is as thick all along its middle (`EVEN_MIDDLE` of its length): its thickest and thinnest
    there no more than `EVEN_PX` px or `EVEN_SHARE` of its usual thickness apart. A set dash is; a brush's stroke of
    hand lettering (a sound word's mark) tapers."""
    x, y, w, h = (int(v) for v in stats[i][:4])
    own = labels[y:y + h, x:x + w] == i
    widths = own.sum(axis=1) if vertical else own.sum(axis=0)
    n = widths.size
    cut = int(n * (1 - EVEN_MIDDLE) / 2)
    middle = widths[cut:n - cut] if n - 2 * cut >= 3 else widths
    usual = float(np.median(middle))
    return int(middle.max()) - int(middle.min()) <= max(EVEN_PX, EVEN_SHARE * usual)


def _clear(labels: np.ndarray, stats: np.ndarray, p: _Piece, src: _Piece, vertical: bool, glyph: float) -> bool:
    """Whether nothing longer than a glyph (`END_GLYPHS`: an outline, a line of the drawing) lies between the stroke
    *p* and the glyph or stroke *src* it goes on from, across the stroke's width and a pixel each side."""
    a0, a1 = (src.a1, p.a0) if p.a0 >= src.a1 else (p.a1, src.a0)
    if a1 <= a0:
        return True
    b0, b1 = int(p.b0) - 1, int(np.ceil(p.b1)) + 1
    h, w = labels.shape
    if vertical:
        strip = labels[max(0, int(a0)):min(h, int(np.ceil(a1))), max(0, b0):min(w, b1)]
    else:
        strip = labels[max(0, b0):min(h, b1), max(0, int(a0)):min(w, int(np.ceil(a1)))]
    for j in np.unique(strip):
        if j == 0 or j in (p.i, src.i):
            continue
        if max(int(stats[j][2]), int(stats[j][3])) > END_GLYPHS * glyph:
            return False
    return True


def _alone(p: _Piece, strokes: list[_Piece], glyph: float) -> bool:
    """Whether no other stroke shaped as a dash along the line lies beside *p* (`ALONE` of a glyph across, overlapping
    it along): a speed line or a hatching's line has its like beside it, a dash stands alone."""
    for q in strokes:
        if q.i == p.i or min(p.a1, q.a1) - max(p.a0, q.a0) <= 0:
            continue
        if abs(q.mid - p.mid) <= ALONE * glyph:
            return False
    return True


def glyph_in(gray: np.ndarray, box: Box, dark: bool = False) -> float:
    """The size of the glyphs in the lettering box *box* of *gray* where nothing measured it (a layout model's region
    from the cache: its reading measured it, and the cache keeps no reading): the upper quartile of the long sides of
    the pieces of ink in it that are a third of its short side long at the least and no longer than that side (a glyph
    of a column or a row; a kana's strokes are pieces of it); 0 where there are none."""
    h, w = gray.shape[:2]
    x0, y0, x1, y1 = (int(v) for v in box)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    short = min(x1 - x0, y1 - y0)
    if short < 4:
        return 0.0
    part = gray[y0:y1, x0:x1]
    level = 255 - part if dark else part
    _labels, stats = _strokes(level < DARK)
    sides = np.maximum(stats[1:, 2], stats[1:, 3])
    sides = sides[(sides >= short / 3) & (sides <= short)]
    return float(np.percentile(sides, 75)) if sides.size else 0.0


def _on_ground(labels: np.ndarray, level: np.ndarray, i: int, rect: tuple[int, int, int, int]) -> bool:
    """Whether the stroke *i* lies on a light ground: `GROUND` of the pixels right round it (two px) light."""
    x, y, w, h = rect
    H, W = labels.shape
    ax0, ay0, ax1, ay1 = max(0, x - 3), max(0, y - 3), min(W, x + w + 3), min(H, y + h + 3)
    own = labels[ay0:ay1, ax0:ax1] == i
    band = (cv2.dilate(own.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & ~own
    if not band.any():
        return False
    return float((level[ay0:ay1, ax0:ax1][band] >= LIGHT).mean()) >= GROUND
