"""Lettering on the drawing: which regions go to the inpainting, what its mask takes, which model on which device, what
happens when one fails; and the two things that came with it: credits left alone, and no box for a missing glyph."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from taslation import analysis
from taslation.config import LAMA_MODEL, Settings
from taslation.pipeline import Pipeline
from taslation.regions import TextRegion
from taslation.render import artwork
from taslation.render.artwork import ArtEraser, art_mask, is_dash, on_art, ring_comp, window


def region(kind="text", box=(100, 100, 200, 300), **more):
    x0, y0, x1, y1 = box
    return TextRegion(x0=x0, y0=y0, x1=x1, y1=y1, mask=np.full((y1 - y0, x1 - x0), 255, np.uint8), text_box=box, kind=kind, **more)


def flat(value=255, size=(500, 500)):
    return np.full((*size, 3), value, np.uint8)


def toned():
    page = flat(200)
    page[::4] = 90  # a tone: the ground is no flat colour
    return page


def ringed_glyphs(gray, x=40):
    """Dark strokes with a white ring on *gray*."""
    for y in (40, 90, 140):
        cv2.rectangle(gray, (x - 3, y - 3), (x + 23, y + 23), 255, -1)  # a 3 px white outline
        cv2.rectangle(gray, (x, y), (x + 20, y + 20), 0, 3)


# ------------------------------------------------------------------ the lettering's mask
def test_a_glyph_ringed_by_white_is_lettering_even_on_black():
    gray = np.zeros((200, 100), np.uint8)
    ringed_glyphs(gray)
    mask = ring_comp(gray)
    assert mask[50, 40] and mask[100, 40]  # a stroke
    assert mask[38, 38]  # its ring
    assert not mask[100, 5]  # the black around stays


def test_a_dark_area_with_no_ring_is_no_lettering():
    assert not ring_comp(np.full((200, 100), 30, np.uint8)).any()


def test_a_piece_may_be_as_wide_as_its_column_but_no_wider():
    gray = np.full((120, 300), 255, np.uint8)
    gray[50:60, 20:170] = 0  # 150 px: over 1.15 x 120 and no dash in line with a glyph
    assert not ring_comp(gray)[55, 80]
    gray = np.full((200, 300), 255, np.uint8)
    gray[50:60, 20:170] = 0  # the same on a box whose short side is 200: a wide glyph
    assert ring_comp(gray)[55, 80]


def _stats(gray):
    return cv2.connectedComponentsWithStats((gray < 150).astype(np.uint8), connectivity=8)[2]


def test_a_long_dash_in_line_with_a_glyph_is_lettering():
    gray = np.full((400, 200), 255, np.uint8)
    gray[30:60, 90:120] = 0  # the glyph
    gray[70:350, 100:106] = 0  # the dash below it
    st = _stats(gray)
    assert is_dash(st, 2, 200, 400) or is_dash(st, 1, 200, 400)
    assert ring_comp(gray)[200, 102]


def test_a_line_that_touches_the_boxs_edge_or_stands_alone_is_the_drawing():
    alone = np.full((400, 200), 255, np.uint8)
    alone[70:350, 100:106] = 0
    assert not is_dash(_stats(alone), 1, 200, 400)
    edge = np.full((400, 200), 255, np.uint8)
    edge[30:60, 90:120] = 0
    edge[70:400, 100:106] = 0
    st = _stats(edge)
    assert not any(is_dash(st, i, 200, 400) for i in (1, 2) if st[i][3] > 100)


def test_light_lettering_ringed_by_dark_is_found_on_the_negative():
    page = flat(255)
    gray = np.zeros((200, 100), np.uint8)
    ringed_glyphs(gray)
    page[100:300, 100:200] = np.dstack([255 - gray] * 3)
    mask = art_mask(page, region("text-dark", (100, 100, 200, 300)))
    assert mask is not None and mask[150, 140]


def test_a_box_with_too_little_lettering_is_left_alone():
    page = flat(120)
    assert art_mask(page, region()) is None


def test_the_mask_is_of_the_lettering_box_where_there_is_one():
    page = flat(60)  # outlined lettering on dark art
    gray = np.full((200, 100), 60, np.uint8)
    ringed_glyphs(gray)
    page[100:300, 100:200] = np.dstack([gray] * 3)
    r = region("text", (50, 50, 400, 400), letter_box=(100, 100, 200, 300))
    mask = art_mask(page, r)
    assert not mask[:90].any() and not mask[310:].any()


def outlined_on_texture(ring=6):
    """Three glyphs with a white ring of *ring* px on a drawing's texture, and a text block's box drawn round their
    strokes alone (the ring lies past it)."""
    page = drawn()
    for y in (140, 190, 240):
        cv2.rectangle(page, (140 - ring, y - ring), (160 + ring, y + 20 + ring), (255, 255, 255), -1)
        cv2.rectangle(page, (140, y), (160, y + 20), (0, 0, 0), 3)
    return page, region("text", (130, 130, 170, 270), letter_box=(140, 140, 161, 261))


def test_the_hole_takes_the_white_ring_past_a_box_drawn_round_the_strokes():
    """A text block's box holds the strokes and not their ring: the ring is taken all the same, with `GROW` px more,
    so that no white ring is left round the hole for LaMa to draw the glyphs back from; the drawing further off
    stays."""
    page, r = outlined_on_texture(ring=6)
    mask = art_mask(page, r)
    assert mask is not None
    assert mask[150, 134:166].all() and mask[134, 150] and mask[266, 150]  # the ring, past the box on every side
    assert mask[150, 134 - artwork.GROW] and mask[266 + artwork.GROW, 150]  # and a little more
    assert not mask[150, :120].any() and not mask[150, 180:].any() and not mask[:120].any()  # the drawing beyond


def test_a_plain_ground_is_painted_ring_and_all_before_the_paper_fill(tmp_path):
    """Outlined lettering on a flat grey with the panel's lines round it: no model, the hole (strokes and white ring)
    painted the grey of the ground, and the paper fill called for whatever is left."""
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    page = flat(120)
    page[[88, 90, 92, 308, 310, 312], :] = 40  # lines of the panel round the box: it is on the art
    page[:, [88, 90, 92, 208, 210, 212]] = 40
    for y in (140, 190, 240):
        cv2.rectangle(page, (134, y - 6), (166, y + 26), (255, 255, 255), -1)
        cv2.rectangle(page, (140, y), (160, y + 20), (0, 0, 0), 3)
    r = region("text", (100, 100, 200, 300), letter_box=(140, 140, 161, 261))
    eraser.erase(page, r)
    assert eraser.counts["ground"] == 1 and eraser._model.runs == 0 and calls
    assert np.abs(page[130:275, 128:172].astype(int) - 120).max() <= 2  # no ring, no stroke
    assert (page[90, :] == 40).all()  # the panel's lines stay


def test_outlined_lettering_on_a_flat_ground_has_its_ring_painted_that_ground(tmp_path):
    """A flat grey ground is not the art (no model), but the white ring of outlined lettering on it is painted grey
    before the paper fill, which took a thick ring for paper and left it; lettering on white paper stays the fill's."""
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    page = flat(120)
    for y in (140, 190, 240):
        cv2.rectangle(page, (134, y - 6), (166, y + 26), (255, 255, 255), -1)
        cv2.rectangle(page, (140, y), (160, y + 20), (0, 0, 0), 3)
    r = region("text", (100, 100, 200, 300), letter_box=(130, 130, 171, 271))
    assert not on_art(page, r)
    eraser.erase(page, r)
    assert eraser.counts["plain"] == 1 and eraser._model.runs == 0 and len(calls) == 1
    assert np.abs(page[125:280, 125:176].astype(int) - 120).max() <= 2
    white = flat(255)
    cv2.rectangle(white, (140, 140), (160, 160), (0, 0, 0), 3)
    eraser.erase(white, r)
    assert eraser._model.runs == 0 and len(calls) == 2 and (white[:130] == 255).all()


def test_a_shaded_ground_under_the_lettering_is_painted_as_a_shading():
    """`fill_ground` paints the hole with the surface fitted to the band round it: a gradient goes on through it, it is
    not one colour (what the paper fill would paint); `paste` puts the model's pixels on the hole alone."""
    ramp = np.tile(np.linspace(80, 220, 400).round().astype(np.uint8), (300, 1))
    page = np.dstack([ramp] * 3)
    truth = page.copy()
    hole = np.zeros(page.shape[:2], bool)
    hole[100:200, 120:280] = True
    page[hole] = 0
    assert artwork.plain_ground(page, hole) and artwork.fill_ground(page, hole)
    assert np.abs(page.astype(int) - truth).max() <= 2
    where, pixels = artwork.paste(page, np.zeros_like(page), hole)
    assert (where == hole).all() and pixels.shape == (int(hole.sum()), 3)


def test_the_ground_beyond_the_ring_tells_art_from_paper(tmp_path):
    """Outlined lettering on a drawing with a box round its strokes alone: the ground right round the hole is the
    drawing past the ring, so the model takes it (within the box, the ring alone passed for white paper)."""
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    page, r = outlined_on_texture(ring=6)
    eraser.erase(page, r)
    assert eraser.counts["art"] == 1 and not calls


def test_the_window_is_512_more_for_a_larger_box_and_stays_on_the_page():
    assert window((1000, 800), 100, 100, 50, 50) == (0, 0, 512, 512)
    assert window((1000, 800), 700, 900, 50, 50) == (288, 488, 800, 1000)
    x0, y0, x1, y1 = window((1000, 800), 100, 100, 700, 50)
    assert y1 - y0 == 764 and x1 - x0 == 512


# ------------------------------------------------------------------ which regions
@pytest.mark.parametrize("kind", ["text", "text-on-page", "text-dark", "text-on-dark"])
def test_lettering_on_a_tone_goes_to_the_model_on_flat_ground_it_does_not(kind):
    assert on_art(toned(), region(kind))
    assert not on_art(flat(), region(kind))


@pytest.mark.parametrize("kind", ["bubble", "dark-bubble"])
def test_bubbles_stay_on_paper_fill_whatever_lies_round_them(kind):
    assert not on_art(toned(), region(kind))
    assert not on_art(toned(), region(kind, tier=1))


@pytest.mark.parametrize("ground, expected", [(toned, True), (flat, True)])
def test_a_model_bubble_that_could_not_be_closed_always_goes_to_the_model(ground, expected):
    assert on_art(ground(), region("bubble", tier=3)) is expected


def test_a_model_bubble_on_a_white_area_goes_by_its_ground():
    assert on_art(toned(), region("bubble", tier=2))
    assert not on_art(flat(), region("bubble", tier=2))


def narrow_bubble_on_hatching():
    """A tall narrow white bubble (a 3 px outline) on hatching, and a column of glyphs nearly as wide as it: the ring
    round the column's box crosses the outline onto the hatching. The column's box."""
    page = flat(255, (600, 400))
    page[::5] = 60
    cv2.ellipse(page, (200, 300), (34, 150), 0, 0, 360, (255, 255, 255), -1)
    cv2.ellipse(page, (200, 300), (34, 150), 0, 0, 360, (0, 0, 0), 3)
    for y in range(190, 390, 26):
        cv2.rectangle(page, (182, y), (218, y + 18), (0, 0, 0), 4)
    return page, (182, 190, 219, 391)


@pytest.mark.parametrize("kind, tier", [("text-on-page", 0), ("text", 0), ("bubble", 2), ("bubble", 3)])
def test_lettering_on_paper_closed_all_round_stays_with_the_paper_fill(kind, tier):
    """Whatever the detectors called it (text on the page, a model bubble they could not shape), a column in a tall
    narrow bubble is judged on the bubble's paper, not on the hatching its box's ring reaches past the outline: it went
    to the inpainting, which left grey ghosts of the glyphs on the paper."""
    page, box = narrow_bubble_on_hatching()
    found = artwork.closed_interior(page, box)
    assert found is not None
    (wx0, wy0, _wx1, _wy1), inside, _paper = found
    assert inside[300 - wy0, 170 - wx0] and not inside[300 - wy0, 100 - wx0]  # the bubble's paper, not the page's
    assert not on_art(page, region(kind, box, tier=tier, from_model=True))


def test_white_rings_closed_on_the_drawing_are_no_paper():
    """Outlined lettering on a tone: its white rings close on the tone, but hold no paper clear of the ink - it stays
    on the art."""
    page = toned()
    gray = np.ascontiguousarray(page[..., 0])
    ringed_glyphs(gray, 140)
    page = np.repeat(gray[..., None], 3, axis=2)
    box = (137, 37, 164, 164)
    assert artwork.closed_interior(page, box) is None
    assert on_art(page, region("text-on-page", box))


def bubble_with_column(through=False, touching=False, rim=False):
    """A white bubble closed all round, a column of seven glyphs in it and the reading's characters, as a model bubble
    with no shape of its own (tier 3): *through*, a line of the drawing seen through the bubble crosses the column and
    ends inside it (hair); *touching*, the last glyph is joined to the outline; *rim*, the bubble lies on a dark ground
    with a white rim round its outline."""
    page = flat(40 if rim else 255, (600, 400))
    if not rim:
        page[::5] = 60  # a hatching round the bubble
    if rim:
        cv2.ellipse(page, (200, 290), (68, 123), 0, 0, 360, (255, 255, 255), -1)
    cv2.ellipse(page, (200, 290), (60, 115), 0, 0, 360, (255, 255, 255), -1)
    cv2.ellipse(page, (200, 290), (60, 115), 0, 0, 360, (0, 0, 0), 3)
    column = [(188, y, 212, y + 24) for y in range(190, 380, 30)]
    for x0, y0, x1, y1 in column:
        cv2.rectangle(page, (x0 + 2, y0 + 2), (x1 - 3, y1 - 3), (0, 0, 0), 3)
    if through:
        cv2.line(page, (150, 250), (250, 320), (0, 0, 0), 2)
    if touching:
        cv2.line(page, (200, 391), (200, 406), (0, 0, 0), 2)
    r = region("bubble", (182, 186, 218, 398), tier=3, from_model=True, glyph=24.0)
    r.char_boxes = column
    return page, r


