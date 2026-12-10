"""The services of a Wayland session against stand-ins, on every system (no compositor, no portal, no X server):
`capture.wayland.desktop` (the shared window, the full-screen rule, the sharing's lines), `capture.wayland.layer`
(the action keys by their place, the keyboard of TASlation's own surfaces) and `capture.wayland.keys` (the keeper:
a turn told by the frames). What a real compositor gives: tests/test_wayland_live.py, in the Wayland core workflow."""

from __future__ import annotations

import numpy as np
import pytest

from taslation.capture import frames, turns
from taslation.capture.frames import Frame, Held
from taslation.capture.wayland import desktop, keys, layer, portal, stream, wire
from taslation.capture.windowinfo import CaptureError
from taslation.capture.x11 import xlib

ONE = wire.Output("one", 0, 0, 1280, 1024, (1280, 1024), 1, 0)
TWO = wire.Output("two", 1280, 0, 1280, 1024, (1280, 1024), 1, 0)
SCALED = wire.Output("scaled", 0, 0, 1280, 800, (2560, 1600), 2, 0)
TURNED = wire.Output("turned", 0, 0, 1024, 1280, (1280, 1024), 1, 1)


def picture(width: int, height: int, alpha: int = 255, colour: tuple[int, int, int] = (0, 200, 0)) -> np.ndarray:
    bgra = np.zeros((height, width, 4), np.uint8)
    bgra[..., :3] = colour
    bgra[..., 3] = alpha
    return bgra


# ------------------------------------------------------------------ the full-screen rule
def test_a_pixel_format_carries_an_alpha_only_with_an_a():
    assert desktop.carries_alpha("BGRA") and desktop.carries_alpha("ARGB") and desktop.carries_alpha("rgba")
    assert not desktop.carries_alpha("BGRx") and not desktop.carries_alpha("RGBx") and not desktop.carries_alpha("")
    assert not desktop.carries_alpha("xRGB") and not desktop.carries_alpha("NV12")


def test_a_frame_full_screen_is_of_an_output_s_size_its_pixels_or_its_logical_size_at_its_scale():
    assert desktop.frame_sizes(ONE) == {(1280, 1024)}
    assert desktop.frame_sizes(SCALED) == {(2560, 1600)}
    assert desktop.frame_sizes(TURNED) == {(1024, 1280)}  # (the mode's pixels turned with the output)
    assert desktop.full_screen_output(picture(1280, 1024), [ONE], alpha=False) is ONE
    assert desktop.full_screen_output(picture(2560, 1600), [ONE, SCALED], alpha=False) is SCALED
    assert desktop.full_screen_output(picture(1024, 1280), [ONE, TURNED], alpha=False) is TURNED
    # (a window stream of the window's own size: a window made smaller, a maximised one under a panel)
    assert desktop.full_screen_output(picture(1280, 988), [ONE, TWO], alpha=False) is None
    assert desktop.full_screen_output(picture(900, 700), [ONE], alpha=True) is None
    assert desktop.full_screen_output(picture(1280, 1024), [], alpha=False) is None
    assert desktop.full_screen_output(np.zeros((1, 1, 4), np.uint8), [ONE], alpha=False) is None
    assert desktop.factor_of(SCALED, (2560, 1600)) == 2.0 and desktop.factor_of(ONE, (1280, 1024)) == 1.0


def test_with_an_alpha_a_frame_whose_last_row_or_column_is_clear_is_no_window_full_screen():
    """A window stream of the output's size whatever the window's (the window's pixels drawn at its origin): where the
    frames carry an alpha, the rest of the output is clear - the last row or the last column wholly clear is a window
    that is not full screen. Without an alpha nothing is judged by the content (a dark viewer full screen keeps black
    margins)."""
    maximised = picture(1280, 1024)
    maximised[992:, :, 3] = 0  # (a maximised window: a panel's rows below it)
    assert desktop.full_screen_output(maximised, [ONE], alpha=True) is None
    normal = picture(1280, 1024)
    normal[:, 926:, 3] = 0  # (a window of its own size: the columns right of it)
    assert desktop.full_screen_output(normal, [ONE], alpha=True) is None
    one_pixel = picture(1280, 1024, alpha=0)
    one_pixel[-1, 5, 3] = one_pixel[7, -1, 3] = 255  # (one drawn pixel in each is enough)
    assert desktop.full_screen_output(one_pixel, [ONE], alpha=True) is ONE
    assert desktop.full_screen_output(maximised, [ONE], alpha=False) is ONE  # (not judged: see above)
    dark = picture(1280, 1024, colour=(0, 0, 0))
    assert desktop.full_screen_output(dark, [ONE], alpha=True) is ONE


