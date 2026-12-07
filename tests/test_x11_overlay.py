"""The see-through layer's window on X11 (`taslation.capture.x11.overlay`, stage 2 of the port): what needs no X
server on every system (a picture's bytes as the server takes them, the input region's rectangles, the pictures it
shows, no window without an X server), and - on the Linux workflow's Xvfb with openbox and picom - the window over the
stand-in viewer of tests/test_x11_desktop.py: its clear pixels show the viewer, its opaque ones themselves, its half
clear ones blended; the viewer's own pixels are still the viewer's; it is in no list, moves, hides and goes; and the
pointer goes through it to the viewer except in the boxes it is told to take. Nothing is sent to the X server but the
tests' own windows' requests: no key, no click (where a press would go is asked of the server, not tried)."""

from __future__ import annotations

import numpy as np
import pytest
from test_x11_desktop import (  # noqa: F401 (standin: the fixture)
    BLUE,
    GREEN,
    RED,
    _close,
    _colour,
    _halves,
    _until,
    needs_x,
    standin,
)

from taslation.capture.x11 import desktop, xlib
from taslation.capture.x11.overlay import Overlay, picture_size

WIDTH, HEIGHT = 120, 100  # the test's picture: three bands of 40 pixels, clear, opaque green, half-clear white
HALF_WHITE_OVER = {RED: (252, 153, 153), BLUE: (153, 153, 252)}  # 128 + under x 127/255, premultiplied "over"


# ------------------------------------------------------------------ on every system
def test_a_picture_s_bytes_as_the_server_takes_them():
    bgra = np.arange(2 * 3 * 4, dtype=np.uint8).reshape(2, 3, 4)  # (the first pixel: blue 0, green 1, red 2, alpha 3)
    same = xlib.in_server_order(bgra, xlib.TRUE_COLOUR_MASKS, xlib.LSB_FIRST)
    assert np.shares_memory(same, bgra) and np.array_equal(same, bgra)  # (a little-endian server's: as it is)
    turned = xlib.in_server_order(bgra, xlib.TRUE_COLOUR_MASKS, xlib.MSB_FIRST)
    assert turned[0, 0].tolist() == [3, 2, 1, 0] and np.array_equal(turned, bgra[:, :, ::-1])  # (alpha, red, ...)
    assert xlib.in_server_order(bgra, (0xFF, 0xFF00, 0xFF0000), xlib.LSB_FIRST)[0, 0].tolist() == [2, 1, 0, 3]
    assert bgra[0, 0].tolist() == [0, 1, 2, 3]  # (the picture left as it was)


def test_the_input_region_s_rectangles():
    assert xlib.rectangles([(0, 0, 50, 40), (10, 10, 10, 20), (5, 9, 8, 3)]) == [(0, 0, 50, 40)]  # (empty: dropped)
    assert xlib.rectangles([(-40000, 5, 40000, 6)]) == [(-32768, 5, 65535, 1)]  # (held to the protocol's numbers)
    assert xlib.rectangles([]) == []


def test_the_pictures_the_window_shows():
    assert picture_size(np.zeros((3, 5, 4), np.uint8)) == (5, 3)
    for wrong in (np.zeros((3, 5, 3), np.uint8), np.zeros((3, 5, 4), np.float32), np.zeros((3, 5), np.uint8),
                  np.zeros((0, 5, 4), np.uint8), np.zeros((2, 40000, 4), np.uint8)):
        with pytest.raises(ValueError):
            picture_size(wrong)


def test_without_an_x_server_there_is_no_window(monkeypatch):
    monkeypatch.delenv("DISPLAY", raising=False)
    with pytest.raises(xlib.XUnavailable):
        Overlay()


# ------------------------------------------------------------------ on an X server: over the stand-in viewer
def _picture() -> np.ndarray:
    """The test's picture, premultiplied BGRA: clear, opaque green, white at alpha 128 - from left to right."""
    picture = np.zeros((HEIGHT, WIDTH, 4), np.uint8)
    picture[:, 40:80] = (GREEN[2], GREEN[1], GREEN[0], 255)
    picture[:, 80:120] = (128, 128, 128, 128)
    return picture


