"""The window events on macOS - Windows' `capture.windows.WindowEvents` and `ForegroundNotes` (X11's in
`capture.x11.desktop`), given as the `desktop` service's (`capture.macos.desktop.PROVIDES`): who is in front, and what
happens to the viewer's window - renamed, moved or resized, minimised or shown again, closed -, as notes `ui.live`
takes on its heartbeat (`_take_notes`), and the log of the foreground of the see-through mode
(`ui.seethrough.foreground_tick`).

BY POLLING, said so: a thread of the class's own looks at the window server every EVENTS_S and notes what changed
since its last look. macOS has two ways to be told instead, and neither is cheap here:

* the Accessibility API's observers (``AXObserverAddNotification``: kAXMovedNotification, kAXResizedNotification,
  kAXTitleChangedNotification, kAXUIElementDestroyedNotification, kAXFocusedWindowChangedNotification) are set on an
  element of the Accessibility API's - the viewer's window as its program's AXWindows lists it, which carries no
  number of the window server's and is found only by its place and size (`quartz.bring_to_front`'s way), anew at every
  change of viewer and whenever the program makes its windows anew -, and the window in front would need one observer
  per program, set as each program starts;
* AppKit's notices (NSWorkspace's ``didActivateApplicationNotification``) tell of a program come to the front, not of
  a window, and come on the main thread's run loop - Tk's - through an object of pyobjc's.

A look is two questions of CoreGraphics' window list - the window in front (`desktop.foreground_window`: the
application in front and its frontmost ordinary window) and the viewer's window alone (`quartz.window`) - some
milliseconds every EVENTS_S, which a change waits for at most: a page the viewer turns is followed by its frames and
its turn keys, not by these notes.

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

import logging
import os
import threading
from typing import Any, Callable

from ..windows import Fronted
from . import ON_MACOS, quartz

LOG = logging.getLogger(__name__)

EVENTS_S = 0.1  # the window server looked at this often (see the module)
EVENTS_JOIN_S = 2.0
MAX_NOTES = 512  # notes kept until they are taken (as Windows' and X11's)


def _desktop() -> Any:
    from . import desktop  # (imported when asked: `desktop` gives this module's classes as its own)

    return desktop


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
    """The window in front and the watched window's changes, by polling the window server (see the module), with the
    attributes, calls and notes of Windows' `capture.windows.WindowEvents`."""

    def __init__(self, look: Callable[[int], Any] | None = None, front: Callable[[], int] | None = None,
                 every_s: float = EVENTS_S) -> None:
        self.front = 0  # the window that came to the front last
        self.viewer = 0  # the window watched
        self.notes: list[tuple[str, int]] = []
        self.on_moved: Callable[[], None] | None = None  # (as Windows': called at each move, on the events' thread)
        self.on_front: Callable[[int], None] | None = None  # (the window come to the front: `ForegroundNotes`)
        self.looks = 0  # the looks taken (the tests', and a developer's count of the poll)
        self._look = look or _state
        self._front_now = front or (lambda: _desktop().foreground_window())
        self._every = every_s
        self._seen: Any = None  # the watched window as the last look found it (`_state`)
        self._lock = threading.Lock()  # (the notes, and what is watched)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._wake = threading.Event()

    @classmethod
    def start(cls) -> "WindowEvents | None":
        """The polling thread started (see the module), the window in front as it is now; None off macOS and where
        the window server cannot be asked (the viewer is polled then: `ui.live._follower`)."""
        if not ON_MACOS or quartz.window_list(quartz.ON_SCREEN | quartz.NO_DESKTOP) is None:
            return None
        events = cls()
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
        self._wake.set()
        return True

    def take(self) -> list[tuple[str, int]]:
        """The notes taken since the last call, oldest first."""
        with self._lock:
            notes, self.notes = self.notes, []
        return notes

    def close(self) -> None:
        """No more notes: the thread ended."""
        self._stop.set()
        self._wake.set()
        thread, self._thread = self._thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(EVENTS_JOIN_S)
        self.viewer, self._seen = 0, None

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
            self._add("renamed", viewer)
        if now[1:] != before[1:]:
            self._add("moved", viewer)
            if self.on_moved is not None:
                try:
                    self.on_moved()
                except Exception:  # noqa: BLE001 - (as a callback of Windows': never in the way of the notes)
                    pass

    def _add(self, kind: str, hwnd: int) -> None:
        note = (kind, hwnd)
        with self._lock:
            if self.notes and self.notes[-1] == note:  # a window dragged: one note for the run
                return
            if len(self.notes) >= MAX_NOTES:  # not taken for long: the oldest go
                del self.notes[: len(self.notes) - MAX_NOTES + 1]
            self.notes.append(note)

    def _run(self) -> None:
        try:
            while not self._stop.is_set():
                self.look()
                self._wake.wait(self._every)
                self._wake.clear()
        except Exception:  # noqa: BLE001 - no more notes (the window's heartbeat goes on)
            LOG.warning("window events: the thread ended", exc_info=True)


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
