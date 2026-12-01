"""The translation model in memory only while it is needed (`ChatTranslator.ensure_loaded`, `release`, `gpu_share`):
the engine's server started by the first request that wants it, never for a page in the cache, stopped at the window's
close and by its idle timer (``keep_alive``), kept for good with ``keep_alive`` "-1"; a start that fails, takes long or
is stopped; a GPU the engine could not use said once in the status line. A fake engine over a fake llama-server: no
process is started."""
from __future__ import annotations

import json
import threading
from types import SimpleNamespace

import pytest
from fake_engine import FakeEngine
from fake_llama_server import CHAT, FakeLlamaServer, free_port
from helpers import FakeOcr

from taslation import i18n, llama_server, netguard
from taslation.cache import CacheStore
from taslation.config import Settings
from taslation.llama_server import Launch
from taslation.message_texts import catalog
from taslation.messages import Cancelled, Message
from taslation.pipeline import Pipeline
from taslation.translate import ChatTranslator, TranslationError
from taslation.translate import chat as chat_module
from taslation.translate.chat import never_unloads, unloads_at_once
from taslation.ui import jobs
from taslation.ui.dialogs import caches
from taslation.ui.progress import progress_line, reads_page, rendered

MODEL = "qwen3.5:4b"
CUDA_TOO_NEW = "CUDA error: the provided PTX was compiled with an unsupported toolchain."


@pytest.fixture
def fake():
    with FakeLlamaServer() as server:
        netguard.install(allowed_ports={server.port}, audit_hook=False)
        try:
            yield server
        finally:
            netguard.uninstall()


@pytest.fixture
def engine(fake):
    e = FakeEngine(fake)
    yield e
    if e.hold is not None:
        e.hold.set()


@pytest.fixture
def launch(tmp_path):
    """The chat model's launch on the GPU (its file a few bytes: nothing reads it)."""
    path = tmp_path / "models" / "qwen.gguf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"GGUF")
    return Launch.make(path, MODEL, 8192, True, chat=True, kv_cache="q8_0")


def _english(path: str, body: dict) -> str | None:
    """A reply a page keeps: the fake's usual one holds the Japanese, a line left untranslated to the reply gates."""
    if path != CHAT:
        return None
    content = str(body["messages"][-1]["content"])
    items = json.loads(next(line for line in reversed(content.splitlines()) if line.startswith("[{")))
    return json.dumps({"translations": [{"id": it["id"], "text": f"Line {it['id']} in English."} for it in items]})


def _translator(engine, launch, keep_alive="5m", **kw) -> tuple[ChatTranslator, list]:
    said: list = []
    tr = ChatTranslator(None, MODEL, timeout=10.0, keep_alive=keep_alive, engine=engine, launch=launch, **kw)
    tr.on_status = said.append
    return tr, said


def _codes(said: list) -> list[str]:
    return [m.code for m in said]


# ---------------------------------------------------------------------------- the settings' words
def test_which_keep_alive_is_which():
    for forever in ("-1", -1, "-1m", "-1h"):
        assert never_unloads(forever)
    for not_forever in ("5m", "0", 0, 600, "2h"):
        assert not never_unloads(not_forever)
    for at_once in ("0", 0, 0.0, "0s", "0m"):
        assert unloads_at_once(at_once)
    for not_at_once in ("5m", "-1", 600, "10s", "1h30m"):
        assert not unloads_at_once(not_at_once)


# ---------------------------------------------------------------------------- the first line that needs it
def test_nothing_is_started_until_a_line_needs_translating_and_the_start_is_said(fake, engine, launch):
    tr, said = _translator(engine, launch)
    assert engine.asked == [] and fake.requests == []
    assert tr.translate_page(["はい"]) == ["T:はい"]
    assert engine.starts == 1 and engine.served == launch
    assert _codes(said) == ["ollama.loading", "ollama.loaded"]
    assert said[0].params["model"] == MODEL
    assert len(fake.requests) == 1 and engine.kept == 300.0  # (no warm-up request: the start loads it; 5 minutes)


def test_a_model_that_is_served_is_not_started_again_and_the_requests_keep_it(engine, launch):
    tr, said = _translator(engine, launch)
    for page in ("一", "二", "三"):
        tr.translate_page([page])
    assert engine.starts == 1 and len(said) == 2
    assert engine.touches == 3  # (each request starts the idle time again)


