"""What drawn lettering's effects add to a line, for the typesetter's fit: one measure, the drawing's own.

The typesetter fits a text to its bubble by the widths of its words and spaces and the height of its lines' ink
(`typeset`); drawn with effects, a line is wider and its ink reaches further. A `Look` (the effects, the text colour
and whether the lettering stands on a drawing) rides on the lettering the fit measures with (`lettering.Lettering`'s
*effects*), and the fit asks it, at each size it tries:

* `room`: how much wider each space between two words is drawn - `compose.word_room` at that size, the very room
  `compose.render` gives the spaces (`glyphs.source`);
* `scale`: the size ramp's scale of a letter at a place in the text (`glyphs.ramp_scale`, as `glyphs` draws it): a
  word measured at its place, its spaces with it;
* `reach`: how far past the letters' ink the drawing reaches on any side - the rings (a mitred one's corners as a
  square's), a shadow's, an extrude's or the shake's ghosts' offset, each letter's own move, turn and scale and the
  seed's jitter, a rough edge, the thick and thin of "contrast" -, kept off the bubble's outline besides the margin
  plain lettering keeps;
* `rise`: how much further above and below its line the ramp's largest letters and the baseline wave reach.

The speed tails, the splash's drops and a glow are not measured: the tails and drops give way to the letters (they are
drawn only inside the bubble the lettering was fitted to, `filters`), a glow is a soft light round them. What the
measure cannot know beforehand - the warp's bend of the whole block, a path's curve - the typesetter checks on the
drawing itself (`typeset.effects_overflow`) and sets the text smaller where it would leave the room.
"""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass

from . import compose, glyphs, sizing
from .settings import Effects

Colour = tuple[int, int, int]
LETTER_HALF = 0.35  # em: about half a letter's width and height, the arm a letter turns or grows by


@dataclass(frozen=True)
class Look:
    """The effects a lettering is drawn with as its fit measures them: *effects*, the text *colour*, and *rim* the
    colour of the outline it would have on a drawing (None: it stands on its bubble's plain ground)."""

    effects: Effects
    colour: Colour = (0, 0, 0)
    rim: Colour | None = None

    def sized(self, size: float) -> Effects:
        """The effects as drawn at *size* (`sizing.at_size`)."""
        return _sized(self, float(size))

    def room(self, size: float) -> float:
        """Pixels each space between two words is drawn wider at *size* (`compose.word_room`)."""
        return _room(self, float(size))

    def scale(self, t: float) -> float:
        """The size ramp's scale at the share *t* (0 first letter .. 1 last) of the text's letters."""
        return glyphs.ramp_scale(self.effects.ramp, t)

    @property
    def largest(self) -> float:
        """The size ramp's largest scale (a line measured where its place is not known)."""
        return max(self.scale(0.0), self.scale(1.0))

    def reach(self, size: float) -> float:
        """Pixels the drawing reaches past the letters' ink on any side at *size* (see the module)."""
        return _reach(self, float(size))

    def rise(self, size: float, height: float) -> float:
        """Pixels the letters reach further above and below their line at *size* (*height*: the line's ink, pixels):
        the ramp's largest letters grown about their middle, and the baseline wave."""
        grow = max(0.0, self.largest - 1.0) * height / 2.0
        return grow + abs(self.effects.baseline) * float(size)

    def width(self, plain: float, spaces: int, size: float) -> float:
        """A line's width as drawn at *size* where its place in the text is not known: its plain width (*plain*) with
        its *spaces* widened, at the ramp's largest scale."""
        return (plain + spaces * self.room(size)) * self.largest


@functools.lru_cache(maxsize=1024)
def _sized(look: Look, size: float) -> Effects:
    return sizing.at_size(look.effects.checked(), size, look.colour, look.rim)


@functools.lru_cache(maxsize=1024)
def _room(look: Look, size: float) -> float:
    contour = None if look.rim is None else (look.rim, 1)
    return compose.word_room(_sized(look, size), look.colour, contour) * size


@functools.lru_cache(maxsize=1024)
def _reach(look: Look, size: float) -> float:
    e = _sized(look, size)
    rings = sum(s.width for s in e.strokes)
    if any(s.join == "miter" for s in e.strokes):
        rings *= math.sqrt(2.0)  # (a square corner's miter; sharper ones are the drawing's check's)
    behind = 0.0  # (a shadow and an extrude fall from the rings, `compose.word_room`)
    if e.shadow is not None and e.shadow.opacity > 0:
        behind = max(behind, max(abs(e.shadow.dx), abs(e.shadow.dy)) + e.shadow.blur)
    if e.extrude is not None and e.extrude.opacity > 0:
        behind = max(behind, e.extrude.depth)
    edge = rings + behind
    grown = 0.0
    for f in e.filters:
        if f.kind == "shake" and f.strength > 0:  # (its ghosts are the letters' own outlines moved: past them, or
            # the rings where those reach further)
            edge = max(edge, 0.04 + 0.16 * f.strength + max(0.01, f.scale / 3.0) / 2.0)
        elif f.kind == "rough":
            grown += f.strength * f.scale * 0.7
        elif f.kind == "contrast":
            grown += f.strength * 0.09 * 1.35
    moved = 0.0  # a letter moved, turned (its box's corner: `LETTER_HALF` em off its middle) or scaled
    j = e.jitter
    if j.active:
        moved = j.shift + LETTER_HALF * (math.sin(math.radians(min(90.0, abs(j.rotate)))) + j.scale)
    for a in e.letters:
        mine = (max(abs(a.dx), abs(a.dy)) + LETTER_HALF * (math.sin(math.radians(min(90.0, abs(a.rotate))))
                                                           + max(0.0, max(a.sx, a.sy) - 1.0)))
        moved = max(moved, mine)
    return (edge + grown + moved) * size
