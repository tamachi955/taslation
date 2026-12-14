"""What the window server and the system tell of the windows and the displays on macOS, through ctypes alone - on
CoreGraphics (the windows' list, a window's or the screen's pixels, the displays, the pointer, the time since the last
input, the Screen Recording permission), the Accessibility API of ApplicationServices (the application in front) and
AppKit's screens (the part of each display the menu bar and the Dock leave free, the window under the pointer) -, with
`osys.macos`'s loading of the frameworks and its CoreFoundation values. The desktop (`capture.macos.desktop`), the
frames (`capture.macos.stream`), the see-through layer (`capture.macos.layer`: the button's state, a picture of its own
made a CGImage) and the turn keys (`capture.macos.keys`) ask it; nothing else does. Two functions act rather than
ask, each through the Accessibility API as a window manager does: `bring_to_front`, the viewer's window made the one in
front (`desktop.give_foreground`), and `show_again`, the viewer's window brought back from the Dock - or its hidden
application shown - without the keys (`desktop.unminimise_window`).

Every answer is the window server's in its own units, points, in the one space of all displays whose origin is the top
left corner of the main display (see `capture.macos`); a picture is in pixels, the backing store's (`Display.scale`
pixels a point). A function answers None (or 0, or nothing) off macOS and where its framework does not load, and never
asks the person anything: the permissions are only looked at (`screen_capture_allowed`, `accessibility_allowed`: the
preflights, which show no dialog), never requested.

Without the Screen Recording permission the window server withholds the titles of other programs' windows
(`Window.name` None) and gives a picture of one without its pixels (the desktop behind it); with it, a window's own
pixels whatever lies over it, on any display. CGWindowListCreateImage, which `window_image` and `screen_image` call, is
gone from the SDK since macOS 15 though still in the system (the frames come from ScreenCaptureKit, `capture.macos.
stream`; this is the picture of a window now where no frame of the stream fits): where it is missing they answer
None. Its pictures come in the display's colour space and are drawn again in sRGB, the colours the frames are asked
in (`srgb_pixels`)."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

from ... import osys
from ...osys import macos as mac

CORE_GRAPHICS = f"{mac.FRAMEWORKS}/CoreGraphics.framework/CoreGraphics"
APPLICATION_SERVICES = f"{mac.FRAMEWORKS}/ApplicationServices.framework/ApplicationServices"

# CGWindowListOption (ALL: every window, those off the screen too)
ALL, ON_SCREEN, ABOVE, BELOW, INCLUDING, NO_DESKTOP = 0, 1 << 0, 1 << 1, 1 << 2, 1 << 3, 1 << 4
# CGWindowImageOption: without the shadow, at the backing store's resolution
IMAGE_IGNORE_FRAMING, IMAGE_BEST = 1 << 0, 1 << 3
NULL_WINDOW = 0  # kCGNullWindowID
NORMAL_LAYER = 0  # kCGNormalWindowLevel: a program's ordinary window
COMBINED_SESSION, ANY_INPUT = 0, 0xFFFFFFFF  # kCGEventSourceStateCombinedSessionState, kCGAnyInputEventType
MAX_DISPLAYS = 32
AX_TIMEOUT_S = 0.25  # how long the Accessibility API waits for an application's answer
FOCUSED_APPLICATION = "AXFocusedApplication"  # kAXFocusedApplicationAttribute
# CGImageAlphaInfo whose alpha byte comes first (premultiplied, straight, none: skipped); the byte order of a 32-bit
# pixel (kCGBitmapByteOrderMask, kCGBitmapByteOrder32Little); alpha "none" kinds, whose alpha byte is padding
ALPHA_FIRST = frozenset({2, 4, 6})
ALPHA_NONE = frozenset({0, 5, 6})
BYTE_ORDER_MASK, LITTLE_32 = 0x7000, 0x2000
# a picture drawn again in sRGB (`srgb_pixels`): kCGColorSpaceSRGB, kCGImageAlphaPremultipliedFirst with
# kCGBitmapByteOrder32Little (blue-green-red-alpha in memory), kCGBlendModeCopy, kCGInterpolationNone
SRGB_NAME, PREMULTIPLIED_FIRST, BLEND_COPY, INTERPOLATION_NONE = "kCGColorSpaceSRGB", 2, 17, 1
WINDOW_KEYS = ("kCGWindowNumber", "kCGWindowLayer", "kCGWindowBounds", "kCGWindowAlpha", "kCGWindowOwnerPID",
               "kCGWindowOwnerName", "kCGWindowName", "kCGWindowIsOnscreen")

_vp = ctypes.c_void_p


class CGPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


class CGSize(ctypes.Structure):
    _fields_ = [("width", ctypes.c_double), ("height", ctypes.c_double)]


class CGRect(ctypes.Structure):
    _fields_ = [("origin", CGPoint), ("size", CGSize)]


RECT_NULL = CGRect(CGPoint(float("inf"), float("inf")), CGSize(0.0, 0.0))  # CGRectNull: "the window's own bounds"

Box = tuple[float, float, float, float]  # x, y, width, height in points


@dataclass(frozen=True)
class Window:
    """One window as the window server lists it: its number (a CGWindowID, what the desktop calls a window's
    ``hwnd``), its level (`NORMAL_LAYER` for a program's ordinary window; the Dock, the menu bar, menus and the cursor
    higher), its bounds (`Box`: the frame and the title bar with it, without the shadow), its opacity 0-1, its
    program's process and name, its title (None: withheld - no Screen Recording permission - or none) and whether it
    is on the screen now (not minimised, not on another Space, its program not hidden)."""

    number: int
    layer: int
    bounds: Box
    alpha: float
    pid: int
    owner: str
    name: str | None
    onscreen: bool


@dataclass(frozen=True)
class Display:
    """One display: its number (a CGDirectDisplayID), its rectangle in the space of all displays (`Box`, points) and
    its backing scale (pixels a point: 2 on a Retina display)."""

    number: int
    rect: Box
    scale: float


# ------------------------------------------------------------------ what needs no window server (each system's tests)
def bgra_order(pixels: np.ndarray, bitmap_info: int, alpha_info: int) -> np.ndarray:
    """*pixels* (height, width, 4), a 32-bit picture's bytes as its buffer holds them, in blue-green-red-alpha order:
    the byte order its *bitmap_info* gives (32-bit little endian, else big) and where its *alpha_info* puts the alpha
    byte (first or last). A picture without alpha has its padding byte made 255. *pixels* itself where it is in that
    order already and has alpha (no copy)."""
    # (the components in the 32-bit word's order are A R G B with the alpha first, R G B A with it last; little endian
    # lays the word's bytes out backwards: B G R A and A B G R in memory, big endian as they are)
    little = (bitmap_info & BYTE_ORDER_MASK) == LITTLE_32
    first = alpha_info in ALPHA_FIRST
    if little:
        order = None if first else [1, 2, 3, 0]
    else:
        order = [3, 2, 1, 0] if first else [2, 1, 0, 3]
    out = pixels if order is None else pixels[..., order]
    if alpha_info in ALPHA_NONE:
        out = out.copy() if out is pixels else out
        out[..., 3] = 255
    return out


def top_left_of(frame: Box, main_height: float) -> Box:
    """A rectangle of AppKit's (*frame*: x, y from the bottom left corner of the main display, y upwards) in the
    window server's space (the top left corner of the main display, y downwards); *main_height* is the main display's
    height in points."""
    x, y, width, height = frame
    return x, main_height - (y + height), width, height


def pixels_of(size: tuple[float, float], scale: float) -> tuple[int, int]:
    """The pixels (width, height) of a picture of *size* points at the backing *scale*."""
    return int(round(size[0] * scale)), int(round(size[1] * scale))


Rect = tuple[int, int, int, int]  # left, top, right, bottom in whole points


def rect_of(bounds: Box) -> Rect:
    """A window's or a display's bounds (x, y, width, height: points, maybe fractional) as a rectangle of whole points
    (left, top, right, bottom), each edge rounded."""
    x, y, width, height = bounds
    return round(x), round(y), round(x + width), round(y + height)


def intersection(a: Rect, b: Rect) -> Rect | None:
    """The part two rectangles (left, top, right, bottom) share; None where they share no point."""
    left, top, right, bottom = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return (left, top, right, bottom) if right > left and bottom > top else None


def best_index(rect: Rect, areas: list[Rect] | tuple[Rect, ...]) -> int | None:
    """Which of *areas* (the displays) holds most of *rect*; where none holds any of it the nearest; None for none."""
    best, most = None, 0
    for i, area in enumerate(areas):
        shared = intersection(rect, area)
        size = (shared[2] - shared[0]) * (shared[3] - shared[1]) if shared else 0
        if size > most:
            best, most = i, size
    if best is not None or not areas:
        return best

    def gap(i: int) -> int:
        m = areas[i]
        dx = max(m[0] - rect[2], rect[0] - m[2], 0)
        dy = max(m[1] - rect[3], rect[1] - m[3], 0)
        return dx * dx + dy * dy

    return min(range(len(areas)), key=gap)


def display_for(bounds: Box, shown: list[Display] | tuple[Display, ...]) -> Display | None:
    """The display of a window of *bounds*: the one of *shown* that holds most of it, else the nearest; None for no
    display. The desktop's places (`capture.macos.desktop`) and the stream's size (`capture.macos.stream`) both take a
    window's display so, and so its backing scale."""
    at = best_index(rect_of(bounds), [rect_of(d.rect) for d in shown])
    return shown[at] if at is not None else None


