"""TASlation's start by double-click off Windows (EXPERIMENTAL, as the port: docs/DEVELOPMENT.md, "Other operating
systems: where the port stands"), what install.ps1's Start-menu shortcut is on Windows. install.sh makes it at its end
(``python -m taslation.osys.start_entries make ROOT``), and says what it made and how to remove it again:

* Linux (and the BSDs, on a desktop that follows freedesktop.org): a desktop entry, `desktop_entry_path` -
  ``$XDG_DATA_HOME/applications/taslation.desktop``, ~/.local/share/applications without it -, which the desktop's
  menu and launcher list. It runs TASlation.sh in TASlation's folder (`LAUNCHER`: it finds the program files, says in
  a box what lacks - the program files, an X11 session - and starts ``taslation gui`` in its own process), never in a
  terminal; its icon is the hicolor theme's ``taslation``, the sizes tools/make_icon.py drew (`ICONS`, tracked: nothing
  is drawn at install time), written to ``$XDG_DATA_HOME/icons/hicolor/NxN/apps``. The window's own WM_CLASS
  (Tk's: the program's name, "taslation", and "Tk") lets a desktop find the entry by its name.
* macOS: TASlation.app in TASlation's folder (`APP`), a bundle of three files - its Info.plist (`info_plist`: an
  identifier of TASlation's own, `BUNDLE_ID`, macOS 14 at least, no icon of its own in the Dock: `LSUIElement`), its
  program (`app_program`: a bash script that runs TASlation.sh, which starts ``taslation gui`` in the same process,
  so that macOS gives the two permissions to the Python that runs TASlation - "Python" in System Settings' lists, not
  Terminal) and its icon (tools/make_icon.py's .icns). Every file is written here as data, never copied: nothing of a
  download's quarantine mark comes with it, so Gatekeeper is expected to ask nothing before its first start (it
  assesses files that carry the mark). It is not signed.
  UNVERIFIED on a real Mac (made and looked at on the macOS workflow's runner only); TASlation.command stays the start
  install.sh names first.

Each file is written only where its content differs (a second run of install.sh changes nothing: its `fingerprint`),
nothing outside the person's own folders, nothing as root; `remove` takes away what `make` wrote (the desktop entry
and the icons; TASlation.app goes with the folder). Nothing here starts a program, asks the system anything or reaches
the network."""

from __future__ import annotations

import argparse
import os
import plistlib
import re
import shutil
import sys
from collections.abc import Mapping
from pathlib import Path

from . import LINUX, MACOS, family

NAME = "taslation"  # the desktop entry's file name and the icon theme's name of the icon
DESKTOP_FILE = NAME + ".desktop"
LAUNCHER = "TASlation.sh"  # in TASlation's folder: the start without a terminal (Linux's entry, macOS's bundle)
APP = "TASlation.app"  # in TASlation's folder (macOS)
APP_PROGRAM = "TASlation"  # Contents/MacOS/TASlation
APP_ICON = "taslation.icns"  # Contents/Resources/taslation.icns
BUNDLE_ID = "io.github.tamachi955.taslation"  # TASlation's own, after where its repository is
MACOS_FLOOR = "14.0"  # install.sh's MACOS_FLOOR
ASSETS = Path(__file__).resolve().parents[1] / "ui" / "assets"
ICONS = {size: ASSETS / "icons" / f"taslation-{size}.png" for size in (16, 24, 32, 48, 64, 128, 256, 512)}
ICNS = ASSETS / APP_ICON
# what TASlation.sh is told of how it was started (TASLATION_STARTED_BY), which `taslation gui` reads: its failure
# lines then come in a box as well, there being no terminal to read them in (`cli._complain`)
STARTED_BY_DESKTOP = "desktop"
STARTED_BY_APP = "app"


class NotMade(Exception):
    """A start by double-click that cannot be made for this folder: its words say why."""


# ---------------------------------------------------------------- Linux: the desktop entry
def data_home(environ: Mapping[str, str] | None = None) -> Path:
    """``$XDG_DATA_HOME`` where it is an absolute path (the specification ignores a relative one), else
    ~/.local/share."""
    env = os.environ if environ is None else environ
    given = env.get("XDG_DATA_HOME", "")
    if given and os.path.isabs(given):
        return Path(given)
    return Path(env.get("HOME") or os.path.expanduser("~")) / ".local" / "share"


def desktop_entry_path(environ: Mapping[str, str] | None = None) -> Path:
    return data_home(environ) / "applications" / DESKTOP_FILE


