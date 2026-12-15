"""What the region editor sets for drawn lettering, window-free (`taslation.drawn_lettering`): the erase's choices and
its Wider / Narrower, the effects' presets, each adjustment of Adjust... changing what it names and nothing else, the
values out of bounds brought within them, another variation where something random is drawn, a development build's
preset and fields read as none, one letter moved alone (the letters counted as the
typesetter draws them one by one, the steps and their bounds, the adjustments following the text), the line under the
erase that says how the lettering was erased, and the editor's words in every language; the editor's bar and its Erase
row itself on GitHub's runners."""

from __future__ import annotations

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from taslation import drawn_lettering as dl
from taslation.annotations import ERASE_GROWS, RegionStyle, effects_code, effects_of
from taslation.i18n import CATALOGS
from taslation.render.effects import MAX_LETTERS, PRESETS, Effects, Filter, Letter, Shadow
from taslation.render.effects.settings import RANGES


def _code(d: dict) -> str:
    return effects_code(d)


def test_the_erase_s_words_stand_for_its_codes():
    for code, word in dl.ERASE_WORDS.items():
        assert dl.erase_code(word) == code
    assert dl.erase_code("nonsense") == ""


def test_the_line_under_the_erase_says_the_person_s_choice_else_the_way_the_automatic_erase_went():
    for code, words in dl.OWN_WAY_WORDS.items():
        assert dl.erased_by(code, "redrawn") == words  # (the person's own choice, whatever the erase did before)
    for way in ("colour", "redrawn", "pending", "pattern", "plate", "file"):
        assert dl.erased_by("", way) == dl.AUTO_WAY_WORDS[way]
    assert dl.erased_by("", "") == dl.erased_by("", "something else") == dl.AUTO_WAY_WORDS[""]
    assert set(dl.AUTO_WAY_WORDS) == {"", *__import__("taslation.render.route", fromlist=["SHOWN"]).SHOWN}
    assert set(dl.OWN_WAY_WORDS) | {""} == set(dl.ERASE_WORDS)
    assert dl.ERASED_BY.format(way=dl.AUTO_WAY_WORDS["colour"]) == "Erased by: filling with the ground's colour"


def test_wider_and_narrower_move_a_person_s_erase_within_bounds():
    style = RegionStyle.make(erase="fill")
    assert dl.widened(style, 1).erase_grow == dl.GROW_STEP and dl.widened(style, -2).erase_grow == -2 * dl.GROW_STEP
    assert dl.widened(dl.widened(style, 1), -1).erase_grow == 0.0
    assert dl.widened(style, 1000).erase_grow == ERASE_GROWS[1]
    assert dl.widened(style, -1000).erase_grow == ERASE_GROWS[0]
    for method in ("", "none"):  # (the automatic erase finds its own hole; lettering left as drawn has none)
        plain = RegionStyle.make(erase=method)
        assert dl.widened(plain, 1) is plain


def test_each_preset_is_named_and_found_again():
    assert list(dl.PRESET_WORDS) == list(PRESETS)
    for name in PRESETS:
        code = dl.preset_effects(name)
        assert code and dl.preset_of(code) == name
    assert dl.preset_of("") == "" and dl.preset_effects("nonsense") == ""
    assert dl.preset_of(dl.adjusted(dl.preset_effects("shadow"), "arc", 30)) == "custom"


def test_a_preset_no_longer_offered_reads_as_none_and_its_fields_are_left_out():
    """A development build's preset name is no preset; its stored effects are read without the fields no longer
    offered (a glow, a jitter, speed lines), and what is left is shown as what it is."""
    assert dl.preset_effects("impact") == "" and dl.preset_effects("glow") == ""
    old = {"paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.1}],
           "glow": {"size": 0.2}, "jitter": {"shift": 0.05}, "filters": [{"kind": "speed", "strength": 0.5}]}
    code = _code(old)
    assert code == dl.preset_effects("white-outline") and dl.preset_of(code) == "white-outline"
    rough = [{"kind": "rough", "strength": 0.5}, {"kind": "tremble", "strength": 0.4}]
    k = dl.knobs_of(_code({**old, "filters": rough}))
    assert (k["tremble"], k["dry-brush"], k["cracks"]) == (40, 0, 0)


