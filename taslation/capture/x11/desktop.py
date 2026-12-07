"""The desktop on X11: the windows, their places, states and order, the monitors, the foreground, and a window's
pixels now - the `desktop` service of `taslation.capture` (Windows': `capture.windows`), asked of the X server
through `xlib`'s one shared connection. The names it gives are `PROVIDES`; any other name of the service (what is
the same on every system - `WindowInfo`, `CaptureError`, the viewers' ranking by title, a blank frame - and what X11
does not have yet: moving, raising, unminimising a window, the window events) is Windows' module's (`__getattr__`),
which off Windows does nothing and reaches nothing of the screen.

What a window is here. A window's number (``hwnd``, as on Windows) is an X window id. The windows of the list
(`list_windows`) are the window manager's clients (`_NET_CLIENT_LIST_STACKING`): a program's top-level window, the
one with WM_STATE - for a Tk window its wrapper, which Tk's ``wm frame`` gives where there is no window manager that
puts a frame around it. A function given another window of the same program's - the frame the window manager put
around it, a Tk widget's own (``winfo_id``) - answers for the top-level window it belongs to where Windows does
(the title, the class, the process, the state; `window_rect`: the frame's), and for itself where Windows does
(`client_rect_on_screen`, `capture_window`).

* The list: the clients in the window manager's stacking order, without docks, panels, menus, tooltips, splash
  screens, utility windows and the like (`_NET_WM_WINDOW_TYPE`), windows left off the taskbar
  (`_NET_WM_STATE_SKIP_TASKBAR`, Windows' tool windows) and windows on another desktop (`_NET_WM_DESKTOP`, Windows'
  cloaked ones); a minimised window stays in it, as on Windows. Without a window manager the top-level windows that
  are mapped. Largest first.
* The title: `_NET_WM_NAME` (UTF-8), else WM_NAME; the class: WM_CLASS's second string ("Google-chrome",
  "firefox"); the process: as the X server knows the client (X-Resource, a client on this computer), else
  `_NET_WM_PID` where WM_CLIENT_MACHINE is this computer (Tk sets no `_NET_WM_PID`); its program: the file name of
  /proc/<pid>/exe.
* The places: the frame's rectangle on the screen (`window_rect`) and the window's own (`client_rect_on_screen`), each
  without the shadow a program that draws its own frame lays around it (`_GTK_FRAME_EXTENTS`). A window draws no
  title bar of its own inside its area here (`caption_rows`: 0).
* The order: the top-level windows of the root, bottom to top, as the X server stacks them (`windows_over`): a window
  counts as over another while it is mapped, takes input somewhere (a compositing manager's overlay and TASlation's
  layer take none: Windows' click-through) and is not an input-only window; it hides what lies under it
  (`opaque`) unless it is a 32-bit (ARGB) window or has `_NET_WM_WINDOW_OPACITY` below full.
* The pixels: the window's newest frame (`capture.x11.stream`: its own pixels as it last drew them, from Composite,
  whatever lies over it - what Windows.Graphics.Capture gives on Windows), cut to its own area; for a window with its
  frame, or where the stream gives none, Composite's `XCompositeNameWindowPixmap` of the window redirected for it
  (automatic redirection: the server shows the window as ever and keeps its own pixels), the last few windows kept
  redirected (`xlib.Connection.redirect`); without Composite, the window's own XGetImage while nothing lies over it.
* The monitors: RandR's (1.5), else the whole screen; a window's is the one that holds most of it, else the nearest.
  The work area is the monitor's part of `_NET_WORKAREA` of the current desktop.
* The DPI: one for the whole screen, every monitor alike, as the desktop's settings set it for the programs' text
  and drawing - the X resource ``Xft.dpi`` in the root window's RESOURCE_MANAGER (`screen_dpi`: 96 at 100 %, 192 at
  200 %), which the browsers and the toolkits draw by; none where the desktop sets none (they draw at 96 then).
* The foreground: `_NET_ACTIVE_WINDOW`; given to a window by asking the window manager for it as a pager does
  (`_NET_ACTIVE_WINDOW`, source 2: a request the person made), no key pressed.

Nothing here sends a key or a click, moves or resizes a window, or reads anything of a window but its properties,
its place and - for `capture_window`, the viewer's - its pixels. Where there is no X server to reach the functions
answer as Windows' do off Windows (no window, nothing in front), or raise the `CaptureError` they raise there."""

from __future__ import annotations

import os
import socket
import time
from typing import Any, Sequence

import numpy as np
from PIL import Image

from ...messages import Message
from .. import windows as _windows
from ..windows import FULL_SCREEN_SLACK, CaptureError, Fronted, Rect, WindowInfo, covers, front_owner, rects_overlap
from . import stream, xlib

# the names of the `desktop` service this module gives on X11 (`taslation.capture` takes them in place of Windows')
PROVIDES = (
    "list_windows", "match_windows", "find_window", "window_exists", "window_title", "window_class", "window_pid",
    "program_name", "window_shown", "window_minimised", "window_maximised", "is_fullscreen", "window_rect",
    "visible_rect", "client_rect_on_screen", "capture_window", "captured_frame", "frame_image", "fresh_frame",
    "capture_screen_rect", "monitor_rect", "work_area", "screen_dpi", "foreground_window", "window_at_pointer",
    "foreground_owner", "fronted", "give_foreground", "windows_over", "behind_others", "fully_covered",
    "covered_by_opaque",
)

# window types that are no program's window to read in (EWMH's _NET_WM_WINDOW_TYPE_...): Windows' tool windows and
# the shell's own; NORMAL and DIALOG are listed, as is a window of no type
NOT_LISTED_TYPES = frozenset({"DESKTOP", "DOCK", "TOOLBAR", "MENU", "UTILITY", "SPLASH", "DROPDOWN_MENU", "POPUP_MENU",
                              "TOOLTIP", "NOTIFICATION", "COMBO", "DND"})
