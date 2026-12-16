"""What the trial MSIX package's program sees, run by the package's own Python in the package
(.github/workflows/store-package.yml, through the trial form's alias taslation-trial-python.exe; no -I: the package's
._pth file alone isolates it, and the runs show it):

    <alias> -u probe.py paths --out PATHS.json
    <alias> -u probe.py isolation --hostile DIR --out ISOLATION.json
    <alias> -u probe.py hooks --out HOOKS.json

paths: where this Python and taslation come from, the package identity this process has (GetCurrentPackageFullName),
whether taslation sees the marker, where its models and state go (as the program names them: the step finds from
outside where each is), its translation program, the script its window runs to install a translation model, that it
offers no look for a new version, and whether a file can be written in the package's folders (it must not) and in the
state folder, LocalAppData and the temporary folder (the step looks from outside the package at where each landed).

isolation: run with the step's hostile environment (a PYTHONPATH, a user base, a PYTHONHOME and a working directory
holding a torch.py, a taslation package, a sitecustomize and a usercustomize, each of which leaves a mark in DIR's
markers folder when imported): this Python's flags and path, where torch, numpy and taslation would come from, the same
of two processes it starts (by sys.executable and by the package's python.exe, as the program starts its own Python),
Tcl's library, and whether Tcl takes a TCL_LIBRARY from the environment (a gap the ._pth file cannot close: a fact).

hooks: Windows' low-level keyboard and mouse hooks of the window (`taslation.capture.turnkeys.Hooks`) installed in the
package, and whether a key (F24, which nothing uses) and a wheel tick sent with SendInput reach them.

Counts and paths only. Exit code 0 when what the package must hold held, else 1 (the step says which).
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

PROBE_NAME = "written-in-package.txt"
PROBE_FOLDER = "taslation-store-probe"  # (in the state folder, LocalAppData and the temporary folder; removed after)


def package_identity() -> str:
    """This process's package full name; "" for none, "error N" when Windows said something else."""
    if sys.platform != "win32":
        return ""
    get = ctypes.WinDLL("kernel32").GetCurrentPackageFullName
    length = ctypes.c_uint32(0)
    rc = get(ctypes.byref(length), None)
    if rc == 15700:  # APPMODEL_ERROR_NO_PACKAGE
        return ""
    if rc != 122:  # ERROR_INSUFFICIENT_BUFFER
        return f"error {rc}"
    name = ctypes.create_unicode_buffer(length.value)
    rc = get(ctypes.byref(length), name)
    return name.value if rc == 0 else f"error {rc}"


def _inside(path: Path | str, folder: Path | str) -> bool:
    try:
        return Path(path).resolve().is_relative_to(Path(folder).resolve())
    except (OSError, ValueError):
        return False


def try_write(folder: Path) -> str:
    """Whether a new file can be made in *folder*: "refused (...)" or "written" (then deleted again)."""
    target = folder / f"store-probe-{os.getpid()}.tmp"
    try:
        with open(target, "x", encoding="utf-8") as f:
            f.write("probe\n")
    except OSError as e:
        return f"refused ({type(e).__name__}, errno {e.errno}, winerror {getattr(e, 'winerror', None)})"
    try:
        target.unlink()
    except OSError:
        pass
    return "written"


