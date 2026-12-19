"""What all of .github/workflows/ do together: which ones a push to a ci/ branch starts (Windows, Linux and macOS
alike, as each release is for all three), which ones may write the repository's caches - the 10 GB GitHub keeps
for it, whose caches a ci/ branch, new each push, never sees again once its run is over -, that no checkout keeps a
token, and the table the Linux and macOS runs of the suite end with (.github/ci/junit_summary.py, run here on a made-up
report). Each workflow's own test file checks the rest of it; nothing here runs a workflow. GitHub's ZIP has no
.github, so a copy unpacked from it skips these.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
JUNIT_SUMMARY = ROOT / ".github" / "ci" / "junit_summary.py"

pytestmark = pytest.mark.skipif(not WORKFLOWS.is_dir(), reason="no .github here (GitHub's ZIP leaves it out)")


def _load(name: str) -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load((WORKFLOWS / name).read_text("utf-8"))


def _on(wf: dict) -> dict:
    return wf.get("on", wf.get(True))  # (YAML 1.1 reads the key `on` as true)


def _all() -> dict[str, dict]:
    return {path.name: _load(path.name) for path in sorted(WORKFLOWS.glob("*.yml"))}


def test_every_ci_push_is_checked_on_windows_linux_and_macos():
    for name in ("tests.yml", "linux-core.yml", "macos-core.yml"):
        wf = _load(name)
        on = _on(wf)
        # (ci/see-..., ci/linux-..., any other ci/ branch but ci/promo-..., ci/store-... and ci/torch-...: each a
        # workflow of its own)
        assert on["push"] == {"branches": ["ci/**", "!ci/promo-**", "!ci/store-**", "!ci/torch-**"]}, name
        assert "workflow_dispatch" in on and "pull_request" not in on, name
        # a newer push to the same branch replaces the run still going (never another branch's)
        assert "${{ github.ref }}" in wf["concurrency"]["group"] and wf["concurrency"]["cancel-in-progress"] is True
        assert wf["permissions"] == {"contents": "read"}, name
    runners = {job["runs-on"] for name in ("linux-core.yml", "macos-core.yml") for job in _load(name)["jobs"].values()}
    assert runners == {"ubuntu-latest", "macos-latest"}
    # gpu-checks.yml on every ci/ push as well, and on main for its caches; the others only when a marker or a person
    # asks (their jobs check it themselves)
    assert _on(_load("gpu-checks.yml"))["push"] == {"branches": ["ci/**", "!ci/promo-**", "!ci/store-**",
                                                                 "!ci/torch-**", "main"]}
    # the lean torch's: a ci/torch-... push or by hand (its jobs build for hours: no other ci/ push starts them)
    assert _on(_load("lean-torch.yml")) == {"push": {"branches": ["ci/torch-**"]}, "workflow_dispatch": None}
    assert sorted(_on(_load("lean-torch-build.yml"))) == ["workflow_call"]
    assert sorted(_on(_load("install-check.yml"))) == ["schedule", "workflow_dispatch"]
    # the C++ runtime check also on a push to a ci/install- branch (with the workflows above, as on any ci/ branch)
    assert _on(_load("vc-runtime-check.yml"))["push"] == {"branches": ["ci/install-**"]}
    # TASlation's build of ggml-cuda.dll on any ci/ push, its jobs gated on "[tu11x]" (tests/test_engine_build.py)
    assert _on(_load("engine-tu11x.yml"))["push"] == {"branches": ["ci/**"]}
    # the trial build of the Vulkan backend only for a ci/vk- branch (tests/test_engine_vulkan.py)
    assert _on(_load("engine-vulkan.yml"))["push"] == {"branches": ["ci/vk-*"]}


def _cache_saves(wf: dict) -> dict[str, list[dict]]:
    """The steps of each job that write a cache: actions/cache/save, and actions/cache itself (which saves at the
    job's end)."""
    found: dict[str, list[dict]] = {}
    for job_name, job in wf["jobs"].items():
        for step in job.get("steps", []):
            uses = step.get("uses", "")
            if uses.startswith("actions/cache/save@") or uses.startswith("actions/cache@"):
                found.setdefault(job_name, []).append(step)
    return found


def test_only_gpu_checks_prepare_and_port_speeds_bridge_write_caches_each_only_when_asked():
    writers = {(name, job): steps for name, wf in _all().items() for job, steps in _cache_saves(wf).items()}
    lean = {key: writers.pop(key) for key in [k for k in writers if k[0].startswith("lean-torch")
                                                  or k == ("store-package.yml", "lean_wheel")]}
    assert set(writers) == {("gpu-checks.yml", "prepare"), ("port-speed.yml", "bridge")}
    # the lean torch's (a ci/torch-... branch's run alone): OpenBLAS's build by the configure job; the wheel and the
    # compiler cache by the build jobs, which delete the compiler cache they went on from - keys of their own prefix;
    # and the wheel tools/lean-torch-lock.json names, once downloaded and checked, for the store package's job (a run
    # with torch: lean alone)
    assert set(lean) == {("lean-torch.yml", "configure"), ("lean-torch-build.yml", "build"),
                         ("store-package.yml", "lean_wheel")}
    locked = lean[("store-package.yml", "lean_wheel")]
    assert [s["if"] for s in locked] == ["steps.fetch.outcome == 'success'"]
    assert locked[0]["with"]["key"] == "lean-torch-locked-${{ steps.key.outputs.lock_sha256 }}"
    for steps in lean.values():
        for step in steps:
            assert step["uses"].startswith("actions/cache/save@"), step.get("name")
            assert step["with"]["key"].startswith("lean-torch-"), step.get("name")
    for steps in writers.values():
        for step in steps:
            assert step["uses"].startswith("actions/cache/save@"), step.get("name")  # (never one that saves itself)
            assert "steps.gate.outputs.make_" in step["if"], step.get("name")
    # setup-python's own cache of pip's downloads would save one for every branch a run is on
    for name, wf in _all().items():
        for job in wf["jobs"].values():
            for step in job.get("steps", []):
                if step.get("uses", "").startswith("actions/setup-python@"):
                    assert "cache" not in (step.get("with") or {}), (name, step.get("name"))
    # the gates: gpu-checks' on main, or on a ci/ branch whose commit message holds [caches]; port-speed's 2.9 GB of
    # cross-system copies only for a ci/ push that asks for a speed run and its caches, never a run started by hand
    gpu = _load("gpu-checks.yml")["env"]["MAKE_CACHES"]
    assert "refs/heads/main" in gpu and "'[caches]'" in gpu
    speed = _load("port-speed.yml")["env"]["MAKE_CACHES"]
    assert "'[speed]'" in speed and "'[caches]'" in speed and "github.event_name == 'push'" in speed
    assert "refs/heads/main" not in speed and "workflow_dispatch" not in speed
    # the workflows a ci/ push starts besides gpu-checks.yml read caches at most, and none needs a marker for that (the
    # Wayland probe and the Wayland core checks write none and read none: tests/test_wayland_probe.py,
    # tests/test_wayland_live.py)
    for name in ("tests.yml", "linux-core.yml", "macos-core.yml", "install-check.yml", "audit.yml",
                 "wayland-probe.yml", "wayland-core.yml", "vc-runtime-check.yml", "engine-tu11x.yml",
                 "engine-vulkan.yml"):
        text = (WORKFLOWS / name).read_text("utf-8")
        assert "MAKE_CACHES" not in text and "[caches]" not in text, name
    # the suite on Linux and macOS downloads its models: main's caches are saved on Windows without
    # enableCrossOsArchive (and keyed by setup_models.py's hash as Windows' checkout has the file), which no Linux or
    # macOS job can open - a restore there would only ever miss
    for name in ("linux-core.yml", "macos-core.yml"):
        for job in _load(name)["jobs"].values():
            assert not [s for s in job["steps"] if s.get("uses", "").startswith("actions/cache")], name


def test_no_checkout_keeps_a_token():
    """Nothing in the workflows pushes or asks GitHub through git: no checkout leaves its token in .git/config."""
    checkouts = 0
    for name, wf in _all().items():
        for job_name, job in wf["jobs"].items():
            for step in job.get("steps", []):
                if step.get("uses", "").startswith("actions/checkout@"):
                    checkouts += 1
                    assert (step.get("with") or {}).get("persist-credentials") is False, (name, job_name)
    assert checkouts >= 3


# a made-up junit report as pytest writes one: two passed, a failure, an error, three skipped for two reasons (one
# said with a newline and spaces, which count as one space; one with a "|", which a table cell cannot hold)
JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" tests="7">
<testcase classname="tests.test_a" name="test_one" time="0.1"/>
<testcase classname="tests.test_a" name="test_two" time="0.1"/>
<testcase classname="tests.test_a" name="test_three"><failure message="assert 1 == 2">Traceback
    assert 1 == 2
</failure></testcase>
<testcase classname="tests.test_b" name="test_four"><error message="fixture broke">E  OSError</error></testcase>
<testcase classname="tests.test_c" name="test_five"><skipped type="pytest.skip" message="no display">x</skipped>
</testcase>
<testcase classname="tests.test_c" name="test_six"><skipped type="pytest.skip" message=" no
  display "/></testcase>
<testcase classname="tests.test_c" name="test_seven"><skipped message="needs | Windows"/></testcase>
</testsuite></testsuites>
"""
TABLE = """| passed | failed | errors | skipped | in all |
|---:|---:|---:|---:|---:|
| 2 | 1 | 1 | 3 | 7 |

Skipped, by reason:

| tests | reason |
|---:|---|
| 2 | no display |
| 1 | needs / Windows |

Failed (2):
* failed: `tests.test_a::test_three`: assert 1 == 2
* error: `tests.test_b::test_four`: fixture broke

First failures in full - failed: `tests.test_a::test_three`

```
Traceback
    assert 1 == 2
```

First failures in full - error: `tests.test_b::test_four`

```
E  OSError
```
"""
STEPS = "A step: success\nA step that did not run: not run"
NO_REPORT = "it did not run to its end; its log says where it stopped."


def _summarise(tmp_path: Path, report: Path) -> tuple[str, str]:
    """The script run as the workflows run it (its own Python, the job's folder), with two steps named: what it
    printed and what it added to the run's summary."""
    summary = tmp_path / "summary.md"
    summary.write_text("before\n", "utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("STEP_", "OUTCOME_", "TITLE"))}
    env.update(GITHUB_STEP_SUMMARY=str(summary), PYTHONIOENCODING="utf-8", TITLE="Linux, no display",
               STEP_1="A step", OUTCOME_1="success", STEP_2="A step that did not run", OUTCOME_2="",
               STEP_4="not read: STEP_3 is missing", OUTCOME_4="success")
    done = subprocess.run([sys.executable, str(JUNIT_SUMMARY), report.name], cwd=report.parent, env=env,
                          capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
    assert done.returncode == 0 and done.stderr == b"", done.stderr
    return done.stdout.decode("utf-8").replace("\r\n", "\n"), summary.read_text("utf-8")


def test_the_suites_table_from_its_junit_report(tmp_path):
    report = tmp_path / "linux-none.xml"
    report.write_text(JUNIT, "utf-8")
    printed, summary = _summarise(tmp_path, report)
    assert printed == TABLE + "\n" + STEPS + "\n"
    assert summary == "before\n### Linux, no display\n\n" + TABLE + "\n" + STEPS + "\n"
    # no report (the suite stopped before writing it), or one cut short: said in one line, the steps still listed
    report.write_text(JUNIT[:200], "utf-8")
    printed, _ = _summarise(tmp_path, report)
    assert printed == f"No report of the test suite (ParseError): {NO_REPORT}\n{STEPS}\n"
    report.unlink()
    printed, _ = _summarise(tmp_path, report)
    assert printed == f"No report of the test suite (FileNotFoundError): {NO_REPORT}\n{STEPS}\n"


def test_the_linux_and_macos_runs_end_with_the_one_script_naming_their_steps():
    for name, report in (("linux-core.yml", "linux-${{ matrix.display }}.xml"), ("macos-core.yml", "macos.xml")):
        steps = _load(name)["jobs"]["core"]["steps"]
        suite = next(s for s in steps if s.get("name") == "The test suite")
        assert f"--junitxml={report} " in suite["run"], name
        table = next(s for s in steps if s.get("name") == "What passed, failed and was skipped")
        assert table["if"] == "always()"
        # (one command, which macOS's own bash 3.2 runs too; the system's Python where the job's could not be made)
        assert table["run"] == f'"${{PY:-python3}}" .github/ci/junit_summary.py {report}\n', name
        env = table["env"]
        assert env["TITLE"], name
        named = sorted(key for key in env if key.startswith(("STEP_", "OUTCOME_")))
        count = len(named) // 2
        assert count >= 4 and named == sorted([f"STEP_{n}" for n in range(1, count + 1)]
                                              + [f"OUTCOME_{n}" for n in range(1, count + 1)]), name
        ids = {s["id"] for s in steps if "id" in s}
        for n in range(1, count + 1):
            found = re.fullmatch(r"\$\{\{ steps\.(\w+)\.outcome \}\}", env[f"OUTCOME_{n}"])
            assert found and found.group(1) in ids, (name, n)
            assert env[f"STEP_{n}"].strip() == env[f"STEP_{n}"] and "\n" not in env[f"STEP_{n}"], (name, n)
    # (one copy of the table's code: the script's)
    assert "import xml" in JUNIT_SUMMARY.read_text("utf-8")
    for name in ("linux-core.yml", "macos-core.yml"):
        assert "import xml" not in (WORKFLOWS / name).read_text("utf-8"), name
