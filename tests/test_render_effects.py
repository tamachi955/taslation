"""The lettering effects (`render.effects`): their settings read from anything a file may hold (a development build's
fields no longer offered among it), the same picture for the same seed, the same look at any size, each stage
measured (stroke widths, the shadow's offset and depth, a gradient's ends, a tone's pitch, an arc's rise, the letters'
skew and width, one letter moved alone), the picture's bounds, the time it takes, and the typesetter's hook: no effect
is the lettering as it always was, pixel for pixel; every preset keeps its word spaces, is legible when small, and is
fitted as drawn - in an oval and in a box at 13, 24 and 48 px. Window-free; the system's font (skipped where there is
none)."""

from __future__ import annotations

import json
import math
import re
import time
from dataclasses import replace

import cv2
import numpy as np
import pytest
from PIL import Image

from taslation.regions import TextRegion
from taslation.render import Lettering, find_font, letter_text, styled_font
from taslation.render.effects import (MAX_FILTERS, MAX_LETTERS, MAX_STROKES, PRESETS, Effects, Filter, Letter, Paint,
                                      Run, Shadow, Stroke, Warp, apply, draw_lines, outline_polygons)
from taslation.render.effects import compose, paint
from taslation.render.effects.canvas import Canvas, grown, sdf
from taslation.render.effects.glyphs import letters_of
from taslation.render.fonts import can_draw

KEPT = ("white-outline", "hollow", "double-outline", "tone", "shadow", "slanted", "arch", "bulge", "brush", "tremble",
        "cracked")


@pytest.fixture(scope="module")
def font_path() -> str:
    spec = find_font()
    if spec is None or not spec.path:
        pytest.skip("no font file on this computer")
    return spec.path


def _font(path: str, size: int):
    return styled_font(Lettering(path), size)


def _picture(path: str, em: int, effects: Effects, text: str = "WHOOSH", at: tuple[float, float] = (20.0, 30.0),
             timings=None):
    return apply([Run(_font(path, em), text, at[0], at[1])], effects, em, (0, 0, 0), None, False, None, timings)


def _coverage(picture, shape: tuple[int, int]) -> np.ndarray:
    """The picture's coverage placed on a canvas of *shape* whose top left is the output pixel (0, 0)."""
    out = np.zeros(shape, np.float32)
    if picture is None:
        return out
    a = picture.premultiplied[..., 3]
    h, w = a.shape
    x0, y0 = picture.x0, picture.y0
    ix0, iy0, ix1, iy1 = max(0, x0), max(0, y0), min(shape[1], x0 + w), min(shape[0], y0 + h)
    out[iy0:iy1, ix0:ix1] = a[iy0 - y0:iy1 - y0, ix0 - x0:ix1 - x0]
    return out


def _on_white(picture, size: tuple[int, int]) -> np.ndarray:
    image = Image.new("RGB", size, (255, 255, 255))
    compose.lay(image, picture)
    return np.asarray(image).astype(int)


# ------------------------------------------------------------------ settings

def test_the_presets_are_the_kept_set_and_read_back_as_written():
    assert tuple(PRESETS) == KEPT
    for name, effects in PRESETS.items():
        text = json.dumps(effects.to_json())
        assert Effects.from_json(json.loads(text)) == effects, name
        assert effects.checked() == effects, name
        assert not effects.plain, name
    # (only the treatments draw anything random: another variation changes nothing else)
    assert [n for n, e in PRESETS.items() if e.random] == ["brush", "tremble", "cracked"]


def test_defaults_are_left_out_and_no_effect_is_plain():
    assert Effects().to_json() == {"v": 1}
    assert Effects.from_json({"v": 1}) == Effects()
    assert Effects().plain
    assert Effects(seed=12, warp=Warp(wavelength=7.0)).plain  # (a seed or a wavelength alone changes nothing)
    assert not Effects(strokes=(Stroke(),)).plain
    assert not Effects(letters=(Letter(0),)).plain
    assert not Effects(skew=10.0).plain and not Effects(width=1.2).plain
    assert Effects(skew=10.0).shaped and not Effects(skew=10.0).per_letter
    assert Effects.from_json({"v": 99, "future": {"thing": 1}, "seed": 4}) == Effects(seed=4)


HOSTILE = {
    "v": "one", "seed": 10 ** 400, "unknown": [1, 2, 3],
    "paint": {"kind": "plasma", "colour": "red; drop", "angle": float("nan"), "pitch": 1e9, "density": -5,
              "opacity": True, "ground": "#12345", "stops": [[0, "#zzzzzz"], [2, "#ffffff"], "x", [0.5], None]},
    "strokes": [{"width": 1e9, "join": "bevel", "colour": 7}, "bad", None, {"width": float("inf")}]
               + [{"width": 0.1}] * 20,
    "letters": [{"index": i, "dx": 1e9, "rotate": -1e9, "sx": 0} for i in range(10_000)]
               + [{"index": -3}, {"index": 1e30}, {"index": "2"}, {"index": True}],
    "filters": [{"kind": k, "strength": 1e9, "scale": -1, "angle": 1e300} for k in ("cracks", "tremble", "dry-brush")]
               * 20 + [{"kind": "melt"}],
    "warp": {"arc": 1e9, "wave": -1e9, "wavelength": 0, "bulge": "far"},
    "shadow": {"dx": 1e9, "dy": float("-inf"), "colour": None, "depth": "yes"},
    "ramp": 0, "skew": 1e9, "width": 0,
}


def test_hostile_settings_are_brought_within_bounds():
    e = Effects.from_json(json.loads(json.dumps(HOSTILE)))
    assert e.seed == 0  # (an integer past every float is no number)
    assert e.paint == Paint(pitch=1.0, density=0.05)  # (unknown kind, colour, ground, NaN, a bool: the defaults)
    assert e.paint.stops == ()  # (one good stop is no gradient)
    # (the list cut to its most, then what is no stroke left out: a width past every number is the default's)
    assert e.strokes == (Stroke(width=0.5),)
    assert len(Effects.from_json({"strokes": [{"width": 0.1}] * 20}).strokes) == MAX_STROKES
    assert len(e.letters) == MAX_LETTERS
    assert [a.index for a in e.letters] == list(range(MAX_LETTERS))
    assert all(a.dx == 2.0 and a.rotate == -180.0 and a.sx == 0.2 for a in e.letters)
    assert [f.kind for f in e.filters] == ["tremble", "dry-brush", "cracks"] and len(e.filters) == MAX_FILTERS
    assert all(f.strength == 1.0 and f.scale == 0.02 and -180.0 <= f.angle <= 180.0 for f in e.filters)
    assert (e.warp.arc, e.warp.wave, e.warp.wavelength, e.warp.bulge) == (180.0, -0.5, 0.5, 0.0)
    assert e.shadow == Shadow(dx=1.0, dy=0.06, colour="black", depth=False)  # (-inf no number; "yes" no bool)
    assert (e.ramp, e.skew, e.width) == (0.25, 45.0, 0.5)
    json.dumps(e.to_json(), allow_nan=False)  # (nothing that is not plain JSON)
    assert Effects.from_json(e.to_json()) == e
    for junk in (None, [], "effects", 3, {"paint": [1]}, {"strokes": {"width": 1}}, {"letters": "abc"}):
        assert Effects.from_json(junk).plain


# what a development build of 2.6.0 wrote: effects no longer offered, among the ones kept
DEV_BUILD = {
    "v": 1, "seed": 9, "paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.08}],
    "shadow": {"dx": 0.07, "dy": 0.07, "colour": "black", "blur": 0.15},
    "glow": {"size": 0.1, "blur": 0.2, "colour": "#ff0000"}, "extrude": {"depth": 0.12, "angle": -45},
    "jitter": {"shift": 0.04, "rotate": 6}, "baseline": 0.1, "baseline_length": 3.0,
    "warp": {"arc": 30, "shear": 0.2, "corners": [0.1] * 8, "path": [0, 1, 0.3, 0, 0.7, 0, 1, 1]},
    "filters": [{"kind": "speed", "strength": 0.6, "angle": 180}, {"kind": "shake", "strength": 0.5},
                {"kind": "rough", "strength": 0.5, "spatter": 0.7}, {"kind": "contrast", "strength": 0.6},
                {"kind": "cracks", "strength": 0.5, "spatter": 0.3}],
}


def test_fields_no_longer_offered_are_read_and_left_out():
    """2.6.0 is the first version with drawn lettering: a development build's settings - a glow, a blurred shadow,
    an extrude, a jitter, a baseline wave, a shear, a perspective, a path, speed lines, a shake, a rough edge with its
    splatter, thick and thin - are read without them, no error, the rest as written."""
    got = Effects.from_json(json.loads(json.dumps(DEV_BUILD)))
    assert got == Effects(seed=9, paint=Paint(colour="black"), strokes=(Stroke(colour="white", width=0.08),),
                          shadow=Shadow(dx=0.07, dy=0.07), warp=Warp(arc=30.0),
                          filters=(Filter(kind="cracks", strength=0.5, scale=0.08),))
    assert set(got.to_json()) <= {"v", "seed", "paint", "strokes", "shadow", "warp", "filters"}


def test_settings_made_in_code_are_drawn_as_a_file_would_have_them():
    wide = Effects(strokes=(Stroke(colour="#FF0000", width=99.0, join="star"),))
    assert wide.checked().strokes == (Stroke(colour="#ff0000", width=0.5),)
    assert Effects(paint="bad").checked() == Effects()  # (settings that cannot even be written: none)


def test_hostile_settings_draw_in_bounded_time(font_path):
    e = Effects.from_json(HOSTILE)
    clock = time.perf_counter()
    picture = _picture(font_path, 40, e, "BOOM")
    assert time.perf_counter() - clock < 20.0
    assert picture is None or picture.premultiplied.size <= compose.MAX_PIXELS * 4


# ------------------------------------------------------------------ determinism and size

