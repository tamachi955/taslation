"""A page unit's lines sent to the translator as soon as they are read (`taslation.streaming.LineStream`), in the
window's page job: the requests that stand are those the request made after the reading would have made - the same
prompts (history, joined runs, the Japanese after a line, glossary and names) and draws -, and the page, its cache,
the pairs that only grow and the names are what that request leaves; the runs asked too soon are taken back (their
requests aside, nothing of them lasts and nothing of their lettering stays on show); nothing is asked before the frame
was seen on show; a page stopped while it is read puts back what its lines changed. A stand-in for PLaMo's server
that answers from the prompt; invented lines only."""
from __future__ import annotations

import threading
import time

import numpy as np
import pytest
from helpers import EN_TEXTS, FakeOcr
from test_early_start_pipeline import _state
# (the engine's fake machine; imported with the module, before any test's fixture stands in for the real start)
from test_llama_server import REAL_SPAWN, REAL_STOP, Clock, Machine

from taslation import llama_server as ls
from taslation import pipeline as pipeline_mod
from taslation import streaming
from taslation.cache import CacheStore
from taslation.llama_server import Engine, Launch
from taslation.messages import Cancelled
from taslation.pipeline import PageGate, Pipeline
from taslation.regions import TextRegion
from taslation.translate.models import PLAMO
from taslation.translate.plamo import PlamoTranslator

NAME_LINE = "芦藤（あしふじ）が来た。"  # (a name with its reading: the book's names learn it from any answer)
TEXTS = [NAME_LINE, "芦藤さんはどこ？", "今日はいい天気だね", "ありがとう", "どこへ行くの", "大丈夫だよ", "まだ終わってない"]


class SlowOcr(FakeOcr):
    """`FakeOcr` that takes a while per crop, so that the first answers come while the unit is still read."""

    def __init__(self, texts=None, delay: float = 0.03):
        super().__init__(texts)
        self.delay = delay

    def read(self, image):
        time.sleep(self.delay)
        return super().read(image)


def english(source: str) -> str:
    return EN_TEXTS.get(source, f"Some words, {len(source)} of them.")


class Recorded(PlamoTranslator):
    """PLaMo with the server's answer made here: each request's prompt and draw kept (with the run of the stream it
    belongs to), an answer per bubble after *delay* seconds, cancelled as a request is."""

    def __init__(self, delay: float = 0.02):
        super().__init__(url="http://127.0.0.1:9", seed=None)
        self.delay = delay
        self.asked: list[tuple[str, int, int | None, float]] = []
        self.ensure_loaded = lambda cancel=None, on_slow=None: None  # type: ignore[method-assign]

    def _generate(self, prompt, max_tokens, offset=0, cancel=None, on_slow=None):
        token = streaming.current_token()
        end = time.monotonic() + self.delay
        while time.monotonic() < end:
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            time.sleep(0.002)
        self.asked.append((prompt, offset, token, time.monotonic()))
        source = prompt.rsplit("<|plamo:msg|>", 2)[-2].split("<|plamo:tag|>")[0]
        return "\n".join(english(part) for part in source.split("\n"))


def _pipeline(settings, book: str, texts=TEXTS, delay: float = 0.02) -> Pipeline:
    cache = CacheStore(settings.cache_dir).open(book, "plamo")
    return Pipeline(settings, ocr=SlowOcr(texts), translator=Recorded(delay), cache=cache)


def _read(p: Pipeline, page, streamed: bool, monkeypatch, gate=None, cancel=None):
    """*page* read as the window's page job reads it, its lines streamed or not: the events and the result."""
    monkeypatch.setattr(streaming, "STREAM_LINES", streamed)
    events: list[tuple[str, dict]] = []
    cancel = cancel or threading.Event()
    with p.page_on_show(gate):
        result = p.process(page.copy(), events=lambda kind, data: events.append((kind, dict(data))), cancel=cancel)
    return events, result


def _read_stopped(p: Pipeline, page, monkeypatch, cancel=None) -> list[tuple[str, dict]]:
    """*page* read with its lines streamed, as `_read`, by a page job that stops (Cancelled): its events."""
    monkeypatch.setattr(streaming, "STREAM_LINES", True)
    events: list[tuple[str, dict]] = []
    with pytest.raises(Cancelled):
        with p.page_on_show(None):
            p.process(page.copy(), events=lambda kind, data: events.append((kind, dict(data))),
                      cancel=cancel or threading.Event())
    return events


