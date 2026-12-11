"""Round 3 of the layer measurement (`tools/layer_bench.py`, `tools/layer_bench_r2.py`; mangamod 0.4 sections 5 and
8c): line art - the drawing's lines that cross the erased lettering. Developer tool, numbers and contact sheets only,
on the processor alone (CUDA hidden, socket guard); every layer drawn by the program's own profile
(`taslation.svglayer.check`, then `render`).

* Truth (`plant`): real lettering masks of the sample (the glyphs with the white round them) planted on squares of
  plain line art and of busy drawing on the pages (none where the sample annotates text), each seated where its grown
  hole meets the most line (`seat`), spread over the series and over the lines the hole meets - thin, thick, bundled
  and ending under the lettering - and erased by LaMa as the program erases there; the page before planting is the
  truth under the hole. Each true line in the hole is scored on its own (`line_measure`): found or not, the distance
  of the centre lines, the width and grey errors, the breaks; the true MAE is split into the error by the lines and
  on the ground.
* The line finder (`find_lines`): darkness against the ground closed over the line's width (a black top-hat; on a
  tone against the tile's own prediction, `tile_dark`), two thresholds joined by hysteresis, pieces by their
  skeleton's length - against round 1's (`lb.line_cov`: 60 levels under the zone's median, pieces of 6 px), on the
  truth's own lines (`finder_check`).
* Stubs and connections (`find_stubs`, `connections`, `curves`): the writer stores where the lines of the ring meet
  the hole (a stub: place, direction, width, grey) and which stubs the erase joins (a connection: stub to stub, or stub
  to an end in the hole) with the shape of the joining curve in the chord's frame (`stub_record`); the reader finds its
  own stubs round the hole as it places it (at half its coverage: the same edge at every scale), matches them
  (`match_stubs`) and draws each connection between its own stubs with its own widths and greys (`lines_svg`).
  `stubs_traced` keeps the writer's curve shape, `stubs_joined` joins the reader's stubs by position and direction
  alone (the file holds only the pairs), `stubs_paired` pairs them by itself too (`reader_pairs`: the file holds no
  line at all). The shift the stubs agree on (`stub_shift`) is a second anchor: the reader's best placement
  (`anchor`) is round 2's registration where it is trusted, else that shift, else the box; every layer is also placed
  at the content's true place (`true`), which parts what a layer is worth from what its placement costs.
* Registration on line art (`reg_t`): round 2's score at the true place against its peak, the mask's edge band
  against the page's gradient, ink of the lettering's stroke width only, the trust rule alone, the stubs' shift.
* Lines over a tone (`tile_lines_max`: the lines' coverage against the tile, drawn over it instead of cut by it;
  `tile_stubs`: the stubs' connections over the tile, stubs found against the reader's refit of it), a feathered clip
  for the vector layers (`*_feather`: the reader clips the layer with the ramp the raster carries in its alpha), and
  busy drawing with stubs on a flat ground.

Steps (--out, like round 1's --work, outside the repository):

    python tools/layer_bench_r3.py --work WORK --out OUT plant     # line-art and busy squares planted (~2 min)
    python tools/layer_bench_r3.py --work WORK --out OUT measure   # every candidate on eight masters (~1 h; --part)
    python tools/layer_bench_r3.py --work WORK --out OUT sheets    # contact sheets (from measure)
    python tools/layer_bench_r3.py --work WORK --out OUT report    # OUT/report.md
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import sys
import time
import zlib
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layer_bench as lb  # noqa: E402  (it hides the GPU before anything imports torch)
import layer_bench_r2 as r2  # noqa: E402
import cv2  # noqa: E402
import numpy as np  # noqa: E402

import openmantra  # noqa: E402
from taslation import netguard  # noqa: E402

MASTERS3 = ("x0.5", "x1.0", "x2.0", "jpeg60", "shift0.5", "misreg0.3%", "misreg1%", "zoom1%")
ALIGNED3 = ("x0.5", "x1.0", "x2.0", "jpeg60", "shift0.5")
OFF3 = ("misreg0.3%", "misreg1%", "zoom1%")
SHEET3 = ("x0.5", "x1.0", "x2.0", "misreg1%")
LINE_HI, LINE_LO = 45.0, 25.0  # grey levels of darkness: a line's core, and how far its piece reaches
LINE_LEAST = 4.0  # px of skeleton a piece needs (at 1.0)
STUB_IN, STUB_OUT = 1.5, 6.0  # px from the hole (at 1.0): the band a stub is read in
STUB_ALONG = 0.35  # a line meeting the hole at less than this cosine runs along its edge: no stub
STUB_ANGLE = 30.0  # degrees two stubs' directions may differ by and still be one line
STUB_TOL = 2.0  # px (at 1.0) a matched stub may lie off the stored line once shifted
PAIR_SLACK = 2.0  # a joining path may be this many times its chord (and 6 px) long
FIT_ERR = 1.0  # px: a connection's curve within this of the traced path, or two segments
JOIN_ANGLE = 35.0  # degrees: the reader's own pairing (both ends' directions against the chord)
PLANT_LINES, PLANT_BUSY = 40, 16


# ------------------------------------------------------------------ the line finder
def tophat(g: np.ndarray, dark_ground: bool, s: float, r: float = 3.5) -> np.ndarray:
    """How much darker (lighter on a dark ground) each pixel is than the ground closed over a line's width: the
    grey closed (opened) by a disc of 2 *r* + 1 px at 1.0 (scaled), less the grey."""
    k = 2 * max(2, int(round(r * s))) + 1
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    g = g.astype(np.float32)
    if dark_ground:
        return np.maximum(g - cv2.morphologyEx(g, cv2.MORPH_OPEN, disc), 0)
    return np.maximum(cv2.morphologyEx(g, cv2.MORPH_CLOSE, disc) - g, 0)


def find_lines(g: np.ndarray, dark_ground: bool, s: float, d: np.ndarray | None = None
               ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The lines of grey *g*: (darkness, the pieces' pixels, their skeleton). A piece is what reaches `LINE_LO` levels
    joined to a core of `LINE_HI` (hysteresis; both times the scale below 1.0, where a line of one pixel keeps that
    share of its darkness), kept when its skeleton is `LINE_LEAST` px long or more (scaled)."""
    if d is None:
        d = tophat(g, dark_ground, s)
    weak = (d >= LINE_LO * min(1.0, s)).astype(np.uint8)
    n, lab = cv2.connectedComponents(weak, connectivity=8)
    if n <= 1:
        z = np.zeros(g.shape, bool)
        return d, z, z
    core = np.zeros(n, bool)
    core[np.unique(lab[d >= LINE_HI * min(1.0, s)])] = True
    core[0] = False
    keep = core[lab]
    skel = r2.thin(keep)
    length = np.bincount(lab[skel], minlength=n)
    ok = length >= LINE_LEAST * max(s, 1.0)
    ok[0] = False
    keep = ok[lab] & keep
    return d, keep, skel & keep


# ------------------------------------------------------------------ stubs: where the ring's lines meet the hole
def _unit(v: np.ndarray) -> np.ndarray:
    return v / max(float(np.linalg.norm(v)), 1e-9)


def find_stubs(g: np.ndarray, hole: np.ndarray, dark_ground: bool, s: float, d: np.ndarray | None = None
               ) -> list[dict[str, float]]:
    """The stubs of grey *g* round *hole* (bool, the same crop): each line of the ring whose skeleton runs through
    the band `STUB_IN` - `STUB_OUT` px (scaled) out from the hole and meets it at a cosine of `STUB_ALONG` or more.
    Each: the point where the line, carried on along its direction, meets the hole (x, y), the direction into the
    hole (dx, dy), the equivalent width w (the darkness integrated across the line over its peak darkness, px of
    *g*), the grey at its peak and the peak's darkness c - all from profiles across the line (`_profiles`), which
    also put its centre and direction at a sub-pixel."""
    d, keep, skel = find_lines(g, dark_ground, s, d)
    out_d = cv2.distanceTransform((~hole).astype(np.uint8), cv2.DIST_L2, 3)
    b0, b1 = STUB_IN * max(s, 1.0), (STUB_IN + STUB_OUT) * max(s, 1.0)
    band = skel & (out_d >= b0) & (out_d <= b1)
    n, lab = cv2.connectedComponents(band.astype(np.uint8), connectivity=8)
    if n <= 1:
        return []
    gy, gx = np.gradient(cv2.GaussianBlur(out_d, (0, 0), 1.0))
    stubs = []
    for i in range(1, n):
        ys, xs = np.nonzero(lab == i)
        if xs.size < max(3, 2 * s):
            continue
        pts = np.stack([xs + 0.5, ys + 0.5], axis=1)
        dvec = _direction(pts)
        order = np.argsort((pts - pts.mean(axis=0)) @ dvec)
        sel = pts[order[np.unique(np.linspace(0, len(order) - 1, min(7, len(order))).round().astype(int))]]
        nv = np.array([-dvec[1], dvec[0]])
        got = _profiles(d, g, sel, nv, s)
        if len(got) < 2:
            continue
        cen = np.array([sel[k] + nv * off for k, off, _pk, _w, _g in got])
        if len(cen) >= 3 and float(np.ptp((cen - cen.mean(axis=0)) @ dvec)) >= 2:
            dvec = _direction(cen, dvec)
        dist = np.array([float(out_d[int(min(max(y, 0), out_d.shape[0] - 1)), int(min(max(x, 0), out_d.shape[1] - 1))])
                         for x, y in cen])
        proj = (cen - cen.mean(axis=0)) @ dvec
        if np.std(dist) > 1e-6 and float(np.corrcoef(proj, dist)[0, 1]) > 0:
            dvec = -dvec  # (pointing towards the hole: the distance falls along it)
        j = int(np.argmin(dist))
        yy, xx = int(cen[j][1]), int(cen[j][0])
        yy, xx = min(max(yy, 0), out_d.shape[0] - 1), min(max(xx, 0), out_d.shape[1] - 1)
        nrm = _unit(-np.array([gx[yy, xx], gy[yy, xx]], np.float64))
        cos = float(dvec @ nrm)
        if cos < STUB_ALONG:
            continue
        p = cen[j] + dvec * (dist[j] / cos)
        peak = float(np.median([pk for _k, _o, pk, _w, _g in got]))
        width = float(np.median([w_ for _k, _o, _pk, w_, _g in got])) / max(peak, 1.0)
        stubs.append({"x": float(p[0]), "y": float(p[1]), "dx": float(dvec[0]), "dy": float(dvec[1]),
                      "w": max(0.3, width), "grey": float(np.median([g_ for *_r, g_ in got])), "c": peak})
    return stubs


def _direction(pts: np.ndarray, near: np.ndarray | None = None) -> np.ndarray:
    """The main direction of the points (unit), turned to agree with *near* if given."""
    c = pts.mean(axis=0)
    _u, _sv, vt = np.linalg.svd(pts - c, full_matrices=False)
    v = vt[0]
    return -v if near is not None and float(v @ near) < 0 else v