# ------------------------------------------------------------------ the frameworks
def _declare_cg(lib: Any) -> None:
    u32, size = ctypes.c_uint32, ctypes.c_size_t
    mac.sig(lib.CGWindowListCopyWindowInfo, _vp, u32, u32)
    mac.sig(lib.CGRectMakeWithDictionaryRepresentation, ctypes.c_bool, _vp, ctypes.POINTER(CGRect))
    mac.sig(lib.CGGetActiveDisplayList, ctypes.c_int32, u32, ctypes.POINTER(u32), ctypes.POINTER(u32))
    mac.sig(lib.CGDisplayBounds, CGRect, u32)
    mac.sig(lib.CGMainDisplayID, u32)
    mac.sig(lib.CGDisplayCopyDisplayMode, _vp, u32)
    mac.sig(lib.CGDisplayModeGetWidth, size, _vp)
    mac.sig(lib.CGDisplayModeGetPixelWidth, size, _vp)
    mac.sig(lib.CGDisplayModeRelease, None, _vp)
    mac.sig(lib.CGEventCreate, _vp, _vp)
    mac.sig(lib.CGEventGetLocation, CGPoint, _vp)
    mac.sig(lib.CGEventSourceSecondsSinceLastEventType, ctypes.c_double, ctypes.c_int32, u32)
    mac.sig(lib.CGPreflightScreenCaptureAccess, ctypes.c_bool)
    for name in ("CGImageGetWidth", "CGImageGetHeight", "CGImageGetBytesPerRow", "CGImageGetBitsPerPixel"):
        mac.sig(getattr(lib, name), size, _vp)
    mac.sig(lib.CGImageGetBitmapInfo, u32, _vp)
    mac.sig(lib.CGImageGetAlphaInfo, u32, _vp)
    mac.sig(lib.CGImageGetDataProvider, _vp, _vp)
    mac.sig(lib.CGDataProviderCopyData, _vp, _vp)
    mac.sig(lib.CGImageRelease, None, _vp)


