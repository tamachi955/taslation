"""The warp stage: the whole lettering bent as one picture - arc, wave, bulge or pinch, shear, perspective.

The warps act on the supersampled coverage (the raster), not on the glyphs' outlines: each output pixel is traced
back through the inverse of every warp (each has one in closed form: the arc's polar mapping, the wave's shift, the
bulge's scale - which is defined by its inverse: along the lettering by the place along it alone, so that upright
strokes stay upright, across it by the distance from the middle -, the shear, the perspective's homography) to the
point of the coverage it shows, read with bilinear interpolation (``cv2.remap``; the inverse itself traced at every
`MAP_STEP`-th working pixel and interpolated between). The cost in quality is that one resampling: an edge is
softened by up to half a working pixel - a quarter of an output pixel for lettering under 32 pixels (drawn at twice
the resolution or more), half an output pixel for lettering of 64 pixels or more (drawn at the output's) -, a stroke
thinner than a working pixel loses contrast, and a part the warp enlarges (a bulge's middle, the near side of a
perspective) is enlarged from the raster, its edge as soft as the enlargement. Warping the glyphs' outlines would be
exact at any enlargement, but Pillow draws glyphs without giving their outlines (that would take reading the font's
curves with another library); the strokes, the shadow and the filters come after the warp, so their widths stay
exact, not bent with the letters.

They act in this order, each measured on the lettering's box before the warp (its middle, its width along the line
and its height across): arc, wave, bulge, shear, perspective. Stacked lettering (*vertical*) is bent along its columns:
the arc, the wave and the bulge in its frame turned a quarter clockwise (an arc bows the columns to the right), the
shear and the perspective as on the page. The arc is held to a circle no smaller than the lettering's height (a bend
past that would fold the letters over themselves), and with several lines to one large enough that its innermost line
keeps `ARC_KEEP` of its length (a tighter arc crowded the inner lines into a blob: the whole block is flattened
instead). Text on a path is not a warp of the picture: its letters are placed on the curve one by one, each line on
its own curve the path's offset by the line's distance from it (`glyphs`).
"""

from __future__ import annotations

import math

import cv2
import numpy as np

from .settings import Warp

BULGE = 0.4  # the most a bulge of 1 scales the middle back (the middle shown 1 / (1 - BULGE) as large)
ARC_KEEP = 0.8  # an arc's line on its inner side keeps at least this share of its length (`_arc_radius`)
MAP_STEP = 2  # the inverse is traced at every this many working pixels and interpolated between (`warped`)
EDGE_SAMPLES = 96  # points along each side of the box traced forward for the warped lettering's bounds


class Geometry:
    """The lettering's box before the warp, as the warps measure it (working coordinates), and the middles of its
    lines (`glyphs.Source.lines`)."""

    def __init__(self, ink: tuple[float, float, float, float], vertical: bool,
                 lines: tuple[tuple[float, float], ...] = ()):
        x0, y0, x1, y1 = ink
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.cx, self.cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        self.w, self.h = max(1.0, x1 - x0), max(1.0, y1 - y0)
        self.vertical = vertical
        self.along = self.h if vertical else self.w  # the length the lettering runs
        self.across = self.w if vertical else self.h
        self.lines = lines


