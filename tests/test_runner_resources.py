"""The session's resources measured on GitHub's runners (tools/runner_resources.py), with nothing of this computer
looked at and no program started: the probes refused off the runners and without the tool's switch, the lines a probe
prints (its starts, the groups' USER/GDI objects and handles, the windows, the session), the window classes and
processes that changed, the table of changes, the event logs' entries read out of ReadEventLogW's records, the groups
of the run's processes, the whole probe and the event logs printed when a start failed, and the stand-in tool's
driver holding the next segment for a probe only between segments and only with the probes on."""

from __future__ import annotations

import itertools
import struct
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import runner_resources as rr  # noqa: E402
import standin_e2e  # noqa: E402


@pytest.fixture
def written(monkeypatch):
    """The probes on as on a runner, every look and start of a program made up (nothing of this computer read,
    nothing started), the lines written kept; nothing configured after the test."""
    lines: list[str] = []
    probes = itertools.count()
    monkeypatch.setattr(rr, "refusal", lambda asked, env=None, platform=None: None if asked else "no switch")
    monkeypatch.setattr(rr, "look", lambda own_pid, browser: _looked(3 * next(probes)))
    monkeypatch.setattr(rr, "spawn_test", lambda argv, timeout=rr.SPAWN_TIMEOUT_S: {"code": 0, "ms": 40})
    monkeypatch.setattr(rr, "read_events", lambda log, since, after=0: ([], after, None))
    assert rr.configure(True, 4242, browser=lambda: {7, 8}, write=lines.append, at_exit=False) is None
    yield lines
    rr.configure(False, 0, at_exit=False)


def _looked(k: int, user: int = 500, top: int = 300) -> dict:
    """A made-up look: USER objects and top-level windows grow with *k*."""
    return {"errors": {},
            "gui": {"tool": {"n": 1, "unopened": 0, "user": user + k, "gdi": 200, "user_peak": 600, "gdi_peak": 250,
                             "handles": 900, "user_max": user + k, "gdi_max": 200},
                    "children": {"n": 0, "unopened": 0, "user": 0, "gdi": 0, "user_peak": 0, "gdi_peak": 0,
                                 "handles": 0, "user_max": 0, "gdi_max": 0},
                    "engine": {"n": 0, "unopened": 0, "user": 0, "gdi": 0, "user_peak": 0, "gdi_peak": 0,
                               "handles": 0, "user_max": 0, "gdi_max": 0},
                    "browser": {"n": 6, "unopened": 0, "user": 300, "gdi": 150, "user_peak": 320, "gdi_peak": 160,
                                "handles": 4000, "user_max": 120, "gdi_max": 80},
                    "session": {"n": 80, "unopened": 3, "user": 5000, "gdi": 4000, "user_peak": 5100,
                                "gdi_peak": 4100, "handles": 60000, "user_max": 900, "gdi_max": 700},
                    "global": {"user": 5200 + k, "gdi": 4100, "user_peak": 5400, "gdi_peak": 4300}},
            "windows": {"top": top + k, "visible": 40, "message": 70, "ours_top": 20 + k, "ours_message": 9,
                        "classes": {"python.exe/TkTopLevel": 3 + k, "msedge.exe/Chrome_WidgetWin_1": 5}},
            "system": {"processes": 80, "commit_free_mb": 9000, "commit_mb": 20000, "phys_free_mb": 8000,
                       "shutting_down": 0, "winsta": "WinSta0", "desktop": "Default", "input_desktop": "Default",
                       "session": 1},
            "procs": {10: "python.exe", 11: "conhost.exe", 12 + k: "msedge.exe"}}


