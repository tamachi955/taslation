"""The window events on macOS (`taslation.capture.macos.events`, given as the `desktop` service's `WindowEvents` and
`ForegroundNotes` there: by polling, stage 3b of the port): what needs no window server on every system (the notes a
look makes of what changed - the window in front, the watched window renamed, moved or resized, minimised or shown
again, closed -, one note for a drag, a window server that does not answer taken for no change, the thread's life, the
log of the foreground), and on GitHub's macOS runner the notes of the stand-in viewer of tests/test_macos_desktop.py
renamed, grown, minimised and shown again, and closed. Nothing is sent to the window server but the stand-in's own
requests."""

from __future__ import annotations

import threading
import time

import pytest
from test_macos_desktop import mac_standin  # noqa: F401 (the fixture)
from test_x11_desktop import _until

from taslation.capture.macos import desktop, events, quartz
from taslation.capture.windows import Fronted


class Screen:
    """The window server as a look asks it, stood in: the window in front, each window's (title, bounds, on the
    screen) - None: gone; "down": the window server does not answer."""

    def __init__(self) -> None:
        self.front = 0
        self.windows: dict[int, object] = {}

    def look(self, hwnd: int):
        found = self.windows.get(hwnd)
        if found == "down":
            raise OSError("the window server did not answer")
        return found


def _events(screen: Screen, every_s: float = events.EVENTS_S) -> events.WindowEvents:
    return events.WindowEvents(look=screen.look, front=lambda: screen.front, every_s=every_s)


def test_a_look_notes_what_changed_since_the_last_one():
    screen = Screen()
    screen.windows[7] = ("Page 1", (10.0, 20.0, 800.0, 600.0), True)
    ev = _events(screen)
    moved: list[int] = []
    fronts: list[int] = []
    ev.on_moved, ev.on_front = lambda: moved.append(1), fronts.append
    assert ev.watch(7) and ev.viewer == 7
    ev.look()
    assert ev.take() == [] and ev.looks == 1  # (nothing changed; no window in front is no note)
    screen.front = 7
    ev.look()
    assert ev.take() == [("front", 7)] and ev.front == 7 and fronts == [7]
    screen.windows[7] = ("Page 2", (10.0, 20.0, 800.0, 600.0), True)  # (a browser's tab: its title)
    ev.look()
    assert ev.take() == [("renamed", 7)] and not moved
    for x in (11.0, 12.0, 13.0):  # (dragged: one note while untaken, the layer poked at each move)
        screen.windows[7] = ("Page 2", (x, 20.0, 800.0, 600.0), True)
        ev.look()
    assert ev.take() == [("moved", 7)] and len(moved) == 3
    screen.windows[7] = ("Page 2", (13.0, 20.0, 800.0, 600.0), False)  # (minimised, another Space, hidden)
    ev.look()
    screen.windows[7] = "down"  # (the window server not answering: no change, no closing)
    ev.look()
    assert ev.take() == [("moved", 7)] and ev.viewer == 7
    screen.windows[7] = ("Page 2", (13.0, 20.0, 800.0, 600.0), True)
    ev.look()
    assert ev.take() == [("moved", 7)]  # (shown again)
    del screen.windows[7]
    ev.look()
    assert ev.take() == [("closed", 7)] and ev.viewer == 0  # (its number may be another window's soon)
    ev.look()
    assert ev.take() == []


def test_a_window_watched_is_one_that_exists_and_another_takes_its_place():
    screen = Screen()
    screen.windows.update({7: ("A", (0.0, 0.0, 10.0, 10.0), True), 8: ("B", (0.0, 0.0, 10.0, 10.0), True)})
    ev = _events(screen)
    assert not ev.watch(9) and ev.viewer == 0  # (no such window: none watched)
    assert ev.watch(7) and ev.watch(8) and ev.viewer == 8
    screen.windows[7] = ("A2", (0.0, 0.0, 10.0, 10.0), True)
    ev.look()
    assert ev.take() == []  # (the window watched before: nothing of it)
    screen.windows[8] = "down"
    assert ev.watch(8)  # (the window server not answering: watched, its state taken at the next look)
    screen.windows[8] = ("B", (0.0, 0.0, 10.0, 10.0), True)
    ev.look()
    screen.windows[8] = ("B", (5.0, 0.0, 10.0, 10.0), True)
    ev.look()
    assert ev.take() == [("moved", 8)]
    assert ev.watch(None) and ev.viewer == 0


def test_the_notes_kept_are_bounded_while_none_takes_them():
    screen = Screen()
    ev = _events(screen)
    for n in range(events.MAX_NOTES + 10):
        screen.front = n + 1
        ev.look()
    notes = ev.take()
    assert len(notes) == events.MAX_NOTES and notes[-1] == ("front", events.MAX_NOTES + 10)


