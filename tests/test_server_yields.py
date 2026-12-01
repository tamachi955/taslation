"""The work behind the reader yields the processor (`llama_server.Engine.asking_behind`, `before_request`): a step of
the backlog that asks the translator has the server the engine serves compute one priority class lower from the step's
start until a request that is not the backlog's has the server compute; it then goes back to the class it had, never
above normal. Only the server this engine serves and no other live TASlation uses, never one at idle already. What the
backlog and the translator say to the engine, with fakes under it, then on a stand-in of this test's own (``python
-c``), never on llama-server; invented lines only. The engine's record, adoption, start: tests/test_llama_server.py."""
from __future__ import annotations

import contextlib
import subprocess
import sys
import threading
import time

import pytest
from conftest import windows_only
from fake_engine import FakeEngine
from fake_llama_server import FakeLlamaServer
from helpers import EN_TEXTS
from test_backlog import Turning, _confirmed, _drain, _job, _pipeline

from taslation import llama_server
from taslation.backlog import Backlog
from taslation.llama_server import ABOVE_NORMAL_PRIORITY_CLASS as ABOVE
from taslation.llama_server import BELOW_NORMAL_PRIORITY_CLASS as BELOW
from taslation.llama_server import IDLE_PRIORITY_CLASS as IDLE
from taslation.llama_server import NORMAL_PRIORITY_CLASS as NORMAL
from taslation.llama_server import Engine, ProcessInfo
from taslation.translate import ChatTranslator, DictTranslator

pytestmark = windows_only  # (Windows' priority classes: elsewhere nothing is lowered)

URL = "http://127.0.0.1:50111"
REAL_SET = llama_server.set_priority_class  # (conftest refuses it during a test; the stand-in's tests put it back)
SERVER = (501, 11)
OTHER = (39001, 7)  # another TASlation's process, running


class Classes:
    """The processes as the code sees them: each one's priority class, the looks at them and the changes made."""

    def __init__(self):
        self.of = {SERVER: NORMAL}
        self.looks = 0
        self.sets: list[tuple[tuple[int, int], int]] = []
        self.refuse: set[tuple[int, int]] = set()

    def get(self, pid, started):
        self.looks += 1
        return self.of.get((pid, started))

    def set(self, pid, started, value):
        if (pid, started) not in self.of or (pid, started) in self.refuse:
            return False
        self.sets.append(((pid, started), value))
        self.of[(pid, started)] = value
        return True


@pytest.fixture
def classes(monkeypatch):
    c = Classes()
    monkeypatch.setattr(llama_server, "priority_class", c.get)
    monkeypatch.setattr(llama_server, "set_priority_class", c.set)
    return c


def _serving(pid: int, started: int, exe: str | None = None, users: list[dict] | None = None) -> Engine:
    """An engine that serves the server (*pid*, *started*) as it does after a start without a state folder: its entry
    in the engine's memory, with this engine and *users* as its users."""
    engine = Engine(None, None, idle_thread=False)
    engine._entry = {"pid": pid, "started": started, "exe": exe, "url": URL, "users": [engine._me(), *(users or [])]}
    engine._memory = [engine._entry]
    return engine


def _done(engine: Engine) -> None:
    """The engine ended without stopping anything: the server is the fake's, or a stand-in this test ends itself."""
    engine._clear()
    engine.finish()


@pytest.fixture
def engine(monkeypatch):
    e = _serving(*SERVER)
    monkeypatch.setattr(e, "_running", lambda: True)
    yield e
    _done(e)


def test_the_backlog_s_requests_are_computed_low_until_a_request_of_another_s(classes, engine):
    with engine.asking_behind():
        assert classes.of == {SERVER: BELOW} and engine.server_yields()
        engine.before_request()  # (the backlog's own request: it stays low)
        assert classes.of == {SERVER: BELOW}
    assert classes.of == {SERVER: BELOW}  # (not as the step ends: its request given up may compute on)
    engine.before_request()  # (the page on show's first request)
    assert classes.of == {SERVER: NORMAL} and not engine.server_yields()
    done, looks = len(classes.sets), classes.looks
    engine.before_request()
    assert len(classes.sets) == done and classes.looks == looks  # (none lowered: nothing asked of Windows)


