"""TASlation's error log, and the details a reader can copy for a report.

``<state dir>/log.txt`` (`LOG_FILE`, rotating at `MAX_BYTES` with `BACKUPS` older files) holds what went wrong and on
what: at the start the environment (`environment`: TASlation's version and date, Python, Tk, Windows; torch and its
GPU once torch is loaded) and the settings that differ from the defaults (`settings_lines`; paths only as "set"); then
warnings and exceptions with their tracebacks, and once after the first error the state of torch and of the
translation engine (`engine_line`). `setup`
makes it for the window (`taslation gui`), with hooks for what nobody caught (`install_hooks`: the main thread, the
other threads, Tk's callbacks); under pytest it writes nothing unless asked to.

It never holds what is read. Every line passes `scrub`: the state, models and program folders and the home folder by
name, with nothing after them but a program file (``<state dir>\\…``), every other path as ``<path>``, a quoted
string as ``'…'`` unless the code of the traceback names it (a key such as 'text'), any run of characters beyond ASCII
(Japanese text, a title) as ``…``, a line cut at `MAX_LINE`; tracebacks name their files within the program
(`program_name`) and show the program's code, never a value. So no page text, OCR text or translation, no book or
window title, and no path under the reader's profile but the state folder's (by name alone) reaches the file.

`details_text` is what Copy details (Help > About TASlation, an error box: `ui.copy_details`; a failed start:
`cli._complain`) gives: the environment, the translation engine (`engine_line`), the offline guard's state
(`guard_line`), the settings and
the last error, through the same `scrub`. File > Copy a report (`ui.report`) takes some of the same, with the commit
of the copy (`program_commit`, from its git folder), the GPU's memory (`gpu_line`) and the session's warnings and
errors counted by kind, their wording without their values (`problems`).

Nothing here starts a program. Python's platform module asks Windows' WMI what the system is, and where WMI does not
answer it runs ``cmd /c ver`` without creation flags - from the window's pythonw.exe, which has no console, that puts a
console window on the screen, in front of the viewer. So the system, Python's word size and the computer's name are read
from the process itself (`os_line`, `python_text`, `computer_name`), and Python's own answer, which torch's import asks
for, is settled at the start with no console window possible (`settle_platform`, from `setup`).
"""

from __future__ import annotations

import builtins
import getpass
import logging
import logging.handlers
import os
import platform
import re
import socket
import struct
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Iterable

LOG_FILE = "log.txt"
MAX_BYTES = 256 * 1024  # a log file this large starts the next (the oldest of BACKUPS + 1 goes)
BACKUPS = 3
MAX_LINE = 300  # characters of a line kept (a message, an exception's text)
STATE_WAIT_S = 2.0  # how long the end waits for the state after the first error to be written
PERSONAL_SETTINGS = frozenset({"state_dir", "models_dir", "font_path"})  # paths: named "set", never by value
ELLIPSIS = "\u2026"
FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"

LOG = logging.getLogger("taslation")

_PATH_END = r"""[^'"\n\r,;()<>|*?]*"""  # a path goes on to a quote, a comma, a bracket or the end of the line
_SEP = r"[\\/]+"
_GENERIC_PATHS = (
    re.compile(r"(?i)file:/{2,3}" + _PATH_END),
    re.compile(r"(?i)(?<![A-Za-z0-9_<])(?:\\\\\?\\)?[a-z]:[\\/]" + _PATH_END),  # C:\..., C:/..., \\?\C:\...
    re.compile(r"(?<![A-Za-z0-9_])\\\\[^\\/\s'\"]+[\\/]" + _PATH_END),  # \\server\share\...
    re.compile(r"(?<![A-Za-z0-9_.<>])/(?:home|Users|mnt|media|tmp|var|private|Volumes|root)/" + _PATH_END),
    re.compile(r"(?<![A-Za-z0-9_])~[\\/]" + _PATH_END),
)
_PROGRAM_FILE = re.compile(r"[\\/]+[A-Za-z0-9_.\\/-]*\.pyc?")
_QUOTED = re.compile(r"""(?<![A-Za-z0-9])(?P<q>['"])(?P<body>(?:\\.|(?!(?P=q))[^\n])*)(?P=q)(?![A-Za-z0-9])""")
_PLACEHOLDER_BODY = re.compile(r"<[a-z ]+>[A-Za-z0-9_.\\/\u2026-]*")
_NON_ASCII = re.compile(r"[^\x00-\x7f]+")
_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*")
_FRAME = re.compile(r'^  File "(?P<file>[^"]*)", line ')
_ALLOWED_BASE = frozenset(dir(builtins)) | {  # Python's own names, as its messages quote them
    "NoneType", "function", "method", "module", "builtin_function_or_method", "generator", "coroutine", "utf-8",
    "utf8", "ascii", "cpu", "cuda", "gpu", "xpu", "rb", "wb", "r", "w"}

