"""The desktop in a Wayland session - the `desktop` service of `taslation.capture` there (X11's: `capture.x11.desktop`,
Windows': `capture.windows`). A Wayland program sees no other program's window: not its title, its place, its state,
whether it is in front or what lies over it. What it is given is the one window the person shares through the
ScreenCast portal (`stream`), as its frames - so there is one window to list, the shared one (`SHARED_WINDOW`), and
TASlation's own windows, which are X11 windows under XWayland (Tk), are X11's desktop's as ever (every function here
hands any other window to `capture.x11.desktop`, whose `__getattr__` hands the names it has not on to Windows').

* The list (`list_windows`): the shared window alone, titled SHARED_TITLE - whatever is shared, or before anything
  is: choosing it in the window's list shares it (the portal's dialog, `capture.share_again`). Its title is the same
  in every language and for every viewer (it names no book: the window asks for the book's name, `ui.viewers`).
* Where it is: on Wayland the viewer is read FULL SCREEN only - its frames are then the whole of an output, so its
  place is that output's, and the lettering lies where the frames say. Whether a frame is the window full screen is
  `full_screen_output`'s rule: the frame's size is an output's (its pixels, or its logical size at its integer
  scale) - a window stream of a window not full screen is of the window's own size on some compositors -, and where
  the frames carry an alpha (`stream.source_format`), neither its last row nor its last column is wholly clear - a
  window stream that is of the output's size whatever the window's leaves the rest of the output clear there. A frame
  that is not full screen is no capture (`capture_window` raises the CaptureError that tells the person to make the
  viewer full screen), and the layer hides the lettering (`viewer_state`: "minimised").
* The sharing's own states each give their one line (`state_message`: asking in the dialog, stopped, declined, not
  possible here), as a CaptureError of `capture_window` and through the layer's hidden lettering; a window shared
  whose stream gives no frame says the viewer is not seen (`viewer.gone`: a minimised window draws none).
* Scaled outputs: a frame of an output at another scale than 1 is read at the output's logical size (`logical`: the
  pixels resized), the size TASlation's own windows have under XWayland - the page is read and lettered at the
  logical size there.
* What cannot be known here, and the answer given: the window in front (none of TASlation's own in front: the
  viewer's, whatever window it is - `foreground_window`, `front_facts`), the windows over the viewer (none:
  `windows_over` - a window stream keeps sending the window's own pixels while another window covers it, so nothing
  tells TASlation that the lettering now lies over another window: a known limit, docs/DEVELOPMENT.md), the pointer
  over it and its buttons (not seen), its program and its DPI (none; the desktop's). Nothing here raises, moves,
  resizes or focuses the shared window, and nothing reads a pixel but the frames the person shared."""

from __future__ import annotations

import logging
import os
import sys
import threading
import time
from typing import Any, Sequence

import numpy as np
from PIL import Image

from ...messages import Message
from .. import shareddesktop
from ..frames import Frame
from ..windowinfo import CaptureError, Fronted, Rect, WindowInfo
from ..x11 import desktop as _x11
from . import stream, wire

LOG = logging.getLogger(__name__)

# the names of the `desktop` service this module gives in a Wayland session: X11's, each answering for the shared
# window itself and handing any other window (TASlation's own, under XWayland) to X11's desktop
PROVIDES = _x11.PROVIDES
SHARED_WINDOW = stream.SHARED_WINDOW
SHARED_TITLE = "Shared window"  # (a window title, not a sentence: the same in every language, see the module)
OUTPUTS_KEPT_S = 2.0  # the outputs are read again once the last reading is this old (`outputs`)
SHARE_WAIT_S = 2.0  # how long `capture_window` waits for a first frame of a share that is under way

_shared = shareddesktop.Desktop(sys.modules[__name__])
_outputs_lock = threading.Lock()
_outputs: tuple[float, list[wire.Output]] = (float("-inf"), [])
_logical_lock = threading.Lock()
_logical: tuple[int, int, Frame] | None = None  # (frame's seq, the change it is of, the frame at the logical size)
_last_frame: tuple[int, Any] | None = None  # (the window and the frame the last capture of it was cut from)


def __getattr__(name: str) -> Any:
    """Any other name of the `desktop` service: X11's desktop's (see the module)."""
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(_x11, name)


def _is_shared(hwnd: int | None) -> bool:
    return int(hwnd or 0) == SHARED_WINDOW


# ------------------------------------------------------------------ the full-screen rule (no system asked)
carries_alpha = stream.carries_alpha  # (whether frames of a format carry an alpha: the stream's, which logs it too)


