"""What Linux (X11 and Wayland) and macOS offer for what TASlation does on Windows, tried on GitHub's runners (a dev
tool for .github/workflows/port-probe.yml; never shipped, and `run` refuses anywhere but on GitHub's runners).

    python tools/port_probe.py run --job linux-x11 --out DIR        # the probe of one runner, on that runner
    python tools/port_probe.py engines --job macos --out DIR        # PyTorch and llama.cpp's archives, into the report
    python tools/port_probe.py summary --job macos --out DIR        # the report as Markdown, for the job's summary

TASlation finds the viewer's window, captures its pixels, lays its lettering on a see-through, click-through, topmost
layer exactly over it, and sees the reader's page-turn keys before the viewer does - all through the Windows API
(`taslation/capture/windows.py`, `wgc.py`, `seethrough.py`, `turnkeys.py`). Before a port to Linux or macOS is written,
this probe gathers facts on GitHub's runners (the owner has neither a Linux nor a Mac computer): for each capability it
tries the techniques the platform offers, one after the other, and records for each whether it worked, the exception's
text and the time it took, in ``port_probe_<job>.json`` - written again after every technique, so that a run cut short
still leaves what it found, and printed by the workflow to the job's log.

The capabilities, and how a result is judged:

* environment - the runner: OS and version, session type, display server, Python and Tk, the screen, a GPU.
* standin - a plain Tk window in a process of its own (`standin_main`), the stand-in viewer: a top band with an ASCII
  title and twelve cells of known colours (`COLOURS`) at a known place. It writes where its content is (as Tk says)
  and logs every click and key it receives, so that the probe can tell whether a click or a key reached it.
* find_window - another process's window (the stand-in's) and its rectangle, compared with the stand-in's own word.
* capture - the window's pixels in memory, judged against the known colours (`judge_standin`): its own pixels, black,
  one colour, partly, or other pixels (on macOS without the Screen Recording permission the desktop shows where the
  window is). A capture of the window while the probe's layer lies over it tells whether the capture sees the window
  alone (as Windows.Graphics.Capture gives TASlation the viewer's frames) or the screen with the layer on it.
* overlay - a second process (`overlay_main`) shows a borderless, always-on-top window over the stand-in's content,
  clear but for a white plate with ASCII text over the first cell and a black band at half alpha over the second (the
  soft edge of lettering, which TASlation draws with per-pixel alpha); a capture of the screen there (`judge_layer`)
  shows whether the stand-in shows through, the plate shows and the band blends. Where the display is the probe's own
  (an Xvfb, or a sway with the headless backend, started by the workflow for the job) a click is then sent to a clear
  point and to the plate, and the stand-in's and the layer's logs say which of them got it.
* keys - a key (and a wheel tick) seen before the focused window, held, and passed on. On X11 a passive grab on the
  root in synchronous mode and XAllowEvents(ReplayKeyboard) after a hold, which delivers that very key to the focused
  window as if no grab had been there: the hold-and-pass-on of a low-level hook on Windows, with nothing sent again.
  XRecord and XInput 2's raw events only listen. On macOS whether an event tap can be created at all (no input is
  sent); on Wayland what the compositor and the portal offer, and an X11 grab through XWayland.
* engines - PyTorch (the CPU build; on macOS MPS too), installed by pip for that step alone, and the prebuilt archives
  of the llama.cpp release engine-pin.json pins (and of the newest), by the names GitHub lists.

Input: TASlation sends no key or click to the viewer, and the repository's tools send no input to a desktop. This probe
sends clicks and keys only to a display that is its own - the Xvfb the workflow started for the job, or the sway with
the headless backend it started: a private virtual screen on a runner that is deleted after the job, which no person
looks at (`private_x_display`, `private_sway` refuse anywhere else, and off GitHub's runners). On macOS it sends none.

Pictures: an artifact may hold only what the probe itself drew. A crop of the stand-in's rectangle is kept as a PNG
only when the judge found the probe's own colours in it (`keep_picture`); anything else (the runner's desktop, a black
or unknown picture) is described in numbers only. No picture of a whole screen is ever written.

Every technique runs inside `attempt`, which catches everything; `run` writes the report whatever happens, and a
deadline (`--deadline`) writes it and ends the process when something hangs. Standard library only, but for what each
job installs: python-xlib and mss (pip, pinned in `PINS`), pyobjc (pip, pinned), and on Linux Tk, PyGObject with GTK 3
and gtk-layer-shell, the X server, the compositors and their tools from the distribution (apt).
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import datetime
import faulthandler
import json
import os
import platform
import re
import select
import shutil
import struct
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import zlib
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve()
ROOT = HERE.parent.parent
SCHEMA = 1

# The jobs of .github/workflows/port-probe.yml and the platform each runs on (the start of sys.platform).
JOBS = {"linux-x11": "linux", "linux-wayland": "linux", "macos": "darwin"}

# The capabilities in the report's order, each with the question it answers.
CAPABILITIES = {
    "environment": "What the runner is: OS and version, session type, display server, Python, Tk, screen, GPU.",
    "standin": "A plain Tk window (the stand-in viewer) with a known pattern at a known place, in its own process.",
    "find_window": "Find another process's window (the stand-in's) and its rectangle on the screen.",
    "capture": "Capture that window's pixels in memory - its real pixels, or black, or the desktop without it?",
    "overlay": "A see-through, click-through, always-on-top borderless layer exactly over that window.",
    "keys": "See the reader's keys (and the wheel) before the focused window, hold them briefly, pass them on.",
    "engines": "PyTorch (CPU; on macOS also MPS), and llama.cpp's prebuilt servers for the platform.",
}

# What a technique's "result" says.
RESULTS = {
    "worked": "the technique did what the capability needs",
    "failed": "it was tried and did not (the error says why)",
    "unavailable": "its library, tool or interface is not there on this runner",
    "inconclusive": "it was tried, but what it gave cannot be judged here (the error says why)",
    "recorded": "a fact, not a try: an interface's presence, a permission's state",
    "skipped": "not tried here (the error says why)",
}

# The packages the workflow installs with pip for the probe, at these versions (tests/test_port_probe.py checks that
# the workflow pins the same): small and well known. On Linux the rest comes from the distribution (apt).
PINS = {"python-xlib": "0.33", "mss": "10.2.0", "pyobjc": "13.1"}
PYOBJC_PACKAGES = ("pyobjc-core", "pyobjc-framework-Cocoa", "pyobjc-framework-Quartz",
                   "pyobjc-framework-ScreenCaptureKit", "pyobjc-framework-ApplicationServices")

# ---------------------------------------------------------------------------------------------- the synthetic pictures

STANDIN_TITLE = "PortProbe-StandIn"
LAYER_TITLE = "PortProbe-Layer"
STANDIN_TEXT = "PORT PROBE STAND-IN - synthetic test pattern"
LAYER_TEXT = "LAYER TEXT"
STANDIN_AT = (100, 120)  # where the stand-in's window is asked to be (Tk's geometry); its content's place is measured
WIDTH, HEIGHT = 480, 340  # the stand-in's content, and the layer
BAND_H = 40  # the stand-in's top band, with its title
CELL_W, CELL_H = 120, 100
# twelve cells, four by three under the band, each channel 50, 150 or 250: any two differ by 100 or more in a channel
# (a display's colour management cannot make one the other), and none is near the plate's white, black, the band or
# the second cell under the layer's band (`shaded`)
COLOURS = (
    ((250, 50, 50), (50, 250, 50), (50, 50, 250), (250, 250, 50)),
    ((250, 50, 250), (50, 250, 250), (250, 150, 50), (150, 150, 150)),
    ((150, 50, 50), (50, 150, 150), (150, 50, 250), (150, 250, 50)),
)
BAND = (30, 30, 30)
PLATE = (250, 250, 250)  # the layer's opaque plate, with LAYER_TEXT in black
PLATE_BOX = (6, 46, 108, 88)  # x, y, width, height in the stand-in's content: over cell (0, 0)
SHADE_BOX = (126, 46, 108, 88)  # black at SHADE_ALPHA: over cell (1, 0)
SHADE_ALPHA = 128
UNDER_LAYER = ((0, 0), (1, 0))  # the cells the plate and the band lie over
PLATE_POINT = (60, 118)  # where the plate is looked at: below its text
SHADE_POINT = (180, 100)
CLEAR_CLICK = (300, 190)  # the middle of cell (2, 1): clear in every layer
PLATE_CLICK = (60, 110)
MATCH_DISTANCE = 70  # the largest difference of a channel for a colour still to count as the one wanted
HOLD_S = 0.15  # how long a key or a wheel tick is held before it is passed on
KEY = "Next"  # the keysym of Page Down, a page-turn key (X11's name; Tk gives the same)


def cell_centre(column: int, row: int) -> tuple[int, int]:
    return column * CELL_W + CELL_W // 2, BAND_H + row * CELL_H + CELL_H // 2


def shaded(colour: tuple[int, int, int]) -> tuple[int, int, int]:
    """*colour* under black at SHADE_ALPHA (premultiplied "over")."""
    return tuple(round(c * (255 - SHADE_ALPHA) / 255) for c in colour)


def _palette() -> dict[str, tuple[int, int, int]]:
    named = {f"cell {c},{r}": colour for r, row in enumerate(COLOURS) for c, colour in enumerate(row)}
    named.update({"plate": PLATE, "black": (0, 0, 0), "band": BAND, "shade": shaded(COLOURS[0][1])})
    return named


PALETTE = _palette()


def distance(a, b) -> int:
    return max(abs(int(x) - int(y)) for x, y in zip(a, b))


def nearest(rgb) -> tuple[str, int]:
    """The palette's colour nearest *rgb*, and how far: a colour counts as one of the probe's when it is nearer to that
    one than to any other and within MATCH_DISTANCE (a display's colour management may move it a little)."""
    name, colour = min(PALETTE.items(), key=lambda item: distance(rgb, item[1]))
    return name, distance(rgb, colour)


def matches(rgb, wanted: str) -> bool:
    name, far = nearest(rgb)
    return name == wanted and far <= MATCH_DISTANCE


class Frame:
    """A picture in memory: *height* rows of *stride* bytes, a pixel's bytes named by *order* ("BGRA", "RGB", "ARGB",
    ...: what is not R, G or B is not read). *origin* is the screen point of its pixel (0, 0) and *scale* its pixels a
    screen unit (2 on a Retina display, where the screen's units are points), so that `at` takes screen points."""

    def __init__(self, width: int, height: int, data, stride: int, order: str, origin=(0, 0), scale: float = 1.0,
                 source: str = ""):
        if len(order) not in (3, 4) or not set("RGB") <= set(order):
            raise ValueError(f"no pixel order {order!r}")
        if width <= 0 or height <= 0:
            raise ValueError(f"an empty picture ({width} x {height})")
        if len(data) < stride * (height - 1) + width * len(order):
            raise ValueError(f"{len(data)} bytes for {width} x {height} ({order}, {stride} bytes a row)")
        self.width, self.height, self.data, self.stride, self.order = width, height, data, stride, order
        self.origin, self.scale, self.source = (origin[0], origin[1]), scale or 1.0, source
        self.bpp = len(order)
        self._r, self._g, self._b = order.index("R"), order.index("G"), order.index("B")

    def rgb(self, x: int, y: int) -> tuple[int, int, int]:
        x = min(max(int(x), 0), self.width - 1)
        y = min(max(int(y), 0), self.height - 1)
        i = y * self.stride + x * self.bpp
        return self.data[i + self._r], self.data[i + self._g], self.data[i + self._b]

    def mean(self, x: float, y: float, radius: int = 4) -> tuple[int, int, int]:
        """The mean colour of the square of side 2 * radius + 1 about the pixel (x, y)."""
        sums, n = [0, 0, 0], 0
        for yy in range(int(y) - radius, int(y) + radius + 1):
            for xx in range(int(x) - radius, int(x) + radius + 1):
                px = self.rgb(xx, yy)
                sums[0] += px[0]
                sums[1] += px[1]
                sums[2] += px[2]
                n += 1
        return tuple(round(s / n) for s in sums)

    def at(self, sx: float, sy: float, radius: int = 4) -> tuple[int, int, int]:
        """The mean colour about the screen point (sx, sy)."""
        return self.mean((sx - self.origin[0]) * self.scale, (sy - self.origin[1]) * self.scale,
                         max(1, round(radius * self.scale)))

    def crop(self, sx: float, sy: float, width: int, height: int) -> tuple[int, int, bytes]:
        """The RGB pixels of the screen rectangle (sx, sy, width, height), at the picture's own resolution."""
        x0 = max(0, int(round((sx - self.origin[0]) * self.scale)))
        y0 = max(0, int(round((sy - self.origin[1]) * self.scale)))
        w = max(1, min(self.width - x0, int(round(width * self.scale))))
        h = max(1, min(self.height - y0, int(round(height * self.scale))))
        out = bytearray()
        for y in range(y0, y0 + h):
            row = bytes(self.data[y * self.stride + x0 * self.bpp:y * self.stride + (x0 + w) * self.bpp])
            rgb = bytearray(w * 3)
            rgb[0::3] = row[self._r::self.bpp]
            rgb[1::3] = row[self._g::self.bpp]
            rgb[2::3] = row[self._b::self.bpp]
            out += rgb
        return w, h, bytes(out)

    def describe(self) -> dict:
        return {"source": self.source, "size": [self.width, self.height], "order": self.order,
                "origin": list(self.origin), "scale": round(self.scale, 3)}


def synthetic_frame(layer: str | None = None) -> Frame:
    """The stand-in's content as it is drawn (RGB), with the layer over it: None, "see-through" (the plate and the band
    at half alpha), "opaque" (the plate on black: per-pixel alpha lost) - what the judges are tested against."""
    data = bytearray(WIDTH * HEIGHT * 3)

    def fill(x0, y0, w, h, colour):
        for y in range(y0, y0 + h):
            data[(y * WIDTH + x0) * 3:(y * WIDTH + x0 + w) * 3] = bytes(colour) * w

    fill(0, 0, WIDTH, HEIGHT, BAND)
    for r, row in enumerate(COLOURS):
        for c, colour in enumerate(row):
            fill(c * CELL_W, BAND_H + r * CELL_H, CELL_W, CELL_H, colour)
    if layer == "opaque":
        fill(0, 0, WIDTH, HEIGHT, (0, 0, 0))
    if layer in ("see-through", "opaque"):
        fill(*PLATE_BOX, PLATE)
        sx, sy, sw, sh = SHADE_BOX
        for y in range(sy, sy + sh):
            for x in range(sx, sx + sw):
                i = (y * WIDTH + x) * 3
                data[i:i + 3] = bytes(shaded(tuple(data[i:i + 3])))
    return Frame(WIDTH, HEIGHT, bytes(data), WIDTH * 3, "RGB", (0, 0), 1.0, "synthetic")


REAL, BLACK, UNIFORM, PARTIAL, OTHER = "real-pixels", "black", "one-colour", "partly", "other"
VERDICT_WORDS = {
    REAL: "the stand-in's own pixels",
    BLACK: "black",
    UNIFORM: "one colour all over (not the stand-in)",
    PARTIAL: "the stand-in in part only",
    OTHER: "other pixels, not the stand-in (the desktop or another window)",
}
SEE_THROUGH = "see-through"
LAYER_WORDS = {
    SEE_THROUGH: "the stand-in shows through the clear part, and the plate shows",
    "opaque": "the plate shows, but the clear part is black: no per-pixel alpha (no compositing?)",
    "whole-alpha": "the stand-in and the layer blend everywhere: one alpha for the whole window",
    "not-shown": "the stand-in alone: the layer is not in the picture",
    "other": "other pixels",
}


def judge_standin(frame: Frame, left: float, top: float, skip=()) -> dict:
    """Whether *frame* shows the stand-in whose content's top-left is the screen point (left, top): its cells' colours
    (but those in *skip*) against the ones drawn."""
    cells = []
    for r, row in enumerate(COLOURS):
        for c, colour in enumerate(row):
            if (c, r) in skip:
                continue
            x, y = cell_centre(c, r)
            got = frame.at(left + x, top + y)
            cells.append({"cell": [c, r], "want": list(colour), "got": list(got),
                          "match": matches(got, f"cell {c},{r}")})
    n, total = sum(cell["match"] for cell in cells), len(cells)
    got = [cell["got"] for cell in cells]
    if n >= total - 1:
        verdict = REAL
    elif all(max(g) <= 24 for g in got):
        verdict = BLACK
    elif max(distance(g, got[0]) for g in got) <= 12:
        verdict = UNIFORM
    elif n >= total // 3:
        verdict = PARTIAL
    else:
        verdict = OTHER
    return {"verdict": verdict, "words": VERDICT_WORDS[verdict], "cells_matching": n, "of": total, "cells": cells,
            "frame": frame.describe()}


def judge_layer(frame: Frame, left: float, top: float) -> dict:
    """Whether *frame* shows the probe's layer over the stand-in: the plate, the band at half alpha, and the stand-in
    through the clear part."""
    clear = judge_standin(frame, left, top, skip=UNDER_LAYER)
    plate_got = frame.at(left + PLATE_POINT[0], top + PLATE_POINT[1])
    shade_got = frame.at(left + SHADE_POINT[0], top + SHADE_POINT[1])
    plate = matches(plate_got, "plate")
    name, far = nearest(shade_got)
    band = {"shade": "half alpha, blended", "black": "opaque black", "cell 1,0": "absent (the stand-in)",
            "plate": "the plate's colour"}.get(name, "other") if far <= MATCH_DISTANCE else "other"
    n, total = clear["cells_matching"], clear["of"]
    halves = sum(distance(cell["got"], shaded(tuple(cell["want"]))) <= 30 for cell in clear["cells"])
    if plate and n >= total - 1:
        verdict = SEE_THROUGH
    elif plate and clear["verdict"] == BLACK:
        verdict = "opaque"
    elif not plate and n >= total - 1 and matches(plate_got, "cell 0,0"):
        verdict = "not-shown"
    elif halves >= total - 1:
        verdict = "whole-alpha"
    else:
        verdict = "other"
    return {"verdict": verdict, "words": LAYER_WORDS[verdict], "plate": {"got": list(plate_got), "shown": plate},
            "band": {"got": list(shade_got), "seen_as": band}, "clear_cells_matching": n, "of": total,
            "clear_cells": clear["cells"], "frame": frame.describe()}


def png_bytes(width: int, height: int, rgb: bytes) -> bytes:
    """A PNG of 8-bit RGB rows (the standard library's zlib; no Pillow on the runners' system Pythons)."""
    stride = width * 3
    raw = b"".join(b"\x00" + rgb[y * stride:(y + 1) * stride] for y in range(height))

    def chunk(tag: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def parse_ppm(blob: bytes, origin, units_wide: float, source: str) -> Frame:
    """A binary PPM (P6, what grim writes with -t ppm) as a Frame."""
    m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+(\d+)\s", blob)
    if m is None:
        raise ValueError(f"not a binary PPM: {blob[:16]!r}")
    width, height, top = (int(v) for v in m.groups())
    if top != 255:
        raise ValueError(f"a PPM of {top} levels")
    return Frame(width, height, blob[m.end():], width * 3, "RGB", origin, width / units_wide, source)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:70] or "x"


# -------------------------------------------------------------------------------------------------------- the report


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


class Unavailable(Exception):
    """The technique's library, tool or interface is not on this runner: no failure of the technique itself."""


class Skip(Exception):
    """The technique was not tried here, for the reason given."""


def _fresh_capability(name: str) -> dict:
    return {"question": CAPABILITIES[name], "techniques": [], "notes": []}


class Report:
    """``port_probe_<job>.json`` in *out*: written whole again after every technique (atomically), so that whatever
    stops the run, what was found until then is on the disk."""

    def __init__(self, job: str, out: Path):
        self.job = job
        self.out = Path(out)
        self.path = self.out / f"port_probe_{job}.json"
        self.current = "the start"
        self._lock = threading.RLock()
        self.data: dict[str, Any] = {
            "probe": "tools/port_probe.py", "schema": SCHEMA, "job": job, "platform_expected": JOBS.get(job),
            "started_utc": _now(), "finished_utc": None, "complete": False, "stopped": None,
            "results_mean": RESULTS,
            "capabilities": {name: _fresh_capability(name) for name in CAPABILITIES},
            "pictures": [], "notes": [],
        }

    @classmethod
    def load_or_new(cls, job: str, out: Path) -> "Report":
        """The report `run` wrote for *job* in *out*, to add to (the engines step); a new one when there is none."""
        report = cls(job, out)
        try:
            old = json.loads(report.path.read_text("utf-8"))
        except (OSError, ValueError) as e:
            report.data["notes"].append(f"no report of the run step to add to ({type(e).__name__}): a new one")
            return report
        if old.get("schema") != SCHEMA or old.get("job") != job:
            report.data["notes"].append("the report found was of another job or schema: a new one")
            return report
        for name in CAPABILITIES:
            old.setdefault("capabilities", {}).setdefault(name, _fresh_capability(name))
        old.setdefault("notes", [])
        old.setdefault("pictures", [])
        report.data = old
        return report

    def add(self, capability: str, record: dict) -> None:
        with self._lock:
            self.data["capabilities"][capability]["techniques"].append(record)
            self.save()

    def note(self, capability: str, text: str) -> None:
        with self._lock:
            self.data["capabilities"][capability]["notes"].append(text)

    def picture(self, name: str, what: str) -> None:
        with self._lock:
            self.data["pictures"].append({"file": f"pictures/{name}", "what": what})

    def save(self) -> None:
        with self._lock:
            self.out.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            text = json.dumps(self.data, indent=1, ensure_ascii=True, default=str) + "\n"
            tmp.write_text(text, encoding="utf-8", newline="\n")
            os.replace(tmp, self.path)

    def finish(self, stopped: str | None = None) -> None:
        with self._lock:
            self.data["finished_utc"] = _now()
            self.data["complete"] = stopped is None
            if stopped:
                self.data["stopped"] = stopped
            self.save()


def attempt(report: Report, capability: str, name: str, fn: Callable[..., dict | None], *args, **kwargs) -> dict:
    """Runs one technique, catching everything, and adds its record to the report: its result (`RESULTS`; *fn* may
    give "result" and "error" in the dict it returns, else it "worked"), the error's type and text, the seconds it took,
    and what *fn* returned (its "finding": one line for the summary)."""
    record: dict[str, Any] = {"technique": name, "result": "failed", "seconds": None, "error": None, "detail": {}}
    report.current = f"{capability}: {name}"
    print(f"[{capability}] {name} ...", flush=True)
    start = time.perf_counter()
    try:
        detail = dict(fn(*args, **kwargs) or {})
        record["result"] = detail.pop("result", "worked")
        record["error"] = detail.pop("error", None)
        record["detail"] = detail
    except Unavailable as e:
        record["result"], record["error"] = "unavailable", str(e)
    except Skip as e:
        record["result"], record["error"] = "skipped", str(e)
    except ImportError as e:
        record["result"], record["error"] = "unavailable", f"{type(e).__name__}: {e}"
    except (Exception, SystemExit) as e:  # (everything a technique may raise is a finding)
        record["result"], record["error"] = "failed", f"{type(e).__name__}: {e}"[:800]
        record["trace"] = traceback.format_exc(limit=-4).strip().splitlines()[-8:]
    record["seconds"] = round(time.perf_counter() - start, 3)
    report.add(capability, record)
    said = record["error"] or record["detail"].get("finding") or ""
    print(f"[{capability}] {name}: {record['result'].upper()} in {record['seconds']} s"
          + (f" - {said}" if said else ""), flush=True)
    return record


def start_watchdog(report: Report, seconds: float) -> None:
    """After *seconds* the report is written with what hung, every process the probe started is stopped, and the
    process ends (exit code 3); a few seconds before, every thread's stack goes to stderr (the job's log)."""
    faulthandler.dump_traceback_later(max(5.0, seconds - 5.0), exit=False)

    def fire() -> None:
        time.sleep(seconds)
        try:
            report.finish(stopped=f"the probe's deadline of {seconds:.0f} s passed during {report.current}")
            print(f"port_probe: deadline of {seconds:.0f} s passed during {report.current}; report written",
                  flush=True)
        finally:
            stop_children()
            os._exit(3)

    threading.Thread(target=fire, name="port-probe-deadline", daemon=True).start()


# ----------------------------------------------------------------------------------------- the probe's own processes


CHILDREN: list["Child"] = []


class Child:
    """A process of the probe's own (`standin_main`, `overlay_main`) with its files in <out>/children: the JSON it
    writes once it is shown (*ready*), the JSON lines of what it received (*events*), a file whose presence asks it to
    end (*quit*), and its output (*log*)."""

    def __init__(self, report: Report, name: str, argv: list[str], env: dict | None = None,
                 python: str | None = None):
        folder = report.out / "children"
        folder.mkdir(parents=True, exist_ok=True)
        self.name = name
        self.ready_path = folder / f"{name}.ready.json"
        self.events_path = folder / f"{name}.events.jsonl"
        self.quit_path = folder / f"{name}.quit"
        self.log_path = folder / f"{name}.log"
        for path in (self.ready_path, self.events_path, self.quit_path):
            path.unlink(missing_ok=True)
        command = [python or sys.executable, "-u", str(HERE), *argv, "--ready", str(self.ready_path),
                   "--events", str(self.events_path), "--quit", str(self.quit_path)]
        self._log = open(self.log_path, "wb")
        self.proc = subprocess.Popen(command, stdout=self._log, stderr=subprocess.STDOUT, env=env, cwd=str(ROOT))
        CHILDREN.append(self)

    def ready(self) -> dict | None:
        try:
            return json.loads(self.ready_path.read_text("utf-8"))
        except (OSError, ValueError):
            return None

    def wait_ready(self, timeout: float = 25.0) -> dict:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            info = self.ready()
            if info is not None:
                if info.get("error"):
                    raise RuntimeError(f"{self.name}: {info['error']} | {self.tail()}")
                return info
            if self.proc.poll() is not None:
                raise RuntimeError(f"{self.name} ended (exit code {self.proc.returncode}) before it was shown: "
                                   f"{self.tail()}")
            time.sleep(0.1)
        raise RuntimeError(f"{self.name} was not shown within {timeout:.0f} s: {self.tail()}")

    def events(self, since: float = 0.0) -> list[dict]:
        try:
            lines = self.events_path.read_text("utf-8").splitlines()
        except OSError:
            return []
        out = []
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("t", 0) >= since:
                out.append(event)
        return out

    def tail(self, lines: int = 12) -> str:
        try:
            text = self.log_path.read_text("utf-8", errors="replace")
        except OSError:
            return "(no output)"
        return " | ".join(text.strip().splitlines()[-lines:]) or "(no output)"

    def stop(self, wait: float = 4.0) -> int | None:
        try:
            self.quit_path.write_text("quit", encoding="utf-8")
        except OSError:
            pass
        try:
            self.proc.wait(wait)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            try:
                self.proc.wait(3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(3)
        self._log.close()
        if self in CHILDREN:
            CHILDREN.remove(self)
        return self.proc.returncode


def stop_children() -> None:
    for child in list(CHILDREN):
        try:
            child.stop(wait=1.0)
        except Exception:  # (the deadline's last act: nothing may keep it from writing the report)
            pass


def run_cmd(argv: list[str], timeout: float = 30.0, env: dict | None = None,
            binary: bool = False) -> subprocess.CompletedProcess:
    """A program's run, its output captured; Unavailable when it is not on the PATH."""
    exe = argv[0] if os.path.isabs(argv[0]) else shutil.which(argv[0])
    if not exe:
        raise Unavailable(f"no {argv[0]} on the PATH")
    if binary:
        return subprocess.run([exe, *argv[1:]], capture_output=True, timeout=timeout, env=env)
    return subprocess.run([exe, *argv[1:]], capture_output=True, timeout=timeout, env=env, text=True,
                          encoding="utf-8", errors="replace")


def _write_json(path: str | Path, data: dict) -> None:
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, default=str), encoding="utf-8")
    os.replace(tmp, path)


