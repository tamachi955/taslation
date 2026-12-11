"""A line's layers made and drawn (`taslation.layers`): on the writer's page, the tight lettering mask and its lock and
the hole the erase takes; the pattern layer of a screentone the program redrew and the lettering layer of a region
whose lettering the person styled; on the reader's page, the mask placed (registered where that is sure), the hole
placed with it and the layers drawn.

The writer's side: what needs the page runs on the page it was read on, so that a translation file made later from
the stores holds it (`packs.export_translations` has no page): the mask, its lock and the hole when a page's lines
are stored (`Pipeline._store_regions`), a tone's tile when the program's own erase redrew one
(`Pipeline._keep_layers`). The lettering needs nothing of the page: the calls that drew it are kept with the line
(`render.recorder`, `layers.DRAWN`), and the export makes its layer from them (`lettering_layer`), so that lettering a
page costs nothing more. The reader's side runs only for lines that came with layers from a file; a page with none
never comes here.

Units are the file's (`layers.UNIT`): positions in 1/10000 of the page's content box, lengths in 1/10000 of its
height; a layer's viewBox has lengths in 1/10000 of the page's height too, so that it keeps its proportions on a page of
any size."""

from __future__ import annotations

import base64
import math
import re
from dataclasses import dataclass
from typing import Any, Sequence

import cv2
import numpy as np

from .. import layers as line_layers, svglayer
from ..regions import TextRegion
from ..svglayer import curves
from . import linefind, own_erase, pagescale, recorder, register, tone

UNIT = line_layers.UNIT
MASK_TOL = 0.0004  # of the page's height: how far a mask's outline may lie from the hole's edge (0.47 px at 1170)
LOCK_MARGIN = 8  # px round the hole in the template the writer registers (the search's own margin comes on top)
CURVE_TOL = 0.35  # px of the writer's page: how far a lettering layer's curves may lie from the drawn outlines (their
# own tracing is within 0.35 working px: `effects.vector.SIMPLIFY`)
ERASE_PAD = 4  # px at 1170 px of page height: an erase layer covers the hole's bounds this much wider every way
LINES_TOL = 0.0002  # of the page's height (0.23 px at 1170): how far the outlines of the lines an erase drew over a
# tone may lie from their coverage (round 2's `TOL_FINE`)
LINE_KEEP = 0.35  # a line's coverage (its darkness against the tile over the 90th percentile's) kept from this on
LINES_LEAST = (5, 15)  # px of the lines' skeleton within the hole, and of coverage kept, at the least (round 3's)
INK_LEVEL = 110  # grey levels: the original lettering's ink within the erase hole is darker than this (lighter than 255
# less it in a dark region): the mask the lock is made and checked against (the sample set's 1,519 lines: sure 95.5 %,
# trusted 92-95 % and no wrong lock at x0.85-1.5 moved 0.3-1 %, against 4.5 % sure for the hole itself)
HOLE_LEVEL = 0.1  # the reader's hole: where the placed hole's (or mask's) coverage is above this
HOLE_GROW = 3  # px at 1170: a hole the reader makes from the mask (a file without the hole) grown this much into the
# ground ...
LINE_STOP = 1  # px: ... stopping this far before a line that leaves the hole
INK_EDGE = 2  # px at 1170: ... after taking this much round the mask whatever lies there (the lettering's soft edge)
LINE_DEPTH = 60  # grey levels darker than the ground's median: a line's pixel (on a light ground; lighter on a dark)
FLAT_SPREAD = 6  # grey levels: the spread (between the 10th and 90th percentile) of a flat ground's ring
FLAT_BAND = 6  # px at 1170: the ring a flat ground is judged on


def _bounds(mask: np.ndarray) -> tuple[int, int, int, int] | None:
    ys, xs = np.nonzero(mask)
    if not xs.size:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def grey(rgb: np.ndarray) -> np.ndarray:
    """The grey of an RGB picture as the registration takes it (`tone.luma`)."""
    return tone.luma(rgb)


