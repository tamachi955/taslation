"""TASlation's window in a Wayland session from end to end (stage 1 of the port, docs/DEVELOPMENT.md, "Other operating
systems", item 5): `ui.app.App` as ``taslation gui --window "Shared window" --book NAME`` opens it, in a process of its
own with the program's whole set of packages (tests/x11_app_run.py, the X leg's runner), in GNOME Shell's headless
session of the Wayland core workflow's own job ("app"), over a stand-in viewer - a Tk window under XWayland, full
screen, showing the repository's sample page between dark margins as a reader shows a page -, its translations made
by the canned engine (tools/canned_engine.py: "Line N.", no model). It chooses the shared window the query names, reads
the page from the window's frames with the OCR on the processor and has its lines translated, letters them over the
viewer through the see-through layer (the X11 overlay under XWayland) - what the compositor's screenshot shows there
is not the viewer's own pixels -, lays its side panes beside the page, and once closed ends. Then stage 2 (item 6),
in the same session: the stand-in a normal window, its output's stream shared beside its window's (`normal`), the
window's place found on the screen, the page read and lettered there - inside the stand-in's page on the
compositor's screenshot -, kept through LOOKS looks with no failed check, and found and lettered again once the
stand-in has moved itself.

The share: the portal's dialog needs a person, so the window stream is started by the compositor's own interface -
Mutter's private ScreenCast (GNOME Shell in its unsafe mode, a test switch), the stream the portal asks Mutter for
once a person has chosen - and its PipeWire node handed to the runner, which takes it for the share
(`x11_app_run.use_node`, TEST-ONLY; the program never has it). Nothing is sent to the stand-in: no key, no click.
Each fact is printed as "wayland-app: gnome <topic>: <result>".

Skipped anywhere but in that job (`on_its_runner` and TASLATION_TEST_APP_PYTHON, the job's virtual environment of the
program's packages, named by the job alone): it starts a compositor. What the runner adds for it is read on every
system (`test_the_runner_takes_a_stream_s_node_for_the_share_and_says_what_it_has_of_it`)."""

from __future__ import annotations

import json
import os
import re
import select
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from PIL import Image
from test_wayland_live import COMPOSITOR, live

ROOT = Path(__file__).resolve().parent.parent
RUNNER = ROOT / "tests" / "x11_app_run.py"
SAMPLE = ROOT / "tests" / "fixtures" / "sample_page.png"
APP_PYTHON = os.environ.get("TASLATION_TEST_APP_PYTHON", "")  # (the app job's .venv/bin/python)
TITLE = "Stand-in reader"
QUERY = "Shared window"  # (the one window a Wayland session lists: `capture.wayland.desktop.SHARED_TITLE`)
BOOK = "Sample book"
SHARED_WINDOW = 1 << 30  # (`capture.wayland.stream.SHARED_WINDOW`)
OUTPUT = (1280, 1024)  # the headless output (tools/wayland_probe.py's WIDTH, HEIGHT)
PAGE_SIZE = (724, 1024)  # the sample page (1240 x 1754) fitted to the output's height, as a reader shows it
DARK = (0x2B, 0x2B, 0x2B)  # the stand-in's margins
# GNOME Shell's Eval (unsafe mode, test-only): its notifications' banners blocked and the ones it has dismissed - a
# session without GNOME's display manager says at its start that the screen lock is off, in a banner over the top of
# the screen that does not go while the session is idle (ci/linux-52: 3.5 % of the screen)
GNOME_QUIET_JS = """(function () {
try {
  const tray = Main.messageTray; let gone = 0;
  if ('bannerBlocked' in tray) tray.bannerBlocked = true;
  for (const source of tray.getSources())
    for (const n of [...source.notifications]) { n.destroy(); gone++; }
  return {dismissed: gone, blocked: !!tray.bannerBlocked};
} catch (e) { return {error: String(e)}; }
})()"""
START_S = 60.0  # the window made and the shared window chosen
READ_S = 240.0  # the models loaded on the processor, the page read and translated
SHOW_S = 60.0  # the lettering on show once the page is translated
WHOLE_S = READ_S + 2 * SHOW_S  # (every wait for the window ends this long after its start)
FROM_CACHE = "shown from earlier translations"  # (`pipeline.from_cache`'s English line: the window is in English)
BOX_SLACK = 2  # px: a region's box from the cache is the page unit's share of it, set on the page again


def same_boxes(after: Any, before: Any) -> bool:
    """Whether the lettering's boxes on the screen (`facts`' "boxes") are the same, each within BOX_SLACK."""
    return bool(before) and len(after or ()) == len(before) and all(
        len(a) == len(b) == 4 and all(abs(int(p) - int(q)) <= BOX_SLACK for p, q in zip(a, b))
        for a, b in zip(after, before))

app_job = pytest.mark.skipif(not APP_PYTHON, reason="the window from end to end runs in the Wayland core workflow's "
                             "app job alone, with the program's packages (TASLATION_TEST_APP_PYTHON)")

