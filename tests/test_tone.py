"""A screentone as one period's tile on its lattice (`render.tone`): found and fitted on the ground round a hole, the
hole filled with it in the program's own erase (`own_erase.redraw`'s "tile") on dot tones of 3 to 8 px, a checker of
single pixels and a graded tone, declined on noise, gradients, flat grounds, a smooth wave and colour - and nothing
changed then, the erase going on as before; the reader's refit of a stored tile to a page drawn a little shifted and
scaled."""
from __future__ import annotations

import math

import cv2
import numpy as np
import pytest

from taslation.render import artwork, own_erase, tone

H = W = 160
INK, PAPER = 40.0, 230.0


def halftone(pitch: float, angle: float, cov: float = 0.3, graded: bool = False, checker: bool = False,
             h: int = H, w: int = W, shift: tuple[float, float] = (0.0, 0.0), zoom: float = 1.0) -> np.ndarray:
    """A grey screentone drawn with 4 x 4 samples a pixel: round dots of *cov* (graded: 0.1 to 0.55 across) on the
    lattice of *pitch* turned by *angle*, or a checker of single pixels; the page *shift*-ed and *zoom*-ed."""
    off = (np.arange(4) + 0.5) / 4
    yy, xx = np.mgrid[0:h, 0:w]
    a = math.radians(angle)
    v = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]) * pitch
    inv = np.linalg.inv(v)
    out = np.zeros((h, w))
    for oy in off:
        for ox in off:
            px, py = (xx + ox) / zoom + shift[0], (yy + oy) / zoom + shift[1]
            if checker:
                hit = ((np.floor(px) + np.floor(py)) % 2) == 0
            else:
                ab = np.stack([px, py], -1) @ inv
                d = (ab - np.round(ab)) @ v
                c = (0.1 + 0.45 * px / w) if graded else cov
                hit = (d ** 2).sum(-1) < c * pitch * pitch / math.pi
            out += np.where(hit, INK, PAPER)
    return out / 16


def rgb(g: np.ndarray) -> np.ndarray:
    return np.repeat(np.clip(np.round(g), 0, 255).astype(np.uint8)[..., None], 3, axis=2)


