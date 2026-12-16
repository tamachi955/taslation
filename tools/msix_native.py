"""DEVELOPER TOOL, a part of tools/build_msix.py (the trial MSIX package, docs/DEVELOPMENT.md): torch taken from
conda-forge's packages instead of PyPI's wheel, and what the package's native libraries are.

conda-forge builds torch for Windows against LLVM's OpenMP (its llvm-openmp package); PyPI's wheel carries Intel's
OpenMP runtime, libiomp5md.dll, whose terms are Intel's. What is here:

- the lock, `LOCK` (tools/msix-conda-lock.json): each conda package the layout takes - its address, SHA-256, size and
  licence - and every other package conda would bring with them, with why the layout does not take it
  (`lock_problems`, `closure_problems`);
- `fetch`: a package downloaded once into a cache folder and checked against the lock (size and SHA-256);
- `unpack`: a .conda - a ZIP holding two zstd-compressed tars, info-*.tar.zst (its metadata and licence files) and
  pkg-*.tar.zst (its files) - unpacked; zstd is read by the `zstandard` module, which the build's Python is given
  for it (.github/store-package/build-requirements.txt; never put into the package), else by Windows' own tar.exe
  when it reads zstd;
- `placement`: where each file of a package goes in the package's python folder - its site-packages files into
  Lib\\site-packages, MKL's DLLs beside python.exe, every other package's DLLs (Library\\bin) into torch\\lib,
  nothing else (`place`);
- `pe_info`: a program file's imports, delay-loaded imports, exports and export forwarders, read from its headers
  (nothing is disassembled); `file_says`: what a file says of itself in its version resource (Windows' version API);
- what nothing loads (`native_left_out`: a dependency's DLL nothing imports; MKL stays whole, every DLL of it as
  conda-forge's package has it: its licence allows passing it on without modification, and the Microsoft code in it
  may not be removed from it), and the checks: `openmp_problems` (no file of Intel's OpenMP; no import of the `VCOMP`
  functions that nothing in the package provides), `import_problems` (every DLL the package's files import found but
  those `UNMET_BY_DESIGN` names, by file and DLL, with why; the Visual C++ runtime's named apart, `VC_RUNTIME`, with
  the build tools that linked each importer, `PEInfo.linker`), `CENSUS` (the OpenMP runtimes, MKL libraries and C++
  runtime DLLs a process holds: one OpenMP runtime only), `runtime_names` (every name the package's files import from
  the C++ runtime, against the framework package's copy, by name: what the build tools' versions alone cannot say;
  `python tools/msix_native.py runtime-names`, for the store workflow).

How the DLLs are found, with no PATH, no variable and nothing in taslation/ knowing of it:

- torch's, its OpenMP runtime's and its other dependencies' are in torch\\lib, where PyPI's wheel has its own: torch's
  __init__ adds that folder (os.add_dll_directory) and loads every DLL in it before its extension, as it does with the
  wheel's (a DLL there whose own imports are not found stops `import torch`, which the build tries); the program's
  thread limit of the pass after the page loads torch\\lib\\libiomp5md.dll as before (taslation.render.artwork's
  `openmp_libraries`), here LLVM's file that forwards each function to libomp.dll beside it;
- MKL's are beside python.exe and pythonw.exe, the folder the process was started from, which Windows searches by
  every way of loading a DLL - the standard search order of a packaged and of an unpackaged process, and
  LoadLibraryEx's LOAD_LIBRARY_SEARCH_DEFAULT_DIRS, which Python and torch use (Microsoft's "Dynamic-link library
  search order"): MKL loads its threading layer and the processor's kernels itself, by name, at run time, and torch's
  loading of every DLL in torch\\lib would load every processor's kernels at each start;
- MKL's threading layer imports libiomp5md.dll, which is then already loaded from torch\\lib: Windows takes a DLL of a
  name already loaded (the loaded-module list, before any folder is searched).
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import mmap
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import Callable, NamedTuple

TOOLS = Path(__file__).resolve().parent
LOCK = TOOLS / "msix-conda-lock.json"
CHANNEL = "https://conda.anaconda.org/conda-forge/win-64/"
LOCK_KEYS = ("name", "version", "build", "file", "url", "sha256", "size", "licence")
TORCH_PACKAGES = ("pytorch", "libtorch")  # every DLL of these stays: torch's own


class NativeError(Exception):
    """Something about the native libraries stops the build (build_msix turns it into its BuildError)."""


# ------------------------------------------------------------------------------------------------- the lock
def read_lock(path: Path = LOCK) -> dict:
    data = json.loads(Path(path).read_text("utf-8"))
    problems = lock_problems(data)
    if problems:
        raise NativeError(f"{Path(path).name}: " + "; ".join(problems))
    return data


def lock_problems(lock: dict) -> list[str]:
    """What is wrong with the lock: a package without one of `LOCK_KEYS`, an address that is not the channel's for its
    file, a file name that is not name-version-build.conda, a SHA-256 that is not 64 hex digits, a package both taken
    and not taken, a reason that is empty, a Python requirement (python_requirements: what pip is given for conda's
    pytorch beside its own METADATA's) whose package not_taken does not name, torch_version not X.Y.Z."""
    problems = []
    names = set()
    for i, p in enumerate(lock.get("packages") or []):
        missing = [k for k in LOCK_KEYS if not p.get(k)]
        if missing:
            problems.append(f"package {i} has no {', '.join(missing)}")
            continue
        if p["file"] != f"{p['name']}-{p['version']}-{p['build']}.conda":
            problems.append(f"{p['file']}: not {p['name']}-{p['version']}-{p['build']}.conda")
        if p["url"] != lock.get("channel", CHANNEL) + p["file"]:
            problems.append(f"{p['name']}: its address is not the channel's for {p['file']}")
        if not re.fullmatch(r"[0-9a-f]{64}", p["sha256"]):
            problems.append(f"{p['name']}: not a SHA-256: {p['sha256']!r}")
        if not isinstance(p["size"], int) or p["size"] <= 0:
            problems.append(f"{p['name']}: not a size: {p['size']!r}")
        if p["name"] in names:
            problems.append(f"{p['name']}: twice")
        names.add(p["name"])
    if not lock.get("channel", "").startswith("https://conda.anaconda.org/conda-forge/"):
        problems.append("the channel is not conda-forge's")
    for name, why in (lock.get("not_taken") or {}).items():
        if name in names:
            problems.append(f"{name}: both taken and not taken")
        if not str(why).strip():
            problems.append(f"{name}: not taken without a reason")
    if not {"pytorch", "libtorch"} <= names:
        problems.append("pytorch and libtorch are not both in it")
    for requirement in lock.get("python_requirements") or []:
        name = re.split(r"[<>=!~;\s\[]", requirement, maxsplit=1)[0]
        if name not in (lock.get("not_taken") or {}):
            problems.append(f"{requirement}: pip installs it, and not_taken does not say so")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(lock.get("torch_version") or "")):
        problems.append("torch_version is not X.Y.Z")
    return problems


