"""The System page, Tools > System... (`SystemPage`): what each stage of a page runs on (`devices.stage_devices`:
detection, OCR, the translator, the erase; "GPU (its name)" or "Processor") and the models that run there, by their
public names (`devices.StageDevice.models`, with a short note in grey where there is something to say: why the OCR
readers are where they are, that the translation model is not loaded now). LaMa filling in after the page is shown, on a
computer without a GPU, is named in the erase's row on the CPU (`with_later_erase`). It looks when the page is first
shown and on Look again, on a thread of its own (NVML and torch are asked, which may take a moment), so the dialog
never waits. Under the list, a note: only an NVIDIA GPU with CUDA counts, and what the judgement at the start found
short and sent to the processor (`devices.plan_text`).

Under the note, the translation program's group ("Translation program": `devices.engine_facts`, `devices.engine_rows`,
looked at with the list, on the same thread), read-only rows in the list's manner: the program installed or missing,
its release against the one this version of TASlation expects, the graphics card's name and memory, the graphics
driver's version, the program's GPU support (and the CUDA it was built for, where the names of its libraries say, or
Vulkan for the Vulkan build - then the note under the list says that the translation program is not limited to
NVIDIA's cards, `devices.VULKAN_NOTE`), and
where it translates this session and why - on the GPU, on the processor (no NVIDIA GPU, the setting, the GPU's memory,
or the graphics card that could not be used, with the engine's reason and, where that is the driver's matter, the
advice to update it), or not started yet. The translator's row of the list then carries no note of its own that the
GPU could not be used, nor the note under the list (`devices.plan_text` without the translator): the group says it
once. Nothing is started, run or asked over the network for it; the page has no Copy (the report, Help > Copy a
report, carries the engine's line). Under the group's rows, in its columns, its one setting: Translate on
(``translator_device``: Automatic, the setting empty, or The processor, "cpu" - for a graphics card that translates more
slowly than the processor; "gpu" is not offered, a file that has it is shown so and kept while the choice is left
alone), with its line in grey: from the next start of TASlation (`DEVICE_TEXT`; `settings.NEXT_START_KEYS`: the
session keeps what it started with). Where the processor is this session's because of it, the group's reason names
the choice (`devices.SET_TEXT`).

The list is a grid of labels broken to their column's width (`caches.in_lines`), not a fixed-width table: a GPU's
name, a model's or a longer language's words then take another line instead of being cut off.

Under it, two settings: what a start short of GPU memory does (``gpu_short``, a checkbox with its line: `gpu_short`,
from the next start; the start's dialog's Do not ask again on this computer ticks it), and whether the window looks
for a new version when it starts (``update_check``, "daily" or "off": `ui.updates`), a checkbox with its line on what
is asked of whom (`update_check`, from the next start). The other settings of where the work runs
(``load_model_at_start``, ``ocr_runs_on``, ``translator_window_cache``, and ``translator_device`` "gpu") are in
taslation.toml alone."""

from __future__ import annotations

import logging
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Any, Callable

from ... import devices, torchdev
from ...devices import STAGE_NAMES
from ...i18n import _
from .. import theme
from ..tooltip import tip
from .caches import box_chars, in_lines

LOG = logging.getLogger(__name__)
# what a start that is short of GPU memory does (``gpu_short``, `taslation.ocr.place`, `ui.dialogs.gpu_short`); the
# 16 languages: `locales/features/gpu_start.py`
GPU_SHORT_LABEL = ("When the GPU's memory is short at the start, start with part of the work on the processor "
                   "without asking")
GPU_SHORT_TEXT = ("Off: a box at the start asks. On: what does not fit runs on the processor, as the note under the "
                  "list says. From the next start.")
# whether the window looks for a new version at its start (``update_check``, `taslation.ui.updates`); the 16
# languages: `locales/features/updates.py`
UPDATE_CHECK_LABEL = "Look for a new version once a day when TASlation starts"
UPDATE_CHECK_TEXT = ("On: TASlation asks GitHub for one small file, at most once a day. Nothing about you or your "
                     "books is sent; GitHub sees your IP address. A newer version is named in Help. From the next "
                     "start.")
