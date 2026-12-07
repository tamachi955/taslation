"""The evidence of a runner's screen (tools/runner_evidence.py), with no picture of this computer's screen taken and no
window listed: the captures refused off GitHub's runners and without the tool's switch (both ways, and when the
environment changes after), at most two a run and each kind once, the picture scaled down, and a listing that never
carries a foreign program's window's title."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import WINDOWS_TOOL, windows_part
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import runner_evidence as ev  # noqa: E402
import standin_e2e  # noqa: E402


@pytest.fixture
def grabs(monkeypatch):
    """The desktop's picture made up (2560 x 1440, white) and counted, the listing a line of its own: nothing of this
    computer's screen or windows is looked at; nothing configured after the test."""
    taken: list[int] = []

    def grab():
        taken.append(1)
        return Image.new("RGB", (2560, 1440), "white")

    monkeypatch.setattr(ev, "grab", grab)
    monkeypatch.setattr(ev, "listing", lambda entry, own_pid, browser, table=None, hwnds=None: f"{entry['why']}\n")
    yield taken
    ev.configure(None, 0)


def test_nothing_is_captured_off_github_s_runners_or_without_the_switch(tmp_path, monkeypatch, grabs):
    folder = tmp_path / "evidence"
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)  # (a developer's computer: the switch given all the same)
    assert "not on GitHub's runners" in ev.configure(folder, os.getpid())
    assert not ev.note("other", "a window", wait=True) and not ev.note("covered", "a pane", wait=True)
    assert ev.report() == {"refused": ev.refusal(folder), "most": ev.MOST, "taken": []}
    monkeypatch.setenv("GITHUB_ACTIONS", "false")
    assert ev.configure(folder, os.getpid()) is not None and not ev.note("other", "a window", wait=True)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")  # (a runner without the switch)
    assert ev.configure(None, os.getpid()) == "no --evidence-dir"
    assert not ev.note("other", "a window", wait=True) and ev.report() is None
    assert grabs == [] and not folder.exists()
    # configured on a runner, then the environment no longer says so: nothing either
    assert ev.configure(folder, os.getpid()) is None
    monkeypatch.delenv("GITHUB_ACTIONS")
    assert not ev.note("other", "a window", wait=True) and grabs == [] and not folder.exists()
    # the tool's switch: none unless given
    assert standin_e2e.parse(["--scenario", "fg"]).evidence_dir is None
    assert standin_e2e.parse(["--evidence-dir", str(folder)]).evidence_dir == folder


def test_on_a_runner_with_the_switch_each_kind_is_pictured_once_and_two_at_most(tmp_path, monkeypatch, grabs):
    folder = tmp_path / "evidence"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert ev.configure(folder, os.getpid(), lambda: {1, 2}) is None
    assert ev.note("other", "a window of another process in front", wait=True)
    assert not ev.note("other", "another one", wait=True)  # (each kind once)
    assert ev.note("covered", "the right side pane hidden: covered", wait=True)
    assert not ev.note("a third", "anything", wait=True)  # (two a run at most)
    assert len(grabs) == 2 and ev.MOST == 2
    taken = ev.report()["taken"]
    assert [(e["n"], e["kind"], e["picture"], e["listing"]) for e in taken] == [
        (1, "other", "evidence-1-other.png", "evidence-1-other.txt"),
        (2, "covered", "evidence-2-covered.png", "evidence-2-covered.txt")]
    assert sorted(p.name for p in folder.iterdir()) == ["evidence-1-other.png", "evidence-1-other.txt",
                                                        "evidence-2-covered.png", "evidence-2-covered.txt"]
    with Image.open(folder / "evidence-1-other.png") as shot:
        assert shot.size == (ev.SHOT_WIDTH, 720) and taken[0]["picture_size"] == [ev.SHOT_WIDTH, 720]
    assert (folder / "evidence-2-covered.txt").read_text("utf-8") == "the right side pane hidden: covered\n"
    # a new run starts afresh
    assert ev.configure(folder, os.getpid()) is None and ev.note("other", "a window", wait=True)


