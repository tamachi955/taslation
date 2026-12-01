"""A stand-in for `taslation.llama_server.Engine` over a `fake_llama_server.FakeLlamaServer`, for the tests of what is
built on the engine - the translators (`taslation.translate.chat`, `taslation.translate.plamo`), the window's start and
its setup checks, the System page, the report - without a process: nothing is started, stopped or looked at.

    with FakeLlamaServer() as fake:
        engine = FakeEngine(fake)                        # serves whatever launch it is asked for, at fake.url
        translator = make_translator(settings, "qwen3.5:4b", engine=engine)
        ...
        assert engine.starts == 1 and engine.launches[0].gpu

or ``use_engine(monkeypatch, engine)``: every translator `translate.models.make_translator` makes afterwards (the
window's, a command's) gets *engine* (`models.engine_for` and `models.known_engine` give it).

What it does, as `Engine` does it (the engine's own tests: tests/test_llama_server.py):

* `serve(launch, cancel)`: the fake's address once it "serves" *launch* (on the processor where
  `llama_server.gpu_unusable` says the GPU does not work); a launch it does not serve yet counts as a start
  (``starts``, ``launches``, ``start_s`` seconds of waiting; ``began`` is set as one begins, ``hold``, an event, has
  it wait until that is set, a cancel ending the wait). ``fail_with`` (a code of `llama_server`'s ``CODE_*``, or
  a list of them, one a start): the start raises `EngineFailed` with it, ``failure`` keeps it; ``gpu_fails`` (a reason):
  a start on the GPU fails as a CUDA build too new for the driver does - the GPU marked unusable for the session
  (`llama_server.mark_gpu_unusable`) and the same model served on the processor, as `Engine._serve_any` does. A cancel
  set before it returns None. With no fake (None) it serves nothing and raises ``no_answer``. ``asked``: every launch
  asked for, as asked (before the processor's fallback); ``on_serve``: called with the launch at each start.
* `serving`, `setup` (an `EngineSetup` of what it serves), ``url``, ``port``, ``api_key`` (the fake's ``api_key``),
  ``launch``, ``started_s``, ``gpu_missing``.
* `revive` and `restart` (counted; ``revive_ok`` and ``restart_ok`` say what they return), `stop` and `finish`
  (``stops``; `llama_server.STOPPED`, None when nothing was served), `keep` (``kept``), `touch` (``touches``), `busy`,
  `asking_behind` (whether the thread asks behind the reader, per request: ``behind_seen``), `before_request`,
  `after_answer` (``answers``: the answers that began), `level`, `idle_tick`.
"""

from __future__ import annotations

import contextlib
import threading
import time
from typing import Any, Callable, Iterator

from taslation import llama_server
from taslation.llama_server import EngineFailed, EngineSetup, Launch


