from __future__ import annotations

import json
import math

import pytest

from fake_llama_server import CHAT, PIECE, FakeLlamaServer, free_port
from taslation import netguard
from taslation.translate import TranslationError
from taslation.translate.chat import ChatTranslator, ItemStream, parse_translations
from taslation.translate.models import SAMPLING


@pytest.fixture
def fake():
    """A fake llama-server on a loopback port of its own, the network guard on with that port alone."""
    with FakeLlamaServer() as server:
        netguard.install(allowed_ports={server.port}, audit_hook=False)
        try:
            yield server
        finally:
            netguard.uninstall()


def test_translate_page_through_the_fake_server(fake):
    tr = ChatTranslator(fake.url, model="qwen3.5:4b")
    assert tr.ping()
    assert tr.version() == ""  # (not known without running the program for it)
    assert tr.has_model() and tr.has_model("qwen3.5:4b") and not tr.has_model("llama")
    out = tr.translate_page(["こんにちは", "急いで"], context=[("前の文", "previous line")])
    assert out == ["T:こんにちは", "T:急いで"]
    assert fake.paths[-1] == CHAT
    req = fake.requests[-1]
    assert req["stream"] is False and req["response_format"]["type"] == "json_schema"
    assert isinstance(req["response_format"]["json_schema"]["schema"], dict)
    assert req["chat_template_kwargs"] == {"enable_thinking": False}  # thinking models answer directly
    assert req["max_tokens"] == 512  # output capped so a runaway cannot outlast the timeout
    assert {k: req[k] for k in SAMPLING["qwen3.5:4b"]} == SAMPLING["qwen3.5:4b"]  # the model's sampling, every key
    assert req["temperature"] == 0.2 and req["cache_prompt"] is True
    assert "seed" not in req  # (none given: every answer a fresh draw)
    # a request names no model, no context and no keep-alive: the server is one model, its launch fixed at its start
    assert not {"model", "keep_alive", "options", "think", "format"} & set(req)
    assert "previous line" in req["messages"][-1]["content"]
    assert "English" in req["messages"][0]["content"]


def test_a_seed_given_goes_with_every_request(fake):
    tr = ChatTranslator(fake.url, seed=7)
    tr.translate_page(["急いで"])
    assert fake.requests[-1]["seed"] == 7


def test_schema_rejected_falls_back_to_json_mode(fake):
    fake.fail("schema")
    tr = ChatTranslator(fake.url)
    assert tr.translate_page(["本当に"]) == ["T:本当に"]
    assert [r["response_format"]["type"] for r in fake.requests] == ["json_schema", "json_object"]
    assert tr.translate_page(["急いで"]) == ["T:急いで"]
    assert fake.requests[-1]["response_format"] == {"type": "json_object"}  # remembered: no second 400 round trip
    assert len(fake.requests) == 3
    assert all(r["chat_template_kwargs"] == {"enable_thinking": False} for r in fake.requests)


def test_truncated_response_is_a_translation_error(fake):
    tr = ChatTranslator(fake.url, timeout=5)
    fake.fail("close")  # the connection drops before any answer (a new one: not taken for an idle close)
    with pytest.raises(TranslationError) as dropped:
        tr.translate_page(["こんにちは"])
    assert dropped.value.message.code == "ollama.connection_failed"
    fake.script.append((200, b'{"choices": [{"finish_reason": "stop", "message": {"content": "{\\"transl'))
    with pytest.raises(TranslationError) as cut:  # an answer cut short
        tr.translate_page(["こんにちは"])
    assert cut.value.message.code == "ollama.bad_json"


def test_non_loopback_url_is_refused():
    with pytest.raises(TranslationError):
        ChatTranslator("http://192.168.1.10:8080")
    with pytest.raises(TranslationError):
        ChatTranslator("http://translator.example.com")


def test_unallowed_port_is_blocked_by_guard():
    port = free_port()
    netguard.install(allowed_ports={9}, audit_hook=False)  # (another port)
    try:
        tr = ChatTranslator(f"http://127.0.0.1:{port}")
        with pytest.raises(netguard.NetworkBlocked):
            tr.translate_page(["x"])
    finally:
        netguard.uninstall()


