"""A cry in thick brush strokes that fills a tall narrow bubble and runs to its outline (`artwork.bubble_paper`).

The page is drawn here (invented shapes; no page of a book) at the figures of the case it stands for: a frame 1920 px
wide, a bubble of 108 x 276 px with a wavy outline and a tail at its foot, three glyphs of strokes 13 px thick and 60
to 90 px wide - one drawn-out stroke swept down through the column from the first glyph to the third, a dot beside it -,
and a small round bubble under it holding a mark of two characters. The layout model (a stand-in) gives the two bubble
boxes and no text box: the cry's text box is the ink its box holds off the inset's edge (`layout._ink_box`), the one
small glyph of the three that reaches no edge; its shape the white area that text box lies on (tier 2), the sliver of
paper beside the swept stroke. Before: the paper fill painted the sliver and the stray erase the dot, every other
stroke stayed, and the translation was turned in the sliver at a fraction of its cap. Now the bubble's paper, all of it,
is the room and the erase; the outline, the tail and the neighbour with its mark stay as drawn. Stand-in readers."""
from __future__ import annotations

import copy
import math

import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw

from taslation import analysis
from taslation import pipeline as pl
from taslation.ocr.charspot import CharspotChar, CharspotReading
from taslation.pipeline import Pipeline
from taslation.regions import PAPER_TIER, TextRegion
from taslation.render import artwork

CRY = (1500, 662, 1608, 938)  # the bubble box the layout model gives (with its tail)
NEIGHBOUR = (1447, 930, 1563, 1021)


class Reader:
    """Reads a crop the size of a glyph or larger as the cry, a smaller one as a mark of two characters."""

    def read_chars(self, image):
        w, h = image.size
        text = "ギャア" if max(w, h) >= 60 else "！？"
        n = len(text)
        if h >= w:
            boxes = [(0.0, i * h / n, float(w), (i + 1) * h / n) for i in range(n)]
        else:
            boxes = [(i * w / n, 0.0, (i + 1) * w / n, float(h)) for i in range(n)]
        return CharspotReading(text, tuple(CharspotChar(c, b, 0.97) for c, b in zip(text, boxes)), 0.97)

    def settle(self, image, read):
        return CharspotReading(read.text, read.chars, read.score, readings=(read.text,) * 3)


class Layout:
    failed = False

    def __init__(self, boxes):
        self.found = boxes

    def boxes(self, rgb, units, cancel=None):
        return list(self.found)


class Eraser(artwork.ArtEraser):
    """The app's art eraser with no model loaded (one asked for would say so: none is, on these bubbles)."""

    def ready(self):
        return True

    def _fill(self, part, hole):
        raise AssertionError("the inpainting is not for a bubble's paper")

    def _refused(self, part, hole):
        return ""


def outline_of(x0=1502, y0=664, x1=1606, y1=910, tail=(1532, 936), waves=16, amp=2.5, n=400):
    """A wavy outline round a tall rounded body, a tail at its foot reaching *tail*."""
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    rx, ry = (x1 - x0) / 2.0 - amp, (y1 - y0) / 2.0 - amp
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        k = amp * math.sin(waves * t)
        c, s = math.cos(t), math.sin(t)
        pts.append((cx + (rx + k) * math.copysign(abs(c) ** 0.5, c), cy + (ry + k) * math.copysign(abs(s) ** 0.5, s)))
    a = min(range(n), key=lambda i: abs(pts[i][0] - (tail[0] - 12)) + 5 * max(0.0, cy - pts[i][1]))
    b = min(range(n), key=lambda i: abs(pts[i][0] - (tail[0] + 14)) + 5 * max(0.0, cy - pts[i][1]))
    a, b = min(a, b), max(a, b)
    return pts[:a + 1] + [tail] + pts[b:]


