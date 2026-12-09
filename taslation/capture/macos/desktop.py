"""The desktop on macOS: the windows, their places, states and order, the displays, the foreground, and a window's
pixels now - the `desktop` service of `taslation.capture` (Windows': `capture.windows`), asked of the window server
through `quartz` (ctypes on CoreGraphics, the Accessibility API and AppKit's screens). The names it gives are
`PROVIDES`, with the window events (`WindowEvents`, `ForegroundNotes`: `capture.macos.events`, woken by the
Accessibility API's notes of the programs, polled where they do not come); any other
name of the service (what is the same on every system - `WindowInfo`, `CaptureError`, the viewers' ranking by title, a
blank frame - and what macOS does not have done by TASlation: the viewer raised for a moment or moved, TASlation's
dialogs kept over it by Windows' own means) is Windows' module's (`__getattr__`), which off Windows does nothing and
reaches nothing of the screen. A minimised viewer is shown again (`unminimise_window`: Show viewer, a viewer chosen
while it is in the Dock) through the Accessibility API, as `give_foreground` gives it the foreground.

What a window is here. A window's number (``hwnd``, as on Windows) is the window server's (a CGWindowID). Tk's ids of
its own widgets (``winfo_id``) are none of them: a function given one answers as for a window that is gone.

* The list: the windows on the screen now at the ordinary level (`quartz.NORMAL_LAYER`: not the Dock, the menu bar,
  menus, panels kept over every program's windows), with a title, not fully transparent, in the window server's order;
  largest first. A minimised window is not on the screen, and macOS does not tell it from one on another Space or of a
  hidden program: none of them is listed (Windows lists a minimised one). A window chosen before and minimised since
  is still known by its number (`window_exists`, `window_minimised`).
* The title: the window server's (kCGWindowName) - a browser's is the title of the tab it shows, with no browser's name
  after it -, given only with the Screen Recording permission, which the person grants in System Settings (Privacy &
  Security): without it other programs' windows have none, the list holds TASlation's own alone, and the desktop names
  the permission (`missing_permissions`; the log says it once, a capture of another program's window raises a
  `CaptureError` that names it). The class: the program's name as the window server gives it ("Google Chrome",
  "Safari"; `capture.windows.BROWSER_CLASSES` holds the browsers'); the process: the window's owner's; its program: the
  file name of its executable (libproc, `osys.macos.program_of`).
* The places, in points (see `capture.macos`): the window's frame on the screen (`window_rect`), title bar included.
  A window's own area is all of it (`client_rect_on_screen`): macOS draws no frame of the system's around a window -
  the title bar is drawn in the window's own pixels, and a browser draws its tabs there -, so the title bar's rows are
  the reading area's to leave out, as on Windows the rows of a title bar a window draws itself.
* The pixels: the window's newest frame (`capture.macos.stream`: ScreenCaptureKit's stream of the window alone, its own
  pixels whatever lies over it), else its picture now (CGWindowListCreateImage of the window alone: its own pixels as
  well) - all of its area at its display's backing scale (`backing_scale`: a frame of a window of 800 x 600 points on a
  Retina display is 1600 x 1200 pixels).
* The displays: CoreGraphics' active displays; a window's is the one that holds most of it, else the nearest. The work
  area is AppKit's visible frame of that display (without the menu bar and the Dock), the display's rectangle where
  AppKit cannot be asked. The DPI: none (`screen_dpi` None) - Tk measures in points on macOS, 72 to the inch at every
  scale, and the backing scale makes its drawing sharp by itself.
* The foreground: the frontmost ordinary window on the screen of the application in front (the Accessibility API's
  focused application, with that permission; else the frontmost ordinary window of any). A window's process and the
  window itself are what `foreground_owner` and `fronted` tell; macOS names no window another is a dialog of, so a
  dialog of the viewer's in front is another window ("other"). The foreground given (`give_foreground`: the viewer's
  window, at a press of the person's on the see-through layer while another program is in front) is the Accessibility
  API's, as a window manager's - the application made the one in front, the window raised over its others -, or,
  without that permission, AppKit's request that the application come to the front.
* The window under the pointer (`window_at_pointer`): the one a click there would reach - a window that lets every
  click through is passed over (AppKit's hit test).
* The order: the windows on the screen above the window, as the window server orders them; a window counts as over
  another while it is at the ordinary level or a level programs' own panels take (`OVER_LAYERS`: floating, modal and
  utility panels - Tk's ``-topmost`` among them) and is not fully transparent - the Dock, the menu bar, menus, the
  screen saver and the cursor lie over nothing, as Windows leaves the taskbar and the click-through windows out, and
  so do the see-through layer's own windows (`LAYER_TITLES`) -; it hides what lies under it (`opaque`) while its
  opacity is full.
* The time of the last input (`last_input`): CoreGraphics' seconds since any input of the session.

Nothing here sends a key or a click, shows or raises a window but the viewer's (`give_foreground`,
`unminimise_window`), moves one, or reads anything
of a window but its place, its state, its title and - for `capture_window`, the viewer's - its pixels; no permission is
ever requested (no dialog shown).
Where the window server cannot be asked (another system, no desktop session) the functions answer as Windows' do off
Windows (no window, nothing in front), or raise the `CaptureError` they raise there."""

