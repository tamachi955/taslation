"""The graphics card kept ready for the next page (``wake_gpu``: `taslation.gpuwake`). "on", the default: while the
viewer is in front, the layout model and the translator on the GPU and nothing of TASlation's uses the card, the layout
model's pass on a blank square every KEEP_WARM_S; no pass begins once a page job, a detection, a request to the
translator or a step behind the reader has begun (the one in flight the most anything waits for), and it resumes
KEEP_WARM_AFTER_S after that work; out of the front, with the translator on the processor, or after a failed pass (none
again), none. "turn": a turn input (`TurnKeys.on_input`, `on_release`) asks a wake whose
passes run back to back - waiting while TASlation's own work uses the card - until the page's own detection begins
(`GpuWake.stop_for_detection`, `Pipeline._detect`, which waits for the one pass in flight at the most, its wait counted
as the wake's), or the cap from the newest ask has passed, or a page job begun after the ask ends without a detection;
with "on" a turn that finds the card kept warm needs none. "off": nothing. None on the processor or with the model not
loaded. The page's line says what was done; the window asks at a turn input and for a picture whose job waits, says
whether the viewer is in front and starts it; the stand-in's tool sets the switch for a run (``--set wake_gpu=off``).
On the real `LayoutModel`, its pass stood in for (no torch, no GPU): every pass is timed by the thread that runs it."""
from __future__ import annotations

import logging
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from helpers import EN_TEXTS, FakeOcr
from test_turn_follow import _learn, _page_of, keys  # noqa: F401 - the window following the turns, its fixture

from taslation import analysis, gpuwake
from taslation.capture.turnkeys import TurnKeys
from taslation.config import ConfigError, Settings
from taslation.detect.layout import SIZE, LayoutModel
from taslation.gpuwake import KEEP_WARM_AFTER_S, KEEP_WARM_S, WAKE_THREAD, GpuWake
from taslation.ocr import place
from taslation.pipeline import Pipeline
from taslation.translate import DictTranslator
from taslation.ui import turnfollow

ROOT = Path(__file__).resolve().parent.parent
RIGHT = 0x27


class Passes:
    """The model's pass (`LayoutModel._forward`) stood in for: each call recorded - the thread, its start and end, the
    input's shape -, *seconds* long (or until *until*() holds, then *seconds* more), raising with *fail*; with a
    stood-in *clock* (`StoodClock`), each pass moves it on by its ``per_pass``."""

    def __init__(self, model: LayoutModel, seconds: float = 0.02, until=None, fail: bool = False, clock=None) -> None:
        self.seconds, self.until, self.fail, self.clock = seconds, until, fail, clock
        self.calls: list[tuple[str, float, float, tuple]] = []
        self.inside = threading.Event()
        model._forward = self

    def __call__(self, rgb):
        t0 = time.perf_counter()
        self.inside.set()
        try:
            if self.fail:
                raise RuntimeError("the pass failed")
            if self.until is not None and threading.current_thread().name == WAKE_THREAD:
                end = time.monotonic() + 5.0
                while not self.until() and time.monotonic() < end:
                    time.sleep(0.002)
            time.sleep(self.seconds)
            if self.clock is not None and self.clock.per_pass:
                self.clock.move(self.clock.per_pass)
            return []
        finally:
            self.calls.append((threading.current_thread().name, t0, time.perf_counter(), tuple(rgb.shape)))
            self.inside.clear()

    def of(self, name: str = WAKE_THREAD) -> list[tuple[str, float, float, tuple]]:
        return [c for c in self.calls if c[0] == name]


def _model(tmp_path) -> LayoutModel:
    """The real layout model, as loaded on the GPU (its network and its drop stood in for)."""
    m = LayoutModel(tmp_path)
    m._net, m._device = object(), "cuda"

    def drop(device=""):
        m._net, m._device = None, ""

    m._drop = drop
    return m


def _pipeline(model, wake="turn", detect_model="on", eraser=None, share=1.0):
    return SimpleNamespace(settings=SimpleNamespace(wake_gpu=wake, detect_model=detect_model), layout=model,
                           art_eraser=eraser, behind_stop=None, translator=SimpleNamespace(gpu_share=lambda: share))


def _until(cond, timeout: float = 5.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.003)
    return bool(cond())


def _ended(wake: GpuWake) -> bool:
    w = wake._wake
    return w is not None and (w.ended is not None or bool(w.refused))


