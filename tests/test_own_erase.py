"""The erase a person chose for a region and the effects of its lettering, in the pipeline (`render.own_erase`,
`Pipeline._own_erase`, `annotations.RegionStyle`): a flat colour (the person's, or the ground's round the hole), the
picture drawn again by the inpainting model where it runs here (a stand-in) and by the rule-based fills where it does
not, the lettering left as drawn with its translation on a plate, the hole widened and narrowed, the erase's key and
reach; the lettering's effects drawn and the part of the page that changed grown with them; a fixed size scaled to the
page's height. Regions without these settings are lettered as before (tests/test_formatting.py,
tests/test_lettering_identity.py)."""
from __future__ import annotations

import numpy as np
import pytest
from helpers import EN_TEXTS, FakeOcr

from taslation.annotations import RegionStyle
from taslation.pipeline import OWN_PLATE, Pipeline, _around, _effects_reach, _own_reach, manual_region
from taslation.regions import ERASED
from taslation.render import artwork, own_erase
from taslation.render.effects import PRESETS
from taslation.translate import DictTranslator

BOX = (200, 150, 420, 300)


def _page(w: int = 640, h: int = 480) -> np.ndarray:
    """A smooth grey shading (a flat ground the rule-based fill paints with) and three black bars of lettering, 14 px
    thick, inside `BOX`."""
    ys = np.linspace(150, 210, h)[:, None]
    page = np.repeat(np.repeat(ys, w, axis=1)[..., None], 3, axis=2).astype(np.uint8)
    for x in (230, 290, 350):
        page[180:270, x:x + 14] = 0
    return page


def _strokes(page: np.ndarray) -> np.ndarray:
    x0, y0, x1, y1 = BOX
    return page[y0:y1, x0:x1].mean(axis=2) < 60


def _pipeline(settings) -> Pipeline:
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS, default="ok"))
    assert p.art_eraser is None  # (no inpainting model in the tests: `conftest.classical_unless_asked`)
    return p


def _region(page: np.ndarray, style: RegionStyle | None, text: str = "BAM"):
    r = manual_region(page, BOX)
    r.status, r.translated_text, r.source_text, r.tag = "translated", text, "ドン", "sfx"
    r.style = style
    return r


def test_a_flat_colour_of_the_persons_paints_the_lettering_and_nothing_beyond_its_reach(settings):
    p = _pipeline(settings)
    page = _page()
    out = page.copy()
    r = _region(page, RegionStyle.make(erase="fill", erase_colour="#ff0000"))
    bg = p._erase_or_plate(out, r)
    assert bg == (255, 0, 0) and r.plate == ""
    assert not _strokes(out).any()  # the bars are gone ...
    assert tuple(out[220, 236]) == (255, 0, 0)  # ... painted red
    reach = _own_reach(page, r)
    outside = np.ones(page.shape[:2], bool)
    outside[reach[1]:reach[3], reach[0]:reach[2]] = False
    assert np.array_equal(out[outside], page[outside])  # (nothing changed past its reach)
    assert _within_changes(page, out, p._erase_reach(page, r))


def _within_changes(before: np.ndarray, after: np.ndarray, box) -> bool:
    ys, xs = np.nonzero(np.any(before != after, axis=2))
    return not xs.size or (box[0] <= xs.min() and box[1] <= ys.min() and xs.max() < box[2] and ys.max() < box[3])


def test_a_flat_colour_with_none_set_is_the_grounds_round_the_hole(settings):
    p = _pipeline(settings)
    page = _page()
    out = page.copy()
    r = _region(page, RegionStyle.make(erase="fill"))
    bg = p._erase_or_plate(out, r)
    grey = page[180:270, 220:380, 0]
    assert all(int(grey.min()) - 6 <= c <= int(grey.max()) + 6 for c in bg) and len(set(bg)) == 1
    assert not _strokes(out).any() and tuple(out[220, 236]) == bg


def test_the_picture_drawn_again_without_a_model_follows_the_ground(settings):
    p = _pipeline(settings)
    page = _page()
    out = page.copy()
    r = _region(page, RegionStyle.make(erase="inpaint"))
    p._erase_or_plate(out, r)
    assert not _strokes(out).any()
    shading = np.repeat(np.repeat(np.linspace(150, 210, 480)[:, None], 640, axis=1)[..., None], 3, axis=2)
    off = np.abs(out[160:290, 210:410].astype(float) - shading[160:290, 210:410])
    assert float(off.max()) < 8  # (as if never drawn)
    assert _within_changes(page, out, p._erase_reach(page, r))


