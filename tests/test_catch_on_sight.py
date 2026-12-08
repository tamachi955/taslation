"""A page turned past before its frame was confirmed for good, caught on sight (`taslation.backlog`, catch_on_sight on
by default): caught when its job had a gate, the viewer held its frame (`PageGate.frame_held_ms`, HELD_AT_LEAST_MS from
the frame's arrival at the capture, else from the look that captured it) and it did not look soft; worked after every
page caught for good, nothing of it stored anywhere (`_Apart`); checked at its next showing against the frame on show
(`Backlog.check_shown`): the same picture lettered from what it held at once, nothing read or asked; another or a
sharper one thrown away, the page read anew, nothing of it shown at any moment - what was apart told in numbers. The
caps let such pages go first; with the switch off everything is as before; its lines in the analysis log and their
summary. Invented lines only (`helpers`)."""
from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest
from helpers import EN_TEXTS, FakeOcr
from PIL import Image, ImageOps
from test_backlog import (Turning, _aside, _confirmed, _drain, _events, _job, _job_events, _last, _packed, _pipeline,
                          _stages, _turned, _watch_detect)

from taslation import analysis
from taslation import backlog as backlog_mod
from taslation.backlog import Backlog, Entry, Screen, Tracking, tracking_for
from taslation.cache import CacheStore
from taslation.messages import Cancelled
from taslation.pipeline import PageGate, Pipeline, keeps_answered, turn_away
from taslation.translate import DictTranslator

APART = {ja: f"Apart {en}" for ja, en in EN_TEXTS.items()}  # (what the backlog's requests answer, told apart)


def _held(ms: float = 500.0, soft: bool = False) -> PageGate:
    """A gate never confirmed whose frame the viewer held: a look *ms* after its job began on it still found it."""
    gate = PageGate(soft=soft)
    gate.shown_since -= ms / 1000.0
    gate.seen(time.monotonic())
    return gate


def _soft(image: Image.Image) -> Image.Image:
    """*image* as a viewer that draws a page soft first draws it: from a picture half its size."""
    w, h = image.size
    return image.resize((w // 2, h // 2), Image.BILINEAR).resize((w, h), Image.BILINEAR)


def _backlog_told(posted) -> dict:
    return [d for k, d in posted if k == "backlog"][-1]


def _apart_shown(fill) -> list[str]:
    """The translations held apart among the fill events *fill* ((kind, data, ...) each): lettered on the page."""
    return [str(e[1].get("text")) for e in fill
            if e[0] == "translated" and str(e[1].get("text") or "").startswith("Apart")]


def _stored_texts(p: Pipeline) -> list[str]:
    return [cb.text for page in p.cache.pages for cb in page.bubbles]


def _turned_while_reading(settings, b, image, gate, book, drop=False):
    """A page job turned away from as it reads - no look of the window's meanwhile, so its frame is seen as far as
    *gate* says -; with *drop*, the window dropped its frame first (it changed)."""
    holder: dict = {}

    class Turn(FakeOcr):
        def read(self, image_):
            text = super().read(image_)
            if self.calls == 1:
                if drop:
                    gate.drop()
                    holder["cancel"].set()
                else:
                    turn_away(holder["cancel"])
            return text

    p = _pipeline(settings, DictTranslator(EN_TEXTS), book, ocr=Turn())
    tracking = Tracking(b, p, image, gate, 7)
    holder["cancel"] = cancel = threading.Event()
    try:
        with pytest.raises(Cancelled):
            with p.page_on_show(gate) as work:
                tracking.attach(work)
                p.process(image, cancel=cancel, events=lambda kind, data: None)
        tracking.cancelled(keeps_answered(cancel), work)
    finally:
        tracking.over()
    return p, tracking


def _job_watched(p: Pipeline, b: Backlog, image, gate):
    """`_job`, with every fill event of the page kept beside what the cache held at that moment, and every call of
    `Pipeline.adopt_apart`."""
    seen: list = []
    adopted: list = []
    real_process, real_adopt = p.process, p.adopt_apart

    def process(image_, **k):
        k["events"] = lambda kind, data: seen.append((kind, data, _stored_texts(p)))
        return real_process(image_, **k)

    def adopt(units, apart):
        adopted.append(len(units))
        return real_adopt(units, apart)

    p.process, p.adopt_apart = process, adopt
    try:
        return (*_job(p, b, image, gate), seen, adopted)
    finally:
        del p.process
        del p.adopt_apart


# ------------------------------------------------------------------ what is caught on sight
def test_a_frame_held_but_never_confirmed_is_caught_on_sight_and_worked_after_the_pages_caught_for_good(
        settings, sample_page, sample_page2):
    analysis.start(None, "on")
    posted, post = _events()
    b = Backlog(post)
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1), "On sight")
    _job(p, b, sample_page2, _confirmed())  # (a page caught for good: on show, then turned past)
    _job(p, b, sample_page, _held())  # (the next: held by the viewer, turned past before its confirmation)
    good, sight = b.entries
    assert not good.provisional and sight.provisional and sight.read and sight.apart is not None
    assert b.caught_on_sight == 1 and not sight.screen.missed
    assert _last(posted, sight.screen.seq) == {"read": "done", "translate": "waiting"}
    told = _backlog_told(posted)
    assert told["pages"] == 2 and told["dropped"] == 0  # (counted with the pages behind, not as one gone by)
    stored = _stored_texts(p)  # (the line the page caught for good answered on show; none of the other's)
    assert b._rank(sight.screen.sight) < b._rank(good.screen.sight)  # (ahead of the reader, nearer ...)
    nexts: list = []
    real_next = b._next

    def watched(reads_only=False):
        got = real_next(reads_only)
        if got is not None:
            nexts.append((got[0], got[1] is sight))
        return got

    b._next = watched
    p.translator = DictTranslator(APART)
    assert _drain(p, b) == ["made", "translate", "made", "translate"]
    # (... and yet worked after the page caught for good, all of that one first)
    assert nexts == [("make", False), ("translate", False), ("make", True), ("translate", True)]
    (page,) = [page for page in p.cache.pages if page.bubbles]
    assert not page.incomplete and len(_stored_texts(p)) > len(stored)  # (the page caught for good completed ...)
    assert sight.apart.texts and all(t.startswith("Apart") for _r, t, _f, _l in sight.apart.texts.values())
    assert not b.entries and b._unchecked == {sight.screen.sight: sight} and sight.finished == "done"  # (... the
    # other's translations held apart, waiting for its check)
    assert _last(posted, sight.screen.seq) == {"read": "done", "translate": "done"}
    (line,) = [t for t in _turned(analysis.records()) if t["caught"] == "on_sight"]
    assert (line["why"], line["gate"], line["read_all"], line["missed"]) == ("not_confirmed", True, True, False)
    assert line["held_ms"] >= 400 and line["seen"] >= 1 and line["confirmed_ms"] is None
    assert "sight_why" not in line or line["sight_why"] is None


