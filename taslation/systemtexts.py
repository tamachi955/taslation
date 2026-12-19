"""The window's texts that name a file or a step of Windows' own - install.cmd, update.cmd, a double-click on one of
them - and the texts shown in their place on Linux and macOS, where TASlation is installed again with install.sh, run
in a terminal in TASlation's folder, and updated by update.sh in a terminal window (Update now: its own sentence, which
names no Windows file; where no terminal program is found, the sentence of `ELSEWHERE` in its place;
docs/DEVELOPMENT.md, "Other operating systems: where the port stands"). On Windows every such text stays byte for byte
what it was.

Two kinds of text say it, and each has a whole sentence of its own for each side in every language - none is put
together from parts, so that no language is left with half a sentence of Windows in it:

* the window's own keys (`taslation.i18n`, English is the key): `ELSEWHERE` maps the Windows key to the key shown on
  Linux and macOS, a key of its own translated in the same feature module as the Windows one (``translation_files``,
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
(`taslation.osys.family`, which a test patches to stand in for another one).

The texts that name a part of Windows' desktop rather than a file - the Recycle Bin, the taskbar, Windows' display
and colour settings, "your PC", a Windows user, Japanese この PC - are paired the same way: `WORDS` maps the Windows key
to the key of Linux (neutral words: the trash, the desktop's panel, your computer, a user account), `MAC_WORDS` to
macOS's own where the Mac has its own word (the Trash, the Dock, your Mac, the login keychain); both translated in
locales/features/system_words.py, with each language's word for them (废纸篓 and Prullenmand on a Mac, ゴミ箱, Çöp
Kutusu, ...). The Messages' are `taslation.messages.TEMPLATES_WORDS` and ``TEMPLATES_MAC_WORDS``. The sweep reads
every text the window shows off Windows, in every language, for the words of `WINDOWS_WORDS`.

One rule lays each catalogue's tables over Windows' text, `layered`: Windows' own as it is; on any other system the
whole sentences of `ELSEWHERE` and the words of `WORDS` in its place, and on macOS the words of `MAC_WORDS` over those.
The window's keys (`for_system`), the Messages' English (`taslation.messages.english_templates`, a Message's own text)
and each language's templates (`taslation.message_texts.catalog`) all go through it; the tables stay apart, one set
per catalogue.

An installed package (TRIAL, `taslation.packaged.packaged`: Windows alone) has no install.cmd, no update.cmd and no
look for a new version: the models come from its setup window at the start (``ui.dialogs.package_setup``), a part of
the program from Windows' repair or a new install of the package. Its texts take the place of Windows' there:
`PACKAGED` for the window's keys (each a key of its own, translated in locales/features/package_setup.py), and
``TEMPLATES_PACKAGED`` for the Messages (`taslation.messages` and each language's module). Without the package's
marker nothing of them is ever said; a key with no text of the package's is said as Windows says it."""

from __future__ import annotations

import re
from collections import ChainMap
from collections.abc import Mapping

from . import osys

INSTALLER = "./install.sh"  # what the texts of Linux and macOS name: the installer, run in TASlation's folder

