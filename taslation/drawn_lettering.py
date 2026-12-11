"""What the region editor sets for drawn lettering re-lettered as a text object (a sound effect, lettering outside the
balloons), window-free: how its original lettering is erased (`RegionStyle.erase`: Automatic, Flat colour, Redraw the
picture, Leave as drawn; the hole made wider or narrower, `widened`) and the lettering effects it is set with
(`RegionStyle.effects`, the `render.effects` settings): a named starting point (`render.effects.PRESETS`, `preset_of`,
`preset_effects`) and the few adjustments the editor's Adjust... shows (`knobs_of`, `adjusted`): up to three rims, a
shadow and its offset, the fill, the arc and the wave, the jitter, one filter with its strength and direction, and
another variation of the same settings (`another_variation`, the seed). Each adjustment changes what it names and
nothing else of the settings, so a preset adjusted keeps the rest of its look; the numbers the editor's boxes show
are whole numbers (hundredths of an em, degrees, percent).

Adjust... also moves one letter alone (`Effects.letters`, `render.effects.Letter`): the letters of the line as the
effects count them (`line_letters`), one of them moved, turned or sized by a step (`nudged`), set back
(`letter_reset`, `letters_reset`), and the adjustments following the letters when the text or its direction changes
(`letters_followed`: a letter that is no longer there loses its own, the others keep theirs at their new place).

The words are the editor's, translated in `locales.features.drawn_lettering`; the tests are
tests/test_drawn_lettering.py."""

from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import replace
from typing import Any, Sequence

from .annotations import ERASE_GROWS, ERASE_METHODS, RegionStyle, effects_code, effects_of
from .render.effects import MAX_LETTERS, PRESETS, Effects, Filter, Jitter, Letter, Shadow, Stroke
from .render.effects.settings import FILTERS, PAINTS, RANGES
from .render.fonts import NO_SPACE_SCRIPTS, script_of
from .render.lettering import clusters, split_runs
from .render.typeset import display_form
from .render.vertical import stack_cells

# the editor's words (`locales.features.drawn_lettering`; "Automatic" is the window's own): the erase, its list by
# `RegionStyle.erase` code, Wider / Narrower and Erase again, and their tips (the erase's colour shares the erase's)
ERASE_LABEL = "Erase:"
ERASE_WORDS = {"": "Automatic", "fill": "Flat colour", "inpaint": "Redraw the picture", "none": "Leave as drawn"}
ERASE_TIP = ("How the original lettering is taken off. Automatic: as the program judges. Flat colour: painted over in "
             "one colour (Auto: the colour round it). Redraw the picture: the drawing drawn again from what is round "
             "it. Leave as drawn: it stays, and the translation goes on a small plate beside it.")
WIDER, NARROWER, ERASE_AGAIN = "Wider", "Narrower", "Erase again"
GROW_TIP = ("Erase a little further round the lettering, or a little less (never less than its letters). For Flat "
            "colour and Redraw the picture.")
AGAIN_TIP = "Take the original lettering off once more from the page as it is now."
GROW_STEP = 0.02  # a click of Wider or Narrower: this share of the region's height, every way

# the effects' list: none, the presets by their keys (`render.effects.PRESETS`), and what an adjusted one shows
EFFECTS_LABEL = "Effects:"
NO_EFFECTS, CUSTOM_EFFECTS = "None", "Custom"
PRESET_WORDS = {"impact": "Impact", "rumble": "Rumble", "whisper": "Whisper", "crack": "Crack", "brush": "Brush",
                "glow": "Glow", "tone": "Screentone", "pop": "Pop", "bounce": "Bounce", "slam": "Slam",
                "wobble": "Wobble", "shiver": "Shiver", "hatch": "Hatching", "zoom": "Zoom", "splash": "Splash",
                "arch": "Arch"}
EFFECTS_TIP = ("How the new lettering looks: plain, or a starting point that looks drawn. Adjust... changes its main "
               "parts.")
ADJUST, ANOTHER = "Adjust...", "Another variation"
ANOTHER_TIP = "The same effects with other random marks."

