"""The settings of a region's lettering effects: plain frozen dataclasses, written as JSON and read back checked.

`Effects` is what a region's style will carry and what a file of translations will hold (files made by other people):
`from_json` reads anything - a value that is not a number, NaN, infinity, a bool where a number belongs, a colour that
is none, a kind it does not know, a list where an object belongs - and gives settings within the ranges written here,
every number brought within its bounds (`RANGES`), every list cut to its most (`MAX_STROKES`, `MAX_FILTERS`,
`MAX_LETTERS`, `MAX_STOPS`), keys it does not know ignored. `to_json` writes only what differs from the defaults, each
number rounded to `DIGITS` places, so that reading what it wrote gives the same settings (`from_json(e.to_json()) ==
e` for settings that came from `from_json` or `checked`). `Effects()` is no effect at all (`plain`): the lettering
drawn as without any.

Every length is a fraction of the lettering's size (em: the font size the layout chose) or of the region's box (the
text-on-a-path curve), never pixels, so that the same settings give the same look at any page size (at small sizes
in a lighter form of it: `sizing`). Angles are degrees
counter-clockwise as seen (0 points right, 90 up), and a direction (a gradient's, a screentone's, the extrude's, a
filter's, the shadow's offset) is the page's whatever way the lettering runs; the warp's arc and wave follow the
lettering (a stacked lettering's down its columns), and a path's points are shares of the region's box, the letters
read along it from its first point (a stacked lettering's along it turned a quarter clockwise in the box, as the arc). A slanted region's lettering is drawn upright and turned with its frame, the
effects with it. Colours are a style's codes (`annotations.ink_code`): "" automatic (the region's text colour for the
paint, its outline colour for a stroke), "black", "white" or "#rrggbb".
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, fields, replace
from typing import Any

SCHEMA = 1  # the version the JSON is written as ("v"); a reader of this version reads a later one's known keys
DIGITS = 4  # decimal places a number is written and read with

MAX_STROKES = 4  # outlines in the stack
MAX_FILTERS = 6  # filters on the letter shapes
MAX_LETTERS = 256  # per-letter adjustments kept (entries past it, and indexes from it on, are dropped)
MAX_STOPS = 4  # stops of a gradient (2 at least)

PAINTS = ("solid", "gradient", "tone", "lines", "hatch")
JOINS = ("round", "miter")
FILTERS = ("dry-brush", "rough", "speed", "shake", "cracks", "contrast")

# the bounds of every number, by "Class.field" (what `from_json` brings a number within)
RANGES: dict[str, tuple[float, float]] = {
    "Effects.seed": (0, 2 ** 31 - 1),
    "Effects.baseline": (-1.0, 1.0),  # em: the baseline wave's amplitude (positive: the first crest rises)
    "Effects.baseline_length": (0.5, 20.0),  # em: its wavelength
    "Effects.ramp": (0.25, 4.0),  # the last letter's size over the first's (1: none)
    "Paint.angle": (-180.0, 180.0),
    "Paint.pitch": (0.03, 1.0),  # em: from a dot (a line) to the next
    "Paint.density": (0.05, 0.95),  # the share of the area the dots (lines) cover
    "Paint.opacity": (0.0, 1.0),
    "Stop.at": (0.0, 1.0),
    "Stroke.width": (0.005, 0.5),  # em: the ring's own width
    "Stroke.opacity": (0.0, 1.0),
    "Shadow.dx": (-1.0, 1.0),  # em, right
    "Shadow.dy": (-1.0, 1.0),  # em, down
    "Shadow.blur": (0.0, 0.5),  # em: the Gaussian's sigma
    "Shadow.opacity": (0.0, 1.0),
    "Extrude.depth": (0.0, 1.0),  # em
    "Extrude.angle": (-180.0, 180.0),  # the direction it goes back in
    "Extrude.opacity": (0.0, 1.0),
    "Glow.size": (0.0, 0.5),  # em: how far it reaches before its blur
    "Glow.blur": (0.0, 0.5),  # em
    "Glow.opacity": (0.0, 1.0),
    "Letter.index": (0, MAX_LETTERS - 1),
    "Letter.dx": (-2.0, 2.0),  # em
    "Letter.dy": (-2.0, 2.0),  # em, down
    "Letter.rotate": (-180.0, 180.0),
    "Letter.sx": (0.2, 5.0),
    "Letter.sy": (0.2, 5.0),
    "Jitter.shift": (0.0, 0.5),  # em, the most a letter is moved either way
    "Jitter.rotate": (0.0, 45.0),  # degrees, the most a letter is turned either way
    "Jitter.scale": (0.0, 0.5),  # the most a letter's size changes, as a share
    "Warp.arc": (-180.0, 180.0),  # degrees the lettering bends through over its width (positive: arched up)
    "Warp.wave": (-0.5, 0.5),  # em: a wave across the lettering's length
    "Warp.wavelength": (0.5, 20.0),  # em
    "Warp.bulge": (-1.0, 1.0),  # positive swells the middle, negative pinches it
    "Warp.shear": (-1.0, 1.0),  # the tangent of the lean (positive leans right)
    "Warp.corners": (-0.5, 0.5),  # each corner moved by this share of the lettering's width (height)
    "Warp.path": (-0.5, 1.5),  # a Bezier point as a share of the region's box
    "Filter.strength": (0.0, 1.0),
    "Filter.scale": (0.02, 2.0),  # em
    "Filter.angle": (-180.0, 180.0),
    "Filter.spatter": (0.0, 1.0),
}

INK_NAMES = ("black", "white")


def colour_code(value: Any) -> str:
    """*value* as a colour code the settings keep (as `annotations.ink_code`): "", "black", "white" or "#rrggbb" in
    lower case; anything else is automatic ("")."""
    if not isinstance(value, str) or len(value) > 16:
        return ""
    code = value.strip().lower()
    if code in INK_NAMES:
        return code
    if len(code) == 7 and code[0] == "#" and all(c in "0123456789abcdef" for c in code[1:]):
        return code
    return ""


def colour_rgb(code: str) -> tuple[int, int, int] | None:
    """The colour a code names; None for the automatic one ("")."""
    code = colour_code(code)
    if code == "black":
        return (0, 0, 0)
    if code == "white":
        return (255, 255, 255)
    if code:
        return int(code[1:3], 16), int(code[3:5], 16), int(code[5:7], 16)
    return None


def _number(value: Any) -> float | None:
    """*value* as a finite number, or None (a bool is not a number here)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        out = float(value)
    except (OverflowError, ValueError):  # (an int too large for a float)
        return None
    return out if math.isfinite(out) else None


