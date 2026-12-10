"""The way to the menu where TASlation's own window has no taskbar button - see-through mode off Windows, its window
hidden there as one no window manager handles (`seethrough.hidden`, `capture.x11.layer.UNMANAGED_ROOT`): what a click
on Windows' taskbar button does (`seethrough.front_tick` with *clicked*; here `seethrough.way_clicked`) - a dialog of
TASlation's on show comes to the front, else the viewer chooser while no viewer is chosen, else the menu at the pointer
while the left pane has no room beside the page, else the keys go back to the viewer - had by a click on

* macOS: TASlation's icon in the Dock. A click on the Dock icon of a running application comes to it as the
  application's reopening (the Apple event "reopen application"), which Tk hands to the Tcl command
  ``::tk::mac::ReopenApplication`` where one is defined (Tk's tk_mac(n)): `start` defines it (`REOPEN`). The Dock has
  made TASlation the application in front meanwhile, as Windows' taskbar button makes its window the one in front.
* X11: TASlation's entry in the desktop's panel or window list - a task bar, a dock's list of windows, an
  overview of the windows, the window switcher. TASlation's own window is an override-redirect one there, which no window manager
  handles and no panel lists, so a top-level of its own stands for it (`PanelEntry`): titled "TASlation"
  (`seethrough.BUTTON_TITLE`), with TASlation's icon (the default icon photo `layout` sets for every top-level),
  ENTRY_SIZE pixels and unseen (alpha 0: a compositing manager's opacity), and kept minimised. A window manager keeps a
  minimised window in its panel and shows it again at a click there (EWMH: the panel asks for it with
  ``_NET_ACTIVE_WINDOW``); shown again (Tk's ``<Map>``) the entry is minimised once more at once and the click is acted
  on. It takes a click only once the window manager has been seen keeping it minimised (SETTLE_MS after it was asked
  for: `PanelEntry.armed`), so that a window manager that shows it as it takes it in opens no menu unasked; where the
  window manager does not keep it minimised (none runs, or one shows every window as it maps it) it is asked once more
  (TRIES), and where that does not hold either it goes again (`PanelEntry.gone`): the window has no way to the menu but
  its key then, and the note of the left pane with no room says to make the viewer's window wider instead
  (`seethrough.room_note`, `way`). "Close" chosen on the entry (the panel's menu of it) closes TASlation, as closing
  its window on Windows does (``WM_DELETE_WINDOW``: `App._on_close`, which asks where there is something to ask).
* Windows: the hidden window's own taskbar button (`seethrough._unmapped`) - nothing is made here.

Nothing here sends a key or a click, and nothing touches any window but the entry."""

from __future__ import annotations

import logging
import tkinter as tk
from typing import Any

from ..systemtexts import on_windows

log = logging.getLogger(__name__)

BUTTON, DOCK, PANEL = "button", "dock", "panel"  # the ways to the menu (`way`): the taskbar button, the Dock, the entry
REOPEN = "::tk::mac::ReopenApplication"  # Tk's command for the application's reopening (macOS: a click on the Dock)
SETTLE_MS = 1500  # how long the window manager is given to take the entry in, minimised, before it is looked at
TRIES = 2  # how often the entry is asked minimised before it is given up
ENTRY_SIZE = 1  # the entry's width and height in pixels (unseen all the same, while it is shown a moment)
ENTRY_NAME = "the panel entry"  # (how the log of the foreground names it: `seethrough.did`)


def windowing(app: Any) -> str:
    """The windowing system Tk draws on: "x11", "aqua" (macOS), "win32"; "" where it cannot be asked."""
    try:
        return str(app.tk.call("tk", "windowingsystem"))
    except (tk.TclError, AttributeError):
        return ""


def way(app: Any) -> str:
    """The way to the menu besides its key, for the note of the left pane with no room (`seethrough.room_note`):
    `BUTTON` on Windows (the hidden window's taskbar button); `DOCK` on macOS once the Dock's click is taken
    (`start`); `PANEL` on X11 while the window manager keeps the entry minimised (`PanelEntry.armed`); "" where there
    is none."""
    if on_windows():
        return BUTTON
    return str(getattr(app, "_see_way", "") or "")


def is_entry(widget: Any) -> bool:
    """Whether *widget* is the panel entry (`PanelEntry`): no dialog of TASlation's (`seethrough.own_dialogs`), and
    its showing and going no dialog's (`seethrough._mapped`, `_closed`)."""
    return bool(getattr(widget, "_see_entry", False))


def start(app: Any) -> str:
    """The way made for the windowing system Tk draws on, in see-through mode with TASlation's window hidden
    (`seethrough.start`): on macOS the Dock's click taken (`REOPEN`), on X11 the panel entry asked for (`PanelEntry`;
    whether the window manager keeps it is known SETTLE_MS later). What was made: `DOCK`, `PANEL` (asked for); ""
    on Windows, whose hidden window has a taskbar button of its own, and where Tk refused."""
    system = windowing(app)
    if system == "aqua":
        try:
            app.createcommand(REOPEN, lambda *args: clicked_later(app, DOCK))
        except (tk.TclError, AttributeError):
            return ""
        app._see_way = DOCK
        log.info("see-through: a click on TASlation's icon in the Dock opens the menu")
        return DOCK
    if system == "x11":
        try:
            app._see_entry = PanelEntry(app)
        except tk.TclError as e:
            app._see_entry = None
            log.info("see-through: no entry of TASlation's in the desktop's panel (Tk: %s)", e)
            return ""
        return PANEL
    return ""


