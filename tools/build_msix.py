"""DEVELOPER TOOL, A TRIAL: TASlation as an MSIX package, to learn whether it works as one (docs/DEVELOPMENT.md, "A
trial MSIX package"). Built on a Windows computer with the Windows SDK - the runner of
.github/workflows/store-package.yml - from this checkout:

    python tools/build_msix.py --out DIR [--makeappx PATH] [--no-pack]

Run by a full Python 3.13 x64 with tcl/tk (python.org's, as actions/setup-python puts it on a runner; not a virtual
environment's, nor the embeddable one, which has no tkinter): that Python is copied into the package. The package's
folder, DIR\\layout (made anew):

    AppxManifest.xml   `manifest`: a full-trust desktop program of two entries - TASlation, the Start menu's, which
                       starts python\\pythonw.exe with "-m taslation gui", and the trial's own command,
                       `ALIAS`, which runs python\\python.exe in the package (no Start entry: the workflow's) - under a
                       name that is plainly a trial's (`IDENTITY_NAME`, `PUBLISHER`), version pyproject.toml's A.B.C.0
    Assets\\            the logos (`LOGOS`), drawn from taslation/ui/assets/icons/taslation-512.png
    python\\            that Python without what nothing runs (`python_excluded`); in its site-packages the program's
                       requirements from pyproject.toml, torch in its CPU build (`TORCH_INDEX`), without torch's files
                       for building against it (`site_pruned`), and `PTH_FILE`, which puts app\\ on the path
    app\\               the program (`app_files`): the taslation package, setup_models.py, engine-pin.json,
                       installer-texts.json, the example settings file, README.md and docs/THIRD_PARTY.md (Help >
                       About names them), LICENSE and docs/licenses; the marker `taslation.packaged.MARKER`, by which
                       the program knows it runs from a package; app\\engine, llama.cpp's Vulkan build that
                       engine-pin.json pins, put there by setup_models.py --engine vulkan itself

No CUDA file, no NVIDIA library, no model, no font of setup_models.py's and no install, update or uninstall script is
in it (`check_layout`); every .py is byte-compiled (unchecked-hash: the installed folder is read-only, so no cache
could be written there later, and no file time is relied on). Each step stops the build with exit code 1 and says why
(`BuildError`); the sizes of the parts, the longest path and the .msix's size are printed and kept in DIR\\build.json.
DIR\\TASlation-trial.msix is the package, unsigned: the workflow signs it with a certificate made on the runner.
Downloads: pip's (the requirements, from PyPI and download.pytorch.org) and setup_models.py's (the engine, checked
against its pin)."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath
from xml.sax.saxutils import escape, quoteattr

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from taslation.packaged import MARKER  # noqa: E402  (no third-party import: the runner's bare Python runs this)

TORCH_INDEX = "https://download.pytorch.org/whl/cpu"
IDENTITY_NAME = "TASlation.Trial"  # a placeholder, plainly a trial's: a Store package takes Partner Center's
PUBLISHER = "CN=TASlation trial"  # ... and must be the signing certificate's subject
PUBLISHER_DISPLAY = "TASlation trial"
DISPLAY_NAME = "TASlation (trial package)"
DESCRIPTION = "Self-contained, offline manga translation for books you own. A trial package, not a release."
APP_ID = "TASlation"  # the Start menu's entry: shell:AppsFolder\<family>!TASlation
PYTHON_APP_ID = "TrialPython"  # the trial's command, run in the package by its alias
ALIAS = "taslation-trial-python.exe"
GUI_PARAMETERS = "-m taslation gui"
MIN_VERSION = "10.0.19041.0"  # Windows 10 2004: uap10:Parameters came with it
MAX_VERSION_TESTED = "10.0.26100.0"
PACKAGE_FILE = "TASlation-trial.msix"
PTH_FILE = "taslation-app.pth"
PTH_LINE = "..\\..\\..\\app"  # from python\Lib\site-packages to the package's app folder
MARKER_TEXT = ("Written by tools/build_msix.py: this program folder is that of an installed package (a trial), "
               "read-only; see taslation/packaged.py.\n")
LOGOS = {"StoreLogo.png": 50, "Square44x44Logo.png": 44, "Square150x150Logo.png": 150}
LOGO_SOURCE = "taslation/ui/assets/icons/taslation-512.png"

# The program's files in app\: these from the checkout's root, and every file under these folders
APP_TOP = ("setup_models.py", "engine-pin.json", "installer-texts.json", "taslation.toml.example", "README.md",
           "LICENSE", "docs/THIRD_PARTY.md")
APP_FOLDERS = ("taslation/", "docs/licenses/")
# What the Python install has that nothing in the package runs: top folders, and folders below Lib
PYTHON_TOP_EXCLUDED = ("scripts", "include", "libs", "doc", "tools")
PYTHON_LIB_EXCLUDED = ("lib/test", "lib/idlelib/idle_test", "lib/site-packages")
# torch's files for building against it, never run (C++ headers, CMake files, import libraries)
TORCH_PRUNED = ("torch/include", "torch/share")


class BuildError(Exception):
    """A step failed: the build stops and says this."""


# ------------------------------------------------------------------------------------------------- what goes in
def project(root: Path = ROOT) -> dict:
    return tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]


def package_version(version: str) -> str:
    """pyproject.toml's X.Y.Z as a package's four-part version, X.Y.Z.0."""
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


# ------------------------------------------------------------------------------------------------- the manifest
def manifest(version: str) -> str:
    """The package's AppxManifest.xml for pyproject.toml's *version* (X.Y.Z)."""
    q = quoteattr
    logo44, logo150 = "Assets\\Square44x44Logo.png", "Assets\\Square150x150Logo.png"

    def visual(display: str, listed: bool) -> str:
        entry = "" if listed else ' AppListEntry="none"'
        return (f"      <uap:VisualElements DisplayName={q(display)} Description={q(DESCRIPTION)}\n"
                f'        BackgroundColor="transparent" Square150x150Logo={q(logo150)}\n'
                f"        Square44x44Logo={q(logo44)}{entry} />\n")

    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<!-- A TRIAL package of TASlation, made by tools/build_msix.py (docs/DEVELOPMENT.md): not a release. -->\n"
        "<Package\n"
        '  xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"\n'
        '  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"\n'
        '  xmlns:uap5="http://schemas.microsoft.com/appx/manifest/uap/windows10/5"\n'
        '  xmlns:uap10="http://schemas.microsoft.com/appx/manifest/uap/windows10/10"\n'
        '  xmlns:desktop4="http://schemas.microsoft.com/appx/manifest/desktop/windows10/4"\n'
        '  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"\n'
        '  IgnorableNamespaces="uap uap5 uap10 desktop4 rescap">\n'
        f"  <Identity Name={q(IDENTITY_NAME)} Publisher={q(PUBLISHER)} Version={q(package_version(version))}\n"
        '    ProcessorArchitecture="x64" />\n'
        "  <Properties>\n"
        f"    <DisplayName>{escape(DISPLAY_NAME)}</DisplayName>\n"
        f"    <PublisherDisplayName>{escape(PUBLISHER_DISPLAY)}</PublisherDisplayName>\n"
        f"    <Description>{escape(DESCRIPTION)}</Description>\n"
        "    <Logo>Assets\\StoreLogo.png</Logo>\n"
        "  </Properties>\n"
        "  <Resources>\n"
        '    <Resource Language="en-us" />\n'
        "  </Resources>\n"
        "  <Dependencies>\n"
        f'    <TargetDeviceFamily Name="Windows.Desktop" MinVersion={q(MIN_VERSION)} '
        f"MaxVersionTested={q(MAX_VERSION_TESTED)} />\n"
        "  </Dependencies>\n"
        "  <Capabilities>\n"
        '    <rescap:Capability Name="runFullTrust" />\n'
        "  </Capabilities>\n"
        "  <Applications>\n"
        f'    <Application Id={q(APP_ID)} Executable="python\\pythonw.exe" EntryPoint="Windows.FullTrustApplication"\n'
        f"      uap10:Parameters={q(GUI_PARAMETERS)}>\n"
        + visual("TASlation", True)
        + "    </Application>\n"
        f'    <Application Id={q(PYTHON_APP_ID)} Executable="python\\python.exe" '
        'EntryPoint="Windows.FullTrustApplication"\n'
        '      desktop4:SupportsMultipleInstances="true">\n'
        + visual("TASlation trial Python", False)
        + "      <Extensions>\n"
        '        <uap5:Extension Category="windows.appExecutionAlias" Executable="python\\python.exe"\n'
        '          EntryPoint="Windows.FullTrustApplication">\n'
        '          <uap5:AppExecutionAlias desktop4:Subsystem="console">\n'
        f"            <uap5:ExecutionAlias Alias={q(ALIAS)} />\n"
        "          </uap5:AppExecutionAlias>\n"
        "        </uap5:Extension>\n"
        "      </Extensions>\n"
        "    </Application>\n"
        "  </Applications>\n"
        "</Package>\n")


def manifest_files(text: str) -> list[str]:
    """The files of the package a manifest names (its programs and logos), with /, each once."""
    import xml.etree.ElementTree as ET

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


# ------------------------------------------------------------------------------------------------- checks, sizes
def check_layout(layout: Path) -> list[str]:
    """What is wrong with the package's folder: a file `forbidden` names, a file the manifest names that is not
    there, the marker or the path file missing, the engine not the Vulkan build."""
    problems = []
    for path in sorted(layout.rglob("*")):
        if path.is_file():
            rel = path.relative_to(layout).as_posix()
            why = forbidden(rel)
            if why:
                problems.append(f"{rel}: {why}")
    manifest_path = layout / "AppxManifest.xml"
    if not manifest_path.is_file():
        problems.append("AppxManifest.xml is missing")
    else:
        for rel in manifest_files(manifest_path.read_text("utf-8")):
            if not (layout / rel).is_file():
                problems.append(f"{rel}: named by the manifest, not there")
    if not (layout / "app" / MARKER).is_file():
        problems.append(f"app/{MARKER}: the marker is missing")
    pth = layout / "python" / "Lib" / "site-packages" / PTH_FILE
    if not pth.is_file() or pth.read_text("utf-8").strip() != PTH_LINE:
        problems.append(f"python/Lib/site-packages/{PTH_FILE}: missing or not {PTH_LINE!r}")
    for rel in ("app/engine/llama-server.exe", "app/engine/ggml-vulkan.dll", "app/taslation/__main__.py",
                "app/setup_models.py", "app/engine-pin.json", "python/pythonw.exe", "python/DLLs/_tkinter.pyd"):
        if not (layout / rel).is_file():
            problems.append(f"{rel}: missing")
    return problems


def folder_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) if path.is_dir() else 0


def sizes(layout: Path) -> dict[str, int]:
    """The parts' sizes in bytes (each counted once: python without its site-packages, app without its engine)."""
    site = layout / "python" / "Lib" / "site-packages"
    engine = layout / "app" / "engine"
    out = {"python": folder_bytes(layout / "python") - folder_bytes(site),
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


def installed_length(version: str, relative: int) -> int:
    """About how long the longest path is once installed: C:\\Program Files\\WindowsApps\\<name>_<version>_x64__<13
    characters of the publisher's hash>\\ before it."""
    folder = f"C:\\Program Files\\WindowsApps\\{IDENTITY_NAME}_{package_version(version)}_x64__{'x' * 13}\\"
    return len(folder) + relative


def mb(n: int) -> str:
    return f"{n / 1e6:,.1f} MB"


# ------------------------------------------------------------------------------------------------- the steps
def run(command: list[str], what: str, **kw) -> None:
    print(f"> {' '.join(str(c) for c in command)}", flush=True)
    try:
        r = subprocess.run([str(c) for c in command], **kw)
    except OSError as e:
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
                "Lib/ensurepip/__init__.py"):
        if not (base / rel).is_file():
            raise BuildError(f"{base} has no {rel}: a full python.org Python with tcl/tk is needed")
    if not list((base / "tcl").glob("tcl*/init.tcl")) or not list((base / "tcl").glob("tk*/tk.tcl")):
        raise BuildError(f"{base} has no tcl/tk library folders (tcl\\tcl*, tcl\\tk*)")
    return base


