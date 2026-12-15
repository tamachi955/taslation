"""The region editor's controls for drawn lettering re-lettered as a text object (`taslation.drawn_lettering`), groups
of a bar, each small enough for the bar to move it to the next row where a row is full: how the original lettering is
erased (Erase: Automatic, Fill with a colour with its colour, Redraw the picture, Leave as drawn | Wider and Narrower |
Erase again), on a bar of its own where the editor gives one (*erase_bar*: its first screen, no part of the
formatting), and on the formatting bar (`review.EditBubbleDialog._build_bar`) the lettering effects (Effects: None or a
preset by name, Custom once adjusted | Adjust... and Another variation) and, the bar's last group (`put_last`), folded
until Adjust... is pressed, the adjustments: up to three rims (a colour and a width each), a shadow (its offset right
→ and down ↓, its colour, Depth), the fill (a gradient's two colours beside it), the arc, the wave and the bulge, the
letters' skew, width and size ramp, the dry brush, the tremble and the cracks (a percent each), and one letter of the
line moved, turned or sized alone (`render.effects.Letter`): ◀ and ▶ choose it among the letters as the effects count
them (`drawn_lettering.line_letters`, shown as its number, the count and the letter), and on the row under them the
arrows move it `NUDGE` em, ↺ and ↻ turn it `TURN` degrees, − and + size it by `GROW`, each five steps at once with
Shift held on the click or the key (`SHIFT_STEPS`); Reset this letter and Reset all letters set it or every letter
back. Another variation is offered where something random is drawn (`drawn_lettering.varies`). The
letters follow the line as the translation's box and the text direction have it (`set_line`): a letter that is no
longer there loses its own adjustment without a question, the others keep theirs (`drawn_lettering.letters_followed`).
Each change is the editor's (`on_change`: the page behind it shows it a moment later, Save keeps it, Cancel takes it
back); what they set is the style's `effects`, `erase`, `erase_colour` and `erase_grow` (`get`, `set`). No window of
its own; every control is reached with Tab and pressed with Space."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from ... import drawn_lettering as dl
from ...annotations import RegionStyle
from ...i18n import _
from ...render.effects import MAX_LETTERS
from ..layout import FlowBar, fit_combobox
from ..tooltip import tip
from .fitting import FittedBar

PRESET_KEYS = tuple(dl.PRESET_WORDS)  # the presets' order in the effects' list, after None
SHIFT = 0x0001  # the Shift key in a Tk event's state
# the letter row's buttons: their marks (no words) and what each does - choose the letter before or after, move the
# letter (em, right and down), turn it (degrees counter-clockwise), size it
LETTER_MARKS = {"previous": "◀", "next": "▶", "left": "←", "right": "→", "up": "↑", "down": "↓", "ccw": "↺", "cw": "↻",
                "smaller": "−", "larger": "+"}
LETTER_STEPS: dict[str, dict[str, float]] = {
    "left": {"dx": -dl.NUDGE}, "right": {"dx": dl.NUDGE}, "up": {"dy": -dl.NUDGE}, "down": {"dy": dl.NUDGE},
    "ccw": {"rotate": dl.TURN}, "cw": {"rotate": -dl.TURN}, "smaller": {"grow": -dl.GROW}, "larger": {"grow": dl.GROW}}


class DrawnLettering:
    """The erase's and the effects' controls on *bar*, showing *style*'s; *ink* makes a colour chooser
    (`review.InkChoice`: parent, code, on_change); *on_change* is called for each change the person makes (not for
    `set`); *on_erase_again* (None: no Erase again) when Erase again is pressed. *text* is the line the letters are
    of (`set_line` afterwards), *uppercase* the setting that letters it in capitals (`drawn_lettering.line_letters`).
    The erase's controls go on *erase_bar* where one is given (else on *bar*), and its label "Erase:" in
    *label_parent* where one is given, left for the caller to place (`erase_label`; else first in its group)."""

    def __init__(self, bar: FlowBar, style: RegionStyle, ink: Callable[..., Any], on_change: Callable[[], None],
                 on_erase_again: Callable[[], None] | None = None, text: str = "", uppercase: bool = False,
                 erase_bar: FlowBar | None = None, label_parent: tk.Misc | None = None):
        self.on_change = on_change
        self._ready = False
        self.erase, self.erase_grow, self.effects = style.erase, style.erase_grow, style.effects
        self.uppercase = bool(uppercase)
        # the line and whether it is stacked, its letters as the effects count them, the one chosen, and whether Shift
        # was held as a button of the letter row was pressed (five steps at once)
        self._line = (str(text or ""), style.direction == "stacked")
        self.letters = dl.line_letters(*self._line, self.uppercase)
        self.letter = 0
        self._shift = False
        eb = erase_bar if erase_bar is not None else bar
        g = eb.group()
        self.erase_label = label = ttk.Label(g if label_parent is None else label_parent, text=_(dl.ERASE_LABEL))
        if label_parent is None:
            label.pack(side="left")
        words = [_(w) for w in dl.ERASE_WORDS.values()]
        self.erase_var = tk.StringVar(g, value=_(dl.ERASE_WORDS[style.erase]))
        self.erase_box = ttk.Combobox(g, textvariable=self.erase_var, values=words, state="readonly")
        fit_combobox(self.erase_box, words, min_chars=8)
        self.erase_box.pack(side="left", padx=(4 if label_parent is None else 0, 0))
        self.erase_box.bind("<<ComboboxSelected>>", lambda _e: self._erase_picked())
        self.colour = ink(g, style.erase_colour, self._changed)  # (shown with Fill with a colour only)
        tip(_(dl.ERASE_TIP), label, self.erase_box, self.colour.box)
        # (each button group a group of the bar's own, so that the bar puts it on the next row where the row is full)
        g = eb.group()
        self.grow_btns = [ttk.Button(g, text=_(word), command=lambda s=steps: self._grow(s))
                          for word, steps in ((dl.WIDER, 1), (dl.NARROWER, -1))]
        for i, button in enumerate(self.grow_btns):
            button.pack(side="left", padx=(6 if i else 0, 0))
            tip(_(dl.GROW_TIP), button)
        self.again_btn: ttk.Button | None = None
        if on_erase_again is not None:
            g = eb.group()
            self.again_btn = ttk.Button(g, text=_(dl.ERASE_AGAIN), command=on_erase_again)
            self.again_btn.pack(side="left")
            tip(_(dl.AGAIN_TIP), self.again_btn)
        g = bar.group()
        label = ttk.Label(g, text=_(dl.EFFECTS_LABEL))
        label.pack(side="left")
        words = [_(dl.NO_EFFECTS), *(_(dl.PRESET_WORDS[k]) for k in PRESET_KEYS)]
        self.preset_var = tk.StringVar(g)
        self.preset_box = ttk.Combobox(g, textvariable=self.preset_var, values=words, state="readonly")
        fit_combobox(self.preset_box, [*words, _(dl.CUSTOM_EFFECTS)], min_chars=8)
        self.preset_box.pack(side="left", padx=(4, 0))
        self.preset_box.bind("<<ComboboxSelected>>", lambda _e: self._preset_picked())
        g = bar.group()
        self.adjust_var = tk.BooleanVar(g, value=False)
        self.adjust_btn = ttk.Checkbutton(g, text=_(dl.ADJUST), variable=self.adjust_var, style="Toolbutton",
                                          command=self._show_adjust)
        self.adjust_btn.pack(side="left")
        self.another_btn = ttk.Button(g, text=_(dl.ANOTHER), command=self._another)
        self.another_btn.pack(side="left", padx=(6, 0))
        tip(_(dl.EFFECTS_TIP), label, self.preset_box, self.adjust_btn)
        tip(_(dl.ANOTHER_TIP), self.another_btn)
        self.bar = bar
        self.adjust_group = bar.group()  # (empty, a pixel, while Adjust... is not pressed; the bar's last: `put_last`)
        self.adjust = ttk.Frame(self.adjust_group)
        self._build_adjust(ink)
        self._show()
        self._ready = True

    def put_last(self) -> None:
        """Adjust...'s panel after every group of the bar made since (Reset formatting, Copy format and Paste format),
        so that it opens on rows of its own under them and they keep their place."""
        groups = self.bar.groups
        if self.adjust_group in groups:
            groups.remove(self.adjust_group)
            groups.append(self.adjust_group)

    # ------------------------------------------------------------------ Adjust...
    def _build_adjust(self, ink: Callable[..., Any]) -> None:
        a = self.adjust
        self.vars: dict[str, tk.Variable] = {}
        label = ttk.Label(a, text=_(dl.KNOB_LABELS["rims"]))
        label.grid(row=0, column=0, sticky="nw")
        self.rim_inks: list[Any] = []
        for i in range(dl.RIMS):
            row = ttk.Frame(a)
            row.grid(row=i, column=1, columnspan=5, sticky="w", pady=(0, 2))
            choice = ink(row, "", lambda n=i: self._knob(f"rim{n + 1}_colour", self.rim_inks[n].get()))
            choice.frame.pack(side="left")
            self.rim_inks.append(choice)
            self._spin(row, f"rim{i + 1}_width", dl.RIM_WIDTHS, 1).pack(side="left", padx=(4, 0))
            tip(_(dl.KNOB_TIPS["rims"]), label, choice.box)
        r = dl.RIMS
        # the shadow: on or off, → and ↓ (hundredths of an em), its colour, Depth
        self.vars["shadow"] = tk.BooleanVar(a, value=False)
        box = ttk.Checkbutton(a, text=_(dl.KNOB_LABELS["shadow"]), variable=self.vars["shadow"],
                              command=lambda: self._knob("shadow", bool(self.vars["shadow"].get())))
        box.grid(row=r, column=0, sticky="w", pady=(2, 0))
        row = ttk.Frame(a)
        row.grid(row=r, column=1, columnspan=5, sticky="w", padx=(4, 0), pady=(2, 0))
        parts: list[Any] = [box]
        for name, mark in (("shadow_x", "→"), ("shadow_y", "↓")):
            ttk.Label(row, text=mark).pack(side="left", padx=(0 if name == "shadow_x" else 6, 2))
            spin = self._spin(row, name, dl.SHADOW_OFFSETS, 1)
            spin.pack(side="left")
            parts.append(spin)
        self.shadow_ink = ink(row, "black", lambda: self._knob("shadow_colour", self.shadow_ink.get()))
        self.shadow_ink.frame.pack(side="left", padx=(6, 0))
        self.vars["depth"] = tk.BooleanVar(a, value=False)
        depth = ttk.Checkbutton(row, text=_(dl.KNOB_LABELS["depth"]), variable=self.vars["depth"],
                                command=lambda: self._knob("depth", bool(self.vars["depth"].get())))
        depth.pack(side="left", padx=(6, 0))
        tip(_(dl.KNOB_TIPS["shadow"]), *parts, self.shadow_ink.box, depth)
        # the fill, and a gradient's two colours beside it
        label = ttk.Label(a, text=_(dl.KNOB_LABELS["fill"]))
        label.grid(row=r + 1, column=0, sticky="w", pady=(2, 0))
        row = ttk.Frame(a)
        row.grid(row=r + 1, column=1, columnspan=5, sticky="w", padx=(4, 0), pady=(2, 0))
        self.fill_box = self._choice(row, "fill", dl.FILL_WORDS)
        self.fill_box.pack(side="left")
        self.stop_inks = [ink(row, code, lambda k=knob: self._knob(k, self.stop_inks[0 if k == "fill_from" else 1]
                                                                   .get()))
                          for knob, code in (("fill_from", dl.GRADIENT[0]), ("fill_to", dl.GRADIENT[1]))]
        tip(_(dl.KNOB_TIPS["fill"]), label, self.fill_box, *(c.box for c in self.stop_inks))
        # the bend of the word, then the letters' shape: a label and a number box each
        for k, names in enumerate((("arc", "wave", "bulge"), ("skew", "width", "ramp"))):
            row = ttk.Frame(a)
            row.grid(row=r + 2 + k, column=0, columnspan=6, sticky="w", pady=(2, 0))
            parts = []
            for n, name in enumerate(names):
                label = ttk.Label(row, text=_(dl.KNOB_LABELS[name]))
                label.pack(side="left", padx=(12 if n else 0, 0))
                bounds, step = {"arc": (dl.ARCS, 5), "wave": (dl.WAVES, 1), "bulge": (dl.BULGES, 5),
                                "skew": (dl.SKEWS, 1), "width": (dl.WIDTHS, 5), "ramp": (dl.RAMPS, 5)}[name]
                spin = self._spin(row, name, bounds, step)
                spin.pack(side="left", padx=(4, 0))
                parts += [label, spin]
            tip(_(dl.KNOB_TIPS["bend" if k == 0 else "shape"]), *parts)
        # the treatments: a percent each
        row = ttk.Frame(a)
        row.grid(row=r + 4, column=0, columnspan=6, sticky="w", pady=(2, 0))
        parts = []
        for n, (kind, word) in enumerate(dl.TREATMENT_WORDS.items()):
            label = ttk.Label(row, text=_(word))
            label.pack(side="left", padx=(12 if n else 0, 0))
            spin = self._spin(row, kind, dl.STRENGTHS, 5)
            spin.pack(side="left", padx=(4, 0))
            ttk.Label(row, text="%").pack(side="left")
            parts += [label, spin]
        tip(_(dl.KNOB_TIPS["treatments"]), *parts)
        self._build_letter(r + 5)

    def _build_letter(self, r: int) -> None:
        """Adjust...'s rows for one letter moved alone, from grid row *r*: Letter: ◀, the chosen letter, ▶; under it
        the arrows, ↺ ↻, − +; under them Reset this letter and Reset all letters, side by side where the panel is
        wide enough, else one under the other (a `fitting.FittedBar` of their own)."""
        a = self.adjust
        label = ttk.Label(a, text=_(dl.LETTER_LABEL))
        label.grid(row=r, column=0, sticky="w", pady=(4, 0))
        rows = []
        for k in range(2):  # (choose | move, turn, size)
            row = ttk.Frame(a)
            row.grid(row=r + k, column=1, columnspan=5, sticky="w", padx=(4, 0), pady=(4 if k == 0 else 2, 0))
            rows.append(row)
        self.chosen_var = tk.StringVar(a, value="")
        self.letter_btns: dict[str, ttk.Button] = {}
        for key, mark in LETTER_MARKS.items():
            row = rows[0] if key in ("previous", "next") else rows[1]
            if key == "next":  # (the chosen letter between ◀ and ▶; ten characters wide at least)
                self.chosen_label = ttk.Label(row, textvariable=self.chosen_var, width=-10, anchor="center")
                self.chosen_label.pack(side="left", padx=(2, 2))
            command = (lambda d=(-1 if key == "previous" else 1): self._choose(d)) if key in ("previous", "next") \
                else (lambda k=key: self._nudge(k))
            button = ttk.Button(row, text=mark, width=3, command=command)
            button.pack(side="left", padx=(6 if key in ("ccw", "smaller") else 0, 0))
            for sequence in ("<ButtonPress-1>", "<KeyPress-space>"):  # (Shift as it is pressed: five steps)
                button.bind(sequence, self._held, add="+")
            self.letter_btns[key] = button
        tip(_(dl.LETTER_TIP), label, self.chosen_label, *self.letter_btns.values())
        self.letter_resets = FittedBar(a, padding=(0, 0), gap=(6, 2))
        self.letter_resets.grid(row=r + 2, column=1, columnspan=5, sticky="we", padx=(4, 0), pady=(2, 0))
        self.reset_letter_btn = ttk.Button(self.letter_resets.group(), text=_(dl.RESET_LETTER),
                                           command=self._reset_letter)
        self.reset_letter_btn.pack(side="left")
        self.reset_letters_btn = ttk.Button(self.letter_resets.group(), text=_(dl.RESET_LETTERS),
                                            command=self._reset_letters)
        self.reset_letters_btn.pack(side="left")

    def _spin(self, parent: tk.Misc, name: str, bounds: tuple[int, int], step: int) -> ttk.Spinbox:
        var = self.vars[name] = tk.StringVar(parent, value="0")
        spin = ttk.Spinbox(parent, from_=bounds[0], to=bounds[1], increment=step, width=5, textvariable=var)
        var.trace_add("write", lambda *_a: self._typed(name))
        return spin

    def _choice(self, parent: tk.Misc, name: str, words: dict[str, str]) -> ttk.Combobox:
        shown = [_(w) for w in words.values()]
        var = self.vars[name] = tk.StringVar(parent)
        box = ttk.Combobox(parent, textvariable=var, values=shown, state="readonly")
        fit_combobox(box, shown, min_chars=8)
        box.bind("<<ComboboxSelected>>",
                 lambda _e: self._knob(name, next((k for k, w in words.items() if _(w) == var.get()), "")))
        return box

    def _typed(self, name: str) -> None:
        """A number box's text changed: the number it holds, once it is one, is the adjustment's."""
        if not self._ready:
            return
        try:
            value = int(float(str(self.vars[name].get()).strip()))
        except ValueError:
            return
        self._knob(name, value)

    def _knob(self, name: str, value: Any) -> None:
        if not self._ready:
            return
        code = dl.adjusted(self.effects, name, value)
        if code != self.effects:
            self.effects = code
            self._show()
            self.on_change()

    def _show_adjust(self) -> None:
        """Adjust... pressed: its panel unfolded on the bar, or folded away to a pixel (a frame whose one slave goes
        keeps its size unless it is given one, hence the size set either way)."""
        if self.adjust_var.get():
            self.adjust_group.configure(width=0, height=0)
            self.adjust.pack(anchor="w")
        else:
            self.adjust.pack_forget()
            self.adjust_group.configure(width=1, height=1)

    # ------------------------------------------------------------------ one letter moved alone
    def _held(self, event: tk.Event) -> None:
        """A button of the letter row pressed (the mouse, or Space): whether Shift is held, for its command."""
        self._shift = bool(int(getattr(event, "state", 0) or 0) & SHIFT)

    def _steps(self) -> int:
        steps, self._shift = (dl.SHIFT_STEPS if self._shift else 1), False
        return steps

    def _choose(self, delta: int) -> None:
        """◀ or ▶: the letter before or after the chosen one (five with Shift), within the line's letters and the
        most the settings keep (`MAX_LETTERS`)."""
        last = min(len(self.letters), MAX_LETTERS) - 1
        chosen = min(max(self.letter + delta * self._steps(), 0), max(last, 0))
        if chosen != self.letter:
            self.letter = chosen
            self._show()

    def _nudge(self, key: str) -> None:
        """An arrow, ↺ ↻, − or +: the chosen letter moved, turned or sized by its step (`LETTER_STEPS`; five with
        Shift)."""
        steps = self._steps()
        if not self.letters:
            return
        self._set_effects(dl.nudged(self.effects, self.letter,
                                    **{name: by * steps for name, by in LETTER_STEPS[key].items()}))

    def _reset_letter(self) -> None:
        self._set_effects(dl.letter_reset(self.effects, self.letter))

    def _reset_letters(self) -> None:
        self._set_effects(dl.letters_reset(self.effects))

    def _set_effects(self, code: str) -> None:
        if code != self.effects:
            self.effects = code
            self._show()
            self._changed()

    def set_line(self, text: str, stacked: bool) -> None:
        """The line the letters are of, as the translation's box (*text*) and the text direction (*stacked*) have it
        now: its letters counted again (`drawn_lettering.line_letters`) and the letters' own adjustments following
        them (`drawn_lettering.letters_followed`: one of a letter no longer there goes, without a question), the
        chosen letter with them; a change of the effects is the editor's as any other."""
        line = (str(text or ""), bool(stacked))
        if line == self._line:
            return
        before, self._line = self.letters, line
        self.letters = dl.line_letters(*line, self.uppercase)
        self.letter = dl.letter_followed(before, self.letters, self.letter)
        code = dl.letters_followed(self.effects, before, self.letters)
        if code != self.effects:
            self._set_effects(code)
        else:
            self._show()

    # ------------------------------------------------------------------ the lists and buttons
    def _erase_picked(self) -> None:
        code = dl.erase_code(self.erase_var.get(), _)
        if code != self.erase:
            self.erase = code
            self._show()
            self._changed()
        self.erase_box.selection_clear()

    def _grow(self, steps: int) -> None:
        grown = dl.widened(RegionStyle.make(erase=self.erase, erase_grow=self.erase_grow), steps)
        if grown.erase_grow != self.erase_grow:
            self.erase_grow = grown.erase_grow
            self._changed()

    def _preset_picked(self) -> None:
        shown = self.preset_var.get()
        key = next((k for k in PRESET_KEYS if _(dl.PRESET_WORDS[k]) == shown), "")
        if shown == _(dl.CUSTOM_EFFECTS):
            return
        code = dl.preset_effects(key)
        if code != self.effects:
            self.effects = code
            self._show()
            self._changed()
        self.preset_box.selection_clear()

    def _another(self) -> None:
        code = dl.another_variation(self.effects)
        if code != self.effects:
            self.effects = code
            self._changed()

    def _changed(self) -> None:
        if self._ready:
            self.on_change()

    def _show(self) -> None:
        """Every control as the erase and the effects are now (the person's changes are not reported meanwhile)."""
        ready, self._ready = self._ready, False
        try:
            self.erase_var.set(_(dl.ERASE_WORDS[self.erase]))
            own = self.erase in ("fill", "inpaint")
            for button in self.grow_btns:
                button.state(["!disabled"] if own else ["disabled"])
            if self.again_btn is not None:
                self.again_btn.state(["disabled"] if self.erase == "none" else ["!disabled"])
            if self.erase == "fill":
                if not self.colour.frame.winfo_manager():
                    self.colour.frame.pack(side="left", padx=(4, 0), after=self.erase_box)
            elif self.colour.frame.winfo_manager():
                self.colour.frame.pack_forget()
            key = dl.preset_of(self.effects)
            self.preset_var.set(_(dl.NO_EFFECTS) if not key else _(dl.CUSTOM_EFFECTS) if key == "custom"
                                else _(dl.PRESET_WORDS[key]))
            self.another_btn.state(["!disabled"] if dl.varies(self.effects) else ["disabled"])
            k = dl.knobs_of(self.effects)
            for i, (colour, width) in enumerate(k["rims"]):
                self.rim_inks[i].set(colour)
                self.vars[f"rim{i + 1}_width"].set(str(width))
            self.vars["shadow"].set(k["shadow"])
            self.vars["depth"].set(k["depth"])
            self.shadow_ink.set(k["shadow_colour"])
            for name in ("shadow_x", "shadow_y", "arc", "wave", "bulge", "skew", "width", "ramp",
                         *dl.TREATMENT_WORDS):
                self.vars[name].set(str(k[name]))
            self.vars["fill"].set(_(dl.FILL_WORDS.get(k["fill"], "Solid")))
            gradient = k["fill"] == "gradient"
            for choice, code in zip(self.stop_inks, (k["fill_from"], k["fill_to"])):
                choice.set(code)
                if gradient and not choice.frame.winfo_manager():
                    choice.frame.pack(side="left", padx=(4, 0))
                elif not gradient and choice.frame.winfo_manager():
                    choice.frame.pack_forget()
            self._show_letter()
        finally:
            self._ready = ready

    def _show_letter(self) -> None:
        """The letter row as the line and the effects are now: the chosen letter's number, the count and the letter
        (none: 0/0), ◀ and ▶ where there is a letter that way, the others where there is a letter; Reset this letter
        where the chosen letter has its own adjustment, Reset all letters where any has."""
        count = len(self.letters)
        last = min(count, MAX_LETTERS) - 1
        self.letter = min(max(self.letter, 0), max(last, 0))
        self.chosen_var.set(f"{self.letter + 1}/{count}  {dl.shown_letter(self.letters[self.letter])}" if count
                            else "0/0")
        for key, button in self.letter_btns.items():
            on = (self.letter > 0 if key == "previous" else self.letter < last if key == "next" else count > 0)
            button.state(["!disabled"] if on else ["disabled"])
        moved = dl.moved_letters(self.effects)
        self.reset_letter_btn.state(["!disabled"] if count and self.letter in moved else ["disabled"])
        self.reset_letters_btn.state(["!disabled"] if moved else ["disabled"])

    # ------------------------------------------------------------------ the style
    def get(self) -> dict[str, Any]:
        """The style's fields these controls set."""
        return {"effects": self.effects, **self.erase_fields()}

    def erase_fields(self) -> dict[str, Any]:
        """The style's fields the erase's controls set (`erase`, `erase_colour`, `erase_grow`): what Reset formatting
        keeps (`review.EditBubbleDialog.reset_format`)."""
        return {"erase": self.erase, "erase_colour": self.colour.get(), "erase_grow": self.erase_grow}

    def set(self, style: RegionStyle) -> None:
        """Show *style*'s erase and effects (Reset formatting, Paste format); not reported as a change. Its letters'
        own adjustments are taken as they are, counted in its text direction (`set_line` follows from there)."""
        self.erase, self.erase_grow, self.effects = style.erase, style.erase_grow, style.effects
        self._line = (self._line[0], style.direction == "stacked")
        self.letters = dl.line_letters(*self._line, self.uppercase)
        self.colour.set(style.erase_colour)
        self._show()
