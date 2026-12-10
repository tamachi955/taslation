"""The Wayland session's own client (`capture.wayland.wire`) and the see-through layer's surfaces there
(`capture.wayland.shell`), against a compositor's side of the tests' own (`wayland_fakes.FakeWire`): no compositor,
no window, nothing on the screen."""

from __future__ import annotations

import os
import struct
import threading

import numpy as np
import pytest

from taslation.capture.wayland import shell, wire
from wayland_fakes import HEIGHT, WIDTH, FakeWire, fixed

u32 = wire.u32


@pytest.fixture
def compositor(tmp_path, monkeypatch):
    """`Wire` the compositor's side of the tests; memory files ordinary files of the test's own folder."""
    count = iter(range(10 ** 6))

    def memfd_create(_name: str, _flags: int = 0) -> int:
        return os.open(tmp_path / f"memfd-{next(count)}", os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0))

    monkeypatch.setattr(shell.os, "memfd_create", memfd_create, raising=False)
    monkeypatch.setattr(wire, "Wire", FakeWire)
    monkeypatch.setattr(shell.wl, "Wire", FakeWire)
    FakeWire.made = []
    return tmp_path


def test_the_socket_is_named_as_libwayland_names_it():
    assert wire.socket_path({"WAYLAND_DISPLAY": "wayland-1", "XDG_RUNTIME_DIR": "/run/user/1000"}) == \
        "/run/user/1000/wayland-1"
    assert wire.socket_path({"XDG_RUNTIME_DIR": "/run/user/1000"}) == "/run/user/1000/wayland-0"
    assert wire.socket_path({"WAYLAND_DISPLAY": "/tmp/w"}) == "/tmp/w"
    assert wire.socket_path({"WAYLAND_DISPLAY": "wayland-1"}) == ""
    with pytest.raises(wire.WireError, match="XDG_RUNTIME_DIR"):
        wire.Wire("")


def test_requests_events_and_their_arguments_as_the_wire_has_them():
    assert wire.message(3, 2, u32(7)) == struct.pack("<III", 3, (12 << 16) | 2, 7)
    assert wire.wstring("abc") == struct.pack("<I", 4) + b"abc\0" and wire.wstring(None) == u32(0)
    assert wire.wstring("abcd") == struct.pack("<I", 5) + b"abcd\0\0\0\0"
    buffer = bytearray(wire.message(5, 1, u32(1) + wire.wstring("HEADLESS-1")) + wire.message(6, 0)[:5])
    found = wire.split_messages(buffer)
    assert [(o, c) for o, c, _b in found] == [(5, 1)] and len(buffer) == 5  # (the half message waits)
    args = wire.Args(found[0][2] + fixed(-1.5) + struct.pack("<I", 3) + b"xyz\0", [11])
    assert (args.u32(), args.string(), args.fixed(), args.array(), args.fd(), args.fd()) == \
        (1, "HEADLESS-1", -1.5, b"xyz", 11, -1)
    with pytest.raises(wire.WireError, match="a message of 4 bytes"):
        wire.split_messages(bytearray(struct.pack("<II", 1, 4 << 16)))


def test_what_the_compositor_offers_and_its_outputs(compositor, monkeypatch):
    assert wire.offered()["zwlr_layer_shell_v1"] == 5
    assert shell.overlay_kind() == shell.LAYER_SHELL and shell.overlay_class(shell.LAYER_SHELL) is shell.LayerOverlay
    found = wire.outputs()
    assert [(o.name, o.box, o.pixels, o.scale) for o in found] == [("HEADLESS-1", (0, 0, WIDTH, HEIGHT),
                                                                    (WIDTH, HEIGHT), 1)]
    assert FakeWire.last.closed  # (a connection of its own, closed)
    # a scaled output: xdg-output's logical size; without xdg-output, the mode's pixels divided by the scale
    monkeypatch.setattr(FakeWire, "output_facts", {"name": "DP-1", "at": (1280, 0), "pixels": (2560, 1440),
                                                   "scale": 2, "logical": (1706, 960)})
    assert [(o.box, o.pixels) for o in wire.outputs()] == [((1280, 0, 2986, 960), (2560, 1440))]
    monkeypatch.setattr(FakeWire, "offered", {k: v for k, v in FakeWire.offered.items()
                                              if v[0] not in ("zxdg_output_manager_v1", "zwlr_layer_shell_v1")})
    assert [o.box for o in wire.outputs()] == [(1280, 0, 2560, 720)]
    assert shell.overlay_kind() == shell.XWAYLAND and shell.overlay_class(shell.XWAYLAND) is shell.NudgedOverlay