def _kept_requests(p: Pipeline) -> list[tuple[str, int]]:
    """The requests that count: those of runs not taken back."""
    gone = {t for log in p.stream_log for t in log["tokens_taken_back"]}
    return [(prompt, offset) for prompt, offset, token, _t in p.translator.asked if token not in gone]


def _page(result):
    from judge_order_check import fingerprint

    return fingerprint(result.regions), np.asarray(result.image).tobytes()


def _shown_early_at_end(events) -> list[int]:
    """The regions whose last lettering before the finished page came from the drafts layer."""
    last: dict[int, bool] = {}
    for kind, data in events:
        if kind == "translated":
            last[data["index"]] = bool(data.get("early")) and not data.get("early_end")
        elif kind == "page":
            break
    return [i for i, early in last.items() if early]


@pytest.fixture(autouse=True)
def _tools_path():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
    yield


def test_streamed_lines_make_the_same_requests_and_leave_the_same_page(settings, sample_page, monkeypatch):
    a = _pipeline(settings, "Alone")
    events_a, result_a = _read(a, sample_page, False, monkeypatch)
    b = _pipeline(settings, "Streamed")
    events_b, result_b = _read(b, sample_page, True, monkeypatch)
    log = b.stream_log[-1]
    assert log["lines_sent_early"] > 0 and log["early_lettered"] > 0  # (the lines did leave before the unit was read)
    assert [x[:2] for x in a.translator.asked] == _kept_requests(b)
    assert _page(result_a) == _page(result_b)
    sa, sb = _state(a), _state(b)
    assert sa == sb and a.translator.draws() == b.translator.draws() and a.book_names.state() == b.book_names.state()
    assert NAME_LINE.split("（")[0] in b.book_names.held  # (a name was learnt: the glossary is in the prompts)
    assert _shown_early_at_end(events_b) == [] and log["early_left"] == 0
    assert log["final_from_taken_back"] == 0
    first_a = next(i for i, (k, _d) in enumerate(events_a) if k == "translated")
    first_b = next(i for i, (k, _d) in enumerate(events_b) if k == "translated")
    reads_before = lambda events, n: sum(1 for k, _d in events[:n] if k == "read")  # noqa: E731
    assert reads_before(events_b, first_b) < reads_before(events_a, first_a)  # (lettered before the reading ended)


def _reversed_order(self, rgb, unit_box, regions):
    """The final reading order unlike the order before the reading: the lines read as text the other way round."""
    text = [r for r in regions if r.status == "untranslated" and r.source_text]
    rest = [r for r in regions if not (r.status == "untranslated" and r.source_text)]
    regions[:] = text[::-1] + rest
    for i, r in enumerate(regions):
        r.order = i


def test_runs_asked_too_soon_are_taken_back_and_nothing_of_them_lasts(settings, sample_page, monkeypatch):
    monkeypatch.setattr(Pipeline, "_order_read", _reversed_order)
    a = _pipeline(settings, "Alone")
    _events_a, result_a = _read(a, sample_page, False, monkeypatch)
    b = _pipeline(settings, "Streamed")
    events_b, result_b = _read(b, sample_page, True, monkeypatch)
    log = b.stream_log[-1]
    assert log["runs_taken_back"] > 0 and log["first_taken_back"]
    # the requests that count are the request's own: history, glossary (the name learnt from a line taken back is
    # not in the prompts of the lines before it now) and draws put back
    assert [x[:2] for x in a.translator.asked] == _kept_requests(b)
    assert _page(result_a) == _page(result_b)
    assert _state(a) == _state(b) and a.translator.draws() == b.translator.draws()
    assert a.book_names.state() == b.book_names.state()
    # nothing of a line taken back on show once the page is finished, nor in what the page keeps
    assert _shown_early_at_end(events_b) == [] and log["early_left"] == 0 and log["final_from_taken_back"] == 0
    withdrawn = [d for k, d in events_b if k == "translated" and d.get("withdrawn")]
    assert withdrawn and all(d["text"] == "" or not d.get("early") or d.get("early_end") for d in withdrawn)