def test_the_thread_looks_every_so_often_and_ends_at_close():
    screen = Screen()
    screen.windows[7] = ("A", (0.0, 0.0, 10.0, 10.0), True)
    ev = _events(screen, every_s=0.01)
    ev._thread = threading.Thread(target=ev._run, daemon=True)
    ev._thread.start()
    assert ev.active
    try:
        ev.watch(7)
        screen.front = 7
        assert _until(lambda: ("front", 7) in ev.notes, 5.0)
        screen.windows[7] = ("A", (1.0, 0.0, 10.0, 10.0), True)
        assert _until(lambda: ("moved", 7) in ev.notes, 5.0) and ev.looks >= 2
    finally:
        ev.close()
    assert not ev.active and ev.viewer == 0


def test_a_window_s_state_as_the_window_server_lists_it(monkeypatch):
    window = quartz.Window(number=7, layer=0, bounds=(1.0, 2.0, 3.0, 4.0), alpha=1.0, pid=9, owner="Viewer",
                           name="Page", onscreen=True)
    monkeypatch.setattr(quartz, "window", lambda n: window if n == 7 else None)
    monkeypatch.setattr(quartz, "window_list", lambda option, relative=0: [window])
    assert events._state(7) == ("Page", (1.0, 2.0, 3.0, 4.0), True)
    assert events._state(8) is None  # (gone: the window server answers, without it)
    monkeypatch.setattr(quartz, "window_list", lambda option, relative=0: None)
    with pytest.raises(OSError):
        events._state(8)  # (no answer: never taken for gone)


def test_off_macos_there_are_no_window_events_and_the_desktop_gives_these(monkeypatch):
    if not events.ON_MACOS:
        assert events.WindowEvents.start() is None and events.ForegroundNotes.start() is None
    assert desktop.WindowEvents is events.WindowEvents and desktop.ForegroundNotes is events.ForegroundNotes
    assert "WindowEvents" in desktop.PROVIDES and "ForegroundNotes" in desktop.PROVIDES
    monkeypatch.setattr(events, "ON_MACOS", True)
    monkeypatch.setattr(quartz, "window_list", lambda option, relative=0: None)  # (no window server)
    assert events.WindowEvents.start() is None


def test_the_log_of_the_foreground_notes_each_window_come_to_the_front(monkeypatch):
    made: list[int] = []
    monkeypatch.setattr(desktop, "fronted", lambda hwnd, me=None: made.append(hwnd) or Fronted(1.0, hwnd, 9, hwnd,
                                                                                              hwnd, ""))
    monkeypatch.setattr(desktop, "foreground_window", lambda: 12)
    screen = Screen()
    ev = _events(screen)
    notes = events.ForegroundNotes(ev)
    ev.on_front = notes._note
    for front in (11, 0, 12):
        screen.front = front
        ev.look()
    assert [n.hwnd for n in notes.take()] == [11, 12] and ev.notes == []  # (none: no note; its own notes dropped)
    assert notes.now().hwnd == 12 and not notes.hooked  # (no thread here)
    notes.close()
    assert notes._events is None


# ------------------------------------------------------------------ on macOS: the stand-in viewer's window
def test_the_stand_in_s_window_renamed_grown_minimised_and_closed_is_noted(mac_standin, capsys):
    hwnd = mac_standin.hwnd
    ev = events.WindowEvents.start()
    assert ev is not None and ev.active
    try:
        assert ev.watch(hwnd)
        seen: list = []

        def noted(note) -> bool:
            seen.extend(ev.take())
            return note in seen

        for command, note in (("rename", ("renamed", hwnd)), ("grow", ("moved", hwnd)), ("iconify", ("moved", hwnd)),
                              ("deiconify", ("moved", hwnd))):
            seen.clear()
            mac_standin.send(command)
            assert _until(lambda: noted(note), 5.0), (command, seen)
        mac_standin.send("front")  # (the stand-in asks to come in front: macOS may let it or not)
        came = _until(lambda: noted(("front", hwnd)), 3.0)
        with capsys.disabled():
            print(f"\n::notice title=The window events on macOS::the stand-in come in front noted: {came} "
                  f"(in front: {desktop.foreground_window()}); {ev.looks} looks", flush=True)
        mac_standin.proc.stdin.write("quit\n")  # (it ends: its window closed)
        mac_standin.proc.stdin.flush()
        assert _until(lambda: noted(("closed", hwnd)), 10.0), seen
        assert ev.viewer == 0
    finally:
        ev.close()
    assert not ev.active
    time.sleep(0.05)
