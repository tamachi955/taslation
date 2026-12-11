"""A region's lettering kept as the calls that draw it (`render.recorder`) on every path that letters a region -
across, stacked, slanted, a part set larger, with effects, letters moved alone, an overflowing fit cut at the region's
mask -, and the lettering layer the export makes of them (`render.layerdraw.lettering_layer`) drawn where the page has
the lettering."""

from __future__ import annotations

import cv2
import numpy as np
import pytest
from helpers import FakeOcr
from PIL import Image

from taslation import layers, svglayer
from taslation.annotations import RegionStyle
from taslation.pipeline import Pipeline, _moved_calls, manual_region
from taslation.render import layerdraw, recorder
from taslation.translate import DictTranslator

H, W = 500, 400
CONTENT = (0, 0, W, H)
FX = {"v": 1, "strokes": [{"colour": "#ff0000", "width": 0.1}]}


def _lettered(settings, style: RegionStyle, text: str, box=(100, 120, 300, 300), part=None, around=None):
    """*text* lettered in a region at *box* on a white page as *style* says: the page, the page with the lettering
    layer made from the calls drawn on white instead, and the layer. *around*: lettered on that part of the page
    (`Pipeline._set_around`, as an edit letters it)."""
    page = np.full((H, W, 3), 255, np.uint8)
    region = manual_region(page, box)
    region.style = style
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator({}, default=""))
    if around is not None:
        out = page.copy()
        p._set_around(out, region, text, (255, 255, 255), style, around)
        shown = out
    else:
        pil = Image.fromarray(page)
        kw = {} if part is None else {"part": part}
        p._set_text(pil, region, text, (255, 255, 255), style, **kw)
        shown = np.asarray(pil)
    calls, said, given = region.made_layers["lettering"]
    assert said == text and given is style
    kept = recorder.to_json(calls)
    drawn = layers.drawn_of({"for": layers.made_for(text, style), "content": list(CONTENT), **kept})
    item, _approx = layerdraw.lettering_layer(drawn)
    svglayer.check(item["svg"].encode("utf-8"))
    out = page.copy()
    assert layerdraw.draw_item(out, item, layerdraw.box_px(item["box"], CONTENT))
    return shown, out, item


def _overlap(a: np.ndarray, b: np.ndarray) -> float:
    """How much of either lettering's ink lies within 1.5 px of the other's, the smaller share: the layer follows
    the font's own advances, which the page's drawing rounds to whole pixels at its size (a line of 60 px at 18 px
    may end 2 or 3 px sooner on the page), and draws the strokes a little thinner where the page's hinting thickens
    them."""
    ink_a = a.min(axis=2) < 128
    ink_b = b.min(axis=2) < 128
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)).astype(np.uint8)
    near_a = cv2.dilate(ink_a.astype(np.uint8), disc) > 0
    near_b = cv2.dilate(ink_b.astype(np.uint8), disc) > 0
    return min((ink_a & near_b).sum() / max(1, ink_a.sum()), (ink_b & near_a).sum() / max(1, ink_b.sum()))


@pytest.mark.parametrize("name, style, text", [
    ("across", RegionStyle.make(erase="fill"), "Over the hill and far away"),
    ("stacked", RegionStyle.make(erase="fill", direction="stacked"), "WAIT"),
    ("slanted", RegionStyle.make(erase="fill", slant=20.0), "Over the hill and far away"),
    ("effects", RegionStyle.make(erase="fill", effects=FX), "Over the hill"),
    ("slanted effects", RegionStyle.make(effects=FX, slant=-15.0), "Over the hill"),
    ("stacked effects", RegionStyle.make(effects=FX, direction="stacked"), "WAIT"),
    ("stressed", RegionStyle.make(erase="fill"), "Over the *hill* and far"),
])
def test_the_layer_is_the_lettering_the_page_shows(settings, name, style, text):
    shown, layer, item = _lettered(settings, style, text)
    assert "<image" not in item["svg"]
    assert _overlap(shown, layer) > 0.95, name


