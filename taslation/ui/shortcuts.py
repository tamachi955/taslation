"""TASlation's keys in one table (`ACTIONS`), each action with the place its key works in (`Action.where`):

* On the page (``ON_PAGE``): Translate (Shift+F2), Show translation (F2), Open the menu (Ctrl+F2), Add a place to
  translate (Insert; `constants.ADD_AREA`, Edit's entry), Drop the chosen regions (Delete) and Undo and Redo (Ctrl+Z,
  Ctrl+Y: Edit's Undo and Redo, `EDITING_ACTIONS`) - hot keys of the see-through window, held only while the viewer
  followed is the window in front (`capture.seethrough.SeeThrough.set_key_specs`, `hot_key_spec`; Add a place to
  translate's only while ``Settings.add_area_key`` is on - a settings file's alone, `off_by_file` -, Drop the chosen
  regions' only while a region is chosen in
  editing, Undo's and Redo's only while the page is edited with the translation shown - in Reader mode, or with the
  translation hidden, they are the viewer's). Every other key on the page is the viewer's: TASlation never takes the
  keyboard from it, nor sends it a key. (One key each on the page: `page_specs` takes an action's first key, so the
  page's Redo has Ctrl+Y alone, where Find and replace's has Ctrl+Shift+Z too.)
* Find and replace (``FIND_REPLACE``): Undo (Ctrl+Z), Redo (Ctrl+Y, Ctrl+Shift+Z) and Find (Ctrl+F, back to the Find
  box) - `dialogs.find_replace.FindReplaceDialog` binds them (`bind_dialog`).
* The region editor (``REGION_EDITOR``): Copy format and Paste format (Ctrl+Shift+C, Ctrl+Shift+V) and Previous and
  Next (Alt+Up, Alt+Down) - `dialogs.review.EditBubbleDialog` binds them (`bind_on`, `bind_dialog`; its buttons name
  them, `with_keys`).

The menus name the keys of the actions on the page beside their entries (`groups`, `accelerator`); Tools > Shortcut
keys... lists every action and changes its key (`dialogs.shortcut_keys`). The reader's own keys are kept in
``<state dir>/shortcuts.json`` (only those that differ from the table's) and apply at once (`Keymap.load`, `save`); the
keys of actions this version does not have are left out of it. `current` is the keymap in force, for the parts that
have no window at hand (`set_current` makes it so).

A key is written as Tk names it, the modifiers first in the order Control, Alt, Shift: ``F2``, ``Control-z``,
``Alt-Shift-F2``. A letter is lowercase; Shift belongs to a letter only with Ctrl or Alt, and Enter (``Return``) is
bound with the keypad's Enter too (`normal`, `sequences`). `key_of_event` makes one from a key press, `key_text`
names it as the keyboard does, in the window's language ("Ctrl+Z", "Strg+Z").

What a key may be (`Keymap.problem`, said in the window's language by `problem_text`): never Esc (it closes the
dialogs), nor the key of another action of the same place - the page's keys among themselves, the dialogs' among
themselves: a key on the page is a hot key held only while the viewer is in front, never while a dialog of TASlation's
is, so the page's Undo and Find and replace's are both Ctrl+Z. In a dialog: Ctrl or Alt or an F key (a plain key
would be taken from its text boxes), never Tab, F10 or Alt+F4 (Windows' own, and the X11 desktops': the controls
moved between, the menus opened, the window closed - said by system, `systemtexts.WORDS`) nor Ctrl+A, C, V or X (the
boxes' editing). On the page: an F key the browsers leave alone (F2, F4, F8, F9, F13 to F24: not F1, F3, F5, F6, F7,
F10, F11, F12), Insert or Delete, alone or with Ctrl, Shift or Alt - never Ctrl and Alt together (AltGr types characters
on many keyboards), nor Ctrl+F4, Ctrl+Insert, Shift+Insert, Shift+Delete, Ctrl+Delete or Ctrl+Shift+Delete (the
browsers' and the text boxes'). A key the table gives an action is refused for it only while another action of its
place has it (Undo's and Redo's Ctrl+Z and Ctrl+Y on the page, which the page's rules refuse to any other action,
and which a reader may choose again after giving them another key).

ON A MAC (`mac_keyboard`: macOS, read at each call) the keys on the page are others (`Action.mac_keys`, `MAC_TABLE`):
Control and Option with a letter (⌃⌥), the letter of the action's name - Translate ⌃⌥T, Show translation ⌃⌥S, Open
the menu ⌃⌥M, Add a place to translate ⌃⌥A, Drop the chosen regions ⌃⌥D, Undo ⌃⌥Z and Redo ⌃⌥⇧Z (Shift with it, as
⇧⌘Z is a Mac's Redo). A Mac's keyboard has no Insert, its Delete is Windows' Backspace, its F keys are the brightness,
the sound and Mission Control's unless Fn is held, and Command is every program's own (the browsers' and the viewers'
first); macOS, Safari, Chrome and Firefox give Control and Option together with a letter to nothing (macOS's own
combinations with both have Command too, ⌃⌥Space chooses the input source, and Control alone or Option alone types a
character or edits a line), and Control keeps Option from typing a character. So a key on the page there is a letter
with ⌃⌥, with ⇧ or without, never with ⌘ (`why`: "mac_page"); VoiceOver, while it is on, and a program of the
person's that took the same combination for itself (a window manager's, say) have it before TASlation. The keys are
taken by the event tap of `capture.macos.keys` while the viewer is in front, as Windows' hot keys are, and named as a
Mac names them (`key_text`: "⌃⌥⇧Z"; a menu's entry in the words Tk's menus on macOS read, `accelerator`); the window's
sentences that name a key on the page have a Mac's own (`MAC_KEYBOARD_TEXTS`, `for_keyboard`). The dialogs' keys stay
as they are (Tk's Control there is the ⌃ key), named with a Mac's symbols; the keys a dialog's may not be there are
Tab and macOS's own (`MAC_SYSTEM_KEYS`: Mission Control's, the input sources', the keyboard's focus), not Windows' F10
and ⌥F4, which are nothing of macOS's (⌘, which would name ⌘Q and ⌘Tab, is no key of TASlation's at all)."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from .. import osys
from ..atomic import write_atomic
from ..i18n import _
from ..systemtexts import for_system
from .constants import ADD_AREA, KEY_ARROWS

SHORTCUTS_FILE = "shortcuts.json"  # in the state folder
MODIFIERS = ("Control", "Alt", "Shift")  # in this order in a key
SHIFT_MASK, CONTROL_MASK = 0x1, 0x4
ALT_MASK = 0x20000 if sys.platform == "win32" else 0x8  # (on Windows, Tk's Mod1 is Num Lock)
MODIFIER_KEYSYMS = frozenset({"Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Caps_Lock",
                              "Num_Lock", "Scroll_Lock", "Win_L", "Win_R", "Meta_L", "Meta_R", "Super_L", "Super_R",
                              "App", "ISO_Level3_Shift", "Option_L", "Option_R", "Command_L", "Command_R"})
WINDOWS_KEYS = frozenset({"Tab", "ISO_Left_Tab", "F10"})  # Windows' own (with Alt+F4)
EDITING_LETTERS = frozenset("acvx")  # Ctrl with them edits the text of a box
ALIASES = {"KP_Enter": "Return"}
# where an action's key works (`Action.where`; English, keys of the window's catalogs)
ON_PAGE, FIND_REPLACE, REGION_EDITOR = "On the page", "Find and replace", "Region editor"
# on the page: the F keys Chrome, Edge and Firefox take for themselves (help, find again, reload, the address bar or
# the next pane, caret browsing, the menu bar, full screen, the developer tools), and the keys with modifiers they or a
# text box take (close the tab, copy, paste, cut, delete a word, clear the browsing data)
BROWSER_F_KEYS = frozenset({"F1", "F3", "F5", "F6", "F7", "F10", "F11", "F12"})
BROWSER_KEYS = frozenset({"Control-F4", "Control-Insert", "Shift-Insert", "Shift-Delete", "Control-Delete",
                          "Control-Shift-Delete"})
PAGE_KEYS = frozenset({"Insert", "Delete"})  # the keys but F keys a key on the page may be
# Windows' virtual keys: Insert, Delete, the F keys and the letters (Undo's and Redo's Ctrl+Z and Ctrl+Y on the page)
VK = {"Insert": 0x2D, "Delete": 0x2E, **{f"F{n}": 0x6F + n for n in range(1, 25)},
      **{letter: ord(letter.upper()) for letter in "abcdefghijklmnopqrstuvwxyz"}}
MOD_BITS = {"Alt": 0x0001, "Control": 0x0002, "Shift": 0x0004}  # RegisterHotKey's modifiers
# on a Mac (`mac_keyboard`): the modifiers as a Mac names them (⌃ Control, ⌥ Option, ⇧ Shift; ⌘ is no modifier of a key
# of TASlation's), the keys it names by a symbol (its menus' own), Tk's words for them in a menu's accelerator (Tk's
# menus on macOS read the modifiers' names and show a Mac's symbols), and Tk's Option and Command in a key's state
# there (Mod2 and Mod1: Tk's Alt is Option)
MAC_MODIFIERS = {"Control": "⌃", "Alt": "⌥", "Shift": "⇧"}
MAC_KEY_SYMBOLS = {"Return": "↩", "Escape": "⎋", "BackSpace": "⌫", "Delete": "⌦", "Tab": "⇥", "Prior": "⇞",
                   "Next": "⇟", "Home": "↖", "End": "↘"}
MAC_ACCELERATOR_WORDS = {"Control": "Control", "Alt": "Option", "Shift": "Shift"}
MAC_OPTION_MASK, MAC_COMMAND_MASK = 0x10, 0x8
MAC_LETTERS = frozenset("abcdefghijklmnopqrstuvwxyz")  # with ⌃⌥ (and ⇧ or not): the keys on the page on a Mac
# on a Mac, the keys a dialog's may not be besides Tab (`system_key`): macOS's own keyboard shortcuts as it comes
# (System Settings > Keyboard > Keyboard Shortcuts) among those a key of TASlation's can be - none has ⌘ -, which
# macOS takes before any program sees them: ⌃↑ Mission Control, ⌃↓ the application's windows, ⌃← and ⌃→ a Space to
# the left or right, F11 Show Desktop, ⌃Space and ⌃⌥Space the input sources, ⌃F1 to ⌃F8 the keyboard's focus (full
# keyboard access, the menu bar, the Dock, the window, its toolbar, a floating window, how Tab moves, the status menus)
MAC_SYSTEM_KEYS = frozenset({"Control-Up", "Control-Down", "Control-Left", "Control-Right", "F11", "Control-space",
                             "Control-Alt-space", *(f"Control-F{n}" for n in range(1, 9))})
TAB_KEYS = frozenset({"Tab", "ISO_Left_Tab"})  # (X11 names Shift+Tab ISO_Left_Tab)


def mac_keyboard() -> bool:
    """Whether the keys are a Mac's (macOS: the keys on the page are `Action.mac_keys`, named with a Mac's symbols),
    read at each call (`osys.family`; the tests stand it in)."""
    return osys.family() == osys.MACOS


@dataclass(frozen=True)
class Action:
    """One thing TASlation does on a key: its *name* (in the keymap's file), *label* (English, a key of the window's
    catalogs), its *keys* at first and *where* the key works (``ON_PAGE``, ``FIND_REPLACE``, ``REGION_EDITOR``);
    *mac_keys* its keys at first on a Mac where they are others (the actions on the page: see the module)."""

    name: str
    label: str
    keys: tuple[str, ...] = ()
    where: str = REGION_EDITOR
    mac_keys: tuple[str, ...] | None = None

    @property
    def on_page(self) -> bool:
        return self.where == ON_PAGE

    def table(self) -> tuple[str, ...]:
        """Its keys at first on this system: *mac_keys* on a Mac where it has them (`mac_keyboard`), else *keys*."""
        return self.mac_keys if self.mac_keys is not None and mac_keyboard() else self.keys


ACTIONS: tuple[Action, ...] = (
    # on the page (see the module's notes for why these keys): the F2 family, which the browsers leave alone, and the
    # editing keys Insert and Delete, alone; on a Mac each with Control and Option, the letter of its name
    Action("translate", "Translate", ("Shift-F2",), ON_PAGE, ("Control-Alt-t",)),
    Action("show_translation", "Show translation", ("F2",), ON_PAGE, ("Control-Alt-s",)),
    Action("open_menu", "Open the menu", ("Control-F2",), ON_PAGE, ("Control-Alt-m",)),
    Action("add_area", ADD_AREA, ("Insert",), ON_PAGE, ("Control-Alt-a",)),
    Action("drop_chosen", "Drop the chosen regions", ("Delete",), ON_PAGE, ("Control-Alt-d",)),
    # Edit's Undo and Redo on the page, with the keys every editor has: held only while the page is edited with the
    # translation shown (`EDITING_ACTIONS`); in Reader mode they are the viewer's (on a Mac Z, and Redo Shift with it)
    Action("page_undo", "Undo", ("Control-z",), ON_PAGE, ("Control-Alt-z",)),
    Action("page_redo", "Redo", ("Control-y",), ON_PAGE, ("Control-Alt-Shift-z",)),
    Action("undo", "Undo", ("Control-z",), FIND_REPLACE),
    Action("redo", "Redo", ("Control-y", "Control-Shift-z"), FIND_REPLACE),
    Action("find", "Find", ("Control-f",), FIND_REPLACE),
    Action("copy_format", "Copy format", ("Control-Shift-c",)),
    Action("paste_format", "Paste format", ("Control-Shift-v",)),
    Action("editor_previous", "Region editor: save and go to the previous region", ("Alt-Up",)),
    Action("editor_next", "Region editor: save and go to the next region", ("Alt-Down",)),
)
BY_NAME = {action.name: action for action in ACTIONS}
PAGE_ACTIONS = tuple(action.name for action in ACTIONS if action.on_page)
# the actions on the page whose keys are TASlation's only while the page is edited with the translation shown
# (`ui.see_edit.undo_keys_wanted`, `capture.seethrough.SeeThrough.set_edit_keys`)
EDITING_ACTIONS = ("page_undo", "page_redo")

# why a key cannot be an action's (`Keymap.problem`): in English for the log, and the window's words for the Shortcut
# keys dialog (`problem_text`: {key} the key as the keyboard names it, {action} the action that has it)
REASONS: dict[str, tuple[str, str]] = {
    "escape": ("Esc closes the dialogs", "Esc is fixed: it closes the dialogs."),
    # (the system's own key, `system_key`: said by system - the desktop's on Linux, `systemtexts.WORDS`; macOS's,
    # `MAC_KEYBOARD_TEXTS`)
    "windows": ("the system's own key", "{key} is a key of Windows."),
    "plain": ("a plain key would be taken from a dialog's text boxes",
              "{key} alone would be taken from the boxes you type in: a key in a dialog needs Ctrl or Alt, or is an "
              "F key."),
    "editing": ("a key for editing the text in a box", "{key} is for editing the text in a box."),
    "altgr": ("Ctrl+Alt types characters on many keyboards (AltGr)",
              "{key} types characters on many keyboards: Ctrl+Alt is AltGr there."),
    "viewer": ("the viewer's or the browsers' key: on the page an F key but F1, F3, F5-F7 and F10-F12, Insert or "
               "Delete, alone or with Ctrl, Shift or Alt",
               "{key} is the viewer's or the browsers'. On the page, choose F2, F4, F8, F9 or F13 to F24, Insert or "
               "Delete, alone or with Ctrl, Shift or Alt."),
    "browser": ("a key of the browsers", "{key} is a key of the browsers."),
    "taken": ("already the key of {action}", "{key} is already the key of {action}."),
    # on a Mac alone (`mac_keyboard`: see the module)
    "mac_page": ("on a Mac the viewer's, the browsers' or macOS's: on the page a letter with Control and Option, with "
                 "Shift or without",
                 "{key} is the viewer's, the browsers' or macOS's. On the page, choose a letter with ⌃⌥ (Control and "
                 "Option), with or without ⇧ (Shift)."),
}

# The window's sentences that name a key on the page (or a dialog's key in Windows' words), each with a Mac's own -
# the same sentence with a Mac's keys (`for_keyboard`; the 16 languages of each in locales/features/mac_keys.py). On
# Windows and Linux every one of them stays byte for byte what it was. tests/test_mac_keys.py finds each of Windows'
# sentences where the window says it (a help topic's paragraph, the status line of editing, a reason of `REASONS`), so
# that none is changed on one side alone.
MAC_KEYBOARD_TEXTS: dict[str, str] = {
    # Help > How to use..., Editing (`dialogs.help.TOPICS`)
    "TASlation starts editing: the page's regions are outlined boxes with numbers in the reading order. Click a box "
    "to select it, double-click it to open it in the region editor, drag it to move it, drag a corner to resize it; "
    "Shift+click selects several, and Delete drops those selected (Edit > Undo brings them back). A click on empty "
    "space clears the selection; a drag there adds a text area.":
        "TASlation starts editing: the page's regions are outlined boxes with numbers in the reading order. Click a "
        "box to select it, double-click it to open it in the region editor, drag it to move it, drag a corner to "
        "resize it; Shift+click selects several, and ⌃⌥D drops those selected (Edit > Undo brings them back). A click "
        "on empty space clears the selection; a drag there adds a text area.",
    "Edit > Add a place to translate, or Insert while the viewer is in front, adds a text area in Reader mode too: "
    "drag a rectangle over the text, and it is read and translated. A right click, Insert or Add a place to translate "
    "again gives it up (Tools > Shortcut keys... gives it another key, or none).":
        "Edit > Add a place to translate, or ⌃⌥A while the viewer is in front, adds a text area in Reader mode too: "
        "drag a rectangle over the text, and it is read and translated. A right click, ⌃⌥A or Add a place to "
        "translate again gives it up (Tools > Shortcut keys... gives it another key, or none).",
    # Help > How to use..., When something goes wrong
    "A bubble stays untranslated: press Translate. If it is still empty, choose Edit > Add a place to translate (or "
    "press Insert) and drag a rectangle over the text; if a box is already there, drag or resize it while editing.":
        "A bubble stays untranslated: press Translate. If it is still empty, choose Edit > Add a place to translate "
        "(or press ⌃⌥A) and drag a rectangle over the text; if a box is already there, drag or resize it while "
        "editing.",
    # the status line while editing (`see_edit.EDIT_ON`)
    "Editing: click a bubble to select it, double-click it to edit it, drag it to move it, press Delete to drop it; "
    "drag on empty space to add one, click its number to change its place in the reading order. Turn pages with the "
    "keys.":
        "Editing: click a bubble to select it, double-click it to edit it, drag it to move it, press ⌃⌥D to drop it; "
        "drag on empty space to add one, click its number to change its place in the reading order. Turn pages with "
        "the keys.",
    # the Shortcut keys dialog's reasons (`problem_text`): a dialog's keys in a Mac's words
    REASONS["windows"][1]: "{key} is a key of macOS.",
    REASONS["plain"][1]: ("{key} alone would be taken from the boxes you type in: a key in a dialog needs ⌃ or ⌥, or "
                          "is an F key."),
}


def system_key(key: str) -> bool:
    """Whether *key* (as `normal` writes it) is one the system keeps for itself, which a dialog's key may not be
    (`REASONS`' "windows"; on the page Alt+F4 alone, the page's own rules refusing the rest): on Windows, and on the
    X11 desktops, which keep the same ones, Tab (the controls moved between), F10 (the menus) and Alt+F4 (the window
    closed); on a Mac Tab and macOS's own (`MAC_SYSTEM_KEYS`)."""
    mods, base = split(normal(key))
    if mac_keyboard():
        return base in TAB_KEYS or normal(key) in MAC_SYSTEM_KEYS
    return base in WINDOWS_KEYS or (base == "F4" and "Alt" in mods)