@pytest.mark.parametrize("touching, rim", [(False, False), (True, False), (False, True)])
def test_a_white_bubble_the_detectors_could_not_shape_stays_with_the_paper_fill(touching, rim):
    """Paper closed round the lettering of a model bubble with no shape of its own is the bubble's: no ink joined to
    its lettering runs on into it - a glyph joined to the outline, a white rim round the outline, are its edge."""
    page, r = bubble_with_column(touching=touching, rim=rim)
    found = artwork.closed_interior(page, artwork.box_of(page, r))
    assert found is not None and not artwork.see_through(page, r, found)
    assert not on_art(page, r)


def test_a_model_bubble_the_drawing_shows_through_is_on_the_art():
    """A bubble drawn see-through over the drawing: closed all round, but a line of the drawing crosses its lettering
    and runs on inside its paper (hair, a hand, a gun) - lettering on the drawing, whose lines the paper fill cut, not
    closed paper (it goes to the inpainting where that runs)."""
    page, r = bubble_with_column(through=True)
    found = artwork.closed_interior(page, artwork.box_of(page, r))
    assert found is not None and artwork.see_through(page, r, found)
    assert on_art(page, r)
    r.char_boxes = []
    assert not artwork.see_through(page, r, found)  # (without the reading's characters: no)


def joined_bubbles(neck=True):
    """Two white bubbles joined into one on a hatching, the line where they join drawn part of the way across
    (*neck*: the paper runs on between them; else the line closes the small one), a column of lettering in the small
    one: its paper reaches past the window three times its box's size round it, into the large bubble."""
    page = flat(255, (800, 1000))
    page[::5] = 60  # a hatching round the bubbles
    for centre, axes in (((250, 400), (40, 90)), ((400, 400), (120, 110))):
        cv2.ellipse(page, centre, axes, 0, 0, 360, (0, 0, 0), 3)
    for centre, axes in (((250, 400), (37, 87)), ((400, 400), (117, 107))):
        cv2.ellipse(page, centre, axes, 0, 0, 360, (255, 255, 255), -1)
    if neck:
        cv2.line(page, (276, 340), (276, 385), (0, 0, 0), 3)  # the line where they join, open from y 385 to 415
        cv2.line(page, (276, 415), (276, 460), (0, 0, 0), 3)
    else:
        cv2.line(page, (276, 325), (276, 475), (0, 0, 0), 3)
    for y in range(340, 460, 30):
        cv2.rectangle(page, (240, y + 2), (259, y + 21), (0, 0, 0), 3)
    return page, (234, 336, 266, 462)


@pytest.mark.parametrize("neck", [True, False])
def test_lettering_in_one_of_two_joined_bubbles_is_on_their_paper(neck):
    """Lettering in the smaller of two bubbles joined into one: their paper runs past the window three times the
    lettering box's size round it (`CLOSED_REACH`), where it was no closed paper - the ring round the box reached the
    line where they join, the lettering went to the inpainting, and its hole took that line. The paper is looked for
    again in a wider window (`CLOSED_WIDE`): closed paper, the paper fill's."""
    page, box = joined_bubbles(neck)
    found = artwork.closed_interior(page, box)
    assert found is not None
    (wx0, wy0, wx1, _wy1), inside, _paper = found
    assert inside[395 - wy0, 225 - wx0] and not inside[202 - wy0, 250 - wx0]  # the bubbles' paper, not the page's
    assert (wx1 > 450 and inside[395 - wy0, 450 - wx0]) if neck else wx1 < 450  # (closed by the line: as before)
    assert not on_art(page, region("text-on-page", box))  # (the ring round its box reaches the line and the hatching)


def overlapping_pair():
    """Two tall white bubbles on a hatching, the right one drawn over the left one's right side (the outline they
    share, x 242 at y 300), a column of lettering in each by that outline; the left one as a model bubble with no
    shape of its own whose box runs past the shared outline into the right one's paper."""
    page = flat(255, (600, 500))
    page[::5] = 60
    for centre, axes in (((200, 300), (52, 150)), ((292, 300), (50, 140))):
        cv2.ellipse(page, centre, axes, 0, 0, 360, (255, 255, 255), -1)
        cv2.ellipse(page, centre, axes, 0, 0, 360, (0, 0, 0), 3)
    left = [(cx - 12, y, cx + 12, y + 24) for cx in (186, 227) for y in range(205, 400, 30)]
    for x0, y0, x1, y1 in left + [(255, y, 279, y + 24) for y in range(215, 390, 30)]:
        cv2.rectangle(page, (x0 + 2, y0 + 2), (x1 - 3, y1 - 3), (0, 0, 0), 3)
    r = region("bubble", (170, 200, 249, 404), tier=3, from_model=True, glyph=24.0)
    r.char_boxes = left
    return page, r


def test_a_model_bubbles_room_stops_at_the_outline_it_shares_with_the_bubble_over_it():
    """The paper closed round a model bubble's lettering, where its box runs past the outline it shares with a bubble
    drawn over it: the neighbour's paper there is no room of its own (`artwork._own_paper`) - its translation was set
    over that outline and into the neighbour."""
    page, r = overlapping_pair()
    room = artwork.closed_room(page, r)
    assert room is not None
    for y in range(250, 351, 10):  # (the stretch of the outline the two bubbles share)
        edge = 292 - 50 * np.sqrt(1 - ((y - 300) / 140) ** 2)
        assert r.x0 + np.nonzero(room[y - r.y0])[0].max() < edge - 1
    assert room[300 - r.y0, 236 - r.x0]  # (the column by the outline is in it)


def see_through_bubble():
    """A tall bubble drawn over hair: thin strands cross its paper from outline to outline, two of them through
    glyphs of its two columns (heavy ones: solid blocks), as a model bubble with no shape of its own."""
    page = flat(255, (600, 500))
    cv2.ellipse(page, (250, 300), (90, 230), 0, 0, 360, (0, 0, 0), 4)
    glyphs = [(cx - 11, y, cx + 11, y + 22) for cx in (232, 268) for y in range(200, 400, 30)]
    for x0, y0, x1, y1 in glyphs:
        cv2.rectangle(page, (x0, y0), (x1 - 1, y1 - 1), (0, 0, 0), -1)
    for y in (160, 241, 331, 440):  # (two of them through the second and the fifth rows of glyphs)
        cv2.line(page, (100, y), (400, y + 6), (40, 40, 40), 2)
    r = region("bubble", (160, 70, 341, 531), tier=3, from_model=True, glyph=24.0)
    r.text_box = (221, 200, 279, 402)
    return page, r, glyphs


def test_a_bubble_drawn_over_hair_has_the_glyphs_a_strand_runs_through_in_its_room():
    """A strand of hair crossing a model bubble's paper joins the glyphs it runs through to the outline: with the
    holes of the paper closed round its lettering filled before the closing, those glyphs stayed out of its room
    (`artwork.closed_room`) - holes the translation was set round, between them, tiny and off the centre (a font of
    11 under a cap of 30 in a bubble whose lettering had filled 90 x 194 px). Closed over first, they are filled with
    the rest of the lettering; the room still stops at the outline."""
    page, r, glyphs = see_through_bubble()
    room = artwork.closed_room(page, r)
    assert room is not None
    for x0, y0, x1, y1 in glyphs:  # every glyph, those the strands run through too
        assert room[y0 - r.y0:y1 - r.y0, x0 - r.x0:x1 - r.x0].all(), (x0, y0)
    for y in (220, 300, 360):  # (inside the outline, its inner edge at 250 -+ 86 there or nearer)
        row = np.nonzero(room[y - r.y0])[0] + r.x0
        edge = 86 * np.sqrt(1 - ((y - 300) / 226) ** 2)
        assert row.min() > 250 - edge and row.max() < 250 + edge


def test_only_the_paper_that_holds_the_lettering_is_the_bubbles_own_paper():
    """Of the light pieces the grown hole of a model bubble's characters reaches, one it reaches only past the
    characters' own boxes that lies mostly outside the bubble's box is a neighbour's paper (`artwork._own_seeds`):
    the outline between them and the neighbour's lettering were taken for the drawing seen through the bubble."""
    labels = np.zeros((100, 100), np.int32)
    labels[:, :48] = 1  # the bubble's own paper
    labels[:, 52:] = 2  # the paper of a bubble joined to it, past the outline at x 48..51
    r = region("bubble", (10, 10, 54, 90), tier=3, from_model=True, glyph=24.0)
    r.char_boxes = [(20, 20, 44, 44), (24, 50, 48, 74)]
    reached = np.zeros((100, 100), bool)
    reached[16:80, 16:56] = True  # (the hole grown past the last column's boxes, over the outline)
    assert artwork._own_seeds(r, labels, reached, (0, 0)).tolist() == [1]
    r.x1 = 95  # (a box that holds the second piece for the most part: no neighbour's)
    assert artwork._own_seeds(r, labels, reached, (0, 0)).tolist() == [1, 2]


def column_by_outline():
    """A tall white bubble on a hatching, two columns of lettering in it, the right one by the outline, two of its
    glyphs joined to the outline by a stroke and the others a pixel or two from it."""
    page = flat(255, (620, 400))
    page[::5] = 60
    cv2.ellipse(page, (200, 300), (50, 260), 0, 0, 360, (255, 255, 255), -1)
    cv2.ellipse(page, (200, 300), (50, 260), 0, 0, 360, (0, 0, 0), 3)
    column = [(222, y, 246, y + 24) for y in range(230, 360, 30)]
    other = [(170, y, 194, y + 24) for y in range(230, 360, 30)]
    for i, (x0, y0, x1, y1) in enumerate(column + other):
        cv2.rectangle(page, (x0 + 2, y0 + 2), (x1 - 3, y1 - 3), (0, 0, 0), 3)
        if i in (1, 3):
            cv2.line(page, (x1 - 3, y0 + 12), (x1 + 6, y0 + 12), (0, 0, 0), 2)
    ring = np.zeros((620, 400), np.uint8)
    cv2.ellipse(ring, (200, 300), (50, 260), 0, 0, 360, 255, 3)
    return page, column + other, ring[200:400] > 0


def ink_left(page, boxes):
    return [int((page[y0:y1, x0:x1 - 1, 0] < 128).sum()) for x0, y0, x1, y1 in boxes]


def test_a_column_by_a_model_bubbles_outline_is_erased_and_the_outline_kept():
    """A model bubble with no shape of its own (tier 3): the hole of a column set by the outline, its characters'
    boxes grown, took the outline - the paper fill thinned or cut it there. The lines it takes past the characters'
    own boxes stay (`Pipeline._off_lines`); the glyphs joined to the outline go."""
    page, boxes, ring = column_by_outline()
    r = region("bubble", (160, 222, 262, 382), tier=3, from_model=True, glyph=24.0)
    r.char_boxes = boxes
    Pipeline._paper_erase(page, r)
    assert ink_left(page, boxes) == [0] * len(boxes)
    assert (page[200:400, :, 0][ring] < 100).all()


def test_a_big_glyph_of_a_model_bubble_with_no_shape_is_erased_whole_not_kept_as_a_line():
    """A glyph three times the region's size (a shout among its lettering) in a model bubble with no shape of its own:
    a piece as long as a line, but within its own character's box, so lettering the hole takes; the outline stays."""
    page = flat(255, (620, 400))
    cv2.ellipse(page, (200, 300), (120, 260), 0, 0, 360, (0, 0, 0), 3)
    cv2.rectangle(page, (163, 253), (222, 312), (0, 0, 0), 6)  # (strokes straight on as long as an outline's)
    cv2.line(page, (163, 282), (222, 282), (0, 0, 0), 6)
    cv2.rectangle(page, (182, 342), (199, 359), (0, 0, 0), 3)  # (a glyph of the region's size)
    ring = np.zeros((620, 400), np.uint8)
    cv2.ellipse(ring, (200, 300), (120, 260), 0, 0, 360, 255, 3)
    r = region("bubble", (120, 200, 280, 420), tier=3, from_model=True, glyph=22.0)
    r.char_boxes = [(160, 250, 226, 316), (180, 340, 202, 362)]
    Pipeline._paper_erase(page, r)
    assert ink_left(page, r.char_boxes) == [0, 0]
    assert (page[:, :, 0][ring > 0] < 100).all()


def test_a_column_a_model_bubbles_shape_went_round_is_erased_and_its_room_reaches_the_outline():
    """A model bubble with a classical shape that went round the column set by its outline (the glyphs joined to
    the outline): the column is lettering its text box holds (`Pipeline._left_out`: the paper round each glyph, its
    counters left out, the bubble's own), erased whole with its counters, the outline kept - and the room the
    translation is set in reaches over the column's place (`_room_with`), not squeezed beside it."""
    page, boxes, ring = column_by_outline()
    r = region("bubble", (148, 36, 253, 565), tier=1, from_model=True, glyph=24.0)
    r.text_box = (165, 226, 250, 360)
    shape = np.zeros((r.height, r.width), np.uint8)
    cv2.ellipse(shape, (200 - r.x0, 300 - r.y0), (46, 256), 0, 0, 360, 255, -1)
    shape[:, 218 - r.x0:] = 0  # (round the column by the outline)
    r.mask = shape
    Pipeline._paper_erase(page, r)
    assert ink_left(page, boxes) == [0] * len(boxes)
    assert (page[200:400, :, 0][ring] < 100).all()
    assert (r.mask[230 - r.y0:350 - r.y0, 224 - r.x0:244 - r.x0] > 0).all()


