"""The trial MSIX package's job summary (.github/workflows/store-package.yml): its checks (results.jsonl), its facts
(facts.json: the build's - both forms, what was left out and what it saved, the licences to look at, what the kit
would flag, where torch came from and its native libraries -, the first-run window's download - its stop, its going
on, its end -, the package's torch (conda-forge's or the lean build) against torch from PyPI (with the lean build,
where the time goes: torch.profiler's operators side by side), Microsoft's C++ runtime
framework package and where the package's process takes the runtime from, with System32's copies and without, and
the steps'), and what the Windows App
Certification Kit's report on the store form says (appcert.xml), from the check folder, as Markdown.

    python summary.py CHECK_DIR [--out SUMMARY.md]

The kit's findings are listed, never counted against the job. Run by the runner's Python; reads only that folder.
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROUTE_NAMES = {"conda": "conda-forge", "pypi": "PyPI", "lean": "the lean build (tools/lean_torch.py)"}
ROUTE_SHORT = {"conda": "conda-forge", "pypi": "PyPI", "lean": "lean"}


def results(folder: Path) -> list[dict]:
    path = folder / "results.jsonl"
    if not path.is_file():
        return []
    out = []
    for line in path.read_text("utf-8-sig").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def facts(folder: Path) -> dict:
    try:
        data = json.loads((folder / "facts.json").read_text("utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].upper()


def _attr(el: ET.Element, *names: str) -> str:
    wanted = {n.upper() for n in names}
    for key, value in el.attrib.items():
        if _local(key) in wanted:
            return value
    return ""


def appcert(path: Path) -> dict:
    """The kit's report: its overall result and each test's name, result and messages ({"error": ...} when it cannot
    be read). The report's form is read loosely: TEST elements with a NAME and a RESULT (an attribute or a child)."""
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as e:
        return {"error": f"{type(e).__name__}: {e}"}
    tests = []
    for el in root.iter():
        if _local(el.tag) != "TEST":
            continue
        result = _attr(el, "RESULT")
        messages = []
        for child in el.iter():
            name = _local(child.tag)
            if name == "RESULT" and not result:
                result = (child.text or "").strip()
            elif name == "MESSAGE":
                text = _attr(child, "TEXT") or (child.text or "").strip()
                if text:
                    messages.append(text)
        tests.append({"name": _attr(el, "NAME", "TITLE") or "?", "result": result or "?", "messages": messages})
    return {"overall": _attr(root, "OVERALL_RESULT", "RESULT") or "?", "tests": tests}


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def setup_window(setup: dict) -> list[str]:
    """The first-run window's lines (setup-window.py's facts): the window, the stop, Try again, the end, the pictures,
    and where it got stuck."""
    out: list[str] = []
    window = setup.get("window") or {}
    if window:
        size, area = window.get("size") or [0, 0], window.get("work_area") or [0, 0, 0, 0]
        needs = window.get("needs") or {}
        out.append(f"- '{window.get('title')}': {size[0]} x {size[1]} on a work area of {area[2] - area[0]} x "
                   f"{area[3] - area[1]}, {len(window.get('texts') or [])} texts; to download "
                   f"{(needs.get('total_bytes') or 0) / 1e9:.2f} GB ({', '.join(needs.get('ocr') or [])}, "
                   f"{needs.get('fonts')} fonts, {needs.get('model')})")
    stopped = setup.get("stopped") or {}
    if stopped:
        out.append(f"- Cancel at {(stopped.get('bytes_at_cancel') or 0) / 1e6:.1f} MB: stopped in "
                   f"{stopped.get('seconds_to_stop')} s, {len(stopped.get('parts') or {})} files of "
                   f"{(stopped.get('part_bytes') or 0) / 1e6:.1f} MB kept; the window said: {stopped.get('reason')}")
    resumed = setup.get("resumed") or {}
    if resumed:
        out.append(f"- Try again: done in {resumed.get('seconds')} s; parts watched {len(resumed.get('watched') or {})}, "
                   f"begun anew {len(resumed.get('began_anew') or {})}; whole files written again "
                   f"{len(resumed.get('written_again') or {})} of {len(resumed.get('kept_whole') or [])}")
    done = setup.get("done") or {}
    if done:
        out.append(f"- at the end: {done.get('files')} files, {done.get('mb')} MB in the models folder")
    pictures = [name for name in (setup.get("pictures") or {}).values() if name]
    if pictures:
        out.append(f"- pictures: {', '.join(pictures)}")
    failure = setup.get("failure") or {}
    if failure:
        said = failure.get("the_window_said") or {}
        out.append(f"- stuck: {_cell(failure.get('at'))}; the window said: "
                   f"{_cell('; '.join(f'{k}: {v}' for k, v in said.items() if v not in ('', None, [], {})))[:600]}")
    return out


