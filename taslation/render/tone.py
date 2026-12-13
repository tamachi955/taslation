"""A screentone as one period's tile on its lattice: found on the ground round a hole, fitted, and drawn into the hole.

A screentone is a pattern that repeats on a lattice: two vectors, every node of their combinations a copy of one cell.
Its dots need not be round - a blurred dot, an ellipse, a line screen, a checker of single pixels, a dot that the
page's scaling and its JPEG have softened - so the cell is not modelled as a shape but stored as it is seen: a tile of
`TILE_N` x `TILE_N` samples of one period, the mean of the ground's pixels that fall on each sample of the cell. The
developer measurement of the translation file's layers (`tools/layer_bench_r2.py`, round 2) found that tile nearer to
the truth under planted lettering than every other erase it was measured against: on screentones a mean absolute
error of about 10 grey levels where the program's erase (its tone fill, else the inpainting) left 14.7 and a round dot
fitted to the same ground 14.5.

* `lattice`: the lattice of the ground (bool) of a grey picture from its normalised autocorrelation - its shade (a
  blur of the ground alone) and the long pieces far off it (a line of the drawing) taken out first; the two shortest
  vectors of the peaks nearest the origin, refined by least squares on their combinations; how sure (the
  autocorrelation at them) - None on a ground that does not repeat (noise, a gradient, a drawing);
* `tile_model`: the tile of that ground on the lattice, the lattice refined a little (its pitch by half a per cent,
  its angle by 0.3 degrees) on half the pixels (a checkerboard of `BLOCK` px blocks) and judged on the other half: the
  share of their variance it explains (``r2_out``); pixels far off a first fit (a line crossing the ground) are left
  out of the tile, not of the score; with *area*, the tile written is the one whose drawing gives the pixels back
  (`tile_area_fit`: each pixel the tile's mean over its area, as the SVG renderer draws a pattern);
* `fit`: both, and the tile only where the lattice is sure (`TONE_CONF`) and the held-out share `TILE_SURE` or more;
* `tile_predict`: the tile drawn on pixels as the renderer draws it (the mean of 4 x 4 points of each);
* `tile_refit`: the reader's fit of a stored tile to its own ring (phase, a little pitch and angle, softness, levels);
* `fill`: a hole on a page filled with the tile of the ground round it (the program's own erase, `own_erase.redraw`,
  where the ground is a sure tone).

Nothing here is kept; the same page gives the same pixels (a sample drawn at random is drawn from a generator seeded
by the count it is drawn from)."""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

from .. import analysis
from . import pagescale

TONE_BAND = 24  # px (at the page's scale): the ground round a hole the tile is fitted on (as `artwork.TONE_BAND`)
TONE_CONF = 0.5  # the lattice's autocorrelation at its points at the least: a sure lattice
TONE_GROW = 2  # px the hole is taken wider by before it is filled (its anti-aliasing; as `artwork.TONE_GROW`)
LEAST_PITCH, MOST_PITCH = 1.3, 24.0  # px: the lattice's shortest vector at least and at most (a checker of single
# pixels repeats at 1.41)
TILE_N = 16  # samples a side of one period's tile
TILE_SURE = 0.5  # share of the variance the tile explains on held-out pixels for a sure tile
BLOCK = 8  # px: the held-out pixels are every other block of this side (a checkerboard of blocks)
AREA_SS = 4  # samples a side per pixel in the area model of a drawn tile (as the profile draws a pattern: 4 x 4)
FIT_MOST = 4000  # pixels the area fit is solved on at the most (a sample of them, seeded)
SOFTEN = (0.0, 0.4, 0.8, 1.2)  # reader px: the blurs the reader tries on a stored tile to meet its page's sharpness
COLOUR_SPREAD = 24  # a pixel with a channel this far from another is colour (as `artwork.COLOUR_SPREAD`) ...
COLOUR_SHARE = 0.05  # ... and a ground with more than this share of it is no grey tone (the tile is grey)
MOST_PX = 900_000  # px of the window round a hole the tile is fitted on at the most (as `artwork.TONE_MOST_PX`)


