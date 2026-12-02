"""A translation set on a plate beside lettering that stays as drawn.

Where a region's original lettering is kept as the page draws it - display lettering on a picture in colour
(`TextRegion.kept`), lettering set on the page whose erase left most of it as it was (`TextRegion.plate`) - its
translation is never set over the original as the lettering of an
erased region is: over strokes left in place it reads as neither, and no outline makes a size under the readable one
legible. It goes on a plate instead: its lines upright, on a backing of their own that lets the drawing show through
(`PLATE_ALPHA`), dark where the ground under it is dark and light where it is light (`GROUND_LIGHT`), the lines in the
opposite ink, with a margin round them (`PLATE_PAD`), never under the readable size (*floor*) and at most about the
size dialogue is set at (*top*).

Where the plate goes (`place_plate`): inside the region's box at its top or its foot, whichever covers less of the
lettering (the reading's characters' boxes, else the dark ink of its lettering box; the foot where they cover alike:
the translation under what it translates). Where that still covers more than `PLATE_COVER_MOST` of the lettering (a
short word filling a small box), or the box is too low to hold the plate, it goes past the box's edge - below the box,
else above it - where its frame leaves room; with none, inside after all, at the least covering place. The frame
(`plate_frame`) is the region's box, widened to `PLATE_WIDE_EMS` of the size for a narrow column (centred on it), and
reaching `PLATE_PAST_LINES` lines past its top and foot; it never leaves the part of the page a region's lettering may
change (its box grown by its own width and height, `pipeline._around`), so a region lettered on its own changes what
it changes on its page."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw

from ..regions import Box, TextRegion
from .fonts import drawable, script_of
from .lettering import Lettering

PLATE_SIZE = 0.75  # of the book's usual glyph size: the plate's lettering at most (about the size dialogue is set at)
PLATE_PAD = 0.35  # of the plate's lettering size: the backing's margin round its lines ...
PLATE_PAD_PX = 3  # ... and at least this many px
PLATE_WIDE_EMS = 9.0  # a plate is at least this many of its size wide: a narrow column's goes past its sides
PLATE_TALL_SHARE = 0.5  # the most of the box's height a plate inside it may take; a taller one goes past its edge
PLATE_PAST_LINES = 4  # how far past the box's top and foot a plate may reach: so many lines of its size and margin
PLATE_COVER_MOST = 0.3  # a plate inside the box covers at most this share of the lettering, or goes past the box's edge
PLATE_ALPHA = 0.78  # the backing's opacity: the drawing shows through it a little, the lines read on it
PLATE_RADIUS = 0.3  # of the size: the backing's rounded corners
PLATE_DARK = (24, 24, 24)  # the backing on a dark ground (white lines on it) ...
PLATE_LIGHT = (250, 250, 250)  # ... and on a light one (black lines)
GROUND_LIGHT = 128.0  # the ground under the plate at least this light (its mean luminance): the light backing
INK_LEVEL = 140  # the original's ink where the reading gave no characters: darker than this (lighter on a dark kind)
PLATE_FRAME = "plate"  # `typeset.Lettered.frame` (`TextRegion.fitted`) of a translation set on a plate


@dataclass
class Plate:
    """Where a plate goes and what it holds: its box (in the image's coordinates), the size of its lettering, its lines,
    the line height and margin, and whether it lies past the box's edge."""

    box: Box
    size: int
    lines: list[str]
    line_h: float
    pad: int
    past: bool
    font: Any = None
    script: str = ""


def plate_pad(size: int) -> int:
    return max(PLATE_PAD_PX, int(round(PLATE_PAD * size)))


def plate_frame(region: TextRegion, width: int, height: int, size: int, line_spacing: float = 1.12) -> Box:
    """The most of an image *width* x *height* a plate at *size* may take for *region* (in the image's coordinates):
    its box widened to `PLATE_WIDE_EMS` of *size* where narrower, and `PLATE_PAST_LINES` lines past its top and foot,
    within its box grown by its own width and height and within the image."""
    x0, y0, x1, y1 = region.bbox
    w, h = x1 - x0, y1 - y0
    ax0, ay0, ax1, ay1 = max(0, x0 - w), max(0, y0 - h), min(width, x1 + w), min(height, y1 + h)
    wide = int(math.ceil(PLATE_WIDE_EMS * size))
    if w < wide:
        grow = (wide - w + 1) // 2
        x0, x1 = x0 - grow, x1 + grow
    reach = int(math.ceil(PLATE_PAST_LINES * size * line_spacing)) + 2 * plate_pad(size)
    return max(ax0, x0), max(ay0, y0 - reach), min(ax1, x1), min(ay1, y1 + reach)


def lettering_mask(image: Image.Image, region: TextRegion, boxes: list[Box], dark: bool) -> np.ndarray:
    """The original lettering of *region* (bool, the image): its reading's characters' boxes (*boxes*, the image's
    coordinates), else the ink (`INK_LEVEL`) of its lettering box."""
    w, h = image.size
    mask = np.zeros((h, w), bool)
    if boxes:
        for bx0, by0, bx1, by1 in boxes:
            mask[max(0, by0):max(0, by1), max(0, bx0):max(0, bx1)] = True
        return mask
    x0, y0, x1, y1 = region.letter_box or region.text_box
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    if x1 <= x0 or y1 <= y0:
        return mask
    gray = np.asarray(image.crop((x0, y0, x1, y1)).convert("L"))
    mask[y0:y1, x0:x1] = gray > 255 - INK_LEVEL if dark else gray < INK_LEVEL
    return mask


def _covered(ink: np.ndarray, box: Box, total: int) -> float:
    x0, y0, x1, y1 = box
    return float(ink[max(0, y0):max(0, y1), max(0, x0):max(0, x1)].sum()) / max(1, total)


def place_plate(image: Image.Image, region: TextRegion, text: str, lettering: str | Lettering | None, floor: int,
                top: int, line_spacing: float = 1.12, uppercase: bool = False, language: str = "",
                boxes: list[Box] | None = None) -> Plate | None:
    """Where *text*'s plate goes for *region* on *image* (the module's docstring), at the largest size from *top* down
    to *floor* whose lines fit the plate's room inside the box; at *floor* when none does (the plate then taller, past
    the box's edge). *boxes*: the reading's characters' boxes in the image's coordinates. None for no text."""
    from .typeset import fit_text  # (typeset imports this module's frame name)

    text = text.strip()
    if not text:
        return None
    floor = max(1, int(floor))
    top = max(floor, int(top))
    script = script_of(text, language)
    if uppercase and script == "lgc":
        path = lettering.path if isinstance(lettering, Lettering) else lettering
        text = drawable(path, text.upper())
    width, height = image.size
    x0, y0, x1, y1 = region.bbox
    frame = plate_frame(region, width, height, top, line_spacing)
    pad = plate_pad(top)
    inner_w = max(4, frame[2] - frame[0] - 2 * pad)
    room_h = max(int(PLATE_TALL_SHARE * (y1 - y0)) - 2 * pad, 0)
    font, lines, size = fit_text(text, lettering, inner_w, max(room_h, 4), floor, top, line_spacing, script=script,
                                 language=language)
    pad = plate_pad(size)
    line_h = size * line_spacing
    widest = max((font.width(ln) for ln in lines), default=0)
    pw = min(frame[2] - frame[0], int(math.ceil(widest)) + 2 * pad)
    ph = int(math.ceil(len(lines) * line_h)) + 2 * pad
    cx = (x0 + x1) / 2.0
    px0 = int(round(min(max(cx - pw / 2.0, frame[0]), frame[2] - pw)))
    ink = lettering_mask(image, region, boxes or [], region.dark)
    total = int(ink.sum())
    inside = [(y1 - ph, False), (y0, False)]  # the foot first: where both cover alike, under what it translates
    past = [(y1, True), (y0 - ph, True)]  # below the box, else above it
    fits_inside = ph <= max(PLATE_TALL_SHARE * (y1 - y0), 1)
    ranked = sorted(inside, key=lambda c: _covered(ink, (px0, c[0], px0 + pw, c[0] + ph), total))
    best = ranked[0]
    if not fits_inside or _covered(ink, (px0, best[0], px0 + pw, best[0] + ph), total) > PLATE_COVER_MOST:
        room = [c for c in past if c[0] >= frame[1] and c[0] + ph <= frame[3]]
        if room:
            best = room[0]
        elif not fits_inside:  # no room past the box either: the frame's end that covers the least
            ends = [(max(frame[1], min(y1 - ph, frame[3] - ph)), False), (max(frame[1], y0), False)]
            best = min(ends, key=lambda c: _covered(ink, (px0, c[0], px0 + pw, c[0] + ph), total))
    py0 = int(best[0])
    return Plate((px0, py0, px0 + pw, py0 + ph), size, lines, line_h, pad, best[1], font, script)


def draw_plate(image: Image.Image, plate: Plate) -> None:
    """Draw *plate* on *image*: the backing (`PLATE_ALPHA` of `PLATE_DARK` or `PLATE_LIGHT` by the ground under it,
    rounded `PLATE_RADIUS`), then its lines, each centred, in the opposite ink."""
    from .typeset import display_form

    w, h = image.size
    x0, y0, x1, y1 = plate.box
    cx0, cy0, cx1, cy1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    part = np.asarray(image.crop((cx0, cy0, cx1, cy1)).convert("RGB")).astype(np.float32)
    lum = float((part @ np.array([0.299, 0.587, 0.114], np.float32)).mean())
    light = lum >= GROUND_LIGHT
    backing = np.array(PLATE_LIGHT if light else PLATE_DARK, np.float32)
    ink = (0, 0, 0) if light else (255, 255, 255)
    shape = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(shape).rounded_rectangle((0, 0, x1 - x0 - 1, y1 - y0 - 1),
                                            radius=max(1, int(round(PLATE_RADIUS * plate.size))), fill=255)
    alpha = np.asarray(shape, np.float32)[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0, None] / 255.0 * PLATE_ALPHA
    blended = part * (1.0 - alpha) + backing * alpha
    image.paste(Image.fromarray(np.clip(np.round(blended), 0, 255).astype(np.uint8)), (cx0, cy0))
    font = plate.font
    for i, line in enumerate(plate.lines):
        shown = display_form(line, plate.script)
        lx = (x0 + x1) / 2.0 - font.width(shown) / 2.0
        font.draw(image, lx, y0 + plate.pad + i * plate.line_h, shown, ink, None)


def ground_colour(image: np.ndarray, region: TextRegion) -> tuple[int, int, int]:
    """The colour of the ground round *region*'s lettering box (the median of a ring a tenth of its short side wide
    round it): what a kept region's lettering is measured against, as an erase's paper colour is."""
    x0, y0, x1, y1 = region.letter_box or region.text_box
    h, w = image.shape[:2]
    ring = max(2, int(0.1 * min(x1 - x0, y1 - y0)))
    ox0, oy0, ox1, oy1 = max(0, x0 - ring), max(0, y0 - ring), min(w, x1 + ring), min(h, y1 + ring)
    if ox1 <= ox0 or oy1 <= oy0:
        return (255, 255, 255)
    part = image[oy0:oy1, ox0:ox1, :3]
    keep = np.ones(part.shape[:2], bool)
    keep[max(0, y0 - oy0):max(0, y1 - oy0), max(0, x0 - ox0):max(0, x1 - ox0)] = False
    px = part[keep] if keep.any() else part.reshape(-1, 3)
    med = np.median(px.reshape(-1, 3), axis=0)
    return (int(med[0]), int(med[1]), int(med[2]))


def unchanged(before: np.ndarray, after: np.ndarray, level: int = 8) -> np.ndarray:
    """The pixels an erase left as they were (bool): within *level* of their colour before it in every channel
    (*before*, *after*: the same part of the page)."""
    return np.abs(after[..., :3].astype(np.int16) - before[..., :3].astype(np.int16)).max(axis=2) <= level


def ink_of(part: np.ndarray, dark: bool, level: int = INK_LEVEL) -> np.ndarray:
    """The ink of lettering in *part* (RGB): darker than *level*, or lighter than its opposite for light lettering."""
    gray = cv2.cvtColor(np.ascontiguousarray(part[..., :3]), cv2.COLOR_RGB2GRAY)
    return gray > 255 - level if dark else gray < level


__all__ = ["GROUND_LIGHT", "PLATE_ALPHA", "PLATE_COVER_MOST", "PLATE_FRAME", "PLATE_PAST_LINES", "PLATE_SIZE",
           "PLATE_TALL_SHARE", "PLATE_WIDE_EMS", "Plate", "draw_plate", "ground_colour", "ink_of", "lettering_mask",
           "place_plate", "plate_frame", "plate_pad", "unchanged"]
