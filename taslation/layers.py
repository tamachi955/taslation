"""A line's layers: what a translation file holds of a region besides its text and its formatting, kept with the line in
the cache (`cache.CachedBubble.layers`) as one small JSON object, checked here wherever it is read.

* ``mask``: the region's tight lettering mask, the hole the program's erase takes (`render.own_erase.lettering_hole`),
  as its outer outlines - each a list of points in the file's units (1/10000 of the page's content box, x of its
  width, y of its height), filled together - the file's ``erase.mask.shapes``. At most `MAX_SHAPES` outlines and
  `MAX_MASK_POINTS` points in all.
* ``lock``: the writer's registration of that mask on its own page (`render.register.self_register`): its bias
  (``shift``, two lengths in 1/10000 of the page's height; ``scale``), whether the lock was sure (``sure``) and the
  height in pixels of the page it was made on (``height``: the registration's blur and its least move are in pixels of
  the file's page) - the file's ``erase.mask.lock``. The reader registers the region only where the writer's lock
  was sure (`render.register.place`).
* ``svg``: the region's SVG layers, at most one of each role of `ROLES`: ``erase`` (drawn only inside the erase hole:
  the program's own redraw of a screentone as one period's tile, or another program's erase), ``lettering`` (the
  added lettering as outlines, sharp at any size); each with the ``box`` it covers (file units; the layer's viewBox
  is stretched onto it) and its text (``svg``, at most `svglayer.MAX_BYTES`), checked against the SVG profile
  (`svglayer.check`) when a file is imported and again whenever it is drawn. A layer TASlation made itself also
  carries ``for``: twelve hex digits of the line's text and formatting it was drawn for (`made_for`); a file gets it
  only while they are still the same; and a lettering layer ``approx``: the parts of the lettering's look an outline
  cannot carry (a glow, a blurred shadow, the shake's ghosts, a fill of tone, lines or hatch), drawn as their plain
  shapes in it (never in a file: counted at the export).
* ``drawn`` (`DRAWN`; the cache only, never a file): the calls that drew the line's lettering where the person
  formatted it as drawn (`render.recorder`: runs with their fonts' files on this computer, the effects, the colours,
  the frames, the cut of an overflowing fit), the page's content box they were drawn in (``content``, frame px) and
  what they were drawn for (``for``). The export makes the ``lettering`` layer from them
  (`render.layerdraw.lettering_layer`); lettering a page only keeps them.

Which lines a translation file holds a mask for is `MASK_LINES` (`for_file`): every line read with this version, or
only a line the person formatted as drawn lettering (`drawn_style`) or framed by hand - the reader's own detector finds
the others again; the cache keeps one for every line either way.

Nothing of the page's pixels is kept: an outline of the lettering's hole, two numbers of its registration, and layers
that hold the program's own drawing (a tile of one screentone period is the program's redraw of the ground, not a
piece of the page)."""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

UNIT = 10_000  # the file's units: this many to the page's content box (positions) or to its height (lengths)
COORD_RANGE = (-10_000, 20_000)  # a position may lie this far outside the page (as `mangamod.COORD_RANGE`)
ROLES = ("erase", "lettering")
DRAWN = "drawn"
MASK_LINES = "every"  # the lines a translation file holds a mask for (`for_file`): "every" line read with this version,
# or "styled": only a line formatted as drawn lettering or framed by hand (the reader's own detector finds the others)
MASK_CHOICES = ("every", "styled")
MAX_SHAPES = 1000  # outlines of one mask (as the format's reader takes them)
MAX_MASK_POINTS = 20_000  # points of one mask in all
SCALE_RANGE = (0.9, 1.1)  # a lock's scale
MAX_HEIGHT = 100_000  # px: a lock's page height at the most
MAX_SVG = 2 * 1024 * 1024  # characters of one layer (`svglayer.MAX_BYTES`; the profile counts bytes, and refuses more)
_FOR = re.compile(r"[0-9a-f]{12}")
_ROLE = re.compile(r"[a-z][a-z-]{0,19}")


