"""In which order the models load, and how long the translation model stays (``keep_alive``: the engine's idle timer,
`warm_up`: the engine's start): nothing at the start unless the settings keep the model for good, which starts it
before the OCR model on the command line (``batch``, ``audit``) and while the OCR model loads in a thread of its own in
the window (`_job_init`). Fakes stand in for the OCR engine and the translation engine. The start on demand itself:
test_model_on_demand.py."""
from __future__ import annotations

import argparse
import queue
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fake_engine import FakeEngine, install_model, use_engine
from fake_llama_server import FakeLlamaServer

from taslation import devices, i18n, llama_server, netguard
from taslation.config import ConfigError, Settings
from taslation.llama_server import Launch
from taslation.messages import Message
from taslation.ocr import charspot
from taslation.translate import ChatTranslator, TranslationError
from taslation.translate import models
from taslation.translate.chat import keep_alive_value, loaded_message
from taslation.translate.models import QWEN
from taslation.ui import jobs

MODEL = QWEN.id


@pytest.fixture
def fake():
    with FakeLlamaServer() as server:
        netguard.install(allowed_ports={server.port}, audit_hook=False)
        try:
            yield server
        finally:
            netguard.uninstall()


def _translator(engine, tmp_path, **kw) -> ChatTranslator:
    path = tmp_path / "models" / "qwen.gguf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"GGUF")
    launch = Launch.make(path, MODEL, 8192, True, chat=True, kv_cache="q8_0")
    return ChatTranslator(None, MODEL, timeout=10.0, engine=engine, launch=launch, **kw)


def test_keep_alive_in_the_format_it_had():
    assert keep_alive_value("30m") == "30m" and keep_alive_value(" 1h30m ") == "1h30m" and keep_alive_value("-1m") == "-1m"
    assert keep_alive_value("-1") == -1 and keep_alive_value("0") == 0 and keep_alive_value("600") == 600
    assert keep_alive_value("1.5") == 1.5 and keep_alive_value(-1) == -1 and keep_alive_value(90.0) == 90.0
    for bad in ("30 minutes", "", "forever", "5x", True, None):
        with pytest.raises(ValueError):
            keep_alive_value(bad)


def test_keep_alive_is_the_engine_s_idle_timer_set_at_each_start(fake, tmp_path):
    engine = FakeEngine(fake)
    tr = _translator(engine, tmp_path)
    assert tr.keep_alive == "5m"  # the default, as the settings'
    tr.translate_page(["こんにちは", "さようなら"])
    assert engine.kept == 300.0
    for setting, seconds in (("-1", None), ("0", 0.0), ("2h", 7200.0), (600, 600.0), ("1h30m", 5400.0)):
        engine.stop()
        _translator(engine, tmp_path, keep_alive=setting).translate_page(["はい"])
        assert engine.kept == seconds  # ("-1": no idle timer, the server stays for good)
    assert all("keep_alive" not in r for r in fake.requests)  # (no request carries it)


def test_warm_up_is_the_engine_s_start_and_returns_how_long_it_took(fake, tmp_path):
    engine = FakeEngine(fake, start_s=0.3)  # the model loading
    tr = _translator(engine, tmp_path, keep_alive="45m")
    said: list = []
    tr.on_status = said.append
    seconds = tr.warm_up()
    assert 0.3 <= seconds < 5.0
    assert engine.starts == 1 and fake.requests == [] and said == []  # (no request: the start loads it; quiet)
    assert engine.kept == 2700.0
    tr.last_stats = {"timings": {"predicted_n": 5}}
    assert tr.warm_up() < 0.3  # (served: no second start)
    assert engine.starts == 1 and tr.last_stats == {"timings": {"predicted_n": 5}}  # a page's statistics are kept
    assert tr.model == MODEL


def test_warm_up_fails_as_every_request_does(fake, tmp_path):
    tr = _translator(FakeEngine(fake, fail_with=llama_server.CODE_NO_MODEL), tmp_path)
    with pytest.raises(TranslationError) as info:
        tr.warm_up()
    assert info.value.message.code == "ollama.model_missing"
    missing = _translator(FakeEngine(fake, fail_with=llama_server.CODE_NO_ENGINE), tmp_path)
    with pytest.raises(TranslationError) as info:
        missing.warm_up()
    assert info.value.message.code == "health.ollama_not_installed"