ALL_DESKTOPS = 0xFFFFFFFF  # _NET_WM_DESKTOP of a window shown on every desktop
FULL_OPACITY = 0xFFFFFFFF  # _NET_WM_WINDOW_OPACITY of an opaque window
MAX_DEPTH = 32  # a walk up or down the tree of windows ends at this many steps
REDIRECTED_KEPT = 4  # windows kept redirected for their pixels (`xlib.Connection.redirect`)
ACTIVATE_WAIT_S = 0.2  # how long `give_foreground` waits for the window manager to give the window the foreground
ACTIVATE_STEP_S = 0.01
SOURCE_PAGER = 2  # _NET_ACTIVE_WINDOW's source indication: a pager's, a request the person made
XFT_DPI = "Xft.dpi"  # the X resource of the DPI the desktop's settings give the programs' text and drawing
DPI_BOUNDS = (48, 480)  # an Xft.dpi outside these (half and five times 96) is taken for no setting at all
DPI_KEPT_S = 1.0  # `screen_dpi` reads the root's resources again once its last answer is this old


def __getattr__(name: str) -> Any:
    """Any other name of the `desktop` service: Windows' module's (see the module)."""
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(_windows, name)


# ------------------------------------------------------------------ what needs no X server (each system's tests)
def class_name_of(wm_class: str | None) -> str:
    """The class of a window from its WM_CLASS ("instance\\0Class\\0"): the second string, the program's class
    ("Google-chrome"); the first where there is one alone; "" for none."""
    parts = [p for p in (wm_class or "").split("\0") if p]
    return parts[1] if len(parts) > 1 else parts[0] if parts else ""


def title_of(text: str | None) -> str:
    """A title as a window property holds it: up to its first NUL (a title is one string)."""
    return (text or "").split("\0", 1)[0]


def without_extents(box: tuple[int, int, int, int], extents: Sequence[int] | None) -> tuple[int, int, int, int]:
    """*box* (x, y, width, height) without *extents* (`_GTK_FRAME_EXTENTS`: left, right, top, bottom - the shadow a
    program that draws its own frame lays around its window); *box* as it is for none, or for extents that would
    leave nothing of it."""
    if not extents or len(extents) < 4:
        return box
    left, right, top, bottom = (max(0, int(e)) for e in extents[:4])
    x, y, width, height = box
    if left + right >= width or top + bottom >= height:
        return box
    return x + left, y + top, width - left - right, height - top - bottom


def intersection(a: Rect, b: Rect) -> Rect | None:
    """The part two rectangles (left, top, right, bottom) share; None where they share no pixel."""
    left, top, right, bottom = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return (left, top, right, bottom) if right > left and bottom > top else None


def best_monitor(rect: Rect, monitors: Sequence[Rect]) -> Rect | None:
    """The monitor that holds most of *rect*; where none holds any of it the nearest (Windows'
    MONITOR_DEFAULTTONEAREST); None for no monitor."""
    best, most = None, 0
    for m in monitors:
        shared = intersection(rect, m)
        area = (shared[2] - shared[0]) * (shared[3] - shared[1]) if shared else 0
        if area > most:
            best, most = m, area
    if best is not None:
        return best

    def gap(m: Rect) -> int:
        dx = max(m[0] - rect[2], rect[0] - m[2], 0)
        dy = max(m[1] - rect[3], rect[1] - m[3], 0)
        return dx * dx + dy * dy

    return min(monitors, key=gap, default=None)


def xft_dpi(resources: str | None) -> int | None:
    """The DPI the X resources *resources* set (the root window's RESOURCE_MANAGER, one "name:<tab>value" a line, as
    ``xrdb -query`` lists them): ``Xft.dpi``'s value to whole dots - GNOME at 200 % sets 192, KDE at 125 % 120 -;
    None where it is not set, or is no number within `DPI_BOUNDS`. A resource's name is matched whole: "Xft.dpi"
    alone, never a pattern of the X resources' own ("*dpi"), which no desktop sets for this."""
    for line in (resources or "").splitlines():
        name, colon, value = line.partition(":")
        if not colon or name.strip() != XFT_DPI:
            continue
        try:
            dpi = round(float(value.strip()))
        except (OverflowError, ValueError):  # (also "nan": its round is a ValueError)
            return None
        return dpi if DPI_BOUNDS[0] <= dpi <= DPI_BOUNDS[1] else None
    return None


def listed(kinds: Sequence[str], states: Sequence[str], desktop: int | None, current: int | None) -> bool:
    """Whether a client window is one of the list (`list_windows`), from its window types *kinds* and states
    *states* (EWMH's names without their prefix: "NORMAL", "SKIP_TASKBAR"), the desktop it is on (*desktop*; None:
    not said) and the current one (*current*; None: not said)."""
    if any(kind in NOT_LISTED_TYPES for kind in kinds) or "SKIP_TASKBAR" in states:
        return False
    return desktop is None or current is None or desktop in (current, ALL_DESKTOPS)


def program_name(pid: int) -> str:
    """The file name of the program of the process *pid*, lower case (/proc/<pid>/exe; its command name where that
    link cannot be read, a process of another user); "" when it cannot be told. Only its name is read: what TASlation
    remembers a viewer app by."""
    if pid <= 0:
        return ""
    try:
        return os.path.basename(os.readlink(f"/proc/{pid}/exe")).removesuffix(" (deleted)").lower()
    except OSError:
        pass
    try:
        with open(f"/proc/{pid}/comm", encoding="utf-8", errors="replace") as f:
            return f.read().strip().lower()
    except OSError:
        return ""


