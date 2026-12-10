"""The table a run of the test suite on Linux or macOS ends with (.github/workflows/linux-core.yml and macos-core.yml,
their step "What passed, failed and was skipped"): pytest's junit report read - how many tests passed, failed, ended
in an error and were skipped, the skips counted by their reason, the failures listed and the first five of them in
full -, then a line for each of the job's steps the report does not cover, with its outcome; printed, and added to the
run's summary (GITHUB_STEP_SUMMARY) under a heading. Python's standard library alone: the step runs it with the
system's Python where the job's own could not be made. A check of the repository's own (left out of GitHub's ZIP with
the rest of .github); nothing a person installs uses it.

    python .github/ci/junit_summary.py REPORT

and in the environment: TITLE, the heading; STEP_1, STEP_2, ... a step's words each and OUTCOME_1, OUTCOME_2, ... its
outcome (the workflow's ``steps.<id>.outcome``; "not run" where it has none).
"""

from __future__ import annotations

import collections
import os
import sys
import xml.etree.ElementTree as ET


def table(report: str) -> list[str]:
    """The suite's table from the junit report at *report*, or the one line that says there is none."""
    try:
        root = ET.parse(report).getroot()
    except (OSError, ET.ParseError) as e:
        return [f"No report of the test suite ({type(e).__name__}): it did not run to its end; its log says where it "
                "stopped."]
    counts, skips, failed = collections.Counter(), collections.Counter(), []
    for case in root.iter("testcase"):
        name = f"{case.get('classname', '')}::{case.get('name', '')}"
        kind = "passed"
        for child in case:
            if child.tag in ("failure", "error"):
                kind = "failed" if child.tag == "failure" else "error"
                failed.append((kind, name, child.get("message") or "", child.text or ""))
                break
            if child.tag == "skipped":
                kind = "skipped"
                skips[" ".join((child.get("message") or "(no reason given)").split())] += 1
                break
        counts[kind] += 1
    lines = ["| passed | failed | errors | skipped | in all |", "|---:|---:|---:|---:|---:|",
             f"| {counts['passed']} | {counts['failed']} | {counts['error']} | {counts['skipped']} "
             f"| {sum(counts.values())} |", ""]
    lines += ["Skipped, by reason:", "", "| tests | reason |", "|---:|---|"]
    lines += [f"| {n} | {reason[:300].replace('|', '/')} |" for reason, n in skips.most_common()]
    lines.append("")
    if failed:
        lines.append(f"Failed ({len(failed)}):")
        lines += [f"* {kind}: `{name}`: {message[:200]}" for kind, name, message, _text in failed]
        lines.append("")
        for kind, name, _message, text in failed[:5]:
            lines += [f"First failures in full - {kind}: `{name}`", "", "```", text.strip()[-12000:], "```", ""]
    return lines


def steps(environ) -> list[str]:
    """A line for each step the workflow names (STEP_1, STEP_2, ... up to the first missing), with its outcome."""
    lines, n = [], 1
    while f"STEP_{n}" in environ:
        lines.append(f"{environ[f'STEP_{n}']}: {environ.get(f'OUTCOME_{n}') or 'not run'}")
        n += 1
    return lines


def main(argv: list[str] | None = None) -> int:
    report = (sys.argv[1:] if argv is None else argv)[0]
    text = "\n".join(table(report) + steps(os.environ))
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"### {os.environ.get('TITLE') or 'The test suite'}\n\n" + text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
