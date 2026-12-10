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
  pixels, frames while it draws and none while it is still, the see-through surface not in them, the full-screen rule
  (`desktop.full_screen_output`) on the window full screen, maximised and normal - with the facts it is drawn from,
  and those of the stream asked for an alpha of its own -, and the share's end ending the session (STOPPED).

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
    # (two jobs: the runner's compositors, and KWin 6 in a container of Ubuntu 26.04's official image)
    assert sorted(wf["jobs"]) == ["core", "kwin6"]
    assert sorted(wf["jobs"]["core"]["strategy"]["matrix"]["compositor"]) == ["gnome", "kwin", "sway"]
    assert wf["jobs"]["kwin6"]["container"]["image"] == "ubuntu:26.04" and "strategy" not in wf["jobs"]["kwin6"]
    runs = 0
    for name, job in wf["jobs"].items():
        assert job["if"] == ("github.event_name == 'workflow_dispatch' || "
                             "contains(github.event.head_commit.message, '[wayland]')")
        assert job["runs-on"] == "ubuntu-24.04" and 0 < job["timeout-minutes"] <= 15
        for step in job["steps"]:
            if step.get("uses", "").startswith("actions/checkout@"):
                assert step["with"]["persist-credentials"] is False
            if "-m pytest" in step.get("run", ""):
                # (the system's Python with the archive's packages, no conftest - the suite's needs the program's
                # whole set -, this file alone, inside a session bus of the job's own, cut by `timeout`)
                assert "dbus-run-session -- /usr/bin/python3 -m pytest" in step["run"]
                assert "--noconftest" in step["run"] and "tests/test_wayland_live.py" in step["run"]
                named = "${{ matrix.compositor }}" if name == "core" else "kwin"
                assert step["env"]["TASLATION_TEST_WAYLAND"] == named
                assert "timeout " in step["run"]
                runs += 1
    assert runs == 2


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
    return " and ".join(who) or "nobody"


