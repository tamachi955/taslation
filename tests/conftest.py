from __future__ import annotations

import json
import os
import shutil
import sys
import threading
from pathlib import Path

import pytest
from PIL import Image

# No test, nor a command a test starts, opens a graphics card for the OCR readers through ggml: no helper process is
# started (`taslation.ocr.ggml.client.SWITCH`). The tests of the helpers name ggml's processor backend themselves.
os.environ["TASLATION_OCR_GGML"] = "off"

if sys.platform != "win32":
    # Off Windows the saved files are sealed with a key the system's secret store keeps (taslation/osys/keystore.py),
    # and GitHub's Linux runners have none: the tests seal with the stand-in that keeps the keys in this process alone.
    # A run that names a store itself (the Linux workflow's step with a real Secret Service) keeps its own.
    os.environ.setdefault("TASLATION_KEYSTORE", "memory")

# macOS, stage 3a of the port (docs/DEVELOPMENT.md): the headless core alone. Tk there would open its windows on the
# desktop session of the machine (a runner has one), and Cocoa lets windows be made on the main thread alone - it ends
# the process otherwise, and with it the whole run -, which the window's tests were not written for: a Tk root is
# refused as on a machine without a display (a Tcl interpreter without Tk, `tkinter.Tcl`, still works), so those tests
# skip with that reason (`tk_root`, `no_display_skip`) until stage 3b tests the window there. MAC_TK=1 lets Tk open.
# The suite's own process stays without a window on macOS for good: stage 3b's tests of the desktop and the frames open
# theirs in child Pythons of their own, each on its own main thread (`mac_desktop`, tests/test_macos_desktop.py).
MAC_TK = "TASLATION_TEST_MAC_TK"
if sys.platform == "darwin" and os.environ.get(MAC_TK) != "1":
    try:
        import tkinter as _tkinter
    except ImportError:  # (a Python without Tk: nothing to refuse)
        _tkinter = None
    if _tkinter is not None:
        _tk_init = _tkinter.Tk.__init__

        def _no_window_on_macos(self, screenName=None, baseName=None, className="Tk", useTk=True, sync=False,
                                use=None):
            if useTk:
                raise _tkinter.TclError(f"no display (macOS: the window's tests wait for stage 3b of the port; "
                                        f"{MAC_TK}=1 lets Tk open)")
            _tk_init(self, screenName, baseName, className, useTk, sync, use)

        _tkinter.Tk.__init__ = _no_window_on_macos


def _no_other_checkouts_modules() -> None:
    """An editable install of another checkout (a git worktree's tests run with the main folder's virtual environment,
    whose setuptools finder maps ``taslation`` to the main folder) never lends this checkout a module it does not have:
    the finder looks a submodule of ``taslation`` up in its folder when this checkout has none, so that a module
    deleted here was imported from there and its tests passed where they fail on a fresh install. The finder is taken
    off ``sys.meta_path`` when it maps the package elsewhere than this checkout (its own folder first on ``sys.path``,
    as the editable finder put it, for the package itself)."""
    here = Path(__file__).resolve().parents[1]
    for finder in list(sys.meta_path):
        mapping = getattr(sys.modules.get(getattr(finder, "__module__", "") or ""), "MAPPING", None)
        if not isinstance(mapping, dict) or "taslation" not in mapping:
            continue
        try:
            elsewhere = Path(mapping["taslation"]).resolve() != here / "taslation"
        except (OSError, TypeError, ValueError):
            continue
        if elsewhere:
            sys.meta_path.remove(finder)
            if str(here) not in sys.path:
                sys.path.insert(0, str(here))


_no_other_checkouts_modules()

from taslation import bookname, health, llama_server, names, netguard, protect, viewerparts  # noqa: E402
from taslation.config import Settings
from taslation.detect import layout
from taslation.ocr import place
from taslation.ocr.charspot import check_model_dir
from taslation.render import artwork
from taslation.ui import live, order, viewers

FIXTURES = Path(__file__).parent / "fixtures"


def ocr_installed() -> bool:
    return not check_model_dir(Settings().ocr_model_dir)


requires_ocr = pytest.mark.skipif(not ocr_installed(), reason="OCR model not downloaded (run setup_models.py)")
windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
# a test that asks macOS itself (Apple silicon's GPU: Metal, torch's MPS), and one that runs a script of the POSIX
# systems by bash (the installer's, the launcher's, the updater's)
darwin_only = pytest.mark.skipif(sys.platform != "darwin", reason="macOS only: Apple silicon's GPU asked for real")
POSIX_BASH = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash"), reason="bash of a POSIX system")


def openmantra_fetched() -> bool:
    """Whether the tests on the OpenMantra dataset's real pages run (`real_data`): with TASLATION_REALDATA=1, and the
    dataset fetched where tools/openmantra.py keeps it (`openmantra.DEFAULT_ROOT`; tools/fetch_openmantra.py)."""
    if os.environ.get("TASLATION_REALDATA") != "1":
        return False
    tools = str(Path(__file__).resolve().parents[1] / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)  # (as the tests of the dataset's tools have it)
    import openmantra

    return (openmantra.DEFAULT_ROOT / "annotation.json").is_file()


real_data = pytest.mark.skipif(not openmantra_fetched(),
                               reason="the OpenMantra dataset is not fetched, or TASLATION_REALDATA is not 1")


def windows_part(why: str):
    """`windows_only` with what of Windows' the test needs (*why*), so that a run on another system lists its skips by
    reason (the Linux workflow's table): the one marker of the tests that need Windows, with `WINDOWS_ONLY_FILES` for
    whole files and `needs_windows` inside a test or a fixture."""
    return pytest.mark.skipif(sys.platform != "win32", reason=f"Windows only: {why}")


