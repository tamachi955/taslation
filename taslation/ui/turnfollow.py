"""Following the page turns by the reader's keys and wheel (``follow_turns = "keys"``, the default; "frames" is the
following of `ui.live` as it was, kept until the owner has confirmed this one on the real viewer - it will be removed
then, with what only it needs: the catch on sight, the held-time rules of `backlog`, the recheck and the retake).
TASlation sends the viewer nothing - no key, no click -: the viewer turns its page at the reader's key as ever, and
TASlation sees the key and the click first (`capture.turnkeys`).

* A TURN (a turn key with the viewer in front, a wheel tick over it: `turnkeys.TurnKeys.on_input`; a click of the left
  button on it, pressed and let go within DRAG_PX: `on_press`, `on_release`) secures the capture's newest frame by
  reference in the hooks' callback (`wgc.secure`) - the page the reader leaves, as it was on show the moment the key
  (the button) went down -, asks the graphics card's wake for the page to come (`_wake_gpu`: `gpuwake`,
  ``wake_gpu``; with no input to see, a picture whose job waits - a soft first one held, one started once settled -
  asks it) and wakes the Tk thread. The following also starts the card's keep-warm and tells it whether the viewer is
  in front and what the work behind the reader does (`_wake_gpu_ready`, `_viewer_in_front`). The page is left only
  once the viewer has drawn another picture after the input (`Leave`, carried out at the first frame of bytes of its
  own after it, `_turns_leave`): a key at the last page, one the viewer ignores, a click that turns nothing, brings no
  such frame, and the page stays as it is -
  its job goes on, its lettering stays, nothing is read again. A changed frame that comes page_turn_wait_ms or more
  after the input is no answer to it (``no_change``), nor is a picture of the page on show (`Leave.upto`): its sharper
  picture (the viewer finishing the page the reader leaves) or one no further than another page on the thumbnail (a
  mark the viewer lays over it; once the viewer's fact is known, one alike in shape as well). Then, of the page left:
  nothing when it was done (lettered on show, or wholly from the cache); its page job, when one runs on it, confirmed
  at once if its frame was not yet
  - the frame the turn secured is the very picture the job reads - and cancelled as a turned page (`turn_away`): the
  backlog catches it for good from what the job read or its frame (`backlog.Tracking`: the ordinary path, never on
  sight); a page with no job on it - flipped past before the worker came to it - caught for good from the secured
  frame (`backlog.catch_frame`, on a thread of its own). Refused, with a reason in the analysis log: ``moving`` (the
  picture had changed less than STILL_MS before the input: a page the viewer was still drawing), ``soft`` (a frame the
  window knows soft: on a viewer known to draw a page soft first the first picture of a page - `Shown.opens`, its soft
  one - or a frame never looked at; before the fact is known, one that looks soft on a viewer seen to draw soft
  first, `_looks_soft`), ``no_frame`` (none secured), the caps (``caps``, the backlog's). Nothing judges how long the
  page was held.
  The lettering of the page left is hidden by the see-through window at the first frame showing another page, by its
  own rule, as ever.
* A changed frame (`wgc.add_change_listener`: a frame of bytes of its own, never the 43 a second of the very bytes of
  the one before a still viewer presents) wakes the Tk thread once (`Waker`: coalesced), which captures it
  (`_turns_frame`). The same picture as the page on show (no further than SAME_PICTURE on the thumbnail, none sharper:
  the pointer, a hover) changes nothing but tells the page's gate so. Another picture is a page opened: its job is
  started at once on that frame (with a gate, `pipeline.PageGate`: what it stores lasts once the frame is confirmed;
  a page the cache holds whole is drawn from the cache at once, as `ui.live`'s take at once), and ONE one-shot timer is
  armed: KEEP_SETTLES times settle_ms after the frame came, with no changed frame since, the frame is confirmed
  (`_turns_settled`) and what the job stores lasts; a changed frame before that drops the job and starts the page
  again on the new picture, the timer armed anew. The job never waits for a look: its gate asks the capture in memory
  whether another picture came since its frame (`PageGate.still`). A picture of another page while a confirmed job
  runs with no turn input (a slide, a page the viewer turned by itself) cancels that job once it has stayed
  LEFT_PAGE_MS (one one-shot timer; back on the job's page before that, nothing), as `ui.live` does - never while the
  button is held in the viewer (a page dragged along with the pointer) nor before the viewer has answered its release
  (RELEASE_ANSWER_MS at most): no picture of that time is a page at rest, none is started (`_turns_unanswered`).
* THE VIEWER'S ONE FACT (`TurnState.soft_first`): whether it draws a page soft first. Until it is known, each changed
  picture is judged against the page on show by its thumbnail, its fine detail and its crispness (`_turns_judged`): a
  picture that shows the page sharper (`frames.sharper`, no further than another page on the thumbnail; or further on a
  page of fine tones, whose soft picture has them lighter or darker, with the page's shapes where they were and its
  edges crisper: `_turns_sharper_apart`) is the viewer's soft first picture made sharp - after the page's confirmation
  it is read anew from it (`_turns_sharper`: the soft job's confirmation taken back or what it stored dropped) -, and it
  teaches the fact: soft first (`_turns_learn`; `_drew_soft` as well). LEARN_PLAIN_TURNS turns answered by a page that
  settled with no sharper picture of it teach the other (`_turns_settled`). The fact is kept for the viewer's window for
  the session (another viewer chosen learns it anew, `_turns_watch`; nothing is saved). Once it is known, the turn
  inputs are the page boundaries and no picture is judged (`_turns_known`): a picture has its thumbnail alone - the live
  view's own, made anyway - and comparisons of it, which cost nothing. Between two inputs a changed picture is the page
  on show: before its confirmation the page started anew on it, its job dropped; after an input the first picture that
  is no picture of the page on show (SAME_PICTURE, no further than another page on the thumbnail, or alike in shape: the
  viewer finishing the page left, a mark over it) is the input's answer - the page left, the next one started at once;
  on a viewer that draws soft first its first picture is its soft one (`Shown.opens`): held, never read nor confirmed by
  a turn, until the page's next picture comes (started at once on it; one the same on the thumbnail as well when its
  fine detail says it is the sharp one - line art drawn soft keeps its means -, `_turns_opener_sharper`, OPENER_LOOKS of
  them at most) or it has settled. Its late sharp picture of the page left, should it come after the input, is the page
  anew by the rule before (nothing wrong lasts: the next picture takes its place). After the page's confirmation with no
  input since, a picture of it is the one comparison by fine detail left for a page at rest
  (`_turns_after_confirmation`): the page come sharper is read anew (READ_SHARPER_ANEW, the one switch), a picture alike
  in shape that is no sharper one is another page (its job given LEFT_PAGE_MS), anything else nothing. A viewer known
  not to draw soft first has a picture of the page come before its confirmation looked at for being sharper all the same
  (`_turns_insure`): the first page come sharper turns the fact.
* Nothing polls the viewer's frames: no frame count is looked at, no capture is made but for a changed frame, a look
  asked for (TASlation or the viewer back in front, the viewer's window moved or renamed, the capture area changed, a
  page waiting for the worker or the models, F5's own capture) and the secured frame cut to the client area where the
  window had not captured that picture itself. The heartbeat of `ui.live` goes on taking Windows' notes of the
  windows (`_take_notes`, every FOLLOW_STEP_MS), which come on the Tk thread and cannot wake it otherwise; the window's
  event pump takes a wake that did not reach it (`pump`). While another program is in front, a changed frame waits
  for the viewer or TASlation to come back (as `ui.live`'s "other"); one of a viewer showing another tab (or
  minimised), or whose capture failed, is passed - nothing of it read - until a look of its own (the book's tab back,
  the failed capture's retry): no wake at every tick of the event pump meanwhile (`_turns_passed`).

Everything here runs on the Tk thread but `TurnKeys.on_input` (the hooks' thread), the change listener and the
`Waker`'s wake (the capture's thread, any thread), `PageGate.still` (the worker) and the catch of a frame with no job
(`backlog.catch_frame`, a thread of its own). No page image is kept beyond what is shown and read: a turn holds one
frame by reference until its page is left or let go, the catch with no job converts it once for the backlog, whose
caps apply."""

from __future__ import annotations

import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from PIL import Image

from .. import analysis
from ..capture import CaptureError, captured_frame, frame_image, window_exists, window_minimised, window_pid
from ..capture import keys as _keys
from ..capture import stream as wgc
from ..frames import ALIKE, PAGE_SHARP_SHARE, alike, frames_differ, sharper
from ..pipeline import PageGate
from . import seethrough
from .constants import FOLLOW_STEP_MS
from .live import (KEEP_SETTLES, LEFT_PAGE_MS, RELEASE_ANSWER_MS, SAME_PICTURE, _crisp, _detail, _facts, _thumb,
                   fact_costs)

log = logging.getLogger(__name__)
Hooks, Turn, TurnKeys = _keys.Hooks, _keys.Turn, _keys.TurnKeys  # (the system's: `capture.keys`)