# where the translation program translates (``translator_device``), the choice under the group's rows (`device_var`):
# Automatic ("": the judgement at the start and the program's fallback decide) or The processor ("cpu": for a graphics
# card that translates more slowly than the processor, as an integrated one may with the Vulkan build). "gpu" is the
# settings file's alone: shown as it is (`DEVICE_GPU`, not among the choices) and kept while the choice is left alone.
# From the next start of TASlation: the session keeps the value it started with (`settings.NEXT_START_KEYS`; at once
# would move the translator after the start's one judgement of the GPU counted it elsewhere). The words of the reason
# row that names it: `devices.SET_TEXT`. The 16 languages: `locales/features/engine_facts.py`
DEVICE_LABEL = "Translate on"
DEVICE_CHOICES = (("", "Automatic"), ("cpu", "The processor"))
DEVICE_GPU = "The GPU (as the settings file says)"
DEVICE_TEXT = ("Automatic: on the GPU where TASlation can use it, else on the processor. The processor: for a graphics "
               "card that translates more slowly than the processor. From the next start of TASlation.")
POLL_MS = 100  # how often the page looks whether the thread is done
NOTE_COLOUR = theme.LIGHT["note"]  # the notes under the rows (light: `theme.colour("note")`)
SHARES = (0.25, 0.33, 0.42)  # of the page's width: the stage, where it runs, the models
GAP = 10  # pixels between the columns
LABEL_PAD = 4  # pixels a label takes round its text: the text is broken this much short of its column


def column_widths(width: int) -> list[int]:
    """The three columns' widths in *width* pixels (`SHARES`), a gap after each."""
    return [max(40, int(width * share) - GAP) for share in SHARES]


CUDA_NOTE = "Only an NVIDIA GPU with CUDA counts here; nothing is loaded to find out."


def first_notes(system: str | None = None) -> list[str]:
    """The first note under the list, in the window's language: that only an NVIDIA GPU with CUDA counts - but on an
    experimental GPU, Intel's, AMD's or Apple silicon's (`torchdev.in_use`: its rows say "experimental"), and on a Mac
    (*system*: `osys.family`'s, this one's when None), where there is no NVIDIA GPU and Apple silicon's counts
    (`applegpu`), where it would not be true: none there."""
    from ... import osys

    if torchdev.in_use() or osys.family(system) == osys.MACOS:
        return []
    return [_(CUDA_NOTE)]


def with_later_erase(settings: Any, rows: list[devices.StageDevice]) -> list[devices.StageDevice]:
    """*rows* (`devices.stage_devices`) with LaMa named in the erase's row on the CPU where it fills in after the page
    is shown (`render.artwork.later_here`: art_erase "auto", no GPU, the model installed, the layout model not asked
    for; `Pipeline.refine`), which `devices.stage_devices` counts as no inpainting at all (it decides the layout model
    by the same rule)."""
    from dataclasses import replace

    from ...render import artwork

    if (getattr(settings, "erase_mode", "fill") != "fill" or getattr(settings, "detect_model", "auto") == "on"
            or not artwork.later_here(settings.models_dir, getattr(settings, "art_erase", "auto"))):
        return rows
    return [replace(r, device="cpu", models=(devices.LAMA_NAME, *r.models))
            if r.stage == "erase" and devices.LAMA_NAME not in r.models else r for r in rows]


