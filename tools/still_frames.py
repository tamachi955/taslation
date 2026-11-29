"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: how many frames a Windows.Graphics.Capture session delivers for a
window whose picture stands still, under each variant of the session's options and of what lies over the window;
numbers only.

The question (2026-11-29): on an owner's viewer, a page standing still and nobody touching anything, the session went
on delivering some 43 frames a second, each with the very bytes of the one before (the see-through window's ``same``).
This tool opens windows of its own on the monitor given (never the person's), lets them stand still, and counts.

* The targets (``--targets``): ``own`` a plain window of the tool's, drawn once (GDI); ``own-repaint`` that window
  painting the very same pixels again every REPAINT_MS (its whole client area), ``own-repaint-small`` only a 16 x 16
  square of it; ``browser`` a still page in a throwaway browser window (the stand-in's browser, profile and flags,
  `tools/standin_viewer`: a file page written into the scratch folder, no network - the proxy is a closed port -;
  it draws on while covered, so that a window of the person's raised over it stops nothing), ``browser-canvas`` that
  page with a canvas drawn again with the same pixels at every animation frame, ``browser-css`` with an element
  animated by CSS that moves nowhere, ``browser-hidden-spin`` with a spinner at opacity 0 turning.
* The variants (``--variants``, VARIANTS): the session as TASlation asks for it while its lettering lies over the
  viewer (``base``: no cursor, no border, ``minimum_update_interval`` 16 ms: `taslation.capture.wgc`), and each with one
  thing changed: the cursor captured, the interval 50 ms or the system's own, the dirty region mode (the package's
  ``dirty_region`` True: report and render, False: report only), or a layered window of the tool's over the target
  as the see-through window lies (topmost, click-through, never activated) - drawn once, drawn again with the same
  picture 20 times a second, with a picture that changes 20 or 60 times a second, or drawn and hidden; and
  (TAS_VARIANTS, `measure_taslation`) TASlation's own see-through window over the target with its own capture: a
  patch of lettering and both side panes shown, the lettering handed over anew and drawn 20 times a second, the
  lettering switched off, or the window following no viewer.
* The engines (``--engine``): ``package`` the `windows-capture` package TASlation uses (each frame copied and compared
  with the one before: the same bytes or not, and which rows differ); ``winrt`` the system's API called directly
  (ctypes, no package, `RtCapture`): each frame's dirty regions (``Direct3D11CaptureFrame.DirtyRegions``, Windows 11
  24H2 and later) and, with ``--pixels``, whether its bytes are the frame before's. The TAS_VARIANTS count every frame
  TASlation's capture delivers (`wgc.add_listener`) and the see-through window's own counts over the time counted.

The pointer is only read (``GetCursorPos``, every POINTER_S): how much of the time it was over the target and how often
it moved. Nothing is sent to any window but the tool's own; no key, no click, no pointer move; the windows show without
activation. ``--hwnd`` counts the frames of a window given by the person running the tool instead, ``--pick-front S``
of the window in front S seconds after the start (the person brings their own to the front meanwhile; no title is
read): nothing of the tool's is opened over it but a layer variant asked for. Refused beside a running TASlation
(`standin_viewer.refuse_beside_running`). ``--copy-every-frame`` has TASlation's capture copy every frame as it did
before it kept the copy of a frame of the very bytes of the one before (`wgc.same_bytes`), for the processor time of
both.

    python tools/still_frames.py --out <scratch> --targets own,browser --seconds 5
    python tools/still_frames.py --out <scratch> --targets own-repaint-small,browser-canvas --engine winrt --pixels
    python tools/still_frames.py --out <scratch> --pick-front 5 --engine winrt --variants base --seconds 10
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import secrets
import statistics
import sys
import threading
import time
import uuid
from ctypes import wintypes
from pathlib import Path
from typing import Any, Callable

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import standin_viewer as sv  # noqa: E402

TOOL = "still_frames.py"
TARGETS = ("own", "own-repaint", "own-repaint-small", "browser", "browser-canvas", "browser-css",
           "browser-hidden-spin")
# variant -> (the session's options, the layer over the target)
BASE = {"cursor_capture": False, "minimum_update_interval": 16, "dirty_region": None}
VARIANTS: dict[str, tuple[dict[str, Any], str]] = {
    "base": ({}, "none"),
    "cursor": ({"cursor_capture": True}, "none"),
    "interval50": ({"minimum_update_interval": 50}, "none"),
    "interval-system": ({"minimum_update_interval": None}, "none"),
    "dirty-render": ({"dirty_region": True}, "none"),
    "dirty-report": ({"dirty_region": False}, "none"),
    "layer-still": ({}, "still"),
    "layer-same20": ({}, "same20"),
    "layer-change20": ({}, "change20"),
    "layer-change60": ({}, "change60"),
    "layer-hidden": ({}, "hidden"),
}
# TASlation's own see-through window over the target (`TasLayer`), with TASlation's own capture (`capture.wgc`, at
# FAST_UPDATE_MS as in see-through mode): a lettering patch and both side panes shown and left so ("tas-shown"), a
# new set of patches handed over every 50 ms - each drawn, the patch alternating between two pictures
# ("tas-redraw20"), the lettering switched off ("tas-off"), or the window made and following no viewer ("tas-none")
TAS_VARIANTS = ("tas-shown", "tas-redraw20", "tas-off", "tas-none")
REPAINT_MS = 16  # (``own-repaint``) the window paints the same pixels again so often (a timer: 15.6 ms steps)
POINTER_S = 0.02
SETTLE_S = 1.0  # a session's first frames (the window as it is) are not counted: so long after its start
TARGET_SETTLE_S = 2.0  # a target's window is let stand so long before its first session (a browser's page loads)
LAYER_BOX = (60, 60, 660, 260)  # where the tool's layer lies on the target's client area (client pixels)
DIRTY_REPORT_ONLY, DIRTY_REPORT_AND_RENDER = 0, 1  # GraphicsCaptureDirtyRegionMode

if sys.platform == "win32":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                    ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
                    ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]

    class PAINTSTRUCT(ctypes.Structure):
        _fields_ = [("hdc", wintypes.HDC), ("fErase", wintypes.BOOL), ("rcPaint", wintypes.RECT),
                    ("fRestore", wintypes.BOOL), ("fIncUpdate", wintypes.BOOL), ("rgbReserved", ctypes.c_byte * 32)]

    class BLENDFUNCTION(ctypes.Structure):
        _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                    ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]

    _user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _user32.DefWindowProcW.restype = LRESULT
    _user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                        wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
    _user32.CreateWindowExW.restype = wintypes.HWND
    _user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    _user32.RegisterClassW.restype = wintypes.ATOM
    _user32.BeginPaint.argtypes = [wintypes.HWND, ctypes.POINTER(PAINTSTRUCT)]
    _user32.BeginPaint.restype = wintypes.HDC
    _user32.EndPaint.argtypes = [wintypes.HWND, ctypes.POINTER(PAINTSTRUCT)]
    _user32.FillRect.argtypes = [wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.HBRUSH]
    _user32.InvalidateRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT), wintypes.BOOL]
    _user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, wintypes.LPVOID]
    _user32.SetTimer.restype = ctypes.c_size_t
    _user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    _user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT,
                                     wintypes.UINT]
    _user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    _user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    _user32.DispatchMessageW.restype = LRESULT
    _user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.DestroyWindow.argtypes = [wintypes.HWND]
    _user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    _user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    _user32.IsWindow.argtypes = [wintypes.HWND]
    _user32.UpdateLayeredWindow.argtypes = [wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT),
                                            ctypes.POINTER(wintypes.SIZE), wintypes.HDC,
                                            ctypes.POINTER(wintypes.POINT), wintypes.COLORREF,
                                            ctypes.POINTER(BLENDFUNCTION), wintypes.DWORD]
    _user32.GetDC.argtypes = [wintypes.HWND]
    _user32.GetDC.restype = wintypes.HDC
    _user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    _user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
    _user32.LoadCursorW.restype = wintypes.HANDLE
    _user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.c_void_p]
    _user32.PostQuitMessage.argtypes = [ctypes.c_int]
    _user32.GetForegroundWindow.restype = wintypes.HWND
    _user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    _user32.GetAncestor.restype = wintypes.HWND
    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _gdi32.CreateSolidBrush.argtypes = [wintypes.COLORREF]
    _gdi32.CreateSolidBrush.restype = wintypes.HBRUSH
    _gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    _gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    _gdi32.CreateCompatibleDC.restype = wintypes.HDC
    _gdi32.DeleteDC.argtypes = [wintypes.HDC]
    _gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    _gdi32.SelectObject.restype = wintypes.HGDIOBJ
    _gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT,
                                        ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
    _gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    _kernel32.GetModuleHandleW.restype = wintypes.HMODULE

