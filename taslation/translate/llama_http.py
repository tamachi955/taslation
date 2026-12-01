"""Talking to llama.cpp's ``llama-server`` over HTTP: the transport of the translators (`taslation.translate.chat`,
`taslation.translate.plamo`) to the server TASlation starts itself (since 2.0.0, in place of Ollama). Nothing here
starts, stops or watches a process (`taslation.llama_server` is that side, and the translators point their client at
the server it serves: `Client.set_url`, with its key): the
server is one model in one process, its context and its layers on the GPU fixed when it was started, so a request
names no model, no context size, no layers and no keep-alive, and there is nothing to load or release by a request.

What it gives, all of it on the loopback alone:

* `Client` (*url*: a loopback http address, anything else refused as ``ollama.not_loopback``): one HTTP/1.1
  connection kept per thread that talks to the server (`Client._held`, as the Ollama client's before 2.0.0: a new one
  costs ~15 ms, a kept one 0.2), straight to the address over ``http.client``, no proxy ever. A connection the server
  closed meanwhile - llama-server's HTTP library closes one idle for a few seconds, and a server started again closes
  them all - is noticed before the request goes when the socket already says so, and otherwise met as the request finds
  it closed before anything of the answer came (`_stale`): the request is sent once more on a new one, silently.
* `Client.complete`: the raw path, ``POST /completion`` (PLaMo's PFML3 prompts): *prompt*, ``n_predict``,
  ``temperature``, `SAMPLING`, ``seed`` (only when given: the server draws one otherwise), ``stop``, ``cache_prompt``
  true. The server puts the model's beginning-of-sequence token in front of a text prompt itself (when the model's
  file asks for one, as PLaMo's does), so a prompt built for Ollama's raw mode, which begins with it, loses it first
  (`without_bos`).
* `Client.chat`: ``POST /v1/chat/completions`` (the chat model): the messages, ``max_tokens`` when there is a cap,
  ``response_format`` a JSON schema (``json_schema``) - plain JSON (``json_object``) when the server answers 400 to
  the schema, and from then on once that went through (`Client.schema_refused`) -, ``chat_template_kwargs``
  ``enable_thinking`` false (the model answers without a reasoning block, as Ollama's ``think: false``), and
  ``stream_options.include_usage`` when streamed, so that the last chunk carries the counts.
* An `Answer`: the text, ``stats`` in the keys and units of `ChatTranslator.last_stats` (`STATS_KEYS`: counts in
  tokens, durations in nanoseconds as Ollama gave them - the server's milliseconds times a million -,
  ``prompt_eval_count`` the whole prompt as Ollama counted it, ``total_duration`` the time from the request's sending
  to its last object as the client measured it, a wait for the server's slot in it as Ollama's had; ``done_reason``
  as ``finish``), ``cached`` (the prompt's tokens the server took from its cache: ``timings.cache_n``), ``finish``
  ("stop", or "length" for an answer cut at its cap) and the server's own ``timings`` as it sent them. `stats_of`,
  `completion_answer` and `chat_answer` make one of what the server sent; `completion_body` and `chat_body` make a
  request: pure functions, which the tests use without a socket.
* Streaming (a request given ``on_piece``, ``cancel`` or ``on_slow``, or ``stream=True``): the answer comes as
  Server-Sent Events, ``data: {json}`` each (`SseParser`: lines split anywhere, CR LF, comment lines, events of
  several data lines, the older servers' ``error:`` line, the chat's ``data: [DONE]``), followed piece by piece
  (`StreamReader`): each piece of text to ``on_piece`` as it comes (the chat path feeds `ItemStream` there, the raw
  path the line sender). A /completion stream ends with its object whose ``stop`` is true; a chat stream with
  ``[DONE]`` after a chunk that gave its ``finish_reason`` (or with the end of the body after that chunk). A stream
  that ends before that is ``ollama.broke_off``. The answer is read in short waits (`POLL_S`, `_Watch` under
  ``http.client``): once ``cancel`` is set the connection is closed - the server then cancels the task (whether it
  first computes a prompt it is in the middle of to its end, as Ollama did, is not measured yet) - and `Cancelled`
  raised; ``on_slow(seconds)`` is called once when nothing came for ``slow_after`` seconds. An answer read
  to its end leaves its connection kept for the next request (the end of the body is waited for `TAIL_WAIT_S` at
  most); any other end closes it.
* The bounds of an answer that does not come (`NoAnswer`, ``ollama.not_answering``, as the module ``chat`` defines
  them; *first*, *between*, *alive* of a streamed request): no first event within *first* seconds - counted over the
  requests in a row that got none (`Waits`, one for a client, `Client.waits`) -, a stream silent *between* seconds
  once it began, and *alive* (`Client.answers`: /health within `ANSWERS_TIMEOUT`, any status) asked every
  `ALIVE_EVERY_S` while nothing comes, silent `ALIVE_MISSES` times in a row. The answer begins with its first event
  (or an HTTP status that is an error), not with its headers: a server that sends its headers before it has computed
  anything (llama-server's code did so before it came to hold them back until its first result, so that an error can
  still be a status) would otherwise count the time of the prompt as a silence of a stream that began. What is done
  about an answer that does not come (asked again, the server started again) stays the translators'
  (`ChatTranslator._answer`).
* `Client.warm`: a completion of ``n_predict`` `WARM_PREDICT` with ``cache_prompt``, not streamed and never sent
  again, for the prompt cache between pages (`PlamoTranslator.warm_prefix`, `_warm_step`). The server's documentation
  says a ``n_predict`` of 0 evaluates the prompt into the cache and generates nothing; one token, as the warming asked
  of Ollama before 2.0.0, is kept until a live server has shown 0 to do the same (``timings.prompt_n`` of the step,
  and the ``cache_n`` of the request after it).
* `Client.health`: /health, "ok" (200) or "loading" (503 while the model loads); `Client.answers`: whether the server
  answers at all, on a connection of its own (a stream may be reading this thread's); `Client.props`: /props.

What goes wrong is a `TranslationError` whose ``.message`` keeps the codes of before (their names are kept from the time
Ollama served the models; their texts name no program): ``ollama.timeout`` {seconds}, ``ollama.unreachable`` {url}
(refused: no server there), ``ollama.connection_failed`` {url} (reset, closed, a body cut short), ``ollama.http_error``
{status, path, detail} (detail: the ``message`` of the server's ``error`` object, 300 characters at most),
``ollama.reported_error`` {path, detail} (an ``error`` object in a stream or in an answer of status 200),
``ollama.bad_json`` {path}, ``ollama.broke_off`` {path}, and `Loading` (``ollama.loading`` {model}) for a 503 - the
server still loads its model: the callers say so and wait; never the operating system's own error text, never a text of
a book. ``revive`` (None, or a function given the request's cancel event that brings the server back and says whether it
did): a request that finds no server there (``ollama.unreachable``) is sent once more after it, as
`ChatTranslator._request` does. ``before_request`` (*path*) and ``answer_began`` (*url*, *path*): hooks for the process
side, called before each request and as its answer begins (`llama_server.Engine.before_request` / `after_answer`); a
hook that fails changes nothing.
"""

