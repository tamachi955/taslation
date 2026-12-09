"""The window events on macOS - Windows' `capture.windows.WindowEvents` and `ForegroundNotes` (X11's in
`capture.x11.desktop`), given as the `desktop` service's (`capture.macos.desktop.PROVIDES`): who is in front, and what
happens to the viewer's window - renamed, moved or resized, minimised or shown again, closed -, as notes `ui.live`
takes on its heartbeat (`_take_notes`), and the log of the foreground of the see-through mode
(`ui.seethrough.foreground_tick`).

TOLD BY THE PROGRAMS, LOOKED AT BY THE THREAD. A thread of the class's own looks at the window server (`look`) and
notes what changed since its last look; what wakes it is the Accessibility API's notes of the programs concerned
(`Observers`), and a look every SAFETY_S all the same:

* An AXObserver of the Accessibility API's (``AXObserverCreate``, ``AXObserverAddNotification`` on the program's
  application element: its windows moved, resized, minimised and shown again, retitled, made and gone, its focused and
  main window changed, the program activated, deactivated, hidden and shown - `NOTIFICATIONS`) for the viewer's program
  and for the program in front (never TASlation's own: the API asks a program's main thread, which is Tk's here), its
  source on the thread's own run loop (``CFRunLoopRunInMode``, as the turn keys' tap waits: `capture.macos.keys`): a
  note stops the run loop, and the thread looks at once - and every EVENTS_S for BURST_S after a note or a change it
  saw, so that a drag the program tells of only at its start (or not at all) is followed as before. The notes are
  wake-ups only: what changed is what the look finds, as the window server lists it, so a note that tells of another
  window of the program, or a program's note that never comes, changes nothing that is noted.
* The Accessibility permission is the one the turn keys' tap and the viewer brought to the front already need - the
  process that has it (TASlation's own: the window's thread and these run in it, the see-through layer too) observes;
  no new permission, nothing asked of the system (`quartz.accessibility_allowed`, no dialog). Without it, without the
  API (another system), or where the viewer's program takes no observer (it does not answer the API: an error, or no
  note of the windows' kind accepted), the thread looks every EVENTS_S as it always did - the polling of before, which
  stays the safety net -, and so for a program that takes the observer but does not tell: one whose window a look every
  SAFETY_S found changed with no note before it, UNTOLD_AFTER times (`told`).
* The observers follow the programs: set at the first look that finds the viewer's or the front program's process, let
  go of when neither is either any more, and again for a program that ended and started anew (another process).
  An unanswering program costs at most AX_TIMEOUT_S a request (`quartz.AX_TIMEOUT_S`), set on its element first.

AppKit's notices (NSWorkspace's ``didActivateApplicationNotification``) would tell only of a program come to the
front, and come on the main thread's run loop - Tk's - through an object of pyobjc's: not used. A look is two questions
of CoreGraphics' window list - the window in front (`desktop.foreground_window`: the application in front and its
frontmost ordinary window) and the viewer's window alone (`quartz.window`) - some milliseconds: a page the viewer turns
is followed by its frames and its turn keys, not by these notes. (tests/test_macos_events.py measures on GitHub's macOS
runner how soon a move and a resize of the stand-in viewer is noted, by the notes and by the polling of before.)

* ("front", window): the window in front changed (`desktop.foreground_window`; none - 0 - is no note, as on X11);
* ("renamed", viewer): the watched window's title changed (a browser's is its tab's; withheld without the Screen
  Recording permission, when it never changes);
* ("moved", viewer): its bounds changed, or it went off the screen or came back (minimised, shown again, another Space,
  its program hidden) - Windows' EVENT_OBJECT_LOCATIONCHANGE has all of them -, `on_moved` called with it (the
  see-through layer's `poke`, which only wakes its thread); a drag gives a note each look, kept once while untaken;
* ("closed", viewer): the window server lists the window no more.

The thread takes notes and nothing else (no call into Tk: `take` hands them over on Tk's thread); `watch` and `close`
are called on Tk's thread. Where the window server cannot be asked (another system, no desktop session) `start` gives
None and the window follows the viewer by its poll (`ui.live._follower`)."""

from __future__ import annotations

import ctypes
import logging
import os
import threading
import time
from typing import Any, Callable

from ...osys import macos as mac
from ..windows import Fronted
from . import ON_MACOS, quartz

LOG = logging.getLogger(__name__)
_vp = ctypes.c_void_p