def test_a_line_the_book_already_translates_is_lettered_while_the_page_is_read(settings, sample_page, monkeypatch):
    # (read once: the book's lines learn the page's; read again, out of the cache, with two lines new)
    again = TEXTS[:3] + ["新しい台詞だ", "もう一つの台詞"] + TEXTS[5:]

    def twice(p: Pipeline, streamed: bool):
        _read(p, sample_page, streamed, monkeypatch)
        for page in list(p.cache.pages):
            p.cache.remove(page.fingerprint)
        p.shown_pages.clear()
        p.ocr = SlowOcr(again)
        p.translator.asked.clear()
        return _read(p, sample_page, streamed, monkeypatch)

    settings.reuse_lines = True  # (the default; the tests' settings turn it off)
    a = _pipeline(settings, "Served alone")
    events_a, result_a = twice(a, False)
    b = _pipeline(settings, "Served streamed")
    events_b, result_b = twice(b, True)
    served = {r.translated_text for r in result_b.regions if getattr(r, "reused_text", "")}
    assert served and 0 < len(a.translator.asked)  # (some lines reused, the new ones asked)
    assert [x[:2] for x in a.translator.asked] == _kept_requests(b)
    assert _page(result_a) == _page(result_b)
    early = {d["text"] for k, d in events_b if k == "translated" and d.get("early") and not d.get("early_end")}
    assert served and served <= early  # (the reused ones lettered on the drafts layer, asked nothing)
    log = b.stream_log[-1]
    assert log["early_withdrawn"] == 0 and log["early_left"] == 0 and _shown_early_at_end(events_b) == []


def test_a_page_stopped_while_it_is_read_puts_back_what_its_lines_changed(settings, sample_page, monkeypatch):
    p = _pipeline(settings, "Stopped", delay=0.01)

    def lasting():
        state = _state(p)
        return ([state[k] for k in ("pages", "lines", "context", "grown", "names")], p.translator.draws(),
                p.book_names.state())

    before = lasting()
    cancel = threading.Event()
    real = p._ocr_regions

    def stopped_late(*a, **k):  # (the stop comes as the reading ends: lines have been answered by then)
        out = real(*a, **k)
        time.sleep(0.2)
        cancel.set()
        return out

    monkeypatch.setattr(p, "_ocr_regions", stopped_late)
    events = _read_stopped(p, sample_page, monkeypatch, cancel=cancel)
    assert p.translator.asked  # (lines were asked while the page was read)
    assert lasting() == before
    log = p.stream_log[-1]
    assert log["outcome"] == "stopped" and log["why_taken_back"] == "stopped"
    # (and nothing they lettered stays on show: the stopped page shows what it lettered itself - here nothing)
    assert log["early_lettered"] > 0 and log["early_left"] == 0 and _shown_early_at_end(events) == []


def test_a_page_stopped_after_its_request_leaves_nothing_on_the_drafts_layer(settings, sample_page, monkeypatch):
    # (the unit's request made through the stream, and the page stopped right after it - while the drafts' thread was
    # still lettering the layer, before it came to the layer's end: the drafts not begun are dropped with the page)
    import taslation.pipeline as pipeline_module

    early_draft = pipeline_module.PageFill._early_draft

    def slow_draft(self, *a):
        time.sleep(0.05)
        return early_draft(self, *a)

    def stopped(*a, **k):
        raise Cancelled()

    monkeypatch.setattr(pipeline_module.PageFill, "_early_draft", slow_draft)
    monkeypatch.setattr(pipeline_module, "ask_again_romanised", stopped)  # (the step after the request)
    p = _pipeline(settings, "Stopped after", delay=0.01)
    events = _read_stopped(p, sample_page, monkeypatch)
    log = p.stream_log[-1]
    assert log["outcome"] == "done" and log["early_lettered"] > 0  # (the unit was asked, lines lettered early)
    assert log["early_left"] == 0 and _shown_early_at_end(events) == []  # (nothing of the layer still on show)


