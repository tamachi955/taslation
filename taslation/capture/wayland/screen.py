"""The screen shared beside the viewer's window in a Wayland session (stage 2 of the port to Wayland,
docs/DEVELOPMENT.md, "Other operating systems", item 6): its frames read only to find where the window lies on it and
to keep watching that place (`place.Tracker`) - never read for the page, never kept, never logged. The window's own
stream (`stream`) stays the one source of what is read; a share without a screen keeps stage 1's rule (the viewer
read while it fills the screen).

* Where the screen comes from: the window's share itself, where the person chose the screen in the same dialog
  (`portal.Shared.screen`: the portal shares both and tells each stream's kind), read on a PipeWire connection of its
  own of the same session (`portal.ScreenCast.remote`); else a session of its own (`portal.ScreenCast(screen=True)`),
  asked only by the person's act (`ask`: the viewer chosen again in the window's list while it is shared and not on
  show, `capture.share_again`), or restored without a dialog with its kept token when the window's share starts
  (`begin`: the person shared the screen so before). Nothing opens a dialog by itself.
* The frames: GStreamer's pipeline of the window stream's kind (`gst.Pipeline`, no alpha asked), each frame handed to
  the tracker as it comes (`place.Tracker.screen_frame`, valid during the call alone; a copy only while a match is
  due) and the match made between frames (`place.Tracker.step`). A pipeline that ends is made anew on a connection of
  its own (TRIES times, RETRY_S apart); a match due with no frame to make it with RENEW_S long has the pipeline made
  anew (a compositor sends a new consumer a frame at once, measured on the runner; RENEW_EVERY_S apart at
  most).
* While the screen's stream has sent no frame yet the place is not looked for (`tracker` None): stage 1's rule holds.
  Where it has sent none SILENT_S after it began (a compositor that sends no frame of the screen at all: one of the
  runner's legs, both of its pipelines made anew in 12 s without one), the screen is given up for this share: its
  reading ends, a session of its own is closed (`silent`; the person's act asks for one again, `ask`), and the line
  for a viewer not placed says that the screen's picture does not come and that a viewer filling the screen is read
  (`desktop.unplaced_message`) - no endless looking.
* The share's end: the window's share ending ends the screen's with it (`end`, from `stream`); the screen's own
  session ending (the person stopped it in the desktop's way) leaves the window's share as stage 1 has it (STOPPED
  here, `state`).

SOURCE makes the screen's own session (the portal's; a runner's test puts a stand-in of its own there, never the
program)."""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Callable

from . import gst, place, portal

LOG = logging.getLogger(__name__)

PULL_S = 0.05  # a pull waits this long for a frame of the screen
CLOSED_EVERY_S = 0.5  # the screen's own session's end looked at this often
RENEW_S, RENEW_EVERY_S = 1.5, 5.0  # (see the module)
RETRY_S, TRIES = 1.0, 3  # (see the module)
JOIN_S = 2.0  # how long `end` waits for the reading thread
# a screen's stream without a frame SILENT_S after its reading began is given up (see the module). Measured on the
# runners: where the compositor sends the screen's frames, the window's place was found 0.14 s after the screen's
# reading began, its match taking 0.10 s of it (ci/linux-56, one of the runner's compositors); where it sends none,
# none came within 12 s and two pipelines made anew (ci/linux-56, another compositor's two legs), as the Wayland
# probe saw before on the output's stream. Ten seconds is some three hundred times the first frame's wait, and leaves
# the line clear by 12 s
SILENT_S = 10.0
NO_FRAMES = "no frame of the screen"  # (`_Watch.error` of a screen given up so)
# the screen's own session's states (`state`): none, its dialog up, shared, declined, not possible here, stopped
IDLE, ASKING, SHARING, DECLINED, REFUSED, STOPPED = "", "asking", "sharing", "declined", "refused", "stopped"


def _state_dir() -> Any:
    from .stream import _state_dir as state_dir  # (late: `stream` imports this module)

    return state_dir()


def portal_source() -> portal.ScreenCast:
    """The screen's own session of the program: the portal, its restore token kept in the state folder."""
    return portal.ScreenCast(_state_dir(), screen=True)


SOURCE: Callable[[], Any] = portal_source

