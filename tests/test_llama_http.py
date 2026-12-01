"""The HTTP side of talking to llama-server (`taslation.translate.llama_http`), not yet used by the app: the two
request bodies and the two answer shapes as data (Ollama's statistics in their keys and units), the Server-Sent Events
split anywhere, both paths in one piece and streamed against the fake server (tests/fake_llama_server.py), the schema
refused and plain JSON taken, every error code, a cancel that ends the server's writing, one connection kept per thread
and found again after the server started again, the warming, /health while the model loads, the bounds of an answer
that does not come, and the loopback alone."""
from __future__ import annotations

import ast
import json
import socket
import threading
import time
from pathlib import Path

import pytest

from fake_llama_server import FakeLlamaServer, free_port
from taslation.messages import Cancelled
from taslation.translate import TranslationError
from taslation.translate import llama_http as lh
from taslation.translate.llama_http import (Answer, Client, Loading, NoAnswer, SseParser, StreamReader, chat_answer,
                                            chat_body, completion_answer, completion_body, error_detail, stats_of,
                                            without_bos)
from taslation.translate.plamo import BOS, STOPS, pfml_prompt

SCHEMA = {"type": "object", "properties": {"translations": {"type": "array"}}, "required": ["translations"]}


@pytest.fixture(autouse=True)
def short_waits(monkeypatch):
    monkeypatch.setattr(lh, "POLL_S", 0.02)


def code_of(info: pytest.ExceptionInfo) -> str:
    return info.value.message.code


def bubbles(*lines: str) -> list[dict[str, str]]:
    """Messages as the chat translator builds them: the bubbles' JSON line last."""
    items = [{"id": i + 1, "ja": t} for i, t in enumerate(lines)]
    return [{"role": "system", "content": "You are a professional manga translator."},
            {"role": "user", "content": "Bubbles to translate:\n" + json.dumps(items, ensure_ascii=False)}]


# ------------------------------------------------------------------------------------------------ requests as data
def test_a_completion_body_holds_what_the_raw_path_sends():
    body = completion_body("p", max_tokens=64, temperature=0.2, stop=STOPS)
    assert body == {"prompt": "p", "n_predict": 64, "temperature": 0.2, "top_k": 40, "top_p": 0.9,
                    "stop": list(STOPS), "cache_prompt": True, "stream": False}  # (no seed: the server draws one)
    body = completion_body("p", max_tokens=0, seed=7, stream=True, sampling={"top_k": 1})
    assert body["seed"] == 7 and body["stream"] is True and body["n_predict"] == 0
    assert body["top_k"] == 1 and "top_p" not in body


def test_a_chat_body_holds_what_the_chat_path_sends():
    messages = bubbles("こんにちは")
    body = chat_body(messages, max_tokens=512, schema=SCHEMA, stream=True, seed=3)
    assert body["messages"] == messages and body["messages"] is not messages
    assert body["max_tokens"] == 512 and body["seed"] == 3 and body["cache_prompt"] is True
    assert body["response_format"] == {"type": "json_schema", "json_schema": {"schema": SCHEMA}}
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert body["stream"] is True and body["stream_options"] == {"include_usage": True}
    plain = chat_body(messages, json_mode=True, thinking=None)
    assert plain["response_format"] == {"type": "json_object"}
    assert "chat_template_kwargs" not in plain and "stream_options" not in plain and "max_tokens" not in plain
    assert "seed" not in plain and plain["stream"] is False
    assert "response_format" not in chat_body(messages)


def test_the_beginning_of_sequence_text_comes_off_once():
    prompt = pfml_prompt("こんにちは", "en")
    assert prompt.startswith(BOS)
    assert without_bos(prompt, BOS) == prompt[len(BOS):] and not without_bos(prompt, BOS).startswith(BOS)
    assert without_bos(BOS + BOS + "x", BOS) == BOS + "x"
    assert without_bos("x", BOS) == "x" and without_bos("x", "") == "x"


