"""A long dash that opens or closes a line of lettering past the end of its box (`detect.dashes.line_dashes`), and the
region's lettering box taking it in (`Pipeline._take_dashes`), on made-up lettering."""
from __future__ import annotations

import cv2
import numpy as np

from taslation.detect.dashes import glyph_in, line_dashes
from taslation.pipeline import Pipeline
from taslation.regions import TextRegion
from taslation.render import artwork

G = 20  # px: the made-up glyphs' size


def glyph(gray: np.ndarray, x: int, y: int, ink: int = 0) -> None:
    """A made-up glyph of `G` px: a frame and a bar across it."""
    cv2.rectangle(gray, (x, y), (x + G - 1, y + G - 1), ink, 3)
    cv2.line(gray, (x, y + G // 2), (x + G - 1, y + G // 2), ink, 3)


def column(gray: np.ndarray, x: int = 100, top: int = 100, n: int = 4, ink: int = 0) -> tuple[int, int, int, int]:
    """*n* glyphs one under the other from *top*; their box."""
    for i in range(n):
        glyph(gray, x, top + i * (G + 6), ink)
    return x, top, x + G, top + n * (G + 6) - 6


def page(value: int = 255) -> np.ndarray:
    return np.full((400, 400), value, np.uint8)


def test_a_dash_above_a_column_outside_its_box_is_found():
    gray = page()
    box = column(gray)
    gray[52:92, 109:112] = 0  # a dash two glyphs long, 8 px above the first glyph, on the column's axis
    found = line_dashes(gray, box, G)
    assert len(found) == 1
    x0, y0, x1, y1 = found[0]
    assert (y0, y1) == (52, 92) and x0 >= 108 and x1 <= 113


def test_a_dash_after_a_column_and_after_a_row_is_found():
    gray = page()
    box = column(gray)
    gray[box[3] + 6:box[3] + 46, 109:112] = 0  # closing the column
    assert len(line_dashes(gray, box, G)) == 1
    gray = page()
    for i in range(4):
        glyph(gray, 100 + i * (G + 6), 200)
    row = (100, 200, 100 + 4 * (G + 6) - 6, 200 + G)
    gray[209:212, row[2] + 6:row[2] + 46] = 0  # a row's closing dash
    assert len(line_dashes(gray, row, G)) == 1


def test_a_dash_the_box_cut_is_found_and_one_inside_it_is_the_box_s_already():
    gray = page()
    box = column(gray, top=110)
    gray[70:104, 109:112] = 0
    assert len(line_dashes(gray, (100, 95, 120, box[3]), G)) == 1  # a box whose top cuts it
    gray = page()
    box = column(gray, top=130)
    gray[100:126, 109:112] = 0
    assert line_dashes(gray, (100, 95, 120, box[3]), G) == []  # a box that holds it


def test_a_dash_broken_in_two_is_taken_whole():
    gray = page()
    box = column(gray)
    gray[70:92, 109:112] = 0
    gray[44:66, 109:112] = 0  # the first stroke of ――, 4 px before the second
    found = line_dashes(gray, box, G)
    assert sorted(b[1] for b in found) == [44, 70]


def test_light_lettering_on_a_dark_ground():
    gray = page(0)
    box = column(gray, ink=255)
    gray[52:92, 109:112] = 255
    assert line_dashes(gray, box, G) == []  # read as dark lettering, the ground is no light one
    assert len(line_dashes(gray, box, G, dark=True)) == 1


def test_a_dash_on_a_tone_with_its_white_ring_is_found():
    gray = page(255)
    gray[::3, :] = 90  # a tone
    gray[::3, ::2] = 255
    for i in range(4):  # the glyphs, each on a white ring
        cv2.rectangle(gray, (97, 97 + i * 26), (123, 123 + i * 26), 255, -1)
        glyph(gray, 100, 100 + i * 26)
    gray[47:95, 106:115] = 255  # the dash's ring
    gray[50:92, 109:112] = 0
    box = (100, 100, 120, 198)
    assert len(line_dashes(gray, box, G)) == 1
    gray[47:95, 106:115] = 90  # the same stroke without a ring, on the tone: the drawing's line
    gray[50:92, 109:112] = 0
    assert line_dashes(gray, box, G) == []


def test_what_is_no_dash_of_the_line():
    def with_stroke(y0, y1, x0, x1, extra=None):
        gray = page()
        box = column(gray)
        gray[y0:y1, x0:x1] = 0
        if extra is not None:
            extra(gray)
        return line_dashes(gray, box, G)

    assert with_stroke(52, 92, 109, 112) != []  # (the dash itself)
    assert with_stroke(40, 70, 109, 112) == []  # begins 30 px (1.5 glyphs) before the column
    assert with_stroke(52, 92, 118, 121) == []  # off the column's axis by 9 px
    assert with_stroke(52, 92, 104, 116) == []  # 12 px thick: a bar, no dash
    assert with_stroke(0, 92, 109, 112) == []  # runs from the page's top: a line of the drawing
    assert with_stroke(84, 92, 109, 112) == []  # 8 px: a dot or a mark, no dash
    # joined to more ink (a line of the drawing that runs on sideways)
    assert with_stroke(52, 92, 109, 112, lambda g: g.__setitem__((slice(52, 55), slice(40, 112)), 0)) == []
    assert with_stroke(52, 92, 110, 111) == []  # 1 px: thinner than the glyphs' strokes (a speed line)
    # one of several side by side (speed lines, a hatching)
    assert with_stroke(52, 92, 109, 112, lambda g: g.__setitem__((slice(52, 92), slice(122, 125)), 0)) == []
    # an outline across the gap: the line beyond it is the drawing's
    assert with_stroke(52, 92, 109, 112, lambda g: g.__setitem__((slice(95, 97), slice(60, 160)), 0)) == []
    assert with_stroke(110, 113, 60, 96) == []  # across the column, beside it: no line of it runs that way

    def brush(g):  # a stroke of hand lettering, 6 px thick at its head and 2 px at its tail
        g[52:92, 107:114] = 255
        for k, y in enumerate(range(52, 92)):
            half = 3 - (k * 3) // 40
            g[y, 110 - half:110 + half] = 0

    assert with_stroke(52, 92, 109, 112, brush) == []


def test_no_glyph_at_the_box_s_end_no_dash():
    gray = page()
    gray[52:92, 109:112] = 0
    assert line_dashes(gray, (100, 100, 120, 200), G) == []  # an empty box: nothing in line with


def test_a_dash_the_box_took_finds_no_more():
    gray = page()
    box = column(gray)
    gray[52:92, 109:112] = 0
    gray[20:46, 109:112] = 0  # a second stroke 6 px before it
    found = line_dashes(gray, box, G)
    assert sorted(b[1] for b in found) == [20, 52]
    took = (box[0], min(b[1] for b in found), box[2], box[3])
    assert line_dashes(gray, took, G) == []  # (the end of the box is a dash now: nothing followed from it)


def test_the_glyph_size_of_a_box_nothing_measured():
    gray = page()
    box = column(gray)
    assert 18 <= glyph_in(gray, (box[0] - 8, box[1] - 4, box[2] + 8, box[3] + 4)) <= 25  # (their ink: 3 px strokes)
    assert glyph_in(page(), box) == 0.0


# ---------------------------------------------------------------- the region's box takes it, and the erase with it
def on_tone() -> np.ndarray:
    """A page with a tone (no flat ground), a column of four glyphs each in a white ring, and a dash in its own white
    ring above the first, past the model's text box drawn round the glyphs."""
    rgb = np.full((500, 500, 3), 200, np.uint8)
    rgb[::4] = 90
    for i in range(4):
        y = 200 + i * (G + 6)
        cv2.rectangle(rgb, (137, y - 3), (163, y + G + 2), (255, 255, 255), -1)
        cv2.rectangle(rgb, (140, y), (140 + G - 1, y + G - 1), (0, 0, 0), 3)
        cv2.line(rgb, (140, y + G // 2), (140 + G - 1, y + G // 2), (0, 0, 0), 3)
    rgb[157:199, 146:155] = 255  # the dash's ring
    rgb[160:196, 149:152] = 0  # the dash, 1.8 glyphs long, 4 px above the first glyph
    return rgb


def model_line(**more) -> TextRegion:
    box = (137, 197, 164, 300)  # (the glyphs and their rings, not the dash)
    kw = dict(x0=box[0], y0=box[1], x1=box[2], y1=box[3],
              mask=np.full((box[3] - box[1], box[2] - box[0]), 255, np.uint8), text_box=box, kind="text",
              from_model=True, tier=3, status="untranslated", source_text="それなら",
              glyph=float(G))
    kw.update(more)
    return TextRegion(**kw)


def test_the_region_takes_the_dash_and_the_erase_hole_covers_it():
    rgb = on_tone()
    r = model_line()
    before = artwork.art_mask(rgb, r)
    assert before is not None and not before[175, 150]  # (the dash stays as drawn: the case mended)
    Pipeline._take_dashes(rgb, [r])
    x0, y0, x1, y1 = r.letter_box
    assert y0 <= 157 and (x0, x1, y1) == (137, 164, 300)
    hole = artwork.art_mask(rgb, r)
    assert hole is not None and hole[160:196, 149:152].all() and hole[175, 147] and hole[175, 153]  # dash and ring
    assert not hole[:140].any() and not hole[175, :120].any()  # the tone beyond stays
    took = r.letter_box
    Pipeline._take_dashes(rgb, [r])
    assert r.letter_box == took  # once


def test_its_reading_s_characters_take_it_too():
    rgb = on_tone()
    chars = [(140, 200 + i * (G + 6), 160, 220 + i * (G + 6)) for i in range(4)]
    r = model_line(char_boxes=list(chars))
    Pipeline._take_dashes(rgb, [r])
    assert r.char_boxes[:4] == chars and len(r.char_boxes) == 5
    x0, y0, x1, y1 = r.char_boxes[4]
    assert x0 <= 146 and y0 <= 157 and x1 >= 155 and y1 >= 199


def test_the_plain_box_s_paper_erase_takes_it():
    rgb = np.full((500, 500, 3), 255, np.uint8)  # on paper, the region's box holding the dash, its characters not
    for i in range(4):
        y = 200 + i * (G + 6)
        cv2.rectangle(rgb, (140, y), (140 + G - 1, y + G - 1), (0, 0, 0), 3)
    rgb[160:196, 149:152] = 0
    chars = [(140, 200 + i * (G + 6), 160, 220 + i * (G + 6)) for i in range(4)]
    box = (130, 150, 170, 310)
    r = model_line(x0=box[0], y0=box[1], x1=box[2], y1=box[3], mask=np.full((160, 40), 255, np.uint8),
                   text_box=(138, 198, 162, 302), char_boxes=list(chars))
    left = rgb.copy()
    Pipeline._paper_erase(left, r)
    assert left[175, 150].max() < 100  # (the dash stood beside the erased glyphs)
    Pipeline._take_dashes(rgb, [r])
    out = rgb.copy()
    Pipeline._paper_erase(out, r)
    assert out[160:196, 149:152].min() > 200 and out[200:300, 140:160].min() > 200
    # the same with the region's box drawn round its characters alone: the dash lies past it, and goes all the same
    r = model_line(x0=136, y0=196, x1=164, y1=302, mask=np.full((106, 28), 255, np.uint8),
                   text_box=(138, 198, 162, 302), char_boxes=list(chars))
    Pipeline._take_dashes(rgb, [r])
    assert r.dashes == [(149, 160, 152, 196)] and r.bbox == (136, 196, 164, 302)  # (its own box as it was)
    out = rgb.copy()
    Pipeline._paper_erase(out, r)
    assert out[160:196, 149:152].min() > 200 and out[200:300, 140:160].min() > 200
    assert r.mask.shape == (106, 28)


def test_what_takes_no_dash():
    rgb = on_tone()
    for r in (model_line(status="sfx"), model_line(tag="sfx"), model_line(kind="manual"), model_line(kept="display"),
              model_line(source_text=""), model_line(status="ocr-noise")):
        Pipeline._take_dashes(rgb, [r])
        assert r.letter_box is None
    r = model_line(status="translated", source_text="")  # (a page from the cache: no reading, no glyph)
    r.glyph = 0.0
    Pipeline._take_dashes(rgb, [r])
    assert r.letter_box is not None and r.letter_box[1] <= 157
