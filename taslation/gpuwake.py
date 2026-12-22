"""The graphics card kept ready for the next page (``wake_gpu``: "on", the default, keeps it warm while the reader
reads; "turn" wakes it at a turn only; "off" leaves it be).

WHY: a graphics card left idle for a second or more answers its first work slowly. Measured on the development
machine's 6 GB card on 2026-12-03 (scratch scripts and benches, the GPU otherwise idle): the layout model's pass over
one page unit (`detect.layout.LayoutModel._forward`) takes 58 to 70 ms back to back, but 205 to 400 ms after 2 s or
more of idle (after 0.5 s still 62 to 71 ms, after 1 s 70 to 246 ms) - the pass itself, not the resize or the copy to
the card; and the translation program, its model on the GPU, pays the same: a request's prompt part 45 ms back to back,
184 to 307 ms after 4 s of idle. The stand-in's sharp runs of that day had the layout model at a median of 316 to 375
ms a one-page unit where docs/OFFLINE_VERIFICATION.md records 62 ms: with the translation program's part a turn after
a pause lost 0.4 to 0.5 s before its first bubble. What did NOT keep the card ready: a trivial CUDA call before the
pass, the main thread spinning, a small matrix product every 0.02 to 0.5 s (the clocks held at 1500 MHz, P2), a 4096 x
4096 product every 0.3 to 0.7 s (only sometimes), the translation program asked for one token of its cached beginning
every 1.0, 0.5 or 0.25 s (its prompt part after idle still 128 to 252 ms, the layout model's pass 184 to 268) or for 8
tokens every 0.5 s (56 to 179 ms). What did: the layout model itself on a blank square, run by a thread of this
process - every 0.7 s: the translation program's prompt part a median of 107 ms after 4 s of nothing else, the layout
model 64 to 86 ms; every 0.1 s: 58 ms and 64 to 130 ms (the card at about 96 W, 51 C, against about 27 W and 37 C
idle); back to back: the program's own requests beside it slowed by the sharing (279 / 168 / 201 ms wall where 139 /
84 / 103 alone; at 0.1 s 204 / 94 / 153, at 0.4 s nearly none). So real work of this kind every KEEP_WARM_S while
nothing else runs, stopped the moment real work begins. The owner's decision (2026-12-03): the response first, the
power may be spent, the work may run all the time the viewer is read, whatever the power source.

KEEP WARM ("on"): while a viewer is chosen and in front (the window's `front_of`: the viewer or one of TASlation's own
windows in front, the viewer not minimised; FRONT_GRACE_S more after it left the front), the layout model and the
translation program both on the GPU (the model loaded there - `LayoutModel._device` "cuda" and the session's plan,
`ocr.place.on_gpu` -, the translator's `gpu_share` 1.0; never on an experimental GPU, `torchdev.in_use`: the Intel GPU's
"xpu", or the AMD GPU, whose ROCm build answers as "cuda" - not measured there, so nothing is kept warm on it), and NO
work of TASlation's uses the card - no page job (`job_began` .. `job_ended`, round `Pipeline.process`), no detection
(`stop_for_detection` .. `detection_ended`), the model's lock free, no request to the translator under way
(`ocr.place.requests_under_way`), no step of the work behind the reader (`Backlog.doing` as the window gives it,
`step_of`: a read, the read ahead, a translation, a warming; with no window, `Pipeline.behind_stop`) - and none of it
ended within KEEP_WARM_AFTER_S, a thread of its own (`WAKE_THREAD`) runs the layout model's pass on a blank square of
its input size (`detect.layout.SIZE`) every KEEP_WARM_S. The work looked at before each pass under this module's lock,
and a page job counted under it as it begins: from the moment a job, a detection, a request or a step begins no pass of
its own begins, and the one in flight (about 65 ms on a warm card) is the most anything waits for (a detection's wait
counted on its page as ever: ``layout_model.waits.wake``, the lock's holder named "wake"). Developer measuring writing
its lines is no reason to stop (it does not use the card).

AT A TURN ("turn", and "on" while the card is not being kept warm - in the pause after work, say): at the
earliest moment TASlation knows the page is about to change - the turn input (a turn key with the viewer in front, a
wheel tick over it, a click on it: `capture.turnkeys.TurnKeys`, the hooks' thread, `GpuWake.ask`, which only sets an
event), or, with no input to see, a picture of the viewer's whose page job is not started at once (a soft first picture
held until the sharp one, a page started once it has settled: `ui.turnfollow`) - the same thread runs the pass back to
back (each about 60 ms once the card is awake, 200 to 400 ms for the first), waiting while TASlation's own work uses the
card (the page left finishing, a step behind the reader stopping: `busy`), until the page's own detection begins
(`stop_for_detection`, from `Pipeline._detect` right before the model's pass) or CAP_S has passed since the newest ask,
or a page job begun after the ask ends without one (a page drawn from the cache: `job_ended`). A detection then waits
for the one pass in flight at the most, which is itself the slow first pass it would have paid. A click on the viewer
asks one as a key does (most clicks there turn the page; one that does not costs at most CAP_S of passes). With the
card kept warm at the input nothing more is done (the wake "refused" as ``warm``).

THROUGH GGML (`ocr.ggml`: torch has no GPU, the layout model in a helper process, `ocr.place.VULKAN`): on an NVIDIA
card - the vendor by the name its driver gives - a turn wakes the card as above, by the whole pass, and "on" does no
more than "turn" (`GpuWake.setting`): NO PASSES BETWEEN THE TURNS. Measured in December 2026 on a GTX 1660 Ti with
driver 621.47: some seconds after the load on the card changed - another graph, or work after a rest -, the
convolutions and products of a pass ran about 20 times slower for 1.5 to 4 s, at full clocks, the memory resident,
plain element-wise work at its usual speed. Seen from outside while a pass is slow: the card is busy, nothing crosses
PCIe (the memory was not moved out), two copies of the model are slow alike, and a thread of the driver's own
(nvoglv64.dll) uses about a processor core during the pass and just after it, next to nothing otherwise. That points to
the driver profiling the shaders used most and building them anew; it is what was observed, not NVIDIA's word. The
memory's pressure, the shape, the picture, the gap between the passes, the pipelines' creation flags, a CUDA context
beside it and a small keep-alive work made no difference, and no switch for it was found. Kept warm, nearly every page
met it (the layout model's pass 1,062 to 1,770 ms, the first bubble after up to 5.2 s), whatever part of the model the
passes ran; with "off" the pass takes 300 to 470 ms after a rest, some 0.2 s more a page; with the wake at the turn
about one page in 20 met it (nar 500 ms a read, the first bubble after 2.3 s). On another maker's card nothing, as
nothing was measured there.

NOT: with the setting "off"; for a layout model that is not there, failed, not loaded (it is never loaded for this) or
not on the GPU; after a pass failed (none again this session, said once in the log). So never on a Mac: the layout
model is on the processor there, or on Apple silicon's GPU after this Mac's own check of it ("mps", not "cuda":
`taslation.mpscheck`), and the readers on that GPU make `torchdev.in_use` true besides; nothing showed a slow first
pass on Apple silicon's GPU to keep it from - the cost
above was measured on an NVIDIA card under Windows -, so nothing there is woken either (not measured). The OCR
readers and the translation program are not run for it: the readers' CUDA graphs replay under one lock shared with
every read (`ocr.graphs`: a read of this module's in flight would hold up the page's first crops by a whole batch); the
translation program has one slot, which a request of this module's would take from the page's first request, and its
own light requests did not keep it ready (above) - the layout model's passes in this process did, for both.

WHAT IS SAID: a page whose detection took the wake a turn asked for has it on its line in the analysis log (`facts`:
``wake_by``, ``warm_at_turn`` - the card being kept warm as the input came -, ``idle_at_turn_ms`` - since the card's
last work of TASlation's -, ``wake_ms``, ``wake_forwards``, ``wake_first_ms``, ``wake_last_ms``, ``wake_lead_ms``,
``wake_waited_ms``, ``wake_busy_ms``, ``wake_end``, or ``wake_refused`` and why), and with "on" every detected page the
session's keep-warm so far (``keep_warm_s``, ``keep_warm_forwards``); the layout model's own time on the page stays
measured as before (``layout_model``): the gain shows there. `counters` for the window's numbers. Nothing of a page is
kept: the pass's input is a blank square, its boxes thrown away."""

