"""The windows the runner image leaves on the desktop, minimised before a stand-in run (tools/runner_desktop.py), with
no window of this computer's looked at or touched: refused off GitHub's runners and without the tool's switch, the
listed kinds alone, only windows there before the run began, never the run's own or the stand-in browser's, and the
record (class, size, program; no title)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from conftest import WINDOWS_TOOL, windows_part

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import runner_desktop as rd  # noqa: E402
import standin_e2e  # noqa: E402

OWN = 100
TABLE = [(OWN, 1, "python.exe"), (101, OWN, "conhost.exe"), (200, OWN, "chrome.exe"), (201, 200, "chrome.exe"),
         (400, 712, "WindowsTerminal.exe"), (401, 712, "OpenConsole.exe"), (500, 2, "conhost.exe"),
         (600, 3, "SystemPropertiesPerformance.exe"), (700, 4, "hosted-compute-agent"), (800, 5, "explorer.exe"),
         (900, 6, "notepad.exe")]


def _window(hwnd: int, pid: int, kind: str, minimised: bool = False) -> dict:
    image = next(name for p, _q, name in TABLE if p == pid)
    return {"hwnd": hwnd, "pid": pid, "class": kind, "image": image, "size": [1044, 635], "minimised": minimised}


BEFORE = [_window(1, 800, "Shell_TrayWnd"), _window(2, 400, "CASCADIA_HOSTING_WINDOW_CLASS"),
          _window(3, 700, "PseudoConsoleWindow"), _window(4, 600, "#32770"), _window(5, 500, "ConsoleWindowClass"),
          _window(6, 900, "#32770"), _window(7, 101, "ConsoleWindowClass"), _window(8, 201, "Chrome_WidgetWin_1"),
          _window(9, 500, "ConsoleWindowClass", minimised=True), _window(10, 201, "ConsoleWindowClass")]


SHELL = 8000  # the desktop's window, made up


@pytest.fixture
def desktop(monkeypatch):
    """The windows made up (`windows_now`), the minimising counted, the window in front made up and the hand-overs of
    the foreground counted: nothing of this computer's is looked at or touched."""
    state = {"now": list(BEFORE), "minimised": [], "looked": 0, "front": 0, "fronts_read": 0, "shell": SHELL,
             "handed": [], "takes": None, "refuses": set()}

    def now(table=None):
        state["looked"] += 1
        return list(state["now"])

    def minimise(hwnd):
        state["minimised"].append(hwnd)
        return hwnd not in state["refuses"]

    def foreground():
        state["fronts_read"] += 1
        return state["front"]

    def hand_over(hwnd):
        state["handed"].append(hwnd)
        took = state["takes"] is None or hwnd in state["takes"]
        if took:
            state["front"] = hwnd
        return took

    monkeypatch.setattr(rd, "windows_now", now)
    monkeypatch.setattr(rd, "minimise", minimise)
    monkeypatch.setattr(rd, "foreground", foreground)
    monkeypatch.setattr(rd, "shell_window", lambda: state["shell"])
    monkeypatch.setattr(rd, "hand_over", hand_over)
    return state


def test_nothing_is_looked_at_or_touched_off_github_s_runners_or_without_the_switch(monkeypatch, desktop):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    snapshot = rd.before(True)
    assert "not on GitHub's runners" in snapshot["refused"] and "windows" not in snapshot
    assert rd.tidy(snapshot, OWN, {200, 201}, table=TABLE) == {"refused": snapshot["refused"]}
    monkeypatch.setenv("GITHUB_ACTIONS", "false")
    assert rd.before(True)["refused"] and rd.refusal(True)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert rd.before(False) is None and rd.tidy(None, OWN, set(), table=TABLE) is None
    assert rd.refusal(False) == "no --tidy-runner-desktop"
    assert desktop["looked"] == 0 and desktop["minimised"] == []
    # noted on a runner, then the environment no longer says so: nothing is minimised
    snapshot = rd.before(True)
    monkeypatch.delenv("GITHUB_ACTIONS")
    desktop["front"] = 2  # (the terminal in front: the foreground is not even read, let alone given away)
    assert rd.tidy(snapshot, OWN, {200, 201}, standin=8, table=TABLE)["refused"] and desktop["minimised"] == []
    assert rd.give_away({2}, 8) is None and desktop["fronts_read"] == 0 and desktop["handed"] == []
    assert rd.tidied_windows() == frozenset()
    # the tool's switch: off unless given
    assert standin_e2e.parse(["--scenario", "fg"]).tidy_runner_desktop is False
    assert standin_e2e.parse(["--tidy-runner-desktop"]).tidy_runner_desktop is True


