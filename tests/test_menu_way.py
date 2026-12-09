"""The way to the menu where TASlation's own window has no taskbar button (`taslation.ui.menu_way`, see-through mode
off Windows): on macOS a click on TASlation's icon in the Dock (Tk's ``::tk::mac::ReopenApplication``), on X11 a
window of its own kept minimised in the desktop's panel (`PanelEntry`), each doing what a click on Windows' taskbar
button does (`seethrough.way_clicked`). What needs no window runs on every system, with Tk's calls stood in; and - where
there is one, the Linux workflow's Xvfb with openbox - the entry on a real window manager: taken in minimised, listed
under TASlation's title, and a request to show it, as a panel sends at a click (``_NET_ACTIVE_WINDOW``), taken as the
click. Nothing is sent to the X server but that request about the test's own window: no key, no click."""

from __future__ import annotations

import os
import time
import tkinter as tk
from types import SimpleNamespace

import pytest
from conftest import x11_reachable

from taslation import capture, osys
from taslation.ui import menu_way, see_menu, seethrough
from taslation.ui.menu_way import DOCK, PANEL, PanelEntry

needs_x = pytest.mark.skipif(not x11_reachable(),
                             reason="no X server (the panel entry is tried on the Linux workflow's Xvfb with openbox)")


class FakeApp:
    """The hidden window as `menu_way` asks it: its windowing system, its timers (kept, run by the test), its Tcl
    commands, its close."""

    def __init__(self, system: str = "x11") -> None:
        self.system = system
        self.later: list[tuple[int, object]] = []
        self.idle: list[object] = []
        self.commands: dict[str, object] = {}
        self.closed = 0
        self.tk = SimpleNamespace(call=lambda *args: self.system)

    def after(self, ms, fn):
        self.later.append((ms, fn))
        return f"after#{len(self.later)}"

    def after_idle(self, fn):
        self.idle.append(fn)

    def createcommand(self, name, fn):
        self.commands[name] = fn

    def _on_close(self):
        self.closed += 1

    def run_idle(self) -> None:
        idle, self.idle = self.idle, []
        for fn in idle:
            fn()

    def run_later(self) -> None:
        later, self.later = self.later, []
        for _ms, fn in later:
            fn()


class FakeTop:
    """Tk's top-level as the entry asks it: what it was given, its state as the window manager would leave it."""

    made: list["FakeTop"] = []

    def __init__(self, master) -> None:
        self.master, self.state, self.iconified, self.destroyed = master, "iconic", 0, False
        self.title = self.geometry = ""
        self.alpha, self.resizable = None, None
        self.bindings: dict[str, object] = {}
        self.protocols: dict[str, object] = {}
        FakeTop.made.append(self)

    def wm_title(self, text):
        self.title = text

    def wm_geometry(self, geometry):
        self.geometry = geometry

    def wm_resizable(self, width, height):
        self.resizable = (width, height)

    def attributes(self, name, value):
        assert name == "-alpha"
        self.alpha = value

    def wm_protocol(self, name, fn):
        self.protocols[name] = fn

    def bind(self, sequence, fn, add=None):
        self.bindings[sequence] = fn

    def wm_iconify(self):
        self.iconified += 1

    def wm_state(self):
        return self.state

    def destroy(self):
        self.destroyed = True


@pytest.fixture
def acted(monkeypatch):
    """`seethrough.way_clicked` stood in: the clicks acted on, by origin."""
    done: list[str] = []
    monkeypatch.setattr(seethrough, "way_clicked", lambda app, origin: done.append(origin) or "menu")
    return done


@pytest.fixture
def tops(monkeypatch):
    FakeTop.made = []
    monkeypatch.setattr(menu_way.tk, "Toplevel", FakeTop)
    return FakeTop.made


# ------------------------------------------------------------------ on every system
def test_the_way_is_windows_button_else_the_one_made(monkeypatch):
    app = SimpleNamespace()
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.WINDOWS)
    assert menu_way.way(app) == menu_way.BUTTON
    for system in (osys.LINUX, osys.MACOS):
        monkeypatch.setattr(osys, "family", lambda platform=None, system=system: system)
        assert menu_way.way(SimpleNamespace()) == ""
        assert menu_way.way(SimpleNamespace(_see_way=PANEL)) == PANEL
    assert menu_way.windowing(SimpleNamespace()) == ""  # (no Tk to ask)


def test_on_a_mac_the_dock_s_click_is_taken_as_the_application_s_reopening(acted, tops):
    app = FakeApp("aqua")
    assert menu_way.start(app) == DOCK and app._see_way == DOCK and tops == []
    reopen = app.commands[menu_way.REOPEN]
    reopen()  # (Tk calls it at a click on the Dock icon)
    assert acted == []  # (acted on at the next idle, out of the Apple event's handling)
    app.run_idle()
    assert acted == [DOCK]
    assert menu_way.start(FakeApp("win32")) == "" and tops == []  # (Windows: the hidden window's own button)


