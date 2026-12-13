"""The paint stage: the colour of the fill at every point of the canvas - one colour, a linear gradient, a screentone
of dots or lines (a hatch: lines both ways) - and how much of it covers (a tone's or the lines' share, where nothing
lies between them).

The gradient runs over the lettering's box along its direction: its first stop where the box starts, its last where it
ends, the colours between interpolated in sRGB as Pillow and the browsers blend. A tone's dots sit on a lattice
*pitch* em apart, turned by the angle and anchored in em space (the lettering at twice the size has its dots twice as
large and as far apart, at the same places), each a disc of the area *density* of its cell asks; lines are *density*
of their pitch wide. Their edges are anti-aliased to a working pixel analytically, not drawn and blurred. A screen is
also described as what it is (`pattern`: a dot or a line repeated on its lattice), which an SVG pattern draws as this
stage does (`vector`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .canvas import Canvas
from .settings import Paint, colour_rgb

Colour = tuple[int, int, int]


def ink_of(paint: Paint, ink: Colour) -> Colour:
    """The paint's one colour: its own, else the region's text colour *ink* (a gradient's first stop for a
    gradient)."""
    if paint.kind == "gradient" and len(paint.stops) >= 2:
        return colour_rgb(paint.stops[0].colour) or ink
    return colour_rgb(paint.colour) or ink


@dataclass(frozen=True)
class Pattern:
    """A screen as it is drawn: dots (*kind* "tone") or lines ("lines"; "hatch": both ways), on a lattice *pitch* em
    apart turned by *angle* (degrees counter-clockwise; lines run along it) with a dot's middle - a line's - at the em
    space's origin (`canvas.Canvas.anchor`), each dot a disc of *radius* em, each line *width* em wide; in *ink* on
    *ground* (None: nothing between them)."""

    kind: str
    angle: float
    pitch: float
    radius: float
    width: float
    ink: Colour
    ground: Colour | None


def pattern(paint: Paint, ink: Colour) -> Pattern | None:
    """The screen *paint* fills with (`Pattern`), None for one colour or a gradient; *ink* the region's text colour,
    where the paint names none."""
    if paint.kind not in ("tone", "lines", "hatch"):
        return None
    return Pattern(paint.kind, paint.angle, paint.pitch, paint.pitch * math.sqrt(paint.density / math.pi),
                   paint.density * paint.pitch, colour_rgb(paint.colour) or ink, colour_rgb(paint.ground))


def _lines(c: Canvas, angle: float, pitch: float, density: float) -> np.ndarray:
    """Coverage of lines running along *angle*, *pitch* em apart, *density* of that wide."""
    u, v = c.uv()
    r = math.radians(angle)
    q = (u * math.sin(r) + v * math.cos(r)) / pitch  # (across the lines, in pitches)
    off = np.abs(q - np.round(q)) * pitch  # em to the nearest line's middle
    return np.clip((density * pitch / 2.0 - off) * c.px + 0.5, 0.0, 1.0).astype(np.float32)


def _dots(c: Canvas, angle: float, pitch: float, density: float) -> np.ndarray:
    """Coverage of a screen of round dots *pitch* em apart, the screen turned by *angle*, each covering *density* of
    its cell."""
    u, v = c.uv()
    r = math.radians(angle)
    p = (u * math.cos(r) - v * math.sin(r)) / pitch
    q = (u * math.sin(r) + v * math.cos(r)) / pitch
    d = np.hypot(p - np.round(p), q - np.round(q)) * pitch  # em to the nearest dot's middle
    radius = pitch * math.sqrt(density / math.pi)
    return np.clip((radius - d) * c.px + 0.5, 0.0, 1.0).astype(np.float32)


def field(paint: Paint, ink: Colour, c: Canvas,
          box: tuple[float, float, float, float]) -> tuple[np.ndarray, np.ndarray | float]:
    """The paint on canvas *c*: (its colour, 0..1 - an RGB triple, or one for each pixel -, its coverage - a number,
    or one for each pixel). *box* is the lettering's box (working coordinates) a gradient runs over; *ink* the
    region's text colour, where the paint names none."""
    own = np.array(colour_rgb(paint.colour) or ink, np.float32) / 255.0
    ground = colour_rgb(paint.ground)
    if paint.kind == "gradient" and len(paint.stops) >= 2:
        x, y = c.xy()
        r = math.radians(paint.angle)
        dx, dy = math.cos(r), -math.sin(r)
        x0, y0, x1, y1 = box
        ends = [x0 * dx + y0 * dy, x1 * dx + y0 * dy, x0 * dx + y1 * dy, x1 * dx + y1 * dy]
        lo, hi = min(ends), max(ends)
        t = np.clip((x * dx + y * dy - lo) / max(1e-6, hi - lo), 0.0, 1.0)
        at = [s.at for s in paint.stops]
        rgb = np.stack([np.interp(t, at, [(colour_rgb(s.colour) or ink)[k] / 255.0 for s in paint.stops])
                        for k in range(3)], axis=-1).astype(np.float32)
        return rgb, paint.opacity
    if paint.kind in ("tone", "lines", "hatch"):
        if paint.kind == "tone":
            cover = _dots(c, paint.angle, paint.pitch, paint.density)
        else:
            cover = _lines(c, paint.angle, paint.pitch, paint.density)
            if paint.kind == "hatch":
                cover = np.maximum(cover, _lines(c, paint.angle + 90.0, paint.pitch, paint.density))
        if ground is None:
            return own, cover * paint.opacity
        back = np.array(ground, np.float32) / 255.0
        rgb = back[None, None, :] + (own - back)[None, None, :] * cover[..., None]
        return rgb.astype(np.float32), paint.opacity
    return own, paint.opacity
