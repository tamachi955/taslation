"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: what the Windows session of one of GitHub's runners holds while the
stand-in tool (`standin_e2e.py`) runs, printed to the tool's console - measurement only, nothing of the run changed.

Why: a stand-in job ("Stand-in r1-r2-r3-r4-r5-r6-r7-r8", the stand-in's window resized) twice ended so that, from the
end of the tool's own process on, no process could be started in that session any more - the next step's pwsh, the
artifact uploads' node, each ended at once with 0xC0000142 (STATUS_DLL_INIT_FAILED: user32 could not initialise in the
new process; ci/linux-26 and ci/linux-32). Known causes: the desktop's heap used up (Win32k's event 243), the
session's USER or GDI objects at their limit, the session logging off or shutting down, the window station or the
desktop gone. Nothing after the tool's step can be relied on (no upload came), so everything is printed to the
step's console, each line flushed, each beginning with `PREFIX` ("resources:").

ON GITHUB'S RUNNERS ONLY, as `runner_evidence` and `runner_desktop`: nothing is looked at unless both hold - the
environment's GITHUB_ACTIONS is "true" and the tool was given `SWITCH` (``--resource-probe``), which only the
workflow passes (.github/workflows/gpu-checks.yml, the stand-in jobs). On a developer's computer the processes and
windows are the person's own: there the switch is refused (`refusal`) and every call here does nothing.

A probe (`take`; `start` runs one on a thread of its own, `busy` says it is under way) looks, in this order, at:

