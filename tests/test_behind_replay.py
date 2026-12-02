"""tools/behind_replay.py, the developer's replay of the work behind the reader with its read ahead off and on: its
numbers from the analysis log's "behind" lines, the comparison of what two passes stored and asked, its help with the
command lines, what it refuses (beside another TASlation too), the experiments' arms (on the engine's launch, and the
replay's own on the cut of the earlier pairs: E4a's warming between jobs, E4b's steps before a backlog request, E4c's
count), and its passes over fakes (no engine, no model, no window): the same lines stored off and on, the reads ahead
counted, a page on show measured."""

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
    assert said[0].startswith("translations off/off (control): DIFFER (1 of 9 lines apart; requests 6/5, 5 apart, 2 ")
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
    assert got["d1"] == {"n": 1, "parts": {"context block": 1}, "context": 1, "first_line_ms": br.spread([2500.0])}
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


def test_the_replay_s_own_arms_take_their_own_flags_and_leave_the_launch_as_it_is():
    from taslation import llama_server
    from taslation.translate.base import CONTEXT_GROWS_TO

    assert br.parse_arm("E4a") == br.Arm("E4a", "E4a", (), 1) and br.parse_arm("e4b").name == "E4b"
    assert br.parse_arm("E4c:--cut-to 10") == br.Arm("E4c:--cut-to 10", "E4c", ("--cut-to", "10"), 1)
    for spec, said in (("E4c", "E4c needs one of its flags"), ("E4c:--cut-to 61", "takes 60 at the most"),
                       ("E4c:--cut-to 0", "takes 1 or more"), ("E4a:--cut-to 5", "is not one of E4a's flags"),
                       ("E4b:-ub 128", "is not one of E4b's flags")):
        with pytest.raises(ValueError, match=said):
            br.parse_arm(spec)
    assert br.MOST["--cut-to"] == CONTEXT_GROWS_TO  # (the pairs a request is given at the most)
    launch = llama_server.Launch(Path("m.gguf"), "model-id", 8192, True, port=5000)
    base = launch.args("exe")
    for spec in ("E4a", "E4b", "E4c:--cut-to 10"):  # (the replay's own work: the engine launched as today)
        arm = br.parse_arm(spec)
        assert br.arm_args(base, arm) == base
        with br.arm_applied(arm):
            assert launch.args("exe") == base
    e4a = br.parse_arm("E4a")
    assert br.plan("both", False, True, [e4a])[2:] == [("E4a-plain", "on", False, e4a), ("E4a-turns", "on", True, e4a)]


class _Warmer:
    """A translator whose pairs only grow and which warms (`PlamoTranslator.warm_prefix` faked: *steps* steps of 20 ms,
    its *stop* looked at before each), each warming's pairs kept."""

    name = "plamo"
    grows_context = True

    def __init__(self, steps=3):
        self.steps, self.pairs_warmed = steps, []

    def context_fits(self, pairs, notes=""):
        return True

    def translate_page(self, texts, context=(), notes="", **kw):
        return [f"EN {t}" for t in texts]

    def warm_prefix(self, notes, pairs, stop=None):
        self.pairs_warmed.append(len(pairs))
        facts = {"why": "", "steps": 0, "tokens": 0, "left": 500}
        for _ in range(self.steps):
            if stop.is_set():
                facts["why"] = "stopped"
                break
            time.sleep(0.02)
            facts["steps"] += 1
            facts["tokens"] += 128
        return facts


def _pipe(settings, translator, pairs=0):
    """A pipeline over *translator* (its warming as the window has it: `Pipeline.warm_soon`, `Pipeline.stop_warm`), with
    *pairs* earlier pairs."""
    from helpers import FakeOcr

    from taslation.pipeline import Pipeline

    p = Pipeline(settings, ocr=FakeOcr(), translator=translator)
    p._grown.extend((f"j{i}", f"e{i}") for i in range(pairs))
    return p


