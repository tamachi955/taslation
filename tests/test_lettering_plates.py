"""Lettering that is not a bubble's typeset text: hand lettering in a bubble's paper, display lettering on a picture in
colour, lettering on the art whose erase failed, and what stays as it was. Each page is drawn here (invented shapes and
invented words; no page of a book): (a) a cry in thick strokes run together in a white bubble with a wavy outline,
which the classical detectors take for a drawing, given as the layout model's lettering of its own, is a line of the
bubble - erased to the bubble's paper, the outline intact, lettered inside it near its strokes' size, upright, no sound
word - and a page from the cache finds the same bubble (`Pipeline._shell_of`); (b) huge saturated glyph shapes with a
glow on a picture in colour stay as drawn and their translation goes on a plate with a backing, at the readable size or
more, inside the page (`Pipeline._display_kept`, `render.plate`); (c) a sound word drawn in black on the art whose
erase left its strokes stays as drawn, its translation on a plate that covers little of it (`Pipeline._erase_failed`),
and thin lettering erased off a dense tone, whose lines stay, is no failure;
(d) one or two characters with a mark, small or read unsure, are left as drawn as before; (e) an ordinary typeset
bubble is lettered pixel for pixel as without these rules. Stand-in readers; no model is loaded."""
from __future__ import annotations

import math

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

from taslation import pipeline as pl
from taslation.cache import CachedBubble, CachedPage
from taslation import fingerprint as fp
from taslation.detect.bubbles import BubbleDetector, DetectorConfig
from taslation.detect.layout import Shaper
from taslation.ocr.charspot import CharspotChar, CharspotReading
from taslation.pageimages import ErasedRegion
from taslation.pipeline import Pipeline
from taslation.regions import TextRegion
from taslation.render import plate as plates


# ------------------------------------------------------------------ stand-ins
class Reader:
    """Reads a tall crop (a column) as *column* and any other as *row*, its characters' boxes laid along it, at
    *score*; the other readers read alike."""

    def __init__(self, column: str, row: str = "", score: float = 0.97):
        self.column, self.row, self.score = column, row, score

    def read_chars(self, image):
        w, h = image.size
        text = self.column if h > 1.5 * w else self.row
        n = max(1, len(text))
        if h > 1.5 * w:
            boxes = [(0.0, i * h / n, float(w), (i + 1) * h / n) for i in range(n)]
        else:
            boxes = [(i * w / n, 0.0, (i + 1) * w / n, float(h)) for i in range(n)]
        return CharspotReading(text, tuple(CharspotChar(c, b, self.score) for c, b in zip(text, boxes)), self.score)

    def settle(self, image, read):
        return CharspotReading(read.text, read.chars, read.score, readings=(read.text, read.text, read.text))


class KeepsStrokes:
    """An art eraser whose erase leaves the lettering as it was (as the paper fill does on a ground that is not flat
    where it takes no stroke): the case the failure judgement is for."""

    failed = False
    setting = "auto"

    def ready(self):
        return True

    def erase(self, image, region, *args, **kwargs):
        return (255, 255, 255)


def model_text(box) -> TextRegion:
    """The layout model's region of lettering of its own (class text) over *box*, as `model_regions` makes it."""
    x0, y0, x1, y1 = box
    return TextRegion(x0, y0, x1, y1, np.full((y1 - y0, x1 - x0), 255, np.uint8), box, kind="text", from_model=True)


def shaped(rgb, r: TextRegion, classical=()) -> TextRegion:
    r.after = Shaper().rebuilt(rgb, r, list(classical))
    return r


def box_of(mask: np.ndarray):
    ys, xs = np.nonzero(mask)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def grown(mask: np.ndarray, size: int) -> Image.Image:
    return Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(size))


def read(p: Pipeline, rgb, regions):
    p._add_sizes((30.0,))
    p._ocr_regions(rgb, regions, lambda _m: None, unit_box=(0, 0, rgb.shape[1], rgb.shape[0]))
    return regions


# ------------------------------------------------------------------ (a) hand lettering in a bubble
def wavy(cx, cy, rx, ry, waves=9, amp=0.06, n=180):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        k = 1 + amp * math.sin(waves * t)
        pts.append((cx + rx * k * math.cos(t), cy + ry * k * math.sin(t)))
    return pts


