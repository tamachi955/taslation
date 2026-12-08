"""A request to the translator that gets no answer (`taslation.translate.chat`, `llama_http.NoAnswer`), against the
fake llama-server on loopback made to take a request and send nothing, go silent in the middle of a stream, answer
after the client's new connection, keep writing slowly, or leave /health silent too: the request is ended at its
bound, the connection closed, the window told once (``ollama.no_answer``), the same request asked once more on a new
connection after one look at /health; no answer a second time, or /health silent, has the server started again once
(`ChatTranslator.restart`, by default the engine's) and the request asked again, and where there is nothing to start
again (or the restart did not bring it back) the request ends with ``ollama.not_answering`` and the client says it does
not answer (``silent``) until the next answer. A stream that keeps writing is left alone; a start that fails ends the
load ahead of a page, and its join with it; a request waiting for a start under way gets its slow note. The log names
the incident without any line of the book."""
from __future__ import annotations

import logging
import threading
import time
from typing import Any

import fake_llama_server
import pytest
from fake_engine import FakeEngine
from fake_llama_server import COMPLETION, FakeLlamaServer

from taslation import llama_server, netguard
from taslation.llama_server import Launch
from taslation.messages import Message
from taslation.translate import TranslationError
from taslation.translate import chat as chat_mod
from taslation.translate import llama_http
from taslation.translate.models import PLAMO
from taslation.translate.plamo import PlamoTranslator

LINE = "こんにちは"
ANSWER = "T:" + LINE  # (the fake's answer to a line: "T:" and the line)
BOUND_S = 0.6  # the no-answer bound for these tests (NO_ANSWER_S)
WAIT_S = 8.0  # how long a test waits for a request to end: without the rule it waits 900 s
HANG_S = 30.0  # how long a silent request or a silent /health keeps silent at most (until the client goes)


class _StandHandler(fake_llama_server._Handler):
    """The fake's handler, a request's *mode* taken from the server's plan as it comes, and /health silent when the
    server says so."""

    server: "Stand"

    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] == "/health" and self.server.health == "silent":
            self.server.paths.append("/health")
            self._wait(HANG_S)  # nothing sent until the client goes (or the test ends)
            self.close_connection = True
            return
        super().do_GET()

    def do_POST(self) -> None:
        server = self.server
        with server._lock:
            mode = server.plan.pop(0) if server.plan else "answer"
            server.modes.append(mode)
        if mode == "silent":  # the request taken and nothing sent, not even the headers
            server.fail("stall", seconds=HANG_S)
        elif mode == "mid":  # the headers and two pieces, then nothing
            server.fail("stall", seconds=HANG_S, after=2)
        super().do_POST()


class Stand(FakeLlamaServer):
    """The fake llama-server, with *plan*: what each request does, in order ("answer", "silent": the request taken
    and nothing sent, "mid": the headers and two pieces, then nothing); *health* "answer" or "silent"; *modes*: what
    each request did."""

    def __init__(self) -> None:
        super().__init__()
        self.RequestHandlerClass = _StandHandler
        self.plan: list[str] = []
        self.modes: list[str] = []
        self.health = "answer"

    def health_asked(self) -> int:
        return self.paths.count("/health")


@pytest.fixture
def stand(monkeypatch):
    server = Stand().start()
    netguard.install(allowed_ports={server.port}, audit_hook=False)
    monkeypatch.setattr(chat_mod, "NO_ANSWER_S", BOUND_S)
    monkeypatch.setattr(chat_mod, "NO_ANSWER_CPU_S", 2 * BOUND_S)
    monkeypatch.setattr(llama_http, "ANSWERS_TIMEOUT", 0.5)
    try:
        yield server
    finally:
        netguard.uninstall()
        server.close()


def _translator(stand: Stand, restart: Any = None) -> tuple[PlamoTranslator, list[Message]]:
    told: list[Message] = []
    t = PlamoTranslator(stand.url, slow_after=0.3)
    t.on_status = told.append
    if restart is not None:
        t.restart = restart
    return t, told


