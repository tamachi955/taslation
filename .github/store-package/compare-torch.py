"""The trial MSIX package's comparison of its torch - conda-forge's packages, or the lean build
(tools/lean_torch.py) - with torch from PyPI's wheel (.github/workflows/store-package.yml; it fails nothing itself:
the workflow's checks judge what it found, with the lean torch the models' agreement among them): two layouts
tools/build_msix.py built in one job - --torch conda or --torch lean (the package's) and --torch pypi - each run by
its own python\\python.exe, not installed (the same files, started from their folder), on
one runner, interleaved.

    python compare-torch.py (--conda LAYOUT | --lean LAYOUT) --pypi LAYOUT --models DIR [--page-models DIR]
        --work DIR --out COMPARE.json [--rounds N] [--repeats N] [--profile-out PROFILE.json]

- results: the readers' regions (kind, box, the text read, its status) on the repository's synthetic pages
  (tests/fixtures: drawn by tools/make_sample_page.py, invented lines, so their texts may be shown), the same or not
  between the two, and whether each gives the same in every round; `taslation translate` on sample_page.png run by
  each with the translation model in DIR, counted as the install check counts it (translate-page.py's `translate`);
- speed: N rounds of one process per layout, the order alternating: its start, `import torch`, the pipeline built (the
  readers' models loaded), each page read once cold and REPEATS times warm; medians, least, most; the process's memory
  (its working set and commit charge after `import torch`, its peak working set and peak commit after the pages; with
  the lean torch OpenBLAS's own word on its build and the threads it keeps buffers for);
- every model the program can run on the processor, as the program loads it, on fixed inputs (`models`): LaMa
  (`taslation.mpscheck.lama_input`'s window and the same tiled two by two, each filled once cold and REPEATS times
  warm by `render.lama.LamaInpainter`, its picture before it is made bytes kept), the layout model
  (`mpscheck.layout_page`, every query's score, class and box: `detect.layout.LayoutModel.raw`) - both from
  --page-models (DIR when not given), where setup_models.py put them at its pins - and each of the three readers
  (charspot, nar, CPT: `taslation.ocr`) on every region of the synthetic pages, cut at its text box; then judged, the
  first round of each layout, by the PyPI layout's own Python with mpscheck's own comparisons and bounds
  (`compare_lama`: every value within `LAMA_LEVELS` of 255; `compare_layout`: the same boxes and classes within
  `LAYOUT_PX` and `LAYOUT_SCORE`), the readers by their texts and charspot's score (`judge`). A model that is missing
  or could not run is said (`models.<name>.error`);
- with --profile-out (the lean torch's leg), where the time goes (`profile`): each layout's Python once more, its
  threads (torch.get_num_threads, torch.__config__.parallel_info, the processor, torch's CPU capability), LaMa's 36
  FFT pairs timed with one thread, torch's own count and every logical processor, the CPT reader's products of one row
  timed alone (`linear_rows`: [1, k] x [k, n] with a bias on LINEAR_ROWS, torch's own threads), then LaMa's warm
  window run and the
  CPT reader's warm run over every crop of the first round, each once under torch.profiler (the processor, input
  shapes recorded): every operator's self time, the two layouts side by side (`profile_tables`: the PROFILE_TOP
  operators with the most self time in either and their difference, the operator-and-shapes groups apart most);
  all of it in PROFILE_OUT, the tables in the comparison's facts;
- then, with conda-forge's torch, once per layout, the variations MKL documents for seeing another of its code paths:
  MKL_CBWR=COMPATIBLE on any processor; on an Intel processor alone MKL_ENABLE_INSTRUCTIONS=AVX2 and =SSE4_2 (MKL says
  these are not available on other processors); each with the MKL libraries the process loaded and its results
  against its own first. No undocumented variable is used. (The lean torch has no MKL: not run.)

Run by the runner's Python. Each round runs this file again, by the layout's python with -I (`inner`): it imports
nothing of this checkout but tools/msix_native.py, by its path, for its census of the process's libraries; the models'
judgement runs it once more by the PyPI layout's python (`judge`), and the profile by each layout's (`profile_inner`).

The workflow's steps on Microsoft's C++ runtime run `inner` too, by the installed package's Python through its alias
(in the package), with --engine (llama-server --version, started by that Python: in the package as well), and
compare two such readings:

    python compare-torch.py --same A.json B.json --out SAME.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
NATIVE = ROOT / "tools" / "msix_native.py"
PAGES = ("tests/fixtures/sample_page.png", "tests/fixtures/sample_page2.png",
         "tests/fixtures/slanted/identity-slanted.png", "tests/fixtures/slanted/ink-slanted.png",
         "tests/fixtures/slanted/ink-stacked-slanted.png")
ROUTES = ("conda", "pypi")  # (the default pair; --lean makes it ("lean", "pypi"))
LAMA_SHAPES = ("window", "tiled")
MODELS = ("lama", "layout", "readers")  # (every model the program can run on the processor: `models_exercise`)
READERS = ("charspot", "nar", "cpt")
BOX_SLACK = 2  # pixels a box may move and be the same
CONFIDENCE_SLACK = 0.02
INNER_TIMEOUT_S = 15 * 60
PROFILE_TOP = 15  # the operators a profile's table shows: those with the most self time in either layout
PROFILE_SHAPES = 10  # the operator-and-input-shapes groups whose self time differs most
PROFILE_KEPT = 60  # the operator-and-input-shapes groups each profile keeps (the most self time first)
FFT_SHAPES = ((1, 192, 32, 33), (1, 192, 64, 66))  # LaMa's Fourier units' input: the window's, tiled 2 x 2's
FFT_PAIRS = 36  # LaMa's rfftn/irfftn pairs a run: 18 residual blocks of two Fourier units
# the CPT reader's products of one row (k, n: [1, k] x [k, n]), its decoding's linear layers one token at a time
LINEAR_ROWS = ((768, 768), (768, 6822), (3072, 768), (768, 3072))


# ------------------------------------------------------------------------------------------------- inside a layout
def inner(args: argparse.Namespace) -> int:
    begun = time.time()
    out: dict = {"started_to_script": begun - float(os.environ.get("COMPARE_STARTED") or begun),
                 "env": {k: v for k, v in os.environ.items() if k.startswith("MKL_")}}
    t = time.perf_counter()
    import torch

    out["import_torch"] = time.perf_counter() - t
    out["memory_after_import"] = memory()
    out["openblas"] = openblas_facts(torch)
    out["torch"] = {"version": torch.__version__, "file": torch.__file__, "threads": torch.get_num_threads(),
                    "mkl": torch.backends.mkl.is_available(), "openmp": torch.backends.openmp.is_available(),
                    "config": [line.strip() for line in torch.__config__.show().splitlines()
                               if "MKL" in line or "OpenMP" in line or "BLAS" in line][:12]}
    from PIL import Image

    from taslation.cli import build_pipeline
    from taslation.config import Settings

    t = time.perf_counter()
    pipeline = build_pipeline(Settings.load(None), "none", None)
    out["setup"] = time.perf_counter() - t
    pages = {}
    for page in args.pages:
        image = Image.open(page)
        image.load()
        times, first = [], None
        for i in range(1 + args.repeats):
            t = time.perf_counter()
            result = pipeline.process(image, use_cache=False, translate=False)
            times.append(time.perf_counter() - t)
            if first is None:
                first = result.to_dict()
        pages[Path(page).name] = {"cold": times[0], "warm": times[1:], "timings": first.get("timings") or {},
                                  "error": first.get("error") or "",
                                  "regions": [compact(r) for r in first.get("regions") or []]}
    out["pages"] = pages
    out["memory_after_pages"] = memory()
    if args.models_out:  # (the comparison's rounds; not the variations', nor the readings of the runtime's steps)
        out["models"] = models_exercise(args, {page: pages[Path(page).name]["regions"] for page in args.pages})
    out["memory_at_end"] = memory()
    spec = importlib.util.spec_from_file_location("msix_native", args.native)
    native = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    space: dict = {}
    exec(native.CENSUS, space)  # (its function, run in this process)
    held = space["census"]()
    out["census"] = {"openmp": held.get("openmp"), "mkl": held.get("mkl"), "vc_runtime": held.get("vc_runtime")}
    if args.engine:  # (a process this one starts: in the package when this one is)
        try:
            r = subprocess.run([str(args.engine), "--version"], capture_output=True, timeout=120)
            said = (r.stdout + r.stderr).decode("utf-8", "replace").strip().splitlines()
            out["engine"] = {"exit": r.returncode, "said": said[-3:]}
        except (OSError, subprocess.TimeoutExpired) as e:
            out["engine"] = {"exit": None, "said": [str(e)]}
    Path(args.out).write_text(json.dumps(out, indent=1), "utf-8")
    sys.stdout.flush()
    os._exit(0)  # (the pipeline's threads do not hold the round)


def memory() -> dict:
    """This process's working set, its peak, and its peak commit, in MB (Windows' GetProcessMemoryInfo); {} elsewhere."""
    if sys.platform != "win32":
        return {}
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD), ("peak_working_set", ctypes.c_size_t),
                    ("working_set", ctypes.c_size_t), ("peak_paged", ctypes.c_size_t), ("paged", ctypes.c_size_t),
                    ("peak_non_paged", ctypes.c_size_t), ("non_paged", ctypes.c_size_t),
                    ("commit", ctypes.c_size_t), ("peak_commit", ctypes.c_size_t)]

    counters = Counters()
    counters.cb = ctypes.sizeof(Counters)
    kernel, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        return {}
    mb = 1 << 20
    return {"working_set_mb": round(counters.working_set / mb, 1),
            "peak_working_set_mb": round(counters.peak_working_set / mb, 1),
            "commit_mb": round(counters.commit / mb, 1), "peak_commit_mb": round(counters.peak_commit / mb, 1)}


def openblas_facts(torch) -> dict:
    """OpenBLAS's own word, where torch\\lib holds it (the lean torch): its build (openblas_get_config) and the threads
    it keeps a work buffer for (openblas_get_num_threads); {} without it."""
    path = Path(torch.__file__).parent / "lib" / "openblas.dll"
    if not path.is_file():
        return {}
    try:
        import ctypes

        lib = ctypes.CDLL(str(path))
        lib.openblas_get_config.restype = ctypes.c_char_p
        return {"config": lib.openblas_get_config().decode("ascii", "replace").strip(),
                "threads": int(lib.openblas_get_num_threads())}
    except (OSError, AttributeError) as e:
        return {"error": str(e)[:200]}


def models_exercise(args: argparse.Namespace, regions: dict[str, list[dict]]) -> dict:
    """Every model the program can run on the processor (`MODELS`), each as the program loads it there, on fixed
    inputs: its load, its first (cold) and REPEATS more (warm) runs; what each gave kept for the judgement outside:
    LaMa's pictures before they are made bytes and the layout model's queries as MODELS_OUT-lama-<shape>.npy and
    MODELS_OUT-layout.npz, the readers' texts and charspot's score in the result. *regions*: each page's regions of the
    first reading (their text boxes are cut for the readers). A model that is missing or could not run: its error."""
    out: dict = {}
    for name, part in (("lama", _lama), ("layout", _layout), ("readers", _readers)):
        try:
            out[name] = part(args, regions)
        except Exception as e:  # (said, and judged as missing outside)
            out[name] = {"error": f"{type(e).__name__}: {e}"[:300]}
    return out


def _page_models(args: argparse.Namespace) -> Path:
    return Path(args.page_models or os.environ["TASLATION_MODELS_DIR"])


def _timed(call, repeats: int) -> tuple[list[float], object]:
    times, first = [], None
    for i in range(1 + repeats):
        t = time.perf_counter()
        got = call()
        times.append(time.perf_counter() - t)
        first = got if i == 0 else first
    return times, first


def _lama(args: argparse.Namespace, regions: dict) -> dict:
    import numpy as np

    from taslation import mpscheck

    path = mpscheck.files_of(mpscheck.LAMA, _page_models(args))[0]
    if not path.is_file():
        return {"error": f"no model: {path.name} is not in {path.parent.parent}"}
    t = time.perf_counter()
    inpainter = mpscheck._maker(mpscheck.LAMA, _page_models(args))("cpu")  # (as the page loads it on the processor)
    out: dict = {"load": time.perf_counter() - t}
    image, hole = mpscheck.lama_input()
    shapes = {"window": (image, hole), "tiled": (np.tile(image, (2, 2, 1)), np.tile(hole, (2, 2)))}
    for name in LAMA_SHAPES:
        picture, mask = shapes[name]
        times, _filled = _timed(lambda: inpainter.run(picture, mask), args.repeats)
        out[name] = {"cold": times[0], "warm": times[1:], "shape": list(picture.shape)}
        if args.models_out:
            np.save(f"{args.models_out}-lama-{name}.npy", inpainter.raw(picture, mask))
    return out


def _layout(args: argparse.Namespace, regions: dict) -> dict:
    import numpy as np

    from taslation import mpscheck

    files = mpscheck.files_of(mpscheck.LAYOUT, _page_models(args))
    if not all(f.is_file() for f in files):
        return {"error": "no model: " + ", ".join(f.name for f in files if not f.is_file()) + " not there"}
    t = time.perf_counter()
    model = mpscheck._maker(mpscheck.LAYOUT, _page_models(args))("cpu")  # (folded, as the page loads it there)
    out: dict = {"load": time.perf_counter() - t}
    page = mpscheck.layout_page()
    times, raw = _timed(lambda: model.raw(page), args.repeats)
    out.update({"cold": times[0], "warm": times[1:], "queries": int(len(raw[0])),
                "boxes": int(np.count_nonzero(np.asarray(raw[0]) >= mpscheck.LAYOUT_SURE))})
    if args.models_out:
        np.savez(f"{args.models_out}-layout.npz", scores=raw[0], ids=raw[1], boxes=raw[2])
    return out


def _readers(args: argparse.Namespace, regions: dict) -> dict:
    from taslation.config import OCR_CHARSPOT, reading_models
    from taslation.ocr.charspot import CharspotEngine
    from taslation.ocr.cpt import CptEngine
    from taslation.ocr.nar import NarEngine

    models = Path(os.environ["TASLATION_MODELS_DIR"])
    second = reading_models(models)
    if not second:
        return {"error": "no model: the second and third readers are not in the models folder"}
    t = time.perf_counter()
    engines = {"charspot": CharspotEngine(models / OCR_CHARSPOT.dirname), "nar": NarEngine(models / second[0].dirname),
               "cpt": CptEngine(models / second[1].dirname)}
    out: dict = {"load": time.perf_counter() - t, "third": second[1].dirname, "crops": {}, "seconds": {}}
    for key, crop in _crops(regions):
        said: dict = {}
        for name, engine in engines.items():
            t = time.perf_counter()
            if name == "charspot":
                reading = engine.read_chars(crop)
                said[name], said["charspot_score"] = reading.text, round(float(reading.score), 6)
            else:
                said[name] = engine.read(crop)
            out["seconds"][name] = out["seconds"].get(name, 0.0) + time.perf_counter() - t
        out["crops"][key] = said
    return out


def _crops(regions: dict):
    """Each region's text box (its box without one) cut from its page, 4 pixels at least each way: (page#i, crop)."""
    from PIL import Image

    for page, found in regions.items():
        image = Image.open(page).convert("RGB")
        for i, region in enumerate(found):
            box = region.get("text_box") or region.get("bbox")
            if not box or box[2] - box[0] < 4 or box[3] - box[1] < 4:
                continue
            yield f"{Path(page).name}#{i}", image.crop(tuple(int(v) for v in box))


