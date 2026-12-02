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


def _side(answers=("Hi", "Yo"), texts=("x", "y"), context_y=(("x", "Hi"),), stored=None):
    requests = [((texts[0],), (), (answers[0],)), ((texts[1],), context_y, (answers[1],))]
    return {"stored": stored if stored is not None else {"a": [((0, 0, 1, 1), answers[0]), ((0, 1, 1, 1), answers[1])]},
            "requests": requests}


def test_two_passes_are_identical_or_say_which_input_of_the_first_request_apart_changed():
    same = br.compare(_side(), _side())
    assert same["identical"] and same["differing"] == 0 and same["lines"] == 2 and "changed" not in same
    model = br.compare(_side(), _side(answers=("Hi", "Ho")))
    assert not model["identical"] and model["differing"] == 1
    assert model["first_request_apart"] == 1 and model["changed"] == "model"
    assert br.compare(_side(), _side(texts=("x", "z")))["changed"] == "read"
    assert br.compare(_side(), _side(context_y=(("x", "Hey"),)))["changed"] == "context"
    store = br.compare(_side(), _side(stored={"a": [((0, 0, 1, 1), "Hi")]}))  # (a bubble one of them lacks)
    assert store["differing"] == 1 and store["changed"] == "store" and "first_request_apart" not in store


def test_its_help_gives_the_command_lines_and_how_to_read_them(capsys):
    with pytest.raises(SystemExit) as done:
        br.main(["--help"])
    assert done.value.code == 0
    out = capsys.readouterr().out
    assert "python tools/behind_replay.py --engine" in out
    assert "--canned 300 --pages 3 --ocr-runs-on cpu" in out and "How to read it" in out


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
    ctx = SimpleNamespace(state=tmp_path, settings=settings, readers=Reader(), canned=None, seed=7, pages=pages[:3],
                          turn_pages=pages[3:], turn_every=0.1, timeout=60.0, nvml=False)
    off = br.one_pass(ctx, "off", False)
    on = br.one_pass(ctx, "on", False)
    turns = br.one_pass(ctx, "on", True)
    assert made == [("off", 7), ("on", 7), ("on", 7)] and not analysis.on()  # (a translator and a log each)
    for got in (off, on, turns):
        assert not got["timed_out"] and got["fed"] == {"caught": 3} and got["pages_done"] >= 3
    assert off["reads_ahead"] == {} and off["found_read"] == 0 and off["read_ms"]["n"] == 3
    assert on["reads_ahead"] == {"kept": 2} and on["found_read"] == 2  # (the 2nd and 3rd read beside a translation)
    assert on["read_ms"]["n"] == 1 and on["read_ahead_ms"]["n"] == 2
    same = br.compare(off.pop("_compare"), on.pop("_compare"))
    assert same["identical"] and same["lines"] > 0 and same["requests"][0] == same["requests"][1] > 0
    shown = turns["page_on_show"]
    assert shown["turns"] == 1 and shown["cancelled"] == 0 and shown["page_ms"]["n"] == 1
    assert shown["first_line_ms"]["n"] == 1 and shown["first_line_ms"]["max"] <= shown["page_ms"]["max"]
    assert "_compare" not in turns
    json.dumps({"off": off, "on": on, "turns": turns})  # (the report: numbers and the program's own words)
    rows = br.table({"off-plain": off, "on-plain": on, "on-turns": turns})
    assert len(rows) == 4 and rows[3].startswith("on-turns")