def hand_page(bubble=(450, 490, 95, 300), poly=None):
    """A hatched page with a white bubble of a wavy outline (*bubble*: centre and radii; or the outline *poly*) holding
    a cry that fills it: thick strokes, one long stroke run on through them (one piece: the classical detectors take it
    for a drawing) and three dots. The page, the strokes, the outline and the bubble's interior (bool masks)."""
    w, h = 900, 1300
    img = Image.new("RGB", (w, h), (235, 235, 235))
    d = ImageDraw.Draw(img)
    for k in range(0, 1300, 11):
        d.line([(k, 0), (k - 300, h)], fill=(120, 120, 120), width=2)
    poly = poly or wavy(*bubble)
    inside = Image.new("L", (w, h), 0)
    ImageDraw.Draw(inside).polygon(poly, fill=255)
    d.polygon(poly, fill="white")
    line = Image.new("L", (w, h), 0)
    ImageDraw.Draw(line).line(poly + [poly[0]], fill=255, width=5, joint="curve")
    strokes = Image.new("L", (w, h), 0)
    s = ImageDraw.Draw(strokes)
    x, y, wd = 450, 260, 16
    s.line([(x - 35, y + 15), (x + 35, y + 5)], fill=255, width=wd)
    s.line([(x + 5, y - 30), (x - 5, y + 45), (x - 30, y + 40)], fill=255, width=wd, joint="curve")
    s.arc([x - 40, y + 85, x + 35, y + 155], 200, 520, fill=255, width=wd)
    s.line([(x - 15, y + 65), (x + 5, y + 160)], fill=255, width=wd)
    s.ellipse([x - 35, y + 190, x + 30, y + 255], outline=255, width=wd)
    s.line([(x + 8 * math.sin(i / 7.0), y + 40 + i * 2) for i in range(170)], fill=255, width=wd, joint="curve")
    for k in range(3):
        s.ellipse([x - 9, y + 410 + k * 30 - 9, x + 9, y + 410 + k * 30 + 9], fill=255)
    rgb = np.asarray(img).copy()
    outline = np.asarray(line) > 0
    ink = np.asarray(strokes) > 0
    rgb[outline] = 0
    rgb[ink] = 0
    return rgb, ink, outline, (np.asarray(inside) > 0) & ~outline


def test_hand_lettering_in_a_bubble_s_paper_is_a_line_of_the_bubble_erased_to_its_paper(settings):
    rgb, ink, outline, interior = hand_page()
    assert BubbleDetector(DetectorConfig()).detect(rgb) == []  # (one piece run through: taken for a drawing)
    r = shaped(rgb, model_text(box_of(ink)))
    p = Pipeline(settings, ocr=Reader("うわああ"), translator=None)
    p._titles = lambda *a, **k: None  # (the page has no other line: no title page)
    read(p, rgb, [r])
    assert (r.status, r.kind, r.tag, r.sound, r.angle) == ("untranslated", "bubble", "", "", 0.0)
    assert r.tier == 2 and r.after is None
    bx0, by0, bx1, by1 = box_of(interior)
    assert abs(r.x0 - bx0) <= 8 and abs(r.y0 - by0) <= 8 and abs(r.x1 - bx1) <= 8 and abs(r.y1 - by1) <= 8
    r.status, r.translated_text = "translated", "Waaah!"
    erased = rgb.copy()
    p._erase_or_plate(erased, r)  # (the erase alone: the strokes gone, to the bubble's paper)
    assert ((erased.mean(axis=2) < 100) & ink).sum() < 0.01 * ink.sum() and r.plate == ""
    out = rgb.copy()
    p._render(out, [r])
    core = interior & ~(np.asarray(grown(outline, 15)) > 0)
    # the outline as it was
    assert (out[outline] == rgb[outline]).all(axis=1).mean() > 0.97
    # the translation inside the interior, near its strokes' size (within the size cap and `max_font_size`)
    changed = (out != rgb).any(axis=2)
    assert (changed & ~interior).sum() <= 4  # (a pixel of the outline's inner edge, where a stroke came near it)
    # (set across the bubble, not in the cry's column: before, 21 px in a column of 128 px glyphs)
    glyph = pl._glyph_of(r)
    lx0, _ly0, lx1, _ly1 = box_of((out != erased).any(axis=2))
    ix0, _iy0, ix1, _iy1 = box_of(interior)
    assert lx1 - lx0 >= 0.6 * (ix1 - ix0) and r.fitted != plates.PLATE_FRAME
    assert r.font_size >= min(settings.max_font_size, int(0.33 * glyph))
    # the paper round the translation (clear of its letters and their anti-aliasing): white
    paper = core & ~(np.asarray(grown(out.mean(axis=2) < 250, 7)) > 0)
    assert paper.sum() > 0.5 * core.sum() and np.abs(out[paper].astype(int) - 255).max() <= 12


