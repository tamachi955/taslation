"""See-through mode's side panes: where they go at the capture area's outer edges or nearer a page far from them,
300 px at the most from the widest the page has been (never over the page, nor within a gap of it; still from spreads
to a single page, moved once, only as far as they must, by a wider page than any before),
how wide they are, their pictures and the controls' hit boxes - the ask-again button's square among them -, and
the shown words, which name no key and no place of the former window; on the Tk side what they say, what a click does, the
indicators' switch kept in the settings file, the groups' rows in place of a way back to TASlation's window, and no hot
key held (`ui.seethrough`; the window never on the screen: tests/test_see_hidden.py); the patch under the pointer
left out (`seethrough.hovered`, `capture.seethrough`).
Synthetic sizes and fake windows only; the pointer is never moved (the window's reading of it is put in its place)."""

import re
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import SEE_THROUGH_CALLS, needs_windows

from taslation import config
from taslation import panes as pn
from taslation import seethrough as st
from taslation.config import Settings
from taslation.ui import seethrough as ui

FRAME = (1904, 946)  # a 1904 x 1024 window's client area under a browser's bars, as the stand-in tools have it
SPREAD = (235, 0, 1669, 946)  # a spread on it (the ground some 235 px each side)
COVER = (614, 0, 1290, 946)  # a single page
BAND = (142, 832)  # the steady band: the capture area less its top 15 % and bottom 12 %


def controls():
    return [pn.Row("translate", "Translate", square="again"), pn.Row("auto", "Auto-translate", "toggle", on=True),
            pn.Row("language", "English", "list"), pn.Row("lettering", "Show translation", "toggle", on=True),
            pn.Row("edit", "Reader mode", "toggle"),
            *(pn.Row("group_" + name.lower(), name, "list")
              for name in ("File", "Edit", "Format", "View", "Review", "Tools", "Help"))]


def words():
    return [pn.Row("", "This page: 3 of 12 lines", "text"),
            pn.Row("", "Translated 12 bubbles; the page took 4.1 s and every line was asked of the model once.",
                   "text"),
            pn.Row("", "Translator: on the GPU", "text")]


def pane(rows, size, page, dpi=96):
    left_room, right_room = pn.rooms(size, page, dpi)
    return pn.width_for(rows, "en", dpi, left_room), pn.width_for(rows, "en", dpi, right_room)


# ------------------------------------------------------------------ where they go
def boxes_for(page, columns=None, dpi=96, before=None):
    rooms = pn.rooms(FRAME, page, dpi, columns)
    left_w = pn.width_for(controls(), "en", dpi, rooms[0])
    right_w = pn.width_for(words(), "en", dpi, rooms[1], fill=True)
    left = pn.render(controls(), left_w, "en", dpi, pn.DARK) if left_w else None
    right = pn.render(words(), right_w, "en", dpi, pn.DARK) if right_w else None
    return pn.place(FRAME, page, BAND, left.size if left else None, right.size if right else None, dpi, columns,
                    before=before)


def from_page(boxes, page):
    """The px from *page* to the left pane and from it to the right one (None: hidden)."""
    left, right = boxes
    return page[0] - left[2] if left else None, right[0] - page[2] if right else None


@pytest.mark.parametrize("columns", [None, (30, 1890)], ids=["whole frame", "an area set by hand"])
def test_the_panes_lie_at_the_areas_outer_edges_or_nearer_a_page_far_from_them(columns):
    first, last = columns or (0, FRAME[0])
    placed = {}
    for name, page in (("spread", SPREAD), ("cover", COVER)):
        box_left, box_right = placed[name] = boxes_for(page, columns)
        assert box_left is not None and box_right is not None
        for box in (box_left, box_right):
            assert pn.overlap(box, page) == 0  # (not a pixel of the page)
            assert BAND[0] + pn.GAP == box[1] and box[3] <= BAND[1] - pn.GAP
        assert first + pn.GAP <= box_left[0] and box_right[2] <= last - pn.GAP  # (GAP in from the area's edges)
        assert all(pn.GAP <= px <= pn.MAX_FROM_PAGE for px in from_page(placed[name], page))  # (near, not on it)
    # beside the spread the area's edges are near enough to the page: there they are
    assert placed["spread"][0][0] == first + pn.GAP and placed["spread"][1][2] == last - pn.GAP
    # beside the cover alone they are some 400 px from it: with no place before, as far from it as may be
    assert from_page(placed["cover"], COVER) == (pn.MAX_FROM_PAGE, pn.MAX_FROM_PAGE)
    # the indicators: one width whatever they say (INDICATORS_W, or the narrower ground beside the spread less the gaps)
    width = min(pn.INDICATORS_W, pn.rooms(FRAME, SPREAD, 96, columns)[1])
    assert {b[1][2] - b[1][0] for b in placed.values()} == {width}


def test_place_keeps_a_pane_where_it_was_while_that_lies_in_its_span_and_else_moves_it_only_as_far_as_it_must():
    # (`place` alone, by the page box it is given; the program gives it the widest the page has been: below)
    spread = boxes_for(SPREAD)
    cover = boxes_for(COVER, before=pn.edges(spread))  # (the area's edges are too far from the cover: in to the cap)
    assert from_page(cover, COVER) == (pn.MAX_FROM_PAGE, pn.MAX_FROM_PAGE)
    again = boxes_for(SPREAD, before=pn.edges(cover))  # (on the spread there: out only to GAP from it)
    assert from_page(again, SPREAD) == (pn.GAP, pn.GAP)
    moved = [abs(a[0] - b[0]) for a, b in zip(cover, again)]
    assert moved == [COVER[0] - pn.MAX_FROM_PAGE - (SPREAD[0] - pn.GAP),
                     SPREAD[2] + pn.GAP - (COVER[2] + pn.MAX_FROM_PAGE)]  # (the least the two pages leave)
    assert boxes_for(COVER, before=pn.edges(again)) == cover  # (and back, as far again)
    # a page box that changes but leaves the panes clear of it and near enough moves neither
    nudged = (SPREAD[0] + 6, 0, SPREAD[2] - 6, FRAME[1])
    assert boxes_for(nudged, before=pn.edges(again)) == again
    wider_cover = (COVER[0] - 40, 0, COVER[2] + 40, FRAME[1])
    assert boxes_for(wider_cover, before=pn.edges(cover)) == cover
    # a place before that no longer fits the area (another pane's width): within it, GAP in from its edge
    assert boxes_for(SPREAD, before=(0, FRAME[0]))[0][0] == pn.GAP
    # a hidden pane keeps its place before, for when it comes back
    assert pn.edges((None, again[1]), pn.edges(cover)) == (pn.edges(cover)[0], again[1][0])
    assert pn.edges((None, None)) == (None, None)


def test_the_panes_go_by_the_widest_the_page_has_been_beside_which_they_fitted():
    def fit(room):
        return room >= 150

    fits = (fit, fit)
    covered, spread = (COVER[0], COVER[2]), (SPREAD[0], SPREAD[2])
    assert pn.reaches(FRAME, COVER, (None, None), fits, 96) == covered  # (nothing seen yet: the page on show)
    assert pn.reaches(FRAME, SPREAD, covered, fits, 96) == spread  # (a spread after it: farther out)
    assert pn.reaches(FRAME, COVER, spread, fits, 96) == spread  # (a single page after a spread: the spread's still)
    narrower = (COVER[0] + 50, 0, COVER[2] - 50, FRAME[1])
    assert pn.reaches(FRAME, narrower, spread, fits, 96) == spread
    # a page wider than any the pane fits beside: hidden there, and what was seen stays for the next page
    wide = (100, 0, FRAME[0] - 100, FRAME[1])  # (84 px of room each side)
    reached = pn.reaches(FRAME, wide, spread, fits, 96)
    assert reached == (None, None) and pn.seen_after(reached, spread) == spread
    assert pn.seen_after((None, 1700), (None, None)) == (None, 1700)
    # a narrow window: the spread leaves the pane no room, so it goes by the single page, shown beside it alone
    roomy = (lambda room: room >= 300, fit)
    assert pn.reaches(FRAME, SPREAD, covered, roomy, 96) == (None, SPREAD[2])
    assert pn.reaches(FRAME, COVER, covered, roomy, 96) == covered
    # rows grown too wide for the spread seen: by the page on show where they fit there (else hidden)
    assert pn.reaches(FRAME, COVER, spread, roomy, 96) == (COVER[0], SPREAD[2])
    assert pn.reaches(FRAME, COVER, spread, (lambda room: False, fit), 96) == (None, SPREAD[2])
    # the room from the capture area's edge, less a gap each side
    assert pn.reaches(FRAME, SPREAD, (None, None), (lambda room: room >= SPREAD[0] - 30 - 16, fit), 96,
                      (30, 1890))[0] == SPREAD[0]
    assert pn.reaches(FRAME, SPREAD, (None, None), (lambda room: room > SPREAD[0] - 30 - 16, fit), 96,
                      (30, 1890))[0] is None


def test_the_indicators_take_the_ground_less_the_gaps_where_it_is_narrower_than_their_width():
    page = (235, 0, FRAME[0] - 150, FRAME[1])  # (150 px of ground on the right)
    _left, box_right = boxes_for(page)
    assert box_right is not None and box_right[2] - box_right[0] == 150 - 2 * pn.GAP
    assert box_right[0] == page[2] + pn.GAP and box_right[2] == FRAME[0] - pn.GAP


def test_a_pane_hides_where_it_would_come_within_a_gap_of_the_page_or_the_band_is_too_short():
    need = pn.width_for(controls(), "en", 96)
    picture = pn.render(controls(), need, "en", 96, pn.DARK)
    just = (need + 2 * pn.GAP, 0, FRAME[0] - 300, FRAME[1])
    narrow = (need + 2 * pn.GAP - 1, 0, FRAME[0] - 300, FRAME[1])  # (one px short on the left)
    assert pn.width_for(controls(), "en", 96, pn.rooms(FRAME, just, 96)[0]) == need
    assert pn.width_for(controls(), "en", 96, pn.rooms(FRAME, narrow, 96)[0]) is None
    assert pn.place(FRAME, just, BAND, picture.size, None, 96)[0] == (pn.GAP, BAND[0] + pn.GAP, pn.GAP + need,
                                                                       BAND[0] + pn.GAP + picture.size[1])
    assert pn.place(FRAME, narrow, BAND, picture.size, None, 96) == (None, None)  # (place checks it too)
    right = (need, 80)  # the right pane: within a gap of the page by one px, then not
    assert pn.place(FRAME, (0, 0, FRAME[0] - need - 2 * pn.GAP + 1, 10), BAND, None, right, 96)[1] is None
    assert pn.place(FRAME, (0, 0, FRAME[0] - need - 2 * pn.GAP, 10), BAND, None, right, 96)[1] is not None
    short = (BAND[0], BAND[0] + picture.size[1] + 2 * pn.GAP - 1)
    assert pn.place(FRAME, just, short, picture.size, None, 96) == (None, None)
    # a page across the whole frame: no ground, no panes
    assert pn.place(FRAME, (0, 0, FRAME[0], FRAME[1]), BAND, picture.size, picture.size, 96) == (None, None)


