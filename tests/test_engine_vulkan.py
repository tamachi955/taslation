"""The trial build of llama.cpp's Vulkan backend for few new tokens on NVIDIA GPUs without matrix cores
(.github/workflows/engine-vulkan.yml, .github/engine-vulkan/): the workflow's shape - started only by a push to a
ci/vk- branch or by hand, read-only, nothing released, attested or cached, the patch checked with `git apply --check`
in both jobs before it is applied -, the patch's own shape (LF, ASCII, the Vulkan backend alone, its settings scoped to
those GPUs), its small-n integer matmul (a shader of its own, taken only where the trial is on), the test cases it
adds to test-backend-ops for the lavapipe job alone, and its README naming every TASLATION_VK_ variable the patch
reads with the patch's defaults and ranges, and no other. Whether the patch applies and builds is the workflow's to
say, on its runners: nothing is built or run here."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / ".github" / "engine-vulkan"
WORKFLOW = ROOT / ".github" / "workflows" / "engine-vulkan.yml"
PATCH = FOLDER / "vulkan-small-n.patch"
TEST_CASES = FOLDER / "test-cases.patch"
README = FOLDER / "README.md"
TU11X_WORKFLOW = ROOT / ".github" / "workflows" / "engine-tu11x.yml"

pytestmark = pytest.mark.skipif(not WORKFLOW.is_file(), reason="no .github here (GitHub's ZIP leaves it out)")


def _load() -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(WORKFLOW.read_text("utf-8"))


def _steps(wf: dict) -> list[dict]:
    return [step for job in wf["jobs"].values() for step in job.get("steps", [])]


def _patch_text() -> str:
    return PATCH.read_bytes().decode("ascii")


def _variables_read() -> set[str]:
    """The TASLATION_VK_ variables the patched code reads (its added lines, in quotes)."""
    added = [line[1:] for line in _patch_text().splitlines() if line.startswith("+") and not line.startswith("+++")]
    return set(re.findall(r'"(TASLATION_VK_[A-Z0-9_]+)"', "\n".join(added)))


def test_only_a_push_to_a_ci_vk_branch_or_a_person_starts_it():
    wf = _load()
    on = wf.get("on", wf.get(True))  # (YAML 1.1 reads the key `on` as true)
    assert set(on) == {"push", "workflow_dispatch"}
    assert on["push"] == {"branches": ["ci/vk-*"]}
    assert not on["workflow_dispatch"]  # (no inputs: nothing to ask for, nothing to attest)
    assert "${{ github.ref }}" in wf["concurrency"]["group"] and wf["concurrency"]["cancel-in-progress"] is True


def test_it_reads_the_repository_and_publishes_nothing():
    wf = _load()
    assert wf["permissions"] == {"contents": "read"}
    for name, job in wf["jobs"].items():
        assert "permissions" not in job, name  # (no job asks for more: no id-token, no attestations, no writes)
    text = "\n".join(line for line in WORKFLOW.read_text("utf-8").splitlines() if not line.lstrip().startswith("#"))
    for word in ("attest", "release-action", "action-gh-release", "gh release", "upload-release", "id-token",
                 "actions/cache", "MAKE_CACHES", "[caches]", "secrets.", "GITHUB_TOKEN", "git push"):
        assert word not in text, word
    uses = {step["uses"].split("@")[0] for step in _steps(wf) if "uses" in step}
    assert uses == {"actions/checkout", "actions/setup-python", "actions/upload-artifact"}
    for step in _steps(wf):
        if step.get("uses", "").startswith("actions/checkout@"):
            assert step["with"]["persist-credentials"] is False
        if step.get("uses", "").startswith("actions/upload-artifact@"):
            assert step["with"]["retention-days"] == 7


def test_the_artifact_is_the_dll_to_drop_over_the_official_package():
    wf = _load()
    jobs = wf["jobs"]
    assert set(jobs) == {"windows", "lavapipe"}
    windows = jobs["windows"]
    assert windows["runs-on"] == "windows-2025"  # (as upstream's release builds win-vulkan-x64)
    artifacts = [s for s in windows["steps"] if s.get("uses", "").startswith("actions/upload-artifact@")]
    names = [s["with"]["name"] for s in artifacts]
    assert names == ["taslation-ggml-vulkan-${{ env.LLAMA_TAG }}-small-n", "engine-vulkan-windows-logs"]
    runs = " ".join(str(s.get("run", "")) for s in windows["steps"])
    assert "install-vulkan-sdk.ps1" in runs and "build.ps1" in runs and "pack.py" in runs
    pack = (FOLDER / "pack.py").read_text("utf-8")
    assert 'PATCHED = "ggml-vulkan.dll"' in pack and "compare.stands_in" in pack and "BUILD-INFO.txt" in pack
    for job in jobs.values():
        assert job["timeout-minutes"] <= 60


def test_both_jobs_check_that_the_patch_applies_before_applying_it():
    build = (FOLDER / "build.ps1").read_text("utf-8")
    check, apply = build.index("apply --check"), build.index("apply --verbose $patch")
    assert check < apply and "vulkan-small-n.patch" in build
    linux = " ".join(str(s.get("run", "")) for s in _load()["jobs"]["lavapipe"]["steps"])
    assert linux.index("git apply --check") < linux.index("git apply ../.github/engine-vulkan/vulkan-small-n.patch")
    for text in (build, linux):  # (the source by commit, its commit and tree checked)
        assert "LLAMA_COMMIT" in text or "$Commit" in text
        assert "rev-parse" in text


def test_the_tests_run_forced_on_and_as_upstream_and_say_what_lavapipe_cannot_run():
    lavapipe = _load()["jobs"]["lavapipe"]
    assert lavapipe["runs-on"].startswith("ubuntu-") and lavapipe["strategy"]["fail-fast"] is False
    legs = {leg["leg"]: leg for leg in lavapipe["strategy"]["matrix"]["include"]}
    assert set(legs) == {"forced", "forced-extremes", "forced-nodot", "forced-mmq-off", "forced-f16", "default"}
    assert legs["forced"]["ops"].split() == ["MUL_MAT", "MUL_MAT_ID"] and legs["forced"]["params"] == ""
    assert legs["default"]["small_n"] == "" and all(legs[n]["small_n"] == "1" for n in legs if n != "default")
    assert legs["forced-f16"]["f16_off"] == ""
    # the small-n integer matmul: expected to run with integer dot products, in its build without them, or not
    assert {n: legs[n]["mmq"] for n in legs} == {
        "forced": "dot", "forced-extremes": "dot", "forced-f16": "dot", "forced-nodot": "nodot",
        "forced-mmq-off": "off", "default": "off"}
    assert "TASLATION_VK_MMQ_SMALL_NODOT=1" in legs["forced-nodot"]["extra"].split()
    assert "TASLATION_VK_MMQ_SMALL=0" in legs["forced-mmq-off"]["extra"].split()
    assert "TASLATION_VK_MMQ_SMALL_MIN_N=1" in legs["forced-extremes"]["extra"].split()
    test = [s for s in lavapipe["steps"] if "test-lavapipe.sh" in str(s.get("run", ""))][0]
    assert test["env"]["GGML_VK_VISIBLE_DEVICES"] == "0"  # (lavapipe is a processor device: named, else skipped)
    assert "TASLATION_VK_SMALL_N=" in test["run"] and "TASLATION_VK_SHADER_CORES=24" in test["run"]
    script = (FOLDER / "test-lavapipe.sh").read_text("utf-8")
    assert "-b Vulkan0" in script and "not supported" in script and "int dot: 0" in script
    assert "TASlation small-n on (forced)" in script and "TIMED OUT" in script
    assert test["env"]["MMQ"] == "${{ matrix.mmq }}" and "TASlation small-n matmul in use" in script
    # every setting a leg sets is one the patch reads
    extra = " ".join(leg["extra"] for leg in legs.values())
    assert set(re.findall(r"(TASLATION_VK_[A-Z0-9_]+)=", extra)) <= _variables_read()


def test_the_patch_is_lf_ascii_and_changes_the_vulkan_backend_alone():
    data = PATCH.read_bytes()
    assert b"\r" not in data and data.isascii() and data.endswith(b"\n")
    text = _patch_text()
    paths = re.findall(r"(?m)^diff --git a/(\S+) b/\1$", text)
    assert paths and all(p.startswith("ggml/src/ggml-vulkan/") for p in paths)
    assert ".github/engine-vulkan/*.patch text eol=lf" in (ROOT / ".gitattributes").read_text("utf-8")


def test_the_patch_is_for_the_pinned_release_and_scoped_to_gpus_without_matrix_cores():
    pin = json.loads((ROOT / "engine-pin.json").read_text("utf-8"))
    env = dict(re.findall(r"(?m)^  (LLAMA_[A-Z]+): (\S+)$", WORKFLOW.read_text("utf-8")))
    assert set(env) == {"LLAMA_TAG", "LLAMA_COMMIT", "LLAMA_TREE"} and env["LLAMA_TAG"] == pin["tag"]
    # (the same release, commit and tree as TASlation's CUDA build)
    assert env == dict(re.findall(r"(?m)^  (LLAMA_[A-Z]+): (\S+)$", TU11X_WORKFLOW.read_text("utf-8")))
    text = _patch_text()
    head = text.split("\ndiff --git ")[0]
    assert f"llama.cpp {pin['tag']}" in head and env["LLAMA_COMMIT"] in head
    for path in FOLDER.iterdir():  # (no other release named in the trial's files)
        assert set(re.findall(r"\bb(\d{4,6})\b", path.read_text("utf-8"))) <= {pin["tag"][1:]}, path.name
    # on by default for an NVIDIA GPU without matrix cores alone; the variable forces it either way
    assert ("(device->vendor_id == VK_VENDOR_ID_NVIDIA && !device->coopmat_support && !device->coopmat2)"
            in text)
    assert 'getenv("TASLATION_VK_SMALL_N")' in text
    # each place where upstream's decisions are changed asks whether the trial is on
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    for guard in ("if (device->tas_small_n) {",  # the mat-vec column limit
                  "if (!device->tas_small_n || device->tas_narrow_n == 0 || is_id || configs.empty()) {",
                  "if (device->tas_small_n && device->tas_mmvq_rows != 0 && i + 1 >= device->tas_mmv_rows_from_cols) {",
                  "const bool tas = ctx->device->tas_small_n;",  # split-k
                  "bool mmvq_q6 = device->vendor_id == VK_VENDOR_ID_INTEL || "
                  "(device->tas_small_n && device->tas_mmvq_q6k);",
                  "const bool pin_sg = pin_subgroup_to_warp || "
                  "(!device->coopmat2 && tc.narrow_n_max != 0 && !tc.tas_unpinned);"):
        assert guard in added, guard
    body = text[text.index("\ndiff --git "):]
    removed = [line[1:].strip() for line in body.splitlines() if line.startswith("-") and not line.startswith("---")]
    assert len(removed) == 6  # (the lines above replace six of upstream's; everything else is added)


def test_the_test_cases_are_added_for_the_lavapipe_job_alone():
    data = TEST_CASES.read_bytes()
    assert b"\r" not in data and data.isascii() and data.endswith(b"\n")
    text = data.decode("ascii")
    assert re.findall(r"(?m)^diff --git a/(\S+) b/\1$", text) == ["tests/test-backend-ops.cpp"]
    body = text[text.index("\ndiff --git "):]
    assert not [line for line in body.splitlines() if line.startswith("-") and not line.startswith("---")]
    for shape in ("GGML_TYPE_Q4_K, GGML_TYPE_Q6_K", "2560", "3072", "10240", "63, 64, 65"):
        assert shape in body, shape
    linux = " ".join(str(s.get("run", "")) for s in _load()["jobs"]["lavapipe"]["steps"])
    assert (linux.index("git apply --check --verbose ../.github/engine-vulkan/test-cases.patch")
            < linux.index("git apply ../.github/engine-vulkan/test-cases.patch"))
    windows = " ".join(str(s.get("run", "")) for s in _load()["jobs"]["windows"]["steps"])
    assert "test-cases" not in windows and "test-cases" not in (FOLDER / "build.ps1").read_text("utf-8")


def test_the_small_n_integer_matmul_runs_only_where_the_trial_is_on():
    text = _patch_text()
    paths = re.findall(r"(?m)^diff --git a/(\S+) b/\1$", text)
    assert "ggml/src/ggml-vulkan/vulkan-shaders/tas_mmq_small.comp" in paths
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    for guard in ("if (!device->tas_small_n || !device->tas_mmq_small || ctx->num_additional_fused_ops != 0) {",
                  "if (device->tas_small_n && device->tas_mmq_small) {",  # its pipelines
                  "} else if (ggml_vk_tas_mmq_small_ok(ctx, src0, src1, dst)) {",
                  "(dot_ok || device->tas_mmq_nodot);"):
        assert guard in added, guard
    # the build without integer dot products asks for no integer dot product at all
    shader = text[text.index("b/ggml/src/ggml-vulkan/vulkan-shaders/tas_mmq_small.comp"):]
    assert "+#ifndef TAS_NO_DOT\n+#extension GL_EXT_integer_dot_product : require\n+#endif" in shader
    for name in ("tas_mmq_small_q4_k", "tas_mmq_small_q6_k", "tas_mmq_small_q4_k_nodot", "tas_mmq_small_q6_k_nodot"):
        assert f'string_to_spv("{name}", "tas_mmq_small.comp"' in text, name


def test_the_readme_gives_the_patch_s_defaults_and_ranges():
    consts = {"mul_mat_vec_max_cols": "8", "1u << 24": "16777216"}
    read = re.findall(r'ggml_vk_tas_env_u32\("(TASLATION_VK_[A-Z0-9_]+)", ([^,]+), ([^,]+), ([^)]+)\)', _patch_text())
    assert {m[0] for m in read} == _variables_read() - {"TASLATION_VK_SMALL_N"}  # (that one is 0 or 1, by device)
    rows = {m[0]: m[1:] for m in re.findall(r"(?m)^\| `(TASLATION_VK_[A-Z0-9_]+)` \| `([^`]+)` \| ([0-9]+)\.\.([0-9]+) \|",
                                             README.read_text("utf-8"))}
    for name, default, lo, hi in read:
        assert rows[name] == tuple(consts.get(v.strip(), v.strip()) for v in (default, lo, hi)), name
    assert rows["TASLATION_VK_MMV_MAX_COLS"][0] == "8"  # (measured better than 4 on a GeForce GTX 1660 Ti)


def test_the_readme_names_every_variable_the_patch_reads_and_no_other():
    read = _variables_read()
    assert {"TASLATION_VK_SMALL_N", "TASLATION_VK_MMV_MAX_COLS", "TASLATION_VK_NARROW_N",
            "TASLATION_VK_SPLIT_K_MAX"} <= read
    readme = README.read_text("utf-8")
    table = set(re.findall(r"(?m)^\| `(TASLATION_VK_[A-Z0-9_]+)` \|", readme))
    assert table == read
    named = set(re.findall(r"TASLATION_VK_[A-Z0-9_]+", readme))
    assert named == read  # (no variable named that the patch does not read)


def test_the_vulkan_sdk_is_upstream_s_version_pinned_by_size_and_sha256():
    sdk = json.loads((FOLDER / "vulkan-sdk.json").read_text("utf-8"))
    assert re.fullmatch(r"\d+\.\d+\.\d+\.\d+", sdk["version"])
    for system in ("windows", "linux"):
        item = sdk[system]
        assert item["url"].startswith(f"https://sdk.lunarg.com/sdk/download/{sdk['version']}/{system}/")
        assert sdk["version"] in item["url"].rsplit("/", 1)[1]
        assert re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) and isinstance(item["bytes"], int) and item["bytes"] > 0
    installer = (FOLDER / "install-vulkan-sdk.ps1").read_text("utf-8")
    assert "Get-FileHash" in installer and "$item.bytes" in installer and "$item.sha256" in installer
    linux = " ".join(str(s.get("run", "")) for s in _load()["jobs"]["lavapipe"]["steps"])
    assert 'item["sha256"]' in linux and 'item["bytes"]' in linux


def test_the_trial_s_files_are_ascii():
    for path in [WORKFLOW, *FOLDER.iterdir()]:
        assert path.read_bytes().isascii(), path.name
