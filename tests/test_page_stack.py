"""The right pane's column of the pages of this sitting (`panes.draw_stack`, `ui.seethrough.stack_row`,
`ui.side_model`): a page's small picture (`frames.page_thumb`), what the backlog tells of its pages (their order of
work, their pictures, their lines done), the states the column shows over a made-up run of turns (the page on show
working, its ring by quarters; the pages behind paused, then in their order, translated one at a time, the next read
beside one where it is; then done, every page staying), its layout, its fit to the room (smaller alike, then
scrolling: a scrollbar, only the pages in view drawn), its drawing, its words in every window language, and the rule
of the pictures: made from the capture the program holds, in memory only, never in a saved file or a log. No
window: the window's part is a model and a picture."""
from __future__ import annotations

import logging
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from helpers import EN_TEXTS
from PIL import Image, ImageDraw
from test_backlog import Turning, _confirmed, _drain, _events, _job, _pipeline

from taslation import frames
from taslation import i18n
from taslation import panes as pn
from taslation.backlog import Backlog
from taslation.frames import THUMB_H, THUMB_W, Thumb, page_thumb
from taslation.translate import DictTranslator
from taslation.ui import seethrough
from taslation.ui.side import SideState
from taslation.ui.side_model import SideModel


@pytest.fixture
def english():
    before = i18n.current()
    i18n.set_language("en")
    yield
    i18n.set_language(before)


def solid(colour, size=(60, 84)) -> Thumb:
    return Thumb(size[0], size[1], bytes(colour) * (size[0] * size[1]))


# ------------------------------------------------------------------ a page's small picture
def test_a_pages_small_picture_is_within_its_size_its_shape_kept_and_from_its_part_alone():
    image = Image.new("RGB", (1500, 900), (200, 0, 0))
    image.paste((0, 0, 220), (750, 0, 1500, 900))  # (the page units' span: the right half, blue)
    thumb = page_thumb(image, (750, 0, 1500, 900))
    assert thumb.w <= THUMB_W and thumb.h <= THUMB_H and len(thumb.rgb) == thumb.w * thumb.h * 3
    assert abs(thumb.w / thumb.h - 750 / 900) < 0.05  # (its shape kept)
    pixels = np.frombuffer(thumb.rgb, np.uint8).reshape(thumb.h, thumb.w, 3)
    assert (pixels[..., 2] > 200).all() and (pixels[..., 0] < 10).all()  # (the part alone: nothing of the red)
    whole = page_thumb(Image.new("RGBA", (3840, 2160), (10, 20, 30, 255)))  # (no box: the whole frame; any mode)
    assert (whole.w, whole.h) <= (THUMB_W, THUMB_H) and whole.w > 100 and whole.rgb[:3] == bytes((10, 20, 30))
    edge = page_thumb(image, (1400, -50, 1600, 950))  # (a box past the frame's edges: clipped to it)
    assert edge.w >= 1 and edge.h >= 1
    assert repr(thumb) == f"Thumb({thumb.w}x{thumb.h})" and "\\x" not in repr(thumb)  # (never its bytes in a log)


# ------------------------------------------------------------------ the states over a made-up run of turns
class Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def window(clock: Clock) -> SimpleNamespace:
    """The window as `stack_row` reads it: its side state (the model, the clock), the page filling in, busy or not."""
    return SimpleNamespace(_side=SideState(SideModel(), now=clock), _fill=None, busy=False)


def told(app, kind, **data):
    """An engine event of normal reading's to the window's handlers (`ui.side`)."""
    from taslation.ui import side

    handler = {"page_stage": side.on_stage, "page_on_show": side.on_show, "backlog": side.on_backlog,
               "page_thumb": side.on_thumb, "page_progress": side.on_progress}[kind]
    handler(app, {**data, "reading": True})


def filling(done, total, final=False):
    return SimpleNamespace(states=["lettered"] * done + ["read"] * (total - done), filled=done,
                           final=object() if final else None)


def cards(app):
    row = seethrough.stack_row(app, app._side.model)
    if row is None:
        return None
    assert row.text == ""  # (no words of its own: each page says its state)
    return [(c.state, c.word, c.front, c.provisional) for c in row.cards]


