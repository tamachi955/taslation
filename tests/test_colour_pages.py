"""Lettering on the art of a page in colour stays as drawn and its translation goes on a plate beside it
(`Pipeline._colour_kept`, `render.plate.place_beside`), and an erase on the page that fails or is refused puts the
drawing back (`Pipeline._erase_or_plate`). Each page is drawn here, in a 1920 x 1032 frame as the reader's viewer shows
a page (invented shapes and invented words; no page of a book):

(a) a cover: a dark picture with saturated figures, a logo of white strokes in an ornamental frame, a column of three
big saturated blue glyphs with a pale glow, a caption of three lines with a pale glow and a block of small credits under
it - the four regions of the cover the rule was made for (kinds "text-dark", read 0.65, 0.92, 0.75 and 0.91);
(b) a contents page in colour: four list entries of saturated glyphs with a glow, 10 to 20 px apart;
(c) a title page in colour: a tall column of huge gradient glyphs the page's full height, read unsure, a narrower
column on a yellow band and a small label;
(d) a page in colour with white paper bubbles: lettered as before, and a sound word on its art kept;
(e) a black-and-white page and a cream-tinted one: as before, byte for byte.

The layout model and the readers are stand-ins; the inpainting is a stand-in that fills its hole flat with the ring's
colour (the flat fill seen on the owner's page), so nothing is loaded."""
from __future__ import annotations

import dataclasses

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

from taslation import analysis
from taslation import fingerprint as fp
from taslation import pipeline as pl
from taslation.cache import CachedBubble, CachedPage
from taslation.config import Settings
from taslation.ocr.charspot import CharspotChar, CharspotReading
from taslation.pipeline import Pipeline
from taslation.render import artwork
from taslation.render import plate as plates

W, H = 1920, 1032
PAGE = (600, 87, 1320, 1032)  # the page unit: a portrait page in the viewer's dark window (margins 296, 87, 328, 0)


# ------------------------------------------------------------------ stand-ins
class Reader:
    """Reads a crop as the entry of *table* (box size, text, score, glyph size) whose size is nearest its own, its
    characters squares of that glyph size laid from its corner (down a column, across a row); a crop near none reads
    as nothing. The other readers read alike."""

    def __init__(self, table):
        self.table = table

    def read_chars(self, image):
        w, h = image.size
        size, text, score, glyph = min(self.table, key=lambda e: abs(e[0][0] - w) + abs(e[0][1] - h))
        if abs(size[0] - w) + abs(size[1] - h) > 0.35 * (size[0] + size[1]):
            return CharspotReading("", (), 0.0)
        g = float(min(glyph, w, h))
        down = h > 1.2 * w
        boxes = []
        for i in range(len(text)):
            k = i * 1.1 * g
            k = min(k, (h if down else w) - g)
            boxes.append((0.0, k, g, k + g) if down else (k, 0.0, k + g, g))
        return CharspotReading(text, tuple(CharspotChar(c, b, score) for c, b in zip(text, boxes)), score)

    def settle(self, image, read):
        return CharspotReading(read.text, read.chars, read.score, readings=(read.text, read.text, read.text))


class Layout:
    def __init__(self, dets):
        self.dets = dets
        self.failed = False

    def boxes(self, rgb, units, cancel=None):
        return list(self.dets)


class FlatFill(artwork.ArtEraser):
    """The art eraser with an inpainting that fills its hole flat with the median of the window round it (a large
    hole on a picture comes out so), never refused unless *refuse*."""

    refuse = ""

    def ready(self):
        return True

    def _fill(self, part, hole):
        out = part.copy()
        ground = np.median(part[~hole][:, :3], axis=0) if (~hole).any() else np.array([128, 128, 128])
        out[hole, :3] = ground.astype(np.uint8)
        return out

    def _refused(self, part, hole):
        return self.refuse


def pipeline(table, dets, **settings) -> Pipeline:
    s = Settings()
    s.validate()
    s.detect_model = "on"
    s.margins = [296, 87, 328, 0]  # (the capture area of the owner's viewer)
    for k, v in settings.items():
        setattr(s, k, v)
    p = Pipeline(s, ocr=Reader(table), translator=None)
    p.layout = Layout(dets)
    p.art_eraser = FlatFill(s.models_dir, "auto", p._paper_erase)
    p._titles = lambda *a, **k: None  # (a cover's few lines: translated on the owner's page, as here)
    return p


PLATES: list = []  # (the region's box, the plate) of each plate placed, as `run` records them


