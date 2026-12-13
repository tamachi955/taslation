"""The mangamod SVG profile: a layer file read as hostile input and turned into a `scene.Layer`, or refused.

A layer comes from someone else's file, so nothing of it is handed to anything else: the bytes are scanned before an
XML parser sees them (`_scan`), parsed by expat with every declaration handler refusing (`_parse`), and walked into
the package's own small scene (`_Builder`); every reference is resolved inside the file, every loop and every
amplification through use, patterns, clip paths and masks counted (`_link`). What can execute, load something, point
outside the file or change the drawing in a way the renderer does not follow is refused; what is inert metadata is
dropped unread and named in `Layer.dropped`.

The byte scan, before any parser: at most 2 MiB; UTF-8 only (a BOM is taken, NUL bytes - UTF-16 - and invalid UTF-8
refused); an XML declaration only at the very start and only with UTF-8; no other "<?" (processing instructions: a
style sheet link) and no "<!" that does not open a comment (DOCTYPE, entity and other declarations, CDATA), wherever
they stand, comments included. So entity expansion (billion laughs) and external entities never reach the parser,
which refuses them too.

The table of decisions (`ELEMENTS`, `PROPERTY_POLICY`, the attribute sets): see the package's docstring.
"""

from __future__ import annotations

import base64
import binascii
import io
import math
import re
import struct
import xml.parsers.expat as expat
from dataclasses import dataclass, field

import numpy as np

from . import geometry as geo
from .scene import (
    BLACK, CURRENT_COLOR, MAX_ABS, MAX_ATTRIBUTES, MAX_BYTES, MAX_DEPTH, MAX_ELEMENTS, MAX_IMAGE_BYTES,
    MAX_IMAGE_PIXELS, MAX_IMAGE_SIDE, MAX_INSTANCES, MAX_NESTING, MAX_NUMBERS, MAX_PATH_DATA, MAX_REFERENCES,
    MAX_VALUE, MIN_TILE, Align, ClipPath, Color, Gradient, Group, Image, Layer, Length, Mask, Node, Pattern, Ref,
    Refused, Shape, Use, Viewport,
)

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
XML_NS = "http://www.w3.org/XML/1998/namespace"
# Namespaces whose elements run or fetch something in some program that opens the file: refused, never dropped.
REFUSED_NAMESPACES = {
    "http://www.w3.org/1999/xhtml": "HTML (it can run scripts)",
    "http://www.w3.org/2001/XInclude": "XInclude (it loads files)",
    "http://www.w3.org/1999/XSL/Transform": "XSLT",
    "http://www.w3.org/2001/xml-events": "XML Events",
    "http://www.w3.org/1998/Math/MathML": "MathML (it can carry links)",
}

# --- elements ---------------------------------------------------------------------------------------------------------

SHAPES = frozenset({"path", "rect", "circle", "ellipse", "line", "polyline", "polygon"})
BUILT = SHAPES | {"svg", "g", "defs", "symbol", "use", "image", "linearGradient", "radialGradient", "stop", "pattern",
                  "clipPath", "mask"}
# inert: dropped with their attributes; what they hold is still checked (and dropped)
DROPPED_ELEMENTS = frozenset({"title", "desc", "metadata", "view", "marker"})
REFUSED_ELEMENTS = {
    "script": "a script",
    "foreignObject": "foreignObject (HTML or other content inside SVG)",
    "style": "a style sheet (use presentation attributes or style attributes)",
    "a": "a link",
    "switch": "conditional content (switch)",
    "cursor": "a cursor (it loads an image)",
    "color-profile": "a colour profile (it loads a file)",
    "discard": "animation",
    "filter": "a filter",
    **{name: "text (convert lettering to outlines)" for name in (
        "text", "tspan", "textPath", "tref", "altGlyph", "altGlyphDef", "altGlyphItem", "glyphRef", "flowRoot",
        "flowRegion", "flowPara", "flowSpan", "flowDiv")},
    **{name: "an SVG font" for name in (
        "font", "font-face", "font-face-src", "font-face-uri", "font-face-format", "font-face-name", "glyph",
        "missing-glyph", "hkern", "vkern")},
    **{name: "animation" for name in ("animate", "animateMotion", "animateTransform", "animateColor", "set", "mpath")},
    **{name: "a paint server outside the profile" for name in (
        "solidcolor", "solidColor", "hatch", "hatchpath", "meshgradient", "meshGradient", "meshrow", "meshpatch")},
}

# --- attributes -------------------------------------------------------------------------------------------------------

GEOMETRY = {
    "svg": {"x", "y", "width", "height", "viewBox", "preserveAspectRatio"},
    "symbol": {"x", "y", "width", "height", "viewBox", "preserveAspectRatio"},
    "g": set(), "defs": set(),
    "path": {"d"}, "rect": {"x", "y", "width", "height", "rx", "ry"}, "circle": {"cx", "cy", "r"},
    "ellipse": {"cx", "cy", "rx", "ry"}, "line": {"x1", "y1", "x2", "y2"}, "polyline": {"points"},
    "polygon": {"points"},
    "linearGradient": {"x1", "y1", "x2", "y2", "gradientUnits", "gradientTransform", "spreadMethod", "href"},
    "radialGradient": {"cx", "cy", "r", "fx", "fy", "gradientUnits", "gradientTransform", "spreadMethod", "href"},
    "stop": {"offset"},
    "pattern": {"x", "y", "width", "height", "patternUnits", "patternContentUnits", "patternTransform", "viewBox",
                "preserveAspectRatio", "href"},
    "clipPath": {"clipPathUnits"},
    "mask": {"x", "y", "width", "height", "maskUnits", "maskContentUnits"},
    "use": {"x", "y", "width", "height", "href"},
    "image": {"x", "y", "width", "height", "href", "preserveAspectRatio"},
}
TRANSFORMABLE = SHAPES | {"svg", "g", "defs", "use", "image", "clipPath"}
# inert attributes, dropped unread (data-* and aria-* too)
DROPPED_ATTRIBUTES = frozenset({
    "class", "lang", "tabindex", "focusable", "role", "version", "baseProfile", "contentScriptType",
    "contentStyleType", "zoomAndPan", "externalResourcesRequired", "requiredFeatures", "enable-background",
})
REFUSED_ATTRIBUTES = {
    "requiredExtensions": "conditional content (requiredExtensions)",
    "systemLanguage": "conditional content (systemLanguage)",
    "pathLength": "pathLength (author dash lengths in user units)",
    "fr": "a focal radius (fr) on a radial gradient",
    "refX": "refX/refY on a symbol", "refY": "refX/refY on a symbol",
}
X_LIKE = frozenset({"x", "cx", "x1", "x2", "width", "rx", "fx"})
Y_LIKE = frozenset({"y", "cy", "y1", "y2", "height", "ry", "fy"})

# --- properties (presentation attributes and the style attribute's declarations) --------------------------------------

INTERPRET, NEUTRAL, DROP = "interpret", "neutral", "drop"
INHERITED_FIELDS = {
    "fill": "fill", "fill-opacity": "fill_opacity", "fill-rule": "fill_rule", "stroke": "stroke",
    "stroke-opacity": "stroke_opacity", "stroke-width": "stroke_width", "stroke-linecap": "linecap",
    "stroke-linejoin": "linejoin", "stroke-miterlimit": "miterlimit", "stroke-dasharray": "dasharray",
    "stroke-dashoffset": "dashoffset", "clip-rule": "clip_rule", "color": "color", "visibility": "visible",
    "paint-order": "stroke_first",
}
NOT_INHERITED = frozenset({"opacity", "clip-path", "mask", "display", "overflow", "stop-color", "stop-opacity",
                           "mask-type"})
