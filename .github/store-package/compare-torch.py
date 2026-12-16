"""The trial MSIX package's comparison of its torch - conda-forge's packages, or the lean build
(tools/lean_torch.py) - with torch from PyPI's wheel (.github/workflows/store-package.yml; findings only, it fails
nothing): two layouts tools/build_msix.py built in one job - --torch conda or --torch lean (the package's) and
--torch pypi - each run by its own python\\python.exe, not installed (the same files, started from their folder), on
one runner, interleaved.

    python compare-torch.py (--conda LAYOUT | --lean LAYOUT) --pypi LAYOUT --models DIR --work DIR --out COMPARE.json
        [--rounds N] [--repeats N]

- results: the readers' regions (kind, box, the text read, its status) on the repository's synthetic pages
  (tests/fixtures: drawn by tools/make_sample_page.py, invented lines, so their texts may be shown), the same or not
  between the two, and whether each gives the same in every round; `taslation translate` on sample_page.png run by
  each with the translation model in DIR, counted as the install check counts it (translate-page.py's `translate`);
- speed: N rounds of one process per layout, the order alternating: its start, `import torch`, the pipeline built (the
  readers' models loaded), each page read once cold and REPEATS times warm; medians, least, most; the process's memory
  (its working set after `import torch`, its peak working set and peak commit after the pages);
- LaMa's fill apart (when its model is in DIR): `taslation.mpscheck.lama_input`'s window and the same tiled two by two,
  each filled once cold and REPEATS times warm by `render.lama.LamaInpainter` on the processor, and how far the two
  layouts' filled pictures lie apart (levels of 255: the most, the mean, the share of values more than
  `taslation.mpscheck.LAMA_LEVELS` apart);
- then, with conda-forge's torch, once per layout, the variations MKL documents for seeing another of its code paths:
  MKL_CBWR=COMPATIBLE on any processor; on an Intel processor alone MKL_ENABLE_INSTRUCTIONS=AVX2 and =SSE4_2 (MKL says
  these are not available on other processors); each with the MKL libraries the process loaded and its results
  against its own first. No undocumented variable is used. (The lean torch has no MKL: not run.)

Run by the runner's Python. Each round runs this file again, by the layout's python with -I (`inner`): it imports
nothing of this checkout but tools/msix_native.py, by its path, for its census of the process's libraries.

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
BOX_SLACK = 2  # pixels a box may move and be the same
CONFIDENCE_SLACK = 0.02
INNER_TIMEOUT_S = 15 * 60


# ------------------------------------------------------------------------------------------------- inside a layout
def inner(args: argparse.Namespace) -> int:
    begun = time.time()
    out: dict = {"started_to_script": begun - float(os.environ.get("COMPARE_STARTED") or begun),
                 "env": {k: v for k, v in os.environ.items() if k.startswith("MKL_")}}
    t = time.perf_counter()
    import torch

    out["import_torch"] = time.perf_counter() - t
    out["memory_after_import"] = memory()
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
    out["lama"] = lama_times(args)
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
            "peak_commit_mb": round(counters.peak_commit / mb, 1)}


def lama_times(args: argparse.Namespace) -> dict:
    """LaMa's fill of `taslation.mpscheck.lama_input`'s window and of the same tiled two by two, on the processor:
    the model's load, each shape's cold and warm times; each shape's filled picture written to LAMA_OUT-<shape>.bin
    (its bytes, h x w x 3) for the comparison outside."""
    try:
        import numpy as np

        from taslation.mpscheck import LAMA, files_of, lama_input
        from taslation.render.lama import LamaInpainter

        path = files_of(LAMA, Path(os.environ["TASLATION_MODELS_DIR"]))[0]
        if not path.is_file():
            return {"error": f"no model: {path.name} is not in the models folder"}
        t = time.perf_counter()
        inpainter = LamaInpainter(path, "cpu")
        out: dict = {"load": time.perf_counter() - t}
        image, hole = lama_input()
        shapes = {"window": (image, hole), "tiled": (np.tile(image, (2, 2, 1)), np.tile(hole, (2, 2)))}
        for name in LAMA_SHAPES:
            picture, mask = shapes[name]
            times, filled = [], None
            for _ in range(1 + args.repeats):
                t = time.perf_counter()
                filled = inpainter.run(picture, mask)
                times.append(time.perf_counter() - t)
            out[name] = {"cold": times[0], "warm": times[1:], "shape": list(filled.shape)}
            if args.lama_out:
                Path(f"{args.lama_out}-{name}.bin").write_bytes(np.ascontiguousarray(filled).tobytes())
        return out
    except Exception as e:  # (a finding: the comparison goes on without it)
        return {"error": f"{type(e).__name__}: {e}"[:300]}


def lama_difference(a: bytes, b: bytes, levels: int = 2) -> dict:
    """How far two filled pictures (their bytes) lie apart: the most, the mean (levels of 255), the share of values
    more than *levels* apart."""
    if len(a) != len(b) or not a:
        return {"error": f"{len(a)} bytes against {len(b)}"}
    diffs = [abs(x - y) for x, y in zip(a, b)]
    return {"max": max(diffs), "mean": round(sum(diffs) / len(diffs), 4),
            "over_levels": round(sum(1 for d in diffs if d > levels) / len(diffs), 6), "levels": levels}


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


def round_once(layout: Path, work: Path, label: str, pages: list[str], repeats: int, extra_env: dict) -> dict:
    out_file = work / f"round-{label}.json"
    out_file.unlink(missing_ok=True)
    env = {**os.environ, **extra_env, "COMPARE_STARTED": repr(time.time()), "PYTHONIOENCODING": "utf-8"}
    py = layout / "python" / "python.exe"
    command = [str(py), "-I", str(Path(__file__).resolve()), "--inner", "--native", str(NATIVE),
               "--repeats", str(repeats), "--out", str(out_file), "--lama-out", str(work / f"lama-{label}"),
               "--pages", *pages]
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
    lama = [r["lama"] for r in good if isinstance(r.get("lama"), dict) and "error" not in r["lama"]]
    out["lama_load_s"] = stats([m["load"] for m in lama])
    for name in LAMA_SHAPES:
        out[f"lama_{name}_cold_s"] = stats([m[name]["cold"] for m in lama if name in m])
        out[f"lama_{name}_warm_s"] = stats([w for m in lama if name in m for w in m[name]["warm"]])
    errors = {r["lama"]["error"] for r in good if isinstance(r.get("lama"), dict) and "error" in r["lama"]}
    if errors:
        out["lama_errors"] = sorted(errors)
    for key in ("memory_after_import", "memory_after_pages", "memory_at_end"):
        out[key] = {k: stats([(r.get(key) or {}).get(k) for r in good if (r.get(key) or {}).get(k) is not None])
                    for k in ("working_set_mb", "peak_working_set_mb", "peak_commit_mb")}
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
    ap.add_argument("--lama-out", default="", help=argparse.SUPPRESS)
    ap.add_argument("--conda", type=Path, help="the layout with conda-forge's torch")
    ap.add_argument("--lean", type=Path, help="the layout with the lean torch (in place of --conda)")
    ap.add_argument("--pypi", type=Path)
    ap.add_argument("--models", type=Path)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--repeats", type=int, default=2)
    args = ap.parse_args()
    if args.inner:
        return inner(args)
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
    for i in range(args.rounds):
        for route in (routes if i % 2 == 0 else routes[::-1]):
            run = round_once(layouts[route], work, f"{route}-{i}", pages, args.repeats, {})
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
    lama = {}
    for name in LAMA_SHAPES:  # (each layout's first round's pictures)
        files = [work / f"lama-{route}-0-{name}.bin" for route in routes]
        if all(f.is_file() for f in files):
            lama[name] = lama_difference(files[0].read_bytes(), files[1].read_bytes())
    found["lama_difference"] = lama or {"error": "no filled pictures of both (LaMa's model, or a round, missing)"}
    found["results"] = results(runs, routes)
    print(f"results equal: {found['results'].get('equal')}; stable: {found['results'].get('stable')}", flush=True)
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
            run = round_once(layouts[route], work, f"{route}-{name.split('=')[1].lower()}", pages, 1, env)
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
    print(json.dumps({"speed": found["speed"], "results": found["results"], "lama": found["lama_difference"]},
                     indent=1)[:8000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