@dataclass
class Tile:
    """A fitted tone: *tile* (`TILE_N` x `TILE_N` grey levels, one period), the lattice *v* (rows: the two vectors, px
    (x, y)), the tile's origin *c* (px, the picture's continuous coordinates: pixel i spans [i, i + 1)), how sure the
    lattice is (*conf*) and the share of the held-out pixels' variance the tile explains (*r2_out*)."""

    tile: np.ndarray
    v: np.ndarray
    c: np.ndarray
    conf: float
    r2_out: float

    @property
    def pitch(self) -> float:
        return float(np.linalg.norm(self.v, axis=1).min())


# ------------------------------------------------------------------ small helpers
def luma(rgb: np.ndarray) -> np.ndarray:
    """The grey of an RGB picture (float32, Rec. 601 weights)."""
    return rgb[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)


def grow(mask: np.ndarray, r: int) -> np.ndarray:
    """*mask* grown by a disc of radius *r* px (bool)."""
    if r <= 0:
        return mask.astype(bool)
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    return cv2.dilate(mask.astype(np.uint8), disc) > 0


def closed(mask: np.ndarray) -> np.ndarray:
    """*mask* (bool) with what it encloses (the counters of its glyphs)."""
    from ..detect.bubbles import fill_holes

    return fill_holes(mask.astype(np.uint8) * 255) > 0


def ground_ring(mask: np.ndarray, band: int) -> np.ndarray:
    """The ground round *mask* a tone is fitted on: *band* px round it, the mask, a pixel round it and what it encloses
    left out."""
    shut = closed(mask)
    return grow(shut, band) & ~grow(shut, 1)


def samples(xs: np.ndarray, ys: np.ndarray, ss: int) -> np.ndarray:
    """Sample points (x, y) of the pixels at (*xs*, *ys*), *ss* x *ss* each, the page's continuous coordinates."""
    off = (np.arange(ss) + 0.5) / ss
    ox, oy = np.meshgrid(off, off)
    px = xs[:, None].astype(np.float64) + ox.ravel()[None, :]
    py = ys[:, None].astype(np.float64) + oy.ravel()[None, :]
    return np.stack([px.ravel(), py.ravel()], axis=1)


def norm_blur(values: np.ndarray, weight: np.ndarray, sigma: float) -> np.ndarray:
    """*values* blurred over *weight* alone (a normalised convolution)."""
    num = cv2.GaussianBlur(values * weight, (0, 0), sigma)
    den = cv2.GaussianBlur(weight, (0, 0), sigma)
    return num / np.maximum(den, 1e-6)


def _peak_sub(ncc: np.ndarray, y: int, x: int) -> tuple[float, float]:
    """The sub-pixel offset (dy, dx) of the peak at (*y*, *x*) by a parabola each way."""
    h, w = ncc.shape
    out = []
    for dy, dx in ((1, 0), (0, 1)):
        if 0 < y < h - 1 and 0 < x < w - 1:
            a, b, c = ncc[y - dy, x - dx], ncc[y, x], ncc[y + dy, x + dx]
            d = a - 2 * b + c
            out.append(float(np.clip(0.5 * (a - c) / d, -0.5, 0.5)) if d < -1e-9 else 0.0)
        else:
            out.append(0.0)
    return out[0], out[1]


