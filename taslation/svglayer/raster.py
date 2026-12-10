"""Drawing a checked layer (`render`) and putting it on a page (`compose`).

Coverage is computed by scanlines on `ROWS` sample rows per output pixel: every edge of the device-space polygons gives
a crossing on each sample row whose centre it passes (half-open in y, so a vertex is counted once), each crossing
carrying the edge's direction; sorted along the row, the running sum of directions is the winding number between two
crossings, and the fill rule (nonzero: not 0; evenodd: odd) decides which spans are inside - exactly, at the row's
centre. Along the row nothing is sampled: a span's ends are the exact crossings, and each end is spread over the band
the row stands for (1/ROWS of a pixel high) as a ramp from where its edge enters the band to where it leaves it, so a
band's coverage of each pixel is its exact area wherever the band holds no vertex of the outline (a straight edge at
any angle: within 1/255 of the exact per-pixel area, measured from steep to 0.4 degrees). Where a vertex lies in a band
the ramp is shortened to the edge's own ends, and a pixel there is off by up to about 0.08 of its coverage (measured on
flattened ellipses: mean 0.014 over their edge pixels, worst 0.083, the flattening's share included). The spans are
summed into pixels through difference arrays, so the work is the crossings plus the pixels of the shape's box, not
samples.

Curves are flattened within `TOLERANCE` output pixels, their inner points moved outwards so that the chords keep the
curve's area (`geometry`: a circle of 4.6 px radius within 0.3 % of its area, of 37 px within 0.01 %).

Strokes are filled outlines (`geometry.stroke`, nonzero over positively oriented pieces = their union). A stroke under
`MIN_STROKE` device pixels wide is drawn that wide with its coverage scaled down, so a hairline is a faint line, not a
dotted one. Paints: solid colours, linear and radial gradients (pad, reflect, repeat; stops interpolated in sRGB,
straight alpha, as browsers do), patterns. A pattern's tile is drawn by this renderer at the output's own scale - its
raster is `SUPERSAMPLE` times finer than the output in each direction, made anew for every render size (never drawn
once and scaled) - and `SUPERSAMPLE` x `SUPERSAMPLE` sample points of each output pixel look it up through the inverse
of the pattern's matrix (one affine warp, wrapped round the tile), averaged, so a screen of dots stays crisp at any
size and any angle; a tile smaller than one sample is painted with its mean colour (what it averages to). Clip paths
are the union of their children's insides, span by span on the same sample rows; masks are the luminance (sRGB
coefficients 0.2125, 0.7154, 0.0721, by default) or alpha of their content inside the mask's rectangle; both multiply
the coverage of what they clip (so an edge that lies exactly on a clip edge is a little lighter than drawn alone, as
in browsers). Group opacity, clip paths and masks draw the group on its own canvas first. Embedded PNGs are shrunk with
area resampling and enlarged with cubic interpolation, the picture's rectangle given its own anti-aliased coverage.

Colours are composited in sRGB with premultiplied alpha in float32; `render` returns straight-alpha RGBA uint8.

A render is bounded: flattened points, scanline crossings, pixel work and dashes (`geometry.Budget`), the size of a
pattern's tile raster, and a time limit; past them it refuses (`Refused`) instead of hanging the reader.
"""

from __future__ import annotations

import dataclasses
import math
import time
from dataclasses import dataclass

import cv2
import numpy as np

from . import geometry as geo
from .profile import viewbox_matrix
from .scene import (
    BLACK, CURRENT_COLOR, Color, Gradient, Image, Layer, Length, Pattern, Ref, Refused, Shape, Use, Viewport,
)

ROWS = 4  # sample rows per output pixel of the coverage (each row's covered length is exact)
SUPERSAMPLE = 4  # sample points per output pixel in each direction where a pattern's tile is looked up
TOLERANCE = 0.1  # output pixels: how far a flattened curve may stray from the curve
MIN_STROKE = 1.0  # output pixels: a thinner stroke is drawn this wide with its coverage scaled down
MAX_SIDE = 8192  # pixels on a side of a render
MAX_OUTPUT = 32 * 1024 * 1024  # pixels of a render
MAX_POINTS = 1_000_000  # flattened points (and stroke outline points) of one render
MAX_CROSSINGS = 8_000_000  # scanline crossings and the pixels their ramps cross, of one render
MAX_RAMP = 32.0  # pixels: half the widest ramp of an edge across a sample row's band
MAX_PIXEL_WORK = 64_000_000  # pixels of coverage, paint and compositing of one render (about half a second of work)
PIXEL_WORK_PER_PIXEL = 16  # ... and so many more for each pixel of the render (a large render takes longer anyway)
MAX_DASHES = 50_000  # dashes of one render
MAX_TILE_RASTER = 2048 * 2048  # pixels of a pattern tile's raster
TIME_LIMIT = 5.0  # seconds, a backstop behind the work bounds


@dataclass(frozen=True)
class Style:
    """The inherited properties as computed for an element (field names are those `profile.INHERITED_FIELDS` maps
    to)."""

    fill: object = BLACK
    fill_opacity: float = 1.0
    fill_rule: str = "nonzero"
    stroke: object = None
    stroke_opacity: float = 1.0
    stroke_width: Length = Length(1.0)
    linecap: str = "butt"
    linejoin: str = "miter"
    miterlimit: float = 4.0
    dasharray: tuple | None = None
    dashoffset: Length = Length(0.0)
    clip_rule: str = "nonzero"
    color: Color = BLACK
    visible: bool = True
    stroke_first: bool = False

    def apply(self, inherit: dict) -> Style:
        return dataclasses.replace(self, **inherit) if inherit else self


