"""The trial MSIX package's job summary (.github/workflows/store-package.yml): its checks (results.jsonl), its facts
(facts.json: the build's - both forms, what was left out and what it saved, the licences to look at, what the kit
would flag -, the first-run window's download - its stop, its going on, its end - and the steps'), and what the Windows
App Certification Kit's report on the store form says (appcert.xml), from the check folder, as Markdown.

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
