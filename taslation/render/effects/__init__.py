"""Lettering effects: drawn lettering (a sound effect) re-lettered as the drawing had it, not as a caption.

A translator frames drawn lettering, the program erases it, and the new word is set as a text object with the effects
lettering artists give it: the letters' paint (one colour, a gradient, a screen of dots, lines or hatching), up to
three outlines, a shadow (an offset copy, with depth or without), the letters leant, made wider or narrower and grown
along the line, each letter moved and turned, the word bent (arc, wave, bulge), and three treatments of the letters'
strokes that work on any script (a dry brush, a tremble, cracks). This package draws them; the settings (`Effects`,
`settings`) are plain data a region's style and a file of translations carry.

What it takes is the laid-out text of one region as the typesetter would draw it (`Run`: a line or a stacked cell, its
font and its place) and the lettering's size (em, pixels); what it gives is one picture of the region's lettering
(`apply`: RGBA and where it lies, with the box of its ink, which may reach past the region's box), laid on a page by
`draw_lines` - the typesetter's hook, `typeset.letter_text`'s *effects* - or traced into polygons for a vector export
(`outline_polygons`).

The order of the stages is fixed, each left out where the settings ask nothing of it:

1. shape: the runs drawn as coverage at a working resolution of at least `compose.SS_EM` pixels to the em (up to 4
   times the output's), with the typesetter's own fonts (`glyphs`);
2. per-letter: each letter drawn alone and moved, turned, scaled - its own adjustment, the size ramp -, and every
   piece leant and made wider or narrower (`glyphs`);
3. warp: the whole picture bent - arc, wave, bulge (`warp`);
4. treatments, in their order (`filters`);
5. paint (`paint`);
6. strokes (`compose`);
7. shadow behind it all (`compose`), and the picture brought to the output's resolution.

Every length is in em or in shares of the region's box, every noise in em space, so the same settings look the same
at any page size - down to the size where a part of them would be less than a pixel or would close the letters'
counters: there they are drawn in a lighter form of the same look (`sizing.at_size`: a thin edge kept a pixel wide,
a screen drawn as its grey, light letters that would vanish into their ground drawn in the dark of their edge). Every
random choice comes from the seed through an integer hash (`noise`): the same settings and seed give the same picture
on one machine and build of the libraries, and the same choices everywhere (OpenCV's vector code may round a pixel a
level apart on another processor). Every layer is one colour, a gradient or a screen with hard edges, so that the
polygons (`outline_polygons`) carry the whole look. `Effects()` - no effect - is never drawn here: the
typesetter draws the lettering as it always has, pixel for pixel.
"""

from __future__ import annotations

from .compose import Picture, apply, draw_lines, lay  # noqa: F401
from .glyphs import Run  # noqa: F401
from .presets import PRESETS  # noqa: F401
from .settings import (FILTERS, JOINS, MAX_FILTERS, MAX_LETTERS, MAX_STOPS, MAX_STROKES, PAINTS, RANGES,  # noqa: F401
                       SCHEMA, Effects, Filter, Letter, Paint, Shadow, Stop, Stroke, Warp, colour_code)
from .vector import Outlines, Shape, outline_polygons  # noqa: F401