EVENTS_S = 0.1  # without the programs' notes the window server is looked at this often - and after a note (see above)
SAFETY_S = 0.5  # with them, looked at this often all the same: a change no note told of is noted within it
BURST_S = 1.0  # after a note or a change seen, looked at every EVENTS_S this long (a drag under way)
UNTOLD_AFTER = 3  # a program whose window changed this often unannounced is looked at every EVENTS_S (`told`)
EVENTS_JOIN_S = 2.0
MAX_NOTES = 512  # notes kept until they are taken (as Windows' and X11's)
# the Accessibility API's notes asked of a program's application element (kAXWindowMovedNotification, ...): any of
# them wakes the thread; those of its windows' own (`WINDOW_NOTES`) must be accepted for the program to count as told
NOTIFICATIONS = ("AXWindowMoved", "AXWindowResized", "AXWindowMiniaturized", "AXWindowDeminiaturized",
                 "AXTitleChanged", "AXWindowCreated", "AXUIElementDestroyed", "AXFocusedWindowChanged",
                 "AXMainWindowChanged", "AXApplicationActivated", "AXApplicationDeactivated", "AXApplicationHidden",
                 "AXApplicationShown")
WINDOW_NOTES = frozenset({"AXWindowMoved", "AXWindowResized"})
AX_SUCCESS, AX_ALREADY = 0, -25209  # kAXErrorSuccess, kAXErrorNotificationAlreadyRegistered
RUN_FINISHED = 1  # CFRunLoopRunInMode's kCFRunLoopRunFinished: no source in the mode

# an observer's callback: (the observer, the element, the notification's name, the refcon)
AX_CALLBACK = ctypes.CFUNCTYPE(None, _vp, _vp, _vp, _vp)


def _desktop() -> Any:
    from . import desktop  # (imported when asked: `desktop` gives this module's classes as its own)

    return desktop


def _declare_observers(lib: Any) -> None:
    i32 = ctypes.c_int32
    mac.sig(lib.AXObserverCreate, i32, i32, AX_CALLBACK, ctypes.POINTER(_vp))
    mac.sig(lib.AXObserverAddNotification, i32, _vp, _vp, _vp, _vp)
    mac.sig(lib.AXObserverRemoveNotification, i32, _vp, _vp, _vp)
    mac.sig(lib.AXObserverGetRunLoopSource, _vp, _vp)
    mac.sig(lib.AXUIElementCreateApplication, _vp, i32)
    mac.sig(lib.AXUIElementSetMessagingTimeout, i32, _vp, ctypes.c_float)


def _ax_lib() -> Any:
    """The Accessibility API's observers (ApplicationServices' HIServices), or None (another system)."""
    if mac.cf() is None:
        return None
    return mac.declare("accessibility-observers", quartz.APPLICATION_SERVICES, _declare_observers)


def _declare_loop(lib: Any) -> None:
    mac.sig(lib.CFRunLoopGetCurrent, _vp)
    mac.sig(lib.CFRunLoopAddSource, None, _vp, _vp, _vp)
    mac.sig(lib.CFRunLoopRemoveSource, None, _vp, _vp, _vp)
    mac.sig(lib.CFRunLoopRunInMode, ctypes.c_int32, _vp, ctypes.c_double, ctypes.c_bool)
    mac.sig(lib.CFRunLoopStop, None, _vp)


def _loop_lib() -> Any:
    """CoreFoundation's functions of a thread's run loop, or None."""
    if mac.cf() is None:
        return None
    return mac.declare("window-events-loop", f"{mac.FRAMEWORKS}/CoreFoundation.framework/CoreFoundation",
                       _declare_loop)


def _run_loop_mode(cf: Any) -> Any:
    """The run loop's default mode (kCFRunLoopDefaultMode), where the observers' sources are and the thread waits."""
    return mac.constant(cf, "kCFRunLoopDefaultMode")


