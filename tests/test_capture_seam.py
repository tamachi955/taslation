"""The window part's seam (`taslation.capture`): what is outside the package reaches the system's services through its
names alone - `desktop`, `stream`, `layer`, `keys` and the functions it exports - and never imports one of the
system's modules itself, so that another system brings its own behind the same names (stage 2 of the port,
docs/DEVELOPMENT.md "Other operating systems: where the port stands")."""

from __future__ import annotations

import ast
import importlib
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import taslation
from taslation import capture
from taslation.capture import wgc

PACKAGE = Path(taslation.__file__).resolve().parent
# (x11, wayland and macos: the packages of X11's, Wayland's and macOS's, and their modules)
SYSTEM_MODULES = ("windows", "wgc", "seethrough", "turnkeys", "x11", "wayland", "macos")


def _system_module(parts: list[str]) -> bool:
    """Whether the dotted name *parts* is a system's module of the capture package, or a module inside one."""
    return "capture" in parts[:-1] and parts[parts.index("capture") + 1] in SYSTEM_MODULES


def _imports_of_system_modules(path: Path) -> list[str]:
    """Each import in *path* of one of the system's modules of the capture package (`SYSTEM_MODULES`), as written:
    ``from ..capture.windows import x``, ``from ..capture import seethrough``, ``import taslation.capture.wgc``,
    ``from ..capture.x11.desktop import x``."""
    tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            parts = module.split(".")
            if _system_module(parts):
                found.append(f"from {'.' * node.level}{module} import ...")
            elif parts[-1:] == ["capture"]:
                found += [f"from {'.' * node.level}{module} import {a.name}" for a in node.names
                          if a.name in SYSTEM_MODULES]
        elif isinstance(node, ast.Import):
            found += [f"import {a.name}" for a in node.names if _system_module(a.name.split("."))]
    return found


def test_nothing_outside_the_package_imports_a_system_module_of_it():
    outside = [p for p in PACKAGE.rglob("*.py") if (PACKAGE / "capture") not in p.parents]
    assert len(outside) > 100  # (the whole package was looked at)
    found = {str(p.relative_to(PACKAGE)): names for p in outside if (names := _imports_of_system_modules(p))}
    assert found == {}


def test_the_check_finds_each_way_of_writing_such_an_import(tmp_path):
    sample = tmp_path / "sample.py"
    sample.write_text("from ..capture.windows import window_rect\nfrom ..capture import seethrough as window\n"
                      "import taslation.capture.wgc\nfrom ..capture import layer, window_rect\n"
                      "from . import windows\nfrom ..capture.x11.desktop import list_windows\n"
                      "from ..capture import x11\nimport taslation.capture.x11.xlib\nfrom .x11 import desktop\n"
                      "from ..capture.macos.stream import latest\nfrom ..capture import macos\n", encoding="utf-8")
    assert _imports_of_system_modules(sample) == ["from ..capture.windows import ...",
                                                  "from ..capture import seethrough", "import taslation.capture.wgc",
                                                  "from ..capture.x11.desktop import ...", "from ..capture import x11",
                                                  "import taslation.capture.x11.xlib",
                                                  "from ..capture.macos.stream import ...",
                                                  "from ..capture import macos"]


def test_the_services_are_the_system_s_modules():
    for name in capture.SERVICES:
        module = getattr(capture, name)
        assert module.__name__ == "taslation.capture" + capture.SERVICES[name]
        assert getattr(capture, name) is module  # (one module object, whoever asks)
    from taslation.capture import keys, layer
    from taslation.capture.macos import ON_MACOS
    from taslation.capture.x11 import ON_X11

    system = "taslation.capture.x11." if ON_X11 else "taslation.capture.macos." if ON_MACOS else ""
    own = system + "layer" if system else "taslation.capture.seethrough"
    own_keys = system + "keys" if system else "taslation.capture.turnkeys"
    assert layer is sys.modules[own] and keys is sys.modules[own_keys]
    with pytest.raises(AttributeError):
        capture.no_such_service  # noqa: B018


