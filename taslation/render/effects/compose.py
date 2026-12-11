"""The stages put together: the strokes, the shadow, the extrude and the glow, the layers laid one over another into
one picture of the region's lettering, and that picture laid on a page; and the same layers as polygons.

Before anything is drawn the settings are taken to the size they are drawn at (`sizing.at_size`: what would be less
than a pixel, or would close the letters' counters, is drawn in a lighter form of the same look) and the spaces
between words widened by what the rims, the shadow and the extrude take of them on the ground the lettering stands on
(`word_room`, `glyphs.source`).

The strokes are rings round the silhouette, measured with an exact Euclidean distance transform of the silhouette at
the working resolution (`canvas.sdf`: the shape cut at half coverage, and at the edge its coverage's own fraction of a
pixel): a stroke covers the letters grown by its own width and the widths of every stroke inside it in the stack
(round joins: a disc's reach), and a mitred one adds, at each outward corner of the silhouette's outline (where the
traced outline turns by `CORNER_TURN` or more over `CORNER_CHORD` em, so that a curve's pixel staircase is no corner),
the wedge out to the miter point, up to `MITER_LIMIT` times the stroke's reach (past it the corner stays round). They
are laid outermost first, each over the ones outside it, the fill over them all, as stacked strokes are in drawing
programs: a translucent stroke shows the stroke outside it under it.

The layers, from the bottom: the glow (the whole lettering - its outermost ring or else its fill - grown and blurred),
the shadow (moved, blurred), the extrude (the whole lettering repeated back along its direction, by doubling: a copy
moved by 1, 2, 4 ... steps of at most three quarters of a working pixel, each over the copies before), the shake's
ghost outlines, the strokes, the fill. The cracks' cuts take out of every layer. The picture is made at the working
resolution, premultiplied, and brought to the output's by averaging (area): its colours are exact on the output pixel
grid, its edges anti-aliased by the supersampling.

The decorations - the speed tails and a splash's drops - stay inside the bubble the lettering was fitted to where the
caller gives its shape (`render`'s *shape*: rings in the runs' coordinates, `typeset.bubble_shape`): `_room` fills it
and takes off what the rings round the letters reach, `Canvas.room`, and the filters keep their marks within it (the
letters never give way). Without a shape, on the art, they are drawn as long as they are.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Sequence

import cv2
import numpy as np
from PIL import Image

from .. import recorder
from . import filters, glyphs, paint, sizing, warp
from .canvas import Canvas, blurred, grown, sdf, shifted
from .glyphs import Run
from .settings import Effects, Stroke, colour_rgb

Colour = tuple[int, int, int]
Box = tuple[int, int, int, int]
Shape = Sequence[np.ndarray]  # a closed shape as rings of points (n x 2, the runs' coordinates)

SS_EM = 64  # the working resolution has at least this many pixels to the em (at most 4 to an output pixel)
MITER_LIMIT = 4.0  # a mitred corner reaches at most this many times its stroke's reach (SVG's default limit)
CORNER_TURN = 40.0  # degrees the outline turns by at a corner a mitre joins (less: a curve, joined round) ...
CORNER_CHORD = 0.04  # ... between chords this long (em) on either side of it
MAX_PIXELS = 16_000_000  # the most working pixels a canvas may have (a larger one is drawn at a coarser resolution)


@dataclass
class Layer:
    """A layer of the picture: its *role* (glow, shadow, extrude, ghosts, stroke, fill), its coverage (its opacity
    included) and its colour (0..1: an RGB triple, or one for each pixel), its *opacity*, and whether a polygon of one
    colour carries it (*solid*: one colour and hard edges) - a gradient fill carries *gradient*."""

    role: str
    alpha: np.ndarray
    colour: np.ndarray
    opacity: float
    solid: bool
    gradient: tuple[Any, ...] | None = None


@dataclass
class Drawn:
    """The effected lettering at the working resolution: its canvas, its layers from the bottom, and the letters'
    own shape (*shape*: their coverage after the filters, before the paint, the rings and what lies behind)."""

    canvas: Canvas
    layers: list[Layer]
    timings: dict[str, float] = field(default_factory=dict)
    shape: np.ndarray | None = None


@dataclass
class Picture:
    """The effected lettering of a region as a picture with its top left at the output pixel (*x0*, *y0*) - the
    runs' coordinates -: the box of its ink (*bounds*: x0, y0, x1, y1; None when it has none; it may reach past the
    region's box: a shadow, a glow, a tail), the picture premultiplied (h, w, 4, float 0..1: what is laid on a page)
    and as RGBA with straight alpha (`rgba`, uint8: what an editor shows or an export keeps)."""

    x0: int
    y0: int
    bounds: Box | None
    premultiplied: np.ndarray

    @property
    def rgba(self) -> np.ndarray:
        prem = self.premultiplied
        a = prem[..., 3:4]
        straight = np.where(a > 1e-6, prem[..., :3] / np.maximum(a, 1e-6), 0.0)
        return np.clip(np.floor(np.concatenate([straight, a], axis=2) * 255.0 + 0.5), 0, 255).astype(np.uint8)


opposite = sizing.opposite  # white round dark letters, black round light ones (`typeset.opposite_ink`)


def word_room(effects: Effects, colour: Colour | None = None, contour: tuple[Colour, int] | None = None) -> float:
    """How much wider (em) each space between two words of a line is drawn with *effects* (as `sizing.at_size` gives
    them): what their own strokes take of it from the words on both sides, and their shadow, extrude or shake's
    ghosts past the strokes from the side they go to, so that what shows of two words stands as far apart as the
    plain lettering's. On the plain ground the lettering was set on (*colour* given, no *contour*: the opposite of the
    text colour, the ground a bubble has) a ring of the ground's own colour does not show and takes nothing - nor a
    shadow or an extrude of it; on a drawing (*contour*, the outline the lettering would have had there) or where the
    ground is not known, all of them do. (The automatic outline the strokes stand in for where they set none is the
    plain lettering's own and widens nothing.)"""
    ground = sizing.lightness(opposite(colour)) if colour is not None and contour is None else None
    rim = contour[0] if contour is not None else (opposite(colour) if colour is not None else (255, 255, 255))

    def shows(rgb: Sequence[int]) -> bool:
        return ground is None or abs(sizing.lightness(rgb) - ground) >= sizing.CONTRAST

    reach = 0.0  # how far past the letters the rings that show reach, either way
    total = 0.0
    for s in reversed(effects.strokes):  # (innermost first)
        total += s.width
        if s.opacity > 0 and shows(colour_rgb(s.colour) or rim):
            reach = total
    right = left = reach
    behind = []  # (how far it goes along the line, how far past the letters it starts)
    for part, along in ((effects.shadow, effects.shadow.dx if effects.shadow is not None else 0.0),
                        (effects.extrude, effects.extrude.depth * math.cos(math.radians(effects.extrude.angle))
                         if effects.extrude is not None else 0.0)):
        if part is not None and part.opacity > 0 and shows(colour_rgb(part.colour) or (0, 0, 0)):
            behind.append((along, total))
    if shows(paint.ink_of(effects.paint, colour or (0, 0, 0))):
        for f in effects.filters:  # (`filters.shake`: two ghosts of the letters moved either way along its angle)
            if f.kind == "shake" and f.strength > 0:
                along = (0.04 + 0.16 * f.strength) * math.cos(math.radians(f.angle))
                behind += [(along, 0.0), (-0.6 * along, 0.0)]
    for along, start in behind:  # (past the rings on the side it goes to)
        if along >= 0:
            right = max(right, start + along)
        if along <= 0:
            left = max(left, start - along)
    return right + left


def _strokes(effects: Effects, em: float, contour: tuple[Colour, int] | None) -> tuple[Stroke, ...]:
    """The stack drawn: the settings' own, else the automatic outline the lettering would have had (*contour*: its
    colour and its width in pixels), as one stroke."""
    if effects.strokes:
        return effects.strokes
    if contour is not None:
        rgb, width = contour
        return (Stroke(colour="#%02x%02x%02x" % tuple(int(v) for v in rgb), width=max(0.005, float(width) / em)),)
    return ()


def _margin(effects: Effects, strokes: Sequence[Stroke], after_filters: bool = False) -> float:
    """How far (em) the effects may take the lettering past its warped box (*after_filters*: past what the filters
    left, the strokes and what lies behind alone)."""
    total = sum(s.width for s in strokes)
    if any(s.join == "miter" for s in strokes):
        total *= MITER_LIMIT
    behind = 0.0
    if effects.glow is not None:
        behind = max(behind, effects.glow.size + 3.0 * effects.glow.blur)
    if effects.shadow is not None:
        behind = max(behind, max(abs(effects.shadow.dx), abs(effects.shadow.dy)) + 3.0 * effects.shadow.blur)
    if effects.extrude is not None:
        behind = max(behind, effects.extrude.depth)
    if after_filters:
        return total + behind + 0.05
    return total + behind + sum(filters.margin(f) for f in effects.filters) + 0.05


def _room(shape: Shape, canvas: Canvas, reach: float) -> np.ndarray:
    """Where on *canvas* a decoration may lie: inside the rings of *shape* (the runs' coordinates) and *reach*
    working pixels off their edge (the rings drawn round a tail stay inside too)."""
    h, w = canvas.shape
    inside = np.zeros((h, w), np.uint8)
    rings = []
    for ring in shape:
        pts = np.asarray(ring, np.float64).reshape(-1, 2)
        if len(pts) >= 3 and np.isfinite(pts).all():
            at = (pts * canvas.ss - 0.5 - (canvas.left, canvas.top)) * 16.0
            rings.append(np.round(at).astype(np.int32).reshape(-1, 1, 2))
    if rings:
        cv2.fillPoly(inside, rings, 1, lineType=cv2.LINE_8, shift=4)
    if reach > 0 and inside.any():
        depth = cv2.distanceTransform(inside, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        return depth > reach
    return inside > 0


def _tightened(canvas: Canvas, shapes: filters.Shapes, reach: float) -> tuple[Canvas | None, filters.Shapes]:
    """The canvas cut down to what the filters left (the silhouette, the ink, the ghosts) and *reach* output pixels
    round it, on whole output pixels; None where nothing is left."""
    seen = shapes.silhouette > 0
    for extra in (shapes.ink, shapes.ghosts):
        if extra is not None:
            seen = seen | (extra > 0)
    rows, cols = np.flatnonzero(seen.any(axis=1)), np.flatnonzero(seen.any(axis=0))
    if rows.size == 0:
        return None, shapes
    ss = canvas.ss
    h, w = canvas.shape
    grow = int(math.ceil(reach)) * ss
    x0, y0 = max(0, (int(cols[0]) - grow) // ss * ss), max(0, (int(rows[0]) - grow) // ss * ss)
    x1 = min(w, -(-(int(cols[-1]) + 1 + grow) // ss) * ss)
    y1 = min(h, -(-(int(rows[-1]) + 1 + grow) // ss) * ss)
    if (x0, y0, x1, y1) == (0, 0, w, h):
        return canvas, shapes
    cut = filters.Shapes(*(None if a is None else np.ascontiguousarray(a[y0:y1, x0:x1])
                           for a in (shapes.silhouette, shapes.holes, shapes.ink, shapes.ghosts, shapes.cuts)))
    return canvas.cropped(x0, y0, x1, y1), cut


def _unit(v: np.ndarray) -> np.ndarray:
    n = np.hypot(v[:, 0], v[:, 1])
    return v / np.maximum(n, 1e-9)[:, None]


def _corners(alpha: np.ndarray, px: float) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """The silhouette's corners that point outward: (each corner's point on the edge, the outward normal of the side
    arriving at it, that of the side leaving it). A corner is where the outline's direction turns by `CORNER_TURN` or
    more between chords `CORNER_CHORD` em long on either side (the most turning point of its run of points), so that
    the pixel staircase of a curve and a gentle curve are none: the mitre joins the letters' real corners, as a stroke
    of their outlines would."""
    inside = (alpha >= 0.5).astype(np.uint8)
    found, _hierarchy = cv2.findContours(inside, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    h, w = inside.shape
    k = max(3, int(round(CORNER_CHORD * px)))
    limit = math.cos(math.radians(CORNER_TURN))
    out = []
    for contour in found:
        p = contour.reshape(-1, 2).astype(np.float64)
        if len(p) < 2 * k + 2:
            continue
        before = _unit(p - np.roll(p, k, axis=0))
        after = _unit(np.roll(p, -k, axis=0) - p)
        n_before = np.stack([-before[:, 1], before[:, 0]], axis=1)
        n_after = np.stack([-after[:, 1], after[:, 0]], axis=1)
        probe = np.round(p + 1.5 * n_after).astype(int)  # which side of the outline the shape is on
        ok = (probe[:, 0] >= 0) & (probe[:, 0] < w) & (probe[:, 1] >= 0) & (probe[:, 1] < h)
        hits = np.zeros(len(p), bool)
        hits[ok] = inside[probe[ok, 1], probe[ok, 0]] > 0
        if hits.sum() * 2 > len(p):
            n_before, n_after = -n_before, -n_after
        turn = (before * after).sum(axis=1)
        outward = (after * n_before).sum(axis=1) < 0
        sharp = outward & (turn < limit)
        if not sharp.any():
            continue
        # the most turning point of each run of sharp points (none closer than k to a sharper one)
        least = np.minimum.reduce([np.roll(turn, s) for s in range(-k, k + 1)])
        picked = np.flatnonzero(sharp & (turn <= least))
        bisector = _unit(n_before[picked] + n_after[picked])
        out.append((p[picked] + 0.5 * bisector, n_before[picked], n_after[picked]))
    return out


def _miter(shape: tuple[int, int], corners: list[tuple[np.ndarray, np.ndarray, np.ndarray]],
           reach: float) -> np.ndarray:
    """The wedges a mitred stroke of *reach* pixels adds at the silhouette's outward corners (coverage), each out to
    its miter point, none where that lies past `MITER_LIMIT` times the reach (the corner stays round)."""
    mask = np.zeros(shape, np.uint8)
    for points, n_in, n_out in corners:
        for v, a, b in zip(points, n_in, n_out):
            dot = float(a @ b)
            if 1.0 + dot <= 2.0 / MITER_LIMIT ** 2:
                continue
            tip = v + reach * (a + b) / (1.0 + dot)
            quad = np.array([v, v + reach * a, tip, v + reach * b])
            cv2.fillConvexPoly(mask, np.round(quad * 16).astype(np.int32), 255, cv2.LINE_AA, shift=4)
    return mask.astype(np.float32) / 255.0


def _extruded(alpha: np.ndarray, depth: float, angle: float) -> np.ndarray:
    """*alpha* repeated *depth* pixels back along *angle*: every copy from 0 to *depth* laid together, by doubling."""
    if depth < 0.5:
        return alpha
    steps = int(math.ceil(depth / 0.75))
    k = max(1, int(math.ceil(math.log2(steps + 1))))
    step = depth / (2 ** k - 1)
    dx, dy = math.cos(math.radians(angle)), -math.sin(math.radians(angle))
    out = alpha
    n = 1
    for _ in range(k):
        out = np.maximum(out, shifted(out, dx * step * n, dy * step * n))
        n *= 2
    return out


def render(runs: Sequence[Run], effects: Effects, em: float, colour: Colour = (0, 0, 0),
           contour: tuple[Colour, int] | None = None, box: tuple[float, float, float, float] | None = None,
           vertical: bool = False, clip: tuple[int, int, int, int] | None = None,
           ss: int | None = None, shape: Shape | None = None, decorations: bool = True) -> Drawn | None:
    """The layers of the effected lettering (see the module and `apply`); None where it draws nothing. Without
    *decorations* the speed tails and the splash's drops are left out (what the typesetter's fit measures)."""
    clock = time.perf_counter()
    timings: dict[str, float] = {}

    def lap(name: str) -> None:
        nonlocal clock
        now = time.perf_counter()
        timings[name] = timings.get(name, 0.0) + (now - clock) * 1000.0
        clock = now

    em = float(em) if isinstance(em, (int, float)) and math.isfinite(em) and em > 0 else 1.0
    runs = glyphs.plain_runs(runs)
    eff = sizing.at_size(effects.checked(), em, colour, contour[0] if contour is not None else None)
    ss = ss or glyphs.supersampling(em, SS_EM)
    strokes = _strokes(eff, em, contour)
    src = glyphs.source(runs, eff, em, ss, vertical, box, word_room(eff, colour, contour) * em)
    lap("shape")
    if src is None:
        return None
    px = em * ss
    geom = warp.Geometry(src.ink, vertical, src.lines)
    bent = warp.active(eff.warp)
    wx0, wy0, wx1, wy1 = warp.bounds(eff.warp, geom, px) if bent else src.ink
    reach = _margin(eff, strokes) * em + 2.0  # output pixels
    ox0, oy0 = math.floor((wx0 + 0.5) / ss - reach), math.floor((wy0 + 0.5) / ss - reach)
    ox1, oy1 = math.ceil((wx1 + 0.5) / ss + reach), math.ceil((wy1 + 0.5) / ss + reach)
    if clip is not None:  # (what lies within the effects' reach of the clip still casts into it)
        ox0, oy0 = max(ox0, math.floor(clip[0] - reach)), max(oy0, math.floor(clip[1] - reach))
        ox1, oy1 = min(ox1, math.ceil(clip[2] + reach)), min(oy1, math.ceil(clip[3] + reach))
    if ox1 <= ox0 or oy1 <= oy0:
        return None
    if (ox1 - ox0) * (oy1 - oy0) * ss * ss > MAX_PIXELS:
        if ss > 1:
            return render(runs, effects, em, colour, contour, box, vertical, clip, ss - 1, shape, decorations)
        return None
    canvas = Canvas(((oy1 - oy0) * ss, (ox1 - ox0) * ss), ox0 * ss, oy0 * ss, ss, em, src.anchor, eff.seed)
    h, w = canvas.shape
    if not decorations:
        canvas.room = np.zeros((h, w), bool)
    elif shape is not None:
        canvas.room = _room(shape, canvas, sum(s.width for s in strokes) * px)
    if bent:
        sil = warp.warped(src.image, src.left, src.top, eff.warp, geom, px, canvas.left, canvas.top, (h, w))
    else:
        sil = np.zeros((h, w), np.float32)
        sx, sy = src.left - canvas.left, src.top - canvas.top
        x0, y0 = max(0, sx), max(0, sy)
        x1, y1 = min(w, sx + src.image.shape[1]), min(h, sy + src.image.shape[0])
        if x1 > x0 and y1 > y0:
            sil[y0:y1, x0:x1] = src.image[y0 - sy:y1 - sy, x0 - sx:x1 - sx]
    lap("warp")
    shapes = filters.Shapes(sil)
    filters.run(eff.filters, shapes, canvas)
    lap("filters")
    canvas, shapes = _tightened(canvas, shapes, _margin(eff, strokes, after_filters=True) * em + 2.0)
    if canvas is None:
        return None
    h, w = canvas.shape
    sil = shapes.silhouette
    inside = sil >= 0.5
    rows, cols = np.flatnonzero(inside.any(axis=1)), np.flatnonzero(inside.any(axis=0))
    ink_box = ((canvas.left + cols[0], canvas.top + rows[0], canvas.left + cols[-1] + 1, canvas.top + rows[-1] + 1)
               if rows.size else (geom.x0, geom.y0, geom.x1, geom.y1))
    fill_rgb, cover = paint.field(eff.paint, colour, canvas, ink_box)
    fill = sil if shapes.holes is None else sil * (1.0 - shapes.holes)
    if shapes.ink is not None:
        fill = np.maximum(fill, shapes.ink)
    fill = (fill * cover).astype(np.float32)
    gradient = None
    if eff.paint.kind == "gradient" and len(eff.paint.stops) >= 2:
        gradient = (eff.paint.angle, tuple((s.at, s.colour) for s in eff.paint.stops), ink_box)
    lap("paint")
    layers: list[Layer] = []
    outer = None
    dist = sdf(sil) if strokes or eff.glow or eff.shadow or eff.extrude else None
    if strokes:
        outline = _corners(sil, px) if any(s.join == "miter" for s in strokes) else []
        auto_rim = contour[0] if contour is not None else opposite(colour)
        widths = [s.width * px for s in strokes]
        for k, s in enumerate(strokes):  # outermost first: each reaches over every ring inside it
            r = sum(widths[k:])
            ring = grown(dist, r)
            if s.join == "miter" and outline:
                ring = np.maximum(ring, _miter((h, w), outline, r))
            if outer is None:
                outer = ring
            rgb = np.array(colour_rgb(s.colour) or auto_rim, np.float32) / 255.0
            layers.append(Layer("stroke", (ring * s.opacity).astype(np.float32), rgb, s.opacity, True))
    lap("strokes")
    whole = np.maximum(outer if outer is not None else sil, fill)
    behind: list[Layer] = []
    if eff.glow is not None and eff.glow.opacity > 0:
        g = eff.glow
        spread = grown(sdf(whole), g.size * px) if g.size > 0 else whole
        alpha = blurred(spread, g.blur * px) * g.opacity
        behind.append(Layer("glow", alpha.astype(np.float32), np.array(colour_rgb(g.colour) or (255, 255, 255),
                                                                         np.float32) / 255.0, g.opacity, False))
    if eff.shadow is not None and eff.shadow.opacity > 0:
        sh = eff.shadow
        alpha = blurred(shifted(whole, sh.dx * px, sh.dy * px), sh.blur * px) * sh.opacity
        behind.append(Layer("shadow", alpha.astype(np.float32), np.array(colour_rgb(sh.colour) or (0, 0, 0),
                                                                           np.float32) / 255.0, sh.opacity,
                            sh.blur * px < 0.2))
    if eff.extrude is not None and eff.extrude.opacity > 0 and eff.extrude.depth > 0:
        ex = eff.extrude
        alpha = _extruded(whole, ex.depth * px, ex.angle) * ex.opacity
        behind.append(Layer("extrude", alpha.astype(np.float32), np.array(colour_rgb(ex.colour) or (0, 0, 0),
                                                                            np.float32) / 255.0, ex.opacity, True))
    if shapes.ghosts is not None:
        rgb = np.array(paint.ink_of(eff.paint, colour), np.float32) / 255.0
        behind.append(Layer("ghosts", shapes.ghosts.astype(np.float32), rgb, 1.0, False))
    solid_fill = eff.paint.kind in ("solid", "gradient")
    fill_layer = Layer("fill", fill, fill_rgb if isinstance(fill_rgb, np.ndarray) else np.asarray(fill_rgb),
                       eff.paint.opacity, solid_fill, gradient)
    layers = behind + layers + [fill_layer]
    if shapes.cuts is not None:
        keep = 1.0 - shapes.cuts
        for layer in layers:
            layer.alpha = (layer.alpha * keep).astype(np.float32)
    lap("shadow")
    return Drawn(canvas, layers, timings, sil)


def _composite(drawn: Drawn) -> tuple[np.ndarray, int, int]:
    """The layers laid one over another, premultiplied (h, w, 4, float 0..1) at the working resolution, cut to the
    part any of them covers (on whole output pixels), and where that part starts on the canvas (x, y)."""
    h, w = drawn.canvas.shape
    ss = drawn.canvas.ss
    seen = np.zeros((h, w), bool)
    for layer in drawn.layers:
        seen |= layer.alpha > 0
    rows, cols = np.flatnonzero(seen.any(axis=1)), np.flatnonzero(seen.any(axis=0))
    if rows.size == 0:
        return np.zeros((0, 0, 4), np.float32), 0, 0
    x0, y0 = int(cols[0]) // ss * ss, int(rows[0]) // ss * ss
    x1, y1 = min(w, -(-(int(cols[-1]) + 1) // ss) * ss), min(h, -(-(int(rows[-1]) + 1) // ss) * ss)
    # front to back: what each layer shows is its coverage times what the layers over it let through
    through = np.ones((y1 - y0, x1 - x0), np.float32)
    channels = [np.zeros((y1 - y0, x1 - x0), np.float32) for _ in range(3)]
    shown = np.empty_like(through)
    for layer in reversed(drawn.layers):
        a = np.ascontiguousarray(layer.alpha[y0:y1, x0:x1])
        cv2.multiply(through, a, dst=shown)
        if layer.colour.ndim == 3:
            colour = layer.colour[y0:y1, x0:x1]
            for k in range(3):
                channels[k] += shown * colour[..., k]
        else:
            for k in range(3):
                cv2.scaleAdd(shown, float(layer.colour[k]), channels[k], dst=channels[k])
        cv2.subtract(through, shown, dst=through)  # (through * (1 - a))
    return cv2.merge([*channels, 1.0 - through]), x0, y0


def apply(runs: Sequence[Run], effects: Effects, em: float, colour: Colour = (0, 0, 0),
          contour: tuple[Colour, int] | None = None, box: tuple[float, float, float, float] | None = None,
          vertical: bool = False, clip: tuple[int, int, int, int] | None = None,
          timings: dict[str, float] | None = None, shape: Shape | None = None) -> Picture | None:
    """The laid-out text of one region (*runs*, as its typesetter draws them, at the lettering's size *em* in
    pixels) as a picture with *effects*: in order, the shape (the runs drawn, `glyphs`), the per-letter adjustments,
    the warp (`warp`), the filters (`filters`), the paint (`paint`), the strokes, the shadow, extrude and glow, laid
    together (see the module); each stage left out where the settings ask nothing of it. *colour* is the region's text
    colour (the paint's where it names none), *contour* the automatic outline the lettering would have had (its colour
    and its width in pixels, or None: a stroke's automatic colour is then the opposite of the text's), *box* the
    region's box (a path's frame), *vertical* for stacked lettering, *clip* the part of the output wanted (x0, y0, x1,
    y1; None: all of it), *shape* the closed shape of the bubble the lettering was fitted to (rings, the runs'
    coordinates: the speed tails and a splash's drops stay inside it; None: lettering on a drawing, they keep their
    length). None where nothing is drawn. *timings*, where given, gets each stage's milliseconds."""
    clock = time.perf_counter()
    drawn = render(runs, effects, em, colour, contour, box, vertical, clip, shape=shape)
    if drawn is None:
        return None
    prem, px0, py0 = _composite(drawn)
    c = drawn.canvas
    if prem.size == 0:
        return None
    if c.ss > 1:
        prem = cv2.resize(prem, (prem.shape[1] // c.ss, prem.shape[0] // c.ss), interpolation=cv2.INTER_AREA)
    x0, y0 = (c.left + px0) // c.ss, (c.top + py0) // c.ss
    if clip is not None:
        cx0, cy0 = max(0, clip[0] - x0), max(0, clip[1] - y0)
        cx1, cy1 = min(prem.shape[1], clip[2] - x0), min(prem.shape[0], clip[3] - y0)
        if cx1 <= cx0 or cy1 <= cy0:
            return None
        prem = prem[cy0:cy1, cx0:cx1]
        x0, y0 = x0 + cx0, y0 + cy0
    prem = np.ascontiguousarray(np.clip(prem, 0.0, 1.0))
    seen = prem[..., 3] >= 0.5 / 255.0
    rows, cols = np.flatnonzero(seen.any(axis=1)), np.flatnonzero(seen.any(axis=0))
    bounds = ((x0 + int(cols[0]), y0 + int(rows[0]), x0 + int(cols[-1]) + 1, y0 + int(rows[-1]) + 1)
              if rows.size else None)
    if timings is not None:
        timings.update(drawn.timings)
        timings["compose"] = (time.perf_counter() - clock) * 1000.0 - sum(drawn.timings.values())
    return Picture(x0, y0, bounds, prem)


def lay(image: Image.Image, picture: Picture) -> Box | None:
    """*picture* laid over *image* (RGB, RGBA or L) where it lies on it, its edges blended; the part of the image it
    changed (None: none)."""
    if picture.bounds is None:
        return None
    h, w = picture.premultiplied.shape[:2]
    x0, y0 = picture.x0, picture.y0
    ix0, iy0 = max(0, x0), max(0, y0)
    ix1, iy1 = min(image.width, x0 + w), min(image.height, y0 + h)
    if ix1 <= ix0 or iy1 <= iy0:
        return None
    prem = picture.premultiplied[iy0 - y0:iy1 - y0, ix0 - x0:ix1 - x0]
    a = prem[..., 3:4]
    if image.mode == "L":
        lum = prem[..., 0] * 0.299 + prem[..., 1] * 0.587 + prem[..., 2] * 0.114
        under = np.asarray(image.crop((ix0, iy0, ix1, iy1)), dtype=np.float32)
        out = under * (1.0 - a[..., 0]) + lum * 255.0
    else:
        under = np.asarray(image.crop((ix0, iy0, ix1, iy1)).convert("RGBA" if image.mode == "RGBA" else "RGB"),
                           dtype=np.float32)
        out = under.copy()
        out[..., :3] = under[..., :3] * (1.0 - a) + prem[..., :3] * 255.0
        if image.mode == "RGBA":
            out[..., 3] = under[..., 3] * (1.0 - a[..., 0]) + a[..., 0] * 255.0
    done = Image.fromarray(np.clip(np.floor(out + 0.5), 0, 255).astype(np.uint8),
                           "L" if image.mode == "L" else ("RGBA" if image.mode == "RGBA" else "RGB"))
    if done.mode != image.mode:
        done = done.convert(image.mode)
    image.paste(done, (ix0, iy0))
    b = picture.bounds
    return (max(b[0], ix0), max(b[1], iy0), min(b[2], ix1), min(b[3], iy1))


def record(image: Image.Image, runs: Sequence[Run], effects: Effects | None, em: float, colour: Colour,
           contour: tuple[Colour, int] | None, box: tuple[float, float, float, float] | None,
           vertical: bool = False, shape: Shape | None = None) -> None:
    """While this thread records the lettering drawn on *image* (`render.recorder`: `Pipeline._set_text` for a region
    whose lettering a translation file is to hold as outlines), the drawing about to be made kept as a call (*effects*
    None: the plain lettering); nothing otherwise, and nothing drawn or traced here."""
    if recorder.recording(image):
        recorder.add(glyphs.plain_runs(runs), effects, em, colour, contour, box, vertical, shape)


def draw_lines(image: Image.Image, runs: Sequence[Run], effects: Effects, em: float, colour: Colour = (0, 0, 0),
               contour: tuple[Colour, int] | None = None, box: tuple[float, float, float, float] | None = None,
               vertical: bool = False, shape: Shape | None = None) -> Box | None:
    """The typesetter's hook (`typeset.letter_text`'s *effects*): *runs* - the lines (or the cells) it would have
    drawn on *image* with their font's ``draw`` in *colour*, with the outline *contour* - drawn with *effects* as one
    picture (`apply`, *shape* the bubble's interior they were fitted to) laid over *image*; the part of the image
    changed (None: none). Recorded as outlines while this thread records (`record`)."""
    record(image, runs, effects, em, colour, contour, box, vertical, shape)
    with recorder.inside():  # (what it draws is this call)
        picture = apply(runs, effects, em, colour, contour, box, vertical, clip=(0, 0, image.width, image.height),
                        shape=shape)
    return lay(image, picture) if picture is not None else None
