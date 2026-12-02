"""The cut of PLaMo's earlier pairs handled by the work behind the reader (``warm_cut``, the default "on" since 2.0.0):
a cut pending (`Pipeline.cut_pending`) has the beginning the next request starts from computed at once in the window's
own warming's steps (`Pipeline.warm_cut`, `warm_prefix`), once per cut - as the translation whose pairs left it ends,
beside the taking up of the page read beside it (`backlog._CutWarming`), else as the next step of its own
(`backlog.Backlog._warm`), before the page that step would work on, and by a page job that finds it pending while its
page is read (`Pipeline.warm_for_page`, its first request ending it); a request of that work whose beginning the server
does not hold is computed in the same steps first (`backlog.stepped_behind`, `PlamoTranslator.stepped`), its own
request then the very one sent without them; a turn or a job waiting stops any of them within the step in the server,
and no warming begins once a job waits (the fault of the first measurement: a warming begun after the turn, waited for
whole, 1.3 to 1.6 s); with the model on the processor, or "off", the steps and the requests are those before it.
Against a fake llama-server served by a fake engine (tests/fake_llama_server.py, tests/fake_engine.py); invented lines
only."""
from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest
from helpers import FakeOcr
from PIL import Image
from test_behind_read_ahead import Reader, _backlog, pages  # noqa: F401 - the three pages turned past
from test_plamo import by_prompt, generates, stub  # noqa: F401 - the fake server and its fixture
from test_warm_ahead import _loaded

from taslation import analysis
from taslation import backlog as backlog_mod
from taslation.config import ConfigError, Settings
from taslation.pipeline import Pipeline
from taslation.translate.base import CONTEXT_CUT_TO, CONTEXT_GROWS_TO, SentPair, context_fits
from taslation.translate.llama_http import without_bos
from taslation.translate.plamo import BOS, WARM_LEAST, earlier_pairs, pfml_ends

ROOT = Path(__file__).resolve().parent.parent
PAIRS = [(f"これは{i}番目の長めの台詞ですよね。", f"This is the somewhat longer line number {i}.")
         for i in range(CONTEXT_GROWS_TO)]
STEP_S = 0.4  # (a step in the fake server: every request waits this long before its answer, ``before_first``)


def _english(prompt: str) -> str:
    """An English line for each line of a request's last input (a real translation: an earlier pair for the requests
    after it); a warming step's answer is cut to one token whatever it is."""
    if not prompt.endswith("<|plamo:msg|>"):
        return "A line."
    last = prompt.rsplit("<|plamo:msg|>", 2)[-2].split("<|plamo:tag|>")[0]
    return "\n".join(f"Said a line of {len(line)} letters." for line in last.split("\n"))


def _steps(requests):
    return [r for r in requests if r.get("n_predict") == 1]


def _asked(requests):
    return [r for r in requests if r.get("n_predict") != 1]


def _setup(settings, pages, stub, warm="on", gpu=True, pairs=PAIRS, book="Warm", ahead="off"):  # noqa: F811
    """A pipeline whose translator is PLaMo over the fake server (served on the GPU, or with *gpu* False on the
    processor), its earlier pairs *pairs*, and a backlog holding *pages* turned past (read ahead *ahead*: "off", one
    step at a time); ``warm_cut`` *warm*."""
    server, url = stub
    server.answer = by_prompt(_english)
    settings.warm_cut = warm
    tr = _loaded(server, url, gpu=gpu, seed=7)
    p, b, _posted = _backlog(settings, pages, tr, Reader(), book, ahead=ahead, device="gpu" if gpu else "cpu")
    p._grown.extend([SentPair(a, e) for a, e in pairs])
    server.requests.clear()
    return server, tr, p, b


def _held(p, tr, server):
    """The beginning the pairs of *p* give the next request computed, so that the server holds it (nothing stepped
    before that request); the server's record emptied."""
    tr.warm_prefix(str(p.premises()), p._grown.peek(context_fits(tr, p.premises())))
    server.requests.clear()


def _expected_beginning(tr, key) -> str:
    """The prompt a warming of the cut *key* (`Pipeline._cut_key`: the premises' text, the pairs cut back) ends with."""
    notes, pairs = key
    return without_bos(pfml_ends(tr.target_code, tr._context(notes),
                                 earlier_pairs(list(pairs)[-tr.history_pairs:]))[-1], BOS)


