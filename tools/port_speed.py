"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: how fast TASlation reads and letters a page on this system, numbers only,
measured the same way on Windows, Linux and macOS, so that GitHub's three runners can be set side by side
(.github/workflows/port-speed.yml; docs/DEVELOPMENT.md, "How fast the port is, against Windows").

Every subcommand writes one JSON file into the folder ``--dir`` and prints what it found; ``table`` joins them into the
system's ``port-speed-<system>.json`` with a Markdown table, ``compare`` sets several systems' files side by side.

* ``facts``: the machine - the system and its release, the processor's model, its logical and physical cores, the
  memory -, Python, PyTorch (its version, its threads, MKL, oneDNN, OpenMP, its parallel backend, MPS built and
  available), Apple silicon's GPU as Metal names it (macOS), the translation program installed (its release and kind)
  and whether the translation model's file is there; on GitHub's runners the runner's system, architecture and image.
* ``models``: the layout model and LaMa alone, each loaded on the processor as the page loads it (`mpscheck._maker`)
  and run on mpscheck's own inputs (numpy's arithmetic: the same bytes on every computer) ``--repeats`` times after a
  first run: the load, the first run, the median and p90 of the others. LaMa once more on one thread - what its pass
  after the page takes (`render.artwork._omp_threads`) -; both on Apple silicon's GPU too where MPS is available.
  Then the three readers alone (`bench_readers`) on the crops of the repository's own test pages, at torch's count of
  threads and on one: charspot in each way of doing its depthwise layers (`charspot_configs`: with oneDNN where torch
  has it, and as a torch without it - channels-last, plain, unfold), how those layers were done and a profile of its
  operators; nar and the third reader; a digest of what each read. And the reading while LaMa's pass after the page
  runs on another thread (`bench_contention`): alone, with the pass limited to one thread of OpenMP's as TASlation
  limits it, and unlimited.
* ``engine`` (TASlation's translation model on the processor; refused where another TASlation runs, but on GitHub's
  runners): the program's first start and its next (``--version``), then the lines of the test pages translated with
  each thread count (`thread_counts`: none given - llama.cpp's own choice, as TASlation starts it -, 1, the
  performance, physical and logical cores), each in a process and a server of its own (``engine-run``): the threads it
  computes on, tokens written and read a second, the start (and Metal's library on macOS).
* ``pages``: the public sample pages (OpenMantra, CC BY-NC 4.0: fetched by tools/fetch_openmantra.py into ``--root``,
  never kept in the repository, a cache or an artifact) read as the window reads the page on show, by
  tools/screens_read.py in a process of its own (`Pipeline.page_on_show`: the lines sent to the translator as they
  are read, a spread's next unit read beside, the page lettered as its lines come; no cache; the analysis log on):
  ``--titles`` titles in the dataset's order, ``--per-title`` pages of each after its first ``--skip`` (the same
  pages everywhere), read ``--rounds`` times. The translator is one of two: ``--canned MS``, a canned server that
  answers each line after MS ms (tools/canned_engine.py: no model, the same answers everywhere - what reading and
  lettering cost, the model's work aside), or ``--engine``, TASlation's own (llama-server, started for the run with
  the settings' launch on ``--translator-device``, the sampling seed ``--seed`` for every request). Per page the
  analysis log's numbers (`taslation.analysis`): its time, the first lettering's, each stage's (fingerprint, detect,
  ocr - the reading, its order and the rooms -, translate, render), the helpers' times, the readers' calls and their
  ms, the requests and their ms, the regions; with the engine the server's own counts (tokens and tokens a second,
  `openmantra_eval.speed_of`), its start, its command line and its lines about the processor. The first page read is
  kept apart (the process's first: torch's first runs), the medians are of the others.
* ``screen`` (GitHub's runners alone - it opens windows and lays TASlation's layer over one): a stand-in viewer, a Tk
  window of a Python of its own (the ``standin`` subcommand) showing one of two made-up pictures, and from this
  process the system's own services as the window uses them (`taslation.capture`'s seam): the capture of its window
  (``capture_window``: the first, and the median of the next ones), the time from the stand-in told to show the other
  picture to the capture showing it and to the first frame after the command (at the capture's usual interval and at
  the one the window takes while the lettering lies over the viewer), and the see-through layer (`capture.layer`)
  over it: patches handed over for the page on show, the time until they show, until they are hidden once the other
  picture shows and until they show again when it comes back; its own counts (draws and their ms, compares and their
  ms, frames, looks).
* ``table``: this system's files joined (``port-speed-<system>.json``) and its table printed (``--summary``: also
  appended to GitHub's step summary). ``compare``: the systems' files side by side, each figure also as a share of
  Windows' (a time above 1.0 is slower than Windows'; a rate - tokens a second - above 1.0 is faster).

NUMBERS ONLY: no text of a page, read or translated, no title's name and no file's name is printed or written (a page
is its title's place in the dataset and its page index); the pictures stay in memory. Nothing goes over the network
but the engine's server on this computer (screens_read.py and every subcommand that loads a model install the socket
guard). The commands that start something - ``pages`` (readers, a translator), ``engine`` (a translator) and
``screen`` (windows) - refuse where another TASlation runs, as screens_read.py does, but on GitHub's runners
(``GITHUB_ACTIONS``), where nothing else runs; ``screen`` runs there alone. A digest of readings (`digest`) is no
text: it says only whether two runs read the same.

    python tools/port_speed.py facts --dir speed
    python tools/port_speed.py models --dir speed
    python tools/port_speed.py pages --dir speed --leg canned --canned 1 --rounds 2 --root <dataset>
    python tools/port_speed.py pages --dir speed --leg engine-cpu --engine --translator-device cpu --seed 1 --root <dataset>
    python tools/port_speed.py screen --dir speed
    python tools/port_speed.py engine --dir speed --seed 1
    python tools/port_speed.py table --dir speed --summary
    python tools/port_speed.py compare windows/port-speed-windows.json linux/port-speed-linux.json --summary