class _EventLog:
    """A child's log of what it received, one JSON object a line, flushed at once (the probe reads it meanwhile)."""

    def __init__(self, path: str):
        self._file = open(path, "a", encoding="utf-8")

    def __call__(self, kind: str, **fields) -> None:
        self._file.write(json.dumps({"t": time.time(), "kind": kind, **fields}, default=str) + "\n")
        self._file.flush()


def _quit_wanted(a, started: float) -> bool:
    return os.path.exists(a.quit) or time.monotonic() - started > a.seconds


def _hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(rgb)


# ------------------------------------------------------------------------------------------------- the stand-in viewer


def standin_main(a) -> int:
    """The stand-in viewer: a plain, decorated Tk window (as a viewer's), the band and the twelve cells; every click,
    wheel tick and key it receives goes to the events file, and where its content is (Tk's own word) to the ready
    file, again whenever it moves."""
    log = _EventLog(a.events)
    try:
        import tkinter as tk

        root = tk.Tk()
    except Exception as e:  # (no Tk, no display: the probe records it)
        _write_json(a.ready, {"error": f"{type(e).__name__}: {e}", "pid": os.getpid(), "python": sys.version})
        return 2
    root.title(STANDIN_TITLE)
    root.geometry(f"{WIDTH}x{HEIGHT}+{a.x}+{a.y}")
    root.resizable(False, False)
    canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, highlightthickness=0, borderwidth=0, background=_hex(BAND))
    canvas.pack()
    canvas.create_text(12, BAND_H // 2, anchor="w", text=STANDIN_TEXT, fill="#ffffff", font=("Courier", 12, "bold"))
    for r, row in enumerate(COLOURS):
        for c, colour in enumerate(row):
            x0, y0 = c * CELL_W, BAND_H + r * CELL_H
            canvas.create_rectangle(x0, y0, x0 + CELL_W, y0 + CELL_H, fill=_hex(colour), outline="")
    canvas.bind("<ButtonPress>", lambda e: log("button", num=e.num, x=e.x, y=e.y, x_root=e.x_root, y_root=e.y_root))
    canvas.bind("<MouseWheel>", lambda e: log("wheel", delta=e.delta, x=e.x, y=e.y))
    root.bind_all("<KeyPress>", lambda e: log("key", keysym=e.keysym, keycode=e.keycode, state=e.state))
    if a.topmost:
        try:
            root.attributes("-topmost", True)
        except tk.TclError:
            pass
    started = time.monotonic()
    state = {"announced": False, "pending": None}

    def number(text) -> int | None:
        try:
            return int(str(text), 0)
        except ValueError:
            return None

    def announce() -> None:
        state["pending"] = None
        try:
            root.update_idletasks()
            try:
                focus = str(root.focus_get())
            except (KeyError, tk.TclError):
                focus = None
            info = {
                "pid": os.getpid(), "python": sys.version.split()[0], "executable": sys.executable,
                "tcl_patchlevel": str(root.tk.call("info", "patchlevel")),
                "tk_patchlevel": str(root.tk.globalgetvar("tk_patchLevel")),
                "windowingsystem": str(root.tk.call("tk", "windowingsystem")),
                "tk_scaling": float(root.tk.call("tk", "scaling")), "dpi": float(root.winfo_fpixels("1i")),
                "screen": [root.winfo_screenwidth(), root.winfo_screenheight()], "depth": root.winfo_depth(),
                "visual": str(root.winfo_visual()), "toplevel_id": root.winfo_id(),
                "frame": str(root.wm_frame()), "frame_id": number(root.wm_frame()),
                "content": [canvas.winfo_rootx(), canvas.winfo_rooty(), canvas.winfo_width(), canvas.winfo_height()],
                "asked": [a.x, a.y], "mapped": bool(canvas.winfo_ismapped()),
                "viewable": bool(canvas.winfo_viewable()), "focus": focus, "said_at": time.time(),
            }
        except Exception as e:  # (said, not raised: the probe reads it)
            info = {"error": f"{type(e).__name__}: {e}", "pid": os.getpid()}
        _write_json(a.ready, info)
        state["announced"] = True

    def first() -> None:
        if canvas.winfo_viewable() or time.monotonic() - started > 8:
            root.after(500, announce)  # (the window manager's placement first)
        else:
            root.after(100, first)

    def moved(_event) -> None:
        if state["announced"]:
            if state["pending"] is not None:
                root.after_cancel(state["pending"])
            state["pending"] = root.after(150, announce)

    def focus() -> None:
        try:
            root.lift()
            root.focus_force()
            canvas.focus_set()
        except tk.TclError:
            pass

    def poll() -> None:
        if _quit_wanted(a, started):
            root.destroy()
            return
        root.after(150, poll)

    root.bind("<Configure>", moved)
    root.after(100, first)
    root.after(300, focus)
    root.after(150, poll)
    root.mainloop()
    return 0


# ------------------------------------------------------------------------------------------------------- the layers


LAYER_BACKENDS = ("x11-argb", "x11-shape", "tk-alpha", "tk-argb-visual", "gtk-layer-shell", "tk-macos", "cocoa")


def layer_argb(order: str = "BGRA", shade: bool = True) -> bytes:
    """The layer's picture, premultiplied, rows of WIDTH pixels in *order* ("BGRA": X11's ZPixmap at depth 32 on a
    little-endian server, and what UpdateLayeredWindow takes on Windows; "ARGB" on a big-endian one): clear, the
    plate opaque, the band black at SHADE_ALPHA."""
    def pixel(rgb, alpha) -> bytes:
        values = {"R": rgb[0] * alpha // 255, "G": rgb[1] * alpha // 255, "B": rgb[2] * alpha // 255, "A": alpha}
        return bytes(values[ch] for ch in order)

    rows = []
    clear = bytes(WIDTH * 4)
    for y in range(HEIGHT):
        row = bytearray(clear)
        boxes = [(PLATE_BOX, pixel(PLATE, 255))] + ([(SHADE_BOX, pixel((0, 0, 0), SHADE_ALPHA))] if shade else [])
        for (bx, by, bw, bh), px in boxes:
            if by <= y < by + bh:
                row[bx * 4:(bx + bw) * 4] = px * bw
        rows.append(bytes(row))
    return b"".join(rows)


def overlay_main(a) -> int:
    """The layer (a process of its own, as TASlation's lettering window is a window of its own): *a.backend* is the
    technique, *a.input* its input region ("none": the whole window takes clicks; "empty": none; "plate": the plate
    alone, as a side pane's plates), *a.input_method* how it is set on X11 ("shape": the Shape extension's input
    kind; "xfixes": XFixesSetWindowShapeRegion). It writes what it set up to the ready file and its clicks to the
    events file; a failure of its set-up goes to the ready file as its error."""
    log = _EventLog(a.events)
    backends = {"x11-argb": _layer_x11_argb, "x11-shape": _layer_x11_shape, "tk-alpha": _layer_tk_x11,
                "tk-argb-visual": _layer_tk_x11, "gtk-layer-shell": _layer_gtk, "tk-macos": _layer_tk_macos,
                "cocoa": _layer_cocoa}
    try:
        return backends[a.backend](a, log)
    except Exception as e:  # (the probe reads it from the ready file)
        _write_json(a.ready, {"error": f"{type(e).__name__}: {e}", "pid": os.getpid(),
                              "trace": traceback.format_exc().strip().splitlines()[-6:]})
        return 2


def _x11_argb_visual(screen):
    """The screen's 32-bit TrueColor visual (an ARGB window needs one; with Composite an X server offers it)."""
    from Xlib import X

    for depth in screen.allowed_depths:
        if depth.depth == 32:
            for visual in depth.visuals:
                if visual.visual_class == X.TrueColor:
                    return visual
    return None


def _x11_pixel(screen, rgb) -> int:
    """*rgb*'s pixel value in the screen's default visual (TrueColor), from its masks."""
    masks = None
    for depth in screen.allowed_depths:
        for visual in depth.visuals:
            if visual.visual_id == screen.root_visual:
                masks = (visual.red_mask, visual.green_mask, visual.blue_mask)
    if masks is None:
        return (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]
    value = 0
    for channel, mask in zip(rgb, masks):
        shift = (mask & -mask).bit_length() - 1
        bits = bin(mask).count("1")
        value |= ((channel >> max(0, 8 - bits)) << shift) & mask
    return value


class _XRectangle(ctypes.Structure):
    _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short), ("width", ctypes.c_ushort), ("height", ctypes.c_ushort)]


def _xfixes_input_region(window_id: int, rects) -> dict:
    """The window's input region set through libXfixes (ctypes, a connection of its own): XFixesCreateRegion of
    *rects* and XFixesSetWindowShapeRegion(..., ShapeInput, ...) - what GTK and Qt do on X11."""
    x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
    xfixes = ctypes.CDLL(ctypes.util.find_library("Xfixes") or "libXfixes.so.3")
    x11.XOpenDisplay.restype = ctypes.c_void_p
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
    x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
    xfixes.XFixesQueryVersion.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]
    xfixes.XFixesQueryVersion.restype = ctypes.c_int
    xfixes.XFixesCreateRegion.argtypes = [ctypes.c_void_p, ctypes.POINTER(_XRectangle), ctypes.c_int]
    xfixes.XFixesCreateRegion.restype = ctypes.c_ulong
    xfixes.XFixesSetWindowShapeRegion.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int,
                                                  ctypes.c_int, ctypes.c_ulong]
    xfixes.XFixesDestroyRegion.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    dpy = x11.XOpenDisplay(None)
    if not dpy:
        raise RuntimeError("XOpenDisplay gave NULL")
    try:
        major, minor = ctypes.c_int(), ctypes.c_int()
        if not xfixes.XFixesQueryVersion(dpy, ctypes.byref(major), ctypes.byref(minor)):
            raise RuntimeError("the X server has no XFIXES")
        array = (_XRectangle * max(1, len(rects)))(*[_XRectangle(*r) for r in rects])
        region = xfixes.XFixesCreateRegion(dpy, array, len(rects))
        xfixes.XFixesSetWindowShapeRegion(dpy, window_id, 2, 0, 0, region)  # 2: ShapeInput
        xfixes.XFixesDestroyRegion(dpy, region)
        x11.XSync(dpy, 0)
    finally:
        x11.XCloseDisplay(dpy)
    return {"xfixes_version": f"{major.value}.{minor.value}"}


def _x11_input_shape(d, win, mode: str, method: str) -> dict:
    """The window's input region on X11. Unlike a layered window on Windows, a window on X11 takes the clicks over
    all of it, its transparent pixels included: only its input shape (Shape 1.1's ShapeInput kind) lets them through."""
    if mode == "none":
        return {"mode": "none: the whole window takes clicks"}
    rects = [] if mode == "empty" else [PLATE_BOX]
    if method == "xfixes":
        return {"mode": mode, "method": "XFixesSetWindowShapeRegion, ShapeInput (libXfixes via ctypes)",
                **_xfixes_input_region(win.id, rects)}
    version = _x11_shape_rects(d, win, "Input", rects)
    return {"mode": mode, "method": "XShapeCombineRectangles, ShapeInput (python-xlib)", "shape_version": version}


