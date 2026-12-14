"""The right pane's stack of the pages in play (`panes.draw_stack`, `ui.seethrough.stack_row`, `ui.side_model`): a
page's small picture (`frames.page_thumb`), what the backlog tells of its pages (their order of work, their pictures,
their lines done), the states the stack shows over a made-up run of turns (the page on show working, the pages behind
paused; then those behind in their order, translated one at a time, the next read beside one where it is; then done,
and the stack gone), its drawing, its words in every window language, and the rule of the pictures: made from the
capture the program holds, in memory only, never in a saved file or a log. No window: the window's part is a model
and a picture."""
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
from taslation.ui.side_model import LINGER_S, SideModel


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
    return [(c.state, c.word, c.front, c.provisional) for c in row.cards], row.text, row.more


def test_the_stack_shows_the_page_in_front_at_work_then_the_pages_behind_in_their_order_then_goes(english):
    clock = Clock()
    app = window(clock)
    for seq in (1, 2, 3, 4):  # (four screens turned: 1-3 caught behind the reader, 4 on show)
        told(app, "page_stage", seq=seq, fingerprint="", stage="read", state="done" if seq < 4 else "working")
        told(app, "page_thumb", seq=seq, thumb=solid((seq * 40, 0, 0)))
    told(app, "page_on_show", seq=4)
    assert app._side.model.screens[1].thumb is None  # (a picture of a screen not in play: let go at once)
    told(app, "page_thumb", seq=4, thumb=solid((160, 0, 0)))  # (as the engine tells it: after the page on show)
    for seq in (1, 2, 3):
        told(app, "page_thumb", seq=seq, thumb=solid((seq * 40, 0, 0)))  # (not in play yet: let go again)
    told(app, "backlog", pages=3, lines=24, paused=False, dropped=0, queue=[1, 2, 3], sight=[3])
    for seq in (1, 2, 3):
        told(app, "page_thumb", seq=seq, thumb=solid((seq * 40, 0, 0)))
    app._fill = filling(2, 10)
    # the page in front at work, the pages behind paused (the third caught on sight: its own look)
    assert cards(app) == ([("working", "working 2/10", True, False), ("waiting", "paused", False, False),
                           ("waiting", "paused", False, False), ("waiting", "paused", False, True)],
                          "24 line(s) to go", 0)  # (the row's words: what no page's word says)
    row = seethrough.stack_row(app, app._side.model)
    assert [c.thumb.rgb[:3] for c in row.cards[1:]] == [bytes((40, 0, 0)), bytes((80, 0, 0)), bytes((120, 0, 0))]
    # its lines all lettered, the page not finished yet (its last request closing, its finished page set): the count
    # is of the lines translated, and the word says what is left
    app._fill = filling(10, 10)
    assert cards(app)[0][0] == ("working", "finishing", True, False)
    # the page in front done: the first behind begins, the others still paused
    app._fill = filling(10, 10, final=True)
    told(app, "page_stage", seq=4, fingerprint="", stage="read", state="done")
    told(app, "page_stage", seq=4, fingerprint="", stage="translate", state="done")
    told(app, "page_stage", seq=1, fingerprint="", stage="translate", state="working")
    told(app, "page_progress", seq=1, done=0, total=8)
    told(app, "page_progress", seq=1, done=3, total=8)
    assert cards(app)[0][:2] == [("done", "done", True, False), ("working", "working 3/8", False, False)]
    assert cards(app)[1] == "24 line(s) to go"
    # (with the translator on the GPU the next page is read while it is translated: two at work, the truth)
    told(app, "page_stage", seq=2, fingerprint="", stage="read", state="working")
    assert [c[0] for c in cards(app)[0]] == ["done", "working", "working", "waiting"]
    assert cards(app)[1] == "24 line(s) to go"
    told(app, "page_stage", seq=2, fingerprint="", stage="read", state="done")
    told(app, "page_progress", seq=1, done=8, total=8)  # (every line in, its step not over)
    assert cards(app)[0][1] == ("working", "finishing", False, False)
    # the first done: it stays in the stack, the next at work, translated one at a time
    told(app, "page_stage", seq=1, fingerprint="", stage="translate", state="done")
    told(app, "backlog", pages=2, lines=16, paused=False, dropped=0, queue=[2, 3], sight=[3])
    told(app, "page_stage", seq=2, fingerprint="", stage="translate", state="working")
    assert [c[0] for c in cards(app)[0]] == ["done", "done", "working", "waiting"]
    assert cards(app)[1] == "16 line(s) to go"  # (as the backlog tells them)
    # all done: the stack stays a moment, every page ticked, then goes - and the pictures with it
    for seq in (2, 3):
        told(app, "page_stage", seq=seq, fingerprint="", stage="translate", state="done")
    assert cards(app)[1] == ""  # (no lines to go said of pages all finished, whatever the totals say yet)
    told(app, "backlog", pages=0, lines=0, paused=False, dropped=0, queue=[], sight=[])
    assert [c[0] for c in cards(app)[0]] == ["done"] * 4 and cards(app)[1] == ""
    clock.t += LINGER_S
    assert cards(app) is None  # (nothing behind: no row, the pane as it was)
    model = app._side.model
    assert [s for s in (1, 2, 3) if model.screens[s].thumb is not None] == []
    assert model.screens[4].thumb is not None  # (the page on show's own, while it is on show)