def _int(value: Any, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("not a number")
    v = int(round(value))
    if not lo <= v <= hi:
        raise ValueError("out of range")
    return v


def mask_of(value: Any) -> list[list[list[int]]]:
    """A mask's outlines (`ValueError` for one of another shape or past the caps); outlines of fewer than three points
    are left out."""
    if not isinstance(value, list) or len(value) > MAX_SHAPES:
        raise ValueError("bad mask")
    out: list[list[list[int]]] = []
    total = 0
    for shape in value:
        if not isinstance(shape, list):
            raise ValueError("bad outline")
        total += len(shape)
        if total > MAX_MASK_POINTS:
            raise ValueError("too many points")
        points = []
        for p in shape:
            if not isinstance(p, (list, tuple)) or len(p) != 2:
                raise ValueError("bad point")
            points.append([_int(p[0], *COORD_RANGE), _int(p[1], *COORD_RANGE)])
        if len(points) >= 3:
            out.append(points)
    return out


def lock_of(value: Any) -> dict[str, Any]:
    """A lock (`ValueError` for one of another shape)."""
    if not isinstance(value, dict):
        raise ValueError("bad lock")
    shift = value.get("shift")
    if not isinstance(shift, (list, tuple)) or len(shift) != 2:
        raise ValueError("bad shift")
    scale = value.get("scale", 1.0)
    if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not SCALE_RANGE[0] <= scale <= SCALE_RANGE[1]:
        raise ValueError("bad scale")
    if not isinstance(value.get("sure"), bool):
        raise ValueError("bad sure")
    return {"shift": [_int(shift[0], -UNIT, UNIT), _int(shift[1], -UNIT, UNIT)], "scale": round(float(scale), 4),
            "sure": value["sure"], "height": _int(value.get("height"), 1, MAX_HEIGHT)}


def box_of(value: Any) -> list[int]:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ValueError("bad box")
    box = [_int(v, *COORD_RANGE) for v in value]
    if box[2] <= box[0] or box[3] <= box[1]:
        raise ValueError("a box of no size")
    return box


def svg_of(value: Any) -> list[dict[str, Any]]:
    """A line's layers (`ValueError` for a list of another shape; one role twice keeps the first)."""
    if not isinstance(value, list) or len(value) > 2 * len(ROLES):
        raise ValueError("bad layers")
    out: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict) or item.get("role") not in ROLES:
            raise ValueError("bad layer")
        text = item.get("svg")
        if not isinstance(text, str) or not text or len(text) > MAX_SVG:
            raise ValueError("bad layer text")
        if any(o["role"] == item["role"] for o in out):
            continue
        layer = {"role": item["role"], "box": box_of(item.get("box")), "svg": text}
        approx = item.get("approx")
        if approx is not None:
            if (not isinstance(approx, list) or len(approx) > 8
                    or not all(isinstance(a, str) and _ROLE.fullmatch(a) for a in approx)):
                raise ValueError("bad approx")
            if approx:
                layer["approx"] = list(approx)
        made = item.get("for")
        if made is not None:
            if not isinstance(made, str) or not _FOR.fullmatch(made):
                raise ValueError("bad for")
            layer["for"] = made
        out.append(layer)
    return out


def checked(value: Any) -> dict[str, Any] | None:
    """A line's layers as the cache keeps them (`CachedBubble.layers`), checked: None for none, or for one of another
    shape (the line is kept without them)."""
    if not isinstance(value, dict):
        return None
    out: dict[str, Any] = {}
    try:
        if value.get("mask") is not None:
            mask = mask_of(value["mask"])
            if mask:
                out["mask"] = mask
        if value.get("lock") is not None and "mask" in out:
            out["lock"] = lock_of(value["lock"])
        if value.get("svg") is not None:
            svg = svg_of(value["svg"])
            if svg:
                out["svg"] = svg
        if value.get(DRAWN) is not None:
            out[DRAWN] = drawn_of(value[DRAWN])
    except (ValueError, TypeError, OverflowError, KeyError, IndexError):
        return None
    return out or None