def test_a_frame_that_went_by_held_and_one_read_from_its_frame_are_caught_on_sight_and_store_nothing(
        settings, sample_page, sample_page2, monkeypatch):
    from taslation import pipeline as pipeline_mod

    monkeypatch.setattr(pipeline_mod, "size_sample", lambda reading: 20.0)  # (each line read gives the book a size)
    # (its frame changed before its confirmation, half a second on show: before, told as a page that went by too fast)
    posted, post = _events()
    b = Backlog(post)
    gate = _held()
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1, drop=gate), "Went by held")
    _job(p, b, sample_page, gate)
    (entry,) = b.entries
    assert entry.provisional and gate.gone_by == "window" and not entry.screen.missed
    assert _backlog_told(posted)["dropped"] == 0 and _backlog_told(posted)["pages"] == 1
    assert not [page for page in p.cache.pages if page.bubbles]  # (its own job's line: put back, `Provisional`)
    # turned past as it read (its read not over): its frame caught, read by the backlog - the cache only looked up
    b = Backlog(_events()[1])
    gate = PageGate()
    gate.shown_since -= 0.5
    gate.seen(gate.shown_since + 0.2)  # (a look 200 ms after its job began still found it)
    p, _tracking = _turned_while_reading(settings, b, sample_page2, gate, "Read held")
    (frame,) = b.entries
    assert frame.provisional and frame.read is None and (frame.raw is not None or frame.frame is not None)
    _packed(b)
    sizes = list(p._book_sizes)
    p.translator = DictTranslator(APART)
    assert _drain(p, b) == ["read", "translate"]
    assert not [page for page in p.cache.pages if page.bubbles] and frame.apart.texts and frame.apart.sizes
    assert frame.read and frame.units is not None and frame.raw is None and frame.frame is None
    assert list(p._book_sizes) == sizes  # (the character sizes its read sampled: held apart too)


def test_a_soft_frame_and_a_frame_a_turn_passed_through_are_not_caught_on_sight(settings, sample_page):
    analysis.start(None, "on")
    posted, post = _events()
    b = Backlog(post)
    _job(_pipeline(settings, Turning(EN_TEXTS, answer=1), "Soft held"), b, sample_page, _held(soft=True))
    _job(_pipeline(settings, Turning(EN_TEXTS, answer=1), "Soft confirmed"), b, sample_page, _confirmed(soft=True))
    assert not b.entries and b.caught_on_sight == 0
    assert [t["sight_why"] for t in _turned(analysis.records())] == ["soft", "soft"]
    assert _last(posted) == {"read": "done", "translate": "missed"}  # (the confirmed one: told so, as ever)
    # a frame a turn's animation passed through: on show half a second, but no look after its first found it again
    for drop in (False, True):
        posted, post = _events()
        b = Backlog(post)
        gate = PageGate()
        gate.shown_since -= 0.5
        gate.seen(gate.shown_since + 0.02)  # (seen 20 ms after its job began, never after)
        _turned_while_reading(settings, b, sample_page, gate, f"Passed through {drop}", drop=drop)
        assert not b.entries and b.caught_on_sight == 0
        line = _turned(analysis.records())[-1]
        assert (line["caught"], line["sight_why"]) == (False, "not_held") and line["held_ms"] < 50
        assert _stages(posted) == ([("read", "missed")] if drop else [])  # (as ever: gone by, or nothing told)


def test_a_frame_the_viewer_s_next_frame_says_was_held_is_caught_on_sight_and_the_log_tells_by_what(settings,
                                                                                                   sample_page):
    # (an owner's session of 2026-11-29: one look found the frame 27 ms after its job began, and the look that found
    # the next frame dropped it well after; the capture's frame time says the next frame came 120 ms after the job
    # began - `PageGate.shown_until`, told by `ui.live._frame_left` - and the page is caught on sight; without it and
    # with no moment of the frame's capture known, "not_held" as before)
    analysis.start(None, "on")
    for told in (False, True):
        b = Backlog(_events()[1])
        gate = PageGate()
        gate.shown_since -= 0.3
        gate.seen(gate.shown_since + 0.027)  # (the one look that found it on show)
        if told:
            gate.shown_until(gate.shown_since + 0.12)  # (the next frame came then)
        assert gate.seen_at == gate.shown_since + 0.027  # (no look: never what a request waits for, `on_show`)
        _turned_while_reading(settings, b, sample_page, gate, f"Next frame {told}", drop=True)
        line = _turned(analysis.records())[-1]
        assert line["seen"] == 1 and line["frame_ms"] is None and line["arrival_ms"] is None
        assert line["held_from"] == "job" and line["frame_held_ms"] == line["held_ms"]  # (counted from the job's start)
        assert line["seen_to_turn_ms"] == pytest.approx(line["shown_ms"] - 27.0, abs=0.2)
        if not told:
            assert not b.entries and (line["caught"], line["sight_why"]) == (False, "not_held")
            assert line["next_frame_ms"] is None and line["held_ms"] == pytest.approx(27.0, abs=0.2)
            continue
        (entry,) = b.entries
        assert entry.provisional and line["caught"] == "on_sight" and line["why"] == "not_confirmed"
        assert line["next_frame_ms"] == pytest.approx(120.0, abs=0.2)
        assert line["held_ms"] == pytest.approx(120.0, abs=0.2)