def torch_source(torch: dict, other: dict | None = None) -> list[str]:
    """Where the package's torch came from (build.json's torch), its native libraries, and the PyPI layout's sizes
    beside it (*other*: the second build's facts)."""
    route = torch.get("route") or "pypi"
    out = [f"- torch {torch.get('version')} from {ROUTE_NAMES.get(route, route)}"
           + (f" (zstd read by {torch.get('zstd')})" if torch.get("zstd") else "")]
    lean = torch.get("lean") or {}
    if lean:
        came = lean.get("delivered") or {}
        how = (f"by tools/lean-torch-lock.json: release {came.get('release')}, built by run {came.get('run')}"
               if came.get("by") == "lock" else "from this branch's cache (lean-torch.yml's)")
        out.append(f"  - the wheel {lean.get('wheel')} ({(lean.get('wheel_bytes') or 0) / 1e6:,.1f} MB), recipe "
                   f"{lean.get('recipe')} (revision {lean.get('revision')}); OpenBLAS {lean.get('openblas')}, "
                   f"{lean.get('openmp')}; MSVC toolset {lean.get('msvc_toolset')}; {how}")
    marks = torch.get("mkl_marks")
    if marks is not None:
        out.append("- oneMKL's own strings in torch's files: "
                   + (_cell("; ".join(f"{k}: {', '.join(v)}" for k, v in marks.items()))[:600] or "none"))
    for package in torch.get("packages") or []:
        out.append(f"  - {package.get('name')} {package.get('version')} ({package.get('build')}): "
                   f"{package.get('licence')}; downloaded {(package.get('download_bytes') or 0) / 1e6:,.1f} MB")
    mkl = torch.get("mkl") or {}
    if mkl:
        out.append(f"- MKL whole: {len(mkl.get('kept') or {})} of its {mkl.get('dlls_in_mkl')} DLLs, "
                   f"{(mkl.get('kept_bytes') or 0) / 1e6:,.1f} MB"
                   + (f"; MISSING: {', '.join(mkl['missing'])}" if mkl.get("missing") else ""))
    others = [f"{rel} ({e.get('why')})" for rel, e in (torch.get("left_out") or {}).items()]
    if others:
        out.append(f"- other DLLs left out: {_cell('; '.join(others))[:900]}")
    native = torch.get("native") or {}
    if native:
        files = native.get("openmp_files") or {}
        shown = []
        for rel, e in files.items():
            forwards = f", forwards to {', '.join(e['forwards_to'])}" if e.get("forwards_to") else ""
            shown.append(f"{rel} ({e.get('whose')}{forwards})")
        out.append("- OpenMP files: " + (", ".join(shown) or "none"))
        held = native.get("openmp_runtimes_held") or []
        out.append(f"- OpenMP runtimes the run held: {len(held)} ({', '.join(str(h.get('path')) for h in held)}); "
                   f"MKL's libraries it loaded: {', '.join(native.get('mkl_loaded') or []) or 'none'}")
        vc = native.get("vc_runtime") or {}
        outside = [f"{dll} (this Windows: {e.get('windows')})" for dll, e in vc.items() if not e.get("in_package")]
        if outside:
            out.append(f"- the Visual C++ runtime's DLLs imported and not in the package: {', '.join(outside)}")
        for entry in native.get("unmet_by_design") or []:
            out.append(f"- met by nothing, by design: {entry.get('file')} imports {entry.get('imports')} "
                       f"({_cell(entry.get('why'))[:200]})")
        tools = native.get("vc_toolsets") or {}
        if tools:
            out.append(f"- the newest build tools that linked a file importing the C++ runtime: {tools.get('newest')} "
                       f"({', '.join(tools.get('by') or [])})")
        ours = native.get("python_vcruntime140") or {}
        if ours:
            out.append(f"- python.org's vcruntime140.dll: {ours.get('version')} (conda-forge asks "
                       f"{ours.get('conda_forge_asks')}: {'met' if ours.get('meets') else 'NOT met'})")
        for line in native.get("problems") or []:
            out.append(f"- {'with PyPI torch' if route == 'pypi' else 'problem'}: {_cell(line)[:400]}")
    if other:
        sizes = other.get("sizes") or {}
        out.append(f"- the PyPI layout beside it: {', '.join(f'{k} {v / 1e6:,.1f} MB' for k, v in sizes.items())}")
        forms = {f: a.get("bytes") for f, a in (other.get("forms") or {}).items() if isinstance(a, dict)}
        if any(forms.values()):
            out.append("- the PyPI layout packed: " + ", ".join(f"the {f} form {b / 1e6:,.1f} MB"
                                                               for f, b in forms.items() if b))
        marks = (other.get("torch") or {}).get("mkl_marks")
        if marks:
            out.append(f"- oneMKL's own strings in PyPI torch's files (the check's control): "
                       f"{_cell('; '.join(f'{k}: {len(v)}' for k, v in marks.items()))[:300]}")
    return out