def test_nothing_is_asked_before_the_frame_was_seen_on_show(settings, sample_page, monkeypatch):
    p = _pipeline(settings, "Gate")
    gate = PageGate()
    out: dict = {}

    def job():
        try:
            out["result"] = _read(p, sample_page, True, monkeypatch, gate=gate)
        except BaseException as e:  # noqa: BLE001
            out["error"] = e

    thread = threading.Thread(target=job)
    thread.start()
    time.sleep(1.0)  # (read by now, its lines known)
    assert p.translator.asked == []
    seen = time.monotonic()
    gate.seen(seen)
    thread.join(30.0)
    assert "error" not in out and p.translator.asked and min(t for *_x, t in p.translator.asked) >= seen

    dropped = _pipeline(settings, "Dropped")
    gate = PageGate()
    out.clear()

    def job_dropped():
        try:
            _read(dropped, sample_page, True, monkeypatch, gate=gate)
        except BaseException as e:  # noqa: BLE001
            out["error"] = e

    thread = threading.Thread(target=job_dropped)
    thread.start()
    time.sleep(0.3)
    gate.drop()  # (the frame changed before a look found it on show)
    thread.join(30.0)
    assert isinstance(out.get("error"), Cancelled) and dropped.translator.asked == []


# --- which runs may leave (`LineStream._runs_known`), told region by region ---------------------------------------
def _region(text: str, row: int, col: int = 0) -> TextRegion:
    y0, x0 = 120 * row, 400 * col
    return TextRegion(x0, y0, x0 + 300, y0 + 100, np.full((100, 300), 255, np.uint8), (x0 + 50, y0 + 20, x0 + 250, y0 + 80),
                      status="untranslated", source_text=text)


class _Unit:
    index, box = 0, (0, 0, 800, 1200)


def _stream(settings, regions) -> streaming.LineStream:
    p = Pipeline(settings, ocr=None, translator=Recorded())
    stream = streaming.LineStream(p, _Unit(), regions, None, threading.Event(), None, True, None)
    stream._start = lambda: None  # (no sender: only what may leave is looked at)
    return stream


def _wanted(stream) -> list[tuple[str, ...]]:
    return [spec.lines for spec, _regions in stream.wanted]


def test_a_run_s_spec_holds_a_kind_only_where_the_request_says_it():
    def spec(kind):
        return streaming.RunSpec(["ドキッ"], [{"kind": kind, "page": 0} if kind else {"page": 0}], [])

    assert spec("") == spec("shout") == spec("text")  # (the same request: PLaMo is not told those kinds)
    assert spec("sfx") != spec("") and spec("sfx").dicts() == [{"page": 0, "kind": "sfx"}]


def test_a_line_leaves_once_judged_and_an_open_line_waits_for_its_next_one(settings):
    regions = [_region("今日はいい天気だね", 0), _region("どこへ行く時は電車で", 1), _region("駅まで行くんだ", 2)]
    stream = _stream(settings, regions)
    stream.judged(regions[0])
    assert _wanted(stream) == [("今日はいい天気だね",)]
    stream.judged(regions[1])  # (ends open: whether it goes on depends on the next line)
    assert _wanted(stream) == [("今日はいい天気だね",)]
    stream.judged(regions[2])  # (near it: the two are one sentence, one request)
    assert _wanted(stream) == [("今日はいい天気だね",), ("どこへ行く時は電車で", "駅まで行くんだ")]


def test_a_model_candidate_not_judged_yet_holds_the_lines_after_it(settings):
    regions = [_region("ありがとう", 0), _region("大丈夫だよ", 1), _region("まだ終わってない", 2)]
    regions[1].from_model = True
    stream = _stream(settings, regions)
    stream.judged(regions[0])
    stream.judged(regions[2])
    assert _wanted(stream) == [("ありがとう",)]
    stream.judged(regions[1])
    assert _wanted(stream) == [("ありがとう",), ("大丈夫だよ",), ("まだ終わってない",)]