def _asked(t: PlamoTranslator, cancel: threading.Event | None = None) -> dict[str, Any]:
    """A page of one line asked on a thread of its own, waited for at most WAIT_S: what came of it."""
    out: dict[str, Any] = {}
    cancel = cancel if cancel is not None else threading.Event()

    def run() -> None:
        t0 = time.monotonic()
        try:
            out["result"] = t.translate_page([LINE], cancel=cancel)
        except TranslationError as e:
            out["error"] = e.message.code
        finally:
            out["seconds"] = time.monotonic() - t0

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(WAIT_S)
    out["ended"] = not thread.is_alive()
    cancel.set()  # (a request the rule did not end: let go at the test's end)
    return out


def _codes(told: list[Message]) -> list[str]:
    return [m.code for m in told]


class Restarts:
    """A stand-in for `Engine.restart`: what it returns, how often it was asked, and what it does to the server (a
    server started again answers: its plan forgotten, /health answering)."""

    def __init__(self, stand: Stand, gives: Any):
        self.stand, self.gives, self.calls = stand, gives, 0

    def __call__(self, cancel: threading.Event | None = None, on_restarting: Any = None) -> Any:
        self.calls += 1
        if self.gives is not None and on_restarting is not None:  # (a restart under way: True, or one that failed)
            on_restarting()
        if self.gives:
            self.stand.plan.clear()
            self.stand.health = "answer"
        return self.gives


def test_a_request_the_server_takes_and_never_answers_ends_at_its_bound_and_is_asked_again_on_a_new_connection(stand):
    stand.plan = ["silent", "answer"]
    t, told = _translator(stand)
    out = _asked(t)
    assert out["ended"] and out.get("result") == [ANSWER], out
    assert out["seconds"] < BOUND_S + 3.0
    assert stand.modes == ["silent", "answer"] and stand.paths.count(COMPLETION) == 2
    assert stand.gone.wait(2.0)  # (the connection of the first was closed: the second went on a new one)
    assert stand.health_asked() == 1  # (one look at /health before it was asked again)
    assert _codes(told).count("ollama.no_answer") == 1 and t.silent == 0


TURN_S = BOUND_S / 5  # (a reader who turns a page every 6 s against the 30 s bound)
LOOK_S = 0.02  # (`llama_http.POLL_S` in the reader's tests: a request looks at its cancel so often while it waits)