def test_a_page_from_the_cache_finds_the_same_bubble_and_its_hand_lettering(settings):
    rgb, ink, _outline, _interior = hand_page()
    r = shaped(rgb, model_text(box_of(ink)))
    p = Pipeline(settings, ocr=Reader("うわああ"), translator=None)
    p._titles = lambda *a, **k: None
    read(p, rgb, [r])
    unit = fp.PageUnit((0, 0, rgb.shape[1], rgb.shape[0]), "f" * 16, 0)
    cb = CachedBubble(box=unit.normalize(r.bbox), text="Waaah!", hand=True)
    assert CachedBubble.from_json(cb.to_json()).hand and "kept" not in cb.to_json()
    live = shaped(rgb, model_text(box_of(ink)))
    (again,) = [q for q in p._apply_cached(unit, CachedPage("f" * 16, 1.0, [cb]), [live], rgb)
                if q.status == "translated"]
    assert (again.kind, again.bbox, again.hand, again.angle) == ("bubble", r.bbox, True, 0.0)
    assert np.array_equal(again.mask, r.mask)
    assert p._look_of(again) == "shout"  # (no hand lettering in the sheet: a shout's, heavier)
    # a page an earlier version cached (no word of its hand lettering): lettered as it was, a sound word at its slant
    old = CachedBubble(box=unit.normalize(box_of(ink)), text="Waaah!", sfx=True, angle=12.0)
    live = shaped(rgb, model_text(box_of(ink)))
    (again,) = [q for q in p._apply_cached(unit, CachedPage("f" * 16, 1.0, [old]), [live], rgb)
                if q.status == "translated"]
    assert (again.kind, again.tag, again.angle, again.hand) == ("text", "sfx", 12.0, False)


def test_large_lettering_in_paper_that_is_no_bubble_s_takes_none(settings):
    """The paper round the cry is no bubble's: it holds a drawing off the lettering; it is a panel's white ground far
    larger than the lettering; it is drawn round irregularly (a panel's ground between its drawings). The same cry
    in a round bubble it fills takes that bubble."""
    p = Pipeline(settings, ocr=Reader("うわああ"), translator=None)
    tall = (450, 540, 90, 400)  # (room under the cry: paper past the ink's reach, inside the bubble)
    rgb, ink, _outline, _interior = hand_page(tall)
    r = model_text(box_of(ink))
    assert p._shell_of(rgb, r) is not None
    face = Image.fromarray(rgb)
    ImageDraw.Draw(face).ellipse([430, 840, 470, 880], fill=(0, 0, 0))  # (a drawing in the paper, off the lettering)
    assert p._shell_of(np.asarray(face).copy(), r) is None
    panel = [(150, 120), (750, 120), (750, 1000), (150, 1000)]  # (a panel's white ground: 6 times the lettering's box)
    rgb, ink, _outline, _interior = hand_page(poly=panel)
    assert p._shell_of(rgb, model_text(box_of(ink))) is None
    # (paper as tight round the cry as a bubble's, with a spur reaching off it: two thirds of its convex hull)
    ragged = [(380, 200), (520, 200), (520, 780), (380, 780), (380, 620), (200, 620), (200, 560), (380, 560)]
    rgb, ink, _outline, _interior = hand_page(poly=ragged)
    assert p._shell_of(rgb, model_text(box_of(ink))) is None
    straight = [(380, 200), (520, 200), (520, 780), (380, 780)]  # (the same paper without the spur: a box it fills)
    rgb, ink, _outline, _interior = hand_page(poly=straight)
    assert p._shell_of(rgb, model_text(box_of(ink))) is not None