def spec_name(spec: str) -> str:
    """The package a conda dependency names ('mkl >=2026.2.1,<2027.0a0' -> 'mkl')."""
    return spec.strip().split()[0].split("=")[0].split("<")[0].split(">")[0]


def closure_problems(lock: dict, depends: dict[str, list[str]]) -> list[str]:
    """Each dependency the taken packages name (*depends*: their index.json's, by package) that the lock neither takes
    nor says why it does not: what a newer lock would leave unaccounted."""
    taken = {p["name"] for p in lock["packages"]}
    not_taken = set(lock.get("not_taken") or {})
    out = []
    for package, specs in sorted(depends.items()):
        for spec in specs:
            name = spec_name(spec)
            if name not in taken and name not in not_taken:
                out.append(f"{name} (which {package} needs: {spec!r}) is neither taken nor said not to be")
    return out


# ------------------------------------------------------------------------------------------------- download
def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(package: dict, cache: Path, opener: Callable = urllib.request.urlopen, tries: int = 3) -> Path:
    """*package* (a lock entry) in *cache*: taken from there when its size and SHA-256 are the lock's, else downloaded
    from its address (to a .part file, checked, then renamed). NativeError naming the package when it cannot be had
    or is not what the lock says."""
    cache.mkdir(parents=True, exist_ok=True)
    dest = cache / package["file"]
    if dest.is_file() and dest.stat().st_size == package["size"] and sha256_of(dest) == package["sha256"]:
        return dest
    part = dest.with_name(dest.name + ".part")
    last = ""
    for attempt in range(1, tries + 1):
        try:
            request = urllib.request.Request(package["url"], headers={"User-Agent": "taslation-msix-build"})
            with opener(request, timeout=120) as response, open(part, "wb") as out:
                shutil.copyfileobj(response, out, 1 << 20)
        except OSError as e:
            last = f"{type(e).__name__}: {e}"
            time.sleep(2 * attempt)
            continue
        size, digest = part.stat().st_size, sha256_of(part)
        if size == package["size"] and digest == package["sha256"]:
            os.replace(part, dest)
            return dest
        last = f"{size} bytes, SHA-256 {digest} (the lock: {package['size']} bytes, {package['sha256']})"
    part.unlink(missing_ok=True)
    raise NativeError(f"{package['file']} from {package['url']}: {last or 'not downloaded'}")


# ------------------------------------------------------------------------------------------------- unpacking
def zstd_reader() -> tuple[str, Callable[[Path, Path], None]]:
    """(what reads zstd, a function that unpacks a .tar.zst into a folder): the `zstandard` module, else Windows'
    tar.exe when it names libzstd. NativeError when neither is here."""
    try:
        import zstandard  # (the build's own: .github/store-package/build-requirements.txt)

        def with_module(archive: Path, dest: Path) -> None:
            with open(archive, "rb") as f, tempfile.TemporaryFile() as plain:
                zstandard.ZstdDecompressor().copy_stream(f, plain)
                plain.seek(0)
                with tarfile.open(fileobj=plain, mode="r:") as tar:
                    tar.extractall(dest, filter="data")

        return f"zstandard {zstandard.__version__}", with_module
    except ImportError:
        pass
    tar_exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tar.exe"
    if tar_exe.is_file():
        said = subprocess.run([str(tar_exe), "--version"], capture_output=True, text=True).stdout
        if "libzstd" in said:
            def with_tar(archive: Path, dest: Path) -> None:
                dest.mkdir(parents=True, exist_ok=True)
                r = subprocess.run([str(tar_exe), "-xf", str(archive), "-C", str(dest)], capture_output=True, text=True)
                if r.returncode != 0:
                    raise NativeError(f"tar.exe could not unpack {archive.name}: {r.stderr.strip()[-300:]}")

            return f"Windows' tar.exe ({said.split(' - ')[0].strip()})", with_tar
    raise NativeError("nothing here reads zstd: pip install the build's .github/store-package/build-requirements.txt "
                      "(zstandard), or use a Windows whose tar.exe reads zstd")