def frame_sizes(output: wire.Output) -> set[tuple[int, int]]:
    """The sizes a frame of a window full screen on *output* may have: its mode's pixels (turned with its transform)
    and its logical size at its integer scale."""
    pw, ph = output.pixels
    if output.transform % 2:  # (90 and 270 degrees, flipped or not: the mode's pixels turned)
        pw, ph = ph, pw
    sizes = {(int(pw), int(ph)), (int(output.width) * int(output.scale or 1), int(output.height) * int(output.scale
                                                                                                    or 1))}
    return {s for s in sizes if s[0] > 0 and s[1] > 0}


def full_screen_output(bgra: np.ndarray, outputs: Sequence[wire.Output], alpha: bool,
                       position: tuple[int, int] | None = None) -> wire.Output | None:
    """The output the frame *bgra* shows a window full screen on (see the module), None where it shows none: the
    frame's size is one of an output's sizes (`frame_sizes`), and - where the frames carry an alpha (*alpha*) - its last
    row and its last column each hold a pixel that is not clear. Of several outputs of that size the one at
    *position* (the portal's, where it tells one), else the first."""
    if bgra is None or bgra.ndim != 3 or bgra.shape[0] < 2 or bgra.shape[1] < 2:
        return None
    h, w = bgra.shape[:2]
    fits = [o for o in outputs if (w, h) in frame_sizes(o)]
    if not fits:
        return None
    if alpha and bgra.shape[2] == 4 and (not bgra[-1, :, 3].any() or not bgra[:, -1, 3].any()):
        return None
    if position is not None:
        at = next((o for o in fits if (o.x, o.y) == tuple(position)), None)
        if at is not None:
            return at
    return fits[0]


def factor_of(output: wire.Output, frame_size: tuple[int, int]) -> float:
    """How many of a frame's pixels make one logical unit of *output* (1.0 at scale 1)."""
    return frame_size[0] / output.width if output.width > 0 else 1.0


# ------------------------------------------------------------------ the outputs, the share
def outputs() -> list[wire.Output]:
    """The compositor's outputs, read again once the last reading is OUTPUTS_KEPT_S old ([] where none answers)."""
    global _outputs
    with _outputs_lock:
        at, found = _outputs
        if time.monotonic() - at < OUTPUTS_KEPT_S:
            return found
    try:
        found = wire.outputs()
    except (OSError, wire.WireError) as e:
        LOG.info("the compositor's outputs could not be read: %s", e)
        found = []
    with _outputs_lock:
        _outputs = (time.monotonic(), found)
    return found


def state_message() -> Message | None:
    """The line the sharing's state gives (`stream.sharing`): asking in the desktop's dialog, stopped, declined, not
    possible here; None while a window is shared or a share is to be started."""
    state, why = stream.sharing()
    if state == stream.ASKING:
        return Message("viewer.wayland_asking")
    if state == stream.STOPPED:
        return Message("viewer.wayland_stopped")
    if state == stream.DECLINED:
        return Message("viewer.wayland_not_shared")
    if state == stream.REFUSED:
        from . import portal

        if why == portal.NO_PORTAL:
            return Message("viewer.wayland_no_portal")
        if why == portal.NO_WINDOW_SOURCE:
            return Message("viewer.wayland_no_window_source")
        return Message("viewer.wayland_share_failed")
    return None


def _position() -> tuple[int, int] | None:
    shared = stream.shared()
    return shared.position if shared is not None else None


def placed(frame: Frame | None) -> wire.Output | None:
    """The output *frame* shows the shared window full screen on (`full_screen_output`); None: not full screen, or
    no frame."""
    if frame is None:
        return None
    return full_screen_output(frame.bgra, outputs(), carries_alpha(stream.source_format()), _position())


def logical(frame: Frame, output: wire.Output) -> Frame:
    """*frame* at the logical size of *output* (itself at a factor of 1): the pixels resized once for each frame."""
    global _logical
    width, height = int(output.width), int(output.height)
    if frame.size == (width, height) or width <= 0 or height <= 0:
        return frame
    with _logical_lock:
        if _logical is not None and _logical[0] == frame.seq and _logical[2].size == (width, height):
            return _logical[2]
    # (four channels of bytes: taken for RGBA - the order is the frame's, which a resize keeps)
    rgba = Image.fromarray(np.ascontiguousarray(frame.bgra)).resize((width, height), Image.Resampling.BOX)
    made = Frame(np.asarray(rgba), frame.seq, frame.same, frame.change)
    with _logical_lock:
        _logical = (frame.seq, frame.change, made)
    return made


