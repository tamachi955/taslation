"""tools/wayland_probe.py, what a Linux Wayland session gives TASlation, and its workflow
(.github/workflows/wayland-probe.yml): the workflow runs only when a push's head commit asks for it ("[wayland]") or a
person starts it, on Ubuntu 24.04, with no cache, no secret and no stored credentials, every job bounded well within
15 minutes, the container's within 20; the probe refuses to run anywhere but in that workflow on GitHub's Linux runner;
a deadline names the step it cut; and its pure parts - the Wayland wire format (descriptors beside the messages), the colours, a PPM, GStreamer's
caps, a log's JSON, the table, the press test's order, the pattern, the match of a window frame in a monitor frame, the
stream figures -, and the layer client of its own (the product's candidate, `WaylandLayer`) and the test-only keyboards
against a compositor's side kept in the test's own process. Nothing here starts a compositor, opens a window or
reaches a bus."""

from __future__ import annotations

import array
import json
import os
import re
import socket
import struct
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import wayland_probe  # noqa: E402

WORKFLOW = ROOT / ".github" / "workflows" / "wayland-probe.yml"
GATE = "contains(github.event.head_commit.message, '[wayland]')"


def _workflow() -> dict:
    yaml = pytest.importorskip("yaml")
    if not WORKFLOW.is_file():
        pytest.skip("no .github here (GitHub's ZIP leaves it out)")
    return yaml.safe_load(WORKFLOW.read_text("utf-8"))


# ------------------------------------------------------------------ the workflow
def test_the_workflow_runs_only_when_a_push_asks_for_it_or_a_person_starts_it():
    wf = _workflow()
    on = wf.get("on", wf.get(True))  # (YAML 1.1 reads the key `on` as true)
    assert on["push"] == {"branches": ["ci/**"]} and "workflow_dispatch" in on
    assert "pull_request" not in on and "schedule" not in on
    assert wf["name"] == wayland_probe.WORKFLOW_NAME  # (the probe's own check of GITHUB_WORKFLOW)
    assert wf["permissions"] == {"contents": "read"}
    assert "${{ github.ref }}" in wf["concurrency"]["group"] and wf["concurrency"]["cancel-in-progress"] is True
    for name, job in wf["jobs"].items():
        # every job gated by itself: a ci/ push without the marker starts nothing of it
        assert GATE in job["if"] and "github.event_name == 'workflow_dispatch'" in job["if"], name
        assert job["runs-on"] == "ubuntu-24.04", name
    assert wf["jobs"]["probe"]["strategy"]["matrix"]["compositor"] == list(wayland_probe.COMPOSITORS)
    # KWin 6 in a container of Docker Hub's official Ubuntu image, its tag named (never "latest"), its probe as a user
    container = wf["jobs"]["probe-kwin6"]["container"]
    assert re.fullmatch(r"ubuntu:\d\d\.\d\d", container["image"])
    # (kwin_wayland's file capability cap_sys_nice: without it in the container's bounding set its start is refused)
    assert "--cap-add=SYS_NICE" in container["options"].split()
    probe = next(s for s in wf["jobs"]["probe-kwin6"]["steps"] if s.get("name") == "The probe")["run"]
    assert "runuser -u probe --" in probe and "--compositor kwin --label kwin6" in probe
    assert set(wf["jobs"]["table"]["needs"]) == {"probe", "probe-kwin6"}


def test_the_workflow_keeps_no_cache_no_secret_and_no_credentials():
    wf = _workflow()
    text = WORKFLOW.read_text("utf-8")
    assert "secrets." not in text and "GITHUB_TOKEN" not in text
    assert "MAKE_CACHES" not in text and "[caches]" not in text
    for name, job in wf["jobs"].items():
        for step in job["steps"]:
            uses = step.get("uses", "")
            assert not uses.startswith("actions/cache"), (name, step.get("name"))
            if uses.startswith("actions/checkout@"):
                assert step["with"]["persist-credentials"] is False, (name, step.get("name"))
            if uses.startswith("actions/upload-artifact@"):
                assert step["with"]["retention-days"] <= 7
    # packages from Ubuntu's archive alone: no other source, nothing fetched by hand, no pip
    for word in ("add-apt-repository", "ppa:", "curl ", "wget ", "pip install", "sources.list", "snap install"):
        assert word not in text, word
    # the probe on the job's own session bus, with the system's Python; only its own error fails the step
    for job in ("probe", "probe-kwin6"):
        probe = next(s for s in wf["jobs"][job]["steps"] if s.get("name") == "The probe")["run"]
        assert "dbus-run-session -- /usr/bin/python3 tools/wayland_probe.py run" in " ".join(probe.split("\\\n"))
        assert 'exit "$code"' in probe and "set +e" in probe, job


def test_every_job_ends_well_within_15_minutes_the_container_s_within_20():
    wf = _workflow()
    for name, job in wf["jobs"].items():
        # (the container's job longer: its packages are the whole of KWin 6's, 5 minutes not always enough)
        most = 20 if name == "probe-kwin6" else 15
        assert isinstance(job.get("timeout-minutes"), int) and job["timeout-minutes"] <= most, name  # (explicit)
    for job in ("probe", "probe-kwin6"):
        probe_job = wf["jobs"][job]
        # every step that runs a command of the job's bounded by itself (the probe's by `timeout`, below)
        bounded = [s for s in probe_job["steps"] if "run" in s and s.get("name") != "The probe"]
        assert all(isinstance(s.get("timeout-minutes"), int) for s in bounded), job
        probe = next(s for s in probe_job["steps"] if s.get("name") == "The probe")["run"]
        deadline = int(re.search(r"--deadline (\d+)", probe).group(1))
        outer = re.search(r"timeout --kill-after=(\d+) (\d+) (?:dbus-run-session|runuser)", probe)
        assert outer, f"{job}: the session is ended from outside should the probe's own deadline not end it"
        kill_after, limit = int(outer.group(1)), int(outer.group(2))
        # the probe's own deadline first, then `timeout`, then the job's: the other steps' bounds (the packages, sway's
        # render node) and the session's together inside the job's, with a minute for checking out (and pulling the
        # image) and keeping the report
        assert deadline + 60 <= limit and wayland_probe.DEADLINE_S == deadline, job
        others = sum(s["timeout-minutes"] for s in bounded) * 60
        assert others + limit + kill_after <= (probe_job["timeout-minutes"] - 1) * 60, job