def test_the_same_seed_gives_the_same_picture(font_path):
    e = PRESETS["cracked"]
    a, b = _picture(font_path, 80, e), _picture(font_path, 80, e)
    assert (a.x0, a.y0, a.bounds) == (b.x0, b.y0, b.bounds)
    assert np.array_equal(a.premultiplied, b.premultiplied)
    other = _picture(font_path, 80, Effects.from_json({**e.to_json(), "seed": e.seed + 1}))
    assert not np.array_equal(_coverage(a, (200, 700)), _coverage(other, (200, 700)))


RESOLUTION_CASES = {
    "dry-brush": {"filters": [{"kind": "dry-brush", "strength": 0.6, "scale": 0.05, "angle": -30}]},
    "tremble": {"filters": [{"kind": "tremble", "strength": 0.6, "scale": 0.1}]},
    "cracks": {"filters": [{"kind": "cracks", "strength": 0.7, "scale": 0.2, "angle": -60}]},
    "tone": {"paint": {"kind": "tone", "pitch": 0.1, "density": 0.4, "angle": 30}},
    "warp": {"warp": {"arc": 40, "bulge": 0.3}},
    "skew-and-width": {"skew": 15, "width": 1.3, "ramp": 1.2},
    "depth": {"shadow": {"dx": 0.1, "dy": 0.06, "depth": True}},
}


_GAPS: dict[tuple, tuple[float, float]] = {}
RESOLUTION_TEXT = "WO"  # (two letters: a font's advances at two sizes, in whole pixels, drift apart along a word)


def _gap(path: str, settings: dict, ems: tuple[int, int], text: str = RESOLUTION_TEXT) -> tuple[float, float]:
    """How far apart the lettering at the smaller size and the lettering at twice it averaged down are: the mean
    difference of their coverage where either has ink, and the overlap of their solid parts (intersection over
    union)."""
    known = (path, json.dumps(settings, sort_keys=True), ems, text)
    if known not in _GAPS:
        e = Effects.from_json({"seed": 5, "paint": {"colour": "black"}, **settings})
        small_em, big_em = ems
        shape = (int(small_em * 3.2), int(small_em * (1.6 + 1.0 * len(text))))
        at = (small_em * 0.6, small_em * 0.9)
        small = _coverage(_picture(path, small_em, e, text, at), shape)
        big = _coverage(_picture(path, big_em, e, text, (at[0] * 2, at[1] * 2)), (shape[0] * 2, shape[1] * 2))
        down = cv2.resize(big, (shape[1], shape[0]), interpolation=cv2.INTER_AREA)
        union = (small > 0.02) | (down > 0.02)
        assert union.any()
        solid = (small >= 0.5) | (down >= 0.5)
        _GAPS[known] = (float(np.abs(small - down)[union].mean()),
                        float(((small >= 0.5) & (down >= 0.5)).sum() / max(1, solid.sum())))
    return _GAPS[known]


@pytest.mark.parametrize("name", list(RESOLUTION_CASES))
@pytest.mark.parametrize("ems", [(30, 60), (70, 140)])
def test_twice_the_size_brought_down_looks_the_same(font_path, name, ems):
    """The lettering at twice the size, averaged down to the size, against the lettering drawn at that size: the
    treatments' noise lies in em space, so their detail is the same detail. The font's own drawing at two sizes
    differs already (its hinting, its advances in whole pixels), measured with no effect; the effects add little to
    that."""
    base_diff, base_iou = _gap(font_path, {}, ems)
    diff, iou = _gap(font_path, RESOLUTION_CASES[name], ems)
    assert diff < base_diff + 0.08, (diff, iou, base_diff, base_iou)
    assert iou > base_iou - 0.12, (diff, iou, base_diff, base_iou)


# ------------------------------------------------------------------ the stages measured

def _rows_of(mask: np.ndarray) -> np.ndarray:
    return np.flatnonzero(mask.any(axis=1))


def _run_left_of(row: np.ndarray, start: int) -> int:
    """How many pixels of *row* (booleans) are set going left from *start*."""
    n = 0
    while start - n >= 0 and row[start - n]:
        n += 1
    return n


