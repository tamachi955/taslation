"""What the chat translator says when a request fails: a TranslationError whose .message is a coded Message, with no
raw JSON and none of the operating system's (localised) error text."""
from __future__ import annotations

import threading
import time

import pytest
from fake_llama_server import CHAT, FakeLlamaServer, free_port

from taslation import netguard, osys
from taslation.messages import english_templates
from taslation.translate import TranslationError
from taslation.translate.chat import ChatTranslator
from taslation.translate.llama_http import error_detail


@pytest.fixture
def server():
    with FakeLlamaServer() as fake:
        netguard.install(allowed_ports={fake.port}, audit_hook=False)
        try:
            yield fake
        finally:
            netguard.uninstall()


@pytest.mark.parametrize("streamed", [False, True])
def test_other_http_errors_say_what_the_server_said(server, streamed):
    server.script.append((500, {"error": {"code": 500, "message": "the model's process has ended",
                                          "type": "server_error"}}))  # (llama-server's error object)
    tr = ChatTranslator(server.url)
    with pytest.raises(TranslationError) as info:
        tr.translate_page(["こんにちは"], cancel=threading.Event() if streamed else None)
    m = info.value.message
    assert m.code == "ollama.http_error"
    assert dict(m.params) == {"status": 500, "path": CHAT, "detail": "the model's process has ended"}
    assert str(m) == english_templates()["ollama.http_error"].format(status=500)  # (the system's own words)
    assert english_templates(osys.WINDOWS)["ollama.http_error"].format(status=500) == (
        "The translation program refused (500). Press Translate to try again; if it repeats, restart your PC.")
    assert str(info.value) == str(m) and "{" not in str(m)  # no raw JSON


def test_error_detail_reads_the_error_of_the_json():
    assert error_detail(b'{"error": {"code": 404, "message": "File Not Found", "type": "not_found_error"}}') == (
        "File Not Found")
    assert error_detail(b'{"error":"model \'x\' not found"}') == "model 'x' not found"
    assert error_detail(b"404 page not found") == "404 page not found"
    assert len(error_detail(b"x" * 1000)) == 300


@pytest.mark.parametrize("streamed", [False, True])
def test_a_server_that_is_not_running_is_unreachable(streamed):
    port = free_port()
    netguard.install(allowed_ports={port}, audit_hook=False)
    try:
        url = f"http://127.0.0.1:{port}"
        tr = ChatTranslator(url, timeout=5)
        with pytest.raises(TranslationError) as info:
            tr.translate_page(["x"], cancel=threading.Event() if streamed else None)
    finally:
        netguard.uninstall()
    m = info.value.message
    assert m.code == "ollama.unreachable" and dict(m.params) == {"url": url}
    assert info.value.message.params["url"] == url and "WinError" not in str(info.value)  # not in the system's language


@pytest.mark.parametrize("streamed", [False, True])
def test_an_answer_that_does_not_come_times_out(server, streamed):
    server.before_first = 5.0
    tr = ChatTranslator(server.url, timeout=0.6)
    started = time.monotonic()
    with pytest.raises(TranslationError) as info:
        tr.translate_page(["こんにちは"], cancel=threading.Event() if streamed else None)
    assert time.monotonic() - started < 3.0
    m = info.value.message
    assert m.code == "ollama.timeout" and m.params["seconds"] == pytest.approx(0.6)
    assert str(m) == "The translation took too long. Press Translate to try again."


def test_an_answer_without_translations_says_how_long_it_was(server):
    server.script.append("I cannot help with that.")
    with pytest.raises(TranslationError) as info:
        ChatTranslator(server.url).translate_page(["こんにちは"])
    m = info.value.message
    assert m.code == "ollama.bad_answer" and m.params["chars"] == len("I cannot help with that.")


def test_a_url_off_this_computer_is_refused_with_a_message():
    with pytest.raises(TranslationError) as info:
        ChatTranslator("http://192.168.1.10:8080")
    assert info.value.message.code == "ollama.not_loopback"
    assert info.value.message.params["url"] == "http://192.168.1.10:8080"