def test_the_render_node_is_a_try_of_sways_job_alone():
    wf = _workflow()
    steps = wf["jobs"]["probe"]["steps"]
    node = next(s for s in steps if s.get("name", "").startswith("A render node"))
    # (the job goes on without one: the second session then draws as the first)
    assert node["if"] == "matrix.compositor == 'sway'" and node["continue-on-error"] is True
    assert "modprobe vgem" in node["run"] and node["timeout-minutes"] <= 2
    names = [s.get("name") for s in steps]
    assert names.index(node["name"]) < names.index("The probe")
    assert not any(str(s.get("name")).startswith("A render node") for s in wf["jobs"]["probe-kwin6"]["steps"])


# ------------------------------------------------------------------ the probe's refusal
def test_the_probe_runs_in_its_own_workflow_on_githubs_linux_runner_alone(tmp_path, monkeypatch):
    on = {"GITHUB_ACTIONS": "true", "GITHUB_WORKFLOW": "Wayland probe", "RUNNER_TEMP": "/home/runner/work/_temp"}
    assert wayland_probe.on_its_runner(on, "linux")
    assert not wayland_probe.on_its_runner(on, "win32") and not wayland_probe.on_its_runner(on, "darwin")
    for key in on:
        assert not wayland_probe.on_its_runner({k: v for k, v in on.items() if k != key}, "linux"), key
    # the test suite's own runs on GitHub's Linux runner (linux-core.yml) are another workflow
    assert not wayland_probe.on_its_runner(dict(on, GITHUB_WORKFLOW="Linux core"), "linux")
    for key in on:
        monkeypatch.delenv(key, raising=False)
    assert wayland_probe.main(["run", "--compositor", "sway", "--out", str(tmp_path)]) == 0
    report = json.loads((tmp_path / "wayland_probe_sway.json").read_text("utf-8"))
    assert list(report["facts"]) == ["refused"]  # (nothing else tried: no compositor, no window, no bus)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["table.md", "wayland_probe_sway.json"]


# ------------------------------------------------------------------ the Wayland wire format
def test_a_request_and_its_string_as_the_wire_protocol_has_them():
    assert wayland_probe.wstring("wl_seat") == struct.pack("<I", 8) + b"wl_seat\0"  # (8 bytes with the NUL)
    assert wayland_probe.wstring("wl_output") == struct.pack("<I", 10) + b"wl_output\0\0\0"  # (padded to 32 bits)
    assert wayland_probe.wstring(None) == b"\0\0\0\0"
    bind = wayland_probe.message(2, 0, wayland_probe.u32(7) + wayland_probe.wstring("wl_seat") + wayland_probe.u32(5)
                                 + wayland_probe.u32(3))
    obj, word = struct.unpack_from("<II", bind)
    assert obj == 2 and word & 0xFFFF == 0 and word >> 16 == len(bind) == 8 + 4 + 12 + 4 + 4
    buffer = bytearray(bind + wayland_probe.message(1, 1, wayland_probe.u32(9))[:10])  # (a second, cut short)
    got = wayland_probe.split_messages(buffer)
    assert got == [(2, 0, bind[8:])] and len(buffer) == 10  # (the part of the next stays for the next read)
    args = wayland_probe.Args(bind[8:])
    assert (args.u32(), args.string(), args.u32(), args.u32()) == (7, "wl_seat", 5, 3)
    with pytest.raises(wayland_probe.WireError):
        wayland_probe.split_messages(bytearray(struct.pack("<II", 1, 4 << 16)))


def test_an_events_fixed_array_and_descriptor_arguments():
    body = struct.pack("<i", -640) + struct.pack("<I", 5) + b"abcde\0\0\0" + struct.pack("<I", 9)
    args = wayland_probe.Args(body, [41, 42])
    assert args.fixed() == -2.5 and args.array() == b"abcde" and args.u32() == 9  # (the array padded to 32 bits)
    assert (args.fd(), args.fd(), args.fd()) == (41, 42, -1)  # (in the order they came; none left: -1)