WS_OVERLAPPEDWINDOW, WS_POPUP = 0x00CF0000, 0x80000000
WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_NOACTIVATE = 0x00080000, 0x00000020, 0x08000000
WS_EX_TOPMOST, WS_EX_TOOLWINDOW = 0x00000008, 0x00000080
LAYER_EX = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_TOOLWINDOW
WM_DESTROY, WM_CLOSE, WM_PAINT, WM_ERASEBKGND, WM_TIMER = 0x0002, 0x0010, 0x000F, 0x0014, 0x0113
WM_NCHITTEST, HTTRANSPARENT, WM_MOUSEACTIVATE, MA_NOACTIVATE = 0x0084, -1, 0x0021, 3
SW_HIDE, SW_SHOWNOACTIVATE = 0, 4
PM_REMOVE, ULW_ALPHA, AC_SRC_OVER, AC_SRC_ALPHA = 0x0001, 0x2, 0x0, 0x1
OWN_CLASS, LAYER_CLASS = "TASlationStillFrames", "TASlationStillFramesLayer"
_procs: dict[str, Any] = {}  # the window procedures, kept alive
_painters: dict[int, Callable[[int], None]] = {}  # own window -> its WM_PAINT
_timers: dict[int, Callable[[], None]] = {}  # own window -> its WM_TIMER


def _wndproc(hwnd: int, msg: int, wparam: int, lparam: int) -> int:
    if msg == WM_PAINT and hwnd in _painters:
        _painters[hwnd](hwnd)
        return 0
    if msg == WM_ERASEBKGND and hwnd in _painters:
        return 1
    if msg == WM_TIMER and hwnd in _timers:
        _timers[hwnd]()
        return 0
    if msg == WM_NCHITTEST and hwnd not in _painters:
        return HTTRANSPARENT
    if msg == WM_MOUSEACTIVATE:
        return MA_NOACTIVATE
    if msg == WM_CLOSE:
        _user32.DestroyWindow(hwnd)
        return 0
    if msg == WM_DESTROY:
        _timers.pop(hwnd, None)
        if _painters.pop(hwnd, None) is not None:
            _user32.PostQuitMessage(0)  # (the own window's thread ends its loop)
        return 0
    return _user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def _register(name: str) -> None:
    if name in _procs:
        return
    proc = WNDPROC(_wndproc)
    _procs[name] = proc
    wc = WNDCLASSW()
    wc.lpfnWndProc = proc
    wc.hInstance = _kernel32.GetModuleHandleW(None)
    wc.lpszClassName = name
    wc.hCursor = _user32.LoadCursorW(None, ctypes.c_void_p(32512))
    _user32.RegisterClassW(ctypes.byref(wc))


def _pump(msg: wintypes.MSG) -> None:
    while _user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_REMOVE):
        _user32.TranslateMessage(ctypes.byref(msg))
        _user32.DispatchMessageW(ctypes.byref(msg))


# ---------------------------------------------------------------------------------------------------- the targets
class OwnWindow:
    """A plain window of the tool's at *rect* (x, y, width, height), shown without activation, on a thread of its own:
    a page-like picture of flat rectangles (GDI), painted when the system asks - and, *repaint* "all" or "small",
    every REPAINT_MS again with the very same pixels (its whole client area, or a 16 x 16 square of it)."""

    BOXES = ((0x00E2ECF0, (0, 0, 10000, 10000)), (0x00FFFFFF, (60, 30, 620, 860)),
             *((0x00222222, (100 + (i % 2) * 40, 80 + i * 36, 560 - (i % 3) * 60, 94 + i * 36)) for i in range(20)),
             (0x00406080, (700, 30, 1100, 330)))

    def __init__(self, rect: tuple[int, int, int, int], repaint: str = ""):
        self.rect, self.repaint = rect, repaint
        self.hwnd = 0
        self.paints = 0
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="still-own", daemon=True)
        self._thread.start()
        self._ready.wait(5.0)

    def _paint(self, hwnd: int) -> None:
        ps = PAINTSTRUCT()
        dc = _user32.BeginPaint(hwnd, ctypes.byref(ps))
        for colour, (l, t, r, b) in self.BOXES:
            brush = _gdi32.CreateSolidBrush(colour)
            _user32.FillRect(dc, ctypes.byref(wintypes.RECT(l, t, r, b)), brush)
            _gdi32.DeleteObject(brush)
        _user32.EndPaint(hwnd, ctypes.byref(ps))
        self.paints += 1

    def _tick(self) -> None:
        if self.repaint == "small":
            _user32.InvalidateRect(self.hwnd, ctypes.byref(wintypes.RECT(700, 30, 716, 46)), False)
        else:
            _user32.InvalidateRect(self.hwnd, None, False)

    def _run(self) -> None:
        _register(OWN_CLASS)
        x, y, w, h = self.rect
        hwnd = _user32.CreateWindowExW(0, OWN_CLASS, "Still frames", WS_OVERLAPPEDWINDOW, x, y, w, h, None, None,
                                       _kernel32.GetModuleHandleW(None), None)
        self.hwnd = int(hwnd or 0)
        if self.hwnd:
            _painters[self.hwnd] = self._paint
            if self.repaint:
                _timers[self.hwnd] = self._tick
                _user32.SetTimer(self.hwnd, 1, REPAINT_MS, None)
            _user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)
        self._ready.set()
        msg = wintypes.MSG()
        while self.hwnd and _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            _user32.TranslateMessage(ctypes.byref(msg))
            _user32.DispatchMessageW(ctypes.byref(msg))

    def close(self) -> None:
        if self.hwnd:
            _user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)
        self._thread.join(3.0)


