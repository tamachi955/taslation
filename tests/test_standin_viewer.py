"""The browser-type stand-in viewer (tools/standin_viewer) and its driver's plan (tools/standin_e2e.py), with no
browser, no GPU and no translation engine: the script's format, the page with nothing to fetch from anywhere, its
files written in the scratch folder alone, the window found only in the tree the tool started with its token, the
guard on the window TASlation chose, the band's code read back from a frame, and no run beside another TASlation."""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import standin_e2e  # noqa: E402
import standin_viewer as sv  # noqa: E402


# ---------------------------------------------------------------------------------------------------- the script
def test_script_round_trips():
    text = "g1,m1,w1200,n,w2500-3500,p,j12,f,f700,s1500,t700,b2,t,b,e"
    steps = sv.parse_script(text)
    assert sv.format_script(steps) == text
    assert sv.parse_script(sv.format_script(steps)) == steps
    assert steps[4] == sv.Step("w", 2500, 3500)
    assert steps[5] == sv.Step("p") and steps[6] == sv.Step("j", 12)
    assert steps[10:14] == [sv.Step("t", 700), sv.Step("b", 2), sv.Step("t"), sv.Step("b")]


@pytest.mark.parametrize("bad", ["q1", "w", "g", "j", "w9-3", "n5-6", "w-3", "ww1", "x2", "z5", "y3-4", "c1-2"])
def test_bad_steps_refused(bad):
    with pytest.raises(ValueError):
        sv.parse_script(bad)


def test_the_page_knows_every_step_the_script_has():
    html = sv.HTML.read_text(encoding="utf-8")
    page_ops = re.search(r"\^\(\[([a-z]+)\]\)", html)
    assert page_ops is not None and set(page_ops.group(1)) == set(sv.OPS)


def test_the_plan_foresees_the_screens_and_holds_each_scenario():
    names = standin_e2e.wanted("all")
    assert names == ["c", "a", "b", "d", "e", "x", "f2"]
    count = standin_e2e.pages_needed(names)
    segments, steps = standin_e2e.build_plan(names, count + 6, cancel_first=count, soft_ms=700)
    text = sv.format_script(steps)
    for s in segments:
        assert f"g{s.go},m{s.go}," in text
    assert text.endswith(",e")
    turns = {s.name: s.screens for s in segments}
    assert turns["c"] == [(2, True), (4, True), (6, True)]
    assert turns["e"][:3] == [(48, True), (46, True), (44, True)]  # turning back
    assert turns["e"][-1] == (48, True)
    # x: the screens of little text added after the others, soft long and half as sharp, then back where it was
    assert turns["x"] == [(count, True), (count + 2, True), (count + 4, True), (48, True)]
    assert f"t700,b2,j{count},w5000," in text and ",t,b,j48,w4000," in text
    assert turns["f2"] == [(49, False), (50, False)]  # single pages once the window is narrow
    assert standin_e2e.wanted("f2,a") == ["a", "f2"]
    assert standin_e2e.wanted("f2") == ["f2"]  # the narrow window alone
    # f3 (by its name only): a's slow reading on single pages, after f2 when both are asked
    assert "f3" not in names and standin_e2e.wanted("f3,f2") == ["f2", "f3"]
    narrow, _steps = standin_e2e.build_plan(["f3"], standin_e2e.pages_needed(["f3"]))
    assert narrow[0].screens == [(k, False) for k in range(1, 10)]
    both, _steps = standin_e2e.build_plan(["f2", "f3"], standin_e2e.pages_needed(["f2", "f3"]))
    assert both[1].screens == [(k, False) for k in range(3, 12)]
    with pytest.raises(SystemExit):
        standin_e2e.wanted("a,y")  # (q is scenario q, for a stand-in with a profile)


def test_scenario_s_slides_the_page_with_the_pointer_and_turns_only_where_it_is_let_go_at_the_edge():
    """(by its name only) the page slid to the window's edge and let go: the next screen; slid 150 px and let go: it
    snaps back 400 ms after the release, no turn; slid the other way to the edge: the screen before; a slow slide held
    long: the next."""
    assert "s" not in standin_e2e.wanted("all") and standin_e2e.wanted("s") == ["s"]
    segments, steps = standin_e2e.build_plan(["s"], standin_e2e.pages_needed(["s"]))
    (s,) = segments
    assert s.screens == [(2, True), (4, True), (2, True), (4, True)]
    slides = [(step.op, step.a, step.b) for step in steps if step.op in "rlo"]
    assert slides == [("r", 700, None), ("o", None, None), ("r", 600, 150), ("o", 400, None), ("l", 700, None),
                      ("o", None, None), ("r", 1500, None), ("o", None, None)]
    with pytest.raises(ValueError):
        sv.parse_script("n,o-5")  # (a distance is a slide's alone)


@pytest.mark.parametrize("gone", ["r", "t", "t2", "o", "z", "f"])
def test_the_scenarios_of_the_former_own_window_are_unknown_ones(gone):
    """(the scenarios that turned pages through TASlation's window, its full screen, over the book, the side view
    and the enlarged window went with that window in 2.0.0: asked by name, the run stops before anything starts)"""
    assert gone not in standin_e2e.SCENARIOS
    with pytest.raises(SystemExit, match=f"unknown scenario.*{gone}"):
        standin_e2e.wanted(f"a,{gone}")


def test_scenario_fg_is_the_start_and_one_turn_then_twenty_seconds_by_its_name_only():
    assert standin_e2e.SCENARIOS["fg"][1] == ["n", "w20000"] and "fg" in standin_e2e.NAMED_ONLY
    assert "fg" not in standin_e2e.wanted("all") and standin_e2e.wanted("fg") == ["fg"]


def test_the_keys_after_the_start_and_each_turn_are_judged_on_who_was_in_front_and_the_page_s_keys():
    """(`standin_e2e.keys_report`: the moments from the chooser's answer and each turn's first draw, KEYS_GRACE_MS on;
    the kinds in front from the watch's 10 ms looks, the page's keys from its own ``keys on=`` words)"""
    t0 = 1000.0
    see = SimpleNamespace(front_kinds=[(t0 * 1000 - 50, "dialog"), ((t0 + 0.4) * 1000, "root"),
                                       ((t0 + 0.6) * 1000, "standin"), ((t0 + 4.0) * 1000, "dialog"),
                                       ((t0 + 6.5) * 1000, "standin"), ((t0 + 12.0) * 1000, "root")])
    director = SimpleNamespace(see=see, chooser_rows=[{"answered_t": t0 * 1000}],
                               notes=SimpleNamespace(app_events=[]))
    events = [{"ev": "keys", "on": "1", "t": (t0 + 0.6) * 1000}, {"ev": "keys", "on": "0", "t": (t0 + 4.0) * 1000},
              {"ev": "keys", "on": "1", "t": (t0 + 6.5) * 1000}, {"ev": "end", "t": (t0 + 20.0) * 1000}]
    turns = [{"why": "next", "soft_t": (t0 + 10.0) * 1000}]
    out = standin_e2e.keys_report(director, events, 0.0, turns, (t0 + 30) * 1000, lambda t: t)
    start, turn = out["moments"]
    assert start["what"] == "start" and start["in_front"] == ["standin", "dialog"] and start["ok"]
    # (the hidden window in front)
    assert turn["what"] == "turn 1" and turn["in_front"] == ["standin", "root"] and not turn["ok"]
    assert out["page_said_keys"] is True
    see.front_kinds[-1] = ((t0 + 12.0) * 1000, "standin")
    events.insert(3, {"ev": "keys", "on": "0", "t": (t0 + 12.0) * 1000})  # (the stand-in in front, its page blurred)
    turn = standin_e2e.keys_report(director, events, 0.0, turns, (t0 + 30) * 1000, lambda t: t)["moments"][1]
    assert not turn["ok"] and turn["standin_without_keys_ms"] == 8000
    assert standin_e2e.keys_report(SimpleNamespace(), events, 0.0, turns, 0.0, lambda t: t) is None


def test_a_window_of_another_process_in_front_is_told_with_its_moment():
    """(`standin_e2e.keys_report`: each "other" in front comes with the description the watch noted at the look that
    saw it, `standin_seethrough.SeeWatch.other_fronts`; a moment without one carries none)"""
    t0 = 1000.0
    console = {"class": "ConsoleWindowClass", "visible": True, "size": [993, 519], "image": "conhost.exe",
               "whose": "ours", "title": "C:\\engine\\llama-server.exe"}
    search = {"class": "Windows.UI.Core.CoreWindow", "visible": True, "size": [1024, 768], "image": "SearchHost.exe",
              "whose": "foreign"}
    see = SimpleNamespace(front_kinds=[((t0 + 2.0) * 1000, "other"), ((t0 + 2.5) * 1000, "standin"),
                                       ((t0 + 11.5) * 1000, "other"), ((t0 + 13.0) * 1000, "standin")],
                          other_fronts=[((t0 + 2.0) * 1000, console), ((t0 + 11.5) * 1000, search),
                                        ((t0 + 12.0) * 1000, console)])
    director = SimpleNamespace(see=see, chooser_rows=[{"answered_t": t0 * 1000}],
                               notes=SimpleNamespace(app_events=[]))
    events = [{"ev": "keys", "on": "1", "t": (t0 + 2.5) * 1000}, {"ev": "end", "t": (t0 + 20.0) * 1000}]
    turns = [{"why": "next", "soft_t": (t0 + 10.0) * 1000}]
    out = standin_e2e.keys_report(director, events, 0.0, turns, (t0 + 30) * 1000, lambda t: t)
    start, turn = out["moments"]
    assert start["in_front"] == ["other", "standin"] and not start["ok"] and start["other_windows"] == [console]
    # (one window after another while "other" stays in front: both, in their order)
    assert turn["in_front"] == ["standin", "other"] and turn["other_windows"] == [search, console]
    assert [d for _t, d in out["other_fronts"]] == [console, search, console]
    see.front_kinds, see.other_fronts = [((t0 + 2.0) * 1000, "standin")], []
    assert all("other_windows" not in m for m in
               standin_e2e.keys_report(director, events, 0.0, turns, (t0 + 30) * 1000, lambda t: t)["moments"])


def test_a_window_the_runner_s_tidy_minimised_in_front_is_told_but_is_no_fault_and_any_other_still_is():
    """(`standin_e2e.keys_report`: "tidied" - a window the runner image left that the run minimised, still minimised
    at the look, `runner_desktop` - is listed with its moment from ``tidied_fronts`` and does not fail it; "other" in
    the same run still does)"""
    t0 = 1000.0
    terminal = {"class": "CASCADIA_HOSTING_WINDOW_CLASS", "visible": True, "size": [160, 28],
                "image": "WindowsTerminal.exe", "whose": "foreign"}
    search = {"class": "Windows.UI.Core.CoreWindow", "visible": True, "size": [1024, 768], "image": "SearchHost.exe",
              "whose": "foreign"}
    see = SimpleNamespace(front_kinds=[((t0 + 0.5) * 1000, "tidied"), ((t0 + 2.5) * 1000, "standin"),
                                       ((t0 + 11.5) * 1000, "other"), ((t0 + 13.0) * 1000, "standin")],
                          other_fronts=[((t0 + 11.5) * 1000, search)],
                          tidied_fronts=[((t0 + 0.5) * 1000, terminal)])
    director = SimpleNamespace(see=see, chooser_rows=[{"answered_t": t0 * 1000}],
                               notes=SimpleNamespace(app_events=[]))
    events = [{"ev": "keys", "on": "1", "t": (t0 + 2.5) * 1000}, {"ev": "end", "t": (t0 + 20.0) * 1000}]
    turns = [{"why": "next", "soft_t": (t0 + 10.0) * 1000}]
    out = standin_e2e.keys_report(director, events, 0.0, turns, (t0 + 30) * 1000, lambda t: t)
    start, turn = out["moments"]
    assert start["in_front"] == ["tidied", "standin"] and start["ok"] and start["tidied_windows"] == [terminal]
    assert "other_windows" not in start
    assert turn["in_front"] == ["standin", "other"] and not turn["ok"] and turn["other_windows"] == [search]
    assert "tidied_windows" not in turn
    assert [d for _t, d in out["tidied_fronts"]] == [terminal] and [d for _t, d in out["other_fronts"]] == [search]
    # the same window as "other" (not minimised, or not one the run minimised): the start fails as before
    see.front_kinds[0], see.tidied_fronts, see.other_fronts = ((t0 + 0.5) * 1000, "other"), [], [
        ((t0 + 0.5) * 1000, terminal)]
    start = standin_e2e.keys_report(director, events, 0.0, turns, (t0 + 30) * 1000, lambda t: t)["moments"][0]
    assert start["in_front"] == ["other", "standin"] and not start["ok"] and start["other_windows"] == [terminal]


def test_a_window_in_front_is_described_by_class_size_program_and_whose_and_a_foreign_one_never_by_its_title(
        monkeypatch):
    """(`standin_seethrough.describe_front`, `whose_process`: names from the process table alone; the title is read
    only of a window of a process this run started, never of a program of the computer's own)"""
    import standin_seethrough as ss

    own = 100
    table = [(own, 1, "python.exe"), (200, own, "llama-server.exe"), (201, own, "python.exe"),
             (210, 200, "conhost.exe"), (300, own, "chrome.exe"), (301, 300, "chrome.exe"), (400, 2, "SearchHost.exe")]
    browser = {300, 301}
    assert ss.whose_process(200, own, browser, table) == ("engine", "llama-server.exe")
    assert ss.whose_process(201, own, browser, table) == ("ours", "python.exe")
    assert ss.whose_process(210, own, browser, table) == ("ours", "conhost.exe")  # (under the engine: the run's)
    assert ss.whose_process(301, own, browser, table) == ("browser", "chrome.exe")
    assert ss.whose_process(400, own, browser, table) == ("foreign", "SearchHost.exe")
    assert ss.whose_process(999, own, browser, table) == ("foreign", "")  # (gone before the look)
    assert ss.whose_process(own, own, browser, table) == ("own", "python.exe")  # (TASlation's windows: the run's)
    pids = {11: 400, 12: 200, 13: 210}
    asked: list[int] = []
    monkeypatch.setattr(ss, "window_pid", lambda hwnd: pids[hwnd])
    monkeypatch.setattr(ss, "_class_of", lambda hwnd: "ConsoleWindowClass")
    monkeypatch.setattr(ss, "_size_of", lambda hwnd: [640, 480])
    monkeypatch.setattr(ss, "_title_of", lambda hwnd: asked.append(hwnd) or "a title")
    monkeypatch.setattr(ss, "_user32", SimpleNamespace(IsWindowVisible=lambda hwnd: hwnd != 13))
    assert ss.describe_front(11, own, browser, table) == {
        "class": "ConsoleWindowClass", "visible": True, "size": [640, 480], "image": "SearchHost.exe",
        "whose": "foreign"}
    assert asked == []  # (a foreign program's window: its title is never read)
    engine = ss.describe_front(12, own, browser, table)
    assert (engine["whose"], engine["title"]) == ("engine", "a title") and asked == [12]
    hidden = ss.describe_front(13, own, browser, table)
    assert (hidden["visible"], hidden["whose"], hidden["title"]) == (False, "ours", "a title")


def test_the_start_clock_times_the_chooser_the_book_s_name_and_the_gpu_s_dialog_from_the_window_s_making():
    """(`standin_e2e.start_clock`: the driver's first chooser row, the first book's-name dialog as it was on the
    screen, the GPU's dialog where it came; None for what did not come)"""
    notes = SimpleNamespace(app_events=[{"kind": "ready", "t": 3000.0}], displays=[{"t": 4100.0, "lettered": True}],
                            book_dialogs=[{"t": 1500.0, "shown_t": 1530.0, "answered_t": 3060.0}], gpu_dialogs=[])
    chooser = [{"t": 430.0, "answered_t": 880.0}, {"t": 9000.0, "answered_t": None}]
    out = standin_e2e.start_clock(notes, None, 0.0, 190.0, 220.0, chooser)
    assert {k: out[k] for k in ("chooser_ms", "chooser_answered_ms", "book_dialog_ms", "book_answered_ms",
                                "gpu_dialog_ms", "ready_ms", "first_lettered_ms")} == {
        "chooser_ms": 430, "chooser_answered_ms": 880, "book_dialog_ms": 1530, "book_answered_ms": 3060,
        "gpu_dialog_ms": None, "ready_ms": 3000, "first_lettered_ms": 4100}
    notes.book_dialogs, notes.gpu_dialogs = [], [{"t": 2000.0}]
    out = standin_e2e.start_clock(notes, None, 0.0, 190.0, 220.0)
    assert (out["chooser_ms"], out["book_dialog_ms"], out["gpu_dialog_ms"]) == (None, None, 2000)


def _plan(wait_done=None):
    names = standin_e2e.wanted("all")
    first = standin_e2e.pages_needed(names)
    return first, standin_e2e.build_plan(names, first + 6, first, 700, wait_done)