def paths(out: Path) -> int:
    import taslation
    from taslation import config, llama_server, translator_install
    from taslation.packaged import ROOT, packaged
    from taslation.ui import groups, updates

    app = Path(taslation.__file__).resolve().parent.parent
    package_root = app.parent
    facts: dict = {"executable": sys.executable, "prefix": sys.prefix, "isolated": bool(sys.flags.isolated),
                   "package": package_identity(), "taslation": str(Path(taslation.__file__).resolve()),
                   "packaged": packaged(), "marker_root": str(ROOT), "program_folder": str(config.REPO_DIR)}
    home_models = Path.home() / ".taslation" / "models"
    facts["models_dir"] = str(config.default_models_dir())
    facts["state_dir"] = str(config.default_state_dir())
    facts["models_dir_is_users"] = config.default_models_dir() == home_models  # (a fact: the program decides)
    facts["models_dir_outside_package"] = not _inside(config.default_models_dir(), package_root)
    facts["config_file"] = str(config.Settings.config_file() or "")
    exe = llama_server.find_engine(config.REPO_DIR)
    facts["engine"] = str(exe or "")
    facts["engine_kind"] = llama_server.engine_kind(exe) if exe else ""
    facts["engine_release"] = list(llama_server.installed_release(exe, config.REPO_DIR)) if exe else []
    facts["setup_script"] = str(translator_install.setup_script())
    facts["setup_script_there"] = translator_install.setup_script().is_file()
    facts["console_python"] = translator_install._console_python()
    facts["update_check_due"] = updates.start_check_due(SimpleNamespace(update_check="daily"), {}, time.time())
    labels: list[str] = []
    menu = SimpleNamespace(add_command=lambda label, command: labels.append(label),
                           add_separator=lambda: labels.append("-"))
    try:
        groups.help_entries(SimpleNamespace(), menu, None)
        facts["help_entries"] = labels
    except Exception as e:  # noqa: BLE001 - (unpackaged, the update entry asks the window for its label)
        facts["help_entries"] = labels + [f"failed: {type(e).__name__}"]
    facts["writes_in_package"] = {
        name: try_write(folder) for name, folder in (
            ("package folder", package_root), ("app", app), ("app/taslation", app / "taslation"),
            ("app/engine", app / "engine"), ("python", Path(sys.base_prefix)),
            ("python/Lib/site-packages", Path(sys.base_prefix) / "Lib" / "site-packages"))}
    # outside the package: files the step then looks for, from outside, where they would be without the package
    written = {}
    for name, folder in (("state folder", Path(config.default_state_dir()) / PROBE_FOLDER),
                         ("LocalAppData", Path(os.environ.get("LOCALAPPDATA", "")) / PROBE_FOLDER),
                         ("temporary folder", Path(tempfile.gettempdir()) / PROBE_FOLDER)):
        try:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / PROBE_NAME).write_text("written by the package's Python\n", "utf-8")
            written[name] = str(folder / PROBE_NAME)
        except OSError as e:
            written[name] = f"refused ({type(e).__name__})"
    facts["writes_outside"] = written
    print(json.dumps(facts, indent=1))
    out.write_text(json.dumps(facts, indent=1), "utf-8")
    inside = all(v.startswith("refused") for v in facts["writes_in_package"].values())
    ok = (facts["package"] not in ("",) and not facts["package"].startswith("error") and facts["packaged"]
          and inside and facts["models_dir_outside_package"] and facts["engine_kind"] == llama_server.KIND_VULKAN
          and facts["setup_script_there"] and not facts["update_check_due"]
          and "Check for updates..." not in labels)
    return 0 if ok else 1


# What a Python is, printed as JSON: run by this process and by the processes it starts (find_spec imports nothing)
DESCRIBE = r"""
import importlib.util, json, sys
def origin(name):
    try:
        spec = importlib.util.find_spec(name)
    except Exception as e:
        return "error " + type(e).__name__
    return (spec.origin or "") if spec else ""
f = sys.flags
print(json.dumps({"executable": sys.executable, "base_prefix": sys.base_prefix,
    "flags": {"isolated": f.isolated, "ignore_environment": f.ignore_environment, "no_user_site": f.no_user_site,
              "no_site": f.no_site, "safe_path": f.safe_path},
    "site_imported": "site" in sys.modules, "path": sys.path,
    "origins": {n: origin(n) for n in ("torch", "numpy", "taslation", "sitecustomize", "usercustomize")}}))
"""
TCL_LIBRARY = r"""
import tkinter
try:
    print(tkinter.Tcl().eval("info library"))
except tkinter.TclError as e:
    print("TclError: " + str(e).splitlines()[0])
"""


def judge(seen: dict, root: Path) -> list[str]:
    """What is not isolated in *seen* (`DESCRIBE`'s answer), the package's folder being *root*."""
    # (no_user_site is not asked: with no site, which the ._pth file leaves out, no user site is ever added; -I sets
    # it besides)
    wrong = [f"flag {k} is {v}" for k, v in seen["flags"].items() if k != "no_user_site" and not v]
    if seen["site_imported"]:
        wrong.append("site was imported")
    wrong += [f"path {p}" for p in seen["path"] if not _inside(p, root)]
    wrong += [f"{name} from {where}" for name, where in seen["origins"].items()
              if where and not where.startswith("error") and not _inside(where, root)]
    for name in ("torch", "numpy", "taslation"):
        if not seen["origins"].get(name):
            wrong.append(f"{name} not found")
    if not _inside(seen["base_prefix"], root):
        wrong.append(f"base prefix {seen['base_prefix']}")
    return wrong


