"""The desktop on macOS (`taslation.capture.macos.desktop` with `quartz`, stage 3b of the port): what needs no window
server on every system - a picture's bytes in every layout CoreGraphics gives them, AppKit's rectangles turned into
the window server's, points and pixels, a window's display, the list's rule, the order's, the front window's - and the
desktop's every answer against a window server stood in (`FakeServer`: the windows, the displays and their visible
frames, the application in front, the pointer, the last input, the permission), and its answers where there is no
window server at all; and - on macOS with its window server, GitHub's macOS runner (the `mac_desktop` fixture of
tests/conftest.py, which tries the desktop's calls in a child Python first) - a stand-in viewer, a plain Tk window in a
process of its own, read as the viewer is: listed with its title, program and process, its places in points, its own
pixels at its display's backing scale under another window (the screen's picture judged where no window of the
runner's own lies: `SHADOW_PT`), minimised and shown again, the window in front, the displays. The suite's own process
opens no window on macOS (Cocoa wants each process's windows on its main thread: the stand-ins have theirs). Nothing is
sent to the window server but the stand-ins' own requests: no key, no click, no window of another program moved."""

from __future__ import annotations

import ctypes
import json
import logging
import os
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import mac_desktop_facts
from standins import BLUE, GREEN, RED, _close, _halves, _line, _until, start_child

from taslation.capture import CaptureError
from taslation.capture.macos import desktop, quartz, stream
from taslation.osys import macos as mac

TITLE = "Stand-in viewer 見本 ü – plain"
OWN = os.getpid()


# ------------------------------------------------------------------ on every system: what needs no window server
def _pixel(*values: int) -> np.ndarray:
    """One row of two pixels, each the four bytes *values* as a buffer holds them."""
    return np.array([[values, values]], np.uint8)


def test_a_picture_s_bytes_in_every_layout_coregraphics_gives_them():
    blue_green_red_alpha = [10, 20, 30, 7]
    little, big = quartz.LITTLE_32, 0
    first, last, none_first, none_last = 2, 1, 6, 5  # premultiplied first and last, the padding first and last
    as_is = _pixel(10, 20, 30, 7)
    same = quartz.bgra_order(as_is, little | 2, first)  # (B G R A in memory already: the very array)
    assert same is as_is
    assert quartz.bgra_order(_pixel(7, 10, 20, 30), little, last)[0, 0].tolist() == blue_green_red_alpha
    assert quartz.bgra_order(_pixel(7, 30, 20, 10), big, first)[0, 0].tolist() == blue_green_red_alpha
    assert quartz.bgra_order(_pixel(30, 20, 10, 7), big, last)[0, 0].tolist() == blue_green_red_alpha
    padded = _pixel(10, 20, 30, 7)
    opaque = quartz.bgra_order(padded, little, none_first)  # (the padding byte made 255, in a copy)
    assert opaque[0, 1].tolist() == [10, 20, 30, 255] and padded[0, 0, 3] == 7
    assert quartz.bgra_order(_pixel(30, 20, 10, 0), big, none_last)[0, 0].tolist() == [10, 20, 30, 255]


def test_a_picture_s_rows_are_read_whatever_their_padding(monkeypatch):
    rows = np.zeros((2, 16), np.uint8)  # 3 pixels of 4 bytes a row, 4 bytes of padding; the last row's not given
    rows[0, 0:4] = [10, 20, 30, 255]
    rows[1, 8:12] = [40, 50, 60, 255]
    raw = rows.tobytes()[:28]
    released: list[int] = []
    monkeypatch.setattr(mac, "bytes_of", lambda data: raw)
    monkeypatch.setattr(mac, "release", released.append)
    facts = {"CGImageGetWidth": 3, "CGImageGetHeight": 2, "CGImageGetBytesPerRow": 16, "CGImageGetBitsPerPixel": 32,
             "CGImageGetBitmapInfo": quartz.LITTLE_32 | 2, "CGImageGetAlphaInfo": 2}
    lib = SimpleNamespace(**{name: (lambda value: lambda image: value)(value) for name, value in facts.items()},
                          CGImageGetDataProvider=lambda image: 5, CGDataProviderCopyData=lambda provider: 6)
    pixels = quartz.bgra_of_image(lib, 99)
    assert pixels.shape == (2, 3, 4) and pixels.flags.c_contiguous and released == [6]
    assert pixels[0, 0].tolist() == [10, 20, 30, 255] and pixels[1, 2].tolist() == [40, 50, 60, 255]
    facts["CGImageGetBitsPerPixel"] = 64  # (a picture of 16 bits a channel: none)
    lib = SimpleNamespace(**{name: (lambda value: lambda image: value)(value) for name, value in facts.items()})
    assert quartz.bgra_of_image(lib, 99) is None


def test_a_picture_is_drawn_again_in_srgb_pixel_for_pixel(monkeypatch):
    """CGWindowListCreateImage's pictures (the display's colour space) drawn again into a bitmap of sRGB's, the
    colours ScreenCaptureKit's frames are asked in: blue-green-red-alpha in memory, at the picture's own size, copied
    and not blended, nothing resampled; where that cannot be, the display's values as they came."""
    drawn = np.arange(2 * 3 * 4, dtype=np.uint8).reshape(2, 3, 4)
    held: dict = {}

    def create(data, width, height, bits, row, space, info):
        held.update(data=data, made=(width, height, bits, row, space, info))
        return held.get("context", 7)

    def draw(context, rect, image):
        held["rect"] = (rect.origin.x, rect.origin.y, rect.size.width, rect.size.height, image)
        ctypes.memmove(held["data"], drawn.tobytes(), drawn.nbytes)  # (CoreGraphics draws into the memory it got)

    lib = SimpleNamespace(CGBitmapContextCreate=create, CGContextDrawImage=draw,
                          CGContextSetBlendMode=lambda context, mode: held.__setitem__("blend", mode),
                          CGContextSetInterpolationQuality=lambda context, q: held.__setitem__("quality", q),
                          CGContextRelease=lambda context: held.__setitem__("released", context))
    picture = SimpleNamespace(CGImageGetWidth=lambda image: 3, CGImageGetHeight=lambda image: 2)
    monkeypatch.setattr(quartz, "_srgb", lambda: (lib, 55))
    pixels = quartz.srgb_pixels(picture, 99)
    assert pixels.shape == (2, 3, 4) and pixels.tolist() == drawn.tolist()
    assert held["made"] == (3, 2, 8, 12, 55, quartz.PREMULTIPLIED_FIRST | quartz.LITTLE_32)
    assert held["rect"] == (0.0, 0.0, 3.0, 2.0, 99) and held["released"] == 7
    assert held["blend"] == quartz.BLEND_COPY and held["quality"] == quartz.INTERPOLATION_NONE
    held["context"] = 0  # (no bitmap made)
    assert quartz.srgb_pixels(picture, 99) is None
    monkeypatch.setattr(quartz, "_srgb", lambda: None)  # (no sRGB here)
    assert quartz.srgb_pixels(picture, 99) is None
    released: list[int] = []
    monkeypatch.setattr(quartz, "_image_maker", lambda: lambda bounds, option, number, image_option: 42)
    monkeypatch.setattr(quartz, "_cg", lambda: SimpleNamespace(CGImageRelease=released.append))
    monkeypatch.setattr(quartz, "bgra_of_image", lambda lib, image: "the display's values")
    assert quartz.window_image(5) == "the display's values" and released == [42]
    monkeypatch.setattr(quartz, "srgb_pixels", lambda lib, image: "in sRGB")
    assert quartz.screen_image(0, 0, 10, 10) == "in sRGB" and released == [42, 42]