def _num(value: Any, name: str, default: float) -> float:
    """*value* as a number within the bounds of *name* (`RANGES`), rounded to `DIGITS` places; *default* where it is
    none. An angle is brought into [-180, 180) by turns, not cut."""
    got = _number(value)
    if got is None:
        return default
    lo, hi = RANGES[name]
    if name.endswith(".angle"):  # (a direction turns round, into [-180, 180); a turn or a bend is cut)
        got = round((min(max(got, -1e9), 1e9) + 180.0) % 360.0 - 180.0, DIGITS)
        return got - 360.0 if got >= 180.0 else got
    return round(min(max(got, lo), hi), DIGITS)


def _int(value: Any, name: str, default: int) -> int:
    got = _number(value)
    if got is None:
        return default
    lo, hi = RANGES[name]
    return int(min(max(math.floor(got), lo), hi))


def _choice(value: Any, choices: tuple[str, ...], default: str) -> str:
    return value if isinstance(value, str) and value in choices else default


def _items(value: Any, most: int) -> list[Any]:
    """The first *most* items of a list (anything else: none)."""
    if not isinstance(value, (list, tuple)):
        return []
    return list(value[:most])


def _put(d: dict[str, Any], key: str, value: Any, default: Any) -> None:
    if value != default:
        d[key] = value


def _plain_json(obj: Any) -> dict[str, Any]:
    """The fields of a flat settings dataclass that differ from its defaults (numbers rounded)."""
    d: dict[str, Any] = {}
    blank = type(obj)() if type(obj) is not Letter else Letter(0)
    for f in fields(obj):
        value = getattr(obj, f.name)
        if isinstance(value, float):
            value = round(value, DIGITS) if math.isfinite(value) else value
        _put(d, f.name, value, getattr(blank, f.name))
    return d


