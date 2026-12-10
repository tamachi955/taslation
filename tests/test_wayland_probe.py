"""tools/wayland_probe.py, what a Linux Wayland session gives TASlation, and its workflow
(.github/workflows/wayland-probe.yml): the workflow runs only when a push's head commit asks for it ("[wayland]") or a
person starts it, on Ubuntu 24.04, with no cache, no secret and no stored credentials; the probe refuses to run
anywhere but in that workflow on GitHub's Linux runner; and its pure parts - the Wayland wire format, the colours, a
PPM, GStreamer's caps, a log's JSON, the table. Nothing here starts a compositor, opens a window or reaches a bus."""

from __future__ import annotations

import json
import struct
import sys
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
    probe = next(s for s in wf["jobs"]["probe"]["steps"] if s.get("name") == "The probe")["run"]
    assert "dbus-run-session -- /usr/bin/python3 tools/wayland_probe.py run" in probe
    assert 'exit "$code"' in probe and "set +e" in probe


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
