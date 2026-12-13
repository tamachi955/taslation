"""Writing the layers TASlation itself makes (`to_svg`): closed outlines (polygons and cubic Bezier contours) with a
fill and a stroke, a screen of dots (screentone), a screen of dots, lines or crossed lines on any lattice (`Screen`),
a screentone's one period as a small grey PNG repeated on its lattice (`TilePattern`), a linear gradient and an
embedded PNG - nothing else of SVG.

The output passes `profile.check` and is the same bytes for the same input: ids are numbered in the order of the
items (g0, g1 ... for gradients, t0, t1 ... for screens), numbers are written with at most four decimals (trailing
zeros dropped, never "-0"), colours as #rrggbb with the alpha as an opacity attribute, the PNG as given (or encoded by
`picture_from_rgba` with OpenCV's fixed settings). The viewBox is 0 0 width height, in the units the caller chose (the
region's box; `raster.render` stretches it onto the box's pixels).
"""

from __future__ import annotations

import base64
import math
import re
from dataclasses import dataclass

import cv2
import numpy as np

from .profile import PNG_PREFIX, PNG_SIGNATURE

_HEX = re.compile(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?\Z")


@dataclass(frozen=True)
class LinearGradient:
    """From *start* to *end* (viewBox units); *stops* ((offset 0..1, "#rrggbb" or "#rrggbbaa"), ...)."""

    start: tuple[float, float]
    end: tuple[float, float]
    stops: tuple
    spread: str = "pad"


@dataclass(frozen=True)
class DotScreen:
    """A screen of round dots: *pitch* (dot to dot) and *radius* as fractions of the viewBox's height, *angle* of the
    screen in degrees (clockwise), dots in *color* on *ground* (None: transparent), the grid through *origin*
    (viewBox units). One dot sits in the middle of each tile; past half the pitch the dots join and the corners stay
    open, as a dark screentone does."""

    pitch: float
    radius: float
    angle: float = 45.0
    color: str = "#000000"
    ground: str | None = None
    origin: tuple[float, float] = (0.0, 0.0)


@dataclass(frozen=True)
class Screen:
    """A screen drawn as shapes on a lattice: *kind* "dots" (a disc in each cell), "lines" (a band along the first
    vector) or "hatch" (bands along both); the lattice's vectors *v* (rows, viewBox units) with a dot's middle - the
    bands' - at *origin* (viewBox units); a disc's radius or a band's width as a share of the vector's length
    (*share*); in *color* on *ground* (None: transparent). A disc wider than its cell is cut at the cell, as the
    lattice's nearest dot covers it."""

    kind: str
    v: tuple
    origin: tuple[float, float]
    share: float
    color: str = "#000000"
    ground: str | None = None


@dataclass(frozen=True)
class TilePattern:
    """A screentone as one period: *tile* (n x n grey levels, uint8) repeated on the lattice *v* (rows: the two
    vectors, viewBox units) with the tile's corner at *origin* (viewBox units); the PNG carries `TILE_PAD` samples of
    the tile wrapped round it, so that the renderer's interpolation wraps as the tone does (`render.tone`)."""

    tile: np.ndarray
    v: tuple
    origin: tuple[float, float]


TILE_PAD = 2


@dataclass(frozen=True)
class Outline:
    """Closed *contours*, each a start point (x, y) followed by points (a line to it) or cubic segments
    ((c1x, c1y), (c2x, c2y), (x, y)); filled with *paint* (a colour "#rrggbb[aa]", a `LinearGradient`, a `DotScreen`,
    a `Screen`, a `TilePattern` or None) by *rule*, stroked with *stroke* (a colour or None) *stroke_width* wide with
    *join*, at *opacity*; drawn only within *clip* (closed polygons, each a sequence of points, filled nonzero; None:
    all of it)."""

    contours: tuple
    paint: object = "#000000"
    rule: str = "nonzero"
    stroke: str | None = None
    stroke_width: float = 0.0
    join: str = "round"
    opacity: float = 1.0
    clip: tuple | None = None


@dataclass(frozen=True)
class Picture:
    """An embedded PNG (*png*: its bytes) in the rectangle x, y, width, height (viewBox units), stretched onto it."""

    x: float
    y: float
    width: float
    height: float
    png: bytes


def picture_from_rgba(x: float, y: float, width: float, height: float, rgba: np.ndarray) -> Picture:
    """A `Picture` of a straight-alpha RGBA uint8 array, encoded as PNG."""
    rgba = np.ascontiguousarray(rgba, dtype=np.uint8)
    if rgba.ndim != 3 or rgba.shape[2] != 4:
        raise ValueError("picture_from_rgba takes an RGBA array")
    ok, data = cv2.imencode(".png", cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA), [cv2.IMWRITE_PNG_COMPRESSION, 6])
    if not ok:
        raise ValueError("the picture could not be encoded")
    return Picture(x, y, width, height, data.tobytes())