def test_e4a_warms_the_beginning_after_a_cut_between_two_jobs_and_a_turn_ends_it_between_steps(settings):
    import threading

    warmer = _Warmer()
    pipe = _pipe(settings, warmer, 60)
    exp = br.replay_experiment(br.parse_arm("E4a"), pipe, warmer, lambda: {"who": "behind"}, canned=True)
    assert exp.turned == pipe.stop_warm and warmer.gpu_share() == 1.0  # (the canned engine taken as on the GPU)
    exp.after()  # (60 pairs: the next request extends them - nothing to warm)
    assert not br.cut_pending(pipe) and exp.warmings == [] and warmer.pairs_warmed == []
    pipe._grown.append(("j60", "e60"))
    assert br.cut_pending(pipe)
    exp.after()
    assert warmer.pairs_warmed == [20] and len(pipe._grown) == 61  # (the pairs the next request starts from, kept)
    (w,) = exp.warmings
    assert w["started"] and w["why"] == "done" and w["steps"] == 3 and w["tokens"] == 384 and w["left"] == 500
    assert w["t1"] - w["t0"] >= 0.05  # (the worker waited for it)
    slow = _Warmer(steps=50)  # (a turn ends it between two steps: the page job waits for one step at the most)
    pipe = _pipe(settings, slow, 61)
    exp = br.replay_experiment(br.parse_arm("E4a"), pipe, slow, lambda: {})
    timer = threading.Timer(0.05, exp.turned)
    timer.start()
    began = time.perf_counter()
    exp.after()
    took = time.perf_counter() - began
    timer.join()
    (w,) = exp.warmings
    assert w["why"] == "stopped" and 1 <= w["steps"] < 50 and took < 0.5
    held = _pipe(settings, _Warmer(), 61)  # (not while a page job's changes are held, as the window's warming)
    held._provisional = object()
    exp = br.replay_experiment(br.parse_arm("E4a"), held, held.translator, lambda: {})
    exp.after()
    assert exp.warmings[0]["why"] == "not started" and not exp.warmings[0]["started"]


def test_e4c_cuts_the_pass_s_pairs_to_its_own_count_and_the_other_arms_leave_them(settings):
    from taslation.translate.base import GrowingContext

    pipe = _pipe(settings, _Warmer())
    exp = br.replay_experiment(br.parse_arm("E4c:--cut-to 10"), pipe, pipe.translator, lambda: {})
    assert exp.after is None and exp.turned is None and exp.stepped == []
    grown = pipe._grown
    assert isinstance(grown, GrowingContext) and grown.cut_to == 10 and grown.grows_to == 60
    grown.extend((f"j{i}", f"e{i}") for i in range(61))
    assert br.cut_pending(pipe) and len(grown.take()) == 10 and grown.cuts == 1 and not br.cut_pending(pipe)
    other = _pipe(settings, _Warmer())
    kept = other._grown
    for arm in (None, br.parse_arm("E2:-ub 128"), br.parse_arm("E4b")):
        got = br.replay_experiment(arm, other, other.translator, lambda: {})
        assert other._grown is kept and got.after is None and got.turned is None
    assert not br.cut_pending(SimpleNamespace())  # (no pairs that only grow: never)


class _Stepper:
    """`PlamoTranslator`'s pieces E4b uses faked: the server holding *held* characters of any prompt (`held_of`), each
    warming step kept (`_warm_step`; *on_step* after it, *fail*: it raises), each request kept (`_generate`)."""

    def __init__(self, held=0, on_step=None, fail=False):
        self.held, self.on_step, self.fail = held, on_step, fail
        self.steps, self.asked = [], []

    def held_of(self, prompt):
        return self.held

    def _warm_step(self, prompt):
        if self.fail:
            raise RuntimeError("gone")
        self.steps.append(prompt)
        if self.on_step is not None:
            self.on_step()
        return {"ms": 1.0, "prompt_n": 100}

    def _generate(self, prompt, max_tokens, offset=0, cancel=None, on_slow=None):
        self.asked.append(prompt)
        return "x"