def for_keyboard(key: str) -> str:
    """The window's key to say for *key* (English, a key of the window's catalogs): its Mac's sentence on a Mac
    (`MAC_KEYBOARD_TEXTS`), *key* itself elsewhere and for a sentence that names no key."""
    return MAC_KEYBOARD_TEXTS.get(key, key) if mac_keyboard() else key


def split(key: str) -> tuple[tuple[str, ...], str]:
    """The modifiers of *key* (in `MODIFIERS` order) and its key."""
    parts = key.split("-")
    mods = {p for p in parts[:-1] if p in MODIFIERS}
    return tuple(m for m in MODIFIERS if m in mods), parts[-1]


def normal(key: str) -> str:
    """*key* as the keymap writes it: the modifiers in order, a letter lowercase (Shift dropped from a plain one),
    the keypad's Enter as Enter."""
    mods, base = split(key)
    base = ALIASES.get(base, base)
    if len(base) == 1 and base.isalpha():
        if base.isupper() and ("Control" in mods or "Alt" in mods):
            mods = tuple(m for m in MODIFIERS if m in mods or m == "Shift")
        base = base.lower()
        if not ("Control" in mods or "Alt" in mods):
            mods = ()
    return "-".join((*mods, base))


def sequences(key: str) -> list[str]:
    """The Tk event sequences *key* is bound as: a plain letter in both cases, Enter with the keypad's Enter. A letter
    with Ctrl or Alt also as Caps Lock makes it: alone the capital (with Lock, ahead of the capital that Shift makes),
    with Shift the small letter (with Shift, ahead of the small one alone)."""
    mods, base = split(normal(key))
    if len(base) == 1 and base.isalpha():
        if not mods:
            return [f"<Key-{base}>", f"<Key-{base.upper()}>"]
        held = "".join(f"{m}-" for m in mods if m != "Shift")
        if "Shift" in mods:  # Shift is in the letter's case
            return [f"<{held}Key-{base.upper()}>", f"<{held}Shift-Key-{base}>"]
        return [f"<{held}Key-{base}>", f"<{held}Lock-Key-{base.upper()}>"]
    prefix = "".join(f"{m}-" for m in mods)
    if len(base) == 1:
        return [f"<{prefix}Key-{base}>"]
    out = [f"<{prefix}{base}>"]
    if base == "Return":
        out.append(f"<{prefix}KP_Enter>")
    return out


