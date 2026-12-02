"""The cut of PLaMo's earlier pairs handled by the work behind the reader (``warm_cut``, the default "on" since 2.0.0):
a cut pending after a step (`Pipeline.cut_pending`) has the beginning the next request starts from computed as the
next step of its own (`backlog.Backlog._warm`, `Pipeline.warm_cut`: the window's own warming, `warm_prefix`), before
the page that step would work on, once per cut; a request of that work whose beginning the server does not hold is
computed in the same steps first (`backlog.stepped_behind`, `PlamoTranslator.stepped`), its own request then the very
one sent without them; a turn or a job waiting stops either within the step in the server, and no warming begins once a
job waits (the fault of the first measurement: a warming begun after the turn, waited for whole, 1.3 to 1.6 s); with
the model on the processor, or "off", the steps and the requests are those before it. Against a fake llama-server
served by a fake engine (tests/fake_llama_server.py, tests/fake_engine.py); invented lines only."""
from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest
from test_behind_read_ahead import Reader, _backlog, pages  # noqa: F401 - the three pages turned past
from test_plamo import by_prompt, generates, stub  # noqa: F401 - the fake server and its fixture
from test_warm_ahead import _loaded

from taslation import analysis
from taslation import backlog as backlog_mod
from taslation.config import ConfigError, Settings
from taslation.translate.base import CONTEXT_CUT_TO, CONTEXT_GROWS_TO, SentPair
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


def _setup(settings, pages, stub, warm="on", gpu=True, pairs=PAIRS, book="Warm"):  # noqa: F811
    """A pipeline whose translator is PLaMo over the fake server (served on the GPU, or with *gpu* False on the
    processor), its earlier pairs *pairs*, and a backlog holding *pages* turned past (read ahead off: one step at a
    time); ``warm_cut`` *warm*."""
    server, url = stub
    server.answer = by_prompt(_english)
    settings.warm_cut = warm
    tr = _loaded(server, url, gpu=gpu, seed=7)
    p, b, _posted = _backlog(settings, pages, tr, Reader(), book, ahead="off", device="gpu" if gpu else "cpu")
    p._grown.extend([SentPair(a, e) for a, e in pairs])
    server.requests.clear()
    return server, tr, p, b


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


# ------------------------------------------------------------------ the cut warmed as a step of its own
def test_a_cut_left_pending_by_a_step_is_warmed_before_the_next_step(settings, pages, stub):  # noqa: F811
    """A translation step that grows the pairs past 60 leaves a cut pending; the next step warms its beginning (the
    premises and the pairs cut back, in steps of one token each), not the next page, and only once; the translation
    after it starts from that very beginning, nothing stepped before it. Its line in the analysis log says so."""
    server, tr, p, b = _setup(settings, pages, stub, pairs=PAIRS[:CONTEXT_GROWS_TO - 1])
    assert not p.cut_pending() and not p.cut_to_warm()
    analysis.start(None, "on")
    try:
        did: list[str] = []
        key = None
        for _ in range(30):
            pending = p.cut_to_warm()
            if pending:
                key = p._cut_key()
                before = len(server.requests)
            got = b.step(p)
            if not got:
                break
            did.append(got)
            if pending:
                assert got == "warmed"  # (the step after the one that left the cut pending: the warming)
                warmed = server.requests[before:]
                assert warmed and _steps(warmed) == warmed  # (requests of one token alone)
                assert warmed[-1]["prompt"] == _expected_beginning(tr, key)
                assert not p.cut_to_warm() and p.cut_pending()  # (warmed once; the cut itself is the request's)
                cut_at, sent = len(server.requests), len(warmed)
        lines = [ln for ln in analysis.records() if ln.get("type") == "behind"]
        said = analysis.behind_lines(analysis.records())
    finally:
        analysis.stop()
    assert did.count("warmed") == 1 and did[0] != "warmed" and not b.entries
    i = did.index("warmed")
    assert "translate" in did[:i] and "translate" in did[i:]  # (between two translations)
    after = server.requests[cut_at:]
    first = _asked(after)[0]
    assert first["prompt"].startswith(_expected_beginning(tr, key)) and after[0] is first  # (nothing stepped first)
    assert p._grown.cuts == 1
    warm, = [ln for ln in lines if ln["step"] == "warm"]
    assert warm["warm_why"] == "done" and warm["warm_steps"] == sent >= 2
    assert warm["warm_tokens"] > 0 and warm["outcome"] == "done" and "screen" not in warm
    assert any(row.startswith("  warming of a cut: 1 steps (done 1)") for row in said), said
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
