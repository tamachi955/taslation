"""A line's layers made and drawn (`taslation.layers`): on the writer's page, the tight lettering mask and its lock; the
pattern layer of a screentone the program redrew and the lettering layer of a region whose lettering the person
styled; on the reader's page, the mask placed (registered where that is sure) and the layers drawn.

The writer's side runs on the page it was read on, so that a translation file made later from the stores holds them
(`packs.export_translations` has no page): the mask and its lock when a page's lines are stored
(`Pipeline._store_regions`), a layer when a region the person styled is drawn (`Pipeline._record_layers`). The
reader's side runs only for lines that came with layers from a file; a page with none never comes here.

Units are the file's (`layers.UNIT`): positions in 1/10000 of the page's content box, lengths in 1/10000 of its
height; a layer's viewBox has lengths in 1/10000 of the page's height too, so that it keeps its proportions on a page of
any size."""

from __future__ import annotations

import math
from typing import Any, Sequence

import cv2
import numpy as np

from .. import layers as line_layers
from ..regions import TextRegion
from . import own_erase, register, tone

UNIT = line_layers.UNIT
MASK_TOL = 0.0004  # of the page's height: how far a mask's outline may lie from the hole's edge (0.47 px at 1170)
LOCK_MARGIN = 8  # px round the hole in the template the writer registers (the search's own margin comes on top)


def _bounds(mask: np.ndarray) -> tuple[int, int, int, int] | None:
    ys, xs = np.nonzero(mask)
    if not xs.size:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def grey(rgb: np.ndarray) -> np.ndarray:
    """The grey of an RGB picture as the registration takes it (`tone.luma`)."""
    return tone.luma(rgb)


def mask_record(rgb: np.ndarray, region: TextRegion, box: Sequence[int], dark: bool = False,
                dark_threshold: int = 140, page_grey: np.ndarray | None = None) -> dict[str, Any] | None:
    """The mask and lock of *region* on the frame *rgb* whose page's content box is *box* (x0, y0, x1, y1 in the
    frame): the hole the program's erase takes (`own_erase.lettering_hole`) as its outer outlines, simplified within
    `MASK_TOL` of the page's height, in the file's units, and the writer's registration of it on its own page
    (`register.self_register`: its bias as lengths of the page's height, its scale, whether it was sure, the page's
    height). None where the hole is empty or lies off the page. *page_grey*: the page's grey (`grey` of the content
    box), where the caller has it."""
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
    x0, y0, x1, y1 = found
    crop = hole[y0:y1, x0:x1].astype(np.uint8)
    contours, _h = cv2.findContours(crop, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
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
    if not shapes:
        return None
    total = sum(len(s) for s in shapes)
    if len(shapes) > line_layers.MAX_SHAPES or total > line_layers.MAX_MASK_POINTS:
        return None
    record: dict[str, Any] = {"mask": shapes}
    page_l = page_grey if page_grey is not None else grey(rgb[by0:by1, bx0:bx1])
    cx0, cy0 = max(bx0, x0 - LOCK_MARGIN), max(by0, y0 - LOCK_MARGIN)
    cx1, cy1 = min(bx1, x1 + LOCK_MARGIN), min(by1, y1 + LOCK_MARGIN)
    tmpl = placed_mask(shapes, (bx0, by0, bx1, by1), (cx0, cy0, cx1, cy1))
    own = register.self_register(page_l, tmpl, (cx0 - bx0, cy0 - by0), False, ph)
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


__all__ = ["MASK_TOL", "grey", "lock_in_px", "mask_record", "placed_mask", "placement"]