def test_unreachable_server_gives_translation_error():
    port = free_port()
    netguard.install(allowed_ports={port}, audit_hook=False)
    try:
        tr = ChatTranslator(f"http://127.0.0.1:{port}", timeout=2)
        assert not tr.ping()
        with pytest.raises(TranslationError) as e:
            tr.translate_page(["x"])
        # (refused; or, as Windows tries a refused connection again for about two seconds, out of time first)
        assert e.value.message.code in ("ollama.unreachable", "ollama.timeout")
    finally:
        netguard.uninstall()


@pytest.mark.parametrize(
    "content",
    [
        '{"translations": [{"id": 1, "text": "Hello"}, {"id": 2, "text": "Bye"}]}',
        '```json\n{"translations": [{"id": 1, "text": "Hello"}, {"id": 2, "text": "Bye"}]}\n```',
        '<think>hmm</think>{"translations": [{"id": 2, "text": "Bye"}, {"id": 1, "text": "Hello"}]}',
        'Sure! {"translations": [{"id": 1, "text": "Hello"}, {"id": 2, "text": "Bye"}]} done',
        '["Hello", "Bye"]',
        '1. Hello\n2. Bye',
        '{"1": "Hello", "2": "Bye"}',
    ],
)
def test_parse_translations_variants(content):
    assert parse_translations(content, 2) == ["Hello", "Bye"]


def test_truncated_reply_is_salvaged_up_to_the_cut():
    cut = ('{"translations": [{"id": 1, "text": "Hello"}, {"id": 2, "text": "She said \\"go\\""}, '
           '{"id": 3, "text": "No way, no way, no w')
    assert parse_translations(cut, 3) == ["Hello", 'She said "go"', ""]


def test_parse_translations_missing_ids():
    assert parse_translations('{"translations": [{"id": 2, "text": "Bye"}]}', 3) == ["", "Bye", ""]
    assert parse_translations("garbage", 2) == ["", ""]


def test_room_hint_through_the_fake_server(fake):
    tr = ChatTranslator(fake.url)
    tr.translate_page(["急いで"], meta=[{"room": 12}])
    assert '"room": 12' in fake.requests[-1]["messages"][-1]["content"]
    assert "room" in fake.requests[-1]["messages"][0]["content"]
    assert not any(hasattr(tr, gone) for gone in ("shorten", "review", "revise", "alternatives", "extract_notes"))


def test_translate_page_hands_over_each_bubble_while_the_model_is_still_writing(fake):
    texts = ["こんにちは", "急いで", "本当に"]
    content = json.dumps({"translations": [{"id": i + 1, "text": "T:" + t} for i, t in enumerate(texts)]},
                         ensure_ascii=False)
    first = content.find("}") + 1  # the end of the first bubble's object
    after = (first - 1) // PIECE + 1  # the pieces that carry it
    fake.fail("stall", seconds=1.0, after=after)  # the server silent after them, the rest of the answer still to come
    tr = ChatTranslator(fake.url)
    items: list[tuple[int, str]] = []
    sent_then: list[int] = []

    def on_item(index, text):
        items.append((index, text))
        sent_then.append(fake.pieces_sent)

    out = tr.translate_page(texts, on_item=on_item)
    assert out == ["T:こんにちは", "T:急いで", "T:本当に"]
    assert items == [(0, "T:こんにちは"), (1, "T:急いで"), (2, "T:本当に")]
    # the first bubble came while the rest was to come (the fake counts a piece just after it went out)
    assert sent_then[0] <= after < math.ceil(len(content) / PIECE)
    req = fake.requests[-1]
    assert len(fake.requests) == 1 and req["stream"] is True  # one request, as before
    assert req["response_format"]["type"] == "json_schema" and req["chat_template_kwargs"] == {"enable_thinking": False}
    assert req["stream_options"] == {"include_usage": True}  # (the last chunk carries the counts)
    assert tr.last_stats["eval_count"] == len(content) and tr.last_stats["done_reason"] == "stop"
    tr.translate_page(["こんにちは"])  # without on_item: in one piece, as before
    assert fake.requests[-1]["stream"] is False


def test_a_streamed_answer_that_is_no_list_of_objects_is_read_at_the_end(fake):
    fake.script.append("1. Hello\n2. Bye")
    tr = ChatTranslator(fake.url)
    items: list[tuple[int, str]] = []
    assert tr.translate_page(["こんにちは", "さよなら"], on_item=lambda i, t: items.append((i, t))) == ["Hello", "Bye"]
    assert items == []  # no early looks; the whole answer applied at the end, as before