# ------------------------------------------------------------------ the X server
def _conn() -> xlib.Connection:
    """The shared connection; a `CaptureError` (``viewer.api_failed``) where there is no X server to reach."""
    try:
        return xlib.shared()
    except xlib.XUnavailable as e:
        raise CaptureError(Message("viewer.api_failed", call=f"XOpenDisplay ({e})")) from None


def _reachable() -> xlib.Connection | None:
    try:
        return xlib.shared()
    except xlib.XUnavailable:
        return None


def _names(c: xlib.Connection, window: int, prop: str, prefix: str) -> list[str]:
    """The atoms of a property (window types, states) by their names without *prefix*."""
    atoms = c.cardinals(window, prop) or []
    return [name[len(prefix):] if name.startswith(prefix) else name for name in map(c.atom_name, atoms)]


def _parent(c: xlib.Connection, window: int) -> int:
    found = c.tree(window)
    return found[0] if found else 0


def _top(c: xlib.Connection, window: int) -> int:
    """The top-level window *window* belongs to: its ancestor (or itself) whose parent is the root - the frame the
    window manager put around it, or the window itself where there is none; 0 for no window."""
    for _ in range(MAX_DEPTH):
        parent = _parent(c, window)
        if not parent:
            return 0
        if parent == c.root:
            return window
        window = parent
    return window


def _has_state(c: xlib.Connection, window: int) -> bool:
    return c.prop(window, "WM_STATE") is not None


def _client(c: xlib.Connection, window: int) -> int:
    """The program's top-level window *window* belongs to (the one with WM_STATE: what the list names): itself, an
    ancestor (for a widget's window), or the one inside a frame of the window manager's (for the frame); else the
    top-level window itself (no window manager); 0 for no window."""
    at = window
    for _ in range(MAX_DEPTH):
        if not at or at == c.root:
            break
        if _has_state(c, at):
            return at
        at = _parent(c, at)
    top = _top(c, window)
    if not top:
        return 0
    level = [top]
    for _ in range(4):  # (a frame holds its client a level or two down)
        nxt = []
        for w in level:
            found = c.tree(w)
            for child in reversed(found[1] if found else []):
                if _has_state(c, child):
                    return child
                nxt.append(child)
        level = nxt[:64]
    return top


def _owner_root(c: xlib.Connection, client: int) -> int:
    """The window *client* is a dialog or popup of, followed to the end (WM_TRANSIENT_FOR: Windows' GA_ROOTOWNER);
    *client* itself where it is no one's."""
    seen = {client}
    at = client
    for _ in range(MAX_DEPTH):
        owner = (c.cardinals(at, "WM_TRANSIENT_FOR") or [0])[0]
        if not owner or owner in seen or owner == c.root:
            break
        seen.add(owner)
        at = _client(c, owner) or owner
    return at


def _pid(c: xlib.Connection, client: int) -> int:
    pid = c.client_pid(client)
    if pid:
        return pid
    machine = title_of(c.text(client, "WM_CLIENT_MACHINE"))
    if machine and machine != _host():
        return 0  # (a program on another computer, shown here: its process number is not one of this one's)
    return (c.cardinals(client, "_NET_WM_PID") or [0])[0]


def _host() -> str:
    """This computer's name as a program sets it in WM_CLIENT_MACHINE (gethostname, as Xlib and Tk take it), asked of
    the system itself: `platform.node` may start a program to learn it (tests/test_no_console.py)."""
    try:
        return socket.gethostname()
    except OSError:
        return ""


def _title(c: xlib.Connection, client: int) -> str:
    found = c.text(client, "_NET_WM_NAME")
    return title_of(found if found is not None else c.text(client, "WM_NAME"))


def _extents(c: xlib.Connection, window: int) -> list[int] | None:
    return c.cardinals(window, "_GTK_FRAME_EXTENTS")


def _frame_rect(c: xlib.Connection, window: int) -> Rect | None:
    """`window_rect` on the connection (None for no window)."""
    top = _top(c, window)
    geometry = c.geometry(top) if top else None
    if geometry is None:
        return None
    x, y, width, height, border, _depth = geometry
    client = _client(c, window)
    x, y, width, height = without_extents((x, y, width + 2 * border, height + 2 * border),
                                          _extents(c, client) if client else None)
    return x, y, x + width, y + height


def _own_box(c: xlib.Connection, window: int) -> tuple[int, int, int, int] | None:
    """(x, y, width, height) on the screen of *window*'s own area, without a drawn shadow; None for no window."""
    at = c.on_root(window)
    geometry = c.geometry(window) if at is not None else None
    if at is None or geometry is None:
        return None
    return without_extents((at[0], at[1], geometry[2], geometry[3]), _extents(c, window))


def _states(c: xlib.Connection, client: int) -> list[str]:
    return _names(c, client, "_NET_WM_STATE", "_NET_WM_STATE_")


def _minimised(c: xlib.Connection, client: int) -> bool:
    state = c.cardinals(client, "WM_STATE")
    return bool(state and state[0] == xlib.ICONIC_STATE) or "HIDDEN" in _states(c, client)


def _viewable(c: xlib.Connection, window: int) -> bool:
    attrs = c.attributes(window)
    return attrs is not None and attrs.map_state == xlib.IS_VIEWABLE


def _clients(c: xlib.Connection) -> list[int]:
    """The window manager's clients bottom to top; without a window manager the mapped top-level windows."""
    for prop in ("_NET_CLIENT_LIST_STACKING", "_NET_CLIENT_LIST"):
        found = c.cardinals(c.root, prop)
        if found is not None:
            return found
    found_tree = c.tree(c.root)
    tops = found_tree[1] if found_tree else []
    clients = []
    for top in tops:
        attrs = c.attributes(top)
        if attrs is not None and attrs.map_state == xlib.IS_VIEWABLE and not attrs.override_redirect:
            clients.append(_client(c, top))
    return [w for w in clients if w]