def test_a_classical_candidate_not_read_yet_holds_the_lines_after_it_unless_text_read_covers_it(settings):
    # (the layout model's candidates are read first, the classical ones after them: one that turns out to be text
    # would come before the lines after it in the unit's order - they wait for its reading, and nothing is taken back)
    regions = [_region("ありがとう", 0), _region("大丈夫だよ", 1), _region("まだ終わってない", 2), _region("じゃあね", 3)]
    regions[0].from_model = regions[2].from_model = regions[3].from_model = True
    covered = _region("ありがとう", 0)  # (a classical box of the first one's lettering: left out unread at its turn)
    order = [regions[0], covered, regions[1], regions[2], regions[3]]
    stream = _stream(settings, order)
    stream.judged(regions[0])
    assert _wanted(stream) == [("ありがとう",)]  # (the covered candidate holds nothing)
    stream.judged(regions[2])
    stream.judged(regions[3])
    assert _wanted(stream) == [("ありがとう",)]  # (the second candidate, classical, not read: the rest waits)
    covered.status = "repeated"
    stream.judged(covered)
    stream.judged(regions[1])  # (text: in its place, before the lines held)
    assert _wanted(stream) == [("ありがとう",), ("大丈夫だよ",), ("まだ終わってない",), ("じゃあね",)]
    assert stream.sent == [] and stream.back_to is None
    stream.read_done()
    log = stream.close()
    assert log["lines_held"] == 2 and all(ms >= 0 for ms in log["held_ms"])  # (two the earlier rule had sent)


def test_with_the_page_the_lines_leave_in_the_order_the_unit_will_have_once_read(settings):
    # (`Pipeline._order_read` orders the regions read as text among themselves once the unit is read, which may differ
    # from the order before the reading: the lines known are put in that order, a candidate not read yet among them)
    left, right = _region("じゃあね", 0, 0), _region("ありがとう", 0, 1)
    stream = _stream(settings, [left, right])
    stream.rgb = np.full((1200, 800, 3), 255, np.uint8)
    stream.judged(left)
    assert _wanted(stream) == []  # (the right one, not read yet, comes first on a page read from the right)
    stream.judged(right)
    assert _wanted(stream) == [("ありがとう",), ("じゃあね",)]
    regions = [left, right]
    stream.pipeline._order_read(stream.rgb, _Unit.box, regions)
    assert [r.source_text for r in regions] == ["ありがとう", "じゃあね"]  # (the order the request has)
    assert stream.log["order_ms"] >= 0


def _at(text: str, x0: int, y0: int, x1: int, y1: int) -> TextRegion:
    return TextRegion(x0, y0, x1, y1, np.full((y1 - y0, x1 - x0), 255, np.uint8), (x0 + 10, y0 + 10, x1 - 10, y1 - 10),
                      status="untranslated", source_text=text)


def test_a_line_whose_place_depends_on_a_candidate_not_read_yet_waits_for_it(settings):
    # (a tall classical candidate between two bubbles puts them in one row, the right one first; were it no text, the
    # bubbles are two rows, the upper one first: a line leaves only where both orders begin with it)
    upper, lower = _at("じゃあね", 0, 0, 300, 100), _at("ありがとう", 400, 150, 700, 250)
    tall = _at("", 310, 0, 390, 250)
    upper.from_model = lower.from_model = True
    stream = _stream(settings, [lower, tall, upper])
    stream.rgb = np.full((1200, 800, 3), 255, np.uint8)
    stream.judged(lower)
    assert _wanted(stream) == []  # (first with the tall one text, second without it: nothing yet)
    stream.judged(upper)
    assert _wanted(stream) == []
    tall.status = "dropped"
    stream.judged(tall)
    stream.read_done()
    assert _wanted(stream) == [("じゃあね",), ("ありがとう",)]
    regions = [lower, tall, upper]
    stream.pipeline._order_read(stream.rgb, _Unit.box, regions)
    assert [r.source_text for r in regions[:2]] == ["じゃあね", "ありがとう"]  # (the order the request has)


def test_a_line_lettering_the_place_of_one_before_it_is_not_sent(settings):
    # (once the unit is read, of two regions read as text that letter one place the first stays: `_ocr_regions`)
    first, again, other = _region("ありがとう", 0), _region("ありがと", 0), _region("またね", 1)
    first.from_model = True
    stream = _stream(settings, [first, again, other])
    stream.rgb = np.full((1200, 800, 3), 255, np.uint8)
    for r in (first, again, other):
        stream.judged(r)
    stream.read_done()
    assert _wanted(stream) == [("ありがとう",), ("またね",)]