_lock = threading.Lock()
_watch: "_Watch | None" = None
_source: Any = None  # (the screen's own session in use; None where the screen came with the window's share)
_state, _why = IDLE, ""
_offered = False  # (whether the portal of the window's share can share a screen: `offered`)
_generation = 0  # (each share's begin and end: an asking of an older one lets its answer go)
_asking: threading.Thread | None = None
_listeners: list[Callable[[], None]] = []


def _set_state(state: str, why: str = "") -> None:
    global _state, _why
    with _lock:
        _state, _why = state, why
    _tell()


def state() -> tuple[str, str]:
    """The screen's own session's state (IDLE, ASKING, SHARING, DECLINED, REFUSED, STOPPED) and why, for REFUSED;
    SHARING too where the screen came with the window's share."""
    with _lock:
        return _state, _why


def offered() -> bool:
    """Whether the portal of the window's share can share a screen as well (its source types)."""
    with _lock:
        return _offered


def tracker() -> place.Tracker | None:
    """The place's tracker of the screen shared, once its stream has sent a frame; None while there is none (no
    screen shared, none of its frames yet, its stream ended): stage 1's rule then."""
    with _lock:
        watch = _watch
    return watch.tracker if watch is not None and watch.live and watch.frames > 0 else None


def coming() -> bool:
    """Whether a screen is shared whose first frame has not come yet (and is still waited for: SILENT_S)."""
    with _lock:
        watch = _watch
    return watch is not None and watch.live and watch.frames == 0


def silent() -> bool:
    """Whether the screen shared with this share was given up for sending no frame (see the module)."""
    with _lock:
        watch = _watch
    return watch is not None and watch.silent


def wait_active(timeout: float) -> place.Tracker | None:
    """The tracker once the screen's first frame has come, waited for up to *timeout* seconds."""
    end = time.monotonic() + max(0.0, timeout)
    while True:
        found = tracker()
        if found is not None or not coming() or time.monotonic() >= end:
            return found
        time.sleep(0.02)


def facts() -> dict[str, Any]:
    """Numbers alone, for a test and a bug report: the state, whether a screen is read, its frames, the tracker's."""
    with _lock:
        watch, now = _watch, (_state, _why)
    out: dict[str, Any] = {"state": now[0], "why": now[1], "offered": offered(), "reading": watch is not None}
    if watch is not None:
        out.update(frames=watch.frames, renewals=watch.renewals, error=watch.error, live=watch.live,
                   silent=watch.silent)
        out["tracker"] = watch.tracker.facts()
    return out


def add_listener(listener: Callable[[], None]) -> None:
    """*listener* told of every change of the place (found, lost, moved) and of the screen's share (the layer's look,
    at once); on the thread of the change: it only takes a note."""
    if listener not in _listeners:
        _listeners.append(listener)


def remove_listener(listener: Callable[[], None]) -> None:
    if listener in _listeners:
        _listeners.remove(listener)


def _tell() -> None:
    for listener in tuple(_listeners):
        try:
            listener()
        except Exception:  # noqa: BLE001 - a listener's fault never stops the reading
            pass


def window_frame(bgra: Any) -> None:
    """(the window stream's thread, each frame as it comes, before it is handed on) The window's frame for the place's
    tracker: a frame of another size or drawn box loses the place at once."""
    watch = _watch
    if watch is not None and watch.live:
        watch.tracker.window_frame(bgra)


def _make_tracker() -> place.Tracker:
    from . import desktop, stream  # (late: both import this module)

    if place.COVERS.extra is None:
        place.COVERS.extra = desktop.own_rects
    return place.Tracker(lambda: stream.peek(stream.SHARED_WINDOW),
                         lambda: stream.carries_alpha(stream.source_format()), desktop.screen_output, place.COVERS)