@pytest.mark.parametrize("name, runs", [("NVIDIA GeForce GTX 1660 Ti", True), ("AMD Radeon RX 6600", False)])
def test_through_ggml_an_nvidia_card_is_woken_at_a_turn_and_never_kept_warm(tmp_path, monkeypatch, name, runs):
    from taslation.ocr.ggml import client

    monkeypatch.setattr(client, "_found", client.Device(name, False, 6144))
    model = _model(tmp_path)
    passes = Passes(model, 0.01)
    model._device = place.VULKAN
    wake = GpuWake(_pipeline(model, wake="on"), cap_s=0.2)
    wake.front_of = lambda: True
    try:
        assert wake.setting() == "turn" and wake.wanted()
        assert wake.refusal() == ("" if runs else "processor")
        wake.start()
        time.sleep(4 * KEEP_WARM_S)
        assert not passes.of()  # (nothing between the turns)
        wake.ask("key")
        assert _until(lambda: _ended(wake))
        assert bool(passes.of()) is runs and "keep_forwards" not in wake.counts
        assert "keep_warm_s" not in wake.facts(None)
        model._device = "cuda"
        assert wake.setting() == "on"  # (CUDA's as ever)
    finally:
        wake.close()


@pytest.fixture(autouse=True)
def on_the_gpu(monkeypatch):
    """The session's plan holds the layout model on the GPU."""
    monkeypatch.setattr(gpuwake, "_planned_on_gpu", lambda: True)


@pytest.fixture
def made():
    """The wakes a test made, closed at its end (their threads stop at their next look)."""
    wakes: list[GpuWake] = []

    def make(*args, **kwargs):
        wake = GpuWake(*args, **kwargs)
        wakes.append(wake)
        return wake

    yield make
    for wake in wakes:
        wake.close()


def _kept(tmp_path, made, seconds=0.02, **given):
    """A wake with "on" whose viewer is in front (``front``: a list of one, the test's to change), its thread started:
    the model, its passes, the wake, the front."""
    model = _model(tmp_path)
    passes = Passes(model, seconds)
    wake = made(_pipeline(model, wake="on", **given))
    front = [True]
    wake.front_of = lambda: front[0]
    wake.start()
    return model, passes, wake, front


# ------------------------------------------------------------------ "on": kept warm while nothing else runs
def test_kept_warm_every_keep_warm_s_while_the_viewer_is_in_front_and_not_once_it_left_the_front(tmp_path, made,
                                                                                                   monkeypatch):
    monkeypatch.setattr(gpuwake, "FRONT_GRACE_S", 0.3)
    _model_, passes, wake, front = _kept(tmp_path, made)
    assert _until(lambda: len(passes.of()) >= 4)
    starts = [c[1] for c in passes.of()]
    assert all(b - a >= KEEP_WARM_S - 0.02 for a, b in zip(starts, starts[1:]))  # (every KEEP_WARM_S, not back to back)
    assert {c[3] for c in passes.calls} == {(SIZE, SIZE, 3)}  # (a blank square of the model's input size)
    front[0] = False
    left = time.perf_counter()
    time.sleep(0.3 + 0.6)
    after = [c for c in passes.of() if c[1] > left + 0.3 + 0.05]
    assert after == []  # (FRONT_GRACE_S more, then none)
    assert wake.keep_refusal() == "not_front" and wake.counters()["keep_ended_not_front"] == 1
    count = len(passes.calls)
    front[0] = True  # (back in front: at once)
    assert _until(lambda: len(passes.calls) > count, 2.0)
    counters = wake.counters()
    assert counters["keep_spells"] == 2 and abs(counters["keep_forwards"] - len(passes.calls)) <= 1
    assert counters["keep_s"] > 0


@pytest.mark.parametrize("work", ["job", "detection", "request", "step"])
def test_no_pass_begins_once_work_of_taslation_s_begins_and_it_resumes_after_the_pause(tmp_path, made, work):
    """(the work begins while a pass is in flight - the third, held until then -: the most it waits for, and the spell
    under way ends with it; the next, once the work is over, is the second. Left to the clock, the work began between
    two passes where the test's thread looked at once, and in a pass where it looked late: on GitHub's macOS runner
    that pass counted a spell of its own, three in all)"""
    model, passes, wake, _front = _kept(tmp_path, made, seconds=0.05)
    held, begun = threading.Event(), [False]
    passes.until = lambda: len(passes.calls) < 2 or (held.set() or begun[0])
    assert _until(lambda: len(passes.of()) >= 2)
    assert held.wait(5.0)  # (the third pass in flight)
    step = [""]
    wake.step_of = lambda: step[0]
    request = None
    began = time.perf_counter()
    if work == "job":
        wake.job_began()
    elif work == "detection":
        wake.stop_for_detection()
    elif work == "request":
        request = place.translating()
        request.__enter__()
    else:
        step[0] = "translate"  # (a translation behind the reader: the translation program's work on the card)
    begun[0] = True  # (the pass in flight ends its *seconds* after the work began)
    time.sleep(0.6)
    during = passes.of()
    assert not [c for c in during if c[1] > began]  # none begun once it began
    assert len([c for c in during if c[2] > began]) <= 1  # ... the one in flight the most anything waited for
    ended = time.perf_counter()
    if work == "job":
        wake.job_ended(None)
    elif work == "detection":
        wake.detection_ended()
    elif work == "request":
        request.__exit__(None, None, None)
    else:
        step[0] = ""
    assert _until(lambda: [c for c in passes.of() if c[1] > ended], 3.0)
    first = min(c[1] for c in passes.of() if c[1] > ended)
    assert KEEP_WARM_AFTER_S - 0.02 <= first - ended < KEEP_WARM_AFTER_S + 0.5  # (resumed after the pause)
    assert _until(lambda: wake.counters()["keep_spells"] == 2)  # (counted as the pass ends)