def judge(a: str, b: str) -> dict:
    """The models' outputs of one layout (*a*, a MODELS_OUT prefix: the one judged) against another's (*b*: the
    reference, PyPI's torch), by `taslation.mpscheck`'s own comparisons and bounds - run by a layout's Python, which
    has numpy and taslation."""
    import numpy as np

    from taslation import mpscheck

    out: dict = {"lama": {}, "layout": {}}
    for name in LAMA_SHAPES:
        files = [Path(f"{prefix}-lama-{name}.npy") for prefix in (a, b)]
        if not all(f.is_file() for f in files):
            out["lama"][name] = {"ok": False, "found": "no picture of both"}
            continue
        ok, found = mpscheck.compare_lama(np.load(files[1]), np.load(files[0]))
        out["lama"][name] = {"ok": ok, "found": found}
    files = [Path(f"{prefix}-layout.npz") for prefix in (a, b)]
    if all(f.is_file() for f in files):
        got, want = (np.load(f) for f in files)
        ok, found = mpscheck.compare_layout((want["scores"], want["ids"], want["boxes"]),
                                            (got["scores"], got["ids"], got["boxes"]))
        out["layout"] = {"ok": ok, "found": found}
    else:
        out["layout"] = {"ok": False, "found": "no queries of both"}
    return out


