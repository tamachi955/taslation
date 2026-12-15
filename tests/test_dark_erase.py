"""Light lettering on a dark ground that the drawing crosses (`artwork.DARK_CROSSED`, `erase.ground_beside`) and the
record of the automatic erase's way (`render.route`): a narrow column of white glyphs with a thin black outline and a
white ring, set on black with a band of the drawing crossing under it, its character boxes tight - its ring round the
box passed for flat and the band kept its ground from being plain, so the paper fill alone took it and painted the
column a grey of the anti-aliasing over the band. Drawn here with lines (no font): two columns of made-up characters
in a box 64 x 190 px at the sample set's scale, the band crossing it under the lettering."""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from taslation.pipeline import Pipeline
from taslation.regions import TextRegion
from taslation.render import artwork, erase, route
from taslation.render.artwork import FILLED, LATER, ArtEraser

UP = 4  # the drawing's oversampling: the page is drawn this much larger and taken down as a scan is
BOX = (120, 110, 184, 300)  # the region's box at scale 1 (64 x 190)
LEVELS = (0, 4, 8, 12, 16, 20)  # the black grounds' grey levels
GAP = 4  # px between two characters and between the two columns at scale 1 (set tight, as the owner's page has them)
BAND = 12  # px: the band's width at scale 1 (its share of the ring round the box under a tenth: the ring passes for flat)
SEEN = 6  # a pixel the erase changed and that is this far from the ground or more shows


def _character(canvas: np.ndarray, x: float, y: float, size: float, seed: int, width: int) -> None:
    """A made-up character in a cell *size* wide at (*x*, *y*) (oversampled px): three or four strokes across, two or
    three down and now and then a sweep, as close together as a dense character's (their rings run into one another,
    the thin outlines between them all that is dark)."""
    rng = np.random.default_rng(seed)

    def stroke(p: tuple[float, float], q: tuple[float, float]) -> None:
        cv2.line(canvas, (int(round(p[0])), int(round(p[1]))), (int(round(q[0])), int(round(q[1]))), 255, width)

    rows, cols = int(rng.integers(3, 5)), int(rng.integers(2, 4))
    for k in range(rows):
        at = y + size * (0.1 + 0.8 * k / (rows - 1))
        stroke((x + size * rng.uniform(0.05, 0.3), at), (x + size * rng.uniform(0.7, 0.95), at))
    for k in range(cols):
        at = x + size * (0.15 + 0.7 * k / (cols - 1))
        stroke((at, y + size * rng.uniform(0.05, 0.3)), (at, y + size * rng.uniform(0.7, 0.95)))
    if rng.random() < 0.5:
        stroke((x + size * 0.9, y + size * 0.1), (x + size * 0.1, y + size * 0.9))


def _band(img: np.ndarray, p0: tuple[float, float], p1: tuple[float, float], width: float) -> None:
    """A band of the drawing from *p0* to *p1* (oversampled px): grey, hatched across, its two edges white."""
    p0a, p1a = np.array(p0, float), np.array(p1, float)
    d = p1a - p0a
    length = float(np.hypot(*d))
    n = np.array([-d[1], d[0]]) / length
    poly = [p0a + n * width / 2, p1a + n * width / 2, p1a - n * width / 2, p0a - n * width / 2]
    cv2.fillPoly(img, [np.round(np.array(poly)).astype(np.int32)], (150, 150, 150), cv2.LINE_AA)
    step = width / 2
    for t in np.arange(0.0, length, step):
        c = p0a + d / length * t
        a, b = c + n * width / 2, c - n * width / 2 + d / length * width / 5
        cv2.line(img, tuple(np.round(a).astype(int)), tuple(np.round(b).astype(int)), (70, 70, 70),
                 max(1, int(width / 14)), cv2.LINE_AA)
    for side in (1, -1):
        a, b = p0a + side * n * width * 0.42, p1a + side * n * width * 0.42
        cv2.line(img, tuple(np.round(a).astype(int)), tuple(np.round(b).astype(int)), (245, 245, 245),
                 max(1, int(width / 6)), cv2.LINE_AA)