def _x11_shape_rects(d, win, kind: str, rects) -> str:
    """XShapeCombineRectangles(ShapeSet) of *kind* ("Bounding" or "Input") to *rects* on *win*, its error caught (the
    request takes no onerror in python-xlib: the display's error handler catches it meanwhile); the extension's
    version."""
    from Xlib import X, error as xerror
    from Xlib.ext import shape

    if not d.has_extension("SHAPE"):
        raise RuntimeError("the X server has no SHAPE extension")
    version = d.shape_query_version()
    catch = xerror.CatchError()
    d.set_error_handler(catch)
    try:
        win.shape_rectangles(getattr(getattr(shape, "SO", None), "Set", 0),
                             getattr(getattr(shape, "SK", None), kind, {"Bounding": 0, "Input": 2}[kind]),
                             X.Unsorted, 0, 0, rects)
        d.sync()
    finally:
        d.set_error_handler(None)
    if catch.get_error():
        raise RuntimeError(f"XShapeCombineRectangles(Shape{kind}): {catch.get_error()}")
    return f"{getattr(version, 'major_version', '?')}.{getattr(version, 'minor_version', '?')}"


def _x11_layer_loop(a, log, d, win, setup: dict, paint: Callable[[], None]) -> int:
    from Xlib import X

    _write_json(a.ready, {"pid": os.getpid(), "backend": a.backend, "window": win.id, "setup": setup})
    started = time.monotonic()
    while not _quit_wanted(a, started):
        while d.pending_events():
            event = d.next_event()
            if event.type == X.Expose and event.count == 0:
                paint()
            elif event.type == X.ButtonPress:
                log("button", num=event.detail, x=event.event_x, y=event.event_y, x_root=event.root_x,
                    y_root=event.root_y)
        select.select([d.fileno()], [], [], 0.05)
    win.destroy()
    d.close()
    return 0


def _layer_x11_argb(a, log) -> int:
    """An ARGB window (32-bit TrueColor visual, its own colormap), override-redirect (no frame, no focus, above the
    managed windows), drawn with XPutImage from a premultiplied ARGB picture - what UpdateLayeredWindow is on
    Windows. Per-pixel alpha takes a compositing manager; without one the clear part is black."""
    from Xlib import X, display as xdisplay

    d = xdisplay.Display()
    screen = d.screen()
    visual = _x11_argb_visual(screen)
    if visual is None:
        raise RuntimeError("the X server offers no 32-bit TrueColor visual (an ARGB window needs one)")
    colormap = screen.root.create_colormap(visual.visual_id, X.AllocNone)
    win = screen.root.create_window(a.x, a.y, WIDTH, HEIGHT, 0, 32, X.InputOutput, visual.visual_id,
                                    background_pixel=0, border_pixel=0, colormap=colormap, override_redirect=True,
                                    event_mask=X.ExposureMask | X.ButtonPressMask | X.StructureNotifyMask)
    win.set_wm_name(LAYER_TITLE)
    setup = {"visual": hex(visual.visual_id), "depth": 32, "override_redirect": True,
             "input": _x11_input_shape(d, win, a.input, a.input_method)}
    win.map()
    win.configure(stack_mode=X.Above)
    d.sync()
    lsb = d.display.info.image_byte_order == X.LSBFirst
    picture = layer_argb("BGRA" if lsb else "ARGB")
    gc = win.create_gc(foreground=0, background=0)
    font = d.open_font("fixed")
    text_gc = win.create_gc(foreground=0xFF000000, background=0xFF000000 | _rgb_int(PLATE), font=font)
    rows = max(1, 60000 // (WIDTH * 4))  # (requests well below the core protocol's limit)

    def paint() -> None:
        for y in range(0, HEIGHT, rows):
            n = min(rows, HEIGHT - y)
            win.put_image(gc, 0, y, WIDTH, n, X.ZPixmap, 32, 0, picture[y * WIDTH * 4:(y + n) * WIDTH * 4])
        win.draw_text(text_gc, PLATE_BOX[0] + 8, PLATE_BOX[1] + 18, LAYER_TEXT)
        d.flush()

    paint()
    d.sync()
    return _x11_layer_loop(a, log, d, win, setup, paint)


def _rgb_int(rgb) -> int:
    return (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]


def _layer_x11_shape(a, log) -> int:
    """A window of the default visual whose bounding shape is the plate alone (the Shape extension): what is outside
    the plate is no part of the window, on any X server, with or without a compositor - but there is no partial alpha
    (no soft edge) and the band is left out."""
    from Xlib import X, display as xdisplay

    d = xdisplay.Display()
    screen = d.screen()
    plate = _x11_pixel(screen, PLATE)
    black = _x11_pixel(screen, (0, 0, 0))
    win = screen.root.create_window(a.x, a.y, WIDTH, HEIGHT, 0, screen.root_depth, X.InputOutput, X.CopyFromParent,
                                    background_pixel=plate, border_pixel=0, override_redirect=True,
                                    event_mask=X.ExposureMask | X.ButtonPressMask | X.StructureNotifyMask)
    win.set_wm_name(LAYER_TITLE)
    version = _x11_shape_rects(d, win, "Bounding", [PLATE_BOX])
    setup = {"depth": screen.root_depth, "override_redirect": True, "bounding": "the plate alone",
             "shape_version": version,
             "input": (_x11_input_shape(d, win, a.input, a.input_method) if a.input != "none"
                       else {"mode": "the bounding shape: the plate alone"})}
    win.map()
    win.configure(stack_mode=X.Above)
    font = d.open_font("fixed")
    text_gc = win.create_gc(foreground=black, background=plate, font=font)

    def paint() -> None:
        win.draw_text(text_gc, PLATE_BOX[0] + 8, PLATE_BOX[1] + 18, LAYER_TEXT)
        d.flush()

    d.sync()
    paint()
    return _x11_layer_loop(a, log, d, win, setup, paint)


def _layer_tk_x11(a, log) -> int:
    """Tk on X11: "tk-alpha" an override-redirect root window with -topmost and -alpha (the property
    _NET_WM_WINDOW_OPACITY: one alpha for the whole window, which the compositor applies); "tk-argb-visual" a toplevel
    asked for a 32-bit TrueColor visual (Tk writes no alpha bits: what shows is the finding). The input region is set
    on Tk's wrapper window with python-xlib, as a port that keeps Tk would."""
    import tkinter as tk

    root = tk.Tk()
    setup: dict[str, Any] = {}
    if a.backend == "tk-argb-visual":
        root.withdraw()
        win = tk.Toplevel(root, visual="truecolor 32", colormap="new", background="black")
    else:
        win = root
    win.overrideredirect(True)
    win.geometry(f"{WIDTH}x{HEIGHT}+{a.x}+{a.y}")
    for name, value in (("-topmost", True),) + ((("-alpha", a.alpha),) if a.backend == "tk-alpha" else ()):
        try:
            win.attributes(name, value)
            setup[name] = str(win.attributes(name))
        except tk.TclError as e:
            setup[name] = f"TclError: {e}"
    canvas = tk.Canvas(win, width=WIDTH, height=HEIGHT, highlightthickness=0, borderwidth=0, background="black")
    canvas.pack()
    px, py, pw, ph = PLATE_BOX
    canvas.create_rectangle(px, py, px + pw, py + ph, fill=_hex(PLATE), outline="")
    canvas.create_text(px + 8, py + 14, anchor="w", text=LAYER_TEXT, fill="#000000", font=("Courier", 11, "bold"))
    canvas.bind("<ButtonPress>", lambda e: log("button", num=e.num, x=e.x, y=e.y, x_root=e.x_root, y_root=e.y_root))
    win.update()
    frame_id = int(str(win.wm_frame()), 0)
    setup.update({"window": frame_id, "visual": str(win.winfo_visual()), "depth": win.winfo_depth()})
    if a.input != "none":
        from Xlib import display as xdisplay

        d = xdisplay.Display()
        setup["input"] = _x11_input_shape(d, d.create_resource_object("window", frame_id), a.input, a.input_method)
    _write_json(a.ready, {"pid": os.getpid(), "backend": a.backend, "window": frame_id, "setup": setup})
    started = time.monotonic()

    def poll() -> None:
        if _quit_wanted(a, started):
            root.destroy()
            return
        root.after(150, poll)

    root.after(150, poll)
    root.mainloop()
    return 0


def _layer_gtk(a, log) -> int:
    """Wayland's layer-shell (wlr-layer-shell, offered by wlroots compositors and KDE, not by GNOME) through GTK 3
    and gtk-layer-shell: a surface on the overlay layer, anchored to the output's top-left with margins that put it
    over the stand-in, taking no keyboard, an RGBA visual drawn with cairo, and its input region (wl_surface's) set
    with gtk_widget_input_shape_combine_region."""
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    import cairo
    from gi.repository import Gdk, GLib, Gtk, GtkLayerShell

    win = Gtk.Window(title=LAYER_TITLE)
    supported = getattr(GtkLayerShell, "is_supported", lambda: None)()
    if supported is False:
        raise RuntimeError("gtk-layer-shell: the compositor offers no zwlr_layer_shell_v1 (or GDK is not on Wayland)")
    GtkLayerShell.init_for_window(win)
    GtkLayerShell.set_layer(win, GtkLayerShell.Layer.OVERLAY)
    GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.TOP, True)
    GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.LEFT, True)
    GtkLayerShell.set_margin(win, GtkLayerShell.Edge.TOP, a.y)
    GtkLayerShell.set_margin(win, GtkLayerShell.Edge.LEFT, a.x)
    GtkLayerShell.set_exclusive_zone(win, -1)
    setup: dict[str, Any] = {"layer": "overlay", "is_supported": supported,
                             "gdk_backend": os.environ.get("GDK_BACKEND")}
    if hasattr(GtkLayerShell, "set_keyboard_mode"):
        GtkLayerShell.set_keyboard_mode(win, GtkLayerShell.KeyboardMode.NONE)
        setup["keyboard"] = "none"
    else:
        GtkLayerShell.set_keyboard_interactivity(win, False)
        setup["keyboard"] = "no interactivity"
    visual = win.get_screen().get_rgba_visual()
    setup["rgba_visual"] = visual is not None
    if visual is not None:
        win.set_visual(visual)
    win.set_app_paintable(True)
    win.set_size_request(WIDTH, HEIGHT)
    win.set_default_size(WIDTH, HEIGHT)

    def draw(_widget, cr) -> bool:
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.set_source_rgb(*(c / 255 for c in PLATE))
        cr.rectangle(*PLATE_BOX)
        cr.fill()
        cr.set_source_rgba(0, 0, 0, SHADE_ALPHA / 255)
        cr.rectangle(*SHADE_BOX)
        cr.fill()
        cr.set_source_rgb(0, 0, 0)
        cr.select_font_face("monospace")
        cr.set_font_size(13)
        cr.move_to(PLATE_BOX[0] + 8, PLATE_BOX[1] + 20)
        cr.show_text(LAYER_TEXT)
        return False

    def shape_input() -> None:
        if a.input == "none":
            setup["input"] = {"mode": "none: the whole surface takes clicks"}
            return
        region = cairo.Region() if a.input == "empty" else cairo.Region(cairo.RectangleInt(*PLATE_BOX))
        win.input_shape_combine_region(region)
        setup["input"] = {"mode": a.input, "method": "gtk_widget_input_shape_combine_region (wl_surface input region)"}

    win.connect("draw", draw)
    win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    win.connect("button-press-event", lambda _w, e: log("button", num=e.button, x=e.x, y=e.y) or False)
    win.show_all()
    shape_input()
    started = time.monotonic()

    def announce() -> bool:
        _write_json(a.ready, {"pid": os.getpid(), "backend": a.backend, "window": None, "setup": setup})
        return False

    def poll() -> bool:
        if _quit_wanted(a, started):
            Gtk.main_quit()
            return False
        return True

    GLib.timeout_add(600, announce)
    GLib.timeout_add(150, poll)
    Gtk.main()
    return 0


def _ns_status_level() -> int:
    import AppKit

    return int(getattr(AppKit, "NSStatusWindowLevel", 25))


def _cocoa_click_through() -> list[dict]:
    """Every visible window of this process (Tk's) made a layer through AppKit (pyobjc): ignoresMouseEvents (every
    click goes to the window below), the status level (above the floating windows Tk's -topmost gives), not opaque,
    no shadow."""
    import AppKit

    level = _ns_status_level()
    out = []
    for window in AppKit.NSApplication.sharedApplication().windows():
        if not window.isVisible():
            continue
        window.setIgnoresMouseEvents_(True)
        window.setLevel_(level)
        window.setOpaque_(False)
        window.setHasShadow_(False)
        out.append({"number": int(window.windowNumber()), "level": int(window.level()),
                    "ignores_mouse_events": bool(window.ignoresMouseEvents()), "opaque": bool(window.isOpaque()),
                    "sharing_type": int(window.sharingType())})
    return out


def _layer_tk_macos(a, log) -> int:
    """Tk on macOS (aqua): an overrideredirect window, -topmost, -transparent with the colour systemTransparent (Tk's
    own per-window transparency), the plate drawn on a transparent canvas; then its NSWindow made click-through and
    lifted to the status level with pyobjc - what a port that keeps Tk would do. No partial alpha in Tk: no band."""
    import tkinter as tk

    root = tk.Tk()
    root.overrideredirect(True)
    root.geometry(f"{WIDTH}x{HEIGHT}+{a.x}+{a.y}")
    setup: dict[str, Any] = {}
    for name in ("-topmost", "-transparent"):
        try:
            root.attributes(name, True)
            setup[name] = str(root.attributes(name))
        except tk.TclError as e:
            setup[name] = f"TclError: {e}"
    background = "systemTransparent"
    try:
        root.configure(background=background)
    except tk.TclError as e:
        setup["systemTransparent"] = f"TclError: {e}"
        background = "black"
    canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, highlightthickness=0, borderwidth=0, background=background)
    canvas.pack()
    px, py, pw, ph = PLATE_BOX
    canvas.create_rectangle(px, py, px + pw, py + ph, fill=_hex(PLATE), outline="")
    canvas.create_text(px + 8, py + 14, anchor="w", text=LAYER_TEXT, fill="#000000", font=("Courier", 11, "bold"))
    root.update()
    setup["tk_patchlevel"] = str(root.tk.globalgetvar("tk_patchLevel"))
    setup["windows"] = _cocoa_click_through()
    root.update()
    numbers = [w["number"] for w in setup["windows"]]
    _write_json(a.ready, {"pid": os.getpid(), "backend": a.backend, "window": numbers[0] if numbers else None,
                          "windows": numbers, "setup": setup})
    started = time.monotonic()

    def poll() -> None:
        if _quit_wanted(a, started):
            root.destroy()
            return
        root.after(150, poll)

    root.after(150, poll)
    root.mainloop()
    return 0


def _layer_cocoa(a, log) -> int:
    """A Cocoa window through pyobjc: borderless, not opaque, clear background, at the status level, on every space,
    ignoring the mouse; the plate and the band as layer-backed views (the band black at half alpha), the text a
    label. Its frame is in Cocoa's coordinates (origin at the bottom-left of the first screen)."""
    import AppKit
    import Foundation
    import Quartz

    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(getattr(AppKit, "NSApplicationActivationPolicyAccessory", 1))
    app.finishLaunching()
    top = AppKit.NSScreen.screens()[0].frame().size.height
    rect = Foundation.NSMakeRect(a.x, top - a.y - HEIGHT, WIDTH, HEIGHT)
    win = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        rect, getattr(AppKit, "NSWindowStyleMaskBorderless", 0), getattr(AppKit, "NSBackingStoreBuffered", 2), False)
    win.setOpaque_(False)
    win.setBackgroundColor_(AppKit.NSColor.clearColor())
    win.setHasShadow_(False)
    win.setLevel_(_ns_status_level())
    win.setIgnoresMouseEvents_(True)
    win.setCollectionBehavior_((1 << 0) | (1 << 4) | (1 << 6) | (1 << 8))  # all spaces, stationary, no cycling, aux
    view = win.contentView()
    view.setWantsLayer_(True)

    def box(x, y, w, h, rgba):
        sub = AppKit.NSView.alloc().initWithFrame_(Foundation.NSMakeRect(x, HEIGHT - y - h, w, h))
        sub.setWantsLayer_(True)
        sub.layer().setBackgroundColor_(Quartz.CGColorCreateGenericRGB(*rgba))
        view.addSubview_(sub)
        return sub

    plate = box(*PLATE_BOX, (PLATE[0] / 255, PLATE[1] / 255, PLATE[2] / 255, 1.0))
    box(*SHADE_BOX, (0.0, 0.0, 0.0, SHADE_ALPHA / 255))
    label = AppKit.NSTextField.labelWithString_(LAYER_TEXT)
    label.setTextColor_(AppKit.NSColor.blackColor())
    label.setFrameOrigin_(Foundation.NSMakePoint(8, PLATE_BOX[3] - 26))
    plate.addSubview_(label)
    win.orderFrontRegardless()
    loop = Foundation.NSRunLoop.currentRunLoop()
    for _ in range(4):
        loop.runUntilDate_(Foundation.NSDate.dateWithTimeIntervalSinceNow_(0.1))
    setup = {"number": int(win.windowNumber()), "level": int(win.level()), "opaque": bool(win.isOpaque()),
             "ignores_mouse_events": bool(win.ignoresMouseEvents()), "sharing_type": int(win.sharingType()),
             "visible": bool(win.isVisible())}
    _write_json(a.ready, {"pid": os.getpid(), "backend": a.backend, "window": setup["number"],
                          "windows": [setup["number"]], "setup": setup})
    started = time.monotonic()
    while not _quit_wanted(a, started):
        loop.runUntilDate_(Foundation.NSDate.dateWithTimeIntervalSinceNow_(0.1))
    win.orderOut_(None)
    return 0


# ------------------------------------------------------------------------------------------------- the probe's state


class Ctx:
    """What the techniques of one run share: the stand-in, the X display (X11, or XWayland's), how the screen is
    captured to look at a layer (the first capture of a screen region that gave the stand-in's own pixels), how a
    click and a key are sent (only on the probe's own display), and what the earlier techniques found."""

    def __init__(self, report: Report):
        self.report = report
        self.standin: Child | None = None
        self.box_override: tuple[int, int, int, int] | None = None
        self.d = None
        self.x11_client: int | None = None
        self.grab: Callable[[float, float], Frame] | None = None
        self.grab_name: str | None = None
        self.click: Callable[[float, float], None] | None = None
        self.click_name = ""
        self.click_why = "no way to click on this runner"
        self.tap_key: Callable[[], None] | None = None
        self.key_why = "no way to type on this runner"
        self.focus: Callable[[], dict] | None = None
        self.keys_reach_standin: bool | None = None
        self.globals: dict[str, int] = {}
        self.portal: dict[str, int | None] | None = None
        self.mac_window: dict | None = None
        self.mac_scale = 1.0
        self.sck_worked = False
        # On XWayland the keys come from wtype's virtual keyboard, which brings a keymap of its own: KEY's keycode
        # there is not the one the X keymap gave at the start, so the grab takes any key (X's AnyKey) instead.
        self.any_key = False

    def box(self) -> tuple[int, int, int, int]:
        """The stand-in's content on the screen: left, top, width, height (points on macOS)."""
        if self.box_override:
            return self.box_override
        info = self.standin.ready() if self.standin else None
        if not info or "content" not in info:
            raise Skip("the stand-in did not say where it is")
        return tuple(int(v) for v in info["content"])

    def set_grab(self, name: str, fn: Callable[[float, float], Frame]) -> None:
        if self.grab is None:
            self.grab, self.grab_name = fn, name


