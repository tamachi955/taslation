"""Geometry of a layer: affine matrices, SVG path data, flattening, strokes and dashes.

Everything here is plain numbers and numpy arrays; nothing reads a file. A path is kept as `profile.check` parsed it,
in its element's own user space: a tuple of `Subpath`, each a start point and a run of pieces, either a block of cubic
Bezier segments (lines and quadratic curves are written as exact cubics: a line's control points at a third and two
thirds, a quadratic's raised by degree elevation) or an elliptical arc in centre form (SVG's endpoint form converted by
the implementation notes of SVG 1.1, F.6.5/F.6.6, radii scaled up where too small).

`flatten` turns the pieces into polylines in user space with a tolerance the renderer derives from the output size
(`raster.TOLERANCE` device pixels divided by the largest stretch of the element's matrix): a cubic is cut into equal
parameter steps, n = ceil(sqrt(0.75 * L / tol)) with L the largest second difference of its control points (the
distance between a cubic and its chords is at most |B''| / 8n^2 and |B''| <= 6L), an arc into equal angle steps whose
sagitta on the larger radius is at most the tolerance. Every polyline point knows whether it ends a segment of the path
(a corner, where the stroke's line join applies) or lies inside a curve (where the stroke turns round, as a curve
does).

`stroke` builds a stroke's outline in user space, before the element's matrix, as SVG defines it (a non-uniform scale
then widens the stroke along its axis, as it should): one quadrilateral per polyline segment, a join polygon on the
outer side of each turn (miter up to the miter limit, else bevel; round as a pie slice of the stroke's half width; a
curve's inner points round), caps at the ends of open subpaths (butt, square, round), a dot or a square for a
zero-length subpath with round or square caps. Every polygon is turned to positive orientation, so that the nonzero
rule fills their union: overlapping pieces are not cut apart, which is exact. `dash` cuts polylines into dashes by
user-space length, the pattern started anew on every subpath, before the stroke is built.

The work is counted (`Budget`): flattened points, dashes; a hostile file with a huge transform or a tiny dash pattern
is refused (`Refused`) instead of hanging the reader.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .scene import Refused

# --- affine matrices --------------------------------------------------------------------------------------------------
# A matrix is a 3 x 3 float64 array [[a, c, e], [b, d, f], [0, 0, 1]], SVG's matrix(a b c d e f); points are rows.


def matrix(a: float, b: float, c: float, d: float, e: float, f: float) -> np.ndarray:
    return np.array([[a, c, e], [b, d, f], [0.0, 0.0, 1.0]], dtype=np.float64)


IDENTITY = matrix(1, 0, 0, 1, 0, 0)
IDENTITY.setflags(write=False)


def translate(tx: float, ty: float = 0.0) -> np.ndarray:
    return matrix(1, 0, 0, 1, tx, ty)


def scale(sx: float, sy: float | None = None) -> np.ndarray:
    return matrix(sx, 0, 0, sx if sy is None else sy, 0, 0)


def rotate(degrees: float, cx: float = 0.0, cy: float = 0.0) -> np.ndarray:
    r = math.radians(degrees)
    c, s = math.cos(r), math.sin(r)
    m = matrix(c, s, -s, c, 0, 0)
    if cx or cy:
        m = translate(cx, cy) @ m @ translate(-cx, -cy)
    return m


def skew_x(degrees: float) -> np.ndarray:
    return matrix(1, 0, math.tan(math.radians(degrees)), 1, 0, 0)


def skew_y(degrees: float) -> np.ndarray:
    return matrix(1, math.tan(math.radians(degrees)), 0, 1, 0, 0)


def apply(m: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """*pts* (..., 2) mapped by *m*."""
    return pts @ m[:2, :2].T + m[:2, 2]


def stretch(m: np.ndarray) -> tuple[float, float]:
    """The largest and the smallest stretch of *m*'s linear part (its singular values)."""
    a, c, b, d = m[0, 0], m[0, 1], m[1, 0], m[1, 1]
    s1 = a * a + b * b + c * c + d * d
    det = abs(a * d - b * c)
    root = math.sqrt(max(0.0, s1 * s1 - 4 * det * det))
    big = math.sqrt(max(0.0, (s1 + root) / 2))
    small = det / big if big > 0 else 0.0
    return big, small


