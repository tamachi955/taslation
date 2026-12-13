"""A region's stored lettering mask registered against the reader's page (`render.register`, round 2's rule of the layer
measurement): the content shifted by 0.3 % and 1 % of the page box and shown 1 % larger is found again within a
pixel; repeated lettering (a row of like strokes) and lettering that a dense drawing swamps are not trusted and leave
the region where its box puts it; a writer's lock that was not sure keeps the box too."""
from __future__ import annotations

import cv2
import numpy as np
import pytest

from taslation.render import register

H, W = 1170, 800
X0, Y0 = 360, 420  # the region's crop on the page
CH, CW = 150, 110


def glyphs(seed: int = 7) -> np.ndarray:
    """A column of made-up glyphs (strokes 3 px wide) in the crop: no two alike."""
    rng = np.random.default_rng(seed)
    m = np.zeros((CH, CW), np.uint8)
    for row in range(4):
        top = 12 + 32 * row
        for _ in range(4):
            p = rng.integers(0, 26, 4)
            cv2.line(m, (40 + int(p[0]), top + int(p[1])), (40 + int(p[2]), top + int(p[3])), 1, 3)
    return m


def page_with(mask: np.ndarray, drawing: int = 0, seed: int = 1) -> np.ndarray:
    """A white page with *mask*'s lettering in black at the crop (anti-aliased), a white ring round it, and
    *drawing* lines of a drawing near it."""
    rng = np.random.default_rng(seed)
    page = np.full((H, W), 238.0, np.float32)
    for _ in range(drawing):
        p = rng.integers(-60, 60, 4)
        cx, cy = X0 + CW // 2, Y0 + CH // 2
        cv2.line(page, (cx + 2 * int(p[0]), cy + 2 * int(p[1])), (cx + 2 * int(p[2]), cy + 2 * int(p[3])), 20.0,
                 int(rng.integers(2, 6)))
    crop = page[Y0:Y0 + CH, X0:X0 + CW]
    crop[cv2.dilate(mask, np.ones((5, 5), np.uint8)) > 0] = 250.0
    crop[mask > 0] = 15.0
    return cv2.GaussianBlur(page, (0, 0), 0.6)


def moved(page: np.ndarray, dx: float, dy: float, zoom: float = 1.0) -> np.ndarray:
    """The page as another viewer shows it: its content moved by (*dx*, *dy*) and *zoom*-ed from the box's top left
    (a page shown that much larger in a box placed alike)."""
    mat = np.array([[zoom, 0, dx], [0, zoom, dy]], np.float32)
    return cv2.warpAffine(page, mat, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def _residual(placed: register.Placement, dx: float, dy: float, zoom: float, mask: np.ndarray) -> float:
    ys, xs = np.nonzero(mask)
    pts = np.stack([xs + 0.5, ys + 0.5], axis=1).astype(np.float64)
    got = register.apply(placed.matrix, pts) + [X0, Y0]
    page_pts = pts + [X0, Y0]
    truth = page_pts * zoom + [dx, dy]
    return float(np.linalg.norm(got - truth, axis=1).mean())


@pytest.mark.parametrize("dx,dy,zoom", [(0.003 * W, 0.003 * H, 1.0), (-0.01 * W, 0.01 * H, 1.0),
                                        (0.0, 0.0, 1.01)])
def test_a_page_box_off_or_scaled_is_registered_within_a_pixel(dx: float, dy: float, zoom: float) -> None:
    mask = glyphs()
    writer = page_with(mask)
    own = register.self_register(writer, mask, (X0, Y0, X0 + CW, Y0 + CH), False)
    assert own["sure"] == 1.0
    assert abs(own["dx"]) < 0.5 and abs(own["dy"]) < 0.5
    reader = moved(writer, dx, dy, zoom)
    placed = register.place(reader, mask.astype(np.float32), X0, Y0, own, 1.0)
    assert placed.trusted and placed.used
    assert _residual(placed, dx, dy, zoom, mask) < 1.0
    assert _residual(register.Placement(register.IDENTITY, False, False, 0, 0, 0), dx, dy, zoom, mask) > 2.0


def test_a_registration_that_moves_the_mask_too_little_keeps_the_box() -> None:
    mask = glyphs()
    writer = page_with(mask)
    own = register.self_register(writer, mask, (X0, Y0, X0 + CW, Y0 + CH), False)
    placed = register.place(moved(writer, 0.4, -0.3), mask.astype(np.float32), X0, Y0, own, 1.0)
    assert placed.trusted and not placed.used
    assert np.array_equal(placed.matrix, register.IDENTITY)


def test_repeated_lettering_is_not_trusted() -> None:
    """A row of twelve like strokes 8 px apart (a sound effect's repeated stroke): a shift by one of them matches all
    but one, a peak of its own beside the true one, and the ratio stays under `REG_RATIO`."""
    mask = np.zeros((CH, CW), np.uint8)
    for k in range(12):
        cv2.line(mask, (4 + 8 * k, 55), (4 + 8 * k, 95), 1, 3)
    writer = page_with(mask)
    own = register.self_register(writer, mask, (X0, Y0, X0 + CW, Y0 + CH), False)
    assert own["sure"] == 0.0
    placed = register.place(moved(writer, 5.0, 3.0), mask.astype(np.float32), X0, Y0, own, 1.0)
    assert not placed.used and np.array_equal(placed.matrix, register.IDENTITY)


def test_lettering_a_dense_drawing_swamps_is_not_trusted() -> None:
    mask = glyphs()
    writer = page_with(mask, drawing=160)
    own = register.self_register(writer, mask, (X0, Y0, X0 + CW, Y0 + CH), False)
    reader = moved(writer, 6.0, -4.0)
    raw = register.register(reader, mask.astype(np.float32), X0, Y0, False, 1.0)
    assert not (own["sure"] and register.sure(raw))
    assert not register.place(reader, mask.astype(np.float32), X0, Y0, own, 1.0).used


def test_no_lock_stored_keeps_the_box() -> None:
    mask = glyphs()
    reader = moved(page_with(mask), 6.0, 6.0)
    for own in (None, {"dx": 0.0, "dy": 0.0, "k": 1.0, "sure": 0.0}):
        placed = register.place(reader, mask.astype(np.float32), X0, Y0, own, 1.0)
        assert not placed.trusted and not placed.used
