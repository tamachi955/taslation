"""The checked layer: the small scene tree `profile.check` builds from an SVG file and `raster.render` draws.

Nothing here holds XML or a string from the file that anything would act on: ids (to find a reference), numbers,
colours, matrices, path pieces and decoded pixels. The limits of the profile are here too, in one place.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


class Refused(ValueError):
    """A layer the profile does not take (`check`), or a render past its work bound (`render`). *reason* says what, in
    English, for the log and for the person's message; the layer is then not used (the region's fallback is)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


# --- the profile's limits ---------------------------------------------------------------------------------------------

MAX_BYTES = 2 * 1024 * 1024  # a layer file
MAX_ELEMENTS = 20_000  # elements in the file, dropped ones too
MAX_DEPTH = 64  # nesting of elements
MAX_ATTRIBUTES = 200  # on one element
MAX_VALUE = 64 * 1024  # characters of an attribute other than d, points and an image's href
MAX_PATH_DATA = 1024 * 1024  # characters of one d or points
MAX_NUMBERS = 500_000  # numbers in all path data and point lists of the file
MAX_ABS = 1e7  # a number's magnitude
MAX_REFERENCES = 16  # depth of references through use, clip paths, masks, patterns and gradient templates
MAX_NESTING = 80  # elements and references nested in what one render follows (its recursion stays far from Python's)
MAX_INSTANCES = 100_000  # elements drawn once every use, pattern, clip path and mask is followed
MAX_IMAGE_BYTES = 4 * 1024 * 1024  # an embedded PNG, decoded from base64
MAX_IMAGE_SIDE = 4096  # pixels on a side of an embedded PNG
MAX_IMAGE_PIXELS = 2 * 4096 * 4096  # all embedded PNGs of a file together
MIN_TILE = 1e-4  # a pattern tile's side at least this fraction of the viewBox's larger side (of the box, in bbox units)

# --- values -----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Color:
    """sRGB, straight alpha, each 0..1."""

    r: float
    g: float
    b: float
    a: float = 1.0


BLACK = Color(0.0, 0.0, 0.0, 1.0)
CURRENT_COLOR = "currentColor"  # a paint or stop colour that is the element's `color`


@dataclass(frozen=True)
class Ref:
    """url(#id) in fill, stroke, clip-path or mask; a paint's fallback after it (never used: a reference that does not
    resolve refuses the file)."""

    id: str
    fallback: object = None


@dataclass(frozen=True)
class Length:
    """A length in user units, or a percentage of the viewport (width, height or normalized diagonal)."""

    value: float
    percent: bool = False

    def resolve(self, ref: float) -> float:
        return self.value * ref / 100.0 if self.percent else self.value


@dataclass(frozen=True)
class Align:
    """preserveAspectRatio: *x* and *y* each 0 (min), 0.5 (mid) or 1 (max), or None for "none"; *slice*."""

    x: float | None = 0.5
    y: float | None = 0.5
    slice: bool = False


# --- nodes ------------------------------------------------------------------------------------------------------------


@dataclass(eq=False)
class Node:
    """What every drawn element has: its *id*, its own *transform* (or None), *inherit* (the inherited properties it
    sets, by `raster.Style` field name), the properties that are not inherited (*opacity*, *clip*, *mask*, *display*),
    and *viewport*, the (width, height) its percentages refer to."""

    id: str | None = None
    transform: np.ndarray | None = None
    inherit: dict = field(default_factory=dict)
    opacity: float = 1.0
    clip: Ref | None = None
    mask: Ref | None = None
    display: bool = True
    viewport: tuple[float, float] = (100.0, 100.0)


@dataclass(eq=False)
class Group(Node):
    children: list = field(default_factory=list)


@dataclass(eq=False)
class Viewport(Group):
    """A nested svg or a symbol: its own viewBox in the rectangle x, y, width, height (None: 100 %; a use may give
    width and height), clipped to it unless its overflow is visible."""

    x: float = 0.0
    y: float = 0.0
    width: float | None = None
    height: float | None = None
    view_box: tuple[float, float, float, float] | None = None
    align: Align = Align()
    clips: bool = True
    symbol: bool = False


@dataclass(eq=False)
class Shape(Node):
    subpaths: tuple = ()


@dataclass(eq=False)
class Image(Node):
    """An embedded PNG, decoded: *pixels* (h, w, 4) uint8, straight alpha."""

    x: float = 0.0
    y: float = 0.0
    width: float = 0.0
    height: float = 0.0
    pixels: np.ndarray | None = None
    align: Align = Align()


@dataclass(eq=False)
class Use(Node):
    x: float = 0.0
    y: float = 0.0
    width: float | None = None
    height: float | None = None
    target_id: str = ""
    target: Node | None = None


# --- paint servers, clip paths and masks ------------------------------------------------------------------------------


@dataclass(eq=False)
class Gradient:
    """A gradient with its templates (href) followed: *kind* "linear" or "radial", *bbox_units*, *transform*, *spread*
    ("pad", "reflect", "repeat"), *offsets* (k,) and *colors* (k, 4) straight (k may be 0: paints nothing), *geometry*
    (x1, y1, x2, y2 or cx, cy, r, fx, fy as `Length`, fx/fy None for the centre)."""

    kind: str
    bbox_units: bool
    transform: np.ndarray
    spread: str
    offsets: np.ndarray
    colors: np.ndarray
    geometry: dict


@dataclass(eq=False)
class Pattern:
    """A pattern with its templates followed: the tile *x*, *y*, *width*, *height* (`Length`; fractions of the box in
    bbox units), *bbox_units* (patternUnits), *content_bbox_units* (patternContentUnits), *transform*, *view_box* and
    *align*, and *content*, a group whose inherited properties are those of the pattern element in the file."""

    x: Length
    y: Length
    width: Length
    height: Length
    bbox_units: bool
    content_bbox_units: bool
    transform: np.ndarray
    view_box: tuple[float, float, float, float] | None
    align: Align
    content: Group


@dataclass(eq=False)
class ClipPath:
    bbox_units: bool
    transform: np.ndarray | None
    children: list
    clip: Ref | None
    inherit: dict


@dataclass(eq=False)
class Mask:
    x: Length
    y: Length
    width: Length
    height: Length
    bbox_units: bool
    content_bbox_units: bool
    luminance: bool
    content: Group


@dataclass(eq=False)
class Layer:
    """A checked layer: its *view_box* (the region's box), the *root* group, *servers* (id -> gradient, pattern, clip
    path, mask or a node a use draws), what was *dropped* (names of inert elements, attributes and properties, sorted)
    and the number of *elements* in the file."""

    view_box: tuple[float, float, float, float]
    root: Group
    servers: dict
    dropped: tuple[str, ...] = ()
    elements: int = 0
