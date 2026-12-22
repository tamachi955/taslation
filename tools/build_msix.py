"""DEVELOPER TOOL, A TRIAL: TASlation as an MSIX package, to learn whether it works as one and what the Microsoft Store
asks of it (docs/DEVELOPMENT.md, "A trial MSIX package"). Built on a Windows computer with the Windows SDK - the runner
of .github/workflows/store-package.yml - from this checkout:

    python tools/build_msix.py --out DIR [--identity FILE] [--package-name NAME] [--publisher DN]
        [--publisher-display-name TEXT] [--display-name TEXT] [--makeappx PATH] [--makepri PATH] [--no-pack]
        [--torch conda|pypi|lean] [--conda-cache DIR] [--lean-wheel DIR [--lean-lock FILE]] [--engine-zip FILE]

Run by a full Python 3.13 x64 with tcl/tk (python.org's, as actions/setup-python puts it on a runner; not a virtual
environment's, nor the embeddable one, which has no tkinter): that Python is copied into the package. ONE folder,
DIR\\layout (made anew), packed in two forms (`FORMS`), which differ in their manifest alone:

    DIR\\TASlation-store.msix  the form the Store takes: one application, TASlation, the Start menu's entry, which
                              starts python\\pythonw.exe with `GUI_PARAMETERS`
    DIR\\TASlation-trial.msix  the same and the check's way in: a second application without a Start entry whose alias,
                              `ALIAS`, runs python\\python.exe in the package (the workflow's checks run through it)

The package's identity - its name, its publisher (the signing certificate's subject), the publisher's and the
program's display names - is a build input (`Identity`): --identity FILE (JSON with the keys `IDENTITY_KEYS`, kept
outside the checkout: Partner Center's values are never committed) and the options, over the trial's placeholders
(`PLACEHOLDER`), which stay the default. The layout:

    AppxManifest.xml   `manifest`: a full-trust desktop program, its languages the window's (`PACKAGE_LANGUAGES`),
                       version pyproject.toml's A.B.C.0; the store form's (DIR\\AppxManifest-<form>.xml: both)
    Assets\\            the logos in the sizes and theme variants the Start menu, the taskbar and the Store take
                       (`logo_files`), drawn as taslation/ui/assets has them (tools/make_icon.py)
    resources.pri      makepri's index of those variants (`make_pri`), without which Windows would not find them
    python\\            that Python without what nothing runs (`python_excluded`); `pth_name`, beside its DLL, makes it
                       isolated - every process of it and every one it starts (`PTH_LINES`: no site, no user site, no
                       PYTHON* path variable, no working directory on the path); in its site-packages the program's
                       requirements from pyproject.toml and torch in its CPU build, less what nothing runs (`pruned`:
                       the packages' tests, an archive nothing reads, executables nothing starts, torch's files for
                       building against it, opencv's video plugin) - shown unused by running the program's imports
                       and a small exercise before and after (`EXERCISE`). torch comes, by --torch, from
                       conda-forge's packages (`conda`, the default: built against LLVM's OpenMP, with Intel's MKL;
                       tools/msix_native.py, the lock tools/msix-conda-lock.json) - their Python part in
                       site-packages, MKL's DLLs beside python.exe and the others' in torch\\lib (where torch's
                       start loads them, and Windows then finds MKL's import of them), MKL whole (every DLL of
                       conda-forge's mkl as it is), less the other packages' DLLs nothing imports;
                       no file of Intel's OpenMP runtime may be in it, and its run holds
                       one OpenMP runtime (`native_checks`) - or from PyPI's wheel (`pypi`, `TORCH_INDEX`, which
                       carries Intel's OpenMP runtime), so that both can be built and compared - or the lean torch
                       (`lean`: built from torch's source release without oneMKL, with OpenBLAS and LLVM's OpenMP,
                       by tools/lean_torch.py on a runner; --lean-wheel names the folder its one wheel is in, and
                       --lean-lock tools/lean-torch-lock.json, which it must then be: `lean_wheel`), held to the same
                       checks as conda-forge's and to none of oneMKL's own strings (`MKL_MARKS`)
    app\\               the program (`app_files`): the taslation package, setup_models.py, engine-pin.json
                       (its gpu_builds with the Vulkan build alone: `package_pin`), installer-texts.json, the example
                       settings file, README.md, PRIVACY.md and docs/THIRD_PARTY.md (Help > About names them), LICENSE
                       and docs/licenses; docs\\PACKAGE_LICENSES.txt, every third-party
                       component of the package with its licence's text (`package_licences`; the build stops when one
                       has none); the marker `taslation.packaged.MARKER`, by which the program knows it runs from a
                       package; app\\engine, the Windows engine of install.cmd for every computer with a GPU: llama.cpp's
                       Vulkan build that engine-pin.json pins with TASlation's ggml-vulkan.dll over the release's
                       (gpu_builds.vulkan), put there by setup_models.py --engine vulkan --engine-build vulkan itself,
                       the release's ZIP and TASlation's both checked against the pin byte for byte; the ZIP of
                       TASlation's DLL is downloaded from the address the pin names, or given by --engine-zip
                       (store-package.yml's route before the release is published: tools/msix_engine.py), and a pin
                       that still holds placeholders stops the build before anything else (`package_build`,
                       `engine_problems`)

No CUDA file, no NVIDIA library, no model, no font of setup_models.py's and no install, update or uninstall script is
in it (`check_layout`); every .py is byte-compiled (unchecked-hash: the installed folder is read-only, so no cache
could be written there later, and no file time is relied on). Each step stops the build with exit code 1 and says why
(`BuildError`); the sizes, what was left out and why, the licences to look at and what the Windows App Certification
Kit would flag (`findings`) are printed and kept in DIR\\build.json. The packages are unsigned: the workflow signs
them with a certificate made on the runner. Downloads: the conda packages the lock names (each checked against its
size and SHA-256, kept in --conda-cache, DIR\\conda by default), pip's (the requirements, from PyPI; torch from
download.pytorch.org with --torch pypi) and setup_models.py's (the engine and, without --engine-zip, TASlation's
ggml-vulkan.dll, each checked against its pin); --torch lean
downloads no torch: its wheel is the one --lean-wheel names (store-package.yml downloads the lock's)."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath
from typing import NamedTuple
from xml.sax.saxutils import escape, quoteattr

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from taslation.packaged import MARKER  # noqa: E402  (no third-party import: the runner's bare Python runs this)


def _native():
    """tools/msix_native.py, the native libraries' part of the build (loaded by its path: tools/ is no package)."""
    if "msix_native" not in sys.modules:
        path = Path(__file__).resolve().with_name("msix_native.py")
        spec = importlib.util.spec_from_file_location("msix_native", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["msix_native"] = module
        spec.loader.exec_module(module)
    return sys.modules["msix_native"]


native = _native()
TORCH_INDEX = "https://download.pytorch.org/whl/cpu"
TORCH_ROUTES = ("conda", "pypi", "lean")  # where torch comes from (--torch): conda-forge's packages, PyPI's wheel,
# or the lean build's wheel (tools/lean_torch.py)
ROUTE_NAMES = {"conda": "conda-forge", "pypi": "PyPI", "lean": "the lean build (tools/lean_torch.py)"}
LEAN_FACTS = "lean-torch.json"  # what the lean wheel was built from, in its dist-info (tools/lean_torch.py's FACTS_FILE)

# ------------------------------------------------------------------------------------------------- the identity
# The trial's placeholders, plainly a trial's: a Store package takes Partner Center's values (Product identity), given
# to the build as `read_identity` reads them
IDENTITY_NAME = "TASlation.Trial"
PUBLISHER = "CN=TASlation trial"  # ... the signing certificate's subject, as the Publisher must be
PUBLISHER_DISPLAY = "TASlation trial"
DISPLAY_NAME = "TASlation (trial package)"
IDENTITY_KEYS = ("name", "publisher", "publisher_display_name", "display_name")
DESCRIPTION = "Self-contained, offline manga translation for books you own."
TRIAL_DESCRIPTION = DESCRIPTION + " A trial package, not a release."


class Identity(NamedTuple):
    """The package's identity: Identity Name and Publisher, Properties' PublisherDisplayName and DisplayName (the
    Start entry's name too)."""
    name: str = IDENTITY_NAME
    publisher: str = PUBLISHER
    publisher_display_name: str = PUBLISHER_DISPLAY
    display_name: str = DISPLAY_NAME

    @property
    def placeholder(self) -> bool:
        return self == PLACEHOLDER

    @property
    def description(self) -> str:
        return TRIAL_DESCRIPTION if self.placeholder else DESCRIPTION


PLACEHOLDER = Identity()

# The rules of Microsoft's package manifest schema for Identity (Name: 3 to 50 of A-Z a-z 0-9 . -, none of these
# names, prefixes and endings; Publisher: a distinguished name as its regular expression has it, 1 to 8192 characters)
_RESERVED = (".", "..", "con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10)))
_RDN = (r'(CN|L|O|OU|E|C|S|STREET|T|G|I|SN|DC|SERIALNUMBER|(OID\.(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*))+))'
        r'=(([^,+="<>#;])+|".*")')
PUBLISHER_RE = re.compile(f"{_RDN}(, {_RDN})*")


def identity_problems(identity: Identity) -> list[str]:
    """What is not valid in *identity*, as the manifest schema and the App Certification Kit's string rules have it
    (Partner Center's own check of the reserved names is not made here)."""
    problems = []
    name, low = identity.name, identity.name.lower()
    if not re.fullmatch(r"[A-Za-z0-9.-]{3,50}", name):
        problems.append(f"name {name!r}: 3 to 50 characters of A-Z, a-z, 0-9, '.' and '-'")
    elif (low in _RESERVED or any(low.startswith(r + ".") for r in _RESERVED[2:]) or low.startswith("xn--")
          or low.endswith(".") or ".xn--" in low):
        problems.append(f"name {name!r}: a reserved name, prefix or ending")
    if not (1 <= len(identity.publisher) <= 8192 and PUBLISHER_RE.fullmatch(identity.publisher)):
        problems.append(f"publisher {identity.publisher!r}: a distinguished name such as 'CN=...' is wanted")
    for key in ("publisher_display_name", "display_name"):
        value = getattr(identity, key)
        if not 1 <= len(value) <= 256 or value != value.strip() or any(ord(c) < 32 for c in value):
            problems.append(f"{key} {value!r}: 1 to 256 characters, no leading or trailing space, no control character")
    return problems


def read_identity(path: Path | None = None, **given: str | None) -> Identity:
    """The identity from the JSON file *path* (keys of `IDENTITY_KEYS`, each optional) and the options *given* (None:
    not given), over the placeholders. A file inside the checkout is refused: the real values are never committed."""
    values = PLACEHOLDER._asdict()
    if path is not None:
        path = Path(path).resolve()
        if path.is_relative_to(ROOT):
            raise BuildError(f"--identity {path} is inside the checkout: keep the package's identity outside it")
        try:
            data = json.loads(path.read_text("utf-8"))
        except (OSError, ValueError) as e:
            raise BuildError(f"--identity {path}: {e}") from e
        if not isinstance(data, dict) or set(data) - set(IDENTITY_KEYS) or not all(isinstance(v, str) for v in data.values()):
            raise BuildError(f"--identity {path}: a JSON object of text values with the keys {', '.join(IDENTITY_KEYS)}")
        values.update(data)
    unknown = set(given) - set(IDENTITY_KEYS)
    if unknown:
        raise BuildError(f"not an identity's key: {', '.join(sorted(unknown))}")
    values.update({k: v for k, v in given.items() if v is not None})
    identity = Identity(**values)
    problems = identity_problems(identity)
    if problems:
        raise BuildError("the package's identity is not valid: " + "; ".join(problems))
    return identity


# ------------------------------------------------------------------------------------------------- the two forms
FORMS = ("store", "trial")
PACKAGE_FILES = {"store": "TASlation-store.msix", "trial": "TASlation-trial.msix"}
MANIFEST_FILES = {"store": "AppxManifest-store.xml", "trial": "AppxManifest-trial.xml"}  # (in DIR, both)
APP_ID = "TASlation"  # the Start menu's entry: shell:AppsFolder\<family>!TASlation
PYTHON_APP_ID = "TrialPython"  # the trial form's command, run in the package by its alias
ALIAS = "taslation-trial-python.exe"
# -I besides the ._pth file: the window's own process ignores the PYTHON* variables Python reads before it finds that
# file (PYTHONWARNINGS, PYTHONINSPECT, PYTHONOPTIMIZE, PYTHONUTF8 ...); a process it starts keeps them (setup_models.py
# is given PYTHONUTF8 by taslation.translator_install)
GUI_PARAMETERS = "-I -m taslation gui"
MIN_VERSION = "10.0.19041.0"  # Windows 10 2004: uap10:Parameters came with it
MAX_VERSION_TESTED = "10.0.26100.0"
# Microsoft's C++ runtime for packaged desktop programs (Microsoft's "C++ Runtime framework packages for Desktop
# Bridge"): the files of torch, numpy, OpenCV and llama.cpp import msvcp140.dll and the others, and a packaged program
# names this framework package as a dependency instead of carrying them; Windows installs it with the package (from the
# Microsoft Store). Name and Publisher as that page gives them; MinVersion is the newest version Visual Studio ships
# (its SDKManifest.xml's FrameworkIdentity-Retail, which the workflow reads): the older the framework, the older its
# runtime, and Microsoft's rule is that the runtime must be at least as new as the newest build tools that linked any
# part of the program (build.json's vc_toolsets says which those are)
VCLIBS_NAME = "Microsoft.VCLibs.140.00.UWPDesktop"
VCLIBS_PUBLISHER = "CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US"
VCLIBS_MIN_VERSION = "14.0.33728.0"
MARKER_TEXT = ("Written by tools/build_msix.py: this program folder is that of an installed package (a trial), "
               "read-only; see taslation/packaged.py.\n")
# The window's languages (taslation.i18n.UI_LANGUAGES) as the manifest lists them: the codes of the Store's list of
# supported languages (App package requirements), English first, the default. The Store shows these to customers.
PACKAGE_LANGUAGES = {"en": "en-us", "ja": "ja", "es": "es", "pt": "pt-br", "fr": "fr", "de": "de", "it": "it",
                     "nl": "nl", "pl": "pl", "ru": "ru", "tr": "tr", "id": "id", "vi": "vi", "zh": "zh-Hans",
                     "zh-tw": "zh-Hant", "ko": "ko", "th": "th"}

# ------------------------------------------------------------------------------------------------- the logos
# What the manifest names, and the variants beside each (Construct your Windows app's icon): every scale, and for the
# app-list icon (taskbar, Start, search) every target size in its three theme forms; resources.pri indexes them
LOGOS = {"StoreLogo.png": 50, "Square44x44Logo.png": 44, "Square150x150Logo.png": 150}
LOGO_SCALES = (100, 125, 150, 200, 400)
TARGET_SIZES = (16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 256)
TARGET_FORMS = ("", "_altform-unplated", "_altform-lightunplated")
LOGO_ICONS = "taslation/ui/assets/icons"  # taslation-N.png: used as they are where a size is there
LOGO_SOURCE = f"{LOGO_ICONS}/taslation-512.png"
IMAGE_LIMIT = 204800  # bytes: the App Certification Kit's limit for an image


def logo_files() -> dict[str, int]:
    """Every logo file of Assets\\: its name -> its size in pixels."""
    out: dict[str, int] = {}
    for name, base in LOGOS.items():
        stem = name.removesuffix(".png")
        for scale in LOGO_SCALES:
            out[f"{stem}.scale-{scale}.png"] = int(base * scale / 100 + 0.5)
    for size in TARGET_SIZES:
        for form in TARGET_FORMS:
            out[f"Square44x44Logo.targetsize-{size}{form}.png"] = size
    return out


# ------------------------------------------------------------------------------------------------- what goes in
# The program's files in app\: these from the checkout's root, and every file under these folders
APP_TOP = ("setup_models.py", "engine-pin.json", "installer-texts.json", "taslation.toml.example", "README.md",
           "PRIVACY.md", "LICENSE", "docs/THIRD_PARTY.md")
APP_FOLDERS = ("taslation/", "docs/licenses/")
LICENCES_FILE = "docs/PACKAGE_LICENSES.txt"  # in app\, made by the build
# The translation program in the package: the Windows engine install.cmd installs on every computer with a GPU -
# llama.cpp's Vulkan build of the release engine-pin.json pins, with TASlation's build of ggml-vulkan.dll over the
# release's (the pin's gpu_builds.vulkan: `PACKAGE_BUILD`), put there by setup_models.py --engine vulkan --engine-build
# vulkan, which checks the release's ZIP and TASlation's against the pin's sizes and SHA-256 and the DLL against its
# dll_sha256. engine-pin.json goes in with that build alone among its gpu_builds (`package_pin`), and the build stops
# where the pin still holds placeholders for it (`package_build`): no package with an unchecked DLL. The engine's stamp
# (setup_models.py's `ENGINE_STAMP`) must name that build, and the DLL in the package must be its bytes
# (`engine_problems`).
PIN_FILE = "engine-pin.json"
PIN_SOURCE = ROOT / PIN_FILE  # the checkout's pin, which the package's engine is checked against (`engine_problems`)
PIN_BUILDS = "gpu_builds"
ENGINE_STAMP = "engine-installed.json"
ENGINE_DOWNLOADS = ".engine-download"  # (setup_models.py's: under app\, the downloads it takes up when whole)
PACKAGE_ENGINE = "vulkan"
PACKAGE_BUILD = "vulkan"  # taslation.llama_server.BUILD_VULKAN
PACKAGE_DLL = "ggml-vulkan.dll"
# what TASlation's build brings beside its DLL (setup_models.py's ENGINE_BUILD_TEXTS): in the package's engine folder
BUILD_TEXTS = ("LICENSE-llama.cpp.txt", "TASLATION-BUILD.txt")
PLACEHOLDER_SHA256 = "0" * 64  # (setup_models.py's: a SHA-256 not yet known)
# the ZIP of a build of TASlation's (engine-vulkan.yml's and engine-tu11x.yml's pack.py): never in the package, which
# holds what setup_models.py unpacked from it
BUILD_ZIP = re.compile(r"taslation-ggml-[\w.-]*\.zip$")
# What the Python install has that nothing in the package runs: top folders, and folders below Lib
PYTHON_TOP_EXCLUDED = ("scripts", "include", "libs", "doc", "tools")
PYTHON_LIB_EXCLUDED = ("lib/test", "lib/idlelib/idle_test", "lib/site-packages")
# torch's files for building against it, never run (C++ headers, CMake files, import libraries)
TORCH_PRUNED = ("torch/include", "torch/share")
# the ._pth file's lines, from python\: no `import site` - no site-packages .pth file, no user site
PTH_LINES = ("DLLs", "Lib", "Lib\\site-packages", "..\\app")
KNOWN_PTH = ("distutils-precedence.pth",)  # (setuptools': distutils for Python 3.12+, which nothing here imports)
# The programs the package holds, and nothing else (the kit's "Blocked executables" looks at every other one)
EXECUTABLES = ("python/python.exe", "python/pythonw.exe", "app/engine/llama-server.exe")
# What the helper processes that compute the OCR and page models through ggml need besides Python and numpy
# (taslation/ocr/ggml: `python -m taslation.ocr.ggml.helper`)
HELPER_FILES = ("app/taslation/ocr/ggml/helper.py", "app/engine/ggml-base.dll", "app/engine/ggml.dll",
                "python/python.exe", "python/Lib/site-packages/safetensors/numpy.py",
                "python/Lib/site-packages/numpy/__init__.py")
ARCHIVE_SUFFIXES = (".gz", ".bz2", ".xz", ".zip", ".whl", ".tar", ".tgz", ".7z", ".cab", ".zst", ".lzma", ".npz",
                    ".egg", ".jar", ".msi")


class BuildError(Exception):
    """A step failed: the build stops and says this."""


def project(root: Path = ROOT) -> dict:
    return tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]


def package_version(version: str) -> str:
    """pyproject.toml's X.Y.Z as a package's four-part version, X.Y.Z.0 (the Store keeps the fourth part)."""
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version.strip())
    if m is None:
        raise BuildError(f"not a version X.Y.Z: {version!r}")
    return f"{int(m.group(1))}.{int(m.group(2))}.{int(m.group(3))}.0"