def _n(v: float) -> str:
    v = float(v)
    if not math.isfinite(v):
        raise ValueError("a number that is not finite")
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _colour(c: str) -> tuple[str, float]:
    if not isinstance(c, str) or not _HEX.match(c):
        raise ValueError(f"a colour is written #rrggbb or #rrggbbaa, not {c!r}")
    alpha = int(c[7:9], 16) / 255 if len(c) == 9 else 1.0
    return c[:7].lower(), alpha


def _paint_attrs(prefix: str, c: str) -> str:
    rgb, alpha = _colour(c)
    out = f' {prefix}="{rgb}"'
    if alpha < 1:
        out += f' {prefix}-opacity="{_n(alpha)}"'
    return out


def _d(contours) -> str:
    parts = []
    for contour in contours:
        contour = list(contour)
        if len(contour) < 2:
            raise ValueError("a contour needs a start point and a segment")
        x, y = contour[0]
        parts.append(f"M{_n(x)} {_n(y)}")
        for seg in contour[1:]:
            if len(seg) == 2 and not isinstance(seg[0], (tuple, list)):
                parts.append(f"L{_n(seg[0])} {_n(seg[1])}")
            elif len(seg) == 3:
                (ax, ay), (bx, by), (cx, cy) = seg
                parts.append(f"C{_n(ax)} {_n(ay)} {_n(bx)} {_n(by)} {_n(cx)} {_n(cy)}")
            else:
                raise ValueError(f"a contour segment {seg!r}")
        parts.append("Z")
    return " ".join(parts)


