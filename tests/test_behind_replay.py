"""tools/behind_replay.py, the developer's replay of the work behind the reader with its read ahead off and on: its
numbers from the analysis log's "behind" lines, the comparison of what two passes stored and asked, its help with the
command lines, what it refuses (beside another TASlation too), the experiments' arms (on the engine's launch, and the
replay's own E4c's count of the pairs kept at a cut), the app's ``warm_cut`` off and on (--warm-cut: its warming steps
labelled and counted, the passes' table), and its passes over fakes (no engine, no model, no window): the same lines
stored off and on, the reads ahead counted, a page on show measured, the app's own warming of a cut and stepping
measured over PLaMo and a fake server."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers import EN_TEXTS
from PIL import ImageOps
from test_plamo import generates, stub  # noqa: F401 - the fake llama-server and its fixture

from taslation.translate import DictTranslator

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import behind_replay as br  # noqa: E402


def _lines():
    return [
        {"type": "turned_past", "t": 900},
        {"type": "behind", "step": "read", "did": "read", "t": 1000, "end": 2000, "ms": 1000.0,
         "stages": {"fingerprint": 10.0, "detect": 300.0, "ocr": 690.0}},
        {"type": "behind", "step": "translate", "did": "translate", "t": 2000, "end": 5000, "ms": 3000.0,
         "stages": {"translate": 2900.0, "ahead_wait": 50.0, "ahead_taken": 50.0}, "ahead_read": "kept",
         "ahead_wait_ms": 50.0, "ahead_taken_ms": 50.0, "requests": [[100.0, 500.0], [1500.0, 400.0]]},
        {"type": "behind", "step": "read", "did": "read", "ahead": True, "t": 2100, "end": 3100, "ms": 1000.0},
        {"type": "behind", "step": "translate", "did": "translate", "read_ahead": True, "t": 5000, "end": 8000,
         "ms": 3000.0, "stages": {"translate": 3000.0}, "page_done": True, "requests": [[0.0, 250.0]]},
        {"type": "behind", "step": "translate", "did": "stopped", "t": 8000, "end": 8100, "ms": 100.0,
         "stages": {"translate": 100.0}},
        {"type": "page", "t": 2200, "end": 2900, "ms": 700.0},
    ]


def test_the_steps_numbers_come_from_the_behind_lines_alone():
    got = br.step_numbers(_lines())
    assert got["span_s"] == 7.1  # (the first step's start to the last step's end)
    assert got["read_ms"] == {"n": 1, "median": 1000.0, "p90": 1000.0, "max": 1000.0}  # (a read from the frame)
    assert got["read_ahead_ms"]["n"] == 1  # (the read done ahead: its own line)
    assert got["translate_ms"]["n"] == 2 and got["translate_ms"]["max"] == 3000.0  # (its own time, the stopped not)
    assert got["reads_ahead"] == {"kept": 1} and got["found_read"] == 1
    assert got["ahead_wait_s"] == 0.05 and got["ahead_taken_s"] == 0.05
    assert got["pages_done"] == 1 and got["stopped"] == 1
    assert br.step_numbers([]) == {**br.step_numbers([]), "span_s": None, "pages_done": 0}


def test_the_requests_are_split_by_whether_a_read_ahead_ran_as_they_began():
    got = br.request_numbers(_lines())
    assert got["beside_read_ms"]["n"] == 1 and got["beside_read_ms"]["median"] == 500.0  # (began at 2100: beside)
    assert got["alone_ms"]["n"] == 2 and got["alone_ms"]["max"] == 400.0
    assert got["lines_per_s_beside_read"] == 2.0 and got["lines_per_s_alone"] == round(2000 / 650, 2)
    assert br.request_numbers([])["lines_per_s_alone"] is None


def test_a_spread_is_its_count_median_p90_and_max():
    assert br.spread([]) == {"n": 0}
    got = br.spread(list(range(1, 11)))
    assert got == {"n": 10, "median": 5.5, "p90": 9.0, "max": 10.0}


def _request(i, prompt="p", seed=7, answer="a", cache_n=10, prompt_tokens=40, page=0, call=None):
    return {"i": i, "who": "behind", "page": page, "call": i if call is None else call, "prompt": prompt,
            "seed": seed, "answer": answer, "cache_n": cache_n, "prompt_n": prompt_tokens - cache_n,
            "prompt_tokens": prompt_tokens, "outcome": "answer"}


def _side(answers=("Hi", "Yo"), texts=("x", "y"), context_y=(("x", "Hi"),), stored=None, requests=None):
    calls = [((texts[0],), (), (answers[0],)), ((texts[1],), context_y, (answers[1],))]
    if requests is None:
        requests = [_request(0), _request(1, answer=answers[1])]
    return {"stored": stored if stored is not None else {"a": [((0, 0, 1, 1), answers[0]), ((0, 1, 1, 1), answers[1])]},
            "calls": calls, "requests": requests}


def test_two_passes_are_identical_or_say_which_input_of_the_first_call_apart_changed():
    same = br.compare(_side(), _side())
    assert same["identical"] and same["differing"] == 0 and same["lines"] == 2 and "changed" not in same
    assert same["calls"] == [2, 2] and same["requests"]["apart"] == 0 and same["requests"]["first"] is None
    other = br.compare(_side(), _side(answers=("Hi", "Ho")))  # (the same lines and pairs, another answer)
    assert not other["identical"] and other["differing"] == 1
    assert other["first_call_apart"] == 1 and other["changed"] == "other"
    assert other["requests"]["apart"] == 1
    assert other["requests"]["first"]["why"] == "engine"  # (the same prompt, seed and cache)
    assert br.compare(_side(), _side(texts=("x", "z")))["changed"] == "read"
    assert br.compare(_side(), _side(context_y=(("x", "Hey"),)))["changed"] == "context"
    store = br.compare(_side(), _side(stored={"a": [((0, 0, 1, 1), "Hi")]}))  # (a bubble one of them lacks)
    assert store["differing"] == 1 and store["changed"] == "store" and "first_call_apart" not in store


def test_each_request_apart_says_why_with_its_prompt_seed_and_cache():
    a = [_request(0), _request(1), _request(2), _request(3), _request(4), _request(5, page=3)]
    b = [_request(0, cache_n=0),  # (the same answer from another part of the cache: not apart, counted)
         _request(1, prompt="q", answer="b"), _request(2, seed=8, answer="b"), _request(3, cache_n=0, answer="b"),
         _request(4, answer="b")]
    got = br.compare_requests(a, b)
    assert got["counts"] == [6, 5] and got["apart"] == 5 and got["cache_apart"] == 2
    assert [r["why"] for r in got["rows"]] == ["prompt", "seed", "cache", "engine", "missing"]
    assert got["first"] is got["rows"][0] and got["first"]["i"] == 1 and not got["first"]["prompt_same"]
    assert got["first"]["prompt"] == ["p", "q"]
    cache = got["rows"][2]
    assert cache["prompt_same"] and cache["seed"] == [7, 7] and cache["cache_n"] == [10, 0]
    assert cache["prompt_tokens"] == [40, 40] and not cache["answer_same"]
    assert got["rows"][4]["page"] == 3 and got["rows"][4]["seed"] == [7, None]  # (a request only one run made)
    said = br.compare_lines("off/off (control)", {"identical": False, "differing": 1, "lines": 9, "changed": "other",
                                                  "requests": got})
    assert got["by_why"] == {"prompt": 1, "seed": 1, "cache": 1, "engine": 1, "missing": 1}
    assert said[0].startswith("translations off/off (control): DIFFER (1 of 9 lines apart; requests 6/5, 5 apart "
                              "(cache 1, engine 1, missing 1, prompt 1, seed 1), 2 ")
    assert "the first apart #1 (page 0, call 1): prompt" in said[0]
    assert len(said) == 2 + 5 and "10/40 ; 0/40" in said[4] and " cache " in said[4]
    same = br.compare_lines("off/on", br.compare(_side(), _side()))
    assert same == ["translations off/on: IDENTICAL (0 of 2 lines apart; requests 2/2, 0 apart, 0 of the same ones "
                    "from another part of the server's cache)"]


class _Answer:
    def __init__(self, text, cached, computed):
        self.text, self.cached, self.computed = text, cached, computed
        self.timings = {"cache_n": cached, "prompt_n": computed, "prompt_ms": 12.5, "predicted_ms": 30.0,
                        "predicted_n": 4}


class _Client:
    """A translator's client: each prompt answered with the prompt's tokens half from its cache; "stop" given up."""

    def complete(self, prompt, *, max_tokens, seed=None, cancel=None):  # (`llama_http.Client.complete`'s keywords)
        from taslation.messages import Cancelled

        if prompt == "stop":
            raise Cancelled("turned away")
        return _Answer(prompt.upper(), len(prompt) // 2, len(prompt) - len(prompt) // 2)


class _Translator:
    """One request a line, its seed the translator's and the line's number on the page."""

    def __init__(self):
        self.client = _Client()

    def translate_page(self, texts, context=(), notes=""):
        return [self.client.complete(t, max_tokens=8, seed=100 + n).text for n, t in enumerate(texts)]


def test_the_recorder_keeps_each_call_and_request_with_who_asked_its_seed_and_cache():
    from taslation.messages import Cancelled

    who = {"who": "behind", "page": 4}
    translator = _Translator()
    rec = br.Recorder(translator, lambda: dict(who))
    assert translator.translate_page(["abcd", "xy"], [("u", "v")]) == ["ABCD", "XY"]
    who.update(who="page", turn=2)
    who.pop("page")
    with pytest.raises(Cancelled):
        translator.translate_page(["stop"])
    assert rec.call_list() == [(("abcd", "xy"), (("u", "v"),), ("ABCD", "XY")), (("stop",), (), None)]
    first, second, third = rec.requests
    assert [r["i"] for r in rec.requests] == [0, 1, 2] and [r["call"] for r in rec.requests] == [0, 0, 1]
    assert first["who"] == "behind" and first["page"] == 4 and third["who"] == "page" and third["turn"] == 2
    assert first["prompt"] == br.digest("abcd") != second["prompt"] and first["prompt_chars"] == 4
    assert "abcd" not in json.dumps(rec.requests) and "ABCD" not in json.dumps(rec.requests)  # (digests alone)
    assert first["seed"] == 100 and second["seed"] == 101 and first["max_tokens"] == 8
    assert first["cache_n"] == 2 and first["prompt_n"] == 2 and first["prompt_tokens"] == 4
    assert first["prompt_ms"] == 12.5 and first["predicted_ms"] == 30.0 and first["answer"] == br.digest("ABCD")
    assert first["outcome"] == "answer" and third["outcome"] == "cancelled" and third["t1"] >= third["t0"]
    assert "cache_n" not in third  # (given up: no answer, no numbers of the server's)
    assert translator.translate_page.__name__ == "translate_page"  # (its own signature, as the sequence looks at it)


def test_a_turns_parts_say_what_it_met_and_what_its_first_line_waited_for():
    shown = [{"turn": 0, "turned": 10.0, "turned_wall": 5000.0, "started": 10.1, "started_wall": 5100.0,
              "first": 11.0, "end": 12.0, "end_wall": 7000.0, "under_way": "translate", "ahead": True,
              "cancelled": False},
             {"turn": 1, "turned": 20.0, "turned_wall": 15000.0, "started": 20.02, "started_wall": 15020.0,
              "first": None, "end": None, "end_wall": None, "under_way": "page", "ahead": False, "cancelled": True}]
    requests = [{"who": "behind", "page": 3, "t0": 9.5, "t1": 10.3},  # (in the server as turn 0 came)
                {"who": "page", "turn": 0, "t0": 10.4, "t1": 10.9, "prompt_ms": 100.0, "predicted_ms": 200.0,
                 "cache_n": 30, "prompt_tokens": 90},
                {"who": "page", "turn": 0, "t0": 10.9, "t1": 11.2}]
    lines = [{"type": "behind", "step": "translate", "did": "stopped", "t": 4000, "end": 5150, "ahead_read": "dropped",
              "ahead_wait_ms": 60.0},
             {"type": "behind", "step": "read", "did": "read", "ahead": True, "t": 4500, "end": 5120},
             {"type": "page", "t": 5100, "end": 7000, "stages": {"ocr": 250.0}}]
    one, two = br.turn_parts(shown, requests, lines)
    assert one["under_way"] == "translate" and one["ahead"] and one["in_flight"]
    assert one["step"] == "translate" and one["step_did"] == "stopped" and one["ahead_read"] == "dropped"
    assert one["ahead_join_ms"] == 60.0 and one["stop_ms"] == 100.0 and one["read_ms"] == 300.0
    assert one["request_ms"] == 500.0 and one["server_ms"] == 300.0 and one["queue_ms"] == 200.0
    assert one["cache_n"] == 30 and one["prompt_tokens"] == 90
    assert one["first_line_ms"] == 1000.0 and one["page_ms"] == 2000.0 and one["stages"] == {"ocr": 250.0}
    assert two["under_way"] == "page" and not two["in_flight"] and two["cancelled"] and two["step"] is None
    assert two["read_ms"] is None and two["first_line_ms"] is None and two["stop_ms"] == 20.0
    got = br.turn_summary([one, two])
    assert got["stop_ms"]["n"] == 2 and got["first_line_ms"] == br.spread([1000.0]) and got["in_flight"] == 1
    assert got["by_under_way"]["translate+ahead"]["n"] == 1 and got["by_under_way"]["page"]["first_line_ms"] == {"n": 0}
    rows = br.turn_rows([one, two])
    assert len(rows) == 1 and rows[0].startswith("  turn  0: first line 1000 ms = stop 100 (met translate+ahead, a "
                                                 "request in the server, join 60) + read 300 + first request 500")
    said = br.turns_said("on-turns", {"parts": got, "turns_each": [one, two]})
    assert said[0].startswith("on-turns: a turn's parts") and "at 1 turns" in said[0] and len(said) == 1 + 2 + 1 + 1
    assert not one["d1"] and not one["d2"] and got["d1"]["n"] == got["d2"]["n"] == 0  # (30 of 90 cached, 200 ms)
    assert said[3].startswith("  D1 (first request computed in full): 0 turns")


def test_a_turn_is_d1_where_its_first_request_was_computed_in_full_and_d2_where_it_waited():
    shown = [{"turn": 0, "turned": 10.0, "turned_wall": 5000.0, "started": 10.0, "started_wall": 5000.0,
              "first": 12.5, "end": 13.0, "end_wall": 8000.0, "under_way": "translate", "ahead": False,
              "cancelled": False}]
    requests = [{"who": "behind", "t0": 9.0, "t1": 11.0, "parts": "context block", "prompt_est": 600,
                 "common_tokens": 12},  # (the backlog's, in the server as the turn came: 588 tokens of its own)
                {"who": "page", "turn": 0, "t0": 10.1, "t1": 12.4, "prompt_ms": 1300.0, "predicted_ms": 100.0,
                 "cache_n": 12, "prompt_tokens": 526, "parts": "context block", "context": True, "restored": False}]
    (part,) = br.turn_parts(shown, requests, [])
    assert part["d1"] and part["d2"] and part["queue_ms"] == 900.0 and part["first_line_ms"] == 2500.0
    assert part["in_flight_parts"] == "context block" and part["in_flight_new"] == 588
    assert part["first_parts"] == "context block" and part["first_context"] and part["first_restored"] is False
    got = br.turn_summary([part])
    assert got["d1"] == {"n": 1, "parts": {"context block": 1}, "context": 1, "first_line_ms": br.spread([2500.0]),
                         "cut_by": {"None": 1}, "warm_begun": 0}  # (no cut followed: `CutWatch` not given)
    assert got["d2"]["n"] == 1 and got["d2"]["in_flight_parts"] == {"context block": 1}
    assert got["d2"]["queue_ms"] == br.spread([900.0])
    (row,) = br.turn_rows([part])
    assert "a request in the server [context block, ~588 new]" in row and row.endswith(" [D1] [D2]")
    assert "cache 12/526, context block, context)" in row
    said = br.turns_said("base-turns", {"parts": got, "turns_each": [part]})
    assert said[-2].startswith("  D1 (first request computed in full): 1 turns {'context block': 1}, 1 with a context")
    assert "D2 (waited over 300 ms): 1 turns" in said[-2]


def _plamo_prompt(line, context="", history=()):
    from taslation.translate import plamo as pl

    return pl.pfml_prompt(line, "en", context, history)


def test_a_request_is_labelled_against_the_last_one_its_slot_holds():
    first = _plamo_prompt("一")
    got = br.classify(first, None, "behind")
    assert got["parts"] == "first" and not got["context"] and got["common_tokens"] == 0 and got["prompt_est"] > 0
    held = {"prompt": first, "answer": "One", "who": "behind", "rec": {"outcome": "answer", "t1": 1.0}}
    nxt = br.classify(_plamo_prompt("二", history=[("一", "One")]), held, "behind")
    assert nxt["parts"] == "extends" and not nxt["switched"] and nxt["prev_outcome"] == "answer"
    assert 0 < nxt["common_tokens"] < nxt["prompt_est"]
    page = br.classify(_plamo_prompt("頁", context="premises", history=[("一", "One")]), held, "page")
    assert page["parts"] == "context block" and page["context"] and page["switched"]
    running = {**held, "rec": {"outcome": "answer"}}  # (no end yet: still in the server, one slot)
    assert br.classify(_plamo_prompt("二", history=[("一", "One")]), running, "page")["prev_outcome"] == "running"
    cut = {**held, "prompt": _plamo_prompt("三", history=[("一", "One"), ("二", "Two")])}
    assert br.classify(_plamo_prompt("四", history=[("二", "Two"), ("三", "Three")]), cut)["parts"] == "history cut"


def _answer_cases(sent, cached):
    """A real client's exchange faked: each body kept, answered "T<n>" with the slot it asked for (0 else) and the
    cache's tokens of *cached* in turn."""
    def exchange(path, body, timeout):
        sent.append(body)
        return ({"content": f"T{len(sent)}", "id_slot": body.get("id_slot", 0), "stop_type": "eos",
                 "timings": {"cache_n": cached[len(sent) - 1], "prompt_n": 100, "prompt_ms": 50.0,
                             "predicted_ms": 20.0, "predicted_n": 2}}, 0.01)

    return exchange