def test_where_the_reading_gave_its_characters_ink_joined_to_the_outline_outside_them_stays():
    """The same column with the reading's character boxes: the glyphs joined to the outline that lie in one of them
    go (`JOINED_CHAR`), one the reading found no character at stays - a stretch of a thin outline, a tail's tip at
    the text box's edge lay outside them all, and was erased."""
    for found in (range(10), [k for k in range(10) if k != 3]):
        page, boxes, ring = column_by_outline()
        r = region("bubble", (148, 36, 253, 565), tier=1, from_model=True, glyph=24.0)
        r.text_box = (165, 226, 250, 360)
        shape = np.zeros((r.height, r.width), np.uint8)
        cv2.ellipse(shape, (200 - r.x0, 300 - r.y0), (46, 256), 0, 0, 360, 255, -1)
        shape[:, 218 - r.x0:] = 0
        r.mask = shape
        r.char_boxes = [boxes[k] for k in found]
        Pipeline._paper_erase(page, r)
        left = ink_left(page, boxes[:5])
        assert (page[200:400, :, 0][ring] < 100).all()
        if len(found) == 10:
            assert left == [0] * 5
        else:
            assert left[3] > 100 and left[1] == 0


def bubble_on_dark_tone():
    """A tall white bubble with a thick outline on a dark tone (seven pixels of ten a grey the outline's pieces join
    up with, no ink: only the rest light), its classical shape inside the outline, its text box reaching the
    outline's curved ends."""
    rng = np.random.default_rng(3)
    page = np.where(rng.random((260, 200)) < 0.7, 150, 230).astype(np.uint8)[..., None].repeat(3, axis=2)
    cv2.ellipse(page, (100, 130), (55, 95), 0, 0, 360, (255, 255, 255), -1)
    cv2.ellipse(page, (100, 130), (55, 95), 0, 0, 360, (0, 0, 0), 4)
    ring = np.zeros((260, 200), np.uint8)
    cv2.ellipse(ring, (100, 130), (55, 95), 0, 0, 360, 255, 2)
    r = region("bubble", (35, 25, 165, 235), tier=0, from_model=True, glyph=18.0)
    r.text_box = (50, 50, 150, 210)
    shape = np.zeros((r.height, r.width), np.uint8)
    cv2.ellipse(shape, (100 - r.x0, 130 - r.y0), (51, 91), 0, 0, 360, 255, -1)
    r.mask = shape
    return page, r, ring > 0


def test_a_model_bubbles_outline_on_a_dark_tone_is_no_lettering_joined_to_it():
    """The outline's curved ends inside the text box, cut from what of it runs straight on, have the bubble's paper
    on one side and the tone on the other: the tone's light alone left the paper most of the ring round them, and
    they were taken for glyphs joined to the outline - the erase wiped the outline there and the room grew over it.
    The ring holds the tone's dark too, and a sliver of the outline's inner edge along its straight run (that run much
    of what is round it) is no glyph either: the outline stays, and so does the room."""
    page, r, ring = bubble_on_dark_tone()
    shape = r.mask.copy()
    left = Pipeline._left_out(page, r)
    assert left is None or not (left & ring[r.y0:r.y1, r.x0:r.x1]).any()
    Pipeline._paper_erase(page, r)
    assert (page[:, :, 0][ring] < 100).all()
    assert (r.mask == shape).all()


def test_a_tails_tip_by_the_foot_of_a_model_bubbles_text_box_is_no_lettering_joined_to_the_outline():
    """A tail's tip drawn into the bubble from its outline, the model's text box ending a pixel or two into it: it has
    the bubble's paper all round it, as a glyph joined to the outline has, but the text box holds hardly any of it
    (`JOINED_HELD`) - it stays, and the room does not grow over it."""
    page = flat(255, (260, 200))
    cv2.rectangle(page, (45, 40), (155, 220), (0, 0, 0), 3)
    tip = np.array([(47, 183), (47, 199), (66, 191)], np.int32)
    cv2.fillPoly(page, [tip], (0, 0, 0))
    r = region("bubble", (35, 25, 165, 235), tier=0, from_model=True, glyph=17.0)
    r.text_box = (60, 50, 140, 185)
    shape = np.zeros((r.height, r.width), np.uint8)
    shape[44 - r.y0:217 - r.y0, 49 - r.x0:152 - r.x0] = 255
    shape[page[r.y0:r.y1, r.x0:r.x1, 0] < 200] = 0
    r.mask = shape.copy()
    inked = page[:, :, 0] < 100
    drawn = np.zeros(inked.shape, bool)
    cv2.fillPoly(drawn.view(np.uint8), [tip], 1)
    left = Pipeline._left_out(page, r)
    assert left is None or not (left & drawn[r.y0:r.y1, r.x0:r.x1]).any()
    Pipeline._paper_erase(page, r)
    assert (page[:, :, 0][drawn & inked] < 100).all()
    assert (r.mask == shape).all()


def test_a_stretch_of_a_thin_outline_whose_gap_lets_the_page_in_is_no_glyph_joined_to_it():
    """A thin outline with a gap of a pixel or two (its anti-aliasing, a page shown small) has the bubble's paper on
    both sides of its stretches: the one from the gap to the corner, too short to run straight on as the outline does
    elsewhere, was taken for a glyph joined to the outline and erased. It is longer than a glyph and a half
    (`JOINED_LONGEST`): it stays."""
    page = flat(255, (260, 200))
    cv2.rectangle(page, (45, 40), (155, 220), (0, 0, 0), 1)
    page[180:182, 155] = 255  # (the gap in the right side: the page beyond lets in)
    r = region("bubble", (35, 25, 185, 235), tier=0, from_model=True, glyph=17.0)
    r.text_box = (60, 50, 172, 210)
    shape = np.zeros((r.height, r.width), np.uint8)
    shape[44 - r.y0:217 - r.y0, 49 - r.x0:152 - r.x0] = 255
    r.mask = shape.copy()
    stretch = np.zeros(page.shape[:2], bool)
    stretch[182:220, 155] = True
    left = Pipeline._left_out(page, r)
    assert left is None or not (left & stretch[r.y0:r.y1, r.x0:r.x1]).any()
    Pipeline._paper_erase(page, r)
    assert (page[:, :, 0][stretch] < 100).all()


def test_a_room_grown_over_a_column_stops_short_of_a_line_by_the_box_edge():
    """The room a model bubble's translation is set in, grown over the column its shape left out (`_room_with`), is
    closed with nothing beyond the region's box: a closing at the box's edge took that edge for the room's and filled
    in up to it - over a panel's border lying there, which the next erase of the region wiped."""
    from taslation import pipeline

    mask = np.zeros((120, 80), np.uint8)
    mask[10:110, 8:73] = 255  # (the shape up to a panel's border at columns 74 to 76, the box's edge at 80)
    extra = np.zeros((120, 80), bool)
    extra[40:60, 2:6] = True  # (the column taken)
    room = pipeline._room_with(mask, extra, 20.0)
    assert room[40:60, 2:73].all()  # (the gap between the shape and the column closed)
    assert not room[:, 73:].any()


def test_a_room_grown_to_a_piece_taken_beyond_the_outline_stops_at_the_outline():
    """A piece of the drawing just past the outline that the shape's erase took as lettering (`Pipeline._left_out`):
    the room grows over the bubble's own paper alone (`_room_with` with `_own_ground` of the erased page), not over
    the outline to it - the next erase of the region painted the outline there."""
    from taslation import pipeline

    linked = np.zeros((120, 120), np.uint8)
    cv2.circle(linked, (60, 60), 45, 1, 3)
    mask = np.zeros((120, 120), np.uint8)
    cv2.circle(mask, (60, 60), 42, 255, -1)
    extra = np.zeros((120, 120), bool)
    extra[8:13, 58:64] = True  # (beyond the outline's top, rows 14 to 16)
    room = pipeline._room_with(mask, extra, 20.0, pipeline._own_ground(linked > 0, mask))
    assert (room[mask > 0] > 0).all()
    assert not room[:17, 50:70].any()


def test_paper_open_to_the_page_past_the_wider_window_is_no_closed_paper():
    """Paper that runs on past the wider window too (out to the page's white ground) is no closed paper."""
    page, box = joined_bubbles()
    page[380:420, 400:1000] = 255  # the large bubble opened to the page's edge
    assert artwork.closed_interior(page, box) is None


@pytest.mark.parametrize("kind", ["manual", "manual-dark"])
def test_a_readers_rectangle_goes_by_its_ground_as_a_detected_region(kind):
    """(tests/test_drawn_on_art.py: in a bubble, out of one, on a flat box.)"""
    assert on_art(toned(), region(kind))
    assert not on_art(flat(), region(kind))


def test_a_cached_region_stays_with_the_paper_fill():
    assert not on_art(toned(), region("cached"))


# ------------------------------------------------------------------ the model's handling
class FakeModel:
    """Fills every hole with grey, or fails."""

    def __init__(self, fails=False, device="cpu"):
        self.fails = fails
        self.runs = 0
        self.device = device

    def run(self, image, mask):
        self.runs += 1
        if self.fails:
            raise RuntimeError("no memory")
        out = image.copy()
        out[mask] = 128
        return out


def drawn(size=(500, 500)):
    """A ground with a drawing's texture: no colour, no shading, no lettering."""
    noise = np.random.default_rng(7).integers(150, 256, size, dtype=np.uint8)
    return np.dstack([cv2.GaussianBlur(noise, (0, 0), 1.0)] * 3)


def lettered(ground=None):
    """Outlined lettering on *ground* (by default a drawing's texture) in the box (100, 100, 200, 300)."""
    page = drawn() if ground is None else ground
    gray = np.ascontiguousarray(page[100:300, 100:200, 0])
    ringed_glyphs(gray)
    page[100:300, 100:200] = np.dstack([gray] * 3)
    return page


def fallback_calls():
    calls = []

    def erase(image, region, *args):
        calls.append(args)
        return (1, 2, 3)
    return calls, erase


def test_the_model_fills_the_lettering_only(tmp_path):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    page = lettered()
    before = page.copy()
    bg = eraser.erase(page, region())
    assert not calls and eraser.counts["art"] == 1 and len(bg) == 3
    changed = (page != before).any(axis=2)
    assert changed[100:300, 100:200].any() and not changed[:90].any() and not changed[:, :90].any()
    assert (page[changed] == 128).all()


def test_a_region_on_flat_ground_goes_to_the_app_with_all_it_was_given(tmp_path):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    assert eraser.erase(flat(), region(), "fill", 225, 140, False) == (1, 2, 3)
    assert calls == [("fill", 225, 140, False)] and eraser._model.runs == 0


@pytest.mark.parametrize("ground", ["black", "white", "gradient"])
def test_lettering_on_a_flat_or_shaded_ground_goes_to_the_app(tmp_path, ground):
    """A black panel, a white one, a smooth gradient: the paper fill paints what lay there, the model would blotch it."""
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    page = {"black": flat(0), "white": flat(255),
            "gradient": np.repeat(np.linspace(40, 220, 500).astype(np.uint8)[:, None, None], 500, axis=1).repeat(3, axis=2)}[ground]
    page[[88, 90, 92, 308, 310, 312], :] = 128  # lines of the panel's drawing round the box: it is on the art
    page[:, [88, 90, 92, 208, 210, 212]] = 128
    page = lettered(page)
    # (on the white panel the lines close a white box round the lettering: on paper as such, `closed_interior`)
    assert on_art(page, region()) is (ground != "white")
    eraser.erase(page, region())
    assert calls and eraser.counts["ground" if ground != "white" else "plain"] == 1 and eraser._model.runs == 0


def test_too_little_lettering_goes_to_the_app(tmp_path):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    page = np.repeat(np.linspace(160, 250, 500).astype(np.uint8)[None, :, None], 500, axis=0).repeat(3, axis=2)
    eraser.erase(page, region())
    assert calls and eraser.counts["weak"] == 1


def test_a_page_too_small_for_the_models_goes_to_the_app(tmp_path):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    page = lettered()[:230]
    eraser.erase(page, region("text", (100, 20, 200, 200)))
    assert calls and eraser._model.runs == 0 and not eraser.failed


def test_no_model_at_all_leaves_the_page_to_the_app(tmp_path):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    assert eraser.erase(lettered(), region()) == (1, 2, 3)
    assert eraser.failed and not eraser.ready()


def test_a_failure_on_the_gpu_moves_to_the_cpu(tmp_path, monkeypatch):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel(fails=True, device="cuda")
    devices = []

    def load(device):
        devices.append(device)
        eraser._model = FakeModel()

    monkeypatch.setattr(eraser, "_load", load)
    eraser.erase(lettered(), region())
    assert devices == ["cpu"] and not calls and eraser.counts["art"] == 1 and not eraser.failed


@pytest.fixture
def cache(monkeypatch):
    """torch's caching allocator as a stand-in: *reserved* and *allocated* MiB, and how often it was emptied."""
    import torch

    state = SimpleNamespace(initialized=True, reserved=1000, allocated=800, emptied=0)
    monkeypatch.setattr(torch.cuda, "is_initialized", lambda: state.initialized)
    monkeypatch.setattr(torch.cuda, "memory_reserved", lambda *a: state.reserved * 2 ** 20)
    monkeypatch.setattr(torch.cuda, "memory_allocated", lambda *a: state.allocated * 2 ** 20)

    def empty():
        state.emptied += 1
        state.reserved = state.allocated
    monkeypatch.setattr(torch.cuda, "empty_cache", empty)
    return state


