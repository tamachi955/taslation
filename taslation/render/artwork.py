"""Lettering set on the drawing: taken out by an inpainting model, the drawing under it made up.

Paint cannot do this: a bubble has paper to fill, lettering on hatching, tone or a face has none. A region whose ground,
in a ring round its box, is not one flat colour (`on_art`) goes here: `art_mask` finds its lettering, the dark pieces
ringed by white with their rings (`ring_comp`, on the negative too for light lettering), wherever the ring lies (past
the box too, `with_ring`) and a little more (`GROW`), and LaMa (`lama`) fills just that. Everything else stays with
`erase_region`, bubbles on their paper; so does a region whose box holds too little of such lettering to be sure. A
layout model's region that took the shape of a classical region is judged as that region was without the model, on its
lettering box (`as_judged`); only the hole the model fills takes in the model's text box too (`box_of`). The measures
in pixels are taken at the scale of the region's page (`pagescale`: a page shown smaller than the sample set's has
its ring, reach and bands shrunk with it).

A model "bubble" that the classical detectors could not close is judged here too: with its plain box as the mask (tier
3; or the paper closed round its lettering, the room it is set in, `closed_room`) unless it lies on paper closed all
round, with a white area (tier 2) when its ground is not flat; one that has paper between its strokes after all
(`on_paper`: an open or a thin outline) goes back to the paper fill. So does lettering on paper closed all round
(`closed_interior`: a bubble, whatever found it, a white area the layout model called text on the page), judged
on that paper alone, never on a ring that crosses the bubble's outline: round a tall narrow bubble's column the ring
always reached the outline, and the inpainting left grey ghosts of the glyphs on its paper. So does lettering whose
ground right round it is one flat colour or a smooth shading (`plain_ground`: a black or white panel, a gradient),
where the model only blotches what a fill paints as it was: its hole, ring and all, is painted with that ground
(`fill_ground`) first. So is the hole of outlined lettering on a flat ground, which is no art (`FLAT_RINGS`): the paper
fill took a thick white ring for paper and left it.

A rectangle the reader drew, or a region they resized or moved, is judged as a detected region is (`drawn_on_art`): on
the drawing - a gradient, a tone or hatching the paper fill took for paper too - its lettering comes here, and where the
model does not fill it in only its strokes go (`erase.erase_strokes`), never the whole rectangle in one colour; in a
bubble, reaching out of one, or on a flat box it is wiped on its paper as before.

What the model filled is pasted as it came, the hole alone (`paste`): no tone matching against the ring round the hole
and no feathered edge, since neither helped on `tools/erase_eval.py`'s grounds (docs/OFFLINE_VERIFICATION.md, "The
erase on the art", 2026-11-15).

Lettering on a ground that repeats itself (a screentone, a hatching) is painted from that pattern, not by the model
(`fill_tone`, its repeats measured by `tone_shifts` on the pattern with the shade taken out). Where the shade or the
contrast changes round the hole (a toned sky darker at the top, a tone fading into a white cloud) the pattern alone is
copied, onto the shade fitted in the hole (`_shade_and_pattern`); a tone finer than the copy can follow (`_too_fine`)
is the model's. A plain ground's fill puts the ground's own grain back (`_grain`: a faint tone taken for a plain one).

LaMa runs in torch, on the GPU when torch has one (about 0.6 s a screen) and on the CPU otherwise (about 4 s). Where
it runs at all is the setting `art_erase`, read by one rule (`runs_here`, and `available` for the weights too): "auto",
the default, only where torch has a CUDA GPU, so that a computer without one erases exactly as with "off" and never
loads the model; "lama" everywhere, on the CPU too; "off" nowhere. On the GPU unless the judgement at the start sent
it to the processor (`taslation.ocr.place`). It is loaded at the start with the other models (`ArtEraser.warm`);
`ArtEraser.release` gives its memory back and the next erase loads it again. A failure on the GPU moves the work to
the CPU for the rest of the session (a fallback, not the rule's choice), one on the CPU leaves the regions to
`erase_region`.

An erase the person asked for in the region editor (`asked_in_editor`: a rectangle of theirs - drawn, resized or
moved -, or the lettering's picture drawn again as they set it, "Redraw the picture") is made at the page's own
resolution wherever it is made: its part is never scaled down to the caps a page read along keeps (`LAMA_PART_PX`,
`LAMA_PART_CPU_PX`, `LATER_PART_PX`), only memory bounds it, and no page's budget refuses it (`ArtEraser._full`; the
notes at `LAMA_PART_PX`). Where the editor asks for it on a computer without a GPU, it is made at once rather than in
the pass after the page (`editing`, `ArtEraser._now`). On a computer with a GPU, where a page read along meets one
whose fill at its size would leave the GPU for the processor (`ArtEraser._leaves_gpu`), the page is shown with the fill
a page's own region gets and the fill at its size is made after it, in the same pass on the processor as without a GPU
(`ArtEraser.mends`), with a copy of the model of its own (`ArtEraser._mend_run`).

``erase_mode = "fill"`` only: "inpaint" and "classic" stay as they are, whole pages of them.
"""

from __future__ import annotations

import copy
import gc
import hashlib
import logging
import math
import re
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

import cv2
import numpy as np

from .. import analysis
from ..config import LAMA_MODEL
from ..detect.bubbles import fill_holes, sides_of
from ..messages import Cancelled
from ..regions import TextRegion
from ..threads import at_least_normal, lower_priority
from . import pagescale
from . import route as erase_route
from .erase import MANUAL_KINDS, erase_region, line_pixels, paper_colour, paper_surface, within_paper

LOG = logging.getLogger(__name__)

ART_ERASES = ("auto", "lama", "off")
ART_KINDS = ("text", "text-on-page", "text-dark", "text-on-dark")
FLAT_GROUND = 6.0  # grey levels: nine in ten pixels of a ring this close to its median are one flat colour
RING_OUT, RING_IN = 14, 2  # px: the ring round a region's box its ground is judged on
COLOUR_SPREAD = 24  # a pixel with a channel this far from another is colour (as the analysis log's facts) ...
COLOUR_SHARE = 0.35  # ... and a ring with this share of such pixels lies on a picture in colour (`on_colour_picture`)
# A page in colour (`colour_page`): the share of its pixels in colour, on a `COLOUR_GRID` x `COLOUR_GRID` grid of the
# page unit, as the analysis log's page facts count it (``colour``). On the owner's pages the log gave a colour cover
# 0.249, a colour contents spread 0.555, another colour page 0.215 and others 0.27-0.29, and the black-and-white pages
# 0.0 to 0.06 (a coloured viewer's edge, a bubble tinted with a hair of colour): the line lies between the two, about
# twice the black-and-white pages' most and half the colour pages' least.
COLOUR_PAGE = 0.12
COLOUR_GRID = 64
# A page whose paper is tinted (a cream scan, a viewer's sepia mode: every light pixel a channel 24 levels or more off
# another, and the page mostly paper) is no page in colour for that: its pixels are judged with the paper's tint taken
# out first (each channel scaled to make the paper's median grey), where the paper (`TINT_LIGHT` grey levels or more)
# is `TINT_PAPER` of the page or more and its tint at most `TINT_MOST` levels between channels (more: paper in colour)
TINT_LIGHT = 200
TINT_PAPER = 0.5
TINT_MOST = 60
PIECE = 80  # px: a dark piece longer than this, or than 1.15 times the box's short side, is not a glyph ...
WIDE_GLYPH = 1.15  # ... (big lettering: a glyph as wide as its column)
DARK, RINGED = 150, 200  # grey levels of a stroke, and of the white ring round it
RING_SHARE = 0.55  # the share of a piece's edge that is white when it is ringed
# A long dash in line with a glyph (`is_dash`) whose ring is not white in the 2 px round it is judged in the pixel right
# round it too: on a page shown small the dash's white ring is a pixel wide and the pixel past it is the ring's grey
# edge on the tone, half the 2 px (`ringed`); the dash was turned down and stood on the page among the translation.
THIN_RING = True
LIGHT_REACH, LIGHT = 6, 190  # px round a stroke in which the pixels at least this light are its white ring ...
FRINGE = 215  # ... and the grey level under which the pixel right round it is its anti-aliasing
GROW = 2  # px the hole is grown past all that: one that ends on the ring's anti-aliasing has LaMa draw it back
# A long dash of a line that the reading took into its lettering box (`TextRegion.dashes`, `Pipeline._take_dashes`) is
# lettering by the reading's word: it goes into the hole with its ring whatever `ringed` says of that ring
# (`_dashes_in`). On a page shown small its white ring is a pixel wide and half of the 2 px round the stroke that
# `ringed` looks at is the ring's grey edge: the stroke was turned down and stood on the page among the translation.
DASH_HOLE = True
# The hole LaMa fills for a bubble on the art leaves out the drawing's lines it took far from the glyphs the reading
# found (`_drawing_out`): a strand of hair drawn through a see-through bubble, which LaMa wiped, and the bubble's own
# outline its box took in, which LaMa drew again beside itself. Not for other kinds of lettering: there the lettering's
# ink joins the drawing where the reading has no box for it (a subtitle's kana joined to a dark sky, a ruby to a hand's
# outline, a colour page's glyph outlines to hair), and it was left on the page.
HOLE_LINES = True
LINES_KINDS = ("bubble",)  # the region kinds it is done for
GLYPH_MARGIN = 10  # px (at the page's scale) round each character box in which the hole stays as it is ...
GLYPH_MARGIN_SHARE = 0.25  # ... or this share of the boxes' median short side, where more
LINE_RING = LIGHT_REACH + GROW + 1  # px (at the page's scale) round such a line left out with it: its ring and growth
LINE_FILL = 0.35  # a dark piece filling more of its box than this, wider than a glyph each way, is a mass, no line
MIN_MASK = 0.03  # of the box: less lettering than this is not worth a model
REACH = 8  # px (or a tenth of the box's short side) past the box the lettering is followed
EDGE = 4  # px along a model bubble's box edge where a piece is its outline ...
ALONG = 0.6  # ... when this share of it lies there (a glyph near the edge only touches it)
OUTLINE_LEVEL = 215  # grey level under which a pixel is ink, a thin grey outline's too (`on_paper`)
GROUND_BAND = 9  # px (a disc): the ground right round the hole, on which a flat or shaded ground is told ...
GROUND_FIT = 8.0  # ... when nine in ten of its pixels lie this close (RGB) to a smooth surface fitted to it
GROUND_FILL = True  # the hole on such a ground is painted with that surface before the paper fill takes the rest
FLAT_RINGS = True  # so is lettering's on a flat ground (not `on_art`): the paper fill took a thick white ring for paper
# Light lettering on a dark ground (`DARK_ART_KINDS`) whose ring round its box passes for flat (`on_art`: a band of the
# drawing crossing it is under a tenth of so long a ring) while the ground right round its lettering is no plain
# ground (`plain_ground`: the drawing crosses it, under or beside the lettering) is lettering on the art: the model
# draws it again (as `on_art` regions are, within the page's budget), where the paper fill painted the lettering and
# the drawing through it over in one colour - a narrow column of white outlined glyphs with a band of the drawing
# under it, its character boxes mostly light, was painted a grey of their anti-aliasing (the owner's page, 2.9.0).
# A refusal of the page's budget leaves it to the paper fill (`erase.ground_beside`'s colour), as before it came here
DARK_CROSSED = True
DARK_ART_KINDS = ("text-dark", "text-on-dark")
EDGE_INK = 0.15  # ... and the ink reaching in from its box's edge at most this share: a thin outline, not the art
PAPER_SHARE = 0.3  # of an unclosed model bubble's lettering box: the ground between its strokes, when it is paper
PAPER_LEVELS, PAPER_EVEN = 12, 0.75  # grey levels: the paper a reader's rectangle is cut back to is a bubble's when
# three in four of its pixels (its lettering and a fringe of 3 px left out) lie this close to its median; a gradient,
# a tone, the light of a drawing do not (`drawn_on_art`) ...
CLOSED_REACH = 3.0  # of the lettering box's own size, each way: where the paper closed round it is looked for (a
#                     bubble and its tail; at once the box's size, a tail reaching past it left most bubbles open) ...
CLOSED_WIDE = 10.0  # ... and, where the paper runs out of that, this (two bubbles joined into one) ...
CLOSED_SHARE = 0.9  # ... which holds this share of the light pixels in the box ...
CLOSED_PAPER = 0.03  # ... and of the box's area at least this much paper clear of the ink (`closed_interior`; the
#                      white rings of outlined lettering closed on the made-up layouts' tones and gradients had none)
CLOSED_GREY = 0.05  # of a lettering box's ground (its pixels neither ink, `DARK`, nor within `GREY_NEAR` of it): grey
#                     (under `OUTLINE_LEVEL`) this share or more is a tone's, a shading's, the drawing's - the paper
#                     closed round the layout model's lettering is no ground of its (`_grey_ground`, judged for the
#                     model's regions alone: `_ring_not_flat`). On the sample set a white bubble's paper had 0.018 at
#                     the most; series 1's page 1, its large lines on a toned sky that fades into a white cloud, 0.28
#                     to 0.33 (the bubble the layout model found round the left columns of its top panel), its lower
#                     panel's lines on the sky and on a figure 0.22 to 0.26 and 0.06 to 0.12 ...
GREY_NEAR = 5  # ... px (a disc, at the page's scale): the anti-aliasing round the ink, left out of that ground
PAPER_SURE = 0.95  # ... and a rectangle whose own ground, white (`RINGED` or lighter), is this even lies on a bubble's
THROUGH_HOLE = 0.15  # of a glyph past the reading's characters: the hole of a plain box's lettering (as
#                      `pipeline.CHAR_GROW`); the ink joined to it (`THROUGH_LEVEL`) that runs on past ...
THROUGH_GROW = 0.45  # ... this much of a glyph, inside the paper closed round it less a band of ...
THROUGH_CORE = 0.3  # ... this much of a glyph along its edge (the outline's, and where it touches a glyph) ...
THROUGH_SHARE = 0.015  # ... this share of the hole at the least, is the drawing seen through the bubble (`see_through`)
THROUGH_LEVEL = 170  # grey level under which that ink is followed: the dark threshold (140) and a thin line's
#                      anti-aliasing (`erase.LINK_LEVELS`)
ROOM_HOLD = 0.8  # of a model bubble's text box at the least: the paper closed round it, its holes filled, that is
#                  its room (`closed_room`; less holds part of its lettering: the paper between the lines of a
#                  bubble drawn see-through, where the translation came out tiny) ...
ROOM_IN = 7  # ... drawn in by an ellipse this wide (px at the page's scale), as a white area's (tier 2)
OWN_PAPER = 0.1  # of the paper in that text box: less, on a piece lying mostly outside the box, is a neighbour's paper
ROOM_CLOSE = 0.2  # of a glyph: the room closed by a disc of this radius first (strokes of glyphs touching the outline,
#                   a thin line of the drawing across its paper), before its holes are filled
# A model bubble's paper (`bubble_paper`): its outline closed all round, the light paper in it in pieces where a cry
# drawn in thick strokes runs to the outline and cuts it up. The white area its shape takes (`Shaper._white_area`,
# tier 2) is the one piece its text box lies on - a sliver beside the strokes, the rest of the cry outside it: erased
# nowhere (the paper fill paints the shape; the stray erase and `_left_out` look only in the text box, at glyph-sized
# pieces, and the strokes are joined to the outline), and the translation was set in the sliver, turned, at 16 px of
# a cap of 94. Measured on the fault's own figures (a 108 x 276 px bubble at a 1920 px frame, brush glyphs 60-90 px
# wide): the text box `_ink_box` made was one small glyph of the three, the shape 3,555 of the bubble's 21,324 px.
PAPER_IN_BOX = 0.9  # a piece of light paper closed all round that lies this much inside the bubble's box is its own
#                     (a neighbour's paper reaching into the box lies mostly outside it) ...
PAPER_PIECE = 0.01  # ... when it is this share of the box or more (less: a glyph's counter, a cell of a drawing: the
#                     counters come back with the holes filled) ...
PAPER_LEAST = 0.25  # ... and the pieces together at least this share of the box (else no bubble's paper is there:
#                     the shape stays; the fault's: 0.47)
PAPER_BAND = 5  # px at the page's scale: the outline's width where none is measured (its band: ink this near the light
#                 beyond the outline is the outline, and the tip of a stroke against it or of a spike of a burst's
#                 outline, never lettering) ...
PAPER_BAND_MOST = 16  # ... measured as how far from that light the paper begins along the outline (the median, over
#                       the paper's edge no further than this from it: further in, the edge runs along the strokes)
PAPER_LEFT = 0.3  # of the ink between the pieces (the lettering) a shape leaving out this share or more takes the
#                   paper for its room: the fault's left out 0.92; an ordinary bubble's shape holds its lettering as
#                   holes, and a glyph against its outline is `_left_out`'s
PAPER_IN = 3  # px (an ellipse, at the page's scale): the room drawn in from the paper's edge (a pixel; the paper ends
#               where the outline's band does)
PAPER_SHAPE_MOST = 0.5  # of the paper room: a shape this large or larger is the bubble's own paper already, whatever
#                         ink the left-out measure counts (on the sample set the bubbles it took had shapes of 0.67 to
#                         0.9 of the room - their outline's inner edge and the lettering beside it counted as left out
#                         -, and their erase without `erase.within_outline` cut their outlines: 113 regions); the
#                         fault's sliver is 0.18 of it, the same cry without its swept stroke 0.42
TONE_FILL = True  # a hole on a ground that repeats itself (a screentone, a hatching) is painted from it (`fill_tone`)
TONE_BAND = 24  # px of ground round the hole its repeats are measured on (`tone_shifts`) ...
TONE_REPEAT, TONE_DIP = 0.8, 0.3  # ... where it repeats (normalised autocorrelation), after falling under this
TONE_LEAST, TONE_PITCH = 3, 40  # px: the nearest repeat lies this far at the least and at the most
TONE_CONTRAST = 6.0  # grey levels (RMS) of the ground at the least: an even ground has no pattern
TONE_GROUND, TONE_OVERLAP = 400, 300  # pixels of ground, and of it overlapping itself at a shift, at the least
TONE_OVERLAP_SHARE = 0.2  # ... and that share of the ground (a few pixels overlapping make a peak of noise)
TONE_SHIFTS = 600  # repeats the hole is painted from, nearest first
TONE_PEAKS = 200  # repeats looked at, nearest first, for one past a dip
TONE_NEAR = 12  # the nearest repeats, painted with again and again from the hole's edge inwards
TONE_GROW = 2  # px the hole is taken wider by (anti-aliasing)
TONE_MOST_PX = 900_000  # px of the window its repeats are measured on at the most (four FFTs of four times it)
TONE_ROUNDS = 400  # rounds of painting from the hole's edge inwards at the most (a hole left unpainted: LaMa's)
# A tone's ground split in two (`_shade_and_pattern`): its shade, the ground blurred with the hole left out (a
# normalised Gaussian) where the ground fills most of the disc and from there on into the hole the planes fitted to
# that blur (a shade climbing across a wide hole carried on, not taken as the mean of its nearer edge: on a made-up
# steep shade 3.7 grey levels off on average before, 0.55 now), and the pattern left over, with the pattern's local
# contrast (its RMS, blurred the same way). The repeats are measured on the pattern (`tone_shifts`), the pixels far
# off it left out - a line of the drawing in the band (the panel's border beside a column), the ring's anti-aliasing:
# on a toned sky beside the border, a page's lettering (taken as a page some 960 px high where it was 859) took shifts
# straight along the border alone, and the fill copied each column of the hole down from its top, stripes. `fill_tone`
# paints the pattern, scaled to the contrast it had where it came from, onto the shade and the contrast fitted where it
# goes, wherever the ground's shade or contrast changes across its band (`TONE_SHADED`): a tone with a gradient, a tone
# that fades into a white cloud, which it painted before as copies of its pixels, the shade of where they came from
# (the white of the cloud copied up into the tone as a block).
TONE_SHADE = True
TONE_FINE = 0.7  # normalised autocorrelation: a pattern back at this nearer than TONE_LEAST is too fine to copy
TONE_DETREND = 10  # px (a Gaussian's sigma, at the page's scale): the shade taken out before the repeats are measured
TONE_OUTLIER = 4.0  # MADs (as a standard deviation) of the pattern: a pixel further off is no part of it ...
TONE_OUTLIER_GROW = 2  # px (at the page's scale) round it left out with it
TONE_SHADE_SIGMA = 1.0  # of the nearest repeat's length: the sigma the shade is blurred at (at least 1.5 px) ...
TONE_SHADE_REACH = 0.05  # ... at the least this share of a full disc of ground under it, else twice as wide
TONE_SHADE_FULL = 0.6  # of a full disc of ground under a pixel: its blur kept as the shade, the rest fitted from those
TONE_SHADE_RIDGE = 0.02  # of the ground's weight round a pixel: a slope with little ground along it drawn to none
TONE_SHADED = 6.0  # grey levels between the band's lightest and darkest shade (5th to 95th percentile) ...
TONE_SHADED_SHARE = 0.15  # ... and this share of the tone's median contrast (the blur of an even tone of black dots on
#                           white ripples by 7 % of its contrast round the hole, where its disc holds part of a dot) ...
TONE_SPREAD = 2.0  # ... or its contrast this many times larger in one part of the band than another (90th / 10th)
TONE_TEXTURED = 0.5  # of the band's median contrast: a ground with less is not painted from first (a white cloud) ...
TONE_PLAIN_SHARE = 0.1  # ... and where it is this share of the band, a ground of its own: each part of the hole takes
#                         the shade and contrast of the ground nearest to it
# A plain ground's grain (`fill_ground`): the smooth surface painted on a hole of a ground that is in truth a faint
# tone (a fine dot tone seen small passes for a plain ground) showed as a smooth patch of the glyphs' shape; the
# ground's own grain - what is left of its band past the surface - is put back on it: copied by the repeats where the
# grain repeats (`tone_shifts` at `GRAIN_LEAST` of contrast), else each pixel's from a band pixel picked at random
# (the same for the same hole). A ground with less grain than `GRAIN_LEAST` (a black panel, white paper) is painted
# as before, pixel for pixel.
GROUND_GRAIN = True
GRAIN_LEAST = 2.0  # grey levels (RMS) of the band past the surface fitted to it
# With no inpainting model (`tone_erase`, a computer without a GPU), lettering on a tone the tone fill cannot copy - a
# tone too fine (`_too_fine`), or seen so small that it no longer repeats -, as on series 1's page 1 the sky of its
# top panel fading into a white cloud, is painted with the tone's shade and grain (`fill_fine`) rather than left to
# the paper fill, which painted the glyphs' shape white (a column of white blobs on the sky). The shade is the tone's
# carried into the hole as a membrane (`_membrane`), the grain noise with the tone's own autocorrelation put in the
# order of the tone's values (`_grain_like`), and where a flat ground lies beside the tone (the cloud) each pixel takes
# the two in the share of the tone round it, carried into the hole the same way: the cloud's edge goes on through it.
FINE_FILL = True
FINE_GROUND = 0.86  # of the band round the hole at the least: tone or plain ground, not ink nor a line of the drawing
#                    (on the sample set the regions whose hole took in a figure or a bubble's outline, which the fill
#                    painted over, had 0.81 to 0.85; a sky, a gradient box, a bubble's tone 0.87 to 1)
FINE_FRINGE = 3  # px (at the page's scale) round the hole left out of the ground: what is left of a white ring
FINE_CROSS = 40  # px (an area, at the page's scale): a line of the drawing this much inside the hole and as much out,
#                  on no glyph of the reading, is the drawing run across it (on the sample set a bubble's outline: 411
#                  px inside, 1208 out; the lettering's strokes none out, a glyph joined to a hair's line 1290 inside,
#                  52 out but on the glyphs, a hair's line touching the hole's edge 1 inside)
FINE_FLAT = 5  # grey levels: a ground whose pixels, two round each, span no more is flat (paper, a cloud), else tone
FINE_TONE = 0.18  # of the ground in the band at the least: tone in pieces wider than `FINE_WIDE` ... (on the sample
#                  set a tone fading into white paper round the hole had 0.225, painted white with a straight edge at
#                  0.3; a white gradient box with a speckle of the drawing 0.137, where the paper fill is as good)
FINE_WIDE = 9  # ... px (a disc, at the page's scale): a tone's area; the band along a line of a drawing on white is not
FINE_LINE = 4  # px (at the page's scale): a dark piece (`DARK`) this long is a line of the drawing, not a tone's dot
FINE_INK = 70  # grey levels: ... its pixels this much darker than the lightest within `FINE_LINE` px round them ...
FINE_DEEP = 50  # ... or darker than this (a black fill's inside): a dark tone's dots are not darker than its paper so
FINE_PLAIN = 20  # px (at the page's scale): a plain ground (a cloud) holds a piece at least this side squared in area
#                  - a ring's residue, a white of the drawing between its lines, do not
FINE_EDGE = 5.0  # the tone's share carried into the hole sharpened this much round a half: the cloud's edge ...
FINE_REACH = 2.0  # ... that share blurred at this many times the shade's sigma on the ground ...
FINE_WOBBLE = 0.08  # ... with smooth noise of this spread added in the hole (none at its edge, all of it a blur in) ...
FINE_WOBBLE_SIGMA = 4.0  # ... blurred at this many px (at the page's scale): the bumps of a cloud's edge
FINE_GRAIN = 2.5  # of the tone's local contrast: its pattern's pixels further off are not given as grain (a dot of ink)
FINE_CORR = 6  # px (at the page's scale, three at the least): the reach of the tone's autocorrelation the grain takes
MEMBRANE_ROUNDS = 24  # rounds of the neighbours' mean at each size of the membrane's coarse-to-fine solve (`_membrane`)
# With the inpainting model too (`ArtEraser.erase`), lettering on a tone the tone fill cannot copy is painted with the
# tone's shade and grain where that is surely as good as the model (`_unsure` says nothing against it), and left to the
# model everywhere else. The fill carries a shade, a grain and one edge between a tone and a plain ground; it draws no
# line, hair, hatching or second edge back. On the sample set's 112 regions that reach LaMa (three scales and the
# recorded frames) the fill would paint 27; looked at beside LaMa's, it was better on a grey bubble's dot tone (LaMa
# left a smoother ghost of the glyphs' block and smudged the outline it took in), even on most of the rest, and worse
# beside a panel's border (a notch), by a hair's lines (lost), on a figure's speckled shading and on a colour page.
# The judgement takes 4 of the 27, all grey bubbles and all better (it misses two more at scales where the bubble's
# outline is too faint to wall the white off, and one beside a line); "no_glyphs", "two_grounds", "lines_near" and
# "coarse" each alone refuse at least one of the worse ones ("left" refuses none there), and "coarse" alone all 23.
FINE_SURE = True
FINE_SURE_CLEAR = 24  # px (at the page's scale): no line of the drawing this near the hole (past its fringe)
FINE_SURE_FINE = 0.02  # of the tone's pattern (its shade at `TONE_DETREND` taken out) at the most left by a blur ...
FINE_SURE_BLUR = 1.5  # ... of this sigma (px, at the page's scale, half at the least): a tone finer than the eye sees
#                       on the page, which the grain matches; on the sample set the tone round a grey bubble's hole
#                       0.0002 to 0.011, every other region the fill would paint 0.028 and more (a sky's tone, a
#                       gradient's, a figure's shading, hair)
WINDOW = 512  # px: the part of the page the model sees (at least)
# The pixels the model is run on at the most, on the GPU and on the processor, for a page read along: a larger part is
# scaled down to them for the run and its fill scaled back up into the hole alone (`ArtEraser._fill`), so that no page
# waits for a large one. Measured 2026-11-28 (GTX 1660 Ti, a hole of a quarter of the part): 768 x 768 0.29 s and 576
# MiB at the peak on the GPU (LAMA_MIB holds it), 1400 x 1400 0.96 s and 1456 MiB; on the processor 512 x 512 1.1 s,
# 768 x 768 3.2 s, 1400 x 1400 10.5 s.
LAMA_PART_PX = 768 * 768
LAMA_PART_CPU_PX = 512 * 640
# An erase the person asked for in the region editor (`asked_in_editor`) has no cap - the owner's decision of
# 2026-12-12: whoever frames a region there, or has its picture drawn again, waits as long as it takes, and large drawn
# lettering (across a whole spread) is not drawn again from a picture scaled down. Its part is run at the page's own
# resolution, bounded by memory alone (`ArtEraser._full`): on the GPU where its peak there (`place.lama_peak_mib`: the
# two measures above on a line, 197 MiB and 642 more a million pixels, and a fifth more) fits in what the judgement at
# the start leaves LaMa (`place.lama_room_mib`: what LaMa was counted at and what the plan left above the margin at the
# peak; a part of LAMA_PART_PX or less runs there as when read along); else, and where the GPU runs out of memory
# after all, on the processor at its size, for that erase alone (a copy of the model loaded there for it: the GPU's
# stays, and stays the session's). On the processor its peak grows by LAMA_CPU_MPX_MIB a million pixels: measured
# 2026-12-12 (the real model, 8 threads, torch 2.14.1, a translation program at work beside it; the process's private
# bytes over the state before the run, sampled every 2 ms) 575 MiB at 640 x 512, 988 at 768 x 768, 3,270 at 1400 x
# 1400, 10,268 at 3000 x 2000 and 10,296 at 2997 x 2003 - 1,668 to 1,753 MiB a million pixels, a line through nought;
# the working set rose by 53 to 70 % of that - in 1.9, 3.7, 12.7, 41.1 and 40.7 s; the largest share, rounded up to
# 10 MiB. Where the computer's free memory (`free_memory_mib`) less CPU_FLOOR_MIB, left to the rest of the computer,
# does not hold that, the part is run at the most pixels it holds (`cpu_most`, never fewer than LAMA_PART_CPU_PX) and
# the log says so; out of memory there all the same, at half as many, down to LAMA_PART_CPU_PX. At 2997 x 2003 (padded
# to 3000 x 2008 for the network's stride, `lama.MOD`) the fill lies on the part as given: outside its holes it is 3.0
# grey levels off the part on average, 2.5 in the 8 px along the bottom and right edges where the padding is, and its
# holes in the bottom right 1024 x 1024 came as near the ground (20.3) as that corner filled on its own.
LAMA_CPU_MPX_MIB = 1760
CPU_FLOOR_MIB = 1024
TELEA_RADIUS = 5  # px: OpenCV's inpainting of a hole LaMa is refused for (`budget.lama_refused`)
SMALLEST = 256  # px: a page narrower than this is left to the paper fill (the network pads by reflection)
# On a computer without a GPU, art_erase "auto" with the model installed (`later_here`): the page is shown with the fill
# there is without the model, and the model's fill comes after it, on the processor, while the reader reads
# (`ArtEraser.later`, `Pipeline.refine`). Its windows are scaled to LATER_PART_PX at the most, the processor's own
# cap, so that the pass ends with the fills art_erase "lama" gives at once: a smaller window costs less (384 x 512
# 3.8 s on one thread of the 8-thread test computer against 6.1 s at 512 x 640, 2026-12-07), but 384 x 384 drew worse
# on most of the sample set's regions where the two differ (272 of 3518: hair broken into blots, a face's shading
# smeared). The run is on a thread of its own at below-normal priority on LATER_THREADS threads of the processor
# (`_forward_later`): one, for the OpenMP library starts the threads a run takes more of at normal priority (measured
# 2026-12-07), and those would take the processor from the next page's reading and translation; one thread takes
# 6.3 s a window, three 2.7 s. A turn that stops the wait for the run pauses it after the network's layer at work
# (`lama.Lama.stepped`: at the most 0.33 s on one thread) until a step asks for that window again; a run paused
# LATER_PAUSE_S, or when a step asks for another window, is given up (the region stays owed), so that it frees the
# model and its thread. An erase asked for in the editor (`asked_in_editor`) has no cap in the pass either (it is run
# at its size, `cpu_most`), and no budget of the pass gives it up; while the editor asks for it (its preview, its Save,
# a resize or a move: `editing`) it is not owed at all but made at once, on this thread with all the processor's
# threads the session's torch takes, at normal priority at least (`ArtEraser._now`), a run of the pass paused for a
# turn given up first (it holds the model's lock while it waits).
# On a computer with a GPU the pass exists for such erases alone (`ArtEraser.mends`, the owner's decision of 2026-12-12:
# show first, mend after): where a page read along - nothing of the editor's, no `editing` - meets one whose fill at its
# size would leave the GPU for the processor (`_leaves_gpu`: LaMa is on the processor, or its peak at that size does
# not fit in `place.lama_room_mib`), which made at once held the page up for up to tens of seconds, the page is shown
# with the fill a page's own region gets (scaled to the cap, the page's budget as for any region) and the fill at its
# size is owed: the pass makes it as it does without a GPU - one thread below normal, paused by a turn, given up after
# LATER_PAUSE_S, memory as `cpu_most` holds it -, but with a copy of the model loaded on the processor for the run
# under a lock of its own (`_mend_run`), never the session's model on the GPU nor its lock, which the pages read
# meanwhile use. The editor asking for it meanwhile has it made at once, as ever. Nothing else is owed there.
LATER_PART_PX = LAMA_PART_CPU_PX
LATER_THREADS = 1
LATER_PAUSE_S = 60.0
LATER = "later"  # `TextRegion.inpainted` of a region whose fill the model still owes: the page shows its first fill
DROPPED = "dropped"  # ... and of one the pass gave up on (the page's budget for the model spent, another lettering)
# ... and of one that shows the model's fill whose pixels are not kept on it: a page kept in memory (`memo.ShownPages`
# hands out its regions without them) and, after the pass filled it (or the editor had it made at once), an erase
# taken from the session's erases
FILLED = "inpainted"

