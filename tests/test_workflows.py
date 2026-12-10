"""What all of .github/workflows/ do together: which ones a push to a ci/ branch starts (Windows, Linux and macOS
alike, as each release is for all three), and which ones may write the repository's caches - the 10 GB GitHub keeps
for it, whose caches a ci/ branch, new each push, never sees again once its run is over. Each workflow's own test file
checks the rest of it; nothing here runs a workflow. GitHub's ZIP has no .github, so a copy unpacked from it skips
these.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"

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
        assert on["push"] == {"branches": ["ci/**"]}, name  # (ci/see-..., ci/linux-..., any other ci/ branch)
        assert "workflow_dispatch" in on and "pull_request" not in on, name
        # a newer push to the same branch replaces the run still going (never another branch's)
        assert "${{ github.ref }}" in wf["concurrency"]["group"] and wf["concurrency"]["cancel-in-progress"] is True
        assert wf["permissions"] == {"contents": "read"}, name
    runners = {job["runs-on"] for name in ("linux-core.yml", "macos-core.yml") for job in _load(name)["jobs"].values()}
    assert runners == {"ubuntu-latest", "macos-latest"}
    # gpu-checks.yml on every ci/ push as well, and on main for its caches; the others only when a marker or a person
    # asks (their jobs check it themselves)
    assert _on(_load("gpu-checks.yml"))["push"] == {"branches": ["ci/**", "main"]}
    assert sorted(_on(_load("install-check.yml"))) == ["schedule", "workflow_dispatch"]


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
    assert set(writers) == {("gpu-checks.yml", "prepare"), ("port-speed.yml", "bridge")}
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
    # Wayland probe writes none and reads none: tests/test_wayland_probe.py)
    for name in ("tests.yml", "linux-core.yml", "macos-core.yml", "install-check.yml", "audit.yml",
                 "wayland-probe.yml"):
        text = (WORKFLOWS / name).read_text("utf-8")
        assert "MAKE_CACHES" not in text and "[caches]" not in text, name