# ------------------------------------------------------------------ the windows
def list_windows(include_own: bool = False) -> list[WindowInfo]:
    """Titled top-level windows of programs (see the module: the list), largest first, each with its program's file
    name (`program_name`)."""
    c = _conn()
    found: list[WindowInfo] = []
    own_pid = os.getpid()
    programs: dict[int, str] = {}
    with c.use():
        desktop = c.cardinals(c.root, "_NET_CURRENT_DESKTOP")
        current = desktop[0] if desktop else None
        for client in _clients(c):
            try:
                title = _title(c, client)
                if not title:
                    continue
                on = c.cardinals(client, "_NET_WM_DESKTOP")
                if not listed(_names(c, client, "_NET_WM_WINDOW_TYPE", "_NET_WM_WINDOW_TYPE_"), _states(c, client),
                              on[0] if on else None, current):
                    continue
                pid = _pid(c, client)
                if not include_own and pid == own_pid:
                    continue
                rect = _frame_rect(c, client)
                if rect is None or rect[2] <= rect[0] or rect[3] <= rect[1]:
                    continue
                if pid not in programs:
                    programs[pid] = program_name(pid)
                found.append(WindowInfo(client, title, class_name_of(c.text(client, "WM_CLASS")), pid, rect,
                                        programs[pid]))
            except (OSError, ValueError):  # (a window gone during the walk)
                continue
    found.sort(key=lambda w: w.width * w.height, reverse=True)
    return found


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
    c = _reachable()
    if c is None or not hwnd:
        return False
    with c.use():
        return c.attributes(hwnd) is not None


def window_title(hwnd: int) -> str:
    """The title of the program's window *hwnd* belongs to ("" for a window that is gone)."""
    c = _conn()
    with c.use():
        client = _client(c, hwnd) if hwnd else 0
        return _title(c, client) if client else ""


def window_class(hwnd: int) -> str:
    """The class of the program's window *hwnd* belongs to (WM_CLASS's second string; "" for none, or no X)."""
    c = _reachable()
    if c is None or not hwnd:
        return ""
    with c.use():
        client = _client(c, hwnd)
        return class_name_of(c.text(client, "WM_CLASS")) if client else ""


def window_pid(hwnd: int) -> int:
    """The process of the program's window *hwnd* belongs to (0: gone, another computer's, or no X)."""
    c = _reachable()
    if c is None or not hwnd:
        return 0
    with c.use():
        client = _client(c, hwnd)
        return _pid(c, client) if client else 0


def window_shown(hwnd: int) -> bool:
    """Whether the window *hwnd* exists, is mapped with all its ancestors, and its program's window is not minimised."""
    c = _reachable()
    if c is None or not hwnd:
        return False
    with c.use():
        if not _viewable(c, hwnd):
            return False
        client = _client(c, hwnd)
        return bool(client) and not _minimised(c, client)


def window_minimised(hwnd: int) -> bool:
    """Whether the window *hwnd* exists and its program's window is minimised (WM_STATE iconic, or EWMH's hidden)."""
    c = _reachable()
    if c is None or not hwnd:
        return False
    with c.use():
        client = _client(c, hwnd)
        return bool(client) and _minimised(c, client)


def window_maximised(hwnd: int) -> bool:
    """Whether the window *hwnd* exists and its program's window is maximised (both ways: EWMH's state)."""
    c = _reachable()
    if c is None or not hwnd:
        return False
    with c.use():
        client = _client(c, hwnd)
        states = _states(c, client) if client else []
        return "MAXIMIZED_VERT" in states and "MAXIMIZED_HORZ" in states


def window_rect(hwnd: int) -> Rect:
    """A window's rectangle on the screen, frame included (the frame the window manager put around it), without a
    shadow its program draws (`_GTK_FRAME_EXTENTS`); for a widget's window, that of the top-level window it belongs
    to."""
    c = _conn()
    with c.use():
        rect = _frame_rect(c, hwnd) if hwnd else None
    if rect is None:
        raise CaptureError(Message("viewer.window_api_failed", call="XGetGeometry", hwnd=int(hwnd)))
    return rect


def visible_rect(hwnd: int) -> Rect | None:
    """`window_rect` of a window that is on the screen; None for one that is hidden, minimised or gone."""
    if not window_shown(hwnd):
        return None
    try:
        return window_rect(hwnd)
    except CaptureError:
        return None


def client_rect_on_screen(hwnd: int) -> tuple[int, int, int, int]:
    """(x, y, width, height) of the window's own area in screen pixels (the client area: inside the window manager's
    frame), without a shadow its program draws."""
    c = _conn()
    with c.use():
        box = _own_box(c, hwnd) if hwnd else None
    if box is None:
        raise CaptureError(Message("viewer.window_api_failed", call="XTranslateCoordinates", hwnd=int(hwnd)))
    return box


# ------------------------------------------------------------------ the pixels
def _bounds(c: xlib.Connection, hwnd: int) -> tuple[Rect, tuple[int, int, int, int]] | None:
    """What a frame of the window *hwnd* shows (`stream`: all of its pixmap, its border included) as a rectangle on
    the screen, and its own area there without a drawn shadow (`_own_box`: x, y, width, height); None for no
    window."""
    at = c.on_root(hwnd)
    geometry = c.geometry(hwnd) if at is not None else None
    if at is None or geometry is None:
        return None
    _x, _y, width, height, border, _depth = geometry
    bounds = (at[0] - border, at[1] - border, at[0] + width + border, at[1] + height + border)
    return bounds, without_extents((at[0], at[1], width, height), _extents(c, hwnd))