def dark_page(level: int = 0, scale: float = 1.0, band: bool = True, blur: float = 0.0, light: bool = False,
              outer: int = 3) -> tuple[np.ndarray, TextRegion, np.ndarray]:
    """A page (420 x 300 at *scale* 1) of *level* black, two columns of six characters in `BOX`: white strokes 2 px
    wide, a 1 px black outline, an *outer* px white ring (at *scale* 1), boxes tight round the ringed characters, the band
    crossing the box under them (*band*). *light*: dark lettering on white paper with no ring, the band crossing it as
    well (`text`). *blur*: the frame blurred at that sigma (px at *scale* 1), as a soft frame comes. The page, the
    tier-3 model region over the box and the band's pixels (bool, the page's size)."""
    s = scale
    h, w = int(round(420 * s)), int(round(300 * s))
    ground = 255 if light else level
    img = np.full((h * UP, w * UP, 3), ground, np.uint8)
    box = tuple(int(round(v * s)) for v in BOX)
    if band:
        _band(img, ((box[0] - 40 * s) * UP, (box[1] - 30 * s) * UP), ((box[2] + 30 * s) * UP, (box[1] + 150 * s) * UP),
              BAND * s * UP)
    band_px = cv2.resize((np.abs(img.astype(np.int16) - ground).max(axis=2) > 0).astype(np.uint8), (w, h),
                         interpolation=cv2.INTER_AREA) > 0
    glyph, gap = 22 * s, GAP * s
    strokes = np.zeros((h * UP, w * UP), np.uint8)
    cells = []
    for col in range(2):
        x = box[2] - 5 * s - glyph - col * (glyph + gap)
        y = box[1] + 6 * s
        for k in range(6):
            one = np.zeros_like(strokes)
            _character(one, x * UP, y * UP, glyph * UP, 11 * col + k, max(1, int(round(2 * s * UP))))
            strokes |= one
            cells.append(one)
            y += glyph + gap

    def grown(mask: np.ndarray, px: float) -> np.ndarray:
        r = int(round(px * s * UP))
        return cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0

    if light:
        img[strokes > 0] = 0
        reach = 0.0
    else:
        img[grown(strokes, 1 + outer)] = 255  # the white ring ...
        img[grown(strokes, 1)] = level  # ... the thin black outline ...
        img[strokes > 0] = 255  # ... and the white strokes
        reach = 1.0 + outer
    boxes = []
    for one in cells:
        ys, xs = np.nonzero(grown(one, reach) if reach else one > 0)
        boxes.append((int(xs.min()) // UP, int(ys.min()) // UP, -(-(int(xs.max()) + 1) // UP),
                      -(-(int(ys.max()) + 1) // UP)))
    page = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    if blur:
        page = cv2.GaussianBlur(page, (0, 0), blur * s)
    inset = int(round(4 * s))
    r = TextRegion(x0=box[0], y0=box[1], x1=box[2], y1=box[3],
                   mask=np.full((box[3] - box[1], box[2] - box[0]), 255, np.uint8),
                   text_box=(box[0] + inset, box[1] + inset, box[2] - inset, box[3] - inset),
                   kind="text" if light else "text-dark", from_model=True, tier=3, scale=s)
    r.char_boxes = boxes
    return page, r, band_px


class Stand:
    """The inpainting model's stand-in: OpenCV's fill of the hole (the band drawn on through it), counted."""

    device = "cpu"

    def __init__(self) -> None:
        self.runs = 0

    def run(self, image: np.ndarray, mask: np.ndarray, between=None) -> np.ndarray:
        self.runs += 1
        return cv2.inpaint(np.ascontiguousarray(image[..., :3]), mask.astype(np.uint8) * 255, 3, cv2.INPAINT_TELEA)


def eraser(tmp_path, model: Stand | None = None) -> ArtEraser:
    e = ArtEraser(tmp_path, "auto", Pipeline._paper_erase)
    e._model = model if model is not None else Stand()
    e._checked = True
    return e


def shown(before: np.ndarray, after: np.ndarray, region: TextRegion, level: int) -> int:
    """The pixels of *region*'s box the erase changed to something `SEEN` or more from the *level* ground."""
    sl = np.s_[region.y0:region.y1, region.x0:region.x1]
    g0 = cv2.cvtColor(before, cv2.COLOR_RGB2GRAY)[sl].astype(np.int16)
    g1 = cv2.cvtColor(after, cv2.COLOR_RGB2GRAY)[sl].astype(np.int16)
    return int(((g1 != g0) & (np.abs(g1 - level) >= SEEN)).sum())


def light_share(page: np.ndarray, region: TextRegion) -> float:
    gray = cv2.cvtColor(page, cv2.COLOR_RGB2GRAY)
    inside = np.zeros(gray.shape, bool)
    for x0, y0, x1, y1 in region.char_boxes:
        inside[y0:y1, x0:x1] = True
    inside[:, :region.x0] = inside[:, region.x1:] = False
    return float((gray[inside] > 60).mean())


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_the_drawn_case_is_the_owner_s_tight_mostly_light_column(tmp_path, monkeypatch, scale):
    page, r, band = dark_page(0, scale)
    assert 0.7 <= light_share(page, r) <= 0.9  # (the owner's page: 70 % of the light lettering's area light)
    spread = artwork.ring_spread(page, r)
    assert spread is not None and spread < artwork.FLAT_GROUND and not artwork.on_art(page, r)  # the ring: flat
    hole = artwork.art_mask(page, artwork.as_judged(r))
    assert hole is not None and not artwork.plain_ground(page, hole, scale=scale)  # the band: no plain ground
    assert band[r.y0:r.y1, r.x0:r.x1].any() and artwork.dark_crossed(page, r)
    # the erase of before: the paper fill alone, its colour a grey of the anti-aliasing, painted over the lettering
    old, bg, runs, _q = _both_ways(monkeypatch, tmp_path, page, r, False)
    assert runs == 0 and bg[0] >= 25 and shown(page, old, r, 0) > 1000


@pytest.mark.parametrize("scale", [1.0, 1.5])
@pytest.mark.parametrize("level", LEVELS)
def test_light_lettering_the_drawing_crosses_on_a_dark_ground_is_drawn_again(tmp_path, level, scale):
    page, r, _band_px = dark_page(level, scale)
    model = Stand()
    e = eraser(tmp_path, model)
    e.erase(page, r, "fill", 225, 140, True)
    assert model.runs == 1 and isinstance(r.inpainted, tuple) and not r.refused and not r.toned
    way = r.erase_route
    assert way.way == "redrawn" and route.way_of(r) == "redrawn"
    assert way.ring is not None and way.ring < artwork.FLAT_GROUND
    assert way.lettering and way.band is not None and way.band >= artwork.GROUND_FIT


@pytest.mark.parametrize("scale", [1.0, 1.5])
@pytest.mark.parametrize("level", LEVELS)
def test_with_no_model_the_paper_fill_takes_the_ground_beside_the_lettering(level, scale):
    """No inpainting (none installed, or the erase quick): the paper fill paints the ground's own black, never a grey
    of the anti-aliasing. The band's part inside the lettering's hole is painted that black too (the lettering's
    white ring joins the band's white edge: no cheap way to keep it)."""
    page, r, band = dark_page(level, scale)
    before = page.copy()
    route.begin(r)
    bg = Pipeline._paper_erase(page, r, "fill", 225, 140, True)
    assert abs(int(np.mean(bg)) - level) < SEEN and r.erase_route.beside == tuple(int(c) for c in bg)
    assert shown(before, page, r, level) == 0
    sl = np.s_[r.y0:r.y1, r.x0:r.x1]
    changed = (page != before).any(axis=2)[sl]
    assert (changed & band[sl]).any()  # (the band's part under the lettering: the ground's colour)


@pytest.mark.parametrize("scale", [1.0, 1.5])
@pytest.mark.parametrize("level", [0, 8, 20])
def test_where_the_page_s_budget_refuses_the_model_the_paper_fill_takes_it_unseen(tmp_path, monkeypatch, level, scale):
    page, r, _band_px = dark_page(level, scale)
    before = page.copy()
    model = Stand()
    e = eraser(tmp_path, model)
    monkeypatch.setattr(ArtEraser, "_refused", lambda self, part, hole: "pixels")
    e.erase(page, r, "fill", 225, 140, True)
    assert model.runs == 0 and not r.refused and r.inpainted is None  # (no telea, no plate: as before it came here)
    assert r.erase_route.way == "fill" and route.way_of(r) == "colour"
    assert shown(before, page, r, level) == 0


def test_a_page_shown_first_owes_the_model_s_fill_and_shows_the_ground_s_colour(tmp_path):
    page, r, _band_px = dark_page(0)
    before = page.copy()
    model = Stand()
    e = eraser(tmp_path, model)
    e.later = True
    e.erase(page, r, "fill", 225, 140, True)
    assert model.runs == 0 and r.erase_route.way == "later" and shown(before, page, r, 0) == 0


@pytest.mark.parametrize("blur", [2.0, 3.0])
@pytest.mark.parametrize("level", [0, 4, 12, 20])
def test_a_blurred_frame_is_filled_with_its_ground_beside_the_lettering(tmp_path, level, blur):
    """A soft frame (the viewer's page not sharp yet): the lettering is no lettering for the inpainting (`art_mask`
    finds none), and the paper fill paints the ground beside it."""
    page, r, _band_px = dark_page(level, blur=blur)
    before = page.copy()
    model = Stand()
    eraser(tmp_path, model).erase(page, r, "fill", 225, 140, True)
    assert model.runs == 0 and r.erase_route.way == "fill" and r.erase_route.lettering == 0
    assert r.erase_route.beside is not None and abs(r.erase_route.beside[0] - level) < SEEN
    assert shown(before, page, r, level) == 0


def _both_ways(monkeypatch, tmp_path, page, r, on: bool):
    monkeypatch.setattr(artwork, "DARK_CROSSED", on)
    monkeypatch.setattr(erase, "DARK_BESIDE", on)
    out, q, model = page.copy(), _copy(r), Stand()
    bg = eraser(tmp_path, model).erase(out, q, "fill", 225, 140, q.dark)
    return out, bg, model.runs, q


def _copy(r: TextRegion) -> TextRegion:
    import copy

    return copy.deepcopy(r)


@pytest.mark.parametrize("scale", [1.0, 1.5])
@pytest.mark.parametrize("level", [0, 12, 20])
def test_with_no_band_the_ground_fill_takes_it_as_before(tmp_path, monkeypatch, level, scale):
    """The owner's neighbouring regions (no band): the ground fitted round the lettering paints it, then the paper
    fill - byte for byte as before."""
    page, r, _band_px = dark_page(level, scale, band=False)
    old, old_bg, old_runs, _q = _both_ways(monkeypatch, tmp_path, page, r, False)
    new, new_bg, new_runs, q = _both_ways(monkeypatch, tmp_path, page, r, True)
    assert np.array_equal(old, new) and old_bg == new_bg and old_runs == new_runs == 0
    assert q.erase_route.way == "ground" and route.way_of(q) == "colour" and shown(page, new, r, level) == 0


@pytest.mark.parametrize("band", [True, False])
@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_dark_lettering_on_white_paper_is_erased_as_before(tmp_path, monkeypatch, band, scale):
    page, r, _band_px = dark_page(scale=scale, band=band, light=True)
    old, old_bg, old_runs, _q = _both_ways(monkeypatch, tmp_path, page, r, False)
    new, new_bg, new_runs, q = _both_ways(monkeypatch, tmp_path, page, r, True)
    assert np.array_equal(old, new) and old_bg == new_bg and old_runs == new_runs
    assert q.erase_route.beside is None  # (no ground beside measured on white paper)


def test_the_ground_beside_is_none_on_a_tone_or_with_too_little_of_it():
    rng = np.random.default_rng(3)
    tone = np.dstack([rng.integers(0, 60, (190, 64), dtype=np.uint8)] * 3)
    assert erase.ground_beside(tone) is None
    full = np.full((40, 40, 3), 255, np.uint8)
    full[18:22, 18:22] = 0
    assert erase.ground_beside(full) is None  # (the black too small: no ground beside light lettering)
    black = np.zeros((60, 60, 3), np.uint8)
    cv2.line(black, (10, 30), (50, 30), (255, 255, 255), 3)
    assert erase.ground_beside(black) == (0, 0, 0)


def test_the_way_the_editor_and_the_report_say():
    r = TextRegion(x0=0, y0=0, x1=10, y1=10, mask=np.full((10, 10), 255, np.uint8), text_box=(0, 0, 10, 10),
                   kind="text-dark")
    assert route.way_of(r) == "" and route.line(r) == "not measured"
    way = route.begin(r)
    way.way, way.ring, way.lettering, way.band, way.colour, way.beside = "fill", 2.36, 2140, 41.25, (42, 42, 42), (0, 0, 0)
    assert route.way_of(r) == "colour"
    assert route.line(r) == "way fill; ring 2.4; lettering 2140 px; band 41.2; colour 42,42,42; ground beside 0,0,0"
    way.way = "ground"
    assert route.way_of(r) == "colour"
    way.way = "tone"
    assert route.way_of(r) == "pattern"
    r.inpainted = LATER
    assert route.way_of(r) == "pending"
    r.inpainted = FILLED
    assert route.way_of(r) == "redrawn"
    r.inpainted = ("key", None, None)
    assert route.way_of(r) == "redrawn"
    r.plate = "kept"
    assert route.way_of(r) == "plate"
    r.plate, r.inpainted, r.toned = "", None, True
    way.way = "fill"
    assert route.way_of(r) == "pattern"
    route.note(r, way="redrawn", colour=(1, 2, 3))
    assert way.way == "fill" and way.colour == (1, 2, 3)  # (the first way written stays)
    r.toned = False
    for kept, said in (("telea", "redrawn"), ("file", "file"), ("later", "colour"), ("fine", "pattern")):
        way.way = kept
        assert route.way_of(r) == said, kept


def test_the_erase_record_keeps_the_way():
    from taslation.pageimages import ErasedRegion

    r = TextRegion(x0=0, y0=0, x1=10, y1=10, mask=np.full((10, 10), 255, np.uint8), text_box=(0, 0, 10, 10),
                   kind="text-dark")
    way = route.Route(way="redrawn")
    record = ErasedRegion(b"k", (0, 0, 0), (0, 0, 10, 10), b"", b"", (0, 0), "", way)
    record.settle(r)
    assert r.erase_route is way and record == ErasedRegion(b"k", (0, 0, 0), (0, 0, 10, 10), b"", b"", (0, 0), "", None)


def test_a_page_from_the_cache_is_erased_anew_and_says_its_way(sample_page, settings):
    """The cache keeps text alone: a page from it is erased anew from the page as it is shown, and that erase writes
    the way the region editor's line and the region report say, as for the page read the first time."""
    from helpers import EN_TEXTS, FakeOcr

    from taslation.cache import BookCache, CacheStore
    from taslation.translate import DictTranslator

    cache = CacheStore(settings.cache_dir).open("Test Book", "fake")
    first = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS), cache=cache).process(sample_page)
    ways = [route.way_of(r) for r in first.translated]
    assert ways and all(w in route.SHOWN for w in ways)
    assert all(route.of(r) is not None for r in first.translated)
    again = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS),
                     cache=BookCache.load(cache.path)).process(sample_page)
    assert again.cache_hits == 1 and all(r.from_cache for r in again.translated)
    assert [route.way_of(r) for r in again.translated] == ways
    assert all(route.line(r) != "not measured" for r in again.translated)