# (the seven pages refused on an owner's viewer after 2026-11-29's first change, all "not_confirmed" / "not_held": the
# ms from the job's start to the viewer's next frame - their ``held_ms`` -, with the window's own work on each frame
# before its job began 51.1-59.7 ms, ``frame_ms``, and on show 152-161 ms by the turn)
SEVEN_NEXT_FRAME_MS = (27.0, 35.8, 49.9, 29.3, 35.2, 32.0, 32.1)


@pytest.mark.parametrize("next_frame_ms", SEVEN_NEXT_FRAME_MS)
def test_the_hold_counts_from_the_frame_s_capture_and_the_seven_pages_refused_on_an_owner_s_viewer_are_caught(
        settings, sample_page, next_frame_ms):
    # (the hold counted from the job's start left out the ~55 ms the window worked on the frame before the job began:
    # each of these frames was the viewer's latest 81-110 ms from its capture, 27-50 ms from the job's start. Counted
    # from the look that captured it, each is held past HELD_AT_LEAST_MS - with the least of that work, 51.1 ms, too -
    # and caught on sight; the log keeps both figures, ``held_ms`` as before)
    analysis.start(None, "on")
    least = 51.1
    b = Backlog(_events()[1])
    gate = PageGate()
    gate.shown_since -= 0.16  # (on show 160 ms and more by its drop)
    gate.frame_at = gate.shown_since - least / 1000.0  # (the look that captured it began then)
    gate.seen(gate.shown_since + 0.015)  # (one look after its job began found it)
    gate.shown_until(gate.shown_since + next_frame_ms / 1000.0)  # (the viewer's next frame came then)
    assert gate.held_ms == pytest.approx(next_frame_ms) and gate.held_ms < backlog_mod.HELD_AT_LEAST_MS
    assert gate.held_from == "capture" and gate.frame_held_ms == pytest.approx(next_frame_ms + least)
    _turned_while_reading(settings, b, sample_page, gate, f"Seven {next_frame_ms}", drop=True)
    (entry,) = b.entries
    line = _turned(analysis.records())[-1]
    assert entry.provisional and (line["caught"], line["why"]) == ("on_sight", "not_confirmed")
    assert line["held_from"] == "capture" and line["arrival_ms"] is None
    assert line["frame_held_ms"] == pytest.approx(next_frame_ms + least, abs=0.2)
    assert line["held_ms"] == pytest.approx(next_frame_ms, abs=0.2)  # (from the job's start: as the lines before)
    assert line["next_frame_ms"] == pytest.approx(next_frame_ms, abs=0.2)
    assert line["frame_ms"] == pytest.approx(least, abs=0.2) and line["shown_ms"] >= backlog_mod.SHOWN_AT_LEAST_MS


def test_the_hold_counts_from_the_frame_s_own_arrival_where_known_and_a_turn_s_frame_is_still_not_held(settings,
                                                                                                     sample_page):
    # (`PageGate.arrived_at`, `ui.live.Look.came`: the moment the frame itself came to the capture comes before the look
    # that captured it, by as long as the window took to look; counted from it the hold is how long the frame was the
    # capture's latest - both ends taken alike on the capture's thread. A frame a turn's animation passed through is
    # the latest for one refresh, 17 ms at 60 Hz: whatever the window's work on it, never HELD_AT_LEAST_MS)
    analysis.start(None, "on")
    for case in ("held", "animation"):
        b = Backlog(_events()[1])
        gate = PageGate()
        gate.shown_since -= 0.3
        came = gate.shown_since - 0.06  # (it came 60 ms before its job began ...)
        gate.arrived_at, gate.frame_at = came, came + 0.005  # (... and the window looked at it 5 ms after it came)
        if case == "held":
            gate.shown_until(gate.shown_since + 0.03)  # (the next frame 30 ms after the job began: 90 ms held)
        else:
            gate.shown_until(came + 0.017)  # (the next frame one refresh after it: before its job even began)
        _turned_while_reading(settings, b, sample_page, gate, f"Arrival {case}", drop=True)
        line = _turned(analysis.records())[-1]
        assert line["held_from"] == "arrival" and gate.held_since == came
        assert line["arrival_ms"] == pytest.approx(5.0, abs=0.2) and line["frame_ms"] == pytest.approx(55.0, abs=0.2)
        if case == "held":
            (entry,) = b.entries
            assert entry.provisional and line["caught"] == "on_sight"
            assert line["frame_held_ms"] == pytest.approx(90.0, abs=0.2)
            assert line["held_ms"] == pytest.approx(30.0, abs=0.2)
            continue
        assert not b.entries and (line["caught"], line["sight_why"]) == (False, "not_held")
        assert line["frame_held_ms"] == pytest.approx(17.0, abs=0.2) and line["held_ms"] == 0.0


def test_a_frame_confirmed_while_the_frames_still_changed_logs_the_looks_after_its_confirmation(settings, sample_page):
    # (`ui.live._mark_stayed`: the recheck's looks tell the gate of a frame confirmed as its job began; turned past, it
    # is caught on sight by them - tests/test_early_start.py has the window's side)
    analysis.start(None, "on")
    b = Backlog(_events()[1])
    gate = PageGate()
    gate.shown_since -= 0.5
    assert gate.confirm()
    gate.settled = False
    for k in range(1, 31):
        gate.seen(gate.shown_since + 0.015 * k)  # (a look every FRAME_STEP_MS, 450 ms)
    _job(_pipeline(settings, Turning(EN_TEXTS, answer=1), "Looks after"), b, sample_page, gate)
    (entry,) = b.entries
    line = _turned(analysis.records())[-1]
    assert entry.provisional and (line["caught"], line["why"]) == ("on_sight", "not_settled")
    assert line["seen"] == 30 and line["held_ms"] == pytest.approx(450.0, abs=0.5) and line["confirmed_ms"] is not None
    assert line["seen_to_turn_ms"] >= 0 and line["next_frame_ms"] is None and line["frame_ms"] is None