def drawn_of(value: Any) -> dict[str, Any]:
    """A line's kept lettering calls (`DRAWN`), checked; ValueError for any other shape."""
    from .render import recorder

    if not isinstance(value, dict) or not isinstance(value.get("for"), str) or not _FOR.fullmatch(value["for"]):
        raise ValueError("drawn")
    content = value.get("content")
    if not isinstance(content, list) or len(content) != 4:
        raise ValueError("a content box")
    box = [_int(v, -MAX_HEIGHT, MAX_HEIGHT) for v in content]
    if box[2] <= box[0] or box[3] <= box[1]:
        raise ValueError("a content box")
    recorder.checked(value)
    return {"for": value["for"], "content": box, "fonts": value["fonts"], "calls": value["calls"]}


def with_drawn(record: dict[str, Any] | None, drawn: dict[str, Any] | None) -> dict[str, Any] | None:
    """A line's layers with its kept lettering calls put in (*drawn*) or taken out (None)."""
    out = dict(record or {})
    if drawn is not None:
        out[DRAWN] = drawn
    else:
        out.pop(DRAWN, None)
    return out or None


def made_for(text: str, style: Any = None) -> str:
    """Twelve hex digits of a line's *text* and its formatting (*style*: `annotations.RegionStyle`, or None): the
    ``for`` of a layer TASlation drew for them."""
    plain = style is None or not hasattr(style, "to_json") or getattr(style, "is_empty", False)
    body = {"text": text, "style": None if plain else style.to_json()}
    raw = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8", "surrogatepass")
    return hashlib.sha256(raw).hexdigest()[:12]


def drawn_style(style: Any) -> bool:
    """Whether a region formatted as *style* (`annotations.RegionStyle`, or None) has the person's drawn lettering:
    effects set, or the erase chosen ("fill" or "inpaint")."""
    if style is None:
        return False
    return bool(getattr(style, "effects", None)) or getattr(style, "erase", "") in ("fill", "inpaint")


def for_file(record: dict[str, Any] | None, styled: bool, framed: bool) -> dict[str, Any] | None:
    """A line's layers as a translation file is to hold them under `MASK_LINES`: as they are; or, "styled", for a line
    neither formatted as drawn lettering (*styled*, `drawn_style`) nor framed by hand (*framed*), without its mask, its
    lock and its erase layer (which the reader places by the mask, and draws only where that placement was trusted)."""
    if MASK_LINES != "styled" or styled or framed or not record:
        return record
    return with_layer({k: v for k, v in record.items() if k not in ("mask", "lock")}, None, "erase")


def layer(record: dict[str, Any] | None, role: str) -> dict[str, Any] | None:
    """The layer of *role* in a line's layers (None: none)."""
    for item in (record or {}).get("svg", []):
        if item["role"] == role:
            return item
    return None


def with_layer(record: dict[str, Any] | None, item: dict[str, Any] | None, role: str) -> dict[str, Any] | None:
    """A line's layers with its layer of *role* put in (*item*) or taken out (None)."""
    out = dict(record or {})
    kept = [i for i in out.get("svg", []) if i["role"] != role]
    if item is not None:
        kept.append(item)
        kept.sort(key=lambda i: ROLES.index(i["role"]))
    if kept:
        out["svg"] = kept
    else:
        out.pop("svg", None)
    return out or None


__all__ = ["DRAWN", "MASK_CHOICES", "MASK_LINES", "MAX_MASK_POINTS", "MAX_SHAPES", "ROLES", "checked", "drawn_of",
           "drawn_style", "for_file", "layer", "lock_of", "made_for", "mask_of", "svg_of", "with_drawn", "with_layer"]