# ------------------------------------------------------------------ the setting
def test_the_setting_is_on_by_default_and_said_in_the_example_and_both_manuals(tmp_path):
    assert Settings().warm_cut == "on" and Settings(warm_cut="off").warm_cut == "off"
    with pytest.raises(ConfigError):
        Settings(warm_cut="yes").validate()
    path = tmp_path / "taslation.toml"
    path.write_text('warm_cut = "off"\n', encoding="utf-8")
    loaded = Settings.from_toml(path)
    assert loaded.warm_cut == "off" and loaded.ignored_keys == ()
    assert backlog_mod.warms_cut(type("P", (), {"settings": Settings()})())
    assert not backlog_mod.warms_cut(type("P", (), {"settings": loaded})())
    assert not backlog_mod.warms_cut(type("P", (), {"settings": object()})())  # (a stand-in's settings: nothing)
    assert 'warm_cut = "on"' in (ROOT / "taslation.toml.example").read_text(encoding="utf-8")
    for manual in ("docs/MANUAL.md", "docs/MANUAL.ja.md"):
        text = (ROOT / manual).read_text(encoding="utf-8")
        assert "`warm_cut" in text and 'warm_cut = "on"' in text, manual
    from taslation.ui.dialogs import settings as dialog

    assert "warm_cut" not in dialog.KEYS  # (the file's alone)


# ------------------------------------------------------------------ the cut warmed as the translation ends
@pytest.mark.parametrize("ahead", ["off", "on"])
def test_a_cut_left_pending_by_a_translation_is_warmed_as_it_ends(settings, pages, stub, ahead):  # noqa: F811
    """A translation that grows the pairs past 60 leaves a cut pending; its own step warms the beginning (the premises
    and the pairs cut back, in steps of one token each) as soon as its last request is answered - with the read ahead
    on, beside the taking up of the page read beside it, which is kept - and only once; no step of its own comes for
    it, and the translation after it starts from that very beginning, nothing stepped before it. The translation's
    line in the analysis log says so (before, the next step warmed it: a turn between the two found it pending)."""
    server, tr, p, b = _setup(settings, pages, stub, pairs=PAIRS[:CONTEXT_GROWS_TO - 1], ahead=ahead)
    assert not p.cut_pending() and not p.cut_to_warm()
    analysis.start(None, "on")
    try:
        did: list[str] = []
        key = None
        for _ in range(30):
            before = len(server.requests)
            pending = p.cut_pending()
            got = b.step(p)
            if not got:
                break
            did.append(got)
            if not pending and p.cut_pending():  # (this step's translation left the cut pending)
                assert got == "translate" and key is None
                key = p._cut_key()
                mine = server.requests[before:]
                last = max(i for i, r in enumerate(mine) if r.get("n_predict") != 1)
                warmed = mine[last + 1:]  # (after the translation's last request: the warming's steps alone)
                assert warmed and _steps(warmed) == warmed
                assert warmed[-1]["prompt"] == _expected_beginning(tr, key)
                assert not p.cut_to_warm() and p.cut_pending()  # (warmed once; the cut itself is the request's)
                cut_at, sent = len(server.requests), len(warmed)
        lines = [ln for ln in analysis.records() if ln.get("type") == "behind"]
        said = analysis.behind_lines(analysis.records())
    finally:
        analysis.stop()
    assert key is not None and "warmed" not in did and not b.entries
    assert did == (["read", "translate"] * 3 if ahead == "off" else ["read", "translate", "translate", "translate"])
    after = server.requests[cut_at:]
    first = _asked(after)[0]
    assert first["prompt"].startswith(_expected_beginning(tr, key)) and after[0] is first  # (nothing stepped first)
    assert p._grown.cuts == 1
    warm, = [ln for ln in lines if ln.get("warm_why")]
    assert warm["step"] == "translate" and warm["warm_why"] == "done" and warm["warm_steps"] == sent >= 2
    assert warm["warm_tokens"] > 0 and warm["warm_ms"] > 0 and warm["outcome"] == "done" and "warm" in warm["stages"]
    assert not [ln for ln in lines if ln["step"] == "warm"]
    if ahead == "on":
        assert warm["ahead_read"] == "kept" and b.aheads == {"kept": 2}
    assert any(row.startswith("  warming of a cut: 1 (0 steps of their own, 1 as a translation ended; done 1)")
               for row in said), said
    assert b.warms == {"warmed": 1}


