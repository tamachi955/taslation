"""Hover tooltips (`tip`, `Tooltip`): a line on what a control does, shown after about half a second over it, beside
the control and never on it (a tip under the pointer would take the pointer off the control: flicker), kept on the
monitor's work area (`tip_place`, no Tk). The text is broken by hand at about 320 pixels (`wrap.wrap_text`), so a
Japanese or Thai line wraps too; the colours are the system's for tooltips, else those of the ttk theme's labels. A
control that is greyed out still shows its tip (its pointer events come as ever): with *disabled*, the line that says
why it is greyed out, asked at the moment the tip shows, so the code that greys it out need not know. A side pane's
row whose words are not all on show has its whole words in a `ScreenTip` beside the pane and clear of both panes
(`tip_beside`, `tip_room`), which `seethrough.tip_tick` shows and hides as it reads the pointer: the panes are no Tk
widgets."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Any

from . import layout, theme
from .wrap import wrap_text

TIP_DELAY_MS = 500
TIP_WRAP_PX = 320
TIP_GAP = 4  # pixels between the control and its tip
TIP_POINTER_GAP = 20  # below the pointer, for a control with no room above or below it
# a side pane's tip (`ScreenTip`) is wrapped narrower than TIP_WRAP_PX where the room beside the panes is less, down to
# this (some 25 Latin letters, a dozen Japanese characters a line); TIP_EDGE_PX: its label's pads and edge, both sides
TIP_LEAST_PX = 160
TIP_EDGE_PX = 2 * (6 + 1)

Box = tuple[int, int, int, int]


def tip_place(size: tuple[int, int], box: Box, pointer: tuple[int, int], work: Box) -> tuple[int, int]:
    """Where a tip of *size* goes for a control at *box* (left, top, right, bottom on the screen) with the pointer at
    *pointer*, on the work area *work*: under the control from the pointer's x, moved left to stay on the area; above
    the control when there is no room under it; below the pointer when there is room neither way (a control as tall
    as the monitor). All of it stays on the area, and it covers the control only in that last case."""
    width, height = size
    left, top, right, bottom = work
    x = max(left, min(pointer[0], right - width))
    if box[3] + TIP_GAP + height <= bottom:
        return x, box[3] + TIP_GAP
    if box[1] - TIP_GAP - height >= top:
        return x, box[1] - TIP_GAP - height
    return x, max(top, min(pointer[1] + TIP_POINTER_GAP, bottom - height))


def tip_colours(widget: tk.Misc) -> tuple[str, str]:
    """The tip's background and text colours: the dark mode's (`theme`) while the window is dark, else the system's
    tooltip colours where Tk knows them, else the ttk theme's."""
    dark = theme.tooltip_colours()
    if dark is not None:
        return dark
    try:
        widget.winfo_rgb("SystemInfoBackground")
        widget.winfo_rgb("SystemInfoText")
        return "SystemInfoBackground", "SystemInfoText"
    except tk.TclError:
        style = ttk.Style(widget)
        return str(style.lookup("TLabel", "background") or "#ffffe0"), str(style.lookup("TLabel", "foreground") or "#000000")