PAGE = """<!doctype html>
<html lang="en" translate="no"><head><meta charset="utf-8"><meta name="google" content="notranslate">
<title>Still frames {token}</title>
<style>
html,body{{margin:0;height:100%;background:#f0ece2;overflow:hidden}}
.page{{position:absolute;left:60px;top:30px;width:560px;height:830px;background:#fff;box-shadow:0 0 0 1px #999}}
.line{{position:absolute;height:14px;background:#222}}
#c{{position:absolute;left:700px;top:30px}}
#css{{position:absolute;left:700px;top:400px;width:80px;height:80px;background:#4a6;animation:stay 1s linear infinite}}
@keyframes stay{{from{{transform:translateX(0)}}to{{transform:translateX(0)}}}}
#spin{{position:absolute;left:820px;top:400px;width:48px;height:48px;border:6px solid #333;
border-top-color:transparent;border-radius:50%;opacity:0;animation:turn 1s linear infinite}}
@keyframes turn{{to{{transform:rotate(360deg)}}}}
</style></head><body>
<div class="page" id="page"></div><canvas id="c" width="400" height="300"></canvas>
<script>
const mode = new URLSearchParams(location.search).get("mode") || "still";
const page = document.getElementById("page");
for (let i = 0; i < 20; i++) {{
  const d = document.createElement("div"); d.className = "line";
  d.style.left = (40 + (i % 2) * 40) + "px"; d.style.top = (50 + i * 36) + "px";
  d.style.width = (460 - (i % 3) * 60 - (i % 2) * 40) + "px"; page.appendChild(d);
}}
const ctx = document.getElementById("c").getContext("2d");
function draw() {{ ctx.fillStyle = "#406080"; ctx.fillRect(0, 0, 400, 300); ctx.fillStyle = "#fff";
  ctx.fillRect(20, 20, 120, 40); }}
draw();
if (mode === "canvas") {{
  const again = () => {{ draw(); requestAnimationFrame(again); }}; requestAnimationFrame(again); }}
if (mode === "css") {{ const e = document.createElement("div"); e.id = "css"; document.body.appendChild(e); }}
if (mode === "hidden-spin") {{ const e = document.createElement("div"); e.id = "spin"; document.body.appendChild(e); }}
</script></body></html>
"""


class BrowserWindow:
    """A still page (PAGE, *mode*: "still", "canvas", "css", "hidden-spin") in a throwaway browser window at *rect*
    (the stand-in's: `standin_viewer.StandinBrowser`, its scratch profile under *folder*, closed with `close`)."""

    def __init__(self, folder: Path, mode: str, rect: tuple[int, int, int, int], prefer: str = "auto"):
        found = sv.find_browser(prefer)
        if found is None:
            raise RuntimeError("no browser found")
        self.name, program = found
        token = "s" + secrets.token_hex(6)
        page = folder / "still.html"
        page.write_text(PAGE.format(token=token), encoding="utf-8")
        url = sv.file_url(page) + "?mode=" + mode
        # (it draws on while other windows cover it: a person's window raised over it would stop its drawing, and a
        # frame that does not come for that would be counted as one the page did not draw)
        self.browser = sv.StandinBrowser(program, url, folder / f"profile-{mode}-{token}", rect, token,
                                         draws_covered=True)
        self.hwnd = int(self.browser.wait_window())

    def close(self) -> dict[str, Any]:
        return self.browser.close()


# ---------------------------------------------------------------------------------------------------- the layer
class Layer:
    """A layered window of the tool's over *target*'s client area at LAYER_BOX, as the see-through window lies
    (topmost, click-through, never activated), drawn with ``UpdateLayeredWindow`` from a premultiplied picture:
    *mode* "still" once, "same20" the same picture again every 50 ms, "change20" / "change60" another picture every
    50 / 16 ms, "hidden" drawn once and hidden."""

    def __init__(self, target: int, mode: str):
        self.target, self.mode = target, mode
        self.hwnd = 0
        self.draws = 0
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="still-layer", daemon=True)
        self._thread.start()
        self._ready.wait(5.0)

    @staticmethod
    def pictures(w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
        """Two premultiplied BGRA pictures: a white plate at alpha 230 with a black stripe, the stripe moved in the
        second."""
        out = []
        for shift in (0, 40):
            a = np.zeros((h, w, 4), np.uint8)
            a[...] = (230, 230, 230, 230)  # white at alpha 230, premultiplied
            a[40:60, 40 + shift:360 + shift] = (0, 0, 0, 255)
            out.append(a)
        return out[0], out[1]

    def _run(self) -> None:
        _register(LAYER_CLASS)
        l, t, r, b = LAYER_BOX
        w, h = r - l, b - t
        origin = wintypes.POINT(0, 0)
        _user32.ClientToScreen(self.target, ctypes.byref(origin))
        hwnd = _user32.CreateWindowExW(LAYER_EX, LAYER_CLASS, "Still frames layer", WS_POPUP, origin.x + l,
                                       origin.y + t, w, h, None, None, _kernel32.GetModuleHandleW(None), None)
        self.hwnd = int(hwnd or 0)
        if not self.hwnd:
            self._ready.set()
            return
        info = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        screen = _user32.GetDC(None)
        mem = _gdi32.CreateCompatibleDC(screen)
        bits = ctypes.c_void_p()
        bitmap = _gdi32.CreateDIBSection(mem, ctypes.byref(info), 0, ctypes.byref(bits), None, 0)
        old = _gdi32.SelectObject(mem, bitmap)
        pics = self.pictures(w, h)
        blend = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
        msg = wintypes.MSG()

        def draw(pic: np.ndarray) -> None:
            ctypes.memmove(bits, pic.ctypes.data, pic.nbytes)
            _user32.UpdateLayeredWindow(self.hwnd, screen, ctypes.byref(wintypes.POINT(origin.x + l, origin.y + t)),
                                        ctypes.byref(wintypes.SIZE(w, h)), mem, ctypes.byref(wintypes.POINT(0, 0)), 0,
                                        ctypes.byref(blend), ULW_ALPHA)
            self.draws += 1

        try:
            draw(pics[0])
            _user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)
            if self.mode == "hidden":
                _user32.ShowWindow(self.hwnd, SW_HIDE)
            self._ready.set()
            step = {"same20": 0.05, "change20": 0.05, "change60": 1 / 60}.get(self.mode)
            n = 0
            while not self._stop.is_set():
                _pump(msg)
                if step is None:
                    self._stop.wait(0.05)
                    continue
                self._stop.wait(step)
                n += 1
                draw(pics[n % 2] if self.mode.startswith("change") else pics[0])
        finally:
            _gdi32.SelectObject(mem, old)
            _gdi32.DeleteObject(bitmap)
            _gdi32.DeleteDC(mem)
            _user32.ReleaseDC(None, screen)
            _user32.DestroyWindow(self.hwnd)
            self._ready.set()

    def close(self) -> None:
        self._stop.set()
        self._thread.join(3.0)