def repo_files(root: Path = ROOT) -> list[str]:
    """The checkout's files as git knows them (tracked, and new ones not ignored), that exist."""
    try:
        r = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                           capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError) as e:
        raise BuildError(f"git could not list the checkout's files: {e}") from e
    names = sorted({n for n in r.stdout.decode("utf-8").split("\0") if n})
    return [n for n in names if (root / n).is_file()]


def app_files(names: list[str]) -> list[str]:
    """Of the checkout's files *names* (as git gives them), those that go into app\\ (`APP_TOP`, `APP_FOLDERS`)."""
    out = []
    for name in names:
        if "__pycache__" in name.split("/") or name.endswith(".pyc"):
            continue
        if name in APP_TOP or name.startswith(APP_FOLDERS):
            out.append(name)
    return sorted(out)


def python_excluded(rel: str) -> bool:
    """Whether *rel* (a path in the Python install, with /) stays out of the package's python\\ folder."""
    low = rel.replace("\\", "/").lower().strip("/")
    parts = low.split("/")
    if parts[0] in PYTHON_TOP_EXCLUDED or "__pycache__" in parts or low.endswith(".pyc"):
        return True
    # (site-packages itself is copied, empty: what is in it is installed afresh)
    return any(low.startswith(rule + "/") or (low == rule and rule != "lib/site-packages")
               for rule in PYTHON_LIB_EXCLUDED)


def site_pruned(rel: str) -> bool:
    """Whether *rel* (a path in site-packages, with /) is one of torch's files for building against it."""
    low = rel.replace("\\", "/").lower().strip("/")
    if any(low == rule or low.startswith(rule + "/") for rule in TORCH_PRUNED):
        return True
    return low.startswith("torch/lib/") and low.endswith(".lib")


def pruned(rel: str) -> str | None:
    """Why *rel* (a file in the package's python folder, with /) is left out once the requirements are in; None when
    it stays. What it names nothing runs; the build shows it unused before it goes (`EXERCISE`)."""
    low = rel.replace("\\", "/").lower().strip("/")
    parts = low.split("/")
    name = parts[-1]
    if parts[:2] == ["lib", "site-packages"] and len(parts) > 2:
        inner, folders = "/".join(parts[2:]), parts[2:-1]
        if site_pruned(inner):
            return "torch's files for building against it"
        if "tests" in folders:
            return "a package's own tests"
        if inner == "networkx/generators/atlas.dat.gz":
            return "an archive nothing reads (networkx's graph atlas)"
        if re.fullmatch(r"setuptools/(cli|gui)(-32|-64|-arm64)?\.exe", inner) or inner == "torch/bin/protoc.exe":
            return "a program nothing starts (setuptools' script launchers, torch's protoc)"
        if re.fullmatch(r"cv2/opencv_videoio_ffmpeg[\w.-]*\.dll", inner):
            return "opencv's video plugin (FFmpeg, LGPL), which nothing loads: TASlation reads no video"
        return None
    if len(parts) == 1 and name.endswith(".exe") and name not in ("python.exe", "pythonw.exe"):
        return "a program nothing starts (an installer left beside Python)"
    if low.startswith("tcl/nmake/"):
        return "a program nothing starts (Tcl's build helper)"
    if low.startswith("lib/venv/scripts/"):
        return "a program nothing starts (venv's launchers and activation scripts)"
    if low.startswith("lib/ensurepip/_bundled/"):
        return "an archive nothing reads (ensurepip's pip wheel, the build's own)"
    return None


def forbidden(rel: str) -> str | None:
    """Why *rel* (a path in the package's folder, with /) must not be in it; None when it may."""
    low = rel.replace("\\", "/").lower()
    parts = low.split("/")
    name = parts[-1]
    if (name in ("ggml-cuda.dll", "c10_cuda.dll", "caffe2_nvrtc.dll")
            or re.match(r"(cudart|cublas|cublaslt|cufft|curand|cusolver|cusparse|cudnn|nvrtc|nvjitlink|nvtoolsext)"
                        r"[\w.-]*\.dll$", name)
            or re.match(r"torch_cuda[\w.-]*\.dll$", name)):
        return "a CUDA file"
    if "nvidia" in parts[:-1]:
        return "an NVIDIA library"
    if BUILD_ZIP.match(name):
        return "the ZIP of TASlation's build of one file (what setup_models.py unpacked from it is in app/engine)"
    if name.endswith((".gguf", ".safetensors", ".ckpt")):
        return "a model's weights"
    if parts[0] == "app" and len(parts) > 2 and parts[1] in ("models", "translators", "datasets"):
        return "a models folder"
    if re.match(r"(comicneue-|notosans)[\w\[\],.-]*\.ttf$", name):
        return "a font setup_models.py downloads"
    if parts[0] == "app" and len(parts) == 2 and (
            re.match(r"(install|update|uninstall)\.(cmd|ps1|sh|py)$", name)
            or name in ("check_update.py", "taslation.command", "taslation.sh", "pyproject.toml", "taslation.toml")):
        return "an install, update or uninstall script, or a checkout's file"
    if parts[0] == "app" and len(parts) > 2 and (parts[1] in ("tests", "tools", ".github", ".git")
                                                  or low.startswith("app/docs/media/")):
        return "a developer's file"
    if parts[0] == "app" and len(parts) > 2 and parts[1] in (".engine-download", ".engine-new", ".engine-old"):
        return "a half-installed engine"
    return None


def build_placeholder(entry: object) -> bool:
    """Whether the pin's build *entry* still holds placeholders where the build's values go (setup_models.py's
    `build_placeholder`: a ``placeholder`` field, or a SHA-256 of zeros)."""
    if not isinstance(entry, dict):
        return False
    return ("placeholder" in entry or entry.get("sha256") == PLACEHOLDER_SHA256
            or entry.get("dll_sha256") == PLACEHOLDER_SHA256)


def package_build(data: object) -> dict:
    """The pin's (*data*, engine-pin.json read) build of TASlation's the package's engine takes, `PACKAGE_BUILD`; a
    BuildError, said plainly, where it is missing, still holds placeholders, or is not a build of ggml-vulkan.dll of the
    pin's own release for every GPU of the Vulkan build."""
    if not isinstance(data, dict):
        raise BuildError(f"{PIN_FILE}: not a table")
    entry = (data.get(PIN_BUILDS) or {}).get(PACKAGE_BUILD) if isinstance(data.get(PIN_BUILDS), dict) else None
    if not isinstance(entry, dict):
        raise BuildError(f"{PIN_FILE} names no {PIN_BUILDS}.{PACKAGE_BUILD}: the package's engine is the Vulkan build "
                         f"with TASlation's {PACKAGE_DLL}")
    if build_placeholder(entry):
        raise BuildError(f"{PIN_FILE}'s {PIN_BUILDS}.{PACKAGE_BUILD} still holds PLACEHOLDERS for bytes, sha256 and "
                         "dll_sha256: fill them from BUILD-INFO.txt of engine-vulkan.yml's run first. No package is "
                         f"built with a {PACKAGE_DLL} that cannot be checked against the pin")
    wrong = [key for key, want in (("variant", PACKAGE_ENGINE), ("dll", PACKAGE_DLL), ("tag", data.get("tag")),
                                   ("gpus", "all")) if entry.get(key) != want]
    if not (isinstance(entry.get("bytes"), int) and entry["bytes"] > 0):
        wrong.append("bytes")
    for key in ("sha256", "dll_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", str(entry.get(key) or "")):
            wrong.append(key)
    for key in ("file", "url"):
        if not isinstance(entry.get(key), str) or not entry[key]:
            wrong.append(key)
    if wrong:
        raise BuildError(f"{PIN_FILE}'s {PIN_BUILDS}.{PACKAGE_BUILD} is not a build of {PACKAGE_DLL} of the pinned "
                         f"release for every GPU: {', '.join(wrong)}")
    return {"name": PACKAGE_BUILD, **entry}


def package_pin(text: str) -> tuple[str, list[str]]:
    """The checkout's engine-pin.json (*text*) as the package holds it, and the names of the builds left out: every
    key as it is, its `PIN_BUILDS` with `PACKAGE_BUILD` alone (the others are install.cmd's, for other variants or
    GPUs). A BuildError where that build is not one to take (`package_build`)."""
    data = json.loads(text)
    package_build(data)
    builds = data.get(PIN_BUILDS) or {}
    data[PIN_BUILDS] = {PACKAGE_BUILD: builds[PACKAGE_BUILD]}
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n", sorted(set(builds) - {PACKAGE_BUILD})