class _Watch:
    """The screen's stream read on a daemon thread of its own (see the module), each frame handed to *tracker*:
    its PipeWire *node* on the connection *fd* (the caller's; -1: the session's own daemon), *remote* making a new
    connection for each pipeline after the first (None: *fd* again), *closed* telling the screen's own session's end
    (None: the window's share ends it)."""

    def __init__(self, node: int, fd: int, own: bool, remote: Callable[[], int] | None,
                 closed: Callable[[], bool] | None, tracker: place.Tracker, position: tuple[int, int] | None) -> None:
        self.node, self.fd, self.own = int(node), int(fd), bool(own)
        self.remote, self.closed = remote, closed
        self.tracker = tracker
        self.position = position
        self.frames = 0
        self.renewals = 0
        self.error = ""
        self.silent = False  # (given up: no frame SILENT_S after the reading began)
        self.began = 0.0  # (the reading's start, monotonic)
        self._stop = threading.Event()
        self.ended = False
        self.thread = threading.Thread(target=self._run, name="wayland-screen", daemon=True)
        tracker.add_listener(_tell)

    @property
    def live(self) -> bool:
        return not self.ended and not self._stop.is_set()

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self.thread.is_alive() and self.thread is not threading.current_thread():
            self.thread.join(JOIN_S)

    def _run(self) -> None:
        fd, own = self.fd, self.own
        tries = 0
        self.began = time.monotonic()
        try:
            while not self._stop.is_set():
                try:
                    pipeline = gst.Pipeline(self.node, fd, alpha=False)
                except gst.GstUnavailable as e:
                    self.error = str(e) or "no pipeline"
                    LOG.info("the screen's frames cannot be read (%s): the viewer is read while it fills the screen",
                             self.error)
                    return
                try:
                    why = self._follow(pipeline)
                finally:
                    pipeline.close()
                    if own and fd >= 0:
                        _close(fd)
                if self._stop.is_set() or why == "closed":
                    if why == "closed":
                        self.error = "the screen is no longer shared"
                        _set_state(STOPPED)
                    return
                if why == "silent":
                    self.error, self.silent = NO_FRAMES, True
                    LOG.info("the screen's stream sent no frame in %g s (%d pipelines made anew): the window's place "
                             "is not looked for; the viewer is read while it fills the screen", SILENT_S,
                             self.renewals)
                    _let_go_of_own_session(self)
                    return
                if why == "ended":
                    tries += 1
                    if tries > TRIES:
                        self.error = "the screen's stream ended"
                        LOG.info("the screen's stream ended %d times: the viewer is read while it fills the screen",
                                 tries)
                        return
                    self._stop.wait(RETRY_S)
                else:
                    self.renewals += 1
                fd, own = self._connection()
        except Exception as e:  # noqa: BLE001 - whatever ends it, the screen is let go and stage 1's rule holds
            self.error = str(e) or type(e).__name__
            LOG.info("the screen's reading ended: %s", self.error)
        finally:
            self.ended = True
            self.tracker.reset()
            _tell()

    def _follow(self, pipeline: Any) -> str:
        """The screen's frames handed to the tracker until stopped (""), the share ends ("closed"), the pipeline ends
        ("ended"), is to be made anew ("renew": a match due with no frame) or no frame has come SILENT_S after the
        reading began ("silent")."""
        made = time.monotonic()
        last = made
        looked = made
        while not self._stop.is_set():
            if pipeline.pull(PULL_S, self._take):
                last = time.monotonic()
            self.tracker.step()
            now = time.monotonic()
            if self.frames == 0 and now - self.began >= SILENT_S:
                return "silent"
            if self.closed is not None and now - looked >= CLOSED_EVERY_S:
                looked = now
                if self.closed():
                    return "closed"
            if pipeline.ended():
                return "ended"
            if self.tracker.wants_frame() and now - last >= RENEW_S and now - made >= RENEW_EVERY_S:
                return "renew"
        return ""

    def _take(self, bgra: Any) -> None:
        self.frames += 1
        if self.frames == 1:
            _tell()  # (the tracker is in use from now: the layer looks again)
        self.tracker.screen_frame(bgra)

    def _connection(self) -> tuple[int, bool]:
        """The connection for the next pipeline: a new one of the source's, else the first's again."""
        if self.remote is None or self.fd < 0:
            return self.fd, False
        try:
            return int(self.remote()), True
        except (portal.Refused, OSError) as e:
            LOG.info("no new PipeWire connection for the screen (%s): the first is used again", e)
            return self.fd, False


def _close(fd: int) -> None:
    try:
        os.close(fd)
    except OSError:
        pass