def test_a_server_of_another_launch_is_started_again_for_this_one_once(engine, launch):
    """The engine serving the model at another context (another translator's launch): this translator's is started
    by `ensure_loaded` - at the window's start rather than the first page - and once."""
    tr, said = _translator(engine, launch)
    engine.serve(Launch.make(launch.model, MODEL, 4096, True, chat=True, kv_cache="q8_0"))
    tr.ensure_loaded(quiet=True)
    assert engine.starts == 2 and engine.served == launch and said == []
    tr._unsure()
    tr.ensure_loaded()  # (served as asked: looked at, no more)
    assert engine.starts == 2 and said == []


def test_served_for_good_is_keep_alive_minus_one(engine, launch):
    tr, _said = _translator(engine, launch, keep_alive="-1")
    assert not tr.has_loaded() and not tr.has_loaded(for_good=True)  # (not served)
    tr.warm_up()
    assert tr.has_loaded() and tr.has_loaded(for_good=True) and engine.kept is None  # (no idle timer)
    five, _said = _translator(engine, launch)
    assert five.has_loaded() and not five.has_loaded(for_good=True)
    assert not five.has_loaded("another-model")


def test_after_the_idle_time_the_next_line_starts_it_again(engine, launch, monkeypatch):
    tr, said = _translator(engine, launch)
    tr.translate_page(["一"])
    engine.stop()  # the engine's idle timer has run out ...
    # ... minutes after the request: long past the time a model that answered counts as served (`PS_RECHECK_S`)
    monkeypatch.setattr(chat_module, "PS_RECHECK_S", 0.0)
    tr._answered(tr.model)
    tr.translate_page(["二"])
    assert engine.starts == 2
    assert _codes(said) == ["ollama.loading", "ollama.loaded"] * 2


def test_a_page_in_the_cache_never_starts_it(fake, engine, launch, sample_page, settings):
    fake.answer = _english
    cache = CacheStore(settings.cache_dir).open("Book", MODEL)
    translator, _said = _translator(engine, launch)
    first = Pipeline(settings, ocr=FakeOcr(), translator=translator, cache=cache)
    first.process(sample_page)
    assert engine.starts == 1
    translator.release()
    asked, requests = len(engine.asked), len(fake.requests)
    result = first.process(sample_page)
    assert result.cache_hits > 0 and len(fake.requests) == requests and len(engine.asked) == asked
    assert engine.served is None


def test_a_translator_set_to_stop_after_every_request_has_the_idle_timer_at_zero(engine, launch):
    tr, _said = _translator(engine, launch, keep_alive="0")
    assert tr.translate_page(["はい"]) == ["T:はい"]
    assert engine.kept == 0.0


def test_a_start_may_take_longer_than_a_request(engine, launch):
    tr, said = _translator(engine, launch)
    tr.timeout = 0.3  # a reader's short request timeout
    engine.start_s = 0.6  # the model comes up after that time (`llama_server.LOAD_WAIT_S` bounds a start)
    assert tr.translate_page(["はい"], cancel=threading.Event()) == ["T:はい"]
    assert _codes(said) == ["ollama.loading", "ollama.loaded"]


def test_stop_ends_a_start(engine, launch):
    tr, _said = _translator(engine, launch)
    engine.hold = threading.Event()
    cancel = threading.Event()
    threading.Timer(0.2, cancel.set).start()
    with pytest.raises(Cancelled):
        tr.translate_page(["はい"], cancel=cancel)
    assert engine.starts == 0 and engine.served is None


def test_a_slow_start_is_said_as_a_slow_request_is(engine, launch):
    tr, _said = _translator(engine, launch)
    tr.slow_after = 0.1
    engine.start_s = 0.3
    slow: list[float] = []
    tr.translate_page(["はい"], on_slow=slow.append)
    assert slow


# ---------------------------------------------------------------------------- when the engine fails
def test_the_model_missing_fails_with_the_same_message(engine, launch):
    engine.fail_with = llama_server.CODE_NO_MODEL
    tr, said = _translator(engine, launch)
    with pytest.raises(TranslationError) as e:
        tr.translate_page(["はい"])
    assert e.value.message.code == "ollama.model_missing"
    assert _codes(said) == ["ollama.loading"]


