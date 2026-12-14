"""The viewer's frames in a Wayland session - the `stream` service of `taslation.capture` there (Windows':
`capture.wgc`; X11's: `capture.x11.stream`): the window the person shared through the ScreenCast portal (`portal`),
its PipeWire stream read through GStreamer's libraries (`gst`) as the compositor sends a frame - each time the window
draws, none while it is still -, on the sessions' common ground (`capture.onesession`, `capture.frames`: a frame of
the very bytes of the one before is `Frame.same`, the counts, the arrivals, the listeners).

* There is one window to read, the one shared (`SHARED_WINDOW`): a Wayland program sees no other program's windows.
  A session's thread asks the portal for it the first time (the person chooses it in the desktop's dialog; a kept
  restore token may spare it) and keeps the share open across sessions - a session closed at a change of viewer and
  started again reads the same share, no dialog -; `close_share` ends it, at exit too.
* A frame comes as the compositor sends one, at most one in `update_ms` (`set_update_ms`: the appsink keeps the newest
  alone, so the last draw of a burst is taken too); `again` waits for the next one as for a first.
* The frames are asked for in a format with an alpha first (`gst.description`): a window stream of the output's size
  leaves what is not the window clear then, which tells a window full screen from one that is not
  (`desktop.full_screen_output`). Where the compositor sends none - the pipeline ends before its first frame, or its
  source has negotiated no format NEGOTIATE_S after it was made -, the share's next pipelines take the format it
  sends; `source_format` says which came, told before the first frame of each pipeline is delivered, once in the log
  when it changes, and kept for `taslation doctor` (`kept_format`: the format's name alone, FORMAT_FILE).
* A pipeline that has taken no frame FIRST_FRAME_S after it was made is made anew on the same share, the session going
  on - a compositor sends a new consumer a frame at once (measured), so none at all is a stream that does not run. A
  pipeline that has taken frames is never made anew for taking no more: a still window sends none, by design, and a
  window that changes size has its next frames on the running pipeline (measured, docs/DEVELOPMENT.md). `renew`
  makes one anew when asked: the person's Translate asks for it (`capture.frames_anew`) - the way out where a
  compositor sends a running stream no frame of a turned page, as a headless output on a test runner does -, and the
  tests do; one made so that has taken no frame ASKED_FIRST_FRAME_S after it was made is made anew once more at once,
  within the wait of Translate's capture (a pipeline's source may take a first buffer without memory and no frame
  after it: measured). Each pipeline after the share's first is given a PipeWire connection of its own where the
  source makes one (`portal.ScreenCast.remote`); `renewals` counts them by why.
* A window frame drawn CUT by the frame's edge is not handed on (`_Session._cut`, `place.cut_by_edge`: with an alpha,
  its drawn part smaller than that of the last frame handed on of the same size and against an edge of the frame on a
  side where that one's was not): the pipeline is made anew as Translate makes it (`renew`: its first frame waited for
  by `latest`), the last frame handed on staying the newest meanwhile; a pipeline's first frame is handed on whatever it
  is - the compositor's picture of the window to a new consumer -, so that a cut is never waited out. Measured
  (ci/linux-63 and -65, one compositor of the runner's, an X11 client's window under XWayland, still, moved by 120 x
  50): the first frame after the move had the window's drawn part 794 x 699 of its 900 x 737, at the frame's top left
  where it had been at (14, 12), and the still window sent no other in 12 s, so that the page would have been read
  without its top left and the window's place found for that part alone; ci/linux-59, -60 and -64 had the first frame
  after the same move whole. A drawn part that shrinks away from the frame's edges (a window made smaller), grows, or
  reaches an edge while it grows the other way (maximised, full screen, snapped to a half of the screen) is no cut. A
  frame of the same drawn box as the last handed on is looked at by its edges alone (`place.drawn_holds`), the box found
  anew only where they changed.
* What ends sharing - the person stopping it in the desktop's own way, the window gone (the portal's Session.Closed) -
  ends the session and leaves the state STOPPED; the person declining the dialog leaves DECLINED; a portal without a
  window source, or none, REFUSED (`sharing`). In those states no session is started and no dialog shown again until
  the person asks for it (`share_again`). A session that ended for another reason (the stream's pipeline) is started
  again after RETRY_S on the share still open.
* The screen shared with the window (stage 2, `screen`): begun with each new share (`screen.begin`: the screen of the
  same dialog, or the screen's own session restored), ended with it (`screen.end`), each window frame handed to the
  place's tracker before it is handed on (`screen.window_frame`: a frame of another size or drawn box loses the place
  before the layer looks); `share_screen` is the person's asking for the screen where the window was shared without
  one.
* Only the latest frame is kept, in memory; nothing of a frame is written to a file (the format's name alone is kept,
  FORMAT_FILE), and nothing is sent to the window.

Where GStreamer's libraries or its PipeWire source are missing, `latest` gives None and `route` says what is missing
(`taslation doctor`). *SOURCE* makes the share's source - the portal's (`portal.ScreenCast`, the token in the state
folder); a runner's test puts a stand-in of its own there, never the program."""