@pytest.mark.skipif(not hasattr(socket, "SCM_RIGHTS"), reason="descriptors pass over Unix sockets alone")
def test_descriptors_pass_beside_the_messages_both_ways():
    ours, theirs = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    wire = object.__new__(wayland_probe.Wire)  # (its connection made by hand: no compositor)
    wire.sock, wire.next_id, wire.inbox, wire.handlers, wire.errors, wire.globals, wire.fds = (
        ours, 2, bytearray(), {}, [], {}, [])
    read_end, write_end = os.pipe()
    try:
        request = wayland_probe.message(5, 0, wayland_probe.u32(9) + wayland_probe.i32(4))
        wire.send(5, 0, wayland_probe.u32(9) + wayland_probe.i32(4), fds=[write_end])
        data, ancillary, _flags, _address = theirs.recvmsg(1024, socket.CMSG_SPACE(4))
        assert data == request  # (the descriptor takes no room in the message's bytes)
        got = array.array("i")
        got.frombytes(ancillary[0][2][:4])
        os.write(got[0], b"ok")  # (the compositor's own descriptor of the same pipe)
        os.close(got[0])
        assert os.read(read_end, 2) == b"ok"
        taken = []
        wire.handlers[7] = lambda opcode, args: taken.append((opcode, args.u32(), args.fd(), args.u32()))
        # an event carrying a descriptor (as wl_keyboard.keymap does), then one no handler takes, with one too
        theirs.sendmsg([wayland_probe.message(7, 0, wayland_probe.u32(1) + wayland_probe.u32(2))
                        + wayland_probe.message(8, 0)],
                       [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", [read_end, write_end]).tobytes())])
        wire.pump(2.0)
        assert len(taken) == 1 and taken[0][:2] == (0, 1) and taken[0][3] == 2 and taken[0][2] >= 0
        assert wire.fds == []  # (the one no handler took closed once every message was handled)
        os.write(write_end, b"x")
        assert os.read(taken[0][2], 1) == b"x"  # (the handler's: the pipe's read end)
        os.close(taken[0][2])
    finally:
        os.close(read_end)
        os.close(write_end)
        ours.close()
        theirs.close()


# ------------------------------------------------------------------ pictures, caps, logs, the table
def test_colours_are_named_after_the_probes_own():
    assert wayland_probe.colour_name((3, 198, 4)) == "green (native)"
    assert wayland_probe.colour_name((130, 98, 126)) == "XC blended over green"
    assert wayland_probe.colour_name(None) == "nothing"
    assert wayland_probe.colour_name((128, 128, 128)) == "other (128, 128, 128)"  # (grey is not the blend)
    assert wayland_probe.colour_name(wayland_probe.ORANGE) == "orange (raw layer)"
    assert wayland_probe.colour_name(wayland_probe.PURPLE) == "purple (keys layer)"
    assert wayland_probe.same_colour((250, 5, 0), wayland_probe.RED)
    assert not wayland_probe.same_colour((0, 200, 0), wayland_probe.RED)
    assert not wayland_probe.same_colour(None, (0, 0, 0))
    box = (100, 100, 10, 10)
    assert wayland_probe.inside((100, 100), box) and not wayland_probe.inside((110, 100), box)
    assert not wayland_probe.inside((0, 0), None)


def test_a_ppm_as_grim_writes_it():
    data = b"P6\n2 1\n255\n" + bytes([255, 0, 0, 0, 0, 255])
    assert wayland_probe.parse_ppm(data) == (2, 1, bytes([255, 0, 0, 0, 0, 255]))
    with pytest.raises(ValueError):
        wayland_probe.parse_ppm(b"P6\n2 1\n255\n" + bytes(3))  # (cut short)
    with pytest.raises(ValueError):
        wayland_probe.parse_ppm(b"P3\n1 1\n255\n0 0 0\n")


def test_the_caps_gst_launch_prints_for_pipewires_source():
    said = ("Setting pipeline to PAUSED ...\n/GstPipeline:pipeline0/GstPipeWireSrc:pipewiresrc0.GstPad:src: caps = "
            "video/x-raw, format=(string)BGRx, width=(int)1280, height=(int)1024, framerate=(fraction)0/1\n")
    assert wayland_probe.caps_of(said) == {"format": "BGRx", "width": "1280", "height": "1024", "framerate": "0/1"}
    assert wayland_probe.caps_of("nothing negotiated") == {}
    assert wayland_probe._middle_colour(bytes([0, 0, 255, 0]) * 4, 2, 2) == (255, 0, 0)  # (BGRx -> RGB)


def test_the_json_a_kwin_script_printed_also_as_qts_debug_stream_quotes_it():
    plain = 'js: WAYLANDPROBE-WINDOWS [{"title": "a", "x": 1}]'
    quoted = 'kwin_scripting: "WAYLANDPROBE-WINDOWS [{\\"title\\": \\"a\\", \\"x\\": 1}]"'
    for line in (plain, quoted):
        assert wayland_probe.json_after(line, "WAYLANDPROBE-WINDOWS") == [{"title": "a", "x": 1}]
    assert wayland_probe.json_after("no such key", "WAYLANDPROBE-WINDOWS") is None
    assert wayland_probe.json_after("WAYLANDPROBE-STACKING not json", "WAYLANDPROBE-STACKING") is None


def test_the_jobs_tables_side_by_side_in_the_compositors_order(tmp_path, capsys):
    jobs = {"kwin": {"start": {"result": "yes"}, "global layer shell (wlr)": {"result": "yes v5"}},
            "sway": {"start": {"result": "yes | fast"}}}
    lines = wayland_probe.table(jobs).splitlines()
    assert lines[0] == "| topic | sway | kwin |"  # (sway before kwin, as COMPOSITORS has them)
    assert lines[2] == "| start | yes / fast | yes |"  # (a bar of a result cannot break the table)
    assert lines[3] == "| global layer shell (wlr) | - | yes v5 |"
    report = wayland_probe.Report("weston", tmp_path / "weston")
    report.fact("start", "no:\n the compositor did not start", log="a / b")
    assert capsys.readouterr().out == "wayland: weston start: no: the compositor did not start\n"  # (one line each)
    saved = json.loads((tmp_path / "weston" / "wayland_probe_weston.json").read_text("utf-8"))
    assert saved["facts"]["start"] == {"result": "no: the compositor did not start", "log": "a / b"}
    assert wayland_probe.main(["table", "--in", str(tmp_path)]) == 0
    assert "| start | no: the compositor did not start |" in capsys.readouterr().out


# ------------------------------------------------------------------ steps and the deadline
def test_each_step_is_said_as_it_starts_and_a_deadline_names_the_one_it_cut(tmp_path, capsys):
    report = wayland_probe.Report("kwin", tmp_path)
    seen = []
    assert wayland_probe.step(report, "windows", lambda: seen.append(report.doing) or 5) == 5
    assert seen == ["windows"] and report.doing == ""  # (named while it runs, and no longer after)
    assert wayland_probe.step(report, "globals", lambda: 1 / 0) is None  # (an error is the step's fact; on it goes)
    out = capsys.readouterr().out
    assert "wayland-step: kwin windows (at " in out and "wayland: kwin globals: probe error: ZeroDivisionError" in out
    # a step that hangs holding the report's lock: the deadline's thread still writes its fact, naming the step
    report.doing = "x over x"
    report.lock.acquire()
    try:
        started = time.monotonic()
        cut = threading.Thread(target=report.cut, args=(420,))
        cut.start()
        cut.join(15)
        assert not cut.is_alive() and time.monotonic() - started < 10
    finally:
        report.lock.release()
    saved = json.loads((tmp_path / "wayland_probe_kwin.json").read_text("utf-8"))
    assert "in the step 'x over x'" in saved["facts"]["deadline"]["result"]
    assert "wayland: kwin deadline: the run was cut after 420 s" in capsys.readouterr().out


def test_the_second_sessions_facts_are_named_apart(tmp_path, capsys):
    report = wayland_probe.Report("sway", tmp_path)
    report.fact("start", "yes")
    report.prefix = "two outputs: "
    report.fact("start", "yes, again")
    wayland_probe.step(report, "places", lambda: None)
    out = capsys.readouterr().out
    assert "wayland: sway two outputs: start: yes, again" in out
    assert "wayland-step: sway two outputs: places (at " in out
    assert report.facts["start"]["result"] == "yes" and report.facts["two outputs: start"]["result"] == "yes, again"


# ------------------------------------------------------------------ the press test's order
def test_the_presses_begin_with_a_control_on_every_window_that_takes_one():
    names = [name for name, _point, _want in wayland_probe.PRESSES]
    controls = [n for n in names if n.startswith("control:")]
    assert names[: len(controls)] == controls  # (the controls first)
    wanted = {want for name, _point, want in wayland_probe.PRESSES if name.startswith("control:")}
    assert wanted == {"native", "XA", "XC", "XViewer"}
    assert controls[0] == "control: XViewer"  # (before a press raises the native window over it)
    for name, point, want in wayland_probe.PRESSES:  # (a control lies where nothing else of the probe's does)
        if name.startswith("control:") and want != "native":
            assert wayland_probe.inside(point, wayland_probe.RECTS[want]), name
        assert 0 <= point[0] < wayland_probe.WIDTH and 0 <= point[1] < wayland_probe.HEIGHT, name
    others = [r for n, r in wayland_probe.RECTS.items() if n != "XViewer"]
    assert not any(wayland_probe.inside(wayland_probe.CONTROL_VIEWER, r) for r in others)
    ways = list(wayland_probe.TAKE_WAYS)
    assert ways[0] == "none" and {"clear1", "clear", "nudge", "remap"} <= set(ways)  # (round 2's way first)


def _overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def test_the_raw_layer_the_keys_layer_and_the_overlap_lie_where_the_steps_read_them():
    rects, inside = wayland_probe.RECTS, wayland_probe.inside
    native = wayland_probe.SAMPLES["native"][0]
    for name in ("R", "K"):  # (over the native window alone, on the output, where nothing else of the probe's lies)
        x, y, w, h = rects[name]
        assert x + w <= wayland_probe.WIDTH and y + h <= wayland_probe.HEIGHT, name
        assert not any(_overlap(rects[name], r) for other, r in rects.items() if other != name), name
        assert not inside(native, rects[name]), name
    xb, layer = rects["XB"], rects["L"]
    moved = wayland_probe.OVERLAP_AT + xb[2:]
    opaque = moved[:2] + (xb[2] // 2, xb[3])  # (XB's left half, its opaque one)
    assert inside(wayland_probe.OVERLAP_POINT, opaque) and inside(wayland_probe.OVERLAP_POINT, layer)
    assert inside(wayland_probe.XB_ALONE, opaque) and not inside(wayland_probe.XB_ALONE, layer)
    assert inside(wayland_probe.L_FREE, layer) and not inside(wayland_probe.L_FREE, moved)
    assert not inside(native, moved) and not _overlap(moved, rects["XViewer"])


def test_a_wl_fixed_argument():
    assert wayland_probe.fixed(1) == struct.pack("<i", 256)
    assert wayland_probe.fixed(-2.5) == struct.pack("<i", -640)


# ------------------------------------------------------------------ the stream measures' pure parts
def test_the_native_windows_pattern_is_the_same_every_run_and_none_of_the_probes_colours():
    a = wayland_probe.pattern_colours(20, 10)
    assert a == wayland_probe.pattern_colours(20, 10) and len(a) == 10 and len(a[0]) == 20
    assert a != wayland_probe.pattern_colours(20, 10, seed=7)
    assert all(wayland_probe.colour_name(rgb).startswith("other") for row in a for rgb in row)


def test_a_window_frame_is_found_in_a_monitor_frame_while_a_layer_covers_a_part():
    np = pytest.importorskip("numpy")
    blocks = wayland_probe.pattern_colours(30, 20)
    window = np.repeat(np.repeat(np.array(blocks, np.uint8), 8, axis=0), 8, axis=1)  # (160 x 240)
    monitor = np.zeros((400, 640, 3), np.uint8)
    monitor[:] = (0, 200, 0)
    monitor[57: 57 + 160, 213: 213 + 240] = window
    monitor[80: 140, 250: 330] = wayland_probe.BLUE  # (the X layer over a part of the window)
    x, y, share = wayland_probe.find_offset(monitor, window)
    assert (x, y) == (213, 57) and 0.8 < share < 0.95  # (the covered part differs, the rest is equal)
    x, y, share = wayland_probe.find_offset(window, monitor)  # (the other way round: the window's place, negated)
    assert (x, y) == (-213, -57) and 0.8 < share < 0.95
    same = wayland_probe.find_offset(window, window)
    assert same == (0, 0, 1.0)  # (a full-screen window: its frame is the monitor's)


def test_a_window_partly_off_the_screen_is_found_at_its_negative_place():
    np = pytest.importorskip("numpy")
    blocks = wayland_probe.pattern_colours(40, 30)
    window = np.repeat(np.repeat(np.array(blocks, np.uint8), 8, axis=0), 8, axis=1)  # (240 x 320)
    monitor = np.zeros((400, 640, 3), np.uint8)
    monitor[:] = (0, 200, 0)
    monitor[9: 9 + 240, 0: 320 - 26] = window[:, 26:]  # (its left 26 columns - a shadow's - left of the output)
    x, y, share = wayland_probe.find_offset(monitor, window)
    assert (x, y) == (-26, 9) and share == 1.0  # (round 2's unpadded match gave this place wrapped: (614, 9))
    assert wayland_probe.find_offset(monitor, window[:0]) == (0, 0, 0.0)  # (nothing to look for)


def test_the_box_of_what_a_window_stream_frame_has_drawn():
    np = pytest.importorskip("numpy")
    frame = np.zeros((1024, 1280, 3), np.uint8)
    assert wayland_probe.content_box(frame) is None
    frame[23: 23 + 700, 26: 26 + 900] = (0, 200, 0)  # (the window's buffer at the frame's origin, its shadow black)
    frame[30, 10] = (5, 5, 5)  # (a shadow's faint pixel: below the floor)
    assert wayland_probe.content_box(frame) == (26, 23, 900, 700)


def test_the_stream_figures_from_the_counts_drawn_and_the_frames_that_came():
    assert wayland_probe.count_of((7, 64, 160)) == 7 and wayland_probe.count_of((7, 65, 161)) == 7
    assert wayland_probe.count_of((0, 200, 0)) is None and wayland_probe.count_of(None) is None
    drawn = {1: 10.0, 2: 10.1, 3: 10.2, 4: 10.3}
    count = list(wayland_probe.COUNT_GB)
    frames = [[10.02, 1280, 1024, [1] + count], [10.13, 1280, 1024, [2] + count],
              [10.15, 1280, 1024, [2] + count],  # (the same picture again: not a second arrival of it)
              [10.34, 1280, 1024, [4] + count],  # (3 never came)
              [11.5, 1280, 1024, [4] + count]]  # (one frame while still)
    stats = wayland_probe.stream_stats(drawn, frames, (10.0, 10.4), (10.7, 12.7))
    assert stats["counts drawn"] == 4 and stats["counts seen"] == 3 and stats["frames"] == 5
    assert stats["fps changing"] == 10.0 and stats["fps still"] == 0.5
    assert stats["delay ms median"] == 30.0 and stats["delay ms max"] == 40.0 and stats["delays"] == 3


# ------------------------------------------------------------------ the product's candidate: a layer of its own
class FakeWire(wayland_probe.Wire):
    """A compositor's side as these tests need it, in the client's own process (no socket): the globals it offers,
    every request kept with what its descriptors hold, each new id checked to come next in order (a compositor refuses
    one that skips or repeats), and the events a request makes it send queued for the client's next read - a sync's
    answer, a configure for a layer surface committed without a picture, a picture's frame callback, the buffer before
    let go, the output entered."""

    offered = {1: ("wl_compositor", 6), 2: ("wl_shm", 1), 3: ("zwlr_layer_shell_v1", 5), 4: ("wl_seat", 9),
               5: ("wl_output", 4), 6: ("wp_cursor_shape_manager_v1", 1)}
    last: "FakeWire"

    def __init__(self, path: str, timeout: float = 5.0) -> None:
        self.sock = None
        self.next_id, self.inbox, self.handlers, self.errors, self.fds = 2, bytearray(), {}, [], []
        self.globals = dict(self.offered)
        self.registry = self.new_id()
        self.kinds = {1: "wl_display", self.registry: "wl_registry"}
        self.newest = self.registry
        self.sent: list[tuple[str, int, bytes, list[bytes]]] = []
        self.queue: list[tuple[int, int, bytes]] = []
        self.size, self.attached, self.mapped, self.frames, self.serial = (0, 0), None, 0, [], 40
        self.role = self.surface = self.output = 0
        self.closed = False
        FakeWire.last = self

    def _made(self, new: int, kind: str) -> None:
        assert new == self.newest + 1, f"{kind} {new} after {self.newest}"  # (in order, no gap)
        self.newest, self.kinds[new] = new, kind

    def event(self, obj: int, opcode: int, body: bytes = b"") -> None:
        self.queue.append((obj, opcode, body))

    def send(self, obj: int, opcode: int, args: bytes = b"", fds=()) -> None:
        u32 = wayland_probe.u32
        kind, a = self.kinds.get(obj, "?"), wayland_probe.Args(args)
        held = []
        for fd in fds:  # (what the compositor would map)
            os.lseek(fd, 0, os.SEEK_SET)
            held.append(os.read(fd, 1 << 22))
        self.sent.append((kind, opcode, args, held))
        if (kind, opcode) == ("wl_display", 0):  # sync
            new = a.u32()
            self._made(new, "wl_callback")
            self.event(new, 0, u32(0))
        elif (kind, opcode) == ("wl_registry", 0):  # bind
            _name, interface, _version, new = a.u32(), a.string(), a.u32(), a.u32()
            self._made(new, interface)
            if interface == "wl_shm":
                self.event(new, 0, u32(0))
                self.event(new, 0, u32(1))
            elif interface == "wl_seat":
                self.event(new, 0, u32(3))  # (a pointer and a keyboard)
            elif interface == "wl_output":
                self.output = new
                self.event(new, 4, wayland_probe.wstring("HEADLESS-1"))
        elif kind == "wl_compositor":
            self._made(a.u32(), "wl_surface" if opcode == 0 else "wl_region")
        elif (kind, opcode) == ("zwlr_layer_shell_v1", 0):
            self.role, self.surface = a.u32(), a.u32()
            self._made(self.role, "zwlr_layer_surface_v1")
        elif (kind, opcode) in (("wl_shm", 0), ("wl_shm_pool", 0)):
            self._made(a.u32(), "wl_shm_pool" if kind == "wl_shm" else "wl_buffer")
        elif kind == "wl_seat" and opcode in (0, 1):
            self._made(a.u32(), "wl_pointer" if opcode == 0 else "wl_keyboard")
        elif (kind, opcode) == ("wp_cursor_shape_manager_v1", 1):
            self._made(a.u32(), "wp_cursor_shape_device_v1")
        elif (kind, opcode) == ("zwp_virtual_keyboard_manager_v1", 0):
            a.u32()
            self._made(a.u32(), "zwp_virtual_keyboard_v1")
        elif (kind, opcode) == ("zwlr_layer_surface_v1", 0):  # set_size
            self.size = (a.u32(), a.u32())
        elif (kind, opcode) == ("wl_surface", 1):  # attach
            self.attached = a.u32()
        elif (kind, opcode) == ("wl_surface", 3):  # frame
            new = a.u32()
            self._made(new, "wl_callback")
            self.frames.append(new)
        elif (kind, opcode) == ("wl_surface", 6):  # commit
            self._commit()

    def _commit(self) -> None:
        u32 = wayland_probe.u32
        if self.attached is None and not self.mapped:  # (no picture yet: the compositor's configure)
            self.serial += 1
            size = (self.size[0] or wayland_probe.WIDTH, self.size[1] or wayland_probe.HEIGHT)
            self.event(self.role, 0, u32(self.serial) + u32(size[0]) + u32(size[1]))
        elif self.attached == 0:  # (unmapped)
            self.mapped = 0
        elif self.attached is not None:
            if not self.mapped:
                self.event(self.surface, 0, u32(self.output))  # enter
            elif self.mapped != self.attached:
                self.event(self.mapped, 0)  # (the picture before let go: wl_buffer.release)
            self.mapped = self.attached
            for callback in self.frames:
                self.event(callback, 0, u32(1))
            self.frames = []
        self.attached = None

    def pump(self, timeout: float) -> None:
        queue, self.queue = self.queue, []
        for obj, opcode, body in queue:
            handler = self.handlers.get(obj)
            if handler is not None:
                handler(opcode, wayland_probe.Args(body, self.fds))
        self._close_fds()

    def dispatch(self) -> None:
        self.pump(0)

    def close(self) -> None:
        self.closed = True
        self._close_fds()

    def requests(self, *skip: str) -> list[tuple[str, int]]:
        return [(kind, opcode) for kind, opcode, _a, _f in self.sent if kind not in ("wl_display", "wl_registry")
                and kind not in skip]

    def args_of(self, kind: str, opcode: int) -> list[tuple[bytes, list[bytes]]]:
        return [(a, f) for k, o, a, f in self.sent if (k, o) == (kind, opcode)]


@pytest.fixture
def fake_compositor(tmp_path, monkeypatch):
    """`Wire` the compositor's side above; memory files ordinary files of the test's own folder."""
    count = iter(range(10 ** 6))

    def memfd_create(_name: str, _flags: int = 0) -> int:
        return os.open(tmp_path / f"memfd-{next(count)}", os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0))

    monkeypatch.setattr(wayland_probe.os, "memfd_create", memfd_create, raising=False)
    monkeypatch.setattr(wayland_probe, "Wire", FakeWire)
    return tmp_path


def test_input_boxes_and_buttons_in_the_overlays_form():
    assert wayland_probe.region_rects([(0, 0, 15, 20), (5, 5, 5, 9), (3, 4, 2, 8)]) == [(0, 0, 15, 20)]
    press, release, b1, b3 = wayland_probe.PRESS, wayland_probe.RELEASE, 1 << 8, 1 << 10
    assert wayland_probe.button_event(0x110, True, 0) == (press, 1, 0, b1)  # (X's state: what was held before)
    assert wayland_probe.button_event(0x111, True, b1) == (press, 3, b1, b1 | b3)  # (the right button is X's 3)
    assert wayland_probe.button_event(0x110, False, b1 | b3) == (release, 1, b1 | b3, b3)
    assert wayland_probe.button_event(0x113, True, 0) == (press, 0, 0, 0)  # (a side button: no X number)


def test_the_layer_of_its_own_shows_its_picture_after_the_compositors_configure(fake_compositor):
    np = pytest.importorskip("numpy")
    picture = np.zeros((20, 30, 4), np.uint8)
    picture[:, :15] = (0, 128, 255, 255)  # (opaque orange, the right half clear)
    layer = wayland_probe.WaylandLayer("socket", namespace="test")
    wire = FakeWire.last
    assert layer.shell_version == 4 and layer.compositor_version == 4 and layer.formats == [0, 1]
    assert layer.outputs() == ["HEADLESS-1"] and layer.composited() and not layer.shown
    assert layer.show(picture, (100, 700)) and layer.shown and layer.placed == (100, 700, 30, 20)
    assert layer.configured == (30, 20) and layer.entered == ["HEADLESS-1"] and layer.drawn(0.1) is not None
    assert wire.requests() == [
        ("wl_compositor", 0), ("zwlr_layer_shell_v1", 0),  # (the surface, its role)
        ("wl_compositor", 1), ("wl_surface", 5), ("wl_region", 0),  # (an empty input region: every press through)
        ("zwlr_layer_surface_v1", 1), ("zwlr_layer_surface_v1", 2), ("zwlr_layer_surface_v1", 4),
        ("zwlr_layer_surface_v1", 0), ("zwlr_layer_surface_v1", 3),  # (edges, zone, keyboard, size, margins)
        ("wl_surface", 6), ("zwlr_layer_surface_v1", 6),  # (committed without a picture; the configure acknowledged)
        ("wl_shm", 0), ("wl_shm_pool", 0), ("wl_shm_pool", 1),  # (the picture's memory, its buffer)
        ("wl_surface", 1), ("wl_surface", 9), ("wl_surface", 3), ("wl_surface", 6)]  # (attached, damaged, drawn)
    role = wayland_probe.Args(wire.args_of("zwlr_layer_shell_v1", 0)[0][0])
    assert [role.u32() for _ in range(4)][2:] + [role.string()] == [0, wayland_probe.LAYER_OVERLAY, "test"]
    assert wire.args_of("zwlr_layer_surface_v1", 1)[0][0] == wayland_probe.u32(wayland_probe.EDGE_TOP
                                                                             | wayland_probe.EDGE_LEFT)
    assert struct.unpack("<i", wire.args_of("zwlr_layer_surface_v1", 2)[0][0]) == (-1,)
    assert struct.unpack("<4i", wire.args_of("zwlr_layer_surface_v1", 3)[0][0]) == (700, 0, 0, 100)
    assert struct.unpack("<I", wire.args_of("zwlr_layer_surface_v1", 6)[0][0]) == (wire.serial,)
    pool, memory = wire.args_of("wl_shm", 0)[0]
    assert struct.unpack("<Ii", pool)[1] == 30 * 20 * 4 and memory == [picture.tobytes()]  # (shared beside it)
    buffer = struct.unpack("<IiiiiI", wire.args_of("wl_shm_pool", 0)[0][0])
    assert buffer[1:] == (0, 30, 20, 120, wayland_probe.SHM_ARGB8888)
    first = buffer[0]

    # the pointer taken on the left half while shown, applied at a commit
    wire.sent.clear()
    assert layer.take([(0, 0, 15, 20)])
    assert wire.requests() == [("wl_compositor", 1), ("wl_region", 1), ("wl_surface", 5), ("wl_region", 0),
                               ("wl_surface", 6)]
    assert struct.unpack("<4i", wire.args_of("wl_region", 1)[0][0]) == (0, 0, 15, 20)

    # shown again elsewhere while shown: no configure waited for; the picture before destroyed once let go
    wire.sent.clear()
    assert layer.show(picture, (140, 720)) and layer.placed == (140, 720, 30, 20)
    assert ("zwlr_layer_surface_v1", 6) not in wire.requests() and ("wl_surface", 6) in wire.requests()
    assert struct.unpack("<4i", wire.args_of("zwlr_layer_surface_v1", 3)[0][0]) == (720, 0, 0, 140)
    assert [k for k, o, a, _f in wire.sent if (k, o) == ("wl_buffer", 0)] == ["wl_buffer"]
    assert wire.args_of("wl_buffer", 0)[0][0] == b"" and first not in layer._buffers

    # the pointer: its enter, moves, a press and its release in the overlay's form; the cursor's shape
    assert layer.listen(moves=True)  # (the seat has a pointer)
    u32, fixed = wayland_probe.u32, wayland_probe.fixed
    pointer = next(i for i, k in wire.kinds.items() if k == "wl_pointer")
    wire.event(pointer, 0, u32(5) + u32(wire.surface) + fixed(10) + fixed(20))  # enter
    wire.event(pointer, 2, u32(1) + fixed(12) + fixed(21))  # motion
    wire.event(pointer, 3, u32(6) + u32(2) + u32(0x110) + u32(1))  # button: pressed
    wire.event(pointer, 3, u32(7) + u32(3) + u32(0x110) + u32(0))  # button: released
    assert layer.pending()
    move, press, release = wayland_probe.MOVE, wayland_probe.PRESS, wayland_probe.RELEASE
    assert layer.presses() == [(move, 10, 20, 0, 0), (move, 12, 21, 0, 0), (press, 12, 21, 1, 0),
                               (release, 12, 21, 1, 1 << 8)]
    assert layer.presses() == [] and layer.buttons() == 0
    assert layer.set_cursor(60) and not layer.set_cursor(12345)  # (hand2: cursor-shape-v1's "pointer")
    assert struct.unpack("<II", wire.args_of("wp_cursor_shape_device_v1", 1)[0][0]) == (5, 4)

    # keys: none grabbed, ever; the keyboard's focus asked for on demand, a key read in the overlay's form
    assert layer.grab_key(0xFFC6, 0) == (0, wayland_probe.NO_GRAB, ())
    assert layer.keyboard(wayland_probe.KEYBOARD_ON_DEMAND)
    assert wire.args_of("zwlr_layer_surface_v1", 4)[-1][0] == u32(wayland_probe.KEYBOARD_ON_DEMAND)
    keyboard = next(i for i, k in wire.kinds.items() if k == "wl_keyboard")
    keymap = os.open(fake_compositor / "keymap", os.O_RDWR | os.O_CREAT)
    wire.fds.append(keymap)  # (beside the bytes of the event that carries it)
    wire.event(keyboard, 0, u32(1) + u32(64))  # keymap(format, fd, size)
    wire.event(keyboard, 1, u32(8) + u32(wire.surface) + u32(0))  # enter (no keys held)
    wire.event(keyboard, 4, u32(9) + u32(4) + u32(0) + u32(0) + u32(0))  # modifiers: Control
    wire.event(keyboard, 3, u32(10) + u32(77) + u32(67) + u32(1))  # F9 pressed
    assert layer.key_events() == [(wayland_probe.KEY_PRESS, 75, 4, 77)] and layer.focused and layer.keymap_size == 64
    with pytest.raises(OSError):
        os.fstat(keymap)  # (the keymap's descriptor closed: nothing of it kept)

    # hidden, then shown again: the compositor asked again, as for a new surface
    wire.sent.clear()
    layer.hide()
    assert not layer.shown and wire.requests("wl_buffer") == [("wl_surface", 1), ("wl_surface", 6)]
    assert wire.args_of("wl_surface", 1)[0][0] == u32(0) + u32(0) + u32(0)  # (no picture: unmapped)
    assert layer.show(picture, (100, 700)) and ("zwlr_layer_surface_v1", 6) in wire.requests()

    # closed: everything of it destroyed, its connection closed
    wire.sent.clear()
    layer.close()
    done = wire.requests()
    for request in (("zwlr_layer_surface_v1", 7), ("wl_surface", 0), ("wl_pointer", 1), ("wl_keyboard", 0),
                    ("wp_cursor_shape_device_v1", 0)):
        assert request in done, request
    assert wire.closed and layer.closed and not layer.shown and not layer.show(picture, (100, 700))


def test_the_layer_of_its_own_stretched_and_given_an_output(fake_compositor, monkeypatch):
    area = wayland_probe.WaylandLayer("socket", anchors=wayland_probe.EDGES, zone=0, output=0)
    wire = FakeWire.last
    assert area.stretch() == (wayland_probe.WIDTH, wayland_probe.HEIGHT)  # (0 x 0 asked: the compositor's size)
    role = wayland_probe.Args(wire.args_of("zwlr_layer_shell_v1", 0)[0][0])
    assert [role.u32() for _ in range(3)][2] == wire.output  # (the output given)
    assert wire.args_of("zwlr_layer_surface_v1", 0)[0][0] == bytes(8) and not area.shown
    area.close()
    with pytest.raises(wayland_probe.WireError, match="no output 2"):
        wayland_probe.WaylandLayer("socket", output=1)
    assert FakeWire.last.closed
    monkeypatch.setattr(FakeWire, "offered", {k: v for k, v in FakeWire.offered.items()
                                              if v[0] != "zwlr_layer_shell_v1"})
    with pytest.raises(wayland_probe.WireError, match="no layer shell"):
        wayland_probe.WaylandLayer("socket")
    assert FakeWire.last.closed


def test_the_test_only_keyboards_send_keys_by_evdevs_codes(fake_compositor, monkeypatch):
    u32 = wayland_probe.u32
    monkeypatch.setattr(FakeWire, "offered", {1: ("wl_seat", 9), 2: ("zwp_virtual_keyboard_manager_v1", 1)})
    keys = wayland_probe.VirtualKeyboard("socket", wayland_probe.XKB_KEYMAP)
    wire = FakeWire.last
    (format_and_size, memory), = wire.args_of("zwp_virtual_keyboard_v1", 0)
    text = wayland_probe.XKB_KEYMAP + b"\0"
    assert format_and_size == u32(wayland_probe.XKB_V1) + u32(len(text)) and memory == [text]  # (beside it)
    wire.sent.clear()
    keys.key(wayland_probe.KEY_LEFTCTRL, True)
    keys.key(wayland_probe.KEY_F9, True)
    keys.key(wayland_probe.KEY_LEFTCTRL, False)
    sent = [(o, a) for k, o, a, _f in wire.sent if k == "zwp_virtual_keyboard_v1"]
    assert [o for o, _a in sent] == [1, 2, 1, 1, 2]  # (Control's key with its modifier, F9, Control let go)
    assert struct.unpack("<III", sent[0][1])[1:] == (29, 1) and sent[1][1] == u32(4) + bytes(12)
    assert struct.unpack("<III", sent[2][1])[1:] == (67, 1) and sent[4][1] == bytes(16)
    keys.stop()
    assert ("zwp_virtual_keyboard_v1", 3) in wire.requests() and wire.closed
    # KWin's fake input: keys from its version 4 on
    for offered, version in ((3, 3), (5, 4)):
        monkeypatch.setattr(FakeWire, "offered", {3: ("org_kde_kwin_fake_input", offered)})
        fake = wayland_probe.KWinFakeInput(FakeWire("socket"))
        assert fake.version == version
        if version < 4:
            with pytest.raises(wayland_probe.WireError, match="from version 4"):
                fake.key(67, True)
        else:
            fake.key(67, True)
            assert FakeWire.last.args_of("org_kde_kwin_fake_input", 10) == [(u32(67) + u32(1), [])]


def test_the_machines_drm_devices_with_their_drivers(tmp_path):
    assert wayland_probe.drm_devices(str(tmp_path / "none")) == []
    for name in ("card0", "renderD128", "by-path"):
        (tmp_path / name).write_text("")
    found = wayland_probe.drm_devices(str(tmp_path))
    assert [path for path, _driver in found] == [f"{tmp_path}/card0", f"{tmp_path}/renderD128"]
    assert all(isinstance(driver, str) and driver for _path, driver in found)
