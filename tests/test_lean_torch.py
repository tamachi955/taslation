"""The lean torch (tools/lean_torch.py, tools/lean-torch-recipe.json, .github/workflows/lean-torch.yml and
lean-torch-build.yml; docs/DEVELOPMENT.md, "The lean torch"): the recipe - its sources, each switch with its reason, the
values its configuration must show -, what the tool reads of a configuration, the build's environment, the patches, the
wheel's completion and its check, the build tool's lean route, and the workflows' chain of jobs and their caches.
Nothing is compiled or downloaded here: the configuration, the wheel and its DLLs are made up."""

from __future__ import annotations

import base64
import csv
import hashlib
import importlib.util
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "lean_torch.py"
RECIPE = ROOT / "tools" / "lean-torch-recipe.json"
REQUIREMENTS = ROOT / ".github" / "lean-torch" / "build-requirements.txt"
WORKFLOWS = ROOT / ".github" / "workflows"
WHEEL_KEY = "lean-torch-wheel-${{ hashFiles('tools/lean-torch-recipe.json', '.github/lean-torch/build-requirements.txt') }}"
WHEEL_PATH = "C:\\lt\\dist\\final"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def lean():
    return _load("lean_torch", TOOL)


@pytest.fixture(scope="module")
def build():
    return _load("build_msix", ROOT / "tools" / "build_msix.py")


@pytest.fixture(scope="module")
def store_tests():
    """tests/test_store_package.py's helpers (its minimal PE writer)."""
    return _load("store_package_tests", ROOT / "tests" / "test_store_package.py")


@pytest.fixture
def recipe(lean):
    return lean.read_recipe()


# ------------------------------------------------------------------------------------------------- the recipe
def test_the_recipe_names_each_source_by_its_release_digest_and_size_and_each_switch_with_its_reason(lean, recipe):
    assert lean.recipe_problems(recipe) == []
    assert recipe["torch"]["url"] == "https://github.com/pytorch/pytorch/releases/download/v2.15.0/pytorch-v2.15.0.tar.gz"
    assert recipe["torch"]["version"] == "2.15.0" and recipe["torch"]["wheel_version"] == "2.15.0+lean"
    # the torch the trial package takes from conda-forge or PyPI is the same version
    assert json.loads((ROOT / "tools" / "msix-conda-lock.json").read_text("utf-8"))["torch_version"] == "2.15.0"
    assert recipe["openblas"]["url"].startswith("https://github.com/OpenMathLib/OpenBLAS/releases/download/v0.3.34/")
    assert recipe["openblas"]["licence"] == "BSD-3-Clause" and recipe["sccache"]["licence"] == "Apache-2.0"
    for name in lean.SOURCES:
        assert re.fullmatch(r"[0-9a-f]{64}", recipe[name]["sha256"]) and recipe[name]["size"] > 0, name
    # each switch off with why; nothing of oneMKL, nothing of Intel's OpenMP
    switches = {k: v[0] for k, v in recipe["switches"].items()}
    for name in ("USE_CUDA", "USE_ROCM", "USE_XPU", "USE_DISTRIBUTED", "USE_GLOO", "USE_MPI", "USE_TENSORPIPE",
                 "BUILD_TEST", "USE_KINETO", "USE_ITT", "USE_XNNPACK", "USE_NNPACK", "USE_PYTORCH_QNNPACK",
                 "USE_FBGEMM", "USE_FLASH_ATTENTION", "USE_MEM_EFF_ATTENTION"):
        assert switches[name] == "0", name
    assert switches["USE_MKLDNN"] == "1" and switches["USE_OPENMP"] == "1" and switches["BLAS"] == "OpenBLAS"
    assert switches["MKLDNN_CPU_RUNTIME"] == "OMP" and not any("MKL" == k or k.startswith("USE_MKL_") for k in switches)
    assert all(why.strip() for _value, why in recipe["switches"].values())
    # what the configuration must show agrees with the switches
    summary = recipe["expect"]["summary"]
    assert summary["USE_MKL"] == "OFF" and summary["USE_LAPACK"] == "0" and summary["BLAS"] == "open"
    for name, value in summary.items():
        if name in switches and lean.truth(switches[name]) is not None:
            assert lean.truth(value) is lean.truth(switches[name]), name
    assert recipe["expect"]["cache_contains"]["OpenMP_CXX_FLAGS"] == "-openmp:llvm"


def test_openblas_is_built_without_fortran_and_lapack_against_llvm_s_openmp(lean, recipe):
    cmake = {k: v[0] for k, v in recipe["openblas"]["cmake"].items()}
    assert cmake["NOFORTRAN"] == "1" and cmake["BUILD_WITHOUT_LAPACK"] == "ON" and cmake["USE_OPENMP"] == "1"
    assert cmake["DYNAMIC_ARCH"] == "ON" and cmake["TARGET"] == "GENERIC" and cmake["BUILD_SHARED_LIBS"] == "ON"
    omp = lean.openmp_package()
    assert omp["name"] == "llvm-openmp" and omp["licence"] == "Apache-2.0 WITH LLVM-exception"
    args = lean.openblas_cmake_args(recipe, Path("C:/lt"), Path("C:/VS/VC/Tools/Llvm/x64/bin/clang-cl.exe"))
    assert "-DCMAKE_C_COMPILER=C:/VS/VC/Tools/Llvm/x64/bin/clang-cl.exe" in args
    assert "-DOpenMP_libomp_LIBRARY=C:/lt/omp/Library/lib/libomp.lib" in args and "-DNOFORTRAN=1" in args
    assert "-DCMAKE_INSTALL_PREFIX=C:/lt/ob" in args and args[:2] == ["-G", "Ninja"]
    assert not [a for a in args if a.startswith("-D") and "\\" in a]
    # each thread's work buffer 32 MiB, as numpy's own OpenBLAS: OpenBLAS's OpenMP server commits one per processor
    # thread at its load (x86-64's default, 128 MiB each, was 512 MiB of commit charge after "import torch" on 4)
    assert cmake["BUFFERSIZE"] == "20" and "-DBUFFERSIZE=20" in args and cmake["NUM_THREADS"] == "128"
    assert "32 MiB" in recipe["openblas"]["cmake"]["BUFFERSIZE"][1]
    # a product of one row or column through its matrix-vector kernel, as oneMKL does it (on for x86-64 by hand)
    assert cmake["GEMM_GEMV_FORWARD"] == "ON" and "-DGEMM_GEMV_FORWARD=ON" in args
    assert "matrix-vector kernel" in recipe["openblas"]["cmake"]["GEMM_GEMV_FORWARD"][1]
    # the wheel's check says what the buffers take: the commit charge before and after import torch and a product,
    # and OpenBLAS's own word on its build and the threads it keeps buffers for
    for said in ("commit_mib", "openblas_get_config", "openblas_get_num_threads", '"after_matmul"'):
        assert said in lean.SMOKE, said


def test_the_wheel_takes_llvm_s_forwarder_so_the_program_s_thread_limit_keeps_its_effect(recipe):
    # taslation.render.artwork's limit after a page loads torch\lib\libiomp5md.dll on Windows: in the lean wheel it is
    # LLVM's file, which forwards omp_set_num_threads to libomp.dll beside it - no change of the program
    assert recipe["wheel"]["add_from_openmp"] == ["Library/bin/libomp.dll", "Library/bin/libiomp5md.dll"]
    artwork = (ROOT / "taslation" / "render" / "artwork.py").read_text("utf-8")
    assert '"libiomp5md.dll"' in artwork and "omp_set_num_threads" in artwork


def test_the_forwarder_under_intel_s_name_is_said_to_be_llvm_s_wherever_it_is_listed(lean):
    # (the licences' list of the package takes the wheel's "added" rows: tools/build_msix.py's lean_rows)
    said = lean.FORWARDER_SAYS
    assert said.startswith("LLVM's OpenMP, not Intel's OpenMP runtime") and "forwards every OpenMP function" in said
    assert "taslation.render.artwork.openmp_libraries" in said
    source = (ROOT / "tools" / "lean_torch.py").read_text("utf-8")
    assert 'FORWARDER_SAYS if path.name.lower() == "libiomp5md.dll"' in source


@pytest.mark.parametrize("change, said", [
    (lambda r: r["torch"].update(url="https://example.org/pytorch-v2.15.0.tar.gz"), "release asset"),
    (lambda r: r["openblas"].update(sha256="abc"), "not a SHA-256"),
    (lambda r: r["sccache"].pop("licence"), "has no licence"),
    (lambda r: r["switches"].update(USE_CUDA=["0", " "]), "not [value, why]"),
    (lambda r: r["switches"].update(BLAS=["MKL", "fast"]), "oneMKL"),
    (lambda r: r["switches"].update(USE_MKL=["1", "fast"]), "oneMKL"),
    (lambda r: r["openblas"]["cmake"].update(NOFORTRAN="1"), "not [value, why]"),
    (lambda r: r["patches"][0].update(new=r["patches"][0]["old"]), "changes nothing"),
    (lambda r: r["patches"][0].update(new=r["patches"][0]["old"] + "\n// more"), "holds its old text"),
    (lambda r: r["files"][0].update(why=" "), "has no file, text or why"),
    (lambda r: r["files"][0].update(file="../outside.h"), "not a path inside torch's source"),
    (lambda r: r["files"][0].update(file="C:/torch/x.h"), "not a path inside torch's source"),
    (lambda r: r["msvc_toolset"].update(version="14.4x"), "not X.Y"),
    (lambda r: r["msvc_toolset"].update(component=""), "no Visual Studio component"),
    (lambda r: r["torch"].update(wheel_version="2.15.0"), "local label"),
    (lambda r: r.update(python="3.12"), "python is not 3.13"),
])
def test_a_recipe_that_is_not_whole_is_refused(lean, recipe, change, said):
    change(recipe)
    assert any(said in p for p in lean.recipe_problems(recipe)), lean.recipe_problems(recipe)


def test_the_recipe_s_key_is_its_files_digest_whatever_their_line_ends(lean, tmp_path):
    lf_recipe, lf_req = tmp_path / "r.json", tmp_path / "q.txt"
    lf_recipe.write_bytes(RECIPE.read_bytes().replace(b"\r\n", b"\n"))
    lf_req.write_bytes(REQUIREMENTS.read_bytes().replace(b"\r\n", b"\n"))
    crlf_recipe, crlf_req = tmp_path / "r2.json", tmp_path / "q2.txt"
    crlf_recipe.write_bytes(lf_recipe.read_bytes().replace(b"\n", b"\r\n"))
    crlf_req.write_bytes(lf_req.read_bytes().replace(b"\n", b"\r\n"))
    key = lean.recipe_key(lf_recipe, lf_req)
    assert re.fullmatch(r"[0-9a-f]{20}", key) and key == lean.recipe_key(crlf_recipe, crlf_req)
    assert key == lean.recipe_key(RECIPE, REQUIREMENTS)
    revision = json.loads(RECIPE.read_text("utf-8"))["revision"]
    lf_recipe.write_bytes(lf_recipe.read_bytes().replace(f'"revision": {revision}'.encode(),
                                                         f'"revision": {revision + 1}'.encode()))
    assert lean.recipe_key(lf_recipe, lf_req) != key