# A turn whose picture changed less than this before the input leaves no page to catch ("moving"): the viewer was still
# drawing it. Three refreshes of a 60 Hz screen, as `backlog.HELD_AT_LEAST_MS`: a turn's animation draws a frame at
# every refresh, and the capture sends one every FAST_UPDATE_MS (16) at the most while the lettering lies over the
# viewer, so a picture that stood three of them is one the viewer stopped at, while one 16-33 ms old is a step of a
# slide (an owner's viewer drew its turns' frames 16-17 ms apart).
STILL_MS = 50
WAKE_EVENT = "<<TaslationTurns>>"
CATCHES_WAITING = 4  # catches of frames with no job (`backlog.catch_frame`) waiting at the most; more are refused
# The viewer's one fact (`TurnState.soft_first`), learnt once (`_turns_learn`). That it draws a page soft first takes
# two pictures: a page's soft one and its sharp one after it (judged as ever: `_turns_judged`), at the first turn to a
# page the viewer had not ready (the stand-in's soft-first mode: the first turn). That it does NOT takes so many turns
# answered by a page that settled with no sharper picture of it - one picture each: a viewer that never draws a
# sharper picture of a page cannot show it in fewer -, room for the pages a viewer that draws soft first had ready
# and drew sharp at once; a fact learnt wrong this way is turned by the first page come sharper (`_turns_insure`)
LEARN_PLAIN_TURNS = 5
# A picture of the page on show come sharper after its confirmation, with no turn input since (a viewer's soft picture
# made sharp later than the window took the soft one for the page), is read anew from it at once; False: only F5
# reads it again (the owner's choice to come). The one switch for it (`_turns_after_confirmation`)
READ_SHARPER_ANEW = True
# On a viewer known to draw a page soft first, a page's first picture (its soft one) has so many of its next pictures
# that are the same picture on the thumbnail looked at for being its sharp one by their fine detail
# (`_turns_opener_sharper`): a page of line art drawn soft keeps its means, and its sharp picture can lie within
# SAME_PICTURE of the soft one. The pointer moved over a page is the rest: nothing worked out for it after these
OPENER_LOOKS = 3


@dataclass
class Shown:
    """The picture the following holds as the viewer's page (`_turns_new`): its capture as the window reads it, its
    thumbnail and fine detail (None: not worked out - once the viewer's fact is known a picture has its thumbnail
    alone, `_shown_detail`), the count of the capture's change it was cut from (*first*) and the newest change found
    to be the same picture since (*change*; None for both: not known - not the compositor's capture), when it came
    (*came*: the frame's arrival, else the look's moment) and what became of it."""

    image: Image.Image
    thumb: np.ndarray
    detail: np.ndarray | None
    first: int | None
    change: int | None
    came: float
    gate: PageGate | None = None
    started: bool = False  # a page job started on it
    cached: bool = False  # ... drawn wholly from the cache (taken at once)
    complete: bool = False  # ... in translator mode: completed from its frame once it has settled
    waiting: bool = False  # waits for the worker or the models (`_queue`: the look once they are free starts it)
    later: bool = False  # started once settled (no early start: the first page of a viewer, a book to name, ...)
    held_soft: bool = False  # looks soft on a viewer seen to draw soft first: started once settled, its gate soft
    held: bool = False  # the button held in the viewer: started once let go, answered and settled
    settled: bool = False  # its settle timer fired with no changed frame since
    answer: bool = False  # a turn input's answer (or a picture of its page before it settled): the fact learnt by it
    opens: bool = False  # (the viewer's fact known) a page's first picture: its soft one on a viewer drawing soft first
    looked: int = 0  # ... its next pictures within SAME_PICTURE looked at for being its sharp one (`_turns_known`)
    auto_last: Any = None  # (what the window held before it was taken: put back when it is dropped)
    candidate: Any = None
    # (the page's soft picture it came sharper than once that one was confirmed, `_turns_sharper`: what the job on it
    # stored anew is dropped from the cache before this one is read, `ui.live._forget_soft_job`)
    forget: Image.Image | None = None


@dataclass
class Leave:
    """A turn input whose page is not left yet (see the module's notes): the first input's kind and key, when, the
    frame it secured (`wgc.Held`), how long the picture had stood still by then, the inputs merged into it (keys
    repeated with no other picture between) and the newest change found to be a picture of the page on show since
    (*upto*: its sharper picture - the viewer finishing the page the reader leaves -, or one no further than another
    page on the thumbnail: no answer to the input)."""

    by: str
    key: str
    at: float
    held: Any
    still_ms: float | None
    inputs: int = 1
    upto: int = 0

    @property
    def change(self) -> int:
        return int(getattr(self.held, "change", 0) or 0)

    @property
    def through(self) -> int:
        """The newest change that is still the page the input secured: a later one is the viewer's answer."""
        return max(self.change, self.upto)


class Waker:
    """A thread of its own that wakes the Tk thread for the following of the turns: `wake` (any thread - the hooks',
    the capture's - and never waiting) sets an event; the thread then generates WAKE_EVENT on the window, once for any
    number of wakes since the last (``event_generate`` with when="tail": Tcl, built with threads, hands the call to the
    Tk thread's event loop, and this thread waits for it - which neither the hooks' callback nor the capture may do).
    A wake that cannot reach it (the event loop not running yet, the window closing) is taken by the window's event
    pump (`pump`)."""

    def __init__(self, widget: Any, sequence: str = WAKE_EVENT) -> None:
        self.widget = widget
        self.sequence = sequence
        self.wakes = 0
        self.sent = 0
        self.failed = 0
        self._event = threading.Event()
        self._stop = False
        self._thread = threading.Thread(target=self._run, name="taslation-turn-wake", daemon=True)
        self._thread.start()

    def wake(self) -> None:
        self.wakes += 1
        self._event.set()

    def _run(self) -> None:
        while True:
            self._event.wait()
            if self._stop:
                return
            self._event.clear()
            try:
                self.widget.event_generate(self.sequence, when="tail")
                self.sent += 1
            except Exception:  # noqa: BLE001 - the event pump takes it (`pump`)
                self.failed += 1
                if self._stop:
                    return
                time.sleep(0.05)

    def stop(self) -> None:
        """The thread ends (never waited for: it may be waiting for the Tk thread)."""
        self._stop = True
        self._event.set()


@dataclass
class TurnState:
    """The following of the turns of one window (`TurnFollowMixin._turns_begin`)."""

    keys: TurnKeys
    hooks: Hooks | None = None
    waker: Waker | None = None
    hwnd: int = 0  # the viewer followed
    on: bool = True
    shown: Shown | None = None
    job_shown: Shown | None = None  # the picture the running page job reads, while another is on show
    leave: Leave | None = None
    settle_job: str | None = None
    left_job: str | None = None
    leave_job: str | None = None  # (the waiting turn let go page_turn_wait_ms after its input: `_turns_leave_due`)
    seen_change: int = 0  # the newest change of the capture handled
    deferred: bool = False  # a changed frame came while another program was in front
    revived_at: float | None = None  # the last look for a capture session of the viewer that had ended (`_turns_beat`)
    # the last moment the button was seen held down in the viewer, until the viewer answered its release with another
    # picture (`_turns_held`, `_turns_unanswered`)
    held_at: float | None = None
    # the viewer's one fact: whether it draws a page soft first (None: not known yet - each picture judged), learnt
    # once for the session (`_turns_learn`), and the turns answered by a page that settled with no sharper picture
    soft_first: bool | None = None
    plain_turns: int = 0
    counts: dict[str, float] = field(default_factory=dict)  # (the analysis log's: `TurnFollowMixin._turns_counters`)
    catcher: ThreadPoolExecutor | None = None
    catching: int = 0  # catches of frames with no job waiting or under way
    catch_lock: threading.Lock = field(default_factory=threading.Lock)


def _count(t: TurnState, key: str, n: float = 1) -> None:
    t.counts[key] = t.counts.get(key, 0) + n


def pump(window: Any) -> None:
    """(the window's event pump, `JobsMixin._poll_events`) What a wake that did not reach the Tk thread left due: turns
    queued, a changed frame not handled. Nothing while the following of the turns is off."""
    t = getattr(window, "_turn_state", None)
    if t is None or not t.on:
        return
    change = wgc.last_change(t.hwnd) if t.hwnd else None
    if t.keys.due() or (change is not None and change[0] > t.seen_change):
        _count(t, "pumped")
        window._turns_wake()


