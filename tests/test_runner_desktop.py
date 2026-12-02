"""The windows the runner image leaves on the desktop, minimised before a stand-in run (tools/runner_desktop.py), with
no window of this computer's looked at or touched: refused off GitHub's runners and without the tool's switch, the
listed kinds alone, only windows there before the run began, never the run's own or the stand-in browser's, and the
record (class, size, program; no title)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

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


@pytest.fixture
def desktop(monkeypatch):
    """The windows made up (`windows_now`), the minimising counted: nothing of this computer's is looked at."""
    state = {"now": list(BEFORE), "minimised": [], "looked": 0}

    def now(table=None):
        state["looked"] += 1
        return list(state["now"])

    def minimise(hwnd):
        state["minimised"].append(hwnd)
        return True

    monkeypatch.setattr(rd, "windows_now", now)
    monkeypatch.setattr(rd, "minimise", minimise)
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
    assert rd.tidy(snapshot, OWN, {200, 201}, table=TABLE)["refused"] and desktop["minimised"] == []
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
    # the Performance Options dialog as the image leaves it: minimised too
    desktop["minimised"].clear()
    desktop["now"] = list(BEFORE)
    assert [w["image"] for w in rd.tidy(snapshot, OWN, {200, 201}, table=TABLE)["minimised"]] == [
        "WindowsTerminal.exe", "SystemPropertiesPerformance.exe", "conhost.exe"]
    assert desktop["minimised"] == [2, 4, 5]


def test_the_kinds_the_image_leaves_are_named_one_by_one():
    assert rd.LEFT_BY_THE_IMAGE == (("CASCADIA_HOSTING_WINDOW_CLASS", None), ("ConsoleWindowClass", None),
                                    ("#32770", "SystemPropertiesPerformance.exe"))
    assert rd.left_by_the_image({"class": "#32770", "image": "systempropertiesperformance.exe"})
    assert not rd.left_by_the_image({"class": "#32770", "image": "notepad.exe"})
    assert not rd.left_by_the_image({"class": "PseudoConsoleWindow", "image": "hosted-compute-agent"})