def test_without_wait_done_the_script_is_as_written():
    first, (segments, steps) = _plan()
    assert standin_e2e.build_plan(standin_e2e.wanted("all"), first + 6, cancel_first=first, soft_ms=700)[1] == steps
    assert not any(s.op in "hk" for s in steps)  # no hold, no soft frame kept
    for s in segments:
        if s.name != "x":
            assert s.steps == standin_e2e.SCENARIOS[s.name][1]
    x = next(s for s in segments if s.name == "x")
    assert x.steps == ["t700", "b2", f"j{first}", "w5000", f"j{first + 2}", "w5000", f"j{first + 4}", "w5000", "t",
                       "b", "j48", "w4000"]  # (back to e's last page)


def test_wait_done_holds_every_rest_the_last_too_and_keeps_x_soft_until_asked():
    _first, (plain, _steps) = _plan()
    _first, (held, held_steps) = _plan(wait_done=60.0)
    assert [s.screens for s in held] == [s.screens for s in plain]  # the same turns to the same screens
    holds = [s.a for s in held_steps if s.op == "h"]
    assert holds == list(range(1, len(holds) + 1))  # numbered through the script
    for p, h in zip(plain, held):
        if h.name not in standin_e2e.HOLD_SCENARIOS:  # c, b: as written
            assert h.steps == p.steps
            continue
        bare = [s for s in h.steps if not s.startswith("h")]
        if h.name == "x":
            assert bare[0] == "k15000" and "k" in bare  # (kept until asked, 15 s at most; then as before)
            bare = [{"k15000": "t700", "k": "t"}.get(s, s) for s in bare]
        assert bare == p.steps
        rests = [s for s in p.steps if s.startswith("w") and int(s[1:].split("-")[0]) >= standin_e2e.REST_MS]
        assert sum(1 for s in h.steps if s.startswith("h")) == len(rests)  # each rest a reader takes ...
        for k, step in enumerate(h.steps):
            if step.startswith("h"):
                before = h.steps[k - 1]
                assert before.startswith("w") and int(before[1:].split("-")[0]) >= standin_e2e.REST_MS
        # ... the one at the end too: the driver changes the window for the next scenario once the stand-in waits
        assert h.steps[-1].startswith("h"), h.name
    by = {s.name: s.steps for s in held}
    assert by["a"][:4] == ["n", "w6000-8000", "h1", "n"] and by["a"][-3:] == ["n", "w6000-8000", "h9"]
    assert [s for s in by["d"] if s.startswith("h")] == ["h10", "h11", "h12", "h13", "h14"]
    assert "w300" in by["d"] and by["d"][by["d"].index("w300") + 1] == "f700"  # (a quick turn: no hold)
    assert sum(1 for s in by["x"] if s.startswith("h")) == 4
    assert by["f2"] == ["n", "w6000", next(s for s in by["f2"] if s.startswith("h")), "n", "w6000", by["f2"][-1]]
    text = sv.format_script(held_steps)  # x's last page is held before f2's narrow window comes
    f2 = next(s for s in held if s.name == "f2")
    assert f",w4000,{by['x'][-1]},g{f2.go},m{f2.go}," in text
    _first, (short, _s) = _plan(wait_done=8.0)
    assert next(s for s in short if s.name == "x").steps[0] == "k8000"  # never longer than the cap


def test_a_hold_is_over_once_its_page_is_finished_the_window_rests_without_it_or_the_cap():
    over = standin_e2e.hold_over
    shown = {"page": 4, "spread": True, "kind": "translated"}
    assert over((4, True), "sharp", shown, 0.0, 1.0, 60) == "finished"
    assert over((4, True), "sharp", {**shown, "kind": "final"}, 0.0, 1.0, 60) == "finished"
    assert over((4, True), "sharp", {**shown, "kind": "filling"}, 0.0, 1.0, 60) is None
    assert over((4, True), "sharp", {**shown, "page": 2}, 0.0, 1.0, 60) is None  # another page's picture
    assert over((4, True), "soft", shown, 9.0, 1.0, 60) is None  # (kept soft: neither finished nor at rest on it)
    assert over((4, True), "black", shown, 9.0, 1.0, 60) is None
    assert over((4, True), "sharp", {**shown, "kind": "live"}, standin_e2e.IDLE_S, 1.0, 60) == "idle"
    assert over((4, True), "sharp", {**shown, "kind": "live"}, standin_e2e.IDLE_S - 0.1, 1.0, 60) is None
    assert over((4, True), "sharp", None, 0.5, 60.0, 60) == "cap"


def test_scenario_rt_holds_its_three_rests_by_its_policies_and_is_by_its_name_only():
    assert "rt" not in standin_e2e.wanted("all") and standin_e2e.wanted("rt") == ["rt"]
    segments, steps = standin_e2e.build_plan(["rt"], 40, wait_done=60.0)
    assert segments[0].steps == ["n", "w2500", "h1", "n", "w2500", "h2", "p", "w2500", "h3"]
    assert segments[0].screens == [(2, True), (4, True), (2, True)]  # (on, on while the model runs, back)
    me = SimpleNamespace(wait_refined=None)
    assert [standin_e2e.Director.hold_policy(me, "rt", k) for k in range(3)] == ["turning", "finished", "refined"]
    assert standin_e2e.Director.hold_policy(me, "a", 0) == "finished"
    me.wait_refined = 90.0
    assert standin_e2e.Director.hold_policy(me, "a", 4) == "refined"
    assert standin_e2e.Director.hold_policy(me, "rt", 1) == "finished"  # (rt's own: the page turned to mid-run)
    for argv, why in ((["--scenario", "rt"], "with --wait-done"), (["--wait-refined", "30"], "with --wait-done")):
        with pytest.raises(SystemExit, match=why):
            standin_e2e.main(argv)


def test_a_finished_page_s_hold_is_held_on_for_the_inpainting_as_its_policy_says():
    over = standin_e2e.refine_hold_over
    state = {"owed": 2, "filled": 0, "running": True, "refines": True, "done": False}
    assert over("finished", state, 0.0, 0.0, 60) == "finished"
    assert over("refined", {**state, "refines": False}, 0.0, 0.0, 60) == "no pass"  # (a GPU, the model at once)
    assert over("refined", state, 9.0, 10.0, 60) is None
    assert over("refined", {**state, "owed": 0, "filled": 2}, 0.0, 10.0, 60) == "refined"
    assert over("refined", {**state, "done": True}, 0.0, 10.0, 60) == "pass done"  # (a step could do nothing)
    assert over("refined", state, 0.0, 60.0, 60) == "cap"
    turning = standin_e2e.TURN_IN_RUN_S
    assert over("turning", state, turning, 5.0, 60) is None  # (two owed and none refined yet: the second's run)
    assert over("turning", {**state, "filled": 1, "owed": 1}, turning - 0.1, 5.0, 60) is None
    assert over("turning", {**state, "filled": 1, "owed": 1}, turning, 5.0, 60) == "in a run"
    assert over("turning", {**state, "owed": 1}, turning, 5.0, 60) == "in a run"  # (its only one)
    assert over("turning", {**state, "owed": 1, "running": False}, 9.0, 5.0, 60) is None
    assert over("turning", {**state, "owed": 0}, 0.0, 0.0, 60) == "none owed"
    # the window's page on show not yet the screen's (its finished picture comes before its result): held, to the cap
    for policy in ("refined", "turning"):
        assert over(policy, {**state, "owed": 0, "current": False}, 0.0, 10.0, 60) is None
        assert over(policy, {**state, "owed": 0, "current": False}, 0.0, 60.0, 60) == "cap"


def test_wait_refined_lets_a_finished_page_go_once_it_owes_no_inpainting(monkeypatch):
    import threading

    states = [{"owed": 2, "filled": 0, "running": True, "refines": True, "done": False}]
    monkeypatch.setattr(standin_e2e, "refine_state", lambda app: states[-1])
    released = []
    notes = SimpleNamespace(lock=threading.Lock(), displays=[], requests=[], jobs=[])
    me = SimpleNamespace(wait_done=60.0, wait_refined=30.0, holds=[], keeps=[], notes=notes, idle_since=None,
                         screen_now=(4, True), screen_state="sharp", screen_since=0.0, app=None,
                         release=lambda **k: released.append(k))
    me.refine_wait = lambda hold, why, now: standin_e2e.Director.refine_wait(me, hold, why, now)
    current = [(2, True)]  # (the screen the window's page on show was read from: the one before, its result to come)
    me.result_screen = lambda: current[-1]
    me.holds.append({"id": 1, "segment": "a", "page": 4, "spread": True, "at": 10.0, "why": None, "waited_ms": None,
                     "policy": "refined"})
    notes.displays.append({"t": 0, "page": 4, "spread": True, "state": "final", "kind": "final", "lettered": 3})
    states.append({**states[-1], "owed": 0})  # (the page before's, refined: says nothing of this one)
    standin_e2e.Director.waits(me, 12.0)  # (its finished picture, before its result: held, nothing noted owed)
    assert released == [] and me.holds[0].get("owed_at_finish") is None
    current.append((4, True))
    states.append({**states[0]})
    standin_e2e.Director.waits(me, 13.0)  # (its result come: held on, two owed)
    assert released == [] and me.holds[0]["owed_at_finish"] == 2
    states.append({**states[-1], "owed": 1, "filled": 1})
    standin_e2e.Director.waits(me, 19.0)
    assert released == []
    states.append({**states[-1], "owed": 0, "filled": 2, "running": False})
    standin_e2e.Director.waits(me, 25.5)
    hold = me.holds[0]
    assert released == [{"hold": 1}] and hold["why"] == "finished" and hold["refine_why"] == "refined"
    assert hold["refine_ms"] == 13500 and hold["owed_at_release"] == 0 and hold["filled_at_release"] == 2
    report = standin_e2e.Director.waits_report(me)["holds"][0]
    assert report["policy"] == "refined" and report["refine_ms"] == 13500 and report["owed_at_finish"] == 2
    # the cap, counted from the page finished
    me.holds.append({"id": 2, "segment": "a", "page": 4, "spread": True, "at": 30.0, "why": None, "waited_ms": None,
                     "policy": "refined"})
    states.append({**states[0]})
    standin_e2e.Director.waits(me, 31.0)
    standin_e2e.Director.waits(me, 60.9)
    assert released[-1] == {"hold": 1}
    standin_e2e.Director.waits(me, 61.0)
    assert released[-1] == {"hold": 2} and me.holds[1]["refine_why"] == "cap"
    # the window at rest without the screen finished and no result of it: let go at once
    idle = {"id": 3, "segment": "a", "page": 6, "spread": True, "at": 70.0, "why": None, "waited_ms": None,
            "policy": "refined"}
    assert standin_e2e.Director.refine_wait(me, idle, "idle", 71.0) == "idle" and idle["refine_why"] == "no page"
    # --see-swaps: held on while the watch copies the screen about a swap, then let go
    me.see = SimpleNamespace(_series={"swap": 0})
    swapped = {"id": 4, "segment": "a", "page": 4, "spread": True, "at": 80.0, "why": None, "waited_ms": None,
               "policy": "refined"}
    states.append({**states[0], "owed": 0, "filled": 2, "running": False})
    assert standin_e2e.Director.refine_wait(me, swapped, "finished", 81.0) is None
    me.see._series = None
    assert standin_e2e.Director.refine_wait(me, swapped, "finished", 82.5) == "finished"
    assert swapped["refine_ms"] == 1500


def test_the_inpainting_s_state_of_the_page_on_show_counts_a_fill_by_its_mark_or_by_its_record():
    import threading

    from taslation.render.artwork import DROPPED, FILLED, LATER

    marks = [LATER, LATER, FILLED, ("key", None, None), DROPPED, None]
    job = SimpleNamespace(done=threading.Event(), go=threading.Event())
    job.go.set()
    result = SimpleNamespace(regions=[SimpleNamespace(inpainted=m) for m in marks])
    app = SimpleNamespace(last_result=result, _refine_done_for=None,
                          pipeline=SimpleNamespace(refines=lambda: True,
                                                   art_eraser=SimpleNamespace(_later_jobs={1: job})))
    assert standin_e2e.refine_state(app) == {"owed": 2, "filled": 2, "running": True, "refines": True, "done": False}
    job.done.set()
    app._refine_done_for = result
    assert standin_e2e.refine_state(app)["running"] is False and standin_e2e.refine_state(app)["done"] is True


def test_the_screen_a_result_was_read_from_is_its_frame_s_code_kept_for_that_result():
    looks = []

    def shown(image):
        looks.append(image)
        return {"f4": sv.Shown(page=4, spread=True, known=True), "x": sv.Shown()}[image]

    me = SimpleNamespace(app=SimpleNamespace(last_result=None), notes=SimpleNamespace(shown=shown), _result_screen=None)
    assert standin_e2e.Director.result_screen(me) is None
    me.app.last_result = SimpleNamespace(original="f4")
    assert standin_e2e.Director.result_screen(me) == (4, True)
    assert standin_e2e.Director.result_screen(me) == (4, True) and looks == ["f4"]  # (read once for its result)
    me.app.last_result = SimpleNamespace(original="x")
    assert standin_e2e.Director.result_screen(me) is None and looks == ["f4", "x"]


def _draw(t, serial, key, boxes, final=True):
    return {"t": t, "serial": serial, "key": key, "final": final, "boxes": tuple(boxes)}


def test_lettering_taken_off_a_screen_on_show_and_put_back_is_found_in_the_window_s_own_pictures_with_its_cause():
    import standin_seethrough as ss

    a, b, c = (10, 10, 60, 40), (100, 10, 160, 50), (10, 100, 80, 160)
    screens = {1: (4, True), 2: (4, True), 3: (6, True)}
    changes = [{"t": 0.0, "to": (4, True)}, {"t": 9000.0, "to": (6, True)}]
    draws = [_draw(100, 1, 1, [a, b, c]),
             _draw(2000, 2, 1, [a, (99, 9, 158, 52), c]),  # a swap: b's patch a little other, lettered throughout
             _draw(3000, 3, 1, [a, c], final=False),  # drafts over the finished page: b off ...
             _draw(3400, 4, 1, [a, b, c]),  # ... and back 400 ms later
             {"t": 5000, "serial": None, "key": None, "final": False, "boxes": (), "why": "no match"},  # a hide
             _draw(5250, 5, 2, [a, b, c]),  # another frame of the same screen: all back
             {"t": 9100, "serial": None, "key": None, "final": False, "boxes": (), "why": "no match"},  # the turn
             _draw(9600, 6, 3, [c])]
    swaps = [{"t": 1900.0, "key": 1, "swapped": True}]
    gaps = ss.lettering_gaps(draws, screens.get, changes, swaps, end_t=12000.0)
    assert [(g["box"], g["cause"], g["ms"]) for g in gaps] == [
        ((99, 9, 158, 52), "drafts over the page finished (read again)", 400),  # (not the swap's: another set)
        (a, "hide (no match)", 250), (b, "hide (no match)", 250), (c, "hide (no match)", 250)]
    # the lettering switched off by the tool, the patch under the pointer: told apart
    off = ss.lettering_gaps(draws[:2] + [_draw(2500, 7, 1, []), _draw(2900, 8, 1, [a, b, c])], screens.get, changes,
                            switched_off=[(2490.0, 2890.0)])
    assert {g["cause"] for g in off} == {"lettering switched off"} and len(off) == 3
    hover = ss.lettering_gaps(draws[:2] + [_draw(2500, 7, 1, [a, c]), _draw(2900, 8, 1, [a, b, c])], screens.get,
                              changes, hovers=[2450.0])
    assert [(g["box"], g["cause"]) for g in hover] == [((99, 9, 158, 52), "patch under the pointer")]
    # a swap whose new set lacks the region a while: the swap's
    swap = ss.lettering_gaps([_draw(100, 1, 1, [a, b]), _draw(2000, 2, 1, [a]), _draw(2100, 3, 1, [a, b])],
                             screens.get, changes, swaps)
    assert [(g["cause"], g["ms"]) for g in swap] == [("swap of the inpainting", 100)]
    # taken off and not back while the screen was on show: told so, up to the turn
    gone = ss.lettering_gaps([_draw(100, 1, 1, [a, b]), _draw(1000, 2, 1, [a], final=False)], screens.get, changes)
    assert len(gone) == 1 and gone[0]["not_back"] and gone[0]["ms"] == 8000
    summary = ss.gaps_summary(gaps + gone, t0=0.0)
    assert summary["gaps"] == 5 and summary["by_cause"]["hide (no match)"] == {"n": 3, "not_back": 0,
                                                                              "median_ms": 250, "max_ms": 250}
    assert summary["by_cause"]["drafts over the page finished (read again)"] == {"n": 2, "not_back": 1,
                                                                                 "median_ms": 400, "max_ms": 400}
    drafts = ss.lettering_gaps([_draw(100, 1, 1, [a, b], final=False), _draw(900, 2, 1, [a], final=False),
                                _draw(1300, 3, 1, [a, b])], screens.get, changes)
    assert [(g["cause"], g["ms"]) for g in drafts] == [("drafts: a region taken off while filling in", 400)]