from __future__ import annotations

import ctypes
import logging
import os
import time
from typing import Any, Sequence

import numpy as np
from PIL import Image

from ...messages import Message
from ...osys import macos as mac
from .. import windows as _windows
from ..windows import FULL_SCREEN_SLACK, CaptureError, Fronted, Rect, WindowInfo, covers, front_owner, rects_overlap
from . import quartz, stream
from .events import ForegroundNotes, WindowEvents  # noqa: F401 - (the window events, polled: `capture.macos.events`)
from .quartz import best_index, intersection, rect_of  # noqa: F401 - (the places' arithmetic, the same for the stream)

LOG = logging.getLogger(__name__)

# the names of the `desktop` service this module gives on macOS (`taslation.capture` takes them in place of Windows')
PROVIDES = (
    "list_windows", "match_windows", "find_window", "window_exists", "window_title", "window_class", "window_pid",
    "program_name", "window_shown", "window_minimised", "window_maximised", "is_fullscreen", "window_rect",
    "visible_rect", "client_rect_on_screen", "capture_window", "captured_frame", "frame_image", "fresh_frame",
    "capture_screen_rect", "monitor_rect", "work_area", "screen_dpi", "foreground_window", "window_at_pointer",
    "foreground_owner", "fronted", "windows_over", "behind_others", "fully_covered", "covered_by_opaque", "last_input",
    "give_foreground", "unminimise_window", "WindowEvents", "ForegroundNotes",
)
# the titles of the see-through layer's windows (`capture.macos.layer`: the lettering's, and the side panes'), which
# lie over the viewer at a panel's level and count as no window over it (see the module: the order)
LAYER_TITLES = ("TASlation see-through", "TASlation pane")
GIVE_WAIT_S = 0.5  # how long `give_foreground` waits, when it is to, for the window to be the one in front
SHOW_WAIT_S = 1.0  # how long `unminimise_window` waits for the window to be on the screen again (the Dock's animation)
# NSApplicationActivateAllWindows | NSApplicationActivateIgnoringOtherApps (the second ignored since macOS 14)
ACTIVATE_OPTIONS = (1 << 0) | (1 << 1)

# the levels of the windows that count as over another (see the module: the order): the ordinary level up to the
# utility panels' (kCGNormalWindowLevel 0 ... kCGUtilityWindowLevel 19); the Dock's is 20, the menu bar's 24
OVER_LAYERS = range(0, 20)
SCREEN_RECORDING = "Screen Recording"  # the permission as System Settings names it (Privacy & Security)
# two readings of the time since the last input that place it this close (ms) are of the same input: they differ by the
# time between the readings' clocks (`last_input`)
INPUT_SLACK_MS = 25