def cpp_runtime(vclibs: dict, in_package: dict, alone: dict, translated: dict | None = None) -> list[str]:
    """Microsoft's C++ runtime framework package on the runner and what it holds (*vclibs*) - with the files linked by
    build tools newer than its copy of a DLL they import - and the runtime DLLs the package's process held, where from
    (*in_package*: System32's copies there; *alone*: moved away), and the page translated then (*translated*)."""
    out = []
    if vclibs:
        out.append(f"- the manifests: {vclibs.get('name')} >= {vclibs.get('min_version')}")
        installed = ", ".join(f"{e.get('version')} ({e.get('signature')})"
                              for e in vclibs.get("installed_before") or [])
        out.append(f"- on this runner before: {installed or 'none'}")
        if vclibs.get("sdk_manifest"):
            out.append(f"- Visual Studio's SDK manifest: {vclibs['sdk_manifest']}")
        copy = vclibs.get("visual_studio_copy") or {}
        if copy:
            out.append(f"- Visual Studio's copy: {copy.get('identity')}; signature {copy.get('signature')} "
                       f"({copy.get('signer')}); SHA-256 {copy.get('sha256')}")
        use = vclibs.get("in_use") or {}
        if use:
            dlls = ", ".join(f"{k} {v}" for k, v in (use.get("dlls") or {}).items())
            out.append(f"- in use: {use.get('version')} ({use.get('signature')}): {dlls}")
        if vclibs.get("missing"):
            out.append(f"- imported by the package and NOT in it: {', '.join(vclibs['missing'])}")
        for dll, seen in (vclibs.get("newer_than_framework") or {}).items():
            newer = seen.get("linked_newer") or []
            own = ", ".join(seen.get("package_copies") or []) or "none"
            out.append(f"- {dll} (the framework's {seen.get('framework') or 'none'}; the package's own: {own}): "
                       + (f"{len(newer)} files linked by newer build tools: {_cell(', '.join(newer[:8]))}"
                          + (" ..." if len(newer) > 8 else "") if newer else "no file linked by newer build tools"))
    for title, seen in (("with System32's copies there", in_package), ("with System32's copies moved away", alone)):
        if not seen:
            continue
        held = "; ".join(f"{e.get('name')} {e.get('version')} ({e.get('from')})" for e in seen.get("held") or [])
        out.append(f"- the package's process, {title}: {held or 'none held'}")
        if "same_as_with_system32" in seen:
            out.append(f"  - the same regions and texts as with them: {seen.get('same_as_with_system32')}; moved: "
                       f"{', '.join(seen.get('moved') or [])}")
    if translated:
        out.append(f"  - a page translated with them moved away: {translated.get('read')} read, "
                   f"{translated.get('translated')} translated of {translated.get('bubbles')} bubbles in "
                   f"{translated.get('seconds')} s (exit code {translated.get('exit_code')})")
    return out


