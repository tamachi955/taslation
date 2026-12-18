"""The operating system's small services, behind one seam: which family of systems runs (`family`: "windows",
"linux", "macos" or "other"), and the modules that hold what differs between them. Windows' implementation is the code
TASlation has always run, called unchanged (most of it still lives where it always did, in the module that uses it:
`taslation.protect`'s DPAPI, `taslation.llama_server`'s Win32 process helpers, `taslation.recycle`'s shell operation,
`taslation.threads`); what is here is what the other systems need, and what both share.

What is behind the seam, and where each system stands (stages 1 and 3a of the port, docs/DEVELOPMENT.md "Other
operating systems: where the port stands"):

=====================  ===========================  ===============================  ===============================
service                Windows                      Linux                            macOS
=====================  ===========================  ===============================  ===============================
saved-file protection  DPAPI (`protect`)            a key in the Secret Service       a key in the login keychain
                                                    (`keystore`), AES-GCM sealed     (`keystore`, `macos`), AES-GCM
                                                    (`protect`)                      sealed (`protect`)
translation program    Win32 helpers (`winprocs`),  /proc, signals to its process    libproc (`macos`), signals to
(`llama_server`)       asked through `procs`        group, nice, flock (`procs`)     its group, flock (`procs`)
thread priority,       SetThreadPriority,           nice of the thread, only where   quality of service; a power
keep awake (`threads`) SetThreadExecutionState      it can be undone; nothing awake  assertion (`macos`)
trash (`recycle`)      the Recycle Bin (shell)      the freedesktop.org Trash         the Finder's Trash
                                                    (`trash`)                        (NSFileManager: `macos`)
Thai line breaks       icu.dll / icuuc.dll from     libicuuc.so.NN from the system's  ICU through CoreFoundation's
(`render.breaks`)      System32 (`icu`)             library folders (`icu`)           tokenizer (`icu`, `macos`)
system fonts           Windows' Fonts folder        known paths, then fontconfig     CoreText's cascade, known
(`render.fonts`)                                    (`fontconfig`)                   paths (`macos`)
light or dark          the app mode in the          the settings portal's colour     the appearance's preference
(`appearance`)         registry (`ui.theme`)        scheme over D-Bus, else GTK's    (CoreFoundation: `macos`)
                                                    and kdeglobals' settings
window part            capture, layer, keys         X11 (stage 2: `capture.x11`,     its own (stage 3b:
                                                    `x11_system`); in a Wayland      `capture.macos`) where its
                                                    session the shared window,       preflights pass: a desktop
                                                    full screen (`capture.wayland`,  session (`display_session`:
                                                    `display_session`); none:        "aqua") and two permissions
                                                    refused, with why
=====================  ===========================  ===============================  ===============================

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


def x11_system() -> bool:
    """Whether the system that runs is one whose window part is X11's: Linux and the BSDs (Tk draws through X there; a
    Wayland session runs it under XWayland - `display_session` tells the sessions apart). Windows and macOS have their
    own. By `family`, looked up at each call (a test stands in for Linux by patching it), and ``sys.platform`` for a
    BSD, whose family is `OTHER`. The one place of this rule: `capture.x11.ON_X11` is its answer as the window's part
    is imported (`capture.wayland.ON_WAYLAND` with a Wayland session), `cli.window_part_preflight` and `appearance`
    ask it."""
    return family() == LINUX or "bsd" in sys.platform


ARM64 = "arm64"  # `machine` on a Mac with Apple silicon


def machine() -> str:
    """The processor's architecture as the system's kernel names it ("arm64" on Apple silicon, "x86_64"), by
    ``os.uname`` - a system call: Python's platform module may start a program to find it out
    (tests/test_no_console.py) -; "" on Windows, which has no ``os.uname`` (nothing asks it there)."""
    uname = getattr(os, "uname", None)
    return str(uname().machine) if uname is not None else ""


# What the install, the update, setup_models.py and doctor say on a Mac with an Intel processor (`intel_mac`)
INTEL_MAC_UNSUPPORTED = "Intel Macs are no longer supported: TASlation runs on Macs with Apple silicon only."


def intel_mac() -> bool:
    """Whether this is a Mac with an Intel processor, which TASlation no longer supports (llama.cpp builds its
    translation program for Apple silicon alone, and PyTorch for nothing else either): macOS, and neither the kernel
    (`machine`) nor the hardware (``hw.optional.arm64``, which says 1 to a program run under Rosetta 2 on Apple silicon
    too) says arm64. False off macOS."""
    return family() == MACOS and machine() != ARM64 and not _hardware_arm64()


def _hardware_arm64() -> bool:
    """(macOS) Whether the hardware is Apple silicon: ``sysctlbyname("hw.optional.arm64")`` says 1 (an Intel Mac
    has no such key, or 0); False where it cannot be asked."""
    try:
        import ctypes

        value, size = ctypes.c_int(0), ctypes.c_size_t(ctypes.sizeof(ctypes.c_int))
        libc = ctypes.CDLL(None)
        return libc.sysctlbyname(b"hw.optional.arm64", ctypes.byref(value), ctypes.byref(size), None, 0) == 0 \
            and value.value == 1
    except (OSError, AttributeError, TypeError):
        return False


X11, WAYLAND, AQUA = "x11", "wayland", "aqua"


def _aqua_session() -> bool:
    """(macOS) Whether the window server gives this process a session (`osys.macos.aqua_session`)."""
    from . import macos

    return macos.aqua_session()


def display_session(environ: Mapping[str, str] | None = None) -> str:
    """The kind of desktop session this process runs in on Linux and the BSDs, from its environment *environ*
    (``os.environ`` when None): what the session says it is (``XDG_SESSION_TYPE``: "x11" or "wayland"), else
    `WAYLAND` where a Wayland compositor is named (``WAYLAND_DISPLAY``), else `X11` where an X display is
    (``DISPLAY``), else "" (a console, a remote shell without a display). A Wayland session with XWayland has a
    ``DISPLAY`` too: it is Wayland's all the same, the other programs' windows being Wayland's. On macOS `AQUA` where
    the window server gives this process a session (a person logged in at the computer, a runner's own session;
    `_aqua_session`), else "" (a login over ssh, a daemon) - an X server there (XQuartz) is no session of the
    viewer's. "" on Windows, whose desktop is its own."""
    if family() == WINDOWS:
        return ""
    if family() == MACOS:
        return AQUA if _aqua_session() else ""
    env = os.environ if environ is None else environ
    said = env.get("XDG_SESSION_TYPE", "").strip().lower()
    if said in (X11, WAYLAND):
        return said
    if env.get("WAYLAND_DISPLAY"):
        return WAYLAND
    return X11 if env.get("DISPLAY") else ""


__all__ = ["AQUA", "ARM64", "FAMILIES", "LINUX", "MACOS", "OTHER", "WAYLAND", "WINDOWS", "X11", "display_session",
           "family", "is_posix", "is_windows", "machine", "x11_system"]