* the processes' USER and GDI objects, current and peak (``GetGuiResources``), and their handles, for the groups
  `GROUPS`: the tool's own process (TASlation's window runs in it), the tool's other descendants ("children"), the
  translation engine (`ENGINE_IMAGES`), the stand-in's browser (its processes summed, and the largest one), and every
  process of this session that can be opened (summed; and the session's own totals, ``GR_GLOBAL``);
* the windows of this desktop: the top-level ones (hidden ones too, and how many are visible), the message-only ones
  (``FindWindowEx`` under ``HWND_MESSAGE``), and for the run's own processes the count of each window class by
  program (``python.exe/TkTopLevel``: a class name, never a title);
* the session: its processes (and which came and went since the probe before, by program name), the memory's commit
  left (``GlobalMemoryStatusEx``), ``SM_SHUTTINGDOWN``, this process's window station and desktop, the input
  desktop's name (opened for reading and closed again at once), the session's number;
* then two starts of a program (`spawn_tests`, each with CREATE_NO_WINDOW and its standard handles redirected: no
  window ever): ``cmd /c exit 0`` and the same Python asking user32 for the desktop's window - their exit codes and
  milliseconds, which say WHEN starting a process begins to fail.

One line a probe (`line`), a second one with the window classes of the run's processes that changed since the probe
before (`classes_line`) and a third with the processes that came and went (`processes_line`). When a start failed,
at once the whole probe (`full_line`, JSON) and the last `EVENT_MINUTES` minutes of the System and Application event
logs, read inside this process (advapi32's ``OpenEventLogW`` / ``ReadEventLogW``: no program started, no package):
each entry's source, event id, time and the first `EVENT_TEXT` characters of its strings (`event_line`) - a Win32k
243, a User32 1074 or an Application Popup there would name the cause; a later failing probe prints only the entries
that came since. At the end, after the last probe - the process's very last act, an ``atexit`` handler registered
before any of TASlation's -, the change of each group's objects and of the windows from probe to probe (`deltas`);
that last probe also names the session's processes of `WATCHED` there at the first probe and gone by then
(`gone_since`). Each process the stand-in browser's close looks at is a line as well (`close_said`, `close_line`:
`standin_viewer.OwnedTree`'s facts - held or only a number of the former list, creation time matched, what was done).
The groups take a process under its listed parent only when it was made after it (`groups_of`).

What it costs is in each line ("look" and "starts", ms). The driver runs the probes between the scenarios' segments
only, with the window at rest, never inside a timed span (`standin_e2e.Director.probe_hold`), and holds the next
segment until the probe is done (`HOLD_S` at most). Nothing here raises: a probe that fails says so by its error's
type, and the run goes on as it would have."""

from __future__ import annotations

import atexit
import ctypes
import json
import os
import struct
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from datetime import datetime, timezone
from typing import Any, Callable, Iterable

SWITCH = "--resource-probe"
PREFIX = "resources:"
GROUPS = ("tool", "children", "engine", "browser", "session")
ENGINE_IMAGES = frozenset({"llama-server.exe"})  # the translation engine's program (`taslation.llama_server`)
CREATE_NO_WINDOW = 0x08000000
SPAWN_TIMEOUT_S = 10.0  # a start that has not ended so long after is ended and said as "timeout"
PY_CODE = "import ctypes; ctypes.windll.user32.GetDesktopWindow()"
NOT_INITIALISED = 0xC0000142  # STATUS_DLL_INIT_FAILED (-1073741502 as a signed exit code)
GR_GDIOBJECTS, GR_USEROBJECTS, GR_GDIOBJECTS_PEAK, GR_USEROBJECTS_PEAK = 0, 1, 2, 4
GR_GLOBAL = -2  # GetGuiResources' handle for the whole session's counts (Windows 7 and later)
SM_SHUTTINGDOWN = 0x2000
HWND_MESSAGE = -3
UOI_NAME = 2
DESKTOP_READOBJECTS = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
EVENT_LOGS = ("System", "Application")
EVENT_MINUTES = 5
EVENT_TEXT = 300  # characters of an entry's strings printed
EVENTS_MOST = 80  # entries printed a log a reading at most (the newest)
EVENTLOG_SEQUENTIAL_READ, EVENTLOG_BACKWARDS_READ = 0x0001, 0x0008
ERROR_HANDLE_EOF, ERROR_INSUFFICIENT_BUFFER = 38, 122
EVENT_HEADER = struct.Struct("<6I4H6I")  # EVENTLOGRECORD up to its source's name (56 bytes)
CLASSES_MOST = 40  # window classes listed a line at most (the largest changes first)
NAMES_MOST = 12  # programs that came or went listed a line at most
HOLD_S = 5.0  # how long the driver holds the next segment for a probe under way at most
# the session's own processes whose end would leave it unable to start a program, or without its desktop: those of
# them there at the first probe and gone at the "exit" probe are named then (`gone_since`)
WATCHED = ("winlogon.exe", "sihost.exe", "csrss.exe", "explorer.exe", "dwm.exe", "fontdrvhost.exe", "ctfmon.exe")
TAKE_WAIT_S = 25.0  # how long a probe waits for the one before it (two starts' timeouts and some)

_lock = threading.Lock()  # (the state)
_probing = threading.Lock()  # (one probe at a time)
_state: dict[str, Any] = {"on": False, "asked": False, "refused": None, "own_pid": 0, "browser": None, "t0": 0.0,
                          "records": [], "event_marks": {}, "thread": None, "write": None, "registered": False,
                          "spawn": True, "ended": [], "watched_start": None}


# ---------------------------------------------------------------------------------------------------- the gate
def on_a_runner(env: dict[str, str] | None = None) -> bool:
    """Whether this runs on one of GitHub's runners (its own GITHUB_ACTIONS, "true" there)."""
    return (os.environ if env is None else env).get("GITHUB_ACTIONS") == "true"


def refusal(asked: bool, env: dict[str, str] | None = None, platform: str | None = None) -> str | None:
    """Why nothing may be looked at (*asked*: the tool's `SWITCH` given), or None when it may: on Windows, on one of
    GitHub's runners, with the switch - all three."""
    if not asked:
        return f"no {SWITCH}"
    if (sys.platform if platform is None else platform) != "win32":
        return "not on Windows"
    if not on_a_runner(env):
        return "not on GitHub's runners (GITHUB_ACTIONS is not \"true\"): this computer's processes are never looked at"
    return None


def configure(asked: bool, own_pid: int, browser: Callable[[], Iterable[int]] | None = None,
              write: Callable[[str], None] | None = None, at_exit: bool = True, spawn: bool = True) -> str | None:
    """The probes of this run asked for (*asked*: the tool's switch) for the run's process *own_pid*; *browser*() the
    stand-in browser's processes (`set_browser` gives it later); *write* a line out (the console, flushed: `_write`).
    With *at_exit* the last probe and the table of changes are left to the process's very end (an ``atexit`` handler,
    registered once: registered before TASlation's own, it runs after them). *spawn*: the starts of a program
    (`spawn_tests`) in each probe. Returns why the probes are refused (`refusal`), None when they will be taken."""
    refused = refusal(asked)
    with _lock:
        _state.update(on=refused is None, asked=bool(asked), refused=refused, own_pid=int(own_pid), browser=browser,
                      t0=time.monotonic(), records=[], event_marks={}, thread=None, write=write, spawn=bool(spawn),
                      ended=[], watched_start=None)
        if refused is None and at_exit and not _state["registered"]:
            atexit.register(_at_exit)
            _state["registered"] = True
    return refused


def on() -> bool:
    """Whether the probes were asked for and may be taken here (`configure`), looked at again now."""
    with _lock:
        asked = _state["on"]
    return bool(asked) and refusal(True) is None


def set_browser(browser: Callable[[], Iterable[int]] | None) -> None:
    """The stand-in browser's processes from now on (*browser*(): their numbers)."""
    with _lock:
        _state["browser"] = browser


def summary() -> dict[str, Any] | None:
    """For the tool's report (None when not asked): refused and why, how many probes, those whose starts failed."""
    with _lock:
        if not _state["asked"]:
            return None
        records = list(_state["records"])
        refused = _state["refused"]
        closing = list(_state["ended"])
    return {"refused": refused, "probes": len(records),
            "starts_failed": [r["label"] for r in records if failed_starts(r)], "browser_close": closing}


# ---------------------------------------------------------------------------------------------------- what is printed
def _write(text: str) -> None:
    """One line out, flushed at once, in one write (another thread's print does not cut into it)."""
    write = _state.get("write")
    if write is not None:
        write(text)
        return
    try:
        sys.stdout.write(text + "\n")
        sys.stdout.flush()
    except (OSError, ValueError):  # (no console left: nothing to tell)
        pass


def _code(code: Any) -> str:
    """An exit code as Windows' status names it: 0xC0000142 for a status, the number otherwise."""
    if not isinstance(code, int):
        return str(code)
    unsigned = code & 0xFFFFFFFF
    return f"{unsigned:#010X}".replace("0X", "0x") if unsigned >= 0x80000000 else str(code)


def _spawn_text(name: str, s: dict[str, Any] | None) -> str:
    if not s:
        return f"{name} -"
    if s.get("error"):
        return f"{name} {s['error']} {s.get('ms')}ms"
    return f"{name} {_code(s.get('code'))} {s.get('ms')}ms"


def _gui_text(g: dict[str, Any] | None, peaks: bool = False, largest: bool = False) -> str:
    """A group's USER/GDI/handles (with *peaks* their peaks, with *largest* the largest process's)."""
    if not g or not g.get("n"):
        return "-"
    text = f"{g['user']}/{g['gdi']}/{g['handles']}"
    if g.get("n", 1) > 1:
        text = f"{g['n']}: {text}"
    if peaks:
        text += f" (peak {g['user_peak']}/{g['gdi_peak']})"
    if largest and g.get("n", 1) > 1:
        text += f" max {g['user_max']}/{g['gdi_max']}"
    if g.get("unopened"):
        text += f" ({g['unopened']} not opened)"
    return text


def line(r: dict[str, Any]) -> str:
    """The probe *r* in one line: its number, label and seconds since the run began; the starts; USER/GDI/handles of
    each group; the windows; the session; what the probe cost."""
    gui = r.get("gui") or {}
    win = r.get("windows") or {}
    sysf = r.get("system") or {}
    spawn = r.get("spawn")
    glob = gui.get("global") or {}
    parts = [f"{PREFIX} #{r.get('n')} {r.get('label')} +{r.get('t_s')}s",
             "starts " + (", ".join(_spawn_text(k, (spawn or {}).get(k)) for k in ("cmd", "py")) if spawn
                          else "not tried"),
             "USER/GDI/handles tool " + _gui_text(gui.get("tool"), peaks=True)
             + " children " + _gui_text(gui.get("children"))
             + " engine " + _gui_text(gui.get("engine"))
             + " browser " + _gui_text(gui.get("browser"), largest=True),
             "session " + _gui_text(gui.get("session"))
             + (f", global {glob.get('user')}/{glob.get('gdi')} (peak {glob.get('user_peak')}/{glob.get('gdi_peak')})"
                if glob else ""),
             (f"windows top {win.get('top')} (visible {win.get('visible')}) message {win.get('message')}; ours top "
              f"{win.get('ours_top')} message {win.get('ours_message')}") if win else "windows -",
             (f"processes {sysf.get('processes')}, commit free {sysf.get('commit_free_mb')} of "
              f"{sysf.get('commit_mb')} MB, physical free {sysf.get('phys_free_mb')} MB") if sysf else "system -",
             (f"shutting down {sysf.get('shutting_down')}, {sysf.get('winsta')}\\{sysf.get('desktop')}, input "
              f"{sysf.get('input_desktop')}, session {sysf.get('session')}") if sysf else "session -",
             f"look {r.get('look_ms')} ms, starts {r.get('spawn_ms')} ms"]
    if r.get("errors"):
        parts.append("errors " + ", ".join(f"{k}: {v}" for k, v in sorted(r["errors"].items())))
    return " | ".join(parts)


def classes_line(r: dict[str, Any], before: dict[str, Any] | None) -> str | None:
    """The window classes of the run's processes (program/class: count) that changed since the probe *before* - all
    of them at the first probe -, the largest changes first, `CLASSES_MOST` at most; None when none changed."""
    now = (r.get("windows") or {}).get("classes") or {}
    was = ((before or {}).get("windows") or {}).get("classes") or {} if before is not None else None
    if was is None:
        items = sorted(now.items(), key=lambda kv: (-kv[1], kv[0]))
        if not items:
            return None
        shown = [f"{k}={v}" for k, v in items[:CLASSES_MOST]]
        more = len(items) - len(shown)
        return f"{PREFIX} #{r.get('n')} classes " + " ".join(shown) + (f" (+{more} more)" if more > 0 else "")
    changes = [(k, now.get(k, 0) - was.get(k, 0), now.get(k, 0)) for k in set(now) | set(was)
               if now.get(k, 0) != was.get(k, 0)]
    if not changes:
        return None
    changes.sort(key=lambda c: (-abs(c[1]), c[0]))
    shown = [f"{k} {d:+d} (={n})" for k, d, n in changes[:CLASSES_MOST]]
    more = len(changes) - len(shown)
    return f"{PREFIX} #{r.get('n')} classes changed " + ", ".join(shown) + (f" (+{more} more)" if more > 0 else "")


def processes_line(r: dict[str, Any], before: dict[str, Any] | None) -> str | None:
    """The session's processes that came and went since the probe *before*, by program (``name xN``), `NAMES_MOST`
    each at most; None at the first probe and when none came or went."""
    if before is None:
        return None
    now, was = r.get("procs") or {}, before.get("procs") or {}
    gone = _names([was[p] for p in set(was) - set(now)])
    came = _names([now[p] for p in set(now) - set(was)])
    if not gone and not came:
        return None
    return f"{PREFIX} #{r.get('n')} processes gone: {gone or '-'}; came: {came or '-'}"


def _names(images: list[str]) -> str:
    counts: dict[str, int] = {}
    for image in images:
        counts[image] = counts.get(image, 0) + 1
    items = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    text = ", ".join(f"{k} x{v}" if v > 1 else k for k, v in items[:NAMES_MOST])
    return text + (f" (+{len(items) - NAMES_MOST} more)" if len(items) > NAMES_MOST else "")


def full_line(r: dict[str, Any]) -> str:
    """The whole probe *r* (JSON, one line; the processes by program and count, not by number)."""
    data = {k: v for k, v in r.items() if k not in ("procs", "watched")}
    data["procs_by_program"] = dict(sorted(((k, v) for k, v in _program_counts(r.get("procs") or {}).items()),
                                           key=lambda kv: (-kv[1], kv[0])))
    return f"{PREFIX} #{r.get('n')} full {json.dumps(data, sort_keys=True, default=str)}"


def _program_counts(procs: dict[int, str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for image in procs.values():
        counts[image] = counts.get(image, 0) + 1
    return counts


def gone_since(start: dict[int, Any] | None, now: dict[int, Any] | None) -> list[str]:
    """The processes of `WATCHED` there at the first probe (*start*: number -> [program, creation time]) and gone by
    now (*now*, the same; a number now another program's, or made at another time, is gone too): "program number",
    in the order of `WATCHED`."""
    gone = []
    for pid, (image, created) in (start or {}).items():
        there = (now or {}).get(pid)
        if there is None or str(there[0]).lower() != str(image).lower() \
                or (created is not None and there[1] is not None and there[1] != created):
            rank = WATCHED.index(str(image).lower()) if str(image).lower() in WATCHED else len(WATCHED)
            gone.append((rank, int(pid), f"{image} {pid}"))
    return [text for _rank, _pid, text in sorted(gone)]


def watched_line(r: dict[str, Any], start: dict[int, Any] | None) -> str:
    """The "exit" probe's line of `gone_since`."""
    if start is None:
        return f"{PREFIX} #{r.get('n')} processes gone since the start: not known (the first probe did not list them)"
    gone = gone_since(start, r.get("watched"))
    return (f"{PREFIX} #{r.get('n')} processes gone since the start: " + (", ".join(gone) if gone else
            f"none of the {len(start)} of {', '.join(WATCHED)} there then"))


def failed_starts(r: dict[str, Any]) -> list[str]:
    """The starts of the probe *r* that failed: an error, a timeout or an exit code other than 0."""
    spawn = r.get("spawn") or {}
    return [k for k in ("cmd", "py") if k in spawn and (spawn[k].get("error") or spawn[k].get("code") != 0)]


DELTA_COLUMNS: tuple[tuple[str, Callable[[dict[str, Any]], Any]], ...] = (
    ("toolU", lambda r: _get(r, "gui", "tool", "user")),
    ("toolG", lambda r: _get(r, "gui", "tool", "gdi")),
    ("toolH", lambda r: _get(r, "gui", "tool", "handles")),
    ("chldU", lambda r: _get(r, "gui", "children", "user")),
    ("engH", lambda r: _get(r, "gui", "engine", "handles")),
    ("brwsU", lambda r: _get(r, "gui", "browser", "user")),
    ("brwsG", lambda r: _get(r, "gui", "browser", "gdi")),
    ("sessU", lambda r: _get(r, "gui", "global", "user")),
    ("sessG", lambda r: _get(r, "gui", "global", "gdi")),
    ("top", lambda r: _get(r, "windows", "top")),
    ("msg", lambda r: _get(r, "windows", "message")),
    ("ourTop", lambda r: _get(r, "windows", "ours_top")),
    ("ourMsg", lambda r: _get(r, "windows", "ours_message")),
    ("procs", lambda r: _get(r, "system", "processes")),
)


def _get(r: dict[str, Any], *keys: str) -> Any:
    value: Any = r
    for k in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(k)
    return value if isinstance(value, int) else None


def deltas(records: list[dict[str, Any]]) -> list[str]:
    """The table of changes: the first probe's values, then for each probe the change since the one before, a column
    for each of `DELTA_COLUMNS` (USER/GDI/handles of the groups, the session's totals, the windows, the processes);
    "?" where either probe could not say. Each line begins with `PREFIX`."""
    if not records:
        return []
    width = max([len("probe")] + [len(f"#{r.get('n')} {r.get('label')}") for r in records])
    head = f"{PREFIX} {'probe'.ljust(width)} " + " ".join(f"{name:>7}" for name, _ in DELTA_COLUMNS)
    out = [f"{PREFIX} changes from probe to probe (the first row: the values at the first probe)", head]
    for k, r in enumerate(records):
        cells = []
        for _name, get in DELTA_COLUMNS:
            now = get(r)
            if k == 0:
                cells.append(f"{now:>7}" if now is not None else f"{'?':>7}")
                continue
            was = get(records[k - 1])
            cells.append(f"{now - was:>+7d}" if now is not None and was is not None else f"{'?':>7}")
        name = f"#{r.get('n')} {r.get('label')}"
        out.append(f"{PREFIX} {name.ljust(width)} " + " ".join(cells))
    return out


def event_line(e: dict[str, Any]) -> str:
    """An event log's entry: the log, its time (UTC), source, event id, type and the first `EVENT_TEXT` characters of
    its strings."""
    text = " / ".join(e.get("strings") or [])
    text = " ".join(text.split())[:EVENT_TEXT]
    return (f"{PREFIX} event {e.get('log')} {e.get('time')} {e.get('source')} id {e.get('id')} "
            f"({e.get('type')}): {text}")


EVENT_TYPES = {1: "error", 2: "warning", 4: "information", 8: "audit success", 16: "audit failure", 0: "success"}


def parse_events(buffer: bytes, count: int, since: float, after_record: int = 0) -> tuple[list[dict[str, Any]], bool]:
    """The entries in the first *count* bytes of *buffer* (EVENTLOGRECORDs as ReadEventLogW wrote them, the newest
    first) generated at *since* (seconds since 1970) or later and numbered above *after_record*; and whether the
    reading may stop (an entry older than that was met)."""
    out: list[dict[str, Any]] = []
    offset = 0
    while offset + EVENT_HEADER.size <= count:
        (length, _reserved, record, generated, _written, event_id, kind, strings, _category, _flags, _closing,
         string_offset, _sid_len, _sid_off, _data_len, _data_off) = EVENT_HEADER.unpack_from(buffer, offset)
        if length < EVENT_HEADER.size or offset + length > count:
            break
        if generated < since or record <= after_record:
            return out, True
        body = bytes(buffer[offset:offset + length])
        source = _wide_at(body, EVENT_HEADER.size)
        texts = []
        at = string_offset
        for _ in range(strings):
            if at >= length:
                break
            text = _wide_at(body, at)
            texts.append(text)
            at += 2 * (len(text) + 1)
        out.append({"record": record, "id": event_id & 0xFFFF, "type": EVENT_TYPES.get(kind, str(kind)),
                    "source": source, "strings": texts,
                    "time": datetime.fromtimestamp(generated, tz=timezone.utc).strftime("%H:%M:%S")})
        offset += length
    return out, False


def _wide_at(body: bytes, at: int) -> str:
    """The NUL-ended UTF-16 text at *at* in *body*."""
    end = at
    while end + 1 < len(body) and body[end:end + 2] != b"\x00\x00":
        end += 2
    return body[at:end].decode("utf-16-le", "replace")


# ---------------------------------------------------------------------------------------------------- the looks
if sys.platform == "win32":
    _k = ctypes.WinDLL("kernel32", use_last_error=True)
    _u = ctypes.WinDLL("user32", use_last_error=True)
    _a = ctypes.WinDLL("advapi32", use_last_error=True)
    _ENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _k.OpenProcess.restype = wintypes.HANDLE
    _k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k.CloseHandle.argtypes = [wintypes.HANDLE]
    _k.GetProcessHandleCount.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    _k.ProcessIdToSessionId.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    _k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    _k.GlobalMemoryStatusEx.argtypes = [ctypes.c_void_p]
    _k.GetCurrentThreadId.restype = wintypes.DWORD
    _u.GetGuiResources.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    _u.GetGuiResources.restype = wintypes.DWORD
    _u.GetSystemMetrics.argtypes = [ctypes.c_int]
    _u.EnumWindows.argtypes = [_ENUMPROC, wintypes.LPARAM]
    _u.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    _u.FindWindowExW.restype = wintypes.HWND
    _u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _u.GetWindowThreadProcessId.restype = wintypes.DWORD
    _u.IsWindowVisible.argtypes = [wintypes.HWND]
    _u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _u.GetProcessWindowStation.restype = wintypes.HANDLE
    _u.GetThreadDesktop.argtypes = [wintypes.DWORD]
    _u.GetThreadDesktop.restype = wintypes.HANDLE
    _u.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _u.OpenInputDesktop.restype = wintypes.HANDLE
    _u.CloseDesktop.argtypes = [wintypes.HANDLE]
    _u.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                             ctypes.POINTER(wintypes.DWORD)]
    _a.OpenEventLogW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    _a.OpenEventLogW.restype = wintypes.HANDLE
    _a.ReadEventLogW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                 ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD)]
    _a.CloseEventLog.argtypes = [wintypes.HANDLE]


class _Memory(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def spawn_test(argv: list[str], timeout: float = SPAWN_TIMEOUT_S) -> dict[str, Any]:
    """*argv* started with CREATE_NO_WINDOW and its standard handles redirected (no window, no console): its exit code
    and the milliseconds to its end; or the error that kept it from starting ("timeout": ended after *timeout* s)."""
    began = time.perf_counter()
    try:
        done = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              creationflags=CREATE_NO_WINDOW, timeout=timeout)
        return {"code": int(done.returncode), "ms": round((time.perf_counter() - began) * 1000)}
    except subprocess.TimeoutExpired:
        return {"error": "timeout", "ms": round((time.perf_counter() - began) * 1000)}
    except OSError as e:
        return {"error": f"{type(e).__name__} {getattr(e, 'winerror', None) or e.errno}",
                "ms": round((time.perf_counter() - began) * 1000)}


def spawn_tests() -> dict[str, list[str]]:
    """The two starts of a probe: Windows' command processor ending at once, and this Python asking user32 for the
    desktop's window (user32 initialised in a new process: what 0xC0000142 says failed)."""
    comspec = os.environ.get("ComSpec") or "cmd.exe"
    return {"cmd": [comspec, "/c", "exit 0"], "py": [sys.executable, "-I", "-c", PY_CODE]}


def gui_of(pid: int) -> dict[str, int] | None:
    """The process *pid*'s USER and GDI objects (now and at their peak), its handles and when it was made (a FILETIME,
    "created"; None when not read); None when it cannot be opened."""
    handle = _k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return None
    try:
        count = wintypes.DWORD(0)
        handles = int(count.value) if _k.GetProcessHandleCount(handle, ctypes.byref(count)) else -1
        times = [wintypes.FILETIME() for _ in range(4)]
        created = ((times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
                   if _k.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)) else None)
        return {"user": int(_u.GetGuiResources(handle, GR_USEROBJECTS)),
                "gdi": int(_u.GetGuiResources(handle, GR_GDIOBJECTS)),
                "user_peak": int(_u.GetGuiResources(handle, GR_USEROBJECTS_PEAK)),
                "gdi_peak": int(_u.GetGuiResources(handle, GR_GDIOBJECTS_PEAK)), "handles": handles,
                "created": created}
    finally:
        _k.CloseHandle(handle)


