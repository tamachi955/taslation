"""The Trash of the Linux desktops (the freedesktop.org Trash specification, version 1.0, which the file managers of
GNOME, KDE, Xfce and the others keep): what `taslation.recycle` moves a file to on Linux, as it does to the Recycle Bin
on Windows, so that a delete the reader regrets can be undone in the file manager (Trash > Restore). Written from the
specification, in Python, with no package and no program of the desktop (``gio trash`` is not on every system, and a
headless one has none).

Where a file goes (`trash_for`): the home Trash (``$XDG_DATA_HOME/Trash``, ``~/.local/share/Trash`` by default) for a
file on the device it is on; for a file on another device (a second disk, a stick) the Trash at the top of that
device: ``$topdir/.Trash/$uid`` where the administrator made a ``.Trash`` with the sticky bit that is no symbolic link,
else ``$topdir/.Trash-$uid``, made (mode 0700) when there is none - one that is a symbolic link, is not a folder or is
another user's is not used. Nothing is ever copied across devices to the home Trash (which the specification allows):
a copy and a delete could lose the file halfway, so a file with no Trash on its own device stays where it is and
`Refused` says so.

How (`move`): first the file's record ``info/<name>.trashinfo`` (made with O_EXCL, so that two programs never take
the same name; ``<stem>.2<suffix>``, ``.3`` and so on when the name is taken), with ``Path=`` (percent-encoded as
the specification asks: absolute in the home Trash, from the device's top in the others) and ``DeletionDate=`` (local
time); then the file itself renamed to ``files/<name>`` - a rename on one device, which moves it whole or not at all.
When the rename fails, its record is taken back and the file has not moved. A folder goes the same way (the optional
``directorysizes`` cache is not kept: a file manager computes a size it does not find there)."""

from __future__ import annotations

import errno
import os
import stat
import time
from pathlib import Path
from urllib.parse import quote

INFO_SUFFIX = ".trashinfo"
MAX_NAMES = 10_000  # names tried in one Trash before a file is refused


class Refused(OSError):
    """The file has no Trash it can go to (none on its device that may be used), or it could not be moved there: it
    stays where it is."""


def home_trash() -> Path:
    """The home Trash: ``$XDG_DATA_HOME/Trash`` (only an absolute ``XDG_DATA_HOME`` counts, as the XDG Base
    Directory specification says), else ``~/.local/share/Trash``."""
    data = os.environ.get("XDG_DATA_HOME", "")
    base = Path(data) if data and os.path.isabs(data) else Path.home() / ".local" / "share"
    return base / "Trash"


def _device_of(path: Path) -> int | None:
    """The device of *path*, or of the nearest folder above it that exists; None when none can be looked at."""
    for p in (path, *path.parents):
        try:
            return os.lstat(p).st_dev if p == path else os.stat(p).st_dev
        except OSError:
            continue
    return None


def topdir(path: Path) -> Path:
    """The top of the device *path* is on (its mount point): the highest folder above it on the same device."""
    here = Path(os.path.realpath(path.parent))
    dev = os.stat(here).st_dev
    while here.parent != here:
        try:
            if os.stat(here.parent).st_dev != dev:
                break
        except OSError:
            break
        here = here.parent
    return here


def _own_folder(path: Path) -> bool | None:
    """Whether *path* is a folder of this user's that is no symbolic link (True), is something else (False), or is
    not there (None)."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None
    except OSError:
        return False
    return stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and os.access(path, os.W_OK | os.X_OK)


def trash_for(path: Path) -> tuple[Path, Path | None] | None:
    """The Trash *path* goes to and the top its record's ``Path=`` is relative to (None: the home Trash, absolute);
    None when it has none (the module's docstring). Makes nothing."""
    try:
        dev = os.lstat(path).st_dev
    except OSError:
        return None
    home = home_trash()
    if _device_of(home) == dev:
        return (home, None) if _own_folder(home) is not False else None
    try:
        top = topdir(path)
    except OSError:
        return None
    uid = str(os.getuid())
    admin = top / ".Trash"
    try:
        st = os.lstat(admin)
        shared = stat.S_ISDIR(st.st_mode) and bool(st.st_mode & stat.S_ISVTX)
    except OSError:
        shared = False
    if shared:
        mine = _own_folder(admin / uid)
        if mine or (mine is None and os.access(admin, os.W_OK | os.X_OK)):
            return admin / uid, top
    own = top / f".Trash-{uid}"
    mine = _own_folder(own)
    if mine or (mine is None and os.access(top, os.W_OK | os.X_OK)):
        return own, top
    return None


def can_take(path: Path) -> bool:
    """Whether *path* has a Trash to go to (`trash_for`)."""
    return trash_for(Path(path)) is not None


def _folders(trash: Path) -> tuple[Path, Path]:
    """The Trash's ``files`` and ``info`` folders, made (mode 0700) where missing; a symbolic link among them is
    refused."""
    for p in (trash, trash / "files", trash / "info"):
        try:
            os.mkdir(p, 0o700)
        except FileExistsError:
            pass
        except FileNotFoundError:
            os.makedirs(p, 0o700, exist_ok=True)
        if not _own_folder(p):
            raise Refused(errno.EPERM, "the Trash's folder is not one of this user's", str(p))
    return trash / "files", trash / "info"


def _record(info: Path, files: Path, name: str, text: bytes) -> tuple[str, Path]:
    """A new record for a file called *name* (O_EXCL; the next free name when it is taken); its name and path."""
    stem, suffix = os.path.splitext(name)
    if not stem:  # (".hidden": all of it is the stem)
        stem, suffix = name, ""
    for n in range(1, MAX_NAMES + 1):
        candidate = name if n == 1 else f"{stem}.{n}{suffix}"
        if os.path.lexists(files / candidate):
            continue
        record = info / (candidate + INFO_SUFFIX)
        try:
            fd = os.open(record, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        except FileExistsError:
            continue
        try:
            os.write(fd, text)
        except OSError:
            os.close(fd)
            os.unlink(record)
            raise
        os.close(fd)
        return candidate, record
    raise Refused(errno.EEXIST, "the Trash has no free name for it", name)


def move(path: Path) -> Path:
    """*path* moved to its Trash (the module's docstring); where it went. `Refused` when it could not go (it stays)."""
    path = Path(os.path.abspath(path))
    found = trash_for(path)
    if found is None:
        raise Refused(errno.EXDEV, "no Trash on the device of", str(path))
    trash, top = found
    files, info = _folders(trash)
    where = Path(os.path.realpath(path.parent)) / path.name
    original = str(where) if top is None else Path(os.path.relpath(where, top)).as_posix()
    text = ("[Trash Info]\nPath=" + quote(os.fsencode(original), safe="/") + "\nDeletionDate="
            + time.strftime("%Y-%m-%dT%H:%M:%S") + "\n").encode("ascii")
    name, record = _record(info, files, path.name, text)
    try:
        os.rename(path, files / name)
    except OSError as e:
        try:
            os.unlink(record)
        except OSError:
            pass
        raise Refused(e.errno or errno.EIO, f"the Trash did not take it ({e.strerror or e})", str(path)) from e
    return files / name


__all__ = ["Refused", "can_take", "home_trash", "move", "topdir", "trash_for"]
