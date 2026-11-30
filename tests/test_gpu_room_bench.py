"""tools/gpu_room_bench.py, the developer's measuring of a judgement of the GPU's memory by the card's capacity: its
rounds, the plans it settles, the per-process counters' parsing and roles, its figures, and what it refuses (beside
another TASlation, Ollama's usual port). No model, no GPU, no Ollama."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import gpu_room_bench as bench  # noqa: E402


def test_the_rounds_are_a_plan_a_filler_and_whether_it_computes():
    assert bench.parse_rounds("A, B,B@400,B@600c,") == [bench.Round("A"), bench.Round("B"), bench.Round("B", 400),
                                                        bench.Round("B", 600, True)]
    assert [r.name for r in bench.parse_rounds("A,B@0,B@200c,T@1200c")] == ["A", "B", "B@200c", "T@1200c"]
    assert bench.parse_rounds("") == []
    for bad in ("C", "B@", "B@-1", "Bc", "B@0c", "a"):
        with pytest.raises(ValueError):
            bench.parse_rounds(bad)


def test_the_plans_are_counted_on_the_cards_capacity():
    from taslation.ocr import place

    facts = place.GpuFacts(6144)
    wanted = [place.Need(place.TRANSLATOR, 2070), place.Need(place.READERS, 690, extra=270),
              place.Need(place.CPT, place.CPT_MIB), place.Need(place.LAMA, 680), place.Need(place.LAYOUT, 360)]
    a = bench.plan_of("A", facts, wanted)
    assert a.gpu == (place.TRANSLATOR, place.READERS, place.LAMA, place.LAYOUT) and a.cpu == (place.CPT,)
    assert a.left == 6144 - (2070 + 690 + 680 + 360) - place.CONTEXT_MIB and a.graphs and a.why == place.ROOM
    b = bench.plan_of("B", facts, wanted)
    assert b.gpu == tuple(n.part for n in wanted) and b.cpu == ()
    assert b.left == 6144 - (2070 + 690 + place.CPT_MIB + 680 + 360) - place.CONTEXT_MIB and b.graphs
    lama = bench.plan_of("L", facts, wanted)
    assert lama.cpu == (place.LAMA,) and lama.left == b.left + 680
    # (the judgement on the 6 GB card: everything on the GPU, the graphs too - plan B)
    today = place.judge(facts, wanted, "processor")
    assert today.cpu == () and today.graphs and set(today.gpu) == set(b.gpu)
    assert bench.plan_of("T", facts, wanted) == today
    smaller = place.GpuFacts(4096)  # (a 4 GB card: CPT and the readers go to the processor, unasked here)
    assert bench.plan_of("T", smaller, wanted) == place.judge(smaller, wanted, "processor")
    assert bench.plan_of("T", smaller, wanted).cpu == (place.CPT, place.READERS)
    with pytest.raises(ValueError):
        bench.plan_of("C", facts, wanted)


def test_a_process_there_before_the_tool_is_never_in_one_of_its_trees():
    # (the desktop's process 1592, whose parent 50 ended long ago, and its child 1600; the tool's server given the
    # number 50 later, with its runner 60: the server's tree is 50 and 60 alone)
    watch = bench.CardWatch(None, before=[1592, 1600, 4, bench.os.getpid()])
    table = [(1592, 50), (1600, 1592), (50, bench.os.getpid()), (60, 50), (4, 0)]
    assert watch.tree_of(50, table) == {50, 60}
    assert watch.tree_of(bench.os.getpid(), table) == {bench.os.getpid(), 50, 60}
    assert bench.os.getpid() not in watch.before


def test_the_counters_are_parsed_by_sample_and_summed_by_role():
    lines = ["noise\n", "S\t1700000000000\n", f"100\tdwm\t{746 * bench.MiB}\t{20 * bench.MiB}\n",
             f"200\tchrome\t{300 * bench.MiB}\t0\n", f"201\tchrome\t{31 * bench.MiB}\t{5 * bench.MiB}\n",
             f"300\tollama\t{2050 * bench.MiB}\t{3 * bench.MiB}\n", f"301\tollama\t{10 * bench.MiB}\t0\n",
             f"400\tpython\t{900 * bench.MiB}\t0\n", f"401\tpython\t{450 * bench.MiB}\t0\n",
             f"500\texplorer\t{155 * bench.MiB}\t0\n", "bad\tline\n", "S\t1700000001000\n",
             f"100\tdwm\t{700 * bench.MiB}\t{66 * bench.MiB}\n"]
    samples = bench.parse_counter_lines(lines)
    assert [t for t, _ in samples] == [1700000000.0, 1700000001.0]
    assert samples[0][1][100] == ("dwm", 746, 20) and samples[1][1] == {100: ("dwm", 700, 66)}
    roles = bench.by_role(samples[0][1], mine={300}, child={400}, filler={401})
    assert roles == {"dwm": (746, 20), "browser": (331, 5), "ours:ollama": (2050, 3), "ollama:other": (10, 0),
                     "ours:python": (900, 0), "filler": (450, 0), "shell": (155, 0)}
    assert bench.role_of(9, "msedgewebview2", set(), set(), set()) == "others"


def test_the_figures_are_median_p90_and_the_windows_by_time():
    found = bench.stats(float(v) for v in range(1, 11))
    assert found == {"n": 10, "median": 5.5, "p90": 9.0, "max": 10.0}
    assert bench.stats([]) is None and bench.said(None) == "-" and bench.said(found, 1) == "5.5/9.0 (10)"
    rows = [(1.0, "a"), (2.0, "b"), (3.5, "c")]
    assert bench.window(rows, 1.5, 3.5) == [(2.0, "b"), (3.5, "c")]
    assert bench.nearest(rows, 3.0) == (3.5, "c") and bench.nearest([], 1.0) is None
    spans = [(1.0, 2.0), (5.0, 6.0)]
    assert bench.beside(spans, 1.9, 2.5) and bench.beside(spans, 4.0, 7.0)
    assert not bench.beside(spans, 2.0, 5.0) and not bench.beside([], 0.0, 9.0)


def test_a_round_is_summed_up_from_its_numbers():
    got = {"plan": {"gpu": ["translator"], "cpu": ["cpt"], "left": 900}, "today": {"cpu": ["cpt"], "graphs": True,
                                                                              "short": 0},
           "phases": {"load": [2.0, 9.5], "pages": [10.0, 20.0]},
           "failed_requests": [{"phase": "pages", "why": "NoAnswer"}, {"phase": "pages", "why": "NoAnswer"}],
           "calls": [[11.0, "pages", "charspot", 15.0, "gpu", False], [12.0, "pages", "charspot", 25.0, "gpu", True],
                     [13.0, "pages", "cpt", 160.0, "cpu", True], [9.0, "load", "nar", 99.0, "gpu", False]],
           "requests": [{"t": 12.1, "phase": "pages", "first_ms": 200.0, "prompt_ms": 30.0, "prompt_n": 40,
                         "ms": 300.0, "eval_n": 20, "eval_ms": 200.0}],
           "spreads": [{"ms": 5000.0, "first_ms": 900.0, "units": [{"unit": 0, "read_ms": 700.0, "crops": 9},
                                                                    {"unit": 1, "read_ms": 800.0, "crops": 8}]}]}
    card = [(7.5, 1300, 4650, 1), (12.0, 4000, 1900, 90), (15.0, 4200, 1700, 95), (25.0, 4300, 1600, 0)]
    samples = [(6.0, {1: ("dwm", 746, 0)}), (15.2, {1: ("dwm", 700, 46), 2: ("ollama", 2050, 0)})]
    r = bench.round_summary(bench.Round("A"), got, card, samples, mine={2}, child_pids=set(), filler_pids=set(),
                            before_t=8.0)
    assert r["before"] == {"used": 1300, "free": 4650} and r["before_roles"] == {"dwm": (746, 0)}
    assert r["pages"]["min_free"] == 1700 and r["pages"]["max_used"] == 4200
    assert r["pages"]["roles_at_peak"] == {"dwm": (700, 46), "ours:ollama": (2050, 0)}
    assert r["readers"]["pages:charspot"]["all"]["median"] == 20.0 and r["readers"]["pages:charspot"]["translating"] == 1
    # (the request ran from 11.8 to 12.1 s: the call ending at 12.0 met it, the one ending at 11.0 did not)
    assert r["readers"]["pages:charspot"]["beside"]["median"] == 25.0
    assert r["readers"]["pages:charspot"]["alone"]["median"] == 15.0
    assert r["readers"]["pages:cpt"]["devices"] == ["cpu"] and r["readers"]["pages:nar"]["all"] is None
    assert r["requests"]["pages"]["tok_s"]["median"] == 100.0
    assert r["spreads"]["first_ms"]["median"] == 900.0 and r["spreads"]["crops"] == 17
    assert r["phase_s"] == {"load": 7.5, "pages": 10.0} and r["failed_requests"] == {"pages": 2}
    said = bench.say_round(r)
    assert any("first lettered 900/900 (1)" in line for line in said)
    assert any("load 7.5" in line and "requests that failed: pages 2" in line for line in said)


def test_it_refuses_ollamas_usual_port_and_beside_another_taslation(monkeypatch, capsys):
    import standin_viewer as sv

    with pytest.raises(SystemExit):
        bench.main(["--port", str(bench.USUAL_PORT)])
    monkeypatch.setattr(sv, "command_lines", lambda: [(4242, "pythonw.exe -m taslation gui")])  # (a person's window)
    monkeypatch.setattr(sv, "processes", lambda: [])
    monkeypatch.setattr(bench, "run", lambda *a: 1 / 0)  # (nothing measured)
    assert bench.main(["--port", "11437"]) == sv.REFUSED and "4242" in capsys.readouterr().err


def test_other_tools_do_not_start_beside_it():
    import standin_viewer as sv

    assert sv.runs_taslation(r"C:\venv\Scripts\python.exe tools\gpu_room_bench.py --port 11437")