_said_withheld = [False]  # (the log said once that the titles are withheld)


def __getattr__(name: str) -> Any:
    """Any other name of the `desktop` service: Windows' module's (see the module)."""
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(_windows, name)


# ------------------------------------------------------------------ what needs no window server (each system's tests)
def listed(window: quartz.Window) -> bool:
    """Whether a window of the window server's is one of the list (`list_windows`): on the screen, at the ordinary
    level, not fully transparent, titled, with an area."""
    return (window.onscreen and window.layer == quartz.NORMAL_LAYER and window.alpha > 0 and bool(window.name)
            and window.bounds[2] > 0 and window.bounds[3] > 0)


def counts_over(window: quartz.Window, opaque: bool, own_pid: int | None = None) -> bool:
    """Whether *window*, above another, lies over it (see the module: the order); with *opaque*, whether it hides what
    lies under it too. A window of the see-through layer (this process's, *own_pid*, titled one of `LAYER_TITLES`)
    never does: it lets the viewer show through it, as Windows' click-through layered windows do."""
    if window.pid == (os.getpid() if own_pid is None else own_pid) and window.name in LAYER_TITLES:
        return False
    return (window.layer in OVER_LAYERS and window.alpha > 0 and window.bounds[2] > 0 and window.bounds[3] > 0
            and (not opaque or window.alpha >= 1.0))


def front_window_of(windows: Sequence[quartz.Window], pid: int) -> int:
    """The window in front: of *windows* (on the screen, front to back), the first ordinary one of the process *pid*
    (the application in front) - of any process where *pid* is 0 (not known); 0 for none."""
    for w in windows:
        if w.layer == quartz.NORMAL_LAYER and w.alpha > 0 and w.bounds[2] > 0 and w.bounds[3] > 0 and (
                not pid or w.pid == pid):
            return w.number
    return 0


def program_name(pid: int) -> str:
    """The file name of the program of the process *pid*, lower case (libproc's path of its executable); "" when it
    cannot be told. Only its name is read: what TASlation remembers a viewer app by."""
    if pid <= 0:
        return ""
    found = mac.program_of(pid)
    return os.path.basename(found).lower() if found else ""


# ------------------------------------------------------------------ the window server
def _window(hwnd: int) -> quartz.Window | None:
    """The window *hwnd*, on the screen or not; None for one that is gone, no window's number, or no window server."""
    try:
        number = int(hwnd or 0)
    except (TypeError, ValueError):
        return None
    return quartz.window(number) if number > 0 else None


def _asked() -> None:
    """A `CaptureError` (``viewer.api_failed``) where the window server cannot be asked at all."""
    if not quartz.available():
        raise CaptureError(Message("viewer.api_failed", call="CGWindowListCopyWindowInfo (no window server here)"))


def missing_permissions() -> tuple[str, ...]:
    """The permissions of macOS's Privacy & Security settings the desktop needs and this program lacks, by the names
    System Settings gives them: `SCREEN_RECORDING` (the other programs' windows' titles and pixels). Looked at, never
    requested; () off macOS."""
    return (SCREEN_RECORDING,) if quartz.screen_capture_allowed() is False else ()


def _withheld_said() -> None:
    if not _said_withheld[0]:
        _said_withheld[0] = True
        LOG.warning("the window server withholds the titles and pixels of other programs' windows: TASlation has no "
                    "%s permission (System Settings, Privacy & Security, Screen & System Audio Recording)",
                    SCREEN_RECORDING)