def comparison(found: dict) -> list[str]:
    """compare-torch.py's findings: results, translation counts, speed, MKL's variations."""
    out = []
    cpu = found.get("cpu") or {}
    out.append(f"Processor: {cpu.get('name') or cpu.get('processor')} ({cpu.get('vendor')}, {cpu.get('cores')} "
               f"logical); {found.get('rounds')} rounds a layout, interleaved, each page read once cold and "
               f"{found.get('repeats')} times warm.")
    out.append("")
    results = found.get("results") or {}
    equal = results.get("equal")
    said = "the same" if equal else "NOT the same" if equal is False else "not compared"
    out.append(f"- the readers' results on the synthetic pages: {said}; each layout the same in every round: "
               f"{results.get('stable')}")
    for name, page in (results.get("pages") or {}).items():
        if not page.get("same"):
            out.append(f"  - {name}: {_cell('; '.join(page.get('differences') or []))[:900]}")
        elif page.get("confidence_max_difference"):
            out.append(f"  - {name}: the same; the readers' confidence differs by "
                       f"{page['confidence_max_difference']} at most")
    routes = list(found.get("routes") or ("conda", "pypi"))
    ours, name = routes[0], ROUTE_SHORT.get(routes[0], routes[0])
    t = found.get("translate") or {}
    if t:
        mine, pypi = t.get(ours) or {}, t.get("pypi") or {}
        out.append(f"- the page translated: the same counts: {t.get('same_counts')} ({name} {mine.get('read')} "
                   f"read, {mine.get('translated')} translated; PyPI {pypi.get('read')} read, "
                   f"{pypi.get('translated')} translated)")
    models = found.get("models") or {}
    for key, label in (("lama", "LaMa's fill"), ("layout", "the layout model's queries"),
                       ("readers", "the three readers")):
        if key in models:
            m = models[key]
            verdict = "agree" if m.get("ok") else "do NOT agree or did not run"
            out.append(f"- {label}, the two layouts: {verdict} ({_cell(str(m.get('said', '')))[:600]})")
    speed = found.get("speed") or {}
    rows = [("the process", "process_s"), ("its start to the script", "start_to_script_s"),
            ("import torch", "import_torch_s"), ("the pipeline built", "setup_s"),
            ("all pages, warm", "all_pages_warm_s"), ("LaMa's load", "lama_load_s"),
            ("LaMa, the window, cold", "lama_window_cold_s"), ("LaMa, the window, warm", "lama_window_warm_s"),
            ("LaMa, tiled 2 x 2, cold", "lama_tiled_cold_s"), ("LaMa, tiled 2 x 2, warm", "lama_tiled_warm_s"),
            ("the layout model's load", "layout_load_s"), ("the layout model, cold", "layout_cold_s"),
            ("the layout model, warm", "layout_warm_s"), ("the readers' load", "readers_load_s"),
            ("charspot, every crop", "readers_charspot_s"), ("nar, every crop", "readers_nar_s"),
            ("CPT, every crop", "readers_cpt_s")]
    if speed.get(ours) and speed.get("pypi"):
        out += ["", f"| seconds (median, least - most) | {name} | PyPI |", "|---|---|---|"]
        for label, key in rows:
            cells = []
            for route in (ours, "pypi"):
                st = speed[route].get(key) or {}
                cells.append(f"{st.get('median')} ({st.get('least')} - {st.get('most')})" if st.get("n") else "-")
            if key.startswith(("lama_", "layout_", "readers_")) and cells == ["-", "-"]:
                continue
            out.append(f"| {label} | {cells[0]} | {cells[1]} |")
        for page in speed[ours].get("warm_s") or {}:
            cells = []
            for route in (ours, "pypi"):
                cold = (speed[route].get("cold_s") or {}).get(page) or {}
                warm = (speed[route].get("warm_s") or {}).get(page) or {}
                cells.append(f"cold {cold.get('median')}, warm {warm.get('median')} "
                             f"({warm.get('least')} - {warm.get('most')})")
            out.append(f"| {page} | {cells[0]} | {cells[1]} |")
        for label, key in (("MiB after import torch", "memory_after_import"),
                           ("MiB after the pages", "memory_after_pages"),
                           ("MiB at the end (the models too)", "memory_at_end")):
            cells = []
            for route in (ours, "pypi"):
                m = speed[route].get(key) or {}
                ws, peak, now, commit = (m.get(k) or {} for k in ("working_set_mb", "peak_working_set_mb",
                                                                  "commit_mb", "peak_commit_mb"))
                cells.append(f"working set {ws.get('median')}, peak {peak.get('median')}, commit {now.get('median')}, "
                             f"peak commit {commit.get('median')}" if ws.get("n") else "-")
            if cells != ["-", "-"]:
                out.append(f"| {label} | {cells[0]} | {cells[1]} |")
        out.append("")
        out.append(f"- {name}'s over PyPI's, all pages warm: {speed.get(f'{ours}_over_pypi_warm')}")
        for route in (ours, "pypi"):
            if speed[route].get("failed"):
                out.append(f"- {route} rounds that failed: {_cell('; '.join(speed[route]['failed']))[:600]}")
            for model, errors in (speed[route].get("models_errors") or {}).items():
                out.append(f"- {route}: {model} not measured: {_cell('; '.join(errors))[:300]}")
        blas = speed[ours].get("openblas") or {}
        if blas.get("threads"):
            out.append(f"- OpenBLAS in the {name} torch keeps work buffers for {blas['threads']} threads "
                       f"({_cell(blas.get('config', ''))})")
    if found.get("profile"):
        out += [""] + profile(found["profile"])
    for v in found.get("variations") or []:
        parts = []
        for route in routes:
            e = v.get(route) or {}
            loaded = ", ".join(e.get("mkl_loaded") or []) or "none"
            parts.append(f"{route}: " + (e["error"] if "error" in e else
                                         f"same as its first {e.get('same_as_its_first')}, all pages warm "
                                         f"{e.get('all_pages_warm_s')} s, MKL loaded {loaded}"))
        out.append(f"- {v.get('name')}: {_cell('; '.join(parts))[:700]}")
    if found.get("variations_not_run"):
        out.append(f"- not run: {found['variations_not_run']}")
    return out


