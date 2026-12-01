"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: a canned translation engine, for the tools that run TASlation's window
or its pipeline without a model (`tools/standin_e2e.py --canned`, `tools/screens_read.py --canned MS`) - what the
window and the readers do while a request is under way, without the model's work on the GPU. Never part of a release.

    server = CannedServer(answer_ms=350)          # llama-server's HTTP side, on 127.0.0.1 at a port the system gives
    engine = CannedEngine(server, load_s=5.0)     # `llama_server.Engine` as the app uses it, serving that server
    undo = use(engine)                            # every translator made from now on (the window's) is served by it
    ...
    undo(); engine.finish(); server.stop()        # (server.counts: the requests by path)

What it is:

* `CannedServer`: a ThreadingHTTPServer on 127.0.0.1 (a port the system gives, never 11434), HTTP/1.1 with its
  connections kept as llama-server's HTTP library keeps them. GET /health: 200 {"status": "ok"}; GET /props: a small
  object; POST /completion (PLaMo's raw prompts) and POST /v1/chat/completions (the chat model), in one piece or
  streamed (``"stream": true``: Server-Sent Events, chunked, ``data: {json}`` per piece of `PIECE` characters, then a
  /completion's last object with ``"stop": true``, or a chat's chunk with its ``finish_reason``, the chunk with
  ``usage`` and ``timings``, and ``data: [DONE]``) - exactly what `taslation.translate.llama_http.Client` reads, with
  the server's ``timings`` (cache_n, prompt_n, prompt_ms, predicted_n, predicted_ms, ...) so that an `Answer`'s
  ``stats`` are filled in Ollama's keys and units as with the real server. Each answer comes after *answer_ms*: "Line
  N." for a /completion (N counting every line answered), and for a chat {"translations": [{"id", "text": "Line N."},
  ...]}, one for each bubble of the request's JSON line of bubbles (their ids alone are read). A warming step (a
  /completion of one token or none, `PlamoTranslator._warm_step`) is answered at once with no text and counts no line.
  The prompt and the messages are never kept, printed or written: a request's body is read, its numbers taken, and let
  go. What it keeps: ``counts`` (every request by its path), ``lines`` (the lines answered).