def unpack(conda_file: Path, dest: Path, unzstd: Callable[[Path, Path], None]) -> Path:
    """*conda_file* unpacked into *dest* (made anew): its info folder (dest/info) and its files. NativeError when it
    is not a .conda of the two members."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    with zipfile.ZipFile(conda_file) as z:
        names = z.namelist()
        members = [n for n in names if re.fullmatch(r"(info|pkg)-.+\.tar\.zst", n)]
        if sorted(m.split("-", 1)[0] for m in members) != ["info", "pkg"]:
            raise NativeError(f"{conda_file.name}: not a .conda (its members: {', '.join(names)})")
        for member in members:
            z.extract(member, dest)
            unzstd(dest / member, dest)
            (dest / member).unlink()
    if not (dest / "info" / "index.json").is_file():
        raise NativeError(f"{conda_file.name}: no info/index.json in it")
    return dest


def index_of(unpacked: Path) -> dict:
    return json.loads((unpacked / "info" / "index.json").read_text("utf-8"))


def paths_of(unpacked: Path) -> list[dict]:
    """The package's own list of its files (info/paths.json), each with its _path and what it says of it."""
    data = json.loads((unpacked / "info" / "paths.json").read_text("utf-8"))
    return list(data.get("paths") or [])


# ------------------------------------------------------------------------------------------------- placement
TORCH_LIB = "Lib/site-packages/torch/lib"
BESIDE_PYTHON = ("mkl",)  # the packages whose DLLs go beside python.exe (the module says why)


def placement(rel: str, package: str = "") -> str | None:
    """Where a file of the conda package *package* (its path in the package, with /) goes in the package's python
    folder, or None when it does not go in: its site-packages files to Lib/site-packages (no byte-compiled file: the
    build compiles anew), its DLLs from Library/bin beside python.exe (`BESIDE_PYTHON`) or into torch\\lib
    (`TORCH_LIB`); never a program, a header, an import library, a CMake or pkg-config file, conda's own files."""
    path = PurePosixPath(rel)
    parts = path.parts
    low = rel.lower()
    if parts[:2] == ("Lib", "site-packages") and len(parts) > 2:
        if "__pycache__" in parts or low.endswith(".pyc"):
            return None
        return rel
    if parts[:2] == ("Library", "bin") and len(parts) == 3 and low.endswith(".dll"):
        return parts[2] if package in BESIDE_PYTHON else f"{TORCH_LIB}/{parts[2]}"
    return None


def place(unpacked: Path, python_dir: Path, package: str) -> dict[str, str]:
    """The files of the unpacked conda package that go into *python_dir* (`placement`) copied there: their places
    (paths in python_dir, with /) -> the package. NativeError on a file that would take the place of one already
    there, or one conda would rewrite on installing (a prefix placeholder: none here may be)."""
    placed: dict[str, str] = {}
    for entry in paths_of(unpacked):
        rel = entry["_path"]
        to = placement(rel, package)
        if to is None:
            continue
        if entry.get("prefix_placeholder"):
            raise NativeError(f"{package}: {rel} holds conda's prefix placeholder, which only conda rewrites")
        src, dest = unpacked / rel, python_dir / to
        if not src.is_file():
            raise NativeError(f"{package}: {rel} is in its paths.json but not in it")
        if dest.exists():
            raise NativeError(f"{package}: {rel} would take the place of python/{to}, already there")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        placed[to] = package
    return placed


def licence_files(unpacked: Path) -> list[tuple[str, str]]:
    """(its path in the package, its text) of each licence file a conda package carries: info/licenses, and the
    licensing texts some keep among their files (share/doc/<name>/licensing: MKL's third-party notices); a text
    already there once (MKL's tpp.txt is its third-party-programs.txt) is not given twice."""
    found = []
    folder = unpacked / "info" / "licenses"
    found += sorted(folder.rglob("*")) if folder.is_dir() else []
    found += sorted((unpacked / "share" / "doc").glob("*/licensing/*"))
    out, seen = [], set()
    for path in found:
        if path.is_file():
            data = path.read_bytes()
            if path.suffix.lower() in (".docx", ".rtf", ".pdf") or b"\0" in data[:4096]:
                continue  # (a document's other form of a text that is there as text)
            text = data.decode("utf-8", errors="replace").replace("\r\n", "\n").strip("\n")
            if text in seen:
                continue
            seen.add(text)
            out.append((path.relative_to(unpacked).as_posix(), text))
    return out