def test_boxes_buttons_and_cursors_in_the_x11_overlays_form():
    assert shell.region_rects([(0, 0, 15, 20), (5, 5, 5, 9), (3, 4, 2, 8)]) == [(0, 0, 15, 20)]
    assert shell.region_rects([(1, 1, 15, 21)], 2.0) == [(0, 0, 8, 11)]  # (widened to whole units)
    press, release, b1, b3 = shell.PRESS, shell.RELEASE, 1 << 8, 1 << 10
    assert shell.button_event(0x110, True, 0) == (press, 1, 0, b1)  # (X's state: what was held before)
    assert shell.button_event(0x111, True, b1) == (press, 3, b1, b1 | b3)  # (the right button is X's 3)
    assert shell.button_event(0x110, False, b1 | b3) == (release, 1, b1 | b3, b3)
    assert shell.button_event(0x113, True, 0) == (press, 0, 0, 0)  # (a side button: no X number)
    from taslation.capture.x11 import layer

    assert set(layer.CURSOR_SHAPES.values()) <= set(shell.CURSOR_SHAPES)  # (every shape the layer asks for)


def test_a_layer_surface_shown_moved_taken_and_hidden(compositor):
    picture = np.zeros((20, 30, 4), np.uint8)
    picture[:, :15] = (0, 128, 255, 255)  # (opaque orange, the right half clear)
    overlay = shell.LayerOverlay("TASlation see-through")
    w = FakeWire.last
    assert overlay.shell_version == 4 and overlay.composited() and not overlay.shown and overlay.window > 0
    assert overlay.window != shell.LayerOverlay().window  # (each surface its own number)
    output = wire.Output("HEADLESS-1", 0, 0, WIDTH, HEIGHT, (WIDTH, HEIGHT))
    overlay.place(output)
    w.sent.clear()
    assert overlay.show(picture, (100, 700)) and overlay.shown and overlay.placed == (100, 700, 30, 20)
    assert w.requests() == [
        ("wl_compositor", 0), ("zwlr_layer_shell_v1", 0),  # (the surface, its role)
        ("wl_compositor", 1), ("wl_surface", 5), ("wl_region", 0),  # (an empty input region: every press through)
        ("zwlr_layer_surface_v1", 1), ("zwlr_layer_surface_v1", 2), ("zwlr_layer_surface_v1", 4),
        ("zwlr_layer_surface_v1", 0), ("zwlr_layer_surface_v1", 3),  # (edges, zone, keyboard, size, margins)
        ("wl_surface", 6), ("zwlr_layer_surface_v1", 6),  # (committed without a picture; the configure acknowledged)
        ("wl_shm", 0), ("wl_shm_pool", 0), ("wl_shm_pool", 1),  # (the picture's memory, its buffer)
        ("wl_surface", 1), ("wl_surface", 9), ("wl_surface", 6)]  # (attached, damaged, committed)
    role = wire.Args(w.args_of("zwlr_layer_shell_v1", 0)[0][0])
    made = [role.u32() for _ in range(4)] + [role.string()]
    assert made[2:] == [w.outputs[0], shell.LAYER_OVERLAY, "taslation"]  # (its output named, the overlay layer)
    assert w.args_of("zwlr_layer_surface_v1", 1)[0][0] == u32(shell.EDGE_TOP | shell.EDGE_LEFT)
    assert struct.unpack("<i", w.args_of("zwlr_layer_surface_v1", 2)[0][0]) == (-1,)  # (exclusive zone -1)
    assert w.args_of("zwlr_layer_surface_v1", 4)[0][0] == u32(shell.KEYBOARD_NONE)
    assert struct.unpack("<4i", w.args_of("zwlr_layer_surface_v1", 3)[0][0]) == (700, 0, 0, 100)
    pool, memory = w.args_of("wl_shm", 0)[0]
    assert struct.unpack("<Ii", pool)[1] == 30 * 20 * 4 and memory == [picture.tobytes()]  # (shared beside it)
    buffer = struct.unpack("<IiiiiI", w.args_of("wl_shm_pool", 0)[0][0])
    assert buffer[1:] == (0, 30, 20, 120, shell.SHM_ARGB8888)
    first = buffer[0]

    # the pointer taken on the left half while shown: at once, at a commit
    w.sent.clear()
    assert overlay.take([(0, 0, 15, 20)]) and overlay.take([(0, 0, 15, 20)])  # (the same again: nothing sent)
    assert w.requests() == [("wl_compositor", 1), ("wl_region", 1), ("wl_surface", 5), ("wl_region", 0),
                            ("wl_surface", 6)]
    assert struct.unpack("<4i", w.args_of("wl_region", 1)[0][0]) == (0, 0, 15, 20)

    # shown again elsewhere: no new surface, the margins; the picture before destroyed once let go
    w.sent.clear()
    assert overlay.show(picture, (140, 720)) and overlay.placed == (140, 720, 30, 20)
    assert ("zwlr_layer_shell_v1", 0) not in w.requests() and ("wl_surface", 6) in w.requests()
    assert struct.unpack("<4i", w.args_of("zwlr_layer_surface_v1", 3)[0][0]) == (720, 0, 0, 140)
    assert [a for a, _f in w.args_of("wl_buffer", 0)] == [b""] and first not in overlay._buffers
    w.sent.clear()
    assert overlay.move((150, 730)) and overlay.placed == (150, 730, 30, 20)
    assert w.requests() == [("zwlr_layer_surface_v1", 3), ("wl_surface", 6)]

    # hidden: destroyed with its role; shown again: a new surface, which keeps the input region asked for
    w.sent.clear()
    overlay.hide()
    assert not overlay.shown and overlay.placed is None
    assert ("zwlr_layer_surface_v1", 7) in w.requests() and ("wl_surface", 0) in w.requests()
    w.sent.clear()
    assert overlay.show(picture, (100, 700)) and ("zwlr_layer_shell_v1", 0) in w.requests()
    assert struct.unpack("<4i", w.args_of("wl_region", 1)[0][0]) == (0, 0, 15, 20)

    # closed: everything of it destroyed, its connection closed
    w.sent.clear()
    overlay.close()
    assert ("zwlr_layer_surface_v1", 7) in w.requests() and w.closed and overlay.closed
    assert not overlay.show(picture, (100, 700)) and overlay.fileno() == -1