def test_the_build_s_python_packages_are_pinned_and_hashed():
    lines = [line for line in REQUIREMENTS.read_text("utf-8").splitlines() if line and not line.startswith("#")]
    assert lines and all(re.fullmatch(r"[\w.-]+==[\w.]+ --hash=sha256:[0-9a-f]{64}", line) for line in lines)
    names = {line.split("==")[0] for line in lines}
    # torch's build-system requirements (its pyproject.toml), CMake, Ninja, and zstandard for conda's package
    assert {"numpy", "packaging", "pyyaml", "scikit-build-core", "typing-extensions", "six", "cmake", "ninja",
            "zstandard", "pathspec"} == names


# ------------------------------------------------------------------------------------------------- the configuration
SUMMARY_LOG = """-- Configuring torch
-- ******** Summary ********
--   BUILD_PYTHON          : ON
--   BUILD_TEST            : OFF
--   USE_BLAS              : 1
--     BLAS                : open
--   USE_LAPACK            : 0
--   USE_CUDA              : OFF
--   USE_XPU               : OFF
--   USE_EIGEN_FOR_BLAS    : OFF
--   USE_FBGEMM            : OFF
--   USE_KINETO            : OFF
--   USE_MKL               : OFF
--   USE_MKLDNN            : ON
--   USE_ITT               : OFF
--   USE_NNPACK            : OFF
--   USE_NUMPY             : ON
--   USE_OPENMP            : ON
--   USE_MIMALLOC          : ON
--   USE_PYTORCH_QNNPACK   : OFF
--   USE_XNNPACK           : OFF
--   USE_DISTRIBUTED       : OFF
-- Configuring done (412.3s)
"""
CACHE = """# CMakeCache
OpenMP_CXX_FLAGS:STRING=-openmp:llvm -IC:/lt/omp/Library/include
MKLDNN_CPU_RUNTIME:STRING=OMP
OpenBLAS_LIB:FILEPATH=C:/lt/ob/lib/openblas.lib
BLAS:STRING=OpenBLAS
"""


def test_the_configuration_is_read_from_cmake_s_summary_the_forwarded_switches_and_the_cache(lean, recipe):
    summary = lean.summary_values(SUMMARY_LOG)
    assert summary["BLAS"] == "open" and summary["USE_MKLDNN"] == "ON" and "Configuring" not in " ".join(summary)
    # (pip -v shows the backend's lines indented)
    assert lean.summary_values("\n".join("  " + line for line in SUMMARY_LOG.splitlines())) == summary
    forwarded = lean.read_forwarded("USE_CUDA=OFF\nBLAS=OpenBLAS\nUSE_MKLDNN=ON\nMKLDNN_CPU_RUNTIME=OMP\nnot a line\n")
    assert forwarded == {"USE_CUDA": "OFF", "BLAS": "OpenBLAS", "USE_MKLDNN": "ON", "MKLDNN_CPU_RUNTIME": "OMP"}
    cache = lean.read_cache(CACHE)
    assert cache["OpenBLAS_LIB"] == "C:/lt/ob/lib/openblas.lib"
    assert lean.configuration_problems(recipe, summary, forwarded, cache) == []
    # what stops the run before hours of building
    bad = dict(summary, USE_MKL="ON", USE_LAPACK="1")
    problems = lean.configuration_problems(recipe, bad, dict(forwarded, USE_CUDA="ON"),
                                           dict(cache, OpenMP_CXX_FLAGS="-openmp:experimental"))
    assert any(p.startswith("USE_MKL is 'ON'") for p in problems) and any("USE_LAPACK" in p for p in problems)
    assert any("USE_CUDA was given '0' and the build settled on 'ON'" in p for p in problems)
    assert any("OpenMP_CXX_FLAGS" in p and "-openmp:llvm" in p for p in problems)
    assert lean.configuration_problems(recipe, {}, {}, {})[0] == "no configure summary in the log"
    assert lean.same_value("1", "ON") and lean.same_value("OFF", "0") and not lean.same_value("open", "mkl")


def test_the_build_environment_carries_the_switches_llvm_s_openmp_first_and_nothing_of_oneapi(lean, recipe):
    base = {"PATH": r"C:\VS\bin", "LIB": r"C:\VS\lib", "MKLROOT": r"C:\oneAPI\mkl", "ONEAPI_ROOT": r"C:\oneAPI",
            "VCTOOLSVERSION": "14.40.33807"}
    env = lean.build_env(recipe, Path(r"C:\lt"), base, 4, launcher=Path(r"C:\lt\sccache-bin\sccache.exe"))
    assert "MKLROOT" not in env and "ONEAPI_ROOT" not in env
    # (the paths as this system joins them: on Windows, where the build runs, exactly C:\lt\omp\Library\lib and so on)
    work = Path(r"C:\lt")
    assert env["LIB"].split(";")[:2] == [str(work / "omp" / "Library" / "lib"), str(work / "ob" / "lib")]
    assert env["LIB"].endswith(r"C:\VS\lib")
    assert env["CMAKE_INCLUDE_PATH"] == str(work / "omp" / "Library" / "include")
    assert env["OpenBLAS_HOME"] == str(work / "ob")
    assert env["PATH"].split(";")[:2] == [str(work / "omp" / "Library" / "bin"), str(work / "ob" / "bin")]
    if sys.platform == "win32":
        assert env["LIB"].split(";")[:2] == [r"C:\lt\omp\Library\lib", r"C:\lt\ob\lib"]
    assert env["USE_CUDA"] == "0" and env["BLAS"] == "OpenBLAS" and env["MAX_JOBS"] == "4"
    assert env["PYTORCH_BUILD_VERSION"] == "2.15.0+lean" and env["PYTORCH_BUILD_NUMBER"] == "1"
    assert env["CMAKE_CXX_COMPILER_LAUNCHER"].endswith("sccache.exe") and env["CC"] == env["CXX"] == "cl"
    # one compile job a core, as many as 3.5 GB each allow
    assert lean.jobs_for(16 * 2 ** 30, 4, 3.5) == 4 and lean.jobs_for(7 * 2 ** 30, 4, 3.5) == 2
    assert lean.jobs_for(2 ** 30, 8, 3.5) == 1


FIND_OPENMP = """    if(__header_dir MATCHES ".*Microsoft Visual Studio.*")
      # MSVC header. No need to pass it as additional include.
      set(OMP_FLAG_MSVC "-openmp:experimental" "-openmp")
    else()
      set(OMP_FLAG_MSVC "-openmp:experimental -I${__header_dir}" "-openmp -I${__header_dir}")
    endif()
"""


def test_openblas_s_zen_4_block_sizes_are_left_out_for_this_build_has_no_avx512_kernels(lean, recipe, tmp_path):
    """OpenBLAS 0.3.34 overwrites the stack on Zen 4 and 5 where its AVX2 kernels take the block sizes of its AVX-512
    ones (OpenBLAS issue 6013): the patch goes with NO_AVX512 and may go with the next release."""
    assert recipe["openblas"]["version"] == "0.3.34" and recipe["openblas"]["cmake"]["NO_AVX512"][0] == "1"
    (patch,) = recipe["openblas"]["patches"]
    path = tmp_path / patch["file"]
    path.parent.mkdir(parents=True)
    path.write_text("    cpuid(0, &eax, &ebx, &ecx, &edx);\n\n" + patch["old"] + " //Auth AMD\n", "utf-8")
    assert len(lean.apply_patches(tmp_path, [patch])) == 1
    assert "    if (0 && (ebx == 0x68747541)" in path.read_text("utf-8")
    assert lean.apply_patches(tmp_path, [patch]) == ["kernel/setparam-ref.c: already patched"]


def test_the_patch_gives_msvc_llvm_s_openmp_with_no_way_back_to_vcomp(lean, recipe, tmp_path):
    patches = [p for p in recipe["patches"] if p["file"] == "cmake/Modules/FindOpenMP.cmake"]
    path = tmp_path / "cmake" / "Modules" / "FindOpenMP.cmake"
    path.parent.mkdir(parents=True)
    path.write_bytes(FIND_OPENMP.replace("\n", "\r\n").encode("utf-8"))
    done = lean.apply_patches(tmp_path, patches)
    text = path.read_bytes().decode("utf-8")
    assert len(done) == 2 and "\r\n" in text and "-openmp:experimental" not in text and '"-openmp"' not in text
    assert text.count("-openmp:llvm") == 2
    assert lean.apply_patches(tmp_path, patches) == ["cmake/Modules/FindOpenMP.cmake: already patched"] * 2
    path.write_text("nothing of it\n", "utf-8")
    with pytest.raises(lean.LeanError, match="there 0 times"):
        lean.apply_patches(tmp_path, patches)


SPECTRAL_OPS = "aten/src/ATen/native/mkl/SpectralOps.cpp"
POCKETFFT = "third_party/pocketfft/pocketfft_hdronly.h"
CAFFE2 = "caffe2/CMakeLists.txt"


def _patched(lean, patches: list[dict], tmp_path: Path) -> dict[str, str]:
    """Each file the patches name, made of their old texts (applied to torch 2.15.0's own files when the patches were
    written; the build applies them and stops on a text not there once), patched: {file: its text}."""
    files: dict[str, list[str]] = {}
    for patch in patches:
        files.setdefault(patch["file"], []).append(patch["old"])
    for name, olds in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(olds) + "\n", "utf-8")
    assert len(lean.apply_patches(tmp_path, patches)) == len(patches)
    # (a second run patches nothing again: no new text holds its old one)
    assert all(line.endswith("already patched") for line in lean.apply_patches(tmp_path, patches))
    return {name: (tmp_path / name).read_text("utf-8") for name in files}


def test_pocketfft_s_transforms_are_split_over_torch_s_threads_through_the_recipe_s_kernel(lean, recipe, tmp_path):
    """torch 2.15.0 calls pocketfft with one thread: the recipe's patches of SpectralOps.cpp split each transform over
    the longest dimension it leaves alone with at::parallel_for (revision 4) - one thread, a parallel region, no such
    dimension or too few values: one call - and since revision 5 each call goes through ATen's dispatch to the recipe's
    kernel (lean_pocketfft_stub), complex to real over several axes in two calls with ATen's allocator's temporary."""
    assert recipe["revision"] >= 5
    patches = [p for p in recipe["patches"] if p["file"] == SPECTRAL_OPS]
    assert len(patches) == 5 and recipe["patches"][:2] == [p for p in recipe["patches"]
                                                           if p["file"] == "cmake/Modules/FindOpenMP.cmake"]
    olds = [p["old"] for p in patches]
    # the three transforms, float and double, each with pocketfft's call over the whole tensor before
    assert sum(o.count("pocketfft::c2r(shape_from_tensor(out)") for o in olds) == 2
    assert sum(o.count("pocketfft::r2c(shape_from_tensor(self)") for o in olds) == 2
    assert sum(o.count("pocketfft::c2c(shape_from_tensor(self)") for o in olds) == 2
    text = _patched(lean, patches, tmp_path)[SPECTRAL_OPS]
    helper = patches[1]["new"]
    for said in ("at::parallel_for(0, length, grain,", "at::in_parallel_region()", "at::get_num_threads() < 2",
                 "constexpr int64_t lean_fft_part_values = 4096;", "std::find(dim.begin(), dim.end(), d) == dim.end()",
                 "call(shape, in_data, out_data);",
                 "part[static_cast<size_t>(split)] = static_cast<size_t>(end - begin);",
                 "call(part, in_data + begin * in_step, out_data + begin * out_step);",
                 # each part's call through ATen's dispatch, to the processor's build of the recipe's kernel
                 "lean_pocketfft_stub(c10::DeviceType::CPU, kind, std::is_same_v<T, double>,",
                 # complex to real over several axes as pocketfft::c2r makes it, its temporary from ATen's allocator
                 "const Tensor between = at::empty(half_sizes, self.options());",
                 "half_sizes[last] = out.size(last) / 2 + 1;",
                 "lean_pocketfft(lean_fft_c2c, shape, in_stride, between_stride, first, false, in, part, T(1));",
                 "lean_pocketfft(lean_fft_c2r, shape, between_stride, out_stride, only_last, false, in, part, fct);"):
        assert said in helper, said
    # the split is chosen by the transform's own shape (the output's for complex to real), so no part reaches past it
    assert "for (const auto d : c10::irange(static_cast<int64_t>(shape.size()))) {" in helper
    assert "#include <ATen/native/cpu/LeanFFT.h>" in text and "\nDEFINE_DISPATCH(lean_pocketfft_stub);\n" in text
    # no pocketfft call of its own and no thread count of pocketfft's left in the transforms
    assert "pocketfft::c2r(" not in text and "pocketfft::r2c(" not in text and "pocketfft::c2c(" not in text
    assert "nthreads" not in text
    for kind in ("float", "double"):
        assert f"lean_c2r<{kind}>(self, out, dim, compute_fct<{kind}>(out, dim, normalization));" in text
        assert f"lean_r2c<{kind}>(self, out, dim, compute_fct<{kind}>(self, dim, normalization));" in text
        assert f"lean_c2c<{kind}>(self, out, dim, forward, compute_fct<{kind}>(self, dim, normalization));" in text
    assert all(p["new"].isascii() and max(len(line) for line in p["new"].splitlines()) <= 120 for p in patches)
    assert "the very bits the whole call gives" in patches[1]["why"] and "at::parallel_for" in patches[1]["why"]