_lock = threading.RLock()
_roots: list[tuple[re.Pattern[str], str, bool]] = []  # (folder, its label, a program file after it is kept)
_names: list[tuple[re.Pattern[str], str]] = []  # the reader's login and the computer's name
_last_error: tuple[float, str] | None = None
_problems: dict[tuple[str, str, str], tuple[int, float]] = {}  # (`problems`) kind -> (how many, the last one's time)
_settings: Any = None  # the session's settings, for details_text
_installed: list[logging.Handler] = []
_levels: dict[str, int] = {}  # the loggers whose level `setup` set ("" the root), with the level each had before
_hooks: dict[str, Any] = {}
_state_told = False


# ------------------------------------------------------------------ scrubbing
def _root_pattern(folder: str) -> re.Pattern[str] | None:
    parts = [re.escape(p) for p in re.split(r"[\\/]+", str(folder).strip().rstrip("\\/")) if p]
    if not parts:
        return None
    lead = _SEP if str(folder).startswith(("/", "\\")) else ""
    return re.compile(r"(?i)(?<![A-Za-z0-9_.])" + lead + _SEP.join(parts) + r"(?P<rest>(?:" + _SEP + _PATH_END
                      + r")?)(?![A-Za-z0-9_])")


def set_roots(state_dir: Path | str | None = None, models_dir: Path | str | None = None) -> None:
    """The folders `scrub` names (the longest first, so that the state folder wins over the home folder that holds
    it): the state folder and the models folder (nothing after them is kept), the program and Python (a program file
    after them is kept: ``<program>/taslation/ui/jobs.py``), the home folder."""
    from .config import REPO_DIR

    folders: list[tuple[str, str, bool]] = []
    for folder, label, keep in ((state_dir, "<state dir>", False), (models_dir, "<models>", False),
                                (REPO_DIR, "<program>", True), (sys.prefix, "<python>", True),
                                (sys.base_prefix, "<python>", True), (str(Path.home()), "<home>", False)):
        if folder:
            folders.append((str(Path(folder)), label, keep))
    folders.sort(key=lambda f: len(f[0]), reverse=True)
    roots = [(p, label, keep) for folder, label, keep in folders if (p := _root_pattern(folder)) is not None]
    names = []
    for name, label in ((_login(), "<user>"), (computer_name(), "<computer>")):
        if name and len(name) >= 3:
            names.append((re.compile(r"(?i)(?<![A-Za-z0-9])" + re.escape(name) + r"(?![A-Za-z0-9])"), label))
    with _lock:
        _roots[:] = roots
        _names[:] = names


def _login() -> str:
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001 - no login name to hide
        return ""


def computer_name() -> str:
    """The computer's name, which `scrub` hides: `socket.gethostname`, what ``platform.node`` gives on Windows, without
    asking `platform.uname` for it (the module's docstring: no program is started); "" where it cannot be read."""
    try:
        return socket.gethostname()
    except OSError:
        return ""


def _after_root(rest: str, keep: bool) -> str:
    if not rest:
        return ""
    if keep and _PROGRAM_FILE.fullmatch(rest):
        return rest.replace("\\\\", "\\")
    return "\\" + ELLIPSIS


def _harmless(body: str, words: frozenset[str] | set[str]) -> bool:
    if not body or body == ELLIPSIS or body in words or body.replace(".", "").isdigit():
        return True
    return bool(_PLACEHOLDER_BODY.fullmatch(body))