# accepted only at a value that changes nothing (anything else refuses: a filter, a marker, a blend)
NEUTRAL_VALUES = {
    "mix-blend-mode": {"normal"}, "isolation": {"auto", "isolate"}, "filter": {"none"}, "marker": {"none"},
    "marker-start": {"none"}, "marker-mid": {"none"}, "marker-end": {"none"}, "vector-effect": {"none"},
    "clip": {"auto"},
}
# rendering hints and properties of things the profile refuses (filters): dropped whatever their value
HINTS = frozenset({
    "shape-rendering", "color-rendering", "image-rendering", "text-rendering", "color-interpolation",
    "color-interpolation-filters", "enable-background", "solid-color", "solid-opacity", "flood-color", "flood-opacity",
    "lighting-color", "buffered-rendering", "pointer-events", "cursor",
})
# font and text properties: the profile has no text, so nothing ever looks a font up by them; Inkscape keeps them on
# every group its "object to path" made of lettering, so they are dropped unread rather than refused
FONT_AND_TEXT = frozenset({
    "font", "font-family", "font-size", "font-size-adjust", "font-stretch", "font-style", "font-variant",
    "font-weight", "font-feature-settings", "font-variation-settings", "font-kerning", "font-variant-ligatures",
    "font-variant-caps", "font-variant-numeric", "font-variant-east-asian", "font-variant-position",
    "font-variant-alternates", "line-height", "letter-spacing", "word-spacing", "text-anchor", "text-align",
    "text-align-last", "text-decoration", "text-decoration-line", "text-decoration-style", "text-decoration-color",
    "text-decoration-fill", "text-decoration-stroke", "text-indent", "text-transform", "text-orientation",
    "writing-mode", "direction", "unicode-bidi", "dominant-baseline", "alignment-baseline", "baseline-shift",
    "glyph-orientation-horizontal", "glyph-orientation-vertical", "kerning", "white-space", "inline-size",
    "shape-inside", "shape-subtract", "shape-padding", "shape-margin",
})


def property_policy(name: str) -> str | None:
    """INTERPRET, NEUTRAL, DROP or None (refused: not in the profile)."""
    if name in INHERITED_FIELDS or name in NOT_INHERITED:
        return INTERPRET
    if name in NEUTRAL_VALUES:
        return NEUTRAL
    if name in HINTS or name in FONT_AND_TEXT or name.startswith("-inkscape-"):
        return DROP
    return None


# --- values -----------------------------------------------------------------------------------------------------------

_NUM = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_NUM_FULL = re.compile(rf"\s*({_NUM})\s*\Z")
_NUM_ITEM = re.compile(rf"[\s,]*({_NUM})")
_SEPS = re.compile(r"[\s,]*\Z")
_LENGTH = re.compile(rf"\s*({_NUM})\s*([A-Za-z%]*)\s*\Z")
UNITS = {"": 1.0, "px": 1.0, "in": 96.0, "cm": 96.0 / 2.54, "mm": 96.0 / 25.4, "pt": 4.0 / 3.0, "pc": 16.0,
         "q": 96.0 / 101.6}
NAMED_COLORS = {
    "black": "000000", "silver": "c0c0c0", "gray": "808080", "white": "ffffff", "maroon": "800000", "red": "ff0000",
    "purple": "800080", "fuchsia": "ff00ff", "green": "008000", "lime": "00ff00", "olive": "808000",
    "yellow": "ffff00", "navy": "000080", "blue": "0000ff", "teal": "008080", "aqua": "00ffff", "orange": "ffa500",
}
_URL = re.compile(r"""\s*url\(\s*(['"]?)#([^\s'"()]+)\1\s*\)\s*(.*)\Z""", re.S | re.I)
_ID_REF = re.compile(r"""\s*#([^\s'"()#]+)\s*\Z""")
_TRANSFORM = re.compile(r"\s*,?\s*(matrix|translate|scale|rotate|skewX|skewY)\s*\(([^()]*)\)\s*")
_RGB = re.compile(r"\s*(rgba?)\(([^()]*)\)\s*\Z", re.I)
_HEX = re.compile(r"\s*#([0-9a-fA-F]{3,8})\s*\Z")
_DECL_NAME = re.compile(r"-?[a-z_][a-z0-9_-]*\Z")
_UNSAFE = re.compile(r"[\\{}<>@]|/\*|expression\s*\(|javascript:", re.I)
PNG_PREFIX = "data:image/png;base64,"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def number(text: str, what: str = "a number") -> float:
    m = _NUM_FULL.match(text)
    if not m:
        raise Refused(f"{what} is not a number: {text[:40]!r}")
    return _bounded(float(m.group(1)), what)


def _bounded(v: float, what: str) -> float:
    if not math.isfinite(v) or abs(v) > MAX_ABS:
        raise Refused(f"{what} is out of bounds: {v!r}")
    return v


def numbers(text: str, what: str) -> list[float]:
    """A list of numbers separated by whitespace and commas."""
    out, pos = [], 0
    for m in _NUM_ITEM.finditer(text):
        if m.start() != pos:
            break
        out.append(m.group(1))
        pos = m.end()
    if not _SEPS.match(text, pos):
        raise Refused(f"{what} is not a list of numbers")
    vals = [float(s) for s in out]
    for v in vals:
        _bounded(v, what)
    return vals


def length(text: str, what: str, percent: bool = True) -> Length:
    m = _LENGTH.match(text)
    if not m:
        raise Refused(f"{what} is not a length: {text[:40]!r}")
    v = _bounded(float(m.group(1)), what)
    unit = m.group(2).lower()
    if unit == "%":
        if not percent:
            raise Refused(f"{what} may not be a percentage")
        return Length(v, True)
    if unit not in UNITS:
        raise Refused(f"{what} has a unit outside the profile ({unit}: font- or screen-relative)")
    return Length(_bounded(v * UNITS[unit], what))


def color(text: str) -> Color | str:
    s = text.strip()
    low = s.lower()
    if low == "currentcolor":
        return CURRENT_COLOR
    if low in NAMED_COLORS:
        h = NAMED_COLORS[low]
        return Color(int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255)
    if low == "transparent":
        return Color(0.0, 0.0, 0.0, 0.0)
    m = _HEX.match(s)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) in (6, 8):
            vals = [int(h[i:i + 2], 16) / 255 for i in range(0, len(h), 2)]
            return Color(*vals)
    m = _RGB.match(s)
    if m:
        body = m.group(2)
        if "," in body:
            parts = [p.strip() for p in body.split(",")]
        else:
            main, _, alpha = body.partition("/")
            parts = main.split() + ([alpha.strip()] if alpha.strip() else [])
        if len(parts) in (3, 4):
            ch = [_channel(p) for p in parts[:3]]
            a = _alpha(parts[3]) if len(parts) == 4 else 1.0
            return Color(*ch, a)
    raise Refused(f"a colour outside the profile: {s[:40]!r}")


def _channel(p: str) -> float:
    if p.endswith("%"):
        return min(1.0, max(0.0, number(p[:-1], "a colour") / 100))
    return min(1.0, max(0.0, number(p, "a colour") / 255))


def _alpha(p: str) -> float:
    if p.endswith("%"):
        return min(1.0, max(0.0, number(p[:-1], "an opacity") / 100))
    return min(1.0, max(0.0, number(p, "an opacity")))


def opacity(text: str) -> float:
    return _alpha(text.strip())


def reference(text: str, what: str) -> tuple[str, str]:
    """url(#id) and what follows it; any other url() refuses (it would load something)."""
    m = _URL.match(text)
    if not m:
        raise Refused(f"{what} refers outside the file: {text[:60]!r}")
    return m.group(2), m.group(3).strip()


def paint(text: str):
    """None (none), a `Color`, CURRENT_COLOR or a `Ref`; "inherit" is returned as is."""
    s = text.strip()
    low = s.lower()
    if low == "none":
        return None
    if low == "inherit":
        return "inherit"
    if low in ("context-fill", "context-stroke"):
        raise Refused("context paint (markers)")
    if low.startswith("url("):
        ident, rest = reference(s, "a paint")
        fallback = None
        if rest:
            fallback = None if rest.lower() == "none" else color(rest)
        return Ref(ident, fallback)
    return color(s)


