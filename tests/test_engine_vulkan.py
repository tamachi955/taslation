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
    assert set(jobs) == {"windows", "windows-tests", "windows-cuda-tests", "lavapipe"}
    windows = jobs["windows"]
    assert windows["runs-on"] == "windows-2025"  # (as upstream's release builds win-vulkan-x64)
    artifacts = [s for s in windows["steps"] if s.get("uses", "").startswith("actions/upload-artifact@")]
    names = [s["with"]["name"] for s in artifacts]
    assert names == ["taslation-ggml-vulkan-${{ env.LLAMA_TAG }}-small-n", "engine-vulkan-windows-logs"]
    runs = " ".join(str(s.get("run", "")) for s in windows["steps"])
    assert "install-vulkan-sdk.ps1" in runs and "build.ps1" in runs and "pack.py" in runs
    pack = (FOLDER / "pack.py").read_text("utf-8")
    assert 'PATCHED = "ggml-vulkan.dll"' in pack and "compare.stands_in" in pack and "BUILD-INFO.txt" in pack
    # (the CUDA build of the tests takes about an hour, as engine-tu11x.yml's; since the pinned release the others build Shaderc too)
    for name, job in jobs.items():
        assert job["timeout-minutes"] <= (180 if name == "windows-cuda-tests" else 90), name


def test_test_backend_ops_for_a_real_gpu_is_a_separate_artifact():
    jobs = _load()["jobs"]
    tests = jobs["windows-tests"]
    assert tests["runs-on"] == "windows-2025" and tests["env"]["WORK"] != jobs["windows"]["env"]["WORK"]
    runs = " ".join(str(s.get("run", "")) for s in tests["steps"])
    assert "install-vulkan-sdk.ps1" in runs and "-TestBackendOps" in runs and "pack.py" not in runs
    for name in ("test-backend-ops.exe", "test-tas-decode.exe", "ggml.dll", "ggml-base.dll", "ggml-vulkan.dll",
                 "llama.dll", "ggml-cpu*.dll", "TEST-BUILD-INFO.txt", "LICENSE-llama.cpp.txt", "test-cases.patch"):
        assert name in runs, name
    artifacts = [s for s in tests["steps"] if s.get("uses", "").startswith("actions/upload-artifact@")]
    assert [s["with"]["name"] for s in artifacts] == [
        "taslation-test-backend-ops-${{ env.LLAMA_TAG }}-small-n", "engine-vulkan-windows-tests-logs"]
    # the engine's artifact stays the one DLL of the build without tests
    windows = " ".join(str(s.get("run", "")) for s in jobs["windows"]["steps"])
    assert "-TestBackendOps" not in windows and "test-backend-ops" not in windows
    build = (FOLDER / "build.ps1").read_text("utf-8")
    assert "[switch] $TestBackendOps" in build and "'-DLLAMA_BUILD_TESTS=OFF'" in build
    assert "'-DLLAMA_BUILD_TESTS=ON'" in build and "'-DGGML_BACKEND_DL=OFF'" in build
    cases = build[build.index("if ($TestBackendOps) {"):]
    assert cases.index("apply --check --verbose $cases") < cases.index("apply --verbose $cases")
    # the README says how to run it and what passing looks like
    readme = README.read_text("utf-8")
    assert "test-backend-ops.exe test -o MUL_MAT -b Vulkan0" in readme and "2/2 backends passed" in readme
    assert "$targets = @('test-backend-ops', 'test-tas-decode')" in build and "--target @targets" in build
    # and how to check the graph replay with the real model: the logits of replay off and on the same to the bit
    flat = " ".join(readme.split())
    for text in ("TASLATION_VK_GRAPH_REPLAY = '0'", "TASLATION_VK_GRAPH_REPLAY = '1'",
                 "(Get-FileHash replay-off.bin).Hash -eq (Get-FileHash replay-on.bin).Hash",
                 "TASlation graph replay: N of M graphs replayed"):
        assert text in flat, text


