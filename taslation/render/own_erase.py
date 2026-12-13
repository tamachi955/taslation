"""The erase a person chose for one region (`annotations.RegionStyle.erase`): drawn lettering - a sound effect - taken
away as they asked, for its translation to be set in its place as a text object with its effects.

The automatic erase judges each region (a bubble's paper, lettering on the art, a tone, a flat ground, LaMa or not).
A person who re-letters a sound effect wants to say it instead, and to see it at once in the region editor:

* the hole (`lettering_hole`): the lettering as the inpainting model would take it (`artwork.art_mask`: its strokes
  with their white ring and anti-aliasing, followed past the box where a stroke goes on), else the ink in the region's
  own shape - what is darker than the dark threshold and some (lighter, in a dark region), a pixel or two round it -,
  else the whole of the region's shape (lettering too light for either: a pale colour);
* widened or narrowed (`grown`) by a share of the region's height (`RegionStyle.erase_grow`, the editor's "Wider" and
  "Narrower"): widened every way, narrowed from its edge inwards - its ring first - but never off the ink of the
  strokes themselves, which a narrower hole still takes;
* filled: in one flat colour (`paint_flat`, "fill": the person's colour, else the colour of the ground right round
  the hole, `round_colour`), or with the picture drawn again (`redraw`, "inpaint" where the inpainting model does not
  run here: `artwork.ArtEraser.fill_hole` runs it where it does): a sure grey screentone drawn again from one
  period's tile of it (`tone.fill`: its lattice and tile fitted on the ground round the hole, judged on pixels the
  fit did not see), a ground that repeats itself painted from its repeats (`artwork.fill_tone`), a flat or smoothly
  shaded ground with that ground (`artwork.plain_ground`, `fill_ground`), a tone too fine to copy with its shade and grain (`artwork.fill_fine`), else OpenCV's inpainting
  (Telea's, `artwork.telea`), which fills any hole from round it in milliseconds and smears a drawing across a large
  one.

Every measure is the region's or the page's (`pagescale`); nothing here is kept, and the same page and settings give
the same pixels."""

from __future__ import annotations

import cv2
import numpy as np

from ..regions import TextRegion
from . import artwork, pagescale, tone

INK_MARGIN = 40  # grey levels past the dark threshold a pixel of a region's shape is still its lettering's ink
INK_GROW = 5  # px (an ellipse): the ink's anti-aliasing taken with it
BAND = 9  # px (a disc, at the page's scale): the ground right round the hole its colour is taken from
WHITE = (255, 255, 255)


def _shape_mask(region: TextRegion, shape: tuple[int, ...]) -> np.ndarray:
    """The region's own shape (its mask in its box) as a bool mask of a page of *shape*."""
    h, w = shape[:2]
    out = np.zeros((h, w), bool)
    x0, y0, x1, y1 = max(0, region.x0), max(0, region.y0), min(w, region.x1), min(h, region.y1)
    if x1 <= x0 or y1 <= y0:
        return out
    mask = np.asarray(region.mask)
    if mask.shape[:2] != (region.y1 - region.y0, region.x1 - region.x0):
        mask = cv2.resize(mask.astype(np.uint8), (region.x1 - region.x0, region.y1 - region.y0),
                          interpolation=cv2.INTER_NEAREST)
    out[y0:y1, x0:x1] = mask[y0 - region.y0:y1 - region.y0, x0 - region.x0:x1 - region.x0] > 0
    return out


def ink(image: np.ndarray, region: TextRegion, dark: bool, dark_threshold: int, margin: int = INK_MARGIN
        ) -> np.ndarray:
    """The ink of the lettering in the region's own shape (bool, the page): darker than *dark_threshold* and *margin*
    (lighter than their negative in a dark region, *dark*)."""
    inside = _shape_mask(region, image.shape)
    h, w = image.shape[:2]
    x0, y0, x1, y1 = max(0, region.x0), max(0, region.y0), min(w, region.x1), min(h, region.y1)
    out = np.zeros(inside.shape, bool)
    if x1 <= x0 or y1 <= y0:
        return out
    gray = cv2.cvtColor(np.ascontiguousarray(image[y0:y1, x0:x1, :3]), cv2.COLOR_RGB2GRAY)
    found = gray > 255 - dark_threshold - margin if dark else gray < dark_threshold + margin
    out[y0:y1, x0:x1] = found & inside[y0:y1, x0:x1]
    return out