def test_a_held_frame_on_show_less_than_a_page_that_went_by_is_not_caught_on_sight(settings, sample_page):
    b = Backlog(_events()[1])
    p = _pipeline(settings, DictTranslator(EN_TEXTS), "A moment held")
    tracking = Tracking(b, p, sample_page, _held(ms=60), 7)
    tracking.screen = b.screen_for(p.units_of(np.asarray(sample_page)), 36)
    least = backlog_mod.SHOWN_AT_LEAST_MS
    for shown, why in ((least - 30, "moment"), (least + 30, "no_frame")):
        tracking.turn = {"shown_ms": float(shown), "confirmed_ms": None, "held": False}
        assert not tracking._catch_on_sight(None) and tracking.sight_why == why  # (no frame given: refused there)
    assert not b.entries and b.caught_on_sight == 0


def test_a_frame_confirmed_while_the_frames_still_changed_but_held_is_caught_on_sight(settings, sample_page):
    # (pages flipped through without a stop and confirmed after SETTLE_TRIES looks: never caught for good, but its
    # frame held by the viewer - checked at its next showing like any page caught on sight)
    b = Backlog(_events()[1])
    gate = _confirmed()
    gate.settled = False
    gate.shown_since -= 0.5
    gate.seen(time.monotonic())
    _job(_pipeline(settings, Turning(EN_TEXTS, answer=1), "Not settled held"), b, sample_page, gate)
    (entry,) = b.entries
    assert entry.provisional


def test_a_stop_as_its_translation_begins_leaves_a_page_caught_on_sight_to_the_next_step(settings, sample_page,
                                                                                       monkeypatch):
    """(`_translate_apart`) A turn as the translation of a page caught on sight begins, before its first request: the
    page stays, nothing held apart yet, and the next step translates it apart (`backlog._stopped_without_a_request`,
    as for a page caught for good: tests/test_backlog.py)."""
    from test_backlog import stop_as_the_run_begins

    b = Backlog(_events()[1])
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1), "Stopped apart as it begins")
    _job(p, b, sample_page, _held())
    (entry,) = b.entries
    p.translator = DictTranslator(APART)
    assert b.step(p) == "made"
    met = stop_as_the_run_begins(monkeypatch, p)
    assert b.step(p) == "stopped" and b.entries == [entry] and met == ["_ApartHost"] and not p.translator.calls
    assert entry.provisional and not entry.apart.texts and not b._unchecked
    assert b.step(p) == "translate" and not b.entries and entry.apart.texts
    assert b._unchecked == {entry.screen.sight: entry}  # (held apart for its check at its next showing, as ever)


# ------------------------------------------------------------------ checked when shown again
def test_shown_again_as_the_same_picture_it_is_lettered_from_what_was_held_apart_nothing_read_or_asked(
        settings, sample_page, monkeypatch):
    settings.reuse_lines = True  # (the lines its requests would keep for reuse are held apart too)
    analysis.start(None, "on")
    posted, post = _events()
    b = Backlog(post)
    ocr = FakeOcr()
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1), "Same picture", ocr=ocr)
    _job(p, b, sample_page, _held())
    (entry,) = b.entries
    tally = p.line_tally.asked
    p.translator = DictTranslator(APART)
    assert _drain(p, b) == ["made", "translate"]
    apart = entry.apart
    assert apart.texts and apart.lines and apart.pairs and apart.asked > 0
    # (nothing of it anywhere a page job, the window or a save looks: the cache, its lines, the pairs, the tally)
    assert not _stored_texts(p) and len(p.cache.lines) == 0 and p.line_tally.asked == tally
    assert not any(t.startswith("Apart") for _s, t in p.context_pairs())
    calls, detected = ocr.calls, _watch_detect(p, monkeypatch)
    asked = len(p.translator.calls)
    tracking, work, result, fill = _job_events(p, b, sample_page, _confirmed())
    assert tracking.sight == "same" and tracking.reuse == "reused"
    assert not detected and ocr.calls == calls and len(p.translator.calls) == asked  # (nothing found, read or asked)
    lettered = [d["text"] for k, d in fill if k == "translated" and d.get("text")]
    assert lettered and all(t.startswith("Apart") for t in lettered)  # (lettered from what it held, at once)
    page = next(page for page in p.cache.pages if page.bubbles)
    assert not page.incomplete and all(cb.text.startswith("Apart") for cb in page.bubbles)
    assert len(p.cache.lines) > 0 and p.line_tally.asked == tally + apart.asked
    assert any(t.startswith("Apart") for _s, t in p.context_pairs())
    assert result.translated and not result.error and result.cache_misses == 0
    assert not b.entries and not b._unchecked and not b._held and b.bytes_held == 0 and b.checks == {"same": 1}
    assert _last(posted, tracking.screen.seq) == {"read": "done", "translate": "done"}
    lines = analysis.records()
    (check,) = [ln for ln in lines if ln.get("type") == "sight_check"]
    assert (check["kept"], check["why"], check["thrown_ms"], check["finished"]) == (True, "same", 0, "done")
    assert check["detail_then"] == check["detail_now"] > 0 and check["work_ms"] > 0
    page_line = [ln for ln in lines if ln.get("type") == "page"][-1]
    assert (page_line["sight"], page_line["lent"]) == ("same", "reused")