def test_a_page_left_and_come_back_to_is_no_gap_nor_is_a_turn():
    import standin_seethrough as ss

    a = (10, 10, 60, 40)
    screens = {1: (4, True), 3: (6, True)}
    changes = [{"t": 0.0, "to": (4, True)}, {"t": 1000.0, "to": (6, True)}, {"t": 3000.0, "to": (4, True)}]
    draws = [_draw(100, 1, 1, [a]), {"t": 1050, "serial": None, "key": None, "final": False, "boxes": (), "why": "x"},
             _draw(1500, 3, 3, [(0, 0, 5, 5)]), _draw(3200, 1, 1, [a])]
    assert ss.lettering_gaps(draws, screens.get, changes) == []
    # the window closed at the run's end: nothing it takes off is a gap, one taken off before is not back up to it
    closing = [_draw(100, 1, 1, [a, (0, 0, 5, 5)]), _draw(200, 2, 1, [a]),
               {"t": 900, "serial": None, "key": None, "final": False, "boxes": (), "why": "closed"}]
    gaps = ss.lettering_gaps(closing, screens.get, changes, end_t=5000.0)
    assert [(g["box"], g["not_back"], g["ms"]) for g in gaps] == [((0, 0, 5, 5), True, 700)]


def test_a_swap_s_lettering_is_its_letters_core_before_and_after_on_another_ground():
    import numpy as np

    import standin_seethrough as ss

    def patch(box, ground):
        h, w = box[3] - box[1], box[2] - box[0]
        bgra = np.zeros((h, w, 4), np.uint8)
        bgra[...] = (*ground, 255)
        bgra[5:8, 4:20] = (0, 0, 0, 255)  # (a letter's core: black on any ground)
        return SimpleNamespace(box=box, bgra=bgra)

    box = (20, 30, 60, 50)
    old = ss.layer_of([patch(box, (255, 255, 255))], (10, 20, 70, 60))
    new = ss.layer_of([patch(box, (90, 120, 150))], (10, 20, 70, 60))
    facts = ss.swap_lettering(old, new)
    assert facts["ink_same"] == 1.0 and facts["ink_box_before"] == facts["ink_box_after"] == [14, 15, 30, 18]
    assert facts["changed_px"] == 40 * 20 - 3 * 16 and facts["changed_box"] == [10, 10, 50, 30]
    copy = np.zeros((40, 60, 3), np.uint8)
    copy[...] = 200
    assert ss.shown_share(copy, old) == 0.0
    copy[10:30, 10:50] = old[10:30, 10:50, 2::-1]
    assert ss.shown_share(copy, old) == 1.0 and ss.shown_share(copy, new) == 48 / 800
    moved = ss.swap_lettering(old, ss.layer_of([patch((22, 30, 62, 50), (90, 120, 150))], (10, 20, 70, 60)))
    assert moved["ink_same"] < 0.9 and moved["ink_box_after"] == [16, 15, 32, 18]  # (letters moved: told)


def test_what_letters_a_step_s_page_otherwise_is_told_by_names_and_numbers_never_a_text():
    import numpy as np

    import standin_seethrough as ss

    names = ("bbox", "status", "translated_text", "font_size", "mask")
    a = SimpleNamespace(bbox=(1, 2, 3, 4), status="translated", translated_text="Hello", font_size=20,
                        mask=np.ones((2, 2), bool))
    b = SimpleNamespace(**{**vars(a), "font_size": 18, "translated_text": "Hello!", "mask": np.zeros((2, 2), bool)})
    out = ss.lettering_differs([a, a], [a, b], names)
    assert out == {"regions": [2, 2], "names": {"font_size": [[1, 20, 18]],
                                                 "translated_text": [[1, "str[5]", "str[6]"]],
                                                 "mask": [[1, "ndarray", "ndarray"]]}}
    c = SimpleNamespace(**{**vars(a), "status": "kept", "bbox": (1, 2, 3, 5)})
    assert ss.lettering_differs([a], [c, a], names) == {
        "regions": [1, 2], "names": {"bbox": [[0, [1, 2, 3, 4], [1, 2, 3, 5]]], "status": [[0, "translated", "kept"]]}}


def test_a_swap_s_copies_are_judged_by_the_patches_they_show_and_the_pointer_s_copies_told_apart(tmp_path):
    import threading

    import numpy as np

    import standin_seethrough as ss

    def patch(box, ground):
        bgra = np.zeros((box[3] - box[1], box[2] - box[0], 4), np.uint8)
        bgra[...] = (*ground, 255)
        bgra[5:8, 4:20] = (0, 0, 0, 255)
        return SimpleNamespace(box=box, bgra=bgra)

    box, far, place = (20, 30, 60, 50), (200, 30, 240, 50), (10, 20, 70, 60)
    keep = patch(far, (255, 255, 255))
    old_set = SimpleNamespace(key=7, serial=1, patches=[patch(box, (255, 255, 255)), keep])
    new_set = SimpleNamespace(key=7, serial=2, patches=[patch(box, (90, 120, 150)), keep])
    over = SimpleNamespace(_lock=threading.Lock(), _store=SimpleNamespace(sets=[old_set, new_set]))

    def copy_of(layer):  # (the screen there: grey paper, the layer over it)
        out = np.full((40, 60, 3), 128, np.uint8)
        opaque = layer[..., 3] > 0
        out[opaque] = layer[..., 2::-1][opaque]
        return out

    old, new = ss.layer_of(old_set.patches[:1], place), ss.layer_of(new_set.patches[:1], place)
    japanese = np.full((40, 60, 3), 30, np.uint8)  # (the viewer's own picture there)
    series = {"t": 1000.0, "key": 7, "regions": [box], "place": place, "old_set": old_set, "old": old_set.patches[:1],
              "own": japanese, "swap": 0,
              "frames": [(1000.0, copy_of(old), False), (1050.0, japanese.copy(), True), (1100.0, copy_of(new), False)]}
    me = SimpleNamespace(over=lambda: over, draws=[{"t": 1080.0, "serial": 2}], swaps=[{"t": 1000.0}],
                         swap_shots=tmp_path)
    ss.SeeWatch._series_end(me, series)
    facts = me.swaps[0]["series"]
    assert facts["copies"] == 3 and facts["copies_lettered"] == 2 and facts["copies_hovered"] == 1
    assert facts["unlettered_not_hovered"] == 0 and facts["first_new_ms"] == 100 and facts["new_set_drawn_ms"] == 80
    assert facts["most_japanese"] == 1.0 and facts["away_same"] and facts["lettering"]["ink_same"] == 1.0
    assert [r["hover"] for r in facts["rows"]] == [False, True, False]
    assert sorted(facts["pictures"]) == ["after", "before", "during", "least", "viewer"] and facts["least_ms"] == 50
    assert all(Path(p).is_file() for p in facts["pictures"].values())
    series["frames"][1] = (1050.0, japanese.copy(), False)  # (the Japanese with no pointer on it: told)
    me.swaps = [{"t": 1000.0}]
    ss.SeeWatch._series_end(me, {**series})
    assert me.swaps[0]["series"]["unlettered_not_hovered"] == 1
    # the copies told up to the stand-in's next turn: those after it are of another page
    told = ss.series_on_screen(me.swaps[0]["series"], [{"t": 900.0}, {"t": 1070.0}])
    assert told["turned_ms"] == 70 and told["on_screen"] == {"copies": 2, "lettered": 1, "most_japanese": 1.0}
    assert ss.series_on_screen(facts, [{"t": 5000.0}])["turned_ms"] is None  # (after the copies: none)


def test_the_japanese_a_swap_could_show_is_where_both_lettering_layers_change_the_viewer_s_picture():
    import numpy as np

    import standin_seethrough as ss

    own = np.full((10, 10, 3), 255, np.uint8)
    own[2:4, 2:8] = 0  # (a Japanese stroke)
    old = np.zeros((10, 10, 4), np.uint8)
    old[1:9, 1:9] = (255, 255, 255, 255)  # (the first fill's paper over the stroke)
    new = old.copy()
    new[1:3, 1:9] = (40, 40, 40, 255)  # (the drawing back on its top rows, over the stroke's first row)
    hidden = ss.hidden_by_both(own, old, new, least=1)
    assert hidden is not None and int(hidden.sum()) == 12 and hidden[2:4, 2:8].all()
    assert ss.hidden_by_both(own, old, new) is None and ss.hidden_by_both(None, old, new) is None  # (too few, none)


def test_the_control_file_is_the_go_alone_without_wait_done(tmp_path):
    me = SimpleNamespace(wait_done=None, control={"go": 0, "hold": 0, "sharp": 0}, standin_dir=tmp_path)
    standin_e2e.Director.release(me, go=3)
    control = tmp_path / sv.CONTROL
    assert control.read_text(encoding="utf-8") == 'standinControl({"go": 3});\n'
    assert sv.write_control(tmp_path, 3).read_text(encoding="utf-8") == 'standinControl({"go": 3});\n'
    me.wait_done = 60.0
    standin_e2e.Director.release(me, hold=2)
    assert control.read_text(encoding="utf-8") == 'standinControl({"go": 3, "hold": 2, "sharp": 0});\n'
    standin_e2e.Director.release(me, sharp=1)
    assert control.read_text(encoding="utf-8") == 'standinControl({"go": 3, "hold": 2, "sharp": 1});\n'
    me.wait_done = None
    standin_e2e.Director.release(me, go=4)
    assert control.read_text(encoding="utf-8") == 'standinControl({"go": 4});\n'
    with pytest.raises(TypeError):
        standin_e2e.Director.release(me, turns=2)  # (no turn is released by a key of TASlation's: it sends none)


def test_with_the_chooser_tab0_begins_once_the_tab_picked_has_been_in_front_as_long_as_the_line_waits(monkeypatch):
    from taslation.ui.constants import PICK_NOTHING_S

    clock = [1_000_000.0]
    monkeypatch.setattr(standin_e2e, "now_ms", lambda: clock[0])
    me = SimpleNamespace(args=SimpleNamespace(chooser=False), chooser_rows=[])
    assert standin_e2e.Director.pick_waited(me)  # (no chooser: at once)
    me.args.chooser = True
    assert not standin_e2e.Director.pick_waited(me)  # (not answered yet)
    me.chooser_rows.append({"t": clock[0], "answered_t": None})
    assert not standin_e2e.Director.pick_waited(me)
    me.chooser_rows[0]["answered_t"] = clock[0]
    clock[0] += PICK_NOTHING_S * 1000 - 1
    assert not standin_e2e.Director.pick_waited(me)
    clock[0] += 1
    assert standin_e2e.Director.pick_waited(me)


def test_wait_done_lets_a_hold_go_when_its_page_is_finished_and_a_soft_frame_when_the_window_asked():
    import threading

    released = []
    notes = SimpleNamespace(lock=threading.Lock(), displays=[], requests=[], jobs=[])
    me = SimpleNamespace(wait_done=60.0, holds=[], keeps=[], notes=notes, idle_since=None, screen_now=(4, True),
                         screen_state="sharp", screen_since=0.0, release=lambda **k: released.append(k))
    me.holds.append({"id": 1, "segment": "a", "page": 4, "spread": True, "at": 10.0, "why": None, "waited_ms": None})
    standin_e2e.Director.waits(me, 12.0)
    assert released == [] and me.holds[0]["why"] is None
    notes.displays.append({"t": 0, "page": 4, "spread": True, "state": "sharp", "kind": "translated", "lettered": 3})
    standin_e2e.Director.waits(me, 13.0)
    assert released == [{"hold": 1}] and me.holds[0]["why"] == "finished" and me.holds[0]["waited_ms"] == 3000
    # the window at rest with the page untranslated: let go too, and said so
    me.screen_now, me.idle_since = (6, True), 15.0
    me.holds.append({"id": 2, "segment": "a", "page": 6, "spread": True, "at": 14.0, "why": None, "waited_ms": None})
    standin_e2e.Director.waits(me, 16.0)
    assert released[-1] == {"hold": 1}
    standin_e2e.Director.waits(me, 17.0)
    assert released[-1] == {"hold": 2} and me.holds[1]["why"] == "idle"
    # a soft frame kept: let go at the window's first request on a soft frame of that screen
    me.keeps.append({"n": 1, "segment": "x", "page": 90, "spread": True, "at": 20.0, "requests_from": 0,
                     "asked_ms": None, "why": None, "waited_ms": None})
    notes.jobs += [{"id": 1, "page": 88, "spread": True}, {"id": 2, "page": 90, "spread": True}]
    notes.requests += [{"job": 1, "frame": "soft"}, {"job": 2, "frame": "sharp"}, {"job": None, "frame": None}]
    standin_e2e.Director.waits(me, 21.0)
    assert released[-1] == {"hold": 2}
    notes.requests.append({"job": 2, "frame": "soft"})
    standin_e2e.Director.waits(me, 22.5)
    assert released[-1] == {"sharp": 1} and me.keeps[0]["asked_ms"] == 2500
    standin_e2e.Director.waits(me, 23.0)
    assert len(released) == 3  # (once)


def test_a_stale_overlay_says_how_long_of_it_came_after_the_window_captured_the_new_screen():
    line = [(1000.0, (2, True), "sharp"), (5000.0, (4, True), "soft"), (5200.0, (4, True), "sharp")]
    shown = {"state": "sharp", "from": "sharp", "quick": False}
    displays = [{"t": 1500.0, "page": 2, "spread": True, "kind": "translated", "lettered": 3, **shown},
                {"t": 7000.0, "page": 4, "spread": True, "kind": "live", "lettered": 0, **shown}]
    captures = [{"t": 1100.0, "page": 2, "spread": True, "state": "sharp"},
                {"t": 6600.0, "page": 4, "spread": True, "state": "sharp"}]
    spells = standin_e2e.incidents(SimpleNamespace(displays=displays, captures=captures), line, 9000.0)
    stale = spells["stale_overlays"]
    assert len(stale) == 1 and stale[0]["ms"] == 2000 and stale[0]["seen_ms"] == 400
    spells = standin_e2e.incidents(SimpleNamespace(displays=displays, captures=captures[:1]), line, 9000.0)
    assert spells["stale_overlays"][0]["seen_ms"] is None  # (never captured within it)


def _on_show(t, page, kind, lettered=0, state="sharp"):
    return {"t": t, "page": page, "spread": True, "state": state, "kind": kind, "lettered": lettered, "from": state,
            "quick": False}


def test_a_rest_ends_where_the_driver_changed_the_window_for_the_next_scenario():
    # e's last page came back from the cache at once; then, as the stand-in waited for f2, the driver made the
    # stand-in narrow, whose live frame of the same page came before f2's first turn
    turns = [{"segment": "e", "screen": (0, True), "why": "previous", "soft_t": 1000.0, "sharp_t": 1100.0,
              "next_t": 8000.0},
             {"segment": "f2", "screen": (2, True), "why": "next", "soft_t": 8000.0, "sharp_t": 8300.0,
              "next_t": 12000.0}]
    displays = [_on_show(1300.0, 0, "translated", 6), _on_show(6000.0, 0, "live"), _on_show(8500.0, 2, "reading")]
    notes = SimpleNamespace(jobs=[], displays=displays, captures=[], requests=[], status_lines=[],
                            acts=[{"t": 5000.0, "segment": "f2", "act": "narrow window"}])
    rows = standin_e2e.turn_rows(turns, notes, 12000.0)
    assert (rows[0]["at_rest"], rows[0]["rest_ms"], rows[0]["rest_ended_by"]) == ("translated", 3900,
                                                                                   "f2 narrow window")
    assert (rows[1]["at_rest"], rows[1]["rest_ms"], rows[1]["rest_ended_by"]) == ("being read", 3700, None)
    assert rows[0]["finished_ms"] == 200  # (its times are the page's own, as before)
    notes.acts = []  # without the driver's changes: the next turn ends the rest, as it always did
    rows = standin_e2e.turn_rows(turns, notes, 12000.0)
    assert (rows[0]["at_rest"], rows[0]["rest_ms"], rows[0]["rest_ended_by"]) == ("untranslated", 6900, None)
    # a change before the turn's sharp frame (the start's first scenario changing the window at once) cuts nothing
    notes.acts = [{"t": 1050.0, "segment": "f2", "act": "narrow window"}]
    assert standin_e2e.turn_rows(turns, notes, 12000.0)[0]["rest_ms"] == 6900