def test_more_than_128_mib_left_idle_is_given_back(cache):
    assert artwork.give_back_idle() and cache.emptied == 1 and cache.reserved == 800  # 200 idle
    cache.reserved = 800 + artwork.IDLE_MIB
    assert not artwork.give_back_idle() and cache.emptied == 1  # (128: kept)
    cache.reserved, cache.initialized = 2000, False
    assert not artwork.give_back_idle() and cache.emptied == 1  # (no CUDA in use: nothing asked)


def test_a_window_filled_on_the_gpu_gives_its_idle_memory_back_and_one_on_the_cpu_does_not(tmp_path, cache):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel(device="cuda")
    eraser.erase(lettered(), region())
    assert eraser.counts["art"] == 1 and cache.emptied == 1
    cache.reserved = 1000
    eraser._model = FakeModel(device="cpu")
    eraser.erase(lettered(), region())
    assert eraser.counts["art"] == 2 and cache.emptied == 1 and not calls


def test_a_cache_that_cannot_be_read_leaves_the_window_filled(tmp_path, monkeypatch):
    import torch

    monkeypatch.setattr(torch.cuda, "is_initialized", lambda: True)
    monkeypatch.setattr(torch.cuda, "memory_reserved", lambda *a: 1 / 0)
    assert not artwork.give_back_idle()
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel(device="cuda")
    eraser.erase(lettered(), region())
    assert eraser.counts["art"] == 1 and not calls and not eraser.failed


def test_a_failure_on_the_cpu_gives_up_for_good(tmp_path):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    model = eraser._model = FakeModel(fails=True)
    eraser.erase(lettered(), region())
    assert calls and eraser.failed and eraser._model is None  # (and its memory given back)
    eraser.erase(lettered(), region())
    assert len(calls) == 2 and model.runs == 1


def test_release_gives_the_model_back_and_the_next_erase_loads_it(tmp_path, monkeypatch):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    eraser.release()
    assert eraser._model is None
    eraser.release()
    loaded = []
    monkeypatch.setattr(eraser, "_load", lambda device: (loaded.append(device), setattr(eraser, "_model", FakeModel())))
    eraser.erase(lettered(), region())
    assert loaded == [ArtEraser._device()]  # the device torch has


# ------------------------------------------------------------------ the rule: where the erase runs (art_erase)
def _weights(folder: Path) -> Path:
    """LaMa's weights as a file that only exists (nothing in this part of the tests loads it)."""
    (folder / LAMA_MODEL.dirname).mkdir(parents=True, exist_ok=True)
    (folder / LAMA_MODEL.dirname / LAMA_MODEL.installed[0]).write_bytes(b"x")
    return folder


@pytest.fixture
def torch_says(monkeypatch):
    """Stands in for torch's answer to whether it has a CUDA GPU (`torch.cuda.is_available`), counting the asks; the
    rule's own memory of it starts empty (the suite's fixture already set it so for a ``page_models`` test)."""
    import torch

    asked = []

    def answer(value: bool) -> list:
        def is_available():
            asked.append(1)
            return value

        monkeypatch.setattr(torch.cuda, "is_available", is_available)
        monkeypatch.setattr(artwork, "_cuda", None)
        return asked
    return answer


@pytest.mark.page_models
@pytest.mark.parametrize("gpu", [True, False], ids=["gpu", "no-gpu"])
def test_auto_runs_lama_only_with_a_gpu_lama_always_and_off_never(tmp_path, torch_says, gpu):
    asked = torch_says(gpu)
    _weights(tmp_path)
    assert artwork.available(tmp_path, "auto") is gpu and artwork.available(tmp_path) is gpu  # ("auto": the default)
    assert artwork.available(tmp_path, "lama") and not artwork.available(tmp_path, "off")
    assert artwork.runs_here("auto") is gpu and artwork.runs_here("lama") and not artwork.runs_here("off")
    assert len(asked) == 1  # torch asked once, and only for "auto"
    assert artwork.available(tmp_path, "auto", cuda=not gpu) is (not gpu)  # (a caller that knows says so)
    assert not (tmp_path / LAMA_MODEL.dirname / LAMA_MODEL.files[0][0]).exists()  # the checkpoint is not needed


@pytest.mark.page_models
@pytest.mark.parametrize("gpu", [True, False], ids=["gpu", "no-gpu"])
def test_without_lamas_weights_nothing_runs_and_torch_is_not_asked(tmp_path, torch_says, gpu):
    asked = torch_says(gpu)
    assert not any(artwork.available(tmp_path, setting) for setting in artwork.ART_ERASES)
    assert asked == []


@pytest.mark.page_models
def test_off_and_lama_and_the_settings_themselves_never_ask_torch(tmp_path, torch_says):
    asked = torch_says(True)
    assert artwork.runs_here("lama") and not artwork.runs_here("off")
    s = Settings(state_dir=tmp_path)
    s.validate()
    (tmp_path / "taslation.toml").write_text('art_erase = "auto"\n', encoding="utf-8")
    assert Settings.from_toml(tmp_path / "taslation.toml").art_erase == "auto" == s.art_erase
    assert asked == []


@pytest.mark.page_models
def test_a_torch_that_cannot_say_counts_as_no_gpu(torch_says, monkeypatch):
    import torch

    torch_says(True)

    def broken():
        raise RuntimeError("no driver")

    monkeypatch.setattr(torch.cuda, "is_available", broken)
    assert not artwork.has_cuda() and not artwork.runs_here("auto")


def _art_page() -> tuple[np.ndarray, TextRegion]:
    """Lettering on a tone (a region `on_art`), as LaMa would take it out if it ran."""
    page = lettered()
    r = region()
    assert on_art(page, r) and art_mask(page, r) is not None
    return page, r


@pytest.mark.page_models
def test_the_default_on_a_computer_without_a_gpu_letters_without_the_model_and_owes_it(tmp_path, torch_says,
                                                                                      monkeypatch, sample_page):
    """Weights installed and every page model allowed to come, but no CUDA: the default settings make the erase whose
    model fill comes after the page is shown (`ArtEraser.later`) and no layout model, never load LaMa while a page is
    lettered, and owe the model's fill of lettering on the drawing; "auto" for the layout model and the default before
    0.2.0 letter the very same; art_erase "off" makes no eraser at all."""
    from helpers import EN_TEXTS, FakeOcr

    from taslation.config import PAGE_MODELS
    from taslation.translate import DictTranslator

    torch_says(False)
    for model in PAGE_MODELS:  # (the layout model too: "auto" for it would follow the erase)
        for name in model.installed or [n for n, _sha in model.files]:
            (tmp_path / "models" / model.dirname).mkdir(parents=True, exist_ok=True)
            (tmp_path / "models" / model.dirname / name).write_bytes(b"x")
    monkeypatch.setattr(ArtEraser, "_load", lambda self, device: pytest.fail("LaMa was loaded"))
    out = {}
    for name, extra in (("default", {}), ("off", {"art_erase": "off"}), ("auto, auto", {"detect_model": "auto"}),
                        ("the default before 0.2.0", {"detect_model": "off"})):
        s = Settings(state_dir=tmp_path / name, models_dir=tmp_path / "models", **extra)
        p = Pipeline(s, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS), cache=None)
        assert p.layout is None, name
        if name == "off":
            assert p.art_eraser is None
            continue
        assert p.art_eraser is not None and p.art_eraser.later, name
        page, r = _art_page()
        p.letter_region(page, r, "Hello")
        assert p.art_eraser.counts["later"] == 1, name
        out[name] = (page.tobytes(), np.asarray(p.process(sample_page, use_cache=False).image).tobytes())
    assert out["default"] == out["auto, auto"] == out["the default before 0.2.0"]


@pytest.mark.page_models
def test_the_default_where_the_page_models_were_declined_letters_byte_for_byte_as_before(tmp_path, torch_says,
                                                                                         monkeypatch, sample_page):
    """A computer with a GPU where the person answered no to the two page models at the installation: the default
    settings make neither model and letter the page exactly as the defaults before 0.2.0 (detect_model "off")."""
    from helpers import EN_TEXTS, FakeOcr

    from taslation.translate import DictTranslator

    torch_says(True)
    monkeypatch.setattr(ArtEraser, "_load", lambda self, device: pytest.fail("LaMa was loaded"))
    out = {}
    for name, extra in (("default", {}), ("the default before 0.2.0", {"detect_model": "off"})):
        s = Settings(state_dir=tmp_path / name, models_dir=tmp_path / "models", **extra)
        p = Pipeline(s, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS), cache=None)
        assert p.art_eraser is None and p.layout is None, name
        page, r = _art_page()
        p.letter_region(page, r, "Hello")
        out[name] = (page.tobytes(), np.asarray(p.process(sample_page, use_cache=False).image).tobytes())
    assert out["default"] == out["the default before 0.2.0"]


def test_the_network_has_the_checkpoints_tensors_and_keeps_the_size_it_was_given():
    import torch

    from taslation.render import lama

    net = lama.Lama()
    names = {k for k in net.state_dict() if not k.endswith("num_batches_tracked")}
    assert len(names) == 837 and "model.5.conv1.ffc.convg2g.fu.conv_layer.weight" in names
    assert tuple(net.state_dict()["model.4.ffc.convl2g.weight"].shape) == (384, 256, 3, 3)
    model = lama.LamaInpainter.__new__(lama.LamaInpainter)
    model.device, model.net = "cpu", net.eval()
    image = np.full((37, 53, 3), 128, np.uint8)
    out = model.run(image, np.zeros((37, 53), bool))
    assert out.shape == image.shape and out.dtype == np.uint8
    assert torch.get_num_threads() >= 1


def test_the_fourier_unit_gives_back_what_a_neutral_spectral_step_leaves_alone():
    """With the spectral convolution set to pass its input through and nothing clipped, the unit is the identity: the
    real inverse FFT undoes the forward one (the network as trained, not an export's variant)."""
    import torch

    from taslation.render.lama import FourierUnit

    unit = FourierUnit(2).eval()
    with torch.no_grad():
        unit.conv_layer.weight.copy_(torch.eye(4)[:, :, None, None])
        unit.bn.running_mean.zero_(); unit.bn.running_var.fill_(1 - 1e-5); unit.bn.weight.fill_(1); unit.bn.bias.zero_()
        unit.relu = torch.nn.Identity()
        x = torch.randn(1, 2, 8, 6)
        assert torch.allclose(unit(x), x, atol=1e-5)


def test_weights_of_another_network_are_refused(tmp_path):
    import torch
    from safetensors.torch import save_file

    from taslation.render import lama

    save_file({"model.1.ffc.convl2l.weight": torch.zeros(64, 4, 7, 7)}, str(tmp_path / "w.safetensors"))
    with pytest.raises(ValueError, match="not this network"):
        lama.load(tmp_path / "w.safetensors", "cpu")


def _window():
    """A small window of a drawing with lettering on it, and the lettering's hole."""
    part = lettered()[80:200, 60:220].copy()
    gray = cv2.cvtColor(part, cv2.COLOR_RGB2GRAY)
    hole = cv2.dilate((gray < 60).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    return part, hole


def _inpainters(monkeypatch, net, device="cpu"):
    """(the plain layout's inpainter, the program's) on *device*, both of *net*'s weights."""
    import copy

    from taslation.render import lama

    monkeypatch.setattr(lama, "load", lambda path, device: copy.deepcopy(net))
    monkeypatch.setattr(lama, "CPU_CHANNELS_LAST", False)
    plain = lama.LamaInpainter(Path("w.safetensors"), device)
    monkeypatch.setattr(lama, "CPU_CHANNELS_LAST", True)
    return plain, lama.LamaInpainter(Path("w.safetensors"), device)


def test_on_the_processor_the_network_runs_channels_last_and_fills_as_the_plain_layout_does(monkeypatch):
    """On the processor the weights and the input are channels last (faster there): the picture within one grey level
    of the plain layout's, the run a layer at a time (the pass after the page) the same picture as the whole run."""
    torch = pytest.importorskip("torch")
    from taslation.render import lama

    torch.manual_seed(4)
    net = lama.Lama().eval()
    with torch.no_grad():  # (norms with statistics of their own: a fresh network's are the identity's)
        g = torch.Generator().manual_seed(5)
        for m in net.modules():
            if isinstance(m, torch.nn.BatchNorm2d):
                n = m.num_features
                m.running_mean.copy_(torch.randn(n, generator=g) * 0.1)
                m.running_var.copy_(torch.rand(n, generator=g) + 0.5)
    plain, last = _inpainters(monkeypatch, net)
    assert not plain.channels_last and last.channels_last
    weight = last.net.model[1].ffc.convl2l.weight
    assert weight.is_contiguous(memory_format=torch.channels_last) and not weight.is_contiguous()
    part, hole = _window()
    a, b = plain.run(part, hole), last.run(part, hole)
    assert a.shape == b.shape == part.shape and a.dtype == b.dtype == np.uint8
    assert int(np.abs(a.astype(np.int16) - b.astype(np.int16)).max()) <= 1
    assert np.array_equal(last.run(part, hole, between=lambda: None), b)


def test_on_a_gpu_the_network_keeps_its_plain_layout(monkeypatch):
    """CUDA ran 38 % slower channels last; an experimental GPU keeps the layout it was tried with."""
    torch = pytest.importorskip("torch")
    from taslation.render import lama

    net = lama.Lama().eval()
    for device in ("cuda", "xpu"):
        _plain, model = _inpainters(monkeypatch, net, device)
        assert not model.channels_last and model.net.model[1].ffc.convl2l.weight.is_contiguous()


@pytest.mark.skipif(bool(LAMA_MODEL.missing(Settings().models_dir)), reason="LaMa not set up")
def test_the_real_model_channels_last_fills_within_one_grey_level(monkeypatch):
    from taslation.render import lama

    path = Settings().models_dir / LAMA_MODEL.dirname / LAMA_MODEL.installed[0]
    monkeypatch.setattr(lama, "CPU_CHANNELS_LAST", False)
    plain = lama.LamaInpainter(path, "cpu")
    monkeypatch.setattr(lama, "CPU_CHANNELS_LAST", True)
    last = lama.LamaInpainter(path, "cpu")
    part, hole = _window()
    a, b = plain.run(part, hole), last.run(part, hole)
    d = np.abs(a.astype(np.int16) - b.astype(np.int16))
    assert int(d.max()) <= 1 and float(d[hole].mean()) < 0.05 and (a[hole] != part[hole]).any()


# ------------------------------------------------------------------ in the pipeline
def test_an_early_look_skips_the_model_and_the_finished_page_does_not(settings):
    p = Pipeline(settings, translator=None, cache=None)
    used = []
    p.art_eraser = SimpleNamespace(erase=lambda *a: used.append("model") or (255, 255, 255), release=lambda: None)
    page = flat(255, (400, 400))
    r = region("text", (50, 50, 150, 250))
    p.letter_region(page, r, "Hello", quick=True)
    assert used == []
    p.letter_region(page, r, "Hello")
    assert used == ["model"]


def test_classic_stays_byte_for_byte_with_the_models_folder_full(settings, monkeypatch):
    monkeypatch.setattr(artwork, "available", lambda *a: True)
    settings.erase_mode = "classic"
    assert Pipeline(settings, translator=None, cache=None).art_eraser is None


# ------------------------------------------------------------------ the real model
REAL = Settings()
needs_lama = pytest.mark.skipif(bool(LAMA_MODEL.missing(REAL.models_dir)), reason="LaMa not set up")


@needs_lama
def test_the_real_model_takes_the_lettering_off_a_tone():
    page = lettered()
    eraser = ArtEraser(REAL.models_dir, "lama")
    before = page.copy()
    eraser.erase(page, region())
    eraser.release()
    assert eraser.counts["art"] == 1 and not eraser.failed
    assert (page != before).any()


@needs_lama
def test_lama_under_the_network_guard_and_without_onnx_runtime():
    """Loading and running LaMa try nothing online, and nothing imports ONNX Runtime."""
    code = """
import sys
from taslation import netguard
netguard.install()
import numpy as np
from taslation.config import Settings
from taslation.render.artwork import ArtEraser
e = ArtEraser(Settings().models_dir, "lama")
e._load("cpu")
out = e._model.run(np.full((256, 256, 3), 200, np.uint8), np.zeros((256, 256), bool))
assert out.shape == (256, 256, 3)
assert not netguard._state.blocked, netguard._state.blocked
assert "onnxruntime" not in sys.modules and "onnx" not in sys.modules
"""
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]