from __future__ import annotations

import logging
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Callable

LOG = logging.getLogger(__name__)

WAKE_THREAD = "taslation-gpu-wake"
MODES = ("on", "turn", "off")
# the keep-warm's pass every so many seconds (start to start) while nothing else of TASlation's uses the card: measured
# 2026-12-03 on the 6 GB card, the translation program's prompt part after 4 s of nothing else a median of 107 ms at
# 0.7 s, 80 at 0.4 s, 117 at 0.2 s, 58 at 0.1 s (45 back to back), the layout model 64 to 86 / 86 to 132 / 85 to 151 /
# 64 to 130 ms (58 to 70 back to back); the card about 93 to 96 W against 27 idle. 0.15: between the two best
KEEP_WARM_S = 0.15
# the keep-warm resumes so long after the card's work of TASlation's ended (a job, a detection, a request, a step): the
# card is still awake then, and a page's next step - its translation after its reading - finds it free
KEEP_WARM_AFTER_S = 0.3
# the viewer out of the front so long (another program's window over it, minimised) stops the keep-warm; back in front
# it goes on at once
FRONT_GRACE_S = 3.0
KEEP_LOOK_S = 0.5  # the keep-warm looks again so often while a lasting reason holds it (not in front, ...)
BUSY_LOOK_S = 0.03  # ... and so often while TASlation's own work uses the card (to resume KEEP_WARM_AFTER_S after it)
# a turn's wake runs its passes so long after the newest ask at the most: a viewer that draws soft first draws the sharp
# picture about a second after the turn, and the page's job starts on it; a turn that brings no page (the last page, a
# key the viewer ignores) costs no more than this
CAP_S = 1.5
TURN_BUSY_LOOK_S = 0.01  # a turn's wake looks again so often while TASlation's own work uses the card
# a wake asked longer ago than this is no turn's for a detection that begins now: its facts go on no page
TAKEN_WITHIN_S = 5.0
HOLDER = "wake"  # (the layout model's lock's holder while a pass of this module's runs: `analysis.lock_wait`)
# the reasons the keep-warm waits for TASlation's own work (looked at again every BUSY_LOOK_S); any other holds it
# KEEP_LOOK_S
BUSY = frozenset(("detecting", "in_use", "job", "request", "behind", "after"))
# TASlation's own work on the card known by looking alone (`busy`): no end of it is told - a job's and a detection's are
# (`job_ended`, `detection_ended`), a request's is (`ocr.place.last_request_end`) -, so the pause after it counts from
# the first look that finds it over (`keep_refusal`)
SEEN_ONLY = frozenset(("in_use", "behind"))


