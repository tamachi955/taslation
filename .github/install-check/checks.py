"""Helpers of the install check's Linux and macOS jobs (.github/workflows/install-check.yml, the job "install-sh"),
run by each of their steps with the runner's own python3 - never by the installed program's: what checks.ps1 is to
the Windows job.

    python3 checks.py check STEP WHAT STATUS [DETAIL]  # STATUS: 0 passed, another number failed, - not shown here
    python3 checks.py done STEP                        # exit code 1 when a check of STEP failed, else 0
    python3 checks.py fact NAME KEY=VALUE ...          # a fact for the job summary (a number where it is one)
    python3 checks.py value FILE KEY                   # a value of a JSON file's top level; nothing without it
    python3 checks.py packages FILE ...                # the system packages install.sh's output names for apt
    python3 checks.py engine-processes ENGINE_DIR      # the running processes of the translation program there
    python3 checks.py recorded-servers                 # the servers the record of the ones TASlation started names
    python3 checks.py size PATH                        # what a folder takes on disk, in GB
    python3 checks.py counts FILE                      # translate-page.py's counts as one line; exit 0 when it said
                                                       # that it stopped the translation program it started
    python3 checks.py summary                          # the job summary, from the checks and the facts

Every check a step makes is written down in results.jsonl in the check folder (RUNNER_TEMP/install-check), every
fact in facts.json there; the summary step makes the summary from both, and the folder goes into the job's artifact.
Nothing here installs or changes anything: it looks. The standard library alone, so that it runs before anything is
installed.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

# TASlation's data folder on the runner (the job sets no TASLATION_STATE_DIR: ~/.taslation, as a person's), and in it
# the record of the servers of the translation program TASlation started (taslation/llama_server.py, RECORD_FILE)
RECORD_FILE = "engine-started.json"
# a command install.sh prints for what the system lacks (`linux_system`: the distribution's own command, never run by
# install.sh itself), and the names Debian allows a package (letters, digits, + - and .)
APT_COMMAND = re.compile(r"sudo apt-get install((?: +[a-z0-9][a-z0-9.+-]*)+)")
PACKAGE = re.compile(r"[a-z0-9][a-z0-9.+-]+")


def check_dir() -> Path:
    folder = Path(os.environ.get("RUNNER_TEMP") or ".") / "install-check"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _command_text(text: str, prop: bool = False) -> str:
    """A text for a workflow command (::error:: and the like), where %, CR and LF are markup, and in a property : and ,
    too."""
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if prop:
        text = text.replace(":", "%3A").replace(",", "%2C")
    return text


def results() -> list[dict]:
    path = check_dir() / "results.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def check(step: str, what: str, status: str, detail: str = "") -> int:
    """One check of *step*: *status* "0" passed, another number failed (`done` then fails the step), "-" cannot be
    shown on this runner (said plainly, as a warning, and not counted as a failure)."""
    ok = None if status.strip() == "-" else status.strip() == "0"
    mark = "ok" if ok else "FAILED" if ok is False else "not shown"
    message = what + (f" ({detail})" if detail else "")
    print(f"{mark:<10} {message}", flush=True)
    if ok is False:
        print(f"::error title={_command_text(step, True)}::{_command_text(message)}", flush=True)
    elif ok is None:
        print(f"::warning title={_command_text(step, True)}::{_command_text('not shown: ' + message)}", flush=True)
    with (check_dir() / "results.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"step": step, "what": what, "ok": ok, "detail": detail}) + "\n")
    return 0


def done(step: str) -> int:
    """The end of a step: 1 when one of its checks failed, else 0 (whatever the last program's exit code was)."""
    return 1 if any(r["step"] == step and r["ok"] is False for r in results()) else 0


def facts() -> dict:
    path = check_dir() / "facts.json"
    try:
        loaded = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _value(text: str):
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d+", text):
        return float(text)
    return text


def fact(name: str, pairs: list[str]) -> int:
    """The fact *name*: KEY=VALUE pairs, added to what it holds already."""
    known = facts()
    entry = known.get(name) if isinstance(known.get(name), dict) else {}
    for pair in pairs:
        key, _, value = pair.partition("=")
        entry[key] = _value(value)
    known[name] = entry
    (check_dir() / "facts.json").write_text(json.dumps(known, indent=1), "utf-8")
    return 0


def value(path: str, key: str) -> str:
    """The value *key* of the JSON object in *path* as text; "" without the file, the key or an object."""
    try:
        loaded = json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError):
        return ""
    found = loaded.get(key) if isinstance(loaded, dict) else None
    return "" if found is None else str(found)