def test_a_window_the_lone_question_leaves_out_is_looked_for_among_all_of_them(monkeypatch):
    """A window asked alone that the window server does not list so, or lists off the screen (what it answers then is
    not promised), is looked for in the list of all windows: taken from there, else as listed alone, else gone."""
    away = _window(18, (200, 200, 400, 300), pid=507, owner="Books", name="Minimised", onscreen=False)
    asked: list[tuple[int, int]] = []

    def window_list(option, relative=0):
        asked.append((option, relative))
        return [] if option == quartz.INCLUDING else [_window(11), away]

    monkeypatch.setattr(quartz, "window_list", window_list)
    assert quartz.window(18) == away and asked == [(quartz.INCLUDING, 18), (quartz.ALL, quartz.NULL_WINDOW)]
    asked.clear()
    assert quartz.window(99) is None and len(asked) == 2  # (gone: in neither)
    shown = _window(18, (200, 200, 400, 300), pid=507, owner="A viewer", name="Shown")
    monkeypatch.setattr(quartz, "window_list", lambda option, relative=0: asked.append((option, relative)) or [shown])
    asked.clear()
    assert quartz.window(18) == shown and asked == [(quartz.INCLUDING, 18)]  # (listed alone, on the screen: asked once)
    # (listed alone off the screen: that answer is not promised - ci/linux-65, a pane not shown yet at the level 0 with
    # bounds of 0 x 0 -, so the longer list's entry is taken; the lone one where the longer list has none)
    blank = _window(18, (0, 0, 0, 0), pid=507, owner="A viewer", name="Minimised", onscreen=False)
    lists = {quartz.INCLUDING: [blank], quartz.ALL: [_window(11), away]}
    monkeypatch.setattr(quartz, "window_list", lambda option, relative=0: asked.append((option, relative)) or
                        lists[option])
    asked.clear()
    assert quartz.window(18) == away and asked == [(quartz.INCLUDING, 18), (quartz.ALL, quartz.NULL_WINDOW)]
    lists[quartz.ALL] = [_window(11)]
    assert quartz.window(18) == blank
    lists[quartz.ALL] = None
    assert quartz.window(18) == blank  # (the longer list not given: the lone answer)
    monkeypatch.setattr(quartz, "window_list", lambda option, relative=0: None)
    assert quartz.window(18) is None  # (no window server)


def test_appkit_s_rectangles_points_and_pixels():
    assert quartz.top_left_of((0, 75, 1440, 800), 900) == (0, 25, 1440, 800)  # (a visible frame above the Dock)
    assert quartz.top_left_of((1440, 0, 1920, 1080), 900) == (1440, -180, 1920, 1080)  # (a taller display beside it)
    assert quartz.pixels_of((800, 600), 2.0) == (1600, 1200) and quartz.pixels_of((333.3, 10), 1.5) == (500, 15)
    assert quartz.rect_of((10.4, 20.6, 100.2, 50.5)) == (10, 21, 111, 71)
    assert quartz.intersection((0, 0, 10, 10), (5, 5, 20, 20)) == (5, 5, 10, 10)
    assert quartz.intersection((0, 0, 10, 10), (10, 0, 20, 10)) is None


def test_a_window_s_display_is_the_one_holding_most_of_it_else_the_nearest():
    main, side = quartz.Display(1, (0, 0, 1440, 900), 2.0), quartz.Display(2, (1440, 0, 1920, 1080), 1.0)
    assert quartz.display_for((100, 50, 800, 600), [main, side]) is main
    assert quartz.display_for((1300, 100, 400, 300), [main, side]) is side  # (140 points on the main one, 260 beside)
    assert quartz.display_for((5000, 100, 10, 10), [main, side]) is side  # (on none: the nearest)
    assert quartz.display_for((100, 50, 800, 600), []) is None


def _window(number: int, bounds=(100, 50, 800, 600), *, layer: int = 0, alpha: float = 1.0, pid: int = 501,
            owner: str = "Google Chrome", name: str | None = "A tab", onscreen: bool = True) -> quartz.Window:
    return quartz.Window(number, layer, tuple(float(v) for v in bounds), alpha, pid, owner, name, onscreen)


def test_the_list_s_rule_and_the_order_s():
    assert desktop.listed(_window(1))
    assert not desktop.listed(_window(1, name=None))  # (its title withheld: no Screen Recording permission)
    assert not desktop.listed(_window(1, name=""))
    assert not desktop.listed(_window(1, layer=24))  # (the menu bar)
    assert not desktop.listed(_window(1, alpha=0.0)) and not desktop.listed(_window(1, onscreen=False))
    assert not desktop.listed(_window(1, (0, 0, 0, 10)))
    assert desktop.counts_over(_window(1), opaque=True) and desktop.counts_over(_window(1, layer=19), opaque=True)
    assert desktop.counts_over(_window(1, alpha=0.5), opaque=False) and not desktop.counts_over(_window(1, alpha=0.5),
                                                                                                opaque=True)
    assert not desktop.counts_over(_window(1, layer=20), opaque=False)  # (the Dock lies over nothing)
    assert not desktop.counts_over(_window(1, alpha=0.0), opaque=False)
    for title in desktop.LAYER_TITLES:  # (the see-through layer's own windows let the viewer show through)
        assert not desktop.counts_over(_window(1, layer=3, pid=OWN, name=title), opaque=False)
        assert desktop.counts_over(_window(1, layer=3, pid=OWN + 1, name=title), opaque=False)  # (another process's)
        assert not desktop.counts_over(_window(1, layer=3, pid=77, name=title), False, own_pid=77)
    assert desktop.counts_over(_window(1, layer=3, pid=OWN, name="TASlation"), opaque=False)  # (a dialog of its own)


def test_the_front_window_is_the_first_ordinary_one_of_the_application_in_front():
    windows = [_window(15, layer=24, pid=1), _window(19, layer=3, pid=502), _window(13, pid=OWN),
               _window(11, pid=501), _window(12, pid=502)]
    assert desktop.front_window_of(windows, 502) == 12  # (its panel is no window in front)
    assert desktop.front_window_of(windows, 0) == 13  # (not told: the frontmost ordinary window of any)
    assert desktop.front_window_of(windows, 777) == 0


def test_a_program_s_name_is_its_executable_s(monkeypatch):
    monkeypatch.setattr(mac, "program_of", lambda pid: {7: "/Applications/Some Reader.app/Contents/MacOS/Reader",
                                                         8: None}.get(pid))
    assert desktop.program_name(7) == "reader" and desktop.program_name(8) == "" and desktop.program_name(0) == ""


