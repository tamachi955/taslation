"""The window's status line (said again in the window's language after a switch; a `taslation.messages.Message` is
rendered with the message catalog of that language), the strips over the page (the setup banner and the band,
`banner`), and the signs of a running job:
the busy badge on the page, the progress bar beside Stop and the title - the bar and the title only once a job has
run for `BUSY_SIGNS_S`, so a page that comes from the cache at once does not make the window flicker."""

from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from .. import osys, protect
from ..i18n import _, current
from ..messages import FOLLOW_UPS, JOINER, Message
from ..pipeline import summary as page_summary
from ..regions import PageResult
from ..render.shaping import letter_by_letter
from ..systemtexts import for_system
from . import status_slot, trouble
from .banner import BAND_COLOURS, NOTICE_COLOURS, PROBLEM_COLOURS, SetupBanner, Strip, busy_title, is_notice
from .constants import READY
from .constants import APP_TITLE
from .progress import busy_line, rendered

BUSY_SIGNS_S = 0.3  # a job shows the busy title and bar after this long (a page from the cache is done before)
# a session that saves nothing (`protect.hold`: no secret store answered, Linux and macOS alone): the banner's notice
KEYRING_LINUX = ("No keyring answered (the desktop's Secret Service: GNOME Keyring, KWallet or KeePassXC), so TASlation "
                 "saves nothing this session: its translations stay in memory and are gone when TASlation closes. "
                 "Translations saved earlier are not shown and stay as they are; start or unlock the keyring, then "
                 "start TASlation again.")
KEYRING_MACOS = ("The login keychain did not answer, so TASlation saves nothing this session: its translations stay in "
                 "memory and are gone when TASlation closes. Translations saved earlier are not shown and stay as they "
                 "are; unlock the keychain, or allow TASlation when macOS asks, then start TASlation again.")


# Linux and macOS: no font here has the letters of a language the window shows or letters (`font_lines`)
NO_FONT = ("No font on this computer has the letters of {language}, so they show as empty boxes: install one that has "
           "them (such as Noto Sans CJK or Noto Sans Thai), then start TASlation again.")
# the window's languages by the English names of their scripts' languages (the line about the window's own language is
# said in English: its own words would be empty boxes too)
WINDOW_LANGUAGE_NAMES = {"ja": "Japanese", "zh": "Chinese (Simplified)", "zh-tw": "Chinese (Traditional)",
                         "ko": "Korean", "th": "Thai", "ru": "Russian", "vi": "Vietnamese"}


def font_lines(window_language: str, target: str, fonts_dir: Any = None) -> list[str]:
    """(Linux, macOS) The banner's lines for a language whose letters no font here has (`NO_FONT`): the window's own
    (the side panes' font, `panes.letters_missing`: said in English) and the target language's (the lettering's,
    `render.fonts.letters_missing`: in the window's language). [] on Windows, whose fonts have them all."""
    if osys.family() == osys.WINDOWS:
        return []
    from .. import panes
    from ..render import fonts

    lines = []
    if panes.letters_missing(window_language):
        lines.append(NO_FONT.format(language=WINDOW_LANGUAGE_NAMES.get(window_language, window_language)))
    if target and fonts.letters_missing(target, fonts_dir):
        line = _(NO_FONT).format(language=_(target))
        if line not in lines:
            lines.append(line)
    return lines


def keyring_line() -> str:
    """The notice of a session that saves nothing (`protect.hold`), in the window's language and this system's words
    (macOS: the login keychain; Linux and another system: the desktop's keyring); "" while the session saves."""
    if not protect.held():
        return ""
    return _(KEYRING_MACOS if osys.family() == osys.MACOS else KEYRING_LINUX)


def _shown(value: Any) -> Any:
    """A status line's value in the window's language: a Message rendered, an error by the Message it carries."""
    if isinstance(value, Message):
        return rendered(value)
    carried = getattr(value, "message", None) if isinstance(value, BaseException) else None
    return rendered(carried) if isinstance(carried, Message) else value


def _alone(message: Message) -> Message:
    """*message* without its follow-ups (the params that bring them cleared)."""
    quiet = {param for param, _code in FOLLOW_UPS.get(message.code, ())}
    return Message(message.code, {k: ("" if k in quiet else v) for k, v in message.params.items()})