@dataclass(frozen=True)
class Stop:
    """A stop of a gradient: where along it (0 its start, 1 its end) and its colour."""

    at: float = 0.0
    colour: str = "black"

    def to_json(self) -> list[Any]:
        return [round(self.at, DIGITS), self.colour]

    @classmethod
    def from_json(cls, d: Any) -> "Stop | None":
        if isinstance(d, dict):
            at, colour = d.get("at"), d.get("colour")
        elif isinstance(d, (list, tuple)) and len(d) == 2:
            at, colour = d
        else:
            return None
        code = colour_code(colour)
        if not code or _number(at) is None:
            return None
        return cls(_num(at, "Stop.at", 0.0), code)


@dataclass(frozen=True)
class Paint:
    """What fills the letters: a *kind* of `PAINTS` - one *colour* ("" the region's text colour), a linear gradient
    through its *stops* (2 to `MAX_STOPS`, in the direction *angle*: from the first stop to the last), a screentone
    of dots of *colour* (*pitch* em from one to the next, the screen turned by *angle*, covering *density* of the
    area), lines along *angle* or a hatch of lines both ways (the same *pitch* and *density*); between the dots or the
    lines *ground* ("" nothing: what lies under the lettering shows). *opacity* of the whole fill."""

    kind: str = "solid"
    colour: str = ""
    stops: tuple[Stop, ...] = ()
    angle: float = -90.0
    pitch: float = 0.12
    density: float = 0.5
    ground: str = ""
    opacity: float = 1.0

    def to_json(self) -> dict[str, Any]:
        d = _plain_json(replace(self, stops=()))
        if self.stops:
            d["stops"] = [s.to_json() for s in self.stops]
        return d

    @classmethod
    def from_json(cls, d: Any) -> "Paint":
        if not isinstance(d, dict):
            return cls()
        stops = tuple(sorted((s for s in (Stop.from_json(x) for x in _items(d.get("stops"), MAX_STOPS)) if s),
                             key=lambda s: s.at))
        return cls(kind=_choice(d.get("kind"), PAINTS, "solid"), colour=colour_code(d.get("colour")),
                   stops=stops if len(stops) >= 2 else (), angle=_num(d.get("angle"), "Paint.angle", -90.0),
                   pitch=_num(d.get("pitch"), "Paint.pitch", 0.12),
                   density=_num(d.get("density"), "Paint.density", 0.5), ground=colour_code(d.get("ground")),
                   opacity=_num(d.get("opacity"), "Paint.opacity", 1.0))


@dataclass(frozen=True)
class Stroke:
    """One outline of the stack: a ring *width* em wide round what lies inside it (the letters, or the rings inside
    this one), in *colour* ("" the region's outline colour: the opposite of the text's unless the style sets one),
    its corners *join*ed round or mitred, at *opacity*."""

    colour: str = ""
    width: float = 0.08
    join: str = "round"
    opacity: float = 1.0

    def to_json(self) -> dict[str, Any]:
        return _plain_json(self)

    @classmethod
    def from_json(cls, d: Any) -> "Stroke | None":
        if not isinstance(d, dict):
            return None
        return cls(colour=colour_code(d.get("colour")), width=_num(d.get("width"), "Stroke.width", 0.08),
                   join=_choice(d.get("join"), JOINS, "round"),
                   opacity=_num(d.get("opacity"), "Stroke.opacity", 1.0))


@dataclass(frozen=True)
class Shadow:
    """A drop shadow of the whole lettering (rings included): moved *dx*, *dy* em, blurred by *blur* em (0: hard),
    in *colour* at *opacity*."""

    dx: float = 0.06
    dy: float = 0.06
    blur: float = 0.0
    colour: str = "black"
    opacity: float = 0.5

    def to_json(self) -> dict[str, Any]:
        return _plain_json(self)

    @classmethod
    def from_json(cls, d: Any) -> "Shadow | None":
        if not isinstance(d, dict):
            return None
        return cls(dx=_num(d.get("dx"), "Shadow.dx", 0.06), dy=_num(d.get("dy"), "Shadow.dy", 0.06),
                   blur=_num(d.get("blur"), "Shadow.blur", 0.0), colour=colour_code(d.get("colour")) or "black",
                   opacity=_num(d.get("opacity"), "Shadow.opacity", 0.5))