# ------------------------------------------------------------------ on every system: a window server stood in
class FakeServer:
    """The window server as `quartz` asks it, stood in: *windows* front to back (`window_list`'s order), the displays,
    their visible frames, the application in front, the pointer and the window under it, the seconds since the last
    input, the Screen Recording permission, and a window's picture (BGRA, the window's points at its display's
    scale, its first pixel blue 10, green 20, red 30)."""

    def __init__(self) -> None:
        self.windows = [
            _window(15, (0, 0, 1440, 25), layer=24, pid=1, owner="Window Server", name="Menubar"),
            _window(16, (0, 825, 1440, 75), layer=20, pid=2, owner="Dock", name="Dock"),
            _window(19, (850, 600, 200, 150), layer=3, alpha=0.9, pid=503, owner="Notes", name="Floating"),
            _window(13, (1000, 700, 300, 150), pid=OWN, owner="Python", name="TASlation"),
            _window(11, (100, 50, 800, 600), pid=501, owner="Google Chrome", name="Reader tab"),
            _window(12, (0, 25, 300, 200), pid=502, owner="Finder", name="Downloads"),
            _window(14, (400, 400, 200, 200), pid=504, owner="Mail", name=None),
            _window(17, (300, 300, 100, 100), alpha=0.0, pid=505, owner="Ghost", name="ghost"),
            _window(20, (1500, 100, 400, 300), pid=506, owner="Preview", name="On the side"),
        ]
        self.away = [_window(18, (200, 200, 400, 300), pid=507, owner="Books", name="Minimised", onscreen=False)]
        self.displays = [quartz.Display(1, (0, 0, 1440, 900), 2.0), quartz.Display(2, (1440, 0, 1920, 1080), 1.0)]
        self.visible = {1: (0, 25, 1440, 800), 2: (1440, 0, 1920, 1080)}
        self.front, self.at, self.hit, self.idle, self.allowed = 502, (150.0, 100.0), 11, 2.0, True
        self.pictures: list[int] = []

    def window_list(self, option: int, relative: int = 0):
        if option & quartz.INCLUDING:
            return [w for w in self.windows + self.away if w.number == relative]
        if option & quartz.ABOVE:
            numbers = [w.number for w in self.windows]
            return self.windows[: numbers.index(relative)] if relative in numbers else []
        return list(self.windows)

    def window_image(self, number: int):
        self.pictures.append(number)
        w = quartz.window(number)
        if w is None:
            return None
        width, height = quartz.pixels_of(w.bounds[2:], quartz.display_for(w.bounds, self.displays).scale)
        pixels = np.zeros((height, width, 4), np.uint8)
        pixels[0, 0] = [10, 20, 30, 255]
        return pixels

    def screen_image(self, x, y, width, height):
        return np.full((int(height) * 2, int(width) * 2, 4), 200, np.uint8)


@pytest.fixture
def server(monkeypatch) -> FakeServer:
    s = FakeServer()
    monkeypatch.setattr(quartz, "available", lambda: True)
    monkeypatch.setattr(quartz, "window_list", s.window_list)
    monkeypatch.setattr(quartz, "displays", lambda: list(s.displays))
    monkeypatch.setattr(quartz, "visible_frames", lambda: dict(s.visible))
    monkeypatch.setattr(quartz, "front_pid", lambda: s.front)
    monkeypatch.setattr(quartz, "pointer", lambda: s.at)
    monkeypatch.setattr(quartz, "window_number_at", lambda x, y: s.hit)
    monkeypatch.setattr(quartz, "idle_seconds", lambda: s.idle)
    monkeypatch.setattr(quartz, "screen_capture_allowed", lambda: s.allowed)
    monkeypatch.setattr(quartz, "window_image", s.window_image)
    monkeypatch.setattr(quartz, "screen_image", s.screen_image)
    monkeypatch.setattr(stream, "latest", lambda hwnd, timeout=0.0: None)  # (no frames: the picture now)
    monkeypatch.setattr(mac, "program_of", lambda pid: f"/Applications/P{pid}.app/Contents/MacOS/Program{pid}")
    monkeypatch.setattr(desktop, "_last_frame", None)
    monkeypatch.setattr(desktop, "_said_withheld", [False])
    return s


def test_the_list_holds_the_titled_ordinary_windows_on_the_screen_largest_first(server):
    listed = desktop.list_windows()
    assert [w.hwnd for w in listed] == [11, 20, 12]  # (800 x 600, 400 x 300, 300 x 200 points)
    reader = listed[0]
    assert (reader.title, reader.class_name, reader.pid, reader.rect) == ("Reader tab", "Google Chrome", 501,
                                                                         (100, 50, 900, 650))
    assert reader.program == "program501"
    assert [w.hwnd for w in desktop.list_windows(include_own=True)] == [11, 20, 12, 13]
    assert desktop.find_window("reader tab").hwnd == 11 and desktop.find_window("nothing such") is None
    assert [w.hwnd for w in desktop.match_windows("downloads")] == [12]
    assert [w.hwnd for w in desktop.match_windows("taslation", listed)] == []  # (its own: not in the list given)


def test_a_window_s_title_class_process_and_states(server):
    assert desktop.window_title(11) == "Reader tab" and desktop.window_class(11) == "Google Chrome"
    assert desktop.window_pid(11) == 501 and desktop.window_title(14) == ""  # (withheld)
    assert desktop.window_exists(18) and desktop.window_minimised(18) and not desktop.window_shown(18)
    assert desktop.visible_rect(18) is None and desktop.window_rect(18) == (200, 200, 600, 500)
    assert desktop.window_shown(11) and not desktop.window_minimised(11) and not desktop.window_shown(17)
    for gone in (0, 99, -3, None, "x", 1 << 40):  # (none; gone; no window's number; Tk's id of a widget)
        assert not desktop.window_exists(gone) and desktop.window_pid(gone) == 0 and desktop.window_class(gone) == ""
    with pytest.raises(CaptureError):
        desktop.window_rect(99)


def test_a_window_s_places_in_points_and_its_display(server):
    assert desktop.window_rect(11) == (100, 50, 900, 650) == desktop.visible_rect(11)
    assert desktop.client_rect_on_screen(11) == (100, 50, 800, 600)  # (all of it: the title bar is the window's own)
    assert desktop.monitor_rect(11) == (0, 0, 1440, 900) and desktop.work_area(11) == (0, 25, 1440, 825)
    assert desktop.monitor_rect(20) == (1440, 0, 3360, 1080) == desktop.work_area(20)
    assert desktop.backing_scale(11) == 2.0 and desktop.backing_scale(20) == 1.0 and desktop.backing_scale(99) == 1.0
    assert desktop.monitor_rect(99) is None and desktop.work_area(99) is None and desktop.screen_dpi() is None
    server.visible = {}  # (AppKit not asked: the display's whole rectangle)
    assert desktop.work_area(11) == (0, 0, 1440, 900)


def test_a_window_filling_its_work_area_or_its_display(server):
    server.windows.append(_window(21, (0, 25, 1440, 800), pid=508, name="Filled"))
    server.windows.append(_window(22, (0, 0, 1440, 900), pid=509, name="Full screen"))
    assert desktop.window_maximised(21) and not desktop.is_fullscreen(21)
    assert desktop.is_fullscreen(22) and desktop.window_maximised(22)
    assert not desktop.window_maximised(11) and not desktop.is_fullscreen(11)
    assert not desktop.window_maximised(18) and not desktop.is_fullscreen(18)  # (not on the screen)


def test_the_capture_is_the_window_s_picture_at_its_display_s_scale(server):
    image = desktop.capture_window(11)
    assert image.mode == "RGB" and image.size == (1600, 1200)  # (800 x 600 points at 2 pixels a point)
    assert image.getpixel((0, 0)) == (30, 20, 10) and server.pictures == [11]
    assert desktop.captured_frame(11) is None  # (no frame of the stream: the picture now)
    assert desktop.capture_window(20).size == (400, 300)  # (the side display: 1 pixel a point)
    shown = desktop.capture_screen_rect(10, 20, 30, 40)
    assert shown.size == (60, 80) and shown.getpixel((0, 0)) == (200, 200, 200)
    with pytest.raises(CaptureError) as gone:
        desktop.capture_window(99)
    assert gone.value.message.code == "viewer.gone"
    with pytest.raises(CaptureError) as away:
        desktop.capture_window(18)
    assert away.value.message.code == "viewer.no_area"
    with pytest.raises(CaptureError):
        desktop.capture_screen_rect(0, 0, 0, 10)