# ---------------------------------------------------------------------------------------------------- the pointer
class PointerWatch:
    """The pointer read every POINTER_S (never moved): the share of reads it was over *rect* (screen pixels), and how
    many reads found it moved."""

    def __init__(self, rect: tuple[int, int, int, int]):
        self.rect = rect
        self.reads = self.inside = self.moves = 0
        self._last: tuple[int, int] | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="still-pointer", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        p = wintypes.POINT()
        while not self._stop.wait(POINTER_S):
            if not _user32.GetCursorPos(ctypes.byref(p)):
                continue
            at = (p.x, p.y)
            self.reads += 1
            l, t, r, b = self.rect
            self.inside += int(l <= at[0] < r and t <= at[1] < b)
            self.moves += int(self._last is not None and at != self._last)
            self._last = at

    def facts(self) -> dict[str, Any]:
        self._stop.set()
        self._thread.join(1.0)
        return {"reads": self.reads, "inside": round(self.inside / self.reads, 2) if self.reads else None,
                "moves": self.moves}


# ---------------------------------------------------------------------------------------------------- the frames
class Tally:
    """The frames of one session: when each came, after SETTLE_S from the session's start; with pixels, whether its
    bytes are the frame before's and which rows differ; with dirty regions, how many and how large."""

    def __init__(self, started: float):
        self.started = started
        self.lock = threading.Lock()
        self.times: list[float] = []
        self.spans: list[int] = []  # the frames' own times (SystemRelativeTime, 100 ns)
        self.same = self.differ = 0
        self.rows: list[tuple[int, int, int]] = []  # (first, last, how many) rows that differ, of the differing frames
        self.dirty_counts: list[int] = []
        self.dirty_area: list[float] = []  # share of the frame
        self.dirty_boxes: list[tuple[int, int, int, int]] = []  # bounding box of each frame's dirty regions
        self.modes: set[int] = set()
        self.first = 0  # frames in the settling time
        self.size: tuple[int, int] | None = None
        self._last: np.ndarray | None = None

    def counted(self, now: float) -> bool:
        return now - self.started >= SETTLE_S

    def pixels(self, frame: np.ndarray, now: float) -> None:
        """*frame* a contiguous copy of its own."""
        with self.lock:
            last, self._last = self._last, frame
            if not self.counted(now) or last is None:
                return
            if last.shape == frame.shape and _same(last, frame):
                self.same += 1
                return
            self.differ += 1
            if last.shape == frame.shape:
                rows = np.flatnonzero(np.any(last != frame, axis=(1, 2)))
                if rows.size:
                    self.rows.append((int(rows[0]), int(rows[-1]), int(rows.size)))

    def frame(self, now: float, span: int | None = None, size: tuple[int, int] | None = None) -> None:
        with self.lock:
            if size is not None:
                self.size = size
            if not self.counted(now):
                self.first += 1
                return
            self.times.append(now)
            if span is not None:
                self.spans.append(int(span))

    def dirty(self, now: float, rects: list[tuple[int, int, int, int]], mode: int, size: tuple[int, int]) -> None:
        with self.lock:
            if not self.counted(now):
                return
            self.modes.add(int(mode))
            self.dirty_counts.append(len(rects))
            whole = max(1, size[0] * size[1])
            self.dirty_area.append(sum(w * h for _x, _y, w, h in rects) / whole)
            if rects:
                self.dirty_boxes.append((min(x for x, _y, _w, _h in rects), min(y for _x, y, _w, _h in rects),
                                         max(x + w for x, _y, w, _h in rects), max(y + h for _x, y, _w, h in rects)))

    def facts(self, seconds: float) -> dict[str, Any]:
        with self.lock:
            gaps = [round((b - a) * 1000, 1) for a, b in zip(self.times, self.times[1:])]
            out: dict[str, Any] = {"frames": len(self.times), "per_s": round(len(self.times) / seconds, 1),
                                   "settling_frames": self.first, "size": self.size,
                                   "gap_ms": ({"median": statistics.median(gaps), "min": min(gaps), "max": max(gaps)}
                                              if gaps else None)}
            if self.same or self.differ:
                out["same"], out["differ"] = self.same, self.differ
                if self.rows:
                    out["rows_differ"] = {"first_min": min(r[0] for r in self.rows),
                                          "last_max": max(r[1] for r in self.rows),
                                          "rows_median": statistics.median(r[2] for r in self.rows)}
            if self.dirty_counts:
                empty = sum(1 for n in self.dirty_counts if n == 0)
                out["dirty"] = {"modes": sorted(self.modes), "empty": empty,
                                "not_empty": len(self.dirty_counts) - empty,
                                "regions_median": statistics.median(self.dirty_counts),
                                "area_median": round(statistics.median(self.dirty_area), 4),
                                "area_max": round(max(self.dirty_area), 4),
                                "boxes": sorted({b for b in self.dirty_boxes})[:6]}
            return out


try:
    _memcmp: Any = ctypes.CDLL("msvcrt").memcmp
    _memcmp.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
    _memcmp.restype = ctypes.c_int
except (OSError, AttributeError):  # pragma: no cover
    _memcmp = None


def _same(a: np.ndarray, b: np.ndarray) -> bool:
    if _memcmp is not None and a.flags.c_contiguous and b.flags.c_contiguous:
        return int(_memcmp(a.ctypes.data, b.ctypes.data, a.nbytes)) == 0
    return bool(np.array_equal(a, b))


def package_session(hwnd: int, options: dict[str, Any], tally: Tally) -> Callable[[], str]:
    """A session of the `windows-capture` package on *hwnd* with *options*, its frames copied into *tally*; the
    function that ends it (and gives the error that ended it, if any)."""
    from windows_capture import WindowsCapture

    errors: list[str] = []
    kwargs = {k: v for k, v in options.items() if v is not None}
    capture = WindowsCapture(draw_border=False, window_hwnd=hwnd, **kwargs)

    def on_frame_arrived(frame: Any, _control: Any) -> None:
        now = time.monotonic()
        buffer = frame.frame_buffer
        tally.frame(now, getattr(frame, "timespan", None), (int(buffer.shape[1]), int(buffer.shape[0])))
        tally.pixels(np.array(buffer, copy=True), now)

    def on_closed() -> None:
        errors.append("closed")

    capture.event(on_frame_arrived)
    capture.event(on_closed)
    control = capture.start_free_threaded()

    def end() -> str:
        try:
            if control.is_finished():
                control.wait()
            else:
                control.stop()
                control.wait()
        except Exception as e:  # noqa: BLE001 - what the package raised: reported
            errors.append(str(e)[:200])
        return "; ".join(errors)

    return end