* `CannedEngine`: `taslation.llama_server.Engine` as the translators (`translate.chat.ChatTranslator`,
  `translate.plamo.PlamoTranslator`) and the window use it - ``url``, ``port``, ``api_key`` (None: the server takes
  any), ``launch``, ``started_s``, ``gpu_missing``, ``own_pid`` (None: no process), ``failure``, `serving`, `setup`,
  `serve` (its first start waits *load_s*, every later one *again_s*, as a server started again finds its model's file
  in the system's cache; a cancel ends the wait), `revive`, `restart`, `stop`, `finish`, `keep` (the idle timer, on a
  thread of its own as the engine's: the model let go of after that long without a request), `touch`, `idle_tick`,
  `busy`, `asking_behind`, `before_request`, `after_answer`, `level`, `server_yields` (nothing is lowered: there is no
  process) - over a `CannedServer`, which it never stops (``server.stop()`` is the caller's). Nothing is started,
  stopped or looked at. ``starts``, ``stops``, ``launches``: what it did; ``on_change`` (a function of "load" or
  "unload"): told at each start and stop.
* `use(engine)`: every translator `translate.models.make_translator` makes from now on gets *engine*
  (`models.engine_for`, `models.known_engine`, and `models.engines` for the reports' look at what is served), in
  this process alone; what it returns puts the app's own back.
* `as_installed()`: the canned engine's model taken for installed and its program for there, in this process alone
  (`translate.models.installed_ids` with PLaMo's id, `health.check_engine` without ``health.ollama_not_installed``):
  a window run canned where neither is on the computer starts as with them - the model loaded at the start, no
  download offered, no setup banner. What it returns puts the app's own back.
"""

from __future__ import annotations

import contextlib
import json
import select
import socket
import sys
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Iterator

COMPLETION = "/completion"
CHAT = "/v1/chat/completions"
FORBIDDEN_PORT = 11434  # Ollama's usual port: never one of this tool's
PIECE = 4  # characters a streamed event carries
PREDICTED_MS = 2.0  # milliseconds an answer's character takes in the timings (the prompt takes the answer time)
IDLE_POLL_S = 1.0  # how often the idle timer looks (`CannedEngine.keep`)
PROPS = {"model_path": "canned.gguf", "total_slots": 1, "build_info": "canned",
         "default_generation_settings": {"n_ctx": 8192}}


# ---------------------------------------------------------------------------------------------------- the server
class CannedServer(ThreadingHTTPServer):
    """llama-server's HTTP side with canned answers (the module's docstring), serving from a thread of its own from
    the moment it is made; `stop` ends it and every connection to it."""

    daemon_threads = True

    def __init__(self, answer_ms: int | float = 350) -> None:
        for _ in range(8):  # (the system never gives 11434 from its own range; looked at all the same)
            super().__init__(("127.0.0.1", 0), _Handler)
            if self.server_address[1] != FORBIDDEN_PORT:
                break
            self.server_close()
        self.answer_ms = float(answer_ms)
        self.port = int(self.server_address[1])
        self.url = f"http://127.0.0.1:{self.port}"
        self.counts: Counter[str] = Counter()  # every request by its path
        self.lines = 0  # the lines answered ("Line N.")
        self.lock = threading.Lock()
        self._socks: list[socket.socket] = []
        self._stopped = False
        self.thread = threading.Thread(target=lambda: self.serve_forever(poll_interval=0.05), name="canned-engine",
                                       daemon=True)
        self.thread.start()

    def stop(self) -> None:
        """Stopped, its port let go and every connection to it ended (a kept one too, as when a process ends)."""
        if self._stopped:
            return
        self._stopped = True
        self.shutdown()
        self.server_close()
        with self.lock:
            socks, self._socks = list(self._socks), []
        for sock in socks:
            with contextlib.suppress(OSError):
                sock.shutdown(socket.SHUT_RDWR)
            with contextlib.suppress(OSError):
                sock.close()

    def handle_error(self, request: Any, client_address: Any) -> None:  # (a client gone: silence)
        pass

    def next_lines(self, count: int) -> list[str]:
        """The texts of the next *count* lines answered: "Line N." each, N counting every line of the run."""
        with self.lock:
            first = self.lines + 1
            self.lines += count
        return [f"Line {first + k}." for k in range(count)]


def _bubble_ids(messages: Any) -> list[Any]:
    """The ids of the bubbles a chat request asks for: the last message's last line that is a JSON list of objects
    (`ChatTranslator.build_messages`' line after "Bubbles to translate:"), each object's "id" alone; [1] when there is
    none. Nothing else of it is kept."""
    try:
        content = str((messages[-1] if messages else {}).get("content", ""))
        line = next(ln for ln in reversed(content.splitlines()) if ln.startswith("[{"))
        items = json.loads(line)
        ids = [it.get("id") for it in items if isinstance(it, dict)]
        return ids or [1]
    except (StopIteration, ValueError, AttributeError, TypeError, IndexError):
        return [1]


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # connections kept, as llama-server's HTTP library keeps them
    server: CannedServer

    def log_message(self, *args: Any) -> None:  # silence
        pass

    def setup(self) -> None:
        super().setup()
        with self.server.lock:
            self.server._socks.append(self.connection)

    def _send(self, status: int, obj: Any) -> None:
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        with self.server.lock:
            self.server.counts[path] += 1
        if path == "/health":
            self._send(200, {"status": "ok"})
        elif path == "/props":
            self._send(200, PROPS)
        else:
            self._send(404, {"error": {"code": 404, "message": "File Not Found", "type": "not_found_error"}})

    def do_POST(self) -> None:
        server = self.server
        path = self.path.split("?", 1)[0]
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0") or 0))
        with server.lock:
            server.counts[path] += 1
        if path not in (COMPLETION, CHAT):
            self._send(404, {"error": {"code": 404, "message": "File Not Found", "type": "not_found_error"}})
            return
        try:
            body = json.loads(raw.decode("utf-8"))
        except ValueError:
            self._send(400, {"error": {"code": 400, "message": "Failed to parse the request",
                                       "type": "invalid_request_error"}})
            return
        # what is needed of the request, and nothing more: the prompt and the messages are let go here
        chat = path == CHAT
        stream = bool(body.get("stream"))
        limit = body.get("max_tokens" if chat else "n_predict", -1)
        prompt_chars = (sum(len(str(m.get("content", ""))) for m in body.get("messages") or [] if isinstance(m, dict))
                        if chat else len(str(body.get("prompt", ""))))
        ids = _bubble_ids(body.get("messages")) if chat else []
        del body, raw
        try:
            warm = limit is not None and 0 <= int(limit) <= 1
        except (TypeError, ValueError):
            warm = False
        if warm:  # (a warming step: the prompt into the cache, nothing written, no line)
            text, stop_type, took_ms = "", "limit", 1.0
        else:
            if not self._wait(server.answer_ms / 1000.0):
                return
            took_ms = server.answer_ms
            if chat:
                lines = server.next_lines(len(ids))
                text = json.dumps({"translations": [{"id": i, "text": t} for i, t in zip(ids, lines)]})
            else:
                text = server.next_lines(1)[0]
            stop_type = "eos"
        prompt_n = max(1, prompt_chars // 3)  # (a rough count: a token about three characters)
        took_ms = max(float(took_ms), 0.001)
        timings = {"cache_n": 0, "prompt_n": prompt_n, "prompt_ms": took_ms,
                   "prompt_per_token_ms": float(took_ms) / prompt_n, "prompt_per_second": prompt_n * 1000.0 / took_ms,
                   "predicted_n": len(text), "predicted_ms": len(text) * PREDICTED_MS,
                   "predicted_per_token_ms": PREDICTED_MS, "predicted_per_second": 1000.0 / PREDICTED_MS}
        reply = {"text": text, "stop_type": stop_type, "timings": timings, "prompt_n": prompt_n}
        if not stream:
            self._send(200, _chat_whole(reply) if chat else _completion_whole(reply))
            return
        self._stream(chat, reply)

    def _wait(self, seconds: float) -> bool:
        """Wait *seconds*, watching whether the client goes away (a request cancelled: then False)."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            readable, _, _ = select.select([self.connection], [], [], min(0.02, max(0.0, end - time.monotonic())))
            if readable:
                try:
                    if self.connection.recv(1, socket.MSG_PEEK) == b"":
                        self.close_connection = True
                        return False
                except OSError:
                    self.close_connection = True
                    return False
                time.sleep(0.02)  # (data, not an end: a request sent ahead - wait on)
        return True

    def _stream(self, chat: bool, reply: dict[str, Any]) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()

        def chunk(data: bytes) -> None:
            self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
            self.wfile.flush()

        def event(obj: Any) -> None:
            chunk(b"data: " + (obj if isinstance(obj, bytes) else json.dumps(obj).encode("utf-8")) + b"\n\n")

        try:
            if chat:
                event(_chat_chunk({"role": "assistant", "content": None}, None))
            text = reply["text"]
            for k in range(0, len(text), PIECE):
                piece = text[k:k + PIECE]
                event(_chat_chunk({"content": piece}, None) if chat else {"content": piece, "stop": False})
            if chat:
                event(_chat_chunk({}, "length" if reply["stop_type"] == "limit" else "stop"))
                last = _chat_chunk(None, None)
                last.update({"choices": [], "usage": _usage(reply), "timings": reply["timings"]})
                event(last)
                event(b"[DONE]")
            else:
                event({**_completion_whole(reply), "content": ""})
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except OSError:  # the client went away while it was written to
            self.close_connection = True


def _completion_whole(reply: dict[str, Any]) -> dict[str, Any]:
    return {"index": 0, "content": reply["text"], "tokens": [], "id_slot": 0, "stop": True, "model": "canned",
            "tokens_predicted": len(reply["text"]), "tokens_evaluated": reply["prompt_n"], "has_new_line": False,
            "truncated": False, "stop_type": reply["stop_type"], "stopping_word": "", "tokens_cached": 0,
            "timings": reply["timings"]}


def _usage(reply: dict[str, Any]) -> dict[str, int]:
    return {"completion_tokens": len(reply["text"]), "prompt_tokens": reply["prompt_n"],
            "total_tokens": len(reply["text"]) + reply["prompt_n"]}


def _chat_whole(reply: dict[str, Any]) -> dict[str, Any]:
    return {"choices": [{"finish_reason": "length" if reply["stop_type"] == "limit" else "stop", "index": 0,
                         "message": {"role": "assistant", "content": reply["text"]}}],
            "created": int(time.time()), "model": "canned", "system_fingerprint": "canned",
            "object": "chat.completion", "usage": _usage(reply), "id": "chatcmpl-canned", "timings": reply["timings"]}


def _chat_chunk(delta: dict[str, Any] | None, finish: str | None) -> dict[str, Any]:
    return {"choices": [{"finish_reason": finish, "index": 0, "delta": delta if delta is not None else {}}],
            "created": int(time.time()), "id": "chatcmpl-canned", "model": "canned", "system_fingerprint": "canned",
            "object": "chat.completion.chunk"}


# ---------------------------------------------------------------------------------------------------- the engine
class CannedEngine:
    """`taslation.llama_server.Engine` as the app uses it, over *server* (a `CannedServer`): see the module's
    docstring. *load_s*: the seconds its first start takes; *again_s*: every later one (default: a fifth of
    *load_s*, a second at most)."""

    def __init__(self, server: CannedServer, load_s: float = 5.0, again_s: float | None = None):
        self.server = server
        self.load_s = max(0.0, float(load_s))
        self.again_s = min(1.0, self.load_s / 5.0) if again_s is None else max(0.0, float(again_s))
        self.served: Any = None  # the launch served now (a `llama_server.Launch`), None when none
        self.failure: Any = None  # (`Engine.failure`: what the last start that failed raised; never one here)
        self.launches: list[Any] = []
        self.starts = 0
        self.stops = 0
        self.on_change: Callable[[str], Any] | None = None  # told "load" at each start, "unload" at each stop
        self._started_s: float | None = None
        self._closing = threading.Event()
        self._lock = threading.RLock()
        self._busy = 0
        self._busy_lock = threading.Lock()
        self._keep_s: float | None = None
        self._touched = time.monotonic()
        self._idle_thread: threading.Thread | None = None
        self._behind = threading.local()

    # --- what is served -------------------------------------------------------------------------------------------
    @property
    def url(self) -> str | None:
        return self.server.url if self.served is not None else None

    @property
    def port(self) -> int | None:
        return self.server.port if self.served is not None else None

    @property
    def launch(self) -> Any:
        served = self.served
        return served.at(self.server.port) if served is not None else None

    @property
    def api_key(self) -> str | None:
        return None  # (the canned server takes any request)

    @property
    def started_s(self) -> float | None:
        return self._started_s if self.served is not None else None

    @property
    def own_pid(self) -> int | None:
        return None  # (no process)

    @property
    def gpu_missing(self) -> bool | None:
        return False if self.served is not None else None

    def serving(self, launch: Any) -> bool:
        served = self.served
        if served is None:
            return False
        from taslation import llama_server

        if launch.gpu and llama_server.gpu_unusable() is not None:
            launch = launch.on_processor()
        return launch.fits(served.at(self.server.port))

    def setup(self) -> Any:
        launch = self.served
        if launch is None:
            return None
        from taslation.llama_server import EngineSetup

        return EngineSetup(launch.model_id, launch.ctx, launch.kv_cache, launch.full_window, launch.cache_ram_mib,
                           launch.gpu, False, launch.chat)

    # --- serving --------------------------------------------------------------------------------------------------
    def serve(self, launch: Any, cancel: Any = None) -> str | None:
        """The canned server's address once it "serves" *launch*: at once when it does; else after a start's wait
        (*load_s* the first time, *again_s* after), which a cancel ends (None). None after `finish`."""
        from taslation import llama_server, netguard

        with self._lock:
            if self._closing.is_set() or (cancel is not None and cancel.is_set()):
                return None
            if launch.gpu and llama_server.gpu_unusable() is not None:
                launch = launch.on_processor()
            if self.serving(launch):
                return self.url
            if self.served is not None:
                self._let_go()  # (another launch: the one served is let go of, as the engine does)
            began = time.monotonic()
            wait = self.load_s if self.starts == 0 else self.again_s
            if wait:
                if cancel is not None and hasattr(cancel, "wait"):
                    if cancel.wait(wait):
                        return None
                else:
                    time.sleep(wait)
            if self._closing.is_set():
                return None
            self.starts += 1
            self.launches.append(launch)
            self.served = launch
            self._started_s = time.monotonic() - began
            netguard.follow_port(self.server.port)  # (as `llama_server._allow` opens the guard for a new server)
            self.touch()
            self._watch_idle()
            self._told("load")
            return self.url

    def revive(self, cancel: Any = None) -> bool:
        """Whether the launch asked for last is served now (started again when it was let go of)."""
        wanted = self.served or (self.launches[-1] if self.launches else None)
        if wanted is None or self._closing.is_set():
            return False
        return self.serve(wanted, cancel) is not None

    def restart(self, cancel: Any = None, on_restarting: Callable[[], Any] | None = None) -> bool | None:
        """The launch served stopped and started again (*on_restarting* called once that is under way); None when
        nothing was ever served."""
        wanted = self.served or (self.launches[-1] if self.launches else None)
        if wanted is None:
            return None
        if self._closing.is_set():
            return False
        if on_restarting is not None:
            on_restarting()
        with self._lock:
            self._let_go()
        return self.serve(wanted, cancel) is not None

    def _let_go(self) -> str | None:
        from taslation import llama_server

        if self.served is None:
            return None
        self.served = None
        self._started_s = None
        self.stops += 1
        self._told("unload")
        return llama_server.STOPPED

    def stop(self) -> str | None:
        with self._lock:
            return self._let_go()

    def finish(self) -> str | None:
        """Nothing is served after it; what was served is let go of (`stop`)."""
        self._closing.set()
        with self._lock:
            return self._let_go()

    def _told(self, what: str) -> None:
        hook = self.on_change
        if hook is not None:
            try:
                hook(what)
            except Exception:  # noqa: BLE001 - whoever listens never ends a start or a stop
                pass

    # --- idle, requests, yielding ---------------------------------------------------------------------------------
    def keep(self, seconds: float | None) -> None:
        """What is served let go of after *seconds* without `touch` (None or negative: never), as the engine's idle
        timer; counts from now."""
        self._keep_s = None if seconds is None or seconds < 0 else float(seconds)
        self.touch()
        self._watch_idle()

    def touch(self) -> None:
        self._touched = time.monotonic()

    def idle_tick(self) -> bool:
        """Let go of what is served when it has had no request for the time `keep` set; whether it was now."""
        keep = self._keep_s
        if keep is None or self.served is None or self._busy or time.monotonic() - self._touched < keep:
            return False
        if not self._lock.acquire(blocking=False):
            return False
        try:
            if self.served is None or self._busy or self._closing.is_set():
                return False
            return self._let_go() is not None
        finally:
            self._lock.release()

    def _watch_idle(self) -> None:
        if self._keep_s is None or self._closing.is_set():
            return
        if self._idle_thread is not None and self._idle_thread.is_alive():
            return

        def watch() -> None:
            while not self._closing.wait(IDLE_POLL_S):
                with contextlib.suppress(Exception):
                    self.idle_tick()

        self._idle_thread = threading.Thread(target=watch, name="canned-engine-idle", daemon=True)
        self._idle_thread.start()

    @contextlib.contextmanager
    def busy(self) -> Iterator[None]:
        with self._busy_lock:
            self._busy += 1
        self.touch()
        try:
            yield
        finally:
            self.touch()
            with self._busy_lock:
                self._busy -= 1

    @contextlib.contextmanager
    def asking_behind(self) -> Iterator[None]:
        was = getattr(self._behind, "on", False)
        self._behind.on = True
        try:
            yield
        finally:
            self._behind.on = was

    def before_request(self, behind: bool | None = None) -> None:
        """(nothing to lower: there is no process)"""

    def after_answer(self) -> None:
        """(nothing to level: there is no process)"""

    def level(self) -> bool:
        return False

    def server_yields(self) -> bool:
        return False


# ---------------------------------------------------------------------------------------------------- in place
def use(engine: Any) -> Callable[[], None]:
    """Every translator `translate.models.make_translator` makes from now on (the window's, a tool's) is served by
    *engine*: `models.engine_for` and `models.known_engine` give it, `models.engines` lists it alone. In this process
    alone; what it returns puts the app's own back."""
    from taslation.translate import models

    before = (models.engine_for, models.known_engine, models.engines)
    models.engine_for = lambda settings: engine
    models.known_engine = lambda settings: engine
    models.engines = lambda: [engine]

    def undo() -> None:
        models.engine_for, models.known_engine, models.engines = before

    return undo


def _replaced(original: Any, replacement: Any) -> list[tuple[Any, str]]:
    """*original* replaced by *replacement* in every loaded module of TASlation that holds it (imported by name or its
    own): the places, for the undo."""
    places = []
    for name, module in list(sys.modules.items()):
        if module is None or not (name == "taslation" or name.startswith("taslation.")):
            continue
        for attr, value in list(vars(module).items()):
            if value is original:
                setattr(module, attr, replacement)
                places.append((module, attr))
    return places


def as_installed(model_ids: Any = None) -> Callable[[], None]:
    """The canned engine's model (*model_ids*; default PLaMo's) taken for installed and its program for there, in this
    process alone (the module's docstring): `translate.models.installed_ids` and `health.check_engine` replaced in
    every loaded module of TASlation that holds them (the window's modules imported first). What it returns puts the
    app's own back."""
    from taslation import health
    from taslation.translate import models

    ids = {models.PLAMO.id} if model_ids is None else {str(m) for m in model_ids}
    real_ids, real_check = models.installed_ids, health.check_engine

    def installed_ids(models_dir: Any) -> list[str]:
        there = set(real_ids(models_dir)) | ids
        return [m.id for m in models.MODELS if m.id in there]

    def check_engine(settings: Any) -> list[Any]:
        return [m for m in real_check(settings) if getattr(m, "code", "") != "health.ollama_not_installed"]

    places = _replaced(real_ids, installed_ids) + _replaced(real_check, check_engine)

    def undo() -> None:
        for module, attr in places:
            value = getattr(module, attr, None)
            if value is installed_ids:
                setattr(module, attr, real_ids)
            elif value is check_engine:
                setattr(module, attr, real_check)

    return undo