# the adjustments, as the editor's boxes show them
RIMS = 3  # rims shown (the settings keep up to `MAX_STROKES`; one past these stays as it is)
RIM_WIDTHS = (0, 50)  # hundredths of an em; 0: no rim
RIM_WIDTH = 8  # a rim given a colour where there was none
SHADOW_OFFSETS = (1, 50)  # hundredths of an em, right and down
ARCS = (-180, 180)  # degrees the word bends through over its length
WAVES = (-50, 50)  # hundredths of an em
JITTERS = (0, 100)  # percent of `JITTER_FULL`
JITTER_FULL = Jitter(shift=0.15, rotate=15.0, scale=0.15)  # (each within `RANGES`)
STRENGTHS = (0, 100)  # percent
ANGLES = (-180, 180)
FILL_WORDS = {"solid": "Solid", "gradient": "Gradient", "tone": "Screentone", "lines": "Ruled lines", "hatch": "Hatching"}
FILTER_WORDS = {"": NO_EFFECTS, "dry-brush": "Dry brush", "rough": "Rough edge", "speed": "Speed lines",
                "shake": "Shake", "cracks": "Cracks", "contrast": "Thick and thin"}
# the labels of Adjust...'s rows (a filter's strength and direction are a "%" and a "°" box after its kind), and tips
KNOB_LABELS = {"rims": "Rims:", "shadow": "Shadow", "fill": "Fill:", "arc": "Arc:", "wave": "Wave:",
               "jitter": "Jitter:", "filter": "Filter:"}
KNOB_TIPS = {"rims": "Up to three rims round the letters, outermost first: a colour and a width each (0: none).",
             "shadow": "A shadow behind the letters, moved right and down by this much.",
             "bend": "Arc: bend the word through this many degrees (below 0: sagging). Wave: make it wave up and down.",
             "jitter": "Move, turn and size each letter a little at random.",
             "filter": "Marks on the letters: their kind, strength (%) and direction (degrees, 0: right)."}

# one letter moved alone (`Effects.letters`): its row of Adjust..., the buttons' marks (no words: ◀ ▶ choose the letter,
# the arrows move it, ↺ ↻ turn it, − + size it) and the two buttons that set letters back
LETTER_LABEL = "Letter:"
LETTER_TIP = ("One letter moved, turned or sized alone: ◀ ▶ choose it, the arrows move it, ↺ ↻ turn it, − + make it "
              "smaller or larger; with Shift, five steps at once.")
RESET_LETTER, RESET_LETTERS = "Reset this letter", "Reset all letters"
NUDGE = 0.02  # em an arrow moves the chosen letter (right or down)
TURN = 2.0  # degrees ↺ or ↻ turns it (counter-clockwise or clockwise)
GROW = 0.05  # what + or - adds to its size (5 % of the letter as drawn)
SHIFT_STEPS = 5  # steps one click with Shift makes


