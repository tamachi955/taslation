"""The translation model loaded at the window's start (``load_model_at_start``, on by default; `JobsMixin._job_init`,
`_load_at_start`, `ChatTranslator.ensure_loaded` *quiet*): the engine's server started once, while the OCR model loads,
without a word of its own in the status line, the page models warmed beside it and "Loading the models..."
(`_watch_loads`) until both are over; one start with the page that needs the model meanwhile (which then says that it
loads); nothing with the setting off (the first line starts it, as before), with ``translator_keep_alive`` "0", or with
the model not installed; a start that fails says nothing; the window's close ends it. A GPU the engine could not use is
said once in the status line, the banner's line on the processor with it. And the setting read from the file alone (the
Settings dialog does not hold it). Against a fake engine over a fake llama-server: no process is started."""
from __future__ import annotations

import importlib.machinery
import queue
import sys
import threading
import time
import types
from types import SimpleNamespace

import pytest
from fake_engine import FakeEngine, install_model, use_engine
from fake_llama_server import FakeLlamaServer

from taslation import llama_server, netguard
from taslation.config import Settings
from taslation.messages import Message
from taslation.translate.models import PLAMO
from taslation.ui import jobs
from taslation.ui.dialogs import settings as dlg

MODEL = PLAMO.id
CUDA_TOO_NEW = "CUDA error: the provided PTX was compiled with an unsupported toolchain."


class Pipeline:
    """The pipeline as the start makes it: the page models' warm-ups are kept, with when they came."""

    def __init__(self, settings, ocr=None, translator=None, log=None):
        self.ocr, self.translator, self.log = ocr, translator, log
        self.layout = self.art_eraser = None

    def warm_page_models(self):
        self.log.append("warm page models")

    def release_translator(self):
        self.translator.release()


class Window:
    """The parts of the App that the start and the close use; what they post is kept."""

    _init_flow_state = jobs.JobsMixin._init_flow_state
    _job_init = jobs.JobsMixin._job_init
    _judge_gpu = jobs.JobsMixin._judge_gpu
    _watch_loads = jobs.JobsMixin._watch_loads
    _load_at_start = jobs.JobsMixin._load_at_start
    _warm_page_models = jobs.JobsMixin._warm_page_models
    _engine = jobs.JobsMixin._engine
    _revive_engine = jobs.JobsMixin._revive_engine
    _restart_engine = jobs.JobsMixin._restart_engine
    _translator_status = jobs.JobsMixin._translator_status
    _model_status = jobs.JobsMixin._model_status
    _tell_driver = jobs.JobsMixin._tell_driver
    _loaded_line = jobs.JobsMixin._loaded_line
    _tell_protection = jobs.JobsMixin._tell_protection
    _release_model = jobs.JobsMixin._release_model
    _post = jobs.JobsMixin._post

    def __init__(self, settings: Settings, models):
        self._init_flow_state()
        self.settings, self.models = settings, models
        self._events: queue.Queue = queue.Queue()
        self.translator = self.pipeline = None
        self.selected = object()  # a viewer is chosen: the page models may be warmed
        self._status_render = None
        self._progress = ""
        self.said: list = []  # what the status line said (`status`), and the events handled on the Tk thread
        self.handled: list[tuple[str, dict]] = []
        self.drivers: list[tuple[str, str]] = []  # the dialogs on the graphics driver that would have come

    def _show_gpu_driver(self, said):
        self.drivers.append(said)

    def _check_setup(self):
        return [], self.models

    def _check_in_background(self):
        self.said.append("checked again")

    def status(self, message):
        self.said.append(message)

    def _handle_event(self, kind, data):
        self.handled.append((kind, data))

    def events(self) -> list[tuple[str, dict]]:
        out = []
        while not self._events.empty():
            out.append(self._events.get_nowait())
        return out

    def model_lines(self) -> list[str]:
        return [d["message"].code for k, d in self.events() if k == "model_status"]

    def loaded(self) -> None:
        """The load at the start over (its thread ended), and the watch on the loads with it."""
        if self._start_load is not None:
            self._start_load.join(10.0)
            assert not self._start_load.is_alive()
        for thread in threading.enumerate():
            if thread.name == "taslation-watch-loads":
                thread.join(10.0)


def _loading(events) -> list[bool]:
    """What the "models_loading" events said, in order (True: "Loading the models..." on)."""
    return [d["on"] for k, d in events if k == "models_loading"]


@pytest.fixture
def engine(monkeypatch):
    """The engine every translator of the test is served by, over a fake llama-server the network guard lets through
    (as the window runs it); what it was asked is kept in ``log`` beside the start's own steps."""
    with FakeLlamaServer() as fake:
        e = use_engine(monkeypatch, FakeEngine(fake))
        e.log = []
        e.on_serve = lambda launch: e.log.append("load")
        netguard.install(allowed_ports={fake.port}, audit_hook=False)
        try:
            yield e
        finally:
            if e.hold is not None:
                e.hold.set()
            netguard.uninstall()


