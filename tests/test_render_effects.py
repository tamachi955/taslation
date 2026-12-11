"""The lettering effects (`render.effects`): their settings read from anything a file may hold, the same picture for
the same seed, the same look at any size, each stage measured (stroke widths, the shadow's offset, a gradient's ends,
a tone's pitch, an arc's rise, a path followed, one letter moved alone), the picture's bounds, the time it takes, and
the typesetter's hook: no effect is the lettering as it always was, pixel for pixel. Window-free; the system's font
(skipped where there is none)."""

from __future__ import annotations

import json
import math
import time
from dataclasses import replace

import cv2
import numpy as np
import pytest
from PIL import Image

from taslation.regions import TextRegion
from taslation.render import Lettering, find_font, letter_text, styled_font
from taslation.render.effects import (MAX_FILTERS, MAX_LETTERS, MAX_STROKES, PRESETS, Effects, Letter, Paint, Run,
                                      Stroke, Warp, apply, draw_lines, outline_polygons)
from taslation.render.effects import compose, paint
from taslation.render.effects.canvas import Canvas, grown, sdf
from taslation.render.effects.glyphs import letters_of
from taslation.render.fonts import can_draw


@pytest.fixture(scope="module")
def font_path() -> str:
    spec = find_font()
    if spec is None or not spec.path:
        pytest.skip("no font file on this computer")
    return spec.path


def _font(path: str, size: int):
    return styled_font(Lettering(path), size)


def _picture(path: str, em: int, effects: Effects, text: str = "WHOOSH", at: tuple[float, float] = (20.0, 30.0),
             box=None, timings=None):
    return apply([Run(_font(path, em), text, at[0], at[1])], effects, em, (0, 0, 0), None, box, False, None, timings)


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

def test_every_preset_reads_back_as_it_was_written():
    assert len(PRESETS) >= 12
    for name, effects in PRESETS.items():
        text = json.dumps(effects.to_json())
        assert Effects.from_json(json.loads(text)) == effects, name
        assert effects.checked() == effects, name
        assert not effects.plain, name


def test_defaults_are_left_out_and_no_effect_is_plain():
    assert Effects().to_json() == {"v": 1}
    assert Effects.from_json({"v": 1}) == Effects()
    assert Effects().plain
    assert Effects(seed=12, warp=Warp(wavelength=7.0)).plain  # (a seed or a wavelength alone changes nothing)
    assert not Effects(strokes=(Stroke(),)).plain
    assert not Effects(letters=(Letter(0),)).plain
    assert Effects.from_json({"v": 99, "future": {"thing": 1}, "seed": 4}) == Effects(seed=4)


HOSTILE = {
    "v": "one", "seed": 10 ** 400, "unknown": [1, 2, 3],
    "paint": {"kind": "plasma", "colour": "red; drop", "angle": float("nan"), "pitch": 1e9, "density": -5,
              "opacity": True, "ground": "#12345", "stops": [[0, "#zzzzzz"], [2, "#ffffff"], "x", [0.5], None]},
    "strokes": [{"width": 1e9, "join": "bevel", "colour": 7}, "bad", None, {"width": float("inf")}]
               + [{"width": 0.1}] * 20,
    "letters": [{"index": i, "dx": 1e9, "rotate": -1e9, "sx": 0} for i in range(10_000)]
               + [{"index": -3}, {"index": 1e30}, {"index": "2"}, {"index": True}],
    "filters": [{"kind": "rough", "strength": 1e9, "scale": -1, "angle": 1e300}] * 20 + [{"kind": "melt"}],
    "warp": {"arc": 1e9, "wave": -1e9, "wavelength": 0, "corners": [1e9] * 8, "path": [0] * 7},
    "shadow": [], "glow": "x", "extrude": {"depth": -4, "angle": 900, "colour": None},
    "jitter": {"shift": 1e9, "rotate": float("-inf"), "scale": "big"},
    "baseline": float("-inf"), "baseline_length": -2, "ramp": 0,
}