def test_the_knobs_of_no_effect_are_the_defaults():
    k = dl.knobs_of("")
    assert k["rims"] == (("", 0),) * dl.RIMS and not k["shadow"] and not k["depth"] and k["fill"] == "solid"
    assert (k["arc"], k["wave"], k["bulge"], k["skew"], k["width"], k["ramp"]) == (0, 0, 0, 0, 100, 100)
    assert (k["fill_from"], k["fill_to"]) == dl.GRADIENT
    assert all(k[kind] == 0 for kind in dl.TREATMENT_WORDS)


KNOBS = ("shadow", "depth", "shadow_x", "shadow_y", "shadow_colour", "fill", "fill_from", "fill_to", "arc", "wave",
         "bulge", "skew", "width", "ramp", *dl.TREATMENT_WORDS)


@pytest.mark.parametrize("name", list(PRESETS))
def test_an_adjustment_set_to_what_it_shows_changes_nothing(name):
    code = dl.preset_effects(name)
    k = dl.knobs_of(code)
    for knob in KNOBS:
        assert dl.adjusted(code, knob, k[knob]) == code, (name, knob)
    for i, (colour, width) in enumerate(k["rims"]):
        assert dl.adjusted(code, f"rim{i + 1}_colour", colour) == code
        assert dl.adjusted(code, f"rim{i + 1}_width", width) == code


def _rest(code: str, *keys: str) -> dict:
    return {k: v for k, v in json.loads(code).items() if k not in keys}


def test_each_adjustment_changes_what_it_names_and_nothing_else():
    code = dl.preset_effects("shadow")
    before = json.loads(code)
    after = json.loads(dl.adjusted(code, "arc", 40))
    assert after["warp"]["arc"] == 40 and _rest(json.dumps(after), "warp") == _rest(code, "warp")
    assert json.loads(dl.adjusted(code, "wave", 12))["warp"]["wave"] == 0.12
    assert json.loads(dl.adjusted(code, "bulge", -40))["warp"]["bulge"] == -0.4
    for knob, key, value, want in (("skew", "skew", 20, 20.0), ("width", "width", 130, 1.3), ("ramp", "ramp", 150,
                                                                                                  1.5)):
        after = json.loads(dl.adjusted(code, knob, value))
        assert after[key] == want and _rest(json.dumps(after), key) == before
    rims = Effects.from_json(before).strokes
    after = Effects.from_json(json.loads(dl.adjusted(code, "rim1_width", 20)))
    assert after.strokes[0].width == 0.2 and after.strokes[0].colour == rims[0].colour and after.strokes[1:] == rims[1:]
    after = Effects.from_json(json.loads(dl.adjusted(code, "rim1_width", 0)))  # (0: that rim taken away)
    assert after.strokes == rims[1:]
    double = dl.preset_effects("double-outline")
    after = Effects.from_json(json.loads(dl.adjusted(double, "rim2_colour", "#ff0000")))
    assert after.strokes[1].colour == "#ff0000" and after.strokes[1].width == PRESETS["double-outline"].strokes[1].width
    shadow = Effects.from_json(before).shadow
    after = Effects.from_json(json.loads(dl.adjusted(code, "shadow_x", -12))).shadow
    assert (after.dx, after.dy, after.colour, after.depth) == (-0.12, shadow.dy, shadow.colour, False)
    after = Effects.from_json(json.loads(dl.adjusted(code, "depth", True))).shadow
    assert after == replace(shadow, depth=True)
    after = Effects.from_json(json.loads(dl.adjusted(code, "shadow_colour", "#336699"))).shadow
    assert after == replace(shadow, colour="#336699")