class TurnFollowMixin:
    """The following of the turns (see the module's notes). A part of `app.App`; `ui.live` hands over to it while it
    is on (`_turn_state`: its heartbeat, its looks and its viewer chosen)."""

    # ------------------------------------------------------------------ on and off
    def _turns_wanted(self) -> bool:
        """Whether the settings ask for the following of the turns (``follow_turns``)."""
        return str(getattr(self.settings, "follow_turns", "keys") or "keys") == "keys"

    def _turns_begin(self) -> bool:
        """The following of the turns started (`ui.live`'s follower, with follow = "events"): the change listener,
        the waker, the hooks (the `keys` service's: Windows' low-level hooks, X11's grabs; they need the compositor's
        capture - without it, PrintWindow or XGetImage, the following stays `ui.live`'s by frames). Whether it is
        on."""
        if getattr(self, "_turn_state", None) is not None:
            return self._turn_state.on
        if not self._turns_wanted() or not wgc.route() == wgc.ROUTE:
            return False
        keys = TurnKeys(secure=self._turns_secure, on_turn=lambda turn: self._wake_gpu(str(turn.by)))
        t = self._turn_state = TurnState(keys)
        self._wake_gpu_ready()
        try:
            self.bind(WAKE_EVENT, lambda _e: self._turns_wake(), add="+")
        except Exception:  # noqa: BLE001 - (the event pump takes the wakes)
            pass
        t.waker = Waker(self)
        keys.wake = t.waker.wake
        self._turns_watch(self.selected.hwnd if getattr(self, "selected", None) is not None else 0)
        wgc.add_change_listener(self._turns_on_frame)
        me = os.getpid()
        hooks = Hooks(lambda: self._turns_hooks_wanted(me), lambda: t.keys.viewer_root, keys)
        if hasattr(hooks, "wheel_claim"):  # (Windows': a tick of the wheel over the right pane's scrolling column)
            hooks.wheel_claim = self._wheel_claim
        if hooks.start():
            t.hooks = hooks
        self._turn_hooks = hooks if t.hooks is not None else None  # (developer measuring rides on them)
        log.info("following the page turns by the reader's keys")
        return True

    def _wheel_claim(self, x: int, y: int, delta: int) -> bool:
        """(the hooks' thread, at each tick of the wheel) Whether it is the right pane's: over its column while that
        scrolls (the see-through layer's `wheel_at`, which keeps it for the Tk thread). Never raises."""
        try:
            over = getattr(self, "_see_through", None)
            claim = getattr(over, "wheel_at", None)
            return bool(claim(x, y, delta)) if claim is not None else False
        except Exception:  # noqa: BLE001 - never in the way of the wheel
            return False

    def _wake_gpu(self, by: str) -> None:
        """(the hooks' thread at a turn input; the Tk thread for a picture whose job waits) The graphics card woken for
        the page to come (`gpuwake.GpuWake.ask` of the window's pipeline: an event set, nothing waited for)."""
        wake = getattr(getattr(self, "pipeline", None), "gpu_wake", None)
        if wake is not None:
            wake.ask(by)

    def _wake_gpu_ready(self) -> None:
        """(the Tk thread, as the following begins, at its heartbeats and at each of its wakes: the pipeline is made
        once the models are loaded) The graphics card's keep-warm told what the work behind the reader's step does
        (`Backlog.doing`, "read" while its read ahead runs: no pass while any step is under way) and whether the viewer
        is in front (`_viewer_in_front`), and its thread started, with the setting "on" or "turn": the keep-warm runs
        from now on, and a turn input only sets an event. Once done, a look at three attributes."""
        wake = getattr(getattr(self, "pipeline", None), "gpu_wake", None)
        try:
            if wake is None or (wake.step_of is not None and wake.front_of is not None and wake.started()):
                return
            if wake.step_of is None:
                from ..backlog import backlog_of

                def step() -> str:  # (the wake's thread: two looks, no lock)
                    b = backlog_of(self, make=False)
                    ahead = getattr(b, "_ahead", None)
                    thread = getattr(ahead, "thread", None)
                    if thread is not None and thread.is_alive():
                        return "read"  # (the read ahead beside a translation: the layout model and the readers)
                    return str(getattr(b, "doing", "") or "")

                wake.step_of = step
            if wake.front_of is None:
                wake.front_of = self._viewer_in_front
            if wake.wanted():
                wake.start()
        except Exception:  # noqa: BLE001 - never in the way of the following: nothing kept warm then
            log.debug("the graphics card's keep-warm not made ready", exc_info=True)

    def _viewer_in_front(self) -> bool:
        """(the keep-warm's thread: a look at the window's attributes and one at the viewer's window) Whether a viewer
        is chosen and in front - the viewer's window, or one of TASlation's own over it, as Windows' notes said last
        (`ui.live.Following.owner`: "viewer" or "own") - and not minimised. A tool that tells the window the viewer is
        in front whoever is (tools/standin_e2e.py's ``--front viewer``: `ui.live.foreground_owner` answered so) has it
        in front too."""
        win = getattr(self, "selected", None)
        if win is None:
            return False
        owner = getattr(getattr(self, "_following", None), "owner", "")
        return owner in ("viewer", "own") and not window_minimised(int(getattr(win, "hwnd", 0) or 0))

    def _turns_hooks_wanted(self, me: int) -> bool:
        """(the hooks' thread) Whether the viewer's window or one of TASlation's is the foreground window."""
        t = getattr(self, "_turn_state", None)
        if t is None or not t.on:
            return False
        front = _keys.foreground_root()
        return bool(front) and (front == t.keys.viewer_root or (bool(me) and window_pid(front) == me))

    def _turns_end(self) -> None:
        """The following of the turns ended (the window closes): the hooks removed, the listener and the waker let go,
        the timers cancelled, what was held let go, the GPU's wake closed."""
        t = getattr(self, "_turn_state", None)
        if t is None or not t.on:
            return
        t.on = False
        wgc.remove_change_listener(self._turns_on_frame)
        if t.hooks is not None:
            t.hooks.stop()
        if t.waker is not None:
            t.waker.stop()
        self._turns_disarm(t)
        self._turns_cancel(t, "leave_job")
        t.leave = t.shown = t.job_shown = None
        if t.catcher is not None:
            t.catcher.shutdown(wait=False)
        wake = getattr(getattr(self, "pipeline", None), "gpu_wake", None)
        if wake is not None:  # (no wake from now on: the one under way stops before its next pass, `gpuwake`)
            wake.close()

    def _turns_watch(self, hwnd: int) -> None:
        """The viewer *hwnd* (0: none) followed from now on: what was held of the one before let go, its top-level
        window given to the hooks, which look again at whether they are wanted."""
        t = self._turn_state
        if int(hwnd or 0) != t.hwnd:
            t.soft_first, t.plain_turns = None, 0  # (another viewer: its fact learnt anew)
        t.hwnd = int(hwnd or 0)
        t.keys.viewer_root = _keys.root_of(t.hwnd) if t.hwnd else 0
        self._turns_disarm(t)
        self._turns_cancel(t, "leave_job")
        t.shown = t.job_shown = t.leave = None
        change = wgc.last_change(t.hwnd) if t.hwnd else None
        t.seen_change = 0 if change is None else change[0] - 1  # (the frame there is now: handled at the first look)
        if t.hooks is not None:
            t.hooks.refresh()

    def _turns_secure(self) -> Any:
        """(the hooks' thread) The capture's newest frame of the viewer followed, by reference (`wgc.secure`)."""
        t = getattr(self, "_turn_state", None)
        return wgc.secure(t.hwnd) if t is not None and t.hwnd else None

    def _turns_on_frame(self, hwnd: int, _seq: int) -> None:
        """(the capture's thread) A frame of bytes of its own came: the Tk thread woken, for the viewer followed."""
        t = getattr(self, "_turn_state", None)
        if t is not None and t.on and hwnd == t.hwnd and t.waker is not None:
            t.waker.wake()

    def _turns_counters(self) -> dict[str, float]:
        """What the following of the turns did and cost so far (numbers: `ui.measure`'s ``follow`` counts): the wakes,
        looks, captures and comparisons, the pictures opened, the confirmations and drops, the turns and their leaves
        by outcome, the picture facts the window worked out on the Tk thread and their ms (``facts_*``,
        `ui.live.fact_costs`: the frames' looks, thumbnails, fine detail, crispness and page units), the hooks'
        callback's calls and times (`TurnKeys.counters`), their installs and the frame bytes a turn held at the
        most."""
        t = getattr(self, "_turn_state", None)
        if t is None:
            return {}
        out = {k: float(v) for k, v in t.counts.items()}
        out.update({f"facts_{k}": v for k, v in fact_costs(self).items()})
        out.update({f"keys_{k}": float(v) for k, v in t.keys.counters().items()})
        wake = getattr(getattr(self, "pipeline", None), "gpu_wake", None)
        if wake is not None:  # (the GPU's wakes at the turns: `gpuwake.GpuWake.counters`)
            out.update({f"gpu_wake_{k}": v for k, v in wake.counters().items()})
        if t.waker is not None:
            out.update({"woken": float(t.waker.wakes), "wake_events": float(t.waker.sent),
                        "wake_failed": float(t.waker.failed)})
        if t.hooks is not None:
            out.update({"hook_installs": float(t.hooks.installs), "hook_notices": float(t.hooks.notices),
                        "hook_refused": float(t.hooks.refused)})
        return out

    # ------------------------------------------------------------------ the wake
    def _turns_wake(self) -> None:
        """(the Tk thread) The turns queued since the last wake taken in, then a changed frame handled - in that order:
        the page a turn leaves is left before the new picture is worked out (`_turns_frame`)."""
        t = getattr(self, "_turn_state", None)
        if t is None or not t.on:
            return
        _count(t, "wakes")
        self._wake_gpu_ready()
        try:
            for turn in t.keys.take():
                self._turns_input(turn)
            self._turns_frame()
        except Exception:  # noqa: BLE001 - never stop the window: the next wake goes on
            log.debug("the following of the turns failed at a wake", exc_info=True)

    def _turns_look(self) -> None:
        """A look asked for (`ui.live`'s heartbeat, `_tick`: TASlation or the viewer back in front, the viewer's
        window moved or renamed, the capture area changed, a page that waited for the worker or the models): the
        viewer captured now, as a changed frame is."""
        t = getattr(self, "_turn_state", None)
        if t is None or not t.on:
            return
        for turn in t.keys.take():
            self._turns_input(turn)
        self._turns_frame(forced=True)

    def _turns_beat(self, f: Any) -> None:
        """`ui.live`'s heartbeat with the following of the turns on (Windows' notes taken in already): a look that is
        due, or a changed frame that came while another program was in front, now that it is not. Nothing while
        another program is in front, but for a viewer just chosen (`Following.unseen`), as `ui.live.follow_decision`
        has it: its coming back to the front is a look (`_take_notes`). A capture session of the viewer that ended
        (the system closed it: no frame comes, nothing would wake the window again) or that has sent no frame yet is
        started again by a look, at most every `wgc.RETRY_S` (`wgc.live` is a look in memory); a window the compositor
        cannot capture is so looked at through PrintWindow."""
        t = self._turn_state
        now = time.monotonic()
        self._wake_gpu_ready()  # (the keep-warm started once the pipeline is there: `gpuwake`)
        if f.owner == "other" and not f.unseen:
            return
        if t.hwnd and not wgc.live(t.hwnd) and (t.revived_at is None or now - t.revived_at >= wgc.RETRY_S):
            t.revived_at = now
            _count(t, "revives")
            self._turns_look()
            return
        if f.look_at is not None and now >= f.look_at:
            f.look_at = None
            t.deferred = False
            self._turns_look()
        elif t.deferred:
            t.deferred = False
            self._turns_look()

    # ------------------------------------------------------------------ a turn
    def _turns_input(self, turn: Turn) -> None:
        """A turn input taken in: a page to leave at the first changed frame after it (`Leave`), merged into the one
        waiting when no other picture came between the two (none, or only pictures of the page on show:
        `Leave.upto`)."""
        t = self._turn_state
        _count(t, "inputs")
        _count(t, f"by_{turn.by}")
        held = turn.held
        if held is not None:
            t.counts["held_bytes_max"] = max(t.counts.get("held_bytes_max", 0), float(held.nbytes))
        leave = t.leave
        if leave is not None:
            if held is None or getattr(held, "change", 0) <= leave.through:
                leave.inputs += 1  # (no picture between: the same page left)
                return
            t.leave = None
            self._turns_leave(leave, turn.at)  # (another picture came between, not handled yet: that page left)
        t.leave = Leave(turn.by, turn.key, turn.at, held, turn.still_ms)
        self._turns_cancel(t, "leave_job")
        t.leave_job = self.after(max(1, int(self.settings.page_turn_wait_ms)), self._turns_leave_due)

    def _turns_leave_due(self) -> None:
        """page_turn_wait_ms after a turn input with no other picture since: the page stays as it is, its frame let go
        (``no_change``: a key at the last page, one the viewer ignored)."""
        t = getattr(self, "_turn_state", None)
        if t is None:
            return
        t.leave_job = None
        leave, t.leave = t.leave, None
        if leave is not None:
            self._turns_leave(leave, time.monotonic())

    def _turns_leave(self, leave: Leave, now: float) -> None:
        """The page *leave* secured is left (a changed frame came after its input): see the module's notes. Its
        ``turn`` line in the analysis log."""
        t = self._turn_state
        if t.leave is None:
            self._turns_cancel(t, "leave_job")
        facts: dict[str, Any] = {"by": leave.by, "key": leave.key, "still_ms": leave.still_ms, "inputs": leave.inputs}
        try:
            outcome = self._turns_leave_page(leave, now, facts)
        except Exception:  # noqa: BLE001 - the page is left as the new frame has it
            log.debug("the page a turn left could not be handled", exc_info=True)
            outcome = "failed"
        _count(t, f"left_{outcome}")
        analysis.write({"type": "turn", "by": leave.by, "key": leave.key, "still_ms": leave.still_ms,
                        "inputs": leave.inputs, "outcome": outcome,
                        "wait_ms": round(1000.0 * (now - leave.at), 1),
                        "held_kb": round(leave.held.nbytes / 1024) if leave.held is not None else None})

    def _turns_leave_page(self, leave: Leave, now: float, facts: dict[str, Any]) -> str:
        """`_turns_leave`'s work; what came of the page: "done", "job", "direct", or why nothing ("no_change",
        "auto_off", "no_frame", "moving", "soft")."""
        t = self._turn_state
        if now - leave.at >= self.settings.page_turn_wait_ms / 1000:
            return "no_change"  # (a picture that came long after, or none: no answer to the input)
        if not self.auto_var.get():
            return "auto_off"
        held = leave.held
        if held is None:
            return "no_frame"
        shown = t.shown
        same = (shown is not None and shown.first is not None and shown.change is not None
                and shown.first <= held.change <= shown.change)
        image = shown.image if same and shown is not None else None
        if not same:
            image = self._turns_secured_image(held)
            if image is None:
                return "no_frame"
            if shown is not None and image.size == shown.image.size:
                secured = _thumb(self, image)
                if not frames_differ(shown.thumb, secured) or (
                        alike(shown.thumb, secured) >= ALIKE if t.soft_first is not None else self._turns_sharper_apart(
                            image, secured, None, shown.image, shown.thumb, self._shown_detail(shown))):
                    same, image = True, shown.image  # (that page, as on show now: its sharper picture came since, say)
        moving = leave.still_ms is not None and leave.still_ms < STILL_MS
        if moving:
            facts["refused"] = "moving"
        if same and shown is not None:
            if shown.cached or self._job_past_its_page() or (
                    not self._page_job_runs() and self._result_on_show()):
                return "done"
            if self._page_job_runs() and (
                    (shown.gate is not None and getattr(self, "_page_gate", None) is shown.gate)
                    or self._on_job_page(shown.image)):
                return self._turns_leave_job(facts, moving)
        if moving:
            return "moving"
        if t.soft_first is True and (not same or shown is None or shown.opens):
            return "soft"  # (the page's first picture - its soft one - or a frame never looked at: nothing kept)
        if t.soft_first is None and self._draws_soft_first() and self._looks_soft(image):
            return "soft"
        return self._turns_catch(image, facts, now - (shown.came if same and shown is not None else leave.at))

    def _turns_leave_job(self, facts: dict[str, Any], moving: bool) -> str:
        """The page left has its page job running: its frame confirmed (the turn secured that very picture, or the
        sharper one of it that came since: `Leave.upto`) unless it was still moving, then the job cancelled as a turned
        page - the backlog catches it for good from what it read or its frame (`backlog.Tracking`) -; a job whose page
        is done and only waits for its confirmation shows it and goes on as a page done. (A soft picture of a viewer
        seen to draw soft first has no job before it has settled: `_turns_start`.)"""
        gate = getattr(self, "_page_gate", None)
        cancel = getattr(self, "_page_cancel", None)
        if cancel is not None:
            cancel.turn_facts = dict(facts)  # (its turned_past line's: `ui.jobs._job_translate`)
        if gate is not None and gate.state == "pending":
            if moving:
                return "moving"  # (dropped at the new picture: nothing of it lasts)
            if gate.confirm():
                _count(self._turn_state, "confirmed_by_turn")
            held = getattr(self, "_held_result", None)
            if held is not None and held.get("gate") is gate:
                self._show_held(gate)  # (done before its confirmation: a page done)
                return "done"
        f = getattr(self, "_following", None)
        if f is not None:
            f.taken = None
        self._cancel_page(turned=True)
        return "job"

    def _turns_secured_image(self, held: Any) -> Image.Image | None:
        """The frame a turn secured, as the window reads a capture: cut to the client area (`capture.frame_image`) and,
        in see-through mode, with the rows of bars painted over (`seethrough.secured_frame`). None when it is not of
        the window's size now, or is a frame to wait out (loading, half of a spread drawn)."""
        win = getattr(self, "selected", None)
        if win is None:
            return None
        image = frame_image(win.hwnd, held.frame)
        if image is None:
            return None
        t = self._turn_state
        _count(t, "secured_cut")
        if seethrough.on(self):
            try:
                read = seethrough.secured_frame(self, image, _facts(self, image))
            except Exception:  # noqa: BLE001 - read as captured
                read = image
            if read is None:
                _count(t, "secured_waits")
            return read
        return image

    def _turns_catch(self, image: Image.Image, facts: dict[str, Any], shown_s: float) -> str:
        """The page left, with no page job on it, caught for good from *image* behind the reader
        (`backlog.catch_frame`, on a thread of its own: its page units worked out there). "direct", or "busy" when
        CATCHES_WAITING are waiting already."""
        t = self._turn_state
        with t.catch_lock:
            if t.catching >= CATCHES_WAITING:
                return "busy"
            t.catching += 1
        if t.catcher is None:
            t.catcher = ThreadPoolExecutor(max_workers=1, thread_name_prefix="taslation-turn-catch")
        win = getattr(self, "selected", None)
        hwnd = getattr(win, "hwnd", None)
        from ..backlog import catch_frame

        def done() -> None:
            with t.catch_lock:
                t.catching -= 1

        def run() -> None:
            try:
                catch_frame(self, image, hwnd, dict(facts), round(1000.0 * shown_s, 1))
            finally:
                done()

        try:
            t.catcher.submit(run)
        except RuntimeError:  # (shut down: the window closes)
            done()
            return "failed"
        return "direct"

    # ------------------------------------------------------------------ a changed frame
    def _turns_frame(self, forced: bool = False) -> None:
        """A changed frame of the viewer (or, *forced*, a look asked for), captured, its thumbnail made, and worked out
        by what the window knows of the viewer (see the module's notes): judged against the page on show while its one
        fact is not known (`_turns_judged`), by the turn inputs as the boundaries once it is (`_turns_known`). Either
        way the same picture as the page on show is `_turns_same` (a turn waiting stays so - a key the viewer ignored,
        the pointer over the page -), another one `_turns_new`, before which the page a waiting turn secured is left
        (`_turns_leave`, with the window's live frame still that page's); a picture of the page on show - its sharper
        one, the viewer finishing the page the reader leaves, or a mark it lays over it - is no answer to a turn
        waiting (`Leave.upto`). Another picture with the button up is the viewer's answer to its release
        (`_turns_unanswered`). Nothing when no change came since the last handled (a wake for one handled already),
        while another program is in front (it waits: `_turns_beat`), while the viewer shows another tab or is
        minimised, after a capture that failed (these three passed: `_turns_passed`), or while the viewer stays black
        (`ui.live`'s black watch has it; once its spell is over, the frame not handled yet is taken)."""
        t = self._turn_state
        win = getattr(self, "selected", None)
        if win is None:
            return
        if win.hwnd != t.hwnd:
            self._turns_watch(win.hwnd)  # (another viewer chosen since: followed from its frame there is)
        hwnd = win.hwnd
        now = time.monotonic()
        change = wgc.last_change(hwnd)
        newest = change[0] if change is not None else None
        if not forced and (newest is None or newest <= t.seen_change):
            return
        if self._black_open():
            return
        if not window_exists(hwnd):
            self._viewer_gone()
            return
        f = self._follower()
        if f.owner == "other" and not f.unseen and not forced:
            t.deferred = True
            self._turns_passed(newest)  # (the heartbeat's look once it is not: `_turns_beat`)
            return
        if not self._viewer_shows_book(win):
            self._turns_passed(newest)  # (the book's tab back is a look: `_tab_seen`; a window restored draws anew)
            return
        _count(t, "looks")
        again = self.settings.auto_interval_ms / 1000
        try:
            image = self._capture(hwnd)
        except CaptureError as e:
            self._capture_failed(e)
            f.look_at = now + again  # (looked at again while it lasts: covered, hidden, another tab)
            self._turns_passed(newest)
            return
        _count(t, "captures")
        frame = captured_frame(hwnd)
        got = int(frame.change) if frame is not None else None
        if got is not None:
            t.seen_change = max(t.seen_change, got)
        elif newest is not None:
            t.seen_change = max(t.seen_change, newest)
        thumb = _thumb(self, image)
        if self._drew_nothing(thumb):  # (nothing drawn yet, a frame to wait out: the next changed frame tells)
            if forced:
                f.look_at = now + again
            return
        _count(t, "compares")
        if t.soft_first is None:
            self._turns_judged(image, thumb, got, now)
        else:
            self._turns_known(image, thumb, got, now)

    def _turns_came(self, image: Image.Image, now: float) -> float:
        """When the frame *image* came: the look's frame's arrival, else the look's moment, else *now*."""
        look = getattr(self, "_look_now", None)
        if look is not None and look.image is image:
            return look.came if look.came is not None else look.at
        return now

    def _turns_seen_live(self, image: Image.Image, thumb: np.ndarray) -> None:
        """The picture *image* the live frame (a turn's stops the backlog's step: `_turn_seen`)."""
        self._turn_seen(thumb)
        self._show_live(image, thumb)
        self._following.seen = thumb

    def _turns_judged(self, image: Image.Image, thumb: np.ndarray, got: int | None, now: float) -> None:
        """`_turns_frame`'s work while the viewer's one fact is not known (`TurnState.soft_first`): the picture judged
        against the page on show by its thumbnail, its fine detail and, alike in shape but further apart, its
        crispness - the same picture, the page come sharper (which teaches the window that the viewer draws a page
        soft first, `_turns_learn`), a picture of the page on show, or another (`_turns_frame`'s notes)."""
        t = self._turn_state
        detail = _detail(self, image, self._area_box(image))
        shown = t.shown
        held = self._turns_held(now)
        page = shown is not None and image.size == shown.image.size and not frames_differ(shown.thumb, thumb)
        sharp = page and shown is not None and sharper(self._shown_detail(shown), detail)
        if not page and shown is not None and self._turns_sharper_apart(
                shown.image, shown.thumb, self._shown_detail(shown), image, thumb, detail):
            page = sharp = True  # (a page of fine tones come sharper: further apart on the thumbnail, alike in shape)
            _count(t, "sharper_apart")
        if sharp and shown is not None:
            _count(t, "came_sharper")
            self._drew_soft(shown.image, image)  # (the page come sharper: this viewer draws a page soft first)
            self._turns_learn(True)
        elif page and shown is not None and not frames_differ(shown.thumb, thumb, SAME_PICTURE):
            self._turns_seen_live(image, thumb)
            self._turns_same(shown, got, now, image, thumb)
            return
        if not held:
            t.held_at = None  # (another picture with the button up: the viewer has answered its release)
        leave = t.leave
        answer = False
        if leave is not None and page and got is not None:
            leave.upto = max(leave.upto, got)  # (the page the input secured, sharper, a mark over it: no answer)
        elif leave is not None and (got is None or got > leave.through):
            t.leave = None  # (another picture after the input: the page it secured is left, before this one is had)
            self._turns_leave(leave, now)
            answer = True
        self._turns_seen_live(image, thumb)
        came = self._turns_came(image, now)
        if sharp and shown is not None and self._turns_confirmed(shown):
            if READ_SHARPER_ANEW:
                self._turns_sharper(shown, image, thumb, detail, got, came, now)
            else:
                self._turns_same(shown, got, now, image, thumb)  # (F5 reads it again)
            return
        # (a turn's answer, or a picture of the page that answered one before it settled: what the fact is learnt by)
        answer = answer or (page and shown is not None and shown.answer and not self._turns_confirmed(shown))
        self._turns_new(image, thumb, detail, got, came, now, answer=answer)

    def _turns_known(self, image: Image.Image, thumb: np.ndarray, got: int | None, now: float) -> None:
        """`_turns_frame`'s work once the viewer's one fact is known (`TurnState.soft_first`): the picture's thumbnail
        alone - the live view's own, made anyway (`_show_live`) - and comparisons of it, which cost nothing; no fine
        detail, crispness or page units are worked out for it (see the module's notes):

        * the same picture as the page on show (SAME_PICTURE: the pointer, a hover; the viewer's bars lie outside the
          steady part in see-through mode): nothing changes, a turn waiting stays (`_turns_same`) - but for the next
          pictures of a page's first one on a viewer that draws soft first, looked at by their fine detail
          (`_turns_opener_sharper`): the page's sharp picture is a picture of the page, as below;
        * a picture of the page on show - no further than another page on the thumbnail, or alike in shape (its tones
          sampled lighter or darker): no answer to a turn waiting (`Leave.upto`: the viewer finishing the page the
          reader leaves, a mark it lays over it). Before the page's confirmation it is the page anew: its job dropped
          and started on this picture; after it (`_turns_after_confirmation`) the one place its detail is looked at:
          the page come sharper read anew (READ_SHARPER_ANEW), anything else nothing;
        * another picture - after a turn input, that input's answer (the page left first, `_turns_leave`); with none,
          another page opened (a confirmed job given LEFT_PAGE_MS): the next page, started at once - on a viewer that
          draws a page soft first, its first picture is its soft one, started once another picture of it comes or it
          has settled (`_turns_start`: no request on a soft frame).

        A viewer known not to draw soft first has a picture of the page come before its confirmation looked at for
        being sharper all the same (`_turns_insure`): the fact turned if it was."""
        t = self._turn_state
        shown = t.shown
        held = self._turns_held(now)
        size = shown is not None and image.size == shown.image.size
        if size and not frames_differ(shown.thumb, thumb, SAME_PICTURE) and not (
                t.soft_first is True and shown.opens and self._turns_opener_sharper(shown, image, got)):
            self._turns_seen_live(image, thumb)
            self._turns_same(shown, got, now, image, thumb)
            return
        near = size and not frames_differ(shown.thumb, thumb)
        page = near or (size and alike(shown.thumb, thumb) >= ALIKE)
        if not held:
            t.held_at = None  # (another picture with the button up: the viewer has answered its release)
        leave = t.leave
        if leave is not None and page and got is not None:
            leave.upto = max(leave.upto, got)  # (a picture of the page the input secured: no answer to it)
        elif leave is not None and (got is None or got > leave.through):
            t.leave = None  # (another picture after the input: the page it secured is left, before this one is had)
            self._turns_leave(leave, now)
        self._turns_seen_live(image, thumb)
        came = self._turns_came(image, now)
        if page and shown is not None and self._turns_confirmed(shown):
            self._turns_after_confirmation(shown, image, thumb, near, got, came, now)
            return
        if page and shown is not None and t.soft_first is False:
            self._turns_insure(shown, image, thumb, near)
        self._turns_new(image, thumb, None, got, came, now, opens=not page)

    def _turns_after_confirmation(self, shown: Shown, image: Image.Image, thumb: np.ndarray, near: bool,
                                  got: int | None, came: float, now: float) -> None:
        """(the viewer's fact known) A picture of the page on show after its confirmation: the one place a picture's
        fine detail is worked out on the normal path. The page come sharper - a viewer's soft picture made sharp later
        than the window took the soft one for the page - is read anew (`_turns_sharper`; READ_SHARPER_ANEW, else F5
        reads it), and the viewer is known to draw soft first; a picture alike in shape further than another page that
        is no sharper one of it is another page (`_turns_new`, its job given LEFT_PAGE_MS); anything else - a mark, the
        pointer over the page - is the page on show still (`_turns_same`)."""
        t = self._turn_state
        detail = _detail(self, image, self._area_box(image))
        if near:
            sharp = sharper(self._shown_detail(shown), detail)
        else:
            sharp = self._turns_sharper_apart(shown.image, shown.thumb, self._shown_detail(shown), image, thumb, detail)
            if sharp:
                _count(t, "sharper_apart")
        if sharp:
            _count(t, "came_sharper")
            self._turns_learn(True)
            if READ_SHARPER_ANEW:
                self._turns_sharper(shown, image, thumb, detail, got, came, now)
                return
        if near or sharp:
            self._turns_same(shown, got, now, image, thumb)
            return
        self._turns_new(image, thumb, detail, got, came, now, opens=True)

    def _turns_insure(self, shown: Shown, image: Image.Image, thumb: np.ndarray, near: bool) -> None:
        """(a viewer known not to draw a page soft first) A picture of the page on show come before its confirmation:
        looked at for being sharper (its fine detail, and crispness further apart: as `_turns_judged`) - a page a
        viewer drew soft first after all (one that loads the page it shows when it did not have it ready) turns the
        fact, from then on (counted: ``insured``). The only fine detail worked out on such a viewer's normal path, and
        only where it can be wrong: a viewer that never draws soft first draws a second picture of a page before its
        confirmation only for the pointer or a mark over it."""
        t = self._turn_state
        _count(t, "insured")
        detail = _detail(self, image, self._area_box(image))
        if near:
            sharp = sharper(self._shown_detail(shown), detail)
        else:
            sharp = self._turns_sharper_apart(shown.image, shown.thumb, self._shown_detail(shown), image, thumb, detail)
        if sharp:
            _count(t, "came_sharper")
            self._turns_learn(True)

    def _turns_opener_sharper(self, shown: Shown, image: Image.Image, got: int | None) -> bool:
        """(a viewer known to draw a page soft first) Whether *image*, the same picture as *shown* - a page's first
        picture, its soft one - on the thumbnail, is its sharp one all the same (`frames.sharper` of their fine
        detail): a page of line art drawn soft keeps its means, and the two can lie within SAME_PICTURE (0.33-0.40
        for tests/test_follow.py's plain pages blurred by 1 px; 0.42 for one of them drawn from a picture 3 times
        smaller, in see-through mode's steady part), where the sharp picture would be taken for the pointer and the
        soft one read. Only for the page's first picture, whose next picture is the one place this can be, for a frame
        of its own (*got*, the capture's change, past the picture's: a look asked for - the lettering drawn, TASlation
        in front - captures the very frame again), and OPENER_LOOKS times at the most (counted: ``opener_looked``):
        the pointer moved over the page is the rest."""
        if got is not None and shown.change is not None and got <= shown.change:
            return False  # (no frame since: the very picture)
        if shown.looked >= OPENER_LOOKS:
            return False
        shown.looked += 1
        _count(self._turn_state, "opener_looked")
        return sharper(self._shown_detail(shown), _detail(self, image, self._area_box(image)))

    def _turns_confirmed(self, shown: Shown) -> bool:
        """Whether *shown* is a page at rest: settled, its job's frame confirmed, or drawn wholly from the cache."""
        return shown.settled or shown.cached or (shown.gate is not None and shown.gate.confirmed)

    def _shown_detail(self, shown: Shown) -> np.ndarray:
        """*shown*'s fine detail, worked out the first time it is asked for (once the viewer's fact is known a picture
        has none worked out: `_turns_known`)."""
        if shown.detail is None:
            shown.detail = _detail(self, shown.image, self._area_box(shown.image))
        return shown.detail

    def _turns_learn(self, soft_first: bool) -> None:
        """The viewer's one fact (`TurnState.soft_first`) learnt: it draws a page soft first (a page come sharper - two
        pictures tell it: a viewer that draws its pages sharp at once never draws a sharper picture of the page it
        shows), or it does not (LEARN_PLAIN_TURNS turns answered by a page that settled with no sharper picture of it:
        `_turns_settled`). Kept for the viewer's window for the session (`_turns_watch` forgets it for another); a
        viewer known not to has the fact turned by the first page come sharper (`_turns_insure`,
        `_turns_after_confirmation`); one known to keeps it."""
        t = self._turn_state
        if t.soft_first is soft_first or t.soft_first is True:
            return
        _count(t, "learnt_soft" if soft_first else "learnt_plain")
        if t.soft_first is False:
            _count(t, "relearnt")
        t.soft_first = soft_first
        log.info("the viewer %s a page soft first", "draws" if soft_first else "does not draw")

    def _turns_same(self, shown: Shown, got: int | None, now: float, image: Image.Image, thumb: np.ndarray) -> None:
        """A capture of the very picture on show: its newest change noted (its gate's *still* asks against it), its
        gate told it is on show, and a page that waited for the worker or the models started now. In see-through mode,
        a page read with the viewer's bars painted over whose bars have gone has the bubbles they cut read now
        (`seethrough.after_bars`, as `ui.live`'s look does: no recheck of the frame - the page's own pixels, which
        the bars hid)."""
        t = self._turn_state
        _count(t, "same")
        if got is not None and shown.change is not None:
            shown.change = max(shown.change, got)
        if not shown.settled and t.settle_job is None:
            self._turns_arm(shown, now)  # (its timer fired on a change not handled then: this was it)
        gate = shown.gate
        if gate is not None and gate.state == "pending":
            look = getattr(self, "_look_now", None)
            gate.seen(look.until if look is not None else now)
        if shown.waiting and self.ready and not self.busy:
            shown.waiting = False
            self._turns_start(shown, settled=shown.settled)
        elif not shown.started and not shown.waiting and shown.settled and not shown.held_soft and not shown.held:
            self._turns_start(shown, settled=True)  # (asked again: a look once the models or a job were done)
        elif (shown.started and self.auto_var.get() and seethrough.on(self) and not self.busy
              and seethrough.after_bars(self, image)):
            _count(t, "after_bars")
            self._take_retake(image, thumb)

    def _turns_new(self, image: Image.Image, thumb: np.ndarray, detail: np.ndarray | None, got: int | None,
                   came: float, now: float, answer: bool = False, opens: bool = False) -> None:
        """Another picture than the page on show: that one let go (`_turns_let_go`), this one taken as the viewer's
        page - back on the page a running job reads, that job's; else started (`_turns_start`) - and its settle timer
        armed. *answer*: a turn input's answer (the fact learnt by it, `_turns_settled`); *opens*: the first picture of
        a page, the viewer's fact known (held on a viewer that draws soft first: `_turns_start`)."""
        t = self._turn_state
        _count(t, "pictures")
        old = t.shown
        self._turns_disarm(t, left=False)
        job = t.job_shown
        confirmed = job is not None and (job.settled or (job.gate is not None and job.gate.confirmed))
        if job is not None and (job is not old or confirmed) and self._page_job_runs() and self._on_job_page(image):
            # (back on the page the running job reads before LEFT_PAGE_MS, or a picture of it a little apart - the
            # pointer over it - once confirmed: it goes on, as if nothing had happened)
            self._turns_disarm(t)
            if got is not None and job.change is not None:
                job.change = max(job.change, got)
            t.shown = job
            if not job.settled:
                self._turns_arm(job, now)
            return
        if old is not None:
            if old.opens and old.held_soft and not old.started:
                _count(t, "opener_next")  # (a page's first picture held, another come before it settled: never read)
            self._turns_let_go(old)
        shown = Shown(image, thumb, detail, got, got, came, answer=answer, opens=opens)
        t.shown = shown
        self._turns_start(shown)
        self._turns_arm(shown, now)

    def _turns_sharper(self, shown: Shown, image: Image.Image, thumb: np.ndarray, detail: np.ndarray,
                       got: int | None, came: float, now: float) -> None:
        """The page on show come sharper once it was confirmed (settled, its job's frame confirmed, or drawn wholly
        from the cache): a changed frame no input announced - a viewer that draws a page soft first and its sharp
        picture later than the window took the soft one for the page (a busy computer, a slow network) -, so the page
        is read anew from it, as a page opened: the confirmation of the job on the soft picture taken back where it
        still can be (`PageGate.take_back`: its job runs - nothing of it lasts -), that job cancelled, and what a job
        done on it stored anew dropped from the cache before the sharp picture is read (`Shown.forget`,
        `ui.live._forget_soft_job`), so that its bubbles are read from the sharp one; a page drawn from the cache is
        drawn from it again on the sharp picture. A turn waiting stays (`_turns_frame`)."""
        t = self._turn_state
        _count(t, "sharper")
        gate = shown.gate
        taken_back = gate is not None and gate.take_back()
        if gate is not None and getattr(self, "_page_gate", None) is gate and self._page_job_runs():
            self._cancel_page()
        if t.job_shown is shown:
            t.job_shown = None
        self._turns_disarm(t)
        self._auto_last, self._auto_candidate = None, None  # (the soft picture is no page taken: `_take`)
        sharp = Shown(image, thumb, detail, got, got, came)
        sharp.forget = shown.image if gate is not None and not taken_back else None
        t.shown = sharp
        self._turns_start(sharp)
        self._turns_arm(sharp, now)

    def _turns_sharper_apart(self, soft: Image.Image, soft_thumb: np.ndarray, soft_detail: np.ndarray | None,
                             image: Image.Image, thumb: np.ndarray, detail: np.ndarray) -> bool:
        """Whether *image* shows the page of the frame *soft* come sharper though further from it on the thumbnail
        than another page is (`frames_differ`, which the caller asked first): a page of fine tones drawn from a
        smaller picture first, whose tones came out lighter or darker - the page's shapes where they were
        (`frames.alike`, ALIKE at least), *image* sharper by its fine detail (`frames.sharper`; *soft_detail* None:
        worked out here) and *soft* less crisp than PAGE_SHARP_SHARE of it (`frames.crispness`: soft by the page's own
        sharp picture, as `frames.SharpSeen` has it). A page lighter or darker alone (a viewer that dims it under its
        bars) is none: its crispness is the same."""
        if image.size != soft.size or alike(soft_thumb, thumb) < ALIKE:
            return False
        if soft_detail is None:
            soft_detail = _detail(self, soft, self._area_box(soft))
        if not sharper(soft_detail, detail):
            return False
        return _crisp(self, soft, self._area_box(soft)) < PAGE_SHARP_SHARE * _crisp(self, image, self._area_box(image))

    def _turns_let_go(self, old: Shown) -> None:
        """The picture *old* is the viewer's page no more (another came): its job, started on a frame not confirmed,
        dropped - nothing of it lasts (a turn's leave confirmed it first when a turn left it) - and what the window
        held before it put back; a confirmed job of it that runs cancelled once the new picture has stayed
        LEFT_PAGE_MS (`_turns_job_left`; at once when it is past its page)."""
        t = self._turn_state
        gate = old.gate
        if gate is not None and gate.state == "pending":
            _count(t, "dropped")
            gate.drop()
            if getattr(self, "_page_gate", None) is gate:
                cancel = getattr(self, "_page_cancel", None)
                if cancel is not None and not cancel.is_set():
                    self._cancel_why = "page"
                    cancel.set()
                    sync = getattr(self, "_sync_stop", None)
                    if sync is not None:
                        sync()
            if self._auto_last is old.thumb:
                self._auto_last, self._auto_candidate = old.auto_last, old.candidate
            if t.job_shown is old:
                t.job_shown = None
            return
        if not self._page_job_runs() or not (t.job_shown is old or self._on_job_page(old.image)):
            return  # (a job of its page - started here, or by F5 - runs: given LEFT_PAGE_MS to come back)
        if self._job_past_its_page():
            self._tail_gives_way()
            t.job_shown = None
            return
        if t.left_job is None:
            t.left_job = self.after(LEFT_PAGE_MS, self._turns_job_left)

    def _turns_job_left(self) -> None:
        """LEFT_PAGE_MS after a picture of another page came over a confirmed page job with no turn input: still not
        back on the job's page, the job is cancelled as a turned page (its page caught by the backlog as ever). Not
        while the button is held in the viewer - a page some viewers drag along with the pointer, out of its place,
        and turn once it is let go at the screen's edge -, nor until the viewer has answered its release
        (`_turns_unanswered`): looked at again every FOLLOW_STEP_MS meanwhile, as `ui.live`'s frames have it."""
        t = self._turn_state
        t.left_job = None
        shown = t.shown
        if not self._page_job_runs() or (shown is not None and self._on_job_page(shown.image)):
            return
        now = time.monotonic()
        if self._turns_held(now) or self._turns_unanswered(now):
            t.left_job = self.after(FOLLOW_STEP_MS, self._turns_job_left)
            return
        _count(t, "left_by_frames")
        f = getattr(self, "_following", None)
        if f is not None:
            f.taken = None
        self._cancel_page(turned=True)
        t.job_shown = None
        if shown is not None and not shown.started:
            shown.waiting = True
            self._queue("auto")  # (started once the worker is free of the job: `_run_queued`'s look)

    def _turns_start(self, shown: Shown, settled: bool = False) -> None:
        """The page *shown* started (Auto on): a page the cache holds whole drawn from it at once (no gate); else, on
        a frame that is no soft one and with nothing asked first (the viewer's first page, a book to name), its job
        started at once with a gate confirmed by the settle timer - started *settled*, once the timer fired, the gate
        is confirmed at once. A soft frame (started once settled, never drawn from the cache): once the viewer's fact
        is known, a page's first picture on a viewer that draws soft first (`Shown.opens`: no crispness worked out for
        it); before, one that looks soft on a viewer seen to draw soft first (`_looks_soft`, with the gate's crispness
        numbers for the analysis log). While the worker or the models are busy it
        waits for them (`_queue`: the look once they are free starts it). A picture of the button held in the viewer,
        or let go with no answer from the viewer yet (`_turns_unanswered`), is no page at rest: started once it is
        answered or RELEASE_ANSWER_MS has passed with none, and settled (`_turns_settled`). A page come sharper after
        its confirmation has what the job on its soft picture stored anew dropped first (`Shown.forget`)."""
        t = self._turn_state
        if not self.auto_var.get() or shown.started:
            return
        now = time.monotonic()
        if self._turns_held(now) or self._turns_unanswered(now):
            shown.held = True
            if t.settle_job is None and t.shown is shown:
                t.settle_job = self.after(FOLLOW_STEP_MS, lambda: self._turns_settled(shown))
            return
        shown.held = False
        image, thumb, detail = shown.image, shown.thumb, shown.detail
        if self.busy:
            shown.waiting = True
            self._queue("auto")
            return
        if not self.ready:
            shown.waiting = True
            self._take(image, thumb, detail)  # (queued for the models, or the book's name asked first: `_take`)
            return
        shown.waiting = False
        if shown.forget is not None:
            soft_frame, shown.forget = shown.forget, None
            self._forget_soft_job(soft_frame)
        known = t.soft_first is not None
        # (a soft picture: by its crispness while the fact is not known - `_looks_soft`, nothing on a viewer not seen to
        # draw soft first -, by its place once it is - the first picture of a page on a viewer that draws soft first)
        soft = (t.soft_first is True and shown.opens) if known else self._looks_soft(image)
        if not soft and self._all_cached(image):
            complete = self._completes()
            took = self._take(image, thumb, detail, complete=False if complete else None)
            shown.started = shown.cached = took == "started"
            shown.complete = complete and shown.started
            if shown.started:
                _count(t, "cached")
            return
        win = self.selected
        early = (bool(getattr(self.settings, "early_start", True)) and win is not None
                 and getattr(self, "_enlarge_asked", None) == win.hwnd
                 and getattr(self, "_start_pending", None) is None and not self._starts_book(image))
        lets = getattr(self, "_pick_lets", None)
        if lets is not None and not lets(image):
            early = False
        if not settled and soft:
            if not shown.held_soft:  # (once a picture: its job comes with the sharp one, the GPU woken meanwhile)
                self._wake_gpu("frame")
            shown.held_soft = True
            return
        if not settled and not early:
            if not shown.later:  # (once a picture: its job comes once it has settled)
                self._wake_gpu("frame")
            shown.later = True
            return
        gate = PageGate(0.0)
        gate.follows = "keys"
        gate.soft = soft
        gate.detail = float(np.mean(detail)) if detail is not None and np.size(detail) else None
        if not known:  # (the analysis log's numbers: no crispness worked out for them once the fact is known)
            gate.crisp, gate.soft_below = self._soft_measure(image)
        look = getattr(self, "_look_now", None)
        look = look if look is not None and look.image is image else None
        gate.frame_at = look.at if look is not None else None
        gate.arrived_at = look.came if look is not None else None
        if shown.change is not None:
            gate.still = lambda: self._turns_still(shown)
        shown.auto_last, shown.candidate = self._auto_last, self._auto_candidate
        self._early_gate = gate
        try:
            took = self._take(image, thumb, detail)
        finally:
            self._early_gate = None
        if took != "started" or getattr(self, "_page_gate", None) is not gate:
            gate.drop()
            if took == "started" and self._auto_last is thumb:
                self._auto_last, self._auto_candidate = shown.auto_last, shown.candidate
            return
        _count(t, "started")
        shown.gate, shown.started, shown.held_soft, shown.later = gate, True, False, False
        t.job_shown = shown
        if settled and gate.confirm():
            _count(t, "confirmed")

    def _turns_still(self, shown: Shown) -> bool:
        """(the worker: `PageGate.still`) Whether the viewer has drawn no other picture since *shown*'s, in memory: the
        capture's newest change is one found to be that very picture."""
        t = getattr(self, "_turn_state", None)
        if t is None or shown.change is None:
            return False
        change = wgc.last_change(t.hwnd)
        return change is not None and change[0] <= shown.change

    def _turns_held(self, now: float) -> bool:
        """Whether the button is held down in the viewer now (`ui.live._held_in_viewer`, read only); the moment noted
        when it is (`TurnState.held_at`)."""
        if not self._held_in_viewer():
            return False
        self._turn_state.held_at = now
        return True

    def _turns_unanswered(self, now: float) -> bool:
        """Whether the button was let go in the viewer less than RELEASE_ANSWER_MS ago with no other picture since
        (`_turns_frame` forgets the press at the first): the viewer has not answered the release yet, and its picture
        is no page at rest (as `ui.live._release_unanswered`)."""
        at = self._turn_state.held_at
        return at is not None and now - at < RELEASE_ANSWER_MS / 1000

    # ------------------------------------------------------------------ the settle timer
    def _turns_arm(self, shown: Shown, now: float) -> None:
        """*shown*'s one settle timer: KEEP_SETTLES times settle_ms after its frame came."""
        t = self._turn_state
        if t.settle_job is not None:
            try:
                self.after_cancel(t.settle_job)
            except Exception:  # noqa: BLE001
                pass
        wait = KEEP_SETTLES * self.settings.settle_ms / 1000 - max(0.0, now - shown.came)
        t.settle_job = self.after(max(1, round(1000 * wait)), lambda: self._turns_settled(shown))

    def _turns_disarm(self, t: TurnState, left: bool = True) -> None:
        """The settle timer cancelled (and, *left*, the LEFT_PAGE_MS one)."""
        self._turns_cancel(t, "settle_job")
        if left:
            self._turns_cancel(t, "left_job")

    def _turns_cancel(self, t: TurnState, name: str) -> None:
        """The timer *name* of *t* cancelled."""
        job = getattr(t, name)
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:  # noqa: BLE001
                pass
            setattr(t, name, None)

    def _turns_settled(self, shown: Shown) -> None:
        """*shown*'s settle timer fired: when no other picture came since (one that came and was not handled yet has
        its own wake, which arms the timer anew), its frame is confirmed - what its job stores lasts, and a page done
        before that is shown now (`_show_held`) -; a page that was to start once settled starts now, confirmed at
        once; a page taken at once in translator mode is completed from its frame. A picture of the button held in the
        viewer is looked at again every FOLLOW_STEP_MS until it is let go and the viewer has answered the release, or
        RELEASE_ANSWER_MS has passed with no answer (`_turns_unanswered`): a page snapped back or turned by the release
        is another picture, and its own. Nothing else follows."""
        t = getattr(self, "_turn_state", None)
        if t is None or not t.on:
            return
        t.settle_job = None
        if t.shown is not shown:
            return
        change = wgc.last_change(t.hwnd)
        if change is not None and shown.change is not None and change[0] > shown.change:
            return  # (another picture not handled yet: its wake takes it)
        now = time.monotonic()
        if shown.held and (self._turns_held(now) or self._turns_unanswered(now)):
            t.settle_job = self.after(FOLLOW_STEP_MS, lambda: self._turns_settled(shown))
            return  # (the button held in the viewer, or let go with no answer yet: no page at rest)
        shown.settled = True
        if shown.answer and t.soft_first is None:
            t.plain_turns += 1  # (a turn answered by a page that settled with no sharper picture of it come first)
            if t.plain_turns >= LEARN_PLAIN_TURNS:
                self._turns_learn(False)
        gate = shown.gate
        if gate is not None and gate.state == "pending":
            if gate.confirm():
                _count(t, "confirmed")
                held = getattr(self, "_show_held", None)
                if held is not None:
                    held(gate)
                return
            shown.gate, shown.started = None, False  # (its job gave the page up first)
            if getattr(self, "_cancel_why", "") == "stop":
                return
        if shown.complete and shown.started:
            shown.complete = False
            if self.ready and not self.busy:
                self._mark_taken(shown.image, shown.thumb, shown.detail)
                self._start_translate(shown.image, thumb=shown.thumb, complete=True)
            return
        if not shown.started and not shown.waiting:
            if shown.opens and shown.held_soft:
                _count(t, "opener_settled")  # (a page's first picture, none after it: drawn sharp at once, read late)
            self._turns_start(shown, settled=True)

    def _follows_keys(self) -> bool:
        """Whether the following of the turns is on."""
        t = getattr(self, "_turn_state", None)
        return t is not None and t.on

    def _turns_passed(self, newest: int | None) -> None:
        """The changed frames up to *newest* handled with nothing read of them (another program in front, the viewer
        showing another tab or minimised, a capture that failed): a look of their own comes back to the viewer (the
        heartbeat's, `_turns_beat`: deferred or `Following.look_at`; the book's tab back, `_tab_seen`), and neither
        the event pump's wake at each of its ticks (`pump`) nor `_turns_pending` stays on them - a viewer showing
        another tab until the end was woken every EVENTS_IDLE_MS for ever, and never at rest for a driver."""
        t = self._turn_state
        if newest is not None:
            t.seen_change = max(t.seen_change, newest)
        _count(t, "passed")

    def _turns_away(self) -> None:
        """The chosen browser window shows another tab now (`viewers.ViewerMixin._tab_seen`, where `ui.live._end_follow`
        drops the frames' page started early): the picture on show let go when its frame is not confirmed - its job
        dropped, nothing of it lasts (a browser draws the tab come before its title says so: its first frame was
        taken for the chosen tab's page and read, and its job confirmed by the timer 0.8 s later, the page's areas
        learnt of the other tab - the stand-in's tab0) -, its timer disarmed, nothing held as on show; a confirmed
        job goes on (its lines are the book's). The book's tab back is a look (`_tab_seen`)."""
        t = getattr(self, "_turn_state", None)
        if t is None or not t.on or t.shown is None:
            return
        shown = t.shown
        if shown.settled or shown.cached or (shown.gate is not None and shown.gate.confirmed):
            return
        _count(t, "away")
        self._turns_disarm(t, left=False)
        self._turns_let_go(shown)
        t.shown = None

    def _turns_pending(self) -> bool:
        """Whether the following of the turns has something still to come (numbers only, what a driver of the window
        waits out before it calls the window at rest, as it waits out `ui.live`'s operation of the frames - the
        stand-in's, `tools/standin_e2e.py`): a changed frame not handled yet, a picture not settled (its timer armed),
        a turn input whose page is not left, a confirmed job's LEFT_PAGE_MS. False while it is off."""
        t = getattr(self, "_turn_state", None)
        if t is None or not t.on:
            return False
        if t.settle_job is not None or t.left_job is not None or t.leave is not None:
            return True
        change = wgc.last_change(t.hwnd) if t.hwnd else None
        return change is not None and change[0] > t.seen_change