def global_gui() -> dict[str, int]:
    """The session's own totals of USER and GDI objects, now and at their peak (``GR_GLOBAL``)."""
    handle = ctypes.c_void_p(GR_GLOBAL)
    return {"user": int(_u.GetGuiResources(handle, GR_USEROBJECTS)),
            "gdi": int(_u.GetGuiResources(handle, GR_GDIOBJECTS)),
            "user_peak": int(_u.GetGuiResources(handle, GR_USEROBJECTS_PEAK)),
            "gdi_peak": int(_u.GetGuiResources(handle, GR_GDIOBJECTS_PEAK))}


def session_of(pid: int) -> int | None:
    sid = wintypes.DWORD(0)
    return int(sid.value) if _k.ProcessIdToSessionId(int(pid), ctypes.byref(sid)) else None


def groups_of(own_pid: int, browser: set[int], table: list[tuple[int, int, str]],
              created: dict[int, int | None] | None = None) -> dict[int, str]:
    """The run's processes by group (`GROUPS` but "session"): the tool's own; the stand-in browser's (*browser* and
    every process under them); the engine (a program of `ENGINE_IMAGES` under the tool); the tool's other
    descendants ("children"). *table*: (process, parent, program) of every process. With *created* (process -> when it
    was made) a process is under its listed parent only when it was made after it: one made before had another
    parent of that number (a desktop process whose parent ended long ago is never counted the run's)."""
    def after(pid: int, parent: int) -> bool:
        if created is None:
            return True
        made, parent_made = created.get(pid), created.get(parent)
        return made is not None and parent_made is not None and made >= parent_made

    def tree(roots: set[int]) -> set[int]:
        found, grown = set(roots), True
        while grown:
            grown = False
            for pid, parent, _image in table:
                if parent in found and pid not in found and pid != parent and after(pid, parent):
                    found.add(pid)
                    grown = True
        return found

    alive = {pid for pid, _parent, _image in table}
    images = {pid: image for pid, _parent, image in table}
    browsers = tree({p for p in browser if p in alive}) - {own_pid}
    out: dict[int, str] = {}
    for pid in tree({own_pid}):
        if pid == own_pid:
            out[pid] = "tool"
        elif pid in browsers:
            out[pid] = "browser"
        elif images.get(pid, "").lower() in ENGINE_IMAGES:
            out[pid] = "engine"
        else:
            out[pid] = "children"
    for pid in browsers:
        out[pid] = "browser"
    return out


