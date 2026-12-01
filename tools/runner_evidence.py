"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: what was on the screen of one of GitHub's runners when the stand-in tool
(`standin_e2e.py`) saw what its numbers cannot name - a window of another process in front ("other": its class, size
and program are all the run tells, `standin_seethrough.describe_front`) or a side pane hidden as covered
(`standin_monitors.other_why`) -, kept as a picture of the desktop and a listing of its windows and processes.

ON GITHUB'S RUNNERS ONLY. Nothing is ever captured unless both hold, looked at again before each capture: the
environment's GITHUB_ACTIONS is "true" (GitHub sets it on its runners) and the tool was given `SWITCH`
(``--evidence-dir <folder>``), which only the workflow passes (.github/workflows/gpu-checks.yml, the stand-in jobs).
On a developer's computer the screen is the person's own, and it is never photographed: there the switch is refused
(`refusal`) and `note` does nothing.

Once configured (`configure`), the first time of each kind (`note`: "other", "covered"), at most `MOST` a run, a
thread of its own saves into the folder:

* ``evidence-<n>-<kind>.png``: the whole desktop (the virtual screen, `PIL.ImageGrab`), scaled down to at most
  `SHOT_WIDTH` px wide. On a runner it shows the runner's own desktop and the stand-in viewer with the public sample
  pages (OpenMantra's, the pages of the README's recording).