class _Ctx:
    def __init__(self, layer: Layer, ss: int, rows: int, budget: geo.Budget, deadline: float):
        self.layer, self.ss, self.rows, self.budget, self.deadline = layer, ss, rows, budget, deadline
        self.tiles: dict = {}
        self.premultiplied: dict = {}

    def tick(self) -> None:
        if time.perf_counter() > self.deadline:
            raise Refused("the layer took too long to draw")


# --- coverage ---------------------------------------------------------------------------------------------------------

def _edges_of_polys(polys: list[np.ndarray]) -> np.ndarray:
    """The edges (x0, y0, x1, y1) of closed polygons (each (k, 2))."""
    a = np.concatenate(polys)
    b = np.concatenate([q for p in polys for q in (p[1:], p[:1])])
    return np.concatenate([a, b], axis=1)


def _edges_of_batches(batches: list[np.ndarray]) -> np.ndarray:
    """The edges of batches of closed polygons (each (m, k, 2))."""
    a = np.concatenate([b.reshape(-1, 2) for b in batches])
    b = np.concatenate([np.concatenate([bt[:, 1:], bt[:, :1]], axis=1).reshape(-1, 2) for bt in batches])
    return np.concatenate([a, b], axis=1)


def _region(edges: np.ndarray, shape) -> tuple[int, int, int, int] | None:
    """The pixels (x0, y0, x1, y1) of the box round *edges*, within a canvas of *shape*."""
    h, w = shape[:2]
    xs = edges[:, 0::2]
    ys = edges[:, 1::2]
    x0 = max(0, int(math.floor(xs.min())))
    y0 = max(0, int(math.floor(ys.min())))
    x1 = min(w, int(math.ceil(xs.max())))
    y1 = min(h, int(math.ceil(ys.max())))
    if x1 <= x0 or y1 <= y0:
        return None
    return x0, y0, x1, y1


def _spans(edges: np.ndarray, rule: str, region, rows: int, budget: geo.Budget):
    """The inside spans of the polygons *edges* on *region*'s sample rows, or None: (row, x where the span starts, x
    where it ends, the half widths of the edges' ramps at the start and at the end), x in pixels from the region's left
    edge. An edge crosses a row's band (1/rows of a pixel high) from x - h to x + h; its ramp spreads the span's end
    over that width, so that a band's coverage is its exact area wherever the band holds no vertex (see
    `_coverage_of_spans`)."""
    rx0, ry0, rx1, ry1 = region
    width, hs = rx1 - rx0, (ry1 - ry0) * rows
    x0 = edges[:, 0] - rx0
    y0 = (edges[:, 1] - ry0) * rows
    x1 = edges[:, 2] - rx0
    y1 = (edges[:, 3] - ry0) * rows
    keep = y0 != y1
    x0, y0, x1, y1 = x0[keep], y0[keep], x1[keep], y1[keep]
    lo = np.minimum(y0, y1)
    hi = np.maximum(y0, y1)
    k0 = np.clip(np.ceil(lo - 0.5), 0, hs).astype(np.int64)
    k1 = np.clip(np.ceil(hi - 0.5), 0, hs).astype(np.int64)
    counts = k1 - k0
    total = int(counts.sum())
    budget.spend("crossings", total)
    if total == 0:
        return None
    idx = np.repeat(np.arange(len(counts)), counts)
    k = k0[idx] + (np.arange(total) - np.repeat(np.cumsum(counts) - counts, counts))
    inv_slope = (x1 - x0) / (y1 - y0)
    xc = x0[idx] + (k + 0.5 - y0[idx]) * inv_slope[idx]
    # the ramp: half the edge's run across the band, kept within the edge's own ends (shrunk on both sides alike, so
    # that the area stays the midpoint's) and under MAX_RAMP; a crossing further off the region than that is moved
    # to that distance (its ramp cannot reach into the region from either place)
    h = np.clip(np.minimum(np.minimum(0.5 * np.abs(inv_slope), MAX_RAMP)[idx],
                           np.minimum(xc - np.minimum(x0, x1)[idx], np.maximum(x0, x1)[idx] - xc)), 0.0, None)
    reach = MAX_RAMP + 1.0
    xc = np.clip(xc, -reach, width + reach)
    d = np.where(y1 > y0, 1, -1).astype(np.int8)[idx]
    # one sort key, row then x: rows are far enough apart for any x, which is exact to far below a 1/1000 pixel (a key
    # under 2^31, a float64's 52 bits)
    order = np.argsort(k * (width + 2 * reach + 1.0) + (xc + reach))
    k, xc, h, d = k[order], xc[order], h[order], d[order]
    wind = np.cumsum(d, dtype=np.int32)
    inside = (wind != 0) if rule == "nonzero" else ((wind & 1) == 1)
    return _runs(k, xc, h, inside)


def _runs(k: np.ndarray, x: np.ndarray, h: np.ndarray, inside: np.ndarray):
    """The spans from each sorted crossing that leaves the run *inside* to the next crossing of its row (two spans that
    meet share the crossing between them, whose ramps then cancel)."""
    i = np.flatnonzero(inside[:-1])
    a, b, r = x[i], x[i + 1], k[i]
    keep = (b > a) & (k[i + 1] == r)
    return r[keep], a[keep], b[keep], h[i][keep], h[i + 1][keep]


def _combine(sets: list, need: int):
    """The spans covered by at least *need* of *sets* (each a set of disjoint spans of one region): need 1 is the union
    of the sets, need len(sets) their intersection; each end keeps the ramp of the span it comes from."""
    sets = [s for s in sets if s is not None and len(s[0])]
    if len(sets) < need:
        return None
    k = np.concatenate([s[0] for s in sets] * 2)
    x = np.concatenate([s[1] for s in sets] + [s[2] for s in sets])
    h = np.concatenate([s[3] for s in sets] + [s[4] for s in sets])
    n = sum(len(s[0]) for s in sets)
    d = np.concatenate([np.ones(n, dtype=np.int32), -np.ones(n, dtype=np.int32)])
    order = np.lexsort((d, x, k))  # (at one x an end before a start: spans that only touch stay apart)
    k, x, h, d = k[order], x[order], h[order], d[order]
    return _runs(k, x, h, np.cumsum(d) >= need)