def _size(bounds: Rect) -> tuple[int, int]:
    return bounds[2] - bounds[0], bounds[3] - bounds[1]


def _streamed(c: xlib.Connection, hwnd: int) -> Image.Image | None:
    """The window's own area from its newest frame (`stream`), as Windows' `_compositor_frame` has it: a frame of
    another size than the window's has one taken anew (`stream.restart`, once for every size, and once more for a
    size it had before once a frame fitted another: `stream.fitted`). None: no frame to be had. Called without the
    lock: the stream's thread takes it to make the frame waited for."""
    frame = stream.latest(hwnd)
    if frame is None:
        return None
    with c.use():
        placed = _bounds(c, hwnd)
    if placed is None:
        return None
    box = stream.crop_box(frame.size, *placed)
    if box is None and stream.restart(hwnd, _size(placed[0])):
        frame = stream.latest(hwnd)
        with c.use():
            placed = _bounds(c, hwnd)
        if frame is None or placed is None:
            return None
        box = stream.crop_box(frame.size, *placed)
    if box is None:
        return None
    stream.fitted(hwnd, _size(placed[0]))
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
    """The own area of the window *hwnd* in *frame*, a frame held by reference (`stream.secure`), as an RGB image -
    what `capture_window` would have given while it was the newest -; None when it is not of the window's size now
    (resized since), or the window is gone. Nothing is captured, started or waited for."""
    c = _reachable()
    if c is None or frame is None or not hwnd:
        return None
    with c.use():
        placed = _bounds(c, hwnd)
    box = stream.crop_box(frame.size, *placed) if placed is not None else None
    return frame.image(box) if box is not None else None


def fresh_frame(hwnd: int, seq: int) -> bool:
    """Whether the stream holds a frame of the window *hwnd* newer than frame *seq* and of the window's present size:
    the window drew it since. Nothing is waited for; a session is started when there is none (it has no frame yet, so
    False)."""
    c = _reachable()
    if c is None or not hwnd:
        return False
    frame = stream.latest(hwnd, 0.0)
    if frame is None or frame.seq <= seq:
        return False
    with c.use():
        placed = _bounds(c, hwnd)
    return placed is not None and stream.crop_box(frame.size, placed[0]) is not None


def capture_window(hwnd: int, client_only: bool = True, allow_screen_fallback: bool = True) -> Image.Image:
    """A window's content as an RGB image: its own area by default (*client_only*: from its newest frame, `stream`,
    however old - a frame comes only when the window draws -, which is what it shows now), else its top-level
    window's with the window manager's frame - each without a drawn shadow - from its own pixels (Composite: whatever
    lies over it); without Composite the window's XGetImage, while nothing lies over it. (*allow_screen_fallback*:
    Windows' copy of the screen, which this is not: the window's own pixels are read either way.)"""
    del allow_screen_fallback
    global _last_frame
    _last_frame = None
    c = _conn()
    with c.use():
        attrs = c.attributes(hwnd) if hwnd else None
        if attrs is None:
            raise CaptureError(Message("viewer.gone"))
        if attrs.map_state != xlib.IS_VIEWABLE:
            raise CaptureError(Message("viewer.no_area"))
    if client_only:
        drawn = _streamed(c, hwnd)
        if drawn is not None:
            return drawn
    with c.use():
        attrs = c.attributes(hwnd)
        if attrs is None:
            raise CaptureError(Message("viewer.gone"))
        target = hwnd if client_only else _top(c, hwnd)
        geometry = c.geometry(target) if target else None
        if geometry is None:
            raise CaptureError(Message("viewer.gone"))
        _x, _y, width, height, border, _depth = geometry
        client = hwnd if client_only else _client(c, hwnd)
        box = without_extents((border, border, width, height), _extents(c, client) if client else None)
        if box[2] <= 0 or box[3] <= 0:
            raise CaptureError(Message("viewer.no_area"))
        target_attrs = attrs if target == hwnd else c.attributes(target)
        masks = c.masks(target_attrs) if target_attrs is not None else xlib.TRUE_COLOUR_MASKS
        pixels = _own_pixels(c, target, box, masks)
        if pixels is None and not _covered(c, hwnd, opaque=False):
            pixels = c.image(target, (box[0] - border, box[1] - border, box[2], box[3]), masks)
    if pixels is None:
        raise CaptureError(Message("viewer.window_api_failed", call="XGetImage", hwnd=int(hwnd)))
    return Image.fromarray(pixels)


def _own_pixels(c: xlib.Connection, window: int, box: tuple[int, int, int, int],
                masks: tuple[int, int, int]) -> np.ndarray | None:
    """The window's pixels from Composite (its pixmap holds its border: *box* is counted from the border's corner);
    a window that was counted redirected under a number now another's is redirected anew, once."""
    for _ in range(2):
        if not c.redirect(window, REDIRECTED_KEPT):
            return None
        pixels = c.window_pixels(window, box, masks)
        if pixels is not None or not c.forget(window):
            return pixels
    return None


def capture_screen_rect(x: int, y: int, width: int, height: int) -> Image.Image:
    """Copy a rectangle of the screen as it is shown (all monitors share one screen); what lies off the screen is
    black."""
    if width <= 0 or height <= 0:
        raise CaptureError(Message("viewer.empty_rect"))
    c = _conn()
    out = np.zeros((height, width, 3), np.uint8)
    with c.use():
        screen_w, screen_h = c.screen_size()
        part = intersection((x, y, x + width, y + height), (0, 0, screen_w, screen_h))
        if part is not None:
            root_attrs = c.attributes(c.root)
            masks = c.masks(root_attrs) if root_attrs is not None else xlib.TRUE_COLOUR_MASKS
            pixels = c.image(c.root, (part[0], part[1], part[2] - part[0], part[3] - part[1]), masks)
            if pixels is None:
                raise CaptureError(Message("viewer.api_failed", call="XGetImage(root)"))
            out[part[1] - y:part[3] - y, part[0] - x:part[2] - x] = pixels
    return Image.fromarray(out)