def test_the_loaded_line():
    m = loaded_message("qwen3.5:4b", 3.4449)
    assert m.code == "ollama.loaded" and dict(m.params) == {"model": "qwen3.5:4b", "seconds": 3.4}
    assert str(m) == "Translator ready."


# ------------------------------------------------------------------------------------------ the settings
def test_the_settings_keep_the_model_loaded_for_thirty_minutes(tmp_path):
    s = Settings()
    assert s.translator_keep_alive == "5m"
    s.validate()
    example = Settings.from_toml(Path(__file__).resolve().parent.parent / "taslation.toml.example")
    assert example.translator_keep_alive == "5m"
    for good in ("-1", "0", "2h", "90s", "1h30m"):
        Settings(translator_keep_alive=good).validate()
    with pytest.raises(ConfigError):
        Settings(translator_keep_alive="half an hour").validate()
    path = tmp_path / "taslation.toml"
    path.write_text("translator_keep_alive = -1\n", encoding="utf-8")
    s = Settings.from_toml(path)
    assert s.translator_keep_alive == "-1" and keep_alive_value(s.translator_keep_alive) == -1
    s.validate()


def test_settings_of_the_old_ocr_are_dropped_quietly(tmp_path):
    path = tmp_path / "taslation.toml"
    path.write_text('ocr_device = "cuda"\nocr_batch = 4\nocr_precision = "fp16"\nocr_reader = "auto"\n'
                    'ocr_reread_below = 0.8\nocr_upscale = 2\nocr_upscale_below = 48\n', encoding="utf-8")
    Settings.from_toml(path).validate()


# ------------------------------------------------------------------------------------------ the window's start
class Start:
    """The parts of the App that the start job uses; what they post is kept, and the order of what they do is recorded
    (``order``)."""

    _job_init = jobs.JobsMixin._job_init
    _judge_gpu = jobs.JobsMixin._judge_gpu
    _watch_loads = jobs.JobsMixin._watch_loads
    _warm_page_models = jobs.JobsMixin._warm_page_models
    _engine = jobs.JobsMixin._engine
    _revive_engine = jobs.JobsMixin._revive_engine
    _restart_engine = jobs.JobsMixin._restart_engine
    _translator_status = jobs.JobsMixin._translator_status
    _loaded_line = jobs.JobsMixin._loaded_line
    _tell_protection = jobs.JobsMixin._tell_protection
    _post = jobs.JobsMixin._post

    def __init__(self, settings: Settings, setup, order: list):
        self.settings = settings
        self._events: queue.Queue = queue.Queue()
        self._setup = setup
        self.order = order
        self._status_render = None
        self.translator = None
        self.pipeline = None

    def _check_setup(self):
        self.order.append("health")
        return self._setup

    def events(self) -> list[tuple[str, dict]]:
        """What was posted, in order, without the "models_loading" indicator (on and off, its off from a thread of its
        own: tests/test_model_at_start.py follows it)."""
        out = []
        while not self._events.empty():
            event = self._events.get_nowait()
            if event[0] != "models_loading":
                out.append(event)
        return out


class StubEngine:
    def __init__(self, order: list, loading: threading.Event | None = None):
        order.append("ocr")
        if loading is not None:
            loading.set()


def worker(order: list) -> list:
    """What the start did in the worker, in its order: the OCR model loads in a thread of its own."""
    return [step for step in order if step != "ocr"]