def clicked_later(app: Any, origin: str) -> None:
    """A click on *origin* (`DOCK`, `PANEL`) acted on at the Tk loop's next idle (`seethrough.way_clicked`), out of
    the handling of the event that brought it (the Apple event's, Tk's ``<Map>``)."""

    def act() -> None:
        from . import seethrough

        try:
            seethrough.way_clicked(app, origin)
        except tk.TclError:  # (the window going)
            pass

    try:
        app.after_idle(act)
    except (tk.TclError, RuntimeError):
        pass


class PanelEntry:
    """(X11) TASlation's entry in the desktop's panel or window list: a top-level of the hidden window's own, kept
    minimised (see the module). *settle_ms* and *tries*: `SETTLE_MS` and `TRIES` (the tests' own)."""

    def __init__(self, app: Any, settle_ms: int = SETTLE_MS, tries: int = TRIES) -> None:
        from .seethrough import BUTTON_TITLE

        self.app, self.settle_ms, self.tries = app, int(settle_ms), int(tries)
        self.armed = False  # the window manager has been seen keeping it minimised: a showing is a click
        self.asked = 0  # how often it was asked minimised
        self.clicks = 0  # the clicks acted on
        self.gone = ""  # why it went ("" while it stays)
        top = tk.Toplevel(app)
        top._see_entry = True
        top._see_name = ENTRY_NAME
        try:
            top.wm_title(BUTTON_TITLE)
            top.wm_geometry(f"{ENTRY_SIZE}x{ENTRY_SIZE}")
            top.wm_resizable(False, False)
            try:
                top.attributes("-alpha", 0.0)
            except tk.TclError:  # (no compositing manager's opacity: 1 pixel, shown a moment at a click)
                pass
            top.wm_protocol("WM_DELETE_WINDOW", self._close_asked)
            top.bind("<Map>", self._mapped, add="+")
            top.wm_iconify()  # (asked before Tk first maps it: mapped minimised, never on the screen)
        except tk.TclError:
            top.destroy()
            raise
        self.top = top
        self.asked = 1
        app.after(self.settle_ms, self._settle)

    def _settle(self) -> None:
        """SETTLE_MS after the entry was asked minimised: kept so - it takes clicks from now on (`armed`, `way`
        `PANEL`); shown - asked minimised once more, up to *tries*, else given up (`_give_up`)."""
        if self.gone:
            return
        try:
            state = str(self.top.wm_state())
        except tk.TclError:
            self._give_up("it went")
            return
        if state == "iconic":
            self.armed = True
            self.app._see_way = PANEL
            log.info("see-through: TASlation's entry in the desktop's panel opens the menu (the window manager keeps "
                     "it minimised)")
            return
        if self.asked < self.tries:
            self.asked += 1
            try:
                self.top.wm_iconify()
                self.app.after(self.settle_ms, self._settle)
            except tk.TclError:
                self._give_up("it could not be minimised")
            return
        self._give_up(f"the window manager keeps it {state}")

    def _give_up(self, why: str) -> None:
        """No entry after all: it goes, and the window has no way to the menu but its key (`way` "")."""
        self.gone, self.armed = why or "given up", False
        if getattr(self.app, "_see_way", "") == PANEL:
            self.app._see_way = ""
        log.info("see-through: no entry of TASlation's in the desktop's panel (%s): the menu by its key alone", why)
        try:
            self.top.destroy()
        except tk.TclError:
            pass

    def _mapped(self, event: Any) -> None:
        """The entry shown: once it takes clicks (`armed`), a click on it in the panel or the window list - it is
        minimised again at once and the click acted on (`clicked_later`); before, the window manager taking it in
        (`_settle` looks)."""
        if getattr(event, "widget", None) is not self.top or self.gone or not self.armed:
            return
        self.clicks += 1
        from .seethrough import did

        did(self.app, f"{ENTRY_NAME} clicked")
        try:
            self.top.wm_iconify()
        except tk.TclError:
            pass
        clicked_later(self.app, PANEL)

    def _close_asked(self) -> None:
        """"Close" chosen on the entry: TASlation closed as its window's own close does (``App._on_close``); where
        the window has none, the entry minimised again."""
        close = getattr(self.app, "_on_close", None)
        if callable(close):
            close()
            return
        try:
            self.top.wm_iconify()
        except tk.TclError:
            pass


__all__ = ["BUTTON", "DOCK", "PANEL", "PanelEntry", "REOPEN", "clicked_later", "is_entry", "start", "way",
           "windowing"]