# ---------------------------------------------------------------------------------------------------- WinRT, direct
# The interfaces' identifiers, from the system's own metadata (C:\Windows\System32\WinMetadata\Windows.Graphics.winmd)
# and the SDK's headers (the Win32 ones); their methods in the order the metadata lists them (after IInspectable's six)
IID = {name: (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le) for name, text in {
    "IDXGIDevice": "54EC77FA-1377-44E6-8C32-88FD5F44C84C",
    "IGraphicsCaptureItemInterop": "3628E81B-3CAC-4C60-B7F4-23CE0E0C3356",
    "IGraphicsCaptureItem": "79C3F95B-31F7-4EC2-A464-632EF5D30760",
    "IDirect3DDevice": "A37624AB-8D5F-4650-9D3E-9EAE3D9BC670",
    "IDirect3D11CaptureFramePoolStatics2": "589B103F-6BBC-5DF5-A991-02E28B3B66D5",
    "IDirect3D11CaptureFrame2": "37869CFA-2B48-5EBF-9AFB-DFFD805DEFDB",
    "IGraphicsCaptureSession2": "2C39AE40-7D2E-5044-804E-8B6799D4CF9E",
    "IGraphicsCaptureSession3": "F2CDD966-22AE-5EA1-9596-3A289344C3BE",
    "IGraphicsCaptureSession4": "AE99813C-C257-5759-8ED0-668C9B557ED4",
    "IGraphicsCaptureSession5": "67C0EA62-1F85-5061-925A-239BE0AC09CB",
    "IClosable": "30D5A829-7FA4-4026-83BB-D75BAE4EA99E",
    "IDirect3DDxgiInterfaceAccess": "A9B3D012-3DF2-4EE3-B8D1-8695F457D3C1",
    "ID3D11Texture2D": "6F15AAF2-D208-4E89-9AB4-489535D34F9C",
}.items()}
PIXEL_FORMAT_BGRA8 = 87  # DirectXPixelFormat.B8G8R8A8UIntNormalized


class SizeInt32(ctypes.Structure):
    _fields_ = [("Width", ctypes.c_int32), ("Height", ctypes.c_int32)]


class RectInt32(ctypes.Structure):
    _fields_ = [("X", ctypes.c_int32), ("Y", ctypes.c_int32), ("Width", ctypes.c_int32), ("Height", ctypes.c_int32)]


class Texture2DDesc(ctypes.Structure):
    _fields_ = [("Width", ctypes.c_uint), ("Height", ctypes.c_uint), ("MipLevels", ctypes.c_uint),
                ("ArraySize", ctypes.c_uint), ("Format", ctypes.c_uint), ("SampleCount", ctypes.c_uint),
                ("SampleQuality", ctypes.c_uint), ("Usage", ctypes.c_uint), ("BindFlags", ctypes.c_uint),
                ("CPUAccessFlags", ctypes.c_uint), ("MiscFlags", ctypes.c_uint)]


class Mapped(ctypes.Structure):
    _fields_ = [("pData", ctypes.c_void_p), ("RowPitch", ctypes.c_uint), ("DepthPitch", ctypes.c_uint)]


def _call(obj: int, index: int, *args: Any, types: tuple[Any, ...] = ()) -> None:
    """The method *index* of the COM object *obj* (its vtable's slot), an HRESULT checked (OSError on failure)."""
    table = ctypes.cast(ctypes.c_void_p(obj), ctypes.POINTER(ctypes.c_void_p))[0]
    slot = ctypes.cast(ctypes.c_void_p(table), ctypes.POINTER(ctypes.c_void_p))[index]
    ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *types)(slot)(ctypes.c_void_p(obj), *args)


def _release(obj: int | None) -> None:
    if obj:
        table = ctypes.cast(ctypes.c_void_p(obj), ctypes.POINTER(ctypes.c_void_p))[0]
        slot = ctypes.cast(ctypes.c_void_p(table), ctypes.POINTER(ctypes.c_void_p))[2]
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(slot)(ctypes.c_void_p(obj))


def _query(obj: int, iid: str) -> int:
    out = ctypes.c_void_p()
    _call(obj, 0, ctypes.byref(IID[iid]), ctypes.byref(out), types=(ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)))
    return int(out.value or 0)


def _out(obj: int, index: int, *args: Any, types: tuple[Any, ...] = ()) -> int:
    out = ctypes.c_void_p()
    _call(obj, index, *args, ctypes.byref(out), types=(*types, ctypes.POINTER(ctypes.c_void_p)))
    return int(out.value or 0)