class _Plamo:
    """PLaMo's prompts, one line a request, through TASlation's own client (`llama_http.Client.complete`)."""

    def __init__(self, client):
        self.client = client

    def translate_page(self, texts, context=(), notes=""):
        history, out = list(context), []
        for t in texts:
            answer = self.client.complete(_plamo_prompt(t, notes, history), max_tokens=8, seed=7).text
            history.append((t, answer))
            out.append(answer)
        return out


def _three_requests(arm, monkeypatch, cached=(5, 200, 5)):
    """The backlog's line, a page on show's line (with a context element), the backlog's next line, recorded with
    *arm*'s requests: what each sent and its records."""
    from taslation.translate import llama_http

    client = llama_http.Client("http://127.0.0.1:9")  # (no socket: its exchange faked)
    sent: list = []
    monkeypatch.setattr(client, "_request_timed", _answer_cases(sent, list(cached)))
    translator = _Plamo(client)
    who = {"who": "behind", "page": 0}
    rec = br.Recorder(translator, lambda: dict(who))
    with br.arm_applied(arm):
        translator.translate_page(["一"])
        who.clear()
        who.update(who="page", turn=0)
        translator.translate_page(["頁"], notes="premises")
        who.clear()
        who.update(who="behind", page=0)
        translator.translate_page(["二"], [("一", "T1")])
    return sent, rec.requests