def _coverage_of_spans(spans, region, rows: int, budget: geo.Budget) -> np.ndarray:
    """Each pixel's share inside *spans*: the mean over its sample rows' bands of the part of the pixel inside the
    band's span. A span's end is a ramp from x - h to x + h (h 0: a step); a pixel column gets the integral of the ramp
    across it (G(c + 1) - G(c) below), the columns past the ramp all of it (a difference array summed along the row);
    a span's start adds, its end takes away."""
    rx0, ry0, rx1, ry1 = region
    rw, rh = rx1 - rx0, ry1 - ry0
    r, a, b, ha, hb = spans
    w1 = rw + 2  # (a ramp ending on the region's right edge carries into column rw + 1, which is left out)
    size = rh * w1
    row = np.concatenate([r, r]) // rows * w1
    x = np.concatenate([a, b])
    h = np.concatenate([ha, hb])
    sign = np.concatenate([np.ones(len(a)), -np.ones(len(b))])
    left, right = x - h, x + h
    c0 = np.floor(left).astype(np.int64)
    c1 = np.floor(right).astype(np.int64)
    # a step, or a ramp within one column: the column gets c0 + 1 - x of it, as from a step at x (a column off the
    # region left out: the region is all that is drawn)
    one = (c1 == c0) & (c0 >= 0) & (c0 <= rw)
    part = np.zeros(size)
    part += np.bincount(row[one] + c0[one], weights=sign[one] * (c0[one] + 1 - x[one]), minlength=size)
    many = np.flatnonzero((c1 > c0) & (c1 >= 0) & (c0 <= rw))
    if len(many):
        n = c1[many] - c0[many] + 1
        budget.spend("crossings", int(n.sum()))
        idx = np.repeat(many, n)
        col = c0[idx] + (np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n))
        inside = (col >= 0) & (col <= rw)
        idx, col = idx[inside], col[inside]
        li, ri = left[idx], right[idx]
        span2 = 2 * (ri - li)

        def g(at):  # the integral of the ramp from minus infinity to *at*
            t = np.clip(at, li, ri) - li
            return t * t / span2 + np.maximum(at - ri, 0.0)

        part += np.bincount(row[idx] + col, weights=sign[idx] * (g(col + 1.0) - g(col.astype(np.float64))),
                            minlength=size)
    whole = np.bincount(row + np.clip(c1 + 1, 0, rw + 1), weights=sign, minlength=size)
    count = np.cumsum(whole.reshape(rh, w1), axis=1) + part.reshape(rh, w1)
    return np.clip(count[:, :rw] * (1.0 / rows), 0.0, 1.0).astype(np.float32)


def _coverage(edges: np.ndarray, rule: str, shape, ctx: _Ctx):
    """(region, coverage (h, w) float32) of the polygons *edges* in a canvas of *shape*, or None."""
    if not len(edges):
        return None
    region = _region(edges, shape)
    if region is None:
        return None
    ctx.budget.spend("pixels", (region[2] - region[0]) * (region[3] - region[1]))
    spans = _spans(edges, rule, region, ctx.rows, ctx.budget)
    if spans is None or not len(spans[0]):
        return None
    ctx.tick()
    return region, _coverage_of_spans(spans, region, ctx.rows, ctx.budget)


def _rect_edges(m: np.ndarray, x: float, y: float, w: float, h: float) -> np.ndarray:
    pts = geo.apply(m, np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], dtype=np.float64))
    return _edges_of_polys([pts])


def _full_coverage(edges, rule, shape, ctx) -> np.ndarray:
    out = np.zeros(shape[:2], dtype=np.float32)
    got = _coverage(edges, rule, shape, ctx)
    if got is not None:
        (x0, y0, x1, y1), cov = got
        out[y0:y1, x0:x1] = cov
    return out


# --- compositing ------------------------------------------------------------------------------------------------------

def _premultiplied(c: Color, alpha: float = 1.0) -> np.ndarray:
    a = c.a * alpha
    return np.array([c.r * a, c.g * a, c.b * a, a], dtype=np.float32)


def _over(canvas: np.ndarray, region, cov: np.ndarray, src) -> None:
    """*src* (a premultiplied colour (4,) or (h, w, 4)) times *cov* over *canvas* in *region*."""
    x0, y0, x1, y1 = region
    a = cov[..., None] * src
    dst = canvas[y0:y1, x0:x1]
    dst *= 1.0 - a[..., 3:4]
    dst += a


# --- paints -----------------------------------------------------------------------------------------------------------

def _frac(ln: Length) -> float:
    return ln.value / 100.0 if ln.percent else ln.value


def _diag(vp) -> float:
    return math.sqrt((vp[0] * vp[0] + vp[1] * vp[1]) / 2)


def _pixel_grid(region):
    x0, y0, x1, y1 = region
    xs = np.arange(x0, x1, dtype=np.float64) + 0.5
    ys = np.arange(y0, y1, dtype=np.float64) + 0.5
    return xs[None, :], ys[:, None]


def _paint(paint, style: Style, m, bbox, vp, region, ctx: _Ctx):
    """The paint over *region* (premultiplied, (4,) or (h, w, 4) float32), or None (paints nothing)."""
    if paint == CURRENT_COLOR:
        paint = style.color
    if isinstance(paint, Color):
        return _premultiplied(paint)
    if isinstance(paint, Ref):
        server = ctx.layer.servers[paint.id]
        if isinstance(server, Gradient):
            return _gradient(server, m, bbox, vp, region, ctx)
        if isinstance(server, Pattern):
            return _pattern(server, m, bbox, vp, region, ctx)
    return None