def lettering_hole(image: np.ndarray, region: TextRegion, dark: bool = False, dark_threshold: int = 140
                   ) -> np.ndarray:
    """What a person's erase of *region* takes away (bool, the page): its lettering as the inpainting model takes it
    (`artwork.art_mask` of the region as judged, the region's own too where they differ), else its ink in its shape
    with its anti-aliasing (`ink`, `INK_GROW`), else its whole shape."""
    judged = artwork.as_judged(region)
    full = artwork.art_mask(image, judged)
    if full is not None:
        if judged is not region:
            wider = artwork.art_mask(image, region)
            if wider is not None:
                full = full | wider
        return full
    found = ink(image, region, dark, dark_threshold)
    if found.any():
        grow = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (INK_GROW, INK_GROW))
        return (cv2.dilate(found.astype(np.uint8), grow) > 0) & _shape_mask(region, image.shape)
    return _shape_mask(region, image.shape)


def _bounds(mask: np.ndarray, pad: int) -> tuple[int, int, int, int] | None:
    ys, xs = np.nonzero(mask)
    if not xs.size:
        return None
    h, w = mask.shape
    return (max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad), min(w, int(xs.max()) + 1 + pad),
            min(h, int(ys.max()) + 1 + pad))


def grown(image: np.ndarray, hole: np.ndarray, region: TextRegion, grow: float, dark: bool = False,
          dark_threshold: int = 140) -> np.ndarray:
    """*hole* widened (*grow* > 0) or narrowed (< 0) by *grow* of the region's height (px, rounded): widened every way
    by an ellipse of that radius; narrowed from its edge inwards by it, the ink of the strokes in it (`ink` with no
    margin, a pixel round it) kept in all the same. *hole* itself where that is no pixel."""
    d = int(round(abs(float(grow)) * max(0, region.height)))
    if d <= 0 or not hole.any():
        return hole
    box = _bounds(hole, d + 1)
    assert box is not None
    x0, y0, x1, y1 = box
    part = hole[y0:y1, x0:x1].astype(np.uint8)
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * d + 1, 2 * d + 1))
    out = np.zeros(hole.shape, bool)
    if grow > 0:
        out[y0:y1, x0:x1] = cv2.dilate(part, disc) > 0
        return out
    strokes = ink(image, region, dark, dark_threshold, margin=0)[y0:y1, x0:x1]
    strokes = cv2.dilate(strokes.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    out[y0:y1, x0:x1] = (cv2.erode(part, disc, borderValue=0) > 0) | (strokes & (part > 0))
    return out


def round_colour(image: np.ndarray, hole: np.ndarray, scale: float = 1.0) -> tuple[int, int, int]:
    """The colour of the ground right round *hole* (bool, the page): the median of a band `BAND` px wide at the page's
    *scale* (each channel's); white where there is no band (no hole, or a hole as large as the page)."""
    r = max(1, pagescale.px(BAND, scale))
    box = _bounds(hole, r + 1)
    if box is None:
        return WHITE
    x0, y0, x1, y1 = box
    part = hole[y0:y1, x0:x1]
    band = (cv2.dilate(part.astype(np.uint8), pagescale.disc(2 * r + 1, 1.0)) > 0) & ~part
    if not band.any():
        return WHITE
    pixels = image[y0:y1, x0:x1, :3][band]
    return tuple(int(v) for v in np.median(pixels, axis=0))  # type: ignore[return-value]


def paint_flat(image: np.ndarray, hole: np.ndarray, colour: tuple[int, int, int]) -> None:
    """*hole* (bool, the page) painted in place in the one *colour*."""
    image[hole, :3] = np.asarray(colour, np.uint8)


def redraw(image: np.ndarray, hole: np.ndarray, scale: float = 1.0) -> str:
    """*hole* (bool, the page) filled in place with the picture drawn again from round it, with no model: a sure grey
    screentone from one period's tile of it ("tile", `tone.fill`), a ground that repeats itself from its repeats
    ("tone", `artwork.fill_tone`), a flat or smoothly shaded ground with that ground
    ("ground", `plain_ground`, `fill_ground`), a tone too fine to copy with its shade and grain ("fine",
    `fill_fine`), else OpenCV's inpainting ("telea", `artwork.telea`); which one did it ("" for no hole)."""
    if not hole.any():
        return ""
    if tone.fill(image, hole, scale):
        return "tile"
    if artwork.fill_tone(image, hole, scale):
        return "tone"
    if artwork.plain_ground(image, hole, scale=scale) and artwork.fill_ground(image, hole, scale=scale):
        return "ground"
    if artwork.fill_fine(image, hole, scale):
        return "fine"
    box = _bounds(hole, 0)
    assert box is not None
    x0, y0, x1, y1 = box
    m = 4 * artwork.TELEA_RADIUS
    h, w = hole.shape
    x0, y0, x1, y1 = max(0, x0 - m), max(0, y0 - m), min(w, x1 + m), min(h, y1 + m)
    part, sub = image[y0:y1, x0:x1], hole[y0:y1, x0:x1]
    part[sub] = artwork.telea(part, sub)[sub]
    return "telea"
