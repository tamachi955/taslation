"""The system's fonts as fontconfig finds them, on Linux: the file of the font that best answers a pattern such as
"sans-serif:lang=ja:weight=bold" (`match`) - the one the desktop itself would draw such text in, wherever the
distribution keeps its fonts (Debian's /usr/share/fonts/truetype/..., Fedora's /usr/share/fonts/google-noto-cjk/...,
the person's own in ~/.local/share/fonts) and whatever it has of them. The lettering asks it for a script's font
where none of the files it knows by their path is there (`render.fonts`), and the side panes for the window
language's (`panes.font_path`).

From the system's own ``libfontconfig.so.1`` in its library folders (`icu.linux_folders`: never one a variable such as
``LD_LIBRARY_PATH`` points to), through ctypes: the configuration the system and the person set (the fonts' folders,
their aliases: "sans-serif" is the desktop's sans), the pattern completed as fontconfig completes one for a program
(FcConfigSubstitute, FcDefaultSubstitute), the best match, its file and its face's index in a collection. Nothing is
installed, cached on disk or sent anywhere; only the fonts' names and files are read. fontconfig always answers with
some font - the nearest it has -, so whether that font draws the text is for the caller to see (`render.fonts.covers`,
`panes.has_glyph`). None on Windows and macOS (their fonts are known by their files there), and where the library is
not found."""

from __future__ import annotations

import ctypes
import functools
import threading
from typing import Any

from . import LINUX, family

LIBRARY = "libfontconfig.so.1"
MATCH_PATTERN = 0  # FcMatchPattern: the substitutions made for a program's request
RESULT_MATCH = 0  # FcResultMatch
FACE_BITS = 0xFFFF  # FC_INDEX's face in a collection; above it, a variable font's named instance (FreeType's rule)
_lock = threading.Lock()  # fontconfig's configuration is used by one thread at a time
_lib: Any = None
_config: Any = None
_tried = False


def _declare(lib: Any) -> Any:
    """*lib*'s functions used here, their types declared."""
    vp = ctypes.c_void_p
    lib.FcInitLoadConfigAndFonts.restype = vp
    lib.FcInitLoadConfigAndFonts.argtypes = []
    lib.FcNameParse.restype = vp
    lib.FcNameParse.argtypes = [ctypes.c_char_p]
    lib.FcConfigSubstitute.restype = ctypes.c_int
    lib.FcConfigSubstitute.argtypes = [vp, vp, ctypes.c_int]
    lib.FcDefaultSubstitute.restype = None
    lib.FcDefaultSubstitute.argtypes = [vp]
    lib.FcFontMatch.restype = vp
    lib.FcFontMatch.argtypes = [vp, vp, ctypes.POINTER(ctypes.c_int)]
    lib.FcPatternGetString.restype = ctypes.c_int
    lib.FcPatternGetString.argtypes = [vp, ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(ctypes.c_char_p)]
    lib.FcPatternGetInteger.restype = ctypes.c_int
    lib.FcPatternGetInteger.argtypes = [vp, ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    lib.FcPatternDestroy.restype = None
    lib.FcPatternDestroy.argtypes = [vp]
    return lib


def _load() -> tuple[Any, Any]:
    """(the library, its configuration with the system's fonts) once a process; (None, None) off Linux or where the
    library or its configuration is not there."""
    global _lib, _config, _tried
    if _tried:
        return _lib, _config
    _tried = True
    if family() != LINUX:
        return None, None
    from .icu import linux_folders

    for folder in linux_folders():
        path = folder / LIBRARY
        if not path.is_file():
            continue
        try:
            lib = _declare(ctypes.CDLL(str(path)))
            config = lib.FcInitLoadConfigAndFonts()
        except (OSError, AttributeError):
            continue
        if config:
            _lib, _config = lib, config
            break
    return _lib, _config


def available() -> bool:
    """Whether fontconfig is there to ask (Linux with its library)."""
    with _lock:
        return _load()[0] is not None


@functools.lru_cache(maxsize=64)
def match(pattern: str) -> str | None:
    """The file of the font fontconfig finds best for *pattern* (its own syntax: "family:property=value:...", such as
    "sans-serif:lang=ja:weight=bold"), as "path#index" for a face of a collection other than its first (the path
    `render.fonts.load_font` takes); None where fontconfig is not there or names no file. Kept for the process: the
    fonts installed while TASlation runs are found at its next start."""
    with _lock:
        lib, config = _load()
        if lib is None:
            return None
        asked = lib.FcNameParse(pattern.encode("utf-8"))
        if not asked:
            return None
        found = None
        try:
            lib.FcConfigSubstitute(config, asked, MATCH_PATTERN)
            lib.FcDefaultSubstitute(asked)
            result = ctypes.c_int(0)
            found = lib.FcFontMatch(config, asked, ctypes.byref(result))
            if not found:
                return None
            file = ctypes.c_char_p()
            if lib.FcPatternGetString(found, b"file", 0, ctypes.byref(file)) != RESULT_MATCH or not file.value:
                return None
            index = ctypes.c_int(0)
            if lib.FcPatternGetInteger(found, b"index", 0, ctypes.byref(index)) != RESULT_MATCH:
                index.value = 0
            face = index.value & FACE_BITS  # (a variable font's named instance in the bits above: not a face)
            path = file.value.decode("utf-8", "surrogateescape")
            return f"{path}#{face}" if face > 0 else path
        finally:
            if found:
                lib.FcPatternDestroy(found)
            lib.FcPatternDestroy(asked)


__all__ = ["LIBRARY", "available", "match"]