def test_e4b_computes_a_backlog_request_s_beginning_in_steps_and_a_turn_waits_for_one_step_at_most():
    import threading

    import prompt_replay as pr

    from taslation.messages import Cancelled
    from taslation.translate import plamo as pl

    history = [(f"これは{i}番目の行です", f"This is line number {i} of the page") for i in range(30)]
    prompt = _plamo_prompt("次", context="premises", history=history)
    end = [b for _a, b, part in pr.shape_of(prompt).spans if isinstance(part, tuple)][-1]  # (the last pair's end)
    assert pl.tokens_about(prompt[:end]) > 2 * pl.WARM_STEP
    stepper, log = _Stepper(), []
    br.stepped_before(stepper, prompt, threading.Event(), log)
    assert len(stepper.steps) >= 2 and stepper.steps[-1] == prompt[:end]  # (up to the pairs: the line comes after)
    assert all(b.startswith(a) and pl.tokens_about(b[len(a):]) <= pl.WARM_STEP
               for a, b in zip(stepper.steps, stepper.steps[1:]))  # (each extends the one before by a step)
    (rec,) = log
    assert rec["outcome"] == "done" and rec["steps"] == rec["planned"] == len(stepper.steps) and rec["t1"] >= rec["t0"]
    held, log = _Stepper(held=end), []  # (the server holds it: nothing)
    br.stepped_before(held, prompt, None, log)
    assert held.steps == [] and log == []
    turned, log = threading.Event(), []
    turned.set()  # (a turn before the first step: given up, as the request would be)
    with pytest.raises(Cancelled):
        br.stepped_before(_Stepper(), prompt, turned, log)
    assert log[0]["outcome"] == "turned" and log[0]["steps"] == 0
    turned, log = threading.Event(), []
    during = _Stepper(on_step=turned.set)  # (a turn during the first step: that step, then given up)
    with pytest.raises(Cancelled):
        br.stepped_before(during, prompt, turned, log)
    assert len(during.steps) == 1 and log[0]["steps"] == 1 and log[0]["outcome"] == "turned"
    log = []
    br.stepped_before(_Stepper(fail=True), prompt, None, log)  # (a step that fails: the request computes the rest)
    assert log[0]["outcome"] == "failed: RuntimeError"
    who = {"who": "behind"}
    wrapped = _Stepper()
    exp = br.replay_experiment(br.parse_arm("E4b"), SimpleNamespace(), wrapped, lambda: dict(who))
    assert exp.after is None and exp.turned is None
    assert wrapped._generate(prompt, 64, 0, threading.Event(), None) == "x" and wrapped.asked == [prompt]
    assert len(exp.stepped) == 1 and wrapped.steps[-1] == prompt[:end]
    who["who"] = "page"  # (a page's request as ever)
    assert wrapped._generate(prompt, 64) == "x" and len(exp.stepped) == 1


def test_e4b_steps_through_plamo_s_own_warming_and_the_request_after_them_is_the_same(stub):  # noqa: F811
    from test_warm_ahead import PAIRS, _loaded

    server, url = stub
    tr = _loaded(server, url, seed=7)
    tr.translate_page(["一"], PAIRS, notes="premises")  # (the server holds the 40 pairs)
    exp = br.replay_experiment(br.parse_arm("E4b"), SimpleNamespace(), tr, lambda: {"who": "behind"})
    server.requests.clear()
    computed: list = []
    tr.translate_page(["二"], PAIRS[-20:], notes="premises", computed=computed)  # (cut back: all after it is new)
    *steps, request = generates(server)
    assert len(steps) >= 2 and all(s["n_predict"] == 1 for s in steps) and request["n_predict"] > 1
    assert all(b["prompt"].startswith(a["prompt"]) for a, b in zip(steps, [*steps[1:], request]))
    (rec,) = exp.stepped
    assert rec["outcome"] == "done" and rec["steps"] == len(steps)
    other = _loaded(server, url, seed=7)  # (the very request a translator sends without the steps)
    other.translate_page(["一"], PAIRS, notes="premises")
    other.translate_page(["二"], PAIRS[-20:], notes="premises")
    assert generates(server)[-1] == request
    server.requests.clear()
    tr.translate_page(["三"], [*PAIRS[-20:], *computed], notes="premises")  # (it extends the last: no step)
    assert len(generates(server)) == 1 and len(exp.stepped) == 1