def scrub(text: Any, allowed: Iterable[str] = ()) -> str:
    """*text* with nothing of the reader's in it: the folders `set_roots` knows by name (``<state dir>\\…``), other
    paths as ``<path>``, quoted strings as ``'…'`` unless they are in *allowed* (the words of the traceback's code) or
    Python's own names, characters beyond ASCII as ``…``, the reader's login and the computer's name, each line cut at
    `MAX_LINE`."""
    out = str(text)
    if not _roots:
        set_roots()
    with _lock:
        roots, names = list(_roots), list(_names)
    for pattern, label, keep in roots:
        out = pattern.sub(lambda m, label=label, keep=keep: label + _after_root(m.group("rest"), keep), out)
    for pattern in _GENERIC_PATHS:
        out = pattern.sub("<path>", out)
    words = _ALLOWED_BASE | set(allowed)
    out = _QUOTED.sub(lambda m: m.group(0) if _harmless(m.group("body"), words)
                      else m.group("q") + ELLIPSIS + m.group("q"), out)
    out = _NON_ASCII.sub(ELLIPSIS, out)
    for pattern, label in names:
        out = pattern.sub(label, out)
    return "\n".join(line if len(line) <= MAX_LINE else line[:MAX_LINE] + ELLIPSIS for line in out.split("\n"))


def program_name(filename: str) -> str:
    """A traceback's file within the program: ``taslation/ui/jobs.py``, ``site-packages/torch/...``, Python's own
    ``<python>/lib/...``; any other file by its name alone when that is plain ASCII, else ``<path>``."""
    if filename.startswith("<") and filename.endswith(">"):
        return filename  # <frozen ...>, <string>
    from .config import REPO_DIR

    path = filename.replace("\\", "/")
    low = path.lower()
    for marker in ("/site-packages/", "/dist-packages/"):
        at = low.rfind(marker)
        if at >= 0:
            return path[at + 1:]
    for root, label in ((str(REPO_DIR), ""), (sys.base_prefix, "<python>/"), (sys.prefix, "<python>/")):
        base = root.replace("\\", "/").rstrip("/").lower() + "/"
        if low.startswith(base):
            return label + path[len(base):]
    at = low.rfind("/taslation/")
    if at >= 0:
        return path[at + 1:]
    name = path.rsplit("/", 1)[-1]
    return name if re.fullmatch(r"[A-Za-z0-9_.-]+", name) else "<path>"


def safe_traceback(error: BaseException) -> str:
    """*error*'s traceback (its causes too) with the files named within the program (`program_name`) and the code
    lines as they are (the program's own); the exceptions' texts through `scrub`, allowing the words of that code."""
    try:
        chunks = list(traceback.TracebackException.from_exception(error).format())
    except Exception:  # noqa: BLE001 - a traceback that cannot be formatted: the type alone
        return f"{type(error).__name__}"
    words: set[str] = set()
    frames: dict[int, str] = {}
    for i, chunk in enumerate(chunks):
        m = _FRAME.match(chunk)
        if m:
            chunk = chunk.replace(m.group("file"), program_name(m.group("file")), 1)
            frames[i] = _NON_ASCII.sub(ELLIPSIS, chunk)
            for word in _WORD.findall(chunk.split("\n", 1)[-1]):
                words.add(word)
                words.update(word.split("."))
    return "".join(frames[i] if i in frames else scrub(chunk, words) for i, chunk in enumerate(chunks)).rstrip("\n")


class PrivacyFormatter(logging.Formatter):
    """A log record as one line - time, level, logger, the message through `scrub` - and its traceback
    (`safe_traceback`), indented."""

    def __init__(self) -> None:
        super().__init__(FORMAT)

    def format(self, record: logging.LogRecord) -> str:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001 - arguments that do not fit the message: the message alone
            message = str(record.msg)
        line = f"{self.formatTime(record)} {record.levelname} {record.name}: {scrub(message)}"
        error = record.exc_info[1] if record.exc_info else None
        if error is not None:
            line += "\n" + "\n".join("    " + part for part in safe_traceback(error).splitlines())
        return line


# ------------------------------------------------------------------ what TASlation runs on
def program_version() -> str:
    """The version of the program files that run (`taslation.__version__`): what an installation's records say may be
    older, where an update's installation did not finish or a record of an earlier build lies beside the program."""
    from . import __version__

    return __version__