def test_pocketfft_takes_its_vector_path_under_msvc_for_the_recipe_s_kernel_alone(lean, recipe, tmp_path):
    """pocketfft (BSD-3-Clause) turns its vector path on for gcc and clang alone: the recipe's patches give MSVC one
    with its intrinsics - 4 floats with SSE2, 8 with AVX - where the includer asks for it (the recipe's LeanPocketfft.h
    alone, never SpectralOps.cpp's own include), each operation one instruction on every lane, no fused
    multiply-add."""
    patches = [p for p in recipe["patches"] if p["file"] == POCKETFFT]
    assert len(patches) == 3
    text = _patched(lean, patches, tmp_path)[POCKETFFT]
    asked = ("#if defined(POCKETFFT_LEAN_MSVC_VECTORS) && defined(_MSC_VER) && !defined(__clang__) && "
             "defined(_M_X64)\n#define POCKETFFT_LEAN_MSVC\n#include <immintrin.h>\n#endif")
    assert asked in text
    assert ("#if defined(POCKETFFT_LEAN_MSVC)\n#undef POCKETFFT_NO_VECTORS\n#if defined(__AVX__)\n"
            "template<> struct VLEN<float> { static constexpr size_t val=8; };\n"
            "template<> struct VLEN<double> { static constexpr size_t val=4; };\n#else\n"
            "template<> struct VLEN<float> { static constexpr size_t val=4; };\n"
            "template<> struct VLEN<double> { static constexpr size_t val=2; };\n#endif\n#endif") in text
    for said in ("POCKETFFT_LEAN_VEC(lean_vfloat, float, __m256, _mm256_set1_ps, _mm256_add_ps, _mm256_sub_ps, "
                 "_mm256_mul_ps,", "POCKETFFT_LEAN_VEC(lean_vfloat, float, __m128, _mm_set1_ps, _mm_add_ps, "
                 "_mm_sub_ps, _mm_mul_ps, _mm_xor_ps)", "template<> struct VTYPE<float> { using type = lean_vfloat; };",
                 "name operator-() const { return name(flip(v, set1(T(-0.0)))); }",
                 "#elif !defined(POCKETFFT_NO_VECTORS)\ntemplate<> struct VTYPE<float>"):
        assert said in text, said
    # each lane gets the scalar path's operations: no fused multiply-add, no approximation, no reordering flag
    added = "".join(p["new"] for p in patches) + "".join(f["text"] for f in recipe["files"])
    for never in ("fmadd", "fmsub", "_mm256_rcp", "_mm_rcp", "fp:fast", "fp:contract"):
        assert never not in added, never
    # SpectralOps.cpp's own include of pocketfft asks for nothing: its vector path is the recipe's kernel's alone
    spectral = "".join(p["new"] for p in recipe["patches"] if p["file"] == SPECTRAL_OPS)
    assert "POCKETFFT_LEAN_MSVC_VECTORS" not in spectral


def test_the_recipe_s_kernel_is_built_for_each_cpu_capability_with_pocketfft_s_folder(lean, recipe, tmp_path):
    """The recipe's own files: the dispatch's declaration, pocketfft for one CPU capability in a namespace of its own
    (so that no function built with AVX2 stands in for one built without) and the kernel ATen's codegen builds once
    for each capability; the patch of caffe2/CMakeLists.txt gives each copy pocketfft's folder."""
    files = {f["file"]: f for f in recipe["files"]}
    assert list(files) == ["aten/src/ATen/native/cpu/LeanFFT.h", "aten/src/ATen/native/cpu/LeanPocketfft.h",
                           "aten/src/ATen/native/cpu/LeanFFTKernel.cpp"]
    assert all(f["why"].strip() and f["text"].isascii() and f["text"].endswith("\n")
               and max(len(line) for line in f["text"].splitlines()) <= 120 for f in files.values())
    header = files["aten/src/ATen/native/cpu/LeanFFT.h"]["text"]
    assert "DECLARE_DISPATCH(lean_pocketfft_fn, lean_pocketfft_stub)" in header
    assert "enum LeanFFTKind : int { lean_fft_r2c = 0, lean_fft_c2r = 1, lean_fft_c2c = 2 };" in header
    pocket = files["aten/src/ATen/native/cpu/LeanPocketfft.h"]["text"]
    for said in ("#ifndef LEAN_POCKETFFT_SCALAR\n#define POCKETFFT_LEAN_MSVC_VECTORS\n#endif",
                 "#define POCKETFFT_CACHE_SIZE 16",
                 "#define pocketfft LEAN_POCKETFFT_CAT(lean_pocketfft_, CPU_CAPABILITY)",
                 "#include <pocketfft_hdronly.h>", "#undef pocketfft",
                 "void lean_pocketfft_kernel(int kind, bool is_double,"):
        assert said in pocket, said
    kernel = files["aten/src/ATen/native/cpu/LeanFFTKernel.cpp"]["text"]
    assert "#if AT_POCKETFFT_ENABLED()" in kernel
    assert "REGISTER_DISPATCH(lean_pocketfft_stub, &lean_pocketfft_kernel)" in kernel
    (patch,) = [p for p in recipe["patches"] if p["file"] == CAFFE2]
    cmake = _patched(lean, [patch], tmp_path)[CAFFE2]
    assert ("  foreach(_lean_capability DEFAULT AVX2 AVX512)\n    set_source_files_properties(\n"
            "        \"${CMAKE_BINARY_DIR}/aten/src/ATen/native/cpu/LeanFFTKernel.cpp.${_lean_capability}.cpp\"\n"
            "        PROPERTIES INCLUDE_DIRECTORIES \"${POCKETFFT_INCLUDE_DIR}\")") in cmake
    # written into torch's source by prepare, before CMake globs ATen's kernels; a second run leaves them; a file of
    # that name with another text stops it
    src = tmp_path / "src"
    done = lean.add_files(src, recipe["files"])
    assert done[0] == f"aten/src/ATen/native/cpu/LeanFFT.h: added, {len(header.splitlines())} lines"
    assert (src / "aten/src/ATen/native/cpu/LeanFFTKernel.cpp").read_bytes() == kernel.encode("utf-8")
    assert lean.add_files(src, recipe["files"]) == [f"{name}: already there" for name in files]
    (src / "aten/src/ATen/native/cpu/LeanFFT.h").write_text("// torch's own\n", "utf-8")
    with pytest.raises(lean.LeanError, match="another text"):
        lean.add_files(src, recipe["files"])
    source = TOOL.read_text("utf-8")
    assert source.index('facts["patched"] = apply_patches(') < source.index('facts["added"] = add_files(src, ')


def test_the_fft_split_fails_the_check_on_any_difference_and_its_times_are_findings(lean):
    split = {"threads": 4, "identical": {"LaMa's rfftn (1, 192, 32, 33)": True, "1-D rfft (999)": True},
             "round_trip_max_error": 4.8e-7, "pairs_s": {"(1, 192, 32, 33)": {"1": 0.18, "4": 9.5}}}
    assert lean.fft_split_problems(split) == []
    assert lean.fft_split_problems({**split, "identical": {**split["identical"], "1-D rfft (999)": False}}) == [
        "the FFT's split over 4 threads is not bit-identical to one thread: 1-D rfft (999)"]
    assert lean.fft_split_problems({**split, "threads": 1}) == [
        "the FFT's split was not tried: torch has 1 thread here"]
    assert lean.fft_split_problems({**split, "round_trip_max_error": 0.01}) == [
        "wrong numbers: the FFT's round trip on LaMa's shape is off by 0.01"]
    assert lean.fft_split_problems({**split, "round_trip_max_error": float("nan")})
    for nothing in (None, {}, {**split, "identical": {}}):
        assert lean.fft_split_problems(nothing) == ["the FFT's split was not compared between one thread and all"]
    source = TOOL.read_text("utf-8")
    assert 'problems += fft_split_problems(ran.get("fft_split"))' in source


def test_the_kernel_s_sse2_build_must_give_the_processor_s_build_s_bits(lean):
    same = {"a": "1" * 64, "b": "2" * 64}
    found = {"processor": {"capability": "AVX2", "digests": same, "pairs_s": {}},
             "default": {"capability": "DEFAULT", "asked": "default", "digests": dict(same), "pairs_s": {}}}
    assert lean.fft_capability_problems(found) == []
    apart = {**found, "default": {**found["default"], "digests": {**same, "b": "3" * 64}}}
    assert lean.fft_capability_problems(apart) == [
        "the FFT kernel's DEFAULT build (SSE2) and the processor's (AVX2) are not bit-identical: b"]
    assert lean.fft_capability_problems({**found, "default": {**found["default"], "capability": "AVX2"}}) == [
        "ATEN_CPU_CAPABILITY=default gave torch's AVX2 kernels, not DEFAULT: the FFT kernel's builds were not compared"]
    assert lean.fft_capability_problems({**found, "processor": {**found["processor"], "capability": "DEFAULT"}}) == [
        "this processor takes torch's DEFAULT kernels: the FFT kernel's vector builds were not compared"]
    assert lean.fft_capability_problems({**found, "default": {"error": "exit code 0x1: OSError"}}) == [
        "the FFT kernel's builds were not compared (default: exit code 0x1: OSError)"]
    assert lean.fft_capability_problems(None) == ["the FFT kernel's builds were not compared"]
    source = TOOL.read_text("utf-8")
    assert 'problems += fft_capability_problems(ran["fft_capability"])' in source
    assert "a product of one row is off by" in source and "apart <= 1e-4" in source