def test_on_x11_the_entry_is_made_minimised_unseen_and_titled(tops, monkeypatch):
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    app = FakeApp("x11")
    assert menu_way.start(app) == PANEL
    (top,) = tops
    entry = app._see_entry
    assert entry.top is top and top.master is app and getattr(top, "_see_entry") is True
    assert top.title == seethrough.BUTTON_TITLE == "TASlation" and top.geometry == "1x1" and top.alpha == 0.0
    assert top.iconified == 1 and "<Map>" in top.bindings and "WM_DELETE_WINDOW" in top.protocols
    assert [ms for ms, _fn in app.later] == [menu_way.SETTLE_MS]
    assert not entry.armed and menu_way.way(app) == ""  # (not before the window manager was seen keeping it)
    assert menu_way.is_entry(top) and not menu_way.is_entry(object())


def test_a_click_on_the_entry_is_taken_once_it_is_kept_minimised(acted, tops, monkeypatch):
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    app = FakeApp()
    entry = PanelEntry(app, settle_ms=10)
    top = tops[0]
    shown = SimpleNamespace(widget=top)
    top.bindings["<Map>"](shown)  # (shown before it was looked at: the window manager taking it in, no click)
    app.run_idle()
    assert acted == [] and entry.clicks == 0 and top.iconified == 1
    app.run_later()  # (SETTLE_MS later: minimised as asked)
    assert entry.armed and app._see_way == PANEL and menu_way.way(app) == PANEL
    top.bindings["<Map>"](SimpleNamespace(widget=object()))  # (another window's event)
    top.bindings["<Map>"](shown)  # (a click in the panel: the window manager shows it)
    assert entry.clicks == 1 and top.iconified == 2  # (minimised again at once)
    app.run_idle()
    assert acted == [PANEL]
    assert any("panel entry clicked" in what for _at, what in app.__dict__.get("_see_acts", []))
    top.protocols["WM_DELETE_WINDOW"]()  # ("Close" on the entry: TASlation's own close)
    assert app.closed == 1 and not top.destroyed


def test_an_entry_the_window_manager_shows_is_asked_again_then_given_up(acted, tops, monkeypatch):
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    app = FakeApp()
    entry = PanelEntry(app, settle_ms=10, tries=2)
    top = tops[0]
    top.state = "normal"  # (no window manager, or one that shows every window as it maps it)
    app.run_later()
    assert not entry.armed and not entry.gone and top.iconified == 2 and len(app.later) == 1
    app.run_later()
    assert entry.gone and not entry.armed and top.destroyed and menu_way.way(app) == ""
    top.bindings["<Map>"](SimpleNamespace(widget=top))
    app.run_idle()
    assert acted == []  # (gone: a showing is nothing)
    app.run_later()
    assert app.later == []
    other = PanelEntry(FakeApp(), settle_ms=10, tries=2)  # (kept minimised at the second asking)
    tops[1].state = "normal"
    other.app.run_later()
    tops[1].state = "iconic"
    other.app.run_later()
    assert other.armed and not other.gone and other.app._see_way == PANEL


def test_tk_refusing_the_entry_leaves_no_way(monkeypatch):
    class Refused(FakeTop):
        def wm_iconify(self):
            raise tk.TclError("no")

    monkeypatch.setattr(menu_way.tk, "Toplevel", Refused)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    app = FakeApp()
    assert menu_way.start(app) == "" and app._see_entry is None and menu_way.way(app) == ""
    assert Refused.made[-1].destroyed


# ------------------------------------------------------------------ what the click does
class ClickApp(SimpleNamespace):
    def winfo_pointerxy(self):
        return (300, 400)


@pytest.fixture
def clicking(monkeypatch):
    """The hidden window's world stood in for `way_clicked`: its dialogs on show, the left pane's room, the viewer's
    window, the foreground given, the menu and the chooser opened."""
    world = SimpleNamespace(dialogs=[], room=False, exists=True, given=[], menus=[], choosers=[])
    monkeypatch.setattr(seethrough, "_shown_dialogs", lambda app: list(world.dialogs))
    monkeypatch.setattr(seethrough, "left_room", lambda app: world.room)
    monkeypatch.setattr(capture, "window_exists", lambda hwnd: world.exists)
    monkeypatch.setattr(capture, "give_foreground", lambda hwnd, wait=True: world.given.append((hwnd, wait)) or True)
    monkeypatch.setattr(see_menu, "popup", lambda app, x, y, kind: world.menus.append((x, y, kind)))
    monkeypatch.setattr(see_menu, "open_viewer", lambda app: world.choosers.append(app))
    return world


def _app(**kw) -> ClickApp:
    return ClickApp(**{"_see_hidden": True, "_see_menu_up": False, "selected": SimpleNamespace(hwnd=77), **kw})


