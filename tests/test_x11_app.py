"""TASlation's window on X11 from end to end (stage 2 of the port, docs/DEVELOPMENT.md): `ui.app.App` as ``taslation
gui --window QUERY --book NAME`` opens it, in a process of its own (tests/x11_app_run.py), over a stand-in viewer - a
Tk window in a process of its own showing the repository's sample page between dark margins, as a reader shows a
page, and its second sample page at the Right arrow -, on the Linux workflow's X server (Xvfb, openbox, picom), its
translations made by the canned engine (tools/canned_engine.py: "Line N.", no model). It chooses the window the query
names, follows it by the X server's events with the following of the turns by the keys begun, reads the page with the
OCR on the processor and has its lines translated, letters them over the viewer through the see-through layer - what
the screen shows there is not the viewer's own pixels -, lays its side panes beside the page, and once closed takes
its windows with it and ends.

One test sends a key: the Right arrow, by XTest, to the stand-in, which then shows its next page - seen first by the
grab of the turn keys and read in its turn. It runs only where the X leg of the Linux workflow names its own Xvfb for
it (`sends_keys`: KEYS_DISPLAY must name $DISPLAY): never on a person's desktop, never on Windows. Nothing else is sent
to the X server but what the programs' own windows ask: no other key, no click.

Skipped without an X server or without the OCR model. What the runner reports is read on every system
(`test_the_runner_reports_what_the_window_has_come_to`)."""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import select
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import FIXTURES, requires_ocr, x11_reachable
from PIL import Image

needs_x = pytest.mark.skipif(not x11_reachable(),
                             reason="no X server (the window on X11 is tried on the Linux workflow's Xvfb)")
# the display a test may send a key to: the X leg of the Linux workflow names its own Xvfb with it (and nothing else
# does), so that no key ever goes to a person's desktop
KEYS_DISPLAY = "TASLATION_TEST_KEYS_DISPLAY"


def may_send_keys() -> bool:
    """Whether a test may send a key here: on Linux, to the display KEYS_DISPLAY names, which is $DISPLAY."""
    named = os.environ.get(KEYS_DISPLAY, "")
    return sys.platform.startswith("linux") and bool(named) and named == os.environ.get("DISPLAY", "")


sends_keys = pytest.mark.skipif(not may_send_keys(), reason=f"no key is sent but where {KEYS_DISPLAY} names "
                                "$DISPLAY: the Linux workflow's own Xvfb")
XK_RIGHT = 0xFF53

RUNNER = Path(__file__).resolve().parent / "x11_app_run.py"
TITLE = "Stand-in reader - Sample book"
QUERY = "Stand-in reader"
BOOK = "Sample book"
PAGE_SIZE = (620, 877)  # the sample page at half its size (1240 x 1754): on the runner's screen of 1600 x 1000
MARGIN = 190  # the dark margins left and right of the page, where the side panes stand
START_S = 60.0  # the window made and the viewer chosen
READ_S = 300.0  # the models loaded on the processor, the page read and translated
SHOW_S = 60.0  # the lettering on show once the page is translated
TURN_S = 120.0  # the next page read and translated after a turn key (the models are loaded by then)
# all the tests' waits for the window end this long after its start, whatever each allows (a window that hangs
# costs the X leg's run that much, not each test's own allowance again)
WHOLE_S = READ_S + TURN_S + 2 * SHOW_S