class RtCapture:
    """A capture session of the window *hwnd* through the system's API itself (ctypes; no package), on a thread of its
    own: a free-threaded frame pool polled for its frames (``TryGetNextFrame``), each frame's time, dirty regions and
    their mode noted into *tally* - with *pixels*, the frame copied to the processor (a staging texture) and compared
    with the one before. *options* as the package's (`VARIANTS`): ``cursor_capture``, ``minimum_update_interval``
    (ms; None the system's), ``dirty_region`` (True report and render, False report only, None the system's)."""

    def __init__(self, hwnd: int, options: dict[str, Any], tally: Tally, pixels: bool = False):
        self.hwnd, self.options, self.tally, self.pixels = hwnd, options, tally, pixels
        self.error = ""
        self.facts: dict[str, Any] = {}
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="still-winrt", daemon=True)
        self._thread.start()
        self._ready.wait(5.0)

    def _run(self) -> None:
        held: list[int] = []
        combase = ctypes.WinDLL("combase")
        d3d11 = ctypes.WinDLL("d3d11")
        combase.RoInitialize(1)  # (the multithreaded apartment)
        staging: dict[str, Any] = {}
        try:
            device, context = ctypes.c_void_p(), ctypes.c_void_p()
            hr = d3d11.D3D11CreateDevice(None, 1, None, 0x20, None, 0, 7, ctypes.byref(device), None,
                                         ctypes.byref(context))
            if hr != 0:
                raise OSError(f"D3D11CreateDevice {hr & 0xFFFFFFFF:#x}")
            held += [int(device.value), int(context.value)]
            dxgi = _query(int(device.value), "IDXGIDevice")
            held.append(dxgi)
            inspectable = ctypes.c_void_p()
            hr = d3d11.CreateDirect3D11DeviceFromDXGIDevice(ctypes.c_void_p(dxgi), ctypes.byref(inspectable))
            if hr != 0:
                raise OSError(f"CreateDirect3D11DeviceFromDXGIDevice {hr & 0xFFFFFFFF:#x}")
            held.append(int(inspectable.value))
            rt_device = _query(int(inspectable.value), "IDirect3DDevice")
            held.append(rt_device)
            interop = self._factory(combase, "Windows.Graphics.Capture.GraphicsCaptureItem",
                                    "IGraphicsCaptureItemInterop")
            held.append(interop)
            item = _out(interop, 3, wintypes.HWND(self.hwnd), ctypes.byref(IID["IGraphicsCaptureItem"]),
                        types=(wintypes.HWND, ctypes.c_void_p))
            held.append(item)
            size = SizeInt32()
            _call(item, 7, ctypes.byref(size), types=(ctypes.POINTER(SizeInt32),))
            statics = self._factory(combase, "Windows.Graphics.Capture.Direct3D11CaptureFramePool",
                                    "IDirect3D11CaptureFramePoolStatics2")
            held.append(statics)
            pool = _out(statics, 6, ctypes.c_void_p(rt_device), PIXEL_FORMAT_BGRA8, 2, size,
                        types=(ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32, SizeInt32))
            held.append(pool)
            session = _out(pool, 10, ctypes.c_void_p(item), types=(ctypes.c_void_p,))
            held.append(session)
            self._configure(session, held)
            _call(session, 6)  # StartCapture
            self._ready.set()
            while not self._stop.is_set():
                frame = _out(pool, 7)  # TryGetNextFrame
                if not frame:
                    time.sleep(0.001)
                    continue
                try:
                    self._frame(frame, int(device.value), int(context.value), staging)
                finally:
                    self._close(frame)
                    _release(frame)
            self._close(session)
            self._close(pool)
        except OSError as e:
            self.error = str(e)[:200]
        finally:
            if staging.get("texture"):
                _release(staging["texture"])
            for obj in reversed(held):
                _release(obj)
            self._ready.set()
            combase.RoUninitialize()

    @staticmethod
    def _factory(combase: Any, name: str, iid: str) -> int:
        hstring = ctypes.c_void_p()
        combase.WindowsCreateString(ctypes.c_wchar_p(name), len(name), ctypes.byref(hstring))
        try:
            out = ctypes.c_void_p()
            hr = combase.RoGetActivationFactory(hstring, ctypes.byref(IID[iid]), ctypes.byref(out))
            if hr != 0:
                raise OSError(f"RoGetActivationFactory {name} {hr & 0xFFFFFFFF:#x}")
            return int(out.value)
        finally:
            combase.WindowsDeleteString(hstring)

    def _configure(self, session: int, held: list[int]) -> None:
        """The session's options, each where the system has it (noted in `facts`: what was set, what refused)."""
        o = self.options
        wanted = (("IGraphicsCaptureSession2", "cursor", ctypes.c_bool(bool(o.get("cursor_capture"))), ctypes.c_bool),
                  ("IGraphicsCaptureSession3", "border", ctypes.c_bool(False), ctypes.c_bool))
        if o.get("dirty_region") is not None:
            mode = DIRTY_REPORT_AND_RENDER if o["dirty_region"] else DIRTY_REPORT_ONLY
            wanted += (("IGraphicsCaptureSession4", "dirty_mode", ctypes.c_int32(mode), ctypes.c_int32),)
        if o.get("minimum_update_interval") is not None:
            wanted += (("IGraphicsCaptureSession5", "min_update_100ns",
                        ctypes.c_int64(int(o["minimum_update_interval"]) * 10000), ctypes.c_int64),)
        for iid, name, value, kind in wanted:
            try:
                face = _query(session, iid)
                held.append(face)
                _call(face, 7, value, types=(kind,))  # (each interface's put_ comes after its get_)
                self.facts[name] = value.value
            except OSError as e:
                self.facts[name] = f"refused: {str(e)[:80]}"

    @staticmethod
    def _close(obj: int) -> None:
        try:
            closable = _query(obj, "IClosable")
        except OSError:
            return
        try:
            _call(closable, 6)
        except OSError:
            pass
        _release(closable)

    def _frame(self, frame: int, device: int, context: int, staging: dict[str, Any]) -> None:
        now = time.monotonic()
        span = ctypes.c_int64()
        _call(frame, 7, ctypes.byref(span), types=(ctypes.POINTER(ctypes.c_int64),))
        size = SizeInt32()
        _call(frame, 8, ctypes.byref(size), types=(ctypes.POINTER(SizeInt32),))
        whole = (int(size.Width), int(size.Height))
        self.tally.frame(now, int(span.value), whole)
        rects: list[tuple[int, int, int, int]] = []
        mode = -1
        try:
            second = _query(frame, "IDirect3D11CaptureFrame2")
        except OSError:
            second = 0
        if second:
            try:
                regions = _out(second, 6)  # get_DirtyRegions: IVectorView<RectInt32>
                m = ctypes.c_int32()
                _call(second, 7, ctypes.byref(m), types=(ctypes.POINTER(ctypes.c_int32),))
                mode = int(m.value)
                if regions:
                    n = ctypes.c_uint32()
                    _call(regions, 7, ctypes.byref(n), types=(ctypes.POINTER(ctypes.c_uint32),))  # get_Size
                    for i in range(int(n.value)):
                        r = RectInt32()
                        _call(regions, 6, ctypes.c_uint32(i), ctypes.byref(r),
                              types=(ctypes.c_uint32, ctypes.POINTER(RectInt32)))  # GetAt
                        rects.append((int(r.X), int(r.Y), int(r.Width), int(r.Height)))
                    _release(regions)
            finally:
                _release(second)
            self.tally.dirty(now, rects, mode, whole)
        if self.pixels:
            self._copy(frame, device, context, staging, now)

    def _copy(self, frame: int, device: int, context: int, staging: dict[str, Any], now: float) -> None:
        """The frame's surface copied to a staging texture, mapped, and handed to the tally as an array of its own."""
        surface = _out(frame, 6)  # get_Surface
        access = texture = 0
        try:
            access = _query(surface, "IDirect3DDxgiInterfaceAccess")
            texture = _out(access, 3, ctypes.byref(IID["ID3D11Texture2D"]), types=(ctypes.c_void_p,))
            desc = Texture2DDesc()
            table = ctypes.cast(ctypes.c_void_p(texture), ctypes.POINTER(ctypes.c_void_p))[0]
            slot = ctypes.cast(ctypes.c_void_p(table), ctypes.POINTER(ctypes.c_void_p))[10]  # GetDesc (no HRESULT)
            ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.POINTER(Texture2DDesc))(slot)(
                ctypes.c_void_p(texture), ctypes.byref(desc))
            key = (desc.Width, desc.Height, desc.Format)
            if staging.get("key") != key:
                if staging.get("texture"):
                    _release(staging["texture"])
                copy = Texture2DDesc(desc.Width, desc.Height, 1, 1, desc.Format, 1, 0, 3, 0, 0x20000, 0)
                staging["texture"] = _out(device, 5, ctypes.byref(copy), None,
                                          types=(ctypes.POINTER(Texture2DDesc), ctypes.c_void_p))
                staging["key"] = key
            target = staging["texture"]
            table = ctypes.cast(ctypes.c_void_p(context), ctypes.POINTER(ctypes.c_void_p))[0]
            slots = ctypes.cast(ctypes.c_void_p(table), ctypes.POINTER(ctypes.c_void_p))
            ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(slots[47])(
                ctypes.c_void_p(context), ctypes.c_void_p(target), ctypes.c_void_p(texture))  # CopyResource
            mapped = Mapped()
            _call(context, 14, ctypes.c_void_p(target), 0, 1, 0, ctypes.byref(mapped),
                  types=(ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.POINTER(Mapped)))
            try:
                pitch, h, w = int(mapped.RowPitch), int(desc.Height), int(desc.Width)
                raw = np.ctypeslib.as_array(ctypes.cast(mapped.pData, ctypes.POINTER(ctypes.c_ubyte)), (h, pitch))
                pixels = np.array(raw[:, :w * 4].reshape(h, w, 4), copy=True)
            finally:
                ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint)(slots[15])(
                    ctypes.c_void_p(context), ctypes.c_void_p(target), 0)  # Unmap
            self.tally.pixels(pixels, now)
        finally:
            _release(texture)
            _release(access)
            _release(surface)

    def end(self) -> str:
        self._stop.set()
        self._thread.join(5.0)
        return self.error