@dataclass
class Wake:
    """One turn's wake: what asked for it (*by*: "key", "wheel", "click", "frame"), when (the first ask and the newest,
    as the clock gives it), whether the card was being kept warm as it was asked (``warm``) and how long it had been
    idle of TASlation's work by then (``idle``: seconds, None for not known), why it was refused (``refused``: "warm"
    for a card kept warm) or when it began and ended and why (``end``: "detection", "job", "cap", "gone", "released",
    "failed", "closed"), its passes (start, end), the one in flight, how long it waited for TASlation's own work
    (``busy_s``), and - once a detection took it - when it asked (``detected_at``), when the wake was stopped for it
    (``stop_at``) and how long the detection waited for the pass in flight then (``waited``)."""

    by: str
    asked: float
    last_ask: float
    warm: bool = False
    idle: float | None = None
    refused: str = ""
    began: float | None = None
    ended: float | None = None
    end: str = ""
    forwards: list[tuple[float, float]] = field(default_factory=list)
    flying: float | None = None
    busy_s: float = 0.0
    detected_at: float | None = None
    stop_at: float | None = None
    waited: float | None = None
    taken: bool = False


def _through_ggml(layout: Any) -> bool:
    """Whether the layout model's pass is the page helper's (`ocr.place.VULKAN`)."""
    from .ocr import place

    return getattr(layout, "_device", "") == place.VULKAN