from __future__ import annotations

import atexit
import logging
import os
import sys
import threading
import time
from typing import Any, Callable

from .. import onesession
from ..frames import (  # noqa: F401 - the names the window's part asks of the stream, the same as Windows'
    ARRIVALS_KEPT,
    CHECK_S,
    FAST_UPDATE_MS,
    JOIN_S,
    MIN_UPDATE_MS,
    RETRY_S,
    START_WAIT_S,
    Frame,
    Held,
    add_change_listener,
    add_listener,
    crop_box,
    remove_change_listener,
    remove_listener,
    same_bytes,
)
from . import gst, place, portal, screen

LOG = logging.getLogger(__name__)

ROUTE = "the ScreenCast portal (PipeWire, through GStreamer)"
FALLBACK = "no frames"  # (a Wayland program has no other way to another program's pixels)
# the names of the seam (`taslation.capture`) this service's functions are given by, and their names here
PROVIDES = {"stop_capture": "close", "frame_arrived": "arrived", "frame_count": "count", "frames_come": "live",
            "capture_route": "route"}
# the one window a Wayland session reads: the one the person shared (`desktop`) - a number no X window has (X's
# are of 29 bits), so that TASlation's own windows under XWayland are never taken for it
SHARED_WINDOW = 1 << 30
# the share's states (`sharing`)
IDLE, ASKING, SHARING, STOPPED, DECLINED, REFUSED = "", "asking", "sharing", "stopped", "declined", "refused"
WAITING = (STOPPED, DECLINED, REFUSED)  # (no session started, no dialog shown, until `share_again`)
# how long a stream that ended is given for its share's end to be told too: the person stopping the share ends the
# stream as well, and the portal's Closed may come a moment after the pipeline's end
CLOSED_WAIT_S = 0.5
# a pipeline that has taken no frame FIRST_FRAME_S after it was made is made anew on the same share (see the module); a
# pipeline asking for an alpha that has negotiated no format NEGOTIATE_S after it was made gives way to one that takes
# what the compositor sends
FIRST_FRAME_S, NEGOTIATE_S = 10.0, 3.0
# a pipeline made anew because it was asked (`renew`: the person's Translate) that has taken no frame
# ASKED_FIRST_FRAME_S after it was made is made anew once more, at once - the one after it waits FIRST_FRAME_S again.
# Measured on the runners: a pipeline made anew on a running share takes its first frame 0.1 to 0.3 s after it is made
# (ci/linux-56, one compositor's leg: a frame 4.1 to 4.3 s after the start, the pipeline made anew at 4.0 s, four
# times); on ci/linux-56's app leg a pipeline made anew for Translate took a buffer without memory from its source (the
# plugin's own "gst_buffer_peek_memory" assertion) and no frame for FIRST_FRAME_S, so that Translate read the frame
# before it - which is what a compositor that sent no frame of a turned page has on show. Translate's capture waits
# SHARE_WAIT_S (2 s, `desktop`) after it asked: the second pipeline's first frame comes within it
ASKED_FIRST_FRAME_S = 1.0
FORMAT_FILE = "wayland-frames.txt"  # the format of the last share's frames, its name alone (`kept_format`)
RENEW = "renew"  # (`_Session._follow`: the pipeline is to be made anew)
# why a pipeline was made anew (`renewals`): no first frame FIRST_FRAME_S after it was made, the alpha it asked for not
# sent, asked (`renew`), or a window frame drawn cut by the frame's edge (`_Session._cut`) - nothing else makes one anew
NO_FIRST_FRAME, NO_ALPHA, ASKED, CUT = "no first frame", "no alpha", "asked", "a frame cut by its edge"

_update_ms = MIN_UPDATE_MS  # the least time between two frames of a session (`set_update_ms`)