def test_with_two_slots_each_side_is_pinned_to_its_own_and_finds_its_last_request_there(monkeypatch):
    from taslation.translate import llama_http

    real_body = llama_http.completion_body
    sent, (a1, p1, a2) = _three_requests(br.parse_arm("E1"), monkeypatch)
    assert [body.get("id_slot") for body in sent] == [1, 0, 1]  # (the backlog's on slot 1, the page's on slot 0)
    assert [r["pinned"] for r in (a1, p1, a2)] == [1, 0, 1] and [r["slot"] for r in (a1, p1, a2)] == [1, 0, 1]
    assert a1["parts"] == p1["parts"] == "first" and p1["context"] and not a1["context"]
    assert a2["parts"] == "extends" and not a2["switched"] and a2["common_tokens"] > 0  # (slot 1 held its own)
    assert p1["restored"] and not a1["restored"]  # (200 tokens from the cache with none shared: a saved state)
    kinds = br.request_kinds([a1, p1, a2])
    assert kinds["behind"]["pinned_elsewhere"] == 0 and kinds["behind"]["full"] == 2 and kinds["page"]["full"] == 0
    assert kinds["behind"]["parts"] == {"first": 1, "extends": 1} and kinds["page"]["restored"] == 1
    assert kinds["ms_per_prompt_token"] == 0.5
    assert llama_http.completion_body is real_body and not br._PIN["on"]  # (put back: the app's client unchanged)
    # one slot (today's): no slot asked for, each request against the one before it, whoever sent it
    sent, (a1, p1, a2) = _three_requests(None, monkeypatch)
    assert all("id_slot" not in body for body in sent) and all(r["pinned"] is None for r in (a1, p1, a2))
    assert [r["slot"] for r in (a1, p1, a2)] == [0, 0, 0]  # (as the server said)
    assert a2["parts"] == "context block" and a2["switched"] and a2["prev_outcome"] == "answer"
    assert br.request_kinds([a1, p1, a2])["behind"]["switched_full"] == 1


def test_the_requests_by_side_count_a_given_up_one_in_the_server_until_its_prompt_is_computed():
    requests = [
        {"who": "behind", "t0": 0.0, "t1": 0.5, "outcome": "answer", "prompt_n": 400, "prompt_ms": 400.0,
         "cache_n": 0, "prompt_tokens": 400, "parts": "first"},  # (1 ms a prompt token)
        {"who": "behind", "t0": 1.0, "t1": 1.1, "outcome": "cancelled", "parts": "context block", "prompt_est": 600,
         "common_tokens": 100},  # (given up at 1.1 s; 500 new tokens: in the server until about 1.5 s)
        {"who": "page", "t0": 1.2, "t1": 1.7, "outcome": "answer", "predicted_n": 10, "predicted_ms": 100.0,
         "parts": "context block", "cache_n": 12, "prompt_tokens": 526, "switched": True, "pinned": 0, "slot": 1},
        {"who": "page", "t0": 3.0, "t1": 3.2, "outcome": "answer", "predicted_n": 10, "predicted_ms": 50.0,
         "parts": "extends", "cache_n": 500, "prompt_tokens": 540, "restored": True}]
    got = br.request_kinds(requests)
    assert got["ms_per_prompt_token"] == 1.0
    page, behind = got["page"], got["behind"]
    assert page["n"] == 2 and page["full"] == 1 and page["full_parts"] == {"context block": 1}
    assert page["switched"] == 1 and page["switched_full"] == 1 and page["restored"] == 1
    assert page["pinned_elsewhere"] == 1  # (pinned to slot 0, the server said 1)
    assert page["ms_both"] == br.spread([500.0]) and page["ms_alone"] == br.spread([200.0])
    assert page["tok_s_both"]["median"] == 100.0 and page["tok_s_alone"]["median"] == 200.0
    assert behind["n"] == 2 and behind["given_up"] == 1 and behind["full"] == 1 and behind["ms_both"] == {"n": 0}
    said = br.kinds_said("base-turns", got)
    assert len(said) == 3 and said[0].startswith("base-turns page: 2 requests (0 given up), computed in full 1 ")
    assert said[2] == "base-turns: a prompt token computed in 1.0 ms (the answered requests' median)"
    alone = br.request_kinds([{**r, "prompt_est": 100} if r["outcome"] == "cancelled" else r for r in requests])
    assert alone["page"]["ms_both"] == {"n": 0}  # (nothing new to compute: done in the server as it was given up)