def x11_reachable() -> bool:
    """Whether an X server is there for the window's part on X11 (`taslation.capture.x11`): on Linux and the BSDs
    with a display (the Linux workflow's Xvfb), never on Windows or macOS."""
    from taslation.capture.x11 import ON_X11, xlib

    if not ON_X11 or not os.environ.get("DISPLAY"):
        return False
    try:
        xlib.shared()
    except OSError:
        return False
    return True


# a test of the desktop's windows that runs where there are windows to read: on Windows, and on an X server
windows_or_x11 = pytest.mark.skipif(sys.platform != "win32" and not x11_reachable(),
                                    reason="no windows to read: neither Windows nor an X server")
# ... and one of X11's part that needs an X server (skipped elsewhere; the Linux workflow's X leg has one)
needs_x = pytest.mark.skipif(not x11_reachable(),
                             reason="no X server (X11's part is tried on the Linux workflow's Xvfb)")

# the display a test may send input to (a key, a move of the pointer): the X leg of the Linux workflow names its own
# Xvfb with it (and nothing else does), so that no input ever goes to a person's desktop
KEYS_DISPLAY = "TASLATION_TEST_KEYS_DISPLAY"


def may_send_keys() -> bool:
    """Whether a test may send input here: on Linux, to the display KEYS_DISPLAY names, which is $DISPLAY."""
    named = os.environ.get(KEYS_DISPLAY, "")
    return sys.platform.startswith("linux") and bool(named) and named == os.environ.get("DISPLAY", "")


# a test that sends input (tests/test_x11_app.py's key, tests/test_x11_desktop.py's move of the pointer)
sends_keys = pytest.mark.skipif(not may_send_keys(), reason=f"no input is sent but where {KEYS_DISPLAY} names "
                                "$DISPLAY: the Linux workflow's own Xvfb")

# KEYS_DISPLAY's twin on macOS: the macOS workflow alone sets it (to "1"), on GitHub's runner, whose desktop session is
# the run's own; a test may then send input there - a key posted to the runner's own stand-in viewer in front, the
# pointer moved onto it - and nowhere else, never on a person's Mac
MAC_KEYS = "TASLATION_TEST_MAC_KEYS"


def may_send_mac_keys() -> bool:
    """Whether a test may send input here: on macOS where the macOS workflow says so (MAC_KEYS)."""
    return sys.platform == "darwin" and os.environ.get(MAC_KEYS) == "1"


# a test that sends input on macOS (tests/test_macos_keys.py's key, tests/test_macos_layer.py's move of the pointer)
mac_sends_keys = pytest.mark.skipif(not may_send_mac_keys(), reason=f"no input is sent on macOS but where {MAC_KEYS} "
                                    "is 1: the macOS workflow, on GitHub's runner")

# macOS, stage 3b of the port: the window server read for real - the desktop and the frames of a stand-in viewer
# (tests/test_macos_desktop.py, tests/test_macos_stream.py, the measurement of tests/test_cross_system_export.py) -
# where this process may read it (`mac_desktop_missing`). The macOS workflow sets MAC_DESKTOP, which turns the skip into
# a failure: there the window server must be read. Nothing is sent to it but the stand-ins' own windows' requests.
MAC_DESKTOP = "TASLATION_TEST_MAC_DESKTOP"
CHECKOUT = Path(__file__).resolve().parents[1]

# The desktop's and the frames' calls tried once in a child Python of their own before the suite's process makes any
# of them (a function declared with a wrong type ends the child, not the run): a Tk window of the child's own (Cocoa
# makes windows on the main thread: the child's), listed, its frame from ScreenCaptureKit, its capture, the displays and
# their visible frames, the pointer, the window under it, the input's time, the application in front. The last line is
# what it found (`mac_desktop_facts`).
MAC_DESKTOP_CHECK = r"""
import faulthandler, json, os, time, tkinter as tk

faulthandler.enable()
from taslation.capture.macos import desktop, quartz, stream

root = tk.Tk()
root.title("TASlation desktop check")
root.geometry("200x150+300+300")
tk.Canvas(root, width=200, height=150, background="#fa3232", highlightthickness=0).pack()
root.update()
own, end = [], time.monotonic() + 15
while not own and time.monotonic() < end:
    root.after(50)
    root.update()
    own = [w for w in desktop.list_windows(True) if w.pid == os.getpid()]
facts = {"own": len(own), "displays": [[d.number, list(d.rect), d.scale] for d in quartz.displays() or []],
         "visible": {str(k): list(v) for k, v in (quartz.visible_frames() or {}).items()},
         "pointer": quartz.pointer(), "at_pointer": desktop.window_at_pointer(), "idle": quartz.idle_seconds(),
         "front_pid": quartz.front_pid(), "foreground": desktop.foreground_window(),
         "screen_recording": quartz.screen_capture_allowed(), "accessibility": quartz.accessibility_allowed(),
         "route": stream.route()}
if own:
    hwnd = own[0].hwnd
    frame = stream.latest(hwnd, 10.0)
    image = desktop.capture_window(hwnd)
    facts.update(window=list(own[0].rect), frame=None if frame is None else list(frame.size),
                 captured=list(image.size), streamed=desktop.captured_frame(hwnd) is not None,
                 picture=None if (p := quartz.window_image(hwnd)) is None else list(p.shape))
    stream.close(wait=True)
root.destroy()
print(json.dumps(facts))
"""
_mac_desktop: list[tuple[str, dict]] = []  # (why the window server cannot be read here, what the check found), once