# ------------------------------------------------------------------------------------------------- MKL
# MKL is in the package whole, every DLL of conda-forge's mkl as it is: Intel's licence allows passing it on without
# modification, and its third-party file (tpp.txt, item 11) says the Microsoft code in it may not be removed from it.
# MKL loads its threading layer and the processor's kernels itself, by name, at run time. A few of its files import a
# library the package does not have, and are loaded only on a request nothing in the package makes: each is named here
# - the file, by its name, and the DLL it imports - with why; `import_problems` takes no other file's unmet import,
# and `native_checks` (tools/build_msix.py) fails when a run loaded one of these files.
UNMET_BY_DESIGN = (
    (r"mkl_tbb_thread(\.\d+)?\.dll", r"tbb12\.dll",
     "MKL's TBB threading layer, which MKL loads only when MKL_THREADING_LAYER=TBB asks for it: TBB is not in the "
     "package (conda-forge's tbb would bring hwloc, libxml2, ICU and libiconv, LGPL-2.1-only, with it)"),
    (r"mkl_blacs_msmpi_(lp64|ilp64)(\.\d+)?\.dll", r"msmpi\.dll",
     "MKL's BLACS for Microsoft MPI, which only MKL's cluster functions (ScaLAPACK, cluster FFT) load, when an MPI "
     "program asks for them: nothing in the package calls them, and no MPI is in it"),
    (r"mkl_blacs_intelmpi_(lp64|ilp64)(\.\d+)?\.dll", r"impi\.dll",
     "MKL's BLACS for Intel MPI, which only MKL's cluster functions (ScaLAPACK, cluster FFT) load, when an MPI "
     "program asks for them: nothing in the package calls them, and no MPI is in it"),
)


def unmet_by_design(importer: str, dll: str) -> str | None:
    """Why the program file *importer* (a path, with /) may import *dll* that nothing in the package or Windows has
    (`UNMET_BY_DESIGN`), or None."""
    name = PurePosixPath(importer).name.lower()
    for file_pattern, dll_pattern, why in UNMET_BY_DESIGN:
        if re.fullmatch(file_pattern, name) and re.fullmatch(dll_pattern, dll.lower()):
            return why
    return None


# ------------------------------------------------------------------------------------------------- reading PE files
class PEInfo(NamedTuple):
    machine: int
    imports: dict[str, set[str]]  # DLL (lower case) -> the names imported from it ('#N' for an ordinal)
    delay_imports: dict[str, set[str]]
    exports: set[str]
    forwards: dict[str, str]  # exported name -> 'module.name' it forwards to
    linker: str = ""  # the linker's version in its header (major.minor: 14.44 for Visual Studio 2022 17.14's)


def _cstr(view, offset: int, limit: int = 512) -> str:
    end = view.find(b"\0", offset, offset + limit)
    return bytes(view[offset:end if end >= 0 else offset + limit]).decode("ascii", errors="replace")


def pe_info(path: Path) -> PEInfo:
    """The imports, delay-loaded imports, exports and export forwarders of the PE file *path* (a DLL, .pyd or .exe),
    read from its headers. NativeError when it is not a PE file."""
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        if size < 64:
            raise NativeError(f"{path.name}: not a PE file")
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as view:
            return _pe_info(view, path.name)


def _pe_info(view, name: str) -> PEInfo:
    if view[:2] != b"MZ":
        raise NativeError(f"{name}: not a PE file")
    pe = struct.unpack_from("<I", view, 0x3C)[0]
    if view[pe:pe + 4] != b"PE\0\0":
        raise NativeError(f"{name}: not a PE file")
    machine, sections, _t, _p, _n, opt_size, _c = struct.unpack_from("<HHIIIHH", view, pe + 4)
    opt = pe + 24
    magic, major, minor = struct.unpack_from("<HBB", view, opt)
    if magic == 0x20B:
        count_at, dirs_at, thunk, high = opt + 108, opt + 112, 8, 1 << 63
    elif magic == 0x10B:
        count_at, dirs_at, thunk, high = opt + 92, opt + 96, 4, 1 << 31
    else:
        raise NativeError(f"{name}: an optional header of an unknown kind ({magic:#x})")
    count = struct.unpack_from("<I", view, count_at)[0]
    dirs = [struct.unpack_from("<II", view, dirs_at + 8 * i) for i in range(min(count, 16))]
    table = opt + opt_size
    spans = []
    for i in range(sections):
        vsize, va, raw_size, raw_at = struct.unpack_from("<IIII", view, table + 40 * i + 8)
        spans.append((va, max(vsize, raw_size), raw_at, raw_size))

    def at(rva: int) -> int:
        for va, span, raw_at, raw_size in spans:
            if va <= rva < va + span and rva - va < raw_size:
                return raw_at + rva - va
        raise NativeError(f"{name}: an address outside its sections ({rva:#x})")

    def names_from(table_rva: int) -> set[str]:
        out, i = set(), at(table_rva)
        while True:
            value = struct.unpack_from("<Q" if thunk == 8 else "<I", view, i)[0]
            if not value:
                return out
            out.add(f"#{value & 0xFFFF}" if value & high else _cstr(view, at(value & 0x7FFFFFFF) + 2))
            i += thunk

    imports: dict[str, set[str]] = {}
    if len(dirs) > 1 and dirs[1][0]:
        i = at(dirs[1][0])
        while True:
            lookup, _ts, _fc, name_rva, first = struct.unpack_from("<IIIII", view, i)
            if not (lookup or name_rva or first):
                break
            imports.setdefault(_cstr(view, at(name_rva)).lower(), set()).update(names_from(lookup or first))
            i += 20
    delay: dict[str, set[str]] = {}
    if len(dirs) > 13 and dirs[13][0]:
        i = at(dirs[13][0])
        while True:
            attrs, name_rva, _h, _iat, int_rva, _b, _u, _ts = struct.unpack_from("<8I", view, i)
            if not name_rva:
                break
            delay.setdefault(_cstr(view, at(name_rva)).lower(), set()).update(names_from(int_rva) if int_rva else set())
            i += 32
    exports: set[str] = set()
    forwards: dict[str, str] = {}
    if dirs and dirs[0][0]:
        rva, span = dirs[0]
        e = at(rva)
        n_funcs, n_names, funcs, names_rva, ordinals = struct.unpack_from("<IIIII", view, e + 20)
        for k in range(n_names):
            export = _cstr(view, at(struct.unpack_from("<I", view, at(names_rva) + 4 * k)[0]))
            ordinal = struct.unpack_from("<H", view, at(ordinals) + 2 * k)[0]
            target = struct.unpack_from("<I", view, at(funcs) + 4 * ordinal)[0] if ordinal < n_funcs else 0
            exports.add(export)
            if rva <= target < rva + span:
                forwards[export] = _cstr(view, at(target))
    return PEInfo(machine, imports, delay, exports, forwards, f"{major}.{minor}")