def test_an_arm_is_one_experiment_with_its_own_flags():
    from taslation import llama_server

    assert br.parse_arm("E1") == br.Arm("E1", "E1", (), 2)
    assert br.parse_arm("E1:--no-cache-idle-slots").flags == ("--no-cache-idle-slots",)
    assert br.parse_arm("e2:-ub 128") == br.Arm("e2:-ub 128", "E2", ("--ubatch-size", "128"), 1)
    assert br.parse_arm("E2:-b 256 -ub 256").flags == ("--batch-size", "256", "--ubatch-size", "256")
    assert br.parse_arm("E3:--cache-ram 1024 -sps 0.5").flags == ("--cache-ram", "1024",
                                                                   "--slot-prompt-similarity", "0.5")
    for spec, said in (("E4", "the experiments are E1, E2, E3"), ("E2", "E2 needs one of its flags"),
                       ("E2:--cache-ram 512", "is not one of E2's flags"),
                       ("E3:--slot-save-path x", "is not one of E3's flags"), ("E2:-ub", "takes a value"),
                       ("E2:-ub lots", "is not a number"), ("E2:-ub 64 --ubatch-size 32", "twice"),
                       ("E3:--cache-idle-slots --no-cache-idle-slots", "not both"), ("E1:-np 3", "not one of"),
                       ("E2:-ub 0", "takes 1 or more"), ("E3:--cache-ram -1", "takes 0 or more")):
        with pytest.raises(ValueError, match=said):
            br.parse_arm(spec)
    flags = {flag for flags in br.EXPERIMENTS.values() for flag in flags} | set(br.SPELLINGS)
    assert not flags & llama_server.NEVER_PASSED  # (nothing that fetches, serves files or writes prompts or slots)


def test_an_arm_changes_the_launch_of_its_own_passes_alone():
    from taslation import llama_server

    launch = llama_server.Launch(Path("m.gguf"), "model-id", 8192, True, port=5000)
    base = launch.args("exe")
    assert br.arm_args(base, None) == base
    two = br.arm_args(base, br.parse_arm("E1"))
    assert two[two.index("-np") + 1] == "2" and two[two.index("-c") + 1] == "16384" and two[-1] == "--no-kv-unified"
    assert len(two) == len(base) + 1
    cram = br.arm_args(base, br.parse_arm("E3:--cache-ram 1024 --no-cache-idle-slots"))
    assert cram.count("--cache-ram") == 1 and cram[cram.index("--cache-ram") + 1] == "1024"
    assert cram[-1] == "--no-cache-idle-slots" and len(cram) == len(base) + 1
    assert br.arm_args(base, br.parse_arm("E2:-b 256 -ub 128"))[-4:] == ["--batch-size", "256", "--ubatch-size",
                                                                         "128"]
    with pytest.raises(ValueError, match="never passed to the engine: --slot-save-path"):
        br.arm_args([*base, "--slot-save-path", "x"], br.parse_arm("E2:-ub 128"))
    with br.arm_applied(br.parse_arm("E1")):
        inside = launch.args("exe")
    assert inside == two and launch.args("exe") == base  # (only while the arm's passes run)
    with br.arm_applied(None):
        assert launch.args("exe") == base


def test_the_replay_s_own_arm_takes_its_own_flag_and_leaves_the_launch_as_it_is():
    from taslation import llama_server
    from taslation.translate.base import CONTEXT_GROWS_TO

    assert br.parse_arm("E4c:--cut-to 10") == br.Arm("E4c:--cut-to 10", "E4c", ("--cut-to", "10"), 1)
    for spec, said in (("E4c", "E4c needs one of its flags"), ("E4c:--cut-to 61", "takes 60 at the most"),
                       ("E4c:--cut-to 0", "takes 1 or more"), ("E4c:-ub 128", "is not one of E4c's flags"),
                       ("E4a", "the experiments are E1, E2, E3, E4c"), ("E4b", "the experiments are")):
        with pytest.raises(ValueError, match=said):  # (E4a and E4b are the app's ``warm_cut`` now: --warm-cut)
            br.parse_arm(spec)
    assert br.MOST["--cut-to"] == CONTEXT_GROWS_TO  # (the pairs a request is given at the most)
    launch = llama_server.Launch(Path("m.gguf"), "model-id", 8192, True, port=5000)
    base = launch.args("exe")
    arm = br.parse_arm("E4c:--cut-to 10")  # (the replay's own work: the engine launched as today)
    assert br.arm_args(base, arm) == base
    with br.arm_applied(arm):
        assert launch.args("exe") == base
    assert br.plan("both", False, True, [arm])[2:] == [("E4c:--cut-to 10-plain", "on", False, arm, "on"),
                                                       ("E4c:--cut-to 10-turns", "on", True, arm, "on")]


class _Grower:
    """A translator whose pairs only grow."""

    name = "plamo"
    grows_context = True

    def context_fits(self, pairs, notes=""):
        return True

    def translate_page(self, texts, context=(), notes="", **kw):
        return [f"EN {t}" for t in texts]


def _pipe(settings, translator, pairs=0):
    """A pipeline over *translator* with *pairs* earlier pairs."""
    from helpers import FakeOcr

    from taslation.pipeline import Pipeline

    p = Pipeline(settings, ocr=FakeOcr(), translator=translator)
    p._grown.extend((f"j{i}", f"e{i}") for i in range(pairs))
    return p


def test_e4c_cuts_the_pass_s_pairs_to_its_own_count_and_the_other_arms_leave_them(settings):
    from taslation.translate.base import GrowingContext

    pipe = _pipe(settings, _Grower())
    br.replay_experiment(br.parse_arm("E4c:--cut-to 10"), pipe)
    grown = pipe._grown
    assert isinstance(grown, GrowingContext) and grown.cut_to == 10 and grown.grows_to == 60
    grown.extend((f"j{i}", f"e{i}") for i in range(61))
    assert pipe.cut_pending() and len(grown.take()) == 10 and grown.cuts == 1 and not pipe.cut_pending()
    other = _pipe(settings, _Grower())
    kept = other._grown
    for arm in (None, br.parse_arm("E2:-ub 128")):
        br.replay_experiment(arm, other)
        assert other._grown is kept


def test_warm_anywhere_lifts_the_warming_s_rules_on_the_processor_for_a_pass_alone(stub):  # noqa: F811
    """--warm-anywhere: PLaMo's model taken as wholly on the GPU and no warming ended after a slow step, inside the
    pass alone; the app's rules as they were after it, and nothing changed without it."""
    from test_warm_ahead import PAIRS, _loaded

    from taslation.translate import plamo as pl

    server, url = stub
    tr = _loaded(server, url, gpu=False)
    most = pl.WARM_STEP_MOST_S
    with br.warm_applied(False):
        assert tr.gpu_share() == 0.0 and tr.warm_prefix("", PAIRS)["why"] == "not on the GPU"
    with br.warm_applied(True):
        assert tr.gpu_share() == 1.0 and pl.WARM_STEP_MOST_S == float("inf")
        facts = tr.warm_prefix("", PAIRS)
        assert facts["why"] == "" and facts["steps"] >= 2
    assert tr.gpu_share() == 0.0 and pl.WARM_STEP_MOST_S == most