def _cg() -> Any:
    """CoreGraphics with its functions' types declared; None off macOS and where it does not load."""
    if mac.cf() is None:
        return None
    return mac.declare("quartz", CORE_GRAPHICS, _declare_cg)


def _declare_image(lib: Any) -> None:
    mac.sig(lib.CGWindowListCreateImage, _vp, CGRect, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32)


def _image_maker() -> Any:
    """CGWindowListCreateImage; None where the system has it no more (see the module) or this is not macOS."""
    if _cg() is None:
        return None
    lib = mac.declare("quartz-image", CORE_GRAPHICS, _declare_image)
    return lib.CGWindowListCreateImage if lib is not None else None


def _declare_srgb(lib: Any) -> None:
    size = ctypes.c_size_t
    mac.sig(lib.CGColorSpaceCreateWithName, _vp, _vp)
    mac.sig(lib.CGBitmapContextCreate, _vp, _vp, size, size, size, size, _vp, ctypes.c_uint32)
    mac.sig(lib.CGContextSetBlendMode, None, _vp, ctypes.c_int32)
    mac.sig(lib.CGContextSetInterpolationQuality, None, _vp, ctypes.c_int32)
    mac.sig(lib.CGContextDrawImage, None, _vp, CGRect, _vp)
    mac.sig(lib.CGContextRelease, None, _vp)


_srgb_space: list[int] = []  # sRGB's colour space (CGColorSpaceRef), made once and kept for the process; 0: none


def _srgb() -> tuple[Any, int] | None:
    """CoreGraphics' drawing functions and sRGB's colour space; None where either is missing."""
    if _cg() is None:
        return None
    lib = mac.declare("quartz-srgb", CORE_GRAPHICS, _declare_srgb)
    if lib is None:
        return None
    if not _srgb_space:
        try:
            name = mac.constant(lib, SRGB_NAME)
        except ValueError:
            name = None
        _srgb_space.append(int(lib.CGColorSpaceCreateWithName(name) or 0) if name else 0)
    return (lib, _srgb_space[0]) if _srgb_space[0] else None


def _declare_ax(lib: Any) -> None:
    mac.sig(lib.AXIsProcessTrusted, ctypes.c_bool)
    mac.sig(lib.AXUIElementCreateSystemWide, _vp)
    mac.sig(lib.AXUIElementCopyAttributeValue, ctypes.c_int32, _vp, _vp, ctypes.POINTER(_vp))
    mac.sig(lib.AXUIElementGetPid, ctypes.c_int32, _vp, ctypes.POINTER(ctypes.c_int32))
    mac.sig(lib.AXUIElementSetMessagingTimeout, ctypes.c_int32, _vp, ctypes.c_float)


def _ax() -> Any:
    """The Accessibility API (ApplicationServices' HIServices) with its functions' types declared, or None."""
    if mac.cf() is None:
        return None
    return mac.declare("accessibility", APPLICATION_SERVICES, _declare_ax)


def _declare_ax_front(lib: Any) -> None:
    mac.sig(lib.AXUIElementCreateApplication, _vp, ctypes.c_int32)
    mac.sig(lib.AXUIElementSetAttributeValue, ctypes.c_int32, _vp, _vp, _vp)
    mac.sig(lib.AXUIElementPerformAction, ctypes.c_int32, _vp, _vp)
    mac.sig(lib.AXValueGetValue, ctypes.c_bool, _vp, ctypes.c_uint32, _vp)


def _ax_front() -> Any:
    """The Accessibility API's functions a window is brought to the front by (`bring_to_front`), or None."""
    if _ax() is None:
        return None
    return mac.declare("accessibility-front", APPLICATION_SERVICES, _declare_ax_front)