def invert(m: np.ndarray) -> np.ndarray | None:
    det = m[0, 0] * m[1, 1] - m[0, 1] * m[1, 0]
    big = max(abs(m[0, 0]), abs(m[0, 1]), abs(m[1, 0]), abs(m[1, 1]))
    if not math.isfinite(det) or big == 0 or abs(det) <= 1e-12 * big * big:
        return None
    return np.linalg.inv(m)


def finite(m: np.ndarray) -> bool:
    return bool(np.isfinite(m).all())


# --- the work a render may do -----------------------------------------------------------------------------------------

@dataclass
class Budget:
    """What one render may still spend; `spend` refuses past the bound. The bounds are generous for a layer a person
    or TASlation makes (a few thousand segments) and keep a hostile one to about a second of work."""

    points: int  # flattened polyline points
    crossings: int  # scanline crossings of the rasterizer
    pixels: int  # pixel work: coverage, paint and compositing per pixel of a region
    dashes: int  # dash pieces

    def spend(self, what: str, amount: int) -> None:
        left = getattr(self, what) - int(amount)
        if left < 0:
            raise Refused(f"the layer needs more drawing work than allowed ({what})")
        setattr(self, what, left)


# --- paths ------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Arc:
    """An elliptical arc in centre form: centre, radii, the x-axis rotation (radians), the start angle and the sweep
    (radians), and the exact end point."""

    cx: float
    cy: float
    rx: float
    ry: float
    phi: float
    theta: float
    sweep: float
    end: tuple[float, float]


@dataclass(frozen=True)
class Subpath:
    """A subpath: *start*, *pieces* (each an (n, 4, 2) array of cubic segments or an `Arc`), *closed* by Z, and
    *drawn* (it had a drawing command: "M x y" alone draws nothing, "M x y Z" is a zero-length subpath that a round or
    square cap shows)."""

    start: tuple[float, float]
    pieces: tuple
    closed: bool
    drawn: bool


def line_cubic(p0, p1) -> list:
    (x0, y0), (x1, y1) = p0, p1
    return [(x0, y0), (x0 + (x1 - x0) / 3, y0 + (y1 - y0) / 3), (x0 + 2 * (x1 - x0) / 3, y0 + 2 * (y1 - y0) / 3),
            (x1, y1)]


def quad_cubic(p0, q, p1) -> list:
    (x0, y0), (qx, qy), (x1, y1) = p0, q, p1
    return [(x0, y0), (x0 + 2 * (qx - x0) / 3, y0 + 2 * (qy - y0) / 3),
            (x1 + 2 * (qx - x1) / 3, y1 + 2 * (qy - y1) / 3), (x1, y1)]