def test_the_column_is_every_page_of_the_sitting_the_page_on_show_first_then_those_to_do_then_the_rest(english):
    clock = Clock()
    app = window(clock)
    for seq in (1, 2, 3, 4):  # (four screens turned: 1-3 caught behind the reader, 4 on show)
        told(app, "page_stage", seq=seq, fingerprint="", stage="read", state="done" if seq < 4 else "working")
        told(app, "page_thumb", seq=seq, thumb=solid((seq * 40, 0, 0)))
    told(app, "page_on_show", seq=4)
    model = app._side.model
    assert all(model.screens[s].thumb is not None for s in (1, 2, 3, 4))  # (a page of the sitting: kept)
    told(app, "backlog", pages=3, lines=24, paused=False, dropped=0, queue=[1, 2, 3], sight=[3])
    app._fill = filling(2, 10)
    # the page on show at work, the pages behind paused (the third caught on sight: its own look)
    assert cards(app) == [("working", "working", True, False), ("waiting", "paused", False, False),
                          ("waiting", "paused", False, False), ("waiting", "paused", False, True)]
    row = seethrough.stack_row(app, model)
    assert [c.thumb.rgb[:3] for c in row.cards] == [bytes((160, 0, 0)), bytes((40, 0, 0)), bytes((80, 0, 0)),
                                                    bytes((120, 0, 0))]
    # the page on show's ring by quarters of its lines lettered, its word without a count (redrawn at a quarter's step)
    assert (row.cards[0].done, row.cards[0].total) == (0, 4)
    for done, quarters in ((3, 1), (5, 2), (8, 3), (9, 3)):
        app._fill = filling(done, 10)
        front = seethrough.stack_row(app, model).cards[0]
        assert (front.done, front.total, front.word) == (quarters, 4, "working")
    # its lines all lettered, the page not finished yet (its last request closing, its finished page set)
    app._fill = filling(10, 10)
    assert cards(app)[0] == ("working", "finishing", True, False)
    # the page on show done: the first behind begins, the others still paused
    app._fill = filling(10, 10, final=True)
    told(app, "page_stage", seq=4, fingerprint="", stage="read", state="done")
    told(app, "page_stage", seq=4, fingerprint="", stage="translate", state="done")
    told(app, "page_stage", seq=1, fingerprint="", stage="translate", state="working")
    told(app, "page_progress", seq=1, done=0, total=8)
    told(app, "page_progress", seq=1, done=3, total=8)
    assert cards(app)[:2] == [("done", "done", True, False), ("working", "working 3/8", False, False)]
    # (with the translator on the GPU the next page is read while it is translated: two at work, the truth)
    told(app, "page_stage", seq=2, fingerprint="", stage="read", state="working")
    assert [c[0] for c in cards(app)] == ["done", "working", "working", "waiting"]
    told(app, "page_stage", seq=2, fingerprint="", stage="read", state="done")
    told(app, "page_progress", seq=1, done=8, total=8)  # (every line in, its step not over)
    assert cards(app)[1] == ("working", "finishing", False, False)
    # the first done: it goes under the pages still to do, the most recent first
    told(app, "page_stage", seq=1, fingerprint="", stage="translate", state="done")
    told(app, "backlog", pages=2, lines=16, paused=False, dropped=0, queue=[2, 3], sight=[3])
    told(app, "page_stage", seq=2, fingerprint="", stage="translate", state="working")
    assert model.column() == [4, 2, 3, 1]
    assert [c[0] for c in cards(app)] == ["done", "working", "waiting", "done"]
    # all done: every page stays, ticked, with its picture; the newest finished first under the page on show
    for seq in (2, 3):
        told(app, "page_stage", seq=seq, fingerprint="", stage="translate", state="done")
    told(app, "backlog", pages=0, lines=0, paused=False, dropped=0, queue=[], sight=[])
    clock.t += 3600.0  # (however long after)
    assert [c[0] for c in cards(app)] == ["done"] * 4 and model.column() == [4, 3, 2, 1]
    assert all(model.screens[s].thumb is not None for s in (1, 2, 3, 4))
    # the next turn: the page left goes under the page on show
    told(app, "page_stage", seq=5, fingerprint="", stage="read", state="working")
    told(app, "page_on_show", seq=5)
    assert model.column() == [5, 4, 3, 2, 1] and cards(app)[0][:3] == ("working", "working", True)


def test_a_column_of_many_pages_keeps_them_all_and_says_the_work_paused(english):
    clock = Clock()
    app = window(clock)
    last = 21
    for seq in range(1, last + 1):
        told(app, "page_stage", seq=seq, fingerprint="", stage="read", state="done" if seq < last else "working")
    told(app, "page_on_show", seq=last)
    told(app, "backlog", pages=last - 1, lines=64, paused=True, dropped=0, queue=list(range(last - 1, 0, -1)),
         sight=[])
    shown = cards(app)
    assert len(shown) == last  # (every one: the column scrolls where they do not fit, `panes.fit_column`)
    assert {s[1] for s in shown[1:]} == {"paused"}  # (the work paused - Auto off, Stop -: every page behind paused)
    row = seethrough.stack_row(app, app._side.model)
    dpi = 96
    width, face = pn.scaled(pn.INDICATORS_W, dpi), face_of(dpi)
    fitted = pn.fit_column(row, width, dpi, face, pn.scaled(400, dpi))
    assert fitted.view_h == pn.scaled(400, dpi) and len(fitted.cards) == last


