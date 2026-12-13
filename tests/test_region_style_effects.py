"""A region's own lettering effects and erase, kept with its formatting (`annotations.RegionStyle`): the effects as
their JSON, read as a file's are and kept in one form, how the original lettering is taken away (the method, the flat
colour, the hole widened or narrowed), the page height the pixel sizes were set at and the sizes scaled to another;
files of before read unchanged and hostile values brought within bounds."""
from __future__ import annotations

import json

import pytest
from helpers import store_json

from taslation.annotations import (
    ERASE_GROWS,
    ERASE_METHODS,
    MAX_EFFECTS_TEXT,
    PAGE_HEIGHTS,
    BookAnnotations,
    RegionNote,
    RegionStyle,
    effects_code,
    effects_of,
)
from taslation.render.effects import PRESETS, Effects

FP = "d" * 80
SHADOW = PRESETS["shadow"].to_json()


def test_a_style_of_before_reads_as_it_did_and_writes_nothing_new():
    old = {"align": "left", "size": 30, "letter_spacing": 2, "colour": "#112233"}
    style = RegionStyle.from_json(old)
    assert (style.effects, style.erase, style.erase_colour, style.erase_grow, style.page_height) == ("", "", "", 0.0, 0)
    assert style.to_json() == old  # (nothing added to a file of before)
    assert RegionStyle().to_json() == {} and RegionStyle().is_empty and not RegionStyle().own_erase


def test_the_effects_are_kept_in_one_form_and_written_as_an_object():
    style = RegionStyle.make(effects=SHADOW)
    assert style.effects and json.loads(style.effects) == SHADOW and effects_of(style) == PRESETS["shadow"]
    shuffled = dict(reversed(list(SHADOW.items())))  # (another key order: the same style)
    assert RegionStyle.make(effects=shuffled) == style == RegionStyle.make(effects=json.dumps(SHADOW))
    assert style.to_json() == {"effects": SHADOW} and RegionStyle.from_json(style.to_json()) == style
    assert not style.is_empty and style.formats_nothing  # (drawn over the lines as laid out: no layout of its own)
    assert RegionStyle.make(effects={"seed": 9}).effects == ""  # (no effect at all: none)
    assert effects_of(None) is None and effects_of(RegionStyle()) is None


@pytest.mark.parametrize("hostile", [
    "x" * (MAX_EFFECTS_TEXT + 1), "{not json", "[1, 2]", 7, None, ["shadow"], "  ",
    {"strokes": "wide"}, {"seed": "nan"},
])
def test_effects_that_are_none_or_no_object_are_none(hostile):
    assert effects_code(hostile) == "" and RegionStyle.from_json({"effects": hostile}).effects == ""


def test_hostile_effects_are_brought_within_their_bounds():
    nan, inf = float("nan"), float("inf")
    raw = {"seed": 1e30, "strokes": [{"colour": "white", "width": 1e9}] * 40,
           "shadow": {"dx": inf, "dy": -1e9, "blur": nan, "opacity": 5},
           "letters": [{"index": i, "dx": 99} for i in range(10_000)], "jitter": {"shift": "far", "rotate": 1e9},
           "warp": {"arc": 1e9, "path": [nan] * 8},
           "filters": [{"kind": "speed", "strength": 9}] * 20 + [{"kind": "cracks", "strength": 9}] * 20,
           "skew": nan, "width": inf, "unknown": {"deep": [[[[1]]]]}}
    style = RegionStyle.from_json({"effects": raw})
    effects = effects_of(style)
    assert effects is not None and len(effects.strokes) == 3 and all(s.width == 0.5 for s in effects.strokes)
    assert len(effects.letters) == 256 and all(letter.dx == 2.0 for letter in effects.letters)
    assert effects.warp.arc == 180.0 and effects.filters == ()  # (the cracks past what is read: kinds it knows not)
    assert effects.shadow.dy == -1.0
    assert effects.shadow.dx == 0.06 and (effects.skew, effects.width) == (0.0, 1.0)  # (no finite number: default)
    assert "unknown" not in json.loads(style.effects) and "jitter" not in json.loads(style.effects)
    assert RegionStyle.from_json(style.to_json()) == style  # (what it wrote reads back as it was)


