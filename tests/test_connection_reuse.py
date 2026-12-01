"""One HTTP connection to the translation server kept per thread that talks to it (`llama_http.Client._held`), opened
again without a word when the server closed it meanwhile, never shared between threads; a streamed answer read to its
end keeps it, a cancelled one closes it (the server then stops writing); and the engine asked to serve the model
before a request only when the model has not answered for a while (`PS_RECHECK_S`, half the keep_alive when shorter),
after a request that failed and after a release. Against the fake llama-server, which keeps its connections open
(HTTP/1.1, as llama-server does)."""
from __future__ import annotations

import threading
import time

import pytest

from fake_engine import FakeEngine
from fake_llama_server import COMPLETION, FakeLlamaServer
from taslation import netguard
from taslation.llama_server import Launch
from taslation.messages import Cancelled
from taslation.translate import TranslationError
from taslation.translate import chat as chat_module
from taslation.translate.models import PLAMO
from taslation.translate.plamo import PlamoTranslator

MODEL = PLAMO.id


def _a_line(path, body):
    return "A line."


@pytest.fixture
def server():
    fake = FakeLlamaServer().start()
    fake.answer = _a_line
    netguard.install(allowed_ports={fake.port}, audit_hook=False)
    try:
        yield fake, fake.url
    finally:
        netguard.uninstall()
        fake.close()


def asked(fake: FakeLlamaServer) -> int:
    """How many lines the server was asked to translate."""
    return fake.paths.count(COMPLETION)


# ------------------------------------------------------------------------------------------------ the connection
def test_one_connection_carries_a_threads_requests(server):
    srv, url = server
    tr = PlamoTranslator(url=url)
    for k in range(5):
        assert tr.translate_page([f"行{k}です。"]) == ["A line."]
    assert asked(srv) == 5 and srv.connections == 1


def test_a_streamed_answer_read_to_its_end_keeps_the_connection(server):
    srv, url = server
    tr = PlamoTranslator(url=url)
    stop = threading.Event()
    for k in range(3):
        assert tr.translate_page([f"行{k}です。"], cancel=stop) == ["A line."]  # (streamed: there is a cancel)
    tr.translate_page(["次です。"])  # in one piece, on the same connection
    assert [r["stream"] for r in srv.requests] == [True, True, True, False]
    assert srv.connections == 1


def test_each_thread_has_a_connection_of_its_own(server):
    srv, url = server
    tr = PlamoTranslator(url=url)
    done = []

    def ask(k: int) -> None:
        for j in range(3):
            done.append(tr.translate_page([f"行{k}-{j}です。"]))

    threads = [threading.Thread(target=ask, args=(k,)) for k in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(done) == 9 and srv.connections == 3


def test_a_connection_the_server_closed_is_opened_again_without_a_word(server):
    srv, url = server
    srv.close_after = True  # every connection closed after its answer, the client not told
    tr = PlamoTranslator(url=url)
    stop = threading.Event()
    for k in range(4):
        assert tr.translate_page([f"行{k}です。"], cancel=stop if k % 2 else None) == ["A line."]
    assert asked(srv) == 4  # each line asked once: nothing sent twice
    assert srv.connections >= 4


def test_a_server_gone_and_back_is_reached_again(server):
    srv, url = server
    tr = PlamoTranslator(url=url)
    tr.translate_page(["一です。"])
    port = srv.port
    srv.close()  # (a server that ended: its connections end with it, the kept one too)
    back = FakeLlamaServer(port=port).start()
    back.answer = _a_line
    try:
        assert tr.translate_page(["二です。"]) == ["A line."]
        assert asked(back) == 1 and back.connections == 1
    finally:
        back.close()


def test_a_cancelled_stream_closes_its_connection_and_the_next_opens_one(server):
    srv, url = server
    tr = PlamoTranslator(url=url)
    tr.translate_page(["一です。"])
    srv.between = 0.3
    stop = threading.Event()
    threading.Timer(0.2, stop.set).start()
    with pytest.raises(Cancelled):
        tr.translate_page(["二です。"], cancel=stop)
    assert srv.gone.wait(3.0)  # the server noticed: it stops writing then
    srv.between = 0.0
    assert tr.translate_page(["三です。"]) == ["A line."]
    assert srv.connections == 2


def test_a_server_that_does_not_answer_still_times_out(server):
    srv, url = server
    tr = PlamoTranslator(url=url, timeout=0.5)
    tr.translate_page(["一です。"])
    srv.between = 2.0
    began = time.monotonic()
    with pytest.raises(TranslationError) as e:
        tr.translate_page(["二です。"], cancel=threading.Event())
    assert e.value.message.code == "ollama.timeout" and time.monotonic() - began < 1.8


# ------------------------------------------------------------------------------------------------ the engine asked
def _served(srv: FakeLlamaServer, tmp_path) -> tuple[PlamoTranslator, FakeEngine]:
    engine = FakeEngine(srv)
    launch = Launch.make(tmp_path / "plamo.gguf", MODEL, 8192, gpu=False)
    return PlamoTranslator(engine=engine, launch=launch), engine


def test_the_engine_is_asked_only_when_the_model_has_not_answered_lately(server, tmp_path):
    srv, _url = server
    tr, engine = _served(srv, tmp_path)
    for k in range(4):
        tr.translate_page([f"行{k}です。"])
    # before the first request; then the model answered
    assert len(engine.asked) == 1 and engine.starts == 1 and asked(srv) == 4


def test_the_engine_is_asked_again_after_the_window_after_a_failure_and_after_a_release(server, tmp_path,
                                                                                         monkeypatch):
    srv, _url = server
    tr, engine = _served(srv, tmp_path)
    tr.translate_page(["一です。"])
    before = len(engine.asked)
    # after a failed request
    srv.fail("error")
    with pytest.raises(TranslationError):
        tr.translate_page(["二です。"])
    tr.translate_page(["三です。"])
    assert len(engine.asked) == before + 1  # (the failed one came in the window: not checked before it)
    # after `release_now` (the end of a live run of tools/prompt_replay.py): the next line asks, and starts it
    assert tr.release_now() == [MODEL] and engine.stops == 1
    before = len(engine.asked)
    tr.translate_page(["四です。"])
    assert len(engine.asked) > before and engine.starts == 2
    # once the window is over
    now = len(engine.asked)
    tr.translate_page(["五です。"])
    assert len(engine.asked) == now
    monkeypatch.setattr(chat_module, "PS_RECHECK_S", 0.0)
    tr._answered(tr.model)
    tr.translate_page(["六です。"])
    assert len(engine.asked) == now + 1


def test_the_window_is_never_longer_than_half_the_keep_alive():
    tr = PlamoTranslator(keep_alive="10s")
    tr._answered(tr.model)
    model, until = tr._fresh
    assert model == tr.model and 4.0 < until - time.monotonic() <= 5.0
    tr = PlamoTranslator(keep_alive="-1")
    tr._answered(tr.model)
    assert tr._fresh[1] - time.monotonic() <= chat_module.PS_RECHECK_S
    tr = PlamoTranslator(keep_alive="0")
    tr._answered(tr.model)
    assert tr._fresh == ("", 0.0)
    assert chat_module.keep_alive_seconds("1h30m") == 5400 and chat_module.keep_alive_seconds("500ms") == 0.5
