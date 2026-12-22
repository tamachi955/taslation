"""Processes on Windows, for the translation program TASlation starts (`taslation.llama_server`): the Win32 helpers
that have always watched and stopped it, moved here from that module unchanged. Who a process is (``OpenProcess``,
``GetProcessTimes``, ``QueryFullProcessImageNameW``: its program and its creation time), the processes Windows lists
with their parents (a Toolhelp snapshot, and the time taken just before it: `process_list`), the wait for a process's
end and its termination (``WaitForSingleObject``, ``TerminateProcess``), its priority class (``GetPriorityClass``,
``SetPriorityClass``), a process held open by its number (`pinned`: Windows then gives that number to no other
process), the Ctrl+Break helper (`ask_to_stop`) and the record's named mutex (`Mutex`, `record_lock`). `Job` is not for
the translation program, which outlives a TASlation another one shares it with: it ties a helper process of the OCR
readers (`taslation.ocr.ggml.client`) to this one.

The names are the interface `osys.procs` gives the other systems (its docstring, "The interface"): `llama_server` asks
this module through `osys.procs.native` alone, and keeps the rules every system shares - which processes are the
server's own (`llama_server._family`), the stop's order (`llama_server.stop_server`), the priority classes' order
(`llama_server.lower_class`, `capped`). kernel32 is loaded at the first call (`_kernel32`): the module imports on any
system, and names no process off Windows (`_open`)."""

from __future__ import annotations

import contextlib
import hashlib
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterator

from .procs import ProcessInfo

_SYNCHRONIZE = 0x00100000
_PROCESS_TERMINATE = 0x0001
_PROCESS_SET_INFORMATION = 0x0200
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_WAIT_OBJECT_0 = 0
_WAIT_ABANDONED = 0x80
_WAIT_TIMEOUT = 0x102
_TH32CS_SNAPPROCESS = 0x2
_kernel32_dll: Any = None
HELPER_TIMEOUT_S = 3.0  # the helper that sends the Ctrl+Break (`ask_to_stop`)


def _kernel32() -> Any:
    """kernel32 with the signatures used here (handles are pointers on a 64-bit Python)."""
    global _kernel32_dll
    if _kernel32_dll is None:
        import ctypes
        from ctypes import wintypes

        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        k.WaitForSingleObject.restype = wintypes.DWORD
        k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        k.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
        k.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                 ctypes.POINTER(wintypes.DWORD))
        k.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)
        k.GetPriorityClass.restype = wintypes.DWORD
        k.GetPriorityClass.argtypes = (wintypes.HANDLE,)
        k.SetPriorityClass.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
        k.GetSystemTimePreciseAsFileTime.argtypes = (ctypes.POINTER(wintypes.FILETIME),)
        k.CreateMutexW.restype = wintypes.HANDLE
        k.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
        k.ReleaseMutex.argtypes = (wintypes.HANDLE,)
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
        k.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD)
        k.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        _kernel32_dll = k
    return _kernel32_dll


def _open(pid: int, access: int) -> Any:
    if sys.platform != "win32" or not isinstance(pid, int) or pid <= 0:
        return None
    return _kernel32().OpenProcess(access | _PROCESS_QUERY_LIMITED_INFORMATION, False, pid) or None