def _desktop_here():
    """The `desktop` service's module of this system: X11's on Linux and the BSDs, macOS's on macOS, else Windows'."""
    from taslation.capture import windows
    from taslation.capture.macos import ON_MACOS
    from taslation.capture.macos import desktop as mac_desktop
    from taslation.capture.x11 import ON_X11
    from taslation.capture.x11 import desktop as x11_desktop

    return x11_desktop if ON_X11 else mac_desktop if ON_MACOS else windows


def test_the_desktop_is_x11_s_where_tk_draws_through_x_and_windows_elsewhere():
    """On Linux and the BSDs the `desktop` service and the names it gives are `capture.x11.desktop`'s (`PROVIDES`:
    each its own, not one it hands on from Windows' module); on macOS `capture.macos.desktop`'s (the next test);
    elsewhere Windows' module's. The seam's names are the same on every system: X11's take the place of Windows' ones,
    none is added."""
    from taslation.capture import windows
    from taslation.capture.x11 import ON_X11, desktop

    assert ON_X11 == (sys.platform.startswith("linux") or "bsd" in sys.platform)
    for name in desktop.PROVIDES:
        assert name in vars(desktop) and callable(vars(desktop)[name]), name  # (its own)
        assert callable(getattr(windows, name)), name  # (a name of Windows' service as well)
    exported = [name for name in desktop.PROVIDES if name in vars(capture)]
    assert set(desktop.PROVIDES) - set(exported) == {"window_maximised"}  # (the service's, not one of the seam's)
    own = _desktop_here()
    assert capture.desktop is own
    for name in exported:  # (on macOS a name macOS's module does not give is Windows' there and here alike)
        assert getattr(capture, name) is getattr(own, name), name
    assert desktop.WindowInfo is windows.WindowInfo and desktop.tab_title is windows.tab_title  # (the rest: Windows')


def test_the_desktop_is_macos_s_on_macos():
    """On macOS the `desktop` service and the names it gives are `capture.macos.desktop`'s (`PROVIDES`, each its own:
    the foreground given at a press on the layer among them); what it does not give yet (the window events, the viewer
    raised or moved: stage 3b's later steps) is Windows' module's, which does nothing there. Elsewhere it is not the
    service."""
    from taslation.capture import windows
    from taslation.capture.macos import ON_MACOS, desktop

    assert ON_MACOS == (sys.platform == "darwin")
    for name in desktop.PROVIDES:
        assert name in vars(desktop) and callable(vars(desktop)[name]), name  # (its own)
        assert callable(getattr(windows, name)), name  # (a name of Windows' service as well)
    exported = [name for name in desktop.PROVIDES if name in vars(capture)]
    assert set(desktop.PROVIDES) - set(exported) == {"window_maximised"}  # (the service's, not one of the seam's)
    own = _desktop_here()
    assert (capture.desktop is desktop) == ON_MACOS and capture.desktop is own
    for name in exported:
        assert getattr(capture, name) is getattr(own, name), name
    assert desktop.WindowInfo is windows.WindowInfo and desktop.WindowEvents is not windows.WindowEvents  # (polled)
    assert "give_foreground" in desktop.PROVIDES and desktop.give_foreground is not windows.give_foreground


# what the window's part asks of the `stream` service by name (ui.live, ui.turnfollow, ui.seethrough, ui.report)
STREAM_NAMES = ("Frame", "Held", "crop_box", "ROUTE", "RETRY_S", "START_WAIT_S", "MIN_UPDATE_MS", "FAST_UPDATE_MS",
                "latest", "restart", "fitted", "count", "same_count", "changed_at", "arrived", "live", "close", "peek",
                "secure", "last_change", "add_listener", "remove_listener", "add_change_listener",
                "remove_change_listener", "set_update_ms", "update_ms", "route")