def key_of_event(event: Any) -> str | None:
    """The key a key press stands for (Tk's *event*), None for a modifier pressed alone. On a Mac Tk's Option is
    Mod2 (Alt here) and a key with Command none of TASlation's (None: waited on); a letter typed with Control or Option
    is the letter its key has on the keyboard's layout, whatever character Option makes of it (`_mac_letter`)."""
    keysym = str(getattr(event, "keysym", "") or "")
    if not keysym or keysym in MODIFIER_KEYSYMS or keysym == "??":
        return None
    try:
        state = int(getattr(event, "state", 0) or 0)
    except (TypeError, ValueError):
        state = 0
    if mac_keyboard():
        if state & MAC_COMMAND_MASK:
            return None
        mods = [name for name, mask in (("Control", CONTROL_MASK), ("Alt", MAC_OPTION_MASK), ("Shift", SHIFT_MASK))
                if state & mask]
        if mods and mods != ["Shift"]:
            keysym = _mac_letter(event, keysym)
        return normal("-".join((*mods, keysym)))
    mods = [name for name, mask in (("Control", CONTROL_MASK), ("Alt", ALT_MASK), ("Shift", SHIFT_MASK))
            if state & mask]
    return normal("-".join((*mods, keysym)))


def _mac_letter(event: Any, keysym: str) -> str:
    """(a Mac: a key pressed with Control or Option) The letter of the key, where Tk's *keysym* is not one: Control
    makes a control character of a letter (Control+T: 0x14, read back as T), Option another character (Option+T: †),
    whose key is then found by its place (Tk's keycode on macOS carries the key's virtual key code in its top byte;
    `capture.mac_letter_at`, the letters of the ANSI keyboard's places). *keysym* where none is found."""
    if len(keysym) == 1 and keysym.isascii() and keysym.isalpha():
        return keysym.lower()
    char = str(getattr(event, "char", "") or "")
    if len(char) == 1 and 1 <= ord(char) <= 26:
        return chr(0x60 + ord(char))
    try:
        code = int(getattr(event, "keycode", 0) or 0)
    except (TypeError, ValueError):
        code = 0
    if code >= 1 << 24:
        from ..capture import mac_letter_at  # (a Mac's table, through the seam: needed there alone)

        return mac_letter_at((code >> 24) & 0xFF) or keysym
    return keysym