# the stand-in viewer: the page (argv[2]) in the middle of a window titled argv[1] with dark margins, full screen - a
# normal window of the geometry argv[3] ("WxH+X+Y") where one is given -; says where its canvas and the page lie each
# time that changes, and waits for "quit" or "move X Y" (its own request to be moved, as an X11 client makes it) on
# its input
STANDIN = r"""
import faulthandler, json, sys, tkinter as tk

faulthandler.dump_traceback_later(20)
root = tk.Tk(className="standin")
root.title(sys.argv[1])
root.configure(background="#2b2b2b")
page = tk.PhotoImage(file=sys.argv[2])
canvas = tk.Canvas(root, highlightthickness=0, borderwidth=0, background="#2b2b2b")
canvas.pack(fill="both", expand=True)
item = canvas.create_image(0, 0, image=page, anchor="nw")
said = [None]


def place(_event=None):
    width, height = canvas.winfo_width(), canvas.winfo_height()
    x, y = (width - page.width()) // 2, (height - page.height()) // 2
    canvas.coords(item, x, y)
    line = {"x": canvas.winfo_rootx(), "y": canvas.winfo_rooty(), "width": width, "height": height,
            "page": [x, y, page.width(), page.height()]}
    if line != said[0]:
        said[0] = line
        print(json.dumps(line), flush=True)


def command(*_args):
    line = sys.stdin.readline().split()
    if not line or line[0] == "quit":
        root.destroy()
    elif line[0] == "move" and len(line) == 3:
        root.geometry(f"+{int(line[1])}+{int(line[2])}")
        root.after(300, place)


canvas.bind("<Configure>", place)
root.bind("<Configure>", place, add="+")
root.tk.createfilehandler(sys.stdin, tk.READABLE, command)
if len(sys.argv) > 3:
    root.geometry(sys.argv[3])
else:
    root.attributes("-fullscreen", True)
root.update()
place()
faulthandler.cancel_dump_traceback_later()
root.mainloop()
"""


def fact(topic: str, result: Any) -> None:
    print(f"wayland-app: {COMPOSITOR} {topic}: {' '.join(str(result).split())}", flush=True)


class Child:
    """A process of the test's (the stand-in or the window): its lines of JSON as they come (`latest`: the newest),
    its error output in a file kept with the job's logs (`told`: with its exit code and the newest line)."""

    def __init__(self, argv: list[str], errors: Path, env: dict[str, str]) -> None:
        self.errors = errors.open("w+", encoding="utf-8")
        self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.errors,
                                     text=True, encoding="utf-8", env=env)
        self.lines: list[dict] = []
        self.latest: dict = {}
        self.other: list[str] = []
        self.deadline: float | None = None

    def told(self) -> str:
        self.errors.flush()
        self.errors.seek(0)
        return (f"exit code {self.proc.poll()}, its newest line: {json.dumps(self.latest, ensure_ascii=False)[:3000]}, "
                f"its other output: {self.other[-10:]}, its error output (the end): {self.errors.read()[-6000:]}")

    def wait(self, wanted: Any, seconds: float) -> bool:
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
                return wanted(self.latest)
            try:
                said = json.loads(line)
            except ValueError:
                self.other.append(line.rstrip()[:300])
                continue
            self.latest = said
            self.lines.append(said)
        return True

    def drain(self, seconds: float = 0.3) -> dict:
        """The newest line once every line said so far - and for *seconds* more - is read (`latest` is the newest
        line read: one said since is not in it before)."""
        end = time.monotonic() + seconds
        while True:
            left = max(0.0, end - time.monotonic())
            ready, _, _ = select.select([self.proc.stdout], [], [], left)
            if not ready:
                return self.latest
            line = self.proc.stdout.readline()
            if not line:
                return self.latest
            try:
                said = json.loads(line)
            except ValueError:
                self.other.append(line.rstrip()[:300])
                continue
            self.latest = said
            self.lines.append(said)

    def send(self, line: str) -> None:
        try:
            self.proc.stdin.write(line + "\n")
            self.proc.stdin.flush()
        except (OSError, ValueError):
            pass

    def end(self, seconds: float = 30.0) -> int | None:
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


def off_part(shot: Any, expected: Any, box: tuple[int, int, int, int]) -> float:
    """The part of *box* (left, top, right, bottom) where two RGB pictures differ by more than 48 on a channel."""
    left, top, right, bottom = box
    a = np.asarray(shot, dtype=np.int16)[top:bottom, left:right]
    b = np.asarray(expected, dtype=np.int16)[top:bottom, left:right]
    return round(float((np.abs(a - b).max(axis=2) > 48).mean()), 3) if a.size else 0.0