def test_test_backend_ops_with_the_cuda_backend_is_a_separate_artifact():
    jobs = _load()["jobs"]
    cuda = jobs["windows-cuda-tests"]
    # (as engine-tu11x.yml builds TASlation's ggml-cuda.dll: the same runner, the same CUDA parts)
    yaml = pytest.importorskip("yaml")
    tu11x = yaml.safe_load(TU11X_WORKFLOW.read_text("utf-8"))["jobs"]["build"]
    assert cuda["runs-on"] == tu11x["runs-on"] == "windows-2022"
    assert cuda["env"]["CUDA_ROOT"] == tu11x["env"]["CUDA_ROOT"]
    assert len({cuda["env"]["WORK"], jobs["windows"]["env"]["WORK"], jobs["windows-tests"]["env"]["WORK"]}) == 3
    runs = " ".join(str(s.get("run", "")) for s in cuda["steps"])
    assert '.github/engine-tu11x/install-cuda.ps1 -Root "$env:CUDA_ROOT"' in runs
    assert "build-cuda-tests.ps1" in runs and "install-vulkan-sdk.ps1" not in runs and "pack.py" not in runs
    for name in ("test-backend-ops.exe", "test-tas-decode.exe", "ggml.dll", "ggml-base.dll", "ggml-cuda.dll",
                 "llama.dll", "ggml-cpu*.dll", "TEST-BUILD-INFO.txt", "LICENSE-llama.cpp.txt", "tu11x.patch",
                 "test-cases.patch", "import pe", "imports"):
        assert name in runs, name
    artifacts = [s for s in cuda["steps"] if s.get("uses", "").startswith("actions/upload-artifact@")]
    assert [s["with"]["name"] for s in artifacts] == [
        "taslation-test-backend-ops-${{ env.LLAMA_TAG }}-cuda-tu11x", "engine-vulkan-windows-cuda-tests-logs"]
    build = (FOLDER / "build-cuda-tests.ps1").read_text("utf-8")
    assert "..\\engine-tu11x\\tu11x.patch" in build and "'test-cases.patch'" in build
    assert build.index("apply --check --verbose $patch") < build.index("apply --verbose $patch")
    # a CUDA patch for another release fails this job with a line that says so (the other jobs do not use it)
    check = build[build.index("apply --check --verbose $patch"):build.index("apply --verbose $patch")]
    assert '"::error::$what"' in check and "throw $what" in check and "it has to be raised with the trial" in check
    assert not [n for n, job in jobs.items() if "needs" in job]
    for option in ("'-DCMAKE_CUDA_ARCHITECTURES=75'", "'-DGGML_CUDA=ON'", "'-DGGML_BACKEND_DL=OFF'",
                   "'-DBUILD_SHARED_LIBS=ON'", "'-DLLAMA_BUILD_TESTS=ON'", "'Ninja Multi-Config'"):
        assert option in build, option
    assert "$targets = @('test-backend-ops', 'test-tas-decode')" in build and "rev-parse" in build
    assert "Using CMAKE_CUDA_ARCHITECTURES=(\\S*)" in build
    # the README says how to time the same ops on both backends, with the CUDA runtime from the engine folder
    flat = " ".join(README.read_text("utf-8").split())
    tag = json.loads((ROOT / "engine-pin.json").read_text("utf-8"))["tag"]
    for text in (f"taslation-test-backend-ops-{tag}-cuda-tu11x", "perf -b $Backend -o $op -p $cases[$op]",
                 "Invoke-TasPerf $cuda 'CUDA0'", "Invoke-TasPerf $vk 'Vulkan0'", "-Filter 'cudart64_*.dll'",
                 "$env:PATH = \"$cuda;$engine;$path\"", "us/run"):
        assert text in flat, text
    # and test-cases.patch has the perf cases of one generated token
    cases = TEST_CASES.read_bytes().decode("ascii")
    for shape in ("GGML_TYPE_Q4_K, GGML_TYPE_F32, 20480, n, 2560", "GGML_TYPE_Q6_K, GGML_TYPE_F32, 107520, 1, 2560",
                  "for (int n : {1, 16, 32, 64})", "test_flash_attn_ext(128, 128, 4, {6, 1}, 768, 1",
                  "GGML_TYPE_Q8_0, GGML_TYPE_Q8_0", "GGML_ROPE_TYPE_NEOX", "GGML_GLU_OP_SWIGLU, GGML_TYPE_F32, {20480, 1, 1, 1}",
                  "test_set_rows(GGML_TYPE_F32, GGML_TYPE_Q8_0, GGML_TYPE_I64, {512, 8192, 1, 1}"):
        assert shape in cases, shape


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
    assert set(legs) == {"forced", "forced-other-types", "forced-mul-mat-id", "forced-extremes", "forced-nodot",
                         "forced-nodot-bm32", "forced-nodot-bm128", "forced-nodot-streamk",
                         "forced-nodot-precompile", "forced-fa", "forced-mmq-off",
                         "forced-f16", "forced-add",
                         "forced-add-rows8", "forced-add-mmvq", "forced-mmvq-w1", "forced-epilogue", "replay",
                         "replay-mmvq", "default"}
    assert all(set(leg) == {"leg", "ops", "small_n", "f16_off", "params", "extra", "mmq", "mmv", "mmvc", "fa",
                            "fa_params", "e2e", "minutes"} for leg in legs.values())
    # the forced legs with the trial's defaults cover all of MUL_MAT (the types in two legs, the second the
    # complement of the first) and all of MUL_MAT_ID
    assert legs["forced"]["ops"] == "MUL_MAT" and legs["forced-other-types"]["ops"] == "MUL_MAT"
    types = re.fullmatch(r"type_a=\((.+)\),", legs["forced"]["params"]).group(1)
    assert legs["forced-other-types"]["params"] == f"type_a=(?!({types}),)"
    assert legs["forced-mul-mat-id"]["ops"] == "MUL_MAT_ID" and legs["forced-mul-mat-id"]["params"] == ""
    for name in ("forced", "forced-other-types", "forced-mul-mat-id"):
        assert legs[name]["extra"] == ""
    # each op within its leg's minutes, and the leg within the job's time with the build (about 4 minutes)
    assert all(0 < int(legs[n]["minutes"]) * max(1, len(legs[n]["ops"].split())) <= 45 for n in legs)
    assert legs["default"]["small_n"] == "" and all(legs[n]["small_n"] == "1" for n in legs if n != "default")
    assert legs["forced-f16"]["f16_off"] == ""
    # the small-n integer matmul: expected to run with integer dot products, in its build without them, or not
    assert {n: legs[n]["mmq"] for n in legs} == {
        "forced": "dot", "forced-other-types": "dot", "forced-mul-mat-id": "dot", "forced-extremes": "dot",
        "forced-f16": "dot", "forced-nodot": "nodot", "forced-nodot-bm32": "nodot", "forced-nodot-bm128": "nodot",
        "forced-nodot-streamk": "nodot", "forced-nodot-precompile": "nodot", "forced-fa": "off",
        "forced-mmq-off": "off", "forced-add": "off", "forced-add-rows8": "off", "forced-add-mmvq": "off",
        "forced-mmvq-w1": "off", "forced-epilogue": "nodot", "replay": "off", "replay-mmvq": "off", "default": "off"}
    # (mmv: whether the round-4 q4_K matrix-vector product must run; off by default, so set where it must)
    mmv = {n: legs[n]["mmv"] for n in legs}
    assert {n for n in mmv if mmv[n] == "on"} == {"forced-extremes", "forced-nodot-bm32", "forced-add",
                                                  "forced-add-rows8", "replay"}
    assert set(mmv.values()) == {"on", "off"}
    # (mmvc: whether the port of the CUDA backend's one-column product must run, with integer dot products or without)
    mmvc = {n: legs[n]["mmvc"] for n in legs}
    assert {n for n in mmvc if mmvc[n] == "dot"} == {"forced", "forced-f16"}
    assert {n for n in mmvc if mmvc[n] == "nodot"} == {"forced-nodot", "forced-nodot-bm128", "forced-nodot-streamk",
                                                       "forced-nodot-precompile", "forced-add-mmvq", "forced-mmvq-w1", "forced-epilogue",
                                                       "replay-mmvq"}
    assert set(mmvc.values()) == {"dot", "nodot", "off"}
    for name in legs:
        extra = legs[name]["extra"].split()
        if mmv[name] == "on":  # (the round-4 product switched on, the port that would take its cases first off)
            assert {"TASLATION_VK_MMV_Q4K=1", "TASLATION_VK_MMVQ_CUDA=0"} <= set(extra), name
        if mmvc[name] == "nodot":
            assert "TASLATION_VK_MMVQ_CUDA_NODOT=1" in extra, name
        assert not (mmv[name] == "on" and mmvc[name] != "off"), name
    assert {"TASLATION_VK_MMQ_SMALL=0", "TASLATION_VK_MMV_Q4K=0",
            "TASLATION_VK_MMVQ_CUDA=0"} <= set(legs["forced-mmq-off"]["extra"].split())
    # (2 warps of 4 rows, the defaults, in the other legs; 4 warps of 1 row, as CUDA; 1 warp of 2 rows)
    assert {"TASLATION_VK_MMVQ_CUDA_WARPS=4", "TASLATION_VK_MMVQ_CUDA_ROWS=1"} <= set(legs["forced-nodot-bm128"]["extra"].split())
    assert {"TASLATION_VK_MMVQ_CUDA_WARPS=1", "TASLATION_VK_MMVQ_CUDA_ROWS=2"} <= set(legs["forced-mmvq-w1"]["extra"].split())
    assert legs["forced-mmvq-w1"]["params"] == "type_a=(q4_K|q6_K),type_b=f32,m=[0-9]+,n=1,"
    # upstream's generated epilogues after matmuls the trial's shaders take (one column, a few columns), its fused
    # adds, and every case of them (the first op's log says which of the trial's shaders ran)
    epilogue = legs["forced-epilogue"]
    assert epilogue["ops"].split() == ["MUL_MAT_EPILOGUE", "EPILOGUE_ALIAS", "MUL_MAT_ADD", "MUL_MAT_ADD_ADD"]
    assert epilogue["params"] == "" and "GGML_VK_DISABLE_CODEGEN" not in epilogue["extra"]
    assert {"TASLATION_VK_MMVQ_CUDA_NODOT=1", "TASLATION_VK_MMQ_SMALL_NODOT=1"} <= set(epilogue["extra"].split())
    for name in ("forced-add", "forced-add-rows8", "forced-add-mmvq"):
        assert legs[name]["ops"] == "MUL_MAT_ADD MUL_MAT_ADD_ADD" and legs[name]["params"] == ""
    assert {"TASLATION_VK_MMV_Q4K_ROWS=8", "TASLATION_VK_MMV_Q4K_WG=128"} <= set(legs["forced-add-rows8"]["extra"].split())
    assert {"TASLATION_VK_MMV_Q4K_ROWS=1", "TASLATION_VK_MMV_Q4K_WG=32"} <= set(legs["forced-nodot-bm32"]["extra"].split())
    assert [n for n in legs if legs[n]["e2e"]] == ["replay", "replay-mmvq"]
    assert legs["replay"]["ops"] == "" and legs["replay-mmvq"]["ops"] == ""
    for name in ("forced-nodot", "forced-nodot-bm32", "forced-nodot-bm128", "forced-nodot-streamk"):
        assert {"TASLATION_VK_MMQ_SMALL_NODOT=1", "TASLATION_VK_MMQ_SMALL_MIN_N=1",
                "TASLATION_VK_MMQ_SMALL_MAX_N=128"} <= set(legs[name]["extra"].split()), name
    # the defaults (round 7: 128 invocations, q4_K packed, stream-k up to 32 columns) in forced-nodot; 128
    # invocations, q4_K unpacked and split-k by its own rule; 256 invocations with a fixed split-k; stream-k for
    # every n and m with ranges over several tiles (one shader core of 3 workgroups)
    assert not [v for v in legs["forced-nodot"]["extra"].split() if v.startswith("TASLATION_VK_MMQ_SMALL_") and
                v.split("=")[0] not in ("TASLATION_VK_MMQ_SMALL_NODOT", "TASLATION_VK_MMQ_SMALL_MIN_N",
                                        "TASLATION_VK_MMQ_SMALL_MAX_N")]
    assert {"TASLATION_VK_MMQ_SMALL_BM=32", "TASLATION_VK_MMQ_SMALL_STREAM_K=0", "TASLATION_VK_MMQ_SMALL_WG=128",
            "TASLATION_VK_MMQ_SMALL_Q4K_PACKED=0"} <= set(legs["forced-nodot-bm32"]["extra"].split())
    assert {"TASLATION_VK_MMQ_SMALL_BM=128", "TASLATION_VK_MMQ_SMALL_SPLIT_K=3",
            "TASLATION_VK_MMQ_SMALL_WG=256"} <= set(legs["forced-nodot-bm128"]["extra"].split())
    assert {"TASLATION_VK_SHADER_CORES=1", "TASLATION_VK_MMQ_SMALL_WG_PER_SM=3", "TASLATION_VK_MMQ_SMALL_WG=128",
            "TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_N=128",
            "TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_M=0"} <= set(legs["forced-nodot-streamk"]["extra"].split())
    # round 7: the precompile in one leg alone (lavapipe compiles slowly), with the trial's defaults, on the cases
    # the trial takes (n = 1 to 128, no case above it, which upstream's tiles take), and nothing compiled after it
    precompile = legs["forced-nodot-precompile"]
    assert precompile["ops"] == "MUL_MAT"
    # (round 8: with the first graph waiting for it, as in round 7, so that a pipeline the list lacks is compiled
    # after it and fails the leg; without the wait a graph could compile it while the workers still run)
    assert set(precompile["extra"].split()) == {"TASLATION_VK_PRECOMPILE=1", "TASLATION_VK_PRECOMPILE_THREADS=2",
                                                "TASLATION_VK_PRECOMPILE_WAIT=1",
                                                "TASLATION_VK_MMQ_SMALL_NODOT=1", "TASLATION_VK_MMVQ_CUDA_NODOT=1"}
    selected = re.compile(precompile["params"])
    case = "type_a=q4_K,type_b=f32,m={},n={},k={},bs=[1,1],nr=[1,1],per=[0,1,2,3],k_v=0,o=1,src_overlap=0"
    assert all(selected.search(case.format(m, n, k)) for m in (70, 100, 257, 2560, 6170) for n in (1, 5, 32, 64, 128)
               for k in (2560, 3072, 10240))
    assert not selected.search(case.format(100, 129, 2560)) and not selected.search(case.format(16, 1, 256))
    assert not selected.search(case.replace("per=[0,1,2,3]", "per=[0,2,1,3]").format(100, 5, 2560))
    assert all("TASLATION_VK_PRECOMPILE=" not in legs[n]["extra"] for n in legs if n != "forced-nodot-precompile")
    assert "TASLATION_VK_MMQ_SMALL=0" in legs["forced-mmq-off"]["extra"].split()
    assert "TASLATION_VK_MMQ_SMALL_MIN_N=1" in legs["forced-extremes"]["extra"].split()
    test = [s for s in lavapipe["steps"] if "test-lavapipe.sh" in str(s.get("run", ""))][0]
    assert test["env"]["GGML_VK_VISIBLE_DEVICES"] == "0"  # (lavapipe is a processor device: named, else skipped)
    assert "TASLATION_VK_SMALL_N=" in test["run"] and "TASLATION_VK_SHADER_CORES=24" in test["run"]
    script = (FOLDER / "test-lavapipe.sh").read_text("utf-8")
    assert "-b Vulkan0" in script and "not supported" in script and "int dot: 0" in script
    assert "TASlation small-n on (forced)" in script and "TIMED OUT" in script
    assert test["env"]["MMQ"] == "${{ matrix.mmq }}" and "TASlation small-n matmul in use" in script
    # the stream-k decomposition must run where it is on and not split by a fixed split-k, and not run elsewhere
    assert "TASlation small-n matmul stream-k in use" in script
    assert '"${TASLATION_VK_MMQ_SMALL_STREAM_K:-1}" != "0" ] && [ "${TASLATION_VK_MMQ_SMALL_SPLIT_K:-0}" = "0" ]' in script
    # (the shader core count a leg sets is exported after the job's 24)
    assert test["run"].index("TASLATION_VK_SHADER_CORES=24") < test["run"].index('for setting in $EXTRA; do export "$setting"; done')
    assert test["env"]["OP_MINUTES"] == "${{ matrix.minutes }}"
    assert test["env"]["MMV"] == "${{ matrix.mmv }}" and "TASlation q4_K mat-vec in use" in script
    assert test["env"]["MMVC"] == "${{ matrix.mmvc }}" and "TASlation n=1 MMVQ in use" in script
    replay = (FOLDER / "test-replay.sh").read_text("utf-8")
    assert "TASlation n=1 MMVQ in use" in replay and '"${MMV:-}" = "on"' in replay
    assert test["env"]["E2E"] == "${{ matrix.e2e }}" and "test-replay.sh" in test["run"]
    # a leg fails by an error line of the job's log; lavapipe without integer dot products is only a warning
    assert script.count("status=1") == 3 and "::error::" in script
    # the precompile off unless a leg sets it; where set, its line and nothing compiled after it; else neither line
    assert 'export TASLATION_VK_PRECOMPILE="${TASLATION_VK_PRECOMPILE:-0}"' in script
    assert "TASlation precompile: [0-9]+ pipelines in" in script
    assert "precompile: 0 pipelines compiled after it" in script and "compiled after the precompile: " in script
    # (a count of them fails the leg only where the first graph waited for the precompile)
    late = script[script.index('late=$(grep -E "$pc_late" "$log" | tail -n 1)'):]
    assert late.index('[ "${TASLATION_VK_PRECOMPILE_WAIT:-0}" != "1" ]') < late.index("fail \"${op}: pipelines were compiled after the precompile")
    # failed cases are counted also from "Failing tests:" (a FAIL line can be broken by another worker's message)
    assert "/^Failing tests:$/" in script and "grep -cE '[A-Z_0-9]+\\(.*\\): .*FAIL$'" in script
    nodot = script[script.index("if [ \"$MMQ\" = \"dot\" ] && grep -q 'TASlation small-n matmul off (no signed"):]
    assert nodot.index("::warning::") < nodot.index("else")
    nodot = script[script.index("elif [ \"$MMVC\" = \"dot\" ] && grep -q 'TASlation n=1 MMVQ off (no signed"):]
    assert nodot.index("::warning::") < nodot.index("else")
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
                  "if (!ctx->device->tas_small_n) {",  # the trial's own path of a matrix product
                  "if (!device->tas_small_n || device->tas_narrow_n == 0 || is_id || configs.empty()) {",
                  "if (device->tas_small_n && device->tas_mmvq_rows != 0 && i + 1 >= device->tas_mmv_rows_from_cols) {",
                  "const bool tas = ctx->device->tas_small_n;",  # split-k
                  "bool mmvq_q6 = device->vendor_id == VK_VENDOR_ID_INTEL || "
                  "(device->tas_small_n && device->tas_mmvq_q6k);",
                  "const bool pin_sg = pin_subgroup_to_warp || "
                  "(!device->coopmat2 && tc.narrow_n_max != 0 && required_subgroup_size == 0 && !tc.tas_unpinned);"):
        assert guard in added, guard
    body = text[text.index("\ndiff --git "):]
    removed = [line[1:].strip() for line in body.splitlines() if line.startswith("-") and not line.startswith("---")]
    # (the lines above replace six of upstream's, the n = 1 k limit of NVIDIA a seventh, the begin of a context's
    # command buffer (which a graph to be replayed records without the one-time flag) an eighth, and upstream's
    # choice of a matrix product's path is renamed, a ninth, to be called by the trial's ggml_vk_mul_mat_path;
    # round 10: flash attention's dequantization of the cache from a setting's tokens, a tenth, and its parts along
    # KV rounded up where the trial splits, an eleventh; everything else is added)
    assert len(removed) == 11
    assert ("const bool use_dequant_kv = (dequant_cache || (((k_quant && v_quant) || kv_raw_strided) && neq1 >= dequant_min_n)) &&"
            in added)
    assert ("split_kv = ROUNDUP_POW2(std::max(1u, one_wave || tas_fa ? CEIL_DIV(KV, split_k) : KV / split_k), alignment);"
            in added)
    assert ("const int64_t dequant_min_n = ctx->device->tas_small_n && ctx->device->tas_fa ? "
            "(int64_t)ctx->device->tas_fa_dequant_min_n : 64;") in added
    assert ("vk_mul_mat_path ggml_vk_mul_mat_path(const ggml_backend_vk_context * ctx, const ggml_tensor * dst) {"
            in removed)
    assert "if (k <= (device->tas_small_n ? device->tas_mmvq_min_k : 4096u)) {" in added
    assert "subctx->seqs.push_back({ ggml_vk_begin_submission(device, *subctx->p, !tas_vk_reusable_cmd) });" in added


