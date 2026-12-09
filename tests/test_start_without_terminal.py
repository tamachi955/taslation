"""The start by double-click off Windows (`taslation.osys.start_entries`, EXPERIMENTAL): Linux's desktop entry - its
keys, its Exec quoted by the desktop entry specification's two levels and read back by a parser of those rules, written into
a made-up $XDG_DATA_HOME with the icon theme's sizes, a second run writing nothing, the removal taking only its own -,
macOS's TASlation.app - its Info.plist (macOS 14, TASlation's own identifier, no icon of its own in the Dock), its
program (bash 3.2, the bundle's folder else the one it was made for, TASlation.sh run in the same process with
TASLATION_STARTED_BY=app), its icon - and the tracked icons tools/make_icon.py drew. On a POSIX system with bash the
bundle's program is run (dry: nothing starts), and the entry is checked with desktop-file-validate where it is
installed. Nothing here opens a window, writes outside tmp_path or reaches the network."""

from __future__ import annotations

import io
import os
import plistlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from taslation import osys
from taslation.osys import start_entries

ROOT = Path(__file__).resolve().parent.parent
POSIX_BASH = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash"), reason="bash of a POSIX system")
BASH_4 = re.compile(r"declare -A|local -A|\bmapfile\b|\breadarray\b|\$\{\w+(?:,,|\^\^)\}|\|&|&>>|;;&|\bcoproc\b|"
                    r"\[\[ -v |\bread -i\b|\bwait -n\b|EPOCHSECONDS|(?<!\{1\+)\"\$@\"")


def _folder(tmp_path: Path, name: str = "Taslation folder") -> Path:
    folder = tmp_path / name
    folder.mkdir()
    (folder / "TASlation.sh").write_text("#!/bin/bash\n", "utf-8")
    (folder / "pyproject.toml").write_text('[project]\nname = "taslation"\nversion = "2.5.6"\n', "utf-8")
    return folder


def _unescape_string(value: str) -> str:
    """A desktop entry's value of type string read back (\\s \\n \\t \\r \\\\)."""
    return re.sub(r"\\([sntr\\])", lambda m: {"s": " ", "n": "\n", "t": "\t", "r": "\r", "\\": "\\"}[m.group(1)], value)


def _exec_words(value: str) -> list[str]:
    """The Exec key's arguments as a launcher takes them apart: the string's escapes first, then the quoting rules
    (a quoted argument's \\", \\`, \\$ and \\\\), then %% as one %."""
    text = _unescape_string(value)
    words, word, quoted, i, started = [], "", False, 0, False
    while i < len(text):
        ch = text[i]
        if quoted:
            if ch == "\\" and i + 1 < len(text) and text[i + 1] in '"`$\\':
                word += text[i + 1]
                i += 2
                continue
            if ch == '"':
                quoted = False
            else:
                word += ch
        elif ch == '"':
            quoted, started = True, True
        elif ch == " ":
            if started or word:
                words.append(word)
            word, started = "", False
        else:
            word += ch
        i += 1
    if started or word:
        words.append(word)
    return [w.replace("%%", "%") for w in words]


def _entry_keys(text: str) -> dict[str, str]:
    lines = text.splitlines()
    assert lines[0] == "[Desktop Entry]" and text.endswith("\n")
    return dict(line.split("=", 1) for line in lines[1:] if line)


# ---------------------------------------------------------------- Linux: the desktop entry
@pytest.mark.parametrize("name", ["Taslation folder", "a $HOME `x` \"q\" 100% back\\slash", "plain", " lead"])
def test_the_entry_runs_the_launcher_of_its_folder_never_in_a_terminal(name):
    folder = "/home/reader/" + name
    keys = _entry_keys(start_entries.desktop_entry(folder))
    assert keys["Type"] == "Application" and keys["Name"] == "TASlation" and keys["Terminal"] == "false"
    assert keys["Icon"] == "taslation" and keys["Categories"] == "Utility;" and keys["StartupNotify"] == "false"
    launcher = folder + "/TASlation.sh"
    assert _exec_words(keys["Exec"]) == [launcher]
    assert _unescape_string(keys["TryExec"]) == launcher
    assert set(keys) == {"Type", "Version", "Name", "Exec", "TryExec", "Icon", "Terminal", "StartupNotify",
                         "Categories"}  # (no words of a language: Name is a name)


def test_a_folder_whose_path_has_a_line_break_gets_no_entry(tmp_path):
    with pytest.raises(start_entries.NotMade):
        start_entries.desktop_entry("/home/x/line\nbreak")


