"""What the region editor sets for drawn lettering, window-free (`taslation.drawn_lettering`): the erase's choices and
its Wider / Narrower, the effects' presets, each adjustment of Adjust... changing what it names and nothing else, the
values out of bounds brought within them, another variation, one letter moved alone (the letters counted as the
typesetter draws them one by one, the steps and their bounds, the adjustments following the text), and the editor's
words in every language; the editor's bar itself on GitHub's runners."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from taslation import drawn_lettering as dl
from taslation.annotations import ERASE_GROWS, RegionStyle, effects_code, effects_of
from taslation.i18n import CATALOGS
from taslation.render.effects import MAX_LETTERS, PRESETS, Effects, Letter
from taslation.render.effects.settings import RANGES


def _code(d: dict) -> str:
    return effects_code(d)


def test_the_erase_s_words_stand_for_its_codes():
    for code, word in dl.ERASE_WORDS.items():
        assert dl.erase_code(word) == code
    assert dl.erase_code("nonsense") == ""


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
    assert set(dl.PRESET_WORDS) == set(PRESETS)
    for name in PRESETS:
        code = dl.preset_effects(name)
        assert code and dl.preset_of(code) == name
    assert dl.preset_of("") == "" and dl.preset_effects("nonsense") == ""
    assert dl.preset_of(dl.adjusted(dl.preset_effects("impact"), "arc", 30)) == "custom"


def test_the_knobs_of_no_effect_are_the_defaults():
    k = dl.knobs_of("")
    assert k["rims"] == (("", 0),) * dl.RIMS and not k["shadow"] and k["fill"] == "solid"
    assert (k["arc"], k["wave"], k["jitter"], k["filter"]) == (0, 0, 0, "")


@pytest.mark.parametrize("name", list(PRESETS))
def test_an_adjustment_set_to_what_it_shows_changes_nothing(name):
    code = dl.preset_effects(name)
    k = dl.knobs_of(code)
    for knob in ("shadow", "fill", "jitter", "filter"):
        assert dl.adjusted(code, knob, k[knob]) == code, (name, knob)
    if not effects_of(RegionStyle(effects=code)).warp.arc % 1:
        assert dl.adjusted(code, "arc", k["arc"]) == code


def test_each_adjustment_changes_what_it_names_and_nothing_else():
    code = dl.preset_effects("impact")
    before = json.loads(code)
    after = json.loads(dl.adjusted(code, "arc", 40))
    assert after["warp"]["arc"] == 40 and {k: v for k, v in after.items() if k != "warp"} == \
        {k: v for k, v in before.items() if k != "warp"}
    after = json.loads(dl.adjusted(code, "wave", 12))
    assert after["warp"]["wave"] == 0.12
    rims = Effects.from_json(json.loads(code)).strokes
    after = Effects.from_json(json.loads(dl.adjusted(code, "rim1_width", 20)))
    assert after.strokes[0].width == 0.2 and after.strokes[0].colour == rims[0].colour and after.strokes[1:] == rims[1:]
    after = Effects.from_json(json.loads(dl.adjusted(code, "rim1_width", 0)))  # (0: that rim taken away)
    assert after.strokes == rims[1:]
    after = Effects.from_json(json.loads(dl.adjusted(code, "rim2_colour", "#ff0000")))
    assert after.strokes[1].colour == "#ff0000" and after.strokes[1].width == rims[1].width


def test_adjustments_from_nothing_make_their_part():
    e = Effects.from_json(json.loads(dl.adjusted("", "rim1_colour", "white")))
    assert len(e.strokes) == 1 and e.strokes[0].colour == "white" and e.strokes[0].width == dl.RIM_WIDTH / 100
    e = Effects.from_json(json.loads(dl.adjusted("", "shadow", True)))
    assert e.shadow is not None
    e = Effects.from_json(json.loads(dl.adjusted(dl.adjusted("", "shadow", True), "offset", 20)))
    assert (e.shadow.dx, e.shadow.dy) == (0.2, 0.2)
    assert dl.adjusted(dl.adjusted("", "shadow", True), "shadow", False) == ""
    e = Effects.from_json(json.loads(dl.adjusted("", "filter", "speed")))
    assert [f.kind for f in e.filters] == ["speed"]
    e = Effects.from_json(json.loads(dl.adjusted(dl.adjusted("", "filter", "speed"), "strength", 80)))
    assert e.filters[0].strength == 0.8
    assert dl.adjusted(dl.adjusted("", "filter", "speed"), "filter", "") == ""
    e = Effects.from_json(json.loads(dl.adjusted("", "jitter", 50)))
    assert (e.jitter.shift, e.jitter.rotate, e.jitter.scale) == (0.075, 7.5, 0.075)
    for kind in dl.FILL_WORDS:
        code = dl.adjusted(dl.preset_effects("impact"), "fill", kind)
        assert Effects.from_json(json.loads(code)).paint.kind == kind


def test_a_preset_s_jitter_keeps_its_proportions():
    code = dl.preset_effects("wobble")
    j = Effects.from_json(json.loads(code)).jitter
    level = dl.knobs_of(code)["jitter"]
    if level:
        twice = Effects.from_json(json.loads(dl.adjusted(code, "jitter", min(100, level * 2)))).jitter
        if j.shift and twice.shift < RANGES["Jitter.shift"][1]:
            assert abs(twice.rotate / twice.shift - j.rotate / j.shift) < 0.5


@pytest.mark.parametrize("knob, value", [("arc", 1e9), ("arc", float("nan")), ("wave", -1e9), ("offset", 1e9),
                                         ("jitter", 500), ("strength", -5), ("angle", 1e9), ("rim1_width", 1e9),
                                         ("rim3_width", "wide"), ("fill", "plaid"), ("filter", "glitter"),
                                         ("rim9_width", 5), ("nonsense", 1)])
def test_values_out_of_bounds_are_brought_within_them(knob, value):
    code = dl.adjusted(dl.preset_effects("pop"), knob, value)
    e = Effects.from_json(json.loads(code)) if code else Effects()
    assert -180 <= e.warp.arc <= 180 and -0.5 <= e.warp.wave <= 0.5 and all(s.width <= 0.5 for s in e.strokes)
    assert e.paint.kind in dl.FILL_WORDS


def test_another_variation_is_the_next_seed_and_the_same_settings():
    code = dl.preset_effects("crack")
    other = dl.another_variation(code)
    a, b = json.loads(code), json.loads(other)
    assert b["seed"] == a["seed"] + 1 and {k: v for k, v in a.items() if k != "seed"} == \
        {k: v for k, v in b.items() if k != "seed"}
    assert dl.another_variation("") == ""
    top = _code({**a, "seed": 2 ** 31 - 1})
    assert json.loads(dl.another_variation(top)).get("seed", 0) == 0


def test_the_editor_s_words_are_in_every_language():
    words = [*dl.ERASE_WORDS.values(), *dl.PRESET_WORDS.values(), *dl.FILL_WORDS.values(), *dl.FILTER_WORDS.values(),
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
    preset = dl.preset_effects("impact")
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
def _editor(root, style=None, page_height=0):
    import numpy as np

    from taslation.pipeline import manual_region
    from taslation.ui.dialogs import review

    region = manual_region(np.full((300, 400, 3), 255, np.uint8), (20, 20, 198, 199))
    region.status, region.translated_text, region.font_size = "translated", "KRAK", 31
    region.style, region.page_height = style, page_height
    asked = []
    d = review.EditBubbleDialog(region=region, master=root, speakers=[], on_save=lambda data: None,
                                on_drop=lambda: None, on_preview=lambda text, s: asked.append(s))
    return d, region, asked


def test_the_editor_sets_the_erase_and_its_width(hidden_root):
    d, region, _asked = _editor(hidden_root)
    drawn = d.drawn
    assert d.style() == RegionStyle() and drawn.grow_btns[0].instate(["disabled"])
    drawn.erase_var.set("Flat colour")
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
    d.reset_btn.invoke()
    assert d.style() == RegionStyle() and drawn.erase_var.get() == "Automatic"
    d.destroy()


def test_the_editor_sets_a_preset_adjusts_it_and_varies_it(hidden_root):
    d, _region, _asked = _editor(hidden_root)
    drawn = d.drawn
    drawn.preset_var.set("Impact")
    drawn._preset_picked()
    assert d.style().effects == dl.preset_effects("impact")
    drawn.adjust_btn.invoke()
    assert drawn.adjust.winfo_manager()
    drawn.vars["arc"].set("30")
    assert json.loads(d.style().effects)["warp"]["arc"] == 30 and drawn.preset_var.get() == "Custom"
    drawn.vars["rim1_width"].set("0")
    assert len(effects_of(d.style()).strokes) == len(PRESETS["impact"].strokes) - 1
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