def file_sha256(path: Path) -> str:
    import hashlib

    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def zip_problem(path: Path, build: dict) -> str | None:
    """Why the file *path* is not the ZIP of TASlation's build *build* (`package_build`: its size and SHA-256); None
    when it is."""
    path = Path(path)
    if not path.is_file():
        return f"{path}: not there"
    size = path.stat().st_size
    if size != build["bytes"]:
        return f"{path.name}: {size:,} bytes, the pin names {build['bytes']:,}"
    digest = file_sha256(path)
    if digest != build["sha256"]:
        return f"{path.name}: SHA-256 {digest}, the pin names {build['sha256']}"
    return None


def engine_problems(layout: Path, pin_text: str | None = None) -> list[str]:
    """What is wrong with the package's translation program, against the checkout's pin (*pin_text*, by default
    `PIN_SOURCE`'s): the package's pin not `package_pin`'s, an engine whose stamp is not the Vulkan build of the
    pinned release with TASlation's build `PACKAGE_BUILD` (its ZIP's SHA-256 and its DLL's as the pin names them), a
    ggml-vulkan.dll that is not the bytes the pin names, the build's texts (`BUILD_TEXTS`) missing beside it."""
    problems = []
    try:
        checkout = json.loads(pin_text if pin_text is not None else Path(PIN_SOURCE).read_text("utf-8"))
        want = package_build(checkout)
        want_pin = json.loads(package_pin(json.dumps(checkout))[0])
    except (OSError, ValueError, BuildError) as e:
        return [f"{PIN_FILE} of the checkout: {e}"]
    pin, stamp = layout / "app" / PIN_FILE, layout / "app" / "engine" / ENGINE_STAMP
    for path in (pin, stamp):
        rel = path.relative_to(layout).as_posix()
        try:
            data = json.loads(path.read_text("utf-8"))
        except (OSError, ValueError) as e:
            problems.append(f"{rel}: not read ({type(e).__name__})")
            continue
        if not isinstance(data, dict):
            problems.append(f"{rel}: not a table")
        elif path == pin and data != want_pin:
            builds = data.get(PIN_BUILDS) if isinstance(data.get(PIN_BUILDS), dict) else {}
            problems.append(f"{rel}: not the checkout's pin with {PIN_BUILDS}.{PACKAGE_BUILD} alone ({PIN_BUILDS}: "
                            f"{', '.join(sorted(builds)) or 'none'})")
        elif path == stamp:
            build = data.get("build") if isinstance(data.get("build"), dict) else {}
            if data.get("variant") != PACKAGE_ENGINE or data.get("tag") != checkout.get("tag"):
                problems.append(f"{rel}: the engine is {data.get('variant')!r} of {data.get('tag')!r}, not llama.cpp's "
                                f"{PACKAGE_ENGINE} build of the pinned release")
            elif (build.get("name"), build.get("sha256"), build.get("dll_sha256")) != (
                    PACKAGE_BUILD, want["sha256"], want["dll_sha256"]):
                problems.append(f"{rel}: the engine has "
                                + (f"TASlation's build {build.get('name')!r} of other bytes" if build
                                   else f"llama.cpp's own {PACKAGE_DLL}")
                                + f", not TASlation's build {PACKAGE_BUILD!r} the pin names")
    dll = layout / "app" / "engine" / PACKAGE_DLL
    if dll.is_file() and file_sha256(dll) != want["dll_sha256"]:
        problems.append(f"app/engine/{PACKAGE_DLL}: not the bytes the pin names (dll_sha256 {want['dll_sha256']})")
    for name in BUILD_TEXTS:
        if not (layout / "app" / "engine" / name).is_file():
            problems.append(f"app/engine/{name}: missing (TASlation's build brings it beside its {PACKAGE_DLL})")
    return problems


def pth_name(python_dir: Path) -> str:
    """The ._pth file's name: python3XY._pth beside python3XY.dll, which Python looks for at its start."""
    found = sorted(p.stem for p in Path(python_dir).glob("python3*.dll") if re.fullmatch(r"python3\d+", p.stem))
    if len(found) != 1:
        raise BuildError(f"{python_dir}: not one python3XY.dll ({', '.join(found) or 'none'})")
    return f"{found[0]}._pth"


# ------------------------------------------------------------------------------------------------- the manifest
def manifest(version: str, identity: Identity = PLACEHOLDER, form: str = "store") -> str:
    """The package's AppxManifest.xml for pyproject.toml's *version* (X.Y.Z) in *form* (`FORMS`)."""
    if form not in FORMS:
        raise BuildError(f"no form {form!r}")
    q = quoteattr
    logo44, logo150 = "Assets\\Square44x44Logo.png", "Assets\\Square150x150Logo.png"

    def visual(display: str, listed: bool) -> str:
        entry = "" if listed else ' AppListEntry="none"'
        return (f"      <uap:VisualElements DisplayName={q(display)} Description={q(identity.description)}\n"
                f'        BackgroundColor="transparent" Square150x150Logo={q(logo150)}\n'
                f"        Square44x44Logo={q(logo44)}{entry} />\n")

    languages = "".join(f"    <Resource Language={q(tag)} />\n" for tag in PACKAGE_LANGUAGES.values())
    trial = ""
    if form == "trial":
        trial = (f'    <Application Id={q(PYTHON_APP_ID)} Executable="python\\python.exe" '
                 'EntryPoint="Windows.FullTrustApplication"\n'
                 '      desktop4:SupportsMultipleInstances="true">\n'
                 + visual(f"{identity.display_name} - trial Python", False)
                 + "      <Extensions>\n"
                 '        <uap5:Extension Category="windows.appExecutionAlias" Executable="python\\python.exe"\n'
                 '          EntryPoint="Windows.FullTrustApplication">\n'
                 '          <uap5:AppExecutionAlias desktop4:Subsystem="console">\n'
                 f"            <uap5:ExecutionAlias Alias={q(ALIAS)} />\n"
                 "          </uap5:AppExecutionAlias>\n"
                 "        </uap5:Extension>\n"
                 "      </Extensions>\n"
                 "    </Application>\n")
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        f"<!-- Made by tools/build_msix.py (docs/DEVELOPMENT.md, \"A trial MSIX package\"): the {form} form. -->\n"
        "<Package\n"
        '  xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"\n'
        '  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"\n'
        '  xmlns:uap5="http://schemas.microsoft.com/appx/manifest/uap/windows10/5"\n'
        '  xmlns:uap10="http://schemas.microsoft.com/appx/manifest/uap/windows10/10"\n'
        '  xmlns:desktop4="http://schemas.microsoft.com/appx/manifest/desktop/windows10/4"\n'
        '  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"\n'
        '  IgnorableNamespaces="uap uap5 uap10 desktop4 rescap">\n'
        f"  <Identity Name={q(identity.name)} Publisher={q(identity.publisher)} "
        f"Version={q(package_version(version))}\n"
        '    ProcessorArchitecture="x64" />\n'
        "  <Properties>\n"
        f"    <DisplayName>{escape(identity.display_name)}</DisplayName>\n"
        f"    <PublisherDisplayName>{escape(identity.publisher_display_name)}</PublisherDisplayName>\n"
        f"    <Description>{escape(identity.description)}</Description>\n"
        "    <Logo>Assets\\StoreLogo.png</Logo>\n"
        "  </Properties>\n"
        "  <Resources>\n"
        + languages +
        "  </Resources>\n"
        "  <Dependencies>\n"
        f'    <TargetDeviceFamily Name="Windows.Desktop" MinVersion={q(MIN_VERSION)} '
        f"MaxVersionTested={q(MAX_VERSION_TESTED)} />\n"
        f"    <PackageDependency Name={q(VCLIBS_NAME)} MinVersion={q(VCLIBS_MIN_VERSION)}\n"
        f"      Publisher={q(VCLIBS_PUBLISHER)} />\n"
        "  </Dependencies>\n"
        "  <Capabilities>\n"
        '    <rescap:Capability Name="runFullTrust" />\n'
        "  </Capabilities>\n"
        "  <Applications>\n"
        f'    <Application Id={q(APP_ID)} Executable="python\\pythonw.exe" EntryPoint="Windows.FullTrustApplication"\n'
        f"      uap10:Parameters={q(GUI_PARAMETERS)}>\n"
        + visual(identity.display_name, True)
        + "    </Application>\n"
        + trial
        + "  </Applications>\n"
        "</Package>\n")


def manifest_files(text: str) -> list[str]:
    """The files of the package a manifest names (its programs and logos), with /, each once."""
    found: list[str] = []
    for el in ET.fromstring(text).iter():
        local = el.tag.rsplit("}", 1)[-1]
        values = [v for k, v in el.attrib.items()
                  if k.rsplit("}", 1)[-1] in ("Executable", "Square150x150Logo", "Square44x44Logo")]
        if local == "Logo" and el.text:
            values.append(el.text.strip())
        for v in values:
            v = v.replace("\\", "/")
            if v not in found:
                found.append(v)
    return found


def manifest_applications(text: str) -> list[str]:
    """The Ids of a manifest's applications."""
    return [el.attrib.get("Id", "") for el in ET.fromstring(text).iter() if el.tag.rsplit("}", 1)[-1] == "Application"]


# ------------------------------------------------------------------------------------------------- checks, sizes
def _named_file_there(layout: Path, rel: str) -> bool:
    """Whether the file a manifest names is there: itself, or (a logo) its scale variants with resources.pri."""
    if (layout / rel).is_file():
        return True
    path = PurePosixPath(rel)
    return (path.suffix == ".png" and (layout / "resources.pri").is_file()
            and any((layout / path.parent).glob(f"{path.stem}.scale-*{path.suffix}")))


def check_layout(layout: Path) -> list[str]:
    """What is wrong with the package's folder: a file `forbidden` names, a file a form's manifest names that is not
    there, the marker or the ._pth file missing or not as written, a .pth file that would not be read, a logo too
    large for the kit, a file the models' helper processes need (`HELPER_FILES`), the engine not the Vulkan build as
    its release has it or the pin naming TASlation's builds of one file (`engine_problems`)."""
    problems = []
    for path in sorted(layout.rglob("*")):
        if path.is_file():
            rel = path.relative_to(layout).as_posix()
            why = forbidden(rel)
            if why:
                problems.append(f"{rel}: {why}")
    texts = [(layout / "AppxManifest.xml").read_text("utf-8")] if (layout / "AppxManifest.xml").is_file() else []
    if not texts:
        problems.append("AppxManifest.xml is missing")
    texts += [(layout.parent / f).read_text("utf-8") for f in MANIFEST_FILES.values() if (layout.parent / f).is_file()]
    named = []
    for text in texts:
        named += [rel for rel in manifest_files(text) if rel not in named]
    for rel in named:
        if not _named_file_there(layout, rel):
            problems.append(f"{rel}: named by the manifest, not there")
    if not (layout / "app" / MARKER).is_file():
        problems.append(f"app/{MARKER}: the marker is missing")
    python = layout / "python"
    try:
        pth = python / pth_name(python)
    except BuildError as e:
        problems.append(str(e))
    else:
        if not pth.is_file() or pth.read_text("utf-8").splitlines() != list(PTH_LINES):
            problems.append(f"python/{pth.name}: missing or not the lines {', '.join(PTH_LINES)}")
    site = python / "Lib" / "site-packages"
    for path in sorted(site.glob("*.pth")) if site.is_dir() else []:
        if path.name not in KNOWN_PTH:
            problems.append(f"python/Lib/site-packages/{path.name}: a .pth file, which the isolated Python never reads")
    for path in sorted((layout / "Assets").glob("*")) if (layout / "Assets").is_dir() else []:
        if path.is_file() and path.stat().st_size >= IMAGE_LIMIT:
            problems.append(f"Assets/{path.name}: {path.stat().st_size} bytes, the kit allows less than {IMAGE_LIMIT}")
    for rel in ("app/engine/llama-server.exe", "app/engine/ggml-vulkan.dll", "app/taslation/__main__.py",
                "app/setup_models.py", "app/engine-pin.json", "app/" + LICENCES_FILE, "python/pythonw.exe",
                "python/DLLs/_tkinter.pyd", *HELPER_FILES):
        if not (layout / rel).is_file():
            problems.append(f"{rel}: missing")
    if not any((layout / "app" / "engine").glob("ggml-cpu-*.dll")):
        problems.append("app/engine: no ggml-cpu-*.dll (the translation program's and the models' helpers' processor)")
    return problems + engine_problems(layout)


def findings(layout: Path) -> dict[str, list[str]]:
    """What the Windows App Certification Kit and the Store would flag that the build leaves to be seen: programs other
    than `EXECUTABLES` (Blocked executables), archives (Archive files usage), file names that are not ASCII (the Store
    asks for ANSI names)."""
    out: dict[str, list[str]] = {"executables": [], "archives": [], "non_ascii_names": []}
    for path in sorted(layout.rglob("*")):
        rel = path.relative_to(layout).as_posix()
        if not rel.isascii():
            out["non_ascii_names"].append(rel)
        if not path.is_file():
            continue
        low = rel.lower()
        if low.endswith(".exe") and low not in EXECUTABLES:
            out["executables"].append(rel)
        if low.endswith(ARCHIVE_SUFFIXES):
            out["archives"].append(rel)
    return out


def folder_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) if path.is_dir() else 0


def sizes(layout: Path) -> dict[str, int]:
    """The parts' sizes in bytes (each counted once: python without its site-packages, app without its engine; the
    "of which" ones are parts of those)."""
    site = layout / "python" / "Lib" / "site-packages"
    engine = layout / "app" / "engine"
    beside = sum(p.stat().st_size for p in (layout / "python").glob("*.dll")) if (layout / "python").is_dir() else 0
    out = {"python": folder_bytes(layout / "python") - folder_bytes(site), "of which DLLs beside python.exe": beside,
           "site-packages": folder_bytes(site), "of which torch": folder_bytes(site / "torch"),
           "app": folder_bytes(layout / "app") - folder_bytes(engine), "engine": folder_bytes(engine),
           "Assets": folder_bytes(layout / "Assets")}
    out["total"] = folder_bytes(layout)
    return out


def longest_path(layout: Path) -> tuple[str, int]:
    best = ("", 0)
    for path in layout.rglob("*"):
        rel = str(path.relative_to(layout))
        if len(rel) > best[1]:
            best = (rel, len(rel))
    return best


def installed_length(version: str, relative: int, identity: Identity = PLACEHOLDER) -> int:
    """About how long the longest path is once installed: C:\\Program Files\\WindowsApps\\<name>_<version>_x64__<13
    characters of the publisher's hash>\\ before it."""
    folder = f"C:\\Program Files\\WindowsApps\\{identity.name}_{package_version(version)}_x64__{'x' * 13}\\"
    return len(folder) + relative