@pytest.mark.parametrize("work", ["step", "lock"])
def test_the_pause_after_work_known_by_looking_alone_counts_from_the_first_look_that_finds_it_over(tmp_path, made,
                                                                                                   work):
    """A step behind the reader, the model's lock held by a read: no end of theirs is told, the keep-warm's looks find
    it. Here the work ends right before a look (the viewer's front asked at every look, before what uses the card: the
    test's hook), the look before it BUSY_LOOK_S earlier - the worst case, met by the timing of GitHub's Linux runner:
    the pause counted from that look, the keep-warm's pass came a look early there, 0.27 s after the step. Counted from
    the look that finds the work over, never earlier than KEEP_WARM_AFTER_S after it, whatever the looks' timing."""
    model, passes, wake, _front = _kept(tmp_path, made)
    assert _until(lambda: len(passes.of()) >= 2)
    step, looks, ended, end_at = ["translate"], [], [], [None]

    def front_of():  # (every look of the keep-warm's: the work ended right before the one at *end_at*)
        looks.append(time.perf_counter())
        if end_at[0] is not None and len(looks) >= end_at[0] and not ended:
            ended.append(time.perf_counter())
            if work == "step":
                step[0] = ""
            else:
                model._lock.release()  # (a plain lock: the read's end, told by no one)
        return True

    if work == "lock":
        model._lock.acquire()  # (a read: after the pass in flight, if one is)
    else:
        wake.step_of = lambda: step[0]
    wake.front_of = front_of  # (from here every look finds the work under way, until it ends)
    assert _until(lambda: len(looks) >= 4)  # (the work seen at several looks)
    end_at[0] = len(looks) + 2
    assert _until(lambda: ended, 3.0)
    assert _until(lambda: [c for c in passes.of() if c[1] > ended[0]], 3.0)
    first = min(c[1] for c in passes.of() if c[1] > ended[0])
    assert not [c for c in passes.of() if looks[0] < c[1] < ended[0]]  # (none while the work went on)
    assert KEEP_WARM_AFTER_S <= first - ended[0] < KEEP_WARM_AFTER_S + 0.5
    assert wake.counters()[f"keep_ended_{'behind' if work == 'step' else 'in_use'}"] == 1


def test_a_page_s_detection_waits_for_the_keep_warm_s_pass_in_flight_at_the_most_counted_as_the_wake_s(
        sample_page, settings, tmp_path):
    analysis.start(tmp_path / "log", "on")
    settings.detect_model = "on"
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS))
    assert settings.wake_gpu == "on" and isinstance(p.gpu_wake, GpuWake)  # (the pipeline's own: closed below)
    model = _model(tmp_path)
    p.layout = model
    passes = Passes(model, 0.15)
    p.translator.gpu_share = lambda: 1.0
    p.gpu_wake.front_of = lambda: True
    try:
        p.gpu_wake.start()
        assert _until(lambda: len(passes.of()) >= 2)
        assert _until(passes.inside.is_set)
        p.process(sample_page.copy(), use_cache=False)  # (the job begins while a pass is in flight)
    finally:
        p.gpu_wake.close()
    (line,) = [ln for ln in analysis.records() if ln.get("type") == "page"]
    page_pass = [c for c in passes.calls if c[0] != WAKE_THREAD]
    assert len(page_pass) == 1 and line["helpers"]["layout_model"][1] == 1  # (the page's own pass timed as ever)
    assert line["keep_warm_forwards"] >= 2 and line["keep_warm_s"] >= 0.15 and "wake_by" not in line
    assert not [c for c in passes.of() if page_pass[0][1] < c[1] < page_pass[0][2]]  # (none beside the page's)