def _spread(t: np.ndarray, how: str) -> np.ndarray:
    if how == "repeat":
        return t - np.floor(t)
    if how == "reflect":
        return 1.0 - np.abs(np.mod(t, 2.0) - 1.0)
    return np.clip(t, 0.0, 1.0)


def _gradient(g: Gradient, m, bbox, vp, region, ctx: _Ctx):
    k = len(g.offsets)
    if k == 0:
        return None
    last = Color(*g.colors[-1])
    if k == 1:
        return _premultiplied(last)
    if g.bbox_units:
        if bbox is None or bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
            return None
        base = geo.translate(bbox[0], bbox[1]) @ geo.scale(bbox[2] - bbox[0], bbox[3] - bbox[1])
        rx = ry = rr = _frac
    else:
        base = geo.IDENTITY
        vw, vh = vp
        diag = _diag(vp)

        def rx(ln):
            return ln.resolve(vw)

        def ry(ln):
            return ln.resolve(vh)

        def rr(ln):
            return ln.resolve(diag)

    inv = geo.invert(m @ base @ g.transform)
    if inv is None:
        return None
    x0, y0, x1, y1 = region
    ctx.budget.spend("pixels", (x1 - x0) * (y1 - y0))
    xs, ys = _pixel_grid(region)
    gx = inv[0, 0] * xs + inv[0, 1] * ys + inv[0, 2]
    gy = inv[1, 0] * xs + inv[1, 1] * ys + inv[1, 2]
    geom = g.geometry
    if g.kind == "linear":
        ax, ay, bx, by = rx(geom["x1"]), ry(geom["y1"]), rx(geom["x2"]), ry(geom["y2"])
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        if length2 == 0:
            return _premultiplied(last)
        t = ((gx - ax) * dx + (gy - ay) * dy) / length2
    else:
        cx, cy, r = rx(geom["cx"]), ry(geom["cy"]), rr(geom["r"])
        if r <= 0:
            return _premultiplied(last)
        fx = rx(geom["fx"]) if geom["fx"] is not None else cx
        fy = ry(geom["fy"]) if geom["fy"] is not None else cy
        dist = math.hypot(fx - cx, fy - cy)
        if dist > 0.999 * r:  # a focal point outside the circle is moved onto it (just inside)
            fx = cx + (fx - cx) * 0.999 * r / dist
            fy = cy + (fy - cy) * 0.999 * r / dist
        qx, qy = gx - fx, gy - fy
        ddx, ddy = cx - fx, cy - fy
        a = ddx * ddx + ddy * ddy - r * r
        bq = qx * ddx + qy * ddy
        c = qx * qx + qy * qy
        t = (bq - np.sqrt(np.maximum(bq * bq - a * c, 0.0))) / a
    t = _spread(np.broadcast_to(t, (y1 - y0, x1 - x0)), g.spread)
    out = np.empty((y1 - y0, x1 - x0, 4), dtype=np.float32)
    for ch in range(4):
        out[..., ch] = np.interp(t, g.offsets, g.colors[:, ch])
    out[..., :3] *= out[..., 3:4]
    return out


def _pattern(p: Pattern, m, bbox, vp, region, ctx: _Ctx):
    vw, vh = vp
    have_box = bbox is not None and bbox[2] > bbox[0] and bbox[3] > bbox[1]
    if p.bbox_units:
        if not have_box:
            return None
        bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tx, ty = bbox[0] + _frac(p.x) * bw, bbox[1] + _frac(p.y) * bh
        tw, th = _frac(p.width) * bw, _frac(p.height) * bh
    else:
        tx, ty, tw, th = p.x.resolve(vw), p.y.resolve(vh), p.width.resolve(vw), p.height.resolve(vh)
    if tw <= 0 or th <= 0:
        return None
    if p.view_box is not None:
        content = geo.translate(tx, ty) @ viewbox_matrix(p.view_box, p.align, tw, th)
    elif p.content_bbox_units:
        if not have_box:
            return None
        content = geo.translate(tx, ty) @ geo.scale(bbox[2] - bbox[0], bbox[3] - bbox[1])
    else:
        content = geo.translate(tx, ty)
    dev = m @ p.transform  # pattern space -> output
    inv = geo.invert(dev)
    if inv is None or not geo.finite(dev):
        return None
    ss = ctx.ss
    big, _small = geo.stretch(dev)
    wt = max(1, int(math.ceil(tw * big * ss)))
    ht = max(1, int(math.ceil(th * big * ss)))
    if wt * ht > MAX_TILE_RASTER:  # a tile larger than the output's area needs: a coarser raster (still the size)
        f = math.sqrt(MAX_TILE_RASTER / (wt * ht))
        wt, ht = max(1, int(wt * f)), max(1, int(ht * f))
    key = (id(p), dev.tobytes(), content.tobytes(), tx, ty, tw, th, wt, ht)
    raster = ctx.tiles.get(key)
    if raster is None:
        ctx.budget.spend("pixels", wt * ht)
        raster = np.zeros((ht, wt, 4), dtype=np.float32)
        to_raster = geo.scale(wt / tw, ht / th) @ geo.translate(-tx, -ty)
        _draw(p.content, to_raster @ content, Style(), raster, ctx)
        ctx.tiles[key] = raster
    # the tile's sides on the output: below a sample, its mean colour is what it averages to
    side_x = math.hypot(dev[0, 0] * tw, dev[1, 0] * tw)
    side_y = math.hypot(dev[0, 1] * th, dev[1, 1] * th)
    area = abs(dev[0, 0] * dev[1, 1] - dev[0, 1] * dev[1, 0]) * tw * th
    if min(side_x, side_y) < 1.0 / ss or area < 1.0 / (ss * ss) or (wt == 1 and ht == 1):
        return raster.reshape(-1, 4).mean(axis=0)
    x0, y0, x1, y1 = region
    rw, rh = x1 - x0, y1 - y0
    ctx.budget.spend("pixels", rw * rh * ss * ss)
    out = np.empty((rh, rw, 4), dtype=np.float32)
    # output -> the tile raster's pixel indices (pixel k's centre at k); the samples of a block of output pixels are
    # looked up by one affine warp that wraps round the tile, then averaged per pixel
    to_raster = geo.translate(-0.5, -0.5) @ geo.scale(wt / tw, ht / th) @ geo.translate(-tx, -ty) @ inv
    rows = max(1, 1_000_000 // (min(rw, 1024) * ss * ss))
    cols = 1024  # (a warp's output stays far below OpenCV's 32767 pixels a side)
    for r0 in range(0, rh, rows):
        r1 = min(rh, r0 + rows)
        for c0 in range(0, rw, cols):
            c1 = min(rw, c0 + cols)
            ctx.tick()
            samples = geo.translate(x0 + c0 + 0.5 / ss, y0 + r0 + 0.5 / ss) @ geo.scale(1.0 / ss)
            m2 = (to_raster @ samples)[:2].copy()
            m2[0, 2] %= wt  # whole tiles taken off: the same samples, and small coordinates for the warp's fixed point
            m2[1, 2] %= ht
            got = cv2.warpAffine(raster, m2, ((c1 - c0) * ss, (r1 - r0) * ss),
                                 flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_WRAP)
            out[r0:r1, c0:c1] = cv2.resize(got, (c1 - c0, r1 - r0), interpolation=cv2.INTER_AREA)
    return out


# --- bounding boxes ---------------------------------------------------------------------------------------------------

def _union(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])


