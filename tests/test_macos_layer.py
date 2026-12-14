"""TASlation's see-through window on macOS (`taslation.capture.macos.layer`, stage 3b of the port): what needs no window
server on every system - Windows' class with macOS's answers in place of the system's, the layer's space (points times
the viewer's display's backing scale) and AppKit's frames, where a window takes the pointer, the windows AppKit is
asked to make (non-activating panels at a panel's level, on every Space and over a full-screen one, click-through) and
what the main thread applies of the window thread's decisions, the pictures and the panes handed over, a click on a pane
told from its press and release, editing on the page (the presses, drags, releases, the second button, a press left
held), the viewer made the window in front by Windows' rule, the viewer's frame edge, the module's answers against a
window server stood in, and no window off macOS, off the main thread or without AppKit's bridge -; and - on GitHub's
macOS runner with its window server (the `mac_desktop` fixture) - the layer in a child Python of its own (Cocoa makes
windows on the main thread of a process: the child's, Tk's) over the stand-in viewer of tests/test_macos_desktop.py: a
page's patch shown where the viewer shows that page and letting every click through, left out under a window over the
viewer, gone when the viewer shows another page; the side panes beside it; while editing, the page taking the pointer;
the windows at their levels and gone at the close. The suite's own process opens no window. No input is sent but
where the macOS workflow allows it (conftest.py `MAC_KEYS`: the pointer moved onto the runner's own stand-in, to ask
where a press would go - asked of AppKit's hit test, never tried)."""

from __future__ import annotations

import ctypes
import itertools
import json
import os
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import CHECKOUT, may_send_mac_keys
from standins import GREEN, RED, _close, _colour, _line, _until, start_child
from test_macos_desktop import FakeServer, _window, mac_standin, server, start_standin  # noqa: F401 (fixtures)

from taslation import seethrough as st
from taslation.capture import CaptureError
from taslation.capture import seethrough as windows_layer
from taslation.capture.macos import desktop, layer, quartz

YELLOW = (250, 250, 50)
# what the system answers and does for the window: Windows' in the base class, macOS's in its own
SEAMS = ("_viewer_state", "_viewer_boxes", "_peek", "_cursor", "_button", "_in_front", "_dpi_of", "_covers_of", "_put",
         "_unput", "_pane_put", "_pane_unput", "_hot_keys_here", "_mouse_take", "_set_cursor", "_edit_held", "_wait",
         "_poke", "_pump", "_wake_viewer", "_sizing_tick", "_right_plates", "_right_take", "_surface", "_free_dib",
         "_draw", "_step", "_run")
A, B = (100, 100, 200, 160), (300, 100, 380, 160)  # two regions' boxes on a page (as tests/test_see_edit.py's)
PRESS, RELEASE, MOVE = layer.PRESS, layer.RELEASE, layer.MOVE
# the module's own answer of the viewer in front, taken before any test runs: on macOS the seam's `layer` is this
# module, and the tests' fixture `no_real_hot_key` (conftest.py) puts "never" in its place for every test - the tests
# of the function itself put it back (`_real_front`): no key of an action is taken from a window of the tests' then
REAL_VIEWER_IN_FRONT = layer.viewer_in_front


def _real_front(monkeypatch) -> None:
    monkeypatch.setattr(layer, "viewer_in_front", REAL_VIEWER_IN_FRONT)


@pytest.fixture(autouse=True)
def _own_space(monkeypatch):
    """The layer's space and the answer of `viewer_in_front` this test's own (module state the window's looks set)."""
    monkeypatch.setattr(layer, "_space", [1.0])
    monkeypatch.setattr(layer, "_front_seen", [])


# ------------------------------------------------------------------ on every system
def test_macos_s_window_is_windows_class_with_macos_s_answers():
    for name in SEAMS:
        assert callable(getattr(windows_layer.SeeThrough, name, None)), name  # (Windows' own, in the base class)
        assert name in layer.SeeThrough.__dict__, name  # (macOS's in its place)
    assert issubclass(layer.SeeThrough, windows_layer.SeeThrough)
    assert layer.PaneWatch is windows_layer.PaneWatch and layer.describe_cover is windows_layer.describe_cover
    assert layer.alpha_boxes is windows_layer.alpha_boxes and layer.edit_input is windows_layer.edit_input
    assert (layer.TITLE, layer.PANE_TITLE) == desktop.LAYER_TITLES and layer.UNMANAGED_ROOT is True
    assert layer.SeeThrough()._hot_keys_here()  # (the keys of the actions on the page: held by the event tap)


def test_the_layer_s_space_is_points_times_the_backing_scale_and_appkit_s_frames_are_its_own():
    assert layer.pixel_box((100.0, 50.0, 800.0, 600.0), 2.0) == (200, 100, 1800, 1300)
    assert layer.pixel_box((100.25, 50.0, 800.5, 600.0), 2.0) == (200, 100, 1801, 1300)  # (the frame's size)
    assert layer.pixel_box((100.0, 50.0, 800.0, 600.0), 1.0) == (100, 50, 900, 650)
    # a picture of 400 x 300 pixels at (200, 100) at a scale of 2 on a main display 900 points high: 200 x 150 points
    # at (100, 50) from its top left, so 700 points up from its bottom
    assert layer.appkit_frame((200, 100), (400, 300), 2.0, 900.0) == (100.0, 700.0, 200.0, 150.0)
    assert layer.appkit_frame((-300, 1000), (10, 10), 1.0, 900.0) == (-300.0, -110.0, 10.0, 10.0)  # (a display beside)
    assert layer.appkit_frame((0, 0), (10, 10), 0.0, 100.0) == (0.0, 90.0, 10.0, 10.0)  # (no scale: 1)
    boxes = ((0, 5, 30, 15), (0, 20, 10, 25))
    assert layer.takes_at((105, 60), (100, 50), boxes) and layer.takes_at((109, 74), (100, 50), boxes)
    assert not layer.takes_at((105, 66), (100, 50), boxes) and not layer.takes_at((130, 60), (100, 50), boxes)
    assert not layer.takes_at(None, (100, 50), boxes) and not layer.takes_at((105, 60), (100, 50), ())
    bounds = (200, 100, 1800, 1300)
    for point in ((198, 500), (205, 500), (1000, 95), (1795, 1295), (1810, 1310)):  # (its edges, inside or out)
        assert layer.on_frame_edge(point, bounds, 16), point
    for point in ((1000, 600), (150, 500), (1000, 1400), None):  # (the page; farther out than the reach; none)
        assert not layer.on_frame_edge(point, bounds, 16), point


def test_off_macos_off_the_main_thread_or_without_appkit_s_bridge_no_window_is_made_and_why_is_told(monkeypatch):
    if not layer.ON_MACOS:
        assert layer.SeeThrough.start() is None and layer.start_failure() == "not macOS"
        monkeypatch.setattr(layer, "_bridge", [])
        assert layer.bridge() is None and layer._bridge_why() == "not macOS"  # (pyobjc never looked for)
    monkeypatch.setattr(layer, "ON_MACOS", True)
    found: list = []
    thread = threading.Thread(target=lambda: found.append((layer.SeeThrough.start(), layer.start_failure())))
    thread.start()
    thread.join(10)
    assert found and found[0][0] is None and "main thread" in found[0][1]  # (Cocoa's rule: nothing asked of it)
    monkeypatch.setattr(layer, "bridge", lambda: None)
    monkeypatch.setattr(layer, "_bridge", ["pyobjc's AppKit bridge is not installed (pyobjc-framework-Cocoa: none)"])
    assert layer.SeeThrough.start() is None and "pyobjc-framework-Cocoa" in layer.start_failure()