def _state_dir() -> Any:
    from ...config import default_state_dir  # (late: the window's part reads no setting at its import)

    return default_state_dir()


def portal_source() -> portal.ScreenCast:
    """The share's source of the program: the portal, the restore token kept in the state folder."""
    return portal.ScreenCast(_state_dir())


SOURCE: Callable[[], Any] = portal_source

_share_lock = threading.Lock()
_source: Any = None  # the share's source in use (`SOURCE`'s): a session's thread's, one at a time
_fresh = False  # the next session drops the source before (`share_again`)
_state, _state_why = IDLE, ""  # (`sharing`)
_shared: portal.Shared | None = None  # what the portal told of the share in use (`shared`)
_format = ""  # the pixel format the compositor sends (`source_format`)
_format_noted = False  # whether the share's format has been noted (`_note_format`: logged once, kept for doctor)
_share_of: Any = None  # the share the facts below are of (a new one resets them)
_no_alpha = ""  # why the share's compositor sends no format with an alpha ("": asked for first)
_fd_taken = False  # whether the share's own PipeWire connection has been given to a pipeline
# pipelines made anew on a share in this process, by why and whether the pipeline had taken a frame (`renewals`)
_renewals: dict[tuple[str, bool], int] = {}


def _set_state(state: str, why: str = "") -> None:
    global _state, _state_why
    with _share_lock:
        _state, _state_why = state, why


def sharing() -> tuple[str, str]:
    """The share's state (IDLE, ASKING, SHARING, STOPPED, DECLINED, REFUSED: see the module) and, for REFUSED, why
    (`portal.Refused.why`)."""
    with _share_lock:
        return _state, _state_why


def source_format() -> str:
    """The pixel format the compositor sends the shared window's frames in ("BGRA", "BGRx", ...: `gst.Pipeline.
    source_format`), as the newest pipeline negotiated it, told before its first frame is delivered; "" before the
    share's first frame. A format with an alpha (`carries_alpha`) carries what a window stream leaves out of the window
    as clear (`desktop.full_screen_output`)."""
    return _format


def carries_alpha(pixel_format: str) -> bool:
    """Whether frames of *pixel_format* (GStreamer's name: "BGRA", "RGBx", ...) carry an alpha of the compositor's:
    "x" is a byte left unused, "A" an alpha."""
    return "A" in (pixel_format or "").upper().replace("X", "")


def alpha_line(pixel_format: str) -> str:
    """What the frames' format means for the full-screen rule, in a line of the log and of `taslation doctor`."""
    if carries_alpha(pixel_format):
        return "with an alpha: the full-screen rule looks at the window's edges too"
    return "no alpha: the full-screen rule judges the frame's size alone"


def kept_format() -> str:
    """The format of the last share's frames as kept in the state folder (FORMAT_FILE), "" where none is kept: what
    `taslation doctor` says of the last share."""
    try:
        text = (_state_dir() / FORMAT_FILE).read_text("ascii", "replace").strip()
    except OSError:
        return ""
    return text if text and len(text) <= 16 and text.isascii() and text.replace("_", "").isalnum() else ""


def _keep_format(pixel_format: str) -> None:
    """*pixel_format* kept in the state folder where it is not the one kept (see `kept_format`)."""
    if not pixel_format or kept_format() == pixel_format:
        return
    try:
        folder = _state_dir()
        folder.mkdir(parents=True, exist_ok=True)
        part = folder / (FORMAT_FILE + ".part")
        part.write_text(pixel_format + "\n", "ascii")
        os.replace(part, folder / FORMAT_FILE)
    except OSError as e:
        LOG.info("the frames' format could not be kept for taslation doctor: %s", e)


def _note_format(pixel_format: str) -> None:
    """(a session's thread, before a pipeline's first frame is delivered) The format its source negotiated: in
    `source_format`, in the log where it changed, kept for doctor."""
    global _format, _format_noted
    if _format_noted and pixel_format == _format:
        return
    _format, _format_noted = pixel_format, True
    why = _no_alpha
    LOG.info("the shared window's frames: %s - %s%s", pixel_format or "(format not told)", alpha_line(pixel_format),
             f" (the compositor sends no format with an alpha: {why})" if why else "")
    _keep_format(pixel_format)


def _refuse_alpha(why: str) -> None:
    """(a session's thread) The share's compositor sends no format with an alpha: its next pipelines take its own."""
    global _no_alpha
    with _share_lock:
        _no_alpha = why or "no reason given"
    LOG.info("the shared window's stream gave no format with an alpha (%s): its own format is taken", why)


