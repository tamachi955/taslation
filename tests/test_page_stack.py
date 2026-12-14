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
                          "3 paused · 24 line(s) to go", 0)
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
    assert cards(app)[1] == "1 working · 2 paused · 24 line(s) to go"
    # (with the translator on the GPU the next page is read while it is translated: two at work, the truth)
    told(app, "page_stage", seq=2, fingerprint="", stage="read", state="working")
    assert [c[0] for c in cards(app)[0]] == ["done", "working", "working", "waiting"]
    assert cards(app)[1] == "2 working · 1 paused · 24 line(s) to go"
    told(app, "page_stage", seq=2, fingerprint="", stage="read", state="done")
    told(app, "page_progress", seq=1, done=8, total=8)  # (every line in, its step not over)
    assert cards(app)[0][1] == ("working", "finishing", False, False)
    # the first done: it stays in the stack, the next at work, translated one at a time
    told(app, "page_stage", seq=1, fingerprint="", stage="translate", state="done")
    told(app, "backlog", pages=2, lines=16, paused=False, dropped=0, queue=[2, 3], sight=[3])
    told(app, "page_stage", seq=2, fingerprint="", stage="translate", state="working")
    assert [c[0] for c in cards(app)[0]] == ["done", "done", "working", "waiting"]
    assert cards(app)[1] == "1 done · 1 working · 1 paused · 16 line(s) to go"  # (as the cards go)
    # all done: the stack stays a moment, every page ticked, then goes - and the pictures with it
    for seq in (2, 3):
        told(app, "page_stage", seq=seq, fingerprint="", stage="translate", state="done")
    assert cards(app)[1] == "3 done"  # (no lines to go said of pages all finished, whatever the totals say yet)
    told(app, "backlog", pages=0, lines=0, paused=False, dropped=0, queue=[], sight=[])
    assert [c[0] for c in cards(app)[0]] == ["done"] * 4 and cards(app)[1] == "3 done"
    clock.t += LINGER_S
    assert cards(app) is None  # (nothing behind: no row, the pane as it was)
    model = app._side.model
    assert [s for s in (1, 2, 3) if model.screens[s].thumb is not None] == []
    assert model.screens[4].thumb is not None  # (the page on show's own, while it is on show)


def test_the_stack_counts_the_pages_past_those_it_shows_and_says_the_work_paused(english):
    clock = Clock()
    app = window(clock)
    for seq in range(1, 10):
        told(app, "page_stage", seq=seq, fingerprint="", stage="read", state="done" if seq < 9 else "working")
    told(app, "page_on_show", seq=9)
    told(app, "backlog", pages=8, lines=64, paused=True, dropped=0, queue=list(range(8, 0, -1)), sight=[])
    shown, words, more = cards(app)
    assert len(shown) == 1 + pn.STACK_MOST and more == 4  # (the nearest in the order of work; "+4" for the rest)
    assert words == "8 paused · 64 line(s) to go"  # (the work paused - Auto off, Stop -: every page behind paused)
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


def stack_faces(monkeypatch):
    """The faces the stack's rows are drawn with (`panes.draw_stack`'s *face*), as they are drawn."""
    faces = []
    draw = pn.draw_stack

    def noted(image, row, top, width, dpi, scheme, face):
        faces.append(face)
        return draw(image, row, top, width, dpi, scheme, face)

    monkeypatch.setattr(pn, "draw_stack", noted)
    return faces


def words_on_cards(row, face, width, dpi):
    """The words `panes.draw_stack`'s rule puts on *row*'s cards with *face* - the face this system has, whose widths
    are its own -, the page on show's first: each card's word whole where it fits on what shows of the card (left of
    its mark), else without its lines, else none."""
    quads, _more = pn.stack_layout(row.cards, row.more, width, dpi)
    chip = pn._smaller(face, pn.scaled(pn.CHIP_PX, dpi))
    inset, r = pn.scaled(3, dpi), pn.scaled(pn.MARK_PX, dpi) / 2
    out = []
    for k, (card, quad) in enumerate(zip(row.cards, quads)):
        seen_from = quad[0][0] if k == 0 else max(quad[0][0], quads[k - 1][1][0])
        room = int(quad[2][0] - inset - 2 * r) - inset - (seen_from + inset)
        out.append(next((w for w in (card.word, card.word.split(" ")[0])
                         if w and pn._text_w(chip, w) + 2 * inset <= room), ""))
    return out