def test_the_rule_based_fill_takes_any_hole_at_last():
    page = np.random.default_rng(3).integers(0, 255, (300, 300, 3), dtype=np.uint8)  # (no ground to paint with)
    hole = np.zeros((300, 300), bool)
    hole[100:140, 120:160] = True
    before = page.copy()
    assert own_erase.redraw(page, hole) in ("tone", "ground", "fine", "telea")
    assert np.array_equal(page[~hole], before[~hole]) and not np.array_equal(page[hole], before[hole])
    assert own_erase.redraw(page, np.zeros((300, 300), bool)) == ""


def test_left_as_drawn_puts_the_translation_on_a_plate_and_keeps_the_lettering(settings):
    p = _pipeline(settings)
    page = _page()
    out = page.copy()
    r = _region(page, RegionStyle.make(erase="none"))
    p._erase_or_plate(out, r)
    assert r.plate == OWN_PLATE and np.array_equal(out, page)  # (nothing erased)
    p.letter_region(out, r, "BAM")
    assert r.plate == OWN_PLATE and _strokes(out).sum() > 0.5 * _strokes(page).sum()  # (the bars under a plate)
    only = _region(page, RegionStyle.make(erase="none"))
    only.status = ERASED  # ("erase only" is erased all the same)
    out = page.copy()
    p._erase_or_plate(out, only)
    assert only.plate == "" and not np.array_equal(out, page)


def test_the_persons_erase_goes_before_what_the_erase_would_keep(settings):
    p = _pipeline(settings)
    page = _page()
    r = _region(page, RegionStyle.make(erase="fill", erase_colour="white"))
    r.kept = "display"  # (kept as drawn by the erase: the person's choice wins)
    out = page.copy()
    p._erase_or_plate(out, r)
    assert r.plate == "" and not _strokes(out).any()
    automatic = _region(page, RegionStyle.make(erase_grow=0.1))  # (no method of the person's: the erase's own)
    automatic.kept = "display"
    out = page.copy()
    p._erase_or_plate(out, automatic)
    assert automatic.plate == "display"


def test_the_preview_style_says_how_it_is_erased_not_the_regions_own(settings):
    p = _pipeline(settings)
    page = _page()
    r = _region(page, None)
    out, _done = p.preview_region(page, r, "BAM", RegionStyle.make(erase="none"))
    assert r.plate == OWN_PLATE
    out, _done = p.preview_region(page, r, "BAM", RegionStyle.make(erase="fill", erase_colour="#00ff00"))
    assert r.plate == "" and tuple(out[220, 236]) != tuple(page[220, 236]) and r.style is None


def test_the_hole_grows_and_narrows_by_a_share_of_the_regions_height():
    page = _page()
    r = manual_region(page, BOX)
    hole = own_erase.lettering_hole(page, r)
    ink = _strokes_page(page)
    assert hole[ink].all()  # (the bars, with their anti-aliasing)
    wider = own_erase.grown(page, hole, r, 0.1)
    narrower = own_erase.grown(page, hole, r, -0.1)
    assert wider[hole].all() and wider.sum() > hole.sum() + 2 * 15 * (90 + 14)
    assert not (narrower & ~hole).any() and narrower[ink].all()  # (narrowed from its edge, never off the strokes)
    assert own_erase.grown(page, hole, r, 0.0) is hole
    d = int(round(0.1 * r.height))
    ys, xs = np.nonzero(wider)
    hy, hx = np.nonzero(hole)
    assert xs.min() == hx.min() - d and ys.max() == hy.max() + d


def _strokes_page(page: np.ndarray) -> np.ndarray:
    return page.mean(axis=2) < 60


def test_a_shape_with_no_ink_is_taken_whole():
    page = np.full((300, 300, 3), 230, np.uint8)
    r = manual_region(page, (50, 60, 150, 120))
    hole = own_erase.lettering_hole(page, r)
    assert hole.sum() == 100 * 60 and hole[60:120, 50:150].all()