def find_makeappx(given: str | None) -> Path:
    if given:
        path = Path(given)
        if not path.is_file():
            raise BuildError(f"no makeappx.exe at {path}")
        return path
    kits = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Windows Kits" / "10" / "bin"
    found = sorted(kits.glob("10.*/x64/makeappx.exe"),
                   key=lambda p: tuple(int(x) for x in p.parent.parent.name.split(".") if x.isdigit()))
    if not found:
        raise BuildError(f"no makeappx.exe under {kits}: the Windows SDK is needed (or --makeappx)")
    return found[-1]


def copy_python(base: Path, dest: Path) -> None:
    def ignore(folder: str, names: list[str]) -> list[str]:
        rel = Path(folder).relative_to(base)
        return [n for n in names if python_excluded((PurePosixPath(*rel.parts) / n).as_posix())]

    shutil.copytree(base, dest, ignore=ignore)
    (dest / "Lib" / "site-packages").mkdir(parents=True, exist_ok=True)


def install_requirements(py: Path, deps: list[str]) -> None:
    pip = [py, "-I", "-m", "pip", "install", "--no-compile", "--no-warn-script-location", "--disable-pip-version-check",
           "--no-input"]
    run([py, "-I", "-m", "ensurepip", "--default-pip"], "pip could not be put into the copied Python")
    run([*pip, "torch", "--index-url", TORCH_INDEX], "torch's CPU build could not be installed")
    run([*pip, *deps], "the requirements could not be installed")