# ---------------------------------------------------------------------------------------------------- the run
def monitor_rect(number: int) -> tuple[int, int, int, int]:
    """The work area (left, top, right, bottom) of the monitor *number*: the primary first, then by place (as the
    stand-in tools number them)."""
    found: list[tuple[bool, tuple[int, int, int, int]]] = []

    class Info(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                    ("dwFlags", wintypes.DWORD)]

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                        wintypes.LPARAM)
    def each(handle, _dc, _rect, _lparam):  # type: ignore[no-untyped-def]
        info = Info()
        info.cbSize = ctypes.sizeof(Info)
        if _user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            w = info.rcWork
            found.append((bool(info.dwFlags & 1), (w.left, w.top, w.right, w.bottom)))
        return True

    _user32.EnumDisplayMonitors(0, 0, each, 0)
    found.sort(key=lambda m: (not m[0], m[1][0], m[1][1]))
    if not 1 <= number <= len(found):
        raise SystemExit(f"{TOOL}: no monitor {number} ({len(found)} found)")
    return found[number - 1][1]


def window_rect(hwnd: int) -> tuple[int, int, int, int]:
    r = wintypes.RECT()
    _user32.GetWindowRect(hwnd, ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom)


def measure(hwnd: int, variant: str, seconds: float, engine: str, pixels: bool) -> dict[str, Any]:
    """One variant on the window *hwnd*: its layer made (if any), a session started, SETTLE_S let pass, *seconds*
    counted, all ended; the facts."""
    changes, layer_mode = VARIANTS[variant]
    options = {**BASE, **changes}
    layer = Layer(hwnd, layer_mode) if layer_mode != "none" else None
    pointer = PointerWatch(window_rect(hwnd))
    started = time.monotonic()
    tally = Tally(started)
    rt: RtCapture | None = None
    end: Callable[[], str] | None = None
    if engine == "winrt":
        rt = RtCapture(hwnd, options, tally, pixels)
    else:
        end = package_session(hwnd, options, tally)
    time.sleep(SETTLE_S + seconds)
    error = rt.end() if rt is not None else (end() if end is not None else "")
    draws = layer.draws if layer is not None else 0
    if layer is not None:
        layer.close()
    out = {"variant": variant, "engine": engine, "options": options, "layer": layer_mode, "seconds": seconds,
           **tally.facts(seconds), "pointer": pointer.facts(), "layer_draws": draws}
    if rt is not None:
        out["set"] = rt.facts
    if error:
        out["error"] = error
    return out


def measure_taslation(hwnd: int, variant: str, seconds: float) -> dict[str, Any]:
    """One TAS_VARIANTS variant on the window *hwnd*: TASlation's see-through window (`capture.seethrough.SeeThrough`)
    made and told to follow it, TASlation's capture session started for it (`wgc.latest`, FAST_UPDATE_MS); a patch
    of lettering made from its frame as it is (`seethrough.page_sign` of the client area, one white plate with a dark
    stripe) handed over with both side panes; SETTLE_S let pass, *seconds* counted (every frame the capture delivers,
    `wgc.add_listener`, and the window's own counts), all ended."""
    from taslation import seethrough as st
    from taslation.capture import seethrough as cst
    from taslation.capture import wgc, windows

    over = cst.SeeThrough.start()
    if over is None:
        return {"variant": variant, "engine": "taslation", "error": "the see-through window could not be made"}
    pointer = PointerWatch(window_rect(hwnd))
    tallies = [Tally(time.monotonic())]  # (the one counted: made anew once the window has its patches)

    def listener(window: int, _seq: int) -> None:
        if window == hwnd:
            tallies[-1].frame(time.monotonic())

    stop = threading.Event()
    feeder: threading.Thread | None = None
    error = ""
    # the capture's own time on each frame (`_Session._arrived`: its compare, its copy, the listeners), this run's
    spent = {"ms": 0.0, "n": 0}
    arrived = wgc._Session._arrived

    def timed(session: Any, buffer: np.ndarray) -> None:
        began = time.perf_counter()
        arrived(session, buffer)
        if tallies[-1].counted(time.monotonic()):
            spent["ms"] += (time.perf_counter() - began) * 1000
            spent["n"] += 1

    wgc._Session._arrived = timed  # type: ignore[method-assign]
    wgc.set_update_ms(wgc.FAST_UPDATE_MS)
    wgc.add_listener(listener)
    try:
        frame = wgc.latest(hwnd, 2.0)
        box = wgc.crop_box(frame.size, windows._frame_bounds(hwnd), windows._client_box(hwnd)) if frame else None
        if frame is None or box is None:
            raise RuntimeError("no frame of the target")
        view = frame.bgra[box[1]:box[3], box[0]:box[2]]
        size = (int(view.shape[1]), int(view.shape[0]))
        sign = st.page_sign(np.ascontiguousarray(view[:, :, 2::-1]), (0, 0, *size))
        plates = Layer.pictures(LAYER_BOX[2] - LAYER_BOX[0], LAYER_BOX[3] - LAYER_BOX[1])
        patches = [(st.Patch((LAYER_BOX[0], LAYER_BOX[1] + 300, LAYER_BOX[2], LAYER_BOX[3] + 300), p),) for p in plates]
        pane = np.full((240, 180, 4), 200, np.uint8)
        pane[..., 3] = 255
        tallies.append(Tally(time.monotonic()))  # (counted from here: the session's start not in it)
        if variant != "tas-none":
            over.follow(hwnd)
            over.present(1, size, patches[0], final=True, sign=sign)
            over.set_panes((pane, (size[0] - 200, 40)), (pane, (size[0] - 200, 320)))
        if variant == "tas-off":
            over.set_on(False)
        if variant == "tas-redraw20":
            def feed() -> None:
                n = 0
                while not stop.wait(0.05):
                    n += 1
                    over.present(1, size, patches[n % 2], final=True, sign=sign)

            feeder = threading.Thread(target=feed, name="still-feed", daemon=True)
            feeder.start()
        time.sleep(SETTLE_S)
        before, cpu = dict(over.counts), time.process_time()
        time.sleep(seconds)
        after, cpu = dict(over.counts), time.process_time() - cpu
        facts = over.report_facts(1)
    except Exception as e:  # noqa: BLE001 - reported
        error, before, after, facts, cpu = str(e)[:200], {}, {}, {}, 0.0
    finally:
        stop.set()
        if feeder is not None:
            feeder.join(2.0)
        wgc.remove_listener(listener)
        over.close()
        wgc.close(wait=True)
        wgc.set_update_ms(wgc.MIN_UPDATE_MS)
        wgc._Session._arrived = arrived  # type: ignore[method-assign]
    keys = ("frames", "looks", "same", "compares", "compare_ms", "draws", "moves", "hides", "pane_draws", "pane_moves",
            "arrived", "arrived_same", "arrived_pointer_still", "arrived_front", "arrived_within_20ms",
            "arrived_within_40ms")
    out = {"variant": variant, "engine": "taslation", "options": {"minimum_update_interval": wgc.FAST_UPDATE_MS},
           "layer": variant, "seconds": seconds, **tallies[-1].facts(seconds), "pointer": pointer.facts(),
           "over": {k: round(after.get(k, 0) - before.get(k, 0), 1) for k in keys},
           # (this process's processor time a second over the time counted: the capture's thread, the window's)
           "cpu_ms_per_s": round(cpu * 1000 / seconds, 1) if seconds else None,
           "arrived_ms_per_frame": round(spent["ms"] / spent["n"], 3) if spent["n"] else None,
           "shown": facts.get("shown"), "panes": facts.get("panes")}
    if error:
        out["error"] = error
    return out