def test_a_turn_is_timed_from_the_turn_and_from_the_sharp_draw_and_the_way_to_its_job_is_parted():
    turns = [{"segment": "a", "screen": (4, True), "why": "next", "soft_t": 1000.0, "sharp_t": 1250.0,
              "next_t": 9000.0}]
    job = {"id": 1, "t": 1300.0, "work_t": 1320.0, "page": 4, "spread": True, "state": "sharp", "started": True,
           "result_t": 6000.0, "done_t": 6100.0, "discarded": False, "requests": 1}
    captures = [{"t": 1040.0, "page": 4, "spread": True, "state": "soft"},
                {"t": 1290.0, "page": 4, "spread": True, "state": "sharp"}]
    displays = [_on_show(1050.0, 4, "live", state="soft"), _on_show(3650.0, 4, "filling", 3),
                _on_show(6050.0, 4, "final", 9)]
    notes = SimpleNamespace(jobs=[job], displays=displays, captures=captures, requests=[{"t": 1900.0, "job": 1}],
                            status_lines=[], acts=[])
    (row,) = standin_e2e.turn_rows(turns, notes, 9000.0)
    assert (row["soft_to_sharp_ms"], row["captured_from_turn_ms"], row["captured_sharp_ms"]) == (250, 40, 40)
    assert (row["job_after_sharp_capture_ms"], row["job_queued_ms"], row["job_from_turn_ms"]) == (10, 20, 300)
    assert (row["first_request_from_turn_ms"], row["first_request_ms"]) == (900, 650)
    assert (row["lettered_from_turn_ms"], row["first_lettered_ms"]) == (2650, 2400)
    assert (row["finished_from_turn_ms"], row["finished_ms"]) == (5050, 4800)


def test_the_timing_figures_take_the_rested_turns_to_pages_not_cached_by_screen_and_say_the_viewer_s_mode():
    def row(segment, spread, cached=False, rest=5000, **times):
        return {**dict.fromkeys(standin_e2e.TIMING_KEYS), "segment": segment, "spread": spread, "cached": cached,
                "rest_ms": rest, **times}

    rows = [row("a", True, lettered_from_turn_ms=2400, first_lettered_ms=2400, finished_ms=7000),
            row("a", True, lettered_from_turn_ms=2600, first_lettered_ms=2600, finished_ms=8000),
            row("a", True, cached=True, first_lettered_ms=90),  # (a page the cache held: left out, counted)
            row("c", True, first_lettered_ms=9000),  # (the model still loading)
            row("a", True, rest=900, first_lettered_ms=40),  # (flipped past: no rest)
            row("f2", False, lettered_from_turn_ms=1500, first_lettered_ms=1500, finished_ms=4000)]
    said = [{"ev": "ready", "soft_first": "0"}, {"ev": "draw", "state": "sharp"}, {"ev": "draw", "state": "sharp"}]
    t = standin_e2e.timing_summary(rows, False, [], said, lambda v: v)
    assert (t["soft_first"], t["standin_said_soft_first"], t["standin_draws"]) == ("off", "0", {"sharp": 2})
    assert t["window_learnt_soft_first"] == 0 and t["learnt"] == [] and t["cached_turns_left_out"] == 1
    two, one = t["two_pages"], t["one_page"]
    assert two["turns"] == 2 and two["first_lettered_ms"] == {"n": 2, "median": 2500, "p90": 2600, "max": 2600}
    assert two["finished_ms"]["median"] == 7500 and two["soft_to_sharp_ms"] == {"n": 0}
    assert one["turns"] == 1 and one["lettered_from_turn_ms"]["median"] == 1500
    assert set(t["by_segment"]) == {"a", "f2"}
    learnt = [{"t": 5.0, "soft": {"page": 4, "spread": True, "state": "soft"},
               "sharp": {"page": 4, "spread": True, "state": "sharp"}}]
    assert standin_e2e.timing_summary(rows, True, learnt, [], lambda v: v)["window_learnt_soft_first"] == 1


def test_without_soft_first_the_stand_in_draws_every_turn_sharp_at_once_and_x_is_left_out(tmp_path):
    steps = sv.parse_script("g1,n,e")
    plain = sv.page_url("t1234", steps, tmp_path)
    assert "soft_first=" not in plain  # (on: the URL as it always was)
    sharp = sv.page_url("t1234", steps, tmp_path, soft_first=False)
    assert sharp.split("#")[0] == plain.split("#")[0] + "&soft_first=0" and sharp.endswith("#s=g1,n,e")
    html = sv.HTML.read_text(encoding="utf-8")
    assert 'softFirst: query.get("soft_first") !== "0"' in html
    assert "drawScreen(cfg.softFirst, why)" in html and "if (!done || !cfg.softFirst) return;" in html
    everything = standin_e2e.wanted("all")
    assert standin_e2e.soft_first_scenarios(everything, "all", True) == (everything, None)
    names, why = standin_e2e.soft_first_scenarios(standin_e2e.wanted("all"), "all", False)
    assert names == [n for n in everything if n != "x"] and "soft frames" in why
    assert standin_e2e.soft_first_scenarios(standin_e2e.wanted("a,f2"), "a,f2", False) == (["a", "f2"], None)
    with pytest.raises(SystemExit):
        standin_e2e.soft_first_scenarios(standin_e2e.wanted("a,x"), "a,x", False)
    args = standin_e2e.parse(["--scenario", "a,f2", "--soft-first", "off"])
    assert args.soft_first == "off" and standin_e2e.parse([]).soft_first == "on"


def test_a_lead_says_each_turn_of_the_script_first_and_the_driver_hands_the_window_its_key(tmp_path):
    from types import SimpleNamespace
    from urllib.parse import parse_qs, urlparse

    from taslation.capture.turnkeys import TurnKeys

    steps = sv.parse_script("g1,n,p,e")
    plain = sv.page_url("t1234", steps, tmp_path)
    assert "lead=" not in plain  # (none asked: the URL as it always was)
    assert parse_qs(urlparse(sv.page_url("t1234", steps, tmp_path, lead=60)).query)["lead"] == ["60"]
    with pytest.raises(ValueError):
        sv.page_url("t1234", steps, tmp_path, lead=-1)
    html = sv.HTML.read_text(encoding="utf-8")
    assert 'lead: Math.max(0, num("lead", 0))' in html and 'say("lead", "dir=" + dir + " ms=" + cfg.lead);' in html
    assert 'else if (s.op === "n") { await lead("next");' in html
    assert 'else if (s.op === "p") { await lead("previous");' in html
    args = standin_e2e.parse([])
    assert args.follow_turns == "keys" and standin_e2e.parse(["--follow-turns", "frames"]).follow_turns == "frames"
    # the stand-in's lead handed to the window as the key its hooks would see; nothing with frames, or no following
    keys = TurnKeys()
    app = SimpleNamespace(_turn_state=SimpleNamespace(on=True, keys=keys), _turns_counters=lambda: {"looks": 2.0})
    watch = standin_e2e.FollowWatch(True)
    watch.told(app, {"ev": "draw"})
    watch.told(app, {"ev": "lead", "dir": "next", "ms": "60"})
    watch.told(app, {"ev": "lead", "dir": "previous", "ms": "60"})
    assert [(t.by, t.key) for t in keys.take()] == [("key", "left"), ("key", "right")]
    watch.told(SimpleNamespace(), {"ev": "lead", "dir": "next"})
    assert dict(watch.said) == {"lead": 2, "handed": 2, "lead_unheard": 1}
    off = standin_e2e.FollowWatch(False)
    off.told(app, {"ev": "lead", "dir": "next"})
    assert dict(off.said) == {"lead_unheard": 1} and not keys.take()
    # per turn (its first 2 s) and per minute standing still (the rest, where 3 s or more)
    watch.captures = [500.0, 1500.0, 4000.0, 9000.0, 70000.0]
    watch.counts = [1100.0 + k for k in range(10)]
    out = watch.report(app, [{"t_s": 0.0}, {"t_s": 1.0}], 0.0, 63000.0)
    assert out["by"] == "keys" and out["per_turn"] == {"turns": 2, "captures": [1, 1], "frame_counts": [0, 10]}
    assert out["still"] == {"minutes": 1.0, "spans": 1, "captures_per_minute": 2.0, "frame_counts_per_minute": 0.0}
    assert out["following"] == {"looks": 2.0} and "following" not in off.report(app, [], 0.0, 1000.0)


def test_the_stand_in_opens_where_the_book_was_left_with_at(tmp_path):
    """``at=N``: the page opens on the screen holding page N of its list (its first screen there, a spread's or a
    single page's), so that the pages before it are there to turn back to; none asked, the URL as it always was."""
    from urllib.parse import parse_qs, urlparse

    steps = sv.parse_script("h1,p,h2")
    assert "at=" not in sv.page_url("t1234", steps, tmp_path)
    assert parse_qs(urlparse(sv.page_url("t1234", steps, tmp_path, at=1)).query)["at"] == ["1"]
    with pytest.raises(ValueError, match="at is"):
        sv.page_url("t1234", steps, tmp_path, at=-1)
    html = sv.HTML.read_text(encoding="utf-8")
    assert 'at: Math.max(0, Math.round(num("at", 0))),' in html
    begin = html[html.index("function begin("):]
    begin = begin[:begin.index('drawScreen(false, "start").then(() => {\n    say("ready"')]
    assert "index = first(Math.min(cfg.at, entries.length - 1));" in begin and "keepNear(index);" in begin


def test_the_window_is_at_rest_only_once_the_following_of_the_turns_has_nothing_still_to_come():
    """(`Director.idle`, `Director.rested_since_resize`: a window resized for the next scenario, its new frame not
    seen yet by the following of the turns, was called at rest, and the next scenario's turn cut its page short - e's
    last page before f2 here, x's on GitHub's runners)"""
    pending = [True]
    app = SimpleNamespace(ready=True, busy=False, _queued=None, _following=SimpleNamespace(op=None), _early=None,
                          _turns_pending=lambda: pending[0])
    director = SimpleNamespace(app=app)
    assert not standin_e2e.Director.idle(director)
    pending[0] = False
    assert standin_e2e.Director.idle(director)
    del app._turns_pending  # (a window without it: as before)
    assert standin_e2e.Director.idle(director)
    # the narrow window's scenario: released once the window has been at rest IDLE_S since the new size was said
    director = SimpleNamespace(events=[{"ev": "draw"}], resize_from=1, idle_since=100.0, resized_at=float("-inf"))
    director.resized = lambda: standin_e2e.Director.resized(director)
    rested = lambda now: standin_e2e.Director.rested_since_resize(director, now)  # noqa: E731
    assert not rested(105.0)  # (no size said yet)
    director.events.append({"ev": "size"})
    assert not rested(105.0) and not rested(105.0 + standin_e2e.IDLE_S - 0.1)  # (at rest since before the change)
    assert rested(105.0 + standin_e2e.IDLE_S)
    director.idle_since = 106.0  # (busy with the page at its new size, at rest again since)
    assert not rested(107.5) and rested(106.0 + standin_e2e.IDLE_S)
    assert director.resized_at == float("-inf")  # (the moment of the picture at the new size is `pull`'s own)


def test_the_tab_steps_are_the_stand_in_s_own_and_the_book_s_own_window_waits_held(tmp_path):
    from urllib.parse import parse_qs, urlparse

    steps = sv.parse_script("n,x1-400,y400,c,z0,e")
    assert steps[1] == sv.Step("x", 1, 400) and steps[2] == sv.Step("y", 400) and steps[4] == sv.Step("z", 0)
    plain = sv.page_url("t1234", steps, tmp_path)
    assert "tab=" not in plain and "held=" not in plain  # (none asked: the URL as it always was)
    assert parse_qs(urlparse(sv.page_url("t1234", steps, tmp_path, start_tab=1)).query)["tab"] == ["1"]
    assert parse_qs(urlparse(sv.page_url("t1234", steps, tmp_path, held=True)).query)["held"] == ["1"]
    for bad in ({"start_tab": len(sv.OTHER_TITLES)}, {"start_tab": 0, "held": True}, {"held": True, "profile": "dark"},
                {"start_tab": 0, "profile": "dark"}):
        with pytest.raises(ValueError):
            sv.page_url("t1234", steps, tmp_path, **bad)
    control = sv.write_control(tmp_path, 3, tab=1, out=(4, 7))
    assert control.read_text(encoding="utf-8") == 'standinControl({"go": 3, "tab": 1, "out": 1, "at": 4, "to": 7});\n'
    html = sv.HTML.read_text(encoding="utf-8")
    # the book's own window: never the book's title, nor one the token is in, before it is told to go on
    assert 'document.title = cfg.held && !P ? "held" + cfg.token.slice(1) : BOOK_TITLE;' in html
    held = sv.held_title("t1234")
    assert "t1234" not in held and sv.find_window({7}, "t1234", windows=[(70, 7)], title=lambda _h: held) is None
    assert sv.find_window({7}, held, windows=[(70, 7)], title=lambda _h: held + " - Browser") == 70
    # the scenarios: by their names only, tab0 first and tab6 last
    assert not set(standin_e2e.wanted("all")) & set(standin_e2e.TAB_SCENARIOS)
    assert standin_e2e.wanted("tab") == list(standin_e2e.TAB_STEPS_ASKED)
    assert standin_e2e.tab_order(["tab6", "tab2", "tab0", "tab1"]) == ["tab0", "tab2", "tab1", "tab6"]


def test_the_book_s_own_window_draws_while_covered_and_its_raise_takes_no_foreground_it_had(monkeypatch, tmp_path):
    """The book's own window of a ``z`` (`open_held`), opened behind the first one and covered by it wholly: its
    browser draws all the same (the occlusion tracking off, whatever the first one's) - hidden from its start, it was
    taken for a window out of sight even once raised, on the runners. Its raise (`show_held`) says the foreground was
    taken only when it went to a window of the browsers' by it, not when the first one had it already. Nothing real is
    started or touched: the browser, the windows and the foreground are stand-ins of their own."""
    import threading

    commands, state = [], {"now": (7, 5), "after": (7, 5)}

    class Proc:
        pid = 41
        stderr = iter(())

        def poll(self):
            return None

    def popen(cmd, **_kw):
        commands.append(cmd)
        return Proc()

    def set_window_pos(*_a):
        state["now"] = state["after"]
        return 1

    monkeypatch.setattr(sv.subprocess, "Popen", popen)
    monkeypatch.setattr(sv, "process_tree", lambda pid: {pid})
    monkeypatch.setattr(sv, "find_window", lambda pids, _title: 99 if 41 in pids else None)
    monkeypatch.setattr(sv, "lock_foreground", lambda _lock: True)
    monkeypatch.setattr(sv, "foreground", lambda: state["now"])
    monkeypatch.setattr(sv, "_user32", SimpleNamespace(SetWindowPos=set_window_pos, GetAncestor=lambda h, _f: h,
                                                       IsIconic=lambda _h: 0, ShowWindow=lambda *_a: 1))
    monkeypatch.setattr(sv.time, "sleep", lambda _s: None)
    browser = object.__new__(sv.StandinBrowser)
    browser.profile, browser.token, browser.scale, browser.draws_covered = tmp_path / "profile", "t1234", 1.0, False
    browser.hwnd, browser.more, browser.more_browsers, browser.more_trees = 7, [], [], []
    browser.tree, browser.started_from, browser.events, browser.lock = {5}, (3, 2), [], threading.Lock()
    browser._locked, browser.start_facts = False, {}
    assert browser.open_held(Path("C:/b/chrome.exe"), "file:///p.html?held=1", (40, 40, 960, 760)) == 99
    held = commands[-1]
    assert "--disable-backgrounding-occluded-windows" in held and held[-1] == "--app=file:///p.html?held=1"
    assert [a for a in held if a.startswith("--disable-features=")][0].endswith(",CalculateNativeWinOcclusion")
    assert browser.more_facts["draws_covered"] is True and browser.draws_covered is False  # (the first one's as it was)
    assert browser.more == [99] and browser.tree == {5, 41}
    facts = browser.show_held(99)  # (the first one in front since the start, and after the raise)
    assert facts["took_the_foreground"] is False and facts["in_front"] == "first"
    state["after"] = (99, 41)
    facts = browser.show_held(99)  # (the book's own window took it)
    assert facts["took_the_foreground"] is True and facts["took_it_at"] == "raised" and facts["in_front"] == "held"
    assert browser.more_facts["window_s"] >= 0


class _Clock:
    """A clock of its own for the waits: `sleep` moves it on, nothing waits."""

    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now

    def sleep(self, s):
        self.now += s


def _waiting_browser(monkeypatch, clock, shape, window_at):
    """A browser of stand-ins started at the clock's time: *shape(t)* its (processes, windows of its own) *t* s after
    its start, its window of the page's title there from *window_at(t)* on. Nothing real is started or looked at."""
    import threading

    monkeypatch.setattr(sv.time, "monotonic", clock.monotonic)
    monkeypatch.setattr(sv.time, "sleep", clock.sleep)
    monkeypatch.setattr(sv.sys, "platform", "win32")
    browser = object.__new__(sv.StandinBrowser)
    browser.token, browser.lock, browser.events, browser.hwnd = "t1234", threading.Lock(), [], None
    browser._locked, browser.start_facts, browser._started_at = False, sv.StandinBrowser._fresh_facts(), clock.now
    browser.log = {"lines": 3, "by_severity": {"ERROR": 1, "INFO": 2},
                   "errors": ["ERROR:gpu_init.cc(9) no adapter at C:/x/t1234"]}
    browser.proc = SimpleNamespace(pid=50, poll=lambda: None)
    t = lambda: clock.now - browser._started_at  # noqa: E731
    monkeypatch.setattr(sv, "process_tree", lambda pid: set(range(pid, pid + shape(t())[0])))
    monkeypatch.setattr(sv, "own_windows", lambda pids: [700 + i for i in range(shape(t())[1])])
    monkeypatch.setattr(sv, "find_window", lambda pids, token: 99 if window_at(t()) else None)
    monkeypatch.setattr(sv, "window_class", lambda h: "#32770" if h == 700 else "Chrome_WidgetWin_1")
    monkeypatch.setattr(sv, "window_text", lambda h: "Stand-in reader t1234")
    monkeypatch.setattr(sv, "_user32", SimpleNamespace(IsIconic=lambda h: 0), raising=False)
    monkeypatch.setattr(sv, "lock_foreground", lambda _lock: True)
    browser._front_look = lambda *a, **k: None
    browser._show_quietly = lambda hwnd, facts=None: None
    return browser