def run(p: Pipeline, rgb: np.ndarray, texts: dict, unit=PAGE, sizes=(17.0, 16.0, 18.0)):
    """The page read (the book's usual size so far *sizes*: a session's second page), the regions read as text
    translated as *texts* says (by their box's size, nearest), lettered. The model's regions and the page; the plates
    placed in `PLATES` (in the page's coordinates: a region lettered in a window of its own, `Pipeline._set_around`,
    places its plate in the window's)."""
    analysis.ensure()
    analysis.begin(rgb)
    regions = p._detect(rgb)
    model = [r for r in regions if r.from_model]
    for r in model:
        r.scale = p.page_scale(rgb)  # (placed on its page, as `process` places it)
    p._add_sizes(sizes)
    p._ocr_regions(rgb, model, lambda _m: None, unit_box=unit)
    for r in model:
        if r.status == "untranslated" and r.source_text:
            r.status = "translated"
            r.translated_text = min(texts.items(), key=lambda kv: abs(kv[0][0] - r.width) + abs(kv[0][1] - r.height))[1]
    out = rgb.copy()
    place = plates.place_plate
    PLATES.clear()

    def placed(image, region, *a, **k):
        got = place(image, region, *a, **k)
        dx, dy = (unit[0] - region.beside[0][0], unit[1] - region.beside[0][1]) if region.beside is not None else (0, 0)
        x0, y0, x1, y1 = region.bbox
        if got is not None:
            px0, py0, px1, py1 = got.box
            got = dataclasses.replace(got, box=(px0 + dx, py0 + dy, px1 + dx, py1 + dy))
        PLATES.append(((x0 + dx, y0 + dy, x1 + dx, y1 + dy), got))
        return got

    plates.place_plate = placed
    try:
        p._render(out, model)
    finally:
        plates.place_plate = place
    return model, out


def nearest(regions, size):
    return min(regions, key=lambda r: abs(r.width - size[0]) + abs(r.height - size[1]))


def meets(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def plate_of(r):
    return next(got for box, got in PLATES if box == r.bbox)


def same(a: np.ndarray, b: np.ndarray, level: int = 0) -> np.ndarray:
    return np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2) <= level


# ------------------------------------------------------------------ drawing
def picture(seed: int = 3) -> np.ndarray:
    """The frame: the viewer's black round a page of a dark picture (near-black to deep blue, a violet haze) with
    saturated figures (discs of orange, magenta, teal)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rgb = np.zeros((H, W, 3), np.float32)
    x0, y0, x1, y1 = PAGE
    u, v = (xx - x0) / (x1 - x0), (yy - y0) / (y1 - y0)
    rgb[..., 0] = 8 + 30 * u * v
    rgb[..., 1] = 8 + 14 * v
    rgb[..., 2] = 14 + 60 * v * (1 - 0.5 * u)
    for cx, cy, rad, col in ((760, 480, 90, (240, 140, 40)), (1180, 230, 60, (220, 40, 170)),
                             (900, 980, 70, (40, 200, 190)), (1250, 960, 50, (240, 200, 40))):
        m = ((xx - cx) ** 2 + (yy - cy) ** 2) < rad * rad
        rgb[m] = 0.3 * rgb[m] + 0.7 * np.array(col, np.float32)
    haze = rng.normal(0, 1.0, (H // 16 + 1, W // 16 + 1)).astype(np.float32)  # (a nebula's texture: no flat ground)
    haze = np.asarray(Image.fromarray(haze).resize((W, H), Image.BICUBIC), np.float32)[:H, :W]
    rgb += 14.0 * haze[..., None] * np.array([0.8, 0.5, 1.0], np.float32)
    rgb += rng.normal(0, 2.0, rgb.shape)
    out = np.clip(rgb, 0, 255).astype(np.uint8)
    inside = np.zeros((H, W), bool)
    inside[y0:y1, x0:x1] = True
    out[~inside] = (12, 12, 12)
    return out


def strokes(box, rows: int, glyph: int, seed: int) -> Image.Image:
    """Invented glyph-like strokes filling *box* in *rows* lines across, each glyph *glyph* px (a mask)."""
    rng = np.random.default_rng(seed)
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    x0, y0, x1, y1 = box
    line_h = (y1 - y0) / rows
    width = max(2, glyph // 7)
    for k in range(rows):
        top = y0 + k * line_h + (line_h - glyph) / 2
        x = x0 + 4
        while x + glyph <= x1 - 4:
            a = rng.integers(0, 4)
            d.line([(x + glyph * 0.1, top + glyph * 0.3), (x + glyph * 0.9, top + glyph * 0.25)], fill=255, width=width)
            d.line([(x + glyph * 0.5, top + glyph * 0.05), (x + glyph * (0.3 + 0.1 * a), top + glyph * 0.95)],
                   fill=255, width=width)
            d.arc([x + glyph * 0.15, top + glyph * 0.4, x + glyph * 0.85, top + glyph * 0.95], 200, 340 + 10 * a,
                  fill=255, width=width)
            x += glyph * 1.1
    return m


def glowing(rgb: np.ndarray, mask: Image.Image, colour, glow, reach=9, strength=0.8) -> np.ndarray:
    """*mask*'s strokes in *colour* on *rgb* with a blurred *glow* round them."""
    halo = np.asarray(mask.filter(ImageFilter.MaxFilter(reach)).filter(ImageFilter.GaussianBlur(reach)),
                      np.float32)[..., None] / 255.0
    out = rgb.astype(np.float32) * (1 - strength * halo) + np.array(glow, np.float32) * strength * halo
    out[np.asarray(mask) > 0] = colour
    return np.clip(out, 0, 255).astype(np.uint8)