def renew(hwnd: int = SHARED_WINDOW) -> bool:
    """The running session's pipeline made anew on the share in use, the session going on (see the module), and its
    first frame waited for by `latest` as a session's first (`again`): whether there was one. Never on a timer - a
    still window sends no frame, by design -: the person's Translate asks for it (`capture.frames_anew`), the way out
    where a compositor sends a running stream no frame of a turned page, and the tests where one does so
    (docs/DEVELOPMENT.md)."""
    with _lock:
        session = _session
    if session is None or session.hwnd != hwnd or session.ended:
        return False
    session.again()
    session.renew()
    return True


def renewals(why: str | None = None, had_frames: bool | None = None) -> int:
    """How many pipelines were made anew on a share in this process: for *why* (NO_FIRST_FRAME, NO_ALPHA, ASKED, CUT)
    or for every why; of those that had taken a frame (*had_frames* True: by the rules, only one asked for or made for
    a cut), of those that had taken none (False), or of all (None)."""
    with _share_lock:
        return sum(n for (made_why, had), n in _renewals.items()
                   if (why is None or made_why == why) and (had_frames is None or had == had_frames))


def shared() -> portal.Shared | None:
    """What the portal told of the share in use - the stream's size and place where it tells them -; None for none."""
    with _share_lock:
        return _shared if _state == SHARING else None


def asking_both() -> bool:
    """Whether the dialog up asks for the screen as well as the window (`portal.ScreenCast.both`)."""
    with _share_lock:
        source = _source
    return bool(getattr(source, "both", False))


def share_screen() -> bool:
    """(the person's asking: the viewer chosen again while it is shared and not on show) The screen it is on shared as
    well, in a session of its own (`screen.ask`: the desktop's dialog), where the window was shared without one and
    the portal can share one: whether it was asked."""
    if sharing()[0] != SHARING:
        return False
    return screen.ask()


def share_again() -> None:
    """(the person's asking) A new share: the one before dropped by the next session's thread, which asks the portal
    again - the dialog, or none where a kept token is taken -, whatever ended the one before."""
    global _fresh, _restarted
    screen.end()
    with _share_lock:
        _fresh = True
    _set_state(IDLE)
    with _lock:
        _restarted = None
        session = _session
    if session is not None and session.ended:  # (the next look starts one at once: no RETRY_S to wait for)
        session.ended_at = float("-inf")


def forget_share() -> bool:
    """The kept restore tokens dropped - the window's share's and the screen's own session's (`portal.forget_token`):
    the next share asks the person in the dialog."""
    return portal.forget_token(_state_dir())


def _take_source() -> Any:
    """(a session's thread) The share's source to use: the one in use, or a new one (`SOURCE`)."""
    global _source, _fresh
    with _share_lock:
        old, fresh = _source, _fresh
        _fresh = False
    if fresh and old is not None:
        screen.end()
        old.close()
        old = None
    if old is None:
        old = SOURCE()
    with _share_lock:
        _source = old
    return old


def close_share() -> None:
    """The share ended and let go (the portal's session closed): at exit, after the session's thread has ended."""
    global _source, _shared
    screen.end()
    with _share_lock:
        source, _source, _shared = _source, None, None
    if source is not None:
        source.close()