def test_a_turn_that_finds_the_card_kept_warm_needs_no_wake_and_its_page_says_so(tmp_path, made):
    _model_, passes, wake, _front = _kept(tmp_path, made)
    assert _until(lambda: len(passes.of()) >= 2)
    TurnKeys(on_turn=wake.ask_turn).on_input("key", RIGHT, True)
    assert _until(lambda: _ended(wake))
    taken = wake.stop_for_detection()
    wake.detection_ended()
    facts = wake.facts(taken)
    assert facts["wake_by"] == "key" and facts["warm_at_turn"] is True and facts["wake_refused"] == "warm"
    assert facts["idle_at_turn_ms"] < 1000 * KEEP_WARM_S + 100 and facts["keep_warm_forwards"] >= 2
    assert wake.counters()["refused_warm"] == 1 and "woke" not in wake.counters()


@pytest.mark.parametrize("case, why", [("turn", "turn"), ("off", "off"), ("translator", "translator"),
                                       ("no_window", "no_window"), ("processor", "processor")])
def test_nothing_is_kept_warm_with_turn_or_off_the_translator_on_the_processor_or_no_window(tmp_path, made, case, why):
    model = _model(tmp_path)
    passes = Passes(model)
    wake = made(_pipeline(model, wake=case if case in ("turn", "off") else "on",
                          share=0.0 if case == "translator" else 1.0))
    if case != "no_window":
        wake.front_of = lambda: True
    if case == "processor":
        model._device = "cpu"
    wake.start()
    time.sleep(0.4)
    assert passes.calls == [] and wake.keep_refusal() == why
    assert wake.counters().get("keep_forwards", 0) == 0


def test_a_failed_pass_ends_the_keep_warm_for_the_session_said_once_in_the_log(tmp_path, made, caplog):
    model = _model(tmp_path)
    Passes(model, fail=True)
    wake = made(_pipeline(model, wake="on"))
    wake.front_of = lambda: True
    with caplog.at_level(logging.INFO, logger="taslation.gpuwake"):
        wake.start()
        assert _until(lambda: wake.refusal() == "failed")
        time.sleep(0.3)
        wake.ask("key")
        time.sleep(0.1)
    assert len([r for r in caplog.records if "stopped for the session" in r.getMessage()]) == 1
    assert not model._lock.locked() and wake.counters().get("asked", 0) == 0 and wake.keep_refusal() == "failed"


# ------------------------------------------------------------------ "turn": a turn input to the page's detection
def test_a_turn_input_wakes_the_gpu_until_the_page_s_detection_begins_which_waits_for_one_pass_at_most(tmp_path,
                                                                                                        made):
    model = _model(tmp_path)
    passes = Passes(model, 0.03)
    wake = made(_pipeline(model), cap_s=10.0)
    turns = TurnKeys(on_turn=wake.ask_turn)
    assert turns.on_input("key", RIGHT, True) is not None
    assert _until(lambda: len(passes.of()) >= 3)  # (back to back, on its own thread)
    taken = wake.stop_for_detection()  # (`Pipeline._detect`, right before the page's pass)
    stopped = time.perf_counter()
    model.boxes(np.zeros((300, 400, 3), np.uint8), [(0, 0, 400, 300)])  # (the page's pass, under the model's lock)
    wake.detection_ended()
    (page,) = [c for c in passes.calls if c[0] != WAKE_THREAD]
    assert not [c for c in passes.of() if c[1] > stopped]  # none begun once the detection began
    assert len([c for c in passes.of() if c[2] > stopped]) <= 1  # ... it waited for one in flight at most
    assert page[1] - stopped < 0.03 + 0.25
    assert _until(lambda: taken.ended is not None)
    facts = wake.facts(taken)
    assert facts["wake_by"] == "key" and facts["wake_end"] == "detection" and facts["wake_forwards"] >= 3
    assert 0.0 <= facts["wake_waited_ms"] < 30.0 + 250.0 and facts["wake_lead_ms"] >= facts["wake_ms"] >= 0.0
    assert facts["wake_first_ms"] >= 20.0 and facts["warm_at_turn"] is False and "wake_refused" not in facts
    assert "keep_warm_s" not in facts and facts["wake_busy_ms"] == 0.0
    counts = wake.counters()
    assert counts["asked"] == 1 and counts["woke"] == 1 and counts["ended_detection"] == 1
    time.sleep(0.1)
    assert len(passes.of()) == counts["forwards"]  # (nothing after it)
    assert wake.facts(wake.stop_for_detection()) == {}  # (taken once: the next detection has none)
    wake.detection_ended()