# ------------------------------------------------------------------ the lattice
def lattice(g: np.ndarray, ground: np.ndarray) -> tuple[np.ndarray, float, np.ndarray] | None:
    """The dot lattice of the grey picture *g* on *ground* (bool): (vectors as rows (x, y) px, the normalised
    autocorrelation at its points, the ground's shade), or None. The shade (a blur of the ground alone) is taken out
    and the long pieces far off it (a line of the drawing) left out; the autocorrelation's peaks nearest the origin
    give two vectors, refined by least squares on the peaks at their combinations up to 4 and reduced (Gauss)."""
    ys, xs = np.flatnonzero(ground.any(axis=1)), np.flatnonzero(ground.any(axis=0))
    if not xs.size:
        return None
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    gg = g[y0:y1, x0:x1].astype(np.float32)
    m = ground[y0:y1, x0:x1].astype(np.float32)
    if m.sum() < 300:
        return None
    shade = norm_blur(gg, m, 6.0)
    z = gg - shade
    mb = m > 0
    mad = 1.4826 * float(np.median(np.abs(z[mb])))
    off = (mb & (np.abs(z) > max(4 * mad, 20))).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(off, connectivity=8)
    long = np.maximum(stats[:, 2], stats[:, 3]) > 14
    long[0] = False
    if long.any():
        mb &= ~grow(long[labels], 2)
    if mb.sum() < 300:
        return None
    m = mb.astype(np.float64)
    z = (z - float(z[mb].mean())) * m
    if float(np.sqrt((z[mb] ** 2).mean())) < 3.0:
        return None
    hh, ww = mb.shape
    size = (2 * hh, 2 * ww)
    fz, fm, fq = np.fft.rfft2(z, size), np.fft.rfft2(m, size), np.fft.rfft2(z * z, size)
    cross = np.fft.irfft2(np.conj(fz) * fz, size)
    there = np.fft.irfft2(np.conj(fm) * fq, size)
    here = np.fft.irfft2(np.conj(fq) * fm, size)
    count = np.fft.irfft2(np.conj(fm) * fm, size)
    least = max(200.0, 0.15 * float(mb.sum()))
    ncc = np.where((count > least) & (here > 1e-6) & (there > 1e-6),
                   cross / np.sqrt(np.maximum(here * there, 1e-12)), -1.0)
    ncc = np.fft.fftshift(ncc).astype(np.float32)
    cy, cx = hh, ww
    dy, dx = np.mgrid[-hh:hh, -ww:ww]
    far = np.hypot(dy, dx)
    around = ncc.copy()
    around[cy, cx] = -1.0  # (the origin is no neighbour: a tone of one-pixel dots repeats at (1, 1), next to it)
    local = ncc >= cv2.dilate(around, np.ones((3, 3), np.uint8))
    cand = local & (ncc >= 0.3) & (far >= LEAST_PITCH) & (far <= MOST_PITCH)
    ks = np.flatnonzero(cand.ravel())
    if not ks.size:
        return None
    ks = ks[np.argsort(far.ravel()[ks], kind="stable")]

    def vec(k: int) -> np.ndarray:
        y, x = divmod(int(k), 2 * ww)
        sy, sx = _peak_sub(ncc, y, x)
        return np.array([x - cx + sx, y - cy + sy])

    v1 = vec(ks[0])
    v2 = None
    for k in ks[1:]:
        v = vec(k)
        sin = abs(v1[0] * v[1] - v1[1] * v[0]) / (np.linalg.norm(v1) * np.linalg.norm(v) + 1e-9)
        if sin > 0.42:
            v2 = v
            break
    if v2 is None:
        return None
    rows, obs = [], []
    lim = 0.8 * min(hh, ww)
    # (each combination's peak is looked for in the 3 x 3 pixels round where it should be; on a lattice with a vector
    # of 1.5 px or less - a checker of single pixels - those pixels hold other nodes of it, every one a peak as high,
    # and the peak is taken where it should be)
    near = 1 if min(np.linalg.norm(v1), np.linalg.norm(v2)) > 1.5 else 0
    for a in range(-4, 5):
        for b in range(-4, 5):
            if a == 0 and b == 0:
                continue
            p = a * v1 + b * v2
            if np.hypot(*p) > min(lim, 60):
                continue
            x, y = int(round(p[0] + cx)), int(round(p[1] + cy))
            if not (1 <= x < 2 * ww - 1 and 1 <= y < 2 * hh - 1):
                continue
            win = ncc[y - near:y + near + 1, x - near:x + near + 1]
            j = int(np.argmax(win))
            yy, xx = y - near + j // (2 * near + 1), x - near + j % (2 * near + 1)
            if ncc[yy, xx] < 0.25:
                continue
            sy, sx = _peak_sub(ncc, yy, xx)
            rows.append((a, b))
            obs.append((xx - cx + sx, yy - cy + sy))
    if len(rows) >= 4:
        sol, *_ = np.linalg.lstsq(np.array(rows, np.float64), np.array(obs, np.float64), rcond=None)
        v1, v2 = sol[0], sol[1]
    for _ in range(20):  # Gauss reduction: the two shortest vectors of the lattice
        if np.linalg.norm(v2) < np.linalg.norm(v1):
            v1, v2 = v2, v1
        mu = round(float(v1 @ v2) / float(v1 @ v1))
        if mu == 0:
            break
        v2 = v2 - mu * v1
    if min(np.linalg.norm(v1), np.linalg.norm(v2)) < LEAST_PITCH * 0.9:
        return None
    pts = [v1, v2, v1 + v2, v1 - v2]
    vals = []
    for p in pts:
        x, y = p[0] + cx, p[1] + cy
        if 0 <= x < 2 * ww - 1 and 0 <= y < 2 * hh - 1:
            vals.append(float(cv2.getRectSubPix(ncc, (1, 1), (float(x), float(y)))[0, 0]))
    if not vals:
        return None
    full_shade = np.zeros(g.shape, np.float32)
    full_shade[y0:y1, x0:x1] = shade
    return np.array([v1, v2]), float(np.mean(vals)), full_shade