def same_readers(a: dict, b: dict) -> dict:
    """The readers' outputs of two layouts on the same crops: the same texts from each reader, charspot's score within
    `CONFIDENCE_SLACK`; what differs."""
    crops_a, crops_b = (x.get("crops") or {} for x in (a, b))
    notes, most = [], 0.0
    if set(crops_a) != set(crops_b):
        notes.append(f"{len(crops_a)} crops against {len(crops_b)}")
    for key in sorted(set(crops_a) & set(crops_b)):
        x, y = crops_a[key], crops_b[key]
        for name in READERS:
            if x.get(name) != y.get(name):
                notes.append(f"{key}: {name} {x.get(name)!r} against {y.get(name)!r}")
        if isinstance(x.get("charspot_score"), float) and isinstance(y.get("charspot_score"), float):
            most = max(most, abs(x["charspot_score"] - y["charspot_score"]))
    if most > CONFIDENCE_SLACK:
        notes.append(f"charspot's score up to {most:.4f} apart")
    return {"ok": not notes and bool(crops_a), "crops": len(crops_a), "differences": notes[:20],
            "score_max_difference": round(most, 6)}


# ------------------------------------------------------------------------------------------------- where the time goes
def profile_inner(args: argparse.Namespace) -> int:
    """Inside a layout, by its python: torch's threads and how it runs them, LaMa's FFT pairs timed (`fft_pairs`), the
    products of one row timed (`linear_rows`), then LaMa's warm window run and the CPT reader's warm run over every
    crop of *args.regions* (`_crops`), each profiled (`profiled`); a model that is missing or could not run: its
    error. Written to *args.out*."""
    import torch

    out: dict = {"torch": torch.__version__, "threads": torch.get_num_threads(), "logical": os.cpu_count(),
                 "parallel_info": [line.strip() for line in torch.__config__.parallel_info().splitlines()
                                   if line.strip()],
                 "capability": _capability(torch), "mkl": torch.backends.mkl.is_available(), "processor": cpu()}
    out["fft_pairs_s"] = fft_pairs(torch)
    out["linear_rows_us"] = linear_rows(torch)
    regions = json.loads(Path(args.regions).read_text("utf-8")) if args.regions else {}
    for name, make in (("lama_window", _lama_window), ("cpt", _cpt_crops)):
        try:
            out[name] = profiled(torch, make(args, regions))
        except Exception as e:  # (said; the other run still measured)
            out[name] = {"error": f"{type(e).__name__}: {e}"[:300]}
    Path(args.out).write_text(json.dumps(out, indent=1), "utf-8")
    sys.stdout.flush()
    os._exit(0)  # (the models' threads do not hold the process)