def test_the_pointer_and_the_keys_in_the_x11_overlays_form(compositor):
    overlay = shell.LayerOverlay()
    w = FakeWire.last
    overlay.place(wire.Output("HEADLESS-1", 0, 0, WIDTH, HEIGHT, (WIDTH, HEIGHT)))
    assert overlay.show(np.zeros((20, 30, 4), np.uint8), (0, 0))
    assert overlay.listen(moves=True)  # (the seat has a pointer)
    pointer = w.id_of("wl_pointer")
    w.event(pointer, 0, u32(5) + u32(w.surface) + fixed(10) + fixed(20))  # enter
    w.event(pointer, 2, u32(1) + fixed(12) + fixed(21))  # motion
    w.event(pointer, 3, u32(6) + u32(2) + u32(0x110) + u32(1))  # button: pressed
    w.event(pointer, 3, u32(7) + u32(3) + u32(0x110) + u32(0))  # button: released
    assert overlay.pending()
    move, press, release = shell.MOVE, shell.PRESS, shell.RELEASE
    assert overlay.presses() == [(move, 10, 20, 0, 0), (move, 12, 21, 0, 0), (press, 12, 21, 1, 0),
                                 (release, 12, 21, 1, 1 << 8)]
    assert overlay.presses() == [] and overlay.buttons() == 0
    assert overlay.set_cursor(60) and not overlay.set_cursor(12345)  # (hand2: cursor-shape-v1's "pointer")
    assert struct.unpack("<II", w.args_of("wp_cursor_shape_device_v1", 1)[0][0]) == (5, 4)

    # keys: none grabbed, ever; the keyboard's focus on demand (never exclusive), a key read in the overlay's form
    assert overlay.grab_key(0xFF63, 0) == (0, shell.NO_GRAB, ())
    assert overlay.keyboard(True)
    assert w.args_of("zwlr_layer_surface_v1", 4)[-1][0] == u32(shell.KEYBOARD_ON_DEMAND)
    assert all(a != u32(1) for a, _f in w.args_of("zwlr_layer_surface_v1", 4))  # (exclusive: never)
    keyboard = w.id_of("wl_keyboard")
    keymap = os.open(compositor / "keymap", os.O_RDWR | os.O_CREAT)
    w.fds.append(keymap)  # (beside the bytes of the event that carries it)
    w.event(keyboard, 0, u32(1) + u32(64))  # keymap(format, fd, size)
    w.event(keyboard, 1, u32(8) + u32(w.surface) + u32(0))  # enter (no keys held)
    w.event(keyboard, 4, u32(9) + u32(4) + u32(0) + u32(0) + u32(0))  # modifiers: Control
    w.event(keyboard, 3, u32(10) + u32(77) + u32(110) + u32(1))  # Insert pressed
    assert overlay.key_events() == [(shell.KEY_PRESS, 118, 4, 77)] and overlay.focused
    with pytest.raises(OSError):
        os.fstat(keymap)  # (the keymap's descriptor closed: nothing of it kept)
    overlay.close()