def test_each_goes_back_to_the_class_the_server_had_never_above_normal_and_a_low_one_is_never_raised(classes, engine):
    classes.of[SERVER] = BELOW  # (a job started at below normal: one class lower all the same)
    with engine.asking_behind():
        assert engine.server_yields() and classes.of[SERVER] == IDLE
    engine.before_request()
    assert classes.of[SERVER] == BELOW

    classes.of[SERVER] = IDLE  # (idle already: nothing changed, nothing set back)
    classes.sets.clear()
    with engine.asking_behind():
        assert not engine.server_yields()
    engine.before_request()
    assert classes.sets == [] and classes.of[SERVER] == IDLE

    classes.of[SERVER] = ABOVE  # (TASlation's own class, which the server it started got)
    with engine.asking_behind():
        assert classes.of[SERVER] == BELOW
    engine.before_request()  # (the request that has it compute for the page on show: never above the viewer)
    assert classes.of[SERVER] == NORMAL


def test_a_server_this_engine_does_not_serve_or_shares_is_never_touched(classes, engine, monkeypatch):
    unserved = Engine(None, None, idle_thread=False)  # (no server served: nothing to lower)
    try:
        with unserved.asking_behind():
            unserved.before_request()
        unserved.before_request(True)
    finally:
        unserved.finish()
    assert classes.sets == [] and classes.looks == 0

    real_info = llama_server.process_info
    theirs = ProcessInfo("C:/Python/python.exe", OTHER[1])
    monkeypatch.setattr(llama_server, "process_info", lambda pid: theirs if pid == OTHER[0] else real_info(pid))
    engine._entry["users"].append({"pid": OTHER[0], "started": OTHER[1], "engine": "theirs"})
    with engine.asking_behind():  # (another TASlation uses it: its reader's work is not behind ours)
        assert not engine.server_yields()
    assert classes.sets == []
    engine._entry["users"][-1]["started"] = OTHER[1] + 1  # (a user that no longer runs: a number reused since)
    with engine.asking_behind():
        assert engine.server_yields() and classes.of[SERVER] == BELOW
    engine.before_request()

    monkeypatch.setattr(engine, "_running", lambda: False)  # (the server served has ended)
    classes.sets.clear()
    with engine.asking_behind():
        assert not engine.server_yields()
    assert classes.sets == []


def test_a_process_that_cannot_be_set_is_left_and_nothing_raises(classes, engine, monkeypatch):
    classes.refuse = {SERVER}
    with engine.asking_behind():
        assert not engine.server_yields()
    engine.before_request()
    assert classes.sets == [] and classes.of[SERVER] == NORMAL

    def broken(*_a):
        raise OSError("gone")

    monkeypatch.setattr(llama_server, "priority_class", broken)
    classes.refuse = set()
    with engine.asking_behind():  # (the step asks all the same, at the server's own class)
        assert not engine.server_yields()
    engine.before_request(True)  # (and so does a request)
    assert classes.sets == []

    monkeypatch.setattr(llama_server, "priority_class", classes.get)
    with engine.asking_behind():
        assert classes.of[SERVER] == BELOW
    classes.refuse = {SERVER}  # (lowered, then not set back: the request goes all the same, the yield forgotten)
    engine.before_request()
    assert not engine.server_yields()


def test_a_request_of_another_thread_is_no_backlog_s(classes, engine):
    lowered = threading.Event()
    go_on = threading.Event()

    def step():
        with engine.asking_behind():
            lowered.set()
            go_on.wait(5)

    thread = threading.Thread(target=step)
    thread.start()
    assert lowered.wait(5)
    engine.before_request()  # (a load for the page on show, on a thread of its own)
    assert classes.of == {SERVER: NORMAL}
    go_on.set()
    thread.join(5)


def test_the_backlog_s_translation_step_asks_behind_the_reader(settings, sample_page):
    engine = FakeEngine()
    asked: list[bool] = []

    class Served(DictTranslator):
        """A translator its engine serves, as `ChatTranslator` is (`ChatTranslator.asking_behind`)."""

        def asking_behind(self):
            asked.append(True)
            return engine.asking_behind()

        def translate_page(self, texts, *args, **kwargs):
            engine.before_request()  # (each request, as the client says it: `ChatTranslator._before_request`)
            return super().translate_page(texts, *args, **kwargs)

    b = Backlog(lambda kind, **data: None)
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1))
    _job(p, b, sample_page, _confirmed())  # (turned past after its first line: caught)
    assert len(b.entries) == 1
    p.translator = Served(EN_TEXTS)
    assert "translate" in _drain(p, b)
    assert asked == [True] and engine.behind_seen and all(engine.behind_seen)
    engine.before_request()  # (the step over: the worker's next request is the page's)
    assert engine.behind_seen[-1] is False


