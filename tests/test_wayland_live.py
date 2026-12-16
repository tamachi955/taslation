"""(GitHub's Linux runner alone: .github/workflows/wayland-core.yml) The Wayland parts of the window's part in a real
compositor's headless session of the job's own - GNOME Shell, sway or KWin, started by tools/wayland_probe.py's
`Probe` with PipeWire and the session bus -, a native Wayland window of the probe's (GTK 3) standing in for the
viewer, full screen:

* the session's overlay kind is the one the compositor's globals say (`shell.overlay_kind`), and its outputs are read;
* the see-through surface of that kind (`shell.overlay_class`: a layer surface on sway and KWin, the X11 overlay
  under XWayland, nudged, on GNOME) is drawn over the full-screen window, lets a press through where it takes none,
  takes one in the box it is given and lets one through beside it, is gone when hidden and drawn again when shown;
* (GNOME, KWin) the window's frames read by the program's own stream (`stream`, GStreamer through ctypes) from a
  window stream of the compositor's own (Mutter's private ScreenCast interface, KWin's screencast protocol: a TEST-ONLY
  stand-in for the portal, whose dialog needs a person - `CompositorWindowSource`, which the program never has): its
  pixels in the format with an alpha the program asks for first, frames while it draws and none while it is still,
  the see-through surface not in them, the full-screen rule (`desktop.full_screen_output`) on the window full screen,
  maximised, normal and full screen again - each change of size followed by the program's own stream on its running
  pipeline (none made anew by itself: one that has taken frames is kept; on KWin, whose headless output sends a
  running pipeline next to no frame, the test asks for one made anew where none came: `frame_after`), with the facts
  it is drawn from -, the keeper handing over the page left whole, and the share's end ending the session (STOPPED);
* on every leg, `taslation doctor`'s Wayland lines and what the window's part lacks (`capture.wayland_report`,
  `capture.wayland_lacks`) as the program reads them in that session;
* (GNOME, KWin where its output's stream sends frames) stage 2: the window a normal one, its stream and its output's
  shared together (`CompositorWindowAndScreen`, test-only, as the portal's dialog shares both), its place found on the
  screen against the compositor's frame rect, the page read there, a lettered patch where the layer puts it read on
  the compositor's screenshot, the place kept under it, then moved (hidden, found at the new place), maximised,
  covered in part by another window (hidden, the capture's line) and uncovered (back), full screen (the whole output;
  with the screen's stream ended, stage 1's rule) - each match's and check's numbers printed; and a viewer that is an
  X11 client under XWayland (the same GTK window, GDK_BACKEND=x11): not listed by itself in a Wayland session, shared
  as a window with its screen, found, lettered there and found again moved.

What needs the compositor's pixels - a screenshot of its own, a window stream - is skipped with the reason where the
compositor gives none at all (the KWin 6 container: "Unsupported compositing type", round 6); the rest runs there too.

The presses are the compositor's own test-only input (Mutter's RemoteDesktop interface, sway's seat command, KWin's
fake input under its test switch), into the job's own session alone. Each fact is printed as "wayland-core: ...".
Everything here is skipped anywhere but in that workflow (`on_its_runner`): it starts a compositor and presses in it."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_NAME = "Wayland core"  # .github/workflows/wayland-core.yml's `name`: GITHUB_WORKFLOW in its jobs
COMPOSITOR = os.environ.get("TASLATION_TEST_WAYLAND", "")
MAGENTA_BGRA = (255, 0, 255, 255)  # (the surface's picture: opaque magenta, premultiplied BGRA)
COUNT_GB = (64, 160)  # (the green and blue of the probe's "count" picture: tools/wayland_probe.py's COUNT_GB)
BOX = (100, 100, 300, 200)  # (x, y, width, height) of the surface's picture on the output


def on_its_runner(environ: dict[str, str] | None = None, platform: str | None = None) -> bool:
    """Whether this is a job of the Wayland core workflow on GitHub's Linux runner with a compositor named: GitHub's
    own variables say so, so that no other run of the suite ever starts a compositor."""
    environ = os.environ if environ is None else environ
    platform = sys.platform if platform is None else platform
    return (platform.startswith("linux") and environ.get("GITHUB_ACTIONS") == "true"
            and environ.get("GITHUB_WORKFLOW") == WORKFLOW_NAME and bool(environ.get("RUNNER_TEMP"))
            and environ.get("TASLATION_TEST_WAYLAND", "") in ("gnome", "sway", "kwin"))


live = pytest.mark.skipif(not on_its_runner(), reason="the Wayland core workflow's jobs alone start a compositor "
                          "(.github/workflows/wayland-core.yml)")
WORKFLOW = ROOT / ".github" / "workflows" / "wayland-core.yml"


def fact(topic: str, result: Any) -> None:
    print(f"wayland-core: {COMPOSITOR} {topic}: {' '.join(str(result).split())}", flush=True)


def test_the_gate_is_github_s_runner_in_this_workflow_alone():
    good = {"GITHUB_ACTIONS": "true", "GITHUB_WORKFLOW": WORKFLOW_NAME, "RUNNER_TEMP": "/tmp/r",
            "TASLATION_TEST_WAYLAND": "sway"}
    assert on_its_runner(good, "linux")
    assert not on_its_runner(dict(good, GITHUB_WORKFLOW="Linux core"), "linux")
    assert not on_its_runner(dict(good, GITHUB_ACTIONS=""), "linux")
    assert not on_its_runner(dict(good, TASLATION_TEST_WAYLAND="weston"), "linux")
    assert not on_its_runner(good, "win32")


@pytest.mark.skipif(not WORKFLOW.is_file(), reason="no .github here (GitHub's ZIP leaves it out)")
def test_the_workflow_runs_when_asked_bounded_without_cache_or_token_and_this_file_alone():
    yaml = pytest.importorskip("yaml")
    text = WORKFLOW.read_text("utf-8")
    wf = yaml.safe_load(text)
    on = wf.get("on", wf.get(True))
    assert wf["name"] == WORKFLOW_NAME and on["push"] == {"branches": ["ci/**"]} and "workflow_dispatch" in on
    assert wf["permissions"] == {"contents": "read"} and "${{ github.ref }}" in wf["concurrency"]["group"]
    assert "MAKE_CACHES" not in text and "actions/cache" not in text and "secrets." not in text
    # (three jobs: the runner's compositors, KWin 6 in a container of Ubuntu 26.04's official image, and the window
    # from end to end in GNOME's session - tests/test_wayland_app.py -, its Python with no cache)
    assert sorted(wf["jobs"]) == ["app", "core", "kwin6"]
    assert sorted(wf["jobs"]["core"]["strategy"]["matrix"]["compositor"]) == ["gnome", "kwin", "sway"]
    assert wf["jobs"]["kwin6"]["container"]["image"] == "ubuntu:26.04" and "strategy" not in wf["jobs"]["kwin6"]
    assert "strategy" not in wf["jobs"]["app"] and "container" not in wf["jobs"]["app"]
    runs = 0
    for name, job in wf["jobs"].items():
        assert job["if"] == ("github.event_name == 'workflow_dispatch' || "
                             "contains(github.event.head_commit.message, '[wayland]')")
        # (the container's job longer: its packages are the whole of KWin 6's, 5 minutes not always enough)
        assert job["runs-on"] == "ubuntu-24.04" and 0 < job["timeout-minutes"] <= (20 if name == "kwin6" else 15)
        for step in job["steps"]:
            if step.get("uses", "").startswith("actions/checkout@"):
                assert step["with"]["persist-credentials"] is False
            if step.get("uses", "").startswith("actions/setup-python@"):
                assert set(step["with"]) == {"python-version"}  # (no cache of pip's)
            if "-m pytest" in step.get("run", ""):
                # (the system's Python with the archive's packages, no conftest - the suite's needs the program's
                # whole set -, one file alone, inside a session bus of the job's own, cut by `timeout`)
                assert "dbus-run-session -- /usr/bin/python3 -m pytest" in step["run"]
                own = "tests/test_wayland_app.py" if name == "app" else "tests/test_wayland_live.py"
                assert "--noconftest" in step["run"] and own in step["run"]
                named = {"core": "${{ matrix.compositor }}", "kwin6": "kwin", "app": "gnome"}[name]
                assert step["env"]["TASLATION_TEST_WAYLAND"] == named
                assert "timeout " in step["run"]
                runs += 1
    assert runs == 3
    # (the window's own Python: the app job's virtual environment, named there alone)
    assert wf["jobs"]["app"]["steps"][-2]["env"]["TASLATION_TEST_APP_PYTHON"].endswith("/.venv/bin/python")


@pytest.fixture(scope="module")
def session():
    sys.path.insert(0, str(ROOT / "tools"))
    import wayland_probe as wp

    out = Path(os.environ["RUNNER_TEMP"]) / f"wayland-core-{COMPOSITOR}"
    probe = wp.Probe(COMPOSITOR, out, wp.Report(COMPOSITOR, out))
    try:
        probe.start_pipewire()
        assert probe.start_compositor(), f"the compositor did not start: {probe.log_tail(COMPOSITOR, 20)}"
        probe.connect_bus()
        os.environ.update(WAYLAND_DISPLAY=probe.wayland, XDG_SESSION_TYPE="wayland")
        if probe.display:
            os.environ["DISPLAY"] = probe.display
        probe.wire = wp.Wire(str(probe.runtime / probe.wayland))
        probe.pointer = probe.open_pointer()
        native = probe.child("native", "child-native", probe.wayland_env())
        assert native.wait_line("ready", 30), f"no native window: {native.tail()}"
        assert native.ask("fullscreen", "did fullscreen", 10)
        native.ask("plain", "did plain", 5)
        time.sleep(1.5)
        probe.native = native
        yield probe
    finally:
        probe.stop()


def press(probe: Any, point: tuple[int, int], overlay: Any) -> str:
    """A press and its release at *point* by the compositor's test-only input: who got it - "native" (the window under
    the surface), "surface" (the see-through surface itself), both or "nobody"."""
    native = probe.native
    native.new_lines()
    overlay.presses()
    pointer = probe.pointer
    pointer.move(point[0] + 4, point[1] + 4)
    time.sleep(0.15)
    pointer.move(*point)
    time.sleep(0.25)
    pointer.button(True)
    time.sleep(0.15)
    pointer.button(False)
    time.sleep(0.6)
    who = []
    if any(line.startswith("press native") for line in native.new_lines()):
        who.append("native")
    from taslation.capture.wayland import shell

    if any(event[0] == shell.PRESS for event in overlay.presses()):
        who.append("surface")
    if not who and COMPOSITOR == "gnome" and getattr(probe, "gnome_shell", False):  # (what Mutter itself picks there:
        # the actor that took the press - the window's, the shell's, none -, in the leg's lines)
        import wayland_probe as wp

        try:
            fact(f"a press at {point} reached nobody; Mutter picks there", probe.shell_eval(wp.GNOME_PICK_JS % point))
        except Exception as e:  # noqa: BLE001 - only said: the press's answer stands as it is
            fact(f"a press at {point} reached nobody; Mutter's pick", f"not asked: {type(e).__name__}: {e}")
    return " and ".join(who) or "nobody"


def magenta_at(probe: Any, point: tuple[int, int], name: str) -> bool:
    img = probe.screenshot(name)
    assert img is not None, "no screenshot of the compositor's"
    r, g, b = (int(v) for v in img[point[1], point[0]][:3])
    return r > 200 and g < 60 and b > 200


@pytest.fixture(scope="module")
def no_pixels(session: Any) -> str:
    """Why the compositor gives no pixels of its output at all - no screenshot of its own, nor its output's stream
    (the probe's `screenshot` tries both) -; "" where it gives them. Checks that need pixels skip with it."""
    try:
        shot = session.screenshot("pixels-probe")
        why = "" if shot is not None else "the compositor gave no screenshot"
    except Exception as e:  # noqa: BLE001 - whatever the compositor answers, said in the skip
        why = f"the compositor gives no pixels of its output here ({type(e).__name__}: {' '.join(str(e).split())})"
    fact("the compositor's pixels", why or f"by {getattr(session, 'shot_how', '?')}")
    return why


@live
def test_the_session_s_overlay_kind_and_outputs(session):
    from taslation.capture.wayland import shell, wire

    kind = shell.overlay_kind()
    outputs = wire.outputs()
    fact("overlay kind", kind)
    fact("outputs", "; ".join(f"{o.name} {o.box} pixels {o.pixels} scale {o.scale}" for o in outputs))
    assert kind == (shell.XWAYLAND if COMPOSITOR == "gnome" else shell.LAYER_SHELL)
    assert len(outputs) == 1 and outputs[0].box[2:] == (1280, 1024)


@live
def test_the_portal_s_screencast_as_the_program_s_own_bus_client_reads_it(session, tmp_path):
    """The program's own D-Bus client (`dbus`, pure Python) on a real bus daemon - its authentication, Hello, a
    property read - and what the session's portal says of its ScreenCast: no request is made of it (a request would
    wait for a person)."""
    from taslation.capture.wayland import dbus, portal

    bus = dbus.Bus()
    try:
        fact("the program's bus client", f"connected as {bus.unique_name}, descriptors "
                                          f"{'agreed' if bus.fd_passing else 'refused'}")
        assert bus.fd_passing
        assert bus.unique_name.startswith(":")
    finally:
        bus.close()
    try:
        facts = portal.ScreenCast(tmp_path).facts()
    except portal.Refused as e:
        fact("the portal's ScreenCast", f"none ({e})")
        return
    kinds = [name for bit, name in ((portal.SOURCE_MONITOR, "monitor"), (portal.SOURCE_WINDOW, "window"))
             if facts["sources"] & bit]
    fact("the portal's ScreenCast", f"version {facts['version']}, sources {', '.join(kinds) or 'none'}, cursor "
                                    f"modes {facts['cursors']}")
    assert facts["version"] >= 1


@live
def test_the_see_through_surface_drawn_click_through_taken_hidden_and_shown_again(session, no_pixels):
    """The presses everywhere; whether the surface is drawn, gone and drawn again where the compositor gives pixels
    (else skipped at the end, with why)."""
    import numpy as np

    from taslation.capture.wayland import shell, wire

    kind = shell.overlay_kind()
    overlay = shell.overlay_class(kind)("TASlation see-through")

    def looked(point: tuple[int, int], name: str) -> bool | None:
        return None if no_pixels else magenta_at(session, point, f"core-{kind.split()[0]}-{name}")

    try:
        overlay.place(wire.outputs()[0])
        fact(f"{kind} surface listens to the pointer", overlay.listen())
        x, y, w, h = BOX
        picture = np.zeros((h, w, 4), np.uint8)
        picture[:] = MAGENTA_BGRA
        assert overlay.show(picture, (x, y))
        time.sleep(0.8)
        middle, left, right = (x + w // 2, y + h // 2), (x + w // 4, y + h // 2), (x + 3 * w // 4, y + h // 2)
        drawn = looked(middle, "shown")
        fact(f"{kind} surface over the full-screen window", {True: "drawn", False: "not drawn"}.get(drawn, "not looked "
                                                                                                    "at (no pixels)"))
        if COMPOSITOR == "gnome" and session.gnome_shell:  # (the shell's overview over the windows takes the presses
            # the surface lets through - ci/linux-70: the overview "not seen hidden within 45 s" at the session's start,
            # then no window got them -: seen hidden again first, the start-up over, as the probe's own press test does)
            assert session.gnome_overview(), ("GNOME Shell's overview not seen hidden (the leg's 'overview' line gives "
                                              "the shell's last answer): a press the surface lets through goes to it")
        through = press(session, middle, overlay)
        fact(f"{kind} surface, no box: a press", through)
        assert overlay.take([(0, 0, w // 2, h)])
        time.sleep(0.3)
        taken, beside = press(session, left, overlay), press(session, right, overlay)
        fact(f"{kind} surface, its left half taken: a press there / beside it", f"{taken} / {beside}")
        overlay.hide()
        time.sleep(0.6)
        shown = looked(middle, "hidden")
        assert overlay.show(picture, (x, y))
        time.sleep(0.8)
        again = looked(middle, "shown-again")
        if not no_pixels:
            fact(f"{kind} surface hidden, then shown again", f"{'still drawn' if shown else 'gone'}, then "
                                                             f"{'drawn again' if again else 'not drawn again'}")
        assert (through, taken, beside) == ("native", "surface", "native")
        if no_pixels:
            pytest.skip(f"the surface's pixels not looked at: {no_pixels}")
        assert (drawn, shown, again) == (True, False, True)
    finally:
        overlay.close()


class CompositorWindowSource:
    """TEST-ONLY: a window stream of the compositor's own interface - Mutter's private ScreenCast (the runner's GNOME
    Shell in its unsafe mode, a test switch), KWin's screencast protocol - in place of the portal's, which needs a
    person to choose the window: the interface `stream.SOURCE` gives (`start`, `closed`, `close`, `shared`)."""

    def __init__(self, probe: Any) -> None:
        self.probe, self.session, self.shared, self.stopped = probe, None, None, False

    def start(self, stop: Any = None) -> Any:
        from taslation.capture.wayland import portal

        if self.shared is not None and not self.stopped:
            return self.shared
        self.stopped = False
        place = self.probe.native_place()
        if not place:
            raise portal.Refused(portal.FAILED, "the native window is not among the compositor's")
        self.session, streams = self.probe.cast_session([("window", place["id"])])
        if not streams or streams[0].get("node") is None:
            raise portal.Refused(portal.FAILED, f"no stream's node within 10 s ({streams})")
        self.shared = portal.Shared(int(streams[0]["node"]), -1)
        return self.shared

    def closed(self) -> bool:
        return self.stopped

    def stop(self) -> None:
        """The share ended as the person would end it: the portal's Closed stood in for, the stream stopped."""
        self.stopped = True
        if self.session is not None:
            self.probe.cast_stop(self.session)

    def close(self) -> None:
        if self.session is not None and not self.stopped:
            self.probe.cast_stop(self.session)
        self.session, self.shared = None, None


def near(part: Any, bgr: tuple[int, int, int], within: int = 16) -> int:
    """How many pixels of *part* (BGRA) lie within *within* of *bgr* on every channel. (The native window's "pattern"
    holds no colour within 24 of the probe's palette, magenta among them: `wayland_probe.pattern_colours`.)"""
    import numpy as np

    d = np.abs(part[:, :, :3].astype(int) - np.array(bgr, int)).max(axis=2)
    return int((d <= within).sum())


def frame_facts(bgra: Any) -> str:
    """What a frame of the window stream holds, for the full-screen rule (`desktop.full_screen_output`): its size,
    where its alpha is 0, where it is black, along its last row and column too, and the box of what is drawn."""
    import numpy as np

    h, w = bgra.shape[:2]
    clear = bgra[:, :, 3] == 0
    black = bgra[:, :, :3].max(axis=2) <= 8

    def box(mask: Any) -> str:
        if not mask.any():
            return "none"
        rows, cols = np.where(mask.any(axis=1))[0], np.where(mask.any(axis=0))[0]
        return f"({cols[0]}, {rows[0]}, {cols[-1] + 1}, {rows[-1] + 1})"

    return (f"{w}x{h}; alpha 0 on {clear.mean():.3f}, below 255 on {(bgra[:, :, 3] < 255).mean():.3f}; black on "
            f"{black.mean():.3f}; last row clear {clear[-1].mean():.2f} black {black[-1].mean():.2f}, last column "
            f"clear {clear[:, -1].mean():.2f} black {black[:, -1].mean():.2f}; drawn (alpha above 0) {box(~clear)}, "
            f"not black {box(~black)}")


# KWin on the runner (its headless virtual output, software GL) sends a window stream's new consumer its first frame
# and next to none after it - the Wayland probe: 1 of 90 pictures in 3 s, its output's stream none at all; Wayland
# core, ci/linux-50 and 52: none within 16 s of a change of the window's size. Where a frame is wanted there and the
# running pipeline gives none within RUNNING_WAIT_S, the test asks the stream for a pipeline made anew
# (`stream.renew`), whose first frame KWin sends at once; on GNOME the running pipeline gives them all
RUNNING_WAIT_S = 4.0
_asked: list[float] = []  # (the pipelines the test asked to be made anew: `asked`)


def asked() -> int:
    """How many pipelines the test has asked to be made anew (KWin's leg alone)."""
    return len(_asked)


def frame_after(window: int, seen: int, wait: float) -> tuple[Any, str]:
    """The stream's newest frame once one has come after the count *seen* (None: none within *wait* s), a moment later
    (a change draws a few), and how it came: after how long, on the running pipeline, once the stream made it anew by
    itself (FIRST_FRAME_S without a first frame), or once the test asked for that (KWin: RUNNING_WAIT_S without one)."""
    from taslation.capture.wayland import stream

    made, asked_at, start = stream.renewals(), None, time.monotonic()
    deadline = start + wait
    while (stream.count(window) or 0) <= seen and time.monotonic() < deadline:
        if COMPOSITOR == "kwin" and asked_at is None and time.monotonic() - start >= RUNNING_WAIT_S:
            if stream.renew(window):
                asked_at = time.monotonic() - start
                _asked.append(asked_at)
        time.sleep(0.05)
    came = time.monotonic() - start
    if (stream.count(window) or 0) <= seen:
        error = getattr(stream._session, "error", None)
        return None, (f"no frame within {wait:g} s ({stream.renewals() - made} pipeline(s) made anew; the share "
                      f"{stream.sharing()[0]!r}, the session {error!r})")
    time.sleep(0.8)
    # (read after the wait: a pipeline made anew and its first frame may come within one look of the loop's)
    renewed = stream.renewals() - made
    if asked_at is not None:
        how = f"once the test made the pipeline anew at {asked_at:.1f} s (the running one took none)"
    elif renewed:
        how = f"once the stream made the pipeline anew by itself ({renewed} time(s))"
    else:
        how = "on the running pipeline"
    return stream.peek(window), f"a frame after {came:.1f} s, {how}"


@live
@pytest.mark.skipif(COMPOSITOR not in ("gnome", "kwin"),
                    reason="a window stream without the portal: the compositor's own interface, GNOME's and KWin's")
def test_the_shared_windows_frames_the_surface_not_in_them_full_screen_or_not_and_the_share_ended(session, no_pixels,
                                                                                                    monkeypatch):
    """Facts first, each printed, and the checks at the end: a fact that fails does not hide the ones after it. The
    program's own services on the way: the page read as the window reads it (`desktop.capture_window`), a change of
    the picture after it stood still told as a turn with the frame before it (the keeper, `keys.Hooks`), each change
    of the window's size followed on the running pipeline (on KWin a pipeline the test asked to be made anew where the
    running one took none: `frame_after`), the share's end giving the stopped state and its line. Where the
    compositor gives no pixels at all (`no_pixels`), skipped with why."""
    import numpy as np

    from taslation.capture import turns
    from taslation.capture.windowinfo import CaptureError
    from taslation.capture.wayland import desktop, gst, keys, shell, stream, wire

    fact("GStreamer", "; ".join(gst.missing()) or "every element there")
    source = CompositorWindowSource(session)
    monkeypatch.setattr(stream, "SOURCE", lambda: source)
    window = stream.SHARED_WINDOW
    outputs = wire.outputs()
    checks: dict[str, Any] = {}

    def judged(frame: Any) -> str:
        """The full-screen rule on *frame*, with the alpha of the format the frames come in now."""
        verdict = desktop.full_screen_output(frame, outputs, desktop.carries_alpha(stream.source_format()))
        return verdict.name if verdict else "not full screen"

    try:
        first = stream.latest(window, timeout=20.0)
        state = stream.sharing()
        if first is None and no_pixels:
            pytest.skip(f"no window stream here ({state}, {getattr(stream._session, 'error', '')}): {no_pixels}")
        assert first is not None, f"no frame ({state}, {getattr(stream._session, 'error', '')})"
        frame = first.bgra
        h, w = frame.shape[:2]
        b, g, r, a = (int(v) for v in frame[h // 2, w // 2])
        told = stream.source_format()
        fact("the frames' format as the program asked for it", f"{told or '(not told)'} - {stream.alpha_line(told)}")
        checks["format"] = desktop.carries_alpha(told)
        fact("the window's first frame", f"{frame_facts(frame)}, its middle B G R A {b} {g} {r} {a}")
        verdict = judged(frame)
        fact("the full-screen rule, full screen", verdict)
        checks["first frame"] = ((w, h), g > 150 and r < 60 and b < 60, verdict != "not full screen")
        try:
            page = desktop.capture_window(window)
            checks["page read"] = (page.size, page.getpixel((page.width // 2, page.height // 2)))
        except CaptureError as e:
            checks["page read"] = e.message.code
        fact("the page read as the window reads it", checks["page read"])

        # frames while it draws, none while it is still (KWin on the runner draws with software GL: a few frames a
        # second at most - round 5 measured some 0.3 a second -, so one frame of the 60 is what is asked there)
        before = stream.count(window)
        session.native.ask("animate 2 30", "did animate", 5)
        time.sleep(2.6)
        drawing = stream.count(window) - before
        still_from = stream.count(window)
        time.sleep(1.5)
        still = stream.count(window) - still_from
        fact("frames while the window drew 30 a second for 2 s / while still for 1.5 s", f"{drawing} / {still}")
        checks["frames"] = (drawing >= (1 if COMPOSITOR == "kwin" else 10), still <= 2)

        # the see-through surface over the window is not in its frames (magenta, near it on every channel: none of
        # the pattern's colours is)
        overlay = shell.overlay_class(shell.overlay_kind())("TASlation see-through")
        try:
            overlay.place(outputs[0])
            x, y, bw, bh = BOX
            picture = np.zeros((bh, bw, 4), np.uint8)
            picture[:] = MAGENTA_BGRA
            assert overlay.show(picture, (x, y))
            # (the keeper: the picture stands still - the window's last "count" picture of the drawing above - and
            # the next change is a turn, handed over with the page it left: the newest frame before it, whole)
            still_since, counted = time.monotonic(), stream.count(window)
            while time.monotonic() - still_since < 1.0 and time.monotonic() < still_since + 15:
                if stream.count(window) != counted:
                    still_since, counted = time.monotonic(), stream.count(window)
                time.sleep(0.05)
            queued: list[Any] = []
            turn_keys = turns.TurnKeys()
            turn_keys._queue = lambda turn: queued.append(turn) or turn
            hooks = keys.Hooks(lambda: True, lambda: window, turn_keys)
            hooks.start()
            time.sleep(0.3)
            seen = stream.count(window)
            page_left = stream.peek(window)
            session.native.ask("pattern", "did pattern", 5)
            held, how = frame_after(window, seen, 16.0)
            hooks.stop()
            fact("the stream after the pattern was drawn", how)
            first_turn = queued[0] if queued else None
            left = first_turn.held.frame.bgra if first_turn is not None and first_turn.held is not None else None
            mid = left[left.shape[0] // 2:left.shape[0] // 2 + 1, left.shape[1] // 2:left.shape[1] // 2 + 1] \
                if left is not None else None
            middle = tuple(int(v) for v in mid[0, 0][:3]) if mid is not None else None
            whole = left is not None and page_left is not None and np.array_equal(left, page_left.bgra)
            fact("the keeper at the pattern drawn", f"{len(queued)} turn(s) by the frames, {hooks.joined} change(s) "
                 f"joined; the first: still {getattr(first_turn, 'still_ms', None)} ms, the frame before it B G R "
                 f"{middle} ({'the page left, whole' if whole else 'not the newest frame before the pattern'}; the "
                 f"probe's count picture is B G R ({COUNT_GB[1]}, {COUNT_GB[0]}, its count))")
            checks["turn by the frames"] = (bool(queued) and first_turn.by == "frame", whole)
            part = held.bgra[y: y + bh, x: x + bw] if held is not None else None
            magenta = near(part, MAGENTA_BGRA[:3]) if part is not None else -1
            fact("the surface in the window's frame", f"{magenta} magenta pixels of {bw * bh} under it" if
                 part is not None else "no frame of the pattern")
            checks["surface not in the frames"] = magenta == 0
        finally:
            overlay.close()
            session.native.ask("plain", "did plain", 5)

        # the window's size changed, as a person does it: maximised, a normal window, full screen again - each
        # followed by the program's own stream on its running pipeline (none made anew by the stream itself: a
        # pipeline that has taken frames is kept; on KWin the test's own asked for, `frame_after`), the full-screen
        # rule judging each with the alpha of the format the frames come in
        verdicts, sizes = {}, {}
        def made_anew() -> dict[str, int]:
            """The pipelines made anew so far, by why, and of them those that had taken a frame (`stream.renewals`)."""
            return {"without a first frame": stream.renewals(stream.NO_FIRST_FRAME),
                    "without the alpha asked for": stream.renewals(stream.NO_ALPHA),
                    "asked": stream.renewals(stream.ASKED), "with frames": stream.renewals(had_frames=True),
                    "with frames, asked": stream.renewals(stream.ASKED, had_frames=True)}

        made_before, asked_before = made_anew(), asked()
        for name, commands in (("maximised", ("unfullscreen",)), ("a normal window", ("unmaximize",)),
                               ("full screen again", ("maximize", "fullscreen"))):
            seen = stream.count(window) or 0
            for command in commands:
                session.native.ask(command, f"did {command}", 5)
            held, how = frame_after(window, seen, 16.0)
            fact(f"the stream after the window was made {name}", how)
            if held is None:
                verdicts[name] = "no frame"
                continue
            verdicts[name], sizes[name] = judged(held.bgra), tuple(held.bgra.shape[1::-1])
            fact(f"the frame of the window {name}", f"format {stream.source_format()}, {frame_facts(held.bgra)}")
            fact(f"the full-screen rule, {name}", verdicts[name])
        made = {why: n - made_before[why] for why, n in made_anew().items()}
        fact("pipelines made anew in this test", f"{made} ({asked() - asked_before} asked by the test)")
        # (a pipeline the test made anew that took no frame FIRST_FRAME_S long is made anew by the rule - it had none:
        # ci/linux-53 on KWin -; one that had taken frames is never made anew but when asked)
        checks["kept"] = made["with frames"] - made["with frames, asked"]

        # the share ended as the person ends it: the session ends, and none is started again by itself
        source.stop()
        ended_at = time.monotonic()
        while stream.sharing()[0] == stream.SHARING and time.monotonic() < ended_at + 10:
            time.sleep(0.05)
        error = getattr(stream._session, "error", "")
        fact("the share ended", f"state {stream.sharing()[0]!r} after {time.monotonic() - ended_at:.2f} s, the "
                                f"session: {error!r}")
        checks["share ended"] = (stream.live(window), stream.sharing()[0])
        checks["no share asked again"] = stream.latest(window, timeout=0.5) is None
        try:
            desktop.capture_window(window)
            said = "a page read"
        except CaptureError as e:
            said = e.message.code
        checks["stopped state"] = (desktop.viewer_state(window), said)
        fact("the window's state after the share ended", checks["stopped state"])

        name = outputs[0].name
        assert checks["format"], "the frames came in a format without an alpha"
        assert checks["first frame"] == ((1280, 1024), True, True)
        assert checks["page read"][0] == (1280, 1024) and checks["page read"][1][1] > 150, checks["page read"]
        assert checks["frames"] == (True, True)
        assert checks["surface not in the frames"]
        assert checks["turn by the frames"] == (True, True)
        if COMPOSITOR == "kwin" and verdicts.get("maximised") == name and sizes["maximised"] == (1280, 1024):
            # (KWin's window streams are of the window's size, and a maximised window with no panel covers the output:
            # its frames map onto it one to one, so it is read as full screen - rightly)
            verdicts["maximised"] = "not full screen"
        assert verdicts == {"maximised": "not full screen", "a normal window": "not full screen",
                            "full screen again": name}
        assert checks["kept"] == 0, "a pipeline with frames was made anew"
        assert checks["share ended"] == (False, stream.STOPPED) and checks["no share asked again"]
        assert checks["stopped state"] == ("minimised", "viewer.wayland_stopped")
    finally:
        stream.close(wait=True)
        stream.close_share()
        stream._set_state(stream.IDLE)


@live
def test_doctor_s_wayland_lines_and_what_the_window_s_part_lacks_in_this_session(session, no_pixels):
    """What `taslation doctor` says of the session (`capture.wayland_report`) and what the window's part lacks
    before it starts (`capture.wayland_lacks`, `cli.window_part_preflight`'s), read as the program reads them; the
    last share's format where the frames' test kept one (GNOME, KWin: the format with an alpha the program asked
    for)."""
    from taslation import capture
    from taslation.capture.wayland import portal, shell, stream

    lines = capture.wayland_report()
    for line in lines:
        fact("doctor", line)
    lacks = capture.wayland_lacks()
    fact("what the window's part lacks", lacks)
    assert lacks["gstreamer"] == []
    assert lacks["portal"] == (portal.NO_WINDOW_SOURCE if COMPOSITOR == "sway" else "")
    kind = shell.XWAYLAND if COMPOSITOR == "gnome" else shell.LAYER_SHELL
    assert lines[0].startswith(f"see-through surfaces: {kind} (")
    assert any(line.startswith("ScreenCast portal: version ") for line in lines)
    assert any(line.startswith("outputs: ") and "1280x1024 logical" in line for line in lines)
    frames = [line for line in lines if line.startswith("the last share's frames: ")]
    kept = stream.kept_format()
    if COMPOSITOR in ("gnome", "kwin") and not no_pixels:
        assert stream.carries_alpha(kept) and frames == [f"the last share's frames: {kept} - "
                                                         f"{stream.alpha_line(kept)}"], frames
    else:
        assert frames == ["the last share's frames: none yet (no window shared on this computer)"], frames


# ------------------------------------------------------------------ stage 2: a window that does not fill the screen
# (GNOME Shell's Eval, unsafe mode, and a KWin script, both test-only: a window moved as a person drags it)
GNOME_MOVE_JS = """(function (title, x, y) {
const w = global.get_window_actors().map(a => a.meta_window).find(m => (m.get_title() || '').indexOf(title) >= 0);
if (!w) return null;
w.move_frame(true, x, y);
const r = w.get_frame_rect();
return {x: r.x, y: r.y, w: r.width, h: r.height};
})(%s, %d, %d)"""
KWIN_MOVE_JS = """(function () {
  var list = (typeof workspace.windowList === "function") ? workspace.windowList() : workspace.clientList();
  for (var i = 0; i < list.length; i++) {
    var w = list[i];
    if (("" + w.caption).indexOf(%s) >= 0) {
      var g = w.frameGeometry;
      w.frameGeometry = {x: %d, y: %d, width: g.width, height: g.height};
    }
  }
})();
"""
GNOME_PLACE_JS = """(function (title, x, y, w, h) {
const m = global.get_window_actors().map(a => a.meta_window).find(m => (m.get_title() || '').indexOf(title) >= 0);
if (!m) return null;
m.move_resize_frame(true, x, y, w, h);
const r = m.get_frame_rect();
return {x: r.x, y: r.y, w: r.width, h: r.height};
})(%s, %d, %d, %d, %d)"""
GNOME_UNMAXIMIZE_JS = """(function (title) {
const m = global.get_window_actors().map(a => a.meta_window).find(m => (m.get_title() || '').indexOf(title) >= 0);
if (!m) return null;
try { m.unmaximize(3); } catch (e) { m.unmaximize(); }
const r = m.get_frame_rect();
return {x: r.x, y: r.y, w: r.width, h: r.height};
})(%s)"""
FOUND_WAIT_S = 12.0  # (a place found, lost or found again: waited for this long at most)
MOVED_WAIT_S = 3.0  # (a move asked of the compositor seen in its own word: waited for this long at most)
PATCH = (200, 160, 120, 80)  # (x, y, width, height) of a lettered patch in the page's own pixels
XNATIVE_TITLE = "WaylandProbe XNative"  # (the same GTK window as an X11 client under XWayland)
COVER_TITLE = "WaylandProbe Cover"
TWIN_TITLE = "WaylandProbe Twin"  # (a second window showing the viewer's very picture)
# the one-strike-out leg's places on the runner's 1280 x 1024 output (frame rects: x, y, width, height): the viewer and
# its twin side by side, each wholly on the screen; the viewer's places after its moves (the second half over the
# first, where its lettering was)
SIDE_SIZE = (600, 450)
VIEWER_AT, TWIN_AT, VIEWER_BELOW, VIEWER_OVER = (20, 60), (660, 60), (20, 540), (320, 400)
HEAVY = (0.08, 0.08, 0.92, 0.92)  # the lettering's patch over the page: shares of its width and height (71 % of it)


def until(predicate: Any, timeout: float, every: float = 0.05) -> Any:
    end = time.monotonic() + timeout
    while True:
        got = predicate()
        if got or time.monotonic() >= end:
            return got
        time.sleep(every)


def window_of(probe: Any, title: str) -> dict[str, Any] | None:
    """The compositor's word on the window of *title*: its id, its frame rect (x, y, w, h), its buffer rect."""
    return next((w for w in probe.cast_windows() if title in str(w.get("title"))), None)


def frame_rect(win: dict[str, Any]) -> tuple[int, int, int, int]:
    return int(win["x"]), int(win["y"]), int(win["x"]) + int(win["w"]), int(win["y"]) + int(win["h"])


def buffer_rect(win: dict[str, Any]) -> tuple[int, int, int, int]:
    return int(win["bx"]), int(win["by"]), int(win["bx"]) + int(win["bw"]), int(win["by"]) + int(win["bh"])


def near_rect(a: Any, b: Any, within: int = 2) -> bool:
    return a is not None and b is not None and all(abs(int(p) - int(q)) <= within for p, q in zip(a, b))


def box_size(box: Any) -> tuple[int, int]:
    return int(box[2]) - int(box[0]), int(box[3]) - int(box[1])


def inside_rect(a: Any, b: Any, within: int = 0) -> bool:
    """Whether the box *a* lies inside *b*, give or take *within* px."""
    return (int(a[0]) >= int(b[0]) - within and int(a[1]) >= int(b[1]) - within and int(a[2]) <= int(b[2]) + within
            and int(a[3]) <= int(b[3]) + within)


def near_size(a: tuple[int, int], b: tuple[int, int], within: int = 1) -> bool:
    return abs(a[0] - b[0]) <= within and abs(a[1] - b[1]) <= within


def kwin_script(probe: Any, code: str) -> None:
    """A KWin script run once (its scripting interface, as the probe's `kwin_windows` runs one)."""
    import wayland_probe as wp

    script = probe.runtime / f"stage2-{time.monotonic_ns()}.js"
    script.write_text(code, "utf-8")
    plugin = f"stage2{time.monotonic_ns()}"
    try:
        number = probe.bus.call(*wp.KWIN_SCRIPTING, "loadScript", "(ss)", (str(script), plugin), "(i)")[0]
        for path in (f"/Scripting/Script{number}", f"/{number}"):
            try:
                probe.bus.call("org.kde.KWin", path, "org.kde.kwin.Script", "run")
                break
            except Exception:  # noqa: BLE001 - KWin 5's path, then 6's
                continue
        time.sleep(0.5)
    finally:
        try:
            probe.bus.call(*wp.KWIN_SCRIPTING, "unloadScript", "(s)", (plugin,), "(b)")
        except Exception:  # noqa: BLE001
            pass


def move_window(probe: Any, title: str, x: int, y: int) -> Any:
    """The window of *title* moved by the compositor's own interface; GNOME's answer (its frame rect right after)."""
    import json

    if COMPOSITOR == "kwin":
        kwin_script(probe, KWIN_MOVE_JS % (json.dumps(title), x, y))
        return None
    return probe.shell_eval(GNOME_MOVE_JS % (json.dumps(title), x, y))


def place_window(probe: Any, title: str, x: int, y: int, width: int, height: int) -> Any:
    """(GNOME) The window of *title* given its frame rect by the compositor; its answer (the frame rect right after)."""
    import json

    return probe.shell_eval(GNOME_PLACE_JS % (json.dumps(title), x, y, width, height))


def moved_from(probe: Any, title: str, where: tuple[int, int], timeout: float = MOVED_WAIT_S) -> Any:
    """The compositor's word on the window of *title* once its frame's corner is no longer at *where* (None: not
    moved within *timeout*)."""
    def moved() -> Any:
        win = window_of(probe, title)
        return win if win is not None and (int(win["x"]), int(win["y"])) != tuple(where) else None
    return until(moved, timeout, every=0.1)


def not_maximised(probe: Any, child: Any, title: str) -> tuple[dict[str, Any], str]:
    """The compositor's word on the window of *title* once it is not maximised (GNOME's `max`, its maximised
    directions; a word without it is taken as not maximised), and how it came so: as it was, by the client's own
    request ("unmaximize"), else by the compositor's interface (GNOME's Eval); "still maximised" where neither did."""
    import json

    def normal() -> Any:
        win = window_of(probe, title)
        return win if win is not None and not win.get("max") else None

    got = normal()
    if got is not None:
        return got, "as it was"
    child.ask("unmaximize", "did unmaximize", 5)
    got = until(normal, MOVED_WAIT_S, every=0.1)
    if got is not None:
        return got, "the client's own request"
    if COMPOSITOR == "gnome":
        probe.shell_eval(GNOME_UNMAXIMIZE_JS % json.dumps(title))
        got = until(normal, MOVED_WAIT_S, every=0.1)
        if got is not None:
            return got, "the compositor's interface"
    return window_of(probe, title) or {}, "still maximised"


def matches_since(tracker: Any, since: float) -> list[dict[str, Any]]:
    """The tracker's matches made from *since* on (of the 16 it keeps), each with its moment in seconds after it."""
    keys = ("found", "why", "share", "edge_share", "second", "lead", "compared", "edges", "ms", "at")
    return [{"t": round(float(m["t"]) - since, 2), **{k: m.get(k) for k in keys}}
            for m in list(tracker.matches) if float(m.get("t", -1.0)) >= since]


def states_said(child: Any, since: float) -> list[Any]:
    """What a probe's window said of its state and the commands it did, in order: (its state's flags - GDK's: 4
    maximised -, seconds after *since*) for each "state N T" line, the command for each "did ..." line."""
    out: list[Any] = []
    for line in child.lines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == "state":
            try:
                out.append((int(parts[1]), round(float(parts[2]) - since, 2)))
            except ValueError:
                out.append(line)
        elif line.startswith("did "):
            out.append(line[4:])
    return out


def silent_screen(window: int) -> dict[str, Any]:
    """(a compositor whose screen's stream has sent no frame) The screen given up (`screen.silent`, waited for up to
    the rest of SILENT_S and a second) and what the person is told then: the line for the viewer not placed, and what
    a capture of the shared window says."""
    from taslation.capture.windowinfo import CaptureError
    from taslation.capture.wayland import desktop, screen

    silent = until(screen.silent, screen.SILENT_S + 1.0)
    try:
        desktop.capture_window(window)
        read = "a page read"
    except CaptureError as e:
        read = e.message.code
    return {"silent": bool(silent), "line": desktop.unplaced_message().code, "capture": read,
            "viewer state": desktop.viewer_state(window), "facts": screen.facts()}


def monitor_of(probe: Any) -> tuple[str, Any]:
    """The output's stream as the compositor's own interface names it: KWin's first output; Mutter's monitor by its
    connector (DisplayConfig), else the output's area."""
    import wayland_probe as wp

    if COMPOSITOR == "kwin":
        return "monitor", None
    try:
        state = probe.bus.call(*wp.DISPLAY_CONFIG, "GetCurrentState", timeout=10)
        return "monitor", str(state[1][0][0][0])
    except Exception:  # noqa: BLE001 - the area of the output stands in
        return "area", (0, 0, 1280, 1024)


class CompositorWindowAndScreen(CompositorWindowSource):
    """TEST-ONLY: the window's stream and its output's stream in one session of the compositor's own interface, in
    place of the portal's dialog where the person chooses the window and the screen it is on: `portal.Shared` with its
    `screen`, as the portal's answer with both kinds gives it (`portal.ScreenCast.start`)."""

    def __init__(self, probe: Any, title: str) -> None:
        super().__init__(probe)
        self.title = title
        self.streams: list[dict[str, Any]] = []

    def start(self, stop: Any = None) -> Any:
        from taslation.capture.wayland import portal

        if self.shared is not None and not self.stopped:
            return self.shared
        self.stopped = False
        win = window_of(self.probe, self.title)
        if not win:
            raise portal.Refused(portal.FAILED, f"{self.title!r} is not among the compositor's windows")
        self.session, self.streams = self.probe.cast_session([("window", win["id"]), monitor_of(self.probe)])
        node = self.streams[0].get("node") if self.streams else None
        if node is None:
            raise portal.Refused(portal.FAILED, f"no window stream's node within 10 s ({self.streams})")
        monitor = self.streams[1].get("node") if len(self.streams) > 1 else None
        screen = portal.Screen(int(monitor), (1280, 1024), (0, 0)) if monitor is not None else None
        self.shared = portal.Shared(int(node), -1, screen=screen, screens=True)
        return self.shared


def lettered_where(probe: Any, overlay: Any, name: str) -> dict[str, Any]:
    """A lettered patch put where the see-through layer puts the page's lettering (its own `_viewer_boxes`, `_peek` and
    `wgc.crop_box`, the origin `seethrough.SeeThrough._look` takes) and told to the covers as the layer tells them; the
    compositor's screenshot read inside the patch (magenta) and just outside it (the page's own pixel there, from the
    window's frame): the facts, the patch hidden again after."""
    import numpy as np

    from taslation.capture import wgc
    from taslation.capture.wayland import layer, place, stream, wire

    see = layer.SeeThrough()
    client, bounds = see._viewer_boxes(stream.SHARED_WINDOW)
    frame = see._peek(stream.SHARED_WINDOW)
    box = wgc.crop_box(frame.size, bounds, client)
    if box is None:
        return {"error": f"no crop box ({frame.size}, {bounds}, {client})"}
    origin = (bounds[0] + box[0], bounds[1] + box[1])
    width, height = box[2] - box[0], box[3] - box[1]
    px, py, pw, ph = PATCH
    picture = np.zeros((height, width, 4), np.uint8)
    picture[py:py + ph, px:px + pw] = MAGENTA_BGRA
    overlay.place(wire.outputs()[0])
    place.COVERS.put("lettering", origin, picture[:, :, 3])
    shown = overlay.show(picture, origin)
    time.sleep(1.0)
    shot = probe.screenshot(name)
    overlay.hide()
    place.COVERS.drop("lettering")
    out: dict[str, Any] = {"client": client, "bounds": bounds, "box": box, "origin": origin, "shown": shown}
    if shot is None:
        out["error"] = "no screenshot"
        return out
    page = frame.bgra[box[1]:box[3], box[0]:box[2]]
    inside_points = [(px + 4, py + 4), (px + pw - 5, py + ph - 5), (px + pw // 2, py + ph // 2)]
    outside_points = [(px - 4, py + ph // 2), (px + pw + 3, py + ph // 2), (px + pw // 2, py - 4),
                      (px + pw // 2, py + ph + 3)]

    def screen_rgb(p: tuple[int, int]) -> tuple[int, ...]:
        return tuple(int(v) for v in shot[origin[1] + p[1], origin[0] + p[0]][:3])

    def page_rgb(p: tuple[int, int]) -> tuple[int, ...]:
        b, g, r = (int(v) for v in page[p[1], p[0]][:3])
        return r, g, b

    out["magenta inside"] = sum(1 for p in inside_points if (lambda c: c[0] > 200 and c[1] < 60 and c[2] > 200)(
        screen_rgb(p)))
    out["page outside"] = sum(1 for p in outside_points
                              if max(abs(a - b) for a, b in zip(screen_rgb(p), page_rgb(p))) <= 24)
    out["points"] = (len(inside_points), len(outside_points))
    return out


@live
@pytest.mark.skipif(COMPOSITOR not in ("gnome", "kwin"),
                    reason="a window's stream and its screen's without the portal: the compositor's own interface, "
                           "GNOME's and KWin's (sway's portal shares whole screens only)")
def test_stage_2_a_window_not_filling_the_screen_found_on_it_lettered_there_and_followed(session, no_pixels,
                                                                                         monkeypatch):
    """Stage 2 (docs/DEVELOPMENT.md, "Other operating systems", item 6) in the compositor's session: the native window
    a normal window, its stream and its screen's shared together (`CompositorWindowAndScreen`, test-only), its place
    found on the screen (`screen.tracker`) against the compositor's frame rect, the page read there, a lettered patch
    put where the layer puts it read on the compositor's screenshot, the place kept while the patch is on show (the
    covers); moved: hidden, then found at its new place; maximised; partly covered by another window: hidden;
    uncovered: back; full screen: found as the whole output, and with the screen's stream ended stage 1's rule. Facts
    first, the checks at the end; the measured numbers printed: each match's time, share equal, lead and pixels, the
    checks' count and times."""
    from taslation.capture.windowinfo import CaptureError
    from taslation.capture.wayland import desktop, place, screen, shell, stream, wire

    if no_pixels:
        pytest.skip(f"no pixels of the compositor's: {no_pixels}")
    import wayland_probe as wp

    native = session.native
    window = stream.SHARED_WINDOW
    output = wire.outputs()[0]
    checks: dict[str, Any] = {}
    seen: list[tuple[float, str, str]] = []  # (moment, the tracker's state, the window's state) at each change told

    def told() -> None:
        tracker = screen.tracker()
        seen.append((time.monotonic(), tracker.state() if tracker is not None else "none",
                     desktop.viewer_state(window)))

    def found_at(rect: Any = None, other_than: Any = None) -> Any:
        """The place once found (at *rect* within 2 px, or anywhere but *other_than*), FOUND_WAIT_S at most."""
        def ready() -> Any:
            tracker = screen.tracker()
            got = tracker.place() if tracker is not None else None
            if got is None or (rect is not None and not near_rect(got.rect, rect)) or \
                    (other_than is not None and near_rect(got.rect, other_than, 0)):
                return None
            return got
        return until(ready, FOUND_WAIT_S)

    for command in ("unfullscreen", "unmaximize"):
        native.ask(command, f"did {command}", 5)
    native.ask("pattern", "did pattern", 5)
    time.sleep(1.5)
    source = CompositorWindowAndScreen(session, wp.NATIVE_TITLE)
    monkeypatch.setattr(stream, "SOURCE", lambda: source)
    screen.add_listener(told)
    overlay = shell.overlay_class(shell.overlay_kind())("TASlation see-through")
    cover = None
    try:
        first = stream.latest(window, timeout=20.0)
        assert first is not None, f"no frame ({stream.sharing()}, {getattr(stream._session, 'error', '')})"
        fact("stage 2 the streams", f"{[{k: s.get(k) for k in ('kind', 'node')} for s in source.streams]}; the "
                                    f"window's frames {stream.source_format()} {first.size}")
        began = time.monotonic()
        tracker = until(screen.tracker, FOUND_WAIT_S)
        if tracker is None:
            facts = screen.facts()
            if COMPOSITOR == "kwin":  # (what the person sees there: the screen given up, the line that says so)
                unseen = silent_screen(window)
                fact("stage 2 a screen whose stream sends no frame, after "
                     f"{time.monotonic() - began:.1f} s: given up / the line / a capture says / the window's state",
                     f"{unseen['silent']} / {unseen['line']} / {unseen['capture']} / {unseen['viewer state']!r}; "
                     f"{unseen['facts']}")
                assert unseen["silent"] and unseen["capture"] == "viewer.wayland_screen_unseen" and \
                    unseen["viewer state"] == "minimised", unseen
                pytest.skip(f"the screen's stream sent no frame within {FOUND_WAIT_S:g} s ({facts}): KWin's headless "
                            "output on the runner sends its output's stream none (the Wayland probe)")
            assert tracker is not None, f"the screen's stream sent no frame: {facts}"

        # a normal window: found where the compositor has it, the page read there, the lettering put there
        win = window_of(session, wp.NATIVE_TITLE)
        normal = found_at()
        fact("stage 2 a normal window, the compositor's frame rect / buffer rect / the place found",
             f"{frame_rect(win)} / {buffer_rect(win)} / {normal.rect if normal else None}; the match "
             f"{tracker.last.facts() if tracker.last else None}")
        assert normal is not None, f"the normal window not found: {tracker.facts()}; {tracker.matches}"
        checks["normal"] = near_rect(normal.rect, frame_rect(win))
        try:
            page = desktop.capture_window(window)
            checks["page"] = (page.size, (normal.rect[2] - normal.rect[0], normal.rect[3] - normal.rect[1]))
        except CaptureError as e:
            checks["page"] = e.message.code
        fact("stage 2 the page read / the window's rect, the desktop's answers",
             f"{checks['page']}; window_rect {desktop.window_rect(window)}, client "
             f"{desktop.client_rect_on_screen(window)}"
             f", full screen {desktop.is_fullscreen(window)}, state {desktop.viewer_state(window)!r}")
        failed = tracker.checks["failed"]
        lettered = lettered_where(session, overlay, "stage2-lettered")
        fact("stage 2 the lettered patch where the layer puts it", lettered)
        checks["lettered"] = (lettered.get("magenta inside"), lettered.get("page outside"))
        checks["kept under the lettering"] = (tracker.state(), tracker.checks["failed"] - failed)
        fact("stage 2 the place while the patch was on show (told to the covers)", checks["kept under the lettering"])

        # moved as a person drags it: hidden at once, found again at its new place
        old = normal.rect if normal else None
        seen.clear()
        moved_at = time.monotonic()
        move_window(session, wp.NATIVE_TITLE, int(win["x"]) + 150, int(win["y"]) + 60)
        moved = found_at(other_than=old)
        came = time.monotonic() - moved_at
        win_moved = window_of(session, wp.NATIVE_TITLE)
        fact("stage 2 moved: the compositor's frame rect / the place found / after / the states told",
             f"{frame_rect(win_moved)} / {moved.rect if moved else None} / {came:.2f} s / "
             f"{[(round(t - moved_at, 3), s, v) for t, s, v in seen]}")
        checks["moved"] = (near_rect(moved.rect if moved else None, frame_rect(win_moved)),
                           any(v != "" for _t, _s, v in seen))

        # maximised: of another size, found again
        seen.clear()
        native.ask("maximize", "did maximize", 5)
        time.sleep(1.0)
        win_max = window_of(session, wp.NATIVE_TITLE)
        maximised = found_at(rect=frame_rect(win_max))
        fact("stage 2 maximised: the compositor's frame rect / the place found / the states told",
             f"{frame_rect(win_max)} / {maximised.rect if maximised else None} / {[(s, v) for _t, s, v in seen]}")
        checks["maximised"] = maximised is not None

        # covered in part by another window: hidden; uncovered: back
        cover = session.child("cover", "child-native", dict(session.wayland_env(), WAYLANDPROBE_TITLE=COVER_TITLE))
        assert cover.wait_line("ready", 30), f"no cover window: {cover.tail()}"
        cover.ask("unmaximize", "did unmaximize", 5)
        time.sleep(2.0)
        covered = (tracker.state(), tracker.why(), desktop.viewer_state(window))
        fact("stage 2 covered in part by another window (the compositor's rect of it): the place, why, the state",
             f"{frame_rect(window_of(session, COVER_TITLE) or {'x': 0, 'y': 0, 'w': 0, 'h': 0})}: {covered}")
        checks["covered"] = covered[0] != place.FOUND and covered[2] != ""
        try:
            desktop.capture_window(window)
            checks["covered read"] = "a page read"
        except CaptureError as e:
            checks["covered read"] = e.message.code
        uncovered_at = time.monotonic()
        cover.stop()
        session.children.pop("cover", None)
        cover = None
        back = found_at(rect=frame_rect(win_max))
        fact("stage 2 uncovered: the place found / after", f"{back.rect if back else None} / "
                                                           f"{time.monotonic() - uncovered_at:.2f} s")
        checks["uncovered"] = back is not None

        # full screen: the whole output, found on the screen; with the screen's stream ended, stage 1's rule
        native.ask("fullscreen", "did fullscreen", 5)
        whole = found_at(rect=output.box)
        frame = stream.peek(window)
        where = desktop.placement(frame)
        checks["full screen"] = (whole is not None, where.rect if where else None, desktop.is_fullscreen(window))
        screen.end()
        time.sleep(0.5)
        frame = stream.peek(window)
        where = desktop.placement(frame)
        checks["full screen, no screen"] = (where.rect if where else None, where.found if where else None)
        fact("stage 2 full screen: found / the placement / full screen; the screen's stream ended: the placement",
             f"{checks['full screen']}; {checks['full screen, no screen']}")

        for i, match in enumerate(tracker.matches):
            fact(f"stage 2 match {i + 1}", match)
        fact("stage 2 the checks of the screen's frames", tracker.facts()["checks"])
        fact("stage 2 the place's states", [(round(t - tracker.transitions[0][0], 2), s)
                                            for t, s in tracker.transitions])

        assert checks["normal"], "the normal window's place is not the compositor's frame rect"
        assert checks["page"][0] == checks["page"][1], checks["page"]
        assert checks["lettered"] == (3, 4), lettered
        assert checks["kept under the lettering"] == (place.FOUND, 0)
        assert checks["moved"] == (True, True), "moved: not hidden, or not found at the new place"
        assert checks["maximised"]
        assert checks["covered"] and checks["covered read"] == "viewer.wayland_not_found", (covered,
                                                                                             checks["covered read"])
        assert checks["uncovered"]
        assert checks["full screen"] == (True, output.box, True)
        assert checks["full screen, no screen"] == (output.box, False)
    finally:
        screen.remove_listener(told)
        if cover is not None:
            cover.stop()
            session.children.pop("cover", None)
        overlay.close()
        screen.end()
        stream.close(wait=True)
        stream.close_share()
        stream._set_state(stream.IDLE)
        native.ask("plain", "did plain", 5)


@live
@pytest.mark.skipif(COMPOSITOR not in ("gnome", "kwin"),
                    reason="an X11 client's window stream without the portal: the compositor's own interface, GNOME's "
                           "and KWin's")
def test_stage_2_a_viewer_under_xwayland_in_a_wayland_session(session, no_pixels, monkeypatch):
    """A viewer that is an X11 client under XWayland in a Wayland session (the same GTK window with GDK_BACKEND=x11):
    what the program's window list holds (the shared window alone - X11's desktop is not asked of the viewer in a
    Wayland session), and the viewer shared as a window with its screen as a native one is (its window stream by the
    compositor's own interface, test-only): a normal window found, lettered where the layer puts it, moved once and
    found again by the same offset the compositor moved it - or, where the compositor's frame after the move was drawn
    cut by its edge (ci/linux-63 and -65), that frame held and the stream made anew (`stream._Session._cut`), and the
    place found that of the frame in use: by the shift where it is whole, else its drawn part where the screen shows
    it."""
    from taslation import capture
    from taslation.capture.wayland import desktop, screen, shell, stream
    from taslation.capture.x11 import desktop as x11desktop

    if no_pixels:
        pytest.skip(f"no pixels of the compositor's: {no_pixels}")
    if not session.display:
        pytest.skip("no XWayland in this session")
    window = stream.SHARED_WINDOW
    for command in ("unfullscreen", "unmaximize"):  # (the native window a normal one behind the X11 viewer)
        session.native.ask(command, f"did {command}", 5)
    # (a normal window from its start: on ci/linux-56 and -58 the X11 window asked to be maximised at its start - the
    # probe's window does so unless told otherwise - was normal in the compositor's word after its "unmaximize", and
    # maximised again by the move; WAYLANDPROBE_START asks for no maximising at all)
    started = time.monotonic()
    viewer = session.child("xnative", "child-native", dict(session.x_env(), GDK_BACKEND="x11",
                                                           WAYLANDPROBE_TITLE=XNATIVE_TITLE,
                                                           WAYLANDPROBE_START="normal"))
    overlay = shell.overlay_class(shell.overlay_kind())("TASlation see-through")
    source = CompositorWindowAndScreen(session, XNATIVE_TITLE)
    monkeypatch.setattr(stream, "SOURCE", lambda: source)
    checks: dict[str, Any] = {}
    try:
        assert viewer.wait_line("ready", 30), f"no X11 window: {viewer.tail()}"
        viewer.ask("pattern", "did pattern", 5)
        time.sleep(1.5)
        win = window_of(session, XNATIVE_TITLE)
        fact("XWayland viewer: the compositor's word", win)
        listed = [w.title for w in desktop.list_windows()]
        try:
            x11_listed = [w.title for w in x11desktop.list_windows()]
        except Exception as e:  # noqa: BLE001 - what X11's desktop would see, said
            x11_listed = [f"{type(e).__name__}: {e}"]
        fact("XWayland viewer: the program's window list in this session (its desktop service) / X11's desktop "
             "asked directly", f"{capture.SERVICES['desktop']}: {listed} / {x11_listed}")
        checks["listed"] = (capture.SERVICES["desktop"], XNATIVE_TITLE in " ".join(listed))
        first = stream.latest(window, timeout=20.0)
        assert first is not None, f"no frame ({stream.sharing()}, {getattr(stream._session, 'error', '')})"
        tracker = until(screen.tracker, FOUND_WAIT_S)
        if tracker is None:
            unseen = silent_screen(window)
            fact("XWayland viewer: a screen whose stream sends no frame: given up / the line / a capture says",
                 f"{unseen['silent']} / {unseen['line']} / {unseen['capture']}")
            assert unseen["silent"] and unseen["capture"] == "viewer.wayland_screen_unseen", unseen
            pytest.skip(f"the screen's stream sent no frame within {FOUND_WAIT_S:g} s ({screen.facts()})")
        found = until(tracker.place, FOUND_WAIT_S)
        fact("XWayland viewer: the frames / the compositor's frame rect, buffer rect / the place found / the match",
             f"{stream.source_format()} {first.size} / {frame_rect(win)}, {buffer_rect(win)} / "
             f"{found.rect if found else None} / {tracker.last.facts() if tracker.last else None}")
        assert found is not None, f"the X11 viewer not found: {tracker.facts()}; {tracker.matches}"
        fr = frame_rect(win)
        checks["found"] = fr[0] - 2 <= found.rect[0] and fr[1] - 2 <= found.rect[1] and \
            found.rect[2] <= fr[2] + 2 and found.rect[3] <= fr[3] + 2
        lettered = lettered_where(session, overlay, "stage2-xwayland-lettered")
        fact("XWayland viewer: the lettered patch where the layer puts it", lettered)
        checks["lettered"] = (lettered.get("magenta inside"), lettered.get("page outside"))
        # moved: by the compositor's interface, else by the X11 client's own request (ci/linux-56 and -58: the window
        # was maximised then - GNOME's answer to the move its whole work area -, so neither moved it); not maximised
        # first, its states said and the compositor's word before the move printed; found again where the
        # compositor's word has it
        unmax, unmax_way = not_maximised(session, viewer, XNATIVE_TITLE)
        fact("XWayland viewer before the move: the compositor's word / not maximised by / the window's states and "
             "commands (GDK's flags, 4 maximised; seconds after its start)",
             f"{unmax} / {unmax_way} / {states_said(viewer, started)}")
        assert unmax_way != "still maximised", f"the X11 window stays maximised: {unmax}"
        win = unmax
        found = until(lambda: (lambda p: p if p is not None and near_rect(p.rect, frame_rect(unmax), 2) else None)(
            tracker.place()), FOUND_WAIT_S) or found
        old, old_crop, corner = found.rect, found.crop, (int(win["x"]), int(win["y"]))
        target = (corner[0] + 120, corner[1] + 50)
        marks = len(tracker.transitions)
        cuts = (stream.renewals(stream.CUT), getattr(stream._session, "cuts", 0))
        moved_at = time.monotonic()
        answer = move_window(session, XNATIVE_TITLE, *target)
        win_moved, way = moved_from(session, XNATIVE_TITLE, corner), "the compositor's interface"
        if win_moved is None:
            viewer.ask(f"move {target[0]} {target[1]}", "did move", 5)
            win_moved, way = moved_from(session, XNATIVE_TITLE, corner), "the X11 client's own request"
        after = win_moved or window_of(session, XNATIVE_TITLE) or {}
        fact("XWayland viewer move: the compositor's answer / moved by / the compositor's word after / the window's "
             "states and commands", f"{answer} / {way if win_moved else 'neither'} / {after} / "
                                    f"{states_said(viewer, started)}")
        assert win_moved is not None, f"the X11 window was not moved: {after}"
        assert not win_moved.get("max") and (int(win_moved["w"]), int(win_moved["h"])) == (int(win["w"]),
                                                                                             int(win["h"])), \
            f"the X11 window moved is not the window of before: {win} -> {win_moved}"
        shift = (int(win_moved["x"]) - corner[0], int(win_moved["y"]) - corner[1])
        expected = (old[0] + shift[0], old[1] + shift[1], old[2] + shift[0], old[3] + shift[1])
        moved = until(lambda: (lambda p: p if p is not None and near_rect(p.rect, expected, 1) else None)(
            tracker.place()), FOUND_WAIT_S)
        # (ci/linux-63 and -65: the window frame that came just after the move had a drawn part of 794 x 699 of the
        # window's 900 x 737, at the frame's top left where it had been at (14, 12), and the still window sent no
        # other in 12 s - found for that part alone at (226, 120, 1020, 819), its share and lead 1.0; ci/linux-59, -60
        # and -64 had their first frame after the move whole. Such a frame is held and the stream made anew now)
        now = tracker.place()
        held = (stream.renewals(stream.CUT) - cuts[0], getattr(stream._session, "cuts", 0) - cuts[1])
        fact("XWayland viewer moved: the compositor's shift / frame rect after / the place before / the place found "
             "after / after / the states / the drawn part in the window frame before, after (its size) / the frames "
             "held as cut by the frame's edge, the pipelines made anew for them",
             f"{shift} / {frame_rect(win_moved)} / {old} / {moved.rect if moved else tracker.facts()} / "
             f"{time.monotonic() - moved_at:.2f} s / "
             f"{[(round(t - moved_at, 3), s) for t, s in list(tracker.transitions)[marks:]]} / "
             f"{old_crop}, {now.crop if now else None} ({now.frame_size if now else None}) / {held[1]}, {held[0]}")
        whole = now is not None and box_size(now.crop) == box_size(old_crop)
        # (what the program must do: the place by the shift with the window frame in use whole; with one cut again -
        # the new pipeline's first frame, handed on whatever it is -, the cut held first and the place that frame's
        # drawn part where the screen shows it, inside the window's moved place and of the drawn part's size)
        part_found = now is not None and inside_rect(now.rect, expected, 1) and \
            near_size(box_size(now.rect), box_size(now.crop), 1)
        held_and_found = held[0] >= 1 and part_found
        checks["moved"] = shift != (0, 0) and (moved is not None if whole or now is None else held_and_found)
        assert checks["listed"][1] is False, "the X11 viewer is listed by itself in a Wayland session"
        assert checks["found"], "the X11 viewer's place is not inside its frame rect"
        assert checks["lettered"] == (3, 4), lettered
        assert checks["moved"], "moved: not found again by the compositor's shift"
    finally:
        overlay.close()
        screen.end()
        stream.close(wait=True)
        stream.close_share()
        stream._set_state(stream.IDLE)
        viewer.stop()
        session.children.pop("xnative", None)


@live
@pytest.mark.skipif(COMPOSITOR != "gnome", reason="windows placed side by side by the compositor's own interface and a "
                                                  "screen's stream that sends frames: GNOME's (KWin's output on the "
                                                  "runner sends its screen's stream none)")
def test_stage_2_one_strike_out_on_the_compositor_a_twin_beside_the_viewer_and_lettering_while_it_moves(
        session, no_pixels, monkeypatch):
    """The two cases that decide stage 2's one-strike-out rule (docs/DEVELOPMENT.md, "Other operating systems", item
    6) on a real compositor, the native window and its screen shared together (`CompositorWindowAndScreen`):

    * (a) a second window showing the viewer's very picture beside it (TWIN_TITLE, the same GTK window and pattern at
      the same size, only its title other): the viewer's place looked for again - the viewer moved - is "not alone",
      never found at the twin, no capture, the lettering hidden; the twin gone, found where the viewer is;
    * (b) the viewer with lettering over most of its page (HEAVY), put and told to the covers as the layer does at
      each look (`look`: shown at the place's origin where the viewer is placed, hidden where it is not), while it is
      moved half over its last place: kept while still under it with no failed check, lost when moved, found at its new
      place within FOUND_WAIT_S with the lettering on it again and kept there, never found anywhere else.

    Facts first (the states told, the matches, the checks' counts), the checks at the end."""
    import numpy as np

    from taslation.capture import wgc
    from taslation.capture.windowinfo import CaptureError
    from taslation.capture.wayland import desktop, layer, place, screen, shell, stream, wire

    if no_pixels:
        pytest.skip(f"no pixels of the compositor's: {no_pixels}")
    import wayland_probe as wp

    native = session.native
    window = stream.SHARED_WINDOW
    checks: dict[str, Any] = {}
    seen: list[tuple[float, str, str, Any]] = []  # (moment, state, why, the place's rect) at each change told

    def told() -> None:
        tracker = screen.tracker()
        got = tracker.place() if tracker is not None else None
        seen.append((time.monotonic(), tracker.state() if tracker is not None else "none",
                     tracker.why() if tracker is not None else "", got.rect if got is not None else None))

    def found_near(rect: Any, also: Any = None) -> Any:
        """The place once found at *rect* within 2 px (and *also* true), FOUND_WAIT_S at most; `look` meanwhile."""
        def ready() -> Any:
            look()
            tracker = screen.tracker()
            got = tracker.place() if tracker is not None else None
            return got if got is not None and near_rect(got.rect, rect) and (also is None or also()) else None
        return until(ready, FOUND_WAIT_S)

    def hold(seconds: float) -> None:
        until(lambda: look() or False, seconds)

    for command in ("unfullscreen", "unmaximize"):
        native.ask(command, f"did {command}", 5)
    native.ask("pattern", "did pattern", 5)
    place_window(session, wp.NATIVE_TITLE, *VIEWER_AT, *SIDE_SIZE)
    time.sleep(1.0)
    source = CompositorWindowAndScreen(session, wp.NATIVE_TITLE)
    monkeypatch.setattr(stream, "SOURCE", lambda: source)
    overlay = shell.overlay_class(shell.overlay_kind())("TASlation see-through")
    overlay.place(wire.outputs()[0])
    see = layer.SeeThrough()
    shown: dict[str, Any] = {"at": None, "shows": 0, "hides": 0, "on": False}

    def look() -> None:
        """The layer's look as `SeeThrough` makes it, while the lettering is on (`shown["on"]`): over the page where
        the viewer is placed, hidden where it is not; its picture told to the covers as it is shown, moved, hidden."""
        try:
            boxes = see._viewer_boxes(window) if shown["on"] and desktop.viewer_state(window) == "" else None
        except CaptureError:  # (no place: as the layer, nothing on show)
            boxes = None
        frame = see._peek(window) if boxes is not None else None
        box = wgc.crop_box(frame.size, boxes[1], boxes[0]) if frame is not None else None
        if box is None:
            if shown["at"] is not None:
                overlay.hide()
                place.COVERS.drop("lettering")
                shown["at"], shown["hides"] = None, shown["hides"] + 1
            return
        origin = (boxes[1][0] + box[0], boxes[1][1] + box[1])
        if origin != shown["at"]:
            width, height = box[2] - box[0], box[3] - box[1]
            picture = np.zeros((height, width, 4), np.uint8)
            picture[int(HEAVY[1] * height):int(HEAVY[3] * height),
                    int(HEAVY[0] * width):int(HEAVY[2] * width)] = MAGENTA_BGRA
            place.COVERS.put("lettering", origin, picture[:, :, 3])
            overlay.show(picture, origin)
            shown["at"], shown["shows"], shown["size"] = origin, shown["shows"] + 1, (width, height)

    twin = None
    screen.add_listener(told)
    try:
        first = stream.latest(window, timeout=20.0)
        assert first is not None, f"no frame ({stream.sharing()}, {getattr(stream._session, 'error', '')})"
        tracker = until(screen.tracker, FOUND_WAIT_S)
        assert tracker is not None, f"the screen's stream sent no frame: {screen.facts()}"
        win = window_of(session, wp.NATIVE_TITLE)
        alone = found_near(frame_rect(win))
        fact("one strike: the viewer alone, the compositor's frame rect / the place found / the match",
             f"{frame_rect(win)} / {alone.rect if alone else None} / {tracker.last.facts() if tracker.last else None}")
        assert alone is not None, f"the viewer alone not found: {tracker.facts()}; {tracker.matches}"

        # (a) the twin beside it; the viewer moved: looked for again with its very picture twice on the screen. The
        # twin comes a normal window, plain, is placed beside the viewer and only then shows the viewer's picture
        # (ci/linux-58: it came maximised and plain over the viewer, and the four matches "unlike" of share 0.07 to
        # 0.08 printed with the twin's were made then, the viewer nowhere on the screen - the matches carry their
        # moments since); everything told from its start
        seen.clear()
        twin_started = time.monotonic()
        viewer_rect = frame_rect(win)
        twin = session.child("twin", "child-native", dict(session.wayland_env(), WAYLANDPROBE_TITLE=TWIN_TITLE,
                                                          WAYLANDPROBE_START="normal"))
        assert twin.wait_line("ready", 30), f"no twin window: {twin.tail()}"
        place_window(session, TWIN_TITLE, *TWIN_AT, *SIDE_SIZE)
        placed_twin = until(lambda: (lambda w: w if w is not None and (int(w["x"]), int(w["y"])) == TWIN_AT else None)(
            window_of(session, TWIN_TITLE)), MOVED_WAIT_S, every=0.1)
        twin.ask("pattern", "did pattern", 5)
        time.sleep(1.5)
        twin_rect = frame_rect(window_of(session, TWIN_TITLE) or {"x": 0, "y": 0, "w": 0, "h": 0})
        twin_at = time.monotonic()
        corner = (int(win["x"]), int(win["y"]))
        move_window(session, wp.NATIVE_TITLE, *VIEWER_BELOW)
        below = moved_from(session, wp.NATIVE_TITLE, corner)
        assert below is not None, f"the viewer was not moved: {window_of(session, wp.NATIVE_TITLE)}"
        time.sleep(4.0)  # (the place looked for again, its misses tried again with a growing gap)
        twice = (tracker.state(), tracker.why(), desktop.viewer_state(window))
        try:
            desktop.capture_window(window)
            twice_read = "a page read"
        except CaptureError as e:
            twice_read = e.message.code
        # a strike: found anywhere but where the viewer is at that moment (before its move at its first place, after
        # it nowhere while the twin is there)
        strikes = [r for t, s, _w, r in seen if s == place.FOUND and r is not None
                   and (t >= twin_at or not near_rect(r, viewer_rect))]
        found_while = [r for t, s, _w, r in seen if s == place.FOUND and t >= twin_at]
        fact("one strike (a) the twin beside the viewer: the twin's frame rect (placed: whether in the compositor's "
             "word) / the viewer's after its move / the state, why, the window's state / a capture says / found "
             "anywhere but at the viewer / found after the move",
             f"{twin_rect} ({placed_twin is not None}) / {frame_rect(below)} / {twice} / {twice_read} / {strikes} / "
             f"{found_while}")
        fact("one strike (a) the matches since the twin came (s after it came; the viewer moved at "
             f"{twin_at - twin_started:.2f} s)", matches_since(tracker, twin_started))
        fact("one strike (a) the states told (s after the twin came)",
             [(round(t - twin_started, 2), s, w) for t, s, w, _r in seen])
        checks["twin"] = (twice[0] != place.FOUND, twice[1], twice[2], twice_read, strikes, found_while)
        twin.stop()
        session.children.pop("twin", None)
        twin = None
        gone_at = time.monotonic()
        back = found_near(frame_rect(below))
        fact("one strike (a) the twin gone: the place found / after", f"{back.rect if back else None} / "
                                                                       f"{time.monotonic() - gone_at:.2f} s")
        checks["twin gone"] = back is not None

        # (b) the lettering over most of the page, kept while still; moved half over its last place (ci/linux-58: the
        # check of the first screen's frame with the lettering failed - its points chosen before the lettering, at
        # the still page's last frame - and the matches were "unlike", the window's place left out where less than
        # half of it could be compared: both are the program's own rules no more, `place`)
        seen.clear()
        heavy_at = time.monotonic()
        shown["on"] = True
        before_checks = dict(tracker.checks)
        hold(2.0)
        still = (tracker.state(), tracker.checks["failed"] - before_checks["failed"],
                 tracker.checks["count"] - before_checks["count"], shown["at"], shown.get("size"))
        fact("one strike (b) the lettering over the page (shares of it), the viewer still: the state / failed checks "
             "/ checks / the lettering's origin, size", f"{HEAVY}: {still}")
        fact("one strike (b) still: the checks (waited: failed while the covers changed; unjudged: too few points "
             "left; fewest: the fewest points a check compared) / the states told (s after the lettering came) / the "
             "matches", f"{tracker.facts()['checks']} / {[(round(t - heavy_at, 3), s, w) for t, s, w, _r in seen]} / "
                        f"{matches_since(tracker, heavy_at)}")
        checks["heavy still"] = (still[0], still[1], still[3] is not None)
        old_rect, corner = frame_rect(below), (int(below["x"]), int(below["y"]))
        seen.clear()
        marks, shows = len(tracker.transitions), shown["shows"]
        moved_at = time.monotonic()
        move_window(session, wp.NATIVE_TITLE, *VIEWER_OVER)
        over = moved_from(session, wp.NATIVE_TITLE, corner)
        assert over is not None, f"the viewer was not moved: {window_of(session, wp.NATIVE_TITLE)}"
        new_rect = frame_rect(over)
        again = found_near(new_rect, also=lambda: shown["at"] is not None and shown["shows"] > shows)
        came = time.monotonic() - moved_at
        failed, counted = tracker.checks["failed"], tracker.checks["count"]
        hold(2.0)
        kept = (tracker.state(), tracker.checks["failed"] - failed, tracker.checks["count"] - counted)
        shot = session.screenshot("stage2-heavy-moved")
        magenta = None
        if shot is not None and shown["at"] is not None and shown.get("size"):
            (ox, oy), (pw, ph) = shown["at"], shown["size"]
            middle = shot[oy + ph // 2, ox + pw // 2][:3]
            magenta = bool(middle[0] > 200 and middle[1] < 60 and middle[2] > 200)
        wrong = [r for _t, s, _w, r in seen if s == place.FOUND and r is not None
                 and not (near_rect(r, old_rect) or near_rect(r, new_rect))]
        fact("one strike (b) moved with the lettering on: from / to the compositor's frame rect / the place found / "
             "after / then: the state, failed checks, checks / the lettering's origin, shown, hidden / magenta in "
             "its middle on the screen / found elsewhere",
             f"{old_rect} / {new_rect} / {again.rect if again else None} / {came:.2f} s / {kept} / {shown['at']}, "
             f"{shown['shows']}, {shown['hides']} / {magenta} / {wrong}")
        fact("one strike (b) the states told", [(round(t - moved_at, 3), s, w) for t, s, w, _r in seen])
        fact("one strike (b) the place's states", [(round(t - moved_at, 3), s)
                                                   for t, s in list(tracker.transitions)[marks:]])
        fact("one strike (b) the matches since the move (s after it)", matches_since(tracker, moved_at))
        fact("one strike the checks of the screen's frames", tracker.facts()["checks"])
        checks["heavy moved"] = (again is not None, kept[:2], magenta, wrong)

        assert checks["twin"][:4] == (True, "not alone", "minimised", "viewer.wayland_not_found"), checks["twin"]
        assert checks["twin"][4] == [] and checks["twin"][5] == [], "found with the viewer's picture twice on screen"
        assert checks["twin gone"]
        assert checks["heavy still"] == (place.FOUND, 0, True), still
        assert checks["heavy moved"] == (True, (place.FOUND, 0), True, []), checks["heavy moved"]
    finally:
        screen.remove_listener(told)
        if twin is not None:
            twin.stop()
            session.children.pop("twin", None)
        overlay.close()
        place.COVERS.drop("lettering")
        screen.end()
        stream.close(wait=True)
        stream.close_share()
        stream._set_state(stream.IDLE)
        native.ask("plain", "did plain", 5)