def _unclosed_bubble(ground):
    """Glyphs in a model bubble whose thin outline is open at the bottom (tier 3: the detectors could not close it)."""
    page = ground
    cv2.ellipse(page, (150, 190), (60, 110), 0, 200, 340 + 180, (60, 60, 60), 1)  # thin, grey, with a gap
    for y in (110, 150, 190, 230):
        cv2.rectangle(page, (140, y), (160, y + 20), (0, 0, 0), 3)
    return page


def test_a_model_bubble_with_paper_under_its_lettering_goes_to_the_paper_fill(tmp_path):
    """An unclosed model bubble whose ground between the strokes is paper: its open outline was what the detectors
    missed, and the paper fill paints the lettering alone; on a drawing's texture it is still the model's."""
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    r = region("bubble", (120, 100, 180, 260), tier=3, from_model=True)
    paper = _unclosed_bubble(flat(255))
    assert artwork.on_paper(paper, r)
    eraser.erase(paper, r)
    assert calls and eraser.counts["ground"] == 1 and eraser._model.runs == 0
    assert not artwork.on_paper(_unclosed_bubble(drawn()), r)
    assert not artwork.on_paper(paper, region("bubble", (120, 100, 180, 260), tier=0, from_model=True))


def _in_a_bubble_on_a_tone():
    """A white bubble with a black outline on a tone, outlined lettering inside it; the lettering box (125, 125, 175,
    275) round it, the bubble's inside (63, 63, 297, 397)."""
    page = toned()
    cv2.rectangle(page, (60, 60), (300, 400), (255, 255, 255), -1)
    cv2.rectangle(page, (60, 60), (300, 400), (0, 0, 0), 3)
    gray = np.ascontiguousarray(page[100:300, 100:200, 0])
    ringed_glyphs(gray)
    page[100:300, 100:200] = np.dstack([gray] * 3)
    return page


def model_text(box, letter_box, adopted=True):
    """A layout model's text region with the text box *box*, shaped (tier 0) by a classical region round *letter_box*
    (or by none)."""
    own = region("text-on-page", letter_box) if adopted else None
    return region("text-on-page", box, from_model=True, tier=0, letter_box=letter_box, adopted=own)


def test_a_model_region_shaped_by_a_classical_one_is_judged_on_that_one_s_lettering_box(tmp_path):
    """Lettering on a bubble's white paper, whose model text box reaches the bubble's outline: the ring round that box
    is not flat, the one round the classical region's lettering box is, and the paper fill takes it as it did without
    the model; the hole would still take in the model's box."""
    page = _in_a_bubble_on_a_tone()
    r = model_text((64, 64, 296, 396), (125, 125, 175, 275))
    judged = artwork.as_judged(r)
    assert artwork.box_of(page, judged) == (125, 125, 175, 275) and artwork.box_of(page, r) == (64, 64, 296, 396)
    assert r.from_model and not on_art(page, r)
    # judged on the union, whose ring crosses the outline onto the tone: on the bubble's paper all the same (the ring
    # taken inside the paper closed round it, `closed_interior`)
    assert not on_art(page, model_text((64, 64, 296, 396), (125, 125, 175, 275), adopted=False))
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    eraser.erase(page, r)
    assert calls and eraser._model.runs == 0 and not eraser.counts["art"]


def test_a_model_region_shaped_by_a_classical_one_takes_the_paper_fill_where_its_own_lettering_lies_on_paper(tmp_path):
    """Its own ring reaches a small bubble's outline (on the art as it was without the model, before the ring was taken
    inside the paper closed round the lettering, `closed_interior`); the ground right round its own lettering's hole
    is the bubble's paper, and that hole alone is painted. The lettering followed in the model's larger text box took
    the small outline for a stroke ringed by white."""
    page = _in_a_bubble_on_a_tone()
    cv2.rectangle(page, (114, 114), (186, 286), (0, 0, 0), 2)  # a small bubble's outline, 10 px from the lettering
    r = model_text((64, 64, 296, 396), (125, 125, 175, 275))
    hole = art_mask(page, artwork.as_judged(r))
    assert not on_art(page, r) and artwork.plain_ground(page, hole) and not hole[200, 114]
    assert art_mask(page, r)[200, 114]
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    eraser.erase(page, r)
    assert calls and eraser._model.runs == 0 and eraser.counts["plain"] == 1
    assert (page[200, 114] == 0).all() and (page[150, 140] == 255).all()  # the outline stays, a stroke is painted


def test_a_model_region_shaped_by_a_classical_one_on_the_art_still_goes_to_the_model(tmp_path):
    page = lettered()
    r = model_text((90, 90, 210, 310), (100, 100, 200, 300))
    assert on_art(page, r)
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    eraser.erase(page, r)
    assert not calls and eraser.counts["art"] == 1


# ------------------------------------------------------------------ the page's scale
def test_the_page_scale_holds_the_measures_to_pages_smaller_than_the_sample_sets_and_never_grows_them():
    from taslation.render import pagescale

    assert pagescale.page_scale(pagescale.TUNED_HEIGHT) == 1.0 and pagescale.page_scale(2400) == 1.0
    assert pagescale.page_scale(1000) == pytest.approx(1000 / 1170)
    assert pagescale.page_scale(100) == pagescale.LEAST and pagescale.page_scale(0) == 0.0
    assert pagescale.of(region()) == 1.0 and pagescale.of(region(scale=0.5)) == 0.5
    # (at the scale the measures were set at, every one is as it was: nothing changes on the sample set's pages)
    assert [pagescale.side(n, 1.0) for n in (5, 7, 9, 13, 15, 21)] == [5, 7, 9, 13, 15, 21]
    assert pagescale.px(artwork.RING_OUT, 1.0) == artwork.RING_OUT and pagescale.area(60, 1.0) == 60
    assert pagescale.side(13, 1000 / 1170) == 11 and pagescale.px(artwork.RING_OUT, 1000 / 1170) == 12
    assert pagescale.side(7, 0.4) == 3 and pagescale.side(3, 0.1) == 3  # (a kernel reaches a pixel at the least)


def _open_box_on_hatching(gap):
    """A white rectangle *gap* px round a column of lettering, its 3 px outline open at the top, on hatching."""
    page = flat(255, (600, 600))
    page[::5] = 40  # the drawing round the bubble
    x0, y0, x1, y1 = 260, 150, 320, 450
    cv2.rectangle(page, (x0 - gap - 3, y0 - gap - 3), (x1 + gap + 2, y1 + gap + 2), (0, 0, 0), -1)
    page[y0 - gap:y1 + gap, x0 - gap:x1 + gap] = 255
    page[y0 - gap - 3:y0 - gap, x0 + 20:x0 + 40] = 255  # the opening: no paper closed all round
    for y in range(y0 + 5, y1 - 30, 40):
        page[y:y + 26, x0 + 17:x0 + 43] = 0
    return page, (x0, y0, x1, y1)