def test_the_test_cases_are_added_for_the_lavapipe_job_alone():
    data = TEST_CASES.read_bytes()
    assert b"\r" not in data and data.isascii() and data.endswith(b"\n")
    text = data.decode("ascii")
    assert re.findall(r"(?m)^diff --git a/(\S+) b/\1$", text) == [
        "tests/CMakeLists.txt", "tests/test-backend-ops.cpp", "tests/test-tas-decode.cpp"]
    body = text[text.index("\ndiff --git "):]
    assert not [line for line in body.splitlines() if line.startswith("-") and not line.startswith("---")]
    for shape in ("GGML_TYPE_Q4_K, GGML_TYPE_Q6_K", "2560", "3072", "10240", "63, 64, 65", "127, 128, 129",
                  "for (int n : {1, 5, 13, 32, 64, 128})", "new test_mul_mat_add(GGML_TYPE_Q4_K, 1000, 1, 1024, mode)",
                  "for (int n : {2, 16, 33, 64})", "test_mul_mat(type_a, GGML_TYPE_F32, 6170, n, 2560",
                  "test_mul_mat(type_a, GGML_TYPE_F32, 2560, n, 10240", "for (int n : {1, 16, 32, 64})",
                  "struct test_tas_mul_mat_add_add : public test_case", "+llama_build(test-tas-decode.cpp)"):
        assert shape in body, shape
    # the end-to-end decode writes the logits of every step and has a CPU-only run for comparison
    decode = body[body.index("b/tests/test-tas-decode.cpp"):]
    for text in ("llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch.get())", "llama_get_logits_ith(ctx, n - 1)",
                 "--cpu", "fwrite(logits.data()"):
        assert text in decode, text
    linux = " ".join(str(s.get("run", "")) for s in _load()["jobs"]["lavapipe"]["steps"])
    assert (linux.index("git apply --check --verbose ../.github/engine-vulkan/test-cases.patch")
            < linux.index("git apply ../.github/engine-vulkan/test-cases.patch"))
    # in the build of the engine's DLL only under -TestBackendOps, which its job does not give
    windows = " ".join(str(s.get("run", "")) for s in _load()["jobs"]["windows"]["steps"])
    assert "test-cases" not in windows and "-TestBackendOps" not in windows
    build = (FOLDER / "build.ps1").read_text("utf-8")
    assert build.index("if ($TestBackendOps) {") < build.index("$cases = Join-Path $PSScriptRoot 'test-cases.patch'")