def test_without_a_window_server_the_module_answers_as_for_no_window(monkeypatch):
    monkeypatch.setattr(quartz, "_cg", lambda: None)
    monkeypatch.setattr(quartz, "_ax", lambda: None)
    _real_front(monkeypatch)
    assert layer.cursor_pos() is None and not layer.button_down() and not layer.viewer_in_front(5)
    assert layer.virtual_screen() == (0, 0, 0, 0) and layer.viewer_dpi(5) == st.BASE_DPI
    assert layer.viewer_dpi(0) == st.BASE_DPI and layer.window_facts(5) is None and layer.window_facts(0) is None
    assert not layer.shell_at((1, 2)) and not layer.no_peek(5) and layer.cover_rects(5, (0, 0, 10, 10)) == []
    assert layer.space_scale() == 1.0


def test_the_module_s_answers_on_a_window_server_stood_in(server, monkeypatch):
    """`server`: tests/test_macos_desktop.py's window server - the viewer 11 (800 x 600 points at (100, 50) on the
    Retina display), a floating panel of another program's (19) and a window of TASlation's (13) over it; the layer's
    own window over the viewer as well (40), which counts as no window over it."""
    server.windows.insert(0, _window(40, (100, 50, 800, 600), layer=3, pid=os.getpid(), owner="Python",
                                     name=layer.TITLE))
    _real_front(monkeypatch)
    assert layer.virtual_screen() == (0, 0, 3360, 1080)  # (points: Tk's units on macOS)
    assert layer.viewer_dpi(11) == 192 and layer.viewer_dpi(20) == 96  # (the Retina display, the one beside it)
    layer._space[0] = 2.0
    assert layer.cursor_pos() == (300, 200)  # (the pointer at (150, 100) points)
    facts = layer.window_facts(11)
    assert facts["visible"] and not facts["iconic"] and facts["on_monitor"] and facts["rect"] == (100, 50, 900, 650)
    assert facts["alpha"] is None and facts["title"] == "Reader tab" and not facts["tool"]
    assert layer.window_facts(19)["alpha"] == 230 and layer.window_facts(18)["iconic"]  # (a panel at 0.9; minimised)
    assert layer.window_facts(99) is None
    hwnds: list[int] = []
    client = (200, 100, 1800, 1300)  # (the viewer at the scale of 2)
    assert layer.cover_rects(11, client, frozenset(), hwnds, 2.0) == [(1700, 1200, 2100, 1500)] and hwnds == [19]
    assert layer.cover_rects(11, client, {19}, scale=2.0) == []  # (the window 13 lies beside the page)
    assert layer.cover_rects(11, client, 0) == [(1700, 1200, 2100, 1500)]  # (the space's scale, 2, by default)
    assert not layer.viewer_in_front(11)  # (the Finder in front)
    server.front = 501
    assert not layer.viewer_in_front(11)  # (the answer kept FRONT_S)
    monkeypatch.setattr(layer, "FRONT_S", 0.0)
    assert layer.viewer_in_front(11) and not layer.viewer_in_front(18) and not layer.viewer_in_front(0)


def test_a_window_over_the_viewer_is_told_by_its_program_never_its_title(server):
    """The log's line of a window a patch or a pane meets (`cover_facts`, `describe_cover`): on macOS its program as
    the window server and libproc name it, above the ordinary windows or not, its opacity - never its title; the
    viewer's own process is not named, this process's is TASlation."""
    box = (1700, 1200, 2100, 1500)
    facts = layer.cover_facts(19, box, viewer_pid=501)  # (Notes' floating panel, at 0.9)
    assert (facts["class"], facts["program"], facts["topmost"], facts["alpha"], facts["box"]) == \
        ("Notes", "program503", True, 230, box)
    line = layer.describe_cover(facts)
    assert "Floating" not in line and "class Notes" in line and "topmost yes" in line and "layered ?" in line
    assert layer.cover_facts(11, box, viewer_pid=501)["class"] == windows_layer.NOT_NAMED  # (the viewer's program)
    assert layer.cover_facts(13, box)["program"] == windows_layer.OWN_PROGRAM  # (a window of this process's)
    assert layer.cover_facts(12, box)["topmost"] is False  # (an ordinary window of the Finder's)
    assert layer.cover_facts(99, box) == windows_layer.cover_facts(0, box)  # (gone: nothing known)
    over = layer.SeeThrough()
    over._viewer = 11
    assert [f["class"] for f in over._cover_facts(((19, box), (13, box), (12, box), (20, box)))] == \
        ["Notes", windows_layer.OWN_PROGRAM, "Finder"]  # (the first COVERS_TOLD; the viewer's process its own)


def test_the_window_s_looks_take_the_viewer_s_place_in_the_layer_s_space(server):
    over = layer.SeeThrough()
    assert over._viewer_state(11) == "" and over._viewer_state(18) == "minimised" and over._viewer_state(99) == "gone"
    assert over._viewer_state(11) == ""
    assert over._viewer_boxes(11) == ((200, 100, 1600, 1200), (200, 100, 1800, 1300))  # (no frame round it)
    assert layer.space_scale() == 2.0 and over._dpi_of(11) == 192
    server.at = (150.4, 100.6)
    assert over._cursor() == (300, 201)
    assert over._viewer_boxes(20) == ((1500, 100, 400, 300), (1500, 100, 1900, 400))  # (the display beside it: 1)
    assert layer.space_scale() == 1.0
    with pytest.raises(CaptureError):
        over._viewer_boxes(99)
    hwnds: list[int] = []
    assert over._covers_of(11, (100, 50, 900, 650), hwnds) == [(850, 600, 1050, 750)] and hwnds == [19]  # (scale 1)


def test_a_click_on_a_pane_is_a_press_and_its_release_on_the_part_that_takes_the_pointer():
    over = layer.SeeThrough()
    over._pane_input = {"left": ((0, 0, 60, 20), (0, 40, 60, 60))}
    over._pane_event("left", PRESS, 10, 10, 1)
    over._pane_event("left", MOVE, 11, 10, 0)  # (a drag on it: nothing)
    over._pane_event("left", RELEASE, 12, 11, 1)  # (on the plate it was pressed on)
    over._pane_event("left", PRESS, 10, 10, 1)
    over._pane_event("left", RELEASE, 10, 30, 1)  # (let go between the plates)
    over._pane_event("left", PRESS, 10, 10, 1)
    over._pane_event("left", RELEASE, 500, 10, 1)  # (let go far off: AppKit gives the pane the press's release)
    over._pane_event("left", RELEASE, 10, 45, 1)  # (a release with no press on the pane)
    over._pane_event("left", PRESS, 10, 45, layer.SECOND_BUTTON)
    over._pane_event("left", RELEASE, 10, 45, layer.SECOND_BUTTON)  # (another button)
    over._pane_event("left", PRESS, 10, 45, layer.WHEEL)  # (the wheel)
    over._pane_event("right", PRESS, 10, 10, 1)
    over._pane_event("right", RELEASE, 10, 10, 1)  # (the right pane takes the pointer nowhere yet)
    assert [(side, x, y) for side, x, y, _at in over.take_clicks()] == [("left", 12, 11)]


def _wants(over, name: str) -> dict:
    return dict(over._wants[name])