class GpuWake:
    """The graphics card kept ready for *pipeline* (its ``layout`` model, ``settings``, ``translator`` and
    ``behind_stop``): see the module's notes. `ask` from any thread; the passes on a thread of its own, started at the
    first ask or by `start`; `job_began` / `job_ended` round a page job, `stop_for_detection` / `detection_ended` round
    a detection; `facts` for the page's line. The window gives ``step_of`` and ``front_of``. *clock*, *cap_s*: the
    tests'."""

    def __init__(self, pipeline: Any, clock: Callable[[], float] = time.perf_counter, cap_s: float = CAP_S) -> None:
        self.pipeline = pipeline
        self.clock = clock
        self.cap_s = float(cap_s)
        # (the window: what the work behind the reader's step does now, `Backlog.doing` - "" for none -; None: a step
        # under way is `Pipeline.behind_stop`)
        self.step_of: Callable[[], str] | None = None
        # (the window: whether the viewer is chosen and in front - or one of TASlation's own windows over it - and not
        # minimised; None, no window: no keep-warm)
        self.front_of: Callable[[], bool] | None = None
        self.counts: Counter[str] = Counter()
        self._lock = threading.Lock()
        self._go = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._asked: tuple[str, float, bool, float | None] | None = None  # the newest ask not taken up yet
        self._wake: Wake | None = None  # the newest turn's wake, under way or ended, until a detection takes it
        self._detecting = 0  # detections under way (`stop_for_detection` .. `detection_ended`)
        self._jobs = 0  # page jobs under way (`job_began` .. `job_ended`)
        # when TASlation's own work was last seen using the card, or ended (told, or first seen over: `keep_refusal`)
        self._last_busy: float | None = None
        self._seen_busy = ""  # what of TASlation's own work the keep-warm's last look found using the card ("" none)
        self._last_pass: float | None = None  # when a pass of this module's last ended
        self._last_front: float | None = None  # when the viewer was last seen in front
        self._keep_since: float | None = None  # the keep-warm's spell under way: its first pass's start
        self._keep_s = 0.0  # the keep-warm's spells ended, in seconds (first pass's start to last pass's end)
        self._keep_why = ""  # why the keep-warm waits now ("" while it runs)
        self._closed = False
        self._broken = False  # a pass failed: none again this session

    # ------------------------------------------------------------------ the setting
    def setting(self) -> str:
        """``wake_gpu`` as set ("on", "turn", "off"; settings without the field - a stand-in's - "off"), but "turn" for
        "on" with the layout model on the card through ggml (the module's notes)."""
        value = str(getattr(getattr(self.pipeline, "settings", None), "wake_gpu", "off") or "off")
        if value == "on" and _through_ggml(getattr(self.pipeline, "layout", None)):
            return "turn"
        return value if value in MODES else "off"

    def wanted(self) -> bool:
        """Whether the setting asks for anything ("on" or "turn")."""
        return self.setting() != "off"

    def start(self) -> None:
        """The thread started ahead (the window, as it follows the turns: `ui.turnfollow`): with "on" it keeps the card
        warm from now on, and an ask - on the hooks' thread - only sets an event."""
        with self._lock:
            if self._thread is None and not self._closed:
                self._thread = threading.Thread(target=self._run, name=WAKE_THREAD, daemon=True)
                self._thread.start()

    def started(self) -> bool:
        return self._thread is not None

    # ------------------------------------------------------------------ a turn
    def ask(self, by: str = "key") -> None:
        """A wake asked for at a turn (*by* what: "key", "wheel", "click", "frame"), from any thread - the hooks'
        callback too: it only notes the moment and whether the card is being kept warm, sets an event, never waits and
        never raises. A wake under way goes on, CAP_S from this ask now; one stopped already (a detection began, a job
        ended) leaves the ask to the thread, which takes it up as a wake of its own once that one is over."""
        try:
            if self._closed or self._broken or self.setting() == "off":
                return
            now = self.clock()
            with self._lock:
                w = self._wake
                if w is not None and w.began is not None and w.ended is None and not self._stop.is_set():
                    w.last_ask = now  # (awake already: the cap counted from the newest ask)
                    self.counts["extended"] += 1
                    return
                self._asked = (str(by), now, self._keep_since is not None, self._idle_s(now))
                self.counts["asked"] += 1
                started = self._thread is not None
            if not started:
                self.start()
            self._go.set()
        except Exception:  # noqa: BLE001 - never in the way of a key
            pass

    def ask_turn(self, turn: Any) -> None:
        """`ask` for a turn input (`capture.turnkeys.Turn`: by its kind)."""
        self.ask(str(getattr(turn, "by", "key") or "key"))

    @property
    def closed(self) -> bool:
        return self._closed

    def close(self) -> None:
        """Nothing from now on (the window closes); a pass in flight ends, never waited for."""
        with self._lock:
            self._closed = True
            self._end_spell()
        self._stop.set()
        self._go.set()

    # ------------------------------------------------------------------ TASlation's own work
    def job_began(self) -> None:
        """(a page job's thread, as it begins: `Pipeline.process`) No pass begins from now on until it has ended."""
        with self._lock:
            self._jobs += 1
            self._last_busy = self.clock()
            self._end_spell()

    def job_ended(self, began: float | None = None) -> None:
        """(the same thread, the job over, whatever happened) The card was busy until now; with *began* (its start by
        the clock, a page job on show), a turn's wake asked before it began and still under way is stopped: the page
        the turn brought is done without a detection (drawn from the cache, say). A job that began before the newest
        ask - the page the turn left - leaves it be."""
        with self._lock:
            self._jobs = max(0, self._jobs - 1)
            self._last_busy = self.clock()
            w = self._wake
            if began is None or w is None or w.began is None or w.ended is not None or w.last_ask >= began:
                return
            w.end = w.end or "job"
            self._stop.set()

    def stop_for_detection(self) -> Wake | None:
        """(the thread of a detection, right before the layout model's pass: `Pipeline._detect`) No pass begins from
        now on, so the detection waits for the one in flight at the most; and none begins until `detection_ended`.
        The wake a turn asked for this page - under way, ended, or refused - taken for the page's line (`facts`, once
        the detection is over: the pass in flight has ended by then); None with none. Every call is followed by one
        of `detection_ended`."""
        now = self.clock()
        with self._lock:
            self._detecting += 1
            self._last_busy = now
            self._end_spell()
            self._stop.set()
            w = self._wake
            if w is None or w.taken or now - w.asked > TAKEN_WITHIN_S:
                return None
            w.taken = True
            w.detected_at = now
            if w.began is not None and w.ended is None:
                w.stop_at = now
                if w.flying is None:
                    w.waited = 0.0
            return w

    def detection_ended(self) -> None:
        """(the same thread, the detection over, whatever happened) The card was busy until now."""
        with self._lock:
            self._detecting = max(0, self._detecting - 1)
            self._last_busy = self.clock()

    def busy(self) -> str:
        """Why the card is TASlation's own now ("" for not): a detection under way ("detecting"), the model's lock held
        ("in_use": the start's warm-up, a read), a page job ("job"), a request to the translator ("request"), a step
        of the work behind the reader ("behind")."""
        if self._detecting:
            return "detecting"
        lock = getattr(getattr(self.pipeline, "layout", None), "_lock", None)
        if lock is not None and lock.locked():
            return "in_use"
        if self._jobs:
            return "job"
        if _requests_under_way():
            return "request"
        if self._behind_busy():
            return "behind"
        return ""

    def _behind_busy(self) -> bool:
        step_of = self.step_of
        if step_of is None:
            return getattr(self.pipeline, "behind_stop", None) is not None
        try:
            return bool(step_of())
        except Exception:  # noqa: BLE001 - not known: none taken
            return False

    def _idle_s(self, now: float) -> float | None:
        """(under the lock) Seconds since the card's last work of TASlation's - a pass of this module's, a job, a
        detection, a request (`ocr.place.last_request_end`) -; None for none this session; 0 while it works."""
        if self._jobs or self._detecting or _requests_under_way():
            return 0.0
        since = [now - t for t in (self._last_busy, self._last_pass) if t is not None]
        ended = _last_request_end()
        if ended is not None:
            since.append(time.perf_counter() - ended)
        return max(0.0, min(since)) if since else None

    # ------------------------------------------------------------------ what is said
    def facts(self, w: Wake | None) -> dict[str, Any]:
        """For a detected page's line: with "on", the session's keep-warm so far (``keep_warm_s``,
        ``keep_warm_forwards``); with the wake *w* a turn asked for (`stop_for_detection`), ``wake_by``,
        ``warm_at_turn``, ``idle_at_turn_ms`` (none when not known), and refused, ``wake_refused`` and why ("warm": the
        card was being kept warm); else ``wake_ms`` (from its start to its end or to the detection's stop, whichever
        came first), ``wake_forwards``, ``wake_first_ms`` and ``wake_last_ms`` (its first and last pass),
        ``wake_lead_ms`` (from the ask to the detection's start), ``wake_waited_ms`` (what the detection waited for the
        pass in flight; 0 for none), ``wake_busy_ms`` (what it waited for TASlation's own work) and ``wake_end`` (why
        it ended: "detection", or "cap", "job", ... before)."""
        out: dict[str, Any] = {}
        with self._lock:
            if self.setting() == "on":
                out["keep_warm_s"] = round(self._keep_total(), 2)
                out["keep_warm_forwards"] = int(self.counts.get("keep_forwards", 0))
            if w is None:
                return out
            out["wake_by"] = w.by
            out["warm_at_turn"] = bool(w.warm)
            if w.idle is not None:
                out["idle_at_turn_ms"] = _ms(w.idle)
            if w.refused or w.began is None:
                out["wake_refused"] = w.refused or "not_begun"
                return out
            forwards = list(w.forwards)
            ends = [t for t in (w.ended, w.stop_at) if t is not None]
            out["wake_ms"] = _ms((min(ends) if ends else self.clock()) - w.began)
            out["wake_forwards"] = len(forwards)
            if forwards:
                out["wake_first_ms"] = _ms(forwards[0][1] - forwards[0][0])
                out["wake_last_ms"] = _ms(forwards[-1][1] - forwards[-1][0])
            if w.detected_at is not None:
                out["wake_lead_ms"] = _ms(w.detected_at - w.asked)
            out["wake_waited_ms"] = _ms(w.waited) if w.waited is not None else 0.0
            out["wake_busy_ms"] = _ms(w.busy_s)
            out["wake_end"] = w.end or ("detection" if w.stop_at is not None else "")
            return out

    def counters(self) -> dict[str, float]:
        """The session's numbers: turns asked, extended, woken, refused and ended by why, passes; the keep-warm's
        seconds (``keep_s``), passes (``keep_forwards``), spells and why they ended (``keep_ended_<why>``)."""
        with self._lock:
            out = {k: float(v) for k, v in self.counts.items()}
            out["keep_s"] = round(self._keep_total(), 2)
            return out

    def _keep_total(self) -> float:
        """(under the lock) The keep-warm's seconds so far, the spell under way's too."""
        total = self._keep_s
        if self._keep_since is not None and self._last_pass is not None:
            total += max(0.0, self._last_pass - self._keep_since)
        return total

    def _end_spell(self, why: str = "busy") -> None:
        """(under the lock) The keep-warm's spell under way ended (*why*: counted)."""
        if self._keep_since is None:
            return
        if self._last_pass is not None:
            self._keep_s += max(0.0, self._last_pass - self._keep_since)
        self._keep_since = None
        self.counts[f"keep_ended_{why}"] += 1

    # ------------------------------------------------------------------ may it run
    def refusal(self) -> str:
        """Why no pass may run at all now ("" for none: see the module's notes) - the model's state and the setting."""
        if self._closed:
            return "closed"
        if self._broken:
            return "failed"
        if self.setting() == "off":
            return "off"
        p = self.pipeline
        layout = getattr(p, "layout", None)
        if layout is None or getattr(layout, "failed", False):
            return "no_model"
        s = getattr(p, "settings", None)
        eraser = getattr(p, "art_eraser", None)
        if getattr(s, "detect_model", "on") == "auto" and not (eraser is not None and _ready(eraser)):
            return "no_model"  # ("auto" runs the model only with the inpainting: `Pipeline._detect`)
        if getattr(layout, "_net", None) is None:
            return "not_loaded"
        device = getattr(layout, "_device", "")
        if (device != "cuda" and not _nvidia_through_ggml(device)) or not _planned_on_gpu() or _experimental():
            return "processor"  # (loaded elsewhere, or the session's plan - a failure there - sends it away; the
            # experimental AMD GPU's "cuda" is not NVIDIA's: no pass there, nor on another maker's through ggml)
        return ""

    def keep_refusal(self) -> str:
        """Why the keep-warm does not run a pass now ("" for none): the setting ("turn", "off"), the window
        ("no_window": none to say the viewer is in front; "not_front" for FRONT_GRACE_S), the model (`refusal`), the
        translation program not wholly on the GPU ("translator"), TASlation's own work on the card (`busy`) or ended
        within KEEP_WARM_AFTER_S ("after")."""
        seen, self._seen_busy = self._seen_busy, ""  # (what the look before found, if it got as far as `busy`)
        setting = self.setting()
        if setting != "on":
            return setting
        why = self.refusal()
        if why:
            return why
        if not self._in_front():
            return "not_front" if self.front_of is not None else "no_window"
        if not self._translator_on_gpu():
            return "translator"
        why = self.busy()
        now = self.clock()
        if why:
            self._last_busy = now
            self._seen_busy = why
            return why
        if seen in SEEN_ONLY:
            # (the first look that finds such work over: the pause counts from here, never from the last look that saw
            # it, which was up to a look before its end - more where this thread woke late: after a step behind the
            # reader the keep-warm resumed 0.27 s after it on GitHub's Linux runner, 0.18 s on its macOS runner)
            self._last_busy = now
        if self._last_busy is not None and now - self._last_busy < KEEP_WARM_AFTER_S:
            return "after"
        ended = _last_request_end()
        if ended is not None and time.perf_counter() - ended < KEEP_WARM_AFTER_S:
            return "after"
        return ""

    def _in_front(self) -> bool:
        front_of = self.front_of
        if front_of is None:
            return False
        now = self.clock()
        try:
            front = bool(front_of())
        except Exception:  # noqa: BLE001 - not known: as not in front
            front = False
        if front:
            self._last_front = now
            return True
        return self._last_front is not None and now - self._last_front < FRONT_GRACE_S

    def _translator_on_gpu(self) -> bool:
        share = getattr(getattr(self.pipeline, "translator", None), "gpu_share", None)
        try:
            return callable(share) and share() == 1.0
        except Exception:  # noqa: BLE001 - not known: taken as not
            return False

    # ------------------------------------------------------------------ the thread
    def _run(self) -> None:
        wait: float | None = 0.0  # (a first look at once: with "on" the keep-warm's ticks from it)
        while True:
            self._go.wait(wait)
            if self._closed:
                return
            self._go.clear()
            with self._lock:
                asked, self._asked = self._asked, None
            try:
                if asked is not None:
                    self._turn(asked)
                    wait = 0.0 if self.setting() == "on" else None
                    continue
                wait = self._keep_tick() if self.setting() == "on" and not self._broken else None
            except Exception:  # noqa: BLE001 - never in the way of the window: none again this session
                self._failed()
                wait = None

    def _failed(self) -> None:
        if not self._broken:
            self._broken = True
            LOG.info("the graphics card's warming stopped for the session: a pass of it failed", exc_info=True)
        with self._lock:
            self._end_spell("failed")

    def _keep_tick(self) -> float:
        """One look of the keep-warm's, a pass where it may run; how long until the next look."""
        why = self.keep_refusal()
        if why:
            with self._lock:
                if self._keep_why != why:
                    self._keep_why = why
                self._end_spell(why)
            return BUSY_LOOK_S if why in BUSY else KEEP_LOOK_S
        layout = self.pipeline.layout
        began = self.clock()
        ran = self._pass(layout, None)
        if ran == "ran":
            # (TASlation's own work begun while the pass ran - a job or a detection, which end the spell under way as
            # they begin, a request or a step behind the reader -, or begun and ended: the pass was the spell's last,
            # not the first of a new one. A pass that ended after a job had begun counted a spell of its own, ended at
            # the next look; seen on a slow computer, where the job came while a pass was in flight)
            worked = bool(self.busy())
            with self._lock:
                worked = worked or (self._last_busy is not None and self._last_busy >= began)
                self.counts["keep_forwards"] += 1
                if not worked:
                    self._keep_why = ""
                    if self._keep_since is None:
                        self._keep_since = began
                        self.counts["keep_spells"] += 1
        elif ran == "released":
            with self._lock:
                self._end_spell("released")
        return max(0.0, began + KEEP_WARM_S - self.clock())

    def _turn(self, asked: tuple[str, float, bool, float | None]) -> None:
        """A turn's ask taken up: refused (the model, the setting; "warm" with the card kept warm), or the wake's
        passes until it ends."""
        by, at, warm, idle = asked
        w = Wake(by, at, at, warm=warm, idle=idle)
        why = self.refusal()
        if not why and warm and self.setting() == "on":
            why = "warm"  # (kept warm: nothing more to do)
        with self._lock:
            self._wake = w
            if why:
                w.refused = why
                self.counts[f"refused_{why}"] += 1
                return
            self._stop.clear()
            w.began = self.clock()
            self.counts["woke"] += 1
        try:
            w.end = self._passes(w) or w.end
        except Exception:
            w.end = "failed"
            raise
        finally:
            with self._lock:
                w.ended = self.clock()
                w.flying = None
                self.counts[f"ended_{w.end or 'cap'}"] += 1

    def _passes(self, w: Wake) -> str:
        """A turn's wake: passes back to back - waiting while TASlation's own work uses the card - until it is
        stopped or the cap has passed; why it ended."""
        while True:
            with self._lock:
                if self._stop.is_set() or self._closed:
                    return w.end or ("closed" if self._closed else "detection")
                if self.clock() - w.last_ask >= self.cap_s:
                    return "cap"
            layout = getattr(self.pipeline, "layout", None)
            if self.refusal():
                return "gone"  # (released, sent to the processor, or other settings' meanwhile)
            if self.busy():
                t0 = self.clock()
                self._stop.wait(TURN_BUSY_LOOK_S)  # (at once on a stop)
                w.busy_s += self.clock() - t0
                continue
            ran = self._pass(layout, w)
            if ran == "released":
                return "released"
            if ran == "stopped":
                return w.end or "detection"
            if ran == "in_use":
                self._stop.wait(TURN_BUSY_LOOK_S)

    def _pass(self, layout: Any, w: Wake | None) -> str:
        """One pass of the layout model on a blank square under its lock, taken without waiting: "ran", "in_use" (the
        lock held), "stopped" (a turn's wake *w* stopped, or - for the keep-warm, *w* None - work begun, as it was
        about to run), "released" (a release asked meanwhile, done after it)."""
        import numpy as np

        from .detect.layout import SIZE

        blank = np.full((SIZE, SIZE, 3), 255, np.uint8)
        lock = layout._lock
        if not lock.acquire(blocking=False):
            return "in_use"
        try:
            with self._lock:
                if w is not None and self._stop.is_set():
                    return "stopped"
                if w is None and (self._jobs or self._detecting or self._closed):
                    return "stopped"
                t0 = self.clock()
                if w is not None:
                    w.flying = t0
            layout._holder = HOLDER
            try:
                layout._forward(blank)
            finally:
                t1 = self.clock()
                with self._lock:
                    self._last_pass = t1
                    self.counts["forwards"] += 1
                    if w is not None:
                        w.forwards.append((t0, t1))
                        w.flying = None
                        if w.stop_at is not None and w.waited is None:
                            w.waited = max(0.0, t1 - w.stop_at)  # (the detection waited for this pass)
                layout._holder = "other"
            if getattr(layout, "_release_asked", False):  # (a release asked meanwhile: done now, as `detect` does)
                layout._release_asked = False
                layout._drop()
                return "released"
            return "ran"
        finally:
            lock.release()


