"""The window events on macOS (`taslation.capture.macos.events`, given as the `desktop` service's `WindowEvents` and
`ForegroundNotes` there: looked at by a thread woken by the Accessibility API's notes of the programs concerned, and
every so often all the same): what needs no window server on every system (the notes a look makes of what changed - the
window in front, the watched window renamed, moved or resized, minimised or shown again, closed -, one note for a drag,
a window server that does not answer taken for no change, the thread's life, the log of the foreground; the observers
of the programs with the API and the run loop stood in - set and let go of as the programs come and go, a program that
does not take them or does not tell polled as before, a note that wakes the thread at once), and on GitHub's macOS
runner the notes of the stand-in viewer of tests/test_macos_desktop.py renamed, grown, minimised and shown again, and
closed, and how soon a move and a resize of it are noted by the notes and by the polling of before. Nothing is sent to
the window server but the stand-in's own requests."""

from __future__ import annotations

import ctypes
import os
import statistics
import threading
import time

import pytest
from test_macos_desktop import mac_standin  # noqa: F401 (the fixture)
from test_x11_desktop import _until

from taslation.capture.macos import desktop, events, quartz
from taslation.capture.windows import Fronted
from taslation.osys import macos as mac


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
    # (no observer of a real program's: on the macOS runner the numbers of these windows may be real ones)
    return events.WindowEvents(look=screen.look, front=lambda: screen.front, every_s=every_s, observe=False)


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


# ------------------------------------------------------------------ the programs' observers, stood in
STRING_OF = {name: 1000 + n for n, name in enumerate(events.NOTIFICATIONS)}  # (each note's name as a CFString)
NAME_OF = {string: name for name, string in STRING_OF.items()}


class FakeAX:
    """The Accessibility API's observers as `events.Observers` asks them, stood in: a process in *refused* takes no
    observer; one in *disabled* accepts no note (kAXErrorAPIDisabled: no permission); one in *windowless* none of its
    windows' (kAXErrorNotificationUnsupported); *loop*'s `post` calls an observer's callback as its run loop would."""

    def __init__(self, refused=(), disabled=(), windowless=()) -> None:
        self.refused, self.disabled, self.windowless = set(refused), set(disabled), set(windowless)
        self.observers: dict[int, tuple[int, object]] = {}  # observer -> (its process, its callback)
        self.added: list[tuple[int, str]] = []
        self.removed: list[tuple[int, str]] = []
        self.timeouts: list[tuple[int, float]] = []
        self._next = 500

    def AXUIElementCreateApplication(self, pid):  # noqa: N802
        return 10_000 + pid

    def AXUIElementSetMessagingTimeout(self, element, seconds):  # noqa: N802
        self.timeouts.append((element - 10_000, seconds))
        return 0

    def AXObserverCreate(self, pid, callback, ref):  # noqa: N802
        if pid in self.refused:
            return -25204  # (kAXErrorCannotComplete)
        self._next += 1
        ref._obj.value = self._next
        self.observers[self._next] = (pid, callback)
        return 0

    def AXObserverAddNotification(self, observer, element, string, refcon):  # noqa: N802
        pid, name = self.observers[observer][0], NAME_OF[string]
        if pid in self.disabled:
            return -25211
        if pid in self.windowless and name in events.WINDOW_NOTES:
            return -25207
        if (pid, name) in self.added:
            return events.AX_ALREADY
        self.added.append((pid, name))
        return 0

    def AXObserverRemoveNotification(self, observer, element, string):  # noqa: N802
        self.removed.append((self.observers[observer][0], NAME_OF[string]))
        return 0

    def AXObserverGetRunLoopSource(self, observer):  # noqa: N802
        return 20_000 + observer

    def post(self, pid: int, name: str) -> None:
        """(the run loop's thread) The note *name* of the process *pid*'s, as its observer's callback has it."""
        observer, (_pid, callback) = next((o, v) for o, v in self.observers.items() if v[0] == pid)
        callback(observer, 10_000 + pid, STRING_OF[name], None)


