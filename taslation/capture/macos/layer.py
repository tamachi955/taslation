"""TASlation's see-through window on macOS - the `layer` service's window (Windows': `capture.seethrough`, X11's:
`capture.x11.layer`): the lettering laid over the viewer's own window and the side panes beside its page, the viewer
going on taking every click and key itself.

* The class is Windows' `SeeThrough` with what the system answers and does in its place (`_viewer_state`,
  `_viewer_boxes`, `_peek`, `_cursor`, `_button`, `_in_front`, `_dpi_of`, `_covers_of`, `_put`, `_unput`, `_pane_put`,
  `_pane_unput`, `_hot_keys_here`, `_take_key`, `_let_key`, `_mouse_take`, `_set_cursor`, `_edit_held`, `_wake_viewer`,
  `_sizing_tick`, `_right_plates`; its thread, `_run`, `_wait`, `_poke`, `_pump`): what a look decides from the
  viewer's frame, where the panes go and when they hide, the patch under the pointer, editing, the keys of the actions,
  the records and all that the Tk thread hands it are the very same code.
* Three windows of AppKit's, made by `start` on the thread that calls it - the main thread, Tk's: Cocoa makes and
  changes windows there alone (and ends the process otherwise) -, each a borderless, non-opaque, shadowless
  NON-ACTIVATING PANEL (``NSWindowStyleMaskNonactivatingPanel``: a click on it never makes TASlation the application in
  front; it never becomes the key window: the viewer keeps the keys), not hidden when TASlation is not in front (it
  never is), with a layer of CoreAnimation's whose picture is the layer's own premultiplied BGRA one (a CGImage of its
  bytes, `quartz.image_of`, at the display's backing scale: one pixel of the picture is one of the screen's).
  The window thread decides as on Windows; what it decides - a picture, a place, shown or hidden, where a window takes
  the pointer - is handed to the main thread, which applies the newest of it at its next turn of the run loop
  (``performSelectorOnMainThread:`` with no wait: `_schedule`, `_apply`) - nothing waits for the main thread, so a busy
  Tk thread delays what shows, never the looks.
* Over the viewer: the windows lie at a panel's level, the lettering's at the floating one and the panes just above it
  (`LETTERING_LEVEL`, `PANE_LEVEL`), over every program's ordinary windows - Windows' topmost - and the lettering
  leaves out the patches, and the panes hide where a window over the viewer meets them (`cover_rects`), as on Windows:
  so they lie over the viewer and nothing else. They join every Space (``canJoinAllSpaces``), so they are wherever the
  viewer is - while it is on another Space it is not on the screen and nothing is shown -, and a full-screen viewer's
  Space as auxiliary windows (``fullScreenAuxiliary``: the combination - a non-activating panel at a panel's level -
  that macOS shows over another program's full-screen window; to be seen on a real Mac: the runner has no full-screen
  Space). They are left out of the window cycling (``ignoresCycle``) and are no window over the viewer for the desktop
  (`desktop.LAYER_TITLES`).
* Points and pixels. The window server places everything in points; the viewer's frames are its pixels
  (`capture.macos`). The layer's space - what the base class calls screen pixels - is the points times the backing
  scale of the viewer's display (`space_scale`: 2 on a Retina display), so that a frame's pixel is one of the space's,
  as on Windows, and
  the pictures, the panes' places, the pointer and the windows over the viewer are all in it; a window's frame is
  that divided by the scale, in AppKit's space (origin at the bottom left: `appkit_frame`). The viewer's DPI, which
  sizes the panes and the marks, is 96 times the scale (`viewer_dpi`): the panes are as many points as they are
  pixels at 100 % on Windows.
* Where a window takes the pointer. macOS has no input region of a window that a program may set: a window lets every
  press through (``ignoresMouseEvents``) or takes every one over its whole frame. So each window's boxes that take the
  pointer (Windows' alpha > 0, X11's input region: the left pane's opaque pixels, `alpha_boxes`; the right pane's
  plates; while editing the whole page but its holes, `edit_input`) are told to the main thread with its picture, and
  the window takes the pointer while the pointer is in one of them and lets it through otherwise (`takes_at`): at each
  move of the pointer (AppKit's monitors of the mouse's moves, global and local: no permission needed for the mouse,
  no event taken) and at each look - never while a button is held, so that a press keeps its window to its release
  (Windows' `_right_plates` for the right pane, made the rule here for all three).
* A click on a pane, a press, a drag and a release on the page while editing come as AppKit's events to the window's
  view on the main thread (``mouseDown:``, ``mouseDragged:``, ``mouseUp:``, the right and other buttons'; the first
  press on a window of a program not in front counts: ``acceptsFirstMouse:``), are queued with their place in the
  picture's pixels and read by the window thread at once (`_pump`): a pane's click is a press and its release on its
  plates (`_pane_event`), editing's are X11's `_edit_event`, Windows' own code underneath; Control with the first button
  is the second (macOS's secondary click). The wheel on a pane or on the page while editing reaches nothing. A press
  stays the window's until its release wherever the pointer goes (AppKit sends the drag and the release to the window
  that took the press); a press left held while the button has been up for EDIT_HELD_S is given up (`_edit_held`).
* A press on a side pane or on the page while editing while another program is in front first makes the viewer the
  window in front (`_wake_viewer`: Windows' rule, `wakes_viewer`; `desktop.give_foreground`, the Accessibility API's),
  then does what it does.
* The cursor over the page while editing says what a press there does (`_set_cursor`, `CURSORS`: AppKit's cursors),
  set as the pointer moves over the lettering's window - best effort: macOS lets the program in front own the cursor,
  and whether it keeps the one set here over a window of a program not in front is for a real Mac to show.
* The keys of the actions on the page (Windows' hot keys: Insert, Delete, the F2 family, Ctrl+Z and Ctrl+Y; on a Mac
  Control and Option with a letter, ⌃⌥T, ⌃⌥S, ⌃⌥M, ⌃⌥A, ⌃⌥D, ⌃⌥Z and ⌃⌥⇧Z: `ui.shortcuts`, which says why) are held
  by Windows' own `_key_tick` - while the viewer is in front, each while its action wants it - in the layer's
  `keys.ActionKeys` (`_take_key`, `_let_key`): the event tap of `capture.macos.keys` (the following of the turns' while
  it is enabled, else one of its own) swallows such a key on its way to the viewer's process, as RegisterHotKey takes
  it on Windows - with the Accessibility permission the turn keys' tap has -, its repeats and its key up too, and
  queues its press for this thread, which does it as Windows' WM_HOTKEY does (`_pump`, `_hot_key`). A key is matched by
  its letter as the keyboard's layout reads it (`keys.letter_of`), not by its place.
* The viewer's window sized by its edge hides the side panes from the press on (Windows' `_sizing_tick`): a press
  within SIZING_IN_PX of its frame's edge, inside or out (`on_frame_edge`; never in full screen), held since.

`start` gives None - `start_failure` says why - off macOS, on any thread but the main one, and where pyobjc's AppKit
bridge (`pyobjc-framework-Cocoa`, which pyobjc's ScreenCaptureKit bridge brings) does not import. Nothing here sends a
key or a click, or moves, raises or reads any window but the viewer's (its place, its state, its frames) and its own;
the viewer is made the window in front only at a press of the person's on the layer."""