def private_x_display() -> str | None:
    """None when this probe may send XTEST input here, else why not: on GitHub's runners only, on the display the
    workflow named as the private Xvfb it started (PORT_PROBE_PRIVATE_DISPLAY, PORT_PROBE_PRIVATE_X_PID), and only when
    that process is an Xvfb. That display is a virtual screen of the job's own that no person sees; the rule that
    tools send no input concerns a person's real desktop."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return "not on GitHub's runners"
    pid, private = os.environ.get("PORT_PROBE_PRIVATE_X_PID"), os.environ.get("PORT_PROBE_PRIVATE_DISPLAY")
    if not pid or not private:
        return "the workflow named no private X server"
    if os.environ.get("DISPLAY") != private:
        return f"DISPLAY is {os.environ.get('DISPLAY')!r}, not the private {private!r}"
    try:
        command = Path(f"/proc/{int(pid)}/comm").read_text().strip()
    except (OSError, ValueError) as e:
        return f"no process {pid} ({type(e).__name__})"
    return None if command == "Xvfb" else f"process {pid} is {command!r}, not Xvfb"


def private_sway() -> str | None:
    """None when this probe may type and click through Wayland's virtual keyboard and pointer here, else why not: on
    GitHub's runners only, in the sway the workflow started (PORT_PROBE_PRIVATE_SWAY_PID) with the headless backend -
    a compositor with no screen and no input device of a person's."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return "not on GitHub's runners"
    pid = os.environ.get("PORT_PROBE_PRIVATE_SWAY_PID")
    if not pid:
        return "the workflow named no private sway"
    try:
        command = Path(f"/proc/{int(pid)}/comm").read_text().strip()
        environ = Path(f"/proc/{int(pid)}/environ").read_bytes()
    except (OSError, ValueError) as e:
        return f"no process {pid} ({type(e).__name__})"
    if command != "sway":
        return f"process {pid} is {command!r}, not sway"
    return None if b"WLR_BACKENDS=headless" in environ.split(b"\0") else "that sway does not run headless"


# ------------------------------------------------------------------------------------------------------ environment


def _dist_version(name: str) -> str | None:
    try:
        from importlib.metadata import PackageNotFoundError, version
    except ImportError:
        return None
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def env_common() -> dict:
    """The runner and the Python the probe runs in."""
    facts: dict[str, Any] = {
        "result": "recorded", "platform": sys.platform, "os": platform.platform(), "machine": platform.machine(),
        "python": sys.version.split()[0], "python_build": sys.version, "executable": sys.executable,
        "venv": sys.prefix != sys.base_prefix, "base_prefix": sys.base_prefix,
        "runner_image": f"{os.environ.get('ImageOS', '?')} {os.environ.get('ImageVersion', '?')}",
        "runner_arch": os.environ.get("RUNNER_ARCH"), "cpus": os.cpu_count(),
        "session": {name: os.environ.get(name) for name in (
            "XDG_SESSION_TYPE", "XDG_CURRENT_DESKTOP", "WAYLAND_DISPLAY", "DISPLAY", "XDG_RUNTIME_DIR",
            "DBUS_SESSION_BUS_ADDRESS")},
        "packages": {name: _dist_version(name) for name in (
            "python-xlib", "mss", "pyobjc-core", "pyobjc-framework-Quartz", "PyGObject", "pycairo")},
        "input_sent_only_to_private_display": {"x11": private_x_display() or "allowed here",
                                               "sway": private_sway() or "allowed here"},
    }
    pretty = platform.platform()
    if sys.platform.startswith("linux"):
        try:
            release = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', Path("/etc/os-release").read_text(), re.M))
            pretty = release.get("PRETTY_NAME", pretty)
            facts["os_release"] = {k: release.get(k) for k in ("PRETTY_NAME", "VERSION_ID", "VERSION_CODENAME")}
        except OSError as e:
            facts["os_release"] = f"{type(e).__name__}: {e}"
        facts["gpu"] = _linux_gpu()
    try:
        import tkinter

        facts["tk"] = {"TkVersion": tkinter.TkVersion, "TclVersion": tkinter.TclVersion}
    except ImportError as e:
        facts["tk"] = f"{type(e).__name__}: {e}"
    tk_said = facts["tk"]["TkVersion"] if isinstance(facts["tk"], dict) else "none"
    facts["finding"] = (f"{pretty}, Python {facts['python']}, Tk {tk_said}, XDG_SESSION_TYPE "
                        f"{facts['session']['XDG_SESSION_TYPE'] or 'not set'}")
    return facts


def _linux_gpu() -> dict:
    out: dict[str, Any] = {}
    try:
        lines = run_cmd(["lspci"], timeout=10).stdout.splitlines()
        out["lspci"] = [line for line in lines if re.search(r"vga|3d|display", line, re.I)]
    except Exception as e:  # (a fact missing is a fact)
        out["lspci"] = f"{type(e).__name__}: {e}"
    dri = Path("/dev/dri")
    out["dev_dri"] = sorted(p.name for p in dri.iterdir()) if dri.is_dir() else []
    out["nvidia_smi"] = shutil.which("nvidia-smi")
    return out


def proc_ancestry() -> dict:
    """The probe's process and its parents up to the first (on macOS the start of TCC's "responsible process")."""
    chain, pid = [], os.getpid()
    for _ in range(14):
        line = run_cmd(["ps", "-o", "ppid=,comm=", "-p", str(pid)], timeout=5).stdout.strip()
        if not line:
            break
        parent, _, command = line.partition(" ")
        chain.append({"pid": pid, "command": command.strip()})
        pid = int(parent)
        if pid <= 1:
            break
    return {"result": "recorded", "chain": chain,
            "finding": " <- ".join(os.path.basename(c["command"]) for c in chain)}


# ------------------------------------------------------------------------------------------- the stand-in, started


def start_standin(report: Report, ctx: Ctx, pythons: list[str], topmost: bool = False,
                  env: dict | None = None) -> Child | None:
    """The stand-in, with the first Python of *pythons* whose Tk shows it (a technique each)."""
    for n, python in enumerate(pythons):
        record = attempt(report, "standin", f"Tk window in a process of its own ({python})", _standin_try, report,
                         ctx, python, n, topmost, env)
        if record["result"] == "worked":
            return ctx.standin
    return None


def _standin_try(report: Report, ctx: Ctx, python: str, n: int, topmost: bool, env: dict | None) -> dict:
    if not python or not os.path.exists(python):
        raise Unavailable(f"no {python}")
    argv = ["standin", "--x", str(STANDIN_AT[0]), "--y", str(STANDIN_AT[1]), "--seconds", "900"]
    child = Child(report, f"standin-{n}", argv + (["--topmost"] if topmost else []), env=env, python=python)
    try:
        info = child.wait_ready(30)
    except Exception:
        child.stop()
        raise
    ctx.standin = child
    out = {k: info.get(k) for k in ("pid", "python", "tcl_patchlevel", "tk_patchlevel", "windowingsystem",
                                    "tk_scaling", "dpi", "screen", "depth", "visual", "content", "asked", "mapped",
                                    "viewable", "focus", "frame", "toplevel_id")}
    out["finding"] = (f"Tk {info.get('tk_patchlevel')} ({info.get('windowingsystem')}), content at "
                      f"{info.get('content')}, viewable {info.get('viewable')}")
    if not info.get("viewable"):
        out.update(result="failed", error="Tk made the window, but it never became viewable")
    return out


def capture_check(ctx: Ctx, grabber: Callable[[Ctx], Frame], label: str,
                  region: Callable[[float, float], Frame] | None = None, under_layer: bool = False) -> dict:
    """One capture technique: *grabber* gives a Frame holding the stand-in's content; judged against the known colours
    and, where it is its own pixels, kept as a picture. *region* is the same technique for any place of the screen,
    taken to look at the layers when it is the first that worked. *under_layer*: taken while the probe's layer lies
    over the stand-in - it "worked" when the picture is the window's own, without the layer."""
    left, top, _w, _h = ctx.box()
    frame = grabber(ctx)
    judged = judge_standin(frame, left, top)
    detail: dict[str, Any] = {"look": judged}
    if under_layer:
        layer = judge_layer(frame, left, top)
        detail["layer_in_picture"] = layer["plate"]["shown"]
        if judged["verdict"] == REAL:
            detail["finding"] = "the window's own pixels, without the layer over it (as Windows.Graphics.Capture)"
        elif layer["plate"]["shown"]:
            detail.update(result="failed", error="the picture holds the layer too: the screen, not the window alone")
        else:
            detail.update(result="failed", error=judged["words"])
        return detail
    detail["picture"] = keep_picture(ctx.report, frame, left, top, label, judged)
    if judged["verdict"] == REAL:
        detail["finding"] = f"{judged['words']} ({judged['cells_matching']} of {judged['of']} cells)"
        if region is not None:
            ctx.set_grab(label, region)
    else:
        detail.update(result="failed", error=f"{judged['words']} ({judged['cells_matching']} of {judged['of']} "
                                             f"cells matching)")
    return detail


def keep_picture(report: Report, frame: Frame, left: float, top: float, label: str, judged: dict) -> str | None:
    """A PNG of the stand-in's rectangle in <out>/pictures, but only when the judge found the probe's own colours there
    (8 cells or more): never the runner's desktop, never a picture the probe did not draw."""
    ours = judged.get("cells_matching", judged.get("clear_cells_matching", 0))
    if ours < 8:
        return None
    width, height, rgb = frame.crop(left, top, WIDTH, HEIGHT)
    name = f"{report.job}-{_slug(label)}.png"
    folder = report.out / "pictures"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(png_bytes(width, height, rgb))
    report.picture(name, label)
    return f"pictures/{name}"


def expected_clicks(backend: str, mode: str) -> dict[str, str]:
    """Who should get a click on a clear point and on the plate, for a layer's input region."""
    plate = "layer" if mode in ("plate", "none") else "stand-in"
    clear = "stand-in" if mode in ("empty", "plate") or backend == "x11-shape" else "layer"
    return {"clear": clear, "plate": plate}


def click_checks(ctx: Ctx, child: Child, left: float, top: float, expected: dict[str, str]) -> dict:
    out: dict[str, Any] = {"how": ctx.click_name}
    good = True
    for label, (px, py) in (("clear", CLEAR_CLICK), ("plate", PLATE_CLICK)):
        since = time.time()
        ctx.click(left + px, top + py)
        time.sleep(0.5)
        standin = [e for e in ctx.standin.events(since) if e.get("kind") == "button" and e.get("num") == 1]
        layer = [e for e in child.events(since) if e.get("kind") == "button"]
        went = "both" if standin and layer else "stand-in" if standin else "layer" if layer else "nobody"
        out[label] = {"at": [left + px, top + py], "went_to": went, "expected": expected[label]}
        good = good and went == expected[label]
    out["as_expected"] = good
    out["summary"] = ", ".join(f"{k} point -> {out[k]['went_to']} (expected {out[k]['expected']})"
                               for k in ("clear", "plate"))
    return out


def run_layer(ctx: Ctx, backend: str, mode: str, method: str, env: dict | None = None, python: str | None = None,
              while_shown: Callable[[float, float, Child, dict], Any] | None = None) -> dict:
    """One layer technique: the layer started over the stand-in's content, looked at with the screen capture that
    worked (`Ctx.grab`), clicked at where clicks may be sent, and *while_shown* run before it goes."""
    left, top, _w, _h = ctx.box()
    argv = ["overlay", "--backend", backend, "--x", str(left), "--y", str(top), "--input", mode, "--input-method",
            method, "--seconds", "120"]
    child = Child(ctx.report, f"layer-{backend}-{mode}-{method}", argv, env=env, python=python)
    try:
        info = child.wait_ready(25)
        detail: dict[str, Any] = {"setup": info.get("setup"), "window": info.get("window")}
        time.sleep(0.6)  # (the compositor's next frame)
        problems = []
        if ctx.grab is None:
            detail["look"] = "no capture of the screen worked on this runner to look at the layer"
        else:
            look: dict[str, Any] = {}
            frame = None
            for n in range(5):
                frame = ctx.grab(left, top)
                look = judge_layer(frame, left, top)
                look["looks"] = n + 1
                if look["verdict"] == SEE_THROUGH:
                    break
                time.sleep(0.4)
            look["seen_with"] = ctx.grab_name
            detail["look"] = look
            detail["picture"] = keep_picture(ctx.report, frame, left, top, f"layer {backend} {mode} {method}", look)
            if look["verdict"] != SEE_THROUGH:
                problems.append(f"seen: {look['words']}")
        if ctx.click is not None:
            clicks = click_checks(ctx, child, left, top, expected_clicks(backend, mode))
            detail["clicks"] = clicks
            if not clicks["as_expected"]:
                problems.append(f"clicks: {clicks['summary']}")
        else:
            detail["clicks"] = f"not tried: {ctx.click_why}"
        if while_shown is not None:
            try:
                detail["while_shown"] = while_shown(left, top, child, info)
            except Exception as e:  # (what was looked at meanwhile is a finding of its own, not the layer's)
                detail["while_shown"] = f"{type(e).__name__}: {e}"
        if problems:
            detail.update(result="failed", error="; ".join(problems))
        elif ctx.grab is None:
            detail.update(result="inconclusive", error="the layer was made, but nothing here could look at it")
        else:
            seen = detail["look"]
            detail["finding"] = (f"{seen['words']}; band {seen['band']['seen_as']}"
                                 + (f"; {detail['clicks']['summary']}" if isinstance(detail["clicks"], dict) else ""))
        return detail
    finally:
        child.stop()
        time.sleep(0.3)


def control_click(ctx: Ctx) -> dict:
    """A click on a clear point of the stand-in with no layer: that the way of clicking reaches it at all."""
    if ctx.click is None:
        raise Skip(ctx.click_why)
    left, top, _w, _h = ctx.box()
    x, y = left + CLEAR_CLICK[0], top + CLEAR_CLICK[1]
    since = time.time()
    ctx.click(x, y)
    time.sleep(0.5)
    got = [e for e in ctx.standin.events(since) if e.get("kind") == "button"]
    if not got:
        return {"result": "failed", "error": f"the stand-in got no click at {x},{y}", "how": ctx.click_name}
    seen = [got[0].get("x_root"), got[0].get("y_root")]
    return {"how": ctx.click_name, "clicked": [x, y], "standin_saw": seen,
            "finding": f"the stand-in got it at {seen} (sent to {[x, y]})"}


# ------------------------------------------------------------------------------------------------------------ X11


def _x11_text(d, window, name: str) -> str | None:
    from Xlib import X

    prop = window.get_full_property(d.intern_atom(name), X.AnyPropertyType)
    if prop is None:
        return None
    value = prop.value
    return value.decode("utf-8", "replace") if isinstance(value, (bytes, bytearray)) else str(value)


