"""The health checks the window runs at the start and while a problem stands: fast, the disk and what this process's
translation engine last found, in Messages (nothing is started or asked for them)."""
from __future__ import annotations

import socket
import time

import pytest
from fake_engine import FakeEngine, install_model, use_engine
from fake_llama_server import FakeLlamaServer, free_port

from taslation import health, llama_server, netguard, osys
from taslation.config import OCR_REQUIRED_FILES, OCR_MODEL_DIRNAME, Settings
from taslation.llama_server import EngineFailed
from taslation.messages import english_templates, render
from taslation.translate.models import PLAMO, QWEN


def _settings(tmp_path, model: str = QWEN.id, ocr: bool = True, engine: bool = True) -> Settings:
    """Settings whose translation program is a file of its own under *tmp_path* (``engine_path``: never this
    computer's install) when *engine*, else a folder without one."""
    program = tmp_path / "engine"
    program.mkdir(parents=True)
    if engine:
        (program / llama_server.EXE_NAME).write_bytes(b"MZ")
    s = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", translator_model=model,
                 engine_path=str(program))
    if ocr:
        folder = tmp_path / "models" / OCR_MODEL_DIRNAME
        folder.mkdir(parents=True)
        for name in OCR_REQUIRED_FILES:
            (folder / name).write_text("x", encoding="utf-8")
    return s


def test_a_quick_get_of_the_engine_s_health_and_nothing_listening_told_fast():
    with FakeLlamaServer() as fake:
        netguard.install(allowed_ports={fake.port}, audit_hook=False)  # the look reaches nothing else
        try:
            status, body = health.get(fake.url, "/health")
            assert status == 200 and b'"ok"' in body
            fake.loading = True
            assert health.get(fake.url, "/health")[0] == 503
        finally:
            netguard.uninstall()
    port = free_port()
    started = time.monotonic()
    assert health.get(f"http://127.0.0.1:{port}", "/health") is None
    assert time.monotonic() - started < 1.5  # one attempt with a short timeout, not Windows' 2 s of retries
    started = time.monotonic()
    assert health.get(f"http://localhost:{port}", "/health", timeout=1.0) is None
    assert time.monotonic() - started < 1.8  # both addresses of localhost, within the time given


def test_a_url_off_this_computer_is_never_contacted(monkeypatch):
    def no_connect(*args, **kwargs):
        raise AssertionError("no connection may be attempted")

    monkeypatch.setattr(socket.socket, "connect", no_connect)
    assert health.get("http://example.com:8080", "/health") is None
    assert health.get("http://192.168.1.10:8080", "/health") is None and health.get("ftp://127.0.0.1:1", "/") is None


def test_check_names_every_problem(tmp_path, monkeypatch):
    good = _settings(tmp_path / "a")
    install_model(monkeypatch, good.models_dir, QWEN)
    assert health.check(good) == []
    no_ocr = _settings(tmp_path / "b", ocr=False)
    install_model(monkeypatch, no_ocr.models_dir, QWEN)
    (ocr,) = health.check(no_ocr)
    assert ocr.code == "health.ocr_missing"
    assert dict(ocr.params) == {"path": str(no_ocr.ocr_model_dir)}
    assert not health.ocr_available(no_ocr.ocr_model_dir) and health.ocr_available(good.ocr_model_dir)
    no_model = _settings(tmp_path / "c")
    (missing,) = health.check(no_model)
    assert missing.code == "translator.model_missing" and dict(missing.params)["model"] == QWEN.id


def test_the_engine_missing_and_an_engine_that_did_not_start(tmp_path, monkeypatch):
    s = _settings(tmp_path / "a", engine=False)
    install_model(monkeypatch, s.models_dir, QWEN)
    (missing,) = health.check(s)
    assert missing.code == "health.ollama_not_installed" and dict(missing.params) == {}
    assert render(missing, english_templates(osys.WINDOWS)) == (
        "The translation program is not installed. Double-click install.cmd in the TASlation folder.")
    assert render(missing, english_templates(osys.LINUX)) == (
        "The translation program is not installed. Open a terminal in the TASlation folder and run ./install.sh.")
    assert str(missing) == render(missing, english_templates())  # (the system that runs)
    assert health.check_engine(s) == [missing]
    s = _settings(tmp_path / "b")
    install_model(monkeypatch, s.models_dir, QWEN)
    engine = use_engine(monkeypatch, FakeEngine())
    assert health.check(s) == []  # (an engine that never tried: nothing to say)
    engine.failure = EngineFailed(llama_server.CODE_EXITED, "3221226505")
    (down,) = health.check(s)
    assert down.code == "health.ollama_no_answer"
    assert str(down).startswith("The translation program did not start.")
    engine.failure = EngineFailed(llama_server.CODE_NO_LIBRARY, "libgomp.so.1")  # (Linux: the loader's line)
    (lacking,) = health.check(s)
    assert lacking.code == "health.engine_library_missing" and dict(lacking.params) == {"library": "libgomp.so.1"}
    assert str(lacking).startswith("The translation program cannot start: the system library libgomp.so.1 is missing.")
    for code in (llama_server.CODE_NO_MODEL, llama_server.CODE_NO_ENGINE):  # (the model's line, the program's line)
        engine.failure = EngineFailed(code)
        assert health.check_engine(s) == []
    engine.failure = None  # (a start went through)
    assert health.check(s) == []


