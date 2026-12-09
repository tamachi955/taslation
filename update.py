"""TASlation's update on Linux and macOS - EXPERIMENTAL, as the whole port is (docs/DEVELOPMENT.md, "Other operating
systems: where the port stands"). update.sh runs it with the program files' Python (``python -I -B update.py``); it does
what update.ps1 does on Windows, step for step and with the same guarantees, in English alone (as install.sh):

* Never unasked: run by a person (``./update.sh``, in a terminal in TASlation's folder), or by the window's Update now
  after it showed both versions (``--download --version X.Y.Z --wait-for PID --confirmed --restart``).
* The network is used only by check_update.py beside this script - the same program update.ps1 runs, unchanged: one
  small file (CHANGELOG.md's beginning) to find the newest version, then that version's ZIP from the tag's fixed
  address, over HTTPS to GitHub's hosts alone (every redirect checked), size-capped, three tries, the ZIP's every entry
  read back whole (its CRC) -, and only after a yes or with --download.
* Nothing of the archive runs before it is checked: it is unpacked as data (`unpack`: no entry outside the folder, no
  link, no device, at most `UNPACKED_CAP` bytes; each file's executable bit as the ZIP says), the copy in it must be a
  whole TASlation for these systems (`is_copy`: install.sh, pyproject.toml naming "taslation", the taslation package)
  of the version GitHub announced, and only then are its files copied over these and its install.sh run (as update.ps1
  runs the new install.ps1). What that install.sh downloads is pinned and checked as on the first install
  (engine-pin.json's sizes and SHA-256, the models' revisions and SHA-256: setup_models.py).
* A way back: the files the update replaces or deletes are kept in .previous first, with a note of their version and
  of the files it adds (the same note update.ps1 writes), and the translation program install.sh replaces goes to
  .previous/engine (TASLATION_UPDATING); ``./update.sh --back`` puts it all back.
* What is the person's stays: taslation.toml, .venv, models, engine and the files install.sh leaves here are never
  copied over (`KEPT_NAMES`: update.ps1's, and TASlation.app), the data folder (~/.taslation) is not touched, a git
  clone is refused (git updates it). Each file is replaced in one step (written beside it, then moved over it), so a
  script running from this folder - update.sh itself, which bash may still read - keeps the file it opened.

Options as update.ps1's, written the POSIX way: --from ZIP|FOLDER, --download [--version X.Y.Z], --back, --yes,
--dry-run, --wait-for PID, --confirmed, --restart [desktop|app|terminal] (how TASlation is started again: TASlation.sh
detached, as the desktop's menu starts it; TASlation.app through macOS's own `open`; or in this terminal, as
TASlation.command runs it). Its exit status: 0 done (or nothing to do), else what stopped it (install.sh's own).
Standard library only: it runs before the new version's packages are installed."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
VENV_PY = VENV / "bin" / "python"
CHECK_SCRIPT = ROOT / "check_update.py"
KEPT_NAMES = ("taslation.toml", ".venv", "models", "engine", ".engine-download", ".engine-new", ".engine-old", ".git",
              ".github", ".kv-cache-by-install", ".cache-ram-by-install", ".ollama-by-install",
              ".ollama-autostart-by-install", ".ollama-kept-by-install", ".previous", "TASlation.app")
PREVIOUS = ROOT / ".previous"
PREVIOUS_FILES = PREVIOUS / "files"
PREVIOUS_NOTE = PREVIOUS / "previous-version.txt"
PREVIOUS_ENGINE = PREVIOUS / "engine"
ENGINE_DIR = ROOT / "engine"
ENGINE_ASIDE = ROOT / ".engine-old"
ENGINE_STAMP = "engine-installed.json"  # setup_models.ENGINE_STAMP: a whole translation program has it
WAIT_FOR_S = 60  # how long --wait-for waits for TASlation to close (update.ps1's $WaitForS)
START_WATCH_S = 10  # how long a TASlation started again is watched for an end at once
UPDATE_VARIABLES = ("TASLATION_UPDATING", "TASLATION_UPDATE_PAUSE")  # the update's own: not given to that TASlation
UNPACKED_CAP = 400 << 20  # bytes: what a ZIP of the repository may unpack to (it is a few MB)
RESTART_WAYS = ("desktop", "app", "terminal")
_VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
_NOTE_LINE = re.compile(r"^(version|kept|to|added): (.+)$")


class Stop(Exception):
    """The update stops: its words, then "Nothing was changed." where nothing was."""

    def __init__(self, text: str, changed: bool = False, code: int = 1):
        super().__init__(text)
        self.changed = changed
        self.code = code


# ---------------------------------------------------------------- what is said and asked
def say(text: str = "") -> None:
    print(text, flush=True)


def info(text: str) -> None:
    say(f"  {text}")


def ok(text: str) -> None:
    say(f"  ok: {text}")


def plan(text: str) -> None:
    say(f"  dry run, would: {text}")


def interactive() -> bool:
    return sys.stdin is not None and sys.stdin.isatty()


def confirm(args: argparse.Namespace, question: str, default_yes: bool = False) -> bool:
    """update.ps1's Confirm-Choice: --yes and a dry run answer yes, a run without a console no, Enter the default."""
    hint = "[Y/n]" if default_yes else "[y/N]"
    if args.yes:
        info(f"{question} {hint} y (--yes)")
        return True
    if args.dry_run:
        info(f"{question} {hint} (dry run: would ask; counted as y)")
        return True
    if not interactive():
        info(f"{question} {hint} n (no console to ask)")
        return False
    try:
        answer = input(f"  {question} {hint} ").strip().lower()
    except EOFError:
        return False
    words = ("y", "yes", "ｙ", "ｙｅｓ", "はい")  # (also what a Japanese input method gives)
    return answer in words or (default_yes and answer == "")


