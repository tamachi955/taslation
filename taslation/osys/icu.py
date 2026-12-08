"""ICU's line-break iterator, which finds Thai words with its dictionary (`taslation.render.breaks`), from the system's
own copy of ICU and nowhere else: TASlation brings none, and where there is none the rules of `render.breaks` stand
in.

Windows: ``icu.dll`` in the system folder (Windows 10 version 1903 and later), ``icuuc.dll`` before it - as it always
was. Linux: the newest ``libicuuc.so.<major>`` in the system's library folders (`LINUX_FOLDERS`, the distribution's
multiarch folder first; never one a variable such as ``LD_LIBRARY_PATH`` points to), whose functions carry ICU's
version suffix (``ubrk_open_74``: ICU renames its C functions by major version unless it was built not to - then the
plain name is tried); its Thai dictionary is in ``libicudata``, which the library loads itself. macOS: the system's
``libicucore`` is no public interface of Apple's, so ICU is asked through one that is - CoreFoundation's
``CFStringTokenizer`` with its line-break unit (`taslation.osys.macos.line_breaks`), which runs that ICU with its Thai
dictionary -; what `load` gives there has a ``line_cuts(data, units, locale)`` in place of the four functions."""

from __future__ import annotations

import ctypes
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from . import LINUX, MACOS, WINDOWS, family

FUNCTIONS = ("ubrk_open", "ubrk_first", "ubrk_next", "ubrk_close")
_SONAME = re.compile(r"libicuuc\.so\.(\d+)$")


def _declare(lib: Any, suffix: str) -> Any:
    """The break iterator's four functions of *lib* (named with *suffix*) with their types declared; a namespace with
    them under their plain names (AttributeError when one is missing)."""
    found = SimpleNamespace(library=lib)
    for name in FUNCTIONS:
        setattr(found, name, getattr(lib, name + suffix))
    found.ubrk_open.restype = ctypes.c_void_p
    found.ubrk_open.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int32,
                                ctypes.POINTER(ctypes.c_int)]
    found.ubrk_first.restype = ctypes.c_int32
    found.ubrk_first.argtypes = [ctypes.c_void_p]
    found.ubrk_next.restype = ctypes.c_int32
    found.ubrk_next.argtypes = [ctypes.c_void_p]
    found.ubrk_close.restype = None
    found.ubrk_close.argtypes = [ctypes.c_void_p]
    return found


def _windows() -> Any:
    """Windows' ICU from the system folder, its functions declared on the library itself; None where there is none."""
    system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    for name in ("icu.dll", "icuuc.dll"):
        try:
            lib = ctypes.WinDLL(str(system / name))  # type: ignore[attr-defined]
            lib.ubrk_open.restype = ctypes.c_void_p
            lib.ubrk_open.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int32,
                                      ctypes.POINTER(ctypes.c_int)]
            lib.ubrk_first.restype = ctypes.c_int32
            lib.ubrk_first.argtypes = [ctypes.c_void_p]
            lib.ubrk_next.restype = ctypes.c_int32
            lib.ubrk_next.argtypes = [ctypes.c_void_p]
            lib.ubrk_close.restype = None
            lib.ubrk_close.argtypes = [ctypes.c_void_p]
        except (OSError, AttributeError):
            continue
        return lib
    return None


def linux_folders() -> list[Path]:
    """The system's library folders a Linux ICU is looked for in, the distribution's multiarch folder first
    (``/usr/lib/x86_64-linux-gnu`` on Debian and Ubuntu, ``/usr/lib64`` on Fedora)."""
    arch = getattr(sys.implementation, "_multiarch", "") or ""
    found = []
    for base in ("/usr/lib", "/lib"):
        if arch:
            found.append(Path(base) / arch)
    found += [Path("/usr/lib64"), Path("/lib64"), Path("/usr/lib"), Path("/lib")]
    return list(dict.fromkeys(found))


def linux_candidates(folders: list[Path] | None = None) -> list[tuple[Path, int]]:
    """The ``libicuuc.so.<major>`` files in *folders* (`linux_folders`), the newest major first."""
    found: dict[int, Path] = {}
    for folder in folders if folders is not None else linux_folders():
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for name in names:
            m = _SONAME.match(name)
            if m and int(m.group(1)) not in found:
                found[int(m.group(1))] = folder / name
    return [(found[major], major) for major in sorted(found, reverse=True)]


def _linux() -> Any:
    """Linux's ICU (the module's docstring); None where there is none or its functions are not found."""
    for path, major in linux_candidates():
        try:
            lib = ctypes.CDLL(str(path))
        except OSError:
            continue
        for suffix in (f"_{major}", ""):
            try:
                return _declare(lib, suffix)
            except AttributeError:
                continue
    return None


def _macos() -> Any:
    """macOS's line breaks through CoreFoundation (the module's docstring); None where it does not load."""
    from . import macos

    if not macos.line_breaks_available():
        return None
    return SimpleNamespace(library="CoreFoundation (CFStringTokenizer)", line_cuts=macos.line_breaks)


def load() -> Any:
    """The break iterator's library of this system (the module's docstring), with `FUNCTIONS` as attributes (on
    macOS a ``line_cuts`` function instead); None where there is none."""
    system = family()
    if system == WINDOWS:
        return _windows()
    if system == LINUX:
        return _linux()
    if system == MACOS:
        return _macos()
    return None


__all__ = ["FUNCTIONS", "linux_candidates", "linux_folders", "load"]