def magenta_at(probe: Any, point: tuple[int, int], name: str) -> bool:
    img = probe.screenshot(name)
    assert img is not None, "no screenshot of the compositor's"
    r, g, b = (int(v) for v in img[point[1], point[0]][:3])
    return r > 200 and g < 60 and b > 200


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
def test_the_see_through_surface_drawn_click_through_taken_hidden_and_shown_again(session):
    import numpy as np

    from taslation.capture.wayland import shell, wire

    kind = shell.overlay_kind()
    overlay = shell.overlay_class(kind)("TASlation see-through")
    try:
        overlay.place(wire.outputs()[0])
        fact(f"{kind} surface listens to the pointer", overlay.listen())
        x, y, w, h = BOX
        picture = np.zeros((h, w, 4), np.uint8)
        picture[:] = MAGENTA_BGRA
        assert overlay.show(picture, (x, y))
        time.sleep(0.8)
        middle, left, right = (x + w // 2, y + h // 2), (x + w // 4, y + h // 2), (x + 3 * w // 4, y + h // 2)
        drawn = magenta_at(session, middle, f"core-{kind.split()[0]}-shown")
        fact(f"{kind} surface over the full-screen window", "drawn" if drawn else "not drawn")
        through = press(session, middle, overlay)
        fact(f"{kind} surface, no box: a press", through)
        assert overlay.take([(0, 0, w // 2, h)])
        time.sleep(0.3)
        taken, beside = press(session, left, overlay), press(session, right, overlay)
        fact(f"{kind} surface, its left half taken: a press there / beside it", f"{taken} / {beside}")
        overlay.hide()
        time.sleep(0.6)
        gone = not magenta_at(session, middle, f"core-{kind.split()[0]}-hidden")
        assert overlay.show(picture, (x, y))
        time.sleep(0.8)
        again = magenta_at(session, middle, f"core-{kind.split()[0]}-shown-again")
        fact(f"{kind} surface hidden, then shown again", f"{'gone' if gone else 'still drawn'}, then "
                                                         f"{'drawn again' if again else 'not drawn again'}")
        assert (drawn, through, taken, beside, gone, again) == (True, "native", "surface", "native", True, True)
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


def new_frame(window: int, seen: int, wait: float = 5.0) -> Any:
    """The stream's newest frame once one has come after the count *seen* (None: none within *wait* s), and a moment
    later (a state change draws a few)."""
    from taslation.capture.wayland import stream

    deadline = time.monotonic() + wait
    while stream.count(window) <= seen and time.monotonic() < deadline:
        time.sleep(0.05)
    time.sleep(0.8)
    return stream.peek(window) if stream.count(window) > seen else None


@live
@pytest.mark.skipif(COMPOSITOR not in ("gnome", "kwin"),
                    reason="a window stream without the portal: the compositor's own interface, GNOME's and KWin's")
def test_the_shared_windows_frames_the_surface_not_in_them_full_screen_or_not_and_the_share_ended(session,
                                                                                                    monkeypatch):
    """Facts first, each printed, and the checks at the end: a fact that fails does not hide the ones after it. The
    program's own services on the way: the page read as the window reads it (`desktop.capture_window`), a change of
    the picture after it stood still told as a turn with the frame before it (the keeper, `keys.Hooks`), the share's
    end giving the stopped state and its line."""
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
    try:
        first = stream.latest(window, timeout=20.0)
        state = stream.sharing()
        assert first is not None, f"no frame ({state}, {getattr(stream._session, 'error', '')})"
        frame = first.bgra
        h, w = frame.shape[:2]
        b, g, r, a = (int(v) for v in frame[h // 2, w // 2])
        alpha = desktop.carries_alpha(stream.source_format())
        fact("the window's first frame", f"format {stream.source_format() or '(not told)'}, {frame_facts(frame)}, "
                                          f"its middle B G R A {b} {g} {r} {a}")
        verdict = desktop.full_screen_output(frame, outputs, alpha)
        fact("the full-screen rule, full screen", verdict.name if verdict else "not full screen")
        checks["first frame"] = ((w, h), g > 150 and r < 60 and b < 60, verdict is not None)
        try:
            page = desktop.capture_window(window)
            checks["page read"] = (page.size, page.getpixel((page.width // 2, page.height // 2)))
        except CaptureError as e:
            checks["page read"] = e.message.code
        fact("the page read as the window reads it", checks["page read"])

        # frames while it draws, none while it is still
        before = stream.count(window)
        session.native.ask("animate 2 30", "did animate", 5)
        time.sleep(2.6)
        drawing = stream.count(window) - before
        still_from = stream.count(window)
        time.sleep(1.5)
        still = stream.count(window) - still_from
        fact("frames while the window drew 30 a second for 2 s / while still for 1.5 s", f"{drawing} / {still}")
        checks["frames"] = (drawing >= 10, still <= 2)

        # the see-through surface over the window is not in its frames (magenta, near it on every channel: none of
        # the pattern's colours is)
        overlay = shell.overlay_class(shell.overlay_kind())("TASlation see-through")
        try:
            overlay.place(outputs[0])
            x, y, bw, bh = BOX
            picture = np.zeros((bh, bw, 4), np.uint8)
            picture[:] = MAGENTA_BGRA
            assert overlay.show(picture, (x, y))
            # (the keeper: the picture has stood still since the overlay was made - the next change is a turn)
            queued: list[Any] = []
            turn_keys = turns.TurnKeys()
            turn_keys._queue = lambda turn: queued.append(turn) or turn
            hooks = keys.Hooks(lambda: True, lambda: window, turn_keys)
            hooks.start()
            time.sleep(0.3)
            seen = stream.count(window)
            session.native.ask("pattern", "did pattern", 5)
            held = new_frame(window, seen)
            hooks.stop()
            first_turn = queued[0] if queued else None
            left = first_turn.held.frame.bgra if first_turn is not None and first_turn.held is not None else None
            mid = left[left.shape[0] // 2:left.shape[0] // 2 + 1, left.shape[1] // 2:left.shape[1] // 2 + 1] \
                if left is not None else None
            middle = tuple(int(v) for v in mid[0, 0][:3]) if mid is not None else None
            fact("the keeper at the pattern drawn", f"{len(queued)} turn(s) by the frames, {hooks.joined} change(s) "
                 f"joined; the first: still {getattr(first_turn, 'still_ms', None)} ms, the frame before it B G R "
                 f"{middle}")
            checks["turn by the frames"] = (bool(queued) and first_turn.by == "frame",
                                            mid is not None and near(mid, (0, 200, 0), within=40) == 1)
            part = held.bgra[y: y + bh, x: x + bw] if held is not None else None
            magenta = near(part, MAGENTA_BGRA[:3]) if part is not None else -1
            fact("the surface in the window's frame", f"{magenta} magenta pixels of {bw * bh} under it" if
                 part is not None else "no frame of the pattern")
            checks["surface not in the frames"] = magenta == 0
        finally:
            overlay.close()
            session.native.ask("plain", "did plain", 5)

        # the window not full screen: what its frames are, and what the full-screen rule makes of them
        verdicts = {}
        for name, command in (("maximised", "unfullscreen"), ("a normal window", "unmaximize")):
            seen = stream.count(window)
            session.native.ask(command, f"did {command}", 5)
            held = new_frame(window, seen)
            if held is None:
                fact(f"the frame of the window {name}", "no frame came")
                verdicts[name] = "no frame"
                continue
            verdict = desktop.full_screen_output(held.bgra, outputs, alpha)
            verdicts[name] = verdict.name if verdict else "not full screen"
            fact(f"the frame of the window {name}", frame_facts(held.bgra))
            fact(f"the full-screen rule, {name}", verdicts[name])

        # (a normal window still) the stream asked for BGRA alone, an alpha of the compositor's own: whether it gives
        # one, and what lies outside the window then - the facts for the rule where the stream's own format has none
        stream.close(wait=True)
        forced = gst.description

        def with_alpha(node: int, fd: int) -> str:
            return forced(node, fd).replace(" ! videoconvert", " ! video/x-raw,format=BGRA ! videoconvert", 1)

        monkeypatch.setattr(gst, "description", with_alpha)
        shared = source.start()
        try:
            pipeline = gst.Pipeline(shared.node, shared.fd)
        except gst.GstUnavailable as e:
            fact("the stream asked for BGRA alone", f"no pipeline ({e})")
        else:
            got: list[Any] = []
            try:
                pipeline.pull(5.0, lambda f: got.append(f.copy()))
                fact("the stream asked for BGRA alone", f"format {pipeline.source_format() or '(none)'}, "
                     + (frame_facts(got[0]) if got else f"no frame ({pipeline.ended() or 'none within 5 s'})"))
                if got:
                    verdict = desktop.full_screen_output(got[0], outputs, True)
                    fact("the full-screen rule on it, a normal window", verdict.name if verdict else "not full screen")
            finally:
                pipeline.close()
        monkeypatch.setattr(gst, "description", forced)

        # back to full screen, read by the program's own stream again
        session.native.ask("maximize", "did maximize", 5)
        session.native.ask("fullscreen", "did fullscreen", 5)
        time.sleep(1.5)
        again = stream.latest(window, timeout=10.0)
        verdict = desktop.full_screen_output(again.bgra, outputs, alpha) if again is not None else None
        fact("the full-screen rule, full screen again", verdict.name if verdict else
             "not full screen" if again is not None else "no frame")
        verdicts["full screen again"] = verdict.name if verdict else "not full screen"

        # the share ended as the person ends it: the session ends, and none is started again by itself
        source.stop()
        deadline = time.monotonic() + 10
        while stream.live(window) and time.monotonic() < deadline:
            time.sleep(0.1)
        error = getattr(stream._session, "error", "")
        fact("the share ended", f"state {stream.sharing()[0]!r}, the session: {error!r}")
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
        assert checks["first frame"] == ((1280, 1024), True, True)
        assert checks["page read"][0] == (1280, 1024) and checks["page read"][1][1] > 150, checks["page read"]
        assert checks["frames"] == (True, True)
        assert checks["surface not in the frames"]
        assert checks["turn by the frames"] == (True, True)
        assert verdicts == {"maximised": "not full screen", "a normal window": "not full screen",
                            "full screen again": name}
        assert checks["share ended"] == (False, stream.STOPPED) and checks["no share asked again"]
        assert checks["stopped state"] == ("minimised", "viewer.wayland_stopped")
    finally:
        stream.close(wait=True)
        stream.close_share()
        stream._set_state(stream.IDLE)