class Tooltip:
    """The tip of *widget*: *delay_ms* after the pointer entered it, *text* in a borderless window of its own;
    gone when the pointer leaves, on a press of a button or a key, and with the widget. ``tip`` is that window
    while it shows. A language switch builds the widgets anew, each with its text in the new language. *disabled* is
    what it says instead while the ttk widget is disabled (empty: *text* then too)."""

    def __init__(self, widget: tk.Misc, text: str, delay_ms: int = TIP_DELAY_MS, disabled: str = ""):
        self.widget, self.text, self.delay_ms, self.disabled = widget, text, delay_ms, disabled
        self.tip: tk.Toplevel | None = None
        self._job: str | None = None
        for sequence, handler in (("<Enter>", self._enter), ("<Leave>", self._leave), ("<ButtonPress>", self._leave),
                                  ("<KeyPress>", self._leave), ("<Unmap>", self._leave), ("<Destroy>", self._leave)):
            widget.bind(sequence, handler, add="+")

    def _enter(self, _event: object = None) -> None:
        self._cancel()
        if self.tip is None and self.current():
            self._job = self.widget.after(self.delay_ms, self._due)

    def _leave(self, _event: object = None) -> None:
        self._cancel()
        self.hide()

    def _cancel(self) -> None:
        if self._job is not None:
            try:
                self.widget.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def _due(self) -> None:
        self._job = None
        if self._there():
            self.show()

    def _there(self) -> bool:
        """Whether the control is on the screen (it may have gone meanwhile: its dialog closed)."""
        try:
            return bool(self.widget.winfo_viewable())
        except tk.TclError:
            return False

    def current(self) -> str:
        """What the tip says now: why the control is greyed out while it is, else what it does."""
        try:
            if self.disabled and self.widget.instate(["disabled"]):  # type: ignore[attr-defined]
                return self.disabled
        except (AttributeError, tk.TclError):  # not a ttk widget, or it is going
            pass
        return self.text

    def lines(self) -> str:
        """The text broken into lines at about `TIP_WRAP_PX` pixels."""
        return broken(self.current())

    def show(self) -> None:
        """The tip, placed while still withdrawn so that it never shows first somewhere else."""
        if self.tip is not None:
            return
        widget = self.widget
        try:
            tip = tk.Toplevel(widget.winfo_toplevel())
            tip.withdraw()
            tip.overrideredirect(True)
            tip.attributes("-topmost", True)  # the dialogs come up over the viewer, topmost (`layout.dialog_area`)
            _label(tip, widget, self.lines())
            tip.update_idletasks()
            pointer = widget.winfo_pointerxy()
            x, y = widget.winfo_rootx(), widget.winfo_rooty()
            place = tip_place((tip.winfo_reqwidth(), tip.winfo_reqheight()),
                              (x, y, x + widget.winfo_width(), y + widget.winfo_height()), pointer,
                              layout.work_area(widget, *pointer))
            tip.geometry(f"+{place[0]}+{place[1]}")
            self.tip = tip
            self._reveal(tip)
        except tk.TclError:  # the window is going
            self.hide()

    @staticmethod
    def _reveal(tip: tk.Toplevel) -> None:
        tip.deiconify()

    def hide(self) -> None:
        tip, self.tip = self.tip, None
        if tip is not None:
            try:
                tip.destroy()
            except tk.TclError:
                pass


def broken(text: str, width: int = TIP_WRAP_PX) -> str:
    """*text* broken into lines at about *width* (`TIP_WRAP_PX`) pixels of the tips' font."""
    measure = tkfont.nametofont("TkDefaultFont").measure
    return "\n".join(line.rstrip(" ") for part in wrap_text(text, width, measure) for line in part)


def _label(tip: tk.Toplevel, widget: tk.Misc, text: str) -> tk.Label:
    """The tip's words on *tip* in the tips' colours (`tip_colours` of *widget*), its edge."""
    back, fore = tip_colours(widget)
    # (dark: an edge of its own colour; Tk draws a solid relief in a shade of the ground, unseen there)
    edge = ({"borderwidth": 0, "highlightthickness": 1, "highlightbackground": theme.colour("tip_border"),
             "highlightcolor": theme.colour("tip_border")} if theme.is_dark() else
            {"borderwidth": 1, "relief": "solid"})
    label = tk.Label(tip, text=text, justify="left", font="TkDefaultFont", background=back, foreground=fore,
                     padx=6, pady=3, **edge)
    label.pack()
    return label


def tip_room(box: Box, work: Box, avoid: Box | None = None) -> int:
    """The widest a tip beside a side pane's row at *box* (the pane's width) may be on the work area *work*, clear of
    the pane and of *avoid* (the other pane's place) by TIP_GAP: the widest stretch of the area's width neither takes
    (*avoid* taken at every height: the panes stand side by side from the band's top)."""
    stretches, x = [], work[0]
    for taken in sorted(b for b in (box, avoid) if b is not None):
        stretches.append(taken[0] - TIP_GAP - x)
        x = max(x, taken[2] + TIP_GAP)
    stretches.append(work[2] - x)
    return max(stretches)


def tip_beside(size: tuple[int, int], box: Box, work: Box, avoid: Box | None = None) -> tuple[int, int]:
    """Where a tip of *size* goes for a row at *box* (left, top, right, bottom on the screen) of a side pane, its
    width the pane's, on the work area *work*, its top level with the row's: the first of right of the pane TIP_GAP px
    off, left of it, then beyond *avoid* (the other pane's place: right of it, left of it) where it lies wholly on the
    area, off the pane and off *avoid* - never on either pane's place (a window over a side pane hides the pane). With
    no such place (an area narrower than the panes and the tip), right of the pane, else left of it on the area."""
    width, height = size
    left, top, right, bottom = work
    y = max(top, min(box[1], bottom - height))

    def clear(x: int) -> bool:
        if x < left or x + width > right or (x < box[2] and box[0] < x + width):
            return False
        return avoid is None or not (x < avoid[2] and avoid[0] < x + width and y < avoid[3] and avoid[1] < y + height)

    beyond = (avoid[2] + TIP_GAP, avoid[0] - TIP_GAP - width) if avoid is not None else ()
    for x in (box[2] + TIP_GAP, box[0] - TIP_GAP - width, *beyond):
        if clear(x):
            return x, y
    x = box[2] + TIP_GAP
    return (x if x + width <= right else max(left, box[0] - TIP_GAP - width)), y