class _WarmClient:
    """A client that warms too (`llama_http.Client.warm`): a step's prompt computed, a request's from the cache."""

    def __init__(self):
        self.warmed = []

    def complete(self, prompt, *, max_tokens, seed=None, cancel=None):
        return _Answer("T", 400, 20)

    def warm(self, prompt, **kwargs):
        self.warmed.append(prompt)
        return _Answer("x", 10, 300)


def test_a_warming_step_is_kept_apart_and_the_request_after_it_is_labelled_against_it():
    import threading

    import prompt_replay as pr

    client = _WarmClient()
    translator = _Plamo(client)
    where = {"who": "behind", "page": 1, "doing": "translate"}
    rec = br.Recorder(translator, lambda: dict(where))
    history = [(f"行{i}", f"Line {i}") for i in range(3)]
    whole = _plamo_prompt("四", history=history)
    prefix = whole[:[b for _a, b, part in pr.shape_of(whole).spans if isinstance(part, tuple)][-1]]
    client.warm(prefix, seed=7)  # (before a request of the backlog's: `PlamoTranslator.stepped`)
    where["doing"] = "warm"
    client.warm(prefix, seed=7)  # (the backlog's step of its own: `Backlog._warm`)
    where["doing"] = ""
    thread = threading.Thread(target=client.warm, args=(prefix,), name="taslation-warm")  # (`Pipeline.warm_soon`'s)
    thread.start()
    thread.join()
    translator.translate_page(["四"], history)
    assert client.warmed == [prefix] * 3 and [w["by"] for w in rec.warms] == ["stepped", "cut", "window"]
    first = rec.warms[0]
    assert first["who"] == "behind" and first["prompt_n"] == 300 and first["cache_n"] == 10
    assert first["t1"] >= first["t0"]
    assert "四" not in json.dumps(rec.warms, ensure_ascii=False) and "Line" not in json.dumps(rec.warms)  # (counts)
    (req,) = rec.requests  # (the steps are not requests)
    assert req["parts"] == "extends" and req["after_warm"] and not req["switched"] and req["prev_outcome"] == "answer"
    assert br.request_kinds(rec.requests)["behind"]["after_warm"] == 1
    assert br.warm_by("taslation-warm", "warm") == "window" and br.warm_by("w", "warm") == "cut"
    assert br.warm_by("w", "translate") == br.warm_by("w", None) == "stepped"
    assert br.warm_by("taslation-warm-cut", "ahead taken") == "cut"  # (as a translation ends: `backlog._CutWarming`)
    assert br.warm_by("taslation-warm-page", None) == "page"  # (a page job's own: `Pipeline.warm_for_page`)
    from taslation import backlog as backlog_mod
    from taslation import pipeline as pipeline_mod

    assert backlog_mod.CUT_WARM_THREAD == "taslation-warm-cut"
    assert pipeline_mod.PAGE_WARM_THREAD == "taslation-warm-page"


def test_a_pass_s_warming_steps_in_numbers_and_the_table():
    warms = [{"by": "stepped", "t0": 1.0, "t1": 1.2, "outcome": "answer", "prompt_n": 120},
             {"by": "stepped", "t0": 1.2, "t1": 1.25, "outcome": "answer", "prompt_n": 40},
             {"by": "cut", "t0": 2.0, "t1": 2.1, "outcome": "answer", "prompt_n": 100},
             {"by": "stepped", "t0": 4.0, "t1": 4.1, "outcome": "answer", "prompt_n": 90},
             {"by": "window", "t0": 6.0, "t1": 6.1, "outcome": "TranslationError"}]
    requests = [{"who": "behind", "t0": 1.25, "t1": 1.5, "outcome": "answer"},  # (after two steps: sent)
                {"who": "page", "t0": 4.2, "t1": 4.4, "outcome": "answer"}]  # (a turn after one: given up)
    lines = [{"type": "behind", "step": "warm", "warm_why": "done", "ms": 100.0},
             {"type": "behind", "step": "warm", "warm_why": "stopped", "ms": 50.0},
             {"type": "behind", "step": "translate", "ms": 900.0}]
    got = br.warm_numbers(warms, requests, lines)
    assert got["steps"] == 5 and got["by"] == {"stepped": 3, "cut": 1, "window": 1} and got["tokens"] == 350
    assert got["s"] == 0.55 and got["step_ms"] == br.spread([200.0, 50.0, 100.0, 100.0])
    assert got["step_tokens"] == br.spread([120, 40, 100, 90])
    assert got["cut_warmings"] == 2 and got["cut_why"] == {"done": 1, "stopped": 1} and got["cut_s"] == 0.15
    assert got["stepped_sent"] == 1 and got["stepped_given_up"] == 1
    assert got["stepped_then_ms"] == br.spread([250.0]) and got["stepped_and_request_ms"] == br.spread([500.0])
    said = br.warms_said("warm-on-turns", {"cuts": 2, "warms": got})
    assert len(said) == 3 and said[0].startswith("warm-on-turns: 2 cuts of the earlier pairs; 5 warming steps")
    assert said[1].startswith("  warmings of a cut: 2") and said[2].startswith("  requests stepped first: 1 sent")
    none = br.warm_numbers([], [], [])
    assert none["steps"] == 0 and none["s"] == 0.0 and none["stepped_sent"] == none["stepped_given_up"] == 0
    assert br.warms_said("warm-off-plain", {"cuts": 0, "warms": none}) == []
    assert br.warms_said("warm-off-plain", {"cuts": 3, "warms": none})[0].startswith("warm-off-plain: 3 cuts")
    shown = [{"turn": 0, "turned": 10.0, "turned_wall": 5000.0, "started": 10.0, "started_wall": 5000.0,
              "first": 10.5, "end": 11.0, "end_wall": 6000.0, "under_way": "warm", "ahead": False, "cancelled": False}]
    (part,) = br.turn_parts(shown, [], [], [{"t0": 9.9, "t1": 10.1}])  # (a warming step in the server at the turn)
    assert part["warm_in_flight"] and not part["in_flight"]
    assert ", a warming step in the server)" in br.turn_rows([part])[0]
    summary = br.turn_summary([part])
    assert summary["warm_in_flight"] == 1 and "warm" in summary["by_under_way"]
    assert ", a warming step at 1" in br.turns_said("warm-on-turns", {"parts": summary, "turns_each": [part]})[0]
    runs = {"warm-off-turns": {"warm_cut": "off", "span_s": 12.5, "warms": none,
                               "page_on_show": {"first_line_ms": br.spread([700.0, 1900.0]), "parts": summary}},
            "warm-on-turns": {"warm_cut": "on", "span_s": 11.0, "warms": got,
                              "page_on_show": {"first_line_ms": br.spread([550.0]), "parts": summary}},
            "warm-on-plain": {"warm_cut": "on", "span_s": 9.0, "warms": got}}
    rows = br.warm_table(runs)
    assert len(rows) == 4 and rows[0].split()[:4] == ["pass", "warm", "span", "s"]
    assert "steps cut/stepped/page" in rows[0]
    assert rows[1].split()[:6] == ["warm-off-turns", "off", "12.5", "1300/1900/1900", "0/0/0", "0"]
    assert rows[2].split()[-3:] == ["5", "1/3/0", "0.55"] and rows[3].split()[3:6] == ["-", "-", "-"]
    assert len({len(row) for row in rows}) == 1  # (the columns under their heads)


class _Grows(DictTranslator):
    """A dictionary that grows its earlier pairs (as PLaMo does) but warms nothing."""

    grows_context = True

    def __init__(self):
        super().__init__(EN_TEXTS)

    def context_fits(self, pairs, notes=""):
        return True