def test_of_several_outputs_of_the_frame_s_size_the_portal_s_position_chooses_else_the_first():
    frame = picture(1280, 1024)
    assert desktop.full_screen_output(frame, [ONE, TWO], alpha=False) is ONE
    assert desktop.full_screen_output(frame, [ONE, TWO], alpha=False, position=(1280, 0)) is TWO
    assert desktop.full_screen_output(frame, [ONE, TWO], alpha=False, position=(5, 5)) is ONE


# ------------------------------------------------------------------ the shared window
class Share:
    """The stream's state as a stand-in: the sharing's state, the newest frame, the source's format, the outputs."""

    def __init__(self, monkeypatch, state=stream.SHARING, why="", frame=None, fmt="BGRx", outputs=(ONE,)):
        self.state, self.why, self.frame, self.fmt, self.outputs = state, why, frame, fmt, list(outputs)
        self.position = None
        monkeypatch.setattr(stream, "sharing", lambda: (self.state, self.why))
        monkeypatch.setattr(stream, "peek", lambda hwnd: self.frame if hwnd == desktop.SHARED_WINDOW else None)
        monkeypatch.setattr(stream, "latest", lambda hwnd, timeout=0.0: self.frame)
        monkeypatch.setattr(stream, "source_format", lambda: self.fmt)
        monkeypatch.setattr(stream, "shared", lambda: portal.Shared(42, position=self.position))
        monkeypatch.setattr(desktop, "outputs", lambda: self.outputs)
        monkeypatch.setattr(desktop, "_logical", None)


def test_the_sharing_s_states_each_give_their_line(monkeypatch):
    share = Share(monkeypatch)
    codes = {}
    for state, why in ((stream.SHARING, ""), (stream.IDLE, ""), (stream.ASKING, ""), (stream.STOPPED, ""),
                       (stream.DECLINED, ""), (stream.REFUSED, portal.NO_PORTAL),
                       (stream.REFUSED, portal.NO_WINDOW_SOURCE), (stream.REFUSED, portal.FAILED)):
        share.state, share.why = state, why
        said = desktop.state_message()
        codes[(state, why)] = said.code if said is not None else None
    assert codes == {(stream.SHARING, ""): None, (stream.IDLE, ""): None, (stream.ASKING, ""): "viewer.wayland_asking",
                     (stream.STOPPED, ""): "viewer.wayland_stopped", (stream.DECLINED, ""): "viewer.wayland_not_shared",
                     (stream.REFUSED, portal.NO_PORTAL): "viewer.wayland_no_portal",
                     (stream.REFUSED, portal.NO_WINDOW_SOURCE): "viewer.wayland_no_window_source",
                     (stream.REFUSED, portal.FAILED): "viewer.wayland_share_failed"}


def test_a_capture_of_the_shared_window_is_its_frame_full_screen_else_the_line_that_says_why(monkeypatch):
    share = Share(monkeypatch, frame=Frame(picture(1280, 1024), 3, change=3))
    image = desktop.capture_window(desktop.SHARED_WINDOW)
    assert image.size == (1280, 1024) and image.getpixel((5, 5)) == (0, 200, 0)
    assert desktop.captured_frame(desktop.SHARED_WINDOW) is share.frame
    assert desktop.viewer_state(desktop.SHARED_WINDOW) == "" and desktop.window_shown(desktop.SHARED_WINDOW)
    assert desktop.is_fullscreen(desktop.SHARED_WINDOW)

    def why() -> str:
        with pytest.raises(CaptureError) as caught:
            desktop.capture_window(desktop.SHARED_WINDOW)
        return caught.value.message.code

    share.frame = Frame(picture(1280, 988), 4, change=4)  # (the window made smaller)
    assert why() == "viewer.wayland_full_screen" and desktop.captured_frame(desktop.SHARED_WINDOW) is None
    assert desktop.viewer_state(desktop.SHARED_WINDOW) == "minimised"
    share.state = stream.STOPPED
    assert why() == "viewer.wayland_stopped"
    share.state, share.frame = stream.ASKING, None
    assert why() == "viewer.wayland_asking"
    share.state = stream.IDLE
    assert why() == "viewer.wayland_asking"  # (no frame yet: the share under way)
    share.state = stream.SHARING
    assert why() == "viewer.gone"  # (shared, and no frame: the window is not seen - a minimised one draws none)
    share.state, share.frame = stream.STOPPED, Frame(picture(1280, 1024), 5, change=5)
    assert desktop.viewer_state(desktop.SHARED_WINDOW) == "minimised"  # (a frame of a share that ended: hidden)