@pytest.mark.parametrize("dpi", [96, 144, 192])
def test_the_cards_recede_each_further_one_smaller_turned_away_and_partly_behind_the_one_before(dpi):
    width = pn.scaled(pn.INDICATORS_W, dpi)
    stack = tuple(pn.Card(solid((200, 0, 0), (120, 90)), "waiting") for _ in range(4))
    quads, more = pn.stack_layout(stack, 0, width, dpi)
    assert len(quads) >= 3 and more == len(stack) - len(quads)
    for near, far in zip(quads, quads[1:]):
        assert far[0][0] < near[1][0]  # (partly behind the one before it)
        assert far[1][0] - far[0][0] < near[1][0] - near[0][0]  # (smaller)
        assert far[2][1] - far[1][1] < far[3][1] - far[0][1]  # (turned away: its far edge shorter than its near one)
    front = quads[0]
    assert front[1][1] == front[0][1] and front[2][1] == front[3][1]  # (the page on show faces the reader)
    assert all(q[1][0] <= width - pn.scaled(pn.PAD, dpi) for q in quads)
    _quads, told = pn.stack_layout(stack, 3, width, dpi)
    assert told == 3 + len(stack) - len(_quads)  # ("+N": those told past the stack and those that did not fit)


def test_the_stack_is_drawn_with_its_pictures_its_marks_its_words_and_a_plus_for_the_rest(monkeypatch):
    said, faces = drawn_words(monkeypatch), stack_faces(monkeypatch)
    dpi, scheme = 144, pn.DARK
    width = pn.scaled(pn.INDICATORS_W, dpi)
    stack = (pn.Card(solid((230, 30, 30), (120, 90)), "working", "working 2/10", 2, 10, True),
             pn.Card(solid((30, 230, 30), (60, 84)), "done", "done"),
             pn.Card(solid((30, 30, 230), (60, 84)), "waiting", "paused", provisional=True))
    row = pn.Row("", "1 done · 1 paused · 8 line(s) to go", "stack", cards=stack, more=2)
    picture = pn.render_column([], [row], [], width, pn.scaled(300, dpi), "en", dpi, scheme)
    rgb = picture.bgra[..., [2, 1, 0]].astype(int)
    quads, more = pn.stack_layout(stack, 2, width, dpi)
    assert more == 2 + len(stack) - len(quads)
    (x0, y0), (x1, _), (_, y1), _ = quads[0]
    centre = rgb[(y0 + y1) // 2 - 5, (x0 + x1) // 2 - 10]
    assert centre[0] > 180 and centre[1] < 80  # (the page on show's picture, whole and bright)
    if len(quads) >= 3:  # (the page behind paused: grey and dimmer)
        q = quads[2]
        far = rgb[(q[1][1] + q[2][1]) // 2, (q[0][0] + q[1][0]) // 2 + 2]
        assert abs(far[0] - far[2]) < 25 and far.max() < 200
    region = rgb[y0:y1 + 1, :]
    accent, done = np.array(scheme.accent), np.array(scheme.done)
    assert (np.abs(region - accent).sum(axis=2) < 30).any()  # (the ring of the page at work)
    assert (np.abs(region - done).sum(axis=2) < 30).any()  # (the tick of the page done)
    words = [w for _y, w in said]
    # each card's word on it by the rule, measured with the face this system has (Windows' fits "working 2/10" on the
    # page on show, a wider one "working" alone); the furthest card first, then the pages past them, then the words
    on_cards = [w for w in words_on_cards(row, faces[-1], width, dpi)[:len(quads)] if w]
    assert on_cards[0] in ("working 2/10", "working")  # (the page on show's: its lines with it where they fit)
    assert words[:len(on_cards) + 1] == [*reversed(on_cards), f"+{more}"]
    under = "".join(words[len(on_cards) + 1:]).replace(" ", "")
    assert under == "1 done · 1 paused · 8 line(s) to go".replace(" ", "")  # (in its lines)
    said.clear()  # (a single page's card, narrower: no room for its word with its lines beside its mark)
    narrow = pn.Row("", "1 paused", "stack", cards=(replace(stack[0], thumb=solid((230, 30, 30), (60, 86))),
                                                    stack[2]))
    pn.render_column([], [narrow], [], width, pn.scaled(300, dpi), "en", dpi, scheme)
    shown = [w for w in words_on_cards(narrow, faces[-1], width, dpi) if w]
    assert "working 2/10" not in shown and [w for _y, w in said] == [*reversed(shown), "1 paused"]
    assert picture.hit(5, y0 + 5) == ""  # (no click: the pane stays click-through there)
    # (where the stack's plate is in the pane's picture - the promotional video's recorder cuts it from there -: the
    # cards in it, the whole width, none without a stack row)
    sx0, sy0, sx1, sy1 = picture.stack
    assert (sx0, sx1) == (0, width) and sy0 <= min(q[1] for quad in quads for q in quad)
    assert sy1 >= max(q[1] for quad in quads for q in quad) and sy1 <= picture.size[1]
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
    keys = [*seethrough.STACK_WORDS.values(), *seethrough.STACK_COUNTS.values(), seethrough.STACK_LINES,
            seethrough.STACK_FINISHING]
    for code, catalog in i18n.CATALOGS.items():
        if code == "en":
            continue
        for key in keys:
            assert catalog.get(key, "").strip(), (code, key)
            assert ("{n}" in key) == ("{n}" in catalog[key]), (code, key)