def test_a_full_joined_run_waits_for_the_line_after_it(settings):
    texts = ["それで", "あの時に", "駅で会った人が", "いい人だった"]  # (three that go on, then the fourth)
    regions = [_region(t, k) for k, t in enumerate(texts)]
    stream = _stream(settings, regions)
    for r in regions[:3]:
        stream.judged(r)
    assert _wanted(stream) == []  # (three joined, the third goes on: the line after it is their request's too)
    stream.judged(regions[3])
    wanted = stream.wanted
    assert [spec.lines for spec, _r in wanted][0] == tuple(texts[:3]) and wanted[0][0].follow == (texts[3],)


def test_a_request_under_way_is_cancelled_when_its_run_is_taken_back(settings, monkeypatch):
    monkeypatch.setattr(streaming, "HOLD_FOR_CLASSICAL", False)  # (the earlier rule: a run sent too soon)
    first, second = _region("ありがとう", 0), _region("大丈夫だよ", 1)
    p = Pipeline(settings, ocr=None, translator=Recorded(delay=1.0))
    stream = streaming.LineStream(p, _Unit(), [first, second], None, threading.Event(), None, True, None)
    try:
        stream.judged(second)  # (the classical candidate before it not read yet: no text so far)
        deadline = time.monotonic() + 2.0
        while stream.flight is None and time.monotonic() < deadline:
            time.sleep(0.005)
        gone = stream.flight
        assert gone is not None and gone.spec.lines == ("大丈夫だよ",)  # under way
        took_back = time.monotonic()
        stream.judged(first)  # (text after all, before it: the run sent no longer begins the lines)
        while not (gone.redo.is_set() and stream.flight is not gone) and time.monotonic() < deadline:
            time.sleep(0.002)
        assert stream.flight is not gone and time.monotonic() - took_back < 0.2  # (cancelled, not answered)
        while len(p.translator.asked) < 2 and time.monotonic() < took_back + 5.0:
            time.sleep(0.01)
    finally:
        stream.read_done()
        log = stream.close()
    assert not gone.done and gone in stream.taken_back and gone.token in log["tokens_taken_back"]
    assert all(token != gone.token for _p, _o, token, _t in p.translator.asked)  # (no answer of it came)
    # what was asked after the take-back: the lines in their order, the first from the session as it was at the start
    asked = [prompt.rsplit("<|plamo:msg|>", 2)[-2].split("<|plamo:tag|>")[0] for prompt, *_x in p.translator.asked]
    assert asked[:2] == ["ありがとう", "大丈夫だよ"]
    assert p.translator.asked[0][0].count("<|plamo:msg|>") == p.translator.asked[1][0].count("<|plamo:msg|>") - 2


def test_a_line_read_later_before_the_ones_sent_takes_them_back(settings, monkeypatch):
    monkeypatch.setattr(streaming, "HOLD_FOR_CLASSICAL", False)  # (the earlier rule: a run sent too soon)
    regions = [_region("ありがとう", 0), _region("大丈夫だよ", 1), _region("まだ終わってない", 2)]
    stream = _stream(settings, regions)
    stream.judged(regions[0])
    stream.judged(regions[2])
    sent = [streaming._Sent(spec, rs, stream.session.mark(), False) for spec, rs in stream.wanted]
    stream.sent.extend(sent)
    stream.judged(regions[1])  # (a classical candidate before the second one sent: text after all)
    assert stream.back_to == 1 and sent[1].redo.is_set() and not sent[0].redo.is_set()
    with stream.lock:
        stream._apply_back()
    assert stream.sent == sent[:1] and stream.taken_back == sent[1:]


def test_a_unit_that_asks_nothing_after_all_takes_back_every_run_sent_and_says_why(settings):
    regions = [_region("ありがとう", 0), _region("大丈夫だよ", 1)]
    stream = _stream(settings, regions)
    for r in regions:
        stream.judged(r)
    sent = [streaming._Sent(spec, rs, stream.session.mark(), False) for spec, rs in stream.wanted]
    stream.sent.extend(sent)
    stream.discard("every line reused")
    log = stream.close()
    assert stream.sent == [] and stream.taken_back == sent and log["outcome"] == "discarded"
    assert log["runs_taken_back"] == 2 and log["first_taken_back"]
    assert log["why_taken_back"] == "nothing asked: every line reused"