def test_a_panes_width_is_its_widest_control_its_words_wrapped_to_the_room_left():
    need = pn.width_for(controls(), "en", 96)
    assert pn.scaled(pn.MIN_W, 96) <= need <= pn.scaled(pn.MAX_W, 96)
    assert pn.width_for(controls(), "en", 96, need - 1) is None
    assert pn.width_for(controls(), "en", 96, 10_000) == need  # (no wider than its widest row)
    # words alone: as wide as the room leaves, MAX_W at the most, MIN_W at the least
    assert pn.width_for(words(), "en", 96, 10_000) == pn.scaled(pn.MAX_W, 96)
    assert pn.width_for(words(), "en", 96, 150) == 150
    assert pn.width_for(words(), "en", 96, pn.MIN_W - 1) is None
    narrow = pn.render(words(), 150, "en", 96, pn.DARK)
    wide = pn.render(words(), 240, "en", 96, pn.DARK)
    assert narrow.size[1] > wide.size[1]  # (the long line wrapped into more lines)
    # the indicators (fill): INDICATORS_W whatever they say, or the room when it is less, so only their height changes
    short = [pn.Row("", "Ready.", "text")]
    assert pn.width_for(short, "en", 96, 10_000) == pn.scaled(pn.MIN_W, 96)
    assert pn.width_for(short, "en", 96, 10_000, fill=True) == pn.scaled(pn.INDICATORS_W, 96) == 200
    assert pn.width_for(words(), "en", 96, 10_000, fill=True) == 200
    assert pn.width_for(short, "en", 96, 150, fill=True) == 150
    assert pn.width_for(short, "en", 144, 10_000, fill=True) == 300  # (at 150 %)
    # a long language name before the list's mark is cut, not a reason to hide the pane
    long_name = [pn.Row("language", "Portuguese (Brazil) and more words", "list")]
    least = pn.width_for(long_name, "en", 96, pn.scaled(pn.MIN_W, 96))
    assert least == pn.scaled(pn.MIN_W, 96)
    assert pn.cut(pn.font("en", 13), "Portuguese (Brazil) and more words", 60).endswith("...")


def test_the_panes_sizes_go_with_the_viewers_dpi():
    at_100 = pn.render(controls(), pn.width_for(controls(), "en", 96), "en", 96, pn.DARK)
    at_150 = pn.render(controls(), pn.width_for(controls(), "en", 144), "en", 144, pn.DARK)
    assert 1.35 < at_150.size[0] / at_100.size[0] < 1.65 and 1.35 < at_150.size[1] / at_100.size[1] < 1.65
    assert pn.rooms(FRAME, SPREAD, 144) == (SPREAD[0] - 2 * 12, FRAME[0] - SPREAD[2] - 2 * 12)
    assert pn.rooms(FRAME, SPREAD, 96, (100, 1800)) == (SPREAD[0] - 100 - 16, 1800 - SPREAD[2] - 16)
    left, right = boxes_for(COVER, dpi=144)
    assert left is not None and left[0] == 12 and right is not None and right[2] == FRAME[0] - 12  # (gaps at 150 %)