def key_names() -> dict[str, str]:
    """The names of the keys that have one, in the window's language."""
    return {"Control": _("Ctrl"), "Alt": _("Alt"), "Shift": _("Shift"), "Return": _("Enter"), "Escape": _("Esc"),
            "Delete": _("Del"), "BackSpace": _("Backspace"), "Insert": _("Insert"), "Tab": _("Tab"),
            "Prior": _("Page Up"), "Next": _("Page Down"), "Home": _("Home"), "End": _("End"), "space": _("Space"),
            "plus": "+", "minus": "-", "comma": ",", "period": ".", "slash": "/", "backslash": "\\",
            "semicolon": ";", "apostrophe": "'", "bracketleft": "[", "bracketright": "]", "grave": "`",
            "equal": "=", **KEY_ARROWS}


def key_text(key: str) -> str:
    """*key* as the keyboard names it, in the window's language: "Ctrl+Shift+Z", "F5", "Alt+↑", "Enter". On a Mac as
    a Mac's menus name it: the modifiers' symbols in a Mac's order before the key, nothing between ("⌃⌥⇧Z", "⌥↑",
    "⌃↩")."""
    mods, base = split(normal(key))
    names = key_names()
    shown = names.get(base, base.upper() if len(base) == 1 else base)
    if mac_keyboard():
        return "".join((*(MAC_MODIFIERS[m] for m in mods), MAC_KEY_SYMBOLS.get(base, shown)))
    return "+".join((*(names[m] for m in mods), shown))