# ------------------------------------------------------------------------------------------------- answers as data
def test_the_statistics_are_ollamas_keys_in_ollamas_units():
    obj = {"content": "Hi", "stop": True, "stop_type": "limit", "tokens_evaluated": 120, "tokens_predicted": 2,
           "tokens_cached": 122, "timings": {"cache_n": 100, "prompt_n": 20, "prompt_ms": 12.5, "predicted_n": 2,
                                             "predicted_ms": 30.25, "predicted_per_second": 66.1}}
    answer = completion_answer(obj, elapsed_s=0.05)
    assert answer.text == "Hi" and answer.finish == "length" and answer.cached == 100 and answer.computed == 20
    assert answer.stats == {"prompt_eval_count": 120, "eval_count": 2, "prompt_eval_duration": 12_500_000,
                            "eval_duration": 30_250_000, "total_duration": 50_000_000, "done_reason": "length"}
    assert tuple(answer.stats) == lh.STATS_KEYS
    assert all(type(answer.stats[k]) is int for k in lh.STATS_KEYS[:5])  # (nanoseconds as Ollama gave them)
    assert answer.timings["predicted_per_second"] == 66.1  # (the server's own, as sent)
    # without the client's time: the server's two durations; without tokens_evaluated: computed and cached together
    bare = completion_answer({"content": "", "stop": True, "stop_type": "eos", "timings": obj["timings"]})
    assert bare.stats["total_duration"] == 42_750_000 and bare.stats["prompt_eval_count"] == 120
    assert bare.finish == "stop" and bare.stats["done_reason"] == "stop"
    # nothing said: None, and the cache from tokens_cached
    none = completion_answer({"content": "x", "stop": True, "stop_type": "word", "tokens_cached": 9})
    assert none.stats == {"prompt_eval_count": None, "eval_count": None, "prompt_eval_duration": None,
                          "eval_duration": None, "total_duration": None, "done_reason": "stop"}
    assert none.cached == 9 and none.computed is None
    assert stats_of({"prompt_n": -1, "cache_n": -1}) == {k: None for k in lh.STATS_KEYS[:5]} | {"done_reason": "stop"}


def test_a_chat_answer_in_one_piece():
    obj = {"choices": [{"index": 0, "finish_reason": "length", "message": {"role": "assistant", "content": "{}"}}],
           "usage": {"prompt_tokens": 50, "completion_tokens": 4, "total_tokens": 54},
           "timings": {"cache_n": 40, "prompt_n": 10, "prompt_ms": 2.0, "predicted_n": 4, "predicted_ms": 8.0}}
    answer = chat_answer(obj)
    assert (answer.text, answer.finish, answer.cached) == ("{}", "length", 40)
    assert answer.stats["prompt_eval_count"] == 50 and answer.stats["eval_count"] == 4
    assert answer.stats["prompt_eval_duration"] == 2_000_000 and answer.stats["total_duration"] == 10_000_000
    with pytest.raises(TranslationError) as e:
        chat_answer({"choices": []})
    assert e.value.message.code == "ollama.bad_json" and e.value.message.params == {"path": lh.CHAT_PATH}


def test_what_an_error_answer_says():
    assert error_detail(b'{"error": {"code": 400, "message": "Failed to parse grammar", "type": "x"}}') == (
        "Failed to parse grammar")
    assert error_detail(b'{"error": {"code": 500, "type": "server_error"}}') == "server_error"
    assert error_detail(b'{"error": "plain"}') == "plain"
    assert error_detail(b"Not Found ") == "Not Found"
    assert len(error_detail(("x" * 1000).encode())) == lh.DETAIL_CHARS


# ---------------------------------------------------------------------------------------------- server-sent events
STREAM = ('data: {"content": "こん", "stop": false}\r\n\r\n'
          ": a comment the server may send\n"
          "event: message\nid: 7\nretry: 100\n"
          'data: {"content": "にちは",\ndata:  "stop": false}\n\n'
          'error: {"code": 500, "message": "boom"}\n'
          "data: [DONE]\n\n"
          'data: {"tail": 1}').encode("utf-8")
EVENTS = [("data", '{"content": "こん", "stop": false}'), ("data", '{"content": "にちは",\n "stop": false}'),
          ("error", '{"code": 500, "message": "boom"}'), ("data", "[DONE]"), ("data", '{"tail": 1}')]


def test_server_sent_events_come_out_whole_however_the_bytes_are_split():
    for at in range(len(STREAM) + 1):  # (inside a UTF-8 sequence too)
        parser = SseParser()
        assert parser.feed(STREAM[:at]) + parser.feed(STREAM[at:]) + parser.end() == EVENTS, at
    parser, got = SseParser(), []
    for byte in STREAM:
        got += parser.feed(bytes([byte]))
    assert got + parser.end() == EVENTS
    with pytest.raises(UnicodeDecodeError):
        SseParser().feed(b"data: \xff\xfe\n\n")


def completion_events(*pieces: str, last: dict | None = None) -> list[tuple[str, str]]:
    events = [("data", json.dumps({"content": p, "stop": False})) for p in pieces]
    final = {"content": "", "stop": True, "stop_type": "eos", "tokens_evaluated": 30, "tokens_predicted": 3,
             "timings": {"cache_n": 25, "prompt_n": 5, "prompt_ms": 1.0, "predicted_n": 3, "predicted_ms": 6.0}}
    return events + [("data", json.dumps(final if last is None else last))]