# --- lines that lettering set across, read again once the unit is read, may leave out (`HOLD_FOR_PROSE`) -----------
def _lettering(text: str, box: tuple[int, int, int, int], kind: str = "bubble", char: float = 0.0) -> TextRegion:
    """A region read as text whose text box is *box* (its region 10 px round it), of *kind*, its reading's largest
    character *char* px."""
    x0, y0, x1, y1 = box
    r = TextRegion(x0 - 10, y0 - 10, x1 + 10, y1 + 10, np.full((y1 - y0 + 20, x1 - x0 + 20), 255, np.uint8), box,
                   status="untranslated", source_text=text, kind=kind)
    r.char_size = char
    return r


def _reading_stream(settings, regions) -> streaming.LineStream:
    """`_stream` with readers (`Pipeline._prose` reads nothing without them) and the page (the order foreseen)."""
    p = Pipeline(settings, ocr=FakeOcr(), translator=Recorded())
    stream = streaming.LineStream(p, _Unit(), regions, None, threading.Event(), None, True, None)
    stream._start = lambda: None  # (no sender: only what may leave is looked at)
    stream.rgb = np.full((1200, 800, 3), 255, np.uint8)
    return stream


def _bubbles_and_lines_across() -> list[TextRegion]:
    """Two columns in bubbles at the top (the right one first), and under them, far from them, a line set across on
    the page with a year in it and two lines across under it (the classical text blocks cut a paragraph so)."""
    return [_lettering("ありがとう", (500, 20, 560, 280)), _lettering("大丈夫だよ", (300, 20, 360, 280)),
            _lettering("2026年の春", (100, 600, 700, 640), "text", 20.0),
            _lettering("二人は駅で会った", (100, 660, 700, 700), "text", 20.0),
            _lettering("それが始まりだった", (100, 720, 700, 760), "text", 20.0)]


def test_lines_set_across_round_an_anchor_wait_for_the_final_request_and_the_lines_before_them_leave(settings):
    # (`Pipeline._prose` may read the three again as one paragraph and leave them out as its repeats: sent early, they
    # were taken back at the end - held, nothing is; the columns far from them leave as soon as they are read)
    regions = _bubbles_and_lines_across()
    stream = _reading_stream(settings, regions)
    for r in regions:
        stream.judged(r)
    assert _wanted(stream) == [("ありがとう",), ("大丈夫だよ",)]
    stream.read_done()  # (they wait for the final request, made once `_prose` has decided)
    assert _wanted(stream) == [("ありがとう",), ("大丈夫だよ",)]
    assert all(stream.pipeline.prose_anchor(r) and stream.pipeline.prose_reach(r) is not None for r in regions[2:])
    assert stream.close()["lines_held_prose"] == 3


def test_a_line_let_go_is_not_held_again_by_an_anchor_read_after_it(settings):
    # (a column in a closed block on the page may be a piece of a paragraph across; let go before the anchor near it
    # was read, it may have been sent: holding it then would take it back whatever `_prose` does)
    block = _lettering("まさかね", (520, 380, 570, 560), "text-on-page")
    anchor = _lettering("2026年の春", (100, 600, 700, 640), "text", 20.0)
    stream = _reading_stream(settings, [block, anchor])
    stream.judged(block)
    assert _wanted(stream) == [("まさかね",)]
    stream.judged(anchor)  # (its reach meets the block)
    assert stream.pipeline.prose_may_take(block, [stream.pipeline.prose_reach(anchor)])
    assert _wanted(stream) == [("まさかね",)]
    assert stream.close()["lines_held_prose"] == 1


def test_a_column_in_a_bubble_with_latin_letters_or_digits_leaves_as_early_as_any_line(settings):
    # (an anchor of `_prose` for its Latin letters or digits, but a column in a closed bubble: no line set across that
    # `_prose` takes lies round it, and it leaves nothing read as text out there - the lines leave as before)
    regions = [_lettering("OKだよ", (500, 20, 560, 280)), _lettering("10年たった", (400, 20, 460, 280)),
               _lettering("大丈夫だよ", (300, 20, 360, 280))]
    stream = _reading_stream(settings, regions)
    for r in regions:
        stream.judged(r)
    assert _wanted(stream) == [("OKだよ",), ("10年たった",), ("大丈夫だよ",)]
    assert all(stream.pipeline.prose_anchor(r) and stream.pipeline.prose_reach(r) is None for r in regions[:2])
    assert stream.close()["lines_held_prose"] == 0