def test_a_scaled_output_has_the_pictures_pixels_given_their_logical_size(compositor):
    overlay = shell.LayerOverlay()
    w = FakeWire.last
    overlay.place(wire.Output("HEADLESS-1", 1280, 0, 1280, 720, (2560, 1440), 2), 2.0)
    assert overlay.show(np.zeros((40, 60, 4), np.uint8), (1280 + 200, 100))
    assert struct.unpack("<II", w.args_of("zwlr_layer_surface_v1", 0)[0][0]) == (30, 20)  # (its logical size)
    assert struct.unpack("<4i", w.args_of("zwlr_layer_surface_v1", 3)[0][0]) == (50, 0, 0, 100)
    assert struct.unpack("<ii", w.args_of("wp_viewport", 2)[0][0]) == (30, 20)  # (the buffer's pixels shown so)
    assert overlay.listen()
    pointer = w.id_of("wl_pointer")
    w.event(pointer, 0, u32(5) + u32(w.surface) + fixed(10.5) + fixed(4))  # enter: in logical units
    w.event(pointer, 3, u32(6) + u32(2) + u32(0x110) + u32(1))
    assert overlay.presses() == [(shell.PRESS, 21, 8, 1, 0)]  # (the picture's pixels)


def test_a_surface_the_compositor_never_configures_or_takes_away(compositor):
    overlay = shell.LayerOverlay()
    w = FakeWire.last
    w.answer_configure = False
    shell.CONFIGURE_S, before = 0.05, shell.CONFIGURE_S
    try:
        assert not overlay.show(np.zeros((2, 2, 4), np.uint8), (0, 0)) and not overlay.shown
        assert ("zwlr_layer_surface_v1", 7) in w.requests()  # (the unanswered one destroyed)
    finally:
        shell.CONFIGURE_S = before
    w.answer_configure = True
    assert overlay.show(np.zeros((2, 2, 4), np.uint8), (0, 0))
    w.event(w.role, 1)  # closed
    overlay.pending()
    assert not overlay.shown and overlay.surface == 0
    assert overlay.show(np.zeros((2, 2, 4), np.uint8), (0, 0))  # (made anew)
    w.closed = True  # (the compositor gone)
    assert not overlay.show(np.zeros((2, 2, 4), np.uint8), (5, 5)) and overlay.closed


