"""Processes on the POSIX systems, for the translation program TASlation starts (`taslation.llama_server`, whose
Windows half - Toolhelp, process handles, priority classes, the named mutex, the Ctrl+Break helper - stays where it
always was, unchanged): who a process is, the processes it started, the signals that stop it, its priority, and the
lock of the record every TASlation process shares. Linux reads ``/proc``; macOS, which has none, asks libproc
(`osys.macos`: ``proc_pidinfo``, ``proc_pidpath``, ``proc_listallpids``); on another POSIX system a process cannot be
named (`info` is None), so that the engine there serves its own child alone, as before the port.

Who a process is (`info`): its program (``/proc/<pid>/exe``) and when it started (``/proc/<pid>/stat``'s
``starttime``, in clock ticks since the system's start: the same number names the same process, a reused number has
another, as Windows' creation time does). A process that has ended but whose parent has not reaped it yet (a zombie,
state ``Z``) is no process here. A program deleted while it runs (``/proc/<pid>/exe`` ends with " (deleted)") keeps
its path without those words. On macOS the program is libproc's path of it and the start is ``proc_bsdinfo``'s, in
microseconds since 1970 (macOS gives a number out again sooner than Linux - below 100,000 -, which the start tells
apart); a zombie (``SZOMB``) is no process there either.

Stopping (`ask_to_stop`, `kill`): the server runs in a session and a process group of its own (``start_new_session``:
`llama_server._spawn`), as on Windows in a console and a group of its own. The graceful try is SIGINT to its group:
llama-server's own handler takes SIGINT (and SIGTERM) and ends the server after the task under way, as at any normal
end; a second one would abort it. Then, after `llama_server.STOP_WAIT_S`, SIGKILL to the group (TerminateProcess's
like) - to the process alone for one that is not its group's leader. A signal goes only to the process that started
at the time recorded (`same`), looked at just before it is sent; Linux reuses a number only once every number up to
``pid_max`` (4,194,304 on 64-bit systems with systemd) has been given out, so the moment between the look and the
signal is no practical risk, and nothing holds the number meanwhile as a Windows handle does (`pinned`).

Priority (`nice_of`, `set_nice`, `reversible`): Windows' priority classes stand for nice values (`NICE_OF_CLASS`;
`class_of_nice` the other way). macOS keeps one nice value for a process (``setpriority`` of the process: no thread
list), and lets a process that is not root raise it but never lower it again - so nothing is lowered there
(`reversible`: no ``RLIMIT_NICE``, no ``CAP_SYS_NICE``). Linux keeps a nice value per thread: a process is reniced
thread by thread (``/proc/<pid>/task``), each thread it starts later taking the value of the thread that starts it.
Any process may raise its own threads' nice value (compute lower) and that of the processes of its user; it may lower
it again (back towards normal) only within its ``RLIMIT_NICE`` (a nice value of ``20 - limit`` at the lowest; the limit
is 0 on most systems, so: never) or with ``CAP_SYS_NICE`` (root has it). So a priority is only lowered where the way
back is allowed (`reversible`): a server lowered for the work behind the reader that could not be raised again would
compute the reader's own page at the lower priority for the rest of its life. Where it is not allowed - most desktops -
the engine and the threads keep the priority they started with (`taslation.llama_server.Engine._yield`,
`taslation.threads`). Not done here: control groups (systemd's ``CPUWeight`` of a scope of its own), the one way an
unprivileged process could give way and take it back - and with the kernel's automatic grouping by session
(``CONFIG_SCHED_AUTOGROUP``), a nice value orders a process only against the others of its session, which a server in
a session of its own is not; not measured.

The record's lock (`FileLock`): ``flock`` on a file beside the record (``<record>.lock``, empty: it holds nothing),
which the system lets go of when the process that holds it ends, as Windows does a named mutex; waited for in steps
of `LOCK_STEP_S`. Re-entered by the thread that holds it (as a mutex is): the lock is taken once, counted."""

from __future__ import annotations

import errno
import os
import signal
import threading
import time
from pathlib import Path
from typing import Any, NamedTuple

from . import LINUX, MACOS, family

PROC = Path("/proc")
LOCK_STEP_S = 0.05  # how often a lock held by another process is tried again
WAIT_STEP_S = 0.02  # how often a process waited for is looked at
DELETED = " (deleted)"  # what /proc/<pid>/exe ends with for a program deleted while it runs
CAP_SYS_NICE = 23  # the capability's bit in /proc/self/status's CapEff

# Windows' priority classes as nice values (`taslation.llama_server`'s *_PRIORITY_CLASS), and back (`class_of_nice`)
IDLE, BELOW_NORMAL, NORMAL, ABOVE_NORMAL, HIGH, REALTIME = 0x40, 0x4000, 0x20, 0x8000, 0x80, 0x100
NICE_OF_CLASS = {IDLE: 19, BELOW_NORMAL: 10, NORMAL: 0, ABOVE_NORMAL: -5, HIGH: -10, REALTIME: -20}