# ------------------------------------------------------------------ the windows
def list_windows(include_own: bool = False) -> list[WindowInfo]:
    """Titled windows of programs on the screen (see the module: the list), largest first, each with its program's
    file name (`program_name`)."""
    _asked()
    found = quartz.window_list(quartz.ON_SCREEN | quartz.NO_DESKTOP)
    if found is None:
        raise CaptureError(Message("viewer.api_failed", call="CGWindowListCopyWindowInfo"))
    if missing_permissions():
        _withheld_said()
    own_pid = os.getpid()
    programs: dict[int, str] = {}
    out: list[WindowInfo] = []
    for w in found:
        if not listed(w) or (not include_own and w.pid == own_pid):
            continue
        rect = rect_of(w.bounds)
        if rect[2] <= rect[0] or rect[3] <= rect[1]:
            continue
        if w.pid not in programs:
            programs[w.pid] = program_name(w.pid)
        out.append(WindowInfo(w.number, w.name or "", w.owner, w.pid, rect, programs[w.pid]))
    out.sort(key=lambda w: w.width * w.height, reverse=True)
    return out


def match_windows(query: str, windows: Sequence[WindowInfo] | None = None) -> list[WindowInfo]:
    """`capture.windows.match_windows` over *windows*, these windows (`list_windows`) where none are given."""
    if windows is None and query.strip():
        windows = list_windows()
    return _windows.match_windows(query, windows if windows is not None else [])


def find_window(query: str, windows: Sequence[WindowInfo] | None = None) -> WindowInfo | None:
    """The one window *query* names (`match_windows`); None when none does, and when several do."""
    found = match_windows(query, windows)
    return found[0] if len(found) == 1 else None


def window_exists(hwnd: int) -> bool:
    return _window(hwnd) is not None


def window_title(hwnd: int) -> str:
    """The title of the window *hwnd* ("" for a window that is gone, or whose title is withheld)."""
    _asked()
    w = _window(hwnd)
    return (w.name or "") if w is not None else ""


def window_class(hwnd: int) -> str:
    """The name of the program of the window *hwnd* as the window server gives it ("" for none)."""
    w = _window(hwnd)
    return w.owner if w is not None else ""


def window_pid(hwnd: int) -> int:
    """The process of the window *hwnd* (0: gone, or no window server)."""
    w = _window(hwnd)
    return w.pid if w is not None else 0


def window_shown(hwnd: int) -> bool:
    """Whether the window *hwnd* exists, is on the screen now and is not fully transparent."""
    w = _window(hwnd)
    return w is not None and w.onscreen and w.alpha > 0


def window_minimised(hwnd: int) -> bool:
    """Whether the window *hwnd* exists and is not on the screen: minimised, on another Space, or its program hidden
    (macOS does not tell them apart; for the viewer each means no frame until it is shown again)."""
    w = _window(hwnd)
    return w is not None and not w.onscreen


def _display_of(w: quartz.Window) -> quartz.Display | None:
    return quartz.display_for(w.bounds, quartz.displays() or [])


def _fills(rect: Rect, area: Rect | None) -> bool:
    return area is not None and (rect[0] - area[0] <= FULL_SCREEN_SLACK and rect[1] - area[1] <= FULL_SCREEN_SLACK
                                 and area[2] - rect[2] <= FULL_SCREEN_SLACK and area[3] - rect[3] <= FULL_SCREEN_SLACK)


def window_maximised(hwnd: int) -> bool:
    """Whether the window *hwnd* is on the screen and fills the work area of its display (macOS's "Fill" and a
    zoomed window as large; macOS keeps no state of it)."""
    w = _window(hwnd)
    return w is not None and w.onscreen and _fills(rect_of(w.bounds), work_area(hwnd))


def is_fullscreen(hwnd: int) -> bool:
    """Whether the window *hwnd* is on the screen and takes in the whole of its display (its own full screen, a Space
    of its own, or a borderless window as large); False when that cannot be told."""
    w = _window(hwnd)
    if w is None or not w.onscreen:
        return False
    return _fills(rect_of(w.bounds), monitor_rect(hwnd))