def test_adjustments_from_nothing_make_their_part():
    e = Effects.from_json(json.loads(dl.adjusted("", "rim1_colour", "white")))
    assert len(e.strokes) == 1 and e.strokes[0].colour == "white" and e.strokes[0].width == dl.RIM_WIDTH / 100
    e = Effects.from_json(json.loads(dl.adjusted("", "shadow", True)))
    assert e.shadow is not None
    e = Effects.from_json(json.loads(dl.adjusted(dl.adjusted("", "shadow", True), "shadow_y", 20)))
    assert (e.shadow.dx, e.shadow.dy) == (Shadow().dx, 0.2)
    assert dl.adjusted(dl.adjusted("", "shadow", True), "shadow", False) == ""
    for kind in dl.TREATMENT_WORDS:
        e = Effects.from_json(json.loads(dl.adjusted("", kind, 60)))
        assert [(f.kind, f.strength) for f in e.filters] == [(kind, 0.6)]
        assert e.filters[0] == Filter.made(kind, 0.6)  # (its usual detail and direction)
        assert dl.adjusted(dl.adjusted("", kind, 60), kind, 0) == ""
    both = dl.adjusted(dl.adjusted("", "cracks", 50), "tremble", 30)  # (in the order they act)
    assert [f.kind for f in Effects.from_json(json.loads(both)).filters] == ["tremble", "cracks"]
    cracked = dl.preset_effects("cracked")
    own = PRESETS["cracked"].filters[0]
    assert Effects.from_json(json.loads(dl.adjusted(cracked, "cracks", 30))).filters == (replace(own, strength=0.3),)
    for kind in dl.FILL_WORDS:
        code = dl.adjusted(dl.preset_effects("shadow"), "fill", kind)
        assert Effects.from_json(json.loads(code)).paint.kind == kind
    e = Effects.from_json(json.loads(dl.adjusted("", "fill", "gradient")))
    assert [s.colour for s in e.paint.stops] == list(dl.GRADIENT)
    e = Effects.from_json(json.loads(dl.adjusted("", "fill_to", "#ff0000")))  # (an end chosen: a gradient)
    assert e.paint.kind == "gradient" and [s.colour for s in e.paint.stops] == [dl.GRADIENT[0], "#ff0000"]
    e = Effects.from_json(json.loads(dl.adjusted(dl.adjusted("", "fill_to", "#ff0000"), "fill_to", "")))
    assert [s.colour for s in e.paint.stops] == list(dl.GRADIENT)  # (Auto: its usual colour)


@pytest.mark.parametrize("knob, value", [("arc", 1e9), ("arc", float("nan")), ("wave", -1e9), ("shadow_x", 1e9),
                                         ("shadow_y", "far"), ("bulge", 1e9), ("skew", -1e9), ("width", 0),
                                         ("ramp", 1e9), ("tremble", 500), ("cracks", -5), ("dry-brush", "x"),
                                         ("rim1_width", 1e9), ("rim3_width", "wide"), ("fill", "plaid"),
                                         ("fill_from", 7), ("rim9_width", 5), ("nonsense", 1), ("speed", 50),
                                         ("jitter", 50), ("filter", "glitter")])
def test_values_out_of_bounds_are_brought_within_them(knob, value):
    code = dl.adjusted(dl.preset_effects("tremble"), knob, value)
    e = Effects.from_json(json.loads(code)) if code else Effects()
    assert -180 <= e.warp.arc <= 180 and -0.5 <= e.warp.wave <= 0.5 and all(s.width <= 0.5 for s in e.strokes)
    assert -1 <= e.warp.bulge <= 1 and -45 <= e.skew <= 45 and 0.5 <= e.width <= 2 and 0.25 <= e.ramp <= 4
    assert all(0 <= f.strength <= 1 for f in e.filters) and e.paint.kind in dl.FILL_WORDS
    if e.shadow is not None:
        assert -0.5 <= e.shadow.dx <= 0.5 and -0.5 <= e.shadow.dy <= 0.5
    if knob in ("nonsense", "rim9_width", "speed", "jitter", "filter"):  # (no adjustment of the editor's)
        assert code == dl.preset_effects("tremble")


def test_another_variation_is_the_next_seed_and_the_same_settings():
    for name in ("brush", "tremble", "cracked"):
        code = dl.preset_effects(name)
        assert dl.varies(code)
        other = dl.another_variation(code)
        a, b = json.loads(code), json.loads(other)
        assert b["seed"] == a["seed"] + 1 and _rest(code, "seed") == _rest(other, "seed")
    for name in ("white-outline", "hollow", "double-outline", "tone", "shadow", "slanted", "arch", "bulge"):
        code = dl.preset_effects(name)  # (nothing random: nothing to vary)
        assert not dl.varies(code) and dl.another_variation(code) == code
    assert dl.another_variation("") == "" and not dl.varies("")
    a = json.loads(dl.preset_effects("cracked"))
    top = _code({**a, "seed": 2 ** 31 - 1})
    assert json.loads(dl.another_variation(top)).get("seed", 0) == 0