def _mac_desktop_tried() -> tuple[str, dict]:
    if sys.platform != "darwin":
        return "not macOS", {}
    from taslation.capture.macos import quartz
    from taslation.osys import macos as mac

    if not mac.aqua_session():
        return "no session of the window server (aqua) for this process", {}
    if quartz.screen_capture_allowed() is not True:
        return "no Screen Recording permission for this process (System Settings, Privacy & Security)", {}
    import subprocess

    env = {**os.environ, "PYTHONPATH": str(CHECKOUT) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    try:
        done = subprocess.run([sys.executable, "-c", MAC_DESKTOP_CHECK], capture_output=True, text=True, timeout=120,
                              env=env, cwd=str(CHECKOUT))
    except subprocess.TimeoutExpired as e:
        return f"the desktop's check in a child Python did not end in 120 s: {str(e.stderr or '')[-1500:]}", {}
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    if done.returncode != 0 or not lines:
        return (f"the desktop's check in a child Python ended with {done.returncode}: {done.stdout[-1000:]} "
                f"{done.stderr[-2500:]}"), {}
    facts = json.loads(lines[-1])
    if not facts.get("own"):
        return f"the desktop's check did not find its own window listed in 15 s: {facts}", facts
    return "", facts


def mac_desktop_missing() -> str:
    """Why the tests cannot read macOS's window server here ("" where they can): not macOS, no session of the window
    server, no Screen Recording permission, or the desktop's check in a child Python (`MAC_DESKTOP_CHECK`) that ended
    otherwise than with its own window found - tried once a run."""
    if not _mac_desktop:
        _mac_desktop.append(_mac_desktop_tried())
    return _mac_desktop[0][0]


def mac_desktop_facts() -> dict:
    """What the desktop's check found (`MAC_DESKTOP_CHECK`); {} where it did not run."""
    mac_desktop_missing()
    return _mac_desktop[0][1]


@pytest.fixture
def mac_desktop():
    """A test that reads macOS's window server for real: skipped where it cannot be read (`mac_desktop_missing`, the
    reason said), failed instead in the macOS workflow (MAC_DESKTOP), where it must be."""
    why = mac_desktop_missing()
    if why:
        if sys.platform == "darwin" and os.environ.get(MAC_DESKTOP) == "1":
            pytest.fail(f"macOS's window server cannot be read by the tests here: {why}")
        pytest.skip(f"macOS only: its window server, read for real ({why})")


def needs_windows(why: str) -> None:
    """`windows_part` from inside a test or a fixture: skipped off Windows with *why* - for a fixture a group of tests
    takes (a stand-in of user32's functions, which the module has on Windows alone), a helper several tests call, or
    one case of a parametrised test."""
    if sys.platform != "win32":
        pytest.skip(f"Windows only: {why}")


# what of Windows' the window's part needs, as the skips say it (one row each in the Linux workflow's table)
SEE_THROUGH_CALLS = "the see-through window's calls to user32 (its hot keys, the foreground, the mouse's capture)"
CAPTURE_CALLS = "the capture's calls to user32 (the windows, their order, styles and places)"
WINDOWS_TOOL = "a developer's tool that drives or records Windows' windows (tools/)"
WINDOWS_FONTS = "Windows' fonts (the case is made to their widths: another font sets the lines elsewhere)"


def windows_lettering_font(path: str | None) -> None:
    """Skipped where the lettering font a case was made with is not the one in use: Comic Sans MS Bold
    (``comicbd.ttf``), what `render.fonts.find_font` picks on Windows without a fonts folder. Elsewhere it picks another
    (DejaVu Sans Bold on Linux), whose widths break such a case's lines at other places and so tell nothing of the
    code. Where the font is Windows' the test runs as it always did."""
    if not path or Path(path).name.lower() != "comicbd.ttf":
        pytest.skip(f"Windows only: {WINDOWS_FONTS}")


def no_display_skip() -> None:
    """Skipped where Tk has no display to open a window on (a Linux machine without X: GitHub's runners; macOS until
    stage 3b of the port, `MAC_TK`), with the reason the shared Tk root's fixture gives (`tk_root`), for a test that
    opens its own root."""
    if sys.platform == "darwin":
        if os.environ.get(MAC_TK) != "1":
            pytest.skip(f"no display (macOS: the window's tests wait for stage 3b of the port; {MAC_TK}=1 lets Tk "
                        f"open)")
        return
    if sys.platform != "win32" and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        pytest.skip("no display (no display name and no $DISPLAY environment variable)")


# The test files that need Windows as a whole (the window's part of TASlation, Windows' installer scripts, ...), with
# what of Windows' they need: skipped on another system (`pytest_collection_modifyitems`), each test with the reason,
# so that the port's Linux run (.github/workflows/linux-core.yml) says what it leaves out. A file with a few such tests
# marks them itself (`windows_part`, `needs_windows`).
WINDOWS_ONLY_FILES: dict[str, str] = {
    "test_install_scripts.py": "the installer (install.ps1, install.cmd, uninstall.ps1), Windows PowerShell's",
    "test_update_script.py": "the updater (update.ps1, update.cmd), Windows PowerShell's",
    "test_engine_install.py": "the translation program's Windows builds (engine-pin.json's top level: .exe and .dll)",
    "test_standin_viewer.py": "the stand-in viewer, " + WINDOWS_TOOL,
    "test_redraw_after_focus.py": CAPTURE_CALLS,
}

# ... and those of them whose module cannot even be imported elsewhere (it imports a tool that opens user32 as it is
# loaded): not imported off Windows, the file reported skipped as a whole (`pytest_pycollect_makemodule`)
WINDOWS_ONLY_MODULES: dict[str, str] = {
    "test_standin_monitors.py": "the stand-in's monitors (tools/standin_monitors.py), " + WINDOWS_TOOL,
}

USUAL_PORT = 11434  # Ollama's usual port: on a person's computer their own server, which no test may reach
_usual_port_tried: list[str] = []


def _usual_port_refused(event: str, args: tuple) -> None:
    """(an audit hook of the whole session: every thread, whatever patches a test made) A connection to Ollama's usual
    port on this computer, or to any address that is not this computer's loopback, is refused before it is made - as
    on a computer where nothing listens there, so that a test behaves the same on each - and noted: the test it came
    in fails (`no_test_reaches_the_usual_port`). The tests' servers (the fake llama-server's, a fake viewer's) listen
    on loopback ports of their own."""
    if event != "socket.connect":
        return
    try:
        address = args[1]
        if not isinstance(address, tuple) or not isinstance(address[0], str):
            return  # (no address of a host and a port: a local pipe's, a Unix socket's)
        host, port = address[0], address[1]
    except (IndexError, TypeError, KeyError):
        return
    loopback = netguard.is_loopback_host(host)
    if port == USUAL_PORT and loopback:
        _usual_port_tried.append(f"{host}:{port}")
        raise ConnectionRefusedError(10061, "refused by tests/conftest.py: no test reaches Ollama's usual port")
    if not loopback:
        _usual_port_tried.append(f"{host}:{port}")
        raise ConnectionRefusedError(10061, "refused by tests/conftest.py: no test reaches another computer")


sys.addaudithook(_usual_port_refused)


def _installed_ollama() -> frozenset[str]:
    """This computer's own ollama.exe, where TASlation 1.x looked for it (install.ps1's migration from 1.x still runs
    it, to remove 1.x's models) - found before any test changes the environment (on the runners none: Ollama is not
    installed there)."""
    import os
    import shutil

    found = []
    programs = os.environ.get("LOCALAPPDATA")
    if programs:
        found.append(Path(programs) / "Programs" / "Ollama" / "ollama.exe")
    on_path = shutil.which("ollama")
    if on_path:
        found.append(Path(on_path))
    return frozenset(_program_key(p) for p in found if p.is_file())


def _program_key(path) -> str:
    try:
        return str(Path(path).resolve()).casefold()
    except (OSError, RuntimeError, TypeError, ValueError):
        return str(path).casefold()


INSTALLED_OLLAMA = _installed_ollama()
_installed_ollama_run: list[str] = []


def _installed_ollama_refused(event: str, args: tuple) -> None:
    """(an audit hook of the whole session, as `_usual_port_refused`) The ollama command installed on this computer is
    never run: as a process of its own it talks to the person's own server on the usual port, which the hook above does
    not see (``ollama serve``, ``pull``, ``rm``, ``create``: the tests give a fake command of their own). Refused before
    the process starts, and noted: the test it came in fails."""
    if event != "subprocess.Popen" or not INSTALLED_OLLAMA:
        return
    try:
        program = _program_of(args[0], args[1])
    except (IndexError, TypeError, StopIteration):
        return
    if program and _program_key(program) in INSTALLED_OLLAMA:
        _installed_ollama_run.append(program)
        raise PermissionError(13, "refused by tests/conftest.py: no test runs this computer's own ollama command")


def _program_of(executable, argv) -> str | None:
    """The program a ``subprocess.Popen`` of *executable* and *argv* runs (a bare name: as the PATH finds it)."""
    import os
    import shutil

    program = executable
    if not program:
        if isinstance(argv, (str, bytes)):
            line = (argv.decode("utf-8", "replace") if isinstance(argv, bytes) else argv).strip()
            program = line[1:].split('"', 1)[0] if line.startswith('"') else line.split(" ", 1)[0]
        else:
            program = next(iter(argv))
    program = os.fsdecode(program) if isinstance(program, (bytes, os.PathLike)) else str(program)
    if program and not os.path.dirname(program):
        program = shutil.which(program) or program
    return program or None


sys.addaudithook(_installed_ollama_refused)


@pytest.fixture(autouse=True)
def no_test_reaches_the_usual_port():
    """No test - nor the code it runs, on any thread - reaches the server on Ollama's usual port (on the developer's
    computer that is the person's own) or another computer (`_usual_port_refused` refuses it; the test that tried
    fails here), nor runs the ollama command installed on this computer, which would talk to it
    (`_installed_ollama_refused`)."""
    before, before_run = len(_usual_port_tried), len(_installed_ollama_run)
    yield
    tried = sorted(set(_usual_port_tried[before:]))
    if tried:
        pytest.fail(f"the test tried Ollama's usual port on this computer or another computer ({', '.join(tried)}): "
                    "use a fake server on a loopback port of its own (tests/fake_llama_server.py) or a closed one")
    ran = sorted(set(_installed_ollama_run[before_run:]))
    if ran:
        pytest.fail(f"the test ran this computer's own ollama command ({', '.join(ran)}): give it a fake one "
                    "(tests/fake_ollama_cli.py)")


@pytest.fixture(autouse=True)
def network_guard_as_it_was():
    """The network guard (`netguard.install`, the process's own) as it was before each test: a test that leaves it
    on would block a later test's fake server on its own port, by the order the tests run in, which differs between
    a whole run here and the runners' parts of it; one that turned it off gets it back."""
    was = _guard_now()
    yield
    _guard_back(was)


def _guard_now() -> tuple[bool, frozenset[int] | None]:
    state = netguard.state()
    return netguard.is_installed(), state.allowed_ports if state is not None else None


def _guard_back(was: tuple[bool, frozenset[int] | None]) -> None:
    on, ports = was
    if netguard.is_installed() and not on:
        netguard.uninstall()
    elif on and ports is not None:
        netguard.install(ports, audit_hook=False)


# Every attempt the network guard counted in this run (`netguard._block`, which every refusal of the guard passes),
# with the test that was running and the thread it came in: named in the run's summary (`pytest_terminal_summary`), so
# that a count a test finds (the doctor's "N attempt(s) blocked", the guard's list being the process's) has its source
# in the same output. A test that blocks on purpose (tests/test_netguard.py) is named too.
_guard_counted: list[str] = []
_test_now = ["(between tests)"]


def _counting(original):
    def block(st, what, target):  # type: ignore[no-untyped-def]
        _guard_counted.append(f"{_test_now[0]} [{threading.current_thread().name}]: {what} to {target}")
        return original(st, what, target)

    block.__wrapped__ = original  # type: ignore[attr-defined]
    return block


netguard._block = _counting(netguard._block)


@pytest.fixture(autouse=True)
def the_test_the_guard_counts_in(request):
    _test_now[0] = request.node.nodeid
    yield
    _test_now[0] = f"(after {request.node.nodeid})"


@pytest.hookimpl(trylast=True)
def pytest_terminal_summary(terminalreporter):
    if _guard_counted:
        terminalreporter.section("network guard: the attempts it counted in this run")
        for line in _guard_counted[:40]:
            terminalreporter.write_line(line[:300])
        if len(_guard_counted) > 40:
            terminalreporter.write_line(f"... and {len(_guard_counted) - 40} more")


@pytest.fixture(autouse=True)
def nothing_starts_an_engine(monkeypatch):
    """No test starts a real translation engine (llama-server) by way of the window's start, a command or a
    translator's first request, and none stops a process or changes its priority: the start of a process, the request
    to stop, the termination, the stop itself and a change of priority class fail the test where a test reaches them
    (tests/test_llama_server.py and tests/test_server_yields.py put the real thing back, with fakes under it).
    Nothing a test made is stopped at the interpreter's exit (`llama_server._register_exit`)."""

    def refused(what):
        def fail(*_args, **_kwargs):
            pytest.fail(f"a test reached the real {what} of the translation engine (tests/conftest.py)")
        return fail

    monkeypatch.setattr(llama_server, "_spawn", refused("start"))
    monkeypatch.setattr(llama_server, "ask_to_stop", refused("request to stop"))
    monkeypatch.setattr(llama_server, "terminate", refused("termination"))
    monkeypatch.setattr(llama_server, "stop_server", refused("stop"))
    monkeypatch.setattr(llama_server, "set_priority_class", refused("change of priority"))
    monkeypatch.setattr(llama_server, "_register_exit", lambda: None)
    yield


@pytest.fixture(autouse=True)
def engine_state_forgotten():
    """What one test taught the process about the translation engine is forgotten before and after it: a GPU found
    not to work (`llama_server.gpu_unusable`, which sends every later launch to the processor, and that it was said:
    `translate.chat._gpu_told`) and the engines `translate.models.engine_for` made (finished first: nothing a test's
    engine serves is left running)."""
    from taslation.translate import chat, models

    llama_server.forget_gpu_unusable()
    chat._gpu_told.clear()
    yield
    models.forget_engines()
    llama_server.forget_gpu_unusable()
    chat._gpu_told.clear()


@pytest.fixture(autouse=True)
def no_real_window_restored(monkeypatch):
    """No test shows a real minimised window again as a viewer is chosen (the tests' handles are made up; one of them
    could be a real window of this machine); tests/test_minimised_viewer.py patches its own in."""
    monkeypatch.setattr(viewers, "unminimise_window", lambda hwnd, below=None: False)


@pytest.fixture(autouse=True)
def no_enlarged_window_kept(monkeypatch):
    """No test puts back a window an earlier version left enlarged (some stand-ins' settings have the default, real
    state folder); tests/test_enlarge_recovery.py patches its own in."""
    monkeypatch.setattr(viewers, "put_back_enlarged", lambda state_dir: 0)


@pytest.fixture(autouse=True)
def no_real_window_asked_to_repaint(monkeypatch):
    """No test asks a real window to paint itself anew, nor counts the windows over one, as the window finds out
    whether a viewer draws while covered (the tests' handles are made up; one of them could be a real window of this
    machine); tests/test_covered_viewer.py patches its own in."""
    monkeypatch.setattr(live, "ask_repaint", lambda hwnd: False)
    monkeypatch.setattr(live, "fully_covered", lambda hwnd: False)


@pytest.fixture(autouse=True)
def no_real_window_reordered(monkeypatch):
    """No test puts a real window in another place in the order of the windows, nor counts the windows over one, as
    the window keeps the viewer under its own (`ui.order`: the tests' handles are made up; one of them could be a real
    window of this machine); tests/test_window_order.py patches its own in."""
    monkeypatch.setattr(order, "keep_viewer_under", lambda viewer, own, between=None: "")
    monkeypatch.setattr(order, "fully_covered", lambda hwnd, opaque=False: False)


@pytest.fixture(autouse=True)
def no_real_button_read(monkeypatch):
    """No test reads the mouse's real button (`capture.seethrough.button_down`: a press of the person's own on this
    machine while the tests run would hold the follow and the side panes as a page dragged in the viewer does); the
    tests that want a press held patch their own in. (The `layer` service's too: X11's on Linux.)"""
    from taslation.capture import layer
    from taslation.capture import seethrough as overlay

    for module in {overlay, layer}:
        monkeypatch.setattr(module, "button_down", lambda: False)


@pytest.fixture(autouse=True)
def no_real_hot_key(monkeypatch):
    """No test takes the Insert key of this machine (`capture.seethrough.SeeThrough._key_tick` holds it only while
    the viewer is in front: `viewer_in_front`, here never - a window of the tests' that happened to be in front would
    have Insert taken from the person's own programs while the tests run); the tests of the key patch their own. (The
    `layer` service's too: X11's on Linux, macOS's on macOS - whose tests of the function itself put it back,
    tests/test_macos_layer.py `_real_front`.)"""
    from taslation.capture import layer
    from taslation.capture import seethrough as overlay

    for module in {overlay, layer}:
        monkeypatch.setattr(module, "viewer_in_front", lambda viewer: False)


@pytest.fixture(autouse=True)
def no_real_input_hooks(monkeypatch):
    """No test installs Windows' low-level keyboard and mouse hooks (`capture.turnkeys.Hooks`: the following of the
    turns' and developer measuring's - every key and click of the person's own on this machine would pass through the
    tests' process while they run): their thread never starts. The tests of what the hooks' callback does call
    `TurnKeys.on_input` themselves. (X11's grabs of the turn inputs the same: `capture.x11.keys.Hooks`; and macOS's
    event tap, `capture.macos.keys.Hooks`.)"""
    from taslation.capture import turnkeys
    from taslation.capture.macos import keys as mac_keys
    from taslation.capture.x11 import keys as x11_keys

    for hooks in (turnkeys.Hooks, x11_keys.Hooks, mac_keys.Hooks):
        monkeypatch.setattr(hooks, "start", lambda self: False)


@pytest.fixture(autouse=True)
def keys_of_windows(monkeypatch):
    """Every test sees the keys of Windows' table and Windows' words for them (`ui.shortcuts.mac_keyboard` False) -
    on GitHub's macOS runner too, where the suite's tests of the keys are Windows' and Linux's; the tests of a Mac's
    keys (tests/test_mac_keys.py) say a Mac's themselves. (A child Python of a test - the App on the macOS runner -
    has the keys of its system.)"""
    from taslation.ui import shortcuts

    monkeypatch.setattr(shortcuts, "mac_keyboard", lambda: False)


def _real_state_folder(state_dir) -> bool:
    """Whether *state_dir* is (or is in) a state folder of this machine's own: the home folder's, by any of the
    project's names."""
    try:
        folder = Path(state_dir).expanduser().resolve()
    except (OSError, RuntimeError):
        return True
    for name in (".taslation", ".selftrans", ".cleantrans"):
        real = (Path.home() / name).resolve()
        if folder == real or real in folder.parents:
            return True
    return False


@pytest.fixture(autouse=True)
def nothing_learned_of_real_viewers(monkeypatch):
    """Each test starts with nothing learned of the viewers and nothing held back, and none reads or writes what was
    learned in this machine's own state folder (some stand-ins' settings have the default, real state folder: there
    what is learned stays in memory); what a test learned is gone after it."""
    real_use = viewerparts.use
    real_use(None)

    def use(state_dir):
        return real_use(None if state_dir is None or _real_state_folder(state_dir) else state_dir)

    monkeypatch.setattr(viewerparts, "use", use)
    yield
    real_use(None)


@pytest.fixture(autouse=True)
def no_real_book_names_remembered(monkeypatch):
    """Each test starts with no book's name remembered as the reader's fields split it (`bookname.remember`), and
    none reads what this machine's own state folder remembers (some stand-ins' settings have the default, real state
    folder: there what is remembered stays in memory); what a test remembered is gone after it."""
    real_use = bookname.use
    real_use(None)

    def use(state_dir):
        return real_use(None if state_dir is None or _real_state_folder(state_dir) else state_dir)

    monkeypatch.setattr(bookname, "use", use)
    yield
    real_use(None)


@pytest.fixture(autouse=True)
def real_window_settings_left_alone(monkeypatch):
    """No test writes into ui.json of this machine's own state folder (some stand-ins' settings have the default, real
    state folder: a test that writes there would change the reader's own file, as one did): there the write does
    nothing; a test's own folder gets the real thing."""
    from taslation import i18n

    real_save = i18n._save_ui_settings

    def save(state_dir, data):
        if not _real_state_folder(state_dir):
            real_save(state_dir, data)

    monkeypatch.setattr(i18n, "_save_ui_settings", save)


@pytest.fixture(autouse=True)
def real_settings_file_left_alone(monkeypatch):
    """No test writes a settings file in this machine's own state folder or in the checkout by way of
    `config.write_settings` (the View menu's choice of what the page shows writes it, and some stand-ins' settings
    have the default, real state folder): there the write does nothing; a test's own file gets the real thing."""
    from taslation import config

    real_write = config.write_settings
    checkout = Path(__file__).resolve().parents[1]

    def write(path, values, example=None):
        target = Path(path)
        try:
            folder = target.expanduser().resolve().parent
        except (OSError, RuntimeError):
            return target
        if _real_state_folder(folder) or folder == checkout or checkout in folder.parents:
            return target
        return real_write(path, values, example)

    monkeypatch.setattr(config, "write_settings", write)


@pytest.fixture(autouse=True)
def real_saved_files_left_alone(monkeypatch):
    """No test protects, or opens to count, the saved files of this machine's own state folder at a start (some
    stand-ins' settings have the default, real state folder): there `protect.migrate` and `protect.survey` find
    nothing; a test's own folder gets the real thing. Nor does a test say a file an earlier test set aside
    (`names.take_set_aside`: the list is the process's)."""
    real_migrate, real_survey = protect.migrate, protect.survey

    def migrate(state_dir):
        return protect.Tally() if _real_state_folder(state_dir) else real_migrate(state_dir)

    def survey(state_dir, check=True):
        return protect.Tally(checked=check) if _real_state_folder(state_dir) else real_survey(state_dir, check)

    monkeypatch.setattr(protect, "migrate", migrate)
    monkeypatch.setattr(protect, "survey", survey)
    names.take_set_aside()
    yield
    names.take_set_aside()


@pytest.fixture
def as_system(monkeypatch):
    """``as_system(system)`` stands the system *system* (`osys.WINDOWS`, `LINUX`, `MACOS`, `OTHER`) in for this one
    for the test: `osys.family`, which most modules ask at each call (the saved files' format, `protect`), and the
    copies of it the modules that only choose keep (the secret store's, `osys.keystore`; the start entries',
    `osys.start_entries`). Never the copies of the modules that reach the system itself - `osys.procs` (its processes:
    Linux's calls on Windows would signal a real process), `osys.icu`, `osys.fontconfig` and `osys.macos` (each loads
    a library once and keeps what it found for the process): a test of one of those stands in that module's own copy,
    as does a test that means one module's choice alone."""
    from taslation import osys
    from taslation.osys import keystore, start_entries

    def stand_in(system: str) -> None:
        for module in (osys, keystore, start_entries):
            monkeypatch.setattr(module, "family", lambda platform=None: system)

    return stand_in


@pytest.fixture
def keyed(as_system, monkeypatch):
    """The saved files as on Linux: the key format (the system stood in, `as_system`), the keys in the memory stand-in
    of the secret store, none known before or after the test (tests/test_osys.py, tests/test_protect.py)."""
    from taslation import osys
    from taslation.osys import keystore

    as_system(osys.LINUX)
    monkeypatch.setenv(keystore.STORE_ENV, keystore.MEMORY)
    keystore.forget()
    yield
    keystore.forget()


@pytest.fixture(autouse=True)
def window_language_as_it_was():
    """The window language after each test as it was before it, whatever the test left: one that failed halfway
    through its loop over the languages left the last one set, and every later test that reads the window's words read
    them in that language (on Linux, where the panes are set in another font, the left pane's width check of
    tests/test_menu_groups.py stopped at German, and some thirty tests of other files after it failed in German)."""
    from taslation import i18n

    before = i18n.current()
    yield
    i18n.set_language(before)


@pytest.fixture(autouse=True)
def analysis_log_off(monkeypatch):
    """No test writes the session's analysis log by the setting's "auto" (in this checkout it would be on: a window a
    test makes would start it, and the next tests would find it on): the log starts only where a test starts it
    itself with "on" - never in this machine's own state folder -, and it is ended before and after every test."""
    from taslation import analysis

    real_start = analysis.start

    def start(state_dir, setting="auto", root=None):
        if setting != "on" or (state_dir is not None and _real_state_folder(state_dir)):
            return analysis.log()
        return real_start(state_dir, setting, root)

    monkeypatch.setattr(analysis, "start", start)
    analysis.stop()
    yield
    analysis.stop()


@pytest.fixture(autouse=True)
def classical_unless_asked(request, monkeypatch):
    """A test's pipeline detects and erases the classical way, whatever the models folder holds and whatever GPU this
    machine has (art_erase "auto", the default, runs LaMa where torch has CUDA, and after the page is shown where it has
    none: here neither); one that is about the layout and inpainting models is marked ``page_models``, and there torch
    is asked afresh (or the test stands in for its answer)."""
    if request.node.get_closest_marker("page_models") is None:
        monkeypatch.setattr(layout, "available", lambda models_dir: False)
        monkeypatch.setattr(artwork, "available", lambda models_dir, setting="auto", cuda=None: False)
        monkeypatch.setattr(artwork, "later_here", lambda models_dir, setting="auto", cuda=None: False)
        monkeypatch.setattr(health, "page_models_missing", lambda settings: False)
        monkeypatch.setattr(artwork, "_cuda", False)
    else:
        monkeypatch.setattr(artwork, "_cuda", None)


@pytest.fixture(autouse=True)
def no_real_gpu_measured_for_the_ocr(monkeypatch):
    """What runs on the GPU is never judged on this machine's GPU: the judgement's facts (`ocr.place.gather`: the
    card's capacity by NVML) are none - as without an NVIDIA GPU: no start's dialog, "auto" keeps the OCR
    readers on the CPU wherever torch has CUDA -, and each test starts with no session's plan and no failure
    (`place.reset`); a test of the judgement gives its own facts. The translation model is counted as on a server with
    a q8_0 KV cache and no full-size window cache (`ocr.place.server_cache`: never this machine's variables or its
    NVML), unless a test says otherwise."""
    place.reset()
    monkeypatch.setattr(place, "gather", lambda settings=None: None)
    monkeypatch.setattr(place, "server_cache", lambda settings: ("q8_0", False))
    yield
    place.reset()


@pytest.fixture(autouse=True)
def no_experimental_gpu_unless_asked(monkeypatch):
    """No test uses an experimental GPU of this machine's torch (`torchdev`: the Intel GPU of the XPU build, the AMD
    GPU of AMD's ROCm build, Apple silicon's GPU through MPS): each starts with no answer kept, the installed torch
    counted as neither build (`torchdev.xpu_build`, `torchdev.rocm_build`) and the machine as no Mac with Apple silicon
    (`torchdev.mps_platform`), so that CUDA's and the processor's answers are what they always were;
    tests/test_torchdev.py and tests/test_apple_gpu.py stand in for those GPUs themselves. No check of a page's model
    on Apple silicon's GPU is remembered or asked from one test to the next (`mpscheck.forget`: no folders, no answer;
    tests/test_mps_check.py stands in for them)."""
    from taslation import mpscheck, torchdev

    torchdev.forget()
    mpscheck.forget()
    monkeypatch.setattr(torchdev, "xpu_build", lambda: False)
    monkeypatch.setattr(torchdev, "rocm_build", lambda: False)
    monkeypatch.setattr(torchdev, "mps_platform", lambda: False)
    yield
    torchdev.forget()
    mpscheck.forget()


@pytest.fixture(autouse=True)
def no_real_apple_gpu(monkeypatch):
    """No test reads this machine's Apple silicon GPU (`applegpu`: Metal's figures and the computer's memory, the
    judgement's capacity on a Mac): none, as on Windows and Linux - so that the macOS runner judges, names and places as
    the other systems do; tests/test_apple_gpu.py stands in for one, and on macOS reads the real one."""
    from taslation import applegpu

    applegpu.forget()
    monkeypatch.setattr(applegpu, "_read", lambda: None)
    yield
    applegpu.forget()


@pytest.fixture
def gpu_dialog_allowed():
    """A test that shows the start's dialog on the GPU's memory, or the one on the graphics driver, on purpose
    (tests/test_gpu_short_dialog.py, tests/test_gpu_driver_dialog.py)."""
    return True


@pytest.fixture(autouse=True)
def no_gpu_dialog_unless_asked(request, monkeypatch):
    """The start's dialog on the GPU's memory (`ui.dialogs.gpu_short`) and the one on a graphics driver the
    translation program could not use (`ui.dialogs.gpu_driver`) never come up in a test that does not ask for them
    (`gpu_dialog_allowed`): one that would show either fails, whatever thread or callback made it."""
    if "gpu_dialog_allowed" in request.fixturenames:
        yield
        return
    from taslation.ui.dialogs import gpu_driver, gpu_short

    shown: list[int] = []

    def refused(self, *args, **kwargs):
        shown.append(1)
        raise RuntimeError("a GPU dialog of the start came up in a test that does not ask for it")

    monkeypatch.setattr(gpu_short.GpuShortDialog, "__init__", refused)
    monkeypatch.setattr(gpu_driver.GpuDriverDialog, "__init__", refused)
    yield
    assert not shown, "a dialog on the GPU's memory or the graphics driver came up in a test that does not ask for it"


@pytest.fixture(autouse=True)
def no_real_driver_version(monkeypatch):
    """No test reads this machine's graphics driver's version (`devices.nvml_driver_version`, held once read for the
    process): none is known, as on GitHub's runners; a test that wants one gives its own."""
    from taslation import devices

    monkeypatch.setattr(devices, "nvml_driver_version", lambda: "")


@pytest.fixture(scope="session")
def sample_page() -> Image.Image:
    return Image.open(FIXTURES / "sample_page.png").convert("RGB")


@pytest.fixture(scope="session")
def sample_page2() -> Image.Image:
    return Image.open(FIXTURES / "sample_page2.png").convert("RGB")


@pytest.fixture(scope="session")
def sample_truth() -> list[dict]:
    with open(FIXTURES / "sample_page.json", encoding="utf-8") as f:
        return json.load(f)["bubbles"]


@pytest.fixture(scope="session")
def sample_truth2() -> list[dict]:
    with open(FIXTURES / "sample_page2.json", encoding="utf-8") as f:
        return json.load(f)["bubbles"]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    s = Settings(state_dir=tmp_path / "state")
    s.validate()
    # the tests count the model's requests on pages whose lines repeat (`helpers.FakeOcr` goes round six short lines):
    # line reuse, on by default, would answer the repeats itself. tests/test_linememo.py turns it on for its own
    s.reuse_lines = False
    return s


@pytest.fixture(scope="session")
def tk_root():
    """One hidden Tk root for every dialog test, never mapped: on Windows a Tk root created after another one was
    destroyed now and then fails to read Tcl's own library files."""
    import tkinter as tk

    try:
        root = tk.Tk()
    except tk.TclError as e:
        pytest.skip(f"no display ({e})")
    root.withdraw()
    yield root
    root.destroy()


@pytest.fixture
def hidden_root(tk_root):
    """The shared hidden root; what a test left on it goes afterwards, and the window language is English again."""
    from taslation.i18n import set_language

    yield tk_root
    for child in tk_root.winfo_children():
        child.destroy()
    set_language("en")
    # Tk objects a test left in reference cycles are collected here, on the Tk thread: collected by a worker
    # thread (the fake Ollama server's), each waits about a second for the main loop.
    import gc

    gc.collect()


class _NotHere(pytest.Module):
    """(off Windows) A test file of `WINDOWS_ONLY_MODULES`: never imported, reported skipped with its reason."""

    def collect(self):
        why = WINDOWS_ONLY_MODULES[self.path.name]
        pytest.skip(f"Windows only: {why}", allow_module_level=True)


def pytest_pycollect_makemodule(module_path, parent):
    if sys.platform != "win32" and module_path.name in WINDOWS_ONLY_MODULES:
        return _NotHere.from_parent(parent, path=module_path)
    return None


def pytest_collection_modifyitems(config, items):
    """A parallel job runs only its part of a test file divided between jobs (`TASLATION_TEST_SPLIT`, as
    tools/test_shards.py gives it: FILE:I/N keeps the file's tests whose number in collection order leaves I when
    divided by N). Without the variable every test runs. Off Windows the tests of `WINDOWS_ONLY_FILES` are skipped,
    each with its file's reason."""
    if sys.platform != "win32":
        for item in items:
            why = WINDOWS_ONLY_FILES.get(Path(str(item.fspath)).name)
            if why:
                item.add_marker(pytest.mark.skip(reason=f"Windows only: {why}"))
    spec = os.environ.get("TASLATION_TEST_SPLIT", "")
    if not spec:
        return
    import importlib.util

    tool_spec = importlib.util.spec_from_file_location("test_shards_tool",
                                                       Path(__file__).resolve().parent.parent / "tools" / "test_shards.py")
    tool = importlib.util.module_from_spec(tool_spec)
    tool_spec.loader.exec_module(tool)
    seen: dict[str, int] = {}
    keep, drop = [], []
    for item in items:
        name = Path(str(item.fspath)).name
        index = seen.get(name, 0)
        seen[name] = index + 1
        (keep if tool.kept(spec, name, index) else drop).append(item)
    if drop:
        config.hook.pytest_deselected(items=drop)
        items[:] = keep