# the cover's four regions (as on the owner's page: boxes, readings, the size of their lettering)
LOGO = (700, 100, 1029, 341)  # 329 x 241: white lettering in an ornamental frame, read 0.65
GLYPHS = (1060, 360, 1297, 887)  # 237 x 527: three big saturated blue glyphs with a glow, read 0.92
CAPTION = (620, 600, 1037, 748)  # 417 x 148: three lines with a pale glow, read 0.75
CREDITS = (650, 790, 800, 1008)  # 150 x 218: small credits under the caption, read 0.91
COVER_READ = [((329, 241), "星海伝説", 0.65, 66), ((237, 527), "星海伝", 0.92, 150),
              ((417, 148), "遠い未来の物語", 0.75, 36), ((150, 218), "星の旅人たち", 0.91, 22)]
COVER_TEXT = {(329, 241): "Legend of the Star Sea", (237, 527): "Star Sea", (417, 148): "A story of the far future",
              (150, 218): "Art and story"}


def cover() -> tuple[np.ndarray, dict]:
    rgb = picture()
    marks = {}
    # the logo: an ornamental frame of white lines, its lettering white strokes in it
    frame = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(frame)
    x0, y0, x1, y1 = LOGO
    for a, b in (((x0 + 40, y0 + 6), (x1 - 40, y0 + 6)), ((x0 + 40, y1 - 6), (x1 - 40, y1 - 6)),
                 ((x0 + 6, y0 + 40), (x0 + 6, y1 - 40)), ((x1 - 6, y0 + 40), (x1 - 6, y1 - 40))):
        d.line([a, b], fill=255, width=5)  # (an open frame: its corners are ornaments apart)
    for cx, cy in ((x0 + 6, y0 + 6), (x1 - 6, y0 + 6), (x0 + 6, y1 - 6), (x1 - 6, y1 - 6)):
        d.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], outline=255, width=4)
    logo = strokes((x0 + 30, y0 + 40, x1 - 30, y1 - 40), 2, 66, 1)
    both = Image.fromarray(np.maximum(np.asarray(frame), np.asarray(logo)))
    rgb = glowing(rgb, both, (250, 250, 245), (120, 120, 160), reach=5, strength=0.5)
    marks["logo"] = np.asarray(logo) > 0
    # the column: three big glyphs, saturated blue, with a pale glow
    col = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(col)
    gx0, gy0, gx1, gy1 = GLYPHS
    for k in range(3):
        top = gy0 + 20 + k * 168
        cx = (gx0 + gx1) // 2
        d.rectangle([cx - 70, top + 10, cx + 70, top + 34], fill=255)
        d.rectangle([cx - 12, top, cx + 12, top + 150], fill=255)
        d.ellipse([cx - 64, top + 50, cx + 58, top + 146], outline=255, width=22)
    rgb = glowing(rgb, col, (40, 90, 235), (170, 205, 255), reach=11, strength=0.85)
    marks["glyphs"] = np.asarray(col) > 0
    # the caption: three lines, pale, with a pale glow
    cap = strokes((CAPTION[0] + 8, CAPTION[1] + 6, CAPTION[2] - 8, CAPTION[3] - 6), 3, 36, 2)
    rgb = glowing(rgb, cap, (235, 235, 250), (150, 160, 210), reach=5, strength=0.6)
    marks["caption"] = np.asarray(cap) > 0
    # the credits: small white strokes
    cred = strokes((CREDITS[0] + 6, CREDITS[1] + 6, CREDITS[2] - 6, CREDITS[3] - 6), 7, 22, 3)
    rgb = glowing(rgb, cred, (245, 245, 245), (60, 60, 90), reach=3, strength=0.3)
    marks["credits"] = np.asarray(cred) > 0
    return rgb, marks


def cover_run(**settings):
    rgb, marks = cover()
    dets = [(*map(float, b), 0.9, "text") for b in (LOGO, GLYPHS, CAPTION, CREDITS)]
    p = pipeline(COVER_READ, dets, **settings)
    model, out = run(p, rgb, COVER_TEXT)
    return p, rgb, marks, model, out