def release_date(package: Path | None = None) -> str:
    """The date of this copy of TASlation: the newest of its program files (``taslation/**/*.py``), as YYYY-MM-DD;
    "" when there are none. (A release's files keep the date they were made; the install prints the same.)"""
    folder = Path(package) if package is not None else Path(__file__).resolve().parent
    newest = 0.0
    for path in folder.rglob("*.py"):
        try:
            newest = max(newest, path.stat().st_mtime)
        except OSError:
            continue
    return time.strftime("%Y-%m-%d", time.localtime(newest)) if newest else ""


_HASH = re.compile(r"[0-9a-f]{40}")


def program_commit(repo: Path | str | None = None) -> str:
    """The commit this copy of TASlation was checked out at, shortened to 7 characters, from its git folder (a
    worktree's too, and packed references); "" for a copy with none (a release's) or one that cannot be read. Only the
    files are read: no program is run."""
    from .config import REPO_DIR

    root = Path(repo if repo is not None else REPO_DIR) / ".git"
    try:
        if root.is_file():
            text = root.read_text("utf-8", "replace").strip()
            if not text.startswith("gitdir:"):
                return ""
            gitdir = Path(text[len("gitdir:"):].strip())
            if not gitdir.is_absolute():
                gitdir = root.parent / gitdir
        elif root.is_dir():
            gitdir = root
        else:
            return ""
        head = (gitdir / "HEAD").read_text("utf-8", "replace").strip()
        if not head.startswith("ref:"):
            return head[:7] if _HASH.fullmatch(head) else ""
        ref = head[len("ref:"):].strip()
        common = gitdir
        pointer = gitdir / "commondir"
        if pointer.is_file():
            common = gitdir / pointer.read_text("utf-8", "replace").strip()
        for base in (gitdir, common):
            path = base / ref
            if path.is_file():
                value = path.read_text("utf-8", "replace").strip()
                return value[:7] if _HASH.fullmatch(value) else ""
        packed = common / "packed-refs"
        if packed.is_file():
            for line in packed.read_text("utf-8", "replace").splitlines():
                value, _sep, name = line.partition(" ")
                if name.strip() == ref and _HASH.fullmatch(value):
                    return value[:7]
    except OSError:
        return ""
    return ""


def gpu_line() -> str:
    """The GPU torch computes on and its memory free and in all (MiB), when torch has started CUDA (nothing is loaded
    or started for it); an experimental GPU, the Intel GPU or the AMD GPU, and its memory in all while the page's
    models may run there (`torchdev.log_lines`); "" otherwise."""
    from . import torchdev

    torch = sys.modules.get("torch")
    if torch is None:
        return ""
    if torchdev.in_use():
        return torchdev.log_lines(getattr(torch, "__version__", "?"))[0]
    try:
        cuda = torch.cuda
        if not cuda.is_initialized():
            return ""
        free, total = cuda.mem_get_info()
        return f"{cuda.get_device_name(0)}; {free // 2**20} MiB free of {total // 2**20} MiB"
    except Exception as e:  # noqa: BLE001 - a broken CUDA: said, not raised
        return f"CUDA: {type(e).__name__}"


def _ggml_gpu() -> str:
    """The GPU found for the OCR readers through ggml's Vulkan backend, by name ("": none, or not asked for)."""
    client = sys.modules.get(f"{__package__}.ocr.ggml.client")
    found = client.found() if client is not None else None
    return f"; the OCR readers' GPU through Vulkan: {found.name}, {found.total_mib} MiB" if found is not None else ""


def torch_line() -> str:
    """torch and its GPU, when torch is loaded (nothing is loaded or started for it: CUDA is asked for its device
    only once torch has started it; an experimental GPU, the Intel GPU or the AMD GPU with its ROCm version, while
    the page's models may run there, `torchdev.log_lines`)."""
    from . import torchdev

    torch = sys.modules.get("torch")
    if torch is None:
        return "torch: not loaded"
    version = getattr(torch, "__version__", "?")
    if torchdev.in_use():
        return torchdev.log_lines(version)[1]
    try:
        cuda = torch.cuda
        if cuda.is_initialized():
            return f"torch {version}, CUDA {torch.version.cuda}: {cuda.get_device_name(0)}"
        return f"torch {version}, CUDA {'available' if cuda.is_available() else 'not available'}{_ggml_gpu()}"
    except Exception as e:  # noqa: BLE001 - a broken CUDA: said, not raised
        return f"torch {version}, CUDA: {type(e).__name__}"