def test_the_erase_is_one_of_its_methods_its_colour_a_colour_and_its_growth_bounded():
    assert ERASE_METHODS == ("", "fill", "inpaint", "none")
    for method in ERASE_METHODS:
        style = RegionStyle.make(erase=method)
        assert style.erase == method and RegionStyle.from_json(style.to_json()) == style
        assert style.formats_nothing and style.own_erase == (method in ("fill", "inpaint"))
    style = RegionStyle.make(erase="fill", erase_colour="#ABCDEF", erase_grow=0.05)
    assert style.to_json() == {"erase": "fill", "erase_colour": "#abcdef", "erase_grow": 0.05}
    odd = RegionStyle.from_json({"erase": "burn", "erase_colour": "blue", "erase_grow": 7})
    assert (odd.erase, odd.erase_colour, odd.erase_grow) == ("", "", ERASE_GROWS[1])
    assert RegionStyle.from_json({"erase": ["fill"], "erase_grow": float("-inf")}).erase_grow == 0.0
    assert RegionStyle.from_json({"erase_grow": -1}).erase_grow == ERASE_GROWS[0]
    assert RegionStyle.from_json({"erase_grow": True}).erase_grow == 0.0  # (a bool is no number)
    assert not RegionStyle.make(erase_grow=-0.04).own_erase  # (the automatic erase finds its own hole)
    assert RegionStyle.make(erase="inpaint", erase_grow=-0.04).own_erase


def test_the_page_height_goes_with_a_pixel_size_alone():
    assert RegionStyle.make(size=30, page_height=1000).page_height == 1000
    assert RegionStyle.make(letter_spacing=3, page_height=900.4).page_height == 900
    assert RegionStyle.make(bold=True, page_height=1000).page_height == 0  # (no pixel size: no height)
    assert RegionStyle.make(size=30, page_height=10).page_height == PAGE_HEIGHTS[0]
    assert RegionStyle.make(size=30, page_height=1e9).page_height == PAGE_HEIGHTS[1]
    assert RegionStyle.make(size=30, page_height="tall").page_height == 0
    assert RegionStyle.make(size=30, page_height=1000).to_json() == {"size": 30, "page_height": 1000}
    lone = RegionStyle(page_height=1000)  # (a size taken off in code: the height alone is nothing)
    assert lone.is_empty and lone.to_json() == {}


def test_pixel_sizes_are_scaled_to_the_page_they_are_drawn_on():
    style = RegionStyle.make(size=30, letter_spacing=4, page_height=1000, bold=True)
    larger = style.at_height(1500)
    assert (larger.size, larger.letter_spacing, larger.page_height, larger.bold) == (45, 6, 1500, True)
    assert style.at_height(500).size == 15 and style.at_height(500).letter_spacing == 2
    assert style.at_height(1000) is style and style.at_height(0) is style and style.at_height(float("nan")) is style
    assert style.at_height(1500).at_height(1000) == style  # (and back again)
    assert RegionStyle.make(size=150, page_height=1000).at_height(2000).size == 300  # (drawn larger than a file holds)
    before = RegionStyle.make(size=30)  # (set before the height was kept: its pixels as they are, at this height)
    assert before.at_height(1500) == RegionStyle.make(size=30, page_height=1500)
    plain = RegionStyle.make(align="left")
    assert plain.at_height(1500) is plain


def test_a_pixel_size_the_person_sets_keeps_the_height_of_the_page_it_was_set_on():
    style = RegionStyle.make(size=30, letter_spacing=4, page_height=1000)
    resized = style.set_at(1500, size=50)  # (set on the page shown larger: its spacing brought there first)
    assert (resized.size, resized.letter_spacing, resized.page_height) == (50, 6, 1500)
    assert RegionStyle().set_at(1170, size=24) == RegionStyle.make(size=24, page_height=1170)
    assert RegionStyle().set_at(0, size=24) == RegionStyle.make(size=24)  # (no page height known)
    assert style.set_at(1500, size=0, letter_spacing=0).page_height == 0  # (Auto again: no height)
    assert RegionStyle().set_at(1170, bold=True) == RegionStyle(bold=True)


def test_the_new_fields_travel_through_a_books_annotations(tmp_path):
    style = RegionStyle.make(size=40, page_height=1170, effects=SHADOW, erase="inpaint", erase_grow=-0.03)
    ann = BookAnnotations(tmp_path / "Book.json", "Book")
    ann.page(FP, 0.7).set_style((0.2, 0.2, 0.4, 0.5), style)
    ann.save()
    raw = store_json(tmp_path / "Book.json")
    assert raw["pages"][0]["notes"][0]["style"] == {"size": 40, "page_height": 1170, "effects": SHADOW,
                                                    "erase": "inpaint", "erase_grow": -0.03}
    again = BookAnnotations.load(tmp_path / "Book.json").pages[0].note_at((0.2, 0.2, 0.4, 0.5))
    assert again.style == style
    note = RegionNote.from_json({"box": [0.1, 0.1, 0.3, 0.3], "style": {"erase": "none"}})
    assert note.style.erase == "none" and not note.is_empty


def test_a_preset_is_a_style_and_every_preset_reads_back():
    for name, preset in PRESETS.items():
        style = RegionStyle.make(effects=preset.to_json())
        assert effects_of(style) == Effects.from_json(preset.to_json()), name