def _output_rect() -> Rect:
    """The shared window's rectangle: the output its newest frame is full screen on, else the portal's position's,
    else the first output ((0, 0, 0, 0) for none)."""
    found = outputs()
    on = placed(stream.peek(SHARED_WINDOW)) if found else None
    if on is None and found:
        position = _position()
        on = next((o for o in found if position is not None and (o.x, o.y) == tuple(position)), found[0])
    return on.box if on is not None else (0, 0, 0, 0)


def full_screen_frame(wait: float = 0.0) -> tuple[Frame, wire.Output]:
    """The shared window's newest frame at the logical size of the output it is full screen on, and that output;
    CaptureError with the line to show where there is none: the sharing's state (`state_message`), no frame yet, or a
    frame that is not full screen."""
    frame = stream.latest(SHARED_WINDOW, wait) if wait > 0 else stream.peek(SHARED_WINDOW)
    if frame is None:
        frame = stream.latest(SHARED_WINDOW, 0.0)
    said = state_message()
    if said is not None and said.code != "viewer.wayland_asking":
        raise CaptureError(said)
    if frame is None:  # (shared, and no frame: a minimised window draws none - the dialog's line only while it is up)
        sharing = stream.sharing()[0] == stream.SHARING
        raise CaptureError(said or Message("viewer.gone" if sharing else "viewer.wayland_asking"))
    output = placed(frame)
    if output is None:
        raise CaptureError(Message("viewer.wayland_full_screen"))
    return logical(frame, output), output


# ------------------------------------------------------------------ the windows
def list_windows(include_own: bool = False) -> list[WindowInfo]:
    """The shared window (see the module); with *include_own*, TASlation's own windows after it (X11's)."""
    rect = _output_rect()
    out = [WindowInfo(SHARED_WINDOW, SHARED_TITLE, "", 0, rect, "")]
    if include_own:
        out += [w for w in _x11.list_windows(include_own=True) if w.pid and w.pid == os.getpid()]
    return out


match_windows, find_window = _shared.match_windows, _shared.find_window


def window_exists(hwnd: int) -> bool:
    return True if _is_shared(hwnd) else _x11.window_exists(hwnd)


def window_title(hwnd: int) -> str:
    return SHARED_TITLE if _is_shared(hwnd) else _x11.window_title(hwnd)


def window_class(hwnd: int) -> str:
    return "" if _is_shared(hwnd) else _x11.window_class(hwnd)


def window_pid(hwnd: int) -> int:
    return 0 if _is_shared(hwnd) else _x11.window_pid(hwnd)


def program_name(pid: int) -> str:
    return _x11.program_name(pid) if pid else ""


def window_shown(hwnd: int) -> bool:
    """The shared window: shown while it is shared and its newest frame is full screen."""
    if _is_shared(hwnd):
        return viewer_state(hwnd) == ""
    return _x11.window_shown(hwnd)


def window_minimised(hwnd: int) -> bool:
    return False if _is_shared(hwnd) else _x11.window_minimised(hwnd)


def window_maximised(hwnd: int) -> bool:
    return False if _is_shared(hwnd) else _x11.window_maximised(hwnd)


def is_fullscreen(hwnd: int) -> bool:
    if _is_shared(hwnd):
        return placed(stream.peek(SHARED_WINDOW)) is not None
    return _x11.is_fullscreen(hwnd)


def window_rect(hwnd: int) -> Rect:
    return _output_rect() if _is_shared(hwnd) else _x11.window_rect(hwnd)


def visible_rect(hwnd: int) -> Rect | None:
    if _is_shared(hwnd):
        return _output_rect() if window_shown(hwnd) else None
    return _x11.visible_rect(hwnd)


def client_rect_on_screen(hwnd: int) -> tuple[int, int, int, int]:
    if _is_shared(hwnd):
        left, top, right, bottom = _output_rect()
        return left, top, right - left, bottom - top
    return _x11.client_rect_on_screen(hwnd)


def capture_window(hwnd: int, client_only: bool = True, allow_screen_fallback: bool = True) -> Image.Image:
    """The shared window's newest frame, full screen, at its output's logical size (`full_screen_frame`; a first
    frame of a share under way waited for up to SHARE_WAIT_S); CaptureError with the line to show where there is none.
    Any other window: X11's."""
    global _last_frame
    if not _is_shared(hwnd):
        return _x11.capture_window(hwnd, client_only, allow_screen_fallback)
    _last_frame = None
    frame, _output = full_screen_frame(SHARE_WAIT_S)
    _last_frame = (SHARED_WINDOW, frame)
    return frame.image()


