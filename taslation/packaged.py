"""Whether this copy of TASlation runs from an installed package (TRIAL: the MSIX package tools/build_msix.py makes,
docs/DEVELOPMENT.md, "A trial MSIX package"), where the program folder is read-only and the package's own updates come
with it.

It is told by one file the build writes into the program folder (`MARKER`, beside the ``taslation`` package: the
folder ``config.REPO_DIR`` names), never by Windows' package identity: a process started by another packaged program
can inherit that program's identity, and TASlation may be started from one. Every part of the program that acts
otherwise in a package asks `packaged` - and nothing else:

* ``config.default_models_dir``: the models folder is the state folder's ``models`` (``~/.taslation/models``), not the
  program folder's;
* ``config.Settings.config_file``: no taslation.toml is looked for in the program folder;
* ``ui.updates.start_check_due``, ``ui.groups.help_entries``, ``ui.dialogs.system_page`` and ``ui.app``'s
  ``open_updates``: no look for a new version, no Help > Check for updates..., no box for the daily look.

Without the file nothing of this changes: a source checkout and an installation by install.cmd or install.sh never
have it."""

from __future__ import annotations

from pathlib import Path

MARKER = "taslation-packaged.txt"  # in the program folder, written by tools/build_msix.py
ROOT = Path(__file__).resolve().parent.parent  # the program folder (``config.REPO_DIR``; computed here: config imports this)


def packaged(root: Path | str | None = None) -> bool:
    """Whether the program folder *root* (by default this program's, `ROOT`) holds the marker of an installed package.
    Looked at each time it is asked (one look at the disk)."""
    return (Path(root) if root is not None else ROOT).joinpath(MARKER).is_file()