from __future__ import annotations

import functools
import http.client
import io
import json
import select
import socket
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Sequence
from urllib.parse import urlparse

from ..messages import Cancelled, Message
from ..netguard import is_loopback_host
from .base import TranslationError

COMPLETION_PATH = "/completion"  # the raw path (PLaMo's prompts)
CHAT_PATH = "/v1/chat/completions"  # the chat path (OpenAI's shape)
HEALTH_PATH = "/health"
PROPS_PATH = "/props"
DONE = "[DONE]"  # the data of the event that ends a chat stream
HEALTH_OK, HEALTH_LOADING = "ok", "loading"  # what `Client.health` says
FINISH_STOP, FINISH_LENGTH = "stop", "length"  # how an answer ended (`Answer.finish`, ``done_reason``)
# the keys of `Answer.stats`: those of `ChatTranslator.last_stats`, in its units (tokens; nanoseconds)
STATS_KEYS = ("prompt_eval_count", "eval_count", "prompt_eval_duration", "eval_duration", "total_duration",
              "done_reason")
# what both paths send besides the temperature when the caller gives no sampling of its own (``sampling=None``: a
# request of a tool or a test): Ollama's top_k and top_p. The translators always give theirs, the model's table
# (`translate.models.SAMPLING`, ``ChatTranslator(sampling=...)``: min_p and the repeat penalty too), which replaces this
SAMPLING: dict[str, Any] = {"top_k": 40, "top_p": 0.9}
POLL_S = 0.1  # how often a streamed request looks at its cancel event while it waits for the answer
TAIL_WAIT_S = 2.0  # how long the end of a streamed answer is waited for after its last object (it follows at once)
READ_SIZE = 65536  # bytes read from a stream at most at a time (as many as have come)
HEALTH_TIMEOUT = 3.0  # seconds /health and /props may take
ANSWERS_TIMEOUT = 3.0  # seconds `Client.answers` waits for /health (a look during a silence, as /api/ps was)
# a streamed request given *alive* asks it this often while nothing comes, and ends as no answer when the server is
# silent ALIVE_MISSES times in a row (as the Ollama client did with /api/ps before 2.0.0)
ALIVE_EVERY_S = 10.0
ALIVE_MISSES = 2
WARM_TIMEOUT = 10.0  # seconds a warming step may take at most
WARM_PREDICT = 1  # the tokens a warming step asks for (see the module's docstring: 0 is documented, not yet measured)
DETAIL_CHARS = 300  # the most of a server's error message an error carries


# --- what goes wrong -----------------------------------------------------------------------------------------------
class Loading(TranslationError):
    """The server answered 503: it still loads its model (llama-server answers every request so until it is ready).
    Its message is ``ollama.loading`` {model} (the client's ``model``, a name to show)."""

    def __init__(self, model: str = ""):
        super().__init__(Message("ollama.loading", model=str(model)))


class NoAnswer(TranslationError):
    """A streamed request that got no answer (`_Watch`): no first event within its bound, a stream silent past its
    bound, or (*ps_silent*: the name the translators know) a server that stopped answering the look at it (*alive*).
    Its message is the sentence a request the rule ends with is given (``ollama.not_answering``); *waited*: the seconds
    of silence; *began*: whether the answer had begun; *load*: a request watched with *alive*."""

    def __init__(self, waited: float = 0.0, began: bool = False, load: bool = False, ps_silent: bool = False):
        super().__init__(Message("ollama.not_answering"))
        self.waited, self.began, self.load = float(waited), bool(began), bool(load or ps_silent)
        self.ps_silent = bool(ps_silent)


def status_is(error: TranslationError, status: int) -> bool:
    """Whether a request failed with this HTTP status (``ollama.http_error``)."""
    m = error.message
    return m.code == "ollama.http_error" and m.params.get("status") == status


def error_detail(body: bytes) -> str:
    """What an error answer of the server says: the ``message`` of its ``error`` object (``{"error": {"code",
    "message", "type"}}``), a plain ``error`` string, else the body as text; `DETAIL_CHARS` at most."""
    text = body.decode("utf-8", "replace").strip()
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if isinstance(data, dict) and data.get("error"):
        error = data["error"]
        if isinstance(error, dict):
            text = str(error.get("message") or error.get("type") or json.dumps(error))
        else:
            text = str(error)
    return text.strip()[:DETAIL_CHARS]


def _reported(path: str, error: Any) -> TranslationError:
    """An ``error`` the server put in an answer (a stream's event, or an answer of status 200) as the error to raise."""
    if isinstance(error, dict):
        detail = str(error.get("message") or error.get("type") or json.dumps(error))
    else:
        detail = str(error)
    return TranslationError(Message("ollama.reported_error", path=path, detail=detail.strip()[:DETAIL_CHARS]))


# --- requests and answers as data ----------------------------------------------------------------------------------
def without_bos(prompt: str, bos: str) -> str:
    """*prompt* without the beginning-of-sequence text *bos* in front (once; as it is when it does not begin with it):
    the server adds the token itself, and a prompt that had it too would hold it twice."""
    return prompt[len(bos):] if bos and prompt.startswith(bos) else prompt


def completion_body(prompt: str, *, max_tokens: int, temperature: float = 0.2, seed: int | None = None,
                    stop: Iterable[str] = (), stream: bool = False,
                    sampling: dict[str, Any] | None = None) -> dict[str, Any]:
    """The body of a ``POST /completion``: *prompt* as it is (`without_bos` first where it carries the token), at most
    *max_tokens* tokens of answer (``n_predict``; 0 evaluates the prompt alone, as documented), *temperature*,
    *sampling* (`SAMPLING` when None), *seed* only when given (else the server draws one), *stop*, the prompt cache
    used (``cache_prompt``) and *stream*."""
    body: dict[str, Any] = {"prompt": str(prompt), "n_predict": int(max_tokens), "temperature": float(temperature)}
    body.update(SAMPLING if sampling is None else sampling)
    if seed is not None:
        body["seed"] = int(seed)
    body.update({"stop": [str(s) for s in stop], "cache_prompt": True, "stream": bool(stream)})
    return body