def test_the_wheel_s_check_compares_the_fft_split_bit_for_bit_and_times_lama_s_pairs(lean):
    smoke = lean.SMOKE
    for said in ("torch.set_num_threads(1)\nalone = {name: case() for name, case in cases.items()}",
                 "torch.set_num_threads(everyone)\nout[\"fft_split\"]", "torch.equal(bits(alone[name]), bits(case()))",
                 "torch.int64 if t.element_size() == 8 else torch.int32", "for _ in range(36):",
                 '"round_trip_max_error"', '"pairs_s"', "torch.rand(1, 192, 32, 33", "torch.rand(1, 192, 64, 66",
                 "counts = sorted({1, 2, everyone, os.cpu_count() or 1})", 'out["capability"]',
                 "for k, n in ((768, 768), (768, 6822), (3072, 768), (768, 3072)):"):
        assert said in smoke, said
    # the shapes asked for: LaMa's (window and tiled), 1-D, 3-D, odd lengths, a batch of one, inputs not contiguous
    for case in ("LaMa's rfftn", "LaMa's irfftn", "1-D rfft (999)", "3-D fftn", "odd lengths", "batch of one",
                 "permuted", "every other channel and column", "irfftn of a permuted spectrum", "expanded", "double"):
        assert case in smoke, case
    assert smoke.index('out["fft_split"]') < smoke.index("torch.set_num_threads(2)")
    # the kernel's builds: the same cases, one thread, a digest each
    bits = lean.FFT_BITS
    assert lean.FFT_CASES in smoke and lean.FFT_CASES in bits
    assert "hashlib.sha256(bits(case()).numpy().tobytes()).hexdigest()" in bits and "torch.set_num_threads(1)" in bits