# the stand-in viewer: its pages (argv[2], then argv[4:]) between dark margins (argv[3] px), in a window titled
# argv[1]; says what Tk says of its canvas once it is shown, shows the next page at the Right arrow and the one before
# at the Left arrow - saying which it shows -, and waits for "quit" on its input
STANDIN = r"""
import faulthandler, json, sys, tkinter as tk

faulthandler.dump_traceback_later(15)
root = tk.Tk(className="standin")
root.title(sys.argv[1])
pages = [tk.PhotoImage(file=path) for path in [sys.argv[2], *sys.argv[4:]]]
margin = int(sys.argv[3])
width, height = pages[0].width() + 2 * margin, pages[0].height()
root.geometry(f"{width}x{height}+40+40")
canvas = tk.Canvas(root, width=width, height=height, highlightthickness=0, borderwidth=0, background="#2b2b2b")
item = canvas.create_image(margin, 0, image=pages[0], anchor="nw")
canvas.pack(fill="both", expand=True)
root.update()
for _ in range(1000):
    if canvas.winfo_viewable():
        break
    root.after(10)
    root.update()
at = [0]


def say():
    root.update()
    print(json.dumps({"canvas": canvas.winfo_id(), "x": canvas.winfo_rootx(), "y": canvas.winfo_rooty(),
                      "width": canvas.winfo_width(), "height": canvas.winfo_height()}), flush=True)


def turn(step):
    to = min(max(at[0] + step, 0), len(pages) - 1)
    if to != at[0]:
        at[0] = to
        canvas.itemconfigure(item, image=pages[to])
        root.update_idletasks()
        print(json.dumps({"page": to + 1}), flush=True)


def command(*_args):
    if sys.stdin.readline().strip() in ("", "quit"):
        root.destroy()


root.bind_all("<Right>", lambda _event: turn(1))
root.bind_all("<Left>", lambda _event: turn(-1))
root.tk.createfilehandler(sys.stdin, tk.READABLE, command)
say()
faulthandler.cancel_dump_traceback_later()
root.mainloop()
"""


class Child:
    """A process of the test's (the stand-in or the window): its lines of JSON as they come (`latest`: the newest),
    its error output in a file of the test's (`told`: with its exit code and the newest line, for a failure)."""

    def __init__(self, argv: list[str], errors: Path, env: dict[str, str] | None = None) -> None:
        self.errors = errors.open("w+", encoding="utf-8")
        self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.errors,
                                     text=True, encoding="utf-8", env=env)
        self.lines: list[dict] = []
        self.latest: dict = {}
        self.other: list[str] = []  # its output's lines that are no JSON
        self.deadline: float | None = None  # (monotonic) no wait goes past it (`WHOLE_S`)

    def told(self) -> str:
        self.errors.flush()
        self.errors.seek(0)
        return (f"exit code {self.proc.poll()}, DISPLAY={os.environ.get('DISPLAY')!r}, its newest line: "
                f"{json.dumps(self.latest, ensure_ascii=False)[:3000]}, its other output: {self.other[-10:]}, "
                f"its error output (the end): {self.errors.read()[-6000:]}")

    def wait(self, wanted, seconds: float) -> bool:
        """Whether a line *wanted* (of the newest line) comes within *seconds* (and before `deadline`), the lines read
        as they come."""
        end = time.monotonic() + seconds
        if self.deadline is not None:
            end = min(end, self.deadline)
        while not wanted(self.latest):
            left = end - time.monotonic()
            if left <= 0:
                return False
            ready, _, _ = select.select([self.proc.stdout], [], [], min(left, 1.0))
            if not ready:
                continue
            line = self.proc.stdout.readline()
            if not line:
                return wanted(self.latest)  # (it ended)
            try:
                said = json.loads(line)
            except ValueError:  # (something of the program's own printed on its output: kept for a failure's text)
                self.other.append(line.rstrip()[:300])
                continue
            self.latest = said
            self.lines.append(said)
        return True

    def send(self, line: str) -> None:
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def end(self, seconds: float = 30.0) -> int | None:
        """Its exit code once it ended by itself within *seconds* (else killed: None)."""
        try:
            return self.proc.wait(seconds)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(5)
            return None
        finally:
            for pipe in (self.proc.stdin, self.proc.stdout, self.errors):
                try:
                    pipe.close()
                except OSError:
                    pass


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    """The stand-in viewer, and TASlation's window started over it (its state folder the run's own)."""
    from taslation.capture.x11 import desktop, stream

    folder = tmp_path_factory.mktemp("x11-app")
    page, second = folder / "page.png", folder / "page2.png"
    for source, path in (("sample_page.png", page), ("sample_page2.png", second)):
        with Image.open(FIXTURES / source) as image:
            image.convert("RGB").resize(PAGE_SIZE, Image.LANCZOS).save(path)
    viewer = Child([sys.executable, "-c", STANDIN, TITLE, str(page), str(MARGIN), str(second)],
                   folder / "standin-errors.txt")
    app = None
    try:
        assert viewer.wait(lambda line: "canvas" in line, 30), viewer.told()
        found: list = []
        end = time.monotonic() + 15
        while not found and time.monotonic() < end:
            found = [w for w in desktop.list_windows() if w.pid == viewer.proc.pid]
            time.sleep(0.1)
        assert found, viewer.told()
        env = {**os.environ, "TASLATION_STATE_DIR": str(folder / "state")}
        app = Child([sys.executable, str(RUNNER), QUERY, BOOK], folder / "window-errors.txt", env=env)
        app.deadline = time.monotonic() + WHOLE_S
        yield SimpleNamespace(app=app, viewer=viewer, window=found[0], canvas=viewer.latest)
    finally:
        stream.close(wait=True)  # (the viewer's frames a capture of the test's began)
        if app is not None and app.proc.poll() is None:
            try:
                app.send("quit")
            except OSError:
                pass
            app.end(60)
        try:
            viewer.send("quit")
        except OSError:
            pass
        viewer.end(10)