class StatusMixin:
    """The status line, the strips over the page, the busy badge and the progress bar. A part of `app.App` (no
    `__init__`: the state it uses is made by `App.__init__`; the other parts are reached through ``self``)."""

    # ------------------------------------------------------------------ the status line
    def _wrap_status(self) -> None:
        """A long status line takes two lines instead of being cut (the guard's warning, at the right, takes at most
        half the width)."""
        try:
            width = self.status_bar.winfo_width() - 16
        except tk.TclError:
            return
        if width < 120:
            return
        self._wrap(self.guard_label, width // 2)
        guard = self.guard_label.winfo_reqwidth() + 12 if self.guard_var.get() else 0
        self._wrap(self.status_label, width - guard - 106)  # the busy bar's place: 90 px and its padding

    def status(self, text: str | Message | Callable[[], str]) -> None:
        """The status line: *text*, a Message in the window's language, or what a callable gives in the window's
        language (each asked again after a language switch); the right side pane shows it (`seethrough.right_rows`)."""
        if isinstance(text, Message):
            message = text
            text = lambda: rendered(message)  # noqa: E731 - said again after a language switch
        render = text if callable(text) else None
        line = render() if render is not None else str(text)
        self._status_render, self._status_key, self._status_page = render, None, None
        self.status_var.set(line)

    def say(self, key: str | Message, /, **values: Any) -> None:
        """The status line *key* in the window's language with *values* filled in (said again after a switch; a
        value that is a Message, or an error that carries one, in the window's language too). *key* may be a
        Message: it is rendered with the message catalog of the window's language."""
        if isinstance(key, Message):
            self.status(key)
            return
        self.status(lambda: _(key).format(**{k: _shown(v) for k, v in values.items()}) if values else _(key))
        self._status_key = key

    def _page_status(self, text: str | Message | Callable[[], str], page: Any) -> None:
        """`status` for a line about one page (a page's summary, a page job stopped): *page* is the frame of that
        page, and the line goes as soon as the viewer's frame is of another page (`_status_follows_page`)."""
        self.status(text)
        self._status_page = page

    def _job_line(self, render: Callable[[], str]) -> None:
        """The status line of the page job at work (its progress, a request that is slow): about the page the job
        reads (`_job_frame`), so it goes while the viewer shows another page (`_status_follows_page`)."""
        self.status_var.set(render())
        self._status_render, self._status_key = render, None
        self._status_page = self._job_frame
        self._status_follows_page()

    def _font_note(self) -> str:
        """After the page summary: the series sheet suggests a lettering font this computer lacks."""
        if self.pipeline is None:
            return ""
        name, file = self.pipeline.font_status()
        return _(" - the suggested font \"{font}\" is not installed").format(font=name) if name and file is None else ""

    @staticmethod
    def _summary(result: PageResult, review: bool = True) -> str:
        """A finished page's line in the window's language: `pipeline.summary` (the bubbles from the cache or
        translated, the regions to review - with *review* -, what went wrong),
        rendered with the message catalog; last, how many of its lines are still without a translation, which F5 asks
        for again (`pipeline.summary` says only what was done)."""
        head = page_summary(result)
        lines = [rendered(_alone(head)), *(rendered(s) for s in head.sentences()[1:]
                                           if review or s.code != "pipeline.to_review")]
        waiting = sum(1 for r in result.regions if r.status == "untranslated")
        if waiting and result.fingerprints:
            lines.append(_("{n} line(s) not translated yet: press Translate.").format(n=waiting))
        return JOINER.join(lines)

    def _page_line(self, result: PageResult) -> str:
        """`_summary` with the regions to review, in either role: Review > Check translations (page)... lists them in
        Reader mode too (the right pane's plate of the lines worth a look opens it there)."""
        return self._summary(result)

    def _normal_status(self) -> None:
        """The status line of the normal window: the page on show, else the viewer, else ready."""
        result = self.last_result
        if result is not None and self._result_on_show():
            self._page_status(lambda: self._page_line(result) + self._font_note(), result.original)
        elif self.selected is not None:
            self.say("Viewer: {title}", title=self.selected.title)
        else:
            self.say(READY)

    # ------------------------------------------------------------------ the strips over the page
    def _build_strips(self) -> None:
        """Between the toolbar and the page of the hidden window: the setup banner and the band, each away while it has
        nothing to say (the right side pane says the banner's lines: `seethrough.right_rows`)."""
        self.strips = ttk.Frame(self)
        self.strips.pack(fill="x")
        self.setup_banner = SetupBanner(self.strips)
        self.scan_band = Strip(self.strips, BAND_COLOURS, pad=(12, 6))
        self._bars = (*getattr(self, "_bars", ()), self.strips)

    def _place_strip(self, strip: tk.Widget, shown: bool) -> None:
        """Put *strip* on the screen (the banner above the band) or take it away."""
        if not shown:
            if strip.winfo_manager():
                strip.pack_forget()
                if not self.strips.pack_slaves():  # Tk keeps a frame's size when its last slave goes: shrink it
                    self.strips.configure(height=1)
            return
        if strip.winfo_manager():
            return
        order = [s for s in (self.setup_banner, self.scan_band) if s is not None]
        later = [s for s in order[order.index(strip) + 1:] if s.winfo_manager()] if strip in order else []
        if later:
            strip.pack(fill="x", side="top", before=later[0])
        else:
            strip.pack(fill="x", side="top")

    def _show_banner(self) -> None:
        """The setup banner: the problems and notices of the last setup check, in the window's language, each with the
        button that fixes it where the window can (`trouble.setup_button`: Start translator again, Download model);
        then what keeps the window from reading the viewer, with its button (`trouble.viewer_trouble`, `_trouble`:
        Choose viewer, Show viewer); the translator on the processor (`_on_cpu`, with Close);
        a target language whose script this computer cannot shape (`render.shaping.letter_by_letter`, with Close:
        once a session). In see-through mode, where the window is never on the screen, the same lines come in the
        right side pane (``_see_banner_rows``, `seethrough.right_rows`) with their buttons first in File
        (`see_menu.banner_actions`, `groups.file_entries`) - or, with that pane switched off or hidden a while for
        lack of room beside the page (`seethrough.right_says`, `seethrough.room_tick`), in a dialog of their own
        (`see_menu.show_banner`)."""
        rows: list[tuple[str, tuple[str, str], Any]] = [
            (trouble.setup_line(m), NOTICE_COLOURS if is_notice(m) else PROBLEM_COLOURS, trouble.setup_button(self, m))
            for m in self._health]
        kind = getattr(self, "_trouble", None)
        # (see-through mode: no line asks to choose a viewer - the chooser comes by itself)
        hidden = getattr(self, "_see_hidden", False)
        if kind is not None and not (hidden and trouble.TROUBLE_ACTIONS[kind] == trouble.CHOOSE):
            rows.append((trouble.trouble_line(kind), PROBLEM_COLOURS,
                         trouble.action_button(self, trouble.TROUBLE_ACTIONS[kind])))
        seconds = getattr(self, "_on_cpu", None)
        if seconds:
            rows.append((trouble.cpu_line(seconds), NOTICE_COLOURS, (_("Close"), self._close_cpu_line)))
        held = keyring_line()  # (a session that saves nothing, Linux and macOS: once, until closed)
        if held and not getattr(self, "_held_closed", False):
            rows.append((held, NOTICE_COLOURS, (_("Close"), self._close_held_line)))
        target = getattr(self, "lang_var", None)
        language = target.get().strip() if target is not None else ""
        closed = getattr(self, "_fonts_closed", set())
        settings = getattr(self, "settings", None)
        for line in font_lines(current(), language, getattr(settings, "fonts_dir", None)):  # (Linux, macOS)
            if line not in closed:
                rows.append((line, NOTICE_COLOURS, (_("Close"), lambda line=line: self._close_font_line(line))))
        if not getattr(self, "_unshaped_closed", False) and letter_by_letter(language):  # (`render.shaping`)
            # (install.cmd on Windows; on Linux and macOS install.sh in a terminal: `systemtexts.for_system`)
            rows.append((_(for_system("Lettering in {language} cannot be shaped on this computer: its letters are drawn one by one, so conjuncts and vowel signs come out wrong. Run install.cmd again to install what is missing.")).format(
                language=_(language)), NOTICE_COLOURS, (_("Close"), self._close_unshaped_line)))
        self.setup_banner.show_rows(rows)
        self._place_strip(self.setup_banner, bool(rows))
        if hidden and getattr(self, "_see_through", None) is not None:  # (the right pane, or a dialog: `see_menu`)
            from . import see_menu, seethrough

            self._see_banner_rows = list(rows)
            see_menu.show_banner(self, [] if seethrough.right_says(self) else rows)

    def _close_cpu_line(self) -> None:
        """The processor's notice closed: not said again this session."""
        self._on_cpu = None
        self._show_banner()

    def _close_font_line(self, line: str) -> None:
        """A line about a language no font here has closed: not said again this session."""
        self._fonts_closed = {*getattr(self, "_fonts_closed", set()), line}
        self._show_banner()

    def _close_held_line(self) -> None:
        """The notice of a session that saves nothing closed: not said again this session."""
        self._held_closed = True
        self._show_banner()

    def _close_unshaped_line(self) -> None:
        """The notice that the target language's lettering cannot be shaped closed: not said again this session."""
        self._unshaped_closed = True
        self._show_banner()

    def _watch_trouble(self, now: float | None = None) -> None:
        """What keeps the window from reading the viewer, looked at every `trouble.TROUBLE_LOOK_S` from the event pump
        (`trouble.viewer_trouble`: the state the viewer's parts keep, and whether its window is minimised); the
        banner follows when it changed."""
        now = time.monotonic() if now is None else now
        if now < getattr(self, "_trouble_due", 0.0):
            return
        self._trouble_due = now + trouble.TROUBLE_LOOK_S
        kind = trouble.viewer_trouble(self)
        if kind != getattr(self, "_trouble", None):
            self._trouble = kind
            self._show_banner()

    def _band_view(self) -> tuple[list[str], list[tuple[str, Callable[[], None]]]]:
        """What the band shows for its state (`_band`): the names that the pages read render in more than one way
        (`_offer_page_names`), with Check name spellings... (Review's entry, `groups.NAME_SPELLINGS`) and Close."""
        return ([_("{n} name(s) rendered in more than one way in the pages read so far.").format(
            n=self._band["page_names"])], [(_("Check name spellings..."), self.review_names),
                                           (_("Close"), self.close_band)])

    def _show_band(self) -> None:
        """The band for its state (`_band`; None: away)."""
        if self._band is None:
            self._place_strip(self.scan_band, False)
            self.scan_band.set([], ())
            return
        lines, buttons = self._band_view()
        self.scan_band.set(lines, buttons)
        self._place_strip(self.scan_band, True)

    # ------------------------------------------------------------------ a job running
    def _go_busy(self) -> None:
        """A worker job starts: the window shows it until the job is done (the title and the bar after
        `BUSY_SIGNS_S`, `_flush_busy`)."""
        self.busy = True
        self._busy_since = time.monotonic()
        self._progress = ""
        self._busy_signs = False
        self._set_busy(True)

    def _set_busy(self, busy: bool) -> None:
        """The buttons, the busy bar and the title follow the worker (once a job has run for `BUSY_SIGNS_S`); the
        busy band goes when it is done (unless a request waits for the models to load: it keeps saying so)."""
        waiting = self._queued is not None and not self.ready
        if busy:
            if self._busy_signs:
                self._show_busy_signs()
            elif waiting:
                self._show_progress(True)
            return
        self._busy_signs = False
        self.translate_btn["state"] = "normal"
        self.title(APP_TITLE)
        self._show_progress(waiting)
        if not waiting:
            self._hide_busy()

    def _flush_busy(self, now: float | None = None) -> None:
        """A job has run for `BUSY_SIGNS_S`: the title and the bar say so (asked from the event pump). The Reader's
        status slot is looked at here too (`status_slot.tick`)."""
        status_slot.tick(self, now)
        if not self.busy or self._busy_signs:
            return
        # a hair of tolerance: a monotonic timestamp plus 0.3 minus the timestamp can round below 0.3
        if (time.monotonic() if now is None else now) - self._busy_since >= BUSY_SIGNS_S - 1e-6:
            self._busy_signs = True
            self._show_busy_signs()

    def _show_busy_signs(self) -> None:
        self.translate_btn["state"] = "disabled"
        self.title(busy_title())
        self._show_progress(True)

    def _show_progress(self, shown: bool) -> None:
        """The bar next to Stop: running while a job runs, gone (its place kept) otherwise."""
        if shown and not self._bar_shown:
            self.progress_bar.pack(fill="x", expand=True)
            self.progress_bar.start(15)
        elif not shown and self._bar_shown:
            self.progress_bar.stop()
            self.progress_bar.pack_forget()
        self._bar_shown = shown

    def _busy_text(self) -> str:
        fill = self._fill
        return busy_line(self._progress, time.monotonic() - self._busy_since,
                         fill.filled - fill.mark if fill is not None else 0)

    def _show_badge(self) -> None:
        """The busy badge on the page area while the busy band is on (`_busy_shown`)."""
        self.canvas.set_busy(self._busy_text if self._busy_shown else None)

    def _hide_busy(self) -> None:
        self._busy_shown = False
        self.canvas.set_busy(None)
