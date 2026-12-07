"""The operating system's small services, behind one seam: which family of systems runs (`family`: "windows",
"linux", "macos" or "other"), and the modules that hold what differs between them. Windows' implementation is the code
TASlation has always run, called unchanged (most of it still lives where it always did, in the module that uses it:
`taslation.protect`'s DPAPI, `taslation.llama_server`'s Win32 process helpers, `taslation.recycle`'s shell operation,
`taslation.threads`); what is here is what the other systems need, and what both share.

What is behind the seam, and where each system stands (stage 1 of the port, docs/DEVELOPMENT.md "Other operating
systems: where the port stands"):

=====================  ===========================  ===============================  ==============================
service                Windows                      Linux                            macOS
=====================  ===========================  ===============================  ==============================
saved-file protection  DPAPI (`protect`)            a key in the Secret Service       not yet: refuses to save
                                                    (`keystore`), AES-GCM sealed
                                                    (`protect`)
translation program    Win32 helpers                /proc, signals to its process    not yet: as before (its own
(`llama_server`)       (`llama_server`)             group, nice, flock (`procs`)     child only, SIGTERM)
thread priority,       SetThreadPriority,           nice of the thread, only where   nothing
keep awake (`threads`) SetThreadExecutionState      it can be undone; nothing awake
trash (`recycle`)      the Recycle Bin (shell)      the freedesktop.org Trash         not yet: refuses
                                                    (`trash`)
Thai line breaks       icu.dll / icuuc.dll from     libicuuc.so.NN from the system's  not yet: the module's own
(`render.breaks`)      System32 (`icu`)             library folders (`icu`)           rules
window part            capture, layer, keys         X11 (stage 2, under way:         not yet (stage 3)
                                                    `capture.x11`); a Wayland
                                                    session or none: refused,
                                                    with why (`display_session`)
=====================  ===========================  ===============================  ==============================

Nothing here reaches the network, and nothing here writes a page or a text of a book anywhere. The family is read
from ``sys.platform`` at each call, so that a test stands in for another system by patching `family` (or
``sys.platform``); the names that are fixed per system (`taslation.llama_server.EXE_NAME` and the like) are taken at
import, for the system that runs."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping

WINDOWS, LINUX, MACOS, OTHER = "windows", "linux", "macos", "other"
FAMILIES = (WINDOWS, LINUX, MACOS, OTHER)


def family(platform: str | None = None) -> str:
    """The family of operating systems *platform* (``sys.platform`` when None) belongs to: `WINDOWS` ("win32"),
    `LINUX` ("linux", any version), `MACOS` ("darwin"), else `OTHER`."""
    name = sys.platform if platform is None else platform
    if name == "win32":
        return WINDOWS
    if name.startswith("linux"):
        return LINUX
    if name == "darwin":
        return MACOS
    return OTHER


def is_windows() -> bool:
    """Whether Windows runs (`family`)."""
    return family() == WINDOWS


def is_posix() -> bool:
    """Whether a POSIX system runs: Linux, macOS or another one (anything but Windows)."""
    return family() != WINDOWS


X11, WAYLAND = "x11", "wayland"


def display_session(environ: Mapping[str, str] | None = None) -> str:
    """The kind of desktop session this process runs in on Linux and the BSDs, from its environment *environ*
    (``os.environ`` when None): what the session says it is (``XDG_SESSION_TYPE``: "x11" or "wayland"), else
    `WAYLAND` where a Wayland compositor is named (``WAYLAND_DISPLAY``), else `X11` where an X display is
    (``DISPLAY``), else "" (a console, a remote shell without a display). A Wayland session with XWayland has a
    ``DISPLAY`` too: it is Wayland's all the same, the other programs' windows being Wayland's. "" on Windows and
    macOS, whose desktops are their own."""
    if family() in (WINDOWS, MACOS):
        return ""
    env = os.environ if environ is None else environ
    said = env.get("XDG_SESSION_TYPE", "").strip().lower()
    if said in (X11, WAYLAND):
        return said
    if env.get("WAYLAND_DISPLAY"):
        return WAYLAND
    return X11 if env.get("DISPLAY") else ""


__all__ = ["FAMILIES", "LINUX", "MACOS", "OTHER", "WAYLAND", "WINDOWS", "X11", "display_session", "family",
           "is_posix", "is_windows"]