def _x11_frame(d, image, width: int, height: int, origin, source: str) -> Frame:
    from Xlib import X

    depth = image.depth
    bpp = next((f.bits_per_pixel for f in d.display.info.pixmap_formats if f.depth == depth), None)
    if bpp != 32:
        raise RuntimeError(f"the picture has {bpp} bits a pixel at depth {depth}: only 32 is read here")
    data = image.data
    if isinstance(data, str):
        data = data.encode("latin-1")
    order = "BGRA" if d.display.info.image_byte_order == X.LSBFirst else "ARGB"
    return Frame(width, height, data, len(data) // height, order, origin, 1.0, source)


def x11_env(ctx: Ctx) -> dict:
    """The X server and what runs on it: vendor and release, extensions, screen, a 32-bit visual, the window manager
    (EWMH's _NET_SUPPORTING_WM_CHECK) and the compositing manager (the owner of _NET_WM_CM_S0)."""
    from Xlib import X

    d = ctx.d
    info = d.display.info
    screen = d.screen()
    root = screen.root
    facts: dict[str, Any] = {
        "result": "recorded", "display": os.environ.get("DISPLAY"), "vendor": getattr(info, "vendor", None),
        "release": getattr(info, "release_number", None),
        "extensions": sorted(e.decode() if isinstance(e, bytes) else str(e) for e in d.list_extensions()),
        "screen_px": [screen.width_in_pixels, screen.height_in_pixels],
        "screen_mm": [screen.width_in_mms, screen.height_in_mms], "root_depth": screen.root_depth,
        "argb_visual": _x11_argb_visual(screen) is not None,
        "image_byte_order": "LSBFirst" if info.image_byte_order == X.LSBFirst else "MSBFirst",
    }
    check = root.get_full_property(d.intern_atom("_NET_SUPPORTING_WM_CHECK"), X.AnyPropertyType)
    if check is not None and len(check.value):
        facts["window_manager"] = _x11_text(d, d.create_resource_object("window", int(check.value[0])),
                                            "_NET_WM_NAME")
    owner = d.get_selection_owner(d.intern_atom("_NET_WM_CM_S0"))
    owner_id = getattr(owner, "id", owner) or 0
    facts["compositing_manager"] = hex(owner_id) if owner_id else None
    resources = _x11_text(d, root, "RESOURCE_MANAGER") or ""
    dpi = re.search(r"^Xft\.dpi:\s*(\S+)", resources, re.M)
    facts["xft_dpi"] = dpi.group(1) if dpi else None
    try:
        facts["xrandr"] = run_cmd(["xrandr", "--query"], timeout=10).stdout.splitlines()[:6]
    except Exception as e:  # (a fact missing is a fact)
        facts["xrandr"] = f"{type(e).__name__}: {e}"
    facts["finding"] = (f"{facts['vendor']} {facts['release']}, {facts['screen_px'][0]} x {facts['screen_px'][1]} "
                        f"depth {facts['root_depth']}, window manager {facts.get('window_manager')}, compositing "
                        f"{'on' if owner_id else 'off'}, 32-bit visual {'yes' if facts['argb_visual'] else 'no'}")
    return facts


def x11_find_ewmh(ctx: Ctx) -> dict:
    """The window manager's list of the managed windows (_NET_CLIENT_LIST), each by its _NET_WM_NAME, and the one
    found translated to the root's coordinates (XTranslateCoordinates)."""
    from Xlib import X

    d = ctx.d
    root = d.screen().root
    prop = root.get_full_property(d.intern_atom("_NET_CLIENT_LIST"), X.AnyPropertyType)
    if prop is None:
        return {"result": "failed", "error": "no _NET_CLIENT_LIST on the root (no EWMH window manager?)"}
    ids = [int(v) for v in prop.value]
    for wid in ids:
        window = d.create_resource_object("window", wid)
        title = _x11_text(d, window, "_NET_WM_NAME") or window.get_wm_name()
        if title == STANDIN_TITLE:
            break
    else:
        return {"result": "failed", "error": f"none of the {len(ids)} windows listed is the stand-in's"}
    geometry = window.get_geometry()
    at = root.translate_coords(window, 0, 0)
    pid = window.get_full_property(d.intern_atom("_NET_WM_PID"), X.AnyPropertyType)
    ctx.x11_client = wid
    rect = [at.x, at.y, geometry.width, geometry.height]
    own = list(ctx.box())
    agrees = abs(rect[0] - own[0]) <= 1 and abs(rect[1] - own[1]) <= 1
    out = {"windows_listed": len(ids), "window": hex(wid), "rect": rect, "standin_says": own, "agrees": agrees,
           "net_wm_pid": int(pid.value[0]) if pid is not None and len(pid.value) else None,
           "standin_pid": ctx.standin.proc.pid,
           "finding": f"found among {len(ids)} windows at {rect} (the stand-in says {own})"}
    if not agrees:
        out.update(result="failed", error=f"found, but at {rect[:2]} where the stand-in says {own[:2]}")
    return out


def x11_find_tree(ctx: Ctx) -> dict:
    """The window tree from the root down (XQueryTree), each window by WM_NAME: no window manager's help needed."""
    d = ctx.d
    root = d.screen().root
    queue, seen = [(root, 0)], 0
    while queue:
        window, depth = queue.pop(0)
        seen += 1
        if window.get_wm_name() == STANDIN_TITLE:
            at = root.translate_coords(window, 0, 0)
            geometry = window.get_geometry()
            rect = [at.x, at.y, geometry.width, geometry.height]
            return {"windows_looked_at": seen, "window": hex(window.id), "rect": rect, "standin_says": list(ctx.box()),
                    "finding": f"found at depth {depth} after {seen} windows, at {rect}"}
        if depth < 4:
            queue.extend((child, depth + 1) for child in window.query_tree().children)
    return {"result": "failed", "error": f"not found among {seen} windows"}


def x11_content_window(ctx: Ctx):
    """The X window of the stand-in's content: Tk's toplevel widget (`winfo id`), which the canvas fills."""
    info = ctx.standin.ready() or {}
    wid = info.get("toplevel_id")
    if not wid:
        raise Skip("the stand-in did not say its window")
    return ctx.d.create_resource_object("window", int(wid))


def x11_root_region(d, left: float, top: float) -> Frame:
    from Xlib import X

    image = d.screen().root.get_image(int(left), int(top), WIDTH, HEIGHT, X.ZPixmap, 0xFFFFFFFF)
    return _x11_frame(d, image, WIDTH, HEIGHT, (int(left), int(top)), "XGetImage of the root")


def x11_grab_root(ctx: Ctx) -> Frame:
    left, top, _w, _h = ctx.box()
    return x11_root_region(ctx.d, left, top)


def x11_grab_window(ctx: Ctx) -> Frame:
    from Xlib import X

    d = ctx.d
    window = x11_content_window(ctx)
    geometry = window.get_geometry()
    image = window.get_image(0, 0, geometry.width, geometry.height, X.ZPixmap, 0xFFFFFFFF)
    at = d.screen().root.translate_coords(window, 0, 0)
    return _x11_frame(d, image, geometry.width, geometry.height, (at.x, at.y), "XGetImage of the window")


def x11_grab_composite(ctx: Ctx) -> Frame:
    """The window redirected (automatic: the server goes on painting it) and its off-screen pixmap named and read
    (XCompositeNameWindowPixmap): its own pixels, whatever lies over it - the X11 way of capturing a window alone."""
    from Xlib import X, error as xerror
    from Xlib.ext import composite

    d = ctx.d
    if not d.has_extension("Composite"):
        raise Unavailable("the X server has no Composite extension")
    version = d.composite_query_version()
    window = x11_content_window(ctx)
    geometry = window.get_geometry()
    catch = xerror.CatchError()
    d.set_error_handler(catch)  # (an error of the redirection is caught here, whatever the request takes)
    try:
        window.composite_redirect_window(composite.RedirectAutomatic)
        d.sync()
    finally:
        d.set_error_handler(None)
    if catch.get_error():
        raise RuntimeError(f"CompositeRedirectWindow: {catch.get_error()}")
    try:
        pixmap = window.composite_name_window_pixmap()
        d.sync()
        image = pixmap.get_image(0, 0, geometry.width, geometry.height, X.ZPixmap, 0xFFFFFFFF)
        pixmap.free()
    finally:
        window.composite_unredirect_window(composite.RedirectAutomatic)
        d.sync()
    at = d.screen().root.translate_coords(window, 0, 0)
    return _x11_frame(d, image, geometry.width, geometry.height, (at.x, at.y),
                      f"XCompositeNameWindowPixmap (Composite {getattr(version, 'major_version', '?')}."
                      f"{getattr(version, 'minor_version', '?')})")


def mss_region(left: float, top: float) -> Frame:
    import mss

    factory = getattr(mss, "mss", None) or getattr(mss, "MSS")
    with factory() as sct:
        shot = sct.grab({"left": int(left), "top": int(top), "width": WIDTH, "height": HEIGHT})
        data, width, height = bytes(shot.bgra), shot.width, shot.height
    return Frame(width, height, data, width * 4, "BGRA", (int(left), int(top)), width / WIDTH,
                 f"mss {getattr(mss, '__version__', '?')}")


def mss_grab(ctx: Ctx) -> Frame:
    left, top, _w, _h = ctx.box()
    return mss_region(left, top)


def x11_click(d, x: float, y: float, button: int = 1) -> None:
    """A click through XTEST - on the private Xvfb alone (`private_x_display`)."""
    from Xlib import X

    reason = private_x_display()
    if reason:
        raise Skip(f"no input sent: {reason}")
    d.xtest_fake_input(X.MotionNotify, x=int(x), y=int(y))
    d.sync()
    time.sleep(0.05)
    d.xtest_fake_input(X.ButtonPress, button)
    d.sync()
    time.sleep(0.03)
    d.xtest_fake_input(X.ButtonRelease, button)
    d.sync()


def x11_keycode(d) -> int:
    from Xlib import XK

    code = d.keysym_to_keycode(XK.string_to_keysym(KEY))
    if not code:
        raise RuntimeError(f"no keycode for {KEY}")
    return code


def x11_tap(d) -> None:
    """A press and a release of KEY through XTEST - on the private Xvfb alone."""
    from Xlib import X

    reason = private_x_display()
    if reason:
        raise Skip(f"no input sent: {reason}")
    code = x11_keycode(d)
    d.xtest_fake_input(X.KeyPress, code)
    d.sync()
    time.sleep(0.02)
    d.xtest_fake_input(X.KeyRelease, code)
    d.sync()


def x11_focus(ctx: Ctx) -> dict:
    """The stand-in made the focused window: EWMH's _NET_ACTIVE_WINDOW asked of the window manager, then
    XSetInputFocus (on the private display; TASlation itself only gives the foreground back to the viewer)."""
    from Xlib import X
    from Xlib.protocol import event

    d = ctx.d
    root = d.screen().root
    wid = ctx.x11_client or (ctx.standin.ready() or {}).get("toplevel_id")
    if not wid:
        raise Skip("the stand-in's window is not known")
    window = d.create_resource_object("window", int(wid))
    message = event.ClientMessage(window=window, client_type=d.intern_atom("_NET_ACTIVE_WINDOW"),
                                  data=(32, [2, X.CurrentTime, 0, 0, 0]))
    root.send_event(message, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
    d.sync()
    time.sleep(0.2)
    window.set_input_focus(X.RevertToParent, X.CurrentTime)
    d.sync()
    time.sleep(0.2)
    focus = d.get_input_focus().focus
    focus_id = getattr(focus, "id", focus)
    return {"focus": hex(focus_id) if isinstance(focus_id, int) else str(focus_id), "standin_window": hex(int(wid))}


def _standin_keys(ctx: Ctx, since: float) -> list[dict]:
    return [e for e in ctx.standin.events(since) if e.get("kind") == "key" and e.get("keysym") in (KEY, "Page_Down")]


def x11_wait_event(d, wanted: Callable[[Any], bool], timeout: float):
    end = time.monotonic() + timeout
    while True:
        while d.pending_events():
            event = d.next_event()
            if wanted(event):
                return event
        left = end - time.monotonic()
        if left <= 0:
            return None
        select.select([d.fileno()], [], [], min(left, 0.05))


def key_control(ctx: Ctx) -> dict:
    """KEY typed with the stand-in focused and no grab: that the key reaches it at all."""
    if ctx.tap_key is None:
        raise Skip(ctx.key_why)
    focus = ctx.focus() if ctx.focus else {}
    since = time.time()
    ctx.tap_key()
    time.sleep(0.5)
    got = _standin_keys(ctx, since)
    ctx.keys_reach_standin = bool(got)
    if not got:
        return {"result": "failed", "error": f"the stand-in got no {KEY} (focus: {focus})", "focus": focus}
    return {"focus": focus, "finding": f"the stand-in got {KEY} {round((got[0]['t'] - since) * 1000)} ms after it "
                                       f"was typed"}


def key_grab_replay(ctx: Ctx) -> dict:
    """A passive grab of KEY on the root (any modifiers) with the keyboard in synchronous mode: the press comes to the
    probe and the keyboard is frozen - the stand-in has nothing yet; after HOLD_S, XAllowEvents(ReplayKeyboard) gives
    that very press to the focused window as if there had been no grab (the release, queued meanwhile, follows). The
    hold-and-pass-on of a low-level keyboard hook, with no key sent again."""
    from Xlib import X, error as xerror

    if ctx.tap_key is None:
        raise Skip(ctx.key_why)
    d = ctx.d
    root = d.screen().root
    code = X.AnyKey if ctx.any_key else x11_keycode(d)
    focus = ctx.focus() if ctx.focus else {}
    catch = xerror.CatchError()
    root.grab_key(code, X.AnyModifier, False, X.GrabModeAsync, X.GrabModeSync, onerror=catch)
    d.sync()
    if catch.get_error():
        raise RuntimeError(f"XGrabKey: {catch.get_error()}")
    try:
        since = time.time()
        ctx.tap_key()
        event = x11_wait_event(d, lambda e: e.type == X.KeyPress and code in (X.AnyKey, e.detail), 3.0)
        if event is None:
            return {"result": "failed", "error": "the grab saw no key within 3 s", "focus": focus}
        seen = time.time()
        time.sleep(HOLD_S)
        during = len(_standin_keys(ctx, since))
        d.allow_events(X.ReplayKeyboard, event.time)
        d.sync()
        replayed = time.time()
        time.sleep(0.5)
    finally:
        root.ungrab_key(code, X.AnyModifier)
        d.sync()
    got = _standin_keys(ctx, since)
    detail = {"focus": focus, "grab_saw_it_after_ms": round((seen - since) * 1000, 1),
              "held_ms": round((replayed - seen) * 1000, 1), "standin_got_during_hold": during,
              "standin_got": len(got), "control_reached_standin": ctx.keys_reach_standin}
    if got and during == 0:
        detail["standin_got_it_after_replay_ms"] = round((got[0]["t"] - replayed) * 1000, 1)
        detail["finding"] = (f"held {detail['held_ms']} ms, the stand-in had nothing meanwhile, then got {KEY} "
                             f"{detail['standin_got_it_after_replay_ms']} ms after the replay")
        return detail
    if not got:
        detail.update(result="failed" if ctx.keys_reach_standin else "inconclusive",
                      error="the stand-in never got the key after the replay"
                      + ("" if ctx.keys_reach_standin else " (nor without a grab: focus?)"))
    else:
        detail.update(result="failed", error="the stand-in got the key while it was held")
    return detail


def wheel_grab_replay(ctx: Ctx) -> dict:
    """The wheel (X11's button 5) grabbed on the root in synchronous pointer mode, held HOLD_S, and passed on with
    XAllowEvents(ReplayPointer) to the window under the pointer (the stand-in) - on the private Xvfb alone."""
    from Xlib import X, error as xerror

    reason = private_x_display()
    if reason:
        raise Skip(f"no input sent: {reason}")
    d = ctx.d
    root = d.screen().root
    left, top, _w, _h = ctx.box()
    d.xtest_fake_input(X.MotionNotify, x=left + CLEAR_CLICK[0], y=top + CLEAR_CLICK[1])
    d.sync()
    time.sleep(0.1)
    catch = xerror.CatchError()
    root.grab_button(5, X.AnyModifier, False, X.ButtonPressMask | X.ButtonReleaseMask, X.GrabModeSync,
                     X.GrabModeAsync, X.NONE, X.NONE, onerror=catch)
    d.sync()
    if catch.get_error():
        raise RuntimeError(f"XGrabButton: {catch.get_error()}")
    try:
        since = time.time()
        d.xtest_fake_input(X.ButtonPress, 5)
        d.xtest_fake_input(X.ButtonRelease, 5)
        d.sync()
        event = x11_wait_event(d, lambda e: e.type == X.ButtonPress and e.detail == 5, 3.0)
        if event is None:
            return {"result": "failed", "error": "the grab saw no wheel tick within 3 s"}
        time.sleep(HOLD_S)
        during = [e for e in ctx.standin.events(since) if e.get("kind") in ("button", "wheel")]
        d.allow_events(X.ReplayPointer, event.time)
        d.sync()
        replayed = time.time()
        time.sleep(0.5)
    finally:
        root.ungrab_button(5, X.AnyModifier)
        d.sync()
    got = [e for e in ctx.standin.events(since) if (e.get("kind") == "button" and e.get("num") == 5)
           or e.get("kind") == "wheel"]
    detail = {"standin_got_during_hold": len(during), "standin_got": len(got)}
    if got and not during:
        detail["finding"] = (f"held, then the stand-in got the tick {round((got[0]['t'] - replayed) * 1000, 1)} ms "
                             f"after the replay")
        return detail
    detail.update(result="failed", error="the stand-in got the tick while it was held" if during
                  else "the stand-in never got the tick")
    return detail


def key_record(ctx: Ctx) -> dict:
    """The RECORD extension (XRecord) on a connection of its own: the server's device events of every client, seen
    as they happen - listen only, nothing can be held."""
    from Xlib import X, display as xdisplay
    from Xlib.ext import record
    from Xlib.protocol import rq

    if ctx.tap_key is None:
        raise Skip(ctx.key_why)
    listen, control = xdisplay.Display(), xdisplay.Display()
    if not listen.has_extension("RECORD"):
        raise Unavailable("the X server has no RECORD extension")
    version = listen.record_get_version(0, 0)
    context = listen.record_create_context(0, [record.AllClients], [{
        "core_requests": (0, 0), "core_replies": (0, 0), "ext_requests": (0, 0, 0, 0), "ext_replies": (0, 0, 0, 0),
        "delivered_events": (0, 0), "device_events": (X.KeyPress, X.KeyRelease), "errors": (0, 0),
        "client_started": False, "client_died": False}])
    seen: list[tuple[int, int, float]] = []

    def received(reply) -> None:
        if reply.category != record.FromServer or reply.client_swapped or not len(reply.data) or reply.data[0] < 2:
            return
        data = reply.data
        while len(data):
            event, data = rq.EventField(None).parse_binary_value(data, listen.display, None, None)
            seen.append((event.type, event.detail, time.time()))

    thread = threading.Thread(target=listen.record_enable_context, args=(context, received), daemon=True)
    thread.start()
    time.sleep(0.4)
    if ctx.focus:
        ctx.focus()
    since = time.time()
    ctx.tap_key()
    time.sleep(0.6)
    control.record_disable_context(context)
    control.flush()
    thread.join(3)
    listen.record_free_context(context)
    code = X.AnyKey if ctx.any_key else x11_keycode(ctx.d)
    presses = [s for s in seen if s[0] == X.KeyPress and code in (X.AnyKey, s[1])]
    got = _standin_keys(ctx, since)
    detail = {"record_version": f"{getattr(version, 'major_version', '?')}.{getattr(version, 'minor_version', '?')}",
              "events_seen": len(seen), "key_seen": bool(presses), "standin_got": len(got)}
    if presses:
        detail["finding"] = (f"seen {round((presses[0][2] - since) * 1000, 1)} ms after it was typed; the stand-in "
                             f"got it too ({len(got)}): listen only")
        return detail
    detail.update(result="failed", error="XRecord saw no key")
    return detail


def key_xi2_raw(ctx: Ctx) -> dict:
    """XInput 2's raw key events selected on the root (XI_RawKeyPress): every key of every device, whatever window has
    the focus - listen only."""
    from Xlib import display as xdisplay
    from Xlib.ext import xinput

    if ctx.tap_key is None:
        raise Skip(ctx.key_why)
    d = xdisplay.Display()
    if not d.has_extension("XInputExtension"):
        raise Unavailable("the X server has no XInputExtension")
    version = d.xinput_query_version()
    mask = getattr(xinput, "RawKeyPressMask", 1 << 13) | getattr(xinput, "RawKeyReleaseMask", 1 << 14)
    root = d.screen().root
    root.xinput_select_events([(getattr(xinput, "AllDevices", 0), mask)])
    d.sync()
    try:
        if ctx.focus:
            ctx.focus()
        since = time.time()
        ctx.tap_key()
        event = x11_wait_event(d, lambda e: getattr(e, "evtype", None) == 13, 2.0)
        seen = time.time()
    finally:
        root.xinput_select_events([(getattr(xinput, "AllDevices", 0), 0)])
        d.sync()
        d.close()
    detail = {"xinput_version": f"{getattr(version, 'major_version', '?')}.{getattr(version, 'minor_version', '?')}"}
    if event is None:
        detail.update(result="failed", error="no raw key event within 2 s")
        return detail
    detail["finding"] = f"a raw key press seen {round((seen - since) * 1000, 1)} ms after it was typed: listen only"
    return detail


def linux_evdev(ctx: Ctx) -> dict:
    """What the kernel's input devices would give a program below any display server (evdev: reading every
    keyboard needs the input group; uinput writes a device): facts only, nothing is opened."""
    import grp

    inputs = sorted(Path("/dev/input").glob("event*"))
    uinput = Path("/dev/uinput")
    try:
        import evdev  # noqa: F401

        python_evdev = _dist_version("evdev") or "importable"
    except ImportError:
        python_evdev = None
    groups = sorted({grp.getgrgid(g).gr_name for g in os.getgroups()})
    readable = [p.name for p in inputs if os.access(p, os.R_OK)]
    return {"result": "recorded", "event_devices": len(inputs), "readable": readable, "groups": groups,
            "uinput": {"exists": uinput.exists(), "writable": os.access(uinput, os.W_OK)},
            "python_evdev": python_evdev,
            "finding": f"{len(inputs)} event devices, {len(readable)} readable by the probe; groups {groups}"}


X11_LAYERS = (
    ("X11: ARGB window (32-bit visual, override-redirect), empty input region through the Shape extension",
     "x11-argb", "empty", "shape"),
    ("X11: ARGB window, empty input region through XFixes SetWindowShapeRegion (libXfixes)", "x11-argb", "empty",
     "xfixes"),
    ("X11: ARGB window, input region = the plate alone (a side pane: its plates take clicks, the rest passes)",
     "x11-argb", "plate", "shape"),
    ("X11 (control): ARGB window with no input shape - clicks expected on the layer, clear pixels included",
     "x11-argb", "none", "shape"),
    ("X11: shaped window (bounding shape = the plate: no compositor needed, no partial alpha)", "x11-shape", "none",
     "shape"),
    ("X11: Tk overrideredirect, -topmost, -alpha 0.5, empty input region on Tk's wrapper", "tk-alpha", "empty",
     "shape"),
    ("X11: Tk toplevel asked for a 32-bit visual (-visual {truecolor 32})", "tk-argb-visual", "none", "shape"),
)


def probe_x11(report: Report, ctx: Ctx) -> None:
    from Xlib import display as xdisplay

    ctx.d = xdisplay.Display()
    attempt(report, "environment", "X11: the display server (python-xlib)", x11_env, ctx)
    attempt(report, "environment", "The probe's process and its parents", proc_ancestry)
    if not start_standin(report, ctx, [sys.executable]):
        report.data["notes"].append("no stand-in: the techniques that need one were not tried")
        return
    reason = private_x_display()
    if reason is None:
        ctx.click, ctx.click_name = (lambda x, y: x11_click(ctx.d, x, y)), "XTEST on the private Xvfb"
        ctx.tap_key, ctx.focus = (lambda: x11_tap(ctx.d)), (lambda: x11_focus(ctx))
    else:
        ctx.click_why = ctx.key_why = f"no input sent: {reason}"
    attempt(report, "find_window", "X11: EWMH _NET_CLIENT_LIST + XTranslateCoordinates (python-xlib)", x11_find_ewmh,
            ctx)
    attempt(report, "find_window", "X11: XQueryTree from the root, by WM_NAME (no window manager needed)",
            x11_find_tree, ctx)
    attempt(report, "capture", "X11: XGetImage of the root over the window's rectangle (python-xlib)", capture_check,
            ctx, x11_grab_root, "x11 root getimage", lambda left, top: x11_root_region(ctx.d, left, top))
    attempt(report, "capture", "X11: XGetImage of the window itself (python-xlib)", capture_check, ctx,
            x11_grab_window, "x11 window getimage")
    attempt(report, "capture", "X11: XComposite NameWindowPixmap of the window (its own pixels, python-xlib)",
            capture_check, ctx, x11_grab_composite, "x11 composite pixmap")
    attempt(report, "capture", f"X11: mss {PINS['mss']} (XGetImage of the root through libX11)", capture_check, ctx,
            mss_grab, "x11 mss", mss_region)

    def under_layer(_left, _top, _child, _info) -> str:
        for name, grabber in (("XGetImage of the window", x11_grab_window),
                              ("XComposite NameWindowPixmap", x11_grab_composite)):
            attempt(report, "capture", f"X11: {name} while the probe's layer lies over the window", capture_check,
                    ctx, grabber, name, None, True)
        return "see the capture techniques taken while the layer lay over the window"

    attempt(report, "overlay", "(control) a click on the stand-in with no layer", control_click, ctx)
    for n, (name, backend, mode, method) in enumerate(X11_LAYERS):
        attempt(report, "overlay", name, run_layer, ctx, backend, mode, method, None, None,
                under_layer if n == 0 else None)
    attempt(report, "keys", f"(control) {KEY} typed with the stand-in focused, no grab", key_control, ctx)
    attempt(report, "keys", "X11: XGrabKey on the root, synchronous, XAllowEvents(ReplayKeyboard) after a hold",
            key_grab_replay, ctx)
    attempt(report, "keys", "X11: XGrabButton (the wheel) on the root, synchronous, XAllowEvents(ReplayPointer)",
            wheel_grab_replay, ctx)
    attempt(report, "keys", "X11: XRecord (listen only)", key_record, ctx)
    attempt(report, "keys", "X11: XInput 2 raw key events on the root (listen only)", key_xi2_raw, ctx)
    attempt(report, "keys", "Linux: evdev (/dev/input) and uinput, below the display server", linux_evdev, ctx)


# -------------------------------------------------------------------------------------------------------- Wayland


# The globals of a compositor that matter for a port: what each would be for.
WAYLAND_OF_INTEREST = {
    "zwlr_layer_shell_v1": "layer-shell: a surface above the windows (the layer)",
    "zwlr_screencopy_manager_v1": "wlr-screencopy: capture of an output (grim)",
    "ext_image_copy_capture_manager_v1": "ext-image-copy-capture: capture of an output or a window",
    "ext_output_image_capture_source_manager_v1": "a capture source for an output",
    "ext_foreign_toplevel_image_capture_source_manager_v1": "a capture source for another client's window",
    "zwlr_foreign_toplevel_manager_v1": "wlr-foreign-toplevel: other clients' windows, titles only, no place",
    "ext_foreign_toplevel_list_v1": "ext-foreign-toplevel-list: other clients' windows, titles only, no place",
    "zwp_virtual_keyboard_manager_v1": "a virtual keyboard (wtype)",
    "zwlr_virtual_pointer_manager_v1": "a virtual pointer (wlrctl)",
    "zwp_input_method_manager_v2": "an input method",
    "zwp_keyboard_shortcuts_inhibit_manager_v1": "a client asks that the compositor's shortcuts pass to it",
    "zwp_xwayland_keyboard_grab_manager_v1": "XWayland may grab the keyboard",
    "xdg_wm_base": "xdg-shell: ordinary windows",
    "zxdg_output_manager_v1": "outputs' places in the layout",
    "wp_fractional_scale_manager_v1": "fractional scaling",
}


def wayland_globals(name: str | None = None) -> dict[str, int]:
    """The compositor's globals as wayland-info lists them: interface -> version."""
    env = dict(os.environ)
    if name:
        env["WAYLAND_DISPLAY"] = name
    out = run_cmd(["wayland-info"], env=env, timeout=20)
    if out.returncode != 0:
        raise RuntimeError(f"wayland-info exit code {out.returncode}: {out.stderr.strip()[-300:]}")
    return {iface: int(v) for iface, v in re.findall(r"interface: '([^']+)',\s*version:\s*(\d+)", out.stdout)}


def _of_interest(found: dict[str, int]) -> dict:
    return {name: {"what": what, "version": found.get(name)} for name, what in WAYLAND_OF_INTEREST.items()}


def wl_env(ctx: Ctx) -> dict:
    name, runtime = os.environ.get("WAYLAND_DISPLAY"), os.environ.get("XDG_RUNTIME_DIR")
    if not name:
        raise Unavailable("WAYLAND_DISPLAY is not set: no Wayland compositor here")
    facts: dict[str, Any] = {"result": "recorded", "WAYLAND_DISPLAY": name,
                             "socket_exists": bool(runtime) and (Path(runtime) / name).exists(),
                             "xwayland_display": os.environ.get("DISPLAY"), "private": private_sway() or "yes"}
    try:
        facts["sway"] = json.loads(run_cmd(["swaymsg", "-t", "get_version", "-r"], timeout=10).stdout)
        outputs = json.loads(run_cmd(["swaymsg", "-t", "get_outputs", "-r"], timeout=10).stdout)
        facts["outputs"] = [{"name": o.get("name"), "rect": o.get("rect"), "scale": o.get("scale"),
                             "mode": o.get("current_mode")} for o in outputs]
    except Exception as e:  # (a fact missing is a fact)
        facts["sway"] = f"{type(e).__name__}: {e}"
    version = facts["sway"].get("human_readable") if isinstance(facts["sway"], dict) else facts["sway"]
    facts["finding"] = f"sway {version} on {name}, XWayland DISPLAY {facts['xwayland_display'] or 'none'}"
    return facts


def wl_globals_sway(ctx: Ctx) -> dict:
    found = wayland_globals()
    ctx.globals = found
    present = [n for n in WAYLAND_OF_INTEREST if n in found]
    return {"result": "recorded", "globals": found, "of_interest": _of_interest(found),
            "finding": f"{len(found)} globals; of interest: {', '.join(present) or 'none'}"}


def wl_globals_weston(ctx: Ctx) -> dict:
    """weston with its headless backend for a moment, for its list of globals (the reference compositor: no
    layer-shell, no screencopy for clients)."""
    exe = shutil.which("weston")
    if not exe:
        raise Unavailable("no weston on the PATH")
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or "/nonexistent")
    name, tried = "port-probe-weston", []
    version = run_cmd([exe, "--version"], timeout=10).stdout.strip()
    for backend in ("headless", "headless-backend.so"):
        log_path = ctx.report.out / "children" / f"weston-{_slug(backend)}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "wb") as log:
            proc = subprocess.Popen([exe, f"--backend={backend}", f"--socket={name}", "--idle-time=0"], stdout=log,
                                    stderr=subprocess.STDOUT)
            try:
                end = time.monotonic() + 12
                while time.monotonic() < end and proc.poll() is None and not (runtime / name).exists():
                    time.sleep(0.1)
                if proc.poll() is None and (runtime / name).exists():
                    time.sleep(0.5)
                    found = wayland_globals(name)
                    present = [n for n in WAYLAND_OF_INTEREST if n in found]
                    return {"result": "recorded", "version": version, "backend": backend, "globals": found,
                            "of_interest": _of_interest(found),
                            "finding": f"{version}: {len(found)} globals; of interest: {', '.join(present) or 'none'}"}
                tried.append(f"--backend={backend}: exit code {proc.poll()}")
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
    raise RuntimeError(f"{version} did not start: {'; '.join(tried)} (its output is in children/)")


def portal_interfaces(ctx: Ctx) -> dict:
    """The interfaces xdg-desktop-portal offers here and their versions (gdbus introspect on the session bus): what a
    sandboxed or Wayland program may ask for - ScreenCast, Screenshot, GlobalShortcuts, RemoteDesktop, InputCapture -
    each with a person's consent in a dialog."""
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        raise Unavailable("no D-Bus session bus (DBUS_SESSION_BUS_ADDRESS)")
    out = run_cmd(["gdbus", "introspect", "--session", "--dest", "org.freedesktop.portal.Desktop", "--object-path",
                   "/org/freedesktop/portal/desktop"], timeout=45)
    if out.returncode != 0:
        raise RuntimeError(f"gdbus introspect exit code {out.returncode}: {out.stderr.strip()[-400:]}")
    found: dict[str, int | None] = {}
    current = None
    for line in out.stdout.splitlines():
        m = re.match(r"\s*interface (org\.freedesktop\.portal\.\w+) \{", line)
        if m:
            current = m.group(1)
            found[current] = None
            continue
        m = re.match(r"\s*readonly u version = (\d+);", line)
        if m and current:
            found[current] = int(m.group(1))
    ctx.portal = found
    names = run_cmd(["gdbus", "call", "--session", "--dest", "org.freedesktop.DBus", "--object-path",
                     "/org/freedesktop/DBus", "--method", "org.freedesktop.DBus.ListActivatableNames"], timeout=15)
    activatable = sorted(set(re.findall(r"'([^']*portal[^']*)'", names.stdout)))
    short = ", ".join(f"{k.rsplit('.', 1)[1]} {v}" for k, v in sorted(found.items()))
    return {"result": "recorded", "interfaces": found, "activatable_portal_names": activatable,
            "finding": short or "no portal interface"}


def portal_presence(ctx: Ctx, interface: str, what: str) -> dict:
    if ctx.portal is None:
        raise Skip("xdg-desktop-portal was not reached (see environment)")
    full = f"org.freedesktop.portal.{interface}"
    present = full in ctx.portal
    return {"result": "recorded", "present": present, "version": ctx.portal.get(full),
            "finding": (f"offered, version {ctx.portal.get(full)}" if present else "not offered here") + f"; {what}"}


def globals_presence(ctx: Ctx, names: tuple[str, ...], what: str) -> dict:
    if not ctx.globals:
        raise Skip("the compositor's globals are not known (see environment)")
    present = {name: ctx.globals.get(name) for name in names}
    offered = [name for name, v in present.items() if v is not None]
    return {"result": "recorded", "globals": present,
            "finding": (f"offered: {', '.join(offered)}" if offered else "none offered here") + f"; {what}"}


def no_api(text: str) -> dict:
    raise Unavailable(text)


def sway_find(ctx: Ctx) -> dict:
    """sway's own IPC (get_tree): every window with its rectangle in the layout - one compositor's interface, not
    Wayland's (Hyprland, KWin and GNOME each have their own, or none)."""
    tree = json.loads(run_cmd(["swaymsg", "-t", "get_tree", "-r"], timeout=10).stdout)
    stack = [tree]
    while stack:
        node = stack.pop()
        if node.get("name") == STANDIN_TITLE:
            rect, inner = node.get("rect", {}), node.get("window_rect") or {}
            content = (rect["x"] + inner.get("x", 0), rect["y"] + inner.get("y", 0),
                       inner.get("width") or rect["width"], inner.get("height") or rect["height"])
            own = list(ctx.box())
            ctx.box_override = tuple(int(v) for v in content)
            return {"rect": list(content), "shell": node.get("shell"), "pid": node.get("pid"),
                    "floating": node.get("type") == "floating_con", "standin_says": own,
                    "finding": f"found at {list(content)} (shell {node.get('shell')}; the stand-in says {own})"}
        stack.extend(node.get("nodes", []))
        stack.extend(node.get("floating_nodes", []))
    return {"result": "failed", "error": "no window of the stand-in's title in sway's tree"}


def wl_foreign_toplevel(ctx: Ctx) -> dict:
    out = run_cmd(["wlrctl", "toplevel", "find", f"title:{STANDIN_TITLE}"], timeout=10)
    if out.returncode == 0:
        return {"finding": "found by its title; the protocol gives no rectangle (the window's place is the "
                           "compositor's alone)"}
    said = (out.stderr or out.stdout).strip()[-200:]
    return {"result": "failed", "error": f"wlrctl exit code {out.returncode}: {said}"}


def grim_region(left: float, top: float) -> Frame:
    out = run_cmd(["grim", "-t", "ppm", "-g", f"{int(left)},{int(top)} {WIDTH}x{HEIGHT}", "-"], timeout=20, binary=True)
    if out.returncode != 0:
        raise RuntimeError(f"grim exit code {out.returncode}: {out.stderr.decode('utf-8', 'replace').strip()[-300:]}")
    return parse_ppm(out.stdout, (int(left), int(top)), WIDTH, "grim (wlr-screencopy)")


def grim_grab(ctx: Ctx) -> Frame:
    left, top, _w, _h = ctx.box()
    return grim_region(left, top)


def wl_click(x: float, y: float) -> None:
    """A click through the virtual pointer (wlrctl: zwlr_virtual_pointer_v1) - in the private headless sway alone.
    The pointer is moved far to the top-left first (it stops at the layout's corner), then by (x, y)."""
    reason = private_sway()
    if reason:
        raise Skip(f"no input sent: {reason}")
    steps = (["wlrctl", "pointer", "move", "-10000", "-10000"], ["wlrctl", "pointer", "move", str(int(x)), str(int(y))],
             ["wlrctl", "pointer", "click", "left"])
    for argv in steps:
        out = run_cmd(argv, timeout=10)
        if out.returncode != 0:
            raise RuntimeError(f"{' '.join(argv)}: exit code {out.returncode}: {out.stderr.strip()[-200:]}")
        time.sleep(0.05)


def wl_tap() -> None:
    """KEY typed through the virtual keyboard (wtype: zwp_virtual_keyboard_v1) - in the private headless sway alone."""
    reason = private_sway()
    if reason:
        raise Skip(f"no input sent: {reason}")
    out = run_cmd(["wtype", "-k", KEY], timeout=10)
    if out.returncode != 0:
        raise RuntimeError(f"wtype exit code {out.returncode}: {out.stderr.strip()[-200:]}")


def sway_focus() -> dict:
    out = run_cmd(["swaymsg", f'[title="^{STANDIN_TITLE}$"] focus'], timeout=10)
    return {"swaymsg_focus": out.stdout.strip()[-200:] or out.stderr.strip()[-200:]}


WAYLAND_LAYERS = (
    ("wlr-layer-shell: GTK 3 + gtk-layer-shell, overlay layer, RGBA visual, empty input region", "gtk-layer-shell",
     "empty", "shape"),
    ("wlr-layer-shell: GTK 3 + gtk-layer-shell, input region = the plate alone", "gtk-layer-shell", "plate", "shape"),
    ("XWayland: ARGB override-redirect window, empty input region (Shape extension)", "x11-argb", "empty", "shape"),
    ("XWayland: shaped override-redirect window (bounding shape = the plate)", "x11-shape", "none", "shape"),
)


def probe_wayland(report: Report, ctx: Ctx) -> None:
    attempt(report, "environment", "Wayland: the compositor (sway, headless backend)", wl_env, ctx)
    attempt(report, "environment", "Wayland: sway's globals (wayland-info)", wl_globals_sway, ctx)
    attempt(report, "environment", "Wayland: weston's globals, headless (wayland-info)", wl_globals_weston, ctx)
    attempt(report, "environment", "xdg-desktop-portal: the interfaces offered (D-Bus)", portal_interfaces, ctx)
    attempt(report, "environment", "The probe's process and its parents", proc_ancestry)
    report.note("find_window", "Known, not probed: the Wayland core protocol and xdg-shell give a client no list of "
                               "other clients' windows nor their places; a compositor's own IPC is the only source of "
                               "a rectangle.")
    report.note("overlay", "Known, not probed: layer-shell is offered by wlroots compositors and KDE, not by GNOME "
                           "(Mutter), where an XWayland override-redirect window is the way left.")
    report.note("keys", "Known, not probed: Wayland has no global key grab or hook; the GlobalShortcuts portal binds "
                        "shortcuts the compositor delivers (and keeps from the focused window): no hold and pass on.")
    if os.environ.get("DISPLAY"):
        try:
            from Xlib import display as xdisplay

            ctx.d = xdisplay.Display()
        except Exception as e:  # (XWayland missing is a finding)
            report.data["notes"].append(f"no XWayland display: {type(e).__name__}: {e}")
    if not start_standin(report, ctx, [sys.executable]):
        report.data["notes"].append("no stand-in (Tk runs through XWayland): the techniques that need one were not "
                                    "tried")
        return
    time.sleep(0.5)
    reason = private_sway()
    if reason is None and shutil.which("wlrctl"):
        ctx.click, ctx.click_name = wl_click, "wlrctl (zwlr_virtual_pointer_v1) in the private sway"
    else:
        ctx.click_why = f"no input sent: {reason}" if reason else "no wlrctl here"
    if reason is None and shutil.which("wtype") and ctx.d is not None:
        ctx.tap_key, ctx.focus, ctx.any_key = wl_tap, sway_focus, True
    else:
        ctx.key_why = (f"no input sent: {reason}" if reason else "no wtype here" if not shutil.which("wtype")
                       else "no XWayland display")
    attempt(report, "find_window", "Wayland core protocol and xdg-shell", no_api,
            "no request in the core protocol or xdg-shell lists other clients' windows or their places")
    attempt(report, "find_window", "sway's IPC: get_tree (one compositor's own interface)", sway_find, ctx)
    attempt(report, "find_window", "wlr-foreign-toplevel-management (wlrctl toplevel find)", wl_foreign_toplevel, ctx)
    if ctx.d is not None:
        attempt(report, "find_window", "XWayland: EWMH _NET_CLIENT_LIST (X11 clients only)", x11_find_ewmh, ctx)
    attempt(report, "capture", "wlr-screencopy: grim -t ppm (the output, cut to the window's rectangle)",
            capture_check, ctx, grim_grab, "wayland grim", grim_region)
    if ctx.d is not None:
        attempt(report, "capture", "XWayland: XGetImage of the window (X11 clients only)", capture_check, ctx,
                x11_grab_window, "xwayland window getimage")
        attempt(report, "capture", "XWayland: XGetImage of the root", capture_check, ctx, x11_grab_root,
                "xwayland root getimage")
    attempt(report, "capture", "xdg-desktop-portal ScreenCast (presence only: a person's choice, a PipeWire stream)",
            portal_presence, ctx, "ScreenCast", "a stream of an output or a window the person picks in a dialog")
    attempt(report, "capture", "xdg-desktop-portal Screenshot (presence only)", portal_presence, ctx, "Screenshot",
            "one picture, with the person's consent")
    attempt(report, "capture", "ext-image-copy-capture and foreign-toplevel capture sources (presence only)",
            globals_presence, ctx, ("ext_image_copy_capture_manager_v1",
                                    "ext_foreign_toplevel_image_capture_source_manager_v1"),
            "the newer protocol that can capture one window by its foreign-toplevel handle")

    def under_layer(_left, _top, _child, _info) -> str:
        if ctx.d is not None:
            attempt(report, "capture", "XWayland: XGetImage of the window while the probe's layer lies over it",
                    capture_check, ctx, x11_grab_window, "xwayland window", None, True)
        return "see the capture taken while the layer lay over the window"

    attempt(report, "overlay", "(control) a click on the stand-in with no layer (wlrctl)", control_click, ctx)
    gtk_env = dict(os.environ, GDK_BACKEND="wayland")
    for n, (name, backend, mode, method) in enumerate(WAYLAND_LAYERS):
        if backend.startswith("x11") and ctx.d is None:
            attempt(report, "overlay", name, no_api, "no XWayland display here")
            continue
        attempt(report, "overlay", name, run_layer, ctx, backend, mode, method,
                gtk_env if backend == "gtk-layer-shell" else None, None, under_layer if n == 0 else None)
    attempt(report, "keys", "Wayland core protocol: a global key grab or hook", no_api,
            "no such request in Wayland: keys go to the focused surface alone")
    attempt(report, "keys", "xdg-desktop-portal GlobalShortcuts (presence only)", portal_presence, ctx,
            "GlobalShortcuts", "shortcuts bound through the compositor, delivered to the program, not passed on")
    attempt(report, "keys", "xdg-desktop-portal InputCapture (presence only)", portal_presence, ctx, "InputCapture",
            "the pointer and keyboard taken over at a screen edge (for input sharing), with consent")
    attempt(report, "keys", f"(control) {KEY} typed with wtype, the stand-in (XWayland) focused", key_control, ctx)
    if ctx.d is not None:
        attempt(report, "keys", "XWayland: XGrabKey on the root, synchronous, ReplayKeyboard (keys typed with wtype; "
                                "seen only while an X11 window has the focus)", key_grab_replay, ctx)
        attempt(report, "keys", "XWayland: XRecord (keys typed with wtype; X11 clients' only)", key_record, ctx)
    attempt(report, "keys", "Linux: evdev (/dev/input) and uinput, below the compositor", linux_evdev, ctx)


# ---------------------------------------------------------------------------------------------------------- macOS


def _mac_bool(framework: str, symbol: str):
    """A function of a system framework that takes nothing and gives a bool (ctypes: no pyobjc needed), or the error."""
    try:
        lib = ctypes.CDLL(f"/System/Library/Frameworks/{framework}.framework/{framework}")
        fn = getattr(lib, symbol)
    except (OSError, AttributeError) as e:
        return f"{type(e).__name__}: {e}"
    fn.restype, fn.argtypes = ctypes.c_bool, []
    return bool(fn())


def _iohid_access(kind: int):
    """IOHIDCheckAccess(kind) - 0: posting events, 1: listening to them (Input Monitoring) - asked nothing."""
    try:
        lib = ctypes.CDLL("/System/Library/Frameworks/IOKit.framework/IOKit")
        fn = lib.IOHIDCheckAccess
    except (OSError, AttributeError) as e:
        return f"{type(e).__name__}: {e}"
    fn.restype, fn.argtypes = ctypes.c_uint32, [ctypes.c_uint32]
    return {0: "granted", 1: "denied", 2: "unknown (never asked)"}.get(fn(kind), "?")


def mac_env(ctx: Ctx) -> dict:
    """macOS's version, whether this is a GUI login session (launchctl's manager "Aqua"), the WindowServer, and
    Quartz's word on the session (on the console, logged in, locked)."""
    facts: dict[str, Any] = {"result": "recorded"}
    facts["sw_vers"] = dict(re.findall(r"^(\w+):\s*(.+)$", run_cmd(["sw_vers"], timeout=10).stdout, re.M))
    facts["launchctl_manager"] = run_cmd(["launchctl", "managername"], timeout=10).stdout.strip()
    facts["windowserver_running"] = run_cmd(["pgrep", "-x", "WindowServer"], timeout=10).returncode == 0
    facts["hardware"] = {key: run_cmd(["sysctl", "-n", key], timeout=10).stdout.strip()
                         for key in ("hw.model", "machdep.cpu.brand_string", "hw.memsize")}
    try:
        import Quartz

        session = Quartz.CGSessionCopyCurrentDictionary() or {}
        facts["cg_session"] = {key: (bool(session[key]) if key in session else None) for key in (
            "kCGSSessionOnConsoleKey", "kCGSessionLoginDoneKey", "CGSSessionScreenIsLocked")}
    except Exception as e:  # (a fact missing is a fact)
        facts["cg_session"] = f"{type(e).__name__}: {e}"
    try:
        out = run_cmd(["/usr/bin/python3", "-c", "import tkinter; print(tkinter.TkVersion)"], timeout=60)
        facts["apple_python_tk"] = (out.stdout.strip() or out.stderr.strip())[-200:]
    except Exception as e:  # (a fact missing is a fact)
        facts["apple_python_tk"] = f"{type(e).__name__}: {e}"
    sw = facts["sw_vers"]
    facts["finding"] = (f"{sw.get('ProductName')} {sw.get('ProductVersion')} ({sw.get('BuildVersion')}), launchctl "
                        f"manager {facts['launchctl_manager'] or '?'}, WindowServer "
                        f"{'running' if facts['windowserver_running'] else 'not running'}")
    return facts


def mac_screens(ctx: Ctx) -> dict:
    import AppKit

    screens = []
    for screen in AppKit.NSScreen.screens():
        frame = screen.frame()
        name = screen.localizedName() if hasattr(screen, "localizedName") else None
        screens.append({"frame": [frame.origin.x, frame.origin.y, frame.size.width, frame.size.height],
                        "scale": float(screen.backingScaleFactor()), "name": str(name) if name else None})
    if screens:
        ctx.mac_scale = screens[0]["scale"]
    return {"result": "recorded", "screens": screens,
            "finding": "; ".join(f"{s['frame'][2]:.0f} x {s['frame'][3]:.0f} points at scale {s['scale']}"
                                 for s in screens) or "no screen"}


def mac_gpu(ctx: Ctx) -> dict:
    out = run_cmd(["system_profiler", "SPDisplaysDataType", "-json"], timeout=90)
    items = json.loads(out.stdout or "{}").get("SPDisplaysDataType", [])
    gpus = [{"model": i.get("sppci_model"), "metal": i.get("spdisplays_mtlgpufamilysupport"),
             "cores": i.get("sppci_cores"),
             "displays": [{k: d.get(k) for k in ("_name", "_spdisplays_resolution", "spdisplays_pixelresolution")}
                          for d in i.get("spdisplays_ndrvs", [])]} for i in items]
    return {"result": "recorded", "gpus": gpus,
            "finding": "; ".join(f"{g['model']} ({g['metal'] or 'no Metal family said'})" for g in gpus) or "none"}


TCC_SERVICES = ("kTCCServiceScreenCapture", "kTCCServiceAccessibility", "kTCCServiceListenEvent",
                "kTCCServicePostEvent")


def mac_tcc(ctx: Ctx) -> dict:
    """Which programs the runner image allows the permissions that matter here (the user's and the system's TCC
    databases, read only; reading them may itself be refused)."""
    import sqlite3

    out: dict[str, Any] = {"result": "recorded"}
    for label, path in (("user", Path.home() / "Library/Application Support/com.apple.TCC/TCC.db"),
                        ("system", Path("/Library/Application Support/com.apple.TCC/TCC.db"))):
        try:
            con = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)
            try:
                rows = con.execute("SELECT service, client, auth_value FROM access WHERE service IN (?, ?, ?, ?)",
                                   TCC_SERVICES).fetchall()
            finally:
                con.close()
            out[label] = [{"service": s, "client": c, "auth_value": v, "allowed": v == 2} for s, c, v in rows]
        except Exception as e:  # (refused without Full Disk Access: that is the fact)
            out[label] = f"{type(e).__name__}: {e}"
    counts = {label: (len(out[label]) if isinstance(out[label], list) else "unreadable")
              for label in ("user", "system")}
    out["finding"] = f"entries for {', '.join(s[11:] for s in TCC_SERVICES)}: {counts}"
    return out