def _capability(torch) -> str:
    """The CPU capability ATen's kernels were chosen for (torch.backends.cpu.get_cpu_capability), or why not said."""
    try:
        return str(torch.backends.cpu.get_cpu_capability())
    except Exception as e:  # noqa: BLE001 - a fact, not a check
        return f"not said ({type(e).__name__})"


def fft_pairs(torch) -> dict:
    """LaMa's `FFT_PAIRS` rfftn/irfftn pairs (norm "ortho", the last two dimensions) on each of `FFT_SHAPES`, the best
    of five, with one thread, torch's own count and every logical processor: {shape: {threads: seconds}}; torch's own
    count set again after."""
    own, logical = torch.get_num_threads(), os.cpu_count() or 1
    generator = torch.Generator().manual_seed(0)
    out: dict = {}
    for shape in FFT_SHAPES:
        x = torch.rand(*shape, generator=generator)
        size = tuple(shape[-2:])
        times = {}
        for threads in sorted({1, own, logical}):
            torch.set_num_threads(threads)
            torch.fft.irfftn(torch.fft.rfftn(x, dim=(-2, -1), norm="ortho"), s=size, dim=(-2, -1), norm="ortho")
            best = float("inf")
            for _ in range(5):
                t = time.perf_counter()
                for _ in range(FFT_PAIRS):
                    torch.fft.irfftn(torch.fft.rfftn(x, dim=(-2, -1), norm="ortho"), s=size, dim=(-2, -1),
                                     norm="ortho")
                best = min(best, time.perf_counter() - t)
            times[str(threads)] = round(best, 4)
        out["(" + ", ".join(map(str, shape)) + ")"] = times
    torch.set_num_threads(own)
    return out


def linear_rows(torch, shapes=LINEAR_ROWS) -> dict:
    """A product of one row (torch.nn.functional.linear: addmm, as the reader's linear layers) on each of *shapes*,
    [1, k] x [k, n] with a bias, with torch's own threads: microseconds a call, the best of five rounds of 100 after
    20 to warm: {"[1,k]x[k,n]": us}."""
    generator = torch.Generator().manual_seed(0)
    out: dict = {}
    for k, n in shapes:
        x, w, b = (torch.rand(*s, generator=generator) for s in ((1, k), (n, k), (n,)))
        for _ in range(20):
            torch.nn.functional.linear(x, w, b)
        best = float("inf")
        for _ in range(5):
            t = time.perf_counter()
            for _ in range(100):
                torch.nn.functional.linear(x, w, b)
            best = min(best, time.perf_counter() - t)
        out[f"[1,{k}]x[{k},{n}]"] = round(best / 100 * 1e6, 1)
    return out


def profiled(torch, call) -> dict:
    """*call* (a model's run) twice to be warm, three times timed, then once under the profiler - torch.profiler on the
    processor with input shapes recorded; the legacy profiler where it cannot start -: the median seconds, the seconds
    profiled, which profiler, every operator's self and total CPU time (ms) and calls (the most self time first),
    and the `PROFILE_KEPT` operator-and-input-shapes groups with the most self time."""
    call()
    call()
    times = []
    for _ in range(3):
        t = time.perf_counter()
        call()
        times.append(time.perf_counter() - t)
    out: dict = {"seconds": round(statistics.median(times), 4)}
    tried = []
    for how in ("torch.profiler", "torch.autograd.profiler_legacy"):
        try:
            if how == "torch.profiler":
                from torch.profiler import ProfilerActivity, profile

                prof = profile(activities=[ProfilerActivity.CPU], record_shapes=True)
            else:
                from torch.autograd.profiler_legacy import profile

                prof = profile(record_shapes=True)
            with prof:  # (the run alone timed: the profiler's own start is not the model's)
                t = time.perf_counter()
                call()
                out["profiled_seconds"] = round(time.perf_counter() - t, 4)
            out["ops"] = _events(prof.key_averages(), False)
            out["shapes"] = _events(prof.key_averages(group_by_input_shape=True), True)[:PROFILE_KEPT]
            out["profiler"] = how
            if tried:
                out["profiler_tried"] = tried
            return out
        except Exception as e:  # noqa: BLE001 - the next profiler, and said
            tried.append(f"{how}: {type(e).__name__}: {e}"[:300])
    out["error"] = "; ".join(tried)
    return out


def _events(averages, shapes: bool) -> list[dict]:
    rows = [{"name": e.key, **({"shapes": str(e.input_shapes)} if shapes else {}),
             "self_ms": round(e.self_cpu_time_total / 1e3, 3), "total_ms": round(e.cpu_time_total / 1e3, 3),
             "calls": int(e.count)} for e in averages]
    return sorted(rows, key=lambda r: -r["self_ms"])


def _lama_window(args: argparse.Namespace, regions: dict):
    from taslation import mpscheck

    path = mpscheck.files_of(mpscheck.LAMA, _page_models(args))[0]
    if not path.is_file():
        raise FileNotFoundError(f"no model: {path.name} is not in {path.parent.parent}")
    inpainter = mpscheck._maker(mpscheck.LAMA, _page_models(args))("cpu")  # (as the page loads it on the processor)
    image, hole = mpscheck.lama_input()
    return lambda: inpainter.run(image, hole)