def add_up(rows: list[dict[str, int] | None]) -> dict[str, int]:
    """The processes' figures (`gui_of`) summed - "n" how many, "unopened" how many said nothing - with the largest
    process's USER and GDI objects ("user_max", "gdi_max")."""
    seen = [r for r in rows if r]
    out = {"n": len(rows), "unopened": len(rows) - len(seen)}
    for key in ("user", "gdi", "user_peak", "gdi_peak", "handles"):
        out[key] = sum(r.get(key, 0) for r in seen)
    out["user_max"] = max((r.get("user", 0) for r in seen), default=0)
    out["gdi_max"] = max((r.get("gdi", 0) for r in seen), default=0)
    return out


def _class_of(hwnd: int) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    return buffer.value if _u.GetClassNameW(hwnd, buffer, 256) else "?"


def window_census(ours: dict[int, str], images: dict[int, str]) -> dict[str, Any]:
    """This desktop's windows: the top-level ones (hidden too) and how many are visible, the message-only ones; of the
    run's processes (*ours*: process -> group) the same counts and each window class by program
    (``program/class``; *images*: process -> program)."""
    top = visible = ours_top = 0
    classes: dict[str, int] = {}

    def each(hwnd: int, _lparam: int) -> bool:
        nonlocal top, visible, ours_top
        top += 1
        if _u.IsWindowVisible(hwnd):
            visible += 1
        pid = wintypes.DWORD(0)
        _u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if int(pid.value) in ours:
            ours_top += 1
            key = f"{images.get(int(pid.value), '?')}/{_class_of(hwnd)}"
            classes[key] = classes.get(key, 0) + 1
        return True

    _u.EnumWindows(_ENUMPROC(each), 0)
    message = ours_message = 0
    after = None
    for _ in range(100000):  # (a bound: never a loop without an end)
        after = _u.FindWindowExW(HWND_MESSAGE, after, None, None)
        if not after:
            break
        message += 1
        pid = wintypes.DWORD(0)
        _u.GetWindowThreadProcessId(after, ctypes.byref(pid))
        if int(pid.value) in ours:
            ours_message += 1
            key = f"{images.get(int(pid.value), '?')}/{_class_of(after)} (message)"
            classes[key] = classes.get(key, 0) + 1
    return {"top": top, "visible": visible, "message": message, "ours_top": ours_top, "ours_message": ours_message,
            "classes": classes}