# ------------------------------------------------------------------ the pictures
def test_a_pane_is_plates_with_nothing_between_and_its_controls_are_hit_where_they_are():
    rows = controls()
    picture = pn.render(rows, pn.width_for(rows, "en", 96), "en", 96, pn.LIGHT)
    alpha = picture.bgra[..., 3]
    tops = sorted({box[1] for _name, box in picture.hits})
    assert len(tops) == len(rows)  # (one plate a row)
    first = next(box for name, box in picture.hits if name == "translate")
    second = next(box for name, box in picture.hits if name == "auto")
    gap_row = (first[3] + second[1]) // 2
    assert first[3] < second[1] and not alpha[gap_row].any()  # (a click there is the viewer's)
    middle = (first[0] + first[2]) // 2
    assert picture.hit(middle, (first[1] + first[3]) // 2) == "translate"
    assert picture.hit(middle, gap_row) == ""
    assert alpha[(first[1] + first[3]) // 2, first[0] + 2] == pn.ALPHA  # (the plate before its words)
    # the language: one plate a click opens the list on, its words from the left, an arrowhead at its right end
    language = [(name, box) for name, box in picture.hits if name.startswith("language")]
    assert [name for name, _box in language] == ["language"]
    box = language[0][1]
    assert box[0] == 0 and box[2] == picture.size[0]  # (the whole plate)
    mid = (box[1] + box[3]) // 2
    mark = pn.scaled(pn.LIST_MARK_PX, 96)
    end = picture.size[0] - pn.PAD
    # (the arrowhead's ink is drawn opaque on the plate, whose alpha is ALPHA: there at the plate's end)
    assert (picture.bgra[mid, end - mark:end + 1, 3] == 255).any() and picture.bgra[mid, end + 2, 3] == pn.ALPHA
    # premultiplied: no colour brighter than its alpha
    assert (picture.bgra[..., :3].max(axis=2) <= alpha).all()


def test_the_ask_again_button_is_a_square_plate_at_the_first_rows_end_drawn_as_a_circular_arrow():
    rows = controls()
    width = pn.width_for(rows, "en", 96)
    picture = pn.render(rows, width, "en", 96, pn.DARK)
    hits = dict(picture.hits)
    again, first = hits["again"], hits["translate"]
    side = again[3] - again[1]
    assert again[2] == width and again[2] - again[0] == side  # (square, the row's height, at its right end)
    assert again[1] == first[1] and first[2] == width - side - pn.ROW_GAP  # (the row's plate shortened for it)
    alpha = picture.bgra[..., 3]
    middle_y = (again[1] + again[3]) // 2
    assert not alpha[middle_y, first[2]:again[0]].any()  # (nothing between the two plates: the viewer's)
    assert picture.hit(again[0] + side // 2, middle_y) == "again" and picture.hit(first[2] - 2, middle_y) == "translate"
    # the glyph: a ring of the text's colour round an empty middle, open at its top right, with an arrow's head
    mark = np.asarray(pn.glyph("again", side, pn.DARK.text, 96))[..., 3]
    assert mark.shape == (side, side)
    c = side / 2

    def on_ring(degrees):  # (the ring's middle line, degrees from three o'clock, clockwise on the screen)
        t = np.radians(degrees)
        return mark[int(c + side * 0.23 * np.sin(t)), int(c + side * 0.23 * np.cos(t))]

    assert mark[int(c), int(c)] == 0  # (an empty middle)
    ring = [on_ring(d) for d in range(0, 360, 5)]
    assert 0.6 < sum(a > 128 for a in ring) / len(ring) < 0.95  # (a ring, but not a closed one)
    assert all(on_ring(d) > 128 for d in (0, 90, 180)) and min(on_ring(d) for d in range(285, 325, 5)) < 64
    square = picture.bgra[again[1]:again[3], again[0]:again[2]]
    assert (square[..., :3].max(axis=2) > 200).sum() > side  # (the glyph drawn in on its plate, light on dark)
    # the button wants its room: a row with it needs its square and a gap more
    plain = pn.width_for([pn.Row("translate", "Translate a long way round")], "en", 96)
    more = pn.width_for([pn.Row("translate", "Translate a long way round", square="again")], "en", 96)
    assert more == plain + side + pn.ROW_GAP
    with pytest.raises(ValueError):
        pn.glyph("star", 20, (0, 0, 0), 96)


def test_the_ask_again_button_dim_takes_no_click():
    picture = pn.render([pn.Row("translate", "Translate", square="again", square_enabled=False)], 160, "en", 96,
                        pn.DARK)
    assert [name for name, _box in picture.hits] == ["translate"]


def test_a_dim_row_takes_no_click_and_a_text_row_none_either():
    picture = pn.render([pn.Row("stop", "Stop", enabled=False), pn.Row("", "Translating...", "text")], 160, "en", 96,
                        pn.DARK)
    assert picture.hits == ()


def test_the_panes_colours_follow_the_viewers_ground():
    assert pn.colours((0, 0, 0)) is pn.DARK and pn.colours((40, 40, 40)) is pn.DARK
    assert pn.colours((255, 255, 255)) is pn.LIGHT and pn.colours((230, 230, 225)) is pn.LIGHT
    assert pn.colours(None) is pn.DARK


def test_words_without_spaces_are_broken_anywhere_and_cut_after_the_last_line():
    face = pn.font("ja", 13)
    lines = pn.wrap(face, "翻訳中です。" * 30, 120)
    assert len(lines) == pn.TEXT_LINES and lines[-1].endswith("...")
    assert all(pn._text_w(face, line) <= 120 for line in lines)


# ------------------------------------------------------------------ the right pane by its rule
def foot(progress="", mode="Editing: keys turn pages", viewer="Viewer: Book"):
    return [pn.Row("", progress, "text", lines=2, alike=("This page: 888 of 888 lines",)),
            pn.Row("", mode, "text", lines=2, alike=("Editing: keys turn pages", "Reader mode")),
            pn.Row("", "Translator: on the GPU", "text", lines=2,
                   alike=("Translator: not loaded yet", "Translator: on the processor; OCR: on the GPU")),
            pn.Row("", viewer, "text", lines=1),
            pn.Row("", "English · Book", "text", lines=1, spare=True)]


def column(top, changing, rows, height, drop=()):
    return pn.render_column(top, changing, rows, 200, height, "en", 96, pn.DARK, drop)


def test_the_right_pane_s_foot_stands_at_the_column_s_bottom_its_rows_at_their_places_whatever_is_said():
    height = pn.column_height(FRAME, BAND, 96)
    assert height == BAND[1] - BAND[0] - 2 * pn.GAP
    quiet = column([], [], foot(), height)
    busy = column([], [pn.Row("", "Reading the page...", "text"), pn.Row("", "Translating... " * 6, "text")],
                  foot("This page: 3 of 8 lines", "Reader mode", "Viewer: Another book"), height)
    block = [pn.Row("copy_source", "Copy the Japanese"), pn.Row("", "やあ、元気？", "text", lang="ja", lines=5)]
    with_block = column(block, [pn.Row("", "Translated 8 bubbles.", "text")], foot("This page: 8 of 8 lines"), height)
    for picture in (quiet, busy, with_block):
        assert picture.size == (200, height) and len(picture.foot) == 5 and picture.foot[-1][3] == height
    assert quiet.foot == busy.foot == with_block.foot  # (each row at its place, whatever it says)
    first = quiet.foot[0]
    assert not quiet.bgra[first[1]:first[3], :, 3].any()  # (no page filling in: the row's room kept, empty)
    assert busy.bgra[first[1]:first[3], :, 3].any()
    assert not quiet.bgra[:first[1], :, 3].any()  # (nothing changing: nothing above the foot)
    assert with_block.hit(10, 5) == "copy_source"  # (the bubble's block from the top, its plate taking a click)
    assert [name for name, _box in with_block.hits] == ["copy_source"]  # (the foot takes no click: the viewer's)
    ready = [pn.Row("", "Ready.", "text")]
    assert column([], ready, [], height).size[1] == pn._measure(ready, 200, "en", 96)[0][3]  # (no foot: as its rows)


def test_the_changing_rows_that_do_not_fit_go_in_the_order_given_and_the_spare_foot_row_where_the_band_is_short():
    gap = pn.scaled(pn.ROW_GAP, 96)
    rows = [pn.Row("", f"Line {i}.", "text") for i in range(8)]
    row_h = pn._measure(rows[:1], 200, "en", 96)[0][3]
    lasting = foot()[:4]  # (no spare row: the foot as it is whatever the height)
    feet = pn._stacked(pn._measure(lasting, 200, "en", 96), gap)
    height = feet + 5 * (row_h + gap) + row_h // 2  # (room for five of the eight)
    cut = column([], rows, lasting, height, drop=(5, 2))
    kept = [rows[i] for i in (0, 1, 3, 4, 6)]  # (5 and 2 first, then the newest: 7)
    assert np.array_equal(cut.bgra, column([], kept, lasting, height).bgra) and len(cut.foot) == 4
    assert not np.array_equal(cut.bgra, column([], rows[:5], lasting, height).bgra)
    feet = pn._stacked(pn._measure(foot(), 200, "en", 96), gap)
    assert np.array_equal(column([], rows, foot(), 5000).bgra[:200], column([], rows, foot(), 6000).bgra[:200])
    short = int(feet / pn.FOOT_SHARE) - 1  # (the foot would take more than its share: the spare row goes)
    picture = column([], [], foot(), short)
    assert len(picture.foot) == 4 and picture.foot[-1][3] == short
    tall = [pn.Row("", "やあ" * 80, "text", lang="ja", lines=5)]
    assert column(tall, [], foot(), feet + 10) is None  # (the block does not fit with the foot: none)


def test_the_right_pane_s_foot_says_the_mode_the_translator_s_place_the_viewer_the_language_and_the_book(tmp_path):
    from taslation.capture import WindowInfo

    app = fake_app(tmp_path, book_var=Var("Sample"))
    assert [r.text for r in ui.foot_rows(app)] == ["", "Translator: not loaded yet", "Viewer: none chosen",
                                                   "This book: no page translated yet",
                                                   "English · Sample"]  # (TASlation's window shown: no mode)
    app._see_hidden, app.role_var, app._compute_where = True, Var("translator"), "gpu"
    rows = ui.foot_rows(app)
    assert [r.text for r in rows][1:3] == ["Editing: keys turn pages", "Translator: on the GPU"]
    assert rows[-1].spare and not any(r.spare for r in rows[:-1]) and all(r.alike for r in rows[:3])
    app.role_var.set("reader")
    assert ui.foot_rows(app)[1].text == "Reader mode"
    app.pipeline = SimpleNamespace(ocr=SimpleNamespace(placement=SimpleNamespace(device="cpu", why="room")))
    assert ui.foot_rows(app)[2].text == "Translator: on the GPU; OCR: on the processor"
    app.pipeline.ocr.placement = SimpleNamespace(device="gpu", why="room")
    assert ui.foot_rows(app)[2].text == "Translator: on the GPU"  # (the readers with it: said once)
    app.pipeline.ocr.placement = SimpleNamespace(device="cpu", why=ui.READERS_NOT_PLACED)
    assert ui.foot_rows(app)[2].text == "Translator: on the GPU"  # (not judged yet)
    app._fill = SimpleNamespace(final=None, states=["lettered", "read", "skipped"], filled=1)
    assert ui.foot_rows(app)[0].text == "This page: 1 of 2 lines"
    app.selected = WindowInfo(hwnd=5, title="Viewer window", class_name="Reader", pid=5, rect=(0, 0, 800, 600))
    app.book_var = Var("A book whose name goes on and on " * 4 + "Volume 9")
    rows = ui.foot_rows(app)
    fits = pn.fits_line("en", 96)
    assert rows[3].text == "Viewer: Viewer window" and "…" in rows[5].text and rows[5].text.endswith("9")
    assert fits(rows[5].text) and rows[5].text.startswith("English · A book")
    app.pipeline.cache = SimpleNamespace(pages=[object()])  # (the book's pages in the cache: this sitting's and before)
    assert ui.foot_rows(app)[4].text == "This book: 1 page translated" and ui.foot_rows(app)[4].lines == 1
    app.pipeline.cache.pages = [object()] * 23
    assert ui.foot_rows(app)[4].text == "This book: 23 pages translated"


def test_the_oldest_and_least_urgent_changing_rows_are_left_out_first_the_warnings_last(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(ui.time, "monotonic", lambda: now[0])
    app = SimpleNamespace()
    old, new = pn.Row("", "Old.", "text"), pn.Row("", "New.", "text")
    warn = pn.Row("", "The translator is not running.", "text", warn=True)
    assert ui._drop_order(app, [old]) == (0,)
    now[0] = 105.0
    assert ui._drop_order(app, [warn, old, new]) == (1, 2, 0)
    assert ui._drop_order(app, [warn, new, old]) == (2, 1, 0)  # (by when each was first said, not by its place)
    now[0] = 110.0
    ui._drop_order(app, [new])
    assert set(app._see_row_seen) == {"New."}  # (one gone is forgotten: said again, it is new)


# ------------------------------------------------------------------ the Tk side
class FakeOver:
    def __init__(self, clicks=()):
        self.on = True
        self.handed = []
        self.clicks = list(clicks)
        self.hover = None  # (key, box) of the patch left out under the pointer
        self.key = None  # the key of the set the last look chose
        self.delay_ms = None

    def set_panes(self, left, right):
        self.handed.append((left, right))

    def hovered(self):
        return self.hover

    def look_key(self):
        return self.key

    def set_hover_delay(self, ms):
        self.delay_ms = ms

    def take_clicks(self):
        out, self.clicks = self.clicks, []
        return out

    def set_on(self, on):
        self.on = on


class Var:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


def fake_app(tmp_path, **more):
    settings = Settings(state_dir=tmp_path / "state", config_path=tmp_path / "taslation.toml")
    app = SimpleNamespace(settings=settings, _see_through=FakeOver(), _see_pane_memo={}, _see_clicked=[],
                          _see_dpi=96,
                          _see_ground=(FRAME, SPREAD, BAND, (20, 20, 20), (0, FRAME[0])),
                          auto_var=Var(True), lang_var=Var("English"), status_var=Var("Ready."), said=[],
                          busy=False, last_result=object(), asked=[])
    app.say = lambda key, **values: app.said.append(key)
    app.translate_now = lambda: app.asked.append("translate_now")
    for key, value in more.items():
        setattr(app, key, value)
    return app


def test_panes_tick_hands_both_panes_beside_the_page_and_the_right_one_only_when_switched_on(tmp_path):
    app = fake_app(tmp_path)
    ui.panes_tick(app)
    left, right = app._see_through.handed[-1]
    assert left is not None and right is not None
    for bgra, box, *_plates in (left, right):
        assert pn.overlap(box, SPREAD) == 0 and bgra.shape[1] == box[2] - box[0]
    assert right[2] == ()  # (no bubble under the pointer yet: the right pane has no plate to take a click)
    ui.panes_tick(app)
    assert app._see_through.handed[-1][0][0] is left[0]  # (nothing changed: the same picture, not made again)
    app.settings.see_through_indicators = False
    ui.panes_tick(app)
    assert app._see_through.handed[-1][0] is not None and app._see_through.handed[-1][1] is None
    app._see_ground = None  # (no page on a flat ground at the last rest)
    ui.panes_tick(app)
    assert app._see_through.handed[-1] == (None, None)


def test_a_window_picked_whose_tab_shows_no_page_has_the_panes_in_the_viewer_s_window_saying_so(tmp_path):
    from taslation.ui.constants import PICK_NO_PAGE

    # a browser window picked whose tab shows a page of text or a blank page (no page on a flat ground): the panes
    # stand in the viewer's window all the same, the right one saying so - nothing else would
    app = fake_app(tmp_path, _see_ground=None, _see_frame_seen=(FRAME, (0, 0, FRAME[0], FRAME[1])),
                   _pick_trial={"since": 0.0}, _pick_nothing=True)
    kept = app._see_pane_places = ((FRAME, (0, FRAME[0]), 96), (SPREAD[0], SPREAD[2]), (40, FRAME[0] - 40))
    ui.panes_tick(app)
    left, right = app._see_through.handed[-1]
    assert left is not None and right is not None
    third = FRAME[0] // 3
    assert left[1][2] <= third and right[1][0] >= FRAME[0] - third  # (beside the area's middle third)
    assert all(0 <= box[0] and box[2] <= FRAME[0] for _bgra, box, *_ in (left, right))
    changing = app._see_pane_memo["right"][0][1]
    assert any(row.text == PICK_NO_PAGE for row in changing)
    assert app._see_pane_places is kept  # (no page seen: the places of the book's page as they were)
    app._pick_nothing = False  # (nothing to say: no page, no panes, as ever)
    ui.panes_tick(app)
    assert app._see_through.handed[-1] == (None, None)
    app._pick_nothing, app._see_frame_seen = True, None  # (no frame yet: nowhere to stand)
    ui.panes_tick(app)
    assert app._see_through.handed[-1] == (None, None)


def test_panes_tick_keeps_the_panes_still_from_spreads_to_a_single_page_and_starts_afresh_at_another_size(tmp_path):
    app = fake_app(tmp_path)

    def boxes(page, columns=(0, FRAME[0]), size=FRAME):
        app._see_ground = (size, page, BAND, (20, 20, 20), columns)
        ui.panes_tick(app)
        left, right = app._see_through.handed[-1]
        return left[1], right[1]

    def from_it(placed, page):
        return page[0] - placed[0][2], placed[1][0] - page[2]

    narrow = (COVER[0] + 60, 0, COVER[2] - 60, FRAME[1])
    on_spread = boxes(SPREAD)  # (a spread first: at the area's edges, near enough to it)
    assert on_spread[0][0] == pn.GAP and on_spread[1][2] == FRAME[0] - pn.GAP
    assert [boxes(page) for page in (COVER, SPREAD, narrow, COVER, SPREAD)] == [on_spread] * 5  # (never moved)
    assert from_it(on_spread, COVER)[0] > pn.MAX_FROM_PAGE  # (far from the cover, as the spread's place is)
    app._see_pane_places = None  # (a cover first: by the cover, MAX_FROM_PAGE from it ...)
    on_cover = boxes(COVER)
    assert from_it(on_cover, COVER) == (pn.MAX_FROM_PAGE, pn.MAX_FROM_PAGE)
    assert boxes(narrow) == on_cover
    out = boxes(SPREAD)  # (... then once out, as far as the spread asks: GAP from it)
    assert from_it(out, SPREAD) == (pn.GAP, pn.GAP)
    assert [boxes(page) for page in (COVER, SPREAD, narrow, COVER)] == [out] * 4  # (and still from there on)
    assert app._see_pane_places == ((FRAME, (0, FRAME[0]), 96), (SPREAD[0], SPREAD[2]), (out[0][2], out[1][0]))
    app._see_ground = None  # (hidden a while: the places kept)
    ui.panes_tick(app)
    assert boxes(COVER) == out
    assert boxes(COVER, columns=(30, FRAME[0]))[0][2] == COVER[0] - pn.MAX_FROM_PAGE  # (another capture area: afresh)
    wider = (FRAME[0] + 100, FRAME[1])
    assert boxes(SPREAD, (0, wider[0]), wider)[0][0] == pn.GAP  # (another frame size: afresh)


# ------------------------------------------------------------------ never on the page on show (test_see_book_walk)
def on_show(app, box, since=-1e9):
    """The frame on show's page box as `ui.seethrough.note_frame` notes it (None: it has none), stood since *since*."""
    app._see_box_now = (FRAME, box, since, None)
    app._see_held_at = 0.0


def shown(app):
    left, right = app._see_through.handed[-1]
    return (left[1] if left else None), (right[1] if right else None)


def test_a_ground_kept_from_an_older_page_never_puts_a_pane_on_the_page_on_show(tmp_path):
    # (the owner's window: the cover's box kept while the spreads were shown, the panes 300 px from it, on the pages)
    app = fake_app(tmp_path, _see_ground=(FRAME, COVER, BAND, (20, 20, 20), (0, FRAME[0])))
    ui.panes_tick(app)
    assert from_page(shown(app), COVER) == (pn.MAX_FROM_PAGE, pn.MAX_FROM_PAGE)  # (by the cover, while it is on show)
    on_show(app, SPREAD)  # a spread on show (its box stood REST_S), the ground still the cover's
    ui.panes_tick(app)
    assert from_page(shown(app), SPREAD) == (pn.GAP, pn.GAP)  # out beside it, only as far as they must
    assert app._see_pane_places[1] == (SPREAD[0], SPREAD[2])  # (the widest seen: still from there on)
    on_show(app, COVER)
    ui.panes_tick(app)
    assert from_page(shown(app), SPREAD) == (pn.GAP, pn.GAP)
    on_show(app, (60, 0, FRAME[0] - 60, FRAME[1]))  # a page wider than any room (even cut): hidden, never over it
    ui.panes_tick(app)
    assert shown(app) == (None, None) and not any(app._see_pane_over.values())  # (no room: as ever)


def test_the_frame_on_show_with_no_page_box_hides_the_panes_but_on_the_made_up_ground(tmp_path, caplog):
    from taslation.ui import report

    app = fake_app(tmp_path)
    on_show(app, None)  # (another page, no page box of its own: what the ground says is an older page's)
    with caplog.at_level("INFO", logger="taslation.ui.seethrough"):
        ui.panes_tick(app)
        ui.panes_tick(app)
    assert shown(app) == (None, None) and app._see_pane_over == {"left": ui.NO_BOX, "right": ui.NO_BOX}
    assert sum("hidden" in r.getMessage() for r in caplog.records) == 2  # (once a side, not once a tick)
    facts = {"panes": {}, "pane_wanted": {"left": True, "right": True}}
    assert report._pane(app, facts, "left") == f"hidden: {ui.NO_BOX}"
    on_show(app, SPREAD)
    ui.panes_tick(app)
    assert None not in shown(app) and app._see_pane_over == {"left": "", "right": ""}
    # a tab with no page, the panes on the made-up ground in the viewer's window: no page box is the rule there
    made = fake_app(tmp_path, _see_ground=None, _see_frame_seen=(FRAME, (0, 0, FRAME[0], FRAME[1])),
                    _pick_trial={"since": 0.0}, _pick_nothing=True)
    on_show(made, None)
    ui.panes_tick(made)
    assert None not in shown(made)


def test_a_slide_s_frames_are_set_aside_the_panes_checked_by_the_page_once_it_rests(tmp_path, monkeypatch):
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(ui.time, "monotonic", lambda: clock.now)
    app = fake_app(tmp_path)
    ui.panes_tick(app)
    placed = shown(app)
    slid = (SPREAD[0] + 400, 0, FRAME[0], FRAME[1])  # (the page dragged along with the pointer, over the right pane)
    app.held = True
    app._held_in_viewer = lambda: app.held
    app._see_box_now = (FRAME, slid, clock.now - 5, None)
    ui.panes_tick(app)
    assert shown(app) == placed  # held: set aside, the panes as they were
    app.held, app._see_held_at = False, clock.now  # let go
    clock.now += ui.RELEASE_S / 2
    ui.panes_tick(app)
    assert shown(app) == placed  # (within RELEASE_S of the release: the viewer has not answered it yet)
    clock.now += ui.RELEASE_S
    ui.panes_tick(app)  # it rests where it was let go: the right pane would lie on it - it goes out, or hides
    right = shown(app)[1]
    assert right is None or pn.overlap(right, slid) == 0


def test_with_an_area_set_by_hand_the_panes_stand_outside_it_where_it_leaves_them_room(tmp_path):
    def placed(margins, page=COVER):
        first, last = margins[0], FRAME[0] - margins[2]
        app = fake_app(tmp_path, _manual_area=True, _hand_set=lambda: margins,
                       _see_ground=(FRAME, page, BAND, (20, 20, 20), (first, last)))
        ui.panes_tick(app)
        return shown(app), first, last

    (left, right), first, last = placed((300, 0, 300, 0))  # room beyond it at both sides
    assert left[2] <= first - pn.GAP and right[0] >= last + pn.GAP  # outside it, whatever page is in it
    assert first - left[2] <= pn.MAX_FROM_PAGE and right[0] - last <= pn.MAX_FROM_PAGE  # (the cap from the area)
    assert left[0] >= pn.GAP and right[2] <= FRAME[0] - pn.GAP
    (left, right), first, last = placed((40, 0, 40, 0))  # no room beyond it: inside it beside the page, as ever
    assert left[0] >= first + pn.GAP and right[2] <= last - pn.GAP
    assert from_page((left, right), COVER) == (pn.MAX_FROM_PAGE, pn.MAX_FROM_PAGE)
    (left, right), first, last = placed((40, 0, 300, 0))  # room at the right alone
    assert left[0] >= first + pn.GAP and left[2] <= COVER[0] - pn.GAP and right[0] >= last + pn.GAP
    (left, right), _first, _last = placed((0, 85, 0, 0))  # one that trims only the browser's bar: as with none
    assert from_page((left, right), COVER) == (pn.MAX_FROM_PAGE, pn.MAX_FROM_PAGE)


def test_the_check_hides_a_pane_inside_an_area_set_by_hand_or_over_the_page_and_says_why_once(tmp_path, caplog):
    app = fake_app(tmp_path)
    pane = (300, 150, 424, 450)
    with caplog.at_level("INFO", logger="taslation.ui.seethrough"):
        assert ui._clear_of_page(app, None, (pane, None), book=(320, None)) == (None, None)
        assert ui._clear_of_page(app, None, (pane, None), book=(320, None)) == (None, None)
        assert ui._clear_of_page(app, ((420, 0, 900, 946), None), (pane, None)) == (None, None)
        assert ui._clear_of_page(app, ((424, 0, 900, 946), None), (pane, None)) == (pane, None)  # (touching)
        assert ui._clear_of_page(app, None, (None, pane), book=(None, 400)) == (None, None)
    said = [r.getMessage() for r in caplog.records if "hidden" in r.getMessage()]
    assert len(said) == 3 and ui.IN_AREA in said[0] and ui.OVER_PAGE in said[1] and ui.IN_AREA in said[2]


@pytest.mark.parametrize("seed", range(8))
def test_whatever_page_comes_a_pane_shown_never_lies_on_the_page_on_show_nor_inside_an_area_set_by_hand(
        tmp_path, seed):
    # a property over walks of pages - single pages and spreads, centred or not, wider than any seen before or not,
    # a frame now and then with no page box, a press held now and then -, the ground left an older page's at times
    # (as bars that never went left it), in frames of several sizes and DPIs, with and without an area set by hand
    import random

    rng = random.Random(seed)
    size = rng.choice([FRAME, (1920, 1032), (1366, 705), (2560, 1377), (3440, 1392)])
    dpi = rng.choice([96, 120, 144])
    width, height = size
    kind = rng.choice(["none", "room", "no room", "bar only"])
    margins = {"none": None, "room": (rng.randint(150, 420), 60, rng.randint(150, 420), 0),
               "no room": (rng.randint(0, 60), 60, rng.randint(0, 60), 0), "bar only": (0, 85, 0, 0)}[kind]
    first, last = (margins[0], width - margins[2]) if margins else (0, width)
    app = fake_app(tmp_path, _see_dpi=dpi, _manual_area=margins is not None, _hand_set=lambda: margins)
    app.held = False
    app._held_in_viewer = lambda: app.held
    band = (int(height * 0.15), int(height * 0.88))
    pages = []
    for _step in range(30):
        span = last - first
        wide = rng.random() < 0.5
        w = int(span * rng.uniform(0.6, 1.0)) if wide else int(span * rng.uniform(0.25, 0.55))
        x = first + (span - w) // 2 + rng.randint(-60, 60)
        x = max(first, min(last - w, x))
        page = (x, 0, x + w, height)
        if pages and rng.random() < 0.25:  # (farther out than any before, at one side or both)
            widest = (min(p[0] for p in pages), max(p[2] for p in pages))
            page = (max(first, widest[0] - rng.randint(1, 200)), 0, min(last, widest[1] + rng.randint(1, 200)), height)
        pages.append(page)
        ground_page = page if rng.random() < 0.5 else rng.choice(pages)  # (or an older page's, kept)
        app._see_ground = (size, ground_page, band, (20, 20, 20), (first, last))
        box = None if rng.random() < 0.1 else page
        app._see_box_now = (size, box, -1e9, None)
        app.held = rng.random() < 0.1
        app._see_held_at = 0.0
        ui.panes_tick(app)
        book = ui._book_columns(app, size, dpi, (first, last))[0]
        for k, pane in enumerate(shown(app)):
            if pane is None:
                continue
            assert 0 <= pane[0] < pane[2] <= width and band[0] <= pane[1] < pane[3] <= band[1]
            if book is not None and book[k] is not None:  # (outside the area set by hand, where it leaves room)
                assert (pane[2] <= book[0] - pn.GAP) if k == 0 else (pane[0] >= book[1] + pn.GAP), (seed, pane)
            if not app.held:  # (a press held: the slide's frames set aside)
                assert box is not None and pn.overlap(pane, box) == 0, (seed, kind, pane, box, ground_page)


def test_a_click_on_a_control_acts_on_it_and_one_between_them_on_nothing(tmp_path):
    app = fake_app(tmp_path)
    ui.panes_tick(app)
    picture = app._see_pane_memo["left"][1]
    box = dict(picture.hits)["lettering"]
    x, y = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    app._see_through.clicks = [("left", x, y, 0.0)]
    ui.panes_tick(app)
    assert app._see_through.on is False and [n for _t, n in app._see_clicked] == ["lettering"]
    gap = next(b for n, b in picture.hits if n == "auto")[1] - 1
    assert ui.pane_click(app, "left", x, gap) == "" and app._see_through.on is False
    assert ui.pane_click(app, "right", x, y) == ""  # (the right pane takes no click: it never has any)
    auto = dict(picture.hits)["auto"]
    assert ui.pane_click(app, "left", auto[0] + 2, auto[1] + 2) == "auto" and app.auto_var.get() is False


class Button:
    def __init__(self, state):
        self.state = state

    def cget(self, _key):
        return self.state


def test_the_left_pane_says_stop_while_a_page_can_be_stopped(tmp_path):
    app = fake_app(tmp_path, stop_btn=Button("disabled"))
    assert ui.left_rows(app)[0].name == "translate"
    app.stop_btn = Button("normal")
    assert ui.left_rows(app)[0].name == "stop" and ui.left_rows(app)[0].square == "again"  # (the arrow stays)


def test_a_click_on_the_circular_arrow_has_the_page_translated_again_as_translate_again_does(tmp_path):
    # (not `translate_now`, which answers from the cache: the window's Translate again, whose lines are asked of the
    # translator anew and replace the cache's, in the Reader role too; its question takes the keys)
    app = fake_app(tmp_path)
    app.retranslate_page = lambda: app.asked.append(("retranslate_page", app._see_asked))
    ui.panes_tick(app)
    picture = app._see_pane_memo["left"][1]
    box = dict(picture.hits)["again"]
    app._see_through.clicks = [("left", (box[0] + box[2]) // 2, (box[1] + box[3]) // 2, 0.0)]
    ui.panes_tick(app)
    (name, when), = app.asked
    assert name == "retranslate_page" and when > 0 and [n for _t, n in app._see_clicked] == ["again"]
    ui.PANE_ACTIONS["translate"](app)
    assert app.asked[-1] == "translate_now"  # (Translate itself: the page from the cache when it is there)


def test_translate_again_reads_the_page_anew_in_the_reader_role_too(monkeypatch):
    from taslation.ui import translator

    started, queued = [], []
    result = SimpleNamespace(original="frame", units=[])
    window = SimpleNamespace(busy=False, pipeline=SimpleNamespace(), last_result=result,
                             _page_to_work_on=lambda: True, role_var=Var("reader"),
                             _start_translate=lambda image, **k: started.append((image, k)),
                             _jobs=SimpleNamespace(put=queued.append),
                             _kept_after_reading=lambda kind, r: (SimpleNamespace(before=None), lambda: None))
    monkeypatch.setattr(translator.boxes, "ask", lambda *a, **k: True)
    translator.TranslatorMixin.retranslate_page(window)
    (image, options), = started
    assert image == "frame" and options["again"] is result and options["complete"] is True


def test_the_circular_arrow_is_dim_until_a_page_was_lettered_and_while_the_windows_translate_is(tmp_path):
    app = fake_app(tmp_path, last_result=None)
    assert ui.left_rows(app)[0].square_enabled is False
    ui.panes_tick(app)
    assert "again" not in dict(app._see_pane_memo["left"][1].hits)  # (and takes no click)
    app.last_result = object()
    assert ui.left_rows(app)[0].square_enabled is True
    app.translate_btn = Button("disabled")  # (a job at work for a while: the window greys its Translate)
    assert ui.left_rows(app)[0].square_enabled is False
    app.translate_btn = Button("normal")
    assert ui.left_rows(app)[0].square_enabled is True


def test_the_right_pane_shows_the_window_s_words_as_they_are(tmp_path):
    """Nothing is left out of a line the right pane shows: the words name the panes' controls and the menus' entries,
    no key (`test_no_shown_word_names_a_key_or_a_place_of_the_former_window`)."""
    line = "Stopped: this page was not translated, and nothing of it was kept. Translate translates it again."
    app = fake_app(tmp_path, status_var=Var(line))
    assert line in [r.text for r in ui.right_rows(app)[0]]
    shown = "The suggested font \"Sample Hand\" is not installed - Review > Check translations (page)... names it."
    app.status_var = Var(shown)
    assert shown in [r.text for r in ui.right_rows(app)[0]]
    assert not hasattr(pn, "without_keys") and not hasattr(pn, "pane_words")


def test_see_through_mode_holds_no_hot_key_but_the_keys_of_the_actions_on_the_page(tmp_path, monkeypatch):
    import importlib.util
    import inspect
    import re

    from taslation.capture import seethrough as windows_layer

    assert importlib.util.find_spec("taslation.capture.overlay") is None  # (the hot keys' module is gone)
    assert "RegisterHotKey" not in inspect.getsource(ui)
    source = inspect.getsource(windows_layer)  # (Windows' see-through window)
    x11_source = inspect.getsource(importlib.import_module("taslation.capture.x11.layer"))
    for gone in ("XSendEvent", "XTest", "XWarpPointer"):
        assert gone not in x11_source  # (nothing is sent to the viewer)
    calls = re.findall(r"_user32\.RegisterHotKey\(([^)]*)\)", source)
    assert calls == ["self.hwnd, ident, MOD_NOREPEAT | mods, vk"]  # (one place, `_hold_key`, each key as the keymap)
    held = re.findall(r"_hold_key\((\"\w+\"|name), (\w+), ([\w.\[\]\"]+),", source)
    # (Add a place to translate's key, Insert at first; Drop's, Delete, while a region is chosen: `test_see_add`; the
    # three actions' keys, F2 and its family at first, while the panes are hidden: `test_see_keys`)
    assert held == [('"key"', "HOTKEY_ID", "self._key_spec"), ('"delete"', "DELETE_ID", "self._del_spec"),
                    ("name", "ident", 'slot["spec"]')]
    assert windows_layer.ACTION_IDS == {"translate": 0x0A13, "show_translation": 0x0A14, "open_menu": 0x0A15}
    assert windows_layer.VK_INSERT == 0x2D and windows_layer.VK_DELETE == 0x2E and "SetWindowsHookEx" not in source
    for gone in ("SendInput", "keybd_event", "mouse_event", "SetCursorPos", "SendMessage"):
        assert gone not in source  # (nothing is sent to the viewer)
    assert set(re.findall(r"_user32\.PostMessageW\((\w+(?:\.\w+)?),", source)) == {"self.hwnd"}  # (to its own)
    monkeypatch.setattr(ui.window, "viewer_dpi", lambda hwnd: 96)
    app = fake_app(tmp_path, selected=SimpleNamespace(hwnd=1234), _see_memo=[])
    app._see_through.follow = lambda hwnd: None
    monkeypatch.setattr(ui, "present", lambda app: None)
    ui.tick(app)
    for name in ("HOTKEY", "HOTKEY_VK", "_hotkey", "HotKeys"):
        assert not hasattr(ui, name)
    assert [r.text for r in ui.left_rows(app) if r.name == "lettering"] == ["Show translation"]


def test_the_indicators_switch_is_kept_in_the_settings_file_for_the_next_starts(tmp_path):
    app = fake_app(tmp_path)
    assert Settings().see_through_indicators is True and ui.indicators_on(app)
    ui.flip_indicators(app)  # (View > Indicators)
    assert not ui.indicators_on(app)
    again = Settings.load(tmp_path / "taslation.toml")
    assert again.see_through_indicators is False
    ui.flip_indicators(app)
    assert Settings.load(tmp_path / "taslation.toml").see_through_indicators is True and app.said == []


def test_a_language_clicked_in_the_list_is_taken_at_once_and_the_one_in_force_changes_nothing(tmp_path):
    picked, asked = [], []
    app = fake_app(tmp_path, lang_shown=Var("English"), _target_picked=lambda: picked.append(app.lang_shown.get()),
                   _plan=lambda language: None)
    ui.take_language(app, "English")  # (the language in force: nothing happens)
    assert picked == [] and app.lang_shown.get() == "English"
    ui.take_language(app, "German")
    assert picked == ["German"]  # (at once: no wait, no other click needed)
    app._plan = lambda language: asked.append(language) or "offer"  # (its model not there: the offer's dialog)
    ui.take_language(app, "Korean")
    assert picked[-1] == "Korean" and asked == ["Korean"] and app._see_asked > 0  # (that dialog takes the keys)
    # the row: the language in force, by its name in the window's language, a plate that opens the list
    row = next(r for r in ui.left_rows(app) if r.name == "language")
    assert row.kind == "list" and row.text == "English"
    assert "language" in ui.PANE_ACTIONS and not any(k.startswith("language_") for k in ui.PANE_ACTIONS)
    assert not hasattr(ui, "LANGUAGE_SETTLE_MS") and not hasattr(ui, "_pick_language")


def test_the_left_pane_ends_with_the_groups_and_offers_no_way_to_taslations_window(tmp_path):
    from taslation.ui import groups

    app = fake_app(tmp_path)
    names = [r.name for r in ui.left_rows(app)]
    assert names[-7:] == [groups.row_name(n) for n in groups.NAMES] and "window" not in names
    # (File > Set the reading area by hand...: `groups.file_entries`)
    assert "area" not in names and "area" not in ui.PANE_ACTIONS
    assert "window" not in ui.PANE_ACTIONS and not hasattr(ui, "window_up") and not hasattr(ui, "aside")
    for gone in ("settings", "menu", "quit", "indicators", "add_area"):
        assert gone not in names and gone not in ui.PANE_ACTIONS


def test_the_pane_windows_are_layered_topmost_and_never_activated_the_right_one_click_through():
    import sys

    if sys.platform != "win32":
        pytest.skip("Windows only")
    import ctypes

    from taslation.capture import seethrough as window

    over = window.SeeThrough.start()
    assert over is not None
    try:
        user32 = ctypes.WinDLL("user32")
        user32.GetWindowLongW.restype = ctypes.c_long
        styles = {side: user32.GetWindowLongW(hwnd, -20) & 0xFFFFFFFF for side, hwnd in over.panes.items()}
        assert set(styles) == {"left", "right"}
        for style in styles.values():
            for flag in (window.WS_EX_LAYERED, window.WS_EX_NOACTIVATE, window.WS_EX_TOPMOST, window.WS_EX_TOOLWINDOW):
                assert style & flag
        assert styles["right"] & window.WS_EX_TRANSPARENT and not styles["left"] & window.WS_EX_TRANSPARENT
        assert over.own_windows() == {over.hwnd, *over.panes.values()}
        assert not any(user32.IsWindowVisible(h) for h in over.panes.values())  # (no viewer: nothing shows)
        picture = np.zeros((20, 30, 4), np.uint8)
        over.set_panes((picture, (10, 10, 40, 30)), None)
        over.set_panes((picture, (10, 10, 40, 30)), None)  # (the same: nothing to do)
        assert over._changed == 1 and over.take_clicks() == []
    finally:
        over.close()
    assert over.panes == {}


def test_a_panes_box_is_known_to_the_tools_only_while_it_shows():
    from taslation.capture import seethrough as window

    over = window.SeeThrough()
    assert over.pane_shown("left") is None
    over._pane_shown["left"] = (1, (100, 200), (150, 300))
    assert over.pane_shown("left") == (100, 200, 250, 500)


def test_a_press_on_the_viewer_s_sizing_border_hides_the_panes_until_the_release(monkeypatch):
    """A window that shrinks under a pane would leave it outside the window until the next look: the panes hide from
    the press on the sizing border on, and are placed again at the release."""
    needs_windows(SEE_THROUGH_CALLS)
    from taslation.capture import seethrough as window
    from taslation.capture import windows as w

    outer, bounds = (100, 100, 1316, 916), (107, 100, 1309, 909)  # (Windows' unseen border: 7 px left, right, below)
    assert window.on_sizing_border((1312, 500), outer, bounds, 4)  # (the right border)
    assert window.on_sizing_border((700, 912), outer, bounds, 4)  # (below)
    assert window.on_sizing_border((103, 912), outer, bounds, 4)  # (the corner)
    assert window.on_sizing_border((700, 102), outer, bounds, 4)  # (the band inside the top edge)
    assert not window.on_sizing_border((700, 500), outer, bounds, 4)  # (on the page)
    assert not window.on_sizing_border((1300, 500), outer, bounds, 4)  # (inside, near the right edge)
    assert not window.on_sizing_border((1400, 500), outer, bounds, 4)  # (off the window)
    assert not window.on_sizing_border(None, outer, bounds, 4)
    over = window.SeeThrough()
    monkeypatch.setattr(w, "window_rect", lambda hwnd: outer)
    monkeypatch.setattr(window, "_user32", SimpleNamespace(IsZoomed=lambda hwnd: False))
    assert not over._sizing_tick(5, (1312, 500), False, bounds)
    assert over._sizing_tick(5, (1312, 500), True, bounds)  # (pressed on the border)
    assert over._sizing_tick(5, (900, 500), True, bounds)  # (held: the edge goes with the pointer)
    over._geometry = ("as it was",)
    assert not over._sizing_tick(5, (900, 500), False, bounds) and over._geometry is None  # (let go: placed again)
    assert not over._sizing_tick(5, (700, 500), True, bounds)  # (pressed on the page)
    assert not over._sizing_tick(5, (1312, 500), True, bounds)  # (... and held onto the border: no sizing)
    over._sizing_tick(5, None, False, bounds)
    monkeypatch.setattr(window, "_user32", SimpleNamespace(IsZoomed=lambda hwnd: True))
    assert not over._sizing_tick(5, (1312, 500), True, bounds)  # (maximised: no border to size it by)


def test_any_change_of_the_viewer_s_place_or_size_hides_the_panes_at_once_until_it_rests():
    """A restore, a maximise, a snap or a move changes the viewer's window in one step, the button held or not: a pane
    left where it was would lie outside the window until a look placed it again. The panes hide at the change and
    come back once the window has kept its place and size for PANE_REST_S."""
    from taslation.capture import seethrough as window

    over = window.SeeThrough()
    hidden = []
    over._panes_hide = hidden.append
    restored = ((100, 100, 1200, 800), (93, 70, 1307, 907))  # (client x, y, w, h; frame bounds)
    maximised = ((0, 23, 1920, 1009), (0, 0, 1920, 1032))
    assert over._rect_tick(restored, 10.0) and not over.moving() and hidden == []  # (the first look: as it is)
    assert over._rect_tick(restored, 10.05)
    over._geometry = ("as it was",)
    assert not over._rect_tick(maximised, 10.1) and over.moving() and hidden == ["moving"]  # (in one step)
    assert not over._rect_tick(maximised, 10.3)  # (not at rest yet)
    assert not over._rect_tick(restored, 10.35) and hidden == ["moving", "moving"]  # (changed again: rest anew)
    assert not over._rect_tick(restored, 10.35 + window.PANE_REST_S - 0.01) and over._geometry == ("as it was",)
    assert over._rect_tick(restored, 10.35 + window.PANE_REST_S) and not over.moving()
    assert over._geometry is None  # (the look that finds it at rest places the panes again)
    assert [n["on"] for n in over.notes if n["ev"] == "moving"] == [1, 0]
    assert over.report_facts()["moving"] is False


def test_the_window_thread_s_own_hook_hides_the_panes_the_moment_the_viewer_moves(monkeypatch):
    """The viewer's moves come to the window thread by its own hook (not by way of the Tk thread, which may be busy):
    only the viewer's window itself counts, not its cursor, caret or other objects, nor another window."""
    from taslation.capture import seethrough as window
    from taslation.capture import windows as w

    over = window.SeeThrough()
    over._viewer = 5
    hidden = []
    over._panes_hide = hidden.append
    place = {"client": (100, 100, 1200, 800)}
    monkeypatch.setattr(w, "_client_box", lambda hwnd: place["client"])
    monkeypatch.setattr(w, "_frame_bounds", lambda hwnd: (93, 70, 1307, 907))
    over._viewer_moved(0, w.EVENT_OBJECT_LOCATIONCHANGE, 5, w.OBJID_WINDOW, w.CHILDID_SELF, 0, 0)
    assert hidden == [] and over._wake.is_set()  # (the first: as it is; a look follows)
    place["client"] = (300, 100, 1200, 800)
    for hwnd, obj in ((6, w.OBJID_WINDOW), (5, -9), (5, -8)):  # (another window, the cursor, the caret)
        over._viewer_moved(0, w.EVENT_OBJECT_LOCATIONCHANGE, hwnd, obj, w.CHILDID_SELF, 0, 0)
    assert hidden == []
    over._viewer_moved(0, w.EVENT_OBJECT_LOCATIONCHANGE, 5, w.OBJID_WINDOW, w.CHILDID_SELF, 0, 0)
    assert hidden == ["moving"] and over.moving()
    monkeypatch.setattr(w, "_client_box", lambda hwnd: 1 / 0)
    over._viewer_moved(0, w.EVENT_OBJECT_LOCATIONCHANGE, 5, w.OBJID_WINDOW, w.CHILDID_SELF, 0, 0)  # (never raises)


def test_the_hook_hears_a_move_while_the_window_thread_waits():
    """On Windows, with the real thread: a hidden window of the window's own (never shown) followed as the viewer and
    moved off the screen twice - the thread's hook is set at its look and tells the second move at once."""
    import ctypes
    import sys
    import time

    if sys.platform != "win32":
        pytest.skip("Windows only")
    from taslation.capture import seethrough as window

    over = window.SeeThrough.start()
    assert over is not None
    user32 = ctypes.WinDLL("user32")
    user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_int] * 4 + [ctypes.c_uint]

    def noted(kind, deadline=2.0):
        end = time.monotonic() + deadline
        while time.monotonic() < end:
            if any(n["ev"] == kind for n in list(over.notes)):
                return True
            time.sleep(0.01)
        return False

    try:
        target = over.panes["right"]
        over.follow(target)
        assert noted("move_hook") and over._move_hook[1]
        flags = 0x0001 | 0x0004 | 0x0010  # (SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE: hidden, never activated)
        user32.SetWindowPos(target, None, -30000, -30000, 0, 0, flags)
        end = time.monotonic() + 2.0
        while over._rect is None and time.monotonic() < end:  # (the first move heard: the place as it is)
            time.sleep(0.01)
        assert over._rect is not None and not over.moving()
        user32.SetWindowPos(target, None, -29000, -30000, 0, 0, flags)
        assert noted("moving") and over.moving()
    finally:
        over.close()
    assert over._move_hook[1] == 0  # (let go of with the thread)


def test_shown_again_or_moved_the_windows_go_under_an_open_menu_of_this_process_never_above_it(monkeypatch):
    import inspect
    import os

    from taslation.capture import seethrough as window

    if not window.IS_WINDOWS:
        pytest.skip("Windows only")
    me = os.getpid()
    menus = [(41, me + 1, True), (42, me, False), (43, me, True), (44, me, True)]  # (top first: a submenu over its
    # menu; another program's menu above them, a hidden one of this process's)
    calls = []

    def find(parent, after, cls, title):
        assert parent is None and cls == window.MENU_CLASS and title is None
        order = [m[0] for m in menus]
        i = 0 if after is None else order.index(after) + 1
        return order[i] if i < len(order) else None

    def owner(hwnd, pid):
        pid._obj.value = next(m[1] for m in menus if m[0] == hwnd)
        return 1

    monkeypatch.setattr(window, "_user32", SimpleNamespace(
        FindWindowExW=find, GetWindowThreadProcessId=owner,
        IsWindowVisible=lambda hwnd: next(m[2] for m in menus if m[0] == hwnd),
        SetWindowPos=lambda *a: calls.append(a) or 1))
    assert window.own_menu() == 44  # (the lowest of this process's on the screen)
    window._raise(5)
    window._raise(6, (100, 200))
    flags = window.SWP_NOSIZE | window.SWP_NOACTIVATE
    assert calls == [(5, 44, 0, 0, 0, 0, flags | window.SWP_NOMOVE), (6, 44, 100, 200, 0, 0, flags)]
    menus[:] = [(41, me + 1, True)]  # (the menu ended: the top of the topmost windows again)
    calls.clear()
    window._raise(5)
    assert window.own_menu() == 0 and calls == [(5, window.HWND_TOPMOST, 0, 0, 0, 0, flags | window.SWP_NOMOVE)]
    # the lettering's window and both panes come into the order only through `_raise`
    assert inspect.getsource(window).count("_user32.SetWindowPos(") == 1


def test_the_lettering_shown_again_goes_under_the_panes_on_show(monkeypatch):
    """While editing the lettering's window takes the mouse over the whole page: shown again (Show translation switched
    back on, say), it goes to the top of the topmost windows and the panes on show are put back over it, so that
    their controls still take a click (`SeeThrough._raise_under_panes`; a pane hidden is left as it is)."""
    import inspect

    from taslation.capture import seethrough as window

    raised = []
    monkeypatch.setattr(window, "_raise", lambda hwnd, at=None: raised.append(hwnd))
    shown = SimpleNamespace(hwnd=5, panes={"left": 6, "right": 7},
                            _pane_shown={"left": (1, (40, 80), (180, 400)), "right": None})
    window.SeeThrough._raise_under_panes(shown)
    assert raised == [5, 6]
    shown._pane_shown["right"] = (2, (1400, 80), (200, 700))
    raised.clear()
    window.SeeThrough._raise_under_panes(shown)
    assert raised == [5, 6, 7]
    assert "self._put(" in inspect.getsource(window.SeeThrough._draw)  # (Windows' drawing: shown, then raised)
    assert "self._raise_under_panes()" in inspect.getsource(window.SeeThrough._put)


def test_the_pane_settings_entry_is_known_to_the_settings_file():
    assert "see_through_indicators" in config.setting_names()


# ------------------------------------------------------------------ the shown words: no key or place that is gone
# what the former window had and the one mode has not, as the English texts named it
GONE = ("To list", "Viewer list", "Page menu", "Translator role", "Series field", "toolbar", "tool bar", "menu bar",
        "menubar", "TASlation's window", "TASlation window", "full screen", '"Translate again"',
        "Translate again applies", "Translate again taken back", "Translate again made again")
F_KEY = re.compile(r"(?<![A-Za-z0-9])F(?:1[0-2]|[1-9])(?![0-9])")
ESC = re.compile(r"(?<![A-Za-z])(?:Esc|Échap)(?![A-Za-z])")


def _shown_texts():
    """(language, English key, text) of every string the window and its messages can show, English included."""
    from taslation import i18n, messages
    from taslation.message_texts import LANGUAGES, catalog

    keys = set().union(*(set(c) for c in i18n.CATALOGS.values()))
    for key in keys:
        yield "en", key, key
        for language, cat in i18n.CATALOGS.items():
            if key in cat:
                yield language, key, cat[key]
    for code, template in messages.TEMPLATES.items():
        yield "en", template, template
        for language in LANGUAGES:
            text = catalog(language).get(code)
            if text:
                yield language, template, text
    for code, template in messages.TEMPLATES_ELSEWHERE.items():  # (Linux and macOS: `taslation.systemtexts`)
        yield "en", template, template
        for language in LANGUAGES:
            yield language, template, catalog(language, "linux")[code]


def test_no_shown_word_names_a_key_or_a_place_of_the_former_window():
    """In every language: no F key but the viewer's own reload key ("F5 in a browser": a key of the viewer's) and the
    keys a key on the page may be (`shortcuts`: the reason a key is refused names them), each translation naming the
    English's F keys and no other; no Esc but where the English names it too (inside the area editor and the dialogs,
    a key's own name); and no English text names the former window's lists, menus, role or bars (the one mode has the
    panes and the menus of the groups)."""
    from taslation.ui import constants, shortcuts

    named = {constants.VIEWER_BLACK, shortcuts.REASONS["viewer"][1]}
    seen = 0
    for language, english, text in _shown_texts():
        seen += 1
        if english in named:
            assert sorted(F_KEY.findall(text)) == sorted(F_KEY.findall(english)), (language, english[:60], text)
        else:
            assert not F_KEY.search(text), (language, english[:60], text)
        if not ESC.search(english):
            assert not ESC.search(text), (language, english[:60], text)
        if language == "en":
            assert not any(gone in text for gone in GONE), text
    assert seen > 15000  # (every language's catalogs were looked at)
    assert "(F5 in a browser)" in constants.VIEWER_BLACK  # (the viewer's key stays named)


# ------------------------------------------------------------------ the patch under the pointer
def test_the_patch_under_the_pointer_is_found_with_a_margin_and_kept_a_little_farther():
    boxes = [(100, 100, 200, 160), (230, 100, 300, 160)]
    grow, keep = 4, 10
    assert st.hovered(boxes, (150, 130), None, grow, keep) == 0
    assert st.hovered(boxes, (203, 130), None, grow, keep) == 0  # (within the margin: 4 px right of its last column)
    assert st.hovered(boxes, (204, 130), None, grow, keep) is None
    assert st.hovered(boxes, (208, 130), boxes[0], grow, keep) == 0  # (once on it: kept up to 10 px off)
    assert st.hovered(boxes, (209, 130), boxes[0], grow, keep) == 0
    assert st.hovered(boxes, (210, 130), boxes[0], grow, keep) is None
    assert st.hovered(boxes, (228, 130), boxes[0], grow, keep) == 1  # (beyond: the next one's margin)
    assert st.hovered(boxes, (50, 50), None, grow, keep) is None
    # the page lettered again, its box a little other: the same bubble stays hidden
    again = [(101, 99, 201, 161), boxes[1]]
    assert st.hovered(again, (206, 130), boxes[0], grow, keep) == 0


class FakeSet:
    def __init__(self, boxes):
        self.serial = 7
        self.key = 5
        self.patches = [SimpleNamespace(box=b) for b in boxes]


def watching(monkeypatch, pointer):
    """A see-through window (not started: no window, no thread) whose draws and hides are only noted, and whose
    reading of the pointer is the test's."""
    from taslation.capture import seethrough as window

    over = window.SeeThrough()
    drawn = []
    monkeypatch.setattr(over, "_draw", lambda chosen, shown, origin, size, *a: (
        drawn.append(("show", shown)), setattr(over, "_shown", (chosen.serial, shown, origin, size))))
    monkeypatch.setattr(over, "_hide", lambda why, *a, **k: (
        drawn.append(("hide", why)), setattr(over, "_shown", None)))
    over._pointer = pointer
    return over, drawn


def test_the_patch_under_the_pointer_is_left_out_and_back_once_it_has_gone_the_others_stay(monkeypatch):
    origin = (500, 300)
    chosen = FakeSet([(100, 100, 200, 160), (300, 100, 380, 160), (100, 400, 200, 460)])
    over, drawn = watching(monkeypatch, (origin[0] + 150, origin[1] + 130))
    look = (chosen, (0, 1, 2), st.Seen(), 1, 0.0, origin, (900, 800), True)
    over._show_look(*look)
    assert drawn[-1] == ("show", (1, 2)) and over.counts["hovers"] == 1
    over._pointer = (origin[0] + 207, origin[1] + 130)  # (off its edge, within the farther margin: still out)
    over._show_look(*look)
    assert over._shown[1] == (1, 2)
    over._pointer = (origin[0] + 260, origin[1] + 130)  # (gone from it: back)
    over._show_look(*look)
    assert drawn[-1] == ("show", (0, 1, 2)) and [n["on"] for n in over.notes if n["ev"] == "hover"] == [1, 0]
    over._pointer = None  # (no pointer to be told of)
    over._show_look(*look)
    assert over._shown[1] == (0, 1, 2)
    # a patch alone under the pointer: nothing shows while it is there
    over._pointer = (origin[0] + 150, origin[1] + 130)
    over._show_look(FakeSet([(100, 100, 200, 160)]), (0,), st.Seen(), 1, 0.0, origin, (900, 800), True)
    assert drawn[-1] == ("hide", "hover")


def test_over_a_pane_or_a_window_above_the_viewer_the_pointer_leaves_the_patches_as_they_are(monkeypatch):
    origin = (500, 300)
    chosen = FakeSet([(100, 100, 200, 160), (300, 100, 380, 160)])
    point = (origin[0] + 150, origin[1] + 130)
    over, drawn = watching(monkeypatch, point)
    over._pane_shown["left"] = (1, (point[0] - 20, point[1] - 20), (60, 60))  # (a pane over that place)
    look = (chosen, (0, 1), st.Seen(), 1, 0.0, origin, (900, 800), True)
    over._show_look(*look)
    assert drawn[-1] == ("show", (0, 1))
    over._pane_shown["left"] = None
    over._covers = [(point[0] - 5, point[1] - 5, point[0] + 5, point[1] + 5)]  # (another window over the viewer)
    over._show_look(*look)
    assert over._shown[1] == (0, 1) and over.counts["hovers"] == 0
    over._covers = []
    over._show_look(*look)
    assert over._shown[1] == (1,)


def test_the_window_reads_the_pointer_only_and_the_sizes_go_with_the_dpi(monkeypatch):
    import inspect

    from taslation.capture import seethrough as window

    source = inspect.getsource(window)
    assert "GetCursorPos" in source and "SetCursorPos" not in source and "SetWindowsHookEx" not in source
    assert "SendInput" not in source and "mouse_event" not in source
    assert st.scaled(window.HOVER_IN_PX, 144) == 6 and st.scaled(window.HOVER_OUT_PX, 144) == 15
    assert window.HOVER_OUT_PX > window.HOVER_IN_PX


# ------------------------------------------------------------------ since when and why a pane is hidden (`PaneWatch`)
OVERLAY = {"class": "OverlayClass", "box": (1650, 150, 1950, 650), "topmost": True, "layered": True,
           "noactivate": True, "tool": True, "alpha": 0, "per_pixel": False, "colour_key": False,
           "program": "overlay.exe"}
OTHER = {**OVERLAY, "class": "OtherClass", "box": (0, 0, 300, 300), "topmost": False, "layered": False,
         "noactivate": False, "tool": False, "alpha": None, "program": "other.exe"}


def _said(caplog, start="see-through: the "):
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith(start)]


def test_the_record_of_a_pane_hidden_logs_a_line_at_each_change_alone_with_its_times(caplog):
    """`PaneWatch`: a line when a pane is hidden, hidden for another reason or by other windows over the viewer, and
    when it shows again (how long it was hidden, by reason; its first show since the viewer was chosen) - never one
    for a look that finds it as it was; the windows' facts are asked for at a change only. Its figures for the report
    (since the viewer was chosen) and the analysis log (the session's, only growing)."""
    from taslation.capture import seethrough as window

    caplog.set_level("INFO", logger=window.log.name)
    watch = window.PaneWatch(now=9.0)
    answers = [[OVERLAY], [OVERLAY, OTHER]]
    asked = []

    def covers():
        asked.append(1)
        return answers.pop(0)

    assert watch.hidden("left", "no_viewer", now=9.0) and _said(caplog)[-1].endswith("(no viewer chosen yet)")
    watch.chosen(now=10.0)
    assert watch.hidden("left", "no_ground", now=10.0)
    for t in (10.05, 10.1, 10.15):  # (every look finds it so: no line)
        assert not watch.hidden("left", "no_ground", now=t)
    assert watch.hidden("left", "covered", (77,), covers, now=10.3)
    assert not watch.hidden("left", "covered", (77,), covers, now=10.35)
    assert watch.hidden("left", "covered", (77, 78), covers, now=10.4)  # (another window as well: a change)
    assert asked == [1, 1] and answers == []  # (the windows' facts read at the changes alone)
    assert watch.shown("left", now=10.5) and not watch.shown("left", now=10.55)
    assert watch.hidden("left", "beyond", now=11.0) and not watch.hidden("left", "beyond", now=11.1)
    assert watch.shown("left", now=11.2)
    lines = _said(caplog, "see-through: the left pane")
    assert lines[1:] == [
        "see-through: the left pane still hidden, now no_ground, after 0 ms no_viewer (0 ms after the viewer was "
        "chosen)",
        "see-through: the left pane still hidden, now covered, after 300 ms no_ground (300 ms after the viewer was "
        "chosen); 1 window(s) over the viewer meet it: " + window.describe_cover(OVERLAY),
        "see-through: the left pane still hidden, now covered, after 100 ms covered (400 ms after the viewer was "
        "chosen); 2 window(s) over the viewer meet it: " + window.describe_cover(OVERLAY) + " | "
        + window.describe_cover(OTHER),
        "see-through: the left pane shown after 1500 ms hidden (no_viewer 1000 ms, no_ground 300 ms, covered 200 ms); "
        "its first show since the viewer was chosen, 500 ms after it",
        "see-through: the left pane hidden: beyond (1000 ms after the viewer was chosen)",
        "see-through: the left pane shown after 200 ms hidden (beyond 200 ms)"]
    assert window.describe_cover(OVERLAY) == (
        "class OverlayClass; box 1650,150,1950,650; topmost yes; layered yes (alpha 0); no-activate yes; "
        "tool window yes; program overlay.exe")
    assert "layered no;" in window.describe_cover(OTHER)
    assert "(per-pixel alpha, not readable)" in window.describe_cover({**OVERLAY, "per_pixel": True, "alpha": None})
    # the lettering: patches left out under a window over the viewer, and back
    assert watch.hidden("lettering", "covered", (77,), lambda: [OVERLAY], now=12.0)
    assert not watch.hidden("lettering", "covered", (77,), lambda: 1 / 0, now=12.1)
    assert watch.shown("lettering", now=12.4) and not watch.shown("lettering", now=12.5)
    assert _said(caplog, "see-through: the lettering") == [
        "see-through: the lettering: patches left out under a window over the viewer (2000 ms after the viewer was "
        "chosen); 1 window(s) over the viewer meet it: " + window.describe_cover(OVERLAY),
        "see-through: the lettering: no patch left out under a window over the viewer any more, after 400 ms"]
    facts = watch.facts(now=13.2)
    left, right = facts["left"], facts["right"]
    assert facts["chosen_s"] == pytest.approx(3.2) and facts["unlogged"] == 0
    assert left["shown"] and left["reason"] == "" and left["hidden_s"] is None and left["changes"] == 7
    assert left["first_shown_s"] == pytest.approx(0.5) and left["covers"] == (OVERLAY, OTHER)
    # (the newest windows over it, and how long they did it: from the change to them to the show)
    assert left["cover_for_s"] == pytest.approx(0.1) and left["cover_ago_s"] == pytest.approx(2.7)
    assert left["since_chosen"] == pytest.approx({"no_ground": 0.3, "covered": 0.2, "beyond": 0.2})
    assert not right["shown"] and right["reason"] == "start" and right["first_shown_s"] is None
    assert right["since_chosen"] == pytest.approx({"start": 3.2}) and right["changes"] == 0
    assert watch.counters(now=13.2) == {"left.hidden_ms.no_viewer": 1000, "left.hidden_ms.no_ground": 300,
                                        "left.hidden_ms.covered": 200, "left.hidden_ms.beyond": 200,
                                        "left.first_shown_ms": 500, "right.hidden_ms.start": 4200,
                                        "right.first_shown_ms": 0}
    # a viewer chosen again: its times from there; the first shows of the session added up
    watch.chosen(now=20.0)
    assert watch.facts(now=20.0)["left"]["first_shown_s"] == 0.0  # (on show as it was chosen: shown at once)
    watch.shown("right", now=20.75)
    assert watch.counters(now=21.0)["right.first_shown_ms"] == 750
    assert watch.facts(now=21.0)["right"]["since_chosen"] == pytest.approx({"start": 0.75})


def test_the_record_s_log_lines_stop_at_their_cap_and_the_later_changes_are_counted(caplog, monkeypatch):
    from taslation.capture import seethrough as window

    caplog.set_level("INFO", logger=window.log.name)
    monkeypatch.setattr(window, "PANE_LOG_LINES", 4)
    watch = window.PaneWatch(now=0.0)
    for n in range(10):
        if n % 2:
            watch.shown("right", now=float(n))
        else:
            watch.hidden("right", "moving", now=float(n))
    said = [r.getMessage() for r in caplog.records if r.getMessage().startswith("see-through:")]
    assert len(said) == 5 and said[-1].startswith("see-through: 4 changes of the side panes logged")
    assert watch.facts(now=10.0)["unlogged"] == 6 and watch.facts(now=10.0)["right"]["changes"] == 10


def overlaid(monkeypatch, titles):
    """A see-through window over the viewer (window 5, of the process 4000002) whose pane windows are 11 and 12 and
    whose Windows calls are the test's: 77, a layered topmost window of another program over the viewer ("overlay.exe",
    alpha 0), 78 a window of the viewer's own process, 79 one drawn with UpdateLayeredWindow (its alpha not
    readable). Every window has a title, which a call for it would give (*titles* notes each call: none must come)."""
    needs_windows(SEE_THROUGH_CALLS)
    from taslation.capture import seethrough as window
    from taslation.capture import wgc
    from taslation.capture import windows as cw

    pids = {5: 4000002, 77: 4000001, 78: 4000002, 79: 4000003}
    classes = {5: "ViewerOwnClass", 77: "OverlayClass", 78: "ViewerOwnClass", 79: "PictureClass"}
    styles = {77: window.WS_EX_LAYERED | window.WS_EX_TOPMOST | window.WS_EX_NOACTIVATE | window.WS_EX_TOOLWINDOW,
              78: 0, 79: window.WS_EX_LAYERED | window.WS_EX_TOPMOST}

    def class_name(hwnd, buffer, size):
        buffer.value = classes[hwnd]
        return len(classes[hwnd])

    def owner(hwnd, pid):
        pid._obj.value = pids[hwnd]
        return 1

    def attributes(hwnd, key, alpha, flags):
        if hwnd == 79:
            return 0  # (UpdateLayeredWindow's: no attributes to read)
        alpha._obj.value, flags._obj.value = 0, window.LWA_ALPHA
        return 1

    def title(hwnd, buffer, size):
        titles.append(hwnd)
        buffer.value = "MARKTITLE"
        return 9

    monkeypatch.setattr(window, "IS_WINDOWS", True)
    monkeypatch.setattr(window, "_user32", SimpleNamespace(
        IsWindow=lambda h: 1, IsIconic=lambda h: 0, IsWindowVisible=lambda h: 1, ShowWindow=lambda h, c: 1,
        GetClassNameW=class_name, GetWindowThreadProcessId=owner, GetLayeredWindowAttributes=attributes,
        GetWindowLongW=lambda h, index: styles.get(h, 0), GetWindowTextW=title, InternalGetWindowText=title,
        GetWindowTextLengthW=lambda h: titles.append(h) or 9))
    monkeypatch.setattr(cw, "program_name", lambda pid: {4000001: "overlay.exe", 4000003: "picture.exe"}.get(pid, ""))
    monkeypatch.setattr(cw, "_is_cloaked", lambda h: False)
    monkeypatch.setattr(cw, "_client_box", lambda h: (1600, 100, 1000, 800))
    monkeypatch.setattr(cw, "_frame_bounds", lambda h: (1600, 100, 2600, 900))
    monkeypatch.setattr(window.wgc, "peek", lambda h: wgc.Frame(np.zeros((800, 1000, 4), np.uint8), 1))
    above = {"windows": []}  # (hwnd, screen box) of each window over the viewer, as `cover_rects` finds them

    def cover_rects(viewer, client, own=0, hwnds=None):
        found = [(h, box) for h, box in above["windows"] if window._meets(box, client)]
        if hwnds is not None:
            hwnds.extend(h for h, _box in found)
        return [box for _h, box in found]

    for name, value in (("cursor_pos", lambda: None), ("button_down", lambda: False), ("cover_rects", cover_rects),
                        ("viewer_dpi", lambda h: st.BASE_DPI), ("_raise", lambda hwnd, at=None: None),
                        ("_layered", lambda *a: True), ("_free_dib", lambda dib: None),
                        ("_make_dib", lambda size: (1, 2, 3, np.zeros((size[1], size[0], 4), np.uint8)))):
        monkeypatch.setattr(window, name, value)
    over = window.SeeThrough()
    for name in ("_key_tick", "_edit_take", "_hook_moves", "_pane_presses", "_right_plates", "_edit_held", "_draw",
                 "_hide"):
        setattr(over, name, lambda *a, **k: None)
    over._rect_tick = lambda *a: True
    over._sizing_tick = lambda *a: False
    over.panes = {"left": 11, "right": 12}
    return over, above


def test_a_pane_hidden_by_a_window_over_the_viewer_is_logged_with_its_class_and_program_never_its_title(
        monkeypatch, caplog):
    """The window thread's looks (`SeeThrough._step`, fakes of Windows' calls): the panes asked for none are recorded
    with the Tk thread's reason (`set_pane_why`), the times from the viewer's choice (`follow`); a pane a window over
    the viewer meets is logged with that window's class, box, styles, alpha and program - a window of the viewer's
    own process names neither (NOT_NAMED) - and shown again with how long it was hidden. No title is ever asked for:
    none is in the log, the report's facts, the report or the analysis log's figures."""
    from taslation.capture import seethrough as window
    from taslation.ui import report

    caplog.set_level("INFO", logger=window.log.name)
    titles = []
    over, above = overlaid(monkeypatch, titles)
    over.follow(5)
    over.set_pane_why("no_ground", "no_ground")
    over._step()
    record = over.pane_watch
    assert record.chosen_at == over._viewer_at and record.chosen_at is not None
    assert {side: record.items[side].reason for side in ("left", "right")} == {"left": "no_ground",
                                                                               "right": "no_ground"}
    # the left pane asked for, a layered topmost window of another program over its place
    picture = np.zeros((400, 200, 4), np.uint8)
    above["windows"] = [(77, (1650, 150, 1950, 650))]
    over.set_pane_why("", "switched_off")
    over.set_panes((picture, (40, 80, 240, 480)), None)
    over._covers_at = -1e9  # (the windows over the viewer looked for at this look: COVER_S has not passed)
    over._step()
    assert record.items["left"].reason == "covered" and record.items["right"].reason == "switched_off"
    covered = next(line for line in _said(caplog, "see-through: the left pane") if "covered" in line)
    assert covered.startswith("see-through: the left pane still hidden, now covered, after ")
    assert covered.endswith("; 1 window(s) over the viewer meet it: class OverlayClass; box 1650,150,1950,650; "
                            "topmost yes; layered yes (alpha 0); no-activate yes; tool window yes; program overlay.exe")
    assert over._cover_hwnds == [77]
    count = len(caplog.records)
    over._covers_at = -1e9  # (a full look again, nothing changed: no line)
    over._step()
    assert len(caplog.records) == count
    # a window of the viewer's own process over it instead, and one drawn with UpdateLayeredWindow
    above["windows"] = [(78, (1630, 160, 1700, 400)), (79, (1700, 400, 1800, 500))]
    over._covers_at = -1e9
    over._step()
    line = _said(caplog, "see-through: the left pane")[-1]
    assert "2 window(s) over the viewer meet it: class the viewer (not named); box 1630,160,1700,400; topmost no; " \
           "layered no; no-activate no; tool window no; program the viewer (not named) | class PictureClass;" in line
    assert "layered yes (per-pixel alpha, not readable)" in line and line.endswith("program picture.exe")
    # nothing over it any more: shown, how long it was hidden and why, its first show since the viewer was chosen
    above["windows"] = []
    over._covers_at = -1e9
    over._step()
    assert over.pane_shown("left") == (1640, 180, 1840, 580)
    shown_line = _said(caplog, "see-through: the left pane")[-1]
    assert re.fullmatch(r"see-through: the left pane shown after \d+ ms hidden \(.*covered \d+ ms.*\); its first "
                        r"show since the viewer was chosen, \d+ ms after it", shown_line), shown_line
    facts = over.report_facts()
    assert facts["pane_record"]["left"]["shown"] and facts["pane_record"]["right"]["reason"] == "switched_off"
    text = "\n".join(report.panes_lines(SimpleNamespace(_see_through=over, _see_ground=None)))
    assert "pane_cover = left 1 (" in text and "class the viewer (not named)" in text
    assert "right = hidden: Indicators off (switched_off) for " in text
    counters = over.pane_watch.counters()
    assert counters["left.hidden_ms.covered"] >= 0 and "right.hidden_ms.switched_off" in counters
    everything = "\n".join([caplog.text, repr(facts), text, repr(counters), repr(over.notes)])
    assert titles == [] and "MARKTITLE" not in everything and "ViewerOwnClass" not in everything
    import inspect

    source = inspect.getsource(window.cover_facts) + inspect.getsource(window.PaneWatch)
    assert "GetWindowText" not in source and "InternalGetWindowText" not in source


def test_the_lettering_left_out_under_a_window_over_the_viewer_is_recorded_with_that_window(monkeypatch, caplog):
    from taslation.capture import seethrough as window

    caplog.set_level("INFO", logger=window.log.name)
    over, _above = overlaid(monkeypatch, [])
    over._viewer = 5
    origin = (1600, 100)
    chosen = FakeSet([(100, 100, 200, 160), (300, 100, 380, 160)])
    over._covers, over._cover_hwnds = [(1650, 150, 1950, 650), (0, 0, 300, 300)], [77, 78]
    over._watch_lettering(chosen, (0, 1), (1,), origin)  # (the first patch, under 77, left out)
    over._watch_lettering(chosen, (0, 1), (1,), origin)
    over._watch_lettering(chosen, (0, 1), (0, 1), origin)
    over._watch_lettering(None, (), (), origin)
    lines = _said(caplog, "see-through: the lettering")
    assert len(lines) == 2 and "1 window(s) over the viewer meet it: class OverlayClass;" in lines[0]
    assert lines[1].startswith("see-through: the lettering: no patch left out under a window over the viewer any more")
    assert over.pane_watch.facts()["lettering"]["covers"][0]["program"] == "overlay.exe"
    assert "lettering.hidden_ms.covered" not in over.pane_watch.counters()  # (the side panes' figures alone)
    over._cover_hwnds = []  # (handles not known: the windows' boxes alone)
    assert over._covering([(1700, 200, 1710, 210)]) == ((0, (1650, 150, 1950, 650)),)
    assert window.cover_facts(0, (1, 2, 3, 4))["class"] == "?"


def test_a_fault_of_the_record_never_changes_what_shows(monkeypatch):
    from taslation.capture import seethrough as window

    over, _above = overlaid(monkeypatch, [])
    over._pane_shown["left"] = (1, (1640, 180), (200, 400))
    monkeypatch.setattr(over.pane_watch, "hidden", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(over.pane_watch, "shown", lambda *a, **k: 1 / 0)
    over._pane_hide("left", "moving")
    assert over._pane_shown["left"] is None and over.counts["pane_hides"] == 1  # (hidden all the same)
    over._pane_draw("left", 11, 1, np.zeros((400, 200, 4), np.uint8), (1640, 180))
    assert over.pane_shown("left") == (1640, 180, 1840, 580)  # (and shown again)
    assert [n["why"] for n in over.notes if n["ev"] == "watch_error"] == ["ZeroDivisionError"] * 2


def test_panes_tick_tells_the_see_through_window_why_it_asks_for_no_pane_before_it_hands_them(tmp_path, monkeypatch):
    """(`ui.seethrough._pane_why`) The Tk thread's reason for a pane it asks for none - no frame yet, no page at rest
    on a flat ground, Indicators off, no room, its place over the page on show (with no page box), part of it off
    the monitors -, told before the panes (`set_pane_why`) for the window's record; "" for one asked for."""
    order = []

    class TellingOver(FakeOver):
        origin = None

        def set_pane_why(self, left, right):
            order.append(("why", left, right))

        def set_panes(self, left, right):
            order.append(("panes", left is not None, right is not None))
            super().set_panes(left, right)

        def client_origin(self):
            return self.origin

    app = fake_app(tmp_path, _see_through=TellingOver(), _see_ground=None, _see_frame_seen=None)
    ui.panes_tick(app)
    app._see_frame_seen = (FRAME, (0, 0, FRAME[0], FRAME[1]))
    ui.panes_tick(app)
    assert order == [("why", "no_frame_yet", "no_frame_yet"), ("panes", False, False),
                     ("why", "no_ground", "no_ground"), ("panes", False, False)]
    app._see_ground = (FRAME, SPREAD, BAND, (20, 20, 20), (0, FRAME[0]))
    order.clear()
    ui.panes_tick(app)
    assert order == [("why", "", ""), ("panes", True, True)]
    app.settings.see_through_indicators = False
    ui.panes_tick(app)
    assert order[-2:] == [("why", "", "switched_off"), ("panes", True, False)]
    app.settings.see_through_indicators = True
    on_show(app, None)  # (the frame on show has no page box: both hidden, `_clear_of_page`)
    ui.panes_tick(app)
    assert order[-2] == ("why", "no_box", "no_box")
    on_show(app, (60, 0, FRAME[0] - 60, FRAME[1]))  # (a page wider than any room, even cut)
    ui.panes_tick(app)
    assert order[-2] == ("why", "no_room", "no_room")
    on_show(app, SPREAD)
    app._see_through.origin = (-30000, -30000)  # (the viewer dragged off the monitors)
    monkeypatch.setattr(ui.window, "IS_WINDOWS", True)
    monkeypatch.setattr("taslation.ui.layout.monitor_at", lambda x, y: None)
    ui.panes_tick(app)
    assert order[-2] == ("why", "off_monitors", "off_monitors")
    plain = fake_app(tmp_path)  # (a window that takes no reason: the panes as ever)
    ui.panes_tick(plain)
    assert plain._see_through.handed[-1][0] is not None


def test_the_analysis_log_s_window_line_has_each_pane_s_ms_hidden_by_why_and_its_first_show(tmp_path):
    from taslation import analysis
    from taslation.capture import seethrough as window
    from taslation.ui import measure

    watch = window.PaneWatch(now=0.0)
    clock = [0.0]
    over = SimpleNamespace(counts={}, pane_watch=SimpleNamespace(counters=lambda: watch.counters(now=clock[0])))
    app = SimpleNamespace(settings=Settings(state_dir=tmp_path / "state"), last_result=None, _see_through=over,
                          selected=None)
    analysis.start(tmp_path / "log", "on")
    measure.start(app)
    watch.chosen(now=1.0)
    watch.hidden("left", "no_ground", now=1.0)
    watch.shown("left", now=1.25)
    watch.hidden("right", "covered", (77,), lambda: [OVERLAY], now=1.0)
    clock[0] = 2.0
    line = measure.ui_line(app)
    assert line["panes"] == {"left.hidden_ms.start": 1000, "left.hidden_ms.no_ground": 250,
                             "left.first_shown_ms": 250, "right.hidden_ms.start": 1000,
                             "right.hidden_ms.covered": 1000}
    clock[0] = 2.5
    assert measure.ui_line(app)["panes"] == {"right.hidden_ms.covered": 500}  # (the spell under way, grown)
    assert measure.ui_line(app)["panes"] == {}  # (nothing new: nothing said twice)
    summary = analysis.summary_lines(analysis.records())
    assert ("panes hidden: none; ms: left.first_shown_ms 250, left.hidden_ms.no_ground 250, left.hidden_ms.start "
            "1000, right.hidden_ms.covered 1500, right.hidden_ms.start 1000") in summary
    text = (tmp_path / "log" / analysis.FILE_NAME).read_text("utf-8")
    assert "OverlayClass" not in text and "overlay.exe" not in text  # (numbers and the program's codes alone)