@pytest.fixture(scope="module")
def run():
    """GNOME Shell's headless session (the probe's helpers), the stand-in full screen in it, its window stream started
    by Mutter's own interface, and TASlation's window started over it (its state folder the run's own)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import wayland_probe as wp

    out = Path(os.environ["RUNNER_TEMP"]) / f"wayland-app-{COMPOSITOR}"
    probe = wp.Probe(COMPOSITOR, out, wp.Report(COMPOSITOR, out))
    viewer = app = None
    session = None
    held: SimpleNamespace | None = None
    try:
        probe.start_pipewire()
        assert probe.start_compositor(), f"the compositor did not start: {probe.log_tail(COMPOSITOR, 20)}"
        probe.connect_bus()
        assert probe.display, "no XWayland display in the session"
        fact("GNOME Shell's notifications (Eval, test-only)", probe.shell_eval(GNOME_QUIET_JS))
        page = out / "page.png"  # (the repository's sample page, fitted: no other picture is made here)
        with Image.open(SAMPLE) as image:
            image.convert("RGB").resize(PAGE_SIZE, Image.LANCZOS).save(page)
        viewer = Child([APP_PYTHON, "-c", STANDIN, TITLE, str(page)], probe.logs / "standin-errors.txt",
                       env=probe.x_env())
        assert viewer.wait(lambda line: (line.get("width"), line.get("height")) == OUTPUT, 30), viewer.told()
        fact("the stand-in", f"canvas {viewer.latest}")
        placed: dict[str, Any] = {}

        def full() -> bool:
            placed.clear()
            placed.update(next((w for w in probe.cast_windows() if TITLE in str(w.get("title"))), {}))
            return bool(placed.get("full"))

        assert wp.wait_for(full, 15, every=0.3), f"the stand-in is not full screen in Mutter's list: {placed}"
        fact("the stand-in in Mutter's list", {k: placed.get(k) for k in ("x11", "full", "focus", "x", "y", "w",
                                                                           "h")})
        x, y, w, h = viewer.latest["page"]
        expected = np.zeros((OUTPUT[1], OUTPUT[0], 3), np.uint8)
        expected[:] = DARK
        with Image.open(page) as image:
            expected[y:y + h, x:x + w] = np.asarray(image.convert("RGB"))
        before = None
        for _ in range(20):  # (the screen as the stand-in drew it, once the compositor has shown it)
            probe.shell_eval(GNOME_QUIET_JS)  # (a notification that came since)
            before = probe.screenshot("standin")
            if before is not None and off_part(before, expected, (0, 0) + OUTPUT) < 0.02:
                break
            time.sleep(0.5)
        assert before is not None, "no screenshot of the compositor's"
        fact("the stand-in on the screen", f"{off_part(before, expected, (0, 0) + OUTPUT)} of its pixels otherwise")
        assert off_part(before, expected, (0, 0) + OUTPUT) < 0.02, "the screen does not show the stand-in"
        session, streams = probe.cast_session([("window", placed["id"])])
        node = streams[0].get("node") if streams else None
        fact("the stand-in's window stream (Mutter's own interface, test-only)",
             f"node {node}; {streams[0].get('parameters') if streams else 'no stream'}")
        assert node is not None, f"no stream's node within 10 s: {streams}"
        env = dict(probe.env, WAYLAND_DISPLAY=probe.wayland, DISPLAY=probe.display, XDG_SESSION_TYPE="wayland",
                   TASLATION_STATE_DIR=tempfile.mkdtemp(prefix="wayland-app-state-"),  # (not with the job's logs)
                   TASLATION_TEST_WAYLAND_NODE=str(node))
        app = Child([APP_PYTHON, str(RUNNER), QUERY, BOOK], probe.logs / "window-errors.txt", env=env)
        app.deadline = time.monotonic() + WHOLE_S
        held = SimpleNamespace(app=app, viewer=viewer, probe=probe, before=before, page=(x, y, x + w, y + h),
                               session=session, out=out)
        yield held
    finally:
        if held is not None:  # (the normal window's run may have ended them already: `normal`)
            app, viewer, session = held.app, held.viewer, held.session
        if app is not None and app.proc.poll() is None:
            app.send("quit")
            app.end(60)
        if viewer is not None and viewer.proc.poll() is None:
            viewer.send("quit")
            viewer.end(10)
        if session is not None:
            probe.cast_stop(session)
        probe.stop()


@live
@app_job
def test_the_window_starts_over_the_shared_window_its_query_names(run):
    assert run.app.wait(lambda f: f.get("chosen") or f.get("stage") == "failed", START_S), run.app.told()
    f = run.app.latest
    fact("the window's start", {k: f.get(k) for k in ("layer", "chosen", "title", "origin", "follow", "status")})
    assert f.get("stage") != "failed" and f["layer"], run.app.told()
    assert f["chosen"] == SHARED_WINDOW and f["title"] == QUERY, run.app.told()
    assert f["origin"] == [0, 0, *OUTPUT], run.app.told()  # (full screen: the output's place)


@live
@app_job
def test_the_page_is_read_from_the_shared_window_s_frames_and_its_lines_translated(run):
    assert run.app.wait(lambda f: len(f.get("translated") or ()) >= 3 or f.get("stage") == "failed", READ_S), \
        run.app.told()
    f = run.app.latest
    fact("the share as the program has it", f.get("share"))
    fact("the layer's looks that ended with a fault", f.get("look_errors"))
    fact("the page read", f"{f.get('regions')} regions, {len(f['translated'])} lines translated; status "
                          f"{f.get('status')!r}")
    assert f["share"]["state"] == "sharing" and f["share"]["full_screen"], run.app.told()
    assert all(re.fullmatch(r"Line \d+\.", text) for text in f["translated"]), run.app.told()
    assert not f["said"], run.app.told()  # (no box would have asked the person anything)


@live
@app_job
def test_the_lettering_shows_over_the_viewer_on_the_compositor_s_screen(run):
    """The patches on show over the page: where they are, the compositor's screenshot shows the lettering, not the
    stand-in's own pixels (the screenshot taken before the window started)."""
    assert run.app.wait(lambda f: f.get("shown") or f.get("stage") == "failed", WHOLE_S), run.app.told()
    f = run.app.latest
    _serial, drawn, origin, size = f["shown"]
    assert drawn and origin == [0, 0] and size == list(OUTPUT), run.app.told()
    changed: list[float] = []
    for _ in range(10):  # (the overlay's pixels reach the compositor's screen a frame or two after it drew them)
        after = run.probe.screenshot("lettered")
        assert after is not None, "no screenshot of the compositor's"
        changed = [off_part(after, run.before, tuple(f["boxes"][index])) for index in drawn]
        if sum(part > 0.02 for part in changed) * 2 >= len(changed):
            break
        time.sleep(0.5)
    left, top, right, bottom = run.page
    fact("the lettering on the screen", f"{len(drawn)} patches drawn, the part of each that differs from the "
         f"stand-in: {changed}; the page elsewhere: {off_part(after, run.before, (left, top, right, bottom))}")
    assert sum(part > 0.02 for part in changed) * 2 >= len(changed), (changed, run.app.told())