@pytest.mark.skipif(sys.platform != "win32", reason="the check's run reads Windows' commit charge")
def test_the_check_s_run_of_torch_gives_the_fft_split_s_facts(lean, tmp_path):
    """`SMOKE` as the check runs it, here with the torch of the test's environment (the split itself is the lean
    wheel's, proven on the runner): one fact a case, the threads, the round trip, the times and the products of one
    row; `FFT_BITS` with torch's choice of kernels and with ATen's DEFAULT ones."""
    pytest.importorskip("torch")
    import os
    import subprocess

    r = subprocess.run([sys.executable, "-I", "-c", lean.SMOKE], capture_output=True, text=True, cwd=tmp_path,
                       env={**os.environ, "CUDA_VISIBLE_DEVICES": "-1"}, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    ran = json.loads(r.stdout.strip().splitlines()[-1])
    split = ran["fft_split"]
    assert len(split["identical"]) == 17 and all(isinstance(v, bool) for v in split["identical"].values())
    assert split["round_trip_max_error"] < 1e-4 and set(split["pairs_s"]) == {"(1, 192, 32, 33)", "(1, 192, 64, 66)"}
    counts = {str(n) for n in {1, 2, split["threads"], os.cpu_count() or 1}}
    assert all(set(t) == counts for t in split["pairs_s"].values())
    assert set(ran["linear_one_row_us"]) == {"[1,768]x[768,768]", "[1,768]x[768,6822]", "[1,3072]x[3072,768]",
                                             "[1,768]x[768,3072]"}
    assert all(v > 0 for v in ran["linear_one_row_us"].values()) and ran["linear_one_row_relative_error"] < 1e-4
    assert ran["capability"] in ("DEFAULT", "AVX2", "AVX512")
    found = lean.fft_capability(Path(sys.executable), tmp_path)
    assert found["default"]["capability"] == "DEFAULT" and found["default"]["asked"] == "default"
    assert set(found["processor"]["digests"]) == set(split["identical"])
    assert all(re.fullmatch(r"[0-9a-f]{64}", d) for d in found["default"]["digests"].values())


# ------------------------------------------------------------------------------------------------- the probe
COMPILE_COMMANDS = [
    {"directory": "C:\\lt\\cfg", "file": "C:\\lt\\src\\aten\\src\\ATen\\native\\mkl\\SpectralOps.cpp",
     "command": "C:\\lt\\sccache.exe C:\\PROGRA~1\\MSVC\\bin\\cl.exe /nologo /TP -DAT_PER_OPERATOR_HEADERS "
                "-IC:\\lt\\src\\aten\\src -IC:\\lt\\src\\third_party\\pocketfft\\ /DWIN32 /EHsc /O2 -MD "
                "/Fo\"caffe2\\CMakeFiles\\torch_cpu.dir\\SpectralOps.cpp.obj\" /FdTARGET_COMPILE_PDB /FS -c "
                "C:\\lt\\src\\aten\\src\\ATen\\native\\mkl\\SpectralOps.cpp"},
    {"directory": "C:\\lt\\cfg", "file": "C:\\lt\\cfg\\aten\\src\\ATen\\native\\cpu\\LeanFFTKernel.cpp.AVX2.cpp",
     "command": "C:\\PROGRA~1\\MSVC\\bin\\cl.exe /nologo /TP -DCAFFE2_BUILD_MAIN_LIB \"-DNAME=\\\"a b\\\"\" "
                "-IC:\\lt\\src\\aten\\src -IC:/lt/src/third_party/pocketfft/ /O2 -MD /fp:strict /arch:AVX2 "
                "/DCPU_CAPABILITY=AVX2 /DCPU_CAPABILITY_AVX2 /Fox.obj /Fdx.pdb /FS -c "
                "C:\\lt\\cfg\\aten\\src\\ATen\\native\\cpu\\LeanFFTKernel.cpp.AVX2.cpp"},
    {"directory": "C:\\lt\\cfg", "file": "C:\\lt\\cfg\\aten\\src\\ATen\\native\\cpu\\LeanFFTKernel.cpp.DEFAULT.cpp",
     "command": "C:\\PROGRA~1\\MSVC\\bin\\cl.exe /nologo /TP -IC:\\lt\\src\\aten\\src /O2 -MD /fp:strict "
                "/DCPU_CAPABILITY=DEFAULT /DCPU_CAPABILITY_DEFAULT /Fox.obj -c "
                "C:\\lt\\cfg\\aten\\src\\ATen\\native\\cpu\\LeanFFTKernel.cpp.DEFAULT.cpp"},
    {"directory": "C:\\lt\\cfg", "file": "C:\\lt\\src\\aten\\src\\ATen\\native\\cpu\\Activation.cpp",
     "command": "cl.exe /c Activation.cpp"},
]


def test_the_probe_takes_each_file_s_flags_from_the_configuration(lean, tmp_path):
    assert lean.split_command('cl "/DA=\\"x y\\"" C:\\a\\b\\ "C:\\c d\\\\" e') == [
        "cl", '/DA="x y"', "C:\\a\\b\\", "C:\\c d\\", "e"]
    (tmp_path / "compile_commands.json").write_text(json.dumps(COMPILE_COMMANDS), "utf-8")
    entries = lean.compile_entries(tmp_path)
    assert sorted(entries) == ["AVX2", "DEFAULT", "SpectralOps"]  # (no AVX512 copy here; Activation.cpp not taken)
    compiler, flags = lean.compiler_and_flags(entries["SpectralOps"]["args"], entries["SpectralOps"]["file"])
    # the compiler after its launcher; nothing that names the object, its debug files or the source kept
    assert compiler == "C:\\PROGRA~1\\MSVC\\bin\\cl.exe"
    assert flags == ["/nologo", "/TP", "-DAT_PER_OPERATOR_HEADERS", "-IC:\\lt\\src\\aten\\src",
                     "-IC:\\lt\\src\\third_party\\pocketfft\\", "/DWIN32", "/EHsc", "/O2", "-MD"]
    compiler, flags = lean.compiler_and_flags(entries["AVX2"]["args"], entries["AVX2"]["file"])
    assert '-DNAME="a b"' in flags and "/fp:strict" in flags and "/arch:AVX2" in flags
    assert not [f for f in flags if f.startswith(("/Fo", "/Fd", "-c")) or f.endswith(".AVX2.cpp")]
    # pocketfft's folder, however CMake writes it, for each copy of the kernel
    assert lean.includes_folder(entries["AVX2"]["args"], "third_party/pocketfft")
    assert lean.includes_folder(entries["SpectralOps"]["args"], "third_party/pocketfft")
    assert not lean.includes_folder(entries["DEFAULT"]["args"], "third_party/pocketfft")
    with pytest.raises(lean.LeanError, match="configure first"):
        lean.compile_entries(tmp_path / "nothing")


def _probe_facts(lean) -> dict:
    builds = {label: {"state": "ran", "lanes": list(lanes), "flags": ["/O2"], "cases": 22,
                      "pairs_s": {"(1, 192, 32, 33)": 0.2},
                      **({} if label == "REF" else {"identical": 22, "differ": []})}
              for label, (_base, _extra, lanes) in lean.PROBE_BUILDS.items()}
    return {"compiler": "Microsoft (R) C/C++ Optimizing Compiler Version 19.40", "minutes": 9.5,
            "found": ["AVX2", "AVX512", "DEFAULT", "SpectralOps"],
            "pocketfft_folder": {"DEFAULT": True, "AVX2": True, "AVX512": True},
            "codegen": {"state": "done", "minutes": 2.1},
            "torch_files": {name: {"state": "compiled"} for name in ("SpectralOps", "DEFAULT", "AVX2", "AVX512")},
            "builds": builds}


def test_the_probe_stops_the_run_on_a_bit_apart_and_on_a_file_that_does_not_compile(lean):
    facts = _probe_facts(lean)
    assert lean.probe_problems(facts) == []
    assert lean.PROBE_BUILDS["REF"] == ("SpectralOps", ["/DLEAN_PROBE_REF"], (1, 1))
    assert lean.PROBE_BUILDS["SCALAR"] == ("DEFAULT", ["/DLEAN_POCKETFFT_SCALAR"], (1, 1))
    assert [lean.PROBE_BUILDS[c][2] for c in ("DEFAULT", "AVX2", "AVX512")] == [(4, 2), (8, 4), (8, 4)]
    # a processor without AVX-512 cannot run that build: said, no problem (ATen gives such a processor AVX2's kernel)
    facts["builds"]["AVX512"] = {"state": "not run: this processor has no AVX512"}
    assert lean.probe_problems(facts) == []
    facts["builds"]["AVX2"] = {**facts["builds"]["AVX2"], "identical": 21,
                               "differ": ["lama_window_c2r (3 of 202752 words)"]}
    facts["builds"]["DEFAULT"] = {**facts["builds"]["DEFAULT"], "lanes": [1, 1]}
    facts["builds"]["SCALAR"] = {"state": "did not compile", "said": "error C2719"}
    facts["torch_files"]["SpectralOps"] = {"state": "failed", "said": "error C2065: 'half_sizes'"}
    facts["pocketfft_folder"]["AVX2"] = False
    facts["found"] = ["AVX2", "SpectralOps"]
    assert lean.probe_problems(facts) == [
        "the configuration compiles no aten/src/ATen/native/cpu/LeanFFTKernel.cpp.DEFAULT.cpp: ATen's code "
        "generation did not take the recipe's LeanFFTKernel.cpp",
        "LeanFFTKernel.cpp.AVX2.cpp is not given pocketfft's folder (the recipe's patch of caffe2/CMakeLists.txt)",
        "aten/src/ATen/native/mkl/SpectralOps.cpp does not compile: error C2065: 'half_sizes'",
        "the probe's SCALAR build did not compile: error C2719",
        "the probe's DEFAULT build has [1, 1] lanes (floats, doubles), not [4, 2]",
        "pocketfft's AVX2 build is not bit for bit its scalar path (REF): lama_window_c2r (3 of 202752 words)"]
    # a file that needs a header the build makes elsewhere is not proven, not a problem
    facts = _probe_facts(lean)
    facts["torch_files"]["DEFAULT"] = {"state": "not proven: it needs a header the build makes", "said": "C1083"}
    assert lean.probe_problems(facts) == []


def test_the_probe_compares_each_build_s_results_with_ref_s_bit_for_bit(lean, tmp_path):
    one, two = b"\0\0\0\1", b"\0\0\0\2"
    for label, data in (("REF", one * 4), ("AVX2", one * 4), ("DEFAULT", one * 3 + two)):
        for case in ("a", "b"):
            (tmp_path / f"{label}-{case}.bin").write_bytes(data if case == "a" else b"\7" * 8)
    assert lean.probe_outputs(tmp_path, "AVX2") == (["a", "b"], [])
    assert lean.probe_outputs(tmp_path, "DEFAULT") == (["b"], ["a (1 of 4 words)"])
    assert lean.probe_outputs(tmp_path, "SCALAR") == ([], ["a (its size)", "b (its size)"])


def test_the_probe_s_program_is_revision_4_s_calls_against_the_recipe_s_kernel(lean, recipe):
    cpp = lean.PROBE_CPP
    assert cpp.isascii() and max(len(line) for line in cpp.splitlines()) <= 120
    # REF: pocketfft's own calls with SpectralOps.cpp's flags (its scalar path); else the very header the build takes
    for said in ("#ifdef LEAN_PROBE_REF\n#include <pocketfft_hdronly.h>\n#else\n"
                 "#include <ATen/native/cpu/LeanPocketfft.h>",
                 "pocketfft::r2c(shape, si, so, axes, true, in, out, fct);",
                 "pocketfft::c2r(shape, si, so, axes, false, in, out, fct);",
                 "lean_pocketfft_kernel(2, is_double, half, si, between, shape_v(axes.begin(), axes.end() - 1), "
                 "false,",
                 "lean_pocketfft_kernel(1, is_double, shape, between, so, shape_v{axes.back()}, false, tmp.data(), "
                 "out,"):
        assert said in cpp, said
    cases = re.findall(r'^      \{"(\w+)", (R2C|C2R|C2C), (true|false),', cpp, re.M)
    assert len(cases) == 22 and len({c[0] for c in cases}) == 22
    assert {"lama_window_r2c", "lama_window_c2r", "lama_tiled_r2c", "lama_tiled_c2r", "c2c_bluestein_1009",
            "c2r_three_axes", "r2c_channels_last", "r2c_expanded", "double_c2r"} <= {c[0] for c in cases}
    # the kernel's call in SpectralOps.cpp and the probe's are the same two calls for complex to real
    helper = next(p["new"] for p in recipe["patches"] if "lean_fft_parts" in p["new"])
    assert "first, false, in, part, T(1));" in helper and "only_last, false, in, part, fct);" in helper


def test_the_probe_s_summary_says_each_build(lean, tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    facts = _probe_facts(lean)
    facts["builds"]["AVX512"] = {"state": "not run: this processor has no AVX512", "flags": ["/arch:AVX512"]}
    facts["problems"] = []
    (logs / "probe.json").write_text(json.dumps(facts), "utf-8")
    text = lean.summary(logs, "Lean torch, configure")
    assert ("- probe before the build (Microsoft (R) C/C++ Optimizing Compiler Version 19.40): 0 problems in 9.5 min; "
            "pocketfft's vector path against its scalar path as revision 4 called it (REF), each of 22 cases bit for "
            "bit:") in text
    assert ("  - AVX2 (/O2): ran, 8 floats or 4 doubles a step, 22 cases identical; LaMa's 36 FFT pairs with one "
            "thread 0.2 s on (1, 192, 32, 33)") in text
    assert "  - AVX512 (/arch:AVX512): not run: this processor has no AVX512" in text
    assert ("  - torch's files compiled as the build will, after ATen's code generation (done in 2.1 min): "
            "SpectralOps.cpp compiled; LeanFFTKernel.cpp.DEFAULT.cpp compiled;") in text


def test_the_build_s_configuration_is_judged_once_its_summary_stands_whole_in_the_log(lean, tmp_path):
    part = "-- ******** Summary ********\n--   USE_CUDA              : 0\n"
    assert not lean.configured("") and not lean.configured(part)
    # an earlier configuration's end (a sub-project's) is not torch's
    assert not lean.configured("-- Configuring done (1.0s)\n" + part)
    assert lean.configured(part + "--   USE_OPENMP            : 1\n-- Configuring done (39.9s)\n")
    # and the log is written line by line, so that the watcher reads what has been said
    log, seen = tmp_path / "log.txt", []
    code = "import time; print('first', flush=True); time.sleep(60)"

    def watch():
        seen.append(log.read_text("utf-8"))
        return "enough" if "first" in seen[-1] or len(seen) > 40 else None

    assert lean.run_logged([sys.executable, "-c", code], None, tmp_path, log, watch=watch, every_s=0.5)[0] == "refused"
    assert "first" in seen[-1]


def test_a_build_is_stopped_in_good_time_and_said_cut(lean, tmp_path):
    import time

    log = tmp_path / "logs" / "x.log"
    state, code = lean.run_logged([sys.executable, "-c", "import time; print('begun', flush=True); time.sleep(60)"],
                                  None, tmp_path, log, stop_at=time.time() + 2)
    assert (state, code) == ("cut", -1) and "begun" in log.read_text("utf-8")
    state, code = lean.run_logged([sys.executable, "-c", "import sys; sys.exit(3)"], None, tmp_path, log)
    assert (state, code) == ("failed", 3)
    state, _ = lean.run_logged([sys.executable, "-c", "import time; time.sleep(60)"], None, tmp_path, log,
                               watch=lambda: "USE_MKL is ON", every_s=0.5)
    assert state == "refused" and "Stopped: USE_MKL is ON" in log.read_text("utf-8")
    assert lean.run_logged([sys.executable, "-c", "pass"], None, tmp_path, log) == ("done", 0)


# ------------------------------------------------------------------------------------------------- the wheel
def _record(z: zipfile.ZipFile) -> dict[str, tuple[str, str]]:
    name = next(n for n in z.namelist() if n.endswith(".dist-info/RECORD"))
    return {row[0]: (row[1], row[2]) for row in csv.reader(io.StringIO(z.read(name).decode("utf-8")))}


def _wheel(path: Path, files: dict[str, bytes]) -> Path:
    info = "torch-2.15.0+lean.dist-info"
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
        z.writestr(f"{info}/RECORD", "stale,,\n")
    return path


def test_the_wheel_is_rewritten_without_what_is_for_building_against_torch_and_with_a_true_record(lean, recipe,
                                                                                                   tmp_path):
    drop = recipe["wheel"]["drop"]
    for name in ("torch/include/ATen/ATen.h", "torch/share/cmake/Torch/TorchConfig.cmake", "torch/lib/torch_cpu.lib",
                 "torch/bin/protoc.exe", "torch/lib/c10.pdb", "torch/lib/x/y.PDB"):
        assert lean.dropped(name, drop), name
    for name in ("torch/lib/torch_cpu.dll", "torch/_C.cp313-win_amd64.pyd", "torch/__init__.py",
                 "torch-2.15.0+lean.dist-info/licenses/LICENSE", "torch/utils/cpp_extension.py"):
        assert not lean.dropped(name, drop), name
    source = _wheel(tmp_path / "torch-2.15.0+lean-cp313-cp313-win_amd64.whl",
                    {"torch/__init__.py": b"x = 1\n", "torch/include/a.h": b"int a;\n", "torch/lib/torch_cpu.lib": b"L",
                     "torch/lib/torch_cpu.dll": b"MZ", "torch-2.15.0+lean.dist-info/METADATA": b"Name: torch\n"})
    out = tmp_path / "final" / source.name
    out.parent.mkdir()
    done = lean.rewrite_wheel(source, out, lambda n: lean.dropped(n, drop),
                              {"torch/lib/openblas.dll": b"MZ blas", "torch/lib/torch_cpu.dll": b"MZ new"})
    assert done["dropped"] == 2 and done["added"] == ["torch/lib/openblas.dll", "torch/lib/torch_cpu.dll"]
    with zipfile.ZipFile(out) as z:
        names = set(z.namelist())
        record = _record(z)
        assert names == {"torch/__init__.py", "torch/lib/torch_cpu.dll", "torch/lib/openblas.dll",
                         "torch-2.15.0+lean.dist-info/METADATA", "torch-2.15.0+lean.dist-info/RECORD"}
        assert z.read("torch/lib/torch_cpu.dll") == b"MZ new"  # (one of the same name replaced)
        for name in names - {"torch-2.15.0+lean.dist-info/RECORD"}:
            data = z.read(name)
            digest = "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            assert record[name] == (digest, str(len(data))), name
        assert record["torch-2.15.0+lean.dist-info/RECORD"] == ("", "")


def test_its_dlls_are_checked_from_their_headers(lean, store_tests, tmp_path):
    pe = store_tests._pe
    lib = tmp_path / "w" / "torch" / "lib"
    llvm = {"CompanyName": "LLVM", "ProductName": "LLVM* OpenMP* Runtime Library"}
    pe(lib / "libomp.dll", {"kernel32.dll": ["GetTickCount"]}, exports=["omp_set_num_threads", "__kmpc_fork_call"])
    pe(lib / "libiomp5md.dll", forwards={"omp_set_num_threads": "libomp.omp_set_num_threads"})
    pe(lib / "openblas.dll", {"libomp.dll": ["__kmpc_fork_call"], "vcruntime140.dll": ["memset"]}, exports=["sgemm_"])
    pe(lib / "c10.dll", {"msvcp140.dll": ["x"], "vcruntime140_1.dll": ["__CxxFrameHandler4"]}, exports=["c10"])
    pe(lib / "torch_cpu.dll", {"c10.dll": ["c10"], "libomp.dll": ["__kmpc_fork_call"], "openblas.dll": ["sgemm_"],
                               "api-ms-win-crt-runtime-l1-1-0.dll": ["exit"], "msvcp140_atomic_wait.dll": ["y"]})
    pe(tmp_path / "w" / "torch" / "_C.cp313-win_amd64.pyd", {"torch_python.dll": ["init"], "python313.dll": ["Py"]})
    pe(lib / "torch_python.dll", {"torch_cpu.dll": ["a"]}, exports=["init"])
    says = lambda path: llvm if path.name == "libomp.dll" else {}  # noqa: E731
    system = lambda dll: dll in ("kernel32.dll",)  # noqa: E731
    problems, facts = lean.wheel_problems(tmp_path / "w", system=system, says=says)
    assert problems == []
    assert facts["vc_runtime"] == {"msvcp140.dll": ["torch/lib/c10.dll"],
                                   "msvcp140_atomic_wait.dll": ["torch/lib/torch_cpu.dll"],
                                   "vcruntime140.dll": ["torch/lib/openblas.dll"],
                                   "vcruntime140_1.dll": ["torch/lib/c10.dll"]}
    assert set(facts["linker"]) == {"torch/lib/libomp.dll", "torch/lib/libiomp5md.dll", "torch/lib/openblas.dll",
                                    "torch/lib/c10.dll", "torch/lib/torch_cpu.dll", "torch/lib/torch_python.dll",
                                    "torch/_C.cp313-win_amd64.pyd"}
    assert facts["openmp_files"] == {"torch/lib/libomp.dll": "LLVM", "torch/lib/libiomp5md.dll": "LLVM"}
    # Microsoft's OpenMP, Intel's, oneMKL: each said; an import that is nowhere said
    pe(lib / "dnnl.dll", {"vcomp140.dll": ["_vcomp_fork"], "mkl_rt.2.dll": ["x"], "nowhere.dll": ["y"]})
    (lib / "fbgemm.dll").write_bytes((lib / "c10.dll").read_bytes() + b"Intel(R) oneAPI Math Kernel Library")
    problems, _facts = lean.wheel_problems(tmp_path / "w", system=system, says=says)
    for said in ("torch/lib/dnnl.dll imports vcomp140.dll", "torch/lib/dnnl.dll imports mkl_rt.2.dll",
                 "torch/lib/dnnl.dll imports nowhere.dll, which is neither in the wheel nor Windows'",
                 "torch/lib/fbgemm.dll holds oneMKL's own strings: Intel(R) oneAPI Math Kernel Library"):
        assert any(p.startswith(said) for p in problems), (said, problems)
    # torch's library on Microsoft's LLVM runtime rather than LLVM's own
    pe(lib / "torch_cpu.dll", {"c10.dll": ["c10"], "libomp140.x86_64.dll": ["__kmpc_fork_call"],
                               "openblas.dll": ["sgemm_"]})
    problems, _facts = lean.wheel_problems(tmp_path / "w", system=system, says=says)
    assert "torch/lib/torch_cpu.dll imports libomp140.x86_64.dll" in problems
    assert any(p.startswith("torch_cpu.dll does not import LLVM's libomp.dll") for p in problems)


def test_each_dll_s_linker_version_is_read_from_its_header_and_onemkl_by_its_own_strings(store_tests, tmp_path):
    native = _load("msix_native", ROOT / "tools" / "msix_native.py")
    path = store_tests._pe(tmp_path / "a.dll", {"kernel32.dll": ["x"]}, linker=(14, 40))
    assert native.pe_info(path).linker == "14.40"
    assert native.mkl_marks(path) == []
    path.write_bytes(path.read_bytes() + b"\0MKL_CBWR\0MKL_ENABLE_INSTRUCTIONS\0MKL_NUM_THREADS")
    assert native.mkl_marks(path) == ["MKL_CBWR", "MKL_ENABLE_INSTRUCTIONS"]  # (torch's own MKL_NUM_THREADS is none)


def test_the_forbidden_imports_and_the_job_summary(lean, tmp_path):
    for dll in ("vcomp140.dll", "VCOMP140D.DLL", "libomp140.x86_64.dll", "libiomp5md.dll", "mkl_rt.2.dll",
                "tbb12.dll"):
        assert lean.FORBIDDEN_IMPORT.fullmatch(dll), dll
    for dll in ("libomp.dll", "msvcp140.dll", "openblas.dll", "vcruntime140_1.dll", "torch_cpu.dll"):
        assert not lean.FORBIDDEN_IMPORT.fullmatch(dll), dll
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "build.json").write_text(json.dumps({"state": "cut", "minutes": 300.5, "jobs": 4,
                                                 "toolset": "14.40.33807", "wheel": ""}), "utf-8")
    (logs / "check.json").write_text(json.dumps({
        "run": {"import_s": 1.2, "commit_mib": {"before_import": 12.0, "after_import": 400.5, "after_matmul": 440.0},
                "openblas": {"threads": 4, "config": "OpenBLAS 0.3.34 DYNAMIC_ARCH"}, "openblas_buffer_mib": 32,
                "threads": 2, "capability": "AVX2",
                "fft_split": {"threads": 4, "identical": {"a": True, "b": False, "c": True},
                              "round_trip_max_error": 4.8e-7,
                              "pairs_s": {"(1, 192, 32, 33)": {"1": 0.18, "4": 0.05},
                                          "(1, 192, 64, 66)": {"1": 0.7, "4": 0.2}}},
                "fft_capability": {"processor": {"capability": "AVX2", "digests": {"a": "1", "b": "2"}},
                                   "default": {"capability": "DEFAULT", "digests": {"a": "1", "b": "3"},
                                               "pairs_s": {"(1, 192, 32, 33)": {"1": 0.06, "2": 0.03}}}},
                "linear_one_row_us": {"[1,768]x[768,768]": 120.5, "[1,768]x[768,6822]": 900.0},
                "linear_one_row_relative_error": 2e-7},
        "problems": [], "wheel": {"bytes": 120e6, "unpacked_bytes": 300e6}, "linker_versions": {"14.40": 12},
        "vc_runtime": {"msvcp140.dll": ["torch/lib/c10.dll"]},
        "vc_runtime_in_framework": {"14.0.33728.0": {"msvcp140.dll": "14.40.33810.0"}}}), "utf-8")
    text = lean.summary(logs, "Lean torch, build 1")
    assert text.startswith("### Lean torch, build 1\n") and "- build: cut after 300.5 min" in text
    assert "goes on from it" in text and '- linker versions: {"14.40": 12}' in text
    assert ("- commit charge: 12.0 MiB before `import torch`, 400.5 after it, 440.0 after a matrix product; OpenBLAS "
            "keeps buffers for 4 threads, 32 MiB each (OpenBLAS 0.3.34 DYNAMIC_ARCH)") in text
    assert 'imports msvcp140.dll: 1 files (torch/lib/c10.dll); the Store\'s framework here: {"14.0.33728.0": ' \
           '"14.40.33810.0"}' in text
    assert ("- FFT split over 4 threads: 2 of 3 cases bit-identical to 1 thread (not: b); LaMa's 36 rfftn/irfftn "
            "pairs, AVX2 kernel, on (1, 192, 32, 33) 0.18 s with 1 thread, 0.05 s with 4; on (1, 192, 64, 66) 0.7 s "
            "with 1 thread, 0.2 s with 4; round trip off by 4.8e-07") in text
    assert ("- FFT kernel's builds, one thread: AVX2 (as torch chooses) and DEFAULT (ATEN_CPU_CAPABILITY=default, "
            "SSE2) 1 of 2 cases bit-identical; LaMa's 36 pairs with DEFAULT on (1, 192, 32, 33) 0.06 s with 1 thread, "
            "0.03 s with 2") in text
    assert ("- products of one row (OpenBLAS's GEMM_GEMV_FORWARD), microseconds a call with 2 threads: "
            "[1,768]x[768,768] 120.5, [1,768]x[768,6822] 900.0; off by at most 2e-07 of the largest value") in text


# ------------------------------------------------------------------------------------------------- build_msix --torch lean
def _lean_wheel(folder: Path, built: dict | None = None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    info = "torch-2.15.0+lean.dist-info"
    built = {"torch": "2.15.0", "wheel_version": "2.15.0+lean", "recipe": "abc", "revision": 1,
             "openblas": {"version": "0.3.34"}, "openmp": {"name": "llvm-openmp", "version": "23.1.7"},
             "msvc_toolset": "14.40", "added": [{"file": "torch/lib/openblas.dll", "what": "OpenBLAS 0.3.34",
                                                 "licence": "BSD-3-Clause"}]} if built is None else built
    return _wheel(folder / "torch-2.15.0+lean-cp313-cp313-win_amd64.whl",
                  {f"{info}/lean-torch.json": json.dumps(built).encode(),
                   f"{info}/METADATA": b"Name: torch\nVersion: 2.15.0+lean\nRequires-Dist: sympy>=1.13.3\n"
                                       b"Requires-Dist: optree; extra == \"optree\"\n"})


def test_the_package_build_takes_the_lean_wheel_and_says_plainly_when_there_is_none(build, tmp_path):
    with pytest.raises(build.BuildError, match="--torch lean needs --lean-wheel DIR"):
        build.lean_wheel(None, "2.15.0")
    with pytest.raises(build.BuildError, match="0 torch wheels there, not one"):
        build.lean_wheel(tmp_path / "empty", "2.15.0")
    _lean_wheel(tmp_path / "w")
    found = build.lean_wheel(tmp_path / "w", "2.15.0")
    assert found["route"] == "lean" and found["wheel_version"] == "2.15.0+lean" and found["requires"] == ["sympy>=1.13.3"]
    assert found["lean"]["openblas"] == "0.3.34" and found["lean"]["msvc_toolset"] == "14.40"
    assert build.lean_rows(found) == [{"file": "python/Lib/site-packages/torch/lib/openblas.dll",
                                       "what": "OpenBLAS 0.3.34", "licence": "BSD-3-Clause"}]
    with pytest.raises(build.BuildError, match="not a lean build of 2.16.0"):
        build.lean_wheel(tmp_path / "w", "2.16.0")
    _lean_wheel(tmp_path / "x", {})
    with pytest.raises(build.BuildError, match="not a lean build"):
        build.lean_wheel(tmp_path / "x", "2.15.0")


def test_the_lean_wheel_is_installed_alone_first_and_pip_may_not_replace_it(build, monkeypatch, tmp_path):
    commands = []

    def run(command, what, **kw):
        commands.append([str(c) for c in command])
        if "--dry-run" in commands[-1]:
            report = Path(commands[-1][commands[-1].index("--report") + 1])
            report.write_text(json.dumps({"install": [{"metadata": {"name": "numpy", "version": "2.5.5"}}]}), "utf-8")

    monkeypatch.setattr(build, "run", run)
    wheel = tmp_path / "torch-2.15.0+lean-cp313-cp313-win_amd64.whl"
    planned = build.install_requirements(tmp_path / "python.exe", ["numpy"], "lean", torch_deps=["sympy>=1.13.3"],
                                         scratch=tmp_path, torch_wheel=wheel)
    assert planned == {"numpy": "2.5.5"}
    assert commands[1][-2:] == ["--no-deps", str(wheel)] and "--dry-run" in commands[2]
    assert commands[3][-2:] == ["numpy", "sympy>=1.13.3"]
    commands.clear()

    def run_torch(command, what, **kw):
        commands.append([str(c) for c in command])
        if "--dry-run" in commands[-1]:
            report = Path(commands[-1][commands[-1].index("--report") + 1])
            report.write_text(json.dumps({"install": [{"metadata": {"name": "torch", "version": "2.15.0"}}]}), "utf-8")

    monkeypatch.setattr(build, "run", run_torch)
    with pytest.raises(build.BuildError, match="pip would install torch 2.15.0 over the lean build's"):
        build.install_requirements(tmp_path / "python.exe", ["torch>=2.1"], "lean", scratch=tmp_path, torch_wheel=wheel)


def test_the_lean_wheel_s_libraries_are_listed_with_their_own_licences_not_intel_s(build, tmp_path):
    layout = tmp_path / "layout"
    site = layout / "python" / "Lib" / "site-packages"
    (site / "torch" / "lib").mkdir(parents=True)
    (layout / "python" / "LICENSE.txt").write_text("PSF\n", "utf-8")
    info = site / "torch-2.15.0+lean.dist-info"
    (info / "licenses" / "OpenBLAS").mkdir(parents=True)
    (info / "METADATA").write_text("Metadata-Version: 2.4\nName: torch\nVersion: 2.15.0+lean\n"
                                   "License-Expression: BSD-3-Clause\n", "utf-8")
    (info / "licenses" / "LICENSE").write_text("torch's", "utf-8")
    (info / "licenses" / "NOTICE").write_text("torch's notice", "utf-8")
    (info / "licenses" / "OpenBLAS" / "LICENSE").write_text("OpenBLAS's BSD", "utf-8")
    for name in ("libiomp5md.dll", "libomp.dll", "openblas.dll"):
        (site / "torch" / "lib" / name).write_bytes(b"MZ")
    rows = [{"file": f"python/Lib/site-packages/torch/lib/{n}", "what": w, "licence": "x"}
            for n, w in (("openblas.dll", "OpenBLAS"), ("libomp.dll", "LLVM's OpenMP runtime"),
                         ("libiomp5md.dll", "LLVM's forwarding file"), ("gone.dll", "not there"))]
    text, facts = build.package_licences(layout, "b1", None, rows)
    assert "Intel's OpenMP runtime, in torch" not in text and "LLVM's forwarding file" in text
    assert [b["file"].rsplit("/", 1)[1] for b in facts["bundled"]] == ["openblas.dll", "libomp.dll", "libiomp5md.dll"]
    assert "torch's notice" in text and "OpenBLAS's BSD" in text
    marks_dll = site / "torch" / "lib" / "torch_cpu.dll"
    marks_dll.write_bytes(b"MZ ... MKL_CBWR ...")
    assert build.mkl_marks(site) == {"torch/lib/torch_cpu.dll": ["MKL_CBWR"]}


# ------------------------------------------------------------------------------------------------- the wheel's lock
ASSET = "https://api.github.com/repos/o/r/releases/assets/9"


def _locked(lean, folder: Path, recipe: str = "a" * 20, **built) -> tuple[Path, dict]:
    """A lean wheel of the recipe *recipe* in *folder* and the lock that names it (its address `ASSET`)."""
    wheel = _lean_wheel(folder, {"torch": "2.15.0", "wheel_version": "2.15.0+lean", "recipe": recipe, "revision": 3,
                                 **built})
    data = wheel.read_bytes()
    return wheel, {"repository": "o/r", "release": lean.release_tag(recipe), "wheel": wheel.name, "bytes": len(data),
                   "sha256": hashlib.sha256(data).hexdigest(), "recipe": recipe, "revision": 3, "run": 41,
                   "url": ASSET}


class _Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _GitHub:
    """GitHub's API as `fetch` and `deliver` see it: each request kept, answered from *routes* (method and address
    without the query -> bytes, or an exception to raise)."""

    def __init__(self, routes: dict):
        self.routes, self.requests = routes, []

    def __call__(self, req, timeout=None):
        self.requests.append(req)
        answer = self.routes[(req.get_method(), req.full_url.split("?")[0])]
        if isinstance(answer, Exception):
            raise answer
        if callable(answer):
            answer = answer(req)
        return _Answer(answer if isinstance(answer, bytes) else json.dumps(answer).encode())


def test_the_lock_names_the_wheel_by_its_release_size_digest_recipe_and_run(lean):
    lock = lean.read_lock()
    assert lean.lock_problems(lock) == [] and lean.LOCK.read_text("utf-8").isascii()
    assert lock["repository"] == "tamachi955/taslation" and lock["release"] == lean.release_tag(lock["recipe"])
    assert lock["url"] is None or lean.ASSET_URL.fullmatch(lock["url"]).group(1) == lock["repository"]
    assert lean.lock_state(lock, lock["recipe"]) in ("ready", "undelivered")
    assert lean.lock_state(lock, "b" * 20) == "stale"
    assert lean.lock_state({**lock, "url": ASSET}, lock["recipe"]) == "ready"
    assert lean.lock_state({**lock, "url": None}, lock["recipe"]) == "undelivered"
    # the recipe's key and the lock's state for the workflows' steps
    out = __import__("subprocess").run([sys.executable, str(TOOL), "key"], capture_output=True, text=True)
    values = dict(line.split("=", 1) for line in out.stdout.splitlines())
    assert values["lock"] == lean.lock_state(lock, lean.recipe_key()) and values["lock_sha256"] == lock["sha256"]
    assert values["release"] == lean.release_tag(lean.recipe_key())


@pytest.mark.parametrize("change, said", [
    ({"bytes": 0}, "bytes is not a positive whole number"), ({"run": "41"}, "run is not a positive whole number"),
    ({"sha256": "ab"}, "sha256 is not 64 hex digits"), ({"recipe": "x"}, "recipe is not a recipe's key"),
    ({"release": "lean-torch-x"}, "release is not lean-torch-aaaa"), ({"wheel": "torch.whl"}, "wheel is not a Windows"),
    ({"url": "https://github.com/o/r/releases/download/t/w.whl"}, "url is not an asset's address"),
    ({"url": "https://api.github.com/repos/x/y/releases/assets/9"}, "url is not an asset's address"),
    ({"repository": "o"}, "repository is not owner/name")])
def test_what_is_wrong_with_a_lock_is_named(lean, tmp_path, change, said):
    _wheel, lock = _locked(lean, tmp_path)
    assert lean.lock_problems(lock) == []
    assert any(p.startswith(said) for p in lean.lock_problems({**lock, **change})), lean.lock_problems({**lock, **change})
    assert lean.lock_problems({k: v for k, v in lock.items() if k != "url"}) == ["no url"]
    path = tmp_path / "lock.json"
    path.write_text(json.dumps({**lock, **change}), "utf-8")
    with pytest.raises(lean.LeanError, match=re.escape(said)):
        lean.read_lock(path)


def test_the_wheel_is_downloaded_by_the_lock_checked_and_nothing_stays_when_it_is_not_the_lock_s(lean, tmp_path):
    wheel, lock = _locked(lean, tmp_path / "built")
    github = _GitHub({("GET", ASSET): wheel.read_bytes()})
    got = lean.fetch(lock, tmp_path / "dest", "t0ken", opener=github)
    assert got == tmp_path / "dest" / wheel.name and got.read_bytes() == wheel.read_bytes()
    req = github.requests[0]
    assert req.get_header("Accept") == "application/octet-stream"
    # the token goes to GitHub alone: never to the address the asset is sent on to
    assert req.unredirected_hdrs == {"Authorization": "Bearer t0ken"} and "Authorization" not in req.headers
    assert lean.against_lock(got, lock) == []
    for answer, said in ((wheel.read_bytes()[:-1] + b"x", "SHA-256"), (wheel.read_bytes() + b"x", "more than"),
                         (OSError("refused"), "not downloaded")):
        dest = tmp_path / f"dest-{len(said)}"
        with pytest.raises(lean.LeanError, match=said):
            lean.fetch(lock, dest, None, opener=_GitHub({("GET", ASSET): answer}))
        assert list(dest.iterdir()) == []
    # the very bytes, but the wheel says another recipe than the lock's
    other, _ = _locked(lean, tmp_path / "other", recipe="b" * 20)
    data = other.read_bytes()
    wrong = {**lock, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    with pytest.raises(lean.LeanError, match="built under the recipe b"):
        lean.fetch(wrong, tmp_path / "dest-r", None, opener=_GitHub({("GET", ASSET): data}))
    assert list((tmp_path / "dest-r").iterdir()) == []
    with pytest.raises(lean.LeanError, match="names no address yet"):
        lean.fetch({**lock, "url": None}, tmp_path / "dest-n", None, opener=github)


def test_the_wheel_is_delivered_only_into_the_release_a_person_made_and_never_replaces_an_asset(lean, tmp_path):
    key = "a" * 20
    wheel, lock = _locked(lean, tmp_path / "w", recipe=key)
    tag, size, digest = lean.release_tag(key), lock["bytes"], lock["sha256"]
    releases = f"{lean.API}/repos/o/r/releases"
    upload = f"{lean.UPLOADS}/repos/o/r/releases/5/assets"
    asset = {"name": wheel.name, "size": size, "digest": f"sha256:{digest}", "url": ASSET}
    # no release of this recipe: nothing delivered (this never makes one)
    none = _GitHub({("GET", releases): [{"tag_name": "v2.12.0", "id": 1, "assets": []}]})
    done = lean.deliver(tmp_path / "w", "o/r", 77, "t0ken", None, opener=none, key=key)
    assert done["state"] == "no release" and "lock" not in done and len(none.requests) == 1
    assert "gh release create lean-torch-aaaa" in lean.deliver_summary(done, key) and "--draft" in lean.deliver_summary(done, key)
    # the draft a person made: the wheel uploaded once, the lock said (the run that built it: this run, the wheel
    # naming none)
    draft = {"tag_name": tag, "id": 5, "draft": True, "assets": []}
    github = _GitHub({("GET", releases): [draft], ("POST", upload): lambda req: {**asset, "sent": len(req.data.read())}})
    done = lean.deliver(tmp_path / "w", "o/r", 77, "t0ken", None, opener=github, key=key)
    assert done["state"] == "uploaded" and done["draft"] is True
    post = github.requests[1]
    assert post.full_url == f"{upload}?name={wheel.name.replace('+', '%2B')}"
    assert post.get_header("Content-type") == "application/octet-stream" and post.get_header("Content-length") == str(size)
    assert post.unredirected_hdrs == {"Authorization": "Bearer t0ken"}
    new = done["lock"]
    assert lean.lock_problems(new) == [] and {k: new[k] for k in lean.LOCK_KEYS} == {**lock, "run": 77}
    assert "built by run 77 (this run's: the wheel names none)" in done["said"]
    assert "```json" in lean.deliver_summary(done, key)
    # there already, the same file: nothing sent; the run the wheel names
    _locked(lean, tmp_path / "v", recipe=key, run=55)
    there = _GitHub({("GET", releases): [{**draft, "assets": [
        {**asset, "size": (tmp_path / "v" / wheel.name).stat().st_size,
         "digest": "sha256:" + hashlib.sha256((tmp_path / "v" / wheel.name).read_bytes()).hexdigest()}]}]})
    done = lean.deliver(tmp_path / "v", "o/r", 78, "t0ken", None, opener=there, key=key)
    assert done["state"] == "there" and done["lock"]["run"] == 55 and len(there.requests) == 1
    # another file of that name there: never replaced
    other = _GitHub({("GET", releases): [{**draft, "assets": [{**asset, "size": size + 1}]}]})
    with pytest.raises(lean.LeanError, match="never replaced"):
        lean.deliver(tmp_path / "w", "o/r", 77, "t0ken", None, opener=other, key=key)
    # a wheel built again under the lock's recipe, or one of another recipe: not delivered
    with pytest.raises(lean.LeanError, match="a wheel built again is not delivered"):
        lean.deliver(tmp_path / "w", "o/r", 77, "t0ken", {**lock, "sha256": "0" * 64}, opener=github, key=key)
    with pytest.raises(lean.LeanError, match="not this one"):
        lean.deliver(tmp_path / "w", "o/r", 77, "t0ken", None, opener=github, key="b" * 20)
    # the run the lock names for this very wheel, when the wheel names none
    done = lean.deliver(tmp_path / "w", "o/r", 79, "t0ken", lock, opener=_GitHub({("GET", releases): [
        {**draft, "assets": [asset]}]}), key=key)
    assert done["lock"]["run"] == 41


def test_the_package_build_takes_a_wheel_by_the_lock_only_when_it_is_the_lock_s(build, lean, tmp_path):
    wheel, lock = _locked(lean, tmp_path / "w", recipe="a" * 20)
    path = tmp_path / "lean-torch-lock.json"
    path.write_text(json.dumps(lock), "utf-8")
    found = build.lean_wheel(tmp_path / "w", "2.15.0", path)
    assert found["lean"]["delivered"] == {"by": "lock", "release": lock["release"], "run": 41, "url": ASSET}
    assert build.lean_wheel(tmp_path / "w", "2.15.0")["lean"]["delivered"] == {"by": "cache"}
    path.write_text(json.dumps({**lock, "sha256": "0" * 64}), "utf-8")
    with pytest.raises(build.BuildError, match="is not the wheel lean-torch-lock.json names: SHA-256"):
        build.lean_wheel(tmp_path / "w", "2.15.0", path)
    path.write_text(json.dumps({**lock, "bytes": 0}), "utf-8")
    with pytest.raises(build.BuildError, match="bytes is not a positive whole number"):
        build.lean_wheel(tmp_path / "w", "2.15.0", path)


# ------------------------------------------------------------------------------------------------- the workflows
pytestmark_workflow = pytest.mark.skipif(not WORKFLOWS.is_dir(), reason="no .github here (GitHub's ZIP leaves it out)")


def _yaml(name: str) -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load((WORKFLOWS / name).read_text("utf-8"))


def _on(wf: dict) -> dict:
    return wf.get("on", wf.get(True))


@pytestmark_workflow
def test_the_run_configures_first_then_builds_in_up_to_three_chained_jobs_then_packages(recipe):
    wf = _yaml("lean-torch.yml")
    assert _on(wf) == {"push": {"branches": ["ci/torch-**"]}, "workflow_dispatch": None}
    assert wf["permissions"] == {"contents": "read"}
    # (one run a branch at a time, never cancelled: an hour of building is not thrown away by a newer push)
    assert wf["concurrency"] == {"group": "lean-torch-${{ github.ref }}", "cancel-in-progress": False}
    jobs = wf["jobs"]
    assert list(jobs) == ["configure", "build-1", "build-2", "build-3", "deliver", "package"]
    configure = jobs["configure"]
    assert configure["runs-on"] == "windows-2025" and configure["outputs"] == {
        "wheel": "${{ steps.wheel.outputs.cache-hit }}", "locked": "${{ steps.key.outputs.lock }}",
        "build": "${{ steps.need.outputs.build }}"}
    names = [s.get("id") for s in configure["steps"]]
    assert names.index("key") < names.index("wheel") < names.index("need") < names.index("openblas")
    assert names.index("openblas") < names.index("build_openblas") < names.index("configure")
    wheel = next(s for s in configure["steps"] if s.get("id") == "wheel")
    assert wheel["with"] == {"key": WHEEL_KEY, "path": WHEEL_PATH, "lookup-only": True}
    assert "lean_torch.py configure --work C:\\lt" in next(s for s in configure["steps"] if s.get("id") == "configure")["run"]
    # no build when the branch's cache has the recipe's wheel, nor when the lock names it with its address
    need = next(s for s in configure["steps"] if s.get("id") == "need")
    assert need["env"] == {"CACHED": "${{ steps.wheel.outputs.cache-hit }}", "LOCK": "${{ steps.key.outputs.lock }}"}
    assert "$build = $env:CACHED -ne 'true' -and $env:LOCK -ne 'ready'" in need["run"]
    gated = [s.get("id") or s["name"] for s in configure["steps"] if s.get("if") == "steps.need.outputs.build == 'true'"]
    assert gated == ["The recipe's MSVC toolset (Visual Studio's own installer, when the image lacks it)",
                     "The sources, checked against the recipe, unpacked and patched", "openblas", "build_openblas",
                     "configure", "probe"]
    # the probe after the configuration (its compile_commands.json), before the build jobs; stops the run on a problem
    probe = next(s for s in configure["steps"] if s.get("id") == "probe")
    assert names.index("configure") < names.index("probe")
    assert "lean_torch.py probe --work C:\\lt" in probe["run"] and "continue-on-error" not in probe
    assert jobs["build-1"]["needs"] == "configure" and jobs["build-1"]["if"] == "needs.configure.outputs.build == 'true'"
    for n in (1, 2, 3):
        job = jobs[f"build-{n}"]
        assert job["uses"] == "./.github/workflows/lean-torch-build.yml" and job["with"] == {"n": n}
        assert job["permissions"] == {"contents": "read", "actions": "write"}
        if n > 1:
            assert job["needs"] == f"build-{n - 1}" and job["if"] == f"needs.build-{n - 1}.outputs.state == 'cut'"
    package = jobs["package"]
    assert package["uses"] == "./.github/workflows/store-package.yml" and package["with"] == {"torch": "lean"}
    # (contents: write for store-package.yml's lean_wheel job alone: a draft release's asset needs push access)
    assert package["permissions"] == {"contents": "write", "actions": "read"} and package["if"].startswith("always() && (")
    for name in ("needs.configure.outputs.wheel == 'true'", "needs.build-3.outputs.wheel == 'true'",
                 "needs.configure.outputs.locked == 'ready'"):
        assert name in package["if"]
    # the delivery: a wheel of this run's branch cache into the release a person made, never when the lock names this
    # recipe's wheel with its address already
    deliver = jobs["deliver"]
    assert deliver["needs"] == ["configure", "build-1", "build-2", "build-3"]
    assert deliver["if"].startswith("always() && needs.configure.outputs.locked != 'ready' && (")
    for name in ("needs.configure.outputs.wheel == 'true'", "needs.build-3.outputs.wheel == 'true'"):
        assert name in deliver["if"]
    assert deliver["permissions"] == {"contents": "write"} and deliver["runs-on"] == "windows-2025"
    steps = deliver["steps"]
    assert [s.get("uses", "").split("@")[0] for s in steps] == ["actions/checkout", "actions/setup-python",
                                                                 "actions/cache/restore", ""]
    assert steps[2]["with"] == {"key": WHEEL_KEY, "path": WHEEL_PATH, "fail-on-cache-miss": True}
    assert steps[3]["env"] == {"GH_TOKEN": "${{ github.token }}"}
    assert steps[3]["run"].startswith("python -u tools/lean_torch.py deliver --wheel-dir C:\\lt\\dist\\final --out ")


@pytestmark_workflow
def test_each_build_job_goes_on_from_the_compiler_cache_stops_in_good_time_and_keeps_only_caches_and_logs(recipe):
    wf = _yaml("lean-torch-build.yml")
    on = _on(wf)
    assert list(on) == ["workflow_call"] and on["workflow_call"]["inputs"]["n"]["type"] == "number"
    assert set(on["workflow_call"]["outputs"]) == {"state", "wheel"}
    job = wf["jobs"]["build"]
    assert job["runs-on"] == "windows-2025" and job["timeout-minutes"] <= 360
    steps = {s.get("id") or s["name"]: s for s in job["steps"]}
    order = [s.get("id") or s["name"] for s in job["steps"]]
    # the stop: the job's start + its timeout less the recipe's margin, long before the step's own timeout
    margin = recipe["build"]["stop_before_job_end_minutes"]
    run = steps["build"]["run"]
    assert f"({job['timeout-minutes']} - {margin}) * 60" in run and "--stop-at $stop" in run
    assert steps["build"]["timeout-minutes"] > job["timeout-minutes"] - margin - 60
    assert job["steps"][0]["run"].startswith('"JOB_START=')
    sccache = steps["sccache"]
    assert sccache["uses"].startswith("actions/cache/restore@") and sccache["with"]["path"] == "C:\\lt\\sccache"
    assert sccache["with"]["key"].endswith("-${{ github.run_id }}-${{ github.run_attempt }}-${{ inputs.n }}")
    recipe_hash = WHEEL_KEY.removeprefix("lean-torch-wheel-")
    assert sccache["with"]["key"].startswith(f"lean-torch-sccache-{recipe_hash}-")
    assert sccache["with"]["restore-keys"].splitlines() == [f"lean-torch-sccache-{recipe_hash}-", "lean-torch-sccache-"]
    keep = steps["keep_sccache"]
    assert keep["with"] == {"key": sccache["with"]["key"], "path": "C:\\lt\\sccache"}
    assert keep["if"] == "always() && steps.build.outcome != 'skipped'"
    assert order.index("sccache") < order.index("build") < order.index("keep_sccache")
    # drive C: is emptied of the runner's own unused programs before the build (it was full at 2200 of 2396 steps)
    room = next(s for s in job["steps"] if s["name"].startswith("Room on drive C"))
    assert job["steps"].index(room) < order.index("build") and "C:\\Android" in room["run"]
    assert "C:\\lt" not in room["run"] and "\\Python" not in room["run"]
    # the wheel kept only once checked, under the key store-package.yml restores
    assert steps["keep_wheel"]["if"] == "steps.check.outcome == 'success'"
    assert steps["keep_wheel"]["with"] == {"key": WHEEL_KEY, "path": WHEEL_PATH}
    assert order.index("build") < order.index("check") < order.index("keep_wheel")
    store = _yaml("store-package.yml")["jobs"]["package"]["steps"]
    restore = next(s for s in store if s.get("id") == "lean_wheel")
    assert restore["with"] == {"key": WHEEL_KEY, "path": WHEEL_PATH}
    # the compiler cache it went on from deleted (its own prefix alone), with the job's own token
    delete = next(s for s in job["steps"] if s["name"].startswith("Delete the compiler cache"))
    assert "startsWith(steps.sccache.outputs.cache-matched-key, 'lean-torch-sccache-')" in delete["if"]
    assert delete["env"]["GH_TOKEN"] == "${{ github.token }}" and "gh cache delete $env:OLD_KEY" in delete["run"]
    assert job["outputs"]["wheel"] == "${{ steps.keep_wheel.outcome == 'success' }}"


@pytestmark_workflow
def test_the_lean_torch_is_never_published_only_logs_are_uploaded_and_every_tool_is_pinned():
    for name in ("lean-torch.yml", "lean-torch-build.yml"):
        text = (WORKFLOWS / name).read_text("utf-8")
        assert text.isascii(), name
        assert "secrets." not in text and "pull_request" not in text and "gh release" not in text, name
        assert "download-artifact" not in text, name
        wf = _yaml(name)
        for job in wf["jobs"].values():
            for step in job.get("steps", []):
                uses = step.get("uses", "")
                assert not uses or uses.split("/")[0] == "actions", (name, uses)
                if uses.startswith("actions/upload-artifact@"):
                    assert step["with"]["path"] == "${{ runner.temp }}/lean-torch/" and step["if"] == "always()"
                if uses.startswith("actions/checkout@"):
                    assert step["with"]["persist-credentials"] is False
                if uses.startswith("actions/setup-python@"):
                    assert step["with"] == {"python-version": "3.13"}
                if "run" in step:
                    assert 1 <= step.get("timeout-minutes", 0) <= 330, (name, step["name"])
                    assert "pip install" not in step["run"] or "--require-hashes" in step["run"], step["name"]
    for path in (TOOL, RECIPE, REQUIREMENTS):
        assert path.read_text("utf-8").isascii(), path.name
    # the logs go where the tool writes them (its --logs), the wheel to C:\lt\dist\final (its `complete`)
    source = TOOL.read_text("utf-8")
    assert 'final = work / "dist" / "final"' in source


@pytestmark_workflow
@pytest.mark.skipif(not __import__("shutil").which("pwsh"), reason="PowerShell 7 (the runner's shell) is not installed")
def test_every_step_of_both_workflows_parses_in_powershell_7(tmp_path):
    import subprocess

    scripts = []
    for name in ("lean-torch.yml", "lean-torch-build.yml"):
        for job_name, job in _yaml(name)["jobs"].items():
            for i, step in enumerate(job.get("steps", [])):
                if "run" in step:
                    assert job.get("defaults", {}).get("run", {}).get("shell", step.get("shell", "pwsh")) == "pwsh"
                    scripts.append(tmp_path / f"{name[:-4]}-{job_name}-{i:02d}.ps1")
                    scripts[-1].write_text(step["run"], "utf-8")
    command = "; ".join(
        f"$t = $null; $e = $null; $null = [System.Management.Automation.Language.Parser]::ParseFile('{p}', [ref]$t, "
        f"[ref]$e); foreach ($x in $e) {{ '{p.name}: ' + $x.Message }}" for p in scripts)
    r = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True, text=True,
                       timeout=120, stdin=subprocess.DEVNULL)
    assert scripts and r.returncode == 0 and r.stdout.strip() == "", r.stdout + r.stderr