def _object_name(handle: Any) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    need = wintypes.DWORD(0)
    if not handle:
        return f"none (error {ctypes.get_last_error()})"
    if _u.GetUserObjectInformationW(handle, UOI_NAME, buffer, ctypes.sizeof(buffer), ctypes.byref(need)):
        return buffer.value
    return f"? (error {ctypes.get_last_error()})"


def system_facts(session_procs: int) -> dict[str, Any]:
    """The session's processes (*session_procs*), the commit and physical memory left, whether Windows is shutting
    down, this process's window station and desktop, the input desktop's name (opened to be read, closed at once:
    "none (error N)" where Windows refuses it), the session's number."""
    memory = _Memory()
    memory.dwLength = ctypes.sizeof(_Memory)
    _k.GlobalMemoryStatusEx(ctypes.byref(memory))
    mb = 1024 * 1024
    desk = _u.OpenInputDesktop(0, False, DESKTOP_READOBJECTS)
    try:
        input_desktop = _object_name(desk)
    finally:
        if desk:
            _u.CloseDesktop(desk)
    return {"processes": session_procs, "commit_free_mb": round(memory.ullAvailPageFile / mb),
            "commit_mb": round(memory.ullTotalPageFile / mb), "phys_free_mb": round(memory.ullAvailPhys / mb),
            "shutting_down": int(_u.GetSystemMetrics(SM_SHUTTINGDOWN)),
            "winsta": _object_name(_u.GetProcessWindowStation()),
            "desktop": _object_name(_u.GetThreadDesktop(_k.GetCurrentThreadId())),
            "input_desktop": input_desktop, "session": session_of(os.getpid())}


