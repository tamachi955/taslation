"""The window's texts that name a file or a step of Windows' own - install.cmd, update.cmd, a double-click on one of
them - and the texts shown in their place on Linux and macOS, where TASlation is installed again with install.sh, run
in a terminal in TASlation's folder, and updated by update.sh in a terminal window (Update now: its own sentence, which
names no Windows file; where no terminal program is found, the sentence of `ELSEWHERE` in its place;
docs/DEVELOPMENT.md, "Other operating systems: where the port stands"). On Windows every such text stays byte for byte
what it was.

Two kinds of text say it, and each has a whole sentence of its own for each side in every language - none is put
together from parts, so that no language is left with half a sentence of Windows in it:

* the window's own keys (`taslation.i18n`, English is the key): `ELSEWHERE` maps the Windows key to the key shown on
  Linux and macOS, a key of its own translated in the same feature module as the Windows one (``caches_help``,
  ``script_shaping``, ``updates``); the window says ``_(for_system(key))``, and the key scanner of the catalogue's
  tests reads both sides of the pair from that call;
* the working parts' Messages (`taslation.messages`): the code stays, the template is chosen by the system -
  `taslation.messages.TEMPLATES` is Windows', `taslation.messages.TEMPLATES_ELSEWHERE` the Linux and macOS one for the
  codes that name install.cmd, and every language module of `taslation.message_texts` has both
  (`taslation.message_texts.catalog` takes the system's).

`WINDOWS_ONLY` holds the keys that name a file of Windows' and are said on Windows alone, each with why. The tests
(tests/test_systemtexts.py) sweep every key of every catalogue and every message template, in every language, for the
names of Windows' files (`WINDOWS_FILES`) and find each such text in one table or the other; and they render every text
of Linux and macOS in all the window's languages and find none of those names in it, nor a double-click on a file
(`DOUBLE_CLICK`, the words the Windows texts use for it), but install.sh. The system is read at each call
(`taslation.osys.family`, which a test patches to stand in for another one)."""

from __future__ import annotations

import re

from . import osys

INSTALLER = "./install.sh"  # what the texts of Linux and macOS name: the installer, run in TASlation's folder

# Windows' key -> the key the window shows in its place on Linux and macOS (both translated in the same feature module)
ELSEWHERE: dict[str, str] = {
    # the encrypted export's package (cryptography) missing: the Translation bookshelf (ui/dialogs/caches.py)
    "Export and import are not installed. Double-click install.cmd in the TASlation folder.":
        "Export and import are not installed. Open a terminal in the TASlation folder and run ./install.sh.",
    # a script that cannot be shaped here (uharfbuzz missing): the setup banner's notice (ui/status.py)
    "Lettering in {language} cannot be shaped on this computer: its letters are drawn one by one, so conjuncts and "
    "vowel signs come out wrong. Run install.cmd again to install what is missing.":
        "Lettering in {language} cannot be shaped on this computer: its letters are drawn one by one, so conjuncts "
        "and vowel signs come out wrong. To install what is missing, open a terminal in the TASlation folder and run "
        "./install.sh again.",
    # Help > Check for updates... with a newer version out, in a copy that is no git clone (ui/dialogs/updates.py):
    # on Windows Update now runs update.cmd; on Linux and macOS update.sh in a terminal window (a sentence of its own,
    # `ui.updates.in_a_terminal`), and this one where no terminal program is found (`ui.updates.updates_itself`)
    "Update now closes TASlation, downloads the new version from GitHub, updates the program files and starts "
    "TASlation again. The files it replaces are kept: update.cmd -Back goes back to this version.":
        "On this system TASlation does not update itself: download the new version from GitHub, unpack it over this "
        "TASlation folder, then open a terminal in the folder and run ./install.sh again.",
}

# keys that name a file of Windows' and are said on Windows alone -> why no other system meets them
WINDOWS_ONLY: dict[str, str] = {
    "update.cmd could not be started ({reason}).": (
        "said by Windows' Update now alone (`ui.updates.launch_update`); on Linux and macOS Update now opens a "
        "terminal window, whose failures are said in words of their own (`ui.updates.launch_in_terminal`)"),
}

# the names of Windows' own files and scripts that no text of Linux and macOS may name (a word ending in .cmd, .ps1,
# .exe or .bat: install.cmd, update.cmd, uninstall.cmd, install.ps1, llama-server.exe, ...)
WINDOWS_FILES = re.compile(r"[\w.-]+\.(?:cmd|ps1|exe|bat)\b", re.IGNORECASE)
# a double-click on a file, in the words the Windows texts of the window's languages use for it (lower case): never in
# a text of Linux and macOS that says how to install (a double-click on a page's bubble is another matter, and stays)
DOUBLE_CLICK = ("double-click", "ダブルクリック", "doble clic", "clique duas vezes", "double-cliquez", "doppelklick",
                "doppio clic", "dubbelklik", "kliknij dwukrotnie", "дважды щёлкните", "çift tıklayın", "klik dua kali",
                "nhấp đúp", "双击", "雙擊", "두 번 클릭", "ดับเบิลคลิก")


def on_windows(system: str | None = None) -> bool:
    """Whether *system* (`osys.family`'s name; the one that runs when None) is Windows."""
    return (system or osys.family()) == osys.WINDOWS


def for_system(key: str, windows: bool | None = None) -> str:
    """The window's key to say for *key* (a key of `ELSEWHERE`, as Windows says it): *key* itself on Windows, its
    Linux and macOS key elsewhere. *windows* None reads the system that runs; True or False says which side is meant
    (the update dialog's, whose button decides: `ui.updates.updates_itself`). A key that names nothing of Windows' is
    the same on every system."""
    if windows is None:
        windows = on_windows()
    return key if windows else ELSEWHERE.get(key, key)


__all__ = ["DOUBLE_CLICK", "ELSEWHERE", "INSTALLER", "WINDOWS_FILES", "WINDOWS_ONLY", "for_system", "on_windows"]