def window_rect(hwnd: int) -> Rect:
    """A window's rectangle on the screen (points: see the module), its title bar included, without its shadow."""
    _asked()
    w = _window(hwnd)
    if w is None:
        raise CaptureError(Message("viewer.window_api_failed", call="CGWindowListCopyWindowInfo", hwnd=int(hwnd or 0)))
    return rect_of(w.bounds)


def visible_rect(hwnd: int) -> Rect | None:
    """`window_rect` of a window that is on the screen; None for one that is not, or is gone."""
    if not window_shown(hwnd):
        return None
    try:
        return window_rect(hwnd)
    except CaptureError:
        return None


def client_rect_on_screen(hwnd: int) -> tuple[int, int, int, int]:
    """(x, y, width, height) of the window's own area on the screen (points): all of the window (see the module)."""
    left, top, right, bottom = window_rect(hwnd)
    return left, top, right - left, bottom - top


def backing_scale(hwnd: int) -> float:
    """The pixels a point of the window *hwnd*'s pictures holds: its display's backing scale (2 on a Retina display);
    1.0 where it cannot be told."""
    w = _window(hwnd)
    display = _display_of(w) if w is not None else None
    return display.scale if display is not None else 1.0


# ------------------------------------------------------------------ the pixels
def _picture_size(w: quartz.Window) -> tuple[int, int]:
    """The pixels (width, height) a picture of all of the window *w* has: its points at its display's backing scale."""
    display = _display_of(w)
    return quartz.pixels_of(w.bounds[2:], display.scale if display is not None else 1.0)


def _streamed(hwnd: int) -> Image.Image | None:
    """The window's whole area from its newest frame (`stream`), as Windows' `_compositor_frame` has it: a frame of
    another size than the window's pictures have now has one asked anew (`stream.restart`, once for every size, and once
    more for a size it had before once a frame fitted another: `stream.fitted`). None: no frame to be had."""
    frame = stream.latest(hwnd)
    if frame is None:
        return None
    w = _window(hwnd)
    if w is None:
        return None
    size = _picture_size(w)
    box = stream.crop_box(frame.size, (0, 0, *size))
    if box is None and stream.restart(hwnd, size):
        frame = stream.latest(hwnd)
        w = _window(hwnd)
        if frame is None or w is None:
            return None
        size = _picture_size(w)
        box = stream.crop_box(frame.size, (0, 0, *size))
    if box is None:
        return None
    stream.fitted(hwnd, size)
    global _last_frame
    _last_frame = (int(hwnd), frame)
    return frame.image(box)


_last_frame: tuple[int, Any] | None = None  # (the window and the frame the last capture of it was cut from)


def captured_frame(hwnd: int) -> Any:
    """The frame (`stream.Frame`) the last capture of the window *hwnd* (`capture_window`) was cut from; None when that
    capture was not the stream's or was of another window."""
    last = _last_frame
    return last[1] if last is not None and last[0] == int(hwnd) else None


def frame_image(hwnd: int, frame: Any) -> Image.Image | None:
    """The window *hwnd* in *frame*, a frame held by reference (`stream.secure`), as an RGB image - what
    `capture_window` would have given while it was the newest -; None when it is not of the size the window's pictures
    have now (resized since), or the window is gone. Nothing is captured, started or waited for."""
    w = _window(hwnd) if frame is not None else None
    if w is None:
        return None
    box = stream.crop_box(frame.size, (0, 0, *_picture_size(w)))
    return frame.image(box) if box is not None else None


def fresh_frame(hwnd: int, seq: int) -> bool:
    """Whether the stream holds a frame of the window *hwnd* newer than frame *seq* and of the window's present size:
    the window drew it since. Nothing is waited for; a session is started when there is none (it has no frame yet, so
    False)."""
    if _window(hwnd) is None:
        return False
    frame = stream.latest(hwnd, 0.0)
    if frame is None or frame.seq <= seq:
        return False
    w = _window(hwnd)
    return w is not None and stream.crop_box(frame.size, (0, 0, *_picture_size(w))) is not None