@live
@app_job
def test_the_side_panes_stand_beside_the_page(run):
    assert run.app.wait(lambda f: all((f.get("panes") or {}).get(side) for side in ("left", "right"))
                        or f.get("stage") == "failed", SHOW_S), run.app.told()
    f = run.app.latest
    left, right = f["panes"]["left"], f["panes"]["right"]
    fact("the side panes", f"left {left}, right {right}; the page {list(run.page)}")
    assert left[2] <= run.page[0] + 2 and right[0] >= run.page[2] - 2, (left, right, run.page)


@live
@app_job
def test_translate_asks_the_shared_window_s_frames_anew_and_the_page_stays_lettered(run):
    """The person's Translate (the runner's "translate": `translate_now`, as the left pane's row runs it) makes the
    stream's pipeline anew (`capture.frames_anew` - the way out where a compositor sends a running stream no frame of a
    turned page): its first frame comes, the same page is read from it (from the cache) and lettered again.

    The same page is the same regions in the same places with the same translations, the page's line saying they came
    from the cache (`pipeline.from_cache`). Not the page's mark (`x11_app_run.page_mark`, of the regions' read text):
    the cache never keeps the original's text (taslation/cache.py), so a page shown from it has none, and its mark is
    that of six empty lines (ci/linux-56: 31789ace8fdb against the first reading's 3d250cc36601; the same two marks
    in a window-free run of the pipeline over the same picture twice, on 2026-12-14). Until ci/linux-55 this test
    looked as soon as the new pipeline's first frame had come, before the page was read again ("Looking at the
    page..."), and found the first reading's mark still there; on ci/linux-56 that first frame did not come (the
    pipeline's source took a buffer without memory - "GStreamer-CRITICAL ... gst_buffer_peek_memory", the plugin's
    own line, also on ci/linux-55's kwin leg without stage 2 - and the pipeline was made anew once more after its
    FIRST_FRAME_S), and the page read again from the frame there was had come first."""
    assert run.app.wait(lambda f: f.get("shown") or f.get("stage") == "failed", WHOLE_S), run.app.told()
    before = run.app.latest
    run.app.send("translate")
    assert run.app.wait(lambda f: (f.get("share") or {}).get("asked", 0) >= 1 and f.get("shown")
                        and (f.get("share") or {}).get("count", 0) > before["share"]["count"]
                        and FROM_CACHE in str(f.get("status")) and not f.get("busy")
                        or f.get("stage") == "failed", SHOW_S), run.app.told()
    f = run.app.latest
    fact("Translate pressed", f"the share {f['share']}; the page {f.get('page')} (before {before.get('page')}), "
                              f"{f.get('regions')} regions (before {before.get('regions')}), the boxes the same: "
                              f"{same_boxes(f.get('boxes'), before.get('boxes'))}, the translations the same: "
                              f"{f.get('translated') == before.get('translated')}; status {f.get('status')!r}; the "
                              f"layer's looks that ended with a fault {f.get('look_errors')}")
    assert f["share"]["state"] == "sharing" and f["share"]["full_screen"], run.app.told()
    assert f.get("regions") == before.get("regions") and f.get("translated") == before.get("translated"), run.app.told()
    assert same_boxes(f.get("boxes"), before.get("boxes")), (before.get("boxes"), run.app.told())
    assert f["shown"][2:] == [[0, 0], list(OUTPUT)], run.app.told()


@live
@app_job
def test_closed_it_takes_its_windows_with_it_and_ends(run):
    assert run.app.wait(lambda f: f.get("own") or f.get("stage") == "failed", START_S), run.app.told()
    run.app.deadline = None  # (its close has its own time, whenever it comes)
    run.app.send("quit")
    assert run.app.wait(lambda f: f.get("stage") == "closed", 60), run.app.told()
    closed = run.app.latest
    fact("the close", closed)
    assert closed["layer_closed"] and closed["starts"] >= 1, closed  # (the translator was the canned engine's)
    assert run.app.end(30) == 0, run.app.told()


