"""The viewer's frames as every system's `stream` keeps and hands them, and whether a captured picture shows
nothing - the same on every system: Windows' stream (`capture.wgc`, Windows.Graphics.Capture), X11's
(`capture.x11.stream`) and macOS's (`capture.macos.stream`) import these, and Windows' modules hand them on under
their names (``wgc.Frame is frames.Frame``, ``windows.is_black is frames.is_black``), as the seam does
(`taslation.capture`).

* A frame (`Frame`: its bytes, its count, whether it holds the very bytes of the one before, the count of the newest
  frame of bytes of its own) and the newest frame held by reference with when it came (`Held`: what a turn of the page
  secures as the page it leaves); where a window's client area lies in a frame (`crop_box`) and whether a frame holds
  the very bytes of another (`same_bytes`: one memcmp).
* The listeners told of every frame (`add_listener`) or of every frame of bytes of its own alone
  (`add_change_listener`): one list each, which every system's session tells on its capture's thread.
* The sessions' times: how long a new session's first frame is waited for (START_WAIT_S), when one that ended is tried
  again (RETRY_S), how often its thread looks at Stop (CHECK_S) and how long it is given to end (JOIN_S), the least
  time between two frames (MIN_UPDATE_MS; FAST_UPDATE_MS while the lettering lies over the viewer), the frames whose
  moments are kept (ARRIVALS_KEPT).
* Whether a capture is of one flat colour (`is_blank`: what PrintWindow gives for a window it cannot draw) or shows
  nothing (`is_black`).

How Windows' session counts the frames that came, keeps the newest and tells the listeners (`wgc._Session`, which X11's
and macOS's sessions take up through `capture.onesession`) is still Windows' module's. Nothing here captures, starts or
waits for anything, and nothing writes a file."""

from __future__ import annotations

import ctypes
import sys
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
from PIL import Image

START_WAIT_S = 0.6  # how long a new session is waited for: its first frame took 281 ms on the test machine
RETRY_S = 5.0  # a session that ended is started again this long later at the earliest
CHECK_S = 0.25  # how often the session's thread looks at Stop and at whether the capture still runs
JOIN_S = 1.0  # at exit, how long the session's thread is given to end the capture
SIZE_SLACK = 1  # a frame this many pixels off the window's bounds is the window's (rounding at fractional scaling)
MIN_UPDATE_MS = 50  # the system sends at most one frame in so many ms, the last one of a change included
FAST_UPDATE_MS = 16  # ... while TASlation's lettering lies over the viewer (see-through mode: `set_update_ms`)
# The moments the session's last so many frames came are kept (`arrived`): the window's look that finds a new frame
# since the one it knew tells a page job until when that one was still the latest (`ui.live._frame_left`), and the look
# that captured the job's frame when that one came (`ui.live._came`: how long the viewer held it is counted from then);
# a turn's animation draws some 60 frames a second, and the look comes FRAME_STEP_MS after the one before as a rule, a
# few hundred ms at worst while the window works out a frame
ARRIVALS_KEPT = 64

Box = tuple[int, int, int, int]  # left, top, right, bottom


@dataclass(frozen=True)
class Frame:
    """One frame of the window: *bgra* (height, width, 4), a copy of its own - the one before's array where *same*
    (the window drew again what it showed: the very bytes of the frame before) -; *seq* counts the session's frames;
    *change* is the count of the newest frame of bytes of its own up to this one (this one's, or for a frame of the
    very bytes of the one before, that of the frame whose bytes it repeats): two frames of one *change* hold the very
    same picture. Its array is never written to: a frame may be held by reference (`secure`)."""

    bgra: np.ndarray
    seq: int
    same: bool = False
    change: int = 0

    @property
    def size(self) -> tuple[int, int]:
        return self.bgra.shape[1], self.bgra.shape[0]

    def image(self, box: Box | None = None) -> Image.Image:
        """The frame, or the part of it in *box* (`crop_box`), as an RGB image."""
        left, top, right, bottom = box if box is not None else (0, 0, *self.size)
        return Image.fromarray(np.ascontiguousarray(self.bgra[top:bottom, left:right, 2::-1]))


@dataclass(frozen=True)
class Held:
    """The newest frame of a session as `secure` took it, by reference (nothing copied): the frame, when it came
    (`time.monotonic`; None for none known), the count of the newest frame of bytes of its own (*change*: the frame's
    own `Frame.change`) and when that one came (*change_at*: the session's first frame counts, when it is the newest
    of bytes of its own)."""

    frame: Frame
    at: float | None
    change: int
    change_at: float | None

    @property
    def nbytes(self) -> int:
        """What holding the frame keeps in memory (its pixels)."""
        return int(self.frame.bgra.nbytes)