def chat_events(*pieces: str, finish: str | None = "stop", done: bool = True) -> list[tuple[str, str]]:
    def chunk(delta, reason=None):
        return ("data", json.dumps({"choices": [{"index": 0, "delta": delta, "finish_reason": reason}]}))

    events = [chunk({"role": "assistant", "content": None}), chunk({"reasoning_content": "hmm"})]
    events += [chunk({"content": p}) for p in pieces]
    if finish:
        events.append(chunk({}, finish))
        events.append(("data", json.dumps({"choices": [], "usage": {"prompt_tokens": 40, "completion_tokens": 3},
                                           "timings": {"cache_n": 39, "prompt_n": 1, "prompt_ms": 0.5,
                                                       "predicted_n": 3, "predicted_ms": 9.0}})))
    if done:
        events.append(("data", "[DONE]"))
    return events


def test_a_streamed_completion_is_gathered_piece_by_piece():
    got: list[str] = []
    reader = StreamReader(False, lh.COMPLETION_PATH, got.append)
    for kind, data in completion_events("A ", "lin", "e."):
        reader.event(kind, data)
    assert reader.complete and got == ["A ", "lin", "e."]
    reader.event("error", "{}")  # (after the end: let be)
    answer = reader.answer(elapsed_s=0.01)
    assert answer.text == "A line." and answer.cached == 25 and answer.finish == "stop"
    assert answer.stats["prompt_eval_count"] == 30 and answer.stats["eval_duration"] == 6_000_000
    unfinished = StreamReader(False, lh.COMPLETION_PATH)
    for kind, data in completion_events("A ")[:-1] + [("data", "[DONE]")]:
        unfinished.event(kind, data)
    unfinished.ended()
    with pytest.raises(TranslationError) as e:
        unfinished.answer()
    assert code_of(e) == "ollama.broke_off" and e.value.message.params == {"path": lh.COMPLETION_PATH}


def test_a_streamed_chat_ends_with_done_after_its_finish_or_with_the_body():
    got: list[str] = []
    reader = StreamReader(True, lh.CHAT_PATH, got.append)
    for kind, data in chat_events("{\"a\"", ": 1}", finish="length"):
        reader.event(kind, data)
    assert reader.complete and got == ["{\"a\"", ": 1}"]  # (the role alone and a reasoning text give nothing)
    answer = reader.answer()
    assert (answer.text, answer.finish, answer.cached) == ('{"a": 1}', "length", 39)
    assert answer.stats["prompt_eval_count"] == 40 and answer.stats["eval_count"] == 3
    without_done = StreamReader(True, lh.CHAT_PATH)
    for kind, data in chat_events("x", done=False):
        without_done.event(kind, data)
    assert not without_done.complete
    without_done.ended()
    assert without_done.complete and without_done.answer().text == "x"
    no_finish = StreamReader(True, lh.CHAT_PATH)
    for kind, data in chat_events("x", finish=None):
        no_finish.event(kind, data)
    no_finish.ended()
    with pytest.raises(TranslationError) as e:
        no_finish.answer()
    assert code_of(e) == "ollama.broke_off"


@pytest.mark.parametrize("kind, data, code, detail", [
    ("error", '{"code": 500, "message": "boom"}', "ollama.reported_error", "boom"),
    ("error", "not json", "ollama.reported_error", "not json"),
    ("data", '{"error": {"code": 500, "message": "out of memory", "type": "server_error"}}', "ollama.reported_error",
     "out of memory"),
    ("data", "not json", "ollama.bad_json", None),
    ("data", "[1, 2]", "ollama.bad_json", None),
])
def test_a_streamed_error_or_garbage(kind, data, code, detail):
    with pytest.raises(TranslationError) as e:
        StreamReader(False, lh.COMPLETION_PATH).event(kind, data)
    assert code_of(e) == code
    if detail is not None:
        assert e.value.message.params == {"path": lh.COMPLETION_PATH, "detail": detail}


# ------------------------------------------------------------------------------------------------- the loopback
@pytest.mark.parametrize("url", ["http://example.com:8080", "http://10.0.0.5:8080", "http://192.168.1.2",
                                 "ftp://127.0.0.1:8080", "http://127.0.0.1:99999", "file:///C:/x"])