def test_the_stack_counts_the_pages_past_those_it_shows_and_says_the_work_paused(english):
    clock = Clock()
    app = window(clock)
    last = pn.STACK_MOST + 5
    for seq in range(1, last + 1):
        told(app, "page_stage", seq=seq, fingerprint="", stage="read", state="done" if seq < last else "working")
    told(app, "page_on_show", seq=last)
    told(app, "backlog", pages=last - 1, lines=64, paused=True, dropped=0, queue=list(range(last - 1, 0, -1)), sight=[])
    shown, words, more = cards(app)
    assert len(shown) == 1 + pn.STACK_MOST and more == 4  # (the nearest in the order of work, as many as the window
    # hands the pane at the most - it shows as many as its room holds -; "+4" for the rest)
    assert {s[1] for s in shown[1:]} == {"paused"} and words == "64 line(s) to go"  # (the work paused - Auto off,
    # Stop -: every page behind paused)
    app._side.model.set_backlog(0, 0, False, 0, clock(), queue=())
    assert cards(app) is None  # (none finished - let go, not done -: nothing lingers)


def test_nothing_behind_takes_no_room_and_a_book_dropped_lets_everything_go(english):
    clock = Clock()
    app = window(clock)
    told(app, "page_stage", seq=1, fingerprint="", stage="read", state="working")
    told(app, "page_on_show", seq=1)
    told(app, "page_thumb", seq=1, thumb=solid((1, 2, 3)))
    app._fill = filling(1, 5)
    assert cards(app) is None  # (the page in front at work, none behind: its line in the foot says it, as before)
    told(app, "page_stage", seq=2, fingerprint="", stage="read", state="working")
    told(app, "page_on_show", seq=2)
    told(app, "backlog", pages=1, lines=5, paused=False, dropped=0, queue=[1], sight=[])
    assert cards(app) is not None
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
    places, plus, end = pn.stack_layout(pages, 2, width, dpi, face, 0 if bh == full else bh, states_at)
    assert len(places) == len(pages) and plus is not None and plus + pn._text_w(face, "+2") <= width
    pad, frame = pn.scaled(pn.PAD, dpi), pn.scaled(pn.FRAME_PX, dpi)
    inner = width - 2 * pad - 2 * frame
    ascent, descent = face.getmetrics()
    for above, below in zip(places, places[1:]):  # (one under another, none over another, its state with it)
        assert below.picture[1] > max(above.picture[3], above.word[1] + ascent + descent - 1, above.mark[1])
    for place in places:
        x0, y0, x1, y1 = place.picture
        assert pad + frame <= x0 and x1 <= width - pad - frame and y1 - y0 <= bh  # (whole, inside the plate)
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
    assert end > places[-1].picture[3]
    _places, none, _end = pn.stack_layout(pages, 0, width, dpi, face)
    assert none is None  # (no "+N" with no page past them)


