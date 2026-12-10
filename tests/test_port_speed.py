"""tools/port_speed.py, the port's speed against Windows on GitHub's runners, and its workflow
(.github/workflows/port-speed.yml): its numbers (medians and p90s), the machine's facts as Linux's files give them,
which sample pages it reads, what it makes of screens_read.py's analysis lines, the stand-in's two pictures told apart
in a capture, its tables side by side, that the screen's measurement runs on a runner alone, and that the workflow
restores the models from caches alone (cross-system copies of main's, made on Windows), runs the same commands on the
three systems and keeps numbers only. Nothing here opens a window, starts a translator or reads a model."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import port_speed  # noqa: E402
import screens_read  # noqa: E402

WORKFLOW = ROOT / ".github" / "workflows" / "port-speed.yml"


# ------------------------------------------------------------------ numbers and facts
def test_the_median_and_p90_of_the_numbers_alone():
    got = port_speed.stats([10, 20, 30, 40, None, float("nan"), True, "x", 50])
    assert got == {"n": 5, "median": 30.0, "p90": 46.0, "min": 10.0, "max": 50.0, "mean": 30.0}
    assert port_speed.stats([]) == {"n": 0} and port_speed.stats([None]) == {"n": 0}
    assert port_speed.stats([7]) == {"n": 1, "median": 7.0, "p90": 7.0, "min": 7.0, "max": 7.0, "mean": 7.0}
    assert port_speed.stats([1.0, 1.5], 2)["median"] == 1.25 and port_speed.stats([1.0, 1.5])["median"] == 1.2


def test_the_systems_names():
    assert [port_speed.system_name(n) for n in ("win32", "linux", "darwin", "linux2")] == \
        ["windows", "linux", "macos", "linux"]


CPUINFO = """processor\t: 0
vendor_id\t: AuthenticAMD
model name\t: AMD EPYC 7763 64-Core Processor
physical id\t: 0
core id\t: 0

processor\t: 1
model name\t: AMD EPYC 7763 64-Core Processor
physical id\t: 0
core id\t: 0

processor\t: 2
model name\t: AMD EPYC 7763 64-Core Processor
physical id\t: 0
core id\t: 1

