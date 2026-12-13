"""Closed outlines as cubic Bezier curves, for the layers TASlation writes (the lettering as outlines, sharp at any
size): round 1 of the developer measurement of the translation file's layers (`tools/layer_bench.py`), moved here
unchanged. `vectorise` traces a coverage (contours with holes on the coverage scaled up `UP` times, each moved half a
pixel off its filled side, smoothed, sampled every 0.5 px, its corners found and snapped) and `fit_closed` fits each
outline within a tolerance by Schneider's method (chord-length parameters, Newton steps on them, a split at the worst
point); `ring_curves` does the same for a polygon's ring; `svg_path` writes curves or polygons as path data."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

UP = 4  # the vectorising's contours are taken on the coverage scaled up this many times


def _bez(b: np.ndarray, t: np.ndarray) -> np.ndarray:
    mt = 1 - t
    return ((mt ** 3)[:, None] * b[0] + (3 * mt * mt * t)[:, None] * b[1] + (3 * mt * t * t)[:, None] * b[2]
            + (t ** 3)[:, None] * b[3])


def _bez1(b: np.ndarray, t: np.ndarray) -> np.ndarray:
    mt = 1 - t
    return (3 * mt * mt)[:, None] * (b[1] - b[0]) + (6 * mt * t)[:, None] * (b[2] - b[1]) + (3 * t * t)[:, None] * (
        b[3] - b[2])


def _bez2(b: np.ndarray, t: np.ndarray) -> np.ndarray:
    return (6 * (1 - t))[:, None] * (b[2] - 2 * b[1] + b[0]) + (6 * t)[:, None] * (b[3] - 2 * b[2] + b[1])


def _unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-12 else np.array([1.0, 0.0])


def _generate(d: np.ndarray, u: np.ndarray, t1: np.ndarray, t2: np.ndarray) -> np.ndarray:
    """The cubic through d[0] and d[-1] with tangents *t1* and *t2* (t2 pointing back) whose two handles fit the
    points *d* at the parameters *u* best (least squares, Schneider's)."""
    b0, b1, b2, b3 = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3
    a1, a2 = b1[:, None] * t1, b2[:, None] * t2
    c00, c01, c11 = float((a1 * a1).sum()), float((a1 * a2).sum()), float((a2 * a2).sum())
    tmp = d - (b0 + b1)[:, None] * d[0] - (b2 + b3)[:, None] * d[-1]
    x0, x1 = float((a1 * tmp).sum()), float((a2 * tmp).sum())
    det = c00 * c11 - c01 * c01
    seg = float(np.linalg.norm(d[-1] - d[0]))
    al = ar = seg / 3
    if abs(det) > 1e-12:
        l_, r_ = (x0 * c11 - x1 * c01) / det, (c00 * x1 - c01 * x0) / det
        if l_ > 1e-6 * seg and r_ > 1e-6 * seg:
            al, ar = l_, r_
    return np.array([d[0], d[0] + al * t1, d[-1] + ar * t2, d[-1]])


def fit_cubic(d: np.ndarray, t1: np.ndarray, t2: np.ndarray, tol: float, depth: int = 0) -> list[np.ndarray]:
    """Cubic Bezier curves through the points *d* within *tol* px (Schneider's fit: chord-length parameters, Newton
    steps on them, a split at the worst point with the tangent there)."""
    n = len(d)
    if n <= 2 or depth > 30:
        dist = float(np.linalg.norm(d[-1] - d[0])) / 3
        return [np.array([d[0], d[0] + t1 * dist, d[-1] + t2 * dist, d[-1]])]
    seg = np.linalg.norm(np.diff(d, axis=0), axis=1)
    u = np.concatenate([[0.0], np.cumsum(seg)])
    u = u / max(u[-1], 1e-12)
    b = _generate(d, u, t1, t2)
    err2 = ((_bez(b, u) - d) ** 2).sum(axis=1)
    worst = int(np.argmax(err2[1:-1])) + 1 if n > 2 else 1
    if err2.max() <= tol * tol:
        return [b]
    if err2.max() <= 4 * tol * tol:
        for _ in range(4):
            q_ = _bez(b, u) - d
            q1, q2 = _bez1(b, u), _bez2(b, u)
            num = (q_ * q1).sum(axis=1)
            den = (q1 * q1).sum(axis=1) + (q_ * q2).sum(axis=1)
            step = np.divide(num, den, out=np.zeros_like(num), where=np.abs(den) > 1e-12)  # (no 0/0 warned of)
            u = np.clip(u - step, 0.0, 1.0)
            b = _generate(d, u, t1, t2)
            err2 = ((_bez(b, u) - d) ** 2).sum(axis=1)
            worst = int(np.argmax(err2[1:-1])) + 1
            if err2.max() <= tol * tol:
                return [b]
    tc = _unit(d[max(0, worst - 3)] - d[min(n - 1, worst + 3)])
    return fit_cubic(d[:worst + 1], t1, tc, tol, depth + 1) + fit_cubic(d[worst:], -tc, t2, tol, depth + 1)


def _smooth_closed(p: np.ndarray, sigma: float) -> np.ndarray:
    k = int(3 * sigma) + 1
    w = np.exp(-0.5 * (np.arange(-k, k + 1) / sigma) ** 2)
    w /= w.sum()
    ext = np.concatenate([p[-k:], p, p[:k]])
    return np.stack([np.convolve(ext[:, i], w, mode="valid") for i in range(2)], axis=1)


def _resample_closed(p: np.ndarray, step: float) -> np.ndarray:
    q_ = np.concatenate([p, p[:1]])
    seg = np.linalg.norm(np.diff(q_, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    n = max(8, int(s[-1] / step))
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(t, s, q_[:, 0]), np.interp(t, s, q_[:, 1])], axis=1)


def corners_of(p: np.ndarray) -> list[int]:
    """The corners of a closed outline *p* (points 0.5 px apart): a turn of 50 degrees or more over 1.5 px each way,
    the sharpest within that."""
    n = len(p)
    k = 3
    a, b = p - np.roll(p, k, axis=0), np.roll(p, -k, axis=0) - p
    cos = (a * b).sum(axis=1) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) + 1e-12)
    turn = np.degrees(np.arccos(np.clip(cos, -1, 1)))
    peak = np.ones(n, bool)
    for s in range(1, k + 1):
        peak &= (turn >= np.roll(turn, s)) & (turn > np.roll(turn, -s))
    return list(np.flatnonzero((turn >= 50) & peak))