class _Session(onesession.Session):
    """The frames of the shared window, kept by a daemon thread (see the module); counted on from *seq*."""

    def __init__(self, hwnd: int, seq: int = 0):
        self._poke = threading.Event()  # (what makes the thread look at once: `again`, `wake`, `close`)
        self._now = False  # (a frame asked for now: `again`)
        self._renew = ""  # (the pipeline to be made anew now, and why: ASKED by `renew`, CUT by `_cut`)
        self._renewed = (NO_FIRST_FRAME, False)  # (why the last pipeline was made anew, whether it had a frame)
        self._whole: tuple[tuple[int, int], place.Box] | None = None  # (the last frame handed on: its size, drawn box)
        self.cuts = 0  # (the window frames held as drawn cut by the frame's edge: `_cut`)
        super().__init__(hwnd, None, seq)
        self._thread.name = "wayland-stream"

    def _run(self) -> None:
        try:
            self.error = self._watch()
        except Exception as e:  # noqa: BLE001 - whatever ends it, the session ends and says why
            self.error = str(e) or type(e).__name__
        self._ended()

    def _watch(self) -> str:
        """The session (see the module) until it is stopped (""), or why it ended."""
        global _shared, _format, _format_noted, _share_of, _no_alpha, _fd_taken
        source = _take_source()
        if not (source.shared is not None and not source.closed()):
            _set_state(ASKING)
        try:
            got = source.start(stop=self._stop.is_set)
        except portal.Refused as e:
            if self._stop.is_set():
                _set_state(IDLE)
                return ""
            _set_state(DECLINED if e.why == portal.DECLINED else REFUSED, e.why)
            return f"no window shared ({e})"
        with _share_lock:
            _shared = got
            new = _share_of is not got
            if new:  # (a new share: its format and its compositor's alpha learnt anew)
                _share_of, _no_alpha, _fd_taken, _format, _format_noted = got, "", False, "", False
        _set_state(SHARING)
        if new:  # (the screen of the same dialog read, or the screen's own session restored)
            screen.begin(got, source)
        while not self._stop.is_set():
            alpha = not _no_alpha
            fd, own = _connection(source, got)
            try:
                pipeline = gst.Pipeline(got.node, fd, alpha=alpha)
            except gst.GstUnavailable as e:
                _close_fd(fd, own)
                if alpha:  # (the pipeline asking for an alpha not made: the one taking the compositor's format)
                    _refuse_alpha(str(e))
                    continue
                return str(e)
            try:
                why = self._follow(pipeline, source, alpha)
            finally:
                pipeline.close()
                _close_fd(fd, own)
            if why != RENEW:
                return why
            with _share_lock:
                _renewals[self._renewed] = _renewals.get(self._renewed, 0) + 1
        return ""

    def _follow(self, pipeline: gst.Pipeline, source: Any, alpha: bool) -> str:
        """The stream's frames taken (see the module) until the session is stopped (""), the share ends or the
        pipeline does (why), or the pipeline is to be made anew (RENEW: no first frame, the alpha it asked for not sent,
        or asked - why, and whether it had taken a frame, in ``_renewed``)."""
        made_at = time.monotonic()
        taken_at, checked_at, last_at = float("-inf"), made_at, None  # (last_at: the newest frame's; None: none yet)
        told = False

        def take(bgra: Any) -> None:
            nonlocal told
            if not told:  # (the format before the frame: `source_format` holds it when the frame is judged)
                told = True
                _note_format(getattr(pipeline, "source_format", lambda: "")() or "")
            if self._cut(bgra, first=last_at is None):
                return  # (held: the pipeline made anew, the last frame handed on still the newest)
            screen.window_frame(bgra)  # (before it is handed on: a frame of another size loses the place first)
            self._arrived(bgra)

        while not self._stop.is_set():
            if self._renew:
                self._renewed, self._renew = (self._renew, last_at is not None), ""
                return RENEW
            if self._now:
                self._now, taken_at = False, float("-inf")
            now = time.monotonic()
            wait = taken_at + _update_ms / 1000 - now
            if wait > 0:
                self._poke.wait(min(wait, CHECK_S))
                self._poke.clear()
                continue
            if pipeline.pull(CHECK_S, take):
                taken_at = last_at = time.monotonic()
            now = time.monotonic()
            if now - checked_at < CHECK_S:
                continue
            checked_at = now
            why = pipeline.ended()
            if source.closed() or (why and _closed_soon(source)):
                _set_state(STOPPED)
                screen.end()
                return "the window is no longer shared"
            if alpha and last_at is None and (why or (now - made_at >= NEGOTIATE_S and not _negotiated(pipeline))):
                _refuse_alpha(why or f"no format negotiated within {NEGOTIATE_S:g} s")
                self._renewed = (NO_ALPHA, False)
                return RENEW
            if why:
                return why
            first_s = ASKED_FIRST_FRAME_S if self._renewed[0] in (ASKED, CUT) else FIRST_FRAME_S  # (why it was made)
            if last_at is None and now - made_at >= first_s:
                self._renewed = (NO_FIRST_FRAME, False)
                return RENEW
        return ""

    def wake(self) -> None:
        """The thread made to look at once (a new update interval, a frame asked for, Stop)."""
        self._poke.set()

    def renew(self, why: str = ASKED) -> None:
        """The pipeline made anew at the thread's next look (the module's `renew`; `_cut`)."""
        self._renew = why
        self.wake()

    def _cut(self, bgra: Any, first: bool) -> bool:
        """(the session's thread, a frame as it comes) Whether the window frame *bgra* is held as drawn cut by the
        frame's edge (see the module: `place.cut_by_edge` against the last frame handed on of the same size, frames
        with an alpha alone): the pipeline made anew then, its first frame waited for by `latest` (`again`, as
        Translate's `renew`). A pipeline's *first* frame is handed on whatever it is: the compositor's own picture of
        the window to a new consumer."""
        if not carries_alpha(_format) or getattr(bgra, "ndim", 0) != 3 or bgra.shape[2] < 4:
            self._whole = None
            return False
        size = (int(bgra.shape[1]), int(bgra.shape[0]))
        whole = self._whole
        if whole is not None and whole[0] == size and place.drawn_holds(bgra, True, whole[1]):
            return False  # (the drawn box of before: whole as that frame was)
        box = place.drawn_box(bgra, True)
        if box is None:
            return False  # (nothing of the window drawn: handed on, the place's tracker says so)
        if not first and whole is not None and whole[0] == size and place.cut_by_edge(whole[1], box, size):
            self.cuts += 1
            LOG.info("a window frame drawn cut by the frame's edge (its drawn part %s where the last frame's was %s, "
                     "in %d x %d): held, the stream made anew", box, whole[1], *size)
            self.again()
            self.renew(CUT)
            return True
        self._whole = (size, box)
        return False

    def again(self) -> None:
        """The next frame taken as soon as it comes, whatever the update interval (`restart`); `latest` waits for it
        as for a session's first."""
        with self._changed:
            self._wanted = (time.monotonic(), self._seq)
            self._now = True
        self.wake()