def test_the_stream_is_x11_s_where_tk_draws_through_x_and_windows_elsewhere():
    """On Linux and the BSDs the `stream` service and the seam's names of it are `capture.x11.stream`'s (`PROVIDES`:
    the seam's name -> its own); on macOS ScreenCaptureKit's (`capture.macos.stream`); elsewhere Windows Graphics
    Capture's (`capture.wgc`). Each has every name the window's part asks of the service."""
    from taslation.capture.macos import ON_MACOS
    from taslation.capture.macos import stream as mac_stream
    from taslation.capture.x11 import ON_X11, stream

    for name in STREAM_NAMES:
        assert hasattr(stream, name) and hasattr(wgc, name) and hasattr(mac_stream, name), name
    own = stream if ON_X11 else mac_stream if ON_MACOS else wgc
    assert capture.stream is own
    for module in (stream, mac_stream):
        assert set(module.PROVIDES) == {"stop_capture", "frame_arrived", "frame_count", "frames_come",
                                        "capture_route"}
        for name, attr in module.PROVIDES.items():
            assert attr in vars(module) and callable(vars(module)[attr]), attr  # (its own)
    for name, attr in stream.PROVIDES.items():
        assert getattr(capture, name) is getattr(own, attr), name


@pytest.fixture(params=["x11", "macos"])
def stream(request):
    """X11's stream (`capture.x11.stream`) and macOS's (`capture.macos.stream`), each in turn: what they do alike on
    every system, without an X server or ScreenCaptureKit (each one's own: tests/test_x11_stream.py,
    tests/test_macos_stream.py)."""
    return importlib.import_module(f"taslation.capture.{request.param}.stream")


def test_the_stream_shares_windows_classes_and_listeners(stream):
    assert stream.Frame is wgc.Frame and stream.Held is wgc.Held and stream.crop_box is wgc.crop_box
    assert stream.add_listener is wgc.add_listener and stream.add_change_listener is wgc.add_change_listener
    assert issubclass(stream._Session, wgc._Session)
    for seam, own in stream.PROVIDES.items():
        assert callable(getattr(stream, own)) and callable(getattr(wgc, own)), seam


def test_the_counts_are_the_running_session_s_in_memory(stream, monkeypatch):
    session = SimpleNamespace(hwnd=5, ended=False, has_frame=True, seq=7, same=2, changed_at=1.5)
    monkeypatch.setattr(stream, "_session", session)
    assert stream.count(5) == 7 and stream.same_count(5) == 2 and stream.changed_at(5) == 1.5 and stream.live(5)
    assert stream.count(6) is None and stream._session is session  # (none started for the asking)
    session.has_frame = False
    assert stream.count(5) is None and not stream.live(5) and stream.changed_at(5) == 1.5
    session.ended = True
    assert stream.changed_at(5) is None


def test_a_frame_is_asked_anew_once_for_every_size(stream, monkeypatch):
    asked: list[int] = []
    session = SimpleNamespace(hwnd=3, ended=False, again=lambda: asked.append(1))
    monkeypatch.setattr(stream, "_session", session)
    monkeypatch.setattr(stream, "_restarted", None)
    assert stream.restart(3, (8, 6)) and not stream.restart(3, (8, 6)) and asked == [1]
    assert not stream.restart(4, (8, 6))  # (another window's: none runs)
    stream.fitted(3, (8, 6))  # (the size asked for: kept)
    assert not stream.restart(3, (8, 6))
    stream.fitted(3, (9, 9))  # (another size meanwhile: back at the first, once more)
    assert stream.restart(3, (8, 6)) and asked == [1, 1]


def test_a_new_update_interval_is_taken_up_by_the_running_session(stream, monkeypatch):
    woken: list[int] = []
    monkeypatch.setattr(stream, "_session", SimpleNamespace(wake=lambda: woken.append(1)))
    monkeypatch.setattr(stream, "_update_ms", stream.MIN_UPDATE_MS)
    assert not stream.set_update_ms(stream.FAST_UPDATE_MS) and stream.update_ms() == stream.FAST_UPDATE_MS
    assert woken == [1] and not stream.set_update_ms(stream.FAST_UPDATE_MS) and woken == [1]


# what the window's part asks of the `layer` service by name (ui.seethrough, ui.live, ui.report)
LAYER_NAMES = ("SeeThrough", "IS_WINDOWS", "UNMANAGED_ROOT", "REPORT_FPS_S", "WATCHED", "describe_cover", "cursor_pos",
               "button_down", "virtual_screen", "viewer_dpi", "viewer_in_front", "window_facts", "shell_at", "no_peek",
               "tk_scale")