# ------------------------------------------------------------------ stage 2: the viewer in a normal window
NORMAL_TITLE = "Stand-in window"
NORMAL_GEOMETRY = (680, 900, 300, 60)  # the stand-in's canvas (width, height) and its frame's corner asked (x, y)
NORMAL_PAGE = (636, 900)  # the sample page fitted to the canvas's height, as a reader shows it in a window
MOVED_TO = (120, 60)  # the frame's corner the stand-in asks to be moved to
LOOKS, LOOK_EVERY_S = 3, 1.0  # the place and the lettering looked at so often, so far apart


def lettered_parts(shot: Any, before: Any, origin: Any, boxes: Any) -> list[float]:
    """For each lettered box (the page's pixels, at its place's *origin* on the screen) the part of it that differs
    on the screen from what was there before the window started (`off_part`)."""
    ox, oy = int(origin[0]), int(origin[1])
    return [off_part(shot, before, (ox + b[0], oy + b[1], ox + b[2], oy + b[3])) for b in boxes]


def inside(box: Any, area: Any, slack: int = 2) -> bool:
    return (box[0] >= area[0] - slack and box[1] >= area[1] - slack and box[2] <= area[2] + slack
            and box[3] <= area[3] + slack)


@pytest.fixture(scope="module")
def normal(run):
    """The same session once the full-screen run's window has closed: the stand-in a normal window (NORMAL_GEOMETRY,
    the page fitted to it), its window stream and its output's stream started together by Mutter's own interface
    (test-only, as the portal's answer with both kinds gives them: `x11_app_run.use_node`'s screen), and TASlation's
    window started over it: stage 2 - the window's place found on the screen - by the whole program."""
    import wayland_probe as wp
    from test_wayland_live import monitor_of

    probe = run.probe
    if run.app.proc.poll() is None:
        run.app.deadline = None
        run.app.send("quit")
        run.app.end(60)
    run.viewer.send("quit")
    run.viewer.end(10)
    if run.session is not None:
        probe.cast_stop(run.session)
        run.session = None
    viewer = app = session = None
    try:
        page = run.out / "page-normal.png"  # (the repository's sample page, fitted: no other picture is made here)
        with Image.open(SAMPLE) as image:
            image.convert("RGB").resize(NORMAL_PAGE, Image.LANCZOS).save(page)
        width, height, x, y = NORMAL_GEOMETRY
        viewer = Child([APP_PYTHON, "-c", STANDIN, NORMAL_TITLE, str(page), f"{width}x{height}+{x}+{y}"],
                       probe.logs / "standin-normal-errors.txt", env=probe.x_env())
        assert viewer.wait(lambda line: (line.get("width"), line.get("height")) == (width, height), 30), viewer.told()
        placed: dict[str, Any] = {}

        def shown_normal() -> bool:
            placed.clear()
            placed.update(next((w for w in probe.cast_windows() if NORMAL_TITLE in str(w.get("title"))), {}))
            return bool(placed) and not placed.get("full")

        assert wp.wait_for(shown_normal, 15, every=0.3), f"the stand-in is not in Mutter's list: {placed}"
        time.sleep(1.0)
        canvas = viewer.drain()
        shown_normal()
        cx, cy = int(canvas["x"]), int(canvas["y"])
        px, py, pw, ph = canvas["page"]
        expected = np.zeros((OUTPUT[1], OUTPUT[0], 3), np.uint8)
        expected[cy:cy + height, cx:cx + width] = DARK
        with Image.open(page) as image:
            expected[cy + py:cy + py + ph, cx + px:cx + px + pw] = np.asarray(image.convert("RGB"))
        canvas_box = (cx, cy, cx + width, cy + height)
        before = None
        for _ in range(20):  # (the screen as the stand-in drew it, once the compositor has shown it)
            probe.shell_eval(GNOME_QUIET_JS)
            before = probe.screenshot("standin-normal")
            if before is not None and off_part(before, expected, canvas_box) < 0.02:
                break
            time.sleep(0.5)
        assert before is not None, "no screenshot of the compositor's"
        fact("stage 2 the stand-in a normal window: its canvas / Mutter's word / its canvas on the screen",
             f"{canvas} / {({k: placed.get(k) for k in ('x11', 'full', 'max', 'focus', 'x', 'y', 'w', 'h')})} / "
             f"{off_part(before, expected, canvas_box)} of its pixels otherwise")
        assert off_part(before, expected, canvas_box) < 0.02, "the screen does not show the stand-in's canvas"
        session, streams = probe.cast_session([("window", placed["id"]), monitor_of(probe)])
        node = streams[0].get("node") if streams else None
        monitor = streams[1].get("node") if len(streams) > 1 else None
        fact("stage 2 the stand-in's window stream and its output's (Mutter's own interface, test-only)",
             f"{[{k: s.get(k) for k in ('kind', 'node', 'parameters')} for s in streams]}")
        assert node is not None and monitor is not None, f"no streams' nodes within 10 s: {streams}"
        env = dict(probe.env, WAYLAND_DISPLAY=probe.wayland, DISPLAY=probe.display, XDG_SESSION_TYPE="wayland",
                   TASLATION_STATE_DIR=tempfile.mkdtemp(prefix="wayland-app-normal-state-"),
                   TASLATION_TEST_WAYLAND_NODE=str(node),
                   TASLATION_TEST_WAYLAND_SCREEN=f"{monitor} {OUTPUT[0]} {OUTPUT[1]} 0 0")
        app = Child([APP_PYTHON, str(RUNNER), QUERY, BOOK], probe.logs / "window-normal-errors.txt", env=env)
        app.deadline = time.monotonic() + WHOLE_S
        yield SimpleNamespace(app=app, viewer=viewer, probe=probe, before=before, frame=placed, canvas=canvas,
                              page=(cx + px, cy + py, cx + px + pw, cy + py + ph))
    finally:
        if app is not None and app.proc.poll() is None:
            app.deadline = None
            app.send("quit")
            app.end(60)
        if viewer is not None:
            viewer.send("quit")
            viewer.end(10)
        if session is not None:
            probe.cast_stop(session)