class Info(NamedTuple):
    """A running process: its program's full path and when it started (clock ticks since the system's start; on macOS
    microseconds since 1970)."""

    exe: str
    started: int


def supported() -> bool:
    """Whether processes can be named here (`info`): Linux, with ``/proc``; macOS, with libproc."""
    system = family()
    if system == MACOS:
        from . import macos

        return macos.libproc() is not None
    return system == LINUX and (PROC / "self" / "stat").is_file()


def _mac_info(pid: int) -> Info | None:
    """(macOS) The running process *pid* from libproc (the module's docstring), None for none or a zombie."""
    from . import macos

    found = macos.bsd_info(pid)
    if found is None or found.pbi_status == macos.SZOMB:
        return None
    exe = macos.program_of(pid)
    if not exe:
        return None
    return Info(exe, int(found.pbi_start_tvsec) * 1_000_000 + int(found.pbi_start_tvusec))


def _mac_parents() -> dict[int, list[int]]:
    """(macOS) Every running process's children by its parent's number, from libproc."""
    from . import macos

    found: dict[int, list[int]] = {}
    for pid in macos.pids():
        info_ = macos.bsd_info(pid)
        if info_ is None or info_.pbi_status == macos.SZOMB:
            continue
        found.setdefault(int(info_.pbi_ppid), []).append(pid)
    return found


def _stat(pid: int) -> list[str] | None:
    """The fields of ``/proc/<pid>/stat`` after the program's name (the 3rd on: state, ppid, ...); None when there is
    no such process or it cannot be read. The name is in brackets and may hold spaces and brackets itself: what comes
    after its last closing bracket is split."""
    try:
        raw = (PROC / str(pid) / "stat").read_bytes()
    except OSError:
        return None
    end = raw.rfind(b")")
    if end < 0:
        return None
    return raw[end + 1:].decode("ascii", "replace").split()


def info(pid: int) -> Info | None:
    """The running process *pid* (`Info`), None when there is none now (a zombie included), it cannot be asked, or
    this system cannot name processes (`supported`)."""
    if not isinstance(pid, int) or pid <= 0 or not supported():
        return None
    if family() == MACOS:
        return _mac_info(pid)
    fields = _stat(pid)
    if fields is None or len(fields) < 20 or fields[0] in ("Z", "X", "x"):
        return None
    try:
        started = int(fields[19])  # (the 22nd field: starttime)
        exe = os.readlink(PROC / str(pid) / "exe")
    except (OSError, ValueError):
        return None
    if exe.endswith(DELETED):
        exe = exe[: -len(DELETED)]
    return Info(exe, started)


def same(pid: Any, started: Any) -> bool:
    """Whether process *pid* runs and is the one that started at *started*."""
    if not isinstance(pid, int) or not isinstance(started, int):
        return False
    found = info(pid)
    return found is not None and found.started == started


def parents() -> dict[int, list[int]]:
    """Every running process's children, by the parent's number (from ``/proc/<pid>/stat``'s ppid; on macOS from
    libproc); empty where processes cannot be named."""
    found: dict[int, list[int]] = {}
    if not supported():
        return found
    if family() == MACOS:
        return _mac_parents()
    try:
        names = os.listdir(PROC)
    except OSError:
        return found
    for name in names:
        if not name.isdigit():
            continue
        fields = _stat(int(name))
        if fields is None or len(fields) < 2 or fields[0] in ("Z", "X", "x"):
            continue
        try:
            found.setdefault(int(fields[1]), []).append(int(name))
        except ValueError:
            continue
    return found


def wait_gone(pid: int, started: int, seconds: float) -> bool:
    """Whether process *pid* (the one that started at *started*) is gone, looked at every `WAIT_STEP_S` for up to
    *seconds*."""
    deadline = time.monotonic() + max(0.0, seconds)
    while True:
        if not same(pid, started):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(WAIT_STEP_S)


def _signal(pid: int, sig: int) -> bool:
    """*sig* to process *pid*'s group when it leads one (the server: its own session), else to it alone; whether it
    was sent."""
    try:
        if os.getpgid(pid) == pid:
            os.killpg(pid, sig)
        else:
            os.kill(pid, sig)
    except (ProcessLookupError, PermissionError, OSError):
        return False
    return True


def ask_to_stop(pid: int, started: int | None = None) -> bool:
    """SIGINT to the server *pid* and its group (the module's docstring), when it is still the one that started at
    *started* (any process *pid* when None); whether it was sent."""
    if started is not None and not same(pid, started):
        return False
    return _signal(pid, signal.SIGINT)


def kill(pid: int, started: int) -> bool:
    """SIGKILL to process *pid* (its group when it leads one), when it is still the one that started at *started*;
    whether it was sent."""
    if not same(pid, started):
        return False
    return _signal(pid, signal.SIGKILL)