def snap_corners(p: np.ndarray, corners: list[int]) -> np.ndarray:
    """*p* with each corner moved to where the lines fitted to its two sides (1 to 4 px from it) meet, when that is
    within 1.5 px: the smoothing and the contour's own pixels round a corner off, and curves fitted from the rounded
    point bulged past the side (polygons cut it)."""
    n = len(p)
    out = p.copy()
    for c in corners:
        lines = []
        for sign in (1, -1):
            pts = p[[(c + sign * j) % n for j in range(2, 9)]]
            centre = pts.mean(axis=0)
            _, _, vt = np.linalg.svd(pts - centre)
            lines.append((centre, vt[0]))
        (p1, d1), (p2, d2) = lines
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 0.2:
            continue
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        hit = p1 + t * d1
        if np.linalg.norm(hit - p[c]) <= 1.5:
            out[c] = hit
    return out


def fit_closed(p: np.ndarray, corners: list[int], tol: float) -> list[np.ndarray]:
    """A closed outline *p* (points 0.5 px apart, its *corners* snapped) as cubic curves: split at the corners, each
    piece fitted within *tol* (`fit_cubic`); an outline without corners is split in two with the tangent kept
    across."""
    n = len(p)
    corners = list(corners)
    smooth = not corners
    if smooth:
        corners = [0, n // 2]
    out: list[np.ndarray] = []
    for j, c in enumerate(corners):
        e = corners[(j + 1) % len(corners)]
        idx = np.arange(c, e + 1) if e > c else np.concatenate([np.arange(c, n), np.arange(0, e + 1)])
        d = p[idx]
        if len(d) < 2:
            continue
        if smooth:
            t1 = _unit(p[(c + 3) % n] - p[(c - 3) % n])
            t2 = -_unit(p[(e + 3) % n] - p[(e - 3) % n])
        else:  # (at a corner, over 3 px of the side: the smoothing rounds the corner's first pixel)
            j = max(1, min(6, len(d) // 3))
            t1 = _unit(d[j] - d[0])
            t2 = _unit(d[-1 - j] - d[-1])
        out += fit_cubic(d, t1, t2, tol)
    return out


@dataclass
class Shape:
    """A shape's outlines in the writer's crop (its continuous coordinates): cubic curves per subpath, and polygons
    of the same tolerance; the share of its area in pieces too small to keep."""

    curves: list[list[np.ndarray]]
    polys: list[np.ndarray]
    dropped: float
    perimeter: float  # px: the outline's length before fitting


def vectorise(cov: np.ndarray, tol: float, least: float = 1.0) -> Shape:
    """The shape where coverage *cov* (0-1, the writer's crop) is half or more, as closed outlines: contours with
    holes (OpenCV, on the coverage scaled up `UP` times by a cubic), each moved half a pixel off its filled side
    (where the coverage crosses a half), smoothed, sampled every 0.5 px, and fitted within *tol* px (`fit_closed`;
    `cv2.approxPolyDP` for the polygons). Pieces and holes under *least* px of area are dropped."""
    big = cv2.resize(cov.astype(np.float32), None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
    binm = (big >= 0.5).astype(np.uint8)
    contours, _ = cv2.findContours(binm, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    total = max(1.0, float(binm.sum()) / UP / UP)
    curves, polys, dropped, perim = [], [], 0.0, 0.0
    h, w = binm.shape
    for cnt in contours:
        area = abs(cv2.contourArea(cnt)) / UP / UP
        p = cnt[:, 0, :].astype(np.float64)
        if len(p) < 6 or area < least:
            dropped += area
            continue
        t = np.roll(p, -2, axis=0) - np.roll(p, 2, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        nrm = np.stack([t[:, 1], -t[:, 0]], axis=1)
        probe = np.round(p + 1.5 * nrm).astype(int)
        probe[:, 0] = np.clip(probe[:, 0], 0, w - 1)
        probe[:, 1] = np.clip(probe[:, 1], 0, h - 1)
        if binm[probe[:, 1], probe[:, 0]].mean() > 0.5:
            nrm = -nrm
        p = _smooth_closed(p + 0.5 * nrm, 1.5)
        p = (p + 0.5) / UP
        p = _resample_closed(p, 0.5)
        perim += float(np.linalg.norm(np.diff(np.concatenate([p, p[:1]]), axis=0), axis=1).sum())
        corners = corners_of(p)
        p = snap_corners(p, corners)
        curves.append(fit_closed(p, corners, tol))
        polys.append(cv2.approxPolyDP(p.astype(np.float32).reshape(-1, 1, 2), tol, True)[:, 0, :].astype(np.float64))
    return Shape(curves, polys, dropped / total, perim)


def svg_path(subpaths: list[Any], unit: float, curves: bool) -> str:
    """The SVG path data of *subpaths* (curves, or polygons) in whole units of *unit* px, relative steps."""
    parts = []
    for sp in subpaths:
        if curves:
            if not sp:
                continue
            pts = np.round(np.array([sp[0][0]] + [x for b in sp for x in b[1:]]) / unit).astype(int)
            out = [f"M{pts[0][0]} {pts[0][1]}c"]
            cur = pts[0]
            nums = []
            for i in range(1, len(pts), 3):
                c1, c2, e = pts[i] - cur, pts[i + 1] - cur, pts[i + 2] - cur
                nums.append(f"{c1[0]} {c1[1]} {c2[0]} {c2[1]} {e[0]} {e[1]}")
                cur = pts[i + 2]
            out.append(" ".join(nums))
            parts.append("".join(out) + "z")
        else:
            pts = np.round(np.asarray(sp) / unit).astype(int)
            if len(pts) < 3:
                continue
            steps = np.diff(pts, axis=0)
            parts.append(f"M{pts[0][0]} {pts[0][1]}l" + " ".join(f"{a} {b}" for a, b in steps) + "z")
    return "".join(parts)


def ring_curves(ring: np.ndarray, tol: float) -> list[np.ndarray]:
    """A closed polygon *ring* (px, a point where its direction changes) as cubic curves within *tol* px: sampled as
    `vectorise` samples a contour (every quarter pixel scaled up `UP` times, smoothed alike, every 0.5 px), its
    corners found and snapped, then fitted (`fit_closed`). An empty list for a ring of no size."""
    p = np.asarray(ring, np.float64).reshape(-1, 2)
    if len(p) < 3 or float(np.ptp(p[:, 0])) + float(np.ptp(p[:, 1])) < 1e-6:
        return []
    p = _resample_closed(p * UP, 1.0)
    p = _smooth_closed(p, 1.5) / UP
    p = _resample_closed(p, 0.5)
    corners = corners_of(p)
    p = snap_corners(p, corners)
    return fit_closed(p, corners, tol)


__all__ = ["UP", "Shape", "corners_of", "fit_closed", "fit_cubic", "ring_curves", "snap_corners", "svg_path",
           "vectorise"]