def _declare_layer(lib: Any) -> None:
    size = ctypes.c_size_t
    mac.sig(lib.CGEventSourceButtonState, ctypes.c_bool, ctypes.c_int32, ctypes.c_uint32)
    mac.sig(lib.CGDataProviderCreateWithCFData, _vp, _vp)
    mac.sig(lib.CGDataProviderRelease, None, _vp)
    mac.sig(lib.CGImageCreate, _vp, size, size, size, size, size, _vp, ctypes.c_uint32, _vp, _vp, ctypes.c_bool,
            ctypes.c_int32)


def _layer_cg() -> Any:
    """CoreGraphics' functions the see-through layer asks (`capture.macos.layer`: the button's state, a picture made
    from its own pixels), or None."""
    if _cg() is None:
        return None
    return mac.declare("quartz-layer", CORE_GRAPHICS, _declare_layer)


def available() -> bool:
    """Whether the window server can be asked here: macOS, its CoreGraphics loaded."""
    return _cg() is not None


_keys: dict[str, int] = {}  # the window list's keys (CoreGraphics' CFString constants), read once


def _window_keys(lib: Any) -> dict[str, int]:
    if not _keys:
        _keys.update({name: mac.constant(lib, name) for name in WINDOW_KEYS})
    return _keys


# ------------------------------------------------------------------ the windows
def _window_of(lib: Any, keys: dict[str, int], entry: int) -> Window | None:
    """The window a dictionary of CGWindowListCopyWindowInfo's describes (None for one without a number)."""

    def number(key: str) -> int | float | None:
        return mac.number_of(mac.value_in(entry, keys[key]))

    def text(key: str) -> str | None:
        ref = mac.value_in(entry, keys[key])
        return mac.text_of(ref) if mac.kind_is(ref, "String") else None

    found = number("kCGWindowNumber")
    if not found:
        return None
    rect = CGRect()
    held = mac.value_in(entry, keys["kCGWindowBounds"])
    if not held or not lib.CGRectMakeWithDictionaryRepresentation(held, ctypes.byref(rect)):
        rect = CGRect()
    alpha = number("kCGWindowAlpha")
    return Window(int(found), int(number("kCGWindowLayer") or 0),
                  (rect.origin.x, rect.origin.y, rect.size.width, rect.size.height),
                  1.0 if alpha is None else float(alpha), int(number("kCGWindowOwnerPID") or 0),
                  text("kCGWindowOwnerName") or "", text("kCGWindowName"), bool(number("kCGWindowIsOnscreen")))


def window_list(option: int, relative: int = NULL_WINDOW) -> list[Window] | None:
    """The windows CGWindowListCopyWindowInfo lists for *option* (`ON_SCREEN`, `ABOVE`, ... with *relative*, a
    window's number), front to back as the window server orders them; None where the window server cannot be asked."""
    lib = _cg()
    if lib is None:
        return None
    keys = _window_keys(lib)
    listed = lib.CGWindowListCopyWindowInfo(option, relative)
    if not listed:
        return None
    try:
        return [w for w in (_window_of(lib, keys, entry) for entry in mac.items_of(listed)) if w is not None]
    finally:
        mac.release(listed)


def window(number: int) -> Window | None:
    """The window *number*, on the screen or not; None where it is gone (or the window server cannot be asked).
    Asked alone first (`INCLUDING`: one entry), its answer taken where the window is on the screen; else in the list
    of every window (`ALL`: off the screen too, minimised, on another Space, its program hidden) - Apple documents
    `INCLUDING` with the options of the windows on the screen, and its answer for a window off it is not promised:
    lest a window it does not list be taken for one that is gone, and lest its entry for one off the screen be taken
    as the window's (ci/linux-65: a side pane of the see-through layer not shown yet, at the level 4 AppKit gave it,
    came as one at the level 0 with bounds of 0 x 0 at 0, 0; the runs before had it at 4). That entry is kept where
    the longer list has none. A window off the screen or gone costs the longer list, once a look."""
    if not 0 < int(number) <= 0xFFFFFFFF:  # (a CGWindowID is 32 bits: Tk's own ids of its widgets are no window's)
        return None
    alone: Window | None = None
    for option in (INCLUDING, ALL):
        found = window_list(option, int(number) if option == INCLUDING else NULL_WINDOW)
        if found is None:
            return alone
        hit = next((w for w in found if w.number == int(number)), None)
        if hit is not None and (option == ALL or hit.onscreen):
            return hit
        alone = alone or hit
    return alone


