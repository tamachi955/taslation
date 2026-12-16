"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: what a Linux Wayland session gives TASlation, compositor by compositor,
found on GitHub's Ubuntu runners in a headless session of the job's own (.github/workflows/wayland-probe.yml; never
shipped, and `run` refuses anywhere but on GitHub's Linux runners).

    python3 tools/wayland_probe.py run --compositor sway --out DIR [--deadline 420] [--label NAME]
                                                                  # inside dbus-run-session; NAME: the job's own
    python3 tools/wayland_probe.py table --in DIR                                       # the jobs' reports side by side

The questions are those of a Wayland port (docs/DEVELOPMENT.md, "Other operating systems: where the port stands",
stage 4): the X11 port reads another program's window, lays an override-redirect ARGB window with an input region
over it and takes the turn keys by grabs - none of which a Wayland compositor gives a client. So, for sway (wlroots),
weston, GNOME Shell (Mutter) and KWin as Ubuntu 24.04's archive has them, and KWin 6 as Ubuntu 26.04's has it (in a
container of the official ubuntu:26.04 image):

* does the compositor start headless on the runner, which versions, which globals it advertises to an ordinary client
  (layer shell, foreign toplevels, image capture, screencopy, ...), the seat's capabilities and the outputs; KWin is
  started in up to two ways (with XWayland, without glamor; without XWayland) until one answers a Wayland client and
  goes on answering, and where one does not, the end of its log, the processes and the stuck KWin's thread stacks
  (gdb) are printed in the job's log (``wayland-log: ...``);
* which portals answer on the session bus and what they say they can do (ScreenCast's source types, cursor modes and
  version - restore tokens since 4 -, GlobalShortcuts, RemoteDesktop, InputCapture, Screenshot), and what a screen
  cast, a non-interactive screenshot and a shortcut binding do when no person is there: the request is left waiting,
  the screen is looked at while it waits (the consent dialog, if one comes), and it is closed - nothing answers it;
* where an XWayland window of the X11 layer's kind is drawn over a native Wayland window - a Tk override-redirect
  window (opaque, its input region the left half), the X11 port's own overlay (`taslation.capture.x11.overlay`: ARGB,
  its right half clear, no input region), a Tk override-redirect window at whole-window opacity 0.5 - and a
  layer-shell surface (GTK 3 with gtk-layer-shell, overlay layer, empty input region) where the compositor has the
  protocol: under a maximised native window, under a full-screen one, and after the X windows are raised again; at
  which coordinates (each colour's box in the screenshot), and on sway at an output scale of 1.5 too; and, once the
  native window is closed, override-redirect windows with an empty input region over a managed XWayland window (XD,
  a Tk window, and XE, the X11 port's own overlay, over the XViewer: the X11 port as it is, with a viewer that is an
  XWayland window too);
* whether a press on the clear or unshaped parts goes through to the window under them (sway: its own seat command,
  a virtual pointer of wlroots' protocol giving the seat its pointer; GNOME: Mutter's own remote-desktop interface;
  KWin: its fake-input protocol, whose description names testing as its purpose) - before any portal request, on the
  probe's own windows alone. A control press on every window first (each must take a press where nothing lies over
  it); then each press is moved to, held, looked at and let go: who said they got it, whether XWayland's own pointer
  was there and held its button (XQueryPointer: the press reached XWayland - and, taken by no X window of the
  probe's, went to the root -, or it did not: a Wayland client's or the compositor's), and on GNOME the actor Mutter
  itself picks at the point (the compositor's answer, through Shell.Eval). Where the overlay lets presses through, its
  input region is also changed while it is shown (`take`, as the window's editing does), each time followed by one of
  the ways of making XWayland commit the window's surface anew (`TAKE_WAYS`; on GNOME with the time until Mutter's own
  pick follows), and the presses repeated; then a second overlay that takes the pointer from its first showing is
  shown and hidden;
* on GNOME through Mutter's own screen-cast interface, on KWin through its own screencast protocol (both test-only
  here, never the application's way: Mutter's is private, KWin's a restricted global offered by its test switch), a
  stream of the monitor and one of the native window at once: whether the window's place can be found by matching its
  frame inside the monitor's while the X layer covers a part of it (the offset found against the compositor's word,
  the time it took), how many frames come a second while the window's content changes and while it is still, how
  long after a change of the content its frame comes; the window stream's frame full screen, maximised and as a
  normal window - its size against the output's, where the window's plain colour lies in it, the crop the stream
  gives - against the compositor's frame and buffer rects; whether the X layer is in the monitor's frames and kept
  out of the window's (read at known points); and, with XD and XE over the XViewer, whether they are in the
  XViewer's own window stream;
* what the X11 port's own code sees under XWayland (`taslation.capture.x11.desktop`: the windows listed, an XWayland
  "viewer"'s own pixels while a full-screen native window covers it, the window in front, a copy of the root, the
  compositing manager's selection, the work area);
* whether a window's frames reach a Python process through PipeWire, and in which size and format: Mutter's own
  screen-cast interface for one window (GNOME; also an XWayland window) and for an area, the portal's monitor stream
  on sway (xdg-desktop-portal-wlr set to choose without a chooser: its documented `chooser_type=none`; the probe
  starts it itself with its own log, printed where the request is refused with what wlr-screencopy offers for a
  frame, and looks for the layer-shell surface in the frame), read by a
  gst-launch-1.0 helper (pipewiresrc) and by a Python process of the probe's own with GStreamer's appsink through
  PyGObject (`child-frames`: every frame's arrival and the colour at given points); a portal frontend some program had
  the bus start before the bus's activation environment was set is replaced by one started with it (`--replace`);
* where the compositor has wlr-layer-shell, the product's candidate for the layer (`WaylandLayer`: a layer surface of
  a pure-Python client of the probe's own in the shape of the X11 port's overlay - its picture in a memory file shared
  with the compositor, its input region, its pointer events), as R over the maximised native window: where it is
  drawn, presses through it with its input region empty and taken by it where its region covers them (changed while
  shown), moved, hidden and shown again; and what a layer surface anchored to every edge is given (exclusive zone 0
  and -1) without a panel and with stand-in panels - a layer-shell one at the top, then at the bottom; on KWin a
  window of plasma-shell's panel role - against the maximised window's frame and, on KWin, its window stream;
* the keys (sway: wlroots' virtual-keyboard protocol; GNOME and KWin: their test-only input's keyboard) while the
  native window has the keyboard's focus: whether the X11 layer's root grabs of F9 and Ctrl+F9 get any; and a layer
  surface asking for the keyboard - exclusive, none, on demand before and after a press on it -;
* over the full-screen native window: an X pane moved over the layer-shell surface (which is drawn over which), and
  what is still drawn over the window after a press on it; in the window streams, what lies over the window (the X
  layer, the layer-shell surface) read in the window's own frame;
* last, the session ended and the compositor started again with two outputs (weston aside): the native window full
  screen on each, which output a layer surface given none is put on and one given the second, the monitor streams'
  sizes; on sway, where the job made a render node (vgem: a try), this session draws with wlroots' GL renderer on it
  and asks again what wlr-screencopy offers and what the portal's stream gives. Its facts are named "two outputs:
  ...".

A restore token of the ScreenCast portal (a person's consent kept for the next session) cannot be had without a
person, so none is tried for: the request is made, left waiting and closed, as every consent dialog is.

Each fact is printed as it is found, as ``wayland: <compositor> <topic>: <result>``, and kept with its details in
DIR/wayland_probe_<compositor>.json, written again after each fact; DIR/table.md has the job's table, `table` sets
the jobs' side by side. A step that cannot run says why and the run goes on: `run` ends with 0 whatever it found (2
only for an error of the probe's own outside its steps), and a deadline (`--deadline`) writes the report, names the
step it cut and ends the run when something hangs - every process of the probe's killed, nothing waited for. Each
step is said as it starts (``wayland-step: ...``). What could hang the probe's own process is kept out of it: the X
side (Xlib calls have no time limit) is asked of the X child, the frames are read by children, each waited for a
bounded time.

What it never does: run anywhere but in its own workflow on GitHub's Linux runners (`on_its_runner`: GITHUB_ACTIONS
and GITHUB_WORKFLOW say so), touch a display or a bus it did not start, answer or get around a consent dialog. Input
(presses of the first button, the keys F9 and Ctrl+F9, nothing else) is sent only into the compositor the probe
itself started, headless, onto the probe's own windows and before any portal request: on sway through wlroots'
virtual-pointer and virtual-keyboard protocols on the probe's own socket and sway's seat command on its own IPC
socket, on GNOME through Mutter's remote-desktop D-Bus interface once the bus name is seen to belong to the probe's
own gnome-shell, on KWin through its fake-input protocol; the second session gets none. Test-only switches, each named
in the fact it serves: GNOME Shell's --unsafe-mode (Shell.Eval for the windows' places and Mutter's pick,
Shell.Screenshot, Introspect: what a normal program is refused, which the last step of the first session checks with
the mode turned off), KWin's KWIN_SCREENSHOT_NO_PERMISSION_CHECKS (its ScreenShot2 interface for the probe's
screenshots) and KWIN_WAYLAND_NO_PERMISSION_CHECKS (the restricted globals - fake input, screencast, plasma shell -
offered to the probe without a desktop file). The pictures kept (DIR/shots) are of the probe's own headless session:
its windows, the compositor's own panel and the portals' dialogs.