def mac_capture_permission(ctx: Ctx) -> dict:
    granted = _mac_bool("CoreGraphics", "CGPreflightScreenCaptureAccess")
    return {"result": "recorded", "CGPreflightScreenCaptureAccess": granted,
            "finding": f"Screen Recording permission: {granted}"}


def mac_input_permissions(ctx: Ctx) -> dict:
    facts = {"AXIsProcessTrusted": _mac_bool("ApplicationServices", "AXIsProcessTrusted"),
             "CGPreflightListenEventAccess": _mac_bool("CoreGraphics", "CGPreflightListenEventAccess"),
             "CGPreflightPostEventAccess": _mac_bool("CoreGraphics", "CGPreflightPostEventAccess"),
             "IOHIDCheckAccess(listen)": _iohid_access(1), "IOHIDCheckAccess(post)": _iohid_access(0)}
    return {"result": "recorded", **facts,
            "finding": f"Accessibility {facts['AXIsProcessTrusted']}, Input Monitoring "
                       f"{facts['CGPreflightListenEventAccess']} / {facts['IOHIDCheckAccess(listen)']}"}


def mac_find_cg(ctx: Ctx) -> dict:
    """Quartz's list of the on-screen windows (CGWindowListCopyWindowInfo): owner, number, bounds (in points, top-left
    origin) and, with the Screen Recording permission only, other programs' window names."""
    import Quartz

    options = Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements
    infos = list(Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID) or [])
    pid = ctx.standin.proc.pid
    mine = [w for w in infos if int(w.get(Quartz.kCGWindowOwnerPID, -1)) == pid]
    named = sum(1 for w in infos if w.get(Quartz.kCGWindowName))
    owners = sorted({str(w.get(Quartz.kCGWindowOwnerName, "?")) for w in infos})
    if not mine:
        return {"result": "failed", "error": f"none of the {len(infos)} on-screen windows is the stand-in's process's",
                "owners": owners}

    def area(w):
        b = w[Quartz.kCGWindowBounds]
        return float(b["Width"]) * float(b["Height"])

    best = max(mine, key=area)
    b = best[Quartz.kCGWindowBounds]
    bounds = [float(b["X"]), float(b["Y"]), float(b["Width"]), float(b["Height"])]
    ctx.mac_window = {"number": int(best[Quartz.kCGWindowNumber]), "bounds": bounds}
    name = best.get(Quartz.kCGWindowName)
    own = list(ctx.box())
    inside = (bounds[0] <= own[0] and bounds[1] <= own[1] and own[0] + own[2] <= bounds[0] + bounds[2] + 1
              and own[1] + own[3] <= bounds[1] + bounds[3] + 1)
    out = {"windows_listed": len(infos), "windows_with_names": named, "owners": owners[:40],
           "window_number": ctx.mac_window["number"], "bounds": bounds,
           "layer": int(best.get(Quartz.kCGWindowLayer, 0)),
           "name": str(name) if name is not None else None, "standin_content": own, "content_inside_bounds": inside,
           "finding": f"found, bounds {bounds}, name {'given' if name is not None else 'withheld'}; "
                      f"{named} of {len(infos)} windows have names"}
    if not inside:
        out.update(result="failed", error=f"found, but its bounds {bounds} do not hold the content {own}")
    return out