def arc_from_endpoints(p0, rx: float, ry: float, angle: float, large: bool, sweep: bool, p1):
    """SVG's endpoint arc as an `Arc`, or a line (a list of 4 cubic points) where a radius is zero, or None where the
    end points are the same (the segment is left out, as SVG says)."""
    (x1, y1), (x2, y2) = p0, p1
    if x1 == x2 and y1 == y2:
        return None
    rx, ry = abs(rx), abs(ry)
    if rx == 0 or ry == 0:
        return line_cubic(p0, p1)
    phi = math.radians(angle % 360.0)
    cp, sp = math.cos(phi), math.sin(phi)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p = cp * dx + sp * dy
    y1p = -sp * dx + cp * dy
    lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry)
    if lam > 1:
        k = math.sqrt(lam)
        rx, ry = rx * k, ry * k
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    coef = math.sqrt(max(0.0, num / den)) if den > 0 else 0.0
    if large == sweep:
        coef = -coef
    cxp = coef * rx * y1p / ry
    cyp = -coef * ry * x1p / rx
    cx = cp * cxp - sp * cyp + (x1 + x2) / 2
    cy = sp * cxp + cp * cyp + (y1 + y2) / 2
    ux, uy = (x1p - cxp) / rx, (y1p - cyp) / ry
    vx, vy = (-x1p - cxp) / rx, (-y1p - cyp) / ry
    theta = math.atan2(uy, ux)
    dtheta = (math.atan2(vy, vx) - theta) % (2 * math.pi)
    if not sweep and dtheta > 0:
        dtheta -= 2 * math.pi
    elif sweep and dtheta < 0:
        dtheta += 2 * math.pi
    return Arc(cx, cy, rx, ry, phi, theta, dtheta, (x2, y2))


def ellipse_subpath(cx: float, cy: float, rx: float, ry: float) -> Subpath:
    """A full ellipse as one arc, starting at its rightmost point and running clockwise on the screen (as SVG's circle
    and ellipse do)."""
    return Subpath((cx + rx, cy), (Arc(cx, cy, rx, ry, 0.0, 0.0, 2 * math.pi, (cx + rx, cy)),), True, True)


def path_extent(subpaths) -> float:
    """The larger side of the box round *subpaths*' points and control points (a scale for tolerances)."""
    xs, ys = [], []
    for sp in subpaths:
        xs.append(sp.start[0])
        ys.append(sp.start[1])
        for piece in sp.pieces:
            if isinstance(piece, Arc):
                xs += [piece.cx - piece.rx - piece.ry, piece.cx + piece.rx + piece.ry]
                ys += [piece.cy - piece.rx - piece.ry, piece.cy + piece.rx + piece.ry]
            else:
                xs += [float(piece[..., 0].min()), float(piece[..., 0].max())]
                ys += [float(piece[..., 1].min()), float(piece[..., 1].max())]
    if not xs:
        return 0.0
    return max(max(xs) - min(xs), max(ys) - min(ys))


# --- flattening -------------------------------------------------------------------------------------------------------

MAX_STEPS = 4096  # a single curve is cut into at most so many chords


@dataclass
class Polyline:
    """A flattened subpath: *points* (n, 2), *corner* (n,) True where a segment of the path ends (the stroke's line join
    applies there), *closed*, *drawn* (see `Subpath`)."""

    points: np.ndarray
    corner: np.ndarray
    closed: bool
    drawn: bool


def _cubic_steps(block: np.ndarray, tol: float) -> np.ndarray:
    """The chords each cubic of *block* (m, 4, 2) is cut into to stay within *tol* of it."""
    p0, p1, p2, p3 = block[:, 0], block[:, 1], block[:, 2], block[:, 3]
    d1 = np.hypot(*(p0 - 2 * p1 + p2).T)
    d2 = np.hypot(*(p1 - 2 * p2 + p3).T)
    steps = np.ceil(np.sqrt(0.75 * np.maximum(d1, d2) / tol))
    return np.clip(np.nan_to_num(steps, nan=1.0), 1, MAX_STEPS).astype(np.int64)