def test_without_the_screen_recording_permission_the_permission_is_named(server, caplog):
    server.allowed = False
    assert desktop.missing_permissions() == (desktop.SCREEN_RECORDING,)
    with caplog.at_level(logging.WARNING, logger=desktop.__name__):
        desktop.list_windows()
        desktop.list_windows()
    said = [r.getMessage() for r in caplog.records if desktop.SCREEN_RECORDING in r.getMessage()]
    assert len(said) == 1  # (once)
    with pytest.raises(CaptureError) as refused:
        desktop.capture_window(11)
    assert refused.value.message.code == "viewer.api_failed"
    assert desktop.SCREEN_RECORDING in refused.value.message.params["call"] and server.pictures == []
    assert desktop.capture_window(13).size == (600, 300)  # (TASlation's own window: its pixels are its own)
    server.allowed = True
    assert desktop.missing_permissions() == ()


def test_the_capture_is_cut_from_the_stream_s_frame_of_the_window_s_size(server, monkeypatch):
    from taslation.capture import wgc

    pixels = np.zeros((1200, 1600, 4), np.uint8)
    pixels[..., 2] = 250  # (red)
    frames = [wgc.Frame(np.zeros((600, 800, 4), np.uint8), 4), wgc.Frame(pixels, 5)]
    asked: list[tuple] = []
    monkeypatch.setattr(stream, "latest", lambda hwnd, timeout=0.0: frames[0])

    def restart(hwnd, size):
        asked.append((hwnd, size))
        frames.pop(0)
        return True

    monkeypatch.setattr(stream, "restart", restart)
    monkeypatch.setattr(stream, "fitted", lambda hwnd, size: asked.append(("fitted", hwnd, size)))
    image = desktop.capture_window(11)  # (a frame of the old size: the stream made anew, its next frame taken)
    assert image.size == (1600, 1200) and image.getpixel((5, 5)) == (250, 0, 0)
    assert asked == [(11, (1600, 1200)), ("fitted", 11, (1600, 1200))] and server.pictures == []
    assert desktop.captured_frame(11) is frames[0] and desktop.captured_frame(12) is None
    assert np.array_equal(np.asarray(desktop.frame_image(11, frames[0])), np.asarray(image))
    assert desktop.frame_image(11, wgc.Frame(np.zeros((10, 10, 4), np.uint8), 6)) is None  # (another size)
    assert desktop.fresh_frame(11, 4) and not desktop.fresh_frame(11, 5) and not desktop.fresh_frame(99, 0)


def test_the_window_in_front_and_whose_it_is(server):
    assert desktop.foreground_window() == 12  # (the application in front's frontmost ordinary window)
    server.front = 0  # (no Accessibility permission: the frontmost ordinary window of any)
    assert desktop.foreground_window() == 13
    assert desktop.foreground_owner(11, 11) == "viewer" and desktop.foreground_owner(13, 11) == "own"
    assert desktop.foreground_owner(12, 11) == "other" and desktop.foreground_owner(0, 11) == "other"
    assert desktop.foreground_owner(99, 11) == "other"
    noted = desktop.fronted(11)
    assert (noted.hwnd, noted.pid, noted.root, noted.owner, noted.own_class) == (11, 501, 11, 11, "")
    assert desktop.fronted(13).own_class == "Python" and desktop.fronted(99).pid == 0
    assert desktop.front_facts(11) == (501, (11,)) and desktop.front_facts(0) == (0, ())


def test_the_viewer_given_the_foreground_by_the_accessibility_api_else_appkit_s_request(server, monkeypatch):
    """`give_foreground` (at a press on the see-through layer while another program is in front): the Accessibility
    API asked to make the viewer's application the one in front and raise the window at its bounds; without that
    permission AppKit's request that the application come to the front; nothing for a window gone or off the screen,
    nor for one in front already. With *wait*, whether it came in front within GIVE_WAIT_S."""
    asked: list = []
    allowed = {"ax": True, "appkit": True}

    def bring(pid, bounds=None):
        asked.append(("ax", pid, bounds))
        if allowed["ax"]:
            server.front = pid
        return allowed["ax"]

    monkeypatch.setattr(quartz, "bring_to_front", bring)
    monkeypatch.setattr(desktop, "_activate", lambda pid: asked.append(("appkit", pid)) or allowed["appkit"])
    monkeypatch.setattr(desktop, "GIVE_WAIT_S", 0.05)
    assert desktop.foreground_window() == 12
    assert desktop.give_foreground(11, wait=False) and asked == [("ax", 501, (100.0, 50.0, 800.0, 600.0))]
    assert desktop.foreground_window() == 11
    assert desktop.give_foreground(11) and len(asked) == 1  # (in front already: nothing asked)
    server.front, allowed["ax"] = 502, False  # (no Accessibility permission: AppKit's request, which macOS may refuse)
    asked.clear()
    assert desktop.give_foreground(11, wait=False) and asked == [("ax", 501, (100.0, 50.0, 800.0, 600.0)),
                                                                   ("appkit", 501)]
    assert not desktop.give_foreground(11)  # (asked, but it did not come in front within the wait)
    allowed["appkit"] = False
    assert not desktop.give_foreground(11, wait=False)
    asked.clear()
    assert not desktop.give_foreground(18) and not desktop.give_foreground(99) and not desktop.give_foreground(0)
    assert asked == []  # (minimised, gone, none: left so)


def test_a_minimised_viewer_shown_again_through_the_accessibility_api(server, monkeypatch):
    """`unminimise_window` (Show viewer; a viewer chosen while it is in the Dock): the window server's minimised window
    asked of its application through the Accessibility API by its process, place and title (`quartz.show_again`),
    then waited for on the screen; nothing for a window on the screen, gone or none, and False where nothing could be
    asked (no permission) or it did not come back within SHOW_WAIT_S (another Space). TASlation's window (*below*) is
    not asked for: macOS puts no program's window under another's."""
    asked: list = []
    answer = {"asked": True, "comes": True}

    def show_again(pid, bounds, title=""):
        asked.append((pid, bounds, title))
        if answer["comes"]:
            server.away[0] = _window(18, (200, 200, 400, 300), pid=507, owner="Books", name="Minimised")
        return answer["asked"]

    monkeypatch.setattr(quartz, "show_again", show_again)
    monkeypatch.setattr(desktop, "SHOW_WAIT_S", 0.05)
    assert desktop.unminimise_window(18, below=13)
    assert asked == [(507, (200.0, 200.0, 400.0, 300.0), "Minimised")] and desktop.window_shown(18)
    asked.clear()
    assert not desktop.unminimise_window(18) and asked == []  # (on the screen now: nothing asked)
    assert not desktop.unminimise_window(11) and not desktop.unminimise_window(99) and not desktop.unminimise_window(0)
    assert asked == []
    server.away[0] = _window(18, (200, 200, 400, 300), pid=507, owner="Books", name=None, onscreen=False)
    answer["comes"] = False  # (asked, but it stays off the screen: on another Space)
    assert not desktop.unminimise_window(18) and asked == [(507, (200.0, 200.0, 400.0, 300.0), "")]
    answer["asked"] = False  # (nothing could be asked: no Accessibility permission)
    assert not desktop.unminimise_window(18) and len(asked) == 2
    from taslation import capture

    if quartz.osys.family() == quartz.osys.MACOS:  # (the seam gives it on macOS, Windows' own elsewhere)
        assert capture.unminimise_window is desktop.unminimise_window