def test_anything_but_the_loopback_is_refused(url):
    with pytest.raises(TranslationError) as e:
        Client(url)
    assert code_of(e) == "ollama.not_loopback" and e.value.message.params == {"url": url}


@pytest.mark.parametrize("url", ["http://127.0.0.1:8080", "http://localhost:8080/", "http://[::1]:8080"])
def test_the_loopback_is_taken(url):
    assert Client(url).base == url.rstrip("/")


def test_the_module_takes_nothing_from_the_ollama_transport():
    tree = ast.parse(Path(lh.__file__).read_text("utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert "ollama" not in (node.module or ""), node.module
        elif isinstance(node, ast.Import):
            assert not any("ollama" in a.name for a in node.names)


# ------------------------------------------------------------------------------------------- against the fake
def test_the_raw_path_in_one_piece_and_streamed():
    prompt = without_bos(pfml_prompt("こんにちは", "en"), BOS)
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        whole = client.complete(prompt, max_tokens=64, stop=STOPS)
        got: list[str] = []
        streamed = client.complete(prompt, max_tokens=64, stop=STOPS, on_piece=got.append)
        assert whole.text == streamed.text == "T:こんにちは"
        assert len(got) > 1 and "".join(got) == streamed.text  # (handed over piece by piece)
        assert fake.requests[0]["stream"] is False and fake.requests[1]["stream"] is True
        assert fake.requests[0]["prompt"] == prompt and not prompt.startswith(BOS)
        assert fake.requests[0]["stop"] == list(STOPS) and fake.requests[0]["cache_prompt"] is True
        for answer in (whole, streamed):
            assert answer.finish == "stop" and set(answer.stats) == set(lh.STATS_KEYS)
            assert answer.stats["prompt_eval_count"] == len(prompt)
            assert answer.stats["eval_count"] == len("T:こんにちは")
            assert answer.stats["eval_duration"] == int(len("T:こんにちは") * 10.0 * 1e6)
            assert answer.stats["total_duration"] > 0
        assert fake.connections == 1


def test_the_chat_path_in_one_piece_and_streamed():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        whole = client.chat(bubbles("こんにちは", "はい"), max_tokens=512, schema=SCHEMA, seed=1)
        got: list[str] = []
        streamed = client.chat(bubbles("こんにちは", "はい"), max_tokens=512, schema=SCHEMA, on_piece=got.append)
        expected = {"translations": [{"id": 1, "text": "T:こんにちは"}, {"id": 2, "text": "T:はい"}]}
        assert json.loads(whole.text) == json.loads(streamed.text) == expected
        assert "".join(got) == streamed.text and len(got) > 1
        sent = fake.requests[1]
        assert sent["stream_options"] == {"include_usage": True} and sent["chat_template_kwargs"] == {
            "enable_thinking": False}
        assert sent["response_format"]["type"] == "json_schema" and fake.requests[0]["seed"] == 1
        assert streamed.stats["prompt_eval_count"] == whole.stats["prompt_eval_count"] > 0
        assert streamed.cached > 0 and streamed.finish == "stop"  # (the same messages: held but the last token)


def test_the_server_s_key_goes_with_every_request_and_a_request_without_it_is_refused():
    with FakeLlamaServer() as fake:
        fake.api_key = "k1"
        refused = Client(fake.url)
        with pytest.raises(TranslationError) as failed:
            refused.complete("x", max_tokens=4)
        assert code_of(failed) == "ollama.http_error" and lh.status_is(failed.value, 401)
        assert refused.health() == "ok"  # (/health is public, as on llama-server)
        fake.authorizations.clear()
        client = Client(fake.url, api_key="k1")
        client.complete("x", max_tokens=4)
        client.complete("x", max_tokens=4, on_piece=lambda _p: None)
        client.chat(bubbles("あ"), max_tokens=64)
        client.props()
        client.health()
        assert fake.authorizations == ["Bearer k1"] * 5 and client.api_key == "k1"


def test_set_url_points_the_client_at_a_server_started_again_with_its_new_key():
    with FakeLlamaServer() as first, FakeLlamaServer() as second:
        first.api_key, second.api_key = "k1", "k2"
        client = Client(first.url, api_key="k1")
        client.complete("x", max_tokens=4)
        client.set_url(first.url, "k1")  # (the same server: nothing changes, the connection is kept)
        client.complete("y", max_tokens=4)
        assert first.connections == 1
        client.set_url(second.url + "/", "k2")
        assert client.base == second.url and client.api_key == "k2"
        assert client.complete("z", max_tokens=4).text and second.authorizations == ["Bearer k2"]
        assert len(first.requests) == 2  # (the connection kept to the first one was let go, not used)
        with pytest.raises(TranslationError):
            client.set_url("http://192.0.2.1:8080", "k3")  # (anything but the loopback: refused, as at the start)


def test_a_prompt_that_extends_the_one_before_is_taken_from_the_cache():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        first = client.complete("ABCDEFGH", max_tokens=16)
        assert first.cached == 0 and first.computed == 8
        second = client.complete("ABCDEFGH" + first.text + "IJ", max_tokens=16)
        assert second.cached == len("ABCDEFGH" + first.text) and second.computed == 2
        again = client.complete("ABCDEFGH" + first.text + "IJ" + second.text, max_tokens=16, cancel=threading.Event())
        assert again.computed == 1  # (all of it held: the last token computed again)
        other = client.complete("ZZZ", max_tokens=16)
        assert other.cached == 0


def test_the_cap_and_the_stop_texts_end_an_answer():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        capped = client.complete("x", max_tokens=3)
        assert capped.text == "A l" and capped.finish == "length" and capped.stats["done_reason"] == "length"
        stopped = client.complete("x", max_tokens=64, stop=["line"], cancel=threading.Event())
        assert stopped.text == "A " and stopped.finish == "stop"
        chat = client.chat(bubbles("あ"), max_tokens=5, cancel=threading.Event())
        assert chat.finish == "length" and len(chat.text) == 5


def test_a_schema_the_server_refuses_is_asked_again_as_plain_json_and_from_then_on():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        fake.fail("schema")
        got: list[str] = []
        answer = client.chat(bubbles("あ"), schema=SCHEMA, on_piece=got.append)
        assert json.loads(answer.text)["translations"][0]["text"] == "T:あ" and "".join(got) == answer.text
        assert [r["response_format"]["type"] for r in fake.requests] == ["json_schema", "json_object"]
        assert client.schema_refused
        client.chat(bubbles("い"), schema=SCHEMA)
        assert fake.requests[-1]["response_format"] == {"type": "json_object"}


def test_a_400_for_another_reason_changes_nothing():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        fake.fail("http", status=400, body={"error": {"code": 400, "message": "bad", "type": "x"}})
        fake.fail("http", status=400, body={"error": {"code": 400, "message": "bad", "type": "x"}})
        with pytest.raises(TranslationError) as e:
            client.chat(bubbles("あ"), schema=SCHEMA)
        assert code_of(e) == "ollama.http_error" and e.value.message.params == {
            "status": 400, "path": lh.CHAT_PATH, "detail": "bad"}
        assert not client.schema_refused and len(fake.requests) == 2
        client.chat(bubbles("あ"), schema=SCHEMA)
        assert fake.requests[-1]["response_format"]["type"] == "json_schema"


# ---------------------------------------------------------------------------------------------- what goes wrong
@pytest.mark.parametrize("streamed", [False, True])
def test_no_server_there_is_unreachable(streamed):
    url = f"http://127.0.0.1:{free_port()}"
    with pytest.raises(TranslationError) as e:
        Client(url).complete("x", max_tokens=4, cancel=threading.Event() if streamed else None)
    assert code_of(e) == "ollama.unreachable" and e.value.message.params == {"url": url}


@pytest.mark.parametrize("streamed", [False, True])
def test_a_server_silent_past_the_timeout(streamed):
    with FakeLlamaServer() as fake:
        fake.fail("stall", seconds=5)
        client = Client(fake.url, timeout=0.3)
        began = time.monotonic()
        with pytest.raises(TranslationError) as e:
            client.complete("x", max_tokens=4, cancel=threading.Event() if streamed else None)
        assert code_of(e) == "ollama.timeout" and e.value.message.params == {"seconds": 0.3}
        assert time.monotonic() - began < 3
        assert fake.gone.wait(3)  # (the connection closed: the server stops)


def test_an_error_status_says_what_the_server_says():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        fake.fail("error")
        with pytest.raises(TranslationError) as e:
            client.complete("x", max_tokens=4)
        assert code_of(e) == "ollama.http_error" and e.value.message.params == {
            "status": 500, "path": lh.COMPLETION_PATH, "detail": "something broke"}
        fake.fail("http", status=404, body=b"Not Found")
        with pytest.raises(TranslationError) as e:
            client.complete("x", max_tokens=4, cancel=threading.Event())
        assert e.value.message.params["status"] == 404 and e.value.message.params["detail"] == "Not Found"
        assert client.complete("x", max_tokens=16).text == "A line."  # (the connection kept after an error answer)
        assert fake.connections == 1


def test_an_error_in_an_answer_is_a_reported_error():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        fake.fail("error", after=2)
        with pytest.raises(TranslationError) as e:
            client.complete("x", max_tokens=16, cancel=threading.Event())
        assert code_of(e) == "ollama.reported_error" and e.value.message.params == {
            "path": lh.COMPLETION_PATH, "detail": "something broke"}
        fake.script.append((200, {"error": {"code": 500, "message": "in one piece", "type": "server_error"}}))
        with pytest.raises(TranslationError) as e:
            client.complete("x", max_tokens=16)
        assert code_of(e) == "ollama.reported_error" and e.value.message.params["detail"] == "in one piece"


def test_an_answer_that_is_not_json_is_bad_json():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        fake.script.append((200, b"<html>not json</html>"))
        with pytest.raises(TranslationError) as e:
            client.complete("x", max_tokens=16)
        assert code_of(e) == "ollama.bad_json" and e.value.message.params == {"path": lh.COMPLETION_PATH}
        fake.script.append((200, "[1, 2]"))
        with pytest.raises(TranslationError) as e:
            client.chat(bubbles("あ"))
        assert code_of(e) == "ollama.bad_json" and e.value.message.params == {"path": lh.CHAT_PATH}


@pytest.mark.parametrize("path", [lh.COMPLETION_PATH, lh.CHAT_PATH])
def test_a_stream_that_ends_before_its_last_object_broke_off(path):
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        fake.fail("cut", after=2)
        got: list[str] = []
        ask = client.complete if path == lh.COMPLETION_PATH else client.chat
        with pytest.raises(TranslationError) as e:
            ask("x" if path == lh.COMPLETION_PATH else bubbles("あ"), max_tokens=64, on_piece=got.append)
        assert code_of(e) == "ollama.broke_off" and e.value.message.params == {"path": path}
        assert len(got) == 2
        ask("x" if path == lh.COMPLETION_PATH else bubbles("あ"), max_tokens=64, on_piece=got.append)
        assert fake.connections == 1  # (the body ended as it should: the connection kept)


def test_a_connection_that_ends_in_the_middle_of_an_answer_failed():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        fake.fail("close", after=2)
        with pytest.raises(TranslationError) as e:
            client.complete("x", max_tokens=64, cancel=threading.Event())
        assert code_of(e) == "ollama.connection_failed" and e.value.message.params == {"url": fake.url}
        assert client.complete("x", max_tokens=64).text == "A line."  # (on a new connection)
        assert fake.connections == 2


def test_while_the_model_loads_the_requests_are_told_so_and_health_says_loading():
    with FakeLlamaServer() as fake:
        client = Client(fake.url, model="the model")
        fake.loading_for = 2
        assert [client.health(), client.health(), client.health()] == ["loading", "loading", "ok"]
        fake.loading = True
        for cancel in (None, threading.Event()):
            with pytest.raises(Loading) as e:
                client.complete("x", max_tokens=4, cancel=cancel)
            assert isinstance(e.value, TranslationError)
            assert code_of(e) == "ollama.loading" and e.value.message.params == {"model": "the model"}
        with pytest.raises(Loading):
            client.props()
        assert client.answers()  # (a 503 is an answer: the server is there)
        fake.ready()
        assert client.health() == "ok" and client.props()["default_generation_settings"]["n_ctx"] == 8192
        assert client.complete("x", max_tokens=16).text == "A line."


def test_health_and_answers_when_nothing_answers():
    url = f"http://127.0.0.1:{free_port()}"
    with pytest.raises(TranslationError) as e:
        Client(url).health()
    assert code_of(e) == "ollama.unreachable"
    silent = socket.socket()  # (a listener that never answers)
    silent.bind(("127.0.0.1", 0))
    silent.listen(1)
    try:
        client = Client(f"http://127.0.0.1:{silent.getsockname()[1]}")
        began = time.monotonic()
        assert not client.answers(timeout=0.3)
        assert time.monotonic() - began < 2
        with pytest.raises(TranslationError) as e:
            client.health(timeout=0.3)
        assert code_of(e) == "ollama.timeout"
    finally:
        silent.close()


# ------------------------------------------------------------------------------------------------- cancelling
def test_a_cancel_in_the_middle_of_a_stream_closes_the_connection_and_the_server_stops():
    with FakeLlamaServer() as fake:
        fake.endless, fake.between = True, 0.02
        client = Client(fake.url)
        stop = threading.Event()
        got: list[str] = []

        def on_piece(piece: str) -> None:
            got.append(piece)
            if len(got) == 5:
                stop.set()

        with pytest.raises(Cancelled):
            client.complete("x", max_tokens=8, on_piece=on_piece, cancel=stop)
        assert fake.gone.wait(3)
        sent = fake.pieces_sent
        time.sleep(0.3)
        assert fake.pieces_sent == sent  # (nothing more written: the server's generation stopped)
        assert client.complete("x", max_tokens=16).text == "A line."  # (a new connection for the next request)
        assert fake.connections == 2


def test_a_request_cancelled_before_it_goes_sends_nothing():
    with FakeLlamaServer() as fake:
        stop = threading.Event()
        stop.set()
        with pytest.raises(Cancelled):
            Client(fake.url).chat(bubbles("あ"), cancel=stop)
        assert fake.requests == []


def test_a_cancel_while_nothing_has_come_ends_the_wait():
    with FakeLlamaServer() as fake:
        fake.fail("stall", seconds=5)
        stop = threading.Event()
        threading.Timer(0.2, stop.set).start()
        began = time.monotonic()
        with pytest.raises(Cancelled):
            Client(fake.url).complete("x", max_tokens=8, cancel=stop)
        assert time.monotonic() - began < 2
        assert fake.gone.wait(3)


# ------------------------------------------------------------------------------------------------ the connection
def test_one_connection_carries_a_threads_requests_and_each_thread_has_its_own():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        for k in range(3):
            client.complete(f"行{k}", max_tokens=16)
            client.complete(f"行{k}", max_tokens=16, cancel=threading.Event())  # (read to its end: kept)
            client.chat(bubbles("あ"), schema=SCHEMA, on_piece=lambda _p: None)
        assert fake.connections == 1
        done: list[str] = []

        def ask() -> None:
            for _ in range(3):
                done.append(client.complete("x", max_tokens=16).text)

        threads = [threading.Thread(target=ask) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert len(done) == 9 and fake.connections == 4


def test_a_connection_the_server_closed_is_opened_again_without_a_word():
    with FakeLlamaServer() as fake:
        fake.close_after = True  # (each connection closed after its answer, the client not told: an idle close)
        client = Client(fake.url)
        for k in range(4):
            assert client.complete(f"行{k}", max_tokens=16, cancel=threading.Event() if k % 2 else None).text
        assert len(fake.requests) == 4 and fake.connections == 4  # (each asked once: nothing sent twice)


@pytest.mark.parametrize("streamed", [False, True])
def test_a_server_started_again_on_its_port_is_reached_again(streamed):
    fake = FakeLlamaServer().start()
    client = Client(fake.url)
    try:
        assert client.complete("一", max_tokens=16).text == "A line."
    finally:
        fake.close()  # (its connections end with it, the kept one too)
    with FakeLlamaServer(port=fake.port) as back:
        assert client.complete("二", max_tokens=16, cancel=threading.Event() if streamed else None).text == "A line."
        assert len(back.requests) == 1 and back.connections == 1


def test_a_request_that_finds_no_server_is_sent_again_after_revive():
    port = free_port()
    client = Client(f"http://127.0.0.1:{port}")
    started: list[FakeLlamaServer] = []

    def revive(cancel) -> bool:
        started.append(FakeLlamaServer(port=port).start())
        return True

    client.revive = revive
    try:
        assert client.complete("一", max_tokens=16).text == "A line."
        assert client.complete("二", max_tokens=16, cancel=threading.Event()).text == "A line."
    finally:
        for fake in started:
            fake.close()
    assert len(started) == 1


def test_the_hooks_of_the_process_side_are_called_and_a_failing_one_changes_nothing():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        seen: list[tuple] = []
        client.before_request = lambda path: seen.append(("before", path))
        client.answer_began = lambda url, path: seen.append(("began", url, path))
        client.complete("x", max_tokens=4)
        client.chat(bubbles("あ"), cancel=threading.Event())
        assert seen == [("before", lh.COMPLETION_PATH), ("began", fake.url, lh.COMPLETION_PATH),
                        ("before", lh.CHAT_PATH), ("began", fake.url, lh.CHAT_PATH)]

        def broken(*_args):
            raise RuntimeError("hook")

        client.before_request = client.answer_began = broken
        assert client.complete("x", max_tokens=16, cancel=threading.Event()).text == "A line."


# -------------------------------------------------------------------------------------------------- the warming
def test_a_warming_step_computes_the_prompt_into_the_cache():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        step = client.warm("ABCDEFGH", stop=STOPS)
        sent = fake.requests[-1]
        assert sent["n_predict"] == lh.WARM_PREDICT == 1 and sent["stream"] is False and sent["cache_prompt"] is True
        assert step.computed == 8 and step.stats["prompt_eval_count"] == 8 and len(step.text) <= 1
        assert step.stats["prompt_eval_duration"] == int(8 * 0.25 * 1e6)
        page = client.complete("ABCDEFGH" + step.text + "IJ", max_tokens=16)
        assert page.cached == 8 + len(step.text)  # (the page's request extends what the warming left)
        zero = client.warm("KLMN", n_predict=0)
        assert fake.requests[-1]["n_predict"] == 0 and zero.text == "" and zero.stats["eval_count"] == 0


def test_a_warming_step_is_never_sent_again():
    port = free_port()
    client = Client(f"http://127.0.0.1:{port}")
    revived: list[bool] = []
    client.revive = lambda cancel: revived.append(True) or True
    with pytest.raises(TranslationError) as e:
        client.warm("x")
    assert code_of(e) == "ollama.unreachable" and revived == []


# ------------------------------------------------------------------------------------- an answer that does not come
def test_no_first_event_within_its_bound_is_no_answer():
    with FakeLlamaServer() as fake:
        fake.fail("stall", seconds=5)
        client = Client(fake.url)
        began = time.monotonic()
        with pytest.raises(NoAnswer) as e:
            client.complete("x", max_tokens=8, cancel=threading.Event(), first=0.3, between=30)
        assert not e.value.began and not e.value.load and e.value.waited >= 0.3
        assert code_of(e) == "ollama.not_answering" and isinstance(e.value, TranslationError)
        assert time.monotonic() - began < 2
        assert fake.gone.wait(3)


def test_headers_alone_are_not_the_answer_beginning():
    with FakeLlamaServer() as fake:
        fake.fail("stall", seconds=5, after=0)  # (the headers at once, then nothing: an older server's way)
        client = Client(fake.url)
        with pytest.raises(NoAnswer) as e:
            client.complete("x", max_tokens=8, cancel=threading.Event(), first=0.3, between=30)
        assert not e.value.began


def test_a_stream_silent_once_it_began_is_no_answer():
    with FakeLlamaServer() as fake:
        fake.fail("stall", seconds=5, after=2)
        client = Client(fake.url)
        got: list[str] = []
        with pytest.raises(NoAnswer) as e:
            client.complete("x", max_tokens=64, on_piece=got.append, first=30, between=0.3)
        assert e.value.began and len(got) == 2
        assert fake.gone.wait(3)


def test_the_wait_for_a_first_event_is_counted_over_the_requests_in_a_row():
    with FakeLlamaServer() as fake:
        client = Client(fake.url)
        fake.fail("stall", seconds=5)
        stop = threading.Event()
        threading.Timer(0.6, stop.set).start()
        with pytest.raises(Cancelled):  # (a reader who turned: cancelled before its own bound)
            client.complete("x", max_tokens=8, cancel=stop, first=10)
        assert client.waits.waited() >= 0.5
        fake.fail("stall", seconds=5)
        began = time.monotonic()
        with pytest.raises(NoAnswer):
            client.complete("x", max_tokens=8, cancel=threading.Event(), first=0.8)
        assert time.monotonic() - began < 0.6  # (the 0.6 s waited before counted)
        client.waits.clear()
        assert client.waits.waited() == 0.0
        assert client.complete("x", max_tokens=16, cancel=threading.Event(), first=0.8).text == "A line."


def test_a_server_silent_to_the_look_at_it_is_no_answer(monkeypatch):
    monkeypatch.setattr(lh, "ALIVE_EVERY_S", 0.1)
    with FakeLlamaServer() as fake:
        fake.fail("stall", seconds=5)
        client = Client(fake.url)
        looks: list[bool] = []

        def alive() -> bool:
            looks.append(False)
            return False

        with pytest.raises(NoAnswer) as e:
            client.complete("x", max_tokens=8, cancel=threading.Event(), alive=alive)
        assert e.value.ps_silent and e.value.load and len(looks) == lh.ALIVE_MISSES
        fake.fail("stall", seconds=0.5)
        assert client.complete("x", max_tokens=16, cancel=threading.Event(), alive=client.answers).text == "A line."


def test_a_slow_answer_is_told_once():
    with FakeLlamaServer() as fake:
        fake.fail("stall", seconds=0.6)
        client = Client(fake.url, slow_after=0.2)
        told: list[float] = []
        answer = client.complete("x", max_tokens=16, on_slow=told.append)
        assert answer.text == "A line." and len(told) == 1 and told[0] >= 0.2
        assert isinstance(answer, Answer)