# ------------------------------------------------------------------ the periodic tile
def uv_of(pts: np.ndarray, v: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Where the points *pts* (x, y) lie in the lattice *v*'s cell through *c* (0-1 each way)."""
    ab = (pts - c) @ np.linalg.inv(v)
    return ab - np.floor(ab)


def tile_from(vals: np.ndarray, uv: np.ndarray, n: int = TILE_N, smooth: float = 0.6) -> np.ndarray:
    """One period's tile: the mean of *vals* per cell of the unit cell (*uv*), the cells with no sample filled from
    their neighbours (a blur that wraps round)."""
    i = np.minimum((uv[:, 0] * n).astype(int), n - 1)
    j = np.minimum((uv[:, 1] * n).astype(int), n - 1)
    s = np.bincount(j * n + i, vals, n * n).reshape(n, n)
    k = np.bincount(j * n + i, None, n * n).reshape(n, n).astype(np.float64)
    p = 4
    sp = cv2.GaussianBlur(np.pad(s, p, mode="wrap"), (0, 0), smooth)[p:-p, p:-p]
    kp = cv2.GaussianBlur(np.pad(k, p, mode="wrap"), (0, 0), smooth)[p:-p, p:-p]
    return (sp / np.maximum(kp, 1e-6)).astype(np.float64)


def tile_at(tile: np.ndarray, uv: np.ndarray) -> np.ndarray:
    """The tile looked up bilinearly (wrapping round) at the cell positions *uv*."""
    n = tile.shape[0]
    x, y = uv[:, 0] * n - 0.5, uv[:, 1] * n - 0.5
    x0, y0 = np.floor(x), np.floor(y)
    fx, fy = x - x0, y - y0
    i0, j0 = x0.astype(int) % n, y0.astype(int) % n
    i1, j1 = (i0 + 1) % n, (j0 + 1) % n
    return ((1 - fx) * (1 - fy) * tile[j0, i0] + fx * (1 - fy) * tile[j0, i1] + (1 - fx) * fy * tile[j1, i0]
            + fx * fy * tile[j1, i1])


def area_rows(xs: np.ndarray, ys: np.ndarray, v: np.ndarray, c: np.ndarray, n: int, ss: int = AREA_SS
              ) -> np.ndarray:
    """The matrix that gives each pixel (*xs*, *ys*) from a tile's n x n texels as the renderer draws a pattern:
    the mean over ss x ss points of the pixel of the tile looked up bilinearly (wrapping round)."""
    pts = samples(xs, ys, ss)
    uv = uv_of(pts, v, c)
    x, y = uv[:, 0] * n - 0.5, uv[:, 1] * n - 0.5
    x0, y0 = np.floor(x), np.floor(y)
    fx, fy = x - x0, y - y0
    i0, j0 = x0.astype(int) % n, y0.astype(int) % n
    i1, j1 = (i0 + 1) % n, (j0 + 1) % n
    row = np.repeat(np.arange(len(xs)), ss * ss)
    a = np.zeros((len(xs), n * n))
    for jj, ii, wt in ((j0, i0, (1 - fx) * (1 - fy)), (j0, i1, fx * (1 - fy)), (j1, i0, (1 - fx) * fy),
                       (j1, i1, fx * fy)):
        np.add.at(a, (row, jj * n + ii), wt / (ss * ss))
    return a


def torus_laplacian(n: int) -> np.ndarray:
    """The Laplacian of an n x n grid that wraps round (the tile's smoothness), as an (n * n)-square matrix."""
    k = np.arange(n * n)
    i, j = k % n, k // n
    lap = np.zeros((n * n, n * n))
    lap[k, k] = 4.0
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        lap[k, ((j + dj) % n) * n + (i + di) % n] -= 1.0
    return lap


def tile_area_fit(vals: np.ndarray, xs: np.ndarray, ys: np.ndarray, v: np.ndarray, c: np.ndarray,
                  n: int = TILE_N, most: int = FIT_MOST) -> np.ndarray:
    """The tile whose drawing (`area_rows`: each pixel the mean of the tile over its area) gives the pixels *vals*
    at (*xs*, *ys*), by least squares with a little smoothness (the Laplacian round the cell): a tile averaged at
    the pixels' centres (`tile_from`) comes back from the renderer blurred once more, by the pixel's area - a dot
    tone near the pixel's own size loses a sixth of its contrast that way."""
    if xs.size > most:
        pick = np.random.default_rng(xs.size).choice(xs.size, most, replace=False)
        xs, ys, vals = xs[pick], ys[pick], vals[pick]
    a = area_rows(xs, ys, v, c, n)
    ata = a.T @ a
    lam = 0.02 * float(np.mean(np.diag(ata)))
    lhs = ata + lam * torus_laplacian(n) + 1e-6 * lam * np.eye(n * n)
    rhs = a.T @ vals.astype(np.float64)
    return np.linalg.solve(lhs, rhs).reshape(n, n)


def r2(vals: np.ndarray, pred: np.ndarray) -> float:
    """The share of the variance of *vals* that *pred* explains."""
    return 1.0 - float(np.mean((vals - pred) ** 2)) / max(float(vals.var()), 1e-6)


def plane_fit(vals: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Least-squares plane a + b x + c y through *vals*; its coefficients."""
    a = np.stack([np.ones_like(xs), xs, ys], axis=1).astype(np.float64)
    coef, *_ = np.linalg.lstsq(a, vals.astype(np.float64), rcond=None)
    return coef


def tile_model(g: np.ndarray, ground: np.ndarray, v: np.ndarray, c: np.ndarray, plane: bool = False,
               refine: bool = True, area: bool = False) -> dict[str, Any]:
    """The tile model of the grey *g* on *ground* with the lattice *v* through *c* (pixel centres at i + 0.5): the
    lattice refined (pitch +-0.5 %, angle +-0.3 degrees) on half the pixels (blocks of `BLOCK`), the share of the
    variance explained on the other half (``r2_out``) and on all (``r2_in``), the tile fitted on all, the lattice.
    *plane*: a plane taken out first (and added back in the prediction). *area*: the tile returned is the one to
    write (`tile_area_fit`), the scores stay those of the tile at the pixels' centres."""
    ys, xs = np.nonzero(ground)
    vals = g[ys, xs].astype(np.float64)
    pts = np.stack([xs + 0.5, ys + 0.5], axis=1)
    train = ((xs // BLOCK + ys // BLOCK) % 2) == 0
    base = np.zeros_like(vals)
    if plane:
        coef = plane_fit(vals[train], pts[train, 0], pts[train, 1])
        base = coef[0] + coef[1] * pts[:, 0] + coef[2] * pts[:, 1]
    z = vals - base
    best = (-np.inf, v)
    tweaks = [(1.0, 0.0)] + ([(f, a) for f in (0.995, 1.0, 1.005) for a in (-0.3, 0.0, 0.3)] if refine else [])
    for f, a in tweaks:
        r = math.radians(a)
        rot = np.array([[math.cos(r), math.sin(r)], [-math.sin(r), math.cos(r)]])
        vv = (v @ rot) * f
        uv = uv_of(pts[train], vv, c)
        t = tile_from(z[train], uv)
        sc = r2(z[train], tile_at(t, uv))
        if sc > best[0]:
            best = (sc, vv)
    vv = best[1]
    uv = uv_of(pts, vv, c)
    t_train = tile_from(z[train], uv[train])
    # (a line of the drawing crossing the ring is no part of the tone: pixels far off the first fit are left out of
    # the tile, not out of the score)
    res = z - tile_at(t_train, uv)
    keep = np.abs(res) <= max(25.0, 3 * 1.4826 * float(np.median(np.abs(res))))
    t_train = tile_from(z[train & keep], uv[train & keep]) if (train & keep).sum() > 30 else t_train
    r2_out = r2(vals[~train], base[~train] + tile_at(t_train, uv[~train])) if (~train).sum() > 30 else float("nan")
    tile = tile_from(z[keep], uv[keep]) if keep.sum() > 30 else tile_from(z, uv)
    out = {"tile": tile, "v": vv, "c": c, "r2_in": r2(vals, base + tile_at(tile, uv)), "r2_out": r2_out,
           "kept": float(keep.mean()), "keep": keep}
    if area:  # (the tile the renderer gives back as these pixels, from the kept ones: `tile_area_fit`)
        k = keep if keep.sum() > 30 else np.ones_like(keep)
        out["tile"] = tile_area_fit(z[k], xs[k], ys[k], vv, c)
    return out


def tile_predict(tile: np.ndarray, v: np.ndarray, c: np.ndarray, xs: np.ndarray, ys: np.ndarray,
                 ss: int = AREA_SS) -> np.ndarray:
    """The tile drawn on the pixels (*xs*, *ys*) as the renderer draws it: the mean over ss x ss points of each."""
    pts = samples(xs, ys, ss)
    return tile_at(tile, uv_of(pts, v, c)).reshape(len(xs), ss * ss).mean(axis=1)


def wrap_blur(tile: np.ndarray, sigma: float) -> np.ndarray:
    """The tile blurred by *sigma* of its own samples, wrapping round."""
    if sigma <= 0:
        return tile
    p = tile.shape[0] // 2
    return cv2.GaussianBlur(np.pad(tile, p, mode="wrap"), (0, 0), sigma)[p:-p, p:-p]


def tile_refit(tile: np.ndarray, v: np.ndarray, c: np.ndarray, gl: np.ndarray, ring: np.ndarray
               ) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, float, float, float]:
    """The reader's fit of the stored tile to its own ring: the phase on a grid of the cell and finer round the
    best, then pitch (+-1.5 %) and angle (+-0.5 degree) round the ring's centre and the phase again, then the
    tile's softness (a blur of `SOFTEN` px of the reader's page in the tile's own samples: a page scaled up shows
    its dots softer than the tile made at the writer's size), the levels (gain, offset) by least squares each
    time, every guess drawn by the area model (`tile_predict`). Returns (the tile as softened, lattice, centre,
    gain, offset, the blur, the share of the ring's variance)."""
    ys, xs = np.nonzero(ring)
    if xs.size < 50:
        return tile, v, c, 1.0, 0.0, 0.0, float("nan")
    if xs.size > 2000:
        pick = np.random.default_rng(xs.size).choice(xs.size, 2000, replace=False)
        ys, xs = ys[pick], xs[pick]
    vals = gl[ys, xs].astype(np.float64)

    def score(tl: np.ndarray, vv: np.ndarray, cc: np.ndarray) -> tuple[float, float, float]:
        # (trimmed: the worst tenth of the pixels - a line of the drawing crossing the ring - left out of the levels
        # and of the score)
        p = tile_predict(tl, vv, cc, xs, ys)
        a = np.stack([p, np.ones_like(p)], axis=1)
        sol, *_ = np.linalg.lstsq(a, vals, rcond=None)
        r2_ = (vals - a @ sol) ** 2
        kept = r2_ <= np.percentile(r2_, 90)
        sol, *_ = np.linalg.lstsq(a[kept], vals[kept], rcond=None)
        gain = float(np.clip(sol[0], 0.5, 2.0))
        off = float(np.mean(vals[kept] - gain * p[kept]))
        e = (vals - gain * p - off) ** 2
        return float(np.mean(np.sort(e)[:max(1, int(0.9 * e.size))])), gain, off

    best: tuple[float, np.ndarray, np.ndarray, np.ndarray, float, float, float] = (np.inf, tile, v, c, 1.0, 0.0, 0.0)

    def consider(tl: np.ndarray, vv: np.ndarray, cc: np.ndarray, sg: float) -> None:
        nonlocal best
        e, gain, off = score(tl, vv, cc)
        if e < best[0]:
            best = (e, tl, vv, cc, gain, off, sg)

    def phases(grid: np.ndarray) -> None:
        _e, tl, vv, cc, _g, _o, sg = best
        for pa in grid:
            for pb in grid:
                consider(tl, vv, cc + pa * vv[0] + pb * vv[1], sg)

    phases(np.arange(8) / 8)
    phases(np.linspace(-1 / 16, 1 / 16, 5))
    _e, tl0, v0, c0, _g, _o, _s = best
    # (pitch and angle changed round the ring's own centre, the phase there kept: changed round the page's origin a
    # 1 % pitch moves the dots by a period or more where the region lies, and the phase is lost)
    centre = np.array([xs.mean() + 0.5, ys.mean() + 0.5])
    for f in (0.985, 0.99, 0.995, 1.0, 1.005, 1.01, 1.015):
        for ang in (-0.5, 0.0, 0.5):
            r = math.radians(ang)
            rot = np.array([[math.cos(r), math.sin(r)], [-math.sin(r), math.cos(r)]])
            consider(tl0, (v0 @ rot) * f, centre + ((c0 - centre) @ rot) * f, 0.0)
    phases(np.linspace(-1 / 16, 1 / 16, 5))
    phases(np.linspace(-1 / 32, 1 / 32, 5))
    _e, _t, vb, cb, _g, _o, _s = best
    pitch = float(np.linalg.norm(vb[0]))
    for sg in SOFTEN[1:]:
        consider(wrap_blur(tile, sg * tile.shape[0] / max(pitch, 1e-6)), vb, cb, sg)
    e, tl, vb, cb, gain, off, sg = best
    trim = np.sort((vals - vals.mean()) ** 2)[:max(1, int(0.9 * vals.size))]  # (the same tenth out of the variance)
    return tl, vb, cb, gain, off, sg, 1.0 - e / max(float(trim.mean()), 1e-6)


# ------------------------------------------------------------------ the product's use
def fit(g: np.ndarray, ground: np.ndarray, c: np.ndarray | None = None) -> Tile | None:
    """The tile of the tone on *ground* (bool) of the grey picture *g*, or None where the ground is no sure tone: no
    lattice, one under `TONE_CONF`, or a tile that explains less than `TILE_SURE` of the held-out pixels' variance.
    *c*: the tile's origin (any point will do: the tile holds the phase; by default the ground's first pixel)."""
    found = lattice(g, ground)
    if found is None or found[1] < TONE_CONF:
        return None
    v, conf, _shade = found
    if c is None:
        ys, xs = np.nonzero(ground)
        c = np.array([float(xs[0]), float(ys[0])])
    model = tile_model(g, ground, v, c, area=True)
    if not model["r2_out"] >= TILE_SURE:  # (nan: too few held-out pixels to judge)
        return None
    return Tile(model["tile"], model["v"], np.asarray(c, np.float64), conf, float(model["r2_out"]))


def grey_ground(rgb: np.ndarray, ground: np.ndarray) -> bool:
    """Whether the ground (bool) of the RGB picture is grey: no more than `COLOUR_SHARE` of it colour."""
    px = rgb[ground][:, :3].astype(np.int16)
    if not px.size:
        return False
    spread = px.max(axis=1) - px.min(axis=1)
    return float((spread > COLOUR_SPREAD).mean()) <= COLOUR_SHARE


_LAST = threading.local()  # (`last`: the tile of this thread's last fill)


def last() -> Tile | None:
    """The tile this thread's last `fill` drew (its lattice and origin in the image's pixels), None where that fill
    declined; taken once (a second call gives None)."""
    tile = getattr(_LAST, "tile", None)
    _LAST.tile = None
    return tile


@analysis.timed("tile_fill")
def ring_tile(image: np.ndarray, hole: np.ndarray, scale: float = 1.0
              ) -> tuple[Tile, tuple[int, int, int, int], np.ndarray] | None:
    """The tile of the ground round *hole* (bool, the page), where that ground is a sure grey tone (`fit`): the tile
    with its lattice and origin in the window's px, the window (x0, y0, x1, y1 of the page) and the hole taken there
    `TONE_GROW` px wider with what it encloses (the pixels the tone fill, `artwork.fill_tone`, paints). The ground is
    `TONE_BAND` px round it at the page's *scale*, read on *image* (RGB); None where it is no sure grey tone."""
    ys, xs = np.nonzero(hole)
    if not xs.size or image.ndim != 3:
        return None
    h, w = hole.shape[:2]
    band = pagescale.px(TONE_BAND, scale)
    reach = band + TONE_GROW + 2
    x0, y0 = max(0, int(xs.min()) - reach), max(0, int(ys.min()) - reach)
    x1, y1 = min(w, int(xs.max()) + 1 + reach), min(h, int(ys.max()) + 1 + reach)
    if (x1 - x0) * (y1 - y0) > MOST_PX:
        return None
    part = image[y0:y1, x0:x1]
    taken = closed(cv2.dilate(hole[y0:y1, x0:x1].astype(np.uint8), np.ones((2 * TONE_GROW + 1,) * 2, np.uint8)) > 0)
    ground = grow(taken, band) & ~grow(taken, 1)
    if int(ground.sum()) < 300 or not grey_ground(part, ground):
        return None
    found = fit(luma(part), ground)
    if found is None:
        analysis.count("tile_fill.unsure")
        return None
    return found, (x0, y0, x1, y1), taken


def fill(image: np.ndarray, hole: np.ndarray, scale: float = 1.0) -> bool:
    """Fill *hole* (bool, the page) in place with the tone of the ground round it, where that ground is a sure grey
    tone (`ring_tile`): the hole taken `TONE_GROW` px wider with what it encloses, its pixels drawn from the tile as
    the renderer draws a pattern (`tile_predict`), the grey in every channel. Whether it was filled (nothing is
    changed otherwise)."""
    _LAST.tile = None
    got = ring_tile(image, hole, scale)
    if got is None:
        return False
    found, (x0, y0, x1, y1), taken = got
    part = image[y0:y1, x0:x1]
    ty, tx = np.nonzero(taken)
    pred = tile_predict(found.tile, found.v, found.c, tx, ty)
    grey = np.clip(np.round(pred), 0, 255).astype(np.uint8)
    part[ty, tx, :3] = grey[:, None]
    _LAST.tile = Tile(found.tile, found.v, found.c + np.array([x0, y0], np.float64), found.conf, found.r2_out)
    return True
