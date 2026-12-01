"""The dialog when the translation program could not use the graphics card for a matter of the graphics driver
(`llama_server.driver_fault`: one of the CUDA runtime's words for a driver older than the CUDA build, in the reason
`llama_server.gpu_unusable` keeps - measured 2026-12-02 on a GTX 1660 Ti: the pinned CUDA build ended its start with
"CUDA error: the provided PTX was compiled with an unsupported toolchain." on driver 610.88 and ran on 621.47). The
engine serves the model on the processor for the rest of the session meanwhile (`Engine._serve_any`); the window shows
this dialog once in the session, at the start that found it - the session's first start of the engine, or a later one
(`ui.jobs.JobsMixin._tell_driver`) -, in place of the status line's one sentence (``ollama.gpu_unusable``); the
System page's group, the error log and the report keep the reason as before. Any other reason the GPU could not be
used (out of memory, the backend not installed, a server that ended without a CUDA error line) shows no dialog: the
status line says it, as before. There is no "do not show again": the dialog comes once a session while the fault
lasts, and no more once the driver runs the build (the GPU works, nothing is said).

TASlation's own box, as the start's dialog on the GPU's memory (`gpu_short.GpuShortDialog`: its warning icon, its lines
broken at `caches.WARNING_CHARS`, centred over the window, in front and modal; one that comes while the person is in
the book is shown without taking the keys - topmost over the viewer, a click gives it them: `seethrough.comes_quietly`,
`layout.show_by_itself`). It says, facts only: the graphics card could not be used for translation with the graphics
driver installed, the driver's version where NVML says it (`devices.nvml_driver_version`, read once a session: no
program is started for it), what to do - update the NVIDIA graphics driver through the NVIDIA app or NVIDIA's driver
download page, then start TASlation again; for the Vulkan build's words (`llama_server.driver_fault_kind` "vulkan",
not verified), update the graphics card's driver from the card's maker (`devices.driver_advice`; words only: nothing
is opened, no address, no network) -, that translation runs on the processor until then and is slower, and the
engine's reason line, small and grey, for a report. Two ways
out: Continue on the processor (it has the focus, so Return is it; Escape and closing the box are it too) and Quit
(the window closes).

The test suite's windows never meet it (their engines are stand-ins and their GPUs none); conftest's
`no_gpu_dialog_unless_asked` refuses it as it refuses the start's dialog."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Callable

from ...devices import DRIVER_ADVICE, driver_advice
from ...i18n import _
from .. import seethrough, theme
from ..layout import place_window, show_by_itself
from .caches import ICONS, WARNING_CHARS, in_lines
from .gpu_short import QUIT

# the 16 languages: `locales/features/gpu_driver.py` (DRIVER_ADVICE and DRIVER_ADVICE_ANY, the System page's too:
# `devices.engine_rows`; QUIT the start's dialog's, `locales/features/gpu_start.py`)
TEXT = "The graphics card could not be used for translation with the graphics driver installed."
VERSION = "Installed graphics driver: version {version}."
MEANWHILE = "Until then, translation runs on the processor, which is slower."
DETAILS = "Details: {reason}"
CONTINUE = "Continue on the processor"
SMALLER = 1  # points the details line is smaller than the dialog's text


class GpuDriverDialog(tk.Toplevel):
    """The dialog over *master* for a graphics card the translation program could not use with the driver installed:
    *reason* the engine's (`llama_server.gpu_unusable`), *version* the driver's ("" not known); *on_answer*(choice)
    once: "processor" (Continue on the processor, Return, Escape, the box closed) or "quit" - or "gone" when the box
    went without an answer (the window closed under it)."""

    def __init__(self, master: tk.Misc, reason: str, version: str, on_answer: Callable[[str], None]):
        super().__init__(master)
        app = master._root()
        # (with no viewer followed the box takes the keys as it shows; once a viewer is followed - the person in the
        # book - it is shown without taking them from it, `layout.show_by_itself`, as the start's dialog on the memory)
        self.quiet = getattr(app, "selected", None) is not None and seethrough.comes_quietly(app)
        if self.quiet:
            self.withdraw()
        self.title("TASlation")
        self.transient(master)
        self.resizable(False, False)
        self.on_answer = on_answer
        self.answered = ""
        self.reason, self.version = str(reason or ""), str(version or "")
        frm = ttk.Frame(self, padding=14)
        frm.pack(fill="both", expand=True)
        image, bitmap = ICONS["warning"]
        try:
            icon: tk.Widget = ttk.Label(frm, image=image)
        except tk.TclError:  # a Tk without its stock icons: its built-in bitmap
            icon = tk.Label(frm, bitmap=bitmap)
        icon.grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 12))
        width = WARNING_CHARS * max(1, tkfont.nametofont("TkDefaultFont").measure("0"))
        first = _(TEXT)
        if self.version:
            first += "\n" + _(VERSION).format(version=self.version)
        # (the CUDA build's words: update the NVIDIA driver; the Vulkan build's: the card's driver from its maker)
        advice = driver_advice(self.reason) or DRIVER_ADVICE
        self.message_text = "\n\n".join((first, _(advice), _(MEANWHILE)))
        ttk.Label(frm, text=in_lines(self.message_text, width), justify="left").grid(row=0, column=1, sticky="nw")
        self.details_text = _(DETAILS).format(reason=self.reason) if self.reason else ""
        self.small = tkfont.nametofont("TkDefaultFont").copy()  # (kept while the box lives)
        size = int(self.small.actual("size"))  # (points; a negative size is pixels)
        self.small.configure(size=max(6, size - SMALLER) if size > 0 else min(-8, size + SMALLER))
        if self.details_text:
            ttk.Label(frm, text=in_lines(self.details_text, width, self.small.name), justify="left", font=self.small,
                      foreground=theme.colour("note")).grid(row=1, column=1, sticky="nw", pady=(10, 0))
        btns = ttk.Frame(frm)
        btns.grid(row=2, column=0, columnspan=2, sticky="e", pady=(14, 0))
        self.processor_btn = ttk.Button(btns, text=_(CONTINUE), command=lambda: self.choose("processor"))
        self.quit_btn = ttk.Button(btns, text=_(QUIT), command=lambda: self.choose("quit"))
        for i, button in enumerate(self.buttons):
            button.pack(side="left", padx=(6 if i else 0, 0))
        default = self.buttons[0]  # (Continue on the processor)
        default.configure(default="active")
        self.bind("<Return>", self._on_return)
        self.bind("<Escape>", self._on_escape)
        self.protocol("WM_DELETE_WINDOW", lambda: self.choose("processor"))
        self.bind("<Destroy>", self._gone, add="+")
        if self.quiet:
            place_window(self, master)
            show_by_itself(self, master, default, quiet=True)
            try:
                self.grab_set()
            except tk.TclError:  # not on the screen (yet): no grab
                pass
            return
        default.focus_set()
        place_window(self, master)
        try:
            self.attributes("-topmost", True)
            self.lift()
            self.grab_set()
        except tk.TclError:  # not on the screen (yet): no grab
            pass

    @property
    def buttons(self) -> tuple[ttk.Button, ...]:
        """The dialog's buttons in their order."""
        return self.processor_btn, self.quit_btn

    def choose(self, choice: str) -> None:
        """The answer *choice* ("processor", "quit"): told once, and the box closes."""
        if self.answered:
            return
        self.answered = choice
        try:
            self.destroy()
        finally:
            self.on_answer(choice)

    def _on_return(self, _event: tk.Event | None = None) -> None:
        """Return presses the button that has the focus, the first (Continue on the processor) unless the person moved
        it."""
        try:
            focused = self.focus_get()
        except (KeyError, tk.TclError):
            focused = None
        buttons = self.buttons
        (focused if focused in buttons else buttons[0]).invoke()

    def _on_escape(self, _event: tk.Event | None = None) -> None:
        """Escape is Continue on the processor (the default: the translation goes on as it is)."""
        self.choose("processor")

    def _gone(self, event: tk.Event) -> None:
        """The box destroyed without an answer (the window closed under it): "gone", nothing more to do."""
        if event.widget is self and not self.answered:
            self.answered = "gone"
            self.on_answer("gone")
