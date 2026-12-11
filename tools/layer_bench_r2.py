"""Round 2 of the layer measurement (`tools/layer_bench.py`, mangamod 0.4 sections 5 and 8c): why the vector (SVG)
candidates of round 1 failed, and better ones - every candidate written as an SVG layer file and drawn by the
program's own profile (`taslation.svglayer.check`, then `render`), never by a private rasteriser. Developer tool,
numbers and contact sheets only, on the processor alone (CUDA hidden, socket guard), on round 1's work folder.

The causes put to the test (each a hypothesis, one measurement, a verdict in the report's "Causes"):

* A, screentone. H1: the page's tone is the print's dot lattice low-passed by the page's scaling (and JPEG), so a
  sharp round dot has the wrong shape and its fitted coverage the wrong mean - measured as the share of variance a
  round dot explains, the same dot blurred, and a periodic tile (below), on every square of 112 px of the pages with a
  lattice's sign (`squares`). H2: many squares the dot model leaves are strictly periodic all the same (an alias
  lattice) - the tile model's share of the variance on held-out pixels. The candidate: the lattice (two vectors and a
  phase, page units) and ONE PERIOD'S TILE of the ring round the mask (`TILE_N` x `TILE_N` grey samples, a line of
  the drawing crossing the ring left out), as an SVG pattern whose content is that small PNG (`patternTransform` = the
  lattice). The tile is fitted so that the renderer's area sampling gives the ring's pixels back (`tile_area_fit`):
  a tile averaged at the pixels' centres comes back blurred once more and loses a sixth of a fine tone's contrast.
  The reader fits phase, pitch (+-1.5 %), angle, softness and levels to its own ring (`tile_refit`), or, when its own
  ring shows a sure lattice, builds the tile again there (`tile_rebuilt`); `tile_stored` is the file's tile at the
  file's phase; `dot_refit` round 1's round dots drawn by the profile; a graded tone as two tiles blended by a
  gradient mask (`grad_tile2`).
* B, the page box off. H: the offset comes from placing by the page box alone. The candidate: the reader registers
  each region: the erase mask the file holds against how far its own page lies from the ground round it, both
  blurred (`register`: +-`REG_RANGE` of the page's height, scale +-`REG_SCALE`, sub-pixel), trusted when the peak
  reaches `REG_NCC` and stands `REG_RATIO` times over the best other peak, used when it moves the region by more than
  `REG_MOVE` px; a best place on the search's border or a best scale at the range's end is no maximum. The writer
  runs the same registration on its own page (`self_register`): what it finds there is the estimator's bias for the
  region (two numbers the file can hold), which the reader subtracts (`corrected`), and only regions the writer
  found sure are registered. Masters with 0.3 % and 1 % of the box off and with a 1 % scale error.
* C, lines and grey. H1: tracing one level of an anti-aliased thin line gives blobs and loses the grey. The
  candidates: one level within a finer tolerance (`TOL_FINE`), stacked iso-levels (`ISO_LEVELS`, each traced as
  Bezier outlines and painted in the ink at the opacity that makes the stack the measured coverage) and centre lines
  (a skeleton with stroke widths from the coverage round it, outlines only where a stroke is thicker than `THICK`
  px). H2: the lines LaMa continues are poor themselves - the writer's erase against the reader's own in the hole.
  The width of the edges (10-90 % rise, `edge_width`) of each, of VTracer's trace and of the raster drawn at 3 and 4
  times the page (`EDGE_SCALES`): where a master sharper than the page would show what a raster cannot.
* D, flat grounds: the ring colour (2-6 px round the hole: ringing next to the lettering) against a ring farther out
  (`FAR_RING`), the hole against the halo the master shows round the lettering (`HALO_DEV`), and the seam in grey
  levels (`edge_levels`) beside round 1's step, a ratio to the ground's texture.
* E, gradients and busy drawing: the ring's smooth part (a blur) against its texture: a plane, several stops along
  the gradient, the texture left; candidates a multi-stop linear gradient (`grad_stops`, `busy_vec` with the lines)
  and the two tiles.

VTracer (the `vtracer` package, MIT licence), a ready-made tracer, is measured as a candidate when it is installed -
an optional measuring aid of this tool, imported only when needed; without it its candidates are left out and the
report says so: the writer's erase traced whole with each of `VT_SETTINGS` (`vt_default`, `vt_fine`, `vt_coarse`),
the lettering and lines of C (`vt_color`, `vt_binary`) and a square of screentone as it is (`tone_patch`), its file
as written put to the profile (accepted, refused, dropped; counts against the caps), and drawn with one rewrite only:
its paths in a group that places them.

Every candidate, raster and vector alike, is placed twice on every master: by the page box alone (`box`, as round 1
placed everything) and by the reader's registration where it is used (`reg`; the box elsewhere); the report gives
both for each. Planted regions are scored against the page before planting (`true_*`), all against the reader's own
erase as in round 1. All masters derive from the writer's one page (about 1170 px high), which favours a raster; the
report adds a drawn print at 0.5, 1 and 2 (`resolution_check`) and the edges' width at 3 and 4 (C).

Steps (in --out, which like --work must lie outside the repository):

    python tools/layer_bench_r2.py --work WORK --out OUT squares   # A over every square with a lattice (~20 min)
    python tools/layer_bench_r2.py --work WORK --out OUT measure   # A-E on round 1's chosen regions (~30 min)
    python tools/layer_bench_r2.py --work WORK --out OUT sheets    # round 1's best beside round 2's (from measure)
    python tools/layer_bench_r2.py --work WORK --out OUT report    # OUT/report.md: the causes and round 2's tables
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import layer_bench as lb  # noqa: E402  (it hides the GPU before anything imports torch)
import cv2  # noqa: E402
import numpy as np  # noqa: E402

import openmantra  # noqa: E402
from taslation import netguard, svglayer  # noqa: E402

TILE_N = 16  # samples a side of one period's tile
TILE_PAD = 2  # samples of the tile repeated round its PNG, so that the renderer's interpolation wraps
TILE_SURE = 0.5  # share of the variance the tile explains on held-out pixels for a sure tile
BLOCK = 8  # px: the held-out pixels are every other block of this side (a checkerboard of blocks)
REG_RANGE = 0.01  # of the page's height: the registration's search each way
REG_SCALE = 0.02  # the registration's scale search each way
REG_STEP = 0.005
REG_RATIO = 1.1  # the best correlation over the best one 3 px or more away, at the least, for a trusted registration
REG_NCC = 0.5  # the best correlation at the least (true locks on the trial regions: 0.56 to 0.99; a line-art region
# whose large erase mask is not the shape of the ink round it locked at 0.33, 13 px off, with a ratio of 9)
REG_MOVE = 1.0  # px of the file's page: a trusted registration that moves the region less is not used (the box is)
ISO_LEVELS = (0.12, 0.37, 0.62, 0.87)  # coverage levels traced and stacked
TOL_FINE = 0.0002  # of the page's height (0.23 px at 1168): the Bezier fit's tolerance of round 2's paths (round 1:
# `layer_bench.TOL`, 0.0008, 0.93 px - as wide as a thin line itself)
THICK = 5.0  # px: a stroke wider than this is an outline in the centre-line representation
FAR_RING = (6, 12)  # writer px round the hole: the ring the flat ground's colour is taken from
HALO_DEV = 6.0  # grey levels: a band round the hole whose median differs more from the ground is the lettering's halo
HALO_MAX = 4  # writer px the reader grows the hole of a flat ground by at the most
SQUARE = 112  # px: the squares A counts (round 1's `PLANT_WIN`)
SQUARE_STEP = 32
SCALES_C = (0.5, 1.0, 2.0)
EDGE_SCALES = (3.0, 4.0)  # C: a master sharper than the page (no master of the sample is): the edges' width alone
TONE_WIN = 64  # px: the square of screentone VTracer traces as it is


@dataclass(frozen=True)
class Master2(lb.Master):
    """Round 1's master and a scale error: the content scaled by 1 + *zoom* round the page's centre."""

    zoom: float = 0.0


MASTERS2 = lb.MASTERS + (Master2("misreg1%", misreg=0.01), Master2("zoom1%", zoom=0.01))
BY_NAME2 = {m.name: m for m in MASTERS2}
BOX_OFF = ("misreg0.3%", "mixB", "misreg1%", "zoom1%")
SHEET_MASTERS2 = ("x0.5", "x1.0", "x2.0", "misreg1%")


def make_master2(page: np.ndarray, m: lb.Master) -> np.ndarray:
    z = getattr(m, "zoom", 0.0)
    if not z:
        return lb.make_master(page, m)
    out = lb.resample(page, m.scale)
    h, w = out.shape[:2]
    dx, dy = lb.offset_of(m, out.shape)
    k = 1.0 + z
    mat = np.float32([[k, 0, (1 - k) * w / 2 + dx], [0, k, (1 - k) * h / 2 + dy]])
    out = cv2.warpAffine(out, mat, (w, h), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    out = np.clip(np.round(out.astype(np.float32)), 0, 255).astype(np.uint8)
    plain = lb.Master(m.name, 1.0, m.jpeg, m.gamma)
    return lb.make_master(out, plain) if (m.jpeg or m.gamma != 1.0) else out


def true_matrix(m: lb.Master, shape: tuple[int, ...], mx0: int, my0: int) -> np.ndarray:
    """Placed crop coordinates (the page box's) to where the content lies on master *m*, as a 2 x 3 matrix."""
    k = 1.0 + getattr(m, "zoom", 0.0)
    dx, dy = lb.offset_of(m, shape)
    cx, cy = shape[1] / 2, shape[0] / 2
    return np.array([[k, 0, k * (mx0 - cx) + cx + dx - mx0], [0, k, k * (my0 - cy) + cy + dy - my0]], np.float64)


def warp(arr: np.ndarray, mat: np.ndarray) -> np.ndarray:
    if np.allclose(mat, [[1, 0, 0], [0, 1, 0]]):
        return arr
    h, w = arr.shape[:2]
    return cv2.warpAffine(arr.astype(np.float32), mat.astype(np.float32), (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def apply(mat: np.ndarray, pts: np.ndarray) -> np.ndarray:
    return pts @ mat[:, :2].T + mat[:, 2]


# ------------------------------------------------------------------ SVG
def grey_hex(v: float) -> str:
    return "#" + f"{int(np.clip(round(v), 0, 255)):02x}" * 3


def svg_doc(bw: float, bh: float, defs: list[str], body: list[str], wrap: str = "") -> bytes:
    head = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {bw:.0f} {bh:.0f}">'
    d = "<defs>" + "".join(defs) + "</defs>" if defs else ""
    inner = "".join(body)
    if wrap:
        inner = f'<g transform="{wrap}">{inner}</g>'
    return (head + d + inner + "</svg>").encode("ascii")


def draw(svg: bytes, h: int, w: int, clip: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """The layer *svg* through the program's profile and renderer: (grey, alpha 0-1) on h x w pixels."""
    layer = svglayer.check(svg)
    rgba = svglayer.render(layer, w, h, clip_mask=None if clip is None else np.clip(clip, 0, 1).astype(np.float32))
    return lb.luma(rgba), rgba[..., 3].astype(np.float32) / 255.0


def png_tile(tile: np.ndarray) -> str:
    t = np.pad(np.clip(np.round(tile), 0, 255).astype(np.uint8), TILE_PAD, mode="wrap")
    ok, data = cv2.imencode(".png", t, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    import base64

    return "data:image/png;base64," + base64.b64encode(data.tobytes()).decode("ascii")


def pattern_def(pid: str, tile: np.ndarray, v_u: np.ndarray, c_u: np.ndarray) -> str:
    """A pattern of one lattice cell (pattern space 0-1 x 0-1) carrying *tile* as a small PNG, mapped onto the
    lattice *v_u* (rows, units) with the tile's origin at *c_u* (units)."""
    n = tile.shape[0]
    off, side = -TILE_PAD / n, (n + 2 * TILE_PAD) / n
    (a, b), (c, d) = v_u
    return (f'<pattern id="{pid}" patternUnits="userSpaceOnUse" width="1" height="1" patternTransform="matrix('
            f'{a:.4f} {b:.4f} {c:.4f} {d:.4f} {c_u[0]:.3f} {c_u[1]:.3f})"><image x="{off:.5f}" y="{off:.5f}" '
            f'width="{side:.5f}" height="{side:.5f}" preserveAspectRatio="none" href="{png_tile(tile)}"/></pattern>')


# ------------------------------------------------------------------ A: the periodic tile
def uv_of(pts: np.ndarray, v: np.ndarray, c: np.ndarray) -> np.ndarray:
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
    n = tile.shape[0]
    x, y = uv[:, 0] * n - 0.5, uv[:, 1] * n - 0.5
    x0, y0 = np.floor(x), np.floor(y)
    fx, fy = x - x0, y - y0
    i0, j0 = x0.astype(int) % n, y0.astype(int) % n
    i1, j1 = (i0 + 1) % n, (j0 + 1) % n
    return ((1 - fx) * (1 - fy) * tile[j0, i0] + fx * (1 - fy) * tile[j0, i1] + (1 - fx) * fy * tile[j1, i0]
            + fx * fy * tile[j1, i1])


AREA_SS = 4  # samples a side per pixel in the area model of a drawn tile (as the profile draws a pattern: 4 x 4)


def _area_rows(xs: np.ndarray, ys: np.ndarray, v: np.ndarray, c: np.ndarray, n: int, ss: int = AREA_SS
               ) -> np.ndarray:
    """The matrix that gives each pixel (*xs*, *ys*) from a tile's n x n texels as the renderer draws a pattern:
    the mean over ss x ss points of the pixel of the tile looked up bilinearly (wrapping round)."""
    pts = lb._samples(xs, ys, ss)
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


def _torus_laplacian(n: int) -> np.ndarray:
    k = np.arange(n * n)
    i, j = k % n, k // n
    lap = np.zeros((n * n, n * n))
    lap[k, k] = 4.0
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        lap[k, ((j + dj) % n) * n + (i + di) % n] -= 1.0
    return lap


def tile_area_fit(vals: np.ndarray, xs: np.ndarray, ys: np.ndarray, v: np.ndarray, c: np.ndarray,
                  n: int = TILE_N, most: int = 4000) -> np.ndarray:
    """The tile whose drawing (`_area_rows`: each pixel the mean of the tile over its area) gives the pixels *vals*
    at (*xs*, *ys*), by least squares with a little smoothness (the Laplacian round the cell): a tile averaged at
    the pixels' centres (`tile_from`) comes back from the renderer blurred once more, by the pixel's area - a dot
    tone near the pixel's own size loses a sixth of its contrast that way."""
    if xs.size > most:
        pick = np.random.default_rng(xs.size).choice(xs.size, most, replace=False)
        xs, ys, vals = xs[pick], ys[pick], vals[pick]
    a = _area_rows(xs, ys, v, c, n)
    ata = a.T @ a
    lam = 0.02 * float(np.mean(np.diag(ata)))
    lhs = ata + lam * _torus_laplacian(n) + 1e-6 * lam * np.eye(n * n)
    rhs = a.T @ vals.astype(np.float64)
    return np.linalg.solve(lhs, rhs).reshape(n, n)


def _r2(vals: np.ndarray, pred: np.ndarray) -> float:
    return 1.0 - float(np.mean((vals - pred) ** 2)) / max(float(vals.var()), 1e-6)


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
        coef = lb.plane_fit(vals[train], pts[train, 0], pts[train, 1])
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
        sc = _r2(z[train], tile_at(t, uv))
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
    r2_out = _r2(vals[~train], base[~train] + tile_at(t_train, uv[~train])) if (~train).sum() > 30 else float("nan")
    tile = tile_from(z[keep], uv[keep]) if keep.sum() > 30 else tile_from(z, uv)
    out = {"tile": tile, "v": vv, "c": c, "r2_in": _r2(vals, base + tile_at(tile, uv)), "r2_out": r2_out,
           "kept": float(keep.mean()), "keep": keep}
    if area:  # (the tile the renderer gives back as these pixels, from the kept ones: `tile_area_fit`)
        k = keep if keep.sum() > 30 else np.ones_like(keep)
        out["tile"] = tile_area_fit(z[k], xs[k], ys[k], vv, c)
    return out


def dot_blur_r2(g: np.ndarray, ground: np.ndarray, t: lb.Tone, origin: tuple[float, float]) -> float:
    """The share of the variance the round-dot tone *t* explains once blurred (the best of three widths), levels
    by least squares: the dot model with the page's low-pass."""
    ys, xs = np.nonzero(ground)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    drawn = lb.render_tone((y1 - y0, x1 - x0), (x0 + origin[0], y0 + origin[1]), t)
    vals = g[ys, xs].astype(np.float64)
    best = -np.inf
    for sigma in (0.5, 0.8, 1.2):
        b = cv2.GaussianBlur(drawn, (0, 0), sigma)[ys - y0, xs - x0].astype(np.float64)
        a = np.stack([b, np.ones_like(b)], axis=1)
        sol, *_ = np.linalg.lstsq(a, vals, rcond=None)
        best = max(best, _r2(vals, a @ sol))
    return best


_PAGES: dict[str, Any] = {}


def _square_page(args: tuple[str, int]) -> list[dict[str, Any]]:
    root, pi = args
    from taslation.render import artwork

    if root not in _PAGES:
        _PAGES[root] = openmantra.load(Path(root))
    rgb = lb.page_rgb(_PAGES[root][pi])
    if artwork.colour_page(rgb, (0, 0, rgb.shape[1], rgb.shape[0])):
        return []
    g = lb.luma(rgb)
    h, w = g.shape
    out = []
    ys, xs = np.mgrid[0:SQUARE, 0:SQUARE]
    for y0 in range(0, h - SQUARE + 1, SQUARE_STEP):
        for x0 in range(0, w - SQUARE + 1, SQUARE_STEP):
            win = g[y0:y0 + SQUARE, x0:x0 + SQUARE]
            p10, p90 = float(np.percentile(win, 10)), float(np.percentile(win, 90))
            if p90 - p10 <= lb.FLAT_SPREAD:
                continue
            coef = lb.plane_fit(win.ravel(), xs.ravel(), ys.ravel())
            plane = coef[0] + coef[1] * xs + coef[2] * ys
            if float(np.percentile(np.abs(win - plane), 90)) <= 6:
                continue
            ground = np.zeros(g.shape, bool)
            ground[y0:y0 + SQUARE, x0:x0 + SQUARE] = True
            found = lb.lattice(g, ground)
            if found is None or found[1] < 0.5:
                continue
            t = lb.tone_fit(g, ground, w, h, most=800)
            if t is None:
                continue
            sub = g[y0:y0 + SQUARE, x0:x0 + SQUARE]
            gr = np.ones(sub.shape, bool)
            c = t.c - np.array([x0, y0])
            m0 = tile_model(sub, gr, t.v, c)
            m1 = tile_model(sub, gr, t.v, c, plane=True)
            out.append({"page": pi, "x": x0, "y": y0, "conf": t.conf, "pitch": t.pitch, "shade": t.shade,
                        "dot": t.r2, "dot_blur": dot_blur_r2(sub, gr, lb.Tone(t.v, c, t.r, t.light, 0, 255), (0, 0)),
                        "tile_in": m0["r2_in"], "tile_out": m0["r2_out"], "tile_plane_out": m1["r2_out"]})
    return out


def squares(work: Path, root: Path, out: Path) -> None:
    """A over the pages: every square of `SQUARE` px (step `SQUARE_STEP`, flat and smooth ones left out) where the
    autocorrelation shows a lattice (0.5 or more): how much of its variance a round dot, a blurred round dot and the
    periodic tile (on held-out pixels, with and without a plane) explain."""
    n = len(openmantra.load(root))
    rows: list[dict[str, Any]] = []
    t0 = time.monotonic()
    with ProcessPoolExecutor(3) as pool:
        for i, got in enumerate(pool.map(_square_page, [(str(root), pi) for pi in range(n)])):
            rows += got
            if i % 20 == 0:
                print(f"  squares: page {i + 1}/{n}, {len(rows)} squares, {time.monotonic() - t0:.0f} s", flush=True)
    (out / "squares.json").write_text(json.dumps(rows), encoding="utf-8")
    print(f"squares: {len(rows)} squares with a lattice's sign on {n} pages, {time.monotonic() - t0:.0f} s")


# ------------------------------------------------------------------ B: registration
def _sub(a: float, b: float, c: float) -> float:
    den = a - 2 * b + c
    return 0.0 if abs(den) < 1e-9 else float(np.clip(0.5 * (a - c) / den, -0.5, 0.5))


def deviation(win: np.ndarray, tmpl: np.ndarray, r: int) -> np.ndarray:
    """How far each pixel of the (blurred) window lies from the ground, either way, 0-1: the ground the median of a
    band of 16 px just past where the placed mask can reach (its growth by the search's reach); scaled by the 98th
    percentile of the deviation inside that reach."""
    th, tw = tmpl.shape
    reach = np.zeros(win.shape, np.uint8)
    reach[r:r + th, r:r + tw] = tmpl > 0.05
    inner = cv2.dilate(reach, np.ones((2 * r + 1, 2 * r + 1), np.uint8)) > 0
    band = (cv2.dilate(reach, np.ones((2 * r + 33, 2 * r + 33), np.uint8)) > 0) & ~inner
    ground = float(np.median(win[band])) if band.sum() >= 20 else float(np.median(win))
    dev = np.abs(win - ground)
    top = float(np.percentile(dev[inner], 98))
    return np.clip(dev / max(top, 8.0), 0, 1).astype(np.float32)


def register(ml: np.ndarray, tmpl: np.ndarray, mx0: int, my0: int, light_letters: bool, s: float
             ) -> dict[str, float]:
    """The reader's registration of a region: the placed tight mask's coverage *tmpl* (the crop at mx0, my0 of the
    master's grey *ml*) correlated (normalised, mean taken out) with the master's ink, over shifts of +-`REG_RANGE` of
    the page's height and scales +-`REG_SCALE` round the crop's centre. Both are blurred by 1.5 px of the file's
    page (a screentone's dots, 3 px apart, become their mean grey; the lettering stays); the ink is how far the
    blurred page lies from its ground either way (`deviation`: dark glyphs and the white round them alike). The peak
    is refined to a sub-pixel and the scale between its steps by parabolas. Returns the transform of the placed crop
    (dx, dy, k), the peak's correlation and its ratio to the best other local peak outside the main lobe (the
    connected pixels round the peak above halfway from the median to it): a repeated shape (two like lines of
    lettering) gives a second peak near the first, and a low ratio."""
    th, tw = tmpl.shape
    r = int(math.ceil(REG_RANGE * ml.shape[0])) + 2
    sigma = max(1.0, 1.5 * s)
    # (the template is the mask's box and a little ground round it, not the whole crop: the drawing farther out
    # would only dilute the correlation)
    ys, xs = np.nonzero(tmpl > 0.05)
    if not xs.size:
        return {"dx": 0.0, "dy": 0.0, "k": 1.0, "ncc": 0.0, "ratio": 0.0}
    mg = max(3, int(round(4 * s))) + int(math.ceil(REG_SCALE * max(th, tw) / 2)) + int(math.ceil(2 * sigma))
    bx0, by0 = max(0, xs.min() - mg), max(0, ys.min() - mg)
    bx1, by1 = min(tw, xs.max() + 1 + mg), min(th, ys.max() + 1 + mg)
    e = 3 * int(math.ceil(sigma))  # (blurred with its own surroundings, then cut to the search's reach)
    pad = r + e
    big = cv2.copyMakeBorder(ml.astype(np.float32), pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    win = big[my0 + by0:my0 + by1 + 2 * pad, mx0 + bx0:mx0 + bx1 + 2 * pad]
    win = cv2.GaussianBlur(win, (0, 0), sigma)[e:-e, e:-e]
    ink = deviation(win, tmpl[by0:by1, bx0:bx1], r)
    tmpl_b = cv2.GaussianBlur(tmpl.astype(np.float32), (0, 0), sigma)
    found = []
    for k in np.arange(1 - REG_SCALE, 1 + REG_SCALE + 1e-9, REG_STEP):
        t = warp(tmpl_b, np.array([[k, 0, (1 - k) * tw / 2], [0, k, (1 - k) * th / 2]]))[by0:by1, bx0:bx1]
        if float(t.std()) < 1e-3:
            found.append((-1.0, float(k), None, 0, 0))
            continue
        res = cv2.matchTemplate(ink, t.astype(np.float32), cv2.TM_CCOEFF_NORMED)
        y, x = np.unravel_index(int(np.argmax(res)), res.shape)
        found.append((float(res[y, x]), float(k), res, int(x), int(y)))
    one = int(np.argmin([abs(f[1] - 1.0) for f in found]))
    at_box = float(found[one][2][r, r]) if found[one][2] is not None else -1.0  # (the box's own place, no scale)
    i = int(np.argmax([f[0] for f in found]))
    scale_end = len(found) > 1 and i in (0, len(found) - 1) and found[one][2] is not None
    if scale_end:
        # the best scale at the range's end is no maximum: the visible shape is a little larger or smaller than the
        # mask (a halo, an outline), which pulls every region to the end of the range (on the identity master:
        # 0.98 or 1.02 and a shift of 1-3 px with it); the scale is then left at 1
        i = one
    v, k, res, x, y = found[i]
    if res is None or not np.isfinite(v):
        return {"dx": 0.0, "dy": 0.0, "k": 1.0, "ncc": 0.0, "ratio": 0.0}
    if not scale_end and 0 < i < len(found) - 1 and found[i - 1][0] > -1 and found[i + 1][0] > -1:
        k = k + REG_STEP * _sub(found[i - 1][0], v, found[i + 1][0])
    fx = _sub(res[y, x - 1], v, res[y, x + 1]) if 0 < x < res.shape[1] - 1 else 0.0
    fy = _sub(res[y - 1, x], v, res[y + 1, x]) if 0 < y < res.shape[0] - 1 else 0.0
    level = 0.5 * (v + float(np.median(res)))
    _n, lab = cv2.connectedComponents((res >= level).astype(np.uint8), connectivity=8)
    lobe = lab == lab[y, x]
    peaks = (res >= cv2.dilate(res, np.ones((5, 5), np.uint8))) & ~lobe
    second = float(res[peaks].max()) if peaks.any() else float(np.median(res))
    # a best place on the search's border is no maximum, only the slope's end (seen on a line-art region whose
    # mask the drawing round it outweighs: a ratio of 9 at 13 px off) - never trusted
    edge = not (0 < x < res.shape[1] - 1 and 0 < y < res.shape[0] - 1)
    return {"dx": x + fx - r, "dy": y + fy - r, "k": k, "ncc": v, "ratio": 0.0 if edge else v / max(second, 1e-3),
            "edge": float(edge), "ncc_box": at_box, "scale_end": float(scale_end)}


def self_register(page_l: np.ndarray, mask: np.ndarray, box: tuple[int, int, int, int], light_letters: bool
                  ) -> dict[str, float]:
    """The writer's own registration of a region on its own page, where the answer is known to be none: what it
    finds is the estimator's bias for this region (the visible shape is not centred on the mask: a halo, an
    outline, a white ground round the glyphs), two numbers the file can hold, and whether the lock is sure at all.
    The reader subtracts the bias from its own result and registers only the regions the writer found sure."""
    reg = register(page_l, np.clip(mask.astype(np.float32), 0, 1), box[0], box[1], light_letters, 1.0)
    reg["sure"] = float(reg["ratio"] >= REG_RATIO and reg["ncc"] >= REG_NCC and not reg.get("edge"))
    return reg


def corrected(reg: dict[str, float], own: dict[str, float], s: float) -> dict[str, float]:
    """The reader's registration *reg* on a master of scale *s* less the writer's own bias *own*."""
    out = dict(reg)
    out["dx"] = reg["dx"] - own["dx"] * s
    out["dy"] = reg["dy"] - own["dy"] * s
    out["k"] = reg["k"] / own["k"]
    return out


def reg_matrix(reg: dict[str, float], shape: tuple[int, int]) -> np.ndarray:
    th, tw = shape
    k = reg["k"]
    return np.array([[k, 0, (1 - k) * tw / 2 + reg["dx"]], [0, k, (1 - k) * th / 2 + reg["dy"]]], np.float64)


def svg_wrap(mat: np.ndarray, s: float, unit: float) -> str:
    """The registration as the SVG group's transform (units of the layer)."""
    if np.allclose(mat, [[1, 0, 0], [0, 1, 0]]):
        return ""
    k = mat[0, 0]
    return f"matrix({k:.5f} 0 0 {k:.5f} {mat[0, 2] / (s * unit):.3f} {mat[1, 2] / (s * unit):.3f})"


# ------------------------------------------------------------------ C: lines as iso-levels and as centre lines
def iso_paths(cov: np.ndarray, ink: float, unit: float, tol: float) -> tuple[list[str], int]:
    """The coverage *cov* (writer crop) as stacked iso-levels: each level's region traced as Bezier outlines and
    painted in *ink* at the opacity that makes the stack's coverage the mean coverage of its band."""
    out, prev, points = [], 0.0, 0
    for i, t in enumerate(ISO_LEVELS):
        hi = ISO_LEVELS[i + 1] if i + 1 < len(ISO_LEVELS) else 1.01
        band = (cov >= t) & (cov < hi)
        if not band.any():
            continue
        level = float(cov[band].mean())
        shape = lb.vectorise(np.clip(cov - t + 0.5, 0, 1), tol)
        d = lb.svg_path(shape.curves, unit, True)
        if not d:
            continue
        op = 1.0 - (1.0 - level) / max(1.0 - prev, 1e-6)
        prev = level
        points += sum(3 * len(sp) for sp in shape.curves)
        out.append(f'<path d="{d}" fill="{grey_hex(ink)}" fill-opacity="{np.clip(op, 0.01, 1):.3f}" '
                   f'fill-rule="evenodd"/>')
    return out, points


def single_paths(cov: np.ndarray, ink: float, unit: float, tol: float) -> tuple[list[str], int]:
    """Round 1's line: one level at half the coverage, filled with the ink."""
    shape = lb.vectorise(cov, tol)
    d = lb.svg_path(shape.curves, unit, True)
    return ([f'<path d="{d}" fill="{grey_hex(ink)}" fill-rule="evenodd"/>'] if d else []), \
        sum(3 * len(sp) for sp in shape.curves)


def thin(b: np.ndarray) -> np.ndarray:
    """Zhang-Suen thinning of the binary *b*."""
    img = np.pad(b.astype(np.uint8), 1)
    while True:
        changed = False
        for step in (0, 1):
            p = np.pad(img, 1)
            n = [p[:-2, 1:-1], p[:-2, 2:], p[1:-1, 2:], p[2:, 2:], p[2:, 1:-1], p[2:, :-2], p[1:-1, :-2], p[:-2, :-2]]
            nb = sum(x.astype(np.int32) for x in n)
            seq = n + [n[0]]
            a = sum(((seq[i] == 0) & (seq[i + 1] == 1)).astype(np.int32) for i in range(8))
            if step == 0:
                c = (n[0] * n[2] * n[4] == 0) & (n[2] * n[4] * n[6] == 0)
            else:
                c = (n[0] * n[2] * n[6] == 0) & (n[0] * n[4] * n[6] == 0)
            rm = (img == 1) & (nb >= 2) & (nb <= 6) & (a == 1) & c
            if rm.any():
                img[rm] = 0
                changed = True
        if not changed:
            return img[1:-1, 1:-1].astype(bool)


N8 = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))


def trace(skel: np.ndarray) -> list[list[tuple[int, int]]]:
    pts = set(zip(*np.nonzero(skel)))

    def nb(p: tuple[int, int]) -> list[tuple[int, int]]:
        return [(p[0] + a, p[1] + b) for a, b in N8 if (p[0] + a, p[1] + b) in pts]

    deg = {p: len(nb(p)) for p in pts}
    seen: set[frozenset] = set()
    lines = []

    def walk(a: tuple[int, int], b: tuple[int, int]) -> list[tuple[int, int]]:
        path, prev, cur = [a, b], a, b
        seen.add(frozenset((a, b)))
        while deg[cur] == 2:
            nxt = [q for q in nb(cur) if q != prev and frozenset((cur, q)) not in seen]
            if not nxt:
                break
            seen.add(frozenset((cur, nxt[0])))
            prev, cur = cur, nxt[0]
            path.append(cur)
        return path

    for p in sorted(pts, key=lambda p: deg[p] == 2):
        for q in nb(p):
            if frozenset((p, q)) not in seen:
                lines.append(walk(p, q))
    return lines


def rdp(p: np.ndarray, eps: float) -> list[int]:
    keep = [0, len(p) - 1]
    stack = [(0, len(p) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = p[i], p[j]
        ab = b - a
        n = float(np.hypot(*ab))
        seg = p[i + 1:j] - a
        d = np.abs(ab[0] * seg[:, 1] - ab[1] * seg[:, 0]) / n if n > 1e-9 else np.hypot(seg[:, 0], seg[:, 1])
        k = int(np.argmax(d))
        if d[k] > eps:
            keep.append(i + 1 + k)
            stack += [(i, i + 1 + k), (i + 1 + k, j)]
    return sorted(set(keep))


def stroke_paths(cov: np.ndarray, ink: float, unit: float, tol: float) -> tuple[list[str], int]:
    """The coverage as centre lines: the skeleton of the half coverage, each piece simplified within 0.5 px and
    stroked (round caps and joins) at the width the coverage round it gives (its sum over a disc of 7 px over the
    disc's width), pieces of like width (0.25 px) one path; the parts thicker than `THICK` px as outlines."""
    b = cov >= 0.5
    out, points = [], 0
    if not b.any():
        return out, 0
    dist = lb.inside_dist(b)
    n, lab = cv2.connectedComponents(b.astype(np.uint8), connectivity=8)
    thick_lab = np.zeros(n, bool)
    thick_lab[np.unique(lab[dist > THICK / 2])] = True
    thick_lab[0] = False
    thick = thick_lab[lab]
    if thick.any():
        p_, pts_ = single_paths(np.where(lb.grow(thick, 1), cov, 0), ink, unit, tol)
        out += p_
        points += pts_
    skel = thin(b & ~thick)
    width = cv2.filter2D(cov.astype(np.float32), -1, lb.disc(3).astype(np.float32)) / 7.0
    groups: dict[float, list[str]] = collections.defaultdict(list)
    for line in trace(skel):
        if len(line) < 2:
            continue
        p = np.array([(x + 0.5, y + 0.5) for y, x in line], np.float64)
        wv = np.array([width[y, x] for y, x in line], np.float64)
        idx = rdp(p, 0.5)
        points += len(idx)
        for a, c in zip(idx[:-1], idx[1:]):
            wq = round(float(np.clip(wv[a:c + 1].mean(), 0.3, THICK)) * 4) / 4
            u0, u1 = np.round(p[a] / unit).astype(int), np.round(p[c] / unit).astype(int)
            groups[wq].append(f"M{u0[0]} {u0[1]}L{u1[0]} {u1[1]}")
    for wq, segs in sorted(groups.items()):
        out.append(f'<path d="{"".join(segs)}" fill="none" stroke="{grey_hex(ink)}" stroke-width="{wq / unit:.1f}" '
                   f'stroke-linecap="round" stroke-linejoin="round"/>')
    return out, points


def c_scores(cov: np.ndarray, ink: float, ground: float, unit: float, tol: float, kind: str
             ) -> list[dict[str, Any]]:
    """C: each representation of the coverage *cov* (writer crop) drawn by the profile at each scale against the
    coverage scaled as the masters are: IoU of the halves, edge distance (px of that scale), the coverage's mean
    absolute difference where either covers a twentieth or more, as grey levels of the ink's contrast with the
    ground (``grey_err``: what an outline filled in one ink loses of the anti-aliased grey), points and bytes."""
    h, w = cov.shape
    bw, bh = w / unit, h / unit
    contrast = abs(ground - ink)
    rows = []
    fine = tol * TOL_FINE / lb.TOL
    layers: list[tuple[str, bytes, int, bool, float]] = []  # (rep, layer, points, coverage from grey, trace s)
    for rep, fn, t_ in (("single", single_paths, tol), ("single_fine", single_paths, fine), ("iso", iso_paths, tol),
                        ("iso_fine", iso_paths, fine), ("stroke", stroke_paths, tol)):
        body, points = fn(cov, ink, unit, t_)
        if body:
            layers.append((rep, svg_doc(bw, bh, [], body), points, False, float("nan")))
    # VTracer on the coverage as a grey picture (ink black on white, the rest transparent): its colour mode (the
    # grey levels stacked) and its binary mode (one level)
    keep = lb.grow(cov >= 0.02, 2)
    for rep, binary in (("vt_color", False), ("vt_binary", True)):
        got = vt_trace(255.0 * (1 - cov), keep, VT_SETTINGS["vt_default"], binary)
        if got and got["n_paths"] and got["accepted"]:
            layers.append((rep, vt_layer(got["paths"], bw, bh, unit), got["numbers"] // 2, True, got["seconds"]))
    layers.append(("raster", raster_cov_svg(cov, bw, bh), 0, False, float("nan")))
    refs = {s: np.clip(lb.resample(cov.astype(np.float32), s), 0, 1) for s in SCALES_C + EDGE_SCALES}
    for rep, svg, points, from_grey, secs in layers:
        for s in SCALES_C + EDGE_SCALES:
            hs, ws = int(round(h * s)), int(round(w * s))
            col, a = draw(svg, hs, ws)
            if from_grey:
                a = a * (1 - col / 255.0)
            ref = refs[s]
            row = {"kind": kind, "rep": rep, "scale": s, "points": points, "bytes": len(svg),
                   "bytes_z": lb.deflated(svg), "edge_w": edge_width(a, ref), "seconds": secs}
            if s in SCALES_C:
                ga, gb = a >= 0.5, ref >= 0.5
                union = int((ga | gb).sum())
                mean, p95 = lb.boundary_distance(ga, gb)
                near = (a >= 0.05) | (ref >= 0.05)
                err = float(np.abs(a - ref)[near].mean()) if near.any() else float("nan")
                row.update({"iou": float((ga & gb).sum()) / max(1, union), "bd_mean": mean, "bd_p95": p95,
                            "cov_err": err, "grey_err": err * contrast})
            rows.append(row)
    rows.append({"kind": kind, "rep": "page", "scale": 1.0, "edge_w": edge_width(cov)})  # (its own edges at 1.0)
    return rows


def raster_cov_svg(cov: np.ndarray, bw: float, bh: float) -> bytes:
    """The coverage as a raster layer: an embedded PNG (black, the coverage as its alpha), drawn by the profile as
    it draws any picture (area down, cubic up)."""
    import base64

    rgba = np.zeros(cov.shape + (4,), np.uint8)
    rgba[..., 3] = np.clip(np.round(cov * 255), 0, 255).astype(np.uint8)
    _ok, data = cv2.imencode(".png", rgba, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    href = "data:image/png;base64," + base64.b64encode(data.tobytes()).decode("ascii")
    return svg_doc(bw, bh, [], [f'<image width="{bw:.0f}" height="{bh:.0f}" preserveAspectRatio="none" '
                                f'href="{href}"/>'])


def edge_width(a: np.ndarray, ref: np.ndarray | None = None, most: int = 400) -> float:
    """The median 10-90 % rise of the coverage *a* across the edges of *ref* (the coverage it stands for, at the same
    size; *a* itself when None), px of *a*. The edges: pixels on the border of where *ref* is a half or more (each
    edge counted by its length, however soft; the crop's border left out), the direction its slope there (lightly
    blurred). Along it *a* is sampled every quarter pixel (bilinear) out to 12 px each way, from the edge down to
    where it stops falling and up to where it stops rising; the rise from 10 to 90 % of that span is the width
    (spans under 0.3 left out: *a* has no edge there). The same places for every representation, so their widths
    compare; a step drawn with a pixel's anti-aliasing measures 0.8 to 1.6 px."""
    a = a.astype(np.float32)
    r = a if ref is None else ref.astype(np.float32)
    h, w = r.shape
    contours, _ = cv2.findContours((r >= 0.5).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return float("nan")
    p = np.concatenate([c[:, 0, :] for c in contours])
    p = p[(p[:, 0] > 0) & (p[:, 0] < w - 1) & (p[:, 1] > 0) & (p[:, 1] < h - 1)]
    sm = cv2.GaussianBlur(r, (0, 0), 1.0)
    gx = cv2.Sobel(sm, cv2.CV_32F, 1, 0, ksize=3) / 8
    gy = cv2.Sobel(sm, cv2.CV_32F, 0, 1, ksize=3) / 8
    xs, ys = p[:, 0], p[:, 1]
    mag = np.hypot(gx[ys, xs], gy[ys, xs])
    ok = mag > 0.01
    xs, ys, mag = xs[ok], ys[ok], mag[ok]
    if not xs.size:
        return float("nan")
    if xs.size > most:
        pick = np.random.default_rng(xs.size).choice(xs.size, most, replace=False)
        xs, ys, mag = xs[pick], ys[pick], mag[pick]
    nx, ny = gx[ys, xs] / mag, gy[ys, xs] / mag
    t = np.arange(-12.0, 12.001, 0.25, dtype=np.float32)
    mx = (xs[:, None] + t[None, :] * nx[:, None]).astype(np.float32)
    my = (ys[:, None] + t[None, :] * ny[:, None]).astype(np.float32)
    prof = cv2.remap(a, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    c = len(t) // 2
    widths = []
    for q in prof:
        i = c
        while i > 0 and q[i - 1] <= q[i] + 1e-3:
            i -= 1
        j = c
        while j < len(q) - 1 and q[j + 1] >= q[j] - 1e-3:
            j += 1
        lo_v, hi_v = float(q[i]), float(q[j])
        if hi_v - lo_v < 0.3:
            continue
        l10, l90 = lo_v + 0.1 * (hi_v - lo_v), lo_v + 0.9 * (hi_v - lo_v)
        k = j
        while k > i and q[k] > l10:
            k -= 1
        t10 = t[k] + (l10 - q[k]) / max(float(q[k + 1] - q[k]), 1e-6) * 0.25
        k = i
        while k < j and q[k] < l90:
            k += 1
        t90 = t[k] - (q[k] - l90) / max(float(q[k] - q[k - 1]), 1e-6) * 0.25 if k > i else t[k]
        widths.append(t90 - t10)
    return float(np.median(widths)) if len(widths) >= 10 else float("nan")


# ------------------------------------------------------------------ VTracer, a ready-made tracer (optional)
VT_SETTINGS: dict[str, dict[str, Any]] = {  # (colour mode, stacked, spline; numbers to two decimals)
    "vt_default": {"filter_speckle": 4, "color_precision": 6, "layer_difference": 16, "corner_threshold": 60,
                   "splice_threshold": 45},
    "vt_fine": {"filter_speckle": 1, "color_precision": 8, "layer_difference": 6, "corner_threshold": 45,
                "splice_threshold": 30},
    "vt_coarse": {"filter_speckle": 8, "color_precision": 4, "layer_difference": 32, "corner_threshold": 90,
                  "splice_threshold": 60},
}
VT_KEY = (255, 0, 255)  # the colour of a transparent pixel handed to VTracer: never a grey of the patch
_VT: Any = None
PATH_RE = re.compile(r"<path [^>]*/>")
NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")


def vtracer_module() -> Any:
    """VTracer (a tracer of pictures into SVG paths, MIT licence, the `vtracer` package), imported when first
    needed; None when it is not installed - its candidates are then left out and the report says so. A measuring
    aid of this tool only: the program does not use it and the project does not depend on it."""
    global _VT
    if _VT is None:
        try:
            import vtracer  # noqa: PLC0415
            _VT = vtracer
        except ImportError:
            _VT = False
    return _VT or None


def vt_trace(grey: np.ndarray, keep: np.ndarray, settings: dict[str, Any], binary: bool = False
             ) -> dict[str, Any] | None:
    """*grey* (a crop) traced by VTracer where *keep*, the rest handed over transparent: the paths alone (pixel
    coordinates of the crop), what the profile does with VTracer's file as it wrote it (accepted or refused and
    why, what it drops), its counts against the profile's caps, its bytes and the time."""
    vt = vtracer_module()
    if vt is None:
        return None
    h, w = grey.shape
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., :3] = np.clip(np.round(grey), 0, 255).astype(np.uint8)[..., None]
    rgba[..., 3] = 255
    rgba[~keep] = (*VT_KEY, 0)
    px = list(map(tuple, rgba.reshape(-1, 4).tolist()))
    t0 = time.perf_counter()
    svg = vt.convert_pixels_to_svg(px, (w, h), colormode="binary" if binary else "color", hierarchical="stacked",
                                   mode="spline", path_precision=2, **settings)
    seconds = time.perf_counter() - t0
    out: dict[str, Any] = {"seconds": seconds, "bytes": len(svg), "bytes_z": lb.deflated(svg.encode("utf-8"))}
    paths = PATH_RE.findall(svg)
    out["paths"] = "".join(paths)
    out["n_paths"] = len(paths)
    out["numbers"] = sum(len(NUMBER_RE.findall(m.group(1))) for m in re.finditer(r' d="([^"]*)"', svg))
    try:
        layer = svglayer.check(svg.encode("utf-8"))
        out["accepted"], out["dropped"], out["refused"] = True, list(layer.dropped), ""
    except svglayer.Refused as e:
        out["accepted"], out["dropped"], out["refused"] = False, [], str(e)
    return out


def vt_layer(paths: str, bw: float, bh: float, unit: float, wrap: str = "", fill: str | None = None) -> bytes:
    """VTracer's paths (pixels of the writer's crop) as a layer of the file: the only rewrite is the placement, a
    group that scales the pixels to the layer's units (and, for a binary trace, the ink's grey as the fill)."""
    if fill is not None:
        paths = re.sub(r'fill="#[0-9A-Fa-f]{6}"', f'fill="{fill}"', paths)
    return svg_doc(bw, bh, [], [f'<g transform="scale({1 / unit:.6g})">{paths}</g>'], wrap)


# ------------------------------------------------------------------ the writer's side of a region
def gradient_stops(vals: np.ndarray, pts: np.ndarray, coef: np.ndarray, n: int = 6
                   ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """A multi-stop gradient along the plane's direction: (start, end) points (px) and the stops' offsets and
    values (the mean of *vals* in `n` bins of the projection)."""
    d = np.array([coef[1], coef[2]])
    d = d / max(float(np.linalg.norm(d)), 1e-9)
    t = pts @ d
    t0, t1 = float(t.min()), float(t.max())
    if t1 - t0 < 1:
        t1 = t0 + 1
    k = np.minimum(((t - t0) / (t1 - t0) * n).astype(int), n - 1)
    sums, cnt = np.bincount(k, vals, n), np.bincount(k, None, n)
    offs = (np.arange(n) + 0.5) / n
    ok = cnt > 0
    values = np.interp(offs, offs[ok], sums[ok] / cnt[ok])
    centre = pts.mean(axis=0)
    tc = float(centre @ d)
    return centre + (t0 - tc) * d, centre + (t1 - tc) * d, offs, values


def gradient_at(pts: np.ndarray, start: np.ndarray, end: np.ndarray, offs: np.ndarray, values: np.ndarray
                ) -> np.ndarray:
    d = end - start
    t = ((pts - start) @ d) / max(float(d @ d), 1e-9)
    return np.interp(t, offs, values)


def gradient_def(gid: str, start: np.ndarray, end: np.ndarray, offs: np.ndarray, values: np.ndarray,
                 unit: float, scale_units: float = 1.0) -> str:
    st = "".join(f'<stop offset="{o:.3f}" stop-color="{grey_hex(v)}"/>' for o, v in zip(offs, values))
    a, b = start / unit / scale_units, end / unit / scale_units
    return (f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{a[0]:.1f}" y1="{a[1]:.1f}" '
            f'x2="{b[0]:.1f}" y2="{b[1]:.1f}">{st}</linearGradient>')


def prepare(w: Any) -> dict[str, Any]:
    """What the writer stores for a region besides round 1's: the flat ground's colour from the far ring, the tile
    (lattice, tile, its held-out share), the gradient's stops and the two tiles of a graded tone, the lines in the
    grown erase as iso-levels and as centre lines; and the numbers of the causes A, D and E."""
    meta = w.meta
    H = meta["page_size"][1]
    unit = H / 10000.0
    g = lb.luma(w.before)
    dark_ground = meta["feats"].get("p50", 255) < 128
    pr: dict[str, Any] = {"unit": unit, "dark_ground": dark_ground}
    far = lb.grow(w.grown_mask, FAR_RING[1]) & ~lb.grow(w.grown_mask, FAR_RING[0])
    near = lb.grow(w.grown_mask, 6) & ~lb.grow(w.grown_mask, 2)
    pr["flat_far"] = float(np.median(g[far])) if far.any() else 255.0
    pr["flat_near"] = float(np.median(g[near])) if near.any() else 255.0
    ring = lb.tone_ground(w.mask, lb.TONE_BAND)
    ys, xs = np.nonzero(ring)
    vals = g[ys, xs].astype(np.float64)
    pts = np.stack([xs + 0.5, ys + 0.5], axis=1)
    info: dict[str, Any] = {"rid": meta["rid"], "cls": meta["cls"]}
    # A: the tile on the writer's ring
    t = lb.tone_fit(g, ring, *meta["page_size"]) if xs.size >= 300 else None
    pr["tile"] = None
    if t is not None and t.conf >= lb.TONE_CONF:
        m0 = tile_model(g, ring, t.v, t.c, area=True)
        info.update({"pitch": t.pitch, "conf": t.conf, "dot_r2": t.r2, "tile_r2_out": m0["r2_out"],
                     "tile_r2_in": m0["r2_in"], "dot_blur_r2": dot_blur_r2(g, ring, t, (0, 0)), "kept": m0["kept"]})
        if m0["r2_out"] >= TILE_SURE:
            pr["tile"] = m0
    # E: the ring's smooth part against its texture; the stops; a graded tone's two tiles
    if xs.size >= 50:
        pitch = t.pitch if t is not None else 2.0
        smooth = lb._norm_blur(g.astype(np.float32), ring.astype(np.float32), max(2.0, pitch))[ys, xs]
        coef = lb.plane_fit(smooth, pts[:, 0], pts[:, 1])
        plane_s = coef[0] + coef[1] * pts[:, 0] + coef[2] * pts[:, 1]
        start, end, offs, values = gradient_stops(smooth, pts, coef)
        coef_r = lb.plane_fit(vals, pts[:, 0], pts[:, 1])
        info.update({"e_plane_raw": float(np.abs(vals - (coef_r[0] + coef_r[1] * pts[:, 0]
                                                         + coef_r[2] * pts[:, 1])).mean()),
                     "e_plane_smooth": float(np.abs(smooth - plane_s).mean()),
                     "e_stops_smooth": float(np.abs(smooth - gradient_at(pts, start, end, offs, values)).mean()),
                     "e_texture": float(np.abs(vals - smooth).mean())})
        pr["grad"] = (start, end, offs, values)
        if t is not None and t.conf >= lb.TONE_CONF:
            proj = (pts - start) @ (end - start)
            half = proj >= np.median(proj)
            v2 = pr["tile"]["v"] if pr["tile"] is not None else t.v
            ok = pr["tile"]["keep"] if pr["tile"] is not None else np.ones(len(vals), bool)
            a_, b_ = ~half & ok, half & ok
            ta = tile_area_fit(vals[a_], xs[a_], ys[a_], v2, t.c)
            tb = tile_area_fit(vals[b_], xs[b_], ys[b_], v2, t.c)
            pa, pb = pts[~half].mean(axis=0), pts[half].mean(axis=0)
            pr["tile2"] = (v2, t.c, ta, tb, pa, pb)
    # C: the lines in the grown erase
    if w.grown_after is not None:
        cov, ink = lb.line_cov(w.grown_after, w.grown_mask, dark_ground)
        if pr["tile"] is not None and not dark_ground and (cov > 0).any():
            # on a tone, a dot that touches a line side-on joins it (round 1's coverage) and is traced as a hard
            # tooth beside the line; the line is only what the tile does not explain: the erase's darkness below
            # the tile's own prediction (a dot under the line is the tile's to draw)
            m0 = pr["tile"]
            yy, xx = np.nonzero(cov > 0)
            pred = np.full(cov.shape, 255.0, np.float32)
            pred[yy, xx] = tile_predict(m0["tile"], m0["v"], m0["c"], xx, yy)
            after_l = lb.luma(w.grown_after).astype(np.float32)
            cov = np.minimum(cov, np.clip((pred - after_l) / np.maximum(pred - ink, 20.0), 0, 1)).astype(np.float32)
            info["lines_on_tile"] = True
        pr["lines_cov"], pr["lines_ink"] = cov, ink
        tol = lb.TOL * H
        enough = (cov >= 0.35).sum() >= 15
        fine = TOL_FINE * H
        pr["lines_iso"] = iso_paths(cov, ink, unit, fine)[0] if enough else []
        pr["lines_fine"] = single_paths(cov, ink, unit, fine)[0] if enough else []
        pr["lines_single"] = single_paths(cov, ink, unit, tol)[0] if enough else []  # (round 1's)
    # VTracer: the writer's erase traced whole (its grey in the grown hole and 2 px round it), with each setting
    pr["vt"] = {}
    if w.grown_after is not None and vtracer_module() is not None:
        keep = lb.grow(w.grown_mask, 2)
        gl = lb.luma(w.grown_after)
        for name, settings in VT_SETTINGS.items():
            got = vt_trace(gl, keep, settings)
            if got is not None:
                pr["vt"][name] = got
                info[name] = {k: got[k] for k in ("seconds", "n_paths", "numbers", "bytes", "bytes_z", "accepted",
                                                  "refused", "dropped")}
    pr["dot"] = t if t is not None and t.conf >= lb.TONE_CONF else None
    pr["info"] = info
    return pr


def c_rows(w: Any, pr: dict[str, Any]) -> list[dict[str, Any]]:
    H = w.meta["page_size"][1]
    tol = lb.TOL * H
    rows = []
    cov = pr.get("lines_cov")
    if cov is not None and (cov >= 0.5).sum() >= 15:
        vals = lb.luma(w.grown_after)[w.grown_mask & (cov < 0.05)]
        ground = float(np.median(vals)) if vals.size else 255.0
        rows += c_scores(cov, pr["lines_ink"], ground, pr["unit"], tol, "lines")
    if w.letters is not None and (w.letters >= 0.5).sum() >= 15:
        g = lb.luma(w.before)
        ink = float(np.median(g[w.letters >= 0.9])) if (w.letters >= 0.9).any() else float(np.percentile(g, 2))
        ground = float(np.median(g[w.mask & (w.letters < 0.05)])) if (w.mask & (w.letters < 0.05)).any() else 255.0
        rows += c_scores(w.letters, ink, ground, pr["unit"], tol, "lettering")
    for r in rows:
        r["rid"], r["cls"] = w.meta["rid"], w.meta["cls"]
    return rows


def tone_patch(w: Any, pr: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, np.ndarray]]:
    """A square of `TONE_WIN` px of the region's screentone (the window of its crop nearest the hole with nine tenths
    or more of it outside the hole and what it encloses) traced by VTracer as it is, with each of `VT_SETTINGS`, and
    the writer's tile as a pattern beside it: each drawn by the profile at 0.5, 1 and 2 against the master's own view
    of the square (it resampled); paths, bytes deflated, time. Also the pictures at 0.5 and 2."""
    g = lb.luma(w.before).astype(np.float32)
    ground = lb.tone_ground(w.grown_mask, 2 * TONE_WIN).astype(np.float32)
    h, w_ = g.shape
    n = TONE_WIN
    if h < n or w_ < n or vtracer_module() is None or not w.grown_mask.any():
        return [], {}
    share = cv2.boxFilter(ground, -1, (n, n), anchor=(0, 0), normalize=True, borderType=cv2.BORDER_CONSTANT)
    valid = share[:h - n + 1, :w_ - n + 1]
    if valid.max() < 0.9:
        return [], {}
    my, mx = (float(v.mean()) for v in np.nonzero(w.grown_mask))
    yy, xx = np.mgrid[0:valid.shape[0], 0:valid.shape[1]]
    dist = np.hypot(yy + n / 2 - my, xx + n / 2 - mx)
    dist[valid < 0.9] = np.inf
    y0, x0 = np.unravel_index(int(np.argmin(dist)), dist.shape)
    patch = g[y0:y0 + n, x0:x0 + n]
    layers: dict[str, tuple[bytes, dict[str, Any]]] = {}
    for name, settings in VT_SETTINGS.items():
        got = vt_trace(patch, np.ones(patch.shape, bool), settings)
        if got and got["accepted"]:
            layers[name] = (svg_doc(n, n, [], [got["paths"]]), got)
    tile = pr.get("tile")
    if tile is not None:
        pdef = pattern_def("t", tile["tile"], tile["v"], tile["c"] - np.array([x0, y0], np.float64))
        svg = svg_doc(n, n, [pdef], [f'<rect width="{n}" height="{n}" fill="url(#t)"/>'])
        layers["tile"] = (svg, {"n_paths": 1, "bytes_z": lb.deflated(svg), "seconds": float("nan")})
    rows, pics = [], {}
    for s in SCALES_C:
        ref = lb.resample(patch, s)
        if s != 1.0:
            pics[f"master|{s}"] = ref
        for name, (svg, got) in layers.items():
            col, a = draw(svg, ref.shape[0], ref.shape[1])
            col = col * a + 255.0 * (1 - a)
            if s != 1.0:
                pics[f"{name}|{s}"] = col
            rows.append({"rid": w.meta["rid"], "cls": w.meta["cls"], "rep": name, "scale": s,
                         "mae": float(np.abs(col - ref).mean()), "contrast": float(col.std() / max(ref.std(), 1e-6)),
                         "paths": got["n_paths"], "bytes_z": got["bytes_z"], "seconds": got["seconds"]})
    return rows, pics


# ------------------------------------------------------------------ the reader's side on a master
def tile_predict(tile: np.ndarray, v: np.ndarray, c: np.ndarray, xs: np.ndarray, ys: np.ndarray,
                 ss: int = AREA_SS) -> np.ndarray:
    """The tile drawn on the pixels (*xs*, *ys*) as the renderer draws it: the mean over ss x ss points of each."""
    pts = lb._samples(xs, ys, ss)
    return tile_at(tile, uv_of(pts, v, c)).reshape(len(xs), ss * ss).mean(axis=1)


def wrap_blur(tile: np.ndarray, sigma: float) -> np.ndarray:
    if sigma <= 0:
        return tile
    p = tile.shape[0] // 2
    return cv2.GaussianBlur(np.pad(tile, p, mode="wrap"), (0, 0), sigma)[p:-p, p:-p]


SOFTEN = (0.0, 0.4, 0.8, 1.2)  # reader px: the blurs the reader tries on the stored tile to meet its page's sharpness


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


def edge_levels(img: np.ndarray, mask: np.ndarray) -> float:
    """The seam in grey levels: the mean absolute difference of neighbouring pixels across the mask's edge less that
    of neighbouring pixels in the ground 4-10 px outside it (the `step` of round 1 is the ratio of the two, which a
    flat ground with no texture at all - a black of 1 level of noise - makes large for a difference of 2 levels)."""
    ref = (~mask) & (lb.outside_dist(mask) >= 4) & (lb.outside_dist(mask) <= 10)
    across = np.concatenate([np.abs(img[:, 1:] - img[:, :-1])[mask[:, 1:] != mask[:, :-1]],
                             np.abs(img[1:] - img[:-1])[mask[1:] != mask[:-1]]])
    pairs = np.concatenate([np.abs(img[:, 1:] - img[:, :-1])[ref[:, 1:] & ref[:, :-1]],
                            np.abs(img[1:] - img[:-1])[ref[1:] & ref[:-1]]])
    if not across.size:
        return float("nan")
    return float(across.mean()) - (float(pairs.mean()) if pairs.size else 0.0)


def region_on_master(w: Any, pr: dict[str, Any], m: lb.Master, master: np.ndarray, ml: np.ndarray, eraser: Any,
                     keep: bool, true_m: np.ndarray | None = None
                     ) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, np.ndarray]]:
    """Every candidate of region *w* on master *m* (its RGB *master* and grey *ml*), raster and vector alike, placed
    by the reader's registration where it is trusted and used (rows `place` = "reg") and by the page box alone ("box";
    the same rows where the registration was not used), each vector written as an SVG layer and drawn by the profile,
    scored against the reader's own erase (round 1's numbers) and, for a planted region, against the page as it was
    before the lettering was planted (*true_m*, the same master of it): the truth under the hole."""
    meta = w.meta
    cls = meta["cls"]
    x0, y0, x1, y1 = meta["box"]
    s = m.scale
    unit = pr["unit"]
    mx0, my0, mx1, my1 = (int(round(v * s)) for v in (x0, y0, x1, y1))
    hh, ww = my1 - my0, mx1 - mx0
    base_l = lb.luma(master[my0:my1, mx0:mx1])
    bw, bh = (x1 - x0) / unit, (y1 - y0) / unit
    t_cov = np.clip(lb.place(w.mask.astype(np.float32), m), 0, 1)
    g_cov = np.clip(lb.place(w.grown_mask.astype(np.float32), m), 0, 1)
    g_m = g_cov > lb.TOUCHED
    mt = true_matrix(m, master.shape, mx0, my0)

    def at_true(arr: np.ndarray) -> np.ndarray:
        return warp(lb.resample(arr.astype(np.float32), s), mt)

    g_true = at_true(w.grown_mask) > lb.TOUCHED
    letters = np.clip(at_true(w.removed), 0, 1)
    hole = np.zeros(master.shape[:2], bool)
    hole[my0:my1, mx0:mx1] = g_true
    ideal_rgb, _used = lb.ideal_fill(master, hole, meta["engine"], eraser)
    ideal_l = lb.luma(ideal_rgb[my0:my1, mx0:mx1].astype(np.float32))
    # B: the reader's registration, and how far it lands from where the content lies
    raw = register(ml, t_cov, mx0, my0, bool(meta.get("dark")), s)
    own = pr.get("own_reg") or {"dx": 0.0, "dy": 0.0, "k": 1.0, "sure": 1.0}
    reg = corrected(raw, own, s)
    mr = reg_matrix(reg, (hh, ww))
    m_raw = reg_matrix(raw, (hh, ww))
    trusted_raw = raw["ratio"] >= REG_RATIO and raw["ncc"] >= REG_NCC
    trusted = trusted_raw and bool(own["sure"])
    ys_, xs_ = np.nonzero(t_cov > 0.5)
    pts = np.stack([xs_ + 0.5, ys_ + 0.5], axis=1).astype(np.float64)
    ident = np.array([[1, 0, 0], [0, 1, 0]], np.float64)
    d_reg = np.linalg.norm(apply(mr, pts) - apply(mt, pts), axis=1) if len(pts) else np.zeros(1)
    d_raw = np.linalg.norm(apply(m_raw, pts) - apply(mt, pts), axis=1) if len(pts) else np.zeros(1)
    d_box = np.linalg.norm(apply(ident, pts) - apply(mt, pts), axis=1) if len(pts) else np.zeros(1)
    move = float(np.linalg.norm(apply(mr, pts) - pts, axis=1).mean()) if len(pts) else 0.0
    move_raw = float(np.linalg.norm(apply(m_raw, pts) - pts, axis=1).mean()) if len(pts) else 0.0
    use = mr if trusted and move > REG_MOVE * max(1.0, s) else ident
    regrow = {"rid": meta["rid"], "cls": cls, "master": m.name, "ncc": raw["ncc"], "ratio": raw["ratio"],
              "edge": bool(raw.get("edge")), "scale_end": bool(raw.get("scale_end")),
              "ncc_box": raw.get("ncc_box", 0.0), "own_sure": bool(own["sure"]), "trusted": trusted,
              "used": use is mr, "move": move, "res_mean": float(d_reg.mean()), "res_max": float(d_reg.max()),
              "box_mean": float(d_box.mean()), "s": s,
              # (the reader's own result without the writer's bias and its trust: round 2's first try)
              "trusted_raw": trusted_raw, "res_raw": float(d_raw.mean()),
              "used_raw": bool(trusted_raw and move_raw > REG_MOVE * max(1.0, s))}
    # round 1's raster (the grown patch, the gain fit against the master round the box's placement), made once
    a_w = np.where(w.mask, 1.0, np.clip((lb.inside_dist(w.grown_mask) - 0.5) / lb.GROW_RAMP, 0, 1)).astype(np.float32)
    prem = lb.place(lb.luma(w.grown_after) * a_w, m)
    alpha = np.clip(lb.place(a_w, m), 0, 1)
    colour = np.where(alpha > 1e-3, prem / np.maximum(alpha, 1e-3), base_l)
    colour = lb.gain_fit(np.repeat(colour[..., None], 3, axis=2), base_l, t_cov > lb.TOUCHED, s, w.grown_q)
    colour = lb.luma(colour)
    raster_bytes = lb.raster_svg(w.grown_after, a_w, tuple(meta["box"]))[1]
    lines_body = pr.get("lines_fine") or []  # (the lines in the grown erase, drawn over any ground)

    def build(mat: np.ndarray) -> tuple[dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]], dict[str, int],
                                        dict[str, Any]]:
        """Every candidate, raster and vector alike, placed by *mat*: the reader's registration, or the page box
        alone (`ident`). What the reader measures round a region (the ring's colour, the tone's phase, the
        gradient's levels) it measures round the region as placed."""
        g_reg = warp(g_cov, mat) > lb.TOUCHED
        wrap = svg_wrap(mat, s, unit)
        reps: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}  # rep: (grey, alpha, its mask)
        sizes: dict[str, int] = {}  # rep: the layer's bytes, deflated (without the placement's group)
        extra: dict[str, Any] = {}

        def lay(name: str, svg: bytes, clip_cov: np.ndarray, placed: bool = False) -> None:
            col, a = draw(svg, hh, ww, clip_cov if placed else warp(clip_cov, mat))
            reps[name] = (base_l * (1 - a) + col * a, a, a > lb.TOUCHED)
            sizes[name] = lb.deflated(svg.replace(f'<g transform="{wrap}">'.encode("ascii"), b"")) if wrap else \
                lb.deflated(svg)

        # round 1's best: the grown raster with the gain fit, the grown vector
        alpha_r = np.clip(warp(alpha, mat), 0, 1)
        colour_r = warp(colour, mat)
        reps["raster_g3_gain"] = (base_l * (1 - alpha_r) + colour_r * alpha_r, alpha_r, g_reg)
        sizes["raster_g3_gain"] = raster_bytes
        ring1 = lb.grow(g_reg, max(2, int(round(6 * s)))) & ~lb.grow(g_reg, max(1, int(round(2 * s))))
        near_c = float(np.median(base_l[ring1])) if ring1.any() else 255.0

        def flat_svg(colour_: float, lines: list[str]) -> bytes:
            return svg_doc(bw, bh, [], [f'<rect width="{bw:.0f}" height="{bh:.0f}" fill="{grey_hex(colour_)}"/>']
                           + lines, wrap)

        if cls in ("flat_white", "flat_black", "lines"):  # (round 1's lines: one level, filled with the ink)
            lay("vector_g3", flat_svg(near_c, (pr.get("lines_single") or []) if cls == "lines" else []), g_cov)
        # D: the ring farther out and the hole grown over the halo the master shows
        farb = lb.grow(g_reg, max(3, int(round(FAR_RING[1] * s)))) & ~lb.grow(g_reg, max(2, int(round(FAR_RING[0]
                                                                                                    * s))))
        far_c = float(np.median(base_l[farb])) if farb.any() else near_c
        halo = g_reg.copy()
        grown_by = 0
        for _ in range(int(math.ceil(HALO_MAX * s))):
            band = lb.grow(halo, 1) & ~halo
            if not band.any() or float(np.median(np.abs(base_l[band] - far_c))) <= HALO_DEV:
                break
            halo |= band
            grown_by += 1
        true_ring = lb.grow(g_true, max(4, int(round(20 * s)))) & ~lb.grow(g_true, max(3, int(round(12 * s))))
        truth_c = float(np.median(base_l[true_ring])) if true_ring.any() else far_c
        extra.update({"near_err": near_c - truth_c, "far_err": far_c - truth_c, "halo_px": grown_by / max(s, 1e-6)})
        if cls in ("flat_white", "flat_black"):
            lay("flat_far", flat_svg(far_c, []), g_cov)
            lay("flat_halo", flat_svg(near_c, []), halo.astype(np.float32), placed=True)
            lay("flat2", flat_svg(far_c, []), halo.astype(np.float32), placed=True)
        if cls == "lines":
            lay("lines_fine", flat_svg(far_c, lines_body), g_cov)
            lay("lines_iso", flat_svg(far_c, pr.get("lines_iso") or []), g_cov)
            # C H2: the writer's erase against the reader's own, and the candidate against the writer's erase
            wr_t = warp(lb.resample(lb.luma(w.grown_after), s), mt)
            if g_true.any():
                extra["h2_writer_vs_reader"] = float(np.abs(wr_t - ideal_l)[g_true].mean())
                extra["h2_cand_vs_writer"] = float(np.abs(reps["lines_fine"][0] - wr_t)[g_true].mean())
        # A: the tile, stored, refitted, rebuilt
        tile = pr.get("tile")
        refit_got = None
        k = mat[0, 0]
        inv_m = cv2.invertAffineTransform(mat.astype(np.float64))
        tring = lb.tone_ground(g_reg, max(3, int(round(lb.TONE_BAND * s))))
        if tile is not None and cls in ("tone", "gradient", "busy"):
            # (the lattice is scaled by the master's size alone: a registration's scale is a guess good to half a
            # per cent, and half a per cent over the layer's box is a dot's width; the reader's refit finds the rest)
            v_s, c_s = tile["v"] * s, tile["c"] * s  # (placed crop coordinates)
            v_t, c_t = v_s, apply(mat, c_s[None])[0]

            def tile_svg(tl: np.ndarray, vt: np.ndarray, ct: np.ndarray, gain: float, off: float) -> bytes:
                pre_c = apply(inv_m, ct[None])[0]
                pre_v = vt / k
                body = ['<rect width="%.0f" height="%.0f" fill="url(#t)"/>' % (bw, bh)] + lines_body
                return svg_doc(bw, bh, [pattern_def("t", gain * tl + off, pre_v / (s * unit), pre_c / (s * unit))],
                               body, wrap)

            lay("tile_stored", tile_svg(tile["tile"], v_t, c_t, 1.0, 0.0), g_cov)
            tf, vf, cf, gain, off, soft, r2f = tile_refit(tile["tile"], v_t, c_t, base_l, tring)
            lay("tile_refit", tile_svg(tf, vf, cf, gain, off), g_cov)
            refit_got = (vf, cf, gain, off, soft)
            true_c = apply(mt, c_s[None])[0]

            def phase_err(vv: np.ndarray, cc: np.ndarray) -> float:
                d = (cc - true_c) @ np.linalg.inv(vv)
                return float(np.hypot(*(d - np.round(d))))

            extra.update({"tile_refit_r2": r2f, "phase_err": phase_err(vf, cf),
                          "phase_err_stored": phase_err(v_t, c_t), "soften": soft, "gain": gain})
            own = lb.tone_fit(base_l, tring, ww, hh) if tring.sum() >= 300 else None
            rebuilt = False
            if own is not None and own.conf >= lb.TONE_CONF:
                mo = tile_model(base_l, tring, own.v, own.c, area=True)
                extra["own_r2_out"] = mo["r2_out"]
                if mo["r2_out"] >= TILE_SURE:
                    lay("tile_rebuilt", tile_svg(mo["tile"], mo["v"], mo["c"], 1.0, 0.0), g_cov)
                    rebuilt = True
            if not rebuilt:
                reps["tile_rebuilt"], sizes["tile_rebuilt"] = reps["tile_refit"], sizes["tile_refit"]
            extra["rebuilt"] = rebuilt
        # A: round 1's round dots (the phase and levels fitted again by the reader), drawn by the profile
        dot = pr.get("dot")
        if dot is not None and cls in ("tone", "gradient"):
            t_t = lb.Tone(dot.v * s, apply(mat, (dot.c * s)[None])[0], dot.r * s, dot.light, dot.ink, dot.paper)
            t_f = lb.tone_refit(base_l, tring, (0.0, 0.0), t_t) if tring.sum() >= 50 else t_t
            pre_v, pre_c = t_f.v / k / (s * unit), apply(inv_m, t_f.c[None])[0] / (s * unit)
            r_rel = t_f.r / max(float(np.linalg.norm(t_f.v[0])), 1e-6)
            dot_c, ground_c = (t_f.paper, t_f.ink) if t_f.light else (t_f.ink, t_f.paper)
            circles = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r_rel:.4f}"/>' for cx in (0, 1) for cy in (0, 1))
            (a_, b_), (c_, d_) = pre_v
            pat = (f'<pattern id="d" patternUnits="userSpaceOnUse" width="1" height="1" patternTransform="matrix('
                   f'{a_:.4f} {b_:.4f} {c_:.4f} {d_:.4f} {pre_c[0]:.3f} {pre_c[1]:.3f})"><rect width="1" height="1" '
                   f'fill="{grey_hex(ground_c)}"/><g fill="{grey_hex(dot_c)}">{circles}</g></pattern>')
            lay("dot_refit", svg_doc(bw, bh, [pat], [f'<rect width="{bw:.0f}" height="{bh:.0f}" fill="url(#d)"/>']
                                     + lines_body, wrap), g_cov)
        # E: the gradient's stops; the graded tone's two tiles; busy drawing as stops and lines
        grad = pr.get("grad")
        if grad is not None and cls in ("gradient", "busy", "tone"):
            start, end, offs, values = grad
            st, en = apply(mat, (start * s)[None])[0], apply(mat, (end * s)[None])[0]
            ys2, xs2 = np.nonzero(tring)
            if xs2.size >= 50:
                sm = lb._norm_blur(base_l, tring.astype(np.float32), 2.0)[ys2, xs2]
                pred = gradient_at(np.stack([xs2 + 0.5, ys2 + 0.5], axis=1), st, en, offs, values)
                a_ = np.stack([pred, np.ones_like(pred)], axis=1)
                sol, *_ = np.linalg.lstsq(a_, sm, rcond=None)
                vals2 = np.clip(sol[0] * values + sol[1], 0, 255)
            else:
                vals2 = values
            gdef = gradient_def("g", start, end, offs, vals2, unit)
            body = [f'<rect width="{bw:.0f}" height="{bh:.0f}" fill="url(#g)"/>']
            lay("grad_stops", svg_doc(bw, bh, [gdef], body + lines_body, wrap), g_cov)
            if cls == "busy":
                reps["busy_vec"], sizes["busy_vec"] = reps["grad_stops"], sizes["grad_stops"]
            t2 = pr.get("tile2")
            if t2 is not None:
                v2, c2, ta, tb, pa, pb = t2
                lg = (f'<linearGradient id="m" gradientUnits="userSpaceOnUse" x1="{pa[0] / unit:.1f}" '
                      f'y1="{pa[1] / unit:.1f}" x2="{pb[0] / unit:.1f}" y2="{pb[1] / unit:.1f}">'
                      '<stop offset="0" stop-color="#000000"/><stop offset="1" stop-color="#ffffff"/></linearGradient>')
                mk = (f'<mask id="k" maskUnits="userSpaceOnUse" x="0" y="0" width="{bw:.0f}" height="{bh:.0f}">'
                      f'<rect width="{bw:.0f}" height="{bh:.0f}" fill="url(#m)"/></mask>')
                if refit_got is not None:  # (the reader's refit of the one tile moves and softens both)
                    vf, cf, gain, off, soft = refit_got
                    pre_v = vf / k / (s * unit)
                    pre_c = apply(inv_m, cf[None])[0] / (s * unit)
                    sig = soft * ta.shape[0] / max(float(np.linalg.norm(vf[0])), 1e-6)
                    ta, tb = gain * wrap_blur(ta, sig) + off, gain * wrap_blur(tb, sig) + off
                else:
                    pre_v, pre_c = v2 / unit, c2 / unit
                defs = [pattern_def("a", ta, pre_v, pre_c), pattern_def("b", tb, pre_v, pre_c), lg, mk]
                body2 = [f'<rect width="{bw:.0f}" height="{bh:.0f}" fill="url(#a)"/>',
                         f'<rect width="{bw:.0f}" height="{bh:.0f}" fill="url(#b)" mask="url(#k)"/>'] + lines_body
                lay("grad_tile2", svg_doc(bw, bh, defs, body2, wrap), g_cov)
        # VTracer: the writer's erase traced whole, its paths as they are in a group that places them
        for name in VT_SETTINGS:
            got = pr.get("vt", {}).get(name)
            if got and got["accepted"] and got["n_paths"]:
                lay(name, vt_layer(got["paths"], bw, bh, unit, wrap), g_cov)
        return reps, sizes, extra

    # the scores
    ring_out = lb.grow(g_true, max(3, int(round(6 * s)))) & ~g_true
    ring_mean = float(base_l[ring_out].mean()) if ring_out.any() else float("nan")
    true_l = lb.luma(true_m[my0:my1, mx0:mx1]) if true_m is not None else None
    band_t = g_true & (lb.inside_dist(g_true) <= max(2, int(round(6 * s))))
    lp = max(1.0, 1.5 * s)

    def truth_scores(cl: np.ndarray) -> dict[str, float]:
        if true_l is None or g_true.sum() < 10:
            return {}
        d = cl - true_l
        dl = cv2.GaussianBlur(cl, (0, 0), lp) - cv2.GaussianBlur(true_l, (0, 0), lp)
        return {"true_mae": float(np.abs(d[g_true]).mean()), "true_ring": float(np.abs(d[band_t]).mean()),
                "true_lp": float(np.abs(dl[g_true]).mean()), "true_bias": float(d[g_true].mean())}

    def score(reps: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]], sizes: dict[str, int], place: str
              ) -> list[dict[str, Any]]:
        out = []
        for name, (cl, a, msk) in reps.items():
            row = {"rid": meta["rid"], "cls": cls, "series": meta["series"], "master": m.name, "rep": name,
                   "place": place, "planted": bool(meta.get("planted")), "bytes_z": sizes.get(name, 0)}
            if msk.sum() >= 10:
                row.update(lb.seam_scores(cl, ideal_l, msk))
                row["mean_vs_ring"] = float(cl[msk].mean()) - ring_mean
                row["edge_abs"] = edge_levels(cl, msk)
            if letters.sum() > 1:
                row["left"] = 0.0 if name == "ideal" else float((letters * (1 - np.clip(a, 0, 1))).sum()
                                                                / letters.sum())
            row.update(truth_scores(cl))
            out.append(row)
        return out

    reps, sizes, extra = build(use)
    rows = score(reps | {"ideal": (ideal_l, g_true.astype(np.float32), g_true)}, sizes, "reg")
    rows[-1]["place"] = "both"  # (the reader's own erase: no placement)
    if use is ident:  # (the registration was not used: the box's placement is the same)
        reps_b = reps
        rows += [dict(r, place="box") for r in rows if r["rep"] != "ideal"]
    else:
        reps_b, sizes_b, _extra = build(ident)
        rows += score(reps_b, sizes_b, "box")
    tiles = {}
    if keep:
        tiles = ({name: v[0] for name, v in reps.items()} | {f"{name}@box": v[0] for name, v in reps_b.items()}
                 | {"original": base_l, "ideal": ideal_l})
        if true_l is not None:
            tiles["truth"] = true_l
    regrow.update(extra)
    return rows, regrow, tiles


# ------------------------------------------------------------------ the steps
R1_BEST = {"flat_white": "vector_g3", "flat_black": "vector_g3", "lines": "raster_g3_gain", "tone": "raster_g3_gain",
           "gradient": "raster_g3_gain", "busy": "raster_g3_gain"}
R2_SHOWN = {"flat_white": ("flat2", "flat_far"), "flat_black": ("flat2", "flat_far"),
            "lines": ("lines_fine", "lines_iso"), "tone": ("tile_refit", "tile_rebuilt"),
            "gradient": ("grad_tile2", "tile_refit"), "busy": ("raster_g3_gain", "busy_vec")}
SHEET_VT = "vt_default"  # VTracer's column on the sheets


def sheet_regions(work: Path) -> list[tuple[str, str]]:
    """Round 1's two regions a class on its sheets (the median and the largest seam step of the tight raster at
    x0.5)."""
    data = json.loads((work / "measure.json").read_text(encoding="utf-8"))
    out = []
    for cls in lb.CLASSES:
        cand = sorted((r["step"], r["rid"]) for r in data["rows"] if r["cls"] == cls and r["master"] == "x0.5"
                      and r["rep"] == "raster_f1" and np.isfinite(r.get("step", np.nan)))
        if cand:
            typical = cand[len(cand) // 2][1]
            hard = cand[-1][1] if cand[-1][1] != typical else cand[0][1]
            out += [(typical, "typical"), (hard, "hard")]
    return out


def measure(work: Path, root: Path, out: Path, names: tuple[str, ...], only: tuple[str, ...] = ()) -> None:
    """A-E on round 1's chosen regions (or *only* these) on every master; the composites of the sheets' regions."""
    index = json.loads((work / "regions.json").read_text(encoding="utf-8"))
    pages = openmantra.load(root)
    eraser = lb.make_eraser()
    picked = set(only) or {r["rid"] for r in lb.chosen(index, lb.PER_CLASS)}
    shown = dict(sheet_regions(work))
    (out / "tiles").mkdir(parents=True, exist_ok=True)
    rows, regs, crows, infos, tone_vt = [], [], [], [], []
    tone_pics: dict[str, dict[str, np.ndarray]] = {}
    vt = vtracer_module()
    vt_version = ""
    if vt is not None:
        try:
            import importlib.metadata  # noqa: PLC0415

            vt_version = importlib.metadata.version("vtracer")
        except Exception:  # noqa: BLE001  (a folder on the path without its metadata)
            vt_version = ""
    print("VTracer " + (f"{vt_version} found: its candidates are measured" if vt is not None else
                        "is not installed (the `vtracer` package): its candidates are left out"), flush=True)
    t0 = time.monotonic()
    by_page: dict[tuple[int, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for r in index:
        by_page[(r["page"], r["rid"] if r.get("planted") else "")].append(r)
    for _key, metas in sorted(by_page.items()):
        need = [r for r in metas if r["rid"] in picked]
        if not need:
            continue
        page = lb.page_of(metas[0], pages, work)
        masters = {n: make_master2(page, BY_NAME2[n]) for n in names}
        greys = {n: lb.luma(mm) for n, mm in masters.items()}
        truths = {}
        if metas[0].get("planted"):  # (the page as it was: the truth under the planted lettering)
            plain = lb.page_rgb(pages[metas[0]["page"]])
            truths = {n: make_master2(plain, BY_NAME2[n]) for n in names}
        for meta in need:
            w = lb.writer_of(meta, work)
            facts = lb.grown_erase(w, page, eraser)
            pr = prepare(w)
            pr["own_reg"] = self_register(lb.luma(page.astype(np.float32)), w.mask, tuple(meta["box"]),
                                          bool(meta.get("dark")))
            pr["info"].update({f"own_{k}": v for k, v in pr["own_reg"].items()})
            crows += c_rows(w, pr)
            infos.append(pr["info"] | facts)
            if meta["cls"] in ("tone", "gradient"):
                got_rows, pics = tone_patch(w, pr)
                tone_vt += got_rows
                if pics:
                    tone_pics[meta["rid"]] = pics
            keep_tiles: dict[str, Any] = {}
            for n in names:
                got, rg, tl = region_on_master(w, pr, BY_NAME2[n], masters[n], greys[n], eraser,
                                               meta["rid"] in shown and n in SHEET_MASTERS2, truths.get(n))
                rows += got
                regs.append(rg)
                for k, v in tl.items():
                    keep_tiles[f"{n}|{k}"] = v.astype(np.float32)
            if keep_tiles:
                np.savez_compressed(out / "tiles" / f"{meta['rid']}.npz", **keep_tiles,
                                    centre=np.array(lb.sheet_centre(w)))
            print(f"  {meta['rid']} {meta['cls']:10} {time.monotonic() - t0:.0f} s", flush=True)
    (out / "measure2.json").write_text(json.dumps({"rows": rows, "reg": regs, "c": crows, "info": infos,
                                                   "shown": shown, "tone_vt": tone_vt, "vt_present": vt is not None,
                                                   "vt_version": vt_version},
                                                  default=float), encoding="utf-8")
    if tone_pics:
        tone_sheet(tone_pics, out / "vtracer-tone.png")
    print(f"measure: {len(rows)} rows, {len(regs)} registrations, {len(crows)} C rows, {time.monotonic() - t0:.0f} s")


def tone_sheet(pics: dict[str, dict[str, np.ndarray]], path: Path) -> None:
    """VTracer on a square of screentone, as it is: per region the master's view of the square at 0.5 and 2.0
    beside VTracer's settings and the writer's tile, each drawn by the profile; 192 px a cell, nearest-neighbour."""
    cell, gap, left, top = 192, 6, 150, 40
    cols = [(s, rep) for s in (0.5, 2.0) for rep in ("master", *VT_SETTINGS, "tile")]
    rids = list(pics)
    sheet = np.full((top + len(rids) * (cell + gap), left + len(cols) * (cell + gap)), 255, np.uint8)
    for j, (s, rep) in enumerate(cols):
        cv2.putText(sheet, f"x{s} {rep}", (left + j * (cell + gap), 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, 0, 1,
                    cv2.LINE_AA)
    for i, rid in enumerate(rids):
        y = top + i * (cell + gap)
        cv2.putText(sheet, rid, (6, y + cell // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.45, 0, 1, cv2.LINE_AA)
        for j, (s, rep) in enumerate(cols):
            pic = pics[rid].get(f"{rep}|{s}")
            if pic is None:
                continue
            big = cv2.resize(np.clip(pic, 0, 255).astype(np.uint8), (cell, cell), interpolation=cv2.INTER_NEAREST)
            x = left + j * (cell + gap)
            sheet[y:y + cell, x:x + cell] = big
    cv2.imwrite(str(path), sheet)


def sheets(work: Path, out: Path) -> None:
    """For each region of round 1's sheets: rows x0.5, x1.0, x2.0 and misreg1%; columns the page before planting
    (planted regions) or the master with its lettering, the reader's own erase, round 1's best placed by the box
    (as round 1 placed it), round 2's candidate and its alternative and VTracer's trace of the erase, both placed
    by the reader's registration; the same square of the page, nearest-neighbour."""
    data = json.loads((out / "measure2.json").read_text(encoding="utf-8"))
    index = {r["rid"]: r for r in json.loads((work / "regions.json").read_text(encoding="utf-8"))}
    side, gap, left, top = lb.TILE + 8, 6, 80, 58
    for rid, why in data["shown"].items():
        path = out / "tiles" / f"{rid}.npz"
        if not path.exists():
            continue
        z = np.load(path)
        cls = index[rid]["cls"]
        first = ("truth", "truth (before planting)") if "x1.0|truth" in z.files else ("original", "the master")
        cols = [first, ("ideal", "reader's own erase"), (f"{R1_BEST[cls]}@box", f"round 1: {R1_BEST[cls]} (box)"),
                (R2_SHOWN[cls][0], f"round 2: {R2_SHOWN[cls][0]}"), (R2_SHOWN[cls][1], f"round 2: {R2_SHOWN[cls][1]}"),
                (SHEET_VT, f"VTracer: {SHEET_VT}")]
        width = left + len(cols) * (side + gap)
        height = top + len(SHEET_MASTERS2) * (side + 34)
        img = np.full((height, width, 3), 255, np.uint8)
        lb._label(img, f"{rid} - {lb.CLASS_TEXT[cls]} ({why}), round 1 against round 2", 8, 22, 0.6)
        cx, cy = (int(v) for v in z["centre"])
        for ci, (_k, label) in enumerate(cols):
            lb._label(img, label, left + ci * (side + gap), 46, 0.42)
        for ri, mname in enumerate(SHEET_MASTERS2):
            s = BY_NAME2[mname].scale
            half = max(4, int(round(lb.SHEET_SIDE * s / 2)))
            y = top + ri * (side + 34)
            lb._label(img, mname, 6, y + side // 2, 0.5)
            mag = max(1, int(math.ceil(lb.TILE / (2 * half))))
            for ci, (key, _label) in enumerate(cols):
                x = left + ci * (side + gap)
                name = f"{mname}|{key}"
                if name not in z.files:
                    cv2.rectangle(img, (x, y), (x + side - 8, y + side - 8), (200, 200, 200), 1)
                    lb._label(img, "n/a", x + 10, y + side // 2, 0.5)
                    continue
                a = z[name]
                xc, yc = int(round(cx * s)), int(round(cy * s))
                crop = a[max(0, yc - half):yc + half, max(0, xc - half):xc + half]
                big = cv2.resize(np.clip(crop, 0, 255).astype(np.uint8), None, fx=mag, fy=mag,
                                 interpolation=cv2.INTER_NEAREST)[:side - 8, :side - 8]
                img[y:y + big.shape[0], x:x + big.shape[1]] = big[..., None]
            lb._label(img, f"{2 * half} px of the master each side, x{mag}", left, y + side + 14, 0.4)
        cv2.imwrite(str(out / f"{cls}-{why}-{rid}.png"), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
        print(f"  sheet {cls} {why} {rid}", flush=True)


# ------------------------------------------------------------------ the resolution check (drawn, no sample page)
def _drawn_tone(scale: float, pitch: float, angle: float, side: int = 96) -> np.ndarray:
    """A printed dot tone (round dots, 35 % of the pitch in radius, ink 30 on paper 230) as a page of *side* px at
    1.0 would show it at *scale*: each pixel the share of its area the dots cover (8 x 8 points)."""
    n = int(round(side * scale))
    v = pitch * scale * np.array([[math.cos(angle), math.sin(angle)], [-math.sin(angle), math.cos(angle)]])
    inv = np.linalg.inv(v)
    yy, xx = np.mgrid[0:n, 0:n]
    acc = np.zeros((n, n))
    for oy in (np.arange(8) + 0.5) / 8:
        for ox in (np.arange(8) + 0.5) / 8:
            p = np.stack([xx + ox, yy + oy], axis=-1).reshape(-1, 2)
            f = p @ inv
            f = f - np.round(f)
            acc += (np.linalg.norm(f @ v, axis=1) < 0.35 * pitch * scale).reshape(n, n)
    return 230.0 - 200.0 * acc / 64.0


def _drawn_line(scale: float, width: float, side: int = 96) -> np.ndarray:
    """An anti-aliased stroke of *width* px (a curve across the square) at *scale*: its coverage, 8 x 8 points."""
    n = int(round(side * scale))
    xs = np.linspace(6, side - 6, 200)
    pts = np.stack([xs, side / 2 + 0.3 * side * np.sin(xs / side * 2 * math.pi) + 0.37], axis=1)
    canvas = np.zeros((n * 8, n * 8), np.uint8)
    cv2.polylines(canvas, [np.round(pts * scale * 8 * 16).astype(np.int32)], False, 255,
                  max(1, int(round(width * scale * 8))), cv2.LINE_8, shift=4)
    return cv2.resize(canvas.astype(np.float32) / 255.0, (n, n), interpolation=cv2.INTER_AREA)


def resolution_check() -> list[dict[str, Any]]:
    """Does a layer follow the reader's resolution? A tone and a stroke drawn as a print would be scanned at 1.0 (the
    writer's page) and again at 0.5 and 2.0 (a reader's page of the same print at another size, sharp - unlike the
    masters, which are the writer's page resampled). From the 1.0 page: a raster (its pixels, resampled as the
    masters are), the tile (`tile_area_fit`, the lattice known) drawn by the profile, the stroke's coverage traced
    one level / stacked levels / centre lines and drawn by the profile. Each against the drawing at that size: the
    mean absolute difference (grey levels; for the stroke, of its coverage times the 200 levels of ink) and the
    contrast kept (the layer's standard deviation over the drawing's)."""
    rows = []
    side = 96
    for pitch in (4.3, 3.0):
        page = _drawn_tone(1.0, pitch, 0.52)
        ys, xs = np.nonzero(np.ones(page.shape, bool))
        v = pitch * np.array([[math.cos(0.52), math.sin(0.52)], [-math.sin(0.52), math.cos(0.52)]])
        tile = tile_area_fit(page[ys, xs], xs, ys, v, np.zeros(2), most=10_000)
        svg = svg_doc(side, side, [pattern_def("t", tile, v, np.zeros(2))],
                      [f'<rect width="{side}" height="{side}" fill="url(#t)"/>'])
        for s in (0.5, 1.0, 2.0):
            truth = _drawn_tone(s, pitch, 0.52)
            n = truth.shape[0]
            got, _a = draw(svg, n, n)
            ras = lb.resample(page.astype(np.float32), s)[:n, :n]
            for rep, img in (("raster", ras), ("tile", got)):
                rows.append({"what": f"dot tone, pitch {pitch} px", "rep": rep, "scale": s,
                             "mae": float(np.abs(img - truth).mean()), "contrast": float(img.std() / truth.std())})
    for width in (1.2, 3.0):
        cov = _drawn_line(1.0, width)
        tol = lb.TOL * 1168
        fine = TOL_FINE * 1168
        for rep, fn, t_ in (("one level (round 1)", single_paths, tol), ("one level, fine", single_paths, fine),
                            ("stacked levels", iso_paths, tol), ("stacked levels, fine", iso_paths, fine),
                            ("centre lines, fine", stroke_paths, fine)):
            body, _pts = fn(cov, 30.0, 0.1, t_)  # (a unit of 0.1 px, as the file's 1/10000 of a page's height)
            svg = svg_doc(side / 0.1, side / 0.1, [], body)
            for s in (0.5, 1.0, 2.0):
                truth = _drawn_line(s, width)
                n = truth.shape[0]
                _c, a = draw(svg, n, n)
                near = (a >= 0.05) | (truth >= 0.05)
                rows.append({"what": f"stroke {width} px", "rep": rep, "scale": s,
                             "mae": float(200 * np.abs(a - truth)[near].mean()),
                             "contrast": float(a[near].std() / truth[near].std())})
        for s in (0.5, 1.0, 2.0):
            truth = _drawn_line(s, width)
            n = truth.shape[0]
            ras = np.clip(lb.resample(cov, s), 0, 1)[:n, :n]
            near = (ras >= 0.05) | (truth >= 0.05)
            rows.append({"what": f"stroke {width} px", "rep": "raster", "scale": s,
                         "mae": float(200 * np.abs(ras - truth)[near].mean()),
                         "contrast": float(ras[near].std() / truth[near].std())})
    return rows


# ------------------------------------------------------------------ the report
VTS = tuple(VT_SETTINGS)
CANDIDATES = {  # class: the candidates of the writer's choice (round 1's best first)
    "flat_white": ("vector_g3", "raster_g3_gain", "flat_far", "flat_halo", "flat2") + VTS,
    "flat_black": ("vector_g3", "raster_g3_gain", "flat_far", "flat_halo", "flat2") + VTS,
    "lines": ("raster_g3_gain", "vector_g3", "lines_fine", "lines_iso") + VTS,
    "tone": ("raster_g3_gain", "dot_refit", "tile_stored", "tile_refit", "tile_rebuilt", "grad_tile2") + VTS,
    "gradient": ("raster_g3_gain", "dot_refit", "grad_stops", "tile_refit", "tile_rebuilt", "grad_tile2") + VTS,
    "busy": ("raster_g3_gain", "busy_vec", "tile_refit") + VTS,
}
KIND = ({"raster_g3_gain": "raster"}
        | {r: "vector" for r in ("vector_g3", "flat_far", "flat_halo", "flat2", "lines_iso", "lines_fine", "dot_refit",
                                 "grad_stops", "busy_vec")}
        | {r: "pattern (one cell's PNG)" for r in ("tile_stored", "tile_refit", "tile_rebuilt", "grad_tile2")}
        | {r: "traced (VTracer)" for r in VTS})
VECTOR = {r for r, k in KIND.items() if k != "raster"}
REPORT2_LIMITS = """\
## Limits

* The masters are all derived from one page, the writer's own (about 1170 px high), resampled, shifted,
  recompressed: they share its drawing and hold no more detail than it, which favours a raster cut from it. A real
  other master (another scan, another file) differs more, and a sharper one shows what a raster cannot: the edge
  widths at x3 and x4 (part C) and the resolution check above, which draws the same print at each size, show that
  part; neither is a real second master.
* A position offset hurts every candidate alike; the tables give each one placed by the box and by the reader's
  registration, and the choice is made on the registered placement.
* The truth under the hole exists only for the planted regions (lettering put on a tone, a gradient or flat black
  that had none); for the read regions the reader's own erase stands in, which is made-up content like any other
  (its numbers are differences, not errors).
* The registration is judged against the known shift of the simulated masters; its thresholds (`REG_NCC`,
  `REG_RATIO`, `REG_MOVE`) were set on a trial of six regions and are reported with what they trust and miss.
* Regions few per class (round 1's choice, ten a class at most): the shares move by ten points a region.
* Everything is drawn by the program's own SVG profile (`taslation.svglayer`); the raster candidates are composed
  in numpy as round 1 did (the profile draws an embedded PNG the same way, by area and cubic resampling).
"""


def report(work: Path, out: Path) -> None:
    """OUT/report.md: the causes (hypothesis, test, verdict) and round 2's tables beside round 1's best."""
    data = json.loads((out / "measure2.json").read_text(encoding="utf-8"))
    rows, regs, crows, infos = data["rows"], data["reg"], data["c"], data["info"]
    sq = json.loads((out / "squares.json").read_text(encoding="utf-8")) if (out / "squares.json").exists() else []
    r1 = (work / "measure.json").exists()
    lines: list[str] = []

    def line(cells: list[Any]) -> None:
        lines.append("| " + " | ".join(str(c) for c in cells) + " |")

    def head(cells: list[str]) -> None:
        line(cells)
        line(["---"] * len(cells))

    def med(sel: list[dict[str, Any]], key: str, p: float = 50) -> float:
        return lb.q([r.get(key) for r in sel], p)

    def absmed(sel: list[dict[str, Any]], key: str, p: float = 50) -> float:
        return lb.q([abs(r[key]) for r in sel if r.get(key) is not None], p)

    f = lb._fmt
    n_reg = len({r["rid"] for r in rows})
    planted = {r["rid"] for r in rows if r.get("planted")}
    per_cls = collections.Counter(r["cls"] for r in infos)
    pl_cls = collections.Counter(r["cls"] for r in infos if r["rid"] in planted)
    lines += ["# Round 2 of the layer measurement: why the vector layers failed, and better ones", "",
              "Tool: `tools/layer_bench_r2.py` on round 1's work folder (`tools/layer_bench.py`). Every candidate "
              "is written as an SVG layer and drawn by the program's own profile (`taslation.svglayer.check`, then "
              "`render`): patterns with an embedded tile, gradients, masks, strokes - no private rasteriser. The "
              "rasters are round 1's (`raster_g3_gain`: the grown patch with the gain fit). The same "
              f"{n_reg} regions as round 1 ({', '.join(f'{lb.CLASS_TEXT[c]} {per_cls[c]}' for c in lb.CLASSES)}; "
              f"planted among them: {len(planted)}), on round 1's 13 masters and two more: `misreg1%` (the page "
              "box 1 % off) and `zoom1%` (the content 1 % larger round the page's centre). New: for a planted "
              "region the page as it was before the lettering was planted is the truth under the hole "
              "(`true_*`), so made-up content can be scored against what was there.", "",
              "**Every master here is derived from one page, the writer's own, about 1170 px high** (resampled, "
              "shifted, recompressed): no master holds more detail than the page the raster was cut from, so "
              "the masters favour a raster. Where a sharper master would show it (edges of lettering and lines "
              "drawn at 3 and 4 times the page), part C measures the edge's width; the resolution check draws a "
              "print anew at each size.", "",
              "**A position offset hurts a raster and a vector alike**: every candidate, raster and vector, is "
              "measured both placed by the page box alone (`box`, as round 1 placed everything) and placed by the "
              "reader's local registration (`reg`); the tables give both columns.", ""]
    lines += ([f"VTracer {data.get('vt_version', '')} (a ready-made tracer, MIT licence, an optional measuring aid "
               "of this tool) traced the writer's erase whole, the lettering and lines, and a square of screentone; "
               "its files go through the same profile.", ""] if data.get("vt_present") else
              ["VTracer (the `vtracer` package) was not installed when `measure` ran: its candidates are left out.",
               ""])
    # ---------------------------------------------------------------- the numbers behind the causes
    al = [m.name for m in lb.MASTERS if m.name not in BOX_OFF]

    def seamless(sel: list[dict[str, Any]]) -> float:
        ok = [r for r in sel if np.isfinite(r.get("step", np.nan))]
        return 100 * sum(1 for r in ok if r["step"] <= lb.SEAMLESS) / max(1, len(ok)) if ok else float("nan")

    def rows_of(cls: str | tuple[str, ...], rep: str, masters: Any = None, place: str = "reg") -> list[dict[str, Any]]:
        cl = (cls,) if isinstance(cls, str) else cls
        return [r for r in rows if r["cls"] in cl and r["rep"] == rep and (masters is None or r["master"] in masters)
                and r.get("place", "reg") in (place, "both")]

    causes = []
    # A H1, A H2 (squares)
    if sq:
        dot = np.array([r["dot"] for r in sq])
        blur = np.array([r["dot_blur"] for r in sq])
        tile_o = np.array([r["tile_out"] for r in sq])
        tile_p = np.array([r["tile_plane_out"] for r in sq])
        sure_dot = dot >= 0.5
        pitch = np.array([r["pitch"] for r in sq])
        alias = (tile_o >= TILE_SURE) & (dot < 0.3)
        neither = (tile_p < TILE_SURE) & (tile_o < TILE_SURE) & ~sure_dot
        p_alias = float(np.median(pitch[alias])) if alias.any() else float("nan")
        causes.append(("A H2: the squares the dot model leaves are still strictly periodic (an alias lattice)",
                       f"the periodic tile (one period, {TILE_N} x {TILE_N}) on held-out pixels of all {len(sq)} "
                       "squares with a lattice's sign; the lattice's pitch where the tile is sure and the dot is not",
                       f"tile explains half the variance or more in {100 * np.mean(tile_o >= TILE_SURE):.1f} % "
                       f"(dot model {100 * np.mean(sure_dot):.1f} %, a plane under the tile "
                       f"{100 * np.mean(tile_p >= TILE_SURE):.1f} %); sure for the tile and not for the dot: "
                       f"{int(alias.sum())} squares, pitch {p_alias:.2f} px (median); neither: "
                       f"{100 * np.mean(neither):.0f} % (pitch {np.median(pitch[neither]):.2f} px)",
                       (f"confirmed for a part: {int(alias.sum())} squares are strictly periodic at a pitch of "
                        f"{p_alias:.2f} px, a one-pixel checkerboard (a tone at the page's own pixel scale, how it "
                        "came there unknown), which no round dot under a pixel can draw and the tile can; it belongs "
                        "to this master's pixels, so a reader must build it from its own ring; " if
                        alias.sum() >= 10 and p_alias < 1.6 else
                        f"confirmed for {int(alias.sum())} squares; " if alias.sum() >= 10 else "refuted; ")
                       + f"refuted for the {100 * np.mean(neither):.0f} % that are neither: no periodic model fits "
                       "them, their lattice's sign comes from texture near the pixel's own scale"))
        tone_sq = dot >= 0.3
        if tone_sq.any():
            causes.append(("A H1: the page's tone is the dot lattice low-passed, so a sharp round dot has the wrong "
                           "shape", f"the {int(tone_sq.sum())} squares where the dot explains 0.3 or more: the "
                           "same dot blurred (best of 0.5/0.8/1.2 px) and the tile",
                           f"median share: round dot {np.median(dot[tone_sq]):.2f}, blurred dot "
                           f"{np.median(blur[tone_sq]):.2f}, tile {np.median(tile_o[tone_sq]):.2f}",
                           "confirmed in part: see A below" if np.median(tile_o[tone_sq]) > np.median(dot[tone_sq])
                           + 0.03 else
                           f"refuted on the squares: blurring the dot adds "
                           f"{np.median(blur[tone_sq]) - np.median(dot[tone_sq]):.2f}, the tile "
                           f"{np.median(tile_o[tone_sq]) - np.median(dot[tone_sq]):.2f} - where a round dot fits, its "
                           "shape is not what is wrong; the mean is (next row)"))
    # A on the regions against the truth
    tone_cls = ("tone", "gradient")
    tr = {rep: [r for r in rows_of(tone_cls, rep) if r.get("true_mae") is not None] for rep in
          ("dot_refit", "tile_stored", "tile_refit", "tile_rebuilt", "raster_g3_gain", "ideal", "grad_tile2")}
    if tr["tile_refit"]:
        d_bias = abs(med(tr["dot_refit"], "true_bias")) - abs(med(tr["tile_refit"], "true_bias"))
        d_mae = med(tr["dot_refit"], "true_mae") - med(tr["tile_refit"], "true_mae")
        if d_bias > 1 and d_mae > 1:
            a_verdict = (f"confirmed: a tile of the print's own cell is {d_bias:.1f} levels nearer in mean and "
                         f"{d_mae:.1f} levels nearer to the truth than the sharp round dots")
        elif d_mae > 1:
            a_verdict = (f"in part: the tile is {d_mae:.1f} levels nearer to the truth, but the mean is no nearer "
                         "- the dots' shape was wrong more than their mean")
        else:
            a_verdict = "not confirmed: the tile is no nearer to the truth than the round dots"
        causes.append(("A H1 (regions): the round-dot pattern's patch is off in mean (the lighter patch at x2.0)",
                       "planted tones and gradients: the patch's mean less the truth's in the hole, per master",
                       f"round dots median {f(med(tr['dot_refit'], 'true_bias'), 1)} levels (x2.0: "
                       f"{f(med([r for r in tr['dot_refit'] if r['master'] == 'x2.0'], 'true_bias'), 1)}), tile "
                       f"{f(med(tr['tile_refit'], 'true_bias'), 1)} (x2.0: "
                       f"{f(med([r for r in tr['tile_refit'] if r['master'] == 'x2.0'], 'true_bias'), 1)}); MAE "
                       f"against the truth: dots {f(med(tr['dot_refit'], 'true_mae'), 1)}, tile "
                       f"{f(med(tr['tile_refit'], 'true_mae'), 1)}, raster (all registered alike) "
                       f"{f(med(tr['raster_g3_gain'], 'true_mae'), 1)}"
                       f", the reader's own erase {f(med(tr['ideal'], 'true_mae'), 1)}",
                       a_verdict))
    # B
    box = [r for r in regs if r["master"] in BOX_OFF]
    if box:
        tru = [r for r in box if r["trusted"]]
        wrong = [r for r in tru if r["res_mean"] > 2 * max(1.0, r["s"])]
        share = {cls: (100 * sum(1 for r in box if r["cls"] == cls and r["trusted"])
                       / max(1, sum(1 for r in box if r["cls"] == cls))) for cls in lb.CLASSES}
        on_al = [r for r in regs if r["master"] in al]
        n_al = len(on_al)
        harm_raw = sum(1 for r in on_al if r.get("used_raw") and r.get("res_raw", 0.0) > r["box_mean"] + 0.5)
        harm = sum(1 for r in on_al if r.get("used") and r["res_mean"] > r["box_mean"] + 0.5)
        good = [c for c in lb.CLASSES if share[c] >= 60]
        poor = [c for c in lb.CLASSES if share[c] < 60 and any(r["cls"] == c for r in box)]
        causes.append(("B: the offset comes from placing by the page box alone",
                       "the reader registers each region (its mask against its page) and is compared with where "
                       "the content truly lies (masters with the box off by 0.3 % and 1 % and zoomed by 1 %)",
                       f"box off by {f(med(box, 'box_mean'), 1)} px (median); registration trusted on "
                       f"{100 * len(tru) / len(box):.0f} % ("
                       + ", ".join(f"{lb.CLASS_TEXT[c]} {share[c]:.0f} %" for c in lb.CLASSES
                                   if any(r["cls"] == c for r in box))
                       + f"), its residual there {f(med(tru, 'res_mean'), 2)} px (90th pct "
                       f"{f(med(tru, 'res_mean', 90), 2)}); trusted but more than 2 px off: {len(wrong)} of "
                       f"{len(tru)}; on the aligned masters (nothing to correct) used and placing worse than the "
                       f"box: first try {harm_raw}, with the writer's bias {harm} of {n_al}",
                       ("confirmed where the mask is the shape of what the page shows ("
                        + ", ".join(lb.CLASS_TEXT[c] for c in good) + ")" if good else "not confirmed")
                       + ("; not removed on " + ", ".join(lb.CLASS_TEXT[c] for c in poor)
                          + ": there the mask alone is no anchor (the drawing round it outweighs it) and the region "
                          "stays where the box puts it" if poor else "")))
    # C
    def edge_note(kind: str) -> str:
        def w4(rep: str) -> float:
            return med([r for r in crows if r["kind"] == kind and r["rep"] == rep and r["scale"] == 4.0], "edge_w")

        if not np.isfinite(w4("iso_fine")) or not np.isfinite(w4("single_fine")):
            return ""
        return (f"; but drawn at 4 times the page the stacked levels' edges are {w4('iso_fine'):.1f} px wide, as "
                f"the raster's ({w4('raster'):.1f}), against {w4('single_fine'):.1f} for one fine level: they keep "
                "the grey by drawing the page's anti-aliasing, and so its softness")

    for kind in ("lines", "lettering"):
        sel = [r for r in crows if r["kind"] == kind]
        if sel:
            def at(rep: str, s: float) -> list[dict[str, Any]]:
                return [r for r in sel if r["rep"] == rep and r["scale"] == s]  # noqa: B023

            num = "; ".join(f"x{s}: one level {f(med(at('single', s), 'grey_err'), 1)}, fine "
                            f"{f(med(at('single_fine', s), 'grey_err'), 1)}, stacked fine "
                            f"{f(med(at('iso_fine', s), 'grey_err'), 1)}, centre lines "
                            f"{f(med(at('stroke', s), 'grey_err'), 1)}"
                            + (f", VTracer colour {f(med(at('vt_color', s), 'grey_err'), 1)} / binary "
                               f"{f(med(at('vt_binary', s), 'grey_err'), 1)}" if at("vt_color", s) else "")
                            + f", raster {f(med(at('raster', s), 'grey_err'), 1)}" for s in (1.0, 2.0))
            fine_gain = med(at("single", 1.0), "grey_err") - med(at("single_fine", 1.0), "grey_err")
            iso_gain = med(at("single_fine", 1.0), "grey_err") - med(at("iso_fine", 1.0), "grey_err")
            causes.append((f"C H1 ({kind}): one traced level gives blobs and loses the grey",
                           "the coverage traced at one level (round 1's tolerance of 0.93 px and a finer one, "
                           f"{TOL_FINE * 1168:.2f} px), as stacked levels, as centre lines and by VTracer, drawn by "
                           "the profile against the coverage; grey lost in levels",
                           num, ("the blobs are the tolerance: " if fine_gain > 3 else "")
                           + ("stacked levels keep more grey at 1.0" if iso_gain > 2 else
                              "stacked levels add little over one fine level")
                           + edge_note(kind)))
    lineart = {r["rid"] for r in infos if r["cls"] == "lines"}
    found = {r["rid"] for r in crows if r["kind"] == "lines" and r["rid"] in lineart}
    if lineart:
        def al_share(rep: str) -> float:
            return seamless([r for r in rows_of("lines", rep) if r["master"] in al])

        causes.append(("C H3 (found in this round): the line-art vector fails because the lines in the erase are "
                       "not found", "line-art regions whose erase holds lines the line finder takes (60 levels darker "
                       "than the erase's median, pieces of 6 px); the seamless share on the aligned masters of the "
                       "one-level lines, of VTracer tracing the erase whole and of the raster",
                       f"lines found in {len(found)} of {len(lineart)} regions; aligned share: lines_fine "
                       f"{al_share('lines_fine'):.0f} %, vt_fine {al_share('vt_fine'):.0f} %, raster "
                       f"{al_share('raster_g3_gain'):.0f} %; ring MAE: lines_fine "
                       f"{f(med([r for r in rows_of('lines', 'lines_fine') if r['master'] in al], 'ring_mae'), 1)}, "
                       f"vt_fine {f(med([r for r in rows_of('lines', 'vt_fine') if r['master'] in al], 'ring_mae'), 1)}"
                       f", raster "
                       f"{f(med([r for r in rows_of('lines', 'raster_g3_gain') if r['master'] in al], 'ring_mae'), 1)}",
                       ("confirmed: where no line is found the layer is a flat ground over grey drawing; a tracer of "
                        "the whole erase passes the seam as often as the raster but stays further from the reader's "
                        "erase and is larger" if len(found) * 2 <= len(lineart) else
                        "refuted: lines are found in most regions")))
    h2 = [r for r in regs if r.get("h2_writer_vs_reader") is not None and r["master"] in al and r["master"] != "x1.0"]
    if h2:
        causes.append(("C H2: the lines LaMa continues are poor themselves",
                       "line-art regions: the writer's erase against the reader's own erase of its master, in the "
                       "hole (aligned masters but 1.0)",
                       f"median {f(med(h2, 'h2_writer_vs_reader'), 1)} levels apart (90th pct "
                       f"{f(med(h2, 'h2_writer_vs_reader', 90), 1)}); the vector layer against the writer's erase "
                       f"{f(med(h2, 'h2_cand_vs_writer'), 1)}",
                       "not decided: no line-art region was planted, so there is no truth under its hole; two LaMa "
                       f"erases of the same page lie within {f(med(h2, 'h2_writer_vs_reader'), 1)} levels in half "
                       f"the cases and {f(med(h2, 'h2_writer_vs_reader', 90), 0)} or more apart in a tenth (the line "
                       "art in the hole is made up either way)"
                       + ("; the vector layer lies farther from the writer's own erase than that - the larger part "
                          "of its distance is its own (a flat ground under the lines, the tracing), not LaMa's"
                          if med(h2, "h2_cand_vs_writer") > med(h2, "h2_writer_vs_reader") else "")))
    # D
    fl = [r for r in regs if r["cls"] in ("flat_white", "flat_black")]
    if fl:
        j60 = [r for r in fl if r["master"] == "jpeg60"]
        vj = rows_of(("flat_black",), "vector_g3", ("jpeg60",))
        ij = rows_of(("flat_black",), "ideal", ("jpeg60",))
        fj = rows_of(("flat_black",), "flat_far", ("jpeg60",))
        causes.append(("D: flat black fails under JPEG 60 because of the ring's colour (ringing) or the hole",
                       "the ring colour 2-6 px out and 6-12 px out against the ground 12-20 px out; the seam in "
                       "levels; the reader's own erase on the same master",
                       f"ring colour off by {f(absmed(j60, 'near_err'), 1)} (near) / {f(absmed(j60, 'far_err'), 1)} "
                       f"(far) levels; seam at jpeg60: vector {f(med(vj, 'edge_abs'), 1)} levels, step "
                       f"{f(med(vj, 'step'))}; the reader's own erase step {f(med(ij, 'step'))} "
                       f"({f(med(ij, 'edge_abs'), 1)} levels); seamless at jpeg60: vector_g3 {seamless(vj):.0f} %, "
                       f"flat_far {seamless(fj):.0f} %, the reader's own erase {seamless(ij):.0f} %",
                       "neither: the ring's colour is right to a level and there is no halo; the step is a ratio to "
                       "the ground's texture, and a flat black under JPEG 60 has almost none, so a seam of a level "
                       "or two counts as a step - "
                       + (f"the reader's own erase fails it as often ({seamless(ij):.0f} %)"
                          if seamless(ij) <= seamless(vj) + 15 else
                          f"though the reader's own erase passes it more often ({seamless(ij):.0f} %)")))
    # E
    ge = [r for r in infos if r["cls"] in ("gradient", "busy") and "e_plane_raw" in r]
    if ge:
        causes.append(("E: a two-stop gradient fails on gradients (ring MAE 41 in round 1): the ramp is not linear, "
                       "or noise, or the direction",
                       "the ring split into its smooth part (blurred by the dot pitch) and its texture: a plane on "
                       "the raw ring, a plane and six stops on the smooth part, the texture alone",
                       f"gradient: plane on raw {f(med([r for r in ge if r['cls'] == 'gradient'], 'e_plane_raw'), 1)}, "
                       f"plane on smooth {f(med([r for r in ge if r['cls'] == 'gradient'], 'e_plane_smooth'), 1)}, "
                       f"stops on smooth {f(med([r for r in ge if r['cls'] == 'gradient'], 'e_stops_smooth'), 1)}, "
                       f"texture {f(med([r for r in ge if r['cls'] == 'gradient'], 'e_texture'), 1)}; busy: "
                       f"texture {f(med([r for r in ge if r['cls'] == 'busy'], 'e_texture'), 1)}",
                       "texture: the error is the dots (or the drawing), not the ramp"))
    lines += ["## Causes (hypothesis, test, verdict)", "",
              "Each failure of round 1 stated as a cause, one measurement that confirms or refutes it, and the "
              "verdict; the numbers are medians over the regions and masters named.", ""]
    head(["hypothesis", "test", "number", "verdict"])
    for c in causes:
        line(list(c))
    lines.append("")
    # ---------------------------------------------------------------- the writer's choice
    lines += ["## Round 2: the writer's choice per class (beside round 1's best)", "",
              "As in round 1: share = regions x masters with a seam step of "
              f"{lb.SEAMLESS} or less, the masters with the box off ({', '.join(BOX_OFF)}) apart; ring MAE against "
              "the reader's own erase on the aligned masters; true MAE = against the page before planting (planted "
              "regions only); left = the erased lettering still showing on the box-off masters; bytes = the "
              "layer deflated (median). Chosen: the smallest whose aligned and box-off shares lie within 5 points "
              "of the best, whose error (true MAE where the class has three planted regions or more, else ring MAE) "
              f"lies within 3 levels of the best, and which leaves {lb.LEFT_MAX:g} % or less of the lettering "
              "showing (where none does: within a point of the least any leaves); else the best box-off share; "
              "the choice is made on the registered placement. Every candidate, raster and vector, is given placed "
              "by the box alone (`box`) and by the reader's registration (`reg`): on the aligned masters the two "
              "agree, so one column; on `misreg0.3%` (the box 0.3 % off, about 3.5 px) and on all box-off masters "
              "both. Kind: raster = an embedded picture of the patch; vector = shapes, gradients and paths; "
              "pattern = a lattice carrying one cell's 16 x 16 PNG; traced = VTracer's paths.", ""]
    head(["class", "candidate", "kind", "share, aligned", "share, 0.3 % off: box / reg",
          "share, box off (all): box / reg", "ring MAE", "true MAE: box / reg", "left %: box / reg",
          "edge levels (aligned)", "bytes", "chosen"])
    picks: dict[str, str] = {}
    for cls in lb.CLASSES:
        cands = []
        for rep in CANDIDATES[cls]:
            sel = rows_of(cls, rep)
            if not sel:
                continue
            sel_b = rows_of(cls, rep, place="box")
            a_, b_ = [r for r in sel if r["master"] in al], [r for r in sel if r["master"] in BOX_OFF]
            bb = [r for r in sel_b if r["master"] in BOX_OFF]
            m3 = ("misreg0.3%",)
            cands.append([rep, seamless(a_), seamless(b_), med(a_, "ring_mae"), med(sel, "true_mae"),
                          100 * med(b_, "left"), med(a_, "edge_abs"), med([r for r in sel if r["master"] == "x1.0"],
                                                                          "bytes_z"),
                          seamless(bb), seamless([r for r in sel_b if r["master"] in m3]),
                          seamless([r for r in sel if r["master"] in m3]), med(sel_b, "true_mae"),
                          100 * med(bb, "left")])
        if not cands:
            continue
        use_true = pl_cls[cls] >= 3
        err = [c[4] if use_true else c[3] for c in cands]
        best_a = max(c[1] for c in cands)
        best_b = max((c[2] for c in cands if np.isfinite(c[2])), default=float("nan"))
        best_e = min((e for e in err if np.isfinite(e)), default=float("nan"))
        # (where every candidate leaves more than LEFT_MAX showing - the box-off masters a registration cannot
        # place - those within a point of the least are let through, not the best share whatever it leaves)
        left_max = max(lb.LEFT_MAX, min((c[5] for c in cands if np.isfinite(c[5])), default=0.0) + 1)
        fit = [c for c, e in zip(cands, err) if c[1] >= best_a - 5 and (not np.isfinite(best_b) or c[2] >= best_b - 5)
               and np.isfinite(e) and e <= best_e + 3 and not c[5] > left_max]
        picks[cls] = min(fit, key=lambda c: c[7])[0] if fit else max(cands, key=lambda c: (c[2], c[1]))[0]
        def pc(v: float) -> str:
            return f"{v:.0f}" if np.isfinite(v) else "-"

        for c in cands:
            line([lb.CLASS_TEXT[cls], c[0], KIND.get(c[0], "raster"), f"{c[1]:.0f} %", f"{pc(c[9])} / {pc(c[10])} %",
                  f"{pc(c[8])} / {pc(c[2])} %", f(c[3], 1), f"{f(c[11], 1)} / {f(c[4], 1)}",
                  f"{f(c[12], 1)} / {f(c[5], 1)}", f(c[6], 1), f(c[7], 0), "yes" if c[0] == picks[cls] else ""])
    lines.append("")
    lines += ["### Seamless share per master: round 1's best (placed by the box, as in round 1, and registered) "
              "against the chosen (registered)", ""]
    names = [m.name for m in MASTERS2]
    head(["class", "candidate", "placed by"] + names)
    for cls in lb.CLASSES:
        shown_ = [(R1_BEST[cls], "box"), (R1_BEST[cls], "reg")]
        if picks.get(cls, R1_BEST[cls]) != R1_BEST[cls]:
            shown_.append((picks[cls], "reg"))
        for rep, place in shown_:
            line([lb.CLASS_TEXT[cls], rep, place] + [f"{seamless(rows_of(cls, rep, (n,), place)):.0f}"
                                                     for n in names])
    lines.append("")
    if planted:
        lines += ["### Against the truth (planted regions): MAE in the hole per master, round 1's best against the "
                  "chosen and the reader's own erase", ""]
        head(["class", "candidate", "placed by"] + names)
        for cls in lb.CLASSES:
            if not pl_cls[cls]:
                continue
            shown_ = [("ideal", "-"), (R1_BEST[cls], "box"), (R1_BEST[cls], "reg")]
            if picks.get(cls, R1_BEST[cls]) != R1_BEST[cls]:
                shown_ += [(picks[cls], "box"), (picks[cls], "reg")]
            for rep, place in shown_:
                line([lb.CLASS_TEXT[cls], rep, place] + [f(med(rows_of(cls, rep, (n,), place), "true_mae"), 1)
                                                         for n in names])
        lines.append("")
    # ---------------------------------------------------------------- B
    lines += ["## B. Registration", "",
              f"The reader correlates the layer's mask (blurred by 1.5 px of the file's page) with how far its own "
              f"page lies from the ground round it, over +-{REG_RANGE * 100:g} % of the page's height and "
              f"+-{REG_SCALE * 100:g} % of scale; trusted when the peak reaches {REG_NCC} and stands {REG_RATIO} times "
              f"over the best peak outside its lobe, used when it also moves the region by more than {REG_MOVE:g} px "
              "of the file's page. Residual = how far the registered mask lies from where the content truly is "
              "(px of the master).", ""]
    lines += ["The writer runs the same registration on its own page, where the answer is none: what it finds is "
              "the estimator's bias for that region (the visible shape is not centred on the mask: a halo, an "
              "outline, a white ground round the glyphs), two numbers in the file, and whether its own lock was "
              "sure. The reader subtracts that bias and registers only the regions the writer found sure; a best "
              "scale at the end of the range is left at 1. `first try` = the reader's result alone (no bias, no "
              "writer's trust): used where it was not needed (aligned masters) and placed worse than the box.", ""]
    head(["master", "box off (px, med)", "trusted", "used", "residual, used (med / 90th)",
          "residual > 2 px among trusted", "used and farther than the box", "first try: used / farther than the box",
          "residual, not trusted (med)"])
    for n in names:
        sel = [r for r in regs if r["master"] == n]
        if not sel:
            continue
        tru = [r for r in sel if r["trusted"]]
        used = [r for r in sel if r.get("used")]
        worse = [r for r in used if r["res_mean"] > r["box_mean"] + 0.5]
        used_raw = [r for r in sel if r.get("used_raw")]
        worse_raw = [r for r in used_raw if r.get("res_raw", 0.0) > r["box_mean"] + 0.5]
        line([n, f(med(sel, "box_mean"), 1), f"{100 * len(tru) / len(sel):.0f} %",
              f"{100 * len(used) / len(sel):.0f} %",
              f"{f(med(used, 'res_mean'), 2)} / {f(med(used, 'res_mean', 90), 2)}",
              f"{sum(1 for r in tru if r['res_mean'] > 2 * max(1.0, r['s']))} of {len(tru)}",
              f"{len(worse)} of {len(sel)}", f"{len(used_raw)} / {len(worse_raw)}",
              f(med([r for r in sel if not r["trusted"]], "res_mean"), 1)])
    lines.append("")
    head(["class", "regions the writer found sure", "trusted (all masters)", "residual > 2 px among trusted",
          "best place on the search's border", "best scale at the range's end", "ncc med", "ratio med"])
    for cls in lb.CLASSES:
        sel = [r for r in regs if r["cls"] == cls]
        if sel:
            tru = [r for r in sel if r["trusted"]]
            rids = {r["rid"] for r in sel}
            sure = {r["rid"] for r in sel if r.get("own_sure")}
            line([lb.CLASS_TEXT[cls], f"{len(sure)} of {len(rids)}", f"{100 * len(tru) / len(sel):.0f} %",
                  f"{sum(1 for r in tru if r['res_mean'] > 2 * max(1.0, r['s']))} of {len(tru)}",
                  f"{100 * sum(1 for r in sel if r.get('edge')) / len(sel):.0f} %",
                  f"{100 * sum(1 for r in sel if r.get('scale_end')) / len(sel):.0f} %", f(med(sel, "ncc")),
                  f(med(sel, "ratio"))])
    lines.append("")
    # ---------------------------------------------------------------- A
    lines += ["## A. Screentone", ""]
    if sq:
        lines += [f"Squares of {SQUARE} px (step {SQUARE_STEP}) on every page in black and white whose "
                  f"autocorrelation shows a lattice (0.5 or more), flat and smooth ones left out: {len(sq)}. Share of "
                  "each square's variance explained (held-out pixels for the tile: every other block of "
                  f"{BLOCK} px):", ""]
        head(["model", "median", "share >= 0.5", "share >= 0.3"])
        for key, name in (("dot", "round dot (round 1)"), ("dot_blur", "round dot, blurred"),
                          ("tile_in", "periodic tile (in-sample)"), ("tile_out", "periodic tile (held out)"),
                          ("tile_plane_out", "periodic tile and a plane (held out)")):
            v = np.array([r[key] for r in sq], np.float64)
            line([name, f(float(np.median(v))), f"{100 * np.mean(v >= 0.5):.1f} %", f"{100 * np.mean(v >= 0.3):.1f} %"])
        lines.append("")
    lines += ["Regions with a sure tile (tone, gradient), per master: MAE against the truth (planted ones), the "
              "patch's mean less the truth's (`bias`), and against the reader's own erase in the ring (all):", ""]
    reps_a = (("raster_g3_gain", "box"), ("raster_g3_gain", "reg"), ("dot_refit", "reg"), ("tile_stored", "box"),
              ("tile_stored", "reg"), ("tile_refit", "box"), ("tile_refit", "reg"), ("tile_rebuilt", "reg"),
              ("grad_tile2", "reg"), ("vt_default", "reg"), ("vt_fine", "reg"), ("ideal", "-"))
    head(["candidate (placed by)"] + names)
    for key, name in (("true_mae", "true MAE"), ("true_bias", "bias"), ("ring_mae", "ring MAE")):
        for rep, place in reps_a:
            if key == "ring_mae" and rep == "ideal":
                continue
            sel_ = rows_of(tone_cls, rep, None, place)
            if sel_:
                line([f"{rep} ({place}): {name}"] + [f(med([r for r in sel_ if r["master"] == n], key), 1)
                                                     for n in names])
    lines.append("")
    ta = [r for r in regs if "tile_refit_r2" in r]
    if ta:
        head(["master", "regions", "refit's share of the ring", "phase error, stored (cells)", "phase error, refit",
              "softened (px, med)", "rebuilt by the reader"])
        for n in names:
            sel = [r for r in ta if r["master"] == n]
            if sel:
                line([n, len(sel), f(med(sel, "tile_refit_r2")), f(med(sel, "phase_err_stored")),
                      f(med(sel, "phase_err")), f(med(sel, "soften"), 1),
                      f"{sum(1 for r in sel if r.get('rebuilt'))} of {len(sel)}"])
        lines.append("")
    # ---------------------------------------------------------------- C
    lines += ["## C. Lines and lettering as paths", "",
              "The writer's coverage of the lines in its erase (`lines`) and of the original lettering (`lettering`, "
              "the stand-in for drawn lettering), as one traced level (round 1: `single`, Bezier tolerance "
              f"{lb.TOL:g} of the page's height; `single_fine`: {TOL_FINE:g}), stacked levels "
              f"({', '.join(str(t) for t in ISO_LEVELS)}; `iso` at round 1's tolerance, `iso_fine` at the finer) and "
              "centre lines (`stroke`), VTracer's trace of the coverage as a grey picture (`vt_color`: its colour "
              "mode, the greys clustered and stacked; `vt_binary`: one level) and the raster (`raster`: the "
              "coverage as an embedded PNG, drawn by the profile by area and cubic resampling); drawn by the "
              "profile at each scale against the coverage scaled as the masters are. Grey lost = coverage MAE where "
              "either covers a twentieth, times the ink's contrast with the ground.", ""]
    c_reps = ("single", "single_fine", "iso", "iso_fine", "stroke", "vt_color", "vt_binary", "raster")
    head(["kind", "representation", "scale", "n", "IoU med", "edge distance px (med / 95th)", "grey lost (levels)",
          "points med", "bytes med", "trace s (med)"])
    for kind in ("lines", "lettering"):
        for rep in c_reps:
            for s in SCALES_C:
                sel = [r for r in crows if r["kind"] == kind and r["rep"] == rep and r["scale"] == s]
                if sel:
                    line([kind, rep, s, len(sel), f(med(sel, "iou")),
                          f"{f(med(sel, 'bd_mean'))} / {f(med(sel, 'bd_p95'))}", f(med(sel, "grey_err"), 1),
                          f(med(sel, "points"), 0), f(med(sel, "bytes_z"), 0), f(med(sel, "seconds"), 3)])
    lines.append("")
    lines += ["### Edge sharpness on a master sharper than the page (x3, x4)", "",
              "No master of the sample holds more detail than the 1170 px page, so a raster cut from that page is "
              "never shown at a disadvantage above. Here each representation is drawn by the profile at 1, 2, 3 "
              "and 4 times the page and the width of its edges measured (`edge_width`): the median 10-90 % rise "
              "of the coverage across the edge, in px of the drawn size, at the same places for every "
              "representation (the border of where the page's coverage, scaled, is a half or more). A step drawn "
              "with a pixel's anti-aliasing measures 0.8 to 1.6 px. The page's own edges at 1.0 (first row) are "
              "already at that floor: the print is sharper than the page resolves, so a master scanned sharp at 3 "
              "or 4 times would show edges of a pixel or two of its own. This is the edges' width only; where the "
              "outline lies and the grey it keeps are in the table above.", ""]
    e_scales = (1.0, 2.0) + EDGE_SCALES
    head(["kind", "representation", "n"] + [f"x{s:g}" for s in e_scales])
    for kind in ("lines", "lettering"):
        page_ = [r for r in crows if r["kind"] == kind and r["rep"] == "page"]
        if page_:
            line([kind, "the page itself (x1)", len(page_), f(med(page_, "edge_w"), 2)] + [""] * (len(e_scales) - 1))
        for rep in c_reps:
            sel = [r for r in crows if r["kind"] == kind and r["rep"] == rep]
            if sel:
                line([kind, rep, len({r["rid"] for r in sel})]
                     + [f(med([r for r in sel if r["scale"] == s], "edge_w"), 2) for s in e_scales])
    lines.append("")

    def ew(kind: str, rep: str, s: float) -> float:
        return med([r for r in crows if r["kind"] == kind and r["rep"] == rep and r["scale"] == s], "edge_w")

    summary = []
    for kind in ("lines", "lettering"):
        if np.isfinite(ew(kind, "raster", 4.0)):
            summary.append(f"{kind}: at x4 the raster's edges are {ew(kind, 'raster', 4.0):.1f} px wide against "
                           f"{ew(kind, 'single_fine', 4.0):.1f} for one fine outline, "
                           f"{ew(kind, 'vt_binary', 4.0):.1f} for VTracer's binary trace and "
                           f"{ew(kind, 'iso_fine', 4.0):.1f} for the stacked levels (the page's own at x1: "
                           f"{ew(kind, 'page', 1.0):.1f})")
    if summary:
        lines += ["; ".join(summary) + ". A path keeps its edge a pixel wide at any size; the raster's and the "
                  "stacked levels' widen with the scale (the stacked levels draw the page's anti-aliasing as bands "
                  "of grey, which a larger master shows as a soft edge, as the raster does).", ""]
    # ---------------------------------------------------------------- VTracer
    vt_info = [(r["cls"], name, r[name]) for r in infos for name in VT_SETTINGS if isinstance(r.get(name), dict)]
    if vt_info:
        lines += ["## VTracer, a ready-made tracer, as a candidate", "",
                  "The writer's erase traced whole (its grey in the grown hole and 2 px round it, the rest handed "
                  "over transparent), colour mode, stacked, spline, numbers to two decimals; settings: "
                  + "; ".join(f"`{n}` " + ", ".join(f"{k} {v}" for k, v in s.items()) for n, s in VT_SETTINGS.items())
                  + ". Its file as it wrote it goes to `svglayer.check`; the only rewrite for drawing is the "
                  "placement: its paths inside a group that scales the writer's pixels to the layer's units (and "
                  "moves them by the registration). The profile's caps: "
                  "2 MiB a file, 20000 elements, 1 MiB of path data an element, 500000 numbers.", ""]
        head(["class", "setting", "n", "accepted by the profile", "dropped", "paths (med / max)",
              "numbers (med / max)", "bytes (med / max)", "deflated (med)", "trace s (med / max)"])
        for cls in lb.CLASSES:
            for name in VT_SETTINGS:
                sel = [d for c, n, d in vt_info if c == cls and n == name]
                if not sel:
                    continue
                drops = collections.Counter(x for d in sel for x in d.get("dropped") or [])
                refused = collections.Counter(d["refused"] for d in sel if not d["accepted"])
                line([lb.CLASS_TEXT[cls], name, len(sel), f"{sum(1 for d in sel if d['accepted'])} of {len(sel)}"
                      + ("; refused: " + ", ".join(f"{k} ({v})" for k, v in refused.items()) if refused else ""),
                      ", ".join(f"{k} ({v})" for k, v in drops.items()) or "-",
                      f"{f(med(sel, 'n_paths'), 0)} / {max(d['n_paths'] for d in sel)}",
                      f"{f(med(sel, 'numbers'), 0)} / {max(d['numbers'] for d in sel)}",
                      f"{f(med(sel, 'bytes'), 0)} / {max(d['bytes'] for d in sel)}", f(med(sel, "bytes_z"), 0),
                      f"{f(med(sel, 'seconds'), 3)} / {max(d['seconds'] for d in sel):.3f}"])
        lines.append("")
        alld = [d for _c, _n, d in vt_info]
        n_ok = sum(1 for d in alld if d["accepted"])
        drops = sorted({x for d in alld for x in d.get("dropped") or []})
        lines += [f"The profile accepted {n_ok} of {len(alld)} of VTracer's files as it wrote them"
                  + (f"; it dropped only {', '.join(f'`{x}`' for x in drops)} (an attribute with no effect on the "
                     "drawing)" if drops else "")
                  + (", so no rewrite is needed beyond the placement" if n_ok == len(alld) else "")
                  + f". The largest: {max(d['n_paths'] for d in alld)} paths (cap 20000 elements), "
                  f"{max(d['numbers'] for d in alld)} numbers (cap 500000), {max(d['bytes'] for d in alld)} bytes "
                  f"(cap 2 MiB); the longest trace took {max(d['seconds'] for d in alld):.3f} s.", ""]
    tvt = data.get("tone_vt") or []
    if tvt:
        lines += ["### A square of screentone traced as it is", "",
                  f"Per tone or gradient region a square of {TONE_WIN} px of its page (the window nearest the hole "
                  "with nine tenths of it or more outside) traced by VTracer with each setting, beside the writer's "
                  "tile as a "
                  "pattern; each drawn by the profile at 0.5, 1 and 2 against the square resampled as the masters "
                  "are. MAE in levels; contrast = the drawing's standard deviation over the square's. Sheet: "
                  "`vtracer-tone.png` (x0.5 and x2.0).", ""]
        head(["representation", "regions", "paths (med / max)", "deflated bytes (med)", "trace s (med)", "MAE x0.5",
              "MAE x1.0", "MAE x2.0", "contrast x0.5", "contrast x2.0"])
        for rep in dict.fromkeys(r["rep"] for r in tvt):
            sel = [r for r in tvt if r["rep"] == rep]
            one = [r for r in sel if r["scale"] == 1.0]
            line([rep, len(one), f"{f(med(one, 'paths'), 0)} / {max(r['paths'] for r in one)}",
                  f(med(one, "bytes_z"), 0), f(med(one, "seconds"), 3)]
                 + [f(med([r for r in sel if r["scale"] == s], "mae"), 1) for s in SCALES_C]
                 + [f(med([r for r in sel if r["scale"] == s], "contrast"), 2) for s in (0.5, 2.0)])
        lines.append("")
    # ---------------------------------------------------------------- D
    lines += ["## D. Flat grounds", "",
              "Ring colour error = the colour taken 2-6 px (round 1) or 6-12 px (round 2) round the hole less the "
              "ground 12-20 px out; halo = px the reader grew the hole by where the band round it still differed "
              f"from the ground by more than {HALO_DEV:g} levels; edge levels = the seam in grey levels "
              "(`edge_levels`).", ""]
    head(["master", "ring error near (med / 90th)", "ring error far", "halo px (med)", "vector_g3: step / edge levels",
          "flat2: step / edge levels", "reader's own erase: step / edge levels"])
    for n in names:
        sel = [r for r in fl if r["master"] == n]
        if not sel:
            continue
        v1, v2, iv = (rows_of(("flat_white", "flat_black"), rep, (n,)) for rep in ("vector_g3", "flat2", "ideal"))
        line([n, f"{f(absmed(sel, 'near_err'), 1)} / {f(absmed(sel, 'near_err', 90), 1)}",
              f(absmed(sel, "far_err"), 1), f(med(sel, "halo_px"), 1),
              f"{f(med(v1, 'step'))} / {f(med(v1, 'edge_abs'), 1)}",
              f"{f(med(v2, 'step'))} / {f(med(v2, 'edge_abs'), 1)}",
              f"{f(med(iv, 'step'))} / {f(med(iv, 'edge_abs'), 1)}"])
    lines.append("")
    # ---------------------------------------------------------------- E
    lines += ["## E. Gradients and busy drawing", "",
              "The ring round the mask: mean absolute error of a plane on the raw grey, of a plane and of six stops "
              "on its smooth part (blurred by the dot pitch, or 2 px), and the texture (raw less smooth).", ""]
    head(["class", "regions", "plane on raw", "plane on smooth", "six stops on smooth", "texture"])
    for cls in ("tone", "gradient", "busy", "lines", "flat_white", "flat_black"):
        sel = [r for r in infos if r["cls"] == cls and "e_plane_raw" in r]
        if sel:
            line([lb.CLASS_TEXT[cls], len(sel), f(med(sel, "e_plane_raw"), 1), f(med(sel, "e_plane_smooth"), 1),
                  f(med(sel, "e_stops_smooth"), 1), f(med(sel, "e_texture"), 1)])
    lines.append("")
    # ---------------------------------------------------------------- the resolution check
    res = resolution_check()
    lines += ["## Does the layer follow the resolution? (a drawn print, no sample page)", "",
              "A dot tone and a stroke drawn as a print scanned at 1.0 and again at 0.5 and 2.0 (sharp at every "
              "size, as another master of the same print would be). From the 1.0 page: the raster resampled as the "
              "masters are, and the vector forms drawn by the profile. MAE against the drawing at that size (grey "
              "levels; the stroke: coverage x 200 levels of ink) and the contrast kept (std over the drawing's).", ""]
    head(["what", "representation", "MAE x0.5", "MAE x1.0", "MAE x2.0", "contrast x2.0"])
    for what in dict.fromkeys(r["what"] for r in res):
        for rep in dict.fromkeys(r["rep"] for r in res if r["what"] == what):
            sel = {r["scale"]: r for r in res if r["what"] == what and r["rep"] == rep}
            line([what, rep, f(sel[0.5]["mae"], 1), f(sel[1.0]["mae"], 1), f(sel[2.0]["mae"], 1),
                  f(sel[2.0]["contrast"])])
    lines.append("")
    # ---------------------------------------------------------------- the sheets
    sheets_ = sorted(p.name for p in out.glob("*.png"))
    if sheets_:
        lines += ["## Contact sheets", "", "In this folder: the reader's own erase, round 1's best placed by the box "
                  f"(as in round 1), two round-2 candidates and VTracer's `{SHEET_VT}` (registered) on x0.5, x1.0, "
                  "x2.0 and misreg1%; `vtracer-tone.png`: the squares of screentone:", ""]
        lines += [f"* `{s}`" for s in sheets_] + [""]
    if r1:
        lines += [f"Round 1's report and sheets: `{(work.parent / 'report.md').as_posix()}`.", ""]
    lines += [REPORT2_LIMITS]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"report: {out / 'report.md'}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("squares", "measure", "sheets", "report"))
    ap.add_argument("--root", type=Path, default=openmantra.DEFAULT_ROOT, help="the sample set's folder")
    ap.add_argument("--work", type=Path, required=True, help="round 1's work folder (layer_bench.py --work)")
    ap.add_argument("--out", type=Path, required=True, help="where round 2 writes (outside the repository)")
    ap.add_argument("--masters", default="", help="only these masters, comma-separated (default: all)")
    ap.add_argument("--rids", default="", help="only these regions, comma-separated (a trial run)")
    args = ap.parse_args(argv)
    work, out = args.work.resolve(), args.out.resolve()
    for path in (work, out):
        if path == lb.ROOT or lb.ROOT in path.parents:
            ap.error("--work and --out must lie outside the repository: they hold sample pages' crops")
    out.mkdir(parents=True, exist_ok=True)
    netguard.install()
    names = tuple(n for n in args.masters.split(",") if n) or tuple(m.name for m in MASTERS2)
    t0 = time.monotonic()
    if args.step == "squares":
        squares(work, args.root, out)
    elif args.step == "measure":
        measure(work, args.root, out, names, tuple(r for r in args.rids.split(",") if r))
    elif args.step == "sheets":
        sheets(work, out)
    else:
        report(work, out)
    print(f"{args.step}: {time.monotonic() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