def test_a_cut_is_followed_as_it_becomes_pending_and_is_taken(settings, stub):  # noqa: F811
    """`CutWatch` over a pipeline whose translator is PLaMo (a fake server): a cut becomes pending as the 61st pair is
    added, by what added it - a translation of the backlog's that ran to its end, one stopped (the step's stop set),
    a page job's -, with the steps a warming of its beginning sends from what the server holds (none where it holds
    it), and is taken by the side whose request takes the pairs; the app's code is not changed (the watch wraps the
    pass's own `GrowingContext` instance)."""
    import threading

    from helpers import FakeOcr
    from test_plamo import by_prompt
    from test_warm_ahead import _loaded
    from test_warm_cut import PAIRS, _english

    from taslation.pipeline import Pipeline
    from taslation.translate.base import CONTEXT_CUT_TO, CONTEXT_GROWS_TO, SentPair, context_fits

    server, url = stub
    server.answer = by_prompt(_english)
    tr = _loaded(server, url, seed=7)
    p = Pipeline(settings, ocr=FakeOcr(), translator=tr)
    notes = p.premises()
    fits = context_fits(tr, notes)
    who = {"who": "behind"}
    p.behind_stop = threading.Event()
    watch = br.CutWatch(p, lambda: dict(who))
    pairs = [SentPair(a, e) for a, e in PAIRS]
    p._grown.extend(pairs)  # (60: no cut pending yet)
    assert watch.events == [] and not p.cut_pending()
    p._grown.append(pairs[0])  # (the 61st: pending)
    (first,) = watch.events
    assert first["by"] == "translation" and first["steps_of"] >= 2 and "taken_at" not in first
    who["who"] = "page"
    assert len(p._grown.take(fits)) == CONTEXT_CUT_TO
    assert first["taken_by"] == "page" and first["taken_at"] >= first["pending_at"]
    p._grown.take(fits)  # (no cut: nothing noted)
    assert len(watch.events) == 1
    more = CONTEXT_GROWS_TO + 1 - CONTEXT_CUT_TO  # (the pairs that make it pending again)
    tr.warm_prefix(str(notes), pairs[more - CONTEXT_CUT_TO:more])  # (the server holds the next cut's beginning)
    who["who"] = "behind"
    p.behind_stop.set()  # (a translation stopped by a turn: its answered lines kept as pairs)
    p._grown.extend(pairs[:more])
    assert len(watch.events) == 2 and watch.events[-1]["by"] == "stopped" and watch.events[-1]["steps_of"] == 0
    assert p._grown.peek(fits) == pairs[more - CONTEXT_CUT_TO:more]
    p._grown.take(fits)
    assert watch.events[-1]["taken_by"] == "behind"
    who["who"] = "page"
    p._grown.extend(pairs[:more])
    assert watch.events[-1]["by"] == "page" and len(watch.events) == 3 and p._grown.cuts == 2
    other = Pipeline(settings, ocr=FakeOcr(), translator=_Grows())  # (a translator not PLaMo's: steps not reckoned)
    seen = br.CutWatch(other, lambda: {"who": "behind"})
    other._grown.extend([(f"台詞{i}", f"Line {i}") for i in range(CONTEXT_GROWS_TO + 1)])
    assert [e["by"] for e in seen.events] == ["translation"] and seen.events[0]["steps_of"] is None
    assert br.CutWatch(SimpleNamespace(_grown=None), dict).events == []  # (no pairs that grow: nothing wrapped)


def test_a_turn_says_the_cut_it_met_since_when_by_what_and_how_far_its_warming_came():
    cuts = [{"pending_at": 9.4, "by": "translation", "steps_of": 5, "taken_at": 10.6, "taken_by": "page"},
            {"pending_at": 20.05, "by": "stopped", "steps_of": 4, "taken_at": 20.5, "taken_by": "page"},
            {"pending_at": 30.0, "by": "page", "steps_of": 3}]
    warms = [{"by": "cut", "t0": 9.5, "t1": 9.7, "outcome": "answer"},  # (one step answered before the turn)
             {"by": "cut", "t0": 9.7, "t1": 10.1, "outcome": "answer"},  # (one in the server at the turn)
             {"by": "stepped", "t0": 9.0, "t1": 9.3, "outcome": "answer"},  # (before the cut: not its own)
             {"by": "page", "t0": 10.2, "t1": 10.4, "outcome": "answer"},  # (the page job's own while it read)
             {"by": "page", "t0": 20.2, "t1": 20.3, "outcome": "answer"}]
    got = br.cut_at_turn(cuts, warms, 10.0, 10.5)
    assert got == {"pending_ms": 600.0, "by": "translation", "warm_begun": True, "steps_done": 1,
                   "step_in_server": True, "steps_of": 5, "page_steps": 1}
    made = br.cut_at_turn(cuts, warms, 20.0, 20.4)  # (the turn's own stop kept the lines: pending 50 ms after it)
    assert made["pending_ms"] == -50.0 and made["by"] == "stopped" and not made["warm_begun"]
    assert made["steps_done"] == 0 and made["page_steps"] == 1
    assert br.cut_at_turn(cuts, warms, 20.0, 20.01) is None  # (made pending after the page's first request: not its)
    assert br.cut_at_turn(cuts, warms, 15.0, 15.5) is None  # (none pending)
    late = br.cut_at_turn(cuts, warms, 31.0, None)  # (never taken by the pass's end)
    assert late["pending_ms"] == 1000.0 and late["by"] == "page" and late["steps_done"] == 0
    assert br.cut_said(got) == (" [cut pending since 600 ms (translation), warming begun yes, steps done 1 +1 in the "
                                "server of 5, the page's own 1]")
    assert br.cut_said(made).startswith(" [cut made pending 50 ms after the turn (stopped), warming begun no, steps "
                                        "done 0 of 4")
    assert br.cut_said(None) == "" and "of -," in br.cut_said({**got, "steps_of": None})
    shown = [{"turn": 0, "turned": 10.0, "turned_wall": 5000.0, "started": 10.1, "started_wall": 5100.0,
              "first": 11.6, "end": 12.0, "end_wall": 7000.0, "under_way": "translate", "ahead": False,
              "cancelled": False}]
    requests = [{"who": "page", "turn": 0, "t0": 10.5, "t1": 11.5, "prompt_ms": 900.0, "predicted_ms": 50.0,
                 "cache_n": 12, "prompt_tokens": 580, "parts": "history cut", "context": False}]
    (part,) = br.turn_parts(shown, requests, [], warms, cuts)
    assert part["d1"] and part["cut"] == got  # (until the page's first request: its page job's steps before it)
    summary = br.turn_summary([part])
    assert summary["d1"]["cut_by"] == {"translation": 1} and summary["d1"]["warm_begun"] == 1
    (row,) = br.turn_rows([part])
    assert row.endswith("[D1] [cut pending since 600 ms (translation), warming begun yes, steps done 1 +1 in the "
                        "server of 5, the page's own 1]")
    said = br.turns_said("warm-on-turns", {"parts": summary, "turns_each": [part]})
    assert "the cut left pending by {'translation': 1}, its warming begun at 1" in said[-2]
    (bare,) = br.turn_parts(shown, requests, [])
    assert bare["cut"] is None and br.turn_summary([bare])["d1"]["cut_by"] == {"None": 1}


def test_behind_leaves_out_the_page_job_s_own_warming_for_its_pass_alone():
    from taslation.pipeline import Pipeline

    real = Pipeline.warm_for_page
    with br.page_warm_left_out(False):
        assert Pipeline.warm_for_page is real
    with br.page_warm_left_out(True):
        assert Pipeline.warm_for_page is not real and Pipeline.warm_for_page(object()) is False
    assert Pipeline.warm_for_page is real
    with pytest.raises(RuntimeError), br.page_warm_left_out(True):
        raise RuntimeError("a pass that failed")
    assert Pipeline.warm_for_page is real  # (put back all the same)