@needs_x
@requires_ocr
def test_the_window_starts_over_the_viewer_its_query_names(run):
    assert run.app.wait(lambda f: f.get("chosen") or f.get("stage") == "failed", START_S), run.app.told()
    f = run.app.latest
    assert f.get("stage") != "failed" and f["layer"], run.app.told()
    assert f["chosen"] == run.window.hwnd and f["title"] == TITLE, run.app.told()
    assert f["origin"][:2] == [run.canvas["x"], run.canvas["y"]], run.app.told()  # (the frame is the canvas's)


@needs_x
@requires_ocr
def test_the_viewer_is_followed_by_the_x_server_s_events_and_the_turn_keys(run):
    """No poll on X11: the window follows the viewer by the X server's events (`capture.WindowEvents`), and the
    following of the turns by the reader's keys has begun (`ui.turnfollow`), its grabs made on the viewer's window
    (`capture.x11.keys`)."""
    assert run.app.wait(lambda f: (f.get("turns") or {}).get("hooked") or f.get("stage") == "failed", START_S), \
        run.app.told()
    f = run.app.latest
    assert f["follow"] == "events" and f["turns"]["on"] and f["front"] in ("viewer", "own"), run.app.told()


@needs_x
@requires_ocr
def test_the_page_is_read_and_its_lines_translated(run):
    assert run.app.wait(lambda f: len(f.get("translated") or ()) >= 3 or f.get("stage") == "failed", READ_S), \
        run.app.told()
    texts = run.app.latest["translated"]
    assert all(re.fullmatch(r"Line \d+\.", text) for text in texts), run.app.told()
    assert not run.app.latest["said"], run.app.told()  # (no box would have asked the person anything)