def chat_body(messages: Sequence[dict[str, Any]], *, max_tokens: int = 0, temperature: float = 0.2,
              seed: int | None = None, schema: dict[str, Any] | None = None, json_mode: bool = False,
              stream: bool = False, thinking: bool | None = False,
              sampling: dict[str, Any] | None = None) -> dict[str, Any]:
    """The body of a ``POST /v1/chat/completions``: *messages* (role and content, as the chat translator builds them),
    *temperature*, *sampling* (`SAMPLING` when None), ``max_tokens`` only for a cap above 0 (a runaway answer must end
    well before the request's timeout), *seed* only when given, the answer's form - *schema* as ``json_schema``, else
    with *json_mode* plain JSON (``json_object``), else free -, *thinking* as the template's ``enable_thinking`` (None:
    not sent), the prompt cache used, and *stream* (with ``include_usage``, so that its last chunk carries the
    counts)."""
    body: dict[str, Any] = {"messages": [dict(m) for m in messages], "temperature": float(temperature)}
    body.update(SAMPLING if sampling is None else sampling)
    if max_tokens > 0:
        body["max_tokens"] = int(max_tokens)
    if seed is not None:
        body["seed"] = int(seed)
    if schema is not None:
        body["response_format"] = {"type": "json_schema", "json_schema": {"schema": schema}}
    elif json_mode:
        body["response_format"] = {"type": "json_object"}
    if thinking is not None:
        body["chat_template_kwargs"] = {"enable_thinking": bool(thinking)}
    body["cache_prompt"] = True
    body["stream"] = bool(stream)
    if stream:
        body["stream_options"] = {"include_usage": True}
    return body


@dataclass(frozen=True)
class Answer:
    """What the server answered a request: *text* (the whole answer, its pieces joined when streamed), *stats* (the
    keys and units of `ChatTranslator.last_stats`: `STATS_KEYS`), *cached* (the prompt's tokens the server took
    from its cache), *finish* (`FINISH_STOP`, or `FINISH_LENGTH` for an answer cut at its cap) and *timings* (the
    server's own, as it sent them: cache_n, prompt_n, prompt_ms, predicted_n, predicted_ms, ...)."""

    text: str
    stats: dict[str, Any] = field(default_factory=dict)
    cached: int = 0
    finish: str = FINISH_STOP
    timings: dict[str, Any] = field(default_factory=dict)

    @property
    def computed(self) -> int | None:
        """The prompt's tokens the server computed for this request (``timings.prompt_n``), None when not said."""
        return _count(self.timings.get("prompt_n"))