def _points_box(pts: np.ndarray):
    if not len(pts):
        return None
    return float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max())


def _shape_points(node: Shape, ctx: _Ctx, tol: float | None = None) -> list[geo.Polyline]:
    if tol is None:
        tol = max(geo.path_extent(node.subpaths), 1e-9) * 1e-4
    return geo.flatten(node.subpaths, tol, ctx.budget)


def _bbox(node, m: np.ndarray, ctx: _Ctx, size=None):
    """The box round *node*'s geometry, in the space *m* maps its own user space to (its own transform excluded)."""
    if not node.display:
        return None
    if isinstance(node, Shape):
        lines = _shape_points(node, ctx)
        if not lines:
            return None
        return _points_box(geo.apply(m, np.concatenate([ln.points for ln in lines])))
    if isinstance(node, Image):
        return _points_box(geo.apply(m, np.array([[node.x, node.y], [node.x + node.width, node.y],
                                                  [node.x + node.width, node.y + node.height],
                                                  [node.x, node.y + node.height]], dtype=np.float64)))
    if isinstance(node, Use):
        t = node.target
        mt = m @ geo.translate(node.x, node.y)
        if t.transform is not None:
            mt = mt @ t.transform
        return _bbox(t, mt, ctx, (node.width, node.height) if isinstance(t, Viewport) else None)
    if isinstance(node, Viewport):
        inner = _viewport_matrix(node, m, size)
        if inner is None:
            return None
        m = inner[0]
    box = None
    for child in node.children:
        cm = m if child.transform is None else m @ child.transform
        box = _union(box, _bbox(child, cm, ctx))
    return box


# --- drawing ----------------------------------------------------------------------------------------------------------

def _draw(node, m: np.ndarray, style: Style, canvas: np.ndarray, ctx: _Ctx, size=None) -> None:
    if not node.display:
        return
    ctx.tick()
    style = style.apply(node.inherit)
    if node.transform is not None:
        m = m @ node.transform
    if not geo.finite(m):
        return
    group_opacity = node.opacity < 1.0
    if isinstance(node, Shape):
        paints = (style.fill is not None) + (style.stroke is not None)
        group_opacity = group_opacity and paints > 1
    elif isinstance(node, Image):
        group_opacity = False
    isolate = group_opacity or node.clip is not None or node.mask is not None
    if isolate and node.opacity <= 0:
        return
    target = np.zeros_like(canvas) if isolate else canvas
    alpha = 1.0 if group_opacity else node.opacity
    if isinstance(node, Shape):
        _draw_shape(node, m, style, target, ctx, alpha)
    elif isinstance(node, Image):
        _draw_image(node, m, style, target, ctx, alpha)
    elif isinstance(node, Use):
        t = node.target
        mt = m @ geo.translate(node.x, node.y)
        _draw(t, mt, style, target, ctx, (node.width, node.height) if isinstance(t, Viewport) else None)
    elif isinstance(node, Viewport):
        _draw_viewport(node, m, style, target, ctx, size)
    else:
        for child in node.children:
            _draw(child, m, style, target, ctx)
    if not isolate:
        return
    h, w = canvas.shape[:2]
    ctx.budget.spend("pixels", 2 * h * w)
    bbox = None
    if node.clip is not None or node.mask is not None:
        bbox = _bbox(node, geo.IDENTITY, ctx, size)
    if node.clip is not None:
        target *= _clip_coverage(node.clip, m, bbox, canvas.shape, ctx)[..., None]
    if node.mask is not None:
        target *= _mask_coverage(node.mask, m, bbox, node.viewport, canvas.shape, ctx)[..., None]
    if group_opacity:
        target *= node.opacity
    canvas *= 1.0 - target[..., 3:4]
    canvas += target


