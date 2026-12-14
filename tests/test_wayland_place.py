"""Stage 2 of the port to Wayland against made-up frames, on every system (no compositor, no portal, no PipeWire):
the shared window's place found in the screen's picture (`capture.wayland.place`: the masked match, the cheap check,
TASlation's own covers, the tracker's states), the screen's stream and its own session (`capture.wayland.screen`),
the portal's streams sorted by their kind and the tokens kept for both (`capture.wayland.portal`), the desktop's and
the layer's answers from the place found, and the lines said (`capture.wayland.desktop`). What a real compositor
gives: tests/test_wayland_live.py's stage 2 legs, in the Wayland core workflow, which print the measured numbers."""

from __future__ import annotations

import threading
import time

import numpy as np
import pytest

from taslation.capture.frames import Frame
from taslation.capture.wayland import desktop, layer, place, portal, screen, stream, wire
from taslation.capture.windowinfo import CaptureError
from wayland_fakes import FakeBus, wait

ONE = wire.Output("one", 0, 0, 1280, 1024, (1280, 1024), 1, 0)
TWO = wire.Output("two", 1280, 0, 1280, 1024, (1280, 1024), 1, 0)
SCALED = wire.Output("scaled", 0, 0, 1280, 1024, (2560, 2048), 2, 0)
W, H = 1280, 1024
WIN = (900, 700)  # (the window's drawn part)
DRAWN_AT = (26, 23)  # (where an output-sized window stream draws it: not the window's place on the screen)


