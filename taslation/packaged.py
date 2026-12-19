"""Whether this copy of TASlation runs from an installed package (TRIAL: the MSIX package tools/build_msix.py makes,
docs/DEVELOPMENT.md, "A trial MSIX package"), where the program folder is read-only and the package's own updates come
with it.

It is told by one file the build writes into the program folder (`MARKER`, beside the ``taslation`` package: the
folder ``config.REPO_DIR`` names), never by Windows' package identity: a process started by another packaged program
can inherit that program's identity, and TASlation may be started from one. Every part of the program that acts
otherwise in a package asks `packaged` - and nothing else:

* ``config.default_models_dir``: the models folder is the package's own data folder (`package_data_dir`), which
  Windows removes with the package, not the program folder's;
* ``config.Settings.config_file``: no taslation.toml is looked for in the program folder;
* ``ui.updates.start_check_due``, ``ui.groups.help_entries``, ``ui.dialogs.system_page`` and ``ui.app``'s
  ``open_updates``: no look for a new version, no Help > Check for updates..., no box for the daily look;
* ``ui.app`` at the start: the setup window (``ui.dialogs.package_setup``) when the models are not there, as no
  install.cmd comes with a package;
* ``systemtexts.for_system``, ``messages``, ``notice`` and ``cli`` (doctor's lines, the "could not start" box): the
  texts that would send the person to install.cmd, update.cmd or Help > Check for updates name what a package has
  instead;
* ``taslation.__main__`` (`leave_foreign_tcl`): TCL_LIBRARY and TK_LIBRARY, which another Tcl installed may have set,
  are left out of the process's environment before tkinter is imported.

Without the file nothing of this changes: a source checkout and an installation by install.cmd or install.sh never
have it.

Windows' package identity is asked only where the marker said yes (`package_data_dir`), and only to find the package's
own data folder - never to decide whether this is a package."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

MARKER = "taslation-packaged.txt"  # in the program folder, written by tools/build_msix.py
ROOT = Path(__file__).resolve().parent.parent  # the program folder (``config.REPO_DIR``; computed here: config imports this)
# the package's data folder under %LOCALAPPDATA%\Packages\<family name>: what a packaged program writes to
# %LOCALAPPDATA%\TASlation lands there, and Windows removes it with the package
DATA_FOLDER = ("LocalCache", "Local", "TASlation")

ERROR_INSUFFICIENT_BUFFER = 122
APPMODEL_ERROR_NO_PACKAGE = 15700
# Tcl's and Tk's own variables, which a computer with another Tcl installed may have set: a Tcl or Tk that takes them
# looks for its init.tcl or tk.tcl there, and one of another Tcl (or none) stops the window before it shows. The
# package's Python is isolated by its ._pth file, which isolates Python, not Tcl; its Tcl and Tk find their own
# libraries in the package without these (`leave_foreign_tcl`).
TCL_VARIABLES = ("TCL_LIBRARY", "TK_LIBRARY")


def packaged(root: Path | str | None = None) -> bool:
    """Whether the program folder *root* (by default this program's, `ROOT`) holds the marker of an installed package.
    Looked at each time it is asked (one look at the disk)."""
    return (Path(root) if root is not None else ROOT).joinpath(MARKER).is_file()


def leave_foreign_tcl(root: Path | str | None = None, environ: Any = None) -> list[str]:
    """In an installed package only (`packaged` of *root*): `TCL_VARIABLES` removed from this process's environment
    (*environ*, by default ``os.environ``, which Windows' own environment follows) and so from every process it starts,
    before tkinter is first imported (``taslation.__main__`` asks first of all), so that the package's Tcl and Tk read
    their own libraries. The names removed; nothing anywhere else."""
    if not packaged(root):
        return []
    environ = os.environ if environ is None else environ
    gone = [name for name in TCL_VARIABLES if name in environ]
    for name in gone:
        environ.pop(name, None)
    return gone


def _package_string(function_name: str) -> str | None:
    """What kernel32's *function_name* (GetCurrentPackageFamilyName, GetCurrentPackagePath: both fill a buffer of
    UINT32 length) answers for this process, or None: no package identity (APPMODEL_ERROR_NO_PACKAGE), not Windows,
    a Windows without the function, or any other answer."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        function = getattr(ctypes.WinDLL("kernel32"), function_name)
        function.argtypes = [ctypes.POINTER(ctypes.c_uint32), wintypes.LPWSTR]
        function.restype = ctypes.c_long
        length = ctypes.c_uint32(0)
        if function(ctypes.byref(length), None) != ERROR_INSUFFICIENT_BUFFER or not length.value:
            return None
        buffer = ctypes.create_unicode_buffer(length.value + 1)
        length = ctypes.c_uint32(length.value + 1)
        if function(ctypes.byref(length), buffer) != 0:
            return None
        return buffer.value or None
    except (AttributeError, OSError, ValueError):
        return None


def current_package() -> tuple[str, Path] | None:
    """This process's package identity as Windows gives it: (family name, the package's install folder), or None
    when it has none (`_package_string`). Asked only by `package_data_dir`, after `packaged` said yes."""
    family = _package_string("GetCurrentPackageFamilyName")
    path = _package_string("GetCurrentPackagePath")
    if not family or not path:
        return None
    return family, Path(path)


def _inside(folder: Path, parent: Path) -> bool:
    """Whether *folder* is *parent* or lies in it, the way Windows compares paths (case and slashes ignored)."""
    def norm(path: Path) -> str:
        try:
            path = path.resolve()
        except OSError:
            pass
        return os.path.normcase(os.path.normpath(str(path)))

    child, base = norm(folder), norm(parent)
    return child == base or child.startswith(base.rstrip("\\/") + os.sep)


def local_app_data() -> Path:
    """The person's real local application data folder (%LOCALAPPDATA%; ~/AppData/Local where it is not set)."""
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")


def package_data_dir(root: Path | str | None = None) -> Path | None:
    """The package's own data folder, as its real path, which other programs (setup_models.py, llama-server) see as
    it is: ``%LOCALAPPDATA%\\Packages\\<family name>\\LocalCache\\Local\\TASlation``. Windows removes it with the
    package. None where this is no package (`packaged`), where Windows gives this process no package identity, or
    where the identity is not that of the package the program folder *root* (by default `ROOT`) belongs to - a process
    started by another packaged program can carry that program's identity: the caller then keeps its folder of
    before (the state folder's)."""
    folder = Path(root) if root is not None else ROOT
    if not packaged(folder):
        return None
    identity = current_package()
    if identity is None:
        return None
    family, install = identity
    if not _inside(folder, install):
        return None
    return local_app_data() / "Packages" / family / Path(*DATA_FOLDER)