def _count(value: Any) -> int | None:
    """*value* as a count of tokens: None for nothing, a negative number (the server's "not set") or not a number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        return None
    return int(value)


def _ns(ms: Any) -> int | None:
    """Milliseconds (the server's) as nanoseconds (Ollama's): None for nothing or not a number."""
    if isinstance(ms, bool) or not isinstance(ms, (int, float)) or ms < 0:
        return None
    return int(round(float(ms) * 1e6))


def finish_of(stop_type: Any) -> str:
    """How a /completion ended, by its ``stop_type``: "limit" (``n_predict`` reached) is `FINISH_LENGTH`; "eos", "word"
    (a stop text) and anything else `FINISH_STOP`."""
    return FINISH_LENGTH if stop_type == "limit" else FINISH_STOP


def chat_finish(reason: Any) -> str:
    """How a chat answer ended, by its ``finish_reason``: "length" is `FINISH_LENGTH`, anything else `FINISH_STOP`."""
    return FINISH_LENGTH if reason == "length" else FINISH_STOP


def stats_of(timings: Any, *, prompt_tokens: Any = None, completion_tokens: Any = None, finish: str = FINISH_STOP,
             elapsed_s: float | None = None) -> dict[str, Any]:
    """`Answer.stats` of an answer whose *timings* the server sent: ``prompt_eval_count`` the whole prompt
    (*prompt_tokens*: ``tokens_evaluated`` or the chat's ``usage.prompt_tokens``; else what was computed and what was
    taken from the cache together), ``eval_count`` the answer's tokens (*completion_tokens*, else
    ``timings.predicted_n``), ``prompt_eval_duration`` and ``eval_duration`` the server's ``prompt_ms`` and
    ``predicted_ms`` in nanoseconds, ``total_duration`` *elapsed_s* (the client's time from sending to the last object)
    in nanoseconds - the two durations together when not given -, ``done_reason`` *finish*. None for what was not
    said."""
    t = timings if isinstance(timings, dict) else {}
    prompt_count = _count(prompt_tokens)
    if prompt_count is None and _count(t.get("prompt_n")) is not None:
        prompt_count = int(t["prompt_n"]) + (_count(t.get("cache_n")) or 0)
    eval_count = _count(completion_tokens)
    if eval_count is None:
        eval_count = _count(t.get("predicted_n"))
    prompt_ns, eval_ns = _ns(t.get("prompt_ms")), _ns(t.get("predicted_ms"))
    if elapsed_s is not None:
        total: int | None = int(round(max(0.0, float(elapsed_s)) * 1e9))
    elif prompt_ns is not None or eval_ns is not None:
        total = (prompt_ns or 0) + (eval_ns or 0)
    else:
        total = None
    return {"prompt_eval_count": prompt_count, "eval_count": eval_count, "prompt_eval_duration": prompt_ns,
            "eval_duration": eval_ns, "total_duration": total, "done_reason": finish}


def cached_of(timings: Any, tokens_cached: Any = None) -> int:
    """The prompt's tokens the server took from its cache: ``timings.cache_n``, else *tokens_cached* (the /completion
    answer's ``tokens_cached``), else 0."""
    t = timings if isinstance(timings, dict) else {}
    found = _count(t.get("cache_n"))
    if found is None:
        found = _count(tokens_cached)
    return found or 0


def completion_answer(obj: dict[str, Any], *, text: str | None = None, elapsed_s: float | None = None) -> Answer:
    """The `Answer` of a /completion: its object in one piece, or a stream's last object with *text* the pieces
    joined (the last object of a stream carries no text of its own). *elapsed_s*: the client's time for it."""
    if not isinstance(obj, dict):
        raise TranslationError(Message("ollama.bad_json", path=COMPLETION_PATH))
    timings = obj.get("timings") if isinstance(obj.get("timings"), dict) else {}
    finish = finish_of(obj.get("stop_type"))
    content = str(obj.get("content") or "") if text is None else text
    stats = stats_of(timings, prompt_tokens=obj.get("tokens_evaluated"), completion_tokens=obj.get("tokens_predicted"),
                     finish=finish, elapsed_s=elapsed_s)
    return Answer(content, stats, cached_of(timings, obj.get("tokens_cached")), finish, dict(timings))


def chat_answer(obj: dict[str, Any], *, elapsed_s: float | None = None) -> Answer:
    """The `Answer` of a chat in one piece: the first choice's message and ``finish_reason``, ``usage`` and
    ``timings``. ``ollama.bad_json`` for an answer without a choice."""
    choices = obj.get("choices") if isinstance(obj, dict) else None
    choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else None
    if choice is None:
        raise TranslationError(Message("ollama.bad_json", path=CHAT_PATH))
    message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
    return _chat_parts(str(message.get("content") or ""), chat_finish(choice.get("finish_reason")), obj.get("usage"),
                       obj.get("timings"), elapsed_s)


def _chat_parts(text: str, finish: str, usage: Any, timings: Any, elapsed_s: float | None) -> Answer:
    """A chat's `Answer` of its parts (in one piece, or gathered from a stream's chunks)."""
    u = usage if isinstance(usage, dict) else {}
    t = timings if isinstance(timings, dict) else {}
    stats = stats_of(t, prompt_tokens=u.get("prompt_tokens"), completion_tokens=u.get("completion_tokens"),
                     finish=finish, elapsed_s=elapsed_s)
    return Answer(text, stats, cached_of(t), finish, dict(t))


# --- a streamed answer ---------------------------------------------------------------------------------------------
class SseParser:
    """Server-Sent Events out of the bytes of a stream, as they come: `feed` takes any piece of the body (a line or a
    character split anywhere, a UTF-8 sequence too) and gives the events it completed, `end` the one left when the body
    ends without the blank line after it. An event is ("data", its data: the event's ``data:`` lines joined by line
    breaks, as the format has it) or ("error", the text of an ``error:`` line, which older servers sent for an error in
    a stream). Comment lines (``:``) and the other fields (``event:``, ``id:``, ``retry:``) give nothing. A line is
    UTF-8; one that is not raises `UnicodeDecodeError` (a ValueError)."""

    def __init__(self) -> None:
        self._buffer = b""
        self._data: list[str] = []

    def feed(self, chunk: bytes) -> list[tuple[str, str]]:
        self._buffer += chunk
        out: list[tuple[str, str]] = []
        while True:
            at = self._buffer.find(b"\n")
            if at < 0:
                return out
            line, self._buffer = self._buffer[:at], self._buffer[at + 1:]
            out.extend(self._line(line))

    def end(self) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        if self._buffer:
            line, self._buffer = self._buffer, b""
            out.extend(self._line(line))
        out.extend(self._dispatch())
        return out

    def _line(self, raw: bytes) -> list[tuple[str, str]]:
        if raw.endswith(b"\r"):
            raw = raw[:-1]
        if not raw:
            return self._dispatch()
        text = raw.decode("utf-8")
        if text.startswith(":"):
            return []
        name, _colon, value = text.partition(":")
        if value.startswith(" "):
            value = value[1:]
        if name == "data":
            self._data.append(value)
        elif name == "error":
            return [("error", value)]
        return []

    def _dispatch(self) -> list[tuple[str, str]]:
        if not self._data:
            return []
        data, self._data = "\n".join(self._data), []
        return [("data", data)]


class StreamReader:
    """Follows the events of a streamed answer (`SseParser`) on one of the two paths (*chat*: the chat's chunks; else
    the /completion's objects) and gathers it: each piece of text to *on_piece* as it comes (its exceptions are the
    caller's), the finish, the counts and the timings. ``complete`` once the answer is whole: a /completion's object
    whose ``stop`` is true; a chat's ``[DONE]`` after its ``finish_reason`` came, or (`ended`) the end of the body
    after it. An ``error`` in an event is ``ollama.reported_error``, an event that is not a JSON object
    ``ollama.bad_json``; `answer` of one that is not complete ``ollama.broke_off``. Events after it is complete are let
    be."""

    def __init__(self, chat: bool, path: str, on_piece: Callable[[str], None] | None = None):
        self.chat, self.path, self.on_piece = bool(chat), path, on_piece
        self.pieces: list[str] = []
        self.complete = False
        self.finish: str | None = None
        self.last: dict[str, Any] = {}  # (a /completion's last object)
        self.usage: dict[str, Any] | None = None
        self.timings: dict[str, Any] | None = None

    def event(self, kind: str, data: str) -> None:
        if self.complete:
            return
        if kind == "error":
            try:
                parsed: Any = json.loads(data)
            except ValueError:
                parsed = data
            raise _reported(self.path, parsed.get("error", parsed) if isinstance(parsed, dict) else parsed)
        text = data.strip()
        if text == DONE:
            if self.chat and self.finish is not None:
                self.complete = True
            return
        try:
            obj = json.loads(text)
        except ValueError as e:
            raise TranslationError(Message("ollama.bad_json", path=self.path)) from e
        if not isinstance(obj, dict):
            raise TranslationError(Message("ollama.bad_json", path=self.path))
        if obj.get("error"):
            raise _reported(self.path, obj["error"])
        if self.chat:
            self._chunk(obj)
        else:
            self._object(obj)

    def _object(self, obj: dict[str, Any]) -> None:
        piece = obj.get("content")
        if isinstance(piece, str) and piece:
            self._piece(piece)
        if obj.get("stop"):
            self.last = obj
            self.finish = finish_of(obj.get("stop_type"))
            self.complete = True

    def _chunk(self, obj: dict[str, Any]) -> None:
        for choice in obj.get("choices") or []:
            if not isinstance(choice, dict):
                continue
            delta = choice.get("delta")
            piece = delta.get("content") if isinstance(delta, dict) else None
            if isinstance(piece, str) and piece:  # (the first chunk gives the role alone; a reasoning text is let be)
                self._piece(piece)
            if choice.get("finish_reason"):
                self.finish = chat_finish(choice["finish_reason"])
        if isinstance(obj.get("usage"), dict):
            self.usage = obj["usage"]
        if isinstance(obj.get("timings"), dict):
            self.timings = obj["timings"]

    def _piece(self, piece: str) -> None:
        self.pieces.append(piece)
        if self.on_piece is not None:
            self.on_piece(piece)

    def ended(self) -> None:
        """The body ended: a chat whose ``finish_reason`` came is whole without its ``[DONE]``."""
        if self.chat and self.finish is not None:
            self.complete = True

    def answer(self, elapsed_s: float | None = None) -> Answer:
        if not self.complete:
            raise TranslationError(Message("ollama.broke_off", path=self.path))
        text = "".join(self.pieces)
        if self.chat:
            return _chat_parts(text, self.finish or FINISH_STOP, self.usage, self.timings, elapsed_s)
        return completion_answer(self.last, text=text, elapsed_s=elapsed_s)


# --- the client ----------------------------------------------------------------------------------------------------
class Client:
    """One llama-server at *url* (loopback only: anything else is ``ollama.not_loopback``), as the module's docstring
    says. *timeout*: the seconds a request may wait for a byte (a streamed one: for an event, then a byte);
    *slow_after*: the seconds without one before a streamed request's ``on_slow``; *model*: the name `Loading` gives;
    *api_key*: the key the server was started with, sent as ``Authorization: Bearer`` with every request (None: none
    sent). One client serves every thread of a translator: each thread has a connection of its own. A server started
    again is on another port with another key: `set_url` points the client there."""

    def __init__(self, url: str, timeout: float = 900.0, slow_after: float = 20.0, model: str = "",
                 api_key: str | None = None):
        self._point(url, api_key)
        self.timeout = timeout
        self.slow_after = slow_after
        self.model = model
        self.waits = Waits()  # the seconds the streamed requests waited for a first event in a row (`_Watch`)
        # brings the server back when a request finds none there: given the request's cancel event, True when it
        # answers again; None: such a request fails (`_revived`)
        self.revive: Callable[[threading.Event | None], bool] | None = None
        self.before_request: Callable[[str], Any] | None = None  # (path) before each request
        self.answer_began: Callable[[str, str], Any] | None = None  # (url, path) as an answer begins
        self.schema_refused = False  # the server answered 400 to a JSON schema and took plain JSON (`chat`)
        # No proxies, ever: the requests go straight to the loopback address over http.client, one connection kept per
        # thread that talks to the server (`_held`)
        self._local = threading.local()

    def _point(self, url: str, api_key: str | None) -> None:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not is_loopback_host(parsed.hostname):
            raise TranslationError(Message("ollama.not_loopback", url=url))
        try:
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError as e:
            raise TranslationError(Message("ollama.not_loopback", url=url)) from e
        self._scheme, self._host, self._port = parsed.scheme, parsed.hostname or "127.0.0.1", port
        self._prefix = parsed.path.rstrip("/")
        self.base = url.rstrip("/")
        self.api_key = api_key or None

    def set_url(self, url: str, api_key: str | None = None) -> None:
        """The client pointed at the server at *url* with *api_key* (a server started again: another port, another
        key). A thread's connection kept to the server before is let go at that thread's next request (`_held`)."""
        if url.rstrip("/") == self.base and (api_key or None) == self.api_key:
            return
        self._point(url, api_key)

    def _headers(self, headers: dict[str, str]) -> dict[str, str]:
        """*headers* with the server's key (``Authorization: Bearer``) when the client has one."""
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    # --- the two paths --------------------------------------------------------------------------------------------
    def complete(self, prompt: str, *, max_tokens: int, temperature: float = 0.2, seed: int | None = None,
                 stop: Iterable[str] = (), sampling: dict[str, Any] | None = None, stream: bool = False,
                 on_piece: Callable[[str], None] | None = None, cancel: threading.Event | None = None,
                 on_slow: Callable[[float], None] | None = None, timeout: float | None = None,
                 first: float | None = None, between: float | None = None,
                 alive: Callable[[], bool] | None = None) -> Answer:
        """The model's answer to the raw *prompt* (``POST /completion``, `completion_body`): streamed when *stream*,
        or when there is an *on_piece*, a *cancel* or an *on_slow* to serve (*first*, *between*, *alive*: the bounds
        of an answer that does not come, `NoAnswer`); in one piece otherwise, within *timeout*. Raises
        `TranslationError` (`Loading` while the model loads) or `Cancelled`."""
        streamed = bool(stream) or on_piece is not None or cancel is not None or on_slow is not None
        body = completion_body(prompt, max_tokens=max_tokens, temperature=temperature, seed=seed, stop=stop,
                               stream=streamed, sampling=sampling)
        if streamed:
            return self._stream(COMPLETION_PATH, body, StreamReader(False, COMPLETION_PATH, on_piece), cancel,
                                on_slow, timeout, first, between, alive)
        obj, seconds = self._request_timed(COMPLETION_PATH, body, timeout)
        return completion_answer(obj, elapsed_s=seconds)

    def chat(self, messages: Sequence[dict[str, Any]], *, max_tokens: int = 0, temperature: float = 0.2,
             seed: int | None = None, schema: dict[str, Any] | None = None, json_mode: bool = False,
             thinking: bool | None = False, sampling: dict[str, Any] | None = None, stream: bool = False,
             on_piece: Callable[[str], None] | None = None, cancel: threading.Event | None = None,
             on_slow: Callable[[float], None] | None = None, timeout: float | None = None,
             first: float | None = None, between: float | None = None,
             alive: Callable[[], bool] | None = None) -> Answer:
        """The model's answer to *messages* (``POST /v1/chat/completions``, `chat_body`), streamed as `complete`
        decides. With a *schema*, the answer is held to it; a server that answers 400 to it is asked once more for
        plain JSON, and, when that goes through, asked for plain JSON from then on (`schema_refused`: a 400 for another
        reason fails the second request too and changes nothing). Raises as `complete` does."""
        streamed = bool(stream) or on_piece is not None or cancel is not None or on_slow is not None

        def ask(with_schema: dict[str, Any] | None, plain_json: bool) -> Answer:
            body = chat_body(messages, max_tokens=max_tokens, temperature=temperature, seed=seed, schema=with_schema,
                             json_mode=plain_json, stream=streamed, thinking=thinking, sampling=sampling)
            if streamed:
                return self._stream(CHAT_PATH, body, StreamReader(True, CHAT_PATH, on_piece), cancel, on_slow, timeout,
                                    first, between, alive)
            obj, seconds = self._request_timed(CHAT_PATH, body, timeout)
            return chat_answer(obj, elapsed_s=seconds)

        if schema is None or self.schema_refused:
            return ask(None, json_mode or schema is not None)
        try:
            return ask(schema, False)
        except TranslationError as e:
            if not status_is(e, 400):
                raise
        answer = ask(None, True)  # (a 400 comes before any piece: nothing was handed over)
        self.schema_refused = True
        return answer

    def warm(self, prompt: str, *, n_predict: int = WARM_PREDICT, temperature: float = 0.2, seed: int | None = None,
             stop: Iterable[str] = (), sampling: dict[str, Any] | None = None,
             timeout: float = WARM_TIMEOUT) -> Answer:
        """*prompt* computed into the server's prompt cache now (a completion of *n_predict* tokens, ``cache_prompt``),
        not streamed, on this thread's connection, within *timeout*, and never sent again (a server gone is left to the
        next request). Its `Answer`: the counts and the times of the step. Raises `TranslationError`."""
        body = completion_body(prompt, max_tokens=n_predict, temperature=temperature, seed=seed, stop=stop,
                               stream=False, sampling=sampling)
        obj, seconds = self._exchange(COMPLETION_PATH, body, timeout)
        return completion_answer(obj, elapsed_s=seconds)

    # --- the server's state ---------------------------------------------------------------------------------------
    def health(self, timeout: float | None = None) -> str:
        """`HEALTH_OK` when the server is ready (/health 200), `HEALTH_LOADING` while it loads its model (503). On a
        connection of its own; raises `TranslationError` when there is no answer (``ollama.unreachable``,
        ``ollama.timeout``, ...) or another status (``ollama.http_error``)."""
        status, body = self._get_aside(HEALTH_PATH, HEALTH_TIMEOUT if timeout is None else timeout)
        if status == 503:
            return HEALTH_LOADING
        if status >= 300:
            raise self.http_failure(status, body, HEALTH_PATH)
        return HEALTH_OK

    def answers(self, timeout: float | None = None) -> bool:
        """Whether the server answers /health at all (any HTTP status) within *timeout* (default: `ANSWERS_TIMEOUT`),
        on a connection of its own - never this thread's kept one, which a stream may be reading: the look during a
        silence (*alive*, `_Watch`)."""
        try:
            self._get_aside(HEALTH_PATH, ANSWERS_TIMEOUT if timeout is None else timeout)
            return True
        except TranslationError:
            return False

    def props(self, timeout: float | None = None) -> dict[str, Any]:
        """The server's /props (its model's path, its context, ...), on a connection of its own. Raises
        `TranslationError` (`Loading` while it loads)."""
        status, body = self._get_aside(PROPS_PATH, HEALTH_TIMEOUT if timeout is None else timeout)
        if status >= 300:
            raise self.http_failure(status, body, PROPS_PATH)
        return _object_of(body, PROPS_PATH)

    def request(self, path: str, payload: dict[str, Any] | None = None, timeout: float | None = None) -> dict[str, Any]:
        """The server's JSON answer to one request in one piece (GET without *payload*, POST with it), on this thread's
        connection; when it finds no server there, sent once more after `revive`. Raises `TranslationError`."""
        return self._request_timed(path, payload, timeout)[0]

    def close(self) -> None:
        """This thread's connection closed and let go (the next request opens one)."""
        self._drop()

    # --- plumbing -------------------------------------------------------------------------------------------------
    def _revived(self, error: TranslationError, cancel: threading.Event | None = None) -> bool:
        """Whether a request that failed with *error* is worth sending once more: no server was there, and `revive`
        has brought it back. Nothing of an answer has come then (the connection was refused)."""
        return (self.revive is not None and error.message.code == "ollama.unreachable"
                and bool(self.revive(cancel)))

    def _request_timed(self, path: str, payload: dict[str, Any] | None,
                       timeout: float | None) -> tuple[dict[str, Any], float]:
        """`_exchange`; when it finds no server there, sent once more after `_revived`."""
        try:
            return self._exchange(path, payload, timeout)
        except TranslationError as e:
            if not self._revived(e):
                raise
        return self._exchange(path, payload, timeout)

    def _exchange(self, path: str, payload: dict[str, Any] | None,
                  timeout: float | None) -> tuple[dict[str, Any], float]:
        """The server's answer to one request, in one piece, on this thread's connection (`_held`), and the seconds
        from its sending to its end: one the server closed while it was kept is opened anew and the request sent once
        more, nothing of it having been answered (`_stale`)."""
        self._before(path)
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        self._headers(headers)
        limit = timeout or self.timeout
        for _attempt in range(2):
            conn, kept = self._held(limit)
            sent = time.monotonic()
            try:
                conn.response_class = http.client.HTTPResponse
                conn.request("POST" if data is not None else "GET", self._prefix + path, body=data, headers=headers)
                resp = conn.getresponse()
                self._began(path)
                status, body = resp.status, resp.read()
                if resp.will_close:
                    self._drop()
            except (OSError, http.client.HTTPException) as e:
                self._drop()
                if kept and _stale(e):
                    continue  # (kept, and closed by the server: the request never reached it)
                raise self.failure(e, path, limit) from e
            break
        seconds = time.monotonic() - sent
        if status >= 300:
            raise self.http_failure(status, body, path)
        obj = _object_of(body, path)
        if obj.get("error"):
            raise _reported(path, obj["error"])
        return obj, seconds

    def _stream(self, path: str, payload: dict[str, Any], reader: StreamReader,
                cancel: threading.Event | None = None, on_slow: Callable[[float], None] | None = None,
                timeout: float | None = None, first: float | None = None, between: float | None = None,
                alive: Callable[[], bool] | None = None) -> Answer:
        """`_stream_once`; when it finds no server there, sent once more after `_revived` (which *cancel*
        interrupts)."""
        try:
            return self._stream_once(path, payload, reader, cancel, on_slow, timeout, first, between, alive)
        except TranslationError as e:
            if not self._revived(e, cancel):
                if cancel is not None and cancel.is_set():
                    raise Cancelled() from e
                raise
        return self._stream_once(path, payload, reader, cancel, on_slow, timeout, first, between, alive)

    def _stream_once(self, path: str, payload: dict[str, Any], reader: StreamReader,
                     cancel: threading.Event | None = None, on_slow: Callable[[float], None] | None = None,
                     timeout: float | None = None, first: float | None = None, between: float | None = None,
                     alive: Callable[[], bool] | None = None) -> Answer:
        """POST *payload* (``stream: true``) and read the answer as the server sends it (`SseParser`), *reader*
        handing every piece over as it arrives; its `Answer` once it is whole. The answer is waited for in steps of
        `POLL_S` (`_Watch`): once *cancel* is set the connection is closed and `Cancelled` raised; *on_slow*(seconds)
        is called once when nothing has come for ``slow_after`` seconds; it gives up after *timeout* (default: the
        client's) seconds without one (``ollama.timeout``); *first*, *between*, *alive*: the no-answer bounds, past
        which the connection is closed and `NoAnswer` raised. An answer read to its end keeps the connection for the
        next request; any other end closes it, and the server stops writing."""
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        self._before(path)
        data = json.dumps(payload).encode("utf-8")
        headers = self._headers({"Accept": "text/event-stream", "Content-Type": "application/json"})
        timeout = timeout or self.timeout
        for _attempt in range(2):
            watch = _Watch(cancel, on_slow, self.slow_after, timeout, first, between, alive, self.waits)
            conn, kept = self._held(timeout)
            resp: http.client.HTTPResponse | None = None
            whole = False  # the answer read to its end: the connection may be kept for the next request
            began = False  # something of the answer came (the request reached the server)
            sent = time.monotonic()
            try:
                conn.response_class = http.client.HTTPResponse
                conn.request("POST", self._prefix + path, body=data, headers=headers)
                if conn.sock is not None:
                    conn.sock.settimeout(POLL_S)  # the answer is read in short waits (see _Watch)
                conn.response_class = functools.partial(_Response, watch=watch)  # type: ignore[assignment]
                resp = conn.getresponse()
                began = True
                self._began(path)
                if resp.status >= 300:
                    watch.answered()  # (an answer all the same: the server is there)
                    body = resp.read()
                    whole = not resp.will_close
                    raise self.http_failure(resp.status, body, path)
                parser = SseParser()
                ended = False
                while not reader.complete:
                    chunk = resp.read1(READ_SIZE)
                    if cancel is not None and cancel.is_set():
                        raise Cancelled()
                    events = parser.end() if not chunk else parser.feed(chunk)
                    for kind, text in events:
                        watch.answered()
                        reader.event(kind, text)
                    if not chunk:
                        ended = True
                        reader.ended()
                        break
                if not ended:  # the end of the chunked answer read, so that the connection is clean for the next
                    watch.timeout = min(timeout, TAIL_WAIT_S)  # request (not waited for long: closed then)
                    watch.first = watch.between = watch.alive = None  # (the answer is whole: no no-answer now)
                    try:
                        resp.read()
                        ended = True
                    except (OSError, http.client.HTTPException, Cancelled):
                        ended = False
                whole = ended and not resp.will_close
            except UnicodeDecodeError as e:
                raise TranslationError(Message("ollama.bad_json", path=path)) from e
            except (OSError, http.client.HTTPException) as e:
                if cancel is not None and cancel.is_set():
                    raise Cancelled() from e
                if kept and not began and _stale(e):
                    self._drop()
                    continue  # (kept, and closed by the server: the request never reached it)
                raise self.failure(e, path, timeout) from e
            finally:
                watch.close()
                if resp is not None:
                    resp.close()
                if whole and conn.sock is not None:
                    conn.response_class = http.client.HTTPResponse
                    conn.sock.settimeout(self.timeout)
                else:
                    self._drop()  # on a cancel: the connection goes, and the server stops the task
            return reader.answer(time.monotonic() - sent)
        # (not reached: only a kept connection is tried again, and the second try is on a new one)
        raise TranslationError(Message("ollama.connection_failed", url=self.base))

    def _get_aside(self, path: str, timeout: float) -> tuple[int, bytes]:
        """(status, body) of a GET of *path* on a connection of its own, closed after it, within *timeout*. Raises
        `TranslationError` when nothing answers."""
        conn = self._connection()
        conn.timeout = timeout
        try:
            conn.request("GET", self._prefix + path, headers=self._headers({"Accept": "application/json"}))
            resp = conn.getresponse()
            return resp.status, resp.read()
        except (OSError, http.client.HTTPException) as e:
            raise self.failure(e, path, timeout) from e
        finally:
            try:
                conn.close()
            except Exception:  # noqa: BLE001 - a connection that will not close is let go all the same
                pass

    def _held(self, timeout: float) -> tuple[http.client.HTTPConnection, bool]:
        """This thread's connection to the server, with *timeout* for each wait on it, and whether it was kept from an
        earlier request (a new one connects with the request). One whose socket says the server closed it (it can be
        read from while no answer is due: its end) is let go first. Never shared between threads."""
        conn = getattr(self._local, "conn", None)
        if conn is not None and (conn.host, conn.port) != (self._host, self._port):
            self._drop()  # (kept to a server the client no longer points at: `set_url`)
            conn = None
        if conn is not None and conn.sock is not None and _closed_by_peer(conn.sock):
            self._drop()
            conn = None
        kept = conn is not None and conn.sock is not None
        if conn is None:
            conn = self._local.conn = self._connection()
        conn.timeout = timeout
        if conn.sock is not None:
            conn.sock.settimeout(timeout)
        return conn, kept

    def _drop(self) -> None:
        """This thread's connection closed and let go (after an error, a cancel, or a server that closes it)."""
        conn = getattr(self._local, "conn", None)
        self._local.conn = None
        if conn is not None:
            try:
                conn.close()
            except Exception:  # noqa: BLE001 - a connection that will not close is let go all the same
                pass

    def _connection(self) -> http.client.HTTPConnection:
        cls = http.client.HTTPSConnection if self._scheme == "https" else http.client.HTTPConnection
        return cls(self._host, self._port, timeout=self.timeout)

    def _before(self, path: str) -> None:
        hook = self.before_request
        if hook is not None:
            try:
                hook(path)
            except Exception:  # noqa: BLE001 - the request goes all the same
                pass

    def _began(self, path: str) -> None:
        hook = self.answer_began
        if hook is not None:
            try:
                hook(self.base, path)
            except Exception:  # noqa: BLE001 - the answer is read all the same
                pass

    def failure(self, e: BaseException, path: str, timeout: float) -> TranslationError:
        """What went wrong with a request, as the TranslationError to raise (never with the operating system's own
        error text, which is in the system's language)."""
        if isinstance(e, TimeoutError):
            return TranslationError(Message("ollama.timeout", seconds=float(timeout)))
        if isinstance(e, (ConnectionRefusedError, socket.gaierror)):
            return TranslationError(Message("ollama.unreachable", url=self.base))
        # reset, closed, or a body cut short: a server that ended
        return TranslationError(Message("ollama.connection_failed", url=self.base))

    def http_failure(self, status: int, body: bytes, path: str) -> TranslationError:
        """An answer with an error status: 503, the model still loading (`Loading`), or what the server says."""
        if status == 503:
            return Loading(self.model)
        return TranslationError(Message("ollama.http_error", status=int(status), path=path,
                                        detail=error_detail(body)))


def _object_of(body: bytes, path: str) -> dict[str, Any]:
    """The JSON object of an answer's *body*; ``ollama.bad_json`` for anything else."""
    try:
        obj = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise TranslationError(Message("ollama.bad_json", path=path)) from e
    if not isinstance(obj, dict):
        raise TranslationError(Message("ollama.bad_json", path=path))
    return obj


def _stale(e: BaseException) -> bool:
    """Whether *e*, met on a connection kept from an earlier request before anything of the answer came, says that
    the server had closed it meanwhile (its idle close, a restart): the request is sent once more on a new one."""
    return isinstance(e, (http.client.RemoteDisconnected, http.client.CannotSendRequest, http.client.BadStatusLine,
                          ConnectionResetError, ConnectionAbortedError, BrokenPipeError))


def _closed_by_peer(sock: socket.socket) -> bool:
    """Whether a kept connection's socket can be read from while no answer is due: the server closed it (or broke
    it). Never waits."""
    try:
        readable, _w, _x = select.select([sock], [], [], 0)
    except (OSError, ValueError):
        return True
    return bool(readable)


# --- an answer that does not come ------------------------------------------------------------------------------------
class Waits:
    """The seconds the streamed requests waited for their first event in a row, none coming (`NoAnswer`): the time
    while one at least waits for it, over every request since the last byte of any - a reader who turns every few
    seconds cancels each request before its own bound, and the server that takes them and answers none is found all
    the same -, the time with none waiting not counted. Back to nothing at any answer of any request (`came`), and when
    the count was served (`clear`: a request ended as no answer, a server started again). One for a client, shared by
    its threads: a translator's requests share their client's (`ChatTranslator._waits`)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._banked = 0.0  # the seconds of the requests that ended without an answer since the last one
        self._since: float | None = None  # since when one request at least waits for its first event
        self._waiting = 0  # the requests waiting for their first event

    def begin(self) -> None:
        """A request waits for its first event from now on."""
        with self._lock:
            if self._waiting == 0:
                self._since = time.monotonic()
            self._waiting += 1

    def end(self) -> None:
        """A request that waited for its first event ended without one (cancelled, failed, ended as no answer)."""
        with self._lock:
            self._waiting = max(0, self._waiting - 1)
            if self._waiting == 0 and self._since is not None:
                self._banked += time.monotonic() - self._since
                self._since = None

    def came(self, first: bool = False) -> None:
        """Something of an answer came (*first*: the first event of a request that waited for it): from nothing
        again."""
        with self._lock:
            if first:
                self._waiting = max(0, self._waiting - 1)
            self._banked = 0.0
            self._since = time.monotonic() if self._waiting else None

    def clear(self) -> None:
        """The count served: from nothing again."""
        self.came()

    def waited(self) -> float:
        """The seconds counted so far."""
        with self._lock:
            return self._banked + (time.monotonic() - self._since if self._since is not None else 0.0)


class _Watch:
    """Reads a streamed answer in short waits: between them it looks at the cancel event, tells once when nothing
    has come for *slow_after* seconds, and gives up (a timeout) after *timeout* seconds without anything. The answer
    begins with its first event (`answered`, which the stream's reader calls), not with its headers or a comment; the
    clock runs from the request's sending until then, and from the last byte after. The no-answer bounds: *first*, the
    seconds until the first event - counted with *waits* over the requests in a row that got none (`Waits`), or this
    request's alone without -, and *between*, those the stream may be silent once it began - past either it raises
    `NoAnswer` (None: *timeout* alone); *alive* asked every `ALIVE_EVERY_S` while nothing comes whether the server
    answers at all, and silent `ALIVE_MISSES` times in a row, `NoAnswer` (*ps_silent*). `close` once the request
    ended."""

    def __init__(self, cancel: threading.Event | None, on_slow: Callable[[float], None] | None,
                 slow_after: float, timeout: float, first: float | None = None, between: float | None = None,
                 alive: Callable[[], bool] | None = None, waits: Waits | None = None):
        self.cancel = cancel
        self.on_slow = on_slow
        self.slow_after = slow_after
        self.timeout = timeout
        self.first, self.between, self.alive = first, between, alive
        self.last = time.monotonic()  # when the request was sent, then when the last bytes came after its first event
        self.slow_told = False
        self.began = False  # the answer's first event came
        self.asked = self.last  # (when *alive* was asked last)
        self.misses = 0
        self.waits = waits
        self.waiting = waits is not None and first is not None  # counted in *waits* until its first event
        if self.waiting:
            waits.begin()  # type: ignore[union-attr]

    def answered(self) -> None:
        """The answer began (an event, or a status that is an error): the bound of a stream that began applies from
        now on, and the wait for a first event is over (`Waits.came`)."""
        if self.began:
            return
        self.began = True
        self.last = time.monotonic()
        if self.waits is not None:
            self.waits.came(self.waiting)
            self.waiting = False

    def close(self) -> None:
        """The request ended: one that still waited for its first event is counted no more (`Waits.end`)."""
        if self.waiting:
            self.waiting = False
            self.waits.end()  # type: ignore[union-attr]

    def receive(self, sock: socket.socket, buffer: Any) -> int:
        while True:
            if self.cancel is not None and self.cancel.is_set():
                raise Cancelled()
            try:
                n = sock.recv_into(buffer)
            except TimeoutError:  # a short wait ended without a byte
                now = time.monotonic()
                waited = now - self.last
                if self.began:
                    if self.between is not None and waited >= self.between:
                        raise NoAnswer(waited, True) from None
                elif self.first is not None:
                    silent = self.waits.waited() if self.waiting else waited  # type: ignore[union-attr]
                    if silent >= self.first:
                        raise NoAnswer(silent, False, load=self.alive is not None) from None
                if waited >= self.timeout:
                    raise
                if self.alive is not None and now - self.asked >= ALIVE_EVERY_S:
                    self.misses = 0 if self.alive() else self.misses + 1
                    self.asked = time.monotonic()
                    if self.misses >= ALIVE_MISSES:
                        raise NoAnswer(time.monotonic() - self.last, self.began, ps_silent=True) from None
                if self.on_slow is not None and not self.slow_told and waited >= self.slow_after:
                    self.slow_told = True
                    try:
                        self.on_slow(waited)
                    except Exception:  # noqa: BLE001 - whoever listens must not end the request
                        pass
                continue
            if n > 0 and self.began:  # (before the first event - the headers - nothing counts as the answer)
                self.last = time.monotonic()
                if self.waits is not None:
                    self.waits.came()
            return n


class _Reader(io.RawIOBase):
    """The bytes of a response as `_Watch` receives them. It holds the reader http.client opened on the socket, so
    that the socket lives as long as the response (closing this closes that)."""

    def __init__(self, held: Any, sock: socket.socket, watch: _Watch):
        super().__init__()
        self._held = held
        self._sock = sock
        self._watch = watch

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any) -> int:
        return self._watch.receive(self._sock, buffer)

    def close(self) -> None:
        if not self.closed:
            try:
                self._held.close()
            finally:
                super().close()


class _Response(http.client.HTTPResponse):
    """An HTTP response read through `_Reader`: cancellable while it waits for every byte, headers included."""

    def __init__(self, sock: socket.socket, *args: Any, watch: _Watch, **kwargs: Any):
        super().__init__(sock, *args, **kwargs)
        self.fp = io.BufferedReader(_Reader(self.fp, sock, watch))