@needs_x
@requires_ocr
def test_the_lettering_shows_over_the_viewer(run):
    """The patches on show over the page: where they are, the screen shows the lettering, not the viewer's own
    pixels (which the capture still reads under the layer)."""
    from taslation.capture.x11 import desktop

    assert run.app.wait(lambda f: f.get("shown") or f.get("stage") == "failed", WHOLE_S), run.app.told()
    f = run.app.latest
    _serial, drawn, origin, size = f["shown"]
    assert drawn and origin == f["origin"][:2] and size == f["origin"][2:], run.app.told()
    own = np.asarray(desktop.capture_window(run.window.hwnd).convert("RGB"), dtype=np.int16)
    assert own.shape[1::-1] == tuple(size), (own.shape, size)
    changed = []
    for index in drawn:
        left, top, right, bottom = f["boxes"][index]
        screen = np.asarray(desktop.capture_screen_rect(origin[0] + left, origin[1] + top, right - left,
                                                        bottom - top).convert("RGB"), dtype=np.int16)
        differs = np.abs(screen - own[top:bottom, left:right]).max(axis=2) > 48
        changed.append(round(float(differs.mean()), 3))
    assert sum(part > 0.02 for part in changed) * 2 >= len(changed), (changed, run.app.told())


@needs_x
@requires_ocr
def test_the_side_panes_stand_beside_the_page(run):
    assert run.app.wait(lambda f: all((f.get("panes") or {}).get(side) for side in ("left", "right"))
                        or f.get("stage") == "failed", SHOW_S), run.app.told()
    f = run.app.latest
    x, y = f["origin"][:2]
    page = (x + MARGIN, y, x + MARGIN + PAGE_SIZE[0], y + PAGE_SIZE[1])
    left, right = f["panes"]["left"], f["panes"]["right"]
    assert left[2] <= page[0] + 2 and right[0] >= page[2] - 2, (left, right, page)  # (beside it, not over it)


def press_key(keysym: int) -> None:
    """The key *keysym* pressed and let go by XTest, on the X server of $DISPLAY - only ever called by a test marked
    `sends_keys`: the workflow's own Xvfb."""
    from taslation.capture.x11 import xlib

    assert may_send_keys()
    xtst = ctypes.CDLL("libXtst.so.6")
    xtst.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
    c = xlib.Connection()
    try:
        with c.lock:
            code = int(c.x11.XKeysymToKeycode(c.dpy, keysym))
            assert code, keysym
            for down in (1, 0):
                xtst.XTestFakeKeyEvent(c.dpy, code, down, 0)
            c.x11.XSync(c.dpy, 0)
    finally:
        c.close()


@sends_keys
@needs_x
@requires_ocr
def test_a_turn_key_in_the_viewer_is_seen_first_and_its_next_page_read(run):
    """The Right arrow pressed while the stand-in has the keys (XTest, on the job's own Xvfb: `sends_keys`): the grab
    sees it first - the following of the turns counts a turn by a key - and passes it on, so the stand-in shows its
    next page, and that page is read and its lines translated in their turn."""
    from taslation.capture.x11 import desktop

    def ready(f: dict) -> bool:
        return bool(f.get("page") and len(f.get("translated") or ()) >= 3 and (f.get("turns") or {}).get("hooked"))

    assert run.app.wait(lambda f: ready(f) or f.get("stage") == "failed", READ_S), run.app.told()
    before = run.app.latest
    assert desktop.give_foreground(run.window.hwnd), run.app.told()  # (the keys go where the keyboard's focus is)
    assert run.app.wait(lambda f: f.get("front") == "viewer", 10), run.app.told()
    press_key(XK_RIGHT)
    assert run.viewer.wait(lambda line: line.get("page") == 2, 10), run.viewer.told()  # (passed on to the viewer)
    assert run.app.wait(lambda f: (f.get("turns") or {}).get("by_key", 0) >= 1, 10), run.app.told()
    assert run.app.wait(lambda f: (f.get("page") not in (None, before["page"]) and len(f.get("translated") or ()) >= 3)
                        or f.get("stage") == "failed", TURN_S), run.app.told()
    assert all(re.fullmatch(r"Line \d+\.", text) for text in run.app.latest["translated"]), run.app.told()