@windows_part(WINDOWS_TOOL)
def test_the_listing_never_carries_a_foreign_program_s_window_s_title(monkeypatch):
    """(`listing`: the windows as `standin_seethrough.describe_front` describes them, the title asked only of a window
    of a process the run started; the command line only of console hosts, shells and the run's own processes)"""
    import standin_seethrough as ss

    own = 100
    table = [(own, 1, "python.exe"), (200, own, "llama-server.exe"), (300, own, "chrome.exe"),
             (400, 2, "WindowsTerminal.exe"), (401, 400, "OpenConsole.exe"), (500, 2, "explorer.exe"),
             (600, 2, "secret-app.exe")]
    windows = {11: 400, 12: 200, 13: 500, 14: 300, 15: 600, 16: own}
    titles = {11: "Administrator: C:\\Windows\\system32\\cmd.exe", 12: "engine title", 13: "Program Manager",
              14: "the stand-in", 15: "a person's private document", 16: "TASlation"}
    asked: list[int] = []
    monkeypatch.setattr(ss, "window_pid", lambda hwnd: windows[hwnd])
    monkeypatch.setattr(ss, "_class_of", lambda hwnd: f"Class{hwnd}")
    monkeypatch.setattr(ss, "_size_of", lambda hwnd: [800, 600])
    monkeypatch.setattr(ss, "_title_of", lambda hwnd: asked.append(hwnd) or titles[hwnd])
    monkeypatch.setattr(ss, "_user32", SimpleNamespace(IsWindowVisible=lambda hwnd: True))
    monkeypatch.setattr(ev, "_rect", lambda hwnd: [10 * hwnd, 0, 800, 600])
    monkeypatch.setattr(ev, "_user32", SimpleNamespace(IsIconic=lambda hwnd: False,
                                                       GetSystemMetrics=lambda i: {78: 1024, 79: 768}.get(i, 0)))
    monkeypatch.setattr(ev, "_cloaked", lambda hwnd: hwnd == 13)
    monkeypatch.setattr(ev, "started_at", lambda pid: "2026-12-02 10:00:00.000")
    read: list[int] = []
    monkeypatch.setattr(ev, "command_line", lambda pid: (read.append(pid) or f"cmd of {pid}", None))
    text = ev.listing({"n": 1, "kind": "other", "why": "a window", "picture_size": [1280, 720]}, own, {300}, table,
                      hwnds=[11, 12, 13, 14, 15, 16])
    assert asked == [12, 14]  # (the engine's and the stand-in browser's: processes the run started)
    assert "engine title" in text and "the stand-in" in text
    for foreign in (11, 13, 15, 16):
        assert titles[foreign] not in text
    assert "Class11 at 110,0 800x600 WindowsTerminal.exe pid 400 (foreign)" in text
    assert "Class13 at 130,0 800x600 cloaked explorer.exe pid 500 (foreign)" in text
    assert "Class16 at 160,0 800x600 python.exe pid 100 (own)" in text
    # command lines: the console host and shell (WindowsTerminal, OpenConsole) and the run's own processes alone
    assert sorted(read) == [own, 200, 300, 400, 401]
    assert "cmd of 600" not in text and "cmd of 500" not in text and "'cmd of 400'" in text
    assert text.index("Class11") < text.index("Class12") < text.index("Class16")  # (in z-order, the top first)


@windows_part(WINDOWS_TOOL)
def test_a_command_line_is_read_without_starting_a_program():
    """(`command_line`: NtQueryInformationProcess on this test's own process; nothing else is asked)"""
    command, why = ev.command_line(os.getpid())
    assert why is None and command and "python" in command.lower()
    assert ev.command_line(0)[0] is None  # (no such process: said, not raised)