def packages(texts: list[str]) -> list[str]:
    """The packages the apt commands in *texts* name, each once, in their order: the line install.sh prints for the
    libraries a system lacks ("sudo apt-get install libgl1 python3-tk"), and those in its words when it stops for
    Python ("(sudo apt-get install python3.12-venv)", "...: sudo apt-get install python3 python3-venv python3-tk.")."""
    found: list[str] = []
    for text in texts:
        for match in APT_COMMAND.finditer(text):
            for name in match.group(1).split():
                name = name.rstrip(".")
                if PACKAGE.fullmatch(name) and name not in found:
                    found.append(name)
    return found


def engine_processes(engine_dir: str) -> list[str]:
    """The running processes whose program is the translation program in *engine_dir* (llama-server, which TASlation
    starts itself and stops when it ends), as "llama-server (pid N)"."""
    folder = Path(engine_dir)
    prefixes = {str(folder) + "/", str(folder.resolve()) + "/"}
    listed = subprocess.run(["ps", "ax", "-o", "pid=,command="], capture_output=True, text=True, timeout=60).stdout
    found = []
    for line in listed.splitlines():
        pid, _, command = line.strip().partition(" ")
        command = command.strip()
        if any(command.startswith(prefix) for prefix in prefixes) and pid.isdigit() and int(pid) != os.getpid():
            found.append(f"{Path(command.split()[0]).name} (pid {pid})")
    return found


def recorded_servers() -> list[str]:
    """The process numbers of the servers the record of the ones TASlation started names; none without the record,
    and "unreadable" for a record that cannot be read."""
    state = Path(os.environ.get("TASLATION_STATE_DIR") or Path.home() / ".taslation")
    path = state / RECORD_FILE
    if not path.is_file():
        return []
    try:
        record = json.loads(path.read_text("utf-8"))
        return [str(server.get("pid")) for server in record.get("servers") or []]
    except (OSError, ValueError, AttributeError):
        return ["unreadable"]


def size_gb(path: str) -> float | None:
    """What *path* and everything in it take on disk (the files' and links' own sizes), in GB; None without it."""
    top = Path(path)
    if not top.exists():
        return None
    total = 0
    for folder, _dirs, files in os.walk(top):
        for name in files:
            try:
                total += os.lstat(os.path.join(folder, name)).st_size
            except OSError:
                pass
    return round(total / 2**30, 2)


def counts(path: str) -> tuple[str, bool]:
    """translate-page.py's counts as one line, and whether the command said that it stopped the translation program
    it started."""
    try:
        c = json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError):
        return "no counts", False
    line = f"{c.get('read', '?')} of {c.get('bubbles', '?')} bubbles read, {c.get('translated', '?')} translated, " \
           f"{c.get('seconds', '?')} s"
    if c.get("error"):
        line += f"; error: {c['error']}"
    return line, bool(c.get("stopped_engine"))