@pytest.fixture
def window(engine, monkeypatch, tmp_path):
    """make(**settings): a stand-in window whose start loads the OCR model in a thread of its own, and lets it end
    once the engine was asked to start (or, without that, at once), so that the two overlap. PLaMo is installed."""
    import taslation.ocr
    import taslation.pipeline

    overlap = {"wait": 2.0}

    def readers(path, threads=0):
        engine.began.wait(overlap["wait"])  # (the model's start is asked while the OCR model loads)
        engine.log.append("ocr loaded")
        return SimpleNamespace(missing=[])

    monkeypatch.setattr(taslation.ocr, "Readers", readers)
    monkeypatch.setattr(taslation.pipeline, "Pipeline",
                        lambda settings, ocr=None, translator=None: Pipeline(settings, ocr, translator, engine.log))
    monkeypatch.setattr(jobs, "engine_compute", lambda settings: "")
    monkeypatch.setattr(llama_server, "small_gpu", lambda: True)  # (the launch's KV cache: never this computer's NVML)
    install_model(monkeypatch, tmp_path / "models", PLAMO)

    def make(models=(MODEL,), overlap_wait=True, **settings) -> Window:
        overlap["wait"] = 2.0 if overlap_wait else 0.0
        settings.setdefault("translator_device", "gpu")  # (never this computer's NVML)
        s = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", cache_enabled=False,
                     art_erase="off", **settings)
        return Window(s, list(models))

    make.engine = engine
    return make


# ------------------------------------------------------------------ the load at the start
def test_the_model_loads_once_at_the_start_beside_the_ocr_model_and_says_nothing(window):
    engine = window.engine
    w = window()
    assert w.settings.load_model_at_start is True  # (the default)
    w._job_init()
    w.loaded()
    assert engine.starts == 1 and engine.served.model_id == MODEL and engine.served.gpu
    assert engine.log.index("load") < engine.log.index("ocr loaded")  # asked while the OCR model loaded
    assert engine.log.count("warm page models") == 1  # warmed at the start, beside it (the judgement counted both)
    events = w.events()
    assert [d["message"].code for k, d in events if k == "model_status"] == []  # no "Loading the model", no "Loaded"
    assert _loading(events) == [True, False]  # "Loading the models..." from before the load to after it
    asked = len(engine.asked)
    assert w.translator.translate_page(["一行目です。"]) == ["T:一行目です。"]  # the first page: the model is there
    assert engine.starts == 1 and len(engine.asked) == asked  # not started again, not even asked for
    assert w.translator.revive == w._revive_engine and w.translator.restart == w._restart_engine


def test_a_page_that_needs_the_model_meanwhile_waits_for_that_load_and_says_so(window):
    engine = window.engine
    engine.hold = threading.Event()  # the start takes its time
    w = window()
    w._job_init()  # (ready without waiting for the model)
    assert engine.began.wait(5.0)
    events = w.events()
    assert "ready" in [k for k, _d in events] and _loading(events) == [True]  # usable; the indicator on
    got = []
    page = threading.Thread(target=lambda: got.append(w.translator.translate_page(["一行目です。"])))
    page.start()
    time.sleep(0.4)
    assert not got and engine.log.count("warm page models") == 1  # waits; the page models loaded beside the load
    meanwhile = w.events()
    assert _loading(meanwhile) == []  # (still loading: the indicator stays)
    engine.hold.set()
    page.join(10.0)
    w.loaded()
    assert got == [["T:一行目です。"]] and engine.starts == 1  # one start for both
    events = meanwhile + w.events()
    assert [d["message"].code for k, d in events if k == "model_status"] == ["ollama.loading", "ollama.loaded"]
    assert _loading(events) == [False]  # the indicator goes once the load is over


class _SlowLayoutCode(types.ModuleType):
    """``transformers`` as the layout model sees it, its code slow to import (CODE_S): which thread imported it, when
    (`code_done`: the import's end on the monotonic clock), and the loads of its weights (no file is read, nothing goes
    to a GPU)."""

    CODE_S = 0.4

    def __init__(self, log: list):
        super().__init__("transformers")
        self.__spec__ = importlib.machinery.ModuleSpec("transformers", None)
        self.log, self.imported_by = log, []
        self.code_done: float | None = None
        self.utils = types.ModuleType("transformers.utils")
        self.utils.logging = SimpleNamespace(disable_progress_bar=lambda: None)

    def __getattr__(self, name):
        if name != "RTDetrV2ForObjectDetection":
            raise AttributeError(name)
        time.sleep(self.CODE_S)
        self.code_done = time.monotonic()
        self.imported_by.append(threading.current_thread().name)
        self.log.append("layout code")
        log = self.log

        class Net:
            @classmethod
            def from_pretrained(cls, *a, **k):
                log.append("layout weights")
                return cls()

            def eval(self):
                return self

            def to(self, device):
                return self

        self.RTDetrV2ForObjectDetection = Net  # (imported: found at once from now on)
        return Net