def test_the_column_fits_the_room_the_other_rows_leave_pictures_smaller_alike_before_a_page_goes_into_plus_n():
    """`panes.fit_column` as `panes.render_column` uses it: every page in play while it fits, its pictures as large
    as they may be; smaller alike down to FLOOR_H before a page goes into "+N" (`fewer`: the pages behind finished
    first, the oldest first, then from the end), down to the page on show alone, before any other row is left out."""
    dpi = 96
    width = pn.scaled(pn.INDICATORS_W, dpi)
    face = face_of(dpi)
    status = pn.Row("", "Translating...", "text")
    foot = [pn.Row("", "Reader mode", "text")]
    pages = (pn.Card(solid((200, 0, 0), (300, 210)), "working", "working 2/10", 2, 10, True),
             pn.Card(solid((0, 200, 0), (300, 210)), "done", "done"),
             *(pn.Card(solid((0, 0, 200), (300, 210)), "waiting", "paused") for _ in range(5)))
    row = pn.Row("", "40 line(s) to go", "stack", cards=pages, more=1, alike=ALIKE)
    _bw, _bh, full = pn.page_box(width, dpi)
    floor = pn.scaled(pn.FLOOR_H, dpi)

    def height_of(fitted):
        return pn.stack_height(fitted, width, dpi, face)

    whole = pn.fit_column(row, width, dpi, face, 5000)
    assert whole.cards == pages and whole.page_h == 0 and whole.states_at == "under"  # (all of them, full size)
    for room in range(height_of(whole) - 1, 60, -7):
        fitted = pn.fit_column(row, width, dpi, face, room)
        if height_of(fitted) > room:  # (nothing fits: the page on show alone at the floor, its state under it)
            assert len(fitted.cards) == 1 and fitted.page_h == floor
            continue
        assert floor <= (fitted.page_h or full) <= full and fitted.states_at in pn.STATES_AT
        if fitted.cards == pages:  # (all of them: smaller alike, as large as fits)
            bigger = replace(fitted, page_h=(fitted.page_h or full) + 1)
            assert fitted.page_h == 0 or height_of(bigger) > room or fitted.page_h + 1 > full
        else:  # (a page less only where every page does not fit at the floor in any of the states' places)
            assert fitted.more > row.more or len(fitted.cards) < len(pages)
            for at in pn.STATES_AT:
                tried = replace(row, page_h=floor, states_at=at)
                places = pn.stack_layout(tried.cards, tried.more, width, dpi, face, floor, at)[0]
                widest = max(pn._text_w(face, w) for w in (*ALIKE, *(c.word for c in pages)))
                assert height_of(tried) > room or (at != "under" and min(p.room for p in places) < widest)
    fitted = pn.fewer(row)
    assert fitted.cards == (pages[0], *pages[2:]) and fitted.more == 1  # (the page behind done goes first)
    fitted = pn.fewer(fitted)
    assert fitted.cards == (pages[0], *pages[2:-1]) and fitted.more == 2  # (then the last, into "+N")
    assert pn.fewer(replace(row, cards=pages[:1])) is None  # (the page on show stays)
    # the pane: the plate drawn is the column fitted to the room the status and the foot leave
    for height in (300, 450, 650, 900):
        picture = pn.render_column([], [status, row], foot, width, height, "en", dpi, pn.DARK)
        assert picture is not None and picture.stack is not None
        gap = pn.scaled(pn.ROW_GAP, dpi)
        room = height - pn._measure([status], width, "en", dpi)[0][3] - pn._measure(foot, width, "en", dpi)[0][3]
        fitted = pn.fit_column(row, width, dpi, face, room - 2 * gap)
        assert picture.stack[3] - picture.stack[1] == height_of(fitted)


