"""The setup window of an installed package (TRIAL, `packaged.packaged`; `package_setup`): shown at the start, after the
legal notice and before the viewer is chosen, whenever the OCR models, the lettering fonts or the translation model the
target language needs are missing - a package comes without them, and without install.cmd.

One window says it all, in the window's language: the language to translate into ("To:", as the program chose it;
another one shows the translation model and the size it needs), the OCR models with their licence (CC BY-NC-SA 4.0,
non-commercial use only: its address, Open, and a tick of its own), the lettering fonts, the layout model and LaMa with
their licences where this computer's GPU runs them (`package_setup.missing_page_models`), the translation model as the
window offers it elsewhere (`model_switch.offer_text`) with PLaMo's licence in the words of its own dialog
(`translator_model.LICENCE_TEXT`, its addresses and its tick) when it was not agreed to yet, the total download and the
room it needs on the disk, then one button that downloads everything (`package_setup.SetupRun`: setup_models.py in a
process of its own) with how far it is and Cancel, and Quit. No tick is ticked beforehand, and the button waits for
every tick that is needed; PLaMo's agreement is recorded on that button only (`translator_install.record_agreement`, as
the translation model's window records it). A download that was stopped or failed leaves the window open with the
reason and Try again, which goes on from where it stopped; the window closes by itself once everything is there
(``done``). The page with the texts scrolls on a screen too low for it (`fitting.ScrolledPage`); the ticks are not on
it but in the part of the window that never scrolls, right above the totals and the button, each naming the licence it
agrees to: they always show with the button that waits for them, also during a download (then not to be changed).
Everything works by the keyboard (Tab, Space, Return: the page's Open buttons, the ticks, the button, Quit), and the
window stays responsive during a download (the run is in a thread of its own; its lines come through a queue)."""

from __future__ import annotations

import os
import queue
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import ttk
from typing import Any, Callable

from ... import package_setup
from ... import translator_install as tinstall
from ...i18n import _
from ..constants import LANGUAGES
from ..layout import fit_combobox, frame_extents, give_icons, place_window, work_area
from ..model_switch import offer_text
from .caches import WARNING_CHARS, in_lines
from .fitting import ScrolledPage, wheel_scrolls
from .translator_model import LICENCE_TEXT, URL_CHARS

POLL_MS = 100  # how often the window looks at what the download said
LEAST_LINES = 4  # the page keeps at least so many lines on a screen too low for the rest of the window

TITLE = "Setting up TASlation"
INTRO = "To read and translate pages, TASlation needs to download these files to this computer:"
OCR_TEXT = ("OCR models, which read the Japanese on the pages (about {size} MB). They are free for non-commercial use "
            "only; their licence is CC BY-NC-SA 4.0:")
OCR_TICK = "I agree to the licence of the OCR models (CC BY-NC-SA 4.0)."
PLAMO_TICK = ("I am 18 or older, or have a parent's or guardian's consent, and I agree to the PLaMo Community "
              "License.")
PAGES_TEXT = ("Two models that find and erase lettering on the drawing, for this computer's graphics card (about "
              "{size} MB): comic-text-and-bubble-detector, tagged Apache-2.0, and LaMa, MIT. Neither says where its "
              "training images come from. TASlation also works without them.")
FONTS_TEXT = "Lettering fonts: Noto Sans and Comic Neue (about {size} MB), under the SIL Open Font License."
TOTALS = "About {size} GB to download; it needs about {room} GB of room on the disk ({free} GB free now)."
DOWNLOADING = "Downloading: {done} of {total} GB"
STOPPED = "Stopped. What was downloaded is kept: Try again goes on from there."
FAILED = ("The download did not finish. Check the network and the disk space, then press Try again: it goes on from "
          "where it stopped.")
NO_ROOM = "There is too little room on the disk for the download. Free some space first."
REFUSED = ("A file could not be downloaded: its publisher's server refused the download or no longer has this file. "
           "Trying again will not help: update TASlation (a newer version names the current file), or look at the "
           "project's issues page.")
REASONS = {"cancelled": STOPPED, "no_room": NO_ROOM, "refused": REFUSED}


def shown_language(language: str) -> str:
    """A target language as the "To:" box shows it (as `app.shown_target`)."""
    return _(language) if language in LANGUAGES else language