def _may_read(w: quartz.Window) -> bool:
    """Whether the window server gives the pixels of the window *w*: TASlation's own always, another program's with
    the Screen Recording permission."""
    return w.pid == os.getpid() or quartz.screen_capture_allowed() is not False


def capture_window(hwnd: int, client_only: bool = True, allow_screen_fallback: bool = True) -> Image.Image:
    """A window's content as an RGB image: all of its area (its own area is all of it, *client_only* or not: see the
    module), from its newest frame (`stream`, however old - a frame comes only when the window draws -, which is what
    it shows now), else its picture now (CGWindowListCreateImage of the window alone), at its display's backing scale -
    its own pixels whatever lies over it either way. (*allow_screen_fallback*: Windows' copy of the screen, which this
    is not.) A `CaptureError` for a window that is gone or not on the screen, and one that names the Screen Recording
    permission where this program lacks it."""
    del client_only, allow_screen_fallback
    global _last_frame
    _last_frame = None
    _asked()
    w = _window(hwnd)
    if w is None:
        raise CaptureError(Message("viewer.gone"))
    if not w.onscreen:
        raise CaptureError(Message("viewer.no_area"))
    if not _may_read(w):
        _withheld_said()
        raise CaptureError(Message("viewer.api_failed",
                                   call=f"CGPreflightScreenCaptureAccess (no {SCREEN_RECORDING} permission)"))
    drawn = _streamed(hwnd)
    if drawn is not None:
        return drawn
    pixels = quartz.window_image(int(hwnd))
    if pixels is None:
        raise CaptureError(Message("viewer.window_api_failed", call="CGWindowListCreateImage", hwnd=int(hwnd)))
    return Image.fromarray(np.ascontiguousarray(pixels[..., 2::-1]))


def capture_screen_rect(x: int, y: int, width: int, height: int) -> Image.Image:
    """Copy a rectangle of the screen (points) as it is shown, every window over it composed, at the backing scale of
    the displays under it; what lies off every display is black."""
    if width <= 0 or height <= 0:
        raise CaptureError(Message("viewer.empty_rect"))
    _asked()
    pixels = quartz.screen_image(x, y, width, height)
    if pixels is None:
        raise CaptureError(Message("viewer.api_failed", call="CGWindowListCreateImage(screen)"))
    return Image.fromarray(np.ascontiguousarray(pixels[..., 2::-1]))


# ------------------------------------------------------------------ the displays
def monitor_rect(hwnd: int) -> Rect | None:
    """The whole rectangle (points) of the display that holds most of the window *hwnd*, or the one nearest to it;
    None when it cannot be had."""
    w = _window(hwnd)
    display = _display_of(w) if w is not None else None
    return rect_of(display.rect) if display is not None else None


def work_area(hwnd: int) -> Rect | None:
    """The rectangle of the display of the window *hwnd* (`monitor_rect`) without the menu bar and the Dock (AppKit's
    visible frame; the display's whole rectangle where AppKit cannot be asked); None when it cannot be had."""
    w = _window(hwnd)
    display = _display_of(w) if w is not None else None
    if display is None:
        return None
    whole = rect_of(display.rect)
    seen = (quartz.visible_frames() or {}).get(display.number)
    return (intersection(whole, rect_of(seen)) or whole) if seen is not None else whole


def screen_dpi() -> int | None:
    """None: Tk measures in points on macOS (see the module), so the windows keep Tk's own measure."""
    return None


# ------------------------------------------------------------------ the foreground
def foreground_window() -> int:
    """The window in front (see the module: the foreground; 0: none, or no window server)."""
    found = quartz.window_list(quartz.ON_SCREEN | quartz.NO_DESKTOP)
    if not found:
        return 0
    return front_window_of(found, quartz.front_pid())


