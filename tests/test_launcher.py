"""TASlation.command, macOS's start by double-click (EXPERIMENTAL, as the port), and TASlation.sh, the start without a
terminal that Linux's desktop entry and macOS's TASlation.app run (its Linux session rule, its two lines also in a box
of the desktop's, TASlation started in its own process), with update.sh's file checks.

TASlation.command: a bash script for macOS's own bash
3.2, tracked with its executable bit (mode 100755) and LF line ends, that finds its own folder (also through symbolic
links), starts the program files' ``taslation gui`` there, and keeps Terminal's window readable - two lines and a wait
for a key where the program files are missing or do not run, a line and a wait where TASlation ends with a failure,
never a wait without a terminal on its input -; it asks for no permission, opens no settings and runs no sudo.
TASLATION_LAUNCHER_DRY (honoured by the launcher alone, for these tests and the macOS workflow) does everything up to
the start and starts nothing.

The runs need a POSIX system with bash (macOS's /bin/bash where there is one); the program files are stand-ins: a
``python`` that answers or not, a ``taslation`` that writes down what it was started with and ends with the status it
is given. Nothing here opens a window."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from taslation.systemtexts import WINDOWS_FILES

ROOT = Path(__file__).resolve().parent.parent
LAUNCHER = ROOT / "TASlation.command"
START_LINE = "TASlation runs in this window: keep it open while you use TASlation - closing it quits TASlation."
MISSING = "TASlation is not installed in this folder yet: .venv/bin/taslation is missing."
NOT_RUNNING = "TASlation's program files here do not run: the Python they were made with is gone or was replaced."
# what macOS's bash 3.2 does not have (bash 4 and newer), and `"$@"` under set -u, which bash 3.2 refuses when empty
BASH_4 = re.compile(r"declare -A|local -A|\bmapfile\b|\breadarray\b|\$\{\w+(?:,,|\^\^)\}|\|&|&>>|;;&|\bcoproc\b|"
                    r"\[\[ -v |\bread -i\b|\bwait -n\b|EPOCHSECONDS|\"\$@\"")
# what the launcher never runs at a command's place (as install.sh on a Mac: tests/test_osys.py)
NEVER_RUN = ("sudo", "open", "osascript", "tccutil", "spctl", "xattr", "brew", "defaults", "killall")
POSIX_BASH = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash"), reason="bash of a POSIX system")


def _code() -> list[str]:
    """The launcher's lines without its comments (a ``#`` that begins a line, or follows a blank outside quotes)."""
    lines = []
    for line in LAUNCHER.read_text("utf-8").splitlines():
        if line.lstrip().startswith("#"):
            continue
        lines.append(re.sub(r"\s#\s.*$", "", line) if line.count('"') % 2 == 0 else line)
    return lines


# ---------------------------------------------------------------- the file itself (on every system)
def test_the_launcher_is_bash_3_2_in_lf_with_its_executable_bit():
    raw = LAUNCHER.read_bytes()
    assert raw.startswith(b"#!/bin/bash\n") and b"\r" not in raw and raw.endswith(b"\n")
    assert "*.command text eol=lf" in (ROOT / ".gitattributes").read_text("ascii").splitlines()
    assert "EXPERIMENTAL" in raw.decode("utf-8").split("\nset ", 1)[0]
    code = _code()
    assert not [line for line in code if BASH_4.search(line)]
    git = shutil.which("git")
    if git and (ROOT / ".git").exists():  # (a checkout: the mode git keeps, which a ZIP and a clone give the file)
        listed = subprocess.run([git, "ls-files", "-s", "TASlation.command"], cwd=ROOT, capture_output=True,
                                text=True, timeout=60).stdout
        assert listed.startswith("100755 "), listed


def test_the_launcher_asks_for_nothing_and_names_install_sh():
    """No sudo, no settings opened, no permission asked for, no quarantine mark taken off: none of `NEVER_RUN` at a
    command's place; what lacks is said with install.sh, in a terminal in its folder, and nothing of Windows'."""
    at_command = re.compile(r"(?:^|[;&|(`]|\bthen|\bdo|\belse|\|\|)\s*(?:exec\s+|command\s+|env\s+)?(%s)\b"
                            % "|".join(NEVER_RUN))
    code = _code()
    assert not [line for line in code if at_command.search(line.strip())]
    text = "\n".join(code)
    assert 'cd \\"$ROOT\\" && ./install.sh' in text and "TASLATION_LAUNCHER_DRY" in text
    assert '[ -t 0 ]' in text  # (a wait for a key only with a terminal on the input)
    assert not WINDOWS_FILES.search(text)