def look(own_pid: int, browser: set[int]) -> dict[str, Any]:
    """Everything of a probe but the starts: USER/GDI/handles by group and of the session, the windows, the session's
    facts and its processes (process -> program). A part that failed is said in "errors" by its error's type."""
    import standin_viewer

    out: dict[str, Any] = {"errors": {}}
    table = standin_viewer.process_names()
    images = {pid: image for pid, _parent, image in table}
    mine = session_of(own_pid)
    sessions = {pid: session_of(pid) for pid, _parent, _image in table if pid}
    session = [pid for pid, sid in sessions.items() if sid == mine]
    out["procs"] = {pid: images.get(pid, "?") for pid in session}
    rows: dict[int, dict[str, int] | None] = {}
    try:
        rows = {pid: gui_of(pid) for pid in session}
    except Exception as e:  # noqa: BLE001 - said by its type
        out["errors"]["gui"] = type(e).__name__
    created = {pid: (row or {}).get("created") for pid, row in rows.items()}
    ours = groups_of(own_pid, browser, table, created if rows else None)
    out["watched"] = {pid: [images.get(pid, "?"), created.get(pid)] for pid, sid in sessions.items()
                      if images.get(pid, "").lower() in WATCHED and sid in (mine, None)}
    try:
        gui: dict[str, Any] = {}
        for group in GROUPS[:-1]:
            members = [p for p, g in ours.items() if g == group]
            gui[group] = add_up([rows.get(p) if p in rows else gui_of(p) for p in members])
        gui["session"] = add_up(list(rows.values()))
        gui["global"] = global_gui()
        out["gui"] = gui
    except Exception as e:  # noqa: BLE001 - said by its type
        out["errors"]["gui"] = type(e).__name__
    try:
        out["windows"] = window_census(ours, images)
    except Exception as e:  # noqa: BLE001 - said by its type
        out["errors"]["windows"] = type(e).__name__
    try:
        out["system"] = system_facts(len(session))
    except Exception as e:  # noqa: BLE001 - said by its type
        out["errors"]["system"] = type(e).__name__
    return out