def _outlines(binary: np.ndarray, x0: int, y0: int, box: Sequence[int]) -> list[list[list[int]]]:
    """The outer outlines of *binary* (bool, a crop of the frame at *x0*, *y0*), simplified within `MASK_TOL` of the
    page's height, in the file's units of the page whose content box is *box*."""
    bx0, by0, bx1, by1 = box
    pw, ph = bx1 - bx0, by1 - by0
    contours, _h = cv2.findContours(binary.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    eps = max(0.25, MASK_TOL * ph)
    shapes = []
    for c in contours:
        if cv2.contourArea(c) < 1.0:
            continue
        poly = cv2.approxPolyDP(c, eps, True).reshape(-1, 2).astype(np.float64)
        if len(poly) < 3:
            continue
        # (a contour runs through the centres of the edge pixels: half a pixel out to the pixels' edge)
        centre = poly.mean(axis=0)
        out = poly + 0.5 + 0.5 * np.sign(poly - centre)
        shapes.append([[int(round((x + x0 - bx0) / pw * UNIT)), int(round((y + y0 - by0) / ph * UNIT))]
                       for x, y in out])
    return shapes


def _within_caps(shapes: Sequence[Sequence[Any]]) -> bool:
    return (bool(shapes) and len(shapes) <= line_layers.MAX_SHAPES
            and sum(len(s) for s in shapes) <= line_layers.MAX_MASK_POINTS)


def mask_record(rgb: np.ndarray, region: TextRegion, box: Sequence[int], dark: bool = False,
                dark_threshold: int = 140, page_grey: np.ndarray | None = None) -> dict[str, Any] | None:
    """The mask, lock and hole of *region* on the frame *rgb* whose page's content box is *box* (x0, y0, x1, y1 in
    the frame), each as outer outlines simplified within `MASK_TOL` of the page's height, in the file's units: the
    mask, the original lettering's ink within the hole the program's erase takes (darker than `INK_LEVEL`, lighter
    than its negative in a *dark* region; the hole itself where it has none, or more than the caps); the writer's
    registration of the mask on its own page (`register.self_register`: its bias as lengths of the page's height, its
    scale, whether it was sure, the page's height); and the hole (`own_erase.lettering_hole`: the area the writer's
    erase takes, a white ring round lettering on art with it), which the reader erases where the mask places it;
    left out past the caps. None where the hole is empty or lies off the page. *page_grey*: the page's grey (`grey`
    of the content box), where the caller has it."""
    bx0, by0, bx1, by1 = (int(v) for v in box)
    pw, ph = bx1 - bx0, by1 - by0
    if pw <= 0 or ph <= 0:
        return None
    hole = own_erase.lettering_hole(rgb, region, dark, dark_threshold)
    hole[:by0] = False
    hole[by1:] = False
    hole[:, :bx0] = False
    hole[:, bx1:] = False
    found = _bounds(hole)
    if found is None:
        return None
    content = (bx0, by0, bx1, by1)
    x0, y0, x1, y1 = found
    crop = hole[y0:y1, x0:x1]
    holes = _outlines(crop, x0, y0, content)
    page_l = page_grey if page_grey is not None else grey(rgb[by0:by1, bx0:bx1])
    g = page_l[y0 - by0:y1 - by0, x0 - bx0:x1 - bx0]
    ink = crop & ((g > 255 - INK_LEVEL) if dark else (g < INK_LEVEL))
    inked = _bounds(ink)
    inks = _outlines(ink, x0, y0, content) if inked is not None else []
    if inked is not None and _within_caps(inks):
        shapes = inks
        x0, y0, x1, y1 = inked[0] + x0, inked[1] + y0, inked[2] + x0, inked[3] + y0
    elif _within_caps(holes):
        shapes = holes
    else:
        return None
    record: dict[str, Any] = {"mask": shapes}
    if _within_caps(holes):
        record["hole"] = holes
    cx0, cy0 = max(bx0, x0 - LOCK_MARGIN), max(by0, y0 - LOCK_MARGIN)
    cx1, cy1 = min(bx1, x1 + LOCK_MARGIN), min(by1, y1 + LOCK_MARGIN)
    tmpl = placed_mask(shapes, (bx0, by0, bx1, by1), (cx0, cy0, cx1, cy1))
    # (registered on a window of the page that holds every pixel the search reads - its reach and its blur's - so
    # that the page is not padded whole for each region; where the window meets the page's edge it is the edge)
    reach = int(math.ceil(register.REG_RANGE * ph)) + 2 + 8
    wx0, wy0 = max(0, cx0 - bx0 - reach), max(0, cy0 - by0 - reach)
    wx1, wy1 = min(pw, cx1 - bx0 + reach), min(ph, cy1 - by0 + reach)
    own = register.self_register(page_l[wy0:wy1, wx0:wx1], tmpl, (cx0 - bx0 - wx0, cy0 - by0 - wy0), False, ph)
    record["lock"] = {"shift": [int(round(own["dx"] / ph * UNIT)), int(round(own["dy"] / ph * UNIT))],
                      "scale": round(float(own["k"]), 4), "sure": bool(own["sure"]), "height": int(ph)}
    return line_layers.checked(record)


def placed_mask(shapes: Sequence[Sequence[Sequence[int]]], box: Sequence[int], crop: Sequence[int]) -> np.ndarray:
    """The mask's outlines (*shapes*, file units of a page whose content box is *box* in the frame) drawn as coverage
    (0-1, float32, 4 x 4 samples a pixel) on the frame's *crop* (x0, y0, x1, y1: the part drawn, which may reach past
    the page)."""
    bx0, by0, bx1, by1 = box
    pw, ph = bx1 - bx0, by1 - by0
    cx0, cy0, cx1, cy1 = (int(v) for v in crop)
    ss = 4
    shift = 4  # (fixed-point bits of cv2.fillPoly)
    canvas = np.zeros(((cy1 - cy0) * ss, (cx1 - cx0) * ss), np.uint8)
    polys = []
    for s in shapes:
        p = np.asarray(s, np.float64)
        x = (p[:, 0] / UNIT * pw + bx0 - cx0) * ss
        y = (p[:, 1] / UNIT * ph + by0 - cy0) * ss
        polys.append(np.round(np.stack([x, y], axis=1) * (1 << shift)).astype(np.int32))
    if polys:
        cv2.fillPoly(canvas, polys, 255, cv2.LINE_8, shift)
    small = cv2.resize(canvas.astype(np.float32) / 255.0, (cx1 - cx0, cy1 - cy0), interpolation=cv2.INTER_AREA)
    return np.clip(small, 0.0, 1.0).astype(np.float32)


def lock_in_px(lock: dict[str, Any] | None, height: int) -> tuple[dict[str, float] | None, float]:
    """A stored lock as `register.place` takes it - its bias in pixels of the writer's page - and the reader's page's
    scale against the writer's (its *height* over the lock's): (None, 1.0) where no lock is stored."""
    if not lock:
        return None, 1.0
    writer = max(1, int(lock["height"]))
    own = {"dx": lock["shift"][0] / UNIT * writer, "dy": lock["shift"][1] / UNIT * writer, "k": float(lock["scale"]),
           "sure": 1.0 if lock["sure"] else 0.0}
    return own, height / writer


def placement(page_grey: np.ndarray, record: dict[str, Any] | None, nbox: Sequence[float]
              ) -> tuple[register.Placement, np.ndarray | None, tuple[int, int, int, int]]:
    """Where the reader puts a line with layers *record* whose box is *nbox* (page fractions) on its page *page_grey*
    (the content box's grey): the placement (`register.place`: the identity unless a sure lock of the writer's and its
    own sure registration move the mask), the mask's coverage as placed by the box (None: no mask) and the page's
    pixels (x0, y0, x1, y1) that coverage covers (the box grown by the search's reach)."""
    h, w = page_grey.shape[:2]
    reach = int(math.ceil(register.REG_RANGE * h)) + 2
    x0, y0 = max(0, int(math.floor(nbox[0] * w)) - reach), max(0, int(math.floor(nbox[1] * h)) - reach)
    x1, y1 = min(w, int(math.ceil(nbox[2] * w)) + reach), min(h, int(math.ceil(nbox[3] * h)) + reach)
    crop = (x0, y0, x1, y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return register.Placement(register.IDENTITY.copy(), False, False, 0.0, 0.0, 0.0), None, crop
    shapes = (record or {}).get("mask")
    if not shapes:
        return register.Placement(register.IDENTITY.copy(), False, False, 0.0, 0.0, 0.0), None, crop
    cov = placed_mask(shapes, (0, 0, w, h), crop)
    own, s = lock_in_px((record or {}).get("lock"), h)
    return register.place(page_grey, cov, x0, y0, own, s, h), cov, crop




# ------------------------------------------------------------------ the writer's layers


def _layer_frame(box_px: Sequence[float], content: Sequence[int]) -> tuple[list[int], float, float, float]:
    """The file's box of a layer covering *box_px* (frame px; the page's content box *content*), and the viewBox's
    width, height and px-to-unit factor (lengths of the page's height)."""
    bx0, by0, bx1, by1 = content
    pw, ph = bx1 - bx0, by1 - by0
    x0, y0, x1, y1 = box_px
    box = [int(math.floor((x0 - bx0) / pw * UNIT)), int(math.floor((y0 - by0) / ph * UNIT)),
           int(math.ceil((x1 - bx0) / pw * UNIT)), int(math.ceil((y1 - by0) / ph * UNIT))]
    box = [min(max(v, line_layers.COORD_RANGE[0]), line_layers.COORD_RANGE[1]) for v in box]
    if box[2] <= box[0]:
        box[2] = box[0] + 1
    if box[3] <= box[1]:
        box[3] = box[1] + 1
    k = UNIT / ph
    return box, (box[2] - box[0]) / UNIT * pw * k, (box[3] - box[1]) / UNIT * ph * k, k


def _origin_px(box: Sequence[int], content: Sequence[int]) -> tuple[float, float]:
    bx0, by0, bx1, by1 = content
    return bx0 + box[0] / UNIT * (bx1 - bx0), by0 + box[1] / UNIT * (by1 - by0)


def tone_lines(image: np.ndarray, hole: np.ndarray, found: tone.Tile, scale: float
               ) -> tuple[curves.Shape, float, tuple[int, int]] | None:
    """The lines the program's erase drew again inside *hole* (bool, the frame) on a tone (*image*: the page after the
    erase; *found*: the tone's tile, lattice and origin in the frame's px), as round 3 of the layer measurement found
    them (`tools/layer_bench_r3.py`'s `tone_lines`): what is darker than the tile there (`linefind.tile_dark`) in
    pieces of line (`linefind.find_lines`), as a coverage scaled by the 90th percentile of their darkness and kept
    from `LINE_KEEP`, inside the hole only - nothing of the page round it -, traced within `LINES_TOL` of the page's
    height (`curves.vectorise`); with the lines' median grey and the crop's corner in the frame. None where the
    hole holds less line than `LINES_LEAST`."""
    ys, xs = np.nonzero(hole)
    if not xs.size:
        return None
    h, w = hole.shape
    x0, y0 = max(0, int(xs.min()) - 2), max(0, int(ys.min()) - 2)
    x1, y1 = min(w, int(xs.max()) + 3), min(h, int(ys.max()) + 3)
    g = tone.luma(image[y0:y1, x0:x1]).astype(np.float32)
    inside = hole[y0:y1, x0:x1]
    d = linefind.tile_dark(g, (found.tile, found.v, found.c - np.array([x0, y0], np.float64), 1.0, 0.0), False)
    d, keep, skel = linefind.find_lines(g, False, scale, d)
    in_hole = skel & inside
    if int(in_hole.sum()) < LINES_LEAST[0]:
        return None
    ink = float(np.median(g[in_hole]))
    contrast = float(np.percentile(d[in_hole], 90))
    cov = np.clip(d / max(contrast, 20.0), 0, 1) * (tone.grow(keep, 1) & inside)
    if int((cov >= LINE_KEEP).sum()) < LINES_LEAST[1]:
        return None
    shape = curves.vectorise(cov, LINES_TOL * pagescale.TUNED_HEIGHT * scale)
    if not shape.curves:
        return None
    return shape, ink, (x0, y0)


def erase_item(found: tone.Tile, found_box: Sequence[int], content: Sequence[int],
               lines: tuple[curves.Shape, float, tuple[int, int]] | None = None) -> dict[str, Any] | None:
    """The erase layer of a tone the program's own erase redrew (`tone.fill`'s tile *found*, its lattice and origin in
    the frame's px) over a hole whose bounds are *found_box* (frame px): one period's tile repeated on its lattice
    (`svglayer.TilePattern`) over those bounds `ERASE_PAD` wider, the page's content box being *content*; and over
    the tile the *lines* the erase drew in the hole (`tone_lines`), filled with their grey. Nothing of the page but
    the program's own tile and lines."""
    ph = content[3] - content[1]
    pad = pagescale.px(ERASE_PAD, ph / pagescale.TUNED_HEIGHT)
    x0, y0, x1, y1 = found_box
    box, width, height, k = _layer_frame((x0 - pad, y0 - pad, x1 + pad, y1 + pad), content)
    ox, oy = _origin_px(box, content)
    tile = np.clip(np.round(found.tile), 0, 255).astype(np.uint8)
    v = tuple(tuple(float(c) * k for c in row) for row in found.v)
    origin = ((float(found.c[0]) - ox) * k, (float(found.c[1]) - oy) * k)
    square = ((0.0, 0.0), (width, 0.0), (width, height), (0.0, height))
    items = [svglayer.Outline(contours=(square,), paint=svglayer.TilePattern(tile, v, origin))]
    if lines is not None:
        shape, ink, (cx, cy) = lines

        def unit(p: Any) -> tuple[int, int]:
            return round((float(p[0]) + cx - ox) * k), round((float(p[1]) + cy - oy) * k)

        contours = tuple((unit(sub[0][0]), *(tuple(unit(b[i]) for i in (1, 2, 3)) for b in sub))
                         for sub in shape.curves if sub)
        grey = int(np.clip(round(ink), 0, 255))
        items.append(svglayer.Outline(contours=contours, paint=f"#{grey:02x}{grey:02x}{grey:02x}", rule="evenodd"))
    svg = svglayer.to_svg(width, height, items)
    if len(svg) > line_layers.MAX_SVG:  # (lines too many to keep: the tile alone)
        svg = svglayer.to_svg(width, height, items[:1])
    svglayer.check(svg)
    return {"role": "erase", "box": box, "svg": svg.decode("utf-8")}


def _hex(colour: str, opacity: float) -> str:
    a = int(round(min(max(opacity, 0.0), 1.0) * 255))
    return colour if a >= 255 else f"{colour}{a:02x}"


def lettering_layer(drawn: dict[str, Any]) -> dict[str, Any] | None:
    """The lettering layer of a line's kept calls *drawn* (`layers.DRAWN`: `render.recorder`'s calls, the page's
    content box they were drawn in and what they were drawn for): each call's lettering as outlines
    (`effects.outline_polygons`, the plain lettering with no effect) made into the layer by `lettering_item`. Nothing
    of the page is read. FileNotFoundError where a font the calls name is no longer on this computer."""
    from .effects import outline_polygons
    from .effects.settings import Effects

    got = []
    for call in recorder.from_json(drawn):
        outlines = outline_polygons(call.runs, call.effects if call.effects is not None else Effects(), call.em,
                                    call.colour, call.contour, call.box, call.vertical)
        got.append((outlines, call.box, call.frame, call.clip))
    return lettering_item(got, drawn["content"], drawn["for"])


def lettering_item(drawn: Sequence[Any], content: Sequence[int], made: str) -> dict[str, Any] | None:
    """The lettering layer of the outlines *drawn* (each drawing of the region's lettering as
    `effects.outline_polygons`, points as shares of the box it was drawn in - None: frame px -, the frame that box lies
    in - None for the page itself: frame px -, and optionally the polygons (frame px) the page keeps of it), as cubic
    curves within `CURVE_TOL` px (`curves.ring_curves`), each shape in its colour and opacity (a gradient fill as its
    gradient, a fill of tone, lines or hatch as its screen: `svglayer.Screen`), from the bottom, cut where the page
    cuts it. *made*: what it was drawn for (`layers.made_for`). None where nothing was drawn."""
    rings_px = []
    for outlines, region_box, frame, *rest in drawn:
        rx0, ry0, rx1, ry1 = region_box if region_box is not None else (0.0, 0.0, 1.0, 1.0)
        clip = rest[0] if rest else None
        rw, rh = max(1e-9, rx1 - rx0), max(1e-9, ry1 - ry0)

        def placed(share: np.ndarray) -> np.ndarray:
            px = np.stack([rx0 + share[:, 0] * rw, ry0 + share[:, 1] * rh], axis=1)
            return px if frame is None else register.apply(frame, px)

        for shape in outlines.shapes:
            polys = [[placed(np.array(ring, np.float64).reshape(-1, 2)) for ring in poly] for poly in shape.polygons]
            gradient = None
            if shape.gradient is not None:
                angle, stops, (gx0, gy0, gx1, gy1) = shape.gradient
                a = math.radians(angle)
                centre = placed(np.array([[(gx0 + gx1) / 2, (gy0 + gy1) / 2]]))[0]
                half = 0.5 * (abs(math.cos(a)) * (gx1 - gx0) * rw + abs(math.sin(a)) * (gy1 - gy0) * rh)
                ends = np.array([[centre[0] - math.cos(a) * half, centre[1] + math.sin(a) * half],
                                 [centre[0] + math.cos(a) * half, centre[1] - math.sin(a) * half]])
                if frame is not None:  # (the direction turned with the frame round its centre)
                    ends = register.apply(np.hstack([frame[:, :2], (centre - frame[:, :2] @ centre)[:, None]]), ends)
                gradient = (ends, stops)
            screen = None
            if shape.screen is not None:  # (its origin and the ends of its vectors, as the polygons are placed)
                sc = shape.screen
                screen = (sc, placed(np.array([sc.origin, *sc.ends], np.float64)))
            rings_px.append((shape, polys, (gradient, screen), clip))
    pts = [p for _s, polys, _g, _c in rings_px for poly in polys for p in poly if len(p)]
    if not pts:
        return None
    allp = np.concatenate(pts)
    box, width, height, k = _layer_frame((allp[:, 0].min() - 1, allp[:, 1].min() - 1, allp[:, 0].max() + 1,
                                          allp[:, 1].max() + 1), content)
    ox, oy = _origin_px(box, content)
    items = []

    def unit(p: Any) -> tuple[int, int]:
        return round((float(p[0]) - ox) * k), round((float(p[1]) - oy) * k)

    for shape, polys, (gradient, screen), clip in rings_px:
        contours = []
        for poly in polys:
            for ring in poly:
                fitted = curves.ring_curves(ring, CURVE_TOL)
                if not fitted:
                    continue
                # (whole units: 1/10000 of the page's height, a tenth of a pixel at 1170 px - well within the fit's
                # tolerance -, and less than half the text of four decimals)
                contours.append((unit(fitted[0][0]), *(tuple(unit(b[i]) for i in (1, 2, 3)) for b in fitted)))
        if not contours:
            continue
        paint: Any = _hex(shape.colour, 1.0)
        if gradient is not None:
            (sx, sy), (ex, ey) = gradient[0]
            paint = svglayer.LinearGradient(((sx - ox) * k, (sy - oy) * k), ((ex - ox) * k, (ey - oy) * k),
                                            tuple((float(at), str(c)) for at, c in gradient[1]))
        elif screen is not None:
            sc, (o, e1, e2) = screen
            paint = svglayer.Screen(sc.kind, (((e1[0] - o[0]) * k, (e1[1] - o[1]) * k),
                                              ((e2[0] - o[0]) * k, (e2[1] - o[1]) * k)),
                                    ((o[0] - ox) * k, (o[1] - oy) * k), float(sc.share), sc.ink, sc.ground)
        cut = None if clip is None else tuple(tuple(unit(p) for p in ring) for ring in clip if len(ring) >= 3)
        items.append(svglayer.Outline(contours=tuple(contours), paint=paint, rule="evenodd",
                                      opacity=float(shape.opacity), clip=cut or None))
    if not items:
        return None
    svg = svglayer.to_svg(width, height, items)
    if len(svg) > line_layers.MAX_SVG:
        return None
    svglayer.check(svg)
    return {"role": "lettering", "box": box, "svg": svg.decode("utf-8"), "for": made}


# ------------------------------------------------------------------ the reader's side


@dataclass
class Placed:
    """A line with layers from a translation file on the reader's page: its layers (*record*), whether the line is
    still as the file had it (*intact*: its seal holds) and its *text*, the page's content box (*content*, frame px),
    where its mask was placed (*place*, *crop*: content box px) and the hole the reader erases (*hole*: bool, of the
    frame's px from *at*; None: neither a hole nor a mask): the file's hole moved as the mask was placed, else the
    mask as placed, which the reader grows into the ground (*grow*, `grown_hole`)."""

    record: dict[str, Any]
    intact: bool
    text: str
    content: tuple[int, int, int, int]
    place: register.Placement
    crop: tuple[int, int, int, int]
    hole: np.ndarray | None = None
    at: tuple[int, int] = (0, 0)
    grow: bool = True

    def frame_hole(self, shape: tuple[int, ...]) -> np.ndarray | None:
        """The hole as a bool of the frame of *shape*."""
        if self.hole is None:
            return None
        out = np.zeros(shape[:2], bool)
        x, y = self.at
        h, w = self.hole.shape
        x0, y0, x1, y1 = max(0, x), max(0, y), min(shape[1], x + w), min(shape[0], y + h)
        if x1 > x0 and y1 > y0:
            out[y0:y1, x0:x1] = self.hole[y0 - y:y1 - y, x0 - x:x1 - x]
        return out


def placed(page_grey: np.ndarray, record: dict[str, Any], nbox: Sequence[float], content: Sequence[int],
           intact: bool, text: str) -> Placed:
    """A file's line with layers *record* placed on the reader's page (`placement`), *page_grey* the grey of the
    content box *content* (frame px), *nbox* the line's box (page fractions)."""
    place, cov, crop = placement(page_grey, record, nbox)
    out = Placed(record, intact, text, tuple(int(v) for v in content), place, crop)  # type: ignore[arg-type]
    erased = placed_hole(page_grey.shape, record.get("hole"), place, crop)
    if erased is not None:
        out.hole, (hx, hy) = erased
        out.at, out.grow = (int(content[0]) + hx, int(content[1]) + hy), False
    elif cov is not None:
        out.hole = reader_hole(cov, place)
        out.at = (int(content[0]) + crop[0], int(content[1]) + crop[1])
    return out


def placed_hole(shape: tuple[int, ...], shapes: Sequence[Sequence[Sequence[int]]] | None,
                place: register.Placement, crop: Sequence[int]) -> tuple[np.ndarray, tuple[int, int]] | None:
    """A file's hole (*shapes*, file units of the reader's page of *shape*: the content box's) placed as its mask was
    (*place* on *crop*, `placement`): where its coverage, moved alike, is above `HOLE_LEVEL` (bool, on a window of the
    page that holds the hole and the mask's crop, the search's reach round them both) and the window's corner (content
    box px). None: no hole, or none of it on the page."""
    if not shapes:
        return None
    h, w = shape[:2]
    pts = np.concatenate([np.asarray(s, np.float64) for s in shapes])
    reach = int(math.ceil(register.REG_RANGE * h)) + 2
    x0 = max(0, min(int(crop[0]), int(math.floor(pts[:, 0].min() / UNIT * w)) - reach))
    y0 = max(0, min(int(crop[1]), int(math.floor(pts[:, 1].min() / UNIT * h)) - reach))
    x1 = min(w, max(int(crop[2]), int(math.ceil(pts[:, 0].max() / UNIT * w)) + reach))
    y1 = min(h, max(int(crop[3]), int(math.ceil(pts[:, 1].max() / UNIT * h)) + reach))
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None
    cov = placed_mask(shapes, (0, 0, w, h), (x0, y0, x1, y1))
    # (the placement's matrix is of the mask's crop: a point there at p lies at p + d in this window)
    d = np.array([crop[0] - x0, crop[1] - y0], np.float64)
    a = place.matrix[:, :2]
    moved = np.concatenate([a, (place.matrix[:, 2] + d - a @ d)[:, None]], axis=1)
    hole = register.warp(cov, moved) > HOLE_LEVEL
    return (hole, (x0, y0)) if hole.any() else None


def box_px(box: Sequence[int], content: Sequence[int]) -> tuple[float, float, float, float]:
    """A file's box (units of the content box *content*, frame px) in the frame's px."""
    bx0, by0, bx1, by1 = content
    pw, ph = bx1 - bx0, by1 - by0
    return (bx0 + box[0] / UNIT * pw, by0 + box[1] / UNIT * ph, bx0 + box[2] / UNIT * pw, by0 + box[3] / UNIT * ph)


def moved_box(box: Sequence[float], placed: register.Placement, crop: Sequence[int], content: Sequence[int]
              ) -> tuple[float, float, float, float]:
    """*box* (frame px) moved as the placement *placed* moves its region's crop (*crop*: content box px)."""
    if not placed.used:
        return tuple(float(v) for v in box)  # type: ignore[return-value]
    ox, oy = content[0] + crop[0], content[1] + crop[1]
    corners = np.array([[box[0] - ox, box[1] - oy], [box[2] - ox, box[3] - oy]], np.float64)
    a, b = register.apply(placed.matrix, corners)
    return float(a[0] + ox), float(a[1] + oy), float(b[0] + ox), float(b[1] + oy)


def reader_hole(cov: np.ndarray, placed: register.Placement) -> np.ndarray:
    """The reader's hole on the crop: the placed mask's coverage above `HOLE_LEVEL` (never feathered inward)."""
    return register.warp(cov, placed.matrix) > HOLE_LEVEL


def grown_hole(image: np.ndarray, hole: np.ndarray, scale: float) -> np.ndarray:
    """*hole* (bool, the frame: a file's mask as placed, where the file gives no hole) taken `INK_EDGE` px wider at the
    page's *scale* whatever lies there (the lettering's own soft edge, which a tight mask leaves out), then grown
    `HOLE_GROW` px into the ground only: never onto a line's pixels (`LINE_DEPTH` levels off the ground's median) nor
    within `LINE_STOP` px of them."""
    r = pagescale.px(HOLE_GROW, scale)
    if r <= 0 or not hole.any():
        return hole
    hole = tone.grow(hole, pagescale.px(INK_EDGE, scale))
    g = tone.luma(image)
    band = tone.grow(hole, r) & ~hole
    if not band.any():
        return hole
    ground = float(np.median(g[band]))
    line = np.abs(g - ground) >= LINE_DEPTH
    stop = cv2.dilate((line & band).astype(np.uint8), np.ones((2 * LINE_STOP + 1,) * 2, np.uint8)) > 0
    return hole | (band & ~stop)


def flat_colour(image: np.ndarray, hole: np.ndarray, scale: float) -> tuple[int, int, int] | None:
    """The colour of a flat ground round *hole* (its ring's grey spread within `FLAT_SPREAD` levels), else None."""
    r = max(2, pagescale.px(FLAT_BAND, scale))
    ring = tone.grow(hole, r + 1) & ~tone.grow(hole, 1)
    if int(ring.sum()) < 50:
        return None
    g = tone.luma(image)[ring]
    lo, hi = np.percentile(g, (10, 90))
    if hi - lo > FLAT_SPREAD:
        return None
    return tuple(int(v) for v in np.median(image[ring][:, :3], axis=0))  # type: ignore[return-value]


_PATTERN = re.compile(r'<pattern id="p0" patternUnits="userSpaceOnUse" width="1" height="1" patternTransform="'
                      r'matrix\(([-0-9. ]+)\)"><image x="([-0-9.]+)" y="([-0-9.]+)" width="([0-9.]+)" height="'
                      r'([0-9.]+)" preserveAspectRatio="none" href="data:image/png;base64,([A-Za-z0-9+/=]+)"/>'
                      r'</pattern>')
_VIEWBOX = re.compile(r'viewBox="0 0 ([0-9.]+) ([0-9.]+)"')


def stored_tile(item: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, float] | None:
    """The tile of an erase layer TASlation wrote (`erase_item`'s pattern, found in its text: one written otherwise
    gives None), its lattice and origin in viewBox units, and the viewBox's width and height."""
    m, vb = _PATTERN.search(item["svg"]), _VIEWBOX.search(item["svg"])
    if m is None or vb is None:
        return None
    try:
        a, b, c, d, e, f = (float(x) for x in m.group(1).split())
        raw = cv2.imdecode(np.frombuffer(base64.b64decode(m.group(6)), np.uint8), cv2.IMREAD_GRAYSCALE)
    except (ValueError, cv2.error):
        return None
    if raw is None or raw.shape[0] != raw.shape[1] or raw.shape[0] <= 2 * svglayer.writer.TILE_PAD:
        return None
    pad = svglayer.writer.TILE_PAD
    tile = raw[pad:-pad, pad:-pad].astype(np.float64)
    return tile, np.array([[a, b], [c, d]]), np.array([e, f]), float(vb.group(1)), float(vb.group(2))


_TILE_PATH = re.compile(r'<path d="[^"]*" fill="url\(#p0\)"/>')
_DEFS = re.compile(r"<defs>.*?</defs>", re.S)


def stored_lines(item: dict[str, Any]) -> dict[str, Any] | None:
    """The lines an erase layer TASlation wrote carries over its tile (`erase_item`'s *lines*), as a layer of their
    own at the same box (the tile and its pattern left out); None where the layer is none of TASlation's tiles or
    holds no lines."""
    svg = item["svg"]
    if stored_tile(item) is None or len(_TILE_PATH.findall(svg)) != 1:
        return None
    rest = _DEFS.sub("", _TILE_PATH.sub("", svg), count=1)
    if "<path" not in rest:
        return None
    return {"role": "erase", "box": list(item["box"]), "svg": rest}


def refit_tile(image: np.ndarray, hole: np.ndarray, item: dict[str, Any], box: Sequence[float], scale: float
               ) -> bool:
    """*hole* (bool, the frame) filled in place from a stored tile (`stored_tile`) placed at *box* (frame px) and
    refitted to the reader's own ring (`tone.tile_refit`: phase, then pitch and angle a little, and levels); False
    (nothing changed) where the layer holds no such tile or the ring is too small."""
    got = stored_tile(item)
    if got is None or not hole.any():
        return False
    tile, v_u, c_u, width, height = got
    sx, sy = (box[2] - box[0]) / width, (box[3] - box[1]) / height
    v = v_u * np.array([sx, sy])
    c = np.array([box[0] + c_u[0] * sx, box[1] + c_u[1] * sy])
    band = pagescale.px(tone.TONE_BAND, scale)
    ys, xs = np.nonzero(hole)
    h, w = hole.shape
    reach = band + tone.TONE_GROW + 2
    x0, y0 = max(0, int(xs.min()) - reach), max(0, int(ys.min()) - reach)
    x1, y1 = min(w, int(xs.max()) + 1 + reach), min(h, int(ys.max()) + 1 + reach)
    if (x1 - x0) * (y1 - y0) > tone.MOST_PX:
        return False
    part = image[y0:y1, x0:x1]
    taken = hole[y0:y1, x0:x1]
    ring = tone.grow(taken, band) & ~tone.grow(taken, 1)
    if int(ring.sum()) < 300:
        return False
    off = np.array([x0, y0], np.float64)
    tf, vf, cf, gain, level, _soft, _r2 = tone.tile_refit(tile, v, c - off, tone.luma(part), ring)
    ty, tx = np.nonzero(taken)
    pred = tone.tile_predict(gain * tf + level, vf, cf, tx, ty)
    part[ty, tx, :3] = np.clip(np.round(pred), 0, 255).astype(np.uint8)[:, None]
    return True


def draw_item(image: np.ndarray, item: dict[str, Any], box: Sequence[float], clip: np.ndarray | None = None
              ) -> bool:
    """The layer *item* drawn over *image* (RGB uint8, the frame, in place) at *box* (frame px), checked against the
    profile again first and, with *clip* (bool, the frame), only inside it; False (nothing changed) where it is
    refused or lies off the frame."""
    h, w = image.shape[:2]
    left, top, right, bottom = (int(math.floor(v + 0.5)) for v in box)
    if right - left < 1 or bottom - top < 1 or right <= 0 or bottom <= 0 or left >= w or top >= h:
        return False
    try:
        layer = svglayer.check(item["svg"].encode("utf-8"))
        cut = None
        if clip is not None:
            cut = np.zeros((bottom - top, right - left), np.float32)
            cx0, cy0, cx1, cy1 = max(0, left), max(0, top), min(w, right), min(h, bottom)
            cut[cy0 - top:cy1 - top, cx0 - left:cx1 - left] = clip[cy0:cy1, cx0:cx1]
        rgba = svglayer.render(layer, right - left, bottom - top, clip_mask=cut)
    except (svglayer.Refused, ValueError, MemoryError):
        return False
    frac = (left / w, top / h, right / w, bottom / h)
    image[:] = svglayer.compose(image, rgba, frac)[..., :3]
    return True


__all__ = ["MASK_TOL", "Placed", "box_px", "draw_item", "erase_item", "flat_colour", "grey", "grown_hole",
           "lettering_item", "lettering_layer", "lock_in_px", "mask_record", "moved_box", "placed", "placed_mask",
           "placement", "reader_hole", "refit_tile", "stored_lines", "stored_tile", "tone_lines"]