def test_a_frame_of_a_scaled_output_is_read_at_its_logical_size_once_per_frame(monkeypatch):
    share = Share(monkeypatch, frame=Frame(picture(2560, 1600), 7, change=7), outputs=(SCALED,))
    image = desktop.capture_window(desktop.SHARED_WINDOW)
    assert image.size == (1280, 800) and image.getpixel((640, 400)) == (0, 200, 0)
    made = desktop.logical(share.frame, SCALED)
    assert made is desktop.logical(share.frame, SCALED) and made.seq == 7 and made.change == 7
    assert desktop.frame_image(desktop.SHARED_WINDOW, share.frame).size == (1280, 800)
    assert desktop.logical(Frame(picture(1280, 1024), 8), ONE).size == (1280, 1024)  # (scale 1: the frame itself)
    assert desktop.window_rect(desktop.SHARED_WINDOW) == SCALED.box


def test_the_list_holds_the_shared_window_alone_and_other_windows_are_x11_s(monkeypatch):
    share = Share(monkeypatch, frame=Frame(picture(1280, 1024), 1), outputs=(ONE, TWO))
    share.position = (1280, 0)
    listed = desktop.list_windows()
    assert [(w.hwnd, w.title, w.rect) for w in listed] == [(desktop.SHARED_WINDOW, desktop.SHARED_TITLE, TWO.box)]
    assert desktop.window_title(desktop.SHARED_WINDOW) == desktop.SHARED_TITLE
    monkeypatch.setattr(desktop._x11, "window_title", lambda hwnd: f"X window {hwnd}")
    assert desktop.window_title(77) == "X window 77"
    # (what TASlation never does to the shared window, and what is not known of it)
    assert not desktop.give_foreground(desktop.SHARED_WINDOW) and not desktop.move_window(desktop.SHARED_WINDOW,
                                                                                         (0, 0, 9, 9))
    assert desktop.raise_window(desktop.SHARED_WINDOW) is None
    assert desktop.windows_over(desktop.SHARED_WINDOW) == [] and not desktop.fully_covered(desktop.SHARED_WINDOW)
    assert desktop.front_facts(desktop.SHARED_WINDOW) == (0, (desktop.SHARED_WINDOW,))
    assert stream.SHARED_WINDOW >= 1 << 29  # (no X window's number: X's are of 29 bits)


def test_doctor_s_wayland_lines_say_what_the_last_share_s_frames_came_in(monkeypatch, tmp_path):
    """`taslation doctor`'s "Wayland:" lines (`capture.wayland_report`) against stand-ins: the surfaces' kind, the
    portal, the last share's format kept by the running program and what it means for the full-screen rule."""
    from taslation import capture
    from taslation.capture.wayland import gst, shell

    monkeypatch.setattr(stream, "_state_dir", lambda: tmp_path)
    monkeypatch.setattr(wire, "offered", lambda: {shell.LAYER_SHELL_INTERFACE: 4})
    monkeypatch.setattr(wire, "outputs", lambda: [ONE])
    monkeypatch.setattr(gst, "missing", lambda: [])
    monkeypatch.setattr(portal.ScreenCast, "facts", lambda self: {"version": 5, "sources": 3, "cursors": 7})
    monkeypatch.setenv("DISPLAY", ":0")
    lines = capture.wayland_report()
    assert lines[0] == f"see-through surfaces: {shell.LAYER_SHELL} (layer shell version 4)"
    assert "ScreenCast portal: version 5, sources monitor, window, cursor modes 7" in lines
    assert "the last share's frames: none yet (no window shared on this computer)" in lines
    stream._keep_format("BGRA")
    assert ("the last share's frames: BGRA - with an alpha: the full-screen rule looks at the window's edges too"
            in capture.wayland_report())
    stream._keep_format("BGRx")
    assert ("the last share's frames: BGRx - no alpha: the full-screen rule judges the frame's size alone"
            in capture.wayland_report())


def test_the_window_events_of_a_wayland_session_are_none_and_the_shared_window_is_in_front():
    events = desktop.WindowEvents.start()
    assert events.front == desktop.SHARED_WINDOW and events.watch(desktop.SHARED_WINDOW) and events.take() == []
    events.close()
    assert not events.active


# ------------------------------------------------------------------ the layer: the action keys
def test_the_action_keys_are_read_by_their_place():
    codes = layer.EVDEV_CODES
    assert (codes[0x2D], codes[0x2E]) == (110, 111)  # Insert, Delete
    assert [codes[0x70 + i] for i in range(12)] == [59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 87, 88]  # F1-F12
    assert codes[0x7C] == 183 and codes[0x87] == 194  # F13, F24
    assert (codes[ord("Q")], codes[ord("A")], codes[ord("Z")], codes[ord("P")], codes[ord("L")], codes[ord("M")]) == (
        16, 30, 44, 25, 38, 50)


class Surface:
    """A surface of TASlation's as a stand-in: the keys it was given, whether it has the keyboard."""

    def __init__(self, focused=False):
        self.focused = focused
        self.events = []

    def key_events(self):
        events, self.events = self.events, []
        return events

    def numlock(self):
        return 0x10