# ------------------------------------------------------------------ (b) display lettering on a picture in colour
def cover_page():
    """A picture in colour (a gradient, soft discs), a column of four huge saturated glyph shapes with a blurred glow
    and three narration lines of small strokes on it. The page, the glyphs' mask, the column's box, the lines' boxes."""
    w, h = 900, 1300
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rgb = np.zeros((h, w, 3), np.float32)
    rgb[..., 0] = 60 + 120 * xx / w
    rgb[..., 1] = 90 + 100 * yy / h
    rgb[..., 2] = 200 - 80 * (xx + yy) / (w + h)
    for cx, cy, rad, col in ((300, 500, 220, (230, 180, 120)), (650, 900, 260, (90, 150, 210))):
        m = ((xx - cx) ** 2 + (yy - cy) ** 2) < rad * rad
        rgb[m] = 0.5 * rgb[m] + 0.5 * np.array(col, np.float32)
    glyphs = Image.new("L", (w, h), 0)
    g = ImageDraw.Draw(glyphs)
    x, y, s = 700, 120, 150
    for k in range(4):
        top = y + k * s * 1.05
        g.rectangle([x - s * 0.4, top, x + s * 0.4, top + 22], fill=255)
        g.rectangle([x - 11, top, x + 11, top + s * 0.9], fill=255)
        g.ellipse([x - s * 0.35, top + s * 0.35, x + s * 0.3, top + s * 0.85], outline=255, width=20)
    glow = np.asarray(glyphs.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(9)), np.float32)
    a = glow[..., None] / 255.0
    rgb = rgb * (1 - 0.85 * a) + np.array([255, 250, 210], np.float32) * 0.85 * a
    mask = np.asarray(glyphs) > 0
    rgb[mask] = (225, 20, 40)
    page = np.clip(rgb, 0, 255).astype(np.uint8)
    lines = []
    for k in range(3):  # (narration: a row of small dark strokes each)
        lx, ly = 80, 1000 + 60 * k
        for i in range(7):
            page[ly:ly + 26, lx + 32 * i:lx + 32 * i + 4] = 20
            page[ly + 11:ly + 15, lx + 32 * i - 8:lx + 32 * i + 12] = 20
        lines.append((lx - 10, ly - 2, lx + 32 * 7 + 4, ly + 28))
    return page, mask, box_of(mask), lines


def test_display_lettering_on_a_colour_picture_stays_as_drawn_and_its_translation_goes_on_a_plate(settings,
                                                                                                 monkeypatch):
    # (the rule by the ring round the lettering alone, as on a page not judged in colour: `COLOUR_KEPT` takes this
    # page's lettering on the art whatever its size, tests/test_colour_pages.py)
    monkeypatch.setattr(pl, "COLOUR_KEPT", False)
    page, glyphs, column, lines = cover_page()
    regions = [model_text(column)] + [model_text(b) for b in lines]
    for r in regions:
        shaped(page, r)
    p = Pipeline(settings, ocr=Reader("星海伝説", "遠い未来の物語"), translator=None)
    read(p, page, regions)
    title, *rest = regions
    assert title.status == "untranslated" and title.kept == "display"
    assert all(r.kept == "" for r in rest)
    title.status, title.translated_text = "translated", "Legend of the Star Sea"
    out = page.copy()
    p._render(out, [title])
    assert title.plate == "display" and title.fitted == plates.PLATE_FRAME
    assert title.font_size >= settings.readable_font_size
    changed = (out != page).any(axis=2)
    x0, y0, x1, y1 = box_of(changed)  # the plate, and nothing else of the page changed
    assert changed[y0:y1, x0:x1].mean() > 0.9  # (a backing: the whole plate)
    h, w = page.shape[:2]
    fx0, fy0, fx1, fy1 = plates.plate_frame(title, w, h, p._plate_top(title), settings.line_spacing)
    assert fx0 <= x0 and fy0 <= y0 and x1 <= fx1 and y1 <= fy1 and 0 <= x0 and x1 <= w and 0 <= y0 and y1 <= h
    outside = np.ones(changed.shape, bool)
    outside[y0:y1, x0:x1] = False
    assert np.array_equal(out[outside], page[outside])  # the picture and the lettering untouched past the plate
    assert y1 == title.y1  # (a tall column: inside its box, at its foot, over its last glyph's lower part)
    assert (glyphs & changed).sum() <= plates.PLATE_COVER_MOST * glyphs.sum()
    # the backing: the picture under the plate pulled to one tone, the lines in the other
    under = out[y0 + 2:y1 - 2, x0 + 2:x1 - 2].astype(np.float32)
    assert under.std(axis=(0, 1)).max() < page[y0:y1, x0:x1].astype(np.float32).std(axis=(0, 1)).max() + 60