def mb(n: int) -> str:
    return f"{n / 1e6:,.1f} MB"


# ------------------------------------------------------------------------------------------------- the licences
# Licence texts for components whose wheel or archive carries none, kept beside this tool (tools/msix-licences/),
# each verbatim from the upstream repository's LICENSE at the version named, and used only for a component whose
# metadata states one of the licences given. llama.cpp's is named at the release engine-pin.json pins ({engine}: its
# tag, `pinned_engine`), so that swapping the release stays an edit of engine-pin.json alone; its text is taken again
# from there when the release changes and its SHA-256 below with it
FALLBACK_DIR = ROOT / "tools" / "msix-licences"
_APACHE = ("Apache-2.0", "Apache Software License")  # (tokenizers states the classifier alone)
FALLBACK_LICENCES = {
    # component: (the licences it may state, file, where the file was taken from)
    "tokenizers": (_APACHE, "Apache-2.0.txt", "https://raw.githubusercontent.com/huggingface/tokenizers/v0.23.3/LICENSE"),
    "kernels": (_APACHE, "Apache-2.0.txt", "https://raw.githubusercontent.com/huggingface/kernels/v0.19.1/LICENSE"),
    "llama.cpp": (("MIT",), "llama.cpp-MIT.txt",
                  "https://raw.githubusercontent.com/ggml-org/llama.cpp/{engine}/LICENSE"),
}
FALLBACK_SHA256 = {  # (of the text with LF line ends, as committed)
    "Apache-2.0.txt": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
    "llama.cpp-MIT.txt": "94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d",
}
LICENCE_NAME = re.compile(r"(licen[cs]es?|copying|copyright|notice|authors)([._-].*)?$", re.I)
# Libraries some wheels and llama.cpp's release carry inside them, which their metadata does not name: where each is,
# what it is, its licence as the component's own files state it (or that they state none)
BUNDLED = (
    ("python/Lib/site-packages/numpy.libs/libscipy_openblas*.dll", "OpenBLAS with LAPACK and the GCC runtime "
     "(libgfortran), in numpy", "BSD-3-Clause; BSD-3-Clause-Open-MPI; GPL-3.0-or-later WITH GCC-exception-3.1 "
     "(numpy's LICENSE.txt)"),
    ("python/Lib/site-packages/numpy.libs/msvcp140*.dll", "Microsoft's C++ runtime, in numpy",
     "Microsoft's Distributable Code terms (as Python's LICENSE.txt describes them for its own build)"),
    ("python/Lib/site-packages/cv2/opencv_videoio_ffmpeg*.dll", "FFmpeg, in opencv-python",
     "LGPL-2.1-or-later (opencv-python's LICENSE-3RD-PARTY.txt)"),
    ("python/Lib/site-packages/torch/lib/libiomp5md.dll", "Intel's OpenMP runtime, in torch",
     "not stated: torch's licence files do not name it"),
    ("python/Lib/site-packages/torch/lib/libiompstubs5md.dll", "Intel's OpenMP stubs, in torch",
     "not stated: torch's licence files do not name it"),
    ("python/Lib/site-packages/torch/lib/uv.dll", "libuv, in torch",
     "MIT (torch's licenses/third_party/tensorpipe/third_party/libuv/LICENSE)"),
    ("python/Lib/site-packages/torch/lib/zlibwapi.dll", "zlib, in torch", "not stated: torch's licence files do not "
     "name it (zlib's own licence is Zlib)"),
    ("app/engine/libomp.dll", "LLVM's OpenMP runtime, in llama.cpp's release",
     "Apache-2.0 WITH LLVM-exception (the release's LICENSE-LLVM-OpenMP)"),
)
# What the package names as a dependency and does not hold (the manifest's PackageDependency)
NOT_IN_PACKAGE = (
    (VCLIBS_NAME, "Microsoft's C++ runtime for packaged desktop programs (msvcp140.dll, vcruntime140.dll and the "
     "others the files above import). The package's manifest names it as a dependency, and Windows installs it, from "
     "Microsoft, with the package; none of its files is in this package, and its terms are Microsoft's."),
)
TO_LOOK_AT = re.compile(r"\b(A?GPL|LGPL|MPL|EPL|CDDL|EUPL|CC-BY-SA|proprietary|not stated|LicenseRef)", re.I)


def _licence_of(meta) -> str:
    """A distribution's licence as its metadata states it: License-Expression, else a short License field, else the
    licence classifiers; "not stated" when none."""
    expression = (meta.get("License-Expression") or "").strip()
    if expression:
        return expression
    field = next((line.strip() for line in (meta.get("License") or "").splitlines() if line.strip()), "")
    if field and len(field) <= 120:  # (some put the whole text there: its first line names it)
        return field
    classifiers = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    return " AND ".join(classifiers) or "not stated"


def _text(path: Path) -> str:
    return path.read_text("utf-8", errors="replace").replace("\r\n", "\n").strip("\n")


def pinned_engine() -> str:
    """The tag of the llama.cpp release engine-pin.json pins."""
    return str(json.loads((ROOT / "engine-pin.json").read_text("utf-8")).get("tag", ""))


def fallback_text(component: str, stated: str) -> tuple[str, str] | None:
    """(where it came from, the text) of `FALLBACK_LICENCES`' text for *component* whose metadata states *stated*;
    None when there is none for it, or its statement is not one the text is for."""
    entry = FALLBACK_LICENCES.get(component)
    if entry is None or stated.strip().lower() not in {s.lower() for s in entry[0]}:
        return None
    path = FALLBACK_DIR / entry[1]
    where = entry[2].format(engine=pinned_engine()) if "{engine}" in entry[2] else entry[2]
    return (where, _text(path)) if path.is_file() else None


def sbom_notes(dist_info: Path) -> list[str]:
    """The components a wheel's software bill of materials (dist-info/sboms/*.json, CycloneDX) lists with a licence to
    look at (`TO_LOOK_AT`) or none: what the wheel's binary links in, beyond what its own licence file says."""
    notes = []
    for path in sorted((dist_info / "sboms").glob("*.json")) if (dist_info / "sboms").is_dir() else []:
        try:
            data = json.loads(path.read_text("utf-8"))
        except (OSError, ValueError):
            continue
        for c in data.get("components") or []:
            ids = []
            for entry in c.get("licenses") or []:
                if "expression" in entry:
                    ids.append(str(entry["expression"]))
                elif isinstance(entry.get("license"), dict):
                    ids.append(str(entry["license"].get("id") or entry["license"].get("name") or "?"))
            stated = " / ".join(ids) or "not stated"
            if TO_LOOK_AT.search(stated):
                where = source_of(str(c.get("purl") or ""))
                notes.append(f"{c.get('name')} {c.get('version') or ''} ({stated}; scope {c.get('scope') or 'required'}"
                             f"{'; source ' + where if where else ''})".replace("  ", " "))
    return notes


def source_of(purl: str) -> str:
    """Where the source of a component an SBOM names by its package URL is published (MPL-2.0 asks a distributor to
    say it): crates.io for a Rust crate, PyPI for a Python package, else the package URL itself."""
    m = re.fullmatch(r"pkg:(cargo|pypi)/([^@?#]+)@([^?#]+)(?:[?#].*)?", purl)
    if m is None:
        return purl
    kind, name, version = m.groups()
    return (f"https://crates.io/crates/{name}/{version}" if kind == "cargo"
            else f"https://pypi.org/project/{name}/{version}/")


def package_licences(layout: Path, engine_tag: str = "", conda: list[dict] | None = None,
                     bundled_more: list[dict] | None = None) -> tuple[str, dict]:
    """PACKAGE_LICENSES.txt's text and its facts: every third-party component in the package - the copied Python, each
    distribution in its site-packages, each conda-forge package torch came from (*conda*: `conda_rows`, with the
    licence files the package carries, info/licenses, and the files of it the package holds), llama.cpp's release in
    app\\engine - with its licence and the texts of its licence files (the package's own paths named), and the
    libraries bundled inside them (`BUNDLED`, the wheels' SBOMs; *bundled_more*: rows of the same kind - file, what,
    licence - that take the place of `BUNDLED`'s for their files, the lean torch's `lean_rows`). Raises BuildError for
    a component without a licence text."""
    from importlib.metadata import Distribution

    python = layout / "python"
    site = python / "Lib" / "site-packages"
    rows: list[dict] = []
    missing: list[str] = []
    py_licence = python / "LICENSE.txt"
    version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    rows.append({"name": "Python", "version": version, "licence": "PSF-2.0 (and what it bundles: its LICENSE.txt)",
                 "texts": [("python/LICENSE.txt", _text(py_licence))] if py_licence.is_file() else []})
    for info in sorted(site.glob("*.dist-info"), key=lambda p: p.name.lower()):
        meta = Distribution.at(info).metadata
        name = meta["Name"] or info.name.split("-")[0]
        stated = _licence_of(meta)
        texts = []
        for path in sorted(p for p in info.rglob("*") if p.is_file()):
            rel = path.relative_to(info)
            if rel.parts[0] == "licenses" or LICENCE_NAME.match(path.name):
                texts.append((path.relative_to(layout).as_posix(), _text(path)))
        if not texts:
            fallback = fallback_text(name.lower(), stated)
            if fallback:
                texts.append((f"(not in the wheel; taken from {fallback[0]})", fallback[1]))
        rows.append({"name": name, "version": meta["Version"] or "?", "licence": stated, "texts": texts,
                     "bundles": sbom_notes(info)})
    for row in conda or []:
        rows.append({"name": f"{row['name']} (conda-forge's {row['file']})", "version": row["version"],
                     "licence": row["licence"], "texts": list(row["texts"]), "files": list(row.get("files") or [])})
    engine = layout / "app" / "engine"
    engine_texts = [(p.relative_to(layout).as_posix(), _text(p)) for p in sorted(engine.glob("*"))
                    if p.is_file() and LICENCE_NAME.match(p.name)] if engine.is_dir() else []
    if not any("ggml authors" in text for _, text in engine_texts):
        fallback = fallback_text("llama.cpp", "MIT")
        if fallback:
            engine_texts.insert(0, (f"(not in the release; taken from {fallback[0]})", fallback[1]))
    rows.append({"name": "llama.cpp (the translation program, app\\engine)", "version": engine_tag or "?",
                 "licence": "MIT", "texts": engine_texts})
    for row in rows:
        if not row["texts"]:
            missing.append(f"{row['name']} {row['version']}")
    if missing:
        raise BuildError("no licence text for: " + ", ".join(missing) + " (none in the package, no fallback in "
                         "tools/msix-licences)")
    bundled = [dict(b) for b in bundled_more or [] if (layout / b["file"]).is_file()]
    accounted = {f for row in conda or [] for f in row.get("files") or []}  # (a conda package's own file is its row's)
    accounted |= {b["file"] for b in bundled}
    for pattern, what, licence in BUNDLED:
        for path in sorted(layout.glob(pattern)):
            if path.relative_to(layout).as_posix() not in accounted:
                bundled.append({"file": path.relative_to(layout).as_posix(), "what": what, "licence": licence})
    look = [f"{r['name']} {r['version']}: {r['licence']}" for r in rows if TO_LOOK_AT.search(r["licence"])]
    look += [f"{b['file']} ({b['what']}): {b['licence']}" for b in bundled if TO_LOOK_AT.search(b["licence"])]
    look += [f"listed in {r['name']}'s SBOM: {note}" for r in rows for note in r.get("bundles") or []]
    lines = ["Third-party components in this package of TASlation, and their licences",
             "=" * 72, "",
             "Made by tools/build_msix.py when this package was built. TASlation's own licence is app\\LICENSE;",
             "app\\docs\\THIRD_PARTY.md names what the program itself holds, app\\docs\\licenses has their texts.",
             "Below: each component, its version and licence as it states them, then the texts of its licence",
             "files (each with its path in the package), then the libraries bundled inside them.", ""]
    for row in rows:
        lines.append(f"- {row['name']} {row['version']}: {row['licence']}")
    held = [row for row in rows if row.get("files")]
    if held:
        lines += ["", "The files of the conda-forge packages in this package", "-" * 54]
        for row in held:
            lines.append(f"- {row['name']}: {', '.join(row['files'])}")
    lines += ["", "Not in this package", "-" * 19]
    for name, what in NOT_IN_PACKAGE:
        lines.append(f"- {name}: {what}")
    lines += ["", "Libraries bundled inside the components above", "-" * 46]
    for b in bundled:
        lines.append(f"- {b['file']}: {b['what']}; {b['licence']}")
    for row in rows:
        for note in row.get("bundles") or []:
            lines.append(f"- listed in the SBOM of {row['name']} (what its build may link in): {note}")
    for row in rows:
        for where, text in row["texts"]:
            lines += ["", "=" * 72, f"{row['name']} {row['version']}: {where}", "=" * 72, "", text]
    facts = {"components": len(rows), "texts": sum(len(r["texts"]) for r in rows), "to_look_at": look,
             "conda": [f"{r['name']} {r['version']}: {r['licence']}" for r in rows if r.get("files") is not None],
             "bundled": bundled, "fallbacks": [f"{r['name']}: {w}" for r in rows for w, _ in r["texts"]
                                               if w.startswith("(not in")],
             "not_in_package": [name for name, _what in NOT_IN_PACKAGE]}
    return "\n".join(lines) + "\n", facts


# ------------------------------------------------------------------------------------------------- the steps
def run(command: list, what: str, **kw) -> None:
    print(f"> {' '.join(str(c) for c in command)}", flush=True)
    try:
        r = subprocess.run([str(c) for c in command], **kw)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise BuildError(f"{what}: {e}") from e
    if r.returncode != 0:
        raise BuildError(f"{what}: exit code {r.returncode}")


def step(text: str) -> None:
    print(f"\n== {text}", flush=True)


def check_host() -> Path:
    """The Python to copy: this one's base install, a full 3.13 x64 with tcl/tk."""
    if sys.platform != "win32":
        raise BuildError("an MSIX package is built on Windows")
    if sys.version_info[:2] != (3, 13) or sys.maxsize < 2**32:
        raise BuildError(f"a 64-bit Python 3.13 builds it, not {sys.version.split()[0]} ({sys.maxsize.bit_length() + 1} bit)")
    base = Path(sys.base_prefix)
    for rel in ("python.exe", "pythonw.exe", "DLLs/_tkinter.pyd", "Lib/tkinter/__init__.py", "Lib/os.py",
                "Lib/ensurepip/__init__.py", "LICENSE.txt"):
        if not (base / rel).is_file():
            raise BuildError(f"{base} has no {rel}: a full python.org Python with tcl/tk is needed")
    if not list((base / "tcl").glob("tcl*/init.tcl")) or not list((base / "tcl").glob("tk*/tk.tcl")):
        raise BuildError(f"{base} has no tcl/tk library folders (tcl\\tcl*, tcl\\tk*)")
    return base