def crop_box(size: tuple[int, int], bounds: Box, client: tuple[int, int, int, int] | None = None) -> Box | None:
    """Where the client area lies in a frame of *size* (width, height) of a window with the extended frame bounds
    *bounds* (screen pixels, which is what a frame shows: without the invisible resize borders), *client* being
    (x, y, width, height) on the screen; the whole frame when *client* is None. None when the frame is not of this
    window's size (a resize on its way) or holds nothing of the client area. Only what lies inside the bounds is
    taken."""
    width, height = size
    if abs(width - (bounds[2] - bounds[0])) > SIZE_SLACK or abs(height - (bounds[3] - bounds[1])) > SIZE_SLACK:
        return None
    if client is None:
        return (0, 0, width, height) if width > 0 and height > 0 else None
    x, y, w, h = client
    left, top = x - bounds[0], y - bounds[1]
    box = max(0, left), max(0, top), min(width, left + w), min(height, top + h)
    return box if box[0] < box[2] and box[1] < box[3] else None


if sys.platform == "win32":
    try:  # (`same_bytes`: the C library's memcmp, called without the GIL)
        _memcmp: Any = ctypes.CDLL("msvcrt").memcmp
        _memcmp.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
        _memcmp.restype = ctypes.c_int
    except (OSError, AttributeError):  # pragma: no cover - numpy compares instead
        _memcmp = None
else:
    _memcmp = None


def same_bytes(held: np.ndarray, buffer: np.ndarray) -> bool:
    """Whether *buffer* (the package's frame: its rows may lie a pitch apart wider than a row) holds the very bytes of
    *held* (a frame's own copy), both of one shape and type: one memcmp where both are C-contiguous, one a row where the
    rows lie apart, numpy elsewhere - 1.1 ms for a frame of 1920 x 1032 and 1.6 ms for one of 1906 x 1009 whose rows lie
    apart, where their copy took 1.9 and 2.1 ms (measured on the owner's machine); a frame that differs ends at its
    first row that does."""
    if held.shape != buffer.shape or held.dtype != buffer.dtype:
        return False
    if held is buffer:
        return True
    if _memcmp is None or not held.flags.c_contiguous or held.ndim != 3 or buffer.strides[1:] != held.strides[1:]:
        return bool(np.array_equal(held, buffer))
    if buffer.flags.c_contiguous:
        return int(_memcmp(held.ctypes.data, buffer.ctypes.data, held.nbytes)) == 0
    a, b, row, step = held.ctypes.data, buffer.ctypes.data, held.strides[0], buffer.strides[0]
    for i in range(held.shape[0]):
        if _memcmp(a + i * row, b + i * step, row):
            return False
    return True


_listeners: list[Callable[[int, int], None]] = []  # told of every frame: (window, its frame count)
_change_listeners: list[Callable[[int, int], None]] = []  # ... of every frame of bytes of its own (`Frame.same` False)


def add_listener(listener: Callable[[int, int], None]) -> None:
    """*listener* told of every frame that comes, as (window, frame count), on the capture's thread: it must only take
    a note (set an event) and return."""
    if listener not in _listeners:
        _listeners.append(listener)


def remove_listener(listener: Callable[[int, int], None]) -> None:
    if listener in _listeners:
        _listeners.remove(listener)


def add_change_listener(listener: Callable[[int, int], None], first: bool = False) -> None:
    """*listener* told as `add_listener`'s, of the frames of bytes of their own alone: none of the frames a window
    standing still presents anew with the very bytes of the one before (some 43 a second on an owner's viewer). With
    *first*, before every listener there already (a turn told by the frames is queued before the window is woken for
    the frame: `capture.wayland.keys`)."""
    if listener not in _change_listeners:
        if first:
            _change_listeners.insert(0, listener)
        else:
            _change_listeners.append(listener)


def remove_change_listener(listener: Callable[[int, int], None]) -> None:
    if listener in _change_listeners:
        _change_listeners.remove(listener)


# ------------------------------------------------------------------ a capture that shows nothing
def _is_blank(arr: np.ndarray) -> bool:
    if arr.size == 0:
        return True
    sample = arr[:: max(1, arr.shape[0] // 64), :: max(1, arr.shape[1] // 64)]
    return int(sample.max()) - int(sample.min()) < 8


def is_blank(image: Image.Image) -> bool:
    """Whether a capture is one flat colour: what PrintWindow gives for a window it cannot draw."""
    return _is_blank(np.asarray(image))


BLACK_MEAN = 5  # a capture area darker than this on average (of 255) shows nothing: a black page with a spinner, say
BLACK_FLAT = 40  # a frame of one flat colour is black up to this: a white one is a blank page of the book


def is_black(image: Image.Image, margins: tuple[int, int, int, int] = (0, 0, 0, 0)) -> bool:
    """Whether the viewer's frame *image* shows nothing: its capture area (what *margins* leave) nearly black on
    average, or the whole frame of one dark colour (`is_blank`)."""
    arr = np.asarray(image)
    if arr.size == 0:
        return True
    height, width = arr.shape[:2]
    left, top, right, bottom = (max(0, int(m)) for m in margins)
    area = arr[top:max(top, height - bottom), left:max(left, width - right)]
    if area.size == 0:
        area = arr
    if float(area[::2, ::2].mean()) < BLACK_MEAN:
        return True
    return _is_blank(arr) and float(arr[::4, ::4].mean()) < BLACK_FLAT