def captured_frame(hwnd: int) -> Any:
    if not _is_shared(hwnd):
        return _x11.captured_frame(hwnd)
    last = _last_frame
    return last[1] if last is not None and last[0] == SHARED_WINDOW else None


def frame_image(hwnd: int, frame: Any) -> Image.Image | None:
    """The shared window in *frame* (held by reference) at the logical size, None where it is not full screen."""
    if not _is_shared(hwnd):
        return _x11.frame_image(hwnd, frame)
    if frame is None:
        return None
    made = _logical
    if frame is captured_frame(hwnd) or (made is not None and frame is made[2]):
        return frame.image()  # (one at the logical size already)
    output = placed(frame)
    return logical(frame, output).image() if output is not None else None


def fresh_frame(hwnd: int, seq: int) -> bool:
    if not _is_shared(hwnd):
        return _x11.fresh_frame(hwnd, seq)
    frame = stream.latest(SHARED_WINDOW, 0.0)
    return frame is not None and frame.seq > seq and placed(frame) is not None


def capture_screen_rect(x: int, y: int, width: int, height: int) -> Image.Image:
    """X11's (XWayland's screen: TASlation's own windows alone - no other program's pixels are on it)."""
    return _x11.capture_screen_rect(x, y, width, height)


def monitor_rect(hwnd: int) -> Rect | None:
    return _output_rect() if _is_shared(hwnd) else _x11.monitor_rect(hwnd)


def work_area(hwnd: int) -> Rect | None:
    return _output_rect() if _is_shared(hwnd) else _x11.work_area(hwnd)


def screen_dpi() -> int | None:
    return _x11.screen_dpi()


# ------------------------------------------------------------------ the window in front
def foreground_window() -> int:
    """X11's window in front where it is one of TASlation's own, else the shared window: any other window in front - a
    Wayland window, or another program's under XWayland, as a viewer may be - is taken for the viewer, as nothing tells
    which one is shared (a window of XWayland's not TASlation's taken for "another program" would leave every turn
    of a viewer under XWayland unfollowed)."""
    front = _x11.foreground_window()
    if front and _x11.front_facts(front)[0] == os.getpid():
        return front
    return SHARED_WINDOW


def window_at_pointer() -> int:
    return _x11.window_at_pointer()


def front_facts(hwnd: int) -> tuple[int, tuple[int, ...]]:
    return (0, (SHARED_WINDOW,)) if _is_shared(hwnd) else _x11.front_facts(hwnd)


foreground_owner = _shared.foreground_owner


def fronted(hwnd: int, own_pid: int | None = None) -> Fronted:
    if _is_shared(hwnd):
        return Fronted(time.monotonic(), SHARED_WINDOW, 0, SHARED_WINDOW, 0, "")
    return _x11.fronted(hwnd, own_pid)


def give_foreground(hwnd: int, wait: bool = True) -> bool:
    """X11's for TASlation's own windows; the shared window is never activated by TASlation (False)."""
    return False if _is_shared(hwnd) else _x11.give_foreground(hwnd, wait)


def program_window(hwnd: int) -> int:
    return SHARED_WINDOW if _is_shared(hwnd) else _x11.program_window(hwnd)


# ------------------------------------------------------------------ the windows over a window: not known here
def windows_over(hwnd: int, opaque: bool = False) -> list[Rect]:
    return [] if _is_shared(hwnd) else _x11.windows_over(hwnd, opaque)


def behind_others(hwnd: int) -> bool:
    return False if _is_shared(hwnd) else _x11.behind_others(hwnd)


def fully_covered(hwnd: int, opaque: bool = False) -> bool:
    return False if _is_shared(hwnd) else _x11.fully_covered(hwnd, opaque)


def covered_by_opaque(hwnd: int) -> bool:
    return False if _is_shared(hwnd) else _x11.covered_by_opaque(hwnd)


def windows_above(hwnd: int, own: Sequence[int] | frozenset[int] = ()) -> list[tuple[int, Rect]]:
    return [] if _is_shared(hwnd) else _x11.windows_above(hwnd, own)


def any_under(windows: Sequence[int], hwnd: int) -> bool:
    return False if _is_shared(hwnd) else _x11.any_under(windows, hwnd)