def test_the_page_line_says_what_the_wake_did_and_its_wait_for_the_pass_in_flight_is_the_wake_s(sample_page, settings,
                                                                                                  tmp_path):
    analysis.start(tmp_path / "log", "on")
    settings.detect_model = "on"
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS))
    model = _model(tmp_path)
    # (the wake's pass in flight as the page's detection begins: it ends 50 ms after the stop, never before)
    passes = Passes(model, 0.05, until=lambda: p.gpu_wake._stop.is_set())
    p.layout = model
    try:
        p.gpu_wake.ask("wheel")  # ("on" with no window to keep it warm: woken at the turn)
        assert _until(passes.inside.is_set)
        p.process(sample_page.copy(), use_cache=False)
    finally:
        p.gpu_wake.close()
    (line,) = [ln for ln in analysis.records() if ln.get("type") == "page"]
    assert line["wake_by"] == "wheel" and line["wake_end"] == "detection" and line["wake_forwards"] >= 1
    assert line["wake_waited_ms"] >= 30.0 and line["counts"]["layout_model.waits.wake"] == 1
    assert line["helpers"]["layout_model"][1] == 1  # (the page's own pass timed as ever, the wake's none)
    assert len(passes.of()) == 1 and line["warm_at_turn"] is False and line["keep_warm_s"] == 0.0


@pytest.mark.parametrize("work", ["job", "request", "behind", "in_use"])
def test_a_turn_s_wake_waits_while_taslation_s_own_work_uses_the_card(tmp_path, made, work):
    model = _model(tmp_path)
    passes = Passes(model, 0.02)
    p = _pipeline(model)
    wake = made(p, cap_s=10.0)
    request = None
    if work == "job":  # (the page left, finishing)
        wake.job_began()
    elif work == "request":
        request = place.translating()
        request.__enter__()
    elif work == "behind":
        wake.step_of = lambda: "read"
    else:
        model._lock.acquire()
    wake.ask("key")
    time.sleep(0.2)
    assert passes.calls == [] and wake.busy() == work
    if work == "job":
        wake.job_ended(wake.clock() - 10)  # (it began before the ask: the wake goes on)
    elif work == "request":
        request.__exit__(None, None, None)
    elif work == "behind":
        wake.step_of = lambda: ""
    else:
        model._lock.release()
    assert _until(lambda: len(passes.of()) >= 1)
    taken = wake.stop_for_detection()
    wake.detection_ended()
    assert wake.facts(taken)["wake_busy_ms"] >= 150.0


def test_a_page_job_begun_after_the_ask_that_ends_without_a_detection_stops_it_and_one_begun_before_does_not(
        tmp_path, made):
    model = _model(tmp_path)
    Passes(model, 0.02)
    wake = made(_pipeline(model), cap_s=10.0)
    before = wake.clock()
    wake.ask("key")
    assert _until(lambda: wake.counters().get("forwards", 0) >= 1)
    wake.job_ended(before)  # (the page the turn left: its job began before the ask)
    time.sleep(0.1)
    assert not _ended(wake)
    wake.job_ended(wake.clock())  # (the page the turn brought, drawn from the cache)
    assert _until(lambda: _ended(wake))
    assert wake._wake.end == "job" and wake.counters()["ended_job"] == 1


class StoodClock:
    """The wake's clock stood in for (`GpuWake`'s *clock*): its time moves only when the test moves it (`move`) and
    by *per_pass* seconds within each pass of the model's (`Passes` with this clock), never by itself - so that what a
    test proves of the cap does not hang on how fast the runner is. The times are sums of binary fractions, exact."""

    def __init__(self, now: float = 100.0) -> None:
        self.now = float(now)
        self.per_pass = 0.0
        self._lock = threading.Lock()

    def __call__(self) -> float:
        return self.now

    def move(self, seconds: float) -> None:
        with self._lock:  # (the test's thread and the wake's - a pass - may move it; never both at once)
            self.now += seconds


class CountedWaits(threading.Event):
    """The wake's stop event (`GpuWake._stop`), every wait of the wake's thread on it counted (its timeout)."""

    def __init__(self) -> None:
        super().__init__()
        self.waits: list[float | None] = []

    def wait(self, timeout: float | None = None) -> bool:
        if threading.current_thread().name == WAKE_THREAD:
            self.waits.append(timeout)
        return super().wait(timeout)