def test_the_stand_in_s_window_time_and_its_browser_s_way_there_are_kept(monkeypatch):
    clock = _Clock()
    browser = _waiting_browser(monkeypatch, clock, lambda t: (2 if t < 1 else 6, 0 if t < 1.5 else 1),
                               lambda t: t >= 2.0)
    assert browser.wait_window() == 99 and browser.hwnd == 99
    facts = browser.start_facts
    assert 2.0 <= facts["window_s"] < 2.3 and facts["processes_at_window"] == 6
    assert 1.5 <= facts["own_window_s"] < 1.8 and "waited_on" not in facts and "no_window" not in facts
    assert [row[1:] for row in facts["timeline"]] == [[2, 0], [6, 0], [6, 1]]


def test_a_window_still_on_its_way_after_the_first_stage_is_waited_for_on(monkeypatch):
    """(a browser that gets on slowly: a process or a window more at least every 10 s) Its window at 31 s comes
    within the 45 s of the stages, without a second start."""
    clock = _Clock()
    browser = _waiting_browser(monkeypatch, clock, lambda t: (2 + int(t // 8), 0 if t < 25 else 1),
                               lambda t: t >= 31)
    browser.start_again = lambda why: pytest.fail("started again")
    assert browser.wait_window() == 99
    assert browser.start_facts["waited_on"] is True and 31 <= browser.start_facts["window_s"] < 31.5


def test_a_browser_stuck_at_its_start_is_started_once_more_and_what_was_there_is_kept(monkeypatch):
    """(2 processes from its first second and nothing more: on the runners, 6 jobs of 32 on 2026-11-27) At 20 s,
    nothing moved for over 10 s: what was there is kept, the browser started again and waited for 45 s whatever it
    does; a second start that never brings its window gives up, the facts of both starts kept."""
    clock = _Clock()
    browser = _waiting_browser(monkeypatch, clock, lambda t: (2, 1), lambda t: False)
    browser._start_args = ("C:/b/chrome.exe", "file:///p.html", (0, 0, 800, 600), False)
    starts: list[tuple[str, dict]] = []

    def start_again(why):
        starts.append((why, dict(browser.start_facts)))
        browser.start_facts = sv.StandinBrowser._fresh_facts()
        browser.start_facts["started_again"] = {"why": why}
        browser._started_at = clock.now
        monkeypatch.setattr(sv, "find_window",
                            lambda pids, token: 99 if clock.now - browser._started_at >= 40 else None)

    browser.start_again = start_again
    assert browser.wait_window() == 99
    (why, first), = starts
    assert why == "the stand-in browser's window did not come"
    missed = first["no_window"]
    assert 20 <= missed["waited_s"] < 20.5 and missed["processes"] == 2 and "waited_on" not in first
    assert missed["windows"] == [{"class": "#32770", "title": "Stand-in reader <token>", "iconic": False}]
    assert missed["log"]["by_severity"] == {"ERROR": 1, "INFO": 2} and missed["log"]["lines"] == 3
    assert missed["log"]["errors"] == ["ERROR:gpu_init.cc(9) no adapter at C:/x/<token>"]
    assert 40 <= browser.start_facts["window_s"] < 40.5  # (the second start waited past 20 s, nothing moving)

    clock2 = _Clock()
    stuck = _waiting_browser(monkeypatch, clock2, lambda t: (2, 0), lambda t: False)
    stuck._start_args = browser._start_args
    began: list[float] = []

    def again(why):
        began.append(clock2.now)
        stuck._started_at = clock2.now

    stuck.start_again = again
    with pytest.raises(RuntimeError, match="did not come"):
        stuck.wait_window()
    assert len(began) == 1 and 44.9 <= clock2.now - began[0] < 45.5  # (one more start, waited 45 s, then no more)
    assert stuck.start_facts["no_window"]["windows"] == []


def test_a_start_again_closes_the_first_browser_and_starts_on_a_profile_of_its_own(monkeypatch, tmp_path):
    import threading

    clock = _Clock()
    monkeypatch.setattr(sv.time, "monotonic", clock.monotonic)
    browser = object.__new__(sv.StandinBrowser)
    browser.lock, browser.events, browser.hwnd = threading.Lock(), [(1.0, {"ev": "x"})], 5
    browser.profile, browser._started_at = tmp_path / "profile", clock.now - 20.5
    browser.start_facts = {"no_window": {"processes": 2}}
    browser._reader = SimpleNamespace(join=lambda s: None)
    browser.close = lambda: {"processes_ended": 2, "profile_deleted": True}
    started: list[tuple[Path, dict]] = []
    browser._start = lambda profile, facts=None: started.append((profile, facts))
    browser.start_again("the stand-in browser's window did not come")
    (profile, facts), = started
    assert profile == tmp_path / "profile-again" and browser.events == [] and browser.hwnd is None
    again = facts["started_again"]
    assert again["why"] == "the stand-in browser's window did not come" and again["after_s"] == 20.5
    assert again["first"] == {"no_window": {"processes": 2}} and again["first_closed"]["processes_ended"] == 2
    assert facts["took_the_foreground"] is False  # (the new start's facts begin anew)


def test_the_browser_s_log_lines_its_program_s_folder_and_what_a_report_keeps_of_them(monkeypatch, tmp_path):
    import collections
    import threading

    assert sv.log_severity("[12:34:1127/142305.123:ERROR:gpu/init.cc(77)] no adapter") == (
        "ERROR", "gpu/init.cc(77)", "no adapter")
    assert sv.log_severity('[1:2:3/4.5:INFO:CONSOLE(1)] "STANDIN ev=ready t=1"') is not None
    assert sv.log_severity("DevTools listening") is None
    home = str(Path.home())
    assert sv.masked(f"at {home}\\x and {home.replace(chr(92), '/')}/y, t9876 here", "t9876") == \
        "at ~\\x and ~/y, <token> here"
    assert sv.masked("x" * 300, cut=80) == "x" * 80
    folder = tmp_path / "Application"
    for name in ("142.0.7444.60", "143.0.7499.4", "SetupMetrics", "Locales"):
        (folder / name).mkdir(parents=True)
    (folder / "chrome.exe").write_bytes(b"")
    assert sv.program_facts(folder / "chrome.exe") == {"versions": ["142.0.7444.60", "143.0.7499.4"],
                                                       "update_pending": False}
    (folder / "new_chrome.exe").write_bytes(b"")
    assert sv.program_facts(folder / "chrome.exe")["update_pending"] is True
    assert sv.program_facts(tmp_path / "none" / "chrome.exe") == {"versions": [], "update_pending": False}

    browser = object.__new__(sv.StandinBrowser)
    browser.lock, browser.events = threading.Lock(), []
    log = {"lines": 0, "by_severity": {}, "errors": collections.deque(maxlen=sv.LOG_KEPT)}
    lines = ['[1:2:3/4.5:INFO:CONSOLE(1)] "STANDIN ev=ready t=1", source: file:///p.html (1)',
             "[1:2:3/4.5:ERROR:gpu/init.cc(77)] no adapter", "[1:2:3/4.5:WARNING:x.cc(1)] slow", "plain"]
    lines += [f"[1:2:3/4.5:ERROR:e.cc({i})] e{i}" for i in range(sv.LOG_KEPT)]
    browser._read(SimpleNamespace(stderr=iter(lines)), log)
    assert [said["ev"] for _t, said in browser.events] == ["ready"]
    assert log["lines"] == 3 + sv.LOG_KEPT and log["by_severity"] == {"ERROR": 1 + sv.LOG_KEPT, "WARNING": 1}
    assert list(log["errors"])[0] == "ERROR:e.cc(0) e0" and len(log["errors"]) == sv.LOG_KEPT
    browser._read(SimpleNamespace(stderr=iter(["[1:2:3/4.5:ERROR:a.cc(1)] x"])))  # (the held window's: no count)
    assert len(browser.events) == 1


def test_a_spell_on_another_tab_is_counted_from_the_other_tab_drawn_to_the_book_s_page_drawn_again():
    import threading

    import standin_tabs

    notes = SimpleNamespace(lock=threading.Lock(), capture_n=0, capture_counts={}, jobs=[], requests=[], lookups=[],
                            drew_soft=[], status_lines=[])
    browser = SimpleNamespace(hwnd=0, more_facts={})
    run = standin_tabs.TabRun(SimpleNamespace(), browser, notes, 0, lambda _i, _s: None, lambda _h, _r: None,
                              (0, 0, 10, 10), lambda _app: False)
    run.event({"on": "other", "kind": "1", "late": "400", "t": "1000"}, "tab5")
    run.event({"on": "other", "kind": "1", "late": "400", "t": "1050"}, "tab5")  # (said again: the same spell)
    notes.capture_n, notes.capture_counts = 3, {"tab": 2}
    run.event({"on": "book", "how": "switch", "lead": "400", "t": "5000"}, "tab5")
    run.drawn({"why": "tab", "t": "5100"})
    run.event({"on": "out", "kind": "0", "to": "9", "index": "4", "t": "6000"}, "tab6")  # (no window held: said)
    spells = run.report(9000.0)["spells"]
    assert [s["kind"] for s in spells] == ["switch", "out"]
    first = spells[0]
    assert first["away_ms"] == 4000 and first["title_late_ms"] == 400 and first["title_lead_ms"] == 400
    assert first["while_away"]["captures"] == 3 and first["while_away"]["tab_captures"] == 2
    assert first["back_to_lettered_ms"] is None  # (nothing sampled: no lettering seen)
    assert run.second_facts["failed"] and spells[1]["second_window"]["failed"]
    memo = {"right": ((("block",), (SimpleNamespace(text="the line"),)), None, 1)}
    assert standin_tabs.right_pane_says(SimpleNamespace(_see_pane_memo=memo), "the line")
    assert not standin_tabs.right_pane_says(SimpleNamespace(_see_pane_memo=memo), "another")
    # the lettering on the book's own window, which lies within the first one's place: told by its client's origin
    first_box, own_box = (0, 0, 1000, 800), (40, 40, 980, 780)
    assert standin_tabs._lies_on((40, 40), [first_box, own_box]) == 2
    assert standin_tabs._lies_on((0, 0), [first_box, own_box]) == 1
    assert standin_tabs._lies_on((60, 60), [first_box, own_box]) == 2
    assert standin_tabs._lies_on((5, 5), [first_box]) == 1
    assert standin_tabs._lies_on((2000, 5), [first_box, own_box]) == 0


def test_a_job_whose_page_went_on_at_a_new_size_was_not_cancelled_with_its_page_on_show():
    # a runner: the stand-in back from its monitor's size at 77.06 s, the window's first capture of the new size
    # 0.93 s later, the job on the old size's frame cancelled at 79.33 s, a job on the new frame after it
    job = {"t": 70910.0, "cancelled_t": 79330.0, "size": [1904, 1072]}
    captures = [{"t": 70000.0, "size": [1904, 1072]}, {"t": 77994.0, "size": [1904, 1024]},
                {"t": 79400.0, "size": [1904, 1024]}]
    assert standin_e2e.resized_away(job, [77060.0], captures)
    assert not standin_e2e.resized_away(job, [], captures)  # no change of size while it ran
    assert not standin_e2e.resized_away(job, [60000.0], captures)  # one before it began
    assert not standin_e2e.resized_away(job, [77060.0], captures[:1])  # the new size not captured by the cancel
    assert not standin_e2e.resized_away({**job, "cancelled_t": None}, [77060.0], captures)
    assert not standin_e2e.resized_away({**job, "size": None}, [77060.0], captures)


def test_holds_and_kept_soft_frames_are_steps_of_the_script():
    steps = sv.parse_script("g1,m1,k15000,n,w6000,h1,k,e")
    assert steps[2] == sv.Step("k", 15000) and steps[5] == sv.Step("h", 1) and steps[6] == sv.Step("k")
    assert sv.format_script(steps) == "g1,m1,k15000,n,w6000,h1,k,e"
    with pytest.raises(ValueError):
        sv.parse_script("h")  # (a hold needs its number)


def test_scenario_k_flips_fresh_pages_past_then_reads_them_back_and_is_never_in_all():
    assert "k5" not in standin_e2e.wanted("all")
    assert standin_e2e.wanted("k") == ["k5", "k1", "k2"] and standin_e2e.wanted("k1,c") == ["c", "k1"]
    names = standin_e2e.wanted("c,k")
    count = standin_e2e.pages_needed(names, 4)
    segments, _steps = standin_e2e.build_plan(names, count, k={"turns": 4, "read": 2, "soft": False, "narrow": False})
    k5 = next(s for s in segments if s.name == "k5")
    assert k5.steps == ["t0", "b1", "j8", "w8000", "n", "w500", "n", "w500", "n", "w500", "n", "w500", "j10",
                        "w8000", "n", "w8000", "t", "b"]  # (after c's pages; sharp at once; back to the first flipped)
    k1 = next(s for s in segments if s.name == "k1")
    assert k1.screens[0] == (18, True) and k1.screens[-1] == (22, True)  # (pages no scenario turned to before)
    assert all(index < count for s in segments for index, _spread in s.screens)
    narrow, _ = standin_e2e.build_plan(["k2"], 40, k={"turns": 3, "read": 3, "soft": True, "narrow": True})
    assert narrow[0].steps[:2] == ["j1", "w8000"]
    assert narrow[0].screens == [(1, False), (2, False), (3, False), (4, False), (2, False), (3, False), (4, False)]


def test_scenario_k_s_last_flip_may_stay_and_every_turn_is_the_stand_in_s_own(tmp_path):
    stay = standin_e2e.k_steps("k1", 8, 2, 3, 2, True, stay_ms=6000)  # (--k-stay-ms: the last page flipped to)
    assert stay == ["j8", "w8000", "n", "w1000", "n", "w1000", "n", "w6000", "j10", "w8000", "n", "w8000"]
    plan = {"turns": 3, "read": 3, "soft": False, "narrow": True}
    plain, steps = standin_e2e.build_plan(["k2"], 40, k=plan)
    assert sv.Step("u") not in steps  # (no turn waits for a key: TASlation hands none on, the stand-in turns itself)
    assert standin_e2e.build_plan(["k2"], 40, k={**plan, "keys": True})[1] == steps  # (an old plan's word: ignored)
    with pytest.raises(TypeError):
        standin_e2e.k_steps("k5", 8, 2, 4, 2, False, keyed=True)
    assert not standin_e2e.parse([]).__dict__.keys() & {"k_keys", "see_through", "side_indicator", "capture_ms"}
    # (the stand-in's own turn by a released key, ``u``, is still its own: its control file carries it)
    control = sv.write_control(tmp_path, 3, turns=2)
    assert control.read_text(encoding="utf-8") == 'standinControl({"go": 3, "turns": 2});\n'


def test_the_pages_of_little_text_come_from_the_annotation_counts_alone(tmp_path):
    import json

    dataset = tmp_path / "dataset"
    pages = []
    for series, counts in (("s1", [1, 5, 2]), ("s2", [0, 2, 1, 3, 1])):
        folder = dataset / "images" / series / "ja"
        folder.mkdir(parents=True)
        for k, n in enumerate(counts):
            (folder / f"{k:03d}.jpg").write_bytes(b"not read")
            pages.append({"image_paths": {"ja": f"images/{series}/ja/{k:03d}.jpg"}, "text": [{}] * n})
    (dataset / "annotation.json").write_text(json.dumps([{"book_title": "not read", "pages": pages}]),
                                             encoding="utf-8")
    taken = [dataset / "images" / "s2" / "ja" / "001.jpg"]
    found = standin_e2e.little_text_pages(taken, 3, dataset)
    # the last series first, in reading order; neither a page taken, nor one without text or with more than two lines
    assert [p.relative_to(dataset).as_posix() for p in found] == [
        "images/s2/ja/002.jpg", "images/s2/ja/004.jpg", "images/s1/ja/000.jpg"]
    assert len(standin_e2e.little_text_pages([], 9, dataset)) == 5  # all there are
    assert standin_e2e.little_text_pages([], 2, tmp_path / "none") == []


def test_the_part_drawn_is_told_against_the_page_the_stand_in_drew():
    # the narrow window: the page drawn 68 rows down the canvas, which begins under the browser's 31-row title bar
    whole = standin_e2e.page_facts([0, 0, 844, 992], (118, 68, 727, 927), 54, 31)
    assert whole["page"] == [118, 99, 727, 958] and whole["content_top"] == 85 and whole["page_whole"]
    assert whole["title_bar_rows_drawn"] == 31 and whole["band_rows_drawn"] == 54
    assert whole["ground_drawn"] == [118, 99, 117, 34]
    alone = standin_e2e.page_facts([118, 99, 727, 958], (118, 68, 727, 927), 54, 31)
    assert alone["title_bar_rows_drawn"] == alone["band_rows_drawn"] == 0 and alone["ground_drawn"] == [0, 0, 0, 0]
    cut = standin_e2e.page_facts([118, 76, 700, 958], (118, 68, 727, 927), 54, 31)
    assert cut["band_rows_drawn"] == 9 and not cut["page_whole"] and cut["ground_drawn"][2] == -27
    assert standin_e2e.page_facts([0, 0, 1, 1], None, 0, 31) == {"page": None}


def _job(id_, t, state="sharp", discarded=None, result_t=None, page=4):
    return {"id": id_, "t": t, "state": state, "page": page, "spread": True, "started": True, "discarded": discarded,
            "result_t": result_t}


def _request(t, job, end, server=None, http=None, work=None):
    return {"t": t, "job": job, "frame": "x", "gate": "pending", "outcome": "ok" if server else "Cancelled",
            "end_t": end, "http_t": http, "http_end_t": end if http is not None else None, "server_ms": server,
            "work_ms": work}


def test_requests_sent_for_nothing_are_told_with_what_they_cost():
    jobs = [_job(1, 1000, "soft", True), _job(2, 1300, "sharp", True), _job(3, 1500, "sharp", False, 2600)]
    requests = [_request(1100, 1, 1250), _request(1400, 2, 1480),
                _request(1600, 3, 1900, server=250.0, http=1610, work=50.0)]
    wasted = standin_e2e.wasted_requests(requests, jobs, [1200, 1450], 5000)
    assert [(w["job"], w["why"], w["ran_ms"], w["ran_on_after_cancel_ms"]) for w in wasted] == [
        (1, "soft", 150, 50), (2, "dropped", 80, 30)]
    # the wait is the exchange less the model's work, not less the server's total, which takes in a wait behind another
    assert wasted[0]["next_real_after_ms"] == 350 and wasted[0]["next_real_server_wait_ms"] == 240
    assert standin_e2e.server_wait(_request(1600, 3, 1900, server=250.0, http=1610)) is None
    # the page's job is the last one on its screen whose result came and was kept
    assert standin_e2e.finishing_job(jobs, (4, True), 900, 3000)["id"] == 3
    assert standin_e2e.finishing_job(jobs, (6, True), 900, 3000) is None
    assert standin_e2e.dist([None, 5, 1, 3]) == {"n": 3, "min": 1, "p25": 3, "median": 3, "p75": 5, "max": 5}
    assert standin_e2e.dist([]) == {"n": 0}


def test_the_watch_tells_what_the_server_answers_on_a_dump(monkeypatch):
    # the engine's /health on a connection of the watch's own (public: no key): ready, its model loading, another
    # status, no answer, or not asked at all (no server, or the window's network guard in the way)
    assert standin_e2e.server_says(None) == "server: not asked"
    answers: dict[str, tuple[int, bytes] | None] = {"/health": (200, b'{"status":"ok"}')}
    asked: list[tuple[str, str]] = []

    def get(url, path, timeout):
        asked.append((url, path))
        return answers.get(path)

    monkeypatch.setattr(standin_e2e, "engine_get", get)
    said = standin_e2e.server_says("http://127.0.0.1:52011")
    assert said.startswith("server: /health ok in ") and said.endswith(" ms")
    assert asked == [("http://127.0.0.1:52011", "/health")]
    answers["/health"] = (503, b'{"error":{"message":"Loading model"}}')
    assert standin_e2e.server_says("http://127.0.0.1:52011").startswith("server: /health loading in ")
    answers["/health"] = (500, b"")
    assert standin_e2e.server_says("http://127.0.0.1:52011").startswith("server: /health status 500 in ")
    answers.clear()
    assert standin_e2e.server_says("http://x:1").startswith("server: /health no answer in ")

    def blocked(*_a, **_k):
        raise RuntimeError("blocked")

    monkeypatch.setattr(standin_e2e, "engine_get", blocked)
    assert standin_e2e.server_says("http://x:1") == "server: not asked (RuntimeError)"


def test_the_log_tap_keeps_each_line_of_the_rule_for_no_answer_with_what_the_server_said(monkeypatch):
    import logging
    import threading
    import time

    notes = SimpleNamespace(lock=threading.Lock(), ocr_log=[])
    monkeypatch.setattr(standin_e2e, "server_says", lambda url: f"server: asked at {url}")
    # (the engine's address asked when the line comes: it changes at every start)
    tap = standin_e2e.LogTap(notes, lambda: "http://127.0.0.1:52011")
    log = logging.getLogger("taslation.translate.chat")

    def emit(msg, *args):
        tap.emit(log.makeRecord(log.name, logging.WARNING, __file__, 1, msg, args, None))

    emit("no answer: %s (%s), %.1f s %s (incident %d, silence %d)", "request", "taslation-worker", 30.0,
         "without a byte", 1, 1)
    emit("no answer: %s asked again on a new connection (the server answers /health)", "request")
    emit("a line of something else")
    deadline = time.monotonic() + 2.0
    while "server_says" not in tap.no_answer[0] and time.monotonic() < deadline:
        time.sleep(0.01)
    assert [n["line"][:28] for n in tap.no_answer] == ["no answer: request (taslatio", "no answer: request asked aga"]
    assert tap.no_answer[0]["server_says"] == "server: asked at http://127.0.0.1:52011"  # (the silence's line only)
    assert "server_says" not in tap.no_answer[1] and tap.levels["WARNING taslation.translate.chat"] == 3


def test_the_log_tap_keeps_the_windows_lines_of_the_viewer_kept_under_it(monkeypatch, capsys):
    """(the very lines `ui.order` logs, from its own calls on made-up windows)"""
    import logging
    import threading

    from taslation.ui import order

    notes = SimpleNamespace(lock=threading.Lock(), ocr_log=[])
    tap = standin_e2e.LogTap(notes)
    log = logging.getLogger(order.__name__)
    level = log.level
    log.addHandler(tap)
    log.setLevel(logging.INFO)
    try:
        monkeypatch.setattr(order, "IS_WINDOWS", True)
        monkeypatch.setattr(order, "foreground_window", lambda: 99)
        monkeypatch.setattr(order, "foreground_owner", lambda hwnd, viewer: "own")
        monkeypatch.setattr(order, "keep_viewer_under", lambda viewer, own, between=None: "placed")
        monkeypatch.setattr(order, "window_class", lambda hwnd: "Chrome_WidgetWin_1")
        monkeypatch.setattr(order, "fully_covered", lambda hwnd, opaque=False: True)
        w = SimpleNamespace(selected=SimpleNamespace(hwnd=20), _own_hwnd=lambda: 10, _raised=None,
                            _frame_count=lambda: 7, _status_key=None, say=lambda key: None, status=lambda text: None)
        t = 100.0
        for _ in range(order.ORDER_MOST + 1):
            order.beat(w, t)
            t += order.ORDER_EVERY_S
        order.keep_under(w, t)
        log.info("a line of something else")  # (not the window order's: not kept)
    finally:
        log.removeHandler(tap)
        log.setLevel(level)
    lines = [n["line"] for n in tap.window_order]
    assert sum("put directly under" in x for x in lines) == order.ORDER_MOST
    assert sum("left as it is" in x for x in lines) == 1
    assert len(lines) == order.ORDER_MOST + 1 and all(x.startswith("window order:") for x in lines)
    standin_e2e.print_table({"translator": "t", "browser": "b", "pages": 1,
                             "run": {"seconds": 1, "window_order": tap.window_order}}, Path("report.json"))
    out = capsys.readouterr().out
    assert f"put under the window {order.ORDER_MOST} time(s), left as it was 1 time(s), refused 0 time(s)\n" in out


def _frames_watched(monkeypatch, tmp_path, captures, drawn_page=5, capture_n=5):
    """The frame watch on notes where the stand-in drew page *drawn_page* sharp 7 s ago and the window took
    *capture_n* frames since, the last of *captures* a moment ago; its probes' parts stand-ins."""
    import threading
    from taslation.capture import wgc

    monkeypatch.setattr(standin_e2e, "window_cover", lambda hwnd, pid, pids: {"points": {"stand-in": 64},
                                                                              "front": "x", "pids": sorted(pids())})
    monkeypatch.setattr(standin_e2e, "fresh_frame", lambda notes, hwnd: {"ms": 50, "shows": {"page": drawn_page}})
    monkeypatch.setattr(standin_e2e, "idle_seconds", lambda: 12.0)
    monkeypatch.setattr(wgc, "_session", None)
    notes = standin_e2e.Notes(0, 1.0)
    now = standin_e2e.now_ms()
    notes.drawn_last = {"t": now - 7000, "page": drawn_page, "spread": False, "state": "sharp", "capture_n": 0}
    notes.captures = [{"t": now + dt, "page": p, "spread": False, "state": "sharp", "size": [9, 9]}
                      for dt, p in captures]
    notes.capture_n, notes.last_capture_t = capture_n, now - 100
    stop = threading.Event()
    thread = standin_e2e.watch_frames(notes, 1, 2, tmp_path / "stacks.txt", stop, every=0.02,
                                      standin_pids=lambda: {30, 31})
    return notes, stop, thread


def _until(test, seconds=3.0):
    import time

    deadline = time.monotonic() + seconds
    while not test() and time.monotonic() < deadline:
        time.sleep(0.01)
    return test()


def test_the_frame_watch_finds_the_window_s_frames_standing_still_and_their_end(monkeypatch, tmp_path):
    notes, stop, thread = _frames_watched(monkeypatch, tmp_path, [(-9000, 4)])
    try:
        assert _until(lambda: notes.frame_stalls and notes.frame_stalls[0]["probes"])
        stall = notes.frame_stalls[0]
        assert stall["frozen"] == (4, False, "sharp") and stall["drawn"]["page"] == 5 and stall["until_t"] is None
        probe = stall["probes"][0]
        assert probe["cover"]["points"] == {"stand-in": 64} and probe["fresh"]["shows"] == {"page": 5}
        assert probe["cover"]["pids"] == [30, 31]  # (the stand-in browser's processes, to tell its own windows)
        assert probe["idle_s"] == 12.0 and probe["window_session"] is None and probe["drawn"]["page"] == 5
        assert "stand still on (4, False, 'sharp')" in (tmp_path / "stacks.txt").read_text(encoding="utf-8")
        with notes.lock:  # the window's frames go on: the stall ends
            notes.captures.append({"t": standin_e2e.now_ms(), "page": 5, "spread": False, "state": "sharp",
                                   "size": [9, 9]})
        assert _until(lambda: stall["until_t"] is not None)
        assert stall["shows_then"] == (5, False, "sharp") and stall["lasted_s"] >= 7.0
        assert len(notes.frame_stalls) == 1
        report = standin_e2e.stalls_report(notes, lambda t: None if t is None else round(t - stall["from_t"]))
        assert report[0]["from"] == 0 and report[0]["drawn"] == [5, False, "sharp"]
        assert report[0]["frozen"] == [4, False, "sharp"] and report[0]["probes"][0]["drawn"] == [5, False, "sharp"]
    finally:
        stop.set()
        thread.join(2)


def test_a_stall_lasts_through_a_turn_to_the_screen_it_stands_still_on_until_the_frames_move(monkeypatch, tmp_path):
    import threading
    import time

    from taslation.capture import wgc

    notes, stop, thread = _frames_watched(monkeypatch, tmp_path, [(-9000, 4)])
    session = SimpleNamespace(seq=10, hwnd=1, ended=False, started=time.monotonic(), error="",
                              _thread=threading.current_thread())
    monkeypatch.setattr(wgc, "_session", session)
    try:
        assert _until(lambda: notes.frame_stalls and notes.frame_stalls[0]["probes"])
        stall = notes.frame_stalls[0]
        assert stall["frames_at_find"] == 10 and stall["probes"][0]["window_session"]["frames"] == 10
        with notes.lock:  # the stand-in turns to the screen the frames stand still on: they have not moved
            notes.drawn_last = {**notes.drawn_last, "page": 4, "t": standin_e2e.now_ms()}
        time.sleep(0.2)
        assert stall["until_t"] is None
        session.seq = 11  # a frame of the session: they move again
        assert _until(lambda: stall["until_t"] is not None)
        assert stall["shows_then"] == (4, False, "sharp")
    finally:
        stop.set()
        thread.join(2)


@pytest.mark.parametrize("captures, capture_n", [
    ([(-9000, 4), (-6900, 5), (-3000, 4)], 5),  # the window saw the page once since it was drawn
    ([(-9000, 4)], 2),  # the window took too few frames since: it was not looking
])
def test_the_frame_watch_finds_no_stall_where_the_window_saw_the_page_or_did_not_look(monkeypatch, tmp_path,
                                                                                     captures, capture_n):
    import time

    notes, stop, thread = _frames_watched(monkeypatch, tmp_path, captures, capture_n=capture_n)
    try:
        time.sleep(0.3)
        assert notes.frame_stalls == [] and not (tmp_path / "stacks.txt").exists()
    finally:
        stop.set()
        thread.join(2)


def test_the_input_watch_notes_spells_of_input_by_the_tick_of_the_last_one(monkeypatch):
    import threading

    ticks = iter([100, 100, 100, 5000, 5000, 6000, 6000, 20000])  # (the first: before the watch's look)
    stop = threading.Event()
    monkeypatch.setattr(standin_e2e, "last_input_tick", lambda: next(ticks, None) or stop.set())
    notes = standin_e2e.Notes(0, 1.0)
    thread = standin_e2e.watch_input(notes, stop, every=0.005)
    thread.join(2)
    assert len(notes.inputs) == 2  # 5000 and 6000 within 3 s of each other, 20000 apart; 100 is no new input
    # (each tick turned into a time by the system's tick count, whose step is about 16 ms: within two steps)
    assert abs(notes.inputs[0][1] - notes.inputs[0][0] - 1000) <= 40 and notes.inputs[1][0] == notes.inputs[1][1]


def test_the_cover_s_plan_is_a_segment_a_start_and_a_length():
    import argparse

    assert standin_e2e.cover_plan("k2:12:30") == ("k2", 12.0, 30.0)
    for bad in ("k2:12", "k2:x:30", "k2:-1:30", "k2:5:0"):
        with pytest.raises(argparse.ArgumentTypeError):
            standin_e2e.cover_plan(bad)


def test_the_app_s_log_is_kept_after_an_incident_unless_it_holds_japanese_script(monkeypatch, tmp_path):
    import re as re_

    state = tmp_path / "state"
    state.mkdir()
    (state / "log.txt").write_text("2026-11-21 12:00:00 INFO taslation: page job 84 done\n", encoding="utf-8")
    assert standin_e2e.keep_app_log(state, tmp_path / "kept") == "kept: log.txt"
    assert (tmp_path / "kept" / "log.txt").read_text(encoding="utf-8").endswith("job 84 done\n")
    assert standin_e2e.JAPANESE_SCRIPT.search(chr(0x3042)) and standin_e2e.JAPANESE_SCRIPT.search(chr(0x6F22))
    assert not standin_e2e.JAPANESE_SCRIPT.search("page job 84 done")
    monkeypatch.setattr(standin_e2e, "JAPANESE_SCRIPT", re_.compile("job 84"))  # (a stand-in for the script)
    assert standin_e2e.keep_app_log(state, tmp_path / "not") == "not kept: it holds Japanese script"
    assert not (tmp_path / "not").exists()
    assert standin_e2e.keep_app_log(tmp_path / "nothing", tmp_path / "none") == "no log"


def _sized(id_, t, page, spread, size, frame="sharp", stored=0, hits=0, misses=0, requests=0, done=None):
    return {"id": id_, "t_s": t, "page": page, "spread": spread, "frame": frame, "size": size, "requests": requests,
            "cache_hits": hits, "cache_misses": misses, "stored": stored, "stored_at_cancel": None, "done_s": done}


def test_a_page_held_at_another_size_only_is_told_with_what_the_cache_gave_and_what_was_asked():
    tall, taller, narrow = [1904, 1024], [1904, 1072], [844, 992]
    jobs = [_sized(1, 0, 4, True, tall, stored=2, done=5),
            _sized(2, 6, 4, True, taller, hits=None, misses=None),  # just after the size changed: given way ...
            _sized(3, 7, 4, True, taller, misses=2, requests=3, stored=2, done=10),  # ... to this one on the same page
            _sized(4, 11, 6, True, taller, stored=1, done=12),  # (one of its two pages stored: not held whole)
            _sized(5, 20, 4, True, taller, hits=2, done=21),  # held at this size since job 3
            _sized(6, 25, 4, False, narrow, hits=1, done=26),  # the narrow window: a page of a spread held
            _sized(7, 30, 5, False, narrow, frame="soft"),
            _sized(8, 31, 5, False, narrow, hits=1, done=32),  # a turn at that size to the spread's other page
            _sized(9, 40, 6, False, narrow, misses=1, requests=1, done=41),  # never held whole: not told
            _sized(10, 45, 4, False, narrow, hits=1, done=46)]  # given by the cache before, still stored elsewhere only
    across = standin_e2e.across_sizes(jobs)
    assert [(r["id"], r["why"], r["layout"], r["held_at"]) for r in across["list"]] == [
        (2, "size change", "same", [tall]), (3, "size change", "same", [tall]),
        (6, "size change", "spread/single", [tall, taller]), (8, "turn back", "spread/single", [tall, taller]),
        (10, "turn back", "spread/single", [tall, taller])]
    assert {k: across[k] for k in ("jobs", "unit_hits", "unit_misses", "requests")} == {
        "jobs": 5, "unit_hits": 3, "unit_misses": 2, "requests": 3}
    assert across["by_why"]["size change"]["requests"] == 3 and across["by_layout"]["spread/single"]["jobs"] == 3
    assert standin_e2e.across_sizes([])["jobs"] == 0


def test_the_looks_for_a_page_as_read_at_other_sizes_are_told_with_their_time():
    looks = [{"t": 100, "job": 1, "ms": 0.2, "readings": None, "replaced": 0},  # (held as found: no reading)
             {"t": 200, "job": 2, "ms": 41.0, "readings": 12, "replaced": 0},  # (held at no size)
             {"t": 300, "job": 3, "ms": 9.5, "readings": 2, "replaced": 2}]
    told = standin_e2e.readings_on_a_miss(looks, lambda t: t / 1000)
    assert (told["looks"], told["with_readings"], told["found"]) == (3, 2, 1)
    assert told["ms"]["max"] == 41.0 and told["ms_when_found"]["n"] == 1 and told["readings"]["min"] == 2
    assert [r["job"] for r in told["list"]] == [2, 3] and told["list"][1]["t_s"] == 0.3


def test_a_long_look_at_the_viewer_is_told_with_each_call_in_it_and_the_requests_under_way(monkeypatch):
    """A look (`STEP_CALLS`) over LONG_STEP_MS is noted with each call made in it timed apart (how often, wall ms,
    the Tk thread's CPU ms), the CPU of the process in it, and the requests under way then; a short one, and a call
    made outside any look, are not."""
    notes = standin_e2e.Notes(0, 1.0)
    clock = [1000.0]
    monkeypatch.setattr(standin_e2e, "now_ms", lambda: clock[0])
    monkeypatch.setattr(standin_e2e, "LONG_STEP_MS", 30)

    def show(self, image):
        time.sleep(0.04)

    def poll(self, draws):
        for _ in range(draws):
            self.show(None)

    class Looker:
        busy = False

    Looker.show = standin_e2e.part_call(notes, "_show_live", show)
    Looker.poll = standin_e2e.step_call(notes, "_poll", poll)
    w = Looker()
    w.show(None)  # (outside a look: nothing noted)
    w.poll(0)  # (a short look: nothing noted)
    assert not notes.long_steps
    w.poll(1)
    assert len(notes.long_steps) == 1 and notes.long_steps[0]["parts"]["_show_live"][0] == 1
    w.poll(2)
    requests = [{"t": 900.0, "end_t": 1500.0, "job": None, "side": "backlog", "why": "history cut"},
                {"t": 1010.0, "end_t": None, "job": 3, "side": None, "why": "extends"},
                {"t": 5000.0, "end_t": 5100.0, "job": 4, "side": None, "why": "extends"}]
    told = standin_e2e.long_steps_report(notes, requests, lambda t: round(t / 1000, 2))
    assert told["count"] == 2 and told["over_ms"] == 30
    first = told["longest"][0]
    assert first["call"] == "_poll" and first["ms"] >= 80 and not first["job_running"]
    assert first["parts"]["_show_live"][0] == 2 and first["parts"]["_show_live"][1] >= 80
    assert {"cpu_ms", "process_cpu_ms"} <= set(first)
    assert first["requests"] == [{"t_s": 0.9, "side": "backlog", "why": "history cut"},
                                 {"t_s": 1.01, "side": "page", "why": "extends"}]


def _shown(t, page, state, kind="translated", lettered=3, from_="soft"):
    return {"t": t, "page": page, "spread": True, "state": state, "kind": kind, "lettered": lettered, "from": from_}


def _read(id_, t, page, from_, boxes, size=(1904, 1024)):
    return {"id": id_, "page": page, "spread": True, "size": list(size), "result_t": t, "result_from": from_,
            "result_boxes": boxes}


def test_lettering_on_a_soft_frame_is_told_with_how_far_its_boxes_lie_from_the_sharp_frames():
    displays = [_shown(0, 2, "sharp", from_="sharp"), _shown(1000, 4, "soft", kind="live", lettered=0, from_=None),
                _shown(1100, 4, "soft"), _shown(1400, 4, "sharp"), _shown(1600, 4, "sharp", from_="sharp")]
    assert standin_e2e.lettered_soft_ms(displays, (4, True), 1000, 3000) == 300  # (from 1100 to the sharp picture)
    assert standin_e2e.lettered_soft_ms(displays, (2, True), 0, 1000) == 0
    gone = [*displays[:3], _shown(1400, 4, "sharp", kind="live", lettered=0, from_=None), displays[4]]
    assert standin_e2e.lettering_gone_ms(gone, (4, True), 1000, 3000) == 200  # (the sharp picture before its reading)
    assert standin_e2e.lettering_gone_ms(displays, (4, True), 1000, 3000) == 0  # (lettered throughout)
    assert standin_e2e.lettering_gone_ms(gone[:4], (4, True), 1000, 3000) == 0  # (never came back: not "gone")
    jobs = [_read(1, 1100, 4, "soft", [[60, 10, 90, 40], [10, 10, 50, 40]]),
            _read(2, 1500, 4, "sharp", [[12, 9, 51, 40], [61, 10, 90, 43]], size=(1904, 1072)),  # (another size)
            _read(3, 1600, 4, "sharp", [[11, 10, 50, 41], [100, 5, 130, 30], [60, 12, 90, 40]]),
            _read(4, 2000, 6, "soft", [[5, 5, 20, 20]]), _read(5, 2400, 6, "sharp", [[30, 5, 40, 20]]),
            _read(6, 2600, 8, "soft", [[5, 5, 20, 20]])]
    told = standin_e2e.soft_lettering(jobs)
    assert [(r["job"], r["sharp_job"], r["shifts_px"], r["shift_px"]) for r in told["list"]] == [
        (1, 3, [2, 1], 2), (4, 5, [], None), (6, None, [], None)]  # (by overlap; none; no sharp job after it)
    assert (told["jobs"], told["boxes"], told["sharp_boxes"], told["unmatched"]) == (3, 4, 4, 2)
    assert told["shift_px"]["max"] == 2 and told["box_shift_px"]["n"] == 2


def _turn(page, soft_t, sharp_after=700, late=200):
    """A turn of the stand-in to the spread *page*: drawn soft at *soft_t*, sharp *sharp_after* ms later (None: never),
    and the window's captures of both, the sharp one *late* ms after the stand-in drew it."""
    sharp_t = soft_t + sharp_after if sharp_after is not None else None
    captures = [{"t": soft_t + 50, "page": page, "spread": True, "state": "soft"}]
    if sharp_t is not None:
        captures.append({"t": sharp_t + late, "page": page, "spread": True, "state": "sharp"})
    return {"screen": (page, True), "soft_t": soft_t, "sharp_t": sharp_t, "next_t": soft_t + 4000}, captures


def _ended(id_, t, page, frame="soft", gate=True, end="confirmed", final="confirmed", ever=True, over=600,
           open_for=0.0, units=(), lines=()):
    """A page job as the notes have it at the end (`Notes.gates_at_end`): its gate as it ended and as the run left it,
    whether it was ever confirmed, its end (*over* ms after its start), its open time and what it stored."""
    over_t = t + over
    return {"id": id_, "t": t, "page": page, "spread": True, "state": frame, "started": True, "gate": gate,
            "gate_end": end if gate else None, "gate_final": final if gate else None, "confirmed_ever": ever,
            "over_t": over_t, "open_for": open_for, "open_until_t": over_t + open_for * 1000 if ever else None,
            "units": list(units), "line_ids": list(lines)}


def test_a_soft_frames_job_is_judged_by_what_its_gate_and_the_cache_hold_at_the_end():
    plan = [_turn(2, 0), _turn(4, 4000), _turn(6, 8000), _turn(8, 12000), _turn(10, 16000, sharp_after=2600, late=100),
            _turn(12, 20000, sharp_after=None), _turn(14, 24000), _turn(16, 28000), _turn(18, 32000),
            _turn(20, 36000)]
    turns = [turn for turn, _ in plan]
    captures = [c for _, caps in plan for c in caps]
    jobs = [
        _ended(1, 100, 2, end="dropped", final="dropped", units=["u1"], lines=["l1"]),  # taken back while it ran
        _ended(2, 950, 2, frame="sharp", units=["u2"]),
        _ended(3, 4100, 4, final="dropped", open_for=2.0, units=["u3"]),  # ... after it: kept for now, then put back
        _ended(4, 4950, 4, frame="sharp", units=["u4"]),
        _ended(5, 8100, 6, units=["u5"], lines=["l5"]),  # kept for good as it ended: no open time
        _ended(6, 12100, 8, open_for=2.0, units=["u6"]),  # kept for now, decided for good by the next job
        _ended(7, 16100, 10, open_for=2.0, units=["u7"]),  # its sharp frame after its open time
        _ended(8, 20100, 12, units=["u8"]),  # no sharp frame came
        _ended(9, 24100, 14, units=["u9"], lines=["l9"]),  # its unit and line in the cache: stored anew by job 10 ...
        _ended(10, 24950, 14, frame="sharp", units=["u9"], lines=["l9"]),  # ... which it would not be, had they stayed
        _ended(11, 28100, 16, gate=False, ever=False, units=["u11"]),  # settled on a soft frame: not started early
        _ended(12, 32100, 18, end="dropped", final="dropped", ever=False, units=["u12"]),  # dropped, and yet
        _ended(13, 36100, 20, over=1500, units=["u13"]),  # its sharp frame came while it ran: not taken back
        _ended(14, 36200, 20, frame="black", gate=False, ever=False)]
    decides = [{"t": 12800, "job": 6, "kept": True, "by": None}, {"t": 4900, "job": 3, "kept": False, "by": 4}]
    cache = {"units": {"u2", "u4", "u5", "u6", "u7", "u8", "u9", "u11", "u12", "u13"}, "lines": {"l5", "l9"}}
    told = standin_e2e.soft_frames_at_end(jobs, turns, captures, decides, cache, lambda t: t / 1000)
    assert told["confirmed"] == 8  # (on a soft frame, confirmed at any time)
    assert told["taken_back"] == {"while_running": 1, "after_the_job": 1}
    assert [(r["id"], r["page"], r["why"], r["units_left"], r["lines_left"], r["sharp_captured_late_ms"])
            for r in told["left"]] == [
        (5, 6, "viewer not yet seen drawing soft first", 1, 1, 200), (6, 8, "decided by another job", 1, 0, 200),
        (7, 10, "later than the open time", 1, 0, 100), (8, 12, "no sharp frame", 1, 0, None),
        (11, 16, "no gate", 1, 0, 200), (12, 18, "put back, yet left", 1, 0, 200),
        (13, 20, "sharp frame not taken back", 1, 0, 200)]
    assert (told["left_in_the_cache"], told["left_though_the_sharp_frame_came"], told["cache"]) == (7, 6, "read")
    assert told["left"][0]["t_s"] == 8.1
    # nothing left once every soft frame's job was put back: the must-be-none number at 0
    clean = standin_e2e.soft_frames_at_end(jobs, turns, captures, decides, {"units": {"u2", "u4", "u9"},
                                                                            "lines": {"l9"}}, lambda t: t)
    assert (clean["left_in_the_cache"], clean["left_though_the_sharp_frame_came"], clean["left"]) == (0, 0, [])
    unread = standin_e2e.soft_frames_at_end(jobs, turns, captures, decides, {"error": "OSError"}, lambda t: t)
    assert (unread["confirmed"], unread["left_in_the_cache"], unread["cache"]) == (8, None, "OSError")


def test_a_decision_at_the_end_of_the_open_time_is_its_time_being_up():
    job = _ended(1, 0, 4, open_for=2.0)  # (over at 600, open until 2600)
    near = {"t": 2590, "job": 1, "kept": True, "by": None}
    assert standin_e2e.left_why(job, 2700, near) == "later than the open time"
    assert standin_e2e.left_why(job, 2700, {**near, "t": 900}) == "decided by another job"
    assert standin_e2e.left_why(job, 2500, None) == "sharp frame not taken back"  # (within its open time)
    assert standin_e2e.left_why(job, 500, None) == "sharp frame not taken back"  # (while it ran)


def test_the_notes_keep_a_jobs_gate_units_lines_and_decision_for_the_end():
    from taslation.pipeline import PageGate

    notes = standin_e2e.Notes(31, 1.0)
    gate = PageGate(open_for=2.0)
    job = notes.new_job(None)
    notes.job_started(job, None, True, gate)
    assert notes.take_job(None, gate) is job
    result = {"result": SimpleNamespace(translated=[], original=None, cache_hits=0, cache_misses=2),
              "stored": [("f1", 1.0), ("f2", 0.7)]}
    cancelled = {"discarded": False, "stored": [("f2", 0.7), ("f3", 1.0)]}
    for kind, data in (("result", result), ("page_cancelled", cancelled)):
        notes.tag((kind, data))
        notes.app_event(None, kind, data)
    notes.line_put("l1")
    assert gate.confirm()
    notes.job_over(job)
    notes.line_put("l2")  # (no job running: nobody's)
    assert gate.take_back()  # the sharper frame came after the job: the page kept for now put back
    notes.decided(gate, False)
    other, dropped = notes.new_job(None), PageGate()  # (a frame that changed before its confirmation)
    notes.job_started(other, None, True, dropped)
    notes.take_job(None, dropped)
    dropped.drop()
    notes.job_over(other)
    notes.gates_at_end()
    assert job["units"] == ["f1", "f2", "f3"] and job["line_ids"] == ["l1"] and other["line_ids"] == []
    assert (job["gate_end"], job["gate_final"], job["confirmed_ever"], job["open_for"]) == (
        "confirmed", "dropped", True, 2.0)
    assert 1900 < job["open_until_t"] - job["over_t"] <= 2000
    assert (other["gate_end"], other["gate_final"], other["confirmed_ever"], other["open_until_t"]) == (
        "dropped", "dropped", False, None)
    assert notes.decides == [{"t": notes.decides[0]["t"], "job": job["id"], "kept": False, "by": None}]
    assert "gate_obj" not in job and "gate_obj" not in other


def test_the_cache_at_the_end_is_read_by_its_page_units_and_its_kept_lines(tmp_path):
    from taslation.cache import CachedBubble, CachedPage, CacheStore
    from taslation.config import Settings
    from taslation.fingerprint import FINGERPRINT_HEX_LEN

    settings = Settings(state_dir=tmp_path)
    book = CacheStore(settings.cache_dir).open(standin_e2e.BOOK, standin_e2e.PLAMO, "English")
    fingerprint = ("5a" * FINGERPRINT_HEX_LEN)[:FINGERPRINT_HEX_LEN]
    book.add(CachedPage(fingerprint, 1.0, [CachedBubble((0.1, 0.1, 0.3, 0.3), "Line 1.")]))
    book.lines.put("scope", "key", "Line 1.")
    book.save()
    ring = book.lines.rings[0]
    line = standin_e2e.line_id(ring.secret, "scope", ring.digest("key"))
    assert standin_e2e.cache_at_end(settings) == {"units": {fingerprint}, "lines": {line}}
    assert re.fullmatch(r"[0-9a-f]{32}", line) and line != standin_e2e.line_id(ring.secret, "scope2",
                                                                               ring.digest("key"))
    assert standin_e2e.cache_at_end(SimpleNamespace(cache_dir=None)) == {"error": "TypeError"}


def progress_line(progress, reading=False):  # (as the window's progress line is named where it says it)
    return str(progress)


def test_a_status_line_is_told_by_its_kind_and_the_page_it_speaks_of_never_by_its_text():
    from taslation.messages import Message
    from taslation.regions import PageResult

    result = PageResult(image=Image.new("RGB", (4, 4)), original=Image.new("RGB", (4, 4)), regions=[])
    window = SimpleNamespace(_page_line=lambda r: "3 line(s)", _font_note=lambda: "")
    summary = lambda: window._page_line(result) + window._font_note()  # noqa: E731 - as the window says it
    progress, reading = Message("ollama.loading"), False
    assert standin_e2e.status_kind(summary, None) == ("page_summary", "result", result)
    assert standin_e2e.status_kind(lambda: progress_line(progress, reading), None)[:2] == ("progress", "job")
    key = "Stopped: this page was not translated, and nothing of it was kept. Translate translates it again."
    assert standin_e2e.status_kind(lambda: key, key)[:2] == ("say:Stopped_this_page_was", "job")
    assert standin_e2e.status_kind(lambda: "Viewer: x", "Viewer: {title}")[:2] == ("say:Viewer_title", None)
    message = Message("ollama.loading")
    assert standin_e2e.status_kind(lambda: str(message), None)[:2] == ("message:ollama.loading", None)
    assert standin_e2e.status_kind(None, None)[:2] == ("other", None)


def test_how_long_a_status_line_of_the_page_before_stays_after_a_turn():
    lines = [{"t": 0, "kind": "page_summary", "page": [2, True]}, {"t": 1150, "kind": "progress", "page": [2, True]},
             {"t": 1300, "kind": "say:Viewer_title", "page": None}, {"t": 1500, "kind": "progress", "page": [4, True]},
             {"t": 2600, "kind": "progress", "page": [2, True]}, {"t": 2700, "kind": "page_summary", "page": [4, True]}]
    # the turn to 4 at 1000: the summary of 2, then 2's progress, until a line of no page at 1300; 2's line again later
    assert standin_e2e.status_of_another_page(lines, (4, True), 1000, 3000) == (300, "page_summary", 400)
    assert standin_e2e.status_of_another_page(lines, (2, True), 100, 1000) == (0, None, 0)
    assert standin_e2e.status_of_another_page([], (2, True), 100, 1000) == (0, None, 0)


# ---------------------------------------------------------------------------------------------------- another run
WINDOW = r'"D:\apps\taslation\.venv\Scripts\pythonw.exe" -m taslation gui'  # (a person's own window)


@pytest.mark.parametrize("command, runs", [
    (WINDOW, True),
    (r"C:\app\.venv\Scripts\python.exe -m taslation doctor", True),
    (r"C:\app\.venv\Scripts\python.exe -u -m taslation.cli batch", True),
    (r"C:\app\.venv\Scripts\taslation.exe gui", True),
    (r'"C:\Program Files\Python313\python.exe" -u tools/standin_e2e.py --out x', True),
    (r"python C:\work\tools\screens_read.py shots --canned 50", True),
    (r"py -3 tools\intro_video.py record --out x.zip", True),
    (r"python tools/still_frames.py --out x --targets browser-canvas", True),
    (r"python tools\cpt_gpu_bench.py --rounds 5", True),
    (r"python tools/behind_replay.py --engine --pages 60", True),
    (r"python -m pytest tests/test_standin_e2e.py tools/standin_e2e.py", False),
    (r"python tools/version_check.py tools/standin_e2e.py", False),
    (r"python tools/standin_selfcheck.py --out x", False),  # (a headless browser: no window, no TASlation)
    (r"git diff tools/standin_e2e.py", False),
    (r"python -m taslationx", False),
    (r'python -c "import taslation"', False),
    ("", False),
])
def test_what_runs_taslation(command, runs):
    assert sv.runs_taslation(command) is runs


def test_a_tool_does_not_start_beside_another_taslation(monkeypatch, capsys):
    # the tool (30, run by the venv's launcher 20 under a shell 10) and a person's window (40, its launcher 39)
    table = [(10, 1), (20, 10), (30, 20), (39, 5), (40, 39)]
    tool = "python tools/standin_e2e.py --out x"
    lines = [(10, "cmd.exe"), (20, tool), (30, tool), (39, WINDOW), (40, WINDOW)]
    assert sv.refuse_beside_running("standin_e2e", lines=lines, table=table, me=30) == sv.REFUSED == 3
    said = capsys.readouterr().err
    assert said.count("\n") == 1 and "39, 40" in said and sv.BESIDE in said
    assert sv.refuse_beside_running("standin_e2e", True, lines=lines, table=table, me=30) is None  # (told to)
    assert sv.refuse_beside_running("standin_e2e", lines=lines[:3], table=table, me=30) is None  # (its own alone)
    other = [(50, 10), (60, 50)]  # (another run of a tool, under the same shell)
    assert sv.others_running([*lines[:3], (50, tool), (60, tool)], table + other, me=30) == [50, 60]
    monkeypatch.setattr(sv, "command_lines", lambda: None)  # (the processes could not be looked at)
    assert sv.refuse_beside_running("standin_e2e", table=table, me=30) == sv.REFUSED
    assert "could not be looked at" in capsys.readouterr().err


def test_the_stand_in_run_does_not_start_beside_another_taslation(tmp_path, monkeypatch):
    runs = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sv, "command_lines", lambda: [(4242, WINDOW)])
    monkeypatch.setattr(sv, "processes", lambda: [])
    monkeypatch.setattr(standin_e2e, "run", lambda args: runs.append(args) or 0)
    assert standin_e2e.main(["--out", str(tmp_path / "run")]) == sv.REFUSED and not runs  # (nothing started)
    assert standin_e2e.main(["--out", str(tmp_path / "run"), sv.BESIDE]) == 0 and len(runs) == 1


def test_the_recording_tools_have_the_switch_and_hand_it_to_the_stand_in_run():
    import intro_video
    import promo_video

    assert intro_video.parse(["record", "--out", "x.zip", sv.BESIDE]).beside_a_running_one
    assert not intro_video.parse(["record", "--out", "x.zip"]).beside_a_running_one
    assert sv.BESIDE in intro_video.e2e_argv(intro_video.parse(["record", "--out", "x.zip", sv.BESIDE]), Path("w"))
    assert sv.BESIDE not in intro_video.e2e_argv(intro_video.parse(["record", "--out", "x.zip"]), Path("w"))
    assert promo_video.parse(["record", "--out", "x.zip", sv.BESIDE]).beside_a_running_one


# ---------------------------------------------------------------------------------------------------- the files
def test_the_page_fetches_nothing_from_anywhere():
    html = sv.HTML.read_text(encoding="utf-8")
    assert "http://" not in html and "https://" not in html
    assert not re.search(r"""(src|href)\s*=\s*["'](?!#)""", html), "no resource named in the markup"
    assert "fetch(" not in html and "XMLHttpRequest" not in html and "WebSocket" not in html


def test_page_list_and_control_only_in_the_scratch_folder(tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    picture = tmp_path / "pictures" / "000.jpg"
    picture.parent.mkdir()
    picture.write_bytes(b"not read")
    before = {p for p in tmp_path.rglob("*")}
    listed = sv.write_page_list(scratch, [picture, (picture, "h")])
    control = sv.write_control(scratch, 3, band=54)
    made = {p for p in tmp_path.rglob("*")} - before
    assert made == {listed, control} and listed.parent == scratch.resolve() and control.parent == scratch.resolve()
    text = listed.read_text(encoding="utf-8")
    assert text.startswith("standinPages(") and sv.file_url(picture) in text and '"flip": "h"' in text
    assert control.read_text(encoding="utf-8") == 'standinControl({"go": 3, "band": 54});\n'
    assert picture.read_bytes() == b"not read"  # (named, never copied)
    with pytest.raises(ValueError):
        sv._inside(scratch, "../elsewhere.js")
    url = sv.page_url("t1234", sv.parse_script("g1,n,e"), scratch)
    assert url.startswith(sv.file_url(sv.HTML) + "?") and url.endswith("#s=g1,n,e")
    assert "http" not in url.split("#")[0].replace(sv.file_url(sv.HTML), "")


def test_the_console_line_is_read_and_others_are_not():
    line = '[1:2:1117/120000.1:INFO:CONSOLE:66] "STANDIN ev=draw t=1700000000123.4 step=3 page=4 spread=1 ' \
           'state=soft why=next wait=2", source: file:///x/standin.html (66)'
    said = sv.parse_line(line)
    assert said == {"ev": "draw", "t": "1700000000123.4", "step": "3", "page": "4", "spread": "1", "state": "soft",
                    "why": "next", "wait": "2"}
    assert sv.parse_line("[1:2:INFO:CONSOLE:1] \"something else\"") is None
    assert sv.parse_line('"STANDIN no event here"') is None


def test_the_browser_command_keeps_its_own_profile_and_window():
    cmd = sv.browser_command(Path("C:/b/chrome.exe"), "file:///p.html?token=t1", Path("C:/scratch/profile"),
                             (0, 0, 1300, 900))
    assert cmd[0].endswith("chrome.exe") and cmd[-1] == "--app=file:///p.html?token=t1"
    assert any(a.startswith("--user-data-dir=") and a.endswith("profile") for a in cmd)
    for flag in ("--no-first-run", "--disable-sync", "--disable-background-networking", "--window-size=1300,900"):
        assert flag in cmd
    assert not any(a.startswith("--force-device-scale-factor") for a in cmd)
    scaled = sv.browser_command(Path("C:/b/chrome.exe"), "file:///p.html", Path("C:/scratch/profile"),
                                (0, 0, 1300, 900), 1.5)
    assert "--force-device-scale-factor=1.5" in scaled and scaled[-1] == "--app=file:///p.html"
    assert not any("occlu" in a.lower() for a in cmd)  # (by default it stops drawing under windows, as a browser does)
    covered = sv.browser_command(Path("C:/b/chrome.exe"), "file:///p.html", Path("C:/scratch/profile"),
                                 (0, 0, 1300, 900), draws_covered=True)
    features = [a for a in covered if a.startswith("--disable-features=")]
    assert len(features) == 1 and features[0].endswith(",CalculateNativeWinOcclusion")  # (one list: the last would win)
    assert "--disable-backgrounding-occluded-windows" in covered and covered[-1] == "--app=file:///p.html"


def test_the_browser_never_offers_to_translate_the_page(tmp_path):
    import json

    html = sv.HTML.read_text(encoding="utf-8")
    assert '<html lang="en" translate="no">' in html and '<meta name="google" content="notranslate">' in html
    profile = sv.make_profile(tmp_path / "profile")
    assert json.loads((profile / "Default" / "Preferences").read_text(encoding="utf-8")) == {
        "translate": {"enabled": False}}
    assert sorted(p.name for p in profile.rglob("*")) == ["Default", "Preferences"]  # (nothing else written)
    with pytest.raises(FileExistsError):
        sv.make_profile(profile)  # (a profile is always a new one)


# ---------------------------------------------------------------------------------------------------- the window
def test_the_window_is_found_in_the_tree_started_and_by_its_token():
    windows = [(11, 500), (12, 600), (13, 601), (14, 700)]  # (window, process)
    titles = {11: "Something t9f2c0 of the owner", 12: "Stand-in reader t9f2c0", 13: "Stand-in reader",
              14: "Stand-in reader t9f2c0"}
    asked: list[int] = []

    def title(hwnd: int) -> str:
        asked.append(hwnd)
        return titles[hwnd]

    tree = sv.process_tree(600, [(600, 1), (601, 600), (602, 601), (700, 2), (500, 3)])
    assert tree == {600, 601, 602}
    assert sv.find_window(tree, "t9f2c0", windows, title) == 12
    assert set(asked) == {12, 13}, "no title of a window outside the tree is read"
    asked.clear()
    assert sv.find_window(tree, "t0000", windows, title) is None  # the token missing
    assert sv.find_window({700}, "t9f2c0", [(14, 700), (15, 700)], lambda h: "Stand-in reader t9f2c0") is None
    assert sv.find_window(tree, "t9f2", windows, title) is None  # a token is a word of its own
    assert sv.find_window(tree, "", windows, title) is None
    asked.clear()
    assert sv.find_window({999}, "t9f2c0", windows, title) is None and not asked


def test_the_guard_stops_on_any_other_window_and_stays_stopped():
    guard = sv.SelectionGuard(12)
    assert guard.check(None) == ""
    assert guard.check(SimpleNamespace(hwnd=12)) == ""
    why = guard.check(SimpleNamespace(hwnd=14))
    assert why and "not the stand-in" in why
    assert "Stand-in reader" not in why  # (no title is said)
    assert guard.check(SimpleNamespace(hwnd=12)) == why  # stopped for good
    assert sv.SelectionGuard(12).check(SimpleNamespace()) != ""  # a choice that names no window


# ---------------------------------------------------------------------------------------------------- the frames
def frame(page: int, spread: bool, soft: bool = False, spinner: bool = False, top: int = 31,
          size: tuple[int, int] = (900, 700)) -> Image.Image:
    """A frame as the browser draws the page: its title bar, the band with the code's cells, a light page."""
    image = Image.new("RGB", size, (43, 43, 43))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, size[0], top - 1), fill=(32, 33, 36))
    draw.rectangle((0, top, size[0], top + 53), fill=(58, 61, 65))
    draw.rectangle((150, top + 80, size[0] - 150, size[1] - 40), fill=(240, 240, 240))
    for k, bit in enumerate(sv.cells_of(page, spread, soft, spinner)):
        x, y = sv.CODE_X + k * sv.CELL, top + sv.CODE_Y
        draw.rectangle((x, y, x + sv.CELL - 1, y + sv.CELL - 1), fill=(255, 255, 255) if bit else (0, 0, 0))
    return image