def test_the_engine_s_check_starts_nothing(tmp_path, monkeypatch):
    s = _settings(tmp_path)

    def refused(*args, **kwargs):
        raise AssertionError("the check started an engine")

    from taslation.translate import models

    monkeypatch.setattr(models, "engine_for", refused)
    assert health.check_engine(s) == []  # (no engine made yet: `known_engine` makes none)


def test_the_default_model_is_install_cmds_and_no_command_is_named(tmp_path, monkeypatch):
    assert Settings.translator_model == "auto"  # the target language chooses (translate/models.py)
    s = _settings(tmp_path, model="auto")
    (missing,) = health.check(s)
    assert missing.code == "translator.model_missing"
    windows, elsewhere = english_templates(osys.WINDOWS), english_templates(osys.MACOS)
    assert render(missing, windows) == ("The translation model for this language, PLaMo 3 Translate 2B, is not "
                                        "installed. Run install.cmd again to install it.")
    assert render(missing, elsewhere) == ("The translation model for this language, PLaMo 3 Translate 2B, is not "
                                          "installed. To install it, open a terminal in the TASlation folder and run "
                                          "./install.sh again.")
    install_model(monkeypatch, s.models_dir, QWEN)  # Qwen stands in for a language PLaMo writes: a notice
    (other,) = health.check(s)
    assert other.code == "translator.other_model" and dict(other.params)["used"] == QWEN.display_name
    assert render(other, windows).endswith("Run install.cmd again to install PLaMo 3 Translate 2B.")
    assert render(other, elsewhere).endswith("To install PLaMo 3 Translate 2B, open a terminal in the TASlation folder "
                                             "and run ./install.sh again.")
    install_model(monkeypatch, s.models_dir, PLAMO)
    assert health.check(s) == []
    assert [m.code for m in health.check(s, language="Turkish")] == []  # (Qwen writes it, and is there)
    no_ocr = _settings(tmp_path / "b", ocr=False)
    install_model(monkeypatch, no_ocr.models_dir, PLAMO)
    (ocr,) = health.check(no_ocr, model=PLAMO.id)
    assert render(ocr, windows) == ("The part that reads Japanese is missing. Double-click install.cmd in the "
                                    "TASlation folder. Pages already translated still show.")
    assert render(ocr, elsewhere) == ("The part that reads Japanese is missing. Open a terminal in the TASlation "
                                      "folder and run ./install.sh. Pages already translated still show.")
    for message in (missing, other, ocr):  # (a terminal on Linux and macOS alone, where install.sh runs in one)
        assert "command" not in message.params and "Ollama" not in str(message)
        assert "terminal" not in render(message, windows) and "terminal" in render(message, elsewhere)


def test_a_model_named_by_the_setting_is_that_one_installed_or_not(tmp_path, monkeypatch):
    s = _settings(tmp_path, model=QWEN.id)
    install_model(monkeypatch, s.models_dir, PLAMO)  # (PLaMo cannot stand in for the model the setting names)
    (missing,) = health.check(s)
    assert missing.code == "translator.model_missing" and dict(missing.params)["model"] == QWEN.id
    assert health.check(s, model=PLAMO.id) == []  # (a command's --model in its place)


@pytest.mark.parametrize("cut", [True, False])
def test_a_model_file_of_another_size_is_not_installed(tmp_path, cut):
    s = _settings(tmp_path, model=PLAMO.id)
    from taslation.translate.models import model_path

    path = model_path(PLAMO, s.models_dir)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"GGUF" if cut else b"")  # (a download that stopped; never the real size here)
    assert [m.code for m in health.check(s)] == ["translator.model_missing"]
