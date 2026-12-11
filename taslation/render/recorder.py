"""What a region's lettering is drawn with, kept while it is drawn so that a translation file can hold that lettering
as outlines later (`render.layerdraw.lettering_layer`, at the export): the calls that draw it, never its pixels.

While this thread records (`RECORDER.got` a list: `Pipeline._set_text` for a region whose lettering is formatted as
drawn, `pipeline._styled_lettering`), each drawing of the region's lettering on the picture being lettered
(`RECORDER.target`) adds a `Call`: the runs (font, text, place, turn), the effects (None: the plain lettering), the
size the effects are measured by, the colour, the outline, the region's box, whether the lettering is stacked, the
closed shape of the bubble it was fitted to (where the effects' speed tails and drops stay); the
frame its picture lies in on the page (`framed`: an upright picture of a slanted region, a region's own copy) and the
outlines of what the page keeps of it (an overflowing fit is cut at the region's mask). Making a call is keeping
references: nothing is drawn, traced or fitted here, so lettering a page costs what it did. Where the lettering is
drawn: `lettering.StyledFont.draw` (every plain run: `typeset.draw_lines`, `emphasis`, `vertical`), the effects'
`compose.draw_lines`, and a stacked lettering's turned cell (`vertical._draw_cell`); a draw on any other picture (a
mask, a measuring canvas) and a draw within one already recorded is not a call.

`to_json` / `from_json` write the calls into the cache's line (`layers.DRAWN`); fonts by their files on this
computer, which the export looks up again (a font no longer there: the layer is not made, and counted)."""

from __future__ import annotations

import contextlib
import threading
from dataclasses import dataclass
from typing import Any, Iterator, Sequence

import numpy as np

RECORDER = threading.local()  # got: list of `Call` (None: not recording); target, frame, clip, inside

MAX_CALLS = 200  # a region's lettering in more calls than this is not kept (a line per call: far more than fit)
MAX_RUNS = 4000  # runs in all the calls of one region (a stacked lettering's cells are runs)
MAX_TEXT = 4000  # characters of one run
MAX_FONTS = 32  # distinct fonts of one region's calls
MAX_CLIP_POINTS = 20000  # points of the outlines that cut a call


@dataclass
class Call:
    """One drawing of a region's lettering: *runs* (`effects.Run`) drawn with *effects* (None: plain) at the size
    *em*, in *colour* with the outline *contour*, *box* the region's box, *vertical* for stacked lettering; *frame*
    (2 x 3, the picture's continuous coordinates to the page's; None: the page) and *clip* (polygons on the page the
    lettering is kept within; None: all of it); *shape* (polygons in the runs' coordinates: the bubble's interior the
    lettering was fitted to, which the effects' decorations stay inside, `effects.apply`; None: none)."""

    runs: tuple
    effects: Any
    em: float
    colour: tuple
    contour: tuple | None
    box: tuple | None
    vertical: bool
    frame: np.ndarray | None
    clip: tuple | None
    shape: tuple | None = None


def recording(image: Any) -> bool:
    """Whether a drawing on *image* now is a call: this thread records, *image* is the picture being lettered, and the
    drawing is not part of one already recorded."""
    return (getattr(RECORDER, "got", None) is not None and getattr(RECORDER, "target", None) is image
            and not getattr(RECORDER, "inside", 0))


def add(runs: Sequence[Any], effects: Any, em: float, colour: Any, contour: Any, box: Any,
        vertical: bool = False, shape: Any = None) -> None:
    """A call added to this thread's recording (the caller checked `recording`)."""
    got = RECORDER.got
    frame = getattr(RECORDER, "frame", None)
    clip = getattr(RECORDER, "clip", None)
    got.append(Call(tuple(runs), effects, float(em), tuple(int(c) for c in colour),
                    None if contour is None else (tuple(int(c) for c in contour[0]), int(contour[1])),
                    None if box is None else tuple(float(v) for v in box), bool(vertical),
                    None if frame is None else frame.copy(), clip,
                    None if shape is None else tuple(np.asarray(ring, np.float64).reshape(-1, 2) for ring in shape)))


@contextlib.contextmanager
def inside() -> Iterator[None]:
    """Within: what is drawn is part of a call already recorded."""
    depth = getattr(RECORDER, "inside", 0) or 0
    RECORDER.inside = depth + 1
    try:
        yield
    finally:
        RECORDER.inside = depth


@contextlib.contextmanager
def recorded(image: Any) -> Iterator[list]:
    """Within: the lettering drawn on *image* (the page or the part of it being lettered) is recorded; the list of
    `Call` it yields is filled as it is drawn."""
    saved = tuple(getattr(RECORDER, name, None) for name in ("got", "target", "frame", "clip", "inside"))
    got: list = []
    RECORDER.got, RECORDER.target, RECORDER.frame, RECORDER.clip, RECORDER.inside = got, image, None, None, 0
    try:
        yield got
    finally:
        RECORDER.got, RECORDER.target, RECORDER.frame, RECORDER.clip, RECORDER.inside = saved