def test_which_of_an_application_s_windows_is_the_minimised_one():
    """`quartz.minimised_one`: of the minimised ones, the one at the window server's place of the window; else the
    one alone of its title; else the one alone minimised; never a guess between several."""
    at = (200.0, 200.0, 400.0, 300.0)
    shown = quartz.AxWindow(False, at, "Reader")  # (on the screen at that very place: not the one)
    other = quartz.AxWindow(True, (0.0, 0.0, 300.0, 200.0), "Downloads")
    placed = quartz.AxWindow(True, (201.0, 199.0, 400.0, 301.0), "Reader")  # (within AX_SLACK_PT)
    assert quartz.minimised_one([shown, other, placed], at, "Reader") == 2
    unplaced = quartz.AxWindow(True, None, "Reader")
    assert quartz.minimised_one([shown, other, unplaced], at, "Reader") == 2  # (by its title)
    assert quartz.minimised_one([shown, other, unplaced], at, "") is None  # (two minimised, nothing to tell them)
    assert quartz.minimised_one([shown, other, unplaced, unplaced], at, "Reader") is None
    assert quartz.minimised_one([shown, unplaced], None, "") == 1  # (the one alone minimised)
    assert quartz.minimised_one([shown], at, "Reader") is None and quartz.minimised_one([], at, "Reader") is None


def test_showing_again_asks_the_application_through_the_accessibility_api(monkeypatch):
    """`quartz.show_again` on the Accessibility API stood in: a hidden application unhidden, the minimised window of
    its place taken out of the Dock and raised - nothing set true, the application never made the one in front
    (``AXFrontmost`` untouched) -, every value it copied released; nothing without the permission."""
    elements = {"app": {"AXHidden": 1, "AXWindows": ["w1", "w2"]},
                "w1": {"AXMinimized": 0, "AXPosition": (0.0, 0.0), "AXSize": (300.0, 200.0), "AXTitle": "Other"},
                "w2": {"AXMinimized": 1, "AXPosition": (200.0, 200.0), "AXSize": (400.0, 300.0), "AXTitle": "Reader"}}
    handles: dict[int, object] = {}
    copied: list[int] = []
    released: list[int] = []
    done: list[tuple] = []
    trusted = [True]

    def handle(value) -> int:
        handles[len(handles) + 1000] = value
        return len(handles) + 999

    class Ax:
        def AXIsProcessTrusted(self):
            return trusted[0]

        def AXUIElementSetMessagingTimeout(self, element, seconds):
            done.append(("timeout", handles[element], seconds))

        def AXUIElementCopyAttributeValue(self, element, key, out):
            value = elements.get(handles[element], {}).get(handles[key])
            if value is None:
                return -25212  # kAXErrorNoValue
            out._obj.value = handle(("value", handles[key], value))
            copied.append(out._obj.value)
            return 0

    class Front:
        def AXUIElementCreateApplication(self, pid):
            done.append(("application", pid))
            return handle("app")

        def AXUIElementSetAttributeValue(self, element, key, value):
            done.append(("set", handles[element], handles[key], value))
            return 0

        def AXUIElementPerformAction(self, element, action):
            done.append(("action", handles[element], handles[action]))
            return 0

        def AXValueGetValue(self, value, kind, out):
            point = handles[value][2]
            target = out._obj
            if kind == quartz.AX_POINT:
                target.x, target.y = point
            else:
                target.width, target.height = point
            return True

    monkeypatch.setattr(quartz, "_ax", lambda: Ax())
    monkeypatch.setattr(quartz, "_ax_front", lambda: Front())
    monkeypatch.setattr(mac, "cf", lambda: object())
    monkeypatch.setattr(mac, "constant", lambda lib, name: {"kCFBooleanFalse": "false"}[name])
    monkeypatch.setattr(mac, "cf_string", handle)
    monkeypatch.setattr(mac, "release", lambda ref: released.append(ref) if ref else None)
    monkeypatch.setattr(mac, "number_of", lambda ref: handles[ref][2] if ref else None)
    monkeypatch.setattr(mac, "kind_is", lambda ref, kind: kind == "String" and isinstance(handles[ref][2], str))
    monkeypatch.setattr(mac, "text_of", lambda ref: handles[ref][2])
    monkeypatch.setattr(mac, "items_of", lambda ref: [handle(name) for name in handles[ref][2]])
    assert quartz.show_again(507, (200.0, 200.0, 400.0, 300.0), "Reader")
    sets = [d for d in done if d[0] in ("set", "action")]
    assert sets == [("set", "app", "AXHidden", "false"), ("set", "w2", "AXMinimized", "false"),
                    ("action", "w2", "AXRaise")]
    assert ("application", 507) in done and all(d[2] != "AXFrontmost" for d in sets)
    assert set(copied) <= set(released)  # (every copied value let go of)
    done.clear()
    elements["app"]["AXHidden"] = 0
    elements["w2"]["AXMinimized"] = 0  # (nothing minimised, nothing hidden: nothing asked)
    assert not quartz.show_again(507, (200.0, 200.0, 400.0, 300.0), "Reader")
    assert [d for d in done if d[0] in ("set", "action")] == []
    trusted[0] = False
    done.clear()
    assert not quartz.show_again(507, (200.0, 200.0, 400.0, 300.0), "Reader") and done == []


def test_the_window_under_the_pointer(server):
    assert desktop.window_at_pointer() == 11
    server.hit = None  # (AppKit not asked: the frontmost window there)
    assert desktop.window_at_pointer() == 11
    server.at = (1100, 750)
    assert desktop.window_at_pointer() == 13
    server.at = None
    assert desktop.window_at_pointer() == 0


def test_the_windows_over_one_by_their_levels(server):
    assert desktop.windows_over(11) == [(1000, 700, 1300, 850), (850, 600, 1050, 750)]  # (the nearest first)
    assert desktop.windows_over(11, opaque=True) == [(1000, 700, 1300, 850)]  # (the panel lets the window show)
    assert desktop.behind_others(11) and not desktop.covered_by_opaque(11) and not desktop.fully_covered(11)
    assert desktop.windows_over(18) == [] and desktop.windows_over(99) == []
    assert desktop.behind_others(12) and not desktop.behind_others(20)  # (the reader's window over the Finder's)
    server.windows.insert(0, _window(30, (50, 0, 1000, 800), layer=3, pid=510, name="Cover"))
    assert desktop.fully_covered(11) and desktop.covered_by_opaque(11)
    assert not desktop.fully_covered(18)