class Observers:
    """The Accessibility API's observers of the programs that matter (see the module) on the run loop of the thread
    that makes them: `follow` sets one for each process asked and lets go of the others; each note counted (`notes`,
    by name) and handed to *noted* (the thread's: it looks at once). *ax* and *cf*: the API's and CoreFoundation's
    functions (stood in by the tests: with *mode*, the run loop's mode, and *names*, *strings*, *release*, the
    CFStrings' making, reading and letting go); *timeout_s*: how long a program's answer is waited for."""

    def __init__(self, ax: Any, cf: Any, noted: Callable[[str], None], mode: Any = None,
                 timeout_s: float = quartz.AX_TIMEOUT_S, names: Callable[[Any], str] | None = None,
                 strings: Callable[[str], Any] | None = None, release: Callable[[Any], None] | None = None) -> None:
        self.ax, self.cf, self.noted = ax, cf, noted
        self.timeout_s = timeout_s
        self.observed: dict[int, dict[str, Any]] = {}  # pid -> its observer, element, source, notes accepted
        self.refused: dict[int, int] = {}  # pid -> the error its observer was refused with (not asked again)
        self.notes: dict[str, int] = {}  # the notes that came, by name
        self._names = names or mac.text_of
        self._release = release or mac.release
        make = strings or mac.cf_string
        self._strings: dict[str, Any] = {name: make(name) for name in NOTIFICATIONS}
        self._callback = AX_CALLBACK(self._on_note)  # (kept alive while an observer may call it)
        self._mode = mode if mode is not None else _run_loop_mode(cf)

    def told(self, pid: int) -> bool:
        """Whether the program of *pid* is observed with its windows' notes."""
        return int(pid) in self.observed

    def follow(self, pids: set[int]) -> None:
        """An observer for each process of *pids* (0 and this process left out), none for any other."""
        wanted = {int(p) for p in pids if p and int(p) != os.getpid()}
        for pid in [p for p in self.observed if p not in wanted]:
            self._unset(pid)
        for pid in [p for p in self.refused if p not in wanted]:
            del self.refused[pid]  # (asked again should it come back: another start of it, say)
        for pid in wanted:
            if pid not in self.observed and pid not in self.refused:
                self._set(pid)

    def close(self) -> None:
        """Every observer let go of, the names' strings too."""
        for pid in list(self.observed):
            self._unset(pid)
        self.refused.clear()
        for string in self._strings.values():
            self._release(string)
        self._strings = {}

    def _set(self, pid: int) -> None:
        ax, cf = self.ax, self.cf
        element = ax.AXUIElementCreateApplication(pid)
        if not element:
            self.refused[pid] = -1
            return
        ax.AXUIElementSetMessagingTimeout(element, float(self.timeout_s))
        observer = _vp()
        error = ax.AXObserverCreate(pid, self._callback, ctypes.byref(observer))
        if error != AX_SUCCESS or not observer.value:
            self._release(element)
            self.refused[pid] = int(error) or -1
            return
        accepted: list[str] = []
        last = 0
        for name, string in self._strings.items():
            error = ax.AXObserverAddNotification(observer.value, element, string, None)
            if error in (AX_SUCCESS, AX_ALREADY):
                accepted.append(name)
            else:
                last = int(error)
        if not WINDOW_NOTES & set(accepted):
            for name in accepted:
                ax.AXObserverRemoveNotification(observer.value, element, self._strings[name])
            self._release(observer.value)
            self._release(element)
            self.refused[pid] = last or -1
            return
        source = ax.AXObserverGetRunLoopSource(observer.value)  # (the observer's: not released here)
        if source:
            cf.CFRunLoopAddSource(cf.CFRunLoopGetCurrent(), source, self._mode)
        self.observed[pid] = {"observer": observer.value, "element": element, "source": source, "notes": accepted}

    def _unset(self, pid: int) -> None:
        found = self.observed.pop(pid, None)
        if found is None:
            return
        ax, cf = self.ax, self.cf
        for name in found["notes"]:
            ax.AXObserverRemoveNotification(found["observer"], found["element"], self._strings[name])
        if found["source"]:
            cf.CFRunLoopRemoveSource(cf.CFRunLoopGetCurrent(), found["source"], self._mode)
        self._release(found["observer"])
        self._release(found["element"])

    def _on_note(self, observer: Any, element: Any, notification: Any, refcon: Any) -> None:
        """(the run loop's call, on the thread) A note of an observed program's: counted and handed on."""
        del observer, element, refcon
        try:
            name = self._names(notification) if notification else ""
            self.notes = {**self.notes, name: self.notes.get(name, 0) + 1}  # (replaced whole: read on other threads)
            self.noted(name)
        except Exception:  # noqa: BLE001 - never raised into the run loop's call
            pass


def _state(hwnd: int) -> tuple[str | None, tuple[float, ...], bool] | None:
    """(its title, its bounds, on the screen) of the window *hwnd* as the window server lists it; None for a window
    that is gone. Raises where the window server cannot be asked this time - no window is taken for gone then."""
    w = quartz.window(int(hwnd)) if hwnd else None
    if w is None:
        if quartz.window_list(quartz.ALL) is None:
            raise OSError("the window server did not answer")
        return None
    return w.name, tuple(w.bounds), bool(w.onscreen)