def transform(text: str) -> np.ndarray:
    m_total = geo.IDENTITY.copy()
    pos = 0
    text = text.strip()
    while pos < len(text):
        m = _TRANSFORM.match(text, pos)
        if not m:
            raise Refused(f"a transform outside the profile: {text[pos:pos + 40]!r}")
        name, args = m.group(1), numbers(m.group(2), "a transform")
        n = len(args)
        if name == "matrix" and n == 6:
            t = geo.matrix(*args)
        elif name == "translate" and n in (1, 2):
            t = geo.translate(*args)
        elif name == "scale" and n in (1, 2):
            t = geo.scale(*args)
        elif name == "rotate" and n in (1, 3):
            t = geo.rotate(*args)
        elif name == "skewX" and n == 1:
            t = geo.skew_x(*args)
        elif name == "skewY" and n == 1:
            t = geo.skew_y(*args)
        else:
            raise Refused(f"{name}() with {n} numbers")
        m_total = m_total @ t
        pos = m.end()
    if not geo.finite(m_total) or np.abs(m_total).max() > MAX_ABS * 100:
        raise Refused("a transform out of bounds")
    return m_total


def view_box(text: str) -> tuple[float, float, float, float]:
    vals = numbers(text, "a viewBox")
    if len(vals) != 4 or vals[2] <= 0 or vals[3] <= 0:
        raise Refused("a viewBox needs four numbers with a positive width and height")
    return tuple(vals)


def align(text: str) -> Align:
    parts = text.split()
    if parts and parts[0] == "defer":
        parts = parts[1:]
    if not parts or len(parts) > 2:
        raise Refused(f"preserveAspectRatio {text[:40]!r}")
    a = parts[0]
    slice_ = False
    if len(parts) == 2:
        if parts[1] not in ("meet", "slice"):
            raise Refused(f"preserveAspectRatio {text[:40]!r}")
        slice_ = parts[1] == "slice"
    if a == "none":
        return Align(None, None, False)
    m = re.fullmatch(r"x(Min|Mid|Max)Y(Min|Mid|Max)", a)
    if not m:
        raise Refused(f"preserveAspectRatio {text[:40]!r}")
    pos = {"Min": 0.0, "Mid": 0.5, "Max": 1.0}
    return Align(pos[m.group(1)], pos[m.group(2)], slice_)


def viewbox_matrix(vb, al: Align, width: float, height: float) -> np.ndarray:
    """The matrix that puts viewBox *vb* into a width x height viewport at the origin."""
    vx, vy, vw, vh = vb
    sx, sy = width / vw, height / vh
    if al.x is None:
        return geo.scale(sx, sy) @ geo.translate(-vx, -vy)
    s = max(sx, sy) if al.slice else min(sx, sy)
    tx = (width - vw * s) * al.x
    ty = (height - vh * s) * al.y
    return geo.translate(tx, ty) @ geo.scale(s) @ geo.translate(-vx, -vy)


# --- path data --------------------------------------------------------------------------------------------------------

_CMD_SPLIT = re.compile(r"([MmZzLlHhVvCcSsQqTtAa])")
_ARC_ARGS = re.compile(
    rf"[\s,]*({_NUM})[\s,]*({_NUM})[\s,]*({_NUM})[\s,]*([01])[\s,]*([01])[\s,]*({_NUM})[\s,]*({_NUM})")
ARG_COUNT = {"m": 2, "l": 2, "h": 1, "v": 1, "c": 6, "s": 4, "q": 4, "t": 2, "a": 7}


class _PathBuilder:
    def __init__(self):
        self.subpaths: list[geo.Subpath] = []
        self.start = None
        self.pieces: list = []
        self.cubics: list = []
        self.closed = False
        self.drawn = False
        self.open = False

    def move(self, p):
        self.finish()
        self.start = p
        self.open = True

    def ensure(self, cur):
        if not self.open:  # a drawing command right after Z starts a subpath where the closed one began
            self.start = cur
            self.open = True

    def cubic(self, pts):
        self.cubics.append(pts)
        self.drawn = True

    def arc(self, arc):
        if self.cubics:
            self.pieces.append(np.array(self.cubics, dtype=np.float64))
            self.cubics = []
        self.pieces.append(arc)
        self.drawn = True

    def close(self):
        self.closed = True
        self.drawn = True
        self.finish()

    def finish(self):
        if self.cubics:
            self.pieces.append(np.array(self.cubics, dtype=np.float64))
            self.cubics = []
        if self.open and (self.drawn or self.pieces):
            self.subpaths.append(geo.Subpath(tuple(self.start), tuple(self.pieces), self.closed, self.drawn))
        self.pieces, self.closed, self.drawn, self.open = [], False, False, False


def parse_path(d: str, count) -> tuple[geo.Subpath, ...]:
    """SVG path data as subpaths; *count* (a callable) is told how many numbers were read. Anything outside the grammar
    refuses (SVG would draw up to the error; a layer that is not whole is not used)."""
    parts = _CMD_SPLIT.split(d)
    if parts[0].strip(" \t\r\n"):
        raise Refused("path data must start with a command")
    pb = _PathBuilder()
    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    last_c = None  # the last cubic's second control point (for S)
    last_q = None  # the last quadratic's control point (for T)
    first = True
    for i in range(1, len(parts), 2):
        cmd, args = parts[i], parts[i + 1]
        low = cmd.lower()
        rel = cmd.islower()
        if first and low != "m":
            raise Refused("path data must start with a moveto")
        first = False
        if low == "z":
            if args.strip(" \t\r\n"):
                raise Refused("numbers after Z in path data")
            if pb.open or pb.cubics:
                pb.close()
            cur = start
            last_c = last_q = None
            continue
        if low == "a":
            groups, pos = [], 0
            while not _SEPS.match(args, pos):
                m = _ARC_ARGS.match(args, pos)
                if not m:
                    raise Refused("arc data outside the grammar")
                vals = [float(m.group(k)) for k in (1, 2, 3, 6, 7)]
                for v in vals:
                    _bounded(v, "path data")
                groups.append((vals[0], vals[1], vals[2], m.group(4) == "1", m.group(5) == "1", vals[3], vals[4]))
                pos = m.end()
            count(7 * len(groups))
        else:
            vals = numbers(args, "path data")
            n = ARG_COUNT[low]
            if not vals or len(vals) % n:
                raise Refused(f"path data: {cmd} with {len(vals)} numbers")
            count(len(vals))
            groups = [vals[k:k + n] for k in range(0, len(vals), n)]
        if not groups:
            raise Refused(f"path data: {cmd} without numbers")
        for gi, g in enumerate(groups):
            ox, oy = cur if rel else (0.0, 0.0)
            if low == "m" and gi == 0:
                cur = (ox + g[0], oy + g[1])
                start = cur
                pb.move(cur)
                last_c = last_q = None
                continue
            pb.ensure(cur)
            if low in ("m", "l"):
                p = (ox + g[0], oy + g[1])
                pb.cubic(geo.line_cubic(cur, p))
                cur, last_c, last_q = p, None, None
            elif low == "h":
                p = ((cur[0] if rel else 0.0) + g[0], cur[1])
                pb.cubic(geo.line_cubic(cur, p))
                cur, last_c, last_q = p, None, None
            elif low == "v":
                p = (cur[0], (cur[1] if rel else 0.0) + g[0])
                pb.cubic(geo.line_cubic(cur, p))
                cur, last_c, last_q = p, None, None
            elif low == "c":
                c1, c2, p = (ox + g[0], oy + g[1]), (ox + g[2], oy + g[3]), (ox + g[4], oy + g[5])
                pb.cubic([cur, c1, c2, p])
                cur, last_c, last_q = p, c2, None
            elif low == "s":
                c1 = (2 * cur[0] - last_c[0], 2 * cur[1] - last_c[1]) if last_c else cur
                c2, p = (ox + g[0], oy + g[1]), (ox + g[2], oy + g[3])
                pb.cubic([cur, c1, c2, p])
                cur, last_c, last_q = p, c2, None
            elif low == "q":
                q, p = (ox + g[0], oy + g[1]), (ox + g[2], oy + g[3])
                pb.cubic(geo.quad_cubic(cur, q, p))
                cur, last_c, last_q = p, None, q
            elif low == "t":
                q = (2 * cur[0] - last_q[0], 2 * cur[1] - last_q[1]) if last_q else cur
                p = (ox + g[0], oy + g[1])
                pb.cubic(geo.quad_cubic(cur, q, p))
                cur, last_c, last_q = p, None, q
            else:  # a
                p = (ox + g[5], oy + g[6])
                arc = geo.arc_from_endpoints(cur, g[0], g[1], g[2], g[3], g[4], p)
                if isinstance(arc, geo.Arc):
                    pb.arc(arc)
                elif arc is not None:
                    pb.cubic(arc)
                cur, last_c, last_q = p, None, None
    pb.finish()
    return tuple(pb.subpaths)