* ``evidence-<n>-<kind>.txt``: why, the visible top-level windows in z-order (top first: class, place and size,
  cloaked or minimised, the program's file name and process, whose it is - `standin_seethrough.whose_process`: the
  run's own process, the stand-in's browser, the engine TASlation started, another process of the run's, or a
  foreign program -, and the
  title only of a window of a process this run started, as `describe_front` has it: never a foreign program's), and
  the process table (process, parent, file name, when it started, whose; the command line only of console hosts and
  shells, `CONSOLE_IMAGES`, and of the run's own processes, read with NtQueryInformationProcess: no program is
  started for it, and one Windows does not let this process read is said so).

`report` (the run's ``evidence``): whether it was asked, why it was refused, and what was taken (the files' names and
the picture's size), once the captures under way have ended."""

from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

SWITCH = "--evidence-dir"
MOST = 2  # captures a run at most (each kind once)
SHOT_WIDTH = 1280  # the picture's width at most, px
JOIN_S = 15.0  # how long `report` waits for a capture under way
# whose command line is read besides the run's own processes: console hosts and shells (a window of one in front is
# what the evidence is for)
CONSOLE_IMAGES = frozenset({"conhost.exe", "openconsole.exe", "windowsterminal.exe", "cmd.exe", "powershell.exe",
                            "pwsh.exe", "wt.exe"})
COMMAND_MOST = 2000  # characters of a command line kept

_lock = threading.Lock()
_state: dict[str, Any] = {"folder": None, "asked": False, "refused": None, "own_pid": 0, "browser": None,
                          "kinds": set(), "taken": [], "threads": [], "t0": 0.0}


# ---------------------------------------------------------------------------------------------------- the gate
def on_a_runner() -> bool:
    """Whether this runs on one of GitHub's runners (its own GITHUB_ACTIONS, "true" there)."""
    return os.environ.get("GITHUB_ACTIONS") == "true"


def refusal(folder: Any) -> str | None:
    """Why nothing may be captured into *folder* (the tool's `SWITCH`; None: not given), or None when it may: on one
    of GitHub's runners with the switch given, both."""
    if not folder:
        return f"no {SWITCH}"
    if not on_a_runner():
        return "not on GitHub's runners (GITHUB_ACTIONS is not \"true\"): this computer's screen is never captured"
    return None


def configure(folder: Any, own_pid: int, browser: Callable[[], set[int]] | None = None) -> str | None:
    """The captures of this run asked for into *folder* (the run's process *own_pid*; *browser*() the stand-in
    browser's processes). Returns why they are refused (`refusal`), None when they will be taken."""
    with _lock:
        _state.update(folder=None, asked=bool(folder), refused=refusal(folder), own_pid=int(own_pid),
                      browser=browser, kinds=set(), taken=[], threads=[], t0=time.time())
        if _state["refused"] is None:
            _state["folder"] = Path(folder)
        return _state["refused"]


def note(kind: str, why: str, wait: bool = False) -> bool:
    """The first *kind* of the run seen (*why*: what was seen, in words): a capture taken by a thread of its own (with
    *wait*, before returning) - only once configured, on a runner with the switch (looked at again now), once a kind
    and `MOST` a run. Whether one was started."""
    with _lock:
        folder = _state["folder"]
        if folder is None or kind in _state["kinds"] or len(_state["taken"]) >= MOST:
            return False
        if refusal(folder) is not None:  # (the environment changed since: nothing)
            return False
        _state["kinds"].add(kind)
        entry: dict[str, Any] = {"n": len(_state["taken"]) + 1, "kind": str(kind), "why": str(why),
                                 "t_s": round(time.time() - _state["t0"], 2)}
        _state["taken"].append(entry)
        own_pid, browser = _state["own_pid"], _state["browser"]
    thread = threading.Thread(target=_capture_into, args=(entry, folder, own_pid, browser),
                              name="runner-evidence", daemon=True)
    with _lock:
        _state["threads"].append(thread)
    thread.start()
    if wait:
        thread.join(JOIN_S)
    return True


def report() -> dict[str, Any] | None:
    """What this run kept (None when it was not asked for): the folder's being refused and why, and each capture -
    its number, kind, why, seconds since `configure`, the files' names, the picture's size or the error that stopped
    it. Captures under way are waited for (`JOIN_S` each)."""
    with _lock:
        threads = list(_state["threads"])
    for thread in threads:
        thread.join(JOIN_S)
    with _lock:
        if not _state["asked"]:
            return None
        return {"refused": _state["refused"], "most": MOST, "taken": [dict(e) for e in _state["taken"]]}


def _capture_into(entry: dict[str, Any], folder: Path, own_pid: int, browser: Any) -> None:
    stem = f"evidence-{entry['n']}-{entry['kind']}"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        size = shoot(folder / f"{stem}.png")
        entry.update(picture=f"{stem}.png", picture_size=list(size))
    except Exception as e:  # noqa: BLE001 - said by its type; the listing is still made
        entry["picture_error"] = type(e).__name__
    try:
        pids = set(browser()) if browser is not None else set()
    except Exception:  # noqa: BLE001 - not told
        pids = set()
    try:
        text = listing(entry, own_pid, pids)
        (folder / f"{stem}.txt").write_text(text, encoding="utf-8")
        entry["listing"] = f"{stem}.txt"
    except Exception as e:  # noqa: BLE001 - said by its type
        entry["listing_error"] = type(e).__name__


# ---------------------------------------------------------------------------------------------------- the picture
def grab() -> Any:
    """The whole desktop now (every monitor: the virtual screen), as Pillow takes it."""
    from PIL import ImageGrab

    return ImageGrab.grab(all_screens=True)


def shoot(path: Path) -> tuple[int, int]:
    """The desktop (`grab`) scaled down to at most `SHOT_WIDTH` px wide, saved as PNG at *path*; its size."""
    from PIL import Image

    image = grab()
    if image.width > SHOT_WIDTH:
        image = image.resize((SHOT_WIDTH, max(1, round(image.height * SHOT_WIDTH / image.width))), Image.LANCZOS)
    image.convert("RGB").save(path, format="PNG")
    return int(image.width), int(image.height)


# ---------------------------------------------------------------------------------------------------- the listing
if sys.platform == "win32":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _ntdll = ctypes.WinDLL("ntdll")
    _ENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user32.EnumWindows.argtypes = [_ENUMPROC, wintypes.LPARAM]
    _user32.IsWindowVisible.argtypes = [wintypes.HWND]
    _user32.IsIconic.argtypes = [wintypes.HWND]
    _user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE, *[ctypes.POINTER(wintypes.FILETIME)] * 4]
    _ntdll.NtQueryInformationProcess.argtypes = [wintypes.HANDLE, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong,
                                                 ctypes.POINTER(ctypes.c_ulong)]
    _ntdll.NtQueryInformationProcess.restype = ctypes.c_long
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_COMMAND_LINE_INFORMATION = 60  # (Windows 8.1 and later: the command line, read without the process's memory)
FILETIME_EPOCH = 116444736000000000  # 100 ns from 1601 to 1970


class _UnicodeString(ctypes.Structure):
    _fields_ = [("Length", ctypes.c_ushort), ("MaximumLength", ctypes.c_ushort), ("Buffer", ctypes.c_void_p)]


def top_windows() -> list[int]:
    """The visible top-level windows in z-order, the top first (EnumWindows' order)."""
    found: list[int] = []

    def each(hwnd: int, _lparam: int) -> bool:
        if _user32.IsWindowVisible(hwnd):
            found.append(int(hwnd))
        return True

    _user32.EnumWindows(_ENUMPROC(each), 0)
    return found


def _rect(hwnd: int) -> list[int]:
    r = wintypes.RECT()
    _user32.GetWindowRect(hwnd, ctypes.byref(r))
    return [int(r.left), int(r.top), int(r.right - r.left), int(r.bottom - r.top)]


def _cloaked(hwnd: int) -> bool | None:
    """Whether the compositor hides the window though it is "visible" (DWMWA_CLOAKED); None when not told."""
    try:
        value = ctypes.c_int(0)
        done = ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(value),
                                                          ctypes.sizeof(value))
        return bool(value.value) if done == 0 else None
    except (OSError, AttributeError):
        return None