def forward_module(forward: str) -> str:
    """The DLL an export forwarder names ('libomp.omp_get_max_threads' -> 'libomp.dll')."""
    module = forward.rsplit(".", 1)[0]
    return (module if module.lower().endswith(".dll") else module + ".dll").lower()


def file_says(path: Path) -> dict[str, str]:
    """What the file *path* says of itself in its version resource (CompanyName, ProductName, FileDescription,
    FileVersion, ProductVersion, LegalCopyright, OriginalFilename; 'version': its fixed file version), by Windows'
    version API; {} when it says nothing or this is not Windows."""
    if sys.platform != "win32":
        return {}
    import ctypes
    from ctypes import wintypes

    ver = ctypes.WinDLL("version")
    ver.GetFileVersionInfoSizeW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
    ver.GetFileVersionInfoSizeW.restype = wintypes.DWORD
    ver.GetFileVersionInfoW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    ver.GetFileVersionInfoW.restype = wintypes.BOOL
    ver.VerQueryValueW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p),
                                   ctypes.POINTER(wintypes.UINT)]
    ver.VerQueryValueW.restype = wintypes.BOOL
    size = ver.GetFileVersionInfoSizeW(str(path), None)
    if not size:
        return {}
    data = ctypes.create_string_buffer(size)
    if not ver.GetFileVersionInfoW(str(path), 0, size, data):
        return {}
    pointer, length = ctypes.c_void_p(), wintypes.UINT()
    out: dict[str, str] = {}
    if ver.VerQueryValueW(data, "\\", ctypes.byref(pointer), ctypes.byref(length)) and length.value >= 52:
        fixed = struct.unpack_from("<13I", ctypes.string_at(pointer.value, 52))
        if fixed[0] == 0xFEEF04BD:
            out["version"] = f"{fixed[2] >> 16}.{fixed[2] & 0xFFFF}.{fixed[3] >> 16}.{fixed[3] & 0xFFFF}"
    languages = []
    if ver.VerQueryValueW(data, "\\VarFileInfo\\Translation", ctypes.byref(pointer), ctypes.byref(length)):
        words = struct.unpack_from(f"<{length.value // 2}H", ctypes.string_at(pointer.value, length.value))
        languages = [f"{words[i]:04x}{words[i + 1]:04x}" for i in range(0, len(words) - 1, 2)]
    for key in ("CompanyName", "ProductName", "FileDescription", "FileVersion", "ProductVersion", "LegalCopyright",
                "OriginalFilename"):
        for language in [*languages, "040904b0", "040904e4", "000004b0"]:
            query = f"\\StringFileInfo\\{language}\\{key}"
            if ver.VerQueryValueW(data, query, ctypes.byref(pointer), ctypes.byref(length)) and length.value:
                out[key] = ctypes.wstring_at(pointer.value, length.value).rstrip("\0").strip()
                break
    return out


# ------------------------------------------------------------------------------------------------- the checks
OPENMP_NAMES = ("libiomp5md.dll", "libiompstubs5md.dll")  # Intel's names (LLVM's package forwards one of them)
VCOMP = re.compile(r"_vcomp_\w+")  # Microsoft's OpenMP's entry points (vcomp140.dll; Intel's runtime has them too)
# the Visual C++ runtime's DLLs: never taken from conda (their terms; docs/DEVELOPMENT.md), found by Windows
VC_RUNTIME = re.compile(r"(msvcp140(_\w+)?|vcruntime140(_\w+)?|concrt140|vccorlib140|vcamp140|vcomp140"
                        r"|libomp140\.\w+)\.dll", re.I)
SYSTEM_DLL = re.compile(r"(api|ext)-ms-win-[\w.-]+\.dll", re.I)  # API sets: Windows' own


def maker(says: dict[str, str]) -> str:
    """Whose OpenMP runtime a file is, by what it says of itself: 'LLVM', 'Intel', or '' when it does not say
    (its company, product and description are read; its copyright line is not: LLVM's names Intel, who gave it)."""
    told = " ".join(says.get(k, "") for k in ("CompanyName", "ProductName", "FileDescription")).lower()
    if "llvm" in told:
        return "LLVM"
    if "intel" in told:
        return "Intel"
    return ""