"""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
TOOLS = Path(__file__).resolve().parent
for _p in (ROOT, TOOLS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

VERSION = 2
FACTS, MODELS, SCREEN, ENGINE = "facts.json", "models.json", "screen.json", "engine.json"
SYSTEMS = {"win32": "windows", "linux": "linux", "darwin": "macos"}
ORDER = ("windows", "linux", "macos")  # the systems' order in a comparison (Windows first: the others against it)
REPEATS = 5  # runs of a model after its first (`models`)
TITLES, SKIP, PER_TITLE = 3, 2, 2  # the pages read (`pick_pages`): 6, none of them a title's cover or its first page
STAGES = ("fingerprint", "detect", "detect_held", "ocr", "translate", "render", "early_look", "shown_before")
TOP_HELPERS = 8  # the helpers kept in a leg's summary, by their time
LEG_TIMEOUT_S = 1500  # screens_read.py's run at the most
# the see-through layer's counts kept (`capture.seethrough.SeeThrough.counts`)
LAYER_COUNTS = ("draws", "draw_ms", "compares", "compare_ms", "same", "frames", "looks", "errors")

# the stand-in viewer (`standin_main`) and the screen's measurement (`screen_main`)
STANDIN_TITLE = "TASlation speed stand-in"
# the canvas and its place, in the screen's units: with its title bar above the taskbar of a 1024 x 768 screen
# (Windows' runner unless set otherwise) and below macOS's menu bar on the macOS runner's 1024 x 768
STANDIN_SIZE = (480, 600)
STANDIN_AT = (100, 40)
CAPTURES = 30  # captures timed after the first
FLIPS = 10  # changes of picture timed at each interval
LAYER_FLIPS = 8  # pages away and back with the layer over the stand-in
SETTLE_S = 0.25  # rest after each change
WAIT_S = 5.0  # the longest wait for one change to show
STANDIN_START_S = 30.0

# the readers alone (`bench_readers`, `bench_contention`): the crops of the repository's own test pages
# (tests/fixtures: the project's invented pages and their lettering boxes, as tests/test_offline_real_ocr.py crops them)
FIXTURE_PAGES = ("sample_page", "sample_page2")
CROP_MARGIN = 12
READER_REPEATS = 2  # timed rounds over the crops after a first (`_reads`)
PROFILE_TOP = 10  # torch's operators kept from a profile, by their own time
DIGEST_HEX = 12  # the hex digits kept of a readings' SHA-256 (`digest`: the texts themselves are never kept)
# the translation program's threads (`engine_main`): the fixture pages' lines translated ENGINE_ROUNDS times with
# each count (`thread_counts`), each in a process and a server of its own
ENGINE_ROUNDS = 1
ENGINE_TIMEOUT_S = 600
N_THREADS = re.compile(r"\bn_threads\s*=\s*(\d+)")
METAL_LIBRARY = re.compile(r"ggml_metal_library_init: loaded in ([0-9.]+) sec")


# ------------------------------------------------------------------ numbers
def _quantile(ordered: Sequence[float], q: float) -> float:
    """The *q* quantile of the sorted *ordered*, linear between the closest ranks (numpy's default)."""
    if len(ordered) == 1:
        return ordered[0]
    pos = q * (len(ordered) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)


def stats(values: Iterable[Any], digits: int = 1) -> dict[str, Any]:
    """Count, median, p90, min, max and mean of the numbers among *values* (None and what is no finite number left
    out); ``{"n": 0}`` for none."""
    got: list[float] = []
    for v in values:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        if math.isfinite(float(v)):
            got.append(float(v))
    if not got:
        return {"n": 0}
    got.sort()
    return {"n": len(got), "median": round(_quantile(got, 0.5), digits), "p90": round(_quantile(got, 0.9), digits),
            "min": round(got[0], digits), "max": round(got[-1], digits), "mean": round(sum(got) / len(got), digits)}


def system_name(name: str | None = None) -> str:
    """"windows", "linux" or "macos" for the platform *name* (`sys.platform` by default); another as it is."""
    name = sys.platform if name is None else name
    return SYSTEMS.get(name, "linux" if name.startswith("linux") else name)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def read_lines(path: Path) -> list[dict[str, Any]]:
    """The JSON lines of *path* that are objects (none where it cannot be read)."""
    out: list[dict[str, Any]] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return out
    for line in text.splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            out.append(value)
    return out


def _state_dir_of_its_own() -> None:
    """TASLATION_STATE_DIR given a temporary folder where none is named, before the settings are read: the tool's
    state is never the program's own (``~/.taslation``); and the socket guard installed (`taslation.netguard`: no
    host but this computer's loopback, as in the program's own process), before anything heavy is imported."""
    if not (os.environ.get("TASLATION_STATE_DIR") or os.environ.get("SELFTRANS_STATE_DIR")):
        os.environ["TASLATION_STATE_DIR"] = tempfile.mkdtemp(prefix="taslation-port-speed-")
    from taslation import netguard

    netguard.install()


def on_a_runner() -> bool:
    return os.environ.get("GITHUB_ACTIONS") == "true"


# ------------------------------------------------------------------ facts
def cpu_from_cpuinfo(text: str) -> tuple[str, int | None]:
    """(the processor's model, its physical cores) from Linux's /proc/cpuinfo: the first ``model name`` (else
    ``Hardware`` / ``Processor``, as arm boards name it) and the distinct (``physical id``, ``core id``) pairs (None
    where the file names none)."""
    model = ""
    cores: set[tuple[str, str]] = set()
    physical = core = None
    for line in text.splitlines() + [""]:
        key, _sep, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if not line.strip():
            if core is not None:
                cores.add((physical or "0", core))
            physical = core = None
            continue
        if key == "model name" and not model:
            model = value
        elif key in ("hardware", "processor") and not model and value and not value.isdigit():
            model = value
        elif key == "physical id":
            physical = value
        elif key == "core id":
            core = value
    return model, (len(cores) or None)


def memory_from_meminfo(text: str) -> int | None:
    """The memory in bytes from Linux's /proc/meminfo (``MemTotal``, in kB); None without it."""
    found = re.search(r"^MemTotal:\s+(\d+)\s*kB", text, re.MULTILINE)
    return int(found.group(1)) * 1024 if found else None


def _run_quietly(args: Sequence[str], timeout: float = 30.0) -> str:
    """What *args* printed (empty where it could not run); no console window on Windows."""
    try:
        done = subprocess.run(list(args), capture_output=True, text=True, timeout=timeout,
                              creationflags=0x08000000 if sys.platform == "win32" else 0)
    except (OSError, ValueError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def _processor_here() -> dict[str, Any]:
    """The processor's model, its physical cores (on Apple silicon its performance cores too) and the memory, as this
    system tells them."""
    model, physical, memory, performance = "", None, None, None
    if sys.platform.startswith("linux"):
        try:
            model, physical = cpu_from_cpuinfo(Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace"))
            memory = memory_from_meminfo(Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace"))
        except OSError:
            pass
    elif sys.platform == "darwin":
        model = _run_quietly(["sysctl", "-n", "machdep.cpu.brand_string"])
        said = _run_quietly(["sysctl", "-n", "hw.physicalcpu"])
        physical = int(said) if said.isdigit() else None
        said = _run_quietly(["sysctl", "-n", "hw.memsize"])
        memory = int(said) if said.isdigit() else None
        said = _run_quietly(["sysctl", "-n", "hw.perflevel0.physicalcpu"])  # (Apple silicon's performance cores)
        performance = int(said) if said.isdigit() else None
    elif sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                model = str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
        except OSError:
            pass
        said = _run_quietly(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                             "(Get-CimInstance Win32_Processor | Measure-Object -Property NumberOfCores -Sum).Sum"],
                            60.0)
        physical = int(said) if said.isdigit() else None
        try:
            import ctypes
            from ctypes import wintypes

            class Status(ctypes.Structure):
                _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

            status = Status()
            status.dwLength = ctypes.sizeof(Status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                memory = int(status.ullTotalPhys)
        except (OSError, AttributeError):
            pass
    return {"cpu": " ".join(model.split()), "physical": physical, "performance": performance,
            "memory_gb": round(memory / 2 ** 30, 1) if memory else None}


def torch_facts() -> dict[str, Any]:
    """PyTorch as this process has it: its version, threads, MKL, oneDNN, OpenMP, its parallel backend's lines, CUDA
    and MPS (built, available)."""
    try:
        import torch
    except Exception as e:  # noqa: BLE001 - said, not raised
        return {"error": type(e).__name__}
    out: dict[str, Any] = {"version": str(torch.__version__), "threads": torch.get_num_threads(),
                           "interop_threads": torch.get_num_interop_threads()}
    for name, ask in (("mkl", lambda: torch.backends.mkl.is_available()),
                      ("mkldnn", lambda: torch.backends.mkldnn.is_available()),
                      ("openmp", lambda: torch.backends.openmp.is_available()),
                      ("cuda", lambda: torch.cuda.is_available()),
                      ("mps_built", lambda: torch.backends.mps.is_built()),
                      ("mps_available", lambda: torch.backends.mps.is_available())):
        try:
            out[name] = bool(ask())
        except Exception:  # noqa: BLE001 - not in this build
            out[name] = None
    try:
        lines = [" ".join(line.split()) for line in torch.__config__.parallel_info().splitlines()]
        out["parallel"] = [line[:200] for line in lines if line and not set(line) <= {"-"}][:10]
    except Exception:  # noqa: BLE001
        out["parallel"] = None
    try:  # (the OpenMP libraries whose per-thread count LaMa's later pass sets: `render.artwork.openmp_libraries`)
        from taslation.render import artwork

        out["openmp_libraries"] = [path.name for path in artwork.openmp_libraries()]
    except Exception as e:  # noqa: BLE001
        out["openmp_libraries"] = {"error": type(e).__name__}
    try:
        from taslation.ocr import charspot

        out["charspot_layout"] = charspot.cpu_layout()
    except Exception as e:  # noqa: BLE001
        out["charspot_layout"] = {"error": type(e).__name__}
    return out


def runner_facts() -> dict[str, Any]:
    """GitHub's runner as its variables name it (nothing off a runner)."""
    names = {"os": "RUNNER_OS", "arch": "RUNNER_ARCH", "image": "ImageOS", "image_version": "ImageVersion"}
    return {k: os.environ[v] for k, v in names.items() if os.environ.get(v)}


def program_facts() -> dict[str, Any]:
    """The translation program installed (its release and GPU kind, `llama_server.engine_kind`), whether the
    translation model's file is in the models folder, Apple silicon's GPU as Metal names it."""
    out: dict[str, Any] = {}
    try:
        import openmantra_eval
        from taslation import applegpu, llama_server
        from taslation.config import REPO_DIR, Settings
        from taslation.translate import models

        s = Settings()
        exe = llama_server.find_engine(REPO_DIR, getattr(s, "engine_path", "") or None)
        out["program"] = openmantra_eval.engine_release(s) if exe is not None else ""
        out["kind"] = llama_server.engine_kind(exe) if exe is not None else ""
        out["model_installed"] = models.model_file(models.PLAMO, s.models_dir) is not None
        out["apple_gpu"] = {"name": applegpu.name(), "mib": applegpu.capacity_mib()} if sys.platform == "darwin" else None
    except Exception as e:  # noqa: BLE001 - said, not raised
        out["error"] = type(e).__name__
    return out


def machine_facts() -> dict[str, Any]:
    return {"tool": "port_speed", "v": VERSION, "system": system_name(), "platform": platform.platform(),
            "machine": platform.machine(), "python": platform.python_version(), "logical": os.cpu_count(),
            **_processor_here(), "torch": torch_facts(), "runner": runner_facts(), "program": program_facts()}


# ------------------------------------------------------------------ models
def _timed_runs(make: Callable[[str], Any], device: str, given: Sequence[Any], repeats: int,
                threads: int | None = None) -> dict[str, Any]:
    """The model *make* builds on *device* (on *threads* of torch's, else its own count): its load, its first run on
    *given*, then *repeats* runs (ms)."""
    import gc

    import torch

    held = torch.get_num_threads()
    model = None
    try:
        if threads:
            torch.set_num_threads(int(threads))
        began = time.perf_counter()
        model = make(device)
        load_s = time.perf_counter() - began
        times = []
        for _ in range(repeats + 1):
            began = time.perf_counter()
            model.raw(*given)
            times.append(1000 * (time.perf_counter() - began))
        return {"device": device, "threads": torch.get_num_threads(), "load_s": round(load_s, 2),
                "first_ms": round(times[0], 1), "runs_ms": stats(times[1:])}
    except Exception as e:  # noqa: BLE001 - said, the others go on
        return {"device": device, "error": f"{type(e).__name__}: {' '.join(str(e).split())[:200]}"}
    finally:
        torch.set_num_threads(held)
        del model
        gc.collect()


def bench_models(models_dir: Path, repeats: int) -> dict[str, Any]:
    """The layout model and LaMa on mpscheck's inputs (`_timed_runs`): on the processor, LaMa also on one thread, and
    on Apple silicon's GPU where MPS is available."""
    import torch

    from taslation import mpscheck, torchdev

    mps = False
    try:
        mps = bool(torch.backends.mps.is_available())
    except Exception:  # noqa: BLE001
        pass
    out: dict[str, Any] = {"v": VERSION, "repeats": repeats, "threads": torch.get_num_threads()}
    for part in (mpscheck.LAYOUT, mpscheck.LAMA):
        name = "lama" if part == mpscheck.LAMA else "layout"
        if not all(p.is_file() for p in mpscheck.files_of(part, models_dir)):
            out[name] = {"missing": True}
            continue
        given = mpscheck.lama_input() if part == mpscheck.LAMA else (mpscheck.layout_page(),)
        make = mpscheck._maker(part, models_dir)
        record: dict[str, Any] = {"cpu": _timed_runs(make, "cpu", given, repeats)}
        if part == mpscheck.LAMA:
            record["cpu_1_thread"] = _timed_runs(make, "cpu", given, repeats, threads=1)
        if mps:
            with torchdev.serial(torchdev.MPS):
                record["mps"] = _timed_runs(make, torchdev.MPS, given, repeats)
            torchdev.empty_cache()
        out[name] = record
        print(f"{name}: " + "; ".join(f"{k} {v.get('runs_ms', {}).get('median', v.get('error', '?'))} ms"
                                      for k, v in record.items()), flush=True)
    return out


# ------------------------------------------------------------------ the readers alone
def fixture_boxes(root: Path = ROOT) -> list[tuple[str, tuple[int, int, int, int]]]:
    """(page, lettering box) of the repository's own test pages (`FIXTURE_PAGES`), in their files' order."""
    out = []
    for name in FIXTURE_PAGES:
        data = json.loads((root / "tests" / "fixtures" / f"{name}.json").read_text(encoding="utf-8"))
        out.extend((name, tuple(int(v) for v in b["text_box"])) for b in data["bubbles"])
    return out


def fixture_crops(root: Path = ROOT) -> list[Any]:
    """The crops of `fixture_boxes`, `CROP_MARGIN` px round each (PIL images, in memory)."""
    from PIL import Image

    pages: dict[str, Any] = {}
    crops = []
    for name, (x0, y0, x1, y1) in fixture_boxes(root):
        if name not in pages:
            pages[name] = Image.open(root / "tests" / "fixtures" / f"{name}.png").convert("RGB")
        crops.append(pages[name].crop((x0 - CROP_MARGIN, y0 - CROP_MARGIN, x1 + CROP_MARGIN, y1 + CROP_MARGIN)))
    return crops


def fixture_lines(root: Path = ROOT) -> list[str]:
    """The lines of the repository's own test pages (their fixture files' texts): what the translation program is
    given in `engine_run_main`. Never printed nor written."""
    lines = []
    for name in FIXTURE_PAGES:
        data = json.loads((root / "tests" / "fixtures" / f"{name}.json").read_text(encoding="utf-8"))
        lines.extend(str(b["text"]) for b in data["bubbles"])
    return lines


def digest(texts: Sequence[str]) -> str:
    """The first `DIGEST_HEX` hex digits of the SHA-256 of *texts* joined: whether two runs read the same, without
    the readings."""
    import hashlib

    return hashlib.sha256("\x1f".join(texts).encode("utf-8")).hexdigest()[:DIGEST_HEX]


class _Threads:
    """torch's threads set to *count* while the block runs (None: left as they are), its own count back after it."""

    def __init__(self, count: int | None):
        self.count, self.held = count, None

    def __enter__(self) -> "_Threads":
        import torch

        self.held = torch.get_num_threads()
        if self.count:
            torch.set_num_threads(int(self.count))
        return self

    def __exit__(self, *_exc: Any) -> None:
        import torch

        torch.set_num_threads(self.held)


def _reads(read: Callable[[Any], str], crops: Sequence[Any], repeats: int) -> dict[str, Any]:
    """*read* over *crops* once (the first round: its ms a crop and the readings' `digest`), then *repeats* rounds
    timed: their ms a crop."""
    first, texts = [], []
    for crop in crops:
        began = time.perf_counter()
        texts.append(read(crop))
        first.append(1000 * (time.perf_counter() - began))
    times = []
    for _ in range(repeats):
        for crop in crops:
            began = time.perf_counter()
            read(crop)
            times.append(1000 * (time.perf_counter() - began))
    return {"first_round_ms": stats(first), "ms": stats(times), "readings": digest(texts)}


def _profile(run: Callable[[], Any]) -> dict[str, Any]:
    """torch's profile of *run* on the processor: its operators' own time in all, and the `PROFILE_TOP` that took
    most ([name, ms, calls])."""
    try:
        from torch.profiler import ProfilerActivity, profile

        with profile(activities=[ProfilerActivity.CPU]) as prof:
            run()
        events = list(prof.key_averages())
        events.sort(key=lambda e: -float(e.self_cpu_time_total))
        return {"self_ms": round(sum(float(e.self_cpu_time_total) for e in events) / 1000, 1),
                "top": [[str(e.key)[:80], round(float(e.self_cpu_time_total) / 1000, 1), int(e.count)]
                        for e in events[:PROFILE_TOP]]}
    except Exception as e:  # noqa: BLE001 - said, the others go on
        return {"error": f"{type(e).__name__}: {' '.join(str(e).split())[:200]}"}


def _without_onednn(off: bool) -> Any:
    """A block with torch's oneDNN switched off where *off* (as a torch built without it convolves), else nothing."""
    import contextlib
    import warnings

    import torch

    if not off:
        return contextlib.nullcontext()
    stack = contextlib.ExitStack()
    stack.enter_context(warnings.catch_warnings())
    warnings.simplefilter("ignore")
    stack.enter_context(torch.backends.mkldnn.flags(enabled=False))
    return stack


def charspot_configs(onednn: bool) -> list[tuple[str, str, bool]]:
    """(name, layout, oneDNN on) of charspot's runs in `bench_readers`: with oneDNN where torch has it (the layout
    TASlation takes there); and as a torch without it reads - channels-last (what TASlation took everywhere before:
    the convolution one channel at a time), the usual layout with torch's own depthwise kernel where it has one
    (`charspot.PLAIN`, what TASlation takes there now), and with unfold alone (`charspot.UNFOLD`)."""
    from taslation.ocr import charspot

    out = [("channels_last+onednn", charspot.CHANNELS_LAST, True)] if onednn else []
    return out + [(charspot.CHANNELS_LAST, charspot.CHANNELS_LAST, False), (charspot.PLAIN, charspot.PLAIN, False),
                  (charspot.UNFOLD, charspot.UNFOLD, False)]


def app_config(onednn: bool, layout: str) -> str:
    """The name of the run of `charspot_configs` that reads as TASlation reads here (*layout*:
    `charspot.cpu_layout`)."""
    return "channels_last+onednn" if onednn and layout == "channels_last" else layout


def bench_readers(models_dir: Path, repeats: int = READER_REPEATS) -> dict[str, Any]:
    """The three readers alone on the processor, on `fixture_crops`, at torch's own count of threads and on one
    (`_reads`): charspot in each of `charspot_configs` (how its depthwise convolutions are done, `depthwise_ways`;
    a profile of its operators, `_profile`), nar, and the third reader; whether each read what the others read
    (`digest`); ``summary``: the figures the table shows."""
    import torch

    from taslation import config
    from taslation.ocr import charspot

    crops = fixture_crops()
    onednn = bool(torch.backends.mkldnn.is_available())
    layout = charspot.cpu_layout()
    out: dict[str, Any] = {"crops": len(crops), "repeats": repeats, "threads": torch.get_num_threads(),
                           "onednn": onednn, "layout": layout, "app": app_config(onednn, layout)}
    runs: dict[str, Any] = {}
    for name, config_layout, with_onednn in charspot_configs(onednn):
        try:
            with _without_onednn(not with_onednn):
                engine = charspot.CharspotEngine(models_dir / config.OCR_CHARSPOT.dirname, layout=config_layout)
                record: dict[str, Any] = {"layout": config_layout, "onednn": with_onednn,
                                          "ways": charspot.depthwise_ways(engine._cpu_models[0])}

                def read(crop: Any, engine: Any = engine) -> str:
                    return engine.read_chars(crop).text

                for label, count in (("default", None), ("one_thread", 1)):
                    with _Threads(count):
                        record[label] = _reads(read, crops, repeats)
                record["profile"] = _profile(lambda: [read(c) for c in crops])
            del engine
        except Exception as e:  # noqa: BLE001 - said, the others go on
            record = {"layout": config_layout, "onednn": with_onednn, "error": f"{type(e).__name__}: {e}"[:300]}
        runs[name] = record
        print(f"charspot {name}: {_m(record, 'default', 'ms', 'median')} ms a crop, one thread "
              f"{_m(record, 'one_thread', 'ms', 'median')}; {record.get('ways')}", flush=True)
    out["charspot"] = runs
    others: dict[str, Any] = {}
    third = config.third_reader(models_dir)
    for name, model in (("nar", config.OCR_NAR), ("third", third)):
        if model is None or model.missing(models_dir):
            others[name] = {"missing": True}
            continue
        try:
            if model is config.OCR_NAR:
                from taslation.ocr.nar import NarEngine as Engine
            else:
                from taslation.ocr.cpt import CptEngine as Engine
            engine = Engine(models_dir / model.dirname)
            record = {"model": model.dirname}
            for label, count in (("default", None), ("one_thread", 1)):
                with _Threads(count):
                    record[label] = _reads(engine.read, crops, repeats)
            del engine
        except Exception as e:  # noqa: BLE001
            record = {"error": f"{type(e).__name__}: {e}"[:300]}
        others[name] = record
        print(f"{name}: {_m(record, 'default', 'ms', 'median')} ms a crop, one thread "
              f"{_m(record, 'one_thread', 'ms', 'median')}", flush=True)
    out.update(others)
    out["summary"] = readers_summary(out)
    return out


def readers_summary(out: dict[str, Any]) -> dict[str, Any]:
    """The figures of `bench_readers`' *out* the table shows: charspot as TASlation reads here and in each way, nar's
    and the third reader's ms a crop at torch's count and on one thread, and whether charspot's runs all read the same
    (`digest`)."""
    runs = out.get("charspot") or {}
    app = runs.get(out.get("app")) or {}
    got: dict[str, Any] = {
        "charspot_ms": _m(app, "default", "ms", "median"),
        "charspot_one_thread_ms": _m(app, "one_thread", "ms", "median"),
        "charspot_onednn_ms": _m(runs, "channels_last+onednn", "default", "ms", "median"),
        "charspot_channels_last_ms": _m(runs, "channels_last", "default", "ms", "median"),
        "charspot_plain_ms": _m(runs, "plain", "default", "ms", "median"),
        "charspot_unfold_ms": _m(runs, "unfold", "default", "ms", "median"),
        "charspot_plain_ways": _m(runs, "plain", "ways")}
    for name in ("nar", "third"):
        got[f"{name}_ms"] = _m(out, name, "default", "ms", "median")
        got[f"{name}_one_thread_ms"] = _m(out, name, "one_thread", "ms", "median")
    readings = {_m(r, label, "readings") for r in runs.values() for label in ("default", "one_thread")} - {None}
    got["charspot_same_readings"] = len(readings) == 1 if readings else None
    got["charspot_readings"] = next(iter(readings)) if len(readings) == 1 else None
    return got


def _pass_alone(lama: Any, given: Sequence[Any], limited: bool, runs: int = 2) -> dict[str, Any]:
    """LaMa run *runs* times on a thread of its own below normal priority, as the pass after the page runs it, set to
    one thread of OpenMP's where *limited* (`render.artwork._omp_threads`): its ms a run and the processor's cores it
    took (the process's processor time over the time, nothing else running)."""
    from taslation.render import artwork
    from taslation.threads import lower_priority

    result: dict[str, Any] = {}

    def go() -> None:
        try:
            lower_priority(for_good=True)
            if limited:
                result["omp_set"] = artwork._omp_threads(artwork.LATER_THREADS)
            cpu, wall = time.process_time(), time.perf_counter()
            for _ in range(runs):
                lama.raw(*given)
            took = time.perf_counter() - wall
            result["ms"] = round(1000 * took / runs, 1)
            result["cores"] = round((time.process_time() - cpu) / took, 2) if took > 0 else None
        except Exception as e:  # noqa: BLE001
            result["error"] = f"{type(e).__name__}: {e}"[:200]

    thread = threading.Thread(target=go, name="port-speed-pass-alone", daemon=True)
    thread.start()
    thread.join(600)
    return result


def bench_contention(models_dir: Path, repeats: int = READER_REPEATS) -> dict[str, Any]:
    """The reading while LaMa's pass after the page runs (`render.artwork`'s `_forward_later`: a thread of its own,
    below normal priority): charspot as TASlation reads here, on `fixture_crops`, alone, then with LaMa running over
    and over on another thread set to one thread of OpenMP's (*limited*: `artwork._omp_threads`, as the pass sets it)
    and with LaMa on torch's own count (*unlimited*); for each also the pass alone (`_pass_alone`: its ms and the cores
    it took) and the passes' ms while the reading ran. Which OpenMP libraries the limit found
    (`artwork.openmp_libraries`)."""
    from taslation import config, mpscheck
    from taslation.ocr import charspot
    from taslation.render import artwork
    from taslation.threads import lower_priority

    if not all(p.is_file() for p in mpscheck.files_of(mpscheck.LAMA, models_dir)):
        return {"missing": True}
    crops = fixture_crops()
    reader = charspot.CharspotEngine(models_dir / config.OCR_CHARSPOT.dirname)

    def read(crop: Any) -> str:
        return reader.read_chars(crop).text

    lama = mpscheck._maker(mpscheck.LAMA, models_dir)("cpu")
    given = mpscheck.lama_input()
    lama.raw(*given)  # (its first run apart)
    out: dict[str, Any] = {"libraries": [p.name for p in artwork.openmp_libraries()],
                           "alone": _reads(read, crops, repeats)}
    for name, limited in (("limited", True), ("unlimited", False)):
        record: dict[str, Any] = {"pass_alone": _pass_alone(lama, given, limited)}
        stop, began = threading.Event(), threading.Event()
        passes: list[float] = []
        said: dict[str, Any] = {}

        def loop(limited: bool = limited) -> None:
            try:
                lower_priority(for_good=True)
                if limited:
                    said["omp_set"] = artwork._omp_threads(artwork.LATER_THREADS)
                began.set()
                while not stop.is_set():
                    start = time.perf_counter()
                    lama.raw(*given)
                    passes.append(1000 * (time.perf_counter() - start))
            except Exception as e:  # noqa: BLE001
                said["error"] = f"{type(e).__name__}: {e}"[:200]
                began.set()

        thread = threading.Thread(target=loop, name="port-speed-pass", daemon=True)
        thread.start()
        began.wait(60)
        time.sleep(0.2)
        try:
            record["reading"] = _reads(read, crops, repeats)
        finally:
            stop.set()
            thread.join(600)
        record.update(said)
        record["passes_ms"] = stats(passes)
        out[name] = record
        print(f"reading while the pass runs ({name}): {_m(record, 'reading', 'ms', 'median')} ms a crop (alone "
              f"{_m(out, 'alone', 'ms', 'median')}); the pass alone {_m(record, 'pass_alone', 'ms')} ms on "
              f"{_m(record, 'pass_alone', 'cores')} cores", flush=True)
    return out


# ------------------------------------------------------------------ the translation program's threads
def thread_counts(logical: int | None, physical: int | None, performance: int | None = None) -> list[int]:
    """The thread counts `engine_main` runs the translation program with: 0 (none given: llama.cpp's own choice), 1,
    then Apple silicon's performance cores, the physical cores and the logical ones where they are more than one and
    not already among them."""
    counts = [0, 1]
    for n in (performance, physical, logical):
        if isinstance(n, int) and n > 1 and n not in counts:
            counts.append(n)
    return counts


def _engine_threads(count: int) -> None:
    """Every server this process starts given ``-t`` *count* (llama.cpp's threads; TASlation itself passes none), for
    the measurement alone: `llama_server.Launch.args` wrapped in this process."""
    from taslation import llama_server

    plain = llama_server.Launch.args

    def args(self: Any, exe: Any) -> list[str]:
        return [*plain(self, exe), "-t", str(int(count))]

    llama_server.Launch.args = args  # type: ignore[method-assign]


def parsed_threads(lines: Sequence[str] | None) -> int | None:
    """The threads the server says it computes on (its system line's ``n_threads = N``), None where none says it."""
    for line in lines or ():
        found = N_THREADS.search(str(line))
        if found:
            return int(found.group(1))
    return None


def metal_seconds(lines: Sequence[str] | None) -> float | None:
    """The seconds the server's Metal took to make its library (``ggml_metal_library_init: loaded in N sec``: on
    macOS its shaders compiled at each start), None where none says it."""
    for line in lines or ():
        found = METAL_LIBRARY.search(str(line))
        if found:
            return float(found.group(1))
    return None


def engine_run_main(args: argparse.Namespace) -> int:
    """(a process of its own, started by `engine_main`) The translation model on the processor with ``-t``
    ``args.threads`` (0: none given), started as TASlation starts it, its seed ``args.seed``: its start (the first
    request's seconds, and the server's own, `Engine.started_s`), then `fixture_lines` translated ``args.rounds``
    times - the server's counts of those requests (`openmantra_eval.speed_of`), their ms - and its log's lines about
    the start (`screens_read.start_lines`) and the processor (`openmantra_eval.launch_record`); written to ``args.out``.
    Numbers only."""
    _state_dir_of_its_own()
    import openmantra_eval
    import screens_read
    from taslation.config import Settings
    from taslation.translate.models import make_translator

    if args.threads > 0:
        _engine_threads(args.threads)
    s = Settings()
    s.translator_device = "cpu"
    s.validate()
    record: dict[str, Any] = {"threads": args.threads, "seed": args.seed}
    translator = None
    try:
        from taslation import llama_server
        from taslation.config import REPO_DIR
        from taslation.translate import models

        if llama_server.find_engine(REPO_DIR, getattr(s, "engine_path", "") or None) is None:
            raise RuntimeError("the translation program is not installed on this computer")
        wanted = models.by_id(models.wanted_name(s.translator_model, s.target_language))
        if wanted is None or models.model_file(wanted, s.models_dir) is None:
            raise RuntimeError("the translation model's file is not in the models folder")
        translator = make_translator(s, seed=args.seed)
        openmantra_eval._keep_stats(translator)
        began = time.monotonic()
        translator.translate_page(["こんにちは"])  # (the model's start, as screens_read.py's)
        record["load_s"] = round(time.monotonic() - began, 2)
        first = len(getattr(translator, "stats_log", None) or [])
        lines = fixture_lines()
        times = []
        for _ in range(args.rounds):
            began = time.monotonic()
            translator.translate_page(lines)
            times.append(1000 * (time.monotonic() - began))
        engine = getattr(translator, "engine", None)
        started = getattr(engine, "started_s", None)
        record.update({"lines": len(lines), "page_ms": stats(times), "started_s": round(float(started), 2)
                       if isinstance(started, (int, float)) else None,
                       "speed": openmantra_eval.speed_of(list(translator.stats_log)[first:]),
                       "launch": openmantra_eval.launch_record(translator, engine),
                       "start_lines": screens_read.start_lines(engine)})
        record["n_threads"] = parsed_threads([*(_m(record, "launch", "system") or ()), *(record["start_lines"] or ())])
        record["metal_library_s"] = metal_seconds(record["start_lines"])
    except Exception as e:  # noqa: BLE001 - what was measured is kept, the failure said
        record["error"] = f"{type(e).__name__}: {' '.join(str(e).split())[:300]}"
    finally:
        try:
            openmantra_eval.finish_engine()
        except Exception:  # noqa: BLE001
            pass
    write_json(Path(args.out), record)
    return 0 if "error" not in record else 1


def _version_runs(runs: int = 2) -> dict[str, Any]:
    """``llama-server --version`` run *runs* times as TASlation starts the program (`llama_server.child_env`): its ms
    each time - the first start of a program the system has not run before against the next (macOS looks a new program
    over at its first start)."""
    from taslation import llama_server
    from taslation.config import REPO_DIR

    exe = llama_server.find_engine(REPO_DIR, None)
    if exe is None:
        return {"missing": True}
    times, codes = [], []
    for _ in range(runs):
        began = time.perf_counter()
        try:
            done = subprocess.run([str(exe), "--version"], env=llama_server.child_env(exe, False),
                                  capture_output=True, timeout=300,
                                  creationflags=0x08000000 if sys.platform == "win32" else 0)
            codes.append(done.returncode)
        except (OSError, subprocess.SubprocessError) as e:
            codes.append(type(e).__name__)
        times.append(round(1000 * (time.perf_counter() - began), 1))
    return {"first_ms": times[0] if times else None, "next_ms": times[1] if len(times) > 1 else None, "ms": times,
            "exit": codes}


def engine_summary(runs: Sequence[dict[str, Any]], logical: int | None, physical: int | None,
                   performance: int | None = None) -> dict[str, Any]:
    """The runs of `engine_main` by their part: "default" (no ``-t``: the threads llama.cpp picked, as TASlation starts
    it), "one", "performance", "physical", "logical" - each its threads, tokens written and read a second, the lines'
    ms and the start's seconds; and the best count by tokens written."""
    by_count = {r.get("threads"): r for r in runs if isinstance(r, dict)}
    roles = {"default": 0, "one": 1, "performance": performance, "physical": physical, "logical": logical}
    out: dict[str, Any] = {}
    for role, count in roles.items():
        run = by_count.get(count)
        if run is None:
            continue
        out[role] = {"threads": run.get("n_threads") if count == 0 else count,
                     "eval_tok_per_s": _m(run, "speed", "eval_tok_per_s"),
                     "prompt_tok_per_s": _m(run, "speed", "prompt_tok_per_s"),
                     "page_ms": _m(run, "page_ms", "median"), "load_s": run.get("load_s"),
                     "started_s": run.get("started_s"), "metal_library_s": run.get("metal_library_s")}
    rated = [(r.get("eval_tok_per_s"), r.get("threads")) for r in out.values() if r.get("eval_tok_per_s")]
    out["best_threads"] = max(rated, key=lambda r: r[0])[1] if rated else None
    return out


def engine_main(args: argparse.Namespace) -> int:
    """The translation program's threads (`thread_counts`): `_version_runs`, then a process of `engine_run_main` for
    each count; written to ``engine.json`` with `engine_summary`. Refused where another TASlation runs (as
    screens_read.py), but on GitHub's runners."""
    import standin_viewer as sv  # (tools/: the look at what else runs)

    refused = sv.refuse_beside_running("port_speed engine", on_a_runner() or args.beside_a_running_one)
    if refused is not None:
        return refused
    _state_dir_of_its_own()
    folder = Path(args.dir)
    here = _processor_here()
    logical, physical, performance = os.cpu_count(), here.get("physical"), here.get("performance")
    out: dict[str, Any] = {"v": VERSION, "system": system_name(), "logical": logical, "physical": physical,
                           "performance": performance, "seed": args.seed, "rounds": args.rounds,
                           "version": _version_runs()}
    runs = []
    for count in thread_counts(logical, physical, performance):
        path = folder / f"engine-t{count}.json"
        path.unlink(missing_ok=True)
        command = [sys.executable, str(Path(__file__).resolve()), "engine-run", "--threads", str(count),
                   "--rounds", str(args.rounds), "--out", str(path)]
        if args.seed is not None:
            command += ["--seed", str(args.seed)]
        began = time.monotonic()
        try:
            code = subprocess.run(command, cwd=str(ROOT), timeout=ENGINE_TIMEOUT_S).returncode
        except subprocess.TimeoutExpired:
            code = -1
        run = read_json(path) or {"threads": count}
        run.update({"exit": code, "wall_s": round(time.monotonic() - began, 1)})
        runs.append(run)
        print(f"engine with -t {count or 'none'} (it computes on {run.get('n_threads')}): "
              f"{_m(run, 'speed', 'eval_tok_per_s')} tokens written a second, {_m(run, 'speed', 'prompt_tok_per_s')} "
              f"read; the lines {_m(run, 'page_ms', 'median')} ms; start {run.get('load_s')} s (server "
              f"{run.get('started_s')} s, Metal's library {run.get('metal_library_s')} s); exit {code}", flush=True)
    out["runs"] = runs
    out["summary"] = engine_summary(runs, logical, physical, performance)
    write_json(folder / ENGINE, out)
    return 0 if any(r.get("exit") == 0 for r in runs) else 1


# ------------------------------------------------------------------ pages
def pick_pages(pages: Sequence[Any], titles: int, skip: int, per_title: int) -> list[tuple[int, Any]]:
    """(the title's place, 1 on, the page) of the pages read: the first *titles* titles in the dataset's order, of
    each *per_title* pages after its first *skip* (fewer where it has fewer; a short title gives its last ones)."""
    groups: dict[str, list[Any]] = {}
    for page in pages:
        groups.setdefault(page.series, []).append(page)
    chosen: list[tuple[int, Any]] = []
    for place, name in enumerate(list(groups)[:max(0, titles)], 1):
        group = groups[name]
        start = max(0, min(skip, len(group) - per_title))
        chosen.extend((place, page) for page in group[start:start + max(0, per_title)])
    return chosen


def _num(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def summarise_leg(name: str, lines: Sequence[dict[str, Any]], run: dict[str, Any] | None, pages: int,
                  rounds: int) -> dict[str, Any]:
    """One leg's numbers from screens_read.py's analysis lines (*lines*, a page each, in the order read) and its run
    record (*run*): the first page read apart (``cold_ms``), the others' medians and p90s - the page, the first
    lettering, each stage, the helpers that took the most, each reader's ms a call, the requests -, and per page of the
    first round its regions and those translated (the same pages read alike: the same counts on every system, the
    OCR's rounding aside)."""
    read = [ln for ln in lines if ln.get("type") == "page"]
    done = [ln for ln in read if ln.get("outcome") == "done" and not ln.get("error")]
    warm = done[1:] if len(done) > 1 else done
    out: dict[str, Any] = {"leg": name, "v": VERSION, "pages": pages, "rounds": rounds, "reads": len(read),
                           "done": len(done), "cold_ms": _num(done[0].get("ms")) if done else None,
                           "page_ms": stats(ln.get("ms") for ln in warm),
                           "first_letter_ms": stats(ln.get("first_letter_ms") for ln in warm)}
    stages: dict[str, Any] = {}
    for stage in STAGES:
        values = [(ln.get("stages") or {}).get(stage) for ln in warm]
        if any(_num(v) is not None for v in values):
            stages[stage] = stats(values)
    out["stages"] = stages
    helpers: dict[str, list[float]] = {}
    for ln in warm:
        for helper, value in (ln.get("helpers") or {}).items():
            if isinstance(value, list) and value and _num(value[0]) is not None:
                helpers.setdefault(str(helper), []).append(float(value[0]))
    ranked = sorted(helpers.items(), key=lambda kv: -sum(kv[1]))[:TOP_HELPERS]
    out["helpers"] = {helper: {"per_page_ms": stats(values), "pages": len(values)} for helper, values in ranked}
    readers: dict[str, dict[str, float]] = {}
    for ln in warm:
        for unit in ln.get("read_units") or []:
            for reader, got in (unit.get("readers") or {}).items():
                if not isinstance(got, dict):
                    continue
                into = readers.setdefault(str(reader), {"calls": 0.0, "ms": 0.0, "gpu": 0.0})
                into["calls"] += _num(got.get("calls")) or 0.0
                into["ms"] += _num(got.get("ms")) or 0.0
                into["gpu"] += _num(got.get("gpu")) or 0.0
    out["readers"] = {reader: {"calls": int(v["calls"]), "gpu_calls": int(v["gpu"]),
                               "ms_per_call": round(v["ms"] / v["calls"], 2) if v["calls"] else None}
                      for reader, v in sorted(readers.items())}
    counts = [len(ln.get("requests") or []) for ln in warm]
    request_ms = [_num(r[1]) for ln in warm for r in (ln.get("requests") or []) if isinstance(r, list) and len(r) > 1]
    out["requests"] = {"per_page": stats(counts), "ms": stats(request_ms)}
    first_round = read[:pages]
    out["regions"] = [int((ln.get("regions") or {}).get("n") or 0) for ln in first_round]
    out["translated"] = [int(((ln.get("regions") or {}).get("status") or {}).get("translated") or 0)
                         for ln in first_round]
    out["run"] = run if isinstance(run, dict) else None
    lines = (run.get("start_lines") or []) if isinstance(run, dict) else []
    system = _m(run, "launch", "system")
    out["engine_threads"] = parsed_threads([*(system if isinstance(system, list) else ()), *lines])
    out["metal_library_s"] = metal_seconds(lines)
    return out


def pages_main(args: argparse.Namespace) -> int:
    import openmantra

    folder = Path(args.dir)
    try:
        chosen = pick_pages(openmantra.load(args.root), args.titles, args.skip, args.per_title)
    except (OSError, ValueError) as e:
        raise SystemExit(f"the sample pages could not be read ({type(e).__name__}): run tools/fetch_openmantra.py "
                         "--target <folder> first and give that folder as --root")
    if not chosen:
        raise SystemExit("no pages")
    lines_path, run_path = folder / f"lines-{args.leg}.jsonl", folder / f"run-{args.leg}.json"
    for path in (lines_path, run_path):
        path.unlink(missing_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, str(TOOLS / "screens_read.py"), *[str(page.image) for _place, page in chosen],
               "--margins", "0,0,0,0", "--order", "given", "--reps", str(args.rounds), "--out", str(lines_path),
               "--run-out", str(run_path), "--ocr-runs-on", args.ocr_runs_on,
               "--translator-device", args.translator_device]
    command += ["--engine"] if args.engine else ["--canned", str(args.canned)]
    if args.seed is not None:
        command += ["--seed", str(args.seed)]
    if args.models is not None:
        command += ["--models", str(args.models)]
    if on_a_runner():  # (nothing else runs there; elsewhere screens_read.py looks first)
        command.append("--beside-a-running-one")
    translator = "engine" if args.engine else f"canned {args.canned} ms"
    print(f"{args.leg}: {len(chosen)} pages x {args.rounds} rounds, translator {translator} "
          f"({args.translator_device}), readers {args.ocr_runs_on}", flush=True)
    began = time.monotonic()
    try:
        code = subprocess.run(command, cwd=str(ROOT), timeout=args.timeout).returncode
    except subprocess.TimeoutExpired:
        code = -1
    wall = time.monotonic() - began
    leg = summarise_leg(args.leg, read_lines(lines_path), read_json(run_path), len(chosen), args.rounds)
    leg.update({"translator": "engine" if args.engine else "canned", "canned_ms": None if args.engine else args.canned,
                "translator_device": args.translator_device, "ocr_runs_on": args.ocr_runs_on, "seed": args.seed,
                "exit": code, "wall_s": round(wall, 1),
                "page_ids": [[place, int(page.index)] for place, page in chosen]})
    write_json(folder / f"leg-{args.leg}.json", leg)
    print(f"{args.leg}: exit {code}, {wall:.0f} s; " + leg_line(leg), flush=True)
    return 0 if code == 0 and leg["done"] else 1


def _m(d: Any, *path: str) -> Any:
    """The value at *path* in the nested dicts *d* (None where something is missing)."""
    for key in path:
        if not isinstance(d, dict):
            return None
        d = d.get(key)
    return d


def leg_line(leg: dict[str, Any]) -> str:
    def ms(*path: str) -> str:
        value = _m(leg, *path)
        return "-" if value is None else f"{value:.0f}"

    said = (f"{leg.get('done')}/{leg.get('reads')} pages read; page {ms('page_ms', 'median')} ms (p90 "
            f"{ms('page_ms', 'p90')}), first letter {ms('first_letter_ms', 'median')} ms, detect "
            f"{ms('stages', 'detect', 'median')}, ocr {ms('stages', 'ocr', 'median')}, translate "
            f"{ms('stages', 'translate', 'median')}, render {ms('stages', 'render', 'median')}")
    rate = _m(leg, "run", "speed", "eval_tok_per_s")
    if rate is not None and leg.get("translator") == "engine":
        said += f"; {rate} tokens/s written, {_m(leg, 'run', 'speed', 'prompt_tok_per_s')} tokens/s read"
    return said


# ------------------------------------------------------------------ the screen: the stand-in viewer
def standin_pictures(width: int, height: int) -> tuple[Any, Any]:
    """The stand-in's two pictures (RGB uint8, made-up, the same bytes everywhere): rows of dark marks like lines of
    lettering on a light page, in the left half ("a") or the right half ("b") - two pages the layer's sign tells
    apart, and that `shows` tells from any capture of the window."""
    import numpy as np

    y, x = np.mgrid[0:height, 0:width]
    marks = ((y // 6) % 2 == 0) & ((x // 40) % 3 != 2) & (y > height // 10) & (y < height - height // 10)
    left = x < width // 2
    pictures = []
    for half in (left, ~left):
        grey = np.full((height, width), 245, np.uint8)
        grey[marks & half] = 30
        pictures.append(np.repeat(grey[..., None], 3, -1))
    return pictures[0], pictures[1]


def shows(rgb: Any, which: str) -> bool | None:
    """Whether the capture *rgb* (of the stand-in's window, its frame and title bar too) shows the picture *which*
    ("a": the marks on the left, "b": on the right); None where it shows neither (a blank or a half-drawn window)."""
    import numpy as np

    rgb = np.asarray(rgb)
    if rgb.ndim != 3 or rgb.shape[0] < 20 or rgb.shape[1] < 20:
        return None
    h, w = rgb.shape[:2]
    band = rgb[int(0.35 * h):int(0.75 * h), :, :3].astype(np.float32)
    left = float(band[:, int(0.2 * w):int(0.45 * w)].mean())
    right = float(band[:, int(0.55 * w):int(0.8 * w)].mean())
    if abs(left - right) < 30:
        return None
    return (left < right) == (which == "a")


def standin_main(_args: argparse.Namespace) -> int:
    """The stand-in viewer (a Python of its own, started by `screen_main`): a Tk window titled STANDIN_TITLE showing
    picture "a", one line of JSON once it is shown; then a command a line on its standard input - "a" or "b" (that
    picture), "front", "quit"."""
    import tkinter as tk

    from PIL import Image, ImageTk

    width, height = STANDIN_SIZE
    root = tk.Tk(className="taslationspeed")
    root.title(STANDIN_TITLE)
    root.geometry(f"{width}x{height}+{STANDIN_AT[0]}+{STANDIN_AT[1]}")
    root.resizable(False, False)
    canvas = tk.Canvas(root, width=width, height=height, highlightthickness=0, borderwidth=0, background="#f5f5f5")
    canvas.pack(fill="both", expand=True)
    a, b = standin_pictures(width, height)
    photos = {"a": ImageTk.PhotoImage(Image.fromarray(a)), "b": ImageTk.PhotoImage(Image.fromarray(b))}
    item = canvas.create_image(0, 0, anchor="nw", image=photos["a"])
    commands: queue.Queue[str] = queue.Queue()

    def read() -> None:  # (a thread of its own: Tk is never touched here)
        while True:
            line = sys.stdin.readline()
            if not line:
                break
            commands.put(line.strip())
        commands.put("quit")

    def poll() -> None:
        while True:
            try:
                command = commands.get_nowait()
            except queue.Empty:
                break
            if command == "quit":
                root.destroy()
                return
            if command in photos:
                canvas.itemconfigure(item, image=photos[command])
            elif command == "front":
                root.deiconify()
                root.lift()
                root.focus_force()
        root.after(4, poll)

    threading.Thread(target=read, name="standin-input", daemon=True).start()
    root.update()
    root.lift()
    root.focus_force()
    root.update()
    print(json.dumps({"pid": os.getpid(), "ready": True, "width": canvas.winfo_width(),
                      "height": canvas.winfo_height()}), flush=True)
    root.after(4, poll)
    root.mainloop()
    return 0


def layer_patches(width: int, height: int) -> tuple[Any, ...]:
    """Six patches (`seethrough.Patch`: white plates with dark lines, opaque) over the middle of a frame of *width* x
    *height*: what a page's lettering hands the layer."""
    import numpy as np

    from taslation import seethrough as st

    out = []
    pw, ph = max(24, width // 6), max(16, height // 16)
    for row in range(3):
        for col in range(2):
            x0, y0 = int(width * (0.2 + 0.35 * col)), int(height * (0.3 + 0.15 * row))
            box = (x0, y0, min(width, x0 + pw), min(height, y0 + ph))
            bgra = np.zeros((box[3] - box[1], box[2] - box[0], 4), np.uint8)
            bgra[:] = (255, 255, 255, 255)
            bgra[3:-3:5, 4:-4] = (20, 20, 20, 255)
            out.append(st.Patch(box, bgra))
    return tuple(out)


def standin_window(windows: Sequence[Any], pids: set[int]) -> Any:
    """The stand-in's window among *windows* (`capture.list_windows`): one of the processes *pids*, the one titled
    STANDIN_TITLE where there is one (a system that gives no title: the process's first); None when none is listed."""
    mine = [w for w in windows if getattr(w, "pid", None) in pids]
    return next((w for w in mine if getattr(w, "title", "") == STANDIN_TITLE), mine[0] if mine else None)


class _Child:
    """The stand-in's process: its lines read on a thread of their own."""

    def __init__(self) -> None:
        self.proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "standin"], cwd=str(ROOT),
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        self.lines: queue.Queue[str] = queue.Queue()
        threading.Thread(target=self._read, name="standin-output", daemon=True).start()

    def _read(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.lines.put(line)

    def first(self, timeout: float) -> dict[str, Any]:
        """The stand-in's line saying it is shown (a JSON object; any other line it prints before is passed over);
        {} after *timeout* s."""
        end = time.monotonic() + timeout
        while True:
            try:
                line = self.lines.get(timeout=max(0.01, end - time.monotonic()))
            except queue.Empty:
                return {}
            try:
                said = json.loads(line)
            except ValueError:
                said = None
            if isinstance(said, dict):
                return said
            if time.monotonic() >= end:
                return {}

    def send(self, command: str) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()

    def stop(self) -> None:
        try:
            self.send("quit")
            self.proc.wait(10)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            self.proc.kill()
            self.proc.wait(5)


def screen_main(args: argparse.Namespace) -> int:
    folder = Path(args.dir)
    if not on_a_runner():
        print("port_speed screen: on GitHub's runners alone (it opens windows and lays TASlation's layer over one)",
              file=sys.stderr)
        return 2
    _state_dir_of_its_own()
    out: dict[str, Any] = {"v": VERSION, "system": system_name()}
    try:
        _screen(out)
    except Exception as e:  # noqa: BLE001 - what was measured is kept, the failure said
        out["error"] = f"{type(e).__name__}: {' '.join(str(e).split())[:300]}"
    write_json(folder / SCREEN, out)
    print(screen_line(out), flush=True)
    return 0 if "error" not in out else 1


def _screen(out: dict[str, Any]) -> None:
    """The measurement of `screen_main`, into *out* as it goes (what came before a failure is kept)."""
    import numpy as np
    import tkinter as tk

    from taslation import capture
    from taslation import seethrough as st

    capture.enable_dpi_awareness()  # (Windows: the windows' places in pixels, as the window's start makes them)
    root = tk.Tk(className="taslationspeedprobe")  # (the main thread's loop: macOS's layer lives on it)
    root.withdraw()
    root.update()
    out["display"] = [root.winfo_screenwidth(), root.winfo_screenheight()]
    child = _Child()
    hwnd = 0
    try:
        first = child.first(STANDIN_START_S)
        if not first.get("ready"):
            raise RuntimeError(f"the stand-in did not say it is shown within {STANDIN_START_S:.0f} s (exit code "
                               f"{child.proc.poll()})")
        out["standin"] = {"canvas": [first.get("width"), first.get("height")]}

        def pump() -> None:
            root.update()

        def until(check: Callable[[], bool], since: float, limit: float = WAIT_S, step: float = 0.001) -> float | None:
            """ms from *since* (`time.monotonic`) to *check* true, the loop of the main thread turning meanwhile;
            None after *limit* s."""
            while time.monotonic() - since < limit:
                pump()
                try:
                    if check():
                        return 1000 * (time.monotonic() - since)
                except Exception:  # noqa: BLE001 - a capture between two frames: looked at again
                    pass
                time.sleep(step)
            return None

        def rest(seconds: float) -> None:
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                pump()
                time.sleep(0.005)

        found: list[Any] = []
        # the stand-in's process as it says it, and the one started: on Windows a venv's python.exe starts the
        # interpreter as a process of its own, whose window it is (ci/linux-34: the Windows runner's measurement ended
        # with "the stand-i...", most likely the window not found by the started process's number alone)
        pids = {int(p) for p in (first.get("pid"), child.proc.pid) if isinstance(p, int)}

        def listed() -> bool:
            w = standin_window(capture.list_windows(), pids)
            if w is not None:
                found.append(w)
            return w is not None

        if until(listed, time.monotonic(), 20.0, 0.05) is None:
            windows = capture.list_windows()
            raise RuntimeError(f"the stand-in's window is not listed (processes {sorted(pids)}; {len(windows)} windows "
                               f"listed, {sum(1 for w in windows if getattr(w, 'title', '') == STANDIN_TITLE)} of them "
                               "titled as the stand-in)")
        hwnd = int(found[-1].hwnd)
        child.send("front")
        rest(0.5)
        out["route"] = str(capture.capture_route())

        began = time.perf_counter()
        frame = np.asarray(capture.capture_window(hwnd))
        out["capture"] = {"first_ms": round(1000 * (time.perf_counter() - began), 1),
                          "size": [int(frame.shape[1]), int(frame.shape[0])], "shows_a": shows(frame, "a")}
        times = []
        for _ in range(CAPTURES):
            pump()
            began = time.perf_counter()
            capture.capture_window(hwnd)
            times.append(1000 * (time.perf_counter() - began))
            time.sleep(0.02)
        out["capture"]["ms"] = stats(times, 2)

        stream = capture.stream
        from taslation.capture import wgc

        slow = int(getattr(stream, "MIN_UPDATE_MS", wgc.MIN_UPDATE_MS))
        fast = int(getattr(stream, "FAST_UPDATE_MS", wgc.FAST_UPDATE_MS))
        showing = ["a"]

        def change(target: str) -> tuple[float, int]:
            seq = capture.frame_count(hwnd) or 0
            since = time.monotonic()
            child.send(target)
            showing[0] = target
            return since, int(seq)

        def first_frame_ms(since: float, seq: int) -> float | None:
            count = capture.frame_count(hwnd) or 0
            came = [capture.frame_arrived(hwnd, s) for s in range(seq + 1, int(count) + 1)]
            came = [t for t in came if t is not None and t >= since]
            return 1000 * (min(came) - since) if came else None

        flips: dict[str, Any] = {}
        for name, ms in (("usual", slow), ("lettering", fast)):
            stream.set_update_ms(ms)
            rest(0.3)
            seen, arrived = [], []
            for _ in range(FLIPS):
                target = "b" if showing[0] == "a" else "a"
                since, seq = change(target)
                took = until(lambda t=target: shows(np.asarray(capture.capture_window(hwnd)), t) is True, since)
                seen.append(took)
                if took is not None:
                    arrived.append(first_frame_ms(since, seq))
                rest(SETTLE_S)
            flips[name] = {"interval_ms": ms, "seen_ms": stats(seen), "first_frame_ms": stats(arrived),
                           "timeouts": sum(1 for v in seen if v is None)}
        out["flip"] = flips

        # the layer, at the interval the window takes while the lettering lies over the viewer
        layer = capture.layer
        over = layer.SeeThrough.start()
        if over is None:
            failure = getattr(layer, "start_failure", None)
            out["layer"] = {"started": False, "failure": str(failure() if callable(failure) else "")[:300]}
            return
        record: dict[str, Any] = {"started": True}
        out["layer"] = record
        try:
            over.follow(hwnd)
            if showing[0] != "a":
                since, _seq = change("a")
                until(lambda: shows(np.asarray(capture.capture_window(hwnd)), "a") is True, since)
            rest(0.5)
            rgb = np.asarray(capture.capture_window(hwnd))
            height, width = rgb.shape[:2]
            patches = layer_patches(width, height)
            since = time.monotonic()
            over.present(1, (width, height), patches, True, st.page_sign(rgb, (0, 0, width, height)))
            record["patches"] = len(patches)
            record["first_shown_ms"] = until(lambda: over.shown() is not None, since, 10.0)
            if record["first_shown_ms"] is None:
                record["why"] = _plain(over.why_not_shown())
            hidden, again = [], []
            for _ in range(LAYER_FLIPS):
                since, _seq = change("b")
                hidden.append(until(lambda: over.shown() is None, since))
                rest(SETTLE_S)
                since, _seq = change("a")
                again.append(until(lambda: over.shown() is not None, since))
                rest(SETTLE_S)
            record["hidden_ms"] = stats(hidden)
            record["shown_again_ms"] = stats(again)
            record["timeouts"] = sum(1 for v in hidden + again if v is None)
            if record["timeouts"]:
                record.setdefault("why", _plain(over.why_not_shown()))
            counts = {k: over.counts.get(k) for k in LAYER_COUNTS if k in over.counts}
            record["counts"] = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in counts.items()}
            draws, compares = counts.get("draws") or 0, counts.get("compares") or 0
            record["ms_per_draw"] = round(counts.get("draw_ms", 0.0) / draws, 2) if draws else None
            record["ms_per_compare"] = round(counts.get("compare_ms", 0.0) / compares, 2) if compares else None
        finally:
            over.close()
            stream.set_update_ms(slow)
    finally:
        child.stop()
        try:
            capture.stop_capture(wait=True)
        except Exception:  # noqa: BLE001 - the process ends next
            pass
        try:
            root.destroy()
        except Exception:  # noqa: BLE001
            pass


def _plain(value: Any, depth: int = 0) -> Any:
    """*value* as JSON can have it: numbers, booleans, None and short strings; containers 4 deep."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value[:80]
    if depth >= 4:
        return None
    if isinstance(value, dict):
        return {str(k)[:40]: _plain(v, depth + 1) for k, v in list(value.items())[:40]}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_plain(v, depth + 1) for v in list(value)[:40]]
    return str(type(value).__name__)


def screen_line(out: dict[str, Any]) -> str:
    def ms(*path: str) -> str:
        value = _m(out, *path)
        return "-" if value is None else f"{value:.1f}"

    return (f"screen ({out.get('route', '?')}): capture {ms('capture', 'ms', 'median')} ms (first "
            f"{ms('capture', 'first_ms')}); a new picture seen after {ms('flip', 'lettering', 'seen_ms', 'median')} ms "
            f"(its first frame {ms('flip', 'lettering', 'first_frame_ms', 'median')} ms); layer: shown after "
            f"{ms('layer', 'first_shown_ms')} ms, hidden after a turn {ms('layer', 'hidden_ms', 'median')} ms, shown "
            f"again {ms('layer', 'shown_again_ms', 'median')} ms, {ms('layer', 'ms_per_draw')} ms a draw"
            + (f"; error: {out['error']}" if out.get("error") else ""))


# ------------------------------------------------------------------ tables
# (label, path in a system's file, unit): "ms" and "s" are times (above 1.0 against Windows: slower), "rate" a rate
# (above 1.0: faster), "" a fact
ROWS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("Processor", ("facts", "cpu"), ""),
    ("Logical / physical cores", ("facts", "cores"), ""),
    ("Memory (GB)", ("facts", "memory_gb"), ""),
    ("PyTorch", ("facts", "torch", "version"), ""),
    ("torch threads", ("facts", "torch", "threads"), ""),
    ("Translation program", ("facts", "program", "program"), ""),
    ("oneDNN in torch", ("facts", "torch", "mkldnn"), ""),
    ("charspot's layout here", ("facts", "torch", "charspot_layout"), ""),
    ("OpenMP libraries found", ("facts", "torch", "openmp_libraries"), ""),
    ("Layout model, CPU (ms a run)", ("models", "layout", "cpu", "runs_ms", "median"), "ms"),
    ("LaMa 256 px, CPU (ms a run)", ("models", "lama", "cpu", "runs_ms", "median"), "ms"),
    ("LaMa 256 px, CPU, 1 thread (ms)", ("models", "lama", "cpu_1_thread", "runs_ms", "median"), "ms"),
    ("LaMa 256 px, MPS (ms a run)", ("models", "lama", "mps", "runs_ms", "median"), "ms"),
    ("Readers alone: charspot as read here (ms a crop)", ("models", "readers", "summary", "charspot_ms"), "ms"),
    ("... charspot on one thread (ms)", ("models", "readers", "summary", "charspot_one_thread_ms"), "ms"),
    ("... charspot with oneDNN (ms)", ("models", "readers", "summary", "charspot_onednn_ms"), "ms"),
    ("... charspot channels-last without oneDNN (ms)", ("models", "readers", "summary", "charspot_channels_last_ms"),
     "ms"),
    ("... charspot plain without oneDNN (ms)", ("models", "readers", "summary", "charspot_plain_ms"), "ms"),
    ("... charspot unfold without oneDNN (ms)", ("models", "readers", "summary", "charspot_unfold_ms"), "ms"),
    ("... plain: its depthwise layers done by", ("models", "readers", "summary", "charspot_plain_ways"), ""),
    ("... charspot's ways all read the same", ("models", "readers", "summary", "charspot_same_readings"), ""),
    ("... charspot's readings (digest)", ("models", "readers", "summary", "charspot_readings"), ""),
    ("... nar (ms a crop)", ("models", "readers", "summary", "nar_ms"), "ms"),
    ("... nar on one thread (ms)", ("models", "readers", "summary", "nar_one_thread_ms"), "ms"),
    ("... third reader (ms a crop)", ("models", "readers", "summary", "third_ms"), "ms"),
    ("... third reader on one thread (ms)", ("models", "readers", "summary", "third_one_thread_ms"), "ms"),
    ("Reading alone (ms a crop)", ("models", "contention", "alone", "ms", "median"), "ms"),
    ("... while LaMa's pass runs on one thread (ms)", ("models", "contention", "limited", "reading", "ms", "median"),
     "ms"),
    ("... while LaMa's pass runs unlimited (ms)", ("models", "contention", "unlimited", "reading", "ms", "median"),
     "ms"),
    ("LaMa's pass alone, limited: cores taken", ("models", "contention", "limited", "pass_alone", "cores"), ""),
    ("LaMa's pass alone, limited (ms)", ("models", "contention", "limited", "pass_alone", "ms"), "ms"),
    ("LaMa's pass alone, unlimited: cores taken", ("models", "contention", "unlimited", "pass_alone", "cores"), ""),
    ("LaMa's pass alone, unlimited (ms)", ("models", "contention", "unlimited", "pass_alone", "ms"), "ms"),
    ("The pass's OpenMP limit set", ("models", "contention", "limited", "omp_set"), ""),
    ("Engine threads: llama.cpp's own count", ("engine", "summary", "default", "threads"), ""),
    ("... tokens written a second, its own count", ("engine", "summary", "default", "eval_tok_per_s"), "rate"),
    ("... on one thread", ("engine", "summary", "one", "eval_tok_per_s"), "rate"),
    ("... on the performance cores", ("engine", "summary", "performance", "eval_tok_per_s"), "rate"),
    ("... on the physical cores", ("engine", "summary", "physical", "eval_tok_per_s"), "rate"),
    ("... on the logical cores", ("engine", "summary", "logical", "eval_tok_per_s"), "rate"),
    ("... tokens read a second, its own count", ("engine", "summary", "default", "prompt_tok_per_s"), "rate"),
    ("... the most tokens written with", ("engine", "summary", "best_threads"), ""),
    ("Engine: the program's first start (ms)", ("engine", "version", "first_ms"), "ms"),
    ("... its next start (ms)", ("engine", "version", "next_ms"), "ms"),
    ("... the server's start with the model (s)", ("engine", "summary", "default", "started_s"), "s"),
    ("... Metal's library made (s)", ("engine", "summary", "default", "metal_library_s"), "s"),
    ("Canned: page (ms, median)", ("legs", "canned", "page_ms", "median"), "ms"),
    ("Canned: page (ms, p90)", ("legs", "canned", "page_ms", "p90"), "ms"),
    ("Canned: first lettering (ms)", ("legs", "canned", "first_letter_ms", "median"), "ms"),
    ("Canned: detect (ms)", ("legs", "canned", "stages", "detect", "median"), "ms"),
    ("Canned: ocr, order, rooms (ms)", ("legs", "canned", "stages", "ocr", "median"), "ms"),
    ("Canned: translate stage (ms)", ("legs", "canned", "stages", "translate", "median"), "ms"),
    ("Canned: render (ms)", ("legs", "canned", "stages", "render", "median"), "ms"),
    ("Canned: charspot (ms a call)", ("legs", "canned", "readers", "charspot", "ms_per_call"), "ms"),
    ("Canned: nar (ms a call)", ("legs", "canned", "readers", "nar", "ms_per_call"), "ms"),
    ("Canned: cpt (ms a call)", ("legs", "canned", "readers", "cpt", "ms_per_call"), "ms"),
    ("Canned: first page of the process (ms)", ("legs", "canned", "cold_ms"), "ms"),
    ("Engine CPU: page (ms, median)", ("legs", "engine-cpu", "page_ms", "median"), "ms"),
    ("Engine CPU: first lettering (ms)", ("legs", "engine-cpu", "first_letter_ms", "median"), "ms"),
    ("Engine CPU: translate stage (ms)", ("legs", "engine-cpu", "stages", "translate", "median"), "ms"),
    ("Engine CPU: a request (ms, median)", ("legs", "engine-cpu", "requests", "ms", "median"), "ms"),
    ("Engine CPU: tokens written a second", ("legs", "engine-cpu", "run", "speed", "eval_tok_per_s"), "rate"),
    ("Engine CPU: tokens read a second", ("legs", "engine-cpu", "run", "speed", "prompt_tok_per_s"), "rate"),
    ("Engine CPU: model's start (s)", ("legs", "engine-cpu", "run", "load_s"), "s"),
    ("... of it the server's start (s)", ("legs", "engine-cpu", "run", "started_s"), "s"),
    ("... of that Metal's library (s)", ("legs", "engine-cpu", "metal_library_s"), "s"),
    ("Engine CPU: threads it computes on", ("legs", "engine-cpu", "engine_threads"), ""),
    ("Engine GPU: page (ms, median)", ("legs", "engine-gpu", "page_ms", "median"), "ms"),
    ("Engine GPU: model's start (s)", ("legs", "engine-gpu", "run", "load_s"), "s"),
    ("Engine GPU: tokens written a second", ("legs", "engine-gpu", "run", "speed", "eval_tok_per_s"), "rate"),
    ("Engine GPU: where the model ran (GPU share)", ("legs", "engine-gpu", "run", "served", "gpu_share"), ""),
    ("Capture of the window (ms)", ("screen", "capture", "ms", "median"), "ms"),
    ("New picture seen in the capture (ms)", ("screen", "flip", "lettering", "seen_ms", "median"), "ms"),
    ("... its first frame (ms)", ("screen", "flip", "lettering", "first_frame_ms", "median"), "ms"),
    ("... at the usual interval (ms)", ("screen", "flip", "usual", "seen_ms", "median"), "ms"),
    ("Layer: patches shown (ms)", ("screen", "layer", "first_shown_ms"), "ms"),
    ("Layer: hidden after a turn (ms)", ("screen", "layer", "hidden_ms", "median"), "ms"),
    ("Layer: shown again (ms)", ("screen", "layer", "shown_again_ms", "median"), "ms"),
    ("Layer: a draw (ms)", ("screen", "layer", "ms_per_draw"), "ms"),
    ("Layer: a compare (ms)", ("screen", "layer", "ms_per_compare"), "ms"),
)


def joined(folder: Path) -> dict[str, Any]:
    """A system's files in *folder* (`facts`, `models`, the legs, `screen`) as one."""
    facts = read_json(folder / FACTS) or {}
    if facts:
        facts["cores"] = f"{facts.get('logical')} / {facts.get('physical')}"
    legs = {}
    for path in sorted(folder.glob("leg-*.json")):
        leg = read_json(path)
        if isinstance(leg, dict):
            legs[path.stem[len("leg-"):]] = leg
    return {"tool": "port_speed", "v": VERSION, "system": facts.get("system") or system_name(), "facts": facts,
            "models": read_json(folder / MODELS), "legs": legs, "screen": read_json(folder / SCREEN),
            "engine": read_json(folder / ENGINE)}


def _cell(value: Any, unit: str) -> str:
    if value is None:
        return "-"
    if unit and isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:.1f}" if unit == "s" or abs(value) < 100 else f"{value:.0f}"
    return str(value).replace("|", "/")[:60]


def _ratio(value: Any, base: Any, unit: str) -> str:
    if unit not in ("ms", "s", "rate") or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                  for v in (value, base)) or not base:
        return ""
    return f" ({value / base:.2f})"


def compare_table(systems: Sequence[dict[str, Any]]) -> str:
    """The systems' figures side by side (`ROWS`, those with a figure anywhere), each but Windows' also as a share of
    Windows' in brackets."""
    ordered = sorted(systems, key=lambda s: ORDER.index(s.get("system")) if s.get("system") in ORDER else len(ORDER))
    names = [str(s.get("system")) for s in ordered]
    base = next((s for s in ordered if s.get("system") == "windows"), None)
    lines = ["| | " + " | ".join(names) + " |", "|---|" + "---:|" * len(names)]
    for label, path, unit in ROWS:
        values = [_m(s, *path) for s in ordered]
        if all(v is None for v in values):
            continue
        at = _m(base, *path) if base is not None else None
        cells = [_cell(v, unit) + ("" if s is base else _ratio(v, at, unit)) for s, v in zip(ordered, values)]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def notes(systems: Sequence[dict[str, Any]]) -> list[str]:
    """What a reader of the table must know: legs missing or failed, the same pages read alike or not, where the
    models ran."""
    said = []
    canned = {s.get("system"): _m(s, "legs", "canned", "regions") for s in systems}
    shown = {k: v for k, v in canned.items() if v}
    if len(set(map(tuple, shown.values()))) > 1:
        said.append("The regions found per page differ between the systems: " +
                    "; ".join(f"{k} {v}" for k, v in shown.items()) + " (the same pages: the work is not quite alike).")
    elif len(shown) > 1:
        said.append(f"The same regions per page on every system: {next(iter(shown.values()))}.")
    for s in systems:
        name = s.get("system")
        legs = s.get("legs") or {}
        for leg, data in legs.items():
            if data.get("exit") not in (0, None) or not data.get("done"):
                said.append(f"{name}: the leg {leg} ended with {data.get('exit')} after {data.get('done')} of "
                            f"{data.get('reads')} pages.")
        if "engine-cpu" not in legs:
            said.append(f"{name}: no leg with the translation model (its file is not on this runner, or it failed).")
        screen = s.get("screen") or {}
        if screen.get("error"):
            said.append(f"{name}: the screen's measurement failed: {screen['error']}")
        if screen and _m(screen, "layer", "started") is False:
            said.append(f"{name}: the layer did not start: {_m(screen, 'layer', 'failure')}")
        readers = _m(s, "legs", "canned", "run", "readers", "charspot_nar", "device")
        if readers and readers != "cpu":
            said.append(f"{name}: the readers read on {readers}.")
        if _m(s, "models", "readers", "summary", "charspot_same_readings") is False:
            said.append(f"{name}: charspot's ways of doing its depthwise layers did not all read the test crops alike.")
        if _m(s, "models", "contention", "limited", "omp_set") is False:
            said.append(f"{name}: the pass's OpenMP limit found no OpenMP library (LaMa's pass ran on torch's count).")
    digests = {s.get("system"): _m(s, "models", "readers", "summary", "charspot_readings") for s in systems}
    digests = {k: v for k, v in digests.items() if v}
    if len(set(digests.values())) > 1:
        said.append("charspot read the test crops differently on " + ", ".join(sorted(digests)) + " (digests "
                    + "; ".join(f"{k} {v}" for k, v in digests.items()) + ").")
    elif len(digests) > 1:
        said.append(f"charspot read the test crops alike on {', '.join(sorted(digests))}.")
    return said


def table_main(args: argparse.Namespace) -> int:
    folder = Path(args.dir)
    data = joined(folder)
    path = folder / f"port-speed-{data['system']}.json"
    write_json(path, data)
    text = compare_table([data])
    extra = notes([data])
    report = f"### How fast TASlation reads here: {data['system']}\n\n{text}\n" + "".join(f"\n* {n}" for n in extra)
    print(report, flush=True)
    if args.summary:
        _to_summary(report)
    return 0


def compare_main(args: argparse.Namespace) -> int:
    systems = [d for d in (read_json(Path(p)) for p in args.files) if isinstance(d, dict)]
    if not systems:
        raise SystemExit("no system's file could be read")
    text = compare_table(systems)
    extra = notes(systems)
    report = ("### TASlation's speed on GitHub's runners, Windows against the others\n\n"
              "Each figure of Linux and macOS is also given as a share of Windows' in brackets: for a time above "
              "1.00 is slower than Windows, for a rate (tokens a second) above 1.00 is faster.\n\n"
              f"{text}\n" + "".join(f"\n* {n}" for n in extra))
    print(report, flush=True)
    if args.out:
        write_json(Path(args.out), {"tool": "port_speed", "v": VERSION, "systems": systems, "notes": extra})
    if args.summary:
        _to_summary(report)
    return 0


def _to_summary(text: str) -> None:
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text + "\n\n")


# ------------------------------------------------------------------ the command line
def facts_main(args: argparse.Namespace) -> int:
    _state_dir_of_its_own()
    facts = machine_facts()
    write_json(Path(args.dir) / FACTS, facts)
    torch = facts.get("torch") or {}
    print(f"{facts['system']} {facts['machine']}: {facts.get('cpu') or '?'}, {facts.get('logical')} logical / "
          f"{facts.get('physical')} physical cores, {facts.get('memory_gb')} GB; Python {facts['python']}; torch "
          f"{torch.get('version')} on {torch.get('threads')} threads (MKL {torch.get('mkl')}, oneDNN "
          f"{torch.get('mkldnn')}, MPS {torch.get('mps_available')}); program "
          f"{(facts.get('program') or {}).get('program') or 'none'}", flush=True)
    return 0


def models_main(args: argparse.Namespace) -> int:
    _state_dir_of_its_own()
    from taslation.config import Settings

    models_dir = Path(args.models) if args.models else Settings().models_dir
    path = Path(args.dir) / MODELS
    out = bench_models(models_dir, args.repeats)
    write_json(path, out)
    for name, bench in (("readers", bench_readers), ("contention", bench_contention)):
        try:
            out[name] = bench(models_dir)
        except Exception as e:  # noqa: BLE001 - what was measured is kept, the failure said
            out[name] = {"error": f"{type(e).__name__}: {' '.join(str(e).split())[:300]}"}
        write_json(path, out)  # (kept as it goes: a step stopped by its time keeps what came before)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    for name in ("facts", "models", "pages", "screen", "engine", "table"):
        p = sub.add_parser(name)
        p.add_argument("--dir", default="port-speed", help="the folder of this system's files")
        if name == "models":
            p.add_argument("--repeats", type=int, default=REPEATS)
            p.add_argument("--models", type=Path, default=None, help="the models folder (default: the settings')")
        if name == "engine":
            p.add_argument("--seed", type=int, default=None)
            p.add_argument("--rounds", type=int, default=ENGINE_ROUNDS)
            p.add_argument("--beside-a-running-one", action="store_true", help="start beside another TASlation")
        if name == "pages":
            p.add_argument("--leg", required=True, help="the leg's name: canned, engine-cpu, engine-gpu, ...")
            p.add_argument("--root", type=Path, default=None, help="the OpenMantra folder (tools/fetch_openmantra.py)")
            p.add_argument("--titles", type=int, default=TITLES)
            p.add_argument("--skip", type=int, default=SKIP)
            p.add_argument("--per-title", type=int, default=PER_TITLE)
            p.add_argument("--rounds", type=int, default=1)
            p.add_argument("--canned", type=int, default=0, metavar="MS")
            p.add_argument("--engine", action="store_true")
            p.add_argument("--seed", type=int, default=None)
            p.add_argument("--translator-device", default="auto", choices=("auto", "cpu", "gpu"))
            p.add_argument("--ocr-runs-on", default="auto", choices=("auto", "cpu", "gpu"))
            p.add_argument("--models", type=Path, default=None)
            p.add_argument("--timeout", type=float, default=LEG_TIMEOUT_S)
        if name == "table":
            p.add_argument("--summary", action="store_true", help="append the table to GitHub's step summary")
    p = sub.add_parser("compare")
    p.add_argument("files", nargs="+", help="the systems' port-speed-<system>.json")
    p.add_argument("--out", default=None, help="the systems' files joined into one")
    p.add_argument("--summary", action="store_true")
    sub.add_parser("standin")
    p = sub.add_parser("engine-run")  # (a process of `engine_main`'s)
    p.add_argument("--threads", type=int, required=True)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--rounds", type=int, default=ENGINE_ROUNDS)
    p.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.command in ("engine", "engine-run") and (args.rounds < 1 or getattr(args, "threads", 0) < 0):
        raise SystemExit("--rounds is 1 or more, --threads 0 or more")
    if args.command == "pages":
        if args.rounds < 1 or args.titles < 1 or args.per_title < 1 or args.skip < 0:
            raise SystemExit("--rounds, --titles and --per-title are 1 or more, --skip 0 or more")
        if args.canned < 0 or bool(args.engine) == bool(args.canned):
            raise SystemExit("one translator: --engine (TASlation's own engine) or --canned MS (1 or more)")
        if args.root is None:
            import openmantra

            args.root = openmantra.DEFAULT_ROOT
        return pages_main(args)
    handlers = {"facts": facts_main, "models": models_main, "screen": screen_main, "engine": engine_main,
                "engine-run": engine_run_main, "table": table_main, "compare": compare_main, "standin": standin_main}
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