def engine_line() -> str:
    """The translation engine as a report gives it (nothing is asked or started for it): what each engine of this
    process serves (`translate.models.engines`, `llama_server.Engine.setup`: the model's id, the GPU or the processor,
    the context, the KV cache, the full window, the seconds its start took) or that none is served, and why the GPU
    could not be used this session (`llama_server.gpu_unusable`: the log's CUDA error line, or what was seen)."""
    from . import llama_server

    try:
        from .translate.models import engines

        served = []
        for engine in engines():
            setup = engine.setup()
            if setup is None:
                continue
            where = "processor" if not setup.gpu else "GPU" + (" (its log: no usable GPU found)" if setup.gpu_missing
                                                                else "")
            took = engine.started_s
            served.append(f"{setup.model_id} on the {where}, context {setup.ctx}, KV cache {setup.kv_cache}, full "
                          f"window {'on' if setup.full_window else 'off'}"
                          + (f", started in {took:.1f} s" if took is not None else ""))
        line = "Translation engine: " + ("; ".join(served) if served else "not serving now")
    except Exception as e:  # noqa: BLE001 - a report says what it can
        line = f"Translation engine: {type(e).__name__}"
    reason = llama_server.gpu_unusable()
    if reason:
        line += f"; the GPU could not be used this session: {reason}"
    return scrub(line)


def tk_version() -> str:
    try:
        import tkinter

        return f"Tk {tkinter.TkVersion}"
    except Exception:  # noqa: BLE001 - a Python without Tk
        return "Tk: none"


# Windows' releases as Python's platform module names them (`os_line`): the first one whose version the system's
# reaches; a system older than all of them is named by its version
_CLIENT_RELEASES = (((10, 0, 22000), "11"), ((10, 0, 0), "10"))
_SERVER_RELEASES = (((10, 0, 26100), "2025Server"), ((10, 0, 20348), "2022Server"), ((10, 0, 17763), "2019Server"),
                    ((10, 0, 0), "2016Server"))


def os_line() -> str:
    """The system as the log and a report name it, "Windows 11 (10.0.26300, AMD64)" - what Python's
    ``platform.system``, ``release``, ``version`` and ``machine`` say where WMI answers -, read from the process itself
    (`sys.getwindowsversion`, ``PROCESSOR_ARCHITECTURE``; `os.uname` elsewhere than on Windows): no program is started
    for it (the module's docstring)."""
    if sys.platform == "win32":
        win = sys.getwindowsversion()
        version = tuple(win[:3])  # (the build Windows reports; platform_version is a library file's, which can lag)
        releases = _CLIENT_RELEASES if getattr(win, "product_type", 1) == 1 else _SERVER_RELEASES
        release = next((name for least, name in releases if version >= least), f"{version[0]}.{version[1]}")
        machine = os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE") or "unknown"
        return f"Windows {release} ({'.'.join(str(part) for part in version)}, {machine})"
    try:
        name = os.uname()
    except AttributeError:
        return sys.platform
    return f"{name.sysname} {name.release} ({name.version}, {name.machine})"


def python_text() -> str:
    """Python as the log and a report name it, "3.13.2 (64bit, CPython)": its word size from the process itself (what
    ``platform.architecture`` says on Windows; elsewhere it runs the ``file`` program)."""
    return f"{platform.python_version()} ({struct.calcsize('P') * 8}bit, {platform.python_implementation()})"


