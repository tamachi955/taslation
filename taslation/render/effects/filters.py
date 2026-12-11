"""The treatment stage: the letter shapes trembled, dry-brushed, cracked - three treatments that work on any script.

Each has a strength (0 to 1), a scale (em: the size of its detail), a direction where it has one (degrees
counter-clockwise as seen) and the seed; every noise it uses lies in em space (`noise`) and every made-up path is drawn
from em-space points, so that the lettering at twice the size has the same look. They act, in the order of
`settings.FILTERS`, on `Shapes`:

* the *silhouette* (coverage): what the strokes ring and the shadow falls from - moved by "tremble";
* *holes* knocked out of the fill alone, the rings round it kept - "dry-brush" streaks;
* *cuts* knocked out of the lettering whole, fill, rings, shadow and all - "cracks" and chips.

What each does (the em figures at strength 1):

* tremble: the outline moved by smooth noise of *scale* em (and a third of it), at most 0.7 of the scale: a trembling,
  jagged edge;
* dry-brush: streaks along *angle*, *scale* em wide and some ten times as long, knocked out of the fill - few where a
  letter's stroke starts, nearly all of them where it ends (each letter measured on its own, `canvas.progress`);
* cracks: cracks of three to six segments of about *scale* em, 0.07 em wide tapering to nothing, roughly along *angle*
  (within 60 degrees either way), one to two and a half to the square em of lettering, and twice as many chips bitten
  out of the outline. Each crack's and chip's numbers are keyed by what they are for, so a start refused at one size
  (on a letter's edge) and taken at another changes that crack alone.

None of them draws past the letters' own outline by more than the tremble's reach (`margin`): nothing leaves the
lettering's room.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from . import noise
from .canvas import Canvas, progress, sdf
from .settings import Filter

STREAMS = {"dry-brush": 201, "tremble": 211, "cracks": 241}
TREMBLE = 0.7  # the most the tremble moves the outline, as a share of its scale (at strength 1)


@dataclass
class Shapes:
    """The coverage maps the filters change (float 0..1, one shape): see the module."""

    silhouette: np.ndarray
    holes: np.ndarray | None = None
    cuts: np.ndarray | None = None

    def add(self, name: str, values: np.ndarray) -> None:
        old = getattr(self, name)
        setattr(self, name, values if old is None else np.maximum(old, values))


def _soft(value: np.ndarray, level: np.ndarray | float, band: float) -> np.ndarray:
    """1 where *value* is under *level*, 0 over it, a ramp *band* wide between (the edge's anti-aliasing)."""
    return np.clip((level - value) / max(band, 1e-6) + 0.5, 0.0, 1.0).astype(np.float32)


def _direction(angle: float) -> tuple[float, float]:
    """The unit vector of a direction (working and em coordinates: y down)."""
    r = math.radians(angle)
    return math.cos(r), -math.sin(r)


def dry_brush(f: Filter, s: Shapes, c: Canvas, stream: int) -> None:
    dx, dy = _direction(f.angle)
    u, v = c.uv()
    along = u * dx + v * dy
    across = -u * dy + v * dx
    n = noise.fbm(across / f.scale, along / (f.scale * 10.0), c.seed, stream, 2)
    m = 0.5 + 0.5 * np.clip(n / 0.55, -1.0, 1.0)  # (value noise piles up round 0: spread to about [0, 1])
    g = progress(s.silhouette, f.angle, 0)
    level = f.strength * (0.08 + 0.92 * g ** 1.5)
    band = 0.5 / (f.scale * c.px)  # (about a working pixel across a streak's edge)
    s.add("holes", _soft(m, level, band) * (s.silhouette > 0))


def tremble(f: Filter, s: Shapes, c: Canvas, stream: int) -> None:
    u, v = c.uv()
    amp = f.strength * f.scale * TREMBLE * c.px
    if amp <= 0.05:
        return
    nx = noise.fbm(u / f.scale, v / f.scale, c.seed, stream, 2)
    ny = noise.fbm(u / f.scale, v / f.scale, c.seed, stream + 1, 2)
    h, w = s.silhouette.shape
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    mx, my = gx + nx * amp, gy + ny * amp
    for name in ("silhouette", "holes"):
        img = getattr(s, name)
        if img is not None:
            setattr(s, name, cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0))


