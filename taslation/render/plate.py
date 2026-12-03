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
# On a page in colour (`TextRegion.beside`: lettering on the art kept as drawn, `Pipeline._colour_kept`) a plate goes
# on free ground next to its box (`place_beside`): below or above a block set across, beside a column, as far round
# the box as `PLATE_REACH` of its longer side and within its page (`plate_reach`), `PLATE_GAP` of its size off the
# box, on ground nearer its own box than any other region's and over no other region's box (`own_ground`, checked
# every `PLATE_STEP` of its size; a block set across owns the ground beside its lines, `ground_box`, `PLATE_REACH` of
# its width out: two plates so placed never meet, whatever order they are set in), from its largest
# size down to the floor; a plate beside a box is at least `PLATE_NARROW_EMS` of its size wide. Where none fits, it
# goes inside the box at its foot or top, whichever covers less of the lettering, as before.
PLATE_REACH = 1.0
PLATE_GAP = 0.3
PLATE_STEP = 0.5
PLATE_NARROW_EMS = 5.0
PLATE_COLUMN = 1.2  # a box this many times as tall as wide or more holds a column: its plate goes beside it first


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


def plate_reach(region: TextRegion, width: int, height: int) -> Box:
    """How far a plate of *region* on a page in colour may go (in the coordinates of an image *width* x *height*):
    its box grown by `PLATE_REACH` of its longer side, within its page (`TextRegion.beside`: a model's box grown past
    the page's edge does not take its plate into the viewer's margin) and the image."""
    x0, y0, x1, y1 = region.bbox
    g = int(math.ceil(PLATE_REACH * max(x1 - x0, y1 - y0)))
    px0, py0, px1, py1 = region.beside[0] if region.beside is not None else (0, 0, width, height)
    return max(0, px0, x0 - g), max(0, py0, y0 - g), min(width, px1, x1 + g), min(height, py1, y1 + g)


def plate_frame(region: TextRegion, width: int, height: int, size: int, line_spacing: float = 1.12) -> Box:
    """The most of an image *width* x *height* a plate at *size* may take for *region* (in the image's coordinates):
    its box widened to `PLATE_WIDE_EMS` of *size* where narrower, and `PLATE_PAST_LINES` lines past its top and foot,
    within its box grown by its own width and height and within the image; on a page in colour (`TextRegion.beside`)
    `plate_reach`."""
    if region.beside is not None:
        return plate_reach(region, width, height)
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
    if region.beside is not None:
        return place_beside(image, region, text, lettering, floor, top, line_spacing, script, language, boxes or [])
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


def _distance(xs: np.ndarray, ys: np.ndarray, box: Box) -> np.ndarray:
    x0, y0, x1, y1 = box
    return np.hypot(np.maximum(np.maximum(x0 - xs, 0), xs - x1), np.maximum(np.maximum(y0 - ys, 0), ys - y1))


def ground_box(box: Box) -> Box:
    """The box a region's ground is measured from (`own_ground`): for a block set across, its box widened by
    `PLATE_REACH` of its width on both sides - the ground beside its lines is theirs, so that each entry of a list
    has the ground on its own lines however much wider the entries above and below it are (measured from their boxes
    alone, the ground right of a narrow entry belongs to a wider neighbour's a little way out); for a column
    (`PLATE_COLUMN`), its box."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if h >= PLATE_COLUMN * w:
        return box
    g = int(math.ceil(PLATE_REACH * w))
    return x0 - g, y0, x1 + g, y1


def own_ground(rect: Box, own: Box, others: tuple[Box, ...] | list[Box], step: int) -> bool:
    """Whether *rect* lies on the ground of the box *own* among *others*: every point of it (on a grid every *step*
    px, its edges included) at least as near *own* as each of *others*, both measured from their `ground_box`, and in
    none of *others*. Each point's owner is one function of the page's boxes alone, so two rectangles that each lie on
    their own box's ground never meet, whatever order they are placed in."""
    x0, y0, x1, y1 = rect
    step = max(1, int(step))
    xs = np.unique(np.r_[np.arange(x0, x1, step), x1]).astype(np.float64)
    ys = np.unique(np.r_[np.arange(y0, y1, step), y1]).astype(np.float64)
    px, py = np.meshgrid(xs, ys)
    mine = _distance(px, py, ground_box(own))
    for box in others:
        if bool((_distance(px, py, box) <= 0).any()) or bool((_distance(px, py, ground_box(box)) < mine).any()):
            return False
    return True