PARALLEL_SAID = ("at::get_num_threads", "omp_get_max_threads", "mkl_get_max_threads", "hardware_concurrency",
                 "parallel backend")


def profile(prof: dict) -> list[str]:
    """compare-torch.py's `profile`: each layout's threads and FFT pairs, a table of the products of one row, then per
    profiled run a table of the operators with the most self time in either layout and the operator-and-shapes groups
    apart most."""
    routes = list(prof.get("routes") or ["lean", "pypi"])
    names = [ROUTE_SHORT.get(r, r) for r in routes]
    facts = prof.get("facts") or {}
    out = ["Where the time goes: one warm run of each under torch.profiler (the processor, input shapes recorded), "
           "every operator's self time; findings.", ""]
    for route, name in zip(routes, names):
        f = facts.get(route) or {}
        if f.get("error"):
            out.append(f"- {name}: not profiled ({_cell(f['error'])[:400]})")
            continue
        said = [line for line in f.get("parallel_info") or [] if any(k in line for k in PARALLEL_SAID)]
        out.append(f"- {name}: torch {f.get('torch')}, {f.get('threads')} threads of {f.get('logical')} logical "
                   f"processors, CPU capability {f.get('capability')}, MKL {f.get('mkl')}; "
                   f"{_cell('; '.join(said))[:500]}")
        for shape, times in (f.get("fft_pairs_s") or {}).items():
            out.append(f"  - LaMa's 36 FFT pairs on {shape}: "
                       + ", ".join(f"{s} s with {n} thread{'s' if n != '1' else ''}" for n, s in times.items()))
    rows = [(facts.get(route) or {}).get("linear_rows_us") or {} for route in routes]
    shapes = list(dict.fromkeys([*rows[0], *rows[1]]))
    if shapes:
        out += ["", "Products of one row, as the CPT reader's linear layers decode (torch.nn.functional.linear, "
                    "[1, k] x [k, n] with a bias; microseconds a call, the best of five rounds of 100, torch's own "
                    "threads):", "",
                f"| product | {names[0]} us | {names[1]} us | {names[0]} / {names[1]} |", "|---|---|---|---|"]
        for shape in shapes:
            a, b = rows[0].get(shape), rows[1].get(shape)
            out.append(f"| {shape} | {a} | {b} | {f'{a / b:.2f}' if a and b else ''} |")
    labels = {"lama_window": "LaMa, the window, warm", "cpt": "CPT, every crop, warm"}
    for key, table in (prof.get("runs") or {}).items():
        label = labels.get(key, key)
        if "error" in table:
            why = "; ".join(f"{k}: {v}" for k, v in table["error"].items())
            out += ["", f"{label}: not profiled ({_cell(why)[:600]})"]
            continue
        seconds, profiled = table.get("seconds") or [None, None], table.get("profiled_seconds") or [None, None]
        out += ["", f"{label}: {names[0]} {seconds[0]} s ({profiled[0]} s profiled), {names[1]} {seconds[1]} s "
                    f"({profiled[1]} s profiled)", "",
                f"| operator | {names[0]} self ms (calls) | {names[1]} self ms (calls) | {names[0]} - {names[1]} ms |",
                "|---|---|---|---|"]
        for r in table.get("rows") or []:
            out.append(f"| {_cell(r['name'])} | {r['ours_ms']} ({r['ours_calls']}) | {r['pypi_ms']} "
                       f"({r['pypi_calls']}) | {r['difference_ms']:+} |")
        every = table.get("every_operator_ms") or [None, None, 0]
        out.append(f"| every operator | {every[0]} | {every[1]} | {every[2]:+} |")
        apart = table.get("shapes_apart") or []
        if apart:
            out += ["", f"| operator and input shapes, apart most | {names[0]} self ms (calls) | {names[1]} self ms "
                        f"(calls) | {names[0]} - {names[1]} ms |", "|---|---|---|---|"]
            out += [f"| {_cell(r['name'])[:200]} | {r['ours_ms']} ({r['ours_calls']}) | {r['pypi_ms']} "
                    f"({r['pypi_calls']}) | {r['difference_ms']:+} |" for r in apart]
    return out