def rect_path(x, y, w, h, rx, ry) -> tuple[geo.Subpath, ...]:
    if rx <= 0 or ry <= 0:
        corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
        cubics = np.array([geo.line_cubic(corners[k], corners[k + 1]) for k in range(4)], dtype=np.float64)
        return (geo.Subpath((x, y), (cubics,), True, True),)
    pieces = []
    pts = [((x + rx, y), (x + w - rx, y)), ((x + w, y + ry), (x + w, y + h - ry)),
           ((x + w - rx, y + h), (x + rx, y + h)), ((x, y + h - ry), (x, y + ry))]
    for k, (a, b) in enumerate(pts):
        if a != b:
            pieces.append(np.array([geo.line_cubic(a, b)], dtype=np.float64))
        nxt = pts[(k + 1) % 4][0]
        pieces.append(geo.arc_from_endpoints(b, rx, ry, 0, False, True, nxt))
    return (geo.Subpath((x + rx, y), tuple(pieces), True, True),)


def poly_path(vals: list[float], closed: bool) -> tuple[geo.Subpath, ...]:
    pts = [(vals[k], vals[k + 1]) for k in range(0, len(vals), 2)]
    if len(pts) < 2:
        return ()
    cubics = np.array([geo.line_cubic(pts[k], pts[k + 1]) for k in range(len(pts) - 1)], dtype=np.float64)
    return (geo.Subpath(pts[0], (cubics,), closed, True),)


# --- the byte scan and the parser -------------------------------------------------------------------------------------

_XML_DECL = re.compile(
    rb"""<\?xml\s+version\s*=\s*(["'])1\.[0-9]\1(?:\s+encoding\s*=\s*(["'])(?i:utf-?8)\2)?"""
    rb"""(?:\s+standalone\s*=\s*(["'])(?:yes|no)\3)?\s*\?>""")


def _scan(data) -> bytes:
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("a layer is checked from its bytes")
    data = bytes(data)
    if len(data) > MAX_BYTES:
        raise Refused(f"the layer file is larger than {MAX_BYTES // (1024 * 1024)} MiB")
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    if b"\x00" in data:
        raise Refused("the layer file is not UTF-8 (a NUL byte: UTF-16 or binary)")
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise Refused("the layer file is not UTF-8") from None
    m = _XML_DECL.match(data)
    body = data[m.end():] if m else data
    if b"<?" in body:
        raise Refused("a processing instruction (a style sheet link, or an XML declaration that is not UTF-8)")
    pos = body.find(b"<!")
    while pos >= 0:
        if body[pos + 2:pos + 4] != b"--":
            raise Refused("a DOCTYPE, entity declaration or CDATA section")
        pos = body.find(b"<!", pos + 2)
    return data


class _Raw:
    __slots__ = ("ns", "name", "attrs", "children", "text")

    def __init__(self, ns, name, attrs):
        self.ns, self.name, self.attrs, self.children, self.text = ns, name, attrs, [], False


def _parse(data: bytes) -> tuple[_Raw, int]:
    parser = expat.ParserCreate(encoding="utf-8", namespace_separator=" ")
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    stack: list[_Raw] = []
    found: list[_Raw] = []
    count = 0

    def start(name, attrs):
        nonlocal count
        count += 1
        if count > MAX_ELEMENTS:
            raise Refused(f"more than {MAX_ELEMENTS} elements")
        if len(stack) >= MAX_DEPTH:
            raise Refused(f"elements nested deeper than {MAX_DEPTH}")
        if len(attrs) > MAX_ATTRIBUTES:
            raise Refused(f"more than {MAX_ATTRIBUTES} attributes on an element")
        ns, _, local = name.rpartition(" ")
        split = {}
        for key, value in attrs.items():
            ans, _, alocal = key.rpartition(" ")
            split[(ans, alocal)] = value
        el = _Raw(ns, local, split)
        if stack:
            stack[-1].children.append(el)
        elif found:
            raise Refused("more than one root element")
        else:
            found.append(el)
        stack.append(el)

    def end(name):
        stack.pop()

    def chars(text):
        if stack and text.strip():
            stack[-1].text = True

    def declaration(*args):
        raise Refused("a DOCTYPE, entity declaration, CDATA section or processing instruction")

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = chars
    for handler in ("StartDoctypeDeclHandler", "EntityDeclHandler", "UnparsedEntityDeclHandler",
                    "NotationDeclHandler", "ElementDeclHandler", "AttlistDeclHandler", "ProcessingInstructionHandler",
                    "StartCdataSectionHandler", "ExternalEntityRefHandler", "SkippedEntityHandler"):
        setattr(parser, handler, declaration)
    parser.buffer_text = True
    try:
        parser.Parse(data, True)
    except expat.ExpatError as e:
        raise Refused(f"not well-formed XML ({expat.ErrorString(e.code)}, line {e.lineno})") from None
    if not found:
        raise Refused("no root element")
    return found[0], count


# --- the walk ---------------------------------------------------------------------------------------------------------

@dataclass
class _Ctx:
    viewport: tuple[float, float]
    chain: dict  # the inherited properties along the element's ancestors (Style field -> value)
    register: bool = True  # ids are registered (not inside a dropped element)
    in_clip: bool = False


@dataclass(eq=False)
class _GradientDef:
    kind: str
    attrs: dict
    stops: list | None
    href: str | None
    resolved: Gradient | None = None


@dataclass(eq=False)
class _PatternDef:
    attrs: dict
    content: Group
    href: str | None
    resolved: Pattern | None = None