def window_at_pointer() -> int:
    """The window under the mouse pointer that a click there would reach (0: none, or no window server)."""
    at = quartz.pointer()
    if at is None:
        return 0
    hit = quartz.window_number_at(*at)
    if hit is not None:
        return max(0, hit)
    for w in quartz.window_list(quartz.ON_SCREEN | quartz.NO_DESKTOP) or []:  # (no AppKit: the frontmost there)
        x, y, width, height = w.bounds
        if w.alpha > 0 and x <= at[0] < x + width and y <= at[1] < y + height:
            return w.number
    return 0


def front_facts(hwnd: int) -> tuple[int, tuple[int, ...]]:
    """(its process, its top-level windows: itself alone - macOS names no window another is a dialog of) of the window
    *hwnd*; (0, ()) for none, or no window server."""
    w = _window(hwnd)
    return (w.pid, (w.number,)) if w is not None else (0, ())


def foreground_owner(hwnd: int, viewer: int, own_pid: int | None = None) -> str:
    """`front_owner` of the window *hwnd* (the one in front) for the viewer's window *viewer* (`front_facts`)."""
    if not hwnd:
        return "other"
    pid, tops = front_facts(hwnd)
    if not tops:
        return "other"
    return front_owner(pid, tops, os.getpid() if own_pid is None else own_pid, int(viewer or 0))


def _activate(pid: int) -> bool:
    """The application of the process *pid* asked to come to the front with all of its windows (AppKit's
    ``NSRunningApplication activateWithOptions:``), where the Accessibility API cannot be used; whether it was asked.
    (Since macOS 14 a program that is not itself in front may be refused: the system decides.)"""
    runtime = mac.objc_runtime()
    if mac.framework("AppKit") is None or runtime is None or pid <= 0:
        return False
    pool = runtime.objc_autoreleasePoolPush()
    try:
        app = mac.send(ctypes.c_void_p, ctypes.c_int32)(mac.objc_class("NSRunningApplication"),
                                                       mac.selector("runningApplicationWithProcessIdentifier:"), pid)
        if not app:
            return False
        return bool(mac.send(ctypes.c_bool, ctypes.c_ulong)(app, mac.selector("activateWithOptions:"),
                                                           ACTIVATE_OPTIONS))
    finally:
        runtime.objc_autoreleasePoolPop(pool)


def give_foreground(hwnd: int, wait: bool = True) -> bool:
    """The window *hwnd* (the viewer's, at a press of the person's on the see-through layer while another program was
    in front) made the window in front: its application the one in front and the window raised over its others,
    through the Accessibility API (`quartz.bring_to_front`, as a window manager does: no key, no click), else its
    application asked to come to the front (`_activate`). With *wait*, whether it is in front within GIVE_WAIT_S;
    without, whether it was asked for. False for a window that is gone or not on the screen (minimised: left so)."""
    w = _window(hwnd)
    if w is None or not w.onscreen:
        return False
    if foreground_window() == w.number:
        return True
    asked = quartz.bring_to_front(w.pid, w.bounds) or _activate(w.pid)
    if not wait:
        return bool(asked)
    end = time.monotonic() + GIVE_WAIT_S
    while time.monotonic() < end:
        if foreground_window() == w.number:
            return True
        time.sleep(0.02)
    return foreground_window() == w.number