# ---------------------------------------------------------------- runs (a POSIX system with bash)
def _bash() -> str:
    return "/bin/bash" if Path("/bin/bash").exists() else shutil.which("bash")


def _folder(tmp_path: Path, name: str = "Taslation folder", python: int | None = 0, status: int = 0) -> Path:
    """A copy of the launcher in *name* (a space in it, as a person's folder may have), with stand-ins of the program
    files: ``python`` ending with *python* (None: no program files at all), ``taslation`` writing its arguments to
    started.txt and ending with *status*."""
    folder = tmp_path / name
    folder.mkdir()
    shutil.copy(LAUNCHER, folder / "TASlation.command")
    if python is not None:
        bin_dir = folder / ".venv" / "bin"
        bin_dir.mkdir(parents=True)
        (bin_dir / "python").write_text(f"#!/bin/sh\nexit {python}\n", "utf-8")
        (bin_dir / "taslation").write_text(f'#!/bin/sh\necho "$*" >> "{folder / "started.txt"}"\nexit {status}\n',
                                           "utf-8")
        for name in ("python", "taslation"):
            (bin_dir / name).chmod(0o755)
    return folder


def _run(path: Path, **env: str) -> subprocess.CompletedProcess:
    """The launcher at *path* run by bash as Terminal runs it, but with no terminal on its input (never a wait)."""
    environ = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(path.parent), **env}
    began = time.monotonic()
    done = subprocess.run([_bash(), str(path)], env=environ, capture_output=True, text=True, timeout=60,
                          stdin=subprocess.DEVNULL, cwd=path.parent.parent)
    assert time.monotonic() - began < 30  # (no wait for a key without a terminal)
    return done


@POSIX_BASH
def test_without_program_files_it_says_to_run_install_sh_in_two_lines_and_ends(tmp_path):
    folder = _folder(tmp_path, python=None)
    done = _run(folder / "TASlation.command")
    assert done.returncode == 1 and done.stdout == ""
    assert done.stderr.splitlines() == [
        MISSING, f'Run install.sh first (in Terminal: cd "{folder.resolve()}" && ./install.sh), and open '
                 "TASlation.command again after it."]


@POSIX_BASH
def test_program_files_whose_python_does_not_run_are_said_with_install_sh_again(tmp_path):
    folder = _folder(tmp_path, python=1)
    done = _run(folder / "TASlation.command")
    assert done.returncode == 1 and not (folder / "started.txt").exists()
    assert done.stderr.splitlines()[0] == NOT_RUNNING and "Run install.sh again (in Terminal: cd" in done.stderr


@POSIX_BASH
@pytest.mark.parametrize("status", [0, 1, 3])
def test_it_starts_taslation_gui_says_to_keep_the_window_and_passes_on_its_status(tmp_path, status):
    folder = _folder(tmp_path, status=status)
    done = _run(folder / "TASlation.command")
    assert done.returncode == status
    assert done.stdout.splitlines() == [START_LINE]
    assert (folder / "started.txt").read_text("utf-8") == "gui\n"
    ended = f"TASlation ended with exit status {status} (what it said is above)."
    assert done.stderr.splitlines() == ([ended] if status else [])


@POSIX_BASH
def test_through_symbolic_links_it_finds_its_own_folder(tmp_path):
    """A link to the launcher (the Finder opens the link's target; bash is given the link), a relative link to that
    link from another folder: each followed in turn, the program files of the real folder started."""
    folder = _folder(tmp_path)
    elsewhere = tmp_path / "Desktop"
    elsewhere.mkdir()
    first = elsewhere / "TASlation.command"
    first.symlink_to(folder / "TASlation.command")
    second = tmp_path / "Desktop" / "again.command"
    second.symlink_to(Path("TASlation.command"))  # (relative: to the link beside it)
    for link in (first, second):
        done = _run(link, TASLATION_LAUNCHER_DRY="1")
        assert done.returncode == 0 and not (folder / "started.txt").exists()
        assert done.stdout.splitlines() == [
            START_LINE, f'(TASLATION_LAUNCHER_DRY: nothing is started. The command: '
                        f'"{folder.resolve()}/.venv/bin/taslation" gui)']
    done = _run(second)
    assert done.returncode == 0 and (folder / "started.txt").read_text("utf-8") == "gui\n"