Standard library, and what Ubuntu's archive gives: PyGObject (Gio for D-Bus, GTK 3, gtk-layer-shell, GStreamer), Tk,
NumPy and Pillow (for the X side, which imports the X11 port's modules from this checkout, and for the pictures). A
minimal Wayland client of its own (`Wire`, the wire protocol over the compositor's socket, descriptors passed beside
the messages) lists the globals, the seat and the outputs, makes the virtual pointer and the virtual keyboard, the
layer surfaces (`WaylandLayer`) and KWin's stand-in panel (`PlasmaPanel`)."""

from __future__ import annotations

import argparse
import array
import json
import os
import re
import select
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve()
ROOT = HERE.parent.parent
SCHEMA = 1

WORKFLOW_NAME = "Wayland probe"  # .github/workflows/wayland-probe.yml's `name`: GITHUB_WORKFLOW in its jobs
COMPOSITORS = ("sway", "weston", "gnome", "kwin")
# The run's own deadline (seconds): round 5's runs took 22 s (weston) to 140 s (KWin 5.27) on the runners, before
# round 6's steps and its second session; the workflow's job ends at 15 minutes whatever happens (the container's
# at 20), its packages taking one to three, now and then more, sway's render node at most two more
DEADLINE_S = 400.0
DESKTOP_NAMES = {"sway": "sway", "weston": "weston", "gnome": "GNOME", "kwin": "KDE"}  # XDG_CURRENT_DESKTOP
SOCKET = "wayland-probe"  # the Wayland socket's name where the compositor takes one
WIDTH, HEIGHT = 1280, 1024  # the headless output
NATIVE_TITLE, NATIVE_APP_ID = "WaylandProbe Native", "waylandprobe-native"
VIEWER_TITLE = "WaylandProbe XViewer"  # a managed XWayland window standing in for a viewer under XWayland
LAYER_TITLE = "WaylandProbe Layer"
BTN_LEFT = 0x110  # evdev's first button (linux/input-event-codes.h)
# the keys the key test sends - evdev's (linux/input-event-codes.h) -, F9's X keysym (X11/keysymdef.h), X's Control
KEY_LEFTCTRL, KEY_F9 = 29, 67
XK_F9, CONTROL_MASK = 0xFFC6, 1 << 2
SECOND = (1024, 768)  # the second output of the second session (`two_outputs`): its size tells it from the first

# The colours of the probe's own windows (RGB) and where they are, in the output's logical coordinates at scale 1:
# (x, y, width, height). XA: a Tk override-redirect window, opaque, taking the pointer on its left half alone (Shape's
# input region); XB: the X11 port's overlay (an ARGB override-redirect window), its left half opaque, its right half
# clear, no input region; XC: a Tk override-redirect window at whole-window opacity 0.5 (_NET_WM_WINDOW_OPACITY); L: a
# layer-shell surface on the overlay layer with an empty input region; XViewer: a managed XWayland window; R: the
# probe's own layer-shell client (`WaylandLayer`, the product's candidate), its left half opaque, its right half
# clear; K: one of it asking for the keyboard (`keys_test`).
GREEN, RED, BLUE = (0, 200, 0), (255, 0, 0), (0, 0, 255)
MAGENTA, YELLOW, CYAN, WHITE = (255, 0, 255), (255, 255, 0), (0, 255, 255), (255, 255, 255)
ORANGE, PURPLE = (255, 128, 0), (128, 0, 255)
RECTS = {"XA": (100, 100, 300, 200), "XB": (500, 100, 300, 200), "XC": (100, 420, 300, 200),
         "L": (500, 420, 300, 200), "XViewer": (900, 120, 300, 200), "R": (100, 700, 360, 200),
         "K": (560, 700, 200, 120)}
XC_ALPHA = 0.5
XC_OVER_GREEN = tuple(round(m * XC_ALPHA + g * (1 - XC_ALPHA)) for m, g in zip(MAGENTA, GREEN))
PALETTE = {"green (native)": GREEN, "red (XA)": RED, "blue (XB)": BLUE, "magenta (XC opaque)": MAGENTA,
           "yellow (layer)": YELLOW, "cyan (XViewer)": CYAN, "XC blended over green": XC_OVER_GREEN,
           "white (XD)": WHITE, "orange (raw layer)": ORANGE, "purple (keys layer)": PURPLE, "black": (0, 0, 0)}
# the largest distance (per channel) at which a pixel is named after a colour of `PALETTE`: the probe's fills are
# exact, and a blend done otherwise than linearly in sRGB values (a compositor's gamma-correct blending) is told by its
# numbers ("other (...)") rather than taken for the blend or for grey
NEAR = 24


def _centre(rect: tuple[int, int, int, int], part: str = "") -> tuple[int, int]:
    x, y, w, h = rect
    if part == "left":
        return x + w // 4, y + h // 2
    if part == "right":
        return x + 3 * w // 4, y + h // 2
    return x + w // 2, y + h // 2


# where each part of the screen is looked at: (point, the colour where everything is drawn as asked)
SAMPLES: dict[str, tuple[tuple[int, int], tuple[int, int, int]]] = {
    "native": ((1000, 760), GREEN),
    "XA-left": (_centre(RECTS["XA"], "left"), RED),
    "XA-right": (_centre(RECTS["XA"], "right"), RED),
    "XB-left": (_centre(RECTS["XB"], "left"), BLUE),
    "XB-right": (_centre(RECTS["XB"], "right"), GREEN),  # (clear: the native window under it)
    "XC": (_centre(RECTS["XC"]), XC_OVER_GREEN),
    "L": (_centre(RECTS["L"]), YELLOW),
}
# The press test over the native window, in its order: (name, point, who should get it where the input regions are
# honoured). A control press on every window first - where nothing lies over it, it must take the press, or nothing
# after says anything -, then the presses on the parts that take no pointer. (The XViewer's first: a press on the
# native window raises it over the XViewer, a managed window too.)
CONTROL_VIEWER = (RECTS["XViewer"][0] + RECTS["XViewer"][2] * 5 // 6, RECTS["XViewer"][1] + RECTS["XViewer"][3] // 2)
PRESSES: tuple[tuple[str, tuple[int, int], str], ...] = (
    ("control: XViewer", CONTROL_VIEWER, "XViewer"),
    ("control: XA's input half", SAMPLES["XA-left"][0], "XA"),
    ("control: XC", SAMPLES["XC"][0], "XC"),
    ("control: native", SAMPLES["native"][0], "native"),
    ("XA's other half (no input region there)", SAMPLES["XA-right"][0], "native"),
    ("XB's opaque half (input region empty)", SAMPLES["XB-left"][0], "native"),
    ("XB's clear half (input region empty)", SAMPLES["XB-right"][0], "native"),
    ("L (layer-shell, input region empty)", SAMPLES["L"][0], "native"),
)
# ... then the X11 port's overlay taking the pointer on its left half while shown (`Overlay.take`, as the window's
# editing does) and letting it go again, each time followed by one of these ways of making XWayland commit the window's
# surface anew - Mutter applies an XWayland window's input shape to its pick when the surface commits
# (meta_xwayland_surface_sync_actor_state), not when the shape changes (round 2: XB's change after it was shown was
# never applied) -; then a second overlay whose input region is set before it is first shown, shown and hidden
TAKE_WAYS: dict[str, str] = {
    "none": "nothing more",
    "clear1": "one pixel painted again (XClearArea)",
    # (round 3: after a repaint Mutter's pick followed, yet the press - the pointer not moved since - went to the
    # native window: the pointer's focus is picked again when it moves. A person moves it to what they click)
    "clear1-moved": "one pixel painted again (XClearArea), then the pointer moved",
    "clear": "the whole window painted again (XClearWindow)",
    "nudge": "resized by a pixel and back",
    "remap": "unmapped and mapped again",
}
# Over the XViewer once the native window is closed (`x_over_x`): XD, a Tk override-redirect window whose input region
# is made empty once it is shown, over its left third; XE, the X11 port's own overlay (its input region empty from
# before it is shown, as the overlay makes it), over its middle third; its right third is the control.
XD_PART, XE_PART = (0, 3), (1, 3)  # (which third of the XViewer, of how many)
# Over the full-screen native window (`panes_over_full`): XB moved so that its opaque half lies over L's right part;
# where both lie, a point of XB's outside L and one of L's that XB leaves free
OVERLAP_AT, OVERLAP_POINT, XB_ALONE, L_FREE = (650, 470), (725, 545), (725, 645), (575, 520)
# The content a native window shows for the stream measures (`child_native`): "pattern", blocks of seeded colours that
# a match can find; "count", one colour that names the count of the change (red = the count, green and blue fixed).
PATTERN_SEED, PATTERN_BLOCK = 1913, 16
COUNT_GB = (64, 160)
ANIMATE_S, ANIMATE_FPS, STILL_S = 3.0, 30, 2.5

# the globals of interest, by the name a compositor advertises them under
INTERESTING = {
    "zwlr_layer_shell_v1": "layer shell (wlr)",
    "zwlr_foreign_toplevel_manager_v1": "foreign toplevels (wlr)",
    "ext_foreign_toplevel_list_v1": "foreign toplevel list (ext)",
    "ext_image_copy_capture_manager_v1": "image copy capture (ext)",
    "ext_output_image_capture_source_manager_v1": "output capture source (ext)",
    "ext_foreign_toplevel_image_capture_source_manager_v1": "toplevel capture source (ext)",
    "zwlr_screencopy_manager_v1": "screencopy (wlr)",
    "zwlr_export_dmabuf_manager_v1": "export dmabuf (wlr)",
    "zwlr_virtual_pointer_manager_v1": "virtual pointer (wlr)",
    "zwp_virtual_keyboard_manager_v1": "virtual keyboard",
    "org_kde_plasma_window_management": "plasma window management (KDE, restricted)",
    "zkde_screencast_unstable_v1": "screencast (KDE, restricted)",
    "org_kde_kwin_fake_input": "fake input (KDE, restricted)",
    "org_kde_plasma_shell": "plasma shell (KDE)",
    "hyprland_toplevel_export_manager_v1": "toplevel export (Hyprland)",
    "zcosmic_toplevel_info_v1": "toplevel info (COSMIC)",
    "weston_capture_v1": "output capture (weston, --debug)",
    "zxdg_output_manager_v1": "xdg output",
    "wp_fractional_scale_manager_v1": "fractional scale",
    "wp_security_context_manager_v1": "security context",
    "xwayland_shell_v1": "xwayland shell (Xwayland only)",
    "zwp_xwayland_keyboard_grab_manager_v1": "xwayland keyboard grab",
    "gtk_shell1": "gtk shell (GNOME)",
    "ext_idle_notifier_v1": "idle notifier (ext)",
    "zwp_keyboard_shortcuts_inhibit_manager_v1": "keyboard shortcuts inhibit",
}

PORTAL_NAME, PORTAL_PATH = "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop"
PORTAL_PROPERTIES = {
    "org.freedesktop.portal.ScreenCast": ("version", "AvailableSourceTypes", "AvailableCursorModes"),
    "org.freedesktop.portal.RemoteDesktop": ("version", "AvailableDeviceTypes"),
    "org.freedesktop.portal.GlobalShortcuts": ("version",),
    "org.freedesktop.portal.InputCapture": ("version", "SupportedCapabilities"),
    "org.freedesktop.portal.Screenshot": ("version",),
    "org.freedesktop.portal.Settings": ("version",),
}
SC = "org.freedesktop.portal.ScreenCast"
MONITOR, WINDOW, VIRTUAL = 1, 2, 4  # ScreenCast's source types
HIDDEN, EMBEDDED, METADATA = 1, 2, 4  # its cursor modes
PERSIST_UNTIL_REVOKED = 2
WAIT_FOR_A_PERSON_S = 20.0  # how long a portal request that may show a dialog is left waiting before it is closed

MUTTER_SC = ("org.gnome.Mutter.ScreenCast", "/org/gnome/Mutter/ScreenCast", "org.gnome.Mutter.ScreenCast")
MUTTER_RD = ("org.gnome.Mutter.RemoteDesktop", "/org/gnome/Mutter/RemoteDesktop", "org.gnome.Mutter.RemoteDesktop")
SHELL = ("org.gnome.Shell", "/org/gnome/Shell", "org.gnome.Shell")
SHELL_SHOT = ("org.gnome.Shell.Screenshot", "/org/gnome/Shell/Screenshot", "org.gnome.Shell.Screenshot")
SHELL_INTROSPECT = ("org.gnome.Shell.Introspect", "/org/gnome/Shell/Introspect", "org.gnome.Shell.Introspect")
DISPLAY_CONFIG = ("org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig",
                  "org.gnome.Mutter.DisplayConfig")
KWIN_SHOT = ("org.kde.KWin", "/org/kde/KWin/ScreenShot2", "org.kde.KWin.ScreenShot2")
KWIN_SCRIPTING = ("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting")
# KWin's start: the time a way of starting it has to answer a Wayland client; its own switches that leave out what a
# test does not need (the screen locker, the global shortcuts, the activities: each of them talks to services over
# D-Bus as KWin starts), passed where its `--help` lists them; its log's categories
KWIN_GATE_S = 40.0
KWIN_SWITCHES = ("--no-lockscreen", "--no-global-shortcuts", "--no-kactivities")
KWIN_LOGGING = "kwin_core.debug=true;kwin_xwl.debug=true;kwin_scripting=true"

# GNOME Shell's Eval (unsafe mode): every window Mutter has, with its frame's place, its layer and its kind
GNOME_WINDOWS_JS = """global.get_window_actors().map(a => { const w = a.meta_window; const r = w.get_frame_rect();
const b = w.get_buffer_rect();
return {id: String(w.get_id()), title: w.get_title() || '', cls: w.get_wm_class() || '',
x11: w.get_client_type() === 1, or: (typeof w.is_override_redirect === 'function') ? w.is_override_redirect() : null,
layer: (typeof w.get_layer === 'function') ? w.get_layer() : null, full: w.is_fullscreen(), focus: w.has_focus(),
max: (typeof w.get_maximized === 'function') ? w.get_maximized()
     : ((typeof w.is_maximized === 'function') ? (w.is_maximized() ? 3 : 0) : null),
above: w.is_above(), x: r.x, y: r.y, w: r.width, h: r.height, bx: b.x, by: b.y, bw: b.width, bh: b.height}; })"""
# GNOME Shell's Eval: the actor Mutter picks for the pointer at a point (Clutter's pick, reactive actors only: 1 is
# CLUTTER_PICK_REACTIVE) - the window it belongs to and the actors' kinds up to it -, and where the pointer is
GNOME_PICK_JS = """(function (x, y) {
const a = global.stage.get_actor_at_pos(1, x, y); const chain = []; let win = null;
for (let b = a; b; b = b.get_parent()) {
  if (!win && b.meta_window) win = b.meta_window;
  if (chain.length < 4)
    chain.push(String(b.constructor.name || b) + (b.name ? ':' + b.name : ''));
}
const p = global.get_pointer();
return {window: win ? (win.get_title() || win.get_wm_class() || 'untitled') : null, chain: chain,
        pointer: [p[0], p[1]]};
})(%d, %d)"""
# (round 2 asked before the shell's start-up was over: the overview it shows at the end of it came after "hidden"; the
# hide is asked only once the start-up is over, so that it never meets the start-up's own animation of the overview -
# ci/linux-70's GNOME leg, which asked it from the start as every run had, never saw it hidden in 45 s, and the presses
# the see-through surface let through reached no window)
GNOME_OVERVIEW_JS = """(function () {
const starting = Main.layoutManager._startingUp;
if (!starting)
  Main.overview.hide();
return {starting: starting, visible: Main.overview.visible, moving: Main.overview.animationInProgress};
})()"""
# a KWin script (5.27 and 6): every window with its frame's place, and the stacking order, said by print()
KWIN_WINDOWS_JS = """(function () {
  var list = (typeof workspace.windowList === "function") ? workspace.windowList() : workspace.clientList();
  var out = [];
  for (var i = 0; i < list.length; i++) {
    var w = list[i]; var g = w.frameGeometry; var b = w.bufferGeometry || g;
    out.push({id: "" + w.internalId, title: "" + w.caption, cls: "" + w.resourceClass, pid: w.pid, x: g.x, y: g.y,
              w: g.width, h: g.height, bx: b.x, by: b.y, bw: b.width, bh: b.height, full: !!w.fullScreen,
              above: !!w.keepAbove, x11: !!(w.windowId && w.windowId > 0)});
  }
  print("WAYLANDPROBE-WINDOWS " + JSON.stringify(out));
  var order = workspace.stackingOrder || []; var names = [];
  for (var j = 0; j < order.length; j++) { names.push("" + order[j].caption); }
  print("WAYLANDPROBE-STACKING " + JSON.stringify(names));
})();
"""


def json_after(line: str, key: str) -> Any:
    """The JSON value printed after *key* on a line of a log, which may have quoted and escaped it (Qt's debug
    stream does); None where there is none."""
    text = line.split(key, 1)[1].strip() if key in line else ""
    for candidate in (text, text.replace('\\"', '"')):
        start = min((i for i in (candidate.find("["), candidate.find("{")) if i >= 0), default=-1)
        end = max(candidate.rfind("]"), candidate.rfind("}"))
        if start < 0 or end < start:
            continue
        try:
            return json.loads(candidate[start: end + 1])
        except json.JSONDecodeError:
            continue
    return None


# ---------------------------------------------------------------------------------------------- the report
class Report:
    """The facts of one job, in the order they were found, written after each (a run cut short keeps them)."""

    def __init__(self, compositor: str, out: Path) -> None:
        self.compositor, self.out = compositor, out
        self.facts: dict[str, dict[str, Any]] = {}
        self.lock = threading.Lock()
        self.started = time.time()
        self.doing = ""  # the step under way (`step`): what a deadline names
        self.prefix = ""  # put before every topic: the second session's facts ("two outputs: ...")
        out.mkdir(parents=True, exist_ok=True)

    def fact(self, topic: str, result: Any, **details: Any) -> None:
        topic = self.prefix + topic
        text = " ".join(str(result).split())
        print(f"wayland: {self.compositor} {topic}: {text}", flush=True)
        with self.lock:
            self.facts.pop(topic, None)  # (a fact found again goes to the end with its newest result)
            self.facts[topic] = {"result": text, **details}
            self.write()

    def write(self) -> None:
        data = {"schema": SCHEMA, "compositor": self.compositor, "seconds": round(time.time() - self.started, 1),
                "facts": self.facts}
        path = self.out / f"wayland_probe_{self.compositor}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1, default=str), "utf-8")
        tmp.replace(path)
        (self.out / "table.md").write_text(table({self.compositor: self.facts}), "utf-8")

    def cut(self, seconds: float) -> None:
        """(the deadline's thread) The fact that the run was cut, in the step under way, written whatever the other
        thread holds: the lock waited for a little, then the facts written as they are."""
        text = f"the run was cut after {seconds:g} s, in the step {self.doing or 'none'!r}; the facts so far are kept"
        print(f"wayland: {self.compositor} deadline: {text}", flush=True)
        got = self.lock.acquire(timeout=5)
        try:
            self.facts.pop("deadline", None)
            self.facts["deadline"] = {"result": text}
            self.write()
        finally:
            if got:
                self.lock.release()


def _cell(text: str, width: int = 160) -> str:
    text = " ".join(str(text).split()).replace("|", "/")
    return text if len(text) <= width else text[: width - 3] + "..."


def table(jobs: dict[str, dict[str, dict[str, Any]]]) -> str:
    """The facts of several jobs (compositor -> topic -> fact) as one Markdown table, a row a topic in the order they
    were first found, a column a compositor."""
    names = [c for c in COMPOSITORS if c in jobs] + sorted(c for c in jobs if c not in COMPOSITORS)
    topics: list[str] = []
    for name in names:
        topics += [t for t in jobs[name] if t not in topics]
    lines = ["| topic | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for topic in topics:
        cells = [_cell(jobs[name].get(topic, {}).get("result", "")) or "-" for name in names]
        lines.append(f"| {_cell(topic, 80)} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def step(rep: Report, topic: str, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """*fn* run; an exception of it is the fact *topic* (with its traceback), and the run goes on. The step is said
    as it starts (``wayland-step:``, with the seconds since the run began) and named while it runs (`Report.doing`)."""
    before = rep.doing
    rep.doing = topic
    print(f"wayland-step: {rep.compositor} {rep.prefix}{topic} (at {time.time() - rep.started:.1f} s)", flush=True)
    try:
        return fn(*args, **kwargs)
    except Exception as e:  # (anything: the probe goes on to the next question)
        rep.fact(topic, f"probe error: {type(e).__name__}: {e}", traceback=traceback.format_exc())
        return None
    finally:
        rep.doing = before


# ---------------------------------------------------------------------------------------------- small helpers
def sh(argv: list[str], env: dict[str, str] | None = None, timeout: float = 30.0,
       cwd: str | os.PathLike | None = None) -> tuple[int, str, str]:
    """A program run to its end: (exit code, its output, its errors); 127 where it is not installed, 124 where it
    did not end within *timeout* seconds."""
    try:
        done = subprocess.run(argv, env=env, cwd=cwd, capture_output=True, text=True, errors="replace",
                              timeout=timeout, stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        return 127, "", f"{argv[0]}: not installed"
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return 124, out, f"{argv[0]}: no end within {timeout:.0f} s"
    return done.returncode, done.stdout, done.stderr


def first_line(text: str) -> str:
    for line in (text or "").splitlines():
        if line.strip():
            return line.strip()
    return ""


def wait_for(predicate: Callable[[], Any], timeout: float, every: float = 0.1) -> Any:
    """*predicate*'s first true answer within *timeout* seconds; its last answer after."""
    end = time.monotonic() + timeout
    while True:
        found = predicate()
        if found or time.monotonic() >= end:
            return found
        time.sleep(every)


def colour_name(rgb: tuple[int, int, int] | None) -> str:
    """The name of the colour of `PALETTE` nearest to *rgb* (within NEAR on every channel), else its numbers."""
    if rgb is None:
        return "nothing"
    best, distance = "", 10 ** 9
    for name, want in PALETTE.items():
        d = max(abs(int(a) - int(b)) for a, b in zip(rgb, want))
        if d < distance:
            best, distance = name, d
    return best if distance <= NEAR else "other {}".format(tuple(int(v) for v in rgb))


def same_colour(got: tuple[int, int, int] | None, want: tuple[int, int, int]) -> bool:
    return got is not None and max(abs(int(a) - int(b)) for a, b in zip(got, want)) <= NEAR


def inside(point: tuple[int, int], rect: tuple[int, int, int, int] | None) -> bool:
    """Whether *point* lies in *rect* (x, y, width, height); never in None."""
    if not rect:
        return False
    x, y, w, h = rect
    return x <= point[0] < x + w and y <= point[1] < y + h


def parse_ppm(data: bytes) -> tuple[int, int, bytes]:
    """(width, height, RGB bytes) of a binary PPM (P6, 8-bit), as grim writes it."""
    match = re.match(rb"P6\s+(?:#[^\n]*\s+)*(\d+)\s+(?:#[^\n]*\s+)*(\d+)\s+(?:#[^\n]*\s+)*(\d+)\s", data)
    if not match:
        raise ValueError("not a binary PPM")
    width, height, top = (int(v) for v in match.groups())
    if top != 255:
        raise ValueError(f"a PPM of {top} levels")
    pixels = data[match.end(): match.end() + width * height * 3]
    if len(pixels) != width * height * 3:
        raise ValueError("the PPM is cut short")
    return width, height, pixels


def caps_of(text: str) -> dict[str, str]:
    """The first video caps gst-launch-1.0 -v printed for pipewiresrc's pad: their fields (format, width, height,
    framerate, ...) as text; {} where none."""
    for line in text.splitlines():
        if "pipewiresrc" in line and "caps = video/x-raw" in line:
            fields = line.split("caps = video/x-raw", 1)[1]
            return {k: v.strip() for k, v in re.findall(r",\s*([\w-]+)=\([\w]+\)([^,]+)", fields)}
    return {}


# ---------------------------------------------------------------------------------------------- the wire protocol
class WireError(RuntimeError):
    pass


def u32(value: int) -> bytes:
    return struct.pack("<I", int(value) & 0xFFFFFFFF)


def i32(value: int) -> bytes:
    return struct.pack("<i", int(value))


def wstring(text: str | None) -> bytes:
    """A string argument: its length with the NUL, the bytes, the NUL, padded to 32 bits; None is the null string."""
    if text is None:
        return u32(0)
    data = text.encode("utf-8") + b"\0"
    return u32(len(data)) + data + b"\0" * (-len(data) % 4)


def message(obj: int, opcode: int, args: bytes = b"") -> bytes:
    """A request: the object's id, then the size (with the 8 bytes of the header) in the upper 16 bits and the opcode
    in the lower, then the arguments."""
    return struct.pack("<II", obj, ((8 + len(args)) << 16) | opcode) + args


def split_messages(buffer: bytearray) -> list[tuple[int, int, bytes]]:
    """The whole messages at the start of *buffer* (taken out of it): (object id, opcode, arguments)."""
    out = []
    while len(buffer) >= 8:
        obj, word = struct.unpack_from("<II", buffer)
        size, opcode = word >> 16, word & 0xFFFF
        if size < 8:
            raise WireError(f"a message of {size} bytes")
        if len(buffer) < size:
            break
        out.append((obj, opcode, bytes(buffer[8:size])))
        del buffer[:size]
    return out


class Args:
    """An event's arguments, read in their order; *fds*: the descriptors received and not yet taken (`fd`)."""

    def __init__(self, body: bytes, fds: list[int] | None = None) -> None:
        self.body, self.at = body, 0
        self.fds = fds if fds is not None else []

    def u32(self) -> int:
        value = struct.unpack_from("<I", self.body, self.at)[0]
        self.at += 4
        return value

    def i32(self) -> int:
        value = struct.unpack_from("<i", self.body, self.at)[0]
        self.at += 4
        return value

    def string(self) -> str | None:
        size = self.u32()
        if size == 0:
            return None
        raw = self.body[self.at: self.at + size - 1]
        self.at += size + (-size % 4)
        return raw.decode("utf-8", "replace")

    def fixed(self) -> float:
        """A wl_fixed argument (signed 24.8)."""
        return self.i32() / 256.0

    def array(self) -> bytes:
        size = self.u32()
        raw = self.body[self.at: self.at + size]
        self.at += size + (-size % 4)
        return raw

    def fd(self) -> int:
        """The descriptor the event carried - sent beside its bytes, which have no room for it, in the events'
        order -, now the handler's to close; -1 where none came. A handler of an event that carries one takes it."""
        return self.fds.pop(0) if self.fds else -1


class Wire:
    """A Wayland client of the probe's own, speaking the wire protocol on the compositor's socket (standard library
    alone): the registry's globals, objects bound by name, events read and handed to each object's handler."""

    def __init__(self, path: str, timeout: float = 5.0) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(timeout)
        self.sock.connect(path)
        self.next_id = 2  # (1 is wl_display)
        self.inbox = bytearray()
        self.handlers: dict[int, Callable[[int, Args], None]] = {}
        self.errors: list[str] = []
        self.globals: dict[int, tuple[str, int]] = {}  # name -> (interface, version)
        self.fds: list[int] = []  # descriptors received and not yet taken by an event's handler (`Args.fd`)
        self.registry = self.new_id()
        self.handlers[self.registry] = self._registry_event
        self.send(1, 1, u32(self.registry))  # wl_display.get_registry
        self.roundtrip(timeout)

    def new_id(self) -> int:
        self.next_id += 1
        return self.next_id - 1

    def send(self, obj: int, opcode: int, args: bytes = b"", fds: tuple[int, ...] | list[int] = ()) -> None:
        """A request; *fds*, its descriptor arguments (which take no room in its bytes), sent beside it
        (SCM_RIGHTS): the compositor has descriptors of its own of them once it is sent."""
        data = message(obj, opcode, args)
        if fds:
            self.sock.sendmsg([data], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", fds).tobytes())])
        else:
            self.sock.sendall(data)

    def _registry_event(self, opcode: int, args: Args) -> None:
        if opcode == 0:  # global
            name = args.u32()
            interface = args.string() or ""
            self.globals[name] = (interface, args.u32())
        elif opcode == 1:  # global_remove
            self.globals.pop(args.u32(), None)

    def pump(self, timeout: float) -> None:
        ready, _, _ = select.select([self.sock], [], [], max(0.0, timeout))
        if not ready:
            return
        data, ancillary, _flags, _address = self.sock.recvmsg(1 << 16, socket.CMSG_SPACE(28 * 4))
        for level, kind, payload in ancillary:  # (a keymap's, wl_keyboard.keymap: kept for its event's handler)
            if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                fds = array.array("i")
                fds.frombytes(payload[: len(payload) - len(payload) % fds.itemsize])
                self.fds.extend(fds)
        if not data:
            raise WireError("the compositor closed the connection" + (f" ({self.errors[-1]})" if self.errors else ""))
        self.inbox += data
        for obj, opcode, body in split_messages(self.inbox):
            if obj == 1:
                if opcode == 0:  # wl_display.error
                    args = Args(body)
                    self.errors.append(f"object {args.u32()} error {args.u32()}: {args.string()}")
                continue
            handler = self.handlers.get(obj)
            if handler is not None:
                handler(opcode, Args(body, self.fds))
        if not self.inbox:  # (every whole message handled: a descriptor no handler took is closed)
            self._close_fds()

    def _close_fds(self) -> None:
        for fd in self.fds:
            try:
                os.close(fd)
            except OSError:
                pass
        self.fds.clear()

    def dispatch(self) -> None:
        """Every event the compositor has sent so far read and handed on, without waiting for more."""
        while select.select([self.sock], [], [], 0)[0]:
            self.pump(0)

    def roundtrip(self, timeout: float = 5.0) -> None:
        """Every request sent so far handled by the compositor and its events read (wl_display.sync)."""
        callback, done = self.new_id(), []
        self.handlers[callback] = lambda opcode, args: done.append(True)
        self.send(1, 0, u32(callback))
        end = time.monotonic() + timeout
        while not done:
            left = end - time.monotonic()
            if left <= 0:
                raise WireError("no answer to wl_display.sync")
            self.pump(left)
        del self.handlers[callback]

    def find(self, interface: str) -> tuple[int, int] | None:
        """(name, version) of the first global of *interface*; None where the compositor has none."""
        for name, (found, version) in sorted(self.globals.items()):
            if found == interface:
                return name, version
        return None

    def bind(self, name: int, interface: str, version: int,
             handler: Callable[[int, Args], None] | None = None) -> int:
        new = self.new_id()
        if handler is not None:
            self.handlers[new] = handler
        self.send(self.registry, 0, u32(name) + wstring(interface) + u32(version) + u32(new))  # wl_registry.bind
        return new

    def close(self) -> None:
        self._close_fds()
        try:
            self.sock.close()
        except OSError:
            pass


def seat_and_outputs(wire: Wire) -> dict[str, Any]:
    """The seat's capabilities and every output's mode, scale, name and (xdg-output) logical place and size."""
    seats: dict[int, dict[str, Any]] = {}
    outputs: dict[int, dict[str, Any]] = {}

    # (a new object's id is the next free one, in order: the compositor refuses an id that skips one)
    def seat_event(sid: int) -> Callable[[int, Args], None]:
        def handle(opcode: int, args: Args) -> None:
            if opcode == 0:
                caps = args.u32()
                seats[sid]["capabilities"] = [n for bit, n in ((1, "pointer"), (2, "keyboard"), (4, "touch"))
                                              if caps & bit] or ["none"]
            elif opcode == 1:
                seats[sid]["name"] = args.string()
        return handle

    def output_event(oid: int) -> Callable[[int, Args], None]:
        def handle(opcode: int, args: Args) -> None:
            o = outputs[oid]
            if opcode == 0:
                o["position"] = (args.i32(), args.i32())
            elif opcode == 1:
                flags, w, h = args.u32(), args.i32(), args.i32()
                if flags & 1:  # (the current mode)
                    o["mode"] = (w, h)
            elif opcode == 3:
                o["scale"] = args.i32()
            elif opcode == 4:
                o["name"] = args.string()
        return handle

    for name, (interface, version) in sorted(wire.globals.items()):
        if interface == "wl_seat":
            sid = wire.bind(name, "wl_seat", min(version, 5))  # (its events are read in the round trip below)
            seats[sid] = {}
            wire.handlers[sid] = seat_event(sid)
        elif interface == "wl_output":
            oid = wire.bind(name, "wl_output", min(version, 4))
            outputs[oid] = {}
            wire.handlers[oid] = output_event(oid)
    manager = wire.find("zxdg_output_manager_v1")
    wire.roundtrip()
    if manager is not None:
        mid = wire.bind(manager[0], "zxdg_output_manager_v1", min(manager[1], 3))
        for oid in outputs:
            xid = wire.new_id()

            def xdg_event(opcode: int, args: Args, oid: int = oid) -> None:
                if opcode == 0:
                    outputs[oid]["logical position"] = (args.i32(), args.i32())
                elif opcode == 1:
                    outputs[oid]["logical size"] = (args.i32(), args.i32())
                elif opcode == 3:
                    outputs[oid].setdefault("name", args.string())

            wire.handlers[xid] = xdg_event
            wire.send(mid, 1, u32(xid) + u32(oid))  # zxdg_output_manager_v1.get_xdg_output
    wire.roundtrip()
    wire.roundtrip()
    return {"seats": list(seats.values()), "outputs": list(outputs.values())}


def fixed(value: float) -> bytes:
    """A wl_fixed argument: a signed 24.8 fixed-point number."""
    return i32(int(round(value * 256)))


class Pointer:
    """A test-only pointer of the probe's own compositor: `move` to a place of the output layout, `button` (the
    first, pressed or let go), `stop`; a press there and its release (`click`)."""

    how = ""

    def move(self, x: int, y: int) -> None:
        raise NotImplementedError

    def button(self, pressed: bool) -> None:
        raise NotImplementedError

    def stop(self) -> None:
        pass

    def click(self, x: int, y: int) -> None:
        self.move(x, y)
        time.sleep(0.2)
        self.button(True)
        time.sleep(0.08)
        self.button(False)


class VirtualPointer(Pointer):
    """A pointer of wlroots' virtual-pointer protocol on the probe's own compositor (sway), which gives its seat the
    pointer capability."""

    how = "wlroots' virtual pointer"

    def __init__(self, wire: Wire, extent: tuple[int, int]) -> None:
        found = wire.find("zwlr_virtual_pointer_manager_v1")
        if found is None:
            raise WireError("the compositor has no zwlr_virtual_pointer_manager_v1")
        self.wire, self.extent = wire, extent
        manager = wire.bind(found[0], "zwlr_virtual_pointer_manager_v1", min(found[1], 2))
        self.id = wire.new_id()
        wire.send(manager, 0, u32(0) + u32(self.id))  # create_virtual_pointer(seat: the default, id)
        wire.roundtrip()

    @staticmethod
    def _ms() -> int:
        return int(time.monotonic() * 1000) & 0xFFFFFFFF

    def move(self, x: int, y: int) -> None:
        w, h = self.extent
        self.wire.send(self.id, 1, u32(self._ms()) + u32(x) + u32(y) + u32(w) + u32(h))  # motion_absolute
        self.wire.send(self.id, 4)  # frame
        self.wire.roundtrip()

    def button(self, pressed: bool) -> None:
        self.wire.send(self.id, 2, u32(self._ms()) + u32(BTN_LEFT) + u32(1 if pressed else 0))  # button
        self.wire.send(self.id, 4)
        self.wire.roundtrip()

    def stop(self) -> None:
        """The virtual pointer destroyed: the seat has no pointer of the probe's from here on."""
        self.wire.send(self.id, 8)  # destroy
        self.wire.roundtrip()


class SwaySeatPointer(Pointer):
    """sway's own seat command (sway-input(5): ``seat - cursor set X Y``, ``seat - cursor press|release button1``),
    through its IPC socket on the probe's own sway: sway's cursor itself moved and pressed. The virtual pointer
    *keep* stays meanwhile - it gives the seat its pointer, without which no client has one - and goes with `stop`.
    (Round 2: the virtual pointer's own presses reached XWayland with its pointer elsewhere than pressed - (575, 200)
    came as (825, 200) -, while the seat command's came where they were made.)"""

    how = "sway's seat command"

    def __init__(self, env: dict[str, str], keep: Pointer | None = None) -> None:
        self.env, self.keep = env, keep

    def stop(self) -> None:
        if self.keep is not None:
            self.keep.stop()

    def _say(self, *words: str) -> None:
        code, _out, err = sh(["swaymsg", "seat", "-", "cursor", *words], env=self.env, timeout=10)
        if code != 0:
            raise RuntimeError(f"swaymsg seat - cursor {' '.join(words)}: {first_line(err)}")

    def move(self, x: int, y: int) -> None:
        self._say("set", str(int(x)), str(int(y)))

    def button(self, pressed: bool) -> None:
        self._say("press" if pressed else "release", "button1")


class KWinFakeInput(Pointer):
    """KWin's fake-input protocol (org_kde_kwin_fake_input, plasma-wayland-protocols: "to provide testing facilities
    like XTest on X11"), a restricted global offered to the probe by KWin's test switch
    KWIN_WAYLAND_NO_PERMISSION_CHECKS on the probe's own KWin: absolute moves (version 3 on), the first button."""

    how = "KWin's fake input (KWIN_WAYLAND_NO_PERMISSION_CHECKS, a test switch)"

    def __init__(self, wire: Wire) -> None:
        found = wire.find("org_kde_kwin_fake_input")
        if found is None:
            raise WireError("KWin offers no org_kde_kwin_fake_input to the probe")
        self.wire, self.version = wire, min(found[1], 4)
        self.id = wire.bind(found[0], "org_kde_kwin_fake_input", self.version)
        wire.send(self.id, 0, wstring("Wayland probe") + wstring("the probe's press test"))  # authenticate
        wire.roundtrip()

    def move(self, x: int, y: int) -> None:
        if self.version >= 3:
            self.wire.send(self.id, 9, fixed(x) + fixed(y))  # pointer_motion_absolute
        else:  # (to the top-left corner, then by the place)
            self.wire.send(self.id, 1, fixed(-10 * WIDTH) + fixed(-10 * HEIGHT))
            self.wire.send(self.id, 1, fixed(x) + fixed(y))  # pointer_motion
        self.wire.roundtrip()

    def button(self, pressed: bool) -> None:
        self.wire.send(self.id, 2, u32(BTN_LEFT) + u32(1 if pressed else 0))  # button
        self.wire.roundtrip()

    def key(self, code: int, pressed: bool) -> None:
        """The key of evdev's *code* pressed or let go (keyboard_key, version 4 on): KWin's own keyboard, its
        modifiers following its keys."""
        if self.version < 4:
            raise WireError(f"KWin's fake input v{self.version} has no keys (from version 4)")
        self.wire.send(self.id, 10, u32(code) + u32(1 if pressed else 0))  # keyboard_key
        self.wire.roundtrip()


# ---------------------------------------------------------------------------------------------- a layer of its own
# wlr-layer-shell-unstable-v1 (wlr-protocols): the layers, the edges a surface is anchored to, the keyboard's modes
LAYER_TOP, LAYER_OVERLAY = 2, 3
EDGE_TOP, EDGE_BOTTOM, EDGE_LEFT, EDGE_RIGHT = 1, 2, 4, 8
EDGES = EDGE_TOP | EDGE_BOTTOM | EDGE_LEFT | EDGE_RIGHT
KEYBOARD_NONE, KEYBOARD_EXCLUSIVE, KEYBOARD_ON_DEMAND = 0, 1, 2
SHM_ARGB8888 = 0  # wl_shm's format: premultiplied B, G, R, A bytes as they lie in memory - the overlay's picture
# `Overlay.presses`' and `Overlay.key_events`' kinds (X's ButtonPress, ButtonRelease, MotionNotify, KeyPress,
# KeyRelease), and X's buttons for evdev's (BTN_LEFT, BTN_RIGHT, BTN_MIDDLE)
PRESS, RELEASE, MOVE, KEY_PRESS, KEY_RELEASE = 4, 5, 6, 2, 3
X_BUTTONS = {0x110: 1, 0x111: 3, 0x112: 2}
# the X cursor font's shapes (X11/cursorfont.h: left_ptr, hand2, xterm, fleur, watch, crosshair) -> cursor-shape-v1's
CURSOR_SHAPES = {68: 1, 60: 4, 152: 9, 52: 13, 150: 6, 34: 8}
NO_GRAB = -2  # `WaylandLayer.grab_key`'s error: no client is given a key wherever the keyboard's focus is
PLASMA_PANEL, PANEL_ALWAYS_VISIBLE = 2, 1  # org_kde_plasma_surface's panel role and its behaviour
XKB_V1 = 1  # the keymap format of wl_keyboard and of the virtual keyboard
# A keymap as text, its parts named from xkeyboard-config (the compositor's libxkbcommon finds them): the virtual
# keyboard's (sway), which has no keymap until its client gives one
XKB_KEYMAP = (b'xkb_keymap {\n  xkb_keycodes { include "evdev+aliases(qwerty)" };\n'
              b'  xkb_types { include "complete" };\n  xkb_compat { include "complete" };\n'
              b'  xkb_symbols { include "pc+us+inet(evdev)" };\n};\n')


def region_rects(boxes: Any) -> list[tuple[int, int, int, int]]:
    """`Overlay.take`'s boxes (left, top, right, bottom in the surface) as wl_region.add's rectangles (x, y, width,
    height); an empty box leaves nothing."""
    out = []
    for left, top, right, bottom in boxes:
        left, top, right, bottom = int(left), int(top), int(right), int(bottom)
        if right > left and bottom > top:
            out.append((left, top, right - left, bottom - top))
    return out


def button_event(code: int, pressed: bool, held: int) -> tuple[int, int, int, int]:
    """A wl_pointer.button in `Overlay.presses`' form: (PRESS or RELEASE, X's button - 0 for one X has no number for -,
    the state as X gives it - the buttons held before the event, Button1Mask and on -, the buttons held after)."""
    button = X_BUTTONS.get(int(code), 0)
    mask = 1 << (7 + button) if button else 0
    after = (held | mask) if pressed else (held & ~mask)
    return (PRESS if pressed else RELEASE), button, held, after


def shm_buffer(wire: Wire, shm: int, picture: Any, released: Callable[[int], None] | None = None) -> int:
    """A wl_buffer of *picture* (premultiplied BGRA bytes, height x width x 4: wl_shm's ARGB8888 as it lies in
    memory) in a memory file of its own (memfd_create) shared with the compositor through a pool made for it alone;
    *released* told the buffer's id when the compositor lets it go (wl_buffer.release). The buffer's id; this process
    keeps no descriptor of the file."""
    if getattr(picture, "ndim", 0) != 3 or picture.shape[2] != 4 or str(picture.dtype) != "uint8":
        raise ValueError(f"not a BGRA picture: {getattr(picture, 'dtype', '?')} {getattr(picture, 'shape', '?')}")
    height, width = int(picture.shape[0]), int(picture.shape[1])
    data = memoryview(picture.tobytes(order="C"))
    size = len(data)
    fd = os.memfd_create("waylandprobe", getattr(os, "MFD_CLOEXEC", 1))
    try:
        os.ftruncate(fd, size)
        os.lseek(fd, 0, os.SEEK_SET)
        done = 0
        while done < size:
            done += os.write(fd, data[done:])
        pool = wire.new_id()
        wire.send(shm, 0, u32(pool) + i32(size), fds=[fd])  # create_pool(id, fd, size)
    finally:
        os.close(fd)  # (sent: the compositor has a descriptor of its own)
    buffer = wire.new_id()
    if released is not None:
        wire.handlers[buffer] = lambda opcode, _args: released(buffer) if opcode == 0 else None
    wire.send(pool, 0, u32(buffer) + i32(0) + i32(width) + i32(height) + i32(width * 4) + u32(SHM_ARGB8888))
    wire.send(pool, 1)  # destroy: the buffer keeps the memory as long as it lives
    return buffer


class WaylandLayer:
    """THE PRODUCT'S CANDIDATE, tried here: the see-through layer's surface on a Wayland compositor that has
    wlr-layer-shell (wlr-protocols' wlr-layer-shell-unstable-v1), in the shape of the X11 port's overlay
    (`taslation.capture.x11.overlay.Overlay`: `show`, `move`, `hide`, `raise_`, `take`, `listen`, `presses`,
    `pending`, `fileno`, `buttons`, `set_cursor`, `key_events`, `grab_key`, `close`), in pure Python - a connection
    of its own speaking the wire protocol (`Wire`), no toolkit:

    * a layer surface on the overlay layer (over every window, a full-screen one too), placed by its margins from the
      output's top and left edges (anchored to them), exclusive zone -1 (placed from the output's edges whatever
      panels reserve, reserving nothing), on the output given or the one the compositor chooses;
    * its picture (premultiplied BGRA, as the overlay takes it: wl_shm's ARGB8888) put in a memory file of its own
      (memfd) shared with the compositor (wl_shm), a new one at each `show`, the one before destroyed once the
      compositor has let it go (wl_buffer.release);
    * click-through by its input region (wl_surface.set_input_region), applied at the surface's next commit: empty
      unless boxes are given (`take`);
    * the pointer's enter, moves, presses and releases where it takes the pointer (wl_pointer: places in the surface,
      as the overlay's are in its window), the compositor's implicit grab keeping a press its own until released;
    * no key wherever the keyboard's focus is - Wayland gives a client none (the GlobalShortcuts portal gives a
      program its shortcuts once a person has bound them) -: `grab_key` says so; the keyboard's focus where it asks
      for it (`keyboard`: exclusive; on demand from layer-shell v4, given by a press on it);
    * the cursor over it a shape of cursor-shape-v1 where the compositor has it (`set_cursor`, by the X cursor
      font's shapes the overlay takes).

    Not shown, it is not on the screen at all; hidden (`hide`), the compositor forgets its place, and `show` asks
    again. `WireError` where it cannot be made (no layer shell, no wl_shm)."""

    def __init__(self, path: str, namespace: str = "waylandprobe", layer: int = LAYER_OVERLAY, zone: int = -1,
                 anchors: int = EDGE_TOP | EDGE_LEFT, keyboard: int = KEYBOARD_NONE,
                 output: int | None = None) -> None:
        self.namespace, self.layer, self.zone, self.anchors = namespace, layer, zone, anchors
        self.keyboard_mode = keyboard
        self.surface = self.role = self.seat = self.shapes = self.output = 0
        self.pointer = self.keyboard_id = self.cursor = 0
        self.compositor_version = self.shell_version = self.seat_version = 0
        self.shown = self.closed = False
        self.placed: tuple[int, int, int, int] | None = None  # (x, y, width, height) on the output of the picture
        self.configured: tuple[int, int] | None = None  # the size the compositor's last configure gave
        self.configure_ms: float | None = None  # from the commit without a picture to the configure
        self.drawn_ms: float | None = None  # from the last picture's commit to the compositor's frame callback
        self.entered: list[str] = []  # the outputs the surface is on (wl_surface.enter), by their names
        self.formats: list[int] = []  # wl_shm's formats
        self.focused = False  # the keyboard's focus is the surface's (wl_keyboard.enter, leave)
        self.keymap_size = 0
        self.counts = {"pointer enter": 0, "motion": 0, "button": 0, "keyboard enter": 0, "key": 0}
        self._serial: int | None = None  # a configure not acknowledged yet
        self._configured_at = 0.0
        self._input: tuple[tuple[int, int, int, int], ...] = ()  # the boxes that take the pointer
        self._buttons: list[tuple[int, int, int, int, int]] = []
        self._keys: list[tuple[int, int, int, int]] = []
        self._held = 0  # the buttons held, as X's state has them (Button1Mask and on)
        self._mods = 0  # the modifiers (wl_keyboard.modifiers: depressed, latched, locked)
        self._at = (0, 0)
        self._moves = self._listening = False
        self._want_keys = keyboard != KEYBOARD_NONE
        self._caps = 0
        self._enter_serial: int | None = None
        self._shape = 0
        self._buffers: set[int] = set()
        self._let_go: set[int] = set()
        self._current = 0
        self._outputs: dict[int, str] = {}
        self.wire = Wire(path)
        try:
            self._bind(output)
        except BaseException:
            self.wire.close()
            raise

    def _bind(self, output: int | None) -> None:
        w = self.wire
        found = {name: w.find(name) for name in ("wl_compositor", "wl_shm", "zwlr_layer_shell_v1", "wl_seat",
                                                  "wp_cursor_shape_manager_v1")}
        if found["zwlr_layer_shell_v1"] is None:
            raise WireError("the compositor has no layer shell (zwlr_layer_shell_v1)")
        if found["wl_compositor"] is None or found["wl_shm"] is None:
            raise WireError("the compositor has no wl_compositor or no wl_shm")
        self.compositor_version = min(found["wl_compositor"][1], 4)
        self.compositor = w.bind(found["wl_compositor"][0], "wl_compositor", self.compositor_version)
        self.shm = w.bind(found["wl_shm"][0], "wl_shm", 1, self._shm_event)
        self.shell_version = min(found["zwlr_layer_shell_v1"][1], 4)
        self.shell = w.bind(found["zwlr_layer_shell_v1"][0], "zwlr_layer_shell_v1", self.shell_version)
        if found["wl_seat"] is not None:
            self.seat_version = min(found["wl_seat"][1], 5)
            self.seat = w.bind(found["wl_seat"][0], "wl_seat", self.seat_version, self._seat_event)
        if found["wp_cursor_shape_manager_v1"] is not None:
            self.shapes = w.bind(found["wp_cursor_shape_manager_v1"][0], "wp_cursor_shape_manager_v1", 1)
        for name, (interface, version) in sorted(w.globals.items()):
            if interface == "wl_output":
                oid = w.bind(name, "wl_output", min(version, 4))
                self._outputs[oid] = f"output {len(self._outputs) + 1}"
                w.handlers[oid] = self._output_event(oid)
        if output is not None:
            if not 0 <= output < len(self._outputs):
                raise WireError(f"no output {output + 1}: the compositor has {len(self._outputs)}")
            self.output = list(self._outputs)[output]
        w.roundtrip()

    # (the compositor's events)
    def _output_event(self, oid: int) -> Callable[[int, Args], None]:
        def handle(opcode: int, args: Args) -> None:
            if opcode == 4:  # name (version 4)
                self._outputs[oid] = args.string() or self._outputs[oid]
        return handle

    def _shm_event(self, opcode: int, args: Args) -> None:
        if opcode == 0:  # format
            self.formats.append(args.u32())

    def _seat_event(self, opcode: int, args: Args) -> None:
        if opcode == 0:  # capabilities: a pointer or a keyboard that came since is asked for now
            self._caps = args.u32()
            self._devices()

    def _devices(self) -> None:
        w = self.wire
        if self._listening and self._caps & 1 and not self.pointer:
            self.pointer = w.new_id()
            w.handlers[self.pointer] = self._pointer_event
            w.send(self.seat, 0, u32(self.pointer))  # get_pointer
            if self.shapes:
                self.cursor = w.new_id()
                w.send(self.shapes, 1, u32(self.cursor) + u32(self.pointer))  # get_pointer(cursor_shape_device, ...)
        if self._want_keys and self._caps & 2 and not self.keyboard_id:
            self.keyboard_id = w.new_id()
            w.handlers[self.keyboard_id] = self._keyboard_event
            w.send(self.seat, 1, u32(self.keyboard_id))  # get_keyboard

    def _surface_event(self, opcode: int, args: Args) -> None:
        if opcode in (0, 1):  # enter(output), leave(output)
            name = self._outputs.get(args.u32(), "an output not bound")
            if opcode == 0 and name not in self.entered:
                self.entered.append(name)
            elif opcode == 1 and name in self.entered:
                self.entered.remove(name)

    def _role_event(self, opcode: int, args: Args) -> None:
        if opcode == 0:  # configure(serial, width, height)
            serial = args.u32()
            self.configured = (args.u32(), args.u32())
            self._configured_at = time.monotonic()
            if self.shown:  # (a new size or place while shown: acknowledged, applied at the next commit)
                self.wire.send(self.role, 6, u32(serial))  # ack_configure
                self.wire.send(self.surface, 6)  # commit
            else:
                self._serial = serial
        elif opcode == 1:  # closed: the compositor took the surface away
            self.closed, self.shown = True, False

    def _pointer_event(self, opcode: int, args: Args) -> None:
        if opcode == 0:  # enter(serial, surface, x, y)
            self._enter_serial = args.u32()
            args.u32()
            self._at = (round(args.fixed()), round(args.fixed()))
            self.counts["pointer enter"] += 1
            if self._shape and self.cursor:
                self.wire.send(self.cursor, 1, u32(self._enter_serial) + u32(self._shape))  # set_shape
            if self._moves:
                self._buttons.append((MOVE, self._at[0], self._at[1], 0, self._held | self._mods))
        elif opcode == 2:  # motion(time, x, y)
            args.u32()
            self._at = (round(args.fixed()), round(args.fixed()))
            self.counts["motion"] += 1
            if self._moves:
                self._buttons.append((MOVE, self._at[0], self._at[1], 0, self._held | self._mods))
        elif opcode == 3:  # button(serial, time, button, state)
            args.u32()
            args.u32()
            code, state = args.u32(), args.u32()
            kind, button, before, self._held = button_event(code, state == 1, self._held)
            self.counts["button"] += 1
            self._buttons.append((kind, self._at[0], self._at[1], button, before | self._mods))
        del self._buttons[:-256]

    def _keyboard_event(self, opcode: int, args: Args) -> None:
        if opcode == 0:  # keymap(format, fd, size)
            args.u32()
            fd = args.fd()
            self.keymap_size = args.u32()
            if fd >= 0:
                os.close(fd)
        elif opcode == 1:  # enter(serial, surface, keys)
            self.focused = True
            self.counts["keyboard enter"] += 1
        elif opcode == 2:  # leave(serial, surface)
            self.focused = False
        elif opcode == 3:  # key(serial, time, key, state): X's keycode is evdev's and 8
            args.u32()
            when, key, state = args.u32(), args.u32(), args.u32()
            self.counts["key"] += 1
            self._keys.append((KEY_PRESS if state == 1 else KEY_RELEASE, key + 8, self._mods, when))
            del self._keys[:-256]
        elif opcode == 4:  # modifiers(serial, depressed, latched, locked, group)
            args.u32()
            self._mods = args.u32() | args.u32() | args.u32()

    def _released(self, buffer: int) -> None:
        self._let_go.add(buffer)
        if buffer != self._current:
            self._destroy_buffer(buffer)

    def _destroy_buffer(self, buffer: int) -> None:
        if buffer in self._buffers:
            self.wire.send(buffer, 0)  # destroy
            self._buffers.discard(buffer)
        self._let_go.discard(buffer)
        self.wire.handlers.pop(buffer, None)

    def _drawn(self, callback: int, started: float) -> None:
        self.wire.handlers.pop(callback, None)
        if self.drawn_ms is None:
            self.drawn_ms = round(1000.0 * (time.monotonic() - started), 1)

    # (the requests)
    def _set_input(self) -> None:
        w = self.wire
        region = w.new_id()
        w.send(self.compositor, 1, u32(region))  # create_region
        for x, y, width, height in region_rects(self._input):
            w.send(region, 1, i32(x) + i32(y) + i32(width) + i32(height))  # add
        w.send(self.surface, 5, u32(region))  # set_input_region (empty: every press goes through)
        w.send(region, 0)  # destroy (the surface keeps its own copy)

    def _configure(self, width: int, height: int, at: tuple[int, int]) -> bool:
        """The layer surface made (once) and set - its edges, zone, keyboard, size, margins (all of them each time: an
        unmapped surface is as it was made), its input region once - and committed without a picture; the
        compositor's configure waited for (2 s) and acknowledged. Whether it came."""
        w = self.wire
        if not self.surface:
            self.surface = w.new_id()
            w.handlers[self.surface] = self._surface_event
            w.send(self.compositor, 0, u32(self.surface))  # create_surface
            self.role = w.new_id()
            w.handlers[self.role] = self._role_event
            w.send(self.shell, 0, u32(self.role) + u32(self.surface) + u32(self.output) + u32(self.layer)
                   + wstring(self.namespace))  # get_layer_surface(id, surface, output or none, layer, namespace)
            self._set_input()
        w.send(self.role, 1, u32(self.anchors))  # set_anchor
        w.send(self.role, 2, i32(self.zone))  # set_exclusive_zone
        w.send(self.role, 4, u32(self.keyboard_mode))  # set_keyboard_interactivity
        w.send(self.role, 0, u32(width) + u32(height))  # set_size
        w.send(self.role, 3, i32(at[1]) + i32(0) + i32(0) + i32(at[0]))  # set_margin(top, right, bottom, left)
        self._serial = None
        asked = time.monotonic()
        w.send(self.surface, 6)  # commit without a picture: the compositor answers with a configure
        end = asked + 2.0
        while self._serial is None and not self.closed and time.monotonic() < end:
            w.pump(end - time.monotonic())
        if self._serial is None:
            return False
        self.configure_ms = round(1000.0 * (self._configured_at - asked), 1)
        w.send(self.role, 6, u32(self._serial))  # ack_configure
        self._serial = None
        return True

    def _put(self, picture: Any) -> bool:
        """*picture* attached, damaged whole and committed with a frame callback (`drawn_ms`): the surface shown."""
        w = self.wire
        height, width = int(picture.shape[0]), int(picture.shape[1])
        buffer = shm_buffer(w, self.shm, picture, self._released)
        self._buffers.add(buffer)
        w.send(self.surface, 1, u32(buffer) + i32(0) + i32(0))  # attach
        if self.compositor_version >= 4:
            w.send(self.surface, 9, i32(0) + i32(0) + i32(width) + i32(height))  # damage_buffer
        else:
            w.send(self.surface, 2, i32(0) + i32(0) + i32(width) + i32(height))  # damage
        callback, started = w.new_id(), time.monotonic()
        self.drawn_ms = None
        w.handlers[callback] = lambda _opcode, _args: self._drawn(callback, started)
        w.send(self.surface, 3, u32(callback))  # frame
        w.send(self.surface, 6)  # commit
        before, self._current = self._current, buffer
        if before and before in self._let_go:
            self._destroy_buffer(before)
        self.shown = True
        w.roundtrip()
        return self.shown and not self.closed

    def composited(self) -> bool:
        """Always: a Wayland compositor blends every surface by its alpha."""
        return True

    def show(self, picture: Any, at: tuple[int, int]) -> bool:
        """*picture* (premultiplied BGRA, height x width x 4) shown with its top-left corner at *at* on the output
        (its margins from the output's top and left edges), over every window. Whether it is shown: False where the
        compositor gave no configure within 2 s or took the surface away."""
        height, width = int(picture.shape[0]), int(picture.shape[1])
        x, y = int(at[0]), int(at[1])
        if self.closed or width <= 0 or height <= 0:
            return False
        if not self.shown:  # (made, or unmapped by `hide`: asked again)
            if not self._configure(width, height, (x, y)):
                return False
        elif self.placed is not None:
            if (width, height) != self.placed[2:]:
                self.wire.send(self.role, 0, u32(width) + u32(height))  # set_size
            if (x, y) != self.placed[:2]:
                self.wire.send(self.role, 3, i32(y) + i32(0) + i32(0) + i32(x))  # set_margin
        shown = self._put(picture)
        if shown:
            self.placed = (x, y, width, height)
        return shown

    def move(self, at: tuple[int, int]) -> bool:
        """The picture shown moved to *at* (its margins, applied at the commit). Whether it was: False with none."""
        if not self.shown or self.placed is None:
            return False
        x, y = int(at[0]), int(at[1])
        self.wire.send(self.role, 3, i32(y) + i32(0) + i32(0) + i32(x))  # set_margin
        self.wire.send(self.surface, 6)  # commit
        self.wire.roundtrip()
        self.placed = (x, y) + self.placed[2:]
        return not self.closed

    def hide(self) -> None:
        """The surface taken off the screen (no picture attached: unmapped); `show` brings it back."""
        if self.surface and self.shown:
            self.shown = False
            self.wire.send(self.surface, 1, u32(0) + i32(0) + i32(0))  # attach(none)
            self.wire.send(self.surface, 6)  # commit
            self.wire.roundtrip()
        self.shown = False

    def raise_(self) -> None:
        """Nothing to do: a surface of the overlay layer lies over every window; among the layer's own surfaces the
        compositor keeps the order they were mapped in."""

    def take(self, boxes: Any) -> bool:
        """The pointer taken in *boxes* (left, top, right, bottom in the surface) alone, let through everywhere else;
        with none, let through everywhere - applied at the surface's next commit (made here when it is shown)."""
        if self.closed:
            return False
        self._input = tuple((int(a), int(b), int(c), int(d)) for a, b, c, d in boxes)
        if self.surface:
            self._set_input()
            if self.shown:
                self.wire.send(self.surface, 6)  # commit
            self.wire.roundtrip()
        return True

    def listen(self, moves: bool = False) -> bool:
        """The pointer's presses and releases where the surface takes it - and its moves over it, with *moves* -, to be
        read with `presses`. Whether the seat has a pointer now (it is asked for as soon as the seat has one)."""
        self._listening, self._moves = True, moves
        if self.seat:
            self._devices()
            self.wire.roundtrip()
        return bool(self.pointer)

    def _read(self) -> None:
        if self.closed:
            return
        try:
            self.wire.dispatch()
        except (OSError, WireError):
            self.closed, self.shown = True, False

    def presses(self) -> list[tuple[int, int, int, int, int]]:
        """The presses, releases and moves since the last call, the oldest first, as `Overlay.presses` gives them:
        (PRESS, RELEASE or MOVE, x, y in the surface, X's button - 0 for a move -, the buttons and modifiers held as
        it came, X's masks)."""
        self._read()
        out, self._buttons = self._buttons, []
        return out

    def pending(self) -> bool:
        """Whether a press, a move or a key is waiting (`presses`, `key_events`): what came is read, not waited for."""
        self._read()
        return bool(self._buttons or self._keys)

    def fileno(self) -> int:
        """The connection's descriptor, for a wait on it with others; -1 once closed."""
        try:
            return self.wire.sock.fileno()
        except OSError:
            return -1

    def buttons(self) -> int:
        """The buttons and modifiers held as the last events told them (X's masks); a Wayland client cannot ask."""
        self._read()
        return self._held | self._mods

    def set_cursor(self, shape: int) -> bool:
        """The cursor over the surface made the X cursor font's *shape*, as cursor-shape-v1 names it (`CURSOR_SHAPES`),
        now if the pointer is over it, else as it comes. Whether the compositor has the protocol and the shape."""
        named = CURSOR_SHAPES.get(int(shape), 0)
        if not named or not self.shapes:
            return False
        self._shape = named
        if self.cursor and self._enter_serial is not None:
            self.wire.send(self.cursor, 1, u32(self._enter_serial) + u32(named))  # set_shape(serial, shape)
            self.wire.roundtrip()
        return True

    def keyboard(self, mode: int) -> bool:
        """The keyboard's focus asked for - KEYBOARD_EXCLUSIVE: the surface takes it from every window while shown;
        KEYBOARD_ON_DEMAND (layer-shell v4 on): given by a press on it, as a window's - or let go (KEYBOARD_NONE); the
        keys that come read with `key_events`. Whether the compositor's layer shell has the mode."""
        if mode == KEYBOARD_ON_DEMAND and self.shell_version < 4:
            return False
        self.keyboard_mode = mode
        self._want_keys = self._want_keys or mode != KEYBOARD_NONE
        if self.seat:
            self._devices()
        if self.role:
            self.wire.send(self.role, 4, u32(mode))  # set_keyboard_interactivity
            if self.shown:
                self.wire.send(self.surface, 6)  # commit
        self.wire.roundtrip()
        return True

    def key_events(self) -> list[tuple[int, int, int, int]]:
        """The keys that came while the surface had the keyboard's focus (`keyboard`), as `Overlay.key_events` gives
        them: (KEY_PRESS or KEY_RELEASE, X's keycode, the modifiers, the compositor's time)."""
        self._read()
        out, self._keys = self._keys, []
        return out

    def grab_key(self, keysym: int, modifiers: int) -> tuple[int, int, tuple[int, ...]]:
        """Never: a Wayland compositor gives no client a key wherever the keyboard's focus is - (0, NO_GRAB, ())."""
        return 0, NO_GRAB, ()

    def ungrab_key(self, keycode: int, sets: Any) -> None:
        """Nothing to let go (`grab_key`)."""

    def numlock(self) -> int:
        return 0

    def stretch(self) -> tuple[int, int] | None:
        """(the probe's) The surface asked for the size the compositor gives (0 x 0, anchored as made - to every edge,
        `EDGES` -) and committed without a picture: the configure's size - with exclusive zone 0 the output less what
        others reserve, with -1 the whole output -; None where none came within 2 s."""
        return self.configured if self._configure(0, 0, (0, 0)) else None

    def fill(self) -> bool:
        """(the probe's) `stretch`, then a clear picture of the size given put in it: mapped, so that the compositor
        says which output it is on (`entered`). Whether it is shown."""
        size = self.stretch()
        if not size or not size[0] or not size[1]:
            return False
        np = _numpy()
        shown = self._put(np.zeros((size[1], size[0], 4), np.uint8))
        self.placed = (0, 0, size[0], size[1]) if shown else None
        return shown

    def drawn(self, timeout: float = 2.0) -> float | None:
        """(the probe's) The milliseconds from the last picture's commit to the compositor's frame callback - the
        compositor drew it -, waited for up to *timeout* seconds; None where none came."""
        end = time.monotonic() + timeout
        while self.drawn_ms is None and not self.closed and time.monotonic() < end:
            try:
                self.wire.pump(end - time.monotonic())
            except (OSError, WireError):
                break
        return self.drawn_ms

    def outputs(self) -> list[str]:
        """(the probe's) The outputs' names, in the order `output` counts them."""
        return list(self._outputs.values())

    def close(self) -> None:
        """The surface and everything of it destroyed, the connection closed: nothing of it is left."""
        w = self.wire
        try:
            if self.role:
                w.send(self.role, 7)  # destroy
            if self.surface:
                w.send(self.surface, 0)  # destroy
            for buffer in list(self._buffers):
                w.send(buffer, 0)  # destroy
            if self.cursor:
                w.send(self.cursor, 0)  # destroy
            if self.seat_version >= 3:
                if self.pointer:
                    w.send(self.pointer, 1)  # release
                if self.keyboard_id:
                    w.send(self.keyboard_id, 0)  # release
            w.roundtrip(2.0)
        except (OSError, WireError):
            pass
        finally:
            w.close()
            self.surface = self.role = 0
            self.shown, self.closed, self.placed, self._buffers = False, True, None, set()


class PlasmaPanel:
    """(KWin, test-only) A stand-in for Plasma's own panel: a toplevel window (xdg-shell) given plasma-shell's panel
    role (org_kde_plasma_shell, plasma-wayland-protocols; a restricted global KWin offers the probe by its test switch
    KWIN_WAYLAND_NO_PERMISSION_CHECKS) at *at*, always visible - the kind of window whose strut KWin keeps out of a
    maximised window's area -, *width* x *height*, grey."""

    def __init__(self, path: str, width: int, height: int, at: tuple[int, int]) -> None:
        self.wire = w = Wire(path)
        try:
            found = {n: w.find(n) for n in ("wl_compositor", "wl_shm", "xdg_wm_base", "org_kde_plasma_shell")}
            missing = [n for n, f in found.items() if f is None]
            if missing:
                raise WireError("KWin offers no " + ", ".join(missing))
            compositor = w.bind(found["wl_compositor"][0], "wl_compositor", min(found["wl_compositor"][1], 4))
            shm = w.bind(found["wl_shm"][0], "wl_shm", 1)
            base = w.bind(found["xdg_wm_base"][0], "xdg_wm_base", 1)
            w.handlers[base] = lambda opcode, args: w.send(base, 3, u32(args.u32())) if opcode == 0 else None  # pong
            shell = w.bind(found["org_kde_plasma_shell"][0], "org_kde_plasma_shell",
                           min(found["org_kde_plasma_shell"][1], 6))
            surface = w.new_id()
            w.send(compositor, 0, u32(surface))  # create_surface
            plasma = w.new_id()
            w.send(shell, 0, u32(plasma) + u32(surface))  # get_surface
            w.send(plasma, 3, u32(PLASMA_PANEL))  # set_role
            w.send(plasma, 2, i32(at[0]) + i32(at[1]))  # set_position
            w.send(plasma, 4, u32(PANEL_ALWAYS_VISIBLE))  # set_panel_behavior
            serials: list[int] = []
            xdg = w.new_id()
            w.handlers[xdg] = lambda opcode, args: serials.append(args.u32()) if opcode == 0 else None
            w.send(base, 2, u32(xdg) + u32(surface))  # get_xdg_surface
            top = w.new_id()
            w.send(xdg, 1, u32(top))  # get_toplevel
            w.send(top, 2, wstring("WaylandProbe Panel"))  # set_title
            w.send(surface, 6)  # commit without a picture: the first configure
            end = time.monotonic() + 2.0
            while not serials and time.monotonic() < end:
                w.pump(end - time.monotonic())
            if not serials:
                raise WireError("KWin gave the panel no configure within 2 s")
            w.send(xdg, 4, u32(serials[-1]))  # ack_configure
            np = _numpy()
            picture = np.full((height, width, 4), 96, np.uint8)
            picture[:, :, 3] = 255
            buffer = shm_buffer(w, shm, picture)
            w.send(surface, 1, u32(buffer) + i32(0) + i32(0))  # attach
            w.send(surface, 2, i32(0) + i32(0) + i32(width) + i32(height))  # damage
            w.send(surface, 6)  # commit
            w.roundtrip()
        except BaseException:
            w.close()
            raise

    def close(self) -> None:
        """The panel gone with its connection (the compositor destroys a client's objects with it)."""
        self.wire.close()


class VirtualKeyboard:
    """(sway, test-only) A keyboard of the virtual-keyboard protocol (zwp_virtual_keyboard_manager_v1, which wlroots
    offers every client) on a connection of its own on the probe's own sway, its keymap given as text (`XKB_KEYMAP`):
    `key` by evdev's codes, Control's modifier sent with Control's key (the protocol carries the modifiers apart from
    the keys); `stop` destroys it - the seat then has no keyboard of the probe's."""

    how = "the virtual-keyboard protocol (wlroots)"

    def __init__(self, path: str, keymap: bytes) -> None:
        self.wire = w = Wire(path)
        self.mods = 0
        try:
            manager, seat = w.find("zwp_virtual_keyboard_manager_v1"), w.find("wl_seat")
            if manager is None or seat is None:
                raise WireError("the compositor has no zwp_virtual_keyboard_manager_v1 or no seat")
            seat_id = w.bind(seat[0], "wl_seat", 1)
            bound = w.bind(manager[0], "zwp_virtual_keyboard_manager_v1", 1)
            self.id = w.new_id()
            w.send(bound, 0, u32(seat_id) + u32(self.id))  # create_virtual_keyboard(seat, id)
            data = keymap.rstrip(b"\0") + b"\0"
            fd = os.memfd_create("waylandprobe-keymap", getattr(os, "MFD_CLOEXEC", 1))
            try:
                done = 0
                while done < len(data):
                    done += os.write(fd, data[done:])
                w.send(self.id, 0, u32(XKB_V1) + u32(len(data)), fds=[fd])  # keymap(format, fd, size)
            finally:
                os.close(fd)
            w.roundtrip()
        except BaseException:
            w.close()
            raise

    def key(self, code: int, pressed: bool) -> None:
        w = self.wire
        w.send(self.id, 1, u32(int(time.monotonic() * 1000) & 0xFFFFFFFF) + u32(code) + u32(1 if pressed else 0))
        if code == KEY_LEFTCTRL:  # (the modifiers: depressed, latched, locked, group)
            self.mods = (self.mods | CONTROL_MASK) if pressed else (self.mods & ~CONTROL_MASK)
            w.send(self.id, 2, u32(self.mods) + u32(0) + u32(0) + u32(0))
        w.roundtrip()

    def stop(self) -> None:
        try:
            self.wire.send(self.id, 3)  # destroy
            self.wire.roundtrip(2.0)
        except (OSError, WireError):
            pass
        self.wire.close()


def drm_devices(folder: str = "/dev/dri") -> list[tuple[str, str]]:
    """The machine's DRM device nodes (cards, render nodes) with their kernel drivers' names; [] where none."""
    try:
        names = sorted(n for n in os.listdir(folder) if n.startswith(("card", "renderD")))
    except OSError:
        return []
    found = []
    for name in names:
        try:
            driver = os.path.basename(os.readlink(f"/sys/class/drm/{name}/device/driver"))
        except OSError:
            driver = "driver unknown"
        found.append((f"{folder}/{name}", driver))
    return found


# ---------------------------------------------------------------------------------------------- D-Bus (PyGObject's Gio)
class DBusError(RuntimeError):
    pass


class Bus:
    """The session bus (dbus-run-session's: the job's own) through Gio."""

    def __init__(self) -> None:
        import gi

        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib

        self.Gio, self.GLib = Gio, GLib
        self.conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def v(self, signature: str, value: Any) -> Any:
        return self.GLib.Variant(signature, value)

    def call(self, name: str, path: str, interface: str, method: str, signature: str | None = None,
             args: tuple | list = (), reply: str | None = None, timeout: float = 15.0, fds: Any = None) -> Any:
        """The method's answer, unpacked (with *fds*, a Gio.UnixFDList: (answer, the answer's fd list)); DBusError
        for the error it gave."""
        params = self.GLib.Variant(signature, tuple(args)) if signature else None
        kind = self.GLib.VariantType.new(reply) if reply else None
        flags, ms = self.Gio.DBusCallFlags.NONE, int(timeout * 1000)
        try:
            if fds is None:
                answer = self.conn.call_sync(name, path, interface, method, params, kind, flags, ms, None)
                return answer.unpack() if answer is not None else None
            answer, out = self.conn.call_with_unix_fd_list_sync(name, path, interface, method, params, kind, flags,
                                                                ms, fds, None)
            return (answer.unpack() if answer is not None else None), out
        except self.GLib.Error as e:
            raise DBusError(" ".join(str(e.message).split())) from None

    def prop(self, name: str, path: str, interface: str, prop: str) -> Any:
        return self.call(name, path, "org.freedesktop.DBus.Properties", "Get", "(ss)", (interface, prop), "(v)")[0]

    def names(self) -> list[str]:
        return self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames",
                         reply="(as)")[0]

    def owner_pid(self, name: str) -> int:
        return int(self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                             "GetConnectionUnixProcessID", "(s)", (name,), "(u)")[0])

    def watch(self, interface: str, member: str, path: str | None = None) -> tuple[int, list]:
        """(subscription, a list that gets (object path, the signal's arguments unpacked) for each signal)."""
        got: list = []

        def on_signal(_conn: Any, _sender: Any, obj: str, _iface: Any, _member: Any, params: Any) -> None:
            got.append((obj, params.unpack()))

        sid = self.conn.signal_subscribe(None, interface, member, path, None, self.Gio.DBusSignalFlags.NONE,
                                         on_signal)
        return sid, got

    def unwatch(self, sid: int) -> None:
        self.conn.signal_unsubscribe(sid)

    def spin(self, until: Callable[[], Any], timeout: float) -> Any:
        """The main context's events dispatched (the signals) until *until* answers true or *timeout* seconds."""
        context = self.GLib.MainContext.default()
        end = time.monotonic() + timeout
        while True:
            while context.pending():
                context.iteration(False)
            found = until()
            if found or time.monotonic() >= end:
                return found
            time.sleep(0.02)

    def update_activation_environment(self, env: dict[str, str]) -> None:
        self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                  "UpdateActivationEnvironment", "(a{ss})", (env,))


class Portal:
    """xdg-desktop-portal's requests: a request's Response awaited, or left waiting for WAIT_FOR_A_PERSON_S and
    closed (a dialog for a person is never answered)."""

    def __init__(self, bus: Bus) -> None:
        self.bus = bus
        self.sender = bus.conn.get_unique_name().lstrip(":").replace(".", "_")
        self.count = 0

    def token(self) -> str:
        self.count += 1
        return f"wprobe{os.getpid()}_{self.count}"

    def interfaces(self) -> list[str]:
        xml = self.bus.call(PORTAL_NAME, PORTAL_PATH, "org.freedesktop.DBus.Introspectable", "Introspect",
                            reply="(s)")[0]
        return re.findall(r'<interface name="([^"]+)"', xml)

    def request(self, interface: str, method: str, signature: str, args: list, options: dict[str, Any],
                timeout: float, meanwhile: tuple[float, Callable[[], None]] | None = None) -> dict[str, Any]:
        """The request's answer: {"answered": True, "code": 0 success / 1 cancelled / 2 other, "results": {...}}, or
        {"answered": False} when none came within *timeout* (the request is closed then). *meanwhile*: (seconds,
        what is done once that long into the wait - a look at the screen)."""
        token = self.token()
        handle = f"/org/freedesktop/portal/desktop/request/{self.sender}/{token}"
        options = dict(options, handle_token=self.bus.v("s", token))
        sid, got = self.bus.watch("org.freedesktop.portal.Request", "Response")
        started = time.monotonic()
        try:
            returned = self.bus.call(PORTAL_NAME, PORTAL_PATH, interface, method, signature, list(args) + [options],
                                     "(o)")[0]
            paths = {handle, returned}

            def answer() -> Any:
                return next((params for obj, params in got if obj in paths), None)

            found = None
            if meanwhile is not None:
                found = self.bus.spin(answer, meanwhile[0])
                if not found:
                    meanwhile[1]()
            found = found or self.bus.spin(answer, max(0.0, timeout - (time.monotonic() - started)))
            seconds = round(time.monotonic() - started, 1)
            if found:
                code, results = found
                return {"answered": True, "code": int(code), "results": results, "seconds": seconds}
            try:
                self.bus.call(PORTAL_NAME, returned, "org.freedesktop.portal.Request", "Close")
            except DBusError:
                pass
            return {"answered": False, "seconds": seconds}
        finally:
            self.bus.unwatch(sid)

    def close_session(self, session: str) -> None:
        try:
            self.bus.call(PORTAL_NAME, session, "org.freedesktop.portal.Session", "Close")
        except DBusError:
            pass


# ---------------------------------------------------------------------------------------------- PipeWire frames
def gst_frame(node: int, fd: int | None = None, timeout: float = 25.0, env: dict[str, str] | None = None,
              workdir: Path | None = None) -> dict[str, Any]:
    """One frame of the PipeWire stream *node* (on the portal's remote *fd*, else the session's daemon) read by a
    gst-launch-1.0 helper - pipewiresrc, videoconvert to BGRx (4 bytes a pixel: rows without padding), a file - with
    no Python binding: its caps as pipewiresrc gave them, the size, the seconds to the frame and its middle's
    colour."""
    workdir = workdir or Path(os.environ.get("RUNNER_TEMP", "/tmp"))
    raw = workdir / f"frame-{node}-{time.monotonic_ns()}.bgrx"
    source = ["pipewiresrc", f"path={node}", "always-copy=true", "num-buffers=1"] + ([f"fd={fd}"] if fd else [])
    argv = ["gst-launch-1.0", "-v"] + source + ["!", "videoconvert", "!", "video/x-raw,format=BGRx", "!", "filesink",
                                                 f"location={raw}"]
    started = time.monotonic()
    try:
        done = subprocess.run(argv, env=env, capture_output=True, text=True, errors="replace", timeout=timeout,
                              pass_fds=(fd,) if fd else (), stdin=subprocess.DEVNULL)
        code, said = done.returncode, done.stdout + done.stderr
    except FileNotFoundError:
        return {"error": "gst-launch-1.0 is not installed"}
    except subprocess.TimeoutExpired as e:
        said = "".join(v.decode("utf-8", "replace") if isinstance(v, bytes) else (v or "")
                       for v in (e.stdout, e.stderr))
        code, said = 124, said + f"\nno end within {timeout:.0f} s"
    seconds = round(time.monotonic() - started, 2)
    caps = caps_of(said)
    out: dict[str, Any] = {"exit": code, "seconds": seconds, "caps": caps}
    try:
        data = raw.read_bytes()
        raw.unlink()
    except OSError:
        data = b""
    width = int(re.sub(r"\D", "", caps.get("width", "")) or 0)
    height = int(re.sub(r"\D", "", caps.get("height", "")) or 0)
    if data and width and height and len(data) >= width * height * 4:
        out.update(size=(width, height), middle=_middle_colour(data[: width * height * 4], width, height))
    else:
        out["error"] = (first_line("\n".join(said.splitlines()[-4:])) or "no frame") + f" ({len(data)} bytes)"
    return out


class FramesRun:
    """A frames child (`child_frames`) reading the PipeWire stream *node* for *seconds* in a process of its own -
    GStreamer's appsink through PyGObject, never in the probe's process, where a stream that stalls could hold it -,
    started at once; `result` waits for it a bounded time and gives what it wrote (its "error" where it wrote nothing:
    a child that does not end in time is killed)."""

    def __init__(self, node: int, seconds: float, point: str, workdir: Path, env: dict[str, str], name: str,
                 fd: int | None = None, save: bool = False, crop: bool = False) -> None:
        self.seconds = seconds
        self.out = workdir / f"frames-{name}-{time.monotonic_ns()}.json"
        self.picture = self.out.with_suffix(".npy") if save else None
        argv = [sys.executable, str(HERE), "child-frames", "--node", str(node), "--seconds", str(seconds),
                "--point", point, "--out", str(self.out)]
        if fd:
            argv += ["--fd", str(fd)]
        if self.picture is not None:
            argv += ["--save", str(self.picture)]
        if crop:
            argv += ["--crop"]
        self.log_path = workdir / f"frames-{name}-{self.out.stem.rsplit('-', 1)[1]}.log"
        self.log = open(self.log_path, "w", encoding="utf-8")
        self.proc = subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stdout=self.log, stderr=subprocess.STDOUT,
                                     start_new_session=True, pass_fds=(fd,) if fd else ())

    def first(self, timeout: float) -> bool:
        """Whether the child had its first frame within *timeout* seconds (it says "frames-first")."""
        def said() -> bool:
            try:
                return "frames-first" in self.log_path.read_text("utf-8", "replace")
            except OSError:
                return False

        return bool(wait_for(lambda: said() or self.proc.poll() is not None, timeout, every=0.05)) and said()

    def result(self) -> dict[str, Any]:
        try:
            self.proc.wait(self.seconds + 15)
        except subprocess.TimeoutExpired:
            _kill_group(self.proc)
        self.log.close()
        try:
            said = json.loads(self.out.read_text("utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"error": f"the frames child wrote nothing (exit {self.proc.returncode})"}
        if self.picture is not None and self.picture.exists():
            said["picture"] = _numpy().load(self.picture)
            self.picture.unlink()  # (kept as a PNG by the caller where it is worth keeping)
        return said


def child_frames(args: argparse.Namespace) -> int:
    """(a process of its own) The frames of the PipeWire stream *--node* (on the portal's remote *--fd*, else the
    session's daemon) for *--seconds*: GStreamer's pipewiresrc, videoconvert to BGRx, an appsink whose new-sample
    signal - in GStreamer's streaming thread, as the frame comes - notes the moment (`time.monotonic`: CLOCK_MONOTONIC)
    and the colour at *--point* ("centre", or "X,Y" in the stream's pixels). Written to *--out* as JSON: the caps,
    pipewiresrc's keepalive and resend settings, every frame's [moment, width, height, [R, G, B]]; the last frame kept
    as an RGB array in *--save*; with *--crop*, the first buffer's crop metadata (`crop_of`). The process ends without
    taking the pipeline down (`os._exit`): a stream that stalls cannot hold it."""
    import gi

    gi.require_version("Gst", "1.0")
    from gi.repository import Gst

    np = _numpy()
    Gst.init(None)
    source = f"pipewiresrc name=src path={args.node} always-copy=true" + (f" fd={args.fd}" if args.fd else "")
    pipeline = Gst.parse_launch(f"{source} ! videoconvert ! video/x-raw,format=BGRx ! "
                                "appsink name=sink emit-signals=true sync=false max-buffers=4 drop=true")
    src, sink = pipeline.get_by_name("src"), pipeline.get_by_name("sink")
    settings = {}
    for prop, value in (("keepalive-time", 0), ("resend-last", False)):  # (no frame of its own making: damage alone)
        if src.find_property(prop) is not None:
            src.set_property(prop, value)
            settings[prop] = src.get_property(prop)
    frames: list[list[Any]] = []
    state: dict[str, Any] = {"caps": None, "last": None, "point": None}
    lock = threading.Lock()

    def on_sample(appsink: Any) -> Any:
        at = time.monotonic()
        sample = appsink.emit("pull-sample")
        if sample is None:
            return Gst.FlowReturn.OK
        structure = sample.get_caps().get_structure(0)
        w, h = structure.get_value("width"), structure.get_value("height")
        if state["caps"] is None:
            state["caps"] = structure.to_string()[:300]
        if args.point == "centre":
            x, y = w // 2, h // 2
        else:
            x, y = (int(v) for v in args.point.split(","))
        rgb = None
        if 0 <= x < w and 0 <= y < h:
            raw = sample.get_buffer().extract_dup((y * w + x) * 4, 4)
            rgb = [raw[2], raw[1], raw[0]]
        with lock:
            frames.append([at, w, h, rgb])
            state["last"] = sample
            if len(frames) == 1:
                print("frames-first", flush=True)  # (what the probe waits for before it changes anything)
        return Gst.FlowReturn.OK

    def on_source_buffer(_pad: Any, info: Any) -> Any:
        """(pipewiresrc's own buffers, before videoconvert) The crop the stream gives with the frame (PipeWire's video
        crop metadata, which pipewiresrc hands on as GstVideoCropMeta: for Mutter's window stream, the window's
        buffer in the frame)."""
        if state.get("crop") is None:
            try:
                state["crop"] = crop_of(info.get_buffer())
            except Exception as e:
                state["crop"] = f"error: {type(e).__name__}: {e}"
        return Gst.PadProbeReturn.OK

    if args.crop:  # (only where asked: the meta is read from memory, which a wrong layout could make fatal)
        src.get_static_pad("src").add_probe(Gst.PadProbeType.BUFFER, on_source_buffer)
    sink.connect("new-sample", on_sample)
    started = time.monotonic()
    pipeline.set_state(Gst.State.PLAYING)
    while time.monotonic() - started < args.seconds:
        time.sleep(0.05)
    with lock:
        out: dict[str, Any] = {"started": started, "ended": time.monotonic(), "caps": state["caps"],
                               "settings": settings, "crop": state.get("crop"), "frames": list(frames)}
        last = state["last"]
    if args.save and last is not None:
        structure = last.get_caps().get_structure(0)
        w, h = structure.get_value("width"), structure.get_value("height")
        buffer = last.get_buffer()
        ok, info = buffer.map(Gst.MapFlags.READ)
        if ok:
            try:
                pixels = np.frombuffer(bytes(info.data)[: w * h * 4], np.uint8).reshape(h, w, 4)
                np.save(args.save, pixels[:, :, 2::-1].copy())  # (B, G, R, x -> R, G, B)
            finally:
                buffer.unmap(info)
    if not frames:
        out["error"] = f"no frame within {args.seconds:g} s"
    Path(args.out).write_text(json.dumps(out), "utf-8")
    print("frames-done", flush=True)
    os._exit(0)


def crop_of(buffer: Any) -> Any:
    """(a frames child) The GstVideoCropMeta of a GStreamer buffer as [x, y, width, height]; "none" where the
    buffer has none; an error's text where it cannot be read. PyGObject gives the meta as a plain GstMeta, so its
    fields are read from the struct itself (GstMeta: the flags and the info pointer, 16 bytes; then four guint): the
    wrapper's pointer follows the Python object's header (PyGPointer). A probe's way, checked for sense by the
    caller."""
    import ctypes

    try:
        try:  # (the API's own type, registered by asking for it: its name alone is known only once registered)
            import gi

            gi.require_version("GstVideo", "1.0")
            from gi.repository import GstVideo

            api: Any = GstVideo.video_crop_meta_api_get_type()
        except (ImportError, AttributeError, ValueError):
            api = "GstVideoCropMetaAPI"
        meta = buffer.get_meta(api)
    except Exception as e:  # (no such type registered yet, or no conversion of the name)
        return f"error: {type(e).__name__}: {e}"
    if meta is None:
        return "none"
    pointer = ctypes.c_void_p.from_address(id(meta) + 2 * ctypes.sizeof(ctypes.c_void_p)).value
    if not pointer:
        return "error: no pointer"
    return list(struct.unpack("4I", ctypes.string_at(pointer + 16, 16)))


def _middle_colour(bgrx: bytes, width: int, height: int) -> tuple[int, int, int]:
    """The colour (R, G, B) at the middle of a BGRx picture, a row being width * 4 bytes."""
    at = ((height // 2) * width + width // 2) * 4
    return bgrx[at + 2], bgrx[at + 1], bgrx[at]


# ---------------------------------------------------------------------------------------------- pictures
def _numpy() -> Any:
    import numpy as np

    return np


def colour_box(img: Any, rgb: tuple[int, int, int], tolerance: int = 40) -> tuple[int, int, int, int, int] | None:
    """(x, y, width, height, pixels) of the pixels of *img* (H x W x 3) within *tolerance* of *rgb*; None for fewer
    than 200 such pixels."""
    np = _numpy()
    mask = np.abs(img.astype(np.int16) - np.array(rgb, np.int16)).max(axis=2) <= tolerance
    count = int(mask.sum())
    if count < 200:
        return None
    rows, cols = np.where(mask.any(axis=1))[0], np.where(mask.any(axis=0))[0]
    return int(cols[0]), int(rows[0]), int(cols[-1] - cols[0] + 1), int(rows[-1] - rows[0] + 1), count


def pixel(img: Any, point: tuple[int, int], scale: float = 1.0) -> tuple[int, int, int] | None:
    """The colour at *point* (logical coordinates) of a screenshot taken at *scale*; the median of a 5 x 5 patch."""
    np = _numpy()
    x, y = int(point[0] * scale), int(point[1] * scale)
    h, w = img.shape[:2]
    if not (2 <= x < w - 2 and 2 <= y < h - 2):
        return None
    patch = img[y - 2: y + 3, x - 2: x + 3].reshape(-1, 3)
    return tuple(int(v) for v in np.median(patch, axis=0))


def pattern_colours(columns: int, rows: int, seed: int = PATTERN_SEED) -> list[list[tuple[int, int, int]]]:
    """The native window's "pattern": a colour for each block (rows of columns), drawn from a seeded generator - the
    same every run, no two neighbours alike by chance - and never one of `PALETTE`'s (a match is not fooled by the
    probe's other windows)."""
    import random

    rng = random.Random(seed)
    out = []
    for _row in range(rows):
        line = []
        for _col in range(columns):
            while True:
                rgb = (rng.randrange(256), rng.randrange(256), rng.randrange(256))
                if colour_name(rgb).startswith("other"):
                    break
            line.append(rgb)
        out.append(line)
    return out


def find_offset(big: Any, small: Any) -> tuple[int, int, float]:
    """Where the picture *small* (h x w x 3) lies over *big* (H x W x 3): (x, y, the share of the pixels where they
    overlap that are equal within 8 a channel), by phase correlation of the grey pictures, each padded with the
    other's size so that no shift wraps round - one peak at the offset, which a part of *big* covered by something
    else (the X layer over the window) or margins that differ (a window's shadow) leave where it is. The offset may
    be negative, or reach past *big*'s edge (a window partly off the screen: a buffer's shadow left of the output).
    (Round 2 matched an output-sized frame unpadded: its peak, (1254, 9), was the buffer's place (-26, 9) wrapped.)"""
    np = _numpy()
    H, W = big.shape[:2]
    h, w = small.shape[:2]
    if not (h and w and H and W):
        return 0, 0, 0.0
    size = (H + h, W + w)
    a = np.zeros(size, np.float32)
    b = np.zeros(size, np.float32)
    grey_a = big.astype(np.float32).mean(axis=2)
    grey_b = small.astype(np.float32).mean(axis=2)
    a[:H, :W] = grey_a - grey_a.mean()
    b[:h, :w] = grey_b - grey_b.mean()
    spectrum = np.fft.rfft2(a) * np.conj(np.fft.rfft2(b))
    spectrum /= np.abs(spectrum) + 1e-9
    r = np.fft.irfft2(spectrum, s=size)
    y, x = (int(v) for v in np.unravel_index(int(np.argmax(r)), r.shape))
    y, x = (y - size[0] if y >= H else y), (x - size[1] if x >= W else x)  # (past the end: a negative shift)
    top, left, bottom, right = max(0, y), max(0, x), min(H, y + h), min(W, x + w)
    if bottom <= top or right <= left:
        return x, y, 0.0
    region = big[top:bottom, left:right].astype(np.int16)
    part = small[top - y: bottom - y, left - x: right - x].astype(np.int16)
    equal = np.abs(region - part).max(axis=2) <= 8
    return x, y, round(float(equal.mean()), 3)


def content_box(img: Any, floor: int = 8) -> tuple[int, int, int, int] | None:
    """The box (x, y, width, height) of what is drawn in a stream's frame - every pixel with a channel above *floor*
    (what a window stream leaves clear comes as black in BGRx) -; None where nothing is."""
    np = _numpy()
    mask = img.max(axis=2) > floor
    if not mask.any():
        return None
    rows, cols = np.where(mask.any(axis=1))[0], np.where(mask.any(axis=0))[0]
    return int(cols[0]), int(rows[0]), int(cols[-1] - cols[0] + 1), int(rows[-1] - rows[0] + 1)


def count_of(rgb: Any) -> int | None:
    """The count a "count" picture of the native window names at a pixel (red; green and blue are COUNT_GB), None
    for another colour."""
    if rgb is None or len(rgb) < 3:
        return None
    r, g, b = (int(v) for v in rgb[:3])
    return r if abs(g - COUNT_GB[0]) <= 2 and abs(b - COUNT_GB[1]) <= 2 else None


def stream_stats(drawn: dict[int, float], frames: list[list[Any]], changing: tuple[float, float],
                 still: tuple[float, float]) -> dict[str, Any]:
    """What a stream did while the native window's count changed and while it stood still: *drawn* (count -> when the
    window drew it, `time.monotonic` of its process: CLOCK_MONOTONIC, the same in every process), *frames* (the frames
    child's [arrival, width, height, [the colour at its point]]), *changing* and *still* (from, to). The frames a
    second in each span, the counts drawn and those a frame showed, and the delays from a count's drawing to the first
    frame that showed it (median, the slowest, how many)."""
    def rate(span: tuple[float, float]) -> float:
        n = sum(1 for f in frames if span[0] <= f[0] < span[1])
        return round(n / max(1e-6, span[1] - span[0]), 1)

    first: dict[int, float] = {}
    for f in frames:
        n = count_of(f[3])
        if n is not None and n in drawn and n not in first:
            first[n] = f[0]
    delays = sorted(round(1000.0 * (first[n] - drawn[n]), 1) for n in first if first[n] >= drawn[n])
    return {"frames": len(frames), "fps changing": rate(changing), "fps still": rate(still),
            "counts drawn": len(drawn), "counts seen": len(first),
            "delay ms median": delays[len(delays) // 2] if delays else None,
            "delay ms max": delays[-1] if delays else None, "delays": len(delays)}


# ---------------------------------------------------------------------------------------------- the children
def say(text: str) -> None:
    print(text, flush=True)


def child_native(_args: argparse.Namespace) -> int:
    """A native Wayland window (GTK 3, GDK_BACKEND=wayland) filled with GREEN, maximised (a normal window where
    WAYLANDPROBE_START is "normal"; each change of its state said with the moment: "state N T"); on stdin "fullscreen",
    "fullscreen-on N" (full screen on GDK's monitor N: xdg_toplevel.set_fullscreen with its output), "unfullscreen",
    "maximize", "unmaximize", "move X Y" (the window's own request, as an X11 client makes it - a Wayland client cannot
    place itself), "plain" (GREEN), "pattern" (`pattern_colours`' blocks, from the window's top-left
    corner), "animate SECONDS FPS" (the "count" picture, its count one higher FPS times a second for SECONDS, then
    still - each count said with the moment it was drawn: "drew N T") and "quit"; each press said ("press native"),
    each key pressed ("key native CODE NAME STATE": evdev's code, the key's name, the modifiers' state)."""
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk

    GLib.set_prgname(NATIVE_APP_ID)  # (the xdg_toplevel's app_id)
    css = Gtk.CssProvider()
    css.load_from_data(b"window, window.background { background-color: #00c800; background-image: none; }")
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    # (a second window of the kind - one that covers the first, the same window as an X11 client under XWayland with
    # GDK_BACKEND=x11: tests/test_wayland_live.py's stage 2 legs - is told apart by its title)
    win = Gtk.Window(title=os.environ.get("WAYLANDPROBE_TITLE") or NATIVE_TITLE)
    win.set_default_size(900, 700)
    area = Gtk.DrawingArea()
    win.add(area)
    look: dict[str, Any] = {"mode": "plain", "count": 0, "said": -1, "blocks": None}

    def draw(_widget: Any, cr: Any) -> bool:
        width, height = area.get_allocated_width(), area.get_allocated_height()
        if look["mode"] == "pattern":
            if look["blocks"] is None:
                look["blocks"] = pattern_colours(2560 // PATTERN_BLOCK, 1600 // PATTERN_BLOCK)
            for row, line in enumerate(look["blocks"]):
                if row * PATTERN_BLOCK >= height:
                    break
                for col, (r, g, b) in enumerate(line):
                    if col * PATTERN_BLOCK >= width:
                        break
                    cr.set_source_rgb(r / 255, g / 255, b / 255)
                    cr.rectangle(col * PATTERN_BLOCK, row * PATTERN_BLOCK, PATTERN_BLOCK, PATTERN_BLOCK)
                    cr.fill()
            return True
        if look["mode"] == "count":
            n = look["count"]
            cr.set_source_rgb((n % 256) / 255, COUNT_GB[0] / 255, COUNT_GB[1] / 255)
            cr.paint()
            if look["said"] != n:
                look["said"] = n
                say(f"drew {n} {time.monotonic():.6f}")
            return True
        cr.set_source_rgb(GREEN[0] / 255, GREEN[1] / 255, GREEN[2] / 255)
        cr.paint()
        return True

    area.connect("draw", draw)
    for widget in (win, area):
        widget.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    area.connect("button-press-event", lambda _w, e: say(f"press native {e.x:.0f} {e.y:.0f} {e.button}") or True)
    win.connect("button-press-event", lambda _w, e: say(f"press native {e.x:.0f} {e.y:.0f} {e.button}"))
    win.connect("window-state-event", lambda _w, e: say(f"state {int(e.new_window_state)} {time.monotonic():.3f}"))
    win.connect("key-press-event", lambda _w, e: say(f"key native {e.hardware_keycode - 8} "
                                                     f"{Gdk.keyval_name(e.keyval)} {int(e.state)}"))
    win.connect("focus-in-event", lambda *_: say("focus native in"))
    win.connect("focus-out-event", lambda *_: say("focus native out"))
    win.connect("destroy", lambda *_: Gtk.main_quit())
    if os.environ.get("WAYLANDPROBE_START") != "normal":  # (a normal window from its start: never asked to maximise)
        win.maximize()
    win.show_all()

    def animate(seconds: float, fps: int) -> None:
        look["mode"], look["count"], look["said"] = "count", 0, -1
        area.queue_draw()
        end = time.monotonic() + seconds

        def tick() -> bool:
            if time.monotonic() >= end:
                say("animated")
                return False
            look["count"] += 1
            area.queue_draw()
            return True

        GLib.timeout_add(max(1, round(1000 / fps)), tick)

    def on_stdin(_channel: Any, _condition: Any) -> bool:
        line = sys.stdin.readline()
        if not line or line.strip() == "quit":
            Gtk.main_quit()
            return False
        command, *rest = line.split() or [""]
        if command == "fullscreen":
            win.fullscreen()
            win.present()  # (a compositor may keep a full-screen window that is not focused in the normal layer)
        elif command == "fullscreen-on":
            win.fullscreen_on_monitor(win.get_screen(), int(rest[0]))
            win.present()
        elif command == "unfullscreen":
            win.unfullscreen()
        elif command == "maximize":
            win.maximize()
        elif command == "unmaximize":
            win.unmaximize()
        elif command == "move":  # (the window's own request to be moved: honoured under X11, ignored under Wayland)
            win.move(int(rest[0]), int(rest[1]))
        elif command in ("plain", "pattern"):
            look["mode"] = command
            area.queue_draw()
        elif command == "animate":
            animate(float(rest[0]), int(rest[1]))
        say(f"did {command}")
        return True

    GLib.io_add_watch(GLib.IOChannel.unix_new(0), GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN | GLib.IOCondition.HUP,
                      on_stdin)
    GLib.timeout_add(1500, lambda: say("ready") or False)
    Gtk.main()
    return 0


def child_layer(_args: argparse.Namespace) -> int:
    """A layer-shell surface (GTK 3 and gtk-layer-shell) on the overlay layer at RECTS["L"], YELLOW, with an empty
    input region and no keyboard; "layer-shell supported False" and an end where the compositor has no layer shell."""
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    import cairo
    from gi.repository import Gdk, GLib, Gtk, GtkLayerShell

    supported = GtkLayerShell.is_supported() if hasattr(GtkLayerShell, "is_supported") else None
    say(f"layer-shell supported {supported}")
    if supported is False:
        return 0
    x, y, w, h = RECTS["L"]
    css = Gtk.CssProvider()
    css.load_from_data(b"#probe-layer { background-color: #ffff00; background-image: none; }")
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    win = Gtk.Window(title=LAYER_TITLE)
    win.set_name("probe-layer")
    GtkLayerShell.init_for_window(win)
    GtkLayerShell.set_layer(win, GtkLayerShell.Layer.OVERLAY)
    GtkLayerShell.set_namespace(win, "waylandprobe")
    for edge, margin in ((GtkLayerShell.Edge.TOP, y), (GtkLayerShell.Edge.LEFT, x)):
        GtkLayerShell.set_anchor(win, edge, True)
        GtkLayerShell.set_margin(win, edge, margin)
    GtkLayerShell.set_exclusive_zone(win, -1)  # (the margins from the output's edges, whatever panels reserve)
    if hasattr(GtkLayerShell, "set_keyboard_mode"):
        GtkLayerShell.set_keyboard_mode(win, GtkLayerShell.KeyboardMode.NONE)
    else:
        GtkLayerShell.set_keyboard_interactivity(win, False)
    win.set_size_request(w, h)
    win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    win.connect("button-press-event", lambda *_: say("press layer"))
    win.connect("destroy", lambda *_: Gtk.main_quit())
    win.show_all()
    win.input_shape_combine_region(cairo.Region())  # (empty: every press goes through, wl_surface.set_input_region)

    def on_stdin(_channel: Any, _condition: Any) -> bool:
        line = sys.stdin.readline()
        if not line or line.strip() == "quit":
            Gtk.main_quit()
            return False
        return True

    GLib.io_add_watch(GLib.IOChannel.unix_new(0), GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN | GLib.IOCondition.HUP,
                      on_stdin)
    GLib.timeout_add(1200, lambda: say("ready") or False)
    Gtk.main()
    return 0


def toplevel_of(conn: Any, window: int) -> int:
    """The root's child *window* lies in (itself where its parent is the root; a window manager's frame round a
    managed window; Tk's wrapper round a Tk toplevel); 0 for none. (Round 1 set Tk's input regions on
    ``wm frame``'s window, which for a Tk toplevel that no window manager reparents is Tk's inner window, not the
    top-level wrapper: the wrapper then took the presses the inner window's region left out.)"""
    for _ in range(16):
        found = conn.tree(window)
        if found is None:
            return 0
        if found[0] in (0, conn.root):
            return window
        window = found[0]
    return 0


def child_x(_args: argparse.Namespace) -> int:
    """The XWayland windows (Tk, on $DISPLAY): the managed XViewer (CYAN), XA (RED, override-redirect, its input
    region its left half), XC (MAGENTA, override-redirect, -alpha XC_ALPHA) and XB, the X11 port's own overlay
    (`taslation.capture.x11.overlay`: ARGB, BLUE left half, clear right half, no input region). Tk's input regions are
    set on each toplevel's top-level window (`toplevel_of`). On stdin, each answered by a line:

    * "facts PHASE": what the X11 port's own code sees ("x-facts PHASE {json}": the compositing manager's selection,
      the ARGB visual and Shape, the work area, X's own hit test at XA's unshaped half, the windows listed, the
      XViewer's own pixels, the window in front, the root's copy where the native window is);
    * "where": XWayland's pointer (XQueryPointer: "x-where {json}" - its place, the root's child under it by the
      probe's names, whether the first button is held);
    * "hit X Y": X's own hit test there ("x-hit X Y NAME");
    * "raise"; "xd": XD (Tk, WHITE, its input region made empty once shown) and XE (a second overlay of the X11
      port's, MAGENTA, its input region empty as made) over the XViewer's thirds ("xd at ..."); "xb-take left|none
      [WAY]", "xe-take all|none [WAY]": the overlay's input region changed while shown (`Overlay.take`), then WAY of
      TAKE_WAYS done to the window; "xh-show", "xh-hide": XH, a clear overlay taking the pointer over XB's left half
      from its first showing; "move-xb X Y"; "grab KEYSYM MODIFIERS": XB's connection grabbing the key on the root
      (`Overlay.grab_key`: "x-grab ..."); "quit".

    Each press said ("x-press NAME x y button"), each key a grab brings ("x-key NAME KIND KEYCODE STATE")."""
    import tkinter as tk

    sys.path.insert(0, str(ROOT))
    root = tk.Tk()
    root.withdraw()

    def press(name: str) -> Callable[[Any], None]:
        return lambda e: say(f"x-press {name} {e.x} {e.y} {e.num}")

    viewer = tk.Toplevel(root, class_="WaylandProbe")
    viewer.title(VIEWER_TITLE)
    x, y, w, h = RECTS["XViewer"]
    viewer.geometry(f"{w}x{h}+{x}+{y}")
    viewer.configure(background="#00ffff")
    viewer.bind("<ButtonPress>", press("XViewer"))
    tops: dict[str, Any] = {}

    def or_window(name: str, colour: str, rect: tuple[int, int, int, int], alpha: float | None = None) -> Any:
        top = tk.Toplevel(root)
        top.withdraw()
        top.overrideredirect(True)
        top.title(f"WaylandProbe {name}")
        x, y, w, h = rect
        top.geometry(f"{w}x{h}+{x}+{y}")
        top.configure(background=colour)
        if alpha is not None:
            top.attributes("-alpha", alpha)
        top.bind("<ButtonPress>", press(name))
        top.deiconify()
        tops[name] = top
        return top

    or_window("XA", "#ff0000", RECTS["XA"])
    or_window("XC", "#ff00ff", RECTS["XC"], XC_ALPHA)
    root.update_idletasks()
    root.update()
    time.sleep(0.3)
    root.update()
    overlays: dict[str, Any] = {}
    modules: dict[str, Any] = {}
    conn: Any = None
    try:
        import numpy as np

        from taslation.capture.x11 import desktop, overlay, xlib

        modules.update(np=np, desktop=desktop, overlay=overlay, xlib=xlib)
        conn = xlib.Connection()
        with conn.lock:
            inner = int(tops["XA"].winfo_id())
            frame = int(tops["XA"].wm_frame(), 16)
            top = toplevel_of(conn, inner)
            say(f"tk-frame XA: wm frame 0x{frame:x}, Tk's window 0x{inner:x}, its top-level window 0x{top:x}")
            shaped = conn.set_input(top, [(0, 0, RECTS["XA"][2] // 2, RECTS["XA"][3])])
        say(f"xa input region left half (on its top-level window): {shaped}")
        overlays["XB"] = overlay.Overlay("WaylandProbe XB")
        x, y, w, h = RECTS["XB"]
        picture = np.zeros((h, w, 4), np.uint8)
        picture[:, : w // 2] = (255, 0, 0, 255)  # (premultiplied BGRA: opaque blue; the right half clear)
        shown = overlays["XB"].show(picture, (x, y))
        overlays["XB"].listen()
        say(f"xb shown {shown} composited {overlays['XB'].composited()}")
    except Exception as e:  # (the X11 port's code under XWayland: what fails is the finding)
        say(f"x-repo-error {type(e).__name__}: {e}")

    def names() -> dict[int, str]:
        """The root's children by the probe's names (the XViewer's: its window manager's frame, if it has one)."""
        out: dict[int, str] = {}
        if conn is None:
            return out
        with conn.lock:
            for name, window in [("XViewer", int(viewer.winfo_id()))] + [
                    (n, int(t.winfo_id())) for n, t in tops.items()]:
                top = toplevel_of(conn, window)
                if top:
                    out[top] = name
        for name, found in overlays.items():
            out[found.window] = name
        return out

    def name_of(window: int) -> str:
        return names().get(window, f"0x{window:x}" if window else "the root")

    def facts() -> dict[str, Any]:
        np, desktop = modules["np"], modules["desktop"]
        out: dict[str, Any] = {}
        with conn.lock:
            out["compositing"] = conn.compositing()
            out["argb"] = conn.argb_visual() is not None
            out["shape"] = list(conn.versions.get("Xext", ())) if conn.extension("Xext") is not None else None
            out["workarea"] = conn.cardinals(conn.root, "_NET_WORKAREA")  # (the window manager's work area)
            hit = conn.child_at(*SAMPLES["XA-right"][0])
        out["hit at XA's unshaped half"] = name_of(hit)
        windows = desktop.list_windows()
        out["windows"] = [f"{w.title} {w.rect}" for w in windows]
        found = next((w for w in windows if w.title == VIEWER_TITLE), None)
        if found is not None:
            out["viewer rect"] = list(found.rect)
            try:
                picture = np.asarray(desktop.capture_window(found.hwnd).convert("RGB"))
                ph, pw = picture.shape[:2]
                out["viewer pixels"] = f"{colour_name(tuple(int(v) for v in picture[ph // 2, pw // 2]))} ({pw}x{ph})"
            except Exception as e:
                out["viewer pixels"] = f"probe error: {type(e).__name__}: {e}"
        try:
            front = desktop.foreground_window()
            out["front"] = repr(desktop.window_title(front)) if front else "none"
        except Exception as e:
            out["front"] = f"probe error: {type(e).__name__}: {e}"
        try:
            (px, py), _want = SAMPLES["native"]
            copy = np.asarray(desktop.capture_screen_rect(px - 20, py - 20, 40, 40).convert("RGB"))
            out["root copy"] = colour_name(tuple(int(v) for v in copy[20, 20]))
        except Exception as e:
            out["root copy"] = f"probe error: {type(e).__name__}: {e}"
        return out

    def poll() -> None:
        for name, found in overlays.items():
            for kind, px, py, button, _state in found.presses():
                if kind == modules["xlib"].BUTTON_PRESS:
                    say(f"x-press {name} {px} {py} {button}")
            for kind, keycode, state, _time in found.key_events():
                say(f"x-key {name} {kind} {keycode} {state}")
        root.after(50, poll)

    def make_xd() -> str:
        """XD and XE over the XViewer's thirds (XD_PART, XE_PART), the last third left as the control."""
        np = modules["np"]
        vx, vy, vw, vh = viewer.winfo_rootx(), viewer.winfo_rooty(), viewer.winfo_width(), viewer.winfo_height()
        third = vw // 3
        xd = (vx + XD_PART[0] * third, vy, third, vh)
        top = or_window("XD", "#ffffff", xd)
        root.update()
        time.sleep(0.2)
        with conn.lock:
            shaped = conn.set_input(toplevel_of(conn, int(top.winfo_id())), [])
        overlays["XE"] = modules["overlay"].Overlay("WaylandProbe XE")  # (input region empty before it is shown)
        picture = np.zeros((vh, third, 4), np.uint8)
        picture[:] = (255, 0, 255, 255)  # (opaque magenta)
        xe = (vx + XE_PART[0] * third, vy)
        shown = overlays["XE"].show(picture, xe)
        overlays["XE"].listen()
        return (f"xd at {xd[0]} {xd[1]} {xd[2]} {xd[3]} input region empty: {shaped}; xe at {xe[0]} {xe[1]} "
                f"{third} {vh} shown: {shown}; control at {vx + 2 * third + third // 2} {vy + vh // 2}")

    def take(name: str, how: str, way: str = "none") -> bool:
        """The overlay's input region changed while it is shown (`Overlay.take`), then *way* (TAKE_WAYS) done to it."""
        found = overlays.get(name)
        if found is None or found.placed is None:
            return False
        _x, _y, w, h = found.placed
        boxes = {"left": [(0, 0, w // 2, h)], "all": [(0, 0, w, h)]}.get(how, [])
        if not found.take(boxes):
            return False
        commit(found, way)
        return True

    def commit(found: Any, way: str) -> None:
        """Something done to the overlay's window that makes XWayland commit its surface anew (TAKE_WAYS)."""
        import ctypes

        c = found.c
        x, y, w, h = found.placed
        with c.lock:
            x11 = c.x11
            if way == "clear1":  # (one pixel painted again from the window's background: damage, so a commit)
                x11.XClearArea.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int,
                                           ctypes.c_uint, ctypes.c_uint, ctypes.c_int]
                x11.XClearArea(c.dpy, found.window, 0, 0, 1, 1, 0)
            elif way == "clear":
                x11.XClearWindow(c.dpy, found.window)
            elif way == "nudge":
                x11.XMoveResizeWindow(c.dpy, found.window, x, y, w + 1, h)
                x11.XFlush(c.dpy)
                time.sleep(0.1)
                x11.XMoveResizeWindow(c.dpy, found.window, x, y, w, h)
            elif way == "remap":
                x11.XUnmapWindow(c.dpy, found.window)
                x11.XFlush(c.dpy)
                time.sleep(0.1)
                x11.XMapRaised(c.dpy, found.window)
            x11.XFlush(c.dpy)

    def show_xh() -> str:
        """XH: a second overlay of the X11 port's over XB's left half, wholly clear, taking the pointer there - its
        input region set before it is first shown, so a compositor reads it as the window comes."""
        np = modules["np"]
        x, y, w, h = RECTS["XB"]
        if "XH" not in overlays:
            hit = modules["overlay"].Overlay("WaylandProbe XH")
            hit.take([(0, 0, w // 2, h)])
            hit.listen()
            overlays["XH"] = hit
        shown = overlays["XH"].show(np.zeros((h, w // 2, 4), np.uint8), (x, y))
        return f"x-xh shown {shown}"

    def on_stdin(_file: Any, _mask: Any) -> None:
        line = sys.stdin.readline()
        words = line.split() or [""]
        command = words[0]
        if not line or command == "quit":
            root.destroy()
            return
        try:
            if command == "raise":
                for top in tops.values():
                    top.lift()
                for found in overlays.values():
                    found.raise_()
            elif command == "facts":
                say(f"x-facts {words[1]} {json.dumps(facts(), default=str)}")
            elif command == "where":
                with conn.lock:
                    found = conn.query_pointer()
                if found is None:
                    say("x-where {}")
                else:
                    px, py, child, mask = found
                    say("x-where " + json.dumps({"x": px, "y": py, "under": name_of(child),
                                                 "held": bool(mask & modules["xlib"].BUTTON1_MASK)}))
            elif command == "hit":
                with conn.lock:
                    hit = conn.child_at(int(words[1]), int(words[2]))
                say(f"x-hit {words[1]} {words[2]} {name_of(hit)}")
            elif command == "xd" and "XD" not in tops:
                say(make_xd())
            elif command in ("xb-take", "xe-take"):
                name = command[:2].upper()
                way = words[2] if len(words) > 2 else "none"
                say(f"x-take {name} {words[1]} {way}: {take(name, words[1], way)}")
            elif command == "xh-show":
                say(show_xh())
            elif command == "xh-hide" and "XH" in overlays:
                overlays["XH"].hide()
                say("x-xh hidden")
            elif command == "move-xb" and "XB" in overlays:
                say(f"x-moved XB: {overlays['XB'].move((int(words[1]), int(words[2])))}")
            elif command == "grab" and "XB" in overlays:
                keycode, error, sets = overlays["XB"].grab_key(int(words[1], 0), int(words[2], 0))
                say(f"x-grab {words[1]} {words[2]}: keycode {keycode}, error {error}, {len(sets)} modifier set(s)")
        except Exception as e:  # (an answer all the same: the probe waits for one)
            say(f"x-error {command}: {type(e).__name__}: {e}")
        say(f"did {command}")

    root.tk.createfilehandler(sys.stdin, tk.READABLE, on_stdin)
    root.after(50, poll)
    root.after(800, lambda: say("ready " + " ".join(f"{k}=0x{v:x}" for v, k in names().items())))
    root.mainloop()
    for found in overlays.values():
        found.close()
    return 0


class Child:
    """A process of the probe's own (a window), its output in a log file read line by line, commands on its stdin."""

    def __init__(self, name: str, argv: list[str], env: dict[str, str], logs: Path) -> None:
        self.name, self.log = name, logs / f"{name}.log"
        self.handle = open(self.log, "w", encoding="utf-8")
        self.proc = subprocess.Popen(argv, env=env, stdin=subprocess.PIPE, stdout=self.handle,
                                     stderr=subprocess.STDOUT, text=True, start_new_session=True)
        self.seen = 0

    def lines(self) -> list[str]:
        try:
            return self.log.read_text("utf-8", "replace").splitlines()
        except OSError:
            return []

    def new_lines(self) -> list[str]:
        lines = self.lines()
        fresh, self.seen = lines[self.seen:], len(lines)
        return fresh

    def wait_line(self, prefix: str, timeout: float) -> str | None:
        """The first line of the process's that starts with *prefix*, waited for up to *timeout* seconds; None when
        none came (or the process ended without it)."""
        end = time.monotonic() + timeout
        while True:
            found = next((ln for ln in self.lines() if ln.startswith(prefix)), None)
            if found is not None:
                return found
            if self.proc.poll() is not None or time.monotonic() >= end:
                return None
            time.sleep(0.1)

    def command(self, text: str) -> None:
        try:
            self.proc.stdin.write(text + "\n")
            self.proc.stdin.flush()
        except (OSError, ValueError):
            pass

    def ask(self, text: str, prefix: str, timeout: float = 10.0) -> str | None:
        """*text* sent, and the first line starting with *prefix* the process says after it, waited for up to
        *timeout* seconds (None when none came: a child that hangs leaves the probe going on)."""
        after = len(self.lines())
        self.command(text)
        end = time.monotonic() + timeout
        while True:
            found = next((ln for ln in self.lines()[after:] if ln.startswith(prefix)), None)
            if found is not None:
                return found
            if self.proc.poll() is not None or time.monotonic() >= end:
                return None
            time.sleep(0.05)

    def tail(self, n: int = 6) -> str:
        return " / ".join(self.lines()[-n:])

    def stop(self) -> None:
        self.command("quit")
        try:
            self.proc.wait(3)
        except subprocess.TimeoutExpired:
            _kill_group(self.proc)
        self.handle.close()


def _kill_group(proc: subprocess.Popen, wait: bool = True) -> None:
    """The process's group ended: SIGTERM and three seconds, then SIGKILL; with *wait* False, SIGKILL at once and
    nothing waited for (the deadline's way)."""
    try:
        if not wait:
            os.killpg(proc.pid, signal.SIGKILL)
            return
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(3)
    except (ProcessLookupError, PermissionError, OSError):
        pass
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            pass


# ---------------------------------------------------------------------------------------------- the session
class Probe:
    """One compositor's session and every question asked of it (`run`)."""

    def __init__(self, compositor: str, out: Path, rep: Report) -> None:
        self.compositor, self.out, self.rep = compositor, out, rep
        self.logs = out / "logs"
        self.shots = out / "shots"
        self.logs.mkdir(parents=True, exist_ok=True)
        self.shots.mkdir(parents=True, exist_ok=True)
        base = Path(os.environ.get("RUNNER_TEMP") or "/tmp")
        self.runtime = base / f"wprobe-xdg-{compositor}"
        self.runtime.mkdir(parents=True, exist_ok=True)
        self.runtime.chmod(0o700)
        self.config = self.runtime / "config"
        self.config.mkdir(exist_ok=True)
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY", "SWAYSOCK")}
        env.update(XDG_RUNTIME_DIR=str(self.runtime), XDG_SESSION_TYPE="wayland", XDG_CONFIG_HOME=str(self.config),
                   XDG_CURRENT_DESKTOP=DESKTOP_NAMES[compositor], NO_AT_BRIDGE="1", GTK_A11Y="none")
        self.env = env
        # (this process's own PipeWire clients - the in-process frame readers - find the session's daemon there)
        os.environ["XDG_RUNTIME_DIR"] = str(self.runtime)
        self.portal_interfaces: set[str] = set()
        self.procs: list[subprocess.Popen] = []
        self.children: dict[str, Child] = {}
        self.compositor_proc: subprocess.Popen | None = None
        self.wayland = ""  # the socket's name
        self.display = ""  # XWayland's display (":N")
        self.xauthority = ""  # its authority file, where the compositor made one
        self.bus: Bus | None = None
        self.portal: Portal | None = None
        self.wire: Wire | None = None
        self.pointer: Any = None
        self.scale = 1.0
        self.gnome_shell = False
        self.runs: list[FramesRun] = []  # the frames children started (the deadline kills them too)
        self.kwin_outputs: dict[int, int] = {}  # (an output's index -> its wl_output bound for stream_output)

    # ------------------------------------------------------------------ processes
    def spawn(self, name: str, argv: list[str], env: dict[str, str] | None = None) -> subprocess.Popen:
        log = open(self.logs / f"{name}.log", "w", encoding="utf-8")
        proc = subprocess.Popen(argv, env=env or self.env, stdin=subprocess.DEVNULL, stdout=log,
                                stderr=subprocess.STDOUT, start_new_session=True)
        self.procs.append(proc)
        return proc

    def log_tail(self, name: str, n: int = 8) -> str:
        try:
            lines = (self.logs / f"{name}.log").read_text("utf-8", "replace").splitlines()
        except OSError:
            return ""
        return " / ".join(line.strip() for line in lines[-n:] if line.strip())

    def child(self, name: str, kind: str, env: dict[str, str]) -> Child:
        found = Child(name, [sys.executable, str(HERE), kind], env, self.logs)
        self.children[name] = found
        return found

    def stop(self) -> None:
        for found in list(self.children.values()):
            try:
                found.stop()
            except Exception:
                pass
        if self.wire is not None:
            self.wire.close()
        for proc in reversed(self.procs):
            _kill_group(proc)

    def kill(self) -> None:
        """(the deadline's thread) Every process of the probe's killed at once, nothing waited for or asked."""
        procs = [c.proc for c in list(self.children.values())] + [r.proc for r in list(self.runs)] + self.procs
        for proc in procs:
            _kill_group(proc, wait=False)

    def frames(self, node: int, seconds: float, point: str, name: str, fd: int | None = None,
               save: bool = False, crop: bool = False) -> FramesRun:
        """A frames child of the stream *node* started (`FramesRun`)."""
        found = FramesRun(node, seconds, point, self.logs, self.env, name, fd=fd, save=save, crop=crop)
        self.runs.append(found)
        return found

    def wayland_env(self) -> dict[str, str]:
        env = dict(self.env, WAYLAND_DISPLAY=self.wayland, GDK_BACKEND="wayland")
        env.pop("DISPLAY", None)
        return env

    def x_env(self) -> dict[str, str]:
        env = dict(self.env, DISPLAY=self.display, PYTHONPATH=str(ROOT))
        env.pop("WAYLAND_DISPLAY", None)
        return env

    # ------------------------------------------------------------------ the start
    def versions(self) -> None:
        commands = {"sway": [["sway", "--version"]], "weston": [["weston", "--version"]],
                    "gnome": [["gnome-shell", "--version"], ["mutter", "--version"]],
                    "kwin": [["kwin_wayland", "--version"]]}[self.compositor]
        commands += [["Xwayland", "-version"], ["pipewire", "--version"],
                     ["/usr/libexec/xdg-desktop-portal", "--version"], ["gst-launch-1.0", "--version"]]
        said = []
        for argv in commands:
            code, out, err = sh(argv, timeout=20)
            text = first_line(out) or first_line(err) if code != 127 else "not installed"
            if argv[0] == "Xwayland":
                text = next((ln.strip() for ln in (out + err).splitlines() if "version" in ln.lower()), text)
            said.append(f"{Path(argv[0]).name}: {text}")
        self.rep.fact("versions", "; ".join(said))
        packages = ["sway", "wlroots", "libwlroots12t64", "weston", "libweston-13-0", "gnome-shell", "mutter",
                    "kwin-wayland", "xwayland", "pipewire", "wireplumber", "xdg-desktop-portal",
                    "xdg-desktop-portal-wlr", "xdg-desktop-portal-gnome", "xdg-desktop-portal-kde",
                    "xdg-desktop-portal-gtk", "gstreamer1.0-pipewire", "libgtk-layer-shell0", "python3-gi",
                    "qtwayland5", "gdb"]
        code, out, _err = sh(["dpkg-query", "-W", "-f", "${Package} ${Version} ${db:Status-Abbrev}\\n"] + packages)
        installed = [" ".join(line.split()[:2]) for line in out.splitlines() if line.split()[-1:] == ["ii"]]
        self.rep.fact("packages", ", ".join(installed) or "none of them")
        # (a render node only where the job made one - sway's job tries vgem -, used by the second session alone)
        self.rep.fact("DRM devices", ", ".join(f"{path} ({driver})" for path, driver in drm_devices()) or "none")

    def start_pipewire(self) -> None:
        self.spawn("pipewire", ["pipewire"])
        up = wait_for(lambda: (self.runtime / "pipewire-0").exists(), 15)
        if up:
            self.spawn("wireplumber", ["wireplumber"])
            time.sleep(2.0)
        alive = [p.args[0] for p in self.procs if p.poll() is None]
        self.rep.fact("pipewire", f"{'running' if up else 'no socket'}; alive: {', '.join(alive) or 'none'}",
                      log=self.log_tail("pipewire") + " | " + self.log_tail("wireplumber"))

    def x_sockets(self) -> set[str]:
        try:
            return {p.name for p in Path("/tmp/.X11-unix").iterdir()}
        except OSError:
            return set()

    def start_compositor(self) -> bool:
        before = self.x_sockets()
        started = time.monotonic()
        starter = getattr(self, f"_start_{self.compositor}")
        if not starter():
            self.rep.fact("start", "no: the compositor did not start headless here",
                          log=self.log_tail(self.compositor, 30))
            return False
        if not self.display and not self.without_x and self.want_x:
            new = wait_for(lambda: sorted(self.x_sockets() - before), 20)
            if new:
                self.display = ":" + new[0].lstrip("X")
        if not self.xauthority:  # (Mutter and KWin start Xwayland with an authority file in the runtime folder)
            files = sorted(self.runtime.glob(".mutter-Xwaylandauth.*")) + sorted(self.runtime.glob("xauth_*"))
            self.xauthority = str(files[0]) if files else ""
        self.env["WAYLAND_DISPLAY"] = self.wayland
        if self.display:
            self.env["DISPLAY"] = self.display
        if self.xauthority:
            self.env["XAUTHORITY"] = os.environ["XAUTHORITY"] = self.xauthority
        self.rep.fact("start", f"yes, in {time.monotonic() - started:.1f} s: WAYLAND_DISPLAY={self.wayland}, "
                               f"XWayland display {self.display or 'none'}"
                               + (f" (authority file {Path(self.xauthority).name})" if self.xauthority else ""),
                      log=self.log_tail(self.compositor, 12))
        return True

    def _socket_up(self, name: str, timeout: float) -> bool:
        return bool(wait_for(lambda: (self.runtime / name).exists()
                             or (self.compositor_proc is not None and self.compositor_proc.poll() is not None),
                             timeout)) and (self.runtime / name).exists()

    def _env_file(self, path: Path, timeout: float) -> dict[str, str]:
        text = wait_for(lambda: path.read_text("utf-8") if path.exists() else
                        ("" if self.compositor_proc is None or self.compositor_proc.poll() is None else "gone"),
                        timeout)
        if not text or text == "gone":
            return {}
        return dict(line.split("=", 1) for line in text.splitlines() if "=" in line)

    def _started_script(self, path: Path, env_file: Path, then_sleep: bool) -> None:
        tmp = env_file.with_suffix(".tmp")
        lines = ["#!/bin/sh",
                 f"printf 'WAYLAND_DISPLAY=%s\\nDISPLAY=%s\\nSWAYSOCK=%s\\nXAUTHORITY=%s\\n' \"$WAYLAND_DISPLAY\" "
                 f"\"$DISPLAY\" \"$SWAYSOCK\" \"$XAUTHORITY\" > '{tmp}' && mv '{tmp}' '{env_file}'"]
        if then_sleep:
            lines.append("exec sleep 100000")
        path.write_text("\n".join(lines) + "\n", "utf-8")
        path.chmod(0o755)

    def _start_sway(self) -> bool:
        env_file, script = self.runtime / "sway-env", self.runtime / "sway-started.sh"
        env_file.unlink(missing_ok=True)  # (the first session's, where this is the second's)
        self._started_script(script, env_file, then_sleep=False)
        x, y, w, h = RECTS["XViewer"]
        config = self.runtime / "sway.conf"
        outputs = [f"output HEADLESS-1 resolution {WIDTH}x{HEIGHT} position 0 0 scale 1"]
        if self.outputs > 1:
            outputs.append(f"output HEADLESS-2 resolution {SECOND[0]}x{SECOND[1]} position {WIDTH} 0 scale 1")
        # XWayland started at the first X client ("enable", sway's lazy start), not with sway ("force", round 1): the
        # virtual pointer is made before the X windows, so XWayland starts with a seat that has a pointer - in round 1
        # it started on a seat with none, and no press reached an X window
        config.write_text("\n".join(outputs + [
            "default_border none", "default_floating_border none", "focus_follows_mouse no", "xwayland enable",
            f'for_window [title="^{VIEWER_TITLE}$"] floating enable, move absolute position {x} {y}',
            f"exec {script}", ""]), "utf-8")
        # xdg-desktop-portal-wlr's own setting for no chooser (xdg-desktop-portal-wlr(5): chooser_type=none, the
        # output named): a person's choice made in its configuration file, which the probe states in its fact
        portal_dir = self.config / "xdg-desktop-portal-wlr"
        portal_dir.mkdir(parents=True, exist_ok=True)
        (portal_dir / "config").write_text("[screencast]\nchooser_type=none\noutput_name=HEADLESS-1\nmax_fps=30\n",
                                           "utf-8")
        env = dict(self.env, WLR_BACKENDS="headless", WLR_LIBINPUT_NO_DEVICES="1", WLR_RENDERER="pixman",
                   WLR_HEADLESS_OUTPUTS=str(self.outputs))
        if self.render_node:  # (the second session, where the job made a render node: wlroots' GL renderer on it,
            # Mesa's software rasteriser drawing - a try, `two_outputs`)
            env.update(WLR_RENDERER="gles2", WLR_RENDER_DRM_DEVICE=self.render_node, LIBGL_ALWAYS_SOFTWARE="1")
        self.compositor_proc = self.spawn("sway", ["sway", "--config", str(config)], env)
        said = self._env_file(env_file, 30)
        if not said.get("WAYLAND_DISPLAY"):
            return False
        self.wayland = said["WAYLAND_DISPLAY"]
        self.env["SWAYSOCK"] = said.get("SWAYSOCK", "")
        self.display = said.get("DISPLAY", "")
        return True

    def _start_weston(self) -> bool:
        for renderer in ("--renderer=pixman", "--use-pixman"):
            argv = ["weston", "--backend=headless", renderer, f"--width={WIDTH}", f"--height={HEIGHT}",
                    f"--socket={SOCKET}", "--xwayland", "--debug", "--idle-time=0"]
            self.compositor_proc = self.spawn("weston", argv)
            if self._socket_up(SOCKET, 20) and wait_for(lambda: self.compositor_proc.poll() is not None, 2) is False:
                self.wayland = SOCKET
                self.rep.fact("weston renderer option", renderer)
                return True
            _kill_group(self.compositor_proc)
        return False

    def _start_gnome(self) -> bool:
        argv = ["gnome-shell", "--headless", "--unsafe-mode", "--virtual-monitor", f"{WIDTH}x{HEIGHT}",
                "--wayland-display", SOCKET]
        if self.outputs > 1:  # (Mutter takes its switch again for each virtual monitor)
            argv[5:5] = ["--virtual-monitor", f"{SECOND[0]}x{SECOND[1]}"]
        self.compositor_proc = self.spawn("gnome", argv)
        if self._socket_up(SOCKET, 60):
            self.wayland = SOCKET
            self.gnome_shell = True
            return True
        _kill_group(self.compositor_proc)
        # Mutter alone (no shell: no Eval, no Shell.Screenshot) where gnome-shell does not start
        self.compositor_proc = self.spawn("gnome", ["mutter", "--headless", "--unsafe-mode", "--virtual-monitor",
                                                    f"{WIDTH}x{HEIGHT}", "--wayland-display", SOCKET])
        if self._socket_up(SOCKET, 40):
            self.wayland = SOCKET
            self.rep.fact("gnome-shell", "did not start headless; Mutter alone runs", log=self.log_tail("gnome", 20))
            return True
        return False

    def _start_kwin(self) -> bool:
        """KWin headless (its virtual backend), started in up to two ways until one answers a Wayland client within
        KWIN_GATE_S and still answers once XWayland is up or has had 25 s more (rounds 2 and 3: its socket came, then
        no Wayland request and no D-Bus call of the probe's was answered, and the session script it starts once
        XWayland is up never ran): with XWayland - without glamor - and the switches of its own it lists (`--help`)
        that leave out the screen locker, the global shortcuts and the activities; then without XWayland. A way that
        does not do so leaves in the job's log (lines "wayland-log:") the end of KWin's log, the processes started
        since the probe began, and every thread's stack of the stuck KWin (gdb, by sudo where the runner allows it: the
        probe's own KWin alone)."""
        # (round 5, KWin 6: `--help` - a Qt program - had the session bus start the portal before the probe had set
        # the bus's activation environment: the portal knew no desktop and loaded no backend of KDE's. Run without
        # the bus, it starts nothing)
        env = {k: v for k, v in self.env.items() if k != "DBUS_SESSION_BUS_ADDRESS"}
        code, out, err = sh(["kwin_wayland", "--help"], env=env, timeout=20)
        listed = sorted(set(re.findall(r"--[a-z][a-z-]+", out + err)))
        self.rep.fact("kwin options", " ".join(listed) or f"none read (exit {code}: {first_line(err)})")
        switches = [s for s in KWIN_SWITCHES if s in listed]
        if self.outputs > 1 and "--output-count" in listed:  # (the second session: its virtual outputs alike)
            switches += ["--output-count", str(self.outputs)]
        # (round 3, KWin 5.27: XWayland 23.2.6 died of a segmentation fault as it started, after its "linux_dmabuf_
        # feedback ... Failed to fetch DRM device" - its glamor finding no DRM device on the runner -, and KWin's main
        # thread waited for it for good in xcb_connect_to_fd. XWAYLAND_NO_GLAMOR, XWayland's own switch, leaves glamor
        # out: X windows drawn by the processor, as on a machine without a GPU)
        ways = [("with XWayland" + (", " + " ".join(switches) if switches else "") + ", XWayland without glamor",
                 switches + ["--xwayland"], {"XWAYLAND_NO_GLAMOR": "1"}),
                ("without XWayland", switches, {})]
        for n, (name, extra, more) in enumerate(ways, 1):
            if self._kwin_way(n, name, extra, more):
                return True
        return False

    def _kwin_way(self, n: int, name: str, extra: list[str], more: dict[str, str]) -> bool:
        env_file, script = self.runtime / "kwin-env", self.runtime / "kwin-started.sh"
        env_file.unlink(missing_ok=True)
        self._started_script(script, env_file, then_sleep=True)
        # KWin's test switches: KWIN_SCREENSHOT_NO_PERMISSION_CHECKS for its ScreenShot2 interface (the probe's
        # screenshots); KWIN_WAYLAND_NO_PERMISSION_CHECKS offers the restricted globals without a desktop file that
        # names them (KWin's wayland_server.cpp) - the probe binds one of them alone, fake input, for its presses
        env = dict(self.env, KWIN_SCREENSHOT_NO_PERMISSION_CHECKS="1", KWIN_WAYLAND_NO_PERMISSION_CHECKS="1",
                   QT_LOGGING_RULES=KWIN_LOGGING, LIBGL_ALWAYS_SOFTWARE="1", **more)
        argv = (["kwin_wayland", "--virtual", "--width", str(WIDTH), "--height", str(HEIGHT), "--socket", SOCKET]
                + extra + [str(script)])
        started = time.monotonic()
        self.compositor_proc = proc = self.spawn("kwin", argv, env)
        up = self._socket_up(SOCKET, 20)
        socket_at = time.monotonic() - started

        def answers() -> str:
            if proc.poll() is not None:
                return "gone"
            try:
                Wire(str(self.runtime / SOCKET), timeout=2.0).close()
            except (OSError, WireError):
                return ""
            return "yes"

        said = wait_for(answers, max(1.0, KWIN_GATE_S - socket_at), every=0.5) if up else ""
        answer_at = time.monotonic() - started
        found: dict[str, str] = {}
        still = said
        if said == "yes" and "--xwayland" in extra:
            found = self._env_file(env_file, 25)
            still = answers()  # (round 3: KWin answered once, then hung as XWayland started)
        text = (f"socket {'after %.1f s' % socket_at if up else 'none within 20 s'}; "
                + {"yes": f"first answer to a Wayland client after {answer_at:.1f} s",
                   "gone": f"KWin ended after {answer_at:.1f} s (exit {proc.returncode})"}.get(
                    said, f"no answer to a Wayland client within {answer_at:.1f} s")
                + (f"; session script run after {time.monotonic() - started:.1f} s (XWayland up)"
                   if found.get("WAYLAND_DISPLAY") else "; session script not run within 25 s more (XWayland "
                   "not up)" if said == "yes" and "--xwayland" in extra else "")
                + ("" if still == said else f"; then {'no answer any more' if still != 'gone' else 'KWin ended'}"))
        self.rep.fact(f"kwin way {n}: {name}", text, argv=argv[1:-1], env=sorted(more))
        if still != "yes" or ("--xwayland" in extra and not found.get("WAYLAND_DISPLAY")):
            self._kwin_stuck(f"way {n}", gdb=still != "gone" and n == 1)  # (the stacks once: the job's time)
        if still != "yes":
            _kill_group(proc)
            self.procs.remove(proc)
            (self.logs / "kwin.log").replace(self.logs / f"kwin-way{n}.log")
            self.compositor_proc = None
            return False
        self.wayland = found.get("WAYLAND_DISPLAY") or SOCKET
        self.display = found.get("DISPLAY", "")
        self.xauthority = found.get("XAUTHORITY", "")
        self.kwin_way = name
        self.without_x = "--xwayland" not in extra
        return True

    kwin_way = ""
    without_x = False  # (a compositor started without XWayland: no X display to wait for)

    def _kwin_stuck(self, title: str, gdb: bool) -> None:
        """What KWin is doing where it does not answer, into the job's log: the end of its log, the processes started
        since the probe began (their state and kernel wait), and with *gdb* the stacks of its threads - the main
        thread's whole, the others' tops."""
        import shutil

        def say(what: str, lines: list[str]) -> None:
            for line in lines:
                print(f"wayland-log: {self.compositor} {title} {what}: {line.rstrip()[:300]}", flush=True)

        try:
            log = (self.logs / "kwin.log").read_text("utf-8", "replace").splitlines()
        except OSError:
            log = []
        say("log", [ln for ln in log if ln.strip()][-40:])
        age = time.time() - self.rep.started + 2
        _code, out, _err = sh(["ps", "-eo", "pid,ppid,etimes,stat,wchan:24,args", "--sort=start_time"], timeout=10)
        rows = [ln for ln in out.splitlines()[1:] if ln.split()[2:3] and ln.split()[2].isdigit()
                and int(ln.split()[2]) <= age and " ps -eo " not in ln]
        say("process", rows[-40:])
        proc = self.compositor_proc
        if not gdb or proc is None or proc.poll() is not None or not shutil.which("gdb"):
            if gdb:
                say("stacks", ["no gdb on the runner" if not shutil.which("gdb") else "KWin no longer runs"])
            return
        root = [] if os.geteuid() == 0 else ["sudo", "-n"]  # (the stacks of a process not its own child: root's)
        code, out, err = sh(root + ["timeout", "40", "gdb", "-p", str(proc.pid), "-batch", "-nx",
                                    "-iex", "set debuginfod enabled off", "-ex", "thread apply all bt 40"], timeout=55)
        blocks: list[list[str]] = []
        for line in out.splitlines():
            if line.startswith("Thread "):
                blocks.append([line])
            elif line.startswith("#") and blocks:
                blocks[-1].append(line)
        if not blocks:
            say("stacks", [f"none read (exit {code}): {first_line(err)}"])
            return
        main = [b for b in blocks if b[0].startswith("Thread 1 ")]
        others = [b for b in blocks if not b[0].startswith("Thread 1 ")]
        say("stacks", [ln for b in main for ln in b] + [ln for b in others for ln in b[:7]][:160])

    def connect_bus(self) -> None:
        if self.bus is None:
            self.bus = Bus()
        names = ("WAYLAND_DISPLAY", "DISPLAY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "XDG_RUNTIME_DIR",
                 "XDG_CONFIG_HOME", "SWAYSOCK")
        activation = {k: self.env[k] for k in names if self.env.get(k)}
        if self.compositor == "kwin":  # (xdg-desktop-portal-kde, a Qt program, on Wayland: Qt 5 would take X11)
            activation["QT_QPA_PLATFORM"] = "wayland"
        self.bus.update_activation_environment(activation)
        frontend = "/usr/libexec/xdg-desktop-portal"
        if PORTAL_NAME in self.bus.names() and Path(frontend).exists():
            # (a program had the bus start the portal before the activation environment was set - round 5, KWin 6:
            # it knew no desktop and loaded no backend of KDE's -, or the first session's portal, its backends tied
            # to that session's compositor: one started with this session's environment takes its name over)
            proc = self.spawn("portal", [frontend, "--replace"], self.wayland_env())

            def owned() -> bool:
                try:
                    return self.bus.owner_pid(PORTAL_NAME) == proc.pid
                except DBusError:  # (no owner for a moment while the name passes)
                    return False

            took = wait_for(owned, 10, every=0.2)
            self.rep.fact("portal frontend", "running before the activation environment was set: replaced by one "
                          "started with the session's environment (--replace), "
                          + ("which owns the name" if took else
                             f"which did not take the name within 10 s ({self.log_tail('portal', 3)})"))
        if self.compositor == "sway":
            # xdg-desktop-portal-wlr started by the probe itself, before the portal would start it, with its own log
            # at the DEBUG level (-l; -r takes the bus name over): round 3's screen cast was refused with "Operation
            # not permitted" and nothing more
            name, program = "org.freedesktop.impl.portal.desktop.wlr", "/usr/libexec/xdg-desktop-portal-wlr"
            if not Path(program).exists():
                self.rep.fact("xdg-desktop-portal-wlr", f"not started by the probe: no {program}")
            else:
                self.spawn("xdpw", [program, "-l", "DEBUG", "-r"], self.wayland_env())
                up = wait_for(lambda: name in self.bus.names(), 10, every=0.2)
                self.rep.fact("xdg-desktop-portal-wlr", ("started by the probe with its own log (-l DEBUG)" if up else
                                                         "not on the bus within 10 s: the portal starts its own")
                              + f"; log: {self.log_tail('xdpw', 4)}")
        self.portal = Portal(self.bus)
        if self.compositor == "gnome" and self.gnome_shell:
            up = wait_for(lambda: "org.gnome.Shell" in self.bus.names(), 60, every=0.5)
            self.rep.fact("gnome-shell on the bus", "yes (unsafe mode, a test switch)" if up else "no")
            if up:
                self.gnome_overview()

    def gnome_overview(self) -> bool:
        """GNOME Shell's overview, which it shows at the end of its start-up, hidden - and seen hidden, with the
        start-up over, twice half a second apart - before any window of the probe's is shown, and again before the
        presses (round 1 asked once, before the shell's object was there; round 2 saw it hidden before the start-up
        was over, and the overview came over the first press). The hide is asked only once the start-up is over
        (GNOME_OVERVIEW_JS). Eval answers once the shell has made its object. True where it was seen so; where it was
        not, the fact gives the shell's last answer (the start-up not over, the overview shown, or moving)."""
        started = time.monotonic()
        answers: list[Any] = []
        oks: list[bool] = []

        def hidden() -> bool:
            try:
                state = self.shell_eval(GNOME_OVERVIEW_JS)
            except DBusError:
                return False
            answers.append(state)
            oks.append(isinstance(state, dict) and state.get("starting") is not True and not state.get("visible")
                       and not state.get("moving"))
            return len(oks) >= 2 and oks[-1] and oks[-2]

        done = bool(wait_for(hidden, 45, every=0.5))
        self.rep.fact("overview", f"hidden with the start-up over, seen so after {time.monotonic() - started:.1f} s"
                      if done else f"not seen hidden within 45 s (the shell's last answer: "
                                   f"{answers[-1] if answers else 'none'})")
        return done

    # ------------------------------------------------------------------ the globals
    def globals_facts(self) -> None:
        self.wire = Wire(str(self.runtime / self.wayland))
        listed = sorted((interface, version) for interface, version in self.wire.globals.values())
        whom = ("to the probe, KWin's restricted ones among them (KWIN_WAYLAND_NO_PERMISSION_CHECKS, a test switch: "
                "an ordinary program has them only where a desktop file names them)" if self.compositor == "kwin"
                else "to an ordinary client")
        self.rep.fact("globals", f"{len(listed)} advertised {whom}", all=[f"{i} v{v}" for i, v in listed])
        have = {i: v for i, v in listed}
        for interface, label in INTERESTING.items():
            self.rep.fact(f"global {label}", f"yes v{have[interface]}" if interface in have else "no")
        found = seat_and_outputs(self.wire)
        self.rep.fact("seat capabilities", "; ".join(", ".join(s.get("capabilities", ["?"])) for s in found["seats"])
                      or "no seat")
        self.rep.fact("outputs", "; ".join(
            f"{o.get('name', '?')} mode {o.get('mode')} scale {o.get('scale', 1)} logical "
            f"{o.get('logical position')} {o.get('logical size')}" for o in found["outputs"]) or "none")

    # ------------------------------------------------------------------ the portals
    def portal_facts(self) -> None:
        interfaces = self.portal.interfaces()
        wanted = [i for i in interfaces if i.startswith("org.freedesktop.portal.")]
        self.rep.fact("portal interfaces", ", ".join(i.rsplit(".", 1)[1] for i in wanted) or "none")
        self.portal_interfaces = set(interfaces)
        for interface, props in PORTAL_PROPERTIES.items():
            short = interface.rsplit(".", 1)[1]
            if interface not in interfaces:
                self.rep.fact(f"portal {short}", "not offered")
                continue
            values = {}
            for prop in props:
                try:
                    values[prop] = self.bus.prop(PORTAL_NAME, PORTAL_PATH, interface, prop)
                except DBusError as e:
                    values[prop] = f"error: {e}"
            text = ", ".join(f"{k} {v}" for k, v in values.items())
            if interface == SC and isinstance(values.get("AvailableSourceTypes"), int):
                kinds = values["AvailableSourceTypes"]
                text += " (" + "+".join(n for bit, n in ((MONITOR, "monitor"), (WINDOW, "window"),
                                                         (VIRTUAL, "virtual")) if kinds & bit) + ")"
                if isinstance(values.get("version"), int):
                    text += "; restore tokens " + ("yes" if values["version"] >= 4 else "no")
            self.rep.fact(f"portal {short}", text)
        backends = sorted(n for n in self.bus.names() if n.startswith("org.freedesktop.impl.portal."))
        self.rep.fact("portal backends on the bus", ", ".join(backends) or "none")

    # ------------------------------------------------------------------ GNOME and KWin's own interfaces
    def shell_eval(self, code: str) -> Any:
        ok, said = self.bus.call(*SHELL, "Eval", "(s)", (code,), "(bs)", timeout=20)
        if not ok:
            raise DBusError(f"Shell.Eval refused or failed: {said[:200]}")
        try:
            value = json.loads(said) if said else None
            return json.loads(value) if isinstance(value, str) and value[:1] in "[{" else value
        except json.JSONDecodeError:
            return said

    def kwin_windows(self) -> dict[str, Any]:
        script = self.runtime / "waylandprobe-windows.js"
        script.write_text(KWIN_WINDOWS_JS, "utf-8")
        plugin = f"waylandprobe{time.monotonic_ns()}"
        sid, printed = self.bus.watch("org.kde.kwin.Script", "print")
        log_before = len(self.log_tail("kwin", 100000))
        try:
            number = self.bus.call(*KWIN_SCRIPTING, "loadScript", "(ss)", (str(script), plugin), "(i)")[0]
            ran = ""
            for path in (f"/Scripting/Script{number}", f"/{number}"):
                try:
                    self.bus.call("org.kde.KWin", path, "org.kde.kwin.Script", "run")
                    ran = path
                    break
                except DBusError:
                    continue
            if not ran:
                raise DBusError(f"KWin loaded the script ({number}) but no object ran it")
            self.bus.spin(lambda: len(printed) >= 2, 3.0)
            lines = [str(params[0]) for _obj, params in printed]
            if not any(line.startswith("WAYLANDPROBE-WINDOWS") for line in lines):
                time.sleep(1.0)
                lines = [ln for ln in self.log_tail("kwin", 100000)[log_before:].split(" / ") if "WAYLANDPROBE" in ln]
            out: dict[str, Any] = {"via": "D-Bus print signal" if printed else "KWin's log"}
            for line in lines:
                for key in ("WAYLANDPROBE-WINDOWS", "WAYLANDPROBE-STACKING"):
                    if key in line and key not in out:
                        out[key] = json_after(line, key)
            return out
        finally:
            self.bus.unwatch(sid)
            try:
                self.bus.call(*KWIN_SCRIPTING, "unloadScript", "(s)", (plugin,), "(b)")
            except DBusError:
                pass

    def windows_seen(self) -> tuple[str, list[dict[str, Any]], Any]:
        """(how, the windows the compositor tells of with their places, more) - sway's IPC, KWin's scripting, GNOME
        Shell's Eval (unsafe mode); weston tells nothing."""
        if self.compositor == "sway":
            code, out, err = sh(["swaymsg", "-t", "get_tree", "-r"], env=self.env, timeout=10)
            if code != 0:
                raise RuntimeError(f"swaymsg: {first_line(err)}")
            found: list[dict[str, Any]] = []

            def walk(node: dict[str, Any]) -> None:
                if node.get("pid"):
                    props = node.get("window_properties") or {}
                    r = node.get("rect") or {}
                    found.append({"title": node.get("name") or "", "cls": node.get("app_id") or props.get("class"),
                                  "shell": node.get("shell"), "x": r.get("x"), "y": r.get("y"), "w": r.get("width"),
                                  "h": r.get("height"), "full": node.get("fullscreen_mode"),
                                  "focus": node.get("focused")})
                for child in (node.get("nodes") or []) + (node.get("floating_nodes") or []):
                    walk(child)

            walk(json.loads(out))
            return "sway's IPC (GET_TREE)", found, None
        if self.compositor == "kwin":
            said = self.kwin_windows()
            return f"KWin's scripting ({said.get('via')})", said.get("WAYLANDPROBE-WINDOWS") or [], \
                said.get("WAYLANDPROBE-STACKING")
        if self.compositor == "gnome" and self.gnome_shell:
            return "GNOME Shell's Eval (unsafe mode, a test switch)", self.shell_eval(GNOME_WINDOWS_JS) or [], None
        return "", [], None

    # ------------------------------------------------------------------ screenshots
    def screenshot(self, name: str) -> Any:
        """The output as an RGB array (H x W x 3) by the compositor's own facility, kept as shots/NAME.png; None where
        there is none (the fact "screenshots" says why)."""
        np = _numpy()
        from PIL import Image

        img = None
        how = ""
        if self.compositor == "sway":
            done = subprocess.run(["grim", "-t", "ppm", "-"], env=self.wayland_env(), capture_output=True, timeout=30)
            if done.returncode != 0:
                raise RuntimeError(f"grim: {first_line(done.stderr.decode('utf-8', 'replace'))}")
            w, h, data = parse_ppm(done.stdout)
            img, how = np.frombuffer(data, np.uint8).reshape(h, w, 3), "grim (wlr-screencopy)"
        elif self.compositor == "weston":
            folder = self.runtime / f"shots-{name}"
            folder.mkdir(exist_ok=True)
            started = time.time()
            code, out, err = sh(["weston-screenshooter"], env=self.wayland_env(), cwd=folder, timeout=30)
            files = sorted(folder.glob("*.png")) or sorted(
                p for p in Path.home().glob("wayland-screenshot*.png") if p.stat().st_mtime >= started - 1)
            if not files:
                raise RuntimeError(f"weston-screenshooter: exit {code}: {first_line(err) or first_line(out)}")
            img, how = np.asarray(Image.open(files[-1]).convert("RGB")), "weston-screenshooter (--debug)"
        elif self.compositor == "gnome":
            path = self.runtime / f"{name}.png"
            if self.gnome_shell:
                ok, used = self.bus.call(*SHELL_SHOT, "Screenshot", "(bbs)", (False, False, str(path)), "(bs)",
                                         timeout=30)
                if ok:
                    img, how = np.asarray(Image.open(used).convert("RGB")), "Shell.Screenshot (unsafe mode)"
            if img is None:
                frame = self.cast_record("area", (0, 0, WIDTH, HEIGHT), keep=True)
                img, how = frame.get("array"), "Mutter's ScreenCast RecordArea"
        elif self.compositor == "kwin":
            try:
                img, how = self.kwin_screenshot(), "KWin's ScreenShot2 (test switch)"
            except Exception as e:  # (ScreenShot2 needs an effect KWin may not load: its output stream instead)
                frame = self.cast_record("monitor", None, keep=True)
                img = frame.get("array")
                how = f"KWin's screencast protocol, its output (test switch; ScreenShot2: {type(e).__name__}: {e})"
                if img is None:
                    raise RuntimeError(f"{how}; the stream: {frame.get('error')} {frame.get('parameters')}") from e
        if img is None:
            return None
        Image.fromarray(np.ascontiguousarray(img)).save(self.shots / f"{name}.png", optimize=True)
        self.shot_how = how
        return img

    def kwin_screenshot(self) -> Any:
        np = _numpy()
        Gio = self.bus.Gio
        read_end, write_end = os.pipe()
        fds = Gio.UnixFDList()
        fds.append(write_end)
        os.close(write_end)
        chunks: list[bytes] = []

        def drain() -> None:
            while True:
                data = os.read(read_end, 1 << 20)
                if not data:
                    break
                chunks.append(data)

        reader = threading.Thread(target=drain, daemon=True)
        reader.start()
        try:
            try:
                results, _out = self.bus.call(*KWIN_SHOT, "CaptureWorkspace", "(a{sv}h)", ({}, 0), "(a{sv})",
                                              timeout=30, fds=fds)
            except DBusError:  # (an older ScreenShot2 without it: the screen the pointer is on, the only one here)
                results, _out = self.bus.call(*KWIN_SHOT, "CaptureActiveScreen", "(a{sv}h)", ({}, 0), "(a{sv})",
                                              timeout=30, fds=fds)
        finally:
            for fd in fds.steal_fds():  # (the pipe's write end this process still held: the reader's EOF)
                os.close(fd)
        reader.join(30)
        os.close(read_end)
        info = results[0] if isinstance(results, tuple) else results
        width, height, stride, fmt = (int(info.get(k, 0)) for k in ("width", "height", "stride", "format"))
        data = b"".join(chunks)
        if not width or len(data) < stride * height:
            raise RuntimeError(f"ScreenShot2 gave {len(data)} bytes for {info}")
        rows = np.frombuffer(data[: stride * height], np.uint8).reshape(height, stride)[:, : width * 4]
        pixels = rows.reshape(height, width, 4)
        if fmt in (4, 5, 6):  # (QImage's RGB32 / ARGB32 / ARGB32_Premultiplied: B, G, R, A in memory)
            return pixels[:, :, 2::-1].copy()
        return pixels[:, :, :3].copy()

    # ------------------------------------------------------------------ the windows over each other
    def windows_phase(self) -> None:
        self.pointer = step(self.rep, "input for the press test", self.open_pointer)
        native = self.child("native", "child-native", self.wayland_env())
        ready = native.wait_line("ready", 20)
        self.rep.fact("native window (GTK 3, Wayland)", "shown" if ready else f"not shown: {native.tail()}")
        if self.display:
            xwin = self.child("x", "child-x", self.x_env())
            ready = xwin.wait_line("ready", 25)
            notes = [ln for ln in xwin.lines() if ln.startswith(("xa input", "xb shown", "x-repo-error"))]
            self.rep.fact("XWayland windows (Tk, the X11 port's overlay)",
                          ("shown; " if ready else "not all shown; ") + "; ".join(notes), log=xwin.tail(12))
            frame = xwin.wait_line("tk-frame XA", 1)
            if frame:
                self.rep.fact("round 1's Tk input regions", "set on Tk's inner window, not its top-level one (a probe "
                              "artefact: XA's other half and XD were taken by Tk's wrapper)" if
                              frame.split("wm frame ")[1].split(",")[0] == frame.split("Tk's window ")[1].split(",")[0]
                              else "set on the top-level window as made", said=frame)
        else:
            self.rep.fact("XWayland windows (Tk, the X11 port's overlay)", "no XWayland display")
        layer = self.child("layer", "child-layer", self.wayland_env())
        said = layer.wait_line("layer-shell supported", 15) or ""
        shown = layer.wait_line("ready", 10) if not said.endswith("False") else None
        self.rep.fact("layer-shell surface (GTK 3, gtk-layer-shell)",
                      ("shown" if shown else "not shown") + f" ({said or layer.tail()})")
        time.sleep(2.5)
        if self.compositor == "gnome" and self.gnome_shell:
            step(self.rep, "overview", self.gnome_overview)  # (again: nothing of the shell's over the windows)
        step(self.rep, "X max", self.x_facts, "max")  # (first: the XViewer's place, which `look` names)
        self.look("max")
        if self.pointer is not None:
            step(self.rep, "press test", self.press_test)
        step(self.rep, "raw layer-shell client", self.raw_layer)
        step(self.rep, "layer areas", self.layer_areas)
        step(self.rep, "keys", self.keys_test)
        native.command("fullscreen")
        time.sleep(2.5)
        step(self.rep, "X full", self.x_facts, "full")
        self.look("full")
        if "x" in self.children:
            self.children["x"].command("raise")
            time.sleep(1.5)
            self.look("full+raise")
        step(self.rep, "panes over the full-screen window", self.panes_over_full)

    def look(self, phase: str) -> None:
        """The screen of *phase* ("max": the native window maximised; "full": full screen; "full+raise": the X
        windows raised again since) read at each sample and searched for each colour's box; the compositor's word on
        the windows' places beside it."""
        try:
            how, windows, more = self.windows_seen()
            if how:
                native = next((w for w in windows if NATIVE_TITLE in str(w.get("title"))), None)
                self.rep.fact(f"{phase}: places told by the compositor",
                              f"{how}: native at " + (f"({native['x']},{native['y']},{native['w']},{native['h']})"
                                                       if native else "not found")
                              + f"; {len(windows)} window(s)", windows=windows, stacking=more)
            elif phase == "max":
                self.rep.fact(f"{phase}: places told by the compositor", "no way here")
        except Exception as e:
            self.rep.fact(f"{phase}: places told by the compositor", f"probe error: {type(e).__name__}: {e}")
        img = step(self.rep, f"{phase}: screenshot", self.screenshot, f"windows-{phase.replace('+', '-')}")
        if img is None:
            if f"{phase}: screenshot" not in self.rep.facts:
                self.rep.fact(f"{phase}: screenshot", "none")
            return
        self.rep.fact(f"{phase}: screenshot", f"{img.shape[1]}x{img.shape[0]} by {self.shot_how}")
        got = {name: pixel(img, point) for name, (point, _want) in SAMPLES.items()}
        under_viewer = {name for name, (point, _want) in SAMPLES.items() if inside(point, self.viewer_rect)}

        def verdict(name: str) -> str:
            text = colour_name(got[name])
            return text + (" (the XViewer lies there)" if name in under_viewer else "")

        self.rep.fact(f"{phase}: native window", verdict("native"))
        if same_colour(got["XA-left"], RED) and same_colour(got["XA-right"], RED):
            xa = "drawn"
        else:
            xa = f"left {verdict('XA-left')}, right {verdict('XA-right')}"
        self.rep.fact(f"{phase}: XA (Tk override-redirect) over native", xa)
        if same_colour(got["XB-left"], BLUE) and same_colour(got["XB-right"], GREEN):
            xb = "drawn with per-pixel alpha (clear half shows the native window)"
        else:
            xb = f"opaque half {verdict('XB-left')}, clear half {verdict('XB-right')}"
        self.rep.fact(f"{phase}: XB (ARGB overlay) over native", xb)
        if same_colour(got["XC"], XC_OVER_GREEN):
            xc = "blended at its opacity"
        elif same_colour(got["XC"], MAGENTA):
            xc = "opaque (the whole-window opacity is not applied)"
        else:
            xc = verdict("XC")
        self.rep.fact(f"{phase}: XC (Tk -alpha 0.5) over native", xc)
        self.rep.fact(f"{phase}: layer-shell surface", "drawn" if same_colour(got["L"], YELLOW) else verdict("L"))
        scale = img.shape[1] / WIDTH
        boxes = []
        for label, colour in (("XA", RED), ("XB", BLUE), ("XC", XC_OVER_GREEN), ("XC opaque", MAGENTA),
                              ("L", YELLOW), ("XViewer", CYAN)):
            box = colour_box(img, colour)
            if box is not None:
                boxes.append(f"{label} {box[:4]}")
        self.rep.fact(f"{phase}: colour boxes (screen pixels, x{scale:g})", "; ".join(boxes) or "none of them",
                      asked={k: v for k, v in RECTS.items()})

    viewer_rect: tuple[int, int, int, int] | None = None
    xover_points: dict[str, tuple[tuple[int, int], tuple[int, int, int]]] = {}  # (`x_over_x`'s, for `cast_viewer`)
    shot_how = ""
    raw: WaylandLayer | None = None  # (`raw_layer`'s, while its presses are made)
    keys_layer: WaylandLayer | None = None  # (`keys_on_layer`'s)
    outputs = 1  # the compositor's outputs (2 in the second session, `two_outputs`)
    want_x = True  # whether the start waits for XWayland's display (not in the second session)
    render_node = ""  # the render node sway's second session draws on, where the job made one

    # ------------------------------------------------------------------ the presses
    def open_pointer(self) -> Any:
        own = self.compositor_proc is not None and self.compositor_proc.poll() is None
        if self.compositor == "sway":
            # (the probe's own sway: its socket lies in the probe's own runtime folder)
            if not own or not str(self.runtime / self.wayland).startswith(str(self.runtime)):
                raise RuntimeError("not the probe's own compositor")
            virtual = VirtualPointer(self.wire, (WIDTH, HEIGHT))
            time.sleep(0.5)
            caps = seat_and_outputs(self.wire)["seats"]
            self.rep.fact("input for the press test", "sway's seat command on the probe's own sway, beside wlroots' "
                          "virtual pointer made before XWayland started (the seat's pointer); seat now "
                          + "; ".join(", ".join(s.get("capabilities", [])) for s in caps))
            return SwaySeatPointer(self.env, keep=virtual)
        if self.compositor == "gnome":
            owner = self.bus.owner_pid(MUTTER_RD[0])
            if not own or owner != self.compositor_proc.pid:
                raise RuntimeError(f"{MUTTER_RD[0]} belongs to process {owner}, not the probe's own compositor")
            pointer = MutterPointer(self)
            self.rep.fact("input for the press test", "Mutter's own RemoteDesktop D-Bus interface on the probe's own "
                          f"gnome-shell (stream {pointer.stream_path}, node {pointer.node})")
            return pointer
        if self.compositor == "kwin":
            if not own or not str(self.runtime / self.wayland).startswith(str(self.runtime)):
                raise RuntimeError("not the probe's own compositor")
            if self.wire is None:  # (round 2's AttributeError: KWin had not answered the globals' request)
                raise RuntimeError("no Wayland connection to KWin: it did not answer the request for its globals")
            pointer = KWinFakeInput(self.wire)
            self.rep.fact("input for the press test", f"KWin's fake-input protocol v{pointer.version} on the probe's "
                          "own KWin (KWIN_WAYLAND_NO_PERMISSION_CHECKS, a test switch)")
            return pointer
        self.rep.fact("input for the press test", "none used here (no test-only input facility of this compositor's "
                      "is used)")
        return None

    def close_pointer(self) -> None:
        if self.pointer is not None:
            self.pointer, pointer = None, self.pointer
            pointer.stop()
            self.rep.fact("press test end", "the probe's input closed (before any portal request)")

    def press(self, label: str, point: tuple[int, int], want: str, pointer: Any = None, note: str = "",
              moved: bool = False) -> str:
        """A press at *point* (the fact "press at LABEL POINT"), looked at while it is held: who of the probe's
        windows said they got it; XWayland's own pointer before and while it is held (XQueryPointer: there or not, the
        X window under it, the first button held or not) - the press reached XWayland or it did not -; on GNOME the
        actor Mutter itself picks at the point (Shell.Eval, the compositor's own answer). *want*: who would get it
        where the input regions are honoured. What the fact says first: who got it."""
        pointer = pointer or self.pointer
        xwin = self.children.get("x")
        for c in self.children.values():
            c.new_lines()
        if self.raw is not None:
            self.raw.presses()  # (only what this press brings)
        if moved:  # (from a few pixels away first: the pointer moves onto the point, whatever it last did)
            pointer.move(point[0] + 5, point[1] + 5)
            time.sleep(0.15)
        pointer.move(*point)
        time.sleep(0.25)
        details: dict[str, Any] = {}
        if xwin is not None:
            details["X before"] = json_after(xwin.ask("where", "x-where", 5) or "", "x-where")
        if self.compositor == "gnome" and self.gnome_shell:
            try:
                details["Mutter picks"] = self.shell_eval(GNOME_PICK_JS % point)
            except Exception as e:
                details["Mutter picks"] = f"probe error: {type(e).__name__}: {e}"
        pointer.button(True)
        time.sleep(0.25)
        if xwin is not None:
            details["X held"] = json_after(xwin.ask("where", "x-where", 5) or "", "x-where")
        pointer.button(False)
        time.sleep(0.6)
        who = []
        for c in self.children.values():
            for line in c.new_lines():
                if line.startswith("press native"):
                    who.append("native")
                elif line.startswith("press layer"):
                    who.append("layer")
                elif line.startswith("x-press "):
                    who.append(line.split()[1])
        notes = []
        if self.raw is not None:
            events = self.raw.presses()
            pressed = [e for e in events if e[0] == PRESS]
            if pressed:
                who.append("raw layer")
                notes.append(f"the raw layer's press at {pressed[0][1:3]} in it (button {pressed[0][3]}), "
                             f"{sum(e[0] == MOVE for e in events)} move(s) over it")
        got = ", ".join(sorted(set(who))) or "nobody of the probe's"
        held = details.get("X held")
        if isinstance(held, dict) and held:
            there = abs(held.get("x", -9) - point[0]) <= 2 and abs(held.get("y", -9) - point[1]) <= 2
            notes.append("XWayland: " + ("pointer there" if there else f"pointer at ({held.get('x')}, {held.get('y')})")
                         + (", button held (the press reached XWayland)" if held.get("held") else
                            ", no button held (the press did not reach XWayland)")
                         + f", under it {held.get('under')}")
        picked = details.get("Mutter picks")
        if isinstance(picked, dict):
            notes.append(f"Mutter picks {picked.get('window') or picked.get('chain')}")
        if note:
            notes.append(note)
        text = got + ("" if got == want else f" (were the input regions honoured: {want})")
        self.rep.fact(f"press at {label} {point}", text + ("; " + "; ".join(notes) if notes else ""),
                      how=getattr(pointer, "how", ""), **details)
        return got

    def press_test(self) -> None:
        """The presses over the native window (PRESSES: the controls first); then, where XB lets presses through to
        the native window at all, XB taking the pointer on its left half while shown and letting it go again, each
        way of TAKE_WAYS after the change (on GNOME with the time until Mutter's own pick follows); then XH, a second
        overlay that takes the pointer from its first showing, shown over XB's left half and hidden again."""
        through = ""
        # (round 3, GNOME: the first press of the run reached no one, though Mutter picked the XViewer there - the
        # remote-desktop pointer's first move: one move first, onto the native window, no press)
        self.pointer.move(WIDTH // 2, HEIGHT - 20)
        time.sleep(0.3)
        for label, point, want in PRESSES:
            if label.startswith("L ") and not self.children["layer"].wait_line("ready", 0.1):
                continue
            if label.startswith(("control: XA", "control: XC", "control: XViewer", "XA", "XB")) \
                    and "x" not in self.children:
                continue
            got = self.press(label, point, want)
            if label.startswith("XB's clear half"):
                through = got
        xwin = self.children.get("x")
        if xwin is None:
            return
        if through != "native":
            self.rep.fact("XB taking the pointer while shown", f"not tried: a press on XB's clear half went to "
                          f"{through or 'no one'}, not through to the native window (nothing to take back from)")
            return
        left, right = SAMPLES["XB-left"][0], SAMPLES["XB-right"][0]
        for way, done in TAKE_WAYS.items():
            moved = way.endswith("-moved")
            way = way.removesuffix("-moved")
            said = xwin.ask(f"xb-take left {way}", "x-take", 5)
            if not said or not said.endswith("True"):
                self.rep.fact(f"XB taking its left half, then {done}", f"not tried: the input region not changed "
                              f"({said or xwin.tail(2)})")
                continue
            followed = self.pick_follows(left, "WaylandProbe XB")
            self.press(f"XB taking its left half, then {done}: its left half", left, "XB", note=followed,
                       moved=moved)
            self.press(f"XB taking its left half, then {done}: its right half", right, "native", moved=moved)
            said = xwin.ask(f"xb-take none {way}", "x-take", 5)
            followed = self.pick_follows(left, NATIVE_TITLE)
            self.press(f"XB letting go again, then {done}: its left half", left, "native", note=followed,
                       moved=moved)
        said = xwin.ask("xh-show", "x-xh", 10)
        if not said or not said.endswith("True"):
            self.rep.fact("XH (a second overlay taking the pointer from its first showing)",
                          f"not shown ({said or xwin.tail(2)})")
            return
        followed = self.pick_follows(left, "WaylandProbe XH")
        self.press("XH (a second overlay taking the pointer from its first showing) over XB's left half", left, "XH",
                   note=followed)
        xwin.ask("xh-hide", "x-xh", 5)
        followed = self.pick_follows(left, NATIVE_TITLE)
        self.press("XH hidden again: XB's left half", left, "native", note=followed)

    def pick_follows(self, point: tuple[int, int], title: str, timeout: float = 2.5) -> str:
        """(GNOME) How long until the window Mutter itself picks at *point* is the one titled *title* - asked every
        tenth of a second -, as a note for the press that follows; "" elsewhere."""
        if self.compositor != "gnome" or not self.gnome_shell:
            return ""
        started = time.monotonic()
        last: Any = None
        while time.monotonic() - started < timeout:
            try:
                last = (self.shell_eval(GNOME_PICK_JS % point) or {}).get("window")
            except Exception as e:
                return f"Mutter's pick not asked ({type(e).__name__})"
            if last and title in str(last):
                return f"Mutter's pick was {title} after {1000 * (time.monotonic() - started):.0f} ms"
            time.sleep(0.1)
        return f"Mutter's pick still {last} after {timeout:g} s"

    def x_over_x(self) -> None:
        """The X11 layer over a viewer that is an XWayland window too (the X11 port as it is, under XWayland): the
        native window closed, XD (Tk, override-redirect, its input region made empty once shown) and XE (the X11
        port's own overlay, its input region empty as made) laid over the XViewer's first two thirds; what is drawn,
        X's own hit test, and who gets a press - the control on the XViewer's last third first -; then XE taking the
        pointer while shown (its editing) and letting it go."""
        if "x" not in self.children or not self.display:
            self.rep.fact("x over x", "no XWayland windows")
            return
        native = self.children.get("native")
        if native is not None:
            native.stop()
            del self.children["native"]
        xwin = self.children["x"]
        said = xwin.ask("xd", "xd at", 10)
        if not said:
            self.rep.fact("x over x", f"XD and XE not shown: {xwin.tail()}")
            return
        self.rep.fact("x over x: XD and XE", said.split(" ", 1)[1])
        words = said.replace(";", "").split()
        xd = tuple(int(v) for v in words[2:6])
        at = words.index("xe")
        xe = tuple(int(v) for v in words[at + 2: at + 6])
        at = words.index("control")
        control = (int(words[at + 2]), int(words[at + 3]))
        time.sleep(1.5)
        self.xover_points = points = {"XD (Tk, input region empty)": ((xd[0] + xd[2] // 2, xd[1] + xd[3] // 2), WHITE),
                  "XE (the X11 port's overlay, input region empty)": ((xe[0] + xe[2] // 2, xe[1] + xe[3] // 2),
                                                                      MAGENTA),
                  "control: the XViewer's last third": (control, CYAN)}
        img = step(self.rep, "x over x: screenshot", self.screenshot, "x-over-x")
        if img is not None:
            for name, (point, want) in points.items():
                got = pixel(img, point)
                self.rep.fact(f"x over x: {name} drawn", "as asked" if same_colour(got, want) else colour_name(got))
        for name, (point, _want) in points.items():
            hit = xwin.ask(f"hit {point[0]} {point[1]}", "x-hit", 5)
            self.rep.fact(f"x over x: X's own hit test at {name.split(' (')[0]}",
                          hit.split(" ", 3)[3] if hit else "no answer")
        if self.pointer is None:
            return
        names = list(points)
        self.press(f"x over x: {names[2]}", points[names[2]][0], "XViewer")
        self.press(f"x over x: {names[0]}", points[names[0]][0], "XViewer")
        self.press(f"x over x: {names[1]}", points[names[1]][0], "XViewer")
        for how, want in (("all", "XE"), ("none", "XViewer")):
            said = xwin.ask(f"xe-take {how}", "x-take", 5)
            if not said or not said.endswith("True"):
                self.rep.fact(f"x over x: XE taking {how}", f"not tried ({said})")
                continue
            time.sleep(0.5)
            label = "XE taking the pointer while shown" if how == "all" else "XE letting it go again"
            self.press(f"x over x: {label}", points[names[1]][0], want)

    # ------------------------------------------------------------------ the X side (the X11 port's code under XWayland)
    def x_facts(self, phase: str) -> None:
        """What the X11 port's own code sees under XWayland, asked of the X child (its Xlib calls have no time limit:
        never in the probe's own process)."""
        xwin = self.children.get("x")
        if not self.display or xwin is None:
            self.rep.fact(f"X {phase}", "no XWayland windows")
            return
        said = xwin.ask(f"facts {phase}", f"x-facts {phase}", 20)
        found = json_after(said or "", f"x-facts {phase}")
        if not isinstance(found, dict):
            self.rep.fact(f"X {phase}", f"no answer from the X child within 20 s: {xwin.tail(3)}")
            return
        if phase == "max":
            self.rep.fact("X: compositing manager's selection (_NET_WM_CM_S0)",
                          "owned" if found.get("compositing") else "not owned (the X11 layer would refuse to start)")
            self.rep.fact("X: ARGB visual, Shape", f"{'yes' if found.get('argb') else 'no'}, {found.get('shape')}")
            self.rep.fact("X: X's own hit test at XA's unshaped half", str(found.get("hit at XA's unshaped half")))
            self.rep.fact("X: the work area (_NET_WORKAREA: x, y, width, height)",
                          str(found.get("workarea")) + " (a maximised window's place, where the window manager sets "
                          "it)")
        self.rep.fact(f"X {phase}: windows listed (_NET_CLIENT_LIST)", ", ".join(found.get("windows") or []) or "none")
        rect = found.get("viewer rect")
        if rect:
            self.viewer_rect = (rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1])
            self.rep.fact(f"X {phase}: XViewer's own pixels (the X11 port's capture)", str(found.get("viewer pixels")))
        self.rep.fact(f"X {phase}: window in front (_NET_ACTIVE_WINDOW)", str(found.get("front")))
        self.rep.fact(f"X {phase}: the root's copy where the native window is", str(found.get("root copy")))

    # ------------------------------------------------------------------ the product's candidate: a layer of its own
    def has_layer_shell(self) -> bool:
        return self.wire is not None and self.wire.find("zwlr_layer_shell_v1") is not None

    def raw_layer(self) -> None:
        """The product's candidate for the layer where the compositor has wlr-layer-shell (`WaylandLayer`, pure
        Python), as R over the maximised native window: shown - its left half opaque orange, its right half clear -
        and looked at; presses on both halves with its input region empty, then with its left half taken while shown
        (the pointer not moved since, then moved onto the point) and let go again; its pointer events; moved, hidden
        and shown again, each looked at; its cursor's shape."""
        if not self.has_layer_shell():
            self.rep.fact("raw layer-shell client", "not tried: no layer shell (zwlr_layer_shell_v1) here")
            return
        np = _numpy()
        x, y, w, h = RECTS["R"]
        picture = np.zeros((h, w, 4), np.uint8)
        picture[:, : w // 2] = (0, 128, 255, 255)  # (premultiplied BGRA: opaque orange; the right half clear)
        started = time.monotonic()
        layer = WaylandLayer(str(self.runtime / self.wayland), namespace="waylandprobe-raw")
        self.raw = layer
        try:
            shown = layer.show(picture, (x, y))
            took_ms = round(1000.0 * (time.monotonic() - started), 1)
            drawn = layer.drawn(2.0)
            listening = layer.listen(moves=True)
            layer.pending()
            formats = ", ".join({0: "ARGB8888", 1: "XRGB8888"}.get(f, f"{f:#x}") for f in layer.formats[:6])
            self.rep.fact("raw layer-shell client",
                          f"{'shown' if shown else 'not shown'} in {took_ms} ms (connection, globals, configure, "
                          f"picture): layer shell v{layer.shell_version}, wl_compositor v{layer.compositor_version}; "
                          f"configure {layer.configured} after {layer.configure_ms} ms; the compositor's frame "
                          f"callback {f'{drawn} ms after the commit' if drawn is not None else 'none within 2 s'}; "
                          f"on {', '.join(layer.entered) or 'no output told'}; wl_shm formats {formats or 'none'}"
                          f"{'...' if len(layer.formats) > 6 else ''}; a pointer "
                          f"{'yes' if listening else 'not yet (the seat has none)'}; cursor shapes "
                          f"{'yes (wp_cursor_shape_manager_v1)' if layer.shapes else 'no'}; protocol errors: "
                          f"{'; '.join(layer.wire.errors) or 'none'}")
            if not shown:
                return
            self.look_raw("shown", (x, y))
            left, right = (x + w // 4, y + h // 2), (x + 3 * w // 4, y + h // 2)
            if self.pointer is not None:
                self.press("raw layer, its input region empty: its opaque half", left, "native")
                self.press("raw layer, its input region empty: its clear half", right, "native")
                layer.take([(0, 0, w // 2, h)])
                self.press("raw layer taking its left half while shown: there, the pointer not moved since", left,
                           "raw layer")
                self.press("raw layer taking its left half while shown: there, the pointer moved onto it", left,
                           "raw layer", moved=True)
                self.press("raw layer taking its left half while shown: its right half", right, "native",
                           moved=True)
                layer.take(())
                self.press("raw layer letting go again: its left half, the pointer not moved since", left, "native")
                self.press("raw layer letting go again: its left half, the pointer moved onto it", left, "native",
                           moved=True)
                layer.pending()
                self.rep.fact("raw layer: its pointer events in all", ", ".join(
                    f"{k} {v}" for k, v in layer.counts.items() if k in ("pointer enter", "motion", "button")))
            cursor = layer.set_cursor(60)  # (the X cursor font's hand2: cursor-shape-v1's "pointer")
            moved = layer.move((x + 40, y + 20))
            self.look_raw("moved by (40, 20)" if moved else "not moved", (x + 40, y + 20))
            layer.hide()
            self.look_raw("hidden", (x + 40, y + 20))
            again = layer.show(picture, (x, y))
            drawn = layer.drawn(2.0)
            self.look_raw("shown again" if again else "not shown again", (x, y))
            self.rep.fact("raw layer: moved, hidden, shown again",
                          f"moved: {moved}; shown again: {again} (configure after {layer.configure_ms} ms, frame "
                          f"callback {drawn} ms); cursor shape set: {cursor}; protocol errors: "
                          f"{'; '.join(layer.wire.errors) or 'none'}")
        finally:
            self.raw = None
            layer.close()

    def look_raw(self, phase: str, at: tuple[int, int]) -> None:
        """The screen read at R's two halves with R at *at*, and searched for its orange (`raw_layer`)."""
        img = step(self.rep, f"raw layer {phase}: screenshot", self.screenshot,
                   "raw-" + "-".join(re.findall(r"[a-z0-9]+", phase)))
        if img is None:
            return
        x, y = at
        w, h = RECTS["R"][2:]
        left, right = pixel(img, (x + w // 4, y + h // 2)), pixel(img, (x + 3 * w // 4, y + h // 2))
        box = colour_box(img, ORANGE)
        self.rep.fact(f"raw layer {phase}", f"its opaque half {colour_name(left)}, its clear half "
                      f"{colour_name(right)}; the orange box {box[:4] if box else None} (asked {(x, y, w // 2, h)})")

    def layer_areas(self) -> None:
        """What a layer surface anchored to every edge is given (its configure, 0 x 0 asked) with exclusive zone 0
        (the output less what other surfaces reserve) and -1 (the whole output): without a panel, with a stand-in
        layer-shell panel reserving 32 pixels at the top and then at the bottom, on KWin also with a window of
        plasma-shell's panel role at the top (`PlasmaPanel`) - each against the maximised native window as the
        compositor tells it and, on KWin, its window stream's frame and drawn box. A layer surface is told sizes,
        never places: whether its area lies under a panel at the top or over one at the bottom it is not told."""
        if not self.has_layer_shell():
            self.rep.fact("layer areas", "not asked: no layer shell here")
            return
        path = str(self.runtime / self.wayland)
        panels: list[tuple[str, Any]] = [
            ("no panel", None), ("a layer-shell panel at the top (exclusive zone 32)", ("layer", EDGE_TOP)),
            ("a layer-shell panel at the bottom (exclusive zone 32)", ("layer", EDGE_BOTTOM))]
        if self.compositor == "kwin":
            panels.append(("a plasma-shell panel at the top (32 px, always visible)", ("plasma", EDGE_TOP)))
        for name, kind in panels:
            panel = None
            try:
                if kind is not None:
                    panel = self.stand_in_panel(path, *kind)
                    time.sleep(1.5)  # (the compositor arranges its layers and its maximised window anew)
                sizes = {}
                for zone in (0, -1):
                    area = WaylandLayer(path, namespace="waylandprobe-area", anchors=EDGES, zone=zone)
                    try:
                        sizes[zone] = area.stretch()
                    finally:
                        area.close()
                self.rep.fact(f"layer area, {name}", f"a layer surface on every edge given {sizes[0]} with exclusive "
                              f"zone 0, {sizes[-1]} with -1; the maximised native window: " + self.native_told())
            except Exception as e:  # (the next panel all the same)
                self.rep.fact(f"layer area, {name}", f"probe error: {type(e).__name__}: {e}",
                              traceback=traceback.format_exc())
            finally:
                if panel is not None:
                    panel.close()
                    time.sleep(1.0)

    def stand_in_panel(self, path: str, kind: str, edge: int) -> Any:
        """A stand-in panel 32 pixels tall along the output's *edge* (EDGE_TOP or EDGE_BOTTOM), grey: a layer surface
        of the top layer reserving its height (exclusive zone 32), or on KWin a window of plasma-shell's panel role."""
        if kind == "plasma":
            return PlasmaPanel(path, WIDTH, 32, (0, 0 if edge == EDGE_TOP else HEIGHT - 32))
        np = _numpy()
        picture = np.full((32, WIDTH, 4), 96, np.uint8)
        picture[:, :, 3] = 255
        panel = WaylandLayer(path, namespace="waylandprobe-panel", layer=LAYER_TOP, zone=32,
                             anchors=edge | EDGE_LEFT | EDGE_RIGHT)
        if not panel.show(picture, (0, 0)):
            panel.close()
            raise RuntimeError("the stand-in panel was not shown")
        return panel

    def native_told(self) -> str:
        """The native window as the compositor tells it (its frame and buffer rects) and, on KWin and GNOME, its
        window stream's frame size and drawn box."""
        how, windows, _more = self.windows_seen()
        native = next((w for w in windows if NATIVE_TITLE in str(w.get("title"))), None)
        if native is None:
            return f"not found ({how or 'no way to ask here'})"
        text = f"frame ({native.get('x')}, {native.get('y')}, {native.get('w')}, {native.get('h')})"
        if "bx" in native:
            text += f", buffer ({native['bx']}, {native['by']}, {native['bw']}, {native['bh']})"
        text += f" by {how}"
        if self.compositor in ("kwin", "gnome") and native.get("id") and self.bus is not None:
            try:
                said = self.cast_record("window", native["id"], keep=True)
            except Exception as e:  # (the compositor's word above all the same)
                said = {"error": f"{type(e).__name__}: {e}"}
            img = said.get("array")
            text += (f"; its window stream {img.shape[1]}x{img.shape[0]}, drawn {content_box(img)}" if img is not None
                     else f"; its window stream: no frame ({said.get('error')}; {said.get('parameters')})")
        return text

    # ------------------------------------------------------------------ the keys
    def open_keys(self) -> Any:
        """The compositor's test-only keyboard, on the probe's own compositor: sway, the virtual-keyboard protocol;
        GNOME and KWin, the keyboard of the press test's input; none elsewhere."""
        if self.compositor == "sway":
            keys = VirtualKeyboard(str(self.runtime / self.wayland), XKB_KEYMAP)
            time.sleep(0.6)  # (the seat's new keyboard reaches its clients)
            self.rep.fact("keys: input", f"{keys.how} on the probe's own sway, its keymap xkeyboard-config's parts "
                          "named as text")
            return keys
        if self.compositor in ("kwin", "gnome") and self.pointer is not None:
            if getattr(self.pointer, "version", 4) < 4:
                self.rep.fact("keys: input", f"none: {self.pointer.how} v{self.pointer.version} has no keys (from "
                              "version 4)")
                return None
            self.rep.fact("keys: input", f"{self.pointer.how}: its keyboard")
            return self.pointer
        self.rep.fact("keys: input", "none here (no test-only input of this compositor's is used)")
        return None

    def send_keys(self, keys: Any, codes: list[int]) -> str:
        """*codes* (evdev's) pressed in their order and let go in the other - Control first, for a combination -, and
        who of the probe's said they got a key: the native window (GTK's key presses), the X11 layer's root grab (its
        key events), the keys layer (`keys_layer`, wl_keyboard)."""
        for c in self.children.values():
            c.new_lines()
        layer = self.keys_layer
        if layer is not None:
            layer.key_events()
        for code in codes:
            keys.key(code, True)
            time.sleep(0.05)
        for code in reversed(codes):
            keys.key(code, False)
            time.sleep(0.05)
        time.sleep(0.6)
        native: list[str] = []
        grabbed: list[str] = []
        for c in self.children.values():
            for line in c.new_lines():
                words = line.split()
                if line.startswith("key native") and len(words) >= 5:
                    native.append(words[3] + (f" (state {words[4]})" if words[4] != "0" else ""))
                elif line.startswith("x-key ") and len(words) >= 5 and words[2] == str(KEY_PRESS):
                    grabbed.append(f"keycode {words[3]} (state {words[4]})")
        who = []
        if native:
            who.append("the native window: " + ", ".join(native))
        if grabbed:
            who.append("the X11 layer's root grab: " + ", ".join(grabbed))
        if layer is not None:
            got = [k for k in layer.key_events() if k[0] == KEY_PRESS]
            if got:
                who.append("the layer surface: keycodes " + ", ".join(str(k[1]) for k in got)
                           + f" (modifiers {got[-1][2]})")
        return "; ".join(who) or "nobody of the probe's"

    def keys_test(self) -> None:
        """The keys while the native window has the keyboard's focus (a press on it first): the X11 layer's root grabs
        of F9 and Ctrl+F9 (`Overlay.grab_key`, as the X11 port takes its action keys) and who gets each; then, where
        the compositor has a layer shell, a layer surface asking for the keyboard (`keys_on_layer`)."""
        keys = self.open_keys()
        if keys is None:
            return
        xwin = self.children.get("x")
        try:
            if self.pointer is not None:
                self.pointer.click(*SAMPLES["native"][0])
                time.sleep(0.6)
            if xwin is not None:
                grabs = []
                for name, keysym, mods in (("F9", XK_F9, 0), ("Ctrl+F9", XK_F9, CONTROL_MASK)):
                    said = xwin.ask(f"grab {keysym} {mods}", "x-grab", 5)
                    grabs.append(f"{name}: " + (said.split(": ", 1)[1] if said and ": " in said else "no answer"))
                self.rep.fact("keys: the X11 layer's root grabs under XWayland (Overlay.grab_key)", "; ".join(grabs))
            for name, codes in (("F9", [KEY_F9]), ("Ctrl+F9", [KEY_LEFTCTRL, KEY_F9])):
                self.rep.fact(f"keys: {name}, the native window focused"
                              + (", the X11 layer grabbing it on the root" if xwin is not None else ""),
                              self.send_keys(keys, codes))
            if self.has_layer_shell():
                self.keys_on_layer(keys)
        finally:
            if keys is not self.pointer:
                keys.stop()

    def keys_on_layer(self, keys: Any) -> None:
        """K, a layer surface (`WaylandLayer`) asking for the keyboard: exclusive, then none, then on demand (from
        layer-shell v4) - before a press on it, after one, after a press on the native window -; at each, whether it
        has the focus and who gets F9."""
        np = _numpy()
        x, y, w, h = RECTS["K"]
        picture = np.zeros((h, w, 4), np.uint8)
        picture[:] = (255, 0, 128, 255)  # (premultiplied BGRA: opaque purple)
        layer = WaylandLayer(str(self.runtime / self.wayland), namespace="waylandprobe-keys",
                             keyboard=KEYBOARD_EXCLUSIVE)
        self.keys_layer = layer
        try:
            shown = layer.show(picture, (x, y))
            layer.take([(0, 0, w, h)])  # (a press on it is its own: on demand, it gives the focus)
            layer.listen()
            time.sleep(0.6)
            layer.pending()

            def focus() -> str:
                layer.pending()
                return "the keyboard's focus " + ("its" if layer.focused else "not its")

            self.rep.fact("keys: a layer surface asking for the keyboard (exclusive)",
                          f"{'shown' if shown else 'not shown'}, {focus()}; F9: " + self.send_keys(keys, [KEY_F9]))
            layer.keyboard(KEYBOARD_NONE)
            time.sleep(0.6)
            self.rep.fact("keys: the same surface, then asking for none", f"{focus()}; F9: "
                          + self.send_keys(keys, [KEY_F9]))
            if not layer.keyboard(KEYBOARD_ON_DEMAND):
                self.rep.fact("keys: on demand", f"not in layer-shell v{layer.shell_version} (from version 4)")
                return
            time.sleep(0.6)
            self.rep.fact("keys: on demand, before a press on the surface", f"{focus()}; F9: "
                          + self.send_keys(keys, [KEY_F9]))
            if self.pointer is None:
                return
            layer.presses()
            self.pointer.click(x + w // 2, y + h // 2)
            time.sleep(0.6)
            reached = any(e[0] == PRESS for e in layer.presses())
            self.rep.fact("keys: on demand, after a press on the surface",
                          f"the press {'reached it' if reached else 'did not reach it'}, {focus()}; F9: "
                          + self.send_keys(keys, [KEY_F9]))
            self.pointer.click(*SAMPLES["native"][0])
            time.sleep(0.6)
            self.rep.fact("keys: on demand, after a press on the native window", f"{focus()}; F9: "
                          + self.send_keys(keys, [KEY_F9]))
        finally:
            self.keys_layer = None
            layer.close()

    # ------------------------------------------------------------------ the panes over a full-screen window
    def panes_over_full(self) -> None:
        """(the native window full screen) XB, an X pane, moved over L, the layer-shell surface: which is drawn where
        both lie; then a press on the full-screen window where nothing lies over it, and what is still drawn over it.
        XB is put back and the X windows raised again after."""
        xwin = self.children.get("x")
        if xwin is None:
            self.rep.fact("full: the X panes and the layer surface", "no X windows")
            return
        layer = self.children.get("layer")
        has_l = layer is not None and bool(layer.wait_line("ready", 0.1))
        xwin.ask(f"move-xb {OVERLAP_AT[0]} {OVERLAP_AT[1]}", "x-moved", 5)
        xwin.command("raise")
        time.sleep(1.0)
        try:
            img = step(self.rep, "full: panes: screenshot", self.screenshot, "panes-overlap")
            if img is not None and has_l:
                got = pixel(img, OVERLAP_POINT)
                self.rep.fact("full: XB (an X pane) where L (a layer-shell surface) lies too",
                              f"{colour_name(got)}: " + ("the X pane over the layer surface" if same_colour(got, BLUE)
                                                         else "the layer surface over the X pane"
                                                         if same_colour(got, YELLOW) else "neither drawn there"))
            if self.pointer is None:
                return
            self.press("full: the full-screen native window, nothing over it", SAMPLES["native"][0], "native")
            time.sleep(1.0)
            img = step(self.rep, "full: after a press: screenshot", self.screenshot, "panes-after-press")
            if img is None:
                return
            seen = [f"XA {colour_name(pixel(img, SAMPLES['XA-left'][0]))}", f"XB {colour_name(pixel(img, XB_ALONE))}"]
            if has_l:
                seen += [f"L {colour_name(pixel(img, L_FREE))}",
                         f"where XB and L both lie {colour_name(pixel(img, OVERLAP_POINT))}"]
            self.rep.fact("full: after a press on the full-screen window", "; ".join(seen)
                          + " (each window's own colour where it is still drawn over the full-screen one)")
        finally:
            xwin.ask(f"move-xb {RECTS['XB'][0]} {RECTS['XB'][1]}", "x-moved", 5)
            xwin.command("raise")
            time.sleep(1.0)

    # ------------------------------------------------------------------ a second session: two outputs
    def two_outputs(self) -> None:
        """Last: the session ended and the compositor started again with two outputs - the second of SECOND's size
        (KWin's switch makes its virtual outputs alike) -, the facts named "two outputs: ...": the outputs; the native
        window full screen on each (the compositor's word, its window stream's size); which output a layer surface
        given none is put on while the full-screen window on each has the focus, and one given the second output;
        the monitor streams' sizes. On sway, where the job made a render node, this session draws on it (wlroots' GL
        renderer, Mesa's software rasteriser: a try), and what wlr-screencopy then offers and the portal's stream are
        asked again."""
        if self.compositor == "weston":
            self.rep.fact("two outputs", "not asked of weston (no layer shell, no window streams)")
            return
        nodes = [path for path, _driver in drm_devices() if "/renderD" in path]
        self.end_session()
        self.rep.prefix = "two outputs: "
        self.logs = self.out / "logs-two-outputs"
        self.logs.mkdir(parents=True, exist_ok=True)
        self.outputs, self.want_x = 2, False
        self.render_node = nodes[0] if self.compositor == "sway" and nodes else ""
        started = step(self.rep, "start", self.start_compositor)
        if self.compositor == "sway":
            if not started and self.render_node:
                self.rep.fact("renderer", f"sway did not start with wlroots' GL renderer on {self.render_node}: "
                              f"{self.log_tail('sway', 6)}")
                self.render_node = ""
                started = step(self.rep, "start", self.start_compositor)
            elif started:
                self.rep.fact("renderer", f"wlroots' GL renderer on {self.render_node} (Mesa's software rasteriser)"
                              if self.render_node else "pixman: the runner has no render node")
        if not started:
            return
        step(self.rep, "session bus", self.connect_bus)
        step(self.rep, "globals", self.globals_facts)
        if self.wire is None:
            return
        step(self.rep, "places", self.two_output_places)
        if self.compositor in ("gnome", "kwin") and self.bus is not None:
            step(self.rep, "monitor streams", self.two_output_streams)
        if self.compositor == "sway" and self.render_node:
            step(self.rep, "screencopy", self._screencopy_offers)
            if self.portal is not None and SC in self.portal_interfaces:
                step(self.rep, "screencast", self.portal_screencast)

    def end_session(self) -> None:
        """The session so far ended for a second one: the probe's windows, input and connection, the compositor with
        what it started (its XWayland, its session script: its process group), its socket's files."""
        for found in list(self.children.values()):
            try:
                found.stop()
            except Exception:
                pass
        self.children.clear()
        if self.pointer is not None:
            self.close_pointer()
        if self.wire is not None:
            self.wire.close()
            self.wire = None
        if self.compositor_proc is not None:
            _kill_group(self.compositor_proc)
            self.compositor_proc = None
        for name in {SOCKET, self.wayland} - {""}:
            for path in (self.runtime / name, self.runtime / f"{name}.lock"):
                path.unlink(missing_ok=True)
        self.wayland = self.display = self.xauthority = ""
        self.kwin_cast, self.kwin_outputs, self.without_x, self.gnome_shell = None, {}, False, False
        self.env.pop("DISPLAY", None)
        self.env.pop("XAUTHORITY", None)
        time.sleep(1.0)

    def two_output_places(self) -> None:
        """(the second session) The native window full screen on each output; a layer surface given no output, made
        while the full-screen window on each has the focus, and one given the second output: their configures and
        the outputs they are on."""
        outputs = seat_and_outputs(self.wire)["outputs"]
        native = self.child("native", "child-native", self.wayland_env())
        if not native.wait_line("ready", 20):
            self.rep.fact("native window", f"not shown: {native.tail()}")
            return
        path = str(self.runtime / self.wayland)

        def placed(label: str, output: int | None) -> None:
            area = WaylandLayer(path, namespace="waylandprobe-where", anchors=EDGES, zone=-1, output=output)
            try:
                filled = area.fill()
                area.drawn(1.0)
                area.pending()
                self.rep.fact(label, (f"configure {area.configured}, on " if filled else
                                      f"not shown (configure {area.configured}), on ")
                              + (", ".join(area.entered) or "no output told") + f" (the outputs: {area.outputs()})")
            finally:
                area.close()

        for index, o in enumerate(outputs[:2]):
            native.ask(f"fullscreen-on {index}", "did fullscreen-on", 5)
            time.sleep(2.0)
            self.rep.fact(f"the native window full screen on output {index + 1} ({o.get('name')}, mode "
                          f"{o.get('mode')} at {o.get('logical position')})", self.native_told())
            if self.has_layer_shell():
                placed(f"a layer surface given no output, the full-screen window on output {index + 1}", None)
        if len(outputs) > 1 and self.has_layer_shell():
            placed("a layer surface given output 2", 1)

    def two_output_streams(self) -> None:
        """(the second session, GNOME and KWin) A stream of each output by the compositor's own interface, its frame's
        size."""
        if self.compositor == "kwin":
            sources: list[tuple[str, Any]] = [(f"output {i + 1}", i) for i in range(2)]
        else:
            state = self.bus.call(*DISPLAY_CONFIG, "GetCurrentState", timeout=10)
            sources = [(str(m[0][0]), str(m[0][0])) for m in state[1]]
        for name, what in sources:
            said = self.cast_record("monitor", what, keep=True)
            size = said.get("size")
            self.rep.fact(f"{self.caster} monitor stream of {name}", f"{size[0]}x{size[1]}" if size else
                          f"no frame ({said.get('error')}; {said.get('parameters')})")

    # ------------------------------------------------------------------ sway at a fractional scale
    def sway_scale(self) -> None:
        code, _out, err = sh(["swaymsg", "output", "HEADLESS-1", "scale", "1.5"], env=self.env)
        if code != 0:
            self.rep.fact("scale 1.5", f"swaymsg refused: {first_line(err)}")
            return
        time.sleep(2.5)
        wire = Wire(str(self.runtime / self.wayland))
        try:
            found = seat_and_outputs(wire)["outputs"]
        finally:
            wire.close()
        self.rep.fact("scale 1.5: output", "; ".join(f"mode {o.get('mode')} logical {o.get('logical size')}"
                                                     for o in found))
        code, out, _err = sh(["xdpyinfo", "-display", self.display], timeout=10)
        dims = next((ln.split(":", 1)[1].strip() for ln in out.splitlines() if "dimensions:" in ln), "unknown")
        code, monitors, _err = sh(["xrandr", "--display", self.display, "--listmonitors"], timeout=10)
        self.rep.fact("scale 1.5: XWayland's root", f"{dims}; monitors: {' / '.join(monitors.split(chr(10))[1:3])}")
        if "x" in self.children:
            self.children["x"].command("raise")
            time.sleep(1.0)
        img = self.screenshot("windows-scale-1.5")
        if img is not None:
            boxes = []
            for label, colour in (("XA", RED), ("XB", BLUE), ("L", YELLOW), ("XViewer", CYAN)):
                box = colour_box(img, colour)
                boxes.append(f"{label} {box[:4] if box else None}")
            scaled = tuple(int(v * 1.5) for v in RECTS["XA"])
            self.rep.fact("scale 1.5: colour boxes (screen pixels)", "; ".join(boxes) + f" (asked, logical: XA "
                          f"{RECTS['XA']}, L {RECTS['L']}; x1.5 would be XA {scaled})")
        sh(["swaymsg", "output", "HEADLESS-1", "scale", "1"], env=self.env)
        time.sleep(1.5)

    # ------------------------------------------------------------------ the compositor's own screen casts (test-only)
    # (GNOME: org.gnome.Mutter.ScreenCast - "This API is private and not intended to be used outside of the integrated
    # system that uses libmutter", its own words. KWin: zkde_screencast_unstable_v1, a restricted global KWin grants to
    # the programs its desktop files name - xdg-desktop-portal-kde -, offered to the probe by its test switch
    # KWIN_WAYLAND_NO_PERMISSION_CHECKS. Test-only here: what a window stream and a monitor stream give, which the
    # ScreenCast portal hands over once a person has chosen; never the application's way.)
    @property
    def caster(self) -> str:
        return "KWin" if self.compositor == "kwin" else "Mutter"

    def cast_session(self, sources: list[tuple[str, Any]]) -> tuple[Any, list[dict[str, Any]]]:
        """A stream for each of *sources* - ("window", its id), ("monitor", Mutter's connector or KWin's output's
        index, None for the first), ("area", (x, y, width, height)) -, started by the compositor's own interface: (a
        handle for `cast_stop`, for each stream its kind, its PipeWire node - None where none came within 10 s - and
        what the compositor says of it)."""
        if self.compositor == "kwin":
            return self._kwin_session(sources)
        return self._mutter_session(sources)

    def cast_stop(self, session: Any) -> None:
        if self.compositor == "kwin":
            self._kwin_stop(session)
        else:
            self._mutter_stop(session)

    def cast_windows(self) -> list[dict[str, Any]]:
        """Every window with its id, title, frame rect (x, y, w, h) and buffer rect (bx, by, bw, bh): GNOME Shell's
        Eval (unsafe mode) or a KWin script, both test-only here."""
        if self.compositor == "kwin":
            return self.kwin_windows().get("WAYLANDPROBE-WINDOWS") or []
        return self.shell_eval(GNOME_WINDOWS_JS) or []

    def _kwin_session(self, sources: list[tuple[str, Any]]) -> tuple[list[int], list[dict[str, Any]]]:
        """KWin's screencast protocol on the probe's own Wayland connection: stream_window (by the window's internal
        id), stream_output (the output of the index given) or stream_region; each stream's node comes as its "created"
        event (the protocol bound at version 5 at most: version 6 says the node's serial instead), "failed" says why
        not."""
        wire = self.wire
        if wire is None:
            raise RuntimeError("no Wayland connection to KWin")
        if self.kwin_cast is None:
            found = wire.find("zkde_screencast_unstable_v1")
            if found is None:
                raise RuntimeError("KWin offers no zkde_screencast_unstable_v1 to the probe")
            self.kwin_cast = (wire.bind(found[0], "zkde_screencast_unstable_v1", min(found[1], 5)), min(found[1], 5))
        cast, version = self.kwin_cast
        streams: list[dict[str, Any]] = []
        for kind, what in sources:
            s: dict[str, Any] = {"kind": kind, "stream": None, "node": None, "parameters": None}
            streams.append(s)
            if kind == "area" and version < 3:
                s["parameters"] = f"no stream_region before version 3 (bound {version})"
                continue
            index = int(what or 0) if kind == "monitor" else 0
            if kind == "monitor" and index not in self.kwin_outputs:
                # (bound before the stream's id is taken: a client's new ids reach the compositor in order, no gap)
                names = sorted(n for n, (interface, _v) in wire.globals.items() if interface == "wl_output")
                if index >= len(names):
                    raise RuntimeError(f"KWin offers no output {index + 1}")
                self.kwin_outputs[index] = wire.bind(names[index], "wl_output", 1)
            sid = s["stream"] = wire.new_id()

            def handler(opcode: int, args: Args, s: dict[str, Any] = s) -> None:
                if opcode == 1:  # created
                    s["node"] = args.u32()
                elif opcode == 2:  # failed
                    s["parameters"] = f"failed: {args.string()}"
                elif opcode == 0:  # closed
                    s["parameters"] = "closed by KWin"

            wire.handlers[sid] = handler
            if kind == "window":  # stream_window(stream, window_uuid, pointer: hidden)
                wire.send(cast, 1, u32(sid) + wstring(str(what)) + u32(1))
            elif kind == "monitor":  # stream_output(stream, output, pointer: hidden)
                wire.send(cast, 0, u32(sid) + u32(self.kwin_outputs[index]) + u32(1))
            else:  # stream_region(stream, x, y, width, height, scale, pointer: hidden)
                x, y, w, h = (int(v) for v in what)
                wire.send(cast, 4, u32(sid) + i32(x) + i32(y) + u32(w) + u32(h) + fixed(1) + u32(1))
        end = time.monotonic() + 10
        while time.monotonic() < end and any(s["node"] is None and s["parameters"] is None for s in streams):
            wire.pump(0.2)
        return [s["stream"] for s in streams if s["stream"] is not None], streams

    def _kwin_stop(self, session: list[int]) -> None:
        if self.wire is None:
            return
        try:
            for sid in session:
                self.wire.send(sid, 0)  # close
            self.wire.roundtrip()
        except (OSError, WireError):
            pass

    kwin_cast: tuple[int, int] | None = None  # (the bound zkde_screencast_unstable_v1, its version)

    def _mutter_session(self, sources: list[tuple[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
        """A session of Mutter's own screen-cast interface with a stream for each of *sources* - ("window", its id),
        ("monitor", its connector), ("area", (x, y, width, height)) -, started: (the session, for each stream its
        path, its PipeWire node - None where none came within 10 s - and its Parameters)."""
        bus = self.bus
        session = bus.call(*MUTTER_SC, "CreateSession", "(a{sv})", ({},), "(o)")[0]
        iface = "org.gnome.Mutter.ScreenCast.Session"
        try:
            streams: list[dict[str, Any]] = []
            for kind, what in sources:
                props = {"cursor-mode": bus.v("u", 0)}
                if kind == "window":
                    props["window-id"] = bus.v("t", int(what))
                    path = bus.call(MUTTER_SC[0], session, iface, "RecordWindow", "(a{sv})", (props,), "(o)")[0]
                elif kind == "monitor":
                    path = bus.call(MUTTER_SC[0], session, iface, "RecordMonitor", "(sa{sv})", (str(what), props),
                                    "(o)")[0]
                else:
                    path = bus.call(MUTTER_SC[0], session, iface, "RecordArea", "(iiiia{sv})",
                                    tuple(int(v) for v in what) + (props,), "(o)")[0]
                streams.append({"kind": kind, "stream": path})
            sid, added = bus.watch("org.gnome.Mutter.ScreenCast.Stream", "PipeWireStreamAdded")
            try:
                bus.call(MUTTER_SC[0], session, iface, "Start")
                paths = {s["stream"] for s in streams}
                bus.spin(lambda: paths <= {obj for obj, _params in added}, 10)
            finally:
                bus.unwatch(sid)
            for s in streams:
                s["node"] = next((int(params[0]) for obj, params in added if obj == s["stream"]), None)
                try:
                    s["parameters"] = bus.prop(MUTTER_SC[0], s["stream"], "org.gnome.Mutter.ScreenCast.Stream",
                                               "Parameters")
                except DBusError as e:
                    s["parameters"] = f"error: {e}"
            return session, streams
        except Exception:
            self._mutter_stop(session)
            raise

    def _mutter_stop(self, session: str) -> None:
        try:
            self.bus.call(MUTTER_SC[0], session, "org.gnome.Mutter.ScreenCast.Session", "Stop")
        except DBusError:
            pass

    def cast_record(self, kind: str, what: Any, keep: bool = False, crop: bool = False) -> dict[str, Any]:
        """One stream of the compositor's own (`cast_session`), one frame read by the gst-launch-1.0 helper
        (`gst_frame`) - or, *keep*, by a frames child, the frame kept as an RGB array ("array"), with *crop* the
        stream's crop metadata ("crop") -, what the compositor says of it beside it."""
        session, streams = self.cast_session([(kind, what)])
        try:
            s = streams[0]
            if s.get("node") is None:
                return {"error": "no stream's node within 10 s", "parameters": s.get("parameters")}
            out: dict[str, Any] = {"node": s["node"], "parameters": s.get("parameters")}
            if keep:
                said = self.frames(s["node"], 1.0, "centre", f"record-{kind}", save=True, crop=crop).result()
                out["array"] = said.get("picture")
                out["size"] = tuple(said["picture"].shape[1::-1]) if said.get("picture") is not None else None
                out["error"] = said.get("error")
                out["crop"] = said.get("crop")
            else:
                out["helper"] = gst_frame(s["node"], env=self.env, workdir=self.runtime)
            return out
        finally:
            self.cast_stop(session)

    def native_place(self) -> dict[str, Any] | None:
        return next((w for w in self.cast_windows() if NATIVE_TITLE in str(w.get("title"))), None)

    def cast_measure(self) -> None:
        """What a stream gives design B, through the compositor's own interface (test-only: on GNOME Mutter's, whose
        window stream the portal asks for once a person has chosen; on KWin its screencast protocol, which
        xdg-desktop-portal-kde uses): the
        native window's window stream full screen, maximised and as a normal window - its frame's size, where in it
        the window's plain colour lies, the crop the stream gives -, against Mutter's frame and buffer rects; whether
        the X layer (XB, moved over the window) is in either stream, read at known points; the window's place found
        by matching its frame in the monitor's while XB covers a part, and the time it took; the frames a second and
        the delays while the window's content changes and while it is still, on both streams at once."""
        native = self.children.get("native")
        if (self.compositor == "gnome" and not self.gnome_shell) or native is None:
            self.rep.fact(f"{self.caster} streams", "not tried: no shell to name the windows, or no native window")
            return
        if self.compositor == "kwin":
            monitor: tuple[str, Any] = ("monitor", None)
            self.rep.fact("KWin monitor", "its output (stream_output on the first wl_output)")
        else:
            try:
                state = self.bus.call(*DISPLAY_CONFIG, "GetCurrentState", timeout=10)
                connector = str(state[1][0][0][0])
            except Exception as e:
                connector = ""
                self.rep.fact("Mutter monitor", f"no connector told ({type(e).__name__}: {e}): the output's area "
                              "instead")
            monitor = ("monitor", connector) if connector else ("area", (0, 0, WIDTH, HEIGHT))
            if connector:
                self.rep.fact("Mutter monitor", f"connector {connector} (DisplayConfig.GetCurrentState)")
        native.ask("plain", "did plain", 5)
        for state_name, command in (("full screen", ""), ("maximised", "unfullscreen"), ("a normal window",
                                                                                         "unmaximize")):
            if command:
                native.ask(command, f"did {command}", 5)
                time.sleep(1.5)
            win = self.native_place()
            if win is None:
                self.rep.fact(f"{self.caster} window stream, {state_name}", "the native window not found")
                continue
            said = self.cast_record("window", win["id"], keep=True, crop=True)
            self.window_frame(state_name, win, said)
        self.cast_layer(native, monitor)
        self.cast_match(native, monitor)
        self.cast_rates(native, monitor)
        native.ask("plain", "did plain", 5)
        native.ask("maximize", "did maximize", 5)
        if "x" in self.children:
            self.children["x"].ask(f"move-xb {RECTS['XB'][0]} {RECTS['XB'][1]}", "x-moved", 5)
        time.sleep(1.0)

    def window_frame(self, state_name: str, win: dict[str, Any], said: dict[str, Any]) -> None:
        """What one window-stream frame of the native window (plain green) holds: its size, the box of what is drawn
        in it and of the window's green, the stream's crop; and which of two readings the green's box fits - the
        window's buffer drawn at the frame's origin (the green's box plus the buffer's origin falls inside the
        frame rect: the place on the screen not in the frame), or the window at its place on the screen."""
        np = _numpy()
        from PIL import Image

        img = said.get("array")
        label = f"{self.caster} window stream, {state_name}"
        rects = (f"{self.caster}'s frame rect ({win['x']}, {win['y']}, {win['w']}, {win['h']}), buffer rect "
                 f"({win['bx']}, {win['by']}, {win['bw']}, {win['bh']})")
        if img is None:
            self.rep.fact(label, f"no frame ({said.get('error')}); {rects}", parameters=said.get("parameters"))
            return
        Image.fromarray(np.ascontiguousarray(img)).save(
            self.shots / f"window-stream-{state_name.split()[-1]}.png", optimize=True)
        h, w = img.shape[:2]
        drawn = content_box(img)
        green = colour_box(img, GREEN, tolerance=8)
        readings = []
        if green is not None:
            gx, gy, gw, gh = green[:4]

            def in_frame(x: int, y: int) -> bool:
                return (win["x"] - 1 <= x and x + gw <= win["x"] + win["w"] + 1
                        and win["y"] - 1 <= y and y + gh <= win["y"] + win["h"] + 1)

            at_origin = in_frame(gx + win["bx"], gy + win["by"])
            at_place = in_frame(gx, gy)
            if win["bx"] == 0 and win["by"] == 0:
                readings.append("the buffer's origin is the screen's here: both readings the same")
            readings.append("the window's buffer at the frame's origin: " + ("fits" if at_origin else "does not fit"))
            readings.append("the window at its place on the screen: " + ("fits" if at_place else "does not fit"))
        crop = said.get("crop")
        crop_text = (f"crop {crop}" + (" (= the buffer's size)" if isinstance(crop, list) and crop[2:] ==
                                       [win["bw"], win["bh"]] else "") if crop is not None else "crop not read")
        self.rep.fact(label, f"{w}x{h} against the output's {WIDTH}x{HEIGHT}; drawn {drawn}; the window's green "
                      f"{green[:4] if green else 'not found'}; {crop_text}; {rects}"
                      + ("; " + "; ".join(readings) if readings else ""), parameters=said.get("parameters"))
        # what lies over the window (the X layer's windows, the layer-shell surface), read in the window's own frame
        # at their places less the buffer's origin: the window's own green where a window stream leaves them out
        over = []
        layer = self.children.get("layer")
        for name, point, colour, there in (
                ("L (layer-shell)", SAMPLES["L"][0], YELLOW, layer is not None and layer.wait_line("ready", 0.1)),
                ("XA", SAMPLES["XA-left"][0], RED, "x" in self.children),
                ("XB's opaque half", SAMPLES["XB-left"][0], BLUE, "x" in self.children)):
            if not there:
                continue
            if not inside(point, (win["bx"], win["by"], win["bw"], win["bh"])):
                over.append(f"{name}: not over the window")
                continue
            got = pixel(img, (point[0] - win["bx"], point[1] - win["by"]))
            over.append(f"{name}: {colour_name(got)}" + (" - in the stream" if same_colour(got, colour) else
                                                         " - not in the stream"))
        if over:
            self.rep.fact(f"{label}: what lies over the window, read in its frame", "; ".join(over))

    def cast_layer(self, native: Child, monitor: tuple[str, Any]) -> None:
        """Whether the X layer is in each stream, read at known points with the window plain green: XB (its left half
        opaque blue, its right half clear) moved over the normal window; the monitor's frame read at the middle of
        each half; the window's frame at the same places less the buffer's origin - green twice where the layer is
        not in it. (Round 2 searched the frames for anything near blue: a box of the pattern's blocks, not XB.)"""
        np = _numpy()
        from PIL import Image

        if "x" not in self.children:
            self.rep.fact("X layer in the streams", "not tried: no X windows")
            return
        native.ask("plain", "did plain", 5)
        win = self.native_place()
        if win is None:
            self.rep.fact("X layer in the streams", "the native window not found")
            return
        x, y = win["x"] + 60, win["y"] + 80
        _x, _y, w, h = RECTS["XB"]
        self.children["x"].ask(f"move-xb {x} {y}", "x-moved", 5)
        time.sleep(1.0)
        session, streams = self.cast_session([monitor, ("window", win["id"])])
        try:
            runs = {s["kind"]: self.frames(s["node"], 1.5, "centre", f"layer-{s['kind']}", save=True)
                    for s in streams if s.get("node") is not None}
            said = {kind: run.result() for kind, run in runs.items()}
        finally:
            self.cast_stop(session)
        window = (said.get("window") or {}).get("picture")
        screen = next((s.get("picture") for kind, s in said.items() if kind != "window"), None)
        if window is None or screen is None:
            self.rep.fact("X layer in the streams", "no frame of both streams: "
                          + "; ".join(f"{kind} {s.get('error')}" for kind, s in said.items()))
            return
        for name, picture in (("layer-monitor", screen), ("layer-window", window)):
            Image.fromarray(np.ascontiguousarray(picture)).save(self.shots / f"{name}.png", optimize=True)
        points = {"XB's opaque half": (x + w // 4, y + h // 2), "XB's clear half": (x + 3 * w // 4, y + h // 2)}
        on_screen = {name: pixel(screen, p) for name, p in points.items()}
        in_window = {name: pixel(window, (p[0] - win["bx"], p[1] - win["by"])) for name, p in points.items()}
        layer_on_screen = same_colour(on_screen["XB's opaque half"], BLUE)
        layer_in_window = same_colour(in_window["XB's opaque half"], BLUE)
        window_shown = same_colour(in_window["XB's opaque half"], GREEN)
        self.rep.fact("X layer in the streams",
                      f"monitor stream: {'yes' if layer_on_screen else 'no'} ("
                      + ", ".join(f"{n} {colour_name(c)}" for n, c in on_screen.items())
                      + f"); window stream: {'yes' if layer_in_window else 'no'} ("
                      + ", ".join(f"{n} {colour_name(c)}" for n, c in in_window.items())
                      + (", the window's own green there" if window_shown else "")
                      + f"); XB at ({x}, {y}), read at {points} on the screen, less the buffer's origin "
                        f"({win['bx']}, {win['by']}) in the window's frame")
        self.rep.fact("X layer kept out of a monitor stream",
                      ("no way: Mutter's RecordMonitor and RecordArea take cursor-mode and is-recording alone"
                       if self.compositor == "gnome" else "no way: KWin's stream_output and stream_region take the "
                       "pointer's mode alone") + ", the portal's SelectSources nothing of the kind; a window stream "
                      "is the capture without the layer"
                      + (" (seen here)" if layer_on_screen and window_shown else ""))

    def cast_match(self, native: Child, monitor: tuple[str, Any]) -> None:
        """The normal window's place found by matching its stream's frame - cut to what is drawn in it - inside the
        monitor's (`find_offset`), with the X layer (XB) over a part of it: the buffer's origin it gives against
        the compositor's word, at full and at half size, and the time each took."""
        np = _numpy()
        from PIL import Image

        native.ask("pattern", "did pattern", 5)
        win = self.native_place()
        if win is None:
            self.rep.fact(f"{self.caster} window place by matching", "the native window not found")
            return
        if "x" in self.children:
            self.children["x"].ask(f"move-xb {win['x'] + 60} {win['y'] + 80}", "x-moved", 5)
        time.sleep(1.0)
        session, streams = self.cast_session([monitor, ("window", win["id"])])
        try:
            runs = [self.frames(s["node"], 1.5, "centre", f"match-{s['kind']}", save=True)
                    for s in streams if s.get("node") is not None]
            said = [r.result() for r in runs]
        finally:
            self.cast_stop(session)
        pictures = [s.get("picture") for s in said]
        if len(pictures) != 2 or any(p is None for p in pictures):
            self.rep.fact(f"{self.caster} window place by matching", "no frame of both streams: "
                          + "; ".join(str(s.get("error")) for s in said))
            return
        big, small = pictures
        for name, picture in (("match-monitor", big), ("match-window", small)):
            Image.fromarray(np.ascontiguousarray(picture)).save(self.shots / f"{name}.png", optimize=True)
        box = content_box(small) or (0, 0, small.shape[1], small.shape[0])
        cx, cy, cw, ch = box
        cut = small[cy: cy + ch, cx: cx + cw]
        started = time.monotonic()
        x, y, share = find_offset(big, cut)
        ms = round(1000.0 * (time.monotonic() - started), 1)
        started = time.monotonic()
        hx, hy, half_share = find_offset(big[::2, ::2], cut[::2, ::2])
        half_ms = round(1000.0 * (time.monotonic() - started), 1)
        found, half = (x - cx, y - cy), (2 * hx - cx, 2 * hy - cy)
        told = (win["bx"], win["by"])
        self.rep.fact(f"{self.caster} window place by matching",
                      f"the window frame's drawn part {box} found at ({x}, {y}) in {ms} ms, {share:.0%} of the pixels "
                      f"where they overlap equal: the buffer's origin at {found}, {self.caster} says {told}"
                      + (" - the same" if found == told else "")
                      + f"; at half size {half} in {half_ms} ms ({half_share:.0%} equal); frame rect "
                        f"({win['x']}, {win['y']}, {win['w']}, {win['h']}); window frame {small.shape[1]}x"
                        f"{small.shape[0]}, monitor frame {big.shape[1]}x{big.shape[0]}",
                      parameters=[s.get("parameters") for s in streams])

    def cast_rates(self, native: Child, monitor: tuple[str, Any]) -> None:
        """Both streams read at once while the native window shows its count changing ANIMATE_FPS times a second for
        ANIMATE_S, then still for STILL_S (`stream_stats`): the monitor stream at the window's middle, the window
        stream at its own."""
        win = self.native_place()
        if win is None:
            self.rep.fact(f"{self.caster} streams while the window changes", "the native window not found")
            return
        middle = f"{win['x'] + win['w'] // 2},{win['y'] + win['h'] // 2}"
        session, streams = self.cast_session([monitor, ("window", win["id"])])
        try:
            # (each child reads from its own start: the time to its first frame, up to 5 s, and the spans after)
            seconds = 5.0 + ANIMATE_S + STILL_S
            runs = {s["kind"]: self.frames(s["node"], seconds, middle if s["kind"] != "window" else "centre",
                                           f"rates-{s['kind']}") for s in streams if s.get("node") is not None}
            firsts = {kind: run.first(5.0) for kind, run in runs.items()}
            time.sleep(0.5)
            before = len(native.lines())
            native.command(f"animate {ANIMATE_S:g} {ANIMATE_FPS}")
            said = {kind: run.result() for kind, run in runs.items()}
        finally:
            self.cast_stop(session)
        drawn = {}
        for line in native.lines()[before:]:
            if line.startswith("drew "):
                _word, n, at = line.split()
                drawn[int(n)] = float(at)
        if not drawn:
            self.rep.fact(f"{self.caster} streams while the window changes",
                          f"the window drew no count: {native.tail(3)}")
            return
        changing = (min(drawn.values()), max(drawn.values()) + 1.0 / ANIMATE_FPS)
        for kind, got in said.items():
            label = "monitor" if kind != "window" else "window"
            if got.get("error"):
                self.rep.fact(f"{self.caster} {label} stream while the window changes", f"no frames: {got['error']}"
                              + ("" if firsts.get(kind) else " (no first frame within 5 s)"))
                continue
            still = (changing[1] + 0.3, max(changing[1] + 0.4, float(got.get("ended") or 0.0)))
            stats = stream_stats(drawn, got.get("frames") or [], changing, still)
            self.rep.fact(f"{self.caster} {label} stream while the window changes",
                          f"{stats['fps changing']} frames a second while the window drew {ANIMATE_FPS} a second "
                          f"({stats['counts seen']} of its {stats['counts drawn']} pictures came), "
                          f"{stats['fps still']} a second while it was still; from a picture drawn to its frame: "
                          f"median {stats['delay ms median']} ms, the slowest {stats['delay ms max']} ms",
                          stats=stats, caps=got.get("caps"), settings=got.get("settings"))

    def cast_viewer(self) -> None:
        """(after `x_over_x`: XD and XE lie over the XViewer) The XViewer's own window stream: its size, and whether
        the X layer's windows over it are in it, read at XD's, XE's and the control's middle less its buffer
        origin - cyan at all three where they are not. (Round 2 searched it for anything near white: the XViewer's
        title bar, not XD.)"""
        if (self.compositor == "gnome" and not self.gnome_shell) or "x" not in self.children:
            return
        viewer = next((w for w in self.cast_windows() if VIEWER_TITLE in str(w.get("title"))), None)
        label = f"{self.caster} window stream of the XViewer under XD and XE"
        if viewer is None:
            self.rep.fact(label, "the XViewer not found")
            return
        said = self.cast_record("window", viewer["id"], keep=True)
        picture = said.get("array")
        if picture is None or not self.xover_points:
            self.rep.fact(label, f"no frame ({said.get('error')})" if picture is None else "XD and XE not shown")
            return
        read = []
        for name, (point, want) in self.xover_points.items():
            got = pixel(picture, (point[0] - viewer["bx"], point[1] - viewer["by"]))
            read.append(f"{name.split(' (')[0]}: {colour_name(got)}"
                        + (" (in it)" if same_colour(got, want) and want != CYAN else ""))
        self.rep.fact(label, f"{picture.shape[1]}x{picture.shape[0]} ({self.caster}'s frame rect "
                      f"{viewer['w']}x{viewer['h']}, "
                      f"buffer origin ({viewer['bx']}, {viewer['by']})); " + "; ".join(read),
                      parameters=said.get("parameters"))

    # ------------------------------------------------------------------ the portals' requests
    def dialog_look(self, what: str, before: list[str]) -> None:
        try:
            _how, windows, _more = self.windows_seen()
            new = [str(w.get("title")) for w in windows if str(w.get("title")) not in before]
        except Exception as e:
            new = [f"(windows not told: {type(e).__name__})"]
        img = step(self.rep, f"{what}: the screen while waiting", self.screenshot, f"dialog-{what}")
        self.rep.fact(f"{what}: while waiting", ("new windows: " + ", ".join(new) if new else "no new window told")
                      + ("; screen kept as shots/dialog-" + what + ".png" if img is not None else ""))

    def titles(self) -> list[str]:
        try:
            return [str(w.get("title")) for w in self.windows_seen()[1]]
        except Exception:
            return []

    def portal_screencast(self) -> None:
        """The ScreenCast portal as a program would use it: a session, the sources (a window where the portal offers
        windows, else a monitor; persist mode where it has restore tokens), Start - which waits for a person's choice
        and is closed unanswered, or is answered at once where the backend needs none (xdg-desktop-portal-wlr set to
        choose without a chooser). Where it is answered with an error at once, the request is made again with the
        plainest options (the types alone), and on sway xdg-desktop-portal-wlr's own log is printed (round 3: code 2,
        "A backend call failed: Operation not permitted", nothing more; round 4: "unable to receive a valid format
        from wlr_screencopy") with what wlr-screencopy offers for a frame (`_screencopy_offers`). A stream that comes
        is read, and on sway the layer-shell surface looked for in its frame."""
        if SC not in self.portal_interfaces:
            self.rep.fact("screencast: consent", "no ScreenCast portal")
            return
        bus = self.bus
        version = bus.prop(PORTAL_NAME, PORTAL_PATH, SC, "version")
        kinds = bus.prop(PORTAL_NAME, PORTAL_PATH, SC, "AvailableSourceTypes")
        cursors = bus.prop(PORTAL_NAME, PORTAL_PATH, SC, "AvailableCursorModes") if version >= 2 else 0
        want = WINDOW if kinds & WINDOW else MONITOR
        said = self._screencast("first", want, cursors, version, None, plain=False)
        if said.get("code") not in (None, 0):
            self._xdpw_log("after the first request")
            said = self._screencast("first, the types alone", want, cursors, version, None, plain=True)
            if said.get("code") not in (None, 0):
                self._xdpw_log("after the request with the types alone")
            if said.get("code") not in (None, 0) and self.compositor == "sway":
                self._screencopy_offers()
        if said.get("token"):
            self._screencast("restored", want, cursors, version, said["token"], plain=False)

    def _screencast(self, attempt: str, want: int, cursors: int, version: int, token: str | None,
                    plain: bool) -> dict[str, Any]:
        """One ScreenCast session (`portal_screencast`): {"code": the answer's code, None where none came, "token":
        the restore token given}."""
        bus, portal = self.bus, self.portal
        answer = portal.request(SC, "CreateSession", "(a{sv})", [],
                                {"session_handle_token": bus.v("s", portal.token())}, 15)
        if not answer.get("answered") or answer["code"] != 0:
            self.rep.fact(f"screencast: session ({attempt})", f"not created: {answer}")
            return {"code": answer.get("code")}
        session = str(answer["results"].get("session_handle"))
        options = {"types": bus.v("u", want), "multiple": bus.v("b", False)}
        if not plain:
            if cursors & HIDDEN:
                options["cursor_mode"] = bus.v("u", HIDDEN)
            if version >= 4:
                options["persist_mode"] = bus.v("u", PERSIST_UNTIL_REVOKED)
                if token:
                    options["restore_token"] = bus.v("s", token)
        kind = "window" if want == WINDOW else "monitor"
        try:
            answer = portal.request(SC, "SelectSources", "(oa{sv})", [session], options, 15)
            if not answer.get("answered"):
                self.rep.fact(f"screencast: select ({attempt})", "no answer within 15 s")
                return {}
            if answer["code"] != 0:
                self.rep.fact(f"screencast: select ({attempt}, {kind})", f"answered with code {answer['code']} "
                              f"(options {sorted(options)})")
                return {"code": answer["code"]}
            before = self.titles()
            answer = portal.request(SC, "Start", "(osa{sv})", [session, ""], {}, WAIT_FOR_A_PERSON_S,
                                    meanwhile=(6.0, lambda: self.dialog_look(f"screencast-{attempt.split(',')[0]}",
                                                                             before)))
            if not answer.get("answered"):
                self.rep.fact(f"screencast: consent ({attempt}, {kind})",
                              f"no answer within {WAIT_FOR_A_PERSON_S:.0f} s: the request waits for a person "
                              f"(closed by the probe)")
                return {}
            results = answer["results"]
            streams = results.get("streams") or []
            got = results.get("restore_token")
            self.rep.fact(f"screencast: consent ({attempt}, {kind})",
                          f"answered in {answer['seconds']} s with code {answer['code']}: {len(streams)} stream(s) "
                          f"{[(n, p) for n, p in streams]}; restore token {'given' if got else 'none'} (options "
                          f"{sorted(options)})")
            if answer["code"] != 0 or not streams:
                return {"code": answer["code"]}
            self._portal_frame(attempt, session, streams)
            return {"code": 0, "token": got}
        finally:
            portal.close_session(session)

    def _portal_frame(self, attempt: str, session: str, streams: list[Any]) -> None:
        """The portal's first stream read through its own PipeWire remote: by the gst-launch-1.0 helper and by a frames
        child (its last frame kept); on sway, the layer-shell surface looked for in that frame."""
        np = _numpy()
        from PIL import Image

        bus = self.bus
        fd_list = bus.call(PORTAL_NAME, PORTAL_PATH, SC, "OpenPipeWireRemote", "(oa{sv})", (session, {}), "(h)",
                           fds=bus.Gio.UnixFDList())
        (index,), out_fds = fd_list
        fd = out_fds.get(index)
        try:
            node = int(streams[0][0])
            helper = gst_frame(node, fd=fd, env=self.env, workdir=self.runtime)
            said = self.frames(node, 1.5, "centre", f"portal-{attempt.split(',')[0]}", fd=fd, save=True).result()
            first = (said.get("frames") or [[None, None, None, None]])[0]
            self.rep.fact(f"screencast: frame through the portal ({attempt})",
                          f"helper: {helper.get('size')} {helper.get('caps', {}).get('format', '')} "
                          f"{colour_name(helper.get('middle'))} in {helper.get('seconds')} s"
                          f"{' (' + helper['error'] + ')' if helper.get('error') else ''}; a Python process "
                          f"(appsink): {len(said.get('frames') or [])} frame(s) in 1.5 s, the first "
                          f"{first[1]}x{first[2]} {colour_name(first[3])}"
                          f"{' (' + said['error'] + ')' if said.get('error') else ''}",
                          helper=helper, frames_caps=said.get("caps"))
            picture = said.get("picture")
            if picture is not None:
                Image.fromarray(np.ascontiguousarray(picture)).save(self.shots / "portal-stream.png", optimize=True)
                layer = self.children.get("layer")
                if self.compositor == "sway" and layer is not None:
                    x, y, w, h = RECTS["L"]
                    got = pixel(picture, (x + w // 2, y + h // 2), picture.shape[1] / WIDTH)
                    box = colour_box(picture, YELLOW)
                    self.rep.fact("screencast: the layer-shell surface in the monitor stream",
                                  ("yes" if same_colour(got, YELLOW) else "no")
                                  + f" ({colour_name(got)} at its middle; its yellow box {box[:4] if box else None}"
                                  f" against {RECTS['L']}; frame {picture.shape[1]}x{picture.shape[0]}; the layer's "
                                  f"process {'running' if layer.proc.poll() is None else 'ended'})")
        finally:
            os.close(fd)

    def _screencopy_offers(self) -> None:
        """(sway) What wlr-screencopy offers for a frame of the output, asked on a connection of the probe's own and
        nothing copied: the buffer kinds xdg-desktop-portal-wlr reads before it starts a stream. Its 0.7.1 starts
        none unless a shared-memory format and - from version 3 of the protocol - a DMA-BUF one are offered
        (start_screencast in its src/screencast/screencast.c, which logs "unable to receive a valid format from
        wlr_screencopy"); a DMA-BUF format comes from a renderer on a GPU's render node (the runner's sway draws with
        pixman: none). The render nodes the runner has are said beside it."""
        import glob

        def shm_name(value: int) -> str:  # (wl_shm's own codes for two formats, DRM's four letters for the rest)
            return {0: "ARGB8888", 1: "XRGB8888"}.get(value) or value.to_bytes(4, "little").decode("ascii", "replace")

        seen: list[str] = []
        done: list[str] = []
        wire = Wire(str(self.runtime / self.wayland))
        try:
            manager, output = wire.find("zwlr_screencopy_manager_v1"), wire.find("wl_output")
            if manager is None or output is None:
                self.rep.fact("screencopy: what a frame of the output offers", "no screencopy manager or no output")
                return
            version = min(manager[1], 3)
            bound = wire.bind(manager[0], "zwlr_screencopy_manager_v1", version)
            out = wire.bind(output[0], "wl_output", 1)

            def frame_event(opcode: int, args: Args) -> None:
                if opcode == 0:  # buffer(format, width, height, stride): shared memory
                    fmt, width, height, stride = args.u32(), args.u32(), args.u32(), args.u32()
                    seen.append(f"shared memory {shm_name(fmt)} {width}x{height} stride {stride}")
                    if version < 3:
                        done.append("buffer")
                elif opcode == 5:  # linux_dmabuf(format, width, height), since 3
                    fmt, width, height = args.u32(), args.u32(), args.u32()
                    seen.append(f"DMA-BUF {shm_name(fmt)} {width}x{height}")
                elif opcode == 6:  # buffer_done, since 3
                    done.append("buffer_done")
                elif opcode == 3:  # failed
                    done.append("failed")

            frame = wire.new_id()
            wire.handlers[frame] = frame_event
            wire.send(bound, 0, u32(frame) + i32(0) + u32(out))  # capture_output(frame, overlay_cursor, output)
            end = time.monotonic() + 3.0
            while not done and time.monotonic() < end:
                wire.pump(0.2)
            wire.send(frame, 1)  # destroy (nothing copied)
            wire.roundtrip()
        finally:
            wire.close()
        nodes = sorted(glob.glob("/dev/dri/*"))
        self.rep.fact("screencopy: what a frame of the output offers",
                      f"protocol version {version}: {'; '.join(seen) or 'no buffer kind'}"
                      f" ({done[0] if done else 'no end within 3 s'}); DMA-BUF offered: "
                      f"{'yes' if any(s.startswith('DMA-BUF') for s in seen) else 'no'}; the runner's render nodes: "
                      f"{', '.join(nodes) or 'none'}")

    def _xdpw_log(self, when: str) -> None:
        """(sway) The end of xdg-desktop-portal-wlr's own log (the probe started it with -l DEBUG), into the job's
        log."""
        if self.compositor != "sway":
            return
        try:
            lines = (self.logs / "xdpw.log").read_text("utf-8", "replace").splitlines()
        except OSError:
            lines = ["no log of its own (not started by the probe)"]
        for line in [ln for ln in lines if ln.strip()][-40:]:
            print(f"wayland-log: sway xdpw {when}: {line.rstrip()[:300]}", flush=True)

    def portal_screenshot(self) -> None:
        name = "org.freedesktop.portal.Screenshot"
        if name not in self.portal_interfaces:
            self.rep.fact("screenshot portal (non-interactive)", "not offered")
            return
        before = self.titles()
        answer = self.portal.request(name, "Screenshot", "(sa{sv})", [""],
                                     {"interactive": self.bus.v("b", False), "modal": self.bus.v("b", False)},
                                     15.0, meanwhile=(5.0, lambda: self.dialog_look("screenshot", before)))
        if not answer.get("answered"):
            self.rep.fact("screenshot portal (non-interactive)", "no answer within 15 s: waits for a person")
            return
        uri = str(answer["results"].get("uri", ""))
        size = ""
        if uri.startswith("file://"):
            try:
                from urllib.parse import unquote

                from PIL import Image

                size = "x".join(str(v) for v in Image.open(unquote(uri[7:])).size)
            except Exception as e:
                size = f"unreadable ({type(e).__name__})"
        self.rep.fact("screenshot portal (non-interactive)", f"answered in {answer['seconds']} s, code "
                      f"{answer['code']}" + (f", picture {size}" if size else ""))

    def portal_shortcuts(self) -> None:
        name = "org.freedesktop.portal.GlobalShortcuts"
        if name not in self.portal_interfaces:
            self.rep.fact("global shortcuts: bind", "no GlobalShortcuts portal")
            return
        bus, portal = self.bus, self.portal
        answer = portal.request(name, "CreateSession", "(a{sv})", [],
                                {"session_handle_token": bus.v("s", portal.token())}, 15)
        if not answer.get("answered") or answer["code"] != 0:
            self.rep.fact("global shortcuts: session", f"not created: {answer}")
            return
        session = str(answer["results"].get("session_handle"))
        try:
            shortcuts = [("waylandprobe-action", {"description": bus.v("s", "Wayland probe action"),
                                                  "preferred_trigger": bus.v("s", "CTRL+ALT+F9")})]
            before = self.titles()
            answer = portal.request(name, "BindShortcuts", "(oa(sa{sv})sa{sv})", [session, shortcuts, ""], {},
                                    WAIT_FOR_A_PERSON_S,
                                    meanwhile=(5.0, lambda: self.dialog_look("shortcuts", before)))
            if not answer.get("answered"):
                self.rep.fact("global shortcuts: bind", f"no answer within {WAIT_FOR_A_PERSON_S:.0f} s: waits for a "
                              "person (closed by the probe)")
                return
            self.rep.fact("global shortcuts: bind", f"answered in {answer['seconds']} s, code {answer['code']}: "
                          f"{answer['results'].get('shortcuts')}")
            listed = portal.request(name, "ListShortcuts", "(oa{sv})", [session], {}, 10)
            self.rep.fact("global shortcuts: list", str(listed.get("results", listed)))
        finally:
            portal.close_session(session)

    # ------------------------------------------------------------------ what a normal program is refused (GNOME)
    def gnome_refusals(self) -> None:
        if not self.gnome_shell:
            return
        self.shell_eval("global.context.unsafe_mode = false; 'unsafe mode off'")
        for label, target, method, signature, args, reply in (
                ("Shell.Introspect GetWindows", SHELL_INTROSPECT, "GetWindows", None, (), "(a{ta{sv}})"),
                ("Shell.Screenshot", SHELL_SHOT, "Screenshot", "(bbs)",
                 (False, False, str(self.runtime / "refused.png")), "(bs)"),
                ("Shell.Eval", SHELL, "Eval", "(s)", ("1",), "(bs)")):
            try:
                said = self.bus.call(*target, method, signature, args, reply, timeout=10)
                text = f"answered: {str(said)[:120]}"
            except DBusError as e:
                text = f"refused: {e}"
            self.rep.fact(f"a normal program: {label}", text)
        try:
            session = self.bus.call(*MUTTER_SC, "CreateSession", "(a{sv})", ({},), "(o)")[0]
            self.bus.call(MUTTER_SC[0], session, "org.gnome.Mutter.ScreenCast.Session", "Stop")
            text = f"answered with the unsafe mode off (a session {session} made and stopped)"
        except DBusError as e:
            text = f"refused: {e}"
        self.rep.fact("a normal program: Mutter's ScreenCast", text)


class MutterPointer(Pointer):
    """Mutter's own remote-desktop session (its private D-Bus interface) with a screen cast of the whole output, whose
    stream the absolute moves are given in."""

    how = "Mutter's own RemoteDesktop D-Bus interface"

    def __init__(self, probe: Probe) -> None:
        bus = probe.bus
        self.bus = bus
        self.session = bus.call(*MUTTER_RD, "CreateSession", reply="(o)")[0]
        rd = "org.gnome.Mutter.RemoteDesktop.Session"
        session_id = bus.prop(MUTTER_RD[0], self.session, rd, "SessionId")
        linked = {"remote-desktop-session-id": bus.v("s", session_id)}
        cast = bus.call(*MUTTER_SC, "CreateSession", "(a{sv})", (linked,), "(o)")[0]
        self.stream_path = bus.call(MUTTER_SC[0], cast, "org.gnome.Mutter.ScreenCast.Session", "RecordArea",
                                    "(iiiia{sv})", (0, 0, WIDTH, HEIGHT, {}), "(o)")[0]
        sid, added = bus.watch("org.gnome.Mutter.ScreenCast.Stream", "PipeWireStreamAdded", self.stream_path)
        try:
            bus.call(MUTTER_RD[0], self.session, rd, "Start")
            bus.spin(lambda: added, 10)
        finally:
            bus.unwatch(sid)
        self.node = int(added[0][1][0]) if added else None
        time.sleep(0.5)

    def move(self, x: int, y: int) -> None:
        self.bus.call(MUTTER_RD[0], self.session, "org.gnome.Mutter.RemoteDesktop.Session",
                      "NotifyPointerMotionAbsolute", "(sdd)", (self.stream_path, float(x), float(y)))

    def button(self, pressed: bool) -> None:
        self.bus.call(MUTTER_RD[0], self.session, "org.gnome.Mutter.RemoteDesktop.Session", "NotifyPointerButton",
                      "(ib)", (BTN_LEFT, bool(pressed)))

    def key(self, code: int, pressed: bool) -> None:
        """The key of evdev's *code* pressed or let go (the session's virtual keyboard)."""
        self.bus.call(MUTTER_RD[0], self.session, "org.gnome.Mutter.RemoteDesktop.Session", "NotifyKeyboardKeycode",
                      "(ub)", (int(code), bool(pressed)))

    def stop(self) -> None:
        try:
            self.bus.call(MUTTER_RD[0], self.session, "org.gnome.Mutter.RemoteDesktop.Session", "Stop")
        except DBusError:
            pass


# ---------------------------------------------------------------------------------------------- the commands
def on_its_runner(environ: dict[str, str] | None = None, platform: str | None = None) -> bool:
    """Whether this is a job of .github/workflows/wayland-probe.yml on GitHub's Linux runner: GitHub's own
    variables say so (the workflow's name among them, so that the test suite's runs on GitHub's Linux runner -
    linux-core.yml - never start a compositor, whatever a test asks)."""
    environ = os.environ if environ is None else environ
    platform = sys.platform if platform is None else platform
    return (platform.startswith("linux") and environ.get("GITHUB_ACTIONS") == "true"
            and environ.get("GITHUB_WORKFLOW") == WORKFLOW_NAME and bool(environ.get("RUNNER_TEMP")))


def run(args: argparse.Namespace) -> int:
    out = Path(args.out)
    rep = Report(args.label or args.compositor, out)
    if not on_its_runner():
        rep.fact("refused", f"the probe runs in the workflow {WORKFLOW_NAME!r} on GitHub's Linux runners alone "
                 "(GITHUB_ACTIONS, GITHUB_WORKFLOW): it starts compositors and sends presses into them")
        return 0
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        rep.fact("refused", "no session bus: run it inside dbus-run-session (the job's own bus)")
        return 0
    probe = Probe(args.compositor, out, rep)

    def deadline() -> None:
        # (nothing here waits for anything the hung step may hold: the fact written, every process of the probe's
        # killed, the process ended)
        try:
            rep.cut(args.deadline)
            probe.kill()
        finally:
            os._exit(0)

    timer = threading.Timer(args.deadline, deadline)
    timer.daemon = True
    timer.start()
    try:
        step(rep, "versions", probe.versions)
        step(rep, "pipewire", probe.start_pipewire)
        if not step(rep, "start", probe.start_compositor):
            return 0
        step(rep, "session bus", probe.connect_bus)
        step(rep, "globals", probe.globals_facts)
        if probe.bus is not None:
            step(rep, "portal interfaces", probe.portal_facts)
        step(rep, "windows", probe.windows_phase)
        if args.compositor == "sway" and probe.display:
            step(rep, "scale 1.5", probe.sway_scale)
        if args.compositor in ("gnome", "kwin") and probe.bus is not None:
            step(rep, f"{probe.caster} streams", probe.cast_measure)
        step(rep, "x over x", probe.x_over_x)  # (closes the native window: after everything that shows it)
        if args.compositor in ("gnome", "kwin") and probe.bus is not None:
            step(rep, f"{probe.caster} window stream of the XViewer", probe.cast_viewer)
        step(rep, "press test end", probe.close_pointer)  # (no press is sent from here on: before any portal request)
        if probe.portal is not None and probe.portal_interfaces:
            step(rep, "screencast", probe.portal_screencast)
            step(rep, "screenshot portal", probe.portal_screenshot)
            step(rep, "global shortcuts", probe.portal_shortcuts)
        if args.compositor == "gnome" and probe.bus is not None:
            step(rep, "a normal program", probe.gnome_refusals)
        step(rep, "compositor still running",
             lambda: rep.fact("compositor still running", "yes" if probe.compositor_proc is not None
                              and probe.compositor_proc.poll() is None else
                              f"no (log: {probe.log_tail(args.compositor, 6)})"))
        step(rep, "two outputs", probe.two_outputs)  # (last: it ends the session and starts a second one)
        return 0
    finally:
        rep.doing = "the end (the processes stopped)"
        probe.stop()  # (under the deadline still: a stop that hangs is cut too)
        timer.cancel()
        rep.write()


def table_command(args: argparse.Namespace) -> int:
    jobs: dict[str, dict[str, dict[str, Any]]] = {}
    for path in sorted(Path(args.inputs).rglob("wayland_probe_*.json")):
        try:
            data = json.loads(path.read_text("utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"wayland: table: {path.name} unreadable ({e})")
            continue
        jobs[str(data.get("compositor", path.stem))] = data.get("facts", {})
    text = table(jobs) if jobs else "No report of any job.\n"
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("### Wayland probe: every compositor\n\n" + text + "\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="probe one compositor (inside dbus-run-session, on GitHub's runner)")
    r.add_argument("--compositor", required=True, choices=COMPOSITORS)
    r.add_argument("--out", required=True)
    r.add_argument("--deadline", type=float, default=DEADLINE_S)
    r.add_argument("--label", default="", help="the job's name in the report (default: the compositor's)")
    t = sub.add_parser("table", help="the jobs' reports side by side")
    t.add_argument("--in", dest="inputs", required=True)
    for kind in ("child-native", "child-layer", "child-x"):
        sub.add_parser(kind, help=argparse.SUPPRESS)
    f = sub.add_parser("child-frames", help=argparse.SUPPRESS)
    f.add_argument("--node", type=int, required=True)
    f.add_argument("--fd", type=int, default=0)
    f.add_argument("--seconds", type=float, default=1.0)
    f.add_argument("--point", default="centre")
    f.add_argument("--out", required=True)
    f.add_argument("--save", default="")
    f.add_argument("--crop", action="store_true")
    args = parser.parse_args(argv)
    commands: dict[str, Callable[[argparse.Namespace], int]] = {
        "run": run, "table": table_command, "child-native": child_native, "child-layer": child_layer,
        "child-x": child_x, "child-frames": child_frames}
    try:
        return commands[args.command](args)
    except Exception:
        traceback.print_exc()
        return 2


if __name__ == "__main__":
    sys.exit(main())