def _apply(m: np.ndarray, pts: np.ndarray) -> np.ndarray:
    return pts @ m[:, :2].T + m[:, 2]


@contextlib.contextmanager
def framed(matrix: Any, picture: Any, keep: np.ndarray | None = None) -> Iterator[None]:
    """While recording, the lettering within is drawn on *picture*, whose pixels *matrix* (2 x 3, the picture's
    continuous coordinates to the enclosing one's) places: an upright picture of a slanted region (`render.slant`), a
    region's own copy (an overflowing fit). *keep* (bool or uint8, the picture's size): what of it the page keeps
    (the region's mask an overflowing fit is cut at). Nothing otherwise."""
    if getattr(RECORDER, "got", None) is None or getattr(RECORDER, "inside", 0):
        yield
        return
    outer = getattr(RECORDER, "frame", None)
    m = np.asarray(matrix, np.float64)
    frame = m if outer is None else np.hstack([outer[:, :2] @ m[:, :2], (outer[:, :2] @ m[:, 2:]) + outer[:, 2:]])
    saved = (RECORDER.frame, getattr(RECORDER, "target", None), getattr(RECORDER, "clip", None))
    clip = saved[2]
    if keep is not None:
        import cv2

        found, _ = cv2.findContours((np.asarray(keep) > 0).astype(np.uint8), cv2.RETR_EXTERNAL,
                                    cv2.CHAIN_APPROX_SIMPLE)
        # (through the middles of the mask's edge pixels; of an outer clip and this one, the inner one is taken: it
        # lies within the outer one's region)
        rings = tuple(_apply(frame, c.reshape(-1, 2).astype(np.float64) + 0.5) for c in found if len(c) >= 3)
        clip = rings if sum(len(r) for r in rings) <= MAX_CLIP_POINTS else clip
    RECORDER.frame, RECORDER.target, RECORDER.clip = frame, picture, clip
    try:
        yield
    finally:
        RECORDER.frame, RECORDER.target, RECORDER.clip = saved


def _font_json(font: Any) -> dict[str, Any]:
    lt = font.lettering
    return {"path": lt.path, "bv": bool(lt.bold_variation), "i": bool(lt.italic), "b": bool(lt.bold),
            "ip": lt.italic_path, "bp": lt.bold_path, "bip": lt.bold_italic_path, "e": bool(lt.emphasis),
            "t": int(lt.tracking), "c": float(lt.condense), "size": int(font.size)}


def _r(v: float) -> float:
    return round(float(v), 3)


def to_json(calls: Sequence[Call]) -> dict[str, Any] | None:
    """*calls* as the cache's line keeps them (None: more than it keeps, `MAX_CALLS`, `MAX_RUNS`, `MAX_FONTS`)."""
    if not calls or len(calls) > MAX_CALLS or sum(len(c.runs) for c in calls) > MAX_RUNS:
        return None
    fonts: list[dict[str, Any]] = []
    index: dict[str, int] = {}
    out = []
    for c in calls:
        runs = []
        for run in c.runs:
            f = _font_json(run.font)
            key = repr(sorted(f.items()))
            if key not in index:
                index[key] = len(fonts)
                fonts.append(f)
            if len(run.text) > MAX_TEXT:
                return None
            runs.append([index[key], run.text, _r(run.x), _r(run.y), _r(run.turn)])
        item: dict[str, Any] = {"runs": runs, "em": _r(c.em), "colour": list(c.colour)}
        if c.effects is not None:
            item["fx"] = c.effects.to_json()
        if c.contour is not None:
            item["contour"] = [list(c.contour[0]), c.contour[1]]
        if c.box is not None:
            item["box"] = [_r(v) for v in c.box]
        if c.vertical:
            item["vertical"] = True
        if c.frame is not None:
            item["frame"] = [_r(v) for v in np.asarray(c.frame, np.float64).ravel()]
        if c.clip is not None:
            item["clip"] = [[[_r(x), _r(y)] for x, y in ring] for ring in c.clip]
        if c.shape is not None:
            item["shape"] = [[[_r(x), _r(y)] for x, y in ring] for ring in c.shape]
        out.append(item)
    if len(fonts) > MAX_FONTS:
        return None
    return {"fonts": fonts, "calls": out}


def _colour(v: Any) -> tuple[int, int, int]:
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        raise ValueError("a colour")
    return tuple(max(0, min(255, int(c))) for c in v)  # type: ignore[return-value]


def _num(v: Any, lo: float = -1e6, hi: float = 1e6) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not np.isfinite(v) or not lo <= v <= hi:
        raise ValueError("a number")
    return float(v)