def icon_paths(environ: Mapping[str, str] | None = None) -> dict[int, Path]:
    """Where each size of the icon goes in the person's own hicolor theme."""
    base = data_home(environ) / "icons" / "hicolor"
    return {size: base / f"{size}x{size}" / "apps" / f"{NAME}.png" for size in ICONS}


def _string_value(text: str) -> str:
    """*text* as a desktop entry's value of type string: its backslashes and its blanks at the ends escaped, a line
    break refused (the caller's path)."""
    if any(ch in text for ch in "\n\r\0"):
        raise NotMade("TASlation's folder has a line break in its path, which a desktop entry cannot hold.")
    out = text.replace("\\", "\\\\").replace("\t", "\\t")
    if out.startswith(" "):
        out = "\\s" + out[1:]
    return out


def exec_argument(path: str) -> str:
    """*path* as one argument of a desktop entry's Exec key: in double quotes, with ``"``, `````, ``$`` and ``\\``
    escaped by a backslash inside them (the Exec rules), every ``%`` doubled (no field code), and the whole escaped
    once more as a value of type string (`_string_value`) - the two levels the specification has."""
    quoted = '"' + re.sub(r'(["`$\\])', r"\\\1", path) + '"'
    return _string_value(quoted.replace("%", "%%"))


def launcher_path(root: Path | str) -> str:
    """TASlation.sh in the folder *root* (a POSIX path, as the entry names it)."""
    return str(root).rstrip("/") + "/" + LAUNCHER


def desktop_entry(root: Path | str) -> str:
    """The desktop entry that starts the TASlation in *root*: its launcher, never in a terminal (TASlation.sh says
    what lacks in a box), with the icon theme's ``taslation``."""
    launcher = launcher_path(root)
    return "\n".join((
        "[Desktop Entry]",
        "Type=Application",
        "Version=1.5",
        "Name=TASlation",
        f"Exec={exec_argument(launcher)}",
        f"TryExec={_string_value(launcher)}",
        f"Icon={NAME}",
        "Terminal=false",
        "StartupNotify=false",  # (Tk says nothing of a startup: the busy pointer would stay until its time is up)
        "Categories=Utility;",
        "",
    ))


# ---------------------------------------------------------------- macOS: TASlation.app
def app_path(root: Path) -> Path:
    return Path(root) / APP


def _version(root: Path) -> str:
    """The version pyproject.toml in *root* names ("0.0.0" where none can be read)."""
    try:
        text = (Path(root) / "pyproject.toml").read_text("utf-8")
    except OSError:
        return "0.0.0"
    found = re.search(r'^\s*version\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"', text, re.M)
    return found.group(1) if found else "0.0.0"


def info_plist(root: Path) -> bytes:
    """TASlation.app's Info.plist: an application of its own identifier, macOS 14 at least (install.sh's floor), its
    program and its icon; no icon of its own in the Dock (``LSUIElement``: the program runs TASlation in the Python
    of the program files, whose own icon shows while the window is open)."""
    version = _version(root)
    return plistlib.dumps({
        "CFBundleDevelopmentRegion": "en",
        "CFBundleDisplayName": "TASlation",
        "CFBundleExecutable": APP_PROGRAM,
        "CFBundleIconFile": APP_ICON,
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": "TASlation",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": version,
        "CFBundleVersion": version,
        "LSMinimumSystemVersion": MACOS_FLOOR,
        "LSUIElement": True,
        "NSHighResolutionCapable": True,
    }, fmt=plistlib.FMT_XML, sort_keys=True)


def _shell_word(text: str) -> str:
    """*text* as one word of bash, in single quotes."""
    return "'" + text.replace("'", "'\\''") + "'"


def app_program(root: Path) -> str:
    """TASlation.app's program: bash 3.2, run by macOS when the bundle is opened. TASlation's folder is the one the
    bundle lies in, else - the bundle moved, to the Applications folder or elsewhere - the folder it was made for; it
    runs TASlation.sh there, which starts TASlation in this same process (`exec`)."""
    made_for = _shell_word(str(Path(root)))
    return f"""#!/bin/bash
# TASlation.app's program, made by install.sh (taslation/osys/start_entries.py) - EXPERIMENTAL, unverified on a real
# Mac.
# It runs TASlation.sh in TASlation's folder, which starts TASlation's window in this same process, so that macOS gives
# the Screen Recording and Accessibility permissions to the Python that runs TASlation. Made again by install.sh.
set -u
unset CDPATH
ROOT=$(cd -P "$(dirname "${{BASH_SOURCE[0]}}")/../../.." 2> /dev/null && pwd) || ROOT=""
[ -n "$ROOT" ] && [ -f "$ROOT/{LAUNCHER}" ] || ROOT={made_for}
TASLATION_STARTED_BY={STARTED_BY_APP}
export TASLATION_STARTED_BY
exec /bin/bash "$ROOT/{LAUNCHER}"
"""


