"""The region editor's controls for drawn lettering re-lettered as a text object (`taslation.drawn_lettering`), three
groups of its formatting bar (`review.EditBubbleDialog._build_bar`): how the original lettering is erased (Erase:
Automatic, Flat colour with its colour, Redraw the picture, Leave as drawn; Wider and Narrower; Erase again), the
lettering effects (Effects: None or a preset by name, Custom once adjusted; Adjust...; Another variation) and, folded
until Adjust... is pressed, the adjustments: up to three rims (a colour and a width each), a shadow and its offset,
the fill, the arc and the wave, the jitter, and one filter with its strength and direction. Each change is the
editor's (`on_change`: the page behind it shows it a moment later, Save keeps it, Cancel takes it back); what they
set is the style's `effects`, `erase`, `erase_colour` and `erase_grow` (`get`, `set`). No window of its own; per-letter
nudging is not offered here (the settings keep it, `render.effects.Letter`, a file may carry it)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from ... import drawn_lettering as dl
from ...annotations import RegionStyle
from ...i18n import _
from ..layout import FlowBar, fit_combobox
from ..tooltip import tip

PRESET_KEYS = tuple(dl.PRESET_WORDS)  # the presets' order in the effects' list, after None


class DrawnLettering:
    """The erase's and the effects' controls on *bar*, showing *style*'s; *ink* makes a colour chooser
    (`review.InkChoice`: parent, code, on_change); *on_change* is called for each change the person makes (not for
    `set`); *on_erase_again* (None: no Erase again) when Erase again is pressed."""

    def __init__(self, bar: FlowBar, style: RegionStyle, ink: Callable[..., Any], on_change: Callable[[], None],
                 on_erase_again: Callable[[], None] | None = None):
        self.on_change = on_change
        self._ready = False
        self.erase, self.erase_grow, self.effects = style.erase, style.erase_grow, style.effects
        g = bar.group()
        label = ttk.Label(g, text=_(dl.ERASE_LABEL))
        label.pack(side="left")
        words = [_(w) for w in dl.ERASE_WORDS.values()]
        self.erase_var = tk.StringVar(g, value=_(dl.ERASE_WORDS[style.erase]))
        self.erase_box = ttk.Combobox(g, textvariable=self.erase_var, values=words, state="readonly")
        fit_combobox(self.erase_box, words, min_chars=8)
        self.erase_box.pack(side="left", padx=(4, 0))
        self.erase_box.bind("<<ComboboxSelected>>", lambda _e: self._erase_picked())
        self.colour = ink(g, style.erase_colour, self._changed)  # (shown with Flat colour only)
        tip(_(dl.ERASE_TIP), label, self.erase_box, self.colour.box)
        self.grow_btns = [ttk.Button(g, text=_(word), command=lambda s=steps: self._grow(s))
                          for word, steps in ((dl.WIDER, 1), (dl.NARROWER, -1))]
        for button in self.grow_btns:
            button.pack(side="left", padx=(6, 0))
            tip(_(dl.GROW_TIP), button)
        self.again_btn: ttk.Button | None = None
        if on_erase_again is not None:
            self.again_btn = ttk.Button(g, text=_(dl.ERASE_AGAIN), command=on_erase_again)
            self.again_btn.pack(side="left", padx=(6, 0))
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
        self.adjust_var = tk.BooleanVar(g, value=False)
        self.adjust_btn = ttk.Checkbutton(g, text=_(dl.ADJUST), variable=self.adjust_var, style="Toolbutton",
                                          command=self._show_adjust)
        self.adjust_btn.pack(side="left", padx=(6, 0))
        self.another_btn = ttk.Button(g, text=_(dl.ANOTHER), command=self._another)
        self.another_btn.pack(side="left", padx=(6, 0))
        tip(_(dl.EFFECTS_TIP), label, self.preset_box, self.adjust_btn)
        tip(_(dl.ANOTHER_TIP), self.another_btn)
        self.adjust_group = bar.group()  # (empty, a pixel, while Adjust... is not pressed)
        self.adjust = ttk.Frame(self.adjust_group)
        self._build_adjust(ink)
        self._show()
        self._ready = True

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
        self.vars["shadow"] = tk.BooleanVar(a, value=False)
        box = ttk.Checkbutton(a, text=_(dl.KNOB_LABELS["shadow"]), variable=self.vars["shadow"],
                              command=lambda: self._knob("shadow", bool(self.vars["shadow"].get())))
        box.grid(row=r, column=0, sticky="w", pady=(2, 0))
        self._spin(a, "offset", dl.SHADOW_OFFSETS, 1).grid(row=r, column=1, sticky="w", padx=(4, 0), pady=(2, 0))
        tip(_(dl.KNOB_TIPS["shadow"]), box)
        ttk.Label(a, text=_(dl.KNOB_LABELS["fill"])).grid(row=r + 1, column=0, sticky="w", pady=(2, 0))
        self.fill_box = self._choice(a, "fill", dl.FILL_WORDS)
        self.fill_box.grid(row=r + 1, column=1, columnspan=3, sticky="w", padx=(4, 0), pady=(2, 0))
        bend = []
        for k, (name, bounds, step) in enumerate((("arc", dl.ARCS, 5), ("wave", dl.WAVES, 1))):
            label = ttk.Label(a, text=_(dl.KNOB_LABELS[name]))
            label.grid(row=r + 2, column=2 * k, sticky="w", pady=(2, 0), padx=(12 if k else 0, 0))
            spin = self._spin(a, name, bounds, step)
            spin.grid(row=r + 2, column=2 * k + 1, sticky="w", padx=(4, 0), pady=(2, 0))
            bend += [label, spin]
        tip(_(dl.KNOB_TIPS["bend"]), *bend)
        label = ttk.Label(a, text=_(dl.KNOB_LABELS["jitter"]))
        label.grid(row=r + 3, column=0, sticky="w", pady=(2, 0))
        spin = self._spin(a, "jitter", dl.JITTERS, 5)
        spin.grid(row=r + 3, column=1, sticky="w", padx=(4, 0), pady=(2, 0))
        tip(_(dl.KNOB_TIPS["jitter"]), label, spin)
        label = ttk.Label(a, text=_(dl.KNOB_LABELS["filter"]))
        label.grid(row=r + 4, column=0, sticky="w", pady=(2, 0))
        row = ttk.Frame(a)
        row.grid(row=r + 4, column=1, columnspan=5, sticky="w", padx=(4, 0), pady=(2, 0))
        self.filter_box = self._choice(row, "filter", dl.FILTER_WORDS)
        self.filter_box.pack(side="left")
        parts = [label, self.filter_box]
        for name, bounds, step, unit in (("strength", dl.STRENGTHS, 5, "%"), ("angle", dl.ANGLES, 15, "°")):
            spin = self._spin(row, name, bounds, step)
            spin.pack(side="left", padx=(6, 0))
            ttk.Label(row, text=unit).pack(side="left")
            parts.append(spin)
        tip(_(dl.KNOB_TIPS["filter"]), *parts)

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
        if self.adjust_var.get():
            self.adjust.pack(anchor="w")
        else:
            self.adjust.pack_forget()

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
            self.another_btn.state(["!disabled"] if self.effects else ["disabled"])
            k = dl.knobs_of(self.effects)
            for i, (colour, width) in enumerate(k["rims"]):
                self.rim_inks[i].set(colour)
                self.vars[f"rim{i + 1}_width"].set(str(width))
            self.vars["shadow"].set(k["shadow"])
            for name in ("offset", "arc", "wave", "jitter", "strength", "angle"):
                self.vars[name].set(str(k[name]))
            self.vars["fill"].set(_(dl.FILL_WORDS.get(k["fill"], "Solid")))
            self.vars["filter"].set(_(dl.FILTER_WORDS.get(k["filter"], dl.NO_EFFECTS)))
        finally:
            self._ready = ready

    # ------------------------------------------------------------------ the style
    def get(self) -> dict[str, Any]:
        """The style's fields these controls set."""
        return {"effects": self.effects, "erase": self.erase, "erase_colour": self.colour.get(),
                "erase_grow": self.erase_grow}

    def set(self, style: RegionStyle) -> None:
        """Show *style*'s erase and effects (Reset formatting, Paste format); not reported as a change."""
        self.erase, self.erase_grow, self.effects = style.erase, style.erase_grow, style.effects
        self.colour.set(style.erase_colour)
        self._show()
