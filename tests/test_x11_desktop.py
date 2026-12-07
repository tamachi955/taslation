"""The desktop on X11 (`taslation.capture.x11.desktop`, stage 2 of the port): what needs no X server on every system
(the properties read as text, the places without a drawn shadow, the monitors, the list's rule, the pixels of an
image as XGetImage gives them, the answers where there is no X server), and - where there is one, the Linux
workflow's Xvfb with openbox and picom - a stand-in viewer, a plain Tk window in a process of its own, read as the
viewer is: listed with its title, class, process and program, its places, its own pixels under another window, its
states, the foreground given and told, and gone. Nothing is sent to the X server but the windows' and the
foreground's requests of the tests' own windows: no key, no click."""

from __future__ import annotations

import contextlib
import json
import os
import select
import subprocess
import sys
import time
import tkinter as tk
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import x11_reachable

from taslation.capture import CaptureError
from taslation.capture.x11 import desktop, stream, xlib

needs_x = pytest.mark.skipif(not x11_reachable(),
                             reason="no X server (the desktop on X11 is tried on the Linux workflow's Xvfb)")

TITLE = "Stand-in viewer 見本 ü – plain"
RED, BLUE, GREEN = (250, 50, 50), (50, 50, 250), (50, 250, 50)


# ------------------------------------------------------------------ on every system
def test_a_window_s_class_and_title_as_their_properties_hold_them():
    assert desktop.class_name_of("google-chrome\0Google-chrome\0") == "Google-chrome"
    assert desktop.class_name_of("standin\0") == "standin" and desktop.class_name_of(None) == ""
    assert desktop.title_of("A title\0rest") == "A title" and desktop.title_of(None) == ""


def test_a_drawn_shadow_is_left_out_of_a_window_s_places():
    assert desktop.without_extents((10, 20, 300, 200), [5, 6, 7, 8]) == (15, 27, 289, 185)  # left, right, top, bottom
    assert desktop.without_extents((10, 20, 300, 200), None) == (10, 20, 300, 200)
    assert desktop.without_extents((10, 20, 30, 20), [20, 20, 0, 0]) == (10, 20, 30, 20)  # (nothing would be left)


def test_a_window_s_monitor_is_the_one_holding_most_of_it_else_the_nearest():
    left, right = (0, 0, 1920, 1080), (1920, 0, 3840, 1080)
    assert desktop.best_monitor((1800, 100, 2400, 700), [left, right]) == right
    assert desktop.best_monitor((100, 100, 700, 700), [left, right]) == left
    assert desktop.best_monitor((4000, 100, 4500, 700), [left, right]) == right  # (off every monitor)
    assert desktop.best_monitor((0, 0, 10, 10), []) is None
    assert desktop.intersection((0, 0, 10, 10), (5, 5, 20, 20)) == (5, 5, 10, 10)
    assert desktop.intersection((0, 0, 10, 10), (10, 0, 20, 10)) is None


def test_the_desktop_s_dpi_from_its_x_resources():
    assert desktop.xft_dpi("Xft.antialias:\t1\nXft.dpi:\t192\nXft.hinting:\t1\n") == 192  # (GNOME at 200 %)
    assert desktop.xft_dpi("Xft.dpi: 120.4") == 120 and desktop.xft_dpi("  Xft.dpi :\t144\n") == 144
    for none in (None, "", "Xft.antialias:\t1", "*dpi:\t144", "Xft.dpi:", "Xft.dpi:\tlarge", "Xft.dpi:\tnan",
                 "Xft.dpi:\tinf", "Xft.dpi:\t20", "Xft.dpi:\t960"):
        assert desktop.xft_dpi(none) is None, none


