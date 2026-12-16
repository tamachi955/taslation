"""The trial MSIX package's job summary (.github/workflows/store-package.yml): its checks (results.jsonl), its facts
(facts.json: the build's - both forms, what was left out and what it saved, the licences to look at, what the kit
would flag, where torch came from and its native libraries -, the first-run window's download - its stop, its going
on, its end -, torch from conda-forge against torch from PyPI, Microsoft's C++ runtime framework package and where
the package's process takes the runtime from, with System32's copies and without, and the steps'), and what the
Windows App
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
    out = [f"- torch {torch.get('version')} from {'conda-forge' if torch.get('route') == 'conda' else 'PyPI'}"
           + (f" (zstd read by {torch.get('zstd')})" if torch.get("zstd") else "")]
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
            out.append(f"- {'problem' if torch.get('route') == 'conda' else 'with PyPI torch'}: {_cell(line)[:400]}")
    if other:
        sizes = other.get("sizes") or {}
        out.append(f"- the PyPI layout beside it: {', '.join(f'{k} {v / 1e6:,.1f} MB' for k, v in sizes.items())}")
    return out


def cpp_runtime(vclibs: dict, in_package: dict, alone: dict) -> list[str]:
    """Microsoft's C++ runtime framework package on the runner and what it holds (*vclibs*), and the runtime DLLs the
    package's process held, where from (*in_package*: System32's copies there; *alone*: moved away)."""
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
    for title, seen in (("with System32's copies there", in_package), ("with System32's copies moved away", alone)):
        if not seen:
            continue
        held = "; ".join(f"{e.get('name')} {e.get('version')} ({e.get('from')})" for e in seen.get("held") or [])
        out.append(f"- the package's process, {title}: {held or 'none held'}")
        if "same_as_with_system32" in seen:
            out.append(f"  - the same regions and texts as with them: {seen.get('same_as_with_system32')}; moved: "
                       f"{', '.join(seen.get('moved') or [])}")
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
    t = found.get("translate") or {}
    if t:
        conda, pypi = t.get("conda") or {}, t.get("pypi") or {}
        out.append(f"- the page translated: the same counts: {t.get('same_counts')} (conda-forge {conda.get('read')} "
                   f"read, {conda.get('translated')} translated; PyPI {pypi.get('read')} read, "
                   f"{pypi.get('translated')} translated)")
    speed = found.get("speed") or {}
    rows = [("the process", "process_s"), ("its start to the script", "start_to_script_s"),
            ("import torch", "import_torch_s"), ("the pipeline built", "setup_s"),
            ("all pages, warm", "all_pages_warm_s")]
    if speed.get("conda") and speed.get("pypi"):
        out += ["", "| seconds (median, least - most) | conda-forge | PyPI |", "|---|---|---|"]
        for label, key in rows:
            cells = []
            for route in ("conda", "pypi"):
                st = speed[route].get(key) or {}
                cells.append(f"{st.get('median')} ({st.get('least')} - {st.get('most')})" if st.get("n") else "-")
            out.append(f"| {label} | {cells[0]} | {cells[1]} |")
        for name in speed["conda"].get("warm_s") or {}:
            cells = []
            for route in ("conda", "pypi"):
                cold = (speed[route].get("cold_s") or {}).get(name) or {}
                warm = (speed[route].get("warm_s") or {}).get(name) or {}
                cells.append(f"cold {cold.get('median')}, warm {warm.get('median')} "
                             f"({warm.get('least')} - {warm.get('most')})")
            out.append(f"| {name} | {cells[0]} | {cells[1]} |")
        out.append("")
        out.append(f"- conda-forge's over PyPI's, all pages warm: {speed.get('conda_over_pypi_warm')}")
        for route in ("conda", "pypi"):
            if speed[route].get("failed"):
                out.append(f"- {route} rounds that failed: {_cell('; '.join(speed[route]['failed']))[:600]}")
    for v in found.get("variations") or []:
        parts = []
        for route in ("conda", "pypi"):
            e = v.get(route) or {}
            loaded = ", ".join(e.get("mkl_loaded") or []) or "none"
            parts.append(f"{route}: " + (e["error"] if "error" in e else
                                         f"same as its first {e.get('same_as_its_first')}, all pages warm "
                                         f"{e.get('all_pages_warm_s')} s, MKL loaded {loaded}"))
        out.append(f"- {v.get('name')}: {_cell('; '.join(parts))[:700]}")
    if found.get("variations_not_run"):
        out.append(f"- not run: {found['variations_not_run']}")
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
        out += ["### torch from conda-forge against torch from PyPI (findings)", ""] + comparison(found) + [""]
    if known.get("vclibs") or known.get("runtime_in_package") or known.get("framework_only"):
        out += ["### Microsoft's C++ runtime", ""] + cpp_runtime(known.get("vclibs") or {},
                                                                  known.get("runtime_in_package") or {},
                                                                  known.get("framework_only") or {}) + [""]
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