def test_lettering_on_a_smaller_page_is_judged_on_a_ring_as_far_out_as_on_the_full_size_page():
    """The same bubble at the sample set's size (18 px of paper round its lettering) and at half that: the ring of
    `RING_OUT` 14 px stays on the paper of the first and reached the outline and the hatching past it on the second,
    which went to the inpainting; at its page's scale (`TextRegion.scale`) it stays on the paper there too."""
    full, box = _open_box_on_hatching(18)
    assert artwork.closed_interior(full, box) is None and not on_art(full, region("text-on-page", box))
    small = cv2.resize(full, (300, 300), interpolation=cv2.INTER_AREA)
    half = tuple(v // 2 for v in box)
    assert artwork.closed_interior(small, half, scale=0.5) is None
    assert on_art(small, region("text-on-page", half))  # the measures of the full-size page
    assert not on_art(small, region("text-on-page", half, scale=0.5))


def test_the_pipeline_takes_the_page_scale_from_the_paper_or_the_capture_area():
    host = SimpleNamespace(settings=SimpleNamespace(margins=(0, 0, 0, 0)))
    white = flat(255, (1000, 1400))
    assert Pipeline.page_scale(host, white) == pytest.approx(1000 / 1170)
    viewer = flat(30, (1000, 1400))  # a dark viewer round a page 800 px high
    viewer[100:900, 300:1100] = 255
    viewer[300:340, 500:540] = 0
    assert Pipeline.page_scale(host, viewer) == pytest.approx(800 / 1170, abs=0.01)
    host.settings.margins = (0, 85, 0, 0)  # the capture area the margins leave
    assert Pipeline.page_scale(host, white) == pytest.approx(915 / 1170)
    assert Pipeline.page_scale(host, flat(255, (1600, 1200))) == 1.0
    r = region()
    unit = SimpleNamespace(index=1, box=(0, 0, 10, 10))
    from taslation import pipeline as pl

    pl._place(r, unit, 0.8)
    assert (r.unit, r.scale) == (1, 0.8)


def test_a_capture_area_hugging_the_page_takes_the_page_scale_from_the_paper_below_the_viewer_bar():
    """The see-through mode's capture area hugs the page's sides and may take in the viewer's bar above it: with no
    background at its sides the paper is looked for on the whole capture, within the area - its height was taken for
    the page's (950 px for a page of 800: the erase's measures too large)."""
    viewer = flat(43, (1000, 1400))  # a dark viewer, its bar across the top, a page 800 px high
    viewer[:54] = 60
    viewer[100:900, 300:1100] = 255
    viewer[300:340, 500:540] = 0
    host = SimpleNamespace(settings=SimpleNamespace(margins=(300, 0, 300, 50)))  # the area: the page's sides, the bar
    assert Pipeline.page_scale(host, viewer) == pytest.approx(800 / 1170, abs=0.01)
    host.settings.margins = (310, 0, 310, 50)  # an area narrower than the paper: its height within the area
    assert Pipeline.page_scale(host, viewer.copy()) == pytest.approx(800 / 1170, abs=0.01)
    host.settings.margins = (300, 150, 300, 50)  # an area cutting into the page: no more than the area's height
    assert Pipeline.page_scale(host, viewer.copy()) == pytest.approx(750 / 1170, abs=0.01)


# ------------------------------------------------------------------ a ground that repeats itself
def dot_tone(size=(500, 500), pitch=6, dot=2):
    """A screentone: dark dots every *pitch* px on white, in rows offset by half a pitch."""
    page = flat(255, size)
    for y in range(0, size[0], pitch):
        for x in range((y // pitch % 2) * pitch // 2, size[1], pitch):
            cv2.circle(page, (x, y), dot, (40, 40, 40), -1)
    return page


def white_ringed(page, box=(150, 120, 230, 380)):
    """A column of strokes with a white ring of 4 px, on *page*, in *box*."""
    x0, y0, x1, y1 = box
    for y in range(y0 + 10, y1 - 40, 50):
        cv2.rectangle(page, (x0 + 6, y - 4), (x1 - 6, y + 34), (255, 255, 255), -1)
        cv2.rectangle(page, (x0 + 10, y), (x1 - 10, y + 30), (0, 0, 0), 4)
    return page


def test_lettering_with_a_white_ring_on_a_dot_tone_is_painted_over_with_the_tone(tmp_path):
    """LaMa made rows of stripes of a dot tone round lettering with a white ring; the tone repeats itself, so the hole
    is painted from the tone round it, the dots going on through it."""
    tone = dot_tone()
    page = white_ringed(tone.copy())
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    r = region("text", (150, 120, 230, 380))
    assert on_art(page, r)
    eraser.erase(page, r)
    assert eraser.counts["tone"] == 1 and eraser._model.runs == 0 and not calls and r.toned  # (the report says so)
    inside = page[130:370, 160:220].astype(int)
    assert np.abs(inside - tone[130:370, 160:220]).mean() < 3  # the tone, dot for dot: no stripes, no white left


def test_with_no_inpainting_model_lettering_on_a_tone_is_painted_over_with_the_tone_all_the_same():
    """A computer without a GPU runs no LaMa (`art_erase` "auto"): `Pipeline._erase` paints the hole on a ground
    that repeats itself from that ground there too (`artwork.tone_erase`), the change within what its erase is
    recorded over (`_erase_reach`); any other ground, and an early look, the paper fill erases as before."""
    host = SimpleNamespace(settings=SimpleNamespace(erase_mode="fill", white_threshold=225, dark_threshold=140),
                           art_eraser=None, _paper_erase=Pipeline._paper_erase, ERASE_REACH=Pipeline.ERASE_REACH)
    box = (150, 120, 230, 380)
    tone = dot_tone()
    page = white_ringed(tone.copy())
    before = page.copy()
    r = region("text", box)
    Pipeline._erase(host, page, r)
    assert np.abs(page[130:370, 160:220].astype(int) - tone[130:370, 160:220]).mean() < 3  # the tone, dot for dot
    assert r.toned  # (the report says so)
    x0, y0, x1, y1 = Pipeline._erase_reach(host, page, region("text", box))
    changed = (page != before).any(axis=2)
    assert changed.sum() == changed[y0:y1, x0:x1].sum() > 0
    quick, paper = white_ringed(tone.copy()), white_ringed(tone.copy())
    Pipeline._erase(host, quick, region("text", box), quick=True)
    Pipeline._paper_erase(paper, region("text", box))
    assert np.array_equal(quick, paper)  # an early look: the paper fill
    page, paper = white_ringed(flat(255)), white_ringed(flat(255))
    q = region("text", box)
    q.toned = True  # (what its last erase did, not this one)
    Pipeline._erase(host, page, q)
    Pipeline._paper_erase(paper, region("text", box))
    assert np.array_equal(page, paper) and not q.toned
    # a ground of a drawing's texture (no repeat to copy) round a layout model's bubble (a classical text block on it is
    # judged within the light paper closed round it): its shade and grain (`artwork.fill_fine`), where the paper fill
    # painted the glyphs' shape white on it
    ground = drawn()
    page, paper = white_ringed(ground.copy()), white_ringed(ground.copy())
    q = region("bubble", box, from_model=True, tier=2)
    Pipeline._erase(host, page, q)
    Pipeline._paper_erase(paper, region("bubble", box, from_model=True, tier=2))
    assert q.toned
    inside = (slice(130, 370), slice(160, 220))
    assert abs(float(page[inside].mean()) - float(ground[inside].mean())) < 3 < 20 < float(paper[inside].mean()
                                                                                            - ground[inside].mean())


def test_hatching_repeats_itself_too_and_a_drawing_does_not():
    hatched = flat(230)
    hatched[::5] = 60
    hole = np.zeros(hatched.shape[:2], bool)
    hole[200:300, 200:260] = True
    assert artwork.tone_shifts(hatched, hole) is not None
    assert artwork.tone_shifts(drawn(), hole) is None  # a drawing's texture: no repeat
    assert artwork.tone_shifts(flat(200), hole) is None  # an even ground
    smooth = np.dstack([np.repeat(np.linspace(60, 230, 500).astype(np.uint8)[None], 500, axis=0)] * 3)
    cv2.line(smooth, (0, 100), (499, 400), (0, 0, 0), 3)
    assert artwork.tone_shifts(smooth, hole) is None  # a smooth drawing correlates near by and never repeats


def test_a_hole_the_tone_cannot_reach_goes_to_the_model(tmp_path, monkeypatch):
    page = white_ringed(dot_tone())
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    monkeypatch.setattr(artwork, "TONE_SHIFTS", 2)  # (too few repeats to paint all of the hole from)
    eraser.erase(page, region("text", (150, 120, 230, 380)))
    assert eraser.counts["tone"] == 0 and eraser.counts["art"] == 1


# ------------------------------------------------------------------ a tone whose shade changes, a faint tone
def dots_on(paper, pitch=6, dot=2, ink=40):
    """`dot_tone`'s dots on a ground *paper* (a grey array): a screentone over a shading."""
    page = np.dstack([np.asarray(paper).round().astype(np.uint8)] * 3)
    for y in range(0, page.shape[0], pitch):
        for x in range((y // pitch % 2) * pitch // 2, page.shape[1], pitch):
            cv2.circle(page, (x, y), dot, (ink, ink, ink), -1)
    return page


def shading(top, foot, size=(500, 500)):
    """A grey ground from *top* at the top to *foot* at the foot."""
    return np.repeat(np.linspace(top, foot, size[0])[:, None], size[1], axis=1)


def struck(page, box):
    """The hole of lettering in *box*: white (its ring) with black strokes across it, painted on *page*."""
    x0, y0, x1, y1 = box
    hole = np.zeros(page.shape[:2], bool)
    hole[y0:y1, x0:x1] = True
    page[hole] = 255
    page[hole & (np.indices(hole.shape).sum(axis=0) % 9 < 3)] = 0
    return hole


def smooth(page):
    """The shade a page's pixels make together (a dot tone seen from afar)."""
    return cv2.GaussianBlur(page[..., 0].astype(float), (0, 0), 6)


def test_a_dot_tone_on_a_shading_is_painted_with_its_dots_on_the_shade_where_they_go(monkeypatch):
    """A wide hole across a dot tone whose shade climbs from top to foot: its pixels copied as they were carried the
    shade of where they came from (painted from the hole's top down and from its foot up, a step where the two met);
    the pattern alone is copied now, onto the shade fitted in the hole, and the dots go on through it."""
    truth = dots_on(shading(110, 250))
    rows = {}
    for shade in (False, True):
        monkeypatch.setattr(artwork, "TONE_SHADE", shade)
        page = truth.copy()
        hole = struck(page, (100, 200, 400, 290))
        assert artwork.fill_tone(page, hole)
        rows[shade] = np.abs((smooth(page) - smooth(truth))[200:290, 120:380].mean(axis=1)).max()
        if shade:
            assert np.abs(page.astype(int) - truth)[hole].mean() < 4  # the dots where they were
    assert rows[True] < 3.5 < 5 < rows[False]  # the shade row by row: the copies were 6 levels off


def test_a_tone_that_ends_at_white_paper_goes_on_through_the_hole_to_its_edge_and_no_further():
    """A column across the edge of a tone (a sky above a white cloud): above the edge the dots go on and no white of
    the cloud is copied up as a block, below it the hole is the cloud's white with no dot in it."""
    truth = dots_on(np.full((500, 500), 200.0))
    truth[250:] = 255
    page = truth.copy()
    hole = struck(page, (200, 100, 260, 400))
    assert artwork.fill_tone(page, hole)
    assert (page[262:400, 200:260] >= 250).all()  # no tone in the white
    assert np.abs(smooth(page) - smooth(truth))[100:238, 206:254].max() < 4  # no white block in the tone
    assert all((page[y:y + 6, 200:260] < 100).any() for y in range(100, 238, 6))  # its dots, every row of them


def fine_tone(paper, ink=60):
    """A dot tone repeating every 2.3 px (a sample page's sky at 1170 px) on the grey ground *paper* (500 x 500)."""
    yy, xx = np.mgrid[0:2000, 0:2000].astype(np.float32) / 4
    row = np.round(yy / 2.3)
    across = xx - (row % 2) * 1.15
    fine = ((across - np.round(across / 2.3) * 2.3) ** 2 + (yy - row * 2.3) ** 2 <= 0.49).astype(np.float32)
    cover = cv2.resize(fine, (500, 500), interpolation=cv2.INTER_AREA)
    return np.dstack([np.round(np.asarray(paper) * (1 - cover) + ink * cover).astype(np.uint8)] * 3)


def test_a_tone_as_fine_as_the_pages_pixels_is_left_to_the_model():
    """A dot tone repeating every 2.3 px (a sample page's sky at 1170 px): what repeats further off is the beat of its
    moire, and copying each column of the hole down by it made stripes and blocks; such a tone is LaMa's. Hatching
    and dot tones of 3 px and more still repeat, a hatching's lines however they run."""
    column = np.zeros((500, 500), bool)
    column[200:300, 200:260] = True
    for pitch in (3, 4, 6):
        assert artwork.tone_shifts(dot_tone(pitch=pitch, dot=1 if pitch < 5 else 2), column) is not None
    for spacing, width in ((5, 1), (6, 2), (10, 3)):
        hatched = flat(230)
        for k in range(-500, 500, spacing):
            cv2.line(hatched, (k, 0), (k + 500, 500), (60, 60, 60), width)
        assert artwork.tone_shifts(hatched, column) is not None
    tone = fine_tone(shading(150, 235))
    page = white_ringed(tone.copy())
    hole = (page != tone).any(axis=2)
    before = page.copy()
    assert artwork.tone_shifts(page, hole) is None
    assert not artwork.fill_tone(page, hole) and np.array_equal(page, before)  # (the art eraser's model takes it)


@pytest.mark.parametrize("tone", [dot_tone(), dot_tone(pitch=8, dot=3)])
def test_an_even_tone_is_copied_pixel_for_pixel_as_before(tone, monkeypatch):
    """A tone whose shade and contrast are the same all round the hole is copied as it is, as before the shade was
    taken apart from the pattern."""
    pages = []
    for shade in (False, True):
        monkeypatch.setattr(artwork, "TONE_SHADE", shade)
        page = white_ringed(tone.copy())
        assert artwork.fill_tone(page, (page != tone).any(axis=2))
        pages.append(page)
    assert np.array_equal(*pages)


def test_a_faint_tone_taken_for_a_plain_ground_keeps_its_grain(monkeypatch):
    """A tone of a few grey levels passes for a plain ground and `fill_ground` paints its smooth surface: a patch of
    the glyphs' shape with no grain. The ground's own grain is put back: the hole's local contrast is the ground's."""
    faint = dots_on(np.full((500, 500), 215.0), pitch=4, dot=1, ink=210)
    hole = np.zeros(faint.shape[:2], bool)
    hole[120:380, 150:230] = True
    assert artwork.plain_ground(faint, hole)

    def local(a):  # the range of each pixel's 5 x 5 neighbourhood, on average
        k = np.ones((5, 5), np.uint8)
        return float((cv2.dilate(a, k).astype(int) - cv2.erode(a, k)).mean())

    ground = local(faint[130:370, 160:220, 0])
    for grain, least in ((False, 0.0), (True, 0.7 * ground)):
        monkeypatch.setattr(artwork, "GROUND_GRAIN", grain)
        page = faint.copy()
        page[hole] = 0
        assert artwork.fill_ground(page, hole)
        inside = page[130:370, 160:220, 0]
        assert least <= local(inside) <= 1.3 * ground
        assert abs(float(inside.mean()) - faint[130:370, 160:220, 0].mean()) < 1
    assert ground > 2


@pytest.mark.parametrize("ground", [flat(120), flat(255), flat(0), np.dstack([shading(80, 220).astype(np.uint8)] * 3)])
def test_a_flat_or_smoothly_shaded_ground_is_painted_pixel_for_pixel_as_before(ground, monkeypatch):
    pages = []
    for grain in (False, True):
        monkeypatch.setattr(artwork, "GROUND_GRAIN", grain)
        page = ground.copy()
        hole = np.zeros(page.shape[:2], bool)
        hole[120:380, 150:230] = True
        page[hole] = 50
        assert artwork.fill_ground(page, hole)
        pages.append(page)
    assert np.array_equal(*pages)


# ------------------------------------------------------------------ a tone too fine to copy, with no inpainting model
def local_range(a):
    """The range of each pixel's 5 x 5 neighbourhood (a grey array), on average: the grain."""
    k = np.ones((5, 5), np.uint8)
    return float((cv2.dilate(a, k).astype(int) - cv2.erode(a, k)).mean())


def no_model_host():
    return SimpleNamespace(settings=SimpleNamespace(erase_mode="fill", white_threshold=225, dark_threshold=140),
                           art_eraser=None, _paper_erase=Pipeline._paper_erase, ERASE_REACH=Pipeline.ERASE_REACH)


def test_with_no_inpainting_model_a_tone_too_fine_to_copy_is_painted_with_its_shade_and_grain():
    """A dot tone every 2.3 px on a shading: the tone fill refuses it (its repeats past the pixels' own are the beats of
    its moire), and the paper fill painted the glyphs' shape white on it. Painted with its shade and grain
    (`artwork.fill_fine`): the shade row by row as the tone's, the grain as fine, the same pixels on every run."""
    box = (150, 120, 230, 380)
    tone = fine_tone(shading(185, 235), ink=150)  # (a light sky's: its dots no ink, the box's ground grey)
    pages = []
    for _ in range(2):
        page = white_ringed(tone.copy())
        r = region("bubble", box, from_model=True, tier=2)  # (the layout model's, as on the sample page)
        Pipeline._erase(no_model_host(), page, r)
        assert r.toned
        pages.append(page)
    assert np.array_equal(*pages)
    paper = white_ringed(tone.copy())
    Pipeline._paper_erase(paper, region("bubble", box, from_model=True, tier=2))
    inside = (slice(130, 370), slice(160, 220))
    off, white = np.abs(smooth(page) - smooth(tone))[inside].max(), np.abs(smooth(paper) - smooth(tone))[inside].max()
    assert off < 4 < 30 < white  # the shade row by row, where the paper fill's white blobs were 30 levels and more off
    grain, own = local_range(page[inside][..., 0]), local_range(tone[inside][..., 0])
    assert 0.7 * own < grain < 1.3 * own


def test_a_fine_tone_beside_a_white_cloud_goes_on_to_the_cloud_s_edge_and_the_cloud_stays_white():
    """A column across the edge of a fine tone (a sky above a white cloud): above the edge the tone's shade and grain,
    below it the cloud's white, and the edge between them carried through the hole where it runs beside it (lumpy, a
    few pixels either way, as a cloud's: `FINE_WOBBLE`)."""
    truth = fine_tone(np.full((500, 500), 200.0))
    truth[250:] = 255
    page = truth.copy()
    hole = struck(page, (200, 100, 260, 400))
    assert artwork.fill_fine(page, hole)
    assert (page[262:400, 200:260] >= 245).all()  # no tone in the white
    assert np.abs(smooth(page) - smooth(truth))[100:230, 206:254].max() < 4  # no white in the tone
    assert local_range(page[100:230, 206:254, 0]) > 0.7 * local_range(truth[100:230, 206:254, 0])
    edge = [int(np.argmax(page[200:262, x, 0] >= 245)) + 200 for x in range(206, 254)]
    assert 242 <= min(edge) and max(edge) <= 258  # the edge where it was, give or take its lumps


def test_a_dark_tone_s_dots_are_no_lines_of_the_drawing_and_a_line_across_it_is():
    """The dots of a fine tone on a mid grey fall under `DARK` and touch: taken as lines, they walled the whole tone off
    from the hole, and the paper fill painted it. A line drawn across the tone walls it as before."""
    page = fine_tone(np.full((500, 500), 200.0))
    grey = np.ascontiguousarray(page[..., 0])
    assert (grey < artwork.DARK).mean() > 0.1
    assert artwork._walls(grey).mean() < 0.01
    cv2.line(grey, (0, 250), (499, 260), 20, 2)
    walls = artwork._walls(grey)
    assert walls[245:266].any(axis=0).all() and walls[:240].mean() < 0.01


def test_a_line_drawing_on_white_is_no_tone_to_paint_with():
    """The band along the lines of a drawing on white is no flat ground either; its grain was the lines' pixels, a
    speckled patch over the white where the paper fill leaves it clean. Neither the tone fill nor this one takes it."""
    page = flat(255)
    for k in range(0, 500, 23):
        cv2.ellipse(page, (250, 250), (k, k // 2 + 5), 0, 0, 360, (40, 40, 40), 1)
    page = white_ringed(page)
    hole = np.zeros(page.shape[:2], bool)
    hole[120:380, 150:230] = True
    before = page.copy()
    assert not artwork.fill_fine(page, hole) and np.array_equal(page, before)


def test_lettering_on_a_tone_fading_into_white_paper_is_painted_with_the_tone_s_shade_and_grain(monkeypatch):
    """A fine tone fading into white paper below the lettering: under a third of the ground round the hole is tone, and
    the paper fill painted the glyphs' shape white, its lower end a straight edge across the fade. The tone is enough
    (`FINE_TONE`), and the fill carries the fade on through the hole."""
    box = (150, 120, 230, 380)
    tone = fine_tone(np.full((500, 500), 225.0), ink=150).astype(np.float32)
    fade = np.clip(1 - np.arange(500) / 170, 0, 1)[:, None, None]
    truth = np.round(tone * fade + 255 * (1 - fade)).astype(np.uint8)
    inside = (slice(130, 370), slice(160, 220))
    pages = []
    for least in (0.3, artwork.FINE_TONE):
        monkeypatch.setattr(artwork, "FINE_TONE", least)
        page = white_ringed(truth.copy())
        r = region("text", box)
        Pipeline._erase(no_model_host(), page, r)
        pages.append((page, bool(r.toned), np.abs(smooth(page) - smooth(truth))[inside].max()))
    (_white, toned_before, white_off), (_page, toned, off) = pages
    assert not toned_before and toned
    assert off < 7 < 10 < white_off  # the fade carried on, where the paper fill's white was 10 levels and more off


def test_the_hole_s_pieces_beside_the_lettering_the_reading_found_are_the_drawing_s():
    """A bubble's outline by the lettering box's corner, taken into the hole as lettering the box cut off: with no
    model to draw it back, the pieces of the hole that hold none of the reading's characters stay as drawn."""
    hole = np.zeros((300, 300), bool)
    hole[50:200, 100:140] = True  # the lettering
    hole[220:250, 80:110] = True  # the outline by the box's corner
    r = region("bubble", (90, 40, 150, 240), char_boxes=[(105, 60, 135, 90), (105, 100, 135, 130)])
    kept = artwork._lettering_pieces(hole, r)
    assert kept[100, 120] and not kept[230, 90]
    assert np.array_equal(artwork._lettering_pieces(hole, region("bubble", (90, 40, 150, 240))), hole)  # none read


def test_a_hole_with_the_drawing_round_it_is_left_to_the_paper_fill():
    """A hole whose band crosses the drawing (a figure, a bubble's outline the lettering box took in) holds some of it,
    which the shade and grain cannot draw back: painted over, a figure's arm went under the sky and a bubble was cut
    open. Where more than `FINE_GROUND` of the band is the drawing's lines, the fill paints nothing."""
    page = fine_tone(np.full((500, 500), 200.0))
    hole = np.zeros(page.shape[:2], bool)
    hole[150:350, 200:260] = True
    for x in range(150, 320, 7):  # the drawing's lines across the hole's band and into it
        cv2.line(page, (x, 120), (x + 30, 380), (20, 20, 20), 2)
    before = page.copy()
    assert not artwork.fill_fine(page, hole) and np.array_equal(page, before)


def test_a_hole_a_line_of_the_drawing_runs_across_is_left_to_the_paper_fill():
    """A bubble's outline the lettering box took in runs on through the hole: painted over with the tone, the bubble
    was cut open. One such line is enough (the band round the hole is still nearly all tone); the same hole on the
    tone alone is painted, and so is one whose lettering strokes lie inside it, or whose glyph the reading found is
    joined to a line running out of the hole (lettering on a hair's lines)."""
    hole = np.zeros((500, 500), bool)
    hole[150:350, 200:260] = True
    page = fine_tone(np.full((500, 500), 200.0), ink=150)
    crossed = page.copy()
    cv2.ellipse(crossed, (230, 120), (150, 200), 0, 0, 180, (20, 20, 20), 3)  # (its lower arc through the hole)
    before = crossed.copy()
    assert not artwork.fill_fine(crossed, hole) and np.array_equal(crossed, before)
    lettered = page.copy()
    for y in range(170, 340, 30):  # strokes of lettering, inside the hole
        cv2.line(lettered, (210, y), (250, y + 12), (20, 20, 20), 3)
    assert artwork.fill_fine(lettered, hole)
    assert artwork.fill_fine(page, hole)
    joined = page.copy()
    cv2.line(joined, (215, 200), (245, 240), (20, 20, 20), 3)  # a glyph's stroke ...
    cv2.line(joined, (245, 240), (330, 330), (20, 20, 20), 3)  # ... joined to a line running out of the hole
    glyphs = np.zeros(hole.shape, bool)
    glyphs[195:245, 210:250] = True
    before = joined.copy()
    assert not artwork.fill_fine(before.copy(), hole)
    assert artwork.fill_fine(joined, hole, glyphs=glyphs)


def test_the_membrane_carries_a_plane_through_a_hole_and_never_past_the_values_round_it():
    """A shade climbing a grey level every 2 px or so across a hole 60 x 80 px (a page's steepest shading) is carried
    through it to within half a level; a step is never overshot."""
    yy, xx = np.mgrid[0:120, 0:160].astype(np.float32)
    plane = 0.6 * xx + 0.4 * yy + 10
    known = np.ones(plane.shape, bool)
    known[30:90, 40:120] = False
    assert np.abs(artwork._membrane(plane, known) - plane).max() < 0.5
    step = np.where(xx < 80, 200.0, 250.0).astype(np.float32)
    out = artwork._membrane(step, known)
    assert out.min() >= 200 - 1e-3 and out.max() <= 250 + 1e-3
    rgb = np.dstack([plane, plane + 1, plane + 2])
    assert np.abs(artwork._membrane(rgb, known) - rgb).max() < 0.5


def test_the_grain_of_a_fine_tone_has_the_tone_s_fineness():
    """Each pixel of the hole a tone pixel picked at random had the tone's values and no fineness: a tone of dots a
    pixel apart became sand. The grain has the tone's own correlation between neighbours, and its values."""
    yy, xx = np.mgrid[0:200, 0:200]
    checker = np.where((yy + xx) % 2 == 0, 1.0, -1.0).astype(np.float32)
    unit = np.dstack([checker] * 3)
    taken = np.zeros(checker.shape, bool)
    taken[60:140, 80:120] = True
    pool = ~(cv2.dilate(taken.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0)
    grain = artwork._grain_like(unit, pool, taken)[60:140, 80:120, 0]
    assert np.array_equal(grain, artwork._grain_like(unit, pool, taken)[60:140, 80:120, 0])  # the same hole, the same
    assert set(np.unique(grain)) <= {-1.0, 1.0}
    beside = float((grain[:, 1:] * grain[:, :-1]).mean())
    across = float((grain[1:, 1:] * grain[:-1, :-1]).mean())
    assert beside < -0.5 and across > 0.5  # a checker: unlike its neighbour, like the one across the corner


def _sky_with_a_cloud():
    """A light tone (its dots no ink) with a white cloud, and a column of white-ringed lettering running into the
    cloud: the paper closed round the lettering is the glyphs' rings joined to the cloud."""
    page = dots_on(np.full((600, 500), 200.0), ink=170)
    cv2.ellipse(page, (230, 430), (80, 60), 0, 0, 360, (255, 255, 255), -1)
    box = (200, 150, 260, 400)
    return white_ringed(page, box), box


def test_a_layout_model_bubble_on_a_toned_sky_whose_glyph_rings_close_on_a_cloud_is_on_the_art(monkeypatch):
    """Judged within the paper closed round it (the rings and the cloud, white and flat), the layout model's bubble
    went to the paper fill, which painted its whole shape white over the sky. Its box's ground is grey
    (`artwork._grey_ground`): on the art. A classical text block stays judged within the paper (its box round a sound
    word may hold a figure beside it, which the inpainting's hole would take); a white bubble on a tone stays off it."""
    page, box = _sky_with_a_cloud()
    assert artwork.closed_interior(page, box) is not None and artwork._grey_ground(page, box)
    assert on_art(page, region("bubble", box, from_model=True, tier=2))
    assert not on_art(page, region("text", box))
    monkeypatch.setattr(artwork, "CLOSED_GREY", 2.0)  # (no box's ground grey: as before)
    assert not on_art(page, region("bubble", box, from_model=True, tier=2))
    monkeypatch.undo()
    bubble = dots_on(np.full((600, 500), 200.0), ink=170)
    cv2.ellipse(bubble, (230, 280), (90, 170), 0, 0, 360, (0, 0, 0), 3)
    cv2.ellipse(bubble, (230, 280), (87, 167), 0, 0, 360, (255, 255, 255), -1)
    white_ringed(bubble, box)
    assert not artwork._grey_ground(bubble, box) and not on_art(bubble, region("bubble", box, from_model=True, tier=2))


# ------------------------------------------------------------------ the shade and grain fill with the model there too
BOX = (150, 120, 230, 380)


def read_chars(box=BOX):
    """The reading's character boxes of `white_ringed`'s strokes in *box*."""
    x0, y0, x1, y1 = box
    return [(x0 + 10, y, x1 - 10, y + 30) for y in range(y0 + 10, y1 - 40, 50)]


def grey_bubble(ground=None):
    """A grey bubble's dot tone, as fine as the page's pixels, on a light shading (or *ground*), and the same with a
    column of white-ringed lettering in `BOX`."""
    tone = fine_tone(shading(185, 235), ink=150) if ground is None else ground
    return tone, white_ringed(tone.copy(), BOX)


def erased_by_the_art_eraser(tmp_path, page, r):
    """*r* erased on *page* by the art eraser with a model there (`FakeModel`): the eraser, the paper fill's calls and
    the page's counts."""
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app)
    eraser._model = FakeModel()
    record = analysis.Page(0, 0.0)
    with analysis.adopt(record):
        eraser.erase(page, r)
    return eraser, calls, record.counts


def test_a_grey_bubble_s_fine_tone_is_painted_with_its_shade_and_grain_with_the_model_there_too(tmp_path, monkeypatch):
    """Lettering on a grey bubble's dot tone too fine to copy, every glyph of it read, no line of the drawing near:
    LaMa left a smoother ghost of the glyphs' block there and smudged the outline its hole took in; the shade and grain
    (`artwork.fill_fine`) are surely as good, and the model is not run. What acted says so: the fine fill, not LaMa."""
    tone, page = grey_bubble()
    r = region("bubble", BOX, from_model=True, tier=2, char_boxes=read_chars())
    eraser, calls, counts = erased_by_the_art_eraser(tmp_path, page, r)
    assert eraser.counts["fine"] == 1 and eraser.counts["art"] == 0 and eraser._model.runs == 0 and not calls
    assert r.toned and r.trace["acted"] == {"fine_fill"} and counts["effect.fine_fill"] == 1
    assert not any(k.startswith("fine_fill.unsure") for k in counts)
    inside = (slice(130, 370), slice(160, 220))
    assert np.abs(smooth(page) - smooth(tone))[inside].max() < 4  # the tone's shade, not the model's grey
    grain, own = local_range(page[inside][..., 0]), local_range(tone[inside][..., 0])
    assert 0.7 * own < grain < 1.3 * own
    monkeypatch.setattr(artwork, "FINE_SURE", False)  # (off: the model's, as before)
    r = region("bubble", BOX, from_model=True, tier=2, char_boxes=read_chars())
    eraser, calls, _ = erased_by_the_art_eraser(tmp_path, grey_bubble()[1], r)
    assert eraser.counts["art"] == 1 and eraser._model.runs == 1 and not r.toned and r.trace["acted"] == {"lama"}


def test_lettering_on_a_fine_tone_with_a_line_of_the_drawing_running_toward_it_goes_to_the_model(tmp_path):
    """A line of the drawing that ends `FINE_SURE_CLEAR` px or nearer past the hole's fringe (a panel's border, hair, a
    line the hole may have cut off): the model carries such a line on, the shade and grain do not (beside a border
    they left a notch, by hair its lines went). The same line further off leaves the fill to it."""
    for x0, model in ((240, True), (275, False)):  # (the lettering's ring ends at x 224)
        _, page = grey_bubble()
        cv2.line(page, (x0, 250), (x0 + 100, 250), (20, 20, 20), 2)
        r = region("bubble", BOX, from_model=True, tier=2, char_boxes=read_chars())
        eraser, _, counts = erased_by_the_art_eraser(tmp_path, page, r)
        assert (eraser._model.runs, eraser.counts["art"], eraser.counts["fine"]) == ((1, 1, 0) if model else (0, 0, 1))
        assert (counts["fine_fill.unsure.lines_near"] == 1) is model and r.toned is not model


def _with_a_cloud(tone):
    cv2.ellipse(tone, (190, 400), (90, 50), 0, 0, 360, (255, 255, 255), -1)
    return tone


@pytest.mark.parametrize("why, ground, chars", [
    ("no_glyphs", None, False),  # what of the hole is lettering is not known
    ("coarse", drawn(), True),  # a drawing's texture: a pattern the eye sees, not a tone's grain
    ("two_grounds", _with_a_cloud(fine_tone(shading(185, 235), ink=150)), True),  # an edge the fill would draw
])
def test_lettering_on_a_ground_the_fill_is_not_sure_of_goes_to_the_model(tmp_path, why, ground, chars):
    """Where anything is uncertain the answer is the model's: a miss costs what it did before, a wrong yes loses some
    of the drawing."""
    _, page = grey_bubble(None if ground is None else ground.copy())
    r = region("bubble", BOX, from_model=True, tier=2, **({"char_boxes": read_chars()} if chars else {}))
    eraser, calls, counts = erased_by_the_art_eraser(tmp_path, page, r)
    assert eraser.counts["art"] == 1 and eraser._model.runs == 1 and eraser.counts["fine"] == 0 and not calls
    assert counts[f"fine_fill.unsure.{why}"] == 1 and not r.toned and r.trace["acted"] == {"lama"}


def test_a_piece_of_the_model_s_hole_that_is_no_line_running_out_of_it_leaves_the_fill_unsure():
    """The model's hole beside the lettering's pieces: a stretch of a bubble's outline its lettering box took in (a line
    running out of the hole) stays as drawn, where the model smudged it; a piece that holds something else (a glyph
    the reading missed) would be left on the page, so the fill is not sure and the model takes it all."""
    tone = fine_tone(shading(185, 235), ink=150)
    hole = np.zeros(tone.shape[:2], bool)
    hole[150:300, 200:260] = True
    outcomes = {}
    for kept in ("line", "glyph"):
        page = tone.copy()
        page[hole] = 255
        page[hole & (np.indices(hole.shape).sum(axis=0) % 9 < 3)] = 0
        whole = hole.copy()
        if kept == "line":
            cv2.line(page, (230, 360), (230, 480), (20, 20, 20), 2)  # the model's hole on its end
            whole[355:385, 222:238] = True
        else:
            cv2.rectangle(page, (220, 362), (240, 382), (20, 20, 20), 3)
            whole[355:390, 214:246] = True
        before = page.copy()
        record = analysis.Page(0, 0.0)
        with analysis.adopt(record):
            outcomes[kept] = artwork.fill_fine(page, hole, 1.0, hole, whole)
        assert np.array_equal(page[350:], before[350:])  # (the piece itself stays as drawn either way)
    assert outcomes == {"line": True, "glyph": False} and record.counts["fine_fill.unsure.left"] == 1


# ------------------------------------------------------------------ the drawing's lines left out of a bubble's hole
def test_lines_of_the_drawing_a_bubble_s_hole_took_far_from_its_glyphs_are_left_out_of_it():
    """A see-through bubble's hole took a strand of hair drawn through the bubble beside its lettering, and LaMa wiped
    it. Past `GLYPH_MARGIN` of the reading's glyphs a dark line that runs on outside the hole is the drawing's: it is
    left out with its ring. A glyph the reading missed, closed within its ring in the hole, stays in it, and so does
    the column; a dark mass is no line (a dark ground the lettering's ink joins), and other kinds of lettering keep
    their hole as it was (a subtitle on a dark sky, a ruby joined to a hand's outline were left on the page)."""
    page = flat(255)
    cv2.line(page, (300, 0), (300, 499), (30, 30, 30), 2)  # a strand of hair through the bubble
    cv2.rectangle(page, (250, 250), (262, 262), (20, 20, 20), 2)  # a glyph the reading missed
    hole = np.zeros(page.shape[:2], bool)
    hole[110:380, 150:330] = True
    r = region("bubble", BOX, from_model=True, tier=3, char_boxes=read_chars())
    record = analysis.Page(0, 0.0)
    with analysis.adopt(record):
        kept = artwork._drawing_out(page, hole, r)
    assert not kept[200:300, 296:305].any() and kept[200:300, 320].all()  # the hair and its ring alone
    assert kept[250:263, 250:263].all() and kept[130:360, 160:220].all()  # the missed glyph, the column
    assert record.counts["drawing_out.cut"] == 1
    assert np.array_equal(artwork._drawing_out(page, hole, region("text", BOX, char_boxes=read_chars())), hole)
    assert np.array_equal(artwork._drawing_out(page, hole, region("bubble", BOX, from_model=True, tier=3)), hole)
    dark = page.copy()
    dark[:, 280:] = 40
    assert np.array_equal(artwork._drawing_out(dark, hole, r), hole)


def test_the_model_is_given_the_hole_less_the_drawing_s_lines_and_the_fine_fill_the_hole_as_it_was(tmp_path,
                                                                                                    monkeypatch):
    """The lines are left out of the hole the model fills alone: the shade and grain fill's judgement sees the whole
    hole (its own rule keeps a line running out of the hole as drawn, `_unsure`), and with no line cut the model is
    given the hole as before."""
    asked = {}

    def cut(image, hole, region, scale=1.0):
        asked["hole"] = hole.copy()
        out = hole.copy()
        out[:, 200:] = False
        return out

    monkeypatch.setattr(artwork, "_drawing_out", cut)
    masks = []
    model = FakeModel()
    held = model.run
    model.run = lambda image, mask: (masks.append(mask.copy()), held(image, mask))[1]
    _, page = grey_bubble()
    cv2.line(page, (240, 250), (340, 250), (20, 20, 20), 2)  # (the fine fill unsure: a line near)
    r = region("bubble", BOX, from_model=True, tier=2, char_boxes=read_chars())
    eraser = ArtEraser(tmp_path, "auto", fallback_calls()[1])
    eraser._model = model
    eraser.erase(page, r)
    assert model.runs == 1 and masks[0].sum() == asked["hole"][:, :200].sum() < asked["hole"].sum()


# ------------------------------------------------------------------ a line's long dash, its ring a pixel wide
DASH = (149, 140, 151, 186)  # (the stroke's box, as `Pipeline._take_dashes` keeps it in `TextRegion.dashes`)


def dash_on_a_tone(kind="text", took=True):
    """A column of white-ringed glyphs on a grey ground and, above it, the long dash that opens its line: a stroke 2 px
    wide whose white ring is a pixel wide with the ring's grey edge round it (a page shown small), which the layout
    model's text box cut off; the region as the reading left it, the dash in `dashes` and the lettering box grown to
    hold it (*took*), or the box holding it with no dash reported (the reading found none past it)."""
    page = flat(165)
    page[::3] = 175
    for y in (200, 250, 300):
        cv2.rectangle(page, (137, y - 3), (163, y + 23), (255, 255, 255), -1)
        cv2.rectangle(page, (140, y), (160, y + 20), (0, 0, 0), 3)
    cv2.rectangle(page, (147, 138), (152, 187), (192, 192, 192), -1)  # the ring's grey edge ...
    cv2.rectangle(page, (148, 139), (151, 186), (235, 235, 235), -1)  # ... its white, a pixel wide ...
    page[140:186, 149:151] = 0  # ... and the stroke
    r = region(kind, (130, 195, 170, 330), from_model=True, tier=3 if kind == "text" else 2,
               letter_box=(140, 134, 160, 330), dashes=[DASH] if took else [])
    return page, r


def test_a_long_dash_the_reading_took_into_a_line_s_box_is_in_the_hole_whatever_its_ring(monkeypatch):
    """The reading found the dash past the line's box and the box took it (`TextRegion.dashes`): it is lettering by
    the reading's word, and goes into the hole with its ring though the 2 px round it are half the ring's grey edge
    (`ringed` turned it down, and the dash stood on the page among the translation). A model bubble's dash past its
    box lies in the band of its box's edge, and is no outline there."""
    monkeypatch.setattr(artwork, "THIN_RING", False)  # (the reading's word alone)
    page, r = dash_on_a_tone()
    mask = art_mask(page, r)
    assert mask is not None and mask[140:186, 147:153].all()  # the stroke, its white ring and its edge
    assert mask[160, 147 - artwork.GROW] and not mask[160, 100:140].any()  # a little more; the ground beyond stays
    page, bare = dash_on_a_tone(took=False)
    assert not art_mask(page, bare)[150:180, 149:151].any()  # (without the reading's word: turned down, as before)
    page, bubble = dash_on_a_tone("bubble")
    assert art_mask(page, bubble)[140:186, 149:151].all()
    monkeypatch.setattr(artwork, "DASH_HOLE", False)
    assert not art_mask(page, dash_on_a_tone()[1])[150:180, 149:151].any()


def test_a_long_dash_in_line_with_a_glyph_whose_ring_is_a_pixel_wide_is_lettering(monkeypatch):
    """The box holds the dash and the reading reported none: a stroke shaped as a long dash in line with a glyph
    (`is_dash`) whose white ring is a pixel wide is judged in that pixel (`THIN_RING`) and taken with its ring. The
    same stroke with no glyph in line with it is not."""
    page, r = dash_on_a_tone(took=False)
    mask = art_mask(page, r)
    assert mask is not None and mask[140:186, 147:153].all() and not mask[160, 100:140].any()
    monkeypatch.setattr(artwork, "THIN_RING", False)
    assert not art_mask(page, r)[150:180, 149:151].any()
    monkeypatch.setattr(artwork, "THIN_RING", True)
    alone = page.copy()
    alone[196:330, 135:166] = page[196:330, 100:131]  # (the glyphs gone: the ground in their place)
    cv2.rectangle(alone, (180, 280), (206, 306), (255, 255, 255), -1)  # (a glyph off its line, for the box's ink)
    cv2.rectangle(alone, (183, 283), (203, 303), (0, 0, 0), 3)
    lone = region("text", (130, 195, 215, 330), from_model=True, tier=3, letter_box=(140, 134, 210, 330))
    held = art_mask(alone, lone)
    assert held is not None and held[290, 190] and not held[150:180, 149:151].any()


def test_a_dash_a_little_lighter_than_a_stroke_in_places_is_taken_whole_within_its_ring():
    """On a frame of the screen the dash is a little lighter than `DARK` in places and falls into pieces: the piece
    taken goes on to the rest of the stroke inside its white ring (`_within_ring`), where LaMa drew the ring of the
    piece left back as a white sliver. Where the ring has a gap, the pixels joined run off into the ground and the
    piece stays as it was."""
    page, r = dash_on_a_tone(took=False)
    page[140:170, 149:151] = 152  # (the upper part of the stroke: no stroke as dark as `DARK`)
    mask = art_mask(page, r)
    assert mask is not None and mask[140:186, 147:153].all()
    page[150:156, 147:149] = 165  # (a gap in the ring, to the ground)
    mask = art_mask(page, r)
    assert mask[172:186, 149:151].all() and not mask[140:150, 149:151].any()


def test_a_dash_among_a_bubble_s_characters_is_no_line_of_the_drawing():
    """`Pipeline._take_dashes` puts the dash it found, grown, among the reading's character boxes: the cut of the
    drawing's lines out of a bubble's hole (`_drawing_out`) keeps it in the hole as lettering, where a stroke as long
    in the hole past the glyphs, running out of it, is cut as a line of the drawing."""
    page = flat(255)
    page[60:118, 189:191] = 0  # the dash opening the column, its upper end past the hole
    hole = np.zeros(page.shape[:2], bool)
    hole[100:380, 150:230] = True
    grown = (184, 54, 197, 124)  # (the dash, `DASH_GROW` of a glyph round it)
    r = region("bubble", BOX, from_model=True, tier=3, char_boxes=[*read_chars(), grown])
    assert np.array_equal(artwork._drawing_out(page, hole, r), hole)
    r = region("bubble", BOX, from_model=True, tier=3, char_boxes=read_chars())
    assert not artwork._drawing_out(page, hole, r)[100:118, 189:191].any()  # (without it: cut as a line)
