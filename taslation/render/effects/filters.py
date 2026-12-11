"""The filter stage: the letter shapes, as warped, roughened, dragged, doubled, cracked, inked thick and thin.

Each filter has a strength (0 to 1), a scale (em: the size of its detail), a direction where it has one (degrees
counter-clockwise as seen) and the seed; every noise it uses lies in em space (`noise`) and every made-up path is drawn
from em-space points, so that the lettering at twice the size has the same look. They act on `Shapes`:

* the *silhouette* (coverage): what the strokes ring and the shadow falls from - changed by "rough" (the outline moved
  by noise), "speed" (tails added), "contrast" (grown where a stroke starts, shrunk where it ends);
* *holes* knocked out of the fill alone, the rings round it kept - "dry-brush" streaks;
* *ink* added to the fill outside the silhouette - "rough"'s spatter;
* *ghosts* drawn under the strokes in the fill's colour - "shake";
* *cuts* knocked out of the lettering whole, fill, rings, shadow and all - "cracks" and chips.

What each does (the em figures at strength 1):

* dry-brush: streaks along *angle*, *scale* em wide and some ten times as long, knocked out of the fill - few where a
  letter's stroke starts, nearly all of them where it ends (each letter measured on its own, `canvas.progress`).
* rough: the outline moved by smooth noise of *scale* em (and a third of it), at most 0.7 of the scale; with *spatter*
  drops of ink of about a third of the scale beside it, out to half an em, thinning with the distance.
* speed: tails dragged towards *angle* out to 2 em, in streaks *scale* em apart of lengths of their own, behind the
  lettering only (none over a letter, in its counters or between two letters or two words on its line: a row that
  passes within `SPEED_CLEAR` em of a letter further on gets none); a tail keeps the thickness
  of what it leaves only near it and thins to a point (the letters' cross-section blurred a little and cut at half its
  height as it fades).

The speed tails and the spatter's drops are decorations: where the canvas has a *room* (`Canvas.room`: the bubble's
interior the lettering was fitted to) they lie inside it - a tail fades faster so that it ends before the room does
(`_quickened`), then anything past it is cut -, so that they never cross the bubble's outline; the letters give way
to nothing for them (the fit leaves them out). Lettering on a drawing has no room: they keep their length.
* shake: two ghost outlines of the letters, 0.2 em either way along *angle* (the second at 0.6 of it, each moved a
  little across by the seed), lines a third of *scale* em wide.
* cracks: cracks of three to six segments of about *scale* em, 0.07 em wide tapering to nothing, roughly along *angle*
  (within 60 degrees either way), one to two and a half to the square em of lettering, and twice as many chips bitten
  out of the outline. Each crack's and chip's numbers are keyed by what they are for, so a start refused at one size
  (on a letter's edge) and taken at another changes that crack alone.
* contrast: the strokes thicker by 0.09 em where a letter starts along *angle* and thinner by as much where it ends,
  the change wavering by noise of *scale* em (as a brush pressed and lifted).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from . import noise
from .canvas import Canvas, progress, sdf, shifted
from .settings import Filter

STREAMS = {"dry-brush": 201, "rough": 211, "speed": 221, "shake": 231, "cracks": 241, "contrast": 251}
SPEED_CLEAR = 0.5  # em across a tail's row within which a letter further on stops it


@dataclass
class Shapes:
    """The coverage maps the filters change (float 0..1, one shape): see the module."""

    silhouette: np.ndarray
    holes: np.ndarray | None = None
    ink: np.ndarray | None = None
    ghosts: np.ndarray | None = None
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


def rough(f: Filter, s: Shapes, c: Canvas, stream: int) -> None:
    u, v = c.uv()
    amp = f.strength * f.scale * 0.7 * c.px
    if amp > 0.05:
        nx = noise.fbm(u / f.scale, v / f.scale, c.seed, stream, 2)
        ny = noise.fbm(u / f.scale, v / f.scale, c.seed, stream + 1, 2)
        h, w = s.silhouette.shape
        gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        mx, my = gx + nx * amp, gy + ny * amp
        for name in ("silhouette", "holes"):
            img = getattr(s, name)
            if img is not None:
                setattr(s, name, cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                                           borderValue=0))
    if f.spatter > 0:
        dist = -sdf(s.silhouette) / c.px  # em outside the outline
        reach = 0.1 + 0.3 * f.spatter
        fall = np.clip(1.0 - dist / reach, 0.0, 1.0)
        d = noise.noise(u / (f.scale * 0.3), v / (f.scale * 0.3), c.seed, stream + 2)
        level = 1.02 - 0.3 * f.spatter * fall ** 2
        band = 1.0 / (f.scale * 0.3 * c.px)
        drops = (1.0 - _soft(d, level, band)) * (fall > 0) * (dist > 0.03)
        if c.room is not None:  # (drops only inside the room the lettering was fitted to)
            drops = drops * c.room
        s.add("ink", drops.astype(np.float32))


def speed(f: Filter, s: Shapes, c: Canvas, stream: int) -> None:
    sil = s.silhouette
    h, w = sil.shape
    centre = (w / 2.0, h / 2.0)
    turn = cv2.getRotationMatrix2D(centre, -f.angle, 1.0)  # the direction of the tails made +x
    corners = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], np.float64) @ turn.T
    x0, y0 = np.floor(corners.min(axis=0)).astype(int)
    x1, y1 = np.ceil(corners.max(axis=0)).astype(int)
    turn[:, 2] -= (x0, y0)
    rw, rh = int(x1 - x0), int(y1 - y0)
    if rw * rh > 60_000_000:
        return
    rot = cv2.warpAffine(sil, turn, (rw, rh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    across_sigma = 0.03 * c.px
    soft = cv2.GaussianBlur(rot, (0, 0), sigmaX=0.5, sigmaY=max(0.5, across_sigma)) if across_sigma > 0.3 else rot
    soft = np.maximum(soft, rot * 0.999)
    # each row of the turned canvas is a line along the tails: its place across them in em space, for the streaks
    inv = cv2.invertAffineTransform(turn)
    rows = np.arange(rh, dtype=np.float64)
    wx = inv[0, 1] * rows + inv[0, 2] + c.left
    wy = inv[1, 1] * rows + inv[1, 2] + c.top
    uu, vv = c.em_of(wx, wy)
    dx, dy = _direction(f.angle)
    across = (-uu * dy + vv * dx) / (f.scale * 0.5)
    streak = noise.noise(across[None, :], np.zeros((1, rh)), c.seed, stream)[0]
    length = noise.noise(across[None, :], np.full((1, rh), 7.5), c.seed, stream + 1)[0]
    tail = (0.3 + 1.7 * f.strength) * (0.55 + 0.45 * np.clip(length, -1.0, 1.0)) * c.px  # pixels, per row
    tail = np.maximum(tail, 1.0)
    lnd = (math.log(0.5) / tail).astype(np.float32)[:, None]  # the fade per pixel along each row
    room = None
    if c.room is not None:  # (a tail ends inside the room the lettering was fitted to: its fade quickened to)
        room = cv2.warpAffine(c.room.astype(np.uint8), turn, (rw, rh), flags=cv2.INTER_NEAREST,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=0) > 0
        lnd = lnd * _quickened(lnd, soft, room)[:, None]
    idx = np.arange(rw, dtype=np.float32)[None, :]
    logs = np.log(np.maximum(soft, 1e-4)) - idx * lnd
    reach = np.maximum.accumulate(logs, axis=1) + idx * lnd
    fade = np.exp(reach)
    tails = np.clip((fade - 0.5) * 3.0 + 0.5, 0.0, 1.0)
    keep = np.clip((streak + 0.25) / 0.06, 0.0, 1.0)[:, None]  # rows between streaks get no tail
    # a tail only behind the lettering: where no letter lies further on along its row, nor within `SPEED_CLEAR` em
    # across it (none over a letter, none in its counters or between two letters or two words on one line - a slanted
    # tail let out between two words passes over the word before it, close to its letters, and reads as a stroke
    # of it)
    stop = (rot >= 0.5).astype(np.uint8)
    clear = int(round(SPEED_CLEAR * c.px))
    if clear > 0:
        stop = cv2.dilate(stop, np.ones((2 * clear + 1, 1), np.uint8))
    ahead = np.maximum.accumulate(stop[:, ::-1] > 0, axis=1)[:, ::-1]
    tails = (tails * keep * (1.0 - rot) * ~ahead).astype(np.float32)
    if room is not None:
        tails = (tails * room).astype(np.float32)
    back = cv2.warpAffine(tails, inv, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    s.silhouette = np.maximum(sil, back)


def _quickened(lnd: np.ndarray, soft: np.ndarray, room: np.ndarray) -> np.ndarray:
    """For each row of `speed`'s turned canvas (its tails running to +x): how many times faster its tail fades
    (1: as it was) so that it is gone - under a third, where `speed` cuts it - before the room ahead of where the row's
    lettering ends does (*room*: the same canvas, turned; *lnd*: each row's fade per pixel; *soft*: the lettering)."""
    rh, rw = soft.shape
    cols = np.arange(rw)[None, :]
    lettered = soft > 1e-3
    last = np.where(lettered.any(axis=1), rw - 1 - np.argmax(lettered[:, ::-1], axis=1), rw)  # where each row's ends
    out_ahead = (~room) & (cols > last[:, None])
    edge = np.where(out_ahead.any(axis=1), np.argmax(out_ahead, axis=1), np.inf)  # where the room ahead ends
    room_len = np.maximum(edge - last - 1, 0).astype(np.float64)  # (none ahead: as far as it goes)
    natural = math.log(3.0) / np.maximum(-lnd[:, 0].astype(np.float64), 1e-9)  # (fade = exp(lnd d) = 1 / 3)
    return np.where(natural > room_len, natural / np.maximum(room_len, 0.5), 1.0).astype(np.float32)


def shake(f: Filter, s: Shapes, c: Canvas, stream: int) -> None:
    dist = sdf(s.silhouette)
    dx, dy = _direction(f.angle)
    off = (0.04 + 0.16 * f.strength) * c.px
    width = max(0.01, f.scale / 3.0) * c.px
    for k, (share, opacity) in enumerate(((1.0, 0.75), (-0.6, 0.5))):
        side = (noise.unit(c.seed, stream, k) - 0.5) * 0.5 * off
        mx, my = dx * off * share - dy * side, dy * off * share + dx * side
        ghost = shifted(dist, mx, my, fill=-1e4)
        line = np.clip(width / 2.0 - np.abs(ghost) + 0.5, 0.0, 1.0) * opacity
        s.add("ghosts", line.astype(np.float32))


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


def contrast(f: Filter, s: Shapes, c: Canvas, stream: int) -> None:
    amount = f.strength * 0.09 * c.px
    if amount < 0.05:
        return
    g = progress(s.silhouette, f.angle, amount + 2)
    u, v = c.uv()
    wobble = 1.0 + 0.35 * noise.fbm(u / f.scale, v / f.scale, c.seed, stream, 2)
    level = amount * (2.0 * g - 1.0) * wobble
    s.silhouette = np.clip(sdf(s.silhouette) - level + 0.5, 0.0, 1.0).astype(np.float32)


KINDS = {"dry-brush": dry_brush, "rough": rough, "speed": speed, "shake": shake, "cracks": cracks,
         "contrast": contrast}


def margin(f: Filter) -> float:
    """How far (em) a filter may take the lettering past its box."""
    if f.kind == "rough":
        return f.strength * f.scale * 0.7 * 1.6 + (0.5 + 0.1 if f.spatter else 0.0)
    if f.kind == "speed":
        return 0.3 + 1.7 * f.strength + 0.1
    if f.kind == "shake":
        return 0.2 + f.scale
    if f.kind == "contrast":
        return f.strength * 0.09 * 1.4 + 0.02
    return 0.0


def run(filters: tuple[Filter, ...], shapes: Shapes, c: Canvas) -> None:
    """The *filters* in their order on *shapes*, each with its own stream of random numbers (by its kind and its
    place in the list, so that two filters of a kind differ)."""
    for k, f in enumerate(filters):
        if f.strength <= 0:
            continue
        KINDS[f.kind](f, shapes, c, STREAMS[f.kind] + 1000 * k)