@pytest.mark.parametrize("page,spread,soft,spinner", [(0, True, False, False), (46, True, True, False),
                                                     (53, False, False, True), (511, False, True, True)])
def test_the_band_code_reads_back(page, spread, soft, spinner):
    shown = sv.decode(frame(page, spread, soft, spinner), 31)
    assert shown.known and (shown.page, shown.spread, shown.soft, shown.spinner) == (page, spread, soft, spinner)
    assert shown.state() == ("slide" if spinner and soft else "spinner" if spinner else "soft" if soft else "sharp")


def test_a_black_frame_and_a_frame_without_code():
    assert sv.decode(Image.new("RGB", (900, 700), (0, 0, 0)), 31).state() == "black"
    plain = Image.new("RGB", (900, 700), (200, 200, 200))
    assert sv.decode(plain, 31).state() == "unknown" and sv.decode(plain, 31).screen is None
    broken = frame(8, True)
    ImageDraw.Draw(broken).rectangle((sv.CODE_X + 6 * sv.CELL, 31 + sv.CODE_Y, sv.CODE_X + 7 * sv.CELL - 1,
                                      31 + sv.CODE_Y + sv.CELL - 1), fill=(255, 255, 255))
    assert sv.decode(broken, 31).known is False  # one cell wrong: the check says so
    assert sv.decode(None, 31).state() == "unknown"


