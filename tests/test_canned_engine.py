"""tools/canned_engine.py: the canned llama-server read as the app reads the real one (`llama_http.Client`, streamed
and in one piece), the canned engine serving the translators (`PlamoTranslator`, `ChatTranslator`) as
`llama_server.Engine` does, and its places in the app (`use`, `as_installed`) put back. Nothing is started: the
server is a thread of the test's on a loopback port, the engine a stand-in."""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import canned_engine as ce  # noqa: E402

from taslation import health, llama_server  # noqa: E402
from taslation.translate import models  # noqa: E402
from taslation.translate.chat import ChatTranslator  # noqa: E402
from taslation.translate.llama_http import Client  # noqa: E402
from taslation.translate.plamo import PlamoTranslator  # noqa: E402


def _launch(tmp_path: Path, model: models.TranslatorModel = models.PLAMO) -> llama_server.Launch:
    return llama_server.Launch.make(tmp_path / "model.gguf", model.id, model.ctx, False, chat=model.chat)


def test_the_canned_server_answers_as_llama_server_streamed_and_in_one_piece():
    server = ce.CannedServer(answer_ms=5)
    try:
        client = Client(server.url)
        assert client.health() == "ok" and client.answers() and client.props()["total_slots"] == 1
        whole = client.complete("prompt", max_tokens=64)
        assert whole.text == "Line 1." and whole.finish == "stop"
        assert whole.stats["eval_count"] == len("Line 1.") and whole.stats["prompt_eval_duration"] > 0
        assert whole.stats["total_duration"] > 0 and whole.computed == 2  # (a token about three characters)
        pieces: list[str] = []
        streamed = client.complete("another prompt", max_tokens=64, on_piece=pieces.append)
        assert streamed.text == "Line 2." == "".join(pieces) and len(pieces) == 2 and streamed.stats["eval_count"] == 7
        # a chat: one line per bubble of the request's JSON line, by its ids
        bubbles = json.dumps([{"id": 1, "ja": "あ"}, {"id": 2, "ja": "い"}], ensure_ascii=False)
        messages = [{"role": "system", "content": "s"},
                    {"role": "user", "content": "Bubbles to translate:\n" + bubbles}]
        chat = client.chat(messages, max_tokens=512)
        assert json.loads(chat.text) == {"translations": [{"id": 1, "text": "Line 3."}, {"id": 2, "text": "Line 4."}]}
        got: list[str] = []
        chat = client.chat(messages, max_tokens=512, on_piece=got.append)
        assert json.loads("".join(got))["translations"][1]["text"] == "Line 6." and chat.stats["prompt_eval_count"]
        # a warming step: at once, no text, no line counted
        warm = client.warm("prompt and more")
        assert warm.text == "" and warm.finish == "length" and server.lines == 6
        assert server.counts["/completion"] == 3 and server.counts["/v1/chat/completions"] == 2
        assert server.counts["/health"] >= 2
        client.close()
    finally:
        server.stop()
    assert not Client(server.url, timeout=1).answers(timeout=0.5)  # (stopped: nothing answers there any more)


def test_the_canned_engine_serves_plamo_as_the_engine_does(tmp_path):
    server = ce.CannedServer(answer_ms=5)
    engine = ce.CannedEngine(server, load_s=0.2, again_s=0.0)
    changes: list[str] = []
    engine.on_change = changes.append
    try:
        launch = _launch(tmp_path)
        assert engine.url is None and engine.setup() is None and not engine.serving(launch)
        translator = PlamoTranslator(None, engine=engine, launch=launch)
        began = time.monotonic()
        assert translator.translate_page(["こんにちは", "さようなら"]) == ["Line 1.", "Line 2."]
        assert time.monotonic() - began >= 0.2  # (its first start's wait)
        assert engine.starts == 1 and engine.serving(launch) and engine.url == server.url
        assert engine.setup().to_record()["model_id"] == models.PLAMO.id and engine.started_s >= 0.2
        assert engine.launch.port == server.port and engine.api_key is None and engine.own_pid is None
        assert translator.last_stats["eval_count"] == 7 and translator.gpu_share() == 0.0
        assert translator.release_now() == [models.PLAMO.id] and engine.stops == 1 and engine.url is None
        assert translator.translate_page(["また"]) == ["Line 3."] and engine.starts == 2  # (started again, no wait)
        assert changes == ["load", "unload", "load"]
        # a restart (no answer twice) and a revive (the server found gone)
        assert engine.restart() is True and engine.starts == 3 and engine.revive() is True and engine.starts == 3
        assert engine.finish() == llama_server.STOPPED and engine.serve(launch) is None  # (nothing after its end)
    finally:
        engine.finish()
        server.stop()


def test_the_canned_engine_serves_the_chat_translator_streamed_and_a_cancel_ends_its_first_start(tmp_path):
    server = ce.CannedServer(answer_ms=5)
    engine = ce.CannedEngine(server, load_s=5.0)
    try:
        launch = _launch(tmp_path, models.QWEN)
        cancel = threading.Event()
        timer = threading.Timer(0.1, cancel.set)
        timer.start()
        began = time.monotonic()
        assert engine.serve(launch, cancel) is None and time.monotonic() - began < 2.0 and engine.starts == 0
        engine.load_s = 0.0
        translator = ChatTranslator(None, models.QWEN.id, engine=engine, launch=launch)
        items: list[tuple[int, str]] = []
        out = translator.translate_page(["あ", "い"], on_item=lambda i, text: items.append((i, text)))
        assert out == ["Line 1.", "Line 2."] and items == [(0, "Line 1."), (1, "Line 2.")]
        assert server.counts["/v1/chat/completions"] == 1 and engine.starts == 1
        # the idle timer: let go of after that long without a request
        engine.keep(0.0)
        assert engine.idle_tick() and engine.url is None and engine.stops == 1
    finally:
        engine.finish()
        server.stop()


def test_use_and_as_installed_put_the_canned_engine_in_place_and_back(tmp_path):
    from taslation.config import Settings
    from taslation.translate.models import make_translator

    server = ce.CannedServer(answer_ms=1)
    engine = ce.CannedEngine(server, load_s=0.0)
    own = (models.engine_for, models.known_engine, models.engines)
    undo = ce.use(engine)
    try:
        settings = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", translator_device="cpu")
        assert models.engine_for(settings) is engine and models.known_engine(settings) is engine
        assert models.engines() == [engine] and make_translator(settings, models.PLAMO.id).engine is engine
    finally:
        undo()
        engine.finish()
        server.stop()
    assert (models.engine_for, models.known_engine, models.engines) == own

    real_ids, real_check = models.installed_ids, health.check_engine
    settings = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", translator_device="cpu")
    assert models.PLAMO.id not in models.installed_ids(settings.models_dir)
    put_back = ce.as_installed()
    try:
        assert models.installed_ids(settings.models_dir) == [models.PLAMO.id]
        assert health.check_translation_model(settings, "English") == []  # (no download offered)
        assert all(m.code != "health.ollama_not_installed" for m in health.check_engine(settings))
    finally:
        put_back()
    assert (models.installed_ids, health.check_engine) == (real_ids, real_check)