# ------------------------------------------------------------------ pixels
def bgra_of_image(lib: Any, image: int) -> np.ndarray | None:
    """The pixels of the CGImage *image* (height, width, 4) in blue-green-red-alpha order, a copy of its own; None
    for a picture of another depth than 32 bits a pixel, or none."""
    width, height = lib.CGImageGetWidth(image), lib.CGImageGetHeight(image)
    row, bits = lib.CGImageGetBytesPerRow(image), lib.CGImageGetBitsPerPixel(image)
    if bits != 32 or width <= 0 or height <= 0 or row < width * 4:
        return None
    data = lib.CGDataProviderCopyData(lib.CGImageGetDataProvider(image))
    if not data:
        return None
    try:
        raw = mac.bytes_of(data)
    finally:
        mac.release(data)
    if len(raw) < row * (height - 1) + width * 4:
        return None
    if len(raw) < row * height:  # (the last row may end with its last pixel, without its padding)
        raw += bytes(row * height - len(raw))
    rows = np.frombuffer(raw, np.uint8, count=row * height).reshape(height, row)
    pixels = rows[:, : width * 4].reshape(height, width, 4)
    return np.ascontiguousarray(bgra_order(pixels, lib.CGImageGetBitmapInfo(image), lib.CGImageGetAlphaInfo(image)))


def srgb_pixels(lib: Any, image: int) -> np.ndarray | None:
    """The pixels of the CGImage *image* (height, width, 4) in blue-green-red-alpha order, its colours in sRGB: drawn
    again, pixel for pixel, into a bitmap of sRGB's (CoreGraphics converts from the picture's own colour space as it
    draws). CGWindowListCreateImage gives its pictures in the colour space of the display, whose values for the same
    colour differ from sRGB's on a display that is not sRGB's (Display P3: sRGB's (250, 50, 50) is about (230, 71, 62)
    there), while ScreenCaptureKit's frames are asked in sRGB (`capture.macos.stream`): so a capture's colours do not
    depend on the way it was taken. None where it cannot be drawn so (`bgra_of_image` then: the display's values)."""
    srgb = _srgb()
    if srgb is None:
        return None
    width, height = int(lib.CGImageGetWidth(image)), int(lib.CGImageGetHeight(image))
    if width <= 0 or height <= 0:
        return None
    draw, space = srgb
    out = np.zeros((height, width, 4), np.uint8)  # (the bitmap's own memory: rows from the top, 4 bytes a pixel)
    context = draw.CGBitmapContextCreate(out.ctypes.data, width, height, 8, width * 4, space,
                                         PREMULTIPLIED_FIRST | LITTLE_32)
    if not context:
        return None
    try:
        draw.CGContextSetBlendMode(context, BLEND_COPY)  # (the picture's pixels as they are, its alpha too)
        draw.CGContextSetInterpolationQuality(context, INTERPOLATION_NONE)  # (at its own size: nothing resampled)
        draw.CGContextDrawImage(context, CGRect(CGPoint(0.0, 0.0), CGSize(float(width), float(height))), image)
    finally:
        draw.CGContextRelease(context)
    return out


def _picture(bounds: CGRect, option: int, number: int, image_option: int) -> np.ndarray | None:
    make = _image_maker()
    if make is None:
        return None
    lib = _cg()
    image = make(bounds, option, number, image_option)
    if not image:
        return None
    try:
        pixels = srgb_pixels(lib, image)
        return pixels if pixels is not None else bgra_of_image(lib, image)
    finally:
        lib.CGImageRelease(image)


def window_image(number: int) -> np.ndarray | None:
    """The window *number*'s own pixels now (BGRA, in sRGB: `srgb_pixels`), all of its area without its shadow, at its
    display's backing scale, whatever lies over it; None where it gives none (gone, or CGWindowListCreateImage
    missing). Without the Screen Recording permission the picture of another program's window shows the desktop
    instead: the desktop asks the permission first (`screen_capture_allowed`)."""
    return _picture(RECT_NULL, INCLUDING, int(number), IMAGE_IGNORE_FRAMING | IMAGE_BEST)


def screen_image(x: float, y: float, width: float, height: float) -> np.ndarray | None:
    """The screen as it is shown in the rectangle (points), every window over it composed (BGRA in sRGB, at the best
    backing scale under it); None where it cannot be had."""
    return _picture(CGRect(CGPoint(x, y), CGSize(width, height)), ON_SCREEN, NULL_WINDOW, IMAGE_BEST)


# ------------------------------------------------------------------ the displays
def displays() -> list[Display] | None:
    """The active displays, the main one first; None where the window server cannot be asked."""
    lib = _cg()
    if lib is None:
        return None
    found = (ctypes.c_uint32 * MAX_DISPLAYS)()
    count = ctypes.c_uint32()
    if lib.CGGetActiveDisplayList(MAX_DISPLAYS, found, ctypes.byref(count)) != 0:
        return None
    out = []
    for number in found[: count.value]:
        r = lib.CGDisplayBounds(number)
        scale = 1.0
        mode = lib.CGDisplayCopyDisplayMode(number)
        if mode:
            try:
                points, pixels = lib.CGDisplayModeGetWidth(mode), lib.CGDisplayModeGetPixelWidth(mode)
                scale = pixels / points if points and pixels else 1.0
            finally:
                lib.CGDisplayModeRelease(mode)
        out.append(Display(int(number), (r.origin.x, r.origin.y, r.size.width, r.size.height), float(scale)))
    main = lib.CGMainDisplayID()
    out.sort(key=lambda d: d.number != main)
    return out