def test_the_small_n_integer_matmul_runs_only_where_the_trial_is_on():
    text = _patch_text()
    paths = re.findall(r"(?m)^diff --git a/(\S+) b/\1$", text)
    assert "ggml/src/ggml-vulkan/vulkan-shaders/tas_mmq_small.comp" in paths
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    for guard in ("if (!device->tas_small_n || !device->tas_mmq_small || n_fused != 0) {",
                  "if (device->tas_small_n && device->tas_mmq_small) {",  # its pipelines
                  "} else if (ctx->epilogue == nullptr && ggml_vk_tas_mmq_small_ok(ctx, src0, src1, dst, n_fused)) {",
                  "(dot_ok || device->tas_mmq_nodot);"):
        assert guard in added, guard
    # the build without integer dot products asks for no integer dot product at all
    shader = text[text.index("b/ggml/src/ggml-vulkan/vulkan-shaders/tas_mmq_small.comp"):]
    assert "+#ifndef TAS_NO_DOT\n+#extension GL_EXT_integer_dot_product : require\n+#endif" in shader
    assert 'string_to_spv(name, "tas_mmq_small.comp", defines);' in text
    assert 'string_to_spv(name + "_nodot", "tas_mmq_small.comp", defines);' in text
    # every module the generator makes (type, BM, BN, 128 or 256 invocations, q4_K packed, with or without integer
    # dot products) is in the tables the backend picks them from, by the same names
    assert 'const std::string name = "tas_mmq_small_" + tname + "_bm" + std::to_string(bm) + "_bn" + std::to_string(bn) +' in added
    assert '(wg == 256 ? "_wg256" : "") + (pk ? "_pk" : "");' in added
    assert 'declare_table(field, "tas_mmq_small", "[2][2][3][4][2][2]");' in added
    assert ('src << "tas_mmq_small_" << tname << "_bm" << bm << "_bn" << bn << wg << (tname == "q4_k" ? pk : "")'
            in added)
    assert ("tas_mmq_small_len[t][nd][bm_idx][i][wg_idx][pk ? 1 : 0], tas_mmq_small_data[t][nd][bm_idx][i][wg_idx][pk ? 1 : 0],"
            in added)
    assert not re.findall(r"\btas_mmq_small_q[46]_k_bm\d+_bn\d+\w*_(?:data|len)\b", text)
    # the stream-k fixup, its own shader, made where the small-n integer matmul is
    assert "ggml/src/ggml-vulkan/vulkan-shaders/tas_mmq_fixup.comp" in paths
    assert 'string_to_spv("tas_mmq_fixup", "tas_mmq_fixup.comp", {});' in added
    assert ('ggml_vk_create_pipeline2(device, device->tas_mmq_fixup_pl, "tas_mmq_fixup", tas_mmq_fixup_len, tas_mmq_fixup_data,'
            in added)
    # the tile sizes are compile-time constants that fill the workgroup's 128 or 256 invocations
    assert "#if RT * CT != BLOCK_SIZE" in shader and "#define BLOCK_SIZE TAS_WG" in shader


def test_the_q4_k_matrix_vector_product_runs_only_where_the_trial_is_on():
    text = _patch_text()
    paths = re.findall(r"(?m)^diff --git a/(\S+) b/\1$", text)
    assert "ggml/src/ggml-vulkan/vulkan-shaders/tas_mmv_q4k.comp" in paths
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    for guard in ("if (!device->tas_small_n || !device->tas_mmv_q4k || n_fused > 2) {",
                  "if (device->tas_small_n && device->tas_mmv_q4k) {",  # its pipelines
                  "} else if (ctx->epilogue == nullptr && ggml_vk_tas_mmv_q4k_ok(ctx, nodes, n_fused)) {",
                  # a fused chain of anything but ADDs, and an output written over the column, keep upstream's path
                  "if (add->op != GGML_OP_ADD) {",
                  "if (ggml_vk_tas_overlap(out, src1)) {",
                  # and where the trial is on, such an ADD is not fused into upstream's matrix-vector shaders either
                  "ggml_vk_tas_overlap(cgraph->nodes[node_idx + ops.size() - 1], mul->src[1])) {"):
        assert guard in added, guard
    # after the port of the CUDA backend's one-column product, before the small-n integer matmul and upstream's
    # matrix-vector path
    route = text.index("} else if (ctx->epilogue == nullptr && ggml_vk_tas_mmv_q4k_ok(ctx, nodes, n_fused)) {")
    assert text.index("if (ctx->epilogue == nullptr && ggml_vk_tas_mmvq_cuda_ok(ctx, nodes, n_fused)) {") < route
    assert route < text.index("} else if (ctx->epilogue == nullptr && ggml_vk_tas_mmq_small_ok(ctx, src0, src1, dst, n_fused)) {", route)
    # one module for each row count, every one named by the backend
    made = {f"tas_mmv_q4k_r{r}" for r in (1, 2, 4, 8)}
    assert 'string_to_spv("tas_mmv_q4k_r" + std::to_string(r), "tas_mmv_q4k.comp"' in text
    assert set(re.findall(r"\b(tas_mmv_q4k_r\d)_data\b", text)) == made
    assert set(re.findall(r"\b(tas_mmv_q4k_r\d)_len\b", text)) == made
    # f32 activations: no integer dot product, no 16-bit storage needed
    shader = text[text.index("b/ggml/src/ggml-vulkan/vulkan-shaders/tas_mmv_q4k.comp"):]
    shader = shader[:shader.find("\ndiff --git ") if "\ndiff --git " in shader else len(shader)]
    assert "GL_EXT_integer_dot_product" not in shader and "GL_EXT_shader_16bit_storage" not in shader
    # windows.h makes MemoryBarrier (and min, max, near, far, small) macros: no added code names such a type
    code = [line.split("//")[0] for line in added]
    assert not [line for line in code if re.search(r"\bvk::MemoryBarrier\b|\bMemoryBarrier\s*[({]", line)]
    assert not [line for line in code if re.search(r"(?<![\w:.])(near|far|small)\b\s*[=;,)]", line)]