def test_a_turn_stops_the_warming_as_a_translation_ends_within_one_step(settings, pages, stub):  # noqa: F811
    """The translation done, its warming under way (each of its steps STEP_S in the fake server): a turn stops it
    after the step in the server, no other sent, the step "translate" (the translation is whole) within under two
    steps, the turn's wait counted once, to that step's end; the next step warms what is left as a step of its own,
    extending what the server holds."""
    server, tr, p, b = _setup(settings, pages, stub, pairs=PAIRS[:CONTEXT_GROWS_TO - 1])
    _held(p, tr, server)
    assert b.step(p) == "read"
    real = tr._warm_step

    def slow(prompt):  # (the warming's steps alone take STEP_S: the translation's requests answer at once)
        if threading.current_thread().name == backlog_mod.CUT_WARM_THREAD:
            server.before_first = STEP_S
        return real(prompt)

    tr._warm_step = slow
    out: list[str] = []
    thread = threading.Thread(target=lambda: out.append(b.step(p)), daemon=True)
    thread.start()
    end = time.monotonic() + 5
    while not _steps(server.requests) and time.monotonic() < end:
        time.sleep(0.002)
    assert len(_steps(server.requests)) == 1 and p.cut_pending()
    stopped = time.monotonic()
    p.behind_stop.set()
    thread.join(5)
    waited = time.monotonic() - stopped
    assert out == ["translate"] and len(_steps(server.requests)) == 1
    assert waited < 1.75 * STEP_S, waited
    assert b.warms == {"stopped": 1} and len(b.waits) == 1 and b.waits[-1] < 1.75 * STEP_S
    first = _steps(server.requests)[0]["prompt"]
    server.before_first = 0.0
    assert p.cut_to_warm() and b.step(p) == "warmed"
    rest = _steps(server.requests)[1:]
    assert rest and rest[0]["prompt"].startswith(first) and len(rest[0]["prompt"]) > len(first)
    assert b.warms == {"stopped": 1, "warmed": 1}


# ------------------------------------------------------------------ the cut warmed as a step of its own
def test_a_cut_left_pending_otherwise_is_warmed_by_the_next_step_before_its_page(settings, pages, stub):  # noqa: F811
    """A cut pending as a step begins (a page job's pairs left it, say): the step warms it, not the next page, once;
    the translation after it starts from that very beginning. Its line in the analysis log is a step "warm"."""
    server, tr, p, b = _setup(settings, pages, stub, pairs=[*PAIRS, *PAIRS[:1]])
    key = p._cut_key()
    assert p.cut_to_warm() and key is not None
    analysis.start(None, "on")
    try:
        assert b.step(p) == "warmed"
        sent = len(server.requests)
        assert sent >= 2 and _steps(server.requests) == server.requests
        assert server.requests[-1]["prompt"] == _expected_beginning(tr, key) and not p.cut_to_warm()
        did = [b.step(p) for _ in range(6)]
        lines = [ln for ln in analysis.records() if ln.get("type") == "behind"]
        said = analysis.behind_lines(analysis.records())
    finally:
        analysis.stop()
    assert did == ["read", "translate"] * 3 and p._grown.cuts == 1
    first = _asked(server.requests)[0]
    assert first["prompt"].startswith(_expected_beginning(tr, key)) and server.requests[sent] is first
    warm, = [ln for ln in lines if ln["step"] == "warm"]
    assert warm["warm_why"] == "done" and warm["warm_steps"] == sent and warm["warm_ms"] > 0
    assert warm["warm_tokens"] > 0 and warm["outcome"] == "done" and "screen" not in warm
    assert any(row.startswith("  warming of a cut: 1 (1 steps of their own, 0 as a translation ended; done 1)")
               for row in said), said
    assert b.warms == {"warmed": 1}