def _path(v: Any) -> str | None:
    if v is None:
        return None
    if not isinstance(v, str) or len(v) > 1000 or "\x00" in v:
        raise ValueError("a font file")
    return v


def checked(value: Any) -> dict[str, Any]:
    """The calls of a cache's line, checked as they were written (`to_json`); ValueError for any other."""
    if not isinstance(value, dict):
        raise ValueError("calls")
    fonts, calls = value.get("fonts"), value.get("calls")
    if not isinstance(fonts, list) or not isinstance(calls, list) or not fonts or len(fonts) > MAX_FONTS \
            or not calls or len(calls) > MAX_CALLS:
        raise ValueError("calls")
    for f in fonts:
        if not isinstance(f, dict):
            raise ValueError("a font")
        _path(f.get("path")), _path(f.get("ip")), _path(f.get("bp")), _path(f.get("bip"))
        _num(f.get("t"), -1000, 1000), _num(f.get("c"), 0.1, 10), _num(f.get("size"), 1, 4096)
    runs = 0
    for c in calls:
        if not isinstance(c, dict) or not isinstance(c.get("runs"), list):
            raise ValueError("a call")
        runs += len(c["runs"])
        for r in c["runs"]:
            if not isinstance(r, list) or len(r) != 5 or not isinstance(r[1], str) or len(r[1]) > MAX_TEXT:
                raise ValueError("a run")
            if isinstance(r[0], bool) or not isinstance(r[0], int) or not 0 <= r[0] < len(fonts):
                raise ValueError("a run's font")
            _num(r[2]), _num(r[3]), _num(r[4], -360, 360)
        _num(c.get("em"), 0, 10000)
        _colour(c.get("colour"))
        if c.get("fx") is not None and not isinstance(c["fx"], dict):
            raise ValueError("effects")
        if c.get("contour") is not None:
            _colour(c["contour"][0]), _num(c["contour"][1], 0, 1000)
        if c.get("box") is not None and (not isinstance(c["box"], list) or len(c["box"]) != 4):
            raise ValueError("a box")
        for v in c.get("box") or ():
            _num(v)
        if c.get("frame") is not None and (not isinstance(c["frame"], list) or len(c["frame"]) != 6):
            raise ValueError("a frame")
        for v in c.get("frame") or ():
            _num(v)
        for name in ("clip", "shape"):
            if c.get(name) is not None:
                if not isinstance(c[name], list) or sum(len(ring) for ring in c[name]) > MAX_CLIP_POINTS:
                    raise ValueError("a " + name)
                for ring in c[name]:
                    if not isinstance(ring, list):
                        raise ValueError("a " + name)
                    for p in ring:
                        if not isinstance(p, list) or len(p) != 2:
                            raise ValueError("a " + name)
                        _num(p[0]), _num(p[1])
    if runs > MAX_RUNS:
        raise ValueError("calls")
    return value


def from_json(value: dict[str, Any]) -> list[Call]:
    """The calls `to_json` wrote, with their fonts made again on this computer; FileNotFoundError where a font's file
    is no longer there."""
    import os

    from .effects.settings import Effects
    from .lettering import Lettering, styled_font

    fonts = []
    for f in value["fonts"]:
        for key in ("path", "ip", "bp", "bip"):
            if f.get(key) and not os.path.isfile(f[key]):
                raise FileNotFoundError(f[key])
        lettering = Lettering(f.get("path"), bool(f.get("bv")), bool(f.get("i")), bool(f.get("b")), f.get("ip"),
                              f.get("bp"), f.get("bip"), bool(f.get("e", True)), int(f.get("t", 0)),
                              float(f.get("c", 1.0)))
        fonts.append(styled_font(lettering, int(f["size"])))
    from .effects import Run

    out = []
    for c in value["calls"]:
        runs = tuple(Run(fonts[r[0]], r[1], float(r[2]), float(r[3]), float(r[4])) for r in c["runs"])
        fx = c.get("fx")
        contour = c.get("contour")
        frame = c.get("frame")
        clip = c.get("clip")
        shape = c.get("shape")
        out.append(Call(runs, None if fx is None else Effects.from_json(fx), float(c["em"]), _colour(c["colour"]),
                        None if contour is None else (_colour(contour[0]), int(contour[1])),
                        None if c.get("box") is None else tuple(float(v) for v in c["box"]),
                        bool(c.get("vertical")),
                        None if frame is None else np.asarray(frame, np.float64).reshape(2, 3),
                        None if clip is None else tuple(np.asarray(ring, np.float64) for ring in clip),
                        None if shape is None else tuple(np.asarray(ring, np.float64).reshape(-1, 2)
                                                         for ring in shape)))
    return out


__all__ = ["Call", "RECORDER", "add", "checked", "framed", "from_json", "inside", "recorded", "recording", "to_json"]
