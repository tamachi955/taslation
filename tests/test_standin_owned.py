"""The processes a tool's browser close may end (tools/standin_viewer `OwnedTree`), with the calls of Windows stood
in (`Procs`): nothing of this computer is looked at, no process is opened or ended. Only a process proven the
browser's - held open from the time it was found under a held parent, made after that parent and before the list,
running the program the list names, in the tool's session - is ended, through the handle held, and only while it
still runs the browser's program in the tool's session with the creation time it had; a desktop process whose
parent's old number the browser was given (winlogon.exe), a number given again between the list and the opening, a
process of another session, one that cannot be opened, one gone meanwhile are never ended, and the numbers of the
former list (the tree by parent numbers alone) are said, never ended. The stand-in browser's close and the headless
check's close go through it, and say each process as the probe's line or, without it, what was left alone."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import standin_viewer as sv  # noqa: E402

TOOL = 4242  # the tool's own process (its session: 1)


class Procs:
    """Windows' processes stood in: *table* of (pid, parent, program, created, session); `now` the list's time. A
    handle is ("h", pid, serial); what was opened, closed and ended is kept."""

    def __init__(self, rows, now=10_000):
        self.rows = {pid: {"parent": parent, "image": image, "created": created, "session": session, "running": True}
                     for pid, parent, image, created, session in rows}
        self.time = now
        self.opened: list[tuple[int, bool]] = []
        self.closed: list[tuple] = []
        self.ended: list[int] = []
        self.refuse: set[int] = set()
        self.serial = 0
        self.after_list = None  # (called once the list is taken: a change between the list and the opening)

    def now(self):
        return self.time

    def snapshot(self):
        out = [(pid, r["parent"], r["image"]) for pid, r in self.rows.items() if r["running"]]
        if self.after_list is not None:
            self.after_list(self)
            self.after_list = None
        return out

    def open(self, pid, terminate=False):
        self.opened.append((pid, terminate))
        if pid in self.refuse or pid not in self.rows:
            return None
        self.serial += 1
        return ("h", pid, self.serial, self.rows[pid]["created"])

    def created(self, handle):
        row = self.rows.get(handle[1])
        return handle[3] if row is not None else None

    def image(self, handle):
        return self.rows[handle[1]]["image"]

    def session(self, pid):
        if pid == TOOL:
            return 1
        row = self.rows.get(pid)
        return row["session"] if row is not None else None

    def running(self, handle):
        row = self.rows.get(handle[1])
        return bool(row and row["running"] and row["created"] == handle[3])

    def wait(self, handle, ms):
        return not self.running(handle)

    def terminate(self, handle):
        assert self.running(handle), "a process ended through a handle of another"
        self.ended.append(handle[1])
        self.rows[handle[1]]["running"] = False
        return True

    def close(self, handle):
        self.closed.append(handle)


@pytest.fixture
def told(monkeypatch):
    """Each process a close looked at, as the probe would hear it."""
    heard: list[dict] = []
    monkeypatch.setattr(sv, "CLOSE_SAID", heard.append)
    monkeypatch.setattr(sv.os, "getpid", lambda: TOOL)
    return heard


def test_only_the_browser_s_own_processes_are_ended_through_the_handles_held(told):
    procs = Procs([(50, TOOL, "chrome.exe", 1000, 1), (51, 50, "chrome.exe", 1100, 1), (52, 50, "chrome.exe", 1200, 1),
                   (53, 51, "chrome.exe", 1300, 1),
                   # winlogon.exe: its smss.exe ended long ago and had the number the browser has now
                   (600, 50, "winlogon.exe", 10, 1), (601, 600, "fontdrvhost.exe", 20, 1),
                   # a process of another session under the browser's number, and one this tool cannot open
                   (700, 50, "chrome.exe", 1400, 0), (701, 50, "chrome.exe", 1500, 1),
                   # a helper of another program the browser started (left alone: not the browser's program)
                   (702, 52, "notification_helper.exe", 1600, 1)])
    procs.refuse.add(701)
    tree = sv.OwnedTree(50, Path("C:/b/chrome.exe"), procs)
    facts = tree.end(legacy={50, 51, 52, 53, 600, 601, 700, 701, 702, 7460})
    assert procs.ended == [51, 52, 53, 50]  # (those under the browser first, the browser last)
    by_pid = {f["pid"]: f for f in facts}
    assert by_pid[51]["result"] == "ended" and by_pid[51]["created_matched"] is True and by_pid[51]["held"] is True
    assert by_pid[702]["result"] == "left alone: not the browser's program" and by_pid[702]["held"] is True
    winlogon = by_pid[600]
    assert winlogon["held"] is False and winlogon["made"] == "before the browser"
    assert winlogon["result"].startswith("left alone: made before the process its list names as its parent")
    assert winlogon["old_close_would_end"] is True
    assert by_pid[601]["result"] == "left alone: not proven the browser's"  # (its parent is not held either)
    assert by_pid[700]["result"] == "left alone: in another session"
    assert by_pid[701]["result"] == "left alone: not opened"
    assert by_pid[7460]["result"] == "gone" and by_pid[7460]["image"] == ""
    assert told == facts
    # (the right to end asked for only of those ended, at their ending; every other process only looked at)
    assert {pid for pid, terminate in procs.opened if terminate} == {50, 51, 52, 53}
    assert sv.tally(facts) == {"processes_ended": 4, "processes_already_ended": 0, "processes_left_alone": 5,
                               "old_list_gone": 1}
    handles = [h.handle for h in tree.held.values()]
    assert sorted(h[1] for h in handles) == [50, 51, 52, 53, 702]
    tree.release()
    assert all(h in procs.closed for h in handles) and tree.held == {}


def test_a_number_given_again_between_the_list_and_the_ending_is_never_ended(told):
    """(on the runners the former close tried, every time, a number whose process had ended between its list and its
    ending) A process gone after it was held is "already ended"; one made after the list under that number is not
    taken; a held one whose creation time is not the one it had is left alone."""
    procs = Procs([(50, TOOL, "chrome.exe", 1000, 1), (51, 50, "chrome.exe", 1100, 1), (52, 50, "chrome.exe", 1200, 1)])

    def reused(p):  # (52 ended after the list; its number given to a process of the desktop, made after the list)
        p.rows[52] = {"parent": 50, "image": "chrome.exe", "created": 20_000, "session": 1, "running": True}

    procs.after_list = reused
    tree = sv.OwnedTree(50, "chrome.exe", procs)
    procs.rows[50]["running"] = False  # (the browser itself closed by its window)
    facts = tree.end()
    by_pid = {f["pid"]: f for f in facts}
    assert 52 not in tree.held and procs.ended == [51]
    assert by_pid[50]["result"] == "already ended"
    assert all(f["pid"] != 52 for f in facts)  # (not held, not of the former list: nothing to say of it)
    # a held process whose creation time reads otherwise at the ending (never ended)
    procs2 = Procs([(50, TOOL, "chrome.exe", 1000, 1), (51, 50, "chrome.exe", 1100, 1)])
    tree2 = sv.OwnedTree(50, "chrome.exe", procs2)
    tree2.grow()
    procs2.created = lambda handle: 1 if handle[1] == 51 else handle[3]
    facts2 = {f["pid"]: f for f in tree2.end()}
    assert facts2[51]["created_matched"] is False and facts2[51]["result"].startswith("left alone: its creation time")
    assert procs2.ended == [50]


def test_a_process_made_after_the_list_or_running_another_program_than_listed_is_not_taken(told):
    procs = Procs([(50, TOOL, "chrome.exe", 1000, 1), (51, 50, "chrome.exe", 12_000, 1),
                   (52, 50, "chrome.exe", 1200, 1)], now=10_000)
    procs.image = lambda handle: "cmd.exe" if handle[1] == 52 else procs.rows[handle[1]]["image"]
    tree = sv.OwnedTree(50, "chrome.exe", procs)
    tree.grow()
    assert set(tree.held) == {50}
    assert tree.refused == {51: "made after the list was taken (a number given again)",
                            52: "not the program the list names"}


def test_a_test_s_own_script_tree_ends_whatever_its_programs_and_still_nothing_else(told):
    """(tests/test_update_now_run.py's timeout: a script of cmd.exe, PowerShell and Python) *any_program*: every
    process proven the script's is ended, the desktop's process under its parent's old number is not."""
    procs = Procs([(50, TOOL, "cmd.exe", 1000, 1), (51, 50, "powershell.exe", 1100, 1),
                   (52, 51, "python.exe", 1200, 1), (600, 50, "explorer.exe", 10, 1)])
    facts = sv.OwnedTree(50, "cmd.exe", procs, any_program=True).end(legacy={600})
    assert procs.ended == [51, 52, 50] and next(f for f in facts if f["pid"] == 600)["result"].startswith("left alone")
    # (without it - the browser's close -: the browser's program alone)
    tree =sv.OwnedTree(50, "chrome.exe", Procs([(50, TOOL, "chrome.exe", 1000, 1), (51, 50, "cmd.exe", 1100, 1)]))
    assert [f["result"] for f in tree.end()] == ["left alone: not the browser's program", "ended"]


def test_a_browser_that_could_not_be_held_has_nothing_ended_through_the_register(told):
    procs = Procs([(51, 50, "chrome.exe", 1100, 1)])  # (50 gone before it could be opened)
    tree = sv.OwnedTree(50, "chrome.exe", procs)
    assert tree.held == {} and tree.grow() == set() and tree.refused == {50: "not opened"}
    facts = tree.end(legacy={51})
    assert procs.ended == [] and facts[0]["result"] == "left alone: not proven the browser's"


def test_without_the_probe_only_what_was_left_alone_is_printed(monkeypatch, capsys):
    monkeypatch.setattr(sv, "CLOSE_SAID", None)
    sv.close_told({"pid": 51, "image": "chrome.exe", "session": 1, "result": "ended"})
    sv.close_told({"pid": 7460, "image": "", "session": None, "result": "gone"})
    sv.close_told({"pid": 600, "image": "winlogon.exe", "session": 1, "result": "left alone: not proven the "
                                                                                 "browser's"})
    assert capsys.readouterr().out == ("stand-in browser: process 600 winlogon.exe (session 1): left alone: not "
                                       "proven the browser's\n")
    monkeypatch.setattr(sv, "CLOSE_SAID", lambda facts: 1 / 0)  # (a tool's own way of saying it that fails)
    sv.close_told({"pid": 1, "result": "ended"})  # (the close goes on)


def test_the_stand_in_browser_s_close_ends_through_its_register_and_says_the_former_list(told, monkeypatch, tmp_path):
    procs = Procs([(50, TOOL, "chrome.exe", 1000, 1), (51, 50, "chrome.exe", 1100, 1),
                   (600, 50, "winlogon.exe", 10, 1)])
    browser = object.__new__(sv.StandinBrowser)
    browser.profile = tmp_path / "profile"
    browser.profile.mkdir()
    browser.hwnd, browser.more_browsers, browser._locked = None, [], False
    browser.proc = SimpleNamespace(pid=50, poll=lambda: None if procs.rows[50]["running"] else 1, wait=lambda s: 0,
                                   kill=lambda: pytest.fail("killed"))
    browser.tree = {50, 51, 600}
    browser.owned = sv.OwnedTree(50, "chrome.exe", procs)
    # (the former list, the tree by parent numbers, from the stood-in processes: `process_tree` reads `processes`)
    monkeypatch.setattr(sv, "processes", lambda: [(pid, r["parent"]) for pid, r in procs.rows.items() if r["running"]])
    out = browser.close()
    assert procs.ended == [51, 50] and out["processes_ended"] == 2 and out["processes_left_alone"] == 1
    assert out["processes_left"] == 0 and out["profile_deleted"] is True and browser.owned.held == {}
    winlogon = next(f for f in told if f["pid"] == 600)
    assert winlogon["old_list"] is True and winlogon["old_close_would_end"] is True


def test_the_headless_check_s_close_ends_through_the_register_too(told, monkeypatch, tmp_path):
    import standin_selfcheck

    procs = Procs([(50, TOOL, "chrome.exe", 1000, 1), (51, 50, "chrome.exe", 1100, 1),
                   (600, 50, "explorer.exe", 10, 1)])
    headless = object.__new__(standin_selfcheck.Headless)
    headless.profile = tmp_path / "profile"
    headless.profile.mkdir()
    headless.browser_ws = "ws://127.0.0.1:9/x"
    headless.proc = SimpleNamespace(pid=50, poll=lambda: None if procs.rows[50]["running"] else 1, wait=lambda s: 0,
                                    kill=lambda: pytest.fail("killed"))
    headless.owned = sv.OwnedTree(50, "chrome.exe", procs)

    def no_socket(*_a, **_k):
        raise OSError("no socket in a test")

    monkeypatch.setattr(standin_selfcheck, "Socket", no_socket)
    monkeypatch.setattr(sv, "processes", lambda: [(pid, r["parent"]) for pid, r in procs.rows.items() if r["running"]])
    monkeypatch.setattr(standin_selfcheck.sys, "platform", "win32")
    out = headless.close()
    assert procs.ended == [51, 50] and out["processes_ended"] == 2 and out["processes_left_alone"] == 1
    assert procs.rows[600]["running"] and headless.owned.held == {} and out["profile_deleted"] is True
