"""The layout model and the classical detectors together: boxes to regions, model first, the classical shape after the
reading, what stands in when the model or the erase it needs cannot run; on stand-ins, and on the real model where its
weights are installed."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from taslation.cache import CachedBubble
from taslation.config import LAYOUT_MODEL, ConfigError, Settings
from taslation.detect import layout
from taslation.detect.layout import (BUBBLE, TEXT, LayoutModel, Shaper, covered, model_regions, take_shape)
from taslation.ocr.charspot import CharspotReading
from taslation import pipeline
from taslation.pipeline import Pipeline, is_sound_effect
from taslation.regions import TextRegion
from taslation.render import artwork

WHITE = np.full((400, 400, 3), 255, np.uint8)


def box(x0, y0, x1, y1, kind=TEXT, score=0.9):
    return (float(x0), float(y0), float(x1), float(y1), score, kind)


def region(x0, y0, x1, y1, kind="text", text_box=None, **more):
    h, w = y1 - y0, x1 - x0
    return TextRegion(x0=x0, y0=y0, x1=x1, y1=y1, mask=np.full((h, w), 255, np.uint8), text_box=text_box or (x0, y0, x1, y1),
                      kind=kind, **more)


def test_a_text_in_a_bubble_is_that_bubbles_and_several_are_one_region():
    out = model_regions(WHITE, [box(100, 100, 300, 300, BUBBLE), box(150, 120, 190, 280), box(210, 120, 250, 280)])
    assert len(out) == 1
    r = out[0]
    assert (r.kind, r.bbox, r.text_box, r.from_model) == ("bubble", (100, 100, 300, 300), (150, 120, 250, 280), True)
    assert r.mask.shape == (200, 200) and (r.mask == 255).all()


def test_a_text_alone_is_padded_and_a_box_under_its_score_is_no_region():
    out = model_regions(WHITE, [box(100, 100, 150, 300), box(200, 100, 250, 300, score=0.69), box(300, 10, 390, 390, BUBBLE, 0.49)])
    assert [r.bbox for r in out] == [(96, 96, 154, 304)]
    assert out[0].text_box == (100, 100, 150, 300)


def test_a_box_that_repeats_a_surer_one_is_left_out():
    out = model_regions(WHITE, [box(100, 100, 150, 300, score=0.8), box(102, 102, 152, 302, score=0.95)])
    assert [r.text_box for r in out] == [(102, 102, 152, 302)]


def test_a_bubble_without_a_text_box_takes_its_ink():
    page = WHITE.copy()
    page[150:250, 180:220] = 0
    out = model_regions(page, [box(100, 100, 300, 300, BUBBLE)])
    assert out[0].text_box == (180, 150, 220, 250)


def test_a_ground_darker_than_its_lettering_makes_a_dark_kind():
    page = WHITE.copy()
    page[100:300, 100:300] = 20
    page[150:250, 195:205] = 240
    out = model_regions(page, [box(100, 100, 300, 300, BUBBLE, 0.9), box(140, 140, 260, 260)])
    assert out[0].kind == "dark-bubble"


def test_covered_asks_for_a_third_of_either_box():
    read = [region(100, 100, 200, 200)]
    assert covered(region(130, 130, 240, 240), read)
    assert not covered(region(180, 180, 260, 260), read)


def test_a_classical_region_about_the_same_gives_its_mask_and_kind():
    classical = region(100, 100, 200, 300, "text-on-page", glyph=22.0, pieces=9, letter_box=(110, 110, 190, 290))
    classical.mask[:50] = 0
    model = region(98, 98, 202, 302, from_model=True)
    model.text_box = classical.text_box
    model.after = Shaper().rebuilt(WHITE, model, [classical])
    assert model.after.tier == 0 and model.after.adopted is classical
    take_shape(model)
    assert (model.kind, model.glyph, model.pieces, model.letter_box) == ("text-on-page", 22.0, 9, (110, 110, 190, 290))
    assert model.mask.shape == (204, 104) and model.mask[10, 50] == 0 and model.mask[100, 50] == 255
    assert model.after is None


def test_lettering_on_a_drawing_keeps_its_plain_box():
    noise = np.random.default_rng(1).integers(0, 90, (400, 400, 3), dtype=np.uint8)
    model = region(100, 100, 200, 200, "text", from_model=True)
    shaped = Shaper().rebuilt(noise, model, [])
    assert shaped.tier == 3 and shaped.mask is model.mask


def test_lettering_on_a_white_area_takes_the_area_as_a_second_choice():
    page = np.full((400, 400, 3), 40, np.uint8)
    page[120:280, 120:280] = 255
    model = region(110, 110, 290, 290, "bubble", text_box=(150, 150, 250, 250), from_model=True)
    shaped = Shaper().rebuilt(page, model, [])
    assert shaped.tier in (1, 2) and shaped.mask[90, 90] == 255 and shaped.mask[2, 2] == 0


def _grey_bubble(closed: bool = True) -> np.ndarray:
    """An oval bubble of light grey paper (lighter than an outline, not as white as a white area's) outlined on a
    hatching, two columns of lettering in it; where *closed* is False its outline is open to the hatching."""
    page = np.full((900, 700, 3), 255, np.uint8)
    page[::5] = 60
    cv2.ellipse(page, (350, 450), (130, 190), 0, 0, 360, (0, 0, 0), 3)
    cv2.ellipse(page, (350, 450), (127, 187), 0, 0, 360, (220, 220, 220), -1)
    for x in (310, 370):
        for y in range(330, 570, 40):
            page[y:y + 26, x:x + 22] = 0
    if not closed:
        page[430:470, 216:226] = 220
    return page


@pytest.mark.parametrize("closed", [True, False])
def test_a_bubble_with_no_shape_of_its_own_takes_the_paper_closed_round_it_as_its_room(settings, closed):
    page = _grey_bubble(closed)
    boxes = [box(220, 260, 480, 640, BUBBLE), box(290, 300, 410, 600)]
    model = model_regions(page, boxes)[0]
    assert Shaper().rebuilt(page, model, []).tier == 3  # (no white area: the plain box is its mask)
    p = _models(settings, FakeLayout(boxes))
    p._detect_classical = lambda rgb: []
    shaped = p._detect(page)[0].after
    assert shaped.tier == 3 and shaped.mask.shape == (380, 260)
    if closed:  # within its outline, the lettering's place too, not its box's corners nor the hatching
        assert shaped.mask[0, 0] == 0 and shaped.mask[1, 130] == 0 and shaped.mask[190, 130] == 255
        assert shaped.mask[80, 100] == 255 and shaped.mask[190, 1] == 0
    else:  # paper open to the page: the plain box as before
        assert (shaped.mask == 255).all()


def test_a_bubble_set_in_its_room_takes_no_ones_size_down(settings, monkeypatch):
    settings.size_caps = "page"  # (the page's caps from what its regions fit at: with "original" nothing is measured)
    p = Pipeline(settings, ocr=None, translator=None)
    page = [region(10, 10, 230, 230, "bubble"), region(250, 10, 310, 70, "bubble")]
    plain = region(330, 10, 550, 230, "bubble", from_model=True, tier=3)
    roomed = region(330, 10, 550, 230, "bubble", from_model=True, tier=3)
    roomed.mask[:, :100] = roomed.mask[:, 120:] = 0  # its room: a column 20 px wide in its box
    texts = ["Hey!", "Hey!", "Always!?"]
    p.cap_sizes([*page, plain], texts)
    boxed = [r.size_cap for r in [*page, plain]]
    p.cap_sizes([*page, roomed], texts)
    assert [r.size_cap for r in [*page, roomed]] == boxed  # the page's caps as with its plain box, its own too
    monkeypatch.setattr(pipeline, "_in_its_box", lambda r: r)  # (its size in its room among theirs: theirs go down)
    p.cap_sizes([*page, roomed], texts)
    assert page[0].size_cap < boxed[0]


# ------------------------------------------------------------------ in the pipeline, on stand-ins
class FakeLayout:
    def __init__(self, boxes):
        self.found = boxes
        self.failed = False
        self.calls = 0

    def boxes(self, rgb, units):
        self.calls += 1
        return self.found


class FakeOcr:
    """Reads what `texts` says for a crop of a certain width, *default* for the others."""

    def __init__(self, default="そうだね"):
        self.default = default
        self.crops = 0

    def read_chars(self, image):
        self.crops += 1
        return CharspotReading(text=self.default, score=0.95)


def _models(settings, fake, eraser=True):
    settings.models_dir = settings.state_dir / "no models"
    settings.detect_model = settings.art_erase = "auto"
    p = Pipeline(settings, ocr=FakeOcr(), translator=None, cache=None)
    p.layout = fake
    if eraser:
        p.art_eraser = SimpleNamespace(ready=lambda: True, release=lambda: None,
                                       erase=lambda *a: artwork.erase_region(*a))
    return p


def _page():
    page = np.full((400, 600, 3), 255, np.uint8)
    page[100:110, 100:300] = 0
    return page


def test_the_models_regions_are_read_first_and_a_classical_one_that_repeats_them_leaves(settings):
    p = _models(settings, FakeLayout([box(50, 50, 150, 250)]))
    classical = region(60, 60, 150, 250, "text-on-page", glyph=20.0, pieces=4)
    other = region(300, 50, 400, 250, "text")
    p._detect_classical = lambda rgb: [classical, other]
    rgb = _page()
    found = p._detect(rgb)
    assert [r.from_model for r in found] == [True, False, False]
    order, regions = [], list(found)
    read = p._read_regions
    p._read_regions = lambda rgb, rs, *a, **k: (order.extend(rs), read(rgb, rs, *a, **k))
    p._ocr_regions(rgb, regions, lambda m: None)
    assert order == [found[0], other]
    assert classical not in regions and classical.status == "repeated"
    assert found[0].kind == "text-on-page" and found[0].glyph == 20.0  # the shape came after the reading


def test_the_page_says_its_reading_of_every_region(settings):
    p = _models(settings, FakeLayout([box(50, 50, 150, 250)]))
    p._detect_classical = lambda rgb: [region(60, 60, 150, 250, "text"), region(300, 50, 400, 250, "text")]
    said = []
    rgb = _page()
    p._ocr_regions(rgb, p._detect(rgb), lambda m: said.append((m.params["done"], m.params["total"])))
    assert said == [(1, 3), (3, 3)]


def test_without_the_model_the_reading_is_as_it_was(settings):
    p = _models(settings, None)
    rs = [region(60, 60, 150, 250, "text"), region(300, 50, 400, 250, "text")]
    p._ocr_regions(_page(), rs, lambda m: None)
    assert len(rs) == 2 and {r.status for r in rs} == {"untranslated"}


@pytest.mark.parametrize("kind", ["text", "text-dark", "bubble", "dark-bubble"])
def test_a_models_region_passes_the_sound_effect_check_whatever_its_kind(settings, kind):
    settings.translate_sfx = False
    p = _models(settings, None)
    assert is_sound_effect("ドカン")
    r = region(50, 50, 150, 250, kind, from_model=True)
    assert p._judge(r, "ドカン", 0.95, 0) == "sfx"
    settings.translate_sfx = True
    assert p._judge(r, "ドカン", 0.95, 0) == "untranslated"


def test_a_bubble_of_the_classical_detectors_still_keeps_its_sound_effect(settings):
    settings.translate_sfx = False
    assert _models(settings, None)._judge(region(50, 50, 150, 250, "bubble"), "ドカン", 0.95, 0) == "untranslated"


def test_a_cached_page_takes_the_shape_and_shows_one_region_per_bubble(settings):
    p = _models(settings, FakeLayout([]))
    unit = SimpleNamespace(index=0, box=(0, 0, 600, 400), normalize=lambda b: (b[0] / 600, b[1] / 400, b[2] / 600, b[3] / 400))
    classical = region(60, 60, 150, 250, "text-on-page", glyph=20.0)
    model = region(50, 50, 150, 250, from_model=True)
    model.after = Shaper().rebuilt(_page(), model, [classical])
    page = SimpleNamespace(bubbles=[CachedBubble(box=unit.normalize(model.bbox), text="Hello")])
    regions = p._apply_cached(unit, page, [model, classical], _page())
    assert regions == [model] and model.kind == "text-on-page" and model.after is None


def test_a_page_with_a_translation_missing_reads_only_what_it_lacks(settings):
    p = _models(settings, FakeLayout([]))
    known = region(50, 50, 150, 250, from_model=True, status="translated")
    again = region(60, 60, 150, 250)
    new = region(300, 50, 400, 250, from_model=True)
    again.status = new.status = "unmatched"
    regions = [known, again, new]
    p._translate_regions = lambda *a, **k: ""
    page = SimpleNamespace(bubbles=[], incomplete=False, fingerprint="f", aspect=1.0)
    p._complete_page(_page(), SimpleNamespace(box=(0, 0, 600, 400)), page, regions, lambda m: None)
    assert regions == [new, known]  # (in reading order once read: the right one first)


# ------------------------------------------------------------------ one bubble, one region (before any reader runs)
def _oval(r: TextRegion) -> TextRegion:
    """*r* with an oval mask inscribed in its box (a bubble's interior, its box's corners outside it)."""
    r.mask = np.zeros((r.height, r.width), np.uint8)
    cv2.ellipse(r.mask, (r.width // 2, r.height // 2), (r.width // 2, r.height // 2), 0, 0, 360, 255, -1)
    return r


def _counted(p, regions):
    """`_one_region_each` of *regions* on a page timed by the analysis log: what it gave, and the page line's counts."""
    from taslation import analysis

    page = analysis.begin(None, None)
    out = p._one_region_each(list(regions))
    line = analysis.end(page, None)
    return out, line["counts"]


def test_a_bubbles_model_region_and_classical_region_become_one_before_any_reader_runs(settings, tmp_path):
    from taslation import analysis

    analysis.start(tmp_path, "on")
    p = _models(settings, None)
    m = region(40, 60, 160, 280, "bubble", text_box=(60, 70, 150, 270), from_model=True)
    c = region(90, 110, 140, 230, "bubble", text_box=(100, 120, 130, 220))
    other = region(300, 50, 400, 250, "text")
    out, counts = _counted(p, [m, c, other])
    assert out == [m, other] and m.spare is c and c.spare is None
    assert counts["regions.nested"] == 1 and counts["regions.merged"] == 1 and counts["effect.one_region"] == 1
    adopted = region(300, 50, 400, 250, "bubble", from_model=True)  # (tier 0: the shape it took is the classical one's)
    adopted.after = Shaper().rebuilt(WHITE, adopted, [other])
    assert adopted.after.adopted is other
    out, counts = _counted(p, [adopted, other])
    assert out == [adopted] and adopted.spare is other and counts["regions.merged"] == 1


def test_two_bubbles_joined_at_a_neck_and_one_box_over_two_bubbles_stay_apart(settings, tmp_path):
    from taslation import analysis

    analysis.start(tmp_path, "on")
    p = _models(settings, None)
    both = region(50, 50, 250, 250, "bubble", text_box=(60, 60, 240, 240), from_model=True)  # (one box, two lobes)
    lobes = [region(50, 50, 150, 250, "bubble", text_box=(70, 70, 130, 230)),
             region(150, 50, 250, 250, "bubble", text_box=(170, 70, 230, 230))]
    out, counts = _counted(p, [both, *lobes])
    assert out == [both, *lobes] and both.spare is None
    assert counts["regions.nested"] == 2 and counts["regions.apart.several"] == 2 and "regions.merged" not in counts
    halves = [region(50, 50, 150, 250, "bubble", text_box=(70, 70, 130, 230), from_model=True),
              region(150, 50, 250, 250, "bubble", text_box=(170, 70, 230, 230), from_model=True)]
    whole = region(50, 50, 250, 250, "bubble", text_box=(60, 60, 240, 240))  # (a classical region over both)
    out, counts = _counted(p, [*halves, whole])
    assert out == [*halves, whole] and all(h.spare is None for h in halves)
    assert counts["regions.apart.several"] == 2


def test_an_aside_in_a_large_bubbles_box_outside_its_outline_stays_its_own(settings, tmp_path):
    from taslation import analysis

    analysis.start(tmp_path, "on")
    p = _models(settings, None)
    big = region(0, 0, 300, 300, "bubble", text_box=(15, 15, 285, 285), from_model=True)  # (its text box over both)
    big.after = _oval(region(0, 0, 300, 300, "bubble", from_model=True))  # (the shape it takes: the oval)
    aside = region(2, 2, 42, 42, "text", text_box=(5, 5, 40, 40))  # (in the box's corner, off the oval)
    out, counts = _counted(p, [big, aside])
    assert out == [big, aside] and big.spare is None and counts["regions.apart.outside"] == 1
    bubble = _oval(region(0, 0, 300, 300, "bubble", text_box=(15, 15, 285, 285)))  # (the classical one, an oval)
    small = region(2, 2, 42, 42, "text", text_box=(5, 5, 40, 40), from_model=True)
    out, counts = _counted(p, [small, bubble])
    assert out == [small, bubble] and small.spare is None and counts["regions.apart.outside"] == 1
    inside = region(120, 120, 180, 180, "text", text_box=(125, 125, 175, 175), from_model=True)  # (on the oval: one)
    out, _counts = _counted(p, [inside, bubble])
    assert out == [inside] and inside.spare is bubble


def test_lettering_beside_a_bubble_and_sound_words_on_the_art_stay_apart(settings, tmp_path):
    from taslation import analysis

    analysis.start(tmp_path, "on")
    p = _models(settings, None)
    bubble = region(100, 100, 300, 300, "bubble", text_box=(120, 120, 180, 280), from_model=True)
    beside = region(230, 120, 290, 280, "text", text_box=(235, 125, 285, 275))  # (in its box, not its lettering)
    next_to = region(290, 100, 350, 300, "text", text_box=(295, 110, 345, 290))  # (overlapping its box's edge)
    out, counts = _counted(p, [bubble, beside, next_to])
    assert out == [bubble, beside, next_to] and bubble.spare is None
    assert counts["regions.nested"] == 1 and counts["regions.apart.lettering"] == 1
    word = region(100, 100, 200, 200, "text", text_box=(110, 110, 190, 190), from_model=True)  # (on the drawing)
    block = region(105, 105, 195, 195, "text", text_box=(110, 110, 190, 190))
    out, counts = _counted(p, [word, block])
    assert out == [word, block] and word.spare is None and counts["regions.apart.kind"] == 1
    drawn = region(105, 105, 195, 195, "manual", text_box=(110, 110, 190, 190))  # (a reader's rectangle)
    model_bubble = region(100, 100, 200, 200, "bubble", text_box=(110, 110, 190, 190), from_model=True)
    out, counts = _counted(p, [model_bubble, drawn])
    assert out == [model_bubble, drawn] and "regions.nested" not in counts


def test_nested_regions_of_one_detector_alone_are_counted_and_left_as_they_are(settings, tmp_path):
    from taslation import analysis

    analysis.start(tmp_path, "on")
    p = _models(settings, None)
    regions = [region(0, 0, 100, 100, "bubble", from_model=True), region(10, 10, 90, 90, "text", from_model=True),
               region(200, 0, 300, 100, "bubble"), region(210, 10, 290, 90, "text")]
    out, counts = _counted(p, regions)
    assert out == regions and counts["regions.nested_mm"] == 1 and counts["regions.nested_cc"] == 1


class _InkOcr:
    """Reads "そうだね" where the crop is lettering (a fifth of it ink or more), nothing where it is paper."""

    def __init__(self):
        self.crops = 0

    def read_chars(self, image):
        self.crops += 1
        dark = float((np.asarray(image.convert("L")) < 128).mean())
        return CharspotReading(text="そうだね" if dark >= 0.2 else "", score=0.95)


def _ink_page():
    page = np.full((400, 600, 3), 255, np.uint8)
    page[120:220, 100:130] = 0  # (a column of lettering)
    return page


def _one_bubble(settings, model_text_box):
    """A pipeline reading with `_InkOcr`, and one bubble's two regions made one: the model's (its text box
    *model_text_box*) holding the classical one, whose text box is the lettering's."""
    p = _models(settings, None)
    p.ocr = _InkOcr()
    m = region(40, 60, 160, 280, "bubble", text_box=model_text_box, from_model=True)
    c = region(90, 110, 140, 230, "bubble", text_box=(100, 120, 130, 220), glyph=20.0)
    assert p._one_region_each([m, c]) == [m] and m.spare is c
    return p, m, c


def test_a_bubbles_model_region_read_as_no_text_takes_the_classical_regions_reading_in_its_turn(settings):
    p, m, c = _one_bubble(settings, (60, 70, 150, 270))  # (mostly paper: read as nothing)
    rgb = _ink_page()
    events = []
    fill = pipeline.PageFill(p, rgb, lambda kind, data: events.append((kind, data)))
    regions = [m]
    fill.announce(regions)
    left = p._ocr_regions(rgb, regions, lambda msg: None, fill)
    assert regions == [m] and left == []  # (one region for the bubble, nothing left out: the spare is it)
    assert (m.status, m.source_text, m.bbox, m.text_box) == ("untranslated", "そうだね", c.bbox, c.text_box)
    assert not m.from_model and m.spare is None and m.glyph == 20.0  # (the classical region's, its shape too)
    reads = [data for kind, data in events if kind == "read"]
    assert reads == [{"index": 0, "status": "untranslated", "box": c.bbox}]  # (told once, as it ends)


def test_a_bubbles_model_region_read_as_text_leaves_its_classical_region_unread(settings):
    p, m, c = _one_bubble(settings, (95, 115, 135, 225))  # (on the lettering)
    rgb = _ink_page()
    regions = [m]
    left = p._ocr_regions(rgb, regions, lambda msg: None)
    assert regions == [m] and m.status == "untranslated" and m.from_model
    assert left == [c] and (c.status, c.repeats) == ("repeated", m) and m.spare is None
    assert c.source_text == ""  # (never read)


def test_a_bubble_neither_region_reads_as_text_stays_one_region_left_as_drawn(settings):
    p, m, c = _one_bubble(settings, (60, 70, 150, 270))
    rgb = np.full((400, 600, 3), 255, np.uint8)  # (no lettering at all)
    regions = [m]
    left = p._ocr_regions(rgb, regions, lambda msg: None)
    assert regions == [m] and m.status == "ocr-empty" and m.from_model
    assert left == [c] and (c.status, c.repeats) == ("repeated", m)


def test_a_cached_page_matches_a_bubbles_two_regions_as_before_and_reads_one_where_neither_matches(settings):
    p = _models(settings, FakeLayout([]))
    unit = SimpleNamespace(index=0, box=(0, 0, 600, 400),
                           normalize=lambda b: (b[0] / 600, b[1] / 400, b[2] / 600, b[3] / 400))
    m = region(40, 60, 160, 280, "bubble", text_box=(60, 70, 150, 270), from_model=True)
    c = region(90, 110, 140, 230, "bubble", text_box=(100, 120, 130, 220))
    m.spare = c
    page = SimpleNamespace(bubbles=[CachedBubble(box=unit.normalize(c.bbox), text="Hello")])
    regions = p._apply_cached(unit, page, [m], _page())
    assert regions == [c] and c.status == "translated" and c.translated_text == "Hello"  # (the one stored)
    m.spare, m.status, c.status = c, "detected", "detected"
    regions = p._apply_cached(unit, SimpleNamespace(bubbles=[]), [m], _page())
    assert regions == [m] and m.status == "unmatched" and m.spare is c  # (one region to read, holding its spare)


def test_the_analysis_log_counts_a_region_left_as_drawn_within_a_lettered_one():
    from taslation import analysis

    lettered = region(40, 60, 160, 280, "bubble", status="translated")
    within = region(90, 110, 140, 230, "bubble", status="ocr-noise")
    apart = region(300, 50, 400, 250, "text", status="ocr-noise")
    facts = analysis.region_facts([lettered, within, apart])
    assert facts["drawn_on_text"] == 1 and facts["status"] == {"ocr-noise": 2, "translated": 1}


# ------------------------------------------------------------------ what stands in
def _install(folder: Path, *models):
    for model in models:
        for name in model.installed or [name for name, _sha in model.files]:
            path = folder / model.dirname / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")


@pytest.fixture
def installed(monkeypatch, settings):
    """The real `available`s (the suite's own stand them down), on a models folder of files that only exist, on a
    computer whose torch has a CUDA GPU (art_erase "auto", the default, runs LaMa only there)."""
    monkeypatch.setattr(layout, "available", TRUE_LAYOUT)
    monkeypatch.setattr(artwork, "available", TRUE_ARTWORK)
    monkeypatch.setattr(artwork, "_cuda", True)
    settings.models_dir = settings.state_dir / "models"
    settings.detect_model = settings.art_erase = "auto"  # (both defaults)
    return settings


TRUE_LAYOUT, TRUE_ARTWORK = layout.__dict__["available"], artwork.__dict__["available"]


def _built(settings):
    return Pipeline(settings, ocr=FakeOcr(), translator=None, cache=None)


def test_with_all_the_models_both_are_there_and_nothing_is_loaded(installed):
    from taslation.config import PAGE_MODELS

    _install(installed.models_dir, *PAGE_MODELS)
    p = _built(installed)
    assert p.layout is not None and p.art_eraser is not None
    assert p.layout._net is None and p.art_eraser._model is None


def test_the_models_made_for_other_settings_are_let_go_and_only_the_models_in_use_are_made(installed):
    from taslation.annotations import BookAnnotations
    from taslation.config import PAGE_MODELS

    _install(installed.models_dir, *PAGE_MODELS)
    book = BookAnnotations(installed.state_dir / "a.json", "a")
    book.settings = {"detect_model": "off"}
    p = _built(installed)
    layout, eraser = p.layout, p.art_eraser
    let_go = []
    layout.release, eraser.release = (lambda: let_go.append("layout")), (lambda: let_go.append("erase"))
    p.set_annotations(book)
    assert let_go == ["layout", "erase"]
    assert p.layout is None and p.art_eraser is not None and p.art_eraser is not eraser


def test_the_layout_model_never_comes_without_the_erase_by_default(installed):
    _install(installed.models_dir, LAYOUT_MODEL)  # no inpainting model at all
    p = _built(installed)
    assert p.art_eraser is None and p.layout is None


def test_without_a_gpu_auto_and_auto_use_neither_model(installed, monkeypatch):
    """The inpainting's "auto" is "off" where torch has no CUDA GPU, and the layout model's "auto" follows it; "lama"
    runs on the CPU and takes the layout model's "auto" with it."""
    from taslation.config import PAGE_MODELS

    _install(installed.models_dir, *PAGE_MODELS)
    monkeypatch.setattr(artwork, "_cuda", False)
    p = _built(installed)
    assert p.art_eraser is None and p.layout is None
    installed.art_erase = "lama"
    p = _built(installed)
    assert p.art_eraser is not None and p.layout is not None


def test_the_default_settings_use_both_models_on_a_gpu_machine_that_has_them(installed):
    from taslation.config import PAGE_MODELS

    _install(installed.models_dir, *PAGE_MODELS)
    defaults = Settings()
    assert (defaults.detect_model, defaults.art_erase) == ("auto", "auto")
    installed.detect_model, installed.art_erase = defaults.detect_model, defaults.art_erase
    p = _built(installed)
    assert p.art_eraser is not None and p.layout is not None


@pytest.mark.parametrize("left_out", ["both", "inpainting", "layout"])
def test_the_default_settings_detect_as_before_where_the_models_were_declined(installed, left_out):
    """No to the two page models at the installation (or one of them gone): the default settings build neither model
    or only the erase, and a page is detected by the classical detectors alone, as with "off"."""
    from taslation.config import LAMA_MODEL

    fitted = {"both": (), "inpainting": (LAYOUT_MODEL,), "layout": (LAMA_MODEL,)}[left_out]
    _install(installed.models_dir, *fitted)
    defaults = Settings()
    installed.detect_model, installed.art_erase = defaults.detect_model, defaults.art_erase
    p = _built(installed)
    assert p.layout is None
    assert (p.art_eraser is not None) == (left_out == "layout")
    classical = [region(60, 60, 150, 250)]
    p._detect_classical = lambda rgb: classical
    assert p._detect(_page()) == classical


def test_the_default_settings_detect_as_before_without_a_gpu(installed, monkeypatch):
    """A computer whose torch has no CUDA GPU, both page models installed: the default settings build neither, exactly
    as "off" for both."""
    from taslation.config import PAGE_MODELS

    _install(installed.models_dir, *PAGE_MODELS)
    monkeypatch.setattr(artwork, "_cuda", False)
    defaults = Settings()
    installed.detect_model, installed.art_erase = defaults.detect_model, defaults.art_erase
    p = _built(installed)
    assert p.layout is None and p.art_eraser is None
    installed.detect_model, installed.art_erase = "off", "off"
    off = _built(installed)
    assert off.layout is None and off.art_eraser is None


def test_the_layout_model_stays_out_where_transformers_is_missing(installed, monkeypatch):
    from taslation.config import PAGE_MODELS

    _install(installed.models_dir, *PAGE_MODELS)
    monkeypatch.setattr(layout.importlib.util, "find_spec", lambda name: None)  # no transformers
    installed.detect_model = "on"
    p = _built(installed)
    assert p.layout is None and p.art_eraser is not None


def test_on_asks_for_the_layout_model_whatever_the_erase(installed):
    _install(installed.models_dir, LAYOUT_MODEL)
    installed.detect_model = "on"
    assert _built(installed).layout is not None


def test_off_is_the_classical_detectors_alone(installed):
    from taslation.config import PAGE_MODELS

    _install(installed.models_dir, *PAGE_MODELS)
    installed.detect_model = "off"
    p = _built(installed)
    assert p.layout is None and p.art_eraser is not None


@pytest.mark.parametrize("mode", ["classic", "inpaint"])
def test_the_older_erases_stay_as_they_are_and_the_old_detection_with_them(installed, mode):
    from taslation.config import PAGE_MODELS

    _install(installed.models_dir, *PAGE_MODELS)
    installed.erase_mode = mode
    p = _built(installed)
    assert p.layout is None and p.art_eraser is None


def test_a_book_of_its_own_setting_gets_its_own_models(installed):
    from taslation.annotations import BookAnnotations
    from taslation.config import PAGE_MODELS

    _install(installed.models_dir, *PAGE_MODELS)
    p = _built(installed)
    book = BookAnnotations(installed.state_dir / "a.json", "a")
    book.settings = {"erase_mode": "classic"}
    p.set_annotations(book)
    assert p.layout is None and p.art_eraser is None


def test_a_model_that_fails_leaves_the_classical_detectors_at_work(settings):
    model = LayoutModel(settings.state_dir / "no such folder")
    assert model.boxes(_page(), [(0, 0, 600, 400)]) is None and model.failed
    assert model.boxes(_page(), [(0, 0, 600, 400)]) is None  # not tried again
    p = _models(settings, FakeLayout(None))
    classical = [region(60, 60, 150, 250)]
    p._detect_classical = lambda rgb: classical
    assert p._detect(_page()) == classical


def test_an_erase_that_failed_leaves_the_classical_detectors_at_work(settings):
    fake = FakeLayout([box(50, 50, 150, 250)])
    p = _models(settings, fake)
    p.art_eraser.ready = lambda: False
    p._detect_classical = lambda rgb: []
    assert p._detect(_page()) == [] and fake.calls == 0


def test_the_settings_say_what_they_take():
    Settings(detect_model="on", art_erase="lama").validate()
    with pytest.raises(ConfigError):
        Settings(art_erase="aot").validate()
    with pytest.raises(ConfigError):
        Settings(detect_model="maybe").validate()
    with pytest.raises(ConfigError):
        Settings(art_erase="maybe").validate()


def test_a_book_may_choose_them():
    from taslation.annotations import clean_book_settings

    assert clean_book_settings({"detect_model": "off", "art_erase": "off"}) == {"detect_model": "off", "art_erase": "off"}


def test_the_window_says_so_when_pages_go_the_old_way(installed):
    from taslation import health
    from taslation.config import PAGE_MODELS
    from taslation.messages import Message

    assert TRUE_MISSING(installed)
    _install(installed.models_dir, *PAGE_MODELS)
    assert not TRUE_MISSING(installed)
    from taslation.cli import installer

    assert installer() in Message("layout.classical")  # (install.cmd on Windows, install.sh elsewhere)
    installed.detect_model, installed.art_erase = "off", "off"
    (installed.models_dir / LAYOUT_MODEL.dirname / "config.json").unlink()
    assert not TRUE_MISSING(installed)
    assert health.__name__


from taslation.health import page_models_missing as TRUE_MISSING  # noqa: E402 - before the suite's fixture stands it down


def test_only_local_files_are_read_and_no_code_runs(monkeypatch, tmp_path):
    """What the loader asks of transformers."""
    asked = {}

    class Fake:
        def eval(self):
            return self

        def to(self, device):
            return self

        def __call__(self, pixel_values):
            import torch

            return SimpleNamespace(logits=torch.full((1, 4, 3), -9.0), pred_boxes=torch.zeros((1, 4, 4)))

    def from_pretrained(path, **options):
        asked.update(options, path=path)
        return Fake()

    import transformers

    fake = SimpleNamespace(RTDetrV2ForObjectDetection=SimpleNamespace(from_pretrained=from_pretrained), utils=transformers.utils)
    monkeypatch.setitem(sys.modules, "transformers", fake)
    model = LayoutModel(tmp_path)
    assert model.detect(np.zeros((64, 64, 3), np.uint8)) == []
    assert asked == {"path": str(tmp_path / LAYOUT_MODEL.dirname), "local_files_only": True, "use_safetensors": True,
                     "trust_remote_code": False, "use_kernels": False}
    model.release()
    assert model._net is None
    model.release()


class _Net:
    """A stand-in for the loaded model: no box at all."""

    def eval(self):
        return self

    def to(self, device):
        return self

    def __call__(self, pixel_values):
        import torch

        return SimpleNamespace(logits=torch.full((1, 4, 3), -9.0), pred_boxes=torch.zeros((1, 4, 4)))


def _transformers(monkeypatch, from_pretrained):
    import transformers

    fake = SimpleNamespace(RTDetrV2ForObjectDetection=SimpleNamespace(from_pretrained=from_pretrained),
                           utils=transformers.utils)
    monkeypatch.setitem(sys.modules, "transformers", fake)


def test_a_transformers_that_turns_hub_kernels_on_by_default_still_loads_the_model(monkeypatch, tmp_path):
    """transformers 5.25 and later turn hub kernels on unless the load says otherwise, and without the ``kernels``
    package the load raised (``set_use_kernels``' ValueError): the classical detectors went on alone for the session.
    The load says otherwise."""
    loads = []

    def from_pretrained(path, **options):
        use_kernels = options.pop("use_kernels", None)
        if use_kernels is None:  # (5.25 on: on by default, the environment allowing)
            use_kernels = os.environ.get("USE_HUB_KERNELS", "YES").lower() in ("true", "1", "y", "yes", "on")
        loads.append(use_kernels)
        if use_kernels:
            raise ValueError("Kernels are not available. Please install a compatible version")
        return _Net()

    _transformers(monkeypatch, from_pretrained)
    monkeypatch.delenv("USE_HUB_KERNELS", raising=False)  # (the load alone, as where the offline guard is not in)
    model = LayoutModel(tmp_path)
    assert model.boxes(np.zeros((64, 64, 3), np.uint8), [(0, 0, 64, 64)]) == []
    assert not model.failed and loads == [False]


def test_a_transformers_that_does_not_know_the_keyword_loads_the_model_without_it(monkeypatch, tmp_path):
    """An unknown keyword goes on to the model's own ``__init__``, which raises a TypeError naming it: asked again
    without it. Any other TypeError is the load's failure, as before."""
    asked = []

    def from_pretrained(path, **options):
        asked.append(sorted(options))
        if "use_kernels" in options:
            raise TypeError("RTDetrV2ForObjectDetection.__init__() got an unexpected keyword argument 'use_kernels'")
        return _Net()

    _transformers(monkeypatch, from_pretrained)
    model = LayoutModel(tmp_path)
    assert model.boxes(np.zeros((64, 64, 3), np.uint8), [(0, 0, 64, 64)]) == [] and not model.failed
    assert asked == [sorted(layout.LOAD_OPTIONS), sorted(set(layout.LOAD_OPTIONS) - {"use_kernels"})]

    def broken(path, **options):
        raise TypeError("something else")

    _transformers(monkeypatch, broken)
    model = LayoutModel(tmp_path)
    assert model.boxes(np.zeros((64, 64, 3), np.uint8), [(0, 0, 64, 64)]) is None and model.failed


# ------------------------------------------------------------------ the pass made shorter
def _norms(net):
    return [m for m in net.modules() if type(m).__name__.endswith("BatchNorm2d")]


def _own_statistics(net, seed=1):
    """The batch norms of *net* given statistics and scales of their own (a fresh model's are the identity's)."""
    import torch

    g = torch.Generator().manual_seed(seed)
    with torch.no_grad():
        for m in _norms(net):
            n = m.running_mean.numel()
            m.running_mean.copy_(torch.randn(n, generator=g) * 0.5)
            m.running_var.copy_(torch.rand(n, generator=g) * 2 + 0.05)
            m.weight.copy_(torch.randn(n, generator=g) * 0.5 + 1)
            m.bias.copy_(torch.randn(n, generator=g) * 0.2)


def test_every_batch_norm_of_the_models_kind_folds_into_its_convolution_and_the_model_computes_as_before():
    """transformers' own RT-DETR v2 (the layout model's classes, small and with random weights): every batch norm, the
    backbone's frozen ones and the encoder's and input projections' in eval, follows its convolution and is folded into
    it; what the model computes of a page before it picks its queries (the encoder's last feature map, every anchor's
    class scores) is the same within a hair. (Past that a random model's near ties may pick other queries.)"""
    import copy

    torch = pytest.importorskip("torch")
    transformers = pytest.importorskip("transformers")
    backbone = transformers.RTDetrResNetConfig(embedding_size=16, hidden_sizes=[16, 32, 64, 128], depths=[1, 1, 1, 1],
                                               layer_type="basic", out_features=["stage2", "stage3", "stage4"])
    config = transformers.RTDetrV2Config(backbone_config=backbone, encoder_in_channels=[32, 64, 128],
                                         encoder_hidden_dim=32, d_model=32, decoder_in_channels=[32, 32, 32],
                                         encoder_ffn_dim=64, decoder_ffn_dim=64, encoder_attention_heads=2,
                                         decoder_attention_heads=2, decoder_layers=2, num_queries=16, num_denoising=0,
                                         num_labels=3)
    torch.manual_seed(0)
    net = transformers.RTDetrV2ForObjectDetection(config).eval()
    _own_statistics(net)
    before = copy.deepcopy(net)
    norms = len(_norms(net))
    assert {type(m).__name__ for m in _norms(net)} == {"BatchNorm2d", "RTDetrV2FrozenBatchNorm2d"}
    assert layout.fold_norms(net) == norms > 0 and not _norms(net)
    assert layout.fold_norms(net) == 0  # (folded once)
    x = torch.rand(2, 3, 128, 128, generator=torch.Generator().manual_seed(2))
    with torch.inference_mode():
        a, b = before.model(pixel_values=x), net.model(pixel_values=x)
    for name in ("encoder_last_hidden_state", "enc_outputs_class"):
        u, v = getattr(a, name), getattr(b, name)
        if isinstance(u, (list, tuple)):  # (the encoder's maps, the last the smallest)
            u, v = u[-1], v[-1]
        assert u is not None and u.shape == v.shape, name
        assert float((u - v).abs().max()) <= 1e-5 * (1 + float(u.abs().max())), name


def test_what_the_fold_does_not_know_is_left_as_it_is():
    """A pair `fold_norms` knows folds (a frozen norm with its own epsilon too); a norm before its convolution, one
    after something else, one after a convolution of another type, one in training, a norm that is no per-channel
    scale and shift - each stays, and the model computes as before."""
    import copy

    torch = pytest.importorskip("torch")
    from torch import nn

    class RTDetrV2ConvNormLayer(nn.Module):  # (the name transformers gives its conv-norm layer)
        def __init__(self, cin, cout):
            super().__init__()
            self.conv = nn.Conv2d(cin, cout, 3, padding=1, bias=False)
            self.norm, self.activation = nn.BatchNorm2d(cout), nn.ReLU()

        def forward(self, x):
            return self.activation(self.norm(self.conv(x)))

    class OwnFrozenBatchNorm2d(nn.Module):  # a frozen norm that keeps an epsilon of its own
        eps = 1e-3

        def __init__(self, n):
            super().__init__()
            for name, value in (("weight", 1.0), ("bias", 0.0), ("running_mean", 0.0), ("running_var", 1.0)):
                self.register_buffer(name, torch.full((n,), value))

        def forward(self, x):
            scale = (self.weight * (self.running_var + self.eps).rsqrt()).reshape(1, -1, 1, 1)
            return x * scale + (self.bias - self.running_mean * scale.flatten()).reshape(1, -1, 1, 1)

    class OddFrozenBatchNorm2d(OwnFrozenBatchNorm2d):  # its buffers, but no scale and shift
        def forward(self, x):
            return super().forward(x) ** 2

    class NormFirst(nn.Module):  # the names of a pair, the other way round
        def __init__(self, n):
            super().__init__()
            self.conv, self.norm = nn.Conv2d(n, n, 1), nn.BatchNorm2d(n)

        def forward(self, x):
            return self.conv(self.norm(x))

    class OtherConv(nn.Conv2d):
        pass

    training = nn.BatchNorm2d(8)
    net = nn.Sequential(RTDetrV2ConvNormLayer(3, 8),
                        nn.Sequential(nn.Conv2d(8, 8, 3, padding=1), OwnFrozenBatchNorm2d(8)),
                        nn.Sequential(nn.Conv2d(8, 8, 1), OddFrozenBatchNorm2d(8)),
                        NormFirst(8),
                        nn.Sequential(nn.ReLU(), nn.BatchNorm2d(8)),
                        nn.Sequential(OtherConv(8, 8, 1), nn.BatchNorm2d(8)),
                        nn.Sequential(nn.Conv2d(8, 8, 1), training)).eval()
    training.train()
    _own_statistics(net)
    before = copy.deepcopy(net)
    assert layout.fold_norms(net) == 2
    assert [type(m).__name__ for m in _norms(net)] == ["OddFrozenBatchNorm2d", "BatchNorm2d", "BatchNorm2d",
                                                       "BatchNorm2d", "BatchNorm2d"]
    assert isinstance(net[0].norm, nn.Identity) and isinstance(net[1][1], nn.Identity) and net[6][1] is training
    x = torch.rand(2, 3, 24, 20, generator=torch.Generator().manual_seed(3))
    with torch.no_grad():
        u, v = before(x), net(x)
    assert float((u - v).abs().max()) <= 1e-5 * (1 + float(u.abs().max()))


def test_the_page_reaches_the_model_as_the_division_on_the_processor_gave_it_bit_for_bit(tmp_path):
    """The page unit is uploaded as bytes and turned into k / 255 on the model's device by a table: the very values
    and the very layout of before (numpy's float32 division, then (h, w, 3) seen as (1, 3, h, w)), all 256 bytes."""
    torch = pytest.importorskip("torch")
    assert np.array_equal(layout.UNIT, np.arange(256, dtype=np.uint8).astype(np.float32) / 255.0)
    rgb = np.random.default_rng(5).integers(0, 256, (300, 410, 3), dtype=np.uint8)
    rgb[0, :256, 0] = np.arange(256)
    model = LayoutModel(tmp_path)
    model._device = "cpu"
    for unit in (rgb, rgb[10:290, 7:400]):  # (a page unit is a view of the page)
        got = model._pixels(unit)
        x = cv2.resize(unit, (layout.SIZE, layout.SIZE), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
        before = torch.from_numpy(x.transpose(2, 0, 1))[None]
        assert got.dtype == before.dtype and got.shape == before.shape == (1, 3, layout.SIZE, layout.SIZE)
        assert got.stride() == before.stride() and torch.equal(got, before)
    model._drop()
    assert model._units is None


def test_the_pass_runs_in_inference_mode_and_the_load_folds_but_on_an_experimental_gpu(monkeypatch, tmp_path):
    torch = pytest.importorskip("torch")
    from torch import nn

    from taslation import torchdev

    seen = []

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.proj = nn.Sequential(nn.Conv2d(3, 4, 1), nn.BatchNorm2d(4))

        def to(self, *a, **k):  # (no GPU here: stays where it is)
            return self

        def forward(self, pixel_values):
            seen.append(torch.is_inference_mode_enabled())
            return SimpleNamespace(logits=torch.full((1, 4, 3), -9.0), pred_boxes=torch.zeros((1, 4, 4)))

    _transformers(monkeypatch, lambda path, **options: Net())
    monkeypatch.setattr(torchdev, "cuda", lambda: False)  # (whatever this computer has)
    model = LayoutModel(tmp_path)
    assert model.detect(np.zeros((64, 64, 3), np.uint8)) == [] and seen == [True]
    assert model._device == "cpu" and model.folded == 1 and isinstance(model._net.proj[1], nn.Identity)
    monkeypatch.setattr(torchdev, "on_experimental", lambda device: device == "xpu")
    model._load("cuda")
    assert model.folded == 1
    model._load("xpu")
    assert model.folded == 0 and isinstance(model._net.proj[1], nn.BatchNorm2d)
    monkeypatch.setattr(layout, "FOLD_NORMS", False)
    model._load("cpu")
    assert model.folded == 0


# ------------------------------------------------------------------ the real model
REAL = Settings()
needs_weights = pytest.mark.skipif(bool(LAYOUT_MODEL.missing(REAL.models_dir)), reason="layout model not downloaded")


@needs_weights
def test_the_real_model_under_the_network_guard(tmp_path):
    """Importing what it needs and running it tries nothing online."""
    code = """
import sys
from taslation import netguard
netguard.install()
import numpy as np
from PIL import Image
from taslation.config import Settings
from taslation.detect.layout import LayoutModel, model_regions
rgb = np.asarray(Image.open(sys.argv[1]).convert("RGB"))
model = LayoutModel(Settings().models_dir)
found = model.boxes(rgb, [(0, 0, rgb.shape[1], rgb.shape[0])])
assert found is not None and not model.failed
regions = model_regions(rgb, found)
model.release()
assert not netguard._state.blocked, netguard._state.blocked
print(len(regions))
"""
    fixture = Path(__file__).parent / "fixtures" / "sample_page.png"
    r = subprocess.run([sys.executable, "-c", code, str(fixture)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert int(r.stdout.split()[-1]) > 0


@needs_weights
@pytest.mark.page_models
def test_the_whole_way_on_the_sample_page(sample_page):
    """The sample page's bubbles, model first: no bubble twice, each with a real mask. The settings are those the
    defaults ("auto" and "auto") come to where torch has a CUDA GPU, named, so that a computer without one (LaMa on the
    CPU) goes the same way; what the defaults come to on either computer is the tests' above."""
    s = Settings(detect_model="on", art_erase="lama")
    p = Pipeline(s, ocr=FakeOcr(), translator=None, cache=None)
    assert p.layout is not None
    rs = p.process(sample_page, translate=False, use_cache=False).regions
    p.layout.release()
    if p.art_eraser is not None:
        p.art_eraser.release()
    assert any(r.from_model for r in rs)
    assert all(r.after is None for r in rs if r.status == "untranslated")
    boxes = [r.text_box for r in rs if r.status == "untranslated"]
    assert not any(covered(region(*a), [region(*b)]) for i, a in enumerate(boxes) for b in boxes[:i])


@needs_weights
def test_the_real_model_folded_finds_the_boxes_it_found_before(monkeypatch, sample_page):
    """The real model on the processor, loaded with its batch norms as they are and folded (all of them): the sample
    page's boxes the same, their corners within a thousandth of a pixel and their scores within 1e-5."""
    rgb = np.asarray(sample_page)
    found = {}
    for fold in (False, True):
        monkeypatch.setattr(layout, "FOLD_NORMS", fold)
        model = LayoutModel(REAL.models_dir)
        with model._lock:
            model._load("cpu")
        norms = len(_norms(model._net))
        found[fold] = model.detect(rgb)
        assert (model.folded, norms) == ((97, 0) if fold else (0, 97))
        model.release()
    plain, folded = found[False], found[True]
    assert len(plain) == len(folded) > 0
    for a, b in zip(sorted(plain, key=lambda d: -d[4]), sorted(folded, key=lambda d: -d[4])):
        assert a[5] == b[5] and abs(a[4] - b[4]) <= 1e-5 and max(abs(a[k] - b[k]) for k in range(4)) <= 1e-3, (a, b)
