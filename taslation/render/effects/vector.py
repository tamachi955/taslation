"""The effected lettering as polygons, for a later export as vector shapes (SVG).

Each layer of the picture (`compose.render`, from the bottom: shadow, strokes, fill) is traced where it covers at
least half its opacity, at the working resolution (``cv2.findContours``, the outer outlines with their holes,
simplified to `SIMPLIFY` working pixels), and its points given as shares of the region's box (x of its width, y of
its height from its top left; past 0 and 1 where the effects reach past the box). The polygons follow the picture's
edges to within half a working pixel (a quarter of an output pixel at the usual supersampling), and every layer is one
colour with hard edges: a fill (holes knocked out, cracks, a dry brush's streaks, a tremble's edge and all), each
stroke (round or mitred), the shadow (and its depth). A gradient fill carries its gradient beside it (its direction
and stops: what an SVG ``linearGradient`` draws), a fill of a screen - tone, lines, hatch - its screen (`Shape.screen`:
the lattice and the dot or the line on it, what an SVG pattern draws), its polygons the area it fills: the polygons
carry the whole look of every layer.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import cv2
import numpy as np

from .compose import Colour, render
from .glyphs import Run
from .settings import Effects

SIMPLIFY = 0.35  # working pixels an outline's simplification may move a point

Point = tuple[float, float]
Ring = tuple[Point, ...]


@dataclass(frozen=True)
class Screen:
    """A fill's screen as shares of the region's box: *kind* ("dots", "lines", "hatch"), a dot's middle (*origin*,
    a line's), the ends of the lattice's two vectors from it (*ends*: along the lines first), a dot's radius or a
    line's width as a share of the pitch (*share*), its *ink* and its *ground* ("#rrggbb"; None: nothing)."""

    kind: str
    origin: Point
    ends: tuple[Point, Point]
    share: float
    ink: str
    ground: str | None


@dataclass(frozen=True)
class Shape:
    """A layer as polygons: its *role*, its *colour* ("#rrggbb"; a gradient's first stop, a screen's ink), its
    *opacity*, its *polygons* (each an outer ring then its holes, points as shares of the region's box), for a gradient
    fill (*gradient*) its direction (degrees counter-clockwise), its stops (share along it, "#rrggbb") and the box it
    runs over (shares of the region's box: x0, y0, x1, y1), for a fill of a screen its `Screen`."""

    role: str
    colour: str
    opacity: float
    polygons: tuple[tuple[Ring, ...], ...]
    gradient: tuple | None = None
    screen: Screen | None = None


@dataclass(frozen=True)
class Outlines:
    """The layers as polygons, from the bottom (*shapes*)."""

    shapes: tuple[Shape, ...]


def _hex(colour: np.ndarray | Sequence[float]) -> str:
    c = np.clip(np.round(np.asarray(colour, np.float64).reshape(-1, 3).mean(axis=0) * 255.0), 0, 255).astype(int)
    return "#%02x%02x%02x" % tuple(c)


def _rgb_hex(rgb: Sequence[int]) -> str:
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb[:3])


def outline_polygons(runs: Sequence[Run], effects: Effects, em: float, colour: Colour = (0, 0, 0),
                     contour: tuple[Colour, int] | None = None, box: tuple[float, float, float, float] | None = None,
                     vertical: bool = False) -> Outlines:
    """The effected lettering of *runs* (as `compose.apply` draws it) as polygons in shares of *box* (the region's
    box, output coordinates; None: the runs' own coordinates in output pixels). See the module."""
    drawn = render(runs, effects, em, colour, contour, vertical)
    if drawn is None:
        return Outlines(())
    c = drawn.canvas
    bx0, by0, bx1, by1 = box if box is not None else (0.0, 0.0, 1.0, 1.0)
    bw, bh = max(1e-9, bx1 - bx0), max(1e-9, by1 - by0)

    def share(points: np.ndarray) -> Ring:
        ox = (points[:, 0] + c.left + 0.5) / c.ss  # output coordinates of the working pixels' middles
        oy = (points[:, 1] + c.top + 0.5) / c.ss
        return tuple((round(float(x), 5), round(float(y), 5)) for x, y in zip((ox - bx0) / bw, (oy - by0) / bh))

    def at(x: float, y: float) -> Point:  # (an output point as shares)
        return round((x - bx0) / bw, 6), round((y - by0) / bh, 6)

    shapes = []
    for layer in drawn.layers:
        traced = layer.area if layer.area is not None else layer.alpha
        level = 0.5 if layer.area is not None else max(1e-3, 0.5 * layer.opacity)
        mask = (traced >= level).astype(np.uint8)
        found, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        polygons = []
        if hierarchy is not None:
            tree = hierarchy[0]
            for k, contour_pts in enumerate(found):
                if tree[k][3] != -1 or len(contour_pts) < 3:
                    continue
                rings = [share(cv2.approxPolyDP(contour_pts, SIMPLIFY, True).reshape(-1, 2).astype(np.float64))]
                child = tree[k][2]
                while child != -1:
                    hole = found[child]
                    if len(hole) >= 3:
                        rings.append(share(cv2.approxPolyDP(hole, SIMPLIFY, True).reshape(-1, 2).astype(np.float64)))
                    child = tree[child][0]
                polygons.append(tuple(rings))
        gradient = None
        if layer.gradient is not None:
            angle, stops, ink = layer.gradient
            gx0, gy0 = share(np.array([[ink[0] - c.left, ink[1] - c.top]], np.float64))[0]
            gx1, gy1 = share(np.array([[ink[2] - c.left, ink[3] - c.top]], np.float64))[0]
            gradient = (angle, tuple((at, _rgb_hex(rgb)) for at, rgb in stops), (gx0, gy0, gx1, gy1))
        screen = None
        colour_hex = _hex(layer.colour)
        p = layer.pattern
        if p is not None:  # (the lattice through the em space's origin: `paint._dots`, `paint._lines`)
            r = math.radians(p.angle)
            step = p.pitch * c.em
            ax, ay = c.anchor
            along, across = (math.cos(r) * step, -math.sin(r) * step), (math.sin(r) * step, math.cos(r) * step)
            colour_hex = _rgb_hex(p.ink)
            screen = Screen("dots" if p.kind == "tone" else p.kind, at(ax, ay),
                            (at(ax + along[0], ay + along[1]), at(ax + across[0], ay + across[1])),
                            round((p.radius if p.kind == "tone" else p.width) / p.pitch, 6), colour_hex,
                            None if p.ground is None else _rgb_hex(p.ground))
        shapes.append(Shape(layer.role, colour_hex, round(float(layer.opacity), 4), tuple(polygons), gradient,
                            screen))
    return Outlines(tuple(shapes))