def test_e4a_warms_through_the_pipeline_and_plamo_s_own_warming(settings, stub):  # noqa: F811
    from helpers import FakeOcr
    from test_warm_ahead import PAIRS, _loaded

    from taslation.pipeline import Pipeline
    from taslation.translate.base import SentPair

    server, url = stub
    tr = _loaded(server, url, seed=7)
    pipeline = Pipeline(settings, ocr=FakeOcr(), translator=tr)
    pipeline._grown.extend([SentPair(a, b) for a, b in PAIRS + PAIRS[:21]])  # (61: the next request cuts them back)
    exp = br.replay_experiment(br.parse_arm("E4a"), pipeline, tr, lambda: {"who": "behind"})
    exp.after()
    (w,) = exp.warmings
    steps = generates(server)
    assert w["why"] == "done" and w["steps"] == len(steps) >= 2 and all(s["n_predict"] == 1 for s in steps)
    pairs = pipeline.context_pairs()  # (the cut, as the next request takes it)
    assert len(pairs) == 20 and pipeline._grown.cuts == 1
    server.requests.clear()
    tr.translate_page(["次"], pairs, notes=str(pipeline.premises()))
    (request,) = generates(server)
    assert request["prompt"].startswith(steps[-1]["prompt"])  # (it extends the warmed beginning)
    exp.after()  # (no cut left: nothing more)
    assert len(exp.warmings) == 1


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
    rec = br.Recorder(translator, lambda: {"who": "behind", "page": 1})
    history = [(f"行{i}", f"Line {i}") for i in range(3)]
    whole = _plamo_prompt("四", history=history)
    prefix = whole[:[b for _a, b, part in pr.shape_of(whole).spans if isinstance(part, tuple)][-1]]
    client.warm(prefix, seed=7)  # (before a request, on the worker: E4b)
    thread = threading.Thread(target=client.warm, args=(prefix,), name="taslation-warm")  # (`Pipeline.warm_soon`'s)
    thread.start()
    thread.join()
    translator.translate_page(["四"], history)
    assert client.warmed == [prefix, prefix] and [w["by"] for w in rec.warms] == ["stepped", "warm_soon"]
    first = rec.warms[0]
    assert first["who"] == "behind" and first["prompt_n"] == 300 and first["cache_n"] == 10
    assert first["t1"] >= first["t0"]
    assert "四" not in json.dumps(rec.warms, ensure_ascii=False) and "Line" not in json.dumps(rec.warms)  # (counts)
    (req,) = rec.requests  # (the steps are not requests)
    assert req["parts"] == "extends" and req["after_warm"] and not req["switched"] and req["prev_outcome"] == "answer"
    assert br.request_kinds(rec.requests)["behind"]["after_warm"] == 1