@pytest.fixture
def layout_code(monkeypatch, tmp_path):
    """The layout model installed (its two files, empty) and its code slow to import (`_SlowLayoutCode`)."""
    from taslation.config import LAYOUT_MODEL

    pytest.importorskip("torch")  # (the layout model's load imports it: imported here, before anything is timed)
    folder = tmp_path / "models" / LAYOUT_MODEL.dirname
    folder.mkdir(parents=True)
    for name in LAYOUT_MODEL.missing(tmp_path / "models"):
        (folder / name).write_bytes(b"")
    code = _SlowLayoutCode([])
    monkeypatch.setitem(sys.modules, "transformers", code)
    monkeypatch.setitem(sys.modules, "transformers.utils", code.utils)
    return code


@pytest.mark.page_models
def test_the_layout_models_code_is_imported_while_the_ocr_model_loads_not_in_the_first_page(window, layout_code):
    """A page turned as the window became ready waited 5.2 s in its detection on the stand-in viewer - 4.4 s of it
    the import of the layout model's code, where no cancel reaches the job - and its first bubble came 7.1 s after the
    turn; a frame dropped meanwhile kept the worker from the next one as long. The start imports that code beside the
    OCR model's load: the first page loads the weights alone."""
    from taslation.detect import layout

    w = window(detect_model="on")
    w._job_init()  # (ready: posted)
    assert "ready" in [k for k, _d in w.events()]
    began = time.monotonic()
    layout.LayoutModel(w.settings.models_dir)._load("cpu")  # the first page's detection loads the model
    waited = time.monotonic() - began
    assert layout_code.imported_by == ["taslation-layout-code"]  # imported once, by the start's own thread ...
    log = layout_code.log
    assert log.index("layout code") < log.index("layout weights")  # ... before the page's load read the weights
    # The page did not wait for the import: at most for what was left of it as the page asked, then for its own load
    # alone, which takes less than half an import here however slow the computer. (Not `waited < CODE_S`: what was
    # left may be nearly all of it, and on a slow runner the page's own load took the wait 4 ms beyond that bound.)
    left = max(0.0, layout_code.code_done - began)
    assert waited - left < _SlowLayoutCode.CODE_S / 2, (waited, left)


@pytest.mark.page_models
def test_no_layout_code_is_imported_at_the_start_when_the_model_is_not_used(window, layout_code):
    w = window(detect_model="off")
    w._job_init()
    for thread in threading.enumerate():
        if thread.name == "taslation-layout-code":
            thread.join(5.0)
    assert layout_code.imported_by == []


def test_with_the_setting_off_the_start_is_as_before_and_the_first_line_loads_the_model(window):
    engine = window.engine
    w = window(load_model_at_start=False, overlap_wait=False)
    w._job_init()
    assert w._start_load is None and engine.starts == 0 and engine.served is None
    assert "ocr loaded" in engine.log and engine.log.count("warm page models") == 1  # warmed at the start, as before
    assert w.translator.translate_page(["一行目です。"]) == ["T:一行目です。"]
    assert engine.starts == 1 and w.model_lines() == ["ollama.loading", "ollama.loaded"]


@pytest.mark.parametrize("keep_alive", ["0", "-1"])
def test_no_load_of_its_own_with_a_keep_alive_of_zero_or_for_good(window, keep_alive):
    w = window(translator_keep_alive=keep_alive, overlap_wait=False)
    w._job_init()
    assert w._start_load is None  # "0": nothing loaded ahead would stay; "-1": loaded at the start as ever
    assert window.engine.starts == (1 if keep_alive == "-1" else 0)
    assert jobs.loads_at_start(w.settings) is False


def test_nothing_is_tried_while_the_model_is_not_installed(window):
    w = window(models=[], overlap_wait=False)
    w._job_init()
    assert w._start_load is None and window.engine.asked == []
    assert not any(k in ("model_status", "error") for k, _d in w.events())


def test_a_load_that_fails_says_nothing_and_the_first_page_tries_again(window):
    engine = window.engine
    engine.fail_with = [llama_server.CODE_EXITED]  # (the first start: the server ended as it started)
    w = window()
    w._job_init()
    w.loaded()
    assert len(engine.asked) == 1 and engine.starts == 0 and engine.served is None
    assert [k for k, _d in w.events() if k in ("model_status", "error")] == []
    assert "warm page models" in engine.log  # the page models are warmed all the same
    assert w.translator.translate_page(["一行目です。"]) == ["T:一行目です。"]
    assert engine.starts == 1 and w.model_lines() == ["ollama.loading", "ollama.loaded"]