def test_shown_again_sharper_everything_it_held_goes_and_the_page_is_read_anew_none_of_it_ever_shown(
        settings, sample_page, monkeypatch):
    analysis.start(None, "on")
    posted, post = _events()
    b = Backlog(post)
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1), "Sharper picture")
    _job(p, b, _soft(sample_page), _held())  # (caught on sight from the soft picture a viewer drew first)
    (entry,) = b.entries
    p.translator = DictTranslator(APART)
    assert _drain(p, b) == ["made", "translate"]
    assert entry.apart.texts and b._unchecked == {entry.screen.sight: entry}
    seq = entry.screen.seq
    told = len(_stages(posted, seq))
    calls, detected = p.ocr.calls, _watch_detect(p, monkeypatch)
    p.translator = DictTranslator(EN_TEXTS)
    tracking, work, result, fill, adopted = _job_watched(p, b, sample_page, _confirmed())  # (its sharp picture)
    assert tracking.sight == "sharper" and tracking.reuse == "none" and tracking.screen is entry.screen
    assert detected and p.ocr.calls > calls  # (read anew)
    assert not adopted and not _apart_shown(fill)  # (nothing of what it held lettered ...)
    assert not any(t.startswith("Apart") for _k, _d, texts in fill for t in texts)  # (... nor stored, at any moment)
    assert not any(t.startswith("Apart") for t in _stored_texts(p)) and not p.cache.pages[0].incomplete
    assert entry.apart is None and entry.mark is None and entry.read is None  # (everything of it gone)
    assert not b.entries and not b._unchecked and not b._held and b.checks == {"sharper": 1}
    after = _stages(posted, seq)[told:]
    assert after[:2] == [("read", "waiting"), ("translate", "waiting")]  # (never "done" before its own job's)
    assert ("read", "working") in after and after[-1] == ("translate", "done")
    assert result.translated and not result.error
    (check,) = [ln for ln in analysis.records() if ln.get("type") == "sight_check"]
    assert (check["kept"], check["why"]) == (False, "sharper") and check["detail_now"] > check["detail_then"] > 0
    assert check["thrown_ms"] > 0 and check["thrown_ms"] == check["work_ms"]


def test_shown_again_as_another_picture_or_at_another_size_it_is_thrown_away(settings, sample_page, monkeypatch):
    analysis.start(None, "on")
    for change, why in (("size", "size"), ("pixels", "differs")):
        b = Backlog(_events()[1])
        p = _pipeline(settings, Turning(EN_TEXTS, answer=1), f"Thrown {change}")
        _job(p, b, sample_page, _held())
        p.translator = DictTranslator(APART)
        _drain(p, b)
        (entry,) = b._unchecked.values()
        image = sample_page
        if change == "size":
            w, h = sample_page.size
            image = sample_page.crop((0, 0, w, h - 2))
        else:  # (the same page units, but another picture over them: a toolbar, a highlight - its thumbnail apart)
            entry.marking.result(5)
            entry.mark.thumb = entry.mark.thumb + 8.0
            entry.mark.digest = b"other"
        p.translator = DictTranslator(EN_TEXTS)
        tracking, _work, result, fill = _job_events(p, b, image, _confirmed())
        assert tracking.sight == why and not _apart_shown(fill), change
        assert not any(t.startswith("Apart") for t in _stored_texts(p)) and b.checks == {why: 1}
        check = [ln for ln in analysis.records() if ln.get("type") == "sight_check"][-1]
        if change == "size":  # (both sizes in the line: the frame caught from, the frame on show)
            w, h = sample_page.size
            assert (check["why"], check["size_then"], check["size_now"]) == ("size", [w, h], [w, h - 2])
        else:
            assert "size_then" not in check and "unit_why" not in check  # (numbers for "size" and "units" alone)


def test_shown_again_as_other_page_units_the_check_tells_which_condition_failed_and_by_how_much(settings,
                                                                                                sample_page):
    # (two of an owner's sessions turned back once each, and the check threw the page caught on sight away as "units"
    # with nothing to say which of `same_units`'s conditions failed: the line tells it now, in numbers; a box is
    # allowed BOX_SLACK_PX now, and one a pixel further is thrown away as before - the page read anew)
    from dataclasses import replace

    analysis.start(None, "on")
    within = settings.fingerprint_max_distance
    past = backlog_mod.BOX_SLACK_PX + 1
    for change in ("box", "fingerprint", "index", "count"):
        b = Backlog(_events()[1])
        p = _pipeline(settings, Turning(EN_TEXTS, answer=1), f"Units {change}")
        _job(p, b, sample_page, _held())
        p.translator = DictTranslator(APART)
        _drain(p, b)
        (entry,) = b._unchecked.values()
        entry.marking.result(5)
        unit = entry.mark.units[0]
        x0, y0, x1, y1 = unit.box
        flipped = "".join(f"{15 - int(c, 16):x}" for c in unit.fingerprint[:12]) + unit.fingerprint[12:]
        then = {"box": [replace(unit, box=(x0 + past, y0, x1 + past, y1))],  # (caught from a pixel past the slack)
                "fingerprint": [replace(unit, fingerprint=flipped)],  # (48 bits apart)
                "index": [replace(unit, index=1)],
                "count": [unit, replace(unit, index=1)]}[change]  # (a spread, then)
        entry.mark.units = then
        p.translator = DictTranslator(EN_TEXTS)
        tracking, _work, _result, fill = _job_events(p, b, sample_page, _confirmed())
        assert tracking.sight == "units" and b.checks == {"units": 1} and not _apart_shown(fill), change
        check = [ln for ln in analysis.records() if ln.get("type") == "sight_check"][-1]
        assert (check["kept"], check["why"], check["unit_why"]) == (False, "units", change)
        assert (check["units_then"], check["units_now"], check["within"]) == (len(then), 1, within)
        assert check["unit_at"] == (None if change == "count" else 0)
        assert check["box_px"] == (past if change == "box" else 0) and check["aspect_diff"] == 0.0
        assert check["distance"] == (48 if change == "fingerprint" else 0)
        assert check["box_slack"] == backlog_mod.BOX_SLACK_PX
        named = {k: v for k, v in check.items() if isinstance(v, str)}  # (numbers else, and names of the program's)
        assert named == {"type": "sight_check", "why": "units", "unit_why": change, "finished": "done"}
    block = analysis.behind_lines(analysis.records())
    (units,) = [ln for ln in block if ln.startswith("  other page units: ")]
    assert units == (f"  other page units: at the check box 1, count 1, fingerprint 1, index 1 (box px up to {past}, "
                     f"aspect up to 0, distance up to 48, within {within})")