def test_an_engine_that_does_not_start_fails_with_the_setup_s_message(engine, launch):
    engine.fail_with = llama_server.CODE_EXITED
    tr, _said = _translator(engine, launch)
    with pytest.raises(TranslationError) as e:
        tr.translate_page(["はい"])
    assert e.value.message.code == "health.ollama_no_answer"
    engine.fail_with = llama_server.CODE_NO_ENGINE
    with pytest.raises(TranslationError) as e:
        tr.translate_page(["はい"])
    assert e.value.message.code == "health.ollama_not_installed"


def test_a_server_that_is_gone_fails_with_the_same_message_and_is_revived_once():
    port = free_port()
    netguard.install(allowed_ports={port}, audit_hook=False)
    try:
        tr = ChatTranslator(f"http://127.0.0.1:{port}", MODEL, timeout=5.0)
        asked: list = []
        tr.revive = lambda cancel: asked.append(cancel) or False
        with pytest.raises(TranslationError) as e:
            tr.translate_page(["はい"])
        assert e.value.message.code == "ollama.unreachable" and len(asked) == 1
    finally:
        netguard.uninstall()


# ---------------------------------------------------------------------------- the GPU
def test_a_start_lets_none_of_the_gpu_models_go(engine, launch, settings):
    """The judgement at the start counted the model whole beside the page models and the readers
    (`taslation.ocr.place`): nothing is released for its start, the first or a later one - the pipeline has no way
    to let them go during the session."""
    tr, _said = _translator(engine, launch)
    pipeline = Pipeline(settings, ocr=FakeOcr(), translator=tr)
    assert not hasattr(pipeline, "release_gpu_models") and not hasattr(pipeline, "gpu_releases")
    tr.translate_page(["一"])
    tr.release()
    tr.translate_page(["二"])
    assert engine.starts == 2
    assert not hasattr(tr, "before_load")


def test_a_launch_on_the_processor_starts_once(engine, launch):
    tr, said = _translator(engine, launch.on_processor())
    tr.translate_page(["一"])
    assert engine.starts == 1 and not engine.served.gpu and _codes(said) == ["ollama.loading", "ollama.loaded"]
    assert tr.gpu_share() == 0.0


def test_gpu_share_is_all_or_nothing(fake, launch):
    engine = FakeEngine(fake)
    tr, _said = _translator(engine, launch)
    assert tr.gpu_share() is None  # not served
    tr.warm_up()
    assert tr.gpu_share() == 1.0
    missing = FakeEngine(fake, gpu_missing=True)  # (the server's log: no usable GPU found)
    tr, _said = _translator(missing, launch)
    tr.warm_up()
    assert tr.gpu_share() == 0.0


def test_a_gpu_the_engine_cannot_use_is_said_once_and_the_model_runs_on_the_processor(fake, launch):
    engine = FakeEngine(fake, gpu_fails=CUDA_TOO_NEW)
    tr, said = _translator(engine, launch)
    assert tr.translate_page(["一"]) == ["T:一"]
    assert engine.asked[0].gpu and not engine.served.gpu and tr.gpu_share() == 0.0
    assert _codes(said) == ["ollama.loading", "ollama.gpu_unusable", "ollama.loaded"]
    other, said_too = _translator(engine, launch)  # (another translator of the session: said once only)
    tr.release()
    other.translate_page(["二"])
    assert _codes(said_too) == ["ollama.loading", "ollama.loaded"] and not engine.launches[-1].gpu


# ---------------------------------------------------------------------------- release
def test_release_stops_what_this_translator_used_and_only_that(engine, launch):
    tr, _said = _translator(engine, launch)
    engine.serve(launch)  # (served for another translator)
    tr.release()
    assert engine.stops == 0  # nothing used: another's server is left alone
    tr.translate_page(["一"])
    tr.release()
    assert engine.stops == 1 and engine.served is None
    tr.release()
    assert engine.stops == 1


def test_release_with_the_server_gone_says_nothing_and_starts_nothing(engine, launch):
    tr, said = _translator(engine, launch)
    tr.translate_page(["一"])
    engine.served = None  # (the server ended by itself)
    tr.revive = lambda cancel: pytest.fail("a release starts nothing")
    tr.release()
    assert engine.stops == 0 and engine.revived == 0 and len(said) == 2


