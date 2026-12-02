"""tools/behind_replay.py, the developer's replay of the work behind the reader with its read ahead off and on: its
numbers from the analysis log's "behind" lines, the comparison of what two passes stored and asked, its help with the
command lines, what it refuses (beside another TASlation too), and its passes over fakes (no engine, no model, no
window): the same lines stored off and on, the reads ahead counted, a page on show measured."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers import EN_TEXTS
from PIL import ImageOps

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
    assert said[0].startswith("on-turns: a turn's parts") and "at 1 turns" in said[0] and len(said) == 1 + 2 + 1


def test_the_passes_follow_the_read_ahead_and_the_control():
    assert br.plan("both", False, True) == [("off-plain", "off", False), ("off-turns", "off", True),
                                            ("on-plain", "on", False), ("on-turns", "on", True)]
    assert br.plan("on", False, False) == [("on-plain", "on", False)]
    assert br.plan("both", True, True) == [("off-plain", "off", False), ("off-plain-again", "off", False)]


def test_its_help_gives_the_command_lines_and_how_to_read_them(capsys):
    with pytest.raises(SystemExit) as done:
        br.main(["--help"])
    assert done.value.code == 0
    out = capsys.readouterr().out
    assert "python tools/behind_replay.py --engine" in out
    assert "--canned 300 --pages 3 --ocr-runs-on cpu" in out and "How to read it" in out
    assert "python tools/behind_replay.py --engine --control" in out and "--server {fresh,kept}" in out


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
    same = br.compare(off.pop("_compare"), on.pop("_compare"))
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
