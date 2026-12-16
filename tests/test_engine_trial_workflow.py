""".github/workflows/engine-trial.yml, a trial build of llama.cpp's CUDA backend for Turing GPUs without tensor cores
(nothing TASlation installs comes from it): that it runs for a push to ci/engine-... or by hand, and that such a push
starts none of the workflows that run for every other ci/ branch; that its legs build llama.cpp at pinned commits and
trees - the release engine-pin.json pins among them - with the patches of .github/engine-trial in their order, which
touch the CUDA backend alone; that the CUDA parts it compiles with are pinned by size and SHA-256 from NVIDIA's redist;
and that it keeps no cache, no token and no file of NVIDIA's. Nothing here runs the workflow or a build; GitHub's ZIP
has no .github, so a copy unpacked from it skips these."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
WORKFLOW = WORKFLOWS / "engine-trial.yml"
TRIAL = ROOT / ".github" / "engine-trial"

pytestmark = pytest.mark.skipif(not WORKFLOW.is_file(), reason="no .github here (GitHub's ZIP leaves it out)")


def _load(path: Path) -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(path.read_text("utf-8"))


def _on(wf: dict) -> dict:
    return wf.get("on", wf.get(True))  # (YAML 1.1 reads the key `on` as true)


def _runs_for(branches: list[str], branch: str) -> bool:
    """A push filter as GitHub reads it: the last pattern that matches decides, ``**`` anything, ``*`` no slash."""
    taken = False
    for pattern in branches:
        body = pattern.removeprefix("!")
        regex = "".join(".*" if part == "**" else "[^/]*" if part == "*" else re.escape(part)
                        for part in re.split(r"(\*\*|\*)", body))
        if re.fullmatch(regex, branch):
            taken = not pattern.startswith("!")
    return taken


def _legs() -> list[dict]:
    return _load(WORKFLOW)["jobs"]["build"]["strategy"]["matrix"]["include"]


def test_a_ci_engine_branch_starts_this_workflow_alone():
    wf = _load(WORKFLOW)
    assert _on(wf) == {"push": {"branches": ["ci/engine-**"]}, "workflow_dispatch": None}
    assert wf["permissions"] == {"contents": "read"}
    assert "${{ github.ref }}" in wf["concurrency"]["group"] and wf["concurrency"]["cancel-in-progress"] is True
    mine = _on(wf)["push"]["branches"]
    assert _runs_for(mine, "ci/engine-1") and _runs_for(mine, "ci/engine-trial/2")
    for branch in ("ci/see-90", "ci/linux-77", "ci/promo-5", "ci/engines", "main", "engine-trial"):
        assert not _runs_for(mine, branch), branch
    # the workflows that run jobs for every other ci/ push leave it out (the others' jobs wait for a marker)
    for name in ("tests.yml", "linux-core.yml", "macos-core.yml", "gpu-checks.yml"):
        branches = _on(_load(WORKFLOWS / name))["push"]["branches"]
        assert not _runs_for(branches, "ci/engine-1") and _runs_for(branches, "ci/see-90"), name


def test_each_leg_builds_a_pinned_commit_with_its_patches_in_order():
    legs = _legs()
    assert [leg["leg"] for leg in legs] == ["b12894-plain", "b12894-prof", "b12894-trial", "b13378-plain"]
    pinned = json.loads((ROOT / "engine-pin.json").read_text("utf-8"))["tag"]
    for leg in legs:
        assert leg["leg"].startswith(leg["tag"] + "-") and leg["number"] == leg["tag"][1:], leg
        assert re.fullmatch(r"[0-9a-f]{40}", leg["commit"]) and re.fullmatch(r"[0-9a-f]{40}", leg["tree"]), leg
    same = [leg for leg in legs if leg["tag"] == pinned]
    assert len(same) == 3 and len({(leg["commit"], leg["tree"]) for leg in same}) == 1
    assert [leg["patches"].split() for leg in same] == [
        [], ["01-profiler.patch"], ["01-profiler.patch", "02-mmq-dp4a.patch"]]
    assert [leg["patches"] for leg in legs if leg["tag"] != pinned] == [""]
    # LF in every checkout (upstream's files have LF line ends; a CRLF patch would not apply to them)
    assert ".github/engine-trial/*.patch text eol=lf" in (ROOT / ".gitattributes").read_text("ascii").splitlines()
    for name in ("01-profiler.patch", "02-mmq-dp4a.patch"):
        raw = (TRIAL / name).read_bytes()
        assert b"\r" not in raw, name
        text = raw.decode("ascii")
        assert text.index("diff --git ") > 0, name  # (a description first, which git skips)
        touched = re.findall(r"^diff --git a/(\S+) b/\1$", text, flags=re.M)
        assert touched and all(path.startswith("ggml/src/ggml-cuda/") for path in touched), name
    # the source by its commit, checked with its tree; the patches applied with line endings as committed
    build = (TRIAL / "build.ps1").read_text("utf-8")
    assert "fetch --quiet --depth 1 origin $Commit" in build and "rev-parse 'HEAD^{tree}'" in build
    assert "git -C $source apply --verbose $patch" in build and "CMAKE_CUDA_ARCHITECTURES=75-virtual" in build
    steps = _load(WORKFLOW)["jobs"]["build"]["steps"]
    assert "git config --global core.autocrlf false" in steps[0]["run"]
    assert steps[1]["uses"].startswith("actions/checkout@")


def test_the_cuda_parts_are_pinned_by_size_and_sha256():
    parts = json.loads((TRIAL / "cuda-13.5.0-windows-x86_64.json").read_text("utf-8"))
    assert parts["base_url"] == "https://developer.download.nvidia.com/compute/cuda/redist/"
    names = [c["name"] for c in parts["components"]]
    assert names == ["cuda_crt", "cuda_cudart", "cuda_nvcc", "libnvvm", "libcublas", "cccl", "cuda_nvml_dev",
                     "cuda_nvtx", "cuda_profiler_api", "visual_studio_integration"]
    for c in parts["components"]:
        assert c["path"] == f"{c['name']}/windows-x86_64/{c['name']}-windows-x86_64-{c['version']}-archive.zip", c
        assert re.fullmatch(r"[0-9a-f]{64}", c["sha256"]) and isinstance(c["size"], int) and c["size"] > 0, c
    install = (TRIAL / "install-cuda.ps1").read_text("utf-8")
    assert "Get-FileHash -Algorithm SHA256" in install and "$hash -ne $c.sha256" in install
    assert "$size -ne [int64] $c.size" in install


def test_it_keeps_no_cache_no_token_and_no_file_of_nvidias():
    wf = _load(WORKFLOW)
    steps = wf["jobs"]["build"]["steps"]
    for step in steps:
        uses = step.get("uses", "")
        assert not uses.startswith("actions/cache"), uses
        if uses.startswith("actions/checkout@"):
            assert step["with"]["persist-credentials"] is False
    uploads = [step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@")]
    assert [step["with"]["name"] for step in uploads] == ["engine-trial-${{ matrix.leg }}",
                                                         "engine-trial-${{ matrix.leg }}-logs"]
    for step in uploads:
        assert step["with"]["retention-days"] == 7 and "CUDA" not in step["with"]["path"], step
    pack = (TRIAL / "pack.ps1").read_text("utf-8")
    assert "^(cudart|cublas|cublasLt|nvrtc|nvJitLink|nvml|nvvm|cufft|curand|cusparse|cudnn)" in pack
    assert "throw \"NVIDIA's files in the build's output" in pack
