"""DEVELOPER TOOL, A TRIAL: the lean torch - PyTorch built from its official source release for Windows x64, CPython
3.13, the processor only, without Intel's oneMKL and without Intel's OpenMP runtime - for the trial MSIX package
(tools/build_msix.py --torch lean; docs/DEVELOPMENT.md, "The lean torch"). Run on a GitHub-hosted Windows runner by
.github/workflows/lean-torch.yml, never on a person's computer:

    python tools/lean_torch.py key                       the recipe's keys (for the workflow's caches)
    python tools/lean_torch.py toolset                   the recipe's MSVC toolset, installed by Visual Studio's own
                                                         installer when the image lacks it
    python tools/lean_torch.py prepare --work DIR        the sources downloaded and checked, unpacked, patched
    python tools/lean_torch.py openblas --work DIR       OpenBLAS built with clang-cl against LLVM's OpenMP
    python tools/lean_torch.py configure --work DIR --logs DIR
                                                         torch configured alone (CMake's summary, every switch's final
                                                         value, the licences); stops on a value the recipe does not want
    python tools/lean_torch.py probe --work DIR --logs DIR
                                                         before the build, with the runner's MSVC and the flags torch's
                                                         build gives: the recipe's files of torch compiled, pocketfft's
                                                         vector path against its scalar path bit for bit (`probe`)
    python tools/lean_torch.py build --work DIR --logs DIR --stop-at EPOCH
                                                         the wheel built (pip wheel: scikit-build-core, Ninja, sccache);
                                                         stopped at EPOCH and said "cut", for the next job to go on
    python tools/lean_torch.py complete --work DIR       the wheel completed: OpenBLAS's and LLVM's DLLs into
                                                         torch\\lib, their licences and torch's NOTICE into its licenses
                                                         folder, what is for building against torch left out
    python tools/lean_torch.py check --work DIR --logs DIR
                                                         its DLLs read (every import found, no oneMKL, no Intel or
                                                         Microsoft OpenMP, one LLVM runtime, each linker's version, the
                                                         Visual C++ runtime's DLLs they import) and torch run once
    python tools/lean_torch.py summary --logs DIR [--title TEXT]
                                                         what the logs' facts say, as Markdown (the job's summary)
    python tools/lean_torch.py deliver --wheel-dir DIR [--out FILE]
                                                         the branch's wheel into its recipe's release, once a person
                                                         made it (GH_TOKEN with contents: write), and the lock naming it
    python tools/lean_torch.py fetch --dest DIR          the wheel tools/lean-torch-lock.json names, downloaded and
                                                         checked against its size and SHA-256

What it is built from and how is the recipe, tools/lean-torch-recipe.json: each source with its address, SHA-256 and size
(PyTorch's release asset with its submodules, OpenBLAS's release, sccache's), each switch with why, the values the
configure summary must show, torch's patches (MSVC's OpenMP flag: LLVM's runtime; pocketfft's transforms split over
torch's threads, with its vector path) and OpenBLAS's, the files the recipe adds to torch's source (pocketfft's kernel
for ATen's dispatch), the MSVC toolset; LLVM's OpenMP is conda-forge's llvm-openmp as
tools/msix-conda-lock.json pins it; the build's Python packages are
.github/lean-torch/build-requirements.txt, hashed. The recipe's key (`recipe_key`: the SHA-256 of those two files) is the
key the wheel is kept under in the branch's GitHub Actions cache, for a week; it is never uploaded as an artifact. What
lasts is one asset of a release of this repository a person made for the recipe (lean-torch-<key>, a draft), named by
tools/lean-torch-lock.json with its size, SHA-256 and the run that built it (`deliver`, `fetch`, `read_lock`).

Why so: TASlation runs on torch the readers' convolutions (oneDNN), their float32 matrix products (BLAS), LaMa's FFTs
(pocketfft, torch's own when there is no MKL, which torch calls with one thread and MSVC builds without its vector
path: the recipe's patch splits each transform over a dimension it leaves alone, on torch's threads, and calls
pocketfft built for each CPU capability with its vector path, bit for bit as one scalar call) and nothing of LAPACK,
distributed, quantization, profiling or the GPU (the recipe says which switch goes with which). OpenBLAS
(BSD-3-Clause) replaces oneMKL's BLAS, built without Fortran (no Fortran runtime) and without LAPACK, a product of one
row or column through its matrix-vector kernel (GEMM_GEMV_FORWARD); its threads are
LLVM's OpenMP's, as torch's and oneDNN's: one runtime, one pool. MSVC builds torch against LLVM's runtime with
-openmp:llvm (the patch of FindOpenMP.cmake), linking LLVM's libomp.lib, found first on LIB;
LLVM's libiomp5md.dll beside libomp.dll keeps taslation.render.artwork's thread limit (`openmp_libraries`, which names
torch\\lib\\libiomp5md.dll on Windows) working unchanged.
"""

from __future__ import annotations

import argparse
import base64
import csv
import fnmatch
import hashlib
import importlib.util
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import zipfile
from pathlib import Path, PurePosixPath
from typing import Callable

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
RECIPE = TOOLS / "lean-torch-recipe.json"
REQUIREMENTS = ROOT / ".github" / "lean-torch" / "build-requirements.txt"
FACTS_FILE = "lean-torch.json"  # in the wheel's dist-info: what it was built from and how
SOURCES = ("torch", "openblas", "sccache")
SOURCE_KEYS = ("version", "file", "url", "sha256", "size", "licence")
RELEASES = {"torch": "https://github.com/pytorch/pytorch/releases/download/",
            "openblas": "https://github.com/OpenMathLib/OpenBLAS/releases/download/",
            "sccache": "https://github.com/mozilla/sccache/releases/download/"}
ON = {"1", "on", "true", "yes", "y"}
OFF = {"0", "off", "false", "no", "n", ""}
NO_MKL_ENV = ("MKLROOT", "MKL_", "INTEL_MKL", "ONEAPI_ROOT")  # (a runner's oneAPI never reaches the build)
# what no DLL of the wheel may import: Microsoft's OpenMP runtimes (vcomp, VS's LLVM build), Intel's, oneMKL's, TBB
# What the licences' list says of torch\lib\libiomp5md.dll in the lean wheel (`complete`): a name of Intel's runtime on
# a file of LLVM's, so that nobody takes it for Intel's. Nothing in the wheel imports it (`check_wheel` refuses an
# import of that name); TASlation loads it by that name for its thread limit
# (taslation.render.artwork.openmp_libraries).
FORWARDER_SAYS = ("LLVM's OpenMP, not Intel's OpenMP runtime: a file of LLVM's that holds no runtime of its own and "
                  "forwards every OpenMP function to libomp.dll beside it; it has the name of Intel's runtime only so "
                  "that what loads OpenMP by that name - TASlation's thread limit for LaMa's fill after the page "
                  "(taslation.render.artwork.openmp_libraries) - reaches LLVM's runtime")
FORBIDDEN_IMPORT = re.compile(r"(vcomp\d*d?|libomp140\.\w+|libiomp5md|libiompstubs5md|mkl_[\w.]+|tbb[\w.]*)\.dll", re.I)
KNOWN_ELSEWHERE = re.compile(r"python3\d*\.dll", re.I)  # (Python's own, beside python.exe)


class LeanError(Exception):
    """Something stops the lean torch's step (said in one line on the console)."""


def _native():
    """tools/msix_native.py (its download, unpacking and PE reading; loaded by its path: tools/ is no package)."""
    if "msix_native" not in sys.modules:
        spec = importlib.util.spec_from_file_location("msix_native", TOOLS / "msix_native.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules["msix_native"] = module
        spec.loader.exec_module(module)
    return sys.modules["msix_native"]


native = _native()


# ------------------------------------------------------------------------------------------------- the recipe
def read_recipe(path: Path = RECIPE) -> dict:
    data = json.loads(Path(path).read_text("utf-8"))
    problems = recipe_problems(data)
    if problems:
        raise LeanError(f"{Path(path).name}: " + "; ".join(problems))
    return data


def _pairs(table: dict, where: str) -> list[str]:
    """Each entry of a [value, why] table has a value that is a string and a reason."""
    out = []
    for name, entry in (table or {}).items():
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
            out.append(f"{where}: {name!r} is not a CMake name")
        if not (isinstance(entry, list) and len(entry) == 2 and isinstance(entry[0], str)
                and isinstance(entry[1], str) and entry[1].strip()):
            out.append(f"{where}: {name} is not [value, why]")
    return out


def recipe_problems(recipe: dict) -> list[str]:
    """What is wrong with the recipe: a source without one of `SOURCE_KEYS`, an address that is not its project's
    release asset of that version and file, a SHA-256 that is not 64 hex digits; a switch or OpenBLAS setting without
    its reason; a switch that would bring oneMKL back; a patch without its old text, new text or reason; a toolset that
    is not X.Y (or empty) or has no installer component; the build's numbers."""
    problems = []
    if not isinstance(recipe.get("revision"), int) or recipe["revision"] < 1:
        problems.append("revision is not a whole number from 1")
    if recipe.get("python") != "3.13":
        problems.append("python is not 3.13 (the package's)")
    for name in SOURCES:
        source = recipe.get(name) or {}
        missing = [k for k in SOURCE_KEYS if not source.get(k)]
        if missing:
            problems.append(f"{name} has no {', '.join(missing)}")
            continue
        if source["url"] != f"{RELEASES[name]}v{source['version']}/{source['file']}":
            problems.append(f"{name}: its address is not its project's release asset {source['file']} of "
                            f"v{source['version']}")
        if not re.fullmatch(r"[0-9a-f]{64}", str(source["sha256"])):
            problems.append(f"{name}: not a SHA-256: {source['sha256']!r}")
        if not isinstance(source["size"], int) or source["size"] <= 0:
            problems.append(f"{name}: not a size: {source['size']!r}")
    torch = recipe.get("torch") or {}
    if not str(torch.get("wheel_version", "")).startswith(f"{torch.get('version')}+"):
        problems.append("torch's wheel_version is not its version with a local label (X.Y.Z+label)")
    switches = recipe.get("switches") or {}
    problems += _pairs(switches, "switches")
    problems += _pairs((recipe.get("openblas") or {}).get("cmake") or {}, "openblas.cmake")
    blas = (switches.get("BLAS") or [""])[0]
    if blas.upper() == "MKL" or any(n.upper().startswith("USE_MKL") and not n.upper().startswith("USE_MKLDNN")
                                    and (v or [""])[0].lower() in ON for n, v in switches.items()):
        problems.append("a switch asks for oneMKL")
    expect = recipe.get("expect") or {}
    if not isinstance(expect.get("summary"), dict) or not expect["summary"]:
        problems.append("expect.summary names no value")
    for i, patch in enumerate([*(recipe.get("patches") or []), *((recipe.get("openblas") or {}).get("patches") or [])]):
        if not all(isinstance(patch.get(k), str) and patch[k] for k in ("file", "old", "new", "why")):
            problems.append(f"patch {i} has no file, old, new or why")
        elif patch["old"] == patch["new"]:
            problems.append(f"patch {i} changes nothing")
        elif patch["old"] in patch["new"]:
            problems.append(f"patch {i}'s new text holds its old text: a second run would patch the file again")
    for i, added in enumerate(recipe.get("files") or []):
        if not all(isinstance(added.get(k), str) and added[k].strip() for k in ("file", "text", "why")):
            problems.append(f"file {i} has no file, text or why")
        elif not re.fullmatch(r"[\w.+-]+(/[\w.+-]+)*", added["file"]) or ".." in added["file"].split("/"):
            problems.append(f"file {i}: {added['file']!r} is not a path inside torch's source")
    toolset = recipe.get("msvc_toolset") or {}
    version = str(toolset.get("version", ""))
    if version and not re.fullmatch(r"\d+\.\d+", version):
        problems.append(f"msvc_toolset.version {version!r} is not X.Y")
    if version and not str(toolset.get("component", "")).startswith("Microsoft.VisualStudio.Component.VC."):
        problems.append("msvc_toolset names no Visual Studio component for its version")
    build = recipe.get("build") or {}
    if not build.get("work") or not (build.get("memory_per_job_gb") or 0) > 0 \
            or not (build.get("stop_before_job_end_minutes") or 0) > 0:
        problems.append("build has no work folder, memory per job or stop before the job's end")
    return problems


def _lf(path: Path) -> bytes:
    return Path(path).read_bytes().replace(b"\r\n", b"\n")


def recipe_key(recipe_path: Path = RECIPE, requirements: Path = REQUIREMENTS) -> str:
    """The key the wheel is kept under: the SHA-256 of the recipe and of the build's requirements, their line ends
    LF (the same on a checkout that writes CRLF), 20 hex digits."""
    h = hashlib.sha256(_lf(recipe_path))
    h.update(b"\0")
    h.update(_lf(requirements))
    return h.hexdigest()[:20]


def openmp_package(lock: dict | None = None) -> dict:
    """The lock's llvm-openmp entry (tools/msix-conda-lock.json): the LLVM runtime both torch and OpenBLAS use."""
    lock = lock or native.read_lock()
    found = [p for p in lock["packages"] if p["name"] == "llvm-openmp"]
    if len(found) != 1:
        raise LeanError("tools/msix-conda-lock.json pins no llvm-openmp")
    return found[0]


def openblas_key(recipe: dict, lock: dict | None = None) -> str:
    """The key OpenBLAS's build is kept under (its own: a change of torch's switches does not rebuild it): its recipe
    entry, the OpenMP package and the MSVC toolset."""
    what = {"openblas": recipe["openblas"], "openmp": openmp_package(lock), "toolset": recipe.get("msvc_toolset"),
            "revision": recipe["revision"]}
    return hashlib.sha256(json.dumps(what, sort_keys=True).encode("utf-8")).hexdigest()[:20]


# ------------------------------------------------------------------------------------------------- values
def truth(value: str) -> bool | None:
    """A CMake value as on/off, or None when it is neither (a name such as 'open')."""
    low = str(value).strip().lower()
    return True if low in ON else False if low in OFF else None


def same_value(want: str, have: str) -> bool:
    w, h = truth(want), truth(have)
    if w is not None:
        return w is h
    return str(want).strip().lower() == str(have).strip().lower()


def summary_values(log: str) -> dict[str, str]:
    """The values torch's configure summary prints (cmake/Summary.cmake: '--   NAME   : value'), the first of each
    name after its '******** Summary ********' line; {} when the log has none."""
    at = log.rfind("******** Summary ********")
    if at < 0:
        return {}
    out: dict[str, str] = {}
    for line in log[at:].splitlines()[1:]:
        if "Configuring done" in line or "Generating done" in line:
            break
        m = re.match(r"^\s*--\s+(\w+)\s*:\s*(.*?)\s*$", line)
        if m and m.group(1) not in out:
            out[m.group(1)] = m.group(2)
    return out


def read_forwarded(text: str) -> dict[str, str]:
    """cmake/EnvVarForwarding.cmake's env_forwarded.txt: each forwarded name with the value the build settled on."""
    out = {}
    for line in text.splitlines():
        name, sep, value = line.partition("=")
        if sep and re.fullmatch(r"\w+", name):
            out[name] = value
    return out


def read_cache(text: str) -> dict[str, str]:
    """CMakeCache.txt's entries (NAME:TYPE=value)."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"^([\w.+-]+):[A-Z]+=(.*)$", line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def configuration_problems(recipe: dict, summary: dict[str, str], forwarded: dict[str, str],
                           cache: dict[str, str]) -> list[str]:
    """Where torch's configuration is not what the recipe wants: a summary value (`expect.summary`), a switch whose
    value the build did not keep (env_forwarded.txt), a cache entry without its part (`expect.cache_contains`)."""
    expect = recipe["expect"]
    problems = []
    if not summary:
        problems.append("no configure summary in the log")
    else:
        for name, want in expect["summary"].items():
            if name not in summary:
                problems.append(f"the summary does not print {name}")
            elif not same_value(want, summary[name]):
                problems.append(f"{name} is {summary[name]!r} (the recipe wants {want!r})")
    for name, (value, _why) in recipe["switches"].items():
        if name in forwarded and not same_value(value, forwarded[name]):
            problems.append(f"{name} was given {value!r} and the build settled on {forwarded[name]!r}")
    for name, part in (expect.get("cache_contains") or {}).items():
        if part.lower() not in cache.get(name, "").lower():
            problems.append(f"CMakeCache.txt's {name} is {cache.get(name, '(not there)')!r}, without {part!r}")
    return problems


def jobs_for(memory_bytes: int, cores: int, per_job_gb: float) -> int:
    """How many compile jobs at once: one a core, as many as the memory allows at *per_job_gb* each, at least one."""
    return max(1, min(max(1, cores), int(memory_bytes / (per_job_gb * 2 ** 30))))


def memory_bytes() -> int:
    if sys.platform == "win32":
        import ctypes

        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                        ("free", ctypes.c_ulonglong), ("page_total", ctypes.c_ulonglong),
                        ("page_free", ctypes.c_ulonglong), ("virtual_total", ctypes.c_ulonglong),
                        ("virtual_free", ctypes.c_ulonglong), ("extended", ctypes.c_ulonglong)]

        status = Status()
        status.length = ctypes.sizeof(Status)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return int(status.total)
    return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))


def build_env(recipe: dict, work: Path, base: dict[str, str], jobs: int, launcher: Path | None = None) -> dict:
    """torch's build environment: *base* (Visual Studio's, `vs_env`) with every switch of the recipe, OpenBLAS where
    it was installed (OpenBLAS_HOME), LLVM's OpenMP headers first for CMake (CMAKE_INCLUDE_PATH: FindOpenMP then takes
    the line the patch gives -openmp:llvm) and its libomp.lib first on LIB (MSVC links the runtime its flag names by
    that name), its DLL and OpenBLAS's on PATH for CMake's test programs, *jobs* compile jobs, sccache as the compilers'
    launcher; no oneMKL or oneAPI variable of the runner's."""
    env = {k: v for k, v in base.items() if not k.upper().startswith(NO_MKL_ENV)}
    for name, (value, _why) in recipe["switches"].items():
        env[name] = value
    omp = work / "omp" / "Library"
    blas = work / "ob"
    env["OpenBLAS_HOME"] = str(blas)
    env["CMAKE_INCLUDE_PATH"] = str(omp / "include")
    env["LIB"] = ";".join(p for p in (str(omp / "lib"), str(blas / "lib"), base.get("LIB", "")) if p)
    env["PATH"] = ";".join(p for p in (str(omp / "bin"), str(blas / "bin"), base.get("PATH", "")) if p)
    env["MAX_JOBS"] = env["CMAKE_BUILD_PARALLEL_LEVEL"] = str(jobs)
    env["PYTORCH_BUILD_VERSION"] = recipe["torch"]["wheel_version"]
    env["PYTORCH_BUILD_NUMBER"] = "1"  # (tools/generate_torch_version.py asks for it beside the version)
    env["CC"] = env["CXX"] = "cl"  # (as torch's pyproject.toml sets them for scikit-build-core on Windows)
    env["DISTUTILS_USE_SDK"] = "1"
    if launcher is not None:
        env["CMAKE_C_COMPILER_LAUNCHER"] = env["CMAKE_CXX_COMPILER_LAUNCHER"] = str(launcher)
    return env