@pytest.fixture
def start(monkeypatch, tmp_path):
    """A stand-in and its recorded order, with the warm-up, the OCR engine and the pipeline standing in; the
    translators made are served by a fake engine that is never asked (the warm-up stands in for its start)."""
    import taslation.ocr
    import taslation.pipeline

    order: list = []
    loading = threading.Event()

    def warm_up(self, model=None, keep_alive=None, timeout=None, cancel=None, on_slow=None):
        order.append(("warm-up", model))
        warm_up.overlapped = loading.wait(5.0)  # the OCR model loads while the engine starts for its model
        if getattr(warm_up, "fails", False):
            raise TranslationError(Message("health.ollama_no_answer"))
        return 3.4

    monkeypatch.setattr(ChatTranslator, "warm_up", warm_up)
    # (the engine serves nothing: the model not served; `kept` makes it served for good, another TASlation's)
    monkeypatch.setattr(ChatTranslator, "has_loaded", lambda self, model=None, for_good=False:
                        make.looked.append((model, for_good)) is None and make.kept)
    monkeypatch.setattr(taslation.ocr, "Readers", lambda path, threads=0: StubEngine(order, loading))
    monkeypatch.setattr(jobs, "engine_compute", lambda settings: "")
    monkeypatch.setattr(taslation.pipeline, "Pipeline",
                        lambda settings, ocr=None, translator=None: SimpleNamespace(ocr=ocr, translator=translator))
    monkeypatch.setattr(llama_server, "small_gpu", lambda: True)  # (the launch's KV cache: not this computer's NVML)
    use_engine(monkeypatch, FakeEngine())

    def make(setup, **settings) -> Start:
        settings.setdefault("translator_keep_alive", "-1")  # the settings that load the model at the start
        settings.setdefault("load_model_at_start", False)  # (the start as before it: tests/test_model_at_start.py)
        settings.setdefault("translator_device", "gpu")
        return Start(Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", **settings), setup, order)

    make.order = order
    make.warm_up = warm_up
    make.loading = loading
    make.kept, make.looked = False, []
    return make


def test_the_start_checks_then_starts_the_model_s_engine_while_the_ocr_model_loads(start):
    w = start(([], [MODEL]))
    w._job_init()
    assert worker(start.order) == ["health", ("warm-up", MODEL)] and start.order.count("ocr") == 1
    assert start.warm_up.overlapped  # the OCR model loaded while the engine started for its model
    events = w.events()
    kinds = [k for k, _d in events]
    assert kinds == ["health", "status", "status", "models", "ready", "compute", "status"]
    assert events[1][1] == {"key": "Getting the translator ready..."}
    assert events[2][1]["key"].startswith("Getting the Japanese reader ready")
    line = events[-1][1]["text"]  # after "ready": what loaded where, before what the line said then
    w._status_render = lambda: "Ready."
    assert line() == "Translator ready.  Ready."
    w._status_render = lambda: "something else"  # taken at the first look: what the line said when it was ready
    assert line().endswith("Ready.")
    assert w.translator.keep_alive == -1 and w.pipeline.ocr is not None
    assert w.translator.revive == w._revive_engine and w.translator.restart == w._restart_engine


def test_a_model_an_engine_serves_for_good_already_is_only_looked_at(start):
    start.kept = True  # (another TASlation's server, serving it for good)
    w = start(([], [MODEL]))
    w._job_init()
    assert worker(start.order) == ["health"] and start.looked == [(MODEL, True)]  # no warm-up: nothing started
    w._status_render = lambda: "Ready."
    assert w.events()[-1][1]["text"]() == "Translator ready.  Ready."
    start.kept = False
    start.order.clear()
    start(([], [MODEL]))._job_init()
    assert worker(start.order) == ["health", ("warm-up", MODEL)]  # (not so: started now)


def _loading_said(w) -> list[tuple[str, object]]:
    """What was posted, in order, "models_loading" with its *on* and the rest by kind (the events taken)."""
    out = []
    while not w._events.empty():
        kind, data = w._events.get_nowait()
        out.append((kind, data.get("on")) if kind == "models_loading" else (kind, None))
    return out


def test_loading_is_said_first_and_quit_at_the_gpus_dialog_or_in_the_chooser_loads_nothing(start, monkeypatch):
    """The viewer chooser is on the screen from the window's first tick (`see_menu.chooser_tick`: nothing waits for
    the start's judgement): "Loading the models..." is posted before anything else; Quit at the GPU's dialog, or the
    window closed before the judgement (Quit in the chooser, `_release_model`), loads nothing after it and the
    indicator goes."""
    w = start(([], [MODEL]))
    w._job_init()
    said = _loading_said(w)
    assert said[0] == ("models_loading", True) and ("ready", None) in said
    monkeypatch.setattr(Start, "_judge_gpu", lambda self: False)  # Quit at the GPU's dialog
    start.order.clear()
    w = start(([], [MODEL]))
    w._job_init()
    assert _loading_said(w) == [("models_loading", True), ("health", None), ("models_loading", False)]
    assert worker(start.order) == ["health"]  # (no warm-up, no pipeline: nothing loads)
    judged = []
    monkeypatch.setattr(Start, "_judge_gpu", lambda self: judged.append(1) or True)
    start.order.clear()
    w = start(([], [MODEL]))
    w._start_load_cancel = threading.Event()
    w._start_load_cancel.set()  # (the window closed - Quit in the chooser - while the start ran)
    w._job_init()
    assert judged == [] and worker(start.order) == ["health"]
    assert _loading_said(w)[-1] == ("models_loading", False) and w.pipeline is None


def test_the_start_starts_nothing_of_the_model_unless_the_settings_keep_it(start):
    for setting in ("5m", "30m", "0"):
        start.order.clear()
        w = start(([], [MODEL]), translator_keep_alive=setting)
        w._job_init()
        assert worker(start.order) == ["health"] and start.order.count("ocr") == 1
        assert not any("Getting the translator" in str(d.get("key", "")) or "text" in d for _k, d in w.events())


def test_an_install_with_one_reader_says_so_in_that_line_and_is_no_error(start, monkeypatch):
    import taslation.ocr

    monkeypatch.setattr(taslation.ocr, "Readers", lambda path, threads=0: SimpleNamespace(missing=["manga-ocr-nar-small"]))
    w = start(([], [MODEL]))
    w._job_init()
    events = w.events()
    assert [k for k, _d in events] == ["health", "status", "status", "models", "ready", "compute", "status"]
    w._status_render = lambda: "Ready."
    line = events[-1][1]["text"]()
    from taslation.cli import installer

    assert "basic form" in line and installer() in line and line.endswith("Ready.")  # (install.sh off Windows)


def test_the_loaded_line_in_the_window_s_language(start):
    w = start(([], [MODEL]))
    w._job_init()
    line = w.events()[-1][1]["text"]
    try:
        i18n.set_language("ja")
        w._status_render = lambda: "準備完了"
        text = line()
    finally:
        i18n.set_language("en")
    assert "翻訳の準備ができました。" in text
    assert text.endswith("  準備完了")


def test_nothing_is_warmed_while_the_model_is_not_installed(start):
    w = start(([Message("translator.model_missing", model=MODEL, name="Qwen3.5 4B", language="English")], []))
    w._job_init()
    assert worker(start.order) == ["health"] and start.order.count("ocr") == 1
    events = w.events()
    assert not any(d.get("key", "").startswith("Getting the translator") for _k, d in events)


def test_no_line_on_the_processor_while_the_engine_did_not_start(start):
    w = start(([Message("health.ollama_no_answer")], [MODEL]), translator_keep_alive="5m")
    w._job_init()
    assert "compute" not in [k for k, _d in w.events()]  # (the banner says the engine did not start)


def test_a_failed_warm_up_still_loads_the_ocr_model(start):
    start.warm_up.fails = True
    try:
        w = start(([], [MODEL]))
        w._job_init()
    finally:
        start.warm_up.fails = False
    assert worker(start.order) == ["health", ("warm-up", MODEL)] and "ocr" in start.order
    assert not any("text" in d for _k, d in w.events())  # nothing loaded to say


def test_a_missing_ocr_model_is_said_and_the_start_goes_on(start, monkeypatch):
    import taslation.ocr
    from taslation.ocr import ModelNotInstalled

    def missing(path, threads=0):
        start.order.append("ocr")
        raise ModelNotInstalled(Message("ocr.model_missing", path="x", missing="config.json", command="y"))

    monkeypatch.setattr(taslation.ocr, "Readers", missing)
    w = start(([], [MODEL]))
    w._job_init()
    events = w.events()
    assert ("error" in [k for k, _d in events]) and [k for k, _d in events][-3:-1] == ["ready", "compute"]
    w._status_render = None
    assert events[-1][1]["text"]() == "Translator ready."


class Reader:
    """One reader of the OCR model: what it was given to read, and in which thread, is kept."""

    def __init__(self, read: list, name: str, fails: bool = False):
        self.seen, self.name, self.fails = read, name, fails

    def read(self, image):
        self.seen.append((self.name, image.size, threading.current_thread().name))
        if self.fails:
            raise RuntimeError("no first read")
        return ""


def test_the_ocr_model_loads_beside_the_setup_check_and_each_reader_reads_a_crop_before_the_pipeline(start, monkeypatch):
    """The OCR model's load and the setup check wait here for each other: one after the other, the start would wait
    in vain. A first read that fails is no error: the first page meets what is wrong, as ever."""
    import taslation.ocr
    import taslation.pipeline

    loading, checked = threading.Event(), threading.Event()
    read: list = []

    def readers(path, threads=0):
        start.order.append("ocr")
        loading.set()
        assert checked.wait(5.0)  # the setup is checked meanwhile
        return SimpleNamespace(missing=[], charspot=Reader(read, "charspot"), _nar=Reader(read, "nar"),
                               _cpt=Reader(read, "cpt", fails=True))

    monkeypatch.setattr(taslation.ocr, "Readers", readers)
    monkeypatch.setattr(taslation.pipeline, "Pipeline", lambda settings, ocr=None, translator=None:
                        start.order.append(("pipeline", len(read))) or SimpleNamespace(ocr=ocr, translator=translator))
    w = start(([], [MODEL]), translator_keep_alive="5m")
    check = w._check_setup

    def check_setup():
        assert loading.wait(5.0)  # the OCR model loads meanwhile
        checked.set()
        return check()

    w._check_setup = check_setup
    w._job_init()
    assert worker(start.order) == ["health", ("pipeline", 3)]  # the pipeline after the readers' first reads
    assert read == [(name, (32, 32), "taslation-load-ocr") for name in ("charspot", "nar", "cpt")]
    assert w.pipeline.ocr is not None and not getattr(w, "_ocr_failed", False)
    events = w.events()
    assert [k for k, _d in events][:5] == ["health", "status", "models", "ready", "compute"]
    assert events[1][1]["key"].startswith("Getting the Japanese reader ready") and events[3][1] == {"ocr": True}


def test_a_page_asked_for_as_the_window_opens_waits_for_the_ocr_model_loaded_once(start, monkeypatch):
    import taslation.ocr

    release, checked = threading.Event(), threading.Event()
    made: list = []

    def readers(path, threads=0):
        made.append(threading.current_thread().name)
        assert release.wait(5.0)
        return SimpleNamespace(missing=["manga-ocr-nar-small"])

    monkeypatch.setattr(taslation.ocr, "Readers", readers)
    w = start(([], [MODEL]), translator_keep_alive="5m")
    check = w._check_setup
    w._check_setup = lambda: (checked.set(), check())[1]
    w._jobs = queue.Queue()
    pages: list = []
    w._jobs.put(w._job_init)
    w._jobs.put(lambda: pages.append(w.pipeline.ocr))  # a page asked for while the start runs
    threading.Thread(target=jobs.JobsMixin._worker_loop, args=(w,), daemon=True).start()
    assert checked.wait(5.0)
    time.sleep(0.3)  # the setup checked: the start waits for the OCR model, and the page with it
    assert pages == [] and "ready" not in [k for k, _d in w.events()]
    release.set()
    for _ in range(500):
        if pages:
            break
        time.sleep(0.01)
    assert len(pages) == 1 and pages[0].missing == ["manga-ocr-nar-small"]
    assert made == ["taslation-load-ocr"]  # loaded once, in its own thread
    assert "ready" in [k for k, _d in w.events()]


def test_an_ocr_model_that_cannot_be_loaded_is_said_as_ever_and_the_window_starts_without_it(start, monkeypatch):
    import taslation.ocr

    def broken(path, threads=0):
        start.order.append("ocr")
        raise RuntimeError("weights damaged")

    monkeypatch.setattr(taslation.ocr, "Readers", broken)
    w = start(([], [MODEL]), translator_keep_alive="5m")
    w._ocr_failed = False
    w._job_init()
    events = w.events()
    assert [k for k, _d in events][:6] == ["health", "status", "error", "models", "ready", "compute"]
    error = events[2][1]
    assert error["cached_note"] is True and "RuntimeError: weights damaged" in str(error["message"])
    assert events[4][1] == {"ocr": False} and w._ocr_failed and w.pipeline.ocr is None


@pytest.fixture
def cli_env(tmp_path, monkeypatch):
    monkeypatch.setenv("TASLATION_STATE_DIR", str(tmp_path / "state"))
    yield
    netguard.uninstall()


def test_the_command_line_starts_the_model_s_engine_before_the_ocr_model(cli_env, monkeypatch, tmp_path, capsys):
    import taslation.ocr
    from taslation import cli

    order: list = []
    engine = SimpleNamespace()
    imported = threading.Event()
    use_engine(monkeypatch, FakeEngine())
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 0)  # (no NVIDIA GPU: the processor's launch)
    monkeypatch.setattr(charspot, "import_libraries", imported.set)
    installed = [MODEL]
    monkeypatch.setattr(models, "installed_ids", lambda models_dir: order.append("health") or list(installed))
    monkeypatch.setattr(ChatTranslator, "warm_up",
                        lambda self, model=None, keep_alive=None, timeout=None, cancel=None, on_slow=None:
                        order.append(("warm-up", model, imported.wait(5.0))) or 2.5)
    monkeypatch.setattr(taslation.ocr, "Readers", lambda path, threads=0: order.append("ocr") or engine)
    install_model(monkeypatch, tmp_path / "models", QWEN)
    s = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models")
    cli.build_pipeline(s, "ollama", None, warm_first=True)
    # (the models installed are looked at to choose the model: "health"; the order of the loads is what counts)
    loads = lambda: [x for x in order if x != "health"]  # noqa: E731
    assert loads() == ["ocr"]  # the settings as they come: the first request starts it
    order.clear()
    s = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", translator_keep_alive="-1")
    pipeline = cli.build_pipeline(s, "ollama", None, warm_first=True)
    assert loads() == [("warm-up", MODEL, True), "ocr"] and pipeline.ocr is engine
    assert order[0] == "health"
    err = capsys.readouterr().err
    assert "note: Translator ready." in err
    order.clear()
    cli.build_pipeline(s, "ollama", None)  # the other commands: no warm-up
    assert loads() == ["ocr"]
    order.clear()
    cli.build_pipeline(s, "echo", None, warm_first=True)  # no model: nothing to warm
    assert order == ["ocr"]
    order.clear()
    installed.clear()
    (tmp_path / "models" / models.TRANSLATORS_DIRNAME / QWEN.folder / QWEN.file).unlink()
    cli.build_pipeline(s, "ollama", None, warm_first=True)  # the language's model missing: the OCR model all the same
    assert loads() == ["ocr"] and "health" in order


class _Built(Exception):
    pass


def test_audit_loads_in_that_order(cli_env, monkeypatch, tmp_path):
    from taslation import cli

    seen: list[dict] = []

    def build(settings, translator_kind="ollama", book=None, with_ocr=True, series=None, warm_first=False):
        seen.append({"kind": translator_kind, "warm_first": warm_first})
        raise _Built()

    monkeypatch.setattr(cli, "build_pipeline", build)
    monkeypatch.setattr(cli, "_notice_once", lambda settings: None)
    monkeypatch.setattr("taslation.capture.enable_dpi_awareness", lambda: None)  # the test process stays as it is
    s = Settings(state_dir=tmp_path / "state")
    netguard.install(audit_hook=False)  # audit lists the calls the guard let through
    with pytest.raises(_Built):
        cli.cmd_audit(argparse.Namespace(image=tmp_path / "page.png", translator="ollama"), s)
    assert seen == [{"kind": "ollama", "warm_first": True}]