def test_the_cap_ends_a_wake_counted_from_the_newest_ask(tmp_path, made):
    """On a stood-in clock (`StoodClock`): GitHub's macOS runner once took longer than the 0.25 s cap between the
    second wake's start and the turn that was to extend it (ci/linux-33), and on the wall clock the wake had ended by
    then. Here the clock stands still but for the passes (62.5 ms each of it in the first wake) and the test's own
    moves, so the cap's arithmetic is proved exactly, however slowly the runner runs the threads."""
    model = _model(tmp_path)
    clock = StoodClock()
    passes = Passes(model, 0.02, clock=clock)  # (each pass a real 20 ms as well: the thread never spins)
    wake = made(_pipeline(model), clock=clock, cap_s=0.25)
    stop = wake._stop = CountedWaits()
    clock.per_pass = 1 / 16
    wake.ask("key")
    assert _until(lambda: _ended(wake))
    w = wake._wake
    # passes back to back from the ask until the cap - as many as fit at the length they took: four of 62.5 ms in
    # 0.25 s -, each begun as the ask or the pass before ended (no time of the clock's between them, and no wait of the
    # thread's: a wait would be a pause between passes), the look before the last finding the cap not reached yet, the
    # one after it (at 0.25 s exactly: the cap reached) ending the wake at once
    ends = [w.asked] + [t1 for _, t1 in w.forwards]
    gaps = [t0 - end for (t0, _), end in zip(w.forwards, ends)]
    assert w.end == "cap" and len(w.forwards) == 4 and gaps == [0.0] * 4 and stop.waits == []
    assert ends[-2] - w.asked == 0.1875 < 0.25 == w.ended - w.asked and w.ended == ends[-1]
    clock.per_pass = 0.0  # (from here on the clock moves by the test's hand alone)
    wake.ask("key")  # (another turn: a wake of its own)
    assert _until(lambda: wake._wake is not w and wake._wake.began is not None)
    second = wake._wake
    clock.move(0.125)
    wake.ask("wheel")  # (a turn while it runs: it goes on, the cap from now - the wake cannot have ended meanwhile)
    clock.move(0.1875)  # (past the first ask's cap, short of the second's: 0.3125 s after the first)
    seen = len(passes.of())
    assert _until(lambda: len(passes.of()) >= seen + 2)  # (the thread has looked at the cap since the clock moved)
    assert second.ended is None and second.end == ""
    clock.move(0.0625)  # (the newest ask's cap reached: 0.375 s after the first ask)
    assert _until(lambda: second.ended is not None)
    assert second.end == "cap" and second.ended - second.asked == 0.125 + 0.25 and second.by == "key"
    assert second.last_ask - second.asked == 0.125 and stop.waits == []
    assert wake.counters()["extended"] == 1 and wake.counters()["ended_cap"] == 2


def test_with_the_switch_off_nothing_is_asked_nor_started(tmp_path, made):
    model = _model(tmp_path)
    passes = Passes(model)
    wake = made(_pipeline(model, wake="off"))
    TurnKeys(on_turn=wake.ask_turn).on_input("key", RIGHT, True)
    wake.ask("click")
    time.sleep(0.1)
    assert not wake.started() and wake.counters() == {"keep_s": 0.0} and passes.calls == [] and wake.refusal() == "off"
    assert not GpuWake(SimpleNamespace(settings=SimpleNamespace(), layout=model)).wanted()  # (a stand-in's settings)


@pytest.mark.parametrize("case, why", [
    ("processor", "processor"), ("plan", "processor"), ("not_loaded", "not_loaded"), ("none", "no_model"),
    ("failed", "no_model"), ("auto_no_eraser", "no_model")])
def test_no_wake_on_the_processor_nor_for_a_model_not_loaded(tmp_path, made, monkeypatch, case, why):
    model = _model(tmp_path)
    passes = Passes(model)
    p = _pipeline(model)
    wake = made(p)
    if case == "processor":
        model._device = "cpu"
    elif case == "plan":  # (the session's plan sends it to the processor: a failure on the GPU)
        monkeypatch.setattr(gpuwake, "_planned_on_gpu", lambda: False)
    elif case == "not_loaded":  # (it is never loaded for this)
        model._net = None
    elif case == "none":
        p.layout = None
    elif case == "failed":
        model.failed = True
    elif case == "auto_no_eraser":  # ("auto" runs the model only with the inpainting ready)
        p.settings.detect_model = "auto"
    assert wake.refusal() == why
    wake.ask("key")
    assert _until(lambda: wake.counters().get(f"refused_{why}", 0) == 1)
    assert passes.calls == [] and "woke" not in wake.counters()
    assert wake.facts(wake.stop_for_detection()) == {"wake_by": "key", "warm_at_turn": False, "wake_refused": why}
    wake.detection_ended()
    if case == "auto_no_eraser":  # (with the inpainting ready, "auto" runs it)
        p.art_eraser = SimpleNamespace(ready=lambda: True)
        assert wake.refusal() == ""


def test_a_release_asked_while_it_runs_is_done_after_its_pass_and_a_failed_pass_ends_the_wakes(tmp_path, made):
    model = _model(tmp_path)
    passes = Passes(model, 0.02)
    wake = made(_pipeline(model), cap_s=10.0)
    model._release_asked = True  # (`LayoutModel.release` while the model was at work)
    wake.ask("key")
    assert _until(lambda: _ended(wake))
    assert wake._wake.end == "released" and model._net is None and not model._release_asked
    assert not model._lock.locked() and len(passes.calls) == 1 and model._holder == "other"
    model = _model(tmp_path)
    Passes(model, fail=True)
    wake = made(_pipeline(model), cap_s=10.0)
    wake.ask("key")
    assert _until(lambda: _ended(wake))
    assert wake._wake.end == "failed" and wake.refusal() == "failed" and not model._lock.locked()
    asked = wake.counters()["asked"]
    wake.ask("key")
    assert wake.counters()["asked"] == asked  # (none again this session)