def place_beside(image: Image.Image, region: TextRegion, text: str, lettering: str | Lettering | None, floor: int,
                 top: int, line_spacing: float, script: str, language: str, boxes: list[Box]) -> Plate:
    """`place_plate` on a page in colour (the module's constants above `PLATE_REACH`): past the box on free ground of
    its own (`own_ground`) - for a block set across below it, else above it (centred on it, else flush with its left
    or its right edge), else beside it (right, else left; on its middle, as wide as the block); for a column
    (`PLATE_COLUMN`) beside it (the side with more room first; from its top, else on its middle, else at its foot),
    else below, else above -, at the largest size from *top* down to *floor* that one of these takes; with none, inside
    the box at its foot or top, whichever covers less of the lettering, at the largest size its `PLATE_TALL_SHARE`
    holds (at *floor* where none: the plate then over more of it)."""
    from .typeset import fit_text  # (typeset imports this module's frame name)

    width, height = image.size
    page, others = region.beside if region.beside is not None else ((0, 0, width, height), ())
    fx0, fy0, fx1, fy1 = plate_frame(region, width, height, top, line_spacing)
    x0, y0, x1, y1 = own = region.bbox
    w, h = x1 - x0, y1 - y0
    column = h >= PLATE_COLUMN * w
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0

    def laid(size: int, room: int) -> tuple[Any, list[str], int, int, int]:
        """The text at *size* wrapped to *room* px of plate: its font, lines, plate width and height, margin."""
        pad = plate_pad(size)
        font, lines, _size = fit_text(text, lettering, max(4, room - 2 * pad), 10 ** 6, size, size, line_spacing,
                                      script=script, language=language)
        widest = max((font.width(ln) for ln in lines), default=0)
        tall = int(math.ceil(len(lines) * size * line_spacing))
        return font, lines, int(math.ceil(widest)) + 2 * pad, tall + 2 * pad, pad

    def across(size: int, below: bool) -> list[tuple[Box, Any, list[str], int]]:
        """Below or above the box: centred on it, else flush with its left or its right edge."""
        font, lines, pw, ph, pad = laid(size, min(fx1 - fx0, max(w, int(math.ceil(PLATE_WIDE_EMS * size)))))
        gap = max(2, int(round(PLATE_GAP * size)))
        py0 = y1 + gap if below else y0 - gap - ph
        starts = dict.fromkeys(int(round(min(max(left, fx0), fx1 - pw))) for left in (cx - pw / 2.0, x0, x1 - pw))
        return [((px0, py0, px0 + pw, py0 + ph), font, lines, pad) for px0 in starts]

    def beside(size: int, right: bool) -> list[tuple[Box, Any, list[str], int]]:
        """Right or left of the box: a column's from its top (where it is read from), a row's on its middle, else
        flush with its other edges."""
        gap = max(2, int(round(PLATE_GAP * size)))
        wide = int(math.ceil(PLATE_WIDE_EMS * size))  # (beside a line set across: as wide as it, on one line)
        room = min(fx1 - x1 - gap if right else x0 - gap - fx0, wide if column else max(w, wide))
        if room < PLATE_NARROW_EMS * size:
            return []
        font, lines, pw, ph, pad = laid(size, room)
        px0 = x1 + gap if right else x0 - gap - pw
        ways = (y0, cy - ph / 2.0, y1 - ph) if column else (cy - ph / 2.0, y0, y1 - ph)
        starts = dict.fromkeys(int(round(min(max(top_, fy0), fy1 - ph))) for top_ in ways)
        return [((px0, py0, px0 + pw, py0 + ph), font, lines, pad) for py0 in starts]

    sides = sorted((True, False), key=lambda right: -(fx1 - x1 if right else x0 - fx0)) if column else [True, False]
    tries = ([lambda s, r=r: beside(s, r) for r in sides] + [lambda s: across(s, True), lambda s: across(s, False)]
             if column else [lambda s: across(s, True), lambda s: across(s, False)]
             + [lambda s, r=r: beside(s, r) for r in sides])
    for size in range(top, floor - 1, -1):
        step = max(2, int(round(PLATE_STEP * size)))
        for tried in tries:
            for (px0, py0, px1, py1), font, lines, pad in tried(size):
                if (px0 >= fx0 and py0 >= fy0 and px1 <= fx1 and py1 <= fy1
                        and own_ground((px0, py0, px1, py1), own, others, step)):
                    return Plate((px0, py0, px1, py1), size, lines, size * line_spacing, pad, True, font, script)
    # no free ground round the box: inside it, at its foot or top (a list's entry: over its own last line)
    ink = lettering_mask(image, region, boxes, region.dark)
    total = int(ink.sum())
    inner = min(fx1 - fx0, max(w, int(math.ceil(PLATE_WIDE_EMS * top))))
    pad = plate_pad(top)
    room_h = max(int(PLATE_TALL_SHARE * h) - 2 * pad, 4)
    font, lines, size = fit_text(text, lettering, max(4, inner - 2 * pad), room_h, floor, top, line_spacing,
                                 script=script, language=language)
    pad = plate_pad(size)
    line_h = size * line_spacing
    widest = max((font.width(ln) for ln in lines), default=0)
    pw = min(fx1 - fx0, int(math.ceil(widest)) + 2 * pad)
    ph = int(math.ceil(len(lines) * line_h)) + 2 * pad
    px0 = int(round(min(max(cx - pw / 2.0, fx0), fx1 - pw)))
    ends = [max(fy0, min(y1 - ph, fy1 - ph)), max(fy0, y0)]  # (the foot first: under what it translates)
    step = max(2, int(round(PLATE_STEP * size)))
    free = [e for e in ends if own_ground((px0, e, px0 + pw, e + ph), own, others, step)] or ends
    py0 = int(min(free, key=lambda e: _covered(ink, (px0, e, px0 + pw, e + ph), total)))
    return Plate((px0, py0, px0 + pw, py0 + ph), size, lines, line_h, pad, False, font, script)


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


def colour_ink(part: np.ndarray, ground: np.ndarray, level: int) -> np.ndarray:
    """The pixels of *part* (RGB) a channel *level* or more off the colour *ground*: lettering in colour, whatever
    its grey (saturated blue glyphs on a dark ground are neither darker nor lighter than `ink_of` asks)."""
    off = np.abs(part[..., :3].astype(np.int16) - np.asarray(ground, np.int16)[None, None, :3])
    return off.max(axis=2) >= level


__all__ = ["GROUND_LIGHT", "PLATE_ALPHA", "PLATE_COVER_MOST", "PLATE_FRAME", "PLATE_PAST_LINES", "PLATE_SIZE",
           "PLATE_TALL_SHARE", "PLATE_WIDE_EMS", "Plate", "colour_ink", "draw_plate", "ground_colour", "ink_of",
           "lettering_mask", "own_ground", "place_beside", "place_plate", "plate_frame", "plate_pad", "plate_reach",
           "unchanged"]