def cry_page(swept: bool = True, hair: bool = False):
    """The frame (1920 x 1080: a hatched drawing round the bubbles), the cry's strokes, the outlines and the cry's
    interior (bool masks). *swept*: with the drawn-out stroke and its dot (else three glyphs alone). *hair*: a black
    drawing hugging the bubble's right side outside its outline."""
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h), (245, 245, 245))
    d = ImageDraw.Draw(img)
    for k in range(1300, 1920, 9):
        d.line([(k, 560), (k - 160, 1080)], fill=(110, 110, 110), width=2)
    poly = outline_of()
    if hair:
        d.rectangle([1606, 690, 1640, 880], fill=(0, 0, 0))
    d.polygon(poly, fill="white")
    line = Image.new("L", (w, h), 0)
    ImageDraw.Draw(line).line(poly + [poly[0]], fill=255, width=4, joint="curve")
    nb = [1452, 940, 1558, 1018]
    d.ellipse(nb, fill="white")
    ImageDraw.Draw(line).ellipse(nb, outline=255, width=4)
    strokes = Image.new("L", (w, h), 0)
    s = ImageDraw.Draw(strokes)
    x, y, wd = 1554, 690, 13
    s.line([(x - 50, y + 16), (x + 38, y + 8)], fill=255, width=wd)  # (to the outline: the paper cut across)
    s.line([(x - 36, y + 40), (x + 50, y + 34)], fill=255, width=wd)
    s.line([(x - 6, y - 4), (x + 10, y + 64)], fill=255, width=wd)
    s.arc([x - 34, y + 46, x + 30, y + 92], 150, 400, fill=255, width=wd)
    s.ellipse([x + 26, y - 6, x + 36, y + 4], fill=255)
    s.ellipse([x + 36, y + 2, x + 44, y + 10], fill=255)
    y2 = y + 106
    if swept:
        s.line([(x + 10, y + 64), (x - 14, y + 120), (x - 18, y + 175)], fill=255, width=wd, joint="curve")
        s.line([(x + 2, y2 + 10), (x + 40, y2 + 4)], fill=255, width=wd - 3)
        s.line([(x + 18, y2 - 2), (x + 24, y2 + 44)], fill=255, width=wd - 3)
        s.ellipse([x - 30, y2 + 20, x - 22, y2 + 28], fill=255)
    else:
        s.line([(x - 28, y2 + 10), (x + 30, y2)], fill=255, width=wd)
        s.line([(x - 4, y2 - 8), (x + 6, y2 + 46)], fill=255, width=wd)
        s.arc([x - 30, y2 + 8, x + 26, y2 + 52], 200, 340, fill=255, width=wd)
    y3 = y2 + 64
    s.line([(x - 40, y3 + 6), (x + 40, y3)], fill=255, width=wd)
    s.line([(x - 4, y3 - 8), (x + 2, y3 + 56)], fill=255, width=wd)
    s.ellipse([x - 48, y3 + 12, x + 40, y3 + 58], outline=255, width=wd)  # (to the outline at its foot and side)
    rgb = np.asarray(img).copy()
    ln = np.asarray(line) > 0
    inside = Image.new("L", (w, h), 0)
    ImageDraw.Draw(inside).polygon(poly, fill=255)
    interior = (np.asarray(inside) > 0) & ~ln
    ink = (np.asarray(strokes) > 0) & interior
    if swept:  # a dot 2 px right of the swept stroke: it closes on the stroke as the white area is drawn in
        row = 836
        edge = int(np.nonzero(ink[row, 1530:1560])[0].max()) + 1530
        ink[row - 4:row + 4, edge + 3:edge + 10] = True
    rgb[ln] = 0
    rgb[ink] = 0
    rgb[958:985, 1500:1506] = 0  # (the neighbour's mark)
    rgb[990:996, 1500:1506] = 0
    rgb[958:964, 1512:1524] = 0
    rgb[962:978, 1520:1525] = 0
    rgb[976:984, 1514:1519] = 0
    rgb[990:996, 1514:1520] = 0
    return rgb, ink, ln, interior


def run(settings, rgb, text="Gyaaah!"):
    """The page detected (the layout model's two bubble boxes, the classical detectors beside them), read, the cry
    translated as *text* and the page rendered: the cry, the neighbour, the rendered page, the page with the cry's erase
    alone (its lettering's own pixels not counted as strokes left) and the helpers that acted on the cry."""
    settings.detect_model = "on"
    p = Pipeline(settings, ocr=Reader(), translator=None)
    p.layout = Layout([(*map(float, CRY), 0.9, "bubble"), (*map(float, NEIGHBOUR), 0.85, "bubble")])
    p.art_eraser = Eraser(settings.models_dir, "auto", p._paper_erase)
    p._titles = lambda *a, **k: None
    analysis.ensure()
    page = analysis.begin(rgb)
    try:
        regions = p._detect(rgb)
        model = [r for r in regions if r.from_model]
        p._add_sizes((26.0,))
        p._ocr_regions(rgb, model, lambda _m: None, unit_box=(0, 0, rgb.shape[1], rgb.shape[0]))
        cry = next(r for r in model if r.bbox == CRY)
        near = next(r for r in model if r.bbox == NEIGHBOUR)
        cry.status, cry.translated_text = "translated", text
        erased, alone = rgb.copy(), copy.copy(cry)
        alone.mask = cry.mask.copy()
        p._erase_or_plate(erased, alone)
        out = rgb.copy()
        p.cap_sizes([cry], [text])
        p._render(out, [cry, near])
        acted = set(cry.trace.get("acted", ())) if isinstance(cry.trace, dict) else set()
    finally:
        analysis.end(page)
        analysis.stop()
    return cry, near, out, erased, acted