def _viewport_matrix(node: Viewport, m: np.ndarray, size):
    vw, vh = node.viewport
    w = size[0] if size and size[0] is not None else node.width if node.width is not None else vw
    h = size[1] if size and size[1] is not None else node.height if node.height is not None else vh
    if w <= 0 or h <= 0:
        return None
    inner = m @ geo.translate(node.x, node.y)
    if node.view_box is not None:
        inner = inner @ viewbox_matrix(node.view_box, node.align, w, h)
    return inner, w, h


def _draw_viewport(node: Viewport, m, style, canvas, ctx, size) -> None:
    got = _viewport_matrix(node, m, size)
    if got is None:
        return
    inner, w, h = got
    if not node.clips:
        for child in node.children:
            _draw(child, inner, style, canvas, ctx)
        return
    layer = np.zeros_like(canvas)
    for child in node.children:
        _draw(child, inner, style, layer, ctx)
    cov = _full_coverage(_rect_edges(m, node.x, node.y, w, h), "nonzero", canvas.shape, ctx)
    ctx.budget.spend("pixels", 2 * canvas.shape[0] * canvas.shape[1])
    layer *= cov[..., None]
    canvas *= 1.0 - layer[..., 3:4]
    canvas += layer


def _draw_shape(node: Shape, m, style: Style, canvas, ctx: _Ctx, alpha: float) -> None:
    if not style.visible or not node.subpaths:
        return
    big, _small = geo.stretch(m)
    if big <= 0:
        return
    tol = TOLERANCE / big
    lines = geo.flatten(node.subpaths, tol, ctx.budget)
    pts = [ln.points for ln in lines]
    bbox = _points_box(np.concatenate(pts)) if pts else None
    diag = _diag(node.viewport)
    for part in (("stroke", "fill") if style.stroke_first else ("fill", "stroke")):
        ctx.tick()  # (one shape can hold most of a file's work: the time is looked at between its steps too)
        if part == "fill":
            if style.fill is None:
                continue
            polys = [geo.apply(m, p) for p in pts if len(p) >= 3]
            if not polys:
                continue
            _fill(_edges_of_polys(polys), style.fill_rule, style.fill, style.fill_opacity * alpha, style, m, bbox,
                  node.viewport, canvas, ctx)
        else:
            if style.stroke is None:
                continue
            width = style.stroke_width.resolve(diag)
            if width <= 0:
                continue
            det = abs(m[0, 0] * m[1, 1] - m[0, 1] * m[1, 0])
            device = width * math.sqrt(det)
            if device <= 0:
                continue
            thin = 1.0
            if device < MIN_STROKE:
                thin = device / MIN_STROKE
                width /= thin
            stroked = lines
            if style.dasharray:
                pattern = [d.resolve(diag) for d in style.dasharray]
                if sum(pattern) > 0:
                    stroked = geo.dash(lines, tuple(pattern), style.dashoffset.resolve(diag), ctx.budget)
                    ctx.tick()
            batches = geo.stroke(stroked, width / 2, style.linecap, style.linejoin, style.miterlimit, tol, ctx.budget)
            if not batches:
                continue
            ctx.tick()
            _fill(_edges_of_batches([geo.apply(m, b) for b in batches]), "nonzero", style.stroke,
                  style.stroke_opacity * alpha * thin, style, m, bbox, node.viewport, canvas, ctx)


def _fill(edges, rule, paint, opacity, style, m, bbox, vp, canvas, ctx: _Ctx) -> None:
    if opacity <= 0:
        return
    got = _coverage(edges, rule, canvas.shape, ctx)
    if got is None:
        return
    region, cov = got
    src = _paint(paint, style, m, bbox, vp, region, ctx)
    if src is None:
        return
    ctx.budget.spend("pixels", 4 * cov.size)  # (compositing costs about four times the coverage)
    _over(canvas, region, cov * np.float32(opacity), src)


def _draw_image(node: Image, m, style: Style, canvas, ctx: _Ctx, alpha: float) -> None:
    if not style.visible or node.width <= 0 or node.height <= 0 or alpha <= 0:
        return
    pixels = node.pixels
    ih, iw = pixels.shape[:2]
    al = node.align
    if al.x is None:
        place = geo.translate(node.x, node.y) @ geo.scale(node.width / iw, node.height / ih)
    else:
        sx, sy = node.width / iw, node.height / ih
        s = max(sx, sy) if al.slice else min(sx, sy)
        place = geo.translate(node.x + (node.width - iw * s) * al.x, node.y + (node.height - ih * s) * al.y) @ \
            geo.scale(s)
    t = m @ place  # picture pixels -> output
    if geo.invert(t) is None:
        return
    edges = _edges_of_polys([geo.apply(t, np.array([[0, 0], [iw, 0], [iw, ih], [0, ih]], dtype=np.float64))])
    got = _coverage(edges, "nonzero", canvas.shape, ctx)
    if got is None:
        return
    region, cov = got
    if al.slice:
        cov = cov * _full_coverage(_rect_edges(m, node.x, node.y, node.width, node.height), "nonzero",
                                   canvas.shape, ctx)[region[1]:region[3], region[0]:region[2]]
    src = ctx.premultiplied.get(id(node))
    if src is None:
        src = pixels.astype(np.float32) / 255.0
        src[..., :3] *= src[..., 3:4]
        ctx.premultiplied[id(node)] = src
    step_x = math.hypot(t[0, 0], t[1, 0])  # output pixels per picture pixel along each of the picture's axes
    step_y = math.hypot(t[0, 1], t[1, 1])
    if step_x < 1 or step_y < 1:  # shrink with area resampling first
        nw = max(1, int(round(iw * min(1.0, step_x))))
        nh = max(1, int(round(ih * min(1.0, step_y))))
        src = cv2.resize(src, (nw, nh), interpolation=cv2.INTER_AREA)
        t = t @ geo.scale(iw / nw, ih / nh)
    big, _small = geo.stretch(t)
    flags = (cv2.INTER_CUBIC if big > 1.0001 else cv2.INTER_LINEAR) | cv2.WARP_INVERSE_MAP
    x0, y0, x1, y1 = region
    ctx.budget.spend("pixels", (x1 - x0) * (y1 - y0))
    to_src = geo.translate(-0.5, -0.5) @ geo.invert(t) @ geo.translate(x0 + 0.5, y0 + 0.5)
    warped = cv2.warpAffine(src, to_src[:2].astype(np.float64), (x1 - x0, y1 - y0), flags=flags,
                            borderMode=cv2.BORDER_REPLICATE)
    np.clip(warped, 0.0, 1.0, out=warped)
    np.minimum(warped[..., :3], warped[..., 3:4], out=warped[..., :3])
    _over(canvas, region, cov * np.float32(alpha), warped)


