"""The desktop on X11 (`taslation.capture.x11.desktop`, stage 2 of the port): what needs no X server on every system
(the properties read as text, the places without a drawn shadow, the monitors, the list's rule, the pixels of an
image as XGetImage gives them, the answers where there is no X server, the window events and the foreground's notes
on a fake server, the time of the last input, and the requests that raise, show again and move a window as a fake
window manager is asked them), and - where there is one, the Linux workflow's Xvfb with openbox and picom - a stand-in
viewer, a plain Tk window in a process of its own, read as the viewer is: listed with its title, class, process and
program, its places, its own pixels under another window, its states, the foreground given, told and noted, raised
for a look and put back, shown again from minimised, moved, and gone; and what X11 does where Windows has its own: a
dialog of the test's shown quietly (no keys taken, over the stand-in and over it full screen, the keys back to it
when the dialog goes), and the stand-in's drawing read while it is covered wholly (why the viewer is not kept under
TASlation's window here). Nothing is sent to the X server but the
windows' and the foreground's requests of the tests' own windows and of the stand-in's (as TASlation asks them of the
viewer's), and in one test - only where the workflow names its own Xvfb for it (`sends_keys`) - a move of the pointer
by one pixel and back: no key, no click."""

from __future__ import annotations

import contextlib
import ctypes
import dataclasses
import json
import os
import select
import subprocess
import sys
import threading
import time
import tkinter as tk
import warnings
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import may_send_keys, sends_keys, x11_reachable

from taslation.capture import CaptureError
from taslation.capture.x11 import desktop, stream, xlib

needs_x = pytest.mark.skipif(not x11_reachable(),
                             reason="no X server (the desktop on X11 is tried on the Linux workflow's Xvfb)")

TITLE = "Stand-in viewer 見本 ü – plain"
RED, BLUE, GREEN = (250, 50, 50), (50, 50, 250), (50, 250, 50)


# ------------------------------------------------------------------ on every system
def test_a_window_s_class_and_title_as_their_properties_hold_them():
    assert desktop.class_name_of("google-chrome\0Google-chrome\0") == "Google-chrome"
    assert desktop.class_name_of("standin\0") == "standin" and desktop.class_name_of(None) == ""
    assert desktop.title_of("A title\0rest") == "A title" and desktop.title_of(None) == ""


def test_a_drawn_shadow_is_left_out_of_a_window_s_places():
    assert desktop.without_extents((10, 20, 300, 200), [5, 6, 7, 8]) == (15, 27, 289, 185)  # left, right, top, bottom
    assert desktop.without_extents((10, 20, 300, 200), None) == (10, 20, 300, 200)
    assert desktop.without_extents((10, 20, 30, 20), [20, 20, 0, 0]) == (10, 20, 30, 20)  # (nothing would be left)


def test_a_window_s_monitor_is_the_one_holding_most_of_it_else_the_nearest():
    left, right = (0, 0, 1920, 1080), (1920, 0, 3840, 1080)
    assert desktop.best_monitor((1800, 100, 2400, 700), [left, right]) == right
    assert desktop.best_monitor((100, 100, 700, 700), [left, right]) == left
    assert desktop.best_monitor((4000, 100, 4500, 700), [left, right]) == right  # (off every monitor)
    assert desktop.best_monitor((0, 0, 10, 10), []) is None
    assert desktop.intersection((0, 0, 10, 10), (5, 5, 20, 20)) == (5, 5, 10, 10)
    assert desktop.intersection((0, 0, 10, 10), (10, 0, 20, 10)) is None


def test_the_desktop_s_dpi_from_its_x_resources():
    assert desktop.xft_dpi("Xft.antialias:\t1\nXft.dpi:\t192\nXft.hinting:\t1\n") == 192  # (GNOME at 200 %)
    assert desktop.xft_dpi("Xft.dpi: 120.4") == 120 and desktop.xft_dpi("  Xft.dpi :\t144\n") == 144
    for none in (None, "", "Xft.antialias:\t1", "*dpi:\t144", "Xft.dpi:", "Xft.dpi:\tlarge", "Xft.dpi:\tnan",
                 "Xft.dpi:\tinf", "Xft.dpi:\t20", "Xft.dpi:\t960"):
        assert desktop.xft_dpi(none) is None, none


