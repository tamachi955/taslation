"""TASlation's window on macOS from end to end (stage 3b of the port, docs/DEVELOPMENT.md): `ui.app.App` as ``taslation
gui --window QUERY --book NAME`` opens it, in a process of its own (tests/x11_app_run.py, the same runner as X11's:
nothing in it is X11's), over the stand-in viewer of tests/test_x11_app.py - a Tk window in a process of its own
showing the repository's sample page between dark margins, and its second sample page at the Right arrow -, on GitHub's
macOS runner, its translations made by the canned engine (tools/canned_engine.py: "Line N.", no model). It chooses the
window the query names, follows it by the window events (`capture.macos.events`: polled) with the following of the
turns by the keys begun (`capture.macos.keys`: an event tap, with the Accessibility permission), reads the page with
the OCR on the processor and has its lines translated, letters them over the viewer through the see-through layer's
panels (`capture.macos.layer`) - what the screen shows there is not the viewer's own pixels -, lays its side panes
beside the page, and once closed takes its windows with it and ends.

One test sends a key: the Right arrow, posted (CGEventPost) to the stand-in in front, which then shows its next page -
held by the tap of the turn keys while the page is secured, given on to the stand-in and read in its turn. The tap is
on only while the viewer's window is in front (Windows' rule), so the stand-in is given the front first (another
program is in front on the runner); a tap not on then fails at once with what the hooks counted. It runs
only where the macOS workflow allows input (`mac_sends_keys`: conftest.py `MAC_KEYS`), never on a person's Mac, and
where the tests' process has the Accessibility permission (skipped with a notice otherwise). Nothing else is sent to
the window server but what the programs' own windows ask: no other key, no click.

Skipped where the window server cannot be read (`mac_desktop`) or without the OCR model. The runner's display is of 1
pixel a point: the layer's places (pixels of the viewer's display) are the desktop's (points) there."""

from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import FIXTURES, mac_sends_keys, requires_ocr
from PIL import Image
from test_macos_desktop import _named, _others_over
from test_macos_keys import _post_key
from test_x11_app import (BOOK, MARGIN, PAGE_SIZE, QUERY, READ_S, RUNNER, SHOW_S, STANDIN, START_S, TITLE, TURN_S,
                          WHOLE_S, Child)

KVK_RIGHT_ARROW = 0x7C


@pytest.fixture(scope="module")
def mac_run(tmp_path_factory):
    """The stand-in viewer, and TASlation's window started over it (its state folder the run's own). The window
    server is asked whether it can be read first (`conftest.mac_desktop_missing`): skipped where it cannot, failed in
    the macOS workflow."""
    from conftest import MAC_DESKTOP, mac_desktop_missing

    why = mac_desktop_missing()
    if why:
        if sys.platform == "darwin" and os.environ.get(MAC_DESKTOP) == "1":
            pytest.fail(f"macOS's window server cannot be read by the tests here: {why}")
        pytest.skip(f"macOS only: its window server, read for real ({why})")
    from taslation.capture.macos import desktop, stream

    folder = tmp_path_factory.mktemp("macos-app")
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


@requires_ocr
def test_the_window_starts_over_the_viewer_its_query_names(mac_run):
    run = mac_run
    assert run.app.wait(lambda f: f.get("chosen") or f.get("stage") == "failed", START_S), run.app.told()
    f = run.app.latest
    assert f.get("stage") != "failed" and f["layer"], run.app.told()
    assert f["chosen"] == run.window.hwnd and f["title"] == TITLE, run.app.told()
    # (the window's own area is all of it on macOS, title bar included: the canvas lies at its foot, as wide)
    x, y, width, height = f["origin"]
    assert x == run.canvas["x"] and y <= run.canvas["y"] and width == run.canvas["width"], run.app.told()


@requires_ocr
def test_the_viewer_is_followed_by_the_window_events_and_the_turn_keys(mac_run, capsys):
    """The window follows the viewer by the window events (`capture.WindowEvents`: polled on macOS), and the
    following of the turns by the reader's keys has begun (`ui.turnfollow`); its tap is enabled where the process has
    the Accessibility permission (said otherwise)."""
    from taslation.capture.macos import keys

    run = mac_run
    assert run.app.wait(lambda f: (f.get("turns") or {}).get("on") or f.get("stage") == "failed", START_S), \
        run.app.told()
    f = run.app.latest
    assert f["follow"] == "events" and f["turns"]["on"] and f["front"] in ("viewer", "own", "other"), run.app.told()
    missing = keys.missing_permission()
    if missing:
        with capsys.disabled():
            print(f"\n::notice title=TASlation's window on macOS::the turn keys' tap not enabled: no {missing} "
                  f"permission for the tests' Python on this runner", flush=True)


@requires_ocr
def test_the_page_is_read_and_its_lines_translated(mac_run):
    run = mac_run
    assert run.app.wait(lambda f: len(f.get("translated") or ()) >= 3 or f.get("stage") == "failed", READ_S), \
        run.app.told()
    texts = run.app.latest["translated"]
    assert all(re.fullmatch(r"Line \d+\.", text) for text in texts), run.app.told()
    assert not run.app.latest["said"], run.app.told()  # (no box would have asked the person anything)