def test_hostile_settings_are_brought_within_bounds():
    e = Effects.from_json(json.loads(json.dumps(HOSTILE)))
    assert e.seed == 0  # (an integer past every float is no number)
    assert e.paint == Paint(pitch=1.0, density=0.05)  # (unknown kind, colour, ground, NaN, a bool: the defaults)
    assert e.paint.stops == ()  # (one good stop is no gradient)
    # (the list cut to its most, then what is no stroke left out: a width past every number is the default's)
    assert e.strokes == (Stroke(width=0.5), Stroke(width=0.08))
    assert len(Effects.from_json({"strokes": [{"width": 0.1}] * 20}).strokes) == MAX_STROKES
    assert len(e.letters) == MAX_LETTERS
    assert [a.index for a in e.letters] == list(range(MAX_LETTERS))
    assert all(a.dx == 2.0 and a.rotate == -180.0 and a.sx == 0.2 for a in e.letters)
    assert len(e.filters) == MAX_FILTERS
    assert all(f.strength == 1.0 and f.scale == 0.02 and -180.0 <= f.angle <= 180.0 for f in e.filters)
    assert (e.warp.arc, e.warp.wave, e.warp.wavelength) == (180.0, -0.5, 0.5)
    assert e.warp.corners == (0.5,) * 8 and e.warp.path == ()
    assert e.shadow is None and e.glow is None
    assert e.extrude is not None and e.extrude.depth == 0.0 and e.extrude.angle == -180.0  # (900 degrees: turns)
    assert (e.jitter.shift, e.jitter.rotate, e.jitter.scale) == (0.5, 0.0, 0.0)
    assert (e.baseline, e.baseline_length, e.ramp) == (0.0, 0.5, 0.25)
    json.dumps(e.to_json(), allow_nan=False)  # (nothing that is not plain JSON)
    assert Effects.from_json(e.to_json()) == e
    for junk in (None, [], "effects", 3, {"paint": [1]}, {"strokes": {"width": 1}}, {"letters": "abc"}):
        assert Effects.from_json(junk).plain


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
    e = PRESETS["splash"]
    a, b = _picture(font_path, 80, e), _picture(font_path, 80, e)
    assert (a.x0, a.y0, a.bounds) == (b.x0, b.y0, b.bounds)
    assert np.array_equal(a.premultiplied, b.premultiplied)
    other = _picture(font_path, 80, Effects.from_json({**e.to_json(), "seed": e.seed + 1}))
    assert not np.array_equal(_coverage(a, (200, 700)), _coverage(other, (200, 700)))