def _cpt_crops(args: argparse.Namespace, regions: dict):
    from taslation.config import reading_models
    from taslation.ocr.cpt import CptEngine

    models = Path(os.environ["TASLATION_MODELS_DIR"])
    second = reading_models(models)
    if not second:
        raise FileNotFoundError("no model: the second and third readers are not in the models folder")
    engine = CptEngine(models / second[1].dirname)
    crops = [crop for _key, crop in _crops(regions)]
    if not crops:
        raise ValueError("no region to read on the pages")
    return lambda: [engine.read(crop) for crop in crops]


def profile_tables(ours: dict, pypi: dict, top: int = PROFILE_TOP, apart: int = PROFILE_SHAPES) -> dict:
    """One profiled run (`profiled`) of two layouts side by side: the *top* operators with the most self time in
    either, each with both self times (ms), both calls and the difference (ours - PyPI's); the self time of every
    operator summed; and the *apart* operator-and-input-shapes groups both kept whose self time differs most."""
    def by(rows: list[dict], key) -> dict:
        return {key(r): r for r in rows}

    a, b = by(ours.get("ops") or [], lambda r: r["name"]), by(pypi.get("ops") or [], lambda r: r["name"])
    names = sorted(set(a) | set(b), key=lambda n: (-max((a.get(n) or {}).get("self_ms", 0.0),
                                                        (b.get(n) or {}).get("self_ms", 0.0)), n))[:top]

    def row(name: str, x: dict | None, y: dict | None) -> dict:
        x, y = x or {}, y or {}
        return {"name": name, "ours_ms": x.get("self_ms"), "ours_calls": x.get("calls"), "pypi_ms": y.get("self_ms"),
                "pypi_calls": y.get("calls"),
                "difference_ms": round((x.get("self_ms") or 0.0) - (y.get("self_ms") or 0.0), 3)}

    out: dict = {"seconds": [ours.get("seconds"), pypi.get("seconds")],
                 "profiled_seconds": [ours.get("profiled_seconds"), pypi.get("profiled_seconds")],
                 "rows": [row(n, a.get(n), b.get(n)) for n in names]}
    out["every_operator_ms"] = [round(sum(r["self_ms"] for r in rows), 3) for rows in (a.values(), b.values())]
    out["every_operator_ms"].append(round(out["every_operator_ms"][0] - out["every_operator_ms"][1], 3))
    sa = by(ours.get("shapes") or [], lambda r: (r["name"], r.get("shapes", "")))
    sb = by(pypi.get("shapes") or [], lambda r: (r["name"], r.get("shapes", "")))
    both = [row(f"{k[0]} {k[1]}", sa[k], sb[k]) for k in set(sa) & set(sb)]
    out["shapes_apart"] = sorted(both, key=lambda r: (-abs(r["difference_ms"]), r["name"]))[:apart]
    return out