# ------------------------------------------------------------------ the monitors
def _monitor(c: xlib.Connection, hwnd: int) -> Rect | None:
    rect = _frame_rect(c, hwnd)
    if rect is None:
        return None
    screen_w, screen_h = c.screen_size()
    return best_monitor(rect, c.monitors() or [(0, 0, screen_w, screen_h)])


def monitor_rect(hwnd: int) -> Rect | None:
    """The whole rectangle of the monitor that holds most of the window *hwnd*, or the one nearest to it; None when it
    cannot be had."""
    c = _reachable()
    if c is None or not hwnd:
        return None
    with c.use():
        return _monitor(c, hwnd)


def work_area(hwnd: int) -> Rect | None:
    """The rectangle of the monitor of the window *hwnd* (`monitor_rect`) without the panels the window manager keeps
    room for (`_NET_WORKAREA` of the current desktop); None when it cannot be had."""
    c = _reachable()
    if c is None or not hwnd:
        return None
    with c.use():
        monitor = _monitor(c, hwnd)
        if monitor is None:
            return None
        areas = c.cardinals(c.root, "_NET_WORKAREA") or []
        desktop = (c.cardinals(c.root, "_NET_CURRENT_DESKTOP") or [0])[0]
        if len(areas) < 4 * (desktop + 1):
            desktop = 0
        if len(areas) < 4:
            return monitor
        ax, ay, aw, ah = areas[4 * desktop:4 * desktop + 4]
        return intersection(monitor, (ax, ay, ax + aw, ay + ah)) or monitor


_dpi_kept: tuple[float, int | None] = (float("-inf"), None)  # (when `screen_dpi` read it, what it found)


def screen_dpi() -> int | None:
    """The DPI the desktop's settings give the programs' text and drawing, the same on every monitor (`xft_dpi` of the
    root window's RESOURCE_MANAGER: what the browsers and the toolkits scale their drawing by); None where no X server
    is reached or the desktop sets none - a program draws at 96 then, Tk at what the screen's size in millimetres
    says. Read again once its last answer is `DPI_KEPT_S` old: each look of the see-through window asks for it (the
    viewer's DPI), and the desktop's setting changes seldom; a change shows within that time."""
    global _dpi_kept
    now = time.monotonic()
    when, dpi = _dpi_kept
    if now - when < DPI_KEPT_S:
        return dpi
    c = _reachable()
    if c is None:
        dpi = None
    else:
        with c.use():
            dpi = xft_dpi(c.text(c.root, "RESOURCE_MANAGER"))
    _dpi_kept = (now, dpi)
    return dpi


def is_fullscreen(hwnd: int) -> bool:
    """Whether the window *hwnd* is in its own full screen (EWMH's state) or takes in the whole of its monitor (a
    borderless window as large); False when that cannot be told."""
    c = _reachable()
    if c is None or not hwnd:
        return False
    with c.use():
        client = _client(c, hwnd)
        if client and "FULLSCREEN" in _states(c, client):
            return True
        monitor, rect = _monitor(c, hwnd), _frame_rect(c, hwnd)
    if monitor is None or rect is None:
        return False
    return (rect[0] - monitor[0] <= FULL_SCREEN_SLACK and rect[1] - monitor[1] <= FULL_SCREEN_SLACK
            and monitor[2] - rect[2] <= FULL_SCREEN_SLACK and monitor[3] - rect[3] <= FULL_SCREEN_SLACK)


# ------------------------------------------------------------------ the foreground
def foreground_window() -> int:
    """The window in front (`_NET_ACTIVE_WINDOW`: a program's top-level window; 0: none, or no X)."""
    c = _reachable()
    if c is None:
        return 0
    with c.use():
        return (c.cardinals(c.root, "_NET_ACTIVE_WINDOW") or [0])[0]


def window_at_pointer() -> int:
    """The program's top-level window under the mouse pointer (0: none, or no X)."""
    c = _reachable()
    if c is None:
        return 0
    with c.use():
        found = c.pointer()
        return _client(c, found[2]) if found and found[2] else 0


def program_window(hwnd: int) -> int:
    """The program's top-level window the window *hwnd* belongs to - the one the list names it by (its WM_STATE
    window: itself, an ancestor, or the one inside a frame of the window manager's) -; 0 for none, or no X."""
    c = _reachable()
    if c is None or not hwnd:
        return 0
    with c.use():
        return _client(c, int(hwnd))


def front_facts(hwnd: int) -> tuple[int, tuple[int, ...]]:
    """(its process, its top-level windows: itself, its program's window and the window that one is a dialog of) of
    the window *hwnd* - what Windows reads of the window in front with GetWindowThreadProcessId and GetAncestor;
    (0, ()) for none, or no X."""
    c = _reachable()
    if c is None or not hwnd:
        return 0, ()
    with c.use():
        client = _client(c, hwnd)
        pid = _pid(c, client) if client else 0
        return pid, (int(hwnd), client, _owner_root(c, client) if client else 0)


def foreground_owner(hwnd: int, viewer: int, own_pid: int | None = None) -> str:
    """`front_owner` of the window *hwnd* (the one in front) for the viewer's window *viewer*: its
    process, and itself, its program's window and the window that one is a dialog of (`front_facts`)."""
    if not hwnd:
        return "other"
    pid, tops = front_facts(hwnd)
    if not tops:
        return "other"
    return front_owner(pid, tops, os.getpid() if own_pid is None else own_pid, int(viewer or 0))


