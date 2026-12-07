"""The window's threads with Windows: a worker thread's lower priority (`lower_priority`: the pipeline's models
warmed, so that the viewer and the window keep up with the reader) - but never while it holds what a page job waits
for (`at_least_normal`) -, and the PC and the display kept awake while the window is open (`keep_awake`,
`release_awake`).

On Linux a thread's priority is its own nice value (`taslation.osys.procs`): below normal is the process's main
thread's value plus `NICE_BELOW`, normal is the main thread's. A thread is lowered only where it may be raised again
(`osys.procs.reversible`: ``RLIMIT_NICE`` or ``CAP_SYS_NICE``; not on most systems) - lowered for good, it would hold
the layout model's lock below normal while a page job waits for it, the very priority inversion `at_least_normal`
exists for -; elsewhere it stays at normal, and `set_priority` says False. A thread of its own that ends with its one
task and never needs normal again (the inpainting's pass after the page: `render.artwork.ArtEraser._forward_later`)
is lowered *for_good* wherever lowering is allowed, as on Windows. Keeping the computer awake is the window's (stage 2
of the port): nothing on Linux yet. Elsewhere (macOS, for now) none of it does anything."""

from __future__ import annotations

import ctypes
import os
import sys
import threading
from contextlib import contextmanager
from typing import Iterator

NICE_BELOW = 5  # Linux: how much nicer than the process's main thread a thread below normal is


def thread_priority() -> int | None:
    """The calling thread's Windows priority (0 normal, -1 below normal; None elsewhere or when it cannot be read). On
    Linux the same two values, from its nice value against the main thread's (`_linux_priority`)."""
    if sys.platform != "win32":
        return _linux_priority()
    try:
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        kernel32.GetCurrentThread.restype = ctypes.c_void_p
        kernel32.GetThreadPriority.argtypes = [ctypes.c_void_p]
        value = int(kernel32.GetThreadPriority(kernel32.GetCurrentThread()))
    except Exception:  # noqa: BLE001 - nothing depends on it
        return None
    return None if value == 0x7FFFFFFF else value  # THREAD_PRIORITY_ERROR_RETURN


def set_priority(priority: int, for_good: bool = False) -> bool:
    """Set the calling thread's Windows priority (THREAD_PRIORITY_*: -1 below normal, 0 normal); False elsewhere. On
    Linux its nice value, where that may be undone or the thread is lowered *for_good* (`_linux_set`)."""
    if sys.platform != "win32":
        return _linux_set(priority, for_good)
    try:
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        kernel32.GetCurrentThread.restype = ctypes.c_void_p
        kernel32.SetThreadPriority.argtypes = [ctypes.c_void_p, ctypes.c_int]
        return bool(kernel32.SetThreadPriority(kernel32.GetCurrentThread(), int(priority)))
    except Exception:  # noqa: BLE001
        return False


BELOW_NORMAL = -1  # THREAD_PRIORITY_BELOW_NORMAL
NORMAL = 0  # THREAD_PRIORITY_NORMAL


def _linux_base() -> int | None:
    """(Linux) The nice value of the process's main thread, what a thread at normal has; None where it cannot be read
    or this system is not one `osys.procs` names processes on."""
    from .osys import procs

    if not procs.supported():
        return None
    return procs.nice_of(os.getpid())


def _linux_priority() -> int | None:
    """(Linux) `BELOW_NORMAL` for a thread nicer than the main thread, else `NORMAL`; None where it cannot be read."""
    base = _linux_base()
    if base is None:
        return None
    try:
        nice = os.getpriority(os.PRIO_PROCESS, threading.get_native_id())
    except (OSError, AttributeError):
        return None
    return BELOW_NORMAL if nice > base else NORMAL


def _linux_set(priority: int, for_good: bool = False) -> bool:
    """(Linux) The calling thread at the main thread's nice value (`NORMAL`) or `NICE_BELOW` above it (below normal),
    only where this process may set the main thread's value again (`osys.procs.reversible`) - or, lowered *for_good*,
    wherever a thread may be made nicer (always, for an unprivileged process); whether it was set."""
    from .osys import procs

    base = _linux_base()
    if base is None or priority not in (NORMAL, BELOW_NORMAL):
        return False
    if not procs.reversible(base) and not (for_good and priority == BELOW_NORMAL):
        return False
    try:
        os.setpriority(os.PRIO_PROCESS, threading.get_native_id(),
                       min(19, base + NICE_BELOW) if priority == BELOW_NORMAL else base)
    except (OSError, AttributeError):
        return False
    return True


def lower_priority(for_good: bool = False) -> int | None:
    """The calling thread at BELOW_NORMAL priority (a worker beside the page on show); what it had before. *for_good*:
    a thread that never goes back to normal (on Linux it is lowered then even where it could not be raised again)."""
    before = thread_priority()
    set_priority(BELOW_NORMAL, for_good)
    return before


@contextmanager
def at_least_normal() -> Iterator[bool]:
    """The calling thread at NORMAL priority at least while the block runs, its own priority back after it; whether it
    was raised (False: at normal or above already, or where it cannot be set). For what a page job may wait for -
    the layout model's lock and LaMa's, taken within it (`detect.layout.LayoutModel.detect`,
    `render.artwork.ArtEraser._fill`): the start's warm-up runs below normal (`Pipeline._warm`) and loads the models
    under their locks, and a page job that came meanwhile waited for as long as a busy processor left that low thread
    time (priority inversion: the suspected cause of 24 s of waits for the layout model on the owner's viewer). Raised
    while it holds the lock, it gets the processor as the page job would, and what it does outside stays below. A
    thread's priority is within its process's class: a process run below normal (GitHub's runners) stays so."""
    before = thread_priority()
    raised = before is not None and before < NORMAL and set_priority(NORMAL)
    try:
        yield bool(raised)
    finally:
        if raised and before is not None:
            set_priority(before)


def keep_awake(display: bool) -> None:
    """Keep the PC from sleeping (Windows), and with *display* the display too: the window asks for both while it is
    open, since a viewer stops repainting once the display is off (`release_awake` lets go of both)."""
    if sys.platform != "win32":
        return
    try:
        es_continuous, es_system, es_display = 0x80000000, 0x00000001, 0x00000002
        flags = es_continuous | es_system | (es_display if display else 0)
        ctypes.windll.kernel32.SetThreadExecutionState(flags)
    except Exception:
        pass


def release_awake() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
    except Exception:
        pass