def pe_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in (".dll", ".pyd", ".exe"))


class Native(NamedTuple):
    """The package's program files read once: each one's PEInfo (by its path in the layout, with /) and what it
    says of itself (DLLs only)."""
    info: dict[str, PEInfo]
    says: dict[str, dict[str, str]]


def read_native(layout: Path, part: str = "python", says: Callable[[Path], dict] = file_says) -> Native:
    """The program files of the layout's folder *part* (the package's python folder: what its processes load) read."""
    info, told = {}, {}
    for path in pe_files(layout / part):
        rel = path.relative_to(layout).as_posix()
        try:
            info[rel] = pe_info(path)
        except (NativeError, struct.error, ValueError) as e:
            info[rel] = PEInfo(0, {}, {}, set(), {})
            told[rel] = {"unread": str(e)}
            continue
        if path.suffix.lower() == ".dll":
            told[rel] = says(path)
    return Native(info, told)


def resolve(native: Native, importer: str, dll: str) -> str | None:
    """The file of the layout a module the program file *importer* imports by the name *dll* is: in its own folder,
    else beside python.exe (the folder every process of the package is started from), else the one file of that name
    in site-packages - a folder whose package adds it with os.add_dll_directory and loads its DLLs itself (torch\\lib,
    numpy.libs), from which Windows then takes a DLL of that name already loaded."""
    folder = str(PurePosixPath(importer).parent)
    by_name = {rel.lower(): rel for rel in native.info}
    for candidate in (f"{folder}/{dll}".lower(), f"python/{dll}".lower()):
        if candidate in by_name:
            return by_name[candidate]
    elsewhere = [rel for low, rel in by_name.items()
                 if low.startswith("python/lib/site-packages/") and PurePosixPath(low).name == dll.lower()]
    return elsewhere[0] if len(elsewhere) == 1 else None


def openmp_maker(native: Native, rel: str, seen: tuple[str, ...] = ()) -> str:
    """Whose OpenMP file *rel* is: what it says of itself, else - for a file that only forwards its exports to
    another (conda-forge's libiomp5md.dll forwards to libomp.dll) - whose the file it forwards to is; '' when it
    does not say."""
    said = maker(native.says.get(rel, {}))
    if said:
        return said
    info = native.info.get(rel)
    if info is None or not info.exports or set(info.forwards) != info.exports or rel in seen:
        return ""
    targets = {forward_module(f) for f in info.forwards.values()}
    found = [resolve(native, rel, t) for t in targets]
    if len(found) != 1 or found[0] is None:
        return ""
    return openmp_maker(native, found[0], (*seen, rel))


def openmp_problems(native: Native) -> list[str]:
    """No file of Intel's OpenMP: a file named as Intel's runtime or stubs that is not LLVM's by what it (or the file
    it forwards to) says of itself, or any DLL that says it is Intel's OpenMP; and no import of the `VCOMP` functions
    that nothing in the package provides (the DLL named, in the layout, exporting each)."""
    problems = []
    for rel, says in sorted(native.says.items()):
        name = PurePosixPath(rel).name.lower()
        told = " ".join(says.get(k, "") for k in ("ProductName", "FileDescription")).lower()
        whose = openmp_maker(native, rel) if name in OPENMP_NAMES else ""
        if name in OPENMP_NAMES and whose != "LLVM":
            problems.append(f"{rel}: {'Intel' if whose == 'Intel' else 'not shown to be LLVM'}'s OpenMP by what it "
                            f"says of itself ({describe(says)})")
        elif "openmp" in told and maker(says) == "Intel":
            problems.append(f"{rel}: Intel's OpenMP by what it says of itself ({describe(says)})")
    for rel, info in sorted(native.info.items()):
        for dll, names in sorted({**info.imports}.items()):
            wanted = sorted(n for n in names if VCOMP.fullmatch(n))
            if not wanted:
                continue
            where = resolve(native, rel, dll)
            if where is None:
                problems.append(f"{rel} imports {', '.join(wanted)} from {dll}, which is not in the package")
                continue
            lacking = [n for n in wanted if n not in native.info[where].exports]
            if lacking:
                problems.append(f"{rel} imports {', '.join(lacking)} from {where}, which does not export them")
    return problems


# oneMKL's own strings, which a library holding any of it carries (its version text, the variables only it reads); none
# is in torch's own code, which names MKL_NUM_THREADS alone
MKL_MARKS = (b"Intel(R) oneAPI Math Kernel Library", b"Intel(R) Math Kernel Library", b"MKL_CBWR",
             b"MKL_ENABLE_INSTRUCTIONS")


def mkl_marks(path: Path) -> list[str]:
    """Which of oneMKL's own strings (`MKL_MARKS`) the file *path* holds: none in a library without oneMKL."""
    with open(path, "rb") as f:
        if os.fstat(f.fileno()).st_size == 0:
            return []
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as view:
            return [m.decode("ascii") for m in MKL_MARKS if view.find(m) >= 0]


def describe(says: dict[str, str]) -> str:
    keys = ("CompanyName", "ProductName", "FileDescription", "version")
    told = "; ".join(f"{k} {says[k]!r}" for k in keys if says.get(k))
    return told or "no version resource"