def test_the_lock_s_holder_is_the_wake_while_its_pass_runs_and_closing_it_stops_it(tmp_path, made):
    model = _model(tmp_path)
    holders: list[str] = []
    passes = Passes(model, 0.02)
    inner = passes.__call__

    def seen(rgb):
        holders.append(model._holder)
        return inner(rgb)

    model._forward = seen
    wake = made(_pipeline(model), cap_s=10.0)
    wake.ask("click")
    assert _until(lambda: len(holders) >= 2)
    wake.close()
    assert _until(lambda: _ended(wake))
    assert set(holders) == {"wake"} and wake._wake.end in ("closed", "detection")
    count = len(passes.calls)
    wake.ask("key")
    time.sleep(0.1)
    assert len(passes.calls) == count


# ------------------------------------------------------------------ the window
def test_the_window_asks_it_at_a_turn_input_starts_its_thread_says_the_front_and_closes_it(tmp_path, monkeypatch):
    class Recorder:
        def __init__(self):
            self.asks, self.step_of, self.front_of, self.closed = [], None, None, False
            self.thread = False

        def wanted(self):
            return True

        def started(self):
            return self.thread

        def start(self):
            self.thread = True

        def ask(self, by):
            self.asks.append(by)

        def counters(self):
            return {"asked": float(len(self.asks))}

        def close(self):
            self.closed = True

    class Waker:
        def __init__(self, widget):
            self.wakes = self.sent = self.failed = 0

        def wake(self):
            self.wakes += 1

        def stop(self):
            pass

    class Win(turnfollow.TurnFollowMixin):
        def __init__(self):
            self.settings = SimpleNamespace(follow_turns="keys")
            self.selected = None
            self.pipeline = SimpleNamespace(gpu_wake=Recorder())

        def bind(self, *args, **kwargs):
            pass

        def _turns_watch(self, hwnd):
            pass

    monkeypatch.setattr(turnfollow, "wgc", SimpleNamespace(route=lambda: "WGC", ROUTE="WGC", secure=lambda hwnd: None,
                                                           add_change_listener=lambda f: None,
                                                           remove_change_listener=lambda f: None))
    monkeypatch.setattr(turnfollow, "Waker", Waker)
    minimised = [False]
    monkeypatch.setattr(turnfollow, "window_minimised", lambda hwnd: minimised[0])
    w = Win()
    rec = w.pipeline.gpu_wake
    assert w._turns_begin() and rec.thread and rec.step_of is not None  # (started: kept warm from now on)
    assert rec.front_of() is False  # (no viewer chosen)
    w.selected = SimpleNamespace(hwnd=77)
    w._following = SimpleNamespace(owner="viewer")
    assert rec.front_of() is True
    w._following.owner = "own"  # (TASlation's own window over the viewer: in front all the same)
    assert rec.front_of() is True
    minimised[0] = True
    assert rec.front_of() is False
    minimised[0] = False
    w._following.owner = "other"
    assert rec.front_of() is False
    assert rec.step_of() == ""  # (no work behind the reader)
    w._backlog = SimpleNamespace(doing="translate", _ahead=None)
    assert rec.step_of() == "translate"
    alive = SimpleNamespace(thread=SimpleNamespace(is_alive=lambda: True))
    w._backlog = SimpleNamespace(doing="translate", _ahead=alive)
    assert rec.step_of() == "read"  # (the read ahead beside the translation)
    keys_ = w._turn_state.keys
    keys_.on_input("key", RIGHT, True)
    keys_.on_input("wheel", -120, True)
    keys_.on_input("key", 0x41, True)  # (no turn key: nothing)
    keys_.on_press(10, 10, True)
    keys_.on_release(11, 10, True)
    assert rec.asks == ["key", "wheel", "click"]
    assert w._turns_counters()["gpu_wake_asked"] == 3.0
    w._turns_end()
    assert rec.closed


def test_a_turn_input_s_ask_that_fails_never_stands_in_the_way_of_the_turn():
    def broken(turn):
        raise RuntimeError("no")

    woken = []
    turns = TurnKeys(wake=lambda: woken.append(1), on_turn=broken)
    assert turns.on_input("key", RIGHT, True) is not None and woken == [1] and len(turns.take()) == 1


