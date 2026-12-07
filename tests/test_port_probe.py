"""tools/port_probe.py and .github/workflows/port-probe.yml, the port probe on GitHub's runners (docs/DEVELOPMENT.md,
"The port probe on GitHub's runners"): what can be checked here, on Windows and without a display - that the module
imports, its report's shape and that it is written after every technique, the judges of a picture against the probe's
own drawing (in every pixel order and at a Retina scale), the PNG and PPM it writes and reads, its refusal to run
anywhere but on the runner it is for, that input is sent only where the private display was checked, the names of
llama.cpp's archives, and that the workflow starts only on a push to ci/probe-** or by hand, reads the repository only,
pins what it installs and keeps nothing but the report. Nothing here opens a window, captures a screen or sends input;
the probe's techniques themselves can only be seen on the runners.
"""

from __future__ import annotations

import ast
import json
import re
import struct
import sys
import urllib.error
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "port-probe.yml"
PROBE = ROOT / "tools" / "port_probe.py"
SOURCE = PROBE.read_text("utf-8")

sys.path.insert(0, str(ROOT / "tools"))
import port_probe as pp  # noqa: E402

needs_workflow = pytest.mark.skipif(not WORKFLOW.is_file(), reason="no .github here (GitHub's ZIP leaves it out)")


def _workflow() -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(WORKFLOW.read_text("utf-8"))


def _functions() -> dict[str, ast.FunctionDef]:
    return {node.name: node for node in ast.walk(ast.parse(SOURCE)) if isinstance(node, ast.FunctionDef)}