def import_problems(native: Native, system: Callable[[str], bool]
                    ) -> tuple[list[str], dict[str, list[str]], list[dict[str, str]]]:
    """(the problems, the Visual C++ runtime's DLLs the package's files import with who imports each, the imports
    met by nothing that `UNMET_BY_DESIGN` names): each DLL a program file of the layout imports (not delay-loaded:
    those may be missing by design) is in the layout - in its folder or beside python.exe -, an API set, or a system
    DLL (*system*: whether Windows has it); the Visual C++ runtime's (`VC_RUNTIME`) are said apart, whether or not
    this Windows has them (a person's may not: Microsoft's framework package brings them, `VCLIBS` in build_msix)."""
    problems: list[str] = []
    vc: dict[str, list[str]] = {}
    unmet: list[dict[str, str]] = []
    for rel, info in sorted(native.info.items()):
        for dll in sorted(info.imports):
            if VC_RUNTIME.fullmatch(dll):
                vc.setdefault(dll, []).append(rel)
            if resolve(native, rel, dll) is not None or SYSTEM_DLL.fullmatch(dll) or system(dll):
                continue
            if VC_RUNTIME.fullmatch(dll):
                continue  # (said apart)
            why = unmet_by_design(rel, dll)
            if why:
                unmet.append({"file": rel, "imports": dll, "why": why})
                continue
            problems.append(f"{rel} imports {dll}, which is neither in the package nor Windows'")
    return problems, vc, unmet


def toolsets(native: Native, vc: dict[str, list[str]]) -> dict:
    """The newest build tools (their linker's version, `PEInfo.linker`) that linked a file importing the Visual C++
    runtime: Microsoft's rule is that the runtime a process uses must be at least as new as the newest build tools
    used by any of its parts. {"newest": "14.44", "by": [the files], "per_dll": {dll: {"newest", "by", "importers",
    "linkers"}}}: *linkers* every importer of that DLL by its linker's version ({"14.40": [files]}), so that a runtime
    older than some of them can name them (the store workflow's findings)."""

    def key(version: str) -> tuple[int, ...]:
        return tuple(int(x) for x in version.split(".") if x.isdigit()) or (0,)

    per_dll, everyone = {}, set()
    for dll, importers in sorted(vc.items()):
        versions = {rel: native.info[rel].linker for rel in importers if rel in native.info}
        everyone.update(importers)
        if versions:
            top = max(versions.values(), key=key)
            by_version: dict[str, list[str]] = {}
            for rel, version in sorted(versions.items()):
                by_version.setdefault(version, []).append(rel)
            per_dll[dll] = {"newest": top, "by": sorted(r for r, v in versions.items() if v == top)[:5],
                            "importers": len(importers),
                            "linkers": {v: by_version[v] for v in sorted(by_version, key=key)}}
    linkers = {rel: native.info[rel].linker for rel in everyone if rel in native.info}
    if not linkers:
        return {"newest": "", "by": [], "per_dll": per_dll}
    top = max(linkers.values(), key=key)
    return {"newest": top, "by": sorted(r for r, v in linkers.items() if v == top)[:5], "per_dll": per_dll}


def runtime_names(native: Native, framework: Path | None) -> dict:
    """Every name the program files of *native* import from a DLL of the Visual C++ runtime (`VC_RUNTIME`), looked for
    by name among the exports of that DLL in *framework* (the framework package's installed folder): per DLL how many
    names, the framework's copy (None where it has none), the package's own copies of that name (python.org's beside
    python.exe: the package's processes do not take them - Windows searches the package's dependency graph before the
    program's folder, and the runs show every runtime DLL from the framework) and the names the framework's copy does
    not export, each with up to five files importing it. Microsoft's rule asks for a runtime as new as the newest build
    tools of any part because newer tools may call what only a newer runtime exports: this says, name by name, whether
    that is so here - for every file, loaded in a run or not (a DLL loaded on request, such as a backend of the
    translation program, would otherwise fail only then)."""
    held = {}
    if framework is not None and Path(framework).is_dir():
        held = {path.name.lower(): path for path in Path(framework).iterdir() if path.suffix.lower() == ".dll"}
    wanted: dict[str, dict[str, list[str]]] = {}
    for rel, info in sorted(native.info.items()):
        for dll, names in sorted(info.imports.items()):
            if VC_RUNTIME.fullmatch(dll):
                for name in sorted(names):
                    wanted.setdefault(dll, {}).setdefault(name, []).append(rel)
    out = {}
    for dll, names in sorted(wanted.items()):
        exports = pe_info(held[dll]).exports if dll in held else set()
        copies = sorted(rel for rel in native.info if PurePosixPath(rel).name.lower() == dll)
        out[dll] = {"names": len(names), "framework": str(held[dll]) if dll in held else None,
                    "package_copies": copies,
                    "missing": {name: files[:5] for name, files in sorted(names.items()) if name not in exports}}
    return out


def system_has(dll: str) -> bool:
    """Whether Windows' system folder has *dll* (or it is one of its Known DLLs)."""
    folder = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    return (folder / dll).is_file()


def import_closure(native: Native, roots: list[str]) -> set[str]:
    """The layout's files *roots* and every one of its files they load, by imports, delay-loaded imports and export
    forwarders, as the layout resolves them (`resolve`)."""
    seen, todo = set(), list(roots)
    while todo:
        rel = todo.pop()
        if rel in seen or rel not in native.info:
            continue
        seen.add(rel)
        info = native.info[rel]
        wanted = set(info.imports) | set(info.delay_imports) | {forward_module(f) for f in info.forwards.values()}
        for dll in wanted:
            found = resolve(native, rel, dll)
            if found is not None and found not in seen:
                todo.append(found)
    return seen