# ---------------------------------------------------------------- the copies and their versions
def version_text(folder: Path) -> str:
    try:
        for line in (folder / "pyproject.toml").read_text("utf-8").splitlines():
            found = re.match(r'^\s*version\s*=\s*"([^"]+)"', line)
            if found:
                return found.group(1)
    except (OSError, UnicodeDecodeError):
        pass
    return ""


def version_of(text: str) -> tuple[int, int, int] | None:
    if not _VERSION.match(text or ""):
        return None
    x, y, z = text.split(".")
    return int(x), int(y), int(z)


def is_copy(folder: Path) -> bool:
    """A folder that holds a whole TASlation for these systems: install.sh, the package, pyproject.toml naming it."""
    if not (folder / "install.sh").is_file() or not (folder / "taslation" / "__init__.py").is_file():
        return False
    try:
        text = (folder / "pyproject.toml").read_text("utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return re.search(r'^\s*name\s*=\s*"taslation"', text, re.M) is not None


def find_copy(folder: Path) -> Path | None:
    """The copy in *folder*: the folder itself, or the one folder in it that is one (GitHub's ZIP holds one)."""
    if is_copy(folder):
        return folder
    try:
        inside = [p for p in folder.iterdir() if p.is_dir() and not p.is_symlink() and is_copy(p)]
    except OSError:
        return None
    return inside[0] if len(inside) == 1 else None


def version_line(folder: Path) -> tuple[str, str, float | None]:
    """The version, the text update.ps1 shows for it (with the date of the newest program file), that date."""
    version = version_text(folder) or "?"
    newest = None
    for path in (folder / "taslation").rglob("*.py"):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        newest = mtime if newest is None or mtime > newest else newest
    if newest is None:
        return version, version, None
    return version, f"{version}, files dated {time.strftime('%Y-%m-%d', time.localtime(newest))}", newest


def files_of(folder: Path) -> dict[str, Path]:
    """The files of *folder* by their path in it ("/" between parts), the kept names at the top and Python's caches
    left out; a link is no file of a copy."""
    found: dict[str, Path] = {}
    for top, dirs, names in os.walk(folder):
        rel_top = Path(top).relative_to(folder)
        if rel_top.parts and (rel_top.parts[0] in KEPT_NAMES or rel_top.parts[0].endswith(".egg-info")):
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            rel = (rel_top / name).as_posix()
            if not rel_top.parts and (name in KEPT_NAMES or name.endswith(".egg-info")):
                continue
            path = Path(top) / name
            if path.is_symlink() or not path.is_file():
                continue
            found[rel] = path
    return found


def safe_rel(rel: str) -> bool:
    """A path the note of .previous names: inside this folder, never one of the kept names."""
    if not rel or rel.startswith("/") or "\\" in rel or "\0" in rel:
        return False
    parts = rel.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return False
    return parts[0] not in KEPT_NAMES


# ---------------------------------------------------------------- unpacking a ZIP as data
def unpack(zip_path: Path, target: Path, cap: int = UNPACKED_CAP) -> None:
    """*zip_path* unpacked into *target* (which exists): every entry checked before anything is written - its name
    inside the folder (no absolute path, no "..", no drive or backslash), a plain file or folder (no link, no device:
    the mode a Unix-made ZIP keeps), the whole no more than *cap* bytes. A file gets its executable bit where the ZIP
    keeps one (install.sh, update.sh, the launchers), else none. Stop where an entry is refused."""
    try:
        with zipfile.ZipFile(zip_path) as z:
            members = z.infolist()
            total = 0
            for m in members:
                name = m.filename
                parts = name.rstrip("/").split("/")
                if (not name or name.startswith("/") or "\\" in name or "\0" in name or ":" in parts[0]
                        or any(p in ("..", ".") for p in parts) or "" in parts):
                    raise Stop(f"the ZIP holds an entry outside its folder ({name!r}): it is not unpacked.")
                kind = stat.S_IFMT(m.external_attr >> 16) if m.create_system == 3 else 0
                if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
                    raise Stop(f"the ZIP holds a link or a special file ({name}): it is not unpacked.")
                total += m.file_size
                if total > cap:
                    raise Stop("the ZIP unpacks to more than a copy of TASlation holds: it is not unpacked.")
            for m in members:
                out = target.joinpath(*m.filename.rstrip("/").split("/"))
                if m.is_dir():
                    out.mkdir(parents=True, exist_ok=True)
                    continue
                out.parent.mkdir(parents=True, exist_ok=True)
                with z.open(m) as src, open(out, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                executable = m.create_system == 3 and (m.external_attr >> 16) & 0o111
                os.chmod(out, 0o755 if executable else 0o644)
    except Stop:
        raise
    except (zipfile.BadZipFile, OSError, EOFError, NotImplementedError, ValueError) as e:
        raise Stop(f"the ZIP could not be unpacked: {e}") from None


# ---------------------------------------------------------------- the note of .previous
def save_previous(replaced: list[str], added: list[str], now: tuple[str, str, float | None], next_version: str) -> None:
    if PREVIOUS.exists():
        shutil.rmtree(PREVIOUS)
    PREVIOUS_FILES.mkdir(parents=True)
    for rel in replaced:
        target = PREVIOUS_FILES / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, target)
    when = time.strftime("%Y-%m-%d %H:%M")
    lines = [f"TASlation {now[1]}, kept on {when} before the update to {next_version}.",
             "./update.sh --back puts these files back and deletes the files that update added.",
             f"version: {now[0]}", f"kept: {when}", f"to: {next_version}"]
    lines += [f"added: {rel}" for rel in added]
    PREVIOUS_NOTE.write_text("\n".join(lines) + "\n", "utf-8")


def read_note() -> dict | None:
    if not PREVIOUS_NOTE.is_file() or not PREVIOUS_FILES.is_dir():
        return None
    note = {"version": "", "kept": "", "to": "", "added": []}
    try:
        lines = PREVIOUS_NOTE.read_text("utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    for line in lines:
        found = _NOTE_LINE.match(line)
        if not found:
            continue
        key, value = found.group(1), found.group(2).strip()
        if key == "added":
            if safe_rel(value.replace("\\", "/")):
                note["added"].append(value.replace("\\", "/"))
        else:
            note[key] = value
    return note if note["version"] else None


def go_back_advice() -> None:
    note = read_note()
    if note is None:
        return
    say()
    say(f"To go back to TASlation {note['version']}, run this in a terminal:")
    say(f'  cd "{ROOT}" && ./update.sh --back')
    say("It puts back the program files kept in the folder .previous.")


# ---------------------------------------------------------------- files put in place
def put_file(source: Path, target: Path) -> None:
    """*source* over *target* in one step: written beside it, then moved over it (a running script keeps the file it
    opened), with *source*'s mode."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.update-new")
    shutil.copyfile(source, temporary)
    os.chmod(temporary, stat.S_IMODE(source.stat().st_mode))
    os.replace(temporary, target)


def remove_empty_folders(rels: list[str]) -> None:
    folders = sorted({str(Path(rel).parent) for rel in rels if Path(rel).parent != Path(".")}, key=len, reverse=True)
    for rel in folders:
        parts = Path(rel).parts
        for n in range(len(parts), 0, -1):
            folder = ROOT.joinpath(*parts[:n])
            if not folder.is_dir():
                continue
            left = [p for p in folder.iterdir() if p.name != "__pycache__"]
            if left:
                break
            shutil.rmtree(folder, ignore_errors=True)


# ---------------------------------------------------------------- TASlation running, waited for, started again
def running(root: Path = ROOT) -> list[tuple[int, str]]:
    """The processes that run from this folder's program files (the window, a batch): those that run the old files.
    Linux: each process's command line in /proc; macOS: ``ps``. This process and its parent are left out."""
    prefix = str(root / ".venv") + "/"
    mine = {os.getpid(), os.getppid()}
    found: list[tuple[int, str]] = []
    proc = Path("/proc")
    if sys.platform.startswith("linux") and proc.is_dir():
        for entry in proc.iterdir():
            if not entry.name.isdigit() or int(entry.name) in mine:
                continue
            try:
                argv = (entry / "cmdline").read_bytes().split(b"\0")[:2]
            except OSError:
                continue
            words = [os.fsdecode(word) for word in argv]
            if any(word.startswith(prefix) for word in words):
                found.append((int(entry.name), Path(words[0]).name))
        return found
    try:
        listed = subprocess.run(["/bin/ps", "-axww", "-o", "pid=", "-o", "command="], capture_output=True, text=True,
                                timeout=20, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return found
    for line in listed.splitlines():
        pid_text, _, command = line.strip().partition(" ")
        if pid_text.isdigit() and int(pid_text) not in mine and prefix in command:
            found.append((int(pid_text), command.split(" ")[0].rsplit("/", 1)[-1]))
    return found


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def wait_for(pid: int, wait_s: float = WAIT_FOR_S) -> None:
    if not alive(pid):
        return
    info(f"Waiting for TASlation (process {pid}) to close ...")
    end = time.monotonic() + wait_s
    while alive(pid) and time.monotonic() < end:
        time.sleep(0.25)
    if alive(pid):
        raise Stop(f"TASlation (process {pid}) did not close within {int(wait_s)} seconds. Close it and run "
                   "./update.sh again.")


def start_again(how: str, dry_run: bool) -> bool:
    """TASlation started again, *how*: "desktop" (TASlation.sh in a session of its own, as the desktop's menu starts
    it; watched `START_WATCH_S` for an end at once), "app" (TASlation.app through macOS's own ``open``: LaunchServices
    starts it as a double-click does, so that the same Python is asked for the permissions) or "terminal" (in this
    terminal, as TASlation.command runs it: this process becomes TASlation). Whether it started."""
    say()
    say("Starting TASlation again")
    env = {k: v for k, v in os.environ.items() if k not in UPDATE_VARIABLES}
    if how == "app":
        bundle = ROOT / "TASlation.app"
        if dry_run:
            plan(f'/usr/bin/open "{bundle}"')
            return True
        if not bundle.is_dir():
            say(f"  TASlation could not be started: {bundle} is not there. Start it with TASlation.command.")
            return False
        done = subprocess.run(["/usr/bin/open", str(bundle)], env=env, check=False)
        if done.returncode != 0:
            say(f"  TASlation could not be started (open ended with {done.returncode}). Start it with "
                "TASlation.command.")
            return False
        ok("TASlation started")
        return True
    taslation = VENV / "bin" / "taslation"
    if how == "terminal":
        if dry_run:
            plan(f'"{taslation}" gui, in this terminal')
            return True
        if not os.access(taslation, os.X_OK):
            say(f"  TASlation could not be started: {taslation} is not there.")
            return False
        say("TASlation runs in this window: keep it open while you use TASlation - closing it quits TASlation.")
        sys.stdout.flush()
        os.chdir(ROOT)
        os.execve(str(taslation), [str(taslation), "gui"], env)
    launcher = ROOT / "TASlation.sh"
    if dry_run:
        plan(f'/bin/bash "{launcher}", on its own')
        return True
    try:
        started = subprocess.Popen(["/bin/bash", str(launcher)], cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True)
    except OSError as e:
        say(f"  TASlation could not be started: {e.strerror or e}")
        return False
    try:
        _out, err = started.communicate(timeout=START_WATCH_S)
    except subprocess.TimeoutExpired:
        started.stderr.close()
        ok("TASlation started")
        return True
    if started.returncode != 0:
        said = " ".join((err or b"").decode("utf-8", "replace").split())
        say(f"  TASlation did not start: it ended at once (exit code {started.returncode}). {said}".rstrip())
        return False
    ok("TASlation started")
    return True


# ---------------------------------------------------------------- GitHub (check_update.py)
def venv_python_runs() -> bool:
    try:
        done = subprocess.run([str(VENV_PY), "-I", "-c", "print(6 * 7)"], capture_output=True, text=True, timeout=60,
                              check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0 and done.stdout.strip() == "42"


def ask_github() -> dict | None:
    """check_update.py's answer (its one line of JSON), None where it gave none."""
    import json

    try:
        done = subprocess.run([str(VENV_PY), "-I", str(CHECK_SCRIPT), "check"], capture_output=True, text=True,
                              timeout=60, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = [line.strip() for line in done.stdout.splitlines() if line.strip().startswith("{")]
    if not lines:
        return None
    try:
        answer = json.loads(lines[-1])
    except ValueError:
        return None
    return answer if isinstance(answer, dict) else None


def download(version: str, folder: Path) -> Path | None:
    """That version's ZIP downloaded by check_update.py into *folder*; its own lines (progress, tries, why it did not
    come) reach the terminal as it writes them."""
    try:
        done = subprocess.run([str(VENV_PY), "-I", str(CHECK_SCRIPT), "download", "--version", version, "--to",
                               str(folder)], stdout=subprocess.DEVNULL, check=False)
    except OSError as e:
        info(f"check_update.py did not run: {e.strerror or e}")
        return None
    zip_path = folder / f"taslation-{version}.zip"
    return zip_path if done.returncode == 0 and zip_path.is_file() else None


def from_github(args: argparse.Namespace, state: dict) -> Path:
    """The newest version on GitHub (or --version), agreed to and downloaded: the ZIP's path; state["announced"] is
    the version it must hold."""
    if (ROOT / ".git").exists():
        raise Stop("this folder is a git clone: update it with git (git pull), not from GitHub's ZIP.")
    now_text = version_text(ROOT)
    now = version_of(now_text)
    if now is None:
        raise Stop(f"the version of this TASlation could not be read from pyproject.toml ({now_text}).")
    if args.dry_run:
        if args.version:
            plan(f"take version {args.version}, without asking GitHub which is the newest (only if it is newer than "
                 f"{now_text})")
        else:
            plan("ask GitHub for the newest version: .venv/bin/python -I check_update.py check (one small file, "
                 "CHANGELOG.md)")
            plan("show both versions and what changed")
        if not args.confirmed:
            plan(f"ask: Update this TASlation from {now_text} to <that version>?")
        plan("download its ZIP into a temporary folder: .venv/bin/python -I check_update.py download --version "
             "<that version> --to <that folder>")
        plan("check that the ZIP holds that version, then update from it as with --from:")
        plan("keep the files the update replaces or deletes in .previous, with a note of this version "
             "(./update.sh --back)")
        plan("copy the new files over these and run install.sh")
        raise Stop("Dry run finished; nothing was changed.", code=0)
    if not CHECK_SCRIPT.is_file():
        raise Stop("check_update.py is not in this folder. Download the ZIP yourself and give it with --from.")
    if not venv_python_runs():
        raise Stop("looking on GitHub needs the program files' Python (.venv/bin/python), which does not run here. "
                   "Download the ZIP yourself and give it with --from.")
    target = args.version
    asked = False
    if not target:
        info("Asking GitHub for the newest version (one small file) ...")
        answer = ask_github()
        if answer is None:
            raise Stop("check_update.py gave no answer. Download the ZIP yourself and give it with --from.")
        if answer.get("result") == "could not ask":
            raise Stop(f"GitHub could not be asked: {answer.get('reason', '')} Download the ZIP yourself and give "
                       "it with --from.")
        info(f"this one:   {now_text}")
        info(f"the newest: {answer.get('newest')}, of {answer.get('date')}")
        if answer.get("result") != "newer":
            raise Stop("This TASlation is the newest version. Nothing was changed.", code=0)
        info("What changed since this one:")
        for line in str(answer.get("changes", "")).split("\n"):
            say(f"    {line}")
        target = str(answer.get("newest", ""))
        if not args.confirmed and not confirm(args, f"Update this TASlation from {now_text} to {target}?", True):
            raise Stop("Nothing was changed.")
        asked = True
    following = version_of(target)
    if following is None:
        raise Stop(f"{target} is no version number (X.Y.Z).")
    if following <= now:
        raise Stop(f"TASlation {target} is not newer than this one ({now_text}): there is nothing to update.")
    if not asked and not args.confirmed and not confirm(args, f"Update this TASlation from {now_text} to {target}?",
                                                        True):
        raise Stop("Nothing was changed.")
    say()
    say(f"Downloading TASlation {target} from GitHub")
    folder = Path(tempfile.mkdtemp(prefix="taslation-download-"))
    state["download_dir"] = folder
    zip_path = download(target, folder)
    if zip_path is None:
        raise Stop("the ZIP did not download (what went wrong is said above). Download it yourself and give it with "
                   "--from.")
    ok("downloaded")
    state["announced"] = target
    return zip_path


def ask_source(args: argparse.Namespace) -> str:
    if args.source:
        return args.source
    if args.yes or args.dry_run or not interactive():
        info("Give the new copy with --from <the ZIP or folder>, or --download for the newest version on GitHub, or "
             "run ./update.sh and answer its questions.")
        raise Stop("", code=1)
    downloads = Path.home() / "Downloads"
    offered = None
    try:
        zips = sorted(downloads.glob("taslation*.zip"), key=lambda p: p.stat().st_mtime)
        offered = str(zips[-1]) if zips else None
    except OSError:
        offered = None
    question = "Where is the new TASlation? A ZIP file or its folder"
    question += f"; Enter: {offered}" if offered else ""
    try:
        answer = input(f"  {question} ").strip().strip("'\"").strip()
    except EOFError:
        answer = ""
    if not answer and offered:
        return offered
    if not answer:
        raise Stop("no new copy given.")
    return answer


# ---------------------------------------------------------------- --back
def back(args: argparse.Namespace) -> int:
    say()
    say("Going back to the earlier version")
    if (ROOT / ".git").exists():
        raise Stop("this folder is a git clone: go back to an earlier version with git (git checkout), not with "
                   "--back.")
    note = read_note()
    if note is None:
        raise Stop("no earlier version is kept here (no .previous folder from an update): there is nothing to go back "
                   "to.")
    now = version_line(ROOT)
    kept = files_of(PREVIOUS_FILES)
    added = sorted(rel for rel in note["added"] if (ROOT / rel).is_file())
    info(f"this one: {now[1]}")
    info(f"kept:     {note['version']}, kept on {note['kept']} before the update to {note['to']}")
    info(f"{len(kept)} files to put back; {len(added)} files that update added to delete.")
    engine_back = (PREVIOUS_ENGINE / ENGINE_STAMP).is_file()
    if engine_back:
        info("The translation program that update replaced is put back too.")
    info("Kept as they are: taslation.toml, .venv (what the newer version installed into it stays), models and your "
         "data folder.")
    if not args.confirmed and not confirm(args, f"Go back to TASlation {note['version']}?", True):
        raise Stop("Nothing was changed.")
    if args.dry_run:
        for rel in sorted(kept):
            plan(f"put back {rel}")
        for rel in added:
            plan(f"delete {rel}")
        if engine_back:
            plan(f"put back the translation program kept in {PREVIOUS_ENGINE} as {ENGINE_DIR}")
        plan("remove the folder .previous")
        raise Stop("Dry run finished; nothing was changed.", code=0)
    done = 0
    try:
        for rel in sorted(kept):
            put_file(kept[rel], ROOT / rel)
            done += 1
        for rel in added:
            (ROOT / rel).unlink()
        remove_empty_folders(added)
        if engine_back:
            if ENGINE_ASIDE.exists():
                shutil.rmtree(ENGINE_ASIDE)
            aside = ENGINE_DIR.exists()
            if aside:
                os.replace(ENGINE_DIR, ENGINE_ASIDE)
            try:
                os.replace(PREVIOUS_ENGINE, ENGINE_DIR)
            except OSError:
                if aside:
                    os.replace(ENGINE_ASIDE, ENGINE_DIR)
                raise
            if aside:
                shutil.rmtree(ENGINE_ASIDE, ignore_errors=True)
            ok("translation program put back")
    except OSError as e:
        say(f"  error: {e}")
        say(f"  {done} files were put back before it stopped; .previous is kept. Close what uses this folder and run "
            "./update.sh --back again.")
        return 1
    shutil.rmtree(PREVIOUS, ignore_errors=True)
    ok(f"{done} files put back, {len(added)} deleted; .previous removed")
    say()
    say(f"TASlation is back at {note['version']}.")
    info("What the newer version's installation added to .venv stays. If TASlation does not start, run ./install.sh.")
    if args.restart and not start_again(args.restart, False):
        return 1
    return 0


# ---------------------------------------------------------------- the update
def run_install() -> int:
    """The new install.sh, run as update.ps1 runs the new install.ps1 (TASLATION_UPDATING: PyTorch's build kept, the
    translation program it replaces kept in .previous/engine): its exit status."""
    env = dict(os.environ, TASLATION_UPDATING="1")
    try:
        return subprocess.run(["/bin/bash", str(ROOT / "install.sh")], cwd=str(ROOT), env=env, check=False).returncode
    except OSError as e:
        say(f"  install.sh did not run: {e.strerror or e}")
        return 1


def update(args: argparse.Namespace, state: dict) -> int:
    say()
    say("The new copy")
    from_hub = bool(args.download)
    if not args.download and not args.source and interactive() and not args.yes and not args.dry_run:
        if (ROOT / ".git").exists():
            info("This folder is a git clone: update it with git (git pull), or give a copy you downloaded yourself.")
        elif not CHECK_SCRIPT.is_file() or not venv_python_runs():
            info("Looking on GitHub needs the program files' Python (.venv), which does not run here: give a copy you "
                 "downloaded yourself.")
        else:
            from_hub = confirm(args, "Look on GitHub for the newest version and download it?")
    source_text = str(from_github(args, state)) if from_hub else ask_source(args)
    source = Path(os.path.expanduser(source_text))
    if not source.exists():
        raise Stop(f"there is no file or folder {source}.")
    source = source.resolve()
    where = source
    if source.is_file():
        if source.suffix.lower() != ".zip":
            raise Stop(f"{source} is neither a ZIP file nor a folder.")
        temp = Path(tempfile.mkdtemp(prefix="taslation-update-"))
        state["temp"] = temp
        unpack(source, temp)
        where = temp
    new = find_copy(where)
    if new is None:
        raise Stop(f"{source} holds no TASlation for Linux and macOS (no install.sh, pyproject.toml and taslation "
                   "folder in it).")
    new = new.resolve()
    if new == ROOT:
        raise Stop("that is this folder itself. Give the ZIP you downloaded, or the folder you unpacked it into.")
    if ROOT.is_relative_to(new):
        raise Stop(f"{new} holds this folder; give the new copy itself.")
    nested = new.is_relative_to(ROOT)
    now = version_line(ROOT)
    following = version_line(new)
    info(f"this one: {now[1]}")
    info(f"the new:  {following[1]}")
    if state.get("announced") and following[0] != state["announced"]:
        raise Stop(f"the ZIP from GitHub holds version {following[0]}, not {state['announced']} as GitHub said.")
    older = now[2] is not None and following[2] is not None and (
        time.localtime(following[2])[:3] < time.localtime(now[2])[:3])
    if older:
        info("The new copy is OLDER than this one.")
    new_files = files_of(new)
    old_files = {rel: path for rel, path in files_of(ROOT).items() if rel.startswith("taslation/")}
    gone = sorted(rel for rel in old_files if rel not in new_files)
    replaced = sorted([rel for rel in new_files if (ROOT / rel).is_file()] + gone)
    added = sorted(rel for rel in new_files if not (ROOT / rel).exists())
    keep_previous = now[0] != following[0]
    info(f"{len(new_files)} files to copy over these; {len(gone)} program files the new version no longer has to "
         "delete.")
    info("Kept as they are: taslation.toml, .venv, models and your data folder.")
    if keep_previous:
        info(f"The {len(replaced)} files it replaces or deletes are kept in the folder .previous first (./update.sh "
             f"--back goes back to {now[0]}).")
    else:
        info("The new copy is the same version as this one: the earlier version kept in .previous, if any, stays as "
             "it is.")
    if not from_hub and not args.confirmed and not confirm(args, f"Update this TASlation to {following[1]}?",
                                                           not older):
        raise Stop("Nothing was changed.")
    say()
    say("Copying")
    if args.dry_run:
        if keep_previous:
            plan(f"keep the {len(replaced)} files it replaces or deletes in .previous, with a note of {now[0]} and of "
                 f"the {len(added)} files it adds (the .previous of an earlier update goes)")
        for rel in sorted(new_files):
            plan(f"copy {rel}")
        for rel in gone:
            plan(f"delete {rel}")
        plan("run install.sh")
        if args.restart:
            plan("start TASlation again when the installation got to its end")
        raise Stop("Dry run finished; nothing was changed.", code=0)
    if keep_previous:
        try:
            save_previous(replaced, added, now, following[0])
        except OSError as e:
            shutil.rmtree(PREVIOUS, ignore_errors=True)
            raise Stop(f"the files of this version could not be kept in .previous: {e}") from None
        ok(f"{len(replaced)} files of {now[0]} kept in .previous")
    copied = 0
    try:
        for rel in sorted(new_files):
            put_file(new_files[rel], ROOT / rel)
            copied += 1
        for rel in gone:
            (ROOT / rel).unlink()
        remove_empty_folders(gone)
    except OSError as e:
        say(f"  error: {e}")
        say(f"  {copied} files were copied before it stopped. Close what uses this folder and run ./update.sh again.")
        if from_hub:
            state["keep_download"] = True
            say(f"  The ZIP downloaded from GitHub is kept for it: {source}")
        go_back_advice()
        return 1
    ok(f"{copied} files copied, {len(gone)} deleted")
    if nested:
        info(f"The folder {new.name} inside this one is not needed any more; you can delete it.")
    say()
    say("Install")
    info("install.sh now checks what the new version needs, and asks before any download.")
    code = run_install()
    if code != 0:
        if from_hub:
            state["keep_download"] = True
            say()
            say(f"The ZIP downloaded from GitHub is kept for that: {source}")
        if args.restart:
            say("TASlation is not started again: the installation did not get to its end.")
        go_back_advice()
        return code
    if args.restart and not start_again(args.restart, False):
        go_back_advice()
        return 1
    return 0


# ---------------------------------------------------------------- start
def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="./update.sh", description="Update TASlation in this folder (Linux, macOS).")
    p.add_argument("--from", dest="source", default="", help="the new copy: a ZIP file or a folder")
    p.add_argument("--download", action="store_true", help="the newest version on GitHub (or --version)")
    p.add_argument("--version", default="", help="with --download: the version to download, X.Y.Z")
    p.add_argument("--back", action="store_true", help="go back to the version kept in .previous")
    p.add_argument("--yes", action="store_true", help="no question (unattended runs and checks)")
    p.add_argument("--dry-run", action="store_true", help="say what would be done; change nothing")
    p.add_argument("--wait-for", type=int, default=0, metavar="PID", help="wait for this TASlation to close first")
    p.add_argument("--confirmed", action="store_true", help="the update was agreed to already (Update now)")
    p.add_argument("--restart", nargs="?", const="", default=None, choices=("",) + RESTART_WAYS,
                   help="start TASlation again when the installation got to its end")
    return p


def default_restart() -> str:
    return "terminal" if sys.platform == "darwin" else "desktop"


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.restart == "":
        args.restart = default_restart()
    state: dict = {}
    say("TASlation update (EXPERIMENTAL on Linux and macOS)")
    info(f"folder: {ROOT}")
    if args.dry_run:
        info("DRY RUN: nothing is copied, deleted, run or asked of GitHub.")
    code = 1
    try:
        if not is_copy(ROOT):
            raise Stop("this folder holds no TASlation to update. Run ./update.sh in the TASlation folder.")
        if sum(map(bool, (args.source, args.download, args.back))) > 1:
            raise Stop("give one of --from, --download and --back.")
        if args.version and not args.download:
            raise Stop("--version goes with --download.")
        if args.version and version_of(args.version) is None:
            raise Stop(f"--version must be written X.Y.Z (digits only), not {args.version}.")
        if args.wait_for > 0:
            if args.dry_run:
                plan(f"wait up to {WAIT_FOR_S} seconds for TASlation (process {args.wait_for}) to close")
            else:
                wait_for(args.wait_for)
        found = [] if args.dry_run else running()
        for _ in range(10 if args.wait_for > 0 and not args.dry_run else 0):
            if not found:
                break
            time.sleep(0.5)
            found = running()
        if found:
            names = ", ".join(f"{name} (pid {pid})" for pid, name in found)
            raise Stop(f"TASlation is running from this folder: {names}. Close it (and any batch) and run ./update.sh "
                       "again.")
        code = back(args) if args.back else update(args, state)
    except Stop as stop:
        text = str(stop)
        if stop.code == 0:
            say()
            say(text)
        elif text == "Nothing was changed.":
            say()
            say(text)
        elif text:
            say(f"  error: {text}")
            say()
            say("Nothing was changed.")
        code = stop.code
    except KeyboardInterrupt:
        say()
        say("Stopped.")
        go_back_advice()
        code = 130
    finally:
        if state.get("temp"):
            shutil.rmtree(state["temp"], ignore_errors=True)
        if state.get("download_dir") and not state.get("keep_download"):
            shutil.rmtree(state["download_dir"], ignore_errors=True)
    if os.environ.get("TASLATION_UPDATE_PAUSE") == "1" and interactive() and not args.yes:
        say()
        try:
            input("Press Enter to close this window ")
        except EOFError:
            pass
    return code


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.default_int_handler)
    sys.exit(main())