def read_events(log: str, since: float, after_record: int = 0) -> tuple[list[dict[str, Any]], int, str | None]:
    """The entries of the event log *log* generated at *since* or later and numbered above *after_record*, oldest
    first (`EVENTS_MOST`, the newest, at most), read inside this process (advapi32's ReadEventLogW, backwards); the
    highest record number seen (or *after_record*); and why the log could not be read (None: it could)."""
    handle = _a.OpenEventLogW(None, log)
    if not handle:
        return [], after_record, f"not opened (error {ctypes.get_last_error()})"
    found: list[dict[str, Any]] = []
    try:
        size = 64 * 1024
        for _ in range(10000):  # (a bound)
            buffer = ctypes.create_string_buffer(size)
            read, need = wintypes.DWORD(0), wintypes.DWORD(0)
            ok = _a.ReadEventLogW(handle, EVENTLOG_SEQUENTIAL_READ | EVENTLOG_BACKWARDS_READ, 0, buffer, size,
                                  ctypes.byref(read), ctypes.byref(need))
            if not ok:
                error = ctypes.get_last_error()
                if error == ERROR_INSUFFICIENT_BUFFER and need.value > size:
                    size = int(need.value)
                    continue
                if error == ERROR_HANDLE_EOF:
                    break
                return list(reversed(found))[-EVENTS_MOST:], _highest(found, after_record), f"read error {error}"
            entries, done = parse_events(buffer.raw, int(read.value), since, after_record)
            found += entries
            if done:
                break
    finally:
        _a.CloseEventLog(handle)
    for e in found:
        e["log"] = log
    return list(reversed(found[:EVENTS_MOST])), _highest(found, after_record), None


def _highest(found: list[dict[str, Any]], after_record: int) -> int:
    return max([after_record, *(int(e["record"]) for e in found)])


# ---------------------------------------------------------------------------------------------------- the probes
def take(label: str, spawn: bool | None = None) -> dict[str, Any] | None:
    """A probe now, labelled *label* (see the module's docstring), printed; None when the probes are off (`on`) or
    the probe before it has not ended within `TAKE_WAIT_S` (said). Never raises. *spawn*: the starts tried (None: as
    configured)."""
    if not on():
        return None
    if not _probing.acquire(timeout=TAKE_WAIT_S):
        _write(f"{PREFIX} {label}: not taken, the probe before it has not ended")
        return None
    try:
        return _take(label, spawn)
    except Exception as e:  # noqa: BLE001 - said by its type; the run goes on
        _write(f"{PREFIX} {label}: the probe failed ({type(e).__name__})")
        return None
    finally:
        _probing.release()