def _calls(node: ast.AST) -> set[str]:
    names = set()
    for call in ast.walk(node):
        if isinstance(call, ast.Call):
            func = call.func
            names.add(func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", ""))
    return names


def _strings(node: ast.AST) -> set[str]:
    return {c.value for c in ast.walk(node) if isinstance(c, ast.Constant) and isinstance(c.value, str)}


def _reordered(frame: pp.Frame, order: str) -> pp.Frame:
    """An RGB frame's pixels in *order* (four bytes, the fourth opaque)."""
    n = frame.width * frame.height
    out = bytearray(b"\xff" * (n * 4))
    for channel, index in (("R", 0), ("G", 1), ("B", 2)):
        out[order.index(channel)::4] = frame.data[index::3]
    return pp.Frame(frame.width, frame.height, bytes(out), frame.width * 4, order, frame.origin, frame.scale, "test")


def _doubled(frame: pp.Frame, origin) -> pp.Frame:
    """An RGB frame at twice the resolution (a Retina display's pixels for the same points), placed at *origin*."""
    rows = []
    for y in range(frame.height):
        row = frame.data[y * frame.stride:y * frame.stride + frame.width * 3]
        wide = bytearray(frame.width * 6)
        for c in range(3):
            wide[c::6] = row[c::3]
            wide[3 + c::6] = row[c::3]
        rows += [bytes(wide), bytes(wide)]
    return pp.Frame(frame.width * 2, frame.height * 2, b"".join(rows), frame.width * 6, "RGB", origin, 2.0, "test")


def _plain(rgb, width: int = pp.WIDTH, height: int = pp.HEIGHT) -> pp.Frame:
    return pp.Frame(width, height, bytes(rgb) * (width * height), width * 3, "RGB", (0, 0), 1.0, "test")


# ------------------------------------------------------------------------------------------------- the module itself


def test_the_jobs_capabilities_and_results():
    assert pp.JOBS == {"linux-x11": "linux", "linux-wayland": "linux", "macos": "darwin"}
    assert list(pp.CAPABILITIES) == ["environment", "standin", "find_window", "capture", "overlay", "keys", "engines"]
    assert set(pp.RESULTS) == {"worked", "failed", "unavailable", "inconclusive", "recorded", "skipped"}
    assert pp.PINS == {"python-xlib": "0.33", "mss": "10.2.0", "pyobjc": "13.1"}


def test_what_the_probe_draws_is_plain_ascii_and_its_colours_tell_apart():
    for text in (pp.STANDIN_TITLE, pp.LAYER_TITLE, pp.STANDIN_TEXT, pp.LAYER_TEXT):
        assert text.isascii()
    colours = [colour for row in pp.COLOURS for colour in row]
    assert len(set(colours)) == 12
    for n, a in enumerate(colours):
        assert pp.nearest(a) == (f"cell {n % 4},{n // 4}", 0)
    names = list(pp.PALETTE)
    for n, a in enumerate(names):
        for b in names[n + 1:]:
            if {a, b} != {"band", "black"}:  # (both mean "not the stand-in")
                assert pp.distance(pp.PALETTE[a], pp.PALETTE[b]) >= 95, (a, b)  # (nothing is taken for another)
    assert pp.nearest(pp.shaded(pp.COLOURS[0][1]))[0] == "shade"
    assert pp.cell_centre(0, 0) == (60, 90) and pp.cell_centre(3, 2) == (420, 290)
    # the plate and the band lie over cells (0, 0) and (1, 0), and the clear point lies on no layer's plate
    px, py, pw, ph = pp.PLATE_BOX
    assert px <= pp.PLATE_POINT[0] < px + pw and py <= pp.PLATE_POINT[1] < py + ph
    assert px <= pp.PLATE_CLICK[0] < px + pw and py <= pp.PLATE_CLICK[1] < py + ph
    sx, sy, sw, sh = pp.SHADE_BOX
    assert sx <= pp.SHADE_POINT[0] < sx + sw and sy <= pp.SHADE_POINT[1] < sy + sh
    assert not (px <= pp.CLEAR_CLICK[0] < sx + sw and py <= pp.CLEAR_CLICK[1] < py + ph)


# ---------------------------------------------------------------------------------------------------------- the report


def test_attempt_records_every_outcome_and_the_report_is_written_after_each(tmp_path):
    report = pp.Report("linux-x11", tmp_path)

    def worked():
        return {"finding": "it did", "size": [1, 2]}

    def failed():
        raise RuntimeError("no such window")

    def missing():
        raise pp.Unavailable("no grim on the PATH")

    def no_module():
        import port_probe_no_such_module  # noqa: F401

    def skipped():
        raise pp.Skip("the stand-in did not say where it is")

    def recorded():
        return {"result": "recorded", "fact": 7}

    def said_failed():
        return {"result": "failed", "error": "one colour all over", "look": {"verdict": "one-colour"}}

    def exited():
        raise SystemExit(4)

    records = []
    for fn in (worked, failed, missing, no_module, skipped, recorded, said_failed, exited):
        records.append(pp.attempt(report, "capture", fn.__name__, fn))
        on_disk = json.loads(report.path.read_text("utf-8"))
        assert len(on_disk["capabilities"]["capture"]["techniques"]) == len(records)
    assert [r["result"] for r in records] == ["worked", "failed", "unavailable", "unavailable", "skipped", "recorded",
                                              "failed", "failed"]
    assert records[0]["detail"] == {"finding": "it did", "size": [1, 2]} and records[0]["error"] is None
    assert records[1]["error"] == "RuntimeError: no such window" and records[1]["trace"]
    assert records[2]["error"] == "no grim on the PATH"
    assert "port_probe_no_such_module" in records[3]["error"]
    assert records[5]["detail"] == {"fact": 7}
    assert records[6]["error"] == "one colour all over" and records[6]["detail"] == {"look": {"verdict": "one-colour"}}
    assert records[7]["error"].startswith("SystemExit")
    for record in records:
        assert set(record) >= {"technique", "result", "seconds", "error", "detail"}
        assert isinstance(record["seconds"], float) and record["result"] in pp.RESULTS
    assert not list(tmp_path.glob("*.tmp"))
    report.finish()
    data = json.loads(report.path.read_text("utf-8"))
    assert data["complete"] is True and data["stopped"] is None and data["finished_utc"]
    assert data["schema"] == pp.SCHEMA and data["job"] == "linux-x11" and data["platform_expected"] == "linux"
    assert list(data["capabilities"]) == list(pp.CAPABILITIES)
    assert all(data["capabilities"][name]["question"] == pp.CAPABILITIES[name] for name in pp.CAPABILITIES)


def test_a_stopped_run_says_so(tmp_path):
    report = pp.Report("macos", tmp_path)
    report.current = "overlay: Cocoa"
    report.finish(stopped="the probe's deadline passed")
    data = json.loads((tmp_path / "port_probe_macos.json").read_text("utf-8"))
    assert data["complete"] is False and data["stopped"] == "the probe's deadline passed"


def test_the_engines_step_adds_to_the_run_steps_report(tmp_path):
    first = pp.Report("macos", tmp_path)
    pp.attempt(first, "capture", "kept", lambda: {"finding": "x"})
    first.note("keys", "a note")
    first.finish()
    again = pp.Report.load_or_new("macos", tmp_path)
    assert again.data["capabilities"]["capture"]["techniques"][0]["technique"] == "kept"
    assert again.data["capabilities"]["keys"]["notes"] == ["a note"]
    other = pp.Report.load_or_new("linux-x11", tmp_path)  # (no report of that job: a new one)
    assert other.data["capabilities"]["capture"]["techniques"] == [] and other.data["notes"]
    (tmp_path / "port_probe_linux-wayland.json").write_text("{not json", encoding="utf-8")
    assert pp.Report.load_or_new("linux-wayland", tmp_path).data["notes"]


def test_engines_replaces_its_own_part_alone(tmp_path, monkeypatch):
    first = pp.Report("linux-x11", tmp_path)
    pp.attempt(first, "capture", "kept", lambda: {"finding": "x"})
    pp.attempt(first, "engines", "an older try", lambda: {"finding": "old"})
    first.finish()
    monkeypatch.setattr(pp, "torch_cpu", lambda a: {"finding": f"stub, pip {a.pip_exit} in {a.pip_seconds} s"})
    monkeypatch.setattr(pp, "llama_assets", lambda tag: pytest.fail("--no-network asks nothing"))
    assert pp.main(["engines", "--job", "linux-x11", "--out", str(tmp_path), "--pip-exit", "0", "--pip-seconds",
                    "12", "--no-network"]) == 0
    data = json.loads(first.path.read_text("utf-8"))
    assert data["capabilities"]["capture"]["techniques"][0]["technique"] == "kept"
    engines = data["capabilities"]["engines"]
    assert [t["detail"].get("finding") for t in engines["techniques"]] == ["stub, pip 0 in 12.0 s"]
    assert "--no-network" in engines["notes"][0] and data["engines_finished_utc"]


def test_the_summary_lists_every_technique(tmp_path, capsys):
    report = pp.Report("linux-wayland", tmp_path)

    def no_bus():
        raise pp.Unavailable("no bus")

    pp.attempt(report, "find_window", "sway's IPC | get_tree", lambda: {"finding": "found at [100, 120]"})
    pp.attempt(report, "keys", "portal GlobalShortcuts", no_bus)
    report.finish(stopped="something hung")
    capsys.readouterr()  # (attempt's own lines)
    text = pp.summary_markdown(json.loads(report.path.read_text("utf-8")))
    assert "## Port probe: linux-wayland" in text and "**Stopped:** something hung" in text
    assert "sway's IPC / get_tree | **worked** |" in text and "found at [100, 120]" in text
    assert "| portal GlobalShortcuts | unavailable |" in text and "no bus" in text
    assert "### engines" in text and "nothing tried" in text
    assert pp.main(["summary", "--job", "linux-wayland", "--out", str(tmp_path)]) == 0
    assert capsys.readouterr().out == text
    assert pp.main(["summary", "--job", "macos", "--out", str(tmp_path)]) == 1


# ------------------------------------------------------------------------------------------------ where it may run


def test_run_refuses_on_another_platform_and_writes_why(tmp_path):
    for job, wanted in pp.JOBS.items():
        if sys.platform.startswith(wanted):
            continue  # (on that platform the refusal below is the one shown)
        out = tmp_path / job
        assert pp.main(["run", "--job", job, "--out", str(out)]) == 2
        data = json.loads((out / f"port_probe_{job}.json").read_text("utf-8"))
        assert data["complete"] is False and "nothing tried" in data["stopped"] and sys.platform in data["stopped"]
        assert not (out / "children").exists() and not (out / "pictures").exists()
        assert all(not entry["techniques"] for entry in data["capabilities"].values())


def test_run_refuses_off_githubs_runners(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setitem(pp.JOBS, "linux-x11", sys.platform)  # (as if this were the job's platform)
    assert pp.main(["run", "--job", "linux-x11", "--out", str(tmp_path)]) == 2
    data = json.loads((tmp_path / "port_probe_linux-x11.json").read_text("utf-8"))
    assert "GitHub's runners alone" in data["stopped"] and not (tmp_path / "children").exists()


def test_input_goes_only_to_the_private_display(monkeypatch, tmp_path):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert pp.private_x_display() == "not on GitHub's runners"
    assert pp.private_sway() == "not on GitHub's runners"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    for name in ("PORT_PROBE_PRIVATE_X_PID", "PORT_PROBE_PRIVATE_DISPLAY", "PORT_PROBE_PRIVATE_SWAY_PID"):
        monkeypatch.delenv(name, raising=False)
    assert pp.private_x_display() == "the workflow named no private X server"
    assert pp.private_sway() == "the workflow named no private sway"
    monkeypatch.setenv("PORT_PROBE_PRIVATE_X_PID", "1")
    monkeypatch.setenv("PORT_PROBE_PRIVATE_DISPLAY", ":99")
    monkeypatch.setenv("DISPLAY", ":0")
    assert "not the private ':99'" in pp.private_x_display()
    monkeypatch.setenv("DISPLAY", ":99")
    monkeypatch.setenv("PORT_PROBE_PRIVATE_X_PID", "999999999")
    monkeypatch.setenv("PORT_PROBE_PRIVATE_SWAY_PID", "999999999")
    assert pp.private_x_display().startswith("no process 999999999")
    assert pp.private_sway().startswith("no process 999999999")


def test_every_input_is_behind_its_check():
    """Each function that sends a click or a key asks the check of its own display first: XTEST behind
    `private_x_display`, wtype's keys and wlrctl's pointer behind `private_sway`; and macOS gets none."""
    functions = _functions()
    senders = []
    for name, fn in functions.items():
        calls, strings = _calls(fn), _strings(fn)
        if "xtest_fake_input" in calls:
            senders.append(name)
            assert "private_x_display" in calls, name
        if {"wtype", "-k"} <= strings or {"wlrctl", "pointer"} <= strings:
            senders.append(name)
            assert "private_sway" in calls, name
    assert sorted(senders) == ["wheel_grab_replay", "wl_click", "wl_tap", "x11_click", "x11_tap"]
    mac = ast.get_source_segment(SOURCE, functions["probe_macos"])
    assert "ctx.click =" not in mac and "ctx.click," not in mac and "ctx.tap_key" not in mac
    for word in ("SendInput", "keybd_event", "mouse_event", "SetCursorPos", "CGEventPost", "PostMessage",
                 "ydotool", "xdotool"):
        assert not re.search(rf"\b{word}\b", SOURCE), word


def test_no_whole_screen_is_kept_as_a_picture(tmp_path):
    """A picture is kept only where the judge found the probe's own cells, and only the stand-in's rectangle."""
    report = pp.Report("linux-x11", tmp_path)
    frame = pp.synthetic_frame()
    judged = pp.judge_standin(frame, 0, 0)
    name = pp.keep_picture(report, frame, 0, 0, "x11 root getimage", judged)
    assert name == "pictures/linux-x11-x11-root-getimage.png"
    png = (tmp_path / name).read_bytes()
    assert struct.unpack(">II", png[16:24]) == (pp.WIDTH, pp.HEIGHT)
    black = _plain((0, 0, 0))
    assert pp.keep_picture(report, black, 0, 0, "black", pp.judge_standin(black, 0, 0)) is None
    assert sorted(p.name for p in (tmp_path / "pictures").iterdir()) == ["linux-x11-x11-root-getimage.png"]
    assert report.data["pictures"] == [{"file": name, "what": "x11 root getimage"}]


# ------------------------------------------------------------------------------------------------------- the judges


@pytest.mark.parametrize("order", ["BGRA", "ARGB", "RGBA", "ABGR"])
def test_the_stand_in_is_recognised_in_every_pixel_order(order):
    frame = _reordered(pp.synthetic_frame(), order)
    judged = pp.judge_standin(frame, 0, 0)
    assert judged["verdict"] == pp.REAL and judged["cells_matching"] == 12 == judged["of"]
    assert judged["frame"]["order"] == order


def test_the_stand_in_is_found_at_its_place_and_at_a_retina_scale():
    left, top = 100, 120
    frame = _doubled(pp.synthetic_frame(), (left, top))
    assert pp.judge_standin(frame, left, top)["verdict"] == pp.REAL
    assert pp.judge_standin(frame, left + pp.CELL_W, top)["verdict"] != pp.REAL  # (a cell off: not the stand-in)
    width, height, rgb = frame.crop(left, top, pp.WIDTH, pp.HEIGHT)
    assert (width, height) == (pp.WIDTH * 2, pp.HEIGHT * 2) and len(rgb) == width * height * 3


def test_what_is_not_the_stand_in_is_named():
    assert pp.judge_standin(_plain((0, 0, 0)), 0, 0)["verdict"] == pp.BLACK
    assert pp.judge_standin(_plain((90, 110, 130)), 0, 0)["verdict"] == pp.UNIFORM
    data = pp.synthetic_frame().data
    cut = pp.HEIGHT // 2 * pp.WIDTH * 3  # (the lower half black: the first row of cells alone is the stand-in's)
    partly = pp.Frame(pp.WIDTH, pp.HEIGHT, data[:cut] + bytes(len(data) - cut), pp.WIDTH * 3, "RGB")
    assert pp.judge_standin(partly, 0, 0)["verdict"] == pp.PARTIAL
    stripes = bytes(((x * 37) % 256, (x * 91) % 256, (x * 53) % 256)[c] for x in range(pp.WIDTH) for c in range(3))
    other = pp.Frame(pp.WIDTH, pp.HEIGHT, stripes * pp.HEIGHT, pp.WIDTH * 3, "RGB")
    assert pp.judge_standin(other, 0, 0)["verdict"] in (pp.OTHER, pp.PARTIAL)


def test_the_layer_is_judged():
    see = pp.judge_layer(pp.synthetic_frame("see-through"), 0, 0)
    assert see["verdict"] == pp.SEE_THROUGH and see["plate"]["shown"]
    assert see["band"]["seen_as"] == "half alpha, blended"
    assert see["clear_cells_matching"] == 10 == see["of"]
    opaque = pp.judge_layer(pp.synthetic_frame("opaque"), 0, 0)
    assert opaque["verdict"] == "opaque" and opaque["band"]["seen_as"] == "opaque black"
    assert pp.judge_layer(pp.synthetic_frame(), 0, 0)["verdict"] == "not-shown"
    whole = bytes(round(v * (255 - pp.SHADE_ALPHA) / 255) for v in pp.synthetic_frame().data)
    blended = pp.Frame(pp.WIDTH, pp.HEIGHT, whole, pp.WIDTH * 3, "RGB")
    assert pp.judge_layer(blended, 0, 0)["verdict"] == "whole-alpha"


def test_the_layers_picture_is_premultiplied():
    for order in ("BGRA", "ARGB"):
        picture = pp.layer_argb(order)
        assert len(picture) == pp.WIDTH * pp.HEIGHT * 4

        def pixel(x, y):
            i = (y * pp.WIDTH + x) * 4
            return dict(zip(order, picture[i:i + 4]))

        assert pixel(*pp.CLEAR_CLICK) == {"A": 0, "R": 0, "G": 0, "B": 0}
        assert pixel(*pp.PLATE_POINT) == {"A": 255, "R": 250, "G": 250, "B": 250}
        assert pixel(*pp.SHADE_POINT) == {"A": pp.SHADE_ALPHA, "R": 0, "G": 0, "B": 0}
    assert pp.layer_argb("BGRA", shade=False)[(pp.SHADE_POINT[1] * pp.WIDTH + pp.SHADE_POINT[0]) * 4 + 3] == 0


def test_who_should_get_the_clicks():
    assert pp.expected_clicks("x11-argb", "empty") == {"clear": "stand-in", "plate": "stand-in"}
    assert pp.expected_clicks("x11-argb", "plate") == {"clear": "stand-in", "plate": "layer"}
    assert pp.expected_clicks("x11-argb", "none") == {"clear": "layer", "plate": "layer"}
    assert pp.expected_clicks("x11-shape", "none") == {"clear": "stand-in", "plate": "layer"}


def test_a_png_and_a_ppm():
    frame = pp.synthetic_frame("see-through")
    width, height, rgb = frame.crop(0, 0, pp.WIDTH, pp.HEIGHT)
    png = pp.png_bytes(width, height, rgb)
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and png[12:16] == b"IHDR"
    assert struct.unpack(">IIBBBBB", png[16:29]) == (width, height, 8, 2, 0, 0, 0)
    start = png.index(b"IDAT") + 4
    size = struct.unpack(">I", png[start - 8:start - 4])[0]
    raw = zlib.decompress(png[start:start + size])
    assert raw == b"".join(b"\x00" + rgb[y * width * 3:(y + 1) * width * 3] for y in range(height))
    assert png.endswith(b"IEND\xaeB`\x82")
    ppm = b"P6\n%d %d\n255\n" % (pp.WIDTH, pp.HEIGHT) + frame.data
    back = pp.parse_ppm(ppm, (100, 120), pp.WIDTH, "grim")
    assert pp.judge_layer(back, 100, 120)["verdict"] == pp.SEE_THROUGH and back.scale == 1.0
    with pytest.raises(ValueError):
        pp.parse_ppm(b"P3 1 1 255 0 0 0", (0, 0), 1, "grim")
    with pytest.raises(ValueError):
        pp.Frame(10, 10, bytes(10), 30, "RGB")


# ------------------------------------------------------------------------------------------------------- the engines


def test_llama_archives_are_sorted_by_platform():
    tag = json.loads((ROOT / "engine-pin.json").read_text("utf-8"))["tag"]
    assert pp.pinned_llama_tag() == tag
    names = [f"llama-{tag}-bin-ubuntu-x64.tar.gz", f"llama-{tag}-bin-ubuntu-vulkan-x64.tar.gz",
             f"llama-{tag}-bin-ubuntu-arm64.tar.gz", f"llama-{tag}-bin-ubuntu-s390x.tar.gz",
             f"llama-{tag}-bin-macos-arm64.tar.gz", f"llama-{tag}-bin-macos-x64.tar.gz",
             f"llama-{tag}-bin-win-cpu-x64.zip", "cudart-llama-bin-win-cuda-12.4-x64.zip",
             f"llama-{tag}-xcframework.zip", f"llama-{tag}-bin-ubuntu-x64.tar.gz.sha256"]
    classes = pp.classify_assets(names)
    assert classes == {"linux-x64 cpu": [names[0]], "linux-x64 vulkan": [names[1]], "linux-arm64 cpu": [names[2]],
                       "macos-arm64": [names[4]], "macos-x64": [names[5]]}


def test_llama_assets_from_the_api_and_from_the_release_page(monkeypatch):
    tag = pp.pinned_llama_tag()
    names = [f"llama-{tag}-bin-ubuntu-x64.tar.gz", f"llama-{tag}-bin-ubuntu-vulkan-x64.tar.gz",
             f"llama-{tag}-bin-macos-arm64.tar.gz"]
    asked = []

    def api(url, api):
        asked.append(url)
        return json.dumps({"tag_name": tag, "assets": [{"name": n} for n in names]}).encode(), url

    monkeypatch.setattr(pp, "_http_get", api)
    found = pp.llama_assets(tag)
    assert asked == [f"https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/{tag}"]
    assert found["source"] == "api" and found["names"] == names and "result" not in found and not found["missing"]

    def page(url, api):
        asked.append(url)
        if api:
            raise urllib.error.HTTPError(url, 403, "rate limit exceeded", None, None)
        links = "".join(f'<a href="/ggml-org/llama.cpp/releases/download/{tag}/{n}">' for n in names[:2])
        return links.encode(), url

    asked.clear()
    monkeypatch.setattr(pp, "_http_get", page)
    found = pp.llama_assets(tag)
    assert asked[1] == f"https://github.com/ggml-org/llama.cpp/releases/expanded_assets/{tag}"
    assert found["source"] == "release page" and "403" in found["api_error"]
    assert found["result"] == "failed" and found["missing"] == ["macos-arm64"]


# ------------------------------------------------------------------------------------------------------ the workflow


@needs_workflow
def test_the_workflow_starts_only_on_a_probe_branch_or_by_hand():
    text = WORKFLOW.read_text("utf-8")
    block = re.search(r"(?ms)^on:\n(.*?)^\S", text).group(1)
    assert [line.strip() for line in block.splitlines() if line.strip()] == [
        "push:", "branches:", "- 'ci/probe-**'", "workflow_dispatch:"]
    for word in ("pull_request", "schedule:", "secrets.", "workflow_run", "repository_dispatch", "contents: write"):
        assert word not in text, word
    assert "\r" not in text
    wf = _workflow()
    on = wf.get("on", wf.get(True))  # (YAML 1.1 reads the key on as true)
    assert set(on) == {"push", "workflow_dispatch"} and on["push"] == {"branches": ["ci/probe-**"]}
    assert wf["permissions"] == {"contents": "read"}


@needs_workflow
def test_the_jobs_are_bounded_and_keep_their_report():
    wf = _workflow()
    runners = {"linux-x11": "ubuntu-latest", "linux-wayland": "ubuntu-latest", "macos": "macos-latest"}
    assert set(wf["jobs"]) == set(pp.JOBS)
    for job, spec in wf["jobs"].items():
        assert spec["runs-on"] == runners[job] and spec["timeout-minutes"] <= 15
        assert spec["env"]["JOB"] == job and spec["env"]["OUT"].endswith("/port-probe-out")
        steps = spec["steps"]
        uses = [step["uses"] for step in steps if "uses" in step]
        assert set(uses) <= {"actions/checkout@v5", "actions/setup-python@v6", "actions/upload-artifact@v6"}
        assert steps[0]["uses"] == "actions/checkout@v5" and steps[0]["with"] == {"persist-credentials": False}
        runs = [step for step in steps if "tools/port_probe.py run " in step.get("run", "")]
        assert len(runs) == 1 and runs[0]["continue-on-error"] is True and runs[0]["timeout-minutes"] <= 10
        deadline = int(re.search(r"--deadline (\d+)", runs[0]["run"]).group(1))
        assert deadline < runs[0]["timeout-minutes"] * 60  # (the probe writes its report before the step is cut)
        engines = [step for step in steps if "tools/port_probe.py engines " in step.get("run", "")]
        assert len(engines) == 1 and engines[0]["continue-on-error"] is True
        assert steps.index(runs[0]) < steps.index(engines[0])  # (a slow install never takes the probe's time)
        report, upload = steps[-2], steps[-1]
        assert report["if"] == "always()" and "tools/port_probe.py summary " in report["run"]
        assert "GITHUB_STEP_SUMMARY" in report["run"] and 'cat "$OUT/port_probe_$JOB.json"' in report["run"]
        assert upload["uses"] == "actions/upload-artifact@v6" and upload["if"] == "always()"
        assert upload["with"]["name"] == f"port-probe-{job}" and upload["with"]["path"] == "port-probe-out/"
        assert upload["with"]["retention-days"] <= 7


@needs_workflow
def test_the_workflow_pins_what_the_probe_installs():
    text = WORKFLOW.read_text("utf-8")
    assert text.count(f"python-xlib=={pp.PINS['python-xlib']}") == 2
    assert text.count(f"mss=={pp.PINS['mss']}") == 3
    for package in pp.PYOBJC_PACKAGES:
        assert f"{package}=={pp.PINS['pyobjc']}" in text
    assert not re.search(r"pip install[^\n]*(python-xlib|mss|pyobjc)[^=\n]*$", text, re.M)
    assert "actions/cache" not in text  # (nothing is cached)
    # the X server and the sway the probe may send input to are named to it, as the probe checks
    assert "PORT_PROBE_PRIVATE_X_PID=$!" in text and "PORT_PROBE_PRIVATE_DISPLAY=:99" in text
    assert "PORT_PROBE_PRIVATE_SWAY_PID=$!" in text and "WLR_BACKENDS=headless" in text