def test_no_layer_shell_no_layer_surface(compositor, monkeypatch):
    monkeypatch.setattr(FakeWire, "offered", {k: v for k, v in FakeWire.offered.items()
                                              if v[0] != "zwlr_layer_shell_v1"})
    with pytest.raises(wire.WireError, match="no layer shell"):
        shell.LayerOverlay()
    assert FakeWire.last.closed


class FakeX:
    """An X connection as `NudgedOverlay` uses it: what it asks of the server, in order."""

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.dpy = 1
        self.calls: list[tuple] = []
        outer = self

        class X11:
            def __getattr__(self, name):
                return lambda *args: outer.calls.append((name,) + args[2:] if name != "XFlush" else (name,))

        self.x11 = X11()

    def set_input(self, window, boxes):
        self.calls.append(("input", tuple(boxes)))
        return True

    def errors(self):
        return []


class FakeTimer:
    """`threading.Timer` held until the test lets it run (`fire`)."""

    made: list["FakeTimer"] = []

    def __init__(self, wait, call) -> None:
        self.wait, self.call, self.started, self.cancelled, self.daemon = wait, call, False, False, False
        FakeTimer.made.append(self)

    def start(self) -> None:
        self.started = True

    def cancel(self) -> None:
        self.cancelled = True

    def fire(self) -> None:
        self.call()


def test_the_xwayland_overlay_is_nudged_after_each_change_of_its_input_region_off_the_callers_thread(monkeypatch):
    overlay = object.__new__(shell.NudgedOverlay)
    overlay.c, overlay.window, overlay._input = FakeX(), 77, ()
    overlay.shown, overlay.placed = True, (10, 20, 300, 200)
    FakeTimer.made = []
    monkeypatch.setattr(shell.threading, "Timer", FakeTimer)
    assert overlay.take([(0, 0, 50, 50)])
    # (the caller is not held: the window is wider at once, its size given back by the timer NUDGE_S later)
    assert overlay.c.calls == [("input", ((0, 0, 50, 50),)), ("XMoveResizeWindow", 10, 20, 301, 200), ("XFlush",)]
    assert [(t.wait, t.started, t.daemon) for t in FakeTimer.made] == [(shell.NUDGE_S, True, True)]
    assert overlay.take([(0, 0, 60, 60)]) and len(FakeTimer.made) == 1  # (one timer gives the newest size back)
    overlay.placed = (15, 20, 300, 200)  # (moved meanwhile: its place as it is then)
    FakeTimer.made[0].fire()
    assert overlay.c.calls[-2:] == [("XMoveResizeWindow", 15, 20, 300, 200), ("XFlush",)]
    assert overlay.take([(0, 0, 70, 70)]) and len(FakeTimer.made) == 2  # (a new nudge: a new timer)
    overlay.take([(0, 0, 50, 50)])
    overlay.c.calls.clear()
    assert overlay.take([(0, 0, 50, 50)]) and overlay.c.calls == []  # (the same region: nothing)
    overlay.shown = False
    assert overlay.take([]) and overlay.c.calls == [("input", ())]  # (not shown: its next map commits it)
    overlay.place(None, 2.0)
    assert overlay.factor == 2.0
