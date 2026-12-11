"""The effects as drawn at a size: what keeps small lettering readable.

The settings' lengths are in em, so that they look the same at any page size; but a ring, a shadow's offset, a
screen's pitch or a filter's detail that comes to less than about a pixel is no longer a line or a pattern - it is a
blur over the letters, and letters a few pixels high lose their counters to it. `at_size` gives the settings as they
are drawn at a lettering size of *em* output pixels (`compose.render` draws nothing else, so a page, an editor's
picture and a file's outlines all agree), each rule acting only where the size makes it needed:

* a screentone, lines or a hatch whose pitch is under `SCREEN_PX` is drawn as the one colour it shows from afar: its
  ink at the share of the area it covers (over its own ground where it has one);
* a treatment whose detail would come to a pixel or so is drawn coarser, never left out - a treatment chosen has to be
  seen at the sizes speech is lettered at: the tremble's noise no finer than `WOBBLE_PX` and its depth with it (no
  deeper than `SHAKE_EM` at full strength; it keeps the strokes and counters itself, `filters.tremble`), the dry
  brush's streaks no narrower than `STREAK_PX`, taking as many times less of the fill as they were made wider, the
  cracks starting no narrower than `CRACK_PX` (wider and longer, and fewer);
* the letters are set off from what is round them by their fill (where it stands out from the ground - taken as the
  opposite of the region's text colour, which the lettering chose for it - and no less than their edge does) or else
  by their *edge*, the innermost ring whose colour stands out from the fill's (`CONTRAST`). The edge is drawn at
  least `EDGE_PX` wide. Letters read by a thin edge (under `LABEL_EM`: thicker rims are a look of their own) whose
  counters (`COUNTER_EM` across) that edge would close at this size - or letters with no edge at all, white on a white
  ground - are drawn in their edge's colour instead (the text colour where there is none), the rings up to the edge
  left out, and a shadow then as dark (as light) as the letters, which would only thicken them, too;
* rings of the fill's own colour inside the edge, which only make the letters bolder, are left out where they would
  close the counters at this size but not at a large one; any other ring narrower than `FAINT_PX`, and a shadow that
  moves less than that, is left out.

At the sizes drawn lettering usually has (a large sound effect) nothing changes.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Sequence

from .filters import TREMBLE, crack_width
from .settings import Effects, Filter, Paint, Stroke, colour_rgb

Colour = tuple[int, int, int]

EDGE_PX = 1.0  # the edge that sets the letters off is drawn at least this wide (output pixels)
FAINT_PX = 0.6  # another ring or a shadow's offset under this (output pixels) is left out
SCREEN_PX = 2.5  # a screentone, lines or a hatch finer than this pitch (output pixels) is drawn as one colour
WOBBLE_PX = 3.0  # a tremble's detail (its scale) is drawn no finer than this (output pixels) ...
SHAKE_EM = 0.15  # ... its depth growing with it to no more than this at full strength (em)
STREAK_PX = 1.5  # a dry brush's streaks (its scale) are drawn no narrower than this (output pixels)
CRACK_PX = 1.2  # cracks start no narrower than this (output pixels)
COUNTER_EM = 0.2  # the counters kept open: an o, an a, a d of a lettering face (em across)
LABEL_EM = 0.08  # an edge this wide or wider is a rim by design (it may fill the counters at any size)
CONTRAST = 0.35  # the least difference of lightness (0 black .. 1 white) at which two colours tell apart


def lightness(rgb: Sequence[float]) -> float:
    """A colour's lightness, 0 (black) to 1 (white): its luma."""
    return (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0


def opposite(colour: Colour) -> Colour:
    """White round dark letters, black round light ones (`typeset.opposite_ink`)."""
    return (255, 255, 255) if lightness(colour) < 0.5 else (0, 0, 0)


def _code(rgb: Sequence[float]) -> str:
    return "#%02x%02x%02x" % tuple(int(round(min(255.0, max(0.0, v)))) for v in rgb)


def _mix(a: Sequence[float], b: Sequence[float], share: float) -> tuple[float, float, float]:
    """*share* of *a* over the rest of *b*."""
    return tuple(share * x + (1.0 - share) * y for x, y in zip(a, b))  # type: ignore[return-value]


def _screen(paint: Paint, colour: Colour, ground: Colour) -> Paint:
    """A screentone, lines or a hatch as the one colour it shows from afar."""
    ink = colour_rgb(paint.colour) or colour
    cover = 1.0 - (1.0 - paint.density) ** 2 if paint.kind == "hatch" else paint.density
    under = colour_rgb(paint.ground)
    if under is None:  # (nothing between the dots: the ink at the share it covers, over whatever lies under it)
        return Paint(colour=_code(ink), opacity=paint.opacity * cover)
    return Paint(colour=_code(_mix(ink, under, cover)), opacity=paint.opacity)


def _fill_colours(paint: Paint, colour: Colour) -> list[Colour]:
    if paint.kind == "gradient" and len(paint.stops) >= 2:
        return [colour_rgb(s.colour) or colour for s in paint.stops]
    return [colour_rgb(paint.colour) or colour]


def _filters(filters: Sequence[Filter], em: float) -> tuple[Filter, ...]:
    """The treatments at *em* output pixels: a detail finer than its floor drawn coarser (see the module)."""
    out = []
    for f in filters:
        if f.kind == "dry-brush":  # (streaks *scale* wide: k times wider, taking a k-th of the share of the fill)
            k = max(1.0, STREAK_PX / max(f.scale * em, 1e-9))
            f = replace(f, scale=f.scale * k, strength=f.strength / k)
        elif f.kind == "cracks":  # (their width and length go with the scale, their number against its square)
            width = crack_width(f) * em
            if 0 < width < CRACK_PX:
                f = replace(f, scale=f.scale * CRACK_PX / width)
        elif f.kind == "tremble":  # (its depth: strength * scale * TREMBLE em)
            deepest = f.strength * max(f.scale * TREMBLE, SHAKE_EM)
            f = replace(f, scale=max(f.scale, WOBBLE_PX / em))
            f = replace(f, strength=min(f.strength, deepest / (f.scale * TREMBLE)))
        if f.strength > 0:
            out.append(f)
    return tuple(out)


def at_size(effects: Effects, em: float, colour: Colour = (0, 0, 0), rim: Colour | None = None) -> Effects:
    """*effects* as drawn at a lettering size of *em* output pixels (see the module): *colour* is the region's text
    colour (the opposite of the ground it was chosen for), *rim* the colour of a stroke that names none (None: the
    opposite of *colour*)."""
    if effects.plain or not (isinstance(em, (int, float)) and math.isfinite(em) and em > 0):
        return effects
    colour = tuple(int(v) for v in colour)  # type: ignore[assignment]
    ground = opposite(colour)
    rim = tuple(rim) if rim is not None else opposite(colour)  # type: ignore[assignment]
    g = lightness(ground)
    paint = effects.paint
    if paint.kind in ("tone", "lines", "hatch") and paint.pitch * em < SCREEN_PX:
        paint = _screen(paint, colour, ground)
    filters = _filters(effects.filters, em)
    # the fill against the ground, and its edge: the innermost ring that stands out from it
    fills = [lightness(_mix(c, ground, paint.opacity)) for c in _fill_colours(paint, colour)]
    fill = sum(fills) / len(fills)
    rings = list(reversed(effects.strokes))  # (innermost first)

    def ring_rgb(s: Stroke) -> Colour:
        return colour_rgb(s.colour) or rim  # type: ignore[return-value]

    def edge_of(rings: list[Stroke], fill: float) -> int | None:
        for k, s in enumerate(rings):
            if s.opacity >= 0.5 and abs(lightness(ring_rgb(s)) - fill) >= CONTRAST:
                return k
        return None

    edge = edge_of(rings, fill)
    # the letters stand out by their fill where it differs from the ground, and by no less than their edge does
    # (a grey fill in a black edge reads as the edge)
    own = min(abs(v - g) for v in fills)
    by_edge = abs(lightness(ring_rgb(rings[edge])) - g) if edge is not None else 0.0
    stands_out = own >= CONTRAST and own > by_edge - CONTRAST
    drawn_in: Colour | None = None  # the letters' colour where they are drawn in their edge's (or the text's)
    if not stands_out:
        if edge is None:
            drawn_in = colour
        else:
            width = max(EDGE_PX, rings[edge].width * em)
            if rings[edge].width < LABEL_EM and COUNTER_EM * em < 2.0 * width + 1.0:
                drawn_in = ring_rgb(rings[edge])
                rings = rings[edge + 1:]
    if drawn_in is not None:
        paint = Paint(colour=_code(drawn_in))
        fill = lightness(drawn_in)
        edge = edge_of(rings, fill)
    kept: list[Stroke] = []
    bold = rings[:edge] if edge is not None else []  # (rings of the fill's colour inside the edge)
    bold_em = sum(s.width for s in bold)
    drop_bold = bool(bold) and COUNTER_EM * em - 2.0 * bold_em * em < 1.0 and 2.0 * bold_em < COUNTER_EM
    for k, s in enumerate(rings):
        px = s.width * em
        if edge is not None and k == edge:
            kept.append(s if px >= EDGE_PX else replace(s, width=EDGE_PX / em))
        elif edge is not None and k < edge:
            if not drop_bold and px >= FAINT_PX:
                kept.append(s)
        elif px >= FAINT_PX:
            kept.append(s)
    shadow = effects.shadow
    if shadow is not None and math.hypot(shadow.dx, shadow.dy) * em < FAINT_PX:
        shadow = None
    if drawn_in is not None and not any(abs(lightness(ring_rgb(s)) - fill) >= CONTRAST for s in kept):
        # a shadow as dark (as light) as the letters now are, with nothing between: it would only thicken them
        if shadow is not None and abs(lightness(colour_rgb(shadow.colour) or (0, 0, 0)) - fill) < CONTRAST:
            shadow = None
    return replace(effects, paint=paint, strokes=tuple(reversed(kept)), shadow=shadow, filters=filters)