@dataclass(frozen=True)
class Extrude:
    """A hard drop: the whole lettering repeated *depth* em back in the direction *angle*, a solid block of *colour*
    at *opacity* behind it."""

    depth: float = 0.12
    angle: float = -45.0
    colour: str = "black"
    opacity: float = 1.0

    def to_json(self) -> dict[str, Any]:
        return _plain_json(self)

    @classmethod
    def from_json(cls, d: Any) -> "Extrude | None":
        if not isinstance(d, dict):
            return None
        return cls(depth=_num(d.get("depth"), "Extrude.depth", 0.12),
                   angle=_num(d.get("angle"), "Extrude.angle", -45.0), colour=colour_code(d.get("colour")) or "black",
                   opacity=_num(d.get("opacity"), "Extrude.opacity", 1.0))


@dataclass(frozen=True)
class Glow:
    """An outer glow: the whole lettering grown by *size* em and blurred by *blur* em, in *colour* at *opacity*."""

    size: float = 0.08
    blur: float = 0.08
    colour: str = "white"
    opacity: float = 0.9

    def to_json(self) -> dict[str, Any]:
        return _plain_json(self)

    @classmethod
    def from_json(cls, d: Any) -> "Glow | None":
        if not isinstance(d, dict):
            return None
        return cls(size=_num(d.get("size"), "Glow.size", 0.08), blur=_num(d.get("blur"), "Glow.blur", 0.08),
                   colour=colour_code(d.get("colour")) or "white",
                   opacity=_num(d.get("opacity"), "Glow.opacity", 0.9))


@dataclass(frozen=True)
class Letter:
    """One letter's own adjustment, by its *index* (the letters counted as drawn, line by line, left to right, spaces
    not counted; for stacked lettering cell by cell in reading order): moved *dx* right and *dy* down (em), turned
    *rotate* degrees counter-clockwise and scaled *sx*, *sy* about its middle. The rest of the lettering stays."""

    index: int
    dx: float = 0.0
    dy: float = 0.0
    rotate: float = 0.0
    sx: float = 1.0
    sy: float = 1.0

    def to_json(self) -> dict[str, Any]:
        d = _plain_json(self)
        d["index"] = self.index
        return d

    @classmethod
    def from_json(cls, d: Any) -> "Letter | None":
        if not isinstance(d, dict) or _number(d.get("index")) is None:
            return None
        index = _number(d.get("index"))
        if index is None or index < 0 or index >= MAX_LETTERS:
            return None
        return cls(index=int(index), dx=_num(d.get("dx"), "Letter.dx", 0.0), dy=_num(d.get("dy"), "Letter.dy", 0.0),
                   rotate=_num(d.get("rotate"), "Letter.rotate", 0.0), sx=_num(d.get("sx"), "Letter.sx", 1.0),
                   sy=_num(d.get("sy"), "Letter.sy", 1.0))


@dataclass(frozen=True)
class Jitter:
    """Per-letter adjustments made up from the seed: each letter moved up to *shift* em either way across and along,
    turned up to *rotate* degrees either way and scaled by up to *scale* either way."""

    shift: float = 0.0
    rotate: float = 0.0
    scale: float = 0.0

    @property
    def active(self) -> bool:
        return bool(self.shift or self.rotate or self.scale)

    def to_json(self) -> dict[str, Any]:
        return _plain_json(self)

    @classmethod
    def from_json(cls, d: Any) -> "Jitter":
        if not isinstance(d, dict):
            return cls()
        return cls(shift=_num(d.get("shift"), "Jitter.shift", 0.0), rotate=_num(d.get("rotate"), "Jitter.rotate", 0.0),
                   scale=_num(d.get("scale"), "Jitter.scale", 0.0))


