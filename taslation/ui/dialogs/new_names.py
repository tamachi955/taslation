"""The names new to the series sheet, one at a time (`NewNameDialog`, opened by a click on the right pane's row that
offers them: `ui.new_names`): the name as the book writes it (read only), its rendering as the translations gave it
(to correct, or to empty), and the person's sex - not stated, female, male or genderless - with three answers: Add to
the series dictionary (a character of that name with that rendering and sex), Not a person's name (never offered again
for the series and language) and Later (the offer stays). Each answer goes on to the next name waiting; after the last
one, or with Esc or the window's close button (the names left keep their offer), the dialog closes and gives the
foreground back to the viewer in the same call (`seethrough.closing`). Nothing is written before an answer.

Where the book's own lines suggest the person's sex (`sexguess.guess`, made by `ui.new_names.sex_guesses`), that
choice is the one selected when the name is shown, with one quiet line under the choices that says what it went by
(`GUESSED`: the cue as the book writes it, and in how many lines); otherwise "(not set)" is, with no line. Either way
it is only what the radios show: the reader may choose another, and nothing is written before Add.

The window is the reader's own: the names it shows go nowhere else (no log, no console)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Mapping, Sequence

from ...annotations import GENDERS
from ...i18n import _
from ...sexguess import Guess
from .. import theme
from ..banner import break_lines
from ..layout import place_window

WRAP = 440  # px: the explanation's lines
GUESS_WRAP = 360  # px: the line that says what a guessed sex went by (under the choices, beside their label)
# what the dialog says of the dictionary's use, above the name (facts only: a line that leaves the person unnamed is
# not helped - measured 2026-12-05 on the sample pages: with the name and the sex in the sheet every "Mr." said of a
# woman became "Ms." and the names were spelt alike from page to page, at no cost in time)
ABOUT = ("This name is not in the series dictionary yet. With a person's name and sex entered there, the name is "
         "spelt the same on every page, and forms of address and pronouns such as \"Mr.\" or \"Ms.\" and \"he\" or "
         "\"she\" follow the sex in the lines that name the person. Lines that leave the person unnamed are not "
         "helped.")
COUNTER = "Name {i} of {n}"  # with several names waiting
# the choice of the person's sex, by what the sheet keeps (`annotations.GENDERS`); not stated is the dictionary's own
# word for a choice left open
GENDER_WORDS = {"": "(not set)", "female": "Female", "male": "Male", "genderless": "Genderless"}
# under the choices when the book's lines suggested the sex chosen: {evidence} is the cue as the book writes it (the
# name with its form, 柚葉お嬢様, or the person's first person, 俺), {n} the lines that have it so
GUESSED = "Guessed from the book: {evidence} (in {n} line(s)). Please check."
ADD = "Add to the series dictionary"
NOT_A_NAME = "Not a person's name"
LATER = "Later"


class NewNameDialog(tk.Toplevel):
    """The names *names* ((the name as the book writes it, its rendering), in the order they were found) offered to
    the series sheet of *series* in *language*, one at a time. *on_add(name, rendering, gender)* puts the name in the
    sheet (the gender one of `annotations.GENDERS`), *on_decline(name)* keeps it as no person's name; each returns
    False when it could not (the window says why) and the dialog stays on that name. Later goes on with nothing done.
    *guesses*: by name, the sex the book's lines suggest (`sexguess.Guess`), selected when that name is shown, with
    the line that says what it went by; a name without one shows "(not set)" selected and no line."""

    def __init__(self, master: tk.Misc, names: Sequence[tuple[str, str]], series: str, language: str,
                 on_add: Callable[[str, str, str], bool], on_decline: Callable[[str], bool],
                 guesses: Mapping[str, Guess] | None = None):
        super().__init__(master)
        self.names = list(names)
        self.on_add, self.on_decline = on_add, on_decline
        self.guesses = dict(guesses or {})
        self.at = 0
        self.closed = False
        self.title(_("Series dictionary - {series} [{language}]").format(series=series, language=language))
        self.transient(master)
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)
        about = ttk.Label(frm, justify="left")
        about.configure(text=break_lines(_(ABOUT), WRAP, about))
        about.pack(anchor="w")
        self.counter = ttk.Label(frm, justify="left")
        self.counter.pack(anchor="w", pady=(8, 0))
        grid = ttk.Frame(frm)
        grid.pack(fill="x", pady=(8, 0))
        ttk.Label(grid, text=_("Name (as in the book)") + ":").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.name_var = tk.StringVar(self)
        self.name_entry = ttk.Entry(grid, textvariable=self.name_var, width=24, state="readonly")
        self.name_entry.grid(row=0, column=1, sticky="w", pady=2)
        ttk.Label(grid, text=_("Rendering") + ":").grid(row=1, column=0, sticky="w", padx=(0, 8))
        self.rendering_var = tk.StringVar(self)
        self.rendering_entry = ttk.Entry(grid, textvariable=self.rendering_var, width=24)
        self.rendering_entry.grid(row=1, column=1, sticky="w", pady=2)
        ttk.Label(grid, text=_("Gender") + ":").grid(row=2, column=0, sticky="nw", padx=(0, 8), pady=(2, 0))
        self.gender_var = tk.StringVar(self, value="")
        choices = ttk.Frame(grid)
        choices.grid(row=2, column=1, sticky="w", pady=2)
        self.gender_radios = []
        for gender in GENDERS:
            radio = ttk.Radiobutton(choices, text=_(GENDER_WORDS[gender]), value=gender, variable=self.gender_var)
            radio.pack(side="left", padx=(0, 8))
            self.gender_radios.append(radio)
        # what a guessed sex went by (`GUESSED`): shown only with a guess (`_show`)
        self.guess_note = ttk.Label(grid, text="", foreground=theme.colour("hint"), justify="left",
                                    wraplength=GUESS_WRAP)
        self.guess_note.grid(row=3, column=1, sticky="w", pady=(0, 2))
        self.guess_note.grid_remove()
        buttons = ttk.Frame(frm)
        buttons.pack(fill="x", pady=(12, 0))
        self.add_btn = ttk.Button(buttons, text=_(ADD), default="active", command=self.add)
        self.add_btn.pack(side="left")
        self.decline_btn = ttk.Button(buttons, text=_(NOT_A_NAME), command=self.decline)
        self.decline_btn.pack(side="left", padx=(6, 0))
        self.later_btn = ttk.Button(buttons, text=_(LATER), command=self.later)
        self.later_btn.pack(side="left", padx=(6, 0))
        self.bind("<Escape>", lambda _e: self.close())
        self.bind("<Return>", lambda _e: self.add())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._show(0)
        place_window(self, master)
        self.rendering_entry.focus_set()

    # ------------------------------------------------------------------ what is shown
    def current(self) -> tuple[str, str] | None:
        return self.names[self.at] if 0 <= self.at < len(self.names) else None

    def guess_for(self, name: str) -> Guess | None:
        """The guess for *name* that the dialog shows: one with a sex it offers (female or male), else None."""
        found = self.guesses.get(name)
        sex = str(getattr(found, "sex", "") or "")
        return found if sex and sex in GENDERS else None

    def _show(self, at: int) -> None:
        """The name at *at*: as the book writes it, its rendering as found, the sex its lines suggest with the line
        that says what that went by (`guess_for`), else the sex not stated and no line."""
        self.at = at
        name, rendering = self.names[at]
        self.name_var.set(name)
        self.rendering_var.set(rendering)
        found = self.guess_for(name)
        self.gender_var.set(found.sex if found is not None else "")
        if found is not None:
            self.guess_note.configure(text=_(GUESSED).format(evidence=found.evidence.cue, n=found.evidence.lines))
            self.guess_note.grid()
        else:
            self.guess_note.configure(text="")
            self.guess_note.grid_remove()
        count = len(self.names)
        self.counter.configure(text=_(COUNTER).format(i=at + 1, n=count) if count > 1 else "")

    # ------------------------------------------------------------------ the answers
    def add(self) -> None:
        """Add to the series dictionary: the name with the rendering and the sex shown; then the next one."""
        found = self.current()
        if found is None or self.closed:
            return
        gender = self.gender_var.get()
        if self.on_add(found[0], self.rendering_var.get().strip(), gender if gender in GENDERS else ""):
            self._next()

    def decline(self) -> None:
        """Not a person's name: never offered again for the series and language; then the next one."""
        found = self.current()
        if found is None or self.closed:
            return
        if self.on_decline(found[0]):
            self._next()

    def later(self) -> None:
        """Later: nothing written, the offer stays; the next one."""
        if not self.closed:
            self._next()

    def _next(self) -> None:
        if self.at + 1 < len(self.names):
            self._show(self.at + 1)
        else:
            self.close()

    def close(self) -> None:
        """The dialog goes (the names not answered keep their offer), the foreground back to the viewer in the same
        call (`seethrough.closing`: only while the dialog, or TASlation's hidden window, has it)."""
        if self.closed:
            return
        self.closed = True
        try:
            from .. import seethrough

            seethrough.closing(self._root(), self)
        except Exception:  # noqa: BLE001 - (the foreground comes back to the viewer as ever: `hand_back`)
            pass
        self.destroy()


__all__ = ["ADD", "GENDER_WORDS", "GUESSED", "NOT_A_NAME", "NewNameDialog"]