def test_shown_again_with_the_boxes_a_pixel_or_two_apart_the_same_picture_is_kept_and_lettered_where_it_was(
        settings, sample_page, monkeypatch):
    # (on the owner's viewer 40 of 47 checks threw the work away as "units", every one for a box 1-2 px apart - the
    # aspects 0.001-0.002 apart, the fingerprints 0-9 bits of 36 -: within BOX_SLACK_PX the picture decides, here the
    # very pixels where they were - the page where it was, its ink's edges found a pixel other -, and what it read is
    # lettered where it was read)
    from dataclasses import replace

    analysis.start(None, "on")
    slack = backlog_mod.BOX_SLACK_PX
    for px in (1, 2):
        b = Backlog(_events()[1])
        p = _pipeline(settings, Turning(EN_TEXTS, answer=1), f"Edge {px}")
        _job(p, b, sample_page, _held())
        p.translator = DictTranslator(APART)
        _drain(p, b)
        (entry,) = b._unchecked.values()
        entry.marking.result(5)
        read = sorted((r.bbox, r.text_box) for _u, rs in entry.read.values() for r in rs)
        unit = entry.mark.units[0]
        x0, y0, x1, y1 = unit.box
        entry.mark.units = [replace(unit, box=(x0, y0, x1 + px, y1 - px))]  # (two of its edges a pixel or two other)
        calls, detected = p.ocr.calls, _watch_detect(p, monkeypatch)
        tracking, work, result, fill = _job_events(p, b, sample_page, _confirmed())
        assert (tracking.sight, tracking.reuse) == ("same", "reused") and b.checks == {"same": 1}, px
        assert not detected and p.ocr.calls == calls  # (nothing found or read)
        assert _apart_shown(fill) and all(t.startswith("Apart") for t in _stored_texts(p))
        placed = sorted((r.bbox, r.text_box) for _u, rs in work.read.values() for r in rs)
        assert placed == read and sorted((r.bbox, r.text_box) for r in result.regions) == read  # (where it was read)
        check = [ln for ln in analysis.records() if ln.get("type") == "sight_check"][-1]
        assert (check["kept"], check["why"], check["box_px"], check["box_slack"]) == (True, "same", px, slack)
        assert (check["same_by"], check["moved_px"]) == ("pixels", 0) and "unit_why" not in check
    block = analysis.behind_lines(analysis.records())
    (kept,) = [ln for ln in block if ln.startswith("  kept: ")]
    assert kept == f"  kept: with the boxes apart 2 of 2 (box px up to 2, slack {slack}); found the same by pixels 2"


@pytest.mark.parametrize("touched", [False, True], ids=["very-pixels", "a-pixel-other"])
def test_shown_again_2_px_aside_what_it_read_is_placed_where_the_frame_on_show_has_the_page(settings, sample_page,
                                                                                         monkeypatch, touched):
    # (a viewer that draws the page 2 px right and 1 px lower at its next showing: every box moved by as much, the
    # very pixels found there - or, with a pixel of the paper a shade other, the same picture by its look -, and the
    # regions read on the frame caught from are lettered 2 px right and 1 px lower: where the frame on show has them)
    analysis.start(None, "on")
    b = Backlog(_events()[1])
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1), f"Aside {touched}")
    _job(p, b, sample_page, _held())
    p.translator = DictTranslator(APART)
    _drain(p, b)
    (entry,) = b._unchecked.values()
    entry.marking.result(5)
    dx, dy = 2, 1

    def moved(box):
        return (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy)

    want = sorted((moved(r.bbox), moved(r.text_box)) for _u, rs in entry.read.values() for r in rs)
    image = _aside(sample_page, dx, dy)
    if touched:  # (one pixel of the paper inside the page a shade other: not the very pixels)
        x0, y0, x1, y1 = moved(entry.mark.units[0].box)
        pixels = np.array(image)
        ys, xs = np.nonzero(pixels[y0:y1, x0:x1].min(axis=2) == 255)
        k = len(ys) // 2
        pixels[y0 + ys[k], x0 + xs[k]] = (250, 250, 250)
        image = Image.fromarray(pixels)
    calls, detected = p.ocr.calls, _watch_detect(p, monkeypatch)
    tracking, work, result, fill = _job_events(p, b, image, _confirmed())
    assert (tracking.sight, tracking.reuse) == ("same", "reused") and not detected and p.ocr.calls == calls
    assert sorted((r.bbox, r.text_box) for _u, rs in work.read.values() for r in rs) == want  # (placed: moved)
    assert sorted((r.bbox, r.text_box) for r in result.regions) == want
    lettered = [d for k, d in fill if k == "translated" and str(d.get("text") or "").startswith("Apart")]
    assert lettered and all(tuple(d["box"]) in {box for box, _t in want} for d in lettered)
    check = [ln for ln in analysis.records() if ln.get("type") == "sight_check"][-1]
    assert (check["kept"], check["box_px"], check["moved_px"]) == (True, 2, 2)
    assert check["same_by"] == ("look" if touched else "moved")
    # (what it held apart stored in its units' own terms: the cache's bubbles as caught, wherever the unit lies; and
    # its next showing on that frame lent what this one was given, kept for it once done - `keep_done`)
    assert all(t.startswith("Apart") for t in _stored_texts(p)) and _stored_texts(p)
    tracking, work, result = _job(p, b, image, _confirmed())
    assert tracking.reuse == "reused" and sorted((r.bbox, r.text_box) for r in result.regions) == want


def test_shown_again_sharper_or_as_another_picture_with_the_boxes_a_pixel_apart_it_is_thrown_away(settings,
                                                                                                  sample_page):
    # (within the slack the picture decides as before: a sharper frame, or another picture over the page units)
    from dataclasses import replace

    analysis.start(None, "on")
    for change, why in (("sharper", "sharper"), ("picture", "differs")):
        b = Backlog(_events()[1])
        p = _pipeline(settings, Turning(EN_TEXTS, answer=1), f"Apart {change}")
        _job(p, b, _soft(sample_page) if change == "sharper" else sample_page, _held())
        p.translator = DictTranslator(APART)
        _drain(p, b)
        (entry,) = b._unchecked.values()
        entry.marking.result(5)
        unit = entry.mark.units[0]
        x0, y0, x1, y1 = unit.box
        entry.mark.units = [replace(unit, box=(x0, y0, x1 + 1, y1))]  # (an edge a pixel other)
        if change == "picture":  # (another picture over them: a toolbar, a highlight - its thumbnail apart)
            entry.mark.thumb = entry.mark.thumb + 8.0
            entry.mark.digest = b"other"
        p.translator = DictTranslator(EN_TEXTS)
        tracking, _work, result, fill = _job_events(p, b, sample_page, _confirmed())
        assert tracking.sight == why and tracking.reuse == "none" and not _apart_shown(fill), change
        assert not any(t.startswith("Apart") for t in _stored_texts(p)) and b.checks == {why: 1}
        assert result.translated and not result.error
        check = [ln for ln in analysis.records() if ln.get("type") == "sight_check"][-1]
        assert (check["kept"], check["why"], check["box_px"]) == (False, why, 1) and "same_by" not in check