@dataclass(frozen=True)
class Warp:
    """The whole lettering bent: an *arc* (degrees it bends through over its width; positive arches it up, its middle
    risen by half the arc's height and its ends sunk by as much), a *wave* across its length (*wave* em high, every
    *wavelength* em), a *bulge* (positive swells its middle, negative pinches it), a *shear* (the lean's tangent;
    positive leans right) and a perspective: its four *corners* (top left, top right, bottom right, bottom left; x and
    y each) moved by a share of its width and height; or set along a *path*, a cubic Bezier through four points (x, y
    each) as shares of the region's box, each letter upright to the curve, the lettering centred on it. A path is drawn
    for lettering across: stacked lettering follows it turned a quarter clockwise in the box (the point (x, y) at
    (1 - y, x)), as its arc and wave are turned, so that a column runs down the curve with its letters upright."""

    arc: float = 0.0
    wave: float = 0.0
    wavelength: float = 3.0
    bulge: float = 0.0
    shear: float = 0.0
    corners: tuple[float, ...] = ()
    path: tuple[float, ...] = ()

    @property
    def active(self) -> bool:
        return self != Warp() and (bool(self.arc or self.wave or self.bulge or self.shear) or any(self.corners)
                                   or bool(self.path))

    def to_json(self) -> dict[str, Any]:
        d = _plain_json(replace(self, corners=(), path=()))
        if any(self.corners):
            d["corners"] = [round(v, DIGITS) for v in self.corners]
        if self.path:
            d["path"] = [round(v, DIGITS) for v in self.path]
        return d

    @classmethod
    def from_json(cls, d: Any) -> "Warp":
        if not isinstance(d, dict):
            return cls()

        def eight(value: Any, name: str) -> tuple[float, ...]:
            got = _items(value, 9)
            if len(got) != 8 or any(_number(v) is None for v in got):
                return ()
            return tuple(_num(v, name, 0.0) for v in got)

        corners = eight(d.get("corners"), "Warp.corners")
        return cls(arc=_num(d.get("arc"), "Warp.arc", 0.0), wave=_num(d.get("wave"), "Warp.wave", 0.0),
                   wavelength=_num(d.get("wavelength"), "Warp.wavelength", 3.0),
                   bulge=_num(d.get("bulge"), "Warp.bulge", 0.0), shear=_num(d.get("shear"), "Warp.shear", 0.0),
                   corners=corners if any(corners) else (), path=eight(d.get("path"), "Warp.path"))


@dataclass(frozen=True)
class Filter:
    """A filter on the letter shapes, of a *kind* of `FILTERS`, with its *strength* (0 to 1), its *scale* (em: the
    size of its detail) and the direction it goes in (*angle*, where it has one) - each made up from the seed:
    "dry-brush" streaks along *angle* knocked out of the fill, more towards the end the brush runs to; "rough" the
    outline moved by noise of *scale*, with *spatter*: drops of ink beside it; "speed" tapered tails dragged towards
    *angle*, thinning to points; "shake" ghost outlines of the letters moved either way along *angle*; "cracks" cracks
    and chips knocked out of the lettering; "contrast" the strokes thick where they start and thin where they end,
    along *angle*."""

    kind: str = "rough"
    strength: float = 0.5
    scale: float = 0.1
    angle: float = 0.0
    spatter: float = 0.0

    def to_json(self) -> dict[str, Any]:
        d = _plain_json(self)
        d["kind"] = self.kind
        return d

    @classmethod
    def from_json(cls, d: Any) -> "Filter | None":
        if not isinstance(d, dict) or d.get("kind") not in FILTERS:
            return None
        return cls(kind=d["kind"], strength=_num(d.get("strength"), "Filter.strength", 0.5),
                   scale=_num(d.get("scale"), "Filter.scale", 0.1), angle=_num(d.get("angle"), "Filter.angle", 0.0),
                   spatter=_num(d.get("spatter"), "Filter.spatter", 0.0))