def _clamp(value: Any, bounds: tuple[float, float], default: float = 0.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    if v != v:  # NaN
        return default
    return min(max(v, bounds[0]), bounds[1])


# ------------------------------------------------------------------ the erase
def widened(style: RegionStyle, steps: int) -> RegionStyle:
    """*style* with its erase's hole *steps* clicks of `GROW_STEP` wider (below 0: narrower), within `ERASE_GROWS`;
    only a flat colour and a redrawn picture are widened (`RegionStyle.own_erase`: the automatic erase finds its own
    hole and lettering left as drawn has none)."""
    if not style.own_erase:
        return style
    grow = round(_clamp(style.erase_grow + steps * GROW_STEP, ERASE_GROWS), 3)
    return replace(style, erase_grow=0.0 if abs(grow) < 1e-9 else grow)


def erase_code(word: str, translate: Any = lambda w: w) -> str:
    """The erase code (`ERASE_METHODS`) a word of the editor's list stands for (*translate*: the window's words);
    anything else is automatic."""
    return next((code for code in ERASE_METHODS if translate(ERASE_WORDS[code]) == word), "")


# ------------------------------------------------------------------ the effects
def preset_of(code: str) -> str:
    """Which entry of the effects' list *code* (`RegionStyle.effects`) is: "" none, a key of `PRESETS` when it is
    that preset as it was made, else "custom"."""
    if not code:
        return ""
    return next((name for name, e in PRESETS.items() if effects_code(e.to_json()) == code), "custom")


def preset_effects(name: str) -> str:
    """The effects code a preset's key stands for ("" for none and anything unknown)."""
    e = PRESETS.get(name)
    return effects_code(e.to_json()) if e is not None else ""


def another_variation(code: str) -> str:
    """The same effects with the next seed: other random marks, the same settings (none: none)."""
    e = _effects(code)
    if e.plain:
        return code
    low, high = RANGES["Effects.seed"]
    return effects_code(replace(e, seed=int(low) if e.seed >= high else e.seed + 1).to_json())


def _effects(code: str) -> Effects:
    return effects_of(RegionStyle(effects=code)) or Effects()


def knobs_of(code: str) -> dict[str, Any]:
    """The adjustments the editor shows for the effects *code*: "rims" (`RIMS` pairs of a colour code and a width in
    hundredths of an em, 0 where there is none), "shadow" (bool), "offset" (hundredths of an em), "fill" (a key of
    `FILL_WORDS`), "arc" (degrees), "wave" (hundredths of an em), "jitter" (percent of `JITTER_FULL`), "filter" (a
    key of `FILTER_WORDS`: the first filter, "" none), "strength" (percent) and "angle" (degrees)."""
    e = _effects(code)
    rims = [(s.colour, int(round(s.width * 100))) for s in e.strokes[:RIMS]]
    rims += [("", 0)] * (RIMS - len(rims))
    shadow = e.shadow
    offset = int(round(max(abs(shadow.dx), abs(shadow.dy)) * 100)) if shadow is not None else 6
    j = e.jitter
    level = max(j.shift / JITTER_FULL.shift, j.rotate / JITTER_FULL.rotate, j.scale / JITTER_FULL.scale)
    first = e.filters[0] if e.filters else None
    return {"rims": tuple(rims), "shadow": shadow is not None,
            "offset": int(_clamp(offset, SHADOW_OFFSETS, 6)), "fill": e.paint.kind,
            "arc": int(round(e.warp.arc)), "wave": int(round(e.warp.wave * 100)),
            "jitter": int(round(_clamp(level * 100, JITTERS))), "filter": first.kind if first is not None else "",
            "strength": int(round(first.strength * 100)) if first is not None else 50,
            "angle": int(round(first.angle)) if first is not None else 0}


def adjusted(code: str, knob: str, value: Any) -> str:
    """The effects *code* with one adjustment of the editor's set to *value* (as `knobs_of` names and measures
    them; a rim's "rim1_colour" .. "rim3_width"), everything else of them as it was; the code as a style keeps it
    (`annotations.effects_code`, "" when nothing is left). Values out of bounds are brought within them; the value
    the editor shows already changes nothing (a box set to what it showed: the settings' own numbers kept)."""
    if _shown(knobs_of(code), knob) == value:
        return effects_code(code) if code else ""
    e = _effects(code)
    if knob.startswith("rim") and knob[3:4].isdigit():
        e = _rim(e, int(knob[3]) - 1, knob[5:], value)
    elif knob == "shadow":
        e = replace(e, shadow=(e.shadow or Shadow()) if value else None)
    elif knob == "offset":
        o = _clamp(value, SHADOW_OFFSETS, 6) / 100.0
        s = e.shadow or Shadow()
        size = max(abs(s.dx), abs(s.dy))
        dx, dy = (s.dx / size * o, s.dy / size * o) if size > 0 else (o, o)
        e = replace(e, shadow=replace(s, dx=dx, dy=dy))
    elif knob == "fill":
        e = replace(e, paint=replace(e.paint, kind=value if value in PAINTS else "solid"))
    elif knob == "arc":
        e = replace(e, warp=replace(e.warp, arc=_clamp(value, ARCS)))
    elif knob == "wave":
        e = replace(e, warp=replace(e.warp, wave=_clamp(value, WAVES) / 100.0))
    elif knob == "jitter":
        e = replace(e, jitter=_jitter(e.jitter, _clamp(value, JITTERS) / 100.0))
    elif knob in ("filter", "strength", "angle"):
        e = _filter(e, knob, value)
    return effects_code(e.to_json())


def _shown(knobs: dict[str, Any], knob: str) -> Any:
    """What the editor shows for *knob* (a rim's colour or width out of "rims"), None for one it does not show."""
    if knob[:3] == "rim" and knob[3:4] in ("1", "2", "3") and knob[5:] in ("colour", "width"):
        return knobs["rims"][int(knob[3]) - 1][0 if knob[5:] == "colour" else 1]
    return knobs.get(knob)


def _rim(e: Effects, index: int, part: str, value: Any) -> Effects:
    """Rim *index* (outermost first) given a colour code or a width in hundredths of an em (0: taken away); one
    given a colour where there is none is added outside the others at `RIM_WIDTH`."""
    if not 0 <= index < RIMS:
        return e
    strokes = list(e.strokes)
    there = index < len(strokes)
    if part == "width":
        width = _clamp(value, RIM_WIDTHS)
        if width <= 0:
            return replace(e, strokes=tuple(strokes[:index] + strokes[index + 1:])) if there else e
        w = _clamp(width / 100.0, RANGES["Stroke.width"])
        if there:
            strokes[index] = replace(strokes[index], width=w)
        else:
            strokes.append(Stroke(width=w))
    elif part == "colour":
        colour = value if isinstance(value, str) else ""
        if there:
            strokes[index] = replace(strokes[index], colour=colour)
        else:
            strokes.append(Stroke(colour=colour, width=RIM_WIDTH / 100.0))
    return replace(e, strokes=tuple(strokes))


def _jitter(j: Jitter, level: float) -> Jitter:
    """The jitter at *level* (0 to 1 of `JITTER_FULL`), in the proportions the settings had (a preset's), else in
    `JITTER_FULL`'s."""
    now = max(j.shift / JITTER_FULL.shift, j.rotate / JITTER_FULL.rotate, j.scale / JITTER_FULL.scale)
    base = Jitter(j.shift / now, j.rotate / now, j.scale / now) if now > 0 else JITTER_FULL
    return Jitter(shift=_clamp(base.shift * level, RANGES["Jitter.shift"]),
                  rotate=_clamp(base.rotate * level, RANGES["Jitter.rotate"]),
                  scale=_clamp(base.scale * level, RANGES["Jitter.scale"]))


def _filter(e: Effects, knob: str, value: Any) -> Effects:
    """The first filter's kind ("": taken away, the others kept), strength (percent) or direction (degrees)."""
    filters = list(e.filters)
    if knob == "filter":
        kind = value if value in FILTERS else ""
        if not kind:
            return replace(e, filters=tuple(filters[1:]))
        if filters:
            filters[0] = replace(filters[0], kind=kind)
        else:
            filters.append(Filter(kind=kind))
    elif filters:
        if knob == "strength":
            filters[0] = replace(filters[0], strength=_clamp(value, STRENGTHS, 50) / 100.0)
        else:
            filters[0] = replace(filters[0], angle=_clamp(value, ANGLES))
    return replace(e, filters=tuple(filters))


# ------------------------------------------------------------------ one letter moved alone
def line_letters(text: str, stacked: bool = False, uppercase: bool = False) -> list[str]:
    """The letters of the line *text* (a region's translation) in the order the effects number them
    (`render.effects.Letter.index`, given in `render.effects.glyphs._pieces`), each as it is drawn alone - the
    renderer's own steps on the text as the typesetter hands it over (`typeset.letter_text`): the text without the
    spaces round it, in capitals with *uppercase* (the setting, for Latin, Greek and Cyrillic: `fonts.script_of`), then

    * across (any direction but stacked): line by line as the text breaks them, each line as the layout joins its words
      (`typeset._units`: one space between two words, none in Chinese and Japanese) and as it is drawn
      (`typeset.display_form`: Hebrew and Arabic turned to run left to right, Arabic's letters joined), its stressed
      words' markers left out (`lettering.split_runs`), cut into characters as letter spacing cuts them
      (`lettering.clusters`: a character with the marks that combine with it, a zero-width joiner and what it joins, a
      variation selector; a conjunct where the script is shaped) - so neither grapheme clusters nor code points -,
      spaces not counted;
    * stacked (*stacked*): cell by cell in reading order, a cell per code point (`vertical.stack_cells`: markers left
      out, "..." one ellipsis, a combining mark or a joiner a cell of its own), spaces not counted;

    a character that is no space counts wherever it stands alone (a zero-width non-joiner, a direction mark: the fonts
    tried draw a sign or a box for one). What only the drawing knows is not here: a hyphen the layout adds where it
    breaks a word at the end of a line (Latin, Greek and Cyrillic only, where a word does not fit) is a letter of the
    drawing; a line of Hebrew or Arabic that the layout breaks in two is numbered as its two lines are drawn, each
    left to right; a character the font has no glyph for is left out of the drawing (`fonts.drawable`), and one it
    draws as nothing at all (a word joiner in some fonts) gets no number there. The text as typed, without those, has
    the drawing's letters (tests/test_drawn_lettering.py compares the two through the typesetter)."""
    text = text.strip()
    if not text:
        return []
    script = script_of(text)
    if uppercase and script == "lgc":
        text = text.upper()
    if stacked:
        return [ch for column in stack_cells(text) for ch in column if not ch.isspace()]
    out: list[str] = []
    for para in text.replace("\r", "").split("\n"):
        if script == "thai":  # (its words joined, a run of spaces one: `breaks.thai_words`)
            line = re.sub(" +", " ", para).strip(" ")
        elif script in NO_SPACE_SCRIPTS:
            line = para.replace(" ", "")
        else:
            line = " ".join(para.split())
        for run, _stressed in split_runs(display_form(line, script)):
            out += [piece for _start, piece in clusters(run) if not piece.isspace()]
    return out


def shown_letter(letter: str) -> str:
    """*letter* as the editor names it: a mark drawn alone on a dotted circle (U+25CC), as type specimens show one."""
    if letter and unicodedata.category(letter[0]) in ("Mn", "Mc", "Me"):
        return "◌" + letter
    return letter


def letter_of(code: str, index: int) -> Letter | None:
    """The own adjustment of the letter *index* in the effects *code* (None: it has none)."""
    return next((a for a in _effects(code).letters if a.index == index), None)


def _with_letter(e: Effects, letter: Letter) -> str:
    """The effects *e* with *letter* in place of the letter of its index (none where it changes nothing), as a code."""
    kept = [a for a in e.letters if a.index != letter.index]
    if letter != Letter(letter.index):
        kept.append(letter)
    return effects_code(replace(e, letters=tuple(sorted(kept, key=lambda a: a.index))).to_json())


def nudged(code: str, index: int, dx: float = 0.0, dy: float = 0.0, rotate: float = 0.0, grow: float = 0.0) -> str:
    """The effects *code* with the letter *index* moved *dx* em right and *dy* em down, turned *rotate* degrees
    counter-clockwise and *grow* added to its size (its width's and its height's scale), on top of its own adjustment,
    each within its bounds (`RANGES`, "Letter.*"); an adjustment that comes back to none is left out. A letter past the
    most the settings keep (`MAX_LETTERS`) changes nothing."""
    if not 0 <= index < MAX_LETTERS:
        return effects_code(code) if code else ""
    e = _effects(code)
    a = letter_of(code, index) or Letter(index)

    def step(value: float, by: float, name: str) -> float:
        return round(_clamp(value + by, RANGES[f"Letter.{name}"]), 4)

    return _with_letter(e, Letter(index, dx=step(a.dx, dx, "dx"), dy=step(a.dy, dy, "dy"),
                                  rotate=step(a.rotate, rotate, "rotate"), sx=step(a.sx, grow, "sx"),
                                  sy=step(a.sy, grow, "sy")))


def letter_reset(code: str, index: int) -> str:
    """The effects *code* without the letter *index*'s own adjustment."""
    return _with_letter(_effects(code), Letter(index)) if code else ""


def letters_reset(code: str) -> str:
    """The effects *code* without any letter's own adjustment."""
    return effects_code(replace(_effects(code), letters=()).to_json()) if code else ""


def moved_letters(code: str) -> frozenset[int]:
    """The numbers of the letters that have an own adjustment in the effects *code*."""
    return frozenset(a.index for a in _effects(code).letters) if code else frozenset()


def _found_again(before: Sequence[str], after: Sequence[str]) -> dict[int, int]:
    """Each letter of *before* found among *after* (the longest runs the two have in common,
    `difflib.SequenceMatcher`), by its number then and now."""
    found: dict[int, int] = {}
    for a, b, n in difflib.SequenceMatcher(None, list(before), list(after), autojunk=False).get_matching_blocks():
        found.update((a + k, b + k) for k in range(n))
    return found


def letters_followed(code: str, before: Sequence[str], after: Sequence[str]) -> str:
    """The effects *code*, whose letters' own adjustments were set on the letters *before* (`line_letters`), on the
    letters *after* a change of the text or of its direction: each letter found again keeps its adjustment at its new
    number (`_found_again`); one that is no longer there loses it, as does a number past *before*'s letters."""
    e = _effects(code)
    if not e.letters or list(before) == list(after):
        return effects_code(code) if code else ""
    found = _found_again(before, after)
    kept = tuple(replace(x, index=found[x.index]) for x in e.letters
                 if x.index in found and found[x.index] < MAX_LETTERS)
    return effects_code(replace(e, letters=kept).to_json())


def letter_followed(before: Sequence[str], after: Sequence[str], index: int) -> int:
    """The number the letter *index* of *before* has among *after* (`_found_again`); where it is no longer there, the
    number of the letter now in its place (the last one at most, 0 for none)."""
    if list(before) == list(after):
        return index
    found = _found_again(before, after)
    if index in found:
        return found[index]
    nearest = max((b for a, b in found.items() if a < index), default=-1) + 1
    return min(nearest, max(len(after) - 1, 0))