def test_shown_again_after_the_capture_area_changed_it_is_kept_and_after_a_setting_changed_thrown_away(settings,
                                                                                                    sample_page):
    # (6 of the 47 checks on the owner's viewer were thrown away as "settings" with no setting changed: the read
    # signature held the capture area, which the window sets from the page panels found so far and the strips along
    # its edges while no job runs (`ui.live._apply_found_margins`) - a union that grows as more pages are seen. The
    # check compares what a read depends on part by part now (`Pipeline.read_parts`): the area apart only where it
    # leaves out more than the slack along a side; a setting, the notes, the direction, the detectors, the OCR as ever)
    analysis.start(None, "on")
    slack = backlog_mod.BOX_SLACK_PX
    cases = (("grown", (12, 12, 12, 12), (0, 0, 0, 0), "same"),
             ("strip", (0, 0, 0, 0), (0, 0, slack, 0), "same"),
             ("narrower", (0, 0, 0, 0), (0, 0, slack + 5, 0), "settings"),
             ("setting", (0, 0, 0, 0), None, "settings"))
    threshold = settings.white_threshold
    for change, then, now, why in cases:
        b = Backlog(_events()[1])
        p = _pipeline(settings, Turning(EN_TEXTS, answer=1), f"Area {change}")
        p.set_margins(then)
        _job(p, b, sample_page, _held())
        p.translator = DictTranslator(APART)
        _drain(p, b)
        if now is not None:
            p.set_margins(now)
        else:
            p._base_settings.white_threshold = threshold - 1
        p.translator = DictTranslator(EN_TEXTS)
        tracking, _work, result, fill = _job_events(p, b, sample_page, _confirmed())
        assert tracking.sight == why and bool(_apart_shown(fill)) == (why == "same"), change
        assert tracking.reuse == ("reused" if why == "same" else "none") and result.translated
        check = [ln for ln in analysis.records() if ln.get("type") == "sight_check"][-1]
        parts = {k: check.get(k) for k in ("sig_parts", "settings_apart", "area_px")}
        assert parts == {"grown": {"sig_parts": None, "settings_apart": None, "area_px": 12},
                         "strip": {"sig_parts": None, "settings_apart": None, "area_px": slack},
                         "narrower": {"sig_parts": ["area"], "settings_apart": None, "area_px": slack + 5},
                         "setting": {"sig_parts": ["settings"], "settings_apart": ["white_threshold"],
                                     "area_px": None}}[change], change
    settings.white_threshold = threshold
    block = analysis.behind_lines(analysis.records())
    (parts_line,) = [ln for ln in block if ln.startswith("  read's parts: ")]
    assert parts_line == ("  read's parts: apart at 2 checks: area 1, settings 1 (settings: white_threshold 1); the "
                          "capture area changed at 3 checks (up to 12 px; kept 2)")


def test_a_page_caught_on_sight_looked_back_at_and_turned_past_again_unconfirmed_keeps_its_entry(settings,
                                                                                                  sample_page):
    # (a quick look back before the backlog translated it: the same picture found, its read lent to the job - which
    # keeps nothing, its frame never confirmed -, and the page turned past again: its entry stays as it was, the
    # translation to do once, from what it read)
    b = Backlog(_events()[1])
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1), "Looked back")
    _job(p, b, sample_page, _held())
    (entry,) = b.entries
    regions = entry.regions
    tracking, _work, _result = _job(p, b, sample_page, _held())
    assert (tracking.sight, tracking.reuse) == ("same", "reused")
    assert b.entries == [entry] and entry.regions is regions and not entry.adopted and b.caught_on_sight == 2
    assert not _stored_texts(p)  # (what the second job answered: put back, as the first's)
    p.translator = DictTranslator(APART)
    assert _drain(p, b) == ["made", "translate"]
    tracking, _work, _result = _job(p, b, sample_page, _confirmed())  # (shown at rest: lettered from it)
    assert tracking.sight == "same" and _stored_texts(p) and all(t.startswith("Apart") for t in _stored_texts(p))
    assert b.checks == {"same": 2}


# ------------------------------------------------------------------ the caps
def test_at_the_caps_a_page_caught_on_sight_goes_first_and_never_pushes_out_one_caught_for_good(
        settings, sample_page, sample_page2, monkeypatch):
    analysis.start(None, "on")
    posted, post = _events()
    b = Backlog(post)
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1), "Capped on sight")
    _job(p, b, sample_page, _held())
    (sight,) = b.entries
    monkeypatch.setattr(backlog_mod, "UNIT_CAP", b.unit_total)  # (its units fill the cap)
    _job(p, b, sample_page2, _confirmed())  # (a page caught for good needs the room: the one caught on sight goes)
    (good,) = b.entries
    assert not good.provisional and sight.apart is None and sight.read is None and b.let_go_on_sight == 1
    assert sight.screen.missed and _last(posted, sight.screen.seq) == {"read": "missed", "translate": "missed"}
    assert _backlog_told(posted)["dropped"] == 1  # (now a page that went by: read when shown again)
    _job(p, b, sample_page, _held())  # (shown again and turned past, held: no room but a page caught for good's)
    assert b.entries == [good] and b.refused == "caps" and b.caught_on_sight == 1
    lines = analysis.records()
    (let_go,) = [ln for ln in lines if ln.get("type") == "sight_let_go"]
    assert let_go["why"] == "caps" and let_go["work_ms"] == 0 and let_go["screen"] == sight.screen.seq
    line = _turned(lines)[-1]
    assert (line["caught"], line["why"], line["sight_why"]) == (False, "not_confirmed", "caps")