def openblas_cmake_args(recipe: dict, work: Path, clang_cl: Path) -> list[str]:
    """OpenBLAS's configure arguments: the recipe's settings, clang-cl (OpenBLAS's optimised kernels need it: with
    MSVC's cl it builds its generic C ones), LLVM's OpenMP as torch's (its omp.h, its libomp.lib)."""
    omp = work / "omp" / "Library"
    args = ["-G", "Ninja", "-S", str(work / "obs"), "-B", str(work / "obb"),
            f"-DCMAKE_INSTALL_PREFIX={work / 'ob'}", f"-DCMAKE_C_COMPILER={clang_cl}",
            f"-DCMAKE_C_FLAGS=/I{omp / 'include'} -w",
            "-DOpenMP_C_FLAGS=-Xclang -fopenmp", "-DOpenMP_C_LIB_NAMES=libomp",
            f"-DOpenMP_libomp_LIBRARY={omp / 'lib' / 'libomp.lib'}"]
    args += [f"-D{name}={value}" for name, (value, _why) in recipe["openblas"]["cmake"].items()]
    return [a.replace("\\", "/") if a.startswith("-D") else a for a in args]


# ------------------------------------------------------------------------------------------------- the runner
def vswhere() -> Path:
    return Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft Visual Studio" / \
        "Installer" / "vswhere.exe"