def app_files(root: Path) -> dict[str, tuple[bytes, int]]:
    """Each file of TASlation.app by its path in the bundle: its bytes and its mode."""
    return {
        "Contents/Info.plist": (info_plist(root), 0o644),
        "Contents/PkgInfo": (b"APPL????", 0o644),
        f"Contents/MacOS/{APP_PROGRAM}": (app_program(root).encode("utf-8"), 0o755),
        f"Contents/Resources/{APP_ICON}": (ICNS.read_bytes(), 0o644),
    }


# ---------------------------------------------------------------- writing
def write_if_changed(path: Path, data: bytes, mode: int = 0o644) -> bool:
    """*data* at *path* (its folders made) where the file is not already so, with *mode*; whether anything changed.
    A file is written beside its place and moved there, never copied: no extended attribute of another file (a
    quarantine mark) comes with it."""
    path = Path(path)
    try:
        same = path.is_file() and not path.is_symlink() and path.read_bytes() == data
    except OSError:
        same = False
    if same:
        if os.name == "posix" and (path.stat().st_mode & 0o777) != mode:  # (Windows keeps no such mode)
            os.chmod(path, mode)
            return True
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.new")
    with open(temporary, "wb") as f:
        f.write(data)
    os.chmod(temporary, mode)
    os.replace(temporary, path)
    return True


def make(root: Path, system: str | None = None, environ: Mapping[str, str] | None = None) -> list[Path]:
    """The start by double-click for the TASlation in *root* on *system* (`osys.family`'s name; the one that runs):
    the files written or changed ([] where all were as they are). NotMade where it cannot be made."""
    root = Path(root).resolve()
    system = system or family()
    if not (root / LAUNCHER).is_file():
        raise NotMade(f"{LAUNCHER} is not in {root}.")
    changed: list[Path] = []
    if system == MACOS:
        bundle = app_path(root)
        for rel, (data, mode) in app_files(root).items():
            if write_if_changed(bundle / rel, data, mode):
                changed.append(bundle / rel)
        return changed
    if system != LINUX and "bsd" not in sys.platform:
        raise NotMade("A start by double-click is made on Linux and macOS (on Windows: install.cmd).")
    entry = desktop_entry_path(environ)
    for size, path in icon_paths(environ).items():
        if write_if_changed(path, ICONS[size].read_bytes()):
            changed.append(path)
    if write_if_changed(entry, desktop_entry(root).encode("utf-8")):
        changed.append(entry)
    return changed


def made(root: Path, system: str | None = None, environ: Mapping[str, str] | None = None) -> list[Path]:
    """What `make` writes for *root* on *system*, as paths (the bundle as one)."""
    system = system or family()
    if system == MACOS:
        return [app_path(Path(root).resolve())]
    return [desktop_entry_path(environ), *icon_paths(environ).values()]


def remove(root: Path, system: str | None = None, environ: Mapping[str, str] | None = None) -> list[Path]:
    """What `make` wrote, taken away - the desktop entry only where it starts the TASlation in *root* (another
    folder's is left), its icons with it; on macOS the bundle in *root*. The paths removed."""
    root = Path(root).resolve()
    system = system or family()
    gone: list[Path] = []
    if system == MACOS:
        bundle = app_path(root)
        if bundle.is_dir() and not bundle.is_symlink():
            shutil.rmtree(bundle)
            gone.append(bundle)
        return gone
    entry = desktop_entry_path(environ)
    try:
        ours = entry.read_text("utf-8") == desktop_entry(root)
    except (OSError, UnicodeDecodeError, NotMade):
        ours = False
    if not ours:
        return gone
    for path in (entry, *icon_paths(environ).values()):
        try:
            path.unlink()
            gone.append(path)
        except FileNotFoundError:
            pass
    return gone


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m taslation.osys.start_entries",
                                     description="TASlation's start by double-click on Linux and macOS.")
    parser.add_argument("command", choices=("make", "remove", "where"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "where":
            for path in made(args.root):
                print(path)
            return 0
        done = make(args.root) if args.command == "make" else remove(args.root)
    except (NotMade, OSError) as e:
        print(str(e), file=sys.stderr)
        return 1
    for path in done:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