RESOLUTION_CASES = {
    "dry-brush": {"filters": [{"kind": "dry-brush", "strength": 0.6, "scale": 0.05, "angle": -30}]},
    "rough": {"filters": [{"kind": "rough", "strength": 0.6, "scale": 0.1}]},
    "spatter": {"filters": [{"kind": "rough", "strength": 0.5, "scale": 0.12, "spatter": 0.7}]},
    "speed": {"filters": [{"kind": "speed", "strength": 0.5, "scale": 0.12, "angle": 180}]},
    "shake": {"filters": [{"kind": "shake", "strength": 0.5, "scale": 0.08}]},
    "cracks": {"filters": [{"kind": "cracks", "strength": 0.7, "scale": 0.2, "angle": -60}]},
    "contrast": {"filters": [{"kind": "contrast", "strength": 0.7, "scale": 0.4, "angle": -30}]},
    "tone": {"paint": {"kind": "tone", "pitch": 0.1, "density": 0.4, "angle": 30}},
    "warp-and-jitter": {"warp": {"arc": 40, "bulge": 0.3}, "jitter": {"shift": 0.05, "rotate": 8}},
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
    filters' noise lies in em space, so their detail is the same detail. The font's own drawing at two sizes differs
    already (its hinting, its advances in whole pixels), measured with no effect; the effects add little to that."""
    base_diff, base_iou = _gap(font_path, {}, ems)
    diff, iou = _gap(font_path, RESOLUTION_CASES[name], ems)
    # (measured with four fonts: at most 0.055 more of a mean difference - a warp on a word of a serif face at 30
    # pixels - and 0.075 less of an overlap - the shake's thin ghost lines)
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


def test_a_path_is_followed(font_path):
    em = 50
    box = (0.0, 0.0, 600.0, 300.0)
    e = Effects.from_json({"paint": {"colour": "black"},
                           "warp": {"path": [0.1, 0.9, 0.4, 0.6, 0.6, 0.4, 0.9, 0.1]}})  # a straight rise
    a = _coverage(apply([Run(_font(font_path, em), "HHHHHH", 40, 100)], e, em, box=box), (300, 600))
    ys, xs = np.nonzero(a >= 0.5)
    assert xs.size
    values, vectors = np.linalg.eigh(np.cov(np.stack([xs, ys]).astype(np.float64)))
    dx, dy = vectors[:, int(np.argmax(values))]  # the ink's long axis
    assert abs(dy / dx - (-0.5)) < 0.1, dy / dx  # (the path rises 240 over 480)
    assert abs(xs.mean() - 300) < 0.3 * em and abs(ys.mean() - 150) < 0.3 * em  # centred on the path's middle


def test_a_column_follows_a_path_turned_a_quarter_with_its_letters_upright(font_path):
    """A path is drawn for lettering across; a stacked column follows it turned a quarter clockwise in the box, as the
    arc: a straight line across runs down the column, every letter upright (laid on their side before)."""
    em = 40
    box = (0.0, 0.0, 200.0, 400.0)
    e = Effects.from_json({"paint": {"colour": "black"}, "warp": {"path": [0.1, 0.5, 0.4, 0.5, 0.6, 0.5, 0.9, 0.5]}})
    runs = [Run(_font(font_path, em), "I", 80, 60 + k * em) for k in range(6)]
    a = _coverage(apply(runs, e, em, box=box, vertical=True), (400, 200))
    ys, xs = np.nonzero(a >= 0.5)
    assert xs.size and np.ptp(ys) > 3 * np.ptp(xs)  # (a column of upright bars down the box)
    assert abs(xs.mean() - 100) < 0.3 * em and abs(ys.mean() - 200) < 0.3 * em  # (centred on the path's middle)
    arch = PRESETS["arch"]
    a = _coverage(apply([Run(_font(font_path, em), "I", 80, 60 + k * em) for k in range(4)], arch, em, box=box,
                        vertical=True), (400, 200))
    rows = np.nonzero(a.max(axis=1) >= 0.5)[0]
    assert rows.size and np.ptp(rows) > 2 * em  # (the arch bows the column: it still runs down the box)


def test_speed_tails_are_held_to_the_letters_size_in_a_column_as_in_a_line(font_path):
    """A speed filter's tails reach at most as many em past a stacked column as past a line set across - a tail's
    length is in the letter's em, whatever the column's length: a column twice as long has tails no longer. (A column
    across the tails' direction shows a tail beside each of its letters, where a line's run on over the letters before
    them, so it shows more of them, and the longest of more is longer: 1.3 em against 1.0 em here.)"""
    em = 40
    strength = 0.45
    e = Effects.from_json({"paint": {"colour": "black"},
                           "filters": [{"kind": "speed", "strength": strength, "scale": 0.12, "angle": 180}]})
    plain = Effects.from_json({"paint": {"colour": "black"}, "strokes": [{"colour": "black", "width": 0.005}]})
    # the longest a tail can be (`filters.speed`): (0.3 + 1.7 strength) em, faded to a tenth's cover 1.45 times that
    cap = (0.3 + 1.7 * strength) * math.log(0.3667) / math.log(0.5) + 0.1
    reach = []
    for runs, vertical in (([Run(_font(font_path, em), "HHHH", 300, 100)], False),
                           ([Run(_font(font_path, em), "H", 300, 100 + k * em) for k in range(4)], True),
                           ([Run(_font(font_path, em), "H", 300, 100 + k * em) for k in range(8)], True)):
        tails = _coverage(apply(runs, e, em, vertical=vertical), (500, 600))
        letters = _coverage(apply(runs, plain, em, vertical=vertical), (500, 600))
        reach.append((np.nonzero(letters.max(axis=0) >= 0.5)[0].min() - np.nonzero(tails.max(axis=0) >= 0.1)[0].min())
                     / em)
    assert all(0.5 < r < cap for r in reach), (reach, cap)
    assert reach[2] < reach[1] + 0.35, reach  # (twice the column: tails no longer to speak of)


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
    # the letter itself went down by half an em
    def mid_y(c: np.ndarray) -> float:
        ys = np.nonzero(c[:, int(at[0] + dx + 2):int(at[0] + dx + adv - 2)] >= 0.5)[0]
        return float(ys.mean())
    assert abs(mid_y(b) - mid_y(a) - 0.5 * em) < 0.12 * em


def test_the_bounds_hold_all_the_ink(font_path):
    e = Effects.from_json({"seed": 3, "paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.08}],
                           "shadow": {"dx": 0.3, "dy": 0.2, "blur": 0.1, "opacity": 0.8},
                           "glow": {"size": 0.1, "blur": 0.2, "colour": "#ff0000"},
                           "filters": [{"kind": "speed", "strength": 0.6, "angle": 160},
                                       {"kind": "rough", "spatter": 0.8}],
                           "warp": {"arc": 50}})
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
    picture = _picture(font_path, 50, PRESETS["glow"], "BOOM")
    rgba = picture.rgba.astype(np.float32) / 255.0
    prem = picture.premultiplied
    assert np.abs(rgba[..., 3] - prem[..., 3]).max() <= 0.5 / 255 + 1e-6
    solid = prem[..., 3] > 0.2
    assert np.abs(rgba[..., :3][solid] * prem[..., 3:4][solid] - prem[..., :3][solid]).max() < 0.01


def test_polygons_trace_the_layers(font_path):
    em = 60
    box = (0.0, 0.0, 400.0, 150.0)
    e = Effects.from_json({"paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.1}],
                           "shadow": {"dx": 0.05, "dy": 0.05, "opacity": 1}})
    out = outline_polygons([Run(_font(font_path, em), "BOO", 30, 30)], e, em, box=box)
    assert out.exact and out.pictured == ()
    assert [s.role for s in out.shapes] == ["shadow", "stroke", "fill"]
    fill = out.shapes[-1]
    assert fill.colour == "#000000"
    assert any(len(poly) > 1 for poly in fill.polygons)  # ("B" and "O" have holes)
    xs = [x for poly in fill.polygons for ring in poly for x, _y in ring]
    assert 0.0 < min(xs) and max(xs) < 1.0
    toned = outline_polygons([Run(_font(font_path, em), "BOO", 30, 30)], PRESETS["tone"], em, box=box)
    assert not toned.exact and "paint" in toned.pictured


def test_effects_take_little_time(font_path):
    """A word of six letters at 120 pixels with two strokes, one filter and a warp: under 60 ms on the development
    computer (the bound here leaves room for slower ones)."""
    e = Effects.from_json({"seed": 1, "paint": {"colour": "black"},
                           "strokes": [{"colour": "black", "width": 0.04}, {"colour": "white", "width": 0.08}],
                           "filters": [{"kind": "rough", "strength": 0.5, "scale": 0.1}], "warp": {"arc": 30}})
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
    """Drawn lettering is fitted as its effects draw it: about as large as the plain lettering (pop bends the block
    and its rings reach past the letters; its size ramp sets the first letters smaller); stacked lettering is fitted
    as without them."""
    case = HOOK_CASES[name]
    _skip_without_glyphs(case)
    plain, done = _lettered(case, None)
    effected, again = _lettered(case, PRESETS["pop"])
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
                effects=PRESETS["impact"])
    arr = np.asarray(image)
    ys, xs = np.nonzero((arr != 255).any(axis=2))
    assert xs.size
    assert xs.min() >= region.x0 and xs.max() < region.x1 and ys.min() >= region.y0 and ys.max() < region.y1


def test_draw_lines_lays_one_picture(font_path):
    image = Image.new("L", (300, 120), 255)
    font = _font(font_path, 40)
    changed = draw_lines(image, [Run(font, "BOOM", 20, 20), Run(font, "BANG", 20, 65)], PRESETS["rumble"], 40)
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
    """*ink* without the bits smaller than a fifth of an em square (a splash's drops)."""
    n, lab, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= (0.2 * em) ** 2
    return keep[lab]


def _word_gaps(ink: np.ndarray, em: float, count: int) -> list[int]:
    """The *count* widest gaps (pixels) along one line of *ink*: runs of columns with no ink within a fifth of an em
    of the line's middle there (its running middle: an arc or a wave moves it), widest first."""
    ys = np.arange(ink.shape[0])[:, None]
    kernel = np.ones(2 * max(1, int(0.75 * em)) + 1)
    weight = np.convolve(ink.sum(axis=0).astype(float), kernel, "same")
    middle = np.where(weight > 0, np.convolve((ink * ys).sum(axis=0), kernel, "same") / np.maximum(weight, 1e-9), 0)
    core = (ink & (np.abs(ys - middle[None, :]) <= 0.2 * em)).any(axis=0)
    filled = np.flatnonzero(core)
    gaps, run = [], 0
    for c in core[filled[0]:filled[-1] + 1] if filled.size else []:
        if not c:
            run += 1
        elif run:
            gaps.append(run)
            run = 0
    return sorted(gaps, reverse=True)[:count]


def _letters(runs, effects, em: float, shape: tuple[int, int]) -> np.ndarray:
    """The letters alone (no rim, no shadow): the plain lettering's (*effects* None), else the fill's silhouette."""
    if effects is None:
        image = Image.new("L", (shape[1], shape[0]), 0)
        for r in runs:
            r.font.draw(image, r.x, r.y, r.text, 255)
        return _no_specks(np.asarray(image) >= 128, em)
    drawn = compose.render(runs, effects, em)
    c = drawn.canvas
    return _no_specks(_placed(_down(drawn.shape, c.ss) >= 0.5, c.left // c.ss, c.top // c.ss, shape), em)


def _shown(runs, effects, em: float, shape: tuple[int, int]) -> np.ndarray:
    """What of black lettering with *effects* shows on white: its pixels nearer its darkest than white."""
    picture = apply(runs, effects, em, (0, 0, 0), None)
    lum = (picture.premultiplied[..., :3] + (1.0 - picture.premultiplied[..., 3:4])) @ LUMA
    return _no_specks(_placed(lum < (1.0 + lum.min()) / 2.0, picture.x0, picture.y0, shape), em)


def _geometry(effects: Effects) -> Effects:
    """*effects*' placing of the letters alone: where its letters go, with nothing drawn round them."""
    return Effects(seed=effects.seed, letters=effects.letters, jitter=effects.jitter, baseline=effects.baseline,
                   baseline_length=effects.baseline_length, ramp=effects.ramp, warp=effects.warp)


@pytest.mark.parametrize("name", list(PRESETS))
def test_every_preset_keeps_the_spaces_between_words(name):
    """A line "To the Astronomy Club" came out "Tothe": the size ramp packed the letters back to back, and rims, a
    shadow, an extrude grew the words into their spaces. What shows of the words on a white bubble stands at least
    three quarters as far apart as the same letters placed the same way with no effect, in Latin and Cyrillic, small
    and large (the speed tails kept out of the spaces too)."""
    effects = PRESETS[name]
    for script, (text, _language) in SPACED.items():
        path = _spaced_font(script)
        for em in (14, 20, 32):
            runs = [Run(_font(path, em), text, 3 * em, 2.5 * em)]
            shape = (int(6 * em), int(len(text) * em * 1.2 + 8 * em))
            geometry = _geometry(effects)
            want = [g for g in _word_gaps(_letters(runs, None if geometry.plain else geometry, em, shape), em,
                                          text.count(" ")) if g >= 0.25 * em]
            got = _word_gaps(_shown(runs, effects, em, shape), em, len(want))
            assert want and len(got) == len(want), (name, script, em, got, want)
            assert min(g / w for g, w in zip(got, want)) >= 0.75, (name, script, em, got, want)


@pytest.mark.parametrize("name", list(PRESETS))
def test_every_preset_keeps_the_spaces_between_words_on_a_drawing(name):
    """On a drawing every ring shows, the white ones too: the words' hard-edged ink (a glow's halo and a shake's
    ghosts left aside: soft by design) stands at least 0.7 times as far apart as the plain lettering's there - the
    same letters with its automatic outline (a brush's thick and thin strokes move an edge by up to a tenth of an
    em, its outline with it)."""
    effects = PRESETS[name]
    outline = ((255, 255, 255), 2)
    for script, (text, _language) in SPACED.items():
        path = _spaced_font(script)
        for em in (20, 32):
            runs = [Run(_font(path, em), text, 3 * em, 2.5 * em)]
            shape = (int(6 * em), int(len(text) * em * 1.2 + 8 * em))
            geometry = _geometry(effects)
            letters = _word_gaps(_letters(runs, None if geometry.plain else geometry, em, shape), em, text.count(" "))
            want = [g - 2 * outline[1] for g in letters if g - 2 * outline[1] >= 0.2 * em]
            drawn = compose.render(runs, effects, em, (0, 0, 0), outline)
            c = drawn.canvas
            hard = np.zeros(drawn.shape.shape, np.float32)
            for layer in drawn.layers:
                if layer.role not in ("glow", "ghosts"):
                    hard = np.maximum(hard, drawn.shape if layer.role == "fill" else layer.alpha)
            ink = _no_specks(_placed(_down(hard, c.ss) >= 0.5, c.left // c.ss, c.top // c.ss, shape), em)
            got = _word_gaps(ink, em, len(want))
            assert want and len(got) == len(want), (name, script, em, got, want)
            assert min(g / w for g, w in zip(got, want)) >= 0.7, (name, script, em, got, want)


def test_a_wrapped_line_in_a_bubble_keeps_its_word_spaces():
    """The line of the report, set in an oval bubble with the presets it was seen with (pop's arc left out: the
    lines stay straight, to be measured row by row): each lettered line's widest gaps are at least three quarters of
    the plain letters' of the same lines in the same place (the calls drawn, `render.recorder`, drawn plain)."""
    text = "To the Astronomy Club—full of balloons and dreams!"
    case = {"text": text, "mask": (230, 200)}
    _skip_without_glyphs(case)
    for name in ("impact", "pop", "glow", "brush"):
        effected, again, calls = _recorded(case, replace(PRESETS[name], warp=Warp()))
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
        space = _font(find_font("", None, text, "English").path, again.size).width(" ")  # (as wide: a space)
        lum = effected.astype(int) @ LUMA
        dark = lum < (255 + lum.min()) / 2.0
        for top, bottom in bands:
            words = _word_gaps(_no_specks(ink[top:bottom], em), em, 4)
            want = [g for g in words if g >= 0.8 * space]
            got = _word_gaps(_no_specks(dark[max(0, top - 2):bottom + 2], em), em, len(want))
            assert len(got) == len(want), (name, top, got, want)
            assert all(g >= 0.75 * w for g, w in zip(got, want)), (name, top, got, want)


def test_a_line_without_spaces_is_drawn_as_it_was():
    """Japanese has no spaces between words: its lettering is the same whatever room the spaces would be given."""
    from taslation.render.effects import glyphs

    spec = find_font("", None, "ドドドドーン", "Japanese")
    if spec is None or not spec.path or not can_draw(spec.path, "ドドドドーン"):
        pytest.skip("no Japanese font on this computer")
    for effects in (PRESETS["impact"], PRESETS["pop"], Effects(strokes=(Stroke(colour="white", width=0.1),))):
        runs = [Run(_font(spec.path, 30), "ドドドドーン", 10.0, 10.0)]
        ss = glyphs.supersampling(30, compose.SS_EM)
        a = glyphs.source(runs, effects.checked(), 30, ss, False, None, 0.0)
        b = glyphs.source(runs, effects.checked(), 30, ss, False, None, 12.0)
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
    pop = PRESETS["pop"]  # a white rim 0.08 and a black shadow 0.07 to the right
    assert compose.word_room(pop, (0, 0, 0)) == pytest.approx(0.15)  # on white: the shadow past the rim, one side
    assert compose.word_room(pop, (0, 0, 0), ((255, 255, 255), 2)) == pytest.approx(0.23)  # on a drawing: the rim too
    impact = PRESETS["impact"]  # black 0.04 round white 0.09: the black ring shows anywhere
    assert compose.word_room(impact, (0, 0, 0)) == pytest.approx(0.26)
    assert compose.word_room(Effects(strokes=(Stroke(colour="white", width=0.1),)), (0, 0, 0)) == 0.0
    assert compose.word_room(Effects(seed=3, ramp=1.5), (0, 0, 0)) == 0.0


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


def _legibility(path: str, em: int, effects: Effects) -> tuple[float, float, int]:
    """Black lettering with *effects* on white: the lightness (0..1) of the letters' inside and of the pixel round
    them, and how many counters stand apart from the letters' inside (not filled, not smeared shut)."""
    runs = [Run(_font(path, em), SMALL_TEXT, 3.0 * em, 3.0 * em)]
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
    """At 10, 14, 20 and 32 px every preset's letters stand out from what is round them (no white on white, no halo
    melting into them), keep most of their counters apart from their ink, and their rings stay thin next to the
    x-height - where a preset cannot, `sizing.at_size` draws a lighter form of it."""
    from taslation.render.effects import sizing

    effects = PRESETS[name]
    for em in (10, 14, 20, 32):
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


def test_glow_in_a_small_white_bubble_has_dark_letters():
    """The report's case: white glowing letters with a thin dark edge, at about 12 px in a narrow white bubble, were
    white on white with a blur round them. Small, they are drawn dark (the edge's colour) and read as the plain
    lettering does; large, they stay white with their edge."""
    small = {"text": "Look at all the stars tonight!", "mask": (70, 110)}
    _skip_without_glyphs(small)
    for case, white in ((small, False), ({"text": "Stars!", "mask": (260, 150)}, True)):
        glowing, again, calls = _recorded(case, PRESETS["glow"])
        plain = _drawn_plain(calls, glowing.shape)  # (the same lines drawn plain)
        assert (again.size <= 14) != white, again.size
        dark_plain = ((plain.astype(int) @ LUMA) < 100).sum()
        dark = ((glowing.astype(int) @ LUMA) < 100).sum()
        if white:
            assert 0 < dark < 0.8 * dark_plain  # (the edge alone is dark)
        else:
            assert dark >= 0.6 * dark_plain


def test_sizing_draws_what_is_too_small_in_a_lighter_form():
    from taslation.render.effects import sizing

    for name, effects in PRESETS.items():  # (large: as written)
        assert sizing.at_size(effects.checked(), 64) == effects.checked(), name
    assert sizing.at_size(PRESETS["tone"], 12).paint.kind == "solid"  # (a 1 px screen is mush: its grey)
    assert sizing.at_size(PRESETS["tone"], 48).paint.kind == "tone"
    assert not any(f.kind == "shake" for f in sizing.at_size(PRESETS["rumble"], 12).filters)
    assert any(f.kind == "shake" for f in sizing.at_size(PRESETS["rumble"], 48).filters)
    glow = sizing.at_size(PRESETS["glow"], 30)
    assert glow.paint.colour == "white" and glow.strokes[0].width * 30 >= 1.0  # (the edge a pixel at least)
    small = sizing.at_size(PRESETS["glow"], 12)
    assert sizing.lightness(paint.ink_of(small.paint, (0, 0, 0))) < 0.3 and not small.strokes
    assert sizing.at_size(Effects(), 8) == Effects()


# --- drawn lettering fitted as its effects draw it; lines on a curve; decorations kept in the bubble ---------------

FIT_CASES = {  # text, the region's width and height, an oval (else a box), the size cap
    "24 oval": ("I am not so sure it is a good idea to go out in the rain at all.", (190, 150), True, 24),
    "24 box": ("I am not so sure it is a good idea to go out in the rain at all.", (200, 120), False, 24),
    "30 oval": ("So, are we going or not? Make up your mind now.", (150, 160), True, 30),
    "13 oval": ("Look at all the stars tonight!", (66, 100), True, 13),
    "13 box": ("Look at all the stars tonight!", (76, 64), False, 13),
    "13 wide oval": ("Look at all the stars tonight!", (90, 60), True, 13),
}
DECORATIONS = ("speed",)
TIGHT_FLAG = "tight"  # the filters that only decorate (the tails); a splash's drops are its spatter


def _bubble(w: int, h: int, oval: bool, x0: int = 30, y0: int = 40, kind: str = "bubble") -> TextRegion:
    region = _region(w, h, x0, y0)
    if not oval:
        region.mask = np.full((h, w), 255, np.uint8)
    region.kind = kind
    return region


def _undecorated(effects: Effects) -> Effects:
    """*effects* without what only decorates them: speed tails, a splash's drops, a glow."""
    return replace(effects, glow=None, filters=tuple(replace(f, spatter=0.0) for f in effects.filters
                                                     if f.kind not in DECORATIONS))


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
    """The typesetter measures a line as its effects draw it (the widened spaces, the size ramp, what the rims, a
    shadow, an extrude, a letter's move reach past the letters, `effects.measure`) and checks the drawing for what it
    cannot measure (a warp's bend, a path's curve): in an oval and in a box, small and large, the drawn ink keeps the
    margin the plain lettering keeps (`MARGIN_EM`, `MARGIN_PX` at least, or the plain letters' own where they come
    nearer), it never touches the bubble's outline, and the size is never larger than what fits so - nor than the
    plain one, but with a size ramp, which sets the first letters smaller -, a probe without a picture giving the
    size the drawing has. The tails and drops are left out here: they give way
    (`test_speed_tails_and_drops_stay_in_their_bubble`)."""
    from taslation.render import typeset

    effects = _undecorated(PRESETS[name])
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


def test_the_size_ramp_and_the_word_room_are_measured_as_drawn(font_path):
    """One measure for the fit and the drawing: a line's width as the fit measures it with the effects
    (`typeset._measure`, `StyledFont.width`) is the width of the ink the drawing gives it (its rims aside), within a
    pixel or two, and never less than it."""
    from taslation.render import typeset
    from taslation.render.effects import glyphs

    text = "Look at all the stars"
    for name in ("impact", "pop", "slam", "crack"):
        effects = replace(PRESETS[name], warp=Warp(), strokes=(), shadow=None, extrude=None, glow=None, filters=(),
                          jitter=replace(PRESETS[name].jitter, shift=0.0, rotate=0.0, scale=0.0))
        look = typeset._looked(font_path, False, effects, (0, 0, 0), None, False)
        font = styled_font(look, 30)
        pieces = typeset._cut(typeset._words(text, "lgc", False), "lgc", "", 0, lambda _t: False)
        typeset._measure(pieces, font, "lgc")
        measured = pieces.cum[-1]
        ss = glyphs.supersampling(30, compose.SS_EM)
        room = compose.word_room(effects.checked(), (0, 0, 0)) * 30
        src = glyphs.source(glyphs.plain_runs([Run(font, text, 10.0, 10.0)]), effects.checked(), 30, ss, False, None,
                            room)
        drawn = (src.ink[2] - src.ink[0]) / ss  # (the ink: the advances less the first and last side bearings)
        assert measured >= drawn - 2.0, (name, measured, drawn)
        assert measured <= drawn + 0.12 * 30, (name, measured, drawn)
        assert font.width(text) >= measured - 1.0  # (where its place is not known: the ramp's largest scale)


def _line_inks(runs, effects: Effects, em: float, box) -> list[np.ndarray]:
    """Each run's ink (working pixels, one frame for all) as the effects place it among all of them: the per-letter
    stage (a path followed) and the warp (an arc, a wave)."""
    from taslation.render.effects import glyphs, warp

    eff = effects.checked()
    ss = glyphs.supersampling(em, compose.SS_EM)
    full = glyphs.source(runs, eff, em, ss, False, box)
    geom = warp.Geometry(full.ink, False, full.lines)
    px = em * ss
    bent = warp.active(eff.warp)
    x0, y0, x1, y1 = warp.bounds(eff.warp, geom, px) if bent else full.ink
    left, top = int(math.floor(x0)) - 8, int(math.floor(y0)) - 8
    shape = (int(math.ceil(y1)) - top + 8, int(math.ceil(x1)) - left + 8)
    out = []
    for k in range(len(runs)):
        mine = glyphs.source(runs, eff, em, ss, False, box, line=k)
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
    "arch, tighter": replace(PRESETS["arch"], warp=Warp(path=(0.1, 0.95, 0.2, -0.3, 0.8, -0.3, 0.9, 0.95))),
    "a bowl": replace(PRESETS["arch"], warp=Warp(path=(0.05, 0.15, 0.3, 0.95, 0.7, 0.95, 0.95, 0.15))),
    "pop": PRESETS["pop"],
    "an arc of 160": Effects(warp=Warp(arc=160.0)),
    "an arc of -120": Effects(warp=Warp(arc=-120.0)),
    "wave": Effects(warp=Warp(wave=0.3)),
    "wobble": PRESETS["wobble"],
}


@pytest.mark.parametrize("name", list(CURVED))
def test_lines_on_a_curve_keep_apart_and_keep_their_letters(font_path, name):
    """Several lines on a path or an arc: each line on its own curve, the path's offset by the line's distance from
    it, so that its letters keep their spacing (the inner lines were set by the path's own length and crowded into a
    blob), and where a curve is too tight for a line the whole block is flattened; an arc's inner line keeps
    `warp.ARC_KEEP` of its length. Measured: no line's ink meets the next one's, a gap of a twentieth of an em at
    least between them, and each line keeps at least three quarters of the ink it has set straight (its letters not
    piled on one another)."""
    from taslation.render.effects import glyphs

    em = 24
    ss = glyphs.supersampling(em, compose.SS_EM)
    font = _font(font_path, em)
    texts = ["Look at all", "the stars", "tonight!"]
    runs = [Run(font, t, 130.0 - font.width(t) / 2.0, 40.0 + k * em * 1.12) for k, t in enumerate(texts)]
    box = (40.0, 20.0, 220.0, 150.0)
    inks = _line_inks(runs, CURVED[name], em, box)
    straight = _line_inks(runs, Effects(), em, box)
    for a, b in zip(inks, inks[1:]):
        assert not (a & b).any(), name
        apart = cv2.distanceTransform((~a).astype(np.uint8), cv2.DIST_L2, 5)
        assert float(apart[b].min()) >= 0.05 * em * ss, (name, float(apart[b].min()) / ss)
    for k, (got, flat) in enumerate(zip(inks, straight)):
        assert got.sum() >= 0.75 * flat.sum(), (name, k, got.sum() / flat.sum())


def test_one_line_on_a_path_is_drawn_as_before(font_path):
    """A single line follows the path as it always did: no flattening, its own curve the path itself."""
    from taslation.render.effects import glyphs

    font = _font(font_path, 30)
    runs = [Run(font, "Over the hill", 40.0, 60.0)]
    eff = PRESETS["arch"].checked()
    ss = glyphs.supersampling(30, compose.SS_EM)
    pieces = glyphs._pieces(runs, eff, ss)
    box = (20.0, 20.0, 260.0, 140.0)
    moved = glyphs._adjustments(pieces, eff, 30, ss, False, box)
    pts = eff.warp.path
    path = glyphs.Bezier([((box[0] + pts[2 * k] * (box[2] - box[0])) * ss - 0.5,
                           (box[1] + pts[2 * k + 1] * (box[3] - box[1])) * ss - 0.5) for k in range(4)])
    mid = (min(p.pivot[0] - p.advance / 2 for p in pieces) + max(p.pivot[0] + p.advance / 2 for p in pieces)) / 2
    for p, (_matrix, target) in zip(pieces, moved):
        want, _tan = path.at(path.length / 2.0 + p.pivot[0] - mid)
        assert np.allclose(target, want, atol=1e-6)


def test_speed_tails_and_drops_stay_in_their_bubble(font_path):
    """Impact's and zoom's tails and a splash's drops are cut at the bubble the lettering was fitted to (its mask,
    `typeset.MARGIN_PX` in) - a tail fades faster so that it ends inside -, in an oval and in a box, small and large:
    no ink of theirs outside the mask, the outline untouched. On a drawing (lettering on the page: no closed shape)
    they keep their length, as drawn without a bubble."""
    for name in ("impact", "zoom", "splash"):
        for case in FIT_CASES:
            page, done, inside, ring = _fitted(case, PRESETS[name], font_path)
            lum = page.astype(int) @ LUMA
            assert not ((lum < 250) & ~inside & ~ring).any(), (name, case)
            assert (page[ring] == 0).all(), (name, case)
    # on the page: the tails as long as without a shape, leaving the region
    text, (w, h), oval, top = "Go, go, go!", (150, 70), True, 24
    region = _bubble(w, h, oval, kind="text")
    from taslation.render import recorder

    image = Image.new("RGB", (w + 120, h + 80), (255, 255, 255))
    with recorder.recorded(image) as calls:
        letter_text(image, region, text, font_path, 9, top, 1.12, False, (255, 255, 255), False, "English", None,
                    None, effects=PRESETS["impact"])
    assert calls and all(c.shape is None for c in calls)
    again = Image.new("RGB", image.size, (255, 255, 255))
    c = calls[0]
    draw_lines(again, list(c.runs), c.effects, c.em, c.colour, c.contour, c.box)
    assert np.array_equal(np.asarray(again), np.asarray(image))
    lum = np.asarray(image).astype(int) @ LUMA
    outside = np.ones(lum.shape, bool)
    outside[region.y0:region.y1, region.x0:region.x1] = region.mask == 0
    assert ((lum < 250) & outside).sum() > 20  # (they run on past the region, as long as they are)


def test_tails_ending_inside_their_room_fade_faster():
    """`filters._quickened`: a row whose tail would run past the room ahead of its lettering fades so much faster
    that it is gone before the room ends; a row with room enough keeps its fade."""
    from taslation.render.effects import filters

    soft = np.zeros((2, 100), np.float32)
    soft[:, 60:70] = 1.0  # (turned: the tails run to +x from column 69)
    room = np.ones((2, 100), bool)
    room[0, 80:] = False  # row 0: ten pixels of room ahead; row 1: all of it
    lnd = np.full((2, 1), math.log(0.5) / 20.0, np.float32)  # (halved every 20 px: under a third after ~32)
    got = filters._quickened(lnd, soft, room)
    assert got[1] == 1.0
    assert got[0] > 3.0 and math.log(3.0) / (-lnd[0, 0] * got[0]) <= 10.5