def _profiles(d: np.ndarray, g: np.ndarray, pts: np.ndarray, nv: np.ndarray, s: float
              ) -> list[tuple[int, float, float, float, float]]:
    """Profiles of the darkness *d* across a line at *pts* (along the unit normal *nv*, +-4 px scaled, quarter-pixel
    steps, bilinear): for each with a peak of `LINE_LO` or more within 1.5 px of the point, (its index, the centre's
    offset along *nv* - the darkness's centroid over the span round the peak down to 15 % of it -, the peak, the
    darkness integrated over that span, the grey at the peak)."""
    reach = max(4.0, 4.0 * s)
    t = np.arange(-reach, reach + 1e-6, 0.25, dtype=np.float32)
    mx = (pts[:, 0:1] + t[None, :] * nv[0] - 0.5).astype(np.float32)
    my = (pts[:, 1:2] + t[None, :] * nv[1] - 0.5).astype(np.float32)
    prof = cv2.remap(d.astype(np.float32), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    grey = cv2.remap(g.astype(np.float32), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    mid, win = len(t) // 2, int(round(1.5 / 0.25))
    out = []
    for k in range(len(pts)):
        p = prof[k]
        ic = mid - win + int(np.argmax(p[mid - win:mid + win + 1]))
        pk = float(p[ic])
        if pk < LINE_LO * min(1.0, s):
            continue
        lo = ic
        while lo > 0 and p[lo - 1] >= 0.15 * pk:
            lo -= 1
        hi = ic
        while hi < len(p) - 1 and p[hi + 1] >= 0.15 * pk:
            hi += 1
        seg = p[lo:hi + 1]
        out.append((k, float((t[lo:hi + 1] * seg).sum() / max(float(seg.sum()), 1e-6)), pk, float(seg.sum()) * 0.25,
                    float(grey[k, ic])))
    return out


def cross2(a: np.ndarray, b: np.ndarray) -> float:
    return float(a[0] * b[1] - a[1] * b[0])


def _angle(a: np.ndarray, b: np.ndarray) -> float:
    return math.degrees(math.acos(float(np.clip(_unit(a) @ _unit(b), -1, 1))))


# ------------------------------------------------------------------ the writer's connections (from its erase)
def _bfs(sk: np.ndarray, start: tuple[int, int]) -> tuple[np.ndarray, dict[tuple[int, int], tuple[int, int]]]:
    h, w = sk.shape
    dist = np.full(sk.shape, np.inf)
    par: dict[tuple[int, int], tuple[int, int]] = {}
    dist[start] = 0.0
    q = collections.deque([start])
    while q:
        y, x = q.popleft()
        for a, b in r2.N8:
            yy, xx = y + a, x + b
            if 0 <= yy < h and 0 <= xx < w and sk[yy, xx] and not np.isfinite(dist[yy, xx]):
                dist[yy, xx] = dist[y, x] + (1.4142 if a and b else 1.0)
                par[(yy, xx)] = (y, x)
                q.append((yy, xx))
    return dist, par


def _path(par: dict[tuple[int, int], tuple[int, int]], start: tuple[int, int], end: tuple[int, int]) -> np.ndarray:
    pts = [end]
    while pts[-1] != start:
        pts.append(par[pts[-1]])
    pts.reverse()
    return np.array([[x + 0.5, y + 0.5] for y, x in pts], np.float64)


def _bez(p0: np.ndarray, p1: np.ndarray, p2: np.ndarray, p3: np.ndarray, u: np.ndarray) -> np.ndarray:
    u = u[:, None]
    return (1 - u) ** 3 * p0 + 3 * (1 - u) ** 2 * u * p1 + 3 * (1 - u) * u ** 2 * p2 + u ** 3 * p3


def fit_hermite(path: np.ndarray, t0: np.ndarray, t1: np.ndarray) -> tuple[float, float, float]:
    """A cubic from the path's first point to its last, leaving along *t0* and arriving along *t1*: the two tangent
    lengths (least squares over the path by chord length) and the farthest the path lies from it."""
    e0, e1 = path[0], path[-1]
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    u = seg / max(seg[-1], 1e-9)
    b0, b1, b2, b3 = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u ** 2, u ** 3
    base = (b0 + b1)[:, None] * e0 + (b2 + b3)[:, None] * e1
    a_col = (b1[:, None] * t0).ravel()
    b_col = (-b2[:, None] * t1).ravel()
    sol, *_ = np.linalg.lstsq(np.stack([a_col, b_col], axis=1), (path - base).ravel(), rcond=None)
    chord = max(float(np.linalg.norm(e1 - e0)), 1.0)
    a, b = (float(np.clip(v, 0.05 * chord, 1.5 * chord)) for v in sol)
    curve = _bez(e0, e0 + a * t0, e1 - b * t1, e1, np.linspace(0, 1, 64))
    err = float(np.max(np.min(np.linalg.norm(path[:, None, :] - curve[None, :, :], axis=2), axis=1)))
    return a, b, err


def _frame(e0: np.ndarray, e1: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    ch = e1 - e0
    c = max(float(np.linalg.norm(ch)), 1e-6)
    ex = ch / c
    return ex, np.array([-ex[1], ex[0]]), c


def _rot(v: np.ndarray, deg: float) -> np.ndarray:
    a = math.radians(deg)
    return np.array([v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a)])


def _signed(a: np.ndarray, b: np.ndarray) -> float:
    """The angle from *a* to *b*, degrees."""
    return math.degrees(math.atan2(a[0] * b[1] - a[1] * b[0], float(a @ b)))


def tile_dark(g: np.ndarray, fit: tuple[Any, ...], dark_ground: bool) -> np.ndarray:
    """The darkness of grey *g* against a tile's own prediction (*fit*: tile, lattice, centre, gain, offset as
    `r2.tile_refit` gives them, in *g*'s pixels): on a tone a line is what is darker than the tile there, and the
    tone's dots are no line."""
    tl, v, c, gain, off = fit[:5]
    hh, ww = g.shape
    ys, xs = np.mgrid[0:hh, 0:ww]
    pred = (gain * r2.tile_predict(tl, v, c, xs.ravel(), ys.ravel()) + off).reshape(hh, ww).astype(np.float32)
    return np.maximum(g - pred, 0) if dark_ground else np.maximum(pred - g, 0)


def connections(after_l: np.ndarray, hole: np.ndarray, stubs: list[dict[str, float]], dark_ground: bool,
                d: np.ndarray | None = None) -> list[dict[str, Any]]:
    """What the writer's erase *after_l* (grey, its crop at 1.0) makes of the lines at *stubs* round *hole*: the
    stubs its lines join (the shortest skeleton path between them inside the hole and a little round it, at most
    `PAIR_SLACK` times the chord), else where a stub's line ends in the hole. Each connection: the stubs (i, k; k -1
    for an end), its curve as tangent lengths over the chord (a, b), one inner point in the chord's frame with its
    tangent's angle when one cubic misses the path by more than `FIT_ERR` px, and an end's place in the stub's own
    frame."""
    if not stubs:
        return []
    _d, _keep, skel = find_lines(after_l, dark_ground, 1.0, d)
    sk = skel & lb.grow(hole, int(STUB_IN + STUB_OUT) + 1)
    pts = np.argwhere(sk)
    if not len(pts):
        return []
    starts, trees = [], []
    for st in stubs:
        q = np.array([st["y"], st["x"]])
        j = int(np.argmin(np.linalg.norm(pts + 0.5 - q, axis=1)))
        ok = float(np.linalg.norm(pts[j] + 0.5 - q)) <= 4.0
        starts.append(tuple(pts[j]) if ok else None)
        trees.append(_bfs(sk, tuple(pts[j])) if ok else None)
    cands = []
    for i in range(len(stubs)):
        for k in range(i + 1, len(stubs)):
            if trees[i] is None or starts[k] is None:
                continue
            length = float(trees[i][0][starts[k]])
            chord = math.hypot(stubs[i]["x"] - stubs[k]["x"], stubs[i]["y"] - stubs[k]["y"])
            if np.isfinite(length) and chord > 2 and length <= PAIR_SLACK * chord + 6:
                cands.append((length / chord, i, k))
    used: set[int] = set()
    out = []
    for _c, i, k in sorted(cands):
        if i in used or k in used:
            continue
        used |= {i, k}
        path = _path(trees[i][1], starts[i], starts[k])
        out.append(_shape(path, stubs[i], stubs[k]) | {"i": i, "k": k})
    inside = cv2.distanceTransform(hole.astype(np.uint8), cv2.DIST_L2, 3)
    for i, st in enumerate(stubs):
        if i in used or trees[i] is None:
            continue
        dist = np.where(np.isfinite(trees[i][0]) & (inside >= 1.0), trees[i][0], -1)
        y, x = np.unravel_index(int(np.argmax(dist)), dist.shape)
        if dist[y, x] < 3:
            continue
        path = _path(trees[i][1], starts[i], (int(y), int(x)))
        out.append(_shape(path, st, None) | {"i": i, "k": -1})
    return out


def _shape(path: np.ndarray, s0: dict[str, float], s1: dict[str, float] | None) -> dict[str, Any]:
    e0 = np.array([s0["x"], s0["y"]])
    t0 = np.array([s0["dx"], s0["dy"]])
    path = np.vstack([e0, path])
    if s1 is not None:
        e1 = np.array([s1["x"], s1["y"]])
        t1 = -np.array([s1["dx"], s1["dy"]])
        path = np.vstack([path, e1])
    else:
        e1 = path[-1]
        t1 = _unit(path[-1] - path[max(0, len(path) - 5)])
    ex, ey, chord = _frame(e0, e1)
    a, b, err = fit_hermite(path, t0, t1)
    conn: dict[str, Any] = {"k": -1 if s1 is None else 0, "a": a / chord, "b": b / chord, "err": err,
                            "len": float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())}
    if s1 is None:
        conn["end"] = [float((e1 - e0) @ t0), float((e1 - e0) @ np.array([-t0[1], t0[0]])), _signed(t0, t1)]
    if err > FIT_ERR and len(path) >= 12:
        m = len(path) // 2
        pm = path[m]
        tm = _unit(path[min(len(path) - 1, m + 2)] - path[max(0, m - 2)])
        a1, b1, e_1 = fit_hermite(path[:m + 1], t0, tm)
        a2, b2, e_2 = fit_hermite(path[m:], tm, t1)
        conn["mid"] = [float((pm - e0) @ ex / chord), float((pm - e0) @ ey / chord), _signed(ex, tm),
                       a1 / chord, b1 / chord, a2 / chord, b2 / chord]
        conn["err"] = max(e_1, e_2)
    return conn


# ------------------------------------------------------------------ the reader: shift, match, draw
def stub_shift(stored: list[dict[str, float]], found: list[dict[str, float]], reach: float, s: float
               ) -> tuple[np.ndarray, int, bool]:
    """The shift of the content the stubs agree on: each stored stub (placed) and each found one of a like direction
    and width vote for every shift that puts the found stub on the stored stub's line (a line in the shift's plane,
    within *reach* px); the peak of the votes, smoothed. Returns the shift, the votes at the peak and whether lines
    of two directions 20 degrees or more apart meet there (else only the shift across the lines is known, and the
    one along them is the box's)."""
    step = 0.5
    n = int(math.ceil(reach / step))
    acc = np.zeros((2 * n + 1, 2 * n + 1), np.float32)
    votes: list[tuple[np.ndarray, np.ndarray]] = []
    for a in stored:
        pa, da = np.array([a["x"], a["y"]]), np.array([a["dx"], a["dy"]])
        for b in found:
            db = np.array([b["dx"], b["dy"]])
            if _angle(da, db) > STUB_ANGLE or not 0.4 <= b["w"] / max(a["w"], 0.1) <= 2.5:
                continue
            delta = np.array([b["x"], b["y"]]) - pa
            line = np.zeros_like(acc, np.uint8)
            p_a = delta - da * 3 * reach
            p_b = delta + da * 3 * reach
            cv2.line(line, tuple(int(round(v / step + n)) for v in p_a), tuple(int(round(v / step + n)) for v in p_b),
                     1, 1, cv2.LINE_8)
            acc += line
            votes.append((delta, da))
    if not votes:
        return np.zeros(2), 0, False
    sm = cv2.GaussianBlur(acc, (0, 0), max(1.0, s) / step)
    peak = float(sm.max())
    ys, xs = np.nonzero(sm >= 0.95 * peak)
    # (on a ridge - lines of one direction only - the point of it nearest the box's own place)
    j = int(np.argmin((ys - n) ** 2 + (xs - n) ** 2))
    shift = np.array([(xs[j] - n) * step, (ys[j] - n) * step])
    near = [da for delta, da in votes if abs(cross2(da, delta - shift)) <= STUB_TOL * max(s, 1.0)]
    two = any(_angle(u, v) >= 20 and _angle(u, -v) >= 20 for u in near for v in near)
    return shift, int(round(float(acc[ys[j], xs[j]]))), two


def match_stubs(stored: list[dict[str, float]], found: list[dict[str, float]], shift: np.ndarray, s: float
                ) -> dict[int, int]:
    """Each stored stub (placed, then shifted) to the found stub nearest its line, of a like direction, within
    `STUB_TOL` px (scaled) of it and `STUB_OUT` px along it; one found stub to one stored at most, nearest first."""
    pairs = []
    for i, a in enumerate(stored):
        pa, da = np.array([a["x"], a["y"]]) + shift, np.array([a["dx"], a["dy"]])
        for j, b in enumerate(found):
            if _angle(da, np.array([b["dx"], b["dy"]])) > STUB_ANGLE:
                continue
            v = np.array([b["x"], b["y"]]) - pa
            across, along = abs(cross2(da, v)), abs(float(v @ da))
            if across <= STUB_TOL * max(s, 1.0) + 0.5 * b["w"] and along <= STUB_OUT * max(s, 1.0):
                pairs.append((across + 0.2 * along, i, j))
    out: dict[int, int] = {}
    taken: set[int] = set()
    for _c, i, j in sorted(pairs):
        if i not in out and j not in taken:
            out[i] = j
            taken.add(j)
    return out


def _hermite_len(e0: np.ndarray, t0: np.ndarray, e1: np.ndarray, t1: np.ndarray) -> tuple[float, float]:
    """Tangent lengths that join two ends by position and direction alone: a third of the chord, longer as the
    tangent turns from the chord (2 / (1 + cos))."""
    ch = e1 - e0
    c = max(float(np.linalg.norm(ch)), 1e-6)
    a = c / 3 * 2 / (1 + max(0.0, float(_unit(ch) @ t0)))
    b = c / 3 * 2 / (1 + max(0.0, float(_unit(ch) @ t1)))
    return min(a, c), min(b, c)


def reader_pairs(found: list[dict[str, float]]) -> list[tuple[int, int]]:
    """The reader's own pairing of its stubs, with nothing from the file: two stubs whose directions both lie within
    `JOIN_ANGLE` of the chord between them (one in, the other out) and whose widths are alike, best first."""
    cands = []
    for i, a in enumerate(found):
        for k, b in enumerate(found):
            if k <= i:
                continue
            ch = np.array([b["x"] - a["x"], b["y"] - a["y"]])
            if np.linalg.norm(ch) < 3:
                continue
            ang = max(_angle(np.array([a["dx"], a["dy"]]), ch), _angle(-np.array([b["dx"], b["dy"]]), ch))
            if ang <= JOIN_ANGLE and 0.5 <= a["w"] / max(b["w"], 0.1) <= 2.0:
                cands.append((ang, i, k))
    used: set[int] = set()
    out = []
    for _a, i, k in sorted(cands):
        if i not in used and k not in used:
            used |= {i, k}
            out.append((i, k))
    return out


def curves(stored: list[dict[str, float]], conns: list[dict[str, Any]], found: list[dict[str, float]],
           match: dict[int, int], shift: np.ndarray, s: float, mode: str, pairs: list[tuple[int, int]] | None = None
           ) -> list[tuple[np.ndarray, float, float, float]]:
    """The reader's lines in the hole: (polyline, width at its start, at its end, grey), px of its crop. *mode*
    "traced": the writer's curve shape between the reader's own stubs (ends and tangents snapped, the inner point
    carried by the chord's frame); "joined": the writer's pairs joined by the reader's stubs' position and direction
    alone; "paired": the reader's own *pairs*. A stored stub left unmatched keeps its own place (shifted), direction,
    width and grey (*stored* is placed and scaled already)."""
    def end(i: int) -> tuple[np.ndarray, np.ndarray, float, float]:
        if i in match:
            b = found[match[i]]
            return np.array([b["x"], b["y"]]), _unit(np.array([b["dx"], b["dy"]])), b["w"], b["grey"]
        a = stored[i]
        return np.array([a["x"], a["y"]]) + shift, np.array([a["dx"], a["dy"]]), a["w"], a["grey"]

    out = []
    if mode == "paired":
        for i, k in pairs or []:
            a, b = found[i], found[k]
            e0, t0 = np.array([a["x"], a["y"]]), _unit(np.array([a["dx"], a["dy"]]))
            e1, t1 = np.array([b["x"], b["y"]]), -_unit(np.array([b["dx"], b["dy"]]))
            la, lb_ = _hermite_len(e0, t0, e1, t1)
            out.append((_sample([(e0, e0 + la * t0, e1 - lb_ * t1, e1)]), a["w"], b["w"], (a["grey"] + b["grey"]) / 2))
        return out
    for c in conns:
        e0, t0, w0, g0 = end(c["i"])
        if c["k"] >= 0:
            e1, t1, w1, g1 = end(c["k"])
            t1 = -t1
        else:
            along, across, ang = c["end"]
            e1 = e0 + (along * t0 + across * np.array([-t0[1], t0[0]])) * s
            t1, w1, g1 = _rot(t0, ang), w0 * 0.6, g0
        ex, ey, chord = _frame(e0, e1)
        if mode == "joined":
            la, lb_ = _hermite_len(e0, t0, e1, t1)
            segs = [(e0, e0 + la * t0, e1 - lb_ * t1, e1)]
        elif "mid" in c:
            ma, mc, mang, a1, b1, a2, b2 = c["mid"]
            pm = e0 + (ma * ex + mc * ey) * chord
            tm = _rot(ex, mang)
            segs = [(e0, e0 + a1 * chord * t0, pm - b1 * chord * tm, pm), (pm, pm + a2 * chord * tm,
                                                                          e1 - b2 * chord * t1, e1)]
        else:
            segs = [(e0, e0 + c["a"] * chord * t0, e1 - c["b"] * chord * t1, e1)]
        out.append((_sample(segs), w0, w1, (g0 + g1) / 2))
    return out


def _sample(segs: list[tuple[np.ndarray, ...]]) -> np.ndarray:
    pts = []
    for p0, p1, p2, p3 in segs:
        n = int(np.clip(np.linalg.norm(p3 - p0) / 1.0, 4, 200))
        pts.append(_bez(p0, p1, p2, p3, np.linspace(0, 1, n + 1))[(1 if pts else 0):])
    return np.vstack(pts)


def outline_d(poly: np.ndarray, w0: float, w1: float) -> str:
    """A line of varying width as a filled outline (an SVG path's d, px): the polyline offset by half the width each
    side, the width going from *w0* to *w1*, the ends square."""
    if len(poly) < 2:
        return ""
    t = np.gradient(poly, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    nrm = np.stack([-t[:, 1], t[:, 0]], axis=1)
    half = (w0 + (w1 - w0) * np.linspace(0, 1, len(poly)))[:, None] / 2
    ring = np.vstack([poly + nrm * half, (poly - nrm * half)[::-1]])
    return "M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in ring) + " Z"


def lines_svg(ww: int, hh: int, lines: list[tuple[np.ndarray, float, float, float]], ground: float | None = None
              ) -> bytes:
    """The reader's line layer as SVG (px of its crop): a flat ground (or none) and each line a filled outline in
    its grey (lines of one grey level one path)."""
    body = [f'<rect width="{ww}" height="{hh}" fill="{r2.grey_hex(ground)}"/>'] if ground is not None else []
    by_grey: dict[str, list[str]] = collections.defaultdict(list)
    for p, a, b, grey in lines:
        d = outline_d(p, max(0.3, a), max(0.3, b))
        if d:
            by_grey[r2.grey_hex(grey)].append(d)
    for fill, ds in by_grey.items():
        body.append(f'<path fill="{fill}" d="{" ".join(ds)}"/>')
    return r2.svg_doc(ww, hh, [], body)


def stub_record(stubs: list[dict[str, float]], conns: list[dict[str, Any]], unit: float, curve: bool) -> bytes:
    """What the file holds beside the layer for the stubs (compact JSON, units of the page's height / 10000): each
    stub's place, direction (degrees), width and grey; each connection's stubs, an end's place in its stub's frame
    and angle, and with *curve* the curve's tangent lengths over the chord and its inner point."""
    def conn(c: dict[str, Any]) -> list[Any]:
        row: list[Any] = [c["i"], c["k"]]
        if "end" in c:
            row += [round(c["end"][0] / unit, 1), round(c["end"][1] / unit, 1), round(c["end"][2])]
        if curve:
            row += [round(c["a"], 2), round(c["b"], 2)] + [round(v, 2) for v in c.get("mid", [])]
        return row

    rec = {"s": [[round(st["x"] / unit, 1), round(st["y"] / unit, 1),
                  round(math.degrees(math.atan2(st["dy"], st["dx"]))), round(st["w"] / unit, 1),
                  int(round(st["grey"]))] for st in stubs],
           "c": [conn(c) for c in conns]}
    return json.dumps(rec, separators=(",", ":")).encode("ascii")


# ------------------------------------------------------------------ truth: lettering planted on lines and busy drawing
def scan_lines(g: np.ndarray, taken: np.ndarray, lines: tuple[np.ndarray, ...]
               ) -> list[tuple[str, int, int, dict[str, float]]]:
    """Squares of `lb.PLANT_WIN` px of the grey page *g* (none touching *taken*, the lettering) whose middle
    60 px hold lines: line art on light paper (2 to 20 % of the square lines, its 60th percentile 200 or lighter,
    no dots) or busy drawing (more than 20 % lines, 150 px of skeleton in the middle). With the middle's tags: the
    lines' median width (px), how many skeleton pieces cross its border (a bundle from 5), how many of those end 8 px
    or more inside it, the skeleton's length. *lines* is `find_lines` of the page."""
    win, step, mid0, mid1 = lb.PLANT_WIN, lb.PLANT_STEP, 26, 86
    _d, keep, skel = lines
    dt = cv2.distanceTransform(keep.astype(np.uint8), cv2.DIST_L2, 3)
    nb = sum(np.roll(np.roll(skel, a, 0), b, 1).astype(np.int32) for a, b in r2.N8)
    ends = skel & (nb == 1)
    out = []
    used = np.zeros(g.shape, bool)
    h, w = g.shape
    for y0 in range(0, h - win + 1, step):
        for x0 in range(0, w - win + 1, step):
            sl = (slice(y0, y0 + win), slice(x0, x0 + win))
            if taken[sl].any() or used[sl].any():
                continue
            kw = keep[sl]
            share = float(kw.mean())
            p60 = float(np.percentile(g[sl], 60))
            if share < 0.02:
                continue
            _n, _lab, stats, _c = cv2.connectedComponentsWithStats(kw.astype(np.uint8), connectivity=8)
            if stats[1:, cv2.CC_STAT_AREA][stats[1:, cv2.CC_STAT_AREA] < 10].sum() > 0.4 * kw.sum():
                continue  # (dots: a tone)
            msl = (slice(y0 + mid0, y0 + mid1), slice(x0 + mid0, x0 + mid1))
            sk = skel[msl]
            length = int(sk.sum())
            _nc, lc = cv2.connectedComponents(sk.astype(np.uint8), connectivity=8)
            border = np.zeros(sk.shape, bool)
            border[[0, -1], :] = True
            border[:, [0, -1]] = True
            crossing = set(np.unique(lc[border & sk])) - {0}
            inner = np.zeros(sk.shape, bool)
            inner[8:-8, 8:-8] = True
            ending = set(np.unique(lc[ends[msl] & inner])) & crossing
            if share <= 0.2 and p60 >= 200 and length >= 30 and crossing:
                kind = "lines"
            elif share > 0.2 and p60 >= 160 and length >= 150:
                kind = "busy"
            else:
                continue
            wd = 2 * dt[msl][sk] - 1
            out.append((kind, x0, y0, {"width": float(np.median(wd)) if wd.size else 0.0,
                                       "crossing": float(len(crossing)), "ends": float(len(ending)),
                                       "length": float(length)}))
            used[sl] = True
    return out


def line_tag(t: dict[str, float], bundle: int = 5) -> str:
    if t["crossing"] >= bundle:
        return "bundle"
    if t["ends"] >= 1:
        return "ends inside"
    if t["width"] < 1.6:
        return "thin"
    if t["width"] >= 3.0:
        return "thick"
    return "plain"


SEAT_LEAST = 8  # px of line skeleton a planted mask's grown hole must hold
SEAT_REACH = lb.GROW  # (the grown hole round the mask, px)


def seat(lines: tuple[np.ndarray, ...], wx: int, wy: int, sm: np.ndarray
         ) -> tuple[int, int, dict[str, float]] | None:
    """Where in the square at (*wx*, *wy*) the lettering mask *sm* goes: the place, 8 px or more inside the square,
    whose grown hole holds the most line skeleton of the page's lines (*lines*, `find_lines`), nearest the middle
    among equals; None under `SEAT_LEAST` px. With the tags of the lines the hole itself meets (for line art): their
    median width, how many skeleton pieces cross from the hole to 6 px round it (a bundle from 4), how many of
    those end in the hole, the skeleton's length in it."""
    _d, keep, skel = lines
    win, r, mh, mw = lb.PLANT_WIN, SEAT_REACH, sm.shape[0], sm.shape[1]
    if mh > win - 16 or mw > win - 16:
        return None
    kern = lb.grow(np.pad(sm, r), r).astype(np.float32)
    sk = np.zeros((win + 2 * r, win + 2 * r), np.float32)
    sk[r:r + win, r:r + win] = skel[wy:wy + win, wx:wx + win]
    score = cv2.filter2D(sk, -1, kern, anchor=(0, 0), borderType=cv2.BORDER_CONSTANT)
    # (score[oy, ox]: the skeleton under the grown mask whose padded corner lies at (oy, ox) of the padded square,
    # i.e. the mask's corner at (oy, ox) of the square)
    sub = score[8:win - 8 - mh + 1, 8:win - 8 - mw + 1]
    top = float(sub.max())
    if top < SEAT_LEAST:
        return None
    oys, oxs = np.arange(sub.shape[0]) + 8, np.arange(sub.shape[1]) + 8
    far = (oys[:, None] - (win - mh) / 2) ** 2 + (oxs[None, :] - (win - mw) / 2) ** 2
    j = int(np.argmin(np.where(sub >= top - 1e-3, far, np.inf)))
    oy, ox = int(oys[j // sub.shape[1]]), int(oxs[j % sub.shape[1]])
    hole = np.zeros(skel.shape, bool)
    hole[wy + oy:wy + oy + mh, wx + ox:wx + ox + mw] = sm
    big = lb.grow(hole, r)
    ring = lb.grow(big, 6) & ~big
    _n, lab = cv2.connectedComponents((skel & lb.grow(big, 6)).astype(np.uint8), connectivity=8)
    crossing = (set(np.unique(lab[skel & big])) & set(np.unique(lab[skel & ring]))) - {0}
    nb = sum(np.roll(np.roll(skel, a, 0), b, 1).astype(np.int32) for a, b in r2.N8)
    ending = set(np.unique(lab[skel & (nb == 1) & big])) & crossing
    dt = cv2.distanceTransform(keep.astype(np.uint8), cv2.DIST_L2, 3)
    wd = 2 * dt[skel & big] - 1
    return oy, ox, {"width": float(np.median(wd)) if wd.size else 0.0, "crossing": float(len(crossing)),
                    "ends": float(len(ending)), "length": float((skel & big).sum())}


def plant(work: Path, root: Path, out: Path) -> None:
    """`PLANT_LINES` line-art and `PLANT_BUSY` busy squares (`scan_lines`; pages in an order fixed by a seed, colour
    pages left out), each given a real lettering mask of round 1's read regions on white paper (the glyphs with the
    white round them, as round 1 planted on tones; the masks in turn) where its grown hole meets the most line
    (`seat`; a square whose hole would meet under `SEAT_LEAST` px of line is left out) and erased by LaMa; the line
    art spread over the tags of the lines the hole meets (`line_tag`, a bundle from 4 pieces) and the series in turn.
    OUT/regions.json and OUT/erase/ hold them as round 1's work folder holds its regions; the page before planting is
    the truth."""
    from taslation.render import artwork

    index1 = json.loads((work / "regions.json").read_text(encoding="utf-8"))
    pages = openmantra.load(root)
    eraser = lb.make_eraser()
    rng = np.random.default_rng(20261213)
    t0 = time.monotonic()
    taken_by_page: dict[int, list[list[int]]] = collections.defaultdict(list)
    for r in index1:
        if not r.get("planted"):
            x0, y0, x1, y1 = r["box"]
            m = lb.MARGIN
            taken_by_page[r["page"]].append([x0 + m, y0 + m, x1 - m, y1 - m])
    sources = [r for r in index1 if r["cls"] == "flat_white" and r["engine"] == "paper" and r["mask_px"] >= 300
               and not r.get("planted")]
    shapes = []
    for oi in rng.permutation(len(sources)):
        r = sources[int(oi)]
        m = np.load(work / "erase" / f"{r['rid']}.npz")["mask"].astype(bool)
        ys, xs = np.nonzero(m)
        if np.ptp(xs) + 1 <= lb.PLANT_ROOM and np.ptp(ys) + 1 <= lb.PLANT_ROOM:
            sy0, sx0, sy1, sx1 = int(ys.min()), int(xs.min()), int(ys.max()) + 1, int(xs.max()) + 1
            shapes.append((r, sy0, sx0, sy1, sx1, m[sy0:sy1, sx0:sx1]))
    # each square with its mask (in turn) seated where the grown hole meets the most line, tagged by what it meets
    found: dict[str, list[tuple[int, int, int, int, int, int, dict[str, float]]]] = collections.defaultdict(list)
    turn = 0
    for pi in rng.permutation(len(pages)):
        if len(found["lines"]) >= 8 * PLANT_LINES and len(found["busy"]) >= 8 * PLANT_BUSY:
            break
        rgb = lb.page_rgb(pages[int(pi)])
        if artwork.colour_page(rgb, (0, 0, rgb.shape[1], rgb.shape[0])):
            continue
        taken = np.zeros(rgb.shape[:2], bool)
        # (the lettering: round 1's read regions and every text box the sample set annotates)
        for x0, y0, x1, y1 in taken_by_page.get(int(pi), []) + [list(b.box) for b in pages[int(pi)].bubbles]:
            taken[max(0, y0 - 12):y1 + 12, max(0, x0 - 12):x1 + 12] = True
        g = lb.luma(rgb)
        lines = find_lines(g, False, 1.0)
        for kind, x0, y0, _tags in scan_lines(g, taken, lines):
            si = turn % len(shapes)
            turn += 1
            got = seat(lines, x0, y0, shapes[si][5])
            if got is not None:
                found[kind].append((int(pi), x0, y0, si, got[0], got[1], got[2]))
    print(f"plant: squares found and seated: lines {len(found['lines'])}, busy {len(found['busy'])}, "
          f"{time.monotonic() - t0:.0f} s", flush=True)
    picks: list[tuple[Any, ...]] = []
    for kind, want in (("lines", PLANT_LINES), ("busy", PLANT_BUSY)):
        groups: dict[tuple[str, str], list[Any]] = collections.defaultdict(list)
        for c in found[kind]:
            groups[(line_tag(c[6], 4) if kind == "lines" else "busy", pages[c[0]].series)].append(c)
        for v in groups.values():
            rng.shuffle(v)
        tags = sorted({k[0] for k in groups})
        series = sorted({k[1] for k in groups})
        got = 0
        while got < want and any(groups.values()):
            for se in series:
                for tg in tags:
                    if groups.get((tg, se)) and got < want:
                        picks.append((kind,) + tuple(groups[(tg, se)].pop()))
                        got += 1
    (out / "erase").mkdir(parents=True, exist_ok=True)
    index = []
    for j, (aim, pi, wx, wy, si, oy, ox, tags) in enumerate(picks):
        page = pages[pi]
        rgb = lb.page_rgb(page)
        src, sy0, sx0, sy1, sx1, sm = shapes[si]
        data = np.load(work / "erase" / f"{src['rid']}.npz")
        spx = data["before"][sy0:sy1, sx0:sx1]
        mh, mw = sm.shape
        py0, px0 = wy + oy, wx + ox
        rgb[py0:py0 + mh, px0:px0 + mw][sm] = spx[sm]
        hole = np.zeros(rgb.shape[:2], bool)
        hole[py0:py0 + mh, px0:px0 + mw] = sm
        done, used = lb.ideal_fill(rgb, hole, "lama", eraser)
        x0, y0, x1, y1 = lb.crop_box(hole)
        cls_read, feats = lb.classify(lb.luma(rgb), hole)
        rid = f"plant3-{page.series[:4]}-{page.index:03d}-{j:02d}"
        np.savez_compressed(out / "erase" / f"{rid}.npz", before=rgb[y0:y1, x0:x1], after=done[y0:y1, x0:x1],
                            mask=hole[y0:y1, x0:x1], plant_px=rgb[wy:wy + lb.PLANT_WIN, wx:wx + lb.PLANT_WIN],
                            plant_box=np.array([wx, wy, wx + lb.PLANT_WIN, wy + lb.PLANT_WIN]))
        index.append({"rid": rid, "page": int(pi), "series": page.series, "pidx": page.index, "box": [x0, y0, x1, y1],
                      "page_size": [int(rgb.shape[1]), int(rgb.shape[0])], "kind": "planted", "status": "",
                      "read": False, "dark": False, "engine": used, "cls": aim, "cls_read": cls_read, "feats": feats,
                      "mask_px": int(hole.sum()), "planted": True, "aim": aim, "source": src["rid"], "tags": tags,
                      "tag": line_tag(tags, 4) if aim == "lines" else "busy"})
        print(f"  {rid} {aim} {index[-1]['tag']} {time.monotonic() - t0:.0f} s", flush=True)
    (out / "regions.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    print("plant: " + ", ".join(f"{k[0]}/{k[1]} {v}" for k, v in
                                sorted(collections.Counter((r["aim"], r["tag"]) for r in index).items())))


# ------------------------------------------------------------------ 1: registration on line art
def disc(n: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(1, n), max(1, n)))


def stroke_width(w: Any) -> float:
    """The lettering's stroke width (writer px): twice the median distance to its edge on the glyphs' skeleton, less
    one (0 where the region has no lettering to measure)."""
    if w.letters is None:
        return 0.0
    b = w.letters >= 0.5
    if b.sum() < 10:
        return 0.0
    dt = cv2.distanceTransform(b.astype(np.uint8), cv2.DIST_L2, 3)
    sk = r2.thin(b)
    return max(1.0, 2 * float(np.median(dt[sk])) - 1) if sk.any() else 0.0


def stroke_keep(win: np.ndarray, t_box: np.ndarray, r: int, width: float) -> np.ndarray:
    """The pixels of the (unblurred) window's ink whose strokes are about the lettering's *width* wide: what an
    opening by a disc of 0.6 of the width leaves, less what one of 1.8 of it leaves (thinner lines of the drawing
    and its solid parts gone)."""
    b = (r2.deviation(win, t_box, r) >= 0.4).astype(np.uint8)
    lo = int(round(0.6 * width))
    hi = max(lo + 2, int(round(1.8 * width)))
    kept = cv2.morphologyEx(b, cv2.MORPH_OPEN, disc(lo)) if lo >= 2 else b
    solid = cv2.dilate(cv2.morphologyEx(b, cv2.MORPH_OPEN, disc(hi)), np.ones((3, 3), np.uint8))
    return (kept > 0) & (solid == 0)


def reg_t(ml: np.ndarray, tmpl: np.ndarray, mx0: int, my0: int, s: float, feature: str, stroke: float = 0.0
          ) -> dict[str, Any] | None:
    """Round 2's registration (`r2.register`) by translation alone, with the feature correlated chosen: "ink" (round
    2's: the blurred page's deviation from its ground against the blurred tight mask), "grad" (the page's gradient
    magnitude against the mask's: its edge band), "stroke" (the ink of strokes as wide as the lettering's only,
    `stroke_keep`). Returns the shift (dx, dy), the peak, its ratio to the best other peak, whether it lies on the
    search's border, and the correlation map (res, its centre r) for the score at the true place."""
    th, tw = tmpl.shape
    r = int(math.ceil(r2.REG_RANGE * ml.shape[0])) + 2
    sigma = max(1.0, 1.5 * s)
    ys, xs = np.nonzero(tmpl > 0.05)
    if not xs.size:
        return None
    mg = max(3, int(round(4 * s))) + int(math.ceil(2 * sigma))
    bx0, by0 = max(0, xs.min() - mg), max(0, ys.min() - mg)
    bx1, by1 = min(tw, xs.max() + 1 + mg), min(th, ys.max() + 1 + mg)
    e = 3 * int(math.ceil(sigma))
    pad = r + e
    big = cv2.copyMakeBorder(ml.astype(np.float32), pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    raw = big[my0 + by0:my0 + by1 + 2 * pad, mx0 + bx0:mx0 + bx1 + 2 * pad]
    win = cv2.GaussianBlur(raw, (0, 0), sigma)[e:-e, e:-e]
    t_box = tmpl[by0:by1, bx0:bx1]
    tb = cv2.GaussianBlur(tmpl.astype(np.float32), (0, 0), sigma)[by0:by1, bx0:bx1]
    if feature == "grad":
        f = np.hypot(cv2.Sobel(win, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(win, cv2.CV_32F, 0, 1, ksize=3))
        t = np.hypot(cv2.Sobel(tb, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(tb, cv2.CV_32F, 0, 1, ksize=3))
    else:
        f = r2.deviation(win, t_box, r)
        t = tb
        if feature == "stroke" and stroke > 0:
            keep = stroke_keep(raw[e:-e, e:-e], t_box, r, stroke * s).astype(np.float32)
            f = f * cv2.GaussianBlur(keep, (0, 0), sigma)
    if float(t.std()) < 1e-3 or float(f.std()) < 1e-6:
        return None
    res = cv2.matchTemplate(f.astype(np.float32), t.astype(np.float32), cv2.TM_CCOEFF_NORMED)
    y, x = np.unravel_index(int(np.argmax(res)), res.shape)
    v = float(res[y, x])
    fx = r2._sub(res[y, x - 1], v, res[y, x + 1]) if 0 < x < res.shape[1] - 1 else 0.0
    fy = r2._sub(res[y - 1, x], v, res[y + 1, x]) if 0 < y < res.shape[0] - 1 else 0.0
    level = 0.5 * (v + float(np.median(res)))
    _n, lab = cv2.connectedComponents((res >= level).astype(np.uint8), connectivity=8)
    lobe = lab == lab[y, x]
    peaks = (res >= cv2.dilate(res, np.ones((5, 5), np.uint8))) & ~lobe
    second = float(res[peaks].max()) if peaks.any() else float(np.median(res))
    edge = not (0 < x < res.shape[1] - 1 and 0 < y < res.shape[0] - 1)
    return {"dx": x + fx - r, "dy": y + fy - r, "ncc": v, "ratio": 0.0 if edge else v / max(second, 1e-3),
            "edge": edge, "res": res, "r": r}


def sure(reg: dict[str, Any] | None, ncc: float = r2.REG_NCC, ratio: float = r2.REG_RATIO) -> bool:
    return reg is not None and not reg.get("edge") and reg["ncc"] >= ncc and reg["ratio"] >= ratio


def at_res(reg: dict[str, Any], t: np.ndarray) -> float:
    """The correlation of *reg*'s map at shift *t* (bilinear; nan off the map)."""
    res, r = reg["res"], reg["r"]
    x, y = r + float(t[0]), r + float(t[1])
    if not (0 <= x <= res.shape[1] - 1 and 0 <= y <= res.shape[0] - 1):
        return float("nan")
    x0_, y0_ = min(int(x), res.shape[1] - 2), min(int(y), res.shape[0] - 2)
    fx, fy = x - x0_, y - y0_
    p = res[y0_:y0_ + 2, x0_:x0_ + 2]
    return float(p[0, 0] * (1 - fx) * (1 - fy) + p[0, 1] * fx * (1 - fy) + p[1, 0] * (1 - fx) * fy + p[1, 1] * fx * fy)


# ------------------------------------------------------------------ 0: the line measure against the truth
def hysteresis(d: np.ndarray, lo: float, hi: float) -> np.ndarray:
    n, lab = cv2.connectedComponents((d >= lo).astype(np.uint8), connectivity=8)
    core = np.zeros(n, bool)
    core[np.unique(lab[d >= hi])] = True
    core[0] = False
    return core[lab]


TRUE_LO, TRUE_HI = 20.0, 35.0  # grey levels of darkness of a true line (lower than the finder's: the truth is generous)


def line_ref(ref_l: np.ndarray, hole: np.ndarray, s: float, dark: bool) -> dict[str, Any]:
    """The true lines of grey *ref_l* (the page before planting, at the master's resolution) in *hole*: the
    skeleton of what is `TRUE_LO` levels or more darker than the ground closed over 13 px (scaled), joined to
    `TRUE_HI`, cut to the hole, in pieces of 3 px (scaled) or more; for each its peak darkness, its darkness
    integrated over the pixels nearest it, and whether it crosses the hole (two places on the hole's edge) or
    ends in it."""
    d = tophat(ref_l, dark, s, 6.0)
    keep = hysteresis(d, TRUE_LO, TRUE_HI)
    skel_all = r2.thin(keep)
    n, lab = cv2.connectedComponents((skel_all & hole).astype(np.uint8), connectivity=8)
    size = np.bincount(lab.ravel(), minlength=n)
    ok = size >= max(3.0, 3 * s)
    ok[0] = False
    lab = np.where(ok[lab], lab, 0)
    rf = max(1, int(round(1.5 * s)))
    dmax = cv2.dilate(d, disc(2 * rf + 1))
    sk = lab > 0
    dist, lbl = cv2.distanceTransformWithLabels((~sk).astype(np.uint8), cv2.DIST_L2, 5,
                                                labelType=cv2.DIST_LABEL_PIXEL)
    comp = np.zeros(int(lbl.max()) + 1, np.int32)
    comp[lbl[sk]] = lab[sk]
    near = np.where((dist <= max(2.5, 2.5 * s)) & lb.grow(hole, 1), comp[lbl], 0)
    edge = hole & (lb.inside_dist(hole) <= max(2.0, 2 * s))
    lines = []
    for i in np.unique(lab[sk]):
        li = lab == i
        g_t = float(np.median(dmax[li]))
        _m, eb = cv2.connectedComponents((li & edge).astype(np.uint8), connectivity=8)
        lines.append({"i": int(i), "px": int(li.sum()), "g": g_t, "W": float(d[near == i].sum()),
                      "touch": int(_m - 1)})
    return {"d": d, "lab": lab, "near": near, "lines": lines, "skel_all": skel_all, "s": s, "dark": dark,
            "hole": hole, "dmax": dmax, "rf": rf,
            "far": cv2.distanceTransform((~skel_all).astype(np.uint8), cv2.DIST_L2, 3)}


def line_measure(ref: dict[str, Any], cand_l: np.ndarray) -> dict[str, float]:
    """Each true line of *ref* against the candidate's grey *cand_l*: a pixel of its skeleton is found where the
    candidate's darkness within 1.5 px (scaled) reaches half the truth's there (and 10 levels); the line is found
    with 80 % of it. Per line: the median distance of the found pixels to the candidate's own skeleton (page px),
    the width error (the equivalent width, integrated darkness over peak darkness, relative), the peak darkness's
    error (levels, + darker), the breaks (unfound runs of 2 px or more, scaled). Summed: the found share (pixels),
    the lines found, the medians, the breaks per line, and the candidate's skeleton in the hole farther than 3 px
    (scaled) from any true line (page px: lines made up)."""
    s, hole = ref["s"], ref["hole"]
    dc = tophat(cand_l, ref["dark"], s, 6.0)
    dcmax = cv2.dilate(dc, disc(2 * ref["rf"] + 1))
    skel_c = r2.thin(hysteresis(dc, TRUE_LO, TRUE_HI))
    dist_c = cv2.distanceTransform((~skel_c).astype(np.uint8), cv2.DIST_L2, 3)
    lab, near = ref["lab"], ref["near"]
    found_all = (dcmax >= np.maximum(10.0, 0.5 * ref["dmax"])) & (lab > 0)
    nb, blab = cv2.connectedComponents(((lab > 0) & ~found_all).astype(np.uint8), connectivity=8)
    bsize = np.bincount(blab.ravel(), minlength=nb)
    big = bsize >= max(2.0, 2 * s)
    big[0] = False
    px = fpx = 0
    per = []
    for ln in ref["lines"]:
        li = lab == ln["i"]
        f = found_all[li]
        share = float(f.mean())
        px += ln["px"]
        fpx += int(f.sum())
        g_c = float(np.median(dcmax[li]))
        w_t = ln["W"] / max(ln["g"], 1.0)
        w_c = float(dc[near == ln["i"]].sum()) / max(g_c, 1.0)
        per.append({"share": share, "found": share >= 0.8,
                    "centre": float(np.median(dist_c[li][f])) / s if f.any() else float("nan"),
                    "width": w_c / max(w_t, 1e-6) - 1 if g_c >= 10 else float("nan"), "grey": g_c - ln["g"],
                    "breaks": int(big[np.unique(blab[li & (blab > 0)])].sum()), "touch": ln["touch"]})
    extra = skel_c & hole & (lb.inside_dist(hole) >= max(2.0, 2 * s)) & (ref["far"] > max(3.0, 3 * s))
    out: dict[str, float] = {"n_lines": float(len(per)), "line_px": float(px), "extra": float(extra.sum()) / s}
    if per:
        out.update({"found_share": fpx / max(px, 1), "lines_found": float(np.mean([p["found"] for p in per])),
                    "centre": lb.q([p["centre"] for p in per], 50),
                    "width_abs": lb.q([abs(p["width"]) for p in per if np.isfinite(p["width"])], 50),
                    "width_bias": lb.q([p["width"] for p in per], 50),
                    "grey_abs": lb.q([abs(p["grey"]) for p in per], 50),
                    "grey_bias": lb.q([p["grey"] for p in per], 50),
                    "breaks": float(np.mean([p["breaks"] for p in per]))})
        cross = [p["found"] for p in per if p["touch"] >= 2]
        ends = [p["found"] for p in per if p["touch"] == 1]
        out["found_cross"] = float(np.mean(cross)) if cross else float("nan")
        out["found_end"] = float(np.mean(ends)) if ends else float("nan")
        out["n_cross"], out["n_end"] = float(len(cross)), float(len(ends))
    return out


# ------------------------------------------------------------------ 3: the line finders on the truth
def along_edge(d: np.ndarray, hole: np.ndarray) -> np.ndarray:
    """Pixels within 3 px of the hole's edge (either side) where a line runs along the edge: the line's direction
    (across the darkness's gradient, a structure tensor over 2 px) at a cosine under `STUB_ALONG` to the edge's
    normal."""
    dd = cv2.GaussianBlur(d.astype(np.float32), (0, 0), 1.0)
    gx, gy = cv2.Sobel(dd, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(dd, cv2.CV_32F, 0, 1, ksize=3)
    jxx, jyy, jxy = (cv2.GaussianBlur(v, (0, 0), 2.0) for v in (gx * gx, gy * gy, gx * gy))
    th = 0.5 * np.arctan2(2 * jxy, jxx - jyy)
    lx, ly = -np.sin(th), np.cos(th)
    sd = lb.inside_dist(hole).astype(np.float32) - cv2.distanceTransform((~hole).astype(np.uint8), cv2.DIST_L2, 3)
    sd = cv2.GaussianBlur(sd, (0, 0), 1.0)
    nx, ny = cv2.Sobel(sd, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(sd, cv2.CV_32F, 0, 1, ksize=3)
    nn = np.maximum(np.hypot(nx, ny), 1e-6)
    cos = np.abs(lx * nx / nn + ly * ny / nn)
    return (np.abs(sd) <= 3) & (cos < STUB_ALONG)


def finder_check(w: Any, truth_rgb: np.ndarray | None, dark: bool) -> dict[str, Any]:
    """Task 3 at 1.0: the true lines (`line_ref`'s rule) of three zones - the ring 2-24 px round the grown hole (the
    page itself), the grown hole on the page before planting (planted regions), the grown hole in the writer's
    erase (against the truth's lines there: what the erase drew, and what each finder finds of it) - and the share
    of their skeleton within 1 px of what round 1's finder (`lb.line_cov`, pieces at a coverage of 0.35) and the
    new one (`find_lines`) keep: overall, on thin lines (under 1.6 px), grey ones (peak darkness under 60 levels)
    and lines running along the hole's edge."""
    hole = w.grown_mask
    ring = lb.grow(hole, 24) & ~lb.grow(hole, 2)
    before = w.before.astype(np.float32)
    zones = [("ring", ring, before, before)]
    if truth_rgb is not None:
        zones += [("hole_truth", hole, truth_rgb, truth_rgb), ("hole_erase", hole, w.grown_after, truth_rgb)]
    out: dict[str, Any] = {}
    for name, zone, img, ref in zones:
        ref_l = lb.luma(ref)
        d_t = tophat(ref_l, dark, 1.0, 6.0)
        keep_t = hysteresis(d_t, TRUE_LO, TRUE_HI)
        sk = r2.thin(keep_t) & zone
        if sk.sum() < 3:
            out[name] = {"px": 0}
            continue
        dt = cv2.distanceTransform(keep_t.astype(np.uint8), cv2.DIST_L2, 3)
        dmax_t = cv2.dilate(d_t, disc(3))
        cats = {"all": sk, "thin": sk & (2 * dt - 1 < 1.6), "grey": sk & (dmax_t < 60),
                "along": sk & along_edge(d_t, hole)}
        img_l = lb.luma(img)
        old = lb.line_cov(img, zone, dark)[0] >= 0.35
        new = find_lines(img_l, dark, 1.0)[1] & lb.grow(zone, 1)
        near_old, near_new = lb.grow(old, 1), lb.grow(new, 1)
        res: dict[str, Any] = {"px": int(sk.sum()), "old_px": int(old.sum()), "new_px": int(new.sum())}
        if name == "hole_erase":
            drawn = cv2.dilate(tophat(img_l, dark, 1.0, 6.0), disc(3)) >= np.maximum(10.0, 0.5 * dmax_t)
            res["drawn"] = float(drawn[sk].mean())
        for c, m in cats.items():
            res[c] = {"n": int(m.sum()), "old": float(near_old[m].mean()) if m.any() else float("nan"),
                      "new": float(near_new[m].mean()) if m.any() else float("nan")}
        out[name] = res
    # round 2's own test of the erase: enough line for the line candidates (15 px at a coverage of 0.5)
    cov_old = lb.line_cov(w.grown_after, hole, dark)[0]
    out["old_enough"] = bool((cov_old >= 0.5).sum() >= 15)
    out["new_enough"] = bool((find_lines(lb.luma(w.grown_after), dark, 1.0)[1] & hole).sum() >= 15)
    return out


# ------------------------------------------------------------------ the writer's side
def writer3(w: Any, pr: dict[str, Any], page_l: np.ndarray, truth_rgb: np.ndarray | None) -> dict[str, Any]:
    """What round 3's writer stores beside round 2's: the stubs round the grown hole on its page, the connections its
    erase makes of them, the lines of the grown erase by the new finder (`lines_new`: their coverage against the
    ground closed over them, or on a tone against the tile, one level filled with their ink; on a tone the same
    paths are `tone_lines`, drawn over the tile instead of cut by it); its own registration with each feature (the
    bias and whether it is sure), the lettering's stroke width; the finder check; the records' bytes."""
    meta = w.meta
    H = meta["page_size"][1]
    unit = pr["unit"]
    dark = bool(pr["dark_ground"])
    hole = w.grown_mask
    gl = lb.luma(w.grown_after)
    gb = lb.luma(w.before)
    m0 = pr.get("tile")
    d_b = d_a = None
    if m0 is not None and meta["cls"] in ("tone", "gradient", "busy"):  # (on a tone: against the tile)
        fit = (m0["tile"], m0["v"], m0["c"], 1.0, 0.0)
        d_b, d_a = tile_dark(gb, fit, dark), tile_dark(gl, fit, dark)
    stubs = find_stubs(gb, hole, dark, 1.0, d_b)
    conns = connections(gl, hole, stubs, dark, d_a)
    d, keep, skel = find_lines(gl, dark, 1.0, d_a)
    in_hole = skel & hole
    ground = pr["flat_far"]
    lines_new: list[str] = []
    if in_hole.sum() >= 5:
        ink = float(np.median(gl[in_hole]))
        contrast = float(np.percentile(d[in_hole], 90))
        cov = np.clip(d / max(contrast, 20.0), 0, 1) * (lb.grow(keep, 1) & lb.grow(hole, 2))
        if (cov >= 0.35).sum() >= 15:
            lines_new = r2.single_paths(cov.astype(np.float32), ink, unit, r2.TOL_FINE * H)[0]
    tone_lines = lines_new if d_a is not None else []
    stroke = stroke_width(w)
    mf = w.mask.astype(np.float32)
    x0, y0 = meta["box"][:2]
    own = {f: reg_t(page_l, mf, x0, y0, 1.0, f, stroke) for f in ("ink", "grad", "stroke")}
    for v in own.values():
        if v is not None:
            v.pop("res")
    bw, bh = (meta["box"][2] - meta["box"][0]) / unit, (meta["box"][3] - meta["box"][1]) / unit
    ground_svg = r2.svg_doc(bw, bh, [], [f'<rect width="{bw:.0f}" height="{bh:.0f}" fill="{r2.grey_hex(ground)}"/>'])
    rec_curve, rec_pairs = stub_record(stubs, conns, unit, True), stub_record(stubs, conns, unit, False)
    rec_stubs = stub_record(stubs, [], unit, False)
    return {"stubs": stubs, "conns": conns, "lines_new": lines_new, "tone_lines": tone_lines, "stroke": stroke,
            "own": own, "finder": finder_check(w, truth_rgb, dark),
            "bytes": {"ground": lb.deflated(ground_svg), "curve": lb.deflated(rec_curve),
                      "pairs": lb.deflated(rec_pairs), "stubs": lb.deflated(rec_stubs),
                      "curve_raw": len(rec_curve), "numbers": len(r2.NUMBER_RE.findall(rec_curve.decode("ascii")))},
            "n_stubs": len(stubs), "n_conns": len(conns), "n_ends": sum(1 for c in conns if c["k"] < 0),
            "two_dirs": any(_angle(np.array([a["dx"], a["dy"]]), np.array([b["dx"], b["dy"]])) >= 20
                            and _angle(np.array([a["dx"], a["dy"]]), -np.array([b["dx"], b["dy"]])) >= 20
                            for a in stubs for b in stubs),
            "fit_err": [c["err"] for c in conns], "two_seg": sum(1 for c in conns if "mid" in c)}


# ------------------------------------------------------------------ the reader's side, one master
R2_KEEP = ("raster_g3_gain", "lines_fine", "lines_iso", "vector_g3", "vt_fine", "tile_refit", "busy_vec",
           "grad_stops", "ideal")
ANCHORED = ("raster_g3_gain", "lines_fine", "vt_fine", "tile_refit")  # round 2's candidates placed anew too
SHEET_REPS = ("raster_g3_gain", "lines_fine", "vt_fine", "lines_new", "stubs_traced", "stubs_joined", "stubs_paired",
              "stubs_traced_feather", "vt_fine_feather", "tile_refit", "tile_lines_max", "tile_stubs", "ground_only")


def _stub_true(st: dict[str, float], mt: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    p = r2.apply(mt, np.array([[st["x"], st["y"]]]))[0]
    return p, _unit(mt[:, :2] @ np.array([st["dx"], st["dy"]]))


def _on_line(pa: np.ndarray, da: np.ndarray, b: dict[str, float], s: float, along: float) -> bool:
    v = np.array([b["x"], b["y"]]) - pa
    return (_angle(da, np.array([b["dx"], b["dy"]])) <= STUB_ANGLE
            and abs(cross2(da, v)) <= 1.5 * max(1.0, s) + 0.5 * b["w"] and abs(float(v @ da)) <= along)


def on_master3(w: Any, pr: dict[str, Any], wr: dict[str, Any], m: lb.Master, master: np.ndarray, ml: np.ndarray,
               eraser: Any, true_m: np.ndarray | None, keep: bool
               ) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, np.ndarray]]:
    """Region *w* on master *m*: round 2's candidates (`r2.region_on_master`: placed by the box and by round 2's
    registration) and round 3's - the stubs' lines (traced, joined, paired; hard and feathered clip), the ground
    alone, the new finder's lines, the feathered vectors, a tile under uncut lines and under the stubs' lines -
    placed by the box, by round 2's registration, by the reader's best (`anchor`: the registration where trusted,
    else the stubs' shift, else the box) and at the content's true place (`true`; these two also place round 2's
    raster, lines and VTracer); each scored against the reader's own erase (round 1's seam numbers), against the
    page before planting (the true MAE, split into the error by the true lines and on the ground) and by the line
    measure (`line_measure`, against the truth where there is one, else against the reader's own erase). Returns
    the rows, the registration's and the stubs' facts, the composites of the sheets."""
    meta = w.meta
    cls = meta["cls"]
    s = m.scale
    unit = pr["unit"]
    dark = bool(pr["dark_ground"])
    rows2, regrow, tiles2 = r2.region_on_master(w, pr, m, master, ml, eraser, True, true_m)
    x0, y0, x1, y1 = meta["box"]
    mx0, my0, mx1, my1 = (int(round(v * s)) for v in (x0, y0, x1, y1))
    hh, ww = my1 - my0, mx1 - mx0
    bw, bh = (x1 - x0) / unit, (y1 - y0) / unit
    base_l, ideal_l, true_l = tiles2["original"], tiles2["ideal"], tiles2.get("truth")
    t_cov = np.clip(lb.place(w.mask.astype(np.float32), m), 0, 1)
    g_cov = np.clip(lb.place(w.grown_mask.astype(np.float32), m), 0, 1)
    mt = r2.true_matrix(m, master.shape, mx0, my0)
    g_true = r2.warp(lb.resample(w.grown_mask.astype(np.float32), s), mt) > lb.TOUCHED
    letters = np.clip(r2.warp(lb.resample(w.removed.astype(np.float32), s), mt), 0, 1)
    ident = np.array([[1, 0, 0], [0, 1, 0]], np.float64)
    ys, xs = np.nonzero(g_cov > 0.5)
    cen = np.array([xs.mean() + 0.5, ys.mean() + 0.5]) if xs.size else np.array([ww / 2, hh / 2])
    t_true = r2.apply(mt, cen[None])[0] - cen
    # round 2's registration again (its matrix; region_on_master keeps it to itself)
    own_r = pr.get("own_reg") or {"dx": 0.0, "dy": 0.0, "k": 1.0, "sure": 1.0}
    mr = r2.reg_matrix(r2.corrected(r2.register(ml, t_cov, mx0, my0, bool(meta.get("dark")), s), own_r, s),
                       (hh, ww))
    # on a tone the reader's lines are what is darker than its own refit of the stored tile
    tile = pr.get("tile") if cls in ("tone", "gradient", "busy") else None

    def refit(mat: np.ndarray, g_p: np.ndarray) -> tuple[Any, ...]:
        tring = lb.tone_ground(g_p, max(3, int(round(lb.TONE_BAND * s))))
        v_t, c_t = tile["v"] * s, r2.apply(mat, (tile["c"] * s)[None])[0]
        return r2.tile_refit(tile["tile"], v_t, c_t, base_l, tring)

    # the stubs' shift: the reader's stubs round the box's hole grown by the search's reach
    reach = r2.REG_RANGE * master.shape[0] + 2
    stored = [dict(st, x=st["x"] * s, y=st["y"] * s, w=st["w"] * s) for st in wr["stubs"]]
    g_box = g_cov > lb.TOUCHED
    found_w = []
    # (stubs are read round the hole at half its coverage: the same edge at every scale, where the hole cut at
    # `TOUCHED` grows by a part of a pixel and closes the notches the careful growth leaves round a line)
    if stored:
        d_box = tile_dark(base_l, refit(ident, g_box), dark) if tile is not None else None
        found_w = find_stubs(base_l, lb.grow(g_cov >= 0.5, int(math.ceil(reach))), dark, s, d_box)
    shift, votes, two = stub_shift(stored, found_w, reach, s) if found_w else (np.zeros(2), 0, False)
    if votes < 2:
        shift = np.zeros(2)
    mats = {"box": ident, "reg": mr if regrow["used"] else ident}
    # (the reader's best: round 2's registration where it is trusted, else the stubs' shift where two or more agree,
    # else the box; "true": the content's true place, what each layer is worth placed without error)
    mats["anchor"] = mats["reg"] if regrow["used"] else \
        np.array([[1, 0, shift[0]], [0, 1, shift[1]]], np.float64) if votes >= 2 else ident
    mats["true"] = mt.astype(np.float64)
    keep_base = find_lines(base_l, dark, s)[1]  # (the lines of the reader's page: left out of a flat ground's colour)
    # the line measure's reference and the truth's numbers
    ref = line_ref(true_l if true_l is not None else ideal_l, g_true, s, dark)
    band_t = g_true & (lb.inside_dist(g_true) <= max(2, int(round(6 * s))))
    z_line = g_true & (ref["far"] <= max(2.5, 2.5 * s))  # (the hole's pixels on or by a true line, the rest ground)

    def scores(name: str, place: str, cl: np.ndarray, a: np.ndarray | None, size: int) -> dict[str, Any]:
        row: dict[str, Any] = {"rid": meta["rid"], "cls": cls, "tag": meta.get("tag", "real"),
                               "series": meta["series"], "master": m.name, "rep": name, "place": place,
                               "planted": bool(meta.get("planted")), "bytes_z": size}
        if a is not None:
            msk = a > lb.TOUCHED
            if msk.sum() >= 10:
                row.update(lb.seam_scores(cl, ideal_l, msk))
            if letters.sum() > 1:
                row["left"] = float((letters * (1 - np.clip(a, 0, 1))).sum() / letters.sum())
        if true_l is not None and g_true.sum() >= 10:
            dd = cl - true_l
            row.update({"true_mae": float(np.abs(dd[g_true]).mean()), "true_ring": float(np.abs(dd[band_t]).mean()),
                        "true_bias": float(dd[g_true].mean())} | split(cl))
        row.update({f"L_{k}": v for k, v in line_measure(ref, cl).items()})
        return row

    def split(cl: np.ndarray) -> dict[str, float]:
        """The true MAE's sum over the hole split: on or by a true line, and on the ground."""
        if true_l is None or g_true.sum() < 10:
            return {}
        dd = np.abs(cl - true_l)
        return {"true_err_line": float(dd[z_line].sum() / g_true.sum()),
                "true_err_ground": float(dd[g_true & ~z_line].sum() / g_true.sum())}

    rows = []
    tiles: dict[str, np.ndarray] = {}
    for r in rows2:
        if r["rep"] not in R2_KEEP:
            continue
        key = r["rep"] if r["place"] in ("reg", "both") else f"{r['rep']}@box"
        img = tiles2.get(key)
        if img is None:
            continue
        r = dict(r, tag=meta.get("tag", "real")) | split(img)
        r.update({f"L_{k}": v for k, v in line_measure(ref, img).items()})
        rows.append(r)
        if keep and r["rep"] in SHEET_REPS + ("ideal",):
            tiles[r["rep"] if r["place"] == "both" else f"{r['rep']}@{r['place']}"] = img
    # round 1's raster, for its placement by the stubs
    a_w = np.where(w.mask, 1.0, np.clip((lb.inside_dist(w.grown_mask) - 0.5) / lb.GROW_RAMP, 0, 1)).astype(np.float32)
    prem = lb.place(lb.luma(w.grown_after) * a_w, m)
    alpha = np.clip(lb.place(a_w, m), 0, 1)
    colour = np.where(alpha > 1e-3, prem / np.maximum(alpha, 1e-3), base_l)
    colour = lb.luma(lb.gain_fit(np.repeat(colour[..., None], 3, axis=2), base_l, t_cov > lb.TOUCHED, s, w.grown_q))
    raster_bytes = next((r["bytes_z"] for r in rows2 if r["rep"] == "raster_g3_gain"), 0)
    b = wr["bytes"]
    vt = pr.get("vt", {}).get("vt_fine")
    vt_ok = bool(vt and vt["accepted"] and vt["n_paths"])
    vt_bytes = next((r["bytes_z"] for r in rows2 if r["rep"] == "vt_fine"), 0)
    lf_bytes = next((r["bytes_z"] for r in rows2 if r["rep"] == "lines_fine"), 0)
    stub_facts: dict[str, Any] = {}
    done: dict[str, list[dict[str, Any]]] = {}
    for place, mat in mats.items():
        same = next((p for p in done if np.allclose(mats[p], mat)), None)
        if same is not None:  # (the same placement as one measured: its rows again, round 2's placed ones too)
            have = {r["rep"] for r in done[same]}
            again = done[same] + ([r for r in rows if r["place"] == same and r["rep"] in ANCHORED
                                   and r["rep"] not in have] if place in ("anchor", "true") else [])
            rows += [dict(r, place=place) for r in again]
            if keep:
                for k in [k for k in tiles if k.endswith(f"@{same}")]:
                    tiles[k[:-len(same)] + place] = tiles[k]
            stub_facts[place] = dict(stub_facts[same])
            continue
        mine: list[dict[str, Any]] = []
        g_p_cov = np.clip(r2.warp(g_cov, mat), 0, 1)
        g_p = g_p_cov > lb.TOUCHED
        alpha_p = np.clip(r2.warp(alpha, mat), 0, 1)
        wrap = r2.svg_wrap(mat, s, unit)
        sh = r2.apply(mat, cen[None])[0] - cen
        fit = refit(mat, g_p) if tile is not None else None
        found = find_stubs(base_l, g_p_cov >= 0.5, dark, s, tile_dark(base_l, fit, dark) if fit is not None else None)
        match = match_stubs(stored, found, sh, s)
        wrong = 0
        for i, j in match.items():
            pa, da = _stub_true(stored[i], mt)
            wrong += not _on_line(pa, da, found[j], s, STUB_OUT * max(1.0, s) + float(np.linalg.norm(sh - t_true)))
        stub_facts[place] = {"n": len(stored), "found": len(found), "matched": len(match), "wrong": wrong}
        farb = lb.grow(g_p, max(3, int(round(r2.FAR_RING[1] * s)))) & ~lb.grow(g_p, max(2, int(round(r2.FAR_RING[0]
                                                                                                     * s))))
        far_g = farb & ~lb.grow(keep_base, 1)
        far_c = float(np.median(base_l[far_g])) if far_g.sum() >= 20 else \
            float(np.median(base_l[farb])) if farb.any() else 255.0
        lines_t = curves(stored, wr["conns"], found, match, sh, s, "traced")
        lines_j = curves(stored, wr["conns"], found, match, sh, s, "joined")
        lines_p = curves(stored, wr["conns"], found, match, sh, s, "paired", reader_pairs(found))
        anchor_b = b["stubs"] if place == "anchor" else 0  # (the stubs the anchor needs in the file)
        rect = f'<rect width="{bw:.0f}" height="{bh:.0f}" fill="{r2.grey_hex(far_c)}"/>'

        def lay(name: str, svg: bytes, clip: np.ndarray, size: int, under: tuple[np.ndarray, np.ndarray] | None = None
                ) -> None:
            col, a = r2.draw(svg, hh, ww, clip)
            base = base_l if under is None else under[0]
            cl = base * (1 - a) + col * a
            a_all = a if under is None else 1 - (1 - a) * (1 - under[1])
            mine.append(scores(name, place, cl, a_all, size))
            if keep and name in SHEET_REPS:
                tiles[f"{name}@{place}"] = cl

        if cls in ("lines", "busy"):
            lay("ground_only", lines_svg(ww, hh, [], far_c), g_p_cov, b["ground"])
            lay("stubs_traced", lines_svg(ww, hh, lines_t, far_c), g_p_cov, b["ground"] + b["curve"])
            lay("stubs_joined", lines_svg(ww, hh, lines_j, far_c), g_p_cov, b["ground"] + b["pairs"])
            lay("stubs_paired", lines_svg(ww, hh, lines_p, far_c), g_p_cov, b["ground"])
            lay("stubs_traced_feather", lines_svg(ww, hh, lines_t, far_c), alpha_p, b["ground"] + b["curve"])
            lay("lines_new", r2.svg_doc(bw, bh, [], [rect] + wr["lines_new"], wrap), g_p_cov,
                lb.deflated(r2.svg_doc(bw, bh, [], [rect] + wr["lines_new"])) + anchor_b)
            if pr.get("lines_fine"):
                lay("lines_fine_feather", r2.svg_doc(bw, bh, [], [rect] + pr["lines_fine"], wrap), alpha_p,
                    lf_bytes + anchor_b)
            if vt_ok:
                lay("vt_fine_feather", r2.vt_layer(vt["paths"], bw, bh, unit, wrap), alpha_p, vt_bytes + anchor_b)
            if place in ("anchor", "true"):
                if pr.get("lines_fine"):
                    lay("lines_fine", r2.svg_doc(bw, bh, [], [rect] + pr["lines_fine"], wrap), g_p_cov,
                        lf_bytes + anchor_b)
                if vt_ok:
                    lay("vt_fine", r2.vt_layer(vt["paths"], bw, bh, unit, wrap), g_p_cov, vt_bytes + anchor_b)
        if place in ("anchor", "true"):
            a_r = np.clip(r2.warp(alpha, mat), 0, 1)
            cl = base_l * (1 - a_r) + r2.warp(colour, mat) * a_r
            mine.append(scores("raster_g3_gain", place, cl, a_r, raster_bytes + anchor_b))
            if keep:
                tiles[f"raster_g3_gain@{place}"] = cl
        if fit is not None:
            k = mat[0, 0]
            inv_m = cv2.invertAffineTransform(mat.astype(np.float64))
            tf, vf, cf, gain, off = fit[:5]

            def tile_svg(body: list[str]) -> bytes:
                pre_c = r2.apply(inv_m, cf[None])[0]
                return r2.svg_doc(bw, bh, [r2.pattern_def("t", gain * tf + off, vf / k / (s * unit),
                                                          pre_c / (s * unit))],
                                  [f'<rect width="{bw:.0f}" height="{bh:.0f}" fill="url(#t)"/>'] + body, wrap)

            t_bytes = lb.deflated(tile_svg([]).replace(f'<g transform="{wrap}">'.encode("ascii"), b"")) \
                if wrap else lb.deflated(tile_svg([]))
            if place in ("anchor", "true"):
                lay("tile_refit", tile_svg(pr.get("lines_fine") or []), g_p_cov, t_bytes + anchor_b)
            lay("tile_lines_max", tile_svg(wr["tone_lines"]), g_p_cov,
                lb.deflated(r2.svg_doc(bw, bh, [], wr["tone_lines"])) + t_bytes + anchor_b)
            col_t, a_t = r2.draw(tile_svg([]), hh, ww, g_p_cov)
            under = (base_l * (1 - a_t) + col_t * a_t, a_t)
            lay("tile_stubs", lines_svg(ww, hh, lines_t, None), g_p_cov, t_bytes + b["curve"], under)
        rows += mine
        done[place] = mine
    # the stubs at the true place: how many the reader finds again, and how far off
    found_t = find_stubs(base_l, r2.warp(lb.resample(w.grown_mask.astype(np.float32), s), mt) >= 0.5, dark, s,
                         tile_dark(base_l, refit(mt, g_true), dark) if tile is not None else None)
    rep = []
    for st in stored:
        pa, da = _stub_true(st, mt)
        best = None
        for bb in found_t:
            if _on_line(pa, da, bb, s, 3.0 * max(1.0, s)):
                dpos = float(np.linalg.norm(np.array([bb["x"], bb["y"]]) - pa)) / s
                if best is None or dpos < best[0]:
                    best = (dpos, _angle(da, np.array([bb["dx"], bb["dy"]])), bb["w"] / max(st["w"], 1e-6),
                            bb["grey"] - st["grey"])
        rep.append(best)
    regv: dict[str, Any] = {"rid": meta["rid"], "cls": cls, "tag": meta.get("tag", "real"),
                            "planted": bool(meta.get("planted")), "master": m.name, "s": s,
                            "true": float(np.linalg.norm(t_true)) / s,
                            "base": {"ncc": regrow["ncc"], "ratio": regrow["ratio"], "edge": regrow["edge"],
                                     "own_sure": regrow["own_sure"], "trusted": regrow["trusted"],
                                     "used": regrow["used"], "res": regrow["res_mean"] / s,
                                     "own_ncc": own_r.get("ncc", 0.0), "own_ratio": own_r.get("ratio", 0.0),
                                     "own_edge": bool(own_r.get("edge", 0.0))},
                            "stubs": {"votes": votes, "two": two, "res": float(np.linalg.norm(shift - t_true)) / s,
                                      "n": len(stored), "found_wide": len(found_w)},
                            "repeat": rep, "match": stub_facts, "found_true": len(found_t)}
    for f in ("ink", "grad", "stroke"):
        rg = reg_t(ml, t_cov, mx0, my0, s, f, wr["stroke"])
        o = wr["own"][f]
        if rg is None:
            regv[f] = None
            continue
        bias = np.array([o["dx"], o["dy"]]) * s if o is not None else np.zeros(2)
        raw = np.array([rg["dx"], rg["dy"]])
        regv[f] = {"ncc": rg["ncc"], "ratio": rg["ratio"], "edge": rg["edge"], "own_sure": sure(o),
                   "own_ncc": o["ncc"] if o else 0.0, "own_ratio": o["ratio"] if o else 0.0,
                   "own_edge": bool(o["edge"]) if o else True,
                   "res": float(np.linalg.norm(raw - bias - t_true)) / s,
                   "ncc_true": at_res(rg, t_true + bias), "peak_ok": float(np.linalg.norm(raw - bias - t_true)) / s
                   <= 1.0}
    if keep:
        tiles.update({"original": base_l, "ideal": ideal_l} | ({"truth": true_l} if true_l is not None else {}))
    return rows, regv, tiles


# ------------------------------------------------------------------ the steps
def sheet_pair(work: Path) -> tuple[str, str]:
    """The regions of round 2's line and tone sheets: round 1's typical region of each class (`r2.sheet_regions`'
    rule: the median seam step of the tight raster at x0.5)."""
    data = json.loads((work / "measure.json").read_text(encoding="utf-8"))
    pick = {}
    for cls in ("lines", "tone"):
        cand = sorted((r["step"], r["rid"]) for r in data["rows"] if r["cls"] == cls and r["master"] == "x0.5"
                      and r["rep"] == "raster_f1" and np.isfinite(r.get("step", np.nan)))
        pick[cls] = cand[len(cand) // 2][1] if cand else ""
    return pick["lines"], pick["tone"]


def regions3(work: Path, out: Path) -> list[tuple[dict[str, Any], Path]]:
    """The regions measured: the planted line art and busy drawing (OUT), round 1's chosen line-art regions (real
    lettering, no truth) and its chosen tones (some planted: truth) with the region of round 2's tone sheet."""
    planted = json.loads((out / "regions.json").read_text(encoding="utf-8"))
    index1 = json.loads((work / "regions.json").read_text(encoding="utf-8"))
    chosen1 = lb.chosen(index1, lb.PER_CLASS)
    tones = [r for r in chosen1 if r["cls"] == "tone"]
    tone_sheet = sheet_pair(work)[1]
    if tone_sheet not in {r["rid"] for r in tones}:
        tones += [r for r in index1 if r["rid"] == tone_sheet]
    return ([(r, out) for r in planted] + [(dict(r, tag="real"), work) for r in chosen1 if r["cls"] == "lines"]
            + [(dict(r, tag="tone"), work) for r in tones])


def shown3(regs: list[tuple[dict[str, Any], Path]], work: Path) -> dict[str, str]:
    """The regions of the sheets: round 2's line and tone sheets, the first planted line art of each tag (by id) and
    the first planted busy drawing."""
    line_sheet, tone_sheet = sheet_pair(work)
    out = {line_sheet: "lines-typical", tone_sheet: "tone-typical"}
    seen: set[str] = set()
    for meta, _f in sorted(regs, key=lambda x: x[0]["rid"]):
        if meta.get("aim") in ("lines", "busy") and meta["tag"] not in seen:
            seen.add(meta["tag"])
            out[meta["rid"]] = f"{meta['aim']}-{meta['tag'].replace(' ', '-')}"
    return out


def measure(work: Path, root: Path, out: Path, names: tuple[str, ...], only: tuple[str, ...], part: tuple[int, int]
            ) -> None:
    """Every region of `regions3` (or *only* these; with *part* i of n, every n-th from the i-th) on each master:
    OUT/measure3[-i].json (rows, registrations, the writers' facts) and the sheets' composites in OUT/tiles/."""
    regs = regions3(work, out)
    shown = shown3(regs, work)
    if only:
        regs = [x for x in regs if x[0]["rid"] in only]
    regs = regs[part[0]::part[1]]
    pages = openmantra.load(root)
    eraser = lb.make_eraser()
    r2.VT_SETTINGS = {"vt_fine": r2.VT_SETTINGS["vt_fine"]}  # (round 2's finest setting alone)
    (out / "tiles").mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    regs_out: list[dict[str, Any]] = []
    writers: list[dict[str, Any]] = []
    t0 = time.monotonic()
    for meta, folder in regs:
        page = lb.page_of(meta, pages, folder)
        plain = lb.page_rgb(pages[meta["page"]]) if meta.get("planted") else None
        masters = {n: r2.make_master2(page, r2.BY_NAME2[n]) for n in names}
        greys = {n: lb.luma(mm) for n, mm in masters.items()}
        truths = {n: r2.make_master2(plain, r2.BY_NAME2[n]) for n in names} if plain is not None else {}
        w = lb.writer_of(meta, folder)
        facts = lb.grown_erase(w, page, eraser)
        pr = r2.prepare(w)
        page_l = lb.luma(page.astype(np.float32))
        pr["own_reg"] = r2.self_register(page_l, w.mask, tuple(meta["box"]), bool(meta.get("dark")))
        x0, y0, x1, y1 = meta["box"]
        wr = writer3(w, pr, page_l, plain[y0:y1, x0:x1] if plain is not None else None)
        writers.append({"rid": meta["rid"], "cls": meta["cls"], "tag": meta.get("tag", "real"),
                        "planted": bool(meta.get("planted")), "series": meta["series"], "facts": facts,
                        "stroke": wr["stroke"], "finder": wr["finder"], "bytes": wr["bytes"],
                        "n_stubs": wr["n_stubs"], "n_conns": wr["n_conns"], "n_ends": wr["n_ends"],
                        "two_dirs": wr["two_dirs"],
                        "fit_err": wr["fit_err"], "two_seg": wr["two_seg"],
                        "own": {f: (None if v is None else {k: v[k] for k in ("dx", "dy", "ncc", "ratio", "edge")})
                                for f, v in wr["own"].items()},
                        "own_reg": {k: pr["own_reg"][k] for k in ("dx", "dy", "ncc", "ratio", "sure")},
                        "lines_fine": bool(pr.get("lines_fine")), "lines_new": bool(wr["lines_new"]),
                        "tile": pr.get("tile") is not None})
        keep_tiles: dict[str, Any] = {}
        for n in names:
            got, rv, tl = on_master3(w, pr, wr, r2.BY_NAME2[n], masters[n], greys[n], eraser, truths.get(n),
                                     meta["rid"] in shown and n in SHEET3)
            rows += got
            regs_out.append(rv)
            for k, v in tl.items():
                keep_tiles[f"{n}|{k}"] = v.astype(np.float32)
        if keep_tiles:
            np.savez_compressed(out / "tiles" / f"{meta['rid']}.npz", **keep_tiles, centre=np.array(lb.sheet_centre(w)))
        print(f"  {meta['rid']} {meta['cls']:6} {meta.get('tag', ''):12} stubs {wr['n_stubs']:2} conns "
              f"{wr['n_conns']:2} {time.monotonic() - t0:.0f} s", flush=True)
    name = "measure3.json" if part[1] == 1 else f"measure3-{part[0]}.json"
    (out / name).write_text(json.dumps({"rows": rows, "reg": regs_out, "writers": writers, "shown": shown},
                                       default=float), encoding="utf-8")
    print(f"measure: {len(rows)} rows, {len(regs_out)} region x master, {time.monotonic() - t0:.0f} s")


def load3(out: Path) -> dict[str, Any]:
    data: dict[str, Any] = {"rows": [], "reg": [], "writers": [], "shown": {}}
    for path in sorted(out.glob("measure3*.json")):
        got = json.loads(path.read_text(encoding="utf-8"))
        for k in ("rows", "reg", "writers"):
            data[k] += got[k]
        data["shown"].update(got["shown"])
    return data


SHEET_COLS = {  # sheet kind: (key, label); "truth" falls back to the master where there is no truth
    "lines": [("truth", "truth (before planting)"), ("original", "the master"), ("ideal", "reader's own erase"),
              ("raster_g3_gain@box", "raster (box)"), ("raster_g3_gain@reg", "raster (registered)"),
              ("raster_g3_gain@true", "raster (true place)"), ("vt_fine@reg", "VTracer fine (registered)"),
              ("stubs_traced@anchor", "stubs: traced (a)"), ("stubs_joined@anchor", "stubs: joined (b)"),
              ("stubs_paired@anchor", "stubs: reader pairs (b0)"), ("stubs_traced@true", "stubs (a), true place")],
    "busy": [("truth", "truth (before planting)"), ("original", "the master"), ("ideal", "reader's own erase"),
             ("raster_g3_gain@reg", "raster (registered)"), ("raster_g3_gain@true", "raster (true place)"),
             ("vt_fine@reg", "VTracer fine (registered)"), ("stubs_traced@anchor", "stubs: traced (a)"),
             ("stubs_traced@true", "stubs (a), true place"), ("ground_only@anchor", "flat ground alone")],
    "tone": [("truth", "truth (before planting)"), ("ideal", "reader's own erase"),
             ("raster_g3_gain@box", "raster (box)"), ("tile_refit@reg", "round 2: tile_refit"),
             ("tile_lines_max@reg", "tile, lines drawn over it"), ("tile_stubs@reg", "tile + stubs' lines"),
             ("tile_stubs@anchor", "tile + stubs (best placement)")],
}


def sheets(out: Path) -> None:
    """For each region of the sheets (`shown3`): rows x0.5, x1.0, x2.0 and misreg1%, columns the truth (planted
    regions) and the master, the reader's own erase, round 1's raster by the box, by round 2's registration and at
    the true place, VTracer's fine trace, the stubs' three lines by the reader's best placement and the traced ones
    at the true place (line art), or the tile with the line drawn over it (tones); the same square of the page,
    nearest-neighbour."""
    data = load3(out)
    side, gap, left, top = 240 + 8, 6, 80, 58
    for rid, why in data["shown"].items():
        path = out / "tiles" / f"{rid}.npz"
        if not path.exists():
            continue
        z = np.load(path)
        kind = "tone" if why.startswith("tone") else "busy" if why.startswith("busy") else "lines"
        cols = [c for c in SHEET_COLS[kind] if c[0] != "truth" or "x1.0|truth" in z.files]
        if "x1.0|truth" not in z.files:
            cols = [c for c in cols if c[0] != "original"]
            cols.insert(0, ("original", "the master"))
        width = left + len(cols) * (side + gap)
        height = top + len(SHEET3) * (side + 34)
        img = np.full((height, width, 3), 255, np.uint8)
        lb._label(img, f"{rid} - {why}, round 3", 8, 22, 0.6)
        cx, cy = (int(v) for v in z["centre"])
        for ci, (_k, label) in enumerate(cols):
            lb._label(img, label, left + ci * (side + gap), 46, 0.38)
        for ri, mname in enumerate(SHEET3):
            s = r2.BY_NAME2[mname].scale
            half = max(4, int(round(lb.SHEET_SIDE * s / 2)))
            y = top + ri * (side + 34)
            lb._label(img, mname, 6, y + side // 2, 0.5)
            mag = max(1, int(math.ceil((side - 8) / (2 * half))))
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
        cv2.imwrite(str(out / f"{why}-{rid}.png"), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
        print(f"  sheet {why} {rid}", flush=True)


CANDS_LINES = (("ideal", "both", "the reader's own erase (LaMa on its master)"),
               ("raster_g3_gain", "box", "raster_g3_gain, box"),
               ("raster_g3_gain", "reg", "raster_g3_gain, registered (round 2)"),
               ("raster_g3_gain", "anchor", "raster_g3_gain, best placement"),
               ("raster_g3_gain", "true", "raster_g3_gain, true place"),
               ("choice", "choice", "the raster where round 2's registration is trusted, else the reader's own erase"),
               ("lines_fine", "reg", "lines_fine (round 2's finder), registered"),
               ("lines_fine", "true", "lines_fine, true place"),
               ("lines_new", "reg", "lines_new (new finder), registered"),
               ("vt_fine", "reg", "VTracer fine, registered"),
               ("vt_fine", "true", "VTracer fine, true place"),
               ("stubs_traced", "box", "stubs (a) traced, box"),
               ("stubs_traced", "anchor", "stubs (a) traced, best placement"),
               ("stubs_traced", "true", "stubs (a) traced, true place"),
               ("stubs_joined", "anchor", "stubs (b) joined from the stubs, best placement"),
               ("stubs_joined", "true", "stubs (b) joined from the stubs, true place"),
               ("stubs_paired", "anchor", "stubs (b0) the reader's own pairs, best placement"),
               ("ground_only", "anchor", "the flat ground alone (no line), best placement"))
CANDS_TONE = (("ideal", "both", "the reader's own erase"), ("raster_g3_gain", "box", "raster_g3_gain, box"),
              ("raster_g3_gain", "reg", "raster_g3_gain, registered"),
              ("tile_refit", "reg", "round 2: tile_refit (lines cut by the tile), registered"),
              ("tile_lines_max", "reg", "tile, the lines (against the tile) drawn over it, registered"),
              ("tile_stubs", "reg", "tile + the stubs' traced lines, registered"),
              ("tile_refit", "anchor", "round 2: tile_refit, best placement"),
              ("tile_lines_max", "anchor", "tile, the lines drawn over it, best placement"),
              ("tile_stubs", "anchor", "tile + the stubs' lines, best placement"),
              ("tile_stubs", "true", "tile + the stubs' lines, true place"))
CANDS_BUSY = (("ideal", "both", "the reader's own erase"), ("raster_g3_gain", "box", "raster_g3_gain, box"),
              ("raster_g3_gain", "reg", "raster_g3_gain, registered"),
              ("raster_g3_gain", "true", "raster_g3_gain, true place"),
              ("choice", "choice", "the raster where round 2's registration is trusted, else the reader's own erase"),
              ("vt_fine", "reg", "VTracer fine, registered"), ("busy_vec", "reg", "round 2: busy_vec, registered"),
              ("stubs_traced", "anchor", "stubs (a) traced on a flat ground, best placement"),
              ("stubs_traced", "true", "stubs (a) traced on a flat ground, true place"),
              ("stubs_joined", "anchor", "stubs (b) joined on a flat ground, best placement"),
              ("stubs_paired", "anchor", "stubs (b0) on a flat ground, best placement"),
              ("ground_only", "anchor", "the flat ground alone"))
CANDS_FEATHER = (("lines_fine", "reg", "lines_fine_feather"), ("vt_fine", "box", "vt_fine_feather"),
                 ("vt_fine", "anchor", "vt_fine_feather"), ("vt_fine", "true", "vt_fine_feather"),
                 ("stubs_traced", "box", "stubs_traced_feather"), ("stubs_traced", "anchor", "stubs_traced_feather"),
                 ("stubs_traced", "true", "stubs_traced_feather"))
TAGS = ("thin", "plain", "thick", "bundle", "ends inside")


def _fin(v: Any) -> bool:
    return v is not None and isinstance(v, (int, float)) and math.isfinite(v)


def _mean(sel: list[dict[str, Any]], key: str, scale: float = 1.0) -> float:
    v = [r[key] for r in sel if _fin(r.get(key))]
    return scale * float(np.mean(v)) if v else float("nan")


def _med(sel: list[dict[str, Any]], key: str, scale: float = 1.0) -> float:
    v = [r[key] for r in sel if _fin(r.get(key))]
    return scale * float(np.median(v)) if v else float("nan")


def _seamless(sel: list[dict[str, Any]]) -> float:
    ok = [r for r in sel if _fin(r.get("step"))]
    return 100 * sum(1 for r in ok if r["step"] <= lb.SEAMLESS) / len(ok) if ok else float("nan")


def _f(v: float, d: int = 1) -> str:
    return lb._fmt(v, d)


def report(out: Path) -> None:
    """OUT/report.md from OUT/measure3*.json: the causes and their numbers, the tables per class against the truth,
    the real regions, the registration, the stubs, the finders, the tone, the feathered clip, busy drawing."""
    data = load3(out)
    rows, regv, writers = data["rows"], data["reg"], data["writers"]
    # the reader's choice per region and master: the stored raster where round 2's registration is trusted, else
    # its own erase (the file holds the raster either way)
    by = {(r["rid"], r["master"], r["rep"], r["place"]): r for r in rows}
    for v in regv:
        ras = by.get((v["rid"], v["master"], "raster_g3_gain", "reg"))
        own = by.get((v["rid"], v["master"], "ideal", "both"))
        if ras and own:
            rows.append(dict(ras if v["base"]["trusted"] else own, rep="choice", place="choice",
                             bytes_z=ras["bytes_z"]))
    planted_lines = [w for w in writers if w["planted"] and w["cls"] == "lines"]
    planted_busy = [w for w in writers if w["planted"] and w["cls"] == "busy"]
    real_lines = [w for w in writers if not w["planted"] and w["cls"] == "lines"]
    tones = [w for w in writers if w["cls"] == "tone"]

    def sel(group: str, rep: str, place: str, masters: tuple[str, ...], tag: str | None = None
            ) -> list[dict[str, Any]]:
        cls, planted = {"lines": ("lines", True), "busy": ("busy", True), "real": ("lines", False),
                        "tone": ("tone", None)}[group]
        return [r for r in rows if r["cls"] == cls and (planted is None or r["planted"] == planted)
                and r["rep"] == rep and r["place"] == place and r["master"] in masters
                and (tag is None or r.get("tag") == tag)]

    L: list[str] = []
    n_series = len({w["series"] for w in planted_lines})
    tag_count = collections.Counter(w["tag"] for w in planted_lines)
    L += ["# Layer bench, round 3: line art crossing the erased lettering", "",
          f"Planted line art: {len(planted_lines)} regions over {n_series} series ("
          + ", ".join(f"{t} {tag_count.get(t, 0)}" for t in TAGS) + f"); planted busy drawing: {len(planted_busy)}; "
          f"round 1's real line-art regions: {len(real_lines)}; tones (round 1's chosen and the tone sheet's): "
          f"{len(tones)} ({sum(1 for w in tones if w['planted'])} planted). Masters: aligned "
          f"{', '.join(ALIGNED3)}; the box off {', '.join(OFF3)}. A planted region is a real lettering mask of the "
          "sample (the glyphs and the white round them) pasted on a square of the page where its grown hole meets "
          "the most line, tagged by the lines the hole meets, and erased by LaMa; the page before planting is the "
          "truth under the hole. Placements: box = the reader's page box; registered = round 2's registration "
          "where trusted (else the box); best = that registration where trusted, else the stubs' shift where two "
          "stubs or more agree, else the box; true place = where the content really lies (what a layer is worth "
          "placed without error).", "",
          "Line measure (`line_measure`): the true lines are the skeleton of what is 20 levels or more darker than "
          "the ground closed over 13 px (joined to 35), cut to the grown hole at its true place, in pieces of 3 px "
          "or more; a pixel of a true line is found where the candidate's darkness within 1.5 px reaches half the "
          "truth's; a line is found with 80 % of its pixels. found = pixel share; lines = share of lines found; "
          "cross / end = lines found among those that cross the hole (two places on its edge) / end in it; centre = "
          "median distance of the found pixels to the candidate's own skeleton (page px); width = the equivalent "
          "width's error (median of the absolute relative error); grey = the peak darkness's error (median, levels, "
          "+ = darker); breaks = unfound runs of 2 px or more per line; made-up = the candidate's skeleton deeper "
          "than 2 px in the hole and 3 px or more from any true line (page px per region). Sizes and distances are "
          "scaled to page px of the writer. true MAE = mean |candidate - truth| in the grown hole at its true place "
          "(grey levels). seamless = share with round 1's seam step at most "
          f"{lb.SEAMLESS} (against the reader's own erase); left = the erased lettering still showing (%).", ""]

    def truth_tables(group: str, cands: tuple[tuple[str, str, str], ...], title: str) -> None:
        nonlocal L
        L += [f"### {title}: the box right (aligned masters)", "",
              "| candidate | true MAE | found % | lines % | cross % | end % | centre | width % | grey | breaks | "
              "made-up | seamless % | bytes |", "|" + "---|" * 13]
        for rep, place, label in cands:
            s_ = sel(group, rep, place, ALIGNED3)
            if not s_:
                continue
            L.append(f"| {label} | {_f(_mean(s_, 'true_mae'))} | {_f(_mean(s_, 'L_found_share', 100), 0)} | "
                     f"{_f(_mean(s_, 'L_lines_found', 100), 0)} | {_f(_mean(s_, 'L_found_cross', 100), 0)} | "
                     f"{_f(_mean(s_, 'L_found_end', 100), 0)} | {_f(_med(s_, 'L_centre'), 2)} | "
                     f"{_f(_med(s_, 'L_width_abs', 100), 0)} | {_f(_med(s_, 'L_grey_bias'), 0)} | "
                     f"{_f(_mean(s_, 'L_breaks'), 2)} | {_f(_mean(s_, 'L_extra'), 1)} | {_f(_seamless(s_), 0)} | "
                     f"{_f(_med(s_, 'bytes_z'), 0)} |")
        L += ["", f"### {title}: the box off ({', '.join(OFF3)})", "",
              "| candidate | true MAE | found % | lines % | breaks | made-up | seamless % | left % |",
              "|" + "---|" * 8]
        for rep, place, label in cands:
            s_ = sel(group, rep, place, OFF3)
            if not s_:
                continue
            L.append(f"| {label} | {_f(_mean(s_, 'true_mae'))} | {_f(_mean(s_, 'L_found_share', 100), 0)} | "
                     f"{_f(_mean(s_, 'L_lines_found', 100), 0)} | {_f(_mean(s_, 'L_breaks'), 2)} | "
                     f"{_f(_mean(s_, 'L_extra'), 1)} | {_f(_seamless(s_), 0)} | {_f(_mean(s_, 'left', 100), 1)} |")
        L.append("")

    def split_table(group: str, cands: tuple[tuple[str, str, str], ...], what: str) -> None:
        nonlocal L
        L += [f"Where the error lies ({what}): the true MAE split into the error on or within 2.5 px of a true line "
              "and the error on the ground (levels; the two sum to the true MAE)", "",
              "| candidate | aligned: by the lines | on the ground | box off: by the lines | on the ground |",
              "|" + "---|" * 5]
        for rep, place, label in cands:
            a_, o_ = sel(group, rep, place, ALIGNED3), sel(group, rep, place, OFF3)
            if a_ and any(_fin(r.get("true_err_line")) for r in a_):
                L.append(f"| {label} | {_f(_mean(a_, 'true_err_line'))} | {_f(_mean(a_, 'true_err_ground'))} | "
                         f"{_f(_mean(o_, 'true_err_line'))} | {_f(_mean(o_, 'true_err_ground'))} |")
        L.append("")

    # ---------------------------------------------------------------- 0: truth, line art
    L += ["## 0. Line art against the truth (planted)", ""]
    truth_tables("lines", CANDS_LINES, "Planted line art")
    key = (("ideal", "both", "own erase"), ("raster_g3_gain", "reg", "raster reg"),
           ("raster_g3_gain", "true", "raster, true place"), ("choice", "choice", "raster if trusted, else own erase"),
           ("vt_fine", "reg", "VTracer reg"),
           ("stubs_traced", "anchor", "stubs (a)"), ("stubs_traced", "true", "stubs (a), true place"),
           ("stubs_joined", "anchor", "stubs (b)"), ("stubs_joined", "true", "stubs (b), true place"),
           ("stubs_paired", "anchor", "stubs (b0)"))
    with_lines = collections.Counter(w["tag"] for w in planted_lines if any(
        r["rid"] == w["rid"] and r["master"] == "x1.0" and r["rep"] == "ideal" and (r.get("L_n_lines") or 0) > 0
        for r in rows))
    L += [f"Regions whose grown hole meets a true line (at x1.0): {sum(with_lines.values())} of "
          f"{len(planted_lines)}; the means below are over those (a region without a line has no line measure).", ""]
    for masters, what in ((ALIGNED3, "aligned"), (OFF3, "box off")):
        L += [f"Per tag, {what}: lines found % / true MAE", "",
              "| candidate | " + " | ".join(f"{t} (n {with_lines.get(t, 0)})" for t in TAGS) + " |",
              "|" + "---|" * (len(TAGS) + 1)]
        for rep, place, label in key:
            cells = []
            for t in TAGS:
                s_ = [r for r in sel("lines", rep, place, masters, t) if (r.get("L_n_lines") or 0) > 0]
                cells.append(f"{_f(_mean(s_, 'L_lines_found', 100), 0)} / {_f(_mean(s_, 'true_mae'))}" if s_ else "-")
            L.append(f"| {label} | " + " | ".join(cells) + " |")
        L.append("")
    split_table("lines", CANDS_LINES, "planted line art")
    planted_ix = out / "regions.json"
    read_as = {r["rid"]: r.get("cls_read") for r in json.loads(planted_ix.read_text(encoding="utf-8"))} \
        if planted_ix.exists() else {}
    if read_as:
        n_as = collections.Counter(read_as.get(w["rid"]) for w in planted_lines)
        L += ["By round 1's own class of the planted region (its classifier on the planted page: a hole seated on "
              "lines often reads as busy): true MAE / lines found % / error on the ground", "",
              "| candidate | " + " | ".join(f"{c}, {what} (n {n_as.get(c, 0)})" for c in ("lines", "busy")
                                            for what in ("aligned", "box off")) + " |", "|" + "---|" * 5]
        for rep, place, label in CANDS_LINES:
            cells = []
            for c in ("lines", "busy"):
                for masters in (ALIGNED3, OFF3):
                    s_ = [r for r in sel("lines", rep, place, masters) if read_as.get(r["rid"]) == c]
                    cells.append(f"{_f(_mean(s_, 'true_mae'))} / {_f(_mean(s_, 'L_lines_found', 100), 0)} / "
                                 f"{_f(_mean(s_, 'true_err_ground'))}" if s_ else "-")
            L.append(f"| {label} | " + " | ".join(cells) + " |")
        L.append("")
    L += ["Per tag, aligned, at the true place: the error by the lines / on the ground (levels)", "",
          "| candidate | " + " | ".join(TAGS) + " |", "|" + "---|" * (len(TAGS) + 1)]
    for rep, place, label in (("ideal", "both", "own erase"), ("raster_g3_gain", "true", "raster"),
                              ("vt_fine", "true", "VTracer fine"), ("stubs_traced", "true", "stubs (a)"),
                              ("stubs_joined", "true", "stubs (b)"), ("ground_only", "anchor", "flat ground alone")):
        cells = []
        for t in TAGS:
            s_ = sel("lines", rep, place, ALIGNED3, t)
            cells.append(f"{_f(_mean(s_, 'true_err_line'))} / {_f(_mean(s_, 'true_err_ground'))}" if s_ else "-")
        L.append(f"| {label} | " + " | ".join(cells) + " |")
    L.append("")
    # ---------------------------------------------------------------- the real regions
    L += ["## The ten real line-art regions (no truth: against the reader's own erase)", "",
          "| candidate | aligned: ring MAE | seamless % | found % vs own erase | box off: seamless % | left % | "
          "found % | bytes |", "|" + "---|" * 8]
    for rep, place, label in CANDS_LINES[1:]:
        a_, o_ = sel("real", rep, place, ALIGNED3), sel("real", rep, place, OFF3)
        if not a_ or rep == "choice":  # (the choice is the own erase where the registration is not trusted)
            continue
        L.append(f"| {label} | {_f(_mean(a_, 'ring_mae'))} | {_f(_seamless(a_), 0)} | "
                 f"{_f(_mean(a_, 'L_found_share', 100), 0)} | {_f(_seamless(o_), 0)} | "
                 f"{_f(_mean(o_, 'left', 100), 1)} | {_f(_mean(o_, 'L_found_share', 100), 0)} | "
                 f"{_f(_med(a_, 'bytes_z'), 0)} |")
    L.append("")
    # ---------------------------------------------------------------- 1: registration
    L += ["## 1. Registration on line art", "",
          "Trusted = the rule holds on the reader's master and on the writer's own page (round 2's own check); "
          "residual = the content's true place against where the placement puts it, at the hole's centre (page "
          "px, median of the trusted); wrong = trusted with a residual over 1 px (share of all). box = the box's "
          "own error. ink = round 2's feature by translation alone; grad = the mask's edge band against the page's "
          "gradient; stroke = only ink of the lettering's stroke width; stubs = the stubs' shift (2-D: lines of two "
          "directions agree; partial: one direction, the shift across it alone).", ""]
    groups = (("lines", "planted line art", lambda v: v["planted"] and v["cls"] == "lines"),
              ("busy", "planted busy", lambda v: v["planted"] and v["cls"] == "busy"),
              ("real", "real line art", lambda v: not v["planted"] and v["cls"] == "lines"),
              ("tone", "tones", lambda v: v["cls"] == "tone"))

    def rule(v: dict[str, Any] | None, ncc: float, ratio: float, own: bool = True) -> bool:
        if v is None or v.get("edge"):
            return False
        ok = v["ncc"] >= ncc and v["ratio"] >= ratio
        if own:
            ok = ok and not v.get("own_edge") and v.get("own_ncc", 0) >= ncc and v.get("own_ratio", 0) >= ratio
        return ok

    variants: list[tuple[str, Any]] = [
        ("round 2 (ink, scale, own check)", lambda v: (v["base"]["trusted"], v["base"]["res"])),
        ("round 2, ncc 0.3 and ratio 1.25", lambda v: (rule(v["base"], 0.3, 1.25), v["base"]["res"])),
        ("round 2, ratio 1.5 alone", lambda v: (rule(v["base"], -1, 1.5), v["base"]["res"])),
        ("round 2, no own check", lambda v: (rule(v["base"], r2.REG_NCC, r2.REG_RATIO, False), v["base"]["res"])),
        ("ink, translation", lambda v: (rule(v["ink"], r2.REG_NCC, r2.REG_RATIO), (v["ink"] or {}).get("res"))),
        ("grad: edge band", lambda v: (rule(v["grad"], r2.REG_NCC, r2.REG_RATIO), (v["grad"] or {}).get("res"))),
        ("grad, ncc 0.3 ratio 1.25", lambda v: (rule(v["grad"], 0.3, 1.25), (v["grad"] or {}).get("res"))),
        ("stroke width only", lambda v: (rule(v["stroke"], r2.REG_NCC, r2.REG_RATIO),
                                         (v["stroke"] or {}).get("res"))),
        ("stubs, 2-D", lambda v: (v["stubs"]["votes"] >= 2 and v["stubs"]["two"], v["stubs"]["res"])),
        ("stubs, 2-D or partial", lambda v: (v["stubs"]["votes"] >= 2, v["stubs"]["res"])),
        ("best: round 2 where used, else the stubs", lambda v: (
            v["base"]["used"] or v["stubs"]["votes"] >= 2,
            v["base"]["res"] if v["base"]["used"] else v["stubs"]["res"]))]
    for gkey, gname, fn in groups:
        g_rows = [v for v in regv if fn(v)]
        if not g_rows:
            continue
        L += [f"### {gname} ({len({v['rid'] for v in g_rows})} regions)", "",
              "| placement | aligned: trusted % | wrong % | residual | box off: trusted % | wrong % | residual | "
              "box's error |", "|" + "---|" * 8]
        for name, f in variants:
            cells = []
            for masters in (ALIGNED3, OFF3):
                vs = [v for v in g_rows if v["master"] in masters]
                got = [f(v) for v in vs]
                tr = [(t, r_) for t, r_ in got if t]
                cells += [_f(100 * len(tr) / max(1, len(vs)), 0),
                          _f(100 * sum(1 for _t, r_ in tr if _fin(r_) and r_ > 1.0) / max(1, len(vs)), 0),
                          _f(float(np.median([r_ for _t, r_ in tr if _fin(r_)])) if tr else float("nan"), 2)]
            box_err = float(np.median([v["true"] for v in g_rows if v["master"] in OFF3])) \
                if any(v["master"] in OFF3 for v in g_rows) else float("nan")
            L.append(f"| {name} | " + " | ".join(cells) + f" | {_f(box_err, 1)} |")
        rids = {v["rid"] for v in g_rows}
        ws_g = [w for w in writers if w["rid"] in rids]
        two_d = sum(1 for w in ws_g if w.get("two_dirs"))
        none_ = sum(1 for w in ws_g if not w["n_stubs"])
        L += ["", f"The writer's stubs: of two directions 20 degrees or more apart (what a 2-D shift needs) in {two_d} "
              f"of {len(ws_g)} regions, of one direction only (one line, or parallel ones) in "
              f"{len(ws_g) - two_d - none_}, none in {none_}."]
        for feat in ("ink", "grad", "stroke"):
            got_f = [v[feat] for v in g_rows if v[feat] is not None]
            if not got_f:
                continue
            not_tr = [v for v in got_f if not rule(v, r2.REG_NCC, r2.REG_RATIO)]
            off_peak = sum(1 for v in not_tr if not v["peak_ok"])
            reader_rule = sum(1 for v in not_tr if v["peak_ok"] and not rule(v, r2.REG_NCC, r2.REG_RATIO, False))
            L += ["", f"Diagnosis, {feat} by translation ({len(got_f)} region x master): the correlation's peak "
                  f"within 1 px of the true place in {_f(100 * np.mean([v['peak_ok'] for v in got_f]), 0)} %; peak "
                  f"correlation median {_f(np.median([v['ncc'] for v in got_f]), 2)}, at the true place "
                  f"{_f(np.nanmedian([v['ncc_true'] for v in got_f]), 2)}; ratio median "
                  f"{_f(np.median([v['ratio'] for v in got_f]), 2)}; the writer's own check sure in "
                  f"{_f(100 * np.mean([v['own_sure'] for v in got_f]), 0)} %. Of the {len(not_tr)} not trusted: "
                  f"peak off the true place {off_peak}, peak right but the rule failed on the reader's master "
                  f"{reader_rule}, only the writer's own check failed {len(not_tr) - off_peak - reader_rule}."]
        L.append("")
    strokes = [w["stroke"] for w in writers if w["stroke"] > 0]
    L += [f"Lettering stroke width (writer px): median {_f(np.median(strokes) if strokes else float('nan'), 2)}.", ""]
    # ---------------------------------------------------------------- 2: stubs
    L += ["## 2. Stubs and connections", "", "### What the writer stores", "",
          "| group | regions with stubs % | stubs | connections | ends in the hole | two segments % | fit error px "
          "(median / 90 %) | record with curves (B, deflated: median / max) | pairs only | stubs only | numbers |",
          "|" + "---|" * 11]
    for gname, ws in (("planted line art", planted_lines), ("planted busy", planted_busy),
                      ("real line art", real_lines), ("tones", tones)):
        if not ws:
            continue
        errs = [e for w in ws for e in w["fit_err"]]
        nc = sum(w["n_conns"] for w in ws)
        L.append(f"| {gname} | {_f(100 * np.mean([w['n_stubs'] > 0 for w in ws]), 0)} | "
                 f"{_f(np.median([w['n_stubs'] for w in ws]), 0)} | {_f(np.median([w['n_conns'] for w in ws]), 0)} | "
                 f"{_f(np.median([w['n_ends'] for w in ws]), 0)} | "
                 f"{_f(100 * sum(w['two_seg'] for w in ws) / max(1, nc), 0)} | "
                 f"{_f(np.median(errs) if errs else float('nan'), 2)} / "
                 f"{_f(np.percentile(errs, 90) if errs else float('nan'), 2)} | "
                 f"{_f(np.median([w['bytes']['curve'] for w in ws]), 0)} / {max(w['bytes']['curve'] for w in ws)} | "
                 f"{_f(np.median([w['bytes']['pairs'] for w in ws]), 0)} | "
                 f"{_f(np.median([w['bytes']['stubs'] for w in ws]), 0)} | "
                 f"{_f(np.median([w['bytes']['numbers'] for w in ws]), 0)} |")
    L += ["", "### The reader's stubs against the writer's, per master", "",
          "found again = a stored stub with a reader's stub at the true place on its line (within 1.5 px across, "
          "3 px along, 30 degrees); position = distance of the two (page px, median); angle (degrees, median); width "
          "= reader's equivalent width over the stored one scaled (median); grey = reader's minus stored (median). "
          "matched = stored stubs the reader's matching pairs (by its placement), wrong = matched to a line not the "
          "stored one's (share of the matched); best = round 2's registration where used, else the stubs' shift, "
          "else the box; true = at the content's true place.", "",
          "| group | master | found again % | position | angle | width ratio | grey | box: matched % | wrong % | "
          "best: matched % | wrong % | true: matched % | wrong % |", "|" + "---|" * 13]
    for gkey, gname, fn in groups[:3]:
        for mname in MASTERS3:
            vs = [v for v in regv if fn(v) and v["master"] == mname]
            reps = [x for v in vs for x in v["repeat"]]
            if not reps:
                continue
            got = [x for x in reps if x is not None]
            mb = [v["match"]["box"] for v in vs]
            ma = [v["match"]["anchor"] for v in vs]
            mt_ = [v["match"]["true"] for v in vs if "true" in v["match"]]

            def share(ms: list[dict[str, int]], k: str, of: str) -> float:
                return 100 * sum(m_[k] for m_ in ms) / max(1, sum(m_[of] for m_ in ms))

            L.append(f"| {gname} | {mname} | {_f(100 * len(got) / len(reps), 0)} | "
                     f"{_f(np.median([x[0] for x in got]) if got else float('nan'), 2)} | "
                     f"{_f(np.median([x[1] for x in got]) if got else float('nan'), 1)} | "
                     f"{_f(np.median([x[2] for x in got]) if got else float('nan'), 2)} | "
                     f"{_f(np.median([x[3] for x in got]) if got else float('nan'), 0)} | "
                     f"{_f(share(mb, 'matched', 'n'), 0)} | {_f(share(mb, 'wrong', 'matched'), 0)} | "
                     f"{_f(share(ma, 'matched', 'n'), 0)} | {_f(share(ma, 'wrong', 'matched'), 0)} | "
                     f"{_f(share(mt_, 'matched', 'n'), 0)} | {_f(share(mt_, 'wrong', 'matched'), 0)} |")
    L.append("")
    # ---------------------------------------------------------------- 3: finders
    L += ["## 3. The line finders against the true lines (1.0)", "",
          "Share of the true lines' skeleton within 1 px of what each finder keeps: round 1's (`lb.line_cov`, 60 "
          "levels under the median of the zone, 4-connected pieces of 6 px, coverage 0.35) and the new one "
          f"(`find_lines`: darkness against the ground closed over 9 px, hysteresis {LINE_LO:g} / {LINE_HI:g} "
          f"levels, pieces of {LINE_LEAST:g} px of skeleton). Zones: ring = 2-24 px round the grown hole on the "
          "page; hole, truth = the finders on the page before planting; hole, erase = on the writer's erase (drawn ="
          " the share of the true lines the erase drew at half their darkness or more). thin = under 1.6 px wide, "
          "grey = peak darkness under 60 levels, along = within 3 px of the hole's edge and running along it.", "",
          "| group | zone | true px | drawn % | all: old / new % | thin | grey | along |", "|" + "---|" * 8]
    for gname, ws in (("planted line art", planted_lines), ("planted busy", planted_busy),
                      ("real line art", real_lines)):
        for zone in ("ring", "hole_truth", "hole_erase"):
            zs = [w["finder"][zone] for w in ws if zone in w["finder"] and w["finder"][zone].get("px")]
            if not zs:
                continue

            def cat(c: str) -> str:
                n = sum(z[c]["n"] for z in zs)
                if not n:
                    return "-"
                o = sum(z[c]["old"] * z[c]["n"] for z in zs if z[c]["n"]) / n
                nw = sum(z[c]["new"] * z[c]["n"] for z in zs if z[c]["n"]) / n
                return f"{100 * o:.0f} / {100 * nw:.0f} (n {n})"

            dr = [z["drawn"] for z in zs if "drawn" in z]
            L.append(f"| {gname} | {zone} | {sum(z['px'] for z in zs)} | "
                     f"{_f(100 * np.mean(dr), 0) if dr else '-'} | {cat('all')} | {cat('thin')} | {cat('grey')} | "
                     f"{cat('along')} |")
    for gname, ws in (("planted line art", planted_lines), ("real line art", real_lines)):
        if ws:
            L.append(f"\n{gname}: enough line in the grown erase for the line candidates (15 px): round 1's finder "
                     f"{sum(w['finder']['old_enough'] for w in ws)} of {len(ws)}, the new one "
                     f"{sum(w['finder']['new_enough'] for w in ws)} of {len(ws)}; round 2's lines_fine written for "
                     f"{sum(w['lines_fine'] for w in ws)}, lines_new for {sum(w['lines_new'] for w in ws)}.")
    L.append("")
    # ---------------------------------------------------------------- 4: tones
    L += ["## 4. Lines over a tone", ""]
    truth_tables("tone", CANDS_TONE, "Tones (true MAE and the line measure on the planted ones; the real ones "
                 "against the reader's own erase)")
    # ---------------------------------------------------------------- 5: feathered clip
    L += ["## 5. A feathered clip for the vectors", "",
          "The reader clips a vector layer with the ramp round 1's raster carries in its alpha (1 in the tight mask, "
          f"falling over the outer {lb.GROW_RAMP} px of the grown hole) instead of the grown hole's hard edge: the "
          "renderer's clip mask is a coverage already (`svglayer.render(clip_mask=...)`), so the file needs nothing.",
          "", "| layer | placement | masters | hard: seamless % | ring MAE | true MAE | left % | feathered: seamless % "
          "| ring MAE | true MAE | left % |", "|" + "---|" * 11]
    for rep, place, feathered in CANDS_FEATHER:
        for masters, what in ((ALIGNED3, "aligned"), (OFF3, "box off")):
            h_ = sel("lines", rep, place, masters)
            f_ = sel("lines", feathered, place, masters)
            if not h_ or not f_:
                continue
            L.append(f"| {rep} | {place} | {what} | {_f(_seamless(h_), 0)} | {_f(_mean(h_, 'ring_mae'))} | "
                     f"{_f(_mean(h_, 'true_mae'))} | {_f(_mean(h_, 'left', 100), 1)} | {_f(_seamless(f_), 0)} | "
                     f"{_f(_mean(f_, 'ring_mae'))} | {_f(_mean(f_, 'true_mae'))} | {_f(_mean(f_, 'left', 100), 1)} |")
    L.append("")
    # ---------------------------------------------------------------- 6: busy
    L += ["## 6. Busy drawing against the truth (planted)", ""]
    truth_tables("busy", CANDS_BUSY, "Planted busy drawing")
    split_table("busy", CANDS_BUSY, "planted busy drawing")
    # ---------------------------------------------------------------- sheets
    L += ["## Sheets", ""] + [f"* `{why}-{rid}.png`" for rid, why in data["shown"].items()] + [""]
    (out / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"report: {out / 'report.md'}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("plant", "measure", "sheets", "report"))
    ap.add_argument("--root", type=Path, default=openmantra.DEFAULT_ROOT, help="the sample set's folder")
    ap.add_argument("--work", type=Path, required=True, help="round 1's work folder (layer_bench.py --work)")
    ap.add_argument("--out", type=Path, required=True, help="where round 3 writes (outside the repository)")
    ap.add_argument("--masters", default="", help="only these masters, comma-separated (default: eight)")
    ap.add_argument("--rids", default="", help="only these regions, comma-separated (a trial run)")
    ap.add_argument("--part", default="0/1", help="i/n: measure every n-th region from the i-th (parallel runs)")
    args = ap.parse_args(argv)
    work, out = args.work.resolve(), args.out.resolve()
    for path in (work, out):
        if path == lb.ROOT or lb.ROOT in path.parents:
            ap.error("--work and --out must lie outside the repository: they hold sample pages' crops")
    out.mkdir(parents=True, exist_ok=True)
    netguard.install()
    names = tuple(n for n in args.masters.split(",") if n) or MASTERS3
    i, n = (int(v) for v in args.part.split("/"))
    t0 = time.monotonic()
    if args.step == "plant":
        plant(work, args.root, out)
    elif args.step == "measure":
        measure(work, args.root, out, names, tuple(r for r in args.rids.split(",") if r), (i, n))
    elif args.step == "sheets":
        sheets(out)
    else:
        report(out)
    print(f"{args.step}: {time.monotonic() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