def prune_site(site: Path) -> int:
    removed = 0
    for path in sorted(site.rglob("*"), reverse=True):
        rel = path.relative_to(site).as_posix()
        if site_pruned(rel) and path.exists():
            removed += folder_bytes(path) if path.is_dir() else path.stat().st_size
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    return removed


VERIFY = r"""
import json, sys
from pathlib import Path
layout = Path(sys.argv[1]).resolve()
import tkinter, numpy, cv2, PIL, transformers, torch, taslation
from taslation.packaged import packaged
facts = {"python": sys.version.split()[0], "executable": sys.executable, "torch": torch.__version__,
         "torch_cuda": torch.version.cuda, "torch_file": torch.__file__, "taslation_file": taslation.__file__,
         "taslation": taslation.__version__, "packaged": packaged(), "tk": tkinter.TkVersion}
if sys.platform == "win32":
    import windows_capture
    facts["windows_capture"] = windows_capture.__file__
print(json.dumps(facts, indent=1))
inside = lambda p: Path(p).resolve().is_relative_to(layout)
problems = [k for k in ("executable", "torch_file", "taslation_file") if not inside(facts[k])]
if facts["torch_cuda"] is not None:
    problems.append("torch is a CUDA build")
if not facts["packaged"]:
    problems.append("taslation does not see the marker")
if not Path(facts["taslation_file"]).resolve().is_relative_to(layout / "app"):
    problems.append("taslation is not the package's app folder's")
if problems:
    sys.exit("not as it should be: " + ", ".join(problems))
"""