def test_the_editor_s_words_are_in_every_language():
    words = [*dl.ERASE_WORDS.values(), *dl.PRESET_WORDS.values(), *dl.FILL_WORDS.values(),
             *dl.TREATMENT_WORDS.values(), dl.ERASED_BY, *dl.AUTO_WAY_WORDS.values(), *dl.OWN_WAY_WORDS.values(),
             *dl.KNOB_LABELS.values(), *dl.KNOB_TIPS.values(), dl.GROW_TIP, dl.AGAIN_TIP, dl.ERASE_TIP,
             dl.EFFECTS_TIP, dl.ANOTHER_TIP, dl.WIDER, dl.NARROWER, dl.ERASE_AGAIN, dl.NO_EFFECTS, dl.CUSTOM_EFFECTS,
             dl.ADJUST, dl.ANOTHER, dl.ERASE_LABEL, dl.EFFECTS_LABEL, dl.LETTER_LABEL, dl.LETTER_TIP,
             dl.RESET_LETTER, dl.RESET_LETTERS]
    for lang, catalog in CATALOGS.items():
        if lang == "en":
            continue
        missing = [w for w in words if w not in catalog]
        assert not missing, (lang, missing)


# ------------------------------------------------------------------ one letter moved alone
FAMILY = "\U0001F468‍\U0001F469‍\U0001F467"  # three emoji joined by zero-width joiners


@pytest.mark.parametrize("text, stacked, uppercase, letters", [
    ("BOOM!", False, False, list("BOOM!")),
    ("KA BOOM\n  WHAM ", False, False, list("KABOOMWHAM")),  # (spaces and line breaks are no letters)
    ("Don't *dare*", False, False, list("Don'tdare")),  # (a stressed word's markers neither)
    ("été", False, False, ["é", "t", "é"]),  # a combining mark: one letter with its base
    ("é", True, False, ["e", "́"]),  # ... stacked: a cell of its own
    (f"{FAMILY} ok", False, False, [FAMILY, "o", "k"]),  # a zero-width-joiner sequence: one letter
    (FAMILY, True, False, ["\U0001F468", "‍", "\U0001F469", "‍", "\U0001F467"]),  # ... stacked: a cell each
    ("ゴゴゴ…ッ！", True, False, list("ゴゴゴ…ッ！")),  # vertical Japanese, a cell each
    ("ドーン...!?", True, False, list("ドーン…!?")),  # ("..." one ellipsis)
    ("ドーン ！", False, False, list("ドーン！")),  # (no space between Japanese words)
    ("Straße", False, True, list("STRASSE")),  # in capitals with the uppercase setting
    ("Straße", False, False, list("Straße")),
    ("שלום עולם", False, False, list("םלועםולש")),  # Hebrew as drawn, left to right
    ("", False, False, []),
    ("   ", True, False, []),
])
def test_the_letters_of_a_line_are_counted_as_the_effects_count_them(text, stacked, uppercase, letters):
    assert dl.line_letters(text, stacked, uppercase) == letters