def _requests_under_way() -> int:
    try:
        from .ocr import place

        return place.requests_under_way()
    except Exception:  # noqa: BLE001 - not known: none
        return 0


def _last_request_end() -> float | None:
    try:
        from .ocr import place

        return place.last_request_end()
    except Exception:  # noqa: BLE001 - not known: none
        return None


def _planned_on_gpu() -> bool:
    """Whether the session's GPU plan holds the layout model on the GPU (`ocr.place.on_gpu`: no failure there)."""
    try:
        from .ocr import place

        return place.on_gpu(place.LAYOUT)
    except Exception:  # noqa: BLE001 - not known: no pass
        return False


def _nvidia_through_ggml(device: str) -> bool:
    """Whether the model on *device* is on an NVIDIA card through ggml, where torch has no GPU."""
    from .ocr import place
    from .ocr.ggml import client

    return device == place.VULKAN and client.nvidia()


def _experimental() -> bool:
    """Whether the page's models are on an experimental GPU this session (`torchdev.in_use`, without asking: Apple
    silicon's among them): its "cuda" (the AMD GPU's ROCm build) gets no pass, as the keep-warm was measured on NVIDIA's
    CUDA alone."""
    try:
        from . import torchdev

        return torchdev.in_use()
    except Exception:  # noqa: BLE001 - not known: as without it (it reads a value held; it does not fail)
        return False


def _ready(eraser: Any) -> bool:
    try:
        return bool(eraser.ready())
    except Exception:  # noqa: BLE001
        return False


def _ms(seconds: float | None) -> float:
    return round(1000.0 * float(seconds or 0.0), 1)