@dataclass
class _Builder:
    servers: dict = field(default_factory=dict)
    dropped: set = field(default_factory=set)
    uses: list = field(default_factory=list)
    refs: list = field(default_factory=list)  # (Ref, "paint" | "clip" | "mask")
    numbers: int = 0
    image_pixels: int = 0

    def count(self, n: int) -> None:
        self.numbers += n
        if self.numbers > MAX_NUMBERS:
            raise Refused(f"more than {MAX_NUMBERS} numbers of path data")

    # -- attributes and properties --

    def attributes(self, raw: _Raw, name: str, ctx: _Ctx):
        """The element's (id, href, transform text, geometry dict, property dict) after the attribute rules."""
        allowed = GEOMETRY.get(name, set())
        ident = href = xhref = tf = None
        geom, props, style = {}, {}, {}
        for (ns, local), value in raw.attrs.items():
            if ns == "":
                if local.lower().startswith("on"):
                    raise Refused(f"an event attribute ({local})")
                limit = MAX_PATH_DATA if local in ("d", "points") else MAX_BYTES if local == "href" else MAX_VALUE
                if len(value) > limit:
                    raise Refused(f"the attribute {local} is too long")
                if local == "id":
                    ident = value.strip()
                elif local == "style":
                    style = parse_style(value)
                elif local == "href" and "href" in allowed:
                    href = value
                elif local == "transform":
                    if name not in TRANSFORMABLE:
                        raise Refused(f"transform on <{name}>")
                    tf = value
                elif local in allowed:
                    geom[local] = value
                elif local in REFUSED_ATTRIBUTES:
                    raise Refused(REFUSED_ATTRIBUTES[local])
                elif property_policy(local) is not None:
                    props[local] = value
                elif local in DROPPED_ATTRIBUTES or local.startswith(("data-", "aria-")):
                    self.dropped.add(local)
                elif local == "href":
                    raise Refused(f"href on <{name}>")
                else:
                    raise Refused(f"the attribute {local} on <{name}> is not in the profile")
            elif ns == XLINK_NS:
                if local == "href":
                    if "href" not in allowed:
                        raise Refused(f"href on <{name}>")
                    if len(value) > MAX_BYTES:
                        raise Refused("the attribute href is too long")
                    xhref = value
                else:
                    self.dropped.add(f"xlink:{local}")
            elif ns == XML_NS:
                if local == "base":
                    raise Refused("xml:base (it changes where references point)")
                self.dropped.add(f"xml:{local}")
            elif ns in REFUSED_NAMESPACES:
                raise Refused(f"an attribute of {REFUSED_NAMESPACES[ns]}")
            else:
                self.dropped.add(f"{{{ns}}}{local}")
        if href is not None and xhref is not None and href.strip() != xhref.strip():
            raise Refused("href and xlink:href differ")
        props.update(style)
        return ident, href if href is not None else xhref, tf, geom, props

    def properties(self, props: dict, name: str, ctx: _Ctx):
        """(inherit dict, the element's own non-inherited values) from its property values."""
        inherit, own = {}, {}
        for prop, value in props.items():
            policy = property_policy(prop)
            if policy is None:
                raise Refused(f"the property {prop} is not in the profile")
            if _UNSAFE.search(value) or ("url(" in value.lower() and prop not in ("fill", "stroke", "clip-path",
                                                                                     "mask")):
                raise Refused(f"the value of {prop} is outside the profile")
            low = value.strip().lower()
            if policy == DROP:
                self.dropped.add(prop)
                continue
            if policy == NEUTRAL:
                if low not in NEUTRAL_VALUES[prop]:
                    raise Refused(f"{prop}: {value.strip()[:40]} (only {'/'.join(sorted(NEUTRAL_VALUES[prop]))})")
                continue
            if prop in INHERITED_FIELDS:
                if low == "inherit":
                    continue
                inherit[INHERITED_FIELDS[prop]] = self.inherited_value(prop, value, low)
            else:
                if low == "inherit":
                    raise Refused(f"inherit on {prop}")
                own[prop] = self.own_value(prop, value, low)
        return inherit, own

    def inherited_value(self, prop: str, value: str, low: str):
        if prop in ("fill", "stroke"):
            p = paint(value)
            if isinstance(p, Ref):
                self.refs.append((p, "paint"))
            return p
        if prop in ("fill-opacity", "stroke-opacity"):
            return opacity(value)
        if prop in ("fill-rule", "clip-rule"):
            if low not in ("nonzero", "evenodd"):
                raise Refused(f"{prop}: {value[:20]}")
            return low
        if prop == "stroke-width":
            w = length(value, prop)
            if w.value < 0:
                raise Refused("a negative stroke width")
            return w
        if prop == "stroke-linecap":
            if low not in ("butt", "round", "square"):
                raise Refused(f"stroke-linecap: {value[:20]}")
            return low
        if prop == "stroke-linejoin":
            if low not in ("miter", "round", "bevel"):
                raise Refused(f"stroke-linejoin: {value[:20]} (miter, round or bevel)")
            return low
        if prop == "stroke-miterlimit":
            v = number(value, prop)
            if v < 1:
                raise Refused("a miter limit below 1")
            return v
        if prop == "stroke-dasharray":
            if low == "none":
                return None
            parts = [p for p in re.split(r"[\s,]+", value.strip()) if p]
            if not parts:
                raise Refused("an empty stroke-dasharray")
            dashes = [length(p, prop) for p in parts]
            if any(d.value < 0 for d in dashes):
                raise Refused("a negative dash")
            if all(d.value == 0 for d in dashes):
                return None
            if len(dashes) % 2:
                dashes = dashes * 2
            return tuple(dashes)
        if prop == "stroke-dashoffset":
            return length(value, prop)
        if prop == "color":
            c = color(value)
            return BLACK if c == CURRENT_COLOR else c
        if prop == "visibility":
            if low not in ("visible", "hidden", "collapse"):
                raise Refused(f"visibility: {value[:20]}")
            return low == "visible"
        if prop == "paint-order":
            words = low.split()
            if words == ["normal"]:
                return False
            if not words or any(w not in ("fill", "stroke", "markers") for w in words) or len(set(words)) != len(words):
                raise Refused(f"paint-order: {value[:30]}")
            order = words + [w for w in ("fill", "stroke", "markers") if w not in words]
            return order.index("stroke") < order.index("fill")
        raise AssertionError(prop)

    def own_value(self, prop: str, value: str, low: str):
        if prop == "opacity" or prop == "stop-opacity":
            return opacity(value)
        if prop in ("clip-path", "mask"):
            if low == "none":
                return None
            ident, rest = reference(value, prop)
            if rest:
                raise Refused(f"{prop}: {value[:40]}")
            ref = Ref(ident)
            self.refs.append((ref, "clip" if prop == "clip-path" else "mask"))
            return ref
        if prop == "display":
            if low not in ("inline", "block", "none", "inline-block", "list-item", "run-in", "compact", "marker",
                           "table", "inline-table", "table-row-group", "table-header-group", "table-footer-group",
                           "table-row", "table-column-group", "table-column", "table-cell", "table-caption",
                           "contents", "flow-root", "flex", "grid"):
                raise Refused(f"display: {value[:20]}")
            return low != "none"
        if prop == "overflow":
            if low not in ("visible", "hidden", "scroll", "auto"):
                raise Refused(f"overflow: {value[:20]}")
            return low
        if prop == "stop-color":
            return color(value)
        if prop == "mask-type":
            if low not in ("luminance", "alpha"):
                raise Refused(f"mask-type: {value[:20]}")
            return low
        raise AssertionError(prop)

    def node_common(self, node: Node, ident, tf, inherit, own, ctx: _Ctx) -> None:
        node.id = ident
        node.transform = transform(tf) if tf is not None else None
        node.inherit = inherit
        node.opacity = own.get("opacity", 1.0)
        node.clip = own.get("clip-path")
        node.mask = own.get("mask")
        node.display = own.get("display", True)
        node.viewport = ctx.viewport
        self.register(ident, node, ctx)

    def register(self, ident, obj, ctx: _Ctx) -> None:
        if not ident or not ctx.register:
            return
        if ident in self.servers:
            raise Refused(f"two elements with the id {ident[:40]!r}")
        self.servers[ident] = obj

    # -- elements --

    def element(self, raw: _Raw, ctx: _Ctx):
        """The built node of *raw* (to draw in place), or None (not drawn in place, dropped, or a definition)."""
        if raw.ns not in (SVG_NS, ""):
            if raw.ns in REFUSED_NAMESPACES:
                raise Refused(REFUSED_NAMESPACES[raw.ns])
            self.dropped.add(f"{{{raw.ns}}}{raw.name}")
            self.check_dropped(raw, ctx)
            return None
        name = raw.name
        if name in REFUSED_ELEMENTS:
            if name == "style" and not raw.text and not raw.children:
                self.dropped.add("style (empty)")
                return None
            raise Refused(REFUSED_ELEMENTS[name])
        if name in DROPPED_ELEMENTS:
            self.dropped.add(name)
            self.check_dropped(raw, ctx)
            return None
        if name not in BUILT:
            raise Refused(f"<{name}> is not in the profile")
        if ctx.in_clip and name not in SHAPES and name != "use":
            raise Refused(f"<{name}> inside a clip path (only shapes and use)")
        if name == "stop":
            raise Refused("<stop> outside a gradient")
        ident, href, tf, geom, props = self.attributes(raw, name, ctx)
        inherit, own = self.properties(props, name, ctx)
        if name in SHAPES or name in ("use", "image"):
            self.leaf_children(raw, ctx)
        if name in SHAPES:
            return self.shape(raw, name, ident, tf, geom, inherit, own, ctx)
        if name in ("g", "defs"):
            node = Group()
            self.node_common(node, ident, tf, inherit, own, ctx)
            sub = _Ctx(ctx.viewport, {**ctx.chain, **inherit}, ctx.register)
            node.children = self.children(raw, sub)
            return None if name == "defs" else node
        if name in ("svg", "symbol"):
            return self.viewport(raw, name, ident, tf, geom, inherit, own, ctx)
        if name == "use":
            return self.use(ident, href, tf, geom, inherit, own, ctx)
        if name == "image":
            return self.image(ident, href, tf, geom, inherit, own, ctx)
        if name in ("linearGradient", "radialGradient"):
            self.gradient(raw, name, ident, href, geom, inherit, own, ctx)
            return None
        if name == "pattern":
            self.pattern(raw, ident, href, geom, inherit, own, ctx)
            return None
        if name == "clipPath":
            self.clip_path(raw, ident, tf, geom, inherit, own, ctx)
            return None
        self.mask(raw, ident, geom, inherit, own, ctx)
        return None

    def children(self, raw: _Raw, ctx: _Ctx) -> list:
        out = []
        for child in raw.children:
            node = self.element(child, ctx)
            if node is not None:
                out.append(node)
        return out

    def leaf_children(self, raw: _Raw, ctx: _Ctx) -> None:
        """A shape, a use, an image or a stop holds only what is dropped (title, desc, metadata, other namespaces);
        anything else - animation above all - refuses."""
        for child in raw.children:
            if child.ns in (SVG_NS, "") and child.name not in DROPPED_ELEMENTS:
                if child.name == "style" and not child.text and not child.children:
                    continue
                raise Refused(REFUSED_ELEMENTS.get(child.name, f"<{child.name}> inside <{raw.name}>"))
            self.element(child, _Ctx(ctx.viewport, ctx.chain, register=False))

    def check_dropped(self, raw: _Raw, ctx: _Ctx) -> None:
        """What a dropped element holds is checked as if it were drawn (no script hides in metadata or a marker) and
        dropped with it; its ids are not registered."""
        for (ns, local) in raw.attrs:
            if ns == "" and local.lower().startswith("on"):
                raise Refused(f"an event attribute ({local})")
            if ns in REFUSED_NAMESPACES:
                raise Refused(f"an attribute of {REFUSED_NAMESPACES[ns]}")
            if (ns == XML_NS and local == "base") or (local == "href" and ns in ("", XLINK_NS)
                                                      and not _ID_REF.match(raw.attrs[(ns, local)])):
                raise Refused("a reference outside the file in a dropped element")
        sub = _Ctx(ctx.viewport, ctx.chain, register=False)
        for child in raw.children:
            self.element(child, sub)

    def shape(self, raw, name, ident, tf, geom, inherit, own, ctx: _Ctx):
        vw, vh = ctx.viewport
        diag = math.sqrt((vw * vw + vh * vh) / 2)

        def get(attr, default=0.0, allow_negative=True):
            if attr not in geom:
                return default
            ln = length(geom[attr], attr)
            ref = vw if attr in X_LIKE else vh if attr in Y_LIKE else diag
            v = ln.resolve(ref)
            if not allow_negative and v < 0:
                raise Refused(f"a negative {attr} on <{name}>")
            return v

        if name == "path":
            subpaths = parse_path(geom.get("d", ""), self.count) if geom.get("d", "").strip() else ()
        elif name == "rect":
            w, h = get("width", 0.0, False), get("height", 0.0, False)
            rx = None if geom.get("rx", "auto").strip() == "auto" else get("rx", 0.0, False)
            ry = None if geom.get("ry", "auto").strip() == "auto" else get("ry", 0.0, False)
            rx, ry = (rx if rx is not None else ry or 0.0), (ry if ry is not None else rx or 0.0)
            rx, ry = min(rx, w / 2), min(ry, h / 2)
            subpaths = rect_path(get("x"), get("y"), w, h, rx, ry) if w > 0 and h > 0 else ()
        elif name == "circle":
            r = get("r", 0.0, False)
            subpaths = (geo.ellipse_subpath(get("cx"), get("cy"), r, r),) if r > 0 else ()
        elif name == "ellipse":
            rx = None if geom.get("rx", "auto").strip() == "auto" else get("rx", 0.0, False)
            ry = None if geom.get("ry", "auto").strip() == "auto" else get("ry", 0.0, False)
            rx, ry = (rx if rx is not None else ry or 0.0), (ry if ry is not None else rx or 0.0)
            subpaths = (geo.ellipse_subpath(get("cx"), get("cy"), rx, ry),) if rx > 0 and ry > 0 else ()
        elif name == "line":
            p0, p1 = (get("x1"), get("y1")), (get("x2"), get("y2"))
            cub = np.array([geo.line_cubic(p0, p1)], dtype=np.float64)
            subpaths = (geo.Subpath(p0, (cub,), False, True),)
        else:
            vals = numbers(geom.get("points", ""), "points")
            self.count(len(vals))
            if len(vals) % 2:
                raise Refused(f"<{name}> with an odd number of coordinates")
            subpaths = poly_path(vals, name == "polygon")
        node = Shape(subpaths=subpaths)
        self.node_common(node, ident, tf, inherit, own, ctx)
        return node

    def viewport(self, raw, name, ident, tf, geom, inherit, own, ctx: _Ctx):
        vw, vh = ctx.viewport
        vb = view_box(geom["viewBox"]) if "viewBox" in geom else None
        al = align(geom["preserveAspectRatio"]) if "preserveAspectRatio" in geom else Align()

        def opt(attr, ref):
            if attr not in geom or geom[attr].strip() == "auto":
                return None
            v = length(geom[attr], attr).resolve(ref)
            if v < 0:
                raise Refused(f"a negative {attr} on <{name}>")
            return v

        w, h = opt("width", vw), opt("height", vh)
        node = Viewport(x=opt("x", vw) or 0.0, y=opt("y", vh) or 0.0, width=w, height=h, view_box=vb, align=al,
                        clips=own.get("overflow", "hidden") in ("hidden", "scroll"), symbol=name == "symbol")
        self.node_common(node, ident, tf, inherit, own, ctx)
        inner = (vb[2], vb[3]) if vb else (w or vw, h or vh)
        node.children = self.children(raw, _Ctx(inner, {**ctx.chain, **inherit}, ctx.register))
        return None if name == "symbol" else node

    def use(self, ident, href, tf, geom, inherit, own, ctx: _Ctx):
        if href is None:
            raise Refused("<use> without href")
        m = _ID_REF.match(href)
        if not m:
            raise Refused(f"<use> refers outside the file: {href[:60]!r}")
        vw, vh = ctx.viewport

        def get(attr, ref):
            if attr not in geom:
                return None
            return length(geom[attr], attr).resolve(ref)

        node = Use(x=get("x", vw) or 0.0, y=get("y", vh) or 0.0, width=get("width", vw), height=get("height", vh),
                   target_id=m.group(1))
        self.node_common(node, ident, tf, inherit, own, ctx)
        self.uses.append((node, ctx.in_clip))
        return node

    def image(self, ident, href, tf, geom, inherit, own, ctx: _Ctx):
        if href is None:
            raise Refused("<image> without href")
        pixels = self.png(href)
        vw, vh = ctx.viewport

        def get(attr, ref, default):
            if attr not in geom or geom[attr].strip() == "auto":
                return default
            v = length(geom[attr], attr).resolve(ref)
            if v < 0 and attr in ("width", "height"):  # (a picture may begin left of or above the origin)
                raise Refused(f"a negative {attr} on <image>")
            return v

        h_px, w_px = pixels.shape[:2]
        node = Image(x=get("x", vw, 0.0), y=get("y", vh, 0.0), width=get("width", vw, float(w_px)),
                     height=get("height", vh, float(h_px)), pixels=pixels,
                     align=align(geom["preserveAspectRatio"]) if "preserveAspectRatio" in geom else Align())
        self.node_common(node, ident, tf, inherit, own, ctx)
        return node

    def png(self, href: str) -> np.ndarray:
        s = href.strip()
        if not s.startswith(PNG_PREFIX):
            low = s.lower()
            if low.startswith(("http:", "https:", "ftp:")):
                why = "an address on the network"
            elif low.startswith("file:"):
                why = "a file"
            elif s.startswith(("\\\\", "//")):
                why = "a network share (UNC path)"
            elif re.match(r"[a-z]:[\\/]", low):
                why = "a file on a drive"
            elif low.startswith("data:"):
                why = "embedded data that is not a PNG"
            else:
                why = "something outside the file"
            raise Refused(f"<image> refers to {why}; only {PNG_PREFIX}... is in the profile")
        payload = "".join(s[len(PNG_PREFIX):].split())
        if len(payload) > (MAX_IMAGE_BYTES * 4) // 3 + 4:
            raise Refused("an embedded PNG larger than 4 MiB")
        try:
            data = base64.b64decode(payload, validate=True)
        except (binascii.Error, ValueError):
            raise Refused("an embedded PNG whose base64 is broken") from None
        if len(data) > MAX_IMAGE_BYTES:
            raise Refused("an embedded PNG larger than 4 MiB")
        if data[:8] != PNG_SIGNATURE:
            raise Refused("embedded data under a PNG address that is not a PNG")
        if len(data) < 33 or data[12:16] != b"IHDR" or struct.unpack(">I", data[8:12])[0] != 13:
            raise Refused("an embedded PNG without its header")
        w, h = struct.unpack(">II", data[16:24])
        if not (1 <= w <= MAX_IMAGE_SIDE and 1 <= h <= MAX_IMAGE_SIDE):
            raise Refused(f"an embedded PNG of {w} x {h} pixels (at most {MAX_IMAGE_SIDE} a side)")
        self.image_pixels += w * h
        if self.image_pixels > MAX_IMAGE_PIXELS:
            raise Refused("embedded PNGs of too many pixels together")
        from PIL import Image as PILImage  # (only a layer with a picture needs it)

        try:
            with PILImage.open(io.BytesIO(data), formats=["PNG"]) as im:
                if im.size != (w, h):
                    raise Refused("an embedded PNG whose size is not its header's")
                im.load()
                rgba = np.array(im.convert("RGBA"), dtype=np.uint8)
        except Refused:
            raise
        except Exception:  # noqa: BLE001 - any decoder error is a broken picture
            raise Refused("an embedded PNG that does not decode") from None
        rgba.setflags(write=False)
        return rgba

    def gradient(self, raw, name, ident, href, geom, inherit, own, ctx: _Ctx):
        attrs = {}
        vw, vh = ctx.viewport
        for attr, value in geom.items():
            if attr == "gradientUnits":
                attrs[attr] = _units(value)
            elif attr == "gradientTransform":
                attrs[attr] = transform(value)
            elif attr == "spreadMethod":
                if value.strip() not in ("pad", "reflect", "repeat"):
                    raise Refused(f"spreadMethod {value[:20]}")
                attrs[attr] = value.strip()
            else:
                attrs[attr] = length(value, attr)
        chain = {**ctx.chain, **inherit}
        stops = None
        for child in raw.children:
            if child.ns not in (SVG_NS, "") or child.name in DROPPED_ELEMENTS:
                self.element(child, _Ctx(ctx.viewport, chain, False))
                continue
            if child.name != "stop":
                if child.name in REFUSED_ELEMENTS:
                    raise Refused(REFUSED_ELEMENTS[child.name])
                raise Refused(f"<{child.name}> inside a gradient")
            s_ident, _, _, s_geom, s_props = self.attributes(child, "stop", ctx)
            s_inherit, s_own = self.properties(s_props, "stop", ctx)
            self.leaf_children(child, ctx)
            off = s_geom.get("offset", "0").strip()
            if off.endswith("%"):
                off_v = number(off[:-1], "a stop offset") / 100
            else:
                off_v = number(off, "a stop offset")
            col = s_own.get("stop-color", BLACK)
            if col == CURRENT_COLOR:
                col = s_inherit.get("color", chain.get("color", BLACK))
            a = s_own.get("stop-opacity", 1.0)
            stops = (stops or []) + [(min(1.0, max(0.0, off_v)), Color(col.r, col.g, col.b, col.a * a))]
            if s_ident and ctx.register:
                self.register(s_ident, object(), ctx)
        target = None
        if href is not None:
            m = _ID_REF.match(href)
            if not m:
                raise Refused(f"a gradient refers outside the file: {href[:60]!r}")
            target = m.group(1)
        self.register(ident, _GradientDef("linear" if name == "linearGradient" else "radial", attrs, stops, target),
                      ctx)

    def pattern(self, raw, ident, href, geom, inherit, own, ctx: _Ctx):
        attrs = {}
        for attr, value in geom.items():
            if attr in ("patternUnits", "patternContentUnits"):
                attrs[attr] = _units(value)
            elif attr == "patternTransform":
                attrs[attr] = transform(value)
            elif attr == "viewBox":
                attrs[attr] = view_box(value)
            elif attr == "preserveAspectRatio":
                attrs[attr] = align(value)
            else:
                attrs[attr] = length(value, attr)
        chain = {**ctx.chain, **inherit}
        vb = attrs.get("viewBox")
        content = Group(inherit=chain, viewport=(vb[2], vb[3]) if vb else ctx.viewport)
        content.children = self.children(raw, _Ctx(content.viewport, chain, ctx.register))
        target = None
        if href is not None:
            m = _ID_REF.match(href)
            if not m:
                raise Refused(f"a pattern refers outside the file: {href[:60]!r}")
            target = m.group(1)
        self.register(ident, _PatternDef(attrs, content, target), ctx)

    def clip_path(self, raw, ident, tf, geom, inherit, own, ctx: _Ctx):
        units = _units(geom["clipPathUnits"]) if "clipPathUnits" in geom else False
        chain = {**ctx.chain, **inherit}
        children = self.children(raw, _Ctx(ctx.viewport, chain, ctx.register, in_clip=True))
        cp = ClipPath(units, transform(tf) if tf is not None else None, children, own.get("clip-path"), chain)
        self.register(ident, cp, ctx)

    def mask(self, raw, ident, geom, inherit, own, ctx: _Ctx):
        units = _units(geom["maskUnits"]) if "maskUnits" in geom else True
        content_units = _units(geom["maskContentUnits"]) if "maskContentUnits" in geom else False
        if own.get("mask") is not None or own.get("clip-path") is not None:
            raise Refused("a mask or clip path on a <mask> element")
        dims = {}
        for attr, default in (("x", -10.0), ("y", -10.0), ("width", 120.0), ("height", 120.0)):
            dims[attr] = length(geom[attr], attr) if attr in geom else Length(default, True)
            if attr in ("width", "height") and dims[attr].value < 0:
                raise Refused(f"a negative {attr} on <mask>")
        chain = {**ctx.chain, **inherit}
        content = Group(inherit=chain, viewport=ctx.viewport)
        content.children = self.children(raw, _Ctx(ctx.viewport, chain, ctx.register))
        m = Mask(dims["x"], dims["y"], dims["width"], dims["height"], units, content_units,
                 own.get("mask-type", "luminance") == "luminance", content)
        self.register(ident, m, ctx)