class FakeEngine:
    def __init__(self, fake: Any = None, *, start_s: float = 0.0, fail_with: Any = None, gpu_fails: str | None = None,
                 gpu_missing: bool = False):
        self.fake = fake
        self.start_s = float(start_s)
        self.fail_with = fail_with
        self.gpu_fails = gpu_fails
        self.gpu_missing_seen = bool(gpu_missing)
        self.failure: EngineFailed | None = None
        self.served: Launch | None = None
        self.launches: list[Launch] = []
        self.asked: list[Launch] = []  # every serve's launch as asked (before the processor's fallback)
        self.starts = 0
        self.stops = 0
        self.revived = 0
        self.restarted = 0
        self.revive_ok = True
        self.restart_ok: bool | None = True
        self.kept: Any = "unset"
        self.touches = 0
        self.answers = 0
        self.behind_seen: list[bool] = []
        self.on_serve: Callable[[Launch], Any] | None = None  # called at each start, before it answers
        self.began = threading.Event()  # set as a start begins (after on_serve, before its waits)
        self.hold: threading.Event | None = None  # a start waits until it is set; a cancel meanwhile ends it (None)
        self._behind = threading.local()
        self._lock = threading.RLock()
        self._started_s: float | None = None

    # --- what is served -------------------------------------------------------------------------------------------
    @property
    def url(self) -> str | None:
        return self.fake.url if self.served is not None and self.fake is not None else None

    @property
    def port(self) -> int | None:
        return self.fake.port if self.served is not None and self.fake is not None else None

    @property
    def launch(self) -> Launch | None:
        return self.served

    @property
    def api_key(self) -> str | None:
        return getattr(self.fake, "api_key", None) if self.served is not None else None

    @property
    def started_s(self) -> float | None:
        return self._started_s if self.served is not None else None

    @property
    def gpu_missing(self) -> bool | None:
        if self.served is None:
            return None
        return self.gpu_missing_seen if self.served.gpu else False

    def serving(self, launch: Launch) -> bool:
        served = self.served
        if served is None:
            return False
        if launch.gpu and llama_server.gpu_unusable() is not None:
            launch = launch.on_processor()
        return launch.fits(served)

    def setup(self) -> EngineSetup | None:
        launch = self.served
        if launch is None:
            return None
        return EngineSetup(launch.model_id, launch.ctx, launch.kv_cache, launch.full_window, launch.cache_ram_mib,
                           launch.gpu, self.gpu_missing, launch.chat)

    # --- serving --------------------------------------------------------------------------------------------------
    def serve(self, launch: Launch, cancel: Any = None) -> str | None:
        with self._lock:
            self.asked.append(launch)
            if cancel is not None and cancel.is_set():
                return None
            if launch.gpu and llama_server.gpu_unusable() is not None:
                launch = launch.on_processor()
            if self.serving(launch):
                return self.url
            code = self._next_failure()
            if code is not None:
                self.failure = EngineFailed(code)
                raise self.failure
            if launch.gpu and self.gpu_fails:
                llama_server.mark_gpu_unusable(self.gpu_fails)
                launch = launch.on_processor()
            if self.fake is None:
                self.failure = EngineFailed(llama_server.CODE_NO_ANSWER)
                raise self.failure
            if self.on_serve is not None:
                self.on_serve(launch)
            began = time.monotonic()
            self.began.set()
            while self.hold is not None and not self.hold.wait(0.01):
                if cancel is not None and cancel.is_set():
                    return None
            if self.start_s:
                if cancel is not None and hasattr(cancel, "wait"):
                    if cancel.wait(self.start_s):
                        return None
                else:
                    time.sleep(self.start_s)
            self.starts += 1
            self.launches.append(launch)
            self.served = launch
            self.failure = None
            self._started_s = time.monotonic() - began
            return self.url

    def _next_failure(self) -> str | None:
        fail = self.fail_with
        if isinstance(fail, list):
            return fail.pop(0) if fail else None
        return fail

    def revive(self, cancel: Any = None) -> bool:
        self.revived += 1
        if not self.revive_ok:
            return False
        wanted = self.served or (self.launches[-1] if self.launches else None)
        if wanted is None:
            return False
        self.served = None
        try:
            return self.serve(wanted, cancel) is not None
        except EngineFailed:
            return False

    def restart(self, cancel: Any = None, on_restarting: Callable[[], Any] | None = None) -> bool | None:
        self.restarted += 1
        if self.served is None:
            return None
        if on_restarting is not None:
            on_restarting()
        if not self.restart_ok:
            return self.restart_ok
        wanted, self.served = self.served, None
        try:
            return self.serve(wanted, cancel) is not None
        except EngineFailed:
            return False

    def stop(self) -> str | None:
        with self._lock:
            if self.served is None:
                return None
            self.served = None
            self.stops += 1
            return llama_server.STOPPED

    def finish(self) -> str | None:
        return self.stop()

    # --- idle, requests, yielding ---------------------------------------------------------------------------------
    def keep(self, seconds: float | None) -> None:
        self.kept = seconds

    def touch(self) -> None:
        self.touches += 1

    def idle_tick(self) -> bool:
        return False

    @contextlib.contextmanager
    def busy(self) -> Iterator[None]:
        yield

    @contextlib.contextmanager
    def asking_behind(self) -> Iterator[None]:
        was = getattr(self._behind, "on", False)
        self._behind.on = True
        try:
            yield
        finally:
            self._behind.on = was

    def before_request(self, behind: bool | None = None) -> None:
        self.behind_seen.append(bool(getattr(self._behind, "on", False)) if behind is None else bool(behind))

    def after_answer(self) -> None:
        self.answers += 1

    def level(self) -> bool:
        return False


def use_engine(monkeypatch: Any, engine: Any) -> Any:
    """Every translator made from now on in the test (`translate.models.make_translator`: the window's, a command's,
    the setup checks') is served by *engine*: `models.engine_for` and `models.known_engine` give it."""
    from taslation.translate import models

    monkeypatch.setattr(models, "engine_for", lambda settings: engine)
    monkeypatch.setattr(models, "known_engine", lambda settings: engine)
    return engine


def install_model(monkeypatch: Any, models_dir: Any, model: Any = None) -> Any:
    """*model* (a `TranslatorModel` or its id; default PLaMo) installed under *models_dir* as far as the app can tell:
    a file of a few bytes where `translate.models.model_path` looks, and any size taken for the pinned one in this test
    (`models.has_size`: a file of the real 1.8 or 2.7 GB is never written). Its path."""
    from pathlib import Path

    from taslation.translate import models

    known = model if isinstance(model, models.TranslatorModel) else (models.by_id(model) if model else models.PLAMO)
    path = models.model_path(known, Path(models_dir))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"GGUF")
    monkeypatch.setattr(models, "has_size", lambda path, size: True)
    return path
