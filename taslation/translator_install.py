"""The translation model a target language needs, installed one at a time ("exclusive"): PLaMo 3 Translate 2B by
default, Qwen3.5 4B for the two languages PLaMo does not cover (`translate.models.model_for_language`). When the
language changes so that the other one is needed, TASlation offers to download it and to remove the one no longer
needed, so that only one takes room on the disk.

Each model is one GGUF file, pinned in `translate.models` (repository, revision, file, SHA-256 and size: one copy of
each pin, there), kept at ``<models dir>\\translators\\<folder>\\<file>`` (`translate.models.model_path`), where the
translation program TASlation starts reads it (`taslation.llama_server`). A model is installed when its file is there
with its pinned size (`translate.models.installed_ids`); the full SHA-256 is checked when it is downloaded, not at
every start. Every file under ``translators`` is TASlation's own: it put it there, and it removes it when the other
model takes its place (`remove_model`), with the folder it is in.

What is here does not use the network. The download itself is `setup_models.py`'s, the one script of TASlation that
does: the window and the command line run it in a process of its own (`Installer`), read what it says on the way
(`progress_line`, `parse_progress`) and can stop it; it leaves nothing half done (a ``.part`` file, and a model file
that came in during an install that was stopped, are removed).

`record_path` (``translator_models.json`` in the data folder) keeps the licences agreed to, with when and where
(PLaMo's is asked again when its texts change). Before 2.0.0 it also listed the models TASlation had put into Ollama
(``"installed"``); install.ps1 removes those from Ollama once (its migration) and empties that table.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .atomic import write_atomic
from .translate.models import (AUTO, MODELS, PLAMO, QWEN, TRANSLATORS_DIRNAME, TranslatorModel, by_id, model_file,
                               model_for_language, model_path, wanted_name)

# PLaMo's licence, in the two languages its repository has it in (path in the repository, sha256, file name kept beside
# the model): the texts at the pinned revision (`translate.models.PLAMO`), "Established on February 25, 2025 / Revised
# on November 9, 2026 / Revised on November 17, 2026"
PLAMO_LICENCE = "plamo-community-license"
PLAMO_LICENCE_REVISED = "November 17, 2026"  # the revision the summaries below describe (`PLAMO_TERMS`, the window's)
PLAMO_LICENCE_FILES = (
    ("LICENSE/en", "0a91796807d0f1641a0543f2ace9a973190d3acd71a6336251988af410d6c2f7", "PLaMo-Community-License-en.txt"),
    ("LICENSE/ja", "835e967f5a744c4a337e474f9f23a4cb879a6ac442fcc3e3a557df07d561c68a", "PLaMo-Community-License-ja.txt"),
)
PLAMO_LICENCE_URLS = ("https://plamo.preferredai.jp/info/plamo-community-license-en",
                      "https://plamo.preferredai.jp/info/plamo-community-license-ja")
# the licence's article 4 (1) (ii), for whoever provides the model or a model made from it to others: in the window
# (About) and the README
CREDIT = "Built with PLaMo"
# what the person agrees to, in plain words, with the articles of the revised text (the console's; the window's is in
# its language, locales/features/translator_models.py; install.ps1 has its own copy)
PLAMO_TERMS = f"""TASlation translates with PLaMo 3 Translate 2B by Preferred Networks (PFN), about 1.8 GB, into every
language but Portuguese (Brazil) and Turkish. Its licence is the PLaMo Community License, as revised on
{PLAMO_LICENCE_REVISED}:
  * personal and other non-commercial use is free, with no registration;
    commercial use needs registering with PFN first (article 3);
  * you must be 18 or older (or of age where you live), or have a parent's or guardian's consent (article 2);
  * you are responsible for having the rights to what you put into it and to what comes out of it;
    the licence gives no rights to other people's works (article 9);
  * a translation made with it may be published without a note that it is PLaMo's output, but one
    published as all or a large part of a book or another long publication must say that PLaMo was
    used; when you give a translation to someone or make it public for training or in a form usable
    for training, you must tell them that models trained on it fall under this licence (article 5);
  * the model comes as is, without any warranty; how you use it is your responsibility (article 7).