class FakeLoop:
    """CoreFoundation's run loop of the events' thread, stood in: the sources added, `CFRunLoopRunInMode` waiting until
    its time, a stop while it runs (one while it does not is lost, as CoreFoundation's), or a note `post`ed - handed to
    *ax*'s observer on the waiting thread, as a source's."""

    def __init__(self, ax: FakeAX) -> None:
        self.ax = ax
        self.sources: list[object] = []
        self.runs = 0
        self._cond = threading.Condition()
        self._pending: list[tuple[int, str]] = []
        self._running = self._stopped = False

    def CFRunLoopGetCurrent(self):  # noqa: N802
        return 77

    def CFRunLoopAddSource(self, loop, source, mode):  # noqa: N802
        assert (loop, mode) == (77, "default")
        self.sources.append(source)

    def CFRunLoopRemoveSource(self, loop, source, mode):  # noqa: N802
        self.sources.remove(source)

    def CFRunLoopStop(self, loop):  # noqa: N802
        with self._cond:
            if self._running:
                self._stopped = True
                self._cond.notify_all()

    def CFRunLoopRunInMode(self, mode, seconds, after_source):  # noqa: N802
        assert mode == "default" and after_source
        self.runs += 1
        if not self.sources:
            return events.RUN_FINISHED
        end = time.monotonic() + seconds
        with self._cond:
            self._running = True
            try:
                while True:
                    if self._stopped:
                        self._stopped = False
                        return 2  # (kCFRunLoopRunStopped)
                    if self._pending:
                        note = self._pending.pop(0)
                        break
                    left = end - time.monotonic()
                    if left <= 0:
                        return 3  # (kCFRunLoopRunTimedOut)
                    self._cond.wait(left)
            finally:
                self._running = False
        self.ax.post(*note)
        return 4  # (kCFRunLoopRunHandledSource)

    def post(self, pid: int, name: str) -> None:
        with self._cond:
            self._pending.append((pid, name))
            self._cond.notify_all()


def _observers(ax: FakeAX, noted=None) -> tuple[events.Observers, list]:
    released: list = []
    got: list[str] = []
    observers = events.Observers(ax, FakeLoop(ax), noted or got.append, mode="default", names=NAME_OF.get,
                                 strings=STRING_OF.get, release=released.append)
    return observers, released


def test_an_observer_is_set_for_each_program_that_matters_and_let_go_of_with_it():
    ax = FakeAX()
    observers, released = _observers(ax)
    loop = observers.cf
    observers.follow({0, os.getpid(), 501, 502})  # (none for no process, none for TASlation's own)
    assert sorted(observers.observed) == [501, 502] and observers.told(501) and not observers.told(os.getpid())
    assert sorted({pid for pid, _name in ax.added}) == [501, 502]
    assert {name for pid, name in ax.added if pid == 501} == set(events.NOTIFICATIONS)
    assert sorted(ax.timeouts) == [(501, quartz.AX_TIMEOUT_S), (502, quartz.AX_TIMEOUT_S)]  # (set before any request)
    assert len(loop.sources) == 2
    observers.follow({501, 502})  # (the same programs: nothing asked again)
    assert len(ax.added) == 2 * len(events.NOTIFICATIONS) and len(ax.observers) == 2
    first = observers.observed[501]
    observers.follow({502})  # (501 neither the viewer's nor in front any more: let go of)
    assert list(observers.observed) == [502] and {pid for pid, _name in ax.removed} == {501}
    assert len(ax.removed) == len(events.NOTIFICATIONS) and loop.sources == [observers.observed[502]["source"]]
    assert first["observer"] in released and first["element"] in released  # (its source is the observer's)
    assert first["source"] not in released
    observers.close()
    assert observers.observed == {} and loop.sources == [] and len(ax.removed) == 2 * len(events.NOTIFICATIONS)
    assert set(STRING_OF.values()) <= set(released)  # (the names' strings too)


def test_a_program_that_takes_no_observer_or_tells_nothing_of_its_windows_is_not_observed():
    ax = FakeAX(refused={601}, disabled={602}, windowless={603})
    observers, released = _observers(ax)
    observers.follow({601, 602, 603, 604})
    assert list(observers.observed) == [604] and observers.refused == {601: -25204, 602: -25211, 603: -25207}
    assert not observers.told(603) and observers.told(604)
    accepted_603 = {name for pid, name in ax.added if pid == 603}
    assert accepted_603 and not accepted_603 & events.WINDOW_NOTES  # (its other notes taken back)
    assert {name for pid, name in ax.removed if pid == 603} == accepted_603
    observers.follow({601, 602, 603, 604})
    assert len(ax.observers) == 3  # (a program refused is not asked again while it matters)
    observers.follow({604})
    observers.follow({601, 604})
    assert len(ax.observers) == 3 and 601 in observers.refused  # (asked again once it came back: refused again)
    assert ax.refused == {601}
    observers.close()