def test_display_lettering_read_unsure_is_left_as_drawn_and_one_the_reader_gave_a_kind_is_lettered(settings,
                                                                                                   monkeypatch):
    monkeypatch.setattr(pl, "COLOUR_KEPT", False)  # (as above; on a page in colour it goes on a plate)
    page, _glyphs, column, lines = cover_page()
    regions = [model_text(column)] + [model_text(b) for b in lines]
    for r in regions:
        shaped(page, r)
    p = Pipeline(settings, ocr=Reader("星海伝説", "遠い未来の物語", score=0.75), translator=None)
    read(p, page, regions)
    assert regions[0].status == "low-confidence" and regions[0].kept == ""  # (`_big_unsure`, as before)
    told = [model_text(column)] + [model_text(b) for b in lines]
    told[0].tag = "narration"
    for r in told:
        shaped(page, r)
    read(Pipeline(settings, ocr=Reader("星海伝説", "遠い未来の物語"), translator=None), page, told)
    assert told[0].status == "untranslated" and told[0].kept == ""


# ------------------------------------------------------------------ (c) a sound word on the art whose erase failed
def sfx_page():
    """A grey drawing (a gradient with speed lines) with a sound word of thick black strokes on it. The page, the
    strokes, their box."""
    w, h = 900, 1300
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    g = 150 + 80 * (xx / w)
    img = Image.fromarray(np.repeat(g[..., None], 3, axis=2).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for k in range(0, 1100, 14):
        d.line([(k, 0), (k + 200, h)], fill=(110, 110, 110), width=1)
    strokes = Image.new("L", (w, h), 0)
    s = ImageDraw.Draw(strokes)
    for a, b in (((300, 400), (420, 380)), ((360, 330), (350, 470)), ((450, 360), (520, 470)),
                 ((470, 350), (540, 330))):
        s.line([a, b], fill=255, width=18)
    page = np.asarray(img).copy()
    ink = np.asarray(strokes) > 0
    page[ink] = 0
    return page, ink, box_of(ink)


def test_a_sound_word_on_the_art_whose_erase_left_it_stays_as_drawn_its_translation_on_a_plate(settings):
    page, ink, box = sfx_page()
    r = shaped(page, model_text(box))
    p = Pipeline(settings, ocr=Reader("ドン", "ドン"), translator=None)
    read(p, page, [r])
    assert (r.status, r.tag, r.sound, r.kind) == ("untranslated", "sfx", "read", "text")
    r.status, r.translated_text = "translated", "BOOM"
    p.art_eraser = KeepsStrokes()
    out = page.copy()
    p._render(out, [r])
    assert r.plate == "failed" and r.fitted == plates.PLATE_FRAME
    assert r.font_size >= settings.readable_font_size
    changed = (out != page).any(axis=2)
    assert (changed & ink).sum() <= plates.PLATE_COVER_MOST * ink.sum()  # (the strokes left as drawn, nearly all)
    x0, y0, x1, y1 = box_of(changed)  # (the plate: inside the box at its foot or top, or past its edge)
    assert y1 == r.y1 or y0 == r.y0 or y0 >= r.y1 or y1 <= r.y0
    # the same region erased by the paper fill (no art eraser): lettered in place as ever, no plate
    again = shaped(page, model_text(box))
    read(p, page, [again])
    again.status, again.translated_text = "translated", "BOOM"
    p.art_eraser = None
    out = page.copy()
    p._render(out, [again])
    assert again.plate == "" and again.fitted != plates.PLATE_FRAME


def test_lettering_erased_off_a_tone_is_no_failure_the_tone_s_lines_being_its_ground_s(settings):
    """Thin lettering on a dense tone: the right erase keeps the tone's lines, most of the box's ink, as they were. The
    ground's own ink (the ring round the box) is not the lettering's: no plate. Left as it was, the erase failed."""
    w, h = 600, 600
    tone = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(tone)
    for k in range(-h, w, 5):
        d.line([(k, 0), (k + h, h)], fill=(60, 60, 60), width=2)
    ground = np.asarray(tone).copy()
    lettered = tone.copy()
    d = ImageDraw.Draw(lettered)
    for a, b in (((240, 240), (360, 240)), ((300, 230), (300, 370)), ((250, 300), (350, 360)),
                 ((350, 290), (250, 365))):
        d.line([a, b], fill=(0, 0, 0), width=3)
    page = np.asarray(lettered).copy()
    r = model_text((236, 226, 364, 374))
    p = Pipeline(settings, ocr=None, translator=None)
    wx0, wy0, wx1, wy1 = window = p._erase_reach(page, r)
    before = page[wy0:wy1, wx0:wx1].copy()
    ink = plates.ink_of(before[226 - wy0:374 - wy0, 236 - wx0:364 - wx0], False)
    kept = (plates.ink_of(ground, False)[226:374, 236:364] & ink).sum() / ink.sum()
    assert kept > pl.ERASE_LEFT_MOST  # (the tone: most of the box's ink, which the right erase keeps)
    assert not p._erase_failed(before, ground.copy(), r, window)
    assert p._erase_failed(before, page.copy(), r, window)


def test_an_erase_taken_from_the_session_s_memo_keeps_its_plate():
    record = ErasedRegion(b"k", (1, 2, 3), (0, 0, 0, 0), b"", plate="failed")
    r = TextRegion(0, 0, 4, 4, np.full((4, 4), 255, np.uint8), (0, 0, 4, 4))
    record.settle(r)
    assert r.plate == "failed"


# ------------------------------------------------------------------ (d) one or two characters with a mark
@pytest.mark.parametrize("reading, score", [("あ！", 0.5), ("！？", 0.99)])
def test_one_or_two_characters_with_a_mark_are_left_as_drawn_as_before(settings, reading, score):
    rgb, _ink, _outline, _interior = hand_page()
    mark = rgb.copy()
    mark[180:200, 560:566] = 0  # (a small mark in the bubble's paper beside the cry)
    mark[204:209, 560:566] = 0
    r = shaped(mark, model_text((555, 175, 572, 212)))
    p = Pipeline(settings, ocr=Reader(reading, reading, score=score), translator=None)
    read(p, mark, [r])
    assert r.status in ("low-confidence", "ocr-noise", "not-japanese") and r.kind == "text"
    assert (r.kept, r.plate, r.tag) == ("", "", "")
    out = mark.copy()
    p._render(out, [r])
    assert np.array_equal(out, mark)


# ------------------------------------------------------------------ (e) an ordinary typeset bubble
def typeset_page():
    """A white page with an elliptic bubble holding two columns of small glyph-like strokes."""
    img = Image.new("RGB", (700, 900), "white")
    d = ImageDraw.Draw(img)
    d.ellipse([245, 215, 425, 545], fill="white", outline=(0, 0, 0), width=4)
    for col, x in enumerate((300, 350)):
        for i in range(7):  # (glyphs of strokes that differ, as a column's do: alike, they would read as a tone)
            y = 260 + 34 * i
            k = (3 * i + 5 * col) % 7
            d.rectangle([x, y, x + 12 + 2 * k, y + 3], fill=(0, 0, 0))
            d.rectangle([x + 4 + k, y - 6, x + 7 + k, y + 10 + 2 * k], fill=(0, 0, 0))
            if k % 2:
                d.rectangle([x + 2, y + 14, x + 22, y + 17], fill=(0, 0, 0))
            else:
                d.ellipse([x + 12, y + 8, x + 24, y + 20], outline=(0, 0, 0), width=3)
    return np.asarray(img).copy()


def test_an_ordinary_typeset_bubble_is_lettered_pixel_for_pixel_as_without_these_rules(settings, monkeypatch):
    rgb = typeset_page()
    p = Pipeline(settings, ocr=Reader("どこへ行くつもりだ", "どこへ行くつもりだ"), translator=None)

    def lettered() -> tuple[np.ndarray, TextRegion]:
        regions = p._detect_classical(rgb)
        bubbles = [r for r in regions if r.kind == "bubble"]
        assert len(bubbles) == 1
        read(p, rgb, bubbles)
        (b,) = bubbles
        b.status, b.translated_text = "translated", "Where do you think you're going?"
        out = rgb.copy()
        p._render(out, [b])
        return out, b

    now, b = lettered()
    assert (b.kind, b.kept, b.plate, b.hand) == ("bubble", "", "", False) and b.fitted != plates.PLATE_FRAME
    monkeypatch.setattr(Pipeline, "_shell_of", lambda self, rgb, r: None)
    monkeypatch.setattr(Pipeline, "_display_kept", lambda self, *a, **k: None)
    monkeypatch.setattr(pl, "PLATE_FAILED", False)
    before, _b = lettered()
    assert np.array_equal(now, before)