def test_a_job_waiting_begins_no_warming(settings, pages, stub):  # noqa: F811
    """A cut pending while a job waits for the worker (the turned page's job queued): the warming sends nothing and
    the step ends at once - the worker takes the job. Before, a warming begun after the turn was waited for whole."""
    server, tr, p, b = _setup(settings, pages, stub, pairs=[*PAIRS, *PAIRS[:1]])
    assert p.cut_to_warm()
    t0 = time.monotonic()
    assert b.step(p, lambda: True) == "stopped"
    assert time.monotonic() - t0 < STEP_S and server.requests == [] and p.cut_to_warm()  # (warmed at a later step)


@pytest.mark.parametrize("by", ["turn", "job"])
def test_a_turn_or_a_job_stops_the_warming_within_the_step_in_the_server(settings, pages, stub, by):  # noqa: F811
    """Each step of the warming takes STEP_S in the fake server; stopped right after the server got the first step -
    by the window at a turn (`ui.live._stop_behind`: the step's `Preempt`) or by the worker before a job
    (`Pipeline.stop_warm`) -, the step ends with that step's answer: no second step sent, a wait of under two steps.
    The next step warms what is left, extending what the server holds."""
    server, tr, p, b = _setup(settings, pages, stub, pairs=[*PAIRS, *PAIRS[:1]])
    server.before_first = STEP_S
    out: list[str] = []
    thread = threading.Thread(target=lambda: out.append(b.step(p)), daemon=True)
    thread.start()
    end = time.monotonic() + 5
    while not server.requests and time.monotonic() < end:
        time.sleep(0.002)
    assert len(server.requests) == 1 and b.doing == "warm"
    stopped = time.monotonic()
    if by == "turn":
        p.behind_stop.set()
    else:
        p.stop_warm()
    thread.join(5)
    waited = time.monotonic() - stopped
    assert out == ["stopped"] and len(server.requests) == 1  # (the step under way answered, no other sent)
    assert waited < 1.75 * STEP_S, waited  # (one step at the most: two would be 2 x STEP_S)
    assert b.waits and b.waits[-1] < 1.75 * STEP_S and b.warms == {"stopped": 1}
    first = server.requests[0]["prompt"]
    server.before_first = 0.0
    assert b.step(p) == "warmed"
    rest = server.requests[1:]
    assert rest and rest[0]["prompt"].startswith(first) and len(rest[0]["prompt"]) > len(first)
    assert b.warms == {"stopped": 1, "warmed": 1}


# ------------------------------------------------------------------ the page job's own warming
def test_a_page_job_warms_a_cut_pending_while_its_page_is_read_and_its_first_request_ends_it(settings, pages,
                                                                                            stub):  # noqa: F811
    """A cut pending as the reader turns (the turn's own stop left it, say): the page job's warming computes its
    beginning in steps while the page is read; the page's first request ends it (the step in the server answered, no
    other sent), extends what it computed and is the very request sent without it."""
    server, tr, p, b = _setup(settings, pages, stub, pairs=[*PAIRS, *PAIRS[:1]])
    key = p._cut_key()
    assert key is not None and p.cut_beginning() == key
    server.before_first = STEP_S  # (each request STEP_S in the fake server: the page's comes during the first step)
    assert p.warm_for_page()
    thread = p._warm_thread
    assert thread.name == "taslation-warm-page"
    end = time.monotonic() + 5
    while not server.requests and time.monotonic() < end:
        time.sleep(0.002)
    notes = p.premises()
    pairs = p._grown.peek(context_fits(tr, notes))
    asked = tr.translate_page(["新しい頁の最初の台詞です。"], pairs, notes=str(notes))  # (the page's first request)
    server.before_first = 0.0
    thread.join(5)
    assert asked and not thread.is_alive() and p.warm_facts["why"] == "stopped" and p.warm_facts["steps"] >= 1
    steps, request = _steps(server.requests), _asked(server.requests)
    assert len(request) == 1 and server.requests[-1] is request[0] and len(steps) == p.warm_facts["steps"]
    assert all(b2["prompt"].startswith(a["prompt"]) for a, b2 in zip(steps, steps[1:]))
    assert request[0]["prompt"].startswith(steps[-1]["prompt"])
    assert _expected_beginning(tr, key).startswith(steps[-1]["prompt"])  # (its beginning, part of it computed)
    assert p._cut_warmed is None and p.cut_pending()  # (stopped: not taken as warmed; the cut is the page's own)
    server.requests.clear()
    other = _loaded(server, stub[1], seed=7)  # (the request a translator that never warmed sends)
    other.translate_page(["新しい頁の最初の台詞です。"], pairs, notes=str(notes))
    assert _asked(server.requests)[-1] == request[0]