AX_ERRORS = {-25200: "failure", -25201: "illegal argument", -25202: "invalid element", -25204: "cannot complete",
             -25205: "attribute unsupported", -25211: "API disabled: no Accessibility permission",
             -25212: "no value"}


def mac_find_ax(ctx: Ctx) -> dict:
    """The Accessibility API: the stand-in's application element, its windows, each one's title, position and size -
    with the Accessibility permission only."""
    import ApplicationServices as AS

    trusted = bool(AS.AXIsProcessTrusted())
    app = AS.AXUIElementCreateApplication(ctx.standin.proc.pid)
    err, windows = AS.AXUIElementCopyAttributeValue(app, AS.kAXWindowsAttribute, None)
    if err != 0:
        return {"result": "failed", "trusted": trusted,
                "error": f"AXUIElementCopyAttributeValue(AXWindows): {err} ({AX_ERRORS.get(err, '?')})"}
    found = []
    point_type, size_type = getattr(AS, "kAXValueCGPointType", 1), getattr(AS, "kAXValueCGSizeType", 2)
    for window in windows or []:
        e1, title = AS.AXUIElementCopyAttributeValue(window, AS.kAXTitleAttribute, None)
        e2, position = AS.AXUIElementCopyAttributeValue(window, AS.kAXPositionAttribute, None)
        e3, size = AS.AXUIElementCopyAttributeValue(window, AS.kAXSizeAttribute, None)
        point = AS.AXValueGetValue(position, point_type, None)[1] if e2 == 0 else None
        extent = AS.AXValueGetValue(size, size_type, None)[1] if e3 == 0 else None
        found.append({"title": str(title) if e1 == 0 else None,
                      "position": [point.x, point.y] if point is not None else None,
                      "size": [extent.width, extent.height] if extent is not None else None})
    hit = [w for w in found if w["title"] == STANDIN_TITLE]
    out = {"trusted": trusted, "windows": found,
           "finding": f"{len(found)} windows; the stand-in's {'found: ' + str(hit[0]) if hit else 'not among them'}"}
    if not hit:
        out.update(result="failed", error="no window of the stand-in's title")
    return out


_ALPHA_FIRST = {2, 4, 6}  # kCGImageAlphaPremultipliedFirst, kCGImageAlphaFirst, kCGImageAlphaNoneSkipFirst


def cg_frame(image, origin, units_wide: float, source: str) -> Frame:
    """A CGImage as a Frame: its bytes from its data provider, its pixel order from its bitmap info."""
    import Quartz

    if image is None:
        raise RuntimeError("it gave no picture (NULL)")
    width, height = int(Quartz.CGImageGetWidth(image)), int(Quartz.CGImageGetHeight(image))
    stride, bits = int(Quartz.CGImageGetBytesPerRow(image)), int(Quartz.CGImageGetBitsPerPixel(image))
    if bits != 32:
        raise RuntimeError(f"a picture of {bits} bits a pixel")
    info, alpha = int(Quartz.CGImageGetBitmapInfo(image)), int(Quartz.CGImageGetAlphaInfo(image))
    little = (info & 0x7000) == 0x2000  # kCGBitmapByteOrder32Little
    first = alpha in _ALPHA_FIRST
    order = ("BGRA" if first else "ABGR") if little else ("ARGB" if first else "RGBA")
    raw = Quartz.CGDataProviderCopyData(Quartz.CGImageGetDataProvider(image))
    try:
        data = bytes(raw)
    except TypeError:
        data = raw.bytes().tobytes()
    return Frame(width, height, data, stride, order, origin, width / units_wide if units_wide else 1.0, source)


def _cg_create_image():
    import Quartz

    fn = getattr(Quartz, "CGWindowListCreateImage", None)
    if fn is None:
        raise Unavailable("pyobjc's Quartz has no CGWindowListCreateImage (removed from the SDK)")
    return fn


def mac_grab_window(ctx: Ctx) -> Frame:
    """CGWindowListCreateImage of the one window (kCGWindowListOptionIncludingWindow): the window alone."""
    import Quartz

    if ctx.mac_window is None:
        raise Skip("the stand-in's window number is not known (find_window)")
    fn = _cg_create_image()
    bx, by, bw, _bh = ctx.mac_window["bounds"]
    image = fn(Quartz.CGRectNull, Quartz.kCGWindowListOptionIncludingWindow, ctx.mac_window["number"],
               Quartz.kCGWindowImageBoundsIgnoreFraming)
    return cg_frame(image, (bx, by), bw, "CGWindowListCreateImage, the window alone")


def mac_screen_region(left: float, top: float) -> Frame:
    import Quartz

    fn = _cg_create_image()
    image = fn(Quartz.CGRectMake(left, top, WIDTH, HEIGHT), Quartz.kCGWindowListOptionOnScreenOnly,
               Quartz.kCGNullWindowID, Quartz.kCGWindowImageDefault)
    return cg_frame(image, (left, top), WIDTH, "CGWindowListCreateImage, the screen")


def mac_grab_screen(ctx: Ctx) -> Frame:
    left, top, _w, _h = ctx.box()
    return mac_screen_region(left, top)


def mac_display_region(left: float, top: float) -> Frame:
    import Quartz

    fn = getattr(Quartz, "CGDisplayCreateImageForRect", None)
    if fn is None:
        raise Unavailable("pyobjc's Quartz has no CGDisplayCreateImageForRect")
    image = fn(Quartz.CGMainDisplayID(), Quartz.CGRectMake(left, top, WIDTH, HEIGHT))
    return cg_frame(image, (left, top), WIDTH, "CGDisplayCreateImageForRect")


def mac_grab_display(ctx: Ctx) -> Frame:
    left, top, _w, _h = ctx.box()
    return mac_display_region(left, top)


def _wait_spinning(event: threading.Event, timeout: float) -> bool:
    """*event* waited for while this thread's run loop turns (an answer of ScreenCaptureKit may come through it)."""
    try:
        from Foundation import NSDate, NSRunLoop
    except ImportError:
        return event.wait(timeout)
    end = time.monotonic() + timeout
    while not event.is_set() and time.monotonic() < end:
        NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(0.05))
    return event.is_set()


def _ns_error(error) -> str:
    try:
        return f"{error.domain()} {error.code()}: {error.localizedDescription()}"
    except Exception:  # (an error that does not describe itself)
        return str(error)


def sck_grab_window(ctx: Ctx) -> Frame:
    """ScreenCaptureKit (macOS 14+): the shareable content listed, the stand-in's SCWindow found by its number, a
    filter of that window alone and one picture of it (SCScreenshotManager)."""
    import ScreenCaptureKit as SCK

    if not hasattr(SCK, "SCScreenshotManager"):
        raise Unavailable("no SCScreenshotManager (macOS 14 or later)")
    if ctx.mac_window is None:
        raise Skip("the stand-in's window number is not known (find_window)")
    got, box = threading.Event(), {}

    def listed(content, error) -> None:
        box["content"], box["error"] = content, error
        got.set()

    SCK.SCShareableContent.getShareableContentWithCompletionHandler_(listed)
    if not _wait_spinning(got, 20):
        raise RuntimeError("SCShareableContent gave no answer within 20 s")
    if box["error"] is not None:
        raise RuntimeError(f"SCShareableContent: {_ns_error(box['error'])}")
    windows = list(box["content"].windows())
    target = next((w for w in windows if int(w.windowID()) == ctx.mac_window["number"]), None)
    if target is None:
        raise RuntimeError(f"SCShareableContent lists {len(windows)} windows, not the stand-in's")
    bx, by, bw, bh = ctx.mac_window["bounds"]
    content_filter = SCK.SCContentFilter.alloc().initWithDesktopIndependentWindow_(target)
    config = SCK.SCStreamConfiguration.alloc().init()
    config.setWidth_(int(bw * ctx.mac_scale))
    config.setHeight_(int(bh * ctx.mac_scale))
    config.setShowsCursor_(False)
    shot, picture = threading.Event(), {}

    def taken(image, error) -> None:
        picture["image"], picture["error"] = image, error
        shot.set()

    SCK.SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_(content_filter, config, taken)
    if not _wait_spinning(shot, 20):
        raise RuntimeError("SCScreenshotManager gave no picture within 20 s")
    if picture["error"] is not None:
        raise RuntimeError(f"SCScreenshotManager: {_ns_error(picture['error'])}")
    ctx.sck_worked = True
    return cg_frame(picture["image"], (bx, by), bw, "ScreenCaptureKit, the window alone")