# --- clip paths and masks ---------------------------------------------------------------------------------------------

def _clip_coverage(ref: Ref, m, bbox, shape, ctx: _Ctx) -> np.ndarray:
    h, w = shape[:2]
    region = (0, 0, w, h)
    spans = _clip_spans(ref, m, bbox, region, ctx)
    ctx.budget.spend("pixels", h * w)
    if spans is None or not len(spans[0]):
        return np.zeros((h, w), dtype=np.float32)
    return _coverage_of_spans(spans, region, ctx.rows, ctx.budget)


def _clip_spans(ref: Ref, m, bbox, region, ctx: _Ctx):
    """The spans inside the clip path *ref* on *region*'s sample rows (the union of its children's insides, each
    within its own clip path, all within the clip path's own clip path), or None."""
    cp = ctx.layer.servers[ref.id]
    base = m
    if cp.bbox_units:
        if bbox is None or bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
            return None
        base = m @ geo.translate(bbox[0], bbox[1]) @ geo.scale(bbox[2] - bbox[0], bbox[3] - bbox[1])
    if cp.transform is not None:
        base = base @ cp.transform
    style0 = Style().apply(cp.inherit)
    parts = []  # (edges, rule, child clip ref, child matrix, child bbox)
    for child in cp.children:
        if not child.display:
            continue
        st = style0.apply(child.inherit)
        cm = base if child.transform is None else base @ child.transform
        shape_node = child
        if isinstance(child, Use):
            shape_node = child.target
            cm = cm @ geo.translate(child.x, child.y)
            if shape_node.transform is not None:
                cm = cm @ shape_node.transform
            st = st.apply(shape_node.inherit)
            if not shape_node.display:
                continue
        if not st.visible or not shape_node.subpaths or not geo.finite(cm):
            continue
        big, _small = geo.stretch(cm)
        if big <= 0:
            continue
        lines = geo.flatten(shape_node.subpaths, TOLERANCE / big, ctx.budget)
        polys = [geo.apply(cm, ln.points) for ln in lines if len(ln.points) >= 3]
        if not polys:
            continue
        child_bbox = _points_box(np.concatenate([ln.points for ln in lines]))
        parts.append((_edges_of_polys(polys), st.clip_rule, child.clip, cm, child_bbox))
    insides = []
    for edges, rule, child_clip, cm, child_bbox in parts:
        spans = _spans(edges, rule, region, ctx.rows, ctx.budget)
        if spans is None or not len(spans[0]):
            continue
        if child_clip is not None:
            spans = _combine([spans, _clip_spans(child_clip, cm, child_bbox, region, ctx)], 2)
        insides.append(spans)
    spans = _combine(insides, 1)
    if spans is not None and cp.clip is not None:  # the clip path's own clip path, in the clipped element's space
        spans = _combine([spans, _clip_spans(cp.clip, m, bbox, region, ctx)], 2)
    return spans


def _mask_coverage(ref: Ref, m, bbox, vp, shape, ctx: _Ctx) -> np.ndarray:
    mk = ctx.layer.servers[ref.id]
    zero = np.zeros(shape[:2], dtype=np.float32)
    have_box = bbox is not None and bbox[2] > bbox[0] and bbox[3] > bbox[1]
    if mk.bbox_units:
        if not have_box:
            return zero
        bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        rect = (bbox[0] + _frac(mk.x) * bw, bbox[1] + _frac(mk.y) * bh, _frac(mk.width) * bw, _frac(mk.height) * bh)
    else:
        rect = (mk.x.resolve(vp[0]), mk.y.resolve(vp[1]), mk.width.resolve(vp[0]), mk.height.resolve(vp[1]))
    if rect[2] <= 0 or rect[3] <= 0:
        return zero
    content_m = m
    if mk.content_bbox_units:
        if not have_box:
            return zero
        content_m = m @ geo.translate(bbox[0], bbox[1]) @ geo.scale(bbox[2] - bbox[0], bbox[3] - bbox[1])
    layer = np.zeros(shape[:2] + (4,), dtype=np.float32)
    _draw(mk.content, content_m, Style(), layer, ctx)
    ctx.budget.spend("pixels", 2 * shape[0] * shape[1])
    if mk.luminance:
        value = layer[..., 0] * 0.2125 + layer[..., 1] * 0.7154 + layer[..., 2] * 0.0721
    else:
        value = layer[..., 3]
    return value * _full_coverage(_rect_edges(m, *rect), "nonzero", shape, ctx)


# --- the entry points -------------------------------------------------------------------------------------------------