def _negotiated(pipeline: Any) -> bool:
    """Whether the pipeline's source has negotiated a format with the compositor (a stand-in without the question:
    yes)."""
    ask = getattr(pipeline, "source_format", None)
    return True if ask is None else bool(ask())


def _connection(source: Any, got: portal.Shared) -> tuple[int, bool]:
    """(a session's thread) The PipeWire connection for the share's next pipeline: the share's own for its first, a
    new one of the source's for each after it (`portal.ScreenCast.remote`; the share's own where it makes none), and
    whether it is the pipeline's own to close (`_close_fd`)."""
    global _fd_taken
    with _share_lock:
        first, _fd_taken = not _fd_taken, True
    remote = getattr(source, "remote", None)
    if got.fd < 0 or first or remote is None:
        return got.fd, False
    try:
        return int(remote()), True
    except (portal.Refused, OSError) as e:
        LOG.info("no new PipeWire connection for the shared window (%s): the share's own is used again", e)
        return got.fd, False


def _close_fd(fd: int, own: bool) -> None:
    if own and fd >= 0:
        try:
            os.close(fd)
        except OSError:
            pass


def _closed_soon(source: Any) -> bool:
    """Whether the share's end is told within CLOSED_WAIT_S."""
    end = time.monotonic() + CLOSED_WAIT_S
    while not source.closed():
        if time.monotonic() >= end:
            return False
        time.sleep(0.05)
    return True


_lock = threading.Lock()
_session: _Session | None = None
_restarted: tuple[int, tuple[int, int]] | None = None  # the window and its size a frame was last asked anew for
_why = ""  # why there can be no session (`route`)


def _available() -> bool:
    """Whether a session can run now: the share not stopped, declined or refused (`sharing`), and GStreamer with its
    PipeWire source on the system; `_why` says why not."""
    global _why
    state, why = sharing()
    if state in WAITING:
        _why = {STOPPED: "the window is no longer shared", DECLINED: "the person did not share a window"}.get(
            state, f"no window can be shared ({why})")
        return False
    lacking = gst.missing()
    elements = [name for name in lacking if name in gst.ELEMENTS]
    _why = (f"GStreamer's {', '.join(elements)} missing" if elements else lacking[0]) if lacking else ""
    return not lacking


# the module's functions over its one session, the same as X11's and macOS's (`capture.onesession`)
_one = onesession.OneSession(sys.modules[__name__])
_session_for, latest, restart, fitted, close = _one.session_for, _one.latest, _one.restart, _one.fitted, _one.close
count, same_count, changed_at, arrived, live = _one.count, _one.same_count, _one.changed_at, _one.arrived, _one.live
peek, secure, last_change, route = _one.peek, _one.secure, _one.last_change, _one.route
set_update_ms, update_ms = _one.set_update_ms, _one.update_ms


def _shutdown() -> None:
    close(wait=True)
    close_share()


atexit.register(_shutdown)