def test_the_last_input_s_time_steady_between_readings(server, monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(desktop, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(desktop, "_last_input", [0])
    assert desktop.last_input() == 98000
    clock[0], server.idle = 100.01, 2.01  # (the same input, read again: the clocks' difference alone)
    assert desktop.last_input() == 98000
    clock[0], server.idle = 100.02, 2.0
    assert desktop.last_input() == 98000  # (20 ms off: within INPUT_SLACK_MS)
    clock[0], server.idle = 101.0, 0.5
    assert desktop.last_input() == 100500
    server.idle = None
    assert desktop.last_input() == 0


def test_without_a_window_server_nothing_is_found_and_the_capture_says_why(monkeypatch):
    monkeypatch.setattr(quartz, "_cg", lambda: None)
    monkeypatch.setattr(quartz, "_ax", lambda: None)
    monkeypatch.setattr(stream, "latest", lambda hwnd, timeout=0.0: None)
    for asks in (desktop.list_windows, lambda: desktop.window_title(5), lambda: desktop.window_rect(5),
                 lambda: desktop.capture_window(5), lambda: desktop.capture_screen_rect(0, 0, 10, 10)):
        with pytest.raises(CaptureError) as failed:
            asks()
        assert failed.value.message.code == "viewer.api_failed"
    assert not desktop.window_exists(5) and desktop.window_pid(5) == 0 and not desktop.window_shown(5)
    assert desktop.foreground_window() == 0 and desktop.window_at_pointer() == 0 and desktop.last_input() == 0
    assert desktop.monitor_rect(5) is None and desktop.work_area(5) is None and desktop.windows_over(5) == []
    assert not desktop.fully_covered(5) and not desktop.behind_others(5) and desktop.missing_permissions() == ()
    assert desktop.backing_scale(5) == 1.0 and quartz.displays() is None and quartz.visible_frames() is None
    assert quartz.front_pid() == 0 and quartz.accessibility_allowed() is None and quartz.window_image(5) is None


def test_the_names_of_the_service_it_does_not_give_are_windows_s():
    from taslation.capture import windows

    assert desktop.WindowInfo is windows.WindowInfo and desktop.tab_title is windows.tab_title
    assert desktop.WindowEvents is not windows.WindowEvents  # (its own: `capture.macos.events`)
    assert desktop.ForegroundNotes is not windows.ForegroundNotes
    assert desktop.give_foreground is not windows.give_foreground  # (the layer's step: its own)
    for name in desktop.PROVIDES:
        assert name in vars(desktop) and callable(vars(desktop)[name]), name


# ------------------------------------------------------------------ on macOS: a stand-in viewer
STANDIN = r"""
import faulthandler, json, os, select, sys, tkinter as tk

faulthandler.dump_traceback_later(20)  # (where it stands, on its error output, should it say nothing for so long)
title, geometry, kind = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "viewer"
root = tk.Tk(className="standin")
root.title(title)
root.geometry(geometry)
canvas = tk.Canvas(root, width=320, height=240, highlightthickness=0, borderwidth=0,
                   background="#32fa32" if kind == "cover" else "#fa3232")
right = None if kind == "cover" else canvas.create_rectangle(160, 0, 4000, 4000, fill="#3232fa", outline="#3232fa")
canvas.pack(fill="both", expand=True)
if kind == "cover":
    root.attributes("-topmost", True)
typed, wheeled = [], []  # (the keys and the wheel's turns it was given: tests/test_macos_keys.py's posted key)
root.bind_all("<KeyPress>", lambda e: typed.append(e.keysym))
root.bind_all("<MouseWheel>", lambda e: wheeled.append(e.delta))
root.update()
for _ in range(500):
    if canvas.winfo_viewable():
        break
    root.after(10)
    root.update()
root.update()


def say():
    root.update()
    print(json.dumps({"pid": os.getpid(), "x": canvas.winfo_rootx(), "y": canvas.winfo_rooty(),
                      "width": canvas.winfo_width(), "height": canvas.winfo_height(), "state": root.state(),
                      "typed": typed, "wheeled": wheeled}),
          flush=True)


def given():
    # (the keys and ticks it was given so far, without a turn of Tk's event loop - asked from inside the turn keys'
    # tap, while the window server holds the session's input: Tk's `update` asks the window server for events then)
    print(json.dumps({"typed": typed, "wheeled": wheeled}), flush=True)


def front():
    root.lift()
    root.focus_force()


# (moved and resized back and forth: tests/test_macos_events.py's measure of how soon each is noted)
places, sizes = ["+160+200", "+220+240"], ["320x240", "360x270"]


def move():
    places.reverse()
    root.geometry(places[0])


def resize():
    sizes.reverse()
    root.geometry(sizes[0])


commands = {"iconify": root.iconify, "deiconify": root.deiconify, "front": front, "facts": lambda: None,
            "recolour": lambda: canvas.configure(background="#32fa32"),  # (its left half green)
            "redraw": lambda: canvas.itemconfigure(right, fill="#3232fa"),  # (the same picture drawn again)
            "grow": lambda: root.geometry("400x300"), "rename": lambda: root.title(title + " (2)"),
            "move": move, "resize": resize}
pending = [b""]


def look():
    # (stdin read as it comes, without blocking Tk: one command a line, each answered by the facts after it)
    while select.select([sys.stdin], [], [], 0)[0]:
        chunk = os.read(sys.stdin.fileno(), 4096)
        if not chunk:
            root.destroy()
            return
        pending[0] += chunk
    while b"\n" in pending[0]:
        line, pending[0] = pending[0].split(b"\n", 1)
        command = line.decode("utf-8").strip()
        if command == "quit":
            root.destroy()
            return
        if command == "given":
            given()
            continue
        commands.get(command, lambda: None)()
        say()
    root.after(20, look)


say()
faulthandler.cancel_dump_traceback_later()
root.after(20, look)
root.mainloop()
"""


def _own_window(pid: int, kind: str):
    """The window of the stand-in of the process *pid*: a viewer's as the list has it (`WindowInfo`); a cover's - a
    panel's level, which the list leaves out - as the window server lists it (`quartz.Window`). None while there is
    none."""
    if kind == "viewer":
        return next((w for w in desktop.list_windows() if w.pid == pid), None)
    on_screen = quartz.window_list(quartz.ON_SCREEN | quartz.NO_DESKTOP) or []
    return next((w for w in on_screen if w.pid == pid and w.layer in desktop.OVER_LAYERS), None)


def start_standin(tmp_path, name: str, title: str, geometry: str, kind: str = "viewer") -> SimpleNamespace:
    """A stand-in (`STANDIN`) in a process of its own (`standins.start_child`), its window found by its process
    (`_own_window`): *kind* "viewer" (red, its right half blue) or "cover" (green, kept over the others by
    ``-topmost``). `send` gives it a command and takes its facts after it (its canvas's place and size in points);
    `stop` ends it."""
    child = start_child(STANDIN, [title, geometry, kind], tmp_path / f"{name}-errors.txt")
    try:
        child.facts = _line(child.proc, child.told)
        found: list = []
        listed = _until(lambda: found.append(_own_window(child.pid, kind)) or found[-1] is not None, 15.0)
        assert listed, f"the stand-in's window is not listed: {child.told()}"
    except BaseException:
        child.stop()
        raise
    child.window = found[-1]
    child.hwnd = child.window.hwnd if kind == "viewer" else child.window.number
    return child


@pytest.fixture
def mac_standin(mac_desktop, tmp_path):
    """The stand-in viewer (`start_standin`) at 320 x 240 points inside the runner's display of 1024 x 768, ended
    after the test with the frames of it a capture began (`capture.macos.stream`)."""
    standin = start_standin(tmp_path, "standin", TITLE, "320x240+160+200")
    try:
        yield standin
    finally:
        stream.close(wait=True)
        standin.stop()


def canvas_in(image, hwnd: int, facts: dict):
    """The stand-in's canvas cut from a picture of all of its window (*image*, at the window's backing scale)."""
    left, top, right, _bottom = desktop.window_rect(hwnd)
    scale = image.width / (right - left)
    x, y = facts["x"] - left, facts["y"] - top
    return image.crop(tuple(round(v * scale) for v in (x, y, x + facts["width"], y + facts["height"])))


def test_the_window_server_answers_a_child_python(mac_desktop, capsys):
    """What the desktop's check in a child Python found (tests/conftest.py, `MAC_DESKTOP_CHECK`), said in the run's
    log: the displays, the route of the frames, a frame's and a capture's size."""
    facts = mac_desktop_facts()
    with capsys.disabled():  # (on the run's own output, at a line's start: the runner takes it for a notice)
        print(f"\n::notice title=The window server as a child Python found it::{json.dumps(facts)}", flush=True)
    assert facts["own"] >= 1 and facts["captured"] and facts["displays"]


def test_the_stand_in_is_listed_with_its_title_program_and_process(mac_standin):
    w, pid = mac_standin.window, mac_standin.pid
    assert w.title == TITLE and "python" in w.program and "python" in w.class_name.lower()
    assert desktop.window_title(w.hwnd) == TITLE and desktop.window_class(w.hwnd) == w.class_name
    assert desktop.window_pid(w.hwnd) == pid and desktop.program_name(pid) == w.program
    assert desktop.find_window(TITLE).hwnd == w.hwnd and w in desktop.match_windows("stand-in viewer")
    assert desktop.window_exists(w.hwnd) and not desktop.window_exists(0)
    mac_standin.send("rename")
    assert _until(lambda: desktop.window_title(w.hwnd) == TITLE + " (2)")


def test_the_places_of_the_stand_in_in_points(mac_standin):
    f, w = mac_standin.facts, mac_standin.window
    rect = desktop.window_rect(w.hwnd)
    assert rect == w.rect == desktop.visible_rect(w.hwnd)
    assert desktop.client_rect_on_screen(w.hwnd) == (rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1])
    # the canvas inside the window, the title bar above it (drawn in the window's own pixels)
    assert rect[0] <= f["x"] and rect[2] >= f["x"] + f["width"] and rect[3] >= f["y"] + f["height"]
    assert 0 < f["y"] - rect[1] <= 60, (rect, f)
    shown = quartz.displays()
    assert shown and all(d.scale >= 1.0 for d in shown) and shown[0].rect[:2] == (0.0, 0.0)  # (the main one first)
    monitor = desktop.monitor_rect(w.hwnd)
    assert monitor in [quartz.rect_of(d.rect) for d in shown] and quartz.intersection(monitor, rect) == rect
    work = desktop.work_area(w.hwnd)
    assert work is not None and quartz.intersection(work, monitor) == work and work[1] > monitor[1]  # (the menu bar)
    display = quartz.display_for(quartz.window(w.hwnd).bounds, shown)
    assert desktop.backing_scale(w.hwnd) == display.scale
    assert desktop.window_shown(w.hwnd) and not desktop.window_minimised(w.hwnd)
    assert not desktop.window_maximised(w.hwnd) and not desktop.is_fullscreen(w.hwnd)
    assert desktop.screen_dpi() is None and desktop.window_at_pointer() >= 0 and desktop.last_input() >= 0


# GitHub's macOS runner may show a window of its own over the stand-in: 2.5.4's run (ci/linux-24, macOS 26) found one
# of 260 x 250 points in the middle of the display - a system alert's size and place; the application in front had no
# ordinary window - over the right half of the stand-in's canvas, and one of 66 x 20 over its title bar. The screen's
# picture is judged only where none of them lies, nor within SHADOW_PT points of one (its shadow, drawn past its
# bounds); the window's own pixels - what the program promises - are judged whole, whatever lies over the window.
SHADOW_PT = 48
SHARE = 0.9  # of the pixels judged in a half of the canvas on the screen, the share that must be of the half's colour
FEWEST = 400  # a half with fewer pixels to judge is not judged (the runner's windows over nearly all of it)


def _others_over(number: int) -> list[quartz.Window]:
    """The windows over the window *number* as the desktop counts them (`desktop.counts_over`): the windows of
    `desktop.windows_over`, with their programs and titles."""
    above = quartz.window_list(quartz.ABOVE | quartz.NO_DESKTOP, number) or []
    return [o for o in above if o.number != number and desktop.counts_over(o, False)]


def _named(windows: list[quartz.Window]) -> str:
    """*windows* as a run's log says them: program, title, number, level, opacity and bounds."""
    return "; ".join(f"{o.owner!r} {o.name!r} (window {o.number}, level {o.layer}, alpha {o.alpha:g}, bounds "
                     f"{tuple(round(v) for v in o.bounds)})" for o in windows) or "none"


def _free_of(image, at: tuple[int, int, int, int], others: list[quartz.Window]) -> np.ndarray:
    """Which pixels of *image* - the screen's picture of the rectangle *at* (left, top, width, height: points) - no
    window of *others* lies on, nor within `SHADOW_PT` points of one."""
    x, y, width, _height = at
    scale = image.width / width
    free = np.ones((image.height, image.width), bool)
    for o in others:
        left, top, right, bottom = quartz.rect_of(o.bounds)
        x0, x1 = (max(0, round((v - x) * scale)) for v in (left - SHADOW_PT, right + SHADOW_PT))
        y0, y1 = (max(0, round((v - y) * scale)) for v in (top - SHADOW_PT, bottom + SHADOW_PT))
        free[y0:y1, x0:x1] = False
    return free


def _shares(image, free: np.ndarray, colours) -> list[float | None]:
    """For each half of *image* (as `_halves` takes them: 6 pixels each side of the middle left out), the share of its
    free pixels (*free*, `_free_of`) within 12 of that half's colour of *colours*; None for a half of fewer than
    `FEWEST` free pixels."""
    a = np.asarray(image)[..., :3].astype(int)
    middle = a.shape[1] // 2
    shares: list[float | None] = []
    for cut, want in zip((np.s_[:, : middle - 6], np.s_[:, middle + 6:]), colours):
        pixels = a[cut][free[cut]]
        near = np.all(np.abs(pixels - np.array(want)) <= 12, axis=1)
        shares.append(float(near.mean()) if len(pixels) >= FEWEST else None)
    return shares


def test_the_screen_is_judged_where_no_other_window_lies():
    """`_free_of` and `_shares` on pictures made here (on every system), at 1 and 2 pixels a point: 2.5.4's look on the
    runner - the stand-in's canvas of 320 x 240 points at (160, 228), red, its right half blue, a grey alert of 260 x
    250 at (382, 118) over part of the right half - judged where the alert does not lie; a window over all of it leaves
    nothing to judge."""
    from PIL import Image

    at = (160, 228, 320, 240)
    alert = quartz.Window(70, 8, (382.0, 118.0, 260.0, 250.0), 1.0, 900, "an alert's program", None, True)
    everything = quartz.Window(71, 8, (0.0, 0.0, 1024.0, 768.0), 1.0, 900, "an alert's program", None, True)
    for scale in (1, 2):
        a = np.zeros((240 * scale, 320 * scale, 3), np.uint8)
        a[:, : 160 * scale] = RED
        a[:, 160 * scale:] = BLUE
        a[: (368 - 228) * scale, (382 - 160) * scale:] = (209, 209, 212)
        image = Image.fromarray(a)
        assert _close(_halves(image)[0], RED) and not _close(_halves(image)[1], BLUE)  # (2.5.4's failure)
        assert _shares(image, _free_of(image, at, [alert]), (RED, BLUE)) == [1.0, 1.0]
        whole = _shares(image, np.ones(a.shape[:2], bool), (RED, BLUE))
        assert whole[0] == 1.0 and whole[1] < SHARE
        assert _shares(image, _free_of(image, at, [everything]), (RED, BLUE)) == [None, None]


def test_the_stand_in_s_own_pixels_even_under_another_window(mac_standin, tmp_path, capsys):
    f, hwnd = mac_standin.facts, mac_standin.hwnd
    left, top, right, bottom = desktop.window_rect(hwnd)
    image = desktop.capture_window(hwnd)
    assert image.size == quartz.pixels_of((right - left, bottom - top), desktop.backing_scale(hwnd))
    shown_left, shown_right = _halves(canvas_in(image, hwnd, f))
    assert _close(shown_left, RED) and _close(shown_right, BLUE), (shown_left, shown_right)
    at = (f["x"], f["y"], f["width"], f["height"])
    found: dict = {}

    def on_the_screen(colours, number: int) -> bool:
        # (the screen's picture is CGWindowListCreateImage's, drawn again in sRGB as the frames are:
        # `quartz.srgb_pixels`; judged where no window over the window *number* lies, `_free_of`)
        others = _others_over(number)
        shot = desktop.capture_screen_rect(*at)
        found.update(others=others, shares=_shares(shot, _free_of(shot, at, others), colours), halves=_halves(shot))
        return all(share is None or share >= SHARE for share in found["shares"])

    def seen() -> str:  # (what a failure says: the screen's last look, the window's own pixels, the windows over it)
        own = _halves(canvas_in(desktop.capture_window(hwnd), hwnd, f))
        return (f"the screen's halves {found.get('halves')}, the shares of the halves' colours where no other window "
                f"lies {found.get('shares')}, the window's own {own}, the windows over it "
                f"{desktop.windows_over(hwnd)}: {_named(_others_over(hwnd))}; in front {desktop.foreground_window()} "
                f"(the stand-in {hwnd})")

    assert _until(lambda: on_the_screen((RED, BLUE), hwnd)), seen()  # (the screen as it is shown: the stand-in)
    alone = _until(lambda: not desktop.behind_others(hwnd), 3.0)
    runners = [] if alone else _others_over(hwnd)  # (nothing over the stand-in, or the runner's own: no cover yet)
    assert alone or runners, seen()
    if runners:
        with capsys.disabled():  # (on the run's own output, at a line's start: the runner takes it for a notice)
            print(f"\n::notice title=The runner's own windows over the stand-in::{_named(runners)}; the screen judged "
                  f"where none of them lies, nor within {SHADOW_PT} points (shares {found['shares']})", flush=True)
    width, height = right - left + 120, bottom - top + 120
    cover = start_standin(tmp_path, "cover", "Cover", f"{width}x{height}+{left - 60}+{top - 60}", "cover")
    try:
        assert _until(lambda: desktop.fully_covered(hwnd)), (cover.window, desktop.windows_over(hwnd))
        covering = quartz.rect_of(quartz.window(cover.hwnd).bounds)  # (where the cover lies now it covers)
        assert desktop.behind_others(hwnd) and desktop.covered_by_opaque(hwnd)
        assert covering in desktop.windows_over(hwnd) and covering in desktop.windows_over(hwnd, opaque=True)
        # (the screen shows the cover, where no window over the cover lies - the runner's alert may lie higher)
        assert _until(lambda: on_the_screen((GREEN, GREEN), cover.hwnd)), seen()
        under = _halves(canvas_in(desktop.capture_window(hwnd), hwnd, f))  # (the stand-in's own pixels)
        assert _close(under[0], RED) and _close(under[1], BLUE), under
    finally:
        cover.stop()
    assert _until(lambda: covering not in desktop.windows_over(hwnd) and not desktop.fully_covered(hwnd)), seen()
    assert _until(lambda: on_the_screen((RED, BLUE), hwnd)), seen()  # (the stand-in on the screen again)


def test_the_stand_in_minimised_and_shown_again(mac_standin):
    hwnd = mac_standin.hwnd
    mac_standin.send("front")  # (its program the active one first, as a person's would be who minimises its window)
    said = mac_standin.send("iconify")

    def seen() -> str:  # (what a failure says: Tk's state of it, the window asked alone and in the list of all)
        alone = quartz.window_list(quartz.INCLUDING, hwnd)
        among = [w for w in quartz.window_list(quartz.ALL) or () if w.number == hwnd]
        return (f"Tk's state after iconify {said.get('state')!r}, now {mac_standin.send('facts').get('state')!r}; "
                f"the window asked alone {alone}, in the list of all {among}")

    assert _until(lambda: desktop.window_minimised(hwnd)), seen()
    assert not desktop.window_shown(hwnd) and desktop.visible_rect(hwnd) is None
    assert not desktop.fully_covered(hwnd) and desktop.window_exists(hwnd)
    with pytest.raises(CaptureError):
        desktop.capture_window(hwnd)
    assert all(w.hwnd != hwnd for w in desktop.list_windows())  # (not on the screen: not listed, unlike Windows)
    mac_standin.send("deiconify")
    assert _until(lambda: desktop.window_shown(hwnd))
    assert _until(lambda: _close(_halves(canvas_in(desktop.capture_window(hwnd), hwnd, mac_standin.facts))[0], RED))


def test_the_stand_in_minimised_is_shown_again_by_the_desktop(mac_standin, capsys):
    """Show viewer on macOS (`desktop.unminimise_window`, through the seam): the stand-in minimised into the Dock by
    its own Tk, then shown again by the Accessibility API - on the screen, its own pixels read again, Tk's state of it
    normal. Without the Accessibility permission for the tests' process nothing is asked and False is the answer (said
    in the run's log); the stand-in shows itself again then."""
    from taslation import capture

    hwnd = mac_standin.hwnd
    assert capture.unminimise_window is desktop.unminimise_window
    mac_standin.send("front")
    mac_standin.send("iconify")
    assert _until(lambda: desktop.window_minimised(hwnd))
    allowed = quartz.accessibility_allowed()
    shown = capture.unminimise_window(hwnd, below=None)
    with capsys.disabled():
        print(f"\n::notice title=Show viewer on macOS::the stand-in shown again from the Dock: {shown} (Accessibility "
              f"permission {allowed}; in front afterwards: process {quartz.front_pid()}, the stand-in's "
              f"{mac_standin.pid})", flush=True)
    if allowed is not True:
        assert not shown
        mac_standin.send("deiconify")
        assert _until(lambda: desktop.window_shown(hwnd))
        return
    assert shown and desktop.window_shown(hwnd) and not desktop.window_minimised(hwnd)
    assert _until(lambda: mac_standin.send("facts").get("state") == "normal")
    assert _until(lambda: _close(_halves(canvas_in(desktop.capture_window(hwnd), hwnd, mac_standin.facts))[0], RED))
    assert not capture.unminimise_window(hwnd)  # (on the screen: nothing more)


def test_the_window_in_front_and_whose_it_is_on_the_window_server(mac_standin, capsys):
    w, hwnd, pid = mac_standin.window, mac_standin.hwnd, mac_standin.pid
    front = desktop.foreground_window()
    if front:  # (a window in front: an ordinary one, of the application in front where that is told)
        fw = quartz.window(front)
        assert fw is not None and fw.layer == quartz.NORMAL_LAYER and quartz.front_pid() in (0, fw.pid)
    assert desktop.foreground_owner(hwnd, hwnd) == "viewer" and desktop.foreground_owner(hwnd, 0) == "other"
    assert desktop.foreground_owner(hwnd, hwnd, own_pid=pid) == "own" and desktop.foreground_owner(0, hwnd) == "other"
    noted = desktop.fronted(hwnd)
    assert (noted.hwnd, noted.pid, noted.root, noted.owner, noted.own_class) == (hwnd, pid, hwnd, hwnd, "")
    assert desktop.fronted(hwnd, own_pid=pid).own_class == w.class_name
    assert desktop.front_facts(hwnd) == (pid, (hwnd,))
    mac_standin.send("front")  # (the stand-in asks to come in front itself: macOS may let it or not)
    came = _until(lambda: desktop.foreground_window() == hwnd, 5.0)
    with capsys.disabled():
        print(f"\n::notice title=The stand-in in front::asked by the stand-in itself, it came in front: {came} "
              f"(the application in front: process {quartz.front_pid()}, the stand-in's {pid}; Accessibility "
              f"permission {quartz.accessibility_allowed()})", flush=True)


def test_the_displays_and_their_visible_frames(mac_desktop):
    shown = quartz.displays()
    visible = quartz.visible_frames()
    assert shown and visible is not None and shown[0].number in visible
    for d in shown:
        if d.number in visible:
            area = quartz.rect_of(d.rect)
            assert quartz.intersection(quartz.rect_of(visible[d.number]), area) == quartz.rect_of(visible[d.number])
    at = quartz.pointer()
    assert at is not None and quartz.window_number_at(*at) is not None and quartz.idle_seconds() >= 0
