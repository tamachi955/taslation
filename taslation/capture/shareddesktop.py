"""What the `desktop` service does alike on X11 (`capture.x11.desktop`) and on macOS (`capture.macos.desktop`), held
once over each system's own answers: the windows a query names (`Desktop.match_windows`, `Desktop.find_window`), whose
window is in front (`Desktop.foreground_owner`), when the last input came (`last_input_at`: two readings of the same
input kept as one), a window's area cut from its newest frame (`Desktop.streamed`, `captured_frame`, `frame_image`,
`fresh_frame`), whether other windows lie over it (`Desktop.behind_others`, `covered_by_opaque`, `fully_covered`) and
the log of the foreground over a `WindowEvents` of its own (`ForegroundNotes`). Windows' own (`capture.windows`) are
left as they are: its notes come from a WinEvent hook, its places and frames are its own.

A system's module binds the names of its service to the methods of a `Desktop` made over the module itself
(``Desktop(sys.modules[__name__])``), and each method asks that module for what it needs by name at every call, so
that what a test stands in on the system's module is what the shared code asks:

* the windows: `list_windows` and `match_windows`;
* the window in front: `front_facts` (a window's process and its top-level windows);
* a frame cut to the window: `stream` (the system's stream module: `latest`, `crop_box`, `restart`, `fitted`),
  `_askable` (whether a window can be asked about at all: on X11 an X server reached and a window's number, on macOS
  a window the window server knows), `_frame_boxes` (the rectangle a frame of the window shows and the window's own
  area in it - None: all of it -, in the units the system's frames are cut by) and `_last_frame` (the window and the
  frame the last capture of it was cut from, set here, cleared by the system's `capture_window`);
* the windows over a window: `windows_over` (their rectangles, the nearest first), `_own_rect` (the window's own
  area) and `_shown_rect` (the part of it on the screen while the window is shown);
* the log of the foreground: `fronted` and `foreground_window` (`ForegroundNotes._desktop`).

The units are each system's own - X11's screen pixels, macOS's points and its pictures' pixels -: a rectangle is
compared only with rectangles the same system gave, a frame is cut where the system says, and nothing here converts
one into another."""

from __future__ import annotations

import os
import threading
from types import ModuleType
from typing import Any, Callable, Self, Sequence

from PIL import Image

from . import windows as _windows
from .windowinfo import MAX_NOTES, Fronted, Rect, WindowInfo, covers, front_owner, rects_overlap

# two readings of the time since the last input that place it this close (ms) are of the same input: they differ by
# the readings' round trips (X11) or by the time between the two clocks read (macOS) alone (`last_input_at`)
INPUT_SLACK_MS = 25


def last_input_at(idle_ms: int | None, now: float, last: list[int]) -> int:
    """When the last input came (a key, a button, the wheel, a move of the pointer: any), in ms of this process's
    monotonic clock read *now* (seconds), from the system's time since it came (*idle_ms*; None: not told), only to
    tell that some came, as Windows' ticks; 0 where it is not told. A reading within INPUT_SLACK_MS of the last answer
    (*last*: the system's own, kept in its module) gives that answer again."""
    if idle_ms is None:
        return 0
    at = max(1, int(now * 1000) - idle_ms)
    if abs(at - last[0]) <= INPUT_SLACK_MS:
        return last[0]
    last[0] = at
    return at