def test_never_unload_stays_as_it_was(engine, launch):
    tr, _said = _translator(engine, launch, keep_alive="-1")
    tr.warm_up()
    tr.translate_page(["一"])
    tr.release()
    assert engine.served == launch and engine.stops == 0 and engine.kept is None
    assert tr.release_now() == [MODEL] and engine.stops == 1  # (whatever keep_alive says)


def test_a_translator_without_a_model_has_nothing_to_release(settings):
    Pipeline(settings, ocr=FakeOcr(), translator=None).release_translator()
    Pipeline(settings, ocr=FakeOcr(), translator=SimpleNamespace()).release_translator()


# ---------------------------------------------------------------------------- the window
class Window:
    """The parts of the App that say a start and release the model."""

    _model_status = jobs.JobsMixin._model_status
    _release_model = jobs.JobsMixin._release_model
    _handle_event = jobs.JobsMixin._handle_event
    _warn_unasked = jobs.JobsMixin._warn_unasked
    reading = _over_on = False

    def __init__(self):
        self._progress: object = ""
        self._before_loading = None
        self._page_cancel = None
        self.pipeline = None
        self.events: list = []
        self.statuses: list = []

    def status(self, message):
        self.statuses.append(message)


@pytest.fixture
def window(monkeypatch):
    w = Window()
    # (the page's stage is its own test; the banner's line on the processor kept as it comes)
    w._handle_event = lambda kind, data: w.events.append((kind, data["text"] if kind == "progress" else data))
    monkeypatch.setattr(caches, "tell", lambda _parent, text, **_k: w.events.append(("popup", text)))
    return w


def test_the_start_shows_as_the_page_s_stage_and_hands_back(window):
    translating = Message("pipeline.stage_translating", bubbles=3, translator="ollama")
    window._progress = translating
    window._model_status(Message("ollama.loading", model=MODEL))
    window._model_status(Message("ollama.loaded", model=MODEL, seconds=3.4))
    assert [e[1].code for e in window.events] == ["ollama.loading", "pipeline.stage_translating"]
    assert window.events[1][1] is translating and window._before_loading is None


def test_a_start_for_a_dialog_s_request_says_it_is_done(window):
    window._model_status(Message("ollama.loading", model=MODEL))
    done = Message("ollama.loaded", model=MODEL, seconds=3.4)
    window._model_status(done)
    assert window.statuses == [done] and window._progress == ""


def test_a_loading_message_shows_the_badge_and_reads_in_the_window_s_language():
    message = Message("ollama.loading", model=MODEL)
    assert reads_page(message)
    assert progress_line(message) == "Getting the translator ready..."
    try:
        i18n.set_language("ja")
        assert progress_line(message) == "翻訳の準備をしています..."
    finally:
        i18n.set_language("en")


def test_a_request_without_an_answer_is_said_in_the_status_line(window):
    translating = Message("pipeline.stage_translating", bubbles=3, translator="ollama")
    window._progress = translating
    window._model_status(Message("ollama.loading", model=MODEL))
    said = [Message("ollama.no_answer", seconds=30.0), Message("ollama.restarting")]
    for message in said:
        window._model_status(message)
    assert window.statuses == said and window._before_loading is translating  # (the load may still come)
    window._model_status(Message("ollama.not_answering"))
    assert window.statuses[-1].code == "ollama.not_answering" and window._before_loading is None
    assert [e[1].code for e in window.events] == ["ollama.loading"]  # (the page's stage is not touched)