def _frame(g: Geometry, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Page points in the lettering's own frame: along its run and across it (down for a line; for a column, the
    frame turned a quarter clockwise: along it down, across it to the left)."""
    if g.vertical:
        return y - g.cy, -(x - g.cx)
    return x - g.cx, y - g.cy


def _unframe(g: Geometry, a: np.ndarray, c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    if g.vertical:
        return g.cx - c, g.cy + a
    return g.cx + a, g.cy + c


def _arc_radius(warp: Warp, g: Geometry) -> tuple[float, float] | None:
    """The arc's radius and its rise (the height of the arc over the lettering's length), signed as the bend; None
    for a bend too slight to draw. The circle is no smaller than the lettering's height, and with several lines no
    smaller than keeps the innermost line's middle at `ARC_KEEP` of its length (the polar mapping shortens a line
    by its distance towards the centre: the arc flattened, rather than its inner lines crowded into a blob)."""
    theta = math.radians(abs(warp.arc))
    if theta < math.radians(0.5):
        return None
    radius = max(g.along / theta, g.across)
    if len(g.lines) > 1:
        sign = 1.0 if warp.arc > 0 else -1.0
        inner = max(0.0, max(float(_frame(g, np.float64(x), np.float64(y))[1]) * sign for x, y in g.lines))
        radius = max(radius, inner / (1.0 - ARC_KEEP))
    theta = g.along / radius
    sag = radius * (1.0 - math.cos(theta / 2.0))
    sign = 1.0 if warp.arc > 0 else -1.0
    return radius, sag * sign


def _arc_back(warp: Warp, g: Geometry, a: np.ndarray, c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    got = _arc_radius(warp, g)
    if got is None:
        return a, c
    radius, sag = got
    sign = 1.0 if sag > 0 else -1.0
    c = c * sign
    q = c - (radius - abs(sag) / 2.0)
    r = np.hypot(a, q)
    phi = np.arctan2(a, -q)
    return radius * phi, (radius - r) * sign


def _arc_forward(warp: Warp, g: Geometry, a: np.ndarray, c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    got = _arc_radius(warp, g)
    if got is None:
        return a, c
    radius, sag = got
    sign = 1.0 if sag > 0 else -1.0
    c = c * sign
    phi = a / radius
    r = radius - c
    return r * np.sin(phi), (radius - abs(sag) / 2.0 - r * np.cos(phi)) * sign


def _wave_shift(warp: Warp, em_px: float, a: np.ndarray) -> np.ndarray:
    return warp.wave * em_px * np.sin(2.0 * math.pi * a / (warp.wavelength * em_px))


def _homography(warp: Warp, g: Geometry) -> np.ndarray | None:
    """The perspective's matrix from the lettering's box to its moved corners; None where there is none or the
    corners would fold the box (not a convex quadrilateral)."""
    if not any(warp.corners):
        return None
    src = np.array([[g.x0, g.y0], [g.x1, g.y0], [g.x1, g.y1], [g.x0, g.y1]], np.float32)
    off = np.array(warp.corners, np.float64).reshape(4, 2) * [g.w, g.h]
    dst = (src + off).astype(np.float32)
    cross = []
    for k in range(4):
        p, q, r = dst[k], dst[(k + 1) % 4], dst[(k + 2) % 4]
        cross.append((q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0]))
    if not (all(v > 1e-3 for v in cross) or all(v < -1e-3 for v in cross)):
        return None
    return cv2.getPerspectiveTransform(src, dst).astype(np.float64)


def _apply_h(h: np.ndarray, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    w = h[2, 0] * x + h[2, 1] * y + h[2, 2]
    w = np.where(np.abs(w) < 1e-9, 1e-9, w)
    return (h[0, 0] * x + h[0, 1] * y + h[0, 2]) / w, (h[1, 0] * x + h[1, 1] * y + h[1, 2]) / w


def active(warp: Warp) -> bool:
    """Whether the picture is warped (a path alone places the letters and warps nothing)."""
    return bool(warp.arc or warp.wave or warp.bulge or warp.shear or any(warp.corners))


def back(warp: Warp, g: Geometry, em_px: float, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The points of the coverage the warped picture shows at (*x*, *y*) (working coordinates)."""
    h = _homography(warp, g)
    if h is not None:
        x, y = _apply_h(np.linalg.inv(h), x, y)
    if warp.shear:
        x = x + warp.shear * (y - g.cy)
    if warp.bulge:
        a, c = _frame(g, x, y)
        na, nc = a / (g.along / 2.0), c / (g.across / 2.0)
        k = BULGE * warp.bulge
        along2 = np.minimum(na * na, 1.0)
        rho2 = np.minimum(na * na + nc * nc, 1.0)
        # along the lettering by the place along it alone (a letter's upright strokes stay upright: scaled by the
        # distance from the middle in both ways, a long line's rows slid apart by up to half an em and its letters
        # came out sheared into others), across it by the distance from the middle
        x, y = _unframe(g, a * (1.0 - k * (1.0 - along2) ** 2), c * (1.0 - k * (1.0 - rho2) ** 2))
    if warp.wave or warp.arc:
        a, c = _frame(g, x, y)
        if warp.wave:
            c = c + _wave_shift(warp, em_px, a)
        if warp.arc:
            a, c = _arc_back(warp, g, a, c)
        x, y = _unframe(g, a, c)
    return x, y