class ScreenTip:
    """The tip of a side pane's row whose words are not all on show (`seethrough.tip_tick`, which follows the pointer:
    a pane is no Tk widget, so `Tooltip` has no events of it): its whole *text* in a borderless topmost window beside
    the row's screen *box* (`tip_beside`) on the work area of the monitor the row is on (the viewer's), in the tips'
    look (`_label`), wrapped at TIP_WRAP_PX - narrower, down to TIP_LEAST_PX, where the room beside the panes is less
    (`tip_room`) -, shown without being activated (`layout.show_quietly`: the viewer keeps the keyboard and the
    foreground; `_reveal`, which the tests replace - nothing is mapped there), clear of *avoid* (the other pane's
    place). ``tip`` is that window until `hide`."""

    def __init__(self, master: tk.Misc, text: str, box: Box, avoid: Box | None = None):
        self.text = text
        self.tip: tk.Toplevel | None = None
        tip = tk.Toplevel(master)
        try:
            tip.withdraw()
            tip.overrideredirect(True)
            work = layout.work_area(master, box[0], box[1])
            room = tip_room(box, work, avoid) - TIP_EDGE_PX
            _label(tip, master, broken(text, max(TIP_LEAST_PX, min(TIP_WRAP_PX, room))))
            tip.update_idletasks()
            place = tip_beside((tip.winfo_reqwidth(), tip.winfo_reqheight()), box, work, avoid)
            tip.geometry(f"+{place[0]}+{place[1]}")
            tip._placed_at = place  # type: ignore[attr-defined] - (`layout.show_quietly` moves it there once mapped)
            self.tip = tip
            self._reveal(tip)
        except tk.TclError:
            self.tip = tip
            self.hide()
            raise

    @staticmethod
    def _reveal(tip: tk.Toplevel) -> None:
        layout.show_quietly(tip)

    def hide(self) -> None:
        tip, self.tip = self.tip, None
        if tip is not None:
            try:
                tip.destroy()
            except tk.TclError:
                pass


def tip(text: str, *widgets: tk.Misc, disabled: str = "") -> None:
    """*text* as the tooltip of each of *widgets* (a control and the label that names it); *disabled*, what it says
    while the control is greyed out."""
    for widget in widgets:
        widget._tooltip = Tooltip(widget, text, disabled=disabled)  # type: ignore[attr-defined]


def tip_menu(window: tk.Misc, menu: tk.Menu, *tips: str) -> None:
    """*tips*, in the order of *menu*'s entries (separators left out), said in *window*'s status line (`status_var`)
    while the pointer is on the entry: a menu has no tooltips. To be called before the menu is shown: Tk may give a
    menu clones, which get the bindings their menu has by then."""
    entries = [i for i in range(int(menu.index("end")) + 1) if menu.type(i) != "separator"]
    by_entry = dict(zip(entries, tips))
    menu.bind("<<MenuSelect>>", lambda e: menu_tip(window, str(e.widget), by_entry))


def menu_tip(window: Any, path: str, tips: dict[int, str]) -> None:
    """The status line follows the menu at *path* (a clone has no Tkinter object): the tip of the entry under the
    pointer. What the line said comes back when the pointer leaves the entries, unless a job has said something else
    meanwhile."""
    call = window.tk.call

    def back(line: str, saved: str) -> None:
        window._menu_line = ("", "")
        if window.status_var.get() == line:
            window.status_var.set(saved)

    try:
        active = str(call(path, "index", "active"))
    except tk.TclError:
        return
    on = int(active) if active.isdigit() else None
    line, saved = getattr(window, "_menu_line", ("", ""))
    text = tips.get(on, "")
    if text:
        saved = saved if line else window.status_var.get()
        window._menu_line = (text, saved)
        window.status_var.set(text)
    elif line:
        back(line, saved)