def test_the_erase_key_holds_the_persons_erase_and_nothing_more(settings):
    p = _pipeline(settings)
    page = _page()
    plain = _region(page, None)
    formatted = _region(page, RegionStyle.make(bold=True, effects=PRESETS["shadow"].to_json()))
    automatic = _region(page, RegionStyle.make(erase_grow=0.05))
    assert p.erase_key(page, plain) == p.erase_key(page, formatted) == p.erase_key(page, automatic)
    keys = {p.erase_key(page, _region(page, RegionStyle.make(**kw))) for kw in (
        {"erase": "fill"}, {"erase": "fill", "erase_colour": "black"}, {"erase": "fill", "erase_grow": 0.05},
        {"erase": "inpaint"}, {"erase": "none"})}
    assert len(keys) == 5 and p.erase_key(page, plain) not in keys


class _Model:
    """A stand-in for the inpainting model: the hole painted 7, every run counted, and whether it was asked at the
    part's own size (`ArtEraser._fill`'s *full*)."""

    def __init__(self) -> None:
        self.runs = 0
        self.full: list[bool] = []

    def __call__(self, part, hole, full=False):
        self.runs += 1
        self.full.append(full)
        out = part.copy()
        out[hole] = 7
        return out


def _eraser(tmp_path, later: bool = False) -> artwork.ArtEraser:
    eraser = artwork.ArtEraser(tmp_path, "auto", later=later)
    eraser._fill = _Model()
    eraser._refused = lambda part, hole: ""
    return eraser


def test_the_model_fills_the_persons_hole_once_for_the_same_window(tmp_path):
    eraser = _eraser(tmp_path)
    page = _page()
    r = manual_region(page, BOX)
    hole = own_erase.lettering_hole(page, r)
    out = page.copy()
    assert eraser.fill_hole(out, r, hole) == "filled" and (out[hole] == 7).all()
    assert np.array_equal(out[~hole], page[~hole]) and eraser._fill.runs == 1
    assert eraser._fill.full == [True]  # (asked for in the editor: at the part's own size)
    again = page.copy()
    assert eraser.fill_hole(again, r, hole) == "filled" and eraser._fill.runs == 1  # (kept on the region)
    assert np.array_equal(again, out)
    # the page's budget spent: the person's own erase is filled all the same (never the rule-based fill for it)
    eraser._refused = lambda part, hole: "pixels"
    r.inpainted = None
    assert eraser.fill_hole(page.copy(), r, hole) == "filled" and not r.refused and eraser._fill.runs == 2
    eraser.failed = True
    assert eraser.fill_hole(page.copy(), r, hole) == ""
    small = np.full((100, 100, 3), 200, np.uint8)
    tiny = np.zeros((100, 100), bool)
    tiny[40:60, 40:60] = True
    assert _eraser(tmp_path).fill_hole(small, manual_region(small, (30, 30, 70, 70)), tiny) == ""  # (`SMALLEST`)


def test_without_a_gpu_the_model_fills_the_persons_hole_in_the_pass_after_the_page(tmp_path):
    eraser = _eraser(tmp_path, later=True)
    page = _page()
    r = manual_region(page, BOX)
    hole = own_erase.lettering_hole(page, r)
    assert eraser.fill_hole(page.copy(), r, hole) == "owed" and eraser.owes() and not eraser.owes()
    eraser._refine = lambda part, sub, key, refining, full=False: eraser._fill(part, sub, full=full)
    with eraser.refining(artwork.Refining()):
        out = page.copy()
        assert eraser.fill_hole(out, r, hole) == "filled" and (out[hole] == 7).all()
    assert eraser._fill.full == [True]  # (in the pass too, at the part's own size)


def test_the_pipeline_uses_the_model_where_it_runs_and_not_for_an_early_look(settings, tmp_path):
    p = _pipeline(settings)
    page = _page()
    p.art_eraser = _eraser(tmp_path)
    r = _region(page, RegionStyle.make(erase="inpaint"))
    out = page.copy()
    p._erase_or_plate(out, r)
    assert p.art_eraser._fill.runs == 1 and int((out == 7).all(axis=2).sum()) > 0
    quick = page.copy()
    r.inpainted = None
    p._erase_or_plate(quick, r, quick=True)
    assert p.art_eraser._fill.runs == 1 and not (quick == 7).all(axis=2).any() and not _strokes(quick).any()