def _units(value: str) -> bool:
    v = value.strip()
    if v == "objectBoundingBox":
        return True
    if v == "userSpaceOnUse":
        return False
    raise Refused(f"units {v[:30]!r}")


def parse_style(value: str) -> dict:
    """The style attribute as {property: value}: only a list of "property: value" declarations (a trailing !important
    is taken off); any other CSS - escapes, braces, at-rules, comments - refuses."""
    if _UNSAFE.search(value):
        raise Refused("a style attribute with CSS beyond property: value declarations")
    decls, cur, quote = [], [], None
    for ch in value:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch == ";":
            decls.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if quote:
        raise Refused("a style attribute with an open quote")
    decls.append("".join(cur))
    out = {}
    for decl in decls:
        if not decl.strip():
            continue
        name, sep, val = decl.partition(":")
        name = name.strip().lower()
        if not sep or not _DECL_NAME.match(name):
            raise Refused(f"a style declaration outside the profile: {decl.strip()[:40]!r}")
        val = val.strip()
        if val.lower().endswith("!important"):
            val = val[: -len("!important")].strip()
        out[name] = val
    return out


# --- linking ----------------------------------------------------------------------------------------------------------

def _resolve_gradient(gd: _GradientDef, servers: dict) -> Gradient:
    if gd.resolved is not None:
        return gd.resolved
    chain, seen = [gd], {id(gd)}
    while chain[-1].href is not None:
        nxt = servers.get(chain[-1].href)
        if not isinstance(nxt, _GradientDef):
            raise Refused(f"a gradient refers to {chain[-1].href[:40]!r}, which is not a gradient in the file")
        if id(nxt) in seen:
            raise Refused("a loop of gradient templates")
        if len(chain) > MAX_REFERENCES:
            raise Refused("gradient templates nested too deep")
        seen.add(id(nxt))
        chain.append(nxt)

    def pick(attr, default):
        for g in chain:
            if attr in g.attrs:
                return g.attrs[attr]
        return default

    stops = next((g.stops for g in chain if g.stops is not None), [])
    offsets, colors, last = [], [], 0.0
    for off, col in stops:
        last = max(last, off)
        offsets.append(last)
        colors.append((col.r, col.g, col.b, col.a))
    if gd.kind == "linear":
        geom = {"x1": pick("x1", Length(0, True)), "y1": pick("y1", Length(0, True)),
                "x2": pick("x2", Length(100, True)), "y2": pick("y2", Length(0, True))}
    else:
        geom = {"cx": pick("cx", Length(50, True)), "cy": pick("cy", Length(50, True)),
                "r": pick("r", Length(50, True)), "fx": pick("fx", None), "fy": pick("fy", None)}
        if geom["r"].value < 0:
            raise Refused("a negative gradient radius")
    gd.resolved = Gradient(gd.kind, pick("gradientUnits", True), pick("gradientTransform", geo.IDENTITY),
                           pick("spreadMethod", "pad"), np.array(offsets, dtype=np.float64),
                           np.array(colors, dtype=np.float64).reshape(-1, 4), geom)
    return gd.resolved


