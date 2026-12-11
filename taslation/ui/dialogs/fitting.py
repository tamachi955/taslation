"""Dialog parts that keep within the screen. `ScrolledPage`: a part that scrolls once it is taller than the screen
leaves room for - the Settings dialog's pages (`settings.SettingsDialog`) and the region editor's middle
(`review.EditBubbleDialog`) -, so that their buttons stay on the screen; `wheel_scrolls`: the mouse wheel over the
dialog scrolls it, but where a box, a list or a bar takes the wheel itself. `FittedBar`: groups of controls that flow
into rows, never narrower than its widest group (the region editor's formatting bar)."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Any

from ..layout import FlowBar


class FittedBar(FlowBar):
    """A `layout.FlowBar` that asks for the width of its widest group: its groups flow into as many rows as the
    width it is given needs, and a group wider than that (a long word in some language, a large text size) widens the
    dialog instead of being cut off at its edge."""

    def relayout(self, width: int | None = None) -> list[tuple[int, int]]:
        places = super().relayout(width)
        try:
            widest = max((g.winfo_reqwidth() for g in self.groups), default=0) + 2 * self._pad[0]
            if int(self.cget("width")) != widest:
                self.configure(width=widest)
        except tk.TclError:  # the window is going
            pass
        return places


def stretched(asked: int, seen: int) -> int:
    """The size (width or height) a part's content that asks for *asked* is given in a view *seen* large: the view's
    where that is more - the dialog made larger by hand, or wider for its other parts -, so that the content's boxes
    that grow take the room, else 0: as large as it asks (a canvas window item's width or height)."""
    return int(seen) if int(seen) > int(asked) else 0


class ScrolledPage(ttk.Frame):
    """A page of a dialog: its content (`hold`, made with ``canvas`` as its master so that the canvas cuts it off) as
    tall as it is, or as tall as ``limit`` with a bar at the side for the rest (`fit`, again whenever the content's
    size changes). The dialog sets the limit from the screen's height. With *stretch*, the content also fills the
    page where the page is larger than it asks for (`stretched`), looked at again after every change of size in the
    dialog (a content given a size of its own is not told when it asks for another)."""

    def __init__(self, master: tk.Misc, stretch: bool = False):
        super().__init__(master)
        background = ttk.Style(self).lookup("TFrame", "background") or self.winfo_toplevel().cget("background")
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, background=background,
                                yscrollincrement=tkfont.nametofont("TkDefaultFont").metrics("linespace"))
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.limit: int | None = None
        self.content: tk.Misc | None = None
        self.stretch = bool(stretch)
        self._item: int | None = None
        self._job: str | None = None
        if self.stretch:
            self.winfo_toplevel().bind("<Configure>", lambda _e: self.fit_later(), add="+")
            self.bind("<Destroy>", lambda e: self._cancel() if e.widget is self else None, add="+")

    def hold(self, content: tk.Misc) -> None:
        self.content = content
        self._item = self.canvas.create_window(0, 0, window=content, anchor="nw")
        content.bind("<Configure>", lambda _e: self.fit(), add="+")
        self.fit()

    def scrolls(self) -> bool:
        """Whether part of the content is out of sight (the bar shows)."""
        return bool(self.bar.winfo_manager())

    def fit_later(self) -> None:
        """`fit` once the dialog has laid out what changed (once for any number of changes): on the second round of
        idle work from now, after the sizes the first round asked for have reached the content (a bar's new width
        reaches the frame it is packed in only then)."""
        if self._job is None:
            try:
                self._job = self.after_idle(self._fit_soon)
            except tk.TclError:
                pass

    def _fit_soon(self) -> None:
        try:
            self._job = self.after_idle(self._fit_now)
        except tk.TclError:
            self._job = None

    def _fit_now(self) -> None:
        self._job = None
        self.fit()

    def _cancel(self) -> None:
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def fit(self) -> None:
        if self.content is None:
            return
        try:
            width, height = self.content.winfo_reqwidth(), self.content.winfo_reqheight()
            shown = height if self.limit is None else min(height, self.limit)
            self.canvas.configure(width=width, height=shown)
            region = (width, height)
            if self.stretch and self._item is not None:
                given = (stretched(width, self.canvas.winfo_width()), stretched(height, self.canvas.winfo_height()))
                self.canvas.itemconfigure(self._item, width=given[0], height=given[1])
                region = (max(width, given[0]), max(height, given[1]))
            self.canvas.configure(scrollregion=(0, 0, *region))
            if shown < height:
                if not self.scrolls():
                    self.bar.pack(side="right", fill="y")
            elif self.scrolls():
                self.bar.pack_forget()
                self.canvas.yview_moveto(0)
        except tk.TclError:
            pass

    def show(self, widget: tk.Misc) -> None:
        """*widget* (in the content, on the screen) scrolled into sight with a line of room around it, as when the
        keyboard goes to it."""
        if self.content is None or not self.scrolls():
            return
        try:
            room = int(self.canvas.winfo_fpixels(self.canvas.cget("yscrollincrement")))
            top = widget.winfo_rooty() - self.content.winfo_rooty() - room
            bottom = top + widget.winfo_height() + 2 * room
            seen, height = int(self.canvas.canvasy(0)), max(1, self.content.winfo_reqheight())
            if top < seen:
                self.canvas.yview_moveto(max(0, top) / height)
            elif bottom > seen + self.canvas.winfo_height():
                self.canvas.yview_moveto((bottom - self.canvas.winfo_height()) / height)
        except tk.TclError:
            pass

    def holds(self, widget: Any) -> bool:
        """Whether *widget* is part of the content."""
        return self.content is not None and isinstance(widget, tk.Misc) and \
            str(widget).startswith(str(self.content) + ".")


def wheel_scrolls(page: ScrolledPage | None, event: tk.Event) -> bool:
    """The mouse wheel (*event*, anywhere over the dialog) scrolls *page* where it scrolls, three lines a notch as
    Windows has it; not over a box, a list or a bar, which take the wheel themselves. Whether it scrolled."""
    widget = event.widget
    try:
        if isinstance(widget, tk.Misc) and widget.bind_class(widget.winfo_class(), "<MouseWheel>"):
            return False
    except tk.TclError:
        return False
    delta = int(getattr(event, "delta", 0) or 0)
    if page is None or not page.scrolls() or not delta:
        return False
    steps = max(1, abs(delta) // 40)
    page.canvas.yview_scroll(-steps if delta > 0 else steps, "units")
    return True


__all__ = ["FittedBar", "ScrolledPage", "stretched", "wheel_scrolls"]