def mac_hit_test(ctx: Ctx, left: float, top: float, info: dict) -> dict:
    """The window server's word on which window a click at the clear point and at the plate would hit
    (+[NSWindow windowNumberAtPoint:belowWindowWithWindowNumber:]): no click is sent on macOS."""
    import AppKit

    height = AppKit.NSScreen.screens()[0].frame().size.height
    layer = set(info.get("windows") or [info.get("window")])
    standin = ctx.mac_window["number"] if ctx.mac_window else None
    out = {}
    for label, (px, py) in (("clear", CLEAR_CLICK), ("plate", PLATE_CLICK)):
        number = int(AppKit.NSWindow.windowNumberAtPoint_belowWindowWithWindowNumber_(
            AppKit.NSMakePoint(left + px, height - (top + py)), 0))
        out[label] = {"window": number, "is": "layer" if number in layer else "stand-in" if number == standin
                      else "another window"}
    return out


def mac_event_tap(place: int, option: int) -> dict:
    """CGEventTapCreate for key presses, releases and the wheel: whether macOS gives a tap at all. A default tap's
    callback may hold an event and give it back (pass it on) or drop it; a listen-only one only sees. No event is
    sent; the tap is enabled for a moment and removed."""
    import Quartz

    mask = (1 << 10) | (1 << 11) | (1 << 22)  # kCGEventKeyDown, kCGEventKeyUp, kCGEventScrollWheel

    def callback(proxy, kind, event, refcon):
        return event

    tap = Quartz.CGEventTapCreate(place, 0, option, mask, callback, None)  # 0: kCGHeadInsertEventTap
    if tap is None:
        return {"result": "failed", "error": "CGEventTapCreate gave NULL (the permission it needs is not given)"}
    Quartz.CGEventTapEnable(tap, True)
    enabled = bool(Quartz.CGEventTapIsEnabled(tap))
    Quartz.CGEventTapEnable(tap, False)
    invalidate = getattr(Quartz, "CFMachPortInvalidate", None)
    if invalidate is None:
        from CoreFoundation import CFMachPortInvalidate as invalidate
    invalidate(tap)
    return {"created": True, "enabled": enabled, "finding": f"created; enabled {enabled}"}


def mac_global_monitor(ctx: Ctx) -> dict:
    import AppKit

    monitor = AppKit.NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(1 << 10, lambda event: None)
    created = monitor is not None
    if created:
        AppKit.NSEvent.removeMonitor_(monitor)
    return {"result": "recorded", "created": created,
            "finding": f"{'made' if created else 'not made'}; it listens only (it cannot hold or pass on) and gets "
                       f"other programs' keys only with the Accessibility permission"}


MAC_LAYERS = (
    ("Tk: overrideredirect, -topmost, -transparent, systemTransparent + NSWindow ignoresMouseEvents and the status "
     "level (pyobjc)", "tk-macos", "empty", "shape"),
    ("Cocoa NSWindow (pyobjc): borderless, clear, not opaque, NSStatusWindowLevel, ignoresMouseEvents", "cocoa",
     "empty", "shape"),
)


def probe_macos(report: Report, ctx: Ctx) -> None:
    attempt(report, "environment", "macOS: version, GUI session, WindowServer", mac_env, ctx)
    attempt(report, "environment", "macOS: screens (AppKit NSScreen)", mac_screens, ctx)
    attempt(report, "environment", "macOS: GPU (system_profiler)", mac_gpu, ctx)
    attempt(report, "environment", "macOS: TCC databases (which programs the runner image allows)", mac_tcc, ctx)
    attempt(report, "environment", "The probe's process and its parents (TCC's responsible process)", proc_ancestry)
    attempt(report, "capture", "CGPreflightScreenCaptureAccess (Screen Recording permission; asks nothing)",
            mac_capture_permission, ctx)
    attempt(report, "keys", "AXIsProcessTrusted, CGPreflightListen/PostEventAccess, IOHIDCheckAccess (ask nothing)",
            mac_input_permissions, ctx)
    report.note("overlay", "No click is sent on macOS: click-through is shown by the window's ignoresMouseEvents and "
                           "the window server's hit test (windowNumberAtPoint), not by a click.")
    report.note("keys", "No key is sent on macOS: an event tap is only created, enabled for a moment and removed.")
    ctx.click_why = ctx.key_why = "no input is sent on macOS"
    pythons = [sys.executable] + [p for p in ("/usr/bin/python3",) if p != sys.executable]
    if not start_standin(report, ctx, pythons, topmost=True):
        report.data["notes"].append("no stand-in: the techniques that need one were not tried")
    else:
        time.sleep(0.5)
        attempt(report, "find_window", "Quartz: CGWindowListCopyWindowInfo (pyobjc)", mac_find_cg, ctx)
        attempt(report, "find_window", "Accessibility: AXUIElementCreateApplication + AXWindows (pyobjc)",
                mac_find_ax, ctx)
        attempt(report, "capture", "Quartz: CGWindowListCreateImage of the window alone (IncludingWindow)",
                capture_check, ctx, mac_grab_window, "mac cgwindow window")
        attempt(report, "capture", "Quartz: CGWindowListCreateImage of the screen over the window's rectangle",
                capture_check, ctx, mac_grab_screen, "mac cgwindow screen", mac_screen_region)
        attempt(report, "capture", "Quartz: CGDisplayCreateImageForRect (the main display)", capture_check, ctx,
                mac_grab_display, "mac cgdisplay", mac_display_region)
        attempt(report, "capture", f"mss {PINS['mss']} (CGWindowListCreateImage through ctypes)", capture_check, ctx,
                mss_grab, "mac mss", mss_region)
        attempt(report, "capture", "ScreenCaptureKit: SCScreenshotManager of the window alone (macOS 14+)",
                capture_check, ctx, sck_grab_window, "mac screencapturekit")

        def under_layer(left, top, _child, info) -> dict:
            attempt(report, "capture", "Quartz: CGWindowListCreateImage of the window alone while the probe's layer "
                                       "lies over it", capture_check, ctx, mac_grab_window, "cg window", None, True)
            if ctx.sck_worked:
                attempt(report, "capture", "ScreenCaptureKit: the window alone while the probe's layer lies over it",
                        capture_check, ctx, sck_grab_window, "sck window", None, True)
            return {"hit_test": mac_hit_test(ctx, left, top, info)}

        def hit_only(left, top, _child, info) -> dict:
            return {"hit_test": mac_hit_test(ctx, left, top, info)}

        for n, (name, backend, mode, method) in enumerate(MAC_LAYERS):
            attempt(report, "overlay", name, run_layer, ctx, backend, mode, method, None, None,
                    under_layer if n == 0 else hit_only)
    for place_name, place in (("session", 1), ("HID", 0)):
        for option_name, option in (("default: can hold and pass on", 0), ("listen-only", 1)):
            attempt(report, "keys", f"Quartz: CGEventTapCreate, {place_name} tap, {option_name}", mac_event_tap,
                    place, option)
    attempt(report, "keys", "AppKit: NSEvent global monitor for key presses (listen only)", mac_global_monitor, ctx)


# -------------------------------------------------------------------------------------------------------- engines


ASSET_CLASSES = ("linux-x64 cpu", "linux-x64 vulkan", "linux-arm64 cpu", "macos-arm64", "macos-x64")
WANTED_ASSETS = ("linux-x64 cpu", "linux-x64 vulkan", "macos-arm64")


def pinned_llama_tag() -> str:
    """The llama.cpp release engine-pin.json pins (the one file that names it: tests/test_engine_install.py)."""
    return str(json.loads((ROOT / "engine-pin.json").read_text("utf-8"))["tag"])


def classify_assets(names: list[str]) -> dict[str, list[str]]:
    """A release's archive names by the platform each is built for (llama.cpp names them llama-<tag>-bin-<os>[-<gpu
    API>]-<arch>.zip or .tar.gz; "ubuntu" is its Linux build)."""
    out: dict[str, list[str]] = {name: [] for name in ASSET_CLASSES}
    for name in names:
        low = name.lower()
        if not re.search(r"\.(zip|tar\.gz|tgz|tar\.xz)$", low):
            continue
        linux, mac = re.search(r"ubuntu|linux", low), "macos" in low
        x64, arm = re.search(r"x64|x86_64|amd64", low), re.search(r"arm64|aarch64", low)
        other_api = re.search(r"cuda|rocm|hip|sycl|musa|openvino|opencl|kompute|cann|s390x|vulkan", low)
        if linux and x64 and "vulkan" in low:
            out["linux-x64 vulkan"].append(name)
        elif linux and x64 and not other_api:
            out["linux-x64 cpu"].append(name)
        elif linux and arm and not other_api:
            out["linux-arm64 cpu"].append(name)
        if mac and arm:
            out["macos-arm64"].append(name)
        elif mac and x64:
            out["macos-x64"].append(name)
    return out


def _http_get(url: str, api: bool) -> tuple[bytes, str]:
    headers = {"User-Agent": "port-probe"}
    if api:
        headers.update({"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        return response.read(), response.geturl()


def llama_assets(tag: str | None) -> dict:
    """The asset names of llama.cpp's release *tag* (None: the newest) from GitHub's public API, without a token; when
    the API refuses (an unauthenticated runner shares its address's limit), from the release page's asset list."""
    repo = "ggml-org/llama.cpp"
    detail: dict[str, Any] = {}
    try:
        url = f"https://api.github.com/repos/{repo}/releases/" + (f"tags/{tag}" if tag else "latest")
        release = json.loads(_http_get(url, api=True)[0])
        names = [a["name"] for a in release.get("assets", [])]
        detail.update(source="api", tag=release.get("tag_name"), published=release.get("published_at"))
    except (urllib.error.URLError, OSError, ValueError) as e:
        detail["api_error"] = f"{type(e).__name__}: {e}"
        if tag is None:
            _, final = _http_get(f"https://github.com/{repo}/releases/latest", api=False)
            tag = final.rstrip("/").rsplit("/", 1)[-1]
        page = _http_get(f"https://github.com/{repo}/releases/expanded_assets/{tag}", api=False)[0].decode("utf-8",
                                                                                                         "replace")
        names = sorted(set(re.findall(rf"/{re.escape(repo)}/releases/download/{re.escape(tag)}/([^\"'?#]+)", page)))
        detail.update(source="release page", tag=tag)
    classes = classify_assets(names)
    missing = [name for name in WANTED_ASSETS if not classes[name]]
    detail.update(assets=len(names), names=names, by_platform=classes, missing=missing,
                  finding=f"{detail.get('tag')}: " + "; ".join(f"{k}: {', '.join(v) or 'none'}"
                                                              for k, v in classes.items() if k in WANTED_ASSETS))
    if missing:
        detail.update(result="failed", error=f"no archive for {', '.join(missing)} among {len(names)} assets")
    return detail


def torch_cpu(a) -> dict:
    """PyTorch as pip installed it in this step's environment: its version and build, its size on the disk, and two
    small computations on the CPU (a matrix product, a convolution), timed."""
    detail: dict[str, Any] = {"pip_exit_code": a.pip_exit, "pip_seconds": a.pip_seconds, "pip_source": a.pip_source}
    try:
        import torch
    except ImportError as e:
        detail.update(result="unavailable", error=f"{type(e).__name__}: {e} (pip's exit code {a.pip_exit})")
        return detail
    folder = Path(torch.__file__).parent
    size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    detail.update(version=torch.__version__, cuda=torch.version.cuda, size_mb=round(size / 2**20),
                  threads=torch.get_num_threads(),
                  cpu_capability=getattr(getattr(torch.backends, "cpu", None), "get_cpu_capability", lambda: None)())
    x = torch.randn(512, 512)
    start = time.perf_counter()
    y = x @ x
    detail["matmul_512_ms"] = round((time.perf_counter() - start) * 1000, 2)
    conv = torch.nn.Conv2d(3, 16, 3, padding=1)
    start = time.perf_counter()
    with torch.no_grad():
        z = conv(torch.randn(1, 3, 256, 256))
    detail["conv_256_ms"] = round((time.perf_counter() - start) * 1000, 2)
    detail["finding"] = (f"torch {torch.__version__} ({detail['size_mb']} MB) runs: 512 x 512 product "
                         f"{detail['matmul_512_ms']} ms, a 3x3 convolution {detail['conv_256_ms']} ms "
                         f"(shapes {tuple(y.shape)}, {tuple(z.shape)})")
    return detail


def torch_mps() -> dict:
    """Metal (MPS) for PyTorch on macOS: built, available, and one small computation on it."""
    import torch

    built, available = torch.backends.mps.is_built(), torch.backends.mps.is_available()
    if not available:
        return {"result": "failed", "built": built, "error": "torch.backends.mps.is_available() is False"}
    x = torch.ones(4, device="mps") * 2
    total = float(x.sum().item())
    m = torch.randn(512, 512, device="mps")
    torch.mps.synchronize()
    start = time.perf_counter()
    _ = m @ m
    torch.mps.synchronize()
    ms = round((time.perf_counter() - start) * 1000, 2)
    out = {"built": built, "available": available, "sum": total, "matmul_512_ms": ms,
           "finding": f"MPS available; a sum gave {total} (expected 8.0); 512 x 512 product {ms} ms"}
    if total != 8.0:
        out.update(result="failed", error=f"a sum on MPS gave {total}, not 8.0")
    return out


def engines(a) -> int:
    report = Report.load_or_new(a.job, Path(a.out))
    report.data["capabilities"]["engines"] = _fresh_capability("engines")
    report.current = "engines"
    attempt(report, "engines", f"PyTorch from pip, CPU ({a.pip_source})", torch_cpu, a)
    if sys.platform == "darwin":
        attempt(report, "engines", "PyTorch MPS (Metal)", torch_mps)
    if a.no_network:
        report.note("engines", "--no-network: llama.cpp's releases were not asked")
    else:
        tag = pinned_llama_tag()
        attempt(report, "engines", f"llama.cpp's release {tag} (engine-pin.json): prebuilt archives", llama_assets,
                tag)
        attempt(report, "engines", "llama.cpp's newest release: prebuilt archives", llama_assets, None)
    report.data["engines_finished_utc"] = _now()
    report.save()
    return 0


# ---------------------------------------------------------------------------------------------- summary and run


def summary_markdown(data: dict) -> str:
    """The report as Markdown for the job's summary: every technique of every capability with its result, its time and
    its finding or error."""
    job = data.get("job", "?")
    lines = [f"## Port probe: {job}", "",
             f"`port_probe_{job}.json` (artifact `port-probe-{job}`); started {data.get('started_utc')}, finished "
             f"{data.get('finished_utc')}, complete: {data.get('complete')}."]
    if data.get("stopped"):
        lines.append(f"**Stopped:** {data['stopped']}")
    for note in data.get("notes", []):
        lines.append(f"* {note}")
    for name, entry in data.get("capabilities", {}).items():
        techniques = entry.get("techniques", [])
        lines += ["", f"### {name}", "", entry.get("question", "")]
        for note in entry.get("notes", []):
            lines += ["", f"_{note}_"]
        if not techniques:
            lines += ["", "nothing tried"]
            continue
        lines += ["", "| Technique | Result | Seconds | Found |", "|---|---|---|---|"]
        for t in techniques:
            said = t.get("error") or (t.get("detail") or {}).get("finding") or ""
            said = str(said).replace("|", "\\|").replace("\n", " ")[:300]
            result = t.get("result", "?")
            shown = f"**{result}**" if result in ("worked", "failed") else result
            lines.append(f"| {t.get('technique', '?').replace('|', '/')} | {shown} | {t.get('seconds')} | {said} |")
    if data.get("pictures"):
        lines += ["", "Pictures (the probe's own drawing only): " + ", ".join(p["file"] for p in data["pictures"])]
    return "\n".join(lines) + "\n"


def print_verdicts(report: Report) -> None:
    print("\nport_probe verdicts:", flush=True)
    for name, entry in report.data["capabilities"].items():
        worked = [t["technique"] for t in entry["techniques"] if t["result"] == "worked"]
        tried = len(entry["techniques"])
        print(f"  {name}: {len(worked)} of {tried} worked" + (f" - {'; '.join(worked)}" if worked else ""),
              flush=True)


def run(a) -> int:
    report = Report(a.job, Path(a.out))
    wanted = JOBS[a.job]
    if not sys.platform.startswith(wanted):
        report.finish(stopped=f"the {a.job} probe runs on {wanted}; this computer is {sys.platform}: nothing tried")
        print(f"port_probe: {report.data['stopped']}", flush=True)
        return 2
    if os.environ.get("GITHUB_ACTIONS") != "true":
        report.finish(stopped="the probe runs on GitHub's runners alone (GITHUB_ACTIONS is not true here): nothing "
                              "tried, no window opened, no screen captured")
        print(f"port_probe: {report.data['stopped']}", flush=True)
        return 2
    report.save()
    start_watchdog(report, a.deadline)
    ctx = Ctx(report)
    try:
        attempt(report, "environment", "The runner and the probe's Python", env_common)
        {"linux-x11": probe_x11, "linux-wayland": probe_wayland, "macos": probe_macos}[a.job](report, ctx)
        report.finish()
    except BaseException as e:  # (the report is written whatever stopped the run)
        report.data["notes"].append(f"the probe stopped: {type(e).__name__}: {e}")
        report.data["trace"] = traceback.format_exc().strip().splitlines()[-12:]
        report.finish(stopped=f"{type(e).__name__}: {e} during {report.current}")
    finally:
        stop_children()
    print_verdicts(report)
    return 0


def summary(a) -> int:
    path = Path(a.out) / f"port_probe_{a.job}.json"
    try:
        data = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError) as e:
        print(f"## Port probe: {a.job}\n\nno report ({type(e).__name__}: {e})")
        return 1
    sys.stdout.write(summary_markdown(data))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run", help="the probe of this runner (GitHub's runners alone)")
    p.add_argument("--job", required=True, choices=sorted(JOBS))
    p.add_argument("--out", required=True)
    p.add_argument("--deadline", type=float, default=540.0, help="seconds before the report is written and it ends")
    p = sub.add_parser("engines", help="PyTorch and llama.cpp's archives, added to the report")
    p.add_argument("--job", required=True, choices=sorted(JOBS))
    p.add_argument("--out", required=True)
    p.add_argument("--pip-exit", type=int, default=None)
    p.add_argument("--pip-seconds", type=float, default=None)
    p.add_argument("--pip-source", default="pip")
    p.add_argument("--no-network", action="store_true")
    p = sub.add_parser("summary", help="the report as Markdown")
    p.add_argument("--job", required=True, choices=sorted(JOBS))
    p.add_argument("--out", required=True)
    for name in ("standin", "overlay"):
        p = sub.add_parser(name, help="(a child process of run)")
        p.add_argument("--x", type=int, required=True)
        p.add_argument("--y", type=int, required=True)
        p.add_argument("--ready", required=True)
        p.add_argument("--events", required=True)
        p.add_argument("--quit", required=True)
        p.add_argument("--seconds", type=float, default=120.0)
        if name == "standin":
            p.add_argument("--topmost", action="store_true")
        else:
            p.add_argument("--backend", required=True, choices=LAYER_BACKENDS)
            p.add_argument("--input", default="empty", choices=("none", "empty", "plate"))
            p.add_argument("--input-method", default="shape", choices=("shape", "xfixes"))
            p.add_argument("--alpha", type=float, default=0.5)
    a = parser.parse_args(argv)
    commands = {"run": run, "engines": engines, "summary": summary, "standin": standin_main, "overlay": overlay_main}
    return commands[a.command](a)


if __name__ == "__main__":
    sys.exit(main())