def _flatten_cubics(block: np.ndarray, steps: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The points ending the chords of the cubics of *block* (m, 4, 2), *steps* chords each, and where each cubic
    ends."""
    p0, p1, p2, p3 = block[:, 0], block[:, 1], block[:, 2], block[:, 3]
    total = int(steps.sum())
    seg = np.repeat(np.arange(len(block)), steps)
    first = np.repeat(np.cumsum(steps) - steps, steps)
    j = np.arange(total) - first + 1
    n = steps[seg]
    t = (j / n)[:, None]
    u = 1.0 - t
    a0, a1, a2, a3 = p0[seg], p1[seg], p2[seg], p3[seg]
    pts = (u * u * u) * a0 + (3 * u * u * t) * a1 + (3 * u * t * t) * a2 + (t * t * t) * a3
    ends = j == n
    inner = ~ends
    if inner.any():
        # The inner points moved off the curve by h^2/12 of its second derivative across the curve (h the parameter
        # step), as `_flatten_arc` lifts an arc's: a chord lies |B''| h^2 / 8 inside a curve, so chords through points
        # on the curve lose area (3 % of a glyph's round of 5 px radius at the tolerance); so moved, the polygon keeps
        # the curve's area to second order and strays from it by 2/3 as much.
        tt, uu = t[inner], u[inner]
        second = 6 * (uu * (a0 - 2 * a1 + a2)[inner] + tt * (a1 - 2 * a2 + a3)[inner])
        tangent = 3 * (uu * uu * (a1 - a0)[inner] + 2 * uu * tt * (a2 - a1)[inner] + tt * tt * (a3 - a2)[inner])
        t2 = (tangent * tangent).sum(axis=1, keepdims=True)
        ok = t2[:, 0] > 1e-24
        across = second.copy()
        across[ok] -= tangent[ok] * ((second[ok] * tangent[ok]).sum(axis=1, keepdims=True) / t2[ok])
        across[~ok] = 0.0
        h = 1.0 / n[inner][:, None]
        pts[inner] -= across * (h * h / 12.0)
    pts[ends] = p3[seg[ends]]  # the exact end points
    return pts, ends


def _flatten_arc(arc: Arc, tol: float) -> tuple[np.ndarray, np.ndarray]:
    r = max(arc.rx, arc.ry)
    if tol >= r:
        step = math.pi / 2
    else:
        step = 2 * math.acos(1 - tol / r)
    n = int(min(MAX_STEPS, max(2, math.ceil(abs(arc.sweep) / max(step, 1e-9)))))
    t = arc.theta + arc.sweep * np.arange(1, n + 1) / n
    # The inner points lie on the ellipse scaled by sqrt(d / sin d) (d the angle step): the chords then cut off as much
    # as they add, so the polygon has the ellipse's area (chords on the ellipse itself would lose 1 - sin d / d of it,
    # 1.4 % on a circle of 5 px radius), and its largest distance from the ellipse is 2/3 of the chords' sagitta.
    d = abs(arc.sweep) / n
    k = math.sqrt(d / math.sin(d)) if 0 < d < math.pi else 1.0
    cp, sp = math.cos(arc.phi), math.sin(arc.phi)
    ex, ey = k * arc.rx * np.cos(t), k * arc.ry * np.sin(t)
    pts = np.stack([arc.cx + cp * ex - sp * ey, arc.cy + sp * ex + cp * ey], axis=1)
    pts[-1] = arc.end
    corner = np.zeros(n, dtype=bool)
    corner[-1] = True
    return pts, corner


def flatten(subpaths, tol: float, budget: Budget) -> list[Polyline]:
    """*subpaths* as polylines within *tol* (user units) of the curves."""
    # all the cubics of all the subpaths flattened at once (a path is mostly cubics: one call, not one a piece)
    blocks = [piece for sp in subpaths for piece in sp.pieces if not isinstance(piece, Arc)]
    flat: list = []
    if blocks:
        every = np.concatenate(blocks)
        steps = _cubic_steps(every, tol)
        budget.spend("points", int(steps.sum()))
        pts, ends = _flatten_cubics(every, steps)
        first_point = np.concatenate([[0], np.cumsum(steps)])
        cuts = first_point[np.cumsum([len(b) for b in blocks[:-1]], dtype=np.int64)]
        flat = list(zip(np.split(pts, cuts), np.split(ends, cuts)))
    flat.reverse()
    out = []
    for sp in subpaths:
        parts = [np.array([sp.start], dtype=np.float64)]
        corners = [np.array([True])]
        for piece in sp.pieces:
            if isinstance(piece, Arc):
                pts, corner = _flatten_arc(piece, tol)
                budget.spend("points", len(pts))
            else:
                pts, corner = flat.pop()
            parts.append(pts)
            corners.append(corner)
        out.append(Polyline(np.concatenate(parts), np.concatenate(corners), sp.closed, sp.drawn))
    return out


# --- dashes -----------------------------------------------------------------------------------------------------------

def dash(lines: list[Polyline], pattern: tuple[float, ...], offset: float, budget: Budget) -> list[Polyline]:
    """*lines* cut into dashes: *pattern* (user units, even length, positive sum) from *offset*, anew on each subpath.
    A zero-length dash keeps a tiny length along the path, so that its caps are drawn in the path's direction."""
    period = float(sum(pattern))
    bounds = np.cumsum(pattern)
    out = []
    for line in lines:
        pts, corner = line.points, line.corner
        if line.closed and len(pts) > 1:
            pts = np.concatenate([pts, pts[:1]])
            corner = np.concatenate([corner, corner[:1]])
        if len(pts) < 2:
            continue
        seg = np.hypot(*np.diff(pts, axis=0).T)
        s = np.concatenate([[0.0], np.cumsum(seg)])
        total = float(s[-1])
        if total <= 0:
            continue
        phase = offset % period
        periods = int(math.ceil((total + phase) / period)) + 1
        budget.spend("dashes", periods * len(pattern) // 2)
        starts = (np.arange(periods)[:, None] * period + np.concatenate([[0.0], bounds[:-1]])[None, :] - phase).ravel()
        ends = (np.arange(periods)[:, None] * period + bounds[None, :] - phase).ravel()
        on_a, on_b = starts[0::2], ends[0::2]
        keep = (on_b >= 0) & (on_a <= total)
        eps = max(total, 1.0) * 1e-7
        for a, b in zip(np.clip(on_a[keep], 0, total), np.clip(on_b[keep], 0, total)):
            if b - a < eps:  # a dot: a tiny piece along the path
                if a + eps <= total:
                    b = a + eps
                else:
                    a = b - eps
            i0 = int(np.searchsorted(s, a, side="right"))
            i1 = int(np.searchsorted(s, b, side="left"))
            pa = _at(pts, s, a, i0)
            pb = _at(pts, s, b, i1)
            mid = pts[i0:i1]
            piece = np.concatenate([[pa], mid, [pb]])
            cmid = corner[i0:i1]
            out.append(Polyline(piece, np.concatenate([[True], cmid, [True]]), False, True))
    return out


def _at(pts: np.ndarray, s: np.ndarray, at: float, i: int) -> np.ndarray:
    i = min(max(i, 1), len(s) - 1)
    span = s[i] - s[i - 1]
    f = 0.0 if span <= 0 else (at - s[i - 1]) / span
    return pts[i - 1] + (pts[i] - pts[i - 1]) * min(max(f, 0.0), 1.0)


# --- strokes ----------------------------------------------------------------------------------------------------------

def _arc_steps(angle: float, hw: float, tol: float) -> int:
    if tol >= hw:
        step = math.pi / 2
    else:
        step = 2 * math.acos(1 - tol / hw)
    return int(min(MAX_STEPS, max(1, math.ceil(angle / max(step, 1e-9)))))


def _lift(step: np.ndarray) -> np.ndarray:
    """sqrt(d / sin d) for angle steps *d*: the radius that gives a polygon of chords its arc's area
    (`_flatten_arc`)."""
    d = np.clip(np.abs(step), 1e-12, math.pi - 1e-9)
    return np.sqrt(d / np.sin(d))


def _fan(centres: np.ndarray, a0: np.ndarray, sweep: np.ndarray, hw: float, steps: int,
         with_centre: bool) -> np.ndarray:
    """Pie slices (with their centre) or half discs (without) of radius *hw*: from angle *a0* through *sweep*; the
    inner arc points lifted so that each slice has its exact area, the ends exact (they meet the segments' sides)."""
    f = np.linspace(0.0, 1.0, steps + 1)
    ang = a0[:, None] + sweep[:, None] * f[None, :]
    radius = np.full(ang.shape, hw)
    if steps > 1:
        radius[:, 1:-1] *= _lift(sweep / steps)[:, None]
    arc = centres[:, None, :] + radius[..., None] * np.stack([np.cos(ang), np.sin(ang)], axis=2)
    if with_centre:
        return np.concatenate([centres[:, None, :], arc], axis=1)
    return arc


def _positive(polys: np.ndarray) -> np.ndarray:
    """*polys* (m, k, 2) each turned to positive signed area (so that nonzero fills their union)."""
    x, y = polys[..., 0], polys[..., 1]
    area = (x[:, :-1] * y[:, 1:] - x[:, 1:] * y[:, :-1]).sum(axis=1) + x[:, -1] * y[:, 0] - x[:, 0] * y[:, -1]
    flip = area < 0
    if flip.any():
        polys = polys.copy()
        polys[flip] = polys[flip, ::-1]
    return polys


def _dedup(line: Polyline, eps: float) -> tuple[np.ndarray, np.ndarray]:
    pts, corner = line.points, line.corner
    if len(pts) < 2:
        return pts, corner
    step = np.hypot(*np.diff(pts, axis=0).T)
    keep = np.concatenate([[True], step > eps])
    idx = np.flatnonzero(keep)
    merged = np.maximum.reduceat(corner.astype(np.int8), idx).astype(bool)
    pts = pts[idx]
    if line.closed and len(pts) > 1 and math.hypot(*(pts[-1] - pts[0])) <= eps:
        merged[0] |= merged[-1]
        pts, merged = pts[:-1], merged[:-1]
    return pts, merged


def stroke(lines: list[Polyline], hw: float, cap: str, join: str, miterlimit: float, tol: float,
           budget: Budget) -> list[np.ndarray]:
    """The stroke outline of *lines* with half width *hw*, as batches of polygons (m, k, 2), each positively oriented.
    *tol* bounds the error of round joins and caps (user units)."""
    batches: list[np.ndarray] = []
    round_corners: list[tuple] = []  # (centres, a0, sweep) for round joins at corners
    round_inner: list[tuple] = []  # ... and inside curves
    scale = max((float(np.abs(line.points).max()) for line in lines if len(line.points)), default=1.0)
    eps = max(scale, hw, 1.0) * 1e-12
    half_steps = _arc_steps(math.pi, hw, tol)
    for line in lines:
        pts, corner = _dedup(line, eps)
        n = len(pts)
        if n == 1:
            if not line.drawn or cap == "butt":
                continue
            p = pts[0]
            if cap == "round":
                ang = np.linspace(0, 2 * math.pi, 2 * half_steps + 1)[:-1]
                r = hw * float(_lift(np.array(math.pi / half_steps)))
                batches.append((p + r * np.stack([np.cos(ang), np.sin(ang)], axis=1))[None])
            else:
                batches.append(np.array([[[p[0] - hw, p[1] - hw], [p[0] + hw, p[1] - hw], [p[0] + hw, p[1] + hw],
                                          [p[0] - hw, p[1] + hw]]]))
            continue
        closed = line.closed and n > 2
        if closed:
            a, b = pts, np.roll(pts, -1, axis=0)
        else:
            a, b = pts[:-1], pts[1:]
        d = b - a
        length = np.hypot(d[:, 0], d[:, 1])
        u = d / length[:, None]
        nrm = np.stack([-u[:, 1], u[:, 0]], axis=1) * hw
        budget.spend("points", 4 * len(a))
        batches.append(np.stack([a + nrm, b + nrm, b - nrm, a - nrm], axis=1))
        # joins
        if closed:
            vi = np.arange(n)
            prev, nxt = (vi - 1) % n, vi
            centres, is_corner = pts, corner
        else:
            vi = np.arange(1, n - 1)
            prev, nxt = vi - 1, vi
            centres, is_corner = pts[1:-1], corner[1:-1]
        if len(vi):
            u0, u1 = u[prev], u[nxt]
            cross = u0[:, 0] * u1[:, 1] - u0[:, 1] * u1[:, 0]
            dot = (u0 * u1).sum(axis=1)
            turn = np.arctan2(np.abs(cross), dot)
            active = turn > 1e-9
            side = np.where(cross > 0, -1.0, 1.0)
            o0 = nrm[prev] * side[:, None]
            o1 = nrm[nxt] * side[:, None]
            kind = np.where(is_corner, {"miter": 0, "bevel": 1, "round": 2}[join], 2)
            # bevel and miter (a miter past the limit is a bevel)
            ratio = 1.0 / np.maximum(np.cos(turn / 2), 1e-12)
            miter = active & (kind == 0) & (ratio <= miterlimit)
            bevel = active & ((kind == 1) | ((kind == 0) & (ratio > miterlimit)))
            if miter.any():
                c, p0, p1 = centres[miter], o0[miter], o1[miter]
                bis = p0 + p1
                bis = bis / np.hypot(bis[:, 0], bis[:, 1])[:, None]
                tip = c + bis * (hw * ratio[miter])[:, None]
                batches.append(np.stack([c, c + p0, tip, c + p1], axis=1))
            if bevel.any():
                c = centres[bevel]
                batches.append(np.stack([c, c + o0[bevel], c + o1[bevel]], axis=1))
            rnd = active & (kind == 2)
            if rnd.any():
                c, p0, p1 = centres[rnd], o0[rnd], o1[rnd]
                a0 = np.arctan2(p0[:, 1], p0[:, 0])
                sweep = np.arctan2(p0[:, 0] * p1[:, 1] - p0[:, 1] * p1[:, 0], (p0 * p1).sum(axis=1))
                back = np.abs(cross[rnd]) <= 1e-12  # a turn back: the half disc ahead of the vertex
                if back.any():
                    ahead = u0[rnd][back]
                    mid = np.stack([np.cos(a0[back] + math.pi / 2), np.sin(a0[back] + math.pi / 2)], axis=1)
                    sweep[back] = np.where((mid * ahead).sum(axis=1) >= 0, math.pi, -math.pi)
                corner_r = is_corner[rnd]  # (a corner here has the round join; the others lie inside curves)
                if corner_r.any():
                    round_corners.append((c[corner_r], a0[corner_r], sweep[corner_r]))
                if (~corner_r).any():
                    round_inner.append((c[~corner_r], a0[~corner_r], sweep[~corner_r]))
        # caps
        if not closed and cap != "butt":
            ends = np.stack([pts[0], pts[-1]])
            out_dir = np.stack([-u[0], u[-1]])
            if cap == "square":
                e = out_dir * hw
                nn = np.stack([-out_dir[:, 1], out_dir[:, 0]], axis=1) * hw
                batches.append(np.stack([ends + nn, ends + nn + e, ends - nn + e, ends - nn], axis=1))
            else:
                a0 = np.arctan2(out_dir[:, 1], out_dir[:, 0]) + math.pi / 2
                batches.append(_fan(ends, a0, np.full(2, -math.pi), hw, half_steps, False))
    for group in (round_corners, round_inner):
        if not group:
            continue
        c = np.concatenate([g[0] for g in group])
        a0 = np.concatenate([g[1] for g in group])
        sweep = np.concatenate([g[2] for g in group])
        steps = _arc_steps(float(np.abs(sweep).max()), hw, tol)
        budget.spend("points", len(c) * (steps + 2))
        batches.append(_fan(c, a0, sweep, hw, steps, True))
    return [_positive(b) for b in batches if len(b)]