def test_the_pictures_and_the_panes_are_handed_to_the_main_thread_with_where_they_take_the_pointer():
    over = layer.SeeThrough()
    over._image_of = lambda bgra: ("image", bgra.shape)
    over._scale = 2.0
    scheduled = []
    over._schedule = lambda: scheduled.append(1)
    left = np.zeros((40, 30, 4), np.uint8)
    left[5:15, :, 3] = 255  # (one plate)
    over._pane_put("left", 2, left, (100, 50), (30, 40), True, True)
    want = _wants(over, "left")
    assert want["shown"] and want["image"] == ("image", (40, 30, 4)) and want["origin"] == (100, 50)
    assert want["size"] == (30, 40) and want["scale"] == 2.0 and want["takes"] == ((0, 5, 30, 15),) and scheduled
    assert over._pane_input["left"] == ((0, 5, 30, 15),)
    right = np.full((20, 20, 4), 255, np.uint8)
    over._pane_want["right"] = (7, right, (0, 0, 20, 20), ((2, 2, 8, 8),))
    over._pane_put("right", 3, right, (300, 50), (20, 20), True, True)
    serial = _wants(over, "right")["image_serial"]
    assert _wants(over, "right")["takes"] == ((2, 2, 8, 8),) and serial > want["image_serial"]  # (its plates alone)
    over._pane_put("right", 3, right, (310, 60), (20, 20), False, False)  # (the same picture: moved)
    assert _wants(over, "right")["origin"] == (310, 60) and _wants(over, "right")["image_serial"] == serial
    over._pane_unput("right", 3)
    assert not _wants(over, "right")["shown"] and _wants(over, "right")["takes"] == ()
    picture = np.zeros((10, 10, 4), np.uint8)
    assert over._put(0, picture, (5, 6), (10, 10), True, False)
    lettering = _wants(over, "lettering")
    assert lettering["shown"] and lettering["origin"] == (5, 6) and lettering["takes"] == ()  # (click-through)
    assert over._put(0, picture, (7, 8), (10, 10), False, True)
    assert _wants(over, "lettering")["origin"] == (7, 8)
    assert _wants(over, "lettering")["image_serial"] == lettering["image_serial"]  # (moved alone)
    assert over._put(0, np.zeros((12, 10, 4), np.uint8), (7, 8), (10, 12), False, True)  # (another size: drawn anew)
    assert _wants(over, "lettering")["image_serial"] > lettering["image_serial"]
    over._unput()
    assert not _wants(over, "lettering")["shown"]
    over._image_of = lambda bgra: None  # (no picture could be made)
    assert not over._put(0, picture, (5, 6), (10, 10), True, False)
    over._pane_put("left", 2, left, (100, 50), (30, 40), True, True)
    assert not _wants(over, "left")["shown"]
    scheduled.clear()
    over._right_plates((5, 5), {}, False)
    over._right_plates((5, 5), {}, False)  # (as it was: nothing asked)
    over._right_plates((5, 5), {}, True)  # (the button pressed)
    assert len(scheduled) == 2


class _Made:
    """An object of AppKit's as the layer makes and uses it, stood in: every call kept (its name and arguments)."""

    count = itertools.count(100)

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.number = next(_Made.count)

    @classmethod
    def alloc(cls):
        return cls()

    def windowNumber(self):  # noqa: N802
        return self.number

    def setLayer_(self, hosted):  # noqa: N802 - (a view's layer: given back by `layer`)
        self.calls.append(("setLayer_", hosted))
        self.hosted = hosted

    def layer(self):
        return self.__dict__.get("hosted", self)

    def asked(self, name: str) -> list[tuple]:
        return [call[1:] for call in self.calls if call[0] == name]

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(name)

        def call(*args):
            self.calls.append((name, *args))
            return self

        return call


def _appkit(monitors: list) -> SimpleNamespace:
    """AppKit's classes as the layer asks them, stood in: the pointer at (150, 100) points (AppKit's space: 800 up from
    the bottom of a main display 900 high), no button held."""
    cursors: list[str] = []
    event = SimpleNamespace(
        mouseLocation=lambda: SimpleNamespace(x=150.0, y=800.0), pressedMouseButtons=lambda: 0,
        addGlobalMonitorForEventsMatchingMask_handler_=lambda mask, handler: monitors.append(
            ("global", mask, handler)) or "global monitor",
        addLocalMonitorForEventsMatchingMask_handler_=lambda mask, handler: monitors.append(
            ("local", mask, handler)) or "local monitor",
        removeMonitor_=lambda monitor: monitors.append(("removed", monitor)))
    cursor = SimpleNamespace(**{name: (lambda n=name: SimpleNamespace(set=lambda: cursors.append(n)))
                                for name in set(layer.CURSORS.values())})
    return SimpleNamespace(NSEvent=event, NSCursor=cursor, NSColor=SimpleNamespace(clearColor=lambda: "clear"),
                           NSNull=SimpleNamespace(null=lambda: "null"), cursors=cursors,
                           NSScreen=SimpleNamespace(screens=lambda: [SimpleNamespace(
                               frame=lambda: SimpleNamespace(size=SimpleNamespace(height=900.0)))]))


def _bridge(monitors: list) -> SimpleNamespace:
    return SimpleNamespace(objc=SimpleNamespace(), appkit=_appkit(monitors), Panel=_Made, View=_Made, Caller=_Made,
                           Layer=SimpleNamespace(layer=_Made))


def test_the_windows_are_non_activating_click_through_panels_on_every_space_over_the_viewer(monkeypatch):
    """The three windows AppKit is asked for (`_make`): borderless non-activating panels that never become the key
    window, clear and shadowless, at a panel's level (the panes above the lettering), on every Space and over a
    full-screen one, out of the window cycling, never hidden while another program is in front, no animation, letting
    every press through until told otherwise, titled as the desktop leaves them out; a layer of their own with no
    animation; the monitors of the pointer's moves, the local one giving the event back. Closed: all of it undone."""
    monitors: list = []
    ns = _bridge(monitors)
    over = layer.SeeThrough()
    over._make(ns)
    assert set(over._panels) == {"lettering", "left", "right"} and over.hwnd == over._panels["lettering"].number
    assert over.panes == {side: over._panels[side].number for side in ("left", "right")}
    for name, panel in over._panels.items():
        (init,) = panel.asked("initWithContentRect_styleMask_backing_defer_")
        assert init[1] == layer.BORDERLESS | layer.NONACTIVATING_PANEL == 1 << 7 and init[2] == 2 and init[3] is False
        assert panel.asked("setLevel_") == [(3 if name == "lettering" else 4,)]  # (NSFloatingWindowLevel, above)
        assert panel.asked("setCollectionBehavior_") == [((1 << 0) | (1 << 6) | (1 << 8),)]
        assert panel.asked("setTitle_") == [(layer.TITLE if name == "lettering" else layer.PANE_TITLE,)]
        for asked, value in (("setOpaque_", False), ("setHasShadow_", False), ("setHidesOnDeactivate_", False),
                             ("setIgnoresMouseEvents_", True), ("setBackgroundColor_", "clear"),
                             ("setAnimationBehavior_", 2), ("setReleasedWhenClosed_", False)):
            assert panel.asked(asked) == [(value,)], (name, asked)
        view = over._views[name]
        assert panel.asked("setContentView_") == [(view,)] and view._ts_owner is over and view._ts_side == name
        assert view.asked("setWantsLayer_") == [(True,)]
        (hosted,) = view.asked("setLayer_")
        assert hosted[0].asked("setActions_")[0][0]["contents"] == "null"  # (a picture shows as it is set)
        assert over._applied[name] == {"shown": False, "ignore": True}
    assert [(kind, mask) for kind, mask, _handler in monitors] == [("global", 1 << 5), ("local", 1 << 5)]
    applied = []
    over._apply_safely = lambda: applied.append(1)
    assert monitors[1][2]("an event") == "an event" and monitors[0][2]("an event") is None and len(applied) == 2
    panels, views = dict(over._panels), dict(over._views)
    over._unmake()
    assert ("removed", "global monitor") in monitors and ("removed", "local monitor") in monitors
    assert over.hwnd == 0 and over.panes == {} and over._closed and over._caller._ts_owner is None
    assert all(p.asked("orderOut_") == [(None,)] and p.asked("close") == [()] for p in panels.values())
    assert all(v._ts_owner is None for v in views.values())  # (AppKit's late events reach nothing)