class _Standing:
    """A translator that grows its pairs, warms and serves its model on the GPU (or with *gpu* False on the processor),
    each warming held until *hold* is set and recorded with what ends it."""

    name = "plamo"
    grows_context = True

    def __init__(self, hold: threading.Event, gpu: bool = True):
        self.calls: list[tuple[str, list, threading.Event]] = []
        self.hold, self.gpu = hold, gpu

    def context_fits(self, pairs, notes=""):
        return True

    def gpu_share(self, model=None):
        return 1.0 if self.gpu else 0.0

    def warm_prefix(self, notes, pairs, stop=None):
        self.calls.append((notes, list(pairs), stop))
        self.hold.wait(5)
        return {"why": "stopped" if stop is not None and stop.is_set() else "", "steps": 1}

    def translate_page(self, texts, context=(), notes="", **kw):
        return [f"EN {t}" for t in texts]


@pytest.mark.parametrize("case", ["pending", "translate False", "ahead of its showing", "off", "processor",
                                  "no cut pending", "warmed already"])
def test_a_page_job_warms_only_a_cut_pending_not_warmed_and_ends_its_warming_with_the_job(settings, case):
    """`Pipeline.process` (the page job) warms the cut's beginning - the very pairs its first request takes - only
    for a page on show that translates, ``warm_cut`` "on", the model on the GPU, a cut pending not warmed yet; the
    job's end stops that warming (what is left is the work behind the reader's), and a page job never waits for it."""
    hold = threading.Event()
    settings.warm_cut = "off" if case == "off" else "on"
    tr = _Standing(hold, gpu=case != "processor")
    p = Pipeline(settings, ocr=FakeOcr(), translator=tr)
    p._grown.extend([SentPair(a, e) for a, e in (PAIRS[:40] if case == "no cut pending" else [*PAIRS, *PAIRS[:5]])])
    if case == "warmed already":
        p._cut_warmed = p._cut_key()
    image = Image.new("RGB", (40, 30), "white")
    t0 = time.monotonic()
    try:
        p.process(image, use_cache=False, translate=case != "translate False", timed=case != "ahead of its showing")
        took = time.monotonic() - t0
    finally:
        hold.set()
    if case != "pending":
        assert tr.calls == [] and p._page_warm is None
        return
    (notes, pairs, stop), = tr.calls
    assert notes == str(p.premises()) and pairs == p._grown.peek() and len(pairs) == CONTEXT_CUT_TO
    assert stop.is_set() and p._page_warm is None and took < 4  # (stopped at the job's end, never waited for)
    p._warm_thread.join(5)
    assert p._cut_warmed is None and p.cut_to_warm()  # (stopped: the work behind the reader warms what is left)


# ------------------------------------------------------------------ the backlog's requests stepped
def _translated(settings, pages, stub, warm, gpu=True, book="Stepped"):  # noqa: F811
    """The backlog's steps over *pages* with 40 earlier pairs the server does not hold (no cut pending), and what the
    server was asked."""
    server, tr, p, b = _setup(settings, pages, stub, warm=warm, gpu=gpu, pairs=PAIRS[:40], book=book)
    assert not p.cut_pending()
    did = []
    for _ in range(30):
        got = b.step(p)
        if not got:
            break
        did.append(got)
    return did, list(server.requests)