def test_the_entry_and_its_icons_go_into_the_person_s_own_folders_once(tmp_path):
    folder = _folder(tmp_path)
    data = tmp_path / "data"
    env = {"XDG_DATA_HOME": str(data), "HOME": str(tmp_path / "home")}
    written = start_entries.make(folder, osys.LINUX, env)
    entry = data / "applications" / "taslation.desktop"
    icons = [data / "icons" / "hicolor" / f"{s}x{s}" / "apps" / "taslation.png" for s in start_entries.ICONS]
    assert set(written) == {entry, *icons}
    assert entry.read_text("utf-8") == start_entries.desktop_entry(folder.resolve())
    for size, icon in zip(start_entries.ICONS, icons):
        assert icon.read_bytes() == start_entries.ICONS[size].read_bytes()
    assert start_entries.make(folder, osys.LINUX, env) == []  # (a second run changes nothing)
    assert start_entries.made(folder, osys.LINUX, env) == [entry, *icons]
    assert not list(tmp_path.joinpath("home").glob("**/*"))  # (XDG_DATA_HOME given: nothing under HOME)


def test_without_xdg_data_home_the_place_is_under_home(tmp_path):
    env = {"HOME": str(tmp_path / "home"), "XDG_DATA_HOME": "relative/is/ignored"}
    assert start_entries.desktop_entry_path(env) == tmp_path / "home" / ".local" / "share" / "applications" / \
        "taslation.desktop"


def test_the_removal_takes_its_own_entry_and_leaves_another_folder_s(tmp_path):
    first, second = _folder(tmp_path, "first"), _folder(tmp_path, "second")
    env = {"XDG_DATA_HOME": str(tmp_path / "data"), "HOME": str(tmp_path)}
    start_entries.make(second, osys.LINUX, env)
    assert start_entries.remove(first, osys.LINUX, env) == []  # (the entry starts the second folder's TASlation)
    entry = start_entries.desktop_entry_path(env)
    assert entry.is_file()
    gone = start_entries.remove(second, osys.LINUX, env)
    assert entry in gone and not entry.exists() and not any(p.exists() for p in start_entries.icon_paths(env).values())


def test_without_its_launcher_nothing_is_made(tmp_path):
    folder = tmp_path / "empty"
    folder.mkdir()
    with pytest.raises(start_entries.NotMade):
        start_entries.make(folder, osys.LINUX, {"XDG_DATA_HOME": str(tmp_path / "data")})
    assert not (tmp_path / "data").exists()


@pytest.mark.skipif(not shutil.which("desktop-file-validate"), reason="desktop-file-validate is not installed")
def test_desktop_file_validate_finds_no_error(tmp_path):
    folder = _folder(tmp_path, "a folder with blanks")
    env = {"XDG_DATA_HOME": str(tmp_path / "data"), "HOME": str(tmp_path)}
    start_entries.make(folder, osys.LINUX, env)
    done = subprocess.run(["desktop-file-validate", str(start_entries.desktop_entry_path(env))], capture_output=True,
                          text=True, timeout=60)
    assert done.returncode == 0 and "error" not in done.stdout.lower(), done.stdout + done.stderr


# ---------------------------------------------------------------- macOS: TASlation.app
def test_the_bundle_is_an_application_of_its_own_for_macos_14_with_its_program_and_icon(tmp_path):
    folder = _folder(tmp_path)
    written = start_entries.make(folder, osys.MACOS)
    bundle = folder.resolve() / "TASlation.app"
    assert {p.relative_to(bundle).as_posix() for p in written} == {
        "Contents/Info.plist", "Contents/PkgInfo", "Contents/MacOS/TASlation", "Contents/Resources/taslation.icns"}
    info = plistlib.loads((bundle / "Contents" / "Info.plist").read_bytes())
    assert info["CFBundleIdentifier"] == "io.github.tamachi955.taslation" == start_entries.BUNDLE_ID
    assert info["LSMinimumSystemVersion"] == "14.0" and info["LSUIElement"] is True
    assert info["CFBundleExecutable"] == "TASlation" and info["CFBundlePackageType"] == "APPL"
    assert info["CFBundleIconFile"] == "taslation.icns" and info["CFBundleShortVersionString"] == "2.5.6"
    assert (bundle / "Contents" / "Resources" / "taslation.icns").read_bytes() == start_entries.ICNS.read_bytes()
    if os.name == "posix":
        assert (bundle / "Contents" / "MacOS" / "TASlation").stat().st_mode & 0o777 == 0o755
    assert start_entries.make(folder, osys.MACOS) == []  # (a second run of install.sh changes nothing in the folder)
    assert start_entries.made(folder, osys.MACOS) == [bundle]
    assert start_entries.remove(folder, osys.MACOS) == [bundle] and not bundle.exists()