def test_one_page_alone_has_its_row_and_a_book_dropped_lets_everything_go(english):
    clock = Clock()
    app = window(clock)
    assert cards(app) is None  # (no page of the book known: no column)
    told(app, "page_stage", seq=1, fingerprint="", stage="read", state="working")
    told(app, "page_on_show", seq=1)
    told(app, "page_thumb", seq=1, thumb=solid((1, 2, 3)))
    app._fill = filling(1, 5)
    assert cards(app) == [("working", "working", True, False)]  # (the page on show alone: its row all the same)
    told(app, "page_stage", seq=2, fingerprint="", stage="read", state="working")
    told(app, "page_on_show", seq=2)
    told(app, "backlog", pages=1, lines=5, paused=False, dropped=0, queue=[1], sight=[])
    assert len(cards(app)) == 2
    told(app, "backlog", pages=0, lines=0, paused=False, dropped=True)  # (another book: the backlog dropped)
    assert cards(app) is None and not app._side.model.screens


# ------------------------------------------------------------------ the drawing
def drawn_words(monkeypatch):
    said = []
    text = ImageDraw.ImageDraw.text

    def noted(self, xy, words, *args, **kwargs):
        said.append((xy[1], words))
        return text(self, xy, words, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", noted)
    return said


def face_of(dpi):
    """The pane's face for English at *dpi*: the one this system has (`panes.font`)."""
    return pn.font("en", pn.scaled(pn.FONT_PX, dpi))


ALIKE = seethrough.stack_words_alike(10)  # (every word a page may say: the widest decides where the states go)


def top_rows(stack=None):
    """The right pane's rows above and with the column as the window gives them: its state and the pages left, each
    in the room its widest words take (`seethrough.state_row`, `left_row`)."""
    widest = seethrough.LEFT_PAGES_TIME.format(n=888, time=seethrough.time_left(3555))
    rows = [pn.Row(seethrough.STATE_ROW, seethrough.STATE_WAITING, "text", lines=seethrough.FOOT_LINES,
                   alike=seethrough.STATES_SAID),
            pn.Row(seethrough.LEFT_ROW, seethrough.LEFT_NONE, "text", lines=seethrough.FOOT_LINES,
                   alike=(widest, seethrough.LEFT_NONE))]
    return rows + ([stack] if stack is not None else [])


def foot_rows():
    """The right pane's foot as the window gives it while reading (`seethrough.foot_rows`' rows and their alike
    words), the viewer's title in one line."""
    return [pn.Row("", "This page: 22 of 22 lines", "text", lines=seethrough.FOOT_LINES,
                   alike=(seethrough.PROGRESS.format(done=888, total=888),)),
            pn.Row("", "Reader mode", "text", lines=seethrough.FOOT_LINES,
                   alike=(seethrough.MODE_EDITING, "Reader mode")),
            pn.Row("", seethrough.TRANSLATOR_AT["gpu"], "text", lines=seethrough.FOOT_LINES,
                   alike=(seethrough.TRANSLATOR_NOT_YET, *seethrough.TRANSLATOR_AT.values(),
                          *seethrough.TRANSLATOR_READERS_AT.values())),
            pn.Row("", "Viewer: a reader", "text", lines=1),
            pn.Row("", "This book: 23 pages translated", "text", lines=1),
            pn.Row("", "English · a book", "text", lines=1, spare=True)]


@pytest.mark.parametrize("dpi", [96, 144, 192])
@pytest.mark.parametrize("states_at", pn.STATES_AT)
def test_the_pages_are_one_under_another_each_whole_with_its_state_under_beside_or_over_its_foot(dpi, states_at):
    width = pn.scaled(pn.INDICATORS_W, dpi)
    face = face_of(dpi)
    pages = (pn.Card(solid((200, 0, 0), (300, 210)), "working", "working 2/10", 2, 10, True),  # (a spread)
             pn.Card(solid((0, 200, 0), (150, 214)), "waiting", "paused"),  # (a single page)
             pn.Card(None, "waiting", "paused"))  # (no picture yet: a page's shape)
    bw, bh, full = pn.page_box(width, dpi, 0 if states_at == "under" else pn.scaled(pn.FLOOR_H, dpi))
    places, end = pn.stack_layout(pages, width, dpi, face, 0 if bh == full else bh, states_at)
    assert len(places) == len(pages)
    pad, frame = pn.scaled(pn.PAD, dpi), pn.scaled(pn.FRAME_PX, dpi)
    inner = width - 2 * pad - 2 * frame
    ascent, descent = face.getmetrics()
    for above, below in zip(places, places[1:]):  # (one under another, none over another, its state with it)
        assert below.picture[1] > max(above.picture[3], above.word[1] + ascent + descent - 1, above.mark[1])
        assert below.top == above.end + pn.scaled(pn.PAGE_GAP, dpi)  # (each page's slot: from the one before's end)
    for place in places:
        x0, y0, x1, y1 = place.picture
        assert pad + frame <= x0 and x1 <= width - pad - frame and y1 - y0 <= bh  # (whole, inside the plate)
        assert place.top <= y0 - frame and place.end >= y1
        if states_at == "beside":  # (at the left, its state at its right, in the middle of its height)
            assert x0 == pad + frame and place.mark[0] > x1 and y0 < place.mark[1] < y1
        else:
            assert abs((x0 - pad - frame) - (width - pad - frame - x1)) <= 1  # (in the middle)
        if states_at == "under":
            assert place.mark[1] > y1 and place.word[1] > y1  # (under it, never over it)
        if states_at == "over":  # (on its foot)
            assert y0 < place.mark[1] < y1 and place.word[1] + ascent + descent <= y1 + 1
        assert place.word[0] > place.mark[0] and place.room > 0
    spread, single = places[0].picture, places[1].picture
    if states_at == "under":
        assert spread[2] - spread[0] >= 0.9 * inner  # (a spread about as wide as the plate lets it: 170 px at 100 %)
    assert single[3] - single[1] == spread[3] - spread[1] and single[2] - single[0] < spread[2] - spread[0]
    assert end == places[-1].end


def test_the_column_fits_the_room_the_other_rows_leave_smaller_alike_and_scrolls_where_that_is_not_enough():
    """`panes.fit_column` as `panes.render_column` uses it: every page while it fits, its pictures as large as they
    may be; smaller alike down to FLOOR_H; where the pages do not fit even so, the column scrolls - its plate the room
    given, its pictures FLOOR_H high, a scrollbar at its right (`Row.view_h`) -, no page left out; without scrolling
    (*scrolls* False) a page less from the end (`fewer`), down to the page on show alone."""
    dpi = 96
    width = pn.scaled(pn.INDICATORS_W, dpi)
    face = face_of(dpi)
    status = pn.Row("", "Translating...", "text")
    foot = [pn.Row("", "Reader mode", "text")]
    pages = (pn.Card(solid((200, 0, 0), (300, 210)), "working", "working 2/10", 2, 10, True),
             pn.Card(solid((0, 200, 0), (300, 210)), "done", "done"),
             *(pn.Card(solid((0, 0, 200), (300, 210)), "waiting", "paused") for _ in range(5)))
    row = pn.Row("", "", "stack", cards=pages, alike=ALIKE)
    _bw, _bh, full = pn.page_box(width, dpi)
    floor = pn.scaled(pn.FLOOR_H, dpi)

    def height_of(fitted):
        return pn.stack_height(fitted, width, dpi, face)

    whole = pn.fit_column(row, width, dpi, face, 5000)
    assert whole.cards == pages and whole.page_h == 0 and whole.states_at == "under" and whole.view_h == 0
    scrolled = 0
    for room in range(height_of(whole) - 1, 60, -7):
        fitted = pn.fit_column(row, width, dpi, face, room)
        if room < pn.scaled(pn.FLOOR_H + 2 * pn.FRAME_PX + 2 * pn.STACK_PAD, dpi):  # (no room for a page: the page
            assert len(fitted.cards) == 1 and fitted.page_h == floor  # on show alone at the floor, as before)
            continue
        assert fitted.cards == pages  # (no page left out)
        if fitted.view_h:  # (scrolled: as high as the room, its pictures at the floor)
            scrolled += 1
            assert fitted.view_h == room and fitted.page_h == floor and height_of(fitted) == room
            for at in pn.STATES_AT:  # (only where they do not fit at the floor in any of the states' places)
                places = pn.stack_layout(pages, width, dpi, face, floor, at)[0]
                widest = max(pn._text_w(face, w) for w in (*ALIKE, *(c.word for c in pages)))
                tried = replace(row, page_h=floor, states_at=at)
                assert height_of(tried) > room or (at != "under" and min(p.room for p in places) < widest)
            continue
        assert height_of(fitted) <= room and floor <= (fitted.page_h or full) <= full
        bigger = replace(fitted, page_h=(fitted.page_h or full) + 1)
        assert fitted.page_h == 0 or height_of(bigger) > room or fitted.page_h + 1 > full  # (as large as fits)
    assert scrolled
    assert pn.fewer(row).cards == pages[:-1] and pn.fewer(replace(row, cards=pages[:1])) is None
    narrow = pn.fit_column(row, width, dpi, face, 300, scrolls=False)  # (without scrolling: pages from the end out)
    assert narrow.view_h == 0 and narrow.cards == pages[:len(narrow.cards)] and len(narrow.cards) < len(pages)
    # the pane: the plate drawn is the column fitted to the room the status and the foot leave
    for height in (300, 450, 650, 900):
        picture = pn.render_column([], [status, row], foot, width, height, "en", dpi, pn.DARK)
        assert picture is not None and picture.stack is not None
        gap = pn.scaled(pn.ROW_GAP, dpi)
        room = height - pn._measure([status], width, "en", dpi)[0][3] - pn._measure(foot, width, "en", dpi)[0][3]
        fitted = pn.fit_column(row, width, dpi, face, room - 2 * gap)
        assert picture.stack[3] - picture.stack[1] == height_of(fitted)
        assert (picture.scroll is not None) == (fitted.view_h > 0)


def test_the_states_place_follows_the_widest_word_the_column_can_say_not_the_counts_of_the_moment():
    dpi = 96
    width = pn.scaled(pn.INDICATORS_W, dpi)
    face = face_of(dpi)
    single = solid((0, 0, 200), (150, 214))
    for count in (1, 9):
        pages = (pn.Card(single, "working", "working", count, 4, True),
                 pn.Card(single, "working", f"working {count}/10", count, 10),
                 *(pn.Card(single, "waiting", "paused") for _ in range(4)))
        row = pn.Row("", "", "stack", cards=pages, alike=ALIKE)
        at = {room: pn.fit_column(row, width, dpi, face, room) for room in range(200, 700, 10)}
        if count == 1:
            first = at
        else:
            assert {r: (f.page_h, f.states_at, len(f.cards), f.view_h) for r, f in at.items()} == {
                r: (f.page_h, f.states_at, len(f.cards), f.view_h) for r, f in first.items()}
    widest = max(pn._text_w(face, w) for w in ALIKE)
    for fitted in first.values():
        if fitted.states_at == "beside":  # (beside only where the widest word fits there whole)
            places = pn.stack_layout(fitted.cards, pn.pages_w(fitted, width, dpi), dpi, face, fitted.page_h,
                                     "beside")[0]
            assert min(p.room for p in places) >= widest
    lonely = pn.Row("", "", "stack", cards=(pn.Card(single, "working", "working", 1, 4, True),),
                    alike=("w" * 60,))
    assert all(pn.fit_column(lonely, width, dpi, face, room).states_at != "beside" for room in range(80, 400, 20))


@pytest.mark.parametrize("dpi", [96, 144])
@pytest.mark.parametrize("shape", [(300, 210), (150, 214)])
def test_a_reader_on_a_1080p_screen_sees_the_page_on_show_and_two_more_whole_in_a_646_px_pane(dpi, shape):
    """What a pane 646 px high at 100 % shows (the stand-in viewer's window at 1720 x 1000 gives it) with the state,
    the pages left and the foot's rows as the window gives them: the page on show and two pages more whole, spreads
    or single pages at their floor size, the column scrolling for the rest; at 884 px, six - at 100 % and 150 %, with
    this system's face."""
    width = pn.scaled(pn.INDICATORS_W, dpi)
    face = face_of(dpi)
    pages = tuple(pn.Card(solid((90, 90, 90), shape), "waiting", "paused") for _ in range(30))
    for high, seen in ((646, 3), (884, 6)):
        height = pn.scaled(high, dpi)
        rows = top_rows(pn.Row("", "", "stack", cards=pages, alike=ALIKE))
        picture = pn.render_column([], rows, foot_rows(), width, height, "en", dpi, pn.DARK)
        assert picture is not None and picture.stack is not None and picture.scroll is not None
        scroll = picture.scroll
        view = scroll.view[3] - scroll.view[1]
        whole = sum(1 for top, nxt in zip(scroll.tops, (*scroll.tops[1:], scroll.content))
                    if nxt - pn.scaled(pn.PAGE_GAP, dpi) <= view)
        assert whole >= seen, (high, whole)


def test_the_column_is_drawn_with_its_pictures_its_marks_and_its_words_always(monkeypatch):
    said = drawn_words(monkeypatch)
    dpi, scheme = 144, pn.DARK
    width = pn.scaled(pn.INDICATORS_W, dpi)
    face = face_of(dpi)
    pages = (pn.Card(solid((230, 30, 30), (300, 210)), "working", "working", 2, 4, True),
             pn.Card(solid((30, 230, 30), (300, 210)), "done", "done"),
             pn.Card(solid((30, 30, 230), (300, 210)), "waiting", "paused", provisional=True))
    row = pn.Row("", "", "stack", cards=pages, alike=ALIKE)
    picture = pn.render_column([], [row], [], width, pn.scaled(900, dpi), "en", dpi, scheme)
    rgb = picture.bgra[..., [2, 1, 0]].astype(int)
    places, end = pn.stack_layout(pages, width, dpi, face)  # (all of them full size: the room holds them)
    top = picture.stack[1]

    def middle(k):
        x0, y0, x1, y1 = places[k].picture
        return rgb[top + (y0 + y1) // 2, (x0 + x1) // 2]

    assert middle(0)[0] > 180 and middle(0)[1] < 80  # (the page on show's picture, whole and bright)
    assert middle(1)[1] > 180  # (a page done: its picture as it is)
    paused = middle(2)
    assert paused[2] > paused[0] + 20 and paused.max() < 200  # (a page waiting: greyer and dimmer, still its colours)
    accent, done = np.array(scheme.accent), np.array(scheme.done)
    x0, y0, x1, y1 = places[0].picture
    frame = rgb[top + y0 - 1, x0:x1]
    assert (np.abs(frame - accent).sum(axis=1) < 30).mean() > 0.9  # (the page at work framed in the accent's colour)
    x0, y0, x1, y1 = places[1].picture
    assert (np.abs(rgb[top + y0 - 1, x0:x1] - accent).sum(axis=1) < 30).mean() < 0.1  # (not the page done)
    assert (np.abs(rgb - accent).sum(axis=2) < 30).any() and (np.abs(rgb - done).sum(axis=2) < 30).any()
    assert [w for _y, w in said] == ["working", "done", "paused"]  # (each page's word always; no words of the row's)
    assert picture.scroll is None and not dict(picture.hits)  # (it fits: nothing of it takes a click)
    said.clear()  # (over the picture's foot where only that fits them: a strip of the plate under the word)
    # (the room taken from the column's own heights with this system's face, not a height of one face's: the least
    # room the three spreads fit in at the floor with their states over their feet, where under them they would not -
    # ci/linux-65: 330 px at 150 % left Linux's and macOS's faces room enough for "under")
    floor = min(pn.page_box(width, dpi)[2], pn.scaled(pn.FLOOR_H, dpi))
    ends = {at: pn.stack_layout(pages, width, dpi, face, floor, at)[1] for at in pn.STATES_AT}
    widest = max(pn._text_w(face, w) for w in (*row.alike, *(card.word for card in pages)) if w)
    beside = pn.stack_layout(pages, width, dpi, face, floor, "beside")[0]
    assert ends["over"] < ends["under"] and min(place.room for place in beside) < widest  # (beside: too narrow)
    room = ends["over"] + pn.scaled(pn.STACK_PAD, dpi)
    probe = pn.render_column([], [row], [], width, pn.scaled(330, dpi), "en", dpi, scheme)
    low = pn.render_column([], [row], [], width, room + pn.scaled(330, dpi) - (probe.stack[3] - probe.stack[1]), "en",
                           dpi, scheme)
    assert low.stack[3] - low.stack[1] == room
    shown = pn.fit_column(row, width, dpi, face, room)
    assert shown.states_at == "over" and shown.view_h == 0  # (three spreads at the floor: under, they would not fit)
    places = pn.stack_layout(shown.cards, width, dpi, face, shown.page_h, "over")[0]
    x0, y0, x1, y1 = places[1].picture
    strip = low.bgra[low.stack[1] + y1 - 2, x0 + 2:x1 - 2][:, [2, 1, 0]].astype(int)
    assert (np.abs(strip - np.array(scheme.plate)).sum(axis=1) < 12).mean() > 0.5
    said.clear()  # (a plate too narrow for a word: cut with an ellipsis, never left out)
    narrow = pn.scaled(70, dpi)
    pn.render_column([], [row], [], narrow, pn.scaled(900, dpi), "en", dpi, scheme)
    first = [w for _y, w in said][0]
    assert first.startswith("work") or first.endswith("...")
    assert picture.hit(5, top + 5) == ""  # (no click: the pane stays click-through there)
    # (where the column's plate is in the pane's picture - the promotional video's recorder cuts it from there -:
    # its pages in it, the whole width, none without a column row)
    sx0, sy0, sx1, sy1 = picture.stack
    assert (sx0, sx1) == (0, width) and sy0 + places[0].picture[1] > sy0 and sy0 + end <= sy1
    assert sy1 <= picture.size[1]
    plain = pn.render_column([], [pn.Row("", "3 done", "text")], [], width, pn.scaled(300, dpi), "en", dpi, scheme)
    assert plain.stack is None


def test_a_column_that_scrolls_draws_the_pages_in_its_view_alone_and_its_scrollbar_takes_the_clicks(monkeypatch):
    said = drawn_words(monkeypatch)
    dpi, scheme = 96, pn.DARK
    width = pn.scaled(pn.INDICATORS_W, dpi)
    face = face_of(dpi)
    pages = tuple(pn.Card(solid((40 + 6 * k, 90, 90), (300, 210)), "done", f"done {k}") for k in range(30))
    row = pn.Row("", "", "stack", cards=pages, alike=ALIKE)
    picture = pn.render_column([], [row], [], width, pn.scaled(400, dpi), "en", dpi, scheme)
    scroll = picture.scroll
    assert scroll is not None and scroll.offset == 0 and len(scroll.tops) == 30
    hits = dict(picture.hits)
    assert set(hits) == {pn.SCROLL_THUMB, pn.SCROLL_TRACK, pn.COLUMN}
    grip = pn.scaled(pn.SCROLL_GRIP, dpi)  # (the bar taken a few px wider to the left: a thin bar is easy to miss,
    plate = picture.stack  # and to the plate's edge; the track the plate's whole height)
    assert hits[pn.SCROLL_THUMB] == (scroll.thumb[0] - grip, scroll.thumb[1], width, scroll.thumb[3])
    assert hits[pn.SCROLL_TRACK] == (scroll.track[0] - grip, plate[1], width, plate[3])
    assert hits[pn.COLUMN] == plate and [name for name, _b in picture.hits] == [pn.SCROLL_THUMB, pn.SCROLL_TRACK,
                                                                                pn.COLUMN]  # (the first that holds)
    assert scroll.track[2] <= width and scroll.thumb[1] == scroll.track[1]  # (at the top: the thumb at the track's)
    long = scroll.thumb[3] - scroll.thumb[1]
    view = scroll.view[3] - scroll.view[1]
    assert abs(long - round(view * view / scroll.content)) <= 1 or long == pn.scaled(pn.THUMB_LEAST, dpi)
    words = [w for _y, w in said]
    assert words[0] == "done 0" and len(words) < 8  # (the pages in view alone: the rest not drawn)
    rgb = picture.bgra[..., [2, 1, 0]].astype(int)
    mid = ((scroll.thumb[0] + scroll.thumb[2]) // 2, (scroll.thumb[1] + scroll.thumb[3]) // 2)
    assert np.abs(rgb[mid[1], mid[0]] - np.array(scheme.text)).sum() < 30  # (the thumb in the text's colour)
    assert picture.hit(*mid) == pn.SCROLL_THUMB
    assert picture.hit(scroll.track[0] + 1, scroll.track[3] - 2) == pn.SCROLL_TRACK
    assert picture.hit(width // 2, (scroll.view[1] + scroll.view[3]) // 2) == pn.COLUMN  # (the wheel over it)
    # scrolled to the page 12, 5 px into it: those pages drawn, the thumb lower down
    said.clear()
    lower = pn.render_column([], [replace(row, at=(12, 5))], [], width, pn.scaled(400, dpi), "en", dpi, scheme)
    assert lower.scroll.offset == lower.scroll.tops[12] + 5 and lower.scroll.thumb[1] > scroll.thumb[1]
    assert [w for _y, w in said][:2] == ["done 12", "done 13"]
    assert lower.scroll.at(lower.scroll.offset) == (12, 5)
    end = pn.render_column([], [replace(row, at=(29, 0))], [], width, pn.scaled(400, dpi), "en", dpi, scheme)
    assert end.scroll.offset == end.scroll.most and end.scroll.thumb[3] == end.scroll.track[3]  # (kept in reach)
    assert end.scroll.thumb_to(end.scroll.track[1]) == 0 and end.scroll.thumb_to(10 ** 6) == end.scroll.most


def test_the_stack_row_costs_a_redraw_only_when_what_it_shows_changed():
    stack = (pn.Card(solid((230, 30, 30)), "working", "working 2/10", 2, 10, True),)
    one = pn.Row("", "", "stack", cards=stack)
    again = pn.Row("", "", "stack", cards=(pn.Card(solid((230, 30, 30)), "working", "working 2/10", 2, 10, True),))
    later = pn.Row("", "", "stack", cards=(pn.Card(solid((230, 30, 30)), "working", "working 3/10", 3, 10, True),))
    scrolled = replace(one, at=(0, 7))
    assert one == again and hash(one) == hash(again) and one != later and one != scrolled  # (the window's memo of
    # the pane: `_column`; a scroll of the reader's is a change)


# ------------------------------------------------------------------ the engine's part
def test_the_backlog_tells_its_order_of_work_the_pages_pictures_and_their_lines_done(settings, sample_page):
    posted, post = _events()
    b = Backlog(post)
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1))
    _job(p, b, sample_page, _confirmed())  # (turned away after a line: caught, behind the reader)
    assert [k for k, _d in posted if k == "page_thumb"] == []  # (its picture after what the reader waits for: the
    assert len(b.deferred) == 1  # next page's first line, or the work behind going on)
    queues = [d["queue"] for k, d in posted if k == "backlog"]
    assert queues[-1] == [1]
    p.translator = DictTranslator(EN_TEXTS)
    _drain(p, b)
    thumbs = [d for k, d in posted if k == "page_thumb"]
    assert [d["seq"] for d in thumbs] == [1] and isinstance(thumbs[0]["thumb"], Thumb) and not b.deferred
    assert thumbs[0]["thumb"].w <= THUMB_W and thumbs[0]["thumb"].h <= THUMB_H
    kinds = [k for k, _d in posted]
    assert kinds.index("page_thumb") < kinds.index("page_progress")  # (made before its translation behind begins)
    progress = [(d["done"], d["total"]) for k, d in posted if k == "page_progress" and d["seq"] == 1]
    assert progress and progress[0][0] == 0 and progress[0][1] > 0
    assert all(a[0] <= b_[0] <= b_[1] for a, b_ in zip(progress, progress[1:]))  # (only up, never past its lines)
    assert progress[-1][0] == progress[-1][1]  # (each line done)
    assert [d["queue"] for k, d in posted if k == "backlog"][-1] == []
    # (its totals told as its translation is over, right after it - not at its step's end, which may go on warming
    # the cut of its pairs: the pane would say the finished page's lines to go meanwhile)
    kinds = [(k, d.get("stage"), d.get("state")) for k, d in posted if d.get("seq") in (1, None)]
    done = kinds.index(("page_stage", "translate", "done"))
    assert kinds[done + 1] == ("backlog", None, None)
    assert [(d["pages"], d["lines"]) for k, d in posted if k == "backlog"][-1] == (0, 0)


# ------------------------------------------------------------------ the rule of the pictures: memory only
def _files(root: Path) -> dict[str, bytes]:
    return {str(f.relative_to(root)): f.read_bytes() for f in sorted(root.rglob("*")) if f.is_file()}


def test_a_pages_small_picture_reaches_no_saved_file_and_no_log(settings, sample_page, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    made = frames.page_thumb
    making = {"on": True}

    def thumb(*args, **kwargs):  # (the same run without the pictures: what it saves is the measure)
        if not making["on"]:
            raise RuntimeError("no pictures in this run")
        return made(*args, **kwargs)

    monkeypatch.setattr(frames, "page_thumb", thumb)

    def run(state: Path, pictures: bool):
        settings.state_dir = state
        settings.validate()
        making["on"] = pictures
        posted, post = _events()
        b = Backlog(post)
        p = _pipeline(settings, Turning(EN_TEXTS, answer=1))
        _job(p, b, sample_page, _confirmed())
        p.translator = DictTranslator(EN_TEXTS)
        _drain(p, b)
        b.close()
        return [d["thumb"] for k, d in posted if k == "page_thumb"]

    base = settings.state_dir.parent
    thumbs = run(base / "with", True)
    assert thumbs and run(base / "without", False) == []
    saved, plain = _files(base / "with"), _files(base / "without")
    assert sorted(saved) == sorted(plain)  # (no file more for the pictures)
    rgb = thumbs[0].rgb
    pieces = [rgb[i:i + 48] for i in range(0, len(rgb) - 48, len(rgb) // 7)]
    for name, data in saved.items():
        assert not any(piece in data for piece in pieces), name  # (nor any of their bytes in a file saved)
    logged = "\n".join(r.getMessage() + repr(r.args) for r in caplog.records)
    assert not any(piece.hex() in logged or repr(piece)[2:-1] in logged for piece in pieces)


# ------------------------------------------------------------------ its words in every window language
def test_the_stacks_words_are_in_every_window_language_with_their_numbers():
    keys = [*seethrough.STACK_WORDS.values(), seethrough.STACK_FINISHING]
    for code, catalog in i18n.CATALOGS.items():
        if code == "en":
            continue
        for key in keys:
            assert catalog.get(key, "").strip(), (code, key)
            assert ("{n}" in key) == ("{n}" in catalog[key]), (code, key)