def _take(label: str, spawn: bool | None) -> dict[str, Any]:
    with _lock:
        own_pid, browser_of, t0 = _state["own_pid"], _state["browser"], _state["t0"]
        records = _state["records"]
        n = len(records) + 1
        before = records[-1] if records else None
        spawn = _state["spawn"] if spawn is None else spawn
    try:
        browser = {int(p) for p in browser_of()} if browser_of is not None else set()
    except Exception:  # noqa: BLE001 - (the browser's list not told: none)
        browser = set()
    began = time.perf_counter()
    record: dict[str, Any] = {"n": n, "label": str(label), "t_s": round(time.monotonic() - t0, 1),
                              "utc": datetime.now(timezone.utc).strftime("%H:%M:%S.%f")[:-3]}
    try:
        record.update(look(own_pid, browser))
    except Exception as e:  # noqa: BLE001 - (the processes' list itself not read: said, and the starts tried still)
        record["errors"] = {"look": type(e).__name__}
    record["look_ms"] = round((time.perf_counter() - began) * 1000)
    began = time.perf_counter()
    if spawn:
        record["spawn"] = {name: spawn_test(argv) for name, argv in spawn_tests().items()}
    record["spawn_ms"] = round((time.perf_counter() - began) * 1000)
    if not record["errors"]:
        del record["errors"]
    with _lock:
        _state["records"].append(record)
    _write(line(record))
    for extra in (classes_line(record, before), processes_line(record, before)):
        if extra:
            _write(extra)
    if n == 1:
        with _lock:
            _state["watched_start"] = record.get("watched")
    if label == "exit":
        with _lock:
            start = _state["watched_start"]
        _write(watched_line(record, start))
    if failed_starts(record):
        _write(full_line(record))
        events()
    return record


def events(minutes: float = EVENT_MINUTES) -> None:
    """The System and Application event logs' entries of the last *minutes* - after the first reading, those that
    came since - printed (`event_line`), or why a log could not be read."""
    since = time.time() - minutes * 60
    for log in EVENT_LOGS:
        with _lock:
            mark = _state["event_marks"].get(log, 0)
        try:
            entries, highest, why = read_events(log, since, mark)
        except Exception as e:  # noqa: BLE001 - said by its type
            entries, highest, why = [], mark, f"{type(e).__name__}"
        with _lock:
            _state["event_marks"][log] = highest
        _write(f"{PREFIX} event log {log}: {len(entries)} entries since "
               f"{datetime.fromtimestamp(since, tz=timezone.utc).strftime('%H:%M:%S')} UTC"
               + (f" (newer than record {mark})" if mark else "") + (f"; {why}" if why else ""))
        for e in entries:
            _write(event_line(e))


def start(label: str) -> bool:
    """A probe (`take`) on a thread of its own, so that the Tk loop goes on meanwhile; False when the probes are off or
    one is under way already."""
    if not on() or busy():
        return False
    thread = threading.Thread(target=take, args=(label,), name="resource-probe", daemon=True)
    with _lock:
        _state["thread"] = thread
    thread.start()
    return True


def busy() -> bool:
    """Whether a probe `start` began is still under way."""
    with _lock:
        thread = _state["thread"]
    return thread is not None and thread.is_alive()


def finish() -> None:
    """The table of changes (`deltas`) printed - once the probes' records are all in."""
    with _lock:
        records = list(_state["records"])
    for text in deltas(records):
        _write(text)


def _at_exit() -> None:
    """The process's last act (an ``atexit`` handler registered before TASlation's: it runs after them): a last
    probe, then the table of changes."""
    if not on():
        return
    take("exit")
    finish()


def close_line(facts: dict[str, Any]) -> str:
    """A process the stand-in browser's close looked at (`standin_viewer.OwnedTree.end`'s *facts*) in one line: its
    number, program, parent, session; whether it was held since it was found as the browser's ("held") or is only a
    number of the former list, the tree by parent numbers ("not proven the browser's"); whether its creation time
    was the same at the ending; whether the former close would have tried to end it ("old list") and, for a process
    of that list still running, that the former close would have ended it; what was done."""
    if facts.get("held"):
        made = {True: "creation time matched", False: "creation time NOT matched"}.get(facts.get("created_matched"),
                                                                                       "creation time not read again")
        how = "held since it was found"
    else:
        made = f"made {facts['made']}" if facts.get("made") else "creation time unknown"
        how = "not proven the browser's"
    old = "in the old list" if facts.get("old_list") else "not in the old list"
    if facts.get("old_close_would_end"):
        old += ", THE OLD CLOSE WOULD HAVE ENDED IT"
    return (f"{PREFIX} the browser's close, process {facts.get('pid')} {facts.get('image') or '?'} (parent "
            f"{facts.get('parent') or '?'}, session {facts.get('session')}, {how}, {made}, {old}): "
            f"{facts.get('result')}")


def close_said(facts: dict[str, Any]) -> None:
    """`standin_viewer.CLOSE_SAID` while the probes are on: each process the browser's close looked at printed
    (`close_line`) and kept for the report (`summary`: program, result, old list - no number)."""
    if not on():
        return
    with _lock:
        _state["ended"].append({"image": facts.get("image") or "?", "result": facts.get("result"),
                                "held": bool(facts.get("held")), "old_list": bool(facts.get("old_list"))})
    _write(close_line(facts))