def test_the_translator_says_each_request_before_it_is_sent_and_each_answer_as_it_begins():
    with FakeLlamaServer() as fake:
        engine = FakeEngine(fake)
        translator = ChatTranslator(url=fake.url, model="qwen3.5:4b", engine=engine)  # (no launch: nothing served)
        messages = [{"role": "user", "content": "notes"}]
        translator.client.chat(messages, max_tokens=8)  # (in one piece)
        translator.client.chat(messages, max_tokens=8, cancel=threading.Event())  # (streamed)
        translator.client.complete("A prompt.", max_tokens=4)
        assert translator.client.health() == "ok" and translator.client.props()  # (looks: nothing computed)
        with translator.asking_behind():
            translator.client.chat(messages, max_tokens=8, cancel=threading.Event())
    assert engine.behind_seen == [False, False, False, True]
    assert engine.touches == 4 and engine.answers == 4  # (the idle timer and the class: per request computed)


def test_a_translator_without_an_engine_asks_as_ever():
    with FakeLlamaServer() as fake:
        translator = ChatTranslator(url=fake.url, model="qwen3.5:4b")
        with translator.asking_behind():
            assert translator.client.chat([{"role": "user", "content": "notes"}], max_tokens=8).text


# ------------------------------------------------------------------------------------------ on a stand-in of its own
BASE_PYTHON = getattr(sys, "_base_executable", "") or sys.executable
SLEEPER = "import time; time.sleep(60)"  # (the server as a stand-in: a process that computes nothing)


@pytest.fixture
def stand_in(monkeypatch):
    monkeypatch.setattr(llama_server, "set_priority_class", REAL_SET)
    procs: list[subprocess.Popen] = []

    def start() -> tuple[int, int, str]:
        proc = subprocess.Popen([BASE_PYTHON, "-I", "-S", "-c", SLEEPER], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
        procs.append(proc)
        deadline = time.monotonic() + 10
        info = llama_server.process_info(proc.pid)
        while info is None and time.monotonic() < deadline:
            time.sleep(0.05)
            info = llama_server.process_info(proc.pid)
        assert info is not None
        return proc.pid, info.started, info.exe

    yield start
    for proc in procs:  # (this test's own processes alone)
        with contextlib.suppress(OSError):
            proc.kill()
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            proc.wait(10)


def test_the_server_computes_low_and_goes_back(stand_in):
    pid, started, exe = stand_in()
    had = llama_server.priority_class(pid, started)  # (as this test's process: normal, or below normal on a runner)
    low = llama_server.lower_class(had)
    assert had in (NORMAL, BELOW) and low in (BELOW, IDLE) and low != had
    engine = _serving(pid, started, exe)
    try:
        assert engine._running()  # (by its number, its start and its program, as the record names it)
        with engine.asking_behind():
            assert llama_server.priority_class(pid, started) == low and engine.server_yields()
        engine.before_request()
        assert llama_server.priority_class(pid, started) == had
        assert REAL_SET(pid, started, ABOVE)  # (put above normal by someone: levelled at the next answer)
        assert engine.level() and llama_server.priority_class(pid, started) == NORMAL
    finally:
        _done(engine)


def test_a_server_another_taslation_uses_is_left_as_it_is(stand_in):
    pid, started, exe = stand_in()
    other_pid, other_started, _ = stand_in()  # (another TASlation's process, that runs)
    engine = _serving(pid, started, exe, [{"pid": other_pid, "started": other_started, "engine": "theirs"}])
    try:
        had = llama_server.priority_class(pid, started)
        with engine.asking_behind():
            assert llama_server.priority_class(pid, started) == had and not engine.server_yields()
        assert not engine.level()
        engine._entry["users"][-1]["started"] = other_started + 1  # (a user that no longer runs: a number reused)
        with engine.asking_behind():
            assert engine.server_yields() and llama_server.priority_class(pid, started) != had
        engine.before_request()
        assert llama_server.priority_class(pid, started) == had
    finally:
        _done(engine)