def _let_go_of_own_session(watch: _Watch) -> None:
    """(the reading's thread, its screen given up for sending no frame) The screen's own session closed where *watch*
    reads one - nothing stays shared that is not read; the screen that came with the window's share goes on as part
    of that share."""
    global _source
    with _lock:
        source = _source if _watch is watch else None
        if source is not None:
            _source = None
    if source is not None:
        source.close()
        _set_state(IDLE)


def _start_watch(node: int, fd: int, own: bool, remote: Callable[[], int] | None, closed: Callable[[], bool] | None,
                 position: tuple[int, int] | None, generation: int) -> bool:
    global _watch
    watch = _Watch(node, fd, own, remote, closed, _make_tracker(), position)
    with _lock:
        if generation != _generation:
            stale = True
        else:
            stale, _watch = False, watch
    if stale:
        if own:
            _close(fd)
        return False
    watch.start()
    return True


def position() -> tuple[int, int] | None:
    """The screen's place in the compositor's logical coordinates, where the portal told it."""
    with _lock:
        watch = _watch
    return watch.position if watch is not None else None


def begin(shared: portal.Shared, source: Any) -> None:
    """(the window stream's thread, a new share of the window) Its screen read where it came with it; else the screen's
    own session restored where its token is kept and the portal can share a screen (see the module)."""
    global _offered
    end()
    with _lock:
        _offered = bool(getattr(shared, "screens", False))
        generation = _generation
    screen = getattr(shared, "screen", None)
    if screen is not None:
        fd, own = -1, False
        if shared.fd >= 0:
            make = getattr(source, "remote", None)
            try:
                fd, own = (int(make()), True) if make is not None else (shared.fd, False)
            except (portal.Refused, OSError) as e:
                LOG.info("no PipeWire connection for the screen shared with the window (%s): the viewer is read "
                         "while it fills the screen", e)
                return
        remote = getattr(source, "remote", None) if shared.fd >= 0 else None
        if _start_watch(screen.node, fd, own, remote, None, screen.position, generation):
            _set_state(SHARING)
            LOG.info("the screen is shared with the window: the window's place is looked for on it")
        return
    if _offered and portal.load_token(_state_dir(), portal.SCREEN_TOKEN_FILE):
        _ask_in_thread(generation)


def ask() -> bool:
    """(the person's act) The screen asked for in a session of its own - the desktop's dialog -, where the window's
    share has none and its portal can share one, and none is asked or read already: whether it was asked."""
    with _lock:
        busy = (_watch is not None and _watch.live) or (_asking is not None and _asking.is_alive())
        if busy or not _offered:
            return False
        generation = _generation
    _ask_in_thread(generation)
    return True


def _ask_in_thread(generation: int) -> None:
    global _asking
    thread = threading.Thread(target=_ask, args=(generation,), name="wayland-screen-ask", daemon=True)
    with _lock:
        _asking = thread
    thread.start()


def _ask(generation: int) -> None:
    """(a thread of its own) The screen's own session started (its dialog, or its kept token) and read."""
    global _source
    _set_state(ASKING)
    source = SOURCE()
    try:
        got = source.start(stop=lambda: generation != _generation)
    except portal.Refused as e:
        source.close()
        if generation == _generation:
            _set_state(DECLINED if e.why == portal.DECLINED else REFUSED, e.why)
            LOG.info("no screen shared beside the window (%s)", e)
        return
    with _lock:
        stale = generation != _generation
        if not stale:
            _source = source
    if stale:
        source.close()
        return
    remote = source.remote if got.fd >= 0 else None
    if _start_watch(got.node, got.fd, False, remote, source.closed, got.position, generation):
        _set_state(SHARING)
        LOG.info("the screen is shared in a session of its own: the window's place is looked for on it")


def end() -> None:
    """Everything of the screen let go (the window's share ended, or a new one begins): its reading, its own session.
    Its kept token stays (`forget`)."""
    global _watch, _source, _generation
    with _lock:
        _generation += 1
        watch, _watch = _watch, None
        source, _source = _source, None
    if watch is not None:
        watch.stop()
    if source is not None:
        source.close()
    _set_state(IDLE)


def forget() -> bool:
    """The screen's own session's kept token dropped (`portal.forget_token`)."""
    return portal.forget_token(_state_dir(), portal.SCREEN_TOKEN_FILE)