def test_a_click_on_the_way_opens_the_menu_while_the_left_pane_has_no_room(clicking):
    app = _app()
    assert seethrough.way_clicked(app, PANEL) == "menu"
    assert clicking.menus == [(300, 400, "button")] and clicking.given == [] and app._see_front == {"menu": 1}


def test_a_click_on_the_way_does_what_windows_button_does_else(clicking):
    app = _app()
    clicking.room = True  # (the panes on the screen: the keys back to the viewer, the Dock having taken them)
    assert seethrough.way_clicked(app, DOCK) == "viewer" and clicking.given == [(77, True)]
    lifted = []
    dialog = SimpleNamespace(lift=lambda: lifted.append("lift"), focus_force=lambda: lifted.append("focus"))
    clicking.dialogs = [dialog]
    assert seethrough.way_clicked(app, DOCK) == "dialog" and lifted == ["lift", "focus"]
    clicking.dialogs = []
    clicking.exists = False  # (the viewer gone: the chooser, asked for)
    assert seethrough.way_clicked(app, PANEL) == "chooser" and clicking.choosers == [app] and app._see_asked > 0
    app._see_menu_up = True  # (a menu of TASlation's up: nothing)
    assert seethrough.way_clicked(app, PANEL) == ""
    assert seethrough.way_clicked(_app(_see_hidden=False), PANEL) == ""  # (the window not hidden: no such way)
    assert clicking.menus == []


def test_the_entry_is_no_dialog_of_the_window_s():
    class Entry(tk.Toplevel):
        def __init__(self):  # (no Tk: only what the checks read)
            self._see_entry = True

    app = SimpleNamespace(_see_hidden=True)
    seethrough._mapped(app, SimpleNamespace(widget=Entry()))  # (nothing remembered, nothing lifted)
    assert "_see_kinds" not in vars(app) and "_see_acts" not in vars(app)
    seethrough._closed(app, SimpleNamespace(widget=Entry()))
    assert "_see_closed_at" not in vars(app)


# ------------------------------------------------------------------ Tk's own (macOS: aqua)
def test_on_aqua_the_reopening_is_tk_s_command_and_is_acted_on(hidden_root, acted):
    """On a Mac (Tk's aqua) the command is Tk's own for the application's reopening: called as Tk calls it at a click
    on the Dock icon, the click is acted on once. (The Dock itself is not clicked: no input is sent.)"""
    if menu_way.windowing(hidden_root) != "aqua":
        pytest.skip("macOS only: Tk's aqua, which hands the Dock's click to ::tk::mac::ReopenApplication")
    try:
        assert menu_way.start(hidden_root) == DOCK
        hidden_root.tk.call(menu_way.REOPEN)
        end = time.monotonic() + 10.0
        while not acted and time.monotonic() < end:
            hidden_root.update()
            time.sleep(0.02)
        assert acted == [DOCK]
    finally:
        hidden_root.deletecommand(menu_way.REOPEN)
        vars(hidden_root).pop("_see_way", None)


# ------------------------------------------------------------------ on a window manager (the Linux workflow's Xvfb)
def _pump(root: tk.Tk, done, timeout_s: float) -> bool:
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        root.update()
        if done():
            return True
        time.sleep(0.02)
    root.update()
    return bool(done())


@needs_x
def test_the_entry_on_a_window_manager_takes_a_click_in_the_panel(hidden_root, acted):
    """openbox takes the entry in minimised (WM_STATE iconic, never mapped), lists it under TASlation's title and this
    process; a request to show it - what a panel or a window list sends at a click, ``_NET_ACTIVE_WINDOW`` with a
    pager's source - is taken as one click, and the entry is minimised again."""
    from taslation.capture.x11 import desktop

    root = hidden_root
    try:
        entry = PanelEntry(root, settle_ms=500)
        assert _pump(root, lambda: entry.armed or bool(entry.gone), 10.0), "the entry was never looked at"
        assert entry.armed and not entry.gone and root._see_way == PANEL and entry.top.wm_state() == "iconic"
        c = desktop._conn()
        with c.use():
            mine = [w for w in desktop._clients(c)
                    if desktop._title(c, w) == seethrough.BUTTON_TITLE and desktop._pid(c, w) in (0, os.getpid())]
            assert len(mine) == 1 and desktop._minimised(c, mine[0])
            assert c.send_to_root(mine[0], "_NET_ACTIVE_WINDOW", (desktop.SOURCE_PAGER, 0, 0, 0, 0))
        assert _pump(root, lambda: bool(acted), 10.0), "the click never came"
        assert acted == [PANEL] and entry.clicks == 1

        def minimised() -> bool:
            with c.use():
                return desktop._minimised(c, mine[0])

        assert _pump(root, minimised, 10.0), "not minimised again"
        _pump(root, lambda: False, 0.5)
        assert acted == [PANEL] and entry.top.wm_state() == "iconic"  # (one click, one action)
    finally:
        for name in ("_see_way", "_see_acts"):  # (the entry itself goes with the root's children: `hidden_root`)
            vars(root).pop(name, None)