def window_rows(own_pid: int, browser: set[int], table: list[tuple[int, int, str]],
                hwnds: list[int] | None = None) -> list[dict[str, Any]]:
    """Each visible top-level window (*hwnds*: `top_windows`, top first) as `standin_seethrough.describe_front`
    describes it - class, visible, size, the program's file name, whose, and the title only of a process this run
    started - with its place, process, and whether it is minimised or cloaked."""
    import standin_seethrough as ss

    rows = []
    for hwnd in top_windows() if hwnds is None else hwnds:
        try:
            row = ss.describe_front(hwnd, own_pid, browser, table)
            row.update(rect=_rect(hwnd), pid=ss.window_pid(hwnd), minimised=bool(_user32.IsIconic(hwnd)),
                       cloaked=_cloaked(hwnd))
        except Exception as e:  # noqa: BLE001 - said by its type
            row = {"error": type(e).__name__}
        rows.append(row)
    return rows


def started_at(pid: int) -> str:
    """When the process *pid* started, UTC to the millisecond ("?" when Windows does not say)."""
    handle = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return "?"
    try:
        times = [wintypes.FILETIME() for _ in range(4)]
        if not _kernel32.GetProcessTimes(handle, *[ctypes.byref(t) for t in times]):
            return "?"
        ticks = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
        when = datetime.fromtimestamp((ticks - FILETIME_EPOCH) / 1e7, tz=timezone.utc)
        return when.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    finally:
        _kernel32.CloseHandle(handle)