def left_of(out, ink):
    return float(((out.mean(axis=2) < 100) & ink).sum()) / float(ink.sum())


def test_the_stand_in_reproduces_the_fault_as_it_was(settings, monkeypatch):
    """Without the rule (as before): a bubble of tier 2 with no lettering box, the paper fill, the stray erase and the
    turned fit taken, the strokes all but the small glyph and the dot left, the translation far under its cap."""
    monkeypatch.setattr(pl, "PAPER_ROOM", False)
    rgb, ink, _ln, _interior = cry_page()
    cry, near, out, erased, acted = run(settings, rgb)
    assert (cry.kind, cry.tier, cry.letter_box, cry.tag, cry.angle) == ("bubble", 2, None, "", 0.0)
    assert {"paper_fill", "stray_erase", "fit_turned"} <= acted and cry.fitted == "turned"
    assert left_of(erased, ink) > 0.85
    assert cry.size_cap >= 90 and cry.font_size <= 16
    assert near.status in ("ocr-noise", "not-japanese", "low-confidence")


def test_the_cry_s_whole_paper_is_its_erase_and_its_room_outline_tail_and_neighbour_as_drawn(settings):
    rgb, ink, ln, interior = cry_page()
    cry, near, out, erased, acted = run(settings, rgb)
    assert (cry.kind, cry.tier) == ("bubble", PAPER_TIER) and "bubble_paper" in acted and "stray_erase" not in acted
    # the strokes gone but for their tips against the outline (within its band: a few pixels)
    left = (erased.mean(axis=2) < 100) & ink
    assert left_of(erased, ink) < 0.1
    band = cv2.dilate(ln.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
    assert (left & ~band).sum() <= 0.005 * ink.sum()  # (bits of the foot's glyph where it ran into the tail's root)
    # the outline and the tail as drawn; nothing beyond the cry's interior changed but the lettering's own pixels
    assert (out[ln] == rgb[ln]).all(axis=1).mean() > 0.98
    changed = (out != rgb).any(axis=2)
    assert (changed & ~interior).sum() <= 0.002 * changed.sum()
    assert near.status in ("ocr-noise", "not-japanese", "low-confidence")
    around = ~interior[920:1030, 1440:1570]  # (the neighbour below and the drawing round it)
    assert np.array_equal(out[920:1030, 1440:1570][around], rgb[920:1030, 1440:1570][around])
    # the room is the bubble's paper: the translation set across it at the width's size, upright, untouched by "tight"
    assert cry.fitted == "" and cry.font_size >= 20 and "tight" not in cry.letter_flags
    lettered = (out != rgb).any(axis=2) & (out.mean(axis=2) < 128)
    ys, xs = np.nonzero(lettered)
    ix = np.nonzero(interior.any(axis=0))[0]
    assert xs.max() - xs.min() >= 0.6 * (ix.max() - ix.min())


def test_a_long_cry_turned_in_the_paper_runs_its_length(settings, monkeypatch):
    """Where the line across the bubble would be under the readable size (the existing rule for a turn), it is turned
    in the bubble's paper - along its whole length, at the size that length gives (the sliver gave 5 px less)."""
    rgb, _ink, _ln, interior = cry_page()
    cry, _near, out, _erased, _acted = run(settings, rgb, "AAAAAAAAAAAARRRRGH!!!")
    assert cry.fitted == "turned" and cry.font_size >= settings.readable_font_size
    ys, _xs = np.nonzero((out != rgb).any(axis=2) & (out.mean(axis=2) < 128) & interior)
    iy = np.nonzero(interior.any(axis=1))[0]
    assert ys.max() - ys.min() >= 0.7 * (iy.max() - iy.min())
    monkeypatch.setattr(pl, "PAPER_ROOM", False)
    before, _near, _out, _erased, _acted = run(settings, rgb, "AAAAAAAAAAAARRRRGH!!!")
    assert before.font_size < cry.font_size


def test_the_same_cry_without_the_swept_stroke_is_taken_too(settings):
    rgb, ink, _ln, _interior = cry_page(swept=False)
    cry, _near, out, erased, acted = run(settings, rgb)
    assert cry.tier == PAPER_TIER and left_of(erased, ink) < 0.1


def test_a_drawing_hugging_the_outline_stays_as_drawn(settings):
    rgb, ink, _ln, _interior = cry_page(hair=True)
    cry, _near, out, erased, _acted = run(settings, rgb)
    assert cry.tier == PAPER_TIER and left_of(erased, ink) < 0.1
    assert np.array_equal(out[690:881, 1610:1641], rgb[690:881, 1610:1641])  # (the black beyond the outline)


def ordinary_page():
    """A white page with an elliptic bubble holding two columns of small glyph-like strokes, clear of its outline."""
    img = Image.new("RGB", (700, 900), "white")
    d = ImageDraw.Draw(img)
    d.ellipse([245, 215, 425, 545], fill="white", outline=(0, 0, 0), width=4)
    for col, x in enumerate((300, 350)):
        for i in range(7):
            y = 260 + 34 * i
            k = (3 * i + 5 * col) % 7
            d.rectangle([x, y, x + 12 + 2 * k, y + 3], fill=(0, 0, 0))
            d.rectangle([x + 4 + k, y - 6, x + 7 + k, y + 10 + 2 * k], fill=(0, 0, 0))
    return np.asarray(img).copy()


@pytest.mark.parametrize("tier", [0, 1, 2])
def test_a_bubble_whose_shape_holds_its_lettering_keeps_its_shape(tier):
    """An ordinary bubble: its shape (a white area, its lettering as holes) holds every stroke: no paper room."""
    rgb = ordinary_page()
    r = TextRegion(240, 210, 431, 551, np.zeros((341, 191), np.uint8), (295, 250, 390, 480), kind="bubble",
                   from_model=True)
    yy, xx = np.mgrid[0:341, 0:191]
    r.mask = ((((xx + 240 - 335) / 85.0) ** 2 + ((yy + 210 - 380) / 160.0) ** 2) <= 1.0).astype(np.uint8) * 255
    r.tier = tier
    assert artwork.bubble_paper(rgb, r) is None
    r.tier = 3  # (a plain box: its characters' erase, never the paper room)
    r.mask[:] = 0
    assert artwork.bubble_paper(rgb, r) is None


def test_a_bubble_open_to_the_page_has_no_paper_room():
    """The outline broken: the paper runs out to the page, no piece is closed all round - the shape stays."""
    rgb, _ink, ln, _interior = cry_page()
    rgb = rgb.copy()
    rgb[780:800, 1598:1612] = 245  # (a gap in the outline's right side)
    r = TextRegion(*CRY, np.zeros((CRY[3] - CRY[1], CRY[2] - CRY[0]), np.uint8), (1547, 793, 1596, 842),
                   kind="bubble", from_model=True)
    r.tier = 2
    r.mask[130:190, 50:100] = 255
    assert artwork.bubble_paper(rgb, r) is None


def test_a_bubble_whose_shape_is_most_of_its_paper_keeps_it_whatever_ink_it_leaves_out(monkeypatch):
    """A bubble's shape that is most of its paper (here 3/4 of it) but leaves a column of its lettering out - as the
    sample set's bubbles did, their outline's inner edge and the lettering beside it counted as left out - keeps its
    shape (`PAPER_SHAPE_MOST`): taken, the erase without `within_outline` cut their outlines. Only a shape under half
    of the paper (the cry's sliver: 0.18) takes the paper."""
    rgb = ordinary_page()
    r = TextRegion(240, 210, 431, 551, np.zeros((341, 191), np.uint8), (295, 250, 390, 480), kind="bubble",
                   from_model=True)
    yy, xx = np.mgrid[0:341, 0:191]
    r.mask = ((((xx + 240 - 335) / 85.0) ** 2 + ((yy + 210 - 380) / 160.0) ** 2) <= 1.0).astype(np.uint8) * 255
    r.mask[:, 295 - 240:335 - 240] = 0  # (the first column of lettering left out of the shape)
    r.tier = 2
    assert artwork.bubble_paper(rgb, r) is None
    monkeypatch.setattr(artwork, "PAPER_SHAPE_MOST", 1.0)  # (without the gate: the paper taken)
    assert artwork.bubble_paper(rgb, r) is not None