@pytest.mark.parametrize("direction", ["", "stacked"])
def test_letters_moved_alone_are_moved_in_the_layer(settings, direction):
    """The region editor's Letter row (`Effects.letters`: one letter moved, turned and sized alone) is in the calls
    kept, and the layer made of them draws the letters where the page has them."""
    moved = {"v": 1, "letters": [{"index": 0, "dx": 0.4, "dy": -0.3, "rotate": 25, "sx": 1.5, "sy": 1.5},
                                 {"index": 2, "dy": 0.5}]}
    text = "WAIT" if direction else "Over the hill"
    shown, layer, _item = _lettered(settings, RegionStyle.make(erase="fill", effects=moved, direction=direction),
                                    text)
    plain, _layer, _plain_item = _lettered(settings, RegionStyle.make(erase="fill", direction=direction), text)
    assert _overlap(shown, layer) > 0.95
    assert _overlap(shown, plain) < 0.9  # (the letters did move)


def _preset(name: str, **more) -> dict:
    from taslation.render.effects import PRESETS

    return {**PRESETS[name].to_json(), **more}


@pytest.mark.parametrize("name, effects", [
    ("impact: tails cut at the bubble", _preset("impact")),
    ("zoom: tails cut at the bubble", _preset("zoom")),
    ("arch: lines on concentric curves", _preset("arch", shadow=None)),
    ("pop: an arc of several lines", _preset("pop")),
    ("arch, a letter moved alone", _preset("arch", shadow=None, letters=[{"index": 1, "dy": -0.3, "rotate": 20}])),
])
def test_the_layer_of_a_fitted_effected_lettering_is_the_page_s(settings, name, effects):
    """Drawn lettering fitted as its effects draw it, its lines on their own curves and its tails kept inside the
    bubble: the layer made from the calls (the bubble's shape among them, `recorder.Call.shape`) draws what the page
    shows, tails cut as the page cuts them. (The arch's soft shadow left out: a layer draws a blur as its plain
    shape, `vector.Outlines.pictured`, darker than the page's.)"""
    text = "Over the hill and far away we go tonight"
    shown, layer, item = _lettered(settings, RegionStyle.make(erase="fill", effects=effects), text,
                                   box=(100, 120, 280, 260))
    assert _overlap(shown, layer) > 0.95, name
    outside = np.ones((H, W), bool)
    outside[120:260, 100:280] = False
    assert not (shown.min(axis=2) < 250)[outside].any(), name  # (nothing of it past the bubble, tails and all)
    assert not (layer.min(axis=2) < 128)[outside].any(), name


def test_a_call_keeps_the_bubble_s_shape_and_reads_it_back(settings):
    page = np.full((H, W, 3), 255, np.uint8)
    region = manual_region(page, (100, 120, 300, 300))
    style = RegionStyle.make(erase="fill", effects=_preset("impact"))
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator({}, default=""))
    p._set_text(Image.fromarray(page), region, "Over the hill", (255, 255, 255), style)
    calls = region.made_layers["lettering"][0]
    assert calls and calls[0].shape is not None
    x0, y0, x1, y1 = np.concatenate(calls[0].shape).min(axis=0).tolist() + np.concatenate(calls[0].shape).max(
        axis=0).tolist()
    assert 100 < x0 < 110 and 120 < y0 < 130 and 290 < x1 < 300 and 290 < y1 < 300  # (the mask, 3 px in)
    kept = recorder.to_json(calls)
    back = recorder.from_json(recorder.checked(kept))
    assert all(np.allclose(a, b, atol=1e-3) for a, b in zip(back[0].shape, calls[0].shape))
    moved = _moved_calls(calls, 30, 40)
    assert all(np.array_equal(a, b) for a, b in zip(moved[0].shape, calls[0].shape))  # (the runs' coordinates)
    with pytest.raises(ValueError):
        recorder.checked({**kept, "calls": [{**kept["calls"][0], "shape": [[[0, 0], [1]]]}]})
    plain = manual_region(page, (100, 120, 300, 300))
    p._set_text(Image.fromarray(page), plain, "Over the hill", (255, 255, 255), RegionStyle.make(erase="fill"))
    assert all(c.shape is None for c in plain.made_layers["lettering"][0])  # (plain lettering: no decorations)