# ... and what X11's gives as its own (the rest is Windows' module's, the same on every system)
X11_LAYER_OWN = ("SeeThrough", "UNMANAGED_ROOT", "cursor_pos", "button_down", "virtual_screen", "viewer_dpi",
                 "viewer_in_front", "window_facts", "shell_at", "no_peek")


def test_the_layer_is_x11_s_where_tk_draws_through_x_and_windows_elsewhere():
    """On Linux and the BSDs the `layer` service is `capture.x11.layer` (Windows' see-through window with X11's
    answers, its own where the system differs); on macOS `capture.macos.layer` (the same with AppKit's panels);
    elsewhere Windows' `capture.seethrough`. Each has every name the window's part asks of it; the window's part names
    the service alone (`ui.seethrough`'s ``window``)."""
    from taslation.capture import seethrough
    from taslation.capture.macos import ON_MACOS
    from taslation.capture.macos import layer as mac_layer
    from taslation.capture.x11 import ON_X11
    from taslation.capture.x11 import layer as x11_layer
    from taslation.ui import seethrough as ui

    for name in LAYER_NAMES:
        assert hasattr(x11_layer, name) and hasattr(seethrough, name) and hasattr(mac_layer, name), name
    for name in X11_LAYER_OWN:  # (macOS's gives the same names as its own)
        assert getattr(x11_layer, name) is not getattr(seethrough, name), name
        assert getattr(mac_layer, name) is not getattr(seethrough, name), name
    assert x11_layer.UNMANAGED_ROOT is True and mac_layer.UNMANAGED_ROOT is True and seethrough.UNMANAGED_ROOT is False
    assert x11_layer.tk_scale is seethrough.tk_scale and mac_layer.tk_scale is not seethrough.tk_scale  # (Tk's units)
    assert seethrough.tk_scale() == 1.0
    assert issubclass(x11_layer.SeeThrough, seethrough.SeeThrough)
    assert issubclass(mac_layer.SeeThrough, seethrough.SeeThrough)
    own = x11_layer if ON_X11 else mac_layer if ON_MACOS else seethrough
    assert capture.layer is own and ui.window is own


# what the window's part asks of the `keys` service by name (ui.turnfollow, devmeasure) ...
KEYS_NAMES = ("Hooks", "Turn", "TurnKeys", "foreground_root", "root_of")
# ... and what X11's gives as its own (a turn and its queue are Windows' `Turn` and `TurnKeys`, the same everywhere)
X11_KEYS_OWN = ("Hooks", "foreground_root", "root_of")


def test_the_keys_are_x11_s_where_tk_draws_through_x_and_windows_elsewhere():
    """On Linux and the BSDs the `keys` service is `capture.x11.keys` (the turn inputs by synchronous grabs on the
    viewer's window); on macOS `capture.macos.keys` (an event tap of CoreGraphics'); elsewhere Windows' low-level hooks
    (`capture.turnkeys`). Each has every name the following of the turns asks of it, and its hooks are named and used
    alike."""
    import inspect

    from taslation.capture import turnkeys
    from taslation.capture.macos import ON_MACOS
    from taslation.capture.macos import keys as mac_keys
    from taslation.capture.x11 import ON_X11
    from taslation.capture.x11 import keys as x11_keys
    from taslation.ui import turnfollow

    for name in KEYS_NAMES:
        assert hasattr(x11_keys, name) and hasattr(turnkeys, name) and hasattr(mac_keys, name), name
    for name in X11_KEYS_OWN:  # (macOS's gives the same names as its own)
        assert getattr(x11_keys, name) is not getattr(turnkeys, name), name
        assert getattr(mac_keys, name) is not getattr(turnkeys, name), name
    for module in (x11_keys, mac_keys):
        assert module.Turn is turnkeys.Turn and module.TurnKeys is turnkeys.TurnKeys
        for method in ("start", "refresh", "stop"):
            assert inspect.signature(getattr(module.Hooks, method)) == inspect.signature(getattr(turnkeys.Hooks,
                                                                                                 method))
        assert inspect.signature(module.Hooks.__init__) == inspect.signature(turnkeys.Hooks.__init__)
    own = x11_keys if ON_X11 else mac_keys if ON_MACOS else turnkeys
    assert capture.keys is own and turnfollow._keys is own and turnfollow.Hooks is own.Hooks