def test_the_port_of_the_cuda_one_column_product_runs_only_where_the_trial_is_on():
    text = _patch_text()
    paths = re.findall(r"(?m)^diff --git a/(\S+) b/\1$", text)
    assert "ggml/src/ggml-vulkan/vulkan-shaders/tas_mmvq_cuda.comp" in paths
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    for guard in ("if (!device->tas_small_n || !device->tas_mmvq_cuda || n_fused > 2) {",
                  "if (device->tas_small_n && device->tas_mmvq_cuda) {",  # its pipelines
                  "if (ctx->epilogue == nullptr && ggml_vk_tas_mmvq_cuda_ok(ctx, nodes, n_fused)) {",
                  "mmvq_cuda_dot_ok && device->subgroup_arithmetic;",
                  "if (add->op != GGML_OP_ADD) {"):
        assert guard in added, guard
    # on by default where the trial is on, the round-4 q4_K product off by default
    assert 'device->tas_mmvq_cuda          = ggml_vk_tas_env_u32("TASLATION_VK_MMVQ_CUDA", 1, 0, 1) != 0 &&' in added
    assert 'device->tas_mmv_q4k            = ggml_vk_tas_env_u32("TASLATION_VK_MMV_Q4K", 0, 0, 1) != 0;' in added
    # before every other one-column path of the trial and upstream's matrix-vector path
    route = text.index("if (ctx->epilogue == nullptr && ggml_vk_tas_mmvq_cuda_ok(ctx, nodes, n_fused)) {")
    assert route < text.index("} else if (ctx->epilogue == nullptr && ggml_vk_tas_mmq_small_ok(ctx, src0, src1, dst, n_fused)) {", route)
    # 4 rows a workgroup by default (measured on a GTX 1660 Ti; CUDA takes 1)
    assert 'uint32_t mc_rows               = ggml_vk_tas_env_u32("TASLATION_VK_MMVQ_CUDA_ROWS", 4, 1, 4);' in "\n".join(added)
    # the column quantized by upstream's shader into upstream's buffer, with upstream's cache of it
    body = text[text.index("+static void ggml_vk_tas_mul_mat_vec_cuda("):]
    body = body[:body.index("\n+}\n")]
    for line in ("ggml_vk_quantize_q8_1(ctx, subctx, d_Qy, d_Y, k);", "ctx->prealloc_y_last_tensor_used = src1;",
                 "ctx->prealloc_y_need_sync = true;", "if (ctx->prealloc_y_need_sync) {"):
        assert line in body, line
    # CUDA's small_k rule on Turing: fewer super-blocks a row than the workgroup takes in a step (2 a warp)
    assert "const uint32_t s_idx = warps > 1 && k / 256 < 2 * warps ? 1 : 0;" in body
    # subgroups of 32 asked for where the device allows it
    assert "device->subgroup_size_control && device->subgroup_min_size <= 32 && 32 <= device->subgroup_max_size" in text
    # every module the generator makes is one the backend names, and the other way round
    made = {f"tas_mmvq_cuda_{t}{s}" for t in ("q4_k", "q6_k") for s in ("", "_nodot")}
    assert set(re.findall(r"\b(tas_mmvq_cuda_q[46]_k(?:_nodot)?)_data\b", text)) == made
    assert set(re.findall(r"\b(tas_mmvq_cuda_q[46]_k(?:_nodot)?)_len\b", text)) == made
    assert 'string_to_spv("tas_mmvq_cuda_" + tname, "tas_mmvq_cuda.comp", defines);' in text
    assert 'string_to_spv("tas_mmvq_cuda_" + tname + "_nodot", "tas_mmvq_cuda.comp", defines);' in text
    # the shader: CUDA's arithmetic (16 invocations a super-block, two words each, the dot products), its loads
    shader = text[text.index("b/ggml/src/ggml-vulkan/vulkan-shaders/tas_mmvq_cuda.comp"):]
    shader = shader[:shader.find("\ndiff --git ") if "\ndiff --git " in shader else len(shader)]
    assert "+#ifndef TAS_NO_DOT\n+#extension GL_EXT_integer_dot_product : require\n+#endif" in shader
    for line in ("#define TAS_TPB 16", "const uint iqs = 2 * (tid % TAS_TPB);",
                 "for (uint kbx = tid / TAS_TPB; kbx < nb; kbx += blocks_per_iter) {",
                 "const uint bq8_offset = 2 * ((iqs / 2) / 4);",  # q4_K
                 "const uint bq8_offset = 4 * (iqs / 16) + (iqs % 16) / 8;",  # q6_K
                 "const uint scale_offset = 8 * (iqs / 16) + (iqs % 16) / 4;",
                 "const uint vh_shift = 2 * ((iqs % 16) / 8);",
                 "tas_dot(int(0xE0E0E0E0u), u[2 * i + 0]);", "tas_dot(0x01010101, u[2 * i + 1])",
                 "tmp[r] = subgroupAdd(tmp[r]);", "data_a_packed128[ib].q4k[0];", "data_a_packed16[ib].ql[q0 + 0]",
                 "return dotPacked4x8EXT(a, b);"):
        assert line in shader, line


def test_the_trial_s_matmuls_are_never_the_anchor_of_a_generated_epilogue():
    # Since the pinned release upstream fuses the ops after a matrix-vector product into it (ggml-vulkan-codegen.cpp), where
    # ggml_vk_mul_mat_path says VK_MUL_MAT_VEC. The trial's shaders have no store hook: a matmul one of them takes
    # gets a path of its own, decided by the node alone, so it is never an epilogue's anchor.
    text = _patch_text()
    paths = re.findall(r"(?m)^diff --git a/(\S+) b/\1$", text)
    assert "ggml/src/ggml-vulkan/ggml-vulkan-codegen.cpp" not in paths  # (upstream's anchor rule is unchanged)
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    assert any(line.startswith("VK_MUL_MAT_TAS,") for line in added)
    wrapper = text[text.index("+vk_mul_mat_path ggml_vk_mul_mat_path("):]
    wrapper = wrapper[:wrapper.index("\n+}\n")]
    assert "const vk_mul_mat_path path = ggml_vk_tas_mul_mat_path_upstream(ctx, dst);" in wrapper
    assert "if ((path == VK_MUL_MAT_VEC || path == VK_MUL_MAT_MAT) && ggml_vk_tas_takes_mul_mat(ctx, dst)) {" in wrapper
    takes = text[text.index("+static bool ggml_vk_tas_takes_mul_mat("):]
    takes = takes[:takes.index("\n+}\n")]
    assert "ggml_vk_tas_mmvq_cuda_ok(ctx, nodes, 0)" in takes and "ggml_vk_tas_mmq_small_ok(ctx, dst->src[0], dst->src[1], dst, 0)" in takes
    assert "ctx->num_additional_fused_ops" not in takes and "cgraph" not in takes  # (the node alone)
    # at dispatch: never with an epilogue, and what the trial's shaders refuse goes back to upstream's path
    case = text[text.index("+        case VK_MUL_MAT_TAS: {"):]
    case = case[:case.index("+            break;")]
    assert case.count("ctx->epilogue == nullptr && ggml_vk_tas_") == 3
    assert "} else if (ggml_vk_tas_mul_mat_path_upstream(ctx, dst) == VK_MUL_MAT_VEC) {" in case
    assert "folded = ggml_vk_mul_mat_q_f16(ctx, subctx, src0, src1, dst, false);" in case
    # a weight scale (FP8, NVFP4) keeps upstream's paths
    for name in ("mmq_small", "mmv_q4k", "mmvq_cuda"):
        body = text[text.index(f"+static bool ggml_vk_tas_{name}_ok("):]
        body = body[:body.index("\n+}\n")]
        assert "dst->src[2] != nullptr" in body, name
    # the test cases: the ops of the epilogues after the trial's q4_K and q6_K matmuls, and a leg that runs them
    cases = TEST_CASES.read_bytes().decode("ascii")
    assert "new test_mul_mat_epilogue(type_a, 96, n, 2560, ops)" in cases and "for (int64_t n : {1, 5, 8})" in cases
    for chain in ('{"add", "add"}', '{"mul"}', '{"scale"}', '{"swiglu"}', '{"geglu", "add"}', '{"set_rows"}'):
        assert chain in cases, chain
    legs = {leg["leg"]: leg for leg in _load()["jobs"]["lavapipe"]["strategy"]["matrix"]["include"]}
    assert "MUL_MAT_EPILOGUE" in legs["forced-epilogue"]["ops"].split()


def test_the_trial_s_shaders_are_built_at_run_time_as_upstream_s():
    # The pinned release keeps the shaders as GLSL recipes in the DLL and compiles them with its own Shaderc when first used:
    # no glslc, no compile-time switch for integer dot products any more
    text = _patch_text()
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    assert not [line for line in added if "GGML_VULKAN_INTEGER_DOT_GLSLC_SUPPORT" in line or "GLSLC" in line]
    for line in ("const char * spv_data[2] = { tas_mmvq_cuda_q4_k_nodot_data, tas_mmvq_cuda_q6_k_nodot_data };",
                 "size_t spv_len[2] = { tas_mmvq_cuda_q4_k_nodot_len, tas_mmvq_cuda_q6_k_nodot_len };",
                 "const bool dot_ok = device->integer_dot_product && device->integer_dot_signed;"):
        assert line in added, line
    build = (FOLDER / "build.ps1").read_text("utf-8")
    assert "glslc" not in build.replace("the SDK's glslc", "") and "shaderc\\sources.json" in build
    installer = (FOLDER / "install-vulkan-sdk.ps1").read_text("utf-8")
    assert "glslc" not in installer and "vulkan-1.lib" in installer
    linux = " ".join(str(s.get("run", "")) for s in _load()["jobs"]["lavapipe"]["steps"])
    assert "glslc" not in linux and "cmake/shaderc/sources.json" in linux