def open_address(url: str) -> None:
    """*url* handed to the person's own browser (the program the system has for it), at their click on Open:
    TASlation's process makes no connection. On Windows the browser's window is meant to show (os.startfile, listed
    in tests/test_no_console.py's MEANT_TO_SHOW); elsewhere ``open`` or ``xdg-open`` hands it on with nothing of its
    own to show (its standard handles to nowhere)."""
    try:
        if sys.platform == "win32":
            os.startfile(url)  # type: ignore[attr-defined]  # noqa: S606 - a licence's address, at a click
        else:
            import subprocess

            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", url], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        pass


class SetupDialog(tk.Toplevel):
    """The setup window (see the module's notes). *settings*: the window's (their models and data folders and
    ``translator_model``); *language*: the target language the program chose. ``done`` turns True once everything
    reading needs is there (the start goes on, with ``language``, which the person may have changed); Quit, or closing
    the window while nothing downloads, leaves it False (nothing starts). *show* False keeps it off the screen (the
    tests); *make_run* makes the download (``(language, ocr_agreed, plamo_agreed, page_models) -> SetupRun``: the
    tests' stand-in); *opener* opens a licence's address (`open_address`)."""

    def __init__(self, master: tk.Misc, settings: Any, language: str, show: bool = True,
                 make_run: Callable[..., Any] | None = None, opener: Callable[[str], None] | None = None):
        super().__init__(master)
        self.withdraw()  # (measured and placed before it first shows)
        self.settings = settings
        self.language = language or "English"
        self.make_run = make_run or self._new_run
        self.opener = opener or open_address
        self.done = False
        self.running = False
        self.tried = False  # a download ended without everything: the button is Try again
        self.outcome: tinstall.Outcome | None = None
        self.run_now: Any = None
        self.lines: list[str] = []  # what the progress line said (for the tests)
        self.needs = package_setup.Needs(self.language)
        self._events: queue.Queue = queue.Queue()
        self.ocr_var = tk.BooleanVar(self, value=False)
        self.plamo_var = tk.BooleanVar(self, value=False)
        self.ocr_box: ttk.Checkbutton | None = None
        self.plamo_box: ttk.Checkbutton | None = None
        self.open_btns: list[ttk.Button] = []
        self.title(_(TITLE))
        self.resizable(False, False)
        font = tkfont.nametofont("TkDefaultFont")
        self.text_width = WARNING_CHARS * max(1, font.measure("0"))
        self._line = max(1, int(font.metrics("linespace")))
        frm = ttk.Frame(self, padding=14)
        frm.pack(fill="both", expand=True)
        top = ttk.Frame(frm)
        top.pack(side="top", fill="x", pady=(0, 8))
        ttk.Label(top, text=_("To:")).pack(side="left")
        self._languages = LANGUAGES + ([self.language] if self.language not in LANGUAGES else [])
        shown = [shown_language(name) for name in self._languages]
        self.lang_box = ttk.Combobox(top, state="readonly", values=shown, height=16)
        fit_combobox(self.lang_box, shown, max_chars=40)
        self.lang_box.current(self._languages.index(self.language))
        self.lang_box.pack(side="left", padx=(6, 0))
        self.lang_box.bind("<<ComboboxSelected>>", lambda _e: self._on_language())
        # the page with the texts, made here (the keyboard reaches it first) and packed after the rows below it, so
        # that they always show
        self.page = ScrolledPage(frm)
        self.body = ttk.Frame(self.page.canvas)
        # the ticks, under the page and never scrolled with it: made after the page and before the buttons, so that
        # the keyboard reaches them between the two (packed by `_render`, right above the totals, when one is asked)
        self.ticks = ttk.Frame(frm)
        btns = ttk.Frame(frm)
        btns.pack(side="bottom", fill="x", pady=(12, 0))
        self.go_btn = ttk.Button(btns, command=self._go, default="active")  # (made first: the keyboard reaches it
        self.quit_btn = ttk.Button(btns, text=_("Quit"), command=self._quit_or_cancel)  # before Quit)
        self.quit_btn.pack(side="right")
        self.go_btn.pack(side="right", padx=(0, 6))
        self.reason = ttk.Label(frm, justify="left")
        self.reason.pack(side="bottom", anchor="w", fill="x", pady=(6, 0))
        self.bar = ttk.Progressbar(frm, mode="determinate", maximum=1000)
        self.bar.pack(side="bottom", fill="x", pady=(4, 0))
        self.progress = ttk.Label(frm, justify="left")
        self.progress.pack(side="bottom", anchor="w", pady=(8, 0))
        self.totals = ttk.Label(frm, justify="left")
        self.totals.pack(side="bottom", anchor="w", pady=(10, 0))
        self.page.pack(side="top", fill="both", expand=True)
        self.page.hold(self.body)
        self.protocol("WM_DELETE_WINDOW", self._quit_or_cancel)
        self.bind("<Return>", self._return)
        self.bind("<Escape>", lambda _e: self._cancel_download())
        self.bind("<MouseWheel>", lambda e: wheel_scrolls(self.page, e))
        self.bind("<FocusIn>", self._focus_in, add="+")
        self._render()
        if show:
            give_icons(self)  # (before the window, it has a taskbar button of its own)
            place_window(self, None)
            self.deiconify()
            try:
                self.grab_set()
                self.focus_force()
            except tk.TclError:
                pass
            self._first_focus().focus_set()

    # ------------------------------------------------------------------ what is shown
    def _render(self) -> None:
        """The page for what translating into the chosen language needs (`package_setup.needs`, looked at afresh), the
        totals, the button."""
        self.needs = package_setup.needs(self.settings, self.language)
        for child in (*self.body.winfo_children(), *self.ticks.winfo_children()):
            child.destroy()
        self.ocr_box = self.plamo_box = None
        self.open_btns = []
        width, needs = self.text_width, self.needs
        self._label(self.body, _(INTRO))
        if needs.ocr:
            self._label(self.body, _(OCR_TEXT).format(size=round(needs.ocr_bytes / 1e6)), pady=(10, 0))
            self._address(self.body, package_setup.OCR_LICENCE_URL)
            self.ocr_box = ttk.Checkbutton(self.ticks, variable=self.ocr_var, command=self._sync,
                                           text=in_lines(_(OCR_TICK), width))
            self.ocr_box.pack(anchor="w")
        if needs.fonts:
            self._label(self.body, _(FONTS_TEXT).format(size=max(1, round(needs.font_bytes / 1e6))), pady=(10, 0))
        if needs.pages:
            self._label(self.body, _(PAGES_TEXT).format(size=round(needs.page_bytes / 1e6)), pady=(10, 0))
        if needs.switch is not None:
            self._label(self.body, offer_text(needs.switch), pady=(10, 0))
            if needs.plamo_licence:
                self._label(self.body, _(LICENCE_TEXT), pady=(10, 0))
                self._label(self.body, _("The full licence, in English and in Japanese:"), pady=(10, 2))
                for url in tinstall.PLAMO_LICENCE_URLS:
                    self._address(self.body, url)
                self.plamo_box = ttk.Checkbutton(self.ticks, variable=self.plamo_var, command=self._sync,
                                                 text=in_lines(_(PLAMO_TICK), width))
                self.plamo_box.pack(anchor="w", pady=(4 if self.ocr_box is not None else 0, 0))
        else:
            self._label(self.body, _("The translation model for {language} is installed already.").format(
                language=shown_language(self.language)), pady=(10, 0))
        if self.ocr_box is not None or self.plamo_box is not None:  # (right above the totals)
            self.ticks.pack(side="bottom", anchor="w", fill="x", pady=(10, 0), after=self.totals)
        else:  # (none asked: no room kept for them)
            self.ticks.pack_forget()
        if needs.empty:
            self.totals.configure(text="")
        else:
            free = f"{needs.free_gb:.1f}" if needs.free_gb is not None else "-"
            self.totals.configure(text=in_lines(_(TOTALS).format(size=f"{needs.download_gb:.1f}",
                                                                 room=f"{needs.room_gb:.1f}", free=free), width))
        if needs.too_little_room and not self.reason.cget("text"):
            self.tell(_(NO_ROOM))
        self._name_quit()
        self._sync()
        self._fit()

    def _name_quit(self) -> None:
        """The other button: Quit while TASlation cannot start without what is missing, else Close (it starts without
        the layout model and LaMa)."""
        if not self.running:
            self.quit_btn.configure(text=_("Close") if self._goes_on() else _("Quit"))

    def _goes_on(self) -> bool:
        return self.needs.ready and not self.needs.empty

    def _label(self, master: tk.Misc, text: str, pady: tuple[int, int] = (0, 0)) -> ttk.Label:
        label = ttk.Label(master, text=in_lines(text, self.text_width), justify="left")
        label.pack(anchor="w", pady=pady)
        return label

    def _address(self, master: tk.Misc, url: str) -> None:
        """A licence's address: a read-only line that can be copied, and Open, which hands it to the browser."""
        row = ttk.Frame(master)
        row.pack(anchor="w", fill="x", pady=(2, 0))
        field = ttk.Entry(row, width=URL_CHARS)
        field.insert(0, url)
        field.configure(state="readonly")
        field.pack(side="left")
        button = ttk.Button(row, text=_("Open"), command=lambda: self.opener(url))
        button.pack(side="left", padx=(6, 0))
        self.open_btns.append(button)

    def tell(self, text: str) -> None:
        """The reason line (empty: none)."""
        self.reason.configure(text=in_lines(text, self.text_width) if text else "")
        self._fit()

    def _must(self) -> list[tk.BooleanVar]:
        """The ticks the button waits for: the OCR models' licence and PLaMo's, where they are asked."""
        must = []
        if self.needs.ocr:
            must.append(self.ocr_var)
        if self.needs.plamo_licence:
            must.append(self.plamo_var)
        return must

    def _sync(self) -> None:
        """The button's words and whether it can be pressed."""
        must = self._must()
        if self.needs.empty:
            text, ready = _("OK"), True
        else:
            text = _("Try again") if self.tried else _("Agree and download") if must else _("Download")
            ready = all(var.get() for var in must)
        self.go_btn.configure(text=text, state="normal" if ready and not self.running else "disabled")

    def _first_focus(self) -> tk.Misc:
        """Where the keyboard starts: the first tick asked for, else the button."""
        for box in (self.ocr_box, self.plamo_box):
            if box is not None:
                return box
        return self.go_btn

    def _focus_in(self, event: tk.Event) -> None:
        if self.page.holds(event.widget):  # (a part of the page reached by the keyboard comes into sight)
            self.page.show(event.widget)

    def _fit(self) -> None:
        """The page no taller than the work area of the primary monitor (where the window is placed at the start)
        leaves room for once the title bar, the border and the rest of the window are counted: it scrolls there."""
        try:
            self.update_idletasks()
            _left, top, _right, bottom = work_area(self)
            border, caption = frame_extents(None)
            others = self.winfo_reqheight() - self.page.canvas.winfo_reqheight()
            self.page.limit = max(LEAST_LINES * self._line, bottom - top - caption - border - others)
            self.page.fit()
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ what the person does
    def _return(self, event: tk.Event) -> None:
        """Return: the button that has the keyboard, else the window's button."""
        if isinstance(event.widget, ttk.Button):
            if str(event.widget.cget("state")) != "disabled":
                event.widget.invoke()
            return
        self._go()

    def _on_language(self) -> None:
        index = self.lang_box.current()
        if index < 0 or self.running:
            return
        self.language = self._languages[index]
        self.tell("")
        self._render()

    def _go(self) -> None:
        """The button: the download of everything that is missing, after the ticks it waits for (PLaMo's agreement
        recorded here, on this press); OK when nothing is missing."""
        if self.running or str(self.go_btn.cget("state")) == "disabled":
            return
        needs = self.needs
        if needs.empty:
            self.done = True
            self.destroy()
            return
        if not all(var.get() for var in self._must()):
            return
        plamo = bool(needs.plamo_licence and self.plamo_var.get())
        if plamo:
            tinstall.record_agreement(Path(self.settings.state_dir), "window")
        self.running = True
        self.tried = True
        self.tell("")
        self.lang_box.configure(state="disabled")
        for box in (self.ocr_box, self.plamo_box):
            if box is not None:
                box.configure(state="disabled")
        self.quit_btn.configure(text=_("Cancel"), state="normal")
        self._sync()
        self._show_progress({"phase": "download", "done": 0, "total": needs.total_bytes})
        self.run_now = self.make_run(self.language, ocr_agreed=bool(needs.ocr and self.ocr_var.get()),
                                     plamo_agreed=plamo, page_models=bool(needs.pages))
        self.run_now.on_progress = self._events.put
        worker = threading.Thread(target=self._work, args=(self.run_now, needs.switch), name="taslation-setup",
                                  daemon=True)
        worker.start()
        self.after(POLL_MS, self._poll)

    def _new_run(self, language: str, ocr_agreed: bool = False, plamo_agreed: bool = False,
                 page_models: bool = False) -> Any:
        return package_setup.SetupRun(language, self.settings.models_dir, self.settings.state_dir,
                                      ocr_agreed=ocr_agreed, plamo_agreed=plamo_agreed, page_models=page_models,
                                      settings=self.settings)

    def _work(self, run: Any, switch: tinstall.Switch | None) -> None:
        try:
            outcome = run.run()
        except Exception as e:  # noqa: BLE001 - said as a download that did not finish
            outcome = tinstall.Outcome("failed", str(e))
        if outcome.state == "done" and switch is not None and switch.unneeded is not None:
            try:  # (the other translation model, no longer needed: as the window's offer removes it)
                tinstall.remove_model(switch.unneeded, self.settings.models_dir)
            except Exception:  # noqa: BLE001 - the model needed is there; what could not be removed stays
                pass
        self._events.put({"phase": "_end", "outcome": outcome})

    def _cancel_download(self) -> None:
        if self.running and self.run_now is not None:
            self.run_now.cancel()
            try:
                self.quit_btn.configure(state="disabled")  # (the window stays until the run has ended)
            except tk.TclError:
                pass

    def _quit_or_cancel(self) -> None:
        """Quit (nothing starts), or, while a download runs, Cancel: it stops, what came is kept, the window stays.
        With the layout model and LaMa alone missing it is Close: TASlation goes on without them, and the window does
        not come for them by itself again (`package_setup.note_offered`)."""
        if self.running:
            self._cancel_download()
            return
        self.done = self._goes_on()
        if self.done:
            package_setup.note_offered(self.settings.state_dir)
        self.destroy()

    # ------------------------------------------------------------------ how far the download is
    def _poll(self) -> None:
        try:
            while True:
                data = self._events.get_nowait()
                if data.get("phase") == "_end":
                    self._ended(data["outcome"])
                    return
                self._show_progress(data)
        except queue.Empty:
            pass
        except tk.TclError:  # (the window is going)
            return
        try:
            if self.winfo_exists():
                self.after(POLL_MS, self._poll)
        except tk.TclError:
            pass

    def _show_progress(self, data: dict[str, Any]) -> None:
        phase = data.get("phase")
        done, total = float(data.get("done") or 0), float(data.get("total") or 0)
        if phase == "download" and total:
            text = _(DOWNLOADING).format(done=f"{done / 1e9:.1f}", total=f"{total / 1e9:.1f}")
            if str(self.bar.cget("mode")) != "determinate":
                self.bar.stop()
                self.bar.configure(mode="determinate")
            self.bar.configure(value=1000 * min(1.0, done / total))
        elif phase == "check":
            text = _("Checking the download...")
            if str(self.bar.cget("mode")) != "indeterminate":
                self.bar.configure(mode="indeterminate")
                self.bar.start(15)
        else:
            return
        if not self.lines or self.lines[-1] != text:
            self.lines.append(text)
        self.progress.configure(text=text)

    def _ended(self, outcome: tinstall.Outcome) -> None:
        """The download ended: the window closes when everything is there, else it stays with the reason and Try
        again."""
        self.running = False
        self.run_now = None
        self.outcome = outcome
        try:
            self.bar.stop()
            self.bar.configure(mode="determinate", value=0)
        except tk.TclError:
            pass
        left = package_setup.needs(self.settings, self.language)
        if outcome.state == "done" and left.ready:
            if left.pages:  # (those two did not come: TASlation starts without them, File > Download model has them)
                package_setup.note_offered(self.settings.state_dir)
            self.done = True
            self.destroy()
            return
        self.progress.configure(text="")
        self.lang_box.configure(state="readonly")
        self.quit_btn.configure(state="normal")
        self.reason.configure(text="")
        self._render()  # (what is still missing, and what is left to download of it)
        for box in (self.ocr_box, self.plamo_box):
            if box is not None:
                box.configure(state="normal")
        self.tell(_(REASONS.get(outcome.state, FAILED)))
        if self.winfo_viewable():  # (the keyboard on Try again; never for a window off the screen)
            self.go_btn.focus_set()


__all__ = ["SetupDialog", "open_address", "shown_language"]