LOGOS_CODE = r"""
import json, sys
from pathlib import Path
from PIL import Image
source, out, logos = Path(sys.argv[1]), Path(sys.argv[2]), json.loads(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
image = Image.open(source).convert("RGBA")
for name, size in logos.items():
    image.resize((size, size), Image.LANCZOS).save(out / name)
"""


def build(out: Path, makeappx: str | None = None, pack: bool = True) -> dict:
    meta = project()
    version = meta["version"]
    print(f"TASlation {version}: the trial package {IDENTITY_NAME} {package_version(version)}")
    out = out.resolve()
    if out.is_relative_to(ROOT):
        raise BuildError(f"--out {out} is inside the checkout: give a folder outside it")
    base = check_host()
    tool = find_makeappx(makeappx) if pack else None
    layout = out / "layout"
    scratch = out / "scratch"
    for folder in (layout, scratch):
        if folder.exists():
            shutil.rmtree(folder)
    scratch.mkdir(parents=True)

    step(f"Python: {base} -> python\\")
    copy_python(base, layout / "python")
    py = layout / "python" / "python.exe"

    step("The requirements (pyproject.toml), torch's CPU build first")
    install_requirements(py, list(meta["dependencies"]))
    run([py, "-I", "-m", "pip", "uninstall", "-y", "--disable-pip-version-check", "pip"], "pip could not be removed")
    if (layout / "python" / "Scripts").exists():
        shutil.rmtree(layout / "python" / "Scripts")  # (pip's and the packages' launchers: they name this build's path)
    site = layout / "python" / "Lib" / "site-packages"
    print(f"torch's files for building against it, left out: {mb(prune_site(site))}")

    step("The program -> app\\")
    names = app_files(repo_files())
    if "taslation/__main__.py" not in names or "setup_models.py" not in names:
        raise BuildError("the checkout's file list has no taslation/__main__.py or setup_models.py")
    for name in names:
        dest = layout / "app" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, dest)
    (layout / "app" / MARKER).write_text(MARKER_TEXT, "utf-8")
    (site / PTH_FILE).write_text(PTH_LINE + "\n", "utf-8")
    print(f"{len(names)} files, the marker {MARKER}, {PTH_FILE}")

    step("The translation program: setup_models.py --engine vulkan, in app\\")
    env = {**os.environ, "TASLATION_STATE_DIR": str(scratch / "state"), "TASLATION_MODELS_DIR": str(scratch / "models")}
    run([py, "-I", "-u", layout / "app" / "setup_models.py", "--engine", "vulkan"],
        "setup_models.py --engine vulkan failed", env=env, cwd=scratch)

    step("Byte-compiled (unchecked-hash)")
    compile_all = [py, "-I", "-m", "compileall", "-q", "-f", "-j", "0", "--invalidation-mode", "unchecked-hash"]
    run([*compile_all, layout / "app"], "the program's files did not all compile", cwd=scratch)
    lib = subprocess.run([str(c) for c in (*compile_all, layout / "python" / "Lib")], cwd=scratch)
    if lib.returncode != 0:  # (a file that does not compile is not imported either: nothing waits for its cache)
        print("::warning title=MSIX build::some files of the Python library or the packages did not compile "
              "(above); they have no cache in the package")

    step("The logos and the manifest")
    run([py, "-I", "-c", LOGOS_CODE, ROOT / LOGO_SOURCE, layout / "Assets", json.dumps(LOGOS)],
        "the logos could not be drawn", cwd=scratch)
    (layout / "AppxManifest.xml").write_text(manifest(version), "utf-8")

    step("What the copied Python sees (run outside the checkout)")
    r = subprocess.run([str(py), "-I", "-c", VERIFY, str(layout)], cwd=scratch, capture_output=True, text=True)
    print(r.stdout + r.stderr)
    if r.returncode != 0:
        raise BuildError("the package's Python does not see what it should (above)")
    seen = json.loads(r.stdout)

    step("What is in it")
    problems = check_layout(layout)
    if problems:
        raise BuildError("the package's folder is not as it should be:\n  " + "\n  ".join(problems))
    parts = sizes(layout)
    for name, n in parts.items():
        print(f"  {name:<16} {mb(n):>12}")
    rel, length = longest_path(layout)
    print(f"  longest path in it: {length} characters ({rel}); installed about {installed_length(version, length)}")
    if installed_length(version, length) >= 260:
        print("::warning title=MSIX build::the longest path, installed, would be 260 characters or more")
    facts = {"version": version, "package_version": package_version(version), "sizes": parts,
             "longest_path": {"relative": rel, "length": length, "installed": installed_length(version, length)},
             "files": sum(1 for p in layout.rglob("*") if p.is_file()), "python": seen}
    if tool is not None:
        step(f"makeappx pack ({tool})")
        package = out / PACKAGE_FILE
        run([tool, "pack", "/d", layout, "/p", package, "/o"], "makeappx could not make the package")
        facts["msix_bytes"] = package.stat().st_size
        print(f"{package}: {mb(facts['msix_bytes'])}")
    shutil.rmtree(scratch, ignore_errors=True)
    (out / "build.json").write_text(json.dumps(facts, indent=1), "utf-8")
    return facts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TASlation as an MSIX package (a trial)")
    ap.add_argument("--out", type=Path, required=True, help="the build's folder, outside the checkout")
    ap.add_argument("--makeappx", help="makeappx.exe (default: the newest Windows SDK's)")
    ap.add_argument("--no-pack", action="store_true", help="the folder only, no .msix")
    args = ap.parse_args(argv)
    try:
        build(args.out, args.makeappx, pack=not args.no_pack)
    except BuildError as e:
        print(f"::error title=MSIX build::{str(e).splitlines()[0]}")
        print(f"The build stopped: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