def _resolve_pattern(pd: _PatternDef, servers: dict, view: tuple) -> Pattern:
    if pd.resolved is not None:
        return pd.resolved
    chain, seen = [pd], {id(pd)}
    while chain[-1].href is not None:
        nxt = servers.get(chain[-1].href)
        if not isinstance(nxt, _PatternDef):
            raise Refused(f"a pattern refers to {chain[-1].href[:40]!r}, which is not a pattern in the file")
        if id(nxt) in seen:
            raise Refused("a loop of pattern templates")
        if len(chain) > MAX_REFERENCES:
            raise Refused("pattern templates nested too deep")
        seen.add(id(nxt))
        chain.append(nxt)

    def pick(attr, default):
        for p in chain:
            if attr in p.attrs:
                return p.attrs[attr]
        return default

    content = next((p.content for p in chain if p.content.children), chain[0].content)
    pat = Pattern(pick("x", Length(0)), pick("y", Length(0)), pick("width", Length(0)), pick("height", Length(0)),
                  pick("patternUnits", True), pick("patternContentUnits", False),
                  pick("patternTransform", geo.IDENTITY), pick("viewBox", None), pick("preserveAspectRatio", Align()),
                  content)
    if pat.width.value < 0 or pat.height.value < 0:
        raise Refused("a negative pattern tile")
    # a tile far below anything drawable (a hostile 1e-9 tile) refuses here; the renderer paints a tile smaller than a
    # sample of the output with its mean colour
    big, small = geo.stretch(pat.transform)
    for side in (pat.width, pat.height):
        if side.value == 0:
            continue
        frac = side.value / 100 if side.percent else side.value
        ref = 1.0 if (pat.bbox_units and not side.percent) else (1.0 if side.percent else max(view[2], view[3]))
        if frac * small < MIN_TILE * ref:
            raise Refused("a pattern tile far smaller than the layer")
    pd.resolved = pat
    return pat