class Desktop:
    """The `desktop` service's part that is the same on X11 and macOS, over the system's module *system*, asked by
    name at each call (see the module); each public method is the system's module's function of the same name."""

    def __init__(self, system: ModuleType) -> None:
        self.system = system

    # ------------------------------------------------------------------ the windows a query names
    def match_windows(self, query: str, windows: Sequence[WindowInfo] | None = None) -> list[WindowInfo]:
        """`capture.windows.match_windows` over *windows*, the system's windows (`list_windows`) where none are
        given."""
        if windows is None and query.strip():
            windows = self.system.list_windows()
        return _windows.match_windows(query, windows if windows is not None else [])

    def find_window(self, query: str, windows: Sequence[WindowInfo] | None = None) -> WindowInfo | None:
        """The one window *query* names (`match_windows`); None when none does, and when several do."""
        found = self.system.match_windows(query, windows)
        return found[0] if len(found) == 1 else None

    # ------------------------------------------------------------------ the window in front
    def foreground_owner(self, hwnd: int, viewer: int, own_pid: int | None = None) -> str:
        """`front_owner` of the window *hwnd* (the one in front) for the viewer's window *viewer*: its process and its
        top-level windows as the system's `front_facts` gives them (on X11 itself, its program's window and the
        window that one is a dialog of; on macOS itself alone)."""
        if not hwnd:
            return "other"
        pid, tops = self.system.front_facts(hwnd)
        if not tops:
            return "other"
        return front_owner(pid, tops, os.getpid() if own_pid is None else own_pid, int(viewer or 0))

    # ------------------------------------------------------------------ a window's area cut from its newest frame
    def streamed(self, hwnd: int) -> Image.Image | None:
        """The window's own area from its newest frame (the system's `stream`), as Windows' `_compositor_frame` has
        it: a frame of another size than the window's frames have now has one taken anew (`stream.restart`, once for
        every size, and once more for a size it had before once a frame fitted another: `stream.fitted`), and the
        frame it was cut from noted (`captured_frame`). None: no frame to be had. Called without the system's lock
        (X11's: the stream's thread takes it to make the frame waited for)."""
        system = self.system
        stream = system.stream
        frame = stream.latest(hwnd)
        if frame is None:
            return None
        boxes = system._frame_boxes(hwnd)
        if boxes is None:
            return None
        box = stream.crop_box(frame.size, *boxes)
        if box is None and stream.restart(hwnd, _size(boxes[0])):
            frame = stream.latest(hwnd)
            boxes = system._frame_boxes(hwnd)
            if frame is None or boxes is None:
                return None
            box = stream.crop_box(frame.size, *boxes)
        if box is None:
            return None
        stream.fitted(hwnd, _size(boxes[0]))
        system._last_frame = (int(hwnd), frame)
        return frame.image(box)

    def captured_frame(self, hwnd: int) -> Any:
        """The frame (`stream.Frame`) the last capture of the window *hwnd* (`capture_window`) was cut from; None when
        that capture was not the stream's or was of another window."""
        last = self.system._last_frame
        return last[1] if last is not None and last[0] == int(hwnd) else None

    def frame_image(self, hwnd: int, frame: Any) -> Image.Image | None:
        """The own area of the window *hwnd* in *frame*, a frame held by reference (`stream.secure`), as an RGB image -
        what `capture_window` would have given while it was the newest -; None when it is not of the size the window's
        frames have now (resized since), or the window is gone. Nothing is captured, started or waited for."""
        boxes = self.system._frame_boxes(hwnd) if frame is not None else None
        box = self.system.stream.crop_box(frame.size, *boxes) if boxes is not None else None
        return frame.image(box) if box is not None else None

    def fresh_frame(self, hwnd: int, seq: int) -> bool:
        """Whether the stream holds a frame of the window *hwnd* newer than frame *seq* and of the window's present
        size: the window drew it since. Nothing is waited for; a session is started when there is none (it has no
        frame yet, so False)."""
        if not self.system._askable(hwnd):
            return False
        frame = self.system.stream.latest(hwnd, 0.0)
        if frame is None or frame.seq <= seq:
            return False
        boxes = self.system._frame_boxes(hwnd)
        return boxes is not None and self.system.stream.crop_box(frame.size, boxes[0]) is not None

    # ------------------------------------------------------------------ the windows over a window
    def behind_others(self, hwnd: int) -> bool:
        """Whether another window lies over the area of the window *hwnd* (`windows_over`): a copy of the screen there
        would show that window. False for a window that is gone, or where the system cannot be asked."""
        return self._covered(hwnd, opaque=False)

    def covered_by_opaque(self, hwnd: int) -> bool:
        """Whether a window that hides what lies under it lies over any of the area of *hwnd* (`windows_over` with
        *opaque*). False for a window that is gone, or where the system cannot be asked."""
        return self._covered(hwnd, opaque=True)

    def fully_covered(self, hwnd: int, opaque: bool = False) -> bool:
        """Whether the windows above *hwnd* (`windows_over`) hide every point of its area that lies on the screen (on
        macOS: on its display). False for a window that is gone, minimised or hidden, or where the system cannot be
        asked."""
        shown = self.system._shown_rect(hwnd)
        return shown is not None and covers(self.system.windows_over(hwnd, opaque), shown)

    def _covered(self, hwnd: int, opaque: bool) -> bool:
        own = self.system._own_rect(hwnd)
        return own is not None and any(rects_overlap(own, r) for r in self.system.windows_over(hwnd, opaque))


def _size(bounds: Rect) -> tuple[int, int]:
    return bounds[2] - bounds[0], bounds[3] - bounds[1]


class ForegroundNotes:
    """Windows' `capture.windows.ForegroundNotes` where the changes of the window in front come from a `WindowEvents`
    of the notes' own (X11's, macOS's; no window watched), for the see-through mode's log of the foreground
    (`ui.seethrough.foreground_tick`): each window that came to the front noted as the events find it, on their
    thread (the system's `fronted`: its process and windows, and - for a window of this process only - its class or
    its program's name), at most MAX_NOTES kept until `take`n; none for no window in front. No title, no text of a
    window is read. Where the events cannot be had the notes are there all the same, with none coming (`hooked`
    False): `now` is all they give, as on Windows without its hook. A system's class gives `start` (its own events,
    None off the system: `_started`) and `_desktop` (its desktop module, whose `fronted` and `foreground_window` are
    asked at each call)."""

    def __init__(self, events: Any = None) -> None:
        self.notes: list[Fronted] = []
        self._me = os.getpid()
        self._lock = threading.Lock()
        self._events = events

    @staticmethod
    def _desktop() -> Any:
        """The system's desktop module (a system's class gives it)."""
        raise NotImplementedError

    @classmethod
    def _started(cls, events: Callable[[], Any]) -> Self:
        """(a system's `start`) The notes, with the events *events* starts (the system's `WindowEvents.start`) - their
        `on_front` the notes' own -, or with none where it gives none."""
        notes = cls()
        started = events()
        if started is not None:
            started.on_front = notes._note
            notes._events = started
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
        """The window in front now, as a note (the log looks at it on each of its ticks as well)."""
        desktop = self._desktop()
        return desktop.fronted(desktop.foreground_window(), self._me)

    def close(self) -> None:
        """No note comes in after this: the events' thread ended (X11's: their connection closed)."""
        events, self._events = self._events, None
        if events is not None:
            events.close()

    def _note(self, hwnd: int) -> None:
        """(the events' thread) The window that came to the front, noted - none for no window in front (an X11 window
        manager says so for a moment as the focus goes from one window to the next; Windows' hook tells of a window
        only)."""
        if not hwnd:
            return
        note = self._desktop().fronted(hwnd, self._me)
        with self._lock:
            self.notes.append(note)
            if len(self.notes) > MAX_NOTES:  # (not taken for long: the oldest go)
                del self.notes[: len(self.notes) - MAX_NOTES]