def markdown(folder: Path) -> str:
    checks, known = results(folder), facts(folder)
    failed = [c for c in checks if c.get("ok") is False]
    out = ["## Trial MSIX package", "",
           f"{len(checks)} checks: {len(failed)} failed, "
           f"{sum(1 for c in checks if c.get('ok') is None)} not shown or findings only.", ""]
    if checks:
        out += ["| step | check | | detail |", "|---|---|---|---|"]
        for c in checks:
            mark = {True: "ok", False: "**FAILED**", None: "not shown"}.get(c.get("ok"), "?")
            out.append(f"| {_cell(c.get('step', ''))} | {_cell(c.get('what', ''))} | {mark} | "
                       f"{_cell(c.get('detail', ''))} |")
        out.append("")
    build = known.get("build") or {}
    if build:
        identity = build.get("identity") or {}
        out += ["### The package", ""]
        if identity:
            out.append(f"- identity: {identity.get('name')}, {identity.get('publisher')}"
                       f"{' (the trial placeholders)' if identity.get('placeholder') else ''}")
        for name, n in (build.get("sizes") or {}).items():
            out.append(f"- {name}: {n / 1e6:,.1f} MB")
        for form, about in (build.get("forms") or {}).items():
            if isinstance(about, dict):
                size = f"{about['bytes'] / 1e6:,.1f} MB, " if about.get("bytes") else ""
                out.append(f"- the {form} form, {about.get('file')}: {size}applications "
                           f"{', '.join(about.get('applications') or [])}")
        longest = build.get("longest_path") or {}
        if longest:
            out.append(f"- longest path: {longest.get('length')} characters in the package, about "
                       f"{longest.get('installed')} installed")
        pri = build.get("resources_pri") or {}
        if pri:
            out.append(f"- resources.pri: {pri.get('said')}")
        out.append("")
        left = build.get("left_out") or {}
        if left:
            out += [f"Left out as nothing runs it ({build.get('left_out_bytes', 0) / 1e6:,.1f} MB in all; the program's "
                    "imports and exercise ran the same after):", ""]
            out += [f"- {why}: {n.get('files')} files, {n.get('bytes', 0) / 1e6:,.1f} MB" for why, n in left.items()]
            out.append("")
        found = {kind: items for kind, items in (build.get("findings") or {}).items() if items}
        if found:
            out += ["What the kit would flag that the build leaves:", ""]
            out += [f"- {kind}: {', '.join(map(str, items[:20]))}" for kind, items in found.items()]
            out.append("")
        licences = build.get("licences") or {}
        if licences:
            out += [f"Licences (app\\docs\\PACKAGE_LICENSES.txt): {licences.get('components')} components, "
                    f"{licences.get('texts')} texts; to look at:", ""]
            out += [f"- {_cell(line)}" for line in licences.get("to_look_at") or []] or ["- nothing"]
            out.append("")
        torch = build.get("torch") or {}
        if torch:
            out += ["### torch and its native libraries", ""] + torch_source(torch, known.get("build_pypi")) + [""]
    found = known.get("compare_torch") or {}
    if found:
        ours = (found.get("routes") or ["conda"])[0]
        out += [f"### torch from {ROUTE_SHORT.get(ours, ours)} against torch from PyPI (findings)", ""] \
            + comparison(found) + [""]
    if known.get("vclibs") or known.get("runtime_in_package") or known.get("framework_only"):
        out += ["### Microsoft's C++ runtime", ""] + cpp_runtime(known.get("vclibs") or {},
                                                                  known.get("runtime_in_package") or {},
                                                                  known.get("framework_only") or {},
                                                                  known.get("translate_framework_only") or {}) + [""]
    setup = known.get("setup_window") or {}
    if setup:
        out += ["### The first-run window", ""] + setup_window(setup) + [""]
    report = folder / "appcert.xml"
    out += ["### Windows App Certification Kit", ""]
    if not report.is_file():
        out += [str(known.get("appcert", {}).get("said") or "No report (see the step's log)."), ""]
    else:
        kit = appcert(report)
        if "error" in kit:
            out += [f"The report could not be read: {kit['error']}", ""]
        else:
            out += [f"Overall: **{kit['overall']}** ({len(kit['tests'])} tests; findings only, they fail nothing)", ""]
            for t in kit["tests"]:
                if t["result"].upper() not in ("PASS", "PASSED"):
                    out.append(f"- {t['name']}: {t['result']}")
                    for m in t["messages"][:10]:
                        out.append(f"  - {_cell(m)[:400]}")
            out.append("")
    for name in sorted(known):
        if name in ("build",):
            continue
        out += [f"<details><summary>{name}</summary>", "", "```json", json.dumps(known[name], indent=1)[:6000],
                "```", "</details>", ""]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="the trial MSIX package's job summary")
    ap.add_argument("folder", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    text = markdown(args.folder)
    if args.out:
        args.out.write_text(text, "utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
