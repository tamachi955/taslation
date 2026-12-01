"""Giving the GPU back (`OllamaTranslator.release_now`, ``ollama_num_gpu``): the requests of both translators exactly
as before without the setting, and with ``num_gpu`` in every request and warm-up with it; a model split on purpose
neither loaded again nor reported; `release_now` (the end of a live run of tools/prompt_replay.py) unloading
TASlation's own model only (another program's model in the same server stays), also with ``keep_alive`` "-1"; the
setting checked and read from the file (the Settings dialog does not hold it). Fake servers only: the machine's own
Ollama is never asked anything."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fake_ollama import FakeOllama, free_port

from taslation import netguard
from taslation.config import ConfigError, Settings
from taslation.translate import OllamaTranslator
from taslation.translate.models import PLAMO, make_translator
from taslation.translate.plamo import STOPS, PlamoTranslator
from taslation.ui.dialogs import settings as dlg

MODEL = "qwen3.5:4b"
OTHER = "someone-elses:7b"  # a model another program loaded into the same server


@pytest.fixture
def ollama():
    with FakeOllama() as fake:
        fake.tracks_loads = True
        netguard.install(allowed_ports={fake.port}, audit_hook=False)
        try:
            yield fake
        finally:
            netguard.uninstall()


class Generate(ThreadingHTTPServer):
    """A stand-in Ollama for PLaMo: /api/generate (a load with an empty prompt, an unload with ``keep_alive`` 0, else a
    translation) and /api/ps, keeping what is loaded."""

    daemon_threads = True


class GenerateHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, obj) -> None:
        body = json.dumps(obj).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        server = self.server
        if self.path == "/api/ps":
            self._send({"models": [{"name": n, "model": n, "size": 10, "size_vram": 10} for n in sorted(server.loaded)]})
        else:
            self._send({"models": [{"name": PLAMO.id}]})

    def do_POST(self):
        server = self.server
        payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode("utf-8"))
        server.requests.append({"path": self.path, **payload})
        if payload.get("keep_alive") == 0:
            server.loaded.discard(payload["model"])
            self._send({"response": "", "done": True, "done_reason": "unload"})
            return
        server.loaded.add(payload["model"])
        self._send({"response": "" if not payload.get("prompt") else "EN", "done": True, "done_reason": "stop"})


@pytest.fixture
def generate():
    server = Generate(("127.0.0.1", 0), GenerateHandler)
    server.requests, server.loaded = [], set()
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    netguard.install(allowed_ports={port}, audit_hook=False)
    try:
        yield server, f"http://127.0.0.1:{port}"
    finally:
        netguard.uninstall()
        server.shutdown()
        server.server_close()


def _warm_ups(fake):
    return [r for r in fake.requests if r["messages"] and r["messages"][-1]["content"] == "Hi"]


def _pages(fake):
    return [r for r in fake.requests if r["messages"] and r["messages"][-1]["content"] != "Hi"]


def _unloads(fake):
    return [r for r in fake.requests if not r["messages"]]


# ------------------------------------------------------------------ the setting
def test_the_device_is_empty_by_default_and_the_former_layers_are_read_as_a_device(tmp_path):
    assert Settings().translator_device == ""
    for good in ("", "gpu", "cpu"):
        Settings(state_dir=tmp_path, translator_device=good).validate()
    for bad in ("0", "20", "GPU0", "auto"):
        with pytest.raises(ConfigError, match="translator_device"):
            Settings(state_dir=tmp_path, translator_device=bad).validate()
    path = tmp_path / "taslation.toml"
    for text, device in (("ollama_num_gpu = 0\n", "cpu"), ('ollama_num_gpu = "0"\n', "cpu"),
                         ('ollama_num_gpu = "20"\n', ""), ("ollama_num_gpu = 999\n", ""),
                         ('ollama_num_gpu = "0"\ntranslator_device = "gpu"\n', "gpu")):  # (the new name wins)
        path.write_text(text, encoding="utf-8")
        loaded = Settings.from_toml(path)
        assert loaded.translator_device == device and loaded.ignored_keys == ()
        loaded.validate()


# ------------------------------------------------------------------ the chat translator's requests
def test_without_the_setting_the_chat_requests_are_as_before(ollama):
    tr = make_translator(Settings(ollama_url=ollama.url, translator_model=MODEL))
    assert tr.num_gpu is None
    tr.translate_page(["はい"])
    (warm,), (page,) = _warm_ups(ollama), _pages(ollama)
    # the options as they were built before the setting, key for key and in that order (the JSON is the same bytes)
    assert list(warm["options"].items()) == [("num_predict", 1), ("temperature", 0), ("num_ctx", 16384)]
    assert list(page["options"].items()) == [("temperature", 0.2), ("num_ctx", 16384),
                                             ("num_predict", page["options"]["num_predict"])]
    assert "num_gpu" not in json.dumps(ollama.requests)


@pytest.mark.parametrize("setting, layers", [("cpu", 0)])
def test_with_the_setting_every_chat_request_and_warm_up_carries_num_gpu(ollama, setting, layers):
    tr = make_translator(Settings(ollama_url=ollama.url, translator_model=MODEL, translator_device=setting))
    assert isinstance(tr, OllamaTranslator) and tr.num_gpu == layers
    tr.translate_page(["はい"])
    tr.translate_page(["いいえ"])
    sent = _warm_ups(ollama) + _pages(ollama)
    assert len(sent) == 3 and all(r["options"]["num_gpu"] == layers for r in sent)


def test_a_model_split_on_purpose_is_neither_loaded_again_nor_reported(ollama):
    said = []
    tr = OllamaTranslator(ollama.url, MODEL, timeout=10.0, num_gpu=12)
    tr.on_status = said.append
    ollama.shares = [0.4]  # 12 layers on the GPU: part of the model on the processor, as asked
    tr.translate_page(["はい"])
    assert ollama.loads == 1 and _unloads(ollama) == []
    assert [m.code for m in said] == ["ollama.loading", "ollama.loaded"]


# ------------------------------------------------------------------ PLaMo's requests
def test_plamo_s_requests_are_as_before_without_the_setting_and_carry_num_gpu_with_it(generate):
    server, url = generate
    plain = make_translator(Settings(ollama_url=url))
    assert isinstance(plain, PlamoTranslator) and plain.num_gpu is None
    assert list(plain._options(128).items()) == [("temperature", 0.2), ("stop", list(STOPS)), ("num_predict", 128),
                                                ("num_ctx", 8192)]
    plain.translate_page(["はい"])
    warm, line = server.requests[-2:]
    assert warm["options"] == {"num_ctx": 8192} and line["prompt"] and "num_gpu" not in line["options"]
    server.requests.clear()
    server.loaded.clear()
    layered = make_translator(Settings(ollama_url=url, translator_device="cpu"))
    assert layered._options(128)["num_gpu"] == 0
    layered.translate_page(["はい"])
    warm, line = server.requests[-2:]
    assert warm["options"] == {"num_ctx": 8192, "num_gpu": 0} and line["options"]["num_gpu"] == 0


def test_release_now_unloads_plamo_with_its_own_request(generate):
    server, url = generate
    tr = make_translator(Settings(ollama_url=url))
    tr.translate_page(["はい"])
    server.loaded.add(OTHER)
    assert tr.release_now() == [PLAMO.id]
    unloads = [r for r in server.requests if r.get("keep_alive") == 0]
    assert unloads == [{"path": "/api/generate", "model": PLAMO.id, "keep_alive": 0, "stream": False}]
    assert server.loaded == {OTHER}


# ------------------------------------------------------------------ releasing the model now
def test_release_now_unloads_taslation_s_model_and_leaves_another_program_s_alone(ollama):
    tr = OllamaTranslator(ollama.url, MODEL, timeout=10.0)
    tr.translate_page(["はい"])
    ollama.loaded.add(OTHER)
    assert tr.release_now() == [MODEL]
    assert [r["model"] for r in _unloads(ollama)] == [MODEL] and _unloads(ollama)[0]["keep_alive"] == 0
    assert ollama.loaded == {OTHER}
    ollama.requests.clear()
    assert tr.release_now() == [] and ollama.requests == []  # nothing used since: nothing is asked to go
    tr.translate_page(["いいえ"])  # the next translation loads it again, as ever
    assert ollama.loaded == {MODEL, OTHER} and ollama.loads == 2


def test_release_now_sends_nothing_for_a_translator_that_used_no_model(ollama):
    ollama.loaded.update({MODEL, OTHER})  # loaded by someone else (another program, an earlier session)
    tr = OllamaTranslator(ollama.url, MODEL, timeout=10.0)
    assert tr.release_now() == [] and ollama.requests == [] and ollama.loaded == {MODEL, OTHER}


def test_release_now_unloads_a_model_kept_for_good_too(ollama):
    tr = OllamaTranslator(ollama.url, MODEL, timeout=10.0, keep_alive="-1")
    tr.warm_up()
    tr.release()  # the end of a run: kept for good
    assert ollama.loaded == {MODEL} and _unloads(ollama) == []
    assert tr.release_now() == [MODEL] and ollama.loaded == set()


def test_release_now_skips_a_model_gone_already_and_a_server_that_is_down(ollama):
    tr = OllamaTranslator(ollama.url, MODEL, timeout=10.0)
    tr.translate_page(["はい"])
    ollama.loaded.clear()  # its keep_alive ran out
    assert tr.release_now() == [] and _unloads(ollama) == []
    port = free_port()  # nothing listens there: Ollama is down
    netguard.install(allowed_ports={ollama.port, port}, audit_hook=False)
    gone = OllamaTranslator(f"http://127.0.0.1:{port}", MODEL, timeout=1.0)
    gone._used.add(MODEL)
    assert gone.release_now() == [] and gone._used == set()


# ------------------------------------------------------------------ the Settings dialog
@pytest.fixture
def in_force(tmp_path, monkeypatch):
    monkeypatch.setattr(dlg, "place_window", lambda win, parent=None: None)
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", config_path=tmp_path / "taslation.toml")


def test_the_device_is_the_settings_file_s_alone(hidden_root, in_force):
    """``translator_device`` is not on the System page: a file that sets it (or its former name ``ollama_num_gpu``)
    loads, and the dialog neither shows nor writes it."""
    in_force.config_path.write_text("ollama_num_gpu = 0\n", encoding="utf-8")
    loaded = Settings.from_toml(in_force.config_path).with_overrides(state_dir=in_force.state_dir,
                                                                    models_dir=in_force.models_dir)
    assert loaded.translator_device == "cpu" and loaded.ignored_keys == ()
    d = dlg.SettingsDialog(hidden_root, loaded)
    assert "translator_device" not in d.values() and not hasattr(d.system, "num_gpu") and d.changed() == {}