def frame_box(win: dict[str, Any]) -> tuple[int, int, int, int]:
    """Mutter's frame rect of a window (x, y, width, height) as left, top, right, bottom."""
    return int(win["x"]), int(win["y"]), int(win["x"]) + int(win["w"]), int(win["y"]) + int(win["h"])


def placed_as(origin: Any, frame: Any, canvas: Any) -> str:
    """Which of the stand-in's rectangles the window's place (*origin*: x, y, width, height) is, within 2 px: its
    frame's (Mutter's frame rect: the title bar drawn by the compositor in the window's stream) or its canvas's
    (none drawn there); "" for neither."""
    if origin is None:
        return ""
    box = (origin[0], origin[1], origin[0] + origin[2], origin[1] + origin[3])
    near = lambda a, b: all(abs(int(p) - int(q)) <= 2 for p, q in zip(a, b))  # noqa: E731
    if near(box, frame_box(frame)):
        return "frame"
    cx, cy = int(canvas["x"]), int(canvas["y"])
    return "canvas" if near(box, (cx, cy, cx + int(canvas["width"]), cy + int(canvas["height"]))) else ""


@live
@app_job
def test_stage_2_the_page_in_a_normal_window_is_read_where_the_screen_shows_it_and_lettered_there(normal):
    """The whole program over a viewer in a normal window with the screen shared beside it (stage 2): the window's
    place found on the screen where Mutter has the window, the page read from the window's frames and its lines
    translated, the lettering shown at that place, and on the compositor's screenshot inside the stand-in's page,
    not the stand-in's own pixels there."""
    assert normal.app.wait(lambda f: (f.get("shown") and len(f.get("translated") or ()) >= 3
                                      and ((f.get("share") or {}).get("screen") or {}).get("state") == "found")
                           or f.get("stage") == "failed", READ_S), normal.app.told()
    f = normal.app.drain()
    share = f.get("share") or {}
    seen = share.get("screen") or {}
    fact("stage 2 the window's start: the place found as / its origin / the share / the place on the screen",
         f"{placed_as(f.get('origin'), normal.frame, normal.canvas)!r} / {f.get('origin')} / "
         f"{({k: share.get(k) for k in ('state', 'format', 'frame', 'full_screen', 'count')})} / {seen}")
    fact("stage 2 the page read", f"{f.get('regions')} regions, {len(f.get('translated') or ())} lines translated; "
                                  f"status {f.get('status')!r}; the layer's looks that ended with a fault "
                                  f"{f.get('look_errors')}")
    _serial, drawn, origin, size = f["shown"]
    boxes = [f["boxes"][index] for index in drawn]
    on_screen = [(origin[0] + b[0], origin[1] + b[1], origin[0] + b[2], origin[1] + b[3]) for b in boxes]
    changed: list[float] = []
    for _ in range(10):  # (the overlay's pixels reach the compositor's screen a frame or two after it drew them)
        after = normal.probe.screenshot("normal-lettered")
        assert after is not None, "no screenshot of the compositor's"
        changed = lettered_parts(after, normal.before, origin, boxes)
        if sum(part > 0.02 for part in changed) * 2 >= len(changed):
            break
        time.sleep(0.5)
    fact("stage 2 the lettering: its origin, size / the patches on the screen / inside the stand-in's page / the "
         "part of each that differs from the stand-in", f"{origin}, {size} / {on_screen} / "
                                                        f"{[inside(b, normal.page) for b in on_screen]} / {changed}")
    assert f.get("stage") != "failed" and share.get("state") == "sharing" and not share.get("full_screen"), \
        normal.app.told()
    assert placed_as(f.get("origin"), normal.frame, normal.canvas), (f.get("origin"), normal.frame, normal.canvas)
    assert seen.get("state") == "found" and seen.get("checks", {}).get("failed") == 0, seen
    assert all(re.fullmatch(r"Line \d+\.", text) for text in f["translated"]), normal.app.told()
    assert list(origin) == list(f["origin"][:2]) and list(size) == list(f["origin"][2:]), (origin, size, f["origin"])
    assert drawn and all(inside(b, normal.page) for b in on_screen), (on_screen, normal.page)
    assert sum(part > 0.02 for part in changed) * 2 >= len(changed), (changed, normal.app.told())