def profile(layouts: dict[str, Path], work: Path, runs: dict[str, list[dict]], routes: tuple[str, str],
            pages: list[str], page_models: Path | None, out_file: Path) -> dict:
    """Where the time goes: each layout's python runs `profile_inner` once (the regions of the first round read, ours
    first), the whole of what each found written to *out_file*, and the comparison's part returned: each layout's
    threads, FFT pairs and products of one row, `profile_tables` for LaMa's window and the CPT reader, and what was
    found in words (`said`, for the workflow's findings)."""
    first = next((r for route in routes for r in runs[route] if "error" not in r), None)
    regions = {page: first["pages"][Path(page).name]["regions"] for page in pages
               if first and Path(page).name in first["pages"]}
    regions_file = work / "profile-regions.json"
    regions_file.write_text(json.dumps(regions), "utf-8")
    inner: dict = {}
    for route in routes:
        target = work / f"profile-{route}.json"
        target.unlink(missing_ok=True)
        command = [str(layouts[route] / "python" / "python.exe"), "-I", str(Path(__file__).resolve()), "--profile",
                   "--regions", str(regions_file), "--out", str(target),
                   *(["--page-models", str(page_models)] if page_models else [])]
        try:
            r = subprocess.run(command, cwd=work, capture_output=True, timeout=INNER_TIMEOUT_S,
                               env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            tail = r.stderr.decode("utf-8", "replace").strip().splitlines()[-6:]
            inner[route] = json.loads(target.read_text("utf-8")) if target.is_file() else {
                "error": f"exit code {r.returncode}: " + " | ".join(tail)}
        except subprocess.TimeoutExpired:
            inner[route] = {"error": f"no result in {INNER_TIMEOUT_S} s"}
    found: dict = {"routes": list(routes), "facts": {}, "runs": {}}
    for route in routes:
        got = inner[route]
        found["facts"][route] = {k: got.get(k) for k in ("error", "torch", "threads", "logical", "capability", "mkl",
                                                         "parallel_info", "fft_pairs_s", "linear_rows_us") if k in got}
    for name in ("lama_window", "cpt"):
        a, b = (inner[route].get(name) or {"error": inner[route].get("error", "not run")} for route in routes)
        errors = {route: run["error"] for route, run in zip(routes, (a, b)) if run.get("error")}
        found["runs"][name] = {"error": errors} if errors else profile_tables(a, b)
    said = []
    labels = {"lama_window": "LaMa, the window", "cpt": "CPT, every crop"}
    for name, table in found["runs"].items():
        if "error" in table:
            said.append(f"{labels[name]}: not profiled ({'; '.join(f'{k}: {v}' for k, v in table['error'].items())})")
            continue
        most = sorted(table["rows"], key=lambda r: -abs(r["difference_ms"]))[:3]
        every = table["every_operator_ms"]
        said.append(f"{labels[name]}: every operator {every[0]} ms against {every[1]} ms; most apart "
                    + ", ".join(f"{r['name']} {r['difference_ms']:+} ms" for r in most))
    facts = found["facts"]
    pairs = {route: (facts[route].get("fft_pairs_s") or {}).get("(1, 192, 32, 33)") or {} for route in routes}
    said.append("FFT pairs on (1, 192, 32, 33): " + "; ".join(
        f"{route} " + ", ".join(f"{n} thread{'' if n == '1' else 's'} {s} s" for n, s in pairs[route].items())
        for route in routes))
    rows = [facts[route].get("linear_rows_us") or {} for route in routes]
    if rows[0] or rows[1]:
        said.append("products of one row, us a call: " + "; ".join(
            f"{shape} {rows[0].get(shape)} against {rows[1].get(shape)}"
            for shape in dict.fromkeys([*rows[0], *rows[1]])))
    said.append("threads " + " against ".join(f"{facts[route].get('threads')} of {facts[route].get('logical')} "
                                               f"({facts[route].get('capability')})" for route in routes))
    found["said"] = "; ".join(said)
    out_file.write_text(json.dumps({"routes": list(routes), "inner": inner, "compared": found}, indent=1), "utf-8")
    return found


def compact(region: dict) -> dict:
    return {k: region.get(k) for k in ("order", "unit", "kind", "bbox", "text_box", "source_text", "status",
                                       "ocr_confidence")}


# ------------------------------------------------------------------------------------------------- outside
def cpu() -> dict:
    out = {"processor": platform.processor(), "cores": os.cpu_count(), "name": ""}
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                out["name"] = str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
        except OSError:
            pass
    said = f"{out['processor']} {out['name']}"
    out["vendor"] = "Intel" if "GenuineIntel" in said or "Intel" in said else (
        "AMD" if "AuthenticAMD" in said or "AMD" in said else "other")
    return out


def round_once(layout: Path, work: Path, label: str, pages: list[str], repeats: int, extra_env: dict,
               page_models: Path | None = None, models: bool = True) -> dict:
    out_file = work / f"round-{label}.json"
    out_file.unlink(missing_ok=True)
    env = {**os.environ, **extra_env, "COMPARE_STARTED": repr(time.time()), "PYTHONIOENCODING": "utf-8"}
    py = layout / "python" / "python.exe"
    command = [str(py), "-I", str(Path(__file__).resolve()), "--inner", "--native", str(NATIVE),
               "--repeats", str(repeats), "--out", str(out_file),
               *(["--models-out", str(work / f"models-{label}")] if models else []),
               *(["--page-models", str(page_models)] if page_models else []), "--pages", *pages]
    t = time.perf_counter()
    try:
        r = subprocess.run(command, cwd=work, capture_output=True, timeout=INNER_TIMEOUT_S, env=env)
    except subprocess.TimeoutExpired:
        return {"error": f"no result in {INNER_TIMEOUT_S} s"}
    wall = time.perf_counter() - t
    if r.returncode != 0 or not out_file.is_file():
        tail = r.stderr.decode("utf-8", "replace").strip().splitlines()[-8:]
        return {"error": f"exit code {r.returncode}: " + " | ".join(tail)}
    data = json.loads(out_file.read_text("utf-8"))
    data["process"] = wall
    return data


def stats(values: list[float]) -> dict:
    values = [float(v) for v in values if v is not None]
    if not values:
        return {"n": 0}
    return {"n": len(values), "median": round(statistics.median(values), 3), "least": round(min(values), 3),
            "most": round(max(values), 3)}


def same_regions(a: list[dict], b: list[dict]) -> tuple[bool, list[str], float]:
    """Whether two readings of a page are the same (boxes within `BOX_SLACK`), what differs, and the largest
    difference of the readers' confidence."""
    notes, most = [], 0.0
    if len(a) != len(b):
        notes.append(f"{len(a)} regions against {len(b)}")
    for i, (x, y) in enumerate(zip(a, b)):
        for key in ("kind", "source_text", "status", "unit", "order"):
            if x.get(key) != y.get(key):
                notes.append(f"region {i}: {key} {x.get(key)!r} against {y.get(key)!r}")
        for key in ("bbox", "text_box"):
            p, q = x.get(key) or [], y.get(key) or []
            if len(p) != len(q) or any(abs(float(u) - float(v)) > BOX_SLACK for u, v in zip(p, q)):
                notes.append(f"region {i}: {key} {p} against {q}")
        cx, cy = x.get("ocr_confidence"), y.get("ocr_confidence")
        if isinstance(cx, (int, float)) and isinstance(cy, (int, float)):
            most = max(most, abs(cx - cy))
            if abs(cx - cy) > CONFIDENCE_SLACK:
                notes.append(f"region {i}: confidence {cx:.3f} against {cy:.3f}")
    return not notes, notes, round(most, 4)


def speed(runs: list[dict]) -> dict:
    good = [r for r in runs if "error" not in r]
    out = {"rounds": len(runs), "failed": [r["error"] for r in runs if "error" in r],
           "process_s": stats([r["process"] for r in good]),
           "start_to_script_s": stats([r["started_to_script"] for r in good]),
           "import_torch_s": stats([r["import_torch"] for r in good]), "setup_s": stats([r["setup"] for r in good]),
           "cold_s": {}, "warm_s": {}}
    names = sorted({name for r in good for name in r["pages"]})
    for name in names:
        out["cold_s"][name] = stats([r["pages"][name]["cold"] for r in good if name in r["pages"]])
        out["warm_s"][name] = stats([w for r in good if name in r["pages"] for w in r["pages"][name]["warm"]])
    out["all_pages_warm_s"] = stats([sum(statistics.median(r["pages"][n]["warm"]) for n in r["pages"]
                                         if r["pages"][n]["warm"]) for r in good])
    ran = {name: [(r.get("models") or {}).get(name) or {} for r in good] for name in MODELS}
    lama = [m for m in ran["lama"] if m and "error" not in m]
    out["lama_load_s"] = stats([m["load"] for m in lama])
    for name in LAMA_SHAPES:
        out[f"lama_{name}_cold_s"] = stats([m[name]["cold"] for m in lama if name in m])
        out[f"lama_{name}_warm_s"] = stats([w for m in lama if name in m for w in m[name]["warm"]])
    layout = [m for m in ran["layout"] if m and "error" not in m]
    out["layout_load_s"] = stats([m["load"] for m in layout])
    out["layout_cold_s"] = stats([m["cold"] for m in layout])
    out["layout_warm_s"] = stats([w for m in layout for w in m["warm"]])
    readers = [m for m in ran["readers"] if m and "error" not in m]
    out["readers_load_s"] = stats([m["load"] for m in readers])
    for name in READERS:
        out[f"readers_{name}_s"] = stats([m["seconds"][name] for m in readers if name in m["seconds"]])
    out["models_errors"] = {name: sorted({m["error"] for m in ran[name] if "error" in m}) for name in MODELS
                            if any("error" in m for m in ran[name])}
    for key in ("memory_after_import", "memory_after_pages", "memory_at_end"):
        out[key] = {k: stats([(r.get(key) or {}).get(k) for r in good if (r.get(key) or {}).get(k) is not None])
                    for k in ("working_set_mb", "peak_working_set_mb", "commit_mb", "peak_commit_mb")}
    out["openblas"] = next((r["openblas"] for r in good if r.get("openblas")), {})
    return out


def results(runs: dict[str, list[dict]], routes: tuple[str, str] = ROUTES) -> dict:
    firsts = {route: next((r for r in runs[route] if "error" not in r), None) for route in routes}
    out: dict = {"pages": {}, "stable": {}}
    for route in routes:  # each layout against its own first round
        good = [r for r in runs[route] if "error" not in r]
        out["stable"][route] = all(same_regions(firsts[route]["pages"][n]["regions"], r["pages"][n]["regions"])[0]
                                   for r in good[1:] for n in firsts[route]["pages"] if n in r["pages"]) \
            if firsts[route] else None
    if not all(firsts.values()):
        out["equal"] = None
        return out
    equal = True
    for name, page in firsts[routes[0]]["pages"].items():
        other = firsts[routes[1]]["pages"].get(name)
        if other is None:
            continue
        same, notes, most = same_regions(page["regions"], other["regions"])
        equal = equal and same
        out["pages"][name] = {"same": same, "regions": len(page["regions"]), "differences": notes[:20],
                              "confidence_max_difference": most, "errors": [page["error"], other["error"]]}
    out["equal"] = equal
    return out


def same_readings(a: dict, b: dict) -> dict:
    """Two `inner` readings of the same pages compared: whether each page's regions are the same, and what differs."""
    pages, same = {}, True
    for name, page in (a.get("pages") or {}).items():
        other = (b.get("pages") or {}).get(name)
        if other is None:
            pages[name], same = {"same": False, "differences": ["not read in the second"]}, False
            continue
        alike, notes, most = same_regions(page["regions"], other["regions"])
        same = same and alike and not page.get("error") and not other.get("error")
        pages[name] = {"same": alike, "regions": len(page["regions"]), "differences": notes[:20],
                       "confidence_max_difference": most, "errors": [page.get("error"), other.get("error")]}
    return {"same": same and bool(pages), "pages": pages}


def models_judged(reference: Path, work: Path, runs: dict[str, list[dict]], routes: tuple[str, str]) -> dict:
    """Each model's outputs of the first round of each layout judged (`judge`, by the *reference* layout's Python):
    per model whether it ran in both (its error otherwise) and whether the two agree within mpscheck's bounds, and
    what was found in words (`said`, for the workflow's check)."""
    firsts = {route: next((r for r in runs[route] if "error" not in r), None) for route in routes}
    out: dict = {}

    def ran(route: str, name: str) -> dict:
        if firsts[route] is None:
            return {"error": "no round"}
        return (firsts[route].get("models") or {}).get(name) or {"error": "not run"}

    errors = {name: {route: ran(route, name).get("error") for route in routes} for name in MODELS}
    judged_file = work / "models-judged.json"
    judged_file.unlink(missing_ok=True)
    if all(firsts.values()):
        prefixes = [str(work / f"models-{route}-{runs[route].index(firsts[route])}") for route in routes]
        r = subprocess.run([str(reference / "python" / "python.exe"), "-I", str(Path(__file__).resolve()), "--judge",
                            *prefixes, "--out", str(judged_file)], capture_output=True, timeout=INNER_TIMEOUT_S)
        if r.returncode != 0:
            print("the judgement failed: " + r.stderr.decode("utf-8", "replace")[-1500:], flush=True)
    judged = json.loads(judged_file.read_text("utf-8")) if judged_file.is_file() else {}
    for name in ("lama", "layout"):
        missing = {route: e for route, e in errors[name].items() if e}
        verdict = judged.get(name) or {}
        if missing:
            out[name] = {"ok": False, "error": missing}
        elif name == "lama":
            out[name] = {"ok": bool(verdict) and all(v.get("ok") for v in verdict.values()), "shapes": verdict}
        else:
            out[name] = {"ok": bool(verdict.get("ok")), "found": verdict.get("found", "not judged")}
    missing = {route: e for route, e in errors["readers"].items() if e}
    out["readers"] = {"ok": False, "error": missing} if missing else same_readers(
        *(ran(route, "readers") for route in routes))
    for name, verdict in out.items():
        if "error" in verdict:
            verdict["said"] = "; ".join(f"{route}: {e}" for route, e in verdict["error"].items())
        elif name == "lama":
            verdict["said"] = "; ".join(f"{shape}: {v.get('found')}" for shape, v in verdict["shapes"].items()) or \
                "not judged"
        elif name == "layout":
            verdict["said"] = str(verdict["found"])
        else:
            verdict["said"] = (f"{verdict['crops']} crops, charspot's score at most {verdict['score_max_difference']} "
                               f"apart" + ("; " + "; ".join(verdict["differences"]) if verdict["differences"] else ""))
    return out


def translate_counts(layout: Path, work: Path, label: str) -> dict:
    spec = importlib.util.spec_from_file_location("translate_page", HERE.parent / "install-check" / "translate-page.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder = work / f"translate-{label}"
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / "counts.json"
    page = ROOT / PAGES[0]
    command = [str(layout / "python" / "python.exe"), "-I", "-m", "taslation", "translate", str(page), "--json"]
    code = module.translate(page, command, cwd=folder, out=out)
    counts = json.loads(out.read_text("utf-8")) if out.is_file() else {}
    counts["exit"] = code
    return counts


def main() -> int:
    ap = argparse.ArgumentParser(description="the package's torch against torch from PyPI (findings only)")
    ap.add_argument("--inner", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--native", type=Path, default=NATIVE, help=argparse.SUPPRESS)
    ap.add_argument("--engine", type=Path, help="inner: llama-server.exe, started with --version")
    ap.add_argument("--same", nargs=2, type=Path, metavar="READING", help="compare two inner readings")
    ap.add_argument("--pages", nargs="+", default=[])
    ap.add_argument("--models-out", default="", help=argparse.SUPPRESS)
    ap.add_argument("--judge", nargs=2, metavar="MODELS_OUT", help=argparse.SUPPRESS)  # (the one judged, the reference)
    ap.add_argument("--profile", action="store_true", help=argparse.SUPPRESS)  # (`profile_inner`)
    ap.add_argument("--regions", default="", help=argparse.SUPPRESS)  # (the profile's: the first round's regions)
    ap.add_argument("--profile-out", type=Path, help="where the time goes (torch.profiler, both layouts): this JSON")
    ap.add_argument("--conda", type=Path, help="the layout with conda-forge's torch")
    ap.add_argument("--lean", type=Path, help="the layout with the lean torch (in place of --conda)")
    ap.add_argument("--pypi", type=Path)
    ap.add_argument("--models", type=Path)
    ap.add_argument("--page-models", type=Path, help="where LaMa and the layout model are (default: --models)")
    ap.add_argument("--work", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--repeats", type=int, default=2)
    args = ap.parse_args()
    if args.inner:
        return inner(args)
    if args.profile:
        return profile_inner(args)
    if args.judge:
        args.out.write_text(json.dumps(judge(*args.judge), indent=1), "utf-8")
        return 0
    if args.same:
        a, b = (json.loads(path.read_text("utf-8")) for path in args.same)
        found = same_readings(a, b)
        args.out.write_text(json.dumps(found, indent=1), "utf-8")
        print(json.dumps(found, indent=1)[:4000])
        return 0
    if (args.conda is None) == (args.lean is None) or args.pypi is None:
        ap.error("--conda or --lean, and --pypi")
    routes = ("lean", "pypi") if args.lean is not None else ROUTES
    ours = routes[0]
    layouts = {ours: (args.lean or args.conda).resolve(), "pypi": args.pypi.resolve()}
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    # each layout's TASlation: its state in the work folder, the models the package's first-run window downloaded
    os.environ["TASLATION_STATE_DIR"] = str(work / "state")
    os.environ["TASLATION_MODELS_DIR"] = str(args.models.resolve())
    pages = [str(ROOT / p) for p in PAGES if (ROOT / p).is_file()]
    found: dict = {"cpu": cpu(), "rounds": args.rounds, "repeats": args.repeats,
                   "pages": [Path(p).name for p in pages], "layouts": {k: str(v) for k, v in layouts.items()},
                   "routes": list(routes)}
    print(f"processor: {found['cpu']}", flush=True)
    runs: dict[str, list[dict]] = {route: [] for route in routes}
    page_models = args.page_models.resolve() if args.page_models else None
    for i in range(args.rounds):
        for route in (routes if i % 2 == 0 else routes[::-1]):
            run = round_once(layouts[route], work, f"{route}-{i}", pages, args.repeats, {}, page_models)
            runs[route].append(run)
            print(f"round {i + 1} {route}: " + (run["error"] if "error" in run else
                                                f"{run['process']:.1f} s, import torch {run['import_torch']:.2f} s, "
                                                f"setup {run['setup']:.1f} s"), flush=True)
    found["torch"] = {route: next((r["torch"] for r in runs[route] if "torch" in r), None) for route in routes}
    found["census"] = {route: next((r["census"] for r in runs[route] if "census" in r), None) for route in routes}
    found["speed"] = {route: speed(runs[route]) for route in routes}
    medians = {route: (found["speed"][route]["all_pages_warm_s"] or {}).get("median") for route in routes}
    if all(medians.values()):
        found["speed"][f"{ours}_over_pypi_warm"] = round(medians[ours] / medians["pypi"], 3)
    found["models"] = models_judged(layouts["pypi"], work, runs, routes)
    print(f"models: {json.dumps(found['models'])[:2000]}", flush=True)
    found["results"] = results(runs, routes)
    print(f"results equal: {found['results'].get('equal')}; stable: {found['results'].get('stable')}", flush=True)
    if args.profile_out:
        found["profile"] = profile(layouts, work, runs, routes, pages, page_models, args.profile_out.resolve())
        print(f"profile: {found['profile']['said'][:3000]}", flush=True)
    found["translate"] = {}
    for route in routes:
        found["translate"][route] = translate_counts(layouts[route], work, route)
    keys = ("bubbles", "regions", "read", "translated", "statuses")
    a, b = found["translate"][ours], found["translate"]["pypi"]
    found["translate"]["same_counts"] = all(a.get(k) == b.get(k) for k in keys) and a.get("ok") == b.get("ok")
    variations = [("MKL_CBWR=COMPATIBLE", {"MKL_CBWR": "COMPATIBLE"})]
    if ours == "lean":
        variations = []
        found["variations_not_run"] = "MKL's variations: the lean torch has no MKL"
    elif found["cpu"]["vendor"] == "Intel":
        variations += [("MKL_ENABLE_INSTRUCTIONS=AVX2", {"MKL_ENABLE_INSTRUCTIONS": "AVX2"}),
                       ("MKL_ENABLE_INSTRUCTIONS=SSE4_2", {"MKL_ENABLE_INSTRUCTIONS": "SSE4_2"})]
    else:
        found["variations_not_run"] = ("MKL_ENABLE_INSTRUCTIONS: MKL documents it as not available on processors "
                                       f"other than Intel's; this one is {found['cpu']['vendor']}'s")
    found["variations"] = []
    for name, env in variations:
        entry: dict = {"name": name}
        for route in routes:
            run = round_once(layouts[route], work, f"{route}-{name.split('=')[1].lower()}", pages, 1, env,
                             models=False)
            base = next((r for r in runs[route] if "error" not in r), None)
            if "error" in run or base is None:
                entry[route] = {"error": run.get("error", "no base round")}
                continue
            same = all(same_regions(base["pages"][n]["regions"], run["pages"][n]["regions"])[0]
                       for n in base["pages"] if n in run["pages"])
            entry[route] = {"same_as_its_first": same, "mkl_loaded": (run.get("census") or {}).get("mkl"),
                            "all_pages_warm_s": round(sum(statistics.median(p["warm"]) for p in run["pages"].values()
                                                          if p["warm"]), 3)}
        found["variations"].append(entry)
        print(f"{name}: {json.dumps({k: v for k, v in entry.items() if k != 'name'})}", flush=True)
    args.out.write_text(json.dumps(found, indent=1), "utf-8")
    print(json.dumps({"speed": found["speed"], "results": found["results"], "models": found["models"]},
                     indent=1)[:8000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
