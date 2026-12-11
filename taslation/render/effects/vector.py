"""The effected lettering as polygons, for a later export as vector shapes (SVG).

Each layer of the picture (`compose.render`, from the bottom: glow, shadow, extrude, ghosts, strokes, fill) is traced
where it covers at least half its opacity, at the working resolution (``cv2.findContours``, the outer outlines with
their holes, simplified to `SIMPLIFY` working pixels), and its points given as shares of the region's box (x of its
width, y of its height from its top left; past 0 and 1 where the effects reach past the box). The polygons follow the
picture's edges to within half a working pixel (a quarter of an output pixel at the usual supersampling): exact for
every layer of one colour with hard edges - a solid fill (holes knocked out, spatter, cracks and all), each stroke
(round or mitred), an extrude, a shadow without blur -, and for a gradient fill with the gradient carried beside it (its
direction and stops: what an SVG ``linearGradient`` draws). A layer whose look is not one colour with a hard edge - a
glow, a blurred shadow, the shake's ghosts at two strengths, a fill of tone, lines or hatch - is named in
`Outlines.pictured`: its polygons say where it lies, but only the picture (`compose.apply`) carries how it looks.
"""

from __future__ import annotations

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
class Shape:
    """A layer as polygons: its *role*, its *colour* ("#rrggbb"; a gradient's first stop), its *opacity*, its
    *polygons* (each an outer ring then its holes, points as shares of the region's box), and for a gradient fill
    (*gradient*) its direction (degrees counter-clockwise), its stops (share along it, "#rrggbb") and the box it runs
    over (shares of the region's box: x0, y0, x1, y1)."""

    role: str
    colour: str
    opacity: float
    polygons: tuple[tuple[Ring, ...], ...]
    gradient: tuple | None = None


@dataclass(frozen=True)
class Outlines:
    """The layers as polygons from the bottom (*shapes*), whether they carry the whole look (*exact*) and the roles of
    those whose look only the picture carries (*pictured*)."""

    shapes: tuple[Shape, ...]
    exact: bool
    pictured: tuple[str, ...]


def _hex(colour: np.ndarray) -> str:
    c = np.clip(np.round(np.asarray(colour, np.float64).reshape(-1, 3).mean(axis=0) * 255.0), 0, 255).astype(int)
    return "#%02x%02x%02x" % tuple(c)


def outline_polygons(runs: Sequence[Run], effects: Effects, em: float, colour: Colour = (0, 0, 0),
                     contour: tuple[Colour, int] | None = None, box: tuple[float, float, float, float] | None = None,
                     vertical: bool = False, shape: Sequence[np.ndarray] | None = None) -> Outlines:
    """The effected lettering of *runs* (as `compose.apply` draws it, *shape* as there) as polygons in shares of *box*
    (the region's box, output coordinates; None: the runs' own coordinates in output pixels). See the module."""
    drawn = render(runs, effects, em, colour, contour, box, vertical, shape=shape)
    if drawn is None:
        return Outlines((), True, ())
    c = drawn.canvas
    bx0, by0, bx1, by1 = box if box is not None else (0.0, 0.0, 1.0, 1.0)
    bw, bh = max(1e-9, bx1 - bx0), max(1e-9, by1 - by0)

    def share(points: np.ndarray) -> Ring:
        ox = (points[:, 0] + c.left + 0.5) / c.ss  # output coordinates of the working pixels' middles
        oy = (points[:, 1] + c.top + 0.5) / c.ss
        return tuple((round(float(x), 5), round(float(y), 5)) for x, y in zip((ox - bx0) / bw, (oy - by0) / bh))

    shapes = []
    pictured: list[str] = []
    for layer in drawn.layers:
        name = "paint" if layer.role == "fill" else layer.role
        if not layer.solid and name not in pictured:
            pictured.append(name)
        level = max(1e-3, 0.5 * (layer.opacity if layer.solid else float(layer.alpha.max())))
        mask = (layer.alpha >= level).astype(np.uint8)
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
            gradient = (angle, stops, (gx0, gy0, gx1, gy1))
        shapes.append(Shape(layer.role, _hex(layer.colour), round(float(layer.opacity), 4), tuple(polygons),
                            gradient))
    return Outlines(tuple(shapes), not pictured, tuple(pictured))
