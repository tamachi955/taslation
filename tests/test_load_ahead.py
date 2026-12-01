"""A page on show in the window that has a line to translate has the engine serve the translator's model while the rest
of it is read (`pipeline.LoadAhead`, within `Pipeline.page_on_show`): one start (`ChatTranslator.ensure_loaded` takes
turns), none of the GPU models let go for it or warmed again after it (the judgement at the start counted the model
whole beside them), the page's cancel ends it, and the page never lets go of the worker with its start under way. A
page from the cache, one with nothing to translate, a translator whose engine stops after every request and a page
outside the window (a command) start nothing ahead. A fake engine (tests/fake_engine.py) serves a fake llama-server
and takes as long to start as a start does; the translations are what they are without it."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import numpy as np
import pytest
from fake_engine import FakeEngine
from fake_llama_server import FakeLlamaServer
from helpers import FakeOcr

from taslation import netguard
from taslation.cache import CacheStore
from taslation.llama_server import Launch
from taslation.messages import Cancelled
from taslation.pipeline import Pipeline
from taslation.translate import ChatTranslator

MODEL = "qwen3.5:4b"
LOAD_S = 0.6  # how long the fake engine takes to start the server
AHEAD = "taslation-load-ahead"  # the thread of `LoadAhead`


def _english(path, body):
    """The fake's chat answer: every bubble of the request's JSON line as "Line <id> in English."."""
    content = str(body["messages"][-1]["content"])
    items = json.loads(next(line for line in reversed(content.splitlines()) if line.startswith("[{")))
    return json.dumps({"translations": [{"id": it["id"], "text": f"Line {it['id']} in English."} for it in items]})


@pytest.fixture
def engine():
    """A fake engine over a fake llama-server (its chat answering every bubble), each start taking `LOAD_S`;
    ``start_times`` / ``started_on``: when each start began, and on which thread."""
    with FakeLlamaServer() as fake:
        fake.answer = _english
        served = FakeEngine(fake, start_s=LOAD_S)
        served.start_times, served.started_on = [], []

        def starting(launch):
            served.start_times.append(time.monotonic())
            served.started_on.append(threading.current_thread().name)

        served.on_serve = starting
        netguard.install(allowed_ports={fake.port}, audit_hook=False)
        try:
            yield served
        finally:
            netguard.uninstall()


class SlowOcr(FakeOcr):
    """Reads as the OCR does, a moment per line, and the other readers settle each line to translate after that
    (`Readers.settle`, most of a line's time); keeps when each read ended."""

    def __init__(self, texts=None, seconds=0.05):
        super().__init__(texts)
        self.seconds, self.ends = seconds, []

    def read(self, image):
        time.sleep(self.seconds / 5)
        text = super().read(image)
        self.ends.append(time.monotonic())
        return text

    def settle(self, crop, reading):
        time.sleep(self.seconds)
        self.ends.append(time.monotonic())
        return reading


def _translator(engine, keep_alive="5m") -> ChatTranslator:
    launch = Launch.make(Path("qwen.gguf"), MODEL, 16384, False, chat=True)  # (on the processor: no look at a GPU)
    return ChatTranslator(None, MODEL, timeout=10.0, keep_alive=keep_alive, engine=engine, launch=launch)


def _pipeline(settings, engine, book="Ahead", keep_alive="5m", ocr=None):
    tr = _translator(engine, keep_alive)
    said: list = []
    tr.on_status = said.append
    cache = CacheStore(settings.cache_dir).open(book, MODEL)
    p = Pipeline(settings, ocr=ocr or SlowOcr(), translator=tr, cache=cache)
    warmed: list[float] = []
    p.warm_page_models = lambda: warmed.append(time.monotonic())
    return p, said, warmed


def _no_load_thread() -> bool:
    return not any(t.name == AHEAD and t.is_alive() for t in threading.enumerate())


def test_the_model_loads_while_the_page_is_read(engine, settings, sample_page):
    p, said, warmed = _pipeline(settings, engine)
    with p.page_on_show():
        result = p.process(sample_page, cancel=threading.Event())
    assert not result.error and result.translated
    assert engine.starts == 1 and len(engine.start_times) == 1 and engine.started_on == [AHEAD]
    assert engine.start_times[0] < p.ocr.ends[-1]  # the start began while the page was read
    assert [m.code for m in said] == ["ollama.loading", "ollama.loaded"]
    assert warmed == []  # the page models stay as they were: nothing warmed again
    assert _no_load_thread()

    # the same page, the engine started the usual way (by the request): the very translations and page
    engine.stop()
    q, _said, _warmed = _pipeline(settings, engine, book="As ever")
    as_ever = q.process(sample_page, cancel=threading.Event())
    assert [(r.bbox, r.translated_text, r.status) for r in as_ever.regions] == \
        [(r.bbox, r.translated_text, r.status) for r in result.regions]
    assert np.array_equal(np.asarray(as_ever.image), np.asarray(result.image))
    assert engine.start_times[1] > q.ocr.ends[-1] and engine.started_on[1] != AHEAD  # (as ever: once the page was read)


def test_a_model_served_already_is_only_looked_at(engine, settings, sample_page):
    p, said, warmed = _pipeline(settings, engine)
    engine.serve(p.translator.launch)  # (another translator of the engine's had it started)
    engine.start_times.clear()
    with p.page_on_show():
        p.process(sample_page, cancel=threading.Event())
    assert engine.start_times == [] and engine.starts == 1 and warmed == [] and said == []


def test_a_cancel_ends_the_load_and_the_page(engine, settings, sample_page):
    p, _said, warmed = _pipeline(settings, engine, ocr=SlowOcr(seconds=0.15))
    cancel = threading.Event()
    threading.Timer(0.6, cancel.set).start()  # the reader turns the page while the model loads
    started = time.monotonic()
    with pytest.raises(Cancelled):
        with p.page_on_show():
            p.process(sample_page, cancel=cancel)
    assert time.monotonic() - started < 0.6 + 1.5
    assert _no_load_thread() and warmed == [] and len(p.cache) == 0
    assert engine.started_on == [AHEAD] and engine.starts == 0  # (the start given up with the page)


def test_nothing_loads_ahead_for_a_page_from_the_cache_or_with_nothing_to_translate(engine, settings, sample_page):
    p, _said, _warmed = _pipeline(settings, engine)
    p.process(sample_page, cancel=threading.Event())
    engine.stop()
    engine.start_times.clear()
    with p.page_on_show():
        cached = p.process(sample_page, cancel=threading.Event())
    assert cached.cache_hits and engine.start_times == []

    blank, _s, _w = _pipeline(settings, engine, book="Blank", ocr=SlowOcr(texts=[""]))
    with blank.page_on_show():
        blank.process(sample_page, cancel=threading.Event())
    assert engine.start_times == []  # no line to translate: no start


def test_outside_the_window_and_with_keep_alive_0_nothing_loads_ahead(engine, settings, sample_page):
    p, _said, _warmed = _pipeline(settings, engine)
    loaders: list[str] = []
    real = p.translator.ensure_loaded
    p.translator.ensure_loaded = lambda *a, **k: (loaders.append(threading.current_thread().name), real(*a, **k))[1]
    p.process(sample_page, cancel=threading.Event())  # (a command)
    assert loaders and AHEAD not in loaders

    engine.stop()
    engine.started_on.clear()
    q, _said, _w = _pipeline(settings, engine, book="At once", keep_alive="0")  # (stopped after every request)
    with q.page_on_show():
        result = q.process(sample_page, cancel=threading.Event())
    assert result.translated and engine.started_on and AHEAD not in engine.started_on  # (the request starts it)


def test_two_loads_at_once_are_one(engine):
    tr = _translator(engine)
    threads = [threading.Thread(target=tr.ensure_loaded) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(5.0)
    assert engine.starts == 1 and len(engine.start_times) == 1


def test_a_wait_for_another_load_ends_with_stop(engine):
    tr = _translator(engine)
    first = threading.Thread(target=tr.ensure_loaded)
    first.start()
    time.sleep(0.1)
    cancel = threading.Event()
    threading.Timer(0.2, cancel.set).start()
    started = time.monotonic()
    with pytest.raises(Cancelled):
        tr.ensure_loaded(cancel)
    assert time.monotonic() - started < LOAD_S
    first.join(5.0)
    assert engine.starts == 1


def test_an_engine_that_does_not_start_ahead_is_left_to_the_page_s_request(settings, sample_page):
    engine = FakeEngine(None)  # (nothing comes: every start fails)
    p, said, _w = _pipeline(settings, engine)
    with p.page_on_show():
        result = p.process(sample_page, cancel=threading.Event())
    assert result.error and "ollama.loaded" not in [m.code for m in said] and _no_load_thread()
    assert engine.failure is not None and engine.starts == 0