@dataclass(frozen=True)
class Effects:
    """A region's lettering effects (see the module): the *paint* of the letters, the *strokes* round them (outermost
    first), a *shadow*, an *extrude* and a *glow* behind them (None: none), each letter's own adjustment (*letters*),
    the *jitter* the seed makes up, a *baseline* wave (em high, every *baseline_length* em), a size *ramp* (the last
    letter's size over the first's), the *warp* of the whole lettering and the *filters* on its shapes, in their order.
    *seed* makes up everything random: the same seed, the same lettering. `Effects()` is none (`plain`)."""

    seed: int = 0
    paint: Paint = field(default_factory=Paint)
    strokes: tuple[Stroke, ...] = ()
    shadow: Shadow | None = None
    extrude: Extrude | None = None
    glow: Glow | None = None
    letters: tuple[Letter, ...] = ()
    jitter: Jitter = field(default_factory=Jitter)
    baseline: float = 0.0
    baseline_length: float = 4.0
    ramp: float = 1.0
    warp: Warp = field(default_factory=Warp)
    filters: tuple[Filter, ...] = ()

    @property
    def plain(self) -> bool:
        """No effect at all: the lettering drawn as without any (the seed, or a wavelength with no wave, alone
        changes nothing)."""
        return (self.paint == Paint() and not self.strokes and self.shadow is None and self.extrude is None
                and self.glow is None and not self.per_letter and not self.warp.active and not self.filters)

    @property
    def per_letter(self) -> bool:
        """Whether the letters are drawn one by one (an adjustment of their own, a jitter, a baseline wave, a size
        ramp or a path to follow)."""
        return bool(self.letters) or self.jitter.active or bool(self.baseline) or self.ramp != 1.0 \
            or bool(self.warp.path)

    def to_json(self) -> dict[str, Any]:
        """The settings as JSON, only what differs from the defaults (and the schema's version)."""
        d: dict[str, Any] = {"v": SCHEMA}
        if self.seed:
            d["seed"] = int(self.seed)
        for name in ("paint", "jitter", "warp"):
            part = getattr(self, name).to_json()
            if part:
                d[name] = part
        for name in ("shadow", "extrude", "glow"):
            part = getattr(self, name)
            if part is not None:
                d[name] = part.to_json()
        if self.strokes:
            d["strokes"] = [s.to_json() for s in self.strokes]
        if self.letters:
            d["letters"] = [s.to_json() for s in self.letters]
        if self.filters:
            d["filters"] = [s.to_json() for s in self.filters]
        for name, default in (("baseline", 0.0), ("baseline_length", 4.0), ("ramp", 1.0)):
            value = getattr(self, name)
            _put(d, name, round(value, DIGITS) if isinstance(value, float) and math.isfinite(value) else value,
                 default)
        return d

    @classmethod
    def from_json(cls, d: Any) -> "Effects":
        """The settings *d* describes, every value checked (see the module); anything that is not an object: none."""
        if not isinstance(d, dict):
            return cls()
        letters: dict[int, Letter] = {}
        for item in _items(d.get("letters"), MAX_LETTERS):
            got = Letter.from_json(item)
            if got is not None and got.index not in letters:
                letters[got.index] = got
        strokes = tuple(s for s in (Stroke.from_json(x) for x in _items(d.get("strokes"), MAX_STROKES)) if s)
        filters = tuple(f for f in (Filter.from_json(x) for x in _items(d.get("filters"), MAX_FILTERS)) if f)
        return cls(seed=_int(d.get("seed"), "Effects.seed", 0), paint=Paint.from_json(d.get("paint")),
                   strokes=strokes, shadow=Shadow.from_json(d.get("shadow")),
                   extrude=Extrude.from_json(d.get("extrude")), glow=Glow.from_json(d.get("glow")),
                   letters=tuple(letters[k] for k in sorted(letters)), jitter=Jitter.from_json(d.get("jitter")),
                   baseline=_num(d.get("baseline"), "Effects.baseline", 0.0),
                   baseline_length=_num(d.get("baseline_length"), "Effects.baseline_length", 4.0),
                   ramp=_num(d.get("ramp"), "Effects.ramp", 1.0), warp=Warp.from_json(d.get("warp")),
                   filters=filters)

    def checked(self) -> "Effects":
        """These settings brought within their bounds as a file's are (`from_json` of `to_json`): what the drawing
        uses, so that settings made in code with a value out of bounds draw as a file's would. Settings that cannot
        even be written are none."""
        try:
            return Effects.from_json(self.to_json())
        except Exception:  # (a field of the wrong type set in code)
            return Effects()