def test_the_main_thread_applies_the_newest_decisions_and_where_each_window_takes_the_pointer(monkeypatch):
    monitors: list = []
    ns = _bridge(monitors)
    over = layer.SeeThrough()
    over._make(ns)
    monkeypatch.setattr(quartz, "main_height", lambda: 900.0)
    over._schedule = lambda: None  # (applied below, as the main thread would)
    # the lettering: 400 x 300 pixels at (200, 100) at a scale of 2, taking the pointer on its left half (editing)
    over._want("lettering", shown=True, image="picture", image_serial=1, origin=(200, 100), size=(400, 300),
               scale=2.0, takes=((0, 0, 200, 300),))
    over._apply()
    panel, view = over._panels["lettering"], over._views["lettering"]
    assert panel.asked("setFrame_display_") == [(((100.0, 700.0), (200.0, 150.0)), False)]
    assert view.layer().asked("setContents_") == [("picture",)] and view.layer().asked("setContentsScale_") == [(2.0,)]
    assert panel.asked("orderFrontRegardless") == [()] and view._ts_scale == 2.0
    assert panel.asked("setIgnoresMouseEvents_")[-1] == (False,)  # (the pointer at (300, 200): its left half)
    over._apply()  # (nothing changed: nothing asked again)
    assert len(panel.asked("setFrame_display_")) == 1 and len(view.layer().asked("setContents_")) == 1
    over._want("lettering", origin=(400, 100))  # (moved: the pointer beside it now)
    over._apply()
    assert panel.asked("setFrame_display_")[-1] == (((200.0, 700.0), (200.0, 150.0)), False)
    assert panel.asked("setIgnoresMouseEvents_")[-1] == (True,) and len(view.layer().asked("setContents_")) == 1
    ns.appkit.NSEvent.pressedMouseButtons = lambda: 1  # (a button held: a press keeps its window to its release)
    over._want("lettering", origin=(200, 100))
    over._apply()
    assert panel.asked("setIgnoresMouseEvents_")[-1] == (True,)
    ns.appkit.NSEvent.pressedMouseButtons = lambda: 0
    over._apply()
    assert panel.asked("setIgnoresMouseEvents_")[-1] == (False,)
    with over._ui_lock:
        over._cursor_wanted = "move"
    over._apply()
    assert ns.appkit.cursors == ["pointingHandCursor"]  # (over the page while editing: what a press there does)
    over._want("lettering", shown=False, takes=())
    over._apply()
    assert panel.asked("orderOut_") == [(None,)] and panel.asked("setIgnoresMouseEvents_")[-1] == (True,)
    over._closed = True
    over._want("left", shown=True, image="pane", image_serial=2, origin=(0, 0), size=(10, 10), scale=1.0, takes=())
    over._apply()  # (closed: nothing)
    assert over._panels["left"].asked("orderFrontRegardless") == []


def test_the_window_s_whole_life_without_a_window_server(monkeypatch):
    """`start` (here with AppKit stood in, on the main thread): the windows made, the thread running its looks (no
    viewer: nothing shown), the main thread asked to apply; `close` on the main thread: the thread ended, the windows
    closed at once."""
    monitors: list = []
    ns = _bridge(monitors)
    monkeypatch.setattr(layer, "ON_MACOS", True)
    monkeypatch.setattr(layer, "bridge", lambda: ns)
    over = layer.SeeThrough.start()
    assert over is not None and layer.start_failure() == "" and over._thread.is_alive()
    caller = over._caller
    assert _until(lambda: over.counts["looks"] >= 2, 5.0) and over.counts["errors"] == 0
    panels = dict(over._panels)
    over.close()
    assert not over._thread.is_alive() and over.hwnd == 0 and over._closed
    # (the thread's end: every window hidden, asked of the main thread - which closed them at once besides)
    assert ("performSelectorOnMainThread_withObject_waitUntilDone_", "taslationApply:", None, False) in caller.calls
    assert all(not want["shown"] for want in over._wants.values())
    assert all(panel.asked("close") == [()] for panel in panels.values())


def test_appkit_s_events_go_to_the_window_thread_in_the_picture_s_pixels():
    over = layer.SeeThrough()

    class View:
        _ts_side, _ts_scale = "left", 2.0

        def __init__(self, owner):
            self._ts_owner = owner

        def convertPoint_fromView_(self, point, view):  # noqa: N802 - (a flipped view: y downwards as it is)
            return SimpleNamespace(x=point[0], y=point[1])

    class Event:
        def __init__(self, at, flags=0):
            self.at, self.flags = at, flags

        def locationInWindow(self):  # noqa: N802
            return self.at

        def modifierFlags(self):  # noqa: N802
            return self.flags

    view = View(over)
    layer._took(view, Event((10.4, 20.6)), PRESS, layer.FIRST_BUTTON)
    layer._took(view, Event((10.4, 20.6), layer.CONTROL), PRESS, layer.FIRST_BUTTON)  # (Control: the second button)
    layer._took(view, Event((11.0, 21.0), layer.SHIFT), MOVE, 0)
    assert list(over._events) == [("left", PRESS, 20, 41, 1, 0), ("left", PRESS, 20, 41, 3, layer.CONTROL),
                                  ("left", MOVE, 22, 42, 0, layer.SHIFT)]
    assert over._wake.is_set()
    layer._took(view, None, PRESS, 1)  # (whatever goes wrong in AppKit's callback: nothing raised)
    view._ts_owner = None
    layer._took(view, Event((1.0, 1.0)), PRESS, 1)  # (the window closed)
    assert len(over._events) == 3
    over._wake.clear()
    started = time.monotonic()
    over._wait()  # (events queued: at once)
    assert time.monotonic() - started < layer.LOOK_S
    over._pane_input = {"left": ((0, 0, 60, 60),)}
    over._events.clear()
    over._events.extend([("left", PRESS, 20, 41, 1, 0), ("left", RELEASE, 22, 42, 1, 0),
                         ("lettering", PRESS, 5, 5, 1, 0)])  # (the lettering's: no edit while not editing)
    over._pump()
    assert [(side, x, y) for side, x, y, _at in over.take_clicks()] == [("left", 22, 42)] and not over._events
    started = time.monotonic()
    over._wait()  # (nothing: LOOK_S at the most)
    assert time.monotonic() - started < layer.LOOK_S + 0.5


def _covered(boxes, size) -> np.ndarray:
    covered = np.zeros((size[1], size[0]), bool)
    for left, top, right, bottom in boxes:
        assert not covered[top:bottom, left:right].any()  # (no two boxes share a pixel)
        covered[top:bottom, left:right] = True
    return covered