def test_the_bundle_s_program_is_bash_3_2_and_runs_the_launcher_in_its_own_process(tmp_path):
    folder = _folder(tmp_path, "it's here")
    program = start_entries.app_program(folder)
    assert program.startswith("#!/bin/bash\n") and "\r" not in program and not BASH_4.search(program)
    assert 'exec /bin/bash "$ROOT/TASlation.sh"' in program and "TASLATION_STARTED_BY=app" in program
    assert f"ROOT='{str(folder).replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" in program
    for word in ("osascript", "open ", "sudo", "xattr", "codesign", "tccutil", "spctl"):
        assert word not in program.split("set -u", 1)[1], word


@POSIX_BASH
@pytest.mark.parametrize("moved", [False, True])
def test_the_bundle_s_program_finds_the_launcher_beside_it_or_where_it_was_made(tmp_path, moved):
    """The program run as macOS runs it (its own path): in the folder, TASlation.sh beside the bundle; the bundle moved
    elsewhere, the folder it was made for. The launcher here is a stand-in that says what it was given."""
    folder = _folder(tmp_path)
    (folder / "TASlation.sh").write_text('#!/bin/bash\necho "launcher $0 by $TASLATION_STARTED_BY"\n', "utf-8")
    start_entries.make(folder, osys.MACOS)
    bundle = folder.resolve() / "TASlation.app"
    if moved:
        apps = tmp_path / "Applications"
        apps.mkdir()
        bundle = Path(shutil.move(str(bundle), str(apps / "TASlation.app")))
    done = subprocess.run([str(bundle / "Contents" / "MacOS" / "TASlation")], capture_output=True, text=True,
                          timeout=60, env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")}, cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == f"launcher {folder.resolve() / 'TASlation.sh'} by app"


# ---------------------------------------------------------------- the icons tools/make_icon.py drew
def test_the_tracked_icons_have_their_sizes():
    for size, path in start_entries.ICONS.items():
        with Image.open(path) as image:
            assert image.format == "PNG" and image.size == (size, size) and image.mode == "RGBA", path
    from PIL import IcnsImagePlugin

    with open(start_entries.ICNS, "rb") as f:
        sizes = {s[0] * s[2] for s in IcnsImagePlugin.IcnsFile(f).itersizes()}
    assert {32, 64, 256, 512, 1024} <= sizes
    assert "*.icns binary" in (ROOT / ".gitattributes").read_text("ascii").splitlines()
    assert "/TASlation.app/" in (ROOT / ".gitignore").read_text("utf-8").splitlines()


# ---------------------------------------------------------------- what `taslation gui` says, started without a terminal
PYTHON_APP = "/Library/Frameworks/Python.framework/Versions/3.13/Resources/Python.app"


class _NoTerminal(io.StringIO):
    def isatty(self):
        return False


@pytest.mark.parametrize("started_by, missing, python_named, boxed", [
    ("app", "access", True, True),
    ("app", "aqua", False, True),
    ("desktop", "access", False, True),
    (None, "access", False, False),
])
def test_started_without_a_terminal_gui_says_what_lacks_in_a_box_and_names_python_from_the_app(
        monkeypatch, tmp_path, started_by, missing, python_named, boxed):
    from taslation import cli
    from taslation.config import Settings
    from taslation.i18n import set_language

    lines = {"access": [cli.WINDOW_PART_NEEDS_ACCESSIBILITY], "aqua": [cli.WINDOW_PART_NEEDS_AQUA]}[missing]
    monkeypatch.setattr(osys, "is_windows", lambda: False)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.MACOS)
    monkeypatch.setattr(cli, "macos_window_part_missing", lambda: lines)
    monkeypatch.setattr(cli, "python_app_path", lambda: PYTHON_APP)
    boxes = []
    monkeypatch.setattr(cli, "_show_in_a_box", boxes.append)
    if started_by:
        monkeypatch.setenv("TASLATION_STARTED_BY", started_by)
    else:
        monkeypatch.delenv("TASLATION_STARTED_BY", raising=False)
    settings = Settings(state_dir=tmp_path / "state")
    err = _NoTerminal()
    monkeypatch.setattr(sys, "stderr", err)
    monkeypatch.setattr(sys, "platform", "darwin")
    try:
        assert cli._no_window_part(settings)
    finally:
        monkeypatch.undo()
        set_language("en")
    said = err.getvalue().strip()
    want = " ".join(lines)
    if python_named:
        want += " " + cli.WINDOW_PART_PYTHON_FROM_APP.format(path=PYTHON_APP)
    assert said == want
    assert boxes == ([said] if boxed else [])