def test_what_a_request_of_the_backlog_tells_is_said_in_the_status_line_only(window):
    """(a page turned past, read on behind the reader: ``behind``) Its start, the rule's sentences and its end go to
    the status line; the page on show's stage, the stage a start of the page's interrupted and its badge stay as they
    are."""
    translating = Message("pipeline.stage_translating", bubbles=3, translator="ollama")
    window._progress = translating
    said = [Message("ollama.loading", model=MODEL), Message("ollama.no_answer", seconds=30.0),
            Message("ollama.restarting"), Message("ollama.loading", model=MODEL),
            Message("ollama.loaded", model=MODEL, seconds=3.4), Message("ollama.not_answering")]
    for message in said:
        jobs.JobsMixin._handle_event(window, "model_status", {"message": message, "behind": True})
    assert window.statuses == said and window.events == []  # (no stage of the page's: `_handle_event` "progress")
    assert window._progress is translating and window._before_loading is None
    window._model_status(Message("ollama.loading", model=MODEL))  # (a start of the page's own shows as its stage)
    window._model_status(Message("ollama.no_answer", seconds=30.0), behind=True)
    assert window._before_loading is translating  # (and a sentence of the backlog's leaves what it interrupted)
    unusable = Message("ollama.gpu_unusable")
    window._model_status(unusable, behind=True)  # (whoever started it: said in the status line, no popup)
    assert window.statuses[-1] is unusable and window._before_loading is translating
    assert window.events[-1] == ("compute", {"where": "cpu"}) and "popup" not in [e[0] for e in window.events]


def test_the_translator_tells_the_window_whether_its_request_is_the_backlogs(monkeypatch):
    from taslation import backlog

    posted: list = []
    w = SimpleNamespace(_post=lambda kind, **data: posted.append((kind, data)))
    loading = Message("ollama.loading", model=MODEL)
    jobs.JobsMixin._translator_status(w, loading)
    monkeypatch.setattr(backlog._STEP, "on", True, raising=False)  # (in a step of the backlog's, on its thread)
    jobs.JobsMixin._translator_status(w, loading)
    assert posted == [("model_status", {"message": loading, "behind": False}),
                      ("model_status", {"message": loading, "behind": True})]


def test_a_gpu_the_engine_cannot_use_is_said_in_the_status_line_and_no_popup_comes_up(window):
    message = Message("ollama.gpu_unusable")
    window._model_status(message)
    assert window.statuses == [message] and window.events == [("compute", {"where": "cpu"})]
    assert "processor" in rendered(message) and "graphics card" in rendered(message)


def test_the_window_s_close_cancels_the_page_and_releases(engine, launch, settings, window):
    tr, _said = _translator(engine, launch)
    window.pipeline = Pipeline(settings, ocr=FakeOcr(), translator=tr)
    window._page_cancel = threading.Event()
    tr.translate_page(["一"])
    window._release_model()
    assert window._page_cancel.is_set() and engine.served is None and engine.stops == 1


def test_closing_a_window_that_never_finished_starting(window):
    window._release_model()  # no pipeline, no page: nothing to do


def test_nothing_in_the_window_re_arms_the_model():
    assert not hasattr(jobs.JobsMixin, "_start_keep_alive") and not hasattr(jobs.JobsMixin, "_keep_alive_tick")
    assert not hasattr(jobs, "KEEP_ALIVE_S")


def test_the_new_messages_are_in_every_language():
    from taslation.i18n import FEATURE_LANGUAGES

    assert FEATURE_LANGUAGES
    for lang in FEATURE_LANGUAGES:
        texts = catalog(lang)
        for code in ("ollama.loading", "ollama.gpu_unusable"):
            assert texts[code] != catalog("en")[code], (lang, code)


@pytest.mark.parametrize("code", ["ollama.loading", "ollama.gpu_unusable"])
def test_the_new_messages_are_plain_words(code):
    from test_plain_words import ALL, JARGON

    for lang in ALL:
        text = catalog(lang)[code].lower()
        assert not any(word in text for word in JARGON), (lang, code, text)


# ---------------------------------------------------------------------------- only the engine on this computer
def test_a_start_and_a_release_go_nowhere_but_to_the_engine_under_the_guard(engine, launch):
    # (the guard's list of what it blocked is the process's: earlier tests' entries are not this test's)
    before = len(netguard.state().blocked)
    with pytest.raises(TranslationError) as e:
        ChatTranslator("http://example.com:8080", MODEL)
    assert e.value.message.code == "ollama.not_loopback"
    tr, _said = _translator(engine, launch)
    tr.translate_page(["一"])
    tr.release()
    state = netguard.state()
    assert state is not None and state.blocked[before:] == []


def test_the_settings_default_is_the_translator_s():
    assert Settings().translator_keep_alive == chat_module.KEEP_ALIVE == "5m"