class SystemPage(ttk.Frame):
    """Where the stages run for *settings*. *pipeline* gives the window's pipeline (None before it has one): its
    translator is the one asked where its model is, and its OCR readers say where they read (`devices.ocr_device`).
    *look* is what finds the devices (`devices.stage_devices`; the tests give their own), *engine_look* what finds the
    translation program's facts (`devices.engine_facts`, the window's translator asked; None from it: no group - with
    a *look* of the tests' own and none given, so); the page is laid out in *width* pixels. *device*: the
    ``translator_device`` Translate on starts from (the value saved this session, `SettingsDialog.kept`; None: the
    settings')."""

    def __init__(self, master: tk.Misc, settings: Any, width: int, pipeline: Callable[[], Any] | None = None,
                 look: Callable[[], list[devices.StageDevice]] | None = None,
                 engine_look: Callable[[], devices.EngineFacts | None] | None = None, device: str | None = None):
        super().__init__(master, padding=8)
        self.settings = settings
        self.pipeline = pipeline or (lambda: None)
        if engine_look is None:
            engine_look = (lambda: None) if look is not None else (
                lambda: devices.engine_facts(settings, getattr(self.pipeline(), "translator", None)))
        self.look = look or (lambda: with_later_erase(settings, devices.stage_devices(
            settings, getattr(self.pipeline(), "translator", None), ocr=getattr(self.pipeline(), "ocr", None))))
        self.engine_look = engine_look
        self.width = width
        self.bold = tkfont.nametofont("TkDefaultFont").copy()  # the headings' face, kept while the page lives
        self.bold.configure(weight="bold")
        self.widths = column_widths(width)
        self.rows: list[devices.StageDevice] = []
        self.shown_rows: list[tuple[str, str, str, str]] = []  # (stage, where, models a line each, note) as shown
        self.facts: devices.EngineFacts | None = None  # the translation program's, as last found
        self.engine_rows: list[tuple[str, str, str]] = []  # (what, what it is, note) of its group as shown
        self._result: list[Any] = []
        self._thread: threading.Thread | None = None
        self.table = ttk.Frame(self)
        self.table.pack(fill="x", anchor="w")
        for column, minimum in enumerate(self.widths):
            self.table.columnconfigure(column, minsize=minimum)
        self._cells: list[tk.Widget] = []
        for column, word in enumerate((_("Stage"), _("Runs on"), _("Model"))):
            ttk.Label(self.table, text=in_lines(word, self.widths[column] - LABEL_PAD, self.bold.name), font=self.bold,
                      justify="left").grid(row=0, column=column, sticky="nw", padx=(0, GAP if column < 2 else 0),
                                           pady=(0, 4))
        row = ttk.Frame(self)
        row.pack(fill="x", pady=(8, 0))
        self.again_btn = ttk.Button(row, text=_("Look again"), command=self.refresh)
        self.again_btn.pack(side="left")
        self.state_var = tk.StringVar(self, value="")
        ttk.Label(row, textvariable=self.state_var).pack(side="left", padx=(8, 0))
        self.note_var = tk.StringVar(self, value="")
        ttk.Label(self, textvariable=self.note_var, justify="left", foreground=theme.colour("note")).pack(
            anchor="w", pady=(8, 0))
        # the translation program's group (`_engine_group`): two columns, the first as wide as the list's first
        self.engine_box = ttk.Frame(self)
        self.engine_box.pack(fill="x", anchor="w", pady=(12, 0))
        self.engine_widths = [self.widths[0], self.widths[1] + GAP + self.widths[2]]
        for column, minimum in enumerate(self.engine_widths):
            self.engine_box.columnconfigure(column, minsize=minimum)
        self._engine_cells: list[tk.Widget] = []
        self._device_choice(settings if device is None else None, device)
        below = ttk.Frame(self)
        below.pack(fill="x", anchor="w", pady=(12, 0))
        self.gpu_short = tk.BooleanVar(self, value=str(getattr(settings, "gpu_short", "ask")) == "processor")
        self.update_check = tk.BooleanVar(self, value=str(getattr(settings, "update_check", "off")) == "daily")
        for n, (label, text, var) in enumerate(((GPU_SHORT_LABEL, GPU_SHORT_TEXT, self.gpu_short),
                                                (UPDATE_CHECK_LABEL, UPDATE_CHECK_TEXT, self.update_check))):
            check = ttk.Checkbutton(below, text=in_lines(_(label), width), variable=var)
            check.grid(row=2 * n, column=0, sticky="w", pady=(10 if n else 0, 0))
            line = ttk.Label(below, text=in_lines(_(text), width), justify="left", foreground=theme.colour("note"))
            line.grid(row=2 * n + 1, column=0, sticky="w", pady=(2, 0))
            tip(_(text), check)
        self.looked = False

    def _device_choice(self, settings: Any, device: str | None) -> None:
        """Translate on, under the translation program's group in its two columns (drawn once: the group's rows are
        drawn anew at each look, this stays): the choice (`DEVICE_CHOICES`; `DEVICE_GPU` shown for the settings file's
        "gpu"), and under it in grey the line on what each does and from when (`DEVICE_TEXT`). It starts from *device*,
        else from *settings*' ``translator_device``."""
        value = device if settings is None else getattr(settings, "translator_device", "")
        self.device_start = str(value or "").strip().lower()
        shown = [_(label) for _value, label in DEVICE_CHOICES]
        start = _(DEVICE_GPU) if self.device_start == "gpu" else next(
            (_(label) for v, label in DEVICE_CHOICES if v == self.device_start), shown[0])
        box = ttk.Frame(self)
        box.pack(fill="x", anchor="w", pady=(8, 0))
        for column, minimum in enumerate(self.engine_widths):
            box.columnconfigure(column, minsize=minimum)
        first, second = (w - LABEL_PAD for w in self.engine_widths)
        name = ttk.Label(box, text=in_lines(_(DEVICE_LABEL), first), justify="left")
        name.grid(row=0, column=0, sticky="nw", padx=(0, GAP))
        self.device_var = tk.StringVar(self, value=start)
        self.device_box = ttk.Combobox(box, textvariable=self.device_var, values=shown, state="readonly",
                                       width=box_chars([*shown, start]))
        self.device_box.grid(row=0, column=1, sticky="nw")
        line = ttk.Label(box, text=in_lines(_(DEVICE_TEXT), second), justify="left", foreground=theme.colour("note"))
        line.grid(row=1, column=1, sticky="nw", pady=(2, 0))
        tip(_(DEVICE_TEXT), name, self.device_box)

    def translator_device_value(self) -> str:
        """What Translate on says, as ``translator_device`` keeps it: "" (Automatic) or "cpu" (The processor); the
        settings file's "gpu" while the choice shows it as it was."""
        shown = self.device_var.get()
        return next((v for v, label in DEVICE_CHOICES if _(label) == shown), self.device_start)

    def gpu_short_value(self) -> str:
        """What the box says, as ``gpu_short`` keeps it ("processor" or "ask")."""
        return "processor" if self.gpu_short.get() else "ask"

    def update_check_value(self) -> str:
        """What the checkbox says, as ``update_check`` keeps it ("daily" or "off")."""
        return "daily" if self.update_check.get() else "off"

    # ------------------------------------------------------------------ looking
    def refresh(self, wait: bool = False) -> None:
        """Look again (on a thread; *wait*: here, at once - the tests)."""
        if self._thread is not None and self._thread.is_alive():
            return
        self.looked = True
        self.state_var.set(_("Looking..."))
        self.again_btn.configure(state="disabled")
        if wait:
            self._found(self._find())
            return
        self._result = []
        self._thread = threading.Thread(target=lambda: self._result.append(self._find()), daemon=True)
        self._thread.start()
        self.after(POLL_MS, self._poll)

    def _find(self) -> tuple[list[devices.StageDevice] | Exception, devices.EngineFacts | None]:
        """(the page's thread) The stages' devices - or what kept them from being found - and the translation
        program's facts (None when they could not be found: the group is left out, said in the log)."""
        try:
            rows: list[devices.StageDevice] | Exception = self.look()
        except Exception as e:  # noqa: BLE001 - said on the page, never raised into Tk
            rows = e
        try:
            facts = self.engine_look()
        except Exception as e:  # noqa: BLE001 - the group is left out, the list stays
            LOG.warning("the translation program's facts could not be read: %s", type(e).__name__)
            facts = None
        return rows, facts

    def _poll(self) -> None:
        if not self.winfo_exists():
            return
        if not self._result:
            self.after(POLL_MS, self._poll)
            return
        self._found(self._result.pop())

    def _found(self, found: tuple[list[devices.StageDevice] | Exception, devices.EngineFacts | None]) -> None:
        rows, facts = found
        self.again_btn.configure(state="normal")
        self.state_var.set("")
        for cell in self._cells:
            cell.destroy()
        self._cells = []
        self.shown_rows = []
        self._engine_group(facts)
        if isinstance(rows, Exception):
            self.rows = []
            self.state_var.set(_("Could not look: {error}").format(error=type(rows).__name__))
            return
        self.rows = rows
        # (a GPU the engine could not use: the group says it, with the engine's reason - not the translator's row too)
        said = facts is not None and facts.why == devices.WHY_GPU_UNUSABLE
        unusable = devices.gpu_unusable_note() if said else ""
        for n, r in enumerate(rows, start=1):
            note = "" if said and r.stage == "translate" and r.note == unusable else r.note
            shown = (_(STAGE_NAMES[r.stage]), r.where(), "\n".join(r.models), note)
            self.shown_rows.append(shown)
            self._row(n, shown)
        notes = first_notes()
        if facts is not None and facts.kind == "vulkan":  # (the translation program's Vulkan build: any graphics card)
            notes.append(_(devices.VULKAN_NOTE))
        # (the judgement at the start: short, and what went to the processor; the translator's failure in the group)
        planned = devices.plan_text(translator=facts is None)
        if planned:
            notes.append(planned)
        self.note_var.set(in_lines("\n".join(notes), self.width))

    def _engine_group(self, facts: devices.EngineFacts | None) -> None:
        """The translation program's group drawn anew from *facts* (`devices.engine_rows`): its heading, then a row
        each - what, and what it is with its note in grey under it; nothing without facts."""
        for cell in self._engine_cells:
            cell.destroy()
        self._engine_cells = []
        self.facts = facts
        self.engine_rows = devices.engine_rows(facts) if facts is not None else []
        if not self.engine_rows:
            return
        head = ttk.Label(self.engine_box, text=in_lines(_(devices.ENGINE_GROUP), self.width, self.bold.name),
                         font=self.bold, justify="left")
        head.grid(row=0, column=0, columnspan=2, sticky="nw", pady=(0, 4))
        self._engine_cells.append(head)
        first, second = (w - LABEL_PAD for w in self.engine_widths)
        for n, (what, value, note) in enumerate(self.engine_rows, start=1):
            pad = (4, 0) if n > 1 else (0, 0)
            name = ttk.Label(self.engine_box, text=in_lines(what, first), justify="left")
            name.grid(row=n, column=0, sticky="nw", padx=(0, GAP), pady=pad)
            cell = ttk.Frame(self.engine_box)
            cell.grid(row=n, column=1, sticky="nw", pady=pad)
            ttk.Label(cell, text=in_lines(value, second), justify="left").pack(anchor="w")
            if note:
                ttk.Label(cell, text="\n".join(in_lines(line, second) for line in note.splitlines()), justify="left",
                          foreground=theme.colour("note")).pack(anchor="w")
            self._engine_cells += [name, cell]

    def _row(self, n: int, shown: tuple[str, str, str, str]) -> None:
        """A stage's row: its name, where it runs, and the models that run there, a line each, with the note under them
        in grey."""
        stage, where, models, note = shown
        pad = (6, 0) if n > 1 else (0, 0)
        name = ttk.Label(self.table, text=in_lines(stage, self.widths[0] - LABEL_PAD), justify="left")
        name.grid(row=n, column=0, sticky="nw", padx=(0, GAP), pady=pad)
        runs = ttk.Label(self.table, text=in_lines(where, self.widths[1] - LABEL_PAD), justify="left")
        runs.grid(row=n, column=1, sticky="nw", padx=(0, GAP), pady=pad)
        cell = ttk.Frame(self.table)
        cell.grid(row=n, column=2, sticky="nw", pady=pad)
        if models:
            ttk.Label(cell, text=in_lines(models, self.widths[2] - LABEL_PAD), justify="left").pack(anchor="w")
        if note:
            ttk.Label(cell, text=in_lines(note, self.widths[2] - LABEL_PAD), justify="left",
                      foreground=theme.colour("note")).pack(anchor="w")
        self._cells += [name, runs, cell]

    def shown(self) -> None:
        """The page came to the front: it looks the first time."""
        if not self.looked:
            self.refresh()