def test_while_editing_the_page_takes_the_pointer_with_each_picture_and_nowhere_when_it_ends():
    over = layer.SeeThrough()
    over.hwnd = 9
    over._image_of = lambda bgra: ("image", bgra.shape)
    over._covers = [(520, 310, 540, 330)]  # (a window over the viewer, in the layer's space)
    over.set_ground(True)
    over._edit_take(True, [])
    assert over._edit_takes and _wants(over, "lettering")["takes"] == ()  # (with the picture of the look that follows)
    over._last_look = (None, (), st.Seen(), 1, 0.0, (500, 300), (90, 80), False)
    over._show_look(*over._last_look)  # (Windows' drawing itself: the page with no marks, the window's hole in it)
    takes = _wants(over, "lettering")["takes"]
    assert takes == tuple(layer.edit_input((90, 80), ((20, 10, 40, 30),))) and _wants(over, "lettering")["shown"]
    assert np.array_equal(_covered(takes, (90, 80)), over._picture[:, :, 3] > 0)
    over.set_ground(False)
    over._edit_take(False, [])
    assert _wants(over, "lettering")["takes"] == ()  # (click-through at once)
    over._show_look(*over._last_look)  # (Reader mode, nothing on the page to show: hidden)
    assert not _wants(over, "lettering")["shown"]


def _editing() -> layer.SeeThrough:
    """macOS's window editing a page with the boxes A and B (its drawing kept, not made)."""
    over = layer.SeeThrough()
    over.hwnd = 9
    over.drawn = []

    def draw(chosen, shown, origin, size, *rest):
        over.drawn.append((shown, rest[3] if len(rest) > 3 else None))
        over._shown = (chosen.serial if chosen is not None else -1, shown, origin, size, rest[4] if len(rest) > 4
                       else None)

    over._draw = draw
    chosen = SimpleNamespace(serial=7, key=5, patches=[SimpleNamespace(box=A), SimpleNamespace(box=B)])
    over.set_edit(st.Marks(key=5, boxes=(A, B), serial=4))
    over._edit_take(True, [chosen])
    over._last_look = (chosen, (0, 1), st.Seen(), 1, 0.0, (500, 300), (900, 800), True)
    over._show_look(*over._last_look)
    return over


def test_editing_on_macos_a_click_a_drag_and_a_corner_drag_go_to_the_tk_thread_as_on_windows():
    over = _editing()
    assert over._edit_takes
    over._edit_event(PRESS, 150, 130, 1, 0)  # (on A: a click)
    assert over.pressing() and over._cursor_wanted == "move"  # (the hand: a click chooses it)
    over._edit_event(RELEASE, 151, 131, 1, 0)
    over._edit_event(PRESS, 150, 130, 1, layer.SHIFT)  # (with Shift: a drag all the same)
    over._edit_event(MOVE, 170, 140, 0, layer.SHIFT)
    assert over._cursor_wanted == "drag" and layer.CURSORS["drag"] == "closedHandCursor"
    over._edit_event(RELEASE, 170, 140, 1, 0)
    over._edit_event(PRESS, 200, 160, 1, 0)  # (A's corner)
    over._edit_event(MOVE, 220, 180, 0, 0)
    over._edit_event(RELEASE, 220, 180, 1, 0)
    over._edit_event(PRESS, 150, 130, 1, layer.SHIFT)
    over._edit_event(RELEASE, 150, 130, 1, layer.SHIFT)
    events = over.take_edits()
    assert [e["kind"] for e in events] == ["click", "move", "resize", "click"]
    assert events[0]["shift"] is False and events[3]["shift"] is True
    assert events[1]["boxes"] == {0: (120, 110, 220, 170)} and events[2]["boxes"] == {0: (100, 100, 220, 180)}
    over._edit_event(PRESS, 250, 130, 1, 0)  # (the empty ground between them: a rectangle drawn)
    over._edit_event(MOVE, 290, 170, 0, 0)
    assert over._cursor_wanted == "add"
    over._edit_event(RELEASE, 290, 170, 1, 0)
    (drawn,) = over.take_edits()
    assert drawn["kind"] == "draw" and drawn["box"] == (250, 130, 290, 170)


def test_editing_on_macos_the_second_button_gives_a_press_up_and_the_others_reach_nothing():
    over = _editing()
    over._edit_event(PRESS, 150, 130, 1, 0)
    over._edit_event(MOVE, 190, 150, 0, 0)
    over._edit_event(PRESS, 190, 150, layer.SECOND_BUTTON, 0)  # (the second button - or Control: the drag given up)
    over._edit_event(RELEASE, 190, 150, 1, 0)  # (its release: nothing more)
    assert over._press is None and over.take_edits() == []
    over._edit_event(PRESS, 150, 130, 1, 0)
    for button in (layer.MIDDLE_BUTTON, layer.WHEEL):  # (taken, nothing done)
        over._edit_event(PRESS, 150, 130, button, 0)
        over._edit_event(RELEASE, 150, 130, button, 0)
    assert over._press is not None and over.take_edits() == []
    over._edit_event(RELEASE, 150, 130, 1, 0)
    assert [e["kind"] for e in over.take_edits()] == ["click"]
    over.set_edit(st.Marks(key=5, boxes=(A, B), adding=True, serial=5))
    over._show_look(*over._last_look)
    over._edit_event(PRESS, 400, 300, layer.SECOND_BUTTON, 0)  # (a region to add: given up)
    (given_up,) = over.take_edits()
    assert given_up["kind"] == "add" and given_up["box"] is None
    over._edit_take(False, [])  # (Reader mode: the window's events are no edits)
    assert _wants(over, "lettering")["takes"] == ()  # (click-through at once)
    over._edit_event(PRESS, 150, 130, 1, 0)
    assert over._press is None


def test_editing_on_macos_a_press_held_with_the_button_up_is_given_up_but_not_before_its_release_is_read(monkeypatch):
    held = [True]
    monkeypatch.setattr(layer, "button_down", lambda: held[0])
    over = _editing()
    over._edit_event(PRESS, 150, 130, 1, 0)
    over._edit_event(MOVE, 170, 140, 0, 0)
    held[0] = False  # (the button up: its release on its way from the main thread)
    over._events.append(("lettering", RELEASE, 170, 140, 1, 0))
    over._edit_held()
    assert [e["kind"] for e in over.take_edits()] == ["move"] and over._press is None
    over._edit_event(PRESS, 150, 130, 1, 0)
    over._edit_held()  # (no release yet: it may still come)
    assert over._press is not None
    monkeypatch.setattr(layer, "EDIT_HELD_S", 0.0)
    over._edit_held()  # (none came within EDIT_HELD_S: given up)
    assert over._press is None and over.take_edits() == []
    held[0] = True
    over._edit_event(PRESS, 150, 130, 1, 0)
    over._edit_held()  # (held: kept)
    over._edit_held()
    assert over._press is not None


def test_editing_on_macos_a_new_press_waits_for_its_own_release(monkeypatch):
    """A press of the first button begins anew the time its release is waited for - the line macOS's `_edit_event`
    adds to the code it shares with X11's layer (`capture.layerpointer`): the wait a press before it began gives up
    no press at the look that finds the button up."""
    monkeypatch.setattr(layer, "button_down", lambda: False)
    monkeypatch.setattr(layer, "EDIT_HELD_S", 0.0)
    over = _editing()
    over._edit_event(PRESS, 150, 130, 1, 0)
    over._edit_held()  # (the button up, no release read: the wait begins)
    assert over._press is not None
    over._edit_event(PRESS, 150, 130, 1, 0)  # (pressed again, the first press's release never read)
    over._edit_held()  # (its own wait begins: not given up at once)
    assert over._press is not None
    over._edit_held()
    assert over._press is None