def lettering() -> np.ndarray:
    """A hole like a short line of lettering's: an ellipse 68 x 40 px, turned."""
    m = np.zeros((H, W), np.uint8)
    cv2.ellipse(m, (W // 2, H // 2), (34, 20), 15, 0, 360, 255, -1)
    return m > 0


def _taken(hole: np.ndarray) -> np.ndarray:
    return cv2.dilate(hole.astype(np.uint8), np.ones((2 * tone.TONE_GROW + 1,) * 2, np.uint8)) > 0


@pytest.mark.parametrize("pitch,angle", [(3, 45), (4, 45), (6, 30), (8, 15)])
def test_a_dot_tone_is_filled_from_its_tile_close_to_the_truth(pitch: float, angle: float) -> None:
    truth = rgb(halftone(pitch, angle))
    hole = lettering()
    page = truth.copy()
    page[hole] = 0
    assert tone.fill(page, hole, 1.0)
    near = _taken(hole)
    err = np.abs(page[..., 0].astype(float) - truth[..., 0])[near].mean()
    assert err < 8.0  # (measured 2.6 to 3.9 levels; a flat fill with the ground's mean leaves 53 to 70)
    assert np.array_equal(page[~near], truth[~near])  # nothing outside the hole taken wider


def test_the_lattice_found_is_the_drawn_one() -> None:
    hole = lettering()
    g = halftone(6, 30).astype(np.float32)
    found = tone.fit(g, tone.ground_ring(hole, tone.TONE_BAND))
    assert found is not None and found.conf >= tone.TONE_CONF and found.r2_out >= tone.TILE_SURE
    assert abs(found.pitch - 6.0) < 0.06
    assert found.tile.shape == (tone.TILE_N, tone.TILE_N)


def test_a_checker_of_single_pixels_is_filled() -> None:
    """Its lattice's vectors are 1.41 px long: every pixel round a node of it is a node too (`lattice` then takes
    each peak where it should be)."""
    truth = rgb(halftone(1.41, 45, checker=True))
    hole = lettering()
    page = truth.copy()
    page[hole] = 0
    assert tone.fill(page, hole, 1.0)
    assert np.abs(page[..., 0].astype(float) - truth[..., 0]).max() <= 2


def test_a_graded_tone_is_filled_with_its_mean_period_better_than_by_its_repeats() -> None:
    truth = rgb(halftone(6, 45, graded=True))
    hole = lettering()
    page, other = truth.copy(), truth.copy()
    page[hole] = other[hole] = 0
    assert tone.fill(page, hole, 1.0)
    near = _taken(hole)
    err = np.abs(page[..., 0].astype(float) - truth[..., 0])[near].mean()
    assert err < 15.0  # (measured 10.8; the tone fill from the pattern's repeats 25.7)
    assert artwork.fill_tone(other, hole, 1.0)
    assert err < np.abs(other[..., 0].astype(float) - truth[..., 0])[near].mean()


def _grounds() -> dict[str, np.ndarray]:
    rng = np.random.default_rng(1)
    yy, xx = np.mgrid[0:H, 0:W]
    return {"noise": 128 + 40 * rng.standard_normal((H, W)), "gradient": np.tile(np.linspace(40, 220, W), (H, 1)),
            "flat": np.full((H, W), 200.0), "wave": 128 + 80 * np.cos(np.hypot(yy - 80, xx - 80) / 20)}


@pytest.mark.parametrize("name", ["noise", "gradient", "flat", "wave"])
def test_a_ground_with_no_lattice_is_declined_and_left_as_it_was(name: str) -> None:
    page = rgb(_grounds()[name])
    hole = lettering()
    page[hole] = 0
    before = page.copy()
    assert not tone.fill(page, hole, 1.0)
    assert np.array_equal(page, before)


def test_a_tone_in_colour_is_declined() -> None:
    page = rgb(halftone(6, 30))
    page[..., 0] = np.clip(page[..., 0].astype(int) + 60, 0, 255).astype(np.uint8)  # (a red tint)
    hole = lettering()
    page[hole] = 0
    before = page.copy()
    assert not tone.fill(page, hole, 1.0)
    assert np.array_equal(page, before)


def test_a_line_of_the_drawing_through_the_ring_leaves_the_fit_sure_and_itself_untouched() -> None:
    g = halftone(5, 20)
    g[:, 20:23] = 0.0  # (a line down the page, 57 px left of the hole's centre: in its ring, not in it)
    truth = rgb(g)
    hole = lettering()
    page = truth.copy()
    page[hole] = 0
    assert tone.fill(page, hole, 1.0)
    assert np.array_equal(page[:, 20:23], truth[:, 20:23])


def _old_redraw(image: np.ndarray, hole: np.ndarray, scale: float = 1.0) -> str:
    """`own_erase.redraw` as it was before the tile."""
    if not hole.any():
        return ""
    if artwork.fill_tone(image, hole, scale):
        return "tone"
    if artwork.plain_ground(image, hole, scale=scale) and artwork.fill_ground(image, hole, scale=scale):
        return "ground"
    if artwork.fill_fine(image, hole, scale):
        return "fine"
    ys, xs = np.nonzero(hole)
    m = 4 * artwork.TELEA_RADIUS
    x0, y0 = max(0, int(xs.min()) - m), max(0, int(ys.min()) - m)
    x1, y1 = min(W, int(xs.max()) + 1 + m), min(H, int(ys.max()) + 1 + m)
    part, sub = image[y0:y1, x0:x1], hole[y0:y1, x0:x1]
    part[sub] = artwork.telea(part, sub)[sub]
    return "telea"


@pytest.mark.parametrize("name", ["noise", "gradient", "flat", "wave"])
def test_the_own_erase_is_byte_identical_where_the_tile_is_not_taken(name: str) -> None:
    page = rgb(_grounds()[name])
    hole = lettering()
    page[hole] = 0
    a, b = page.copy(), page.copy()
    assert own_erase.redraw(a, hole) == _old_redraw(b, hole)
    assert np.array_equal(a, b)


def test_the_own_erase_takes_the_tile_on_a_sure_tone() -> None:
    page = rgb(halftone(4, 45))
    hole = lettering()
    page[hole] = 0
    assert own_erase.redraw(page, hole) == "tile"


def test_the_reader_refits_a_stored_tile_to_its_own_page_shifted_and_scaled() -> None:
    """The writer's tile on its page; the reader's page drawn 0.37 px and 0.21 px off and 1 % larger: the refit finds
    the phase and the pitch again (the share of its ring's variance it explains stays high)."""
    hole = lettering()
    ring = tone.ground_ring(hole, tone.TONE_BAND)
    found = tone.fit(halftone(6, 30).astype(np.float32), ring)
    assert found is not None
    reader = halftone(6, 30, shift=(0.37, 0.21), zoom=1.01).astype(np.float32)
    _t, v, _c, gain, _off, _soft, share = tone.tile_refit(found.tile, found.v, found.c, reader, ring)
    assert share > 0.8
    assert abs(float(np.linalg.norm(v[0])) / found.pitch - 1.01) < 0.006
    assert 0.8 < gain < 1.25