def _rect_sender() -> Any:
    """objc_msgSend for a method that gives a rectangle (NSRect: four doubles): on Apple silicon objc_msgSend itself,
    on an Intel processor objc_msgSend_stret (a structure this large comes back through memory there)."""
    runtime = mac.objc_runtime()
    name = "objc_msgSend" if osys.machine() == osys.ARM64 else "objc_msgSend_stret"
    address = ctypes.cast(getattr(runtime, name), _vp).value
    return ctypes.CFUNCTYPE(CGRect, _vp, _vp)(address)


def visible_frames() -> dict[int, Box] | None:
    """Each display's rectangle without the menu bar and the Dock (AppKit's ``NSScreen visibleFrame``), by its number,
    in the window server's space; None where AppKit cannot be asked."""
    if _cg() is None or mac.framework("AppKit") is None or mac.objc_runtime() is None:
        return None
    runtime = mac.objc_runtime()
    pool = runtime.objc_autoreleasePoolPush()
    try:
        screens = mac.send(_vp)(mac.objc_class("NSScreen"), mac.selector("screens"))
        if not screens:
            return None
        count = mac.send(ctypes.c_ulong)(screens, mac.selector("count"))
        key = mac.send(_vp, ctypes.c_char_p)(mac.objc_class("NSString"), mac.selector("stringWithUTF8String:"),
                                             b"NSScreenNumber")
        frame_of = _rect_sender()
        main_height = _cg().CGDisplayBounds(_cg().CGMainDisplayID()).size.height
        out: dict[int, Box] = {}
        for i in range(count):
            screen = mac.send(_vp, ctypes.c_ulong)(screens, mac.selector("objectAtIndex:"), i)
            described = mac.send(_vp)(screen, mac.selector("deviceDescription"))
            number = mac.send(_vp, _vp)(described, mac.selector("objectForKey:"), key) if described else None
            if not number:
                continue
            display = mac.send(ctypes.c_uint32)(number, mac.selector("unsignedIntValue"))
            seen = frame_of(screen, mac.selector("visibleFrame"))
            frame = (seen.origin.x, seen.origin.y, seen.size.width, seen.size.height)
            out[int(display)] = top_left_of(frame, main_height)
        return out
    finally:
        runtime.objc_autoreleasePoolPop(pool)


# ------------------------------------------------------------------ the pointer, the input, the front
def pointer() -> tuple[float, float] | None:
    """Where the pointer is (points); None where it cannot be asked."""
    lib = _cg()
    event = lib.CGEventCreate(None) if lib is not None else None
    if not event:
        return None
    try:
        at = lib.CGEventGetLocation(event)
        return float(at.x), float(at.y)
    finally:
        mac.release(event)


def window_number_at(x: float, y: float) -> int | None:
    """The number of the window a click at (*x*, *y*) would reach - the frontmost there that takes clicks: a window
    that lets every click through (TASlation's layer) is passed over (AppKit's ``NSWindow
    windowNumberAtPoint:belowWindowWithWindowNumber:``, which wants the point in AppKit's space); 0 for none, None
    where AppKit cannot be asked. Asked in TASlation's window's process, which has an application of AppKit's (Tk's).
    (In the tests' process, which has none - Tk is refused there -, it answered 0 on GitHub's macOS runner where the
    stand-in viewer lay under the point, ci/linux-26: tests/test_macos_layer.py asks it in the layer's child.)"""
    lib = _cg()
    if lib is None or mac.framework("AppKit") is None or mac.objc_runtime() is None:
        return None
    main_height = lib.CGDisplayBounds(lib.CGMainDisplayID()).size.height
    ask = mac.send(ctypes.c_long, CGPoint, ctypes.c_long)
    return int(ask(mac.objc_class("NSWindow"), mac.selector("windowNumberAtPoint:belowWindowWithWindowNumber:"),
                   CGPoint(x, main_height - y), 0))


def idle_seconds() -> float | None:
    """How long ago the last input came (a key, a button, the wheel, a move of the pointer: any), in seconds; None
    where it cannot be asked."""
    lib = _cg()
    if lib is None:
        return None
    return float(lib.CGEventSourceSecondsSinceLastEventType(COMBINED_SESSION, ANY_INPUT))


def screen_capture_allowed() -> bool | None:
    """Whether this program has the Screen Recording permission (``CGPreflightScreenCaptureAccess``: asked, no dialog
    shown); None off macOS."""
    lib = _cg()
    return bool(lib.CGPreflightScreenCaptureAccess()) if lib is not None else None


def accessibility_allowed() -> bool | None:
    """Whether this program has the Accessibility permission (``AXIsProcessTrusted``: no dialog shown); None off
    macOS."""
    ax = _ax()
    return bool(ax.AXIsProcessTrusted()) if ax is not None else None


PRIMARY_BUTTON = 0  # kCGMouseButtonLeft