def test_on_a_runner_only_the_image_s_windows_from_before_the_run_are_minimised(monkeypatch, desktop):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    snapshot = rd.before(True)
    assert snapshot["refused"] is None and len(snapshot["windows"]) == len(BEFORE)
    # since then: a new terminal window (11), the dialog's handle reused by another program (4), and the stand-in
    # browser's console (10) - TASlation's and the tool's own processes' windows are the run's
    desktop["now"] = [*BEFORE[:3], {**BEFORE[3], "pid": 900, "image": "notepad.exe"}, *BEFORE[4:],
                      _window(11, 400, "CASCADIA_HOSTING_WINDOW_CLASS")]
    record = rd.tidy(snapshot, OWN, {200, 201}, table=TABLE)
    # the terminal (2) and the other console (5); not the taskbar (1), the agent's pseudo console (3), the reused
    # dialog (4), another program's dialog (6), the run's console (7), the browser's windows (8, 10), a console
    # minimised already (9), a terminal that came after the run began (11)
    assert desktop["minimised"] == [2, 5]
    assert record == {"refused": None, "windows_before": len(BEFORE), "minimised": [
        {"class": "CASCADIA_HOSTING_WINDOW_CLASS", "size": [1044, 635], "image": "WindowsTerminal.exe",
         "minimised": True},
        {"class": "ConsoleWindowClass", "size": [1044, 635], "image": "conhost.exe", "minimised": True}]}
    assert "title" not in json.dumps(record)
    # (kept for the run's watch; the window in front none of them: the foreground left as it is, nothing recorded)
    assert rd.tidied_windows() == {2, 5} and desktop["handed"] == []
    # the Performance Options dialog as the image leaves it: minimised too
    desktop["minimised"].clear()
    desktop["now"] = list(BEFORE)
    assert [w["image"] for w in rd.tidy(snapshot, OWN, {200, 201}, table=TABLE)["minimised"]] == [
        "WindowsTerminal.exe", "SystemPropertiesPerformance.exe", "conhost.exe"]
    assert desktop["minimised"] == [2, 4, 5]


def test_a_minimised_window_that_kept_the_foreground_gives_it_to_the_stand_in_or_the_desktop(monkeypatch, desktop):
    """(ci/see-30: the terminal minimised without activation stayed the window in front until TASlation gave the
    viewer the foreground, after the keys' first look) the foreground given away from a window the tidy minimised,
    to the stand-in's window, else the desktop's - never from any other window"""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    snapshot = rd.before(True)
    desktop["front"] = 2  # (the terminal, minimised by the tidy, in front)
    record = rd.tidy(snapshot, OWN, {200, 201}, standin=8, table=TABLE)
    assert desktop["handed"] == [8] and desktop["front"] == 8
    assert record["foreground"] == {"tried": ["standin"], "given_to": "standin"}
    # the stand-in's window would not take it: the desktop's
    desktop.update(front=2, handed=[], takes={SHELL})
    record = rd.tidy(snapshot, OWN, {200, 201}, standin=8, table=TABLE)
    assert desktop["handed"] == [8, SHELL] and record["foreground"] == {"tried": ["standin", "shell"],
                                                                          "given_to": "shell"}
    # no stand-in's window yet: the desktop's at once; no shell either and nothing takes it: told so
    desktop.update(front=5, handed=[], takes=None)
    assert rd.tidy(snapshot, OWN, {200, 201}, table=TABLE)["foreground"] == {"tried": ["shell"], "given_to": "shell"}
    desktop.update(front=2, handed=[], takes=set(), shell=0)
    assert rd.tidy(snapshot, OWN, {200, 201}, standin=8, table=TABLE)["foreground"] == {"tried": ["standin"],
                                                                                          "given_to": None}
    # any other window in front is left as it is: one there before the tidy that is not of the image's kinds (6), a
    # console minimised already before it (9), the run's own console (7), and the terminal it could not minimise
    desktop["shell"] = SHELL
    for front in (6, 9, 7, 2):
        desktop.update(front=front, handed=[], takes=None, refuses={2} if front == 2 else set())
        record = rd.tidy(snapshot, OWN, {200, 201}, standin=8, table=TABLE)
        assert "foreground" not in record and desktop["handed"] == [] and desktop["front"] == front
    assert rd.tidied_windows() == {4, 5}  # (the terminal not minimised: not one of them)