def _clip_mask_array(clip_mask, shape) -> np.ndarray:
    cm = np.asarray(clip_mask)
    if cm.ndim == 3 and cm.shape[2] == 1:
        cm = cm[..., 0]
    if cm.shape != tuple(shape):
        raise ValueError(f"clip_mask is {cm.shape}, the render {tuple(shape)}")
    if cm.dtype == np.bool_:
        return cm.astype(np.float32)
    if cm.dtype == np.uint8:
        return cm.astype(np.float32) / 255.0
    return np.clip(np.nan_to_num(cm.astype(np.float32)), 0.0, 1.0)


def render(layer: Layer, width: int, height: int, clip_mask=None, *, time_limit: float = TIME_LIMIT) -> np.ndarray:
    """*layer*'s viewBox drawn into *width* x *height* pixels (stretched onto them: the layer's box is the region's), as
    straight-alpha RGBA uint8 (height, width, 4). *clip_mask* (height x width coverage: float 0..1, uint8 0..255 or
    bool) multiplies the result's alpha: an erase layer is drawn with the erase mask and never outside it. Refuses
    (`Refused`) a render past its work bounds or *time_limit* seconds."""
    width, height = int(width), int(height)
    if not (1 <= width <= MAX_SIDE and 1 <= height <= MAX_SIDE) or width * height > MAX_OUTPUT:
        raise ValueError(f"a render of {width} x {height} pixels")
    budget = geo.Budget(points=MAX_POINTS, crossings=MAX_CROSSINGS,
                        pixels=MAX_PIXEL_WORK + PIXEL_WORK_PER_PIXEL * width * height, dashes=MAX_DASHES)
    ctx = _Ctx(layer, SUPERSAMPLE, ROWS, budget, time.perf_counter() + time_limit)
    vx, vy, vw, vh = layer.view_box
    m = geo.scale(width / vw, height / vh) @ geo.translate(-vx, -vy)
    canvas = np.zeros((height, width, 4), dtype=np.float32)
    _draw(layer.root, m, Style(), canvas, ctx)
    if clip_mask is not None:
        canvas *= _clip_mask_array(clip_mask, (height, width))[..., None]
    return straight(canvas)


def straight(canvas: np.ndarray) -> np.ndarray:
    """A premultiplied float canvas as straight-alpha RGBA uint8; a pixel under half a step of alpha is transparent
    black."""
    a = np.clip(canvas[..., 3], 0.0, 1.0)
    a8 = np.rint(a * 255.0)
    inv = np.divide(np.float32(255.0), a, out=np.zeros_like(a), where=a8 > 0)
    rgb = canvas[..., :3] * inv[..., None]
    np.clip(rgb, 0.0, 255.0, out=rgb)
    out = np.empty(canvas.shape[:2] + (4,), dtype=np.uint8)
    out[..., :3] = np.rint(rgb)
    out[..., 3] = a8
    return out


def box_pixels(box, page_width: int, page_height: int) -> tuple[int, int, int, int]:
    """The pixels (left, top, right, bottom) of *box* (x0, y0, x1, y1 as fractions of the page) on a page of that size;
    edges are rounded half up, so that boxes that meet on the page meet in pixels (no seam, no overlap)."""
    x0, y0, x1, y1 = (float(v) for v in box)
    return (int(math.floor(x0 * page_width + 0.5)), int(math.floor(y0 * page_height + 0.5)),
            int(math.floor(x1 * page_width + 0.5)), int(math.floor(y1 * page_height + 0.5)))


def compose(page: np.ndarray, layer_rgba: np.ndarray, box) -> np.ndarray:
    """*page* (h, w, 3 or 4, uint8) with *layer_rgba* (straight-alpha RGBA uint8, best rendered at `box_pixels`' size)
    composited over it at *box* (fractions of the page), as a new array. A layer of another size is resampled to the
    box (area down, cubic up); the part outside the page is left out."""
    page = np.asarray(page)
    layer_rgba = np.asarray(layer_rgba)
    if page.dtype != np.uint8 or page.ndim != 3 or page.shape[2] not in (3, 4):
        raise ValueError("compose takes an RGB or RGBA uint8 page")
    if layer_rgba.dtype != np.uint8 or layer_rgba.ndim != 3 or layer_rgba.shape[2] != 4:
        raise ValueError("compose takes an RGBA uint8 layer")
    out = page.copy()
    ph, pw = page.shape[:2]
    left, top, right, bottom = box_pixels(box, pw, ph)
    bw, bh = right - left, bottom - top
    if bw <= 0 or bh <= 0:
        return out
    lay = layer_rgba.astype(np.float32) / 255.0
    lay[..., :3] *= lay[..., 3:4]
    if lay.shape[:2] != (bh, bw):
        shrink = bw < lay.shape[1] or bh < lay.shape[0]
        lay = cv2.resize(lay, (bw, bh), interpolation=cv2.INTER_AREA if shrink else cv2.INTER_CUBIC)
        np.clip(lay, 0.0, 1.0, out=lay)
        np.minimum(lay[..., :3], lay[..., 3:4], out=lay[..., :3])
    x0, y0 = max(0, left), max(0, top)
    x1, y1 = min(pw, right), min(ph, bottom)
    if x1 <= x0 or y1 <= y0:
        return out
    src = lay[y0 - top:y1 - top, x0 - left:x1 - left]
    dst = out[y0:y1, x0:x1].astype(np.float32) / 255.0
    a = src[..., 3:4]
    if page.shape[2] == 3:
        res = src[..., :3] + dst * (1.0 - a)
    else:
        da = dst[..., 3:4]
        res_a = a + da * (1.0 - a)
        rgb = src[..., :3] + dst[..., :3] * da * (1.0 - a)
        res = np.concatenate([np.where(res_a > 0, rgb / np.maximum(res_a, 1e-12), 0.0), res_a], axis=2)
    out[y0:y1, x0:x1] = np.rint(np.clip(res, 0.0, 1.0) * 255.0).astype(np.uint8)
    return out