def test_a_part_set_larger_is_kept_at_its_size(settings):
    text = "Look out! It is falling"
    shown, layer, _item = _lettered(settings, RegionStyle.make(erase="fill"), text, part=(0, 9, 1.8))
    assert _overlap(shown, layer) > 0.95


def test_lettering_drawn_on_a_part_of_the_page_lands_where_the_page_has_it(settings):
    shown, layer, _item = _lettered(settings, RegionStyle.make(erase="fill", slant=10.0), "Over the hill",
                                    around=(60, 80, 340, 340))
    assert _overlap(shown, layer) > 0.95


@pytest.mark.parametrize("extra", [{}, {"direction": "stacked"},
                                   {"effects": {"v": 1, "strokes": [{"colour": "#ffffff", "width": 0.12}]}}],
                         ids=["across", "stacked", "effects"])
def test_an_overflowing_fit_is_cut_at_the_region_as_the_page_cuts_it(settings, extra):
    shown, layer, item = _lettered(settings, RegionStyle.make(erase="fill", size=40, **extra),
                                   "A line far too long for so small a bubble", box=(150, 200, 250, 260))
    assert "<clipPath" in item["svg"] and 'clip-path="url(#c0)"' in item["svg"]
    outside = np.ones((H, W), bool)
    outside[200:260, 150:250] = False
    assert (shown.min(axis=2) < 128).any() and not (shown.min(axis=2) < 128)[outside].any()  # (the page cuts it)
    assert not (layer.min(axis=2) < 128)[outside].any()  # (and so does the layer)
    assert _overlap(shown, layer) > 0.95


def test_a_plate_a_measure_and_an_unstyled_region_keep_no_calls(settings):
    page = np.full((H, W, 3), 255, np.uint8)
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator({}, default=""))
    plain = manual_region(page, (100, 120, 300, 300))
    p._set_text(Image.fromarray(page), plain, "Hello", (255, 255, 255), None)
    assert plain.made_layers is None  # (the automatic lettering: no layer)
    styled = manual_region(page, (100, 120, 300, 300))
    style = RegionStyle.make(erase="fill")
    p._set_text(None, styled, "Hello", (255, 255, 255), style)  # (a measure draws nothing)
    assert styled.made_layers is None


def test_calls_moved_onto_the_page_and_read_back_as_written(settings):
    page = np.full((H, W, 3), 255, np.uint8)
    region = manual_region(page, (100, 120, 300, 300))
    style = RegionStyle.make(erase="fill", effects=FX)
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator({}, default=""))
    p._set_text(Image.fromarray(page), region, "Over", (255, 255, 255), style)
    calls = region.made_layers["lettering"][0]
    moved = _moved_calls(calls, 30, 40)
    assert np.allclose(moved[0].frame, [[1, 0, 30], [0, 1, 40]])
    kept = recorder.to_json(calls)
    back = recorder.from_json(recorder.checked(kept))
    assert [(r.text, r.x, r.y) for c in back for r in c.runs] == [(r.text, round(r.x, 3), round(r.y, 3))
                                                                   for c in calls for r in c.runs]
    assert back[0].effects.to_json() == calls[0].effects.to_json()
    with pytest.raises(ValueError):
        recorder.checked({**kept, "calls": [{"runs": [[9, "x", 0, 0, 0]], "em": 10, "colour": [0, 0, 0]}]})
    gone = {**kept, "fonts": [{**f, "path": "C:/no/such/font.ttf"} for f in kept["fonts"]]}
    with pytest.raises(FileNotFoundError):
        recorder.from_json(gone)
