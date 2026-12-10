"""tools/wayland_probe.py, what a Linux Wayland session gives TASlation, and its workflow
(.github/workflows/wayland-probe.yml): the workflow runs only when a push's head commit asks for it ("[wayland]") or a
person starts it, on Ubuntu 24.04, with no cache, no secret and no stored credentials, every job bounded well within
15 minutes; the probe refuses to run anywhere but in that workflow on GitHub's Linux runner; a deadline names the step
it cut; and its pure parts - the Wayland wire format, the colours, a PPM, GStreamer's caps, a log's JSON, the table,
the press test's order, the pattern, the match of a window frame in a monitor frame, the stream figures. Nothing here
starts a compositor, opens a window or reaches a bus."""

from __future__ import annotations

import json
import re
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


def test_every_job_ends_well_within_15_minutes():
    wf = _workflow()
    for name, job in wf["jobs"].items():
        assert isinstance(job.get("timeout-minutes"), int) and job["timeout-minutes"] <= 15, name  # (explicit)
    for job in ("probe", "probe-kwin6"):
        probe_job = wf["jobs"][job]
        packages = next(s for s in probe_job["steps"] if s.get("name", "").startswith("The packages"))
        probe = next(s for s in probe_job["steps"] if s.get("name") == "The probe")["run"]
        deadline = int(re.search(r"--deadline (\d+)", probe).group(1))
        outer = re.search(r"timeout --kill-after=(\d+) (\d+) (?:dbus-run-session|runuser)", probe)
        assert outer, f"{job}: the session is ended from outside should the probe's own deadline not end it"
        kill_after, limit = int(outer.group(1)), int(outer.group(2))
        # the probe's own deadline first, then `timeout`, then the job's: the packages' bound and the session's
        # together inside the job's, with a minute for checking out (and pulling the image) and keeping the report
        assert deadline + 60 <= limit and wayland_probe.DEADLINE_S == deadline, job
        assert packages["timeout-minutes"] * 60 + limit + kill_after <= (probe_job["timeout-minutes"] - 1) * 60, job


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


# ------------------------------------------------------------------ pictures, caps, logs, the table
def test_colours_are_named_after_the_probes_own():
    assert wayland_probe.colour_name((3, 198, 4)) == "green (native)"
    assert wayland_probe.colour_name((130, 98, 126)) == "XC blended over green"
    assert wayland_probe.colour_name(None) == "nothing"
    assert wayland_probe.colour_name((128, 128, 128)) == "other (128, 128, 128)"  # (grey is not the blend)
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