# Windows' key -> the key the window shows in its place on Linux and macOS (both translated in the same feature module)
ELSEWHERE: dict[str, str] = {
    # the package (cryptography) that reads a file of the earlier encrypted export missing: the Translation bookshelf's
    # Import... (ui/dialogs/caches.py)
    "This file of an earlier version of TASlation needs a part that is not installed: double-click install.cmd in "
    "the TASlation folder.":
        "This file of an earlier version of TASlation needs a part that is not installed: open a terminal in the "
        "TASlation folder and run ./install.sh.",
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

# Windows' key -> the key shown on Linux, and on macOS where `MAC_WORDS` has none, for the texts that name a part of
# Windows' desktop rather than a file: the Recycle Bin, the taskbar, Windows' display and colour settings, "your PC",
# a Windows user, Japanese この PC. Neutral words there (the trash, the desktop's panel, your computer, a user
# account). The keys of Linux and macOS are translated in locales/features/system_words.py; Windows' stay where they
# were, byte for byte.
WORDS: dict[str, str] = {
    # File > Translation bookshelf: Delete (ui/dialogs/caches.py): the trash (Linux), the Trash (macOS)
    "Move the saved translations of {book} in {language} to the Recycle Bin? Its saved translations in other "
    "languages stay. You can restore the file from the Recycle Bin.":
        "Move the saved translations of {book} in {language} to the trash? Its saved translations in other "
        "languages stay. You can restore the file from the trash.",
    "Nothing was deleted: the saved translations of {book} in {language} could not go to the Recycle Bin. Open "
    "folder shows the file; delete it there if you want it gone.":
        "Nothing was deleted: the saved translations of {book} in {language} could not go to the trash. Open folder "
        "shows the file; delete it there if you want it gone.",
    "The saved translations of {book} in {language} are in the Recycle Bin; restore them from there to have them "
    "back.":
        "The saved translations of {book} in {language} are in the trash; restore them from there to have them "
        "back.",
    "Move these {n} saved translations to the Recycle Bin: {names}? Each is one book in one language; the books' "
    "translations in other languages stay. You can restore the files from the Recycle Bin.":
        "Move these {n} saved translations to the trash: {names}? Each is one book in one language; the books' "
        "translations in other languages stay. You can restore the files from the trash.",
    "{n} of them could not go to the Recycle Bin and were not deleted: {names}. Open folder shows the files; delete "
    "them there if you want them gone.":
        "{n} of them could not go to the trash and were not deleted: {names}. Open folder shows the files; delete "
        "them there if you want them gone.",
    "{n} saved translations are in the Recycle Bin; restore them from there to have them back.":
        "{n} saved translations are in the trash; restore them from there to have them back.",
    # Help > One mode: the translation program that does not answer (ui/dialogs/help.py)
    "The translation program starts by itself. If new pages are not translated, press Translate in a moment; if "
    "that does not help, restart your PC.":
        "The translation program starts by itself. If new pages are not translated, press Translate in a moment; if "
        "that does not help, restart your computer.",
    # Help > Your data: the key of the saved files is in the user's keyring (Linux) or login keychain (macOS), not
    # a Windows user's (`taslation.protect`)
    "The translations, series dictionaries and notes are protected for your Windows user on this computer: copied to "
    "another computer, or opened by another Windows user, they cannot be read. Programs you run yourself can still "
    "read them.":
        "The translations, series dictionaries and notes are protected for your user account on this computer: copied "
        "to another computer, or opened by another user, they cannot be read. Programs you run yourself can still read "
        "them.",
    # Help > Your data: what leaves the saved files unreadable there
    "To keep a spare, or to move a book's translations to another computer, export them in File > Translation "
    "bookshelf...: Export translations... writes the chosen book's translations to a file, Export dictionary... the "
    "dictionary of its series, and Import... reads such a file back in. Notes stay on this computer. If the "
    "translations matter to you, keep such files: an administrator's reset of your Windows password, a new Windows "
    "profile or a reinstalled Windows leaves the saved files unreadable.":
        "To keep a spare, or to move a book's translations to another computer, export them in File > Translation "
        "bookshelf...: Export translations... writes the chosen book's translations to a file, Export dictionary... "
        "the dictionary of its series, and Import... reads such a file back in. Notes stay on this computer. If the "
        "translations matter to you, keep such files: a keyring made afresh (as when its password is lost), a new user "
        "account or a reinstalled system leaves the saved files unreadable.",
    # a font of the series sheet or of a lettering kind (ui/dialogs/glossary.py, ui/dialogs/review.py): Japanese
    # この PC
    "Installed here: {file}":
        "Installed on this computer: {file}",
    "Not installed on this computer: the automatic font is used instead.":
        "Not installed on this computer, so the automatic font is used instead.",
    "The font \"{font}\" is not installed on this computer: the automatic font is used instead.":
        "The font \"{font}\" is not installed on this computer, so the automatic font is used instead.",
    # the left pane with no room (ui/seethrough.py `room_note`): TASlation's own window has no taskbar button off
    # Windows; on X11 a window of its own stands for it in the desktop's panel or window list (`ui.menu_way`: said only
    # while the window manager keeps it there, else `seethrough.NO_ROOM_WIDER`), on macOS TASlation's icon in the Dock
    "The controls have no room beside the page. Click TASlation's button on the taskbar for the menu.":
        "The controls have no room beside the page. Click TASlation in the desktop's panel or window list for the "
        "menu.",
    # Help > One mode: the same, and the key that opens the menu (no key named: its key is the person's)
    "The panes lie on the viewer's ground beside the page, and a pane hides where it would come near the page. "
    "TASlation's taskbar button then opens a menu with the left pane's controls and the seven menus from File to "
    "Help.":
        "The panes lie on the viewer's ground beside the page, and a pane hides where it would come near the page. "
        "TASlation in the desktop's panel or window list (where the desktop shows one), or the key that opens the "
        "menu, then opens a menu with the left pane's controls and the seven menus from File to Help; a wider viewer "
        "window brings the panes back.",
    # a minimised browser (ui/live.py): the desktop's panel or window list (Linux), the Dock (macOS)
    "Waiting: the browser window with the book is minimised. Click it on the taskbar to bring it back.":
        "Waiting: the browser window with the book is minimised. Bring it back from your desktop's panel or window "
        "list.",
    # the viewer chosen was minimised and is shown again (ui/viewers.py, ui/trouble.py)
    "Viewer: {title}  (restored from the taskbar)":
        "Viewer: {title}  (it was minimised: shown again)",
    # Settings > Window: the text size (ui/dialogs/settings.py)
    "The size of the dialogs' text, times what Windows sets for the monitor (100 %: as Windows has it).":
        "The size of the dialogs' text, times what the desktop sets for the screen (100 %: as the desktop has it).",
    # Settings > Window: the colours - off Windows the system's light or dark as `osys.appearance` reads it (macOS's
    # appearance, the desktop's colour scheme): its first choice and its tip, where it can be read
    # (`ui.dialogs.settings.theme_choices`, `theme_tip`; else Light and Dark alone, `THEME_TIP_FIXED`)
    "As Windows is set":
        "As the system is set",
    "The dialogs' colours: light, dark, or as Windows has them for apps (the app mode in Windows' colour settings). "
    "The side panes take theirs from the ground of the page in the viewer. While Windows' high contrast is on, the "
    "dialogs take Windows' colours.":
        "The dialogs' colours: light, dark, or as the system is set (light or dark, followed as it changes). The side "
        "panes take theirs from the ground of the page in the viewer.",
    # the Shortcut keys dialog: a key the system keeps for itself (`ui.shortcuts.system_key`: Tab, F10 and Alt+F4 on
    # the X11 desktops as on Windows; a Mac's are said in its own words first, `ui.shortcuts.MAC_KEYBOARD_TEXTS`)
    "{key} is a key of Windows.":
        "{key} is a key of the desktop: it moves between the controls, opens the menus or closes the window.",
}

# Windows' key -> macOS's own key, where the Mac has its own word: the Trash, the Dock, "your Mac", the login keychain
MAC_WORDS: dict[str, str] = {
    "Move the saved translations of {book} in {language} to the Recycle Bin? Its saved translations in other "
    "languages stay. You can restore the file from the Recycle Bin.":
        "Move the saved translations of {book} in {language} to the Trash? Its saved translations in other "
        "languages stay. You can restore the file from the Trash.",
    "Nothing was deleted: the saved translations of {book} in {language} could not go to the Recycle Bin. Open "
    "folder shows the file; delete it there if you want it gone.":
        "Nothing was deleted: the saved translations of {book} in {language} could not go to the Trash. Open folder "
        "shows the file; delete it there if you want it gone.",
    "The saved translations of {book} in {language} are in the Recycle Bin; restore them from there to have them "
    "back.":
        "The saved translations of {book} in {language} are in the Trash; restore them from there to have them "
        "back.",
    "Move these {n} saved translations to the Recycle Bin: {names}? Each is one book in one language; the books' "
    "translations in other languages stay. You can restore the files from the Recycle Bin.":
        "Move these {n} saved translations to the Trash: {names}? Each is one book in one language; the books' "
        "translations in other languages stay. You can restore the files from the Trash.",
    "{n} of them could not go to the Recycle Bin and were not deleted: {names}. Open folder shows the files; delete "
    "them there if you want them gone.":
        "{n} of them could not go to the Trash and were not deleted: {names}. Open folder shows the files; delete "
        "them there if you want them gone.",
    "{n} saved translations are in the Recycle Bin; restore them from there to have them back.":
        "{n} saved translations are in the Trash; restore them from there to have them back.",
    "The translation program starts by itself. If new pages are not translated, press Translate in a moment; if "
    "that does not help, restart your PC.":
        "The translation program starts by itself. If new pages are not translated, press Translate in a moment; if "
        "that does not help, restart your Mac.",
    "To keep a spare, or to move a book's translations to another computer, export them in File > Translation "
    "bookshelf...: Export translations... writes the chosen book's translations to a file, Export dictionary... the "
    "dictionary of its series, and Import... reads such a file back in. Notes stay on this computer. If the "
    "translations matter to you, keep such files: an administrator's reset of your Windows password, a new Windows "
    "profile or a reinstalled Windows leaves the saved files unreadable.":
        "To keep a spare, or to move a book's translations to another computer, export them in File > Translation "
        "bookshelf...: Export translations... writes the chosen book's translations to a file, Export dictionary... "
        "the dictionary of its series, and Import... reads such a file back in. Notes stay on this computer. If the "
        "translations matter to you, keep such files: a login keychain reset (as when your password is reset without "
        "the old one), a new user account or a reinstalled macOS leaves the saved files unreadable.",
    "Installed here: {file}":
        "Installed on this Mac: {file}",
    "Not installed on this computer: the automatic font is used instead.":
        "Not installed on this Mac: the automatic font is used instead.",
    "The font \"{font}\" is not installed on this computer: the automatic font is used instead.":
        "The font \"{font}\" is not installed on this Mac: the automatic font is used instead.",
    "Waiting: the browser window with the book is minimised. Click it on the taskbar to bring it back.":
        "Waiting: the browser window with the book is minimised. Click it in the Dock to bring it back.",
    "The size of the dialogs' text, times what Windows sets for the monitor (100 %: as Windows has it).":
        "The size of the dialogs' text, times its usual size on this Mac (100 %: as macOS has it).",
    # the left pane with no room, and Help > One mode: TASlation's icon in the Dock (a click on it comes to Tk as the
    # application's reopening, `ui.menu_way`)
    "The controls have no room beside the page. Click TASlation's button on the taskbar for the menu.":
        "The controls have no room beside the page. Click TASlation's icon in the Dock for the menu.",
    "The panes lie on the viewer's ground beside the page, and a pane hides where it would come near the page. "
    "TASlation's taskbar button then opens a menu with the left pane's controls and the seven menus from File to "
    "Help.":
        "The panes lie on the viewer's ground beside the page, and a pane hides where it would come near the page. "
        "TASlation's icon in the Dock, or the key that opens the menu, then opens a menu with the left pane's "
        "controls and the seven menus from File to Help; a wider viewer window brings the panes back.",
}

# Windows' key -> the key the window shows in its place in an installed package (`taslation.packaged.packaged`;
# Windows alone): no install.cmd and no look for a new version come with it (translated in
# locales/features/package_setup.py). The texts of Linux and macOS are never the package's.
PACKAGED: dict[str, str] = {
    # the package (cryptography) that reads a file of the earlier encrypted export: the package has only the
    # dependencies of pyproject.toml, not the "backup" extra (ui/dialogs/caches.py)
    "This file of an earlier version of TASlation needs a part that is not installed: double-click install.cmd in "
    "the TASlation folder.":
        "This file of an earlier version of TASlation needs a part that this installation of TASlation does not "
        "include.",
    # a script that cannot be shaped here (uharfbuzz, which the package holds, missing or broken): its files are
    # Windows' to repair (ui/status.py)
    "Lettering in {language} cannot be shaped on this computer: its letters are drawn one by one, so conjuncts and "
    "vowel signs come out wrong. Run install.cmd again to install what is missing.":
        "Lettering in {language} cannot be shaped on this computer: its letters are drawn one by one, so conjuncts "
        "and vowel signs come out wrong. A part of TASlation is missing or damaged: repair or reinstall TASlation in "
        "Settings > Apps.",
    # Help > Your data: no Check for updates... and no check_update.py in a package; the downloads it makes are its
    # setup window's (ui/dialogs/help.py)
    "While you read, TASlation sends nothing anywhere but to the translation program on this computer. The network "
    "is used only when you install or update TASlation, when you agree to download a translation model, which "
    "TASlation offers when the model for the language you translate into is not installed, and, only if you turn it "
    "on or choose Help > Check for updates..., to look for a new version: then check_update.py, a program of its "
    "own, asks GitHub for one small file.":
        "While you read, TASlation sends nothing anywhere but to the translation program on this computer. The "
        "network is used only when you install or update TASlation, and when you agree to download what it needs: "
        "the OCR models, the fonts and a translation model at its first start, and another translation model when the "
        "language you translate into needs one.",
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
# the parts of Windows' desktop by name, in the words the Windows texts of the window's languages use for them: no text
# the window shows on Linux and macOS says one (the sweep of tests/test_systemtexts.py). Windows itself, "PC", the
# Recycle Bin, the taskbar, Explorer, the Start menu, the Control Panel; the trash words Linux shares with Windows
# (Corbeille, Papierkorb, Cestino, Kosz, Корзина, 回收站, 휴지통, ...) are not among them.
WINDOWS_WORDS = re.compile(
    r"\bWindows\b|\bPC\b|\bpc\b|Recycle Bin|[Tt]askbar|File Explorer|Start menu|Control Panel"
    r"|ごみ箱|タスクバー|エクスプローラー|スタート メニュー|コントロール パネル"  # ja
    r"|Papelera de reciclaje|barra de tareas"  # es
    r"|barra de tarefas"  # pt
    r"|barre des tâches"  # fr
    r"|Taskleiste"  # de
    r"|barra delle applicazioni"  # it
    r"|taakbalk"  # nl
    r"|pas(?:ek|ku|kiem) zadań"  # pl
    r"|панел(?:и|ь|ью) задач"  # ru
    r"|görev çubuğ|Geri Dönüşüm"  # tr
    r"|bilah tugas"  # id
    r"|thanh tác vụ"  # vi
    r"|任务栏"  # zh
    r"|工作列|資源回收筒"  # zh-tw
    r"|작업 표시줄"  # ko
    r"|แถบงาน|ถังรีไซเคิล|พีซี")  # th


def on_windows(system: str | None = None) -> bool:
    """Whether *system* (`osys.family`'s name; the one that runs when None, read at each call) is Windows."""
    return (system or osys.family()) == osys.WINDOWS


def in_package() -> bool:
    """Whether this program runs from an installed package (`taslation.packaged.packaged`, read at each call)."""
    from .packaged import packaged

    return packaged()


def layered(windows: Mapping[str, str], elsewhere: Mapping[str, str], words: Mapping[str, str],
            mac_words: Mapping[str, str], system: str | None = None,
            package: Mapping[str, str] | None = None) -> Mapping[str, str]:
    """One catalogue's texts on *system* (`osys.family`'s name; the one that runs when None, read at each call):
    *windows* itself on Windows, the very object; on every other system *elsewhere* and *words* over it, and on macOS
    *mac_words* over those (Linux's words where the Mac has none of its own) - a view of the tables, nothing copied,
    only to be read. *elsewhere* and *words* share no key, *mac_words*'s keys are some of *words*'
    (tests/test_systemtexts.py). The tables: `ELSEWHERE`, `WORDS` and `MAC_WORDS` for the window's keys (`for_system`);
    ``TEMPLATES`` with ``TEMPLATES_ELSEWHERE``, ``TEMPLATES_WORDS`` and ``TEMPLATES_MAC_WORDS`` for the Messages, of
    `taslation.messages` in English and of each language's module of `taslation.message_texts`. On Windows in an
    installed package (`in_package`) *package* over *windows* (``TEMPLATES_PACKAGED``), where it is given."""
    system = system or osys.family()
    if on_windows(system):
        if package and in_package():
            return ChainMap(package, windows)
        return windows
    return ChainMap(*([mac_words] if system == osys.MACOS else []), words, elsewhere, windows)


def for_system(key: str, windows: bool | None = None) -> str:
    """The window's key to say for *key* (a key of `ELSEWHERE` or `WORDS`, as Windows says it): *key* itself on
    Windows (an installed package's of `PACKAGED` there), its Linux and macOS key elsewhere (macOS's own of `MAC_WORDS`
    on macOS; `layered`). *windows* None reads
    the system that runs; True or False says which side is meant (the update dialog's, whose button decides:
    `ui.updates.updates_itself`): False on Windows is Linux's side, on a Mac macOS's. A key that names nothing of
    Windows' is the same on every system."""
    system = osys.family()
    if windows is not None and windows != on_windows(system):  # the other side than the one that runs
        system = osys.WINDOWS if windows else osys.LINUX
    return layered({}, ELSEWHERE, WORDS, MAC_WORDS, system, PACKAGED if key in PACKAGED else None).get(key, key)


def paired(key: str) -> list[str]:
    """Every key said in place of *key* on some system (`for_system`): its Linux key, and macOS's where it has one;
    none for a key that is the same everywhere. (The catalogue's tests read both sides of every pair through it; an
    installed package's keys, `PACKAGED`, are tests/test_package_setup.py's.)"""
    return [other for other in (ELSEWHERE.get(key), WORDS.get(key), MAC_WORDS.get(key)) if other]


__all__ = ["DOUBLE_CLICK", "ELSEWHERE", "INSTALLER", "MAC_WORDS", "PACKAGED", "WINDOWS_FILES", "WINDOWS_ONLY",
           "WINDOWS_WORDS", "WORDS", "for_system", "in_package", "layered", "on_windows", "paired"]