def run(args: argparse.Namespace) -> int:
    refused = sv.refuse_beside_running(TOOL)
    if refused is not None:
        return refused
    from taslation.capture import windows

    windows.enable_dpi_awareness()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    left, top, right, bottom = monitor_rect(args.monitor)
    if args.rect:
        x, y, w, h = (int(v) for v in args.rect.split(","))
    else:
        x, y, w, h = left + 40, top + 40, min(1400, right - left - 80), min(900, bottom - top - 80)
    variants = [v.strip() for v in args.variants.split(",") if v.strip()]
    unknown = [v for v in variants if v not in VARIANTS and v not in TAS_VARIANTS]
    if unknown:
        print(f"{TOOL}: unknown variants {unknown} (one of {', '.join((*VARIANTS, *TAS_VARIANTS))})", file=sys.stderr)
        return 2
    if args.pick_front:
        print(f"{TOOL}: the window in front in {args.pick_front:g} s is measured (no title is read)", flush=True)
        time.sleep(args.pick_front)
        front = int(_user32.GetAncestor(_user32.GetForegroundWindow(), 2) or 0)  # GA_ROOT
        pid = wintypes.DWORD(0)
        _user32.GetWindowThreadProcessId(front, ctypes.byref(pid))
        if not front or int(pid.value) == os.getpid():
            print(f"{TOOL}: no window of another program in front", file=sys.stderr)
            return 2
        args.hwnd = str(front)
    targets = ["hwnd"] if args.hwnd else [t.strip() for t in args.targets.split(",") if t.strip()]
    results: list[dict[str, Any]] = []
    for target in targets:
        window: Any = None
        try:
            if target == "hwnd":
                hwnd = int(args.hwnd, 0)
            elif target.startswith("own"):
                window = OwnWindow((x, y, w, h), {"own": "", "own-repaint": "all",
                                                  "own-repaint-small": "small"}[target])
                hwnd = window.hwnd
            elif target.startswith("browser"):
                mode = target.partition("-")[2] or "still"
                window = BrowserWindow(out, mode, (x, y, w, h), args.browser)
                hwnd = window.hwnd
            else:
                print(f"{TOOL}: unknown target {target!r} (one of {', '.join(TARGETS)})", file=sys.stderr)
                return 2
            time.sleep(TARGET_SETTLE_S)
            for variant in variants:
                if variant in TAS_VARIANTS:
                    facts = {"target": target, **measure_taslation(hwnd, variant, args.seconds)}
                else:
                    facts = {"target": target, **measure(hwnd, variant, args.seconds, args.engine, args.pixels)}
                if isinstance(window, OwnWindow):
                    facts["own_paints"] = window.paints
                results.append(facts)
                print(json.dumps(facts), flush=True)
        finally:
            if window is not None:
                window.close()
    (out / "still_frames.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print()
    print(f"{'target':<20} {'variant':<16} {'engine':<9} {'s':>4} {'frames':>6} {'per_s':>6} {'same':>5} "
          f"{'differ':>6} {'dirty empty/not':>15} {'draws':>5} {'ptr in':>6} {'ptr moves':>9}")
    for r in results:
        dirty = r.get("dirty")
        over = r.get("over")
        draws = (over["draws"] + over["pane_draws"]) if over else r.get("layer_draws", "-")
        pointer = r.get("pointer") or {}
        print(f"{r['target']:<20} {r['variant']:<16} {r['engine']:<9} {r.get('seconds', 0):>4g} "
              f"{r.get('frames', '-'):>6} {r.get('per_s', '-'):>6} {r.get('same', '-'):>5} {r.get('differ', '-'):>6} "
              f"{(str(dirty['empty']) + '/' + str(dirty['not_empty'])) if dirty else '-':>15} {draws:>5} "
              f"{str(pointer.get('inside')):>6} {pointer.get('moves', '-'):>9}" + (" ERROR" if r.get("error") else ""))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="a scratch folder (the browser's profile, the page, the results)")
    ap.add_argument("--targets", default="own", help=f"comma-separated, of {', '.join(TARGETS)}")
    ap.add_argument("--variants", default=",".join(VARIANTS), help=f"comma-separated, of {', '.join(VARIANTS)}")
    ap.add_argument("--seconds", type=float, default=5.0, help="seconds counted for each variant")
    ap.add_argument("--engine", default="package", choices=("package", "winrt"))
    ap.add_argument("--pixels", action="store_true", help="(winrt) each frame copied and compared with the one before")
    ap.add_argument("--monitor", type=int, default=2, help="the monitor the tool's windows open on (1: the primary)")
    ap.add_argument("--rect", default="", metavar="X,Y,W,H", help="the target window's place (screen pixels)")
    ap.add_argument("--browser", default="auto", choices=("auto", "chrome", "edge"))
    ap.add_argument("--hwnd", default="", help="count the frames of this window instead (given by the person)")
    ap.add_argument("--pick-front", type=float, default=0.0, metavar="S",
                    help="count the frames of the window in front S seconds after the start instead (the person "
                         "brings their own window to the front meanwhile)")
    ap.add_argument("--copy-every-frame", action="store_true",
                    help="(the TAS variants) TASlation's capture copies every frame, as before it kept the copy of a "
                         "frame of the very bytes of the one before: the processor time of both compared")
    args = ap.parse_args(argv)
    if args.copy_every_frame:
        from taslation.capture import wgc

        wgc.same_bytes = lambda held, buffer: False  # (this run's own: no frame is the one before's)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