class WindowEvents:
    """The window events of a Wayland session, as X11's `WindowEvents` gives them (`ui.live._follower`): no event of
    another program's window comes to a Wayland program, so there are none to take - the shared window is never told
    renamed, moved or closed (its sharing's states are the stream's), and it is the window in front for the following
    (`front`), as nothing tells otherwise. What follows the viewer is its frames: the following of the turns starts on
    them (`ui.turnfollow`, the `keys` service: `capture.wayland.keys`). Nothing here runs a thread or asks anything."""

    def __init__(self) -> None:
        self.front = SHARED_WINDOW
        self.viewer = 0
        self.on_moved: Any = None
        self.on_front: Any = None
        self.active = True

    @classmethod
    def start(cls) -> "WindowEvents":
        return cls()

    def watch(self, hwnd: int | None) -> bool:
        """The window *hwnd* followed (the shared one, or none): nothing to ask for."""
        self.viewer = int(hwnd or 0)
        return True

    def take(self) -> list[tuple[str, int]]:
        return []

    def close(self) -> None:
        self.active = False


ForegroundNotes = _x11.ForegroundNotes


def last_input() -> int:
    return _x11.last_input()


# ------------------------------------------------------------------ what TASlation never does to the shared window
def raise_window(hwnd: int) -> Any:
    return None if _is_shared(hwnd) else _x11.raise_window(hwnd)


def lower_window(raised: Any) -> None:
    if raised is not None and not _is_shared(getattr(raised, "hwnd", 0)):
        _x11.lower_window(raised)


def unminimise_window(hwnd: int, below: int | None = None) -> bool:
    return False if _is_shared(hwnd) else _x11.unminimise_window(hwnd, below)


def move_window(hwnd: int, rect: Rect) -> bool:
    return False if _is_shared(hwnd) else _x11.move_window(hwnd, rect)


def map_without_focus(hwnd: int) -> bool:
    return _x11.map_without_focus(hwnd)


def dialog_over(hwnd: int, viewer: int) -> bool:
    """X11's for a viewer of X11's; over the shared window, none (a Wayland window is no X window's owner)."""
    return False if _is_shared(viewer) else _x11.dialog_over(hwnd, viewer)


# ------------------------------------------------------------------ for the see-through layer (`capture.wayland.layer`)
def viewer_state(hwnd: int) -> str:
    """The shared window: "" while it is shared and its newest frame is full screen; "minimised" otherwise (sharing
    asked, stopped, declined, not possible; no frame; not full screen) - the layer hides the lettering then. Any other
    window: X11's."""
    if not _is_shared(hwnd):
        return _x11.viewer_state(hwnd)
    if stream.sharing()[0] != stream.SHARING:
        return "minimised"
    return "" if placed(stream.peek(SHARED_WINDOW)) is not None else "minimised"


def viewer_boxes(hwnd: int) -> tuple[tuple[int, int, int, int], Rect] | None:
    """The shared window: its output's area as its own area and as its frames' rectangle (logical units)."""
    if not _is_shared(hwnd):
        return _x11.viewer_boxes(hwnd)
    rect = _output_rect()
    if rect[2] <= rect[0] or rect[3] <= rect[1]:
        return None
    return (rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1]), rect


def window_facts(hwnd: int) -> dict[str, Any] | None:
    """X11's keys (`capture.x11.desktop.window_facts`); the shared window's as a full-screen window on its output."""
    if not _is_shared(hwnd):
        return _x11.window_facts(hwnd)
    return {"visible": True, "iconic": viewer_state(hwnd) != "", "on_monitor": True, "rect": _output_rect(),
            "alpha": None, "tool": False, "app": False, "owned": False, "button": True, "title": SHARED_TITLE}


def sized_at(hwnd: int, point: tuple[int, int] | None, inner: int) -> bool:
    return False if _is_shared(hwnd) else _x11.sized_at(hwnd, point, inner)


# (what `shareddesktop.Desktop` asks of the module: the shared window's answers above, X11's for the others)
def _askable(hwnd: int) -> bool:
    return True if _is_shared(hwnd) else _x11._askable(hwnd)


def _own_rect(hwnd: int) -> Rect | None:
    return _output_rect() if _is_shared(hwnd) else _x11._own_rect(hwnd)


def _shown_rect(hwnd: int) -> Rect | None:
    return visible_rect(hwnd) if _is_shared(hwnd) else _x11._shown_rect(hwnd)


def _frame_boxes(hwnd: int) -> tuple[Rect, tuple[int, int, int, int]] | None:
    found = viewer_boxes(hwnd) if _is_shared(hwnd) else None
    return (found[1], found[0]) if found is not None else (None if _is_shared(hwnd) else _x11._frame_boxes(hwnd))