class WindowEvents:
    """The window in front and the watched window's changes, looked at by a thread of its own at the programs' notes
    and every SAFETY_S - every EVENTS_S without them (see the module) -, with the attributes, calls and notes of
    Windows' `capture.windows.WindowEvents`. *observe* False: never the notes, the polling of before alone (the tests'
    measure of it); *pid_of* the process of a window (`desktop.window_pid`)."""

    def __init__(self, look: Callable[[int], Any] | None = None, front: Callable[[], int] | None = None,
                 every_s: float = EVENTS_S, observe: bool = True, safety_s: float = SAFETY_S,
                 pid_of: Callable[[int], int] | None = None) -> None:
        self.front = 0  # the window that came to the front last
        self.viewer = 0  # the window watched
        self.notes: list[tuple[str, int]] = []
        self.on_moved: Callable[[], None] | None = None  # (as Windows': called at each move, on the events' thread)
        self.on_front: Callable[[int], None] | None = None  # (the window come to the front: `ForegroundNotes`)
        self.looks = 0  # the looks taken (the tests', and a developer's count of the poll)
        self.woken = 0  # the looks a program's note woke the thread for (`_noted`)
        self.observers: Observers | None = None  # the programs' observers, while the thread has them
        self.unannounced: dict[int, int] = {}  # a process -> its window's changes a safety look found, no note before
        self._changes = 0  # the watched window's changes noted (renamed, moved)
        self._look = look or _state
        self._front_now = front or (lambda: _desktop().foreground_window())
        self._pid_of = pid_of or (lambda hwnd: _desktop().window_pid(hwnd))
        self._pids: dict[int, int] = {}  # a window -> its process, as last asked (the viewer's, the one in front)
        self._every = every_s
        self._safety = safety_s
        self._observe = observe
        self._burst_until = float("-inf")  # looked at every EVENTS_S until then (a note, or a change seen)
        self._seen: Any = None  # the watched window as the last look found it (`_state`)
        self._lock = threading.Lock()  # (the notes, and what is watched)
        self._loop: Any = None  # the thread's run loop while it waits in it (`_rouse`)
        self._loop_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._wake = threading.Event()

    @classmethod
    def start(cls, observe: bool = True) -> "WindowEvents | None":
        """The thread started (see the module), the window in front as it is now; None off macOS and where the window
        server cannot be asked (the viewer is polled then: `ui.live._follower`)."""
        if not ON_MACOS or quartz.window_list(quartz.ON_SCREEN | quartz.NO_DESKTOP) is None:
            return None
        events = cls(observe=observe)
        events.front = int(events._front_now() or 0)
        events._thread = threading.Thread(target=events._run, name="taslation-window-events", daemon=True)
        events._thread.start()
        return events

    @property
    def active(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def watch(self, hwnd: int | None) -> bool:
        """Watch the window *hwnd* (renamed, moved or resized, minimised or shown again, closed) in place of the one
        watched before; None: no window. False when there is no such window (then none is watched)."""
        number = int(hwnd or 0)
        try:
            seen, known = (self._look(number) if number else None), True
        except Exception:  # noqa: BLE001 - (no answer from the window server: watched, its state taken next look)
            seen, known = None, False
        with self._lock:
            if number and known and seen is None:
                self.viewer, self._seen = 0, None
                return False
            self.viewer, self._seen = number, seen
        self._rouse()
        return True

    def take(self) -> list[tuple[str, int]]:
        """The notes taken since the last call, oldest first."""
        with self._lock:
            notes, self.notes = self.notes, []
        return notes

    def close(self) -> None:
        """No more notes: the thread ended (its observers let go of)."""
        self._stop.set()
        self._rouse()
        thread, self._thread = self._thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(EVENTS_JOIN_S)
        self.viewer, self._seen = 0, None

    def _rouse(self) -> None:
        """(any thread) The thread looks at once: its event set, and its run loop stopped where it waits in one
        (CFRunLoopStop may be called from any thread). A stop that comes while the thread is not in its run loop is
        not kept by CoreFoundation; the thread looks at the event between the slices of its wait (`_wait`), so such a
        wake-up waits EVENTS_S at the most."""
        self._wake.set()
        with self._loop_lock:
            loop = self._loop
            lib = _loop_lib() if loop else None
            if lib is not None:
                lib.CFRunLoopStop(loop)

    def _noted(self, name: str) -> None:
        """(the thread, in its run loop: an observer's note) Looked at at once (the run loop returns after the note's
        source: `_wait`), and every EVENTS_S for BURST_S."""
        del name
        self.woken += 1
        self._burst_until = time.monotonic() + BURST_S
        self._wake.set()

    def told(self) -> bool:
        """Whether the programs' notes stand in for the polling now: the viewer's program observed (or, with no window
        watched, the program in front), and not found silent (UNTOLD_AFTER changes of its window that a look every
        SAFETY_S found with no note before them: a program that takes the observer but does not tell is polled every
        EVENTS_S, as before)."""
        observers = self.observers
        if observers is None:
            return False
        window = self.viewer or self.front
        pid = self._pids.get(window, 0) if window else 0
        return bool(pid) and observers.told(pid) and self.unannounced.get(pid, 0) < UNTOLD_AFTER

    def _unannounced(self) -> None:
        """(the thread) A change of the watched window found by a look every SAFETY_S that no note woke: counted for
        its program, said once when it is taken for silent."""
        pid = self._pids.get(self.viewer, 0)
        if not pid or self.observers is None or not self.observers.told(pid):
            return
        self.unannounced[pid] = self.unannounced.get(pid, 0) + 1
        if self.unannounced[pid] == UNTOLD_AFTER:
            LOG.info("window events: the viewer's program (process %s) changed its window %s times without a note of "
                     "the Accessibility API's; it is looked at every %s s, as without its notes", pid, UNTOLD_AFTER,
                     self._every)

    def wait_s(self) -> float:
        """How long the thread waits before its next look: EVENTS_S (*every_s*) without the programs' notes and for
        BURST_S after a note or a change; SAFETY_S else."""
        if not self.told() or time.monotonic() < self._burst_until:
            return self._every
        return self._safety

    def processes(self) -> set[int]:
        """(the thread) The processes to be observed: the watched window's and the one in front's (each asked of the
        window server when its window changes)."""
        wanted = {w for w in (self.viewer, self.front) if w}
        for hwnd in [w for w in self._pids if w not in wanted]:
            del self._pids[hwnd]
        for hwnd in wanted:
            if hwnd not in self._pids:
                try:
                    pid = int(self._pid_of(hwnd) or 0)
                except Exception:  # noqa: BLE001 - (not known: asked again at the next look)
                    pid = 0
                if pid:
                    self._pids[hwnd] = pid
        return {self._pids.get(w, 0) for w in wanted} - {0}

    # ------------------------------------------------------------------ a look (the thread)
    def look(self) -> None:
        """One look at the window server: what changed since the last one noted (see the module)."""
        self.looks += 1
        try:
            front = int(self._front_now() or 0)
        except Exception:  # noqa: BLE001 - (not known this look)
            front = self.front
        if front and front != self.front:
            self.front = front
            self._add("front", front)
            if self.on_front is not None:
                try:
                    self.on_front(front)
                except Exception:  # noqa: BLE001 - (never in the way of the notes)
                    pass
        with self._lock:
            viewer, before = self.viewer, self._seen
        if not viewer:
            return
        try:
            now = self._look(viewer)
        except Exception:  # noqa: BLE001 - (not known this look: looked at again at the next)
            return
        with self._lock:
            if viewer != self.viewer:  # (another window watched meanwhile: `watch` has its state)
                return
            self._seen = now
        if now is None:
            with self._lock:
                self.viewer = 0  # (its number may be another window's soon)
            self._add("closed", viewer)
            return
        if before is None:
            return
        if now[0] != before[0]:
            self._changes += 1
            self._add("renamed", viewer)
        if now[1:] != before[1:]:
            self._changes += 1
            self._add("moved", viewer)
            if self.on_moved is not None:
                try:
                    self.on_moved()
                except Exception:  # noqa: BLE001 - (as a callback of Windows': never in the way of the notes)
                    pass

    def _add(self, kind: str, hwnd: int) -> None:
        note = (kind, hwnd)
        self._burst_until = time.monotonic() + BURST_S  # (a change: the next ones looked for every EVENTS_S a while)
        with self._lock:
            if self.notes and self.notes[-1] == note:  # a window dragged: one note for the run
                return
            if len(self.notes) >= MAX_NOTES:  # not taken for long: the oldest go
                del self.notes[: len(self.notes) - MAX_NOTES + 1]
            self.notes.append(note)

    def _observers(self, cf: Any, mode: Any) -> Observers | None:
        """(the thread) The programs' observers on this thread's run loop, or None: not asked for (*observe* False),
        no Accessibility API here, or no permission for it (nothing asked of the system: no dialog)."""
        if not self._observe:
            return None
        ax = _ax_lib()
        if ax is None or quartz.accessibility_allowed() is False:
            return None
        try:
            return Observers(ax, cf, self._noted, mode=mode)
        except Exception:  # noqa: BLE001 - (polled as before)
            LOG.info("window events: no observer of the Accessibility API's here; polled", exc_info=True)
            return None

    def _wait(self, seconds: float, cf: Any = None, mode: Any = None) -> bool:
        """(the thread) Until the next look: *seconds*, or less where it is woken (`_rouse`, an observer's note);
        whether it waited its whole time. With the programs' observers set it waits in its run loop - their notes come
        there -, a slice of EVENTS_S at a time (returning after a note's source: CFRunLoopRunInMode's
        returnAfterSourceHandled), the event looked at between the slices; else on the event."""
        observers = self.observers
        if cf is None or observers is None or not observers.observed:
            return not self._wake.wait(seconds)
        end = time.monotonic() + seconds
        while not self._wake.is_set() and not self._stop.is_set():
            left = end - time.monotonic()
            if left <= 0:
                return True
            step = min(left, self._every)
            if cf.CFRunLoopRunInMode(mode, step, True) == RUN_FINISHED:  # (no source in it after all: on the event)
                self._wake.wait(step)
        return False

    def _run(self) -> None:
        cf = _loop_lib() if self._observe else None
        mode = _run_loop_mode(cf) if cf is not None else None
        observers = self._observers(cf, mode) if cf is not None else None
        if observers is not None:
            with self._loop_lock:
                self._loop = cf.CFRunLoopGetCurrent()
            self.observers = observers
        safety_look = False  # (this look is one every SAFETY_S that nothing woke)
        try:
            while not self._stop.is_set():
                self._wake.clear()
                changes = self._changes
                self.look()
                if safety_look and self._changes != changes:
                    self._unannounced()
                if observers is not None:
                    try:
                        observers.follow(self.processes())
                    except Exception:  # noqa: BLE001 - (this look's observers as they were; polled meanwhile)
                        LOG.debug("window events: observers not set this look", exc_info=True)
                wait = self.wait_s()
                safety_look = self._wait(wait, cf, mode) and wait >= self._safety
        except Exception:  # noqa: BLE001 - no more notes (the window's heartbeat goes on)
            LOG.warning("window events: the thread ended", exc_info=True)
        finally:
            with self._loop_lock:
                self._loop = None
            self.observers = None
            if observers is not None:
                observers.close()


class ForegroundNotes:
    """Windows' `capture.windows.ForegroundNotes` on macOS, for the see-through mode's log of the foreground
    (`ui.seethrough.foreground_tick`): every change of the window in front as a `WindowEvents` of the notes' own finds
    it (no window watched), each noted as it comes (`desktop.fronted`: its process, and - for a window of this process
    only - its program's name), at most MAX_NOTES kept until `take`n. No title, no text of a window is read."""

    def __init__(self, events: WindowEvents | None = None) -> None:
        self.notes: list[Fronted] = []
        self._me = os.getpid()
        self._lock = threading.Lock()
        self._events = events

    @classmethod
    def start(cls) -> "ForegroundNotes | None":
        """The notes, their polling started; None off macOS."""
        if not ON_MACOS:
            return None
        notes = cls()
        events = WindowEvents.start()
        if events is not None:
            events.on_front = notes._note
            notes._events = events
        return notes

    @property
    def hooked(self) -> bool:
        return self._events is not None and self._events.active

    def take(self) -> list[Fronted]:
        """The windows that came to the front since the last call, oldest first."""
        if self._events is not None:
            self._events.take()  # (its own notes of the same changes: not wanted here)
        with self._lock:
            notes, self.notes = self.notes, []
        return notes

    def now(self) -> Fronted:
        """The window in front now, as a note."""
        desktop = _desktop()
        return desktop.fronted(desktop.foreground_window(), self._me)

    def close(self) -> None:
        """No note comes in after this: the polling thread ended."""
        events, self._events = self._events, None
        if events is not None:
            events.close()

    def _note(self, hwnd: int) -> None:
        """(the events' thread) The window that came to the front, noted."""
        if not hwnd:
            return
        note = _desktop().fronted(hwnd, self._me)
        with self._lock:
            self.notes.append(note)
            if len(self.notes) > MAX_NOTES:
                del self.notes[: len(self.notes) - MAX_NOTES]