def fronted(hwnd: int, own_pid: int | None = None) -> Fronted:
    """The window *hwnd* that came to the front now, as `capture.windows.ForegroundNotes` notes it (its class name for
    a window of this process only)."""
    at = time.monotonic()
    c = _reachable()
    if c is None or not hwnd:
        return Fronted(at, int(hwnd or 0), 0, 0, 0, "")
    me = os.getpid() if own_pid is None else own_pid
    with c.use():
        client = _client(c, hwnd)
        pid = _pid(c, client) if client else 0
        owner = _owner_root(c, client) if client else 0
        own_class = class_name_of(c.text(client, "WM_CLASS")) if client and pid == me else ""
    return Fronted(at, int(hwnd), pid, client, owner, own_class)


def give_foreground(hwnd: int, wait: bool = True) -> bool:
    """Give the foreground to the program's window of *hwnd*, a window on the screen - one of this program's, or the
    viewer's -: the window manager is asked for it as a pager asks (`_NET_ACTIVE_WINDOW`, source 2), no key pressed;
    without a window manager that takes the request the window is raised and given the keyboard's focus. Returns
    whether it has the foreground now (the window manager is waited for up to ACTIVATE_WAIT_S) - without *wait*,
    whether it was asked for (or had it): the window manager decides meanwhile, and the caller goes on at once (a
    press on the page or a pane, `capture.x11.layer`); a minimised or hidden window is left as it is."""
    c = _conn()
    with c.use():
        client = _client(c, hwnd) if hwnd else 0
        if not client or not _viewable(c, client) or _minimised(c, client):
            return False
        active = (c.cardinals(c.root, "_NET_ACTIVE_WINDOW") or [0])[0]
        if active == client:
            return True
        supported = c.cardinals(c.root, "_NET_SUPPORTED") or []
        if c.atom("_NET_ACTIVE_WINDOW") not in supported:
            top = _top(c, client) or client
            c.errors()  # (an earlier request's error is not these')
            c.x11.XRaiseWindow(c.dpy, top)
            c.x11.XSetInputFocus(c.dpy, client, 2, 0)  # (RevertToParent, CurrentTime)
            return not c.errors()
        sent = c.send_to_root(client, "_NET_ACTIVE_WINDOW", (SOURCE_PAGER, 0, active, 0, 0))
        if not wait:
            return sent
    deadline = time.monotonic() + ACTIVATE_WAIT_S
    while True:
        if foreground_window() == client:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(ACTIVATE_STEP_S)


# ------------------------------------------------------------------ the order of the windows
def _see_through(c: xlib.Connection, window: int) -> bool:
    """Whether the top-level window *window* lets every click through (Windows' WS_EX_TRANSPARENT): no input region,
    or an input-only window."""
    attrs = c.attributes(window)
    return attrs is None or attrs.class_ == xlib.INPUT_ONLY or c.input_empty(window)


def _opaque(c: xlib.Connection, window: int, attrs: xlib.XWindowAttributes) -> bool:
    """Whether the top-level window *window* hides what lies under it: not a 32-bit (ARGB) window and not given an
    opacity below full (`_NET_WM_WINDOW_OPACITY`, on the frame or on the program's window in it)."""
    if attrs.depth == 32:
        return False
    for w in (window, _client(c, window)):
        opacity = c.cardinals(w, "_NET_WM_WINDOW_OPACITY") if w else None
        if opacity and opacity[0] < FULL_OPACITY:
            return False
    return True


def _above(c: xlib.Connection, hwnd: int, opaque: bool, own: frozenset[int] = frozenset()
           ) -> list[tuple[int, Rect]]:
    """(window, rectangle on the screen) of each top-level window above the top-level window of *hwnd* that counts as
    over it (see the module: the order), the nearest first; with *opaque* only those that hide what lies under them;
    the windows *own* never."""
    top = _top(c, hwnd)
    found_tree = c.tree(c.root) if top else None
    if not found_tree or top not in found_tree[1]:
        return []
    stack = found_tree[1]
    found: list[tuple[int, Rect]] = []
    for window in reversed(stack[stack.index(top) + 1:]):  # (the nearest first)
        if window in own:
            continue
        attrs = c.attributes(window)
        if attrs is None or attrs.map_state != xlib.IS_VIEWABLE or _see_through(c, window):
            continue
        if opaque and not _opaque(c, window, attrs):
            continue
        border = attrs.border_width
        found.append((window, (attrs.x, attrs.y, attrs.x + attrs.width + 2 * border,
                               attrs.y + attrs.height + 2 * border)))
    return found


def _over(c: xlib.Connection, hwnd: int, opaque: bool) -> list[Rect]:
    return [rect for _window, rect in _above(c, hwnd, opaque)]


def _covered(c: xlib.Connection, hwnd: int, opaque: bool) -> bool:
    box = _own_box(c, hwnd)
    if box is None:
        return False
    viewer = (box[0], box[1], box[0] + box[2], box[1] + box[3])
    return any(rects_overlap(viewer, r) for r in _over(c, hwnd, opaque))


def windows_over(hwnd: int, opaque: bool = False) -> list[Rect]:
    """The rectangles of the windows above the top-level window of *hwnd* that a copy of the screen would show (see
    the module: the order), the nearest first; with *opaque* only those that hide what lies under them. [] for a
    window that is gone, or no X."""
    c = _reachable()
    if c is None or not hwnd:
        return []
    with c.use():
        return _over(c, hwnd, opaque)