@pytest.mark.parametrize("soft_first", [True, False], ids=["soft-first", "sharp-at-once"])
def test_a_picture_whose_job_waits_asks_it_once_and_one_read_at_once_does_not(keys, soft_first):  # noqa: F811
    """(no input the window can see - a viewer turned by its own script, a page come with no key -: on a viewer that
    draws soft first the job comes with the sharp picture, the card woken meanwhile; a page drawn sharp at once is read
    at once, nothing to hide a wake in)"""
    w, worker = keys.make()
    asks: list[str] = []
    w.pipeline.gpu_wake = SimpleNamespace(ask=asks.append, counters=dict, close=lambda: None, step_of=lambda: "",
                                          front_of=lambda: True, started=lambda: True, wanted=lambda: True)
    _learn(keys, w, soft_first)
    asks.clear()
    keys.show(w, *_page_of(8, soft_first))
    assert worker.one("8").gate.confirmed and worker.of("8s") == []
    assert asks == (["frame"] if soft_first else [])


# ------------------------------------------------------------------ what is said, the switch, the tool
def test_the_session_s_tables_say_how_long_it_was_kept_warm_and_how_often_a_turn_met_a_warm_card():
    def page(n, ms, **facts):
        return {"type": "page", "n": n, "ms": 900.0, "outcome": "done", "helpers": {"layout_model": [ms, 1]},
                **facts}

    lines = [page(1, 320.0, keep_warm_s=0.0, keep_warm_forwards=0),
             page(2, 70.0, keep_warm_s=4.5, keep_warm_forwards=30, wake_by="key", warm_at_turn=True,
                  idle_at_turn_ms=80.0, wake_refused="warm"),
             page(3, 90.0, keep_warm_s=9.0, keep_warm_forwards=60, wake_by="key", warm_at_turn=False,
                  idle_at_turn_ms=200.0, wake_ms=120.0, wake_forwards=2, wake_first_ms=60.0, wake_last_ms=60.0,
                  wake_lead_ms=150.0, wake_waited_ms=20.0, wake_busy_ms=0.0, wake_end="detection")]
    text = "\n".join(analysis.wake_lines(lines))
    assert "GPU kept warm: 9.0 s, 60 passes" in text
    assert "2 pages' detections took a turn, 1 met a card kept warm (idle at the turn median 140 ms)" in text
    assert "refused: warm 1" in text and "kept warm or woken 80 / " in text and "the other pages read 320 / " in text
    assert analysis.wake_lines([page(1, 300.0)]) == []


def test_the_switch_is_on_by_default_has_three_values_and_is_said_in_the_example_and_both_manuals(tmp_path):
    assert Settings().wake_gpu == "on"
    for value in ("on", "turn", "off"):
        Settings(wake_gpu=value).validate()
    with pytest.raises(ConfigError, match="'on', 'turn' or 'off'"):
        Settings(wake_gpu="yes").validate()
    path = tmp_path / "taslation.toml"
    path.write_text('wake_gpu = "turn"\n', encoding="utf-8")
    loaded = Settings.from_toml(path)
    assert loaded.wake_gpu == "turn" and loaded.ignored_keys == ()
    assert 'wake_gpu = "on"' in (ROOT / "taslation.toml.example").read_text(encoding="utf-8")
    for manual in ("docs/MANUAL.md", "docs/MANUAL.ja.md"):
        text = (ROOT / manual).read_text(encoding="utf-8")
        assert "`wake_gpu" in text and 'wake_gpu = "on"' in text and '"turn"' in text and "95 W" in text, manual
    from taslation.ui.dialogs import settings as dialog

    assert "wake_gpu" not in dialog.KEYS  # (the file's alone)


def test_the_stand_in_s_tool_sets_it_for_a_run_and_refuses_what_is_no_setting(tmp_path):
    sys.path.insert(0, str(ROOT / "tools"))
    import standin_e2e

    args = standin_e2e.parse(["--out", str(tmp_path / "out"), "--set", "wake_gpu=turn", "--set", "settle_ms=900"])
    assert args.set == ["wake_gpu=turn", "settle_ms=900"]
    s = Settings(state_dir=tmp_path, models_dir=tmp_path)
    assert standin_e2e.set_settings(s, args.set) == {"wake_gpu": "turn", "settle_ms": 900}
    assert s.wake_gpu == "turn" and s.settle_ms == 900
    assert standin_e2e.set_settings(s, ["early_start=off", "text_scale=1.1"]) == {"early_start": False,
                                                                                 "text_scale": 1.1}
    for wrong in ("wake_gpu", "no_such_setting=1", "early_start=maybe", "settle_ms=soon", "margins=1"):
        with pytest.raises(SystemExit):
            standin_e2e.set_settings(s, [wrong])
    if sys.platform == "win32":  # (judged before anything starts: no window, no server)
        with pytest.raises(SystemExit, match="wake_gpu must be"):
            standin_e2e.main(["--out", str(tmp_path / "out"), "--set", "wake_gpu=maybe"])