def settle_platform() -> None:
    """Python's answer on the system (`platform.uname`, which Python keeps for the life of the process) asked once, at
    the start, where no console window can come of it: Python asks Windows' WMI, and where WMI does not answer it runs
    ``cmd /c ver`` (``platform._syscmd_ver``) without creation flags, which from the window's pythonw.exe puts a console
    window on the screen (Windows Terminal's, on Windows 11) in front of the viewer. Asked here, that start gets
    CREATE_NO_WINDOW (subprocess.Popen in place for this one call is `no_window_popen`, which adds it where a caller
    gives no flags: a function, whatever subprocess.Popen is); every later caller - torch's import among them
    (``platform.machine``) - gets the kept answer and starts nothing. Never raises. Called by `setup` at the window's
    start, before TASlation starts a thread; nothing done elsewhere than on Windows."""
    import subprocess

    flag = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if sys.platform != "win32" or not flag:
        return
    plain = subprocess.Popen

    def no_window_popen(*args: Any, **kwargs: Any) -> Any:
        if len(args) < 14 and not kwargs.get("creationflags"):  # (creationflags: Popen's 14th argument)
            kwargs["creationflags"] = flag
        return plain(*args, **kwargs)

    subprocess.Popen = no_window_popen  # type: ignore[misc, assignment]
    try:
        platform.uname()
    except Exception:  # noqa: BLE001 - nothing kept: a later caller asks as Python does
        pass
    finally:
        subprocess.Popen = plain  # type: ignore[misc]


def environment(engine: bool = False) -> list[str]:
    """What TASlation runs on, a line each: its version and date, Python (`python_text`), Tk, the system (`os_line`),
    torch (`torch_line`) and, with *engine*, the translation engine (`engine_line`). No program is started for it."""
    date = release_date()
    lines = [f"TASlation {program_version()}" + (f" (dated {date})" if date else ""),
             f"Python {python_text()}",
             tk_version(),
             os_line(),
             torch_line()]
    if engine:
        lines.append(engine_line())
    return [scrub(line) for line in lines]


def settings_lines(settings: Any) -> list[str]:
    """The settings that differ from the defaults, ``name = value``; the paths (`PERSONAL_SETTINGS`) only as set."""
    try:
        changed = settings.changed_from_defaults()
    except Exception:  # noqa: BLE001 - no settings to tell
        return []
    out = []
    for name, value in changed.items():
        if name in PERSONAL_SETTINGS:
            out.append(f"{name} = (set)")
        else:
            out.append(scrub(f"{name} = {value}"))  # (unquoted: a value is no text of the book)
    return out


def last_error() -> tuple[float, str] | None:
    """The last error of this session as the log has it (its time, its text), or None."""
    with _lock:
        return _last_error


def guard_line() -> str:
    """The offline guard's state for a report (`netguard.state`): on or off, the address on this computer it lets
    TASlation reach (the translation engine's port on the loopback, which changes at each start: none before the
    first) and how many other connection attempts it blocked in this session - their targets are left out."""
    from . import netguard  # (standard library only, like this module; installing it is the entry points' work)

    st = netguard.state()
    if st is None or not st.installed:
        return "Offline guard: off"
    where = ", ".join(f"localhost:{port}" for port in sorted(st.allowed_ports)) or "none yet"
    return (f"Offline guard: on; it lets TASlation reach only its translation engine on this computer ({where}); "
            f"{len(st.blocked)} other connection attempt(s) blocked in this session")


def details_text(settings: Any = None, engine: bool = True) -> str:
    """What Copy details gives, for a report: the environment, the translation engine (`engine_line`), the offline
    guard's state (`guard_line`), the
    window's language, the target language, the translator setting and the other settings changed, the settings
    file's place by folder, and the last error - no text, title or path of the reader's."""
    settings = settings if settings is not None else _settings
    lines = ["TASlation details for a report (no text, titles or file names from your books):"]
    lines += environment(engine=engine)
    lines.append(guard_line())
    if settings is not None:
        lines.append(scrub(f"Window language: {getattr(settings, 'ui_language', '') or 'as chosen at the first start'}; "
                           f"translation into {getattr(settings, 'target_language', '?')}; "
                           f"translator: {getattr(settings, 'translator_model', '?')}"))
        config = getattr(settings, "config_path", None)
        lines.append("Settings file: " + (scrub(str(Path(config).parent)) + " (taslation.toml)" if config else "none"))
        changed = settings_lines(settings)
        lines.append("Settings changed from the defaults: " + (", ".join(changed) if changed else "none"))
        ignored = tuple(getattr(settings, "ignored_keys", ()) or ())
        if ignored:
            lines.append(scrub("Unknown settings left out: " + ", ".join(ignored)))
    last = last_error()
    if last is None:
        lines.append("Last error: none in this session")
    else:
        lines.append(f"Last error ({time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(last[0]))}):")
        lines.append(last[1])
    return "\n".join(lines)


