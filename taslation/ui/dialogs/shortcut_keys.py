"""Tools > Shortcut keys... (`ShortcutKeysDialog`): every action of `shortcuts.ACTIONS` with its key and where the key
works (on the page, while the viewer is in front; in Find and replace; in the region editor), and Change key... (the
next key pressed, checked by `Keymap.problem_text`: a key refused is said why in the dialog's line, and nothing
changes), No key, Default and Reset all. Each change is in force at once (*on_keys*: the window saves the keys that
differ from the table's into shortcuts.json and takes them, `App.keys_changed`). A key on the page that Windows refused
(another program holds it: `SeeThrough.key_state`) is shown "(not available)" - in the list, and its line says so when
its row is chosen; no box comes up for it. A key on the page the settings file keeps the viewer's (*off*:
`shortcuts.off_by_file` - ``add_area_key = false``, written by an earlier version's checkbox, no dialog's now) is shown
"(off in the settings file)", and its line names the setting when its row is chosen (`OFF_IN_FILE`, `OFF_LINE`): the
key it has or is given does nothing in TASlation while that line is in the file. No key is what gives an action no key
for good (kept in shortcuts.json: `Keymap.with_key`)."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Any, Callable

from ...i18n import _
from .. import theme
from ..layout import place_window
from ..shortcuts import ACTIONS, BY_NAME, NOT_AVAILABLE, Keymap, key_of_event, key_text
from ..tooltip import tip
from .caches import in_lines

TITLE = "Shortcut keys"
ROWS_SHOWN = 12  # lines of the list
WRAP_PX = 520  # the dialog's lines are broken this wide
NOTE = ("The keys on the page are TASlation's only while the viewer is in front; every other key stays the viewer's. "
        "The other keys work in the dialog named. A change applies at once.")
REFUSED = ("Another program holds {key}: it does nothing in TASlation until that program lets it go. Choose another "
           "key, or close that program.")
NOT_SAVED = "The keys apply until TASlation closes: they could not be saved ({error})."
# an action on the page the settings file keeps off (`shortcuts.off_by_file`): its key in the list, and the line of
# its row (*setting*: the file's key)
OFF_IN_FILE = "{key} (off in the settings file)"
OFF_LINE = ("The settings file has {setting} = false: this key stays the viewer's. Without that line it is TASlation's "
            "again from the next start (Tools > Open settings file).")
KEY_COLUMN = 18  # the key column's width at the least, in zeros (wider where a key shown is: `show`)


class ShortcutKeysDialog(tk.Toplevel):
    """The list of the actions and their keys over *keymap*; *on_keys* takes each change at once and gives back what
    went wrong in saving it ("" or None: nothing); *key_state* (an action's name -> "held", "refused" or "") says
    whether Windows refused a key on the page; *off* (an action's name -> the settings file's key that keeps it off:
    `shortcuts.off_by_file`) the actions on the page whose key stays the viewer's whatever it is."""

    def __init__(self, master: tk.Misc, keymap: Keymap, on_keys: Callable[[Keymap], str | None],
                 key_state: Callable[[str], str] | None = None, off: dict[str, str] | None = None):
        super().__init__(master)
        self.withdraw()
        self.keymap = keymap
        self.on_keys = on_keys
        self.key_state = key_state or (lambda _name: "")
        self.off: dict[str, str] = dict(off or {})
        self.capturing: str | None = None
        self.title(_(TITLE))
        self.transient(master)
        frame = ttk.Frame(self, padding=10)
        frame.pack(fill="both", expand=True)
        zero = max(1, tkfont.nametofont("TkDefaultFont").measure("0"))
        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(body, columns=("key", "where"), show="tree headings", height=ROWS_SHOWN,
                                 selectmode="browse")
        self.tree.heading("#0", text=_("Action"), anchor="w")
        self.tree.heading("key", text=_("Key"), anchor="w")
        self.tree.heading("where", text=_("Works in"), anchor="w")
        self.tree.column("#0", width=34 * zero, stretch=True)
        self.tree.column("key", width=KEY_COLUMN * zero, stretch=True)
        self.tree.column("where", width=16 * zero, stretch=True)
        bar = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        for action in ACTIONS:
            self.tree.insert("", "end", iid=action.name, text=_(action.label), values=("", _(action.where)))
        self.tree.bind("<Double-Button-1>", lambda _e: self.change())
        self.tree.bind("<Return>", lambda _e: self.change())
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._chosen_line())
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(6, 0))
        for text, command, hint in (
                (_("Change key..."), self.change, _("Choose an action in the list, then press its new key.")),
                (_("No key"), self.clear, _("The chosen action has no key.")),
                (_("Default"), self.default, _("The chosen action's key as it was at first.")),
                (_("Reset all"), self.reset, _("Every key as it was at first."))):
            button = ttk.Button(row, text=text, command=command)
            button.pack(side="left", padx=(0, 6))
            tip(hint, button)
        self.capture_var = tk.StringVar(self, value="")
        self.capture = ttk.Entry(frame, textvariable=self.capture_var, state="readonly")
        self.capture.pack(fill="x", pady=(6, 0))
        self.capture.bind("<KeyPress>", self._take)
        self.capture.bind("<FocusOut>", lambda _e: self._stop())
        self.message_var = tk.StringVar(self, value="")
        self.message = ttk.Label(frame, textvariable=self.message_var, justify="left")
        self.message.pack(anchor="w", fill="x", pady=(6, 0))
        ttk.Label(frame, text=in_lines(_(NOTE), WRAP_PX), justify="left", foreground=theme.colour("note")).pack(
            anchor="w", pady=(6, 0))
        close = ttk.Frame(frame)
        close.pack(fill="x", pady=(8, 0))
        ttk.Button(close, text=_("Close"), command=self.destroy).pack(side="right")
        self.bind("<Escape>", lambda _e: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.show()
        place_window(self, master)
        self.deiconify()
        self.tree.focus_set()

    # ------------------------------------------------------------------ what it shows
    def key_shown(self, name: str) -> str:
        """The keys of *name* as the list shows them: "(off in the settings file)" after a key the settings file keeps
        the viewer's (*off*), "(not available)" after a key on the page Windows refused."""
        keys = self.keymap.of(name)
        if not keys:
            return ""
        if name in self.off:
            return _(OFF_IN_FILE).format(key=self.keymap.shown(name))
        if BY_NAME[name].on_page and self.key_state(name) == "refused":
            first = _(NOT_AVAILABLE).format(key=key_text(keys[0]))
            return ", ".join((first, *(key_text(k) for k in keys[1:])))
        return self.keymap.shown(name)

    def show(self) -> None:
        """Every action's row with its keys as ``keymap`` has them, the key column as wide as the longest of them (a
        key with "(not available)" or "(off in the settings file)" after it whole, in every language)."""
        font = tkfont.nametofont("TkDefaultFont")
        widest = 0
        for action in ACTIONS:
            shown = self.key_shown(action.name)
            self.tree.set(action.name, "key", shown)
            widest = max(widest, font.measure(shown))
        zero = max(1, font.measure("0"))
        self.tree.column("key", width=max(KEY_COLUMN * zero, widest + 2 * zero))

    def chosen(self) -> str | None:
        """The action of the chosen row (None: none)."""
        picked = self.tree.selection()
        return picked[0] if picked and picked[0] in BY_NAME else None

    def line(self, text: str, error: bool = False) -> None:
        self.message_var.set(in_lines(text, WRAP_PX) if text else "")
        self.message.configure(foreground=theme.colour("error") if error else theme.colour("note"))

    def _chosen_line(self) -> None:
        """A row chosen: the settings file's key named where it keeps the action's key the viewer's (*off*), its key's
        line when Windows refused it (not available), else none."""
        name = self.chosen()
        keys = self.keymap.of(name) if name is not None else ()
        if name is not None and name in self.off and keys and self.capturing is None:
            self.line(_(OFF_LINE).format(setting=self.off[name]))
        elif name is not None and keys and BY_NAME[name].on_page and self.key_state(name) == "refused":
            self.line(_(REFUSED).format(key=key_text(keys[0])), error=True)
        elif self.capturing is None:
            self.line("")

    def _set(self, keymap: Keymap) -> None:
        """*keymap* in force at once (*on_keys*), the list as it has it; a save that failed said in the line."""
        self.keymap = keymap
        failed = self.on_keys(keymap)
        self.show()
        name = self.chosen()
        if failed:
            self.line(_(NOT_SAVED).format(error=failed), error=True)
        elif name in self.off and self.keymap.of(name):  # (a key given: still the viewer's while the file says so)
            self.line(_(OFF_LINE).format(setting=self.off[name]))
        else:
            self.line("")

    # ------------------------------------------------------------------ the buttons
    def change(self) -> None:
        """Change key...: the next key pressed becomes the chosen action's (Esc: cancel)."""
        name = self.chosen()
        if name is None:
            self.line(_("Choose an action in the list first."), error=True)
            return
        self.capturing = name
        self.capture.configure(state="normal")
        self.capture_var.set(_("Press the new key for {action} (Esc: cancel).").format(action=_(BY_NAME[name].label)))
        self.capture.configure(state="readonly")
        self.capture.focus_set()
        self.line("")

    def press(self, key: str | None) -> bool:
        """*key* pressed while a key is awaited: the chosen action's key when it can be (said why in the line when
        not, and nothing changes), "Escape" cancels, None (a modifier alone) waits on. Whether the wait ended."""
        name = self.capturing
        if name is None or key is None:
            return False
        if key == "Escape":
            self._stop()
            self.line("")
            return True
        problem = self.keymap.problem_text(name, key)
        if problem:
            self.line(problem, error=True)
            return False
        self._stop()
        self._set(self.keymap.with_key(name, key))
        return True

    def _take(self, event: Any) -> str:
        if self.capturing is not None:
            self.press(key_of_event(event))
        return "break"  # (Esc and Enter stay this box's: the dialog is not closed)

    def _stop(self) -> None:
        self.capturing = None
        self.capture.configure(state="normal")
        self.capture_var.set("")
        self.capture.configure(state="readonly")

    def clear(self) -> None:
        name = self.chosen()
        if name is not None:
            self._set(self.keymap.with_key(name, None))

    def default(self) -> None:
        """Default: the chosen action on its keys of the table, unless another action has one of them now."""
        name = self.chosen()
        if name is None:
            return
        for key in BY_NAME[name].table():  # (this system's: a Mac's keys on the page are others)
            problem = self.keymap.problem_text(name, key)
            if problem:
                self.line(problem, error=True)
                return
        self._set(self.keymap.with_default(name))

    def reset(self) -> None:
        self._set(Keymap.reset())