def to_svg(width: float, height: float, items) -> bytes:
    """A layer of viewBox 0 0 *width* *height* with *items* (`Outline` and `Picture`) in order, as UTF-8 SVG bytes."""
    if not (width > 0 and height > 0):
        raise ValueError("a layer needs a positive width and height")
    defs, body = [], []
    gradients = screens = tiles = 0
    clips: dict[str, str] = {}  # a clip's path data -> its id (one clipPath for the outlines a clip cuts alike)
    for item in items:
        if isinstance(item, Picture):
            if not item.png.startswith(PNG_SIGNATURE):
                raise ValueError("a picture is a PNG")
            data = base64.b64encode(item.png).decode("ascii")
            body.append(f'<image x="{_n(item.x)}" y="{_n(item.y)}" width="{_n(item.width)}" '
                        f'height="{_n(item.height)}" preserveAspectRatio="none" href="{PNG_PREFIX}{data}"/>')
            continue
        if not isinstance(item, Outline):
            raise ValueError(f"an item of a layer: {type(item).__name__}")
        if item.rule not in ("nonzero", "evenodd"):
            raise ValueError(f"a fill rule {item.rule!r}")
        attrs = f' d="{_d(item.contours)}"'
        p = item.paint
        if p is None:
            attrs += ' fill="none"'
        elif isinstance(p, str):
            attrs += _paint_attrs("fill", p)
        elif isinstance(p, LinearGradient):
            ident = f"g{gradients}"
            gradients += 1
            if p.spread not in ("pad", "reflect", "repeat"):
                raise ValueError(f"a spread {p.spread!r}")
            stops = []
            for off, c in p.stops:
                rgb, alpha = _colour(c)
                op = f' stop-opacity="{_n(alpha)}"' if alpha < 1 else ""
                stops.append(f'<stop offset="{_n(min(1.0, max(0.0, off)))}" stop-color="{rgb}"{op}/>')
            spread = f' spreadMethod="{p.spread}"' if p.spread != "pad" else ""
            defs.append(f'<linearGradient id="{ident}" gradientUnits="userSpaceOnUse" x1="{_n(p.start[0])}" '
                        f'y1="{_n(p.start[1])}" x2="{_n(p.end[0])}" y2="{_n(p.end[1])}"{spread}>'
                        + "".join(stops) + "</linearGradient>")
            attrs += f' fill="url(#{ident})"'
        elif isinstance(p, DotScreen):
            ident = f"t{screens}"
            screens += 1
            pitch, radius = p.pitch * height, p.radius * height
            if not pitch > 0 or radius < 0:
                raise ValueError("a screen needs a positive pitch and a radius not below zero")
            ground = ""
            if p.ground is not None:
                ground = f'<rect width="{_n(pitch)}" height="{_n(pitch)}"{_paint_attrs("fill", p.ground)}/>'
            dot = ""
            if radius > 0:
                dot = (f'<circle cx="{_n(pitch / 2)}" cy="{_n(pitch / 2)}" r="{_n(radius)}"'
                       f'{_paint_attrs("fill", p.color)}/>')
            defs.append(f'<pattern id="{ident}" patternUnits="userSpaceOnUse" width="{_n(pitch)}" '
                        f'height="{_n(pitch)}" patternTransform="translate({_n(p.origin[0])} {_n(p.origin[1])}) '
                        f'rotate({_n(p.angle)})">{ground}{dot}</pattern>')
            attrs += f' fill="url(#{ident})"'
        elif isinstance(p, Screen):
            ident = f"t{screens}"
            screens += 1
            (a, b), (c, d) = p.v
            if not abs(a * d - b * c) > 0 or p.kind not in ("dots", "lines", "hatch") or not 0 <= p.share <= 1:
                raise ValueError("a screen needs a lattice with an area, a kind and a share from 0 to 1")
            e, f = p.origin[0] - (a + c) / 2.0, p.origin[1] - (b + d) / 2.0  # (the cell's middle on the origin)
            inner = "" if p.ground is None else f'<rect width="1" height="1"{_paint_attrs("fill", p.ground)}/>'
            ink = _paint_attrs("fill", p.color)
            if p.share > 0 and p.kind == "dots":
                inner += f'<circle cx="0.5" cy="0.5" r="{_n(p.share)}"{ink}/>'
            elif p.share > 0:
                inner += f'<rect y="{_n(0.5 - p.share / 2.0)}" width="1" height="{_n(p.share)}"{ink}/>'
                if p.kind == "hatch":
                    inner += f'<rect x="{_n(0.5 - p.share / 2.0)}" width="{_n(p.share)}" height="1"{ink}/>'
            defs.append(f'<pattern id="{ident}" patternUnits="userSpaceOnUse" width="1" height="1" '
                        f'patternTransform="matrix({_n(a)} {_n(b)} {_n(c)} {_n(d)} {_n(e)} {_n(f)})">'
                        f'{inner}</pattern>')
            attrs += f' fill="url(#{ident})"'
        elif isinstance(p, TilePattern):
            ident = f"p{tiles}"
            tiles += 1
            tile = np.asarray(p.tile)
            if tile.ndim != 2 or tile.shape[0] != tile.shape[1] or tile.shape[0] < 2 or tile.dtype != np.uint8:
                raise ValueError("a tile is a square of grey levels")
            (a, b), (c, d) = p.v
            if not abs(a * d - b * c) > 0:
                raise ValueError("a tile's lattice has no area")
            ok, data = cv2.imencode(".png", np.pad(tile, TILE_PAD, mode="wrap"), [cv2.IMWRITE_PNG_COMPRESSION, 9])
            if not ok:
                raise ValueError("the tile could not be encoded")
            n = tile.shape[0]
            off, side = -TILE_PAD / n, (n + 2 * TILE_PAD) / n
            png = base64.b64encode(data.tobytes()).decode("ascii")
            defs.append(f'<pattern id="{ident}" patternUnits="userSpaceOnUse" width="1" height="1" '
                        f'patternTransform="matrix({_n(a)} {_n(b)} {_n(c)} {_n(d)} {_n(p.origin[0])} '
                        f'{_n(p.origin[1])})"><image x="{_n(off)}" y="{_n(off)}" width="{_n(side)}" '
                        f'height="{_n(side)}" preserveAspectRatio="none" href="{PNG_PREFIX}{png}"/></pattern>')
            attrs += f' fill="url(#{ident})"'
        else:
            raise ValueError(f"a paint {p!r}")
        if item.rule == "evenodd":
            attrs += ' fill-rule="evenodd"'
        if item.stroke is not None and item.stroke_width > 0:
            if item.join not in ("miter", "round", "bevel"):
                raise ValueError(f"a line join {item.join!r}")
            attrs += _paint_attrs("stroke", item.stroke)
            attrs += f' stroke-width="{_n(item.stroke_width)}" stroke-linejoin="{item.join}"'
        if item.opacity < 1:
            attrs += f' opacity="{_n(max(0.0, item.opacity))}"'
        if item.clip is not None:
            d = _d(tuple((ring[0], *ring[1:]) for ring in item.clip if len(ring) >= 3))
            if d not in clips:
                clips[d] = f"c{len(clips)}"
                defs.append(f'<clipPath id="{clips[d]}"><path d="{d}"/></clipPath>')
            attrs += f' clip-path="url(#{clips[d]})"'
        body.append(f"<path{attrs}/>")
    head = (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {_n(width)} {_n(height)}" width="{_n(width)}" height="{_n(height)}">\n')
    parts = [head]
    if defs:
        parts.append("<defs>" + "".join(defs) + "</defs>\n")
    parts += [line + "\n" for line in body]
    parts.append("</svg>\n")
    return "".join(parts).encode("utf-8")