def test_effects_draw_past_the_box_and_the_changed_part_grows_with_them(settings):
    p = _pipeline(settings)
    page = np.full((600, 800, 3), 255, np.uint8)
    # (a wide red rim and a red shadow on stacked lettering, which is fitted as without its effects: lettering across
    # is fitted as its effects draw it, and one set at a size by hand that overflows is cut at the region)
    rim = {"paint": {"colour": "black"}, "strokes": [{"colour": "#ff0000", "width": 0.3}],
           "shadow": {"dx": 0.2, "dy": 0.2, "colour": "#ff0000"}}
    style = RegionStyle.make(effects=rim, erase="fill", direction="stacked")
    r = manual_region(page, (360, 200, 440, 380))
    r.status, r.translated_text = "translated", "BAM"
    assert _effects_reach(r, style) > 0 and _effects_reach(r, None) == 0
    window, bare = _around(r, page.shape, style), _around(r, page.shape)
    assert window[0] < bare[0] and window[3] > bare[3]
    out = page.copy()
    changed = p.letter_region(out, r, "BAM", style)
    assert changed[0] < r.x0 or changed[1] < r.y0 or changed[2] > r.x1 or changed[3] > r.y1
    red = (out[..., 0] > 200) & (out[..., 1] < 120)
    ys, xs = np.nonzero(red)
    assert xs.size and changed[0] <= xs.min() and xs.max() < changed[2]
    assert changed[1] <= ys.min() and ys.max() < changed[3]
    plain = page.copy()
    p.letter_region(plain, r, "BAM", RegionStyle.make(erase="fill", direction="stacked"))
    assert not np.array_equal(plain, out) and not ((plain[..., 0] > 200) & (plain[..., 1] < 120)).any()
    _read, bare_write, _erase = p.finish_bounds(page, r, p._display_size())  # (the region's own style: none yet)
    r.style = style
    _read, write, _erase = p.finish_bounds(page, r, p._display_size())
    assert write[0] <= xs.min() and xs.max() < write[2] and write[1] <= ys.min() and ys.max() < write[3]
    assert write[0] < bare_write[0] and write[3] > bare_write[3]


def test_a_fixed_size_set_on_a_smaller_page_is_drawn_larger_on_a_larger_one(settings):
    p = _pipeline(settings)
    page = np.full((900, 1200, 3), 255, np.uint8)
    r = manual_region(page, (200, 200, 1000, 600))
    r.status, r.translated_text = "translated", "Hi"
    style = RegionStyle.make(size=40, page_height=1000)
    r.page_height = 1000
    _out, done = p.preview_region(page, r, "Hi", style)
    assert done.size == 40
    r.page_height = 1500  # (the same page shown half as large again)
    _out, done = p.preview_region(page, r, "Hi", style)
    assert done.size == 60
    r.page_height = 0  # (not placed on a page unit: its pixels as they are)
    _out, done = p.preview_region(page, r, "Hi", style)
    assert done.size == 40
    old = RegionStyle.make(size=40)  # (a style of before: no height, its pixels as they are)
    r.page_height = 1500
    _out, done = p.preview_region(page, r, "Hi", old)
    assert done.size == 40


def test_every_region_read_knows_its_pages_height(sample_page, settings):
    p = _pipeline(settings)
    res = p.process(sample_page)
    assert res.regions and all(r.page_height == res.units[r.unit].box[3] - res.units[r.unit].box[1]
                               for r in res.regions)


@pytest.mark.parametrize("method", ["fill", "inpaint", "none"])
def test_the_persons_erase_letters_on_every_path_alike(settings, method):
    """Lettered alone (`letter_region`, what a page that fills in region by region uses) and with the page
    (`_render`), the person's erase gives the same page."""
    p = _pipeline(settings)
    page = _page()
    r = _region(page, RegionStyle.make(erase=method, effects=PRESETS["shadow"].to_json()))
    alone = page.copy()
    p.letter_region(alone, r, "BAM")
    whole = page.copy()
    p._render(whole, [_region(page, r.style)])
    assert np.array_equal(alone, whole)