def test_the_pipelines_are_compiled_ahead_only_where_the_trial_is_on_and_graphs_run_meanwhile():
    text = _patch_text()
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    # started once a device, where the trial is on and TASLATION_VK_PRECOMPILE is not 0, with the device's first
    # buffer (while the weights load) and with a backend
    assert "if (!d->tas_small_n || !d->tas_precompile || d->tas_pc_started.exchange(true)) {" in added
    assert added.count("ggml_vk_tas_precompile_start(ctx->device);  // (TASlation small-n trial: while the weights load)") == 1
    assert added.count("ggml_vk_tas_precompile_start(ctx->device);  // (TASlation small-n trial)") == 1
    assert 'device->tas_precompile         = ggml_vk_tas_env_u32("TASLATION_VK_PRECOMPILE", 1, 0, 1) != 0;' in added
    # through upstream's own entry point (which compiles outside its lock), on worker threads
    assert "ggml_vk_load_shaders(device, it.pipeline);" in added
    assert "const vk_compiled_shader & shader = ggml_vk_cached_shader(it.size, it.data);" in added
    assert "d->tas_pc_threads.emplace_back(ggml_vk_tas_precompile_worker, d);" in added
    # the backend's end waits for the workers, the first graph only where TASLATION_VK_PRECOMPILE_WAIT=1 (round 8:
    # 0 by default, graphs run while they compile); the program's end and the device's stop them without joining (a
    # library may be unloading)
    assert added.count("ggml_vk_tas_precompile_wait(ctx->device.get());") == 2
    assert 'device->tas_pc_wait_first      = ggml_vk_tas_env_u32("TASLATION_VK_PRECOMPILE_WAIT", 0, 0, 1) != 0;' in added
    graph = text[text.index("static ggml_status ggml_backend_vk_graph_compute("):]
    assert graph.index("if (ctx->device->tas_pc_wait_first) {") < graph.index("ggml_vk_tas_precompile_wait(ctx->device.get());")
    cleanup = text[text.index("void ggml_vk_cleanup(ggml_backend_vk_context * ctx) {"):]
    assert "tas_pc_wait_first" not in cleanup[:cleanup.index("ggml_vk_tas_precompile_wait(ctx->device.get());")]
    # (the list is made before any worker starts; the workers below normal priority on Windows; by default the
    # processor's threads, at most 8)
    start = text[text.index("static void ggml_vk_tas_precompile_start(vk_device & device) {"):]
    assert start.index("ggml_vk_tas_precompile_list(d);") < start.index("d->tas_pc_threads.emplace_back(")
    assert "threads = std::max(1u, std::min(8u, std::thread::hardware_concurrency()));" in added
    assert "SetThreadPriority(GetCurrentThread(), -1);" in added
    assert 'extern "C" __declspec(dllimport) int __stdcall SetThreadPriority(void * thread, int priority);' in added
    assert "#include <windows.h>" not in text
    assert "std::call_once(registered, [] { std::atexit(ggml_vk_tas_precompile_atexit); });" in added
    assert "ggml_vk_tas_precompile_stop(this);" in added
    # its line, and every pipeline compiled after it said and counted (upstream's epilogues too)
    assert any(line.startswith('GGML_LOG_INFO("ggml_vulkan: TASlation precompile: %u pipelines in %.0f ms (threads %u)')
               for line in added)
    assert ('GGML_LOG_INFO("ggml_vulkan: TASlation precompile: %u pipelines compiled after it (%u of the trial\'s), '
            '%u by a graph during it (%u of the trial\'s)\\n",') in added
    assert added.count("const int tas_kind = ggml_vk_tas_compile_kind(device.get());") == 2
    # a compile by a graph's thread while the workers run is said apart from one after them; the workers' own and the
    # first item's, compiled by the thread that starts them, are neither
    assert "static thread_local bool tas_pc_worker_thread = false;" in added
    kind = text[text.index("static int ggml_vk_tas_compile_kind(const vk_device_struct * d) {"):]
    assert kind.index("if (d->tas_pc_done.load()) {") < kind.index("return d->tas_pc_started.load() && !tas_pc_worker_thread ? 2 : 0;")
    assert "TASlation compiled by a graph during the precompile: %s in %.1f ms" in text
    assert "TASlation compiled after the precompile: %s in %.1f ms" in text
    assert start.index("vk_tas_pc_thread_mark mark;") < start.index("ggml_vk_tas_precompile_item(device, d, d->tas_pc_items[0]);")
    worker = text[text.index("static void ggml_vk_tas_precompile_worker(vk_device_struct * d) {"):]
    assert worker.index("vk_tas_pc_thread_mark mark;") < worker.index("ggml_vk_tas_precompile_item(")
    # the list: the trial's pipelines, upstream's of q4_K and q6_K beyond them, and flash attention's shaders
    for item in ("ggml_vk_tas_pc_add(d, d->tas_mmq_small_pl[t][i]);", "ggml_vk_tas_pc_add(d, d->tas_mmq_fixup_pl);",
                 "ggml_vk_tas_pc_add(d, d->tas_mmvq_cuda_pl[t][s]);", "ggml_vk_tas_pc_add(d, d->pipeline_quantize_q8_1_x4);",
                 "ggml_vk_tas_pc_add(d, d->pipeline_dequant_mul_mat_vec_q8_1_f32[w][t][c]);",
                 "ggml_vk_tas_pc_add(d, pp.unaligned);",
                 "ggml_vk_tas_pc_add_shader(d, flash_attn_f32_f16_int8_data, flash_attn_f32_f16_int8_len);"):
        assert item in added, item
    # round 8: in the order a first prompt and generation take them: the trial's pipelines, the matrix-vector
    # products of two columns (a server's warm-up), the other ops, flash attention's shaders; upstream's broad sets last
    order = text[text.index("static void ggml_vk_tas_precompile_list(vk_device_struct * d) {"):]
    order = order[:order.index("\n+}\n")]
    marks = ["ggml_vk_tas_pc_add(d, d->tas_mmq_small_pl[t][i]);", "ggml_vk_tas_pc_add(d, d->pipeline_quantize_q8_1_x4);",
             "ggml_vk_tas_pc_add(d, d->tas_mmvq_cuda_pl[t][s]);",
             "ggml_vk_tas_pc_add(d, d->pipeline_dequant_mul_mat_vec_q8_1_f32[w][wtypes[t]][1]);",
             "ggml_vk_tas_pc_add(d, d->pipeline_get_rows_f32[t]);", "ggml_vk_tas_pc_add(d, d->pipeline_rms_norm[0][a][b]);",
             "ggml_vk_tas_pc_add(d, d->pipeline_rope_neox_f32);", "ggml_vk_tas_pc_add(d, d->pipeline_glu[g][0]);",
             "ggml_vk_tas_pc_add(d, d->pipeline_add[0][0][0]);", "ggml_vk_tas_pc_add(d, d->pipeline_set_rows_i64[s][t]);",
             "ggml_vk_tas_pc_add_shader(d, flash_attn_f32_f16_int8_data, flash_attn_f32_f16_int8_len);",
             "ggml_vk_tas_pc_add(d, pp.unaligned);",
             "ggml_vk_tas_pc_add(d, d->pipeline_dequant_mul_mat_vec_q8_1_f32[w][t][c]);"]
    places = [order.index(m) for m in marks]
    assert places == sorted(places)


def test_stream_k_and_the_workgroup_size_follow_round_7_s_measurements():
    text = _patch_text()
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    assert 'const uint32_t mwg             = ggml_vk_tas_env_u32("TASLATION_VK_MMQ_SMALL_WG", 128, 0, 256);' in added
    assert ('device->tas_mmq_sk_max_n       = ggml_vk_tas_env_u32("TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_N", 32, 1, 128);'
            in added)
    assert ('device->tas_mmq_sk_max_m       = ggml_vk_tas_env_u32("TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_M", 4096, 0, 1u << 24);'
            in added)
    rule = text[text.index("const bool sk_ok = device->tas_mmq_stream_k && n <= device->tas_mmq_sk_max_n &&"):]
    assert rule.index("(bn <= 16 || device->tas_mmq_sk_max_m == 0 || m < device->tas_mmq_sk_max_m);") < rule.index("if (sk_ok) {")
    assert rule.index("if (sk_ok) {") < rule.index("} else if (slots != 0 && k >= 1024 && tiles < slots) {")