def test_a_press_on_the_page_or_a_pane_makes_the_viewer_the_window_in_front_by_windows_rule(monkeypatch):
    # the windows that may be in front: another program's (50), a dialog of TASlation's over its hidden window 3 (60),
    # the viewer's (7)
    facts = {50: (4242, (50, 50, 0)), 60: (os.getpid(), (60, 60, 3)), 7: (4343, (7, 7, 0))}
    front, asked, ok = [50], [], [True]
    monkeypatch.setattr(desktop, "foreground_window", lambda: front[0])
    monkeypatch.setattr(desktop, "front_facts", lambda hwnd: facts.get(hwnd, (0, ())))
    monkeypatch.setattr(desktop, "give_foreground", lambda hwnd, wait=True: asked.append((hwnd, wait)) or ok[0])
    over = _editing()
    over._viewer, over._root = 7, 3
    over._edit_event(PRESS, 250, 130, 1, 0)  # (the empty ground, another program in front: the way back to the book)
    assert asked == [(7, False)] and over._press is None  # (asked, not waited for; the press does nothing else)
    assert [n["ev"] for n in over.notes][-2:] == ["woke", "woke_only"] and over.counts["woke"] == 1
    over._edit_event(PRESS, 150, 130, 1, 0)  # (on a box: it takes hold of it all the same)
    assert len(asked) == 2 and over._press is not None
    over._edit_event(RELEASE, 150, 130, 1, 0)
    assert [e["kind"] for e in over.take_edits()] == ["click"]
    for in_front in (7, 60):  # (the viewer in front; a dialog of TASlation's, where the person types)
        front[0] = in_front
        over._edit_event(PRESS, 250, 130, 1, 0)
        over._edit_event(RELEASE, 250, 130, 1, 0)
        assert len(asked) == 2
    assert [e["kind"] for e in over.take_edits()] == ["ground", "ground"]
    front[0] = 0  # (none in front)
    over._pane_event("left", PRESS, 10, 10, layer.WHEEL)  # (the wheel on a pane: the viewer first too)
    assert asked[-1] == (7, False) and len(asked) == 3
    ok[0] = False  # (it could not be asked: no Accessibility permission and AppKit's request refused, or minimised)
    over._pane_event("right", PRESS, 10, 10, 1)
    assert over.counts["woke_failed"] == 1 and over.notes[-1]["ok"] == 0
    over._viewer = 0  # (no viewer followed: nothing)
    over._pane_event("left", PRESS, 10, 10, 1)
    assert len(asked) == 4


def test_a_press_on_the_viewer_s_frame_edge_hides_the_panes_until_the_release(monkeypatch):
    """Windows' rule on macOS's frame: a press within SIZING_IN_PX of its edge, inside or out (macOS sizes a window
    from a band along its edges), held since; never in full screen."""
    full = {"on": False}
    monkeypatch.setattr(desktop, "is_fullscreen", lambda hwnd: full["on"])
    over = layer.SeeThrough()
    over._dpi = 192
    bounds = (200, 100, 1800, 1300)
    reach = st.scaled(windows_layer.SIZING_IN_PX, 192)
    assert not over._sizing_tick(5, (205, 500), False, bounds)  # (no button)
    assert over._sizing_tick(5, (200 - reach + 1, 500), True, bounds)  # (pressed just outside the frame)
    assert over._sizing_tick(5, (1000, 700), True, bounds)  # (held: the edge goes with the pointer)
    assert over.report_facts()["sizing"]
    over._geometry = ("as it was",)
    assert not over._sizing_tick(5, (1000, 700), False, bounds) and over._geometry is None  # (let go: placed again)
    assert not over._sizing_tick(5, (1000, 700), True, bounds)  # (pressed on the page)
    over._sizing_tick(5, (1000, 700), False, bounds)
    full["on"] = True
    assert not over._sizing_tick(5, (205, 500), True, bounds)  # (in full screen: no edge to size by)


# ------------------------------------------------------------------ on macOS: the layer over the stand-in viewer
# The layer in a child Python of its own: Tk's root (withdrawn) on its main thread, the layer started there over the
# stand-in viewer (argv[1]: its window's number) once its frames come; one command a line on its input, each answered by
# one line of JSON (`facts` after it): "patch L T R B" (a yellow patch of the page the viewer shows now, its box in the
# viewer's pixels), "panes L T R B L T R B" (the side panes at those boxes: the left one dark grey in two plates, the
# right one white, its plate its top left 20 x 20), "nopanes", "ground 1" / "ground 0" (editing on the page, or not),
# "hit X Y" (the window a press at that point of the screen, in points, would go to - AppKit's hit test, asked in this
# process at each facts after it: `hit`), "facts", "close" (the layer closed), "quit".
LAYER_CHILD = r"""
import faulthandler, json, os, select, sys, tkinter as tk

import numpy as np

faulthandler.dump_traceback_later(60)  # (where it stands, on its error output, should it say nothing for so long)
from taslation import seethrough as st
from taslation.capture.macos import desktop, layer, quartz, stream

viewer = int(sys.argv[1])
root = tk.Tk(className="layerchild")
root.withdraw()
root.update()
came = stream.latest(viewer, 10.0) is not None
over = layer.SeeThrough.start()
pending = [b""]
hit_at = [None]


def jsonable(value):
    if isinstance(value, (set, frozenset, tuple)):
        return list(value)
    return value.item() if hasattr(value, "item") else str(value)


def facts():
    root.update()
    if over is None:
        return {"started": False, "failure": layer.start_failure(), "frames": came}
    point = layer.cursor_pos()
    out = {"started": True, "frames": came, "pid": os.getpid(), "hwnd": over.hwnd, "panes": over.panes,
           "own": sorted(over.own_windows()), "scale": layer.space_scale(), "shown": over.shown(),
           "why": over.why_not_shown(), "pointer": point, "front_pid": quartz.front_pid(), "windows": {},
           "pane_shown": {side: over.pane_shown(side) for side in layer.PANES}, "errors": over.counts["errors"],
           "levels": {name: int(panel.level()) for name, panel in over._panels.items()},
           "hit": None if hit_at[0] is None else quartz.window_number_at(*hit_at[0])}
    with over._ui_lock:
        wants = {name: dict(want) for name, want in over._wants.items()}
    for name in layer.WINDOWS:
        want, done = wants[name], over._applied.get(name, {})
        out["windows"][name] = {"shown": bool(done.get("shown")), "ignore": done.get("ignore"),
                                "want_shown": bool(want["shown"]), "origin": list(want["origin"]),
                                "size": list(want["size"]), "takes": len(want["takes"]),
                                "takes_here": bool(want["shown"] and layer.takes_at(point, want["origin"],
                                                                                     want["takes"]))}
    return out


def patch(left, top, right, bottom):
    rgb = np.asarray(desktop.capture_window(viewer))
    height, width = rgb.shape[:2]
    bgra = np.zeros((bottom - top, right - left, 4), np.uint8)
    bgra[:] = (50, 250, 250, 255)
    over.present(1, (width, height), (st.Patch((left, top, right, bottom), bgra),), True,
                 st.page_sign(rgb, (0, 0, width, height)))


def panes(*box):
    l0, t0, r0, b0, l1, t1, r1, b1 = box
    left = np.zeros((b0 - t0, r0 - l0, 4), np.uint8)
    quarter = (b0 - t0) // 4
    left[:quarter] = (40, 40, 40, 255)  # two plates, a clear row between them
    left[2 * quarter:3 * quarter] = (40, 40, 40, 255)
    right = np.full((b1 - t1, r1 - l1, 4), 255, np.uint8)
    over.set_panes((left, (l0, t0, r0, b0)), (right, (l1, t1, r1, b1), ((0, 0, 20, 20),)))


def command(line):
    words = line.split()
    if not words or over is None:
        return
    if words[0] == "patch":
        patch(*map(int, words[1:5]))
    elif words[0] == "panes":
        panes(*map(int, words[1:9]))
    elif words[0] == "nopanes":
        over.set_panes(None, None)
    elif words[0] == "ground":
        over.set_ground(words[1] == "1")
    elif words[0] == "hit":
        hit_at[0] = (float(words[1]), float(words[2]))
    elif words[0] == "close":
        over.close()


def look():
    while select.select([sys.stdin], [], [], 0)[0]:
        chunk = os.read(sys.stdin.fileno(), 4096)
        if not chunk:
            root.destroy()
            return
        pending[0] += chunk
    while b"\n" in pending[0]:
        line, pending[0] = pending[0].split(b"\n", 1)
        text = line.decode("utf-8").strip()
        if text == "quit":
            if over is not None:
                over.close()
            root.destroy()
            return
        command(text)
        print(json.dumps(facts(), default=jsonable), flush=True)
    root.after(20, look)


if over is not None:
    over.follow(viewer)
print(json.dumps(facts(), default=jsonable), flush=True)
faulthandler.cancel_dump_traceback_later()
root.after(20, look)
root.mainloop()
stream.close(wait=True)
"""