def _bands(at: tuple[int, int]) -> list[tuple[int, ...]]:
    """The colours on the screen of the picture's three bands shown at *at* (each without its edges)."""
    pixels = np.asarray(desktop.capture_screen_rect(at[0], at[1], WIDTH, HEIGHT))
    return [_colour(pixels[10:HEIGHT - 10, left + 6:left + 34]) for left in (0, 40, 80)]


def _shows(at: tuple[int, int], *colours: tuple[int, int, int]) -> bool:
    return _until(lambda: all(_close(found, want) for found, want in zip(_bands(at), colours)))


@needs_x
def test_the_window_shows_its_picture_see_through_over_the_viewer(standin):
    f = standin.facts
    at = (f["x"] + 20, f["y"] + 40)  # (on the stand-in's red half)
    overlay = Overlay("Layer test window")
    try:
        assert overlay.composited(), "no compositing manager: the clear pixels would show black"
        assert overlay.show(_picture(), at) and overlay.shown and overlay.placed == at + (WIDTH, HEIGHT)
        assert _shows(at, RED, GREEN, HALF_WHITE_OVER[RED]), _bands(at)
        under = _halves(desktop.capture_window(f["canvas"]))  # (the viewer's own pixels, not the layer's)
        assert _close(under[0], RED) and _close(under[1], BLUE), under
        assert not any(w.hwnd == overlay.window or w.title == "Layer test window" for w in desktop.list_windows(True))
        assert desktop.foreground_window() != overlay.window
        assert not desktop.behind_others(f["canvas"])  # (click-through: over nothing, as on Windows)

        moved = (f["x"] + 180, f["y"] + 40)  # (on the blue half)
        assert overlay.move(moved) and overlay.placed == moved + (WIDTH, HEIGHT)
        assert _shows(moved, BLUE, GREEN, HALF_WHITE_OVER[BLUE]), _bands(moved)
        assert _shows(at, RED, RED, RED), _bands(at)  # (the viewer again where it was)
        overlay.hide()
        assert not overlay.shown and _shows(moved, BLUE, BLUE, BLUE), _bands(moved)
        assert overlay.show(_picture(), at) and _shows(at, RED, GREEN, HALF_WHITE_OVER[RED]), _bands(at)
        picture = _picture()
        picture[:, 40:80] = 0  # (a new picture in its place: the green band clear now)
        assert overlay.show(picture, at) and _shows(at, RED, RED, HALF_WHITE_OVER[RED]), _bands(at)
    finally:
        overlay.close()
    assert _shows(at, RED, RED, RED), _bands(at)


@needs_x
def test_the_pointer_goes_through_the_window_but_in_the_boxes_it_takes(standin):
    f = standin.facts
    at = (f["x"] + 20, f["y"] + 40)
    overlay = Overlay()
    c = xlib.shared()
    window = overlay.window
    try:
        assert overlay.show(_picture(), at)
        inside, beside = (at[0] + 10, at[1] + 10), (at[0] + 70, at[1] + 10)
        with c.use():
            top = desktop._top(c, f["canvas"])  # (the stand-in's frame: what a press there would reach)
            assert top and c.child_at(*inside) == top and c.child_at(*beside) == top
            assert c.input_empty(overlay.window)
        assert overlay.take([(0, 0, 50, 50)])
        with c.use():
            assert c.child_at(*inside) == overlay.window and c.child_at(*beside) == top
            assert not c.input_empty(overlay.window)
        assert desktop.behind_others(f["canvas"])  # (it takes the pointer there: over the viewer, as on Windows)
        assert overlay.take([(0, 0, 50, 50)])  # (the same boxes: nothing asked of the server)
        assert overlay.take([])
        with c.use():
            assert c.child_at(*inside) == top and c.input_empty(overlay.window)
        assert not desktop.behind_others(f["canvas"])
    finally:
        overlay.close()
    assert overlay.window == 0 and overlay.c.dpy == 0 and not overlay.show(_picture(), at)
    with c.use():
        assert c.attributes(window) is None  # (gone with its connection)