def keys_text(keys: Iterable[str]) -> str:
    """Keys named one after the other ("F5, Ctrl+R"); "" for none."""
    return ", ".join(key_text(key) for key in keys)


def hot_key_spec(key: str) -> tuple[int, int] | None:
    """*key* as Windows' RegisterHotKey takes it: (its modifiers, its virtual key); None for a key of none of `VK`'s
    (an arrow, a digit: no action on the page may have one, `Keymap.problem`)."""
    mods, base = split(normal(key))
    vk = VK.get(base)
    if vk is None:
        return None
    bits = 0
    for mod in mods:
        bits |= MOD_BITS[mod]
    return bits, vk


class Keymap:
    """The keys of `ACTIONS` as the reader has them: the table's, with the reader's own over them (*own*: action
    name -> its keys, () for none). Never changed in place: `with_key`, `with_default` and `reset` give another."""

    def __init__(self, own: Mapping[str, Iterable[str]] | None = None):
        self.own: dict[str, tuple[str, ...]] = {}
        for name, keys in (own or {}).items():
            if name in BY_NAME:
                keys = tuple(normal(key) for key in keys)
                if keys != tuple(normal(key) for key in BY_NAME[name].table()):
                    self.own[name] = keys

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Keymap) and self.own == other.own

    def __repr__(self) -> str:
        return f"Keymap({self.own!r})"

    @property
    def customised(self) -> bool:
        return bool(self.own)

    def of(self, name: str) -> tuple[str, ...]:
        """The keys of the action *name*."""
        if name in self.own:
            return self.own[name]
        return tuple(normal(key) for key in BY_NAME[name].table())

    def shown(self, name: str) -> str:
        """The keys of the action *name* as the buttons name them ("" for none)."""
        return keys_text(self.of(name))

    def owner(self, key: str, on_page: bool | None = None) -> str | None:
        """The action *key* is the key of, if any; with *on_page*, among the actions on the page (True) or among the
        dialogs' (False) alone."""
        key = normal(key)
        return next((action.name for action in ACTIONS
                     if (on_page is None or action.on_page == on_page) and key in self.of(action.name)), None)

    def why(self, name: str, key: str) -> tuple[str, str | None] | None:
        """Why *key* cannot be the key of the action *name*: a reason of `REASONS` and, for "taken", the action that
        has it; None when it can be."""
        action = BY_NAME[name]
        key = normal(key)
        mods, base = split(key)
        own = key in {normal(k) for k in action.table()}
        if base == "Escape":
            return "escape", None
        if not own and action.on_page and mac_keyboard():
            if not ("Control" in mods and "Alt" in mods and base in MAC_LETTERS):
                return "mac_page", None  # (a Mac's rule on the page: a letter with ⌃⌥, see the module)
        elif not own and action.on_page:
            if "Control" in mods and "Alt" in mods:
                return "altgr", None
            if base == "F4" and "Alt" in mods:
                return "windows", None
            if key in BROWSER_KEYS:
                return "browser", None
            if base not in PAGE_KEYS and not (_is_function_key(base) and base not in BROWSER_F_KEYS):
                return "viewer", None
        elif not own:
            if system_key(key):
                return "windows", None
            if not ("Control" in mods or "Alt" in mods) and not _is_function_key(base):
                return "plain", None  # (the dialogs have boxes to type in)
            if mods == ("Control",) and base in EDITING_LETTERS:
                return "editing", None
        other = self.owner(key, action.on_page)  # (a key on the page and a dialog's may be one: never held at once)
        if other is not None and other != name:
            return "taken", other
        return None

    def problem(self, name: str, key: str) -> str | None:
        """Why *key* cannot be the key of the action *name*, in English for the log (`problem_text` says it in the
        window's language); None when it can be. A key the table gives the action itself is refused only while another
        action has it."""
        found = self.why(name, key)
        if found is None:
            return None
        reason, other = found
        return REASONS[reason][0].format(action=other)

    def problem_text(self, name: str, key: str) -> str | None:
        """`problem` in the window's language, for the Shortcut keys dialog."""
        found = self.why(name, key)
        if found is None:
            return None
        reason, other = found
        # (a Mac's sentence first, `for_keyboard`; then Linux's own for one that names Windows, `for_system`)
        return _(for_system(for_keyboard(REASONS[reason][1]))).format(
            key=key_text(key), action=_(BY_NAME[other].label) if other else "")

    def with_key(self, name: str, key: str | None) -> "Keymap":
        """This keymap with *key* the one key of the action *name* (None: no key)."""
        own = dict(self.own)
        own[name] = (normal(key),) if key else ()
        return Keymap(own)

    def with_default(self, name: str) -> "Keymap":
        """This keymap with the action *name* on its keys of the table."""
        return Keymap({k: v for k, v in self.own.items() if k != name})

    @staticmethod
    def reset() -> "Keymap":
        return Keymap()

    def page_specs(self) -> dict[str, tuple[int, int] | None]:
        """The keys of the actions on the page as the see-through window takes them (`hot_key_spec`; the first key of
        each, None for none)."""
        out: dict[str, tuple[int, int] | None] = {}
        for name in PAGE_ACTIONS:
            keys = self.of(name)
            out[name] = hot_key_spec(keys[0]) if keys else None
        return out

    # ------------------------------------------------------------------ the file
    @classmethod
    def load(cls, state_dir: Path | str) -> "Keymap":
        """The reader's keys from the state folder (the table's where the file is missing, damaged or names what
        this version does not have); a key that cannot be the action's (`problem`) is left out."""
        try:
            data = json.loads((Path(state_dir) / SHORTCUTS_FILE).read_text(encoding="utf-8"))
            given = data.get("keys", {}) if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return cls()
        if not isinstance(given, dict):
            return cls()
        given = {name: keys for name, keys in given.items() if name in BY_NAME and isinstance(keys, list)
                 and all(isinstance(k, str) and k for k in keys)}
        keymap = cls({name: () for name in given})  # the keys they had let go first: a key may have moved
        for name, keys in given.items():
            for key in keys[:1]:
                if keymap.problem(name, key) is None:
                    keymap = keymap.with_key(name, key)
        return keymap

    def save(self, state_dir: Path | str) -> Path:
        """The reader's own keys into the state folder (only those that differ from the table's)."""
        path = Path(state_dir) / SHORTCUTS_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps({"keys": {name: list(keys) for name, keys in sorted(self.own.items())}}, indent=1)
        write_atomic(path, (text + "\n").encode("utf-8"))
        return path