def test_without_the_hold_for_lines_set_across_they_leave_as_before(settings, monkeypatch):
    monkeypatch.setattr(streaming, "HOLD_FOR_PROSE", False)  # (the rule until 2026-12-05)
    regions = _bubbles_and_lines_across()
    stream = _reading_stream(settings, regions)
    for r in regions:
        stream.judged(r)
    assert _wanted(stream) == [("ありがとう",), ("大丈夫だよ",), ("2026年の春",),
                               ("二人は駅で会った",), ("それが始まりだった",)]
    assert stream.close()["lines_held_prose"] == 0


def _fake_machine(monkeypatch) -> Machine:
    """This computer as `llama_server` sees it, faked as tests/test_llama_server.py fakes it (its `Machine`): no process
    is started, stopped or looked at, no server asked."""
    m = Machine()
    monkeypatch.setattr(ls, "_spawn", REAL_SPAWN)  # (over the fake Popen below: conftest refuses the real one)
    monkeypatch.setattr(ls, "stop_server", REAL_STOP)
    for name, fake in (("process_info", m.info), ("descendants", lambda pid, started: []), ("ask_to_stop", m.ask),
                       ("wait_exit", m.wait), ("terminate", m.terminate), ("pinned", m.pinned),
                       ("priority_class", m.get_class), ("set_priority_class", m.set_class), ("health", m.health),
                       ("_free_port", m.free_port), ("small_gpu", lambda: True), ("_register_exit", lambda: None)):
        monkeypatch.setattr(ls, name, fake)
    monkeypatch.setattr(ls.subprocess, "Popen", m.popen)
    monkeypatch.setattr(ls, "LOAD_WAIT_S", 5.0)
    monkeypatch.setattr(ls, "POLL_S", 0.001)
    return m


def _forget(engine) -> None:
    """*engine* forgotten, never stopped (its processes are the fake machine's), as tests/test_llama_server.py does."""
    engine._closing.set()
    engine._clear()
    ls._live_tokens.discard(engine._token)
    ls._engines.discard(engine)


def test_a_runs_cancel_is_waited_on_as_an_event_and_a_restart_waits_on_it(monkeypatch, tmp_path):
    """(the rule for a request without an answer, `translate.chat`) A run's request's cancel is waited on where the
    restart of a server that gave no answer waits on it (`llama_server.Engine.restart`: its wait for the server it
    started again): it had no ``wait``, and that restart failed for a run. On a fake machine: nothing started."""
    page, own = threading.Event(), threading.Event()
    either = streaming._Either(page, own)
    began = time.monotonic()
    assert either.wait(0.06) is False and time.monotonic() - began >= 0.05
    threading.Timer(0.05, page.set).start()  # (the page's cancel: looked at between the waits)
    began = time.monotonic()
    assert either.wait(5.0) is True and time.monotonic() - began < 2.0
    alone = streaming._Either(None, own)
    threading.Timer(0.05, own.set).start()
    assert alone.wait() is True and alone.wait(0) is True

    machine = _fake_machine(monkeypatch)
    exe, model = tmp_path / "engine" / "llama-server.exe", tmp_path / "plamo.gguf"
    exe.parent.mkdir()
    exe.write_bytes(b"")
    model.write_bytes(b"")
    clock = Clock()
    engine = Engine(tmp_path / "state", exe, clock=clock, idle_thread=False)
    try:
        assert engine.serve(Launch.make(model, PLAMO.id, 4096, True)) is not None
        machine.plan = ["loading"]  # (the server started again never comes)
        page, own = threading.Event(), threading.Event()
        threading.Timer(0.3, page.set).start()  # (the page's cancel, while the restart waits for the new server)
        began = time.monotonic()
        assert engine.restart(streaming._Either(page, own)) is False and engine.failure is None  # (cancelled)
        assert 0.25 <= time.monotonic() - began < 2.0 and len(machine.started) == 2
        clock.advance(ls.RESTART_GAP_S + 1)
        clock.step = 1.0  # (the machine's time runs: the start's bound, LOAD_WAIT_S, comes)
        quiet = streaming._Either(threading.Event(), threading.Event())
        assert engine.restart(quiet) is False and engine.failure.code == ls.CODE_NO_ANSWER  # (waited to its bound)
        assert len(machine.started) == 3
    finally:
        _forget(engine)