def test_the_passes_follow_the_read_ahead_the_warming_and_the_control():
    assert br.plan("both", False, True) == [("off-plain", "off", False, None, "on"),
                                            ("off-turns", "off", True, None, "on"),
                                            ("on-plain", "on", False, None, "on"), ("on-turns", "on", True, None, "on")]
    assert br.plan("on", False, False) == [("on-plain", "on", False, None, "on")]
    assert br.plan("on", False, False, warm="off") == [("on-plain", "on", False, None, "off")]
    assert br.plan("both", True, True) == [("off-plain", "off", False, None, "on"),
                                           ("off-plain-again", "off", False, None, "on")]
    e1, e2 = br.parse_arm("E1"), br.parse_arm("E2:-ub 128")
    assert br.plan("both", False, True, [e1, e2]) == [  # (base = today's launch, the read ahead on)
        ("base-plain", "on", False, None, "on"), ("base-turns", "on", True, None, "on"),
        ("E1-plain", "on", False, e1, "on"), ("E1-turns", "on", True, e1, "on"),
        ("E2:-ub 128-plain", "on", False, e2, "on"), ("E2:-ub 128-turns", "on", True, e2, "on")]
    assert br.plan("off", False, False, [e1]) == [("base-plain", "off", False, None, "on"),
                                                  ("E1-plain", "off", False, e1, "on")]
    # (--warm-cut both: the warming off then on - today's app -, the read ahead on unless given)
    assert br.plan("both", False, True, warm="both") == [
        ("warm-off-plain", "on", False, None, "off"), ("warm-off-turns", "on", True, None, "off"),
        ("warm-on-plain", "on", False, None, "on"), ("warm-on-turns", "on", True, None, "on")]
    assert br.plan("off", False, False, warm="both") == [("warm-off-plain", "off", False, None, "off"),
                                                         ("warm-on-plain", "off", False, None, "on")]
    # (--warm-cut all: "behind" - on without the page job's own warming - between them, its turns pass alone)
    assert br.plan("both", False, True, warm="all") == [
        ("warm-off-plain", "on", False, None, "off"), ("warm-off-turns", "on", True, None, "off"),
        ("warm-behind-turns", "on", True, None, "behind"),
        ("warm-on-plain", "on", False, None, "on"), ("warm-on-turns", "on", True, None, "on")]
    assert br.plan("on", False, False, warm="all") == [("warm-off-plain", "on", False, None, "off"),
                                                       ("warm-on-plain", "on", False, None, "on")]
    assert br.plan("on", False, True, warm="behind")[1] == ("on-turns", "on", True, None, "behind")
    assert br.plan("both", True, True, warm="all")[0] == ("off-plain", "off", False, None, "on")
    assert br.folder_name("E2:-ub 128-plain") == "E2_-ub_128-plain"


def _resolved(**given):
    args = {"engine": False, "canned": 10, "processor_only": False, "pages": None, "turn_pages": None,
            "turn_every": None, "ocr_runs_on": None, "tries": [], "control": False, "server": "fresh",
            "warm_cut": "on", **given}
    return br.resolve(SimpleNamespace(**args))


def test_the_command_line_is_made_whole_with_the_processor_s_defaults_and_the_arms():
    got = _resolved()
    assert (got.pages, got.turn_pages, got.turn_every, got.ocr_runs_on, got.arms) == (40, 40, 6.0, "auto", [])
    got = _resolved(processor_only=True)
    assert (got.pages, got.turn_pages, got.turn_every, got.ocr_runs_on) == (8, 8, 15.0, "cpu")
    assert _resolved(processor_only=True, pages=3, ocr_runs_on="cpu").pages == 3
    assert [a.name for a in _resolved(tries=["E1", "E2:-ub 128"]).arms] == ["E1", "E2"]
    for given, said in (({"processor_only": True, "ocr_runs_on": "gpu"}, "readers on the processor"),
                        ({"tries": ["E4"]}, "the experiments are"), ({"tries": ["E1"], "control": True}, "not both"),
                        ({"tries": ["E1"], "server": "kept"}, "not with --server kept"),
                        ({"tries": ["E1", "E1"]}, "each arm once"), ({"turn_pages": -1}, "--turn-pages"),
                        ({"warm_cut": "both", "tries": ["E1"]}, "not with --try or --control"),
                        ({"warm_cut": "both", "control": True}, "not with --try or --control"),
                        ({"warm_cut": "all", "tries": ["E1"]}, "--warm-cut all compares"),
                        ({"warm_cut": "all", "control": True}, "not with --try or --control")):
        with pytest.raises(SystemExit, match=said):
            _resolved(**given)


def test_its_help_gives_the_command_lines_and_how_to_read_them(capsys):
    with pytest.raises(SystemExit) as done:
        br.main(["--help"])
    assert done.value.code == 0
    out = capsys.readouterr().out
    assert "python tools/behind_replay.py --engine" in out
    assert "--canned 300 --pages 3 --ocr-runs-on cpu" in out and "How to read it" in out
    assert "python tools/behind_replay.py --engine --control" in out and "--server {fresh,kept}" in out
    assert "python tools/behind_replay.py --engine --try E1 --try" in out and "--try NAME[:FLAGS]" in out
    assert "python tools/behind_replay.py --engine --processor-only" in out and "--read-ahead-anywhere" in out
    assert 'python tools/behind_replay.py --engine --try "E4c:--cut-to 10"' in out and "E4a" not in out
    assert "python tools/behind_replay.py --engine --warm-cut both --out" in out
    assert "python tools/behind_replay.py --engine --warm-cut all --out" in out
    assert "--warm-cut {off,on,behind,both,all}" in out and "cut pending since N ms" in out
    assert "--processor-only --warm-cut both --warm-anywhere" in out and "--warm-anywhere" in out


def test_it_takes_one_translator_and_never_the_program_s_state_folder(tmp_path, monkeypatch):
    for argv in ([], ["--engine", "--canned", "10"], ["--canned", "-5"]):
        with pytest.raises(SystemExit, match="one translator"):
            br.main(argv)
    with pytest.raises(SystemExit, match="--pages 1 or more"):
        br.main(["--canned", "10", "--pages", "0"])
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(SystemExit, match="never the program's own"):
        br.main(["--canned", "10", "--state", str(tmp_path / ".taslation" / "x")])
    assert not (tmp_path / ".taslation").exists()


def test_it_does_not_start_beside_another_taslation(tmp_path, monkeypatch, capsys):
    import standin_viewer as sv

    monkeypatch.setattr(sv, "command_lines", lambda: [(4242, "pythonw.exe -m taslation gui")])  # (a person's window)
    monkeypatch.setattr(sv, "processes", lambda: [])
    assert br.main(["--canned", "10", "--state", str(tmp_path / "state")]) == sv.REFUSED
    assert not (tmp_path / "state").exists() and "4242" in capsys.readouterr().err  # (nothing made, nothing started)
    assert sv.runs_taslation(r"python tools\behind_replay.py --engine")  # (and another tool does not start beside it)


class Slow(DictTranslator):
    """`DictTranslator`, each request 30 ms long (the backlog at work while the turns come)."""

    def translate_page(self, texts, *args, **kwargs):
        time.sleep(0.03)
        return super().translate_page(texts, *args, **kwargs)