def vs_path() -> Path:
    r = subprocess.run([str(vswhere()), "-latest", "-products", "*", "-requires",
                        "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
                       capture_output=True, text=True)
    path = r.stdout.strip().splitlines()[0] if r.returncode == 0 and r.stdout.strip() else ""
    if not path:
        raise LeanError("vswhere finds no Visual Studio with the C++ x64 tools")
    return Path(path)


def toolsets(vs: Path) -> list[str]:
    """The MSVC toolsets of Visual Studio *vs* that build for x64 on x64 (a folder of another target's alone is not)."""
    folder = vs / "VC" / "Tools" / "MSVC"
    return sorted(p.name for p in folder.iterdir() if (p / "bin" / "Hostx64" / "x64" / "cl.exe").is_file()) \
        if folder.is_dir() else []


def has_toolset(names: list[str], version: str) -> bool:
    return not version or any(n == version or n.startswith(version + ".") for n in names)


def install_toolset(recipe: dict) -> dict:
    """The recipe's MSVC toolset there: installed by Visual Studio's own installer (its component) when the image
    lacks it. Its facts: Visual Studio's folder, the toolsets before and after, the minutes it took."""
    toolset = recipe.get("msvc_toolset") or {}
    version = str(toolset.get("version") or "")
    vs = vs_path()
    before = toolsets(vs)
    facts = {"visual_studio": str(vs), "wanted": version or "(the image's newest)", "before": before}
    if has_toolset(before, version):
        return {**facts, "installed": False}
    installer = vswhere().with_name("vs_installer.exe")
    t = time.time()
    command = [str(installer), "modify", "--installPath", str(vs), "--add", toolset["component"], "--quiet",
               "--norestart", "--nocache"]
    print("> " + " ".join(command), flush=True)
    subprocess.run(command)
    while time.time() - t < 45 * 60 and not has_toolset(toolsets(vs), version):
        time.sleep(15)  # (the installer may hand the work to a process of its own and return first)
    after = toolsets(vs)
    if not has_toolset(after, version):
        raise LeanError(f"Visual Studio's installer did not install {toolset['component']} (toolsets: {after})")
    return {**facts, "installed": True, "after": after, "minutes": round((time.time() - t) / 60, 1)}


def vs_env(toolset: str = "") -> dict[str, str]:
    """The environment of Visual Studio's x64 tools (vcvars64.bat, with -vcvars_ver=*toolset* when given), its
    names upper case (Windows' are case-blind). LeanError when vcvars fails or gives another toolset."""
    bat = vs_path() / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
    chosen = f" -vcvars_ver={toolset}" if toolset else ""
    r = subprocess.run(f'cmd /d /s /c ""{bat}"{chosen} >nul && set"', capture_output=True, text=True, shell=False)
    env = {}
    for line in r.stdout.splitlines():
        name, sep, value = line.partition("=")
        if sep and name:
            env[name.upper()] = value
    got = env.get("VCTOOLSVERSION", "")
    if r.returncode != 0 or not got:
        raise LeanError(f"vcvars64.bat{chosen} failed: {(r.stderr or r.stdout).strip()[-300:]}")
    if toolset and not (got == toolset or got.startswith(toolset + ".")):
        raise LeanError(f"vcvars64.bat{chosen} gave the toolset {got}")
    return env


def tool_versions(env: dict, clang_cl: Path | None = None) -> dict[str, str]:
    """What each build tool says it is (its banner's first line)."""
    def said(command: list[str]) -> str:
        # (Windows finds a program by the starting process's PATH, not the one given to it: found here by env's)
        exe = shutil.which(command[0], path=env.get("PATH")) or command[0]
        try:
            r = subprocess.run([exe, *command[1:]], capture_output=True, text=True, env=env, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"not run: {e}"
        text = (r.stderr + "\n" + r.stdout).strip()
        return next((line.strip() for line in text.splitlines() if re.search(r"\d+\.\d+", line)), text[:200])

    out = {"cl": said(["cl"]), "link": said(["link", "/?"]), "cmake": said(["cmake", "--version"]),
           "ninja": said(["ninja", "--version"]), "vc_tools": env.get("VCTOOLSVERSION", ""),
           "windows_sdk": env.get("WINDOWSSDKVERSION", "").strip("\\")}
    if clang_cl is not None:
        out["clang_cl"] = said([str(clang_cl), "--version"])
    return out


def clang_cl_path(vs: Path) -> Path:
    """Visual Studio's own clang-cl (its LLVM component), else one on PATH."""
    path = vs / "VC" / "Tools" / "Llvm" / "x64" / "bin" / "clang-cl.exe"
    if path.is_file():
        return path
    found = shutil.which("clang-cl")
    if not found:
        raise LeanError("no clang-cl: Visual Studio's LLVM component is not installed and none is on PATH")
    return Path(found)


def kill_tree(pid: int) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
    else:
        import signal

        try:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
        except OSError:
            pass


def run_logged(command: list[str], env: dict | None, cwd: Path, log: Path, stop_at: float | None = None,
               watch: Callable[[], str | None] | None = None, every_s: float = 20.0) -> tuple[str, int]:
    """*command* run with its output written to *log* and the console as it comes: ("done", 0), ("failed", its exit
    code), ("cut", -1) when *stop_at* (seconds since the epoch) came first - the process and every one it started
    stopped -, or ("refused", -1) when *watch* (asked every *every_s* s) said why it must not go on."""
    log.parent.mkdir(parents=True, exist_ok=True)
    print("> " + " ".join(str(c) for c in command), flush=True)
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32" else \
        {"start_new_session": True}
    with open(log, "a", encoding="utf-8", errors="replace") as out:
        process = subprocess.Popen([str(c) for c in command], cwd=cwd, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **kw)

        def pump() -> None:
            for raw in iter(process.stdout.readline, b""):
                line = raw.decode("utf-8", "replace")
                out.write(line)
                out.flush()  # (whoever watches the log reads whole lines, not a buffer's part)
                sys.stdout.write(line)

        reader = threading.Thread(target=pump, daemon=True)
        reader.start()
        asked = time.time()
        state = ""
        while process.poll() is None:
            time.sleep(0.5)
            if stop_at is not None and time.time() >= stop_at:
                state = "cut"
            elif watch is not None and time.time() - asked >= every_s:
                asked = time.time()
                why = watch()
                if why:
                    print(f"\nStopped: {why}", flush=True)
                    out.write(f"\nStopped: {why}\n")
                    state = "refused"
            if state:
                kill_tree(process.pid)
                process.wait()
                reader.join(30)
                return state, -1
        reader.join(60)
    code = process.returncode
    return ("done", 0) if code == 0 else ("failed", code)


def github_output(**values: str) -> None:
    """Values for the workflow's later steps (the step's outputs), when run by a workflow."""
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            for k, v in values.items():
                f.write(f"{k}={v}\n")


# ------------------------------------------------------------------------------------------------- sources
def source_entry(recipe: dict, name: str) -> dict:
    """A source of the recipe as `msix_native.fetch` takes a package."""
    s = recipe[name]
    return {"name": name, "file": s["file"], "url": s["url"], "sha256": s["sha256"], "size": s["size"]}


def extract_tar(archive: Path, dest: Path) -> Path:
    """*archive* (a .tar.gz) unpacked into *dest* (made anew), the archive's file times kept: its one top folder."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    with tarfile.open(archive, "r:*") as tar:
        tar.extractall(dest, filter="data")
    tops = [p for p in dest.iterdir()]
    if len(tops) != 1 or not tops[0].is_dir():
        raise LeanError(f"{archive.name}: not one top folder ({', '.join(p.name for p in tops[:5])})")
    return tops[0]


def apply_patches(src: Path, patches: list[dict]) -> list[str]:
    """Each patch's old text replaced by its new one in its file under *src* (its line ends kept): what was done.
    A file already patched is left as it is; LeanError when the old text is not there exactly once."""
    done = []
    for patch in patches:
        path = src / patch["file"]
        data = path.read_bytes()
        crlf = b"\r\n" in data
        text = data.decode("utf-8").replace("\r\n", "\n")
        count = text.count(patch["old"])
        if count == 0 and patch["new"] in text:
            done.append(f"{patch['file']}: already patched")
            continue
        if count != 1:
            raise LeanError(f"{patch['file']}: the patch's old text is there {count} times, not once")
        text = text.replace(patch["old"], patch["new"])
        path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        done.append(f"{patch['file']}: {patch['new'].strip()}")
    return done


def add_files(src: Path, files: list[dict]) -> list[str]:
    """Each of the recipe's own files (its "files") written under *src* with LF line ends: what was done. One already
    there with the same text is left as it is; LeanError when the source has a file of that name with another text."""
    done = []
    for added in files:
        path = src / added["file"]
        if path.exists():
            if path.read_bytes().replace(b"\r\n", b"\n") != added["text"].encode("utf-8"):
                raise LeanError(f"{added['file']}: torch's source has a file of that name with another text")
            done.append(f"{added['file']}: already there")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(added["text"], "utf-8", newline="\n")
        done.append(f"{added['file']}: added, {len(added['text'].splitlines())} lines")
    return done


def prepare(recipe: dict, work: Path, downloads: Path) -> dict:
    """The sources downloaded into *downloads* (each checked against the recipe's size and SHA-256, llvm-openmp
    against the lock), unpacked in *work* (torch in src, OpenBLAS in obs, LLVM's OpenMP in omp, sccache in
    sccache-bin), torch patched and the recipe's files added to it; a stamp keeps a second run from doing it again."""
    key = recipe_key()
    stamp = work / "prepared.json"
    if stamp.is_file() and json.loads(stamp.read_text("utf-8")).get("recipe") == key:
        return json.loads(stamp.read_text("utf-8"))
    work.mkdir(parents=True, exist_ok=True)
    facts: dict = {"recipe": key, "sources": {}}
    paths = {}
    for name in SOURCES:
        t = time.time()
        paths[name] = native.fetch(source_entry(recipe, name), downloads)
        facts["sources"][name] = {"file": recipe[name]["file"], "bytes": recipe[name]["size"],
                                  "seconds": round(time.time() - t, 1)}
    omp_entry = openmp_package()
    paths["openmp"] = native.fetch(omp_entry, downloads)
    facts["sources"]["llvm-openmp"] = {"file": omp_entry["file"], "bytes": omp_entry["size"]}
    t = time.time()
    top = extract_tar(paths["torch"], work / "x")  # (short: the source's deepest paths stay short)
    src = work / "src"
    if src.exists():
        shutil.rmtree(src)
    top.rename(src)
    shutil.rmtree(work / "x")
    facts["torch_unpacked_seconds"] = round(time.time() - t, 1)
    facts["patched"] = apply_patches(src, recipe.get("patches") or [])
    facts["added"] = add_files(src, recipe.get("files") or [])  # (before CMake globs ATen's kernels: `configure`)
    top = extract_tar(paths["openblas"], work / "y")
    if (work / "obs").exists():
        shutil.rmtree(work / "obs")
    top.rename(work / "obs")
    facts["openblas_patched"] = apply_patches(work / "obs", recipe["openblas"].get("patches") or [])
    shutil.rmtree(work / "y")
    reader, unzstd = native.zstd_reader()
    folder = native.unpack(paths["openmp"], work / "omp", unzstd)
    index = native.index_of(folder)
    if (index.get("name"), index.get("version"), index.get("build")) != \
            (omp_entry["name"], omp_entry["version"], omp_entry["build"]):
        raise LeanError(f"{omp_entry['file']}: its index.json is not the lock's")
    for rel in ("Library/lib/libomp.lib", "Library/include/omp.h", *recipe["wheel"]["add_from_openmp"]):
        if not (folder / rel).is_file():
            raise LeanError(f"{omp_entry['file']} has no {rel}")
    facts["zstd"] = reader
    with zipfile.ZipFile(paths["sccache"]) as z:
        target = work / "sccache-bin"
        if target.exists():
            shutil.rmtree(target)
        z.extractall(target)
    found = sorted(target.rglob("sccache.exe"))
    if len(found) != 1:
        raise LeanError(f"{recipe['sccache']['file']}: not one sccache.exe in it")
    facts["sccache"] = str(found[0])
    stamp.write_text(json.dumps(facts, indent=1), "utf-8")
    return facts


def sccache_exe(work: Path) -> Path:
    found = sorted((work / "sccache-bin").rglob("sccache.exe"))
    if len(found) != 1:
        raise LeanError("sccache is not unpacked: run prepare first")
    return found[0]


# ------------------------------------------------------------------------------------------------- OpenBLAS
def build_openblas(recipe: dict, work: Path, env: dict, logs: Path) -> dict:
    """OpenBLAS configured, built and installed into work\\ob (its own stamp: `openblas_key`; a folder restored from
    the cache with the same key is taken as it is). Its facts: the key, the DLL, what it imports, the minutes."""
    key = openblas_key(recipe)
    stamp = work / "ob" / "lean-openblas.json"
    if stamp.is_file() and json.loads(stamp.read_text("utf-8")).get("key") == key:
        return {**json.loads(stamp.read_text("utf-8")), "built_here": False}
    vs = vs_path()
    clang = clang_cl_path(vs)
    t = time.time()
    for folder in (work / "obb", work / "ob"):
        if folder.exists():
            shutil.rmtree(folder)
    state, code = run_logged(["cmake", *openblas_cmake_args(recipe, work, clang)], env, work, logs / "openblas.log")
    if state != "done":
        raise LeanError(f"OpenBLAS's configure failed (exit code {code}; logs\\openblas.log)")
    state, code = run_logged(["cmake", "--build", str(work / "obb"), "--target", "install", "--parallel",
                              str(os.cpu_count() or 4)], env, work, logs / "openblas.log")
    if state != "done":
        raise LeanError(f"OpenBLAS's build failed (exit code {code}; logs\\openblas.log)")
    dlls = sorted(p.name for p in (work / "ob" / "bin").glob("*.dll"))
    libs = sorted(p.name for p in (work / "ob" / "lib").glob("*.lib"))
    if not dlls or "openblas.lib" not in [n.lower() for n in libs]:
        raise LeanError(f"OpenBLAS installed no DLL or no openblas.lib (bin: {dlls}, lib: {libs})")
    imports = {name: sorted(native.pe_info(work / "ob" / "bin" / name).imports) for name in dlls}
    if not any("libomp.dll" in i for i in imports.values()):
        raise LeanError(f"OpenBLAS does not import LLVM's libomp.dll: {imports}")
    facts = {"key": key, "version": recipe["openblas"]["version"], "dlls": dlls, "imports": imports,
             "linker": {name: native.pe_info(work / "ob" / "bin" / name).linker for name in dlls},
             "tools": tool_versions(env, clang), "minutes": round((time.time() - t) / 60, 1)}
    stamp.write_text(json.dumps(facts, indent=1), "utf-8")
    return {**facts, "built_here": True}


# ------------------------------------------------------------------------------------------------- torch
def licence_list(src: Path) -> list[str]:
    """The licence files torch's wheel carries (its pyproject.toml's license-files), each said there or not."""
    import tomllib

    files = tomllib.loads((src / "pyproject.toml").read_text("utf-8"))["project"].get("license-files") or []
    return [f"{f}{'' if (src / f).is_file() else ' (NOT in the source)'}" for f in files]


def configured(log: str) -> bool:
    """Whether CMake has ended its configuration in *log*, so that torch's summary stands there whole: "Configuring
    done" after the last summary's first line."""
    at = log.rfind("******** Summary ********")
    return at >= 0 and "Configuring done" in log[at:]


def check_configure(recipe: dict, build_dir: Path, log_text: str) -> tuple[list[str], dict]:
    """The configuration's problems and its facts (the summary's values, the forwarded switches' final values, the
    cache entries the recipe names), read from the log and *build_dir*."""
    summary = summary_values(log_text)
    forwarded_file = build_dir / "env_forwarded.txt"
    forwarded = read_forwarded(forwarded_file.read_text("utf-8")) if forwarded_file.is_file() else {}
    cache_file = build_dir / "CMakeCache.txt"
    cache = read_cache(cache_file.read_text("utf-8", errors="replace")) if cache_file.is_file() else {}
    problems = configuration_problems(recipe, summary, forwarded, cache)
    if not forwarded:
        problems.append("no env_forwarded.txt in the build folder")
    shown = {k: cache.get(k, "") for k in sorted({*recipe["expect"].get("cache_contains", {}), "BLAS",
                                                 "OpenMP_CXX_FLAGS", "OpenMP_C_FLAGS", "OpenBLAS_INCLUDE_DIR",
                                                 "CMAKE_CXX_COMPILER", "CMAKE_CXX_COMPILER_LAUNCHER",
                                                 "CMAKE_BUILD_TYPE"})}
    return problems, {"summary": summary, "forwarded": forwarded, "cache": shown}


def configure(recipe: dict, work: Path, logs: Path) -> dict:
    """torch configured by CMake alone, as its build will be (the same environment, Ninja, Release) in work\\cfg:
    CMake's summary, every forwarded switch's final value, the cache entries the recipe names and the licence list
    printed and kept (logs\\configure.json). LeanError on a value the recipe does not want."""
    vs_base = vs_env(str((recipe.get("msvc_toolset") or {}).get("version") or ""))
    jobs = jobs_for(memory_bytes(), os.cpu_count() or 1, recipe["build"]["memory_per_job_gb"])
    env = build_env(recipe, work, vs_base, jobs)
    build_dir = work / "cfg"
    if build_dir.exists():
        shutil.rmtree(build_dir)
    log = logs / "configure.log"
    log.unlink(missing_ok=True)
    t = time.time()
    state, code = run_logged(["cmake", "-S", str(work / "src"), "-B", str(build_dir), "-G", "Ninja",
                              "-DCMAKE_BUILD_TYPE=Release", f"-DPython_EXECUTABLE={sys.executable}"], env,
                             work, log)
    problems, facts = check_configure(recipe, build_dir, log.read_text("utf-8", errors="replace"))
    if state != "done":
        problems.insert(0, f"CMake's configure failed (exit code {code})")
    facts.update({"problems": problems, "minutes": round((time.time() - t) / 60, 1), "jobs": jobs,
                  "tools": tool_versions(env), "licences": licence_list(work / "src"),
                  "licences_added": ["NOTICE (torch's)", "OpenBLAS's LICENSE", "llvm-openmp's info/licenses"]})
    (logs / "configure.json").write_text(json.dumps(facts, indent=1), "utf-8")
    print("\nThe switches' final values (env_forwarded.txt):")
    for name, value in sorted(facts["forwarded"].items()):
        print(f"  {name} = {value}")
    print("CMakeCache.txt:")
    for name, value in facts["cache"].items():
        print(f"  {name} = {value}")
    print(f"The wheel's licence files ({len(facts['licences'])}, and {', '.join(facts['licences_added'])}):")
    for line in facts["licences"]:
        print(f"  {line}")
    for line in problems:
        print(f"::error title=Lean torch configure::{line}")
    if problems:
        raise LeanError(f"the configuration is not the recipe's: {problems[0]}")
    return facts


# ------------------------------------------------------------------------------------------------- the probe
# Before hours of building: the recipe's files of torch compiled as the build will compile them, and pocketfft's vector
# path (the recipe's LeanPocketfft.h) built with each CPU capability's flags and compared bit for bit with pocketfft's
# scalar path built with mkl/SpectralOps.cpp's flags, as revision 4 called it - by the runner's MSVC, with the flags of
# the configuration's compile_commands.json.
PROBE_CPP = r'''
// The lean build's probe (tools/lean_torch.py probe), built by the runner's MSVC with the flags torch's build gives:
// LEAN_PROBE_REF with mkl/SpectralOps.cpp's, pocketfft's calls as revision 4 made them (its scalar path), else with
// the flags of a copy of ATen/native/cpu/LeanFFTKernel.cpp, the recipe's kernel as SpectralOps.cpp calls it (its
// complex-to-real transform over several axes in two calls). Each case's result is written to OUT/LABEL-CASE.bin for
// tools/lean_torch.py to compare bit for bit; the lanes and LaMa's FFT pairs (one thread) are printed as JSON.
#include <chrono>
#include <cmath>
#include <complex>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <string>
#include <type_traits>
#include <vector>

#ifdef LEAN_PROBE_REF
#include <pocketfft_hdronly.h>
#else
#include <ATen/native/cpu/LeanPocketfft.h>
#endif

namespace {

using shape_v = std::vector<std::size_t>;
using stride_v = std::vector<std::ptrdiff_t>;

#ifdef LEAN_PROBE_REF
constexpr std::size_t float_lanes = pocketfft::detail::VLEN<float>::val;
constexpr std::size_t double_lanes = pocketfft::detail::VLEN<double>::val;
#else
constexpr std::size_t float_lanes = lean_pocketfft_float_lanes;
constexpr std::size_t double_lanes = lean_pocketfft_double_lanes;
#endif

template <typename T>
void r2c(const shape_v& shape, const stride_v& si, const stride_v& so, const shape_v& axes, const T* in,
         std::complex<T>* out, T fct) {
#ifdef LEAN_PROBE_REF
  pocketfft::r2c(shape, si, so, axes, true, in, out, fct);
#else
  lean_pocketfft_kernel(0, std::is_same<T, double>::value, shape, si, so, axes, true, in, out, double(fct));
#endif
}

template <typename T>
void c2c(const shape_v& shape, const stride_v& si, const stride_v& so, const shape_v& axes, bool forward,
         const std::complex<T>* in, std::complex<T>* out, T fct) {
#ifdef LEAN_PROBE_REF
  pocketfft::c2c(shape, si, so, axes, forward, in, out, fct);
#else
  lean_pocketfft_kernel(2, std::is_same<T, double>::value, shape, si, so, axes, forward, in, out, double(fct));
#endif
}

template <typename T>
void c2r(const shape_v& shape, const stride_v& si, const stride_v& so, const shape_v& axes,
         const std::complex<T>* in, T* out, T fct) {
#ifdef LEAN_PROBE_REF
  pocketfft::c2r(shape, si, so, axes, false, in, out, fct);
#else
  const bool is_double = std::is_same<T, double>::value;
  if (axes.size() == 1) {
    lean_pocketfft_kernel(1, is_double, shape, si, so, axes, false, in, out, double(fct));
    return;
  }
  // as SpectralOps.cpp's lean_c2r: complex to complex over every axis but the last into a contiguous temporary,
  // then complex to real over the last
  shape_v half(shape);
  half[axes.back()] = shape[axes.back()] / 2 + 1;
  stride_v between(half.size());
  std::ptrdiff_t step = sizeof(std::complex<T>);
  for (std::size_t i = half.size(); i-- > 0;) {
    between[i] = step;
    step *= static_cast<std::ptrdiff_t>(half[i]);
  }
  std::size_t count = 1;
  for (auto n : half) count *= n;
  std::vector<std::complex<T>> tmp(count);
  lean_pocketfft_kernel(2, is_double, half, si, between, shape_v(axes.begin(), axes.end() - 1), false, in,
                        tmp.data(), 1.0);
  lean_pocketfft_kernel(1, is_double, shape, between, so, shape_v{axes.back()}, false, tmp.data(), out, double(fct));
#endif
}

// the values: a linear congruential generator's top 24 bits, each exact in float and in double, in [-1, 1)
struct Values {
  std::uint64_t state;
  explicit Values(std::uint64_t seed) : state(seed * 0x9E3779B97F4A7C15ULL + 1) {}
  double next() {
    state = state * 6364136223846793005ULL + 1442695040888963407ULL;
    return static_cast<double>(static_cast<std::int64_t>(state >> 40) - 8388608) / 8388608.0;
  }
};

enum Kind { R2C, C2R, C2C };
enum Norm { NONE, BY_N, BY_ROOT_N };

struct Case {
  const char* name;
  Kind kind;
  bool is_double;
  shape_v shape;      // the transform's: the real input's (r2c), the real output's (c2r), both (c2c)
  shape_v axes;
  bool forward;       // c2c's
  Norm norm;
  stride_v in_values; // the input's strides in values; empty: contiguous
};

std::size_t product(const shape_v& s) {
  std::size_t n = 1;
  for (auto v : s) n *= v;
  return n;
}

stride_v contiguous(const shape_v& s) {
  stride_v out(s.size());
  std::ptrdiff_t step = 1;
  for (std::size_t i = s.size(); i-- > 0;) {
    out[i] = step;
    step *= static_cast<std::ptrdiff_t>(s[i]);
  }
  return out;
}

template <typename T>
T factor(const Case& c) {
  std::size_t n = 1;
  for (auto a : c.axes) n *= c.shape[a];
  const T one = static_cast<T>(1);
  if (c.norm == BY_N) return one / static_cast<T>(n);
  if (c.norm == BY_ROOT_N) return one / std::sqrt(static_cast<T>(n));
  return one;
}

template <typename T>
std::vector<char> run_case(const Case& c, std::uint64_t seed) {
  using C = std::complex<T>;
  shape_v in_shape(c.shape), out_shape(c.shape);
  const std::size_t last = c.axes.back();
  if (c.kind == R2C) out_shape[last] = c.shape[last] / 2 + 1;
  if (c.kind == C2R) in_shape[last] = c.shape[last] / 2 + 1;
  const stride_v in_values = c.in_values.empty() ? contiguous(in_shape) : c.in_values;
  std::size_t storage = 1;
  for (std::size_t i = 0; i < in_shape.size(); ++i) storage += (in_shape[i] - 1) * std::size_t(in_values[i]);
  const bool complex_in = c.kind != R2C;
  const bool complex_out = c.kind != C2R;
  std::vector<T> in(storage * (complex_in ? 2 : 1));
  Values g(seed);
  for (auto& v : in) v = static_cast<T>(g.next());
  const std::size_t in_size = complex_in ? sizeof(C) : sizeof(T);
  const std::size_t out_size = complex_out ? sizeof(C) : sizeof(T);
  stride_v si(in_values.size()), so = contiguous(out_shape);
  for (std::size_t i = 0; i < si.size(); ++i) si[i] = in_values[i] * std::ptrdiff_t(in_size);
  for (auto& s : so) s *= std::ptrdiff_t(out_size);
  std::vector<char> out(product(out_shape) * out_size);
  const T fct = factor<T>(c);
  if (c.kind == R2C) {
    r2c<T>(c.shape, si, so, c.axes, in.data(), reinterpret_cast<C*>(out.data()), fct);
  } else if (c.kind == C2R) {
    c2r<T>(c.shape, si, so, c.axes, reinterpret_cast<const C*>(in.data()), reinterpret_cast<T*>(out.data()), fct);
  } else {
    c2c<T>(c.shape, si, so, c.axes, c.forward, reinterpret_cast<const C*>(in.data()),
           reinterpret_cast<C*>(out.data()), fct);
  }
  return out;
}

// LaMa's 36 rfftn/irfftn pairs (norm "ortho", the last two axes) on (1, 192, h, w): the best of five, in seconds
double pairs(std::size_t h, std::size_t w) {
  const shape_v shape{1, 192, h, w}, axes{2, 3};
  const shape_v half{1, 192, h, w / 2 + 1};
  std::vector<float> x(product(shape)), back(product(shape));
  std::vector<std::complex<float>> spec(product(half));
  Values g(7);
  for (auto& v : x) v = static_cast<float>(g.next());
  stride_v real = contiguous(shape), cplx = contiguous(half);
  for (auto& s : real) s *= std::ptrdiff_t(sizeof(float));
  for (auto& s : cplx) s *= std::ptrdiff_t(sizeof(std::complex<float>));
  const float fct = 1.0f / std::sqrt(static_cast<float>(h * w));
  double best = 1e30;
  for (int round = 0; round < 6; ++round) {
    const auto t = std::chrono::steady_clock::now();
    for (int i = 0; i < 36; ++i) {
      r2c<float>(shape, real, cplx, axes, x.data(), spec.data(), fct);
      c2r<float>(shape, cplx, real, axes, spec.data(), back.data(), fct);
    }
    const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count();
    if (round > 0 && s < best) best = s;  // (the first round warms the plans and the pages)
  }
  return best;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 3) {
    std::fprintf(stderr, "usage: probe OUT LABEL\n");
    return 2;
  }
  const std::string folder = argv[1], label = argv[2];
  const std::size_t lama = 192 * 32 * 33;
  const std::vector<Case> cases = {
      {"lama_window_r2c", R2C, false, {1, 192, 32, 33}, {2, 3}, true, BY_ROOT_N, {}},
      {"lama_window_c2r", C2R, false, {1, 192, 32, 33}, {2, 3}, false, BY_ROOT_N, {}},
      {"lama_tiled_r2c", R2C, false, {1, 192, 64, 66}, {2, 3}, true, BY_ROOT_N, {}},
      {"lama_tiled_c2r", C2R, false, {1, 192, 64, 66}, {2, 3}, false, BY_ROOT_N, {}},
      {"r2c_one_axis_999", R2C, false, {8, 999}, {1}, true, NONE, {}},
      {"c2r_one_axis_64", C2R, false, {16, 64}, {1}, false, BY_N, {}},
      {"r2c_middle_axis", R2C, false, {12, 40, 9}, {1}, true, NONE, {}},
      {"c2c_3d_forward", C2C, false, {6, 20, 24, 30}, {1, 2, 3}, true, NONE, {}},
      {"c2c_3d_backward", C2C, false, {6, 20, 24, 30}, {1, 2, 3}, false, BY_N, {}},
      {"c2c_bluestein_1009", C2C, false, {4, 1009}, {1}, true, BY_ROOT_N, {}},
      {"r2c_bluestein_1013", R2C, false, {3, 1013}, {1}, true, NONE, {}},
      {"r2c_odd", R2C, false, {5, 31, 45}, {1, 2}, true, BY_ROOT_N, {}},
      {"c2r_odd", C2R, false, {5, 31, 45}, {1, 2}, false, BY_ROOT_N, {}},
      {"c2r_three_axes", C2R, false, {4, 12, 16, 18}, {1, 2, 3}, false, BY_N, {}},
      {"r2c_batch_of_one", R2C, false, {1, 1, 50, 70}, {2, 3}, true, BY_ROOT_N, {}},
      {"r2c_channels_last", R2C, false, {1, 192, 32, 33}, {2, 3}, true, BY_ROOT_N,
       {std::ptrdiff_t(lama), 1, 33 * 192, 192}},
      {"r2c_every_other", R2C, false, {4, 64, 40}, {1, 2}, true, NONE, {64 * 80, 80, 2}},
      {"c2r_permuted_spectrum", C2R, false, {1, 192, 32, 33}, {2, 3}, false, BY_ROOT_N,
       {32 * 17 * 192, 1, 17 * 192, 192}},
      {"r2c_expanded", R2C, false, {8, 32, 33}, {1, 2}, true, BY_ROOT_N, {0, 33, 1}},
      {"double_r2c", R2C, true, {3, 64, 66}, {1, 2}, true, BY_ROOT_N, {}},
      {"double_c2r", C2R, true, {3, 64, 66}, {1, 2}, false, BY_ROOT_N, {}},
      {"double_c2c", C2C, true, {2, 48, 50}, {1, 2}, true, NONE, {}},
  };
  std::printf("{\"label\": \"%s\", \"float_lanes\": %zu, \"double_lanes\": %zu, \"cases\": {", label.c_str(),
              float_lanes, double_lanes);
  for (std::size_t i = 0; i < cases.size(); ++i) {
    const Case& c = cases[i];
    const std::vector<char> out = c.is_double ? run_case<double>(c, i + 1) : run_case<float>(c, i + 1);
    const std::string path = folder + "/" + label + "-" + c.name + ".bin";
    std::FILE* f = std::fopen(path.c_str(), "wb");
    if (!f || std::fwrite(out.data(), 1, out.size(), f) != out.size()) {
      std::fprintf(stderr, "cannot write %s\n", path.c_str());
      return 1;
    }
    std::fclose(f);
    std::printf("%s\"%s\": %zu", i ? ", " : "", c.name, out.size());
  }
  std::printf("}, \"pairs_s\": {\"(1, 192, 32, 33)\": %.4f, \"(1, 192, 64, 66)\": %.4f}}\n", pairs(32, 33),
              pairs(64, 66));
  return 0;
}
'''
PROBE_SOURCES = {"SpectralOps": "aten/src/ATen/native/mkl/SpectralOps.cpp",
                 **{cap: f"aten/src/ATen/native/cpu/LeanFFTKernel.cpp.{cap}.cpp"
                    for cap in ("DEFAULT", "AVX2", "AVX512")}}
# each build of the probe: the compile command whose flags it takes, what it adds, its lanes (floats, doubles)
PROBE_BUILDS = {"REF": ("SpectralOps", ["/DLEAN_PROBE_REF"], (1, 1)),
                "SCALAR": ("DEFAULT", ["/DLEAN_POCKETFFT_SCALAR"], (1, 1)),
                "DEFAULT": ("DEFAULT", [], (4, 2)),
                "AVX2": ("AVX2", [], (8, 4)),
                "AVX512": ("AVX512", [], (8, 4))}
# what a build needs of the processor to run (IsProcessorFeaturePresent: PF_AVX2_, PF_AVX512F_INSTRUCTIONS_AVAILABLE)
PROBE_RUN_NEEDS = {"AVX2": 40, "AVX512": 41}
PROBE_MAY_NOT_RUN = ("AVX512",)  # (ATen gives a processor with AVX-512 the AVX2 build's kernel: `LeanFFTKernel.cpp`)
DROPPED_FLAGS = {"/c", "-c", "--", "/showIncludes", "-showIncludes", "/FS", "-FS", "/Zi", "-Zi", "/Z7", "-Z7", "/MP",
                 "-MP"}


def split_command(text: str) -> list[str]:
    """A Windows command line split as CommandLineToArgvW splits it: blanks part the arguments outside quotes, and
    backslashes are themselves except before a quote (2n of them and a quote: n and a quote that opens or closes;
    2n + 1: n and a quote that is one)."""
    args: list[str] = []
    word: list[str] = []
    started, quoted, i = False, False, 0
    while i < len(text):
        c = text[i]
        if c == "\\":
            n = len(text[i:]) - len(text[i:].lstrip("\\"))
            i += n
            if i < len(text) and text[i] == '"':
                word.append("\\" * (n // 2))
                if n % 2:
                    word.append('"')
                    i += 1
            else:
                word.append("\\" * n)
            started = True
            continue
        if c == '"':
            quoted, started = not quoted, True
        elif c in " \t" and not quoted:
            if started:
                args.append("".join(word))
                word, started = [], False
        else:
            word.append(c)
            started = True
        i += 1
    if started:
        args.append("".join(word))
    return args


def compile_entries(build_dir: Path) -> dict[str, dict]:
    """The entries of *build_dir*'s compile_commands.json the probe takes (`PROBE_SOURCES`): each with its file,
    folder and arguments. LeanError when there is no such file (CMAKE_EXPORT_COMPILE_COMMANDS, torch's own)."""
    path = build_dir / "compile_commands.json"
    if not path.is_file():
        raise LeanError(f"no {path}: configure first")
    out: dict[str, dict] = {}
    for entry in json.loads(path.read_text("utf-8")):
        name = str(entry.get("file", "")).replace("\\", "/").lower()
        for key, rel in PROBE_SOURCES.items():
            if name.endswith("/" + rel.lower()):
                args = entry.get("arguments") or split_command(entry.get("command", ""))
                out[key] = {"file": entry["file"], "directory": entry.get("directory") or str(build_dir), "args": args}
    return out


def compiler_and_flags(args: list[str], source: str) -> tuple[str, list[str]]:
    """A compile command's compiler (cl.exe, after a launcher such as sccache) and its flags without its source and
    what names its output, precompiled header or debug files: what any file may be compiled with."""
    at = next((i for i, a in enumerate(args) if PurePosixPath(a.replace("\\", "/")).name.lower() in ("cl.exe", "cl")),
              0)
    own = source.replace("\\", "/").lower()
    flags = [a for a in args[at + 1:] if a not in DROPPED_FLAGS and a.replace("\\", "/").lower() != own
             and not re.match(r"[/-](Fo|Fd|Fp|Fe|Fa|Fi|FI|Yu|Yc)", a)]
    return args[at], flags


def includes_folder(flags: list[str], tail: str) -> bool:
    """Whether *flags* give a folder ending in *tail* (/ apart) to look for headers in."""
    for i, flag in enumerate(flags):
        m = re.fullmatch(r"[/-](?:external:)?I(.*)", flag)
        if m:
            folder = m.group(1) or (flags[i + 1] if i + 1 < len(flags) else "")
            if folder.replace("\\", "/").rstrip("/").lower().endswith(tail.lower()):
                return True
    return False


def processor_has(feature: int) -> bool:
    """Whether Windows says this processor has *feature* (IsProcessorFeaturePresent)."""
    if sys.platform != "win32":
        return False
    import ctypes

    return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(feature))


def _errors(text: str) -> str:
    """A compiler's first error lines (or its last lines when it names none)."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    errors = [line for line in lines if re.search(r"\berror\b|\bC\d{4}\b", line)]
    return " / ".join((errors or lines[-4:])[:4])[:600]


def compile_torch_file(entry: dict, folder: Path, env: dict) -> dict:
    """One of torch's files compiled as its build will (its own flags, the object into *folder*): compiled, failed
    (the compiler's errors), or not proven where it needs a header the build makes that is not there yet (C1083)."""
    compiler, flags = compiler_and_flags(entry["args"], entry["file"])
    obj = folder / (PurePosixPath(entry["file"].replace("\\", "/")).name + ".obj")
    t = time.time()
    r = subprocess.run([compiler, *flags, "/c", f"/Fo{obj}", entry["file"]], cwd=entry["directory"], env=env,
                       capture_output=True, text=True, errors="replace", timeout=1800)
    out = {"seconds": round(time.time() - t, 1)}
    said = r.stdout + r.stderr
    if r.returncode == 0 and obj.is_file():
        return {**out, "state": "compiled"}
    if "C1083" in said:
        return {**out, "state": "not proven: it needs a header the build makes", "said": _errors(said)}
    return {**out, "state": "failed", "said": _errors(said)}


def probe_outputs(folder: Path, label: str) -> tuple[list[str], list[str]]:
    """The cases *label*'s build gave bit for bit as REF's, and those it did not (with how many 4-byte words apart)."""
    same, differ = [], []
    for ref in sorted(folder.glob("REF-*.bin")):
        case = ref.name[len("REF-"):-len(".bin")]
        mine = folder / f"{label}-{case}.bin"
        a, b = ref.read_bytes(), mine.read_bytes() if mine.is_file() else b""
        if a == b:
            same.append(case)
        else:
            words = sum(1 for k in range(0, min(len(a), len(b)) - 3, 4) if a[k:k + 4] != b[k:k + 4])
            differ.append(f"{case} ({words} of {len(a) // 4} words)" if len(a) == len(b) else f"{case} (its size)")
    return same, differ


def probe_problems(facts: dict) -> list[str]:
    """What the probe's facts (`probe`) say is wrong: a source the configuration does not compile (the recipe's kernel
    not taken by ATen's code generation), a copy of the kernel without pocketfft's folder, a file of torch's that does
    not compile, a build of the probe that did not compile or run (AVX512's may lack its processor), lanes not the
    capability's, a case not bit for bit REF's."""
    problems = []
    found = facts.get("found") or []
    for name in ("SpectralOps", "DEFAULT", "AVX2"):
        if name not in found:
            problems.append(f"the configuration compiles no {PROBE_SOURCES[name]}"
                            + ("" if name == "SpectralOps" else ": ATen's code generation did not take the recipe's "
                               "LeanFFTKernel.cpp"))
    for cap, there in (facts.get("pocketfft_folder") or {}).items():
        if not there:
            problems.append(f"LeanFFTKernel.cpp.{cap}.cpp is not given pocketfft's folder (the recipe's patch of "
                            "caffe2/CMakeLists.txt)")
    for name, done in (facts.get("torch_files") or {}).items():
        if done.get("state") == "failed":
            problems.append(f"{PROBE_SOURCES[name]} does not compile: {done.get('said')}")
    builds = facts.get("builds") or {}
    for label, (_base, _extra, lanes) in PROBE_BUILDS.items():
        build = builds.get(label) or {"state": "not built"}
        state = build.get("state", "")
        if state != "ran":
            if not (label in PROBE_MAY_NOT_RUN and state.startswith("not run")):
                problems.append(f"the probe's {label} build {state}"
                                + (f": {build['said']}" if build.get("said") else ""))
            continue
        if build.get("lanes") != list(lanes):
            problems.append(f"the probe's {label} build has {build.get('lanes')} lanes (floats, doubles), not "
                            f"{list(lanes)}")
        if label != "REF" and (build.get("differ") or not build.get("identical")):
            problems.append(f"pocketfft's {label} build is not bit for bit its scalar path (REF): "
                            + (", ".join(build.get("differ") or []) or "nothing compared"))
    return problems


def probe(recipe: dict, work: Path, logs: Path) -> dict:
    """Before the build, by the runner's MSVC with the flags of the configuration's compile_commands.json (work\\cfg):
    ATen's code generation (ninja's ATEN_CPU_FILES_GEN_TARGET in work\\cfg), then mkl/SpectralOps.cpp and each copy of
    the recipe's LeanFFTKernel.cpp compiled as the build will; then `PROBE_CPP` built five times (`PROBE_BUILDS`: REF
    with SpectralOps.cpp's flags, pocketfft's scalar path as revision 4 called it; SCALAR, DEFAULT, AVX2, AVX512 with
    the kernel's copies' flags, the recipe's LeanPocketfft.h), each run that this processor can run, its lanes and
    each case's bits compared with REF's, and LaMa's FFT pairs timed with one thread. The facts into logs\\probe.json;
    LeanError on a problem (`probe_problems`)."""
    t = time.time()
    vs_base = vs_env(str((recipe.get("msvc_toolset") or {}).get("version") or ""))
    # (configure's environment: LLVM's OpenMP and OpenBLAS where torch's flags and the probe's programs look for them)
    env = build_env(recipe, work, vs_base, jobs_for(memory_bytes(), os.cpu_count() or 1,
                                                    recipe["build"]["memory_per_job_gb"]))
    build_dir = work / "cfg"
    folder = work / "probe"
    if folder.exists():
        shutil.rmtree(folder)
    out_dir = folder / "out"
    out_dir.mkdir(parents=True)
    source = folder / "lean_probe.cpp"
    source.write_text(PROBE_CPP, "utf-8", newline="\n")
    entries = compile_entries(build_dir)
    facts: dict = {"compiler": tool_versions(env).get("cl", ""), "found": sorted(entries),
                   "pocketfft_folder": {cap: includes_folder(entries[cap]["args"], "third_party/pocketfft")
                                        for cap in ("DEFAULT", "AVX2", "AVX512") if cap in entries},
                   "processor": {"avx2": processor_has(40), "avx512": processor_has(41)}}
    ninja = read_cache((build_dir / "CMakeCache.txt").read_text("utf-8", errors="replace")).get(
        "CMAKE_MAKE_PROGRAM") or "ninja"
    g = time.time()
    state, code = run_logged([ninja, "-C", str(build_dir), "ATEN_CPU_FILES_GEN_TARGET"], env, build_dir,
                             logs / "probe-codegen.log", stop_at=time.time() + 25 * 60)
    facts["codegen"] = {"state": state, "exit_code": code, "minutes": round((time.time() - g) / 60, 1)}
    facts["torch_files"] = {name: compile_torch_file(entries[name], folder, env)
                            for name in ("SpectralOps", "DEFAULT", "AVX2", "AVX512") if name in entries}
    facts["builds"] = {}
    for label, (base, extra, lanes) in PROBE_BUILDS.items():
        if base not in entries:
            facts["builds"][label] = {"state": f"not built: no compile command for {PROBE_SOURCES[base]}"}
            continue
        compiler, flags = compiler_and_flags(entries[base]["args"], entries[base]["file"])
        exe, objects = folder / f"probe-{label}.exe", folder / f"obj-{label}"
        objects.mkdir()
        build: dict = {"flags": [f for f in [*flags, *extra] if re.match(r"[/-](arch:|fp:|O\w|DCPU_CAPABILITY=|DLEAN_)",
                                                                         f)], "want_lanes": list(lanes)}
        r = subprocess.run([compiler, *flags, *extra, f"/Fe{exe}", f"/Fo{objects}\\", str(source)],
                           cwd=entries[base]["directory"], env=env, capture_output=True, text=True, errors="replace",
                           timeout=1800)
        if r.returncode != 0 or not exe.is_file():
            build.update(state="did not compile", said=_errors(r.stdout + r.stderr))
        elif label in PROBE_RUN_NEEDS and not processor_has(PROBE_RUN_NEEDS[label]):
            build["state"] = f"not run: this processor has no {label}"
        else:
            r = subprocess.run([str(exe), str(out_dir), label], capture_output=True, text=True, errors="replace",
                               timeout=1800)
            if r.returncode != 0:
                build.update(state=f"did not run (exit code {r.returncode:#x})", said=_errors(r.stdout + r.stderr))
            else:
                got = json.loads(r.stdout.strip().splitlines()[-1])
                build.update(state="ran", lanes=[got["float_lanes"], got["double_lanes"]], pairs_s=got["pairs_s"],
                             cases=len(got["cases"]))
        facts["builds"][label] = build
    if (facts["builds"].get("REF") or {}).get("state") == "ran":
        for label, build in facts["builds"].items():
            if label != "REF" and build.get("state") == "ran":
                same, differ = probe_outputs(out_dir, label)
                build.update(identical=len(same), differ=differ)
    problems = probe_problems(facts)
    facts.update(problems=problems, minutes=round((time.time() - t) / 60, 1))
    (logs / "probe.json").write_text(json.dumps(facts, indent=1), "utf-8")
    print("\n".join(probe_lines(facts)))
    for line in problems:
        print(f"::error title=Lean torch probe::{line}")
    if problems:
        raise LeanError(f"the probe: {problems[0]}")
    return facts


def probe_lines(probed: dict) -> list[str]:
    """What the probe found, as the job's summary says it (Markdown list lines)."""
    builds = probed.get("builds") or {}
    out = [f"- probe before the build ({probed.get('compiler')}): {len(probed.get('problems') or [])} problems in "
           f"{probed.get('minutes')} min; pocketfft's vector path against its scalar path as revision 4 called it "
           f"(REF), each of {(builds.get('REF') or {}).get('cases', '?')} cases bit for bit:"]
    for label, build in builds.items():
        line = f"  - {label} ({' '.join(build.get('flags') or [])}): {build.get('state')}"
        if build.get("lanes"):
            line += f", {build['lanes'][0]} floats or {build['lanes'][1]} doubles a step"
        if label != "REF" and "identical" in build:
            line += f", {build['identical']} cases identical" + (f", NOT: {', '.join(build['differ'])}"
                                                                 if build.get("differ") else "")
        if build.get("pairs_s"):
            line += "; LaMa's 36 FFT pairs with one thread " + ", ".join(
                f"{v} s on {k}" for k, v in build["pairs_s"].items())
        if build.get("said"):
            line += f" ({build['said']})"
        out.append(line)
    codegen = probed.get("codegen") or {}
    files = probed.get("torch_files") or {}
    out.append(f"  - torch's files compiled as the build will, after ATen's code generation ({codegen.get('state')} "
               f"in {codegen.get('minutes')} min): " + "; ".join(
                   f"{PROBE_SOURCES.get(k, k).rsplit('/', 1)[-1]} {v.get('state')}" for k, v in files.items())
               + f"; pocketfft's folder given to the kernel's copies: {json.dumps(probed.get('pocketfft_folder'))}")
    out += [f"  - problem: {p}" for p in probed.get("problems") or []]
    return out


def sccache_run(exe: Path, env: dict, *args: str) -> str:
    r = subprocess.run([str(exe), *args], env=env, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


def build(recipe: dict, work: Path, logs: Path, stop_at: float) -> dict:
    """The wheel built by pip wheel (scikit-build-core, Ninja; build folder work\\b, the same in every job) with
    sccache as the compilers' launcher (its cache work\\sccache, which the workflow restores and saves), stopped at
    *stop_at*; its configuration checked as soon as CMake has written it (stopped when it is not the recipe's). Its
    state: done (the wheel in work\\dist\\built), cut, failed or refused."""
    toolset = str((recipe.get("msvc_toolset") or {}).get("version") or "")
    vs_base = vs_env(toolset)
    jobs = jobs_for(memory_bytes(), os.cpu_count() or 1, recipe["build"]["memory_per_job_gb"])
    exe = sccache_exe(work)
    env = build_env(recipe, work, vs_base, jobs, launcher=exe)
    env.update({"SCCACHE_DIR": str(work / "sccache"), "SCCACHE_CACHE_SIZE": recipe["sccache"]["cache_size"],
                "SCCACHE_IDLE_TIMEOUT": "0", "SCCACHE_ERROR_LOG": str(logs / "sccache-error.log")})
    (work / "sccache").mkdir(parents=True, exist_ok=True)
    dist = work / "dist" / "built"
    if dist.exists():
        shutil.rmtree(dist)
    dist.mkdir(parents=True)
    log = logs / "build.log"
    log.unlink(missing_ok=True)
    print(sccache_run(exe, env, "--stop-server"))
    print(sccache_run(exe, env, "--start-server"))
    build_dir = work / "b"
    checked: dict = {}

    def watch() -> str | None:
        if checked or not (build_dir / "env_forwarded.txt").is_file() or not (build_dir / "build.ninja").is_file():
            return None
        said = log.read_text("utf-8", errors="replace")
        if not configured(said):
            return None
        problems, facts = check_configure(recipe, build_dir, said)
        checked.update(facts, problems=problems)
        (logs / "build-configure.json").write_text(json.dumps(checked, indent=1), "utf-8")
        return f"the configuration is not the recipe's: {'; '.join(problems)}" if problems else None

    t = time.time()
    command = [sys.executable, "-m", "pip", "wheel", str(work / "src"), "--no-build-isolation", "--no-deps",
               "--no-cache-dir", "--disable-pip-version-check", "-v", "-w", str(dist),
               "-C", f"build-dir={build_dir.as_posix()}"]
    try:
        state, code = run_logged(command, env, work, log, stop_at=stop_at, watch=watch)
    finally:
        stats = sccache_run(exe, env, "--show-stats")
        print(stats)
        print(sccache_run(exe, env, "--stop-server"))  # (its cache complete on disk before the workflow saves it)
    (logs / "sccache-stats.txt").write_text(stats + "\n", "utf-8")
    ninja_log = build_dir / ".ninja_log"
    if ninja_log.is_file():
        shutil.copy2(ninja_log, logs / "ninja_log.txt")
    wheels = sorted(dist.glob("torch-*.whl"))
    if state == "done" and len(wheels) != 1:
        state = "failed"
    facts = {"state": state, "exit_code": code, "minutes": round((time.time() - t) / 60, 1), "jobs": jobs,
             "toolset": vs_base.get("VCTOOLSVERSION", ""), "wheel": wheels[0].name if len(wheels) == 1 else "",
             "configuration_checked": bool(checked), "configuration_problems": checked.get("problems") or []}
    (logs / "build.json").write_text(json.dumps(facts, indent=1), "utf-8")
    return facts


# ------------------------------------------------------------------------------------------------- the wheel
def _digest(data: bytes) -> str:
    return "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")


def dropped(name: str, patterns: list[str]) -> bool:
    """Whether the wheel's member *name* is one the recipe leaves out (fnmatch, case-blind: '*' crosses folders)."""
    low = name.lower()
    return any(fnmatch.fnmatchcase(low, p.lower()) for p in patterns)


def rewrite_wheel(source: Path, dest: Path, drop: Callable[[str], bool], add: dict[str, bytes]) -> dict:
    """*source* written anew as *dest*: its members but those *drop* names and its RECORD, *add*'s members (name ->
    bytes; one of the same name replaced), and a RECORD of what it holds (each member's SHA-256 and size). Its facts:
    what was dropped and added, with bytes."""
    out = {"dropped": 0, "dropped_bytes": 0, "added": sorted(add), "added_bytes": sum(len(b) for b in add.values())}
    with zipfile.ZipFile(source) as z:
        names = z.namelist()
        records = [n for n in names if n.endswith(".dist-info/RECORD")]
        if len(records) != 1:
            raise LeanError(f"{source.name}: not one RECORD in it")
        record_name = records[0]
        rows = []
        tmp = dest.with_name(dest.name + ".part")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as w:
            for info in z.infolist():
                name = info.filename
                if name == record_name or name.endswith("/") or name in add:
                    continue
                if drop(name):
                    out["dropped"] += 1
                    out["dropped_bytes"] += info.file_size
                    continue
                data = z.read(name)
                copy = zipfile.ZipInfo(name, date_time=info.date_time)
                copy.external_attr = info.external_attr
                copy.compress_type = zipfile.ZIP_DEFLATED
                w.writestr(copy, data)
                rows.append((name, _digest(data), str(len(data))))
            for name, data in sorted(add.items()):
                w.writestr(zipfile.ZipInfo(name, date_time=time.gmtime()[:6]), data, zipfile.ZIP_DEFLATED)
                rows.append((name, _digest(data), str(len(data))))
            text = io.StringIO()
            writer = csv.writer(text, lineterminator="\n")
            for row in rows:
                writer.writerow(row)
            writer.writerow((record_name, "", ""))
            w.writestr(zipfile.ZipInfo(record_name, date_time=time.gmtime()[:6]), text.getvalue(),
                       zipfile.ZIP_DEFLATED)
    os.replace(tmp, dest)
    return out


def dist_info_name(wheel: Path) -> str:
    with zipfile.ZipFile(wheel) as z:
        found = sorted({n.split("/")[0] for n in z.namelist() if n.split("/")[0].endswith(".dist-info")})
    if len(found) != 1:
        raise LeanError(f"{wheel.name}: not one .dist-info in it")
    return found[0]


def complete(recipe: dict, work: Path, logs: Path) -> dict:
    """The built wheel completed into work\\dist\\final (the folder the workflow keeps): OpenBLAS's DLLs and LLVM's
    libomp.dll and libiomp5md.dll into torch\\lib; torch's NOTICE, OpenBLAS's LICENSE and llvm-openmp's licence files
    into its dist-info\\licenses; its facts (`FACTS_FILE`) into its dist-info; what the recipe leaves out (headers,
    CMake files, programs, import libraries, debug files) dropped."""
    built = sorted((work / "dist" / "built").glob("torch-*.whl"))
    if len(built) != 1:
        raise LeanError("no built wheel in work\\dist\\built")
    info = dist_info_name(built[0])
    omp = openmp_package()
    add: dict[str, bytes] = {}
    added = []
    for path in sorted((work / "ob" / "bin").glob("*.dll")):
        add[f"torch/lib/{path.name}"] = path.read_bytes()
        added.append({"file": f"torch/lib/{path.name}", "what": f"OpenBLAS {recipe['openblas']['version']}, built with "
                      "this torch (no LAPACK, no Fortran)", "licence": f"BSD-3-Clause ({info}/licenses/OpenBLAS/LICENSE)"})
    for rel in recipe["wheel"]["add_from_openmp"]:
        path = work / "omp" / rel
        add[f"torch/lib/{path.name}"] = path.read_bytes()
        what = ("LLVM's OpenMP runtime" if path.name.lower() == "libomp.dll" else
                FORWARDER_SAYS if path.name.lower() == "libiomp5md.dll" else
                "LLVM's file that forwards every OpenMP function to libomp.dll")
        added.append({"file": f"torch/lib/{path.name}", "what": f"{what} (conda-forge's llvm-openmp {omp['version']})",
                      "licence": f"{omp['licence']} ({info}/licenses/llvm-openmp/)"})
    add[f"{info}/licenses/NOTICE"] = (work / "src" / recipe["wheel"]["notice"]).read_bytes()
    add[f"{info}/licenses/OpenBLAS/LICENSE"] = (work / "obs" / "LICENSE").read_bytes()
    for rel, text in native.licence_files(work / "omp"):
        add[f"{info}/licenses/llvm-openmp/{PurePosixPath(rel).name}"] = text.encode("utf-8")
    built_facts = {}
    if (logs / "build-configure.json").is_file():
        built_facts = json.loads((logs / "build-configure.json").read_text("utf-8"))
    openblas = json.loads((work / "ob" / "lean-openblas.json").read_text("utf-8"))
    facts = {"recipe": recipe_key(), "revision": recipe["revision"], "torch": recipe["torch"]["version"],
             "wheel_version": recipe["torch"]["wheel_version"], "source": recipe["torch"]["url"],
             "openblas": {"version": recipe["openblas"]["version"], "dlls": openblas.get("dlls"),
                          "tools": openblas.get("tools")},
             "openmp": {k: omp[k] for k in ("name", "version", "build", "licence")},
             "msvc_toolset": (recipe.get("msvc_toolset") or {}).get("version") or "the image's newest",
             "tools": tool_versions(vs_env(str((recipe.get("msvc_toolset") or {}).get("version") or ""))),
             "switches": {k: v[0] for k, v in recipe["switches"].items()},
             "summary": built_facts.get("summary") or {}, "forwarded": built_facts.get("forwarded") or {},
             "added": added, "dropped_patterns": recipe["wheel"]["drop"]}
    if os.environ.get("GITHUB_RUN_ID", "").isdigit():  # (the run that built it: the lock names it, `deliver`)
        facts["run"] = int(os.environ["GITHUB_RUN_ID"])
    add[f"{info}/{FACTS_FILE}"] = json.dumps(facts, indent=1).encode("utf-8")
    final = work / "dist" / "final"
    if final.exists():
        shutil.rmtree(final)
    final.mkdir(parents=True)
    done = rewrite_wheel(built[0], final / built[0].name, lambda n: dropped(n, recipe["wheel"]["drop"]), add)
    done.update({"wheel": built[0].name, "bytes_before": built[0].stat().st_size,
                 "bytes": (final / built[0].name).stat().st_size})
    (logs / "complete.json").write_text(json.dumps(done, indent=1), "utf-8")
    return done


# the FFT cases (SMOKE's and FFT_BITS'): bits, LaMa's rfftn/irfftn, the cases and LaMa's 36 pairs timed
FFT_CASES = r'''

def bits(t):
    """The tensor's bits, to be compared exactly (-0.0 apart from 0.0, NaN equal to itself)."""
    t = (torch.view_as_real(t) if t.is_complex() else t).contiguous()
    return t.view(torch.int64 if t.element_size() == 8 else torch.int32)


def rfft2(x):
    return torch.fft.rfftn(x, dim=(-2, -1), norm="ortho")


def irfft2(z, s):
    return torch.fft.irfftn(z, s=s, dim=(-2, -1), norm="ortho")


def fft_cases(g):
    """The FFT cases compared bit for bit, their inputs from *g*: (the cases, LaMa's window input, its tiled one)."""
    lama, tiled = torch.rand(1, 192, 32, 33, generator=g), torch.rand(1, 192, 64, 66, generator=g)
    spec, tiled_spec = rfft2(lama), rfft2(tiled)
    wide = torch.rand(1, 192, 64, 66, generator=g)
    cases = {
        "LaMa's rfftn (1, 192, 32, 33)": lambda: rfft2(lama),
        "LaMa's irfftn (1, 192, 32, 17)": lambda: irfft2(spec, (32, 33)),
        "tiled LaMa's rfftn (1, 192, 64, 66)": lambda: rfft2(tiled),
        "tiled LaMa's irfftn (1, 192, 64, 34)": lambda: irfft2(tiled_spec, (64, 66)),
        "1-D rfft (999)": (lambda x: lambda: torch.fft.rfft(x))(torch.rand(999, generator=g)),
        "rfft of 64 lines (64, 1001)": (lambda x: lambda: torch.fft.rfft(x))(torch.rand(64, 1001, generator=g)),
        "rfft over a middle dimension (8, 100, 50)":
            (lambda x: lambda: torch.fft.rfft(x, dim=1))(torch.rand(8, 100, 50, generator=g)),
        "3-D fftn (2, 17, 31, 45) complex": (lambda x: lambda: torch.fft.fftn(x, dim=(1, 2, 3)))(
            torch.complex(torch.rand(2, 17, 31, 45, generator=g), torch.rand(2, 17, 31, 45, generator=g))),
        "rfftn of odd lengths (3, 37, 29, 31)": (lambda x: lambda: rfft2(x))(torch.rand(3, 37, 29, 31, generator=g)),
        "batch of one (1, 1, 64, 64)": (lambda x: lambda: rfft2(x))(torch.rand(1, 1, 64, 64, generator=g)),
        "permuted (1, 192, 32, 33)": (lambda x: lambda: rfft2(x))(
            torch.rand(1, 33, 32, 192, generator=g).permute(0, 3, 2, 1)),
        "every other channel and column (1, 96, 64, 33)": lambda: rfft2(wide[:, ::2, :, ::2]),
        "irfftn of a permuted spectrum": (lambda z: lambda: irfft2(z, (32, 33)))(
            spec.transpose(-2, -1).contiguous().transpose(-2, -1)),
        "fft2 of real numbers (1, 64, 30, 31)":
            (lambda x: lambda: torch.fft.fft2(x))(torch.rand(1, 64, 30, 31, generator=g)),
        "double rfftn (1, 64, 30, 31)":
            (lambda x: lambda: rfft2(x))(torch.rand(1, 64, 30, 31, generator=g, dtype=torch.float64)),
        "double ifft (4, 50, 21) complex": (lambda x: lambda: torch.fft.ifft(x))(
            torch.rand(4, 50, 21, generator=g, dtype=torch.float64).to(torch.complex128)),
        "one channel expanded (1, 192, 32, 33)":
            (lambda x: lambda: rfft2(x))(torch.rand(1, 1, 32, 33, generator=g).expand(1, 192, 32, 33)),
    }
    return cases, lama, tiled


def pairs(x, threads):
    """The best of five times of LaMa's 36 rfftn/irfftn pairs (18 blocks of two Fourier units) on *x*."""
    torch.set_num_threads(threads)
    irfft2(rfft2(x), tuple(x.shape[-2:]))
    best = None
    for _ in range(5):
        t = time.perf_counter()
        for _ in range(36):
            irfft2(rfft2(x), tuple(x.shape[-2:]))
        best = min(best or 1e9, time.perf_counter() - t)
    return round(best, 4)

'''
SMOKE = r'''
import ctypes, faulthandler, json, os, platform, sys, time
faulthandler.enable()  # (a crash says the line it came from)


def commit_mib():
    """This process's commit charge (its private bytes) in MiB: what OpenBLAS's buffers take, touched or not."""
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("peak_ws", "ws", "peak_paged", "paged", "peak_np", "np", "commit", "peak")]

    c = Counters()
    c.cb = ctypes.sizeof(Counters)
    kernel, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return round(c.commit / 2 ** 20, 1)


before = commit_mib()
t = time.perf_counter()
import torch
out = {"import_s": round(time.perf_counter() - t, 3), "commit_mib": {"before_import": before,
                                                                     "after_import": commit_mib()},
       "version": torch.__version__, "file": torch.__file__, "processor": platform.processor(),
       "avx512": bool(ctypes.WinDLL("kernel32").IsProcessorFeaturePresent(41)),  # (PF_AVX512F_INSTRUCTIONS_AVAILABLE)
       "mkl": torch.backends.mkl.is_available(), "openmp": torch.backends.openmp.is_available(),
       "mkldnn": torch.backends.mkldnn.is_available(), "lapack": bool(torch._C.has_lapack),
       "cuda": torch.version.cuda, "threads": torch.get_num_threads(),
       "config": torch.__config__.show().splitlines(), "parallel": torch.__config__.parallel_info().splitlines()}
blas = os.path.join(os.path.dirname(torch.__file__), "lib", "openblas.dll")
if os.path.isfile(blas):  # (OpenBLAS's own word on how it was built and how many threads it keeps buffers for)
    lib = ctypes.CDLL(blas)
    lib.openblas_get_config.restype = ctypes.c_char_p
    lib.openblas_get_corename.restype = ctypes.c_char_p
    out["openblas"] = {"config": lib.openblas_get_config().decode("ascii", "replace").strip(),
                       "core": lib.openblas_get_corename().decode("ascii", "replace"),
                       "threads": int(lib.openblas_get_num_threads())}
g = torch.Generator().manual_seed(0)
a, b = torch.rand(1024, 1024, generator=g), torch.rand(1024, 1024, generator=g)
c = a @ b
out["commit_mib"]["after_matmul"] = commit_mib()
t = time.perf_counter()
for _ in range(5):
    c = a @ b
out["matmul_1024_s"] = round((time.perf_counter() - t) / 5, 4)
ref = (a.double() @ b.double()).float()
out["matmul_max_error"] = float((c - ref).abs().max())
x = torch.rand(1, 64, 256, 256, generator=g).contiguous(memory_format=torch.channels_last)
w = torch.rand(64, 64, 3, 3, generator=g)
torch.nn.functional.conv2d(x, w, padding=1)
t = time.perf_counter()
torch.nn.functional.conv2d(x, w, padding=1)
out["conv_s"] = round(time.perf_counter() - t, 4)
f = torch.rand(1, 8, 256, 256, generator=g)
back = torch.fft.irfftn(torch.fft.rfftn(f, dim=(-2, -1), norm="ortho"), s=f.shape[-2:], dim=(-2, -1), norm="ortho")
out["fft_round_trip_max_error"] = float((back - f).abs().max())
''' + FFT_CASES + r'''

# the recipe's split of pocketfft's transforms over a dimension they leave alone, on torch's threads: each case with
# one thread (the call over the whole tensor) and with all, bit for bit - rfftn (r2c), irfftn (c2r), fftn (c2c)
everyone = torch.get_num_threads()
cases, lama, tiled = fft_cases(g)
torch.set_num_threads(1)
alone = {name: case() for name, case in cases.items()}
torch.set_num_threads(everyone)
out["fft_split"] = {"threads": everyone, "identical": {
    name: bool(torch.equal(bits(alone[name]), bits(case()))) for name, case in cases.items()}}
out["fft_split"]["round_trip_max_error"] = float((irfft2(rfft2(lama), (32, 33)) - lama).abs().max())
counts = sorted({1, 2, everyone, os.cpu_count() or 1})
out["fft_split"]["pairs_s"] = {name: {str(n): pairs(x, n) for n in counts}
                               for name, x in (("(1, 192, 32, 33)", lama), ("(1, 192, 64, 66)", tiled))}
torch.set_num_threads(everyone)
out["capability"] = torch.backends.cpu.get_cpu_capability()


def linear_rows(g):
    """A product of one row (torch.nn.functional.linear: addmm) on each of the CPT reader's decoding shapes, [1, k] x
    [k, n] with a bias: microseconds a call, the best of five rounds of 100 with torch's own threads, and the largest
    difference from float64's product relative to its largest value."""
    out, apart = {}, 0.0
    for k, n in ((768, 768), (768, 6822), (3072, 768), (768, 3072)):
        x, w, b = torch.rand(1, k, generator=g), torch.rand(n, k, generator=g), torch.rand(n, generator=g)
        ref = torch.nn.functional.linear(x.double(), w.double(), b.double())
        got = torch.nn.functional.linear(x, w, b)
        apart = max(apart, float((got.double() - ref).abs().max() / ref.abs().max()))
        for _ in range(20):
            torch.nn.functional.linear(x, w, b)
        best = None
        for _ in range(5):
            t = time.perf_counter()
            for _ in range(100):
                torch.nn.functional.linear(x, w, b)
            best = min(best or 1e9, time.perf_counter() - t)
        out[f"[1,{k}]x[{k},{n}]"] = round(best / 100 * 1e6, 1)
    return out, apart


out["linear_one_row_us"], out["linear_one_row_relative_error"] = linear_rows(g)
q = torch.rand(1, 8, 256, 64, generator=g)
out["sdpa_shape"] = list(torch.nn.functional.scaled_dot_product_attention(q, q, q).shape)
torch.set_num_threads(2)
out["threads_after_set_2"] = torch.get_num_threads()
print(json.dumps(out))
'''
# The recipe's kernel built for ATen's DEFAULT capability (SSE2, 4 floats a step) against the processor's (AVX2, 8):
# run once as torch chooses and once with ATEN_CPU_CAPABILITY=default (`fft_capability`), each case's digest
FFT_BITS = r'''
import hashlib, json, os, time
import torch
''' + FFT_CASES + r'''
cases, lama, tiled = fft_cases(torch.Generator().manual_seed(1))
everyone = torch.get_num_threads()
torch.set_num_threads(1)
out = {"capability": torch.backends.cpu.get_cpu_capability(), "asked": os.environ.get("ATEN_CPU_CAPABILITY", ""),
       "digests": {name: hashlib.sha256(bits(case()).numpy().tobytes()).hexdigest() for name, case in cases.items()},
       "threads": everyone}
out["pairs_s"] = {name: {str(n): pairs(x, n) for n in sorted({1, everyone})}
                  for name, x in (("(1, 192, 32, 33)", lama), ("(1, 192, 64, 66)", tiled))}
print(json.dumps(out))
'''


def vclibs_framework() -> dict:
    """The Store's VC runtime framework (Microsoft.VCLibs.140.00.UWPDesktop) where this Windows has it installed: each
    copy's version and the DLLs it holds with their versions; {} when it is not installed."""
    if sys.platform != "win32":
        return {}
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                        "Get-AppxPackage -Name Microsoft.VCLibs.140.00.UWPDesktop -AllUsers | Where-Object "
                        "{ $_.Architecture -eq 'X64' } | Select-Object Version, InstallLocation | ConvertTo-Json"],
                       capture_output=True, text=True, timeout=120)
    try:
        found = json.loads(r.stdout) if r.stdout.strip() else []
    except ValueError:
        return {"error": r.stdout[-300:] + r.stderr[-300:]}
    out = {}
    for entry in found if isinstance(found, list) else [found]:
        folder = Path(entry.get("InstallLocation") or "")
        try:
            dlls = {p.name.lower(): native.file_says(p).get("version", "?") for p in sorted(folder.glob("*.dll"))}
        except OSError as e:  # (WindowsApps' folders may refuse even an administrator a listing)
            dlls = {"unread": f"{type(e).__name__}: {e}"[:200]}
        out[str(entry.get("Version"))] = dlls
    return out


def check_wheel(recipe: dict, work: Path, logs: Path) -> tuple[list[str], dict]:
    """The completed wheel read and run: (the problems, the facts). Every DLL and .pyd of it read from its headers -
    every import in the wheel, an API set, Windows' own or the Visual C++ runtime's (said apart, with whether the
    Store's framework on this runner holds each); none of Microsoft's or Intel's OpenMP, oneMKL or TBB imported; no
    oneMKL by its own strings (`msix_native.mkl_marks`); libomp.dll LLVM's and torch's library importing it and
    OpenBLAS; each file's linker version - then torch installed into a scratch environment and run once (`SMOKE`: no
    MKL, OpenMP and oneDNN there, LAPACK as the recipe has it, products, a convolution, FFTs, attention; the recipe's
    split of the FFTs the same bit for bit with one thread and with all, `fft_split_problems`; LaMa's FFTs timed with
    1, 2, torch's own and every thread; products of one row timed, each within 1e-4 of float64's) and twice more for
    the recipe's FFT kernel: its DEFAULT build (SSE2) bit for bit its build for this processor (`fft_capability`)."""
    wheels = sorted((work / "dist" / "final").glob("torch-*.whl"))
    if len(wheels) != 1:
        return ["no completed wheel in work\\dist\\final"], {}
    wheel = wheels[0]
    scratch = work / "check"
    if scratch.exists():
        shutil.rmtree(scratch)
    unpacked = scratch / "w"
    with zipfile.ZipFile(wheel) as z:
        z.extractall(unpacked)
    problems, facts = wheel_problems(unpacked)
    lapack_wanted = truth(recipe["expect"]["summary"].get("USE_LAPACK", "0"))
    facts["wheel"] = {"file": wheel.name, "bytes": wheel.stat().st_size,
                      "unpacked_bytes": sum(p.stat().st_size for p in unpacked.rglob("*") if p.is_file()),
                      "sha256": native.sha256_of(wheel)}
    facts["largest"] = {p.relative_to(unpacked).as_posix(): p.stat().st_size for p in sorted(
        (p for p in unpacked.rglob("*") if p.is_file()), key=lambda p: -p.stat().st_size)[:15]}
    facts["vclibs_framework"] = vclibs_framework()
    held = {}
    for version, dlls in (facts["vclibs_framework"] or {}).items():
        if isinstance(dlls, dict):
            held[version] = {dll: dlls.get(dll, "NOT in it") for dll in facts["vc_runtime"]}
    facts["vc_runtime_in_framework"] = held
    venv = scratch / "venv"
    r = subprocess.run([sys.executable, "-m", "venv", str(venv)], capture_output=True, text=True)
    py = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if r.returncode == 0:
        r = subprocess.run([str(py), "-m", "pip", "install", "--disable-pip-version-check", "--no-input", str(wheel),
                            "numpy"], capture_output=True, text=True)
    if r.returncode != 0:
        problems.append(f"the wheel could not be installed into a scratch environment: {r.stderr.strip()[-300:]}")
    else:
        r = subprocess.run([str(py), "-I", "-c", SMOKE], capture_output=True, text=True, cwd=scratch,
                           env={**os.environ, "CUDA_VISIBLE_DEVICES": "-1"})
        if r.returncode != 0:
            facts["run_failed"] = {"exit_code": r.returncode, "processor": platform.processor(), "stderr": r.stderr[-4000:]}
            said = [line.strip() for line in r.stderr.splitlines() if line.strip()]
            problems.append(f"torch does not run: exit code {r.returncode:#x}, {' / '.join(said[:4]) or 'nothing said'}")
        else:
            ran = json.loads(r.stdout.strip().splitlines()[-1])
            facts["run"] = ran
            config = " ".join(ran["config"]).lower()
            if ran["mkl"] or "math kernel library" in config or "blas_info=mkl" in config:
                problems.append("torch says it has MKL")
            if not ran["openmp"] or not ran["mkldnn"]:
                problems.append(f"torch has no OpenMP or no oneDNN (openmp {ran['openmp']}, mkldnn {ran['mkldnn']})")
            if ran["lapack"] is not lapack_wanted:
                problems.append(f"torch's LAPACK is {ran['lapack']}, the recipe's {lapack_wanted}")
            if ran["cuda"] is not None:
                problems.append("torch is a CUDA build")
            if ran["matmul_max_error"] > 1e-2 or ran["fft_round_trip_max_error"] > 1e-4:
                problems.append(f"wrong numbers: matmul {ran['matmul_max_error']}, FFT {ran['fft_round_trip_max_error']}")
            if ran["threads_after_set_2"] != 2:
                problems.append("torch.set_num_threads(2) did not hold")
            problems += fft_split_problems(ran.get("fft_split"))
            ran["fft_capability"] = fft_capability(py, scratch)
            problems += fft_capability_problems(ran["fft_capability"])
            apart = ran.get("linear_one_row_relative_error")
            if not isinstance(apart, (int, float)) or not apart <= 1e-4:
                problems.append(f"wrong numbers: a product of one row is off by {apart} of its largest value")
            size = (recipe["openblas"]["cmake"].get("BUFFERSIZE") or [""])[0]
            ran["openblas_buffer_mib"] = (32 << int(size)) >> 20 if str(size).isdigit() else 128
    facts["problems"] = problems
    (logs / "check.json").write_text(json.dumps(facts, indent=1), "utf-8")
    return problems, facts


def fft_capability(py: Path, cwd: Path) -> dict:
    """`FFT_BITS` run by *py* twice: as torch chooses its kernels for this processor (ATEN_CPU_CAPABILITY not set) and
    with ATen's DEFAULT ones (ATEN_CPU_CAPABILITY=default: the recipe's kernel built for SSE2), each with its digest of
    every case's bits and LaMa's FFT pairs; a run that failed: its error."""
    out: dict = {}
    base = {k: v for k, v in os.environ.items() if k.upper() != "ATEN_CPU_CAPABILITY"}
    for name, extra in (("processor", {}), ("default", {"ATEN_CPU_CAPABILITY": "default"})):
        try:
            r = subprocess.run([str(py), "-I", "-c", FFT_BITS], capture_output=True, text=True, cwd=cwd,
                               env={**base, "CUDA_VISIBLE_DEVICES": "-1", **extra}, timeout=1800)
        except subprocess.TimeoutExpired:
            out[name] = {"error": "no result in 30 min"}
            continue
        said = [line.strip() for line in r.stderr.splitlines() if line.strip()]
        if r.returncode != 0 or not r.stdout.strip():
            out[name] = {"error": f"exit code {r.returncode:#x}: {' / '.join(said[-3:])}"[:400]}
        else:
            out[name] = json.loads(r.stdout.strip().splitlines()[-1])
    return out


def fft_capability_problems(found: dict | None) -> list[str]:
    """What is wrong by `fft_capability`: a run that failed, ATEN_CPU_CAPABILITY=default not giving the DEFAULT
    kernels or this processor taking them anyway (nothing compared), a case whose bits are not the same in both."""
    found = found or {}
    mine, default = found.get("processor") or {}, found.get("default") or {}
    errors = [f"{k}: {v['error']}" for k, v in (("processor", mine), ("default", default)) if v.get("error")]
    if errors or not mine.get("digests") or not default.get("digests"):
        return ["the FFT kernel's builds were not compared" + (f" ({'; '.join(errors)})" if errors else "")]
    if default.get("capability") != "DEFAULT":
        return [f"ATEN_CPU_CAPABILITY=default gave torch's {default.get('capability')} kernels, not DEFAULT: the FFT "
                "kernel's builds were not compared"]
    if mine.get("capability") == "DEFAULT":
        return ["this processor takes torch's DEFAULT kernels: the FFT kernel's vector builds were not compared"]
    differ = sorted(n for n in {*mine["digests"], *default["digests"]}
                    if mine["digests"].get(n) != default["digests"].get(n))
    if differ:
        return [f"the FFT kernel's DEFAULT build (SSE2) and the processor's ({mine.get('capability')}) are not "
                "bit-identical: " + ", ".join(differ)]
    return []


def fft_split_problems(split: dict | None) -> list[str]:
    """What is wrong with the recipe's split of pocketfft's transforms by what `SMOKE` found (its "fft_split"): a case
    whose bits with all of torch's threads are not those with one, a run with one thread (nothing split, nothing
    proven), a round trip on LaMa's shape off by more than 1e-4. The times are findings, never a problem."""
    if not isinstance(split, dict) or not split.get("identical"):
        return ["the FFT's split was not compared between one thread and all"]
    problems = []
    differ = [name for name, same in split["identical"].items() if same is not True]
    if differ:
        problems.append(f"the FFT's split over {split.get('threads')} threads is not bit-identical to one thread: "
                        + ", ".join(differ))
    if not isinstance(split.get("threads"), int) or split["threads"] < 2:
        problems.append(f"the FFT's split was not tried: torch has {split.get('threads')} thread here")
    error = split.get("round_trip_max_error")
    if not isinstance(error, (int, float)) or not error <= 1e-4:
        problems.append(f"wrong numbers: the FFT's round trip on LaMa's shape is off by {error}")
    return problems


def wheel_problems(unpacked: Path, system: Callable[[str], bool] | None = None,
                   says: Callable[[Path], dict] | None = None) -> tuple[list[str], dict]:
    """The unpacked wheel's program files read from their headers: (the problems, the facts) - see `check_wheel`.
    *system*: whether Windows has a DLL (`msix_native.system_has`); *says*: what a file says of itself
    (`msix_native.file_says`)."""
    system = system or native.system_has
    problems: list[str] = []
    found = native.read_native(unpacked.parent, part=unpacked.name, says=says or native.file_says)
    names = {PurePosixPath(rel).name.lower(): rel for rel in found.info}
    vc: dict[str, list[str]] = {}
    linkers: dict[str, str] = {}
    for rel, info in sorted(found.info.items()):
        short = rel.split("/", 1)[1]
        linkers[short] = info.linker
        for dll in sorted({*info.imports, *info.delay_imports}):
            if FORBIDDEN_IMPORT.fullmatch(dll):
                problems.append(f"{short} imports {dll}")
            if native.VC_RUNTIME.fullmatch(dll):
                vc.setdefault(dll, []).append(short)
                continue
            if dll in info.delay_imports and dll not in info.imports:
                continue
            if native.resolve(found, rel, dll) or dll in names or native.SYSTEM_DLL.fullmatch(dll) \
                    or KNOWN_ELSEWHERE.fullmatch(dll) or system(dll):
                continue
            problems.append(f"{short} imports {dll}, which is neither in the wheel nor Windows'")
    problems += [p.replace(f"{unpacked.name}/", "", 1) for p in native.openmp_problems(found)]
    marks = {}
    for rel in found.info:
        said = native.mkl_marks(unpacked.parent / rel)
        if said:
            marks[rel.split("/", 1)[1]] = said
            problems.append(f"{rel.split('/', 1)[1]} holds oneMKL's own strings: {', '.join(said)}")
    cpu = names.get("torch_cpu.dll")
    if cpu is None:
        problems.append("no torch_cpu.dll in the wheel")
    else:
        imports = found.info[cpu].imports
        if "libomp.dll" not in imports:
            problems.append(f"torch_cpu.dll does not import LLVM's libomp.dll ({', '.join(sorted(imports))})")
        if not any(d.startswith("openblas") for d in imports):
            problems.append("torch_cpu.dll does not import OpenBLAS")
    omp = names.get("libomp.dll")
    if omp is None or (found.says.get(omp) and native.maker(found.says[omp]) != "LLVM"):
        problems.append("libomp.dll is not in the wheel or is not LLVM's by what it says of itself")
    versions: dict[str, int] = {}
    for version in linkers.values():
        versions[version] = versions.get(version, 0) + 1
    facts = {"files": len(found.info), "vc_runtime": dict(sorted(vc.items())), "linker": linkers,
             "linker_versions": dict(sorted(versions.items())), "mkl_marks": marks,
             "openmp_files": {rel.split("/", 1)[1]: native.openmp_maker(found, rel) or "not said"
                              for rel in found.info if PurePosixPath(rel).name.lower() in
                              ("libomp.dll", "libiomp5md.dll")}}
    return problems, facts


# ------------------------------------------------------------------------------------------------- the summary
def _facts(logs: Path, name: str) -> dict:
    path = logs / name
    try:
        return json.loads(path.read_text("utf-8")) if path.is_file() else {}
    except ValueError:
        return {"unread": name}


def summary(logs: Path, title: str = "Lean torch") -> str:
    """The job's summary from the facts in *logs* (configure.json, probe.json, openblas.json, build.json,
    complete.json, check.json, whichever are there), as Markdown."""
    out = [f"### {title}", ""]
    conf = _facts(logs, "configure.json")
    if conf:
        out.append(f"- configure: {len(conf.get('problems') or [])} problems in {conf.get('minutes')} min, "
                   f"{conf.get('jobs')} compile jobs; {conf.get('tools', {}).get('cl', '')}")
        out += [f"  - problem: {p}" for p in conf.get("problems") or []]
        values = conf.get("summary") or {}
        if values:
            out.append("- CMake's summary: " + ", ".join(f"{k} {v}" for k, v in values.items()
                                                         if k.startswith(("USE_", "BUILD_", "BLAS"))))
        cache = conf.get("cache") or {}
        if cache:
            out.append("- CMakeCache.txt: " + ", ".join(f"{k} `{v}`" for k, v in cache.items() if v))
        out.append(f"- licence files: {len(conf.get('licences') or [])} (and {', '.join(conf.get('licences_added') or [])})")
    probed = _facts(logs, "probe.json")
    if probed:
        out += probe_lines(probed)
    blas = _facts(logs, "openblas.json")
    if blas:
        out.append(f"- OpenBLAS {blas.get('version')}: {', '.join(blas.get('dlls') or [])}, "
                   f"{'built in ' + str(blas.get('minutes')) + ' min' if blas.get('built_here') else 'from the cache'}; "
                   f"linker {json.dumps(blas.get('linker'))}; imports {json.dumps(blas.get('imports'))}")
    built = _facts(logs, "build.json")
    if built:
        out.append(f"- build: {built.get('state')} after {built.get('minutes')} min ({built.get('jobs')} jobs, "
                   f"toolset {built.get('toolset')}){'; wheel ' + built['wheel'] if built.get('wheel') else ''}")
        out += [f"  - configuration problem: {p}" for p in built.get("configuration_problems") or []]
        if built.get("state") == "cut":
            out.append("  - cut before the job's end: the compiler cache is saved; the next job (or the next run on "
                       "this branch) goes on from it")
    stats = logs / "sccache-stats.txt"
    if stats.is_file():
        lines = [line.strip() for line in stats.read_text("utf-8", errors="replace").splitlines()
                 if re.match(r"\s*(Compile requests|Cache hits|Cache misses|Cache size|Non-cacheable)", line)]
        if lines:
            out.append("- sccache: " + "; ".join(re.sub(r"\s{2,}", " ", line) for line in lines[:8]))
    done = _facts(logs, "complete.json")
    if done:
        out.append(f"- wheel completed: {done.get('wheel')}, {(done.get('bytes') or 0) / 1e6:,.1f} MB "
                   f"({(done.get('bytes_before') or 0) / 1e6:,.1f} MB as built; {done.get('dropped')} files, "
                   f"{(done.get('dropped_bytes') or 0) / 1e6:,.1f} MB unpacked left out; added "
                   f"{', '.join(done.get('added') or [])})")
    check = _facts(logs, "check.json")
    if check:
        wheel = check.get("wheel") or {}
        out.append(f"- check: {len(check.get('problems') or [])} problems; wheel {(wheel.get('bytes') or 0) / 1e6:,.1f} "
                   f"MB, unpacked {(wheel.get('unpacked_bytes') or 0) / 1e6:,.1f} MB")
        out += [f"  - problem: {p}" for p in check.get("problems") or []]
        out.append(f"- linker versions: {json.dumps(check.get('linker_versions'))}")
        for dll, users in (check.get("vc_runtime") or {}).items():
            held = {v: d.get(dll) for v, d in (check.get("vc_runtime_in_framework") or {}).items()}
            out.append(f"  - imports {dll}: {len(users)} files ({', '.join(users[:4])}); the Store's framework "
                       f"here: {json.dumps(held) if held else 'not installed on this runner'}")
        run = check.get("run") or {}
        if run:
            out.append(f"- torch ran: import {run.get('import_s')} s, matmul 1024 {run.get('matmul_1024_s')} s, "
                       f"conv {run.get('conv_s')} s; MKL {run.get('mkl')}, OpenMP {run.get('openmp')}, oneDNN "
                       f"{run.get('mkldnn')}, LAPACK {run.get('lapack')}, threads {run.get('threads')}")
        split = run.get("fft_split") or {}
        if split:
            same = split.get("identical") or {}
            differ = [name for name, ok in same.items() if ok is not True]
            n = split.get("threads")
            out.append(f"- FFT split over {n} threads: {len(same) - len(differ)} of {len(same)} cases bit-identical "
                       f"to 1 thread{' (not: ' + ', '.join(differ) + ')' if differ else ''}; LaMa's 36 rfftn/irfftn "
                       f"pairs, {run.get('capability')} kernel, {_pairs_said(split.get('pairs_s'))}; round trip off by "
                       f"{split.get('round_trip_max_error')}")
        kernels = run.get("fft_capability") or {}
        if kernels:
            mine, default = kernels.get("processor") or {}, kernels.get("default") or {}
            a, b = mine.get("digests") or {}, default.get("digests") or {}
            same = [k for k in a if a.get(k) == b.get(k)]
            out.append(f"- FFT kernel's builds, one thread: {mine.get('capability', mine.get('error'))} (as torch "
                       f"chooses) and {default.get('capability', default.get('error'))} "
                       f"(ATEN_CPU_CAPABILITY=default, SSE2) {len(same)} of {len(a)} cases bit-identical; LaMa's 36 "
                       "pairs with DEFAULT "
                       f"{_pairs_said(default.get('pairs_s'))}")
        rows = run.get("linear_one_row_us") or {}
        if rows:
            out.append(f"- products of one row (OpenBLAS's GEMM_GEMV_FORWARD), microseconds a call with "
                       f"{run.get('threads')} threads: " + ", ".join(f"{k} {v}" for k, v in rows.items())
                       + f"; off by at most {run.get('linear_one_row_relative_error')} of the largest value")
        commit, blas = run.get("commit_mib") or {}, run.get("openblas") or {}
        if commit:
            out.append(f"- commit charge: {commit.get('before_import')} MiB before `import torch`, "
                       f"{commit.get('after_import')} after it, {commit.get('after_matmul')} after a matrix product; "
                       f"OpenBLAS keeps buffers for {blas.get('threads')} threads, "
                       f"{run.get('openblas_buffer_mib')} MiB each ({blas.get('config', '')}); kernels {blas.get('core')} on "
                       f"{run.get('processor')}, AVX-512 {'there' if run.get('avx512') else 'not there'}")
        largest = check.get("largest") or {}
        if largest:
            out.append("- largest files: " + ", ".join(f"{k} {v / 1e6:,.1f} MB" for k, v in list(largest.items())[:8]))
    if len(out) == 2:
        out.append("- no facts: a wheel of this recipe was in this branch's cache already, or a step before these "
                   "failed (its log says why)")
    return "\n".join(out) + "\n"


def _pairs_said(pairs: dict | None) -> str:
    """LaMa's pairs per shape and thread count in words: "on (1, 192, 32, 33) 0.2 s with 1 thread, 0.1 s with 2"."""
    return "; ".join(f"on {shape} " + ", ".join(f"{s} s with {n}{' thread' if n == '1' else ''}"
                                                for n, s in (times or {}).items())
                     for shape, times in (pairs or {}).items()) or "not timed"


# ------------------------------------------------------------------------------------------------- the commands
# ------------------------------------------------------------------------------------------------- the wheel's lock
# The wheel the package is built with, lasting beyond the branch caches' week: one asset of a release of this
# repository (one release a recipe, `release_tag`), named by `LOCK` with its size and SHA-256, the recipe's key it was
# built under and the run that built it (`read_lock`). `deliver` puts the wheel of a ci/torch-... branch's cache into
# that release once it is there (made by a person: this tool never makes one) and says the lock's values; `fetch`
# downloads the wheel the lock names, checked against its size and SHA-256 while it comes. A draft release and its
# assets are seen only with push access: the jobs that run these have `contents: write`, and nothing else runs there.
LOCK = TOOLS / "lean-torch-lock.json"
LOCK_KEYS = ("repository", "release", "wheel", "bytes", "sha256", "recipe", "revision", "run", "url")
API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"
ASSET_URL = re.compile(r"https://api\.github\.com/repos/([\w.-]+/[\w.-]+)/releases/assets/(\d+)")
WHEEL_NAME = re.compile(r"torch-[\w.+]+-cp3\d+-cp3\d+-win_amd64\.whl")
LOCK_STATES = ("ready", "undelivered", "stale")  # `lock_state`


def release_tag(key: str) -> str:
    """The release the wheel of the recipe *key* (`recipe_key`) is an asset of."""
    return f"lean-torch-{key}"


def lock_problems(lock: object) -> list[str]:
    """What is wrong with the lock *lock* (`LOCK_KEYS`); [] when nothing is."""
    if not isinstance(lock, dict):
        return ["not a table"]
    problems = [f"no {k}" for k in LOCK_KEYS if k not in lock]
    if problems:
        return problems

    def number(key: str) -> bool:
        return isinstance(lock[key], int) and not isinstance(lock[key], bool) and lock[key] > 0

    if not (isinstance(lock["repository"], str) and re.fullmatch(r"[\w.-]+/[\w.-]+", lock["repository"])):
        problems.append("repository is not owner/name")
    if not (isinstance(lock["recipe"], str) and re.fullmatch(r"[0-9a-f]{20}", lock["recipe"])):
        problems.append("recipe is not a recipe's key (20 hex digits)")
    elif lock["release"] != release_tag(lock["recipe"]):
        problems.append(f"release is not {release_tag(lock['recipe'])}")
    if not (isinstance(lock["wheel"], str) and WHEEL_NAME.fullmatch(lock["wheel"])):
        problems.append("wheel is not a Windows x64 wheel of torch for CPython 3")
    if not (isinstance(lock["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", lock["sha256"])):
        problems.append("sha256 is not 64 hex digits")
    problems += [f"{k} is not a positive whole number" for k in ("bytes", "revision", "run") if not number(k)]
    url = lock["url"]
    if url is not None:
        m = ASSET_URL.fullmatch(url) if isinstance(url, str) else None
        if m is None or m.group(1) != lock.get("repository"):
            problems.append("url is not an asset's address of the repository's releases (API)")
    return problems


def read_lock(path: Path = LOCK) -> dict:
    """The lock at *path*; LeanError when it is not as `lock_problems` wants it."""
    try:
        lock = json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError) as e:
        raise LeanError(f"{Path(path).name}: not read ({e})") from e
    problems = lock_problems(lock)
    if problems:
        raise LeanError(f"{Path(path).name}: " + "; ".join(problems))
    return lock


def lock_state(lock: dict, key: str) -> str:
    """"ready" (the lock names a wheel of the recipe *key* and its address), "undelivered" (of this recipe, no address
    yet) or "stale" (another recipe's: this recipe's wheel is not delivered)."""
    if lock["recipe"] != key:
        return "stale"
    return "ready" if lock["url"] else "undelivered"


def wheel_facts(wheel: Path) -> dict:
    """What the lean wheel *wheel* says it was built from (its dist-info's `FACTS_FILE`); LeanError without it."""
    with zipfile.ZipFile(wheel) as z:
        names = [n for n in z.namelist() if n.endswith(f".dist-info/{FACTS_FILE}")]
        if len(names) != 1:
            raise LeanError(f"{Path(wheel).name}: no {FACTS_FILE} in its dist-info: not a wheel `complete` made")
        return json.loads(z.read(names[0]).decode("utf-8"))


def against_lock(wheel: Path, lock: dict) -> list[str]:
    """How the wheel file *wheel* differs from the one *lock* names (name, size, SHA-256, the recipe it says it was
    built under); [] when it is that wheel."""
    wheel = Path(wheel)
    problems = []
    if wheel.name != lock["wheel"]:
        problems.append(f"{wheel.name}, not {lock['wheel']}")
    size = wheel.stat().st_size
    if size != lock["bytes"]:
        problems.append(f"{size:,} bytes, not {lock['bytes']:,}")
    digest = native.sha256_of(wheel)
    if digest != lock["sha256"]:
        problems.append(f"SHA-256 {digest}, not {lock['sha256']}")
    if not problems:
        recipe = wheel_facts(wheel).get("recipe")
        if recipe != lock["recipe"]:
            problems.append(f"built under the recipe {recipe}, not {lock['recipe']}")
    return problems


def _request(url: str, token: str | None, accept: str, data: object = None, method: str = "GET",
             headers: dict[str, str] | None = None) -> "urllib.request.Request":
    """A request to GitHub's API; the token goes to GitHub alone (an unredirected header: never to the address an
    asset's download is sent on to)."""
    import urllib.request

    req = urllib.request.Request(url, data=data, method=method, headers={
        "Accept": accept, "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "taslation-lean-torch",
        **(headers or {})})
    if token:
        req.add_unredirected_header("Authorization", f"Bearer {token}")
    return req


def _api_json(url: str, token: str | None, opener: Callable, **kw) -> object:
    with opener(_request(url, token, "application/vnd.github+json", **kw), timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch(lock: dict, dest: Path, token: str | None, opener: Callable | None = None) -> Path:
    """The wheel *lock* names (state "ready") downloaded into *dest* (made; a .part file until whole), its size and
    SHA-256 checked while it comes and the recipe it says it was built under after; LeanError otherwise, nothing left.
    The address is the asset's in GitHub's API: a draft release's answers only with push access (*token*)."""
    import urllib.request

    if not lock.get("url"):
        raise LeanError(f"{LOCK.name} names no address yet: the wheel is not delivered ({release_tag(lock['recipe'])})")
    opener = opener or urllib.request.urlopen
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / lock["wheel"]
    part = target.with_name(target.name + ".part")
    h, got = hashlib.sha256(), 0
    try:
        with opener(_request(lock["url"], token, "application/octet-stream"), timeout=600) as r, \
                open(part, "wb") as f:
            for chunk in iter(lambda: r.read(1 << 20), b""):
                got += len(chunk)
                if got > lock["bytes"]:
                    raise LeanError(f"{lock['url']}: more than the lock's {lock['bytes']:,} bytes")
                h.update(chunk)
                f.write(chunk)
        if got != lock["bytes"] or h.hexdigest() != lock["sha256"]:
            raise LeanError(f"{lock['url']}: {got:,} bytes, SHA-256 {h.hexdigest()}; the lock names "
                            f"{lock['bytes']:,} bytes, {lock['sha256']}")
        target.unlink(missing_ok=True)
        part.rename(target)
        wrong = against_lock(target, lock)
        if wrong:
            target.unlink(missing_ok=True)
            raise LeanError(f"{target.name}: " + "; ".join(wrong))
    except OSError as e:  # (urllib's HTTPError and URLError among them)
        raise LeanError(f"{lock['url']}: not downloaded ({e})") from e
    finally:
        part.unlink(missing_ok=True)
    return target


def deliver(wheel_dir: Path, repository: str, run: int, token: str, lock: dict | None = None,
            opener: Callable | None = None, key: str | None = None) -> dict:
    """The one wheel in *wheel_dir* (a ci/torch-... branch's cache: built and checked by this recipe) put into the
    release of its recipe (`release_tag`) in *repository*, when that release is there - a draft as a rule, made by a
    person; this never makes one, and never replaces an asset - and the lock that names it (delivered by the run
    *run*; the run that built it as the wheel or the *lock* says). {"state": "no release" | "there" | "uploaded",
    "said", "lock" (with "there" and "uploaded")}. A wheel of the recipe the *lock* names already that is not its wheel
    is never delivered (a rebuild: LeanError)."""
    import urllib.parse
    import urllib.request

    opener = opener or urllib.request.urlopen
    key = key or recipe_key()
    wheels = sorted(Path(wheel_dir).glob("torch-*.whl"))
    if len(wheels) != 1:
        raise LeanError(f"{wheel_dir}: {len(wheels)} torch wheels, not one")
    wheel = wheels[0]
    facts = wheel_facts(wheel)
    if facts.get("recipe") != key:
        raise LeanError(f"{wheel.name}: built under the recipe {facts.get('recipe')}, not this one ({key})")
    size, digest = wheel.stat().st_size, native.sha256_of(wheel)
    if lock and lock["recipe"] == key and (lock["bytes"], lock["sha256"]) != (size, digest):
        raise LeanError(f"{wheel.name} ({size:,} bytes, {digest}) is not the wheel {LOCK.name} names for this recipe "
                        f"({lock['bytes']:,} bytes, {lock['sha256']}): a wheel built again is not delivered under it")
    tag = release_tag(key)
    releases = _api_json(f"{API}/repos/{repository}/releases?per_page=100", token, opener)
    found = [r for r in releases if isinstance(r, dict) and r.get("tag_name") == tag] if isinstance(releases, list) \
        else []
    if not found:
        return {"state": "no release", "said": f"{repository} has no release {tag} (its drafts seen with this job's "
                                                f"token): nothing delivered"}
    release = found[0]
    assets = [a for a in release.get("assets") or [] if a.get("name") == wheel.name]
    state = "there"
    if assets:
        asset = assets[0]
    else:
        url = (f"{UPLOADS}/repos/{repository}/releases/{release['id']}/assets?"
               + urllib.parse.urlencode({"name": wheel.name}))
        with open(wheel, "rb") as f:
            asset = _api_json(url, token, opener, data=f, method="POST",
                              headers={"Content-Type": "application/octet-stream", "Content-Length": str(size)})
        state = "uploaded"
    said_digest = str(asset.get("digest") or "")
    if asset.get("size") != size or (said_digest and said_digest != f"sha256:{digest}"):
        raise LeanError(f"{tag} holds {wheel.name} of {asset.get('size')} bytes ({said_digest or 'no digest'}), not "
                        f"this branch's ({size:,} bytes, sha256:{digest}): never replaced here")
    # the run that built it: the wheel's own word (`complete`), else the lock's for this very wheel, else this run's
    built_by, whose = facts.get("run"), "the wheel's facts"
    if not isinstance(built_by, int) and lock and lock["recipe"] == key:
        built_by, whose = lock["run"], LOCK.name
    if not isinstance(built_by, int):
        built_by, whose = run, "this run's: the wheel names none"
    new = {"_about": LOCK_ABOUT, "repository": repository, "release": tag, "wheel": wheel.name, "bytes": size,
           "sha256": digest, "recipe": key, "revision": facts.get("revision"), "run": built_by,
           "url": asset.get("url")}
    problems = lock_problems(new)
    if problems:
        raise LeanError("the lock would not be one: " + "; ".join(problems))
    return {"state": state, "draft": bool(release.get("draft")), "lock": new,
            "said": f"{wheel.name} is an asset of {'the draft ' if release.get('draft') else ''}release {tag} "
                    f"({'uploaded now' if state == 'uploaded' else 'there before'}); built by run {built_by} "
                    f"({whose})"}


def deliver_summary(done: dict, key: str) -> str:
    """`deliver`'s result as Markdown: the lock to commit, or the release a person makes first."""
    tag = release_tag(key)
    lines = ["## The lean torch's wheel, delivered", "", f"- {done['said']}"]
    if done.get("lock"):
        lines += ["- tools/lean-torch-lock.json, to be committed as it is:", "", "```json",
                  json.dumps(done["lock"], indent=1), "```"]
    else:
        lines += [f"- to deliver it, a person makes the release first (a draft: nothing is published), then runs this "
                  f"branch's workflow again: `gh release create {tag} --draft --title \"Lean torch, recipe {key}\" "
                  f"--notes \"The lean torch's wheel (tools/lean-torch-recipe.json, recipe {key}).\"`"]
    return "\n".join(lines) + "\n"


LOCK_ABOUT = ("The lean torch's wheel the trial MSIX package is built with (tools/build_msix.py --torch lean; "
              "docs/DEVELOPMENT.md, \"The lean torch\"): an asset of this repository's release `release`, one release "
              "a recipe (lean-torch-<recipe>), its size and SHA-256 as tools/lean_torch.py deliver found them, the "
              "recipe's key it was built under (tools/lean_torch.py key) and its revision, the run that built it, and "
              "the asset's address in GitHub's API (null until delivered). store-package.yml downloads it by this "
              "file and checks both; a ci/torch-... run for which it names no address of its recipe's wheel takes "
              "its branch's cache instead.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="the lean torch (a developer tool for the trial MSIX package)")
    ap.add_argument("command", choices=("key", "toolset", "prepare", "openblas", "configure", "probe", "build",
                                        "complete", "check", "summary", "fetch", "deliver"))
    ap.add_argument("--work", type=Path, help="the build's folder (the recipe's build.work on a runner)")
    ap.add_argument("--downloads", type=Path, help="where the sources are kept (default WORK\\dl)")
    ap.add_argument("--logs", type=Path, help="where the logs and facts go (default WORK\\logs)")
    ap.add_argument("--stop-at", type=float, default=0.0, help="build: seconds since the epoch to stop at")
    ap.add_argument("--title", default="Lean torch", help="summary: its heading")
    ap.add_argument("--lock", type=Path, default=LOCK, help="fetch, deliver: the lock (default: tools' own)")
    ap.add_argument("--dest", type=Path, help="fetch: the folder the wheel goes into")
    ap.add_argument("--wheel-dir", type=Path, help="deliver: the folder of the one wheel (the branch's cache)")
    ap.add_argument("--out", type=Path, help="deliver: where the lock that names it is written")
    args = ap.parse_args(argv)
    try:
        recipe = read_recipe()
        if args.command == "key":
            key = recipe_key()
            values = {"recipe": key, "openblas": openblas_key(recipe),
                      "wheel_version": recipe["torch"]["wheel_version"], "work": recipe["build"]["work"]}
            try:
                lock = read_lock(args.lock)
                values.update(lock=lock_state(lock, key), lock_sha256=lock["sha256"], release=release_tag(key))
            except LeanError as e:
                values.update(lock="unread", lock_sha256="", release=release_tag(key))
                print(f"::warning title=Lean torch::{e}", file=sys.stderr)
            for k, v in values.items():
                print(f"{k}={v}")
            return 0
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or None
        if args.command == "fetch":
            if args.dest is None:
                raise LeanError("fetch: --dest DIR is needed")
            lock = read_lock(args.lock)
            if lock_state(lock, recipe_key()) != "ready":
                raise LeanError(f"{args.lock.name}: {lock_state(lock, recipe_key())} for the recipe {recipe_key()}")
            wheel = fetch(lock, args.dest, token)
            print(f"{wheel}: {lock['bytes']:,} bytes, SHA-256 {lock['sha256']}, as {args.lock.name} names it "
                  f"(release {lock['release']}, built by run {lock['run']})")
            github_output(fetched="true")
            return 0
        if args.command == "deliver":
            repository, run = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_RUN_ID", "")
            if args.wheel_dir is None or not repository or not run.isdigit() or not token:
                raise LeanError("deliver: --wheel-dir, GITHUB_REPOSITORY, GITHUB_RUN_ID and GH_TOKEN are needed (a "
                                "workflow's job with contents: write)")
            try:
                lock = read_lock(args.lock)
            except LeanError:
                lock = None
            done = deliver(args.wheel_dir, repository, int(run), token, lock)
            text = deliver_summary(done, recipe_key())
            print(text)
            if args.out and done.get("lock"):
                args.out.write_text(json.dumps(done["lock"], indent=1) + "\n", "utf-8", newline="\n")
            path = os.environ.get("GITHUB_STEP_SUMMARY")
            if path:
                with open(path, "a", encoding="utf-8") as f:
                    f.write(text)
            github_output(state=done["state"].replace(" ", "_"))
            return 0
        if args.command == "toolset":
            facts = install_toolset(recipe)
            print(json.dumps(facts, indent=1))
            return 0
        work = (args.work or Path(recipe["build"]["work"])).resolve()
        logs = (args.logs or work / "logs").resolve()
        logs.mkdir(parents=True, exist_ok=True)
        if args.command == "summary":
            text = summary(logs, args.title)
            print(text)
            path = os.environ.get("GITHUB_STEP_SUMMARY")
            if path:
                with open(path, "a", encoding="utf-8") as f:
                    f.write(text)
            return 0
        if args.command == "prepare":
            facts = prepare(recipe, work, (args.downloads or work / "dl").resolve())
        elif args.command == "openblas":
            env = vs_env(str((recipe.get("msvc_toolset") or {}).get("version") or ""))
            env = {k: v for k, v in env.items() if not k.startswith(NO_MKL_ENV)}
            facts = build_openblas(recipe, work, env, logs)
            (logs / "openblas.json").write_text(json.dumps(facts, indent=1), "utf-8")
        elif args.command == "configure":
            facts = configure(recipe, work, logs)
        elif args.command == "probe":
            facts = probe(recipe, work, logs)
        elif args.command == "build":
            if not args.stop_at:
                raise LeanError("build: --stop-at is needed (the job's end, less the recipe's margin)")
            facts = build(recipe, work, logs, args.stop_at)
            github_output(state=facts["state"])
            print(json.dumps(facts, indent=1))
            return 0 if facts["state"] in ("done", "cut") else 1
        elif args.command == "complete":
            facts = complete(recipe, work, logs)
        else:
            problems, facts = check_wheel(recipe, work, logs)
            print(json.dumps({k: v for k, v in facts.items() if k not in ("linker",)}, indent=1)[:20000])
            for line in problems:
                print(f"::error title=Lean torch check::{line}")
            github_output(ok="true" if not problems else "false")
            return 1 if problems else 0
        print(json.dumps(facts, indent=1)[:20000])
        return 0
    except (LeanError, native.NativeError, OSError, subprocess.SubprocessError) as e:
        print(f"::error title=Lean torch::{str(e).splitlines()[0] if str(e) else type(e).__name__}")
        print(f"The step stopped: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