def behind_others(hwnd: int) -> bool:
    """Whether another window on the screen lies over the area of the window *hwnd* (`windows_over`): a copy of the
    screen there would show that window. False for a window that is gone, or no X."""
    c = _reachable()
    if c is None or not hwnd:
        return False
    with c.use():
        return _covered(c, hwnd, opaque=False)


def covered_by_opaque(hwnd: int) -> bool:
    """Whether a window that hides what lies under it lies over any of the area of *hwnd* (`windows_over` with
    *opaque*). False for a window that is gone, or no X."""
    c = _reachable()
    if c is None or not hwnd:
        return False
    with c.use():
        return _covered(c, hwnd, opaque=True)


def fully_covered(hwnd: int, opaque: bool = False) -> bool:
    """Whether the windows above *hwnd* (`windows_over`) hide every pixel of its area that lies on the screen. False
    for a window that is gone, minimised or hidden, or no X."""
    c = _reachable()
    if c is None or not hwnd:
        return False
    with c.use():
        client = _client(c, hwnd)
        if not _viewable(c, hwnd) or not client or _minimised(c, client):
            return False
        box = _own_box(c, hwnd)
        if box is None or box[2] <= 0 or box[3] <= 0:
            return False
        screen_w, screen_h = c.screen_size()
        seen = intersection((box[0], box[1], box[0] + box[2], box[1] + box[3]), (0, 0, screen_w, screen_h))
        if seen is None:
            return False
        return covers(_over(c, hwnd, opaque), seen)


# ------------------------------------------------------------------ for the see-through layer (`capture.x11.layer`)
def viewer_state(hwnd: int) -> str:
    """How the viewer's window *hwnd* is: "gone" (no window, or no X), "minimised" (its program's window minimised,
    or the window not shown: unmapped, on another desktop) or "" (on the screen)."""
    c = _reachable()
    if c is None or not hwnd:
        return "gone"
    with c.use():
        attrs = c.attributes(hwnd)
        if attrs is None:
            return "gone"
        if attrs.map_state != xlib.IS_VIEWABLE:
            return "minimised"
        client = _client(c, hwnd)
        return "minimised" if client and _minimised(c, client) else ""


def viewer_boxes(hwnd: int) -> tuple[tuple[int, int, int, int], Rect] | None:
    """(the window's own area as its frames show it: x, y, width, height on the screen; the rectangle on the screen
    its frames hold, `stream.crop_box`'s bounds) of the window *hwnd*; None for no window, or no X."""
    c = _reachable()
    if c is None or not hwnd:
        return None
    with c.use():
        placed = _bounds(c, hwnd)
    return (placed[1], placed[0]) if placed is not None else None


def window_facts(hwnd: int) -> dict[str, Any] | None:
    """How the top-level window *hwnd* is on the screen, read only, with the keys of Windows' (`capture.seethrough.
    window_facts`): shown (mapped and viewable), minimised (`window_minimised`), whether any part of its rectangle lies
    on a monitor (RandR's, else the screen), its opacity as an alpha 0-255 (`_NET_WM_WINDOW_OPACITY`; None: none set,
    opaque), "tool" and "app" False (X11 has neither), owned (WM_TRANSIENT_FOR), whether it has a taskbar button (a
    window the window manager handles, shown, not left out of the taskbar: override-redirect windows have none) and its
    title. None for no window, or no X. (TASlation's own window in see-through mode on X11, `ui.seethrough`: never on a
    monitor, alpha 0, override-redirect: no button.)"""
    c = _reachable()
    if c is None or not hwnd:
        return None
    with c.use():
        attrs = c.attributes(hwnd)
        rect = _frame_rect(c, hwnd) if attrs is not None else None
        if attrs is None or rect is None:
            return None
        client = _client(c, hwnd) or hwnd
        screen_w, screen_h = c.screen_size()
        on_monitor = any(intersection(rect, m) is not None for m in c.monitors() or [(0, 0, screen_w, screen_h)])
        opacity = c.cardinals(client, "_NET_WM_WINDOW_OPACITY") or c.cardinals(_top(c, hwnd) or hwnd,
                                                                              "_NET_WM_WINDOW_OPACITY")
        visible = attrs.map_state == xlib.IS_VIEWABLE
        owned = bool((c.cardinals(client, "WM_TRANSIENT_FOR") or [0])[0])
        managed = not attrs.override_redirect and _has_state(c, client)
        return {"visible": visible, "iconic": _minimised(c, client), "on_monitor": on_monitor, "rect": rect,
                "alpha": round(opacity[0] * 255 / FULL_OPACITY) if opacity else None, "tool": False, "app": False,
                "owned": owned, "button": visible and managed and "SKIP_TASKBAR" not in _states(c, client),
                "title": _title(c, client)}


def windows_above(hwnd: int, own: Sequence[int] | frozenset[int] = ()) -> list[tuple[int, Rect]]:
    """(window, rectangle on the screen) of each window over the top-level window of *hwnd* (`windows_over`), the
    nearest first, the windows *own* (the layer's) left out; [] for a window that is gone, or no X."""
    c = _reachable()
    if c is None or not hwnd:
        return []
    with c.use():
        return _above(c, hwnd, False, frozenset(int(w) for w in own))


def any_under(windows: Sequence[int], hwnd: int) -> bool:
    """Whether one of the top-level windows *windows* lies under the top-level window of *hwnd* in the order of the
    windows (the root's children); False where that cannot be told."""
    c = _reachable()
    if c is None or not hwnd:
        return False
    with c.use():
        top = _top(c, hwnd)
        found = c.tree(c.root) if top else None
        if not found or top not in found[1]:
            return False
        stack = found[1]
        at = stack.index(top)
        return any(int(w) in stack and stack.index(int(w)) < at for w in windows)