def start_layer(tmp_path, viewer: int) -> SimpleNamespace:
    """The layer's child Python (`LAYER_CHILD`, `standins.start_child`) over the viewer's window *viewer*: `first` its
    first facts (started or why not), `send` a command and its facts after it, `stop` it ended."""
    env = {**os.environ, "PYTHONPATH": str(CHECKOUT) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    child = start_child(LAYER_CHILD, [str(viewer)], tmp_path / "layer-errors.txt", quit_s=15.0, env=env,
                        cwd=str(CHECKOUT))
    try:
        child.first = _line(child.proc, child.told, 60.0)
    except BaseException:
        child.stop()
        raise
    return child


@pytest.fixture
def mac_layer(mac_standin, tmp_path):
    """The layer's child (`start_layer`) over the stand-in viewer, with where the stand-in's canvas lies in the
    viewer's pixels (`canvas`: its top left) and the viewer's place in the layer's space (`origin`, `scale`)."""
    hwnd = mac_standin.hwnd
    child = start_layer(tmp_path, hwnd)
    try:
        assert child.first.get("started"), f"the layer did not start: {child.first} {child.told()}"
        assert child.first.get("frames"), f"no frame of the stand-in came to the layer's child: {child.told()}"
        bounds = quartz.window(hwnd).bounds
        scale = desktop.backing_scale(hwnd)
        f = mac_standin.facts
        canvas = (round((f["x"] - bounds[0]) * scale), round((f["y"] - bounds[1]) * scale))
        yield SimpleNamespace(child=child, standin=mac_standin, hwnd=hwnd, bounds=bounds, scale=scale, canvas=canvas,
                              origin=layer.pixel_box(bounds, scale)[:2], facts=f, tmp_path=tmp_path)
    finally:
        child.stop()


def _on_screen(see, box) -> tuple[int, ...]:
    """The colour on the screen of *box* (left, top, right, bottom: the viewer's pixels, its edges left out)."""
    s = see.scale
    left, top, right, bottom = (v / s for v in box)
    shot = np.asarray(desktop.capture_screen_rect(see.bounds[0] + left, see.bounds[1] + top, right - left,
                                                  bottom - top))
    return _colour(shot[3:-3, 3:-3, :3])


def _at(see, x: float, y: float) -> tuple[float, float]:
    """The point of the screen (points) of the viewer's pixel (*x*, *y*)."""
    return see.bounds[0] + x / see.scale, see.bounds[1] + y / see.scale


def _hit(see, x: float, y: float) -> int | None:
    """The window a press at the viewer's pixel (*x*, *y*) would go to (AppKit's hit test: asked, not tried), asked in
    the layer's child - a process with an application of AppKit's (Tk's), as TASlation's own is wherever its window
    runs. (Asked in the tests' process, which has none - Tk is refused there -, it answered 0 on the runner where the
    stand-in and the layer's pane lay under the point: ci/linux-26. `_hit_here` asks there, for the notices.)"""
    px, py = _at(see, x, y)
    return see.child.send(f"hit {px!r} {py!r}").get("hit")


def _hit_here(see, x: float, y: float) -> int | None:
    """`_hit` asked in the tests' own process (no application of AppKit's): said, not checked."""
    return quartz.window_number_at(*_at(see, x, y))


def _warp(point: tuple[float, float]) -> bool:
    """The pointer moved to *point* (points) - under `MAC_KEYS` alone, onto the runner's own stand-in - without an
    event of a move (CoreGraphics' warp); whether it is there now."""
    lib = ctypes.CDLL(quartz.CORE_GRAPHICS)
    lib.CGWarpMouseCursorPosition.argtypes = [quartz.CGPoint]
    lib.CGWarpMouseCursorPosition.restype = ctypes.c_int32
    lib.CGWarpMouseCursorPosition(quartz.CGPoint(*point))
    at = quartz.pointer()
    return at is not None and abs(at[0] - point[0]) < 1.5 and abs(at[1] - point[1]) < 1.5


def _consistent(facts: dict) -> bool:
    """Whether each window lets the pointer through exactly where it does not take it, as it is now."""
    return all(w["ignore"] is (not w["takes_here"]) for w in facts["windows"].values())


def _patch_box(see) -> tuple[int, int, int, int]:
    cx, cy = see.canvas
    s = see.scale
    return cx + round(20 * s), cy + round(40 * s), cx + round(60 * s), cy + round(70 * s)


def test_a_page_s_patch_shows_over_the_page_it_was_made_for_letting_every_press_through(mac_layer, capsys):
    see = mac_layer
    first = see.child.first
    own = set(first["own"])
    assert len(own) == 3 and first["hwnd"] in own and all(n > 0 for n in own)
    # (the levels AppKit gives the windows as they are made; the window server's own word on a window's level is
    # read once it is on the screen - its answer for one never shown is not promised: ci/linux-65 had a pane not shown
    # yet at the level 0 with bounds of 0 x 0, the runs before at 4 -, here for the lettering, below for the panes)
    assert first["levels"] == {"lettering": layer.LETTERING_LEVEL, "left": layer.PANE_LEVEL,
                               "right": layer.PANE_LEVEL}
    for number in own:  # (the window server's own windows of the layer; none of the list's)
        w = quartz.window(number)
        assert w is not None and w.pid == see.child.proc.pid
        assert not w.onscreen or w.layer == (layer.LETTERING_LEVEL if number == first["hwnd"] else layer.PANE_LEVEL)
        assert not desktop.counts_over(w, False, own_pid=see.child.proc.pid)
    assert not any(w.hwnd in own for w in desktop.list_windows(True))
    box = _patch_box(see)
    see.child.send("patch " + " ".join(map(str, box)))
    found: dict = {}
    assert _until(lambda: found.update(see.child.send("facts")) or found["shown"] is not None), found
    serial, drawn, origin, size = found["shown"]
    assert drawn == [0] and tuple(origin) == see.origin and found["scale"] == see.scale
    assert tuple(size) == quartz.pixels_of(see.bounds[2:], see.scale)
    assert _until(lambda: _close(_on_screen(see, box), YELLOW)), _on_screen(see, box)
    beside = (box[0], box[3] + round(20 * see.scale), box[2], box[3] + round(50 * see.scale))
    assert _close(_on_screen(see, beside), RED)  # (clear elsewhere: the viewer shows)
    lettering = found["windows"]["lettering"]
    assert lettering["shown"] and lettering["ignore"] is True and lettering["takes"] == 0  # (Reader mode)
    shown = quartz.window(first["hwnd"])  # (on the screen now: the window server's word on its level)
    assert shown is not None and shown.onscreen and shown.layer == layer.LETTERING_LEVEL, shown
    assert _hit(see, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2) not in own  # (a press there: the viewer's)
    with capsys.disabled():
        print(f"\n::notice title=The layer's child::process {found['pid']}, the application in front "
              f"{found['front_pid']}, the pointer {found['pointer']} (the layer's space, scale {found['scale']})",
              flush=True)

    f = see.facts
    cover = start_standin(see.tmp_path, "cover", "Cover", f"60x60+{f['x'] + 10}+{f['y'] + 30}", "cover")
    try:
        assert _until(lambda: found.update(see.child.send("facts")) or found["why"].get("covered") == [0]), found
        assert found["shown"] is None
    finally:
        cover.stop()
    assert _until(lambda: found.update(see.child.send("facts")) or found["shown"] is not None), found
    see.standin.send("recolour")  # (another page: the patch is not of it)
    assert _until(lambda: found.update(see.child.send("facts")) or found["shown"] is None), found
    assert _until(lambda: _close(_on_screen(see, box), GREEN)), _on_screen(see, box)
    assert found["errors"] == 0


def test_the_panes_lie_beside_the_page_taking_the_pointer_on_their_plates_alone(mac_layer, capsys):
    see = mac_layer
    cx, cy = see.canvas
    s = see.scale
    left = (cx + round(10 * s), cy + round(10 * s), cx + round(10 * s) + 60, cy + round(10 * s) + 80)
    right = (cx + round(100 * s), cy + round(120 * s), cx + round(100 * s) + 50, cy + round(120 * s) + 50)
    found: dict = {}
    see.child.send("panes " + " ".join(map(str, left + right)))
    assert _until(lambda: found.update(see.child.send("facts")) or all(found["pane_shown"].values())), found
    ox, oy = see.origin
    assert tuple(found["pane_shown"]["left"]) == (ox + left[0], oy + left[1], ox + left[2], oy + left[3])
    assert tuple(found["pane_shown"]["right"]) == (ox + right[0], oy + right[1], ox + right[2], oy + right[3])
    plate = (left[0], left[1], left[2], left[1] + 20)
    assert _until(lambda: _close(_on_screen(see, plate), (40, 40, 40))), _on_screen(see, plate)
    assert found["windows"]["left"]["takes"] == 2 and found["windows"]["right"]["takes"] == 1
    for side in layer.PANES:  # (on the screen now: the window server's word on their level, over the lettering's)
        pane = quartz.window(found["panes"][side])
        assert pane is not None and pane.onscreen and pane.layer == layer.PANE_LEVEL, (side, pane)
    assert _until(lambda: found.update(see.child.send("facts")) or _consistent(found)), found
    if may_send_mac_keys():  # (the pointer onto the left pane's plate, then between its plates)
        was = quartz.pointer()
        hits = []
        try:
            for (x, y), pane in (((left[0] + 30, left[1] + 10), True), ((left[0] + 30, left[1] + 30), False)):
                assert _warp(_at(see, x, y)), quartz.pointer()
                assert _until(lambda: found.update(see.child.send("facts")) or
                              found["windows"]["left"]["ignore"] is (not pane)), found
                window = found["panes"]["left"]
                took = _until(lambda: (_hit(see, x, y) == window) is pane, 3.0)  # (the window server's own time)
                hits.append((pane, _hit(see, x, y), _hit_here(see, x, y)))
                assert took, (x, y, hits, found)
        finally:
            if was is not None:
                _warp(was)
            with capsys.disabled():
                print(f"\n::notice title=The panes' hit test::the left pane {found['panes']['left']}, the stand-in "
                      f"{see.hwnd}: (on its plate, asked in the layer's process, in the tests') {hits}", flush=True)
    else:
        with capsys.disabled():
            print("\n::notice title=The panes' hit test::not tried: the pointer is moved only where the workflow "
                  "allows it (TASLATION_TEST_MAC_KEYS)", flush=True)
    see.child.send("nopanes")
    assert _until(lambda: found.update(see.child.send("facts")) or not any(found["pane_shown"].values())), found
    assert _until(lambda: found.update(see.child.send("facts")) or not any(
        w["shown"] for side, w in found["windows"].items() if side != "lettering")), found


def test_while_editing_the_lettering_takes_the_pointer_over_the_page(mac_layer, capsys):
    see = mac_layer
    box = _patch_box(see)
    found: dict = {}
    see.child.send("patch " + " ".join(map(str, box)))
    assert _until(lambda: found.update(see.child.send("facts")) or found["shown"] is not None), found
    see.child.send("ground 1")
    assert _until(lambda: found.update(see.child.send("facts")) or found["windows"]["lettering"]["takes"] > 0), found
    assert _until(lambda: found.update(see.child.send("facts")) or _consistent(found)), found
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    if may_send_mac_keys():  # (the pointer onto the page: a press there is the lettering's now)
        was = quartz.pointer()
        try:
            assert _warp(_at(see, x, y)), quartz.pointer()
            assert _until(lambda: found.update(see.child.send("facts")) or
                          found["windows"]["lettering"]["ignore"] is False), found
            took = _until(lambda: _hit(see, x, y) == found["hwnd"], 3.0)  # (the window server's own time)
            with capsys.disabled():
                print(f"\n::notice title=Editing's hit test::the lettering's window {found['hwnd']}, the stand-in "
                      f"{see.hwnd}: asked in the layer's process {_hit(see, x, y)}, in the tests' "
                      f"{_hit_here(see, x, y)}", flush=True)
            assert took, (_hit(see, x, y), _hit_here(see, x, y), found)
            see.child.send("ground 0")  # (Reader mode: every press through again)
            assert _until(lambda: found.update(see.child.send("facts")) or
                          found["windows"]["lettering"]["ignore"] is True), found
            assert _until(lambda: _hit(see, x, y) != found["hwnd"])
        finally:
            if was is not None:
                _warp(was)
    else:
        with capsys.disabled():
            print("\n::notice title=Editing's hit test::not tried: the pointer is moved only where the workflow "
                  "allows it (TASLATION_TEST_MAC_KEYS)", flush=True)
        see.child.send("ground 0")
        assert _until(lambda: found.update(see.child.send("facts")) or found["windows"]["lettering"]["takes"] == 0)
        assert _until(lambda: found.update(see.child.send("facts")) or
                      found["windows"]["lettering"]["ignore"] is True), found


def test_the_windows_go_at_the_close(mac_layer):
    see = mac_layer
    box = _patch_box(see)
    found: dict = {}
    see.child.send("patch " + " ".join(map(str, box)))
    assert _until(lambda: found.update(see.child.send("facts")) or found["shown"] is not None), found
    assert _until(lambda: _close(_on_screen(see, box), YELLOW)), _on_screen(see, box)
    own = list(found["own"])
    closed = see.child.send("close")
    assert closed["hwnd"] == 0 and closed["panes"] == {}

    def gone() -> bool:
        return all((w := quartz.window(n)) is None or not w.onscreen for n in own)

    assert _until(gone), [quartz.window(n) for n in own]
    assert _until(lambda: _close(_on_screen(see, box), RED)), _on_screen(see, box)