NOT_IMPORTED = "a dependency's DLL nothing in the package imports (every program file's imports, read from its headers)"


def native_left_out(native: Native, placed: dict[str, str]) -> dict[str, str]:
    """Of the conda packages' DLLs (*placed*: their paths in the python folder -> the package), those nothing in the
    package loads, as paths in the layout ("python/...") with why each goes: a dependency's DLL when no program file of
    the python folder but those imports it, directly, delay-loaded or by an export forwarder, through another or not
    (torch's loading of every DLL in torch\\lib is no need of one). Every DLL of torch's own packages and of MKL stays
    (MKL loads its own by name, and goes whole: `UNMET_BY_DESIGN`); MKL's count as importers."""
    dlls = {rel: package for rel, package in placed.items() if rel.lower().endswith(".dll")}
    candidates = {f"python/{rel}" for rel, package in dlls.items()
                  if package not in TORCH_PACKAGES and package != "mkl"}
    roots = [rel for rel in native.info if rel not in candidates]
    reached = import_closure(native, roots)
    return {rel: NOT_IMPORTED for rel in sorted(candidates - reached)}


# What a process holds, run inside it (its last lines put CENSUS_RESULT into its JSON): every module with its path;
# those that implement OpenMP (an OpenMP entry point that lies inside the module itself - a file that only forwards
# them to another is not counted); MKL's libraries and the Visual C++ runtime's, with where each came from
CENSUS = r'''
def census():
    import ctypes
    from ctypes import wintypes
    psapi, kernel = ctypes.WinDLL("psapi"), ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.GetProcAddress.argtypes = [wintypes.HMODULE, ctypes.c_char_p]
    kernel.GetProcAddress.restype = ctypes.c_void_p

    class ModuleInfo(ctypes.Structure):
        _fields_ = [("base", ctypes.c_void_p), ("size", wintypes.DWORD), ("entry", ctypes.c_void_p)]

    psapi.EnumProcessModules.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.HMODULE), wintypes.DWORD,
                                         ctypes.POINTER(wintypes.DWORD)]
    psapi.GetModuleFileNameExW.argtypes = [wintypes.HANDLE, wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD]
    psapi.GetModuleInformation.argtypes = [wintypes.HANDLE, wintypes.HMODULE, ctypes.POINTER(ModuleInfo),
                                           wintypes.DWORD]
    process = kernel.GetCurrentProcess()
    handles = (wintypes.HMODULE * 4096)()
    needed = wintypes.DWORD()
    out = {"modules": [], "openmp": [], "mkl": [], "vc_runtime": []}
    if not psapi.EnumProcessModules(process, handles, ctypes.sizeof(handles), ctypes.byref(needed)):
        return out
    for handle in handles[: min(4096, needed.value // ctypes.sizeof(wintypes.HMODULE))]:
        buffer = ctypes.create_unicode_buffer(1024)
        if not handle or not psapi.GetModuleFileNameExW(process, handle, buffer, 1024):
            continue
        path = buffer.value
        name = path.replace("/", "\\").rsplit("\\", 1)[-1].lower()
        out["modules"].append(path)
        info = ModuleInfo()
        psapi.GetModuleInformation(process, handle, ctypes.byref(info), ctypes.sizeof(info))
        own = []
        for entry in (b"omp_get_max_threads", b"__kmpc_fork_call", b"_vcomp_fork", b"GOMP_parallel"):
            address = kernel.GetProcAddress(handle, entry)
            if address and info.base and info.base <= address < info.base + info.size:
                own.append(entry.decode())
        if own:
            out["openmp"].append({"path": path, "entry_points": own})
        if name.startswith(("mkl_", "libimalloc")):
            out["mkl"].append(name)
        if name.startswith(("msvcp140", "vcruntime140", "concrt140", "vcomp140", "vccorlib140")):
            out["vc_runtime"].append(path)
    return out
'''


def main(argv: list[str] | None = None) -> int:
    """`runtime-names LAYOUT FRAMEWORK --out JSON`: `runtime_names` of the layout's python folder and app\\engine
    against the framework package's installed folder, written as JSON; exit code 1 when the framework's copy does not
    export a name a file imports."""
    import argparse

    ap = argparse.ArgumentParser(description="the C++ runtime's names the package imports, against the framework's")
    sub = ap.add_subparsers(dest="command", required=True)
    names = sub.add_parser("runtime-names")
    names.add_argument("layout", type=Path)
    names.add_argument("framework", type=Path)
    names.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    python = read_native(args.layout, "python", says=lambda path: {})
    engine = read_native(args.layout, "app/engine", says=lambda path: {}) if (args.layout / "app" / "engine").is_dir() \
        else Native({}, {})
    found = runtime_names(Native({**python.info, **engine.info}, {}), args.framework)
    args.out.write_text(json.dumps(found, indent=1), "utf-8")
    for dll, seen in found.items():
        print(f"{dll}: {seen['names']} names imported; not exported by the framework's copy "
              f"({seen['framework'] or 'none'}): {', '.join(seen['missing']) or 'none'}")
    return 1 if any(seen["missing"] for seen in found.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