The full licence, in English and in Japanese:
  {PLAMO_LICENCE_URLS[0]}
  {PLAMO_LICENCE_URLS[1]}"""

RECORD_FILE = "translator_models.json"
PROGRESS_PREFIX = "@taslation "  # a line of setup_models.py --progress: this, then one JSON object
CANCELLED = 3  # setup_models.py's exit code for an install that was stopped (nothing left behind)
NO_ROOM = 4  # ... for too little disk space (nothing downloaded)
# ... for a download the server refused or no longer has (HTTP `REFUSED_HTTP`): trying again does not help, a newer
# TASlation that names the current file does (install.ps1 says so, and the window)
REFUSED = 5
REFUSED_HTTP = frozenset({401, 403, 404, 410})
CANCEL_WAIT_S = 20.0  # how long a stopped install has to clean up before its process is ended
ROOM_SPARE_GB = 0.2  # what a model's download needs on its disk beyond its own size
OLD_PLAMO_DIRNAME = "plamo-3-translate-2b"  # where 1.x kept PLaMo's Modelfile and licence texts (install.ps1 removes it)


def model_url(model: TranslatorModel, name: str | None = None) -> str:
    """Where *name* (by default the model's file) of *model*'s repository is, at its pinned revision."""
    return f"https://huggingface.co/{model.repo}/resolve/{model.revision}/{name or model.file}"


def plamo_url(name: str) -> str:
    """Where *name* of PLaMo's repository is, at the pinned revision (its licence texts)."""
    return model_url(PLAMO, name)


def model_dir(model: TranslatorModel, models_dir: Path | str) -> Path:
    """*model*'s own folder: ``<models dir>\\translators\\<folder>`` (its file, and PLaMo's licence texts)."""
    return model_path(model, models_dir).parent


def translators_dir(models_dir: Path | str) -> Path:
    return Path(models_dir) / TRANSLATORS_DIRNAME


def room_gb(model: TranslatorModel) -> float:
    """What *model*'s download needs on the disk of the models folder, in GB."""
    return model.size_bytes / 1e9 + ROOM_SPARE_GB


def shown_name(model: TranslatorModel) -> str:
    """The model's name as the person reads it ("PLaMo 3 Translate 2B")."""
    return str(getattr(model, "display_name", "") or getattr(model, "id", ""))


def size_text(gb: float) -> str:
    return f"{gb:.1f}"


# ---------------------------------------------------------------- the record


def record_path(state_dir: Path | str) -> Path:
    return Path(state_dir) / RECORD_FILE


def load_record(state_dir: Path | str) -> dict[str, Any]:
    """``{"agreed": {licence: {...}}, ...}``; an empty table when there is no such file. Other keys (1.x's
    ``"installed"``) are kept as they are."""
    try:
        with open(record_path(state_dir), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    if not isinstance(data.get("agreed"), dict):
        data["agreed"] = {}
    return data


def _save_record(state_dir: Path | str, data: dict[str, Any]) -> None:
    path = record_path(state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _licence_texts() -> dict[str, str]:
    return {path: sha for path, sha, _name in PLAMO_LICENCE_FILES}


def record_agreement(state_dir: Path | str, where: str, licence: str = PLAMO_LICENCE) -> None:
    """The person agreed to *licence* (the texts pinned in `PLAMO_LICENCE_FILES`), in *where* ("install", "window",
    "console")."""
    data = load_record(state_dir)
    data["agreed"][licence] = {"when": _now(), "where": where, "revision": PLAMO.revision, "texts": _licence_texts()}
    _save_record(state_dir, data)


def has_agreed(state_dir: Path | str, licence: str = PLAMO_LICENCE) -> bool:
    """Whether the person agreed to these very texts of *licence* (a changed licence is asked about again)."""
    entry = load_record(state_dir)["agreed"].get(licence)
    if not isinstance(entry, dict):
        return False
    return entry.get("texts") == _licence_texts()


# ---------------------------------------------------------------- what a language change needs


@dataclass(frozen=True)
class Switch:
    """What translating into *language* needs: *needed*, not installed; *unneeded*, the other translation model, when
    its file is there (None otherwise): it is removed after the install, with the yes to the offer."""

    language: str
    needed: TranslatorModel
    unneeded: TranslatorModel | None = None

    @property
    def freed_gb(self) -> float:
        return self.unneeded.size_gb if self.unneeded is not None else 0.0


def plan(language: str, installed: list[str] | None, setting: Any = AUTO) -> Switch | None:
    """The switch translating into *language* needs, given the ids of the models whose files are there (*installed*,
    `translate.models.installed_ids`) and the setting ``translator_model`` (*setting*: ``"auto"`` lets the language
    choose, `translate.models.wanted_name`); None when the model it needs is there, when nothing could be looked at
    (*installed* None), or when the setting names a model TASlation does not know."""
    if installed is None:
        return None
    needed = by_id(wanted_name(setting, language))
    if needed is None or needed.id in installed:
        return None
    unneeded = next((model for model in MODELS if model.id != needed.id and model.id in installed), None)
    return Switch(language, needed, unneeded)


# ---------------------------------------------------------------- the files


def release_model(path: Path) -> None:
    """The translation program of this process let go of the model file *path*: an engine serving it is stopped
    (`translate.models.engines`; Windows deletes no file a running server has mapped). One of another TASlation is
    left alone."""
    from .translate.models import engines

    for engine in engines():
        launch = getattr(engine, "launch", None)
        try:
            same = launch is not None and Path(launch.model).resolve() == path.resolve()
        except (OSError, TypeError, ValueError):
            same = False
        if same:
            try:
                engine.stop()
            except Exception:  # noqa: BLE001 - what cannot be stopped keeps the file; the removal says so
                pass


def remove_model(model: TranslatorModel, models_dir: Path | str) -> bool:
    """*model*'s file removed, then its folder with what else is in it (PLaMo's licence texts, a ``.part``); a server
    of this process serving it is stopped first (`release_model`). A file the translation program still has open (a
    server of another TASlation serving it) cannot be removed on Windows: then nothing is (the console says which
    folder to delete by hand). Whether the file is gone (or was not there)."""
    path = model_path(model, models_dir)
    if path.exists():
        release_model(path)
    try:
        path.unlink(missing_ok=True)
    except OSError:
        return False
    shutil.rmtree(path.parent, ignore_errors=True)
    return not path.exists()


def remove_leftovers(models_dir: Path | str, model: TranslatorModel | None = None, keep_parts: bool = False,
                     model_too: bool = False) -> list[Path]:
    """What a stopped or failed install of *model* (each translation model when None) left: its ``.part`` files
    (kept with *keep_parts*, for a next try to go on from: install.ps1's attempts) and, with *model_too*, its file
    itself (one that came in during an install that was then stopped). A folder left empty goes too."""
    gone: list[Path] = []
    for each in ([model] if model is not None else list(MODELS)):
        folder = model_dir(each, models_dir)
        if not folder.is_dir():
            continue
        paths = [] if keep_parts else list(folder.glob("*.part"))
        if model_too:
            paths.append(model_path(each, models_dir))
        for path in paths:
            try:
                if path.is_file():
                    path.unlink()
                    gone.append(path)
            except OSError:
                pass
        try:
            folder.rmdir()  # (only when empty)
        except OSError:
            pass
    return gone


def free_gb(path: Path | str) -> float | None:
    """Free space on the disk of *path* (its nearest existing folder), in GB; None when it cannot be told."""
    p = Path(path)
    while not p.exists() and p.parent != p:
        p = p.parent
    try:
        return shutil.disk_usage(p).free / 1e9
    except OSError:
        return None


# ---------------------------------------------------------------- the progress lines


def progress_text(percent: int | None, done_mb: float | None = None, total_mb: float | None = None) -> str:
    """A download's progress for a person: "  45 %  (12.3 of 27.0 MB)", the percent or the MB alone when that is
    all there is to say."""
    parts = []
    if percent is not None:
        parts.append(f"{max(0, min(100, int(percent))):3d} %")
    if done_mb is not None and total_mb:
        parts.append(f"({done_mb:,.1f} of {total_mb:,.1f} MB)" if percent is not None else
                     f"{done_mb:,.1f} of {total_mb:,.1f} MB")
    elif done_mb is not None:
        parts.append(f"{done_mb:,.1f} MB")
    return "  " + "  ".join(parts)


def progress_line(phase: str, done: float = 0, total: float = 0, **extra: Any) -> str:
    """One line of setup_models.py --progress: *phase* ("download", "check", "done", "error", "cancelled"), how far
    (*done* of *total* bytes; 0 of 0: no measure) and what else there is to say."""
    return PROGRESS_PREFIX + json.dumps({"phase": phase, "done": done, "total": total, **extra}, ensure_ascii=True)


def parse_progress(line: str) -> dict[str, Any] | None:
    if not line.startswith(PROGRESS_PREFIX):
        return None
    try:
        data = json.loads(line[len(PROGRESS_PREFIX):])
    except ValueError:
        return None
    return data if isinstance(data, dict) and isinstance(data.get("phase"), str) else None


# ---------------------------------------------------------------- the install, run by the window or the command line


@dataclass
class Outcome:
    """How an install ended: "done", "cancelled", "failed", "no_room" or "refused" (the server refused the file or no
    longer has it: `REFUSED`) (*detail*: what setup_models.py said last)."""

    state: str
    detail: str = ""


def setup_script() -> Path:
    from .config import REPO_DIR

    return REPO_DIR / "setup_models.py"


def _flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0  # no console of its own


class Installer:
    """setup_models.py in a process of its own installing the translation model *language* needs (the person agreed
    to its licence before), each of its progress lines to *on_progress* (in the thread that calls `run`). `cancel`
    stops it from any thread: the script removes what it began, and if it does not end within CANCEL_WAIT_S, its
    process is ended and what it left is removed here (`remove_leftovers`; a model file that came in meanwhile and was
    not there before goes too). Nothing here starts the translation program: the file is all an install makes.
    A subclass with ``keep_parts`` (the package's setup window, `package_setup.SetupRun`) keeps what a stopped or
    failed run left, for its next try to go on from."""

    keep_parts = False

    def __init__(self, language: str, models_dir: Path | str, state_dir: Path | str,
                 on_progress: Callable[[dict[str, Any]], None] | None = None, python: str | None = None,
                 script: Path | None = None, where: str = "window", settings: Any = None):
        self.language = language
        self.models_dir = Path(models_dir)
        self.state_dir = Path(state_dir)
        self.on_progress = on_progress or (lambda _data: None)
        self.python = python or _console_python()
        self.script = script or setup_script()
        self.where = where
        self.settings = settings  # (the setting ``translator_model``: which model the language needs)
        self._cancel = threading.Event()
        self._proc: subprocess.Popen | None = None
        self.last: dict[str, Any] = {}

    def needed(self) -> TranslatorModel:
        setting = getattr(self.settings, "translator_model", AUTO) if self.settings is not None else AUTO
        return by_id(wanted_name(setting, self.language)) or model_for_language(self.language)

    def command(self) -> list[str]:
        return [self.python, "-u", str(self.script), "--translator-for", self.language, "--plamo-agreed", self.where,
                "--progress", "--models-dir", str(self.models_dir)]

    def cancel(self) -> None:
        self._cancel.set()
        proc = self._proc
        if proc is not None and proc.poll() is None and proc.stdin is not None:
            try:
                proc.stdin.write("cancel\n")
                proc.stdin.flush()
            except (OSError, ValueError):
                pass

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def run(self) -> Outcome:
        if not Path(self.script).is_file():
            return Outcome("failed", "setup_models.py is not there")
        needed = self.needed()
        there_before = model_file(needed, self.models_dir) is not None
        env = dict(os.environ)
        env["TASLATION_STATE_DIR"] = str(self.state_dir)
        env["PYTHONUTF8"] = "1"
        try:
            self._proc = subprocess.Popen(self.command(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                          stdin=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                                          env=env, creationflags=_flags())
        except OSError as e:
            return Outcome("failed", str(e))
        if self._cancel.is_set():
            self.cancel()
        watchdog = threading.Thread(target=self._end_if_stuck, name="taslation-install-watchdog", daemon=True)
        watchdog.start()
        assert self._proc.stdout is not None
        for line in self._proc.stdout:
            data = parse_progress(line.rstrip("\n"))
            if data is not None:
                self.last = data
                self.on_progress(data)
        code = self._proc.wait()
        if code == 0 and not self._cancel.is_set():
            return Outcome("done")
        if not self.keep_parts:
            remove_leftovers(self.models_dir, needed, model_too=not there_before)
        if self._cancel.is_set() or code == CANCELLED:
            return Outcome("cancelled")
        if code == NO_ROOM:
            return Outcome("no_room", str(self.last.get("text", "")))
        if code == REFUSED:
            return Outcome("refused", str(self.last.get("text", "")))
        return Outcome("failed", str(self.last.get("text", "")) or f"exit code {code}")

    def _end_if_stuck(self) -> None:
        self._cancel.wait()
        proc = self._proc
        if proc is None:
            return
        try:
            proc.wait(CANCEL_WAIT_S)
        except subprocess.TimeoutExpired:
            proc.kill()


def _console_python() -> str:
    """The Python to run setup_models.py with: this one, as python.exe rather than the window's pythonw.exe (whose
    output nobody could read)."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").is_file():
        return str(exe.parent / "python.exe")
    return str(exe)