def test_a_note_is_counted_and_handed_on_and_never_raises_into_the_run_loop():
    ax = FakeAX()
    got: list[str] = []

    def noted(name: str) -> None:
        got.append(name)
        if name == "AXTitleChanged":
            raise RuntimeError("the thread's trouble")

    observers, _released = _observers(ax, noted)
    observers.follow({501})
    ax.post(501, "AXWindowMoved")
    ax.post(501, "AXWindowMoved")
    ax.post(501, "AXTitleChanged")  # (raised in the thread's function: not into the run loop's call)
    assert got == ["AXWindowMoved", "AXWindowMoved", "AXTitleChanged"]
    assert observers.notes == {"AXWindowMoved": 2, "AXTitleChanged": 1}
    observers.close()


class Pids:
    def __init__(self, **pids: int) -> None:
        self.pids = {int(k[1:]): v for k, v in pids.items()}  # (w7=501: the window 7 of the process 501)
        self.asked: list[int] = []

    def __call__(self, hwnd: int) -> int:
        self.asked.append(hwnd)
        return self.pids.get(hwnd, 0)


def test_the_thread_waits_long_where_the_viewer_s_program_tells_and_briefly_after_a_change(monkeypatch):
    screen = Screen()
    screen.windows.update({7: ("A", (0.0, 0.0, 10.0, 10.0), True), 8: ("B", (0.0, 0.0, 10.0, 10.0), True)})
    pids = Pids(w7=501, w8=502)
    ev = events.WindowEvents(look=screen.look, front=lambda: screen.front, pid_of=pids)
    assert ev.wait_s() == events.EVENTS_S and not ev.told()  # (no observer: polled as before)
    ev.observers, _released = _observers(FakeAX(windowless={502}))
    ev.watch(7)
    screen.front = 8
    ev.look()  # (a change - the window in front -: looked at every EVENTS_S a while)
    ev.observers.follow(ev.processes())
    assert ev.processes() == {501, 502} and sorted(pids.asked) == [7, 8]  # (each window's process asked once)
    assert ev.told() and ev.wait_s() == events.EVENTS_S
    monkeypatch.setattr(ev, "_burst_until", time.monotonic() - 1.0)
    assert ev.wait_s() == events.SAFETY_S
    ev.watch(8)  # (a viewer whose program does not tell of its windows: polled)
    assert not ev.told() and ev.wait_s() == events.EVENTS_S
    ev.watch(None)  # (no viewer: the program in front's)
    assert not ev.told()
    screen.front = 7
    ev.look()
    monkeypatch.setattr(ev, "_burst_until", time.monotonic() - 1.0)
    assert ev.processes() == {501} and ev.told() and ev.wait_s() == events.SAFETY_S
    ev.observers.close()


def test_a_program_whose_window_changes_unannounced_is_polled_as_before():
    screen = Screen()
    screen.windows[7] = ("A", (0.0, 0.0, 10.0, 10.0), True)
    ev = events.WindowEvents(look=screen.look, front=lambda: 0, pid_of=Pids(w7=501))
    ev.observers, _released = _observers(FakeAX())
    ev.watch(7)
    ev.observers.follow(ev.processes())
    assert ev.told()
    for n in range(events.UNTOLD_AFTER):
        assert ev.told(), n
        ev._unannounced()
    assert not ev.told() and ev.unannounced == {501: events.UNTOLD_AFTER}
    ev.observers.close()