Erase = Callable[..., tuple[int, int, int]]


def is_dash(st: np.ndarray, i: int, width: int, height: int) -> bool:
    """A long dash of the lettering: a straight stroke (2-16 px wide, up to 300 long) off the box's edges, in line with
    a glyph-sized piece at one of its ends. Lines of the drawing and bubble outlines touch the box's edge or stand
    alone. *st*: `connectedComponentsWithStats`'s stats of the box."""
    x, y, w, h, a = (int(v) for v in st[i])
    long, short = max(w, h), min(w, h)
    if not (2 <= short <= 16 and long >= 5 * short and long <= 300 and a >= 0.4 * w * h):
        return False
    if x < 2 or y < 2 or x + w > width - 2 or y + h > height - 2:
        return False
    down = h >= w
    cx, cy = x + w / 2, y + h / 2
    for j in range(1, len(st)):
        if j == i:
            continue
        ox, oy, ow, oh, _a = (int(v) for v in st[j])
        if max(ow, oh) > 60 or max(ow, oh) < 6:
            continue
        if down and abs(ox + ow / 2 - cx) <= 18 and min(abs(oy - (y + h)), abs(y - (oy + oh))) <= 40:
            return True
        if not down and abs(oy + oh / 2 - cy) <= 18 and min(abs(ox - (x + w)), abs(x - (ox + ow))) <= 40:
            return True
    return False


def ring_comp(gray: np.ndarray, short: int = 0, scale: float = 1.0) -> np.ndarray:
    """The lettering of the box *gray*: dark pieces of a glyph's size (`PIECE` at the page's *scale*, or `WIDE_GLYPH`
    times the box's short side, *short* when the crop is wider than the box; a long dash too) ringed by white, even on
    black art, and the ring goes with them."""
    return ringed(gray, short, scale)[0]