def cracks(f: Filter, s: Shapes, c: Canvas, stream: int) -> None:
    sil = s.silhouette
    inside = sil >= 0.5
    rows = np.flatnonzero(inside.any(axis=1))
    cols = np.flatnonzero(inside.any(axis=0))
    if rows.size == 0 or f.strength <= 0:
        return
    u0, v0 = c.em_of(c.left + cols[0], c.top + rows[0])
    u1, v1 = c.em_of(c.left + cols[-1], c.top + rows[-1])
    u0, v0, u1, v1 = float(u0), float(v0), float(u1), float(v1)
    area = max(0.01, (u1 - u0) * (v1 - v0))
    count = int(min(48, max(1, round(f.strength * area * 2.5))))
    h, w = sil.shape
    cut = np.zeros((h, w), np.uint8)
    dist = sdf(sil)
    # every random number is keyed by what it is for (the crack, its branch, its step; the chip, its try), never by
    # a running count: a start taken at one size and refused at another (on a letter's edge) changes that crack alone

    def key(*parts: int) -> int:
        out = 0
        for p in parts:
            out = out * 1009 + int(p)
        return out

    def at(u: float, v: float) -> tuple[float, float]:
        x, y = c.working(u, v)
        return x - c.left, y - c.top

    def inside_at(u: float, v: float) -> bool:
        x, y = at(u, v)
        xi, yi = int(round(x)), int(round(y))
        return 0 <= xi < w and 0 <= yi < h and bool(inside[yi, xi])

    def quad(p: tuple[float, float], q: tuple[float, float], wp: float, wq: float) -> None:
        (px, py), (qx, qy) = at(*p), at(*q)
        ex, ey = qx - px, qy - py
        n = math.hypot(ex, ey)
        if n < 1e-6:
            return
        nx, ny = -ey / n, ex / n
        a, b = wp * c.px / 2.0, wq * c.px / 2.0
        pts = np.array([[px + nx * a, py + ny * a], [qx + nx * b, qy + ny * b], [qx - nx * b, qy - ny * b],
                        [px - nx * a, py - ny * a]])
        cv2.fillConvexPoly(cut, np.round(pts * 16).astype(np.int32), 255, cv2.LINE_AA, shift=4)
        if a >= 0.5:
            cv2.circle(cut, (int(round(px * 16)), int(round(py * 16))), int(round(a * 16)), 255, -1, cv2.LINE_AA,
                       shift=4)

    def crack(u: float, v: float, heading: float, width: float, steps: int, name: int) -> None:
        """A crack from (u, v) along *heading*, *steps* segments, tapering from *width* em; *name* keys its numbers
        (a branch's: its parent's times 4 plus 1 to 3)."""
        points = [(u, v)]
        for j in range(steps):
            heading += (noise.unit(c.seed, stream + 1, key(name, j)) - 0.5) * 70.0
            step = f.scale * (0.6 + 0.8 * noise.unit(c.seed, stream + 2, key(name, j)))
            u += step * math.cos(math.radians(heading))
            v -= step * math.sin(math.radians(heading))
            points.append((u, v))
        for j in range(len(points) - 1):
            wp = width * (1.0 - j / len(points))
            wq = width * (1.0 - (j + 1) / len(points))
            quad(points[j], points[j + 1], wp, wq)
            if name % 4 == 0 and j == len(points) // 2 and noise.unit(c.seed, stream + 3, name) < 0.35:
                side = 1.0 if noise.unit(c.seed, stream + 4, name) < 0.5 else -1.0
                crack(*points[j], heading + side * 50.0, wp * 0.7, max(2, steps // 2), name + 1)

    for i in range(count):
        for attempt in range(8):
            u = u0 + (u1 - u0) * noise.unit(c.seed, stream + 5, key(i, attempt))
            v = v0 + (v1 - v0) * noise.unit(c.seed, stream + 6, key(i, attempt))
            if inside_at(u, v):
                break
        else:
            continue
        heading = f.angle + (noise.unit(c.seed, stream + 7, i) - 0.5) * 120.0
        steps = 3 + int(noise.unit(c.seed, stream + 8, i) * 4)
        width = 0.02 + 0.05 * f.strength
        back_heading = heading + 180.0  # (a crack runs both ways from where it starts)
        crack(u, v, heading, width, steps, 8 * i)
        crack(u, v, back_heading, width * 0.8, max(2, steps - 1), 8 * i + 4)
    for i in range(count * 2):  # chips bitten out of the outline
        for attempt in range(12):
            u = u0 + (u1 - u0) * noise.unit(c.seed, stream + 9, key(i, attempt))
            v = v0 + (v1 - v0) * noise.unit(c.seed, stream + 10, key(i, attempt))
            x, y = at(u, v)
            xi, yi = int(round(x)), int(round(y))
            if 0 <= xi < w and 0 <= yi < h and abs(dist[yi, xi]) < 0.04 * c.px:
                break
        else:
            continue
        r = f.scale * 0.5 * (0.4 + 0.6 * f.strength)
        start = noise.unit(c.seed, stream + 11, i) * 360.0
        pts = []
        for j in range(3):
            ang = math.radians(start + j * 120.0 + (noise.unit(c.seed, stream + 12, key(i, j)) - 0.5) * 50.0)
            rr = r * (0.4 + 0.6 * noise.unit(c.seed, stream + 13, key(i, j)))
            pts.append(at(u + rr * math.cos(ang), v - rr * math.sin(ang)))
        cv2.fillConvexPoly(cut, np.round(np.array(pts) * 16).astype(np.int32), 255, cv2.LINE_AA, shift=4)
    s.add("cuts", cut.astype(np.float32) / 255.0)


KINDS = {"tremble": tremble, "dry-brush": dry_brush, "cracks": cracks}


def reach(f: Filter) -> float:
    """How far (em) a treatment moves the letters' outline outward at the most (the tremble's noise, at most its
    reach either way and both ways at once; the others only take away)."""
    return f.strength * f.scale * TREMBLE * math.sqrt(2.0) if f.kind == "tremble" else 0.0


def margin(f: Filter) -> float:
    """How far (em) a treatment may take the lettering past its box."""
    return reach(f)


def run(filters: tuple[Filter, ...], shapes: Shapes, c: Canvas) -> None:
    """The *filters* in their order on *shapes*, each with its own stream of random numbers (by its kind: one of each
    kind, so that adding one leaves the marks of the others as they were)."""
    for f in filters:
        if f.strength > 0:
            KINDS[f.kind](f, shapes, c, STREAMS[f.kind])