class ReaderClock:
    """The client's clock (`llama_http`'s ``time.monotonic``) for a reader who turns pages (`reader`): it moves by
    LOOK_S at each look a request takes at its cancel while it waits for its first event (`turned`), by the reader's
    gap between two pages (`between`), and by nothing else; a page's request is cancelled once it has waited TURN_S by
    it. Every count is the same on a fast computer and on a slow one: the real seconds of a look, of a turn's timer and
    of the thread's wake-up after it were counted before - on GitHub's macOS runner the requests of three pages
    already reached the 0.6 s bound, where five do by the reader's own pace."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.waits: llama_http.Waits | None = None
        self.looks = 0

    def monotonic(self) -> float:
        return self.now

    def page(self, waits: llama_http.Waits) -> None:
        """A new page turned to: its request's looks from nothing (the client's count of waits, *waits*, read)."""
        self.waits, self.looks = waits, 0

    def turned(self) -> bool:
        """(a request's look at its cancel) Whether the reader has turned on: TURN_S of this page's waiting gone by,
        LOOK_S more at each look while a request waits for its first event (`Waits` counts that time)."""
        if self.waits is not None and self.waits._waiting:
            self.now += LOOK_S
            self.looks += 1
        return self.looks * LOOK_S >= TURN_S - 1e-9

    def between(self, gap: float) -> None:
        """The reader between two pages: no request under way, *gap* seconds by the clock."""
        self.now += gap


class _Turn(threading.Event):
    """A page's cancel, set by the reader's turn (`ReaderClock.turned`)."""

    def __init__(self, clock: ReaderClock) -> None:
        super().__init__()
        self.clock = clock

    def is_set(self) -> bool:
        return super().is_set() or self.clock.turned()


@pytest.fixture
def reader(monkeypatch) -> ReaderClock:
    """The client read by the reader's clock, its requests looking at their cancel every LOOK_S."""
    from types import SimpleNamespace

    clock = ReaderClock()
    monkeypatch.setattr(llama_http, "POLL_S", LOOK_S)
    monkeypatch.setattr(llama_http, "time", SimpleNamespace(monotonic=clock.monotonic))
    return clock


def _reader_turning(t: PlamoTranslator, told: list[Message], most: int, gap: float, clock: ReaderClock) -> int:
    """A reader who turns a page after TURN_S seconds of its request's waiting - each page's request cancelled then
    (`ReaderClock`) - with *gap* seconds between two pages in which nothing is asked; until the window is told
    ``ollama.no_answer`` or *most* pages. The pages turned."""
    from taslation.messages import Cancelled

    turns = 0
    while turns < most and "ollama.no_answer" not in _codes(told):
        turns += 1
        clock.page(t.client.waits)
        try:
            t.translate_page([LINE], cancel=_Turn(clock))
        except Cancelled:
            pass
        clock.between(gap)
    return turns


def test_a_reader_who_turns_before_the_bound_has_the_rule_fire_once_the_waits_add_up_to_it(stand, reader):
    """(the stop of 2026-11-21: the server took every request and answered none, the reader's turns cancelled each
    after 6 to 7 s, and the 30 s bound of a request was never reached) The seconds without a byte are counted over the
    requests in a row that got none, the gaps with no request under way left out: the rule fires once they reach the
    bound, the window told of the seconds waited in all."""
    stand.plan = ["silent"] * 60
    t, told = _translator(stand)
    turns = _reader_turning(t, told, most=15, gap=BOUND_S / 2, clock=reader)
    said = [m for m in told if m.code == "ollama.no_answer"]
    assert said, f"the rule never fired in {turns} pages turned"
    # (0.12 s a page: five pages' waits reach 0.6 s, each cancelled at its look of 0.12 s, the sixth's first look
    # past the bound; the gaps, 0.3 s each, counted would have fired it in the third)
    assert turns == 6
    assert BOUND_S <= said[0].params["seconds"] <= BOUND_S + 0.2
    assert len(said) == 1


def test_the_backlogs_requests_stopped_by_a_turn_are_counted_with_the_page_on_shows(stand, reader):
    """(the work behind the reader, `taslation.backlog`) A request of the backlog's, stopped as a page job comes to
    wait for the worker (its `Preempt`), counts what it waited as a page's request cancelled by a turn does: the pages
    on show and the pages turned past take turns, and the rule fires once their waits add up to the bound."""
    from taslation.backlog import Preempt
    from taslation.messages import Cancelled

    stand.plan = ["silent"] * 60
    t, told = _translator(stand)
    kinds: list[str] = []
    while len(kinds) < 15 and "ollama.no_answer" not in _codes(told):
        behind = len(kinds) % 2 == 1
        kinds.append("behind" if behind else "on show")
        reader.page(t.client.waits)
        # (behind: a page job comes to wait for the worker TURN_S into the backlog's step)
        cancel: Any = Preempt(reader.turned) if behind else _Turn(reader)
        try:
            t.translate_page([LINE], cancel=cancel)
        except Cancelled:
            pass
        reader.between(BOUND_S / 2)
    said = [m for m in told if m.code == "ollama.no_answer"]
    assert said, f"the rule never fired in {len(kinds)} requests"
    assert "behind" in kinds[:-1] and len(kinds) == 6  # (the backlog's waits were counted on the way)
    assert BOUND_S <= said[0].params["seconds"] <= BOUND_S + 0.2 and len(said) == 1


def test_any_answer_between_the_turns_starts_the_count_again(stand, reader):
    """(the guard of the count: three pages turned before their answer, the fourth answered - 0.36 s in a row at
    most)"""
    stand.plan = ["silent", "silent", "silent", "answer"] * 4
    t, told = _translator(stand)
    assert _reader_turning(t, told, most=16, gap=0.05, clock=reader) == 16
    assert "ollama.no_answer" not in _codes(told) and len(stand.modes) == 16


def test_a_stream_silent_in_the_middle_is_no_answer_and_what_came_of_it_is_not_kept(stand):
    stand.plan = ["mid", "answer"]
    t, told = _translator(stand)
    out = _asked(t)
    assert out["ended"] and out.get("result") == [ANSWER], out
    assert stand.modes == ["mid", "answer"]
    assert _codes(told).count("ollama.no_answer") == 1


def test_a_slow_stream_that_keeps_writing_is_left_alone(stand):
    """(the guard of the rule: a stream that writes more slowly than the bound in all, but never pauses that long)"""
    stand.between = BOUND_S / 2  # (a piece every 0.3 s)
    stand.script.append(ANSWER + " " * (8 * fake_llama_server.PIECE - len(ANSWER)))  # (8 pieces: 2.4 s of writing)
    t, told = _translator(stand)
    out = _asked(t)
    assert out["ended"] and out.get("result") == [ANSWER], out
    assert out["seconds"] > 2 * BOUND_S and stand.modes == ["answer"]
    assert "ollama.no_answer" not in _codes(told)


def test_no_answer_twice_has_the_server_started_again_once_and_the_request_asked_again(stand):
    stand.plan = ["silent", "silent", "answer"]
    restart = Restarts(stand, True)
    t, told = _translator(stand, restart)
    out = _asked(t)
    assert out["ended"] and out.get("result") == [ANSWER], out
    assert restart.calls == 1 and stand.modes == ["silent", "silent", "answer"]
    assert _codes(told).count("ollama.no_answer") == 1 and "ollama.restarting" in _codes(told)
    assert t.silent == 0


def test_no_answer_twice_has_the_engine_start_its_server_again(stand, tmp_path):
    """(the restart by default: the engine's, `Engine.restart`; the client pointed at the server it serves then)"""
    stand.plan = ["silent", "silent", "answer"]
    engine = FakeEngine(stand)
    told: list[Message] = []
    t = PlamoTranslator(slow_after=0.3, engine=engine, launch=Launch.make(tmp_path / "plamo.gguf", PLAMO.id, 8192,
                                                                          gpu=False))
    t.on_status = told.append
    out = _asked(t)
    assert out["ended"] and out.get("result") == [ANSWER], out
    assert engine.restarted == 1 and engine.starts == 2 and stand.modes == ["silent", "silent", "answer"]
    assert "ollama.restarting" in _codes(told) and t.silent == 0


def test_with_an_engine_the_silences_in_a_row_stay_one_incident_and_end_the_request(stand, tmp_path):
    """(the engine making sure of its server before the request asked again is no answer of the model's: the incident
    goes on, and a restart that does not bring the server back ends the request, no loop)"""
    stand.plan = ["silent"] * 6
    told: list[Message] = []
    t, engine = _engine_translator(stand, tmp_path)
    engine.restart_ok = False
    t.on_status = told.append
    out = _asked(t)
    assert out["ended"] and out.get("error") == "ollama.not_answering", out
    assert engine.restarted == 1 and len(stand.modes) == 2 and t.silent != 0
    assert _codes(told).count("ollama.no_answer") == 1


def test_health_silent_too_goes_to_the_restart_at_once(stand):
    stand.plan, stand.health = ["silent", "answer"], "silent"
    restart = Restarts(stand, True)
    t, told = _translator(stand, restart)
    out = _asked(t)
    assert out["ended"] and out.get("result") == [ANSWER], out
    assert restart.calls == 1 and stand.modes == ["silent", "answer"]


@pytest.mark.parametrize("gives", [None, False])
def test_nothing_to_restart_or_a_restart_that_failed_ends_the_request_with_the_sentence_and_no_loop(stand, gives):
    """None: there is nothing to start again (no engine serves it); False: the restart did not bring it back (or one
    was made within ten minutes)."""
    stand.plan = ["silent", "silent", "silent", "silent"]
    restart = Restarts(stand, gives)
    t, told = _translator(stand, restart)
    out = _asked(t)
    assert out["ended"] and out.get("error") == "ollama.not_answering", out
    assert restart.calls == 1 and len(stand.modes) == 2  # (asked again once, then the restart asked once)
    # (that it is started again is said only of a restart under way: never when there is nothing to start again)
    assert ("ollama.restarting" in _codes(told)) is (gives is False)
    assert t.silent != 0 and t.endings == 1  # (the backlog pauses while it is so)
    out = _asked(t)  # F5: no answer since - the incident goes on, the request ends after its bound
    assert out["ended"] and out.get("error") == "ollama.not_answering", out
    assert len(stand.modes) == 3 and restart.calls == 2 and t.endings == 2  # (a backlog let go pauses again)
    assert _codes(told).count("ollama.no_answer") == 1  # (once per incident)
    stand.plan = ["answer"]
    assert _asked(t).get("result") == [ANSWER] and t.silent == 0  # (an answer ends the incident)


def test_without_a_way_to_restart_health_silent_ends_the_request_at_once(stand):
    stand.plan, stand.health = ["silent", "answer"], "silent"
    t, told = _translator(stand)
    out = _asked(t)
    assert out["ended"] and out.get("error") == "ollama.not_answering", out
    assert len(stand.modes) == 1


def test_a_cancel_during_the_incident_ends_it_as_a_cancel(stand):
    stand.plan = ["silent", "silent"]
    t, told = _translator(stand)
    cancel = threading.Event()
    out: dict[str, Any] = {}

    def run() -> None:
        try:
            t.translate_page([LINE], cancel=cancel)
        except BaseException as e:  # noqa: BLE001
            out["error"] = type(e).__name__

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    time.sleep(BOUND_S + 0.3)  # (the second request under way)
    cancel.set()
    thread.join(3.0)
    assert not thread.is_alive() and out["error"] == "Cancelled"


def test_the_log_names_the_incident_and_never_a_line(stand, caplog):
    stand.plan = ["silent", "answer"]
    t, _told = _translator(stand)
    with caplog.at_level(logging.INFO, logger="taslation.translate.chat"):
        assert _asked(t).get("result") == [ANSWER]
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "no answer" in text and "asked again" in text and LINE not in text


def _engine_translator(stand: Stand, tmp_path, **engine: Any) -> tuple[PlamoTranslator, FakeEngine]:
    fake_engine = FakeEngine(stand, **engine)
    launch = Launch.make(tmp_path / "plamo.gguf", PLAMO.id, 8192, gpu=False)
    return PlamoTranslator(slow_after=0.3, engine=fake_engine, launch=launch), fake_engine


def test_a_load_ahead_of_the_page_ends_with_the_start_it_waits_for(stand, tmp_path):
    from types import SimpleNamespace

    from taslation.pipeline import LoadAhead

    t, engine = _engine_translator(stand, tmp_path, start_s=0.3, fail_with=llama_server.CODE_NO_ANSWER)
    ahead = LoadAhead(SimpleNamespace(translator=t, warm_page_models=lambda: None), threading.Event())
    ahead.start()
    joined = threading.Thread(target=ahead.join, daemon=True)
    joined.start()
    joined.join(WAIT_S)
    assert not joined.is_alive() and not t._loading.locked()
    assert engine.failure is not None and engine.starts == 0


def test_a_request_waiting_for_a_start_under_way_gets_its_slow_note(stand, tmp_path):
    t, engine = _engine_translator(stand, tmp_path)
    slow: list[float] = []
    assert t._loading.acquire(timeout=1)  # (another thread's start under way)
    try:
        cancel = threading.Event()
        thread = threading.Thread(target=lambda: t.ensure_loaded(cancel, slow.append), daemon=True)
        thread.start()
        deadline = time.monotonic() + 3.0
        while not slow and time.monotonic() < deadline:
            time.sleep(0.02)
        assert slow and slow[0] >= 0.3
    finally:
        t._loading.release()
    thread.join(3.0)
    assert not thread.is_alive() and engine.starts == 1


def test_the_first_byte_may_take_three_times_the_expected_prompt_time_and_never_less_than_the_bound(tmp_path):
    t = PlamoTranslator("http://127.0.0.1:1")
    assert t._no_answer_after(None) == chat_mod.NO_ANSWER_S == 30.0
    assert t._no_answer_after(4.0) == 30.0 and t._no_answer_after(20.0) == 60.0
    t.launch = Launch.make(tmp_path / "plamo.gguf", PLAMO.id, 8192, gpu=False)  # (on the processor: nothing known)
    assert t._no_answer_after(None) == chat_mod.NO_ANSWER_CPU_S == 60.0
    t.launch = Launch.make(tmp_path / "plamo.gguf", PLAMO.id, 8192, gpu=True)
    assert t._no_answer_after(None) == 30.0
    llama_server.mark_gpu_unusable("a test")  # (the GPU found not to work: the processor serves it)
    assert t._no_answer_after(None) == 60.0
    llama_server.forget_gpu_unusable()
    t.launch = None
    assert t._expected_s("x" * 900) is None  # (no request measured yet)
    t._rates.extend([0.001, 0.004])  # (seconds a prompt token took: the slowest counts)
    assert t._expected_s("x" * 900) == pytest.approx(0.004 * 300)  # (`tokens_about`: 900 ASCII characters)