def test_a_pass_s_warming_steps_and_e4_s_records_in_numbers():
    warms = [{"by": "stepped", "t0": 1.0, "t1": 1.2, "outcome": "answer", "prompt_n": 120},
             {"by": "warm_soon", "t0": 2.0, "t1": 2.1, "outcome": "answer", "prompt_n": 100},
             {"by": "warm_soon", "t0": 4.0, "t1": 4.1, "outcome": "TranslationError"}]
    requests = [{"who": "page", "t0": 1.21, "t1": 1.3, "outcome": "answer"},
                {"who": "behind", "t0": 1.25, "t1": 1.5, "outcome": "answer"}]
    exp = SimpleNamespace(warmings=[{"t0": 2.0, "t1": 2.15, "started": True, "why": "done"},
                                    {"t0": 3.0, "t1": 3.0, "started": False, "why": "not started"}],
                          stepped=[{"t0": 0.95, "t1": 1.22, "outcome": "done"},
                                   {"t0": 5.0, "t1": 5.1, "outcome": "turned"}])
    got = br.warm_numbers(warms, requests, exp)
    assert got["steps"] == 3 and got["by"] == {"stepped": 1, "warm_soon": 2} and got["tokens"] == 220
    assert got["step_ms"] == br.spread([200.0, 100.0]) and got["step_tokens"] == br.spread([120, 100])
    assert got["warmings"] == 2 and got["warmings_why"] == {"done": 1, "not started": 1}
    assert got["warmings_ms"] == br.spread([150.0])
    assert got["stepped"] == 2 and got["stepped_turned"] == 1
    assert got["stepped_then_ms"] == br.spread([250.0]) and got["stepped_and_request_ms"] == br.spread([550.0])
    said = br.warms_said("E4b-turns", {"cuts": 2, "warms": got})
    assert len(said) == 3 and said[0].startswith("E4b-turns: 2 cuts of the earlier pairs; 3 warming steps")
    assert said[1].startswith("  E4a: 2 warmings after a job") and said[2].startswith("  E4b: 2 requests")
    none = br.warm_numbers([], [], SimpleNamespace(warmings=[], stepped=[]))
    assert br.warms_said("base-plain", {"cuts": 0, "warms": none}) == []
    assert br.warms_said("base-plain", {"cuts": 3, "warms": none})[0].startswith("base-plain: 3 cuts")
    shown = [{"turn": 0, "turned": 10.0, "turned_wall": 5000.0, "started": 10.0, "started_wall": 5000.0,
              "first": 10.5, "end": 11.0, "end_wall": 6000.0, "under_way": "idle", "ahead": False, "cancelled": False}]
    (part,) = br.turn_parts(shown, [], [], [{"t0": 9.9, "t1": 10.1}])  # (a warming step in the server at the turn)
    assert part["warm_in_flight"] and not part["in_flight"]
    assert ", a warming step in the server)" in br.turn_rows([part])[0]
    summary = br.turn_summary([part])
    assert summary["warm_in_flight"] == 1
    assert ", a warming step at 1" in br.turns_said("E4a-turns", {"parts": summary, "turns_each": [part]})[0]


def test_the_passes_follow_the_read_ahead_and_the_control():
    assert br.plan("both", False, True) == [("off-plain", "off", False, None), ("off-turns", "off", True, None),
                                            ("on-plain", "on", False, None), ("on-turns", "on", True, None)]
    assert br.plan("on", False, False) == [("on-plain", "on", False, None)]
    assert br.plan("both", True, True) == [("off-plain", "off", False, None), ("off-plain-again", "off", False, None)]
    e1, e2 = br.parse_arm("E1"), br.parse_arm("E2:-ub 128")
    assert br.plan("both", False, True, [e1, e2]) == [  # (base = today's launch, the read ahead on)
        ("base-plain", "on", False, None), ("base-turns", "on", True, None), ("E1-plain", "on", False, e1),
        ("E1-turns", "on", True, e1), ("E2:-ub 128-plain", "on", False, e2), ("E2:-ub 128-turns", "on", True, e2)]
    assert br.plan("off", False, False, [e1]) == [("base-plain", "off", False, None), ("E1-plain", "off", False, e1)]
    assert br.folder_name("E2:-ub 128-plain") == "E2_-ub_128-plain"


def _resolved(**given):
    args = {"engine": False, "canned": 10, "processor_only": False, "pages": None, "turn_pages": None,
            "turn_every": None, "ocr_runs_on": None, "tries": [], "control": False, "server": "fresh", **given}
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
                        ({"tries": ["E1", "E1"]}, "each arm once"), ({"turn_pages": -1}, "--turn-pages")):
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
    assert 'python tools/behind_replay.py --engine --try E4a --try E4b --try "E4c:--cut-to 10"' in out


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
    for spec in ("E4a", "E4b", "E4c:--cut-to 10"):  # (the replay's own arms: nothing to warm or cut with a dictionary)
        arm = br.parse_arm(spec)
        got = br.one_pass(ctx, f"{spec}-turns", "on", True, arm)
        assert got["arm"]["name"] == arm.name and got["pages_done"] == 3 and got["page_on_show"]["turns"] == 1
        assert got["cuts"] == 0 and got["warms"]["steps"] == 0 and got["warms"]["stepped"] == 0
        json.dumps(got)