processor\t: 3
model name\t: AMD EPYC 7763 64-Core Processor
physical id\t: 0
core id\t: 1
"""


def test_the_processor_and_the_memory_from_linux_s_files():
    assert port_speed.cpu_from_cpuinfo(CPUINFO) == ("AMD EPYC 7763 64-Core Processor", 2)
    arm = "processor\t: 0\nBogoMIPS\t: 48.00\n\nprocessor\t: 1\nBogoMIPS\t: 48.00\n\nHardware\t: Some Board\n"
    assert port_speed.cpu_from_cpuinfo(arm) == ("Some Board", None)  # (no core ids: the physical cores unknown)
    assert port_speed.memory_from_meminfo("MemTotal:       16374560 kB\nMemFree: 1 kB\n") == 16374560 * 1024
    assert port_speed.memory_from_meminfo("nothing") is None


# ------------------------------------------------------------------ the pages
def _pages(counts: dict[str, int]) -> list:
    return [SimpleNamespace(series=name, index=i + 1, image=Path(f"{name}-{i + 1}.png"))
            for name, n in counts.items() for i in range(n)]


def test_the_same_pages_of_the_first_titles_none_a_cover():
    pages = _pages({"t1": 10, "t2": 3, "t3": 1, "t4": 9})
    chosen = port_speed.pick_pages(pages, titles=3, skip=2, per_title=2)
    assert [(place, p.series, p.index) for place, p in chosen] == \
        [(1, "t1", 3), (1, "t1", 4), (2, "t2", 2), (2, "t2", 3), (3, "t3", 1)]  # (short titles: their last pages)
    assert [(place, p.index) for place, p in port_speed.pick_pages(pages, 1, 0, 1)] == [(1, 1)]
    assert port_speed.pick_pages(pages, 0, 2, 2) == []


def _line(n: int, ms: float, *, first: float | None = None, outcome: str = "done", regions: int = 4,
          translated: int = 3, requests: int = 2) -> dict:
    return {"type": "page", "n": n, "ms": ms, "outcome": outcome, "error": False,
            **({"first_letter_ms": first} if first is not None else {}),
            "stages": {"fingerprint": 5.0, "detect": ms / 4, "ocr": ms / 2, "translate": ms / 8, "render": ms / 8},
            "helpers": {"layout": [ms / 5, 1], "typeset": [2.0, 3], "tiny": [0.1, 1]},
            "read_units": [{"unit": 0, "readers": {"charspot": {"calls": 10, "ms": ms / 10, "gpu": 0},
                                                   "nar": {"calls": 5, "ms": ms / 10}}},
                           {"unit": -1, "readers": {"charspot": {"calls": 2, "ms": 4.0}}}],
            "requests": [[100.0 * k, 50.0 + k] for k in range(requests)],
            "regions": {"n": regions, "status": {"translated": translated, "erase": 1}}}


def test_a_legs_numbers_the_first_page_apart():
    lines = [_line(1, 4000.0, first=900.0), _line(2, 1000.0, first=300.0), _line(3, 2000.0, first=500.0),
             _line(4, 3000.0, first=700.0, regions=5, translated=4), {"type": "behind", "ms": 1.0},
             _line(5, 9999.0, outcome="cancelled")]
    run = {"load_s": 1.5, "speed": {"eval_tok_per_s": 20.0}}
    leg = port_speed.summarise_leg("canned", lines, run, pages=2, rounds=2)
    assert leg["reads"] == 5 and leg["done"] == 4 and leg["cold_ms"] == 4000.0
    assert leg["page_ms"]["n"] == 3 and leg["page_ms"]["median"] == 2000.0
    assert leg["first_letter_ms"]["median"] == 500.0
    assert leg["stages"]["ocr"]["median"] == 1000.0 and "detect_held" not in leg["stages"]
    assert list(leg["helpers"])[:2] == ["layout", "typeset"] and leg["helpers"]["layout"]["pages"] == 3
    # each reader's calls over the units (and the reads outside a unit), ms a call
    assert leg["readers"]["charspot"]["calls"] == 36 and leg["readers"]["nar"]["calls"] == 15
    assert leg["readers"]["nar"]["ms_per_call"] == round((100 + 200 + 300) / 15, 2)
    assert leg["requests"]["per_page"]["median"] == 2.0 and leg["requests"]["ms"]["median"] == 50.5
    assert leg["regions"] == [4, 4] and leg["translated"] == [3, 3]  # (the first round: the first two pages read)
    assert leg["run"] == run
    empty = port_speed.summarise_leg("engine-cpu", [], None, pages=6, rounds=1)
    assert empty["done"] == 0 and empty["cold_ms"] is None and empty["page_ms"] == {"n": 0} and empty["run"] is None
    assert "page -" in port_speed.leg_line(empty)


# ------------------------------------------------------------------ the screen
def test_the_stand_in_s_two_pictures_are_told_apart_in_a_capture_of_its_window():
    a, b = port_speed.standin_pictures(*port_speed.STANDIN_SIZE)
    assert a.shape == (port_speed.STANDIN_SIZE[1], port_speed.STANDIN_SIZE[0], 3) and a.dtype == np.uint8
    assert port_speed.shows(a, "a") is True and port_speed.shows(a, "b") is False
    assert port_speed.shows(b, "b") is True and port_speed.shows(b, "a") is False
    # a capture of the whole window: a title bar above, a frame round it, at twice the scale (a Retina display)
    framed = np.full((a.shape[0] + 30, a.shape[1] + 8, 3), 200, np.uint8)
    framed[28:28 + a.shape[0], 4:4 + a.shape[1]] = b
    assert port_speed.shows(np.repeat(np.repeat(framed, 2, 0), 2, 1), "b") is True
    assert port_speed.shows(np.full_like(a, 255), "a") is None  # (blank: neither)
    assert port_speed.shows(np.zeros((5, 5, 3), np.uint8), "a") is None
    a2, b2 = port_speed.standin_pictures(*port_speed.STANDIN_SIZE)
    assert np.array_equal(a, a2) and np.array_equal(b, b2)  # (the same bytes at every run)


def test_the_layer_s_patches_lie_inside_the_frame():
    from taslation import seethrough as st

    for width, height in ((480, 600), (960, 1256), (100, 80)):
        patches = port_speed.layer_patches(width, height)
        assert len(patches) == 6 and all(isinstance(p, st.Patch) for p in patches)
        for p in patches:
            left, top, right, bottom = p.box
            assert 0 <= left < right <= width and 0 <= top < bottom <= height
            assert p.bgra.shape == (bottom - top, right - left, 4) and (p.bgra[..., 3] == 255).all()


def test_the_screen_is_measured_on_a_runner_alone(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert port_speed.main(["screen", "--dir", str(tmp_path)]) == 2
    assert "GitHub's runners alone" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())  # (nothing started, nothing written)


def test_a_leg_takes_one_translator(tmp_path):
    for extra in ([], ["--engine", "--canned", "5"], ["--canned", "-1"]):
        with pytest.raises(SystemExit, match="one translator"):
            port_speed.main(["pages", "--dir", str(tmp_path), "--leg", "x", "--root", str(tmp_path), *extra])
    with pytest.raises(SystemExit, match="1 or more"):
        port_speed.main(["pages", "--dir", str(tmp_path), "--leg", "x", "--canned", "1", "--rounds", "0"])
    with pytest.raises(SystemExit, match="the sample pages could not be read"):  # (no dataset there: nothing started)
        port_speed.main(["pages", "--dir", str(tmp_path / "out"), "--leg", "x", "--canned", "1",
                         "--root", str(tmp_path / "none")])
    assert not (tmp_path / "out").exists()


# ------------------------------------------------------------------ the readers alone, the pass beside, the threads
def test_the_readers_crops_are_the_repository_s_own_test_pages():
    boxes = port_speed.fixture_boxes()
    assert len(boxes) == 12 and {name for name, _ in boxes} == set(port_speed.FIXTURE_PAGES)
    crops = port_speed.fixture_crops()
    assert len(crops) == 12
    (x0, y0, x1, y1) = boxes[0][1]
    m = port_speed.CROP_MARGIN
    assert crops[0].size == (x1 - x0 + 2 * m, y1 - y0 + 2 * m) and crops[0].mode == "RGB"
    assert len(port_speed.fixture_lines()) == 12 and all(port_speed.fixture_lines())


def test_a_digest_says_only_whether_two_runs_read_the_same():
    a = port_speed.digest(["abc", "def"])
    assert len(a) == port_speed.DIGEST_HEX and a == port_speed.digest(["abc", "def"])
    assert a != port_speed.digest(["abcdef"]) and a != port_speed.digest(["abc", "deg"])


def test_the_reads_time_every_crop_after_a_first_round():
    calls = []

    def read(crop):
        calls.append(crop)
        return str(crop)

    got = port_speed._reads(read, [1, 2, 3], 2)
    assert len(calls) == 9 and got["ms"]["n"] == 6 and got["first_round_ms"]["n"] == 3
    assert got["readings"] == port_speed.digest(["1", "2", "3"])


def test_the_threads_are_given_back_after_the_block():
    torch = pytest.importorskip("torch")
    held = torch.get_num_threads()
    with port_speed._Threads(1):
        assert torch.get_num_threads() == 1
    assert torch.get_num_threads() == held
    with port_speed._Threads(None):
        assert torch.get_num_threads() == held


def test_the_profile_names_the_operators_that_took_most():
    torch = pytest.importorskip("torch")
    x = torch.rand((64, 64))
    got = port_speed._profile(lambda: [x @ x for _ in range(3)])
    assert "error" not in got and 0 < len(got["top"]) <= port_speed.PROFILE_TOP
    assert any("mm" in name for name, _ms, _calls in got["top"])
    assert all(isinstance(ms, float) and calls >= 1 for _name, ms, calls in got["top"])
    assert "error" in port_speed._profile(lambda: 1 / 0)


def test_charspot_s_ways_and_the_one_read_as_tasl_reads_here():
    names = [name for name, *_ in port_speed.charspot_configs(True)]
    assert names == ["channels_last+onednn", "channels_last", "plain", "unfold"]
    assert [c for c in port_speed.charspot_configs(False)] == [("channels_last", "channels_last", False),
                                                               ("plain", "plain", False), ("unfold", "unfold", False)]
    assert port_speed.app_config(True, "channels_last") == "channels_last+onednn"
    assert port_speed.app_config(False, "plain") == "plain" and port_speed.app_config(True, "plain") == "plain"


def _reader_run(ms: float, readings: str = "d1", ways=None) -> dict:
    return {"default": {"ms": {"median": ms}, "readings": readings},
            "one_thread": {"ms": {"median": ms * 2}, "readings": readings}, "ways": ways or {"conv": 13}}


def test_the_readers_summary():
    out = {"app": "plain", "charspot": {"channels_last": _reader_run(368.0), "plain": _reader_run(60.0, ways={
        "Winograd3x3Depthwise": 9, "unfold": 4}), "unfold": _reader_run(80.0)},
        "nar": _reader_run(190.0), "third": {"missing": True}}
    got = port_speed.readers_summary(out)
    assert got["charspot_ms"] == 60.0 and got["charspot_one_thread_ms"] == 120.0
    assert got["charspot_channels_last_ms"] == 368.0 and got["charspot_onednn_ms"] is None
    assert got["charspot_plain_ways"] == {"Winograd3x3Depthwise": 9, "unfold": 4}
    assert got["nar_ms"] == 190.0 and got["nar_one_thread_ms"] == 380.0 and got["third_ms"] is None
    assert got["charspot_same_readings"] is True and got["charspot_readings"] == "d1"
    out["charspot"]["unfold"] = _reader_run(80.0, "d2")
    got = port_speed.readers_summary(out)
    assert got["charspot_same_readings"] is False and got["charspot_readings"] is None
    assert port_speed.readers_summary({})["charspot_same_readings"] is None


def test_the_thread_counts_of_the_translation_program():
    assert port_speed.thread_counts(4, 2) == [0, 1, 2, 4]  # (GitHub's Windows and Linux runners)
    assert port_speed.thread_counts(3, 3, 3) == [0, 1, 3]  # (the macOS runner)
    assert port_speed.thread_counts(10, 10, 8) == [0, 1, 8, 10]
    assert port_speed.thread_counts(1, None) == [0, 1] and port_speed.thread_counts(None, None) == [0, 1]


def test_the_threads_and_metal_s_library_from_the_server_s_lines():
    lines = ["ggml_metal_library_init: using embedded metal library",
             "ggml_metal_library_init: loaded in 26.874 sec",
             "system_info: n_threads = 3 (n_threads_batch = 3) / 3 | CPU : NEON = 1 |"]
    assert port_speed.parsed_threads(lines) == 3 and port_speed.metal_seconds(lines) == 26.874
    assert port_speed.parsed_threads(None) is None and port_speed.metal_seconds(["nothing"]) is None
    # a leg's record of the run: the threads from its system lines or its start lines, Metal's from the latter
    run = {"launch": {"system": ["CPU : NEON = 1"]}, "start_lines": lines}
    leg = port_speed.summarise_leg("engine-cpu", [], run, pages=1, rounds=1)
    assert leg["engine_threads"] == 3 and leg["metal_library_s"] == 26.874
    assert port_speed.summarise_leg("engine-cpu", [], None, pages=1, rounds=1)["engine_threads"] is None


def test_every_server_of_the_measurement_is_given_its_threads(monkeypatch):
    from taslation import llama_server

    monkeypatch.setattr(llama_server.Launch, "args", lambda self, exe: ["llama-server", "-m", "model.gguf"])
    port_speed._engine_threads(3)
    assert llama_server.Launch.args(None, "x") == ["llama-server", "-m", "model.gguf", "-t", "3"]


def test_the_engine_s_runs_by_their_part():
    def run(threads, rate, said=None):
        return {"threads": threads, "n_threads": said, "speed": {"eval_tok_per_s": rate, "prompt_tok_per_s": rate * 9},
                "page_ms": {"median": 1000.0 / rate}, "load_s": 4.0, "started_s": 3.5, "metal_library_s": None}

    got = port_speed.engine_summary([run(0, 10.7, 2), run(1, 6.0), run(2, 10.9), run(4, 8.1)], 4, 2)
    assert got["default"]["threads"] == 2 and got["one"]["threads"] == 1 and got["physical"]["threads"] == 2
    assert got["logical"]["eval_tok_per_s"] == 8.1 and "performance" not in got
    assert got["best_threads"] == 2
    assert port_speed.engine_summary([], 4, 2) == {"best_threads": None}


def test_the_engine_s_measurement_is_refused_beside_a_running_tasl(tmp_path, monkeypatch, capsys):
    import standin_viewer as sv

    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(sv, "others_running", lambda *a, **k: [4242])
    assert port_speed.main(["engine", "--dir", str(tmp_path)]) == sv.REFUSED
    assert "another TASlation runs" in capsys.readouterr().err and not list(tmp_path.iterdir())
    with pytest.raises(SystemExit, match="1 or more"):
        port_speed.main(["engine", "--dir", str(tmp_path), "--rounds", "0"])


def test_the_stand_in_s_window_is_found_by_the_interpreter_s_process_too():
    """On Windows a venv's python.exe starts the interpreter as a process of its own: the window belongs to the
    process the stand-in names, not to the one started (ci/linux-34's Windows screen step)."""
    other = SimpleNamespace(pid=10, title="Something", hwnd=1)
    launcher_none = SimpleNamespace(pid=20, title="Tk", hwnd=2)
    mine = SimpleNamespace(pid=30, title=port_speed.STANDIN_TITLE, hwnd=3)
    assert port_speed.standin_window([other, launcher_none, mine], {20, 30}) is mine
    assert port_speed.standin_window([other, mine], {20}) is None
    assert port_speed.standin_window([other, launcher_none], {20}) is launcher_none  # (no title said: the process's)
    assert port_speed.standin_window([], {20, 30}) is None


def test_the_stand_in_s_first_line_passes_over_other_lines(monkeypatch):
    child = port_speed._Child.__new__(port_speed._Child)
    import queue

    child.lines = queue.Queue()
    for line in ("a warning from a library", "", '{"pid": 5, "ready": true}'):
        child.lines.put(line)
    assert child.first(1.0) == {"pid": 5, "ready": True}
    assert child.first(0.05) == {}


def test_screens_read_keeps_the_start_s_lines_without_folders(tmp_path):
    log = tmp_path / "server.log"
    log.write_text("\n".join([
        "build: 6000 (abc) with cc",
        "load_backend: loaded CPU backend from C:\\Users\\someone\\engine\\ggml-cpu-haswell.dll",
        "ggml_metal_library_init: loaded in 26.874 sec",
        "llama_model_load: mmap = true",
        "print_info: file type = Q4_K",
        "system_info: n_threads = 2 (n_threads_batch = 2) / 4 | CPU : SSE3 = 1 |",
        "main: model loaded",
        "main: server is listening on http://127.0.0.1:5000"]), encoding="utf-8")
    got = screens_read.start_lines(SimpleNamespace(_last_log=log))
    assert got[0] == "load_backend: loaded CPU backend from ggml-cpu-haswell.dll"
    assert "ggml_metal_library_init: loaded in 26.874 sec" in got and "main: model loaded" in got
    assert not any("someone" in line or "build:" in line or "file type" in line for line in got)
    assert screens_read.start_lines(SimpleNamespace(_last_log=None)) is None
    assert screens_read.start_lines(None) is None


# ------------------------------------------------------------------ the tables
def _system(name: str, page: float, rate: float | None = None, regions=(4, 5)) -> dict:
    legs = {"canned": {"exit": 0, "done": 6, "reads": 6, "page_ms": {"median": page, "p90": page * 1.5},
                       "stages": {"ocr": {"median": page / 2}}, "regions": list(regions),
                       "run": {"readers": {"charspot_nar": {"device": "cpu"}}}}}
    if rate is not None:
        legs["engine-cpu"] = {"exit": 0, "done": 6, "reads": 6, "page_ms": {"median": page * 3},
                              "run": {"speed": {"eval_tok_per_s": rate}, "load_s": 2.0}}
    return {"system": name, "facts": {"cpu": f"cpu of {name}", "cores": "4 / 2", "torch": {"version": "2.9"}},
            "models": {"lama": {"cpu": {"runs_ms": {"median": 300.0}}}}, "legs": legs, "screen": None}


def test_the_systems_side_by_side_windows_first_with_shares_of_windows():
    table = port_speed.compare_table([_system("macos", 1500.0), _system("linux", 2000.0, 20.0),
                                      _system("windows", 1000.0, 10.0)])
    rows = table.splitlines()
    assert rows[0] == "| | windows | linux | macos |"
    page = next(r for r in rows if r.startswith("| Canned: page (ms, median)"))
    assert page == "| Canned: page (ms, median) | 1000 | 2000 (2.00) | 1500 (1.50) |"
    rate = next(r for r in rows if r.startswith("| Engine CPU: tokens written a second"))
    assert rate == "| Engine CPU: tokens written a second | 10.0 | 20.0 (2.00) | - |"
    assert "| Processor | cpu of windows | cpu of linux | cpu of macos |" in rows
    assert not any(r.startswith("| Layer") for r in rows)  # (no figure anywhere: no row)
    said = port_speed.notes([_system("windows", 1000.0, 10.0), _system("linux", 2000.0, regions=(4, 6))])
    assert any("differ between the systems" in n for n in said)
    assert any(n.startswith("linux: no leg with the translation model") for n in said)
    same = port_speed.notes([_system("windows", 1.0, 1.0), _system("macos", 1.0, 1.0)])
    assert same == ["The same regions per page on every system: [4, 5]."]


def test_the_readers_the_pass_and_the_threads_in_the_table():
    def system(name, charspot_ms, digest_, onednn, rate):
        s = _system(name, 1000.0, 10.0)
        s["facts"]["torch"].update(mkldnn=onednn, charspot_layout="channels_last" if onednn else "plain")
        s["models"]["readers"] = {"summary": {"charspot_ms": charspot_ms, "charspot_readings": digest_,
                                              "charspot_same_readings": True, "nar_ms": 190.0}}
        s["models"]["contention"] = {"alone": {"ms": {"median": 60.0}},
                                     "limited": {"reading": {"ms": {"median": 90.0}}, "omp_set": True},
                                     "unlimited": {"reading": {"ms": {"median": 240.0}}}}
        s["engine"] = {"summary": {"default": {"threads": 2, "eval_tok_per_s": rate}, "best_threads": 2},
                       "version": {"first_ms": 900.0, "next_ms": 40.0}}
        return s

    rows = port_speed.compare_table([system("windows", 72.0, "aaa", True, 10.7),
                                     system("macos", 60.0, "aaa", False, 7.7)]).splitlines()
    assert "| Readers alone: charspot as read here (ms a crop) | 72.0 | 60.0 (0.83) |" in rows
    assert "| charspot's layout here | channels_last | plain |" in rows
    assert any(r.startswith("| ... while LaMa's pass runs on one thread (ms) | 90.0 |") for r in rows)
    assert any(r.startswith("| Engine threads: llama.cpp's own count | 2 | 2") for r in rows)
    said = port_speed.notes([system("windows", 72.0, "aaa", True, 10.7), system("linux", 58.0, "aaa", True, 12.9)])
    assert "charspot read the test crops alike on linux, windows." in said
    said = port_speed.notes([system("windows", 72.0, "aaa", True, 10.7), system("macos", 60.0, "bbb", False, 7.7)])
    assert any(n.startswith("charspot read the test crops differently") for n in said)


def test_a_system_s_files_joined_and_its_table(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    port_speed.write_json(tmp_path / port_speed.FACTS, {"system": "linux", "cpu": "x", "logical": 4, "physical": 2})
    port_speed.write_json(tmp_path / "leg-canned.json", _system("linux", 900.0)["legs"]["canned"])
    port_speed.write_json(tmp_path / port_speed.SCREEN, {"capture": {"ms": {"median": 3.25}},
                                                         "layer": {"started": False, "failure": "no compositor"}})
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert port_speed.main(["table", "--dir", str(tmp_path), "--summary"]) == 0
    joined = json.loads((tmp_path / "port-speed-linux.json").read_text("utf-8"))
    assert joined["system"] == "linux" and joined["facts"]["cores"] == "4 / 2" and "canned" in joined["legs"]
    text = summary.read_text("utf-8")
    assert "| Capture of the window (ms) | 3.2 |" in text and "the layer did not start: no compositor" in text
    out = tmp_path / "all.json"
    assert port_speed.main(["compare", str(tmp_path / "port-speed-linux.json"), "--out", str(out)]) == 0
    assert json.loads(out.read_text("utf-8"))["systems"][0]["system"] == "linux"
    capsys.readouterr()


# ------------------------------------------------------------------ screens_read.py's record of the run
def test_screens_read_takes_the_seed_the_translator_s_place_and_a_run_record(tmp_path):
    picture = tmp_path / "p1.png"
    from PIL import Image

    Image.new("RGB", (32, 32), "white").save(picture)
    with pytest.raises(SystemExit, match="one translator"):  # (the options are known: it stops at the translator)
        screens_read.main([str(picture), "--seed", "3", "--translator-device", "cpu", "--run-out",
                           str(tmp_path / "run.json")])
    translator = SimpleNamespace(stats_log=[{"eval_count": 9, "eval_duration": 3e9}, {"eval_count": 4,
                                            "eval_duration": 1e9, "prompt_eval_count": 8,
                                            "prompt_eval_duration": 2e9}],
                                 model="m", seed=3)
    readers = SimpleNamespace(placement=SimpleNamespace(device="cpu", why="no-gpu", room=None, error=""),
                              cpt_placement=None, third="cpt")
    record = screens_read.run_record(translator, SimpleNamespace(translator_device="cpu", ocr_threads=0), readers,
                                     1.234, 1, canned_ms=5)
    assert record["speed"]["requests"] == 1 and record["speed"]["eval_tok_per_s"] == 4.0  # (the warm-up left out)
    assert record["load_s"] == 1.23 and record["canned_ms"] == 5 and record["seed"] == 3
    assert record["readers"]["charspot_nar"] == {"device": "cpu", "why": "no-gpu", "room": None, "error": ""}
    assert record["readers"]["cpt"] is None and "launch" not in record
    json.dumps(record)


# ------------------------------------------------------------------ the workflow
def _workflow() -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(WORKFLOW.read_text("utf-8"))


needs_workflow = pytest.mark.skipif(not WORKFLOW.is_file(), reason="no .github here (GitHub's ZIP leaves it out)")


def _runs(job: dict) -> str:
    return "\n".join(step.get("run", "") for step in job["steps"])


@needs_workflow
def test_the_workflow_runs_on_a_ci_push_marked_speed_or_by_hand_with_read_only_rights():
    wf = _workflow()
    on = wf.get("on", wf.get(True))
    assert on["push"]["branches"] == ["ci/**"] and "workflow_dispatch" in on
    assert wf["permissions"] == {"contents": "read"}
    jobs = wf["jobs"]
    assert set(jobs) == {"bridge", "windows", "linux", "macos", "compare"}
    assert "[speed]" in jobs["bridge"]["if"] and "workflow_dispatch" in jobs["bridge"]["if"]
    for name in ("windows", "linux", "macos"):
        assert jobs[name]["needs"] == "bridge" and jobs[name]["timeout-minutes"] <= 50
        for command in ("port_speed.py models", "port_speed.py engine", "port_speed.py screen", "port_speed.py pages"):
            steps = [s for s in jobs[name]["steps"] if command in s.get("run", "")]
            assert steps and all(s.get("timeout-minutes") for s in steps), (name, command)
    assert jobs["windows"]["runs-on"] == "windows-2025" and jobs["linux"]["runs-on"] == "ubuntu-latest"
    assert jobs["macos"]["runs-on"] == "macos-latest"
    assert all(b < 128 for b in WORKFLOW.read_bytes())


@needs_workflow
def test_no_model_is_downloaded_the_others_restore_cross_system_copies_of_main_s_caches():
    wf = _workflow()
    text = WORKFLOW.read_text("utf-8")
    assert "--models-dir" not in text and "--translator-for" not in text and "--plamo-agreed" not in text
    assert "huggingface" not in text.lower() and "--engine cuda" not in text
    bridge = wf["jobs"]["bridge"]["steps"]
    saves = [s for s in bridge if s.get("uses", "").startswith("actions/cache/save@")]
    assert [s["with"]["path"] for s in saves] == ["models", "models/translators"]  # (the models first)
    assert all(s["with"]["enableCrossOsArchive"] is True and s["with"]["key"].startswith("${{ steps.keys.outputs.xos_")
               for s in saves)
    assert all("make_" in s["if"] for s in saves)
    # the 2.9 GB of copies are written only by a push to a ci branch whose commit message asks for a speed run and for
    # its caches - never by a run started by hand, on main neither
    assert wf["env"]["MAKE_CACHES"] == (
        "${{ github.event_name == 'push' && startsWith(github.ref, 'refs/heads/ci/') && "
        "contains(github.event.head_commit.message, '[speed]') && "
        "contains(github.event.head_commit.message, '[caches]') }}")
    assert "refs/heads/main" not in text and "workflow on main" not in text
    for name in ("linux", "macos"):
        job = wf["jobs"][name]
        assert job["if"] == "needs.bridge.outputs.xos_models == 'true'"
        restores = [s for s in job["steps"] if s.get("uses", "").startswith("actions/cache/restore@")]
        assert [s["with"]["path"] for s in restores] == ["models", "models/translators"]
        assert all(s["with"]["enableCrossOsArchive"] is True and "xos_" in s["with"]["key"] for s in restores)
        assert "setup_models.py --engine cpu --brief" in _runs(job)  # (the pinned CPU build, downloaded)
    windows = wf["jobs"]["windows"]["steps"]
    keys = [s["with"]["key"] for s in windows if s.get("uses", "").startswith("actions/cache/restore@")]
    assert keys == ["${{ needs.bridge.outputs.pip_key }}", "${{ needs.bridge.outputs.models_key }}",
                    "${{ needs.bridge.outputs.translator_key }}", "${{ needs.bridge.outputs.engine_key }}"]
    assert not any(s.get("uses", "").startswith("actions/cache/save@") for name in ("windows", "linux", "macos")
                   for s in wf["jobs"][name]["steps"])


@needs_workflow
def test_the_three_systems_run_the_same_tool_with_the_same_pages_and_keep_numbers_only():
    wf = _workflow()
    for name in ("windows", "linux", "macos"):
        job = wf["jobs"][name]
        runs = _runs(job)
        for command in ("port_speed.py facts --dir port-speed", "port_speed.py models --dir port-speed",
                        "--leg canned --canned 1 --rounds", "--leg engine-cpu --engine --translator-device cpu",
                        "port_speed.py engine --dir port-speed --seed",
                        "port_speed.py screen --dir port-speed", "port_speed.py table --dir port-speed --summary",
                        "tools/fetch_openmantra.py --target"):
            assert command in runs, (name, command)
        # the threads' measurement: with the translation program only, before the pages with the model (the
        # program's first start on the system is its own figure), its failure not the job's
        names = [s.get("name") for s in job["steps"]]
        threads = next(s for s in job["steps"] if "port_speed.py engine " in s.get("run", ""))
        assert "steps.translator.outputs.cache-hit == 'true'" in threads["if"] and threads["continue-on-error"] is True
        cpu_pages = next(s for s in job["steps"] if "--leg engine-cpu" in s.get("run", ""))
        assert names.index(threads["name"]) < names.index(cpu_pages["name"])
        assert runs.count("--titles") == runs.count("--per-title") == runs.count("--root") >= 2
        keep = [s for s in job["steps"] if s.get("uses", "").startswith("actions/upload-artifact@")]
        assert len(keep) == 1 and keep[0]["with"]["path"] == "port-speed/"
        assert keep[0]["with"]["name"] == f"port-speed-{name}"
    assert "--leg engine-gpu --engine --translator-device gpu" in _runs(wf["jobs"]["macos"])
    compare = wf["jobs"]["compare"]
    assert compare["needs"] == ["bridge", "windows", "linux", "macos"]
    assert "port_speed.py compare" in _runs(compare)
    text = WORKFLOW.read_text("utf-8")
    for forbidden in ("standin_e2e", "runner_evidence", "runner_desktop", ".github/gpu-checks"):
        assert forbidden not in text