def pattern(width: int, height: int, block: int = 16, seed: int = 1) -> np.ndarray:
    """A made-up picture (BGRA, opaque) of coloured blocks: edges everywhere, no two places alike."""
    cells = np.random.default_rng(seed).integers(0, 256, (-(-height // block), -(-width // block), 3), np.uint8)
    out = np.full((height, width, 4), 255, np.uint8)
    out[..., :3] = np.repeat(np.repeat(cells, block, 0), block, 1)[:height, :width]
    return out


def desktop_picture(seed: int = 9) -> np.ndarray:
    """A made-up desktop: large soft blocks (a wallpaper)."""
    out = pattern(W, H, 64, seed)
    out[..., :3] = out[..., :3] // 2 + 40
    return out


def screen_with(window: np.ndarray | None, at: tuple[int, int], base: np.ndarray | None = None) -> np.ndarray:
    out = (desktop_picture() if base is None else base).copy()
    if window is not None:
        h, w = window.shape[:2]
        out[at[1]:at[1] + h, at[0]:at[0] + w] = window[..., :4]
    return out


def output_sized(window: np.ndarray, drawn_at: tuple[int, int] = DRAWN_AT) -> np.ndarray:
    """An output-sized window stream with an alpha: the window drawn at *drawn_at*, the rest clear."""
    out = np.zeros((H, W, 4), np.uint8)
    h, w = window.shape[:2]
    out[drawn_at[1]:drawn_at[1] + h, drawn_at[0]:drawn_at[0] + w] = window
    return out


class Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def tracker_of(frames: dict, output=ONE, alpha: bool = True, covers: place.Covers | None = None,
               clock: Clock | None = None) -> place.Tracker:
    """A tracker whose window stream's newest frame is ``frames["window"]`` (a Frame)."""
    return place.Tracker(lambda: frames.get("window"), lambda: alpha,
                         lambda size: output if tuple(size) == (output.pixels if output.scale > 1 else
                                                               (output.width, output.height)) else None,
                         covers if covers is not None else place.Covers(), clock or Clock())


def frame_of(bgra: np.ndarray, seq: int = 1) -> Frame:
    return Frame(bgra, seq, False, seq)


# ------------------------------------------------------------------ the window frame's drawn part
def test_the_drawn_part_is_the_box_of_the_opaque_pixels_with_an_alpha_else_the_whole_frame():
    window = pattern(*WIN)
    window[:4, :4, 3] = 0  # (a rounded corner: inside the box all the same)
    stream_frame = output_sized(window)
    stream_frame[DRAWN_AT[1] + 10, DRAWN_AT[0] - 5, 3] = 120  # (a shadow's pixel: not the window's)
    box = place.drawn_box(stream_frame, alpha=True)
    assert box == (26, 23, 926, 723)
    assert place.drawn_holds(stream_frame, True, box)
    assert place.drawn_box(stream_frame, alpha=False) == (0, 0, W, H)
    assert place.drawn_box(np.zeros((10, 10, 4), np.uint8), alpha=True) is None
    moved = output_sized(window, (40, 23))
    assert not place.drawn_holds(moved, True, box)  # (drawn elsewhere: a new match)
    smaller = output_sized(window[:600, :800])
    assert not place.drawn_holds(smaller, True, box)
    assert place.drawn_holds(window, False, (0, 0, 900, 700)) and not place.drawn_holds(window, False, box)


def test_a_drawn_part_cut_by_the_frame_s_edge_is_told_from_a_window_made_smaller_maximised_or_snapped():
    """`cut_by_edge` (`stream._Session._cut`): the drawn box of a frame of the same size no larger either way, against
    an edge of the frame where the one before was not, and smaller across it - ci/linux-63 and -65's frame after the
    move, GNOME, an X11 client's 900 x 737 window under XWayland; not a window made smaller, maximised, full screen,
    snapped to a half, back from full screen or maximised."""
    size, before = (1280, 1024), (14, 12, 914, 749)
    assert place.cut_by_edge(before, (0, 0, 794, 699), size)  # (the frame after the move: its top left cut)
    assert place.cut_by_edge(before, (0, 12, 794, 749), size)  # (its left alone)
    assert place.cut_by_edge((400, 300, 1200, 900), (500, 300, 1280, 900), size)  # (the right edge)
    assert place.cut_by_edge((400, 300, 1200, 900), (400, 450, 1200, 1024), size)  # (the bottom edge)
    assert not place.cut_by_edge(before, (14, 12, 700, 600), size)  # (made smaller: away from the edges)
    assert not place.cut_by_edge(before, (0, 0, 1280, 992), size)  # (maximised: it grows)
    assert not place.cut_by_edge(before, (0, 0, 1280, 1024), size)  # (full screen)
    assert not place.cut_by_edge(before, (0, 0, 640, 1024), size)  # (snapped to the left half: higher)
    assert not place.cut_by_edge((0, 0, 1280, 1024), (4, 4, 948, 785), size)  # (back from full screen)
    assert not place.cut_by_edge((0, 0, 1280, 992), (0, 0, 640, 992), size)  # (from maximised to the left half)
    assert not place.cut_by_edge(before, before, size)  # (the same box)


# ------------------------------------------------------------------ the masked match
def test_a_window_on_the_screen_is_found_exactly_whatever_its_stream_s_kind():
    window = pattern(*WIN, seed=3)
    on_screen = screen_with(window, (210, 140))
    for stream_frame, alpha in ((output_sized(window), True), (window, False)):
        found = place.find(stream_frame, place.drawn_box(stream_frame, alpha), alpha, on_screen)
        assert found.found, found.facts()
        assert found.at == (210, 140) and found.size == WIN and found.ratio == 1.0
        assert found.share == 1.0 and found.edge_share == 1.0 and found.lead >= place.LEAD_MIN
        print("made-up match:", found.facts())
    # a window at the screen's very corner and one of the screen's own size (full screen)
    assert place.find(window, (0, 0, 900, 700), False, screen_with(window, (380, 324))).at == (380, 324)
    whole = pattern(W, H, seed=4)
    assert place.find(whole, (0, 0, W, H), False, whole).at == (0, 0)


def test_a_blank_or_plain_window_is_found_nowhere():
    on_screen = screen_with(None, (0, 0))
    blank = np.full((700, 900, 4), 255, np.uint8)
    on_screen[100:800, 100:1000] = blank
    got = place.find(blank, (0, 0, 900, 700), False, on_screen)
    assert not got.found and got.why == "no edges"
    plain = blank.copy()
    plain[300:306, 400:406, :3] = 0  # (one small mark: too few edges to tell a place)
    on_screen[100:800, 100:1000] = plain
    got = place.find(plain, (0, 0, 900, 700), False, on_screen)
    assert not got.found and got.why == "no edges"


def test_a_window_shown_twice_is_not_found_and_one_shifted_or_elsewhere_neither():
    window = pattern(300, 250, seed=5)
    twice = screen_with(window, (60, 50))
    twice[600:850, 700:1000] = window
    got = place.find(window, (0, 0, 300, 250), False, twice)
    assert not got.found and got.why == "not alone" and got.lead < place.LEAD_MIN
    print("made-up twice:", got.facts())
    # a picture of another window there: unlike
    other = screen_with(pattern(300, 250, seed=6), (60, 50))
    got = place.find(window, (0, 0, 300, 250), False, other)
    assert not got.found and got.why == "unlike" and got.share < place.SHARE_MIN
    # the window larger than the screen
    assert place.find(pattern(W + 10, 100), (0, 0, W + 10, 100), False, twice).why == "larger than the screen"


def test_at_scale_2_the_window_is_found_whether_its_stream_is_at_the_logical_size_or_in_pixels():
    window = pattern(*WIN, seed=3)
    logical_screen = screen_with(window, (210, 140))
    pixels = np.repeat(np.repeat(logical_screen, 2, 0), 2, 1)  # (the screen at scale 2)
    ratios = place.ratios_for((2 * W, 2 * H), SCALED)
    assert ratios == [1.0, 2.0]
    got = place.find(window, (0, 0, 900, 700), False, pixels, None, ratios)  # (a stream at the logical size)
    assert got.found and got.ratio == 2.0 and got.at == (420, 280) and got.size == (1800, 1400), got.facts()
    big = np.repeat(np.repeat(window, 2, 0), 2, 1)  # (a stream in the output's pixels)
    got = place.find(big, (0, 0, 1800, 1400), False, pixels, None, ratios)
    assert got.found and got.ratio == 1.0 and got.at == (420, 280), got.facts()
    print("made-up scale 2:", got.facts())


def test_taslation_s_own_pictures_over_the_window_are_left_out_of_the_match():
    window = pattern(*WIN, seed=3)
    on_screen = screen_with(window, (210, 140))
    lettering = np.zeros((700, 900, 4), np.uint8)  # (the lettering over a third of the window)
    lettering[50:350, 100:700] = (255, 255, 255, 255)
    lettering[100:120, 150:650, :3] = 0
    covered_screen = on_screen.copy()
    shown = lettering[..., 3] > 0
    covered_screen[140:840, 210:1110][shown] = lettering[shown]
    plain = place.find(window, (0, 0, 900, 700), False, covered_screen)
    assert not plain.found and plain.why == "unlike"  # (the lettering is in the screen's picture)
    covers = place.Covers()
    covers.put("lettering", (210, 140), lettering[..., 3])
    mask = covers.mask(ONE, 1.0, (H, W))
    assert mask[140 + 60, 210 + 110] and not mask[140 + 600, 210 + 800]
    got = place.find(window, (0, 0, 900, 700), False, covered_screen, mask)
    assert got.found and got.at == (210, 140) and got.compared < 630000, got.facts()
    # TASlation's own windows: their rectangles and a margin
    own = place.Covers(extra=lambda: [(300, 300, 500, 400)])
    assert own.hit(ONE, 1.0, np.array([290, 600]), np.array([290, 350])).tolist() == [True, False]
    # covered all over: too few pixels left to tell
    most = place.Covers(extra=lambda: [(0, 0, W, H)])
    got = place.find(window, (0, 0, 900, 700), False, covered_screen, most.mask(ONE, 1.0, (H, W)))
    assert not got.found and got.why == "too few pixels"


def test_a_picture_hidden_still_covers_a_moment_and_a_moved_one_covers_both_places():
    clock = Clock()
    covers = place.Covers(clock=clock)
    alpha = np.zeros((40, 80), np.uint8)
    alpha[10:30, 10:70] = 255
    covers.put("pane", (100, 100), alpha)
    xs, ys = np.array([130, 330]), np.array([115, 115])
    assert covers.hit(ONE, 1.0, xs, ys).tolist() == [True, False]
    covers.move("pane", (300, 100))
    assert covers.hit(ONE, 1.0, xs, ys).tolist() == [True, True]  # (the frames lag: both places for a moment)
    clock.t += place.COVER_KEEP_S + 0.01
    assert covers.hit(ONE, 1.0, xs, ys).tolist() == [False, True]
    covers.drop("pane")
    assert covers.hit(ONE, 1.0, xs, ys).tolist() == [False, True]
    clock.t += place.COVER_KEEP_S + 0.01
    assert covers.hit(ONE, 1.0, xs, ys).tolist() == [False, False] and covers.mask(ONE, 1.0, (H, W)) is None
    # an editing page's alpha of 1 covers nothing
    faint = np.ones((40, 80), np.uint8)
    covers.put("lettering", (0, 0), faint)
    assert covers.mask(ONE, 1.0, (H, W)) is None


# ------------------------------------------------------------------ the tracker: found, kept, lost, found again
def test_the_tracker_finds_the_window_keeps_it_loses_it_moved_and_finds_it_again():
    clock = Clock()
    window = pattern(*WIN, seed=3)
    frames = {"window": frame_of(output_sized(window))}
    tracker = tracker_of(frames, clock=clock)
    told = []
    tracker.add_listener(lambda: told.append(tracker.state()))
    assert tracker.state() == place.SEARCHING and tracker.place() is None and tracker.step() is None
    first = screen_with(window, (210, 140))
    tracker.screen_frame(first)
    assert tracker._screen is not None  # (a copy while a match is due)
    got = tracker.step()
    assert got.found and tracker.state() == place.FOUND and told[-1] == place.FOUND
    found = tracker.place()
    assert found.rect == (210, 140, 1110, 840) and found.crop == (26, 23, 926, 723) and found.output is ONE
    assert tracker._screen is None  # (found: nothing of the screen kept)
    # every frame of the screen checked, a millisecond or so
    for _ in range(5):
        tracker.screen_frame(first)
    assert tracker.state() == place.FOUND and tracker.checks["count"] == 5 and tracker.checks["failed"] == 0
    print("made-up check:", tracker.facts()["checks"])
    assert tracker.checks["ms"] / tracker.checks["count"] < 25
    # moved: lost at once, found at its new place by the next match
    moved = screen_with(window, (360, 220))
    tracker.screen_frame(moved)
    assert tracker.state() == place.LOST and tracker.place() is None and told[-1] == place.LOST
    tracker.step()
    assert tracker.state() == place.FOUND and tracker.place().rect == (360, 220, 1260, 920)
    states = [state for _t, state in tracker.transitions]
    assert states == [place.SEARCHING, place.FOUND, place.LOST, place.FOUND]


def test_a_window_covered_is_lost_until_it_is_uncovered():
    clock = Clock()
    window = pattern(*WIN, seed=3)
    frames = {"window": frame_of(output_sized(window))}
    tracker = tracker_of(frames, clock=clock)
    shown = screen_with(window, (210, 140))
    tracker.screen_frame(shown)
    tracker.step()
    covered = shown.copy()
    covered[300:700, 300:900] = pattern(600, 400, seed=11)  # (another window over half of it)
    tracker.screen_frame(covered)
    assert tracker.state() == place.LOST
    got = tracker.step()
    assert not got.found and got.why == "unlike" and tracker.state() == place.NOT_FOUND
    tracker.screen_frame(covered)
    assert tracker.step() is None  # (MATCH_GAP_S after the miss at least)
    clock.t += place.MATCH_GAP_S + 0.01
    assert not tracker.step().found and tracker._misses == 2
    tracker.screen_frame(shown)  # (uncovered)
    clock.t += 2 * place.MATCH_GAP_S + 0.01
    assert tracker.step().found and tracker.place().rect == (210, 140, 1110, 840)
    # nothing new: no match made again on the same frames
    tracker.screen_frame(covered)
    tracker.step()
    clock.t += place.MATCH_GAP_MAX_S
    assert tracker.step() is None and tracker.state() == place.NOT_FOUND
    # a copy of the screen kept SCREEN_KEPT_S at most
    clock.t += place.SCREEN_KEPT_S + 1
    tracker._window_n += 1
    assert tracker.step() is None and tracker._screen is None


def test_a_window_of_another_size_loses_the_place_before_it_is_handed_on():
    clock = Clock()
    window = pattern(*WIN, seed=3)
    frames = {"window": frame_of(output_sized(window))}
    tracker = tracker_of(frames, clock=clock)
    tracker.screen_frame(screen_with(window, (210, 140)))
    tracker.step()
    smaller = window[:600, :800]
    frames["window"] = frame_of(output_sized(smaller), 2)
    tracker.window_frame(frames["window"].bgra)
    assert tracker.state() == place.LOST and tracker.why() == "the window's size or shape changed"
    tracker.screen_frame(screen_with(smaller, (210, 140)))
    tracker.step()
    assert tracker.place().rect == (210, 140, 1010, 740) and tracker.place().crop == (26, 23, 826, 623)


def test_the_check_passes_on_a_screen_a_frame_behind_the_window_and_fails_on_a_stale_page():
    clock = Clock()
    window = pattern(*WIN, seed=3)
    frames = {"window": frame_of(output_sized(window))}
    tracker = tracker_of(frames, clock=clock)
    old = screen_with(window, (210, 140))
    tracker.screen_frame(old)
    tracker.step()
    turned = pattern(*WIN, seed=21)  # (the page turned: the window's frame comes first)
    frames["window"] = frame_of(output_sized(turned), 2)
    clock.t += 0.02
    tracker.window_frame(frames["window"].bgra)
    tracker.screen_frame(old)  # (the screen still shows the page before: one of the window's last frames)
    assert tracker.state() == place.FOUND
    tracker.screen_frame(screen_with(turned, (210, 140)))
    assert tracker.state() == place.FOUND and tracker.checks["failed"] == 0
    clock.t += place.HISTORY_S + 0.5  # (the page before is long gone: a screen that shows it is not the window)
    tracker.window_frame(frames["window"].bgra)
    tracker.screen_frame(old)
    assert tracker.state() == place.LOST


def test_a_window_on_another_screen_or_a_blank_one_is_not_found():
    window = pattern(*WIN, seed=3)
    tracker = tracker_of({"window": frame_of(output_sized(window))})
    tracker.screen_frame(screen_with(None, (0, 0)))
    got = tracker.step()
    assert not got.found and tracker.state() == place.NOT_FOUND and tracker.why() == "unlike"
    blank = np.full((700, 900, 4), 255, np.uint8)
    tracker = tracker_of({"window": frame_of(blank)}, alpha=False)
    tracker.screen_frame(screen_with(blank, (100, 100)))
    assert tracker.step().why == "no edges"
    assert tracker.wait_known(0.0) == place.NOT_FOUND


def test_the_tracker_at_scale_2_places_the_window_in_logical_units_and_checks_it():
    window = pattern(*WIN, seed=3)
    pixels = np.repeat(np.repeat(screen_with(window, (210, 140)), 2, 0), 2, 1)
    tracker = tracker_of({"window": frame_of(window)}, output=SCALED, alpha=False)
    tracker.screen_frame(pixels)
    assert tracker.step().found
    found = tracker.place()
    assert found.rect == (210, 140, 1110, 840) and found.factor == 2.0 and found.match.ratio == 2.0
    tracker.screen_frame(pixels)
    assert tracker.state() == place.FOUND and tracker.checks["failed"] == 0
    moved = np.repeat(np.repeat(screen_with(window, (300, 140)), 2, 0), 2, 1)
    tracker.screen_frame(moved)
    assert tracker.state() == place.LOST


def test_the_check_leaves_taslation_s_lettering_out():
    clock = Clock()
    window = pattern(*WIN, seed=3)
    covers = place.Covers(clock=clock)
    frames = {"window": frame_of(output_sized(window))}
    tracker = tracker_of(frames, covers=covers, clock=clock)
    shown = screen_with(window, (210, 140))
    tracker.screen_frame(shown)
    tracker.step()
    lettering = np.zeros((700, 900), np.uint8)
    lettering[100:600, 100:800] = 255  # (most of the window lettered over)
    covers.put("lettering", (210, 140), lettering)
    lettered = shown.copy()
    lettered[240:740, 310:1010, :3] = 255
    tracker.screen_frame(lettered)
    assert tracker.state() == place.FOUND


def test_lettering_over_most_of_the_window_still_leaves_the_check_its_points():
    """The check's points are chosen at the check among those TASlation's own pictures leave free then: with 90 % of
    the window lettered over, the window is still found there (not lost and found in turn, the lettering blinking) -
    with no window frame after the lettering showed, as a still page sends none (ci/linux-58: the points had been
    chosen at the window's last frame, before the lettering, and 96 of them were left where 120 are asked)."""
    clock = Clock()
    window = pattern(*WIN, seed=3)
    covers = place.Covers(clock=clock)
    frames = {"window": frame_of(output_sized(window))}
    tracker = tracker_of(frames, covers=covers, clock=clock)
    shown = screen_with(window, (210, 140))
    tracker.screen_frame(shown)
    tracker.step()
    lettering = np.full((700, 900), 255, np.uint8)
    lettering[:, 810:] = 0  # (all but a tenth of the window)
    covers.put("lettering", (210, 140), lettering)
    lettered = shown.copy()
    lettered[140:840, 210:1020, :3] = 250
    tracker.screen_frame(lettered)  # (no window frame since the match: a still page)
    assert tracker.state() == place.FOUND and tracker.checks["failed"] == 0 and tracker.checks["unjudged"] == 0
    assert tracker.checks["fewest"] >= place.CHECK_MIN
    clock.t += place.COVER_KEEP_S + 0.01  # (the covers settled)
    for _ in range(3):
        tracker.screen_frame(lettered)
    assert tracker.state() == place.FOUND and tracker.checks["failed"] == 0 and tracker.checks["waited"] == 0
    moved = screen_with(window, (260, 140))
    moved[140:840, 210:1020, :3] = 250
    tracker.screen_frame(moved)  # (moved under the lettering: the free tenth shows it)
    assert tracker.state() == place.LOST


def test_lettering_over_the_window_never_fails_the_check_nor_a_match_in_any_order():
    """Whatever the order in which the lettering's surface and the screen's frames come: told before it shows (a
    frame that does not show it yet passes), replaced by another picture (a frame that still shows the old one
    passes: kept COVER_KEEP_S), hidden (a frame that still shows it passes), and a match made with the lettering over
    71 % of the window found it (ci/linux-58: "unlike", the window's place left out as less than half of it could be
    compared)."""
    clock = Clock()
    window = pattern(600, 450, seed=3)
    covers = place.Covers(clock=clock)
    frames = {"window": frame_of(output_sized(window, (20, 540)))}
    tracker = tracker_of(frames, covers=covers, clock=clock)
    bare = screen_with(window, (20, 540))
    tracker.screen_frame(bare)
    assert tracker.step().found
    heavy = np.zeros((450, 600), np.uint8)
    heavy[36:414, 48:552] = 255  # (shares 0.08 to 0.92 of each side)
    other = np.zeros((450, 600), np.uint8)
    other[10:200, 300:590] = 255  # (the next page's lettering: elsewhere)

    def shows(alpha: np.ndarray, colour=(255, 0, 255)) -> np.ndarray:
        out = bare.copy()
        part = out[540:990, 20:620]
        part[alpha > 0, :3] = colour
        return out

    covers.put("lettering", (20, 540), heavy)
    tracker.screen_frame(bare)  # (told, not shown yet)
    tracker.screen_frame(shows(heavy))
    clock.t += 1.0
    tracker.screen_frame(shows(heavy))
    covers.put("lettering", (20, 540), other)  # (replaced: the screen still shows the old one a frame)
    tracker.screen_frame(shows(heavy))
    tracker.screen_frame(shows(other))
    clock.t += 1.0
    covers.drop("lettering")
    tracker.screen_frame(shows(other))  # (hidden: the screen still shows it a frame)
    tracker.screen_frame(bare)
    assert tracker.state() == place.FOUND, tracker.facts()
    assert tracker.checks["failed"] == 0 and tracker.checks["waited"] == 0 and tracker.checks["unjudged"] == 0
    # a match with the heavy lettering over the window: found where it is, never unlike
    clock.t += 1.0
    covers.put("lettering", (20, 540), heavy)
    fresh = tracker_of(frames, covers=covers, clock=clock)
    fresh.screen_frame(shows(heavy))
    got = fresh.step()
    assert got.found and got.at == (20, 540), got.facts()
    print("made-up match under 71 % lettering:", got.facts())
    # its twin wholly under a picture of TASlation's own is no place seen ("not alone" needs one seen)
    twin_screen = shows(heavy)
    twin_screen[60:510, 660:1260] = window
    covers.put("pane", (660, 60), np.full((450, 600), 255, np.uint8))
    hidden_twin = tracker_of(frames, covers=covers, clock=clock)
    hidden_twin.screen_frame(twin_screen)
    assert hidden_twin.step().found


def test_a_check_that_fails_while_the_covers_change_waits_and_is_made_again_once_they_settle():
    """A check that fails within COVER_KEEP_S of a change of the covers is a wait, not a loss (a frame made in the
    change - the surface drawn where it was or as it was a moment -): the frame kept in memory, checked again once
    the covers have settled unless a newer one is checked first. Where it still fails then - the window did move -
    the place is lost, the frame matched, the window found at its new place."""
    clock = Clock()
    window = pattern(600, 450, seed=3)
    covers = place.Covers(clock=clock)
    frames = {"window": frame_of(output_sized(window, (20, 540)))}
    tracker = tracker_of(frames, covers=covers, clock=clock)
    bare = screen_with(window, (20, 540))
    tracker.screen_frame(bare)
    tracker.step()
    alpha = np.zeros((450, 600), np.uint8)
    alpha[100:200, 100:300] = 255
    covers.put("lettering", (20, 540), alpha)
    odd = bare.copy()
    odd[540 + 300:540 + 400, 20 + 100:20 + 300, :3] = (255, 0, 255)  # (the picture drawn off its place a frame)
    tracker.screen_frame(odd)
    assert tracker.state() == place.FOUND and tracker.checks["waited"] == 1 and tracker._pending is not None
    tracker.screen_frame(bare)  # (the next frame passes: the one kept goes)
    assert tracker._pending is None and tracker.state() == place.FOUND
    tracker.screen_frame(odd)
    assert tracker.step() is None and tracker.state() == place.FOUND  # (still settling: kept)
    clock.t += place.COVER_KEEP_S + 0.01
    tracker.step()  # (settled, no newer frame: it is how the screen looks, and fails)
    assert tracker.state() in (place.LOST, place.NOT_FOUND) and tracker._pending is None
    assert tracker.checks["failed"] == 1
    # moved while a cover changed: lost once the covers have settled, found at its new place
    clock.t += place.MATCH_GAP_S + 0.01
    tracker.screen_frame(bare)
    tracker.step()
    assert tracker.state() == place.FOUND
    covers.move("lettering", (40, 540))
    moved = screen_with(window, (320, 400))
    tracker.screen_frame(moved)
    assert tracker.state() == place.FOUND and tracker.checks["waited"] == 3
    clock.t += place.COVER_KEEP_S + 0.01
    tracker.step()
    assert tracker.state() == place.FOUND and tracker.place().rect == (320, 400, 920, 850), tracker.facts()


def test_a_change_of_the_covers_makes_a_match_due_again_with_no_new_frame():
    """A match that missed while TASlation's own lettering lay over the window is made again once the covers change
    - a picture hidden and kept no longer, with no new frame of the screen or the window (a still desktop sends none):
    ci/linux-58's place stayed "not found" two seconds after the lettering had gone."""
    clock = Clock()
    window = pattern(600, 450, seed=3)
    covers = place.Covers(clock=clock)
    frames = {"window": frame_of(output_sized(window, (20, 540)))}
    tracker = tracker_of(frames, covers=covers, clock=clock)
    whole = np.full((450, 600), 255, np.uint8)
    covers.put("lettering", (20, 540), whole)  # (all of the window: too few pixels)
    lettered = screen_with(window, (20, 540))
    lettered[540:990, 20:620, :3] = 250
    bare = screen_with(window, (20, 540))
    tracker.screen_frame(lettered)
    assert not tracker.step().found and tracker.state() == place.NOT_FOUND
    covers.drop("lettering")
    tracker.screen_frame(bare)  # (hidden: the screen's frame without it, the cover kept a moment)
    clock.t += place.MATCH_GAP_S + 0.01
    tracker.step()
    clock.t += place.COVER_KEEP_S + place.MATCH_GAP_MAX_S
    assert tracker.covers.version() > 0
    got = tracker.step()  # (no new frame: the covers' change alone)
    assert got is not None and got.found and tracker.state() == place.FOUND, tracker.matches
    assert all("t" in m for m in tracker.matches)


# ------------------------------------------------------------------ the portal's streams by their kind
def _screencast(tmp_path, bus, screen_only=False) -> portal.ScreenCast:
    from taslation.capture.wayland import dbus

    return portal.ScreenCast(tmp_path, bus=lambda: dbus.Bus(connect=bus.connect), screen=screen_only)


def _stream(node: int, kind: int | None, size=(1280, 1024), position=None) -> tuple:
    props = {"size": ("(ii)", size)}
    if kind is not None:
        props["source_type"] = ("u", kind)
    if position is not None:
        props["position"] = ("(ii)", position)
    return node, props


@pytest.fixture
def portal_bus(monkeypatch):
    found = FakeBus()
    monkeypatch.setattr(portal.ScreenCast, "_open_remote", lambda self: -1)  # (no descriptor passing here)
    yield found
    found.close()


def test_one_dialog_asks_for_the_window_and_its_screen_and_the_streams_are_sorted_by_kind(tmp_path, portal_bus):
    portal_bus.responses["Start"] = (0, {"streams": ("a(ua{sv})", [
        _stream(51, portal.SOURCE_MONITOR, position=(0, 0)), _stream(42, portal.SOURCE_WINDOW, (900, 700)),
        _stream(43, portal.SOURCE_WINDOW)]), "restore_token": ("s", "both-1")})
    share = _screencast(tmp_path, portal_bus)
    got = share.start()
    options = {member: body for _i, member, body in portal_bus.calls}["SelectSources"][1]
    assert options["types"] == ("u", portal.SOURCE_WINDOW | portal.SOURCE_MONITOR)
    assert options["multiple"] == ("b", True) and share.both
    assert (got.node, got.size, got.windows, got.screens) == (42, (900, 700), 2, True)
    assert got.screen == portal.Screen(51, (1280, 1024), (0, 0))
    assert portal.load_token(tmp_path) == "both-1"
    share.close()


def test_a_window_alone_is_stage_1_s_share_and_a_screen_alone_is_none(tmp_path, portal_bus):
    share = _screencast(tmp_path, portal_bus)
    got = share.start()  # (the default answer: one window stream)
    assert got.node == 42 and got.screen is None and got.screens
    share.close()
    portal_bus.responses["Start"] = (0, {"streams": ("a(ua{sv})", [_stream(51, portal.SOURCE_MONITOR)])})
    with pytest.raises(portal.Refused) as e:
        _screencast(tmp_path, portal_bus).start()
    assert e.value.why == portal.SCREEN_ONLY and portal.load_token(tmp_path) == ""
    # a portal before version 3 tells no kind: the window alone is asked, as stage 1 did
    old = FakeBus(version=2)
    try:
        old.responses["Start"] = (0, {"streams": ("a(ua{sv})", [_stream(42, None)])})
        got = _screencast(tmp_path, old).start()
        options = {member: body for _i, member, body in old.calls}["SelectSources"][1]
        assert options["types"] == ("u", portal.SOURCE_WINDOW) and options["multiple"] == ("b", False)
        assert got.node == 42 and got.screen is None
    finally:
        old.close()
    # a portal of windows alone: no screen asked
    windows = FakeBus(source_types=portal.SOURCE_WINDOW)
    try:
        got = _screencast(tmp_path, windows).start()
        options = {member: body for _i, member, body in windows.calls}["SelectSources"][1]
        assert options["types"] == ("u", portal.SOURCE_WINDOW) and not got.screens
    finally:
        windows.close()


def test_the_screen_s_own_session_asks_for_a_screen_and_keeps_a_token_of_its_own(tmp_path, portal_bus):
    portal.save_token(tmp_path, "window-1")
    portal.save_token(tmp_path, "screen-1", portal.SCREEN_TOKEN_FILE)
    streams = [_stream(51, portal.SOURCE_MONITOR, position=(0, 0))]
    portal_bus.responses["Start"] = (0, {"streams": ("a(ua{sv})", streams), "restore_token": ("s", "screen-2")})
    share = _screencast(tmp_path, portal_bus, screen_only=True)
    got = share.start()
    options = {member: body for _i, member, body in portal_bus.calls}["SelectSources"][1]
    assert options["types"] == ("u", portal.SOURCE_MONITOR) and options["restore_token"] == ("s", "screen-1")
    assert got.node == 51 and got.position == (0, 0)
    assert portal.load_token(tmp_path, portal.SCREEN_TOKEN_FILE) == "screen-2"
    assert portal.load_token(tmp_path) == "window-1"  # (the window's own token untouched)
    share.close()
    # a refusal drops its own token alone; forgetting drops both
    portal_bus.responses["Start"] = (portal.RESPONSE_CANCELLED, {})
    with pytest.raises(portal.Refused):
        _screencast(tmp_path, portal_bus, screen_only=True).start()
    assert portal.load_token(tmp_path, portal.SCREEN_TOKEN_FILE) == "" and portal.load_token(tmp_path) == "window-1"
    portal.save_token(tmp_path, "screen-3", portal.SCREEN_TOKEN_FILE)
    assert portal.forget_token(tmp_path)
    assert portal.load_token(tmp_path) == "" and portal.load_token(tmp_path, portal.SCREEN_TOKEN_FILE) == ""
    without = FakeBus(source_types=portal.SOURCE_WINDOW)
    try:
        with pytest.raises(portal.Refused) as e:
            _screencast(tmp_path, without, screen_only=True).start()
        assert e.value.why == portal.NO_SCREEN_SOURCE
    finally:
        without.close()


def test_the_streams_without_a_kind_are_a_window_s_only_where_a_window_alone_was_asked():
    streams = [(1, {}), (2, {"source_type": 2}), (3, {"source_type": 1}), (4, {"source_type": 4})]
    assert portal.sort_streams(streams, told=False) == ([(1, {}), (2, {"source_type": 2})], [(3, {"source_type": 1})])
    assert portal.sort_streams(streams, told=True) == ([(2, {"source_type": 2})], [(3, {"source_type": 1})])


# ------------------------------------------------------------------ the screen's stream and its own session
class Pipeline:
    """`gst.Pipeline` as a stand-in: the screen's frames queued in *frames* by node."""

    frames: dict[int, list[np.ndarray]] = {}
    made: list["Pipeline"] = []

    def __init__(self, node: int, fd: int = -1, alpha: bool = False) -> None:
        self.node, self.fd, self.alpha, self.closed = node, fd, alpha, False
        Pipeline.made.append(self)

    def pull(self, timeout: float, take) -> bool:
        queue = Pipeline.frames.get(self.node) or []
        if not queue:
            time.sleep(min(timeout, 0.01))
            return False
        take(queue.pop(0))
        return True

    def ended(self) -> str:
        return ""

    def source_format(self) -> str:
        return "BGRx"

    def close(self) -> None:
        self.closed = True


class ScreenSource:
    """The screen's own session as a stand-in (`portal.ScreenCast(screen=True)`)."""

    made: list["ScreenSource"] = []
    refuse = ""

    def __init__(self) -> None:
        self.ended = False
        self.started = 0
        ScreenSource.made.append(self)

    def start(self, stop=None):
        self.started += 1
        if ScreenSource.refuse:
            raise portal.Refused(ScreenSource.refuse)
        return portal.Shared(77, -1, (1280, 1024), (0, 0))

    def closed(self) -> bool:
        return self.ended

    def close(self) -> None:
        self.ended = True


@pytest.fixture
def screens(monkeypatch, tmp_path):
    monkeypatch.setattr(screen.gst, "Pipeline", Pipeline)
    monkeypatch.setattr(screen, "SOURCE", ScreenSource)
    monkeypatch.setattr(screen, "_state_dir", lambda: tmp_path)
    monkeypatch.setattr(desktop, "outputs", lambda: [ONE])
    monkeypatch.setattr(screen, "_offered", False)  # (put back after the test: `begin` sets it, `end` leaves it)
    Pipeline.frames, Pipeline.made, ScreenSource.made, ScreenSource.refuse = {}, [], [], ""
    yield tmp_path
    screen.end()


def test_the_screen_of_the_window_s_dialog_is_read_and_its_frames_reach_the_tracker(screens, monkeypatch):
    window = pattern(*WIN, seed=3)
    shown = screen_with(window, (210, 140))
    held = {"frame": frame_of(output_sized(window))}
    monkeypatch.setattr(stream, "peek", lambda hwnd: held["frame"])
    monkeypatch.setattr(stream, "source_format", lambda: "BGRA")
    Pipeline.frames[51] = [shown]
    told = []
    screen.add_listener(lambda: told.append(True))
    try:
        screen.begin(portal.Shared(42, -1, screen=portal.Screen(51, (W, H), (0, 0)), screens=True), object())
        assert wait(lambda: screen.tracker() is not None and screen.tracker().state() == place.FOUND)
        assert screen.state()[0] == screen.SHARING and screen.offered() and told
        assert screen.tracker().place().rect == (210, 140, 1110, 840) and screen.position() == (0, 0)
        assert [p.node for p in Pipeline.made] == [51] and not Pipeline.made[0].alpha
        facts = screen.facts()
        assert facts["frames"] == 1 and facts["tracker"]["state"] == place.FOUND
        assert "bgra" not in str(facts)  # (numbers alone)
        # a window frame of another drawn box, handed on from the window stream's thread: lost at once
        screen.window_frame(output_sized(window, (40, 30)))
        assert screen.tracker().state() == place.LOST
    finally:
        screen.remove_listener(told.append)
        screen.end()
    assert screen.tracker() is None and Pipeline.made[0].closed and screen.state()[0] == screen.IDLE


def test_the_screen_is_asked_apart_only_by_the_person_and_restored_with_its_own_token(screens, monkeypatch):
    monkeypatch.setattr(stream, "peek", lambda hwnd: None)
    window_only = portal.Shared(42, -1, screens=True)
    screen.begin(window_only, object())
    time.sleep(0.05)
    assert ScreenSource.made == [] and screen.tracker() is None  # (nothing opens by itself)
    assert screen.ask()
    assert wait(lambda: screen.state()[0] == screen.SHARING)
    assert ScreenSource.made[0].started == 1 and [p.node for p in Pipeline.made] == [77]
    assert not screen.ask()  # (asked and read already)
    screen.end()
    assert ScreenSource.made[0].ended
    # declined: said, and asked again only by the person
    ScreenSource.refuse = portal.DECLINED
    screen.begin(window_only, object())
    assert screen.ask() and wait(lambda: screen.state()[0] == screen.DECLINED)
    ScreenSource.refuse = ""
    # with its token kept, the window's next share restores it without being asked
    portal.save_token(screens, "screen-1", portal.SCREEN_TOKEN_FILE)
    made = len(ScreenSource.made)
    screen.begin(window_only, object())
    assert wait(lambda: len(ScreenSource.made) == made + 1 and screen.state()[0] == screen.SHARING)
    # a portal that cannot share a screen: never asked
    screen.begin(portal.Shared(42, -1, screens=False), object())
    assert not screen.ask() and len(ScreenSource.made) == made + 1


def test_a_screen_whose_stream_sends_no_frame_is_given_up_and_the_line_says_so(screens, monkeypatch):
    """A compositor that sends the screen's stream no frame (ci/linux-56's KWin legs: none within 12 s, two pipelines
    made anew): SILENT_S after its reading began the screen is given up - its reading ended, its pipelines closed, a
    session of its own closed -, the capture waits for it no more, and the line for a viewer not filling the screen
    says that the screen's picture does not come and that a viewer filling it is read: stage 1's rule, which held
    all along. The person's act asks for the screen again."""
    monkeypatch.setattr(screen, "SILENT_S", 0.5)
    monkeypatch.setattr(screen, "RENEW_S", 0.05)
    monkeypatch.setattr(screen, "RENEW_EVERY_S", 0.15)
    held = {"frame": frame_of(output_sized(pattern(*WIN, seed=3)))}
    monkeypatch.setattr(stream, "peek", lambda hwnd: held["frame"])
    monkeypatch.setattr(stream, "latest", lambda hwnd, timeout=0.0: held["frame"])
    monkeypatch.setattr(stream, "source_format", lambda: "BGRA")
    monkeypatch.setattr(stream, "sharing", lambda: (stream.SHARING, ""))
    monkeypatch.setattr(stream, "shared", lambda: portal.Shared(42))
    monkeypatch.setattr(desktop, "_logical", None)
    monkeypatch.setattr(desktop, "_view", None)
    monkeypatch.setattr(desktop, "SHARE_WAIT_S", 0.05)
    screen.begin(portal.Shared(42, -1, screens=True), object())
    assert screen.ask() and wait(lambda: screen.state()[0] == screen.SHARING)
    assert screen.coming() and not screen.silent() and screen.tracker() is None
    assert _why() == "viewer.wayland_screen_unseen"  # (none yet within the capture's wait)
    assert desktop.viewer_state(desktop.SHARED_WINDOW) == "minimised"  # (the lettering hidden meanwhile)
    assert wait(screen.silent, 3.0)
    facts = screen.facts()
    assert facts["error"] == screen.NO_FRAMES and facts["frames"] == 0 and not facts["live"] and facts["silent"]
    assert facts["renewals"] >= 1 and all(p.closed for p in Pipeline.made) and len(Pipeline.made) >= 2
    assert not screen.coming() and screen.tracker() is None
    assert ScreenSource.made[-1].ended and screen.state()[0] == screen.IDLE  # (nothing shared that is not read)
    monkeypatch.setattr(desktop, "SHARE_WAIT_S", 2.0)
    started = time.monotonic()
    assert _why() == "viewer.wayland_screen_unseen" and time.monotonic() - started < 0.5  # (no wait any more)
    made = len(Pipeline.made)
    time.sleep(0.3)
    assert len(Pipeline.made) == made  # (no endless looking)
    # a viewer filling the screen: read as stage 1 reads it
    held["frame"] = frame_of(pattern(W, H, seed=4), 2)
    assert desktop.placement(held["frame"]) == desktop.Placement(ONE.box, ONE, None, False)
    assert desktop.capture_window(desktop.SHARED_WINDOW).size == (W, H)
    # the person's act (the viewer chosen again) asks for the screen again
    asked = len(ScreenSource.made)
    assert screen.ask() and wait(lambda: len(ScreenSource.made) == asked + 1)
    assert wait(lambda: screen.state()[0] == screen.SHARING) and not screen.silent()


def test_stream_asks_for_the_screen_only_while_a_window_is_shared(monkeypatch):
    asked = []
    monkeypatch.setattr(screen, "ask", lambda: asked.append(True) or True)
    monkeypatch.setattr(stream, "sharing", lambda: (stream.IDLE, ""))
    assert not stream.share_screen() and asked == []
    monkeypatch.setattr(stream, "sharing", lambda: (stream.SHARING, ""))
    assert stream.share_screen() and asked == [True]


def test_choosing_the_viewer_again_asks_for_the_screen_where_it_is_shared_and_not_on_show(monkeypatch):
    from taslation import capture

    calls = []
    monkeypatch.setattr(capture._wayland, "ON_WAYLAND", True)
    monkeypatch.setattr(stream, "share_again", lambda: calls.append("again"))
    monkeypatch.setattr(stream, "share_screen", lambda: calls.append("screen") or True)
    shown = {"state": ""}
    monkeypatch.setattr(desktop, "viewer_state", lambda hwnd: shown["state"])
    for state, on_show, expected in ((stream.STOPPED, "", ["again"]), (stream.ASKING, "minimised", []),
                                     (stream.SHARING, "", []), (stream.SHARING, "minimised", ["screen"])):
        calls.clear()
        shown["state"] = on_show
        monkeypatch.setattr(stream, "sharing", lambda state=state: (state, ""))
        capture.share_again()
        assert calls == expected, (state, on_show)


# ------------------------------------------------------------------ the desktop's and the layer's answers
class Share:
    """The stream's state as a stand-in (as tests/test_wayland_desktop.py's), the tracker given by the test."""

    def __init__(self, monkeypatch, frame, fmt="BGRA", outputs=(ONE,)):
        self.state, self.frame, self.fmt, self.outputs = stream.SHARING, frame, fmt, list(outputs)
        self.tracker = None
        self.offered, self.screen_state = False, (screen.IDLE, "")
        self.coming = self.silent = False
        monkeypatch.setattr(stream, "sharing", lambda: (self.state, ""))
        monkeypatch.setattr(stream, "peek", lambda hwnd: self.frame if hwnd == desktop.SHARED_WINDOW else None)
        monkeypatch.setattr(stream, "latest", lambda hwnd, timeout=0.0: self.frame)
        monkeypatch.setattr(stream, "source_format", lambda: self.fmt)
        monkeypatch.setattr(stream, "shared", lambda: portal.Shared(42))
        monkeypatch.setattr(desktop, "outputs", lambda: self.outputs)
        monkeypatch.setattr(desktop, "_logical", None)
        monkeypatch.setattr(desktop, "_view", None)
        monkeypatch.setattr(desktop, "SHARE_WAIT_S", 0.05)
        monkeypatch.setattr(screen, "tracker", lambda: self.tracker)
        monkeypatch.setattr(screen, "coming", lambda: self.coming)
        monkeypatch.setattr(screen, "silent", lambda: self.silent)
        monkeypatch.setattr(screen, "offered", lambda: self.offered)
        monkeypatch.setattr(screen, "state", lambda: self.screen_state)
        monkeypatch.setattr(screen, "position", lambda: (0, 0))


def _why(hwnd=desktop.SHARED_WINDOW) -> str:
    with pytest.raises(CaptureError) as caught:
        desktop.capture_window(hwnd)
    return caught.value.message.code


def test_a_window_found_on_the_screen_is_read_where_it_is_and_lettered_there(monkeypatch):
    from taslation.capture import wgc

    window = pattern(*WIN, seed=3)
    share = Share(monkeypatch, frame_of(output_sized(window), 3))
    share.tracker = tracker_of({"window": share.frame})
    share.tracker.screen_frame(screen_with(window, (210, 140)))
    share.tracker.step()
    where = desktop.placement(share.frame)
    assert where == desktop.Placement((210, 140, 1110, 840), ONE, (26, 23, 926, 723), True)
    image = desktop.capture_window(desktop.SHARED_WINDOW)
    assert image.size == WIN and np.array_equal(np.asarray(image)[..., :3], window[..., 2::-1])
    assert desktop.captured_frame(desktop.SHARED_WINDOW).seq == 3
    assert desktop.frame_image(desktop.SHARED_WINDOW, share.frame).size == WIN
    assert desktop.viewer_state(desktop.SHARED_WINDOW) == "" and desktop.window_shown(desktop.SHARED_WINDOW)
    assert desktop.window_rect(desktop.SHARED_WINDOW) == (210, 140, 1110, 840)
    assert desktop.client_rect_on_screen(desktop.SHARED_WINDOW) == (210, 140, 900, 700)
    assert desktop.monitor_rect(desktop.SHARED_WINDOW) == ONE.box and not desktop.is_fullscreen(desktop.SHARED_WINDOW)
    assert [w.rect for w in desktop.list_windows()] == [(210, 140, 1110, 840)]
    see = layer.SeeThrough()
    client, bounds = see._viewer_boxes(desktop.SHARED_WINDOW)
    assert client == (210, 140, 900, 700) and bounds == (210, 140, 1110, 840)
    frame = see._peek(desktop.SHARED_WINDOW)
    assert frame.size == WIN and frame.seq == 3 and wgc.crop_box(frame.size, bounds, client) == (0, 0, 900, 700)
    # moved: not placed until it is found again - no capture, the lettering hidden, the line says what to do
    share.tracker.screen_frame(screen_with(window, (360, 220)))
    assert desktop.placement(share.frame) is None and desktop.viewer_state(desktop.SHARED_WINDOW) == "minimised"
    assert _why() == "viewer.wayland_not_found"
    share.tracker.step()
    assert desktop.window_rect(desktop.SHARED_WINDOW) == (360, 220, 1260, 920)
    assert desktop.capture_window(desktop.SHARED_WINDOW).size == WIN


def test_full_screen_holds_without_a_screen_and_beside_it_but_not_covered_on_it(monkeypatch):
    whole = pattern(W, H, seed=4)
    share = Share(monkeypatch, frame_of(whole, 5), fmt="BGRx", outputs=(ONE, TWO))
    assert desktop.placement(share.frame) == desktop.Placement(ONE.box, ONE, None, False)  # (stage 1)
    share.tracker = tracker_of({"window": share.frame}, alpha=False)
    share.tracker.screen_frame(whole)
    share.tracker.step()
    assert desktop.placement(share.frame).found and desktop.is_fullscreen(desktop.SHARED_WINDOW)
    covered = whole.copy()
    covered[200:800, 200:1000] = pattern(800, 600, seed=12)
    share.tracker.screen_frame(covered)
    share.tracker.step()
    assert share.tracker.state() == place.NOT_FOUND
    assert desktop.placement(share.frame) is None and _why() == "viewer.wayland_not_found"  # (covered on it)
    share.tracker.output = TWO  # (the screen shared is the other one: full screen here is stage 1's)
    assert desktop.placement(share.frame) == desktop.Placement(ONE.box, ONE, None, False)
    # a blank page full screen: the match cannot tell (no edges), and stage 1's rule places it
    blank = np.full((H, W, 4), 255, np.uint8)
    share.frame = frame_of(blank, 6)
    share.tracker = tracker_of({"window": share.frame}, alpha=False)
    share.tracker.screen_frame(blank)
    assert share.tracker.step().why == "no edges" and share.tracker.state() == place.NOT_FOUND
    assert desktop.placement(share.frame) == desktop.Placement(ONE.box, ONE, None, False)


def test_the_lines_for_a_window_not_placed_say_what_to_do(monkeypatch):
    share = Share(monkeypatch, frame_of(output_sized(pattern(*WIN)), 2))
    assert _why() == "viewer.wayland_full_screen"  # (stage 1: no screen can be shared)
    share.offered = True
    assert _why() == "viewer.wayland_fill_or_share"
    share.coming = True  # (a screen shared, its first frame not come within the capture's wait)
    assert _why() == "viewer.wayland_screen_unseen"
    share.coming, share.silent = False, True  # (given up: no frame SILENT_S after its reading began)
    assert _why() == "viewer.wayland_screen_unseen"
    share.screen_state = (screen.ASKING, "")
    assert _why() == "viewer.wayland_asking_screen"
    share.tracker = tracker_of({"window": share.frame})
    assert _why() == "viewer.wayland_not_found"
    share.state = stream.REFUSED
    monkeypatch.setattr(stream, "sharing", lambda: (stream.REFUSED, portal.SCREEN_ONLY))
    assert _why() == "viewer.wayland_screen_only"
    monkeypatch.setattr(stream, "sharing", lambda: (stream.ASKING, ""))
    monkeypatch.setattr(stream, "asking_both", lambda: True)
    assert desktop.state_message().code == "viewer.wayland_asking_both"


def test_the_layer_s_pictures_are_told_to_the_covers_as_they_show_move_and_hide(monkeypatch):
    covers = place.Covers()
    monkeypatch.setattr(layer, "COVERS", covers)
    see = layer.SeeThrough()

    class Overlay:
        shown = False

        def place(self, output, factor):
            pass

        def take(self, boxes):
            return True

        def show(self, picture, at):
            self.shown = True
            return True

        def move(self, at):
            return True

        def hide(self):
            self.shown = False

    monkeypatch.setattr(desktop, "placement", lambda frame: None)
    monkeypatch.setattr(stream, "peek", lambda hwnd: None)
    see._overlays = {"lettering": Overlay(), "left": Overlay(), "right": Overlay()}
    see._edit_input = ()
    picture = np.zeros((50, 80, 4), np.uint8)
    picture[10:20, 10:40, 3] = 255
    assert see._put(0, picture, (300, 200), (80, 50), True, False)
    assert covers.hit(ONE, 1.0, np.array([320]), np.array([215])).tolist() == [True]
    see._put(0, picture, (500, 200), (80, 50), False, True)
    assert covers.hit(ONE, 1.0, np.array([520]), np.array([215])).tolist() == [True]
    see._unput()
    assert covers._covers["lettering"].until < float("inf")  # (kept a moment: the screen lags)
    monkeypatch.setattr(layer._x11layer.layerpointer, "pane_takes", lambda *a: ())
    see._pane_put("left", 0, np.full((100, 40, 4), 255, np.uint8), (10, 10), (40, 100), True, True)
    assert covers.hit(ONE, 1.0, np.array([20]), np.array([50])).tolist() == [True]
    see._pane_unput("left", 0)
    assert covers._covers["left"].until < float("inf")


# ------------------------------------------------------------------ the lines in every language
def test_stage_2_s_lines_are_in_every_language():
    from taslation import messages
    from taslation.message_texts import LANGUAGES, catalog

    codes = ("viewer.wayland_asking_both", "viewer.wayland_asking_screen", "viewer.wayland_fill_or_share",
             "viewer.wayland_not_found", "viewer.wayland_screen_only", "viewer.wayland_screen_unseen")
    for code in codes:
        assert code in messages.TEMPLATES and messages.PARAMS[code] == ()
        assert "full screen" not in messages.TEMPLATES[code]
        for language in LANGUAGES:
            text = catalog(language).get(code)
            assert text and text != messages.TEMPLATES[code], (language, code)
            assert ("TASlation" in text) == ("TASlation" in messages.TEMPLATES[code]), (language, code)


def test_nothing_of_the_screen_is_kept_once_the_place_is_found():
    """The screen's picture is the person's whole desktop: a copy is held only while a match is due, and the facts a
    tracker keeps are numbers."""
    window = pattern(*WIN, seed=3)
    tracker = tracker_of({"window": frame_of(output_sized(window))})
    tracker.screen_frame(screen_with(window, (210, 140)))
    tracker.step()
    assert tracker._screen is None
    held = [value for value in vars(tracker).values() if isinstance(value, np.ndarray) and value.ndim >= 2]
    assert held == []
    facts = tracker.facts()
    assert all(isinstance(v, (int, float, str, bool, tuple, list, dict, type(None))) for v in facts["match"].values())


def test_the_tracker_s_threads_may_meet():
    """The window stream's thread and the screen stream's feed the tracker at once: no fault, a place in the end."""
    clock = Clock()
    window = pattern(*WIN, seed=3)
    frames = {"window": frame_of(output_sized(window))}
    tracker = tracker_of(frames, clock=clock)
    shown = screen_with(window, (210, 140))
    stop = threading.Event()
    faults = []

    def feed_window():
        try:
            while not stop.is_set():
                tracker.window_frame(frames["window"].bgra)
        except Exception as e:  # noqa: BLE001
            faults.append(e)

    thread = threading.Thread(target=feed_window, daemon=True)
    thread.start()
    try:
        for _ in range(3):
            tracker.screen_frame(shown)
            tracker.step()
    finally:
        stop.set()
        thread.join(5)
    assert faults == [] and tracker.state() == place.FOUND