def find_sdk_tool(name: str, given: str | None = None, needed: bool = True) -> Path | None:
    """The Windows SDK's *name* (makeappx.exe, makepri.exe): *given*, else the newest SDK's x64 one; None when it is
    not needed and not there."""
    if given:
        path = Path(given)
        if not path.is_file():
            raise BuildError(f"no {name} at {path}")
        return path
    kits = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Windows Kits" / "10" / "bin"
    found = sorted(kits.glob(f"10.*/x64/{name}"),
                   key=lambda p: tuple(int(x) for x in p.parent.parent.name.split(".") if x.isdigit()))
    if not found:
        if needed:
            raise BuildError(f"no {name} under {kits}: the Windows SDK is needed (or --{name.split('.')[0]})")
        return None
    return found[-1]


def find_makeappx(given: str | None) -> Path:
    return find_sdk_tool("makeappx.exe", given)


def copy_python(base: Path, dest: Path) -> None:
    def ignore(folder: str, names: list[str]) -> list[str]:
        rel = Path(folder).relative_to(base)
        return [n for n in names if python_excluded((PurePosixPath(*rel.parts) / n).as_posix())]

    shutil.copytree(base, dest, ignore=ignore)
    (dest / "Lib" / "site-packages").mkdir(parents=True, exist_ok=True)


def pip_install(py: Path) -> list:
    return [py, "-I", "-m", "pip", "install", "--no-compile", "--no-warn-script-location",
            "--disable-pip-version-check", "--no-input"]


def install_requirements(py: Path, deps: list[str], route: str = "pypi", torch_version: str = "",
                         torch_deps: list[str] | None = None, scratch: Path | None = None,
                         torch_wheel: Path | None = None) -> dict[str, str]:
    """The requirements *deps* installed by pip into the package's Python, with torch: from PyPI's CPU index first
    (*route* "pypi", torch_version pinned when given), or - *route* "conda", conda-forge's torch already in
    site-packages; *route* "lean", the lean build's *torch_wheel* installed first, alone - with torch's own
    requirements *torch_deps* beside them, after pip's dry run showed that it would leave that torch as it is
    (BuildError naming what asks for another). What pip installs: name -> version ({} for the PyPI route)."""
    pip = pip_install(py)
    run([py, "-I", "-m", "ensurepip", "--default-pip"], "pip could not be put into the copied Python")
    if route == "lean":
        run([*pip, "--no-deps", torch_wheel], "the lean torch's wheel could not be installed")
    if route == "pypi":
        run([*pip, f"torch=={torch_version}" if torch_version else "torch", "--index-url", TORCH_INDEX],
            "torch's CPU build could not be installed")
        run([*pip, *deps], "the requirements could not be installed")
        return {}
    wanted = [*deps, *(torch_deps or [])]
    report = (scratch or py.parent) / "pip-dry-run.json"
    run([*pip, "--dry-run", "--quiet", "--report", report, *wanted],
        "pip could not resolve the requirements beside conda-forge's torch")
    planned = pip_would_install(json.loads(report.read_text("utf-8")))
    if "torch" in planned:
        raise BuildError(f"pip would install torch {planned['torch']} over {'the lean build' if route == 'lean' else 'conda-forge'}'s: "
                         "a requirement asks for another torch (pip's report: " + str(report) + ")")
    run([*pip, *wanted], "the requirements could not be installed")
    return planned


def pip_would_install(report: dict) -> dict[str, str]:
    """What pip's installation report (pip install --dry-run --report) says it would install: name -> version."""
    out = {}
    for item in report.get("install") or []:
        meta = item.get("metadata") or {}
        name = re.sub(r"[-_.]+", "-", str(meta.get("name") or "?")).lower()
        out[name] = str(meta.get("version") or "?")
    return dict(sorted(out.items()))


def torch_requirements(metadata: str) -> list[str]:
    """torch's own requirements as its METADATA states them (its Requires-Dist lines), less those of an extra; pip
    evaluates their other markers."""
    from email.parser import Parser

    out = []
    for line in Parser().parsestr(metadata).get_all("Requires-Dist") or []:
        if re.search(r"\bextra\s*==", line):
            continue
        out.append(" ".join(line.split()))
    return out


