"""The lettering effects (`render.effects`): their settings read from anything a file may hold, the same picture for
the same seed, the same look at any size, each stage measured (stroke widths, the shadow's offset, a gradient's ends,
a tone's pitch, an arc's rise, a path followed, one letter moved alone), the picture's bounds, the time it takes, and
the typesetter's hook: no effect is the lettering as it always was, pixel for pixel. Window-free; the system's font
(skipped where there is none)."""

from __future__ import annotations

import json
import math
import time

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
def test_effects_letter_at_the_same_size_and_change_the_picture(name):
    case = HOOK_CASES[name]
    _skip_without_glyphs(case)
    plain, done = _lettered(case, None)
    effected, again = _lettered(case, PRESETS["pop"])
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