@pytest.fixture
def stood_in_api(monkeypatch):
    """The events' thread with the Accessibility API and its run loop stood in (`FakeAX`, `FakeLoop`): permission
    given, the names' strings the fakes'."""
    ax = FakeAX(windowless={502})
    loop = FakeLoop(ax)
    monkeypatch.setattr(events, "_loop_lib", lambda: loop)
    monkeypatch.setattr(events, "_ax_lib", lambda: ax)
    monkeypatch.setattr(events, "_run_loop_mode", lambda cf: "default")
    monkeypatch.setattr(quartz, "accessibility_allowed", lambda: True)
    monkeypatch.setattr(mac, "cf_string", STRING_OF.get)
    monkeypatch.setattr(mac, "text_of", NAME_OF.get)
    monkeypatch.setattr(mac, "release", lambda ref: None)
    return ax, loop


def test_a_note_of_the_viewer_s_program_has_its_window_looked_at_at_once(stood_in_api):
    ax, loop = stood_in_api
    screen = Screen()
    screen.windows[7] = ("A", (0.0, 0.0, 10.0, 10.0), True)
    ev = events.WindowEvents(look=screen.look, front=lambda: screen.front, every_s=0.02, safety_s=30.0,
                             pid_of=Pids(w7=501))
    ev._thread = threading.Thread(target=ev._run, daemon=True)
    ev._thread.start()
    try:
        assert ev.watch(7)
        assert _until(lambda: ev.observers is not None and ev.observers.told(501), 5.0)
        time.sleep(0.3)  # (no change: the next look in SAFETY_S - here 30 s -, the thread in its run loop)
        looks = ev.looks
        assert ev.wait_s() == 30.0 and ev.take() == [] and loop.runs >= 1
        time.sleep(0.1)
        assert ev.looks == looks  # (nothing looked at meanwhile: no polling every EVENTS_S)
        screen.windows[7] = ("A", (5.0, 0.0, 10.0, 10.0), True)
        loop.post(501, "AXWindowMoved")
        assert _until(lambda: ("moved", 7) in ev.notes, 5.0), (ev.looks, ev.woken, loop.runs)
        assert ev.woken == 1 and ev.looks > looks
        assert ev.observers.notes == {"AXWindowMoved": 1} and ev.unannounced == {}
        assert ev.take() == [("moved", 7)]
        screen.windows[7] = ("A", (9.0, 0.0, 10.0, 10.0), True)  # (a drag told of at its start only: looked at
        assert _until(lambda: ("moved", 7) in ev.notes, 0.8)  # every EVENTS_S for BURST_S after the note)
        assert ev.woken == 1
    finally:
        ev.close()
    assert not ev.active and ev.observers is None and loop.sources == []
    assert {pid for pid, _name in ax.removed} == {501}


def test_the_thread_waits_on_its_event_without_the_permission_or_an_observer(stood_in_api, monkeypatch):
    ax, loop = stood_in_api
    screen = Screen()
    screen.windows[7] = ("A", (0.0, 0.0, 10.0, 10.0), True)
    monkeypatch.setattr(quartz, "accessibility_allowed", lambda: False)  # (no permission: nothing asked of macOS)
    ev = events.WindowEvents(look=screen.look, front=lambda: 0, every_s=0.01, pid_of=Pids(w7=501))
    ev._thread = threading.Thread(target=ev._run, daemon=True)
    ev._thread.start()
    try:
        ev.watch(7)
        screen.windows[7] = ("A", (1.0, 0.0, 10.0, 10.0), True)
        assert _until(lambda: ("moved", 7) in ev.notes, 5.0) and ev.observers is None
    finally:
        ev.close()
    assert ax.observers == {} and loop.runs == 0
    # a viewer whose program takes no observer: the run loop never waited in, its event instead
    monkeypatch.setattr(quartz, "accessibility_allowed", lambda: True)
    ev = events.WindowEvents(look=screen.look, front=lambda: 0, every_s=0.01, pid_of=Pids(w7=502))
    ev._thread = threading.Thread(target=ev._run, daemon=True)
    ev._thread.start()
    try:
        ev.watch(7)
        assert _until(lambda: ev.observers is not None and 502 in ev.observers.refused, 5.0)
        screen.windows[7] = ("A", (2.0, 0.0, 10.0, 10.0), True)
        assert _until(lambda: ("moved", 7) in ev.notes, 5.0) and not ev.told()
    finally:
        ev.close()
    assert loop.runs == 0