def forward(warp: Warp, g: Geometry, em_px: float, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Where the warp takes the points (*x*, *y*) of the coverage (the bulge, defined by its inverse, aside: it never
    takes a point out of the lettering's box)."""
    if warp.wave or warp.arc:
        a, c = _frame(g, x, y)
        if warp.arc:
            a, c = _arc_forward(warp, g, a, c)
        if warp.wave:
            c = c - _wave_shift(warp, em_px, a)
        x, y = _unframe(g, a, c)
    if warp.shear:
        x = x - warp.shear * (y - g.cy)
    h = _homography(warp, g)
    if h is not None:
        x, y = _apply_h(h, x, y)
    return x, y


def bounds(warp: Warp, g: Geometry, em_px: float) -> tuple[float, float, float, float]:
    """The box the warped lettering lies in (working coordinates): its box's sides and a grid inside it traced
    forward, with the box itself (where a bulge keeps it)."""
    t = np.linspace(0.0, 1.0, EDGE_SAMPLES)
    xs = np.concatenate([g.x0 + t * g.w, g.x0 + t * g.w, np.full_like(t, g.x0), np.full_like(t, g.x1)])
    ys = np.concatenate([np.full_like(t, g.y0), np.full_like(t, g.y1), g.y0 + t * g.h, g.y0 + t * g.h])
    gx, gy = np.meshgrid(np.linspace(g.x0, g.x1, 17), np.linspace(g.y0, g.y1, 9))
    xs, ys = np.concatenate([xs, gx.ravel()]), np.concatenate([ys, gy.ravel()])
    fx, fy = forward(warp, g, em_px, xs, ys)
    x0, y0 = min(float(fx.min()), g.x0), min(float(fy.min()), g.y0)
    x1, y1 = max(float(fx.max()), g.x1), max(float(fy.max()), g.y1)
    if not warp.bulge:
        x0, y0, x1, y1 = float(fx.min()), float(fy.min()), float(fx.max()), float(fy.max())
    return x0, y0, x1, y1


def warped(image: np.ndarray, left: int, top: int, warp: Warp, g: Geometry, em_px: float, out_left: int,
           out_top: int, shape: tuple[int, int]) -> np.ndarray:
    """The coverage *image* (its top left at the working pixel (*left*, *top*)) warped onto a canvas of *shape* whose
    top left is the working pixel (*out_left*, *out_top*). The inverse is traced at every `MAP_STEP`-th pixel either
    way and interpolated between (the warps are smooth: the interpolation's error stays under a tenth of a pixel but
    for the tightest wave allowed); the coverage is then read at every pixel."""
    h, w = shape
    step = MAP_STEP
    ch, cw = -(-h // step) + 1, -(-w // step) + 1
    # the coarse points where cv2.resize's linear interpolation puts its samples (pixel j of the result reads the
    # coarse grid at j / step - (step - 1) / (2 * step))
    xs = out_left + np.arange(cw, dtype=np.float64) * step + (step - 1) / 2.0
    ys = out_top + np.arange(ch, dtype=np.float64) * step + (step - 1) / 2.0
    x, y = np.meshgrid(xs, ys)
    sx, sy = back(warp, g, em_px, x, y)
    mx = cv2.resize((sx - left).astype(np.float32), (cw * step, ch * step), interpolation=cv2.INTER_LINEAR)[:h, :w]
    my = cv2.resize((sy - top).astype(np.float32), (cw * step, ch * step), interpolation=cv2.INTER_LINEAR)[:h, :w]
    return cv2.remap(image, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
