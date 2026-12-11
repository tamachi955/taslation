"""What the region editor sets for drawn lettering re-lettered as a text object (a sound effect, lettering outside the
balloons), window-free: how its original lettering is erased (`RegionStyle.erase`: Automatic, Flat colour, Redraw the
picture, Leave as drawn; the hole made wider or narrower, `widened`) and the lettering effects it is set with
(`RegionStyle.effects`, the `render.effects` settings): a named starting point (`render.effects.PRESETS`, `preset_of`,
`preset_effects`) and the few adjustments the editor's Adjust... shows (`knobs_of`, `adjusted`): up to three rims, a
shadow and its offset, the fill, the arc and the wave, the jitter, one filter with its strength and direction, and
another variation of the same settings (`another_variation`, the seed). Each adjustment changes what it names and
nothing else of the settings, so a preset adjusted keeps the rest of its look; the numbers the editor's boxes show
are whole numbers (hundredths of an em, degrees, percent). The words are the editor's, translated in
`locales.features.drawn_lettering`; the tests are tests/test_drawn_lettering.py."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from .annotations import ERASE_GROWS, ERASE_METHODS, RegionStyle, effects_code, effects_of
from .render.effects import PRESETS, Effects, Filter, Jitter, Shadow, Stroke
from .render.effects.settings import FILTERS, PAINTS, RANGES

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