def _is_function_key(base: str) -> bool:
    return base[:1] == "F" and base[1:].isdigit() and 1 <= int(base[1:]) <= 24


_CURRENT: list[Keymap] = [Keymap()]
# the actions on the page a setting of the file keeps off, their key the viewer's whatever it is (`off_by_file`): Add a
# place to translate's with ``add_area_key = false``, which a checkbox of an earlier version wrote and no dialog offers
# now - the Shortcut keys dialog's No key gives an action no key (`Keymap.with_key`), and says where the file keeps one
# off (`dialogs.shortcut_keys`)
OFF_SETTINGS = {"add_area": "add_area_key"}


def off_by_file(settings: Any) -> dict[str, str]:
    """The actions on the page *settings* keep off (`OFF_SETTINGS` whose setting is false), each with its setting's
    name, as the settings file says it."""
    return {name: key for name, key in OFF_SETTINGS.items() if not bool(getattr(settings, key, True))}


def current() -> Keymap:
    """The keymap in force (the table's until the window has set the reader's: `set_current`)."""
    return _CURRENT[0]


def set_current(keymap: Keymap) -> None:
    _CURRENT[0] = keymap


# ------------------------------------------------------------------ the bindings and the words
def bind_on(widgets: Iterable[Any], keymap: Keymap,
            handlers: Mapping[str, Callable[[Any], Any]]) -> list[tuple[Any, str]]:
    """The keys of the actions in *handlers* (action name -> what a key press does) bound on each of *widgets*: a
    dialog made anew each time binds its own keys so (the region editor's Previous and Next). What was bound
    ((widget, sequence)), for `unbind`."""
    bound = []
    for name, handler in handlers.items():
        for key in keymap.of(name):
            for seq in sequences(key):
                for widget in widgets:
                    widget.bind(seq, handler)
                    bound.append((widget, seq))
    return bound