def _start_time(handle: Any) -> int | None:
    """When the process *handle* opens started (`ProcessInfo.started`), whether it has ended or not; None when Windows
    does not say."""
    import ctypes
    from ctypes import wintypes

    times = [wintypes.FILETIME() for _ in range(4)]
    if not _kernel32().GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
        return None
    return (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime


def _info_of(handle: Any) -> ProcessInfo | None:
    import ctypes
    from ctypes import wintypes

    k = _kernel32()
    if k.WaitForSingleObject(handle, 0) != _WAIT_TIMEOUT:
        return None  # it has ended (its handle is signalled)
    started = _start_time(handle)
    if started is None:
        return None
    size = wintypes.DWORD(32768)
    name = ctypes.create_unicode_buffer(size.value)
    if not k.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
        return None
    return ProcessInfo(name.value, started)


def process_info(pid: int) -> ProcessInfo | None:
    """The running process *pid* (`ProcessInfo`: its creation time a FILETIME); None when no process has that number
    now, or it cannot be asked."""
    handle = _open(pid, _SYNCHRONIZE)
    if handle is None:
        return None
    try:
        return _info_of(handle)
    finally:
        _kernel32().CloseHandle(handle)


def process_list() -> tuple[dict[int, list[int]], int | None]:
    """Every process Windows lists, by its parent's number (a Toolhelp snapshot), and the time just before the list was
    taken (a FILETIME, as `ProcessInfo.started`): a process of the list that ends before it is opened leaves its
    number to the next process Windows starts, at once, which started after that time (`llama_server._family`). No
    process when the snapshot cannot be taken."""
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    k = _kernel32()
    now = wintypes.FILETIME()
    k.GetSystemTimePreciseAsFileTime(ctypes.byref(now))  # (the time of the list, taken before it: `ProcessInfo`'s)
    listed_at = (now.dwHighDateTime << 32) | now.dwLowDateTime
    snapshot = k.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    if not snapshot or snapshot == ctypes.c_void_p(-1).value:
        return {}, listed_at
    parents: dict[int, list[int]] = {}
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(Entry)
        more = k.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            parents.setdefault(int(entry.th32ParentProcessID), []).append(int(entry.th32ProcessID))
            more = k.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        k.CloseHandle(snapshot)
    return parents, listed_at


def wait_exit(pid: int, started: int, seconds: float) -> bool:
    """Whether process *pid* (the one that started at *started*) is gone, its handle waited for up to *seconds*."""
    handle = _open(pid, _SYNCHRONIZE)
    if handle is None:
        return True
    try:
        info = _info_of(handle)
        if info is None or info.started != started:
            return True
        return _kernel32().WaitForSingleObject(handle, max(0, int(seconds * 1000))) == _WAIT_OBJECT_0
    finally:
        _kernel32().CloseHandle(handle)


def terminate(pid: int, started: int) -> bool:
    """Process *pid* ended at once (TerminateProcess), when it is still the one that started at *started*. Whether
    it was told to."""
    handle = _open(pid, _SYNCHRONIZE | _PROCESS_TERMINATE)
    if handle is None:
        return False
    try:
        info = _info_of(handle)
        return info is not None and info.started == started and bool(_kernel32().TerminateProcess(handle, 1))
    finally:
        _kernel32().CloseHandle(handle)


def priority_class(pid: int, started: int) -> int | None:
    """Process *pid*'s priority class (GetPriorityClass), when it is still the one that started at *started*; None
    otherwise, and when Windows does not say."""
    handle = _open(pid, _SYNCHRONIZE)
    if handle is None:
        return None
    try:
        info = _info_of(handle)
        if info is None or info.started != started:
            return None
        return int(_kernel32().GetPriorityClass(handle)) or None
    finally:
        _kernel32().CloseHandle(handle)


def set_priority_class(pid: int, started: int, value: int) -> bool:
    """Process *pid* given the priority class *value* (SetPriorityClass), when it is still the one that started at
    *started*. Whether it was."""
    handle = _open(pid, _SYNCHRONIZE | _PROCESS_SET_INFORMATION)
    if handle is None:
        return False
    try:
        info = _info_of(handle)
        return info is not None and info.started == started and bool(_kernel32().SetPriorityClass(handle, value))
    finally:
        _kernel32().CloseHandle(handle)


@contextlib.contextmanager
def pinned(pid: int, started: int) -> Iterator[bool]:
    """Process *pid* held open for a block: while it is, Windows gives its number to no other process, even once it has
    ended. Whether the process held is the one that started at *started*."""
    handle = _open(pid, _SYNCHRONIZE)
    try:
        yield handle is not None and _start_time(handle) == started
    finally:
        if handle is not None:
            _kernel32().CloseHandle(handle)


# The graceful try of a stop (`llama_server`'s docstring, "Stopping"): a Ctrl+Break to the server's process group
# through its console, sent by a short-lived Python of its own - a process can attach to another's console only when it
# has none of its own, which a command run in a terminal has -, which gives up its own console first and takes no
# Ctrl+Break itself (about 0.1 s). The Ollama starter's helper before 2.0.0, unchanged.
_ASK_TO_STOP = r"""
import ctypes, sys
k = ctypes.WinDLL("kernel32")
pid = int(sys.argv[1])
k.FreeConsole()
if not k.AttachConsole(pid):
    sys.exit(2)
k.SetConsoleCtrlHandler(None, True)
sent = k.GenerateConsoleCtrlEvent(1, pid)
k.FreeConsole()
sys.exit(0 if sent else 3)
"""


def ask_to_stop(pid: int, started: int | None = None) -> bool:
    """The server *pid* sent a Ctrl+Break through its console (its process group) by the helper (`_ASK_TO_STOP`);
    whether it was delivered. *started* is not needed here: `llama_server.stop_server` holds the server's number
    meanwhile (`pinned`)."""
    python = getattr(sys, "_base_executable", "") or sys.executable
    try:
        done = subprocess.run([python, "-I", "-S", "-c", _ASK_TO_STOP, str(pid)], stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=HELPER_TIMEOUT_S,
                              creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def supported() -> bool:
    """Whether processes can be named here: always, on Windows."""
    return True


def may_set_back(value: int) -> bool:
    """Whether a process lowered from the priority class *value* may be set back at it: always, on Windows."""
    return True


def reap(proc: Any) -> None:
    """Nothing: Windows keeps no ended child for its parent to collect (`osys.procs.reap`)."""


class Mutex:
    """A named mutex, shared by every process of this Windows session that names it, taken for a block (Windows gives
    it up when a process that holds it ends); waited for up to *wait_s* seconds - `held` says whether it was taken."""

    def __init__(self, name: str, wait_s: float):
        self.name = name
        self.wait_s = wait_s
        self.handle: Any = None
        self.held = False

    def __enter__(self) -> "Mutex":
        k = _kernel32()
        self.handle = k.CreateMutexW(None, False, self.name)
        if self.handle:
            self.held = k.WaitForSingleObject(self.handle, int(self.wait_s * 1000)) in (_WAIT_OBJECT_0, _WAIT_ABANDONED)
        return self

    def __exit__(self, *_exc: Any) -> None:
        k = _kernel32()
        if self.held:
            k.ReleaseMutex(self.handle)
        if self.handle:
            k.CloseHandle(self.handle)


class Job:
    """*process* (a `subprocess.Popen` just started) and whatever it starts, ended by Windows when this process ends,
    however it ends, or at `close`: a job object that ends its processes with its last handle
    (JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE), which this process alone holds. Where Windows makes none, nothing changes."""

    _EXTENDED_LIMITS = 9  # JobObjectExtendedLimitInformation
    _KILL_ON_CLOSE = 0x2000
    _FLAGS_AT, _SIZE = 16, 144  # where the structure (JOBOBJECT_EXTENDED_LIMIT_INFORMATION, 64 bits) has its flags

    def __init__(self, process: Any):
        import ctypes
        import threading

        k = _kernel32()
        self._lock = threading.Lock()
        self._handle = k.CreateJobObjectW(None, None)
        if not self._handle:
            return
        limits = ctypes.create_string_buffer(self._SIZE)
        limits[self._FLAGS_AT:self._FLAGS_AT + 4] = self._KILL_ON_CLOSE.to_bytes(4, "little")
        if not (k.SetInformationJobObject(self._handle, self._EXTENDED_LIMITS, limits, self._SIZE)
                and k.AssignProcessToJobObject(self._handle, int(process._handle))):
            self.close()

    def close(self) -> None:
        with self._lock:
            handle, self._handle = self._handle, None
        if handle:
            _kernel32().CloseHandle(handle)


def record_lock(path: Path, wait_s: float) -> Mutex:
    """The lock of the record at *path*, shared by every TASlation process of this Windows session: a named mutex made
    from the record's path, waited for up to *wait_s* seconds."""
    return Mutex("Local\\TASlation-engine-" + hashlib.sha1(str(path).lower().encode("utf-8")).hexdigest()[:20], wait_s)


__all__ = ["HELPER_TIMEOUT_S", "Mutex", "ask_to_stop", "may_set_back", "pinned", "priority_class", "process_info",
           "process_list", "reap", "record_lock", "set_priority_class", "supported", "terminate", "wait_exit"]