def run_python(command: list[str], code: str, env: dict | None = None) -> dict:
    import subprocess

    try:
        r = subprocess.run([*command, "-c", code], capture_output=True, text=True, timeout=120, env=env,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return {"error": f"{type(e).__name__}: {e}"}
    out = {"exit_code": r.returncode, "stdout": r.stdout.strip()[-2000:], "stderr": r.stderr.strip()[-2000:]}
    try:
        out["seen"] = json.loads(r.stdout)
    except ValueError:
        pass
    return out


def isolation(hostile: Path, out: Path) -> int:
    import contextlib
    import io

    root = Path(sys.base_prefix).resolve().parent  # (the package's folder, python's parent)
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):  # (this process described as its children are)
        exec(DESCRIBE, {})
    facts: dict = {"package": package_identity(), "package_folder": str(root), "self": json.loads(buffer.getvalue()),
                   "environment": {k: os.environ.get(k, "") for k in ("PYTHONPATH", "PYTHONHOME", "PYTHONUSERBASE",
                                                                       "PYTHONSTARTUP", "TCL_LIBRARY")},
                   "cwd": os.getcwd()}
    facts["self_wrong"] = judge(facts["self"], root)
    children = {"sys.executable": [sys.executable], "python.exe": [str(Path(sys.base_prefix) / "python.exe")]}
    facts["children"] = {}
    for name, command in children.items():
        child = run_python(command, DESCRIBE)
        child["wrong"] = judge(child["seen"], root) if "seen" in child else ["did not answer"]
        facts["children"][name] = child
    import tkinter

    try:
        library = tkinter.Tcl().eval("info library")
    except tkinter.TclError as e:
        library = f"TclError: {e}"
    facts["tcl_library"] = library
    facts["tcl_library_inside"] = _inside(library, root)
    env = {k: v for k, v in os.environ.items() if k.upper() != "TCL_LIBRARY"}
    env["TCL_LIBRARY"] = str(hostile / "tcl")
    said = run_python([sys.executable], TCL_LIBRARY, env).get("stdout", "")
    facts["tcl_library_from_environment"] = {"given": env["TCL_LIBRARY"], "said": said,
                                             "taken": not _inside(said, root)}
    markers = hostile / "markers"
    facts["marks"] = sorted(p.name for p in markers.iterdir()) if markers.is_dir() else []
    print(json.dumps(facts, indent=1))
    out.write_text(json.dumps(facts, indent=1), "utf-8")
    ok = (not facts["self_wrong"] and not any(c["wrong"] for c in facts["children"].values())
          and facts["tcl_library_inside"] and not facts["marks"])
    return 0 if ok else 1


VK_F24 = 0x87
INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
KEYEVENTF_KEYUP = 0x0002
MOUSEEVENTF_WHEEL = 0x0800


def send_input() -> int:
    """F24 down and up and one wheel tick up, through SendInput; how many of the 3 Windows took."""
    from ctypes import wintypes

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]

    class UNION(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", UNION)]

    events = (INPUT * 3)()
    events[0].type = events[1].type = INPUT_KEYBOARD
    events[0].u.ki = KEYBDINPUT(VK_F24, 0, 0, 0, 0)
    events[1].u.ki = KEYBDINPUT(VK_F24, 0, KEYEVENTF_KEYUP, 0, 0)
    events[2].type = INPUT_MOUSE
    events[2].u.mi = MOUSEINPUT(0, 0, 120, MOUSEEVENTF_WHEEL, 0, 0)
    send = ctypes.WinDLL("user32").SendInput
    send.argtypes = [wintypes.UINT, ctypes.c_void_p, ctypes.c_int]
    send.restype = wintypes.UINT
    return int(send(3, ctypes.cast(events, ctypes.c_void_p), ctypes.sizeof(INPUT)))


def hooks(out: Path) -> int:
    from taslation.capture.turnkeys import Hooks

    seen = {"keys": 0, "wheels": 0}

    class Recorder:
        def key(self, vk: int) -> None:
            if vk == VK_F24:
                seen["keys"] += 1

        def wheel(self, delta: int, _under: int) -> None:
            if delta > 0:
                seen["wheels"] += 1

        def press(self, *_args) -> None:
            pass

    h = Hooks(wanted=lambda: True)
    h.recorder = Recorder()
    facts: dict = {"package": package_identity(), "started": h.start()}
    deadline = time.monotonic() + 10
    while not h.hooked and time.monotonic() < deadline:
        time.sleep(0.1)
    facts["hooked"] = h.hooked
    facts["sent"] = send_input() if h.hooked else 0
    deadline = time.monotonic() + 5
    while (seen["keys"] < 1 or seen["wheels"] < 1) and time.monotonic() < deadline:
        time.sleep(0.1)
    h.stop()
    facts.update(installs=h.installs, refused=h.refused, keys_seen=seen["keys"], wheel_ticks_seen=seen["wheels"])
    print(json.dumps(facts, indent=1))
    out.write_text(json.dumps(facts, indent=1), "utf-8")
    ok = facts["hooked"] and facts["refused"] == 0 and seen["keys"] >= 1 and seen["wheels"] >= 1
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="what the trial package's program sees, run in the package")
    ap.add_argument("what", choices=("paths", "isolation", "hooks"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--hostile", type=Path, help="isolation: the step's hostile folder (its markers are looked at)")
    args = ap.parse_args()
    if args.what == "isolation":
        if args.hostile is None:
            ap.error("isolation needs --hostile")
        return isolation(args.hostile, args.out)
    return paths(args.out) if args.what == "paths" else hooks(args.out)


if __name__ == "__main__":
    sys.exit(main())