@windows_part(WINDOWS_TOOL)
def test_the_watch_tells_a_tidied_window_in_front_while_minimised_apart_and_takes_no_evidence_of_it(monkeypatch):
    """(`standin_seethrough.SeeWatch._note_front`) a window the tidy minimised, in front and still minimised at the
    look: "tidied", described in ``tidied_fronts``, no evidence; the same window shown again, or any window the tidy
    did not minimise though minimised: "other", described in ``other_fronts``, with the evidence's note"""
    import runner_evidence
    import standin_seethrough as ss

    pids = {2: 401, 3: 501, 5: 501}  # (no multiple of 4: never this process's own id)
    iconic = {2, 3}
    noted: list[tuple[str, str]] = []
    monkeypatch.setattr(ss, "window_pid", lambda hwnd: pids[hwnd])
    monkeypatch.setattr(ss, "_user32", type("U", (), {"IsIconic": staticmethod(lambda hwnd: hwnd in iconic)})())
    monkeypatch.setattr(ss, "describe_front", lambda hwnd, own, browser: {"window": hwnd})
    monkeypatch.setattr(runner_evidence, "note", lambda kind, why, wait=False: noted.append((kind, why)))
    see = ss.SeeWatch(None, 1, lambda image: None, False, None, tidied=[2, 5])
    assert see._note_front(2, 10.0) == "tidied" and see.tidied_fronts == [(10.0, {"window": 2})]
    assert see.other_fronts == [] and noted == []
    assert see._note_front(1, 20.0) == "standin"
    # an unlisted window minimised (3) is another program's as ever
    assert see._note_front(3, 30.0) == "other" and see.other_fronts == [(30.0, {"window": 3})]
    assert [kind for kind, _why in noted] == ["other"]
    # a listed window shown again (5 is one of them, not minimised) is another program's as ever
    assert see._note_front(5, 40.0) == "other" and see.other_fronts[-1] == (40.0, {"window": 5})
    iconic.discard(2)  # (the terminal shown again)
    assert see._note_front(2, 50.0) == "other" and see.other_fronts[-1] == (50.0, {"window": 2})
    assert len(noted) == 3 and see.tidied_fronts == [(10.0, {"window": 2})]
    assert see.front_kinds == [(10.0, "tidied"), (20.0, "standin"), (30.0, "other")]
    # without the tidy (a developer's computer, or no --tidy-runner-desktop) nothing is "tidied"
    iconic.add(2)
    plain = ss.SeeWatch(None, 1, lambda image: None, False, None)
    assert plain._note_front(2, 60.0) == "other" and plain.tidied_fronts == [] and len(noted) == 4


def test_the_run_passes_the_stand_in_to_the_tidy_and_its_windows_to_the_watch():
    import inspect

    source = inspect.getsource(standin_e2e.run_app)
    assert "{pid, *browser.tree}, standin=hwnd)" in source and "tidied = runner_desktop.tidied_windows()" in source
    assert "tidied=tidied" in source  # (handed to the watch; other arguments may follow it)
    assert source.index("runner_desktop.tidy(") < source.index("front_before = ") < source.index("SeeWatch(")


def test_the_kinds_the_image_leaves_are_named_one_by_one():
    assert rd.LEFT_BY_THE_IMAGE == (("CASCADIA_HOSTING_WINDOW_CLASS", None), ("ConsoleWindowClass", None),
                                    ("#32770", "SystemPropertiesPerformance.exe"))
    assert rd.left_by_the_image({"class": "#32770", "image": "systempropertiesperformance.exe"})
    assert not rd.left_by_the_image({"class": "#32770", "image": "notepad.exe"})
    assert not rd.left_by_the_image({"class": "PseudoConsoleWindow", "image": "hosted-compute-agent"})