@live
@app_job
def test_stage_2_the_place_and_the_lettering_are_kept_through_three_looks(normal):
    """The page lettered over the normal window, looked at LOOKS times LOOK_EVERY_S apart: each time the place found
    where it was, no check of the screen's frames failed (the lettering over the page is TASlation's own: left out),
    the lettering on the compositor's screen at its boxes."""
    assert normal.app.wait(lambda f: f.get("shown") or f.get("stage") == "failed", WHOLE_S), normal.app.told()
    first = normal.app.drain()
    failed = (((first.get("share") or {}).get("screen") or {}).get("checks") or {}).get("failed")
    looks = []
    for n in range(LOOKS):
        time.sleep(LOOK_EVERY_S)
        f = normal.app.drain()
        seen = (f.get("share") or {}).get("screen") or {}
        shot = normal.probe.screenshot(f"normal-look-{n + 1}")
        shown = f.get("shown")
        parts = lettered_parts(shot, normal.before, shown[2], [f["boxes"][i] for i in shown[1]]) \
            if shot is not None and shown else []
        looks.append({"state": seen.get("state"), "place": seen.get("place"), "origin": f.get("origin"),
                      "shown": shown[2:] if shown else None, "checks": seen.get("checks"),
                      "lettered": sum(part > 0.02 for part in parts), "patches": len(parts)})
    fact("stage 2 three looks: the place, the lettering's origin, the checks, the patches lettered on the screen",
         f"{looks}; the checks failed before the first: {failed}")
    for look in looks:
        assert look["state"] == "found" and look["place"] == looks[0]["place"], looks
        assert look["origin"] == first.get("origin") and look["shown"] == first["shown"][2:], (looks, first)
        assert look["checks"]["failed"] == failed, (looks, failed)
        assert look["patches"] and look["lettered"] * 2 >= look["patches"], looks


@live
@app_job
def test_stage_2_the_viewer_moved_is_found_and_lettered_at_its_new_place(normal):
    """The stand-in moved by its own request: the place found anew where Mutter has it now, the lettering shown at
    that place, on the compositor's screen there."""
    assert normal.app.wait(lambda f: f.get("shown") or f.get("stage") == "failed", WHOLE_S), normal.app.told()
    before = normal.app.drain()
    corner = (int(normal.frame["x"]), int(normal.frame["y"]))
    normal.viewer.send(f"move {MOVED_TO[0]} {MOVED_TO[1]}")
    moved: dict[str, Any] = {}

    def went() -> bool:
        moved.clear()
        moved.update(next((w for w in normal.probe.cast_windows() if NORMAL_TITLE in str(w.get("title"))), {}))
        return bool(moved) and (int(moved["x"]), int(moved["y"])) != corner

    assert went() or until_true(went, 5.0), f"the stand-in was not moved: {moved}"
    shift = (int(moved["x"]) - corner[0], int(moved["y"]) - corner[1])
    want = [before["origin"][0] + shift[0], before["origin"][1] + shift[1]]
    assert normal.app.wait(lambda f: (f.get("shown") or [None] * 3)[2] == want
                           and ((f.get("share") or {}).get("screen") or {}).get("state") == "found"
                           or f.get("stage") == "failed", SHOW_S), (want, normal.app.told())
    f = normal.app.drain()
    shown = f["shown"]
    changed: list[float] = []
    for _ in range(10):
        after = normal.probe.screenshot("normal-moved")
        changed = lettered_parts(after, shifted(normal.before, shift), shown[2], [f["boxes"][i] for i in shown[1]]) \
            if after is not None else []
        if changed and sum(part > 0.02 for part in changed) * 2 >= len(changed):
            break
        time.sleep(0.5)
    fact("stage 2 moved: Mutter's frame rect before, after / the lettering's origin before, after / the place on the "
         "screen / the part of each patch that differs from the stand-in there",
         f"{frame_box(normal.frame)}, {frame_box(moved)} / {before['shown'][2]}, {shown[2]} / "
         f"{(f.get('share') or {}).get('screen')} / {changed}")
    assert changed and sum(part > 0.02 for part in changed) * 2 >= len(changed), (changed, normal.app.told())


def until_true(predicate: Any, seconds: float) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.2)
    return False


def shifted(picture: Any, shift: tuple[int, int]) -> Any:
    """*picture* (the screen before the window started) with everything moved by *shift* - the stand-in's pixels
    where they are after its move (what lay elsewhere does not matter: only the patches' boxes are compared)."""
    out = np.zeros_like(picture)
    h, w = picture.shape[:2]
    dx, dy = shift
    out[max(0, dy):min(h, h + dy), max(0, dx):min(w, w + dx)] = \
        picture[max(0, -dy):min(h, h - dy), max(0, -dx):min(w, w - dx)]
    return out


# ------------------------------------------------------------------ on every system: what the runner adds for it
def test_the_names_are_the_wayland_desktop_s():
    from taslation.capture.wayland import desktop

    assert QUERY == desktop.SHARED_TITLE and SHARED_WINDOW == desktop.SHARED_WINDOW