from __future__ import annotations

import contextlib
import ctypes
import math
import os
import threading
import time
from collections import deque
from types import SimpleNamespace
from typing import Any

import numpy as np

from ... import seethrough as st
from ...messages import Message
from .. import seethrough as _windows
from ..seethrough import (  # noqa: F401 (the names of the `layer` service that are the same on macOS)
    IS_WINDOWS,
    LOOK_S,
    PANES,
    REPORT_FPS_S,
    SIZING_IN_PX,
    START_S,
    WATCHED,
    PaneWatch,
    alpha_boxes,
    describe_cover,
    double_click,
    edit_input,
    own_menu,
    wakes_viewer,
)
from ..windows import CaptureError
from . import ON_MACOS, desktop, keys, quartz, stream

TITLE, PANE_TITLE = desktop.LAYER_TITLES  # (the desktop counts no window so titled as one over the viewer)
WINDOWS = ("lettering", *PANES)
FIRST_BUTTON, MIDDLE_BUTTON, SECOND_BUTTON, WHEEL = 1, 2, 3, 4  # (X11's numbers, as `_edit_event` takes them)
PRESS, RELEASE, MOVE = 1, 2, 3  # an event of the pointer's on a window (`_took`)
# AppKit's numbers: NSEventModifierFlagShift, ...Control; the window's style (borderless, a non-activating panel), its
# backing (buffered), its levels (NSFloatingWindowLevel, and one above it for the panes), how it joins the Spaces
# (canJoinAllSpaces | ignoresCycle | fullScreenAuxiliary), no animation as it shows or hides
# (NSWindowAnimationBehaviorNone)
SHIFT, CONTROL = 1 << 17, 1 << 18
BORDERLESS, NONACTIVATING_PANEL, BUFFERED = 0, 1 << 7, 2
LETTERING_LEVEL, PANE_LEVEL = 3, 4
COLLECTION = (1 << 0) | (1 << 6) | (1 << 8)
ANIMATION_NONE = 2
MOVES_MASK = 1 << 5  # NSEventMaskMouseMoved: what the monitors of the pointer's moves see
NO_ACTIONS = ("contents", "contentsScale", "bounds", "position", "frame", "hidden", "onOrderIn", "onOrderOut")
# the cursor over the page while editing, by what a press there does (`_cursor_name`, Windows' CURSOR_IDS): AppKit's
# cursors by their class methods (no diagonal sizing cursor before macOS 15: the corners show the cross)
CURSORS = {"move": "pointingHandCursor", "drag": "closedHandCursor", "nw": "crosshairCursor", "ne": "crosshairCursor",
           "se": "crosshairCursor", "sw": "crosshairCursor", "add": "crosshairCursor", st.PLATE: "IBeamCursor",
           None: "arrowCursor"}
EDIT_HELD_S = 0.3  # a press held while the button has been up this long is given up (`_edit_held`)
FRONT_S = 0.1  # `viewer_in_front`'s answer kept this long (it is asked at every frame that comes, for the counts)
DISPLAYS_S = 1.0  # the displays asked again at most this often by the window's looks
# TASlation's own window, never on the screen (`ui.seethrough.hidden`), is kept out of the window manager's hands on
# X11 (override-redirect); on macOS Tk's override-redirect window is a borderless one, which macOS does not keep on a
# display: placed off every display, it is nowhere to be seen (`ui.seethrough.quiet_start`)
UNMANAGED_ROOT = True

_start_failure = ""
_space = [1.0]  # the scale of the layer's space (pixels a point): the viewer's display's, as the window last found it
_front_seen: list[tuple[float, int, bool]] = []  # (`viewer_in_front`) when, of which viewer, what was answered


def start_failure() -> str:
    """Why the last `SeeThrough.start` gave None ("" after one that worked): not macOS, not the main thread, no AppKit
    bridge, the windows not made."""
    return _start_failure


# ------------------------------------------------------------------ what needs no window server (each system's tests)
def space_scale() -> float:
    """The pixels a point of the layer's space holds now (see the module): the backing scale of the viewer's display
    as the window's last look found it, 1.0 before one."""
    return _space[0]


def tk_scale() -> float:
    """How many of the layer's units make one of Tk's (`capture.seethrough.tk_scale`): the layer's space is pixels of
    the viewer's display, Tk places in points - `space_scale`."""
    return space_scale()


def pixel_box(bounds: quartz.Box, scale: float) -> st.Box:
    """A window's bounds (x, y, width, height: points) as a box (left, top, right, bottom) of the layer's space at
    *scale*: its size that of a picture of the window (`quartz.pixels_of`), so that a frame fits it exactly."""
    width, height = quartz.pixels_of(bounds[2:], scale)
    left, top = int(round(bounds[0] * scale)), int(round(bounds[1] * scale))
    return left, top, left + width, top + height


def appkit_frame(origin: tuple[int, int], size: tuple[int, int], scale: float,
                 main_height: float) -> tuple[float, float, float, float]:
    """The frame (x, y, width, height: points, AppKit's space - origin at the bottom left of the main display, y
    upwards) of a window showing a picture of *size* pixels of the layer's space at *origin* (pixels, the window
    server's space times *scale*)."""
    s = float(scale) if scale > 0 else 1.0
    x, top, width, height = origin[0] / s, origin[1] / s, size[0] / s, size[1] / s
    return x, float(main_height) - top - height, width, height


def takes_at(point: tuple[int, int] | None, origin: tuple[int, int], boxes: tuple[st.Box, ...] | list[st.Box]) -> bool:
    """Whether a window whose picture lies at *origin* takes the pointer at *point* (both in the layer's space): the
    point lies in one of its *boxes* (the picture's own pixels)."""
    if point is None:
        return False
    x, y = point[0] - origin[0], point[1] - origin[1]
    return any(b[0] <= x < b[2] and b[1] <= y < b[3] for b in boxes)