# ------------------------------------------------------------------ a GPU the engine could not use
@pytest.mark.parametrize("reason, dialog", [(CUDA_TOO_NEW, True), ("CUDA error: out of memory", False)])
def test_a_gpu_the_engine_cannot_use_is_said_once_with_the_processor_s_line(window, reason, dialog):
    """The start on the GPU fails, the model is served on the processor (`Engine._serve_any`), the GPU marked unusable
    for the session. Said once - quietly at the start too: in the status line (no box over the book), or, for a CUDA
    build the driver is too old for (`llama_server.driver_fault`), by the dialog on the driver instead (here a
    stand-in: `_show_gpu_driver`; tests/test_gpu_driver_dialog.py has the dialog) - and the banner's line on the
    processor comes ("compute" "cpu")."""
    engine = window.engine
    engine.gpu_fails = reason
    w = window()
    w._job_init()
    w.loaded()
    assert engine.asked[0].gpu and not engine.served.gpu  # (asked for the GPU, served on the processor)
    assert llama_server.gpu_unusable() == reason
    told = [d for k, d in w.events() if k == "model_status"]
    assert [d["message"].code for d in told] == ["ollama.gpu_unusable"]  # (the start's one word, though it was quiet)
    assert [d.get("driver") for d in told] == [(reason, "") if dialog else None]  # (no driver's version known here)
    for d in told:  # (the Tk thread's handling of the event)
        w._model_status(d["message"], d["behind"], d.get("driver"))
    assert [m.code for m in w.said if isinstance(m, Message)] == ([] if dialog else ["ollama.gpu_unusable"])
    assert w.drivers == ([(reason, "")] if dialog else [])
    assert w.handled == [("compute", {"where": "cpu"})]
    assert w.translator.translate_page(["一行目です。"]) == ["T:一行目です。"]  # (translated on the processor)
    w._release_model()  # (the server stopped: the next start goes to the processor at once, and says nothing more)
    assert w.translator.translate_page(["二行目です。"]) == ["T:二行目です。"]
    assert engine.starts == 2 and not engine.launches[-1].gpu
    assert [d["message"].code for k, d in w.events() if k == "model_status"] == ["ollama.loading", "ollama.loaded"]


# ------------------------------------------------------------------ the window's close
def test_the_window_s_close_ends_the_load_under_way(window):
    engine = window.engine
    engine.hold = threading.Event()
    w = window()
    w._job_init()
    assert engine.began.wait(5.0)
    began = time.monotonic()
    w._release_model()
    w.loaded()
    assert time.monotonic() - began < 2.0  # ended at once (Stop), not waited for
    assert engine.log.count("warm page models") == 1 and w.model_lines() == []  # (warmed at the start, beside it)
    assert engine.starts == 0 and engine.served is None  # what was asked to start goes with the window


def test_the_window_s_close_stops_the_server_it_started(window):
    engine = window.engine
    w = window()
    w._job_init()
    w.loaded()
    assert engine.served is not None
    w._release_model()
    assert engine.stops == 1 and engine.served is None


# ------------------------------------------------------------------ the setting and its row
def test_the_setting_is_on_by_default_and_read_from_the_file(tmp_path):
    from pathlib import Path

    assert Settings().load_model_at_start is True
    example = Settings.from_toml(Path(__file__).resolve().parent.parent / "taslation.toml.example")
    assert example.load_model_at_start is True
    path = tmp_path / "taslation.toml"
    path.write_text("load_model_at_start = false\n", encoding="utf-8")
    assert Settings.from_toml(path).load_model_at_start is False
    assert jobs.loads_at_start(Settings()) and not jobs.loads_at_start(Settings(load_model_at_start=False))


def test_the_setting_is_the_settings_file_s_alone(hidden_root, tmp_path, monkeypatch):
    """``load_model_at_start`` left the System page: the dialog neither shows nor writes it, and a file's value
    stays."""
    monkeypatch.setattr(dlg, "place_window", lambda win, parent=None: None)
    path = tmp_path / "taslation.toml"
    path.write_text("load_model_at_start = false\n", encoding="utf-8")
    in_force = Settings.from_toml(path).with_overrides(state_dir=tmp_path / "state", models_dir=tmp_path / "models")
    got = []
    d = dlg.SettingsDialog(hidden_root, in_force, on_saved=got.append)
    assert "load_model_at_start" not in d.values() and not hasattr(d.system, "load_at_start")
    d.uppercase.set(True)
    assert d.save() is True and got == [{"uppercase": True}]
    assert Settings.from_toml(path).load_model_at_start is False