@POSIX_BASH
def test_with_a_terminal_on_its_input_it_waits_for_a_key_before_it_ends(tmp_path):
    """Where a person can press a key (a terminal on the input: a pseudo-terminal here), the launcher's message stays
    until a key is pressed; the key ends it."""
    import pty  # (POSIX alone)

    folder = _folder(tmp_path, python=None)
    main, side = pty.openpty()
    try:
        proc = subprocess.Popen([_bash(), str(folder / "TASlation.command")], stdin=side, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True,
                                env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")})
        time.sleep(1.0)
        assert proc.poll() is None  # (waiting for the key)
        os.write(main, b"x")
        out, err = proc.communicate(timeout=30)
    finally:
        os.close(main)
        os.close(side)
    assert proc.returncode == 1 and "Press any key to close this window." in out and err.splitlines()[0] == MISSING


# ================================================================ TASlation.sh: the start without a terminal
# (Linux's desktop entry and macOS's TASlation.app run it: `taslation.osys.start_entries`)
DESKTOP_LAUNCHER = ROOT / "TASlation.sh"
DESKTOP_MISSING = MISSING
DESKTOP_NOT_RUNNING = ("TASlation's program files here do not run: the Python they were made with is gone or was "
                       "replaced. Run install.sh again (in a terminal: cd \"{root}\" && ./install.sh).")


def _desktop_code() -> list[str]:
    lines = []
    for line in DESKTOP_LAUNCHER.read_text("utf-8").splitlines():
        if line.lstrip().startswith("#"):
            continue
        lines.append(re.sub(r"\s#\s.*$", "", line) if line.count('"') % 2 == 0 else line)
    return lines


@pytest.mark.parametrize("name", ["TASlation.sh", "update.sh"])
def test_the_other_scripts_are_bash_3_2_in_lf_with_their_executable_bit(name):
    raw = (ROOT / name).read_bytes()
    assert raw.startswith(b"#!/bin/bash\n") and b"\r" not in raw and raw.endswith(b"\n")
    assert "EXPERIMENTAL" in raw.decode("utf-8").split("\nset ", 1)[0]
    text = raw.decode("utf-8").replace('${1+"$@"}', "")  # (the one form of "$@" bash 3.2 takes under set -u)
    assert not [line for line in text.splitlines() if not line.lstrip().startswith("#") and BASH_4.search(line)]
    git = shutil.which("git")
    if git and (ROOT / ".git").exists():
        listed = subprocess.run([git, "ls-files", "-s", name], cwd=ROOT, capture_output=True, text=True,
                                timeout=60).stdout
        assert listed.startswith("100755 "), (name, listed)


def test_the_desktop_launcher_asks_for_nothing_and_runs_the_program_in_its_own_process():
    """None of `NEVER_RUN` (no osascript: on macOS TASlation.command says what lacks in its window), the box only of
    the desktop's own programs, TASlation started by exec (macOS: the permissions go to the program that runs it),
    TASLATION_STARTED_BY set for `taslation gui`, nothing of Windows'."""
    at_command = re.compile(r"(?:^|[;&|(`]|\bthen|\bdo|\belse|\|\|)\s*(?:exec\s+|command\s+|env\s+)?(%s)\b"
                            % "|".join(NEVER_RUN))
    code = _desktop_code()
    assert not [line for line in code if at_command.search(line.strip())]
    text = "\n".join(code)
    assert 'exec "$TASLATION" gui' in text and "TASLATION_STARTED_BY" in text and "TASLATION_LAUNCHER_DRY" in text
    assert '[ ! -t 2 ]' in text and "zenity" in text and "kdialog" in text and "xmessage" in text
    assert not WINDOWS_FILES.search(text)


def _desktop_folder(tmp_path: Path, python: int | None = 0) -> Path:
    folder = _folder(tmp_path, python=python)
    shutil.copy(DESKTOP_LAUNCHER, folder / "TASlation.sh")
    return folder


def _desktop_run(path: Path, path_dirs: str | None = None, **env: str) -> subprocess.CompletedProcess:
    environ = {"PATH": path_dirs or os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(path.parent), **env}
    return subprocess.run([_bash(), str(path)], env=environ, capture_output=True, text=True, timeout=60,
                          stdin=subprocess.DEVNULL, cwd=path.parent.parent)


@POSIX_BASH
@pytest.mark.skipif(sys.platform == "darwin", reason="Linux's session rule")
@pytest.mark.parametrize("session, said", [
    ({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}, None),
    ({"DISPLAY": ":1"}, None),
    ({"XDG_SESSION_TYPE": "wayland", "DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0"},
     "TASlation's window needs an X11 (Xorg) desktop session, and this is a Wayland session."),
    ({"WAYLAND_DISPLAY": "wayland-0"}, "TASlation's window needs an X11 (Xorg) desktop session, and this is a Wayland "
                                       "session."),
    ({}, "TASlation's window needs an X11 (Xorg) desktop session, and none was found here."),
])
def test_on_linux_the_desktop_launcher_starts_the_window_only_in_an_x11_session(tmp_path, session, said):
    folder = _desktop_folder(tmp_path)
    done = _desktop_run(folder / "TASlation.sh", TASLATION_LAUNCHER_DRY="1", **session)
    if said is None:
        assert done.returncode == 0 and done.stderr == ""
        assert done.stdout.splitlines() == [
            f'(TASLATION_LAUNCHER_DRY: nothing is started. The command: "{folder.resolve()}/.venv/bin/taslation" gui, '
            "TASLATION_STARTED_BY=desktop)"]
    else:
        assert done.returncode == 1 and done.stdout == "" and done.stderr.splitlines()[0] == said
        assert len(done.stderr.splitlines()) == 2


@POSIX_BASH
def test_the_desktop_launcher_says_missing_program_files_in_two_lines_and_in_a_box(tmp_path):
    """Without the program files: two lines with install.sh on stderr; with no terminal on stderr (a desktop's start),
    on Linux in the first box program there (a stand-in zenity here, which writes down what it was given)."""
    folder = _desktop_folder(tmp_path, python=None)
    done = _desktop_run(folder / "TASlation.sh", TASLATION_LAUNCHER_DRY="1", DISPLAY=":0")
    assert done.returncode == 1 and done.stdout == ""
    assert done.stderr.splitlines() == [DESKTOP_MISSING, f'Run install.sh first (in a terminal: cd "{folder.resolve()}"'
                                                         " && ./install.sh), then start TASlation again."]
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    box = tmp_path / "box.txt"
    (bin_dir / "zenity").write_text(f'#!/bin/sh\nprintf "%s|" "$@" > "{box}"\n', "utf-8")
    (bin_dir / "zenity").chmod(0o755)
    done = _desktop_run(folder / "TASlation.sh", f"{bin_dir}:/usr/bin:/bin", DISPLAY=":0")
    assert done.returncode == 1
    if sys.platform == "darwin":
        assert not box.exists()  # (no box program is run on macOS)
    else:
        args = box.read_text("utf-8").split("|")
        assert args[:3] == ["--error", "--title=TASlation", "--no-markup"]
        assert args[3] == f"--text={DESKTOP_MISSING}\n" + done.stderr.splitlines()[1]


@POSIX_BASH
def test_the_desktop_launcher_s_program_files_that_do_not_run_are_said(tmp_path):
    folder = _desktop_folder(tmp_path, python=1)
    done = _desktop_run(folder / "TASlation.sh", TASLATION_LAUNCHER_DRY="1", DISPLAY=":0")
    assert done.returncode == 1 and not (folder / "started.txt").exists()
    root = folder.resolve()
    assert " ".join(done.stderr.split()) == DESKTOP_NOT_RUNNING.format(root=root)


@POSIX_BASH
def test_the_desktop_launcher_starts_taslation_gui_in_its_folder_and_keeps_how_it_was_started(tmp_path):
    folder = _desktop_folder(tmp_path)
    taslation = folder / ".venv" / "bin" / "taslation"
    taslation.write_text(f'#!/bin/sh\necho "$* $TASLATION_STARTED_BY $(pwd -P)" >> "{folder / "started.txt"}"\n',
                         "utf-8")
    taslation.chmod(0o755)
    elsewhere = tmp_path / "Desktop"
    elsewhere.mkdir()
    (elsewhere / "TASlation.sh").symlink_to(folder / "TASlation.sh")
    done = _desktop_run(elsewhere / "TASlation.sh", DISPLAY=":0", TASLATION_STARTED_BY="app")
    assert done.returncode == 0, done.stderr
    assert (folder / "started.txt").read_text("utf-8") == f"gui app {folder.resolve()}\n"