def button_down() -> bool | None:
    """Whether the pointer's primary button is held down now (``CGEventSourceButtonState`` of the session: read only,
    nothing taken); None where it cannot be asked."""
    lib = _layer_cg()
    return bool(lib.CGEventSourceButtonState(COMBINED_SESSION, PRIMARY_BUTTON)) if lib is not None else None


def main_height() -> float | None:
    """The height in points of the main display (the one with the menu bar, whose top left corner is the origin of
    the window server's space): what turns a rectangle of AppKit's (origin at the bottom left) into the window
    server's and back (`top_left_of`); None where the window server cannot be asked."""
    lib = _cg()
    return float(lib.CGDisplayBounds(lib.CGMainDisplayID()).size.height) if lib is not None else None


def image_of(bgra: np.ndarray) -> int | None:
    """A CGImage of the picture *bgra* (premultiplied BGRA, height x width x 4: the layer's own pictures), a copy of
    its bytes in memory of CoreGraphics' - the picture may be drawn over at once -, its colours sRGB's (the frames'
    and so the lettering's); None where it cannot be made. Released with `release_image`."""
    lib, srgb, cf = _layer_cg(), _srgb(), mac.cf()
    if lib is None or srgb is None or cf is None:
        return None
    pixels = np.ascontiguousarray(bgra, np.uint8)
    if pixels.ndim != 3 or pixels.shape[2] != 4 or not pixels.shape[0] or not pixels.shape[1]:
        return None
    height, width = int(pixels.shape[0]), int(pixels.shape[1])
    data = cf.CFDataCreate(None, ctypes.c_char_p(pixels.ctypes.data), pixels.nbytes)  # (copied)
    if not data:
        return None
    try:
        provider = lib.CGDataProviderCreateWithCFData(data)
    finally:
        mac.release(data)  # (the provider keeps it)
    if not provider:
        return None
    try:
        image = lib.CGImageCreate(width, height, 8, 32, width * 4, srgb[1], PREMULTIPLIED_FIRST | LITTLE_32, provider,
                                  None, False, 0)
    finally:
        lib.CGDataProviderRelease(provider)
    return int(image) if image else None


def release_image(image: int | None) -> None:
    """A CGImage of `image_of` let go of."""
    lib = _cg()
    if image and lib is not None:
        lib.CGImageRelease(image)


AX_POINT, AX_SIZE = 1, 2  # kAXValueCGPointType, kAXValueCGSizeType
AX_SLACK_PT = 2.0  # an Accessibility window and the window server's are the same where their places differ so little


def _ax_copy(ax: Any, element: int, name: str) -> int | None:
    """The attribute *name* of the Accessibility element *element*, copied (to `mac.release`); None for none."""
    key = mac.cf_string(name)
    try:
        found = _vp()
        if ax.AXUIElementCopyAttributeValue(element, key, ctypes.byref(found)) != 0 or not found.value:
            return None
        return int(found.value)
    finally:
        mac.release(key)


def _ax_place(ax: Any, front: Any, element: int) -> Box | None:
    """(x, y, width, height) of the Accessibility window *element* (points, in the window server's space)."""
    position, size = _ax_copy(ax, element, "AXPosition"), _ax_copy(ax, element, "AXSize")
    try:
        at, extent = CGPoint(), CGSize()
        if not position or not size or not front.AXValueGetValue(position, AX_POINT, ctypes.byref(at)) or \
                not front.AXValueGetValue(size, AX_SIZE, ctypes.byref(extent)):
            return None
        return float(at.x), float(at.y), float(extent.width), float(extent.height)
    finally:
        mac.release(position)
        mac.release(size)


def same_place(a: Box, b: Box, slack: float = AX_SLACK_PT) -> bool:
    """Whether two places (x, y, width, height) are one window's: each edge within *slack* points."""
    return all(abs(float(p) - float(q)) <= slack for p, q in zip(a, b))


def bring_to_front(pid: int, bounds: Box | None = None) -> bool:
    """The application of the process *pid* made the one in front and its window at *bounds* (the window server's
    place of it) raised over its others, through the Accessibility API (``AXFrontmost``, ``AXRaise``: what a window
    manager does on macOS; no key and no click). Whether the application was made the one in front: False without the
    Accessibility permission (looked at, never requested), or where it cannot be asked."""
    ax, front = _ax(), _ax_front()
    if ax is None or front is None or not pid or not ax.AXIsProcessTrusted():
        return False
    app = front.AXUIElementCreateApplication(int(pid))
    if not app:
        return False
    try:
        ax.AXUIElementSetMessagingTimeout(app, AX_TIMEOUT_S)
        true = mac.constant(mac.cf(), "kCFBooleanTrue")
        name = mac.cf_string("AXFrontmost")
        try:
            done = front.AXUIElementSetAttributeValue(app, name, true) == 0
        finally:
            mac.release(name)
        windows = _ax_copy(ax, app, "AXWindows") if bounds is not None else None
        try:
            for element in mac.items_of(windows) if windows else []:
                place = _ax_place(ax, front, element)
                if place is not None and same_place(place, bounds):
                    action = mac.cf_string("AXRaise")
                    try:
                        front.AXUIElementPerformAction(element, action)
                    finally:
                        mac.release(action)
                    break
        finally:
            mac.release(windows)
        return done
    finally:
        mac.release(app)