def test_the_page_caught_on_sight_last_in_the_order_of_work_goes_first_and_none_pushes_out_a_nearer_one(
        monkeypatch):
    b = Backlog(lambda kind, **data: None)
    monkeypatch.setattr(backlog_mod, "UNIT_CAP", 3)

    def entry(sight: int, provisional: bool) -> Entry:
        screen = Screen(sight, f"{sight:080x}", 0.7)
        b.screens.append(screen)
        e = Entry(screen, 7, units=[object()], provisional=provisional)
        b.entries.append(e)
        return e

    good, behind, ahead = entry(1, False), entry(2, True), entry(5, True)
    here = Screen(3, "f" * 80, 0.7)  # (the page on show: 2 is behind the reader, 5 ahead of it)
    b.screens.append(here)
    b.show(here)
    with b._lock:
        assert b._make_room(0, 1)  # (for a page caught for good: the one behind the reader goes, last in the order)
    assert b.entries == [good, ahead] and behind.screen.missed
    good2 = Entry(Screen(4, "e" * 80, 0.7), 7, units=[object()])
    b.entries.append(good2)
    with b._lock:
        assert not b._make_room(0, 1, after=b._rank(6))  # (one caught on sight farther on: no room made for it)
        assert b.entries == [good, ahead, good2]
        assert b._make_room(0, 1, after=b._rank(4))  # (one nearer the reader than 5: 5 goes)
        assert b.entries == [good, good2]
        assert not b._make_room(0, 2)  # (pages caught for good alone: none goes, for anything)
    assert b.entries == [good, good2] and b.let_go_on_sight == 2


# ------------------------------------------------------------------ the switch, measuring, the log
@pytest.mark.parametrize("went_by", [False, True])
def test_with_catch_on_sight_off_a_held_frame_is_as_before(settings, sample_page, went_by):
    analysis.start(None, "on")
    settings.catch_on_sight = False
    posted, post = _events()
    b = Backlog(post)
    gate = _held()
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1, drop=gate if went_by else None), f"Off {went_by}")
    _job(p, b, sample_page, gate)
    assert not b.entries and not b._unchecked and b.caught_on_sight == 0 and b.bytes_held == 0
    assert _stages(posted) == ([("read", "missed")] if went_by else [])  # (as before: gone by, or nothing told)
    assert not [page for page in p.cache.pages if page.bubbles]
    line = _turned(analysis.records())[-1]
    assert (line["caught"], line["why"], line["sight_why"]) == (False, "not_confirmed", "off")


def test_while_measuring_a_page_caught_on_sight_is_worked_over_the_session_s_stores_alone(settings, sample_page,
                                                                                         tmp_path):
    book = "Measured on sight"
    normal = CacheStore(settings.cache_dir).open(book, "fake")
    Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS), cache=normal).process(sample_page)
    before, stamp = normal.path.read_bytes(), normal.path.stat().st_mtime_ns
    analysis.start(None, "on")
    stores = tmp_path / "session" / "_stores"
    own = CacheStore(stores / "cache").open(book, "fake")
    p = Pipeline(settings, ocr=FakeOcr(), translator=Turning(EN_TEXTS, answer=1), cache=own)
    p.measuring, p.measure_stores = True, stores
    posted, post = _events()
    window = SimpleNamespace(pipeline=p, _post=post, selected=SimpleNamespace(hwnd=7))
    gate = _held()
    tracking = tracking_for(window, sample_page, gate)
    b = window._backlog
    _job(p, b, sample_page, gate, tracking=tracking)
    assert len(b.entries) == 1 and b.entries[0].provisional  # (caught on sight, as in normal reading)
    p.translator = DictTranslator(APART)
    assert _drain(p, b) == ["made", "translate"]
    assert not [page for page in own.pages if page.bubbles]  # (held apart there too)
    gate = _confirmed()
    tracking, _work, result = _job(p, b, sample_page, gate, tracking=tracking_for(window, sample_page, gate))
    assert tracking.sight == "same" and result.cache_misses == 0
    assert all(cb.text.startswith("Apart") for page in own.pages for cb in page.bubbles) and own.pages[0].bubbles
    assert normal.path.read_bytes() == before and normal.path.stat().st_mtime_ns == stamp  # (untouched)
    lines = analysis.records()
    assert [t["caught"] for t in _turned(lines)] == ["on_sight"]
    assert [c["why"] for c in lines if c.get("type") == "sight_check"] == ["same"]


def test_the_log_sums_up_the_pages_caught_on_sight_with_their_checks(settings, sample_page, sample_page2,
                                                                     monkeypatch):
    analysis.start(None, "on")
    b = Backlog(_events()[1])
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1), "Summed up")
    third = ImageOps.mirror(sample_page2)  # (a page never shown again)
    for image in (sample_page2, _soft(sample_page), third):
        p.translator = Turning(EN_TEXTS, answer=1)
        _job(p, b, image, _held())
    assert len(b.entries) == 3 and len(b.screens) == 3
    p.translator = DictTranslator(APART)
    _drain(p, b)
    p.translator = DictTranslator(EN_TEXTS)
    assert _job(p, b, sample_page2, _confirmed())[0].sight == "same"
    assert _job(p, b, sample_page, _confirmed())[0].sight == "sharper"
    lines = analysis.records()
    block = analysis.behind_lines(lines)
    assert block[0] == "behind the reader: pages turned past 3, caught for good 0, caught on sight 3, not caught 0"
    assert block[1].startswith("  caught on sight: checked 2 (kept 1, thrown away 1: sharper 1), let go over the caps "
                               "0, never shown again 1; work thrown away ")
    assert block[1].endswith(" s") and block[2].startswith("  steps 6 ")
    summary = analysis.summary_lines(lines)
    assert block[0] in summary and block[1] in summary