def pip_check(py: Path) -> tuple[bool, str]:
    """pip check in the package's Python: whether every installed distribution's requirements are installed in
    versions they accept, and what it said."""
    r = subprocess.run([str(py), "-I", "-m", "pip", "check", "--disable-pip-version-check"], capture_output=True,
                       text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def dist_info(site: Path, name: str) -> Path | None:
    found = sorted(site.glob(f"{name}-*.dist-info"))
    return found[0] if len(found) == 1 else None


def conda_torch(python: Path, scratch: Path, cache: Path, lock: dict) -> dict:
    """conda-forge's packages the lock names, downloaded into *cache* and checked (`msix_native.fetch`), unpacked in
    *scratch* and put into the package's python folder (`msix_native.place`): what they are and where they went.
    BuildError when a package is not what the lock says (its index.json), when the lock does not account for a
    dependency one of them names, or when one of their DLLs has the name of one of python's own (beside python.exe or
    in python\\DLLs: two DLLs of one name in one process)."""
    reader, unzstd = native.zstd_reader()
    print(f"zstd is read by {reader}")
    unpacked, depends, packages, texts = {}, {}, [], {}
    for package in lock["packages"]:
        path = native.fetch(package, cache)
        folder = native.unpack(path, scratch / "conda" / package["name"], unzstd)
        index = native.index_of(folder)
        said = (index.get("name"), index.get("version"), index.get("build"), index.get("subdir"))
        if said != (package["name"], package["version"], package["build"], "win-64"):
            raise BuildError(f"{package['file']}: its index.json says {said}, not the lock's")
        depends[package["name"]] = list(index.get("depends") or [])
        unpacked[package["name"]] = folder
        print(f"  {package['file']}: {mb(package['size'])}, SHA-256 as the lock's")
    problems = native.closure_problems(lock, depends)
    if problems:
        raise BuildError("tools/msix-conda-lock.json does not account for: " + "; ".join(problems))
    own_dlls = {p.name.lower() for folder in (python, python / "DLLs") for p in folder.glob("*.dll")}
    placed: dict[str, str] = {}
    for package in lock["packages"]:
        here = native.place(unpacked[package["name"]], python, package["name"])
        dlls = sorted(n for n in here
                      if n.lower().endswith(".dll") and ("/" not in n or n.startswith(native.TORCH_LIB)))
        twice = sorted(n for n in dlls if PurePosixPath(n).name.lower() in own_dlls)
        if twice:
            raise BuildError(f"{package['name']}: {', '.join(twice)} has the name of a DLL of python.org's Python")
        placed.update(here)
        packages.append({"name": package["name"], "version": package["version"], "build": package["build"],
                         "file": package["file"], "licence": package["licence"], "download_bytes": package["size"],
                         "files": len(here), "bytes": sum((python / n).stat().st_size for n in here), "dlls": dlls})
        texts[package["name"]] = native.licence_files(unpacked[package["name"]])
        print(f"  {package['name']}: {len(here)} files, DLLs: {', '.join(dlls) or 'none'}")
    info = dist_info(python / "Lib" / "site-packages", "torch")
    if info is None:
        raise BuildError("conda-forge's pytorch put no single torch-*.dist-info into site-packages")
    # (placed and texts stay out of build.json: `torch_facts`)
    return {"route": "conda", "version": lock["torch_version"], "zstd": reader, "packages": packages,
            "placed": placed, "texts": texts, "not_taken": dict(lock.get("not_taken") or {}),
            "requires": torch_requirements((info / "METADATA").read_text("utf-8")),
            "installer": (info / "INSTALLER").read_text("utf-8").strip() if (info / "INSTALLER").is_file() else ""}


def conda_rows(torch: dict, layout: Path) -> list[dict]:
    """The rows `package_licences` gives the conda-forge packages: each with its licence texts and the files of it the
    package holds once pruned (its DLLs beside python.exe or in torch\\lib, the folders it put into site-packages)."""
    rows = []
    python = layout / "python"
    for package in torch["packages"]:
        files = [f"python/{n}" for n in package["dlls"] if (python / n).is_file()]
        tops = sorted({"/".join(n.split("/")[:3]) for n, owner in torch["placed"].items()
                       if owner == package["name"] and n.startswith("Lib/site-packages/") and n not in package["dlls"]})
        files += [f"python/{t}" for t in tops if (python / t).exists()]
        texts = [(f"{package['file']}: {rel}", text) for rel, text in torch["texts"][package["name"]]]
        rows.append({**package, "texts": texts, "files": files})
    return rows


def _lean():
    """tools/lean_torch.py (the lean wheel's lock: `read_lock`, `against_lock`; loaded by its path)."""
    if "lean_torch" not in sys.modules:
        spec = importlib.util.spec_from_file_location("lean_torch", Path(__file__).resolve().with_name("lean_torch.py"))
        module = importlib.util.module_from_spec(spec)
        sys.modules["lean_torch"] = module
        spec.loader.exec_module(module)
    return sys.modules["lean_torch"]


def lean_wheel(folder: Path | None, torch_version: str, lock_path: Path | None = None) -> dict:
    """The lean torch's wheel in *folder* (the one torch-*.whl there): its file, SHA-256 and what it was built from
    (its dist-info's `LEAN_FACTS`), and how it came - by the lock *lock_path* (tools/lean-torch-lock.json: the wheel
    store-package.yml downloaded from the release it names, which it must be: name, size, SHA-256 and recipe), or from
    the branch's cache (lean-torch.yml's, a ci/torch-... run's) without one. BuildError when there is none, more than
    one, it is not the lock's, or it is not a lean build of torch *torch_version*."""
    import zipfile

    if folder is None:
        raise BuildError("--torch lean needs --lean-wheel DIR: the folder of the wheel tools/lean-torch-lock.json names "
                         "(store-package.yml downloads it) or of the branch's cache (.github/workflows/lean-torch.yml)")
    wheels = sorted(Path(folder).glob("torch-*.whl"))
    if len(wheels) != 1:
        raise BuildError(f"--lean-wheel {folder}: {len(wheels)} torch wheels there, not one (run "
                         ".github/workflows/lean-torch.yml on this branch first)")
    wheel = wheels[0]
    delivered = {"by": "cache"}
    if lock_path is not None:
        lean = _lean()
        try:
            lock = lean.read_lock(lock_path)
            wrong = lean.against_lock(wheel, lock)
        except lean.LeanError as e:
            raise BuildError(str(e)) from e
        if wrong:
            raise BuildError(f"{wheel.name} is not the wheel {Path(lock_path).name} names: " + "; ".join(wrong))
        delivered = {"by": "lock", "release": lock["release"], "run": lock["run"], "url": lock["url"]}
    with zipfile.ZipFile(wheel) as z:
        names = [n for n in z.namelist() if n.endswith(f".dist-info/{LEAN_FACTS}")]
        if len(names) != 1:
            raise BuildError(f"{wheel.name}: no {LEAN_FACTS} in its dist-info: not a wheel tools/lean_torch.py completed")
        built = json.loads(z.read(names[0]).decode("utf-8"))
        metadata = z.read(names[0].rsplit("/", 1)[0] + "/METADATA").decode("utf-8")
    if built.get("torch") != torch_version or not str(built.get("wheel_version", "")).startswith(f"{torch_version}+"):
        raise BuildError(f"{wheel.name}: torch {built.get('wheel_version')}, not a lean build of {torch_version} "
                         "(tools/msix-conda-lock.json's torch_version)")
    return {"route": "lean", "version": torch_version, "wheel_version": built["wheel_version"],
            "requires": torch_requirements(metadata), "wheel_path": str(wheel), "added": list(built.get("added") or []),
            "lean": {"wheel": wheel.name, "wheel_bytes": wheel.stat().st_size, "sha256": native.sha256_of(wheel),
                     "recipe": built.get("recipe"), "revision": built.get("revision"),
                     "openblas": (built.get("openblas") or {}).get("version"),
                     "openmp": " ".join(str((built.get("openmp") or {}).get(k, "")) for k in ("name", "version")),
                     "msvc_toolset": built.get("msvc_toolset"), "tools": built.get("tools"),
                     "switches": built.get("switches"), "summary": built.get("summary"), "delivered": delivered}}


def lean_rows(torch: dict) -> list[dict]:
    """The libraries the lean wheel holds beside torch's own (tools/lean_torch.py's "added": OpenBLAS, LLVM's OpenMP
    runtime and its forwarding file), as `package_licences` lists bundled ones: their paths in the package."""
    return [{"file": f"python/Lib/site-packages/{a['file']}", "what": a["what"], "licence": a["licence"]}
            for a in torch.get("added") or []]


def mkl_marks(site: Path, part: str = "torch") -> dict[str, list[str]]:
    """oneMKL's own strings (`msix_native.MKL_MARKS`) in the program files of site-packages\\*part*: each file that
    holds any, by its path there, with which."""
    out = {}
    for path in native.pe_files(site / part) if (site / part).is_dir() else []:
        said = native.mkl_marks(path)
        if said:
            out[path.relative_to(site).as_posix()] = said
    return out


def prune(python_dir: Path, used: set[str], extra: dict[str, str] | None = None) -> dict[str, dict[str, int]]:
    """Every file of the package's python folder `pruned` names - and those *extra* names (paths in that folder, with
    /, and why each goes) - deleted, and the folders that held them when that left them empty: per reason, the files
    and bytes. Raises BuildError, deleting nothing, when one of them is in *used* (paths in that folder, with /,
    lowercase: what the program's run touched)."""
    extra = {k.lower(): v for k, v in (extra or {}).items()}
    doomed = []
    for path in sorted(python_dir.rglob("*")):
        if path.is_file():
            rel = path.relative_to(python_dir).as_posix()
            why = pruned(rel) or extra.get(rel.lower())
            if why:
                doomed.append((path, rel, why))
    clash = [rel for _path, rel, _why in doomed if rel.lower() in used]
    if clash:
        raise BuildError("a file to be left out is used by the program's run: " + ", ".join(clash[:20]))
    out: dict[str, dict[str, int]] = {}
    for path, _rel, why in doomed:
        entry = out.setdefault(why, {"files": 0, "bytes": 0})
        entry["files"] += 1
        entry["bytes"] += path.stat().st_size
        path.unlink()
    emptied = {path.parent for path, _rel, _why in doomed}
    for folder in sorted(emptied, key=lambda p: len(p.parts), reverse=True):
        while folder != python_dir and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
            folder = folder.parent
    return out


# What the program's run touches, run by the package's Python (python folder, app folder, output): every taslation
# module imported (but __main__), every module the program's files name in an import (function-level ones too: from
# their syntax trees), the libraries other libraries import at run time (numpy.testing, torch.testing, torch._dynamo,
# networkx and its atlas, transformers' lazy names), and a small exercise of torch, numpy (its BLAS), OpenCV, Pillow
# and Tcl (no window); torch's with MKL's BLAS, LAPACK and FFT on several threads, so that what MKL loads at run time
# (its threading layer, the processor's kernels) is loaded. Every file opened or loaded under the python folder is
# noted (an audit hook: "open", "ctypes.dlopen"; the modules' files; the DLLs the process holds at the end). Its JSON:
# imported, failed, exercised, used (paths in the python folder, lowercase), pillow (its optional GPL/LGPL parts:
# whether this build has them), census (`msix_native.CENSUS`: the OpenMP runtimes and MKL's libraries it holds).
EXERCISE = r'''
import ast, importlib, json, os, sys, traceback
python_dir = os.path.normcase(os.path.abspath(sys.argv[1]))
app = os.path.abspath(sys.argv[2])
out = sys.argv[3]
used = set()

def note(path):
    try:
        p = os.path.normcase(os.path.abspath(os.fsdecode(path)))
        if not p.startswith(python_dir + os.sep):
            return
        parts = p[len(python_dir) + 1:].replace(os.sep, "/").split("/")
        if "__pycache__" in parts:  # a module's cache stands for its source
            i = parts.index("__pycache__")
            parts = parts[:i] + [parts[-1].split(".")[0] + ".py"]
        used.add("/".join(parts).lower())
    except Exception:
        pass

def hook(event, args):
    if event in ("open", "ctypes.dlopen") and args and isinstance(args[0], (str, bytes, os.PathLike)):
        note(args[0])

sys.addaudithook(hook)
imported, failed, exercised = [], {}, {}

def attempt(name, action):
    try:
        action()
        imported.append(name)
    except BaseException as e:  # (SystemExit too: a module that refuses this system)
        failed[name] = f"{type(e).__name__}: {e}"[:300]

modules = []
for folder, dirs, files in os.walk(os.path.join(app, "taslation")):
    dirs[:] = sorted(d for d in dirs if d != "__pycache__")
    for f in sorted(files):
        if f.endswith(".py") and f != "__main__.py":
            rel = os.path.relpath(os.path.join(folder, f), app)[:-3].replace(os.sep, ".")
            modules.append(rel[:-9] if rel.endswith(".__init__") else rel)
for name in modules:
    attempt(name, lambda name=name: importlib.import_module(name))
named = set()
sources = [os.path.join(app, "setup_models.py")] + [os.path.join(app, *m.split(".")) + ".py" for m in modules]
for source in sources:
    path = source if os.path.isfile(source) else source[:-3] + os.sep + "__init__.py"
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (OSError, SyntaxError):
        continue
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            named.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            named.add(node.module)
            named.update(f"{node.module}:{a.name}" for a in node.names if a.name != "*")
extra = ["numpy.testing", "torch.testing", "torch._dynamo", "torch.fx", "networkx", "networkx.generators.atlas",
         "sympy", "transformers", "tokenizers", "safetensors.torch", "huggingface_hub", "PIL.ImageFont", "PIL.ImageTk",
         "cv2", "tkinter.ttk", "transformers:AutoConfig", "transformers:PreTrainedModel"]
for entry in sorted(named | set(extra)):
    if entry.split(".")[0].split(":")[0] == "taslation":
        continue
    module, _, attr = entry.partition(":")
    def load(module=module, attr=attr):
        m = importlib.import_module(module)
        if attr:
            try:
                importlib.import_module(f"{module}.{attr}")
            except ImportError:
                getattr(m, attr)
    attempt(entry, load)

def run(name, action):
    try:
        action()
        exercised[name] = "ok"
    except BaseException as e:
        exercised[name] = f"{type(e).__name__}: {e}"[:300]

def use_torch():
    import torch
    a = torch.ones(4, 4)
    assert float((a @ a).sum()) == 64.0
    torch.nn.functional.conv2d(torch.ones(1, 1, 8, 8), torch.ones(1, 1, 3, 3))
    b = torch.rand(512, 512, generator=torch.Generator().manual_seed(0))
    c = b @ b.T + 512 * torch.eye(512)
    assert torch.allclose(c @ (torch.eye(512) / 512), c / 512, atol=1e-4)
    if torch._C.has_lapack:  # (the lean torch is built without LAPACK: nothing TASlation runs calls it)
        assert torch.allclose(torch.linalg.inv(c) @ c, torch.eye(512), atol=1e-3)
    assert torch.fft.rfft(torch.ones(4096)).abs()[0] > 4095
def use_numpy():
    import numpy as np
    x = np.arange(16, dtype=np.float64).reshape(4, 4) + np.eye(4) * 10
    np.linalg.inv(x) @ x
def use_cv2():
    import cv2, numpy as np
    ok, png = cv2.imencode(".png", np.zeros((8, 8, 3), np.uint8))
    assert ok and cv2.imdecode(png, cv2.IMREAD_UNCHANGED).shape == (8, 8, 3)
    cv2.resize(np.zeros((8, 8), np.uint8), (4, 4), interpolation=cv2.INTER_AREA)
def use_pillow():
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGB", (32, 32))
    ImageDraw.Draw(image).text((0, 0), "a", font=ImageFont.load_default())
def use_tcl():
    import tkinter
    tkinter.Tcl().eval("info patchlevel")
for name, action in (("torch", use_torch), ("numpy", use_numpy), ("cv2", use_cv2), ("pillow", use_pillow),
                     ("tcl", use_tcl)):
    run(name, action)
pillow = {}
try:
    from PIL import features
    for part in ("libimagequant", "fribidi", "raqm"):
        pillow[part] = bool(features.check_feature(part))
except Exception as e:
    pillow["error"] = repr(e)
for module in list(sys.modules.values()):
    f = getattr(module, "__file__", None)
    if f:
        note(f)
if sys.platform == "win32":  # the DLLs this process holds, loaded by native code too
    import ctypes
    from ctypes import wintypes
    psapi, kernel = ctypes.WinDLL("psapi"), ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.EnumProcessModules.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.HMODULE), wintypes.DWORD,
                                         ctypes.POINTER(wintypes.DWORD)]
    psapi.GetModuleFileNameExW.argtypes = [wintypes.HANDLE, wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD]
    handles = (wintypes.HMODULE * 4096)()
    needed = wintypes.DWORD()
    process = kernel.GetCurrentProcess()
    if psapi.EnumProcessModules(process, handles, ctypes.sizeof(handles), ctypes.byref(needed)):
        for h in handles[: min(4096, needed.value // ctypes.sizeof(wintypes.HMODULE))]:
            buffer = ctypes.create_unicode_buffer(1024)
            if h and psapi.GetModuleFileNameExW(process, h, buffer, 1024):
                note(buffer.value)
''' + native.CENSUS + r'''
held = {}
if sys.platform == "win32":
    try:
        held = census()
        held.pop("modules", None)
    except Exception as e:
        held = {"error": repr(e)}
with open(out, "w", encoding="utf-8") as f:
    json.dump({"imported": sorted(imported), "failed": failed, "exercised": exercised, "used": sorted(used),
               "pillow": pillow, "census": held}, f, indent=1)
sys.stdout.flush()
os._exit(0)  # (no module's exit handlers: a thread one of them started does not hold the build)
'''


def scratch_env(scratch: Path, **more: str) -> dict[str, str]:
    """The environment of the build's runs of the package's Python: TASlation's state and models folders in the
    scratch folder (never the user's)."""
    return {**os.environ, "TASLATION_STATE_DIR": str(scratch / "state"), "TASLATION_MODELS_DIR": str(scratch / "models"),
            **more}


def exercise(py: Path, layout: Path, scratch: Path, label: str) -> dict:
    """`EXERCISE` run by the package's Python: its result."""
    out = scratch / f"exercise-{label}.json"
    script = scratch / "exercise.py"
    script.write_text(EXERCISE, "utf-8")
    run([py, script, layout / "python", layout / "app", out], f"the program's run ({label}) failed", cwd=scratch,
        timeout=1800, env=scratch_env(scratch))
    seen = json.loads(out.read_text("utf-8"))
    print(f"{label}: {len(seen['imported'])} imported, {len(seen['failed'])} not importable here, "
          f"{len(seen['used'])} files of the python folder touched; exercised: {seen['exercised']}")
    return seen


def compare_runs(before: dict, after: dict) -> list[str]:
    """What the run after the pruning lost against the run before it."""
    lost = [f"import {name}" for name in before["imported"] if name not in set(after["imported"])]
    lost += [f"{name}: {after['exercised'].get(name)}" for name, said in before["exercised"].items()
             if said == "ok" and after["exercised"].get(name) != "ok"]
    return lost


# ------------------------------------------------------------------------------------------------- native libraries
CONDA_VC_RUNTIME = "14.44.35211"  # the Visual C++ runtime conda-forge's packages ask for (vc14_runtime >=)


def version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", text or "")[:4])


def conda_left_out(layout: Path, torch: dict) -> dict[str, dict]:
    """conda-forge's DLLs that nothing loads (`msix_native.native_left_out`: never MKL's, never torch's) deleted from
    the package's python folder, before any run (torch loads every DLL in torch\\lib, needed or not): each one's path
    in that folder, with /, its bytes and why it went."""
    python = layout / "python"
    found = native.native_left_out(native.read_native(layout), torch["placed"])
    out = {}
    for rel, why in sorted(found.items()):
        path = layout / rel
        out[rel.split("/", 1)[1]] = {"bytes": path.stat().st_size, "why": why}
        path.unlink()
    for folder in {(layout / rel).parent for rel in found}:
        if folder != python and folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    return out


def native_checks(layout: Path, census: dict, strict: bool, says=None) -> tuple[list[str], dict]:
    """The python folder's program files read (`msix_native`): (the problems, the facts). Problems: a file of Intel's
    OpenMP runtime, an import of the `_vcomp_` functions nothing in it provides (`openmp_problems`), a DLL imported
    that is neither in it nor Windows' (`import_problems`; but those `msix_native.UNMET_BY_DESIGN` names, by file and
    DLL), a run (*census*, `EXERCISE`'s) that loaded one of the files whose import is met by nothing, and a run that
    held other than one OpenMP runtime. *strict* (conda-forge's torch): they stop the build; else (PyPI's) they are
    facts alone. The facts: the OpenMP files and what each says of itself, the runtimes the run held, MKL's libraries
    it loaded, the imports met by nothing and why, the Visual C++ runtime's DLLs imported - held in the package or
    not, Windows' version of each -, the newest build tools that linked a file importing them (the python folder's
    and app\\engine's: `msix_native.toolsets`), and python.org's vcruntime140.dll against what conda-forge asks."""
    found = native.read_native(layout, says=says or native.file_says)
    openmp = native.openmp_problems(found)
    imports, vc, unmet = native.import_problems(found, native.system_has)
    runtimes = list(census.get("openmp") or [])
    problems = [*openmp, *imports]
    loaded = {str(m).replace("/", "\\").rsplit("\\", 1)[-1].lower() for m in census.get("modules") or []}
    for entry in unmet:
        if PurePosixPath(entry["file"]).name.lower() in loaded:
            problems.append(f"{entry['file']} was loaded in the program's run, but its import of {entry['imports']} "
                            "is met by nothing in the package")
    if "error" in census:
        problems.append(f"the run could not count the OpenMP runtimes it held: {census['error']}")
    elif len(runtimes) != 1:
        problems.append(f"the program's run held {len(runtimes)} OpenMP runtimes, not one: "
                        + (", ".join(r["path"] for r in runtimes) or "none"))
    files = {}
    for rel, told in sorted(found.says.items()):
        name = PurePosixPath(rel).name.lower()
        if name in native.OPENMP_NAMES or name.startswith("libomp") or name.startswith("vcomp"):
            info = found.info[rel]
            files[rel] = {"says": native.describe(told), "whose": native.openmp_maker(found, rel) or "not said",
                          "forwards_to": sorted({native.forward_module(f) for f in info.forwards.values()})}
    system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    vc_facts = {}
    for dll, importers in sorted(vc.items()):
        held = [native.resolve(found, rel, dll) for rel in importers]
        windows = (native.file_says(system / dll).get("version") or "?") if (system / dll).is_file() else "not there"
        vc_facts[dll] = {"importers": len(importers), "first": importers[:3],
                         "in_package": sorted({h for h in held if h}), "windows": windows}
    engine = native.read_native(layout, "app/engine", says=lambda path: {}) if (layout / "app" / "engine").is_dir() \
        else native.Native({}, {})
    _engine_problems, engine_vc, _engine_unmet = native.import_problems(engine, native.system_has)
    for dll, importers in sorted(engine_vc.items()):  # (llama.cpp's: started by the program, in the package too)
        entry = vc_facts.setdefault(dll, {"importers": 0, "first": [], "in_package": [],
                                          "windows": (native.file_says(system / dll).get("version") or "?")
                                          if (system / dll).is_file() else "not there"})
        entry["importers"] += len(importers)
        entry["first"] = (entry["first"] + importers)[:3]
    every = native.Native({**found.info, **engine.info}, {})
    merged = {dll: [*vc.get(dll, []), *engine_vc.get(dll, [])] for dll in {*vc, *engine_vc}}
    ours = layout / "python" / "vcruntime140.dll"
    version = (native.file_says(ours).get("version") or "?") if ours.is_file() else "not there"
    facts = {"openmp_problems": openmp, "import_problems": imports, "unmet_by_design": unmet,
             "openmp_files": files, "openmp_runtimes_held": runtimes, "mkl_loaded": census.get("mkl") or [],
             "vc_runtime_held": census.get("vc_runtime") or [], "vc_runtime": vc_facts,
             "vc_toolsets": native.toolsets(every, merged),
             "python_vcruntime140": {"version": version, "conda_forge_asks": f">= {CONDA_VC_RUNTIME}",
                                     "meets": version_tuple(version) >= version_tuple(CONDA_VC_RUNTIME)}}
    return (problems if strict else []), {**facts, "problems": problems}


def mkl_sizes(layout: Path, torch: dict) -> dict:
    """MKL's DLLs in the package with their bytes - every one conda-forge's mkl has (`missing`: those that are not,
    which the build does not let pass) - and the bytes each conda package holds in the package once pruned (not
    counting the byte-compiled files the build adds)."""
    python = layout / "python"
    dlls = [n for n, package in torch["placed"].items() if package == "mkl" and n.lower().endswith(".dll")]
    kept = {n: (python / n).stat().st_size for n in dlls if (python / n).is_file()}
    held = {}
    for package in torch["packages"]:
        held[package["name"]] = sum((python / n).stat().st_size for n, owner in torch["placed"].items()
                                    if owner == package["name"] and (python / n).is_file())
    return {"kept": dict(sorted(kept.items())), "kept_bytes": sum(kept.values()), "dlls_in_mkl": len(dlls),
            "missing": sorted(n for n in dlls if n not in kept), "held_by_package": held}


def torch_facts(torch: dict) -> dict:
    """build.json's account of where torch came from (no licence text, no list of every file)."""
    out = {k: v for k, v in torch.items() if k not in ("placed", "texts")}
    if "placed" in torch:
        out["dlls"] = sorted(n for n in torch["placed"] if n.lower().endswith(".dll"))
    return out


VERIFY = r"""
import json, sys
from pathlib import Path
layout = Path(sys.argv[1]).resolve()
import tkinter, numpy, cv2, PIL, transformers, torch, taslation
from taslation.packaged import packaged
from taslation.i18n import UI_LANGUAGES
facts = {"python": sys.version.split()[0], "executable": sys.executable, "torch": torch.__version__,
         "torch_cuda": torch.version.cuda, "torch_file": torch.__file__, "taslation_file": taslation.__file__,
         "torch_mkl": torch.backends.mkl.is_available(), "torch_openmp": torch.backends.openmp.is_available(),
         "torch_lapack": bool(torch._C.has_lapack),
         "torch_threads": torch.get_num_threads(), "torch_parallel": torch.__config__.parallel_info().splitlines(),
         "taslation": taslation.__version__, "packaged": packaged(), "tk": tkinter.TkVersion,
         "ui_languages": list(UI_LANGUAGES), "isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
         "site_imported": "site" in sys.modules, "path": sys.path}
if sys.platform == "win32":
    import windows_capture
    facts["windows_capture"] = windows_capture.__file__
print(json.dumps(facts, indent=1))
inside = lambda p: Path(p).resolve().is_relative_to(layout)
problems = [k for k in ("executable", "torch_file", "taslation_file") if not inside(facts[k])]
problems += [f"path {p}" for p in sys.path if not inside(p)]
if facts["torch_cuda"] is not None:
    problems.append("torch is a CUDA build")
if not facts["packaged"]:
    problems.append("taslation does not see the marker")
if not Path(facts["taslation_file"]).resolve().is_relative_to(layout / "app"):
    problems.append("taslation is not the package's app folder's")
if not facts["isolated"] or facts["site_imported"]:
    problems.append("the Python is not isolated (its ._pth file)")
if problems:
    sys.exit("not as it should be: " + ", ".join(problems))
"""

LOGOS_CODE = r"""
import json, sys
from pathlib import Path
from PIL import Image
icons, tools, out, wanted = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), json.loads(sys.argv[4])
sys.path.insert(0, str(tools))
from make_icon import draw_icon
out.mkdir(parents=True, exist_ok=True)
drawn, made = {}, {}
for name, size in sorted(wanted.items()):
    if size not in drawn:
        there = icons / f"taslation-{size}.png"
        drawn[size] = Image.open(there).convert("RGBA") if there.is_file() else draw_icon(size)
        if drawn[size].size != (size, size):
            sys.exit(f"{there}: not {size} x {size}")
    drawn[size].save(out / name, optimize=True)
    made[name] = (out / name).stat().st_size
print(json.dumps(made))
"""


def strip_packaging(config: Path) -> None:
    """makepri's config without its <packaging> element: one resources.pri with every variant, no resource packs."""
    tree = ET.parse(config)
    root = tree.getroot()
    for parent in list(root.iter()):
        for child in list(parent):
            if child.tag.rsplit("}", 1)[-1] == "packaging":
                parent.remove(child)
    tree.write(config, encoding="utf-8", xml_declaration=True)


def make_pri(makepri: Path, layout: Path, out: Path, manifest_path: Path, name: str) -> dict:
    """resources.pri in the layout: makepri's index of Assets\\ (copied alone into a folder of its own, so the rest of
    the layout is not indexed), its map named after the package (from *manifest_path*). Facts of it from its dump."""
    staging, made = out / "pri", out / "pri-made"
    for folder in (staging, made):
        if folder.exists():
            shutil.rmtree(folder)
    shutil.copytree(layout / "Assets", staging / "Assets")
    made.mkdir()
    config = out / "priconfig.xml"
    run([makepri, "createconfig", "/cf", config, "/dq", "lang-en-US", "/pv", "10.0.0", "/o"],
        "makepri could not make its config")
    strip_packaging(config)
    run([makepri, "new", "/pr", staging, "/cf", config, "/mn", manifest_path, "/of", made / "resources.pri", "/o"],
        "makepri could not index the logos")
    extra = sorted(p.name for p in made.iterdir() if p.name != "resources.pri")
    dump = out / "resources-dump.xml"
    run([makepri, "dump", "/if", made / "resources.pri", "/of", dump, "/o"], "makepri could not read it back")
    root = ET.parse(dump).getroot()
    maps = [el.attrib.get("name", "") for el in root.iter() if el.tag == "ResourceMap"]
    resources = {}
    for el in root.iter():
        if el.tag == "NamedResource":
            resources[el.attrib.get("name", "")] = sum(1 for c in el.iter() if c.tag == "Candidate")
    facts = {"made": True, "map": maps[0] if maps else "", "resources": resources, "extra_files": extra}
    problems = []
    if facts["map"] != name:
        problems.append(f"its map is {facts['map']!r}, not the package's name {name!r}")
    for logo in LOGOS:
        if not any(n.replace("\\", "/").split("/")[-1] == logo and count for n, count in resources.items()):
            problems.append(f"no variant of {logo}")
    if extra:
        problems.append(f"makepri also made {', '.join(extra)} (left out)")
    facts["said"] = "; ".join(problems) or (f"{sum(resources.values())} variants of {len(resources)} logos, its map "
                                             f"{facts['map']}")
    facts["ok"] = not problems
    shutil.copy2(made / "resources.pri", layout / "resources.pri")  # (read back first: a failure leaves none)
    return facts


def plain_logos(layout: Path) -> None:
    """Assets\\ without resources.pri: each logo the manifest names under its own name (its 100 % variant), the
    variants removed (nothing would find them)."""
    assets = layout / "Assets"
    for name in LOGOS:
        shutil.copy2(assets / name.replace(".png", ".scale-100.png"), assets / name)
    for path in assets.glob("*.png"):
        if path.name not in LOGOS:
            path.unlink()
    (layout / "resources.pri").unlink(missing_ok=True)


def build(out: Path, makeappx: str | None = None, pack: bool = True, identity: Identity = PLACEHOLDER,
          makepri: str | None = None, torch_route: str = "conda", conda_cache: Path | None = None,
          lean_wheel_dir: Path | None = None, lean_lock: Path | None = None,
          engine_zip: Path | None = None) -> dict:
    meta = project()
    version = meta["version"]
    print(f"TASlation {version}: the package {identity.name} {package_version(version)}, publisher "
          f"{identity.publisher}{' (the trial placeholders)' if identity.placeholder else ''}; torch from "
          f"{ROUTE_NAMES.get(torch_route, torch_route)}")
    if torch_route not in TORCH_ROUTES:
        raise BuildError(f"--torch {torch_route}: one of {', '.join(TORCH_ROUTES)}")
    # the engine's build of TASlation's first: a pin with placeholders stops the build before anything is downloaded
    pin_source = Path(PIN_SOURCE).read_text("utf-8")
    try:
        engine_build = package_build(json.loads(pin_source))
    except ValueError as e:
        raise BuildError(f"{PIN_FILE}: {e}") from e
    if engine_zip is not None:
        engine_zip = Path(engine_zip).resolve()
        wrong = zip_problem(engine_zip, engine_build)
        if wrong:
            raise BuildError(f"--engine-zip is not the ZIP {PIN_FILE}'s {PIN_BUILDS}.{PACKAGE_BUILD} names: {wrong}")
    print(f"The engine: llama.cpp {json.loads(pin_source).get('tag')} ({PACKAGE_ENGINE}) with TASlation's "
          f"{PACKAGE_DLL} ({engine_build['file']}, SHA-256 {engine_build['sha256']}; the DLL's {engine_build['dll_sha256']})"
          f", {'from ' + str(engine_zip) if engine_zip else 'downloaded from ' + engine_build['url']}")
    lock = native.read_lock()
    strict = torch_route in ("conda", "lean")  # (PyPI's torch: its findings are facts alone)
    lean = lean_wheel(lean_wheel_dir, lock["torch_version"], lean_lock) if torch_route == "lean" else None
    out = out.resolve()
    if out.is_relative_to(ROOT):
        raise BuildError(f"--out {out} is inside the checkout: give a folder outside it")
    cache = (conda_cache or out / "conda").resolve()
    if cache.is_relative_to(ROOT):
        raise BuildError(f"--conda-cache {cache} is inside the checkout: give a folder outside it")
    base = check_host()
    appx = find_sdk_tool("makeappx.exe", makeappx) if pack else None
    pri_tool = find_sdk_tool("makepri.exe", makepri, needed=pack)
    layout = out / "layout"
    scratch = out / "scratch"
    for folder in (layout, scratch):
        if folder.exists():
            shutil.rmtree(folder)
    for name in (*PACKAGE_FILES.values(), *MANIFEST_FILES.values()):
        (out / name).unlink(missing_ok=True)
    scratch.mkdir(parents=True)

    step(f"Python: {base} -> python\\")
    copy_python(base, layout / "python")
    python = layout / "python"
    py = python / "python.exe"

    if torch_route == "conda":
        step(f"torch {lock['torch_version']} from conda-forge (tools/msix-conda-lock.json): site-packages, MKL's "
             "DLLs beside python.exe, the others' in torch\\lib")
        torch = conda_torch(python, scratch, cache, lock)
        step("The requirements (pyproject.toml) and torch's own, by pip, conda-forge's torch kept")
        # torch's own (its METADATA's) and those conda-forge's pytorch names (the lock's python_requirements)
        torch["requires"] += [r for r in lock.get("python_requirements") or [] if r not in torch["requires"]]
        print("torch's own requirements: " + ", ".join(torch["requires"]))
        torch["pip_installed"] = install_requirements(py, list(meta["dependencies"]), "conda",
                                                      torch_deps=torch["requires"], scratch=scratch)
        info = dist_info(python / "Lib" / "site-packages", "torch")
        installer = (info / "INSTALLER").read_text("utf-8").strip() if info and (info / "INSTALLER").is_file() else ""
        if info is None or info.name != f"torch-{lock['torch_version']}.dist-info" or installer != torch["installer"]:
            raise BuildError(f"pip replaced conda-forge's torch: {info.name if info else 'no torch'} installed by "
                             f"{installer or '?'}")
    elif torch_route == "lean":
        torch = lean
        step(f"The lean torch {torch['wheel_version']} ({torch['lean']['wheel']}), then the requirements "
             "(pyproject.toml) and torch's own, by pip, the lean torch kept")
        print("torch's own requirements: " + ", ".join(torch["requires"]))
        torch["pip_installed"] = install_requirements(py, list(meta["dependencies"]), "lean",
                                                      torch_deps=torch["requires"], scratch=scratch,
                                                      torch_wheel=Path(torch.pop("wheel_path")))
        info = dist_info(python / "Lib" / "site-packages", "torch")
        if info is None or not (info / LEAN_FACTS).is_file():
            raise BuildError(f"pip replaced the lean torch: {info.name if info else 'no torch'} has no {LEAN_FACTS}")
    else:
        step(f"The requirements (pyproject.toml), torch's CPU build {lock['torch_version']} first, from PyPI")
        install_requirements(py, list(meta["dependencies"]), "pypi", lock["torch_version"])
        torch = {"route": "pypi", "version": lock["torch_version"], "index": TORCH_INDEX}
    consistent, said = pip_check(py)
    torch["pip_check"] = said
    print(f"pip check: {said}")
    if not consistent:
        if strict:
            raise BuildError(f"pip check: the installed set is not consistent: {said}")
        print(f"::warning title=MSIX build::pip check: {said}")
    run([py, "-I", "-m", "pip", "uninstall", "-y", "--disable-pip-version-check", "pip"], "pip could not be removed")
    if (python / "Scripts").exists():
        shutil.rmtree(python / "Scripts")  # (pip's and the packages' launchers: they name this build's path)
    site = python / "Lib" / "site-packages"

    step("The program -> app\\")
    names = app_files(repo_files())
    if "taslation/__main__.py" not in names or "setup_models.py" not in names:
        raise BuildError("the checkout's file list has no taslation/__main__.py or setup_models.py")
    for name in names:
        dest = layout / "app" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, dest)
    (layout / "app" / MARKER).write_text(MARKER_TEXT, "utf-8")
    pin_text, left_out = package_pin(pin_source)
    (layout / "app" / PIN_FILE).write_text(pin_text, "utf-8", newline="\n")
    print(f"{len(names)} files, the marker {MARKER}; {PIN_FILE} with {PIN_BUILDS}.{PACKAGE_BUILD} alone "
          f"(left out: {', '.join(left_out) or 'none'})")

    step("The package's Python, isolated: its ._pth file")
    pth = python / pth_name(python)
    pth.write_text("\n".join(PTH_LINES) + "\n", "utf-8")
    unread = [p.name for p in site.glob("*.pth") if p.name not in KNOWN_PTH]
    if unread:
        raise BuildError(f"site-packages has .pth files the isolated Python would not read: {', '.join(unread)}")
    print(f"{pth.name}: {', '.join(PTH_LINES)} (no site: site-packages' {', '.join(KNOWN_PTH)} is not read)")

    if torch_route == "conda":
        step("conda-forge's DLLs nothing loads, left out (read from their headers; MKL whole, torch's own whole)")
        torch["left_out"] = conda_left_out(layout, torch)
        for rel, entry in torch["left_out"].items():
            print(f"  python/{rel} ({mb(entry['bytes'])}): {entry['why']}")

    step("torch imports in the package's Python")
    r = subprocess.run([str(py), "-c", "import torch; print(torch.__version__, torch.__file__)"], cwd=scratch,
                       capture_output=True, text=True, env=scratch_env(scratch))
    print((r.stdout + r.stderr).strip()[-2000:])
    if r.returncode != 0:
        _problems, seen_native = native_checks(layout, {}, strict=False)
        missing = seen_native["import_problems"] + seen_native["openmp_problems"]
        raise BuildError("torch does not import in the package's Python: "
                         + (r.stderr.strip().splitlines() or ["(nothing said)"])[-1]
                         + ("; what the python folder's files import that is not there: " + "; ".join(missing[:20])
                            if missing else "; every DLL its files import is there or Windows'"))

    step(f"The translation program: setup_models.py --engine {PACKAGE_ENGINE} --engine-build {PACKAGE_BUILD}, in "
         f"app\\ (llama.cpp's release with TASlation's {PACKAGE_DLL}, both checked against the pin)")
    if engine_zip is not None:  # (where setup_models.py takes a whole download up: it checks it against the pin again)
        downloads = layout / "app" / ENGINE_DOWNLOADS
        downloads.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(engine_zip, downloads / engine_build["file"])
    run([py, "-u", layout / "app" / "setup_models.py", "--engine", PACKAGE_ENGINE, "--engine-build", PACKAGE_BUILD],
        f"setup_models.py --engine {PACKAGE_ENGINE} --engine-build {PACKAGE_BUILD} failed", env=scratch_env(scratch),
        cwd=scratch)
    shutil.rmtree(layout / "app" / ENGINE_DOWNLOADS, ignore_errors=True)
    wrong = engine_problems(layout, pin_source)
    if wrong:
        raise BuildError("the translation program: " + "; ".join(wrong))
    engine_facts = {"tag": json.loads(pin_source).get("tag"), "variant": PACKAGE_ENGINE, "build": PACKAGE_BUILD,
                    "zip": engine_build["file"], "zip_sha256": engine_build["sha256"],
                    "dll_sha256": engine_build["dll_sha256"],
                    "zip_from": str(engine_zip) if engine_zip else engine_build["url"]}

    step("What nothing runs, left out: the program's run before, the pruning, the same run after")
    before = exercise(py, layout, scratch, "before")
    if before["exercised"].get("torch") != "ok":
        raise BuildError(f"torch's exercise failed before anything was left out: {before['exercised'].get('torch')}")
    left_out = prune(python, set(before["used"]))
    for entry in (torch.get("left_out") or {}).values():  # (conda-forge's DLLs, left out before the runs)
        counted = left_out.setdefault(entry["why"], {"files": 0, "bytes": 0})
        counted["files"] += 1
        counted["bytes"] += entry["bytes"]
    for why, n in left_out.items():
        print(f"  {why}: {n['files']} files, {mb(n['bytes'])}")
    print(f"  in all {mb(sum(n['bytes'] for n in left_out.values()))} (and the byte-compiled files of the .py among "
          "them, which are not made)")
    after = exercise(py, layout, scratch, "after")
    lost = compare_runs(before, after)
    if lost:
        raise BuildError("the program's run lost, after the pruning: " + ", ".join(lost[:20]))

    step("The native libraries: no file of Intel's OpenMP, every import there, one OpenMP runtime in the run")
    problems, torch["native"] = native_checks(layout, after.get("census") or {}, strict=strict)
    if torch_route == "conda":
        torch["mkl"] = mkl_sizes(layout, torch)
        print(f"  MKL: {len(torch['mkl']['kept'])} of its {torch['mkl']['dlls_in_mkl']} DLLs, "
              f"{mb(torch['mkl']['kept_bytes'])}")
        if torch["mkl"]["missing"]:
            problems.append("MKL goes whole, but these of its DLLs are not in the package: "
                            + ", ".join(torch["mkl"]["missing"]))
    torch["mkl_marks"] = mkl_marks(site)
    if torch_route == "lean":
        problems += [f"{rel} holds oneMKL's own strings: {', '.join(said)}" for rel, said in torch["mkl_marks"].items()]
        problems += [f"the program's run loaded {name}" for name in torch["native"].get("mkl_loaded") or []]
    for key in ("openmp_files", "openmp_runtimes_held", "mkl_loaded", "unmet_by_design", "vc_runtime", "vc_toolsets",
                "python_vcruntime140"):
        print(f"  {key}: {json.dumps(torch['native'][key])}")
    print(f"  oneMKL's own strings in torch's files: {json.dumps(torch['mkl_marks']) if torch['mkl_marks'] else 'none'}")
    for line in torch["native"]["problems"]:
        print(f"  {'problem' if strict else 'fact (PyPI torch)'}: {line}")
    if problems:
        raise BuildError("the native libraries are not as they should be: " + "; ".join(problems))
    pillow_gpl = [part for part in ("libimagequant", "fribidi") if after["pillow"].get(part)]

    step("Byte-compiled (unchecked-hash)")
    compile_all = [py, "-I", "-m", "compileall", "-q", "-f", "-j", "0", "--invalidation-mode", "unchecked-hash"]
    run([*compile_all, layout / "app"], "the program's files did not all compile", cwd=scratch)
    lib = subprocess.run([str(c) for c in (*compile_all, python / "Lib")], cwd=scratch)
    if lib.returncode != 0:  # (a file that does not compile is not imported either: nothing waits for its cache)
        print("::warning title=MSIX build::some files of the Python library or the packages did not compile "
              "(above); they have no cache in the package")

    step("The manifests (both forms), the logos and resources.pri")
    manifests = {form: manifest(version, identity, form) for form in FORMS}
    for form, text in manifests.items():
        (out / MANIFEST_FILES[form]).write_text(text, "utf-8")
    (layout / "AppxManifest.xml").write_text(manifests["store"], "utf-8")
    wanted = logo_files()
    r = subprocess.run([str(py), "-c", LOGOS_CODE, str(ROOT / LOGO_ICONS), str(ROOT / "tools"), str(layout / "Assets"),
                        json.dumps(wanted)], cwd=scratch, capture_output=True, text=True)
    if r.returncode != 0:
        raise BuildError(f"the logos could not be drawn: {r.stderr.strip()[-500:]}")
    logos = json.loads(r.stdout)
    print(f"{len(logos)} logo files, the largest {max(logos.values())} bytes")
    pri = {"made": False, "ok": False, "said": "no makepri.exe here"}
    if pri_tool is not None:
        try:
            pri = make_pri(pri_tool, layout, out, out / MANIFEST_FILES["store"], identity.name)
        except (BuildError, OSError, ET.ParseError) as e:
            pri = {"made": False, "ok": False, "said": f"makepri failed: {str(e).splitlines()[0]}"}
    if not pri["made"]:  # (the manifest's names themselves, at 100 %: no variant Windows could not find)
        plain_logos(layout)
        pri["said"] += "; the logos without their variants"
    print(f"resources.pri: {pri['said']}")
    if not pri["ok"]:
        print(f"::warning title=MSIX build::resources.pri: {pri['said']}")

    step("What the package's Python sees (a hostile PYTHONPATH and working directory beside it)")
    hostile = scratch / "hostile"
    for rel in ("taslation/__init__.py", "torch.py"):
        (hostile / rel).parent.mkdir(parents=True, exist_ok=True)
        (hostile / rel).write_text("raise SystemExit('a module of the hostile PYTHONPATH was imported')\n", "utf-8")
    r = subprocess.run([str(py), "-c", VERIFY, str(layout)], cwd=hostile, capture_output=True, text=True,
                       env=scratch_env(scratch, PYTHONPATH=str(hostile)))
    print(r.stdout + r.stderr)
    if r.returncode != 0:
        raise BuildError("the package's Python does not see what it should (above)")
    seen = json.loads(r.stdout)
    if set(seen["ui_languages"]) != set(PACKAGE_LANGUAGES):
        raise BuildError(f"the window's languages {seen['ui_languages']} are not PACKAGE_LANGUAGES' "
                         f"{list(PACKAGE_LANGUAGES)}: give each its tag in the Store's list")

    step(f"The licences: app\\{LICENCES_FILE}")
    text, licences = package_licences(layout, pinned_engine(), conda_rows(torch, layout) if torch_route == "conda"
                                      else None, lean_rows(torch) if torch_route == "lean" else None)
    (layout / "app" / LICENCES_FILE).write_text(text, "utf-8")
    licences["pillow_gpl_parts"] = pillow_gpl
    if pillow_gpl:
        licences["to_look_at"].append(f"Pillow is built with {', '.join(pillow_gpl)} (GPL-3.0-or-later / "
                                      "LGPL-2.1-or-later)")
    print(f"{licences['components']} components, {licences['texts']} texts, {mb(len(text.encode('utf-8')))}")
    for line in licences["fallbacks"]:
        print(f"  from tools/msix-licences: {line}")
    for line in licences["to_look_at"]:
        print(f"  to look at: {line}")

    step("What is in it")
    problems = check_layout(layout)
    if problems:
        raise BuildError("the package's folder is not as it should be:\n  " + "\n  ".join(problems))
    found = findings(layout)
    for kind, items in found.items():
        if items:
            print(f"::warning title=MSIX build::{kind}: {', '.join(items[:10])}")
    parts = sizes(layout)
    for name, n in parts.items():
        print(f"  {name:<16} {mb(n):>12}")
    rel, length = longest_path(layout)
    print(f"  longest path in it: {length} characters ({rel}); installed about "
          f"{installed_length(version, length, identity)}")
    if installed_length(version, length, identity) >= 260:
        print("::warning title=MSIX build::the longest path, installed, would be 260 characters or more")
    facts = {"version": version, "package_version": package_version(version),
             "identity": {**identity._asdict(), "placeholder": identity.placeholder},
             "languages": list(PACKAGE_LANGUAGES.values()), "sizes": parts,
             "longest_path": {"relative": rel, "length": length,
                              "installed": installed_length(version, length, identity)},
             "files": sum(1 for p in layout.rglob("*") if p.is_file()), "python": seen,
             "left_out": left_out, "left_out_bytes": sum(n["bytes"] for n in left_out.values()),
             "runs": {"imported": len(after["imported"]), "not_importable_here": sorted(after["failed"]),
                      "exercised": after["exercised"], "pillow": after["pillow"]},
             "logos": {"files": len(logos), "largest_bytes": max(logos.values())}, "resources_pri": pri,
             "licences": licences, "findings": found, "torch": torch_facts(torch), "engine": engine_facts,
             "vclibs": {"name": VCLIBS_NAME, "publisher": VCLIBS_PUBLISHER, "min_version": VCLIBS_MIN_VERSION},
             "forms": {form: {"file": PACKAGE_FILES[form], "applications": manifest_applications(manifests[form])}
                       for form in FORMS}}
    if appx is not None:
        for form in ("trial", "store"):  # (the store form last: the layout keeps its manifest)
            step(f"makeappx pack, the {form} form ({appx})")
            (layout / "AppxManifest.xml").write_text(manifests[form], "utf-8")
            package = out / PACKAGE_FILES[form]
            run([appx, "pack", "/d", layout, "/p", package, "/o"], f"makeappx could not make the {form} form")
            facts["forms"][form]["bytes"] = package.stat().st_size
            print(f"{package}: {mb(package.stat().st_size)}")
    shutil.rmtree(scratch, ignore_errors=True)
    for folder in ("pri", "pri-made"):
        shutil.rmtree(out / folder, ignore_errors=True)
    (out / "build.json").write_text(json.dumps(facts, indent=1), "utf-8")
    return facts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TASlation as an MSIX package (a trial): a store form and a trial form")
    ap.add_argument("--out", type=Path, required=True, help="the build's folder, outside the checkout")
    ap.add_argument("--identity", type=Path, help="a JSON file (outside the checkout) with the package's identity: "
                                                  + ", ".join(IDENTITY_KEYS) + " (default: the trial's placeholders)")
    ap.add_argument("--package-name", help="Identity Name (Partner Center's Package/Identity/Name)")
    ap.add_argument("--publisher", help="Identity Publisher, the signing certificate's subject (CN=...)")
    ap.add_argument("--publisher-display-name", help="PublisherDisplayName")
    ap.add_argument("--display-name", help="DisplayName (the reserved name; the Start entry's too)")
    ap.add_argument("--makeappx", help="makeappx.exe (default: the newest Windows SDK's)")
    ap.add_argument("--makepri", help="makepri.exe (default: the newest Windows SDK's)")
    ap.add_argument("--no-pack", action="store_true", help="the folder only, no .msix")
    ap.add_argument("--torch", choices=TORCH_ROUTES, default="conda",
                    help="where torch comes from: conda-forge's packages (tools/msix-conda-lock.json, the default), "
                         "PyPI's CPU wheel, or the lean build's wheel (--lean-wheel)")
    ap.add_argument("--conda-cache", type=Path, help="where the conda packages are kept (default: OUT\\conda)")
    ap.add_argument("--lean-wheel", type=Path, help="with --torch lean, the folder of the lean torch's one wheel "
                                                    "(the lock's, or the branch's cache of lean-torch.yml)")
    ap.add_argument("--lean-lock", type=Path, help="with --torch lean, tools/lean-torch-lock.json: the wheel in "
                                                   "--lean-wheel must be the one it names (size, SHA-256, recipe)")
    ap.add_argument("--engine-zip", type=Path,
                    help="the ZIP of TASlation's ggml-vulkan.dll that engine-pin.json's gpu_builds.vulkan names, got "
                         "another way than from its address (before the release is published: tools/msix_engine.py); "
                         "checked against the pin's size and SHA-256 (default: setup_models.py downloads it)")
    args = ap.parse_args(argv)
    try:
        identity = read_identity(args.identity, name=args.package_name, publisher=args.publisher,
                                 publisher_display_name=args.publisher_display_name, display_name=args.display_name)
        build(args.out, args.makeappx, pack=not args.no_pack, identity=identity, makepri=args.makepri,
              torch_route=args.torch, conda_cache=args.conda_cache, lean_wheel_dir=args.lean_wheel,
              lean_lock=args.lean_lock, engine_zip=args.engine_zip)
    except (BuildError, native.NativeError) as e:
        print(f"::error title=MSIX build::{str(e).splitlines()[0]}")
        print(f"The build stopped: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