def column(box, glyph: int, seed: int) -> Image.Image:
    """Invented glyphs of *glyph* px down a column in *box*, one under another (a mask)."""
    x0, y0, x1, y1 = box
    cx = (x0 + x1) // 2
    out = np.zeros((H, W), np.uint8)
    top = y0 + 4
    k = 0
    while top + glyph <= y1 - 4:
        square = (cx - glyph // 2 - 5, int(top), cx + glyph // 2 + 5, int(top) + glyph)
        out = np.maximum(out, np.asarray(strokes(square, 1, glyph, seed + k)))
        top += 1.1 * glyph
        k += 1
    return Image.fromarray(out)


def size_of(box) -> tuple[int, int]:
    return box[2] - box[0], box[3] - box[1]


def only_in_plates(out: np.ndarray, rgb: np.ndarray, regions) -> bool:
    """Whether *out* differs from *rgb* nowhere but in the plates placed for *regions*."""
    inside = np.zeros(rgb.shape[:2], bool)
    for r in regions:
        if r.plate:
            x0, y0, x1, y1 = plate_of(r).box
            inside[max(0, y0):y1, max(0, x0):x1] = True
    return not (~same(out, rgb) & ~inside).any()


def apart(regions) -> None:
    """Each plate of *regions* over no other region's box and no other plate, within the page."""
    for r in regions:
        if not r.plate:
            continue
        got = plate_of(r).box
        assert PAGE[0] <= got[0] and PAGE[1] <= got[1] and got[2] <= PAGE[2] and got[3] <= PAGE[3]
        for o in regions:
            if o is not r:
                assert not meets(got, o.bbox), (r.bbox, o.bbox)
                assert not (o.plate and meets(got, plate_of(o).box)), (r.bbox, o.bbox)


def norm(r) -> int:
    """The size a plate's lettering is set at on a page in colour: `PLATE_SIZE` of the larger of the book's usual size
    so far (17 px, `run`) and `PLATE_BODY` px at the page's scale."""
    return int(round(plates.PLATE_SIZE * max(17.0, pl.PLATE_BODY * r.scale)))


# ------------------------------------------------------------------ (a) the cover
def test_the_cover_is_a_page_in_colour_though_the_ring_round_its_display_lettering_is_dark(monkeypatch):
    """Why the rule by the ring round the lettering (`artwork.on_colour_picture`, `Pipeline._display_kept`) kept none
    of the owner's cover: round the logo and the column the ring is the picture's dark ground, no colour, while the
    page's measure over the whole page unit (`artwork.colour_page`) finds it in colour."""
    monkeypatch.setattr(pl, "COLOUR_KEPT", False)
    _p, rgb, _marks, model, _out = cover_run()
    assert artwork.colour_share(rgb, PAGE) >= artwork.COLOUR_PAGE and artwork.colour_page(rgb, PAGE)
    logo, glyphs = nearest(model, size_of(LOGO)), nearest(model, size_of(GLYPHS))
    assert not artwork.on_colour_picture(rgb, logo) and not artwork.on_colour_picture(rgb, glyphs)
    assert all(r.beside is None and not r.kept for r in model)


def test_with_the_rule_off_the_cover_s_lettering_is_painted_over_or_left_under_its_translation(monkeypatch):
    """The owner's cover as it was (`COLOUR_KEPT` off: lettering on a page in colour went to the erase): the logo, the
    caption and the credits painted over flat (the inpainting's stand-in fills a hole flat, as a large hole came out on
    the owner's page), the glyphs' column, its glow taken for paper, left nearly whole under its translation."""
    monkeypatch.setattr(pl, "COLOUR_KEPT", False)
    _p, rgb, marks, model, out = cover_run()
    assert not any(r.kept or r.plate for r in model)
    left = {k: (same(out, rgb, 8) & m).sum() / m.sum() for k, m in marks.items()}
    assert left["logo"] < 0.05 and left["caption"] < 0.05 and left["credits"] < 0.05 and left["glyphs"] > 0.8


def test_the_cover_s_lettering_stays_as_drawn_and_each_translation_goes_on_a_plate_beside_it():
    """All four regions kept as drawn (sure or unsure, large or small), nothing of the page changed but the plates; the
    logo's plate under it, the caption's over it (the ground between them is the logo's), the column's at its foot on
    its left (on its right, the page's edge), the credits' on their right; none over another region or plate, all at
    the norm: 3/4 of 24 px at the page's scale (the book's 17 px so far is less)."""
    _p, rgb, marks, model, out = cover_run()
    assert [(r.kept, r.plate, r.status) for r in model] == [("colour", "colour", "translated")] * 4
    for name, m in marks.items():
        assert (same(out, rgb) & m).sum() == m.sum(), name
    assert only_in_plates(out, rgb, model)
    apart(model)
    logo, glyphs, caption, credits = (nearest(model, size_of(b)) for b in (LOGO, GLYPHS, CAPTION, CREDITS))
    assert all(plate_of(r).past for r in model)
    assert plate_of(logo).box[1] >= logo.bbox[3]
    assert plate_of(caption).box[3] <= caption.bbox[1]
    got = plate_of(glyphs).box
    assert got[2] <= glyphs.bbox[0] and got[3] <= glyphs.bbox[3] and got[1] >= (glyphs.bbox[1] + glyphs.bbox[3]) / 2
    assert plate_of(credits).box[0] >= credits.bbox[2]
    assert {plate_of(r).size for r in model} == {norm(logo)} and norm(logo) == 14 > Settings().readable_font_size


def test_a_page_from_the_cache_keeps_the_same_lettering_as_drawn():
    """The cover shown again from the cache - stored by a version before this rule (nothing kept) or by this one -: its
    lettering on the art kept as drawn the same, each translation on a plate (`Pipeline._apply_cached`)."""
    p, rgb, _marks, model, _out = cover_run()
    unit = fp.PageUnit(PAGE, "f" * 16, 0)
    for kept in ("", "colour"):
        stored = [CachedBubble(box=unit.normalize(r.bbox), text=r.translated_text, kept=kept) for r in model]
        live = [r for r in p._detect(rgb) if r.from_model]
        again = [q for q in p._apply_cached(unit, CachedPage("f" * 16, 1.0, stored), live, rgb)
                 if q.status == "translated"]
        assert len(again) == 4 and all(q.kept == "colour" and q.beside is not None for q in again)
        assert CachedBubble.from_json(stored[0].to_json()).kept == kept


# ------------------------------------------------------------------ (b) a contents page
# four entries 10 to 20 px apart (347 x 91, 314 x 84, 291 x 79 and 371 x 51, as on the owner's page), saturated blue
# with a pale glow, set from the page's left margin; the reader is handed each model box a little grown
ENTRIES = ((640, 300, 987, 391), (640, 405, 954, 489), (640, 507, 931, 586), (640, 598, 1011, 649))
ENTRY_READ = [((361, 105), "第一話星の海", 0.72, 64), ((326, 96), "第二話遠い国", 0.71, 58),
              ((303, 91), "第三話旅の終", 0.78, 54), ((379, 59), "第四話帰還の日に", 0.74, 30)]
ENTRY_TEXT = {(361, 105): "Chapter 1: The star sea", (326, 96): "Chapter 2: A far country",
              (303, 91): "Chapter 3: The journey's end", (379, 59): "Chapter 4: Home again"}
WALL = (1080, 280, 1300, 680)  # a column of lettering right of the list (no ground beside the entries)


def contents(wall: bool = False):
    rgb = picture(5)
    marks = []
    for k, (box, (_size, _text, _score, glyph)) in enumerate(zip(ENTRIES, ENTRY_READ)):
        m = strokes((box[0] + 4, box[1] + 4, box[2] - 4, box[3] - 4), 1, glyph, 10 + k)
        rgb = glowing(rgb, m, (40, 90, 235), (170, 205, 255), reach=7, strength=0.8)
        marks.append(np.asarray(m) > 0)
    read, text, boxes = list(ENTRY_READ), dict(ENTRY_TEXT), list(ENTRIES)
    if wall:
        rgb = glowing(rgb, column(WALL, 64, 30), (250, 230, 120), (90, 60, 20), reach=5, strength=0.5)
        read.append(((236, 416), "星の海の果てまで", 0.9, 64))
        text[(236, 416)] = "To the end of the star sea"
        boxes.append(WALL)
    p = pipeline(read, [(*map(float, b), 0.9, "text") for b in boxes])
    model, out = run(p, rgb, text)
    entries = [nearest(model, size) for size, *_ in ENTRY_READ]
    return rgb, marks, model, entries, out


def test_tight_list_entries_each_keep_their_own_plate_none_over_another():
    """Each entry kept as drawn, its translation on one line at the norm: the first's over it, the last's under it,
    the two between on their right on their own lines (the ground beside an entry's line is its own, however wide the
    entries over and under it: `render.plate.ground_box`); none over another entry or plate."""
    rgb, marks, model, entries, out = contents()
    assert [r.kept for r in entries] == ["colour"] * 4
    assert all((same(out, rgb) & m).sum() == m.sum() for m in marks) and only_in_plates(out, rgb, model)
    apart(model)
    first, second, third, last = (plate_of(r) for r in entries)
    assert first.box[3] <= entries[0].bbox[1] and last.box[1] >= entries[3].bbox[3]
    for got, r in ((second, entries[1]), (third, entries[2])):
        assert got.box[0] >= r.bbox[2] and r.bbox[1] <= got.box[1] and got.box[3] <= r.bbox[3]
    assert all(len(g.lines) == 1 and g.size == norm(entries[0]) for g in (first, second, third, last))


def test_with_no_ground_beside_them_the_plates_sit_on_their_own_last_line():
    """A column of lettering right of the list and the page's margin left of it: the entries between the first and
    the last have no free ground of their own at any size down to the readable one, and their plates go on their own
    box at its foot (over the lower part of their own lettering, never another's); the first's and the last's as
    before."""
    rgb, _marks, model, entries, out = contents(wall=True)
    assert all(r.kept == "colour" for r in model)
    apart(model)
    for r in entries[1:3]:
        got = plate_of(r)
        assert not got.past and got.box[3] == r.bbox[3] and r.bbox[0] <= got.box[0] and got.box[2] <= r.bbox[2]
    assert plate_of(entries[0]).past and plate_of(entries[3]).past


# ------------------------------------------------------------------ (c) a title page
TITLE = (1150, 87, 1300, 1018)  # 150 x 931: a column of huge glyphs in a gradient, the page's height, read unsure
BAND = (700, 200, 779, 630)  # 79 x 430: a column of dark glyphs on a yellow band (shaded, not flat), read 0.94
LABEL = (660, 880, 800, 920)  # 140 x 40: a small label in white on a flat red badge
TITLE_READ = [(size_of(TITLE), "星海の果て", 0.67, 130), (size_of(BAND), "第一話の始まり", 0.94, 60),
              (size_of(LABEL), "第一話", 0.9, 24)]
TITLE_TEXT = {size_of(TITLE): "Beyond the Star Sea", size_of(BAND): "Where episode one begins",
              size_of(LABEL): "Episode 1"}


def title_page():
    rgb = picture(9).astype(np.float32)
    # the band: yellow, shaded down its length, with a grain
    rng = np.random.default_rng(4)
    bx0, by0, bx1, by1 = 680, 150, 800, 700
    shade = np.linspace(0, 1, by1 - by0, dtype=np.float32)[:, None, None]
    band = (1 - shade) * np.array([255, 222, 70], np.float32) + shade * np.array([235, 165, 25], np.float32)
    rgb[by0:by1, bx0:bx1] = band + rng.normal(0, 7, (by1 - by0, bx1 - bx0, 3))
    # the badge: flat red
    rgb[850:950, 620:840] = (200, 30, 40)
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    marks = {}
    title = column(TITLE, 130, 40)
    m = np.asarray(title) > 0
    rgb = glowing(rgb, title, (0, 0, 0), (250, 240, 200), reach=9, strength=0.7)
    ramp = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    grad = ((1 - ramp) * np.array([250, 200, 40], np.float32) + ramp * np.array([230, 40, 30], np.float32))
    rgb[m] = np.broadcast_to(grad[:, None, :], (H, W, 3))[m].astype(np.uint8)
    marks["title"] = m
    band_glyphs = column(BAND, 60, 50)
    rgb[np.asarray(band_glyphs) > 0] = (25, 20, 60)
    marks["band"] = np.asarray(band_glyphs) > 0
    label = strokes(LABEL, 1, 24, 60)
    rgb[np.asarray(label) > 0] = (250, 250, 250)
    marks["label"] = np.asarray(label) > 0
    p = pipeline(TITLE_READ, [(*map(float, b), 0.9, "text") for b in (TITLE, BAND, LABEL)])
    model, out = run(p, rgb, TITLE_TEXT)
    return rgb, marks, [nearest(model, size) for size, *_ in TITLE_READ], out


def test_a_title_page_s_tall_title_and_column_stay_as_drawn_and_a_label_on_a_flat_badge_is_erased():
    """The tall title (read unsure) and the column on the yellow band kept as drawn, their plates beside them (the
    band's never a flat bar); the label on the flat badge erased to the badge's red and lettered in its place."""
    rgb, marks, (title, band, label), out = title_page()
    assert (title.kept, band.kept, label.kept) == ("colour", "colour", "")
    for name in ("title", "band"):
        assert (same(out, rgb) & marks[name]).sum() == marks[name].sum(), name
    got = plate_of(title).box
    assert got[2] <= title.bbox[0] and got[1] < (title.bbox[1] + title.bbox[3]) / 2  # (on its left, from its top)
    got = plate_of(band).box
    assert got[0] >= band.bbox[2]
    apart([title, band, label])
    strip = np.zeros(rgb.shape[:2], bool)
    strip[150:700, 680:800] = True
    for r in (title, band):
        x0, y0, x1, y1 = plate_of(r).box
        strip[y0:y1, x0:x1] = False
    assert same(out, rgb)[strip].all()  # (the band as drawn round its plate)
    assert label.plate == "" and label.fitted != plates.PLATE_FRAME and label.status == "translated"
    assert (same(out, rgb, 8) & marks["label"]).sum() < 0.5 * marks["label"].sum()
    badge = np.zeros(rgb.shape[:2], bool)
    badge[850:950, 620:840] = True
    badge[label.y0:label.y1, label.x0:label.x1] = False
    assert same(out, rgb)[badge].all()


# ------------------------------------------------------------------ (d) a page in colour with paper bubbles
BUBBLES = ((680, 140, 940, 420), (1000, 480, 1260, 760))
BUBBLE_TEXT_BOXES = ((775, 185, 845, 375), (1095, 525, 1165, 715))
SOUND = (650, 780, 900, 900)  # a sound word on the art: three big orange glyphs with a dark edge


def bubble_page(rule: bool, monkeypatch):
    monkeypatch.setattr(pl, "COLOUR_KEPT", rule)
    rgb = Image.fromarray(picture(7))
    d = ImageDraw.Draw(rgb)
    for box in BUBBLES:
        d.ellipse(box, fill=(255, 255, 255), outline=(0, 0, 0), width=4)
    rgb = np.asarray(rgb).copy()
    marks = []
    for k, box in enumerate(BUBBLE_TEXT_BOXES):
        m = np.asarray(column(box, 30, 70 + k)) > 0
        rgb[m] = (10, 10, 10)
        marks.append(m)
    sound = strokes(SOUND, 1, 80, 80)
    rgb = glowing(rgb, sound, (250, 140, 20), (40, 20, 10), reach=5, strength=0.9)
    read = [(size_of(b), "こんにちは", 0.95, 30) for b in BUBBLE_TEXT_BOXES]
    read += [(size_of(b), "こんにちは", 0.95, 30) for b in BUBBLES] + [(size_of(SOUND), "ドドド", 0.9, 80)]
    dets = [(*map(float, b), 0.95, "bubble") for b in BUBBLES]
    dets += [(*map(float, b), 0.9, "text") for b in (*BUBBLE_TEXT_BOXES, SOUND)]
    p = pipeline(read, dets)
    model, out = run(p, rgb, {**{size_of(b): "Hello" for b in (*BUBBLE_TEXT_BOXES, *BUBBLES)},
                              size_of(SOUND): "Boom"})
    return rgb, marks, model, out


def test_a_colour_page_s_paper_bubbles_are_lettered_as_before_and_its_sound_word_kept(monkeypatch):
    """The two white bubbles closed by their outlines erased and lettered in them as before the rule, pixel for
    pixel; the sound word on the art kept as drawn, its translation on a plate."""
    _rgb, _marks, _model, before = bubble_page(False, monkeypatch)
    rgb, marks, model, out = bubble_page(True, monkeypatch)  # (after: `PLATES` holds its plates)
    bubbles = [r for r in model if r.kind in ("bubble", "dark-bubble")]
    assert len(bubbles) == 2 and all(not r.kept and not r.plate and r.status == "translated" for r in bubbles)
    for r, m in zip(sorted(bubbles, key=lambda r: r.x0), marks):
        x0, y0, x1, y1 = r.bbox
        assert np.array_equal(out[y0:y1, x0:x1], before[y0:y1, x0:x1])
        assert (same(out, rgb, 8) & m).sum() < 0.5 * m.sum()  # (its strokes erased, the translation in their place)
    (sound,) = [r for r in model if r.kind not in ("bubble", "dark-bubble")]
    assert sound.kept == "colour" and sound.plate == "colour" and plate_of(sound).past
    apart(model)


# ------------------------------------------------------------------ (e) black and white
def grey_page(tint=(1.0, 1.0, 1.0)) -> np.ndarray:
    """A black-and-white page in the frame: white paper, a dotted tone, grey figures, a bubble and lettering on the
    tone; its paper and all scaled by *tint* (a cream scan)."""
    rng = np.random.default_rng(11)
    page = np.full((H, W), 246.0, np.float32) + rng.normal(0, 2.0, (H, W))
    yy, xx = np.mgrid[0:H, 0:W]
    dots = ((xx % 6 < 3) & (yy % 6 < 3)) & (xx > 900) & (xx < 1250) & (yy > 500) & (yy < 900)
    page[dots] = 120
    for cx, cy, rad in ((760, 480, 90), (1180, 230, 60)):
        page[((xx - cx) ** 2 + (yy - cy) ** 2) < rad * rad] = 90
    img = Image.fromarray(np.clip(page, 0, 255).astype(np.uint8)).convert("RGB")
    d = ImageDraw.Draw(img)
    d.ellipse((680, 600, 880, 860), fill=(255, 255, 255), outline=(0, 0, 0), width=4)
    rgb = np.asarray(img).copy()
    rgb[np.asarray(column((750, 640, 810, 820), 30, 90)) > 0] = (10, 10, 10)
    on_tone = strokes((950, 560, 1200, 640), 1, 50, 91)
    rgb = glowing(rgb, on_tone, (0, 0, 0), (255, 255, 255), reach=5, strength=1.0)
    rgb = np.clip(rgb.astype(np.float32) * np.array(tint, np.float32), 0, 255).astype(np.uint8)
    inside = np.zeros((H, W), bool)
    x0, y0, x1, y1 = PAGE
    inside[y0:y1, x0:x1] = True
    rgb[~inside] = (12, 12, 12)
    return rgb


GREY_READ = [((60, 180), "こんにちは", 0.95, 30), ((200, 260), "こんにちは", 0.95, 30), ((250, 80), "ドカーン", 0.9, 50)]
GREY_DETS = [(680.0, 600.0, 880.0, 860.0, 0.95, "bubble"), (745.0, 635.0, 815.0, 825.0, 0.9, "text"),
             (950.0, 560.0, 1200.0, 640.0, 0.9, "text")]


def grey_run(rgb, rule: bool, monkeypatch):
    monkeypatch.setattr(pl, "COLOUR_KEPT", rule)
    model, out = run(pipeline(GREY_READ, GREY_DETS), rgb, {(60, 180): "Hello", (200, 260): "Hello", (250, 80): "Boom"})
    return model, out


@pytest.mark.parametrize("tint", [(1.0, 1.0, 1.0), (1.0, 0.95, 0.84)], ids=["grey", "cream"])
def test_a_black_and_white_page_is_lettered_byte_for_byte_as_before(tint, monkeypatch):
    """A black-and-white page, grey or on cream paper: no page in colour, no region given ground beside it, the page
    lettered byte for byte as with the rule off."""
    rgb = grey_page(tint)
    assert artwork.colour_share(rgb, PAGE) < artwork.COLOUR_PAGE
    model, out = grey_run(rgb, True, monkeypatch)
    assert model and all(r.beside is None and not r.kept for r in model)
    assert any(r.status == "translated" for r in model)
    _model, before = grey_run(rgb, False, monkeypatch)
    assert np.array_equal(out, before)


def test_a_cream_tint_is_taken_out_before_the_page_s_colour_is_measured():
    """Every pixel of the cream page's paper has a channel `COLOUR_SPREAD` from another: counted as they are, the page
    would be in colour; with the paper's tint taken out (`artwork.TINT_PAPER`) it is not."""
    rgb = grey_page((1.0, 0.95, 0.84))
    x0, y0, x1, y1 = PAGE
    rows = np.linspace(y0, y1 - 1, artwork.COLOUR_GRID).astype(int)
    cols = np.linspace(x0, x1 - 1, artwork.COLOUR_GRID).astype(int)
    grid = rgb[rows][:, cols]
    spread = grid.max(axis=2).astype(int) - grid.min(axis=2)
    assert (spread >= artwork.COLOUR_SPREAD).mean() >= artwork.COLOUR_PAGE
    assert artwork.colour_share(rgb, PAGE) < artwork.COLOUR_PAGE


# ------------------------------------------------------------------ an erase on the art that failed or was refused
def test_an_erase_that_took_the_glow_alone_is_judged_failed_on_a_page_in_colour(monkeypatch):
    """The column's saturated blue strokes (grey about 90: neither dark nor light ink by `plates.ink_of`) left whole
    by an inpainting that took their glow: judged erased by their grey alone, failed on a page in colour (their colour
    off the ground's, `PLATE_COLOUR_INK`); an erase that took the strokes is not failed either way."""
    monkeypatch.setattr(pl, "COLOUR_KEPT", False)
    p, rgb, marks, model, _out = cover_run()
    glyphs = nearest(model, size_of(GLYPHS))
    window = p._erase_reach(rgb, glyphs)
    wx0, wy0, wx1, wy1 = window
    before = rgb[wy0:wy1, wx0:wx1].copy()
    ground = picture()
    x0, y0, x1, y1 = glyphs.bbox
    glow_gone = rgb.copy()
    glow_gone[y0:y1, x0:x1] = ground[y0:y1, x0:x1]
    taken = glow_gone.copy()
    glow_gone[marks["glyphs"]] = (40, 90, 235)
    glyphs.beside = None
    assert not p._erase_failed(before, glow_gone, glyphs, window) and not p._erase_failed(before, taken, glyphs, window)
    glyphs.beside = (PAGE, ())
    assert p._erase_failed(before, glow_gone, glyphs, window) and not p._erase_failed(before, taken, glyphs, window)


def test_an_erase_the_page_s_budget_refused_puts_the_drawing_back_and_sets_a_plate(monkeypatch):
    """LaMa refused by the page's budget (OpenCV's fill in its place smears the drawing): lettering set on the page is
    put back as it was and its translation goes on a plate - no smear, no flat fill."""
    monkeypatch.setattr(pl, "COLOUR_KEPT", False)
    monkeypatch.setattr(FlatFill, "refuse", "budget")
    _p, rgb, marks, model, out = cover_run()
    logo = nearest(model, size_of(LOGO))
    assert logo.refused and logo.plate == "failed" and not logo.kept
    assert (same(out, rgb) & marks["logo"]).sum() == marks["logo"].sum()