def ringed(gray: np.ndarray, short: int = 0, scale: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """`ring_comp`'s mask, and its strokes alone (the dark pieces it took, without their rings). A piece's ring is
    judged in the 2 px round it; a long dash in line with a glyph (`is_dash`) whose ring is not white there is judged
    in the pixel right round it as well (`THIN_RING`)."""
    n, labels, stats, _ = cv2.connectedComponentsWithStats((gray < DARK).astype(np.uint8), connectivity=8)
    keep = np.zeros(gray.shape, np.uint8)
    thin_kept = np.zeros(gray.shape, np.uint8)
    limit = max(PIECE * scale, WIDE_GLYPH * (short or min(gray.shape)))
    edge = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if a < 4 or (max(w, h) > limit and not is_dash(stats, i, gray.shape[1], gray.shape[0])):
            continue
        x0, y0 = max(0, x - 3), max(0, y - 3)
        piece = (labels[y0:y + h + 3, x0:x + w + 3] == i).astype(np.uint8)
        part = gray[y0:y + h + 3, x0:x + w + 3]
        band = (cv2.dilate(piece, edge) > 0) & (piece == 0)
        if band.sum() and (part[band] >= RINGED).mean() >= RING_SHARE:
            keep[y0:y + h + 3, x0:x + w + 3] |= piece
        elif THIN_RING and is_dash(stats, i, gray.shape[1], gray.shape[0]):
            thin = (cv2.dilate(piece, np.ones((3, 3), np.uint8)) > 0) & (piece == 0)
            if (part[thin] >= RINGED).mean() >= RING_SHARE:
                thin_kept[y0:y + h + 3, x0:x + w + 3] |= piece
    if thin_kept.any():
        keep |= _within_ring(gray, thin_kept > 0).astype(np.uint8)
    return with_ring(gray, keep > 0, scale), keep > 0


def _within_ring(gray: np.ndarray, strokes: np.ndarray) -> np.ndarray:
    """*strokes* (bool, of *gray*: long dashes, the reading's or ones whose white ring is a pixel wide) with the rest of
    each stroke inside its ring: the pixels under `RINGED` 4-joined to it, where they lie within its width (a pixel
    more) and three times its length. On a frame of the screen such a dash is a little lighter than `DARK` in places
    and falls into pieces; the piece left stood in its ring, and LaMa drew the ring back as a white sliver. Where the
    ring has a gap, what is joined runs off into the ground, and the stroke stays as it was."""
    out = strokes.copy()
    n, labels, stats, _ = cv2.connectedComponentsWithStats(strokes.astype(np.uint8), connectivity=8)
    _m, inside, spans, _c = cv2.connectedComponentsWithStats((gray < RINGED).astype(np.uint8), connectivity=4)
    for i in range(1, n):
        _x, _y, w, h, _a = stats[i]
        ids = np.unique(inside[labels == i])
        ids = ids[ids > 0]
        if ids.size != 1:
            continue
        _gx, _gy, gw, gh, _ga = spans[ids[0]]
        across, along = (gw, gh) if h >= w else (gh, gw)
        if across <= min(w, h) + 1 and along <= 3 * max(w, h):
            out |= inside == ids[0]
    return out


def with_ring(gray: np.ndarray, strokes: np.ndarray, scale: float = 1.0) -> np.ndarray:
    """*strokes* (bool, of *gray*) with what goes with them: the pixel right round them darker than `FRINGE` (their
    anti-aliasing) and the light pixels (`LIGHT`) within `LIGHT_REACH` of them at the page's *scale* (their white
    ring)."""
    s = strokes.astype(np.uint8)
    grown = cv2.dilate(s, pagescale.disc(2 * LIGHT_REACH + 1, scale)) > 0
    fringe = cv2.dilate(s, np.ones((3, 3), np.uint8)) > 0
    return strokes | (fringe & (gray < FRINGE)) | (grown & (gray >= LIGHT))


def _dashes_in(gray: np.ndarray, region: TextRegion, x0: int, y0: int) -> np.ndarray | None:
    """The strokes of the long dashes the reading took into *region*'s lettering box (`TextRegion.dashes`,
    `Pipeline._take_dashes`: each the box of its stroke as found) in *gray*, a crop of the page's grey at (*x0*, *y0*):
    the pixels of each dash's box as dark as a stroke (`DARK`; as light on the negative, for light lettering). None
    where it took none there, or `DASH_HOLE` is off."""
    dashes = getattr(region, "dashes", None) or ()
    if not DASH_HOLE or not dashes:
        return None
    h, w = gray.shape[:2]
    level = 255 - gray if region.dark else gray
    out = np.zeros((h, w), bool)
    for dx0, dy0, dx1, dy1 in dashes:
        bx0, by0, bx1, by1 = max(0, dx0 - x0), max(0, dy0 - y0), min(w, dx1 - x0), min(h, dy1 - y0)
        if bx1 > bx0 and by1 > by0:
            out[by0:by1, bx0:bx1] |= level[by0:by1, bx0:bx1] < DARK
    return out if out.any() else None


def reach_of(box: tuple[int, int, int, int], scale: float = 1.0) -> int:
    """How far past the lettering box *box* its lettering is followed (`REACH` at the page's *scale*, or a tenth of its
    short side)."""
    return max(pagescale.px(REACH, scale), int(0.1 * min(box[2] - box[0], box[3] - box[1])))


def around(image: np.ndarray, box: tuple[int, int, int, int], scale: float = 1.0) -> tuple[int, int, int, int]:
    """The part of the page `art_mask` looks at for the lettering box *box*, and the most its hole takes: the box and
    `reach_of` past it, room for the white ring and growth (`LIGHT_REACH`, `GROW`) of the strokes in the box. (Room for
    the rings of the pieces followed to its edge as well took more of the drawing they are mostly part of: on the line
    art of `tools/erase_eval.py`'s grounds the MAE round the lettering rose by 1 to 7.)"""
    pad = reach_of(box, scale)
    h, w = image.shape[:2]
    return max(0, box[0] - pad), max(0, box[1] - pad), min(w, box[2] + pad), min(h, box[3] + pad)


def box_of(image: np.ndarray, region: TextRegion) -> tuple[int, int, int, int]:
    """The region's lettering box, within the page; a model region's also takes in the model's own text box (a
    classical block it took its shape from may hold only part of its lettering)."""
    b = region.letter_box or region.text_box
    if region.from_model and region.letter_box is not None:
        t = region.text_box
        b = (min(b[0], t[0]), min(b[1], t[1]), max(b[2], t[2]), max(b[3], t[3]))
    h, w = image.shape[:2]
    return max(0, b[0]), max(0, b[1]), min(w, b[2]), min(h, b[3])


@analysis.timed("on_art")
def on_art(image: np.ndarray, region: TextRegion, flat: float = FLAT_GROUND) -> bool:
    """Whether *region* is lettering on the page whose ground, in a ring round its box, is not one flat colour; a
    bubble the classical detectors could not close, and a rectangle of the reader's (`drawn_on_art`), are judged as
    the module's docstring says. Lettering on paper closed all round (`closed_interior`) is judged within that paper
    (`_ring_not_flat`), and a model bubble with no shape of its own is on the art off such paper, where the drawing
    shows through it (`see_through`), or where that paper is no ground of its lettering's (`_grey_ground`: a tone, a
    shading round the white rings of its glyphs)."""
    if region.kind in ("bubble", "dark-bubble"):
        if region.tier == 3:
            box, scale = box_of(image, region), pagescale.of(region)
            closed = closed_interior(image, box, region.dark, scale, region.bounds)
            return closed is None or see_through(image, region, closed) or _grey_ground(image, box, region.dark, scale)
        if region.tier != 2:
            return False
    elif region.kind in MANUAL_KINDS:
        return drawn_on_art(image, region, flat)
    elif region.kind not in ART_KINDS:
        return False
    return _ring_not_flat(image, region, flat)


def on_colour_picture(image: np.ndarray, region: TextRegion) -> bool:
    """Whether the ring round *region*'s lettering box (`RING_OUT` px past it at the page's scale, `RING_IN` into it)
    is a picture in colour: `COLOUR_SHARE` of its pixels or more have a channel `COLOUR_SPREAD` from another, and the
    ring is not one flat colour (`FLAT_GROUND`: a coloured bubble's paper is). `Pipeline._big_unsure` asks it."""
    x0, y0, x1, y1 = box_of(image, region)
    h, w = image.shape[:2]
    out = pagescale.px(RING_OUT, pagescale.of(region))
    ox0, oy0, ox1, oy1 = max(0, x0 - out), max(0, y0 - out), min(w, x1 + out), min(h, y1 + out)
    if ox1 - ox0 < 4 or oy1 - oy0 < 4 or image.ndim < 3:
        return False
    ring = np.ones((oy1 - oy0, ox1 - ox0), bool)
    iy0, iy1 = max(0, y0 + RING_IN - oy0), max(0, y1 - RING_IN - oy0)
    ring[iy0:iy1, max(0, x0 + RING_IN - ox0):max(0, x1 - RING_IN - ox0)] = False
    px = image[oy0:oy1, ox0:ox1, :3][ring].astype(np.int16)
    if px.shape[0] < 16:
        return False
    if float(((px.max(axis=1) - px.min(axis=1)) >= COLOUR_SPREAD).mean()) < COLOUR_SHARE:
        return False
    grey = px.mean(axis=1)
    return float((np.abs(grey - np.median(grey)) <= FLAT_GROUND).mean()) < 0.9


def colour_share(image: np.ndarray, box: tuple[int, int, int, int]) -> float:
    """The share of the page unit *box* of *image* in colour: of a `COLOUR_GRID` x `COLOUR_GRID` grid of its pixels,
    those with a channel `COLOUR_SPREAD` or more from another (the analysis log's page facts, ``colour``), its paper's
    tint taken out first where the page is mostly tinted paper (`TINT_PAPER`, `TINT_MOST`)."""
    h, w = image.shape[:2]
    x0, y0, x1, y1 = max(0, box[0]), max(0, box[1]), min(w, box[2]), min(h, box[3])
    if x1 - x0 < 2 or y1 - y0 < 2 or image.ndim < 3:
        return 0.0
    ys = np.linspace(y0, y1 - 1, COLOUR_GRID).astype(np.intp)  # (a grid of pixels: no copy of the page, no filtering)
    xs = np.linspace(x0, x1 - 1, COLOUR_GRID).astype(np.intp)
    small = image[np.ix_(ys, xs)][..., :3].astype(np.float32)
    light = small.mean(axis=2) >= TINT_LIGHT
    if float(light.mean()) >= TINT_PAPER:
        tint = np.median(small[light], axis=0)
        if float(tint.max() - tint.min()) <= TINT_MOST:  # (a tint, not paper in colour: the paper made grey)
            small = small * (float(tint.mean()) / np.maximum(tint, 1.0))
    spread = small.max(axis=2) - small.min(axis=2)
    return float((spread >= COLOUR_SPREAD).mean())


def colour_page(image: np.ndarray, box: tuple[int, int, int, int]) -> bool:
    """Whether the page unit *box* of *image* is a page in colour (`colour_share`, `COLOUR_PAGE`): a cover, a colour
    page of a black-and-white book. Its lettering on the art stays as drawn (`Pipeline._colour_kept`)."""
    return colour_share(image, box) >= COLOUR_PAGE


def as_judged(region: TextRegion) -> TextRegion:
    """*region* as its ground is judged (`on_art`, the lettering `plain_ground` is judged round): a layout model's
    region that took its shape from a classical region (tier 0, `adopted`) as that region was judged without the model,
    on its own lettering box (the classical region's, as far as it lies in it); any other as it is. The model's text box
    round lettering on white paper often reaches the bubble's outline, whose ring is never flat, and the lettering
    followed in it reaches the outline's band: such lettering went to the inpainting for the outline alone (on
    OpenMantra's 214 pages with both page models, 593 regions on paper, 68 with the layout model off, 69 since), where
    the paper fill takes it as before. Only the hole the inpainting fills takes in the model's text box as well
    (`box_of`)."""
    if region.from_model and region.adopted is not None and region.letter_box is not None:
        own = copy.copy(region)
        own.from_model = False
        return own
    return region


def _ring_not_flat(image: np.ndarray, region: TextRegion, flat: float) -> bool:
    """Whether the ground in a ring round *region*'s lettering box (`as_judged`) is not one flat colour (`on_art`).
    Lettering on paper closed all round (`closed_interior`: a bubble, whatever found it or missed it) is judged on the
    ring's part inside that paper alone: round a box that nearly fills its bubble (a tall narrow one) the ring reaches
    the outline and the ground beyond, which are no ground of the lettering's, and the inpainting it was sent to left
    grey ghosts of the glyphs on the bubble's paper. Not, for the layout model's regions, where the box's own ground is
    grey (`_grey_ground`): the paper closed round its lettering is then the white rings of its glyphs joined to a white
    of the drawing (a cloud, closed by the panel's border), set on a tone, whose ring within that paper was white and
    flat - the paper fill painted a layout model's bubble on a toned sky white, its whole shape, over the sky and the
    cloud. (The model's box holds its lettering; a classical text block's, round a sound word on a line drawing, may
    hold a figure drawn beside it as well - its ground grey from the figure's lines and shading - whose strokes the
    inpainting's hole takes in with the lettering's (`art_mask`): on the sample set a standing figure was erased with
    the sound word at her feet, which the paper fill, erasing the block's own pieces, had left. Those stay judged
    within the paper.)"""
    spread = ring_spread(image, region)
    return spread is not None and spread >= flat


@analysis.timed("on_art")
def _ring_judged(image: np.ndarray, region: TextRegion) -> float | None:
    """`ring_spread`, timed as `on_art` (the eraser's judgement of lettering set on the page, `ArtEraser._on_art`)."""
    return ring_spread(image, region)


def ring_spread(image: np.ndarray, region: TextRegion) -> float | None:
    """How far the ground in the ring round *region*'s lettering box is from one flat colour (`_ring_not_flat`): the
    90th percentile of its grey levels off their median; None where there is no ring to judge (a box or a ring too
    small, under 16 px of ground)."""
    x0, y0, x1, y1 = box_of(image, as_judged(region))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    h, w = image.shape[:2]
    scale = pagescale.of(region)
    out, inn = pagescale.px(RING_OUT, scale), pagescale.px(RING_IN, scale)
    ax0, ay0, ax1, ay1 = region.bounds or (0, 0, w, h)  # (the ring inside the capture area, as its paper is)
    ox0, oy0, ox1, oy1 = max(ax0, x0 - out), max(ay0, y0 - out), min(ax1, x1 + out), min(ay1, y1 + out)
    if ox1 - ox0 < 4 or oy1 - oy0 < 4:
        return None
    gray = cv2.cvtColor(image[oy0:oy1, ox0:ox1], cv2.COLOR_RGB2GRAY).astype(np.float32)
    ring = np.ones(gray.shape, bool)
    ring[max(0, y0 - inn - oy0):y1 + inn - oy0, max(0, x0 - inn - ox0):x1 + inn - ox0] = False
    closed = closed_interior(image, (x0, y0, x1, y1), region.dark, scale, region.bounds)
    if closed is not None and not (region.from_model and _grey_ground(image, (x0, y0, x1, y1), region.dark, scale)):
        (wx0, wy0, wx1, wy1), inside, paper = closed
        # (its paper clear of the ink: the rim of a bubble with no outline, white on black, shades off into the black
        # within it, and the ring of a small one reached it)
        ring &= paper[oy0 - wy0:oy1 - wy0, ox0 - wx0:ox1 - wx0]
        if int(ring.sum()) < 16:  # lettering that fills its paper: judged on the paper clear of it
            ground = cv2.cvtColor(image[wy0:wy1, wx0:wx1], cv2.COLOR_RGB2GRAY).astype(np.float32)[paper]
            return float(np.percentile(np.abs(ground - np.median(ground)), 90))
    ground = gray[ring]
    if ground.size < 16:
        return None
    return float(np.percentile(np.abs(ground - np.median(ground)), 90))


def _grey_ground(image: np.ndarray, box: tuple[int, int, int, int], dark: bool = False, scale: float = 1.0) -> bool:
    """Whether the ground of the lettering box *box* is grey: of its pixels that are neither ink (`DARK`, light ones
    for light lettering on black) nor within `GREY_NEAR` of it (the ink's anti-aliasing), `CLOSED_GREY` or more lie
    under the paper's level (`OUTLINE_LEVEL`) - a tone, a shading, the drawing between the glyphs. A bubble's lettering
    lies on its paper, all of it that light but for the strokes' fringe; the paper `closed_interior` finds round
    lettering whose glyphs have white rings, set on a tone, is those rings joined to a white of the drawing, and no
    ground of the lettering's. Pixels at the page's *scale* (`pagescale`)."""
    x0, y0, x1, y1 = box
    if x1 - x0 < 4 or y1 - y0 < 4:
        return False
    gray = cv2.cvtColor(np.ascontiguousarray(image[y0:y1, x0:x1, :3]), cv2.COLOR_RGB2GRAY)
    if dark:
        gray = 255 - gray
    ink = gray < DARK
    ground = ~(cv2.dilate(ink.astype(np.uint8), pagescale.disc(GREY_NEAR, scale)) > 0)
    rest = int(ground.sum())
    if not rest:
        return False
    return int((ground & (gray < OUTLINE_LEVEL)).sum()) >= CLOSED_GREY * rest


@analysis.timed("closed_interior")
def closed_interior(image: np.ndarray, box: tuple[int, int, int, int], dark: bool = False, scale: float = 1.0,
                    bounds: tuple[int, int, int, int] | None = None
                    ) -> tuple[tuple[int, int, int, int], np.ndarray, np.ndarray] | None:
    """The light paper closed all round that the lettering box *box* lies on (a bubble's interior, whatever tier of
    the detectors found it or none did), as (window, bool mask of the window, the part of it clear of the ink), or
    None. Looked at in the box grown by
    its own size each way (`CLOSED_REACH`, at least `RING_OUT`): the pixels at least `OUTLINE_LEVEL` light (dark ones
    for light lettering on black) joined to those in the box without crossing ink (four-connected), where none of them
    reaches the window's edge; they must hold `CLOSED_SHARE` of the light pixels in the box (lettering that runs out
    of its bubble lies on what is beyond too), and `CLOSED_PAPER` of the box must be paper further than `LIGHT_REACH`
    from any ink - not the white rings of outlined lettering set on the drawing, which close on it too. Where the
    paper the box lies on runs out of that window, it is looked for again in the box grown by `CLOSED_WIDE` times its
    size: the paper of two bubbles joined into one, whose lettering lies in the smaller (the closed paper was not found
    round it, the inpainting took it, and its hole the line where the bubbles join). Pixels at the page's *scale*
    (`pagescale`). *bounds*: the capture area where the frame goes on beyond it (`TextRegion.bounds`): the window stays
    inside it, and paper that reaches its edge there is closed by it, as by an outline."""
    found, open_ = _closed_at(image, box, dark, scale, CLOSED_REACH, bounds)
    if found is None and open_:
        with analysis.timing("closed_interior.wide"):
            found, _open = _closed_at(image, box, dark, scale, CLOSED_WIDE, bounds)
        if found is not None:  # (the wide look closed what the first left open: the analysis log's count)
            analysis.acted_box("closed_interior.wide", box)
    return found


@analysis.timed("closed_room")
def closed_room(image: np.ndarray, region: TextRegion, scale: float = 1.0) -> np.ndarray | None:
    """The room of a model bubble with no shape of its own (tier 3, whose mask is its plain box), as a mask of its
    box: the paper closed round its lettering (`closed_interior`), closed over by `ROOM_CLOSE` of a glyph and then its
    holes (the lettering) filled, within the box, drawn in by `ROOM_IN` - where its translation is set, as in a white
    area's (tier 2), not over the outline and past it where the box's corners reach. None where there is no such
    paper, or it holds less than `ROOM_HOLD` of the text box. Pixels at the page's *scale* (`pagescale`).

    The closing comes first: a thin line of a drawing seen through the bubble (hair, a hatching) that crosses its
    paper joins the glyphs it runs through to the outline, and with the holes filled before it those glyphs stayed
    out of the room - holes the lines were set round, between them, tiny and off its centre (a font of 11 under a cap
    of 30 in a bubble a column of 90 x 194 px of lettering had filled); closed over first, the line no longer reaches
    them and they are filled with the rest of the lettering. Paper the line cuts off beyond the lettering's box stays
    out, as before: it is not the paper the lettering lies on (`closed_interior`)."""
    closed = closed_interior(image, box_of(image, region), region.dark, scale, region.bounds)
    if closed is None:
        return None
    (wx0, wy0, wx1, wy1), inside, _far = closed
    x0, y0, x1, y1 = max(region.x0, wx0), max(region.y0, wy0), min(region.x1, wx1), min(region.y1, wy1)
    if x1 <= x0 or y1 <= y0:
        return None
    inside = _own_paper(inside, region, (wx0, wy0))
    room = np.zeros((region.height, region.width), np.uint8)
    sides = sides_of((wx0, wy0, wx1, wy1), region.bounds, (image.shape[1], image.shape[0]))
    glyph = float(region.glyph or 20.0 * scale)
    reach = max(1, int(ROOM_CLOSE * glyph))
    # (nothing beyond the window: the paper closed round the lettering does not reach its edge, `closed_interior`)
    paper = cv2.copyMakeBorder(inside.astype(np.uint8) * 255, reach, reach, reach, reach, cv2.BORDER_CONSTANT,
                               value=0)
    paper = cv2.morphologyEx(paper, cv2.MORPH_CLOSE, pagescale.disc(2 * reach + 1, 1.0))[reach:-reach, reach:-reach]
    filled = fill_holes(np.ascontiguousarray(paper), sides)
    room[y0 - region.y0:y1 - region.y0, x0 - region.x0:x1 - region.x0] = filled[y0 - wy0:y1 - wy0, x0 - wx0:x1 - wx0]
    # (the text box as far as the paper reaches: a model's box round a column by the outline took in the outline)
    ys, xs = np.nonzero(filled)
    if not xs.size:
        return None
    tx0, ty0, tx1, ty1 = region.text_box
    tx0, ty0 = max(tx0, wx0 + int(xs.min())), max(ty0, wy0 + int(ys.min()))
    tx1, ty1 = min(tx1, wx0 + int(xs.max()) + 1), min(ty1, wy0 + int(ys.max()) + 1)
    held = room[max(0, ty0 - region.y0):max(0, ty1 - region.y0), max(0, tx0 - region.x0):max(0, tx1 - region.x0)]
    if not held.size or cv2.countNonZero(held) < ROOM_HOLD * held.size:
        return None
    # (closed over again where the box cuts it: no bay of the lettering's own drawn in further there; the box's edge
    # carried on beyond it, so that the paper is not grown to an edge it came near)
    room = cv2.morphologyEx(cv2.copyMakeBorder(room, reach, reach, reach, reach, cv2.BORDER_REPLICATE),
                            cv2.MORPH_CLOSE, pagescale.disc(2 * reach + 1, 1.0))[reach:-reach, reach:-reach]
    room = cv2.erode(room, pagescale.disc(ROOM_IN, scale))
    return room if cv2.countNonZero(room) else None


def _between(kind: np.ndarray) -> np.ndarray:
    """The pixels of *kind* (int8, 1 paper, 2 a stop, 0 anything else) that lie, along their row, between two paper
    pixels with nothing but other pixels (0) between them (bool)."""
    h, w = kind.shape
    cols = np.broadcast_to(np.arange(w), (h, w))
    rows = np.arange(h)[:, None]
    at = np.where(kind != 0, cols, -1)
    left = np.maximum.accumulate(at, axis=1)
    right = np.flip(np.minimum.accumulate(np.flip(np.where(kind != 0, cols, w), axis=1), axis=1), axis=1)
    lk = np.where(left >= 0, kind[rows, np.clip(left, 0, w - 1)], 0)
    rk = np.where(right < w, kind[rows, np.clip(right, 0, w - 1)], 0)
    return (kind == 0) & (lk == 1) & (rk == 1)


@analysis.timed("bubble_paper")
def bubble_paper(image: np.ndarray, region: TextRegion, scale: float = 1.0,
                 dark_threshold: int = 140) -> np.ndarray | None:
    """The room of a model bubble whose shape (tier 0 to 2) leaves out the lettering its paper holds (`PAPER_LEFT`), as
    a mask of its box: its paper and everything in it but the outline - the lettering to erase, the room to letter
    in -, or None (the shape stays). The paper is the light pieces (`OUTLINE_LEVEL`, dark ones for a dark bubble)
    closed all round in the box grown by `erase.MARGIN` px that lie in the box (`PAPER_IN_BOX`, `PAPER_PIECE`),
    `PAPER_LEAST` of it together; what lies between two of its pixels along a row or a column, and is not within the
    outline's band (its width measured, else `PAPER_BAND`) of the light beyond the outline, is the lettering between
    them, and the strokes found so are followed through their ink up to that band (the strokes of a cry run to the
    outline: the outline and the tail stay, a stroke's tip against the outline with them); the holes of that (the
    glyphs' counters) are filled. Taken only where the shape left out `PAPER_LEFT` of the ink in it and is under
    `PAPER_SHAPE_MOST` of the room. Drawn in by `PAPER_IN`. Pixels at the page's *scale* (`pagescale`)."""
    if not region.from_model or region.kind not in ("bubble", "dark-bubble") or region.tier not in (0, 1, 2):
        return None  # (a plain box, tier 3, is erased by its characters; its closed room is `closed_room`'s)
    h, w = image.shape[:2]
    m = pagescale.px(8, scale)  # (`erase.MARGIN`: the outline and the ground just beyond it)
    ax0, ay0, ax1, ay1 = region.bounds or (0, 0, w, h)
    wx0, wy0 = max(ax0, region.x0 - m), max(ay0, region.y0 - m)
    wx1, wy1 = min(ax1, region.x1 + m), min(ay1, region.y1 + m)
    if wx1 - wx0 < 8 or wy1 - wy0 < 8:
        return None
    gray = cv2.cvtColor(np.ascontiguousarray(image[wy0:wy1, wx0:wx1, :3]), cv2.COLOR_RGB2GRAY)
    if region.dark:
        gray = 255 - gray
    n, labels, stats, _ = cv2.connectedComponentsWithStats((gray >= OUTLINE_LEVEL).astype(np.uint8), connectivity=4)
    edge = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    beyond = np.zeros(n, bool)
    beyond[edge[edge > 0]] = True
    bx0, by0, bx1, by1 = region.x0 - wx0, region.y0 - wy0, region.x1 - wx0, region.y1 - wy0
    in_box = np.bincount(labels[by0:by1, bx0:bx1].ravel(), minlength=n)
    box_area = max(1, region.width * region.height)
    own = (in_box >= PAPER_IN_BOX * stats[:, 4]) & (stats[:, 4] >= PAPER_PIECE * box_area) & ~beyond
    own[0] = False
    paper = own[labels]
    if int(paper.sum()) < PAPER_LEAST * box_area:
        return None
    outside = beyond[labels]
    near = cv2.distanceTransform((~outside).astype(np.uint8), cv2.DIST_L2, 3)
    # the outline with its anti-aliasing: what lies nearer the light beyond it than the paper begins along it (the
    # paper's edge within `PAPER_BAND_MOST` of that light runs along the outline; further in, along the strokes)
    rim = paper & ~(cv2.erode(paper.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    most = pagescale.px(PAPER_BAND_MOST, scale)
    along = near[rim & (near <= most)]
    width = float(np.median(along)) if along.size else float(pagescale.px(PAPER_BAND, scale))
    band = near < max(width, 1.0) + 1.0
    kind = np.where(paper, 1, np.where(outside | band, 2, 0)).astype(np.int8)
    between = (_between(kind) | _between(kind.T).T) & ~paper
    # the strokes of the glyphs found so, followed through their ink up to the outline's band (a stroke along the
    # outline lies between the paper and the outline, never between two pieces of paper): as far as a stroke is wide
    seed = between & (gray < OUTLINE_LEVEL)
    strokes = seed.copy()
    if seed.any():
        wide = cv2.distanceTransform(np.pad(seed, 1).astype(np.uint8), cv2.DIST_L2, 3)[1:-1, 1:-1]
        reach = int(math.ceil(2.0 * float(np.percentile(wide[seed], 95)))) + 1
        allowed = (gray < OUTLINE_LEVEL) & ~band & ~outside
        for _ in range(min(reach, most)):
            grown = (cv2.dilate(strokes.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) & allowed
            if np.array_equal(grown | strokes, strokes):
                break
            strokes |= grown
    inside = fill_holes((paper | between | strokes).astype(np.uint8) * 255) > 0
    room = inside[by0:by1, bx0:bx1]
    ink = (gray < dark_threshold)[by0:by1, bx0:bx1] & room
    letters = int(ink.sum())
    if not letters:
        return None
    shape = region.mask if region.mask.shape == room.shape else cv2.resize(
        region.mask, (room.shape[1], room.shape[0]), interpolation=cv2.INTER_NEAREST)
    held = cv2.dilate(shape, pagescale.disc(ROOM_IN, scale)) > 0  # (a shape is drawn in by that: the ink by its edge)
    if int((ink & ~held).sum()) < PAPER_LEFT * letters:
        return None
    room = cv2.erode(room.astype(np.uint8) * 255, pagescale.disc(PAPER_IN, scale))
    taken = cv2.countNonZero(room)
    if not taken or cv2.countNonZero(shape) >= PAPER_SHAPE_MOST * taken:
        return None  # (no paper left, or the shape is most of it: the bubble's own)
    return room


def _own_paper(inside: np.ndarray, region: TextRegion, corner: tuple[int, int]) -> np.ndarray:
    """*inside* (the paper `closed_interior` found round *region*'s lettering, a window whose corner lies at *corner* on
    the page) but for a neighbour's: a piece of it that lies mostly outside *region*'s box and holds under
    `OWN_PAPER` of the paper in its text box - a bubble joined to it, the outline between them, that the model's text
    box reached into (its room ran over that outline)."""
    n, labels = cv2.connectedComponents(inside.astype(np.uint8), connectivity=4)
    if n <= 2:
        return inside
    x0, y0 = corner
    h, w = inside.shape
    tx0, ty0, tx1, ty1 = region.text_box
    tb = labels[max(0, min(h, ty0 - y0)):max(0, min(h, ty1 - y0)), max(0, min(w, tx0 - x0)):max(0, min(w, tx1 - x0))]
    bx = labels[max(0, min(h, region.y0 - y0)):max(0, min(h, region.y1 - y0)),
                max(0, min(w, region.x0 - x0)):max(0, min(w, region.x1 - x0))]
    in_tb = np.bincount(tb.ravel(), minlength=n)
    in_box = np.bincount(bx.ravel(), minlength=n)
    total = np.bincount(labels.ravel(), minlength=n)
    paper = int(in_tb[1:].sum())
    gone = (2 * in_box < total) & (in_tb < OWN_PAPER * paper)
    gone[0] = False
    if not gone.any() or gone[1:].all():
        return inside
    return inside & ~gone[labels]


def _closed_at(image: np.ndarray, box: tuple[int, int, int, int], dark: bool, scale: float, reach: float,
               bounds: tuple[int, int, int, int] | None = None
               ) -> tuple[tuple[tuple[int, int, int, int], np.ndarray, np.ndarray] | None, bool]:
    """`closed_interior` in the box grown by *reach* times its size (within *bounds*), and whether the paper the box
    lies on ran out of that window where it holds less than the whole page (it may close in a wider one)."""
    h, w = image.shape[:2]
    ax0, ay0, ax1, ay1 = bounds if bounds is not None else (0, 0, w, h)
    x0, y0, x1, y1 = max(box[0], ax0), max(box[1], ay0), min(box[2], ax1), min(box[3], ay1)
    bw, bh = x1 - x0, y1 - y0
    if bw < 4 or bh < 4:
        return None, False
    least = pagescale.px(RING_OUT, scale)
    gx, gy = max(least, int(reach * bw)), max(least, int(reach * bh))
    wx0, wy0, wx1, wy1 = max(ax0, x0 - gx), max(ay0, y0 - gy), min(ax1, x1 + gx), min(ay1, y1 + gy)
    gray = cv2.cvtColor(np.ascontiguousarray(image[wy0:wy1, wx0:wx1, :3]), cv2.COLOR_RGB2GRAY)
    light = (gray <= 255 - OUTLINE_LEVEL) if dark else (gray >= OUTLINE_LEVEL)
    n, labels = cv2.connectedComponents(light.astype(np.uint8), connectivity=4)
    inner = labels[y0 - wy0:y1 - wy0, x0 - wx0:x1 - wx0]
    seeds = np.unique(inner[inner > 0])
    if not seeds.size:
        return None, False
    shut = sides_of((wx0, wy0, wx1, wy1), bounds, (w, h))  # (the window's sides on the area's edge: closed)
    lines = [line for line, off in zip((labels[0], labels[-1], labels[:, 0], labels[:, -1]), shut) if not off]
    edge = np.unique(np.concatenate(lines)) if lines else np.zeros(0, labels.dtype)
    closed = np.zeros(n, bool)
    closed[seeds] = True
    closed[edge] = False
    held = closed[inner]
    if int(held.sum()) < CLOSED_SHARE * int((inner > 0).sum()):
        whole = (wx0, wy0, wx1, wy1) == (ax0, ay0, ax1, ay1)
        return None, not whole and bool(np.isin(seeds, edge).any())
    inside = closed[labels]
    ink = (~light).astype(np.uint8)
    far = inside & (cv2.dilate(ink, pagescale.disc(2 * LIGHT_REACH + 1, scale)) == 0)
    if int(far.sum()) < CLOSED_PAPER * bw * bh:
        return None, False
    return ((wx0, wy0, wx1, wy1), inside, far), False


def _char_hole(region: TextRegion, shape: tuple[int, ...], x0: int, y0: int, grow: int) -> np.ndarray:
    """The reading's characters of *region* (`char_boxes`), each grown by *grow* px, as a bool mask of *shape* whose
    corner lies at (*x0*, *y0*) on the page."""
    hole = np.zeros(shape[:2], bool)
    for cx0, cy0, cx1, cy1 in region.char_boxes:
        hole[max(0, cy0 - grow - y0):max(0, cy1 + grow - y0), max(0, cx0 - grow - x0):max(0, cx1 + grow - x0)] = True
    return hole


def _own_seeds(region: TextRegion, labels: np.ndarray, reached: np.ndarray, corner: tuple[int, int]) -> np.ndarray:
    """The light pieces (*labels*, of a window whose corner lies at *corner* on the page) the grown hole of *region*'s
    characters reaches (*reached*), but for a neighbour's paper: one it reaches only past the characters' own boxes
    that lies mostly outside *region*'s box - the paper of a bubble joined to it, whose outline its column touches
    (the grown hole crossed that outline, and the outline and the neighbour's lettering were taken for the drawing
    seen through the bubble)."""
    seeds = np.unique(labels[reached])
    seeds = seeds[seeds > 0]
    if seeds.size < 2:
        return seeds
    x0, y0 = corner
    bare = _char_hole(region, labels.shape, x0, y0, 0)
    box = np.zeros(labels.shape, bool)
    box[max(0, region.y0 - y0):max(0, region.y1 - y0), max(0, region.x0 - x0):max(0, region.x1 - x0)] = True
    held = np.bincount(labels[bare].ravel(), minlength=int(labels.max()) + 1)
    total = np.bincount(labels.ravel(), minlength=int(labels.max()) + 1)
    in_box = np.bincount(labels[box].ravel(), minlength=int(labels.max()) + 1)
    kept = seeds[(held[seeds] > 0) | (2 * in_box[seeds] >= total[seeds])]
    return kept if kept.size else seeds


@analysis.timed("see_through")
def see_through(image: np.ndarray, region: TextRegion,
                closed: tuple[tuple[int, int, int, int], np.ndarray, np.ndarray]) -> bool:
    """Whether the drawing shows through the paper closed round a model bubble's lettering (*closed*, from
    `closed_interior`): a bubble drawn see-through over hair, a hand, a gun, a caption box over a flower - lettering on
    the drawing, whose lines the paper fill cut (white boxes over them, ends of glyphs left outside the boxes). Its
    lines cross the lettering: the ink joined to the hole of its characters (`THROUGH_HOLE`, at `THROUGH_LEVEL`) runs on
    past them (`THROUGH_GROW`) inside that paper - the light pixels the hole holds and those joined to them, the strokes
    between them closed over (a disc of a glyph) - away from its edge (`THROUGH_CORE`), over `THROUGH_SHARE` of the
    hole. A white bubble's lettering runs on nowhere, and its outline, however close, lies on that edge (a bubble with
    a white rim round its outline, a bubble in a white panel); on the audit's cached sample pages none of the 415
    closed bubbles but one drawn see-through has any of it. Without the reading's characters: no."""
    if not region.char_boxes:
        return False
    (wx0, wy0, wx1, wy1), inside, _far = closed
    gray = cv2.cvtColor(np.ascontiguousarray(image[wy0:wy1, wx0:wx1, :3]), cv2.COLOR_RGB2GRAY)
    if region.dark:
        gray = 255 - gray
    glyph = float(region.glyph or 20.0 * pagescale.of(region))
    hole = _char_hole(region, gray.shape, wx0, wy0, max(2, int(THROUGH_HOLE * glyph)))
    if not hole.any():
        return False
    _n, labels = cv2.connectedComponents((gray >= OUTLINE_LEVEL).astype(np.uint8), connectivity=4)
    seeds = _own_seeds(region, labels, hole & inside, (wx0, wy0))
    own = np.isin(labels, seeds) & inside  # the paper the lettering lies on (not a white rim beyond)
    disc = lambda r: pagescale.disc(2 * r + 1, 1.0)  # noqa: E731 - (radii in px of the page, glyphs already at its scale)
    paper = fill_holes(cv2.morphologyEx(own.astype(np.uint8) * 255, cv2.MORPH_CLOSE, disc(int(glyph) // 2))) > 0
    core = cv2.erode(paper.astype(np.uint8), disc(max(1, int(THROUGH_CORE * glyph)))) > 0
    ink = gray < THROUGH_LEVEL
    _k, parts = cv2.connectedComponents(ink.astype(np.uint8), connectivity=8)
    joined = np.unique(parts[hole & ink])
    on = np.isin(parts, joined[joined > 0]) & core & ~_char_hole(region, gray.shape, wx0, wy0,
                                                                  max(2, int(THROUGH_GROW * glyph)))
    through = int(on.sum()) >= THROUGH_SHARE * int(hole.sum())
    if through:
        analysis.acted(region, "see_through")
    return through


@analysis.timed("art_mask")
def art_mask(image: np.ndarray, region: TextRegion) -> np.ndarray | None:
    """The lettering of *region* as a boolean mask of the page; None when its box holds too little of it. Its strokes
    are found in the box (`ringed`), and past the box (by `reach_of`) what continues a stroke it took: a glyph-sized
    dark piece the box's edge cut off. Each stroke takes its ring and anti-aliasing with it (`with_ring`) wherever they
    lie, past the box too: a box drawn round the strokes alone (a text block's) cuts the white ring of outlined
    lettering, and the ring left round the hole had LaMa draw the glyphs back as grey shapes. The hole is grown by
    `GROW` more, and a pixel for anti-aliasing. A model bubble's own box edge is its outline: a piece lying along it
    (`ALONG` of it within `EDGE` px) is left out, with the ring round it; None too when that leaves too little. A long
    dash the reading took into the box (`TextRegion.dashes`) is a stroke whatever its ring (`_dashes_in`), followed
    whole within its ring (`_within_ring`), and never the outline."""
    x0, y0, x1, y1 = box_of(image, region)
    scale = pagescale.of(region)
    gray = cv2.cvtColor(image[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY)
    inner, strokes = ringed(gray, scale=scale)
    negative = None
    if region.dark:  # light lettering ringed by dark: the same test on the negative
        dark_inner, negative = ringed(255 - gray, scale=scale)
        inner = inner | dark_inner
    dashes = _dashes_in(gray, region, x0, y0)
    if dashes is not None:  # (light lettering's: light, on the negative, as the reading found them)
        if negative is not None:
            dashes = _within_ring(255 - gray, dashes)
            negative = negative | dashes
            inner = inner | with_ring(255 - gray, dashes, scale)
        else:
            dashes = _within_ring(gray, dashes)
            strokes = strokes | dashes
            inner = inner | with_ring(gray, dashes, scale)
    if inner.sum() < MIN_MASK * inner.size:
        return None
    ox0, oy0, ox1, oy1 = around(image, (x0, y0, x1, y1), scale)
    near = cv2.cvtColor(image[oy0:oy1, ox0:ox1], cv2.COLOR_RGB2GRAY)
    mask = np.zeros(near.shape, bool)
    limit = max(PIECE * scale, WIDE_GLYPH * min(x1 - x0, y1 - y0))
    for flip, found in ((False, strokes), (True, negative)):
        if found is None:
            continue
        level = 255 - near if flip else near
        taken = np.zeros(mask.shape, bool)
        taken[y0 - oy0:y1 - oy0, x0 - ox0:x1 - ox0] = found
        ink = level < DARK
        n, labels, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
        go_on = np.zeros(n, bool)
        go_on[np.unique(labels[taken & ink])] = True
        go_on[0] = False
        go_on &= np.maximum(stats[:, 2], stats[:, 3]) <= limit
        mask |= with_ring(level, taken | go_on[labels], scale)
    grow = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * GROW + 1,) * 2)
    mask = cv2.dilate(cv2.dilate(mask.astype(np.uint8), np.ones((3, 3), np.uint8)), grow) > 0  # (within `around`)
    if region.from_model and region.kind in ("bubble", "dark-bubble"):
        dark = (near > 255 - DARK) if region.dark else (near < DARK)
        n, labels = cv2.connectedComponents(dark.astype(np.uint8), connectivity=8)  # the dark pieces round the box
        border = np.ones(mask.shape, bool)
        bx0, by0, bx1, by1 = region.x0 - ox0, region.y0 - oy0, region.x1 - ox0, region.y1 - oy0
        edge = pagescale.px(EDGE, scale)
        border[max(0, by0 + edge):max(0, by1 - edge), max(0, bx0 + edge):max(0, bx1 - edge)] = False
        on_border = np.bincount(labels[border & dark].ravel(), minlength=n)
        every = np.bincount(labels.ravel(), minlength=n)
        along = on_border >= ALONG * np.maximum(1, every)  # a piece lying mostly in the band is the outline's
        along[0] = False
        own = _dashes_in(near, region, ox0, oy0)  # (a dash past the box lies in that band, and is the lettering's)
        if own is not None:
            along[np.unique(labels[own])] = False
        if along.any():  # it stays, and so does the ring round it
            outline = along[labels]
            mask &= ~(cv2.dilate(outline.astype(np.uint8), pagescale.disc(13, scale)) > 0)
        if mask.sum() < MIN_MASK * inner.size:
            return None
    full = np.zeros(image.shape[:2], bool)
    full[oy0:oy1, ox0:ox1] = mask
    return full


def plain_ground(image: np.ndarray, hole: np.ndarray, box: tuple[int, int, int, int] | None = None,
                 within: np.ndarray | None = None, scale: float = 1.0) -> bool:
    """Whether the ground right round the lettering's *hole* (bool, the page; `GROUND_BAND`), within *box* when given,
    is one colour or a smooth shading of it: a black or white panel, a flat tone, a gradient. There the hole is painted
    with that ground (`fill_ground`) and a model, which makes up a texture, would only blotch it. The erase gives no
    box: the hole holds the white ring of outlined lettering, so the band round it is the ground past the ring. (Within
    the lettering box, a box drawn round the strokes alone, the ring was all the ground there was: lettering on a
    drawing passed for lettering on white paper, and was painted white.) *within* (bool, the page): the band is taken
    there alone (a reader's rectangle: `drawn_on_art`). *scale*: the page's (`pagescale`), the band's width at it."""
    spread = ground_spread(image, hole, box, within, scale)
    return spread is not None and spread < GROUND_FIT


def dark_crossed(image: np.ndarray, region: TextRegion) -> bool:
    """Whether *region*, whose ring passed for flat (not `on_art`), is light lettering on a dark ground that the drawing
    crosses (`DARK_CROSSED`): the inpainting's, as `ArtEraser.erase` takes it. `Pipeline._erases_on_art` asks it."""
    if not (DARK_CROSSED and FLAT_RINGS and region.kind in DARK_ART_KINDS):
        return False
    full = art_mask(image, as_judged(region))
    if full is None:
        return False
    spread = ground_spread(image, full, scale=pagescale.of(region))
    return spread is not None and spread >= GROUND_FIT


def ground_spread(image: np.ndarray, hole: np.ndarray, box: tuple[int, int, int, int] | None = None,
                  within: np.ndarray | None = None, scale: float = 1.0) -> float | None:
    """How far the ground right round the lettering's *hole* is from a smooth shading (`plain_ground`, with the same
    arguments): the 90th percentile of its pixels' distance from the surface fitted to it (RGB); None where there is
    too little of it."""
    found = _ground(image, hole, box, within, scale)
    if found is None:
        return None
    crop, _part, band, surface = found
    off = np.sqrt(((crop[band].astype(np.float32) - surface[band]) ** 2).sum(axis=1))
    return float(np.percentile(off, 90))


def _ground(image: np.ndarray, hole: np.ndarray, box: tuple[int, int, int, int] | None,
            within: np.ndarray | None = None, scale: float = 1.0
            ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray] | None:
    """The part of the page round *hole* (`GROUND_BAND`, within *box*), the hole and the ground band in it (bool, and
    in *within* when given), and the smooth surface fitted to the band (`paper_surface`); None when there is too
    little of it."""
    # (the hole's box from its rows and columns: 0.12 ms on a page against 2 ms for `np.nonzero`, which took 12 ms a
    # page of the sample set)
    ys, xs = np.flatnonzero(hole.any(axis=1)), np.flatnonzero(hole.any(axis=0))
    if not xs.size:
        return None
    h, w = hole.shape[:2]
    pad = pagescale.px(GROUND_BAND, scale)
    x0, y0, x1, y1 = max(0, xs[0] - pad), max(0, ys[0] - pad), min(w, xs[-1] + 1 + pad), min(h, ys[-1] + 1 + pad)
    if box is not None:
        x0, y0, x1, y1 = max(x0, box[0]), max(y0, box[1]), min(x1, box[2]), min(y1, box[3])
        if x1 - x0 < 4 or y1 - y0 < 4:
            return None
    part = hole[y0:y1, x0:x1]
    band = (cv2.dilate(part.astype(np.uint8), pagescale.disc(GROUND_BAND, scale)) > 0) & ~part
    if within is not None:
        band &= within[y0:y1, x0:x1]
    if int(band.sum()) < 16:
        return None
    crop = image[y0:y1, x0:x1, :3]
    return crop, part, band, paper_surface(crop, band)


@analysis.timed("ground_fill")
def fill_ground(image: np.ndarray, hole: np.ndarray, box: tuple[int, int, int, int] | None = None,
                scale: float = 1.0) -> bool:
    """Paint *hole* (bool, the page) in place with its plain ground as `plain_ground` judged it (within *box*): the
    smooth surface fitted to the band right round it, so a gradient stays a gradient and the white ring of outlined
    lettering goes with its strokes. Whether it was painted."""
    found = _ground(image, hole, box, scale=scale)
    if found is None:
        return False
    crop, part, band, surface = found
    grain = _grain(image, hole, crop, part, band, surface, scale) if GROUND_GRAIN else None
    if grain is not None:
        surface = surface + grain
    crop[part] = np.clip(np.round(surface[part]), 0, 255).astype(np.uint8)
    return True


def _grain(image: np.ndarray, hole: np.ndarray, crop: np.ndarray, part: np.ndarray, band: np.ndarray,
           surface: np.ndarray, scale: float) -> np.ndarray | None:
    """The grain `fill_ground` puts back on the surface it paints the hole *part* of *crop* with (float32 RGB, *crop*'s
    size, the hole's pixels alone set): the ground's own residual past the *surface*, of its pixels that fit the
    surface (`GROUND_FIT`: not the 10 % of the band a line of the drawing may take), copied by the repeats where it
    repeats (`tone_shifts`, at `GRAIN_LEAST` of contrast) within the crop, else each pixel's from a pixel of the band
    picked at random (seeded by the hole: the same hole, the same grain); None where the band has less grain than
    `GRAIN_LEAST` (RMS, grey levels): a flat ground."""
    residual = crop[..., :3].astype(np.float32) - surface
    fits = np.sqrt((residual ** 2).sum(axis=2)) < GROUND_FIT
    pool = band & fits
    if int(pool.sum()) < 16 or float(np.sqrt((residual[pool].mean(axis=1) ** 2).mean())) < GRAIN_LEAST:
        return None
    out = np.zeros_like(residual)
    found = tone_shifts(image, hole, scale, GRAIN_LEAST)
    if found is not None:
        taken = _closed(part)
        source = fits & ~(cv2.dilate(taken.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
        painted = _paint_from(residual, source, taken, found[1])
        if painted is not None:
            out[part] = painted[part]
            return out
    ys, xs = np.nonzero(part)
    pixels = residual[pool]
    pick = np.random.default_rng(int(ys.size) * 7919 + int(ys[0]) * 31 + int(xs[0])).integers(0, len(pixels), ys.size)
    out[ys, xs] = pixels[pick]
    return out


@analysis.timed("tone_look")
def tone_shifts(image: np.ndarray, hole: np.ndarray, scale: float = 1.0, contrast: float = TONE_CONTRAST
                ) -> tuple[tuple[int, int, int, int], list[tuple[int, int]]] | None:
    """The shifts at which the ground round *hole* (bool, the page) repeats itself, as (the window looked at, the
    shifts (dy, dx) nearest first), when that ground is a pattern that repeats - a screentone's dots, a hatching's
    lines; None otherwise. Measured on the ground within `TONE_BAND` px of the hole (at the page's *scale*), the hole
    and a pixel round it left out: its normalised autocorrelation. A pattern repeats where it climbs back to
    `TONE_REPEAT` at a shift of at least `TONE_LEAST` px after falling under `TONE_DIP` on the way there (a dot's
    width; a drawing's smooth parts correlate at a short shift too, but never fall and climb back); the shifts taken
    are those it repeats at, `TONE_SHIFTS` at the most. What the hole encloses (`_closed`) is no ground. With
    `TONE_SHADE` the ground's shade is taken out first (`TONE_DETREND`: a gradient correlates at every short shift
    and hid the dips) and the pixels far off its pattern are left out (`TONE_OUTLIER`: a line of the drawing in the
    band, whose shifts along itself were all the repeats found). *contrast*: the least RMS of the pattern
    (`TONE_CONTRAST`; `fill_ground`'s grain asks with less)."""
    ys, xs = np.nonzero(hole)
    if not xs.size:
        return None
    h, w = hole.shape[:2]
    band = pagescale.px(TONE_BAND, scale)
    x0, y0 = max(0, int(xs.min()) - band), max(0, int(ys.min()) - band)
    x1, y1 = min(w, int(xs.max()) + 1 + band), min(h, int(ys.max()) + 1 + band)
    if (x1 - x0) * (y1 - y0) > TONE_MOST_PX:
        analysis.count("tone_look.too_large")
        return None  # (LaMa, or the fill past it, takes so large a hole)
    part = _closed(hole[y0:y1, x0:x1])
    near = cv2.dilate(part.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    ground = ~near & (cv2.dilate(part.astype(np.uint8), pagescale.disc(2 * band + 1, 1.0)) > 0)
    if int(ground.sum()) < TONE_GROUND:
        return None
    gray = cv2.cvtColor(np.ascontiguousarray(image[y0:y1, x0:x1, :3]), cv2.COLOR_RGB2GRAY).astype(np.float64)
    if TONE_SHADE:  # the pattern alone: the shade taken out, and what is far off the pattern left out of the ground
        z, ground = _pattern_of(gray, ground, scale, contrast)
        if int(ground.sum()) < TONE_GROUND:
            return None
        m = ground.astype(np.float64)
        z = (z - float(z[ground].mean())) * m
    else:
        m = ground.astype(np.float64)
        z = (gray - float(gray[ground].mean())) * m
    if float(np.sqrt((z[ground] ** 2).mean())) < contrast:
        return None  # an even ground: no pattern to repeat
    hh, ww = part.shape
    size = (2 * hh, 2 * ww)
    fz, fm, fq = np.fft.rfft2(z, size), np.fft.rfft2(m, size), np.fft.rfft2(z * z, size)
    # sums over the pixels p of the ground whose p + d lies on the ground too, for every shift d
    cross = np.fft.irfft2(np.conj(fz) * fz, size)
    there = np.fft.irfft2(np.conj(fm) * fq, size)  # the energy at p + d
    here = np.fft.irfft2(np.conj(fq) * fm, size)  # the energy at p
    count = np.fft.irfft2(np.conj(fm) * fm, size)
    least_overlap = max(TONE_OVERLAP, TONE_OVERLAP_SHARE * float(ground.sum()))
    ncc = np.where((count > least_overlap) & (here > 1e-6) & (there > 1e-6),
                   cross / np.sqrt(np.maximum(here * there, 1e-12)), -1.0)
    ncc = np.fft.fftshift(ncc)  # shift (0, 0) at (hh, ww)
    least = max(2.0, TONE_LEAST * scale)
    dy, dx = np.mgrid[-hh:hh, -ww:ww]
    far = np.hypot(dy, dx)
    if TONE_SHADE and _too_fine(ncc, far, hh, ww, least):
        analysis.count("tone_look.too_fine")
        return None
    peak = (ncc >= TONE_REPEAT) & (far >= least) & (far <= TONE_PITCH * max(scale, 0.5))
    if not peak.any():
        return None
    # one such shift must lie past a dip: the pattern falls off between its repeats (a hatching's lines do not along
    # themselves, only across)
    k = np.flatnonzero(peak.ravel())
    k = k[np.argsort(far.ravel()[k], kind="stable")][:TONE_PEAKS]

    def dips(at: int) -> bool:
        by, bx = int(dy.ravel()[at]), int(dx.ravel()[at])
        steps = int(max(abs(by), abs(bx)))
        path = [ncc[hh + round(by * t / steps), ww + round(bx * t / steps)] for t in range(1, steps)]
        return bool(path) and min(path) <= TONE_DIP

    if not any(dips(int(at)) for at in k):
        return None
    good = (ncc >= TONE_REPEAT) & (far >= least)
    order = np.argsort(far[good], kind="stable")[:TONE_SHIFTS]
    shifts = list(zip(dy[good][order].tolist(), dx[good][order].tolist()))
    return (x0, y0, x1, y1), shifts


def _pattern_of(gray: np.ndarray, ground: np.ndarray, scale: float, contrast: float) -> tuple[np.ndarray, np.ndarray]:
    """The pattern of the ground *ground* (bool) of the grey window *gray* (float64), as (the grey less its shade -
    the ground blurred alone at `TONE_DETREND` px -, the ground less what lies far off that pattern). Far off: a piece
    more than `TONE_OUTLIER` MADs (or *contrast*) off the shade and longer than `TONE_PITCH` px (at the page's
    *scale*), grown by `TONE_OUTLIER_GROW`: a line of the drawing, a panel's border, the white beyond it. A dot of a
    sparse tone is far off too but short, and stays."""
    z = gray - _smooth_into(gray.astype(np.float32), ground, TONE_DETREND * scale, ground).astype(np.float64)
    spread = 1.4826 * float(np.median(np.abs(z[ground]))) if ground.any() else 0.0
    off = ground & (np.abs(z) > max(TONE_OUTLIER * spread, contrast))
    _n, labels, stats, _ = cv2.connectedComponentsWithStats(off.astype(np.uint8), connectivity=8)
    long = np.maximum(stats[:, 2], stats[:, 3]) > TONE_PITCH * max(scale, 0.5)
    long[0] = False
    off = long[labels]
    if not off.any():
        return z, ground
    grow = 2 * pagescale.px(TONE_OUTLIER_GROW, scale) + 1
    ground = ground & ~(cv2.dilate(off.astype(np.uint8), np.ones((grow, grow), np.uint8)) > 0)
    if not ground.any():
        return z, ground
    return gray - _smooth_into(gray.astype(np.float32), ground, TONE_DETREND * scale, ground).astype(np.float64), ground


def _too_fine(ncc: np.ndarray, far: np.ndarray, hh: int, ww: int, least: float) -> bool:
    """Whether the pattern whose normalised autocorrelation *ncc* is (shift (0, 0) at (*hh*, *ww*), *far* each shift's
    length) repeats nearer than *least* px: climbs back to `TONE_FINE` at a shift that short after falling under
    `TONE_DIP` on the straight way there (a hatching's lines do not fall along themselves; a shift one pixel each way
    has no way to judge and is passed over). A tone as fine as the page's pixels (on a sample page at 1170 px a dot
    tone every other pixel, `TONE_LEAST` being 3 px), whose repeats further off are only the beats of its moire: with
    the shade taken out they reached `TONE_REPEAT` along a column and the fill copied each column of the hole down from
    its top, stripes and blocks where LaMa had left the sky clean."""
    r = int(math.ceil(least))
    for y in range(-r, r + 1):
        for x in range(-r, r + 1):
            steps = max(abs(y), abs(x))
            if steps < 2 or not far[hh + y, ww + x] < least or ncc[hh + y, ww + x] < TONE_FINE:
                continue
            way = [ncc[hh + round(y * t / steps), ww + round(x * t / steps)] for t in range(1, steps)]
            if min(way) <= TONE_DIP:
                return True
    return False


def _closed(hole: np.ndarray) -> np.ndarray:
    """*hole* (bool) with what it encloses: the counters of its glyphs (the white inside a ringed glyph's loops)."""
    return fill_holes(hole.astype(np.uint8) * 255) > 0


@analysis.timed("tone_fill")
def fill_tone(image: np.ndarray, hole: np.ndarray, scale: float = 1.0) -> bool:
    """Paint *hole* (bool, the page) in place from the pattern round it, when that ground repeats itself
    (`tone_shifts`): each pixel of the hole takes the pixel at the nearest shift the pattern repeats at that is ground
    or already painted (from the hole's edge inwards: the nearest `TONE_NEAR` shifts again and again, then the
    others), so a screentone's dots go on through where the lettering was. LaMa made rows of stripes of a dot tone
    round lettering with a white ring, a rectangle of it clearly seen at every size. The hole is taken `TONE_GROW` px
    wider (the ring's anti-aliasing, lighter than the tone, is no ground of it), with what it encloses (the counters of
    ringed glyphs, white like their ring). Whether all of it was painted (nothing is painted otherwise).

    Where the ground's shade or contrast changes across its band (`TONE_SHADED`, `TONE_SPREAD`: a toned sky darker at
    the top, a tone fading into a white cloud), the pixels copied carried the shade of where they came from - the hole
    painted from its top edge down and from its foot up met in a step, and the white of a cloud below was copied up
    into the tone as a block -, so there the ground is split into its shade and its pattern (`_shade_and_pattern`) and
    the pattern alone is copied, as it was where it came from, scaled to that place's contrast and put back to the
    contrast fitted where it goes, onto the shade fitted there: the dots go on and the shade and contrast follow the
    ground round the hole (no dots in the part of the hole beside the cloud). A part of the ground with less than
    `TONE_TEXTURED` of the band's median contrast is copied from only where nothing else reaches."""
    grown = cv2.dilate(hole.astype(np.uint8), np.ones((2 * TONE_GROW + 1,) * 2, np.uint8)) > 0
    found = tone_shifts(image, grown, scale)
    if found is None:
        return False
    (x0, y0, x1, y1), shifts = found
    part = image[y0:y1, x0:x1]
    taken = _closed(grown[y0:y1, x0:x1])
    source = ~(cv2.dilate(taken.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    split = _shade_and_pattern(part, source, taken, shifts, scale) if TONE_SHADE else None
    if split is None:  # an even tone: its pixels copied as they are
        painted = _paint_from(part, source, taken, shifts)
        if painted is None:
            return False
        part[taken] = painted[taken]
        return True
    shade, pattern, contrast, textured = split
    unit = pattern / np.maximum(contrast, 1.0)[..., None]  # (the pattern at the contrast of one)
    painted = _paint_from(unit, textured, taken, shifts, source)
    if painted is None:
        return False
    filled = shade + painted * contrast[..., None]
    part[taken] = np.clip(np.round(filled[taken]), 0, 255).astype(np.uint8)
    return True


def _paint_from(values: np.ndarray, source: np.ndarray, taken: np.ndarray, shifts: list[tuple[int, int]],
                then: np.ndarray | None = None) -> np.ndarray | None:
    """*values* (a window's, any dtype, a channel axis or none) with *taken* (bool) painted from them: each pixel takes
    the value at the nearest of *shifts* (dy, dx) whose pixel is *source* or already painted, from the edge of what is
    taken inwards (the nearest `TONE_NEAR` shifts again and again, `TONE_ROUNDS` times at the most, then the others);
    what that leaves, from *then* as well (bool: the pixels painted from only where nothing else reaches). None when
    some of *taken* is left."""
    painted = values.copy()
    hh, ww = taken.shape
    ys, xs = np.nonzero(taken)
    for allowed in (source, then):
        if allowed is None or not ys.size:
            continue
        allowed = allowed.copy()
        if allowed is not source:
            allowed |= source | (taken & ~_left(taken, ys, xs))

        def paint(sy: int, sx: int) -> bool:
            nonlocal ys, xs
            py, px_ = ys + sy, xs + sx
            ok = (py >= 0) & (py < hh) & (px_ >= 0) & (px_ < ww)
            ok[ok] = allowed[py[ok], px_[ok]]
            if not ok.any():
                return False
            painted[ys[ok], xs[ok]] = painted[py[ok], px_[ok]]
            allowed[ys[ok], xs[ok]] = True
            ys, xs = ys[~ok], xs[~ok]
            return True

        rounds = 0
        while ys.size and rounds < TONE_ROUNDS and any([paint(sy, sx) for sy, sx in shifts[:TONE_NEAR]]):
            rounds += 1
        for sy, sx in shifts[TONE_NEAR:]:
            if not ys.size:
                break
            paint(sy, sx)
    return None if ys.size else painted


def _left(taken: np.ndarray, ys: np.ndarray, xs: np.ndarray) -> np.ndarray:
    """The pixels (*ys*, *xs*) of *taken*'s shape as a mask: what is left to paint."""
    left = np.zeros(taken.shape, bool)
    left[ys, xs] = True
    return left


def _smooth_into(values: np.ndarray, weight: np.ndarray, sigma: float, where: np.ndarray | None = None,
                 slope: bool = False) -> np.ndarray:
    """*values* (float32, a channel axis or none) blurred over the pixels of *weight* (bool) alone, a normalised
    Gaussian of *sigma* px: each pixel the weighted mean of those round it. A pixel with less than `TONE_SHADE_REACH` of
    a full disc of them under it is taken at twice the sigma, and so on, until every pixel (or every one of *where*)
    has its value: the hole's middle from all round it. With *slope* each pixel gets the plane fitted round it in place
    of the mean (`_plane`), kept within the range the ground's own blur has: a shade climbing across a hole is carried
    on into it rather than taken as the mean of its nearer edge."""
    w = weight.astype(np.float32)
    data = values * (w[..., None] if values.ndim == 3 else w)
    out = np.zeros_like(values)
    todo = np.ones(weight.shape, bool) if where is None else where.copy()
    s = max(0.5, float(sigma))

    def mean(total: np.ndarray, mass: np.ndarray) -> np.ndarray:
        return total / np.maximum(mass, 1e-9)[..., None] if total.ndim == 3 else total / np.maximum(mass, 1e-9)

    if slope:
        # the blur kept where the ground fills `TONE_SHADE_FULL` of the disc round a pixel (its mean lies on the pixel,
        # the pattern averaged out); everything else from planes fitted to that blur (smooth, so no slope is the
        # pattern's), from as wide round as reaches it
        mass = _blur(w, s)
        level = mean(_blur(data, s), mass).astype(np.float32)
        support = (weight > 0) & (mass >= TONE_SHADE_FULL)
        if support.any():
            seen = level[support]
            span = (seen.min(axis=0), seen.max(axis=0))  # the planes kept within the range the blur has
            out[support] = level[support]
            todo &= ~support
            values, w = level, support.astype(np.float32)
            data = values * (w[..., None] if values.ndim == 3 else w)
        else:
            slope = False
    while todo.any():
        mass = _blur(w, s)
        reached = todo & (mass > TONE_SHADE_REACH)
        last = s > 2 * max(weight.shape)
        if last:
            reached = todo & (mass > 1e-9)
        if reached.any():
            flat = np.clip(_plane(values, w, s), span[0], span[1]) if slope else mean(_blur(data, s), mass)
            out[reached] = flat[reached]
            todo &= ~reached
        if last:
            break
        s *= 2.0
    return out


def _plane(values: np.ndarray, w: np.ndarray, sigma: float) -> np.ndarray:
    """*values* (float32, a channel axis or none) over the weights *w* fitted at every pixel with a plane (a level and a
    slope each way), the weights those of a Gaussian of *sigma* px round the pixel: first-order normalised convolution.
    Where the ground lies on one side of a pixel alone (the edge of a hole), its blur gives that side's mean, which lies
    a sigma or two off and is as far wrong as the shade climbs over that; the plane carries the climb on to the pixel. A
    slope with little ground spread along it is drawn back to none (`TONE_SHADE_RIDGE`). A wide sigma is fitted on the
    picture made smaller by half the sigma, as `_blur`."""
    h, wd = w.shape
    f = sigma / 2.0 if sigma > 4.0 else 1.0
    chans = values if values.ndim == 3 else values[..., None]
    if f > 1.0:
        size = (max(1, int(round(wd / f))), max(1, int(round(h / f))))
        ws = cv2.resize(w, size, interpolation=cv2.INTER_AREA).astype(np.float64)
        vs = cv2.resize(np.ascontiguousarray(chans * w[..., None]), size, interpolation=cv2.INTER_AREA)
        vs = (vs if vs.ndim == 3 else vs[..., None]).astype(np.float64)
        sg = sigma / f
    else:
        ws, vs, sg = w.astype(np.float64), (chans * w[..., None]).astype(np.float64), float(sigma)
    yy, xx = np.mgrid[0:ws.shape[0], 0:ws.shape[1]].astype(np.float64) / sg  # in sigmas, round each pixel below

    def blur(a: np.ndarray) -> np.ndarray:
        return cv2.GaussianBlur(a, (0, 0), sg)

    m0, mx, my = blur(ws), blur(ws * xx), blur(ws * yy)
    mxx = blur(ws * xx * xx) - 2 * xx * mx + xx * xx * m0
    myy = blur(ws * yy * yy) - 2 * yy * my + yy * yy * m0
    mxy = blur(ws * xx * yy) - xx * my - yy * mx + xx * yy * m0
    mx, my = mx - xx * m0, my - yy * m0
    ridge = TONE_SHADE_RIDGE * m0
    a11, a22 = mxx + ridge, myy + ridge
    # the level of the plane by Cramer's rule: the 3x3 system [m0 mx my; mx a11 mxy; my mxy a22] (level, slopes)
    c0 = a11 * a22 - mxy * mxy
    c1 = mxy * my - mx * a22
    c2 = mx * mxy - a11 * my
    det = m0 * c0 + mx * c1 + my * c2
    good = np.abs(det) > 1e-12
    fit = np.zeros(vs.shape, np.float64)
    for c in range(vs.shape[2]):
        b0 = blur(vs[..., c])
        bx = blur(vs[..., c] * xx) - xx * b0
        by = blur(vs[..., c] * yy) - yy * b0
        level = b0 * c0 + bx * c1 + by * c2
        fit[..., c] = np.where(good, level / np.where(good, det, 1.0), b0 / np.maximum(m0, 1e-12))
    if f > 1.0:
        fit = cv2.resize(fit, (wd, h), interpolation=cv2.INTER_LINEAR)
        fit = fit if fit.ndim == 3 else fit[..., None]
    fit = fit.astype(np.float32)
    return fit if values.ndim == 3 else fit[..., 0]


def _blur(values: np.ndarray, sigma: float) -> np.ndarray:
    """A Gaussian blur of *sigma* px (float32, a channel axis or none); a wide one taken on the picture made smaller
    by half the sigma and brought back (a smooth result either way, in a fraction of the time)."""
    if sigma <= 4.0:
        return cv2.GaussianBlur(values, (0, 0), sigma)
    h, w = values.shape[:2]
    f = sigma / 2.0
    small = cv2.resize(values, (max(1, int(round(w / f))), max(1, int(round(h / f)))), interpolation=cv2.INTER_AREA)
    out = cv2.resize(cv2.GaussianBlur(small, (0, 0), 2.0), (w, h), interpolation=cv2.INTER_LINEAR)
    return out[..., None] if values.ndim == 3 and out.ndim == 2 else out


_CROSS = np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]], np.float32) / 4


def _membrane(values: np.ndarray, known: np.ndarray) -> np.ndarray:
    """*values* (float32, a channel axis or none) with every pixel not *known* (bool) set to the smooth surface the
    known ones hold: each the mean of its four neighbours (Laplace's equation, the edges of the picture free), solved
    coarse to fine - the known values summed by blocks of two by two, the half-size picture solved so, and its surface
    made twice as large, `MEMBRANE_ROUNDS` rounds of the neighbours' mean from there. A shade across a hole is carried
    on through it as it climbs (a plane nearly stays a plane: within half a grey level for a shade that climbs a level
    every 2 px across a hole 80 px wide) and never past the values round it: no step at the hole's edge where the
    ground beside it fades into a cloud (the plane fitted there, `_plane`, went on darkening into the hole)."""
    v = np.ascontiguousarray(values, np.float32)
    if known.all() or not known.any():
        return v
    h, w = known.shape
    k = known.astype(np.float32)
    weighted = v * (k[..., None] if v.ndim == 3 else k)
    if max(h, w) > 4:
        h2, w2 = (h + 1) // 2, (w + 1) // 2
        pad = ((0, 2 * h2 - h), (0, 2 * w2 - w)) + (((0, 0),) if v.ndim == 3 else ())
        ks = np.pad(k, pad[:2]).reshape(h2, 2, w2, 2).sum(axis=(1, 3))
        vs = np.pad(weighted, pad).reshape((h2, 2, w2, 2) + v.shape[2:]).sum(axis=(1, 3))
        coarse_known = ks > 0
        coarse = vs / np.maximum(ks, 1e-9)[..., None] if v.ndim == 3 else vs / np.maximum(ks, 1e-9)
        coarse = _membrane(coarse.astype(np.float32), coarse_known)
        start = cv2.resize(coarse, (2 * w2, 2 * h2), interpolation=cv2.INTER_LINEAR)[:h, :w]
        start = start.reshape(v.shape)
        rounds = MEMBRANE_ROUNDS
    else:
        start = np.broadcast_to(weighted.sum(axis=(0, 1)) / k.sum(), v.shape).astype(np.float32)
        rounds = 4 * (h + w)
    u = np.where(known[..., None] if v.ndim == 3 else known, v, start).astype(np.float32)
    free = ~known
    for _ in range(rounds):
        mean = cv2.filter2D(u, -1, _CROSS, borderType=cv2.BORDER_REPLICATE).reshape(v.shape)
        u[free] = mean[free]
    return u


def _shade_and_pattern(part: np.ndarray, ground: np.ndarray, taken: np.ndarray, shifts: list[tuple[int, int]],
                       scale: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray] | None:
    """The ground *ground* (bool) of the window *part* split for `fill_tone`, where its shade or contrast changes
    across the band round the hole *taken*: (its shade over the whole window, the hole too - the ground blurred alone at
    `TONE_SHADE_SIGMA` of the nearest repeat, and planes fitted to that blur where the ground does not fill the disc,
    from wider round where the hole is deeper, `_smooth_into` with its slope -, the pattern left over (*part* less the
    shade), the pattern's local contrast over the window (its RMS over the channels, blurred alone at twice the sigma),
    and the ground painted from first - all but the parts whose own pixels, a repeat round each, span less than
    `TONE_TEXTURED` of the band's median range). None for an even tone (less than `TONE_SHADED` grey levels, and less
    than `TONE_SHADED_SHARE` of its median contrast, of shade between the band's 5th and 95th percentile, and its
    contrast within `TONE_SPREAD` times), which is copied as it is. Where the band holds the other ground
    (`TONE_PLAIN_SHARE` of it), each pixel takes the shade and contrast fitted on the ground nearest to it alone."""
    near = float(np.hypot(*shifts[0])) if shifts else 4.0
    sigma = max(1.5 * min(1.0, scale), TONE_SHADE_SIGMA * near)
    rgb = part[..., :3].astype(np.float32)
    shade = _smooth_into(rgb, ground, sigma, slope=True)
    pattern = rgb - shade
    contrast = np.sqrt(np.maximum(_smooth_into((pattern ** 2).mean(axis=2), ground, 2 * sigma), 0.0))
    band = ground & (cv2.dilate(taken.astype(np.uint8), pagescale.disc(2 * pagescale.px(GROUND_BAND, scale) + 1, 1.0))
                     > 0)
    if int(band.sum()) < 16:
        band = ground
    grey = shade[band].mean(axis=1)
    lo, hi = np.percentile(grey, [5, 95])
    c10, c50, c90 = np.percentile(contrast[band], [10, 50, 90])
    if hi - lo < max(TONE_SHADED, TONE_SHADED_SHARE * c50) and c90 < TONE_SPREAD * max(c10, 1.0):
        return None
    # textured: the ground whose own pixels, a repeat round each, span the pattern's range (a blurred contrast reached
    # past the tone's edge into the white beside it)
    grey_px = rgb.mean(axis=2)
    k = np.ones((2 * int(round(near / 2)) + 1,) * 2, np.uint8)
    span = (cv2.dilate(np.where(ground, grey_px, 0.0).astype(np.float32), k)
            - cv2.erode(np.where(ground, grey_px, 255.0).astype(np.float32), k))
    textured = ground & (span >= TONE_TEXTURED * float(np.median(span[band])))
    plain = ground & ~textured
    if int((band & plain).sum()) >= TONE_PLAIN_SHARE * int(band.sum()) and (band & textured).any():
        # two grounds (a tone and a white cloud): each pixel of the window takes the shade and contrast of the ground
        # nearest to it, each ground's own, so the boundary goes on through the hole and neither is blurred into the
        # other (the cloud's white was a grey haze under the tone)
        _d, labels = cv2.distanceTransformWithLabels((~ground).astype(np.uint8), cv2.DIST_L2, 5,
                                                     labelType=cv2.DIST_LABEL_PIXEL)
        side = textured.ravel()[np.flatnonzero(ground.ravel())][np.maximum(labels, 1) - 1]
        for own, where in ((textured, side), (plain, ~side)):
            s = _smooth_into(rgb, own, sigma, where, slope=True)
            shade[where] = s[where]
            pattern = rgb - shade
            c = np.sqrt(np.maximum(_smooth_into((pattern ** 2).mean(axis=2), own, 2 * sigma, where), 0.0))
            contrast[where] = c[where]
        pattern = rgb - shade
    return shade, pattern, contrast, textured


@analysis.timed("fine_fill")
def fill_fine(image: np.ndarray, hole: np.ndarray, scale: float = 1.0, glyphs: np.ndarray | None = None,
              whole: np.ndarray | None = None) -> bool:
    """Paint *hole* (bool, the page) in place with the shade and the grain of the tone round it, where the tone fill
    cannot copy that tone (`fill_tone`: too fine, `_too_fine`, or seen too small to repeat): `tone_erase`, with no
    inpainting model. The tone's shade is its blur on the tone alone, carried into the hole as a membrane
    (`_shade_over`, `_membrane`), and its pattern (the tone less its shade, at the contrast of one: the contrast its
    RMS, carried in the same way and held to the band's upper quartile) is put back on it as a grain with the tone's
    own fineness and values (`_grain_like`: seeded by the hole, the same hole the same grain). Where a plain ground
    lies beside the tone (a white cloud, `_fine_grounds`) it has a shade of its own, and each pixel of the hole takes
    the two in the share of the tone round it (`_tone_share`): the cloud's edge goes on through the hole as a soft,
    lumpy line, the cloud stays white and the tone toned. The hole is taken as `fill_tone` takes it (`TONE_GROW`
    wider, with what it encloses). Whether it was painted (nothing is painted otherwise: too large a window,
    `TONE_MOST_PX`, or no tone to paint with or a drawing round the hole or run across it, `_fine_grounds`; *glyphs*,
    the page's glyph boxes of the reading, `_glyphs`, or None, tell the lettering's strokes from the drawing's
    lines). *whole* (bool, the page, or None): the hole the inpainting model would fill instead, of which *hole* is the
    lettering's pieces (`_lettering_pieces`) - given, the hole is painted only where the fill is surely as good as the
    model (`_unsure`), and nothing is painted otherwise."""
    grown = cv2.dilate(hole.astype(np.uint8), np.ones((2 * TONE_GROW + 1,) * 2, np.uint8)) > 0
    ys, xs = np.nonzero(grown if whole is None else grown | whole)  # (the window holds what the model would fill)
    if not xs.size:
        return False
    h, w = grown.shape
    pad = pagescale.px(TONE_BAND, scale)
    x0, y0 = max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad)
    x1, y1 = min(w, int(xs.max()) + 1 + pad), min(h, int(ys.max()) + 1 + pad)
    if (x1 - x0) * (y1 - y0) > TONE_MOST_PX:
        analysis.count("fine_fill.too_large")
        return False
    part = image[y0:y1, x0:x1]
    taken = _closed(grown[y0:y1, x0:x1])
    found = _fine_grounds(part, taken, scale, None if glyphs is None else glyphs[y0:y1, x0:x1])
    if found is None:
        return False
    tone, plain, band, rim = found
    if whole is not None:
        why = _unsure(part, taken, whole[y0:y1, x0:x1], None if glyphs is None else glyphs[y0:y1, x0:x1], tone, plain,
                      scale)
        if why:
            analysis.count(f"fine_fill.unsure.{why}")
            return False
    rgb = part[..., :3].astype(np.float32)
    sigma = max(1.5 * min(1.0, scale), 2.0 * TONE_SHADE_SIGMA)  # (the tone's repeat taken as two pixels: too fine)
    shade = _shade_over(rgb, tone, sigma)
    pattern = rgb - shade
    # the contrast and the grain taken off the tone's edges (beside the cloud, a line: its shade's step is no grain),
    # the contrast held to the band's upper quartile (what is left of a line's blur made a rougher patch)
    core = cv2.erode(tone.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    core = core if (core & band).any() else tone
    contrast = np.sqrt(np.maximum(_shade_over((pattern ** 2).mean(axis=2), core, 2 * sigma), 0.0))
    contrast = np.minimum(contrast, float(np.percentile(contrast[band & core], 75)))
    unit = pattern / np.maximum(contrast, 1.0)[..., None]
    pool = core & (np.abs(unit).max(axis=2) < FINE_GRAIN)
    if not pool.any():
        pool = core
    filled = shade + _grain_like(unit, pool, taken, scale, sigma) * contrast[..., None]
    if plain.any():
        share = _tone_share(tone | (rim & ~plain), plain, taken, sigma, scale)[..., None]
        filled = share * filled + (1.0 - share) * _shade_over(rgb, plain, sigma)
    part[taken] = np.clip(np.round(filled[taken]), 0, 255).astype(np.uint8)
    return True


def _unsure(part: np.ndarray, taken: np.ndarray, whole: np.ndarray, glyphs: np.ndarray | None, tone: np.ndarray,
            plain: np.ndarray, scale: float) -> str:
    """Why `fill_fine` is not surely as good as the inpainting model on the hole *taken* (bool) of the window *part*,
    whose ground it found as *tone* and *plain* (`_fine_grounds`); "" where it is. The fill carries a shade, a grain and
    one edge; whatever else the hole or its band may hold is the model's: lettering the reading found no glyph of
    (*glyphs*, the window's glyph boxes, bool or None: what of the hole is lettering is not known - "no_glyphs"), a
    plain ground beside the tone (an edge, which the fill draws but cannot be sure of: beside a panel's border it left
    a notch - "two_grounds"), a line of the drawing within `FINE_SURE_CLEAR` px past the hole's fringe (a line the
    model would carry on, a border, hair - "lines_near"), a piece of the model's hole *whole* (bool, the window's) that
    holds no glyph and is no line running out of the hole (left as drawn: a glyph the reading missed, a ring's white -
    "left"), or a tone coarser than the eye passes over on the page (`_coarse_share` over `FINE_SURE_FINE`: the grain
    matches a tone's fineness, not a pattern one sees - "coarse"). A piece of *whole* that is a line running out of
    the hole (a bubble's outline its lettering box took in) stays as drawn, where the model smudged it."""
    if glyphs is None or not glyphs.any():
        return "no_glyphs"
    if plain.any():
        return "two_grounds"
    grey = cv2.cvtColor(np.ascontiguousarray(part[..., :3]), cv2.COLOR_RGB2GRAY)
    walls = _walls(grey, scale)
    fringe = cv2.dilate(taken.astype(np.uint8), pagescale.disc(2 * FINE_FRINGE + 1, scale)) > 0
    near = cv2.distanceTransform((~taken).astype(np.uint8), cv2.DIST_L2, 3) <= pagescale.px(FINE_SURE_CLEAR, scale)
    if (walls & near & ~fringe).any():
        return "lines_near"
    left = whole & ~taken
    if left.any():
        out = cv2.dilate(_closed(whole).astype(np.uint8), pagescale.disc(2 * FINE_FRINGE + 1, scale)) == 0
        n, pieces = cv2.connectedComponents(walls.astype(np.uint8), connectivity=8)
        running = np.bincount(pieces[out], minlength=n) > 0
        running[0] = False
        n, parts = cv2.connectedComponents(left.astype(np.uint8), connectivity=8)
        if n > 1 and not (np.bincount(parts[running[pieces]], minlength=n)[1:] > 0).all():
            return "left"
    if _coarse_share(grey, tone & near, scale) > FINE_SURE_FINE:  # (the tone round the hole, as the fill takes it)
        return "coarse"
    return ""


def _coarse_share(grey: np.ndarray, tone: np.ndarray, scale: float) -> float:
    """The share of the pattern of the tone *tone* (bool) of *grey* (uint8) - its shade at `TONE_DETREND` px taken
    out - that a blur of `FINE_SURE_BLUR` px leaves (where the blur's disc lies on the tone): near nought for a tone
    finer than the eye passes over on the page, which the grain of `fill_fine` matches; more for a coarser pattern,
    hatching, a texture of the drawing. 1.0 where too little of the tone is left to judge."""
    m = tone.astype(np.float32)
    g = grey.astype(np.float32)
    s = TONE_DETREND * scale
    shade = cv2.GaussianBlur(g * m, (0, 0), s) / np.maximum(cv2.GaussianBlur(m, (0, 0), s), 1e-3)
    z = (g - shade) * m
    b = FINE_SURE_BLUR * max(scale, 0.5)
    inner = tone & (cv2.GaussianBlur(m, (0, 0), b) > 0.95)
    if int(inner.sum()) < 64:
        return 1.0
    low = cv2.GaussianBlur(z, (0, 0), b)
    return float((low[inner] ** 2).mean() / max(float((z[inner] ** 2).mean()), 1e-6))


def _tone_share(tone: np.ndarray, plain: np.ndarray, taken: np.ndarray, sigma: float, scale: float = 1.0
                ) -> np.ndarray:
    """The tone's share of each pixel of `fill_fine`'s window where a plain ground (*plain*, bool) lies beside the tone
    (*tone*) round the hole *taken* (float32, 0 to 1): the tone's edge carried through the hole. Each pixel of either
    ground holds its own share (a thin strip of tone between the hole and a panel's border held none, and the cloud
    below reached up along the border as a white notch), blurred at `FINE_REACH` times the shade's *sigma*, carried
    into the hole as a membrane (`_shade_over`) and sharpened round a half (`FINE_EDGE`): the softness the membrane
    gives it kept (the share's edge made a pixel or two wide all along was a hard, smooth curve through a fluffy cloud,
    plainly cut). A cloud's edge is lumpy: smooth noise (`FINE_WOBBLE`, `FINE_WOBBLE_SIGMA`; none at the hole's own
    edge, all of it a blur in) is added to the share before it is sharpened. (How rough the edge round the hole is
    was no measure to go by: the band holds a few pixels of it, and a straight edge measured as rough as a cloud's.)"""
    share = _shade_over(tone.astype(np.float32), tone | plain, FINE_REACH * sigma, 0.0)
    if FINE_WOBBLE:
        reach = FINE_WOBBLE_SIGMA * max(scale, 0.5)
        noise = _blur(np.random.default_rng(_seed(taken) + 1).standard_normal(taken.shape).astype(np.float32), reach)
        depth = cv2.distanceTransform(taken.astype(np.uint8), cv2.DIST_L2, 3)
        share = share + FINE_WOBBLE * noise / max(float(noise.std()), 1e-6) * np.clip(depth / reach, 0.0, 1.0)
    return np.clip((share - 0.5) * FINE_EDGE + 0.5, 0.0, 1.0).astype(np.float32)


def _grain_like(unit: np.ndarray, pool: np.ndarray, taken: np.ndarray, scale: float = 1.0,
                shade_sigma: float = 2.0) -> np.ndarray:
    """A grain for the hole *taken* (bool) of a window like the tone's pattern *unit* (float32 RGB, at the contrast of
    one) on its pixels *pool* (bool), seeded by the hole (the same hole, the same grain): noise with the pattern's own
    autocorrelation (measured on the pool alone, within `FINE_CORR` px, tapered: its spectrum's amplitudes with phases
    at random), less its blur at twice *shade_sigma* (the shade's, which the grain is laid on), its values then put in
    the pool's order - each pixel of the hole takes the pool's pixel of the same rank, its colours too. A pool pixel
    picked at random for each pixel of the hole had the pattern's values but not its fineness: a tone of dots a pixel
    apart became a coarser sand, seen at three times. (float32 RGB, the window's size, the hole's pixels alone set.)"""
    h, w = taken.shape
    grain = np.zeros(unit.shape, np.float32)
    ty, tx = np.nonzero(taken)
    py, px_ = np.nonzero(pool)
    if not ty.size or not py.size:
        return grain
    rng = np.random.default_rng(_seed(taken))
    reach = min(pagescale.px(FINE_CORR, scale, 3), (min(h, w) - 1) // 2)
    z = unit.mean(axis=2).astype(np.float64)
    z = (z - float(z[pool].mean())) * pool
    size = (h + 2 * reach, w + 2 * reach)
    fz, fm = np.fft.rfft2(z, size), np.fft.rfft2(pool.astype(np.float64), size)
    cross = np.fft.irfft2(np.conj(fz) * fz, size)
    count = np.fft.irfft2(np.conj(fm) * fm, size)
    lags = np.arange(-reach, reach + 1)
    ly, lx = np.meshgrid(lags, lags, indexing="ij")
    seen = count[ly % size[0], lx % size[1]]
    corr = np.where(seen > 0.5, cross[ly % size[0], lx % size[1]] / np.maximum(seen, 1.0), 0.0)
    corr = corr / max(float(corr[reach, reach]), 1e-9)
    corr *= np.outer(1 - np.abs(lags) / (reach + 1), 1 - np.abs(lags) / (reach + 1))  # (a spectrum of no negatives)
    kernel = np.zeros((h, w))
    kernel[ly % h, lx % w] = corr
    amplitude = np.sqrt(np.maximum(np.fft.rfft2(kernel).real, 0.0))
    noise = np.fft.irfft2(np.fft.rfft2(rng.standard_normal((h, w))) * amplitude, (h, w)).astype(np.float32)
    # (its shade taken out: the taper leaves the spectrum a little of the shade's slow changes, and the grain's own
    # blotches showed over the shade, which is the shade fill's)
    noise = noise - _blur(noise, 2.0 * shade_sigma)
    rank = np.argsort(noise[ty, tx], kind="stable")
    order = np.argsort(unit[py, px_].mean(axis=1), kind="stable")
    pick = order[(np.arange(ty.size) * py.size) // ty.size]
    values = unit[py[pick], px_[pick]]
    # (on the shade, about nought: the pool leaves out a tone's darkest pixels with the ink's, and the grain lay a few
    # grey levels lighter than the tone)
    grain[ty[rank], tx[rank]] = values - values.mean(axis=0)
    return grain


def _seed(hole: np.ndarray) -> int:
    """A seed for what is made up at random for *hole* (bool, not empty): from its size and its first pixel, so the
    same hole gets the same grain on every run and every computer."""
    ys, xs = np.nonzero(hole)
    return int(ys.size) * 7919 + int(ys[0]) * 31 + int(xs[0])


def _shade_over(values: np.ndarray, own: np.ndarray, sigma: float, full: float = TONE_SHADE_FULL) -> np.ndarray:
    """*values* (float32, a channel axis or none) blurred over the pixels of *own* (bool) alone at *sigma* px (a
    normalised Gaussian), that blur kept where *own* fills *full* of the disc round a pixel and carried everywhere
    else as a membrane (`_membrane`): the shade of a ground over its window, its hole too."""
    w = own.astype(np.float32)
    mass = _blur(w, sigma)
    total = _blur(values * (w[..., None] if values.ndim == 3 else w), sigma)
    level = total / np.maximum(mass, 1e-9)[..., None] if values.ndim == 3 else total / np.maximum(mass, 1e-9)
    known = own & (mass >= full)
    return _membrane(level.astype(np.float32), known if known.any() else own)


def _fine_grounds(part: np.ndarray, taken: np.ndarray, scale: float, glyphs: np.ndarray | None = None
                  ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray] | None:
    """The grounds `fill_fine` paints the hole *taken* (bool) of the window *part* with, as (the tone, the plain ground
    beside it, the band right round the hole, the tone's rim: bool each), or None. Ground: what the hole sees - the
    pixels not walled off from it by the drawing's lines (`_walls`, and a pixel round them: the white cells of a drawn
    tower beside the lettering are no cloud; a tone's dark dots are no line) -, less the lines and the hole's fringe
    (`FINE_FRINGE`: what is left of a white ring). The plain ground: the ground flat round each pixel (two pixels each
    way within `FINE_FLAT` grey levels), the flat pieces that hold a piece at least `FINE_PLAIN` px square (a white of
    the drawing between its lines, a ring's residue, do not); the tone: the ground not flat, the pieces of it that hold
    an area of it (`FINE_WIDE`), as far as they lie within twice that of such an area. The rim: the pixels of the
    hole's fringe that are no line and not flat (a ring's residue is), as near such an area - the tone right beside
    the hole, where the ground between it and a panel's border is no wider than the fringe; the tone's share knew none
    of it there, and the cloud below was carried up along the border as a white notch. None where a line of the
    drawing runs into the hole from outside it (`FINE_CROSS`: a bubble's outline; a line on a glyph of the reading,
    *glyphs*: the window's glyph boxes, bool, or None, is the lettering's), where the band (`GROUND_BAND` round the
    hole) is less than `FINE_GROUND` ground (the drawing round it: no tone to carry on, and the hole likely holds some
    of it, which the fill cannot draw back) or its ground less than `FINE_TONE` such tone (a white ground, a line
    drawing on it: the paper fill's; a tone fading into white paper round the hole is tone enough, its white the plain
    ground)."""
    grey = cv2.cvtColor(np.ascontiguousarray(part[..., :3]), cv2.COLOR_RGB2GRAY)
    walls = _walls(grey, scale)
    inked = cv2.dilate(walls.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    fringe = cv2.dilate(taken.astype(np.uint8), pagescale.disc(2 * FINE_FRINGE + 1, scale)) > 0
    # a line of the drawing run into the hole from outside it - `FINE_CROSS` of it inside the hole and as much outside
    # its fringe, on no glyph the reading found (a bubble's outline the lettering box took in): painted over, the
    # bubble was cut open. The lettering's own strokes lie inside the hole; a glyph joined to a hair's line is on one
    deep = cv2.erode(taken.astype(np.uint8), pagescale.disc(2 * FINE_FRINGE + 1, scale)) > 0
    n, pieces = cv2.connectedComponents(walls.astype(np.uint8), connectivity=8)
    least = pagescale.area(FINE_CROSS, scale)
    across = (np.bincount(pieces[deep], minlength=n) >= least) & (np.bincount(pieces[~fringe], minlength=n) >= least)
    if glyphs is not None:
        across &= np.bincount(pieces[glyphs], minlength=n) == 0
    across[0] = False
    if across.any():
        analysis.count("fine_fill.line_across")
        return None
    _n, labels = cv2.connectedComponents((~inked | fringe).astype(np.uint8), connectivity=4)
    seen = np.isin(labels, np.unique(labels[taken]))
    ground = seen & ~inked & ~fringe
    band = (cv2.dilate(taken.astype(np.uint8), pagescale.disc(2 * pagescale.px(GROUND_BAND, scale) + 1, 1.0)) > 0
            ) & ~fringe
    if int(band.sum()) < 16 or int((band & ground).sum()) < FINE_GROUND * int(band.sum()):
        analysis.count("fine_fill.little_ground")
        return None
    k = np.ones((5, 5), np.uint8)
    span = (cv2.dilate(np.where(ground, grey, 0).astype(np.uint8), k).astype(np.int16)
            - cv2.erode(np.where(ground, grey, 255).astype(np.uint8), k))
    flat = ground & (span <= FINE_FLAT)
    # the tone: the ground that is not flat, as far as it holds an area of it (`FINE_WIDE`): the band along a line of a
    # drawing on white is not flat either, and its grain was the line's pixels, a speckled patch over the white
    tone = ground & ~flat
    wide = cv2.morphologyEx(tone.astype(np.uint8), cv2.MORPH_OPEN, pagescale.disc(FINE_WIDE, scale)) > 0
    if int((band & wide).sum()) < FINE_TONE * int((band & ground).sum()):
        analysis.count("fine_fill.no_tone")
        return None
    # (as far as it lies near such an area: the anti-aliasing along a line of the drawing, joined to the tone, ran on
    # into the white beside the lettering, and the grain was painted there as a speckled patch on the white)
    by_wide = cv2.dilate(wide.astype(np.uint8), pagescale.disc(2 * FINE_WIDE + 1, scale)) > 0
    tone = _pieces_holding(tone, wide) & by_wide
    # the plain ground: the whole of the flat ground large flat pieces lie in - a strip of a cloud two pixels wide
    # between a panel's border and the hole is the cloud's too (left out, the tone was carried down beside it, a seam
    # at the hole's edge)
    opened = cv2.morphologyEx(flat.astype(np.uint8), cv2.MORPH_OPEN, pagescale.disc(5, scale))
    _n, pieces, stats, _ = cv2.connectedComponentsWithStats(opened, connectivity=8)
    big = stats[:, cv2.CC_STAT_AREA] >= pagescale.area(FINE_PLAIN ** 2, scale)
    big[0] = False
    out = ~taken
    near = (cv2.dilate(np.where(out, grey, 0).astype(np.uint8), k).astype(np.int16)
            - cv2.erode(np.where(out, grey, 255).astype(np.uint8), k))
    rim = fringe & out & ~inked & (near > FINE_FLAT) & by_wide
    return tone, _pieces_holding(flat, big[pieces]), band, rim


def _walls(grey: np.ndarray, scale: float = 1.0) -> np.ndarray:
    """The lines of a drawing in *grey* (uint8) that wall a ground off from a hole, as `_fine_grounds` takes them
    (bool): the pieces (eight-connected) at least `FINE_LINE` long of the pixels darker than `DARK` that are dark
    against what is round them - `FINE_INK` grey levels under the lightest pixel within `FINE_LINE` px - or plain
    black (`FINE_DEEP`). A tone's dots are seldom darker than its paper by as much, and the darkest of them lie apart:
    taken as they were, as every pixel under `DARK`, the dots of a dark tone, or of a fine one on a mid grey, joined
    into one piece over the whole tone, and the hole saw no ground at all."""
    reach = 2 * pagescale.px(FINE_LINE, scale) + 1
    lightest = cv2.dilate(grey, np.ones((reach, reach), np.uint8))
    dark = (grey < DARK) & ((lightest.astype(np.int16) - grey >= FINE_INK) | (grey < FINE_DEEP))
    _n, labels, stats, _ = cv2.connectedComponentsWithStats(dark.astype(np.uint8), connectivity=8)
    line = np.maximum(stats[:, 2], stats[:, 3]) >= pagescale.px(FINE_LINE, scale)
    line[0] = False
    return line[labels]


def _pieces_holding(mask: np.ndarray, seeds: np.ndarray) -> np.ndarray:
    """The pieces of *mask* (bool, eight-connected) that hold a pixel of *seeds* (bool)."""
    n, labels = cv2.connectedComponents(mask.astype(np.uint8), connectivity=8)
    keep = np.zeros(n, bool)
    keep[np.unique(labels[seeds & mask])] = True
    keep[0] = False
    return keep[labels]


def on_paper(image: np.ndarray, region: TextRegion) -> bool:
    """Whether a layout model's bubble that the classical detectors could not close (tier 2 or 3) has paper under its
    lettering after all: the ground of its lettering box, all ink (`OUTLINE_LEVEL`, grown a little) left out, is one
    flat colour or a smooth shading of it (`GROUND_FIT`, as `plain_ground`) and `PAPER_SHARE` of the box, and the ink
    that reaches in from the box's edge (its outline, the drawing beyond) is no more than `EDGE_INK` of it. Its open or
    thin outline was what the detectors missed; the paper fill paints its lettering alone (`Pipeline._paper_erase`)."""
    if not region.from_model or region.kind not in ("bubble", "dark-bubble") or region.tier < 2:
        return False
    x0, y0, x1, y1 = box_of(image, region)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return False
    crop = image[y0:y1, x0:x1, :3]
    gray = cv2.cvtColor(np.ascontiguousarray(crop), cv2.COLOR_RGB2GRAY)
    ink = (gray > 255 - OUTLINE_LEVEL) if region.dark else (gray < OUTLINE_LEVEL)
    _n, labels = cv2.connectedComponents(ink.astype(np.uint8), connectivity=8)
    rim = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    if float(np.isin(labels, rim[rim > 0]).mean()) > EDGE_INK:
        return False  # the drawing reaches in from the box's edge: lettering on the art, its white the drawing's
    ground = ~(cv2.dilate(ink.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    if int(ground.sum()) < PAPER_SHARE * ground.size:
        return False
    surface = paper_surface(crop, ground)
    off = np.sqrt(((crop[ground].astype(np.float32) - surface[ground]) ** 2).sum(axis=1))
    return float(np.percentile(off, 90)) < GROUND_FIT


def drawn_on_art(image: np.ndarray, region: TextRegion, flat: float = FLAT_GROUND, dark_threshold: int = 140) -> bool:
    """Whether a rectangle the reader drew, or a region they resized or moved (`MANUAL_KINDS`), lies on the drawing,
    judged as a region the detectors found is: the ground in a ring round its box is not one flat colour (`on_art`),
    and the ground right round its lettering (`art_mask`; the rectangle's dark, or light, pixels when that finds too
    little) is no plain ground either (`plain_ground`: a bubble's paper, a flat or shaded box), taken within the
    rectangle, so that a bubble's outline or the drawing past it is not taken for its ground - unless the rectangle's
    own ground is white and as even as a bubble's (`PAPER_SURE`). One that the paper fill cuts back to the paper its
    lettering stands on (`within_paper`: it reaches out of a bubble, or across the light of a drawing) is on the art
    when that paper is not even (`PAPER_EVEN`): a gradient, a tone, hatching. Then its lettering goes as lettering on
    the art goes - LaMa fills it where it runs, else its strokes alone are filled in from round them
    (`erase.erase_strokes`, `Pipeline._paper_erase`) - and the rectangle is never wiped as drawn: a flat box of one
    colour over the drawing."""
    if region.kind not in MANUAL_KINDS or not _ring_not_flat(image, region, flat):
        return False
    crop = image[region.y0:region.y1, region.x0:region.x1]
    mask = region.mask
    if crop.shape[:2] != mask.shape:
        mask = cv2.resize(mask, (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_NEAREST)
    inside = mask > 0
    if region.kind == "manual":
        part = within_paper(crop, inside, dark_threshold)
        even = _evenness(crop, part, dark_threshold)
        if part is not inside:  # cut back to the paper it stands on: on the art only when that is no paper
            return even is None or even[0] < PAPER_EVEN  # (none of it clear of the ink: the light of a drawing)
        if even is not None and even[0] >= PAPER_SURE and even[1] >= RINGED:
            return False  # a bubble's white, its outline or the drawing past it in the ring round the lettering
    else:
        part = inside
    hole = art_mask(image, region)
    if hole is None:
        gray = cv2.cvtColor(np.ascontiguousarray(crop[..., :3]), cv2.COLOR_RGB2GRAY)
        ink = ((gray > 255 - DARK) if region.dark else (gray < DARK)) & inside
        if not ink.any():
            return True  # nothing to tell paper by: the erase of lettering on the art paints no more than strokes
        hole = np.zeros(image.shape[:2], bool)
        hole[region.y0:region.y1, region.x0:region.x1] = cv2.dilate(ink.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    within = np.zeros(image.shape[:2], bool)
    within[region.y0:region.y1, region.x0:region.x1] = part
    return not plain_ground(image, hole, within=within, scale=pagescale.of(region))


def _evenness(crop: np.ndarray, part: np.ndarray, dark_threshold: int) -> tuple[float, float] | None:
    """The share of *part*'s light ground (bool, of *crop*: the ink, darker than *dark_threshold*, and 3 px round it
    left out) within `PAPER_LEVELS` of its median, and that median; None when less than 16 px of it is clear of the
    ink."""
    gray = cv2.cvtColor(np.ascontiguousarray(crop[..., :3]), cv2.COLOR_RGB2GRAY).astype(np.int16)
    ground = part & ~(cv2.dilate((gray < dark_threshold).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0)
    if int(ground.sum()) < 16:
        return None
    level = gray[ground]
    median = float(np.median(level))
    return float((np.abs(level - median) <= PAPER_LEVELS).mean()), median


def paste(part: np.ndarray, filled: np.ndarray, hole: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """What of the model's *filled* goes onto *part* (the window it saw) for *hole*: the pixels changed (bool) and
    their values."""
    return hole, filled[hole]


def scaled_part(part: np.ndarray, hole: np.ndarray, most: int) -> tuple[np.ndarray, np.ndarray]:
    """*part* and *hole* as LaMa is run on them: as they are within *most* pixels, else scaled down to them (the
    hole taken at every pixel it touches, and two pixels wider: the cubic that scales the fill back up reaches two
    pixels, so every pixel of the hole comes from the fill alone, none of the lettering's edge with it)."""
    h, w = part.shape[:2]
    if h * w <= most:
        return part, hole
    f = (most / float(h * w)) ** 0.5
    size = (max(1, int(w * f)), max(1, int(h * f)))
    small = cv2.resize(np.ascontiguousarray(part), size, interpolation=cv2.INTER_AREA)
    taken = cv2.resize(hole.astype(np.uint8) * 255, size, interpolation=cv2.INTER_AREA) > 0
    taken = cv2.dilate(taken.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    return small, taken


def telea(part: np.ndarray, hole: np.ndarray) -> np.ndarray:
    """*part* with *hole* filled from round it by OpenCV's inpainting (Telea's), within the hole's box and
    `TELEA_RADIUS` round it: what the lettering on the drawing gets once the page's budget for LaMa is spent
    (milliseconds; smoother than LaMa's fill)."""
    out = part.copy()
    ys, xs = np.nonzero(hole)
    if not xs.size:
        return out
    m = 4 * TELEA_RADIUS
    y0, y1 = max(0, int(ys.min()) - m), min(part.shape[0], int(ys.max()) + 1 + m)
    x0, x1 = max(0, int(xs.min()) - m), min(part.shape[1], int(xs.max()) + 1 + m)
    crop = np.ascontiguousarray(part[y0:y1, x0:x1, :3])
    mask = hole[y0:y1, x0:x1].astype(np.uint8) * 255
    out[y0:y1, x0:x1, :3] = cv2.inpaint(crop, mask, TELEA_RADIUS, cv2.INPAINT_TELEA)
    return out


def window(mask_shape: tuple[int, ...], x: int, y: int, h: int, w: int) -> tuple[int, int, int, int]:
    """The part of the page the model sees for a box at (*x*, *y*), *h* by *w*: `WINDOW` px, more for a larger box."""
    height, width = mask_shape[:2]
    side_h, side_w = min(max(WINDOW, h + 64), height), min(max(WINDOW, w + 64), width)
    y0 = int(np.clip(y + h // 2 - side_h // 2, 0, height - side_h))
    x0 = int(np.clip(x + w // 2 - side_w // 2, 0, width - side_w))
    return x0, y0, x0 + side_w, y0 + side_h


# ------------------------------------------------------------------ the model
_cuda: bool | None = None  # torch's answer to whether it has a GPU it computes on, once asked (`has_cuda`)


def has_cuda() -> bool:
    """Whether torch has a GPU it computes on here, as the System page counts one: CUDA (`devices.cuda_available`:
    torch imported if it is not yet, nothing loaded and no CUDA context made; with AMD's ROCm build installed, the
    experimental AMD GPU, `torchdev.amd`, whose runtime is started to find out), else the experimental Intel GPU of
    torch's XPU build (`torchdev.xpu`: asked only where CUDA says no, and only with that build installed; its runtime
    is started to find out). Asked once, the first time an answer is needed (never when the config is read), and kept
    for the session; which of them it is, `torchdev`."""
    global _cuda
    if _cuda is None:
        from .. import torchdev
        from ..devices import cuda_available

        _cuda = cuda_available() or torchdev.xpu()
    return _cuda


def runs_here(setting: str, cuda: bool | None = None) -> bool:
    """THE RULE for `art_erase`, which everything that asks whether the erase on the art runs goes by (`available`,
    `devices.stage_devices`, `health.page_models_missing`): "off" never; "lama" always, on the
    CPU too; "auto" (the default) only where torch has a CUDA GPU: *cuda* when the caller knows it, else `has_cuda`,
    asked only for "auto" - or, on a Mac, where LaMa runs on Apple silicon's GPU this session (`on_apple_gpu`: this
    Mac's own check of it there passed before the session, and the session's plan keeps it there), or, where torch has
    no GPU, once LaMa passed its check on the graphics card through ggml (`through_ggml`). The weights are
    `available`'s to check. A GPU that fails at run time moves the work to the CPU for the rest of the session
    (`ArtEraser._fill`): a fallback, not this rule's choice."""
    if setting == "off":
        return False
    if setting == "auto":
        return (has_cuda() or on_apple_gpu() or through_ggml()) if cuda is None else bool(cuda)
    return True


def on_apple_gpu() -> bool:
    """Whether LaMa runs on Apple silicon's GPU this session (EXPERIMENTAL): this Mac's own check of it there was
    passed before the session (`mpscheck.passed`: nothing is asked off a Mac with Apple silicon) and the session's plan
    keeps it there (`ocr.place.on_gpu`: not sent to the processor for the room, no failure there yet; no plan yet, as
    the settings say). Where it is not, LaMa on "auto" fills after the page is shown, as on a computer without a GPU
    (`later_here`) - a check that failed this session or before, or none yet, among it."""
    from .. import mpscheck
    from ..ocr import place

    return mpscheck.passed(mpscheck.LAMA) and place.on_gpu(place.LAMA)


def through_ggml() -> bool:
    """Whether LaMa has the graphics card through ggml this session, where torch has none (`ocr.place.page_gpu`)."""
    from ..ocr import place

    return place.page_gpu(place.LAMA)


def installed(models_dir: Path) -> bool:
    """Whether LaMa's weights are in the models folder (the file is there; nothing is read or loaded for it)."""
    return not LAMA_MODEL.missing(Path(models_dir))


IDLE_MIB = 128  # what torch's cache may keep idle after a window filled on the GPU (`give_back_idle`)


def give_back_idle(limit_mib: int = IDLE_MIB) -> bool:
    """The GPU memory torch's caching allocator keeps idle given back when it is more than *limit_mib*, after a window
    was filled there: each window size leaves blocks of its own (a window 1188 px long, 588 MiB), and over a session
    they piled up to 2.4 GB (measured 2026-11-19), for on Windows the driver lets a process's GPU memory go on into the
    computer's own memory rather than run out, so that no out of memory ever asks them back. With it, a session held
    872 MiB between windows, and the placing rule's figure for LaMa holds (`ocr.place.LAMA_MIB`). It takes about 2 ms,
    after nearly every window (one takes 140 ms on the 6 GB card), and the next window 2-3 ms more to take its memory
    again. Whether it gave any back; never raises. (On the experimental Intel GPU, its own allocator's:
    `torchdev.give_back_idle`; on the experimental AMD GPU, torch's CUDA calls here, as its ROCm build answers through
    them.)"""
    try:
        import torch

        if not torch.cuda.is_initialized():
            from .. import torchdev

            return torchdev.in_use() and torchdev.give_back_idle(limit_mib)
        if torch.cuda.memory_reserved() - torch.cuda.memory_allocated() <= limit_mib * 1024 * 1024:
            return False
        torch.cuda.empty_cache()
    except Exception:  # noqa: BLE001 - the memory stays as it is
        return False
    return True


def available(models_dir: Path, setting: str = "auto", cuda: bool | None = None) -> bool:
    """Whether the erase can run: LaMa's weights are here (`installed`) and the setting runs it on this computer
    (`runs_here`; *cuda* as there). The weights are looked at first, so that a computer without them never asks
    torch; nothing is loaded for it either way."""
    return setting != "off" and installed(models_dir) and runs_here(setting, cuda)


def later_here(models_dir: Path, setting: str = "auto", cuda: bool | None = None) -> bool:
    """Whether the model's fill comes after the page is shown (`ArtEraser.later`): art_erase "auto" (the default) on a
    computer where it does not run at once - torch has no CUDA GPU, and on a Mac LaMa is not on Apple silicon's GPU
    this session (`runs_here`, `on_apple_gpu`; *cuda* as there) - with LaMa's weights installed. "lama" runs it at
    once on the processor too, "off" never; without the weights nothing changes: the page is erased with no model, as
    before. Asked of the weights first, as `available` is. So it is decided from where LaMa runs this session, not
    from whether the computer has a GPU: a Mac whose check of LaMa has not passed fills later, as a computer without
    a GPU does."""
    return setting == "auto" and installed(models_dir) and not runs_here(setting, cuda)


def _omp_threads(count: int) -> bool:
    """The OpenMP threads torch's work on the processor takes on this thread set to *count*, for this thread alone
    (`omp_set_num_threads` of the OpenMP library torch is built with, which keeps a count per thread; torch's own
    `torch.set_num_threads` sets the count every new thread starts with too - the reading's and the detection's).
    Measured 2026-12-07: LaMa at 384 x 384 on a thread set to one ran on 1.0 cores, the window's thread kept its 8.
    The library is the one torch runs on in this process (`openmp_libraries`): Windows' libiomp5md.dll beside torch,
    Linux's and macOS's as the process has loaded it. Whether it was set (False where none is found: torch's own count
    then, at the thread's priority)."""
    try:
        import ctypes

        import torch

        torch.get_num_threads()  # (torch's own start on this thread first: it sets the count once)
        done = False
        for path in openmp_libraries():
            try:
                ctypes.CDLL(str(path)).omp_set_num_threads(int(count))
                done = True
            except (OSError, AttributeError):  # (not loadable again, or no such function in it: the next)
                continue
        return done
    except Exception:  # noqa: BLE001 - only a matter of how much of the processor it takes
        return False


# The OpenMP libraries by their file names (`openmp_libraries`): GNU's (libgomp, which torch's Linux wheels bring under
# a name of their own, libgomp-<hash>.so.1...), LLVM's (libomp: torch's macOS wheels' libomp.dylib) and Intel's
# (libiomp5) - with a version or a hash, never another library whose name begins so.
OPENMP_FILE = re.compile(r"^lib(?:gomp|omp|iomp5)(?:-[0-9A-Za-z]+)?\.(?:so(?:\.\d+)*|dylib)$")


def openmp_libraries(system: str | None = None) -> list[Path]:
    """The OpenMP libraries torch's work on the processor can run on in this process, for `_omp_threads`: on Windows
    torch's own libiomp5md.dll (beside torch, the one it loads); on Linux those the process has loaded
    (`/proc/self/maps`, `openmp_in_maps`), on macOS those among the images the dynamic loader has loaded
    (`_dyld_get_image_name`) - by their file names (`OPENMP_FILE`). Loading one of those again (`ctypes.CDLL`) gives
    the very library the process runs on. *system*: `sys.platform`'s (the tests')."""
    import sys

    system = sys.platform if system is None else system
    try:
        if system == "win32":
            import torch

            path = Path(torch.__file__).parent / "lib" / "libiomp5md.dll"
            return [path] if path.exists() else []
        if system.startswith("linux"):
            return openmp_in_maps(Path("/proc/self/maps").read_text(encoding="utf-8", errors="replace"))
        if system == "darwin":
            return _openmp_images()
    except Exception:  # noqa: BLE001 - none found: torch's own count
        pass
    return []


def openmp_in_maps(maps: str) -> list[Path]:
    """The OpenMP libraries (`OPENMP_FILE`) among the files mapped in Linux's ``/proc/<pid>/maps`` text *maps*, each
    once, in the order they first appear."""
    found: list[Path] = []
    for line in maps.splitlines():
        parts = line.split(None, 5)
        if len(parts) < 6 or not parts[5].startswith("/"):
            continue
        path = Path(parts[5].strip())
        if OPENMP_FILE.match(path.name) and path not in found:
            found.append(path)
    return found


def _openmp_images() -> list[Path]:
    """macOS: the OpenMP libraries (`OPENMP_FILE`) among the images the dynamic loader has loaded into the process."""
    import ctypes

    system = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    system._dyld_image_count.restype = ctypes.c_uint32
    system._dyld_get_image_name.restype = ctypes.c_char_p
    system._dyld_get_image_name.argtypes = [ctypes.c_uint32]
    found: list[Path] = []
    for i in range(int(system._dyld_image_count())):
        name = system._dyld_get_image_name(i)
        if not name:
            continue
        path = Path(name.decode("utf-8", "replace"))
        if OPENMP_FILE.match(path.name) and path not in found:
            found.append(path)
    return found


# ------------------------------------------------------------------ the erase the region editor asks for
_EDITING = threading.local()  # .region: the region whose erase the region editor asks for on this thread now
MiB = 1024 * 1024


def asked_in_editor(region: TextRegion, style: Any = None) -> bool:
    """Whether *region*'s erase on the art is one the person asked for in the region editor, made at the page's own
    resolution (the notes at `LAMA_PART_PX`): a rectangle of theirs (`MANUAL_KINDS`: one they drew, or a region they
    resized or moved, theirs from then on), or its lettering's picture drawn again as they set it (`RegionStyle.erase`
    "inpaint"; *style*: the editor's not saved yet, else the region's own). Both are kept with the book's page
    information, so that the region is erased so whenever it is erased again: a page shown again, in this session or
    another."""
    if region.kind in MANUAL_KINDS:
        return True
    own = style if style is not None else getattr(region, "style", None)
    return getattr(own, "erase", "") == "inpaint"


@contextmanager
def editing(region: Any) -> Iterator[None]:
    """Within, on this thread: *region*'s erase is the one the region editor asks for now - its preview, its Save, a
    resize or a move (`Pipeline.preview_region`, `Pipeline.move_region`, the editor's Save in `ui.translator`). On a
    computer without a GPU such an erase (`asked_in_editor`) is then made at once rather than owed to the pass after
    the page (`ArtEraser._now`); nothing else changes."""
    before = getattr(_EDITING, "region", None)
    _EDITING.region = region
    try:
        yield
    finally:
        _EDITING.region = before


def edited_now(region: Any) -> bool:
    """Whether *region* (the very object) is the one the region editor asks for on this thread now (`editing`)."""
    return region is not None and getattr(_EDITING, "region", None) is region


def free_memory_mib() -> int | None:
    """The computer's memory a run may take now, in MiB: on Windows the least of the physical memory available and of
    the commit the system still allows this process (`GlobalMemoryStatusEx`: a run past the first pages the rest out,
    past the second fails), elsewhere the pages the system calls available (`os.sysconf`); None where neither answers.
    Read at each erase that asks (`cpu_most`), nothing kept."""
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class _Status(ctypes.Structure):
                _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

            status = _Status()
            status.dwLength = ctypes.sizeof(_Status)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return None
            return int(min(status.ullAvailPhys, status.ullAvailPageFile) // MiB)
        import os

        return int(os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // MiB)
    except Exception:  # noqa: BLE001 - not known: the part as it is, its failure for want of memory the net
        return None


def cpu_most(px: int) -> int:
    """The pixels an erase asked for in the editor (`asked_in_editor`) is run on, on the processor, for a part of *px*:
    *px* where its peak there (`LAMA_CPU_MPX_MIB` a million pixels) fits in the computer's free memory
    (`free_memory_mib`) less `CPU_FLOOR_MIB`, or where that cannot be read; else the most that does - never fewer than a
    page read along takes there (`LAMA_PART_CPU_PX`)."""
    if px <= LAMA_PART_CPU_PX:
        return px
    free = free_memory_mib()
    if free is None:
        return px
    most = int((free - CPU_FLOOR_MIB) * 1_000_000 // LAMA_CPU_MPX_MIB)
    return px if most >= px else max(LAMA_PART_CPU_PX, most)


def _out_of_memory(error: BaseException) -> bool:
    """Whether *error* is memory running out: the GPU's (`place.out_of_memory`), or the processor's (`MemoryError`, or
    torch's allocator there: "not enough memory")."""
    from ..ocr.place import out_of_memory

    return isinstance(error, MemoryError) or out_of_memory(error) or "not enough memory" in str(error).lower()


class _GivenUp(Exception):
    """A run of the pass given up between two of the network's layers (`_Forward.between`)."""


GIVEN_UP = "given up"  # `_Forward.why` of such a run


class _Forward:
    """One run of the model for the refinement pass (`ArtEraser._fill_later`): done once *filled* is set (None:
    it could not run, or it was given up: *why*). *go* is set while a step waits for it; between the network's
    layers the run waits for it (`between`)."""

    def __init__(self) -> None:
        self.done = threading.Event()
        self.go = threading.Event()
        self.abandoned = False
        self.filled: np.ndarray | None = None
        self.why = ""

    def between(self) -> None:
        """(the run's thread, after each of the network's layers: `lama.Lama.stepped`) Go on while a step waits for
        the fill; else wait for one, and give the run up (`_GivenUp`) when a step asked for another window
        (*abandoned*) or none asked again within `LATER_PAUSE_S`."""
        if not self.go.wait(LATER_PAUSE_S) or self.abandoned:
            raise _GivenUp


class Refining:
    """A region's erase in the refinement pass (`ArtEraser.refining`): the model fills it now. *budget*: the page's
    budget for the model in the pass (`budget.PageBudget`, kept for the page across the pass's steps; None: none);
    *cancel*: what stops the wait for the model (a turn, a page job: `messages.Cancelled`; the run on its own thread
    pauses after the network's layer at work and goes on at the next try for its window). After the erase, *outcome*:
    "lama" (filled by the model), the budget's reason it was refused ("windows", "pixels", "hole"), "failed" (the
    model could not run), or "" (the region needed no model after all). *charged*: the windows (by what the model
    sees) charged to *budget* so far."""

    def __init__(self, budget: Any = None, cancel: Any = None, charged: set[bytes] | None = None) -> None:
        self.budget, self.cancel = budget, cancel
        self.charged: set[bytes] = charged if charged is not None else set()
        self.outcome = ""


Kept = tuple[tuple[int, int, int, int], np.ndarray, np.ndarray]


@analysis.timed("keep_lines")
def _keep_lines(image: np.ndarray, region: TextRegion, dark: bool, dark_threshold: int) -> Kept | None:
    """The straight lines of the drawing that run through the box of lettering set on the page (`erase.line_pixels`:
    a bubble's tail crossing it) and their pixels as they are, to be put back (`_put_back`) after a fill that took
    them with the lettering's ring; the paper fill keeps them too. (Left out of the hole, they made the ground fitted
    round it darker.) So are those through the lettering box of a model bubble with no shape of its own (tier 3) on
    the drawing (`on_art`: no paper closed round it, or the drawing seen through it): its plain box holds the drawing."""
    if dark:
        return None
    if region.kind in ("bubble", "dark-bubble") and region.tier == 3:
        lettering = copy.copy(region)
        lettering.x0, lettering.y0, lettering.x1, lettering.y1 = box_of(image, region)
        region = lettering
    elif region.kind not in ART_KINDS:
        return None
    found = line_pixels(image, region, dark_threshold)
    if found is None:
        return None
    (x0, y0, x1, y1), lines = found
    return (x0, y0, x1, y1), lines, image[y0:y1, x0:x1][lines].copy()


def _put_back(image: np.ndarray, kept: Kept | None, region: TextRegion | None = None) -> None:
    """The lines `_keep_lines` kept put back on *image*; the pixels that differed from the fill counted for the
    analysis log (*region*: the one whose erase it follows)."""
    if kept is not None:
        (x0, y0, x1, y1), lines, pixels = kept
        if region is not None and analysis.on():
            back = int(np.any(image[y0:y1, x0:x1][lines] != pixels, axis=-1).sum())
            if back:
                analysis.acted(region, "keep_lines")
                analysis.count("keep_lines.px", back)
        image[y0:y1, x0:x1][lines] = pixels


def _lettering_pieces(hole: np.ndarray, region: TextRegion) -> np.ndarray:
    """The pieces of *hole* (bool, the page) that hold lettering the reading found (`TextRegion.char_boxes`, a pixel
    round each); all of it where the reading gave none, or none of its pieces holds one. A piece beside them is the
    drawing's, taken as lettering the box cut off (`art_mask`): a bubble's outline by the lettering box's corner, with
    the white inside it for its ring; a strut of a drawn tower the ring of the last glyph touches. Painted over with
    the tone round it, the outline was cut and the white of the page beyond it smeared into the bubble."""
    chars = _glyphs(region, hole.shape)
    if chars is None:
        return hole
    kept = _pieces_holding(hole, chars)
    return kept if kept.any() else hole


def _glyphs(region: TextRegion, shape: tuple[int, ...]) -> np.ndarray | None:
    """The glyph boxes the reading found for *region* (`TextRegion.char_boxes`, a pixel round each) on a page of
    *shape* (bool), or None where it gave none."""
    boxes = getattr(region, "char_boxes", None) or ()
    if not boxes:
        return None
    h, w = shape[:2]
    chars = np.zeros((h, w), bool)
    for x0, y0, x1, y1 in boxes:
        chars[max(0, y0 - 1):min(h, y1 + 1), max(0, x0 - 1):min(w, x1 + 1)] = True
    return chars


def _drawing_out(image: np.ndarray, hole: np.ndarray, region: TextRegion, scale: float = 1.0) -> np.ndarray:
    """*hole* (bool, the page), the hole LaMa fills for *region*, less the drawing's lines it took far from the glyphs
    the reading found, for a bubble (`LINES_KINDS`; `HOLE_LINES`): past `GLYPH_MARGIN` px of every character box (or
    `GLYPH_MARGIN_SHARE` of their median short side) at the page's *scale*, a dark piece (`DARK`) that lies in the hole
    there and runs on outside it is a line of the drawing - a strand of hair through a see-through bubble, the bubble's
    outline its box took in -, and it is left out with `LINE_RING` px round it. A glyph the reading missed lies closed
    within its ring in the hole and stays; a dark piece filling more than `LINE_FILL` of its box and wider than a glyph
    each way is a mass (a dark ground, black hair), no line. *hole* as it is for other kinds, a light lettering on a
    dark ground, or where the reading gave no box."""
    boxes = getattr(region, "char_boxes", None) or ()
    if not boxes or region.dark or region.kind not in LINES_KINDS:
        return hole
    ys, xs = np.nonzero(hole)
    if not xs.size:
        return hole
    h, w = hole.shape[:2]
    side = sorted(min(x1 - x0, y1 - y0) for x0, y0, x1, y1 in boxes)[len(boxes) // 2]
    m = max(pagescale.px(GLYPH_MARGIN, scale), int(GLYPH_MARGIN_SHARE * side))
    ring = pagescale.px(LINE_RING, scale)
    pad = ring + 2 * m
    y0, y1 = max(0, int(ys.min()) - pad), min(h, int(ys.max()) + 1 + pad)
    x0, x1 = max(0, int(xs.min()) - pad), min(w, int(xs.max()) + 1 + pad)
    part = hole[y0:y1, x0:x1]
    zone = np.zeros(part.shape, bool)
    for bx0, by0, bx1, by1 in boxes:
        zone[max(0, by0 - m - y0):max(0, by1 + m - y0), max(0, bx0 - m - x0):max(0, bx1 + m - x0)] = True
    far = part & ~zone
    if not far.any():
        return hole
    ink = cv2.cvtColor(np.ascontiguousarray(image[y0:y1, x0:x1, :3]), cv2.COLOR_RGB2GRAY) < DARK
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
    lines = np.zeros(n, bool)
    lines[np.unique(labels[ink & far])] = True  # (in the hole past the glyphs' reach ...
    out = np.zeros(n, bool)
    out[np.unique(labels[ink & ~part])] = True  # ... and outside it)
    bw, bh, area = stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT], stats[:, cv2.CC_STAT_AREA]
    lines &= out & ~((area > LINE_FILL * bw * bh) & (np.minimum(bw, bh) > side))
    lines[0] = False
    if not lines.any():
        return hole
    near = cv2.dilate(lines[labels].astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * ring + 1,) * 2))
    cut = far & (near > 0)
    if not cut.any():
        return hole
    kept = hole.copy()
    kept[y0:y1, x0:x1] &= ~cut
    analysis.count("drawing_out.cut")
    analysis.count("drawing_out.px", int(cut.sum()))
    return kept


def _hole(image: np.ndarray, region: TextRegion, judged: TextRegion, full: np.ndarray) -> np.ndarray:
    """The hole the art's erase fills for *region* (*full*, `art_mask` of the region as judged), taking in the model's
    text box too where the region is judged as another one (`as_judged`)."""
    if judged is not region:
        wider = art_mask(image, region)
        if wider is not None:
            full = full | wider
    return full


def tone_erase(image: np.ndarray, region: TextRegion, dark: bool = False) -> tuple[int, int, int] | None:
    """The tone fill with no inpainting model (`Pipeline._erase` where LaMa is not set to run, as on a computer without
    a GPU): lettering on the art (`on_art`, not on paper: `on_paper`) whose ground round it is no flat colour or smooth
    shading (`plain_ground`) but repeats itself - a screentone's dots, a hatching, stripes - is painted over with that
    ground (`fill_tone`), as the art eraser does (`ArtEraser.erase`), and its paper colour is returned; a tone the tone
    fill cannot copy (too fine, seen too small) is painted with its shade and grain (`fill_fine`, `FINE_FILL`: the
    paper fill painted the glyphs' shape white on it). Of the hole the inpainting would fill, the pieces that hold the
    lettering its reading found are painted (`_lettering_pieces`): with no model to draw it back, a piece of the drawing
    the hole took beside them stays as drawn. None, nothing touched, where neither fill takes it: the paper fill erases
    it as before."""
    if not TONE_FILL or not on_art(image, region) or on_paper(image, region):
        return None
    judged = as_judged(region)
    full = art_mask(image, judged)
    scale = pagescale.of(region)
    if full is None or plain_ground(image, full, scale=scale):
        return None
    hole = _lettering_pieces(_hole(image, region, judged, full), region)
    if fill_tone(image, hole, scale):
        analysis.acted(region, "tone_fill")
    elif FINE_FILL and fill_fine(image, hole, scale, _glyphs(region, image.shape)):
        analysis.acted(region, "fine_fill")
    else:
        return None
    return paper_colour(*ArtEraser._crop_mask(image, region), dark)


class ArtEraser:
    """`erase` for regions on the art, with LaMa in *models_dir*, loaded on first use. With *later* (`later_here`: a
    computer without a GPU, art_erase "auto"), the model fills nothing while a page is erased for showing: a region it
    would fill gets the fill there is without it (`_first_fill`) and is owed (`owes`), and the model fills it in the
    refinement pass after the page is shown (`refining`, `Pipeline.refine`). With *mend* (the pipeline's, on a computer
    with a GPU: `mends`), an erase asked for in the region editor whose fill at its size would leave the GPU is owed so
    in a page read along, with the fill a page's own region gets meanwhile, and nothing else."""

    def __init__(self, models_dir: Path, setting: str = "auto", fallback: Erase = erase_region, later: bool = False,
                 mend: bool = False):
        self.models_dir = Path(models_dir)
        self.setting = setting
        self.fallback = fallback
        self.later = bool(later)
        self.mend = bool(mend) and not self.later
        self.failed = False  # LaMa could not run: `erase_region` does it all from then on
        self.later_failed = ""  # (*later*, *mend*) why the model could not run in the pass: no pass from then on
        # what the regions went to ("fine": the shade and grain fill, `fill_fine`, where surely as good as LaMa;
        # "later": the first fill, the model's owed; "refined", "dropped": what the pass did with them)
        self.counts = {"art": 0, "plain": 0, "weak": 0, "ground": 0, "tone": 0, "fine": 0, "telea": 0, "later": 0,
                       "refined": 0, "dropped": 0}
        self._tl = threading.local()  # .owes: the last erase on the thread left the model's fill owed; .refining
        self._later_guard = threading.Lock()
        self._later_jobs: dict[bytes, _Forward] = {}  # (the pass's runs of the model, by what they fill)
        self._model: Any = None
        self._lent: Any = None  # the session's model on the GPU while a copy on the processor fills a part (`_on_cpu`)
        self._checked = False
        self._release_asked = False  # a release that came while the model was at work: done once it is free
        self._lock = threading.Lock()
        self._warming: int | None = None  # the thread that warms it (`warm`), while it does
        self._holder = ""  # what holds the lock now, for a wait's line: "warm_up" (`warm`), else "other"
        self._oom = False  # (under the lock) the last run `_try` saw fail ran out of memory (`_out_of_memory`)

    def ready(self) -> bool:
        """Whether the erase can run as far as can be known without loading it: the weights file is LaMa's (the names
        and shapes of its tensors, read from its header), and nothing failed. What lets the layout model run."""
        if not self.failed and not self._checked:
            from .lama import check

            try:
                check(self.models_dir / LAMA_MODEL.dirname / LAMA_MODEL.installed[0])
                self._checked = True
            except Exception as e:  # noqa: BLE001 - a broken or foreign file: the paper fill, and no layout model
                LOG.warning("LaMa's weights cannot be used (%s): no inpainting", type(e).__name__)
                self.failed = True
        return not self.failed

    def uses_gpu(self) -> bool:
        """Whether the model runs on the GPU: where it is loaded, else where it would load."""
        model = self._lent if self._lent is not None else self._model
        return (model.device if model is not None else self._device()) != "cpu"

    @staticmethod
    def _device() -> str:
        """Where the model loads: the GPU where torch has CUDA and the session's plan has it there
        (`ocr.place.on_gpu`: not sent to the processor for the room, no failure there this session) - torch's CUDA as
        `torchdev.cuda` counts it, so that AMD's ROCm build answers "cuda" only where the experimental AMD GPU is in
        use; else, the same way, the experimental Intel GPU ("xpu": `torchdev.xpu`); else Apple silicon's GPU ("mps")
        where this Mac's own check of LaMa there was passed before this session (`mpscheck.passed`) - never on the
        session's own check; else, where torch has no GPU, the graphics card through ggml once LaMa passed its check
        there (`place.page_network`)."""
        from .. import mpscheck, torchdev
        from ..ocr import place

        if torchdev.cuda() and place.on_gpu(place.LAMA):
            return "cuda"
        if torchdev.xpu() and place.on_gpu(place.LAMA):
            return torchdev.XPU
        if place.page_network(place.LAMA) is not None:
            return place.VULKAN
        return torchdev.MPS if mpscheck.passed(mpscheck.LAMA) and place.on_gpu(place.LAMA) else "cpu"

    def _load(self, device: str) -> None:
        from ..ocr import place

        if device == place.VULKAN:  # (in its helper process already)
            from ..ocr.ggml.pages import Lama

            network = place.page_network(place.LAMA)
            if network is None:
                raise RuntimeError("LaMa's helper process is gone")
            self._model = Lama(network)
            return
        from .lama import LamaInpainter

        with analysis.timing("lama.load"):
            self._model = LamaInpainter(self.models_dir / LAMA_MODEL.dirname / LAMA_MODEL.installed[0], device)

    def _try(self, device: str, part: np.ndarray, hole: np.ndarray,
             between: Callable[[], None] | None = None) -> tuple[np.ndarray | None, str]:
        """LaMa on *device* (loaded there first when it is not): the filled part, or None and why not (whether it ran
        out of memory, ``_oom``). The exception is let go here, before anything is freed: its traceback holds the
        tensors of the failed step. *between*: called between the network's layers (the pass's run, `_Forward.between`;
        its `_GivenUp` goes on up). On Apple silicon's GPU one piece of work there at a time (`torchdev.serial`)."""
        from .. import torchdev

        self._oom = False
        try:
            with torchdev.serial(device):
                if self._model is None:
                    self._load(device)
                if between is not None:
                    return self._model.run(part, hole, between), ""
                return self._model.run(part, hole), ""
        except _GivenUp:
            raise
        except Exception as e:  # noqa: BLE001 - out of memory, a broken file: not worth a page
            from .. import torchdev

            if torchdev.on_experimental(device):  # (an experimental GPU: its error's text in the log, once)
                torchdev.failed("lama", e)
            self._oom = _out_of_memory(e)
            return None, type(e).__name__

    @analysis.timed("lama")
    def _fill(self, part: np.ndarray, hole: np.ndarray, full: bool = False) -> np.ndarray | None:
        """*part* with *hole* filled; None when LaMa cannot do it. A failure on the GPU, loading or running, moves it
        to the CPU for the rest of the session (`ocr.place.failed`); a failure on the CPU leaves the paper fill for the
        session. After a window on the GPU the idle cache is given back (`give_back_idle`). The lock is held at normal
        priority at least, as the layout model's (`threads.at_least_normal`: the start's warm-up loads LaMa under it,
        below normal), and a wait for it is counted on the page (`analysis.lock_wait`: ``lama.wait_ms``, ``.waits``,
        ``.wait_longest_ms``, ``.waits.warm_up`` / ``.waits.other``). *full*: an erase asked for in the region editor
        (`asked_in_editor`), at the part's own size (`_full`); else a part larger than `LAMA_PART_PX` on the GPU, or
        `LAMA_PART_CPU_PX` on the processor, is run scaled down to it (`scaled_part`) as a page read along runs it."""
        asked = time.perf_counter()
        holder = self._holder  # (what held it as this wait began)
        with self._lock, at_least_normal():
            analysis.lock_wait("lama", time.perf_counter() - asked, holder)
            self._holder = "warm_up" if self._warming == threading.get_ident() else "other"
            if self.failed:
                return None
            device = self._model.device if self._model is not None else self._device()
            if full:
                from .. import budget

                with budget.aside():  # (no time of the page's other regions)
                    return self._full(device, part, hole)
            full_part = part
            part, hole = scaled_part(part, hole, LAMA_PART_PX if device != "cpu" else LAMA_PART_CPU_PX)
            if part is not full_part:
                analysis.count("lama.scaled")
            if analysis.on():  # (the analysis log: LaMa's windows, their pixels and hole, those on the GPU)
                analysis.count("lama.windows")
                analysis.count("lama.window_px", int(part.shape[0] * part.shape[1]))
                analysis.count("lama.hole_px", int(np.count_nonzero(hole)))
                if device != "cpu":
                    analysis.count("lama.gpu_windows")
                elif has_cuda() or through_ggml():
                    analysis.count("lama.cpu_windows_with_gpu")  # (moved there for the room, or a failure)
            filled, why = self._try(device, part, hole)
            if filled is not None and device != "cpu":
                give_back_idle()
            if filled is None and device != "cpu":
                from ..ocr import place

                place.failed(place.LAMA, why)
                self._drop(device)
                filled, why = self._try("cpu", part, hole)
            if filled is None:
                LOG.warning("inpainting failed (%s): the paper fill from now on", why)
                self._drop("cpu")
                self.failed = True
            if self._release_asked:
                self._release_asked = False
                self._drop(device)
            if filled is not None and part is not full_part:  # (back to the part's size: its hole alone is taken)
                filled = cv2.resize(filled, (full_part.shape[1], full_part.shape[0]), interpolation=cv2.INTER_CUBIC)
            return filled

    def _full(self, device: str, part: np.ndarray, hole: np.ndarray) -> np.ndarray | None:
        """(`_fill` with *full*, under the model's lock) *part* with *hole* filled at the part's own size, bounded by
        memory alone (the notes at `LAMA_PART_PX`). On the GPU (*device*) where the part is no larger than a page read
        along runs there (`LAMA_PART_PX`), or where its peak there (`place.lama_peak_mib`) fits in what the judgement
        at the start leaves LaMa (`place.lama_room_mib`); else - and where the GPU runs out of memory after all
        (``_oom``: its cache given back, the session's model kept there) - on the processor (`_on_cpu`, with a copy of
        the model loaded there for this fill alone). Any other failure on the GPU is the net's, as in `_fill`: the
        processor for the rest of the session. A failure of the session's model on the processor leaves the paper fill
        for the session, as in `_fill`; one of the copy, this region alone. Said in the log where it leaves the GPU,
        counted for the analysis log (``lama.full``, ``.full_room``, ``.full_oom``, ``.full_scaled``)."""
        from ..ocr import place

        h, w = part.shape[:2]
        px = h * w
        if analysis.on():  # (the analysis log: as `_fill` counts its windows, and the editor's apart)
            analysis.count("lama.windows")
            analysis.count("lama.window_px", px)
            analysis.count("lama.hole_px", int(np.count_nonzero(hole)))
            analysis.count("lama.full")
        filled: np.ndarray | None = None
        if device != "cpu":
            need = room = 0
            if px > LAMA_PART_PX:
                need, room = place.lama_peak_mib(px), place.lama_room_mib()
            if px <= LAMA_PART_PX or need <= room:
                analysis.count("lama.gpu_windows")
                self._oom = False
                filled, why = self._try(device, part, hole)
                if filled is not None:
                    give_back_idle()
                elif self._oom:  # (the part's size, not the GPU: this fill on the processor, the rest stays there)
                    give_back_idle(0)
                    analysis.count("lama.full_oom")
                    LOG.info("inpainting: a part of %d x %d px ran out of the GPU's memory: filled on the processor at "
                             "its size", w, h)
                else:  # (the net, as `_fill`)
                    place.failed(place.LAMA, why)
                    self._drop(device)
                    device = "cpu"
            else:
                analysis.count("lama.full_room")
                LOG.info("inpainting: a part of %d x %d px takes about %d MiB on the GPU, %d MiB are LaMa's there: "
                         "filled on the processor at its size", w, h, need, room)
        if filled is None:
            if analysis.on() and (has_cuda() or through_ggml()):
                analysis.count("lama.cpu_windows_with_gpu")  # (moved there for the room, a failure, or the part's size)
            filled = self._on_cpu(part, hole, own=device == "cpu")
            if filled is None and device == "cpu":
                LOG.warning("inpainting failed: the paper fill from now on")
                self._drop("cpu")
                self.failed = True
        if self._release_asked:
            self._release_asked = False
            self._drop(device)
        return filled

    def _on_cpu(self, part: np.ndarray, hole: np.ndarray, own: bool,
                between: Callable[[], None] | None = None) -> np.ndarray | None:
        """(under the model's lock) *part* with *hole* filled on the processor at the most pixels the computer's free
        memory holds (`cpu_most`: the part's own where they fit), out of memory there all the same at half as many,
        down to `LAMA_PART_CPU_PX` (``_oom``); its fill scaled back where it was run smaller (`scaled_part`, as
        `_fill`), and the log says so. With the session's model (*own*: it is on the processor) or, where that is on
        the GPU, a copy loaded on the processor in its place for this fill and let go after it (the GPU's put back).
        *between*: as `_try`'s (the pass). None when it cannot run."""
        h, w = part.shape[:2]
        px = h * w
        most = cpu_most(px)
        held = self._model
        if not own:
            self._lent, self._model = held, None  # (the copy on the processor is loaded in its place by `_try`)
        try:
            while True:
                small, small_hole = scaled_part(part, hole, most)
                ran = int(small.shape[0] * small.shape[1])
                if small is not part:
                    analysis.count("lama.full_scaled")
                    LOG.info("inpainting: a part of %d x %d px takes about %d MiB on the processor, %s MiB of the "
                             "computer's are free: filled at %d x %d", w, h, px * LAMA_CPU_MPX_MIB // 1_000_000,
                             free_memory_mib(), small.shape[1], small.shape[0])
                self._oom = False
                filled, _why = self._try("cpu", small, small_hole, between)
                if filled is not None:
                    if small is not part:
                        filled = cv2.resize(filled, (w, h), interpolation=cv2.INTER_CUBIC)
                    return filled
                if not self._oom or ran <= LAMA_PART_CPU_PX:
                    return None
                most = max(LAMA_PART_CPU_PX, ran // 2)
                LOG.info("inpainting: out of the computer's memory at %d x %d: at half as many pixels",
                         small.shape[1], small.shape[0])
        finally:
            if not own:
                self._model, self._lent = held, None
                gc.collect()

    def _now(self, part: np.ndarray, hole: np.ndarray) -> np.ndarray | None:
        """(*later*: the erase the region editor asks for now, `edited_now`) *part* with *hole* filled by the model at
        once on this thread, at the part's size (`_fill` with *full*): with all the processor's threads the session's
        torch takes (not `LATER_THREADS`), at normal priority at least - the person waits for exactly this. A run of
        the pass paused for a turn is given up first: it holds the model's lock while it waits (`_Forward.between`)."""
        self._give_up_paused()
        analysis.count("lama.now")
        return self._fill(part, hole, full=True)

    def _give_up_paused(self) -> None:
        """The runs of the pass paused for a turn (no step waits for them) given up: the editor waits for an erase
        now, and such a run holds the model (*later*: its lock; *mend*: its copy and the memory of its run) while it
        waits (`_Forward.between`)."""
        with self._later_guard:
            for k, other in list(self._later_jobs.items()):
                if not other.done.is_set() and not other.go.is_set():  # (paused: no step waits for it)
                    other.abandoned = True
                    other.go.set()
                    del self._later_jobs[k]
                    analysis.count("refine.abandoned")

    def mends(self) -> bool:
        """Whether a page read along shows an erase asked for in the region editor (`asked_in_editor`) whose fill at
        the part's own size would leave the GPU (`_leaves_gpu`) with the fill a page's own region gets, and owes the
        fill at its size to the pass after the page (`Pipeline.refine`): the pipeline's erase (*mend*) where the page's
        erase runs on a GPU - torch's CUDA GPU (`has_cuda`) or, on a Mac, Apple silicon's this session (`on_apple_gpu`),
        as `runs_here` decides for "auto" -, the model and the pass able to run (`failed`, `later_failed`). Without a
        GPU the pass is *later*'s."""
        return (self.mend and not self.failed and not self.later_failed
                and (has_cuda() or on_apple_gpu() or through_ggml()))

    def _leaves_gpu(self, px: int) -> bool:
        """Whether a fill of a part of *px* pixels at its own size (`_full`) would be made on the processor: LaMa is
        there (a part larger than `LAMA_PART_CPU_PX`, which it fills at once at that size), or its peak on the GPU at
        that size (`ocr.place.lama_peak_mib`) does not fit in what the judgement at the start leaves it
        (`ocr.place.lama_room_mib`; a part no larger than `LAMA_PART_PX` always does)."""
        from ..ocr import place

        model = self._lent if self._lent is not None else self._model
        device = model.device if model is not None else self._device()
        if device == "cpu":
            return px > LAMA_PART_CPU_PX
        return px > LAMA_PART_PX and place.lama_peak_mib(px) > place.lama_room_mib()

    def _shows_first(self, region: TextRegion, part: np.ndarray) -> bool:
        """(*mend*) Whether *region*'s erase on *part*, asked for in the editor, is shown first with the fill a page's
        own region gets, its fill at its size owed (`mends`): read along (not in the pass, `refining`; not what the
        editor asks for now, `editing`), and that fill would leave the GPU (`_leaves_gpu`). Not a region the layout
        model found (`TextRegion.from_model`, "Redraw the picture" set on it): its erase hangs on what its reading found
        (`char_boxes`), which the cache does not keep, and the pass, which letters the page again from the cache, would
        never find it owed (`Pipeline._build_models`) - it is made at once at its size, as before."""
        return (getattr(self._tl, "refining", None) is None and not edited_now(region)
                and not getattr(region, "from_model", False) and self.mends()
                and self._leaves_gpu(int(part.shape[0] * part.shape[1])))

    def _owed_first(self) -> None:
        """(*mend*) The erase just made shows the fill a page's own region gets: the fill at its size owed (`owes`),
        counted as *later*'s first fills are."""
        if not self.failed:
            self.counts["later"] += 1
            self._tl.owes = True
            analysis.count("refine.owed")

    def warm(self) -> bool:
        """Loaded, and run once on a small blank part, ahead of the first page (`Pipeline.warm_page_models`), after the
        gate like any erase. A release asked meanwhile is done once it is over (`release`). Whether it worked. (A page
        that waits for it meanwhile counts the wait as one for the warm-up: ``lama.waits.warm_up``.)"""
        if self.failed or not self.ready():
            return False
        part = np.full((64, 64, 3), 255, np.uint8)
        hole = np.zeros((64, 64), bool)
        hole[16:48, 16:48] = True
        self._warming = threading.get_ident()
        try:
            return self._fill(part, hole) is not None
        finally:
            self._warming = None

    def erase(self, image: np.ndarray, region: TextRegion, mode: str = "fill", white_threshold: int = 225,
              dark_threshold: int = 140, dark: bool = False) -> tuple[int, int, int]:
        """`erase_region`, but for lettering on the art: there the model fills the lettering in place, and the region's
        paper colour is what its lettering is drawn against. What the model filled is kept on the region (memory only)
        and used again while the part of the page it saw is the same (a page lettered again, a preview). Lettering on a
        ground that repeats itself is painted from it (`fill_tone`) and, where that ground is a tone too fine to copy,
        with its shade and grain where they are surely as good as the model (`fill_fine` with the model's hole,
        `FINE_SURE`): no model run, ``counts`` "tone" and "fine", the region ``toned``. For a bubble the model's hole
        leaves out the drawing's lines it took far from the glyphs (`_drawing_out`). A rectangle the person drew,
        resized or moved (`asked_in_editor`) is filled at the part's own size, never refused by the page's budget, and
        kept apart from a fill of the same part made scaled (`_fill` with *full*).

        With *later* (no GPU), where the model would fill a region in (and its memory of it does not hold that very
        window) the region gets the fill there is without the model (`_first_fill`) and the model's fill is owed
        (`owes`); everything before that point is done as with the model, so that the pass, which fills that region
        from the page as it was (`refining`), comes to what the model gives at once. A rectangle of the person's that
        the region editor asks for now (`editing`) is not owed but filled at once (`_now`). A model that cannot run,
        with *later*: every region as with no model.

        With *mend* (a computer with a GPU), a rectangle of the person's read along whose fill at its size would leave
        the GPU (`_shows_first`) gets the fill a page's own region gets - scaled to the cap, the page's budget as for
        any - and its fill at its size is owed (`owes`), made in the pass as *later*'s are (`refining`); that first
        fill is not kept on the region."""
        app = lambda: self.fallback(image, region, mode, white_threshold, dark_threshold, dark)  # noqa: E731
        region.toned = region.refused = False
        self._tl.owes = self._tl.made_now = False
        judged = as_judged(region)
        scale = pagescale.of(region)
        route = erase_route.begin(region)  # (the way and its figures, as the region editor and the report say them)
        if self.failed and self.later:  # (no model for the pass either: the page as with none)
            self.counts["plain"] += 1
            return self._first_fill(image, region, app, dark)
        crossed = False  # (light lettering on a dark ground the drawing crosses: `DARK_CROSSED`)
        if self.failed or not self._on_art(image, region, route):
            if not self.failed and FLAT_RINGS and region.kind in ART_KINDS:
                full = art_mask(image, judged)  # outlined lettering on a flat ground: its ring painted that ground
                route.lettering = 0 if full is None else int(np.count_nonzero(full))
                spread = None if full is None else ground_spread(image, full, scale=scale)
                route.band = spread
                if spread is not None and spread < GROUND_FIT:
                    kept = _keep_lines(image, region, dark, dark_threshold)
                    fill_ground(image, full, scale=scale)
                    analysis.acted(region, "ground_fill")
                    _put_back(image, kept, region)
                    route.way = "ground"
                elif spread is not None and DARK_CROSSED and region.kind in DARK_ART_KINDS:
                    crossed = True
            if not crossed:
                self.counts["plain"] += 1
                route.way = route.way or "fill"
                return app()
            analysis.acted(region, "dark_crossed")
        else:
            if on_paper(image, region):
                self.counts["ground"] += 1
                route.way = "fill"
                return app()
            full = art_mask(image, judged)
            route.lettering = 0 if full is None else int(np.count_nonzero(full))
            if full is None:
                self.counts["weak"] += 1
                route.way = "fill"
                return app()
            spread = ground_spread(image, full, scale=scale)
            route.band = spread
            if spread is not None and spread < GROUND_FIT:
                self.counts["ground"] += 1
                if GROUND_FILL:
                    kept = _keep_lines(image, region, dark, dark_threshold)
                    fill_ground(image, full, scale=scale)  # (strokes, ring and all; the paper fill takes what is left)
                    analysis.acted(region, "ground_fill")
                    _put_back(image, kept, region)
                route.way = "ground" if GROUND_FILL else "fill"
                return app()
        full = _hole(image, region, judged, full)  # (the model's text box too)
        if TONE_FILL and fill_tone(image, full, scale):  # a screentone, a hatching: painted on from round the hole
            self.counts["tone"] += 1
            region.toned = True
            route.way = "tone"
            analysis.acted(region, "tone_fill")
            return paper_colour(*self._crop_mask(image, region), dark)
        # a tone too fine to copy, where its shade and grain are surely as good as the model (`_unsure`): the pieces
        # of the hole holding the lettering painted with them, the rest of it (the drawing it took in) left as drawn
        if FINE_SURE and fill_fine(image, _lettering_pieces(full, region), scale, _glyphs(region, image.shape), full):
            self.counts["fine"] += 1
            region.toned = True
            route.way = "fine"
            analysis.acted(region, "fine_fill")
            return paper_colour(*self._crop_mask(image, region), dark)
        if HOLE_LINES:  # a bubble's: the drawing's lines it took far from the glyphs left as drawn (`_drawing_out`)
            full = _drawing_out(image, full, region, scale)
        x0, y0, x1, y1 = box_of(image, region)
        wx0, wy0, wx1, wy1 = window(image.shape, x0, y0, y1 - y0, x1 - x0)
        part, hole = image[wy0:wy1, wx0:wx1], full[wy0:wy1, wx0:wx1]
        # (a rectangle of the person's, `asked_in_editor` - the picture drawn again as they set it is `fill_hole`'s -:
        # at the part's own size, never refused; the notes at `LAMA_PART_PX`)
        whole = region.kind in MANUAL_KINDS
        key = hashlib.sha1(np.ascontiguousarray(part).tobytes() + np.packbits(hole).tobytes()
                           + (b"full" if whole else b"")).digest()
        kept = region.inpainted
        refining = getattr(self._tl, "refining", None)
        now = self.later and refining is None and whole and edited_now(region)  # (the editor waits for it)
        if isinstance(kept, tuple) and kept[0] == key:
            pixels, where = kept[1], kept[2]
            self._tl.made_now = now or (whole and self.mend)  # (*mend*: a fill at its size, kept)
        elif (self.later or refining is not None) and min(part.shape[:2]) >= SMALLEST:  # (*mend*: in the pass)
            if now:  # (made at once)
                filled = self._now(part, hole)
                if filled is None:  # (the model could not run: as with none)
                    return self._first_fill(image, region, app, dark)
                self._tl.made_now = True
            elif refining is None:  # (the page shown first: the model's fill comes after it, in the pass)
                self.counts["later"] += 1
                self._tl.owes = True
                analysis.count("refine.owed")
                route.way = "later"
                return self._first_fill(image, region, app, dark)
            else:
                filled = self._refine(part, hole, key, refining, full=True) if whole else \
                    self._refine(part, hole, key, refining)
                if filled is None:  # (refused by the page's budget, or the model could not run: the first fill stays)
                    return self._first_fill(image, region, app, dark)
            where, pixels = paste(part, filled, hole)
            region.inpainted = (key, pixels, where)
        else:
            # (*mend*, read along: the fill a page's own region gets, the fill at its size owed - not kept on the
            # region, whose kept fill under *key* is one at its size, the editor's to take)
            first = whole and self.mend and min(part.shape[:2]) >= SMALLEST and self._shows_first(region, part)
            refused = self._refused(part, hole) if min(part.shape[:2]) >= SMALLEST and (first or not whole) else ""
            if refused and crossed:  # (`DARK_CROSSED`: the paper fill, as before it came here)
                self.counts["plain"] += 1
                analysis.count(f"lama.refused.{refused}")
                route.way = "fill"
                return app()
            if refused:  # (the page's budget for LaMa spent: OpenCV's fill, not kept on the region)
                self.counts["telea"] += 1
                analysis.count(f"lama.refused.{refused}")
                analysis.acted(region, "telea")
                region.refused = True  # (lettering set on the page is put back: `Pipeline._erase_or_plate`)
                route.way = "telea"
                where, pixels = paste(part, telea(part, hole), hole)
                part[where] = pixels
                if first:
                    self._owed_first()
                return paper_colour(*self._crop_mask(image, region), dark)
            filled = None
            if min(part.shape[:2]) >= SMALLEST:
                if whole and not first:
                    if self.mend and edited_now(region):  # (the person waits: a run of the pass for it given up)
                        self._give_up_paused()
                    filled = self._fill(part, hole, full=True)
                else:
                    filled = self._fill(part, hole)
            if filled is None:
                if first:
                    self._owed_first()
                self.counts["plain"] += 1
                route.way = "fill"
                return app()
            where, pixels = paste(part, filled, hole)
            if first:
                self._owed_first()
            else:
                region.inpainted = (key, pixels, where)
                self._tl.made_now = whole and self.mend  # (*mend*: a fill at its size owed before is owed no more)
        self.counts["art"] += 1
        analysis.acted(region, "lama")
        route.way = "redrawn"
        part[where] = pixels
        return paper_colour(*self._crop_mask(image, region), dark)

    def fill_hole(self, image: np.ndarray, region: TextRegion, hole: np.ndarray) -> str:
        """The person's own erase "inpaint" (`render.own_erase`, `Pipeline._own_erase`): *hole* (bool, the page: the
        lettering they had taken away, widened or narrowed as they asked) filled in place by the model, in the window
        it sees round the hole (`window`). What came of it: "filled" (the model's fill, or the one kept on the region
        for the very window, `TextRegion.inpainted`); "owed" (*later*, the page shown first: nothing filled here, the
        model's fill owed, `owes`, as `erase` owes one, and the pass fills it from the page as it was, `refining`;
        not while the region editor asks for it, `editing`: then it is filled at once, `_now`); "" (nothing filled:
        the model failed or cannot run, or the page is too small for it, `SMALLEST`). Where nothing is filled the
        caller fills the hole without the model (`own_erase.redraw`); a region whose erase the person chose is never
        put back as drawn (no ``refused``). It is asked for in the editor (`asked_in_editor`): filled at the part's own
        size, and no page's budget refuses it (`_fill` with *full*) - but with *mend*, read along where that fill would
        leave the GPU (`_shows_first`): then "filled" with the fill a page read along gets, or "owed" where the page's
        budget refuses that, and the fill at its size owed (`owes`) to the pass, as with *later*."""
        region.toned = region.refused = False
        self._tl.owes = self._tl.made_now = False
        if self.failed or not hole.any():
            return ""
        ys, xs = np.nonzero(hole)
        x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
        wx0, wy0, wx1, wy1 = window(image.shape, x0, y0, y1 - y0, x1 - x0)
        part, sub = image[wy0:wy1, wx0:wx1], hole[wy0:wy1, wx0:wx1]
        if min(part.shape[:2]) < SMALLEST:
            return ""
        key = hashlib.sha1(np.ascontiguousarray(part).tobytes() + np.packbits(sub).tobytes() + b"own").digest()
        kept = region.inpainted
        refining = getattr(self._tl, "refining", None)
        now = self.later and refining is None and edited_now(region)  # (the editor waits for it)
        if isinstance(kept, tuple) and kept[0] == key:
            pixels, where = kept[1], kept[2]
            self._tl.made_now = now or self.mend  # (*mend*: a fill at its size, kept)
        elif self.later or refining is not None:  # (*mend*: in the pass)
            if now:  # (made at once)
                filled = self._now(part, sub)
                self._tl.made_now = filled is not None
            elif refining is None:  # (the page shown first: the model's fill comes after it, in the pass)
                self.counts["later"] += 1
                self._tl.owes = True
                analysis.count("refine.owed")
                return "owed"
            else:
                filled = self._refine(part, sub, key, refining, full=True)
            if filled is None:
                return ""
            where, pixels = paste(part, filled, sub)
            region.inpainted = (key, pixels, where)
        elif self.mend and self._shows_first(region, part):
            # (*mend*, read along: the fill a page read along gets - scaled to the cap, the page's budget as for any;
            # refused, the caller's fill without the model - its fill at its size owed, the first not kept on the region)
            refused = self._refused(part, sub)
            if refused:
                analysis.count(f"lama.refused.{refused}")
            filled = None if refused else self._fill(part, sub)
            self._owed_first()
            if filled is None:
                return "owed"
            where, pixels = paste(part, filled, sub)
        else:
            if self.mend and edited_now(region):  # (the person waits: a run of the pass for it given up)
                self._give_up_paused()
            filled = self._fill(part, sub, full=True)  # (never refused by the page's budget, at its own size)
            if filled is None:
                return ""
            where, pixels = paste(part, filled, sub)
            region.inpainted = (key, pixels, where)
            self._tl.made_now = self.mend  # (*mend*: a fill at its size owed before is owed no more)
        self.counts["art"] += 1
        part[where] = pixels
        return "filled"

    def _refused(self, part: np.ndarray, hole: np.ndarray) -> str:
        """Why the page's budget refuses LaMa this *part* (`budget.lama_refused`: "" where it may run), counted
        at the pixels it would be run on."""
        from .. import budget

        if budget.current() is None:  # (no page's budget: a tool, a region erased alone)
            return ""
        model = self._lent if self._lent is not None else self._model
        on_gpu = (model.device if model is not None else self._device()) != "cpu"
        cap = LAMA_PART_PX if on_gpu else LAMA_PART_CPU_PX
        return budget.lama_refused(min(cap, int(part.shape[0] * part.shape[1])), int(np.count_nonzero(hole)), on_gpu)

    # ------------------------------------------------------------------ the fill after the page is shown (*later*)
    def owes(self) -> bool:
        """Whether the last `erase` on this thread left the model's fill owed (*later*: `_first_fill` in its place)
        since this was last asked: asked, it is forgotten (asked before an erase, nothing an earlier one left
        counts)."""
        owed = bool(getattr(self._tl, "owes", False))
        self._tl.owes = False
        return owed

    def made_now(self) -> bool:
        """Whether the last `erase` or `fill_hole` on this thread shows the model's fill of an erase the region editor
        asked for now (*later*: made at once, `_now`, or kept from such a fill; *mend*: one made at once at its size,
        so that a fill at its size owed before is owed no more), since this was last asked; as `owes`."""
        made = bool(getattr(self._tl, "made_now", False))
        self._tl.made_now = False
        return made

    def refines(self) -> bool:
        """Whether the refinement pass may run: *later* (or *mend*: for the fills at their size it owes alone), the
        weights are LaMa's (`ready`), and the model has not failed to run in the pass (`later_failed`)."""
        return (self.later or self.mends()) and not self.later_failed and self.ready()

    @contextmanager
    def refining(self, refining: Refining) -> Iterator[Refining]:
        """The erases on this thread meanwhile fill an owed region with the model (*later*; see `Refining`)."""
        before = getattr(self._tl, "refining", None)
        self._tl.refining = refining
        try:
            yield refining
        finally:
            self._tl.refining = before

    def _first_fill(self, image: np.ndarray, region: TextRegion, app: Callable[[], tuple[int, int, int]],
                    dark: bool) -> tuple[int, int, int]:
        """(*later*) The fill *region* gets where the model's is owed, as `Pipeline._erase` erases with no model: a
        tone round lettering on the art painted on (`tone_erase`), else the paper fill (*app*)."""
        toned = tone_erase(image, region, dark)
        if toned is not None:
            region.toned = True
            erase_route.note(region, way="tone")
            return toned
        erase_route.note(region, way="fill")
        return app()

    def _refine(self, part: np.ndarray, hole: np.ndarray, key: bytes, refining: Refining,
                full: bool = False) -> np.ndarray | None:
        """(the pass) *part* with *hole* filled by the model on the processor (`_fill_later`), or None: refused by the
        page's budget for the pass (`budget.lama_refused` with the GPU's limits - its windows, their pixels at
        `LATER_PART_PX` each, the holes' share of the page; no time limit: nobody waits for the pass), charged once for
        a window however often a turn stopped the wait for it; or the model could not run. ``refining.outcome`` says
        which. *full*: an erase asked for in the region editor (`asked_in_editor`), at the part's own size and never
        refused."""
        from .. import budget

        page = refining.budget
        if page is not None and key not in refining.charged and not full:
            with budget.adopt(page):
                why = budget.lama_refused(min(LATER_PART_PX, int(part.shape[0] * part.shape[1])),
                                          int(np.count_nonzero(hole)), True)
            if why:
                refining.outcome = why
                self.counts["dropped"] += 1
                analysis.count(f"refine.refused.{why}")
                return None
            refining.charged.add(key)
        filled = self._fill_later(part, hole, key, refining.cancel, full)
        if filled is None:
            refining.outcome = "failed"
            return None
        refining.outcome = "lama"
        self.counts["refined"] += 1
        return filled

    def _fill_later(self, part: np.ndarray, hole: np.ndarray, key: bytes, cancel: Any = None,
                    full: bool = False) -> np.ndarray | None:
        """(the pass) *part* with *hole* filled by the model, run on a thread of its own (`_forward_later`, at the
        part's own size with *full*) and waited for here until it is done or *cancel* is set: then
        `messages.Cancelled` at once (within 50 ms), the run pauses after the network's layer at work, and the next
        wait for the same window (*key*: what the model sees) lets it go on, or takes its fill. A wait for another
        window gives a paused run up first (`_Forward.between`), so that the model is free for it. None: the model
        could not run."""
        while True:
            with self._later_guard:
                job = self._later_jobs.get(key)
                if job is None or (job.done.is_set() and job.why == GIVEN_UP):
                    for k, other in list(self._later_jobs.items()):
                        if not other.done.is_set():  # (paused by a turn on another window: never asked again)
                            other.abandoned = True
                            other.go.set()
                            del self._later_jobs[k]
                            analysis.count("refine.abandoned")
                    job = _Forward()
                    self._later_jobs[key] = job
                    for old in [k for k, j in self._later_jobs.items() if j.done.is_set() and k != key][:-2]:
                        del self._later_jobs[old]  # (fills a turn left behind, never asked again: the newest two kept)
                    threading.Thread(target=self._forward_later, args=(job, np.array(part), hole.copy(), full),
                                     name="taslation-refine", daemon=True).start()
                job.go.set()
            started = time.perf_counter()
            while not job.done.wait(0.05):
                if cancel is not None and cancel.is_set():
                    job.go.clear()
                    analysis.count("refine.stopped")
                    raise Cancelled
            analysis.count("refine.wait_ms", int(1000 * (time.perf_counter() - started)))
            with self._later_guard:
                if self._later_jobs.get(key) is job:
                    del self._later_jobs[key]
            if job.why != GIVEN_UP:  # (else paused too long just as this wait began: run afresh)
                return job.filled

    def _forward_later(self, job: _Forward, part: np.ndarray, hole: np.ndarray, full: bool = False) -> None:
        """(the pass's thread) The model run on the processor for *job*: below normal priority and on `LATER_THREADS`
        of its threads (`_omp_threads`), the window scaled to `LATER_PART_PX` at the most and its fill scaled back
        (`scaled_part`, as `_fill`) - with *full* (`asked_in_editor`) at its own size, as far as memory holds it
        (`_on_cpu`) -, a layer of the network at a time with *job*'s pause between them (`_Forward.between`). Under
        the model's lock, which no page waits for with *later* (the pages' erases never run it - but the one the region
        editor asks for now, `_now` -; `release` never waits for it). A model that cannot run ends the pass for the
        session (`later_failed`): the pages keep their first fills. A run given up leaves *job* done with no fill. With
        *mend* (a computer with a GPU) never under the session's model or its lock: with a copy of its own
        (`_mend_run`)."""
        try:
            lower_priority(for_good=True)  # (a thread of the run's own, which ends with it)
            _omp_threads(LATER_THREADS)
            if self.mend:
                self._mend_run(job, part, hole, full)
                return
            with self._lock:
                if self.failed or self.later_failed:
                    return
                if full:
                    small = part
                    filled, why = self._on_cpu(part, hole, True, job.between), "failed"
                else:
                    small, small_hole = scaled_part(part, hole, LATER_PART_PX)
                    filled, why = self._try("cpu", small, small_hole, job.between)
                if filled is None:
                    LOG.warning("inpainting failed in the pass after the page (%s): first fills from now on", why)
                    self.later_failed = why or "failed"
                    self._drop("cpu")
                    job.why = self.later_failed
                    return
                if small is not part:
                    filled = cv2.resize(filled, (part.shape[1], part.shape[0]), interpolation=cv2.INTER_CUBIC)
                job.filled = filled
                if self._release_asked:
                    self._release_asked = False
                    self._drop("cpu")
        except _GivenUp:
            job.why = GIVEN_UP
            analysis.count("refine.given_up")
        except Exception as e:  # noqa: BLE001 - the region keeps its first fill
            job.why = type(e).__name__
        finally:
            job.done.set()

    def _mend_run(self, job: _Forward, part: np.ndarray, hole: np.ndarray, full: bool) -> None:
        """(the pass's thread, *mend*: a computer with a GPU) `_forward_later`'s run with a copy of the model loaded on
        the processor for it alone, under a lock of its own (an `ArtEraser` of its own: `_on_cpu` at the part's size
        as far as memory holds it, with *full*), let go after it: the session's model and its lock stay the pages'
        read meanwhile, on the GPU. A copy that cannot run ends the pass for the session (`later_failed`): the regions
        keep the fill a page's own region gets, and such erases are made at once again, as before (`mends`)."""
        if self.failed or self.later_failed:
            return
        apart = ArtEraser(self.models_dir, self.setting, self.fallback)
        try:
            with apart._lock:
                if full:
                    small, filled = part, apart._on_cpu(part, hole, True, job.between)
                else:
                    small, small_hole = scaled_part(part, hole, LATER_PART_PX)
                    filled, _why = apart._try("cpu", small, small_hole, job.between)
        finally:
            apart._drop("cpu")
        if filled is None:
            LOG.warning("inpainting failed in the pass after the page: the editor's erases at once from now on")
            self.later_failed = "failed"
            job.why = self.later_failed
            return
        if small is not part:
            filled = cv2.resize(filled, (part.shape[1], part.shape[0]), interpolation=cv2.INTER_CUBIC)
        job.filled = filled

    @staticmethod
    def _crop_mask(image: np.ndarray, region: TextRegion) -> tuple[np.ndarray, np.ndarray]:
        """The region's crop of *image* and its mask (bool, the crop's size): what its paper colour is judged on."""
        crop = image[region.y0:region.y1, region.x0:region.x1]
        mask = region.mask
        if crop.shape[:2] != mask.shape:
            mask = cv2.resize(mask, (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_NEAREST)
        return crop, mask > 0

    @staticmethod
    def _on_art(image: np.ndarray, region: TextRegion, route: erase_route.Route) -> bool:
        """`on_art` of *region*; for lettering set on the page (`ART_KINDS`) the ring's spread it is judged by kept on
        *route* (`ring_spread`, timed as `on_art` is)."""
        if region.kind not in ART_KINDS:
            return on_art(image, region)
        route.ring = _ring_judged(image, region)
        return route.ring is not None and route.ring >= FLAT_GROUND

    def _drop(self, device: str) -> None:
        from .. import torchdev

        self._model = None
        gc.collect()
        if torchdev.is_xpu(device) or str(device).startswith(torchdev.MPS):  # (the Intel GPU's or Apple silicon's)
            torchdev.empty_cache()
        elif device != "cpu":
            import torch

            torch.cuda.empty_cache()

    def release(self) -> None:
        """Give the model's memory back; the next erase loads it again. Never waits: while the model is at work the
        release is done as soon as it is free."""
        if not self._lock.acquire(blocking=False):
            self._release_asked = True
            return
        try:
            if self._model is not None:
                self._drop(self._model.device)
        finally:
            self._lock.release()


__all__ = ["ART_ERASES", "ArtEraser", "around", "art_mask", "asked_in_editor", "available", "cpu_most", "drawn_on_art",
           "edited_now", "editing", "fill_ground", "free_memory_mib", "has_cuda", "installed", "is_dash", "on_art",
           "on_paper", "paste", "plain_ground", "reach_of", "ring_comp", "runs_here", "window", "with_ring"]
