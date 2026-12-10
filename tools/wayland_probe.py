"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: what a Linux Wayland session gives TASlation, compositor by compositor,
found on GitHub's Ubuntu runners in a headless session of the job's own (.github/workflows/wayland-probe.yml; never
shipped, and `run` refuses anywhere but on GitHub's Linux runners).

    python3 tools/wayland_probe.py run --compositor sway --out DIR [--deadline 1200]   # inside dbus-run-session
    python3 tools/wayland_probe.py table --in DIR                                       # the jobs' reports side by side

The questions are those of a Wayland port (docs/DEVELOPMENT.md, "Other operating systems: where the port stands",
stage 4): the X11 port reads another program's window, lays an override-redirect ARGB window with an input region
over it and takes the turn keys by grabs - none of which a Wayland compositor gives a client. So, for sway (wlroots),
weston, GNOME Shell (Mutter) and KWin as Ubuntu's archive has them:

* does the compositor start headless on the runner, which versions, which globals it advertises to an ordinary client
  (layer shell, foreign toplevels, image capture, screencopy, ...), the seat's capabilities and the outputs;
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
  native window is closed, an override-redirect window with an empty input region over a managed XWayland window
  (XD over the XViewer: the X11 port as it is, with a viewer that is an XWayland window too);
* whether a press on the clear or unshaped parts goes through to the window under them (sway: a virtual pointer of
  wlroots' protocol; GNOME: Mutter's own remote-desktop interface) - before any portal request, on the probe's own
  windows alone;
* what the X11 port's own code sees under XWayland (`taslation.capture.x11.desktop`: the windows listed, an XWayland
  "viewer"'s own pixels while a full-screen native window covers it, the window in front, a copy of the root, the
  compositing manager's selection);
* whether a window's frames reach a Python process through PipeWire, and in which size and format: Mutter's own
  screen-cast interface for one window (GNOME; also a covered XWayland window) and for an area, the portal's monitor
  stream on sway (xdg-desktop-portal-wlr set to choose without a chooser: its documented `chooser_type=none`), read by
  a gst-launch-1.0 helper (pipewiresrc, no Python binding) and in-process by GStreamer's appsink through PyGObject.

Each fact is printed as it is found, as ``wayland: <compositor> <topic>: <result>``, and kept with its details in
DIR/wayland_probe_<compositor>.json, written again after each fact; DIR/table.md has the job's table, `table` sets
the jobs' side by side. A step that cannot run says why and the run goes on: `run` ends with 0 whatever it found (2
only for an error of the probe's own outside its steps), and a deadline (`--deadline`) writes the report and ends the
run when something hangs.

What it never does: run anywhere but in its own workflow on GitHub's Linux runners (`on_its_runner`: GITHUB_ACTIONS
and GITHUB_WORKFLOW say so), touch a display or a bus it did not start, answer or get around a consent dialog. Input
(presses of the first button, nothing else) is sent only into the compositor the probe itself started, headless,
onto the probe's own windows and before any portal request: on sway
through wlroots' virtual-pointer protocol on the probe's own socket, on GNOME through Mutter's remote-desktop D-Bus
interface once the bus name is seen to belong to the probe's own gnome-shell. Test-only switches, each named in the
fact it serves: GNOME Shell's --unsafe-mode (Shell.Eval for the windows' places, Shell.Screenshot, Introspect: what a
normal program is refused, which the last step checks with the mode turned off), KWin's
KWIN_SCREENSHOT_NO_PERMISSION_CHECKS (its ScreenShot2 interface for the probe's screenshots). The pictures kept
(DIR/shots) are of the probe's own headless session: its windows, the compositor's own panel and the portals'
dialogs.

Standard library, and what Ubuntu's archive gives: PyGObject (Gio for D-Bus, GTK 3, gtk-layer-shell, GStreamer), Tk,
NumPy and Pillow (for the X side, which imports the X11 port's modules from this checkout, and for the pictures). A
minimal Wayland client of its own (`Wire`, the wire protocol over the compositor's socket) lists the globals, the
seat and the outputs and makes the virtual pointer."""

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
DESKTOP_NAMES = {"sway": "sway", "weston": "weston", "gnome": "GNOME", "kwin": "KDE"}  # XDG_CURRENT_DESKTOP
SOCKET = "wayland-probe"  # the Wayland socket's name where the compositor takes one
WIDTH, HEIGHT = 1280, 1024  # the headless output
NATIVE_TITLE, NATIVE_APP_ID = "WaylandProbe Native", "waylandprobe-native"
VIEWER_TITLE = "WaylandProbe XViewer"  # a managed XWayland window standing in for a viewer under XWayland
LAYER_TITLE = "WaylandProbe Layer"
BTN_LEFT = 0x110  # evdev's first button (linux/input-event-codes.h)

# The colours of the probe's own windows (RGB) and where they are, in the output's logical coordinates at scale 1:
# (x, y, width, height). XA: a Tk override-redirect window, opaque, taking the pointer on its left half alone (Shape's
# input region); XB: the X11 port's overlay (an ARGB override-redirect window), its left half opaque, its right half
# clear, no input region; XC: a Tk override-redirect window at whole-window opacity 0.5 (_NET_WM_WINDOW_OPACITY); L: a
# layer-shell surface on the overlay layer with an empty input region; XViewer: a managed XWayland window.
GREEN, RED, BLUE = (0, 200, 0), (255, 0, 0), (0, 0, 255)
MAGENTA, YELLOW, CYAN, WHITE = (255, 0, 255), (255, 255, 0), (0, 255, 255), (255, 255, 255)
RECTS = {"XA": (100, 100, 300, 200), "XB": (500, 100, 300, 200), "XC": (100, 420, 300, 200),
         "L": (500, 420, 300, 200), "XViewer": (900, 120, 300, 200)}
XC_ALPHA = 0.5
XC_OVER_GREEN = tuple(round(m * XC_ALPHA + g * (1 - XC_ALPHA)) for m, g in zip(MAGENTA, GREEN))
PALETTE = {"green (native)": GREEN, "red (XA)": RED, "blue (XB)": BLUE, "magenta (XC opaque)": MAGENTA,
           "yellow (layer)": YELLOW, "cyan (XViewer)": CYAN, "XC blended over green": XC_OVER_GREEN,
           "white (XD)": WHITE, "black": (0, 0, 0)}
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
# who should get a press at each sample where the input regions are honoured
CLICKS = {"native": "native", "XA-left": "XA", "XA-right": "native", "XB-left": "native", "XB-right": "native",
          "XC": "XC", "L": "native"}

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
KWIN_SHOT = ("org.kde.KWin", "/org/kde/KWin/ScreenShot2", "org.kde.KWin.ScreenShot2")
KWIN_SCRIPTING = ("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting")

# GNOME Shell's Eval (unsafe mode): every window Mutter has, with its frame's place, its layer and its kind
GNOME_WINDOWS_JS = """global.get_window_actors().map(a => { const w = a.meta_window; const r = w.get_frame_rect();
return {id: String(w.get_id()), title: w.get_title() || '', cls: w.get_wm_class() || '',
x11: w.get_client_type() === 1, or: (typeof w.is_override_redirect === 'function') ? w.is_override_redirect() : null,
layer: (typeof w.get_layer === 'function') ? w.get_layer() : null, full: w.is_fullscreen(), focus: w.has_focus(),
above: w.is_above(), x: r.x, y: r.y, w: r.width, h: r.height}; })"""
# a KWin script (5.27 and 6): every window with its frame's place, and the stacking order, said by print()
KWIN_WINDOWS_JS = """(function () {
  var list = (typeof workspace.windowList === "function") ? workspace.windowList() : workspace.clientList();
  var out = [];
  for (var i = 0; i < list.length; i++) {
    var w = list[i]; var g = w.frameGeometry;
    out.push({title: "" + w.caption, cls: "" + w.resourceClass, pid: w.pid, x: g.x, y: g.y, w: g.width, h: g.height,
              full: !!w.fullScreen, above: !!w.keepAbove, x11: !!(w.windowId && w.windowId > 0)});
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
        out.mkdir(parents=True, exist_ok=True)

    def fact(self, topic: str, result: Any, **details: Any) -> None:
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
    """*fn* run; an exception of it is the fact *topic* (with its traceback), and the run goes on."""
    try:
        return fn(*args, **kwargs)
    except Exception as e:  # (anything: the probe goes on to the next question)
        rep.fact(topic, f"probe error: {type(e).__name__}: {e}", traceback=traceback.format_exc())
        return None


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
    """An event's arguments, read in their order."""

    def __init__(self, body: bytes) -> None:
        self.body, self.at = body, 0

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
        self.registry = self.new_id()
        self.handlers[self.registry] = self._registry_event
        self.send(1, 1, u32(self.registry))  # wl_display.get_registry
        self.roundtrip()

    def new_id(self) -> int:
        self.next_id += 1
        return self.next_id - 1

    def send(self, obj: int, opcode: int, args: bytes = b"") -> None:
        self.sock.sendall(message(obj, opcode, args))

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
        data, ancillary, _flags, _address = self.sock.recvmsg(1 << 16, socket.CMSG_SPACE(16 * 4))
        for level, kind, payload in ancillary:  # (no event the probe asks for carries one: closed)
            if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                fds = array.array("i")
                fds.frombytes(payload[: len(payload) - len(payload) % fds.itemsize])
                for fd in fds:
                    os.close(fd)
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
                handler(opcode, Args(body))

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


class VirtualPointer:
    """A pointer of wlroots' virtual-pointer protocol on the probe's own compositor (sway), which gives its seat the
    pointer capability; a press of the first button at a place of the output layout (`click`)."""

    def __init__(self, wire: Wire, extent: tuple[int, int]) -> None:
        found = wire.find("zwlr_virtual_pointer_manager_v1")
        if found is None:
            raise WireError("the compositor has no zwlr_virtual_pointer_manager_v1")
        self.wire, self.extent = wire, extent
        manager = wire.bind(found[0], "zwlr_virtual_pointer_manager_v1", min(found[1], 2))
        self.id = wire.new_id()
        wire.send(manager, 0, u32(0) + u32(self.id))  # create_virtual_pointer(seat: the default, id)
        wire.roundtrip()

    def click(self, x: int, y: int) -> None:
        t = int(time.monotonic() * 1000)
        w, h = self.extent
        self.wire.send(self.id, 1, u32(t) + u32(x) + u32(y) + u32(w) + u32(h))  # motion_absolute
        self.wire.send(self.id, 4)  # frame
        self.wire.roundtrip()
        time.sleep(0.2)
        for state in (1, 0):  # pressed, released
            self.wire.send(self.id, 2, u32(t + 300 + state) + u32(BTN_LEFT) + u32(state))  # button
            self.wire.send(self.id, 4)
            self.wire.roundtrip()
            time.sleep(0.08)

    def stop(self) -> None:
        """The virtual pointer destroyed: the seat has no pointer of the probe's from here on."""
        self.wire.send(self.id, 8)  # destroy
        self.wire.roundtrip()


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


def gi_frame(node: int, fd: int | None = None, timeout: float = 15.0) -> dict[str, Any]:
    """One frame of the stream *node* read in this process by GStreamer's appsink through PyGObject."""
    import gi

    gi.require_version("Gst", "1.0")
    from gi.repository import Gst

    Gst.init(None)
    own_fd = os.dup(fd) if fd else None  # (pipewiresrc closes the one it is given)
    source = f"pipewiresrc path={node} always-copy=true" + (f" fd={own_fd}" if own_fd else "")
    pipeline = Gst.parse_launch(f"{source} ! videoconvert ! video/x-raw,format=BGRx ! "
                                "appsink name=sink max-buffers=1 drop=true sync=false")
    sink = pipeline.get_by_name("sink")
    started = time.monotonic()
    pipeline.set_state(Gst.State.PLAYING)
    try:
        sample = sink.emit("try-pull-sample", int(timeout * Gst.SECOND))
        if sample is None:
            return {"error": f"no sample within {timeout:.0f} s"}
        structure = sample.get_caps().get_structure(0)
        width, height = structure.get_value("width"), structure.get_value("height")
        buffer = sample.get_buffer()
        ok, info = buffer.map(Gst.MapFlags.READ)
        try:
            data = bytes(info.data) if ok else b""
        finally:
            if ok:
                buffer.unmap(info)
        return {"seconds": round(time.monotonic() - started, 2), "size": (width, height),
                "caps": structure.to_string()[:200],
                "middle": _middle_colour(data, width, height) if len(data) >= width * height * 4 else None}
    finally:
        pipeline.set_state(Gst.State.NULL)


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


# ---------------------------------------------------------------------------------------------- the children
def say(text: str) -> None:
    print(text, flush=True)


def child_native(_args: argparse.Namespace) -> int:
    """A native Wayland window (GTK 3, GDK_BACKEND=wayland) filled with GREEN, maximised; "fullscreen",
    "unfullscreen" and "quit" on stdin; each press said ("press native")."""
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk

    GLib.set_prgname(NATIVE_APP_ID)  # (the xdg_toplevel's app_id)
    css = Gtk.CssProvider()
    css.load_from_data(b"window, window.background { background-color: #00c800; background-image: none; }")
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    win = Gtk.Window(title=NATIVE_TITLE)
    win.set_default_size(900, 700)
    win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    win.connect("button-press-event", lambda _w, e: say(f"press native {e.x:.0f} {e.y:.0f} {e.button}"))
    win.connect("window-state-event", lambda _w, e: say(f"state {int(e.new_window_state)}"))
    win.connect("focus-in-event", lambda *_: say("focus native in"))
    win.connect("focus-out-event", lambda *_: say("focus native out"))
    win.connect("destroy", lambda *_: Gtk.main_quit())
    win.maximize()
    win.show_all()

    def on_stdin(_channel: Any, _condition: Any) -> bool:
        line = sys.stdin.readline()
        if not line or line.strip() == "quit":
            Gtk.main_quit()
            return False
        command = line.strip()
        if command == "fullscreen":
            win.fullscreen()
            win.present()  # (a compositor may keep a full-screen window that is not focused in the normal layer)
        elif command == "unfullscreen":
            win.unfullscreen()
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


def child_x(_args: argparse.Namespace) -> int:
    """The XWayland windows (Tk, on $DISPLAY): the managed XViewer (CYAN), XA (RED, override-redirect, its input
    region its left half), XC (MAGENTA, override-redirect, -alpha XC_ALPHA) and XB, the X11 port's own overlay
    (`taslation.capture.x11.overlay`: ARGB, BLUE left half, clear right half, no input region); "raise" and "quit"
    on stdin; each press said ("x-press NAME")."""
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
    tops = {}
    for name, colour, alpha in (("XA", "#ff0000", None), ("XC", "#ff00ff", XC_ALPHA)):
        top = tk.Toplevel(root)
        top.withdraw()
        top.overrideredirect(True)
        x, y, w, h = RECTS[name]
        top.geometry(f"{w}x{h}+{x}+{y}")
        top.configure(background=colour)
        if alpha is not None:
            top.attributes("-alpha", alpha)
        top.bind("<ButtonPress>", press(name))
        top.deiconify()
        tops[name] = top
    root.update_idletasks()
    root.update()
    time.sleep(0.3)
    root.update()
    overlay_window: Any = None
    xlib: Any = None
    conn: Any = None
    try:
        import numpy as np

        from taslation.capture.x11 import overlay, xlib

        conn = xlib.Connection()
        with conn.lock:
            shaped = conn.set_input(int(tops["XA"].wm_frame(), 16), [(0, 0, RECTS["XA"][2] // 2, RECTS["XA"][3])])
        say(f"xa input region left half: {shaped}")
        overlay_window = overlay.Overlay("WaylandProbe XB")
        x, y, w, h = RECTS["XB"]
        picture = np.zeros((h, w, 4), np.uint8)
        picture[:, : w // 2] = (255, 0, 0, 255)  # (premultiplied BGRA: opaque blue; the right half clear)
        shown = overlay_window.show(picture, (x, y))
        overlay_window.listen()
        say(f"xb shown {shown} composited {overlay_window.composited()}")
    except Exception as e:  # (the X11 port's code under XWayland: what fails is the finding)
        say(f"x-repo-error {type(e).__name__}: {e}")

    def poll() -> None:
        if overlay_window is not None:
            for kind, px, py, button, _state in overlay_window.presses():
                if kind == xlib.BUTTON_PRESS:
                    say(f"x-press XB {px} {py} {button}")
        root.after(50, poll)

    def on_stdin(_file: Any, _mask: Any) -> None:
        line = sys.stdin.readline()
        command = line.strip()
        if not line or command == "quit":
            root.destroy()
            return
        if command == "raise":
            for top in tops.values():
                top.lift()
            if overlay_window is not None:
                overlay_window.raise_()
        elif command == "xd" and "XD" not in tops:
            # XD: an override-redirect window (WHITE) over the XViewer's left half, taking the pointer nowhere - the
            # X11 layer over a viewer that is an XWayland window too
            vx, vy, vw, vh = viewer.winfo_rootx(), viewer.winfo_rooty(), viewer.winfo_width(), viewer.winfo_height()
            top = tk.Toplevel(root)
            top.withdraw()
            top.overrideredirect(True)
            top.geometry(f"{vw // 2}x{vh}+{vx}+{vy}")
            top.configure(background="#ffffff")
            top.bind("<ButtonPress>", press("XD"))
            top.deiconify()
            root.update()
            tops["XD"] = top
            shaped = None
            if conn is not None:
                with conn.lock:
                    shaped = conn.set_input(int(top.wm_frame(), 16), [])
            say(f"xd at {vx} {vy} {vw // 2} {vh} input region empty: {shaped}")
        say(f"did {command}")

    root.tk.createfilehandler(sys.stdin, tk.READABLE, on_stdin)
    root.after(50, poll)
    ids = {name: top.wm_frame() for name, top in tops.items()}
    root.after(800, lambda: say(f"ready viewer={viewer.wm_frame()} " + " ".join(f"{k}={v}" for k, v in ids.items())))
    root.mainloop()
    if overlay_window is not None:
        overlay_window.close()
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

    def tail(self, n: int = 6) -> str:
        return " / ".join(self.lines()[-n:])

    def stop(self) -> None:
        self.command("quit")
        try:
            self.proc.wait(3)
        except subprocess.TimeoutExpired:
            _kill_group(self.proc)
        self.handle.close()


def _kill_group(proc: subprocess.Popen) -> None:
    try:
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
                    "xdg-desktop-portal-gtk", "gstreamer1.0-pipewire", "libgtk-layer-shell0", "python3-gi"]
        code, out, _err = sh(["dpkg-query", "-W", "-f", "${Package} ${Version} ${db:Status-Abbrev}\\n"] + packages)
        installed = [" ".join(line.split()[:2]) for line in out.splitlines() if line.split()[-1:] == ["ii"]]
        self.rep.fact("packages", ", ".join(installed) or "none of them")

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
        if not self.display:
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
        self._started_script(script, env_file, then_sleep=False)
        x, y, w, h = RECTS["XViewer"]
        config = self.runtime / "sway.conf"
        config.write_text("\n".join([
            f"output HEADLESS-1 resolution {WIDTH}x{HEIGHT} position 0 0 scale 1",
            "default_border none", "default_floating_border none", "focus_follows_mouse no", "xwayland force",
            f'for_window [title="^{VIEWER_TITLE}$"] floating enable, move absolute position {x} {y}',
            f"exec {script}", ""]), "utf-8")
        # xdg-desktop-portal-wlr's own setting for no chooser (xdg-desktop-portal-wlr(5): chooser_type=none, the
        # output named): a person's choice made in its configuration file, which the probe states in its fact
        portal_dir = self.config / "xdg-desktop-portal-wlr"
        portal_dir.mkdir(parents=True, exist_ok=True)
        (portal_dir / "config").write_text("[screencast]\nchooser_type=none\noutput_name=HEADLESS-1\nmax_fps=30\n",
                                           "utf-8")
        env = dict(self.env, WLR_BACKENDS="headless", WLR_LIBINPUT_NO_DEVICES="1", WLR_RENDERER="pixman",
                   WLR_HEADLESS_OUTPUTS="1")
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
        env_file, script = self.runtime / "kwin-env", self.runtime / "kwin-started.sh"
        self._started_script(script, env_file, then_sleep=True)
        # KWIN_SCREENSHOT_NO_PERMISSION_CHECKS: KWin's test switch for its ScreenShot2 interface (the probe's
        # screenshots); the Wayland globals' restrictions are left as they are
        env = dict(self.env, KWIN_SCREENSHOT_NO_PERMISSION_CHECKS="1", QT_LOGGING_RULES="kwin_scripting=true")
        argv = ["kwin_wayland", "--virtual", "--xwayland", "--width", str(WIDTH), "--height", str(HEIGHT),
                "--socket", SOCKET, str(script)]
        self.compositor_proc = self.spawn("kwin", argv, env)
        said = self._env_file(env_file, 60)
        if not said.get("WAYLAND_DISPLAY") and not self._socket_up(SOCKET, 5):
            return False
        self.wayland = said.get("WAYLAND_DISPLAY") or SOCKET
        self.display = said.get("DISPLAY", "")
        self.xauthority = said.get("XAUTHORITY", "")
        return True

    def connect_bus(self) -> None:
        self.bus = Bus()
        names = ("WAYLAND_DISPLAY", "DISPLAY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "XDG_RUNTIME_DIR",
                 "XDG_CONFIG_HOME", "SWAYSOCK")
        self.bus.update_activation_environment({k: self.env[k] for k in names if self.env.get(k)})
        self.portal = Portal(self.bus)
        if self.compositor == "gnome" and self.gnome_shell:
            up = wait_for(lambda: "org.gnome.Shell" in self.bus.names(), 60, every=0.5)
            if up:
                self.shell_eval("Main.overview.hide(); 'overview hidden'")
            self.rep.fact("gnome-shell on the bus", "yes (unsafe mode, a test switch)" if up else "no")

    # ------------------------------------------------------------------ the globals
    def globals_facts(self) -> None:
        self.wire = Wire(str(self.runtime / self.wayland))
        listed = sorted((interface, version) for interface, version in self.wire.globals.values())
        self.rep.fact("globals", f"{len(listed)} advertised to an ordinary client",
                      all=[f"{i} v{v}" for i, v in listed])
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
                frame = self.mutter_record("area", (0, 0, WIDTH, HEIGHT), keep=True)
                img, how = frame.get("array"), "Mutter's ScreenCast RecordArea"
        elif self.compositor == "kwin":
            img, how = self.kwin_screenshot(), "KWin's ScreenShot2 (test switch)"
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
        else:
            self.rep.fact("XWayland windows (Tk, the X11 port's overlay)", "no XWayland display")
        layer = self.child("layer", "child-layer", self.wayland_env())
        said = layer.wait_line("layer-shell supported", 15) or ""
        shown = layer.wait_line("ready", 10) if not said.endswith("False") else None
        self.rep.fact("layer-shell surface (GTK 3, gtk-layer-shell)",
                      ("shown" if shown else "not shown") + f" ({said or layer.tail()})")
        time.sleep(2.5)
        step(self.rep, "X max", self.x_facts, "max")  # (first: the XViewer's place, which `look` names)
        self.look("max")
        if self.pointer is not None:
            step(self.rep, "press test", self.clicks, SAMPLES, CLICKS)
        native.command("fullscreen")
        time.sleep(2.5)
        step(self.rep, "X full", self.x_facts, "full")
        self.look("full")
        if "x" in self.children:
            self.children["x"].command("raise")
            time.sleep(1.5)
            self.look("full+raise")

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
    shot_how = ""

    # ------------------------------------------------------------------ the presses
    def open_pointer(self) -> Any:
        if self.compositor == "sway":
            # (the probe's own sway: its socket lies in the probe's own runtime folder)
            if not str(self.runtime / self.wayland).startswith(str(self.runtime)) or self.compositor_proc is None:
                raise RuntimeError("not the probe's own compositor")
            pointer = VirtualPointer(self.wire, (WIDTH, HEIGHT))
            time.sleep(0.5)
            caps = seat_and_outputs(self.wire)["seats"]
            self.rep.fact("input for the press test", "wlroots' virtual pointer on the probe's own sway; seat now "
                          + "; ".join(", ".join(s.get("capabilities", [])) for s in caps))
            return pointer
        if self.compositor == "gnome":
            owner = self.bus.owner_pid(MUTTER_RD[0])
            if self.compositor_proc is None or owner != self.compositor_proc.pid:
                raise RuntimeError(f"{MUTTER_RD[0]} belongs to process {owner}, not the probe's own compositor")
            pointer = MutterPointer(self)
            self.rep.fact("input for the press test", "Mutter's own RemoteDesktop D-Bus interface on the probe's own "
                          f"gnome-shell (stream {pointer.stream_path}, node {pointer.node})")
            return pointer
        self.rep.fact("input for the press test", "none used here (no test-only input facility of this compositor's "
                      "is used)")
        return None

    def close_pointer(self) -> None:
        if self.pointer is not None:
            self.pointer, pointer = None, self.pointer
            pointer.stop()
            self.rep.fact("press test end", "the probe's input closed (before any portal request)")

    def x_over_x(self) -> None:
        """The X11 layer over a viewer that is an XWayland window too (the X11 port as it is, under XWayland): the
        native window closed, XD - override-redirect, its input region empty - laid over the XViewer's left half;
        what is drawn, X's own hit test there, and who gets a press on XD and on the XViewer beside it."""
        if "x" not in self.children or not self.display:
            self.rep.fact("x over x", "no XWayland windows")
            return
        native = self.children.get("native")
        if native is not None:
            native.stop()
            del self.children["native"]
        xwin = self.children["x"]
        xwin.command("xd")
        said = xwin.wait_line("xd at", 10)
        if not said:
            self.rep.fact("x over x", f"XD not shown: {xwin.tail()}")
            return
        x, y, w, h = (int(v) for v in said.split()[2:6])
        time.sleep(1.5)
        samples = {"XD (input region empty) over XViewer": ((x + w // 2, y + h // 2), WHITE),
                   "XViewer beside XD": ((x + w + w // 2, y + h // 2), CYAN)}
        self.rep.fact("x over x: XD", said.split(" ", 1)[1])
        img = step(self.rep, "x over x: screenshot", self.screenshot, "x-over-x")
        if img is not None:
            for name, (point, want) in samples.items():
                got = pixel(img, point)
                self.rep.fact(f"x over x: {name} drawn", "as asked" if same_colour(got, want) else colour_name(got))
        os.environ["DISPLAY"] = self.display
        from taslation.capture.x11 import xlib

        c = xlib.Connection()
        try:
            with c.lock:
                hit = c.child_at(*samples["XD (input region empty) over XViewer"][0])
        finally:
            c.close()
        self.rep.fact("x over x: X's own hit test at XD", f"window 0x{hit:x}" if hit else "no window (root)")
        if self.pointer is not None:
            self.clicks(samples, {name: "XViewer" for name in samples})

    def clicks(self, samples: dict[str, tuple[tuple[int, int], Any]], expected: dict[str, str]) -> None:
        """A press of the first button at each of *samples*; who got it, by the windows' own words, beside who would
        where the input regions are honoured (*expected*)."""
        children = list(self.children.values())
        for c in children:
            c.new_lines()
        for name, (point, _want) in samples.items():
            if name == "L" and "layer" in self.children and not self.children["layer"].wait_line("ready", 0.1):
                continue
            self.pointer.click(*point)
            time.sleep(0.8)
            who = []
            for c in children:
                for line in c.new_lines():
                    if line.startswith("press native"):
                        who.append("native")
                    elif line.startswith("press layer"):
                        who.append("layer")
                    elif line.startswith("x-press "):
                        who.append(line.split()[1])
            got = ", ".join(sorted(set(who))) or "nobody (taken by no window of the probe's)"
            want = expected[name]
            self.rep.fact(f"press at {name} {point}",
                          got + ("" if got == want else f" (were the input regions honoured: {want})"))

    # ------------------------------------------------------------------ the X side (the X11 port's code under XWayland)
    def x_facts(self, phase: str) -> None:
        if not self.display:
            self.rep.fact(f"X {phase}", "no XWayland display")
            return
        os.environ["DISPLAY"] = self.display
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        np = _numpy()
        from taslation.capture.x11 import desktop, xlib

        c = xlib.Connection()
        try:
            with c.lock:
                if phase == "max":
                    shape = c.extension("Xext") is not None
                    self.rep.fact("X: compositing manager's selection (_NET_WM_CM_S0)",
                                  "owned" if c.compositing() else "not owned (the X11 layer would refuse to start)")
                    self.rep.fact("X: ARGB visual, Shape", f"{'yes' if c.argb_visual() is not None else 'no'}, "
                                  f"{c.versions.get('Xext') if shape else 'no Shape'}")
                hit = c.child_at(*SAMPLES["XA-right"][0])
        finally:
            c.close()
        if phase == "max":
            self.rep.fact("X: X's own hit test at XA's unshaped half",
                          f"window 0x{hit:x}" if hit else "no window (root)")
        windows = desktop.list_windows()
        viewer = next((w for w in windows if w.title == VIEWER_TITLE), None)
        self.rep.fact(f"X {phase}: windows listed (_NET_CLIENT_LIST)",
                      ", ".join(f"{w.title} {w.rect}" for w in windows) or "none")

        def own_pixels() -> None:
            picture = np.asarray(desktop.capture_window(viewer.hwnd).convert("RGB"))
            h, w = picture.shape[:2]
            self.rep.fact(f"X {phase}: XViewer's own pixels (the X11 port's capture)",
                          f"{colour_name(tuple(int(v) for v in picture[h // 2, w // 2]))} ({w}x{h})")

        def front() -> None:
            found = desktop.foreground_window()
            self.rep.fact(f"X {phase}: window in front (_NET_ACTIVE_WINDOW)",
                          f"{desktop.window_title(found)!r}" if found else "none")

        def root_copy() -> None:
            (x, y), _want = SAMPLES["native"]
            root = np.asarray(desktop.capture_screen_rect(x - 20, y - 20, 40, 40).convert("RGB"))
            self.rep.fact(f"X {phase}: the root's copy where the native window is",
                          colour_name(tuple(int(v) for v in root[20, 20])))

        if viewer is not None:
            r = viewer.rect
            self.viewer_rect = (r[0], r[1], r[2] - r[0], r[3] - r[1])
            step(self.rep, f"X {phase}: XViewer's own pixels (the X11 port's capture)", own_pixels)
        step(self.rep, f"X {phase}: window in front (_NET_ACTIVE_WINDOW)", front)
        step(self.rep, f"X {phase}: the root's copy where the native window is", root_copy)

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

    # ------------------------------------------------------------------ Mutter's screen casts (GNOME)
    def mutter_record(self, kind: str, what: Any, keep: bool = False) -> dict[str, Any]:
        """A Mutter screen cast of a window (*what*: its id) or an area (x, y, width, height), one frame read: its
        stream's Parameters and the frame's facts (`gst_frame`; *keep*: the frame as an array too, by the in-process
        reader)."""
        bus = self.bus
        version = bus.prop(MUTTER_SC[0], MUTTER_SC[1], MUTTER_SC[2], "Version")
        session = bus.call(*MUTTER_SC, "CreateSession", "(a{sv})", ({},), "(o)")[0]
        iface = "org.gnome.Mutter.ScreenCast.Session"
        try:
            if kind == "window":
                props = {"window-id": bus.v("t", int(what)), "cursor-mode": bus.v("u", 0)}
                stream = bus.call(MUTTER_SC[0], session, iface, "RecordWindow", "(a{sv})", (props,), "(o)")[0]
            else:
                stream = bus.call(MUTTER_SC[0], session, iface, "RecordArea", "(iiiia{sv})",
                                  tuple(what) + ({"cursor-mode": bus.v("u", 0)},), "(o)")[0]
            sid, added = bus.watch("org.gnome.Mutter.ScreenCast.Stream", "PipeWireStreamAdded", stream)
            try:
                bus.call(MUTTER_SC[0], session, iface, "Start")
                bus.spin(lambda: added, 10)
            finally:
                bus.unwatch(sid)
            if not added:
                return {"error": "no PipeWireStreamAdded within 10 s", "version": version}
            node = int(added[0][1][0])
            try:
                params = bus.prop(MUTTER_SC[0], stream, "org.gnome.Mutter.ScreenCast.Stream", "Parameters")
            except DBusError as e:
                params = f"error: {e}"
            out: dict[str, Any] = {"version": version, "node": node, "parameters": params}
            out["helper"] = gst_frame(node, env=self.env, workdir=self.runtime)
            if keep:
                out["array"] = self._frame_array(node)
            else:
                try:
                    out["in process"] = gi_frame(node)
                except Exception as e:
                    out["in process"] = {"error": f"{type(e).__name__}: {e}"}
            return out
        finally:
            try:
                bus.call(MUTTER_SC[0], session, iface, "Stop")
            except DBusError:
                pass

    def _frame_array(self, node: int) -> Any:
        import gi

        gi.require_version("Gst", "1.0")
        from gi.repository import Gst

        np = _numpy()
        Gst.init(None)
        pipeline = Gst.parse_launch(f"pipewiresrc path={node} always-copy=true ! videoconvert ! "
                                    "video/x-raw,format=BGRx ! appsink name=sink max-buffers=1 drop=true sync=false")
        sink = pipeline.get_by_name("sink")
        pipeline.set_state(Gst.State.PLAYING)
        try:
            sample = sink.emit("try-pull-sample", 10 * Gst.SECOND)
            if sample is None:
                return None
            structure = sample.get_caps().get_structure(0)
            width, height = structure.get_value("width"), structure.get_value("height")
            buffer = sample.get_buffer()
            ok, info = buffer.map(Gst.MapFlags.READ)
            try:
                data = bytes(info.data)
            finally:
                buffer.unmap(info)
            pixels = np.frombuffer(data[: width * height * 4], np.uint8).reshape(height, width, 4)
            return pixels[:, :, 2::-1].copy()  # (B, G, R, x -> R, G, B)
        finally:
            pipeline.set_state(Gst.State.NULL)

    def mutter_streams(self) -> None:
        if not self.gnome_shell:
            self.rep.fact("Mutter window streams", "not tried: no shell to name the windows")
            return
        windows = self.shell_eval(GNOME_WINDOWS_JS) or []
        for label, title in (("native window", NATIVE_TITLE), ("XViewer, covered by the full-screen native window",
                                                                VIEWER_TITLE)):
            target = next((w for w in windows if title in str(w.get("title"))), None)
            if target is None:
                self.rep.fact(f"Mutter window stream: {label}", "window not found")
                continue
            said = self.mutter_record("window", target["id"])
            helper, inside = said.get("helper", {}), said.get("in process", {})
            self.rep.fact(f"Mutter window stream: {label}",
                          f"helper: {helper.get('size')} {helper.get('caps', {}).get('format', '')} "
                          f"{colour_name(helper.get('middle'))} in {helper.get('seconds')} s"
                          f"{' (' + helper['error'] + ')' if helper.get('error') else ''}; in process: "
                          f"{inside.get('size')} {colour_name(inside.get('middle'))}"
                          f"{' (' + inside['error'] + ')' if inside.get('error') else ''}; "
                          f"Parameters {said.get('parameters')}", details={k: v for k, v in said.items()})
        said = self.mutter_record("area", (0, 0, WIDTH, HEIGHT), keep=True)
        frame = said.pop("array", None)
        red = colour_box(frame, RED) if frame is not None else None
        self.rep.fact("Mutter area stream (whole output)",
                      f"{said.get('helper', {}).get('size')}; the X layer XA {'is' if red else 'is not'} in it",
                      details=said)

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
        if SC not in self.portal_interfaces:
            self.rep.fact("screencast: consent", "no ScreenCast portal")
            return
        bus, portal = self.bus, self.portal
        version = bus.prop(PORTAL_NAME, PORTAL_PATH, SC, "version")
        kinds = bus.prop(PORTAL_NAME, PORTAL_PATH, SC, "AvailableSourceTypes")
        cursors = bus.prop(PORTAL_NAME, PORTAL_PATH, SC, "AvailableCursorModes") if version >= 2 else 0
        want = WINDOW if kinds & WINDOW else MONITOR
        token = None
        for attempt in ("first", "restored"):
            answer = portal.request(SC, "CreateSession", "(a{sv})", [],
                                    {"session_handle_token": bus.v("s", portal.token())}, 15)
            if not answer.get("answered") or answer["code"] != 0:
                self.rep.fact(f"screencast: session ({attempt})", f"not created: {answer}")
                return
            session = str(answer["results"].get("session_handle"))
            options = {"types": bus.v("u", want), "multiple": bus.v("b", False)}
            if cursors & HIDDEN:
                options["cursor_mode"] = bus.v("u", HIDDEN)
            if version >= 4:
                options["persist_mode"] = bus.v("u", PERSIST_UNTIL_REVOKED)
                if token:
                    options["restore_token"] = bus.v("s", token)
            try:
                answer = portal.request(SC, "SelectSources", "(oa{sv})", [session], options, 15)
                if not answer.get("answered"):
                    self.rep.fact(f"screencast: select ({attempt})", "no answer within 15 s")
                    return
                before = self.titles()
                answer = portal.request(SC, "Start", "(osa{sv})", [session, ""], {}, WAIT_FOR_A_PERSON_S,
                                        meanwhile=(6.0, lambda: self.dialog_look(f"screencast-{attempt}", before)))
                kind = "window" if want == WINDOW else "monitor"
                if not answer.get("answered"):
                    self.rep.fact(f"screencast: consent ({attempt}, {kind})",
                                  f"no answer within {WAIT_FOR_A_PERSON_S:.0f} s: the request waits for a person "
                                  f"(closed by the probe)")
                    return
                results = answer["results"]
                streams = results.get("streams") or []
                token = results.get("restore_token")
                self.rep.fact(f"screencast: consent ({attempt}, {kind})",
                              f"answered in {answer['seconds']} s with code {answer['code']}: {len(streams)} stream(s) "
                              f"{[(n, p) for n, p in streams]}; restore token {'given' if token else 'none'}")
                if answer["code"] != 0 or not streams:
                    return
                fd_list = bus.call(PORTAL_NAME, PORTAL_PATH, SC, "OpenPipeWireRemote", "(oa{sv})", (session, {}),
                                   "(h)", fds=bus.Gio.UnixFDList())
                (index,), out_fds = fd_list
                fd = out_fds.get(index)
                try:
                    node = int(streams[0][0])
                    helper = gst_frame(node, fd=fd, env=self.env, workdir=self.runtime)
                    try:
                        inside = gi_frame(node, fd=fd)
                    except Exception as e:
                        inside = {"error": f"{type(e).__name__}: {e}"}
                    self.rep.fact(f"screencast: frame through the portal ({attempt})",
                                  f"helper: {helper.get('size')} {helper.get('caps', {}).get('format', '')} "
                                  f"{colour_name(helper.get('middle'))} in {helper.get('seconds')} s"
                                  f"{' (' + helper['error'] + ')' if helper.get('error') else ''}; in process: "
                                  f"{inside.get('size')} {colour_name(inside.get('middle'))}"
                                  f"{' (' + inside['error'] + ')' if inside.get('error') else ''}",
                                  helper=helper, inside=inside)
                finally:
                    os.close(fd)
            finally:
                portal.close_session(session)
            if not token:
                return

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


class MutterPointer:
    """Mutter's own remote-desktop session (its private D-Bus interface) with a screen cast of the whole output, whose
    stream the absolute moves are given in; a press of the first button (`click`)."""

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

    def click(self, x: int, y: int) -> None:
        rd = "org.gnome.Mutter.RemoteDesktop.Session"
        self.bus.call(MUTTER_RD[0], self.session, rd, "NotifyPointerMotionAbsolute", "(sdd)",
                      (self.stream_path, float(x), float(y)))
        time.sleep(0.2)
        for state in (True, False):
            self.bus.call(MUTTER_RD[0], self.session, rd, "NotifyPointerButton", "(ib)", (BTN_LEFT, state))
            time.sleep(0.08)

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
    rep = Report(args.compositor, out)
    if not on_its_runner():
        rep.fact("refused", f"the probe runs in the workflow {WORKFLOW_NAME!r} on GitHub's Linux runners alone "
                 "(GITHUB_ACTIONS, GITHUB_WORKFLOW): it starts compositors and sends presses into them")
        return 0
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        rep.fact("refused", "no session bus: run it inside dbus-run-session (the job's own bus)")
        return 0
    probe = Probe(args.compositor, out, rep)

    def deadline() -> None:
        rep.fact("deadline", f"the run was ended after {args.deadline} s; the facts so far are kept")
        try:
            probe.stop()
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
        if args.compositor == "gnome" and probe.bus is not None:
            step(rep, "Mutter streams", probe.mutter_streams)
        step(rep, "x over x", probe.x_over_x)  # (closes the native window: after everything that shows it)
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
        return 0
    finally:
        timer.cancel()
        probe.stop()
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
    r.add_argument("--deadline", type=float, default=1200.0)
    t = sub.add_parser("table", help="the jobs' reports side by side")
    t.add_argument("--in", dest="inputs", required=True)
    for kind in ("child-native", "child-layer", "child-x"):
        sub.add_parser(kind, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    commands: dict[str, Callable[[argparse.Namespace], int]] = {
        "run": run, "table": table_command, "child-native": child_native, "child-layer": child_layer,
        "child-x": child_x}
    try:
        return commands[args.command](args)
    except Exception:
        traceback.print_exc()
        return 2


if __name__ == "__main__":
    sys.exit(main())