# What this check does not cover, by system (the Windows job's list has the same headings)
NOT_COVERED = {
    "Linux": [
        "A GPU: the runner has none, so the GPU builds of PyTorch, the CUDA build of the translation program (never "
        "downloaded here) and its Vulkan build, and what install.sh says of a graphics driver are not checked.",
        "A desktop session: TASlation's window needs X11, which the runner has not (linux-core.yml runs the window's "
        "tests on an X server of its own); the entry in the desktop's menu is checked as a file only.",
        "Other distributions (dnf, pacman), 64-bit Arm processors, and the system's packages install.sh names for "
        "them; only Ubuntu's, installed with apt as install.sh says.",
    ],
    "macOS": [
        "Metal: the runner's GPU is a virtual one; where the translation program used it, doctor's line above says.",
        "The two permissions TASlation's window needs (Screen Recording, Accessibility), Gatekeeper's question for a "
        "downloaded ZIP (this one was made on the runner and carries no quarantine mark), TASlation.command and "
        "TASlation.app started (macos-core.yml runs them dry), and an Intel Mac (install.sh refuses it).",
    ],
    "both": [
        "The questions a person answers: install.sh had no console, so it took no agreement and asked nothing "
        "(language, update_check); the two licences were agreed through `TASLATION_AGREE_OCR_LICENCE` and "
        "`TASLATION_AGREE_PLAMO_LICENCE` with setup_models.py's switches as `install.ps1 -Yes` gives them, and the "
        "layout and inpainting models were left out as `-Yes` leaves them out.",
        "The system's secret store: the saved files were sealed with its stand-in (`TASLATION_KEYSTORE=memory`); "
        "linux-core.yml and macos-core.yml seal with a real Secret Service and Keychain.",
        "update.sh (linux-core.yml and macos-core.yml run it on a clean copy) and removing TASlation again: there is "
        "no uninstall script on Linux and macOS (install.sh's last words say what to delete).",
    ],
}


# The job's steps by their id (the workflow's `id:`), named as their checks name them
STEP_NAMES = {
    "python": "Python 3.13",
    "machine": "The machine",
    "zip": "The ZIP",
    "install": "Install",
    "models": "Models",
    "again": "install.sh again",
    "made": "What install.sh made",
    "doctor": "taslation doctor",
    "translation": "Translation",
}


def failed_steps(steps_json: str) -> list[str]:
    """The steps that failed, in their order, from the workflow's `steps` context as JSON (`toJSON(steps)`): a step
    that ended with an exit code other than 0, or was stopped at its time limit, has the outcome "failure" there -
    also one that failed before it made a check."""
    try:
        steps = json.loads(steps_json or "{}")
    except ValueError:
        return []
    if not isinstance(steps, dict):
        return []
    return [STEP_NAMES.get(i, i) for i, s in steps.items() if isinstance(s, dict) and s.get("outcome") == "failure"]