def test_round_9_sizes_the_wide_tiles_apart_and_keeps_round_8_behind_switches():
    text = _patch_text()
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    # 128 invocations for tiles of up to 16 columns, 256 for 64 (measured), 128 for 32 (round 10, measured with round
    # 8's layout of the scales); 0 lets ..._WG decide for 64 (round 8), and ..._WG_WIDE for 32 (round 9)
    assert 'const uint32_t mwgw            = ggml_vk_tas_env_u32("TASLATION_VK_MMQ_SMALL_WG_WIDE", 256, 0, 256);' in added
    assert 'const uint32_t mwg32           = ggml_vk_tas_env_u32("TASLATION_VK_MMQ_SMALL_WG_32", 128, 0, 256);' in added
    assert "const uint32_t wg_wide = device->tas_mmq_wg_wide == 0 ? wg_rule : device->tas_mmq_wg_wide;" in added
    assert ("const uint32_t wg = bn <= 16 ? wg_rule : bn == 32 && device->tas_mmq_wg_32 != 0 ? device->tas_mmq_wg_32 : wg_wide;"
            in added)
    # the layout of the scales and the prefetch: settings, given to the same modules as specialization constants
    # (round 10: the layout without bank conflicts measured slower for q4_K everywhere, so round 8's by default)
    assert ('device->tas_mmq_scale_layout   = ggml_vk_tas_env_u32("TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT", 0, 0, 1);'
            in added)
    assert "wg_32=%u wg_wide=%u scale_layout=%u" in text
    assert 'device->tas_mmq_prefetch       = ggml_vk_tas_env_u32("TASLATION_VK_MMQ_SMALL_PREFETCH", 1, 0, 2);' in added
    assert "const bool pf = device->tas_mmq_prefetch == 1 || (device->tas_mmq_prefetch == 2 && bn <= 16);" in added
    assert any("{bm, bn, 1}, {device->tas_mmq_scale_layout, pf ? 1u : 0u}, 1);" in line for line in added)
    assert 'declare_table(field, "tas_mmq_small", "[2][2][3][4][2][2]");' in added  # (no module added)
    shader = text[text.index("b/ggml/src/ggml-vulkan/vulkan-shaders/tas_mmq_small.comp"):]
    shader = shader[:shader.index("\ndiff --git ")]
    assert "+layout (constant_id = 0) const uint TAS_SCALE_LAYOUT = 1;" in shader
    assert "+layout (constant_id = 1) const uint TAS_PREFETCH = 1;" in shader
    # [sub-block][row] with the layout 1, [row][sub-block] (round 8) with 0, for both types; every read and store
    assert shader.count("return TAS_SCALE_LAYOUT != 0 ? j * BM + r : r * 4 + j;") == 1
    assert shader.count("return TAS_SCALE_LAYOUT != 0 ? j * BM + r : r * 8 + j;") == 1
    assert "+                    da[i] = sh_a_dm[tas_sc_idx(r, s)];" in shader
    assert "sh_a_sc[tas_sc_idx(r, 2 * s)], sh_a_sc[tas_sc_idx(r, 2 * s + 1)]" in shader
    assert "+        sh_a_sc[tas_sc_idx(r, t)] = ra_sc[l];" in shader
    assert "sh_a_sc[r * 8" not in shader and "sh_a_dm[r * 4" not in shader
    # the prefetch: issued before the step is computed where on, else the step is loaded just before it is stored
    tile = shader[shader.index("void tas_tile("):]
    assert tile.index("if (TAS_PREFETCH != 0 && start_k < end_k) {") < tile.index("if (TAS_PREFETCH == 0) {")
    assert tile.index("if (TAS_PREFETCH == 0) {") < tile.index("tas_store((k0 / TAS_KS) % 2);")
    assert tile.index("barrier();") < tile.index("if (TAS_PREFETCH != 0 && k0 + TAS_KS < end_k) {")
    # the log says what each pipeline runs with
    assert "scale_layout=%u prefetch=%u, first m=%u" in text
    # lavapipe: round 9's layout (now the one set), no prefetch, round 8's workgroup for the wide tiles, each in a
    # leg that ran before, and the script holds each leg to what it sets
    legs = {leg["leg"]: leg for leg in _load()["jobs"]["lavapipe"]["strategy"]["matrix"]["include"]}
    assert "TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT=1" in legs["forced-nodot-bm32"]["extra"].split()
    assert "TASLATION_VK_MMQ_SMALL_PREFETCH=0" in legs["forced-nodot-bm128"]["extra"].split()
    assert {"TASLATION_VK_MMQ_SMALL_WG_WIDE=0", "TASLATION_VK_MMQ_SMALL_WG_32=0", "TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT=1",
            "TASLATION_VK_MMQ_SMALL_PREFETCH=2"} <= set(legs["forced-nodot-streamk"]["extra"].split())
    # (round 10: the defaults - 128 for 32 columns, 256 for 64, round 8's layout - in forced-nodot; 256 for 32 and 64
    # in forced-nodot-bm128, where ..._WG=256 and ..._WG_32 is not set: 128 for 32)
    assert not [v for v in legs["forced-nodot"]["extra"].split() if v.startswith(("TASLATION_VK_MMQ_SMALL_WG",
                                                                                 "TASLATION_VK_MMQ_SMALL_SCALE"))]
    script = (FOLDER / "test-lavapipe.sh").read_text("utf-8")
    assert 'wg_wide="${TASLATION_VK_MMQ_SMALL_WG_WIDE:-256}"' in script and 'wg_32="${TASLATION_VK_MMQ_SMALL_WG_32:-128}"' in script
    assert "grep -E ' bn=64 '" in script and "grep -E ' bn=32 '" in script and "grep -E ' bn=(8|16) '" in script
    assert 'grep -qv " scale_layout=${TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT:-0} "' in script
    assert '*) pf_narrow=1; pf_wide=0 ;;' in script
    readme = README.read_text("utf-8")
    assert "## What round 9 changes" in readme
    assert "| q4_K 20480x2560 n=64 | 1555 | 1274 | 4796 | 1676 | 1099 |" in readme
    assert "Estimates, not measured" in readme[readme.index("## What round 9 changes"):readme.index("## Settings")]


def test_round_9_test_cases_time_flash_attention_of_a_prompt_and_check_the_wide_tiles():
    text = TEST_CASES.read_bytes().decode("ascii")
    body = text[text.index("\ndiff --git "):]
    perf = body[body.index("make_test_cases_perf"):]
    nb1 = ("test_flash_attn_ext(128, 128, 4, {6, 1}, 768, 1, true, false, 0, 0, GGML_PREC_F32,\n"
           "+                                                    GGML_TYPE_Q8_0, GGML_TYPE_Q8_0, {0, 2, 1, 3})")
    assert nb1 in perf
    prompt = ("test_flash_attn_ext(128, 128, 4, {6, 1}, kv, nb, true, false, 0, 0, GGML_PREC_F32,\n"
              "+                                                            GGML_TYPE_Q8_0, GGML_TYPE_Q8_0, {0, 2, 1, 3})")
    assert prompt in perf
    assert "for (int kv : {512, 1024, 2048}) {" in perf and "for (int nb : {16, 32, 64}) {" in perf
    # (in the eval list, before the perf list: the q4_K and q6_K loop, rows that are not a multiple of any tile)
    evals = body[:body.index("make_test_cases_perf")]
    assert ("for (int n : {17, 32, 33, 48, 64}) {\n"
            "+            test_cases.emplace_back(new test_mul_mat(type_a, GGML_TYPE_F32, 200, n, 1024, {1, 1}, {1, 1}));"
            in evals)


def test_round_10_tiles_flash_attention_of_a_prompt_only_where_the_trial_is_on():
    text = _patch_text()
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    # the settings, each with the value that gives round 9 back (TASLATION_VK_FA=0, the default since 2.13.0: measured
    # correct but slower; or 0 for a tile's sizes)
    for line in ('device->tas_fa                 = ggml_vk_tas_env_u32("TASLATION_VK_FA", 0, 0, 1) != 0;',
                 'device->tas_fa_min_n           = ggml_vk_tas_env_u32("TASLATION_VK_FA_MIN_N", 9, 2, 4096);',
                 'device->tas_fa_br              = ggml_vk_tas_env_u32("TASLATION_VK_FA_BR", 32, 0, 64);',
                 'device->tas_fa_warps           = ggml_vk_tas_env_u32("TASLATION_VK_FA_WARPS", 8, 0, 16);',
                 'device->tas_fa_gqa             = ggml_vk_tas_env_u32("TASLATION_VK_FA_GQA", 1, 0, 1) != 0;',
                 'device->tas_fa_wg_per_sm       = ggml_vk_tas_env_u32("TASLATION_VK_FA_WG_PER_SM", 2, 0, 16);',
                 'device->tas_fa_staging         = ggml_vk_tas_env_u32("TASLATION_VK_FA_STAGING", 0, 0, 1) != 0;'):
        assert line in added, line
    # the tiling: only where the trial is on, on the scalar path, for the prompt's token counts, upstream's shader
    gate = text[text.index("    bool tas_fa = false;"):]
    gate = gate[:gate.index("const uint32_t q_stride = ")]
    assert ("if (ctx->device->tas_small_n && ctx->device->tas_fa && !vk_dev->xe_fa_support && !use_sparse &&"
            in gate)
    assert "tuning_params.path == FA_SCALAR" in gate and "ctx->device->tas_fa_min_n" in gate
    assert "ctx->device->tas_fa_max_n" in gate
    # (a tiling the device's shared memory or subgroups cannot run falls back to upstream's)
    assert "ggml_vk_flash_attn_scalar_shmem_support(ctx->device, tp, HSK, HSV, f32acc, k_type_eff, v_type_eff)" in gate
    assert "tp.workgroup_size / tp.row_split == tp.subgroup_size" in gate
    assert gate.index("ok = false;") < gate.index("tuning_params = tp;")
    # the heads of a KV head packed with several tokens, as upstream's GQA_TOK rows, only where the ratio divides
    assert "qk_ratio * nek2 == neq2 && nek2 == nev2 && nem2 <= 1" in gate
    assert "gqa_tok = tp.block_rows / g;" in gate and "workgroups_x = (uint32_t)CEIL_DIV(neq1, gqa_tok);" in gate
    # no new shader: the flash attention shaders are upstream's (only the patch's own .comp files are new)
    new_files = set(re.findall(r"(?m)^\+\+\+ b/(\S+)", text)) - set(re.findall(r"(?m)^--- a/(\S+)", text))
    assert not [f for f in new_files if "flash_attn" in f]
    # the split along KV only for the trial's tiling, after upstream's sparse path
    split = text[text.index("} else if (tas_fa && (ctx->device->tas_fa_split_k != 0 || ctx->device->tas_fa_wg_per_sm != 0)) {"):]
    split = split[:split.index("} else if (gqa_ratio > 1) {")]
    assert "split_k = std::max(1u, std::min(split_k, blocks));" in split
    assert "ggml_vulkan: TASlation flash attention in use (br=%u bc=%u wg=%u rows_per_warp=%u gqa_ratio=%u " in text