def test_its_passes_over_fakes_store_the_same_off_and_on_and_measure_a_page_on_show(settings, tmp_path, monkeypatch,
                                                                                      sample_page, sample_page2):
    from test_behind_read_ahead import Reader

    from taslation import analysis
    from taslation.translate import models

    made = []

    def make_translator(s, model=None, *, seed=None, engine=None):
        made.append((s.behind_read_ahead, seed))
        return Slow(EN_TEXTS)

    monkeypatch.setattr(models, "make_translator", make_translator)
    monkeypatch.setattr(br, "SETTLED_S", 0.2)
    images = [sample_page, sample_page2, ImageOps.mirror(sample_page), ImageOps.mirror(sample_page2)]
    pages = [SimpleNamespace(open=lambda language="ja", im=im: im.copy()) for im in images]
    settings.translator_device = "gpu"  # (the read ahead runs only with the translator on the GPU: `_reads_ahead`)
    began = []  # (the server started anew before each pass: `before_pass`)
    ctx = SimpleNamespace(state=tmp_path, settings=settings, readers=Reader(), canned=None, seed=7, pages=pages[:3],
                          turn_pages=pages[3:], turn_every=0.1, timeout=60.0, nvml=False,
                          before_pass=lambda s: began.append(s.behind_read_ahead))
    off = br.one_pass(ctx, "off-plain", "off", False)
    on = br.one_pass(ctx, "on-plain", "on", False)
    turns = br.one_pass(ctx, "on-turns", "on", True)
    assert made == [("off", 7), ("on", 7), ("on", 7)] and not analysis.on()  # (a translator and a log each)
    assert began == ["off", "on", "on"]
    assert [r["pass"] for r in (off, on, turns)] == ["off-plain", "on-plain", "on-turns"]
    for got in (off, on, turns):
        assert not got["timed_out"] and got["fed"] == {"caught": 3} and got["pages_done"] >= 3
    assert off["pages_done"] == on["pages_done"] == 3  # (each page finished once, whether read ahead or not)
    assert off["reads_ahead"] == {} and off["found_read"] == 0 and off["read_ms"]["n"] == 3
    assert on["reads_ahead"] == {"kept": 2} and on["found_read"] == 2  # (the 2nd and 3rd read beside a translation)
    assert on["read_ms"]["n"] == 1 and on["read_ahead_ms"]["n"] == 2
    off_side = off.pop("_compare")
    same = br.compare(off_side, on.pop("_compare"))
    assert same["identical"] and same["lines"] > 0 and same["calls"][0] == same["calls"][1] > 0
    assert same["requests"]["counts"] == [0, 0]  # (the dictionary asks no server)
    shown = turns["page_on_show"]
    assert shown["turns"] == 1 and shown["cancelled"] == 0 and shown["page_ms"]["n"] == 1
    assert shown["first_line_ms"]["n"] == 1 and shown["first_line_ms"]["max"] <= shown["page_ms"]["max"]
    (part,) = shown["turns_each"]
    assert part["turn"] == 0
    assert part["under_way"] in ("read", "translate", "ahead wait", "ahead taken", "queued", "idle")
    assert part["stop_ms"] is not None and part["first_line_ms"] == shown["first_line_ms"]["max"]
    assert shown["parts"]["stop_ms"]["n"] == 1 and sum(d["n"] for d in shown["parts"]["by_under_way"].values()) == 1
    assert "_compare" not in turns
    json.dumps({"off": off, "on": on, "turns": turns})  # (the report: numbers and the program's own words)
    rows = br.table({"off-plain": off, "on-plain": on, "on-turns": turns})
    assert len(rows) == 4 and rows[3].startswith("on-turns")
    assert off["arm"] is None and off["request_kinds"]["page"]["n"] == 0  # (the dictionary asks no server)
    tried = br.one_pass(ctx, "E2:-ub 128-plain", "on", False, br.parse_arm("E2:-ub 128"))  # (an arm's pass)
    assert tried["arm"] == {"label": "E2:-ub 128", "name": "E2", "flags": ["--ubatch-size", "128"], "slots": 1}
    assert (tmp_path / "E2_-ub_128-plain").is_dir() and tried["pages_done"] == 3 and began[-1] == "on"
    assert br.compare(off_side, tried.pop("_compare"))["identical"]
    settings.translator_device = "cpu"  # (the translator on the processor: "on" reads after the translation, as app)
    cpu = br.one_pass(ctx, "cpu-on-plain", "on", False)
    assert cpu["reads_ahead"] == {} and cpu["found_read"] == 0 and cpu["read_ms"]["n"] == 3
    ctx.ahead_anywhere = True  # (--read-ahead-anywhere: the setting alone, as before that rule)
    anywhere = br.one_pass(ctx, "cpu-anywhere-plain", "on", False)
    assert anywhere["reads_ahead"] == {"kept": 2} and anywhere["found_read"] == 2
    settings.translator_device, ctx.ahead_anywhere = "gpu", False
    arm = br.parse_arm("E4c:--cut-to 10")  # (the replay's own arm: nothing to cut with a dictionary)
    for warm in ("off", "on"):  # (--warm-cut: nothing to warm with a dictionary either)
        got = br.one_pass(ctx, f"E4c-{warm}-turns", "on", True, arm, warm)
        assert got["arm"]["name"] == "E4c" and got["pages_done"] == 3 and got["page_on_show"]["turns"] == 1
        assert got["warm_cut"] == warm and got["cuts"] == 0 and got["warms"]["steps"] == 0
        assert got["warms"]["stepped_sent"] == got["warms"]["cut_warmings"] == 0
        json.dumps(got)
    assert off["warm_cut"] == "on"  # (the default: the app as it runs)


def test_its_warm_cut_passes_measure_the_app_s_warming_over_plamo_and_a_fake_server(settings, tmp_path, monkeypatch,
                                                                                     sample_page, sample_page2,
                                                                                     stub):  # noqa: F811
    """--warm-cut off and on over PLaMo and a fake llama-server (its pairs cut back every few, its warming from a few
    tokens on: the sample pages are short; four earlier pairs the server does not hold before the first request):
    "on" warms each cut pending as a step of its own and steps the backlog's requests whose beginning the server does
    not hold - the app's code, recorded by the tool as "cut" and "stepped" -, "off" neither; the requests themselves
    and the lines stored are the very same."""
    from test_behind_read_ahead import Reader
    from test_plamo import by_prompt
    from test_warm_ahead import _loaded
    from test_warm_cut import _english

    from taslation.translate import models
    from taslation.translate import plamo as pl
    from taslation.translate.base import GrowingContext

    server, url = stub
    server.answer = by_prompt(_english)
    monkeypatch.setattr(models, "make_translator", lambda s, model=None, *, seed=None, engine=None:
                        _loaded(server, url, seed=seed))
    monkeypatch.setattr(pl, "WARM_LEAST", 8)  # (the sample pages' lines are few and short)

    def grown(arm, pipeline):
        pipeline._grown = GrowingContext(grows_to=8, cut_to=3)
        pipeline._grown.extend([(f"これは{i}番目の台詞です。", f"This is line number {i}.") for i in range(4)])

    monkeypatch.setattr(br, "replay_experiment", grown)
    monkeypatch.setattr(br, "SETTLED_S", 0.2)
    images = [sample_page, sample_page2, ImageOps.mirror(sample_page)]
    pages = [SimpleNamespace(open=lambda language="ja", im=im: im.copy()) for im in images]
    settings.translator_device = "gpu"
    ctx = SimpleNamespace(state=tmp_path, settings=settings, readers=Reader(), canned=None, seed=7, pages=pages,
                          turn_pages=[], turn_every=0.0, timeout=60.0, nvml=False, before_pass=lambda s: None)
    passes = br.plan("on", False, False, warm="both")
    assert [p[0] for p in passes] == ["warm-off-plain", "warm-on-plain"]
    off, on = (br.one_pass(ctx, name, mode, turns, arm, warm) for name, mode, turns, arm, warm in passes)
    assert off["warm_cut"] == "off" and on["warm_cut"] == "on" and off["pages_done"] == on["pages_done"] == 3
    assert off["cuts"] == on["cuts"] >= 1
    assert off["warms"]["steps"] == 0 and off["warms"]["cut_warmings"] == 0
    assert on["warms"]["by"].get("cut", 0) >= 1 and on["warms"]["cut_warmings"] >= 1 and on["warms"]["s"] >= 0.0
    assert on["warms"]["by"].get("stepped", 0) >= 1 and on["warms"]["stepped_sent"] >= 1
    same = br.compare(off.pop("_compare"), on.pop("_compare"))
    assert same["identical"] and same["requests"]["apart"] == 0  # (the requests themselves: the very same)
    assert same["requests"]["counts"][0] == same["requests"]["counts"][1] > 0
    rows = br.warm_table({"warm-off-plain": off, "warm-on-plain": on})
    assert rows[1].split()[1] == "off" and rows[2].split()[1] == "on"
    json.dumps({"off": off, "on": on})
