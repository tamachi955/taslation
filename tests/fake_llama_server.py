"""A fake llama-server (llama.cpp's HTTP server) on a free loopback port, for the tests of
`taslation.translate.llama_http` and of everything built on it later: the successor of tests/fake_ollama.py.

    with FakeLlamaServer() as fake:               # 127.0.0.1 on a port the system gives: fake.url, fake.port
        client = Client(fake.url)
        fake.script.append("Hello.")              # the next answer's text
        fake.fail("cut", after=2)                 # the next request goes wrong once
        ...

What it answers (one token is one character here):

* GET /health: 200 {"status": "ok"}, or 503 {"error": {"code": 503, "message": "Loading model", "type":
  "unavailable_error"}} while it loads - ``fake.loading = True`` until ``fake.ready()``, or ``fake.loading_for = N``:
  the next N /health calls -; while it loads, every other request gets that 503 too, as llama-server's do.
  GET /props: ``fake.props``. Anything else: 404 with an error object.
* POST /completion and POST /v1/chat/completions, in one piece or streamed (``"stream": true``: Server-Sent Events,
  HTTP/1.1 chunked, one ``data: {json}`` event per piece of `PIECE` characters, then the last object with the counts;
  the chat's first chunk gives the role alone, its last two the ``finish_reason`` and the ``usage`` with the timings,
  then ``data: [DONE]``). The answer's text: the next item of ``fake.script`` (one per request), else
  ``fake.answer(path, body)`` when that is set and does not return None, else the default - for a /completion of a
  PFML3 prompt "T:" and the prompt's last input, for a chat whose last message ends with a JSON line of bubbles
  {"translations": [{"id", "text": "T:" + the bubble's "ja"}]}, else "A line." (``{"translations": []}`` for a chat).
  A script item or an answer may be an (HTTP status, body) pair instead - a dict or a list sent as JSON, bytes or a
  string as they are -: that answer and nothing else. ``n_predict`` / ``max_tokens`` and ``stop`` cut the text as
  the server does (stop_type "limit" / finish_reason "length"; a stop text: stop_type "word").
* Every last object carries ``timings`` (cache_n, prompt_n, prompt_ms, prompt_per_token_ms, prompt_per_second,
  predicted_n, predicted_ms, predicted_per_token_ms, predicted_per_second: `PROMPT_MS` and `PREDICTED_MS` a token)
  and ``tokens_evaluated``, ``tokens_predicted``, ``tokens_cached`` (a /completion) or ``usage`` (a chat). The server
  holds the last prompt and its answer (``fake.held``) as its cache: a prompt that extends what it holds has
  ``cache_n`` what it shares, one token at least computed, as llama-server computes the last one again.
* ``fake.fail(kind, ...)``: the next request (POST) goes wrong once - "schema" (the next chat asking for a
  ``json_schema``: HTTP 400), "error" (in one piece: HTTP 500 with an error object; streamed: a ``data: {"error":
  ...}`` event after *after* pieces), "cut" (a stream that ends cleanly before its last object, after *after*
  pieces), "close" (the connection closed after *after* pieces, no end; *after* None: before the headers), "stall"
  (silent *seconds*: before the headers when *after* is None, else after *after* pieces; the headers first, then
  silent, with *after* 0), "http" (*status*, *body*).
* Knobs that stay: ``before_first`` (seconds before every POST's headers), ``between`` (seconds between pieces),
  ``endless`` (pieces of "x" until the client goes), ``close_after`` (each connection closed after its answer,
  unsaid, as an idle close).
* ``api_key``: when set, every request but ``/health`` without ``Authorization: Bearer <key>`` is answered HTTP 401
  with llama-server's error object ("Invalid API Key", an "authentication_error"), as a server started with
  ``--api-key`` (its ``LLAMA_API_KEY``) answers it; /health stays public, as there.
* What it saw: ``requests`` (the POST bodies, in order), ``paths`` (every request's path), ``authorizations`` (every
  request's Authorization header, "" for none), ``connections`` (opened to it), ``pieces_sent``, ``gone`` (set when
  a client went away in the middle of an answer).
* ``FakeLlamaServer(port=p)``: one on that port (a server started again); ``close()`` (and the end of the ``with``)
  ends its connections too, kept ones included, as a process that ends does. ``free_port()``: a loopback port nothing
  listens on.
"""
from __future__ import annotations

