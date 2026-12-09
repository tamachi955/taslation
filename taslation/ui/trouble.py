"""What stands in the way, with a button for what fixes it: the lines of the setup banner over the page each get one
button, which does what the line asks of the person where TASlation can do it for them (never a key or a click to the
viewer):

* the viewer (`viewer_trouble`, looked at by the event pump every `TROUBLE_LOOK_S`): the viewer closed - Choose
  viewer opens the Viewer list (`choose_viewer`; with the window hidden the viewer chooser, which comes by itself
  then too); the viewer's window minimised, or black - Show viewer (`show_viewer`: a minimised window shown
  again behind TASlation's, as choosing it does, `viewers.show_minimised`; else the viewer's window put in front of
  the others, not activated, so that the person can click the book and reload it).
* the setup (`health.check`'s Messages): the translation engine that did not start - Start translator again (the
  window's `restart_translator`); the translation model the language needs not installed - Download model
  (`ModelSwitchMixin.download_model`), with the window's own words for the line instead of "run install.cmd"
  (`setup_line`).
* the translator on the processor: one line at the start with about how long a page takes (`engine_compute`: where the
  engine's launch runs it - the processor by the settings, the judgement at the start, or a GPU the engine could not
  use; `cpu_line`), and again when the engine is found unable to use the GPU later in the session."""

from __future__ import annotations

import dataclasses
from typing import Any, Callable

from ..capture import lower_window, raise_window, window_exists, window_minimised
from ..i18n import _
from ..systemtexts import for_system
from .constants import VIEWER_BLACK, VIEWER_CLOSED, VIEWER_RESTORED
from .progress import code_of, rendered
from .viewers import show_minimised

TROUBLE_LOOK_S = 0.5  # how often the event pump looks at the viewer for the banner's line
LINES_PER_PAGE = 8  # a manga page's lines, about: what the seconds a page come from
CPU_SECONDS_PER_LINE = 4.0  # PLaMo 3 Translate 2B on a laptop's processor, about

CLOSED, MINIMISED, BLACK = "closed", "minimised", "black"
CHOOSE, SHOW = "choose", "show"
TROUBLE_ACTIONS = {CLOSED: CHOOSE, MINIMISED: SHOW, BLACK: SHOW}
# the engine did not start: Start translator again (a library of the system's missing: once it is installed)
DOWN_CODES = frozenset({"health.ollama_no_answer", "health.engine_library_missing"})
MODEL_CODES = frozenset({"translator.model_missing", "translator.other_model"})  # Download model


def viewer_trouble(window: Any) -> str | None:
    """What keeps TASlation from reading the viewer: `CLOSED`, `MINIMISED` or `BLACK`; None when nothing does (or no
    viewer is chosen yet and none was closed: the viewer chooser asks for one)."""
    win = getattr(window, "selected", None)
    if win is None:
        return CLOSED if getattr(window, "_viewer_closed", None) is not None else None
    if window_minimised(win.hwnd):
        return MINIMISED
    watch = getattr(window, "_black_watch", None)
    if watch is not None and getattr(watch, "told", False):
        return BLACK
    return None


def trouble_line(kind: str) -> str:
    """The banner's line for *kind*, in the window's language."""
    if kind == CLOSED:
        return _(VIEWER_CLOSED)
    if kind == MINIMISED:
        return _("The viewer's window is minimised, so TASlation cannot see the page.")
    return _(VIEWER_BLACK)


def action_button(window: Any, action: str) -> tuple[str, Callable[[], None]]:
    """The button for *action* (`CHOOSE`, `SHOW`), in the window's language."""
    if action == CHOOSE:
        return _("Choose viewer"), lambda: choose_viewer(window)
    return _("Show viewer"), lambda: show_viewer(window)


def setup_line(message: Any) -> str:
    """A setup check's line on the banner: the Message in the window's language, but for a missing translation model,
    which the window downloads itself (Download model), not install.cmd (nor install.sh off Windows)."""
    code, params = code_of(message), dict(getattr(message, "params", {}) or {})
    if code == "translator.model_missing":
        return _("The translation model for this language, {name}, is not installed. Press Download model to install it.").format(name=params.get("name", ""))
    if code == "translator.other_model":
        return _("The translation model for this language, {name}, is not installed; translating with {used} for now. Press Download model to install it.").format(
            name=params.get("name", ""), used=params.get("used", ""))
    return rendered(message)


def setup_button(window: Any, message: Any) -> tuple[str, Callable[[], None]] | None:
    """The button of a setup check's line: Start translator again, Download model, or none."""
    code = code_of(message)
    if code in DOWN_CODES:
        return _("Start translator again"), window.restart_translator
    if code in MODEL_CODES:
        return _("Download model"), window.download_model
    return None


# ------------------------------------------------------------------ what the buttons do
def choose_viewer(window: Any) -> None:
    """Choose viewer: the Viewer list opens (as a click on it), rescanned (its postcommand); in see-through mode,
    where the window is never on the screen, the viewer chooser (`see_menu.ViewerDialog`)."""
    if getattr(window, "_see_hidden", False):
        from . import see_menu, seethrough

        seethrough.asked(window)
        see_menu.open_viewer(window)
        return
    box = getattr(window, "window_box", None)
    if box is None:
        return
    try:
        box.focus_set()
        window.tk.call("ttk::combobox::Post", box)
    except Exception:  # noqa: BLE001 - (a list that cannot open: the person clicks it)
        pass


def show_viewer(window: Any) -> None:
    """Show viewer: a minimised viewer window shown again behind TASlation's (`viewers.show_minimised`); a viewer
    window that is there put in front of the other windows, not activated and no key pressed (`front`), so that the
    person can click the book (and reload it, when it stays black)."""
    win = getattr(window, "selected", None)
    if win is None or not window_exists(win.hwnd):
        return
    if window_minimised(win.hwnd):
        if show_minimised(window, win):
            window.status(lambda: _(for_system(VIEWER_RESTORED)).format(title=win.title))
        return
    front(win.hwnd)


def front(hwnd: int) -> bool:
    """The window *hwnd* on top of the ordinary windows, not activated: made topmost for a moment (it comes to the top
    and redraws) and then an ordinary window again, where it stays (`capture.raise_window`, then `lower_window` with
    no window to go back under)."""
    raised = raise_window(hwnd)
    if raised is None:
        return False
    lower_window(dataclasses.replace(raised, above=0))
    return True


# ------------------------------------------------------------------ the translator on the processor
def engine_compute(settings: Any) -> str:
    """Where the translation engine translates for *settings*: "cpu" where its launch runs on the processor (no NVIDIA
    GPU, ``translator_device`` "cpu", the judgement at the start, or a GPU the engine could not use this session:
    `translate.models.on_gpu`), else "gpu". Nothing is asked or started."""
    from ..translate.models import on_gpu

    try:
        return "gpu" if on_gpu(settings) else "cpu"
    except Exception:  # noqa: BLE001 - not known: no line on the banner
        return ""


def cpu_page_seconds() -> int:
    """About how many seconds a page takes on the processor: `LINES_PER_PAGE` lines at `CPU_SECONDS_PER_LINE`."""
    return max(1, int(round(LINES_PER_PAGE * CPU_SECONDS_PER_LINE)))


def cpu_line(seconds: int) -> str:
    """The banner's notice that the translator runs on the processor, in the window's language."""
    return _("The translator runs on the processor (no graphics card is used for it), so a page takes about {seconds} s to translate.").format(seconds=seconds)