def test_the_runner_takes_a_stream_s_node_for_the_share_and_says_what_it_has_of_it(monkeypatch):
    from taslation.capture.frames import Frame
    from taslation.capture.wayland import desktop, portal, stream

    sys.path.insert(0, str(RUNNER.parent))
    try:
        import x11_app_run as runner
    finally:
        sys.path.remove(str(RUNNER.parent))
    monkeypatch.setattr(stream, "SOURCE", stream.SOURCE)  # (put back after the test)
    runner.use_node(77)
    source = stream.SOURCE()
    assert source.shared is None and not source.closed()
    assert source.start(stop=lambda: False) == portal.Shared(77, -1) and source.shared == portal.Shared(77, -1)
    source.close()
    assert source.shared is None and not source.closed()
    frame = Frame(np.zeros((4, 6, 4), np.uint8), 3)
    monkeypatch.setattr(stream, "sharing", lambda: (stream.SHARING, ""))
    monkeypatch.setattr(stream, "source_format", lambda: "BGRA")
    monkeypatch.setattr(stream, "peek", lambda hwnd: frame if hwnd == SHARED_WINDOW else None)
    monkeypatch.setattr(stream, "renewals", lambda why=None, had_frames=None: 1 if why == stream.ASKED else 3)
    monkeypatch.setattr(stream, "count", lambda hwnd: 5 if hwnd == SHARED_WINDOW else None)
    monkeypatch.setattr(desktop, "placed", lambda f: object() if f is frame else None)
    assert runner.share_facts() == {"state": "sharing", "why": "", "format": "BGRA", "frame": [6, 4],
                                    "full_screen": True, "count": 5, "renewals": 3, "asked": 1}
    monkeypatch.setattr(stream, "peek", lambda hwnd: None)
    assert runner.share_facts()["frame"] is None and runner.share_facts()["full_screen"] is False
    # stage 2: the output's stream beside the window's, and the place on it said in numbers
    runner.use_node(77, (43, 1280, 1024, 0, 0))
    source = stream.SOURCE()
    assert source.start() == portal.Shared(77, -1, screen=portal.Screen(43, (1280, 1024), (0, 0)), screens=True)
    from taslation.capture.wayland import place, screen

    found = SimpleNamespace(rect=(20, 60, 620, 510))
    tracker = SimpleNamespace(place=lambda: found)
    monkeypatch.setattr(screen, "tracker", lambda: tracker)
    monkeypatch.setattr(screen, "facts", lambda: {"reading": True, "frames": 9, "tracker": {
        "state": place.FOUND, "why": "", "match": {"found": True, "share": 1.0, "ms": 70.0},
        "checks": {"count": 5, "failed": 0, "waited": 1, "unjudged": 0, "fewest": 251, "ms": 2.0}}})
    assert runner.share_facts()["screen"] == {
        "state": "found", "why": "", "place": [20, 60, 620, 510], "frames": 9,
        "checks": {"count": 5, "failed": 0, "waited": 1, "unjudged": 0, "fewest": 251},
        "match": {"found": True, "why": None, "share": 1.0, "edge_share": None, "lead": None, "compared": None}}
    monkeypatch.setattr(screen, "facts", lambda: {"reading": False})
    assert "screen" not in runner.share_facts()


def test_the_normal_window_s_helpers_tell_its_rectangles_and_shift_its_picture():
    """What the stage 2 tests take for the place (`placed_as`: the frame's rect or the canvas's), a patch inside the
    page (`inside`) and the stand-in's pixels after its move (`shifted`)."""
    frame = {"x": 300, "y": 60, "w": 680, "h": 937}
    canvas = {"x": 300, "y": 97, "width": 680, "height": 900}
    assert placed_as([300, 60, 680, 937], frame, canvas) == "frame"
    assert placed_as([301, 98, 679, 899], frame, canvas) == "canvas"
    assert placed_as([0, 0, 1280, 1024], frame, canvas) == "" and placed_as(None, frame, canvas) == ""
    assert inside((10, 10, 20, 20), (8, 8, 22, 22)) and not inside((10, 10, 30, 20), (8, 8, 22, 22))
    picture = np.zeros((6, 8, 3), np.uint8)
    picture[1, 2] = 255
    moved = shifted(picture, (3, 2))
    assert moved[3, 5].tolist() == [255, 255, 255] and int(moved.sum()) == 3 * 255
    assert int(shifted(picture, (-2, -1))[0, 0, 0]) == 255
    before = np.zeros((10, 10, 3), np.uint8)
    after = before.copy()
    after[2:4, 2:6] = 200
    assert lettered_parts(after, before, (2, 2), [(0, 0, 4, 2), (5, 5, 7, 7)]) == [1.0, 0.0]


def test_a_page_read_again_from_the_cache_is_known_by_its_line_and_its_boxes():
    """What the Translate test takes for the same page read again (its docstring): the page's line from the cache in
    the window's English, and the lettering's boxes, each within BOX_SLACK."""
    from taslation.messages import TEMPLATES

    assert FROM_CACHE in TEMPLATES["pipeline.from_cache"]
    assert same_boxes([[10, 20, 30, 40], [1, 2, 3, 4]], [[12, 18, 30, 41], [1, 2, 3, 4]])
    assert not same_boxes([[10, 20, 30, 40]], [[13, 20, 30, 40]])
    assert not same_boxes([[10, 20, 30, 40]], [[10, 20, 30, 40], [1, 2, 3, 4]])
    assert not same_boxes([], []) and not same_boxes(None, None)