def test_a_backlog_request_whose_beginning_the_server_does_not_hold_is_stepped_and_sent_as_ever(settings, pages,
                                                                                               stub):  # noqa: F811
    """With 40 earlier pairs the server holds nothing of, the backlog's first request has its beginning computed in
    steps of one token first, each extending the one before, the last its beginning up to the last earlier pair; the
    requests themselves are, byte for byte, those of "off" (prompts, seeds, sampling), and the steps the same."""
    on, asked_on = _translated(settings, pages, stub, "on", book="On")
    stub[0].requests.clear()
    off, asked_off = _translated(settings, pages, stub, "off", book="Off")
    assert on == off == ["read", "translate"] * 3
    assert _steps(asked_off) == [] and _asked(asked_on) == asked_off
    steps = []
    for r in asked_on:
        if r.get("n_predict") == 1:
            steps.append(r)
            continue
        break
    assert len(steps) >= 2 and all(b["prompt"].startswith(a["prompt"]) for a, b in zip(steps, steps[1:]))
    first = _asked(asked_on)[0]
    assert first["prompt"].startswith(steps[-1]["prompt"]) and len(first["prompt"]) > len(steps[-1]["prompt"])
    assert len(_steps(asked_on)) == len(steps)  # (the later requests extend the first: the server holds them)


def test_a_turn_stops_a_stepped_request_within_one_step_and_sends_no_request(settings, pages, stub):  # noqa: F811
    """A turn while the backlog's request is being stepped: the step under way is answered, no other step and not
    the request itself sent; the translation step ends "stopped" within one step."""
    server, tr, p, b = _setup(settings, pages, stub, pairs=PAIRS[:40])
    assert b.step(p) == "read"
    server.requests.clear()
    server.before_first = STEP_S
    out: list[str] = []
    thread = threading.Thread(target=lambda: out.append(b.step(p)), daemon=True)
    thread.start()
    end = time.monotonic() + 5
    while not server.requests and time.monotonic() < end:
        time.sleep(0.002)
    assert len(_steps(server.requests)) == 1 and b.doing == "translate"
    stopped = time.monotonic()
    p.behind_stop.set()
    thread.join(5)
    waited = time.monotonic() - stopped
    assert out == ["stopped"] and len(server.requests) == 1 and _asked(server.requests) == []
    assert waited < 1.75 * STEP_S, waited


# ------------------------------------------------------------------ off, and the processor: as before
def test_off_has_the_steps_and_requests_of_before(settings, pages, stub):  # noqa: F811
    """"off": a cut pending is not warmed (the steps read and translate alone, the cut the first request's own), and
    no request is stepped; the requests are those of "on" without its warming steps where nothing was pending."""
    server, tr, p, b = _setup(settings, pages, stub, warm="off", pairs=[*PAIRS, *PAIRS[:1]])
    assert p.cut_pending() and not p.cut_to_warm() and p._cut_key() is None
    did = [b.step(p) for _ in range(6)]
    assert did == ["read", "translate"] * 3 and b.step(p) == ""
    assert _steps(server.requests) == [] and b.warms == {} and p._grown.cuts >= 1


def test_on_the_processor_nothing_is_warmed_nor_stepped(settings, pages, stub):  # noqa: F811
    """With the model served on the processor (a step of 75 to 100 tokens takes 1 to 1.5 s there), "on" changes
    nothing: no warming step, no request stepped, the very requests of "off"."""
    server, tr, p, b = _setup(settings, pages, stub, gpu=False, pairs=[*PAIRS, *PAIRS[:1]], book="Cpu on")
    assert p.cut_pending() and not p.cut_to_warm()
    did = [b.step(p) for _ in range(6)]
    on = list(server.requests)
    server2, tr2, p2, b2 = _setup(settings, pages, stub, warm="off", gpu=False, pairs=[*PAIRS, *PAIRS[:1]],
                                  book="Cpu off")
    did2 = [b2.step(p2) for _ in range(6)]
    assert did == did2 == ["read", "translate"] * 3 and _steps(on) == [] and on == list(server2.requests)
    assert b.warms == {}


def test_the_stepping_is_left_where_the_server_holds_the_beginning(stub):  # noqa: F811
    """A request asked `stepped` whose beginning the server holds but for fewer than WARM_LEAST tokens: no step."""
    server, url = stub
    tr = _loaded(server, url)
    computed: list = []
    tr.translate_page(["二"], PAIRS[:40], computed=computed)
    server.requests.clear()
    with tr.stepped():
        tr.translate_page(["三"], [*PAIRS[:40], *computed])
    assert _steps(server.requests) == [] and len(_asked(server.requests)) == 1
    assert WARM_LEAST > 0 and CONTEXT_CUT_TO < CONTEXT_GROWS_TO