def unminimise_window(hwnd: int, below: int | None = None) -> bool:
    """Windows' `unminimise_window` on macOS: the window *hwnd* that is not on the screen - minimised into the Dock,
    or its application hidden - shown again as it was (`quartz.show_again`, the Accessibility API: unhidden, taken out
    of the Dock, raised over the other windows without the keys - the application is not made the one in front, so
    the keys stay where they were). *below* (TASlation's window, which Windows puts it directly under) is not asked
    for: macOS has no request that puts one program's window under another's, and TASlation's see-through layer lies
    at a panel's level, over any ordinary window. Whether it is on the screen again within SHOW_WAIT_S (the Dock's
    animation); False without the Accessibility permission, for a window that is gone or on the screen already, and
    for one on another Space of the desktop (left there)."""
    del below
    w = _window(hwnd)
    if w is None or w.onscreen:
        return False
    if not quartz.show_again(w.pid, w.bounds, w.name or ""):
        return False
    end = time.monotonic() + SHOW_WAIT_S
    while time.monotonic() < end:
        if window_shown(w.number):
            return True
        time.sleep(0.02)
    return window_shown(w.number)


def fronted(hwnd: int, own_pid: int | None = None) -> Fronted:
    """The window *hwnd* that came to the front now, as `capture.windows.ForegroundNotes` notes it (its program's name
    for a window of this process only)."""
    at = time.monotonic()
    w = _window(hwnd)
    if w is None:
        return Fronted(at, int(hwnd or 0), 0, 0, 0, "")
    me = os.getpid() if own_pid is None else own_pid
    return Fronted(at, w.number, w.pid, w.number, w.number, w.owner if w.pid == me else "")


_last_input = [0]  # `last_input`'s last answer


def last_input() -> int:
    """When the last input came (a key, a button, the wheel, a move of the pointer: any), in ms of this process's
    monotonic clock - from CoreGraphics' seconds since it came -, only to tell that some came, as Windows' ticks; 0
    where it cannot be read. A reading within INPUT_SLACK_MS of the last answer gives that answer again."""
    idle = quartz.idle_seconds()
    if idle is None:
        return 0
    at = max(1, int(time.monotonic() * 1000) - int(idle * 1000))
    if abs(at - _last_input[0]) <= INPUT_SLACK_MS:
        return _last_input[0]
    _last_input[0] = at
    return at


# ------------------------------------------------------------------ the order of the windows
def _over(hwnd: int, opaque: bool) -> list[Rect]:
    """The rectangles of the windows over the window *hwnd* (see the module: the order), the nearest first."""
    w = _window(hwnd)
    if w is None or not w.onscreen:
        return []
    above = quartz.window_list(quartz.ABOVE | quartz.NO_DESKTOP, w.number) or []
    return [rect_of(o.bounds) for o in reversed(above) if o.number != w.number and counts_over(o, opaque)]


def windows_over(hwnd: int, opaque: bool = False) -> list[Rect]:
    """The rectangles of the windows above the window *hwnd* that a copy of the screen would show (see the module: the
    order), the nearest first; with *opaque* only those that hide what lies under them. [] for a window that is gone or
    not on the screen, or no window server."""
    return _over(hwnd, opaque)


def _covered(hwnd: int, opaque: bool) -> bool:
    w = _window(hwnd)
    if w is None:
        return False
    rect = rect_of(w.bounds)
    return any(rects_overlap(rect, r) for r in _over(hwnd, opaque))


def behind_others(hwnd: int) -> bool:
    """Whether another window lies over the area of the window *hwnd* (`windows_over`)."""
    return _covered(hwnd, opaque=False)


def covered_by_opaque(hwnd: int) -> bool:
    """Whether a window that hides what lies under it lies over any of the area of *hwnd*."""
    return _covered(hwnd, opaque=True)


def fully_covered(hwnd: int, opaque: bool = False) -> bool:
    """Whether the windows above *hwnd* (`windows_over`) hide every point of its area that lies on its display. False
    for a window that is gone or not on the screen, or no window server."""
    w = _window(hwnd)
    if w is None or not w.onscreen:
        return False
    display = _display_of(w)
    rect = rect_of(w.bounds)
    seen = intersection(rect, rect_of(display.rect)) if display is not None else rect
    if seen is None:
        return False
    return covers(_over(hwnd, opaque), seen)