def test_the_states_place_follows_the_widest_word_the_column_can_say_not_the_counts_of_the_moment():
    dpi = 96
    width = pn.scaled(pn.INDICATORS_W, dpi)
    face = face_of(dpi)
    single = solid((0, 0, 200), (150, 214))
    for count in (1, 9):
        pages = (pn.Card(single, "working", f"working {count}/10", count, 10, True),
                 *(pn.Card(single, "waiting", "paused") for _ in range(4)))
        row = pn.Row("", "40 line(s) to go", "stack", cards=pages, alike=ALIKE)
        at = {room: pn.fit_column(row, width, dpi, face, room) for room in range(200, 700, 10)}
        if count == 1:
            first = at
        else:
            assert {r: (f.page_h, f.states_at, len(f.cards)) for r, f in at.items()} == {
                r: (f.page_h, f.states_at, len(f.cards)) for r, f in first.items()}
    widest = max(pn._text_w(face, w) for w in ALIKE)
    for fitted in first.values():
        if fitted.states_at == "beside":  # (beside only where the widest word fits there whole)
            places = pn.stack_layout(fitted.cards, fitted.more, width, dpi, face, fitted.page_h, "beside")[0]
            assert min(p.room for p in places) >= widest
    lonely = pn.Row("", "", "stack", cards=(pn.Card(single, "working", "working 1/10", 1, 10, True),),
                    alike=("w" * 60,))
    assert all(pn.fit_column(lonely, width, dpi, face, room).states_at != "beside" for room in range(80, 400, 20))


@pytest.mark.parametrize("dpi", [96, 144])
@pytest.mark.parametrize("shape", [(300, 210), (150, 214)])
def test_a_reader_on_a_1080p_screen_sees_the_page_on_show_and_three_behind_in_a_650_px_pane(dpi, shape):
    """The target (the owner's, 2.9.0): the page on show and at least three pages behind in a pane 650 px high (at
    100 %) with the status and the foot's rows as the window gives them - spreads or single pages, at 100 % and 150 %,
    with this system's face."""
    width = pn.scaled(pn.INDICATORS_W, dpi)
    pages = tuple(pn.Card(solid((90, 90, 90), shape), "waiting", "paused") for _ in range(8))
    row = pn.Row("", "60 line(s) to go", "stack", cards=pages, alike=ALIKE)
    status = pn.Row("", "22 line(s) translated in 6 s.", "text")
    height = pn.scaled(650, dpi)
    picture = pn.render_column([], [status, row], foot_rows(), width, height, "en", dpi, pn.DARK)
    assert picture is not None and picture.stack is not None
    face = face_of(dpi)
    gap = pn.scaled(pn.ROW_GAP, dpi)
    feet = pn._measure(foot_rows(), width, "en", dpi)
    room = height - pn._measure([status], width, "en", dpi)[0][3] - sum(p[3] for p in feet) - gap * (len(feet) + 1)
    fitted = pn.fit_column(row, width, dpi, face, room)
    assert picture.stack[3] - picture.stack[1] == pn.stack_height(fitted, width, dpi, face)  # (the plate drawn)
    assert len(fitted.cards) >= 4 and fitted.more == len(pages) - len(fitted.cards)