def test_the_desktop_s_dpi_is_read_again_once_its_answer_is_a_second_old(monkeypatch):
    reads, now = [], [100.0]

    class Connection:
        root = 7

        def use(self):
            return contextlib.nullcontext(self)

        def text(self, window, name):
            reads.append((window, name))
            return "Xft.dpi:\t144\n"

    monkeypatch.setattr(desktop, "_reachable", Connection)
    monkeypatch.setattr(desktop, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monkeypatch.setattr(desktop, "_dpi_kept", (float("-inf"), None))
    assert desktop.screen_dpi() == 144 and reads == [(7, "RESOURCE_MANAGER")]
    now[0] += desktop.DPI_KEPT_S / 2
    assert desktop.screen_dpi() == 144 and len(reads) == 1  # (each look asks: the root's resources read once a second)
    now[0] += desktop.DPI_KEPT_S
    assert desktop.screen_dpi() == 144 and len(reads) == 2
    monkeypatch.setattr(desktop, "_reachable", lambda: None)  # (the X server gone)
    now[0] += desktop.DPI_KEPT_S
    assert desktop.screen_dpi() is None


def test_the_list_leaves_out_what_windows_leaves_out():
    assert desktop.listed([], [], None, None)
    assert desktop.listed(["NORMAL"], ["MAXIMIZED_VERT"], 1, 1) and desktop.listed(["DIALOG"], [], None, 0)
    assert desktop.listed([], ["HIDDEN"], 0, 0)  # (minimised: listed, as on Windows)
    assert not desktop.listed(["DOCK"], [], 0, 0) and not desktop.listed(["UTILITY"], [], 0, 0)
    assert not desktop.listed(["NORMAL"], ["SKIP_TASKBAR"], 0, 0)  # (Windows' tool windows)
    assert not desktop.listed(["NORMAL"], [], 2, 0)  # (on another desktop: Windows' cloaked windows)
    assert desktop.listed(["NORMAL"], [], desktop.ALL_DESKTOPS, 0)


def test_the_pixels_of_an_image_as_xgetimage_gives_them():
    rows = np.zeros((2, 16), np.uint8)  # 3 pixels of 4 bytes a row, and 4 bytes of padding
    rows[0, 0:4] = [10, 20, 30, 0]
    rows[1, 8:12] = [1, 2, 3, 0]
    image = xlib.XImage(width=3, height=2, bits_per_pixel=32, bytes_per_line=16, byte_order=xlib.LSB_FIRST,
                        data=rows.ctypes.data)
    rgb = xlib.rgb_of(image)  # (no masks of its own, a pixmap's: TrueColor's)
    assert rgb.shape == (2, 3, 3) and rgb[0, 0].tolist() == [30, 20, 10] and rgb[1, 2].tolist() == [3, 2, 1]
    image.byte_order = xlib.MSB_FIRST
    assert xlib.rgb_of(image)[0, 0].tolist() == [20, 30, 0]
    image.byte_order, image.red_mask, image.green_mask, image.blue_mask = xlib.LSB_FIRST, 0xFF, 0xFF00, 0xFF0000
    assert xlib.rgb_of(image)[0, 0].tolist() == [10, 20, 30]  # (a visual of blue-green-red)
    for masks in ((0xF0, 0xFF00, 0xFF), (0, 0xFF00, 0xFF), (0x1FE, 0xFF00, 0xFF)):
        with pytest.raises(ValueError):
            xlib.channel_bytes(masks, xlib.LSB_FIRST)
    image.bits_per_pixel = 24
    with pytest.raises(ValueError):
        xlib.rgb_of(image)


def test_a_program_s_name_from_its_process():
    assert desktop.program_name(0) == "" and desktop.program_name(-3) == ""
    if os.path.exists(f"/proc/{os.getpid()}/exe"):  # (Linux's /proc)
        assert desktop.program_name(os.getpid()) == os.path.basename(os.path.realpath(sys.executable)).lower()


def test_without_an_x_server_the_desktop_answers_as_windows_does_off_windows(monkeypatch):
    monkeypatch.setattr(xlib, "_shared", None)
    monkeypatch.delenv("DISPLAY", raising=False)
    assert not desktop.window_exists(1) and not desktop.window_shown(1) and not desktop.window_minimised(1)
    assert desktop.window_class(1) == "" and desktop.window_pid(1) == 0 and desktop.visible_rect(1) is None
    assert desktop.foreground_window() == 0 and desktop.window_at_pointer() == 0
    assert desktop.monitor_rect(1) is None and desktop.work_area(1) is None and not desktop.is_fullscreen(1)
    assert desktop.windows_over(1) == [] and not desktop.behind_others(1) and not desktop.fully_covered(1)
    assert not desktop.covered_by_opaque(1) and desktop.foreground_owner(5, 5) == "other"
    assert desktop.front_facts(5) == (0, ())
    monkeypatch.setattr(desktop, "_dpi_kept", (float("-inf"), None))
    assert desktop.screen_dpi() is None
    assert desktop.fronted(5).pid == 0 and desktop.match_windows("") == []
    assert desktop.WindowEvents.start() is None and not desktop.sized_at(1, (0, 0), 4)  # (polled, no sizing told)
    notes = desktop.ForegroundNotes.start()  # (None off X11; on X11 without a server: no notes come, `now` alone)
    assert notes is None or (not notes.hooked and notes.take() == [] and notes.now().hwnd == 0)
    assert desktop.last_input() == 0 and desktop.raise_window(1) is None and not desktop.unminimise_window(1, 2)
    assert not desktop.move_window(1, (0, 0, 9, 9))
    desktop.lower_window(desktop.Raised(1, 2))  # (none raised: nothing)
    frame = stream.Frame(np.zeros((2, 2, 4), np.uint8), 1)
    assert desktop.captured_frame(1) is None and desktop.frame_image(1, frame) is None
    assert not desktop.fresh_frame(1, 0)
    for call in (desktop.list_windows, lambda: desktop.window_rect(1), lambda: desktop.client_rect_on_screen(1),
                 lambda: desktop.capture_window(1), lambda: desktop.capture_screen_rect(0, 0, 2, 2),
                 lambda: desktop.window_title(1), lambda: desktop.give_foreground(1)):
        with pytest.raises(CaptureError) as caught:
            call()
        assert caught.value.message.code == "viewer.api_failed"


class _EventsServer:
    """(on every system) The X server as `WindowEvents` asks it, on a connection of the test's: the viewer's window 10
    in the window manager's frame 20, another program's window 30, the root 1; their properties, places and the
    events asked for on them."""

    root = 1

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.dpy = 1
        self.parents = {10: 20, 20: 1, 30: 1}
        self.props: dict[tuple[int, str], list[int]] = {(10, "WM_STATE"): [1], (30, "WM_STATE"): [1],
                                                       (1, "_NET_ACTIVE_WINDOW"): [10]}
        self.places = {10: (0, 22, 300, 200, 0), 20: (100, 80, 300, 222, 1), 30: (500, 0, 50, 50, 0)}
        self.atoms = {"_NET_ACTIVE_WINDOW": 301, "WM_STATE": 302, "_NET_WM_NAME": 303, "WM_NAME": 39,
                      "_NET_WM_USER_TIME": 304, "_NET_CLIENT_LIST_STACKING": 305}
        self.selected: dict[int, int] = {}
        self.closed = False

    def atom(self, name: str) -> int:
        return self.atoms[name]

    def select(self, window: int, mask: int) -> bool:
        if window not in self.parents and window != self.root:
            return False  # (no such window)
        self.selected[window] = mask
        return True

    def prop(self, window, name, kind=0):
        found = self.props.get((window, name))
        return None if found is None else (1, 32, found)

    def cardinals(self, window, name):
        return self.props.get((window, name))

    def tree(self, window):
        if window not in self.parents and window != self.root:
            return None
        return self.parents.get(window, 0), [w for w, parent in self.parents.items() if parent == window]

    def geometry(self, window):
        return (*self.places[window], 24) if window in self.places else None

    def on_root(self, window, x=0, y=0):
        if window not in self.places:
            return None
        at, w = (0, 0), window
        while w in self.parents and w != self.root:
            px, py, _w, _h, border = self.places[w]
            at, w = (at[0] + px + border, at[1] + py + border), self.parents[w]
        return at[0] + x, at[1] + y

    def close(self):
        self.closed, self.dpy = True, 0


def test_the_x_server_s_events_become_windows_notes():
    """The window in front, the viewer's window renamed, moved (its frame's ConfigureNotify or its own; one that only
    restacks it is none), minimised and shown again, put in another frame and closed: the notes Windows' hooks give,
    each move waking the lettering (`on_moved`)."""
    c = _EventsServer()
    events = desktop.WindowEvents(c)
    woken: list[int] = []
    fronts: list[int] = []
    events.on_moved = lambda: woken.append(1)
    events.on_front = fronts.append  # (`ForegroundNotes`' own: the window that came to the front)
    N, P, C = desktop.XNote, xlib.PROPERTY_NOTIFY, xlib.CONFIGURE_NOTIFY
    assert events.watch(10) and events.viewer == 10 and (events._client, events._frame) == (10, 20)
    assert c.selected == {10: xlib.STRUCTURE_NOTIFY | xlib.PROPERTY_CHANGE, 20: xlib.STRUCTURE_NOTIFY}

    def handle(*notes):
        for note in notes:
            events._handle(c, note)

    c.props[(1, "_NET_ACTIVE_WINDOW")] = [30]
    handle(N(P, 1, c.atom("_NET_ACTIVE_WINDOW")), N(P, 1, c.atom("_NET_ACTIVE_WINDOW")))  # (said twice: one note)
    handle(N(P, 1, c.atom("_NET_CLIENT_LIST_STACKING")))  # (another of the root's properties: nothing)
    handle(N(P, 10, c.atom("_NET_WM_NAME")), N(P, 10, c.atom("_NET_WM_USER_TIME")), N(P, 30, c.atom("WM_NAME")))
    handle(N(C, 20, 0, (100, 80, 300, 222, 1)))  # (the frame raised: its place as it was)
    handle(N(C, 10, 0, (101 + 0, 81 + 22, 300, 200, 0), True))  # (the window manager's synthetic one: as it was)
    assert events.take() == [("front", 30), ("renamed", 10)] and events.front == 30 and not woken
    assert fronts == [30]
    events.on_front = lambda hwnd: 1 / 0  # (never in the way of the notes)
    c.props[(1, "_NET_ACTIVE_WINDOW")] = [10]
    handle(N(P, 1, c.atom("_NET_ACTIVE_WINDOW")))
    assert events.take() == [("front", 10)] and events.front == 10
    events.on_front = None
    handle(N(C, 20, 0, (140, 80, 300, 222, 1)), N(C, 20, 0, (160, 90, 300, 222, 1)))  # (dragged)
    handle(N(C, 10, 0, (161, 113, 300, 200, 0), True))  # (... and told so by the window manager)
    handle(N(C, 30, 0, (0, 0, 9, 9, 0)), N(xlib.UNMAP_NOTIFY, 30))  # (another window: nothing)
    assert events.take() == [("moved", 10)] and len(woken) == 3  # (one note for the run, a wake at each step)
    handle(N(C, 10, 0, (0, 22, 400, 300, 0)))  # (resized: its own ConfigureNotify, in its frame)
    handle(N(xlib.UNMAP_NOTIFY, 10), N(P, 10, c.atom("WM_STATE")), N(xlib.MAP_NOTIFY, 10))  # (minimised, shown)
    assert events.take() == [("moved", 10)] and len(woken) == 7
    c.parents.update({10: 40, 40: 1})
    c.places[40] = (0, 0, 400, 330, 0)
    handle(N(xlib.REPARENT_NOTIFY, 10))  # (put in another frame: that one watched)
    assert events._frame == 40 and c.selected[20] == 0 and c.selected[40] == xlib.STRUCTURE_NOTIFY
    assert events.take() == [("moved", 10)]
    handle(N(xlib.DESTROY_NOTIFY, 40))  # (the frame gone, the window not)
    assert events.take() == [] and events._frame == 0 and events._client == 10
    handle(N(xlib.DESTROY_NOTIFY, 10), N(C, 10, 0, (1, 2, 3, 4, 0)))  # (closed; its number another's soon)
    assert events.take() == [("closed", 10)] and events._client == 0 and c.selected[10] == 0
    events.on_moved = lambda: 1 / 0
    assert events.watch(30) and (events._client, events._frame) == (30, 0)  # (a window no window manager framed)
    handle(N(C, 30, 0, (510, 0, 50, 50, 0)))  # (never raises)
    assert events.take() == [("moved", 30)]
    assert not events.watch(99) and events.viewer == 99 and events._client == 0  # (no such window: nothing watched)
    assert events.watch(None) and events.viewer == 0 and c.selected[30] == 0
    events.close()
    assert c.closed and not events.active and not events.watch(10) and events.watch(None)


def test_an_event_read_as_the_notes_take_it():
    event = xlib.XEvent()
    event.xconfigure.type, event.xconfigure.window, event.xconfigure.send_event = xlib.CONFIGURE_NOTIFY, 7, 1
    event.xconfigure.x, event.xconfigure.y, event.xconfigure.width, event.xconfigure.height = 5, 6, 300, 200
    assert desktop.x_note(event) == desktop.XNote(xlib.CONFIGURE_NOTIFY, 7, 0, (5, 6, 300, 200, 0), True)
    event = xlib.XEvent()
    event.xproperty.type, event.xproperty.window, event.xproperty.atom = xlib.PROPERTY_NOTIFY, 1, 39
    assert desktop.x_note(event) == desktop.XNote(xlib.PROPERTY_NOTIFY, 1, 39)
    for kind in (xlib.DESTROY_NOTIFY, xlib.UNMAP_NOTIFY, xlib.MAP_NOTIFY, xlib.REPARENT_NOTIFY):
        event = xlib.XEvent()
        event.xdestroywindow.type, event.xdestroywindow.event, event.xdestroywindow.window = kind, 20, 10
        assert desktop.x_note(event) == desktop.XNote(kind, 10)
    event = xlib.XEvent()
    event.type = xlib.KEY_PRESS
    assert desktop.x_note(event) is None


def test_a_press_sizes_a_window_on_the_edge_of_its_frame_not_on_its_own_area():
    framed = ((100, 80, 502, 304), (100, 80, 502, 304), (101, 103, 501, 303))  # (a window manager's frame)
    assert desktop.frame_edge((300, 81), *framed, 4)  # (the frame's top edge)
    assert desktop.frame_edge((300, 303), *framed, 4)  # (its border below)
    assert desktop.frame_edge((100, 200), *framed, 4) and desktop.frame_edge((501, 303), *framed, 4)  # (side, corner)
    assert not desktop.frame_edge((300, 95), *framed, 4)  # (the title bar: moved by it, not sized)
    assert not desktop.frame_edge((103, 200), *framed, 4)  # (the window's own area, near its edge)
    assert not desktop.frame_edge((600, 200), *framed, 4) and not desktop.frame_edge(None, *framed, 4)
    drawn = ((90, 70, 512, 314), (100, 80, 502, 304), (100, 80, 502, 304))  # (a program's own frame and its shadow)
    assert desktop.frame_edge((95, 200), *drawn, 4) and desktop.frame_edge((300, 310), *drawn, 4)  # (the shadow)
    assert not desktop.frame_edge((101, 200), *drawn, 4)  # (on the program's own area: its own press)


def test_the_time_of_the_last_input_from_the_server_s_idle_time(monkeypatch):
    """`last_input` as the X server's idle time gives it: a time of this process's clock that stays the same while no
    input comes (the readings differ by their round trips alone), a later one after an input; 0 where none is told."""
    clock = [100.0]
    idle: list = [4000]
    server = SimpleNamespace(use=contextlib.nullcontext, idle_ms=lambda: idle[0])
    monkeypatch.setattr(desktop, "_reachable", lambda: server)
    monkeypatch.setattr(desktop, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(desktop, "_last_input", [0])
    assert desktop.last_input() == 96000
    clock[0], idle[0] = 100.5, 4510  # (no input: the reading 10 ms off by its round trip)
    assert desktop.last_input() == 96000
    clock[0], idle[0] = 101.0, 4990
    assert desktop.last_input() == 96000
    clock[0], idle[0] = 102.0, 30  # (an input 30 ms ago)
    assert desktop.last_input() == 101970
    idle[0] = None  # (no SYNC on the server, or no IDLETIME)
    assert desktop.last_input() == 0
    monkeypatch.setattr(desktop, "_reachable", lambda: None)
    assert desktop.last_input() == 0


def test_the_foreground_s_notes_as_the_window_events_bring_them(monkeypatch):
    """`ForegroundNotes` on X11: each window the window events say came to the front noted as `fronted` gives it
    (no window in front noted not), at most MAX_NOTES of them, handed over once; closed, its events close."""
    taken: list = []
    closed: list = []
    events = SimpleNamespace(active=True, take=lambda: taken.append(1) or [], close=lambda: closed.append(1))
    monkeypatch.setattr(desktop, "fronted", lambda hwnd, me=None: desktop.Fronted(1.0, hwnd, 7, hwnd, hwnd, ""))
    notes = desktop.ForegroundNotes(events)
    assert notes.hooked
    for hwnd in (5, 0, 6):
        notes._note(hwnd)
    assert [n.hwnd for n in notes.take()] == [5, 6] and taken == [1] and notes.take() == []
    for hwnd in range(1, desktop.MAX_NOTES + 6):
        notes._note(hwnd)
    kept = notes.take()
    assert len(kept) == desktop.MAX_NOTES and kept[-1].hwnd == desktop.MAX_NOTES + 5
    notes.close()
    assert closed == [1] and not notes.hooked and notes.take() == []
    notes.close()
    assert closed == [1]
    assert not desktop.ForegroundNotes().hooked  # (no events: `now` is all it gives)


class _Manager:
    """(on every system) The X server and its window manager as the viewer's window raised, put back, shown again and
    moved asks them: the program's windows 10 (the viewer, in the frame 11, its frame extents 1, 1, 22, 1), 30
    (another program's, over it, drawing its own frame and its shadow) and 50 (TASlation's, on top and in front) in
    that order, bottom to top; with *ewmh* the window manager takes EWMH's requests, without it the X server's own
    are made. What is asked is kept (`asked`); a window mapped is shown, and - with *activates* - put in front."""

    root = 1

    def __init__(self, ewmh: bool = True, activates: bool = False) -> None:
        self.dpy = 1
        self.atoms: dict[str, int] = {}
        self.props = {(1, "_NET_CLIENT_LIST_STACKING"): [10, 30, 50], (1, "_NET_ACTIVE_WINDOW"): [50],
                      (10, "_NET_FRAME_EXTENTS"): [1, 1, 22, 1], (30, "_GTK_FRAME_EXTENTS"): [10, 10, 8, 12]}
        if ewmh:
            self.props[(1, "_NET_SUPPORTED")] = [self.atom(name) for name in (
                "_NET_ACTIVE_WINDOW", "_NET_RESTACK_WINDOW", "_NET_MOVERESIZE_WINDOW")]
        self.activates = activates
        self.minimised: set[int] = set()
        self.pids = {10: 7, 30: 8, 50: os.getpid()}
        self.asked: list[tuple] = []
        self.x11 = SimpleNamespace(
            XRaiseWindow=lambda dpy, w: self.asked.append(("XRaiseWindow", w)),
            XMapWindow=self._map,
            XMoveResizeWindow=lambda dpy, w, x, y, width, height: self.asked.append(
                ("XMoveResizeWindow", w, x, y, width, height)),
            XFlush=lambda dpy: None)

    def set_prop(self, window, name, kind, value) -> None:
        self.asked.append(("XChangeProperty", window, name, kind, list(value)))
        self.props[(window, name)] = list(value)

    def use(self):
        return contextlib.nullcontext(self)

    def atom(self, name: str) -> int:
        return self.atoms.setdefault(name, 400 + len(self.atoms))

    def cardinals(self, window, name):
        return self.props.get((window, name))

    def errors(self) -> list:
        return []

    def send_to_root(self, window, message, data) -> bool:
        self.asked.append((message, window, tuple(data)))
        return True

    def restack(self, windows) -> bool:
        self.asked.append(("XRestackWindows", *windows))
        return True

    def _map(self, dpy, window) -> None:
        self.asked.append(("XMapWindow", window))
        self.minimised.discard(window)
        if self.activates:
            self.props[(1, "_NET_ACTIVE_WINDOW")] = [window]


@pytest.fixture
def manager(monkeypatch):
    """`_Manager`s as the desktop's server (the windows' tree, states and processes as it has them)."""
    made: list[_Manager] = []

    def make(**kw) -> _Manager:
        server = _Manager(**kw)
        made.append(server)
        return server

    monkeypatch.setattr(desktop, "_reachable", lambda: made[-1])
    monkeypatch.setattr(desktop, "_client", lambda c, w: {11: 10}.get(w, w) if w in (10, 11, 30, 50) else 0)
    monkeypatch.setattr(desktop, "_top", lambda c, w: {10: 11}.get(w, w))
    monkeypatch.setattr(desktop, "_viewable", lambda c, w: w not in c.minimised)
    monkeypatch.setattr(desktop, "_minimised", lambda c, w: w in c.minimised)
    monkeypatch.setattr(desktop, "_pid", lambda c, w: c.pids.get(w, 0))
    monkeypatch.setattr(desktop, "_owner_root", lambda c, w: w)
    monkeypatch.setattr(desktop, "_raised", {})
    return make


def test_the_viewer_raised_and_put_back_as_the_window_manager_is_asked(manager):
    """`raise_window` asks for the window on top of the topmost one shown (EWMH's restack request, a pager's, with
    that window as its sibling), noting the window that was above it; `lower_window` asks for it under that one again.
    One already raised, minimised or gone is not raised; one on top already is raised with nothing asked."""
    c = manager()
    raised = desktop.raise_window(11)  # (the frame given: its program's window raised)
    assert raised == desktop.Raised(10, 30)
    assert c.asked == [("_NET_RESTACK_WINDOW", 10, (desktop.SOURCE_PAGER, 50, desktop.STACK_ABOVE, 0, 0))]
    assert desktop.raise_window(10) is None and len(c.asked) == 1  # (raised already)
    desktop.lower_window(raised)
    assert c.asked[1:] == [("_NET_RESTACK_WINDOW", 10, (desktop.SOURCE_PAGER, 30, desktop.STACK_BELOW, 0, 0))]
    desktop.lower_window(raised)  # (put back already: nothing)
    assert len(c.asked) == 2
    on_top = desktop.raise_window(50)
    assert on_top == desktop.Raised(50, 0) and len(c.asked) == 2  # (on top already: nothing asked)
    desktop.lower_window(on_top)  # (nothing was above it: it stays, as Windows' leaves it)
    assert len(c.asked) == 2
    raised = desktop.raise_window(10)  # (`ui.trouble.front`: raised, and left on top)
    desktop.lower_window(dataclasses.replace(raised, above=0))
    assert len(c.asked) == 3 and desktop.raise_window(10) is not None
    c.minimised.add(30)
    assert desktop.raise_window(30) is None and desktop.raise_window(99) is None and desktop.raise_window(0) is None

    desktop._raised.clear()  # (another server's windows)
    c = manager(ewmh=False)  # (no window manager that takes EWMH's requests: the X server's own)
    raised = desktop.raise_window(10)
    desktop.lower_window(raised)
    assert c.asked == [("XRaiseWindow", 10), ("XRestackWindows", 30, 11)]


def test_the_minimised_viewer_shown_again_under_taslation_and_the_foreground_kept(manager):
    """`unminimise_window`: the window mapped (ICCCM's way out of the Iconic state), put directly under TASlation's
    window, and - TASlation's window being in front - that window asked for again (a window manager may have given
    the foreground to the one it showed). Nothing for a window not minimised or gone."""
    c = manager(activates=True)
    c.minimised.add(10)
    assert desktop.unminimise_window(11, 50)
    assert c.asked == [("XMapWindow", 10),
                       ("_NET_RESTACK_WINDOW", 10, (desktop.SOURCE_PAGER, 50, desktop.STACK_BELOW, 0, 0)),
                       ("_NET_ACTIVE_WINDOW", 50, (desktop.SOURCE_PAGER, 0, 10, 0, 0))]
    assert not desktop.unminimise_window(10, 50) and len(c.asked) == 3  # (not minimised now)
    assert not desktop.unminimise_window(99, 50) and not desktop.unminimise_window(0, 50)

    c = manager()  # (another program's window in front: the foreground is not TASlation's to keep)
    c.props[(1, "_NET_ACTIVE_WINDOW")] = [30]
    c.minimised.add(10)
    assert desktop.unminimise_window(10, None)
    assert c.asked == [("XMapWindow", 10)]  # (and nothing to go under)


def test_the_viewer_moved_as_the_window_manager_is_asked(manager):
    """`move_window` puts the window's frame on the rectangle `window_rect` gives: the frame's corner and the
    program's window's size without the frame (EWMH's move and resize, a pager's, by the frame's corner), or the
    window's own place inside the frame where the X server's own request is made; a drawn shadow is laid around."""
    c = manager()
    flags = desktop.NORTH_WEST_GRAVITY | desktop.MOVE_RESIZE_ALL | desktop.SOURCE_PAGER << 12
    assert desktop.move_window(10, (100, 50, 500, 350))
    assert desktop.move_window(30, (100, 50, 500, 350))  # (its own frame: the shadow laid around it)
    assert c.asked == [("_NET_MOVERESIZE_WINDOW", 10, (flags, 100, 50, 398, 277)),
                       ("_NET_MOVERESIZE_WINDOW", 30, (flags, 90, 42, 420, 320))]
    assert not desktop.move_window(10, (100, 50, 100, 350)) and not desktop.move_window(99, (0, 0, 9, 9))
    assert not desktop.move_window(10, (100, 50, 101, 70))  # (no room for the window inside its frame)
    c = manager(ewmh=False)
    assert desktop.move_window(10, (100, 50, 500, 350))
    assert c.asked == [("XMoveResizeWindow", 10, 101, 72, 398, 277)]


def test_a_dialog_shown_quietly_asks_for_no_keys_and_is_kept_over_the_viewer_as_a_dialog_of_it(manager, monkeypatch):
    """Before TASlation's dialog (60, unshown: Tk's window 61 inside it) is shown quietly: its user time 0 (no keys as
    it is mapped) and WM_TRANSIENT_FOR the viewer's program's window (the frame 11 given: its window 10) - properties
    of TASlation's own window alone, nothing asked of the viewer's. Nothing for a window shown already, another
    program's window, a viewer minimised or gone, nor one of TASlation's own windows as the viewer."""
    c = manager()
    clients = {11: 10, 61: 60}
    monkeypatch.setattr(desktop, "_client", lambda c, w: clients.get(w, w) if w in (10, 11, 30, 50, 60, 61) else 0)
    c.pids[60] = os.getpid()
    c.minimised.add(60)  # (unshown: not viewable, as `_viewable` has it in the fake)
    assert desktop.map_without_focus(61) and desktop.dialog_over(61, 11)
    assert c.asked == [("XChangeProperty", 60, "_NET_WM_USER_TIME", xlib.XA_CARDINAL, [0]),
                       ("XChangeProperty", 60, "WM_TRANSIENT_FOR", xlib.XA_WINDOW, [10])]
    assert not desktop.map_without_focus(50) and not desktop.dialog_over(50, 10)  # (shown already)
    c.minimised.add(30)
    assert not desktop.map_without_focus(30) and not desktop.dialog_over(30, 10)  # (another program's)
    assert not desktop.dialog_over(61, 50)  # (TASlation's own window is no viewer)
    assert not desktop.dialog_over(61, 99) and not desktop.dialog_over(61, 0) and not desktop.map_without_focus(0)
    c.minimised.add(10)
    assert not desktop.dialog_over(61, 10)  # (a dialog of a minimised window would be hidden with it)
    assert len(c.asked) == 2
    from taslation.capture import windows

    # (Windows': nothing to ask - SW_SHOWNOACTIVATE shows it without the keys, topmost keeps it over a full screen)
    assert windows.map_without_focus(61) is True and windows.dialog_over(61, 10) is False


def test_the_owner_of_a_dialog_is_followed_within_its_program_alone(monkeypatch):
    """`_owner_root` (Windows' GA_ROOTOWNER) follows WM_TRANSIENT_FOR to the end within one process: TASlation's
    dialog kept over the viewer as a dialog of it (`dialog_over`) stays TASlation's - its own top window -, while a
    viewer's popup of its own dialog leads to the viewer; processes the server cannot tell are taken for one."""
    c = SimpleNamespace(root=1, cardinals=lambda w, name: {(60, "WM_TRANSIENT_FOR"): [10],
                                                            (20, "WM_TRANSIENT_FOR"): [21],
                                                            (21, "WM_TRANSIENT_FOR"): [10]}.get((w, name)))
    pids = {10: 7, 20: 7, 21: 7, 60: os.getpid()}
    monkeypatch.setattr(desktop, "_client", lambda c, w: w)
    monkeypatch.setattr(desktop, "_pid", lambda c, w: pids.get(w, 0))
    assert desktop._owner_root(c, 60) == 60 and desktop._owner_root(c, 20) == 10 and desktop._owner_root(c, 10) == 10
    pids[60] = 0  # (no process known for it: followed, as before)
    assert desktop._owner_root(c, 60) == 10


# ------------------------------------------------------------------ on an X server: a stand-in viewer
STANDIN = r"""
import faulthandler, json, sys, tkinter as tk

faulthandler.dump_traceback_later(15)  # (where it stands, on its error output, should it say nothing for so long)
root = tk.Tk(className="standin")
root.title(sys.argv[1])
root.geometry("320x240+1180+680")  # (out of the way of the other tests' windows, which may be left on the screen)
canvas = tk.Canvas(root, width=320, height=240, highlightthickness=0, borderwidth=0, background="#fa3232")
right = canvas.create_rectangle(160, 0, 2000, 2000, fill="#3232fa", outline="#3232fa")
canvas.pack(fill="both", expand=True)
told = []  # (what the X server told it of its visibility: covered or not, as a program learns it)
canvas.bind("<Visibility>", lambda event: told.append(str(event.state)))
root.update()
# Shown: the window manager maps it in its own time. (Not `wait_visibility`, which waits for a VisibilityNotify to
# come after it is called: one that came during `update` is never seen again, and it waits for good.)
for _ in range(1000):
    if canvas.winfo_viewable():
        break
    root.after(10)
    root.update()


def say():
    root.update()
    print(json.dumps({"canvas": canvas.winfo_id(), "x": canvas.winfo_rootx(), "y": canvas.winfo_rooty(),
                      "width": canvas.winfo_width(), "height": canvas.winfo_height(), "visibility": told[-4:]}),
          flush=True)


def command(*_args):
    line = sys.stdin.readline().strip()
    if line in ("", "quit"):
        root.destroy()
        return
    {"iconify": root.iconify, "deiconify": root.deiconify,
     "recolour": lambda: canvas.configure(background="#32fa32"),  # (its left half green)
     "redraw": lambda: canvas.itemconfigure(right, fill="#3232fa"),  # (the same picture drawn again)
     "grow": lambda: root.geometry("400x300"),
     "fullscreen": lambda: root.attributes("-fullscreen", True),
     "rename": lambda: root.title(sys.argv[1] + " (2)")}.get(line, lambda: None)()
    say()


root.tk.createfilehandler(sys.stdin, tk.READABLE, command)
say()
faulthandler.cancel_dump_traceback_later()
root.mainloop()
"""


def _until(check, seconds: float = 8.0) -> bool:
    """Whether *check* comes true within *seconds* (the window manager and the compositing manager act in their own
    time)."""
    end = time.monotonic() + seconds
    while True:
        if check():
            return True
        if time.monotonic() > end:
            return False
        time.sleep(0.05)


def _line(proc: subprocess.Popen, told, seconds: float = 30.0) -> dict:
    """The stand-in's next answer (one line of JSON); *told*() says why there is none: its exit code (None: it runs)
    and the end of its error output."""
    ready, _, _ = select.select([proc.stdout], [], [], seconds)
    assert ready, f"the stand-in said nothing in {seconds:.0f} s: {told()}"
    line = proc.stdout.readline()
    assert line, f"the stand-in ended: {told()}"
    return json.loads(line)


@pytest.fixture
def standin(tmp_path):
    """The stand-in viewer in a process of its own (`STANDIN`), with what Tk says of its canvas (`facts`) and the
    window of the list that is it (`window`); `send` gives it a command and takes its answer. Its error output goes
    to a file of the test's, which a failure tells (with its exit code and $DISPLAY)."""
    errors = (tmp_path / "standin-errors.txt").open("w+", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-c", STANDIN, TITLE], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=errors, text=True, encoding="utf-8")

    def told() -> str:
        errors.flush()
        errors.seek(0)
        return (f"exit code {proc.poll()}, DISPLAY={os.environ.get('DISPLAY')!r}, its error output: "
                f"{errors.read()[-4000:]!r}")

    try:
        facts = _line(proc, told)
        found: list = []
        assert _until(lambda: found.extend(w for w in desktop.list_windows() if w.pid == proc.pid) or found), told()

        def send(command: str) -> dict:
            proc.stdin.write(command + "\n")
            proc.stdin.flush()
            return _line(proc, told)

        yield SimpleNamespace(proc=proc, pid=proc.pid, facts=facts, window=found[0], send=send)
    finally:
        stream.close(wait=True)  # (the frames of the stand-in a capture of it began: `capture.x11.stream`)
        try:
            proc.stdin.write("quit\n")
            proc.stdin.flush()
            proc.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            proc.kill()
            proc.wait(5)
        for pipe in (proc.stdin, proc.stdout, errors):
            try:
                pipe.close()
            except OSError:  # (the stand-in gone first: what was left to write goes nowhere)
                pass


def _colour(pixels: np.ndarray) -> tuple[int, ...]:
    return tuple(int(v) for v in pixels.reshape(-1, 3).mean(0).round())


def _close(found: tuple[int, ...], want: tuple[int, int, int]) -> bool:
    return all(abs(a - b) <= 12 for a, b in zip(found, want))


def _halves(image) -> tuple[tuple[int, ...], tuple[int, ...]]:
    a = np.asarray(image)
    middle = a.shape[1] // 2
    return _colour(a[:, : middle - 6]), _colour(a[:, middle + 6:])


@needs_x
def test_the_stand_in_is_listed_with_its_title_class_process_and_program(standin):
    w = standin.window
    assert w.title == TITLE and w.class_name == "Standin" and "python" in w.program
    canvas = standin.facts["canvas"]  # (a widget's window answers for its program's window)
    assert desktop.window_title(canvas) == TITLE and desktop.window_class(canvas) == "Standin"
    assert desktop.window_pid(canvas) == standin.pid == desktop.window_pid(w.hwnd)
    assert desktop.find_window(TITLE).hwnd == w.hwnd and w in desktop.match_windows("stand-in viewer")


@needs_x
def test_the_program_s_own_windows_are_left_out_unless_asked_for(hidden_root, standin):
    own = tk.Toplevel(hidden_root)
    own.title("Own test window")
    own.geometry("200x120+700+500")
    own.update()

    def own_listed() -> bool:
        return any(w.title == "Own test window" and w.pid == os.getpid() for w in desktop.list_windows(True))

    assert _until(own_listed)
    assert not any(w.title == "Own test window" for w in desktop.list_windows())
    assert any(w.hwnd == standin.window.hwnd for w in desktop.list_windows())


@needs_x
def test_the_places_of_the_stand_in(hidden_root, standin):
    f, w = standin.facts, standin.window
    box = desktop.client_rect_on_screen(f["canvas"])
    assert box == (f["x"], f["y"], f["width"], f["height"])
    outer = desktop.window_rect(f["canvas"])  # (its top-level window's: the frame the window manager put around it)
    assert outer == desktop.window_rect(w.hwnd) == w.rect == desktop.visible_rect(w.hwnd)
    assert outer[0] <= box[0] and outer[1] <= box[1] and outer[2] >= box[0] + box[2] and outer[3] >= box[1] + box[3]
    screen = (0, 0, hidden_root.winfo_screenwidth(), hidden_root.winfo_screenheight())
    assert desktop.monitor_rect(w.hwnd) == screen
    work = desktop.work_area(w.hwnd)
    assert work is not None and desktop.intersection(work, screen) == work
    assert desktop.window_shown(w.hwnd) and not desktop.window_minimised(w.hwnd)
    assert not desktop.window_maximised(w.hwnd) and not desktop.is_fullscreen(w.hwnd)
    assert desktop.window_exists(f["canvas"]) and isinstance(desktop.window_at_pointer(), int)


@needs_x
def test_the_stand_in_s_own_pixels_even_under_another_window(hidden_root, standin):
    f = standin.facts
    image = desktop.capture_window(f["canvas"])
    assert image.size == (f["width"], f["height"])
    left, right = _halves(image)
    assert _close(left, RED) and _close(right, BLUE), (left, right)

    def on_the_screen(*colours: tuple[int, int, int]) -> bool:
        shown = _halves(desktop.capture_screen_rect(f["x"], f["y"], f["width"], f["height"]))
        return all(_close(c, want) for c, want in zip(shown, colours))

    assert _until(lambda: on_the_screen(RED, BLUE))  # (the screen as it is shown: the stand-in)
    assert not desktop.behind_others(f["canvas"])

    cover = tk.Toplevel(hidden_root, background="#32fa32")
    cover.geometry(f"{f['width'] + 120}x{f['height'] + 160}+{f['x'] - 60}+{f['y'] - 60}")
    cover.attributes("-topmost", True)
    cover.update()
    try:
        assert _until(lambda: desktop.fully_covered(f["canvas"]))
        assert desktop.behind_others(f["canvas"]) and desktop.covered_by_opaque(f["canvas"])
        assert desktop.windows_over(f["canvas"])
        assert _until(lambda: on_the_screen(GREEN, GREEN))  # (the screen shows the cover)
        under = _halves(desktop.capture_window(f["canvas"]))  # (the stand-in's own pixels, not the cover's)
        assert _close(under[0], RED) and _close(under[1], BLUE), under
    finally:
        cover.destroy()
        hidden_root.update()
    assert _until(lambda: not desktop.behind_others(f["canvas"]))


@needs_x
def test_the_stand_in_minimised_and_shown_again(standin):
    w, canvas = standin.window, standin.facts["canvas"]
    standin.send("iconify")
    assert _until(lambda: desktop.window_minimised(w.hwnd))
    assert not desktop.window_shown(w.hwnd) and desktop.visible_rect(w.hwnd) is None
    assert not desktop.fully_covered(canvas)
    with pytest.raises(CaptureError):
        desktop.capture_window(canvas)
    assert any(x.hwnd == w.hwnd for x in desktop.list_windows())  # (minimised, still listed: as on Windows)
    standin.send("deiconify")
    assert _until(lambda: desktop.window_shown(w.hwnd))
    assert _until(lambda: _close(_halves(desktop.capture_window(canvas))[0], RED))  # (drawn anew as it is shown)


@needs_x
def test_the_foreground_given_and_told(hidden_root, standin):
    w = standin.window
    own = tk.Toplevel(hidden_root)
    own.title("Own front window")
    own.geometry("200x120+900+600")
    own.update()
    found: list = []
    assert _until(lambda: found.extend(x for x in desktop.list_windows(True) if x.title == "Own front window") or found)
    mine = found[0].hwnd

    desktop.give_foreground(w.hwnd)
    assert _until(lambda: desktop.foreground_window() == w.hwnd)
    assert desktop.give_foreground(w.hwnd)  # (in front already)
    assert desktop.foreground_owner(desktop.foreground_window(), w.hwnd) == "viewer"
    assert desktop.foreground_owner(w.hwnd, 0) == "other"
    noted = desktop.fronted(w.hwnd)
    assert (noted.hwnd, noted.pid, noted.root, noted.owner, noted.own_class) == (w.hwnd, standin.pid, w.hwnd, w.hwnd,
                                                                                 "")

    desktop.give_foreground(mine)
    assert _until(lambda: desktop.foreground_window() == mine)
    assert desktop.foreground_owner(desktop.foreground_window(), w.hwnd) == "own"
    assert desktop.fronted(mine).own_class  # (a window of this process: its class is kept)
    pid, tops = desktop.front_facts(mine)
    assert pid == os.getpid() and mine in tops and w.hwnd not in tops and desktop.front_facts(0) == (0, ())

    assert desktop.give_foreground(w.hwnd, wait=False)  # (asked, not waited for: a press goes on, the manager decides)
    assert _until(lambda: desktop.foreground_window() == w.hwnd)
    assert w.hwnd in desktop.front_facts(w.hwnd)[1] and desktop.front_facts(w.hwnd)[0] == standin.pid


@needs_x
def test_the_desktop_s_dpi_as_its_settings_put_it_on_the_root(monkeypatch):
    """The desktop's setting as `xrdb` puts it (the root window's RESOURCE_MANAGER), set on the job's own X server
    and put back as it was."""
    c = xlib.shared()
    with c.use():
        before = c.prop(c.root, "RESOURCE_MANAGER")
    try:
        for resources, dpi in ((b"Xft.antialias:\t1\nXft.dpi:\t144\n", 144), (b"Xft.antialias:\t1\n", None)):
            with c.use():
                c.set_prop(c.root, "RESOURCE_MANAGER", xlib.XA_STRING, resources)
            monkeypatch.setattr(desktop, "_dpi_kept", (float("-inf"), None))
            assert desktop.screen_dpi() == dpi
            from taslation import capture
            from taslation.capture.x11 import layer

            assert capture.screen_dpi is desktop.screen_dpi and layer.viewer_dpi(5) == (dpi or 96)
    finally:
        with c.use():
            c.set_prop(c.root, "RESOURCE_MANAGER", xlib.XA_STRING, before[2] if before else b"")
            c.x11.XFlush(c.dpy)
        monkeypatch.setattr(desktop, "_dpi_kept", (float("-inf"), None))


@needs_x
def test_the_window_events_of_the_stand_in(hidden_root, standin):
    """The X server's events as Windows' notes, on the job's Xvfb: the window in front given to a window of the test's
    and back to the stand-in, the stand-in renamed, resized, minimised and shown again, and closed - all by the windows'
    own requests (the window manager's and Tk's), nothing sent to the stand-in."""
    from taslation import capture

    w = standin.window
    events = desktop.WindowEvents.start()
    assert events is not None and events.active and capture.WindowEvents is desktop.WindowEvents
    seen: list[tuple[str, int]] = []
    woken: list[int] = []

    def noted(note: tuple[str, int]) -> bool:
        return _until(lambda: seen.extend(events.take()) or note in seen)

    own = tk.Toplevel(hidden_root)
    try:
        events.on_moved = lambda: woken.append(1)
        assert events.watch(w.hwnd) and events.viewer == w.hwnd
        own.title("Own events window")
        own.geometry("200x120+900+600")
        own.update()
        found: list = []
        assert _until(lambda: found.extend(x for x in desktop.list_windows(True) if x.title == "Own events window")
                      or found)
        desktop.give_foreground(found[0].hwnd)
        assert noted(("front", found[0].hwnd))
        desktop.give_foreground(w.hwnd)
        assert noted(("front", w.hwnd)) and events.front == w.hwnd
        standin.send("rename")
        assert noted(("renamed", w.hwnd))
        seen.clear()
        standin.send("grow")
        assert noted(("moved", w.hwnd)) and woken
        seen.clear()
        standin.send("iconify")
        assert noted(("moved", w.hwnd))
        standin.send("deiconify")
        assert _until(lambda: desktop.window_shown(w.hwnd))
        standin.proc.stdin.write("quit\n")
        standin.proc.stdin.flush()
        standin.proc.wait(10)
        assert noted(("closed", w.hwnd))
    finally:
        events.close()
        own.destroy()
        hidden_root.update()
    assert not events.active


@needs_x
def test_where_a_press_would_size_the_stand_in(standin):
    """`sized_at` over the window manager's frame (openbox's) - read, nothing pressed: the frame's top edge sizes the
    window, its own area does not, nor anything off it."""
    w, f = standin.window, standin.facts
    outer = desktop.window_rect(w.hwnd)
    assert outer[1] < f["y"], (outer, f)  # (framed: a title bar above the window's own area)
    assert desktop.sized_at(w.hwnd, ((outer[0] + outer[2]) // 2, outer[1]), 4)
    assert desktop.sized_at(f["canvas"], ((outer[0] + outer[2]) // 2, outer[1]), 4)  # (a widget's: its program's)
    assert not desktop.sized_at(w.hwnd, (f["x"] + f["width"] // 2, f["y"] + f["height"] // 2), 4)
    assert not desktop.sized_at(w.hwnd, (outer[2] + 40, outer[3] + 40), 4)
    assert not desktop.sized_at(0, (outer[0], outer[1]), 4) and not desktop.sized_at(w.hwnd, None, 4)


def _own_window(root: tk.Tk, title: str, geometry: str) -> tuple[tk.Toplevel, int]:
    """A window of the test's own (a Tk Toplevel of *root*, which takes it with it at the test's end) shown with
    *title* at *geometry*, and its program's window as the list names it."""
    own = tk.Toplevel(root)
    own.title(title)
    own.geometry(geometry)
    own.update()
    found: list = []
    assert _until(lambda: found.extend(x for x in desktop.list_windows(True) if x.title == title) or found)
    return own, found[0].hwnd


def _cover(f: dict) -> str:
    """The geometry of a window over all of the stand-in's own area (*f*: its facts)."""
    return f"{f['width'] + 120}x{f['height'] + 160}+{f['x'] - 60}+{f['y'] - 60}"


@needs_x
def test_the_foreground_noted_as_the_x_server_tells_it(hidden_root, standin):
    """`ForegroundNotes` on the job's Xvfb: the window in front given to a window of the test's and back to the
    stand-in, each change noted as `fronted` gives it (the class of the test's own window kept, nothing of the
    stand-in's but its process and windows); closed, no note comes."""
    from taslation import capture

    w = standin.window
    notes = desktop.ForegroundNotes.start()
    assert notes is not None and notes.hooked and capture.ForegroundNotes is desktop.ForegroundNotes
    seen: list = []

    def noted(hwnd: int) -> bool:
        return _until(lambda: seen.extend(notes.take()) or any(n.hwnd == hwnd for n in seen))

    try:
        _, mine = _own_window(hidden_root, "Own notes window", "200x120+900+600")
        desktop.give_foreground(mine)
        assert noted(mine)
        note = next(n for n in seen if n.hwnd == mine)
        assert (note.pid, note.root) == (os.getpid(), mine) and note.own_class
        desktop.give_foreground(w.hwnd)
        assert noted(w.hwnd)
        note = next(n for n in seen if n.hwnd == w.hwnd)
        assert (note.pid, note.root, note.owner, note.own_class) == (standin.pid, w.hwnd, w.hwnd, "")
        assert notes.now().hwnd == w.hwnd and not any(n.hwnd == 0 for n in seen)
    finally:
        notes.close()
    assert not notes.hooked
    notes.take()  # (what came before it closed)
    desktop.give_foreground(mine)
    assert _until(lambda: desktop.foreground_window() == mine)
    time.sleep(0.2)
    assert notes.take() == []  # (closed: none comes)


@needs_x
def test_the_time_of_the_last_input_as_the_x_server_tells_it():
    """The X server's idle time read as the time of the last input: with no input on the job's Xvfb, the same time
    at every reading (the readings' own round trips are no input)."""
    from taslation import capture

    first = desktop.last_input()
    assert first > 0 and capture.last_input is desktop.last_input
    time.sleep(0.2)
    assert desktop.last_input() == first


def nudge_pointer() -> None:
    """The pointer moved by one pixel and back by XTest, on the X server of $DISPLAY - only ever called by a test
    marked `sends_keys`: the workflow's own Xvfb."""
    assert may_send_keys()
    xtst = ctypes.CDLL("libXtst.so.6")
    xtst.XTestFakeRelativeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
    c = xlib.Connection()
    try:
        with c.lock:
            for dx in (1, -1):
                xtst.XTestFakeRelativeMotionEvent(c.dpy, dx, 0, 0)
            c.x11.XSync(c.dpy, 0)
    finally:
        c.close()


@sends_keys
@needs_x
def test_a_move_of_the_pointer_is_an_input():
    """The pointer moved (XTest, on the job's own Xvfb: `sends_keys`): a later time of the last input."""
    before = desktop.last_input()
    time.sleep(0.2)
    nudge_pointer()
    assert _until(lambda: desktop.last_input() > before + 150)


@needs_x
def test_the_stand_in_raised_for_a_look_and_put_back(hidden_root, standin):
    """Under a window of the test's that covers it and has the foreground, the stand-in raised for a look
    (`raise_window`: on top, the foreground left where it is) and put back under that window (`lower_window`) - by
    the window manager's requests (openbox's), no key, no click."""
    from taslation import capture

    w, canvas = standin.window, standin.facts["canvas"]
    _, mine = _own_window(hidden_root, "Own cover window", _cover(standin.facts))
    desktop.give_foreground(mine)
    assert _until(lambda: desktop.foreground_window() == mine and desktop.fully_covered(canvas))
    raised = desktop.raise_window(w.hwnd)
    assert raised is not None and (raised.hwnd, raised.above) == (w.hwnd, mine), raised
    assert desktop.raise_window(w.hwnd) is None  # (raised already)
    assert _until(lambda: not desktop.behind_others(canvas))
    assert desktop.foreground_window() == mine  # (the foreground left where it was)
    desktop.lower_window(raised)
    assert _until(lambda: desktop.fully_covered(canvas)) and desktop.foreground_window() == mine
    assert capture.raise_window is desktop.raise_window and capture.lower_window is desktop.lower_window


@needs_x
def test_the_minimised_stand_in_shown_again_under_a_window_of_the_test_s(hidden_root, standin):
    """The stand-in minimised and shown again (`unminimise_window`, as a viewer chosen minimised is) under a window
    of the test's that has the foreground and keeps it: the window manager (openbox) gives the foreground to the
    window it shows, and is asked for the test's window again."""
    from taslation import capture

    w, canvas = standin.window, standin.facts["canvas"]
    _, mine = _own_window(hidden_root, "Own window over it", _cover(standin.facts))
    desktop.give_foreground(mine)
    assert _until(lambda: desktop.foreground_window() == mine)
    standin.send("iconify")
    assert _until(lambda: desktop.window_minimised(w.hwnd))
    assert desktop.unminimise_window(w.hwnd, mine)
    assert _until(lambda: desktop.window_shown(w.hwnd))
    assert _until(lambda: desktop.foreground_window() == mine and desktop.fully_covered(canvas)), (
        desktop.foreground_window(), mine, desktop.windows_over(canvas))
    assert not desktop.unminimise_window(w.hwnd, mine)  # (not minimised: nothing)
    assert capture.unminimise_window is desktop.unminimise_window


@needs_x
def test_the_stand_in_moved_and_resized_where_its_frame_is_asked_to_be(standin):
    """`move_window` with the rectangle `window_rect` gives: the stand-in's frame there, its size with it - asked of
    the window manager (openbox), as a pager asks - and back where it was."""
    from taslation import capture

    w = standin.window
    before = desktop.window_rect(w.hwnd)
    there = (before[0] - 40, before[1] - 30, before[2] + 20, before[3] + 10)
    assert desktop.move_window(w.hwnd, there)
    assert _until(lambda: desktop.window_rect(w.hwnd) == there), (desktop.window_rect(w.hwnd), there)
    assert desktop.move_window(w.hwnd, before)
    assert _until(lambda: desktop.window_rect(w.hwnd) == before), (desktop.window_rect(w.hwnd), before)
    assert desktop.window_shown(w.hwnd) and capture.move_window is desktop.move_window


@needs_x
def test_the_stand_in_gone(standin):
    w, canvas = standin.window, standin.facts["canvas"]
    standin.proc.stdin.write("quit\n")
    standin.proc.stdin.flush()
    standin.proc.wait(10)
    assert _until(lambda: not desktop.window_exists(canvas) and not desktop.window_exists(w.hwnd))
    with pytest.raises(CaptureError) as caught:
        desktop.capture_window(canvas)
    assert caught.value.message.code == "viewer.gone"
    assert desktop.window_title(w.hwnd) == "" and desktop.window_pid(w.hwnd) == 0
    assert desktop.monitor_rect(w.hwnd) is None and not desktop.window_shown(w.hwnd)
    assert not any(x.hwnd == w.hwnd for x in desktop.list_windows())


# ------------------------------------------------------------------ what Windows' alone does, and X11's own ways
YELLOW = (250, 250, 50)


def _pumped(root: tk.Tk, check, seconds: float = 8.0) -> bool:
    """`_until` with the test's Tk loop run meanwhile (the dialogs' own `after` calls: `layout._keys_kept`)."""
    def look() -> bool:
        root.update()
        return bool(check())

    return _until(look, seconds)


def _quiet_dialog(root: tk.Tk, title: str, geometry: str) -> tk.Toplevel:
    """A dialog of the test's as TASlation's are before they are shown quietly: made, withdrawn and placed (yellow all
    over, so that the screen tells whether it is in sight)."""
    d = tk.Toplevel(root, background="#fafa32")
    d.title(title)
    d.withdraw()
    d.geometry(geometry)
    d.update_idletasks()
    return d


def _stacked_over(upper: int, lower: int) -> bool:
    """Whether the window manager stacks the program's window *upper* above *lower* (`_NET_CLIENT_LIST_STACKING`)."""
    c = xlib.shared()
    with c.use():
        order = c.cardinals(c.root, "_NET_CLIENT_LIST_STACKING") or []
    return upper in order and lower in order and order.index(upper) > order.index(lower)


def _shown_quietly(root: tk.Tk, standin, title: str, geometry: str, monkeypatch) -> tuple[tk.Toplevel, int]:
    """With the stand-in as the viewer chosen and in front: a dialog shown quietly (`layout.show_quietly`, as a box
    that came by itself is), waited for on the screen; it and its program's window."""
    from taslation.ui import layout

    w = standin.window
    monkeypatch.setattr(root, "selected", SimpleNamespace(hwnd=w.hwnd), raising=False)
    desktop.give_foreground(w.hwnd)
    assert _until(lambda: desktop.foreground_window() == w.hwnd)
    d = _quiet_dialog(root, title, geometry)
    layout.show_quietly(d)
    found: list = []
    assert _pumped(root, lambda: found.extend(x for x in desktop.list_windows(True) if x.title == title) or found)
    assert _pumped(root, lambda: desktop.window_shown(found[0].hwnd))
    time.sleep(0.2)
    root.update()
    return d, found[0].hwnd


@needs_x
def test_a_dialog_shown_quietly_leaves_the_keys_with_the_stand_in_and_lies_over_it(hidden_root, standin, monkeypatch):
    """A dialog that comes by itself while the stand-in has the keys (`layout.show_quietly`): shown without them - the
    window manager asked not to give them (`map_without_focus`), and given back where it did (`_keys_kept`) -, over the
    stand-in as a dialog of it for the window manager (`dialog_over`), waiting for a click (``_see_quiet``)."""
    w = standin.window
    d, mine = _shown_quietly(hidden_root, standin, "Quiet dialog", "220x140+1150+650", monkeypatch)
    time.sleep(0.8)  # (past the last look of `_keys_kept`)
    assert _pumped(hidden_root, lambda: desktop.foreground_window() == w.hwnd), (
        desktop.foreground_window(), w.hwnd, mine)
    assert d._see_quiet and _stacked_over(mine, w.hwnd)
    c = xlib.shared()
    with c.use():
        assert (c.cardinals(mine, "WM_TRANSIENT_FOR") or [0])[0] == w.hwnd
        assert (c.cardinals(mine, "_NET_WM_USER_TIME") or [None])[0] == 0
        assert desktop._owner_root(c, mine) == mine  # (TASlation's own still, not a dialog of the stand-in's)
    assert desktop.fronted(mine).root == mine and desktop.foreground_owner(mine, w.hwnd) == "own"
    if getattr(d, "_see_keys_back", 0):
        warnings.warn("the window manager gave a dialog shown quietly the keys: they were given back")


@needs_x
def test_a_dialog_shown_quietly_is_in_sight_over_a_full_screen_stand_in_with_the_keys(hidden_root, standin,
                                                                                      monkeypatch):
    """The stand-in full screen with the keys - EWMH stacks such a window above every window "above" (Tk's
    ``-topmost``) -: a dialog shown quietly is on the screen over it all the same, as a dialog of it (Windows makes it
    topmost), and the keys stay with the stand-in."""
    w = standin.window
    standin.send("fullscreen")
    assert _until(lambda: desktop.is_fullscreen(w.hwnd))
    d, mine = _shown_quietly(hidden_root, standin, "Quiet over full screen", "220x140+300+300", monkeypatch)
    box = desktop.client_rect_on_screen(mine)
    assert box is not None

    def in_sight() -> bool:
        shown = desktop.capture_screen_rect(box[0] + 20, box[1] + 20, box[2] - 40, box[3] - 40)
        return _close(_colour(np.asarray(shown)), YELLOW)

    assert _pumped(hidden_root, in_sight), _colour(np.asarray(desktop.capture_screen_rect(*box)))
    assert _stacked_over(mine, w.hwnd) and desktop.foreground_window() == w.hwnd


@needs_x
def test_a_dialog_gone_leaves_the_keys_with_the_viewer(hidden_root, standin, monkeypatch):
    """A dialog shown quietly, clicked (the keys given to it, as the window manager gives them to a window clicked) and
    closed: the keys go back to the stand-in - the window manager gives them to the window the dialog was of, or to
    none, where TASlation's tick gives them to the viewer as on Windows (`seethrough.hand_back`, `_root_in_front`)."""
    from taslation.ui import seethrough

    w = standin.window
    d, mine = _shown_quietly(hidden_root, standin, "Dialog that goes", "220x140+1150+650", monkeypatch)
    d._see_clicked = True  # (the person went to it: `_keys_kept` leaves it so)
    desktop.give_foreground(mine)
    assert _pumped(hidden_root, lambda: desktop.foreground_window() == mine)
    d.destroy()
    hidden_root.update()
    closed_at = time.monotonic()
    assert _until(lambda: desktop.foreground_window() in (w.hwnd, 0) and desktop.foreground_window() != mine)
    app = SimpleNamespace(_see_hidden=True, _own_hwnd=lambda: 1, selected=SimpleNamespace(hwnd=w.hwnd),
                          _see_closed_at=closed_at)  # (TASlation's hidden window: override-redirect, never in front)
    if desktop.foreground_window() == 0:
        warnings.warn("the window manager gave the keys to no window as the dialog went: handed back by TASlation")
        assert seethrough.hand_back(app)
    assert _until(lambda: desktop.foreground_window() == w.hwnd)


@needs_x
def test_a_stand_in_covered_wholly_still_draws_and_its_drawing_is_read(hidden_root, standin):
    """Why the viewer is not kept under TASlation's window on X11 (`capture.keep_viewer_under`, `ui.order`: Windows'
    alone): covered wholly by another window, the stand-in draws anew (its left half green) and its drawing is read -
    the compositing manager keeps its pixels whatever lies over it. What the X server told it of being covered is
    noted (a warning), not judged: a program that stopped drawing when told so would need what Windows has."""
    if not xlib.shared().compositing():
        pytest.skip("no compositing manager on this X server")
    f = standin.facts
    _own_window(hidden_root, "Own cover window", _cover(f))
    assert _until(lambda: desktop.fully_covered(f["canvas"]))
    standin.send("recolour")
    assert _until(lambda: _close(_halves(desktop.capture_window(f["canvas"]))[0], GREEN))
    assert desktop.fully_covered(f["canvas"])
    told = standin.send("look")["visibility"]
    warnings.warn(f"what the X server told the covered stand-in of its visibility: {told}")