def test_a_frame_whose_page_begins_higher_or_lower_than_at_the_start_is_read_where_its_code_is():
    """A maximised browser draws its rows above the page at another height than the window at the start had (the
    tool's *top*): the code is looked for about the start's rows in the first frames of that size, and once found
    there every frame of the size is read there (the middle of the rows that read: the first found reads at the
    cells' edge); a size whose code is never found is given up after TOP_TRIES."""
    notes = standin_e2e.Notes(31, 1.0)
    big = (1920, 1032)
    assert notes.shown(frame(8, True, top=31)).screen == (8, True)  # (the start's size and rows: as ever)
    assert notes.shown(frame(12, True, top=31 - 8, size=big)).screen == (12, True)
    assert notes.tops == {big: 23}  # (rows 20 to 25 read the cells, 25 first)
    assert notes.shown(frame(14, False, top=23, size=big)).screen == (14, False)
    assert notes.shown(frame(16, True, top=31, size=big)).state() == "unknown"  # (that size's rows are 23 now)
    assert notes.shown(frame(8, True, top=31)).screen == (8, True)  # (the others' as before)
    plain, small = Image.new("RGB", (800, 600), (200, 200, 200)), (800, 600)
    for _ in range(standin_e2e.TOP_TRIES + 3):
        assert notes.shown(plain).state() == "unknown"
    assert notes.top_tries[small] == standin_e2e.TOP_TRIES and small not in notes.tops
    far = (1000, 800)  # (a size whose code lies beyond the rows looked at)
    assert notes.shown(frame(3, True, top=31 + standin_e2e.TOP_SEARCH_PX + 5, size=far)).state() == "unknown"
    assert far not in notes.tops and notes.top_tries[far] == 1
    lower = (1100, 800)  # (and one lower than at the start: the middle of its rows too)
    assert notes.shown(frame(5, False, top=31 + 12, size=lower)).screen == (5, False) and notes.tops[lower] == 43


def test_the_view_is_the_one_the_stand_in_says_once_its_window_is_in_place():
    """A browser at another scale starts its window at the size given in its own pixels: the view the tool reads the
    capture by is the size the page said last once the window is in place, else the one it was ready with."""
    ready = {"ev": "ready", "w": "2856", "h": "1446", "vw": "1904", "vh": "964", "dpr": "1.5", "count": "70"}
    events = [(0.0, ready), (0.1, {"ev": "draw", "state": "sharp"})]
    browser = SimpleNamespace(said=lambda since=0: events[since:])
    assert standin_e2e.placed_view(browser, ready, len(events), seconds=0.3, quiet=0.1) == ready  # (no change)
    events.append((0.2, {"ev": "size", "w": "2847", "h": "1485", "vw": "1898", "vh": "990", "dpr": "1.5"}))
    view = standin_e2e.placed_view(browser, ready, 2, seconds=0.5, quiet=0.1)
    assert view["vh"] == "990" and view["w"] == "2847" and view["count"] == "70" and view["ev"] == "ready"