@dataclass(frozen=True)
class AxWindow:
    """What `show_again` reads of one of an application's windows through the Accessibility API: whether it is
    minimised (``AXMinimized``), its place (x, y, width, height: points, the window server's space; None where it is
    not given) and its title ("" for none)."""

    minimised: bool
    place: Box | None
    title: str


def minimised_one(windows: Sequence[AxWindow], bounds: Box | None, title: str) -> int | None:
    """Which of an application's *windows* (`AxWindow`, in the Accessibility API's order) is the window server's
    minimised window at *bounds* titled *title* (`show_again`): of the minimised ones, the one at that place (a
    minimised window keeps the frame it had: `same_place`); else the one alone of that title; else the one alone
    minimised. None where none is told for sure - a window shown again that was not the one asked for would be another
    of the person's windows brought out of the Dock."""
    down = [i for i, w in enumerate(windows) if w.minimised]
    if bounds is not None:
        placed = [i for i in down if windows[i].place is not None and same_place(windows[i].place, bounds)]
        if placed:
            return placed[0]
    if title:
        named = [i for i in down if windows[i].title == title]
        if len(named) == 1:
            return named[0]
    return down[0] if len(down) == 1 else None


def _ax_set(front: Any, element: int, name: str, value: Any) -> bool:
    """The attribute *name* of the Accessibility element *element* set to the CoreFoundation value *value*; whether
    the application took it."""
    key = mac.cf_string(name)
    try:
        return front.AXUIElementSetAttributeValue(element, key, value) == 0
    finally:
        mac.release(key)


def _ax_flag(ax: Any, element: int, name: str) -> bool | None:
    """The boolean attribute *name* of *element* (None where it is not given)."""
    found = _ax_copy(ax, element, name)
    try:
        value = mac.number_of(found)
        return None if value is None else bool(value)
    finally:
        mac.release(found)


def _ax_title(ax: Any, element: int) -> str:
    found = _ax_copy(ax, element, "AXTitle")
    try:
        return mac.text_of(found) if found and mac.kind_is(found, "String") else ""
    finally:
        mac.release(found)


def show_again(pid: int, bounds: Box | None, title: str = "") -> bool:
    """The window of the process *pid* at *bounds* titled *title* (the window server's place and name of a window
    that is not on the screen) shown again through the Accessibility API, as a window manager does on macOS - no key,
    no click, the application not made the one in front: its application unhidden where it was hidden (``AXHidden``
    false: Hide, Command-H), the window taken out of the Dock where it was minimised (``AXMinimized`` false; which of
    its windows: `minimised_one`), then raised over the other windows (``AXRaise``, which brings a window to the front
    without the keys: `bring_to_front` raises the same way). Whether anything was asked of the application: False
    without the Accessibility permission (looked at, never requested), where it cannot be asked, and where it has no
    such window (one on another Space of the desktop is left there)."""
    ax, front = _ax(), _ax_front()
    if ax is None or front is None or not pid or not ax.AXIsProcessTrusted():
        return False
    app = front.AXUIElementCreateApplication(int(pid))
    if not app:
        return False
    try:
        ax.AXUIElementSetMessagingTimeout(app, AX_TIMEOUT_S)
        false = mac.constant(mac.cf(), "kCFBooleanFalse")
        asked = False
        if _ax_flag(ax, app, "AXHidden"):
            asked = _ax_set(front, app, "AXHidden", false)
        windows = _ax_copy(ax, app, "AXWindows")
        try:
            elements = mac.items_of(windows) if windows else []
            read = [AxWindow(bool(_ax_flag(ax, e, "AXMinimized")), _ax_place(ax, front, e), _ax_title(ax, e))
                    for e in elements]
            chosen = minimised_one(read, bounds, title)
            if chosen is not None:
                element = elements[chosen]
                asked = _ax_set(front, element, "AXMinimized", false) or asked
                action = mac.cf_string("AXRaise")
                try:
                    front.AXUIElementPerformAction(element, action)
                finally:
                    mac.release(action)
        finally:
            mac.release(windows)
        return asked
    finally:
        mac.release(app)


def front_pid() -> int:
    """The process of the application in front (the Accessibility API's focused application); 0 where it cannot be
    told - no Accessibility permission, or none in front."""
    ax = _ax()
    if ax is None:
        return 0
    system = ax.AXUIElementCreateSystemWide()
    if not system:
        return 0
    name = mac.cf_string(FOCUSED_APPLICATION)
    try:
        ax.AXUIElementSetMessagingTimeout(system, AX_TIMEOUT_S)
        found = _vp()
        if ax.AXUIElementCopyAttributeValue(system, name, ctypes.byref(found)) != 0 or not found.value:
            return 0
        try:
            pid = ctypes.c_int32()
            return int(pid.value) if ax.AXUIElementGetPid(found.value, ctypes.byref(pid)) == 0 else 0
        finally:
            mac.release(found.value)
    finally:
        mac.release(name)
        mac.release(system)