def test_a_stream_that_breaks_off_or_fails_is_a_translation_error(fake):
    tr = ChatTranslator(fake.url, timeout=5)
    fake.fail("cut", after=2)
    with pytest.raises(TranslationError, match="could not use") as cut:
        tr.translate_page(["こんにちは", "急いで"], on_item=lambda i, t: None)
    assert cut.value.message.code == "ollama.broke_off"
    fake.fail("error", after=2)
    with pytest.raises(TranslationError, match="could not use") as failed:
        tr.translate_page(["こんにちは", "急いで"], on_item=lambda i, t: None)
    assert failed.value.message.code == "ollama.reported_error"


def test_streaming_keeps_the_fallback_for_a_refused_schema(fake):
    fake.fail("schema")
    tr = ChatTranslator(fake.url)
    items: list[tuple[int, str]] = []
    assert tr.translate_page(["急いで"], on_item=lambda i, t: items.append((i, t))) == ["T:急いで"]
    assert items == [(0, "T:急いで")] and all(r["stream"] for r in fake.requests)
    assert [r["response_format"]["type"] for r in fake.requests] == ["json_schema", "json_object"]


def _fed(text: str, step: int = 1) -> list[tuple[int, dict, int]]:
    """What ItemStream hands over when *text* comes in pieces of *step* characters: (position, object, characters
    fed when it came)."""
    got: list[tuple[int, dict, int]] = []
    fed = [0]
    stream = ItemStream(lambda obj, pos: got.append((pos, obj, fed[0])))
    for i in range(0, len(text), step):
        fed[0] = min(len(text), i + step)
        stream.feed(text[i:i + step])
    return got


def test_item_stream_hands_over_each_object_the_moment_it_closes():
    text = '{"translations": [{"id": 1, "text": "Hello"}, {"id": 2, "text": "Bye", "note": "a pun"}]}'
    got = _fed(text)
    assert [(pos, obj) for pos, obj, _n in got] == [(0, {"id": 1, "text": "Hello"}),
                                                   (1, {"id": 2, "text": "Bye", "note": "a pun"})]
    assert got[0][2] == text.index("}") + 1  # at its closing brace, not later
    assert got[1][2] == text.index("}]") + 1
    assert [obj for _p, obj, _n in _fed(text, 7)] == [obj for _p, obj, _n in got]  # however the pieces fall


def test_item_stream_follows_strings_escapes_and_nesting():
    text = ('{"translations": [{"id": 1, "text": "a {b} [c] \\"d\\" \\\\", "flags": ["x", {"y": 1}]}, '
            '{"id": 2, "text": "}]\\u3042"}]}')
    objs = [obj for _p, obj, _n in _fed(text)]
    assert objs == [{"id": 1, "text": 'a {b} [c] "d" \\', "flags": ["x", {"y": 1}]}, {"id": 2, "text": "}]あ"}]


def test_item_stream_gives_only_what_is_complete_and_never_a_wrong_object():
    cut = '{"translations": [{"id": 1, "text": "Hello"}, {"id": 2, "text": "No way, no w'
    assert [obj["id"] for _p, obj, _n in _fed(cut)] == [1]  # a truncated answer: the bubbles before the cut
    think = '<think>maybe [{"id": 9, "text": "no"}]</think>```json\n{"translations": [{"id": 1, "text": "Hi"}]}\n```'
    assert [obj for _p, obj, _n in _fed(think)] == [{"id": 1, "text": "Hi"}]  # the reasoning is skipped
    after = '{"translations": [{"id": 1, "text": "Hi"}]} and again {"translations": [{"id": 2, "text": "Ho"}]}'
    assert [obj["id"] for _p, obj, _n in _fed(after)] == [1]  # what follows the JSON is ignored
    # brackets that do not match
    assert _fed('{"translations": [{"id": 1, "text": "a"]}, {"id": 2, "text": "b"}]}') == []
    assert _fed('["Hello", "Bye"]') == [] and _fed('{"1": "Hello", "2": "Bye"}') == [] and _fed("1. Hello") == []
    assert [pos for pos, _o, _n in _fed('[{"text": "a"}, {"text": "b"}]')] == [0, 1]  # no ids: their places


def test_output_budget_scales_with_input():
    assert ChatTranslator.output_budget(["x"]) == 512
    assert ChatTranslator.output_budget(["あ" * 15] * 60) == 12 * 60 + 2 * 900