# ---------------------------------------------------------------------------------------------------- the gate
def test_nothing_is_looked_at_off_github_s_runners_on_another_system_or_without_the_switch(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert rr.refusal(False, {"GITHUB_ACTIONS": "true"}, "win32") == "no --resource-probe"
    assert "not on GitHub's runners" in rr.refusal(True, {}, "win32")
    assert "not on GitHub's runners" in rr.refusal(True, {"GITHUB_ACTIONS": "false"}, "win32")
    assert rr.refusal(True, {"GITHUB_ACTIONS": "true"}, "linux") == "not on Windows"
    assert rr.refusal(True, {"GITHUB_ACTIONS": "true"}, "win32") is None
    # configured on a developer's computer (the switch given all the same): every call does nothing
    assert rr.configure(True, 1, write=lambda text: pytest.fail(text), at_exit=False) is not None
    looked = []
    monkeypatch.setattr(rr, "look", lambda *a: looked.append(a))
    monkeypatch.setattr(rr, "spawn_test", lambda *a, **k: looked.append(a))
    assert not rr.on() and rr.take("start") is None and not rr.start("r1") and not rr.busy()
    rr.close_said({"pid": 5, "image": "chrome.exe", "held": True, "result": "ended"})  # (nothing written: off)
    assert looked == []
    assert rr.summary()["probes"] == 0 and rr.summary()["refused"]
    rr.configure(False, 0, at_exit=False)
    assert rr.summary() is None
    # the tool's switch: none unless given
    assert standin_e2e.parse(["--scenario", "resize"]).resource_probe is False
    assert standin_e2e.parse(["--resource-probe"]).resource_probe is True


# ---------------------------------------------------------------------------------------------------- the lines
def test_a_probe_prints_one_line_its_classes_and_processes_and_a_table_of_changes_at_the_end(written):
    first = rr.take("start")
    second = rr.take("r1")
    assert first["n"] == 1 and second["n"] == 2 and second["spawn"] == {"cmd": {"code": 0, "ms": 40},
                                                                       "py": {"code": 0, "ms": 40}}
    head = written[0]
    assert head.startswith("resources: #1 start +") and " | starts cmd 0 40ms, py 0 40ms | " in head
    assert "USER/GDI/handles tool 500/200/900 (peak 600/250) children - engine - browser 6: 300/150/4000 max " \
           "120/80" in head
    assert "session 80: 5000/4000/60000 (3 not opened), global 5200/4100 (peak 5400/4300)" in head
    assert "windows top 300 (visible 40) message 70; ours top 20 message 9" in head
    assert "processes 80, commit free 9000 of 20000 MB, physical free 8000 MB" in head
    assert "shutting down 0, WinSta0\\Default, input Default, session 1" in head and "look " in head
    assert written[1] == "resources: #1 classes msedge.exe/Chrome_WidgetWin_1=5 python.exe/TkTopLevel=3"
    # the second probe: the classes that changed, the processes that came and went
    later = [w for w in written if w.startswith("resources: #2")]
    assert later[1] == "resources: #2 classes changed python.exe/TkTopLevel +3 (=6)"
    assert later[2] == "resources: #2 processes gone: msedge.exe; came: msedge.exe"
    assert all(len(w.splitlines()) == 1 for w in written)
    rr.finish()
    table = written[-4:]
    assert table[0].startswith("resources: changes from probe to probe")
    assert table[1].split()[1:4] == ["probe", "toolU", "toolG"]
    assert table[2].split()[1:5] == ["#1", "start", "500", "200"]
    assert table[3].split()[1:5] == ["#2", "r1", "+3", "+0"]
    assert rr.summary() == {"refused": None, "probes": 2, "starts_failed": [], "browser_close": []}


def test_a_failed_start_prints_the_whole_probe_and_the_event_logs_and_the_run_goes_on(written, monkeypatch):
    starts = iter([{"code": 0, "ms": 35}, {"code": 0xC0000142, "ms": 20}])
    monkeypatch.setattr(rr, "spawn_test", lambda argv, timeout=rr.SPAWN_TIMEOUT_S: next(starts))
    read = []

    def events(log, since, after=0):
        read.append((log, after))
        if log == "System":
            return ([{"log": "System", "time": "17:22:49", "source": "Application Popup", "id": 26,
                      "type": "information", "record": 99,
                      "strings": ["pwsh.exe - Application Error", "The application was unable to start correctly "
                                  "(0xc0000142)." + " x" * 400]}], 99, None)
        return [], 0, "not opened (error 5)"

    monkeypatch.setattr(rr, "read_events", events)
    record = rr.take("browser closed")
    assert rr.failed_starts(record) == ["py"]
    assert written[0].split(" | ")[1] == "starts cmd 0 35ms, py 0xC0000142 20ms"
    full = next(w for w in written if " full " in w)
    assert full.startswith("resources: #1 full {") and '"procs_by_program"' in full and '"10"' not in full
    assert "resources: event log System: 1 entries since " in "\n".join(written)
    popup = next(w for w in written if "Application Popup" in w)
    assert popup.startswith("resources: event System 17:22:49 Application Popup id 26 (information): pwsh.exe - ")
    assert len(popup.split("): ", 1)[1]) == rr.EVENT_TEXT
    assert any(w.endswith("; not opened (error 5)") for w in written)
    assert read == [("System", 0), ("Application", 0)]
    # a later failing probe reads only what came since
    starts = iter([{"error": "timeout", "ms": 10000}, {"error": "OSError 1455", "ms": 3}])
    rr.take("exit")
    assert read[-2:] == [("System", 99), ("Application", 0)]
    assert rr.summary()["starts_failed"] == ["browser closed", "exit"]


def test_exit_codes_are_said_as_windows_names_them():
    assert rr._code(0) == "0" and rr._code(1) == "1" and rr._code(3) == "3"
    assert rr._code(-1073741502) == "0xC0000142" == rr._code(3221225794)
    assert rr.failed_starts({"spawn": {"cmd": {"code": 0}, "py": {"error": "timeout"}}}) == ["py"]
    assert rr.failed_starts({}) == []
    assert "starts not tried" in rr.line({"n": 1, "label": "x", "t_s": 0.0})


def test_the_table_of_changes_says_where_a_probe_could_not_tell():
    a, b = _looked(0), _looked(5)
    del b["gui"]
    rows = rr.deltas([{"n": 1, "label": "start", **a}, {"n": 2, "label": "r1", **b}])
    cells = rows[3].split()
    assert cells[1:3] == ["#2", "r1"] and cells[3] == "?" and cells[-5:] == ["+5", "+0", "+5", "+0", "+0"]
    assert rr.deltas([]) == []


# ---------------------------------------------------------------------------------------------------- the pure parts
def _record(number: int, generated: int, event_id: int, source: str, strings: list[str]) -> bytes:
    """An EVENTLOGRECORD as ReadEventLogW writes it: the header, the source's and the computer's names, the strings."""
    names = (source + "\0" + "RUNNER" + "\0").encode("utf-16-le")
    texts = "".join(s + "\0" for s in strings).encode("utf-16-le")
    string_offset = rr.EVENT_HEADER.size + len(names)
    length = string_offset + len(texts) + 4
    length += -length % 4
    head = rr.EVENT_HEADER.pack(length, 0x654C664C, number, generated, generated, 0x80000000 | event_id, 1,
                                len(strings), 0, 0, 0, string_offset, 0, 0, 0, 0)
    body = head + names + texts
    return body + b"\0" * (length - len(body))


def test_event_records_are_read_newest_first_until_an_older_or_already_seen_one():
    now = 1_800_000_000
    buffer = (_record(12, now, 243, "Win32k", ["A desktop heap allocation failed."])
              + _record(11, now - 60, 26, "Application Popup", ["node.exe", "unable to start (0xc0000142)"])
              + _record(10, now - 900, 7036, "Service Control Manager", ["old"]))
    found, done = rr.parse_events(buffer, len(buffer), since=now - 300)
    assert done and [(e["record"], e["id"], e["source"]) for e in found] == [(12, 243, "Win32k"),
                                                                           (11, 26, "Application Popup")]
    assert found[1]["strings"] == ["node.exe", "unable to start (0xc0000142)"] and found[0]["type"] == "error"
    found, done = rr.parse_events(buffer, len(buffer), since=now - 300, after_record=11)
    assert done and [e["record"] for e in found] == [12]
    found, done = rr.parse_events(buffer[:len(buffer) - 8], len(buffer) - 8, since=0)
    assert not done and [e["record"] for e in found] == [12, 11]  # (a record cut short is left for the next read)
    assert struct.calcsize("<6I4H6I") == rr.EVENT_HEADER.size == 56


def test_the_run_s_processes_are_grouped_and_added_up():
    table = [(4242, 1, "python.exe"), (7, 4242, "msedge.exe"), (8, 7, "msedge.exe"), (9, 8, "msedge.exe"),
             (20, 4242, "llama-server.exe"), (21, 20, "conhost.exe"), (30, 4242, "cmd.exe"), (99, 1, "explorer.exe"),
             (55, 1, "msedge.exe")]
    groups = rr.groups_of(4242, {7, 55, 1234}, table)
    assert groups == {4242: "tool", 7: "browser", 8: "browser", 9: "browser", 55: "browser", 20: "engine",
                      21: "children", 30: "children"}
    total = rr.add_up([{"user": 5, "gdi": 2, "user_peak": 6, "gdi_peak": 3, "handles": 50},
                       None, {"user": 9, "gdi": 1, "user_peak": 9, "gdi_peak": 1, "handles": 10}])
    assert total == {"n": 3, "unopened": 1, "user": 14, "gdi": 3, "user_peak": 15, "gdi_peak": 4, "handles": 60,
                     "user_max": 9, "gdi_max": 2}
    assert rr.add_up([]) == {"n": 0, "unopened": 0, "user": 0, "gdi": 0, "user_peak": 0, "gdi_peak": 0,
                             "handles": 0, "user_max": 0, "gdi_max": 0}


def test_a_desktop_process_whose_parent_s_number_the_run_was_given_is_not_counted_the_run_s():
    """(winlogon.exe's parent, smss.exe, ended at the session's start: its number may be the browser's now) With the
    creation times a process is under its listed parent only when it was made after it."""
    table = [(4242, 1, "python.exe"), (7, 4242, "chrome.exe"), (8, 7, "chrome.exe"), (600, 7, "winlogon.exe"),
             (601, 600, "fontdrvhost.exe"), (20, 4242, "llama-server.exe"), (602, 4242, "explorer.exe")]
    created = {4242: 1000, 7: 1100, 8: 1200, 600: 10, 601: 20, 20: 1300, 602: 30}
    assert rr.groups_of(4242, {7}, table, created) == {4242: "tool", 7: "browser", 8: "browser", 20: "engine"}
    assert set(rr.groups_of(4242, {7}, table)) == {4242, 7, 8, 600, 601, 20, 602}  # (by numbers alone: taken in)
    created[8] = None  # (a process that could not be opened: not counted)
    assert 8 not in rr.groups_of(4242, {7}, table, created)


def test_the_last_probe_names_the_session_s_own_processes_gone_since_the_start(written, monkeypatch):
    looks = iter([{"watched": {600: ["winlogon.exe", 10], 700: ["dwm.exe", 11], 800: ["sihost.exe", 12]}},
                  {"watched": {600: ["winlogon.exe", 10], 700: ["dwm.exe", 11], 800: ["sihost.exe", 12]}},
                  {"watched": {600: ["winlogon.exe", 10], 700: ["dwm.exe", 99], 801: ["sihost.exe", 13]}}])
    monkeypatch.setattr(rr, "look", lambda own_pid, browser: {"errors": {}, **next(looks)})
    rr.take("start")
    rr.take("r1")
    assert not any("gone since the start" in w for w in written)  # (the "exit" probe alone says it)
    rr.take("exit")
    assert written[-1] == "resources: #3 processes gone since the start: sihost.exe 800, dwm.exe 700"
    assert rr.gone_since({600: ["winlogon.exe", 10]}, {600: ["winlogon.exe", 10]}) == []
    assert rr.gone_since({600: ["winlogon.exe", 10]}, {600: ["chrome.exe", 10]}) == ["winlogon.exe 600"]
    assert rr.watched_line({"n": 9, "watched": {}}, {}).endswith("none of the 0 of winlogon.exe, sihost.exe, "
                                                                 "csrss.exe, explorer.exe, dwm.exe, fontdrvhost.exe, "
                                                                 "ctfmon.exe there then")
    assert "not known" in rr.watched_line({"n": 9}, None)
    assert '"watched"' not in rr.full_line({"n": 1, "watched": {600: ["winlogon.exe", 10]}})


def test_the_starts_of_a_probe_show_no_window():
    tests = rr.spawn_tests()
    assert tests["cmd"][1:] == ["/c", "exit 0"] and tests["py"][1:] == ["-I", "-c", rr.PY_CODE]
    assert rr.CREATE_NO_WINDOW == 0x08000000 and "GetDesktopWindow" in rr.PY_CODE


def test_each_process_the_browser_s_close_looked_at_is_said_with_what_its_check_found(written):
    rr.close_said({"pid": 77, "image": "chrome.exe", "parent": 7, "session": 1, "held": True, "old_list": True,
                   "created_matched": True, "result": "ended"})
    rr.close_said({"pid": 78, "image": "chrome.exe", "parent": 7, "session": 1, "held": True, "old_list": False,
                   "created_matched": None, "result": "already ended"})
    rr.close_said({"pid": 7460, "image": "", "parent": 0, "session": None, "held": False, "old_list": True,
                   "created_matched": None, "result": "gone"})
    rr.close_said({"pid": 600, "image": "winlogon.exe", "parent": 7, "session": 1, "held": False, "old_list": True,
                   "made": "before the browser", "old_close_would_end": True,
                   "result": "left alone: made before the process its list names as its parent"})
    assert written == [
        "resources: the browser's close, process 77 chrome.exe (parent 7, session 1, held since it was found, "
        "creation time matched, in the old list): ended",
        "resources: the browser's close, process 78 chrome.exe (parent 7, session 1, held since it was found, "
        "creation time not read again, not in the old list): already ended",
        "resources: the browser's close, process 7460 ? (parent ?, session None, not proven the browser's, creation "
        "time unknown, in the old list): gone",
        "resources: the browser's close, process 600 winlogon.exe (parent 7, session 1, not proven the browser's, "
        "made before the browser, in the old list, THE OLD CLOSE WOULD HAVE ENDED IT): left alone: made before the "
        "process its list names as its parent"]
    assert [c["result"] for c in rr.summary()["browser_close"]] == ["ended", "already ended", "gone",
                                                                    "left alone: made before the process its list "
                                                                    "names as its parent"]
    assert "pid" not in rr.summary()["browser_close"][0]  # (the report keeps no process number)
    assert "NOT matched" in rr.close_line({"held": True, "created_matched": False, "result": "left alone: x"})


# ---------------------------------------------------------------------------------------------------- the driver
def _director(**kw):
    """What `standin_e2e.Director`'s probe methods use of it (no window, no Tk)."""
    d = SimpleNamespace(probes_due=[], probe_due_at=None, probe_began=None, hover_alive=False, see=None)
    d.__dict__.update(kw)
    for name in ("probe_due", "probe_watch", "probe_hold"):
        setattr(d, name, getattr(standin_e2e.Director, name).__get__(d))
    return d


def test_the_driver_holds_the_next_segment_for_a_probe_only_with_the_probes_on(monkeypatch):
    started: list[str] = []
    running = {"busy": False}
    monkeypatch.setattr(standin_e2e.runner_resources, "on", lambda: False)
    d = _director()
    d.probe_due("r1")
    assert d.probes_due == [] and d.probe_hold(rested=False) is False  # (off: nothing due, nothing held)
    monkeypatch.setattr(standin_e2e.runner_resources, "on", lambda: True)
    monkeypatch.setattr(standin_e2e.runner_resources, "busy", lambda: running["busy"])
    monkeypatch.setattr(standin_e2e.runner_resources, "start", lambda label: started.append(label) or True)
    d.probe_due("r1")
    d.hover_alive, d.see = True, SimpleNamespace(hover_thread=SimpleNamespace(is_alive=lambda: False))
    d.probe_watch()  # (the hover scene over)
    assert d.probes_due == ["r1", "hover"] and not d.hover_alive
    assert d.probe_hold(rested=False) is True and started == []  # (the window not at rest yet: held, not taken)
    assert d.probe_hold(rested=True) is True and started == ["r1+hover"] and d.probes_due == []
    running["busy"] = True
    assert d.probe_hold(rested=True) is True  # (under way: held)
    d.probe_began = time.monotonic() - standin_e2e.runner_resources.HOLD_S - 1
    assert d.probe_hold(rested=True) is False  # (under way too long: the run goes on)
    running["busy"] = False
    assert d.probe_hold(rested=True) is False and d.probe_began is None
    # a probe due while the window never rests: taken all the same after PROBE_REST_CAP_S
    d.probe_due("r2")
    d.probe_due_at = time.monotonic() - standin_e2e.PROBE_REST_CAP_S - 1
    assert d.probe_hold(rested=False) is True and started[-1] == "r2"