import json
import select
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable

COMPLETION = "/completion"
CHAT = "/v1/chat/completions"
PIECE = 3  # characters (tokens) a streamed event carries
PROMPT_MS = 0.25  # milliseconds a prompt token takes (timings)
PREDICTED_MS = 10.0  # ... and an answer's token
LOADING = {"error": {"code": 503, "message": "Loading model", "type": "unavailable_error"}}
_TAG, _MSG = "<|plamo:tag|>", "<|plamo:msg|>"
_KINDS = ("schema", "error", "cut", "close", "stall", "http")


class FakeLlamaServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int = 0) -> None:
        # (started again on a port it had: its old connections may linger. On POSIX a port is taken again only where
        # every socket left on it allowed that too - the connections the first server ended wait out TIME_WAIT -, so
        # there each server allows it from its start; on Windows only the second, as before)
        self.allow_reuse_address = bool(port) or sys.platform != "win32"
        super().__init__(("127.0.0.1", port), _Handler)
        self.port = self.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.loading = False  # every request answered 503 until ready()
        self.loading_for = 0  # ... or for the next N /health calls
        self.script: list[Any] = []  # the next answers: a text, or an (HTTP status, body) pair
        self.answer: Callable[[str, dict[str, Any]], Any] | None = None  # (path, body) -> text, (status, body), None
        self.before_first = 0.0
        self.between = 0.0
        self.endless = False
        self.close_after = False
        self.props: dict[str, Any] = {"model_path": "models/fake.gguf", "total_slots": 1, "build_info": "fake",
                                      "default_generation_settings": {"n_ctx": 8192}}
        self.held = ""  # the server's cache: the last prompt and its answer
        self.api_key: str | None = None  # every request but /health wants "Authorization: Bearer <it>" (else 401)
        self.requests: list[dict[str, Any]] = []
        self.paths: list[str] = []
        self.authorizations: list[str] = []
        self.connections = 0
        self.pieces_sent = 0
        self.gone = threading.Event()
        self._failures: list[dict[str, Any]] = []
        self._socks: list[socket.socket] = []
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=lambda: self.serve_forever(poll_interval=0.05), daemon=True)

    def __enter__(self) -> "FakeLlamaServer":
        self._thread.start()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def start(self) -> "FakeLlamaServer":
        return self.__enter__()

    def close(self) -> None:
        """Stopped, its port let go and every connection to it ended (a kept one too, as when the process ends)."""
        if self._thread.is_alive():
            self.shutdown()
        self.server_close()
        with self._lock:
            socks, self._socks = list(self._socks), []
        for sock in socks:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass

    def ready(self) -> None:
        """The model loaded: every request is answered from now on."""
        self.loading, self.loading_for = False, 0

    @property
    def is_loading(self) -> bool:
        return self.loading or self.loading_for > 0

    def fail(self, kind: str, *, seconds: float = 0.0, after: int | None = -1, status: int = 500,
             body: Any = None) -> None:
        """The next request (POST) goes wrong once, as *kind* says (the module's docstring). *after*: the pieces sent
        before it (default: none for "stall" - before the headers - and "close", one for "error" and "cut")."""
        if kind not in _KINDS:
            raise ValueError(f"no such failure: {kind!r}")
        if after == -1:
            after = None if kind in ("stall", "close") else 1
        self._failures.append({"kind": kind, "seconds": float(seconds), "after": after, "status": int(status),
                               "body": body})

    def handle_error(self, request: Any, client_address: Any) -> None:  # (a client gone, a socket ended: silence)
        pass

    # --- what it answers ----------------------------------------------------------------------------------------
    def _health_loading(self) -> bool:
        with self._lock:
            if self.loading:
                return True
            if self.loading_for > 0:
                self.loading_for -= 1
                return True
            return False

    def _failure_for(self, path: str, body: dict[str, Any]) -> dict[str, Any] | None:
        asks_schema = (path == CHAT and isinstance(body.get("response_format"), dict)
                       and body["response_format"].get("type") == "json_schema")
        with self._lock:
            for k, failure in enumerate(self._failures):
                if failure["kind"] != "schema" or asks_schema:
                    return self._failures.pop(k)
        return None

    def _text(self, path: str, body: dict[str, Any]) -> Any:
        with self._lock:
            if self.script:
                return self.script.pop(0)
        if self.answer is not None:
            got = self.answer(path, body)
            if got is not None:
                return got
        if path == CHAT:
            return _translations(body.get("messages") or [])
        return _pfml_answer(str(body.get("prompt", "")))

    def _account(self, path: str, body: dict[str, Any], text: str) -> dict[str, Any]:
        """The answer *text* cut as the request asks, and its counts, the cache taken into account."""
        chat = path == CHAT
        prompt = _rendered(body.get("messages") or []) if chat else str(body.get("prompt", ""))
        stop_type, word = "eos", ""
        for stop in body.get("stop") or []:
            at = text.find(str(stop)) if stop else -1
            if at >= 0:
                text, stop_type, word = text[:at], "word", str(stop)
        limit = body.get("max_tokens", -1) if chat else body.get("n_predict", -1)
        if limit is not None and int(limit) >= 0 and len(text) > int(limit):
            text, stop_type, word = text[:int(limit)], "limit", ""
        with self._lock:
            shared = _common(prompt, self.held)
            self.held = prompt + text
        cache_n = min(shared, max(0, len(prompt) - 1))
        prompt_n, predicted_n = len(prompt) - cache_n, len(text)
        timings = {"cache_n": cache_n, "prompt_n": prompt_n, "prompt_ms": prompt_n * PROMPT_MS,
                   "prompt_per_token_ms": PROMPT_MS, "prompt_per_second": 1000.0 / PROMPT_MS,
                   "predicted_n": predicted_n, "predicted_ms": predicted_n * PREDICTED_MS,
                   "predicted_per_token_ms": PREDICTED_MS, "predicted_per_second": 1000.0 / PREDICTED_MS}
        return {"text": text, "stop_type": stop_type, "word": word, "timings": timings, "prompt_tokens": len(prompt),
                "predicted_n": predicted_n, "cache_n": cache_n}


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # connections kept, as llama-server's HTTP library keeps them
    server: FakeLlamaServer

    def log_message(self, *args: Any) -> None:  # silence
        pass

    def setup(self) -> None:
        super().setup()
        with self.server._lock:
            self.server.connections += 1
            self.server._socks.append(self.connection)

    def _send(self, status: int, obj: Any) -> None:
        body = obj if isinstance(obj, bytes) else obj.encode("utf-8") if isinstance(obj, str) else json.dumps(
            obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        if self.server.close_after:
            self.close_connection = True  # (no "Connection: close": the client finds out at its next request)

    def _refused(self, path: str) -> bool:
        """The request's Authorization header noted; answered 401 (True) when the server wants a key it lacks."""
        server = self.server
        given = self.headers.get("Authorization", "") or ""
        server.authorizations.append(given)
        if server.api_key is None or path == "/health" or given == f"Bearer {server.api_key}":
            return False
        self._send(401, {"error": {"code": 401, "message": "Invalid API Key", "type": "authentication_error"}})
        return True

    def do_GET(self) -> None:
        server = self.server
        path = self.path.split("?", 1)[0]
        server.paths.append(path)
        if self._refused(path):
            return
        if path == "/health":
            self._send(503, LOADING) if server._health_loading() else self._send(200, {"status": "ok"})
        elif server.is_loading:
            self._send(503, LOADING)
        elif path == "/props":
            self._send(200, server.props)
        else:
            self._send(404, {"error": {"code": 404, "message": "File Not Found", "type": "not_found_error"}})

    def do_POST(self) -> None:
        server = self.server
        path = self.path.split("?", 1)[0]
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        server.paths.append(path)
        if self._refused(path):
            return
        try:
            body = json.loads(raw.decode("utf-8"))
        except ValueError:
            self._send(400, {"error": {"code": 400, "message": "Failed to parse the request", "type":
                                       "invalid_request_error"}})
            return
        server.requests.append(body)
        if server.is_loading:
            self._send(503, LOADING)
            return
        if path not in (COMPLETION, CHAT):
            self._send(404, {"error": {"code": 404, "message": "File Not Found", "type": "not_found_error"}})
            return
        failure = server._failure_for(path, body)
        kind = failure["kind"] if failure else ""
        if server.before_first and not self._wait(server.before_first):
            return
        if kind == "stall" and failure["after"] is None:
            if not self._wait(failure["seconds"]):
                return
            failure = None
        if kind == "close" and failure["after"] is None:
            self._end_now()
            return
        if kind == "http":
            self._send(failure["status"], failure["body"] if failure["body"] is not None else {})
            return
        if kind == "schema":
            self._send(400, {"error": {"code": 400, "message": "JSON schema conversion failed", "type":
                                       "invalid_request_error"}})
            return
        stream = bool(body.get("stream"))
        if kind == "error" and not stream:
            self._send(500, {"error": {"code": 500, "message": "something broke", "type": "server_error"}})
            return
        text = server._text(path, body)
        if isinstance(text, tuple):
            self._send(*text)
            return
        reply = server._account(path, body, str(text))
        if not stream:
            self._send(200, _chat_whole(reply) if path == CHAT else _completion_whole(reply))
            return
        self._stream(path, reply, failure)

    def _end_now(self) -> None:
        """The connection ended at once, as by a server that ended."""
        self.close_connection = True
        try:
            self.connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def _wait(self, seconds: float) -> bool:
        """Wait *seconds*, watching whether the client goes away (then False, and ``gone`` set)."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            readable, _, _ = select.select([self.connection], [], [], 0.02)
            if readable:
                try:
                    if self.connection.recv(1, socket.MSG_PEEK) == b"":
                        self.server.gone.set()
                        return False
                except OSError:
                    self.server.gone.set()
                    return False
                time.sleep(0.02)  # (data, not an end: a request sent ahead - wait on)
        return True

    def _stream(self, path: str, reply: dict[str, Any], failure: dict[str, Any] | None) -> None:
        server = self.server
        chat = path == CHAT
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()

        def chunk(data: bytes) -> None:
            self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
            self.wfile.flush()

        def event(obj: Any) -> None:
            chunk(b"data: " + (obj if isinstance(obj, bytes) else json.dumps(obj).encode("utf-8")) + b"\n\n")

        def end() -> None:
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()

        try:
            self.wfile.flush()
            if chat:
                event(_chat_chunk({"role": "assistant", "content": None}, None))
            text = reply["text"]
            pieces = [text[i:i + PIECE] for i in range(0, len(text), PIECE)]
            i = 0
            while True:
                if failure is not None and failure["after"] == i:
                    kind, seconds, failure = failure["kind"], failure["seconds"], None
                    if kind == "stall":
                        if not self._wait(seconds):
                            return
                    elif kind == "error":
                        event({"error": {"code": 500, "message": "something broke", "type": "server_error"}})
                        end()
                        return
                    elif kind == "cut":
                        end()
                        return
                    elif kind == "close":
                        self._end_now()
                        return
                if not (i < len(pieces) or server.endless):
                    break
                piece = pieces[i] if i < len(pieces) else "x"
                event(_chat_chunk({"content": piece}, None) if chat else {"content": piece, "stop": False})
                with server._lock:
                    server.pieces_sent += 1
                i += 1
                if server.between and not self._wait(server.between):
                    return
            if chat:
                event(_chat_chunk({}, "length" if reply["stop_type"] == "limit" else "stop"))
                last = _chat_chunk(None, None)
                last.update({"choices": [], "usage": _usage(reply), "timings": reply["timings"]})
                event(last)
                event(b"[DONE]")
            else:
                event({**_completion_whole(reply), "content": ""})
            end()
        except OSError:  # the client went away while it was written to
            server.gone.set()
            self.close_connection = True
            return
        if server.close_after:
            self.close_connection = True


def _completion_whole(reply: dict[str, Any]) -> dict[str, Any]:
    return {"index": 0, "content": reply["text"], "tokens": [], "id_slot": 0, "stop": True, "model": "fake",
            "tokens_predicted": reply["predicted_n"], "tokens_evaluated": reply["prompt_tokens"],
            "has_new_line": "\n" in reply["text"], "truncated": False, "stop_type": reply["stop_type"],
            "stopping_word": reply["word"], "tokens_cached": reply["cache_n"], "timings": reply["timings"]}


def _usage(reply: dict[str, Any]) -> dict[str, int]:
    return {"completion_tokens": reply["predicted_n"], "prompt_tokens": reply["prompt_tokens"],
            "total_tokens": reply["predicted_n"] + reply["prompt_tokens"]}


def _chat_whole(reply: dict[str, Any]) -> dict[str, Any]:
    return {"choices": [{"finish_reason": "length" if reply["stop_type"] == "limit" else "stop", "index": 0,
                         "message": {"role": "assistant", "content": reply["text"]}}],
            "created": int(time.time()), "model": "fake", "system_fingerprint": "fake", "object": "chat.completion",
            "usage": _usage(reply), "id": "chatcmpl-fake", "timings": reply["timings"]}


def _chat_chunk(delta: dict[str, Any] | None, finish: str | None) -> dict[str, Any]:
    return {"choices": [{"finish_reason": finish, "index": 0, "delta": delta if delta is not None else {}}],
            "created": int(time.time()), "id": "chatcmpl-fake", "model": "fake", "system_fingerprint": "fake",
            "object": "chat.completion.chunk"}


def _rendered(messages: list[dict[str, Any]]) -> str:
    """A chat's messages as the prompt the server would compute (a stand-in for the model's template)."""
    return "".join(f"<|{m.get('role', '')}|>{m.get('content', '')}" for m in messages) + "<|assistant|>"


def _common(a: str, b: str) -> int:
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    return i


def _pfml_answer(prompt: str) -> str:
    """'T:' and the last input of a PFML3 prompt (it ends with the output's message tag); 'A line.' for any other."""
    if prompt.endswith(_MSG):
        inputs = [part for part in prompt.split(_TAG) if part.startswith("input") and _MSG in part]
        if inputs:
            return "T:" + inputs[-1].split(_MSG, 1)[1]
    return "A line."


def _translations(messages: list[dict[str, Any]]) -> str:
    """The chat translator's reply to its bubbles' JSON line (the last message's last line that is a list of objects):
    each bubble's "ja" as "T:" + it."""
    content = str((messages[-1] if messages else {}).get("content", ""))
    try:
        items = json.loads(next(line for line in reversed(content.splitlines()) if line.startswith("[{")))
        return json.dumps({"translations": [{"id": it["id"], "text": "T:" + it["ja"]} for it in items]},
                          ensure_ascii=False)
    except (StopIteration, ValueError, KeyError, TypeError):
        return json.dumps({"translations": []})


def free_port() -> int:
    """A loopback port nothing listens on (bound and let go)."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port