@requires_ocr
def test_the_lettering_shows_over_the_viewer(mac_run, capsys):
    """The patches on show over the page: where they are, the screen shows the lettering, not the viewer's own
    pixels (which the capture still reads under the layer's panels). A patch under a window over the viewer is left
    out, as it should be: the runner shows a window of its own in the middle of its display (2.5.4: an alert of
    260 x 250 points at (382, 118)), which the page - at a size the OCR reads - lies under wherever the stand-in
    stands on a display of 1024 x 768 points; the notice says which patches were left out and under which windows."""
    from taslation.capture.macos import desktop

    run = mac_run
    assert run.app.wait(lambda f: f.get("shown") or f.get("stage") == "failed", WHOLE_S), run.app.told()
    f = run.app.latest
    _serial, drawn, origin, size = f["shown"]
    left_out = {i: box for i, box in enumerate(f["boxes"]) if i not in drawn}
    with capsys.disabled():
        print(f"\n::notice title=TASlation's window on macOS::patches drawn {drawn} of {len(f['boxes'])}; left out "
              f"(the viewer's pixels) {left_out or 'none'}; windows over the viewer: "
              f"{_named([o for o in _others_over(run.window.hwnd) if o.pid != run.app.proc.pid])}", flush=True)
    assert drawn and origin == f["origin"][:2] and size == f["origin"][2:], run.app.told()  # (1 pixel a point)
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


@requires_ocr
def test_the_side_panes_stand_beside_the_page(mac_run):
    run = mac_run
    assert run.app.wait(lambda f: all((f.get("panes") or {}).get(side) for side in ("left", "right"))
                        or f.get("stage") == "failed", SHOW_S), run.app.told()
    f = run.app.latest
    x, _y = run.canvas["x"], run.canvas["y"]
    page = (x + MARGIN, x + MARGIN + PAGE_SIZE[0])
    left, right = f["panes"]["left"], f["panes"]["right"]
    assert left[2] <= page[0] + 2 and right[0] >= page[1] - 2, (left, right, page)  # (beside it, not over it)


@mac_sends_keys
@requires_ocr
def test_a_turn_key_in_the_viewer_is_held_first_and_its_next_page_read(mac_run, capsys):
    """The Right arrow posted while the stand-in is in front (the macOS workflow alone: `mac_sends_keys`): the tap
    holds it while the page is secured - the following of the turns counts a turn by a key - and gives it on, so the
    stand-in shows its next page, and that page is read and its lines translated in its turn."""
    from taslation.capture.macos import desktop, keys

    run = mac_run
    missing = keys.missing_permission()
    if missing:
        with capsys.disabled():
            print(f"\n::notice title=TASlation's window on macOS::the turn key not tried: no {missing} permission "
                  f"for the tests' Python on this runner", flush=True)
        pytest.skip(f"no {missing} permission on this runner")

    def ready(f: dict) -> bool:
        return bool(f.get("page") and len(f.get("translated") or ()) >= 3 and (f.get("turns") or {}).get("on"))

    assert run.app.wait(lambda f: ready(f) or f.get("stage") == "failed", READ_S), run.app.told()
    before = run.app.latest
    # the tap is enabled only while the viewer's window (or one of TASlation's) is in front - Windows' rule -, and on
    # the runner another program is in front at the start ("front": "other"): the stand-in is given the front first
    # (a key goes to the program in front, too), and then the tap must be on within the tap thread's looks
    desktop.give_foreground(run.window.hwnd)
    if not run.app.wait(lambda f: f.get("front") == "viewer", 10):
        pytest.skip(f"the stand-in did not come in front (in front: {desktop.foreground_window()}): a key posted "
                    f"would go to another program")
    hooked = run.app.wait(lambda f: (f.get("turns") or {}).get("hooked") or f.get("stage") == "failed", 10)
    assert hooked and run.app.latest.get("stage") != "failed", \
        f"the turn keys' tap not on with the viewer in front: {run.app.latest.get('turns')} - {run.app.told()}"
    _post_key(KVK_RIGHT_ARROW)
    assert run.viewer.wait(lambda line: line.get("page") == 2, 10), run.viewer.told()  # (given on to the viewer)
    assert run.app.wait(lambda f: (f.get("turns") or {}).get("by_key", 0) >= 1, 10), run.app.told()
    assert run.app.wait(lambda f: (f.get("page") not in (None, before["page"]) and len(f.get("translated") or ()) >= 3)
                        or f.get("stage") == "failed", TURN_S), run.app.told()
    assert all(re.fullmatch(r"Line \d+\.", text) for text in run.app.latest["translated"]), run.app.told()
    with capsys.disabled():  # (the tap as the App had it: whether macOS disabled it meanwhile, and why)
        print(f"\n::notice title=TASlation's window on macOS::the turn key held and its next page read; the turn "
              f"keys: {run.app.latest.get('turns')}", flush=True)


@requires_ocr
def test_closed_it_takes_its_windows_with_it_and_ends(mac_run):
    from taslation.capture.macos import quartz

    run = mac_run
    assert run.app.wait(lambda f: f.get("own") or f.get("stage") == "failed", START_S), run.app.told()
    windows = run.app.latest["own"]
    run.app.deadline = None  # (its close has its own time, whenever it comes)
    run.app.send("quit")
    assert run.app.wait(lambda f: f.get("stage") == "closed", 60), run.app.told()
    closed = run.app.latest
    assert closed["layer_closed"] and closed["starts"] >= 1, closed  # (the translator was the canned engine's)
    assert run.app.end(30) == 0, run.app.told()
    assert all(quartz.window(w) is None for w in windows), windows


def test_the_runner_is_the_x11_one_with_nothing_of_x11_s_in_it():
    """The window's runner (tests/x11_app_run.py) imports nothing of X11's: the same file drives the window on macOS."""
    text = Path(RUNNER).read_text(encoding="utf-8")
    assert "capture.x11" not in text and "xlib" not in text