def unbind(bound: Iterable[tuple[Any, str]]) -> None:
    """What `bind_on` or `bind_dialog` bound, let go of (the keys changed: bound again on the new ones)."""
    for widget, seq in bound:
        try:
            widget.unbind(seq)
        except Exception:  # noqa: BLE001 - (a widget gone)
            pass


# the text boxes of the dialogs, by Tk's class: a key one of them edits with stays the box's (`box_keeps`)
TEXT_CLASSES = frozenset({"Text"})
ENTRY_CLASSES = frozenset({"Entry", "TEntry", "Spinbox", "TSpinbox", "TCombobox"})
BOX_KEYS = frozenset({"Control-a", "Control-c", "Control-v", "Control-x", "Control-Insert", "Shift-Insert",
                      "Shift-Delete", "Control-BackSpace", "Control-Delete", "Control-Left", "Control-Right",
                      "Control-Home", "Control-End"})
TEXT_KEYS = frozenset({"Control-z", "Control-y", "Control-Shift-z"})  # (a Text's own Undo and Redo)


def box_keeps(widget: Any, key: str) -> bool:
    """Whether *key* pressed in *widget* is the widget's own: a text box's typing and editing - a key without Ctrl or
    Alt, Ctrl+A, C, V, X and the like, and in a multi-line box (its own Undo) Ctrl+Z, Ctrl+Y, Ctrl+Shift+Z. A ttk
    entry has no Undo of its own: Ctrl+Z there is the dialog's."""
    try:
        kind = str(widget.winfo_class())
    except Exception:  # noqa: BLE001 - (a widget gone, or no widget)
        return False
    if kind not in TEXT_CLASSES and kind not in ENTRY_CLASSES:
        return False
    key = normal(key)
    mods, base = split(key)
    if not ("Control" in mods or "Alt" in mods) and not _is_function_key(base):
        return True
    return key in BOX_KEYS or (kind in TEXT_CLASSES and key in TEXT_KEYS)