@needs_x
@requires_ocr
def test_closed_it_takes_its_windows_with_it_and_ends(run):
    from taslation.capture.x11 import xlib

    assert run.app.wait(lambda f: f.get("own") or f.get("stage") == "failed", START_S), run.app.told()
    windows = run.app.latest["own"]
    run.app.deadline = None  # (its close has its own time, whenever it comes)
    run.app.send("quit")
    assert run.app.wait(lambda f: f.get("stage") == "closed", 60), run.app.told()
    closed = run.app.latest
    assert closed["layer_closed"] and closed["starts"] >= 1, closed  # (the translator was the canned engine's)
    assert run.app.end(30) == 0, run.app.told()
    with xlib.shared().use() as c:
        assert all(c.attributes(w) is None for w in windows)


# ------------------------------------------------------------------ on every system: what the runner says
def test_a_key_is_sent_only_to_the_display_the_workflow_names_for_it(monkeypatch):
    monkeypatch.setenv("DISPLAY", ":99")
    monkeypatch.delenv(KEYS_DISPLAY, raising=False)
    assert not may_send_keys()
    for other in ("", ":0", ":99.0"):
        monkeypatch.setenv(KEYS_DISPLAY, other)
        assert not may_send_keys(), other
    monkeypatch.setenv(KEYS_DISPLAY, ":99")
    assert may_send_keys() == sys.platform.startswith("linux")  # (never on Windows)
    monkeypatch.delenv("DISPLAY")
    assert not may_send_keys()


def test_the_runner_reports_what_the_window_has_come_to():
    sys.path.insert(0, str(RUNNER.parent))
    try:
        import x11_app_run as runner
    finally:
        sys.path.remove(str(RUNNER.parent))

    class Over:
        hwnd, panes = 5, {"left": 6}

        def shown(self):
            return (3, (0, np.int64(2)), (40, 63), (1000, 877))

        def why_not_shown(self):
            return {"boxes": ((1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12)), "hidden": ""}

        def pane_shown(self, side):
            return (1, 2, 3, 4) if side == "left" else None

        def own_windows(self):
            return frozenset({5, 6})

    result = SimpleNamespace(regions=[SimpleNamespace(source_text="一"), SimpleNamespace(source_text="二")],
                             translated=[SimpleNamespace(translated_text="Line 1.")], error="")
    app = SimpleNamespace(_see_through=Over(), selected=None, ready=True, busy=False, last_result=result,
                          status_var=SimpleNamespace(get=lambda: "Ready."))
    said = runner.facts(app, ["a box's text"])
    line = json.loads(json.dumps(said, default=runner._plain))
    mark = hashlib.sha1("一\n二".encode("utf-8")).hexdigest()[:12]
    assert line == {"layer": True, "chosen": 0, "title": "", "ready": True, "busy": False, "said": ["a box's text"],
                    "status": "Ready.", "follow": "", "front": "", "regions": 2, "page": mark,
                    "translated": ["Line 1."], "error": "", "shown": [3, [0, 2], [40, 63], [1000, 877]],
                    "boxes": [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12]], "hidden": "",
                    "panes": {"left": [1, 2, 3, 4], "right": None}, "own": [5, 6]}
    app._following = SimpleNamespace(mode="events", owner="viewer")
    app._turn_state = SimpleNamespace(on=True, hooks=SimpleNamespace(hooked=True), keys=SimpleNamespace(turns=2),
                                      counts={"inputs": 2, "by_key": 1, "by_wheel": 1})
    line = runner.facts(app, [])
    assert (line["follow"], line["front"]) == ("events", "viewer")
    assert line["turns"] == {"on": True, "hooked": True, "seen": 2, "inputs": 2, "by_key": 1}
    boxes = runner.Boxes()
    assert boxes.ask(None, "Change it now?") is False and boxes.tell(None, "Told.") is None
    assert boxes.said == ["Change it now?", "Told."]
    assert runner._plain(np.float32(0.5)) == 0.5 and runner._plain({2, 1}) == [1, 2] and runner._plain(Path("a")) == "a"