def on_frame_edge(point: tuple[int, int] | None, bounds: st.Box, reach: int) -> bool:
    """Whether a press at *point* sizes a window of *bounds* (the layer's space): within *reach* of one of its edges,
    inside or outside it - macOS sizes a window from a band along its edges, mostly outside them."""
    if point is None:
        return False
    x, y = point
    inside = bounds[0] - reach <= x < bounds[2] + reach and bounds[1] - reach <= y < bounds[3] + reach
    deep = bounds[0] + reach <= x < bounds[2] - reach and bounds[1] + reach <= y < bounds[3] - reach
    return inside and not deep


def _meets(a: st.Box, b: st.Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


# ------------------------------------------------------------------ the module's answers
def virtual_screen() -> tuple[int, int, int, int]:
    """(left, top, width, height) of every display together, in points (Tk's units on macOS: what places TASlation's
    hidden window off every display, `ui.seethrough.off_screen`); (0, 0, 0, 0) without a window server."""
    shown = quartz.displays() or []
    if not shown:
        return 0, 0, 0, 0
    rects = [quartz.rect_of(d.rect) for d in shown]
    left, top = min(r[0] for r in rects), min(r[1] for r in rects)
    return left, top, max(r[2] for r in rects) - left, max(r[3] for r in rects) - top


def cursor_pos() -> tuple[int, int] | None:
    """Where the pointer is, in the layer's space (points times `space_scale`: what the panes' places, `pane_shown`,
    are in), read only; None where it cannot be told."""
    at = quartz.pointer()
    if at is None:
        return None
    s = space_scale()
    return int(math.floor(at[0] * s)), int(math.floor(at[1] * s))


def button_down() -> bool:
    """Whether the pointer's primary button is held down now, read only (`quartz.button_down`)."""
    return bool(quartz.button_down())


def viewer_in_front(viewer: int) -> bool:
    """Whether the viewer's window *viewer* is the window in front and on the screen, read only (`desktop`: the
    frontmost ordinary window of the application in front), the answer kept FRONT_S; False while a window of
    TASlation's or another program's is."""
    if not viewer:
        return False
    now = time.monotonic()
    seen = _front_seen[-1] if _front_seen else None
    if seen is not None and seen[1] == viewer and now - seen[0] < FRONT_S:
        return seen[2]
    w = quartz.window(int(viewer))
    answer = False
    if w is not None and w.onscreen:
        front = desktop.foreground_window()
        answer = bool(front) and desktop.foreground_owner(front, viewer) == "viewer"
    _front_seen[:] = [(now, int(viewer), answer)]
    return answer


def window_facts(hwnd: int) -> dict[str, Any] | None:
    """How the window *hwnd* is on the screen, read only, under Windows' keys (`capture.seethrough.window_facts`):
    shown and not minimised (on the screen), on a display, its rectangle (points), its alpha (0-255; None: opaque), its
    title; no window of macOS's is a tool window or has a taskbar button (the Dock shows applications). None for no
    window."""
    w = quartz.window(int(hwnd)) if hwnd and int(hwnd) > 0 else None
    if w is None:
        return None
    rect = quartz.rect_of(w.bounds)
    on = any(quartz.intersection(rect, quartz.rect_of(d.rect)) for d in quartz.displays() or [])
    return {"visible": bool(w.onscreen), "iconic": not w.onscreen, "on_monitor": bool(on), "rect": rect,
            "alpha": None if w.alpha >= 1.0 else int(round(w.alpha * 255)), "tool": False, "app": False,
            "owned": False, "button": False, "title": (w.name or "")[:63]}


def cover_facts(hwnd: int, box: Any, viewer_pid: int = 0) -> dict[str, Any]:
    """Windows' `capture.seethrough.cover_facts` on macOS: what the window *hwnd* over the viewer is, that a patch or a
    side pane's place meets (the log's and the report's line of it, `describe_cover`) - "class" the program's name as
    the window server gives it (the desktop's class of a window), "program" the file name of its executable
    (`_windows.OWN_PROGRAM` for one of this process's; `_windows.NOT_NAMED` for one of the viewer's process
    *viewer_pid*, its class too, which would name it), "topmost" whether it lies above the ordinary windows (its level),
    "alpha" (0-255; None: opaque), "box" as given. Never its title. "layered", "noactivate" and "tool" are Windows'
    and stay unknown ("?")."""
    facts = _windows.cover_facts(0, box)  # (Windows' keys, each unknown)
    w = quartz.window(int(hwnd)) if hwnd and int(hwnd) > 0 else None
    if w is None:
        return facts
    pid = int(w.pid)
    if pid == os.getpid():
        name = program = _windows.OWN_PROGRAM
    elif viewer_pid and pid == viewer_pid:
        name = program = _windows.NOT_NAMED
    else:
        name, program = (w.owner or "?"), (desktop.program_name(pid) or "?")
    facts.update({"class": name, "program": program, "topmost": w.layer > 0,
                  "alpha": None if w.alpha >= 1.0 else int(round(w.alpha * 255))})
    return facts


def shell_at(point: tuple[int, int] | None) -> bool:
    """Whether a press at *point* was one on TASlation's taskbar button: never here - the Dock shows the application,
    and a click on it comes to Tk as the application's reopening."""
    del point
    return False


def no_peek(hwnd: int) -> bool:
    """Windows leaves the window out of its taskbar's peek; macOS has no such peek. False: nothing was set."""
    del hwnd
    return False


def viewer_dpi(viewer: int) -> int:
    """The DPI the viewer's frames show what it draws at: 96 times its display's backing scale (the panes and the marks
    as many points as they are pixels at 100 % on Windows: see the module); st.BASE_DPI for no window."""
    if not viewer:
        return st.BASE_DPI
    return int(round(st.BASE_DPI * desktop.backing_scale(int(viewer))))


def cover_rects(viewer: int, client: st.Box, own: int | frozenset[int] | set[int] = 0,
                hwnds: list[int] | None = None, scale: float | None = None) -> list[st.Box]:
    """The rectangles (the layer's space at *scale*, `space_scale` where None) of the windows over the viewer's window
    *viewer* that meet its client area *client* (the same space): the windows above it that the desktop counts over a
    window (`desktop.counts_over`: the see-through windows never; *own* - one or a set - left out besides). Their
    windows are appended to *hwnds* as well, one for each rectangle, when it is given."""
    s = space_scale() if scale is None else float(scale)
    mine = {int(own)} if isinstance(own, int) else {int(h) for h in own}
    out: list[st.Box] = []
    above = quartz.window_list(quartz.ABOVE | quartz.NO_DESKTOP, int(viewer)) if viewer else None
    for w in reversed(above or []):  # (the nearest above the viewer first)
        if w.number == int(viewer) or w.number in mine or not desktop.counts_over(w, False):
            continue
        rect = pixel_box(w.bounds, s)
        if _meets(rect, client):
            out.append(rect)
            if hwnds is not None:
                hwnds.append(w.number)
    return out


# ------------------------------------------------------------------ pyobjc's AppKit bridge, and our classes
_bridge: list[SimpleNamespace | str] = []  # (the bridge, made once; or why there is none)
_bridge_lock = threading.Lock()


def bridge() -> SimpleNamespace | None:
    """pyobjc's ``objc`` and ``AppKit`` with TASlation's three Objective-C classes of the layer (`_classes`), made
    once; None off macOS and where the bridge does not import (`_bridge_why`)."""
    with _bridge_lock:
        if _bridge:
            return _bridge[0] if isinstance(_bridge[0], SimpleNamespace) else None
        if not ON_MACOS:
            _bridge.append("not macOS")
            return None
        try:
            import AppKit
            import objc
        except ImportError as e:
            _bridge.append(f"pyobjc's AppKit bridge is not installed (pyobjc-framework-Cocoa: {e})")
            return None
        panel, view, caller = _classes(objc)
        _bridge.append(SimpleNamespace(objc=objc, appkit=AppKit, Panel=panel, View=view, Caller=caller,
                                       Layer=objc.lookUpClass("CALayer")))
        return _bridge[0]  # type: ignore[return-value]


def _bridge_why() -> str:
    return _bridge[0] if _bridge and isinstance(_bridge[0], str) else ""


def _classes(objc: Any) -> tuple[Any, Any, Any]:
    """TASlation's Objective-C classes of the layer (one each in a process: the runtime's names are the process's): the
    panel that never becomes the key or the main window, the view that takes the pointer's events for the window
    thread (`_took`: its owner, its window's name and the scale are its own attributes), and the caller the window
    thread has the main thread apply what it decided through (`SeeThrough._apply`)."""
    NSPanel, NSView, NSObject = (objc.lookUpClass(name) for name in ("NSPanel", "NSView", "NSObject"))

    class TASlationLayerPanel(NSPanel):
        def canBecomeKeyWindow(self):  # noqa: N802 - (the selector)
            return False

        def canBecomeMainWindow(self):  # noqa: N802
            return False

    class TASlationLayerView(NSView):
        def isFlipped(self):  # noqa: N802 - (y downwards in the view, as in the picture)
            return True

        def acceptsFirstMouse_(self, _event):  # noqa: N802 - (a window of a program not in front takes the press)
            return True

        def mouseDown_(self, event):  # noqa: N802
            _took(self, event, PRESS, FIRST_BUTTON)

        def mouseUp_(self, event):  # noqa: N802
            _took(self, event, RELEASE, FIRST_BUTTON)

        def mouseDragged_(self, event):  # noqa: N802
            _took(self, event, MOVE, 0)

        def rightMouseDown_(self, event):  # noqa: N802
            _took(self, event, PRESS, SECOND_BUTTON)

        def rightMouseUp_(self, event):  # noqa: N802
            _took(self, event, RELEASE, SECOND_BUTTON)

        def rightMouseDragged_(self, event):  # noqa: N802
            _took(self, event, MOVE, 0)

        def otherMouseDown_(self, event):  # noqa: N802
            _took(self, event, PRESS, MIDDLE_BUTTON)

        def otherMouseUp_(self, event):  # noqa: N802
            _took(self, event, RELEASE, MIDDLE_BUTTON)

        def scrollWheel_(self, event):  # noqa: N802 - (the wheel on a pane or on the page while editing: nothing)
            _took(self, event, PRESS, WHEEL)

    class TASlationLayerCall(NSObject):
        def taslationApply_(self, _arg):  # noqa: N802
            owner = getattr(self, "_ts_owner", None)
            if owner is not None:
                owner._apply_safely()

        def taslationClose_(self, _arg):  # noqa: N802
            owner = getattr(self, "_ts_owner", None)
            if owner is not None:
                owner._unmake()

    return TASlationLayerPanel, TASlationLayerView, TASlationLayerCall


def _took(view: Any, event: Any, kind: int, button: int) -> None:
    """(the main thread: AppKit's event on a window's view) The event handed to the window thread with its place in
    the picture's pixels (`SeeThrough._took`). Never raises: an exception out of an AppKit callback would end the
    program."""
    try:
        owner = getattr(view, "_ts_owner", None)
        if owner is None:
            return
        at = view.convertPoint_fromView_(event.locationInWindow(), None)  # (the view's points, y downwards)
        scale = float(getattr(view, "_ts_scale", 1.0) or 1.0)
        flags = int(event.modifierFlags())
        if button == FIRST_BUTTON and flags & CONTROL:
            button = SECOND_BUTTON  # (Control with the first button: macOS's secondary click)
        owner._took(str(getattr(view, "_ts_side", "")), kind, int(math.floor(at.x * scale)),
                    int(math.floor(at.y * scale)), button, flags)
    except Exception:  # noqa: BLE001 - (see above)
        pass


def _on_main_thread() -> bool:
    return threading.current_thread() is threading.main_thread()


def _pool(ns: SimpleNamespace | None) -> Any:
    """An autorelease pool of its own for a call into AppKit from a thread that has none (pyobjc's
    ``objc.autorelease_pool``; none to be had: nothing)."""
    make = getattr(ns.objc, "autorelease_pool", None) if ns is not None else None
    return make() if make is not None else contextlib.nullcontext()


# ------------------------------------------------------------------ the window
class SeeThrough(_windows.SeeThrough):
    """Windows' see-through window and its thread (`capture.seethrough.SeeThrough`: made with `start`, told which
    viewer to lie over, handed the patches and the panes) on macOS's windows (see the module)."""

    def __init__(self) -> None:
        super().__init__()
        self._ns: SimpleNamespace | None = None  # (the bridge, once the windows are made)
        self._scale = 1.0  # the layer's space: pixels a point (the viewer's display's backing scale)
        self._displays: tuple[float, list[quartz.Display]] = (float("-inf"), [])  # (when asked, what they were)
        self._looked: tuple[int, quartz.Window | None] | None = None  # (the viewer, what `_viewer_state` found of it)
        self._picture: np.ndarray | None = None  # the lettering's picture, composed in place (`_surface`)
        self._pane_input: dict[str, tuple[st.Box, ...]] = {}  # side -> where its window takes the pointer
        self._pane_pressed: dict[str, float] = {}  # side -> when the first button was pressed on it, until released
        self._edit_input: tuple[st.Box, ...] = ()  # where the lettering's window takes the pointer (editing: `_draw`)
        self._up_since: float | None = None  # (`_edit_held`) since when the button is up while a press is held
        self._last_pointer: tuple[Any, bool] | None = None  # (`_right_plates`) the pointer and the button at the look
        self._events: deque[tuple[str, int, int, int, int, int]] = deque(maxlen=512)  # from the main thread (`_took`)
        # the keys of the actions held (`_take_key`), their presses from the event tap's thread (`_pump`)
        self._action_keys = keys.ActionKeys(self._poke)
        # what each window is to show, as the window thread decided it (under `_ui_lock`), and what the main thread
        # applied of it (its own): shown, the picture (a CGImage) and its serial, its place and size (the layer's
        # space), the scale, the boxes that take the pointer
        self._ui_lock = threading.Lock()
        self._wants: dict[str, dict[str, Any]] = {name: _wanted() for name in WINDOWS}
        self._applied: dict[str, dict[str, Any]] = {name: {} for name in WINDOWS}
        self._image_serial = 0
        self._cursor_wanted: str | None = None
        self._ui_scheduled = False
        self._closed = False
        # the main thread's own: the windows, their views, the caller, the monitors of the pointer's moves
        self._panels: dict[str, Any] = {}
        self._views: dict[str, Any] = {}
        self._caller: Any = None
        self._monitors: list[Any] = []
        self._cursor_set: str | None = None

    @classmethod
    def start(cls) -> "SeeThrough | None":
        """The windows made (on this thread, which must be the main one) and the window's thread started; None where
        they cannot be (`start_failure`: why)."""
        global _start_failure
        if not ON_MACOS:
            _start_failure = "not macOS"
            return None
        if not _on_main_thread():
            _start_failure = "the see-through windows are made on the main thread alone (Cocoa's rule)"
            return None
        ns = bridge()
        if ns is None:
            _start_failure = _bridge_why() or "no AppKit bridge"
            return None
        self = cls()
        try:
            self._make(ns)
        except Exception as e:  # noqa: BLE001 - whatever AppKit raised: no window, and why
            self._unmake()
            _start_failure = f"the see-through windows were not made ({type(e).__name__}: {e})"
            return None
        self._thread = threading.Thread(target=self._run, name="taslation-see-through", daemon=True)
        self._thread.start()
        if not self._ready.wait(START_S):
            self.close()
            _start_failure = "the see-through window's thread did not start in time"
            return None
        _start_failure = ""
        return self

    def close(self) -> None:
        """The thread ended and the windows closed: at once on the main thread, else at its next turn."""
        super().close()
        if self._caller is None:
            return
        if _on_main_thread():
            self._unmake()
            return
        with self._ui_lock:
            self._closed = True  # (what was scheduled does nothing now)
        try:
            with _pool(self._ns):
                self._caller.performSelectorOnMainThread_withObject_waitUntilDone_("taslationClose:", None, False)
        except Exception:  # noqa: BLE001 - (the process is ending: its windows go with it)
            pass

    # ------------------------------------------------------------------ the main thread
    def _make(self, ns: SimpleNamespace) -> None:
        """(the main thread) The three windows made and kept hidden, the caller, the monitors of the pointer."""
        appkit = ns.appkit
        self._ns = ns
        clear = appkit.NSColor.clearColor()
        null = appkit.NSNull.null()
        for name in WINDOWS:
            panel = ns.Panel.alloc().initWithContentRect_styleMask_backing_defer_(
                ((0.0, 0.0), (1.0, 1.0)), BORDERLESS | NONACTIVATING_PANEL, BUFFERED, False)
            panel.setTitle_(TITLE if name == "lettering" else PANE_TITLE)
            panel.setOpaque_(False)
            panel.setBackgroundColor_(clear)
            panel.setHasShadow_(False)
            panel.setLevel_(LETTERING_LEVEL if name == "lettering" else PANE_LEVEL)
            panel.setCollectionBehavior_(COLLECTION)
            panel.setHidesOnDeactivate_(False)
            panel.setReleasedWhenClosed_(False)
            panel.setBecomesKeyOnlyIfNeeded_(True)
            panel.setExcludedFromWindowsMenu_(True)
            panel.setAnimationBehavior_(ANIMATION_NONE)
            panel.setIgnoresMouseEvents_(True)
            panel.setAcceptsMouseMovedEvents_(True)  # (its moves for the local monitor, while it takes the pointer)
            view = ns.View.alloc().initWithFrame_(((0.0, 0.0), (1.0, 1.0)))
            layer = ns.Layer.layer()
            layer.setActions_({key: null for key in NO_ACTIONS})  # (no fade: a picture shows as it is set)
            view.setLayer_(layer)  # (a layer of its own: the view hosts it, AppKit draws nothing into it)
            view.setWantsLayer_(True)
            view._ts_owner, view._ts_side, view._ts_scale = self, name, 1.0
            panel.setContentView_(view)
            self._panels[name], self._views[name] = panel, view
            self._applied[name] = {"shown": False, "ignore": True}
        self.hwnd = int(self._panels["lettering"].windowNumber())
        self.panes = {side: int(self._panels[side].windowNumber()) for side in PANES}
        caller = ns.Caller.alloc().init()
        caller._ts_owner = self
        self._caller = caller
        handler = self._moved_safely
        for add in (appkit.NSEvent.addGlobalMonitorForEventsMatchingMask_handler_,
                    appkit.NSEvent.addLocalMonitorForEventsMatchingMask_handler_):
            local = add is appkit.NSEvent.addLocalMonitorForEventsMatchingMask_handler_
            monitor = add(MOVES_MASK, (lambda event: handler() or event) if local else (lambda event: handler()))
            if monitor is not None:
                self._monitors.append(monitor)

    def _unmake(self) -> None:
        """(the main thread) The monitors removed and the windows closed; nothing is applied any more."""
        with self._ui_lock:
            self._closed = True
        ns = self._ns
        for monitor in self._monitors:
            try:
                ns.appkit.NSEvent.removeMonitor_(monitor)
            except Exception:  # noqa: BLE001 - (gone with the process)
                pass
        self._monitors = []
        for name, panel in list(self._panels.items()):
            try:
                view = self._views.get(name)
                if view is not None:
                    view._ts_owner = None
                panel.orderOut_(None)
                panel.close()
            except Exception:  # noqa: BLE001 - (as above)
                pass
        self._panels, self._views = {}, {}
        if self._caller is not None:
            self._caller._ts_owner = None
        self.hwnd, self.panes = 0, {}

    def _moved_safely(self) -> None:
        """(the main thread: a monitor saw the pointer move) Where each window takes the pointer applied anew."""
        self._apply_safely()

    def _apply_safely(self) -> None:
        try:
            self._apply()
        except Exception:  # noqa: BLE001 - never out of an AppKit callback: the next look applies again
            self.counts["errors"] += 1

    def _apply(self) -> None:
        """(the main thread) What the window thread decided last (`_wants`) applied to the windows - each one's picture,
        place and level of being shown, as far as it differs from what was applied - and whether each takes the
        pointer where it is now (`takes_at`: not while a button is held)."""
        with self._ui_lock:
            self._ui_scheduled = False
            if self._closed:
                return
            wants = {name: dict(want) for name, want in self._wants.items()}
            cursor = self._cursor_wanted
        ns = self._ns
        appkit = ns.appkit
        main_height = quartz.main_height()
        if main_height is None:
            main_height = float(appkit.NSScreen.screens()[0].frame().size.height)
        location = appkit.NSEvent.mouseLocation()  # (AppKit's space: points from the bottom left)
        pointer_pt = (float(location.x), main_height - float(location.y))
        held = int(appkit.NSEvent.pressedMouseButtons()) != 0
        for name, want in wants.items():
            panel, view, done = self._panels.get(name), self._views.get(name), self._applied[name]
            if panel is None or view is None:
                continue
            scale = float(want["scale"])
            if want["image_serial"] != done.get("image_serial") and want["image"] is not None:
                layer = view.layer()
                layer.setContentsScale_(scale)
                layer.setContents_(want["image"])
                done["image_serial"] = want["image_serial"]
            frame = appkit_frame(want["origin"], want["size"], scale, main_height)
            if frame != done.get("frame"):
                panel.setFrame_display_(((frame[0], frame[1]), (frame[2], frame[3])), False)
                view._ts_scale = scale
                done["frame"] = frame
            if want["shown"] and not done.get("shown"):
                panel.orderFrontRegardless()
                done["shown"] = True
            elif not want["shown"] and done.get("shown"):
                panel.orderOut_(None)
                done["shown"] = False
            if not held:
                point = (int(math.floor(pointer_pt[0] * scale)), int(math.floor(pointer_pt[1] * scale)))
                ignore = not (want["shown"] and takes_at(point, want["origin"], want["takes"]))
                if ignore != done.get("ignore"):
                    panel.setIgnoresMouseEvents_(ignore)
                    done["ignore"] = ignore
        if cursor != self._cursor_set and not self._applied["lettering"].get("ignore", True):
            getattr(appkit.NSCursor, CURSORS.get(cursor, "arrowCursor"))().set()
            self._cursor_set = cursor

    # ------------------------------------------------------------------ the window thread's side of it
    def _want(self, name: str, **changes: Any) -> None:
        """(the window thread) What the window *name* is to show changed: the main thread applies it (`_schedule`)."""
        with self._ui_lock:
            self._wants[name].update(changes)
        self._schedule()

    def _schedule(self) -> None:
        """(any thread) The main thread asked to apply what was decided (`_apply`), once until it has."""
        with self._ui_lock:
            if self._ui_scheduled or self._closed or self._caller is None:
                return
            self._ui_scheduled = True
        try:
            with _pool(self._ns):
                self._caller.performSelectorOnMainThread_withObject_waitUntilDone_("taslationApply:", None, False)
        except Exception:  # noqa: BLE001 - (asked again at the next change)
            with self._ui_lock:
                self._ui_scheduled = False

    def _image_of(self, bgra: np.ndarray) -> Any:
        """A CGImage of the picture *bgra* (a copy of its bytes, `quartz.image_of`) as pyobjc's object, which keeps it
        while a window shows it; None where it cannot be made."""
        made = quartz.image_of(bgra)
        if not made:
            return None
        try:
            return self._ns.objc.objc_object(c_void_p=ctypes.c_void_p(made))
        finally:
            quartz.release_image(made)  # (pyobjc's object holds its own reference)

    def _took(self, side: str, kind: int, x: int, y: int, button: int, flags: int) -> None:
        """(the main thread, `_took` of the module) A press, a release or a drag on the window *side* (its picture's
        pixels), queued for the window thread, which looks at once."""
        self._events.append((side, int(kind), int(x), int(y), int(button), int(flags)))
        self._poke()

    # ------------------------------------------------------------------ the window's thread
    def _run(self) -> None:
        self._ready.set()
        stream.add_listener(self._on_frame)
        try:
            while not self._stop.is_set():
                self._wait()
                self._pump()
                try:
                    self._step()
                except Exception as e:  # noqa: BLE001 - one look's fault: noted, the next look goes on
                    self.counts["errors"] += 1
                    self._note("error", why=type(e).__name__)
        finally:
            stream.remove_listener(self._on_frame)
            self._key_tick(0)
            self._action_keys.close()  # (its own tap ended, if it had one)
            self._edit_cancel("closed")
            self._hide("closed")
            self._panes_hide("closed")
            with self._ui_lock:
                for want in self._wants.values():
                    want.update(shown=False, takes=())
            self._schedule()

    def _poke(self) -> None:
        """(any thread) The window thread looks again at once: its event set (`_wait`). Nothing is posted to a window
        (Windows' own posts a message to its window as well)."""
        self._wake.set()

    def _wait(self) -> None:
        """Until something is to be looked at, LOOK_S at the most: the event (`_poke`: a frame, a change
        of the Tk thread's, the viewer moved, or an event of the pointer's queued by the main thread - a press, a drag,
        a release -, which `_pump` takes at once after it, so that a drag follows the pointer at once)."""
        if not self._events:
            self._wake.wait(LOOK_S)
        self._wake.clear()

    def _pump(self) -> None:
        """The presses, releases and drags queued since the last call: a side pane's (`_pane_event`), the lettering's
        while editing (`_edit_event`); then the keys of the actions pressed (`keys.ActionKeys.presses`), each the hot
        key it is (`_hot_key`, Windows' own: kept for the Tk thread)."""
        while True:
            try:
                side, kind, x, y, button, flags = self._events.popleft()
            except IndexError:
                break
            if side == "lettering":
                self._edit_event(kind, x, y, button, flags)
            elif side in PANES:
                self._pane_event(side, kind, x, y, button)
        for ident in self._action_keys.presses():
            self._hot_key(ident)

    def _pane_event(self, side: str, kind: int, x: int, y: int, button: int) -> None:
        """A press or a release of *button* at (*x*, *y*) on the side pane *side*: a press of any button (the wheel
        too) first makes the viewer the window in front where Windows' rule says so (`_wake_viewer`); a release of
        the first button pressed on the pane, within the part of it that takes the pointer, is a click
        (`take_clicks`)."""
        if kind == PRESS:
            self._wake_viewer("pane")
        if button != FIRST_BUTTON or kind == MOVE:
            return
        if kind == PRESS:
            self._pane_pressed[side] = time.monotonic()
            return
        pressed = self._pane_pressed.pop(side, None)
        if pressed is not None and any(b[0] <= x < b[2] and b[1] <= y < b[3] for b in self._pane_input.get(side, ())):
            self._clicked(side, x, y)

    def _wake_viewer(self, why: str) -> bool:
        """(the window's thread: a press of the person's on the lettering's window while editing, or on a side pane)
        The viewer's window made the window in front when Windows' own rule says so (`wakes_viewer`; the windows in
        front read with `desktop.front_facts`), before the press does what it does: asked of the Accessibility API
        (`desktop.give_foreground` without its wait), the press not held for it. Counted ("woke"; "woke_failed" where
        it could not be asked - no Accessibility permission, the viewer minimised) and noted. Whether it was asked
        for."""
        viewer = self._viewer
        if not viewer:
            return False
        try:
            front = desktop.foreground_window()
            pid, tops = desktop.front_facts(front) if front else (0, ())
            own = self.own_windows() | ({self._root} if self._root else set())
            if not wakes_viewer(front, pid, tops, viewer, os.getpid(), own):
                return False
            ok = desktop.give_foreground(viewer, wait=False)
        except (OSError, CaptureError):
            ok = False
        self.counts["woke" if ok else "woke_failed"] += 1
        self._note("woke", why=why, ok=int(bool(ok)))
        return True

    def _edit_event(self, kind: int, x: int, y: int, button: int, state: int) -> None:
        """(the window's thread, `_pump`) A press, a release or a drag (*kind*) at (*x*, *y*) in the lettering's window,
        which takes the pointer while editing (X11's `_edit_event`, Windows' `_edit_message`; nothing while it does
        not): the first button's press takes hold of a box or of the empty ground (`_edit_press`; Shift held,
        *state*, adds to the choice), the drags follow it (`_edit_move`), its release ends it (`_edit_release`); the
        second button's press gives a press up, and a region to add too; the middle button and the wheel do nothing.
        Then the cursor says what a press there does (`_set_cursor`)."""
        if not self._edit_takes:
            return
        point = (int(x), int(y))
        if kind == MOVE:
            self._edit_move(point)
        elif kind == PRESS:
            woke = self._wake_viewer("press")
            if button == FIRST_BUTTON:
                self._up_since = None
                self._edit_press(point, bool(state & SHIFT), woke)
            elif button == SECOND_BUTTON:
                marks = self._marks_live
                self._edit_cancel("right")
                if marks is not None and marks.adding:
                    self._add_given_up(marks)
        elif kind == RELEASE and button == FIRST_BUTTON:
            self._edit_release(point)
        self._set_cursor()

    # ---------------------------------------- what macOS answers and does for the window (Windows': the base class's)
    def _window_of(self, viewer: int) -> quartz.Window | None:
        looked, self._looked = self._looked, None
        if looked is not None and looked[0] == viewer:
            return looked[1]
        return quartz.window(int(viewer))

    def _viewer_state(self, viewer: int) -> str:
        w = quartz.window(int(viewer))
        self._looked = (viewer, w)  # (this look's `_viewer_boxes` takes it)
        if w is None:
            return "gone"
        return "" if w.onscreen else "minimised"

    def _scale_of(self, bounds: quartz.Box) -> float:
        """The backing scale of the display that holds most of a window of *bounds* (the displays asked at most once
        in DISPLAYS_S)."""
        now = time.monotonic()
        if now - self._displays[0] >= DISPLAYS_S:
            self._displays = (now, list(quartz.displays() or []))
        display = quartz.display_for(bounds, self._displays[1])
        return float(display.scale) if display is not None and display.scale > 0 else 1.0

    def _viewer_boxes(self, viewer: int) -> tuple[tuple[int, int, int, int], st.Box]:
        """(the client area: x, y, width, height; the frame bounds) in the layer's space: all of the window - macOS
        draws no frame round it -, its points times its display's backing scale, which this look makes the space's
        (`space_scale`)."""
        w = self._window_of(viewer)
        if w is None:
            raise CaptureError(Message("viewer.gone"))
        scale = self._scale_of(w.bounds)
        self._scale = _space[0] = scale
        box = pixel_box(w.bounds, scale)
        return (box[0], box[1], box[2] - box[0], box[3] - box[1]), box

    def _peek(self, viewer: int) -> Any:
        return stream.peek(viewer)

    def _cursor(self) -> tuple[int, int] | None:
        at = quartz.pointer()
        if at is None:
            return None
        return int(math.floor(at[0] * self._scale)), int(math.floor(at[1] * self._scale))

    def _button(self) -> bool:
        return button_down()

    def _in_front(self, viewer: int) -> bool:
        return viewer_in_front(viewer)

    def _dpi_of(self, viewer: int) -> int:
        del viewer
        return int(round(st.BASE_DPI * self._scale))

    KEY_ERRORS = "macOS"  # (`_hold_key`'s log: "macOS -1", a key no Mac's key stands for: `keys.NO_KEY`)

    def _hot_keys_here(self) -> bool:
        """(the keys of the actions on the page are held by the event tap: see the module)"""
        return True

    def _key_tick(self, viewer: int) -> None:
        """Windows' `_key_tick`, the viewer's process told to the keys held first (`keys.ActionKeys.watch`): a key is
        taken only on its way to that process."""
        self._action_keys.watch(viewer)
        super()._key_tick(viewer)

    def _take_key(self, ident: int, mods: int, vk: int) -> int | None:
        """The key of the action *ident* (*vk* with exactly *mods*: RegisterHotKey's, `ui.shortcuts.hot_key_spec`)
        made TASlation's: held in the layer's `keys.ActionKeys`, whose event tap swallows it on its way to the viewer
        - Windows' hot key; held, as there, only while the viewer is in front (`_key_tick`). None where it was;
        `keys.NO_KEY` for a key no Mac's key of an action stands for (`keys.spec_key`)."""
        found = keys.spec_key(mods, vk)
        if found is None:
            return keys.NO_KEY
        self._action_keys.take(ident, *found)
        return None

    def _let_key(self, ident: int) -> None:
        """The key of the action *ident* let go of: the viewer's again."""
        self._action_keys.let(ident)

    def _covers_of(self, viewer: int, client: st.Box, hwnds: list[int]) -> list[st.Box]:
        return cover_rects(viewer, client, self.own_windows(), hwnds, self._scale)

    def _cover_facts(self, covering: tuple[tuple[int, st.Box], ...]) -> list[dict[str, Any]]:
        """Windows' `_cover_facts` with macOS's facts of each window (`cover_facts`; the viewer's process from the
        window server's list)."""
        viewer_pid = desktop.window_pid(self._viewer) if self._viewer else 0
        return [cover_facts(h, box, viewer_pid) for h, box in covering[:_windows.COVERS_TOLD]]

    def _surface(self, size: tuple[int, int]) -> tuple[int, np.ndarray]:
        width, height = size
        if self._picture is None or self._picture.shape[:2] != (height, width):
            self._picture = np.zeros((height, width, 4), np.uint8)
        return 0, self._picture

    def _free_dib(self) -> None:
        self._picture = None

    def _put(self, dc: int, pixels: np.ndarray, origin: tuple[int, int], size: tuple[int, int], first: bool,
             moved: bool) -> bool:
        """The lettering's window showing *pixels* at *origin* - the picture drawn before only moved (*moved*), else a
        new one (a CGImage of its bytes: the picture is drawn over at the next look) -, taking the pointer where
        editing says (`_edit_input`; nowhere else)."""
        del dc, first
        shown = self._wants["lettering"]
        if moved and shown["shown"] and tuple(shown["size"]) == tuple(size):
            self._want("lettering", origin=tuple(origin), scale=self._scale, takes=self._edit_input)
            return True
        image = self._image_of(pixels)
        if image is None:
            return False
        self._image_serial += 1
        self._want("lettering", shown=True, image=image, image_serial=self._image_serial, origin=tuple(origin),
                   size=tuple(size), scale=self._scale, takes=self._edit_input)
        return True

    def _unput(self) -> None:
        self._want("lettering", shown=False, takes=())

    def _pane_put(self, side: str, hwnd: int, bgra: np.ndarray, at: tuple[int, int], size: tuple[int, int],
                  new: bool, first: bool) -> None:
        """The side pane *side* showing *bgra* at *at* (the same picture moved, where not *new*), taking the pointer on
        its opaque pixels (the left one, `alpha_boxes`) or on the plates the Tk thread named with it (the right one)."""
        del hwnd, first
        if not new and self._wants[side]["shown"]:
            self._want(side, origin=tuple(at), scale=self._scale)
            return
        if side == "left":
            takes = tuple(alpha_boxes(bgra))
        else:  # (the plates of the picture the Tk thread handed with it)
            want = self._pane_want.get(side)
            takes = tuple(want[3]) if want is not None and want[1] is bgra else ()
        image = self._image_of(bgra)
        self._pane_input[side] = takes
        self._image_serial += 1
        self._want(side, shown=image is not None, image=image, image_serial=self._image_serial, origin=tuple(at),
                   size=tuple(size), scale=self._scale, takes=takes)

    def _pane_unput(self, side: str, hwnd: int) -> None:
        del hwnd
        self._want(side, shown=False, takes=())
        self._pane_pressed.pop(side, None)

    def _right_plates(self, point: tuple[int, int] | None, panes: dict[str, Any], held: bool = False) -> None:
        """(every look) Where each window takes the pointer is the main thread's to apply (`_apply`): asked again when
        the pointer or the button changed since the look before (the monitors of the pointer's moves tell it at once
        besides)."""
        del panes
        now = (point, bool(held))
        if now != self._last_pointer:
            self._last_pointer = now
            self._schedule()

    def _right_take(self, takes: bool) -> None:
        """(as `_right_plates`: the right pane's plates are told with its picture, `_pane_put`)"""

    def _mouse_take(self, wanted: bool) -> None:
        """(`_edit_take`) Editing: the lettering's window takes the pointer where its picture is not clear, told with
        each picture (`_draw`, `_put`); not editing: nowhere again, at once."""
        if wanted:
            return
        self._edit_input = ()
        self._want("lettering", takes=())

    def _draw(self, chosen: st.PatchSet | None, shown: tuple[int, ...], origin: tuple[int, int],
              size: tuple[int, int], seq: int, compare_ms: float, seen: st.Seen,
              edit: tuple[Any, ...] | None = None, edit_key: Any = None) -> None:
        """Windows' own drawing; while editing (*edit*: `edit_compose`'s, its holes the seventh) the lettering's window
        takes the pointer all over the page but the holes (`edit_input`), told with the picture (`_put`)."""
        self._edit_input = tuple(edit_input(size, edit[6])) if edit is not None and self._edit_takes else ()
        super()._draw(chosen, shown, origin, size, seq, compare_ms, seen, edit, edit_key)

    def _edit_held(self) -> None:
        """(every look) A press the window holds while the button has been up for EDIT_HELD_S is given up (Windows'
        own check): the release may still be on its way from the window server to the main thread - its events are
        taken first (`_pump`), and a release that comes within EDIT_HELD_S ends the press as it should."""
        if self._press is None:
            self._up_since = None
            return
        self._pump()
        if self._press is None:
            return
        if button_down():
            self._up_since = None
            return
        now = time.monotonic()
        if self._up_since is None:
            self._up_since = now
        elif now - self._up_since >= EDIT_HELD_S:
            self._up_since = None
            self._edit_cancel("let go elsewhere")

    def _set_cursor(self) -> None:
        """The cursor over the page while editing (`_cursor_name`, Windows' own: `CURSORS`), set by the main thread."""
        name = self._cursor_name()
        with self._ui_lock:
            changed = name != self._cursor_wanted
            self._cursor_wanted = name
        if changed:
            self._schedule()

    def _step(self) -> None:
        """Windows' look; while editing, the cursor said anew at its end (the boxes under the pointer may be others)."""
        super()._step()
        if self._edit_takes:
            self._set_cursor()

    def _sizing_tick(self, viewer: int, point: tuple[int, int] | None, held: bool, bounds: st.Box) -> bool:
        """Whether the viewer's window is being sized with the pointer, as Windows' tells it: the button pressed within
        SIZING_IN_PX of its frame's edge (`on_frame_edge`, as the first look that finds the button down finds the
        pointer; never in full screen) and held since. Meanwhile the side panes hide (`_step`); they come back with
        the release, at once."""
        if not held:
            if self._sizing:
                self._sizing = False
                self._geometry = None  # (the next look places the panes again, whatever else changed)
                self._note("sizing", on=0)
        elif not self._was_held:
            self._sizing = (on_frame_edge(point, bounds, st.scaled(SIZING_IN_PX, self._dpi))
                            and not desktop.is_fullscreen(viewer))
            if self._sizing:
                self._note("sizing", on=1)
        self._was_held = held
        return self._sizing


def _wanted() -> dict[str, Any]:
    """What a window is to show before anything was decided: nothing."""
    return {"shown": False, "image": None, "image_serial": 0, "origin": (0, 0), "size": (1, 1), "scale": 1.0,
            "takes": ()}