def test_the_python_line_is_in_every_language_with_its_path():
    from taslation import cli
    from taslation.i18n import CATALOGS, FEATURE_LANGUAGES

    for code in FEATURE_LANGUAGES:
        text = CATALOGS[code][cli.WINDOW_PART_PYTHON_FROM_APP]
        assert "{path}" in text and "Python" in text and "TASlation.app" in text and "-G" in text, code


def test_the_python_app_is_named_by_its_bundle(monkeypatch):
    from types import SimpleNamespace

    from taslation import cli

    fake = SimpleNamespace(program_of=lambda pid: PYTHON_APP + "/Contents/MacOS/Python")
    monkeypatch.setattr(osys, "macos", fake, raising=False)
    assert cli.python_app_path() == PYTHON_APP
    fake.program_of = lambda pid: "/opt/python/bin/python3.13"
    assert cli.python_app_path() == "/opt/python/bin/python3.13"
    fake.program_of = lambda pid: None
    assert cli.python_app_path() == os.path.realpath(sys.executable)


def test_only_a_launcher_s_start_without_a_terminal_counts(monkeypatch):
    from taslation import cli

    monkeypatch.setattr(sys, "stderr", _NoTerminal())
    monkeypatch.setenv("TASLATION_STARTED_BY", "desktop")
    monkeypatch.setattr(sys, "platform", "linux")
    assert cli._started_without_terminal()
    monkeypatch.setenv("TASLATION_STARTED_BY", "elsewhere")
    assert not cli._started_without_terminal()
    monkeypatch.setenv("TASLATION_STARTED_BY", "app")
    monkeypatch.setattr(sys.stderr, "isatty", lambda: True)
    assert not cli._started_without_terminal()
    monkeypatch.setattr(sys, "platform", "win32")
    assert not cli._started_without_terminal()


@pytest.mark.parametrize("started_by", ["desktop", None])
def test_a_window_that_cannot_open_is_said_in_a_box_after_a_launcher_s_start(monkeypatch, tmp_path, started_by):
    """(A start from the desktop's menu or TASlation.app: no terminal shows stderr.) The box comes besides what
    `_complain` says, never in its place; from a terminal the traceback stays, as before."""
    from types import SimpleNamespace

    from taslation import cli
    from taslation.config import Settings

    def fail(args, settings):
        raise RuntimeError("no display")

    said, boxes = [], []
    monkeypatch.setattr(cli, "cmd_gui", fail)
    monkeypatch.setattr(cli, "_complain", lambda text, details=False: said.append((text, details)))
    monkeypatch.setattr(cli, "_show_in_a_box", boxes.append)
    monkeypatch.setattr(sys, "stderr", _NoTerminal())
    monkeypatch.setattr(sys, "platform", "linux")
    if started_by:
        monkeypatch.setenv("TASLATION_STARTED_BY", started_by)
        assert cli._gui(SimpleNamespace(), Settings(state_dir=tmp_path / "state")) == 1
        (text, details), = said
        assert details and "TASlation could not start." in text and "no display" in text and boxes == [text]
    else:
        monkeypatch.delenv("TASLATION_STARTED_BY", raising=False)
        with pytest.raises(RuntimeError):
            cli._gui(SimpleNamespace(), Settings(state_dir=tmp_path / "state"))
        assert said == [] and boxes == []


def test_where_no_box_can_be_made_nothing_more_is_said(monkeypatch):
    """(No display, or a Python without tkinter: stderr has said it.) Window-free: Tk itself is stood in for."""
    import tkinter

    from taslation import cli

    def no_display(*_args, **_kwargs):
        raise tkinter.TclError("no display name and no $DISPLAY environment variable")

    monkeypatch.setattr(tkinter, "Tk", no_display)
    assert cli._show_in_a_box("TASlation could not start.") is None


def test_the_box_is_made_of_plain_widgets_and_never_of_the_window_s_part():
    """`_show_in_a_box` runs where the window's part failed or lacks a permission: it imports nothing of it
    (`taslation.capture`, `taslation.ui`) and uses none of tkinter's message boxes (tests/test_message_boxes.py)."""
    import ast
    import inspect

    from taslation import cli

    tree = ast.parse(inspect.getsource(cli._show_in_a_box).lstrip())
    names = {alias.name for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
             for alias in node.names}
    modules = {node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert names == {"tkinter"} and not modules