def summary() -> int:
    system = os.environ.get("SYSTEM") or "Linux"
    f = facts()
    rs = results()
    failed = [r for r in rs if r["ok"] is False]
    unshown = [r for r in rs if r["ok"] is None]
    steps_failed = failed_steps(os.environ.get("STEPS", ""))
    md = [f"# Install check: install.sh on {system} (EXPERIMENTAL)", ""]
    md.append(f"**{sum(1 for r in rs if r['ok'])} checks passed, {len(failed)} failed, {len(unshown)} could not be "
              f"shown here.**")
    first = steps_failed[0] if steps_failed else failed[0]["step"] if failed else ""
    if first:
        why = next((r["what"] for r in failed if r["step"] == first), "")
        md.append("")
        md.append(f"The first step that failed: **{first}**" + (f" ({why})." if why else
                                                               " (no check of its own failed: see its output)."))
        if len(steps_failed) > 1:
            md.append(f"Steps that failed: {', '.join(steps_failed)}.")
        # (said once more as an annotation of the run, where a failed run's page shows it first)
        print(f"::error title=Install check on {_command_text(system, True)}::"
              f"{_command_text('The first step that failed: ' + first + (' - ' + why if why else ''))}", flush=True)
    md.append("")
    m = f.get("machine") or {}
    if m:
        md.append(f"Runner: `{os.environ.get('RUNNER_LABEL', '?')}`, {m.get('os')} ({m.get('arch')}), {m.get('cpu')} "
                  f"({m.get('cores')} logical processors), {m.get('ram_gb')} GB of RAM, NVIDIA's driver: "
                  f"{m.get('nvidia')}; {m.get('free_gb')} GB free before the install. Python 3 on the PATH: "
                  f"{m.get('python')} (venv: {m.get('venv')}, tkinter: {m.get('tkinter')}).")
        md.append("")
    md += ["## How it was installed", ""]
    md.append("The repository as GitHub's \"Download ZIP\" gives it (`git archive`), unpacked with `unzip`, then "
              "`install.sh --no-models` in it with no console (on Linux, with the system packages it named installed "
              "with apt as a person installs them, and run again), then the models through setup_models.py with the "
              "two licences agreed as `install.ps1 -Yes` agrees them (see the workflow), then `install.sh` once more "
              "with the models in place, whose final check must find TASlation ready.")
    i = f.get("install") or {}
    if i:
        md.append(f"* install.sh --no-models: exit code {i.get('exit_code')} after {i.get('runs')} run(s), "
                  f"{round(float(i.get('seconds') or 0) / 60, 1)} min; system packages installed for it: "
                  f"{i.get('packages') or 'none'}")
    mo = f.get("models") or {}
    if mo:
        md.append(f"* the models (setup_models.py): {round(float(mo.get('seconds') or 0) / 60, 1)} min")
    a = f.get("again") or {}
    if a:
        md.append(f"* install.sh with the models in place: exit code {a.get('exit_code')} after "
                  f"{round(float(a.get('seconds') or 0) / 60, 1)} min")
    e = f.get("engine") or {}
    if e:
        md.append(f"* Translation program: {e.get('built')}; licence files in its folder: "
                  f"{e.get('licences') or 'none'}")
    p = f.get("program") or {}
    if p:
        md.append(f"* Program files: Python {p.get('python')}, PyTorch {p.get('torch')} (CUDA: {p.get('cuda')})")
    s = f.get("sizes") or {}
    if s:
        md.append("")
        md.append("On the disk after the install: " + ", ".join(f"{k} {v} GB" for k, v in s.items() if v != "") + ".")
    t = check_dir() / "translation.json"
    if t.is_file():
        line, _stopped = counts(str(t))
        md += ["", f"Translation of `tests/fixtures/sample_page.png` (invented lines): {line}."]
    md += ["", "## Checks", "", "| Step | Check | Result |", "|---|---|---|"]
    for r in rs:
        mark = "ok" if r["ok"] else "**FAILED**" if r["ok"] is False else "not shown here"
        what = r["what"].replace("|", "\\|") + (f" ({r['detail']})".replace("|", "\\|") if r["detail"] else "")
        md.append(f"| {r['step']} | {what} | {mark} |")
    md += ["", "## What this check does not cover", ""]
    md += [f"* {line}" for line in NOT_COVERED.get(system, []) + NOT_COVERED["both"]]
    text = "\n".join(md) + "\n"
    (check_dir() / "summary.md").write_text(text, "utf-8")
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as out:
            out.write(text)
    print(text)
    return 0


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    command, args = argv[0], argv[1:]
    if command == "check" and len(args) in (3, 4):
        return check(*args)
    if command == "done" and len(args) == 1:
        return done(args[0])
    if command == "fact" and args:
        return fact(args[0], args[1:])
    if command == "value" and len(args) == 2:
        print(value(*args))
        return 0
    if command == "packages":
        texts = [Path(a).read_text("utf-8", "replace") for a in args if Path(a).is_file()]
        print(" ".join(packages(texts)))
        return 0
    if command == "engine-processes" and len(args) == 1:
        print(", ".join(engine_processes(args[0])))
        return 0
    if command == "recorded-servers" and not args:
        print(", ".join(recorded_servers()))
        return 0
    if command == "size" and len(args) == 1:
        gb = size_gb(args[0])
        print("" if gb is None else gb)
        return 0
    if command == "counts" and len(args) == 1:
        line, stopped = counts(args[0])
        print(line)
        return 0 if stopped else 1
    if command == "summary" and not args:
        return summary()
    print(f"checks.py: no such command or wrong arguments: {' '.join(argv)}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