def test_the_column_is_drawn_with_its_pictures_its_marks_its_words_always_and_a_plus_for_the_rest(monkeypatch):
    said = drawn_words(monkeypatch)
    dpi, scheme = 144, pn.DARK
    width = pn.scaled(pn.INDICATORS_W, dpi)
    face = face_of(dpi)
    pages = (pn.Card(solid((230, 30, 30), (300, 210)), "working", "working 2/10", 2, 10, True),
             pn.Card(solid((30, 230, 30), (300, 210)), "done", "done"),
             pn.Card(solid((30, 30, 230), (300, 210)), "waiting", "paused", provisional=True))
    row = pn.Row("", "8 line(s) to go", "stack", cards=pages, more=2, alike=ALIKE)
    picture = pn.render_column([], [row], [], width, pn.scaled(900, dpi), "en", dpi, scheme)
    rgb = picture.bgra[..., [2, 1, 0]].astype(int)
    places, plus, end = pn.stack_layout(pages, 2, width, dpi, face)  # (all of them full size: the room holds them)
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
    words = [(y, w) for y, w in said]
    assert [w for _y, w in words] == ["working 2/10", "done", "paused", "+2", "8 line(s) to go"]  # (each page's word
    # always, its lines with it; "+N" at the right of the row's words, on their line)
    assert words[3][0] == words[4][0]
    said.clear()  # (over the picture's foot where only that fits them: a strip of the plate under the word)
    low = pn.render_column([], [row], [], width, pn.scaled(330, dpi), "en", dpi, scheme)
    shown = pn.fit_column(row, width, dpi, face, low.stack[3] - low.stack[1])
    assert shown.states_at == "over"  # (three spreads in 330 px at 150 %: under, the last would not fit)
    if shown.states_at == "over":
        places = pn.stack_layout(shown.cards, shown.more, width, dpi, face, shown.page_h, "over")[0]
        x0, y0, x1, y1 = places[1].picture
        strip = low.bgra[low.stack[1] + y1 - 2, x0 + 2:x1 - 2][:, [2, 1, 0]].astype(int)
        assert (np.abs(strip - np.array(scheme.plate)).sum(axis=1) < 12).mean() > 0.5
    said.clear()  # (a plate too narrow for a word: cut with an ellipsis, never left out)
    narrow = pn.scaled(70, dpi)
    pn.render_column([], [replace(row, text="")], [], narrow, pn.scaled(900, dpi), "en", dpi, scheme)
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


def test_the_stack_row_costs_a_redraw_only_when_what_it_shows_changed():
    stack = (pn.Card(solid((230, 30, 30)), "working", "working 2/10", 2, 10, True),)
    one = pn.Row("", "1 paused", "stack", cards=stack)
    again = pn.Row("", "1 paused", "stack", cards=(pn.Card(solid((230, 30, 30)), "working", "working 2/10", 2, 10,
                                                          True),))
    later = pn.Row("", "1 paused", "stack", cards=(pn.Card(solid((230, 30, 30)), "working", "working 3/10", 3, 10,
                                                          True),))
    assert one == again and hash(one) == hash(again) and one != later  # (the window's memo of the pane: `_column`)


# ------------------------------------------------------------------ the engine's part
def test_the_backlog_tells_its_order_of_work_the_pages_pictures_and_their_lines_done(settings, sample_page):
    posted, post = _events()
    b = Backlog(post)
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1))
    _job(p, b, sample_page, _confirmed())  # (turned away after a line: caught, behind the reader)
    thumbs = [d for k, d in posted if k == "page_thumb"]
    assert [d["seq"] for d in thumbs] == [1] and isinstance(thumbs[0]["thumb"], Thumb)
    assert thumbs[0]["thumb"].w <= THUMB_W and thumbs[0]["thumb"].h <= THUMB_H
    queues = [d["queue"] for k, d in posted if k == "backlog"]
    assert queues[-1] == [1]
    p.translator = DictTranslator(EN_TEXTS)
    _drain(p, b)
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
    keys = [*seethrough.STACK_WORDS.values(), seethrough.STACK_LINES, seethrough.STACK_FINISHING]
    for code, catalog in i18n.CATALOGS.items():
        if code == "en":
            continue
        for key in keys:
            assert catalog.get(key, "").strip(), (code, key)
            assert ("{n}" in key) == ("{n}" in catalog[key]), (code, key)