# ------------------------------------------------------------------ the log
PROBLEM_KINDS = 64  # the kinds of warnings and errors of this session counted (`problems`), the newest
PROBLEM_CHARS = 100  # characters of a message's wording a kind keeps


def problem_kind(record: logging.LogRecord) -> tuple[str, str, str]:
    """What a warning or an error is, never what it carried: its level, its logger, and its message's wording as the
    program has it (``record.msg``, the placeholders not filled in) through `scrub`, cut at PROBLEM_CHARS."""
    wording = scrub(record.msg if isinstance(record.msg, str) else type(record.msg).__name__)
    wording = " ".join(wording.split())
    if len(wording) > PROBLEM_CHARS:
        wording = wording[:PROBLEM_CHARS] + ELLIPSIS
    return record.levelname, record.name, wording


def problems() -> list[tuple[str, str, str, int, float]]:
    """The warnings and errors of this session by kind (`problem_kind`): (level, logger, wording, how many, when the
    last came - `time.time`), the most recent first (`ui.report`: a report's "log" section)."""
    with _lock:
        kept = [(*kind, n, at) for kind, (n, at) in _problems.items()]
    return sorted(kept, key=lambda p: -p[4])


class _LastError(logging.Handler):
    """Counts the warnings and errors by kind (`problems`) and keeps the last error (as `PrivacyFormatter` writes it)
    for `details_text`; after the first, the state of torch and of the translation engine goes into the log once
    (from a thread of its own, as it always went)."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.setFormatter(PrivacyFormatter())

    def emit(self, record: logging.LogRecord) -> None:
        global _last_error, _state_told
        try:
            kind = problem_kind(record)
        except Exception:  # noqa: BLE001 - the log never fails the program
            return
        with _lock:
            n, _at = _problems.pop(kind, (0, 0.0))
            _problems[kind] = (n + 1, record.created)
            while len(_problems) > PROBLEM_KINDS:
                _problems.pop(next(iter(_problems)))
        if record.levelno < logging.ERROR:
            return
        try:
            text = self.format(record)
        except Exception:  # noqa: BLE001 - the log never fails the program
            return
        with _lock:
            _last_error = (record.created, text)
            tell = not _state_told
            _state_told = True
        if tell and any(isinstance(h, logging.handlers.RotatingFileHandler) for h in _installed):
            thread = threading.Thread(target=_log_state, name="taslation-log-state", daemon=True)
            _hooks["state"] = thread
            thread.start()


def _log_state() -> None:
    LOG.info("state after the first error: %s; %s", torch_line(), engine_line())


def log_path(state_dir: Path | str) -> Path:
    return Path(state_dir) / LOG_FILE


def setup(settings: Any, force: bool = False) -> Path | None:
    """The log for this session: the last error kept in memory, and ``<state dir>/log.txt`` (rotating) with the
    environment and the changed settings at the top; the hooks for what nobody caught (`install_hooks`). Python's
    answer on the system settled first, with no console window possible (`settle_platform`). Under pytest
    (``PYTEST_CURRENT_TEST``) no file is written unless *force*. The file, or None without one (a state folder that
    cannot be written: the window goes on without a log)."""
    global _settings, _state_told
    settle_platform()
    _settings = settings
    set_roots(getattr(settings, "state_dir", None), getattr(settings, "models_dir", None))
    if "PYTEST_CURRENT_TEST" in os.environ and not force:
        return None
    root = logging.getLogger()
    if not any(isinstance(h, _LastError) for h in root.handlers):
        memory = _LastError()
        root.addHandler(memory)
        _installed.append(memory)
    if root.level == logging.NOTSET or root.level > logging.WARNING:
        _levels.setdefault("", root.level)
        root.setLevel(logging.WARNING)
    if LOG.level == logging.NOTSET or LOG.level > logging.INFO:
        _levels.setdefault(LOG.name, LOG.level)
        LOG.setLevel(logging.INFO)
    install_hooks()
    path = log_path(settings.state_dir)
    if any(isinstance(h, logging.handlers.RotatingFileHandler) and Path(h.baseFilename) == path for h in root.handlers):
        return path
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUPS,
                                                       encoding="utf-8", delay=True)
    except OSError:
        return None
    handler.setLevel(logging.INFO)
    handler.setFormatter(PrivacyFormatter())
    root.addHandler(handler)
    _installed.append(handler)
    logging.captureWarnings(True)
    with _lock:
        _state_told = False
    LOG.info("started: %s", "; ".join(environment()))
    changed = settings_lines(settings)
    LOG.info("settings changed from the defaults: %s", ", ".join(changed) if changed else "none")
    return path


def install_hooks() -> None:
    """What nobody caught goes into the log too: an exception of the main thread (`sys.excepthook`), of another
    thread (`threading.excepthook`), of a Tk callback (`tkinter.Tk.report_callback_exception`); each is then handled
    as before. Once."""
    if "sys" in _hooks:
        return
    _hooks["sys"] = sys.excepthook
    _hooks["thread"] = threading.excepthook

    def sys_hook(kind, value, tb):  # type: ignore[no-untyped-def]
        if not issubclass(kind, KeyboardInterrupt):
            LOG.critical("an error nobody caught", exc_info=(kind, value, tb))
        _hooks["sys"](kind, value, tb)

    def thread_hook(args):  # type: ignore[no-untyped-def]
        if args.exc_type is not SystemExit:
            LOG.error("an error nobody caught in a thread", exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
        _hooks["thread"](args)

    sys.excepthook = sys_hook
    threading.excepthook = thread_hook
    try:
        import tkinter
    except ImportError:
        return
    _hooks["tk"] = tkinter.Tk.report_callback_exception

    def tk_hook(self, kind, value, tb):  # type: ignore[no-untyped-def]
        LOG.error("an error in a window callback", exc_info=(kind, value, tb))
        if sys.stderr is not None:
            _hooks["tk"](self, kind, value, tb)

    tkinter.Tk.report_callback_exception = tk_hook  # type: ignore[method-assign]


def shutdown() -> None:
    """The log's handlers and hooks taken away again, and the loggers' levels `setup` set given back (the tests; a
    second window in one process): a session's INFO level of ``taslation`` left behind had every later test of the
    process that counts a logger's warnings (`caplog`) find its INFO lines among them too."""
    global _last_error, _settings, _state_told
    thread = _hooks.pop("state", None)
    if thread is not None:
        thread.join(STATE_WAIT_S)  # its line written before the file closes
    root = logging.getLogger()
    for handler in _installed:
        root.removeHandler(handler)
        try:
            handler.close()
        except Exception:  # noqa: BLE001
            pass
    _installed.clear()
    for name, level in _levels.items():
        logging.getLogger(name or None).setLevel(level)
    _levels.clear()
    if "sys" in _hooks:
        sys.excepthook = _hooks.pop("sys")
    if "thread" in _hooks:
        threading.excepthook = _hooks.pop("thread")
    if "tk" in _hooks:
        import tkinter

        tkinter.Tk.report_callback_exception = _hooks.pop("tk")  # type: ignore[method-assign]
    logging.captureWarnings(False)
    with _lock:
        _last_error, _settings, _state_told = None, None, False
        _problems.clear()


# ------------------------------------------------------------------ without a window
def copy_to_clipboard(text: str) -> bool:
    """*text* on the Windows clipboard without Tk (the box of a failed start); whether it is there."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    data = text.encode("utf-16-le") + b"\0\0"
    if not user32.OpenClipboard(None):
        return False
    try:
        user32.EmptyClipboard()
        handle = kernel32.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
        if not handle:
            return False
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            kernel32.GlobalFree(handle)
            return False
        ctypes.memmove(pointer, data, len(data))
        kernel32.GlobalUnlock(handle)
        if not user32.SetClipboardData(13, handle):  # CF_UNICODETEXT; the clipboard owns it once set
            kernel32.GlobalFree(handle)
            return False
        return True
    finally:
        user32.CloseClipboard()