def test_an_action_key_works_only_while_a_surface_of_taslation_s_holds_the_keyboard(monkeypatch):
    see = layer.SeeThrough()
    pane, lettering = Surface(), Surface()
    see._overlays = {"left": pane, "lettering": lettering}
    fired = []
    monkeypatch.setattr(see, "_hot_key", fired.append, raising=False)
    assert not see._in_front(desktop.SHARED_WINDOW)
    pane.focused = True
    assert see._in_front(desktop.SHARED_WINDOW)
    assert see._take_key(1, 0, 0x71) is None and see._take_key(2, 0x0002, ord("R")) is None  # F2; Ctrl+R
    assert see._take_key(3, 0, 0x14) == layer.NO_KEY  # (Caps Lock: no action's key, no place)
    f2, r = 60 + layer.X_KEYCODE_OFFSET, 19 + layer.X_KEYCODE_OFFSET
    pane.events = [(xlib.KEY_PRESS, f2, 0x10, 1.0), (xlib.KEY_RELEASE, f2, 0x10, 1.1),
                   (xlib.KEY_PRESS, r, 0x10 | xlib.CONTROL_MASK, 1.2), (xlib.KEY_PRESS, r, 0x10, 1.3)]
    see._key_pump()
    assert fired == [1, 2]  # (the F2 press; Ctrl+R; R without Ctrl is no action's)
    see._let_key(1)
    pane.events = [(xlib.KEY_PRESS, f2, 0, 2.0)]
    see._key_pump()
    assert fired == [1, 2]


# ------------------------------------------------------------------ the keeper: turns told by the frames
def held(change: int, at: float) -> Held:
    return Held(Frame(picture(4, 4), change, change=change), at, change, at)


def test_a_change_after_the_picture_stood_still_is_a_turn_with_the_frame_before_it(monkeypatch):
    now = {"t": 10.0}
    newest = {"held": held(1, 9.0)}
    monkeypatch.setattr(stream, "secure", lambda hwnd: newest["held"])
    added = []
    monkeypatch.setattr(stream, "add_change_listener", lambda listener, first=False: added.append((listener, first)))
    monkeypatch.setattr(stream, "remove_change_listener", lambda listener: added.remove((listener, True)))
    queued = []
    turn_keys = turns.TurnKeys(clock=lambda: now["t"])
    monkeypatch.setattr(turn_keys, "_queue", lambda turn: queued.append(turn) or turn)
    hooks = keys.Hooks(lambda: True, lambda: 0, turn_keys, clock=lambda: now["t"])
    assert hooks.start() and added == [(hooks._changed, True)] and not hooks.start()
    first = newest["held"]
    # (the picture stood still a second: the change is a turn, the frame before it held)
    newest["held"] = held(2, 10.0)
    hooks._changed(desktop.SHARED_WINDOW, 2)
    assert [(t.by, t.key, t.held, t.still_ms) for t in queued] == [("frame", "change", first, 1000.0)]
    # (a change 20 ms after the one before: the same turn's - an animation, a page drawn in steps)
    now["t"] = 10.02
    newest["held"] = held(3, 10.02)
    hooks._changed(desktop.SHARED_WINDOW, 3)
    assert len(queued) == 1 and hooks.joined == 1
    # (another window's change, if any came: not the shared window's)
    hooks._changed(77, 4)
    assert len(queued) == 1
    now["t"] = 10.5
    newest["held"] = held(4, 10.5)
    hooks._changed(desktop.SHARED_WINDOW, 4)
    assert len(queued) == 2 and queued[1].still_ms == 480.0 and hooks.frame_turns == 2
    hooks.stop()
    assert added == [] and hooks._held is None


def test_the_keeper_is_told_of_a_change_before_every_other_listener():
    def a(hwnd, seq):
        pass

    def b(hwnd, seq):
        pass

    try:
        frames.add_change_listener(a)
        frames.add_change_listener(b, first=True)
        assert frames._change_listeners.index(b) < frames._change_listeners.index(a)
    finally:
        frames.remove_change_listener(a)
        frames.remove_change_listener(b)


def test_a_turn_told_by_the_frames_is_queued_as_a_key_s_and_never_raises():
    woken = []
    told = []
    turn_keys = turns.TurnKeys(clock=lambda: 5.0, on_turn=told.append)
    turn_keys.wake = lambda: woken.append(True)
    frame = held(1, 4.0)
    turn = turn_keys.on_frame(frame, 1000.0)
    assert (turn.by, turn.key, turn.at, turn.held, turn.still_ms) == ("frame", "change", 5.0, frame, 1000.0)
    assert turn_keys.due() and told == [turn] and woken == [True]
    assert turn_keys.on_frame(frame, None, now="not a time") is None