# ------------------------------------------------------------------ priority
def class_of_nice(nice: int) -> int:
    """The Windows priority class a nice value stands for (`NICE_OF_CLASS`, to the nearest one at or below it)."""
    if nice >= 15:
        return IDLE
    if nice >= 5:
        return BELOW_NORMAL
    if nice > -5:
        return NORMAL
    if nice > -10:
        return ABOVE_NORMAL
    if nice > -20:
        return HIGH
    return REALTIME


def nice_of(pid: int) -> int | None:
    """Process *pid*'s nice value (its main thread's), None when it cannot be read."""
    try:
        return os.getpriority(os.PRIO_PROCESS, pid)
    except (OSError, AttributeError):
        return None


def threads_of(pid: int) -> list[int]:
    """The threads of process *pid* (``/proc/<pid>/task``), its own number alone where they cannot be listed."""
    try:
        found = [int(name) for name in os.listdir(PROC / str(pid) / "task") if name.isdigit()]
    except OSError:
        return [pid]
    return found or [pid]


def set_nice(pid: int, nice: int) -> bool:
    """Every thread of process *pid* given the nice value *nice*; whether each was (a raise of priority the system
    does not allow - the module's docstring - fails, and the threads changed before it are left as they are)."""
    done = True
    for tid in threads_of(pid):
        try:
            os.setpriority(os.PRIO_PROCESS, tid, int(nice))
        except ProcessLookupError:
            continue  # (a thread that ended meanwhile)
        except (OSError, AttributeError):
            done = False
            break
    return done


def _nice_floor() -> int:
    """The lowest nice value this process may set (its ``RLIMIT_NICE``: ``20 - limit``); -20 with CAP_SYS_NICE. On
    macOS, which has neither, -20 for root and 20 (none lower than the highest) for anyone else."""
    if family() == MACOS:
        try:
            return -20 if os.geteuid() == 0 else 20
        except AttributeError:
            return 20
    if _has_cap_sys_nice():
        return -20
    try:
        import resource

        limit = resource.getrlimit(resource.RLIMIT_NICE)[0]
    except (ImportError, AttributeError, OSError, ValueError):
        return 20
    if limit == getattr(resource, "RLIM_INFINITY", -1):
        return -20
    return max(-20, 20 - int(limit))


def _has_cap_sys_nice() -> bool:
    """Whether this process has CAP_SYS_NICE (root has it), as /proc/self/status's CapEff says."""
    try:
        for line in (PROC / "self" / "status").read_text("ascii", "replace").splitlines():
            if line.startswith("CapEff:"):
                return bool(int(line.split()[1], 16) >> CAP_SYS_NICE & 1)
    except (OSError, ValueError, IndexError):
        pass
    try:
        return os.geteuid() == 0
    except AttributeError:
        return False


def reversible(nice: int) -> bool:
    """Whether this process may set a nice value of *nice* again once it was raised above it (the module's
    docstring): where it may not, no priority is lowered."""
    return supported() and _nice_floor() <= int(nice)


# ------------------------------------------------------------------ the record's lock
class FileLock:
    """``flock`` on *path* (made when there is none; it holds nothing) for a block, across processes, re-entered by
    the thread that holds it; waited for up to *timeout* seconds - `held` says whether it was taken."""

    _guard = threading.RLock()  # (one thread of this process at a time; a thread may enter again)
    _depth: dict[str, int] = {}
    _files: dict[str, Any] = {}

    def __init__(self, path: Path | str, timeout: float):
        self.path = str(path)
        self.timeout = timeout
        self.held = False
        self._entered = False

    def __enter__(self) -> "FileLock":
        if not self._guard.acquire(timeout=self.timeout):
            return self
        self._entered = True
        depth = self._depth.get(self.path, 0)
        if depth:
            self._depth[self.path] = depth + 1
            self.held = True
            return self
        self.held = self._take()
        if self.held:
            self._depth[self.path] = 1
        return self

    def _take(self) -> bool:
        try:
            import fcntl
        except ImportError:
            return False
        try:
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
            handle = open(self.path, "a+b")
        except OSError:
            return False
        deadline = time.monotonic() + self.timeout
        while True:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as e:
                if e.errno not in (errno.EWOULDBLOCK, errno.EAGAIN, errno.EACCES) or time.monotonic() >= deadline:
                    handle.close()
                    return False
                time.sleep(LOCK_STEP_S)
                continue
            self._files[self.path] = handle
            return True

    def __exit__(self, *_exc: Any) -> None:
        if not self._entered:
            return
        try:
            if self.held:
                depth = self._depth.get(self.path, 1) - 1
                if depth > 0:
                    self._depth[self.path] = depth
                else:
                    self._depth.pop(self.path, None)
                    handle = self._files.pop(self.path, None)
                    if handle is not None:
                        try:
                            import fcntl

                            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                        except (ImportError, OSError):
                            pass
                        handle.close()
        finally:
            self._entered = False
            self._guard.release()


__all__ = ["FileLock", "Info", "NICE_OF_CLASS", "ask_to_stop", "class_of_nice", "info", "kill", "nice_of", "parents",
           "reversible", "same", "set_nice", "supported", "threads_of", "wait_gone"]