def test_the_desktop_s_dpi_is_read_again_once_its_answer_is_a_second_old(monkeypatch):
    reads, now = [], [100.0]

    class Connection:
        root = 7

        def use(self):
            return contextlib.nullcontext(self)

        def text(self, window, name):
            reads.append((window, name))
            return "Xft.dpi:\t144\n"

    monkeypatch.setattr(desktop, "_reachable", Connection)
    monkeypatch.setattr(desktop, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monkeypatch.setattr(desktop, "_dpi_kept", (float("-inf"), None))
    assert desktop.screen_dpi() == 144 and reads == [(7, "RESOURCE_MANAGER")]
    now[0] += desktop.DPI_KEPT_S / 2
    assert desktop.screen_dpi() == 144 and len(reads) == 1  # (each look asks: the root's resources read once a second)
    now[0] += desktop.DPI_KEPT_S
    assert desktop.screen_dpi() == 144 and len(reads) == 2
    monkeypatch.setattr(desktop, "_reachable", lambda: None)  # (the X server gone)
    now[0] += desktop.DPI_KEPT_S
    assert desktop.screen_dpi() is None


def test_the_list_leaves_out_what_windows_leaves_out():
    assert desktop.listed([], [], None, None)
    assert desktop.listed(["NORMAL"], ["MAXIMIZED_VERT"], 1, 1) and desktop.listed(["DIALOG"], [], None, 0)
    assert desktop.listed([], ["HIDDEN"], 0, 0)  # (minimised: listed, as on Windows)
    assert not desktop.listed(["DOCK"], [], 0, 0) and not desktop.listed(["UTILITY"], [], 0, 0)
    assert not desktop.listed(["NORMAL"], ["SKIP_TASKBAR"], 0, 0)  # (Windows' tool windows)
    assert not desktop.listed(["NORMAL"], [], 2, 0)  # (on another desktop: Windows' cloaked windows)
    assert desktop.listed(["NORMAL"], [], desktop.ALL_DESKTOPS, 0)


def test_the_pixels_of_an_image_as_xgetimage_gives_them():
    rows = np.zeros((2, 16), np.uint8)  # 3 pixels of 4 bytes a row, and 4 bytes of padding
    rows[0, 0:4] = [10, 20, 30, 0]
    rows[1, 8:12] = [1, 2, 3, 0]
    image = xlib.XImage(width=3, height=2, bits_per_pixel=32, bytes_per_line=16, byte_order=xlib.LSB_FIRST,
                        data=rows.ctypes.data)
    rgb = xlib.rgb_of(image)  # (no masks of its own, a pixmap's: TrueColor's)
    assert rgb.shape == (2, 3, 3) and rgb[0, 0].tolist() == [30, 20, 10] and rgb[1, 2].tolist() == [3, 2, 1]
    image.byte_order = xlib.MSB_FIRST
    assert xlib.rgb_of(image)[0, 0].tolist() == [20, 30, 0]
    image.byte_order, image.red_mask, image.green_mask, image.blue_mask = xlib.LSB_FIRST, 0xFF, 0xFF00, 0xFF0000
    assert xlib.rgb_of(image)[0, 0].tolist() == [10, 20, 30]  # (a visual of blue-green-red)
    for masks in ((0xF0, 0xFF00, 0xFF), (0, 0xFF00, 0xFF), (0x1FE, 0xFF00, 0xFF)):
        with pytest.raises(ValueError):
            xlib.channel_bytes(masks, xlib.LSB_FIRST)
    image.bits_per_pixel = 24
    with pytest.raises(ValueError):
        xlib.rgb_of(image)


def test_a_program_s_name_from_its_process():
    assert desktop.program_name(0) == "" and desktop.program_name(-3) == ""
    if os.path.exists(f"/proc/{os.getpid()}/exe"):  # (Linux's /proc)
        assert desktop.program_name(os.getpid()) == os.path.basename(os.path.realpath(sys.executable)).lower()


def test_without_an_x_server_the_desktop_answers_as_windows_does_off_windows(monkeypatch):
    monkeypatch.setattr(xlib, "_shared", None)
    monkeypatch.delenv("DISPLAY", raising=False)
    assert not desktop.window_exists(1) and not desktop.window_shown(1) and not desktop.window_minimised(1)
    assert desktop.window_class(1) == "" and desktop.window_pid(1) == 0 and desktop.visible_rect(1) is None
    assert desktop.foreground_window() == 0 and desktop.window_at_pointer() == 0
    assert desktop.monitor_rect(1) is None and desktop.work_area(1) is None and not desktop.is_fullscreen(1)
    assert desktop.windows_over(1) == [] and not desktop.behind_others(1) and not desktop.fully_covered(1)
    assert not desktop.covered_by_opaque(1) and desktop.foreground_owner(5, 5) == "other"
    assert desktop.front_facts(5) == (0, ())
    monkeypatch.setattr(desktop, "_dpi_kept", (float("-inf"), None))
    assert desktop.screen_dpi() is None
    assert desktop.fronted(5).pid == 0 and desktop.match_windows("") == []
    frame = stream.Frame(np.zeros((2, 2, 4), np.uint8), 1)
    assert desktop.captured_frame(1) is None and desktop.frame_image(1, frame) is None
    assert not desktop.fresh_frame(1, 0)
    for call in (desktop.list_windows, lambda: desktop.window_rect(1), lambda: desktop.client_rect_on_screen(1),
                 lambda: desktop.capture_window(1), lambda: desktop.capture_screen_rect(0, 0, 2, 2),
                 lambda: desktop.window_title(1), lambda: desktop.give_foreground(1)):
        with pytest.raises(CaptureError) as caught:
            call()
        assert caught.value.message.code == "viewer.api_failed"


# ------------------------------------------------------------------ on an X server: a stand-in viewer
STANDIN = r"""
import faulthandler, json, sys, tkinter as tk

faulthandler.dump_traceback_later(15)  # (where it stands, on its error output, should it say nothing for so long)
root = tk.Tk(className="standin")
root.title(sys.argv[1])
root.geometry("320x240+1180+680")  # (out of the way of the other tests' windows, which may be left on the screen)
canvas = tk.Canvas(root, width=320, height=240, highlightthickness=0, borderwidth=0, background="#fa3232")
right = canvas.create_rectangle(160, 0, 2000, 2000, fill="#3232fa", outline="#3232fa")
canvas.pack(fill="both", expand=True)
root.update()
# Shown: the window manager maps it in its own time. (Not `wait_visibility`, which waits for a VisibilityNotify to
# come after it is called: one that came during `update` is never seen again, and it waits for good.)
for _ in range(1000):
    if canvas.winfo_viewable():
        break
    root.after(10)
    root.update()


def say():
    root.update()
    print(json.dumps({"canvas": canvas.winfo_id(), "x": canvas.winfo_rootx(), "y": canvas.winfo_rooty(),
                      "width": canvas.winfo_width(), "height": canvas.winfo_height()}), flush=True)


def command(*_args):
    line = sys.stdin.readline().strip()
    if line in ("", "quit"):
        root.destroy()
        return
    {"iconify": root.iconify, "deiconify": root.deiconify,
     "recolour": lambda: canvas.configure(background="#32fa32"),  # (its left half green)
     "redraw": lambda: canvas.itemconfigure(right, fill="#3232fa"),  # (the same picture drawn again)
     "grow": lambda: root.geometry("400x300")}.get(line, lambda: None)()
    say()


root.tk.createfilehandler(sys.stdin, tk.READABLE, command)
say()
faulthandler.cancel_dump_traceback_later()
root.mainloop()
"""


def _until(check, seconds: float = 8.0) -> bool:
    """Whether *check* comes true within *seconds* (the window manager and the compositing manager act in their own
    time)."""
    end = time.monotonic() + seconds
    while True:
        if check():
            return True
        if time.monotonic() > end:
            return False
        time.sleep(0.05)


def _line(proc: subprocess.Popen, told, seconds: float = 30.0) -> dict:
    """The stand-in's next answer (one line of JSON); *told*() says why there is none: its exit code (None: it runs)
    and the end of its error output."""
    ready, _, _ = select.select([proc.stdout], [], [], seconds)
    assert ready, f"the stand-in said nothing in {seconds:.0f} s: {told()}"
    line = proc.stdout.readline()
    assert line, f"the stand-in ended: {told()}"
    return json.loads(line)


@pytest.fixture
def standin(tmp_path):
    """The stand-in viewer in a process of its own (`STANDIN`), with what Tk says of its canvas (`facts`) and the
    window of the list that is it (`window`); `send` gives it a command and takes its answer. Its error output goes
    to a file of the test's, which a failure tells (with its exit code and $DISPLAY)."""
    errors = (tmp_path / "standin-errors.txt").open("w+", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-c", STANDIN, TITLE], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=errors, text=True, encoding="utf-8")

    def told() -> str:
        errors.flush()
        errors.seek(0)
        return (f"exit code {proc.poll()}, DISPLAY={os.environ.get('DISPLAY')!r}, its error output: "
                f"{errors.read()[-4000:]!r}")

    try:
        facts = _line(proc, told)
        found: list = []
        assert _until(lambda: found.extend(w for w in desktop.list_windows() if w.pid == proc.pid) or found), told()

        def send(command: str) -> dict:
            proc.stdin.write(command + "\n")
            proc.stdin.flush()
            return _line(proc, told)

        yield SimpleNamespace(proc=proc, pid=proc.pid, facts=facts, window=found[0], send=send)
    finally:
        stream.close(wait=True)  # (the frames of the stand-in a capture of it began: `capture.x11.stream`)
        try:
            proc.stdin.write("quit\n")
            proc.stdin.flush()
            proc.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            proc.kill()
            proc.wait(5)
        for pipe in (proc.stdin, proc.stdout, errors):
            try:
                pipe.close()
            except OSError:  # (the stand-in gone first: what was left to write goes nowhere)
                pass


def _colour(pixels: np.ndarray) -> tuple[int, ...]:
    return tuple(int(v) for v in pixels.reshape(-1, 3).mean(0).round())


def _close(found: tuple[int, ...], want: tuple[int, int, int]) -> bool:
    return all(abs(a - b) <= 12 for a, b in zip(found, want))


def _halves(image) -> tuple[tuple[int, ...], tuple[int, ...]]:
    a = np.asarray(image)
    middle = a.shape[1] // 2
    return _colour(a[:, : middle - 6]), _colour(a[:, middle + 6:])


@needs_x
def test_the_stand_in_is_listed_with_its_title_class_process_and_program(standin):
    w = standin.window
    assert w.title == TITLE and w.class_name == "Standin" and "python" in w.program
    canvas = standin.facts["canvas"]  # (a widget's window answers for its program's window)
    assert desktop.window_title(canvas) == TITLE and desktop.window_class(canvas) == "Standin"
    assert desktop.window_pid(canvas) == standin.pid == desktop.window_pid(w.hwnd)
    assert desktop.find_window(TITLE).hwnd == w.hwnd and w in desktop.match_windows("stand-in viewer")


@needs_x
def test_the_program_s_own_windows_are_left_out_unless_asked_for(hidden_root, standin):
    own = tk.Toplevel(hidden_root)
    own.title("Own test window")
    own.geometry("200x120+700+500")
    own.update()

    def own_listed() -> bool:
        return any(w.title == "Own test window" and w.pid == os.getpid() for w in desktop.list_windows(True))

    assert _until(own_listed)
    assert not any(w.title == "Own test window" for w in desktop.list_windows())
    assert any(w.hwnd == standin.window.hwnd for w in desktop.list_windows())


@needs_x
def test_the_places_of_the_stand_in(hidden_root, standin):
    f, w = standin.facts, standin.window
    box = desktop.client_rect_on_screen(f["canvas"])
    assert box == (f["x"], f["y"], f["width"], f["height"])
    outer = desktop.window_rect(f["canvas"])  # (its top-level window's: the frame the window manager put around it)
    assert outer == desktop.window_rect(w.hwnd) == w.rect == desktop.visible_rect(w.hwnd)
    assert outer[0] <= box[0] and outer[1] <= box[1] and outer[2] >= box[0] + box[2] and outer[3] >= box[1] + box[3]
    screen = (0, 0, hidden_root.winfo_screenwidth(), hidden_root.winfo_screenheight())
    assert desktop.monitor_rect(w.hwnd) == screen
    work = desktop.work_area(w.hwnd)
    assert work is not None and desktop.intersection(work, screen) == work
    assert desktop.window_shown(w.hwnd) and not desktop.window_minimised(w.hwnd)
    assert not desktop.window_maximised(w.hwnd) and not desktop.is_fullscreen(w.hwnd)
    assert desktop.window_exists(f["canvas"]) and isinstance(desktop.window_at_pointer(), int)


@needs_x
def test_the_stand_in_s_own_pixels_even_under_another_window(hidden_root, standin):
    f = standin.facts
    image = desktop.capture_window(f["canvas"])
    assert image.size == (f["width"], f["height"])
    left, right = _halves(image)
    assert _close(left, RED) and _close(right, BLUE), (left, right)

    def on_the_screen(*colours: tuple[int, int, int]) -> bool:
        shown = _halves(desktop.capture_screen_rect(f["x"], f["y"], f["width"], f["height"]))
        return all(_close(c, want) for c, want in zip(shown, colours))

    assert _until(lambda: on_the_screen(RED, BLUE))  # (the screen as it is shown: the stand-in)
    assert not desktop.behind_others(f["canvas"])

    cover = tk.Toplevel(hidden_root, background="#32fa32")
    cover.geometry(f"{f['width'] + 120}x{f['height'] + 160}+{f['x'] - 60}+{f['y'] - 60}")
    cover.attributes("-topmost", True)
    cover.update()
    try:
        assert _until(lambda: desktop.fully_covered(f["canvas"]))
        assert desktop.behind_others(f["canvas"]) and desktop.covered_by_opaque(f["canvas"])
        assert desktop.windows_over(f["canvas"])
        assert _until(lambda: on_the_screen(GREEN, GREEN))  # (the screen shows the cover)
        under = _halves(desktop.capture_window(f["canvas"]))  # (the stand-in's own pixels, not the cover's)
        assert _close(under[0], RED) and _close(under[1], BLUE), under
    finally:
        cover.destroy()
        hidden_root.update()
    assert _until(lambda: not desktop.behind_others(f["canvas"]))


@needs_x
def test_the_stand_in_minimised_and_shown_again(standin):
    w, canvas = standin.window, standin.facts["canvas"]
    standin.send("iconify")
    assert _until(lambda: desktop.window_minimised(w.hwnd))
    assert not desktop.window_shown(w.hwnd) and desktop.visible_rect(w.hwnd) is None
    assert not desktop.fully_covered(canvas)
    with pytest.raises(CaptureError):
        desktop.capture_window(canvas)
    assert any(x.hwnd == w.hwnd for x in desktop.list_windows())  # (minimised, still listed: as on Windows)
    standin.send("deiconify")
    assert _until(lambda: desktop.window_shown(w.hwnd))
    assert _until(lambda: _close(_halves(desktop.capture_window(canvas))[0], RED))  # (drawn anew as it is shown)


@needs_x
def test_the_foreground_given_and_told(hidden_root, standin):
    w = standin.window
    own = tk.Toplevel(hidden_root)
    own.title("Own front window")
    own.geometry("200x120+900+600")
    own.update()
    found: list = []
    assert _until(lambda: found.extend(x for x in desktop.list_windows(True) if x.title == "Own front window") or found)
    mine = found[0].hwnd

    desktop.give_foreground(w.hwnd)
    assert _until(lambda: desktop.foreground_window() == w.hwnd)
    assert desktop.give_foreground(w.hwnd)  # (in front already)
    assert desktop.foreground_owner(desktop.foreground_window(), w.hwnd) == "viewer"
    assert desktop.foreground_owner(w.hwnd, 0) == "other"
    noted = desktop.fronted(w.hwnd)
    assert (noted.hwnd, noted.pid, noted.root, noted.owner, noted.own_class) == (w.hwnd, standin.pid, w.hwnd, w.hwnd,
                                                                                 "")

    desktop.give_foreground(mine)
    assert _until(lambda: desktop.foreground_window() == mine)
    assert desktop.foreground_owner(desktop.foreground_window(), w.hwnd) == "own"
    assert desktop.fronted(mine).own_class  # (a window of this process: its class is kept)
    pid, tops = desktop.front_facts(mine)
    assert pid == os.getpid() and mine in tops and w.hwnd not in tops and desktop.front_facts(0) == (0, ())

    assert desktop.give_foreground(w.hwnd, wait=False)  # (asked, not waited for: a press goes on, the manager decides)
    assert _until(lambda: desktop.foreground_window() == w.hwnd)
    assert w.hwnd in desktop.front_facts(w.hwnd)[1] and desktop.front_facts(w.hwnd)[0] == standin.pid


@needs_x
def test_the_desktop_s_dpi_as_its_settings_put_it_on_the_root(monkeypatch):
    """The desktop's setting as `xrdb` puts it (the root window's RESOURCE_MANAGER), set on the job's own X server
    and put back as it was."""
    c = xlib.shared()
    with c.use():
        before = c.prop(c.root, "RESOURCE_MANAGER")
    try:
        for resources, dpi in ((b"Xft.antialias:\t1\nXft.dpi:\t144\n", 144), (b"Xft.antialias:\t1\n", None)):
            with c.use():
                c.set_prop(c.root, "RESOURCE_MANAGER", xlib.XA_STRING, resources)
            monkeypatch.setattr(desktop, "_dpi_kept", (float("-inf"), None))
            assert desktop.screen_dpi() == dpi
            from taslation import capture
            from taslation.capture.x11 import layer

            assert capture.screen_dpi is desktop.screen_dpi and layer.viewer_dpi(5) == (dpi or 96)
    finally:
        with c.use():
            c.set_prop(c.root, "RESOURCE_MANAGER", xlib.XA_STRING, before[2] if before else b"")
            c.x11.XFlush(c.dpy)
        monkeypatch.setattr(desktop, "_dpi_kept", (float("-inf"), None))


@needs_x
def test_the_stand_in_gone(standin):
    w, canvas = standin.window, standin.facts["canvas"]
    standin.proc.stdin.write("quit\n")
    standin.proc.stdin.flush()
    standin.proc.wait(10)
    assert _until(lambda: not desktop.window_exists(canvas) and not desktop.window_exists(w.hwnd))
    with pytest.raises(CaptureError) as caught:
        desktop.capture_window(canvas)
    assert caught.value.message.code == "viewer.gone"
    assert desktop.window_title(w.hwnd) == "" and desktop.window_pid(w.hwnd) == 0
    assert desktop.monitor_rect(w.hwnd) is None and not desktop.window_shown(w.hwnd)
    assert not any(x.hwnd == w.hwnd for x in desktop.list_windows())