def command_line(pid: int) -> tuple[str | None, str | None]:
    """The command line of the process *pid* (NtQueryInformationProcess, ProcessCommandLineInformation: no program is
    started, nothing of the process's memory is read), and None; or None and why it could not be read."""
    handle = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return None, f"not readable (the process not opened, error {ctypes.get_last_error()})"
    try:
        need = ctypes.c_ulong(0)
        status = _ntdll.NtQueryInformationProcess(handle, PROCESS_COMMAND_LINE_INFORMATION, None, 0,
                                                  ctypes.byref(need))
        if not need.value:
            return None, f"not readable (status {status & 0xFFFFFFFF:#010x})"
        buffer = ctypes.create_string_buffer(need.value)
        status = _ntdll.NtQueryInformationProcess(handle, PROCESS_COMMAND_LINE_INFORMATION, buffer, need.value,
                                                  ctypes.byref(need))
        if status != 0:
            return None, f"not readable (status {status & 0xFFFFFFFF:#010x})"
        text = _UnicodeString.from_buffer(buffer)
        start, end = ctypes.addressof(buffer), ctypes.addressof(buffer) + len(buffer)
        if not text.Length or not text.Buffer:
            return "", None
        if not (start <= text.Buffer and text.Buffer + text.Length <= end):  # (inside what was returned, or nothing)
            return None, "not readable (an answer outside its buffer)"
        return ctypes.wstring_at(text.Buffer, text.Length // 2), None
    finally:
        _kernel32.CloseHandle(handle)


def process_rows(own_pid: int, browser: set[int], table: list[tuple[int, int, str]],
                 read: Callable[[int], tuple[str | None, str | None]] | None = None,
                 started: Callable[[int], str] | None = None) -> list[dict[str, Any]]:
    """Every process of *table* ((process, parent, file name), `standin_viewer.process_names`): its parent, file name,
    when it started and whose it is (`standin_seethrough.whose_process`); the command line (*read*: `command_line`)
    only of a console host or shell (`CONSOLE_IMAGES`) and of a process of this run's (a descendant of *own_pid*)."""
    import standin_seethrough as ss
    import standin_viewer

    read = command_line if read is None else read
    started = started_at if started is None else started
    tree = standin_viewer.process_tree(own_pid, [(p, q) for p, q, _ in table])
    rows = []
    for pid, parent, image in table:
        whose, _image = ss.whose_process(pid, own_pid, browser, table)
        row: dict[str, Any] = {"pid": pid, "parent": parent, "image": image, "started": started(pid), "whose": whose}
        if image.lower() in CONSOLE_IMAGES or pid in tree:
            command, why = read(pid)
            row["command"] = command[:COMMAND_MOST] if command is not None else None
            if why:
                row["command_not_read"] = why
        rows.append(row)
    return rows


def virtual_screen() -> list[int]:
    """The virtual screen: left, top, width, height (every monitor)."""
    return [int(_user32.GetSystemMetrics(i)) for i in (76, 77, 78, 79)]


def listing(entry: dict[str, Any], own_pid: int, browser: set[int],
            table: list[tuple[int, int, str]] | None = None, hwnds: list[int] | None = None) -> str:
    """The text of a capture: what was seen, when, the desktop's size, the windows in z-order (`window_rows`) and the
    processes (`process_rows`)."""
    import standin_viewer

    table = standin_viewer.process_names() if table is None else table
    windows = window_rows(own_pid, browser, table, hwnds)
    processes = process_rows(own_pid, browser, table)
    lines = [f"evidence {entry.get('n')} of at most {MOST}, kind {entry.get('kind')}: {entry.get('why')}",
             f"taken {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC, {entry.get('t_s')} s after the "
             f"capture was set up; this run's process {own_pid}",
             f"the virtual screen (left, top, width, height): {virtual_screen()}; the picture: "
             f"{entry.get('picture_size') or entry.get('picture_error')}",
             "",
             "Visible top-level windows in z-order, the top first (class, place and size, minimised, cloaked, program "
             "and process, whose; the title only of a window of a process this run started):"]
    for k, w in enumerate(windows, 1):
        if "error" in w:
            lines.append(f"{k:3d}. not described ({w['error']})")
            continue
        x, y, width, height = w["rect"]
        lines.append(f"{k:3d}. {w['class']} at {x},{y} {width}x{height}"
                     + (" minimised" if w.get("minimised") else "") + (" cloaked" if w.get("cloaked") else "")
                     + f" {w.get('image') or '?'} pid {w.get('pid')} ({w.get('whose')})"
                     + (f" title {w['title']!r}" if "title" in w else ""))
    lines += ["", "Processes (process, parent, file name, started UTC, whose; the command line only of console hosts "
                  "and shells and of this run's processes, read with NtQueryInformationProcess - no program started):"]
    for p in sorted(processes, key=lambda r: r["pid"]):
        lines.append(f"{p['pid']:>6} {p['parent']:>6} {p['image']} {p['started']} ({p['whose']})"
                     + (f" command {p['command']!r}" if p.get("command") is not None else "")
                     + (f" command {p['command_not_read']}" if p.get("command_not_read") else ""))
    return "\n".join(lines) + "\n"