def bind_dialog(widget: Any, keymap: Keymap, handlers: Mapping[str, Callable[[], Any]]) -> list[tuple[Any, str]]:
    """The keys of the actions in *handlers* (action name -> what it does) bound on the dialog *widget* (its
    top-level: a key pressed anywhere in it), but left to a text box of the dialog that edits with that key
    (`box_keeps`): Ctrl+C in a box copies its text, Ctrl+Z in a multi-line box takes back its typing. What was bound,
    for `unbind`."""
    bound = []
    for name, handler in handlers.items():
        for key in keymap.of(name):
            def pressed(event: Any, key: str = key, handler: Callable[[], Any] = handler) -> str | None:
                if box_keeps(getattr(event, "widget", None), key):
                    return None
                handler()
                return "break"
            for seq in sequences(key):
                widget.bind(seq, pressed)
                bound.append((widget, seq))
    return bound


def with_keys(label: str, name: str, keymap: Keymap | None = None) -> str:
    """*label* (English, a key of the window's catalogs) in the window's language with the keys of the action *name*
    in brackets, as a button names them ("Previous (Alt+↑)"); the label alone for an action with no key."""
    shown = (keymap or current()).shown(name)
    return _(label) + (f" ({shown})" if shown else "")


NOT_AVAILABLE = "{key} (not available)"  # a key on the page another program holds (`accelerator`)


def accelerator(name: str, state: str = "", keymap: Keymap | None = None) -> str:
    """What a menu shows beside the entry of the action on the page *name*: its first key as the keyboard names it,
    "(not available)" after it while Windows refuses it (*state* "refused": `SeeThrough.key_state`); "" for none. On a
    Mac in the words Tk's menus there read (`mac_accelerator`), which show it with a Mac's symbols."""
    keys = (keymap or current()).of(name)
    if not keys:
        return ""
    shown = key_text(keys[0])
    if state == "refused":
        return _(NOT_AVAILABLE).format(key=shown)
    return mac_accelerator(keys[0]) if mac_keyboard() else shown


def mac_accelerator(key: str) -> str:
    """*key* as Tk's menus on macOS read an entry's accelerator: the modifiers' names (Control, Option, Shift) and the
    key, joined by "-" ("Control-Option-Shift-z"); a Mac's menu shows it with its symbols (⌃⌥⇧Z). A letter stays small:
    a capital one would be Shift's to AppKit, whichever way Tk passes it on. A menu's key there is only shown: the key
    itself is the event tap's (`capture.macos.keys`), and the menus are no menu bar's."""
    mods, base = split(normal(key))
    return "-".join((*(MAC_ACCELERATOR_WORDS[m] for m in mods), base))