def _link(b: _Builder, root: Group, view: tuple) -> dict:
    servers = {}
    for ident, obj in b.servers.items():
        if isinstance(obj, _GradientDef):
            servers[ident] = _resolve_gradient(obj, b.servers)
        elif isinstance(obj, _PatternDef):
            servers[ident] = _resolve_pattern(obj, b.servers, view)
        else:
            servers[ident] = obj
    for use, in_clip in b.uses:
        target = servers.get(use.target_id)
        if not isinstance(target, Node):
            raise Refused(f"<use> refers to {use.target_id[:40]!r}, which is not an element it can draw")
        if in_clip and not isinstance(target, Shape):
            raise Refused("<use> inside a clip path must refer to a shape")
        use.target = target
    want = {"paint": (Gradient, Pattern), "clip": (ClipPath,), "mask": (Mask,)}
    for ref, kind in b.refs:
        target = servers.get(ref.id)
        if not isinstance(target, want[kind]):
            raise Refused(f"a reference to {ref.id[:40]!r}, which is not a {kind} server in the file")
    # every loop and every amplification through references; what one render follows nested no deeper than
    # MAX_NESTING (its recursion stays far from Python's limit) and through at most MAX_REFERENCES references
    memo: dict[int, tuple[int, int, int]] = {}  # id -> (elements drawn, height, reference hops below)
    active: set[int] = set()

    def refs_of(obj) -> list:
        out = []
        if isinstance(obj, Node):
            for key in ("fill", "stroke"):
                p = obj.inherit.get(key)
                if isinstance(p, Ref):
                    out.append(servers[p.id])
            for r in (obj.clip, obj.mask):
                if r is not None:
                    out.append(servers[r.id])
            if isinstance(obj, Use):
                out.append(obj.target)
        elif isinstance(obj, ClipPath):
            if obj.clip is not None:
                out.append(servers[obj.clip.id])
        return out

    def children_of(obj) -> list:
        if isinstance(obj, Group):
            return list(obj.children)
        if isinstance(obj, ClipPath):
            return list(obj.children)
        if isinstance(obj, Pattern):
            return [obj.content]
        if isinstance(obj, Mask):
            return [obj.content]
        return []

    def cost(obj, depth: int, level: int) -> tuple[int, int, int]:
        key = id(obj)
        hit = memo.get(key)
        if hit is not None:
            if level + hit[1] > MAX_NESTING:
                raise Refused("elements and references nested too deep")
            if depth + hit[2] > MAX_REFERENCES:
                raise Refused("references nested too deep")
            return hit
        if key in active:
            raise Refused("a loop of references (use, pattern, clip path or mask)")
        if depth > MAX_REFERENCES:
            raise Refused("references nested too deep")
        if level > MAX_NESTING:
            raise Refused("elements and references nested too deep")
        active.add(key)
        n, height, hops = 1, 0, 0
        for child in children_of(obj):
            cn, ch, chops = cost(child, depth, level + 1)
            n, height, hops = n + cn, max(height, ch + 1), max(hops, chops)
        for target in refs_of(obj):
            if isinstance(target, Gradient):
                continue
            cn, ch, chops = cost(target, depth + 1, level + 1)
            n, height, hops = n + cn, max(height, ch + 1), max(hops, chops + 1)
        active.discard(key)
        if n > MAX_INSTANCES:
            raise Refused(f"more than {MAX_INSTANCES} elements to draw once references are followed")
        memo[key] = (n, height, hops)
        return memo[key]

    cost(root, 0, 0)
    for obj in servers.values():  # (definitions nothing draws are checked for loops too)
        if isinstance(obj, (Pattern, ClipPath, Mask, Node)):
            cost(obj, 0, 0)
    return servers


def check(data: bytes) -> Layer:
    """*data*, an SVG layer file's bytes, checked against the mangamod SVG profile and built into a `Layer`; refuses
    (`Refused`) with the reason otherwise."""
    root_raw, count = _parse(_scan(data))
    if root_raw.ns not in (SVG_NS, "") or root_raw.name != "svg":
        raise Refused("the root element is not <svg>")
    b = _Builder()
    ident, href, tf, geom, props = b.attributes(root_raw, "svg", _Ctx((100.0, 100.0), {}))
    inherit, own = b.properties(props, "svg", _Ctx((100.0, 100.0), {}))
    if "viewBox" in geom:
        vb = view_box(geom["viewBox"])
    else:
        try:
            w = length(geom.get("width", ""), "width", percent=False).value
            h = length(geom.get("height", ""), "height", percent=False).value
        except Refused:
            raise Refused("the root <svg> needs a viewBox (or a width and height in absolute units)") from None
        if w <= 0 or h <= 0:
            raise Refused("the root <svg> needs a positive width and height")
        vb = (0.0, 0.0, w, h)
    ctx = _Ctx((vb[2], vb[3]), {})
    root = Group()
    b.node_common(root, ident, tf, inherit, own, ctx)
    root.children = b.children(root_raw, _Ctx((vb[2], vb[3]), dict(inherit)))
    servers = _link(b, root, vb)
    return Layer(view_box=vb, root=root, servers=servers, dropped=tuple(sorted(b.dropped)), elements=count)