def test_round_10_lavapipe_legs_run_flash_attention_through_the_trial():
    legs = {leg["leg"]: leg for leg in _load()["jobs"]["lavapipe"]["strategy"]["matrix"]["include"]}
    fa = {name for name, leg in legs.items() if "FLASH_ATTN_EXT" in leg["ops"].split()}
    assert fa == {"forced-fa", "forced-nodot-bm128"}
    assert {name for name, leg in legs.items() if leg["fa"] == "on"} == fa
    assert all(leg["fa"] == "" and leg["fa_params"] == "" for name, leg in legs.items() if name not in fa)
    one = legs["forced-fa"]
    assert one["ops"] == "FLASH_ATTN_EXT" and one["small_n"] == "1" and one["f16_off"] == ""
    # (the tiling is off by default since 2.13.0: the legs that test it turn it on, and no other leg does)
    assert {"TASLATION_VK_FA=1", "TASLATION_VK_FA_STAGING=1", "TASLATION_VK_FA_MIN_N=2"} <= set(one["extra"].split())
    assert all(("TASLATION_VK_FA=1" in leg["extra"].split()) == (name in fa) for name, leg in legs.items())
    two = legs["forced-nodot-bm128"]
    assert two["f16_off"] == "1"
    assert {"TASLATION_VK_FA=1", "TASLATION_VK_FA_GQA=0", "TASLATION_VK_FA_BR=16", "TASLATION_VK_FA_WARPS=4", "TASLATION_VK_FA_BC=64",
            "TASLATION_VK_FA_SPLIT_K=3", "TASLATION_VK_FA_MIN_N=2"} <= set(two["extra"].split())
    # the model's shape of test-cases.patch and upstream's heads of 64, both legs the same cases
    assert one["fa_params"] == two["fa_params"]
    params = re.compile(one["fa_params"])
    assert params.search("hsk=128,hsv=128,nh=4,nr23=[6,1],kv=1000,nb=33,mask=1,")
    assert params.search("hsk=128,hsv=128,nh=2,nr23=[8,1],kv=256,nb=64,mask=1,")
    assert params.search("hsk=64,hsv=64,nh=4,nr23=[4,3],kv=512,nb=75,mask=1,sinks=0,max_bias=0.000000,"
                         "logit_softcap=0.000000,prec=f32,type_K=q8_0,")
    assert not params.search("hsk=128,hsv=128,nh=4,nr23=[12,1],kv=512,nb=32,")  # (upstream's: f16 at 128, many)
    wf = _load()
    env = [step for step in wf["jobs"]["lavapipe"]["steps"] if "env" in step and "FA" in step["env"]][0]["env"]
    assert env["FA"] == "${{ matrix.fa }}" and env["FA_PARAMS"] == "${{ matrix.fa_params }}"
    script = (FOLDER / "test-lavapipe.sh").read_text("utf-8")
    assert 'if [ "$op" = "FLASH_ATTN_EXT" ] && [ -n "${FA_PARAMS:-}" ]; then' in script
    assert "fa_use='TASlation flash attention in use'" in script
    assert 'case "${FA:-}" in' in script and 'grep "$fa_use" "$fa_log" | grep -qv " gqa_ratio=1 "' in script
    assert "grep -qE ' gqa_ratio=[2-9][0-9]* gqa_tok=[2-9]'" in script
    assert 'grep -qv " staging=1 "' in script and 'grep -q "(br=${TASLATION_VK_FA_BR} "' in script
    # the correctness cases of test-cases.patch, in the eval list
    text = TEST_CASES.read_bytes().decode("ascii")
    body = text[text.index("\ndiff --git "):]
    evals = body[:body.index("make_test_cases_perf")]
    assert ("for (ggml_type type_KV : {GGML_TYPE_Q8_0, GGML_TYPE_F16}) {\n"
            "+        for (int kv : {256, 1000, 2048}) {\n"
            "+            for (int nb : {2, 7, 16, 33, 64}) {") in evals
    assert "test_flash_attn_ext(128, 128, 2, {4, 1}, 1000, 33," in evals
    assert "test_flash_attn_ext(128, 128, 4, {6, 1}, 1000, 33, true, true," in evals  # (sinks)
    assert "test_flash_attn_ext(128, 128, 4, {6, 1}, 256, 16, true, false, 8.0f," in evals  # (ALiBi)
    assert "GGML_TYPE_Q8_0, GGML_TYPE_Q8_0, {0, 2, 1, 3}, false));" in evals  # (the cache as one tensor)
    perf = body[body.index("make_test_cases_perf"):]
    assert "GGML_TYPE_Q8_0, GGML_TYPE_Q8_0, {0, 2, 1, 3}, false));" in perf


def test_round_10_is_in_the_readme():
    readme = README.read_text("utf-8")
    section = readme[readme.index("## What round 10 changes"):readme.index("## Settings")]
    for word in ("| 512 | 64 | 357 | 184 |", "| 2048 | 64 | 985 | 775 |", "8173 against 7433",
                 "TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT=1 TASLATION_VK_MMQ_SMALL_WG_32=0\nTASLATION_VK_FA=0",
                 "an estimate, not measured", "`forced-fa`"):
        assert word in section, word
    assert "# 14. round 10:" in readme


def test_the_graph_replay_falls_back_to_recording_and_says_why():
    text = _patch_text()
    added = [line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    # on with the trial; the variable forces it either way
    assert ('device->tas_graph_replay = replay_set ? strcmp(replay, "0") != 0 : device->tas_small_n;' in added)
    assert 'const char * replay = getenv("TASLATION_VK_GRAPH_REPLAY");' in added
    assert "if (ctx->device->tas_graph_replay && ggml_vk_tas_replay_begin(ctx, cgraph) == 1) {" in added
    # every reason it records anew, each logged once
    for reason in ("GGML_VK_PERF_LOGGER is on", "uploads go through the transfer queue", "submissions are serialized",
                   "earlier work was still in flight", "a read was pending", "the graph changed",
                   "a buffer was freed since", "other work used the descriptor sets since",
                   "commands of the graph were left for a later submit", "the graph used events or semaphores",
                   "a buffer was freed while the graph was recorded"):
        assert f'"{reason}"' in text, reason
    assert "GGML_LOG_INFO(\"ggml_vulkan: TASlation graph replay: recorded anew, %s (said once)\\n\", text);" in added
    # the signature holds every node's and source's address, data, buffer, type, op, flags, shape, strides, view
    # and the node's op_params; any dispatch since the capture is counted
    for field in ("t->data", "t->buffer", "t->type << 32", "t->flags", "t->ne[i]", "t->nb[i]", "t->view_src",
                  "t->view_offs", "node->op_params", "node->src[j]"):
        assert field in text, field
    assert "ctx->tas_dispatches++;" in "\n".join(added)
    # a wait while a graph is recorded spoils its capture
    assert "if (ctx->tas_capturing) {" in added and "ctx->tas_capture_ok = false;" in added


def test_the_readme_gives_the_patch_s_defaults_and_ranges():
    consts = {"mul_mat_vec_max_cols": "8", "1u << 24": "16777216"}
    read = re.findall(r'ggml_vk_tas_env_u32\("(TASLATION_VK_[A-Z0-9_]+)", ([^,]+), ([^,]+), ([^)]+)\)', _patch_text())
    # (those two are 0 or 1, by device)
    assert {m[0] for m in read} == _variables_read() - {"TASLATION_VK_SMALL_N", "TASLATION_VK_GRAPH_REPLAY"}
    rows = {m[0]: m[1:] for m in re.findall(r"(?m)^\| `(TASLATION_VK_[A-Z0-9_]+)` \| `([^`]+)` \| ([0-9]+)\.\.([0-9]+) \|",
                                             README.read_text("utf-8"))}
    for name, default, lo, hi in read:
        assert rows[name] == tuple(consts.get(v.strip(), v.strip()) for v in (default, lo, hi)), name
    assert rows["TASLATION_VK_MMV_MAX_COLS"][0] == "8"  # (measured better than 4 on a GeForce GTX 1660 Ti)
    assert rows["TASLATION_VK_MMQ_SMALL_MAX_N"][0] == "128"  # (measured better than 64 there)
    assert rows["TASLATION_VK_HOST_TIMING"][0] == "0"  # (a log line a graph only when asked for)
    assert rows["TASLATION_VK_MMVQ_CUDA_ROWS"][0] == "4"  # (measured better than CUDA's 1 and than 2 there)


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