@pytest.mark.parametrize("text, direction, language, uppercase", [
    ("BOOM!", "", "English", False),
    ("KA-BOOM\nWHAM", "", "English", False),
    ("Don't *dare*", "", "English", False),
    ("été a‍b", "", "French", False),
    ("Straße", "", "German", True),
    (f"{FAMILY} ok", "", "English", False),
    ("BAM POW", "down", "English", False),
    ("ゴゴゴ…ッ！", "stacked", "Japanese", False),
    ("ドーン...!?", "stacked", "Japanese", False),
    ("HEY...", "stacked", "English", False),
    ("你好，世界", "", "Chinese (Simplified)", False),
    ("שלום עולם", "", "Hebrew", False),
    ("مرحبا لا", "", "Arabic", False),
    ("नमस्ते", "", "Hindi", False),
    ("สวัสดี ครับ", "", "Thai", False),
])
def test_the_letters_of_a_line_are_the_ones_the_typesetter_draws_one_by_one(monkeypatch, text, direction, language,
                                                                            uppercase):
    """`line_letters` against the letters the typesetter draws one by one where a letter is moved
    (`render.effects.glyphs._pieces`, the letters that have ink numbered in order): the same, in the same order (a
    stacked cell's glyph is its vertical form, `vertical.VERTICAL_FORMS`: the character it stands for compared)."""
    import numpy as np
    from PIL import Image

    from taslation.regions import TextRegion
    from taslation.render import drawable, find_font, letter_text
    from taslation.render.effects import glyphs
    from taslation.render.fonts import can_draw
    from taslation.render.vertical import VERTICAL_FORMS

    spec = find_font("", None, text, language)
    if spec is None or not spec.path or not can_draw(spec.path, text.replace("*", "")):
        pytest.skip("no font for this script on this computer")
    drawn: list[list[str]] = []
    draw_patch, pieces = glyphs.draw_patch, glyphs._pieces

    def draw(font, letter, x, y, ss):
        got = draw_patch(font, letter, x, y, ss)
        if got is not None:  # (a stressed letter is marked *so*)
            drawn[-1].append(letter[1:-1] if len(letter) > 2 and letter[0] == letter[-1] == glyphs.MARK else letter)
        return got

    def pieces_of(runs, effects, ss, *more):
        drawn.append([])
        return pieces(runs, effects, ss, *more)

    monkeypatch.setattr(glyphs, "draw_patch", draw)
    monkeypatch.setattr(glyphs, "_pieces", pieces_of)
    w, h = 900, 600
    region = TextRegion(10, 10, 10 + w, 10 + h, np.full((h, w), 255, np.uint8),
                        (10 + w // 4, 10 + h // 4, 10 + 3 * w // 4, 10 + 3 * h // 4), translated_text="x",
                        status="translated")
    shown = drawable(spec.path, text)  # (as the pipeline hands it over: what the font cannot draw left out)
    letter_text(Image.new("RGB", (w + 40, h + 40), (255, 255, 255)), region, shown, spec.path, 9, 40, 1.12, uppercase,
                (255, 255, 255), False, language, None, None, direction=direction,
                effects=Effects(letters=(Letter(0, dx=0.001),)))
    assert drawn, "nothing was drawn letter by letter"
    upright = {form: ch for ch, form in VERTICAL_FORMS.items()} if direction == "stacked" else {}
    assert [upright.get(letter, letter) for letter in drawn[-1]] == \
        dl.line_letters(shown, direction == "stacked", uppercase)


def test_a_letter_is_moved_turned_and_sized_by_steps_within_bounds():
    code = dl.nudged("", 2, dx=dl.NUDGE)
    assert json.loads(code)["letters"] == [{"index": 2, "dx": dl.NUDGE}]
    code = dl.nudged(code, 2, dy=-dl.NUDGE, rotate=dl.TURN, grow=dl.GROW)  # (on top of what it has)
    a = dl.letter_of(code, 2)
    assert (a.dx, a.dy, a.rotate, a.sx, a.sy) == (dl.NUDGE, -dl.NUDGE, dl.TURN, 1 + dl.GROW, 1 + dl.GROW)
    assert dl.moved_letters(code) == {2} and dl.letter_of(code, 1) is None
    assert dl.nudged(code, 2, dx=-dl.NUDGE, dy=dl.NUDGE, rotate=-dl.TURN, grow=-dl.GROW) == ""  # (back to none)
    a = dl.letter_of(dl.nudged("", 0, dx=1e9, dy=-1e9, rotate=1e9, grow=-1e9), 0)
    assert (a.dx, a.dy, a.rotate, a.sx, a.sy) == (RANGES["Letter.dx"][1], RANGES["Letter.dy"][0],
                                                  RANGES["Letter.rotate"][1], RANGES["Letter.sx"][0],
                                                  RANGES["Letter.sy"][0])
    assert dl.nudged("", MAX_LETTERS, dx=dl.NUDGE) == "" and dl.nudged("", -1, dx=dl.NUDGE) == ""
    preset = dl.preset_effects("shadow")
    moved = dl.nudged(dl.nudged(preset, 0, dx=dl.NUDGE), 3, rotate=dl.TURN)
    assert {k: v for k, v in json.loads(moved).items() if k != "letters"} == json.loads(preset)  # (the rest kept)
    assert dl.moved_letters(moved) == {0, 3} and dl.preset_of(moved) == "custom"
    assert dl.moved_letters(dl.letter_reset(moved, 0)) == {3} and dl.letter_reset(moved, 1) == moved
    assert dl.letters_reset(moved) == preset and dl.letters_reset("") == "" and dl.letter_reset("", 0) == ""
    assert dl.shown_letter("́") == "◌́" and dl.shown_letter("K") == "K"


def test_the_letters_own_adjustments_follow_the_text():
    code = dl.nudged(dl.nudged("", 1, dx=dl.NUDGE), 3, rotate=dl.TURN)  # the R and the last K of KRAK
    before = dl.line_letters("KRAK")
    in_front = dl.line_letters("A KRAK")  # a letter typed in front: each keeps its own at its new number
    assert dl.moved_letters(dl.letters_followed(code, before, in_front)) == {2, 4}
    assert dl.letter_followed(before, in_front, 3) == 4
    after = dl.line_letters("KAK")  # the R deleted: its own goes, without a question; the K keeps its own
    followed = dl.letters_followed(code, before, after)
    assert dl.moved_letters(followed) == {2} and dl.letter_of(followed, 2).rotate == dl.TURN
    assert dl.letter_followed(before, after, 1) == 1  # (the letter now in its place)
    assert dl.letters_followed(code, before, dl.line_letters("KR AK")) == code  # (the same letters: as it was)
    assert dl.letters_followed(code, before, []) == "" and dl.letter_followed(before, [], 2) == 0
    accented = dl.nudged("", 1, dx=dl.NUDGE)  # the x of "éx", then stacked: é is two cells, the x the third
    stacked = dl.letters_followed(accented, dl.line_letters("éx"), dl.line_letters("éx", True))
    assert dl.moved_letters(stacked) == {2}
    assert dl.moved_letters(dl.letters_followed(dl.nudged("", 0, dx=dl.NUDGE), dl.line_letters("éx"),
                                                dl.line_letters("éx", True))) == set()  # (é is no cell there)
    last = dl.nudged("", MAX_LETTERS - 1, dx=dl.NUDGE)  # a letter pushed past the most kept loses its own
    assert dl.letters_followed(last, ["a"] * MAX_LETTERS, ["b"] + ["a"] * MAX_LETTERS) == ""


# ------------------------------------------------------------------ the editor's bar (a window: GitHub's runners)
def _editor(root, style=None, page_height=0, clip=None):
    import numpy as np

    from taslation.pipeline import manual_region
    from taslation.ui.dialogs import review

    region = manual_region(np.full((300, 400, 3), 255, np.uint8), (20, 20, 198, 199))
    region.status, region.translated_text, region.font_size = "translated", "KRAK", 31
    region.style, region.page_height = style, page_height
    asked = []
    d = review.EditBubbleDialog(region=region, master=root, speakers=[], on_save=lambda data: None,
                                on_drop=lambda: None, on_preview=lambda text, s: asked.append(s), clip=clip)
    return d, region, asked


def test_the_editor_sets_the_erase_and_its_width(hidden_root):
    d, region, _asked = _editor(hidden_root)
    drawn = d.drawn
    assert d.style() == RegionStyle() and drawn.grow_btns[0].instate(["disabled"])
    drawn.erase_var.set("Fill with a colour")
    drawn._erase_picked()
    assert d.style().erase == "fill" and drawn.colour.frame.winfo_manager()
    drawn.grow_btns[0].invoke()
    drawn.grow_btns[0].invoke()
    drawn.grow_btns[1].invoke()
    assert d.style().erase_grow == dl.GROW_STEP
    drawn.colour.set("#336699")
    assert d.style().erase_colour == "#336699"
    drawn.erase_var.set("Leave as drawn")
    drawn._erase_picked()
    assert d.style().erase == "none" and not drawn.colour.frame.winfo_manager()
    assert drawn.again_btn.instate(["disabled"])
    region.inpainted = ("key", None, None)
    drawn.erase_var.set("Redraw the picture")
    drawn._erase_picked()
    drawn.again_btn.invoke()
    assert region.inpainted is None
    drawn.erase_var.set("Automatic")
    drawn._erase_picked()
    assert d.style() == RegionStyle.make(erase_colour="#336699", erase_grow=dl.GROW_STEP)
    assert drawn.erase_var.get() == "Automatic"
    d.destroy()


def test_the_erase_row_is_on_the_first_screen_and_the_line_under_it_says_how_the_lettering_was_erased(hidden_root):
    from taslation.i18n import set_language
    from taslation.render import artwork, route

    d, region, asked = _editor(hidden_root)
    drawn = d.drawn
    # the erase on a bar of its own in the editor's grid, the formatting bar folded: none of its groups is the bar's
    assert d.erase_bar.winfo_manager() == "grid" and not d.bar.winfo_manager()
    assert drawn.erase_box.master in d.erase_bar.groups and drawn.again_btn.master in d.erase_bar.groups
    assert not set(d.erase_bar.groups) & set(d.bar.groups) and drawn.erase_label.master is d.erase_label_box
    assert drawn.preset_box.master in d.bar.groups  # (the effects stay with the lettering)
    # the line: always there, the automatic erase's way from the region's record, after each preview
    assert d.erased_var.get() == "Erased by: not known until it is erased again"
    route.begin(region).way = "fill"
    d.show_fit(())  # (as a preview does, after the region was erased again)
    assert d.erased_var.get() == "Erased by: filling with the ground's colour"
    for set_it, words in ((lambda: setattr(region, "inpainted", artwork.LATER), "redrawing the picture (in progress)"),
                          (lambda: setattr(region, "inpainted", artwork.FILLED), "redrawing the picture"),
                          (lambda: setattr(region, "inpainted", None) or setattr(region, "toned", True),
                           "the ground's pattern"),
                          (lambda: setattr(region, "plate", "failed"),
                           "lettering kept (translation on a plate beside it)")):
        set_it()
        d.show_fit(())
        assert d.erased_var.get() == "Erased by: " + words
    # a choice of the person's: said at once, before the page shows it
    drawn.erase_var.set("Fill with a colour")
    drawn._erase_picked()
    assert d.erased_var.get() == "Erased by: filling with a colour (your choice)" and not asked
    drawn.erase_var.set("Leave as drawn")
    drawn._erase_picked()
    assert d.erased_var.get() == "Erased by: lettering kept (your choice)"
    d.destroy()
    set_language("ja")
    d, region, _asked = _editor(hidden_root)
    route.begin(region).way = "ground"
    d.show_fit(())
    assert d.erased_var.get() == "今回の消し方: 地の色で塗りつぶし" and d.drawn.erase_var.get() == "自動"
    d.destroy()


def test_reset_formatting_keeps_the_erase_and_copy_and_paste_format_carry_it(hidden_root):
    from taslation.ui.formats import FormatClip

    erase = {"erase": "fill", "erase_colour": "#336699", "erase_grow": dl.GROW_STEP}
    d, _region, _asked = _editor(hidden_root, style=RegionStyle.make(**erase))
    assert not d.bar.winfo_manager()  # (an erase alone is no formatting: Formatting stays folded)
    assert d.drawn.erase_var.get() == "Fill with a colour" and d.drawn.colour.frame.winfo_manager()
    assert d.erased_var.get() == "Erased by: filling with a colour (your choice)"
    d.destroy()
    clip = FormatClip()
    d, _region, _asked = _editor(hidden_root, style=RegionStyle.make(font="MARKFONT", bold=True, **erase), clip=clip)
    assert d.bar.winfo_manager()  # (formatting of its own: unfolded)
    d.copy_format()
    assert clip.style == d.style() and clip.style.erase == "fill"  # (Copy format takes the erase with it)
    d.reset_btn.invoke()
    assert d.style() == RegionStyle.make(**erase) and d.drawn.erase_var.get() == "Fill with a colour"
    d.drawn.erase_var.set("Automatic")
    d.drawn._erase_picked()
    assert d.style() == RegionStyle.make(erase_colour="#336699", erase_grow=dl.GROW_STEP)
    d.paste_format()
    assert d.style() == clip.style and d.drawn.erase_var.get() == "Fill with a colour"
    d.destroy()


def test_the_editor_sets_a_preset_adjusts_it_and_varies_it(hidden_root):
    d, _region, _asked = _editor(hidden_root)
    drawn = d.drawn
    drawn.preset_var.set("Shadow")
    drawn._preset_picked()
    assert d.style().effects == dl.preset_effects("shadow") and drawn.another_btn.instate(["disabled"])
    drawn.adjust_btn.invoke()
    assert drawn.adjust.winfo_manager()
    assert not any(c.frame.winfo_manager() for c in drawn.stop_inks)  # (a gradient's colours: with a gradient)
    drawn.vars["arc"].set("30")
    assert json.loads(d.style().effects)["warp"]["arc"] == 30 and drawn.preset_var.get() == "Custom"
    drawn.vars["skew"].set("12")
    assert json.loads(d.style().effects)["skew"] == 12
    drawn.vars["rim1_width"].set("0")
    assert len(effects_of(d.style()).strokes) == len(PRESETS["shadow"].strokes) - 1
    drawn._knob("depth", True)  # (as its box ticked does)
    assert effects_of(d.style()).shadow.depth and drawn.vars["depth"].get()
    drawn._knob("fill", "gradient")  # (as Gradient chosen in its list does)
    assert effects_of(d.style()).paint.kind == "gradient" and all(c.frame.winfo_manager() for c in drawn.stop_inks)
    drawn.vars["tremble"].set("40")
    assert [f.kind for f in effects_of(d.style()).filters] == ["tremble"] and drawn.another_btn.instate(["!disabled"])
    seed = effects_of(d.style()).seed
    drawn.another_btn.invoke()
    assert effects_of(d.style()).seed == seed + 1
    drawn.preset_var.set("None")
    drawn._preset_picked()
    assert d.style().effects == "" and drawn.another_btn.instate(["disabled"])
    d.destroy()


def test_the_editor_shows_a_size_at_this_page_s_height_and_keeps_it(hidden_root):
    style = RegionStyle.make(size=40, letter_spacing=2, page_height=1000)
    d, _region, _asked = _editor(hidden_root, style, page_height=1500)
    assert d.size_var.get() == "60" and d.letter_var.get() == "3"
    assert d.style() == RegionStyle.make(size=60, letter_spacing=3, page_height=1500)
    d.set_style(RegionStyle.make(size=20, page_height=500))  # (pasted from a page of another height)
    assert d.size_var.get() == "60"
    d.destroy()


def test_the_editor_moves_one_letter_alone(hidden_root):
    from taslation.ui.dialogs import drawn as drawn_ui

    d, _region, _asked = _editor(hidden_root)  # (its line: KRAK)
    drawn, buttons = d.drawn, d.drawn.letter_btns
    assert drawn.letters == list("KRAK") and drawn.chosen_var.get() == "1/4  K"
    assert buttons["previous"].instate(["disabled"]) and buttons["next"].instate(["!disabled"])
    assert drawn.reset_letter_btn.instate(["disabled"]) and drawn.reset_letters_btn.instate(["disabled"])
    buttons["next"].invoke()
    assert drawn.chosen_var.get() == "2/4  R" and buttons["previous"].instate(["!disabled"])
    for key in ("right", "up", "ccw", "larger"):
        buttons[key].invoke()
    a = dl.letter_of(d.style().effects, 1)
    assert (a.dx, a.dy, a.rotate, a.sx, a.sy) == (dl.NUDGE, -dl.NUDGE, dl.TURN, 1 + dl.GROW, 1 + dl.GROW)
    assert drawn.reset_letter_btn.instate(["!disabled"]) and drawn.preset_var.get() == "Custom"
    drawn._held(SimpleNamespace(state=drawn_ui.SHIFT))  # (Shift held as it is pressed: five steps)
    buttons["right"].invoke()
    assert dl.letter_of(d.style().effects, 1).dx == round(dl.NUDGE * (1 + dl.SHIFT_STEPS), 4)
    buttons["right"].invoke()  # (and one again without it)
    assert dl.letter_of(d.style().effects, 1).dx == round(dl.NUDGE * (2 + dl.SHIFT_STEPS), 4)
    drawn._held(SimpleNamespace(state=drawn_ui.SHIFT))
    buttons["next"].invoke()  # (five letters on: the last there is)
    assert drawn.chosen_var.get() == "4/4  K" and buttons["next"].instate(["disabled"])
    assert drawn.reset_letter_btn.instate(["disabled"]) and drawn.reset_letters_btn.instate(["!disabled"])
    buttons["cw"].invoke()
    assert dl.moved_letters(d.style().effects) == {1, 3}
    drawn.reset_letter_btn.invoke()
    assert dl.moved_letters(d.style().effects) == {1}
    d.text.insert("1.0", "A ")  # a letter typed in front: the R keeps its own at its new number
    d._text_changed()
    assert drawn.letters == list("AKRAK") and dl.moved_letters(d.style().effects) == {2}
    d.text.delete("1.3")  # the R deleted: its own goes without a question
    d._text_changed()
    assert drawn.letters == list("AKAK") and d.style().effects == ""
    assert drawn.reset_letters_btn.instate(["disabled"])
    buttons["down"].invoke()
    d.direction_var.set("Stacked")  # (the letters counted again as cells: the same four, their own kept)
    assert drawn.letters == list("AKAK") and len(dl.moved_letters(d.style().effects)) == 1
    drawn.reset_letters_btn.invoke()
    assert d.style().effects == "" and drawn.reset_letters_btn.instate(["disabled"])
    d.destroy()


def test_the_editor_counts_the_letters_in_capitals_with_the_uppercase_setting(hidden_root):
    import numpy as np

    from taslation.pipeline import manual_region
    from taslation.ui.dialogs import review

    region = manual_region(np.full((300, 400, 3), 255, np.uint8), (20, 20, 198, 199))
    region.status, region.translated_text = "translated", "Straße"
    d = review.EditBubbleDialog(region=region, master=hidden_root, speakers=[], on_save=lambda data: None,
                                on_drop=lambda: None, on_preview=lambda text, s: None, uppercase=True)
    assert d.drawn.letters == list("STRASSE") and d.drawn.chosen_var.get() == "1/7  S"
    d.destroy()