def test_the_observers_api_s_types_are_declared_as_the_headers_have_them():
    assert events.AX_CALLBACK._restype_ is None
    assert events.AX_CALLBACK._argtypes_ == (ctypes.c_void_p,) * 4
    names = set(events.NOTIFICATIONS)
    assert events.WINDOW_NOTES <= names and len(names) == len(events.NOTIFICATIONS)
    assert {"AXWindowMoved", "AXWindowResized", "AXWindowMiniaturized", "AXFocusedWindowChanged",
            "AXApplicationActivated"} <= names
    assert events.SAFETY_S >= 5 * events.EVENTS_S and events.BURST_S >= 2 * events.EVENTS_S
    if not events.ON_MACOS:
        assert events._ax_lib() is None and events._loop_lib() is None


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
                  f"(in front: {desktop.foreground_window()}); {ev.looks} looks, {ev.woken} of them woken by a "
                  f"program's note (the stand-in's program told: {ev.told()}; notes "
                  f"{ev.observers.notes if ev.observers else None})", flush=True)
        mac_standin.proc.stdin.write("quit\n")  # (it ends: its window closed)
        mac_standin.proc.stdin.flush()
        assert _until(lambda: noted(("closed", hwnd)), 10.0), seen
        assert ev.viewer == 0
    finally:
        ev.close()
    assert not ev.active
    time.sleep(0.05)


MEASURED = 6  # moves and resizes of the stand-in a way of looking is measured with (one after another)


def _delays(standin, ev: events.WindowEvents) -> list[float]:
    """How long (ms) after the stand-in was asked to move or to resize its window the move was noted (`on_moved`,
    called at the look that notes it), each change a while after the last (past BURST_S: the looks every EVENTS_S
    after a change over), moves and resizes in turn."""
    noted: list[float] = []
    ev.on_moved = lambda: noted.append(time.perf_counter())
    delays: list[float] = []
    for n in range(MEASURED):
        time.sleep(events.BURST_S + 0.3)
        noted.clear()
        ev.take()
        asked = time.perf_counter()
        standin.send("move" if n % 2 == 0 else "resize")  # (answered once it has made the change)
        assert _until(lambda: bool(noted), 5.0), (n, ev.looks, ev.woken)
        delays.append(round(1000.0 * (noted[0] - asked), 1))
    return delays


def test_how_soon_a_move_and_a_resize_of_the_stand_in_are_noted_by_the_notes_and_by_the_polling(mac_standin, capsys):
    """The delay between the stand-in viewer asked to move or resize its window and the note of it, with the programs'
    notes (now: `WindowEvents.start()`) and with the polling every EVENTS_S of before (*observe* False); said as a
    notice. Both note every change; where the stand-in's program is observed its notes wake the thread. (The stand-in
    reads its commands every 20 ms: its share is in both.)"""
    hwnd = mac_standin.hwnd
    measured: dict[str, dict] = {}
    for way, observe in (("polled every 0.1 s (before)", False), ("woken by the notes (now)", True)):
        ev = events.WindowEvents.start(observe=observe)
        assert ev is not None
        try:
            assert ev.watch(hwnd)
            if observe:
                _until(lambda: ev.told(), 5.0)
            told = ev.told()
            looks = ev.looks
            started = time.perf_counter()
            delays = _delays(mac_standin, ev)
            took = time.perf_counter() - started
            measured[way] = {"told": told, "delays": delays, "median": statistics.median(delays),
                             "looks a second": round((ev.looks - looks) / took, 1), "woken": ev.woken,
                             "notes": dict(ev.observers.notes) if ev.observers else None,
                             "refused": dict(ev.observers.refused) if ev.observers else None}
        finally:
            ev.close()
        assert not ev.active
    with capsys.disabled():
        for way, facts in measured.items():
            print(f"\n::notice title=The window events on macOS, a move and a resize noted::{way}: median "
                  f"{facts['median']} ms after the stand-in was asked ({facts['delays']} ms, moves and resizes in "
                  f"turn); {facts['looks a second']} looks a second; the stand-in's program told: {facts['told']}, "
                  f"{facts['woken']} looks woken by a note, notes {facts['notes']}, refused {facts['refused']}",
                  flush=True)
    now = measured["woken by the notes (now)"]
    assert not measured["polled every 0.1 s (before)"]["told"]
    if now["told"]:  # (the stand-in's program observed: its notes woke the thread for the changes)
        assert now["woken"] >= MEASURED, now