def test_strokes_have_their_widths(font_path):
    em = 100
    e = Effects.from_json({"paint": {"colour": "black"},
                           "strokes": [{"colour": "#0000ff", "width": 0.05}, {"colour": "#ff0000", "width": 0.1}]})
    picture = _picture(font_path, em, e, "I", (60, 20))
    rgb = _on_white(picture, (260, 200))
    black = (rgb.sum(axis=2) < 150)
    red = (rgb[..., 0] > 160) & (rgb[..., 1] < 90) & (rgb[..., 2] < 90)
    blue = (rgb[..., 2] > 160) & (rgb[..., 0] < 90) & (rgb[..., 1] < 90)
    rows = _rows_of(black)
    y = int(rows[len(rows) // 2])  # the stem's middle
    left = int(np.flatnonzero(black[y])[0])
    width_red = _run_left_of(red[y], left - 1)
    width_blue = _run_left_of(blue[y], left - 1 - width_red - 1)  # (one blended pixel between the rings)
    assert abs(width_red + 1 - 10) <= 1.5, width_red
    assert abs(width_blue + 1 - 5) <= 1.5, width_blue


def test_a_ring_is_as_wide_as_asked_exactly():
    square = np.zeros((120, 120), np.float32)
    square[40:80, 40:80] = 1.0
    for r in (3.0, 7.5, 12.0):
        ring = grown(sdf(square), r)
        row = ring[60]
        covered = float(row[:40].sum())  # the ring's coverage left of the square
        assert abs(covered - r) < 0.51, (r, covered)


def test_a_mitred_corner_is_square_and_a_round_one_round():
    square = np.zeros((160, 160), np.float32)
    square[50:110, 50:110] = 1.0
    r = 12.0
    dist = sdf(square)
    round_ring = grown(dist, r)
    corners = compose._corners(square, 100.0)
    assert sum(len(points) for points, _a, _b in corners) == 4
    mitred = np.maximum(round_ring, compose._miter(square.shape, corners, r))
    probe = (50 - int(r * 0.9), 50 - int(r * 0.9))  # outside the top left corner, within the square's corner
    assert round_ring[probe] < 0.05
    assert mitred[probe] > 0.95
    assert np.allclose(mitred[80, :], round_ring[80, :])  # (a side is the same either way)


def test_the_shadow_lies_where_it_is_sent(font_path):
    em = 100
    e = Effects.from_json({"paint": {"colour": "black"},
                           "shadow": {"dx": 0.1, "dy": 0.05, "colour": "#0000ff", "opacity": 1.0}})
    rgb = _on_white(_picture(font_path, em, e, "I", (60, 20)), (260, 220))
    black = rgb.sum(axis=2) < 150
    blue = (rgb[..., 2] > 160) & (rgb[..., 0] < 90)
    ink = black | blue
    bx = np.flatnonzero(black.any(axis=0))
    ix, iy = np.flatnonzero(ink.any(axis=0)), np.flatnonzero(ink.any(axis=1))
    by = np.flatnonzero(black.any(axis=1))
    assert abs((ix[-1] - bx[-1]) - 10) <= 1
    assert abs((iy[-1] - by[-1]) - 5) <= 1
    assert ix[0] == bx[0] and iy[0] == by[0]  # (nothing of it up or to the left)


def test_a_shadow_with_depth_fills_the_way_to_it(font_path):
    """Depth: every copy from the letters to the shadow's laid together - a solid drop, one hard colour (an outline
    in the layer), as far as the shadow alone goes; the shadow alone leaves white between a thin stem and its copy."""
    em = 100
    flat = Effects.from_json({"paint": {"colour": "black"}, "shadow": {"dx": 0.3, "dy": 0.0, "colour": "#0000ff"}})
    deep = Effects.from_json({**flat.to_json(), "shadow": {**flat.shadow.to_json(), "depth": True}})
    rows = []
    for e in (flat, deep):
        rgb = _on_white(_picture(font_path, em, e, "l", (60, 20)), (260, 220))
        black, blue = rgb.sum(axis=2) < 150, (rgb[..., 2] > 160) & (rgb[..., 0] < 90)
        y = int(_rows_of(black)[len(_rows_of(black)) // 2])
        rows.append((black[y], blue[y], np.flatnonzero((black | blue).any(axis=0))))
    (fb, fs, fx), (db, ds, dx) = rows
    assert fx[-1] == dx[-1]  # (as far as the shadow alone)
    right = int(np.flatnonzero(db)[-1])
    shadow_end = int(np.flatnonzero(ds)[-1])
    assert ds[right + 2:shadow_end].all()  # (no gap: the drop is solid)
    assert not fs[right + 2:int(np.flatnonzero(fs)[0])].any() and np.flatnonzero(fs)[0] > right + 3  # (a gap)
    layers = compose.render([Run(_font(font_path, em), "l", 60, 20)], deep, em).layers
    assert [la.role for la in layers] == ["shadow", "fill"] and all(la.solid for la in layers)


def test_a_gradient_runs_from_its_first_colour_to_its_last(font_path):
    e = Effects.from_json({"paint": {"kind": "gradient", "angle": -90,
                                     "stops": [[0, "#ff0000"], [1, "#0000ff"]]}})
    picture = _picture(font_path, 120, e, "HI", (20, 10))
    rgba = picture.rgba
    solid = rgba[..., 3] == 255
    rows = _rows_of(solid)
    top, bottom = rgba[rows[0]][solid[rows[0]]], rgba[rows[-1]][solid[rows[-1]]]
    assert top[:, 0].min() > 220 and top[:, 2].max() < 40, top[:3]
    assert bottom[:, 2].min() > 220 and bottom[:, 0].max() < 40, bottom[:3]


@pytest.mark.parametrize("em", [50, 100])
def test_a_tone_has_its_pitch_in_em(em):
    pitch = 0.2
    c = Canvas((40, 400), 0, -20, 1, float(em), (0.0, 0.0), 0)
    _rgb, cover = paint.field(Paint(kind="tone", pitch=pitch, density=0.3, angle=0.0), (0, 0, 0), c, (0, 0, 400, 40))
    inside = cover[20] > 0.5  # (the row through the dots' middles: v = 0)
    starts = np.flatnonzero(inside[1:] & ~inside[:-1]) + 1
    gaps = np.diff(starts)
    assert len(gaps) >= 3
    assert np.allclose(gaps, pitch * em, atol=1.0), gaps


def test_an_arc_raises_the_middle_and_sinks_the_ends(font_path):
    em = 80
    flat = _coverage(_picture(font_path, em, Effects.from_json({"paint": {"colour": "black"}}), "HHHHHH"),
                     (300, 700))
    arched = _coverage(_picture(font_path, em, Effects.from_json({"paint": {"colour": "black"},
                                                                  "warp": {"arc": 60}}), "HHHHHH"), (300, 700))

    def tops(a: np.ndarray) -> tuple[int, int, int]:
        """The top of the ink at the left end, in the middle and at the right end (bands 0.4 em wide)."""
        cols = np.flatnonzero((a >= 0.5).any(axis=0))
        x0, x1 = int(cols[0]), int(cols[-1]) + 1
        half = int(0.2 * em)

        def top(left: int, right: int) -> int:
            return int(np.flatnonzero((a[:, left:right] >= 0.5).any(axis=1))[0])
        mid = (x0 + x1) // 2
        return top(x0, x0 + 2 * half), top(mid - half, mid + half), top(x1 - 2 * half, x1)

    fl, fm, fr = tops(flat)
    al, am, ar = tops(arched)
    assert am < fm - 3  # the middle risen
    assert al > fl + 3 and ar > fr + 3  # the ends sunk
    assert am < al and am < ar


def test_a_stacked_column_is_bent_down_its_length(font_path):
    em = 40
    arch = PRESETS["arch"]
    a = _coverage(apply([Run(_font(font_path, em), "I", 80, 60 + k * em) for k in range(4)], arch, em, vertical=True),
                  (400, 200))
    rows = np.nonzero(a.max(axis=1) >= 0.5)[0]
    assert rows.size and np.ptp(rows) > 2 * em  # (the arch bows the column: it still runs down the box)


def _stem_lean(a: np.ndarray, em: float) -> float:
    """How far right the middle of an upright stem's top third lies of its foot's (pixels)."""
    ys, xs = np.nonzero(a >= 0.5)
    top, bottom = ys.min(), ys.max()
    third = (bottom - top) / 3.0
    return float(xs[ys <= top + third].mean() - xs[ys >= bottom - third].mean())


def test_the_skew_leans_the_letters_and_the_width_widens_them(font_path):
    """A skew leans each letter about its own middle - the top of an upright stem moved right of its foot by the tan
    of the angle times the height between them -, the letters staying where they stood; a width ratio makes the
    letters and the room between them wider about the line's middle, their height as it was."""
    em = 80
    plain = Effects.from_json({"paint": {"colour": "black"}})
    a = _coverage(_picture(font_path, em, plain, "l", (60, 30)), (200, 220))
    b = _coverage(_picture(font_path, em, replace(plain, skew=20.0), "l", (60, 30)), (200, 220))
    ys = np.nonzero(b >= 0.5)[0]
    want = math.tan(math.radians(20.0)) * (ys.max() - ys.min()) * 2.0 / 3.0  # (between the thirds' middles)
    assert abs(_stem_lean(a, em)) < 1.5
    assert abs(_stem_lean(b, em) - want) < 0.15 * want + 1.0, (_stem_lean(b, em), want)
    assert abs(np.nonzero(a >= 0.5)[1].mean() - np.nonzero(b >= 0.5)[1].mean()) < 1.5  # (it leant where it stood)
    word = "HHHH"
    flat = _coverage(_picture(font_path, em, plain, word, (200, 30)), (200, 900))
    wide = _coverage(_picture(font_path, em, replace(plain, width=1.5), word, (200, 30)), (200, 900))
    cols_f, cols_w = np.flatnonzero((flat >= 0.5).any(axis=0)), np.flatnonzero((wide >= 0.5).any(axis=0))
    assert abs((cols_w[-1] - cols_w[0]) - 1.5 * (cols_f[-1] - cols_f[0])) <= 3
    assert abs((cols_w[-1] + cols_w[0]) - (cols_f[-1] + cols_f[0])) <= 3  # (about the line's middle)
    rows_f, rows_w = _rows_of(flat >= 0.5), _rows_of(wide >= 0.5)
    assert (rows_f[0], rows_f[-1]) == (rows_w[0], rows_w[-1])


def test_one_letter_moved_moves_that_letter_alone(font_path):
    em = 60
    font = _font(font_path, em)
    text = "HAMBURG"
    at = (20.0, 30.0)
    still = Effects.from_json({"paint": {"colour": "black"}, "letters": [{"index": 2}]})
    moved = Effects.from_json({"paint": {"colour": "black"}, "letters": [{"index": 2, "dy": 0.5, "rotate": 10}]})
    a = _coverage(apply([Run(font, text, *at)], still, em), (200, 600))
    b = _coverage(apply([Run(font, text, *at)], moved, em), (200, 600))
    _piece, dx, adv = letters_of(font, text)[2]
    x0, x1 = int(at[0] + dx - 0.35 * em), int(math.ceil(at[0] + dx + adv + 0.35 * em))
    changed = np.flatnonzero((np.abs(a - b) > 1e-6).any(axis=0))
    assert changed.size
    assert changed.min() >= x0 and changed.max() < x1, (changed.min(), changed.max(), x0, x1)

    def mid_y(c: np.ndarray) -> float:  # the letter itself went down by half an em
        ys = np.nonzero(c[:, int(at[0] + dx + 2):int(at[0] + dx + adv - 2)] >= 0.5)[0]
        return float(ys.mean())
    assert abs(mid_y(b) - mid_y(a) - 0.5 * em) < 0.12 * em


def test_the_bounds_hold_all_the_ink(font_path):
    e = Effects.from_json({"seed": 3, "paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.08}],
                           "shadow": {"dx": 0.3, "dy": 0.2, "opacity": 0.8, "depth": True}, "skew": -20,
                           "filters": [{"kind": "tremble", "strength": 0.8, "scale": 0.1}], "warp": {"arc": 50}})
    picture = _picture(font_path, 70, e, "WHOOSH", (300, 150))
    before = np.full((450, 1000, 3), 128, np.uint8)
    image = Image.fromarray(before)
    changed_box = compose.lay(image, picture)
    after = np.asarray(image)
    ys, xs = np.nonzero((after != before).any(axis=2))
    x0, y0, x1, y1 = picture.bounds
    assert xs.min() >= x0 and xs.max() < x1 and ys.min() >= y0 and ys.max() < y1
    assert changed_box == picture.bounds
    a = picture.premultiplied[..., 3]
    seen = a >= 0.5 / 255.0
    assert seen[:, x0 - picture.x0].any() and seen[:, x1 - 1 - picture.x0].any()  # (tight)
    assert seen[y0 - picture.y0].any() and seen[y1 - 1 - picture.y0].any()


def test_the_rgba_is_the_premultiplied_picture_unmultiplied(font_path):
    picture = _picture(font_path, 50, replace(PRESETS["shadow"], shadow=Shadow(opacity=0.5)), "BOOM")
    rgba = picture.rgba.astype(np.float32) / 255.0
    prem = picture.premultiplied
    assert np.abs(rgba[..., 3] - prem[..., 3]).max() <= 0.5 / 255 + 1e-6
    solid = prem[..., 3] > 0.2
    assert np.abs(rgba[..., :3][solid] * prem[..., 3:4][solid] - prem[..., :3][solid]).max() < 0.01


def test_polygons_trace_the_layers(font_path):
    """Every layer is one colour, a gradient or a screen with hard edges: the polygons carry the whole look - a fill
    of tone, lines or hatch as its screen (its lattice through the em space's origin) over the area it fills."""
    em = 60
    box = (0.0, 0.0, 400.0, 150.0)
    e = Effects.from_json({"paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.1}],
                           "shadow": {"dx": 0.05, "dy": 0.05, "opacity": 1}})
    out = outline_polygons([Run(_font(font_path, em), "BOO", 30, 30)], e, em, box=box)
    assert [s.role for s in out.shapes] == ["shadow", "stroke", "fill"]
    fill = out.shapes[-1]
    assert fill.colour == "#000000" and fill.screen is None and fill.gradient is None
    assert any(len(poly) > 1 for poly in fill.polygons)  # ("B" and "O" have holes)
    xs = [x for poly in fill.polygons for ring in poly for x, _y in ring]
    assert 0.0 < min(xs) and max(xs) < 1.0
    for kind, want in (("tone", "dots"), ("lines", "lines"), ("hatch", "hatch")):
        settings = Effects(paint=Paint(kind=kind, colour="#102030", ground="white", pitch=0.2, density=0.3, angle=30))
        toned = outline_polygons([Run(_font(font_path, em), "BOO", 30, 30)], settings, em, box=box)
        screen = toned.shapes[-1].screen
        assert screen is not None and screen.kind == want and screen.ink == "#102030" and screen.ground == "#ffffff"
        (ox, oy), (ax, ay) = screen.origin, screen.ends[0]
        assert math.hypot((ax - ox) * 400.0, (ay - oy) * 150.0) == pytest.approx(0.2 * em, abs=1e-3)  # (its pitch)
        assert math.degrees(math.atan2(-(ay - oy) * 150.0, (ax - ox) * 400.0)) == pytest.approx(30.0, abs=1e-3)
        share = math.sqrt(0.3 / math.pi) if kind == "tone" else 0.3
        assert screen.share == pytest.approx(share, abs=1e-5)


def test_effects_take_little_time(font_path):
    """A word of six letters at 120 pixels with two strokes, a treatment and a warp: under 60 ms on the development
    computer (the bound here leaves room for slower ones)."""
    e = Effects.from_json({"seed": 1, "paint": {"colour": "black"},
                           "strokes": [{"colour": "black", "width": 0.04}, {"colour": "white", "width": 0.08}],
                           "filters": [{"kind": "tremble", "strength": 0.5, "scale": 0.1}], "warp": {"arc": 30}})
    _picture(font_path, 120, e)  # (the font loaded)
    best = math.inf
    for _ in range(3):
        timings: dict[str, float] = {}
        clock = time.perf_counter()
        _picture(font_path, 120, e, timings=timings)
        best = min(best, time.perf_counter() - clock)
        assert set(timings) >= {"shape", "warp", "filters", "paint", "strokes", "shadow", "compose"}
    assert best < 0.25, best


# ------------------------------------------------------------------ the typesetter's hook

def _region(w: int, h: int, x0: int = 30, y0: int = 40, angle: float = 0.0) -> TextRegion:
    yy, xx = np.mgrid[0:h, 0:w]
    inside = ((xx + 0.5 - w / 2) / (w / 2)) ** 2 + ((yy + 0.5 - h / 2) / (h / 2)) ** 2 <= 1.0
    region = TextRegion(x0, y0, x0 + w, y0 + h, (inside * 255).astype(np.uint8),
                        (x0 + w // 4, y0 + h // 4, x0 + 3 * w // 4, y0 + 3 * h // 4), translated_text="x",
                        status="translated")
    region.angle = angle
    return region


def _lettered(case: dict, effects) -> tuple[np.ndarray, object]:
    w, h = case["mask"]
    region = _region(w, h, angle=case.get("angle", 0.0))
    language = case.get("language", "English")
    font = find_font("", None, case["text"], language).path
    image = Image.new("RGB", (w + 60, h + 80), (255, 255, 255))
    done = letter_text(image, region, case["text"], font, 9, 64, 1.12, False, (255, 255, 255), False, language,
                       None, None, direction=case.get("direction", ""), large=case.get("large"), effects=effects)
    return np.asarray(image).copy(), done


def _recorded(case: dict, effects) -> tuple[np.ndarray, object, list]:
    """`_lettered`, and the calls its drawing made (`render.recorder`)."""
    from taslation.render import recorder

    w, h = case["mask"]
    region = _region(w, h, angle=case.get("angle", 0.0))
    if case.get("kind"):
        region.kind = case["kind"]
    language = case.get("language", "English")
    font = case.get("font") or find_font("", None, case["text"], language).path
    image = Image.new("RGB", (w + 60, h + 80), (255, 255, 255))
    with recorder.recorded(image) as calls:
        done = letter_text(image, region, case["text"], font, 9, case.get("top", 64), 1.12, False, (255, 255, 255),
                           False, language, None, None, effects=effects)
    return np.asarray(image).copy(), done, calls


def _drawn_plain(calls: list, shape: tuple[int, ...]) -> np.ndarray:
    """The runs of *calls* drawn plain, black, on a white image of *shape*: the plain letters where the drawn
    lettering has its lines."""
    image = Image.new("RGB", (shape[1], shape[0]), (255, 255, 255))
    for call in calls:
        for r in call.runs:
            r.font.draw(image, r.x, r.y, r.text, (0, 0, 0))
    return np.asarray(image).copy()


HOOK_CASES = {
    "horizontal": {"text": "What are you doing here at this hour?", "mask": (220, 200)},
    "stressed": {"text": "Don't you *dare* touch that.", "mask": (200, 160)},
    "slanted": {"text": "We split up at the river.", "mask": (240, 200), "angle": 12.0},
    "turned-down": {"text": "What are you doing here?", "mask": (90, 300), "direction": "down"},
    "stacked": {"text": "ゴゴゴゴ", "mask": (120, 300), "direction": "stacked", "language": "Japanese"},
    "larger-part": {"text": "This is BIG news!", "mask": (240, 200), "large": (8, 11, 1.6)},
}
# everything that changes a line's room at once: a rim, a shadow, a lean, a size ramp, an arc
ALL_AT_ONCE = Effects.from_json({"paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.08}],
                                 "shadow": {"dx": 0.07, "dy": 0.07}, "skew": 12, "ramp": 1.25, "warp": {"arc": 30}})


def _skip_without_glyphs(case: dict) -> None:
    spec = find_font("", None, case["text"], case.get("language", "English"))
    if spec is None or not spec.path or not can_draw(spec.path, case["text"].replace("*", "")):
        pytest.skip("no font for this script on this computer")


@pytest.mark.parametrize("name", list(HOOK_CASES))
def test_no_effect_is_the_lettering_as_it_always_was(name):
    case = HOOK_CASES[name]
    _skip_without_glyphs(case)
    want, done = _lettered(case, None)
    for nothing in (Effects(), Effects(seed=77, warp=Warp(wavelength=9.0)), Effects.from_json({"v": 1})):
        got, again = _lettered(case, nothing)
        assert np.array_equal(got, want), name
        assert (again.size, again.flags, again.won) == (done.size, done.flags, done.won)


@pytest.mark.parametrize("name", list(HOOK_CASES))
def test_effects_letter_near_the_plain_size_and_change_the_picture(name):
    """Drawn lettering is fitted as its effects draw it: about as large as the plain lettering (the arc bends the
    block and the rings and shadow reach past the letters; the size ramp sets the first letters smaller); stacked
    lettering is fitted as without them."""
    case = HOOK_CASES[name]
    _skip_without_glyphs(case)
    plain, done = _lettered(case, None)
    effected, again = _lettered(case, ALL_AT_ONCE)
    assert 0.7 * done.size <= again.size <= 1.15 * done.size, (name, again.size, done.size)
    if name == "stacked":
        assert (again.size, again.flags, again.won) == (done.size, done.flags, done.won)
    assert not np.array_equal(plain, effected)
    dark = (effected.sum(axis=2) < 200).sum()
    assert dark > 0.5 * (plain.sum(axis=2) < 200).sum()  # (the letters are there, not lost)


def test_effects_on_a_formatted_text_that_overflows_stay_in_the_region(font_path):
    from taslation.render.typeset import TextFormat

    region = _region(100, 80)
    image = Image.new("RGB", (200, 200), (255, 255, 255))
    letter_text(image, region, "Why on earth did you weld the hatch shut?", font_path, 9, 64, 1.12, False,
                (255, 255, 255), False, "English", None, TextFormat("left", "top", 20, 0.0, None),
                effects=PRESETS["shadow"])
    arr = np.asarray(image)
    ys, xs = np.nonzero((arr != 255).any(axis=2))
    assert xs.size
    assert xs.min() >= region.x0 and xs.max() < region.x1 and ys.min() >= region.y0 and ys.max() < region.y1


def test_draw_lines_lays_one_picture(font_path):
    image = Image.new("L", (300, 120), 255)
    font = _font(font_path, 40)
    changed = draw_lines(image, [Run(font, "BOOM", 20, 20), Run(font, "BANG", 20, 65)], PRESETS["tremble"], 40)
    assert changed is not None
    arr = np.asarray(image)
    assert (arr < 128).sum() > 500


# ------------------------------------------------------------------ word spaces and small sizes

SPACED = {"Latin": ("of balloons and dreams", "English"), "Cyrillic": ("из клуба и мечты", "Russian")}
LUMA = np.array([0.299, 0.587, 0.114])


def _spaced_font(script: str) -> str:
    text, language = SPACED[script]
    spec = find_font("", None, text, language)
    if spec is None or not spec.path or not can_draw(spec.path, text):
        pytest.skip("no font for this script on this computer")
    return spec.path


def _placed(a: np.ndarray, x0: int, y0: int, shape: tuple[int, int]) -> np.ndarray:
    out = np.zeros(shape, a.dtype)
    h, w = a.shape
    ix0, iy0, ix1, iy1 = max(0, x0), max(0, y0), min(shape[1], x0 + w), min(shape[0], y0 + h)
    out[iy0:iy1, ix0:ix1] = a[iy0 - y0:iy1 - y0, ix0 - x0:ix1 - x0]
    return out


def _down(a: np.ndarray, ss: int) -> np.ndarray:
    h, w = a.shape[0] // ss, a.shape[1] // ss
    return a[:h * ss, :w * ss].reshape(h, ss, w, ss).mean(axis=(1, 3))


def _no_specks(ink: np.ndarray, em: float) -> np.ndarray:
    """*ink* without the bits smaller than a fifth of an em square (a crack's chips, a brush's flecks)."""
    n, lab, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= (0.2 * em) ** 2
    return keep[lab]


def _gap_runs(ink: np.ndarray, em: float) -> list[tuple[int, int]]:
    """The gaps along one line of *ink*, left to right, as (first column, width in pixels): runs of columns with no
    ink within a fifth of an em of the line's middle there (its running middle: an arc or a wave moves it)."""
    ys = np.arange(ink.shape[0])[:, None]
    kernel = np.ones(2 * max(1, int(0.75 * em)) + 1)
    weight = np.convolve(ink.sum(axis=0).astype(float), kernel, "same")
    middle = np.where(weight > 0, np.convolve((ink * ys).sum(axis=0), kernel, "same") / np.maximum(weight, 1e-9), 0)
    core = (ink & (np.abs(ys - middle[None, :]) <= 0.2 * em)).any(axis=0)
    filled = np.flatnonzero(core)
    gaps, run = [], 0
    for x in range(filled[0], filled[-1] + 1) if filled.size else []:
        if not core[x]:
            run += 1
        elif run:
            gaps.append((x - run, run))
            run = 0
    return gaps


def _word_gaps(ink: np.ndarray, em: float, count: int) -> list[int]:
    """The *count* widest gaps (pixels) along one line of *ink* (`_gap_runs`), widest first."""
    return sorted((g for _x, g in _gap_runs(ink, em)), reverse=True)[:count]


def _gap_at(ink: np.ndarray, em: float, x: int) -> tuple[int, int]:
    """The gap along one line of *ink* (`_gap_runs`) that holds column *x*, as (first column, width); (x, 0) where
    there is ink there."""
    return next(((x0, g) for x0, g in _gap_runs(ink, em) if x0 <= x < x0 + g), (x, 0))


def _letters(runs, effects, em: float, shape: tuple[int, int]) -> np.ndarray:
    """The letters alone (no rim, no shadow) as the effects draw them, placed and shaped by *effects* (`_geometry`;
    with none, where the plain lettering has them): the fill's silhouette, of the letters' outlines. (Not the plain
    lettering's own drawing: the face's hints can draw a small size's word gap a pixel wider than its outlines leave
    it, which no effect drawn from the outlines keeps - Arial Bold at 13 px, the gap of "Беги отсюда": 6 px hinted,
    5.0 px of the outlines; Comic Sans Bold 6 px hinted, 6.75 px of the outlines; measured 2026-12-14.)"""
    drawn = compose.render(runs, effects, em)
    c = drawn.canvas
    return _no_specks(_placed(_down(drawn.shape, c.ss) >= 0.5, c.left // c.ss, c.top // c.ss, shape), em)


def _shown(runs, effects, em: float, shape: tuple[int, int]) -> np.ndarray:
    """What of black lettering with *effects* shows on white: its pixels nearer its darkest than white."""
    picture = apply(runs, effects, em, (0, 0, 0), None)
    lum = (picture.premultiplied[..., :3] + (1.0 - picture.premultiplied[..., 3:4])) @ LUMA
    return _no_specks(_placed(lum < (1.0 + lum.min()) / 2.0, picture.x0, picture.y0, shape), em)


def _uncracked(effects: Effects) -> Effects:
    """*effects* without their cracks. A crack only knocks ink out - of the fill, the rings and the shadow alike
    (`filters.cracks`) - so it can only widen a gap; but it can break a short word into bits smaller than the specks
    the gaps are measured without (`_no_specks`), and the word is then not there to stand apart from the next: "из"
    under "cracked" in Arial Bold at 32 px, the widest gaps then [16, 13, 6] against [14, 13, 12] wanted, the 6 one
    inside "клуба" (measured 2026-12-14)."""
    return replace(effects, filters=tuple(f for f in effects.filters if f.kind != "cracks"))


def _geometry(effects: Effects) -> Effects:
    """*effects*' placing and shaping of the letters alone: where its letters go and how they lean and stretch, with
    nothing drawn round them."""
    return Effects(seed=effects.seed, letters=effects.letters, ramp=effects.ramp, skew=effects.skew,
                   width=effects.width, warp=effects.warp)


@pytest.mark.parametrize("name", list(PRESETS))
def test_every_preset_keeps_the_spaces_between_words(name):
    """A line "To the Astronomy Club" came out "Tothe": the size ramp packed the letters back to back, and rims and a
    shadow grew the words into their spaces. What shows of the words on a white bubble stands at least three quarters
    as far apart as the same letters placed and shaped the same way with no effect, in Latin and Cyrillic, small and
    large."""
    effects = PRESETS[name]
    for script, (text, _language) in SPACED.items():
        path = _spaced_font(script)
        for em in (14, 20, 32):
            runs = [Run(_font(path, em), text, 3 * em, 2.5 * em)]
            shape = (int(6 * em), int(len(text) * em * 1.2 + 8 * em))
            geometry = _geometry(effects)
            want = [g for g in _word_gaps(_letters(runs, geometry, em, shape), em,
                                          text.count(" ")) if g >= 0.25 * em]
            got = _word_gaps(_shown(runs, _uncracked(effects), em, shape), em, len(want))
            assert want and len(got) == len(want), (name, script, em, got, want)
            assert min(g / w for g, w in zip(got, want)) >= 0.75, (name, script, em, got, want)


@pytest.mark.parametrize("name", list(PRESETS))
def test_every_preset_keeps_the_spaces_between_words_on_a_drawing(name):
    """On a drawing every ring shows, the white ones too: the words' ink stands at least 0.7 times as far apart as
    the plain lettering's there - the same letters with its automatic outline - wherever that leaves a gap at all.
    (It once had to leave 0.2 em: a face with a narrow space leaves less - Arial Bold at 20 px under arch and slanted,
    its letters' word gaps 5 to 8 px, 1 to 4 px past the outline, where the effects' are 6 to 8 px; measured
    2026-12-14.)"""
    effects = PRESETS[name]
    outline = ((255, 255, 255), 2)
    for script, (text, _language) in SPACED.items():
        path = _spaced_font(script)
        for em in (20, 32):
            runs = [Run(_font(path, em), text, 3 * em, 2.5 * em)]
            shape = (int(6 * em), int(len(text) * em * 1.2 + 8 * em))
            geometry = _geometry(effects)
            letters = _word_gaps(_letters(runs, geometry, em, shape), em, text.count(" "))
            want = [g - 2 * outline[1] for g in letters if g - 2 * outline[1] > 0]
            drawn = compose.render(runs, effects, em, (0, 0, 0), outline)
            c = drawn.canvas
            hard = np.zeros(drawn.shape.shape, np.float32)
            for layer in drawn.layers:
                hard = np.maximum(hard, drawn.shape if layer.role == "fill" else layer.alpha)
            ink = _no_specks(_placed(_down(hard, c.ss) >= 0.5, c.left // c.ss, c.top // c.ss, shape), em)
            got = _word_gaps(ink, em, len(want))
            assert want and len(got) == len(want), (name, script, em, got, want)
            assert min(g / w for g, w in zip(got, want)) >= 0.7, (name, script, em, got, want)


def _spaces_of(run, shape: tuple[int, ...]) -> list[tuple[int, int]]:
    """Where the plain letters of *run* leave each of its spaces (`_drawn_plain`): the middle row and the last column
    of the ink of the words before it, drawn alone - the space's gap starts just past that column."""
    out = []
    for i, ch in enumerate(run.text):
        if ch != " " or run.text[i - 1:i] == " " or not run.text[:i].strip() or not run.text[i:].strip():
            continue
        image = Image.new("RGB", (shape[1], shape[0]), (255, 255, 255))
        run.font.draw(image, run.x, run.y, run.text[:i].rstrip(), (0, 0, 0))
        rows, cols = np.nonzero((np.asarray(image).astype(int) @ LUMA) < 128)
        if cols.size:
            out.append((int(rows.mean()), int(cols.max())))
    return out


def test_a_wrapped_line_in_a_bubble_keeps_its_word_spaces():
    """The line of the report, set in an oval bubble with the presets that widen the spaces most (no arc: the lines
    stay straight, to be measured row by row): at each space of each lettered line, the gap is at least three
    quarters of the plain letters' there (the calls drawn, `render.recorder`, drawn plain). The gaps are found at the
    spaces, not as a line's widest: two letters of a word can stand apart about as far as a narrow space - DejaVu Sans
    Bold's T and o of "To" 7 px, its space 8 px at 24 px; Arial Bold's 7 px, its space 7 px at 26 px - and an effect's
    rims rightly close them (measured 2026-12-14)."""
    text = "To the Astronomy Club—full of balloons and dreams!"
    case = {"text": text, "mask": (230, 200)}
    _skip_without_glyphs(case)
    for name in ("double-outline", "shadow", "hollow", "tremble", "cracked"):  # (no ramp: it scales the spaces)
        effected, again, calls = _recorded(case, PRESETS[name])
        plain = _drawn_plain(calls, effected.shape)
        ink = (plain.astype(int) @ LUMA) < 128
        rows = np.flatnonzero(ink.any(axis=1))
        bands, start = [], rows[0]
        for a, b in zip(rows, rows[1:]):
            if b - a > 2:
                bands.append((start, a + 1))
                start = b
        bands.append((start, rows[-1] + 1))
        assert len(bands) >= 3
        em = float(again.size)
        lum = effected.astype(int) @ LUMA
        dark = lum < (255 + lum.min()) / 2.0
        runs = [r for call in calls for r in call.runs]
        spaces = [s for r in runs for s in _spaces_of(r, effected.shape)]
        assert len(spaces) == sum(len(r.text.strip().split()) - 1 for r in runs) >= 2, (name, spaces)
        for top, bottom in bands:
            line = _no_specks(ink[top:bottom], em)
            shown = _no_specks(dark[max(0, top - 2):bottom + 2], em)
            for row, edge in (s for s in spaces if top <= s[0] < bottom):
                start, want = _gap_at(line, em, edge + 1)
                assert want > 0, (name, top, edge)  # (the plain letters leave the space)
                _x, got = _gap_at(shown, em, start + want // 2)  # (the gap the lettering leaves there)
                assert got >= 0.75 * want, (name, top, edge, got, want)


def test_a_line_without_spaces_is_drawn_as_it_was():
    """Japanese has no spaces between words: its lettering is the same whatever room the spaces would be given."""
    from taslation.render.effects import glyphs

    spec = find_font("", None, "ドドドドーン", "Japanese")
    if spec is None or not spec.path or not can_draw(spec.path, "ドドドドーン"):
        pytest.skip("no Japanese font on this computer")
    for effects in (PRESETS["double-outline"], PRESETS["slanted"],
                    Effects(strokes=(Stroke(colour="white", width=0.1),))):
        runs = [Run(_font(spec.path, 30), "ドドドドーン", 10.0, 10.0)]
        ss = glyphs.supersampling(30, compose.SS_EM)
        a = glyphs.source(runs, effects.checked(), 30, ss, False, 0.0)
        b = glyphs.source(runs, effects.checked(), 30, ss, False, 12.0)
        assert a.left == b.left and a.top == b.top and np.array_equal(a.image, b.image)


def test_the_size_ramp_keeps_the_room_between_letters():
    from taslation.render.effects.glyphs import ramp_shifts

    # two letters 10 wide with 10 between them (a space), both grown twice: 20 wide, 20 between, the middle kept
    shifts = ramp_shifts([(0, 5.0, 10.0), (1, 25.0, 10.0)], {0: 2.0, 1: 2.0})
    left, right = 5.0 + shifts[0], 25.0 + shifts[1]
    assert (right - 10.0) - (left + 10.0) == pytest.approx(20.0)
    assert (left + right) / 2.0 == pytest.approx(15.0)
    # unchanged sizes: nothing moves
    assert all(v == pytest.approx(0.0) for v in ramp_shifts([(0, 5.0, 10.0), (1, 25.0, 10.0)], {}).values())


def test_word_room_counts_what_shows_on_its_ground():
    shadow = PRESETS["shadow"]  # a white rim 0.07 and a black shadow 0.08 to the right
    assert compose.word_room(shadow, (0, 0, 0)) == pytest.approx(0.15)  # on white: the shadow past the rim, one side
    assert compose.word_room(shadow, (0, 0, 0), ((255, 255, 255), 2)) == pytest.approx(0.22)  # on a drawing: the rim
    double = PRESETS["double-outline"]  # black 0.05 round white 0.08: the black ring shows anywhere
    assert compose.word_room(double, (0, 0, 0)) == pytest.approx(0.26)
    deep = replace(shadow, shadow=replace(shadow.shadow, depth=True))  # (a drop reaches as far as its shadow)
    assert compose.word_room(deep, (0, 0, 0)) == compose.word_room(shadow, (0, 0, 0))
    assert compose.word_room(Effects(strokes=(Stroke(colour="white", width=0.1),)), (0, 0, 0)) == 0.0
    assert compose.word_room(Effects(seed=3, ramp=1.5, skew=20.0, width=1.4), (0, 0, 0)) == 0.0


def test_a_bulge_keeps_upright_strokes_upright(font_path):
    """The bulge once scaled a letter across by its distance from the middle on both axes: a long line's letters
    were sheared, "good" read "gopb". Each upright stem stays upright (its top over its foot)."""
    em = 40
    runs = [Run(_font(font_path, em), "llllllllllllll", 20.0, 30.0)]
    drawn = compose.render(runs, Effects(seed=1, warp=Warp(bulge=0.7)), em)
    sil = (_down(drawn.shape, drawn.canvas.ss) >= 0.5).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(sil, connectivity=8)
    stems = [k for k in range(1, n) if stats[k, cv2.CC_STAT_HEIGHT] >= 0.5 * em]
    assert len(stems) >= 10
    for k in stems:
        ys, xs = np.nonzero(lab == k)
        top, bottom = ys.min(), ys.max()
        third = (bottom - top) / 3.0
        upper, lower = xs[ys <= top + third].mean(), xs[ys >= bottom - third].mean()
        assert abs(upper - lower) <= 0.06 * em, (k, upper, lower)


SMALL_TEXT = "Reading good books"


def _counters(inside: np.ndarray) -> list[np.ndarray]:
    """The holes of a silhouette (counters: not reached from its border)."""
    holes = (~inside).astype(np.uint8)
    n, lab = cv2.connectedComponents(holes, connectivity=4)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist())
    return [lab == k for k in range(1, n) if k not in border]


def _legibility(path: str, em: int, effects: Effects, text: str = SMALL_TEXT) -> tuple[float, float, int]:
    """Black lettering of *text* with *effects* on white: the lightness (0..1) of the letters' inside and of the pixel
    round them, and how many counters stand apart from the letters' inside (not filled, not smeared shut)."""
    runs = [Run(_font(path, em), text, 3.0 * em, 3.0 * em)]
    drawn = compose.render(runs, effects, em)
    c = drawn.canvas
    sil = _down(drawn.shape, c.ss)
    picture = apply(runs, effects, em)
    seen = (picture.premultiplied[..., :3] + (1.0 - picture.premultiplied[..., 3:4])) @ LUMA
    ox, oy = picture.x0 - c.left // c.ss, picture.y0 - c.top // c.ss
    lum = _placed(seen.astype(np.float32) - 1.0, ox, oy, sil.shape) + 1.0  # (white where nothing is drawn)
    inside = sil >= 0.5
    ring = cv2.dilate(inside.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~inside
    interior = float(lum[sil >= 0.9].mean())
    near = cv2.dilate(inside.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    apart = sum(1 for h in _counters(inside) if abs(float(lum[h & near].mean()) - interior) >= 0.25)
    return interior, float(lum[ring].mean()), apart


@pytest.mark.parametrize("name", list(PRESETS))
def test_every_preset_is_legible_small(font_path, name):
    """At 10, 13, 14, 20, 24 and 32 px every preset's letters stand out from what is round them (no white on white),
    keep most of their counters apart from their ink, and their rings stay thin next to the x-height - where a preset
    cannot, `sizing.at_size` draws a lighter form of it."""
    from taslation.render.effects import sizing

    effects = PRESETS[name]
    for em in (10, 13, 14, 20, 24, 32):
        interior, around, apart = _legibility(font_path, em, effects)
        assert abs(interior - around) >= 0.3, (name, em, interior, around)
        base = _geometry(effects)  # (the same letters drawn the same way, black, with nothing round them)
        *_, plain = _legibility(font_path, em, replace(base, paint=Paint(colour="#010101")) if base.plain else base)
        assert apart >= 0.6 * plain, (name, em, apart, plain)
        image = Image.new("L", (3 * em, 3 * em), 0)
        _font(font_path, em).draw(image, em, em, "x", 255)
        rows = np.flatnonzero(np.asarray(image).max(axis=1) >= 128)
        x_height = rows[-1] - rows[0] + 1
        rings = sum(s.width for s in sizing.at_size(effects.checked(), em).strokes) * em
        assert rings <= 0.5 * x_height, (name, em, rings, x_height)


def test_hollow_letters_in_a_small_white_bubble_are_dark():
    """White letters with a thin dark edge, at about 12 px in a narrow white bubble, would be white on white with a
    hairline round them: small, they are drawn dark (the edge's colour) and read as the plain lettering does; large,
    they stay white with their edge."""
    small = {"text": "Look at all the stars tonight!", "mask": (70, 110)}
    _skip_without_glyphs(small)
    for case, white in ((small, False), ({"text": "Stars!", "mask": (260, 150)}, True)):
        hollow, again, calls = _recorded(case, PRESETS["hollow"])
        plain = _drawn_plain(calls, hollow.shape)  # (the same lines drawn plain)
        assert (again.size <= 14) != white, again.size
        dark_plain = ((plain.astype(int) @ LUMA) < 100).sum()
        dark = ((hollow.astype(int) @ LUMA) < 100).sum()
        if white:  # (the letters' inside white, their edge dark)
            assert dark > 0 and (((plain.astype(int) @ LUMA) < 100) & ((hollow.astype(int) @ LUMA) > 200)).sum() \
                >= 0.3 * dark_plain
        else:
            assert dark >= 0.6 * dark_plain


def test_sizing_draws_what_is_too_small_in_a_lighter_form():
    from taslation.render.effects import sizing

    for name, effects in PRESETS.items():  # (large: as written)
        assert sizing.at_size(effects.checked(), 64) == effects.checked(), name
    assert sizing.at_size(PRESETS["tone"], 12).paint.kind == "solid"  # (a 1 px screen is mush: its grey)
    assert sizing.at_size(PRESETS["tone"], 48).paint.kind == "tone"
    hollow = sizing.at_size(PRESETS["hollow"], 30)
    assert hollow.paint.colour == "white" and hollow.strokes[0].width * 30 >= 1.0  # (the edge a pixel at least)
    small = sizing.at_size(PRESETS["hollow"], 12)
    assert sizing.lightness(paint.ink_of(small.paint, (0, 0, 0))) < 0.3 and not small.strokes
    assert sizing.at_size(Effects(), 8) == Effects()


def test_a_treatment_too_fine_for_its_size_is_drawn_coarser_never_left_out():
    """Small, a treatment's detail is drawn no finer than its floor: the tremble's noise no finer than
    `sizing.WOBBLE_PX` and its depth grown with it (no deeper than `SHAKE_EM` at full strength), the dry brush's
    streaks no narrower than `STREAK_PX`, taking as many times less of the fill as they were made wider, the cracks
    starting no narrower than `CRACK_PX` (wider and longer, and fewer: `filters.cracks`); none is left out at any
    size."""
    from taslation.render.effects import filters as treatments
    from taslation.render.effects import sizing

    for em in (8, 10, 14, 18, 24, 32):
        for name in ("brush", "tremble", "cracked"):
            (asked,) = PRESETS[name].filters
            (drawn,) = sizing.at_size(PRESETS[name], em).filters
            assert (drawn.kind, drawn.angle) == (asked.kind, asked.angle), (name, em)
            if asked.kind == "tremble":
                assert drawn.scale * em >= sizing.WOBBLE_PX - 1e-9, em
                depth = [f.strength * f.scale * treatments.TREMBLE for f in (asked, drawn)]
                assert depth[0] - 1e-12 <= depth[1] <= max(depth[0], asked.strength * sizing.SHAKE_EM) + 1e-12, em
            elif asked.kind == "dry-brush":
                assert drawn.scale * em >= sizing.STREAK_PX - 1e-9, em
                assert drawn.strength * drawn.scale == pytest.approx(asked.strength * asked.scale), em
            else:
                assert treatments.crack_width(drawn) * em >= sizing.CRACK_PX - 1e-9, em
                assert drawn.strength == asked.strength, em


TREATED = {  # a word to see a treatment on, and a line whose letters have counters to keep
    "Latin": ("Run away now!", "Reading good books", "English"),
    "Cyrillic": ("Беги отсюда!", "Добро пожаловать домой, собака", "Russian"),
    "Thai": ("วิ่งหนีไปเร็ว", "ขอบคุณมากครับ วิ่งหนีไปเร็ว", "Thai"),
    "Devanagari": ("यहाँ से भागो", "बहुत बड़ा मकान फिर मिलेंगे दोस्त", "Hindi"),
}


def _darkness(path: str, em: int, text: str, effects: Effects) -> np.ndarray:
    """Black lettering of *text* with *effects* on white: each pixel's darkness, 0 (white) to 1 (black). Each word
    is a run of its own, an em after the one before, at the same place whatever the effects."""
    font = _font(path, em)
    runs, x = [], 3.0 * em
    for word in text.split():
        runs.append(Run(font, word, x, 2.0 * em))
        x += font.width(word) + em
    picture = apply(runs, effects, em)
    return 1.0 - (_on_white(picture, (int(x + 3 * em), 5 * em)) @ LUMA) / 255.0


def _outline_length(ink: np.ndarray) -> float:
    contours, _tree = cv2.findContours(ink.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    return float(sum(cv2.arcLength(c, True) for c in contours))


@pytest.mark.parametrize("script", list(TREATED))
@pytest.mark.parametrize("name", ["brush", "tremble", "cracked"])
def test_a_treatment_shows_from_14_px_and_the_letters_stay_legible(name, script):
    """Lettering on a page is mostly 14 to 22 px (speech) and 24 to 60 px (sound words): at 14, 18, 24 and 32 px the
    brush, the tremble and the cracks plainly change the preset's drawing without them - pixels at least 60 % dark
    that the treatment leaves at most 30 % dark, or the other way round, are at least 5 % as many as its ink pixels (a
    grey haze is no streak), the ink's symmetric difference is at least 8 % of it, and the tremble makes the outline at
    least 3 % longer (its jagged edge) - and the letters stay legible: their inside stands out from what is round
    them, and their counters stay apart from their ink as untreated (`_legibility`)."""
    word, line, language = TREATED[script]
    spec = find_font("", None, line, language)
    if spec is None or not spec.path or not can_draw(spec.path, word + line):
        pytest.skip("no font for this script on this computer")
    effects = PRESETS[name]
    bare = replace(effects, filters=())
    for em in (14, 18, 24, 32):
        drawn, untreated = _darkness(spec.path, em, word, effects), _darkness(spec.path, em, word, bare)
        ink = untreated >= 0.6
        turned = (ink & (drawn <= 0.3)) | ((untreated <= 0.3) & (drawn >= 0.6))
        assert turned.sum() >= 0.05 * ink.sum(), (em, turned.sum() / ink.sum())
        both = (drawn >= 0.5) ^ (untreated >= 0.5)
        assert both.sum() >= 0.08 * (untreated >= 0.5).sum(), (em, both.sum() / (untreated >= 0.5).sum())
        if name == "tremble":
            longer = _outline_length(drawn >= 0.5) / _outline_length(untreated >= 0.5)
            assert longer >= 1.03, (em, longer)
        interior, around, apart = _legibility(spec.path, em, effects, line)
        *_, kept = _legibility(spec.path, em, bare, line)
        assert abs(interior - around) >= 0.3, (em, interior, around)
        assert apart >= 0.6 * kept, (em, apart, kept)


# --- drawn lettering fitted as its effects draw it; lines on a curve ---------------------------------------------

FIT_CASES = {  # text, the region's width and height, an oval (else a box), the size cap
    "24 oval": ("I am not so sure it is a good idea to go out in the rain at all.", (190, 150), True, 24),
    "24 box": ("I am not so sure it is a good idea to go out in the rain at all.", (200, 120), False, 24),
    "30 oval": ("So, are we going or not? Make up your mind now.", (150, 160), True, 30),
    "13 oval": ("Look at all the stars tonight!", (66, 100), True, 13),
    "13 box": ("Look at all the stars tonight!", (76, 64), False, 13),
    "13 wide oval": ("Look at all the stars tonight!", (90, 60), True, 13),
}
TIGHT_FLAG = "tight"


def _bubble(w: int, h: int, oval: bool, x0: int = 30, y0: int = 40, kind: str = "bubble") -> TextRegion:
    region = _region(w, h, x0, y0)
    if not oval:
        region.mask = np.full((h, w), 255, np.uint8)
    region.kind = kind
    return region


def _bubble_page(region: TextRegion) -> tuple[Image.Image, np.ndarray, np.ndarray]:
    """A white page with the region's outline drawn round it in black, 2 px wide, just outside its mask: the page,
    the mask on the page and the outline's pixels."""
    page = np.full((region.y1 + 60, region.x1 + 60, 3), 255, np.uint8)
    inside = np.zeros(page.shape[:2], bool)
    inside[region.y0:region.y1, region.x0:region.x1] = region.mask > 0
    ring = (cv2.dilate(inside.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & ~inside
    page[ring] = 0
    return Image.fromarray(page), inside, ring


def _ink_depth(page: np.ndarray, inside: np.ndarray, ring: np.ndarray) -> float:
    """How near the lettering's ink on *page* (darker than a fifth of the way to black, the outline aside) comes to
    the outline: the least depth inside the mask of any inked pixel (0 for one outside it)."""
    lum = page.astype(int) @ LUMA
    ink = (lum < 204) & ~ring
    depth = cv2.distanceTransform(np.pad(inside.astype(np.uint8), 1), cv2.DIST_L2, 5)[1:-1, 1:-1]
    return float(depth[ink].min()) if ink.any() else float("inf")


def _fitted(case: str, effects, font: str, kind: str = "bubble") -> tuple[np.ndarray, object, np.ndarray,
                                                                            np.ndarray]:
    text, (w, h), oval, top = FIT_CASES[case]
    region = _bubble(w, h, oval, kind=kind)
    region.translated_text = text
    image, inside, ring = _bubble_page(region)
    done = letter_text(image, region, text, font, 9, top, 1.12, False, (255, 255, 255), False, "English", None,
                       None, effects=effects)
    return np.asarray(image).copy(), done, inside, ring


@pytest.mark.parametrize("name", list(PRESETS))
def test_every_preset_keeps_the_margin_plain_lettering_keeps(font_path, name):
    """The typesetter measures a line as its effects draw it (the widened spaces, the size ramp, the letters' width,
    what the rims, a shadow, a lean, a tremble, a letter's move reach past the letters, `effects.measure`) and checks
    the drawing for what it cannot measure (an arc's bend, a mitred corner): in an oval and in a box, small and
    large, the drawn ink keeps the margin the plain lettering keeps (`MARGIN_EM`, `MARGIN_PX` at least, or the plain
    letters' own where they come nearer), it never touches the bubble's outline, and the size is never larger than
    what fits so - nor than the plain one, but with a size ramp, which sets the first letters smaller -, a probe
    without a picture giving the size the drawing has."""
    from taslation.render import typeset

    effects = PRESETS[name]
    for case in FIT_CASES:
        plain, done, inside, ring = _fitted(case, None, font_path)
        page, again, _inside, _ring = _fitted(case, effects, font_path)
        assert again.size <= done.size or effects.ramp != 1.0, (name, case, again.size, done.size)
        assert TIGHT_FLAG not in again.flags, (name, case)
        text, (w, h), oval, top = FIT_CASES[case]
        probe = letter_text(None, _bubble(w, h, oval), text, font_path, 9, top, 1.12, False, (255, 255, 255), False,
                            "English", None, None, effects=effects)
        assert probe.size == again.size, (name, case)
        assert (page[ring] == 0).all(), (name, case)  # (the outline as it was: nothing over it)
        kept = min(_ink_depth(plain, inside, ring), max(float(typeset.MARGIN_PX), typeset.MARGIN_EM * again.size))
        got = _ink_depth(page, inside, ring)
        assert got >= kept - typeset.EFFECTS_SLACK - 0.5, (name, case, again.size, got, kept)


# the preset sheet's samples: one line in a bubble made for it, as large as asked
SIZED = {"Latin": ("Run away now", "English"), "Cyrillic": ("Беги отсюда", "Russian")}


def _sized_bubble(path: str, text: str, size: int, oval: bool) -> TextRegion:
    """A bubble one line of *text* at *size* fits in with room to spare: an oval half again as wide as the line and
    four lines high, a box a quarter again as wide and three lines high."""
    wide = _font(path, size).width(text)
    w, h = (int(1.5 * wide + 3 * size), int(4 * size)) if oval else (int(1.25 * wide + 3 * size), int(3 * size))
    return _bubble(w, h, oval)


@pytest.mark.parametrize("name", list(PRESETS))
def test_every_preset_at_13_24_48_px_in_an_oval_and_a_box(name):
    """Each preset lettered at 13, 24 and 48 px in an oval and in a box made for the line: it is set at the size
    asked, all of its ink inside the bubble and the margin plain lettering keeps, the outline untouched; legible (the
    letters stand out from what is right round them, as `_legibility` measures them, on the page itself); and its
    words keep at least three quarters of the space between them that the same letters placed and shaped alike have
    with nothing round them."""
    from taslation.render import recorder, typeset

    effects = PRESETS[name]
    for script, (text, language) in SIZED.items():
        spec = find_font("", None, text, language)
        if spec is None or not spec.path or not can_draw(spec.path, text):
            continue
        for size in (13, 24, 48):
            for oval in (True, False):
                region = _sized_bubble(spec.path, text, size, oval)
                image, inside, ring = _bubble_page(region)
                with recorder.recorded(image) as calls:
                    done = letter_text(image, region, text, spec.path, size, size, 1.12, False, (255, 255, 255),
                                       False, language, None, None, effects=effects)
                where = (name, script, size, oval)
                page = np.asarray(image).astype(int)
                assert done.size == size and not done.flags, (where, done.size, done.flags)
                assert (page[ring] == 0).all(), where
                lum = page @ LUMA
                assert not ((lum < 250) & ~inside & ~ring).any(), where  # (nothing past the bubble)
                depth = _ink_depth(page.astype(np.uint8), inside, ring)
                assert depth >= max(float(typeset.MARGIN_PX), typeset.MARGIN_EM * size) - typeset.EFFECTS_SLACK \
                    - 0.5, (where, depth)
                (call,) = calls
                drawn = compose.render(call.runs, call.effects, call.em, call.colour, call.contour)
                c = drawn.canvas
                sil = _placed(_down(drawn.shape, c.ss), c.left // c.ss, c.top // c.ss, lum.shape)
                letters = sil >= 0.5
                around = cv2.dilate(letters.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~letters
                assert abs(float(lum[sil >= 0.9].mean()) - float(lum[around].mean())) >= 0.3 * 255, where
                runs, em = list(call.runs), call.em
                geometry = _geometry(call.effects)
                want = [g for g in _word_gaps(_letters(runs, geometry, em, lum.shape), em,
                                              text.count(" ")) if g >= 0.25 * em]
                dark = (lum < (255 + lum[inside].min()) / 2.0) & inside & ~ring
                got = _word_gaps(_no_specks(dark, em), em, len(want))
                assert want and len(got) == len(want), (where, got, want)
                assert min(g / w for g, w in zip(got, want)) >= 0.75, (where, got, want)


def test_the_size_ramp_the_width_and_the_word_room_are_measured_as_drawn(font_path):
    """One measure for the fit and the drawing: a line's width as the fit measures it with the effects
    (`typeset._measure`, `StyledFont.width`) is the width of the ink the drawing gives it (its rims aside), within a
    pixel or two, and never less than it - with a size ramp, the letters made wider or narrower, the spaces widened."""
    from taslation.render import typeset
    from taslation.render.effects import glyphs

    text = "Look at all the stars"
    ss = glyphs.supersampling(30, compose.SS_EM)
    plain = glyphs.source([Run(styled_font(Lettering(font_path), 30), text, 10.0, 10.0)], Effects(), 30, ss)
    big = glyphs.scaled_font(styled_font(Lettering(font_path), 30), ss)
    # what the ink leaves of the advances: the face's side bearings of the L and the s, as the letters are drawn
    # (Comic Sans Bold 1.7 px, Arial Bold 3.3 px, DejaVu Sans Bold 4.0 px at 30 px; measured 2026-12-14)
    bearings = (big.width(text) - (plain.ink[2] - plain.ink[0])) / ss
    for effects in (replace(PRESETS["slanted"], skew=0.0, strokes=()), Effects(ramp=1.5, width=1.3),
                    Effects(width=0.7, shadow=Shadow(dx=0.1)), replace(PRESETS["double-outline"], width=1.2),
                    Effects(ramp=0.6, strokes=(Stroke(colour="black", width=0.08),))):
        look = typeset._looked(font_path, False, effects, (0, 0, 0), None, False)
        font = styled_font(look, 30)
        pieces = typeset._cut(typeset._words(text, "lgc", False), "lgc", "", 0, lambda _t: False)
        typeset._measure(pieces, font, "lgc")
        measured = pieces.cum[-1]
        room = compose.word_room(effects.checked(), (0, 0, 0)) * 30
        src = glyphs.source(glyphs.plain_runs([Run(font, text, 10.0, 10.0)]), effects.checked(), 30, ss, False, room)
        drawn = (src.ink[2] - src.ink[0]) / ss  # (the ink: the advances less the first and last side bearings)
        assert measured >= drawn - 2.0, (effects, measured, drawn)
        # (those bearings and 0.06 em, as wide as the letters are made; never less than the 0.12 em it always allowed:
        # the measure past the ink came to 2.7 px at most in Comic Sans Bold, 4.5 in DejaVu Sans Bold, 5.4 in Arial
        # Bold)
        most = max(0.12 * 30, bearings + 0.06 * 30) * max(1.0, effects.width)
        assert measured <= drawn + most, (effects, measured, drawn, bearings)
        assert font.width(text) >= measured - 1.0  # (where its place is not known: the ramp's largest scale)


def _line_inks(runs, effects: Effects, em: float) -> list[np.ndarray]:
    """Each run's ink (working pixels, one frame for all) as the effects place it among all of them: the per-letter
    stage and the warp (an arc, a wave)."""
    from taslation.render.effects import glyphs, warp

    eff = effects.checked()
    ss = glyphs.supersampling(em, compose.SS_EM)
    full = glyphs.source(runs, eff, em, ss, False)
    geom = warp.Geometry(full.ink, False, full.lines)
    px = em * ss
    bent = warp.active(eff.warp)
    x0, y0, x1, y1 = warp.bounds(eff.warp, geom, px) if bent else full.ink
    left, top = int(math.floor(x0)) - 8, int(math.floor(y0)) - 8
    shape = (int(math.ceil(y1)) - top + 8, int(math.ceil(x1)) - left + 8)
    out = []
    for k in range(len(runs)):
        mine = glyphs.source(runs, eff, em, ss, False, line=k)
        if bent:
            image = warp.warped(mine.image, mine.left, mine.top, eff.warp, geom, px, left, top, shape)
        else:
            image = np.zeros(shape, np.float32)
            h, w = mine.image.shape
            image[mine.top - top:mine.top - top + h, mine.left - left:mine.left - left + w] = mine.image
        out.append(image > 0.5)
    return out


CURVED = {
    "arch": PRESETS["arch"],
    "arch, slanted": replace(PRESETS["arch"], skew=14.0, ramp=1.3),
    "an arc of 160": Effects(warp=Warp(arc=160.0)),
    "an arc of -120": Effects(warp=Warp(arc=-120.0)),
    "wave": Effects(warp=Warp(wave=0.3)),
    "bulge": PRESETS["bulge"],
}


@pytest.mark.parametrize("name", list(CURVED))
def test_lines_on_a_curve_keep_apart_and_keep_their_letters(font_path, name):
    """Several lines on an arc: an arc's inner line keeps `warp.ARC_KEEP` of its length (an arc too tight for it is
    flattened for the whole block), so that the inner lines are not crowded into a blob. Measured: no line's ink meets
    the next one's, a gap of a twentieth of an em at least between them, and each line keeps at least three quarters
    of the ink it has set straight (its letters not piled on one another)."""
    from taslation.render.effects import glyphs

    em = 24
    ss = glyphs.supersampling(em, compose.SS_EM)
    font = _font(font_path, em)
    texts = ["Look at all", "the stars", "tonight!"]
    runs = [Run(font, t, 130.0 - font.width(t) / 2.0, 40.0 + k * em * 1.12) for k, t in enumerate(texts)]
    inks = _line_inks(runs, CURVED[name], em)
    straight = _line_inks(runs, Effects(), em)
    for a, b in zip(inks, inks[1:]):
        assert not (a & b).any(), name
        apart = cv2.distanceTransform((~a).astype(np.uint8), cv2.DIST_L2, 5)
        assert float(apart[b].min()) >= 0.05 * em * ss, (name, float(apart[b].min()) / ss)
    for k, (got, flat) in enumerate(zip(inks, straight)):
        assert got.sum() >= 0.75 * flat.sum(), (name, k, got.sum() / flat.sum())


def test_the_drawing_is_checked_only_where_the_measure_does_not_know_it(font_path, monkeypatch):
    """The fit's measure knows a line's drawing - but for an arc's bend and a mitred ring's sharpest corners - so the
    typesetter draws the effects to check them only for those, or where the text is at its smallest size."""
    from taslation.render import typeset

    drawn = []
    real = typeset.effects_overflow
    monkeypatch.setattr(typeset, "effects_overflow", lambda *a, **k: drawn.append(1) or real(*a, **k))
    for name, checked in (("white-outline", False), ("shadow", False), ("slanted", False), ("tremble", False),
                          ("tone", False), ("arch", True), ("cracked", True)):
        drawn.clear()
        _fitted("24 oval", PRESETS[name], font_path)
        assert bool(drawn) == checked, name


# ------------------------------------------------------------------ the effects no longer offered

LETTERING_CODE = ("render/effects/*.py", "render/typeset.py", "render/layerdraw.py", "render/recorder.py",
                  "render/emphasis.py", "render/vertical.py", "render/lettering.py", "drawn_lettering.py",
                  "ui/dialogs/drawn.py", "locales/features/drawn_lettering.py", "packs.py", "layers.py",
                  "svglayer/*.py", "annotations.py", "cli.py")  # (the pipeline's words of glow and speed lines are
# the original page's: a glowing lettering the erase takes off, speed lines among the art)
# the effects 2.6.0 does not offer (a development build had them): their names in code and in words
REMOVED = re.compile(r"\b_?(glow\w*|extrud\w*|jitter\w*|spatter\w*|splatter\w*|splash\w*"
                     r"|speed[ _-]?(lines?|tails?|streaks?)|_quickened|quicken\w*|bubble_shape|approximated|pictured"
                     r"|ghost\w*|rough[ _-]edge|thick and thin"
                     r"|shake|shiver\w*|rumble|wobble|whisper|impact|baseline_length|homography|perspective)\b",
                     re.IGNORECASE)
REMOVED_KINDS = re.compile(r"[\"'](speed|shake|rough|contrast|glow|extrude|jitter|spatter|shear|corners|baseline|zoom|"
                           r"pop|slam|bounce|crack|splash|wobble|shiver|rumble|impact|whisper)[\"']")
REMOVED_WORDS = ("Impact", "Rumble", "Whisper", "Crack", "Glow", "Pop", "Bounce", "Slam", "Wobble", "Shiver", "Zoom",
                 "Splash", "Rough edge", "Speed lines", "Shake", "Thick and thin", "Jitter:", "Filter:", "Contrast:")


def _lettering_files() -> list:
    from pathlib import Path

    import taslation

    root = Path(taslation.__file__).parent
    found = sorted({p for pattern in LETTERING_CODE for p in root.glob(pattern)})
    assert len(found) > 25
    return found


def test_nothing_in_the_code_or_the_words_names_an_effect_no_longer_offered():
    """The speed lines, the splash's drops, the shake's ghosts, the glow and the blurred shadow, the filter row, the
    extrude and what existed only for them are gone from the code that letters, its words and its window - but in a
    word that reads them as a development build's fields to leave out, which says so without naming them."""
    hits = []
    for path in _lettering_files():
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if REMOVED.search(line) or REMOVED_KINDS.search(line):
                hits.append(f"{path.name}:{n}: {line.strip()}")
    assert not hits, hits
    from taslation import drawn_lettering as dl
    from taslation.locales.features import drawn_lettering as words

    assert not set(REMOVED_WORDS) & set(words.TEXTS)
    shown = [*dl.PRESET_WORDS.values(), *dl.FILL_WORDS.values(), *dl.TREATMENT_WORDS.values(),
             *dl.KNOB_LABELS.values(), *dl.KNOB_TIPS.values(), dl.EFFECTS_TIP, dl.ANOTHER_TIP]
    assert not [w for w in shown if REMOVED.search(w)]
    assert all(w in words.TEXTS for w in shown)
