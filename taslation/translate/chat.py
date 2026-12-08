"""Translation through the chat completion of the translation engine TASlation starts (`taslation.llama_server`).

The only network peer TASlation ever has: a llama.cpp server on this computer's loopback address, started by
TASlation itself for the one model it serves (`llama_server.Engine` serving a `llama_server.Launch`), on a port of its
own that changes at each start, with a key of its own that every request carries. After every start the client
(`taslation.translate.llama_http.Client`) is pointed at the new port and the network guard follows it
(`taslation.netguard.follow_port`: a request to any other port is refused). The client refuses any address that is not
a loopback one, talks to it over ``http.client`` straight to that address (no proxy is ever involved), with one
connection kept per thread that talks to it (a new one costs ~15 ms; one the server closed meanwhile is opened again
and the request sent once more, nothing of it answered), and the network guard independently blocks everything else.

Requests are page- or chunk-sized: all bubbles of the pages in question go to
the model together, in reading order, with the reader's series sheet (names,
terms, honorifics: the prompt's "translator's notes"), the previous translations
and the upcoming bubbles as context, so pronouns, running jokes and names stay
coherent. The model answers in JSON - held to `RESPONSE_SCHEMA` by the server (``response_format`` with the schema;
a server that answers 400 to it is asked for plain JSON from then on: `llama_http.Client.chat`), its thinking off
(``chat_template_kwargs.enable_thinking`` false: measured on the engine with Qwen3.5 4B, 2026-12-02, no thinking text
and every line placed) - and the reply is matched back to bubbles by id. A bubble's reader-made facts go with it
(speaker, kind, continues, note, room); the subject the reader chose for a line Japanese leaves it out of
(`taslation.subjects`) is written into that bubble's "ja" (私は, あなたは, ...), as the PLaMo translator writes it into
its line, the earlier and later bubbles as read. It does nothing but translate: no notes of
its own, no review, no shortening, no alternatives (removed 2026-11-06, so that it does what the PLaMo translator
does, `taslation.translate.plamo`). Every request carries the model's sampling (`models.SAMPLING`: Ollama's defaults,
which the requests had before).

This is the translator for the target languages PLaMo cannot write (Brazilian Portuguese, Turkish:
`taslation.translate.models`) and for Qwen chosen by hand (``translator_model``). Its ``name`` is "ollama", the name
it had while Ollama served the models: the lines kept for reuse are filed under the translator's name, the model's id
and the language (`taslation.linememo`), and another name would find none of those kept so far.

A page for the window is asked for in the same single request, but the reply
is read as the model writes it (streamed, Server-Sent Events): ``ItemStream`` follows the
JSON piece by piece and hands over each bubble's translation the moment its
object is complete, so the bubbles fill in while the model is still writing.
The whole reply is still parsed at the end, and that is what counts.

A request given a ``cancel`` event or an ``on_slow`` callback is streamed too, and
read in short waits (``POLL_S``): once the event is set the connection is closed
(the server then stops generating) and `Cancelled` is raised; when nothing has come
for ``slow_after`` seconds, ``on_slow(seconds)`` is called once. What goes wrong is a `TranslationError` whose
``.message`` is a `taslation.messages.Message` (``ollama.unreachable``, ``ollama.timeout``, a model not installed:
``translator.model_missing`` for a model the target language chose (``auto_model``), else ``ollama.model_missing``;
no engine installed: ``health.ollama_not_installed``; an engine that would not start: ``health.ollama_no_answer``, ...);
its English text never carries the operating system's own (localised) error text, nor any text of the book.

A streamed request that gets no answer (`NoAnswer`: no first event within `NO_ANSWER_S`, or `NO_ANSWER_TIMES` the
time its prompt is expected to take when that is longer, `_no_answer_after`; or a stream silent `NO_ANSWER_S` once it
began; a stream that is still writing is left alone; the wait for a first event is counted over the requests in a row
that got none - a reader who turns every few seconds cancels each before its own bound -, the time with none under way
left out, and any event of any request to the model starts it again, `llama_http.Waits`) is ended: its connection
closed (the server then stops the task), what the client knew of the server's state made unsure, and the window told
once per incident (``ollama.no_answer``, through `on_status`, whichever thread asked: the page on show's job, the
backlog - the window says what a request of the backlog's tells in its status line only, never as the page on show's
(`backlog.in_step`)). The backlog's requests are counted as any: a turn that stops one keeps what it waited. The same
request is asked once more on a new connection after one look at the server (``GET /health`` on a connection of its
own, `llama_http.Client.answers`; `_answer`, `_after_silence`). No answer a second time in the incident (until an
answer comes), or the server silent: the server is stopped and started again (``restart``, by default the engine's,
`Engine.restart`: at most once in ten minutes, said as ``ollama.restarting`` once the restart is under way), and the
request asked again - once; else, or after that, the request ends with ``ollama.not_answering`` (the translation
program on this computer does not answer: restart it, then F5) and ``silent`` names the incident until the next answer
of any request (the backlog pauses meanwhile; ``endings`` counts such ends). Nothing asks for ever: each request makes
one restart at most and the incident's second silence ends it. A warming step (`plamo.PlamoTranslator.warm_prefix`)
that times out counts as a silence of the incident and is not asked again: the next request is. Requests made in one
piece (no cancel, no slow note: the commands and the tools) keep ``timeout``. The log names each incident - which
request (its thread), how long, what was done - and never a line.

The model is in memory while its server runs. `ensure_loaded`, before every request, has the engine serve this
translator's launch (`Engine.serve`: the server reused, joined, or started - ``ollama.loading``, then
``ollama.loaded``; a start takes 2 to 5 s with the file in the disk cache, 16 s from a cold disk, measured 2026-12-02,
and `llama_server.LOAD_WAIT_S` bounds it); nothing is asked while the engine serves it and an answer came within
`PS_RECHECK_S` (half the ``keep_alive`` when that is shorter), else one look at /health. The window starts it at its
start, while the OCR model loads (``load_model_at_start``, `ensure_loaded` with *quiet*); the commands and a window
with the setting off leave it to the first request that wants it (a page in the cache sends no request, so reading the
cache never starts it). ``keep_alive`` (``translator_keep_alive``) is the engine's idle timer (`Engine.keep`): the
server stops after so long without a request (never during one: `Engine.busy`), and the next request starts it again;
`release` stops it at once - the end of a command, another model, the window's close -; ``"-1"`` keeps it for good
(`never_unloads`: started at the start, before the OCR model, never released). `release_now` stops it whatever
``keep_alive`` says.

Every request to the model (`_chat`, PLaMo's `_generate`) runs within `taslation.ocr.place.translating`, a streamed
one to its end: the OCR readers on the GPU stay there meanwhile (19 to 39 ms a crop through the requests with their
CUDA graphs, 23 to 47 without, against 182 to 487 on the CPU), but one without its graphs where the start was short of
room and went on all the same reads on the CPU then, for its many small steps wait on a card past its memory (0.7 s a
crop instead of 0.13: `place.plain_beside_requests`).

The engine runs the model all on the GPU or all on the processor (`gpu_share`: 1.0 or 0.0). A GPU the engine was found
unable to use (`llama_server.gpu_unusable`: the engine then serves the model on the processor for the session) is said
once (``ollama.gpu_unusable``).
"""

from __future__ import annotations

import contextlib
import json
import logging
import re
import threading
import time
from typing import Any, Callable, Iterator, Sequence

from .. import analysis
from .. import llama_server
from ..messages import Cancelled, Message
from ..ocr import place as ocr_place
from ..speakers import for_model, is_unnamed
from ..subjects import of as subject_of
from ..subjects import written
from .base import HINT_FOLLOWS, TranslationError
from .llama_http import Answer, Client, NoAnswer, status_is

__all__ = ["ChatTranslator", "NoAnswer"]

LOG = logging.getLogger(__name__)

POLL_S = 0.1  # how often a call that waits for another thread's start looks at its cancel event
# How long the engine keeps the model after a request (Settings.translator_keep_alive). Long enough for a reader on
# untranslated pages, who needs it once or twice a minute, to pay for one start only, and for a pause of a few
# minutes; short enough that a reader who has gone on to cached pages soon has the GPU memory back. It was Ollama's
# own default too.
KEEP_ALIVE = "5m"
# A model that answered a request or was served this many seconds ago at most (and less than half its keep_alive)
# counts as served: `ensure_loaded` looks at the server only when it is older than that, or after a request failed
PS_RECHECK_S = 30.0
# A streamed request that gets no answer (`NoAnswer`, see the module's docstring): no first event within NO_ANSWER_S -
# or NO_ANSWER_TIMES the time its prompt is expected to take, when that is longer (`_no_answer_after`) - or a stream
# silent NO_ANSWER_S once it began; NO_ANSWER_CPU_S for either on the processor where the expected time is not known.
# Measured under Ollama on the development machine (2026-11-20/21): a page request's first byte 0.07 to 3.2 s on the
# GPU, a whole prompt 10 to 13 s on the processor alone
NO_ANSWER_S = 30.0
NO_ANSWER_CPU_S = 60.0
NO_ANSWER_TIMES = 3.0
UNSERVED_URL = "http://127.0.0.1:9"  # the client's address until the engine serves (no request goes before it)
_SECONDS_RE = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)")
_DURATION_RE = re.compile(r"[-+]?(?:(?:\d+(?:\.\d*)?|\.\d+)(?:ns|us|µs|μs|ms|s|m|h))+")  # as Go writes a duration
_gpu_told = threading.Event()  # ``ollama.gpu_unusable`` said in this session


def keep_alive_value(value: Any) -> int | float | str:
    """*value* (``translator_keep_alive``: "30m", "-1", 600, ...) checked and kept as written before (Ollama's
    ``keep_alive``, whose format the setting keeps): a duration as Go writes one ("30m", "1h30m", "90s", "-1m") as it
    is; a number of seconds - also one written as a string, such as "-1" (never stops) or "0" (stops after each
    request) - as a number. ValueError for anything else."""
    if isinstance(value, bool):
        raise ValueError(f"not a keep_alive: {value!r}")
    if isinstance(value, (int, float)):
        return value
    text = str(value).strip()
    if _SECONDS_RE.fullmatch(text):
        number = float(text)
        return int(number) if number.is_integer() else number
    if _DURATION_RE.fullmatch(text):
        return text
    raise ValueError(f"not a keep_alive: {value!r} (a duration such as \"30m\" or \"2h\", or seconds such as \"-1\")")


def never_unloads(value: Any) -> bool:
    """Whether a ``keep_alive`` (as `keep_alive_value` takes it) keeps the model for good: a negative number or
    duration."""
    kept = keep_alive_value(value)
    return kept.startswith("-") if isinstance(kept, str) else kept < 0


def unloads_at_once(value: Any) -> bool:
    """Whether a ``keep_alive`` stops the engine after every request: nothing started beforehand would be there for
    the next one."""
    kept = keep_alive_value(value)
    return not any(c in "123456789" for c in kept) if isinstance(kept, str) else kept == 0


_UNIT_SECONDS = {"ns": 1e-9, "us": 1e-6, "µs": 1e-6, "μs": 1e-6, "ms": 1e-3, "s": 1.0, "m": 60.0, "h": 3600.0}
_PART_RE = re.compile(r"(\d+(?:\.\d*)?|\.\d+)(ns|us|µs|μs|ms|s|m|h)")


def keep_alive_seconds(value: Any) -> float:
    """How long a ``keep_alive`` keeps the model after a request, in seconds: ``inf`` for one that keeps it for good,
    0 for one that stops it at once."""
    kept = keep_alive_value(value)
    if never_unloads(kept):
        return float("inf")
    if not isinstance(kept, str):
        return float(kept)
    return sum(float(n) * _UNIT_SECONDS[unit] for n, unit in _PART_RE.findall(kept))


def loaded_message(model: str, seconds: float) -> Message:
    """What is said once the engine serves *model* (``ollama.loaded``: its start took *seconds*)."""
    return Message("ollama.loaded", model=str(model), seconds=round(float(seconds), 1))


def http_status_is(error: TranslationError, status: int) -> bool:
    """Whether a request failed with this HTTP status (`llama_http.status_is`)."""
    return status_is(error, status)


def _start_again(on_text: Callable[[str], None] | None) -> None:
    """A handler of an answer's pieces that can start again (`ItemStream.feed`: its object's ``reset``) made to, before
    the request is asked once more."""
    reset = getattr(getattr(on_text, "__self__", None), "reset", None)
    if callable(reset):
        reset()


def failed_message(error: llama_server.EngineFailed, model: str, auto_model: Any = None,
                   target_language: str = "") -> Message:
    """What a request says when the engine could not serve its model (*error*): the model's file not installed
    (``translator.model_missing`` for a model the target language chose, *auto_model*, else ``ollama.model_missing``),
    no engine installed (``health.ollama_not_installed``), one that could not start for a library of the system's
    missing (``health.engine_library_missing`` {library}: Linux and the BSDs), or one that did not start or answer
    (``health.ollama_no_answer``)."""
    if error.code == llama_server.CODE_NO_MODEL:
        if auto_model is not None:
            from .models import missing_message

            return missing_message(auto_model, target_language)
        return Message("ollama.model_missing", model=str(model))
    if error.code == llama_server.CODE_NO_ENGINE:
        return Message("health.ollama_not_installed")
    if error.code == llama_server.CODE_NO_LIBRARY:
        return Message("health.engine_library_missing", library=str(error.detail))
    return Message("health.ollama_no_answer")


RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "translations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"id": {"type": "integer"}, "text": {"type": "string"}},
                "required": ["id", "text"],
            },
        }
    },
    "required": ["translations"],
}

SYSTEM_PROMPT = """You are a professional manga translator working from Japanese into {language}.
You receive the speech bubbles of consecutive manga pages as JSON, in reading order (right to left, top to bottom), sometimes with translator's notes, the previous translations and the bubbles that come next.
Translate each bubble into natural, concise {language} that fits a speech bubble and reads as one continuous conversation.

Rules:
- Write {language} in its own normal script and spelling; never romanize or transliterate the whole line.
- Follow the translator's notes and the glossary for character names, terms and tone; keep names consistent with the earlier translations.
- Keep character names as names (transcribe them the way {language} normally writes Japanese names); do not translate names.
- Use the surrounding bubbles to resolve who is speaking to whom, omitted subjects and pronouns, and callbacks to earlier lines.
- A bubble may carry reader-made facts: "speaker" (who says it: keep that character's voice and gender), "kind" (speech, thought, shout, narration, sfx, handwritten: match the style), "continues" (its sentence goes on in the next bubble: translate the two as one sentence split at the same point) and "note" (a remark to follow). Trust them.
- A bubble may carry "room": the number of characters, spaces included, it has space for at a readable size. Stay within it by being concise (short words, contractions, no filler), never by dropping meaning.
- Keep the register and emotion: casual stays casual, polite stays polite, shouting stays short and loud.
- Keep ellipses, "!?" style punctuation and trailing sounds (e.g. "...", "!!").
- Sound effects become a short onomatopoeia (e.g. "BANG", "THUD").
- OCR noise happens: if a bubble is garbled beyond meaning, return an empty string for it; never copy the Japanese.
- No explanations outside the JSON, no alternatives, no honorific glossaries.
Respond with JSON only: {{"translations": [{{"id": 1, "text": "..."}}, ...]}} with exactly one entry per input id."""

REQUEST_TERMS_HEADING = "Names and terms in these bubbles that the notes above leave out (follow these renderings):"

_THINK_RE = re.compile(r"<think>.*?</think>", re.S)


class ChatTranslator:
    # "ollama", the name of the translator while Ollama served the models, kept: the lines kept for reuse are filed
    # under the translator's name, the model's id and the language (`taslation.linememo`'s scope), and another name
    # would find none of the lines kept so far
    name = "ollama"
    hint_support = HINT_FOLLOWS  # a region's hint goes with its bubble as "note" (`build_messages`)
    uses_room = True  # a bubble's room goes with it as "room" (`build_messages`): measured before the request

    def __init__(
        self,
        url: str | None = None,
        model: str = "qwen3.5:4b",
        timeout: float = 900.0,
        temperature: float = 0.2,
        num_ctx: int = 16384,
        target_language: str = "English",
        slow_after: float = 20.0,
        keep_alive: Any = KEEP_ALIVE,
        seed: int | None = None,
        engine: Any = None,
        launch: Any = None,
        sampling: dict[str, Any] | None = None,
    ):
        """*engine* (a `llama_server.Engine`) serves *launch* (a `llama_server.Launch`) for the requests: every one
        makes sure of it first (`ensure_loaded`), and the client follows the server's address and key. Without an
        engine the requests go to a server already running at *url* (the tests' fake one): nothing is started then."""
        self.engine = engine
        self.launch = launch
        start = url or (engine.url if engine is not None and engine.url else UNSERVED_URL)
        self.client = Client(start, timeout, slow_after, model,
                             api_key=engine.api_key if engine is not None and url is None else None)
        self.client.revive = self._revive_server
        self.client.before_request = self._before_request
        self.client.answer_began = self._answer_began
        self._waits = self.client.waits  # the seconds the requests waited for a first event in a row
        self.model = model
        self.timeout = timeout
        self.slow_after = slow_after  # seconds without a word from the server before on_slow is called
        self.temperature = temperature
        self.num_ctx = num_ctx  # (the server's context is its launch's: `models.make_translator`)
        # the sampling seed for every request; None (the app): none is sent and every answer is a fresh draw. The
        # evaluation tools fix it so that two runs of the same prompts agree
        self.seed = seed
        self.sampling: dict[str, Any] = dict(sampling) if sampling is not None else _sampling_of(model)
        self.target_language = target_language
        self.keep_alive = keep_alive_value(keep_alive)  # the engine's idle timer (`Engine.keep`)
        # brings the server back when a request finds it gone: given the request's cancel event, True when it answers
        # again; None: the engine's own (`Engine.revive`), or, without an engine, a request that finds none fails
        self.revive: Callable[[threading.Event | None], bool] | None = None
        # the server stopped and started again when a request got no answer twice, or the server was silent (given the
        # request's cancel event and on_restarting): True when it answers again, False when it did not come back (or
        # was started again within ten minutes), None when there is nothing to restart; None: the engine's own
        # (`Engine.restart`)
        self.restart: Callable[..., bool | None] | None = None
        # the incident under way (a request got no answer, and none answered since: `_after_silence`), its number and
        # its silences; ``silent``: the number of the incident a request was ended in with ``ollama.not_answering``,
        # 0 once an answer came (`_answered`) - what the backlog pauses for (`backlog.Backlog.tick`)
        self._incident: dict[str, int] | None = None
        self._incidents = 0
        self.silent = 0
        self.endings = 0  # (the requests ended so, all told: a pause the reader lifted comes back at the next one)
        self._incident_lock = threading.Lock()
        # told about a start as a Message: ``ollama.loading``, ``ollama.loaded``, ``ollama.gpu_unusable``
        self.on_status: Callable[[Message], Any] | None = None
        self._served = False  # the engine served this translator's launch for it (what `release` stops)
        self._loading = threading.Lock()  # one `ensure_loaded` at a time: another waits, then finds it served
        self._quietly = False  # the `ensure_loaded` under way tells nothing (the window's load at the start)
        self.last_stats: dict[str, Any] = {}
        # the known model (`models.TranslatorModel`) the target language chose for this translator (`make_translator`
        # with ``translator_model = "auto"``), None for a model set by hand: a model not installed is then said as
        # ``translator.model_missing``, the language's model to install
        self.auto_model: Any = None
        # the size in bytes the launch's model file must have (`models.TranslatorModel.size_bytes`, set by
        # `models.make_translator`): a file cut short by a download that stopped, or another revision's, is taken for
        # a model not installed - never started, so that a server ending on it is not taken for a GPU that fails
        # (`llama_server`). None: any file that is there
        self.model_size: int | None = None
        # (model, until): the model answered a request or was served lately, so that `ensure_loaded` does not look at
        # the server before every request (`PS_RECHECK_S`)
        self._fresh: tuple[str, float] = ("", 0.0)

    @property
    def base(self) -> str:
        """The address of the server the requests go to now."""
        return self.client.base

    # --- the engine ---------------------------------------------------------------------------------------------
    def _sync(self) -> None:
        """The client pointed at the server the engine serves now (its port and its key change at each start), the
        network guard following that port (`netguard.follow_port`), and the engine's idle timer set to ``keep_alive``.
        Nothing without an engine, or while it serves none."""
        engine = self.engine
        if engine is None or not engine.url:
            return
        from .. import netguard

        self.client.set_url(engine.url, engine.api_key)
        netguard.follow_port(engine.port)
        seconds = keep_alive_seconds(self.keep_alive)
        engine.keep(None if seconds == float("inf") else seconds)

    def _busy(self) -> Any:
        """The engine's `busy` for a request (nothing without an engine)."""
        return self.engine.busy() if self.engine is not None else contextlib.nullcontext()

    def asking_behind(self) -> Any:
        """(a step of the backlog's) What this thread asks meanwhile is work behind the reader: the engine computes it
        one class below its own (`Engine.asking_behind`); nothing without an engine."""
        return self.engine.asking_behind() if self.engine is not None else contextlib.nullcontext()

    def _before_request(self, path: str) -> None:
        engine = self.engine
        if engine is not None:
            engine.touch()
            engine.before_request()

    def _answer_began(self, url: str, path: str) -> None:
        engine = self.engine
        if engine is not None:
            engine.after_answer()

    def _revive_server(self, cancel: threading.Event | None = None) -> bool:
        """(the client: a request found no server there) Brought back by the ``revive`` hook, else by the engine
        (`Engine.revive`: started again, one try a minute at most after a failed one); True when it answers, the
        client then pointed at it."""
        hook = self.revive
        try:
            if hook is not None:
                done = bool(hook(cancel))
            elif self.engine is not None:
                done = bool(self.engine.revive(cancel))
            else:
                return False
        except Exception:  # noqa: BLE001 - a request that finds none fails as it would have
            LOG.exception("the translation engine could not be brought back")
            return False
        if done:
            self._sync()
            self._started()
        return done

    def _started(self) -> None:
        """A server was started for this translator (or brought back): what it may hold is nothing (PLaMo's
        `_held_now`)."""

    def _tell_gpu(self) -> None:
        """``ollama.gpu_unusable`` said once in the session when this translator's launch asked for the GPU and the
        engine was found unable to use it (`llama_server.gpu_unusable`)."""
        if self.launch is None or not self.launch.gpu or llama_server.gpu_unusable() is None or _gpu_told.is_set():
            return
        _gpu_told.set()
        self._say(Message("ollama.gpu_unusable"))

    def ping(self) -> bool:
        """Whether the translator can be asked: the engine serves its model (started if need be) and the server
        answers. Never raises."""
        try:
            self.ensure_loaded()
            return self.client.answers()
        except (TranslationError, Cancelled):
            return False

    def version(self) -> str:
        """The server's version: not known without running the program for it (""; the tools' records)."""
        return ""

    def has_model(self, name: str | None = None) -> bool:
        """Whether *name* (default: the translator's model) is this translator's model and its file is installed (the
        launch's file is there; a translator without an engine: the server it was given has it)."""
        if name and name != self.model:
            return False
        if self.launch is not None:
            return self.launch.model.is_file()
        return True

    def _say(self, message: Message) -> None:
        if self.on_status is not None:
            try:
                self.on_status(message)
            except Exception:  # noqa: BLE001 - whoever listens must not end the request
                pass

    def warm_up(self, model: str | None = None, keep_alive: Any = None, timeout: float | None = None,
                cancel: threading.Event | None = None, on_slow: Callable[[float], None] | None = None) -> float:
        """The engine made to serve this translator's model now (`ensure_loaded`, quietly); the seconds it took (the
        start, when none was served; a few hundredths when it was). Raises `TranslationError` as a request does.
        *model* and *keep_alive* are the translator's (the engine serves its launch, and keeps it as ``keep_alive``
        says)."""
        start = time.monotonic()
        self.ensure_loaded(cancel, on_slow, quiet=True)
        return time.monotonic() - start

    def has_loaded(self, model: str | None = None, for_good: bool = False) -> bool:
        """Whether the engine serves this translator's model now (its process runs; nothing asked) and, with
        *for_good*, keeps it for good (``keep_alive`` "-1"). False without an engine."""
        if self.engine is None or self.launch is None or (model and model != self.model):
            return False
        return self.engine.serving(self.launch) and (not for_good or never_unloads(self.keep_alive))

    def gpu_share(self, model: str | None = None) -> float | None:
        """How much of the model served is on the GPU: 1.0 (every layer), 0.0 (the processor: asked for, or the GPU
        found missing or unusable); None when the engine serves it not (or there is none)."""
        if self.engine is None or self.launch is None or (model and model != self.model):
            return None
        if not self.engine.serving(self.launch):
            return None
        setup = self.engine.setup()
        if setup is None:
            return None
        return 1.0 if setup.gpu and not setup.gpu_missing else 0.0

    def ensure_loaded(self, cancel: threading.Event | None = None,
                      on_slow: Callable[[float], None] | None = None, quiet: bool = False) -> None:
        """The engine serving this translator's model before a request is sent (see the module's docstring): nothing
        asked while it serves it and an answer came lately; else `Engine.serve`, which reuses, joins or starts it.
        A start that fails raises `TranslationError` (`failed_message`); Stop raises `Cancelled`. One at a time: a
        call while another starts it (the page's model loaded ahead while the page is read, `pipeline.LoadAhead`)
        waits for it - Stop ends the wait - and then finds it served. A call that waits gets its slow note (*on_slow*)
        after ``slow_after`` seconds, as a start does. Nothing without an engine (a server someone else runs).

        *quiet* (the window's load at the start, ``load_model_at_start``): the start is not told (``ollama.loading``,
        ``ollama.loaded``); a call that comes to wait for it tells the start as its own, from when it began to wait to
        when the model is there."""
        engine, launch = self.engine, self.launch
        if engine is None or launch is None:
            return
        held, until = self._fresh
        if held == self.model and time.monotonic() < until and engine.serving(launch):
            if self.client.base != (engine.url or "").rstrip("/"):
                self._sync()  # (another translator of the engine's had it start again: another port)
            return
        began, told, slow = time.monotonic(), False, False
        while not self._loading.acquire(timeout=POLL_S):
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            if not told and self._quietly and not quiet:  # (what it waits for says nothing: it says it)
                told = True
                self._say(Message("ollama.loading", model=self.model))
            waited = time.monotonic() - began
            if on_slow is not None and not slow and waited >= self.slow_after:
                slow = True  # (said once: its own start, if it makes one, says nothing more of it)
                _call(on_slow, waited)
        try:
            self._quietly = quiet
            loaded = self._ensure_loaded(cancel, None if slow else on_slow, quiet=quiet, told=told)
        finally:
            self._quietly = False
            self._loading.release()
        if told and not loaded:
            self._say(loaded_message(self.model, time.monotonic() - began))

    def _ensure_loaded(self, cancel: threading.Event | None, on_slow: Callable[[float], None] | None,
                       quiet: bool = False, told: bool = False) -> bool:
        """`ensure_loaded`, its turn come: `Engine.serve` (one look at /health where it serves the launch already),
        the client and the guard pointed at the server. Whether a server was started for it (and said so, unless
        *quiet*; *told*: the start was told already)."""
        engine, launch = self.engine, self.launch
        starting = not engine.serving(launch)
        if starting and not (quiet or told):
            self._say(Message("ollama.loading", model=self.model))
        timer = None
        if on_slow is not None:
            timer = threading.Timer(self.slow_after, _call, (on_slow, self.slow_after))
            timer.daemon = True
            timer.start()
        began = time.monotonic()
        try:
            if not self._file_fits():
                raise llama_server.EngineFailed(llama_server.CODE_NO_MODEL)
            url = engine.serve(launch, cancel)
        except llama_server.EngineFailed as e:
            raise TranslationError(failed_message(e, self.model, self.auto_model, self.target_language)) from None
        finally:
            if timer is not None:
                timer.cancel()
        if url is None:
            raise Cancelled()
        seconds = time.monotonic() - began
        self._sync()
        self._served = True
        self._mark_fresh(self.model)  # (a serve, not an answer: an incident without one goes on - `_answered`)
        self._tell_gpu()
        if not starting:
            return False
        self._started()
        if not quiet:
            self._say(loaded_message(self.model, seconds))
        return True

    def _file_fits(self) -> bool:
        """Whether the launch's model file is there with the size it must have (`model_size`; any size without one).
        A file that is not there at all is the engine's to say (``model_missing``)."""
        from .models import has_size

        if self.model_size is None or self.launch is None:
            return True
        try:
            path = self.launch.model
            return not path.is_file() or has_size(path, self.model_size)
        except OSError:
            return True

    def _answered(self, model: str) -> None:
        """*model* answered a request just now: taken for served (`_mark_fresh`), and the incident of requests without
        an answer, if one was going on, is over."""
        self._mark_fresh(model)
        self._waits.came()  # (an answer: the waits without one are counted from nothing)
        with self._incident_lock:  # (an answer: a request without one is an incident of its own from now on)
            if self._incident is not None:
                LOG.warning("no answer: the translation program answers again (incident %d)", self._incident["n"])
            self._incident, self.silent = None, 0

    def _mark_fresh(self, model: str) -> None:
        """*model* answered or was served just now: `ensure_loaded` takes it for served for `PS_RECHECK_S` (half the
        ``keep_alive`` when that is shorter) without looking at the server. A serve is no answer of the model's: the
        incident and the waits without an answer go on (`_answered` ends them); a serve after each silence ending
        them had every silence counted as the first of a new incident, and the server never started again."""
        try:
            fresh = min(PS_RECHECK_S, keep_alive_seconds(self.keep_alive) / 2)
        except ValueError:
            fresh = 0.0
        self._fresh = (model, time.monotonic() + fresh) if fresh > 0 else ("", 0.0)

    def _unsure(self, model: str | None = None) -> None:
        """A request failed, or the server was stopped: the next `ensure_loaded` looks at the server again."""
        if model is None or self._fresh[0] == model:
            self._fresh = ("", 0.0)

    # --- a request that gets no answer (the module's docstring) -----------------------------------------------
    def _lost(self) -> None:
        """What the client knew of the server's state is gone (a request without an answer, a server started again):
        the next request looks at the server, and the waits without an event are counted from nothing (the incident
        takes it from here)."""
        self._unsure()
        self._waits.clear()

    def _on_cpu(self) -> bool:
        """Whether the model runs on the processor: its launch asks for it, or the GPU was found unusable or missing."""
        launch = self.launch
        if launch is None:
            return False
        if not launch.gpu or llama_server.gpu_unusable() is not None:
            return True
        return self.engine is not None and self.engine.gpu_missing is True

    def _expected_s(self, prompt: str) -> float | None:
        """The seconds the server is expected to take for *prompt* before its first event; None when that cannot be
        worked out (here: never; `plamo.PlamoTranslator` reckons it)."""
        return None

    def _no_answer_after(self, expected: float | None = None) -> float:
        """The seconds a request's first event may take (`NoAnswer`): `NO_ANSWER_TIMES` the *expected* time of its
        prompt (`_expected_s`), `NO_ANSWER_S` at least; where that cannot be worked out `NO_ANSWER_S`, or
        `NO_ANSWER_CPU_S` on the processor."""
        if expected is None or expected <= 0:
            return self._silent_after()
        return max(NO_ANSWER_S, NO_ANSWER_TIMES * float(expected))

    def _silent_after(self) -> float:
        """The seconds a stream may be silent once it began (`NoAnswer`)."""
        return NO_ANSWER_CPU_S if self._on_cpu() else NO_ANSWER_S

    def _silence(self, waited: float, kind: str, how: str) -> tuple[int, int, bool]:
        """A request got no answer: the incident under way (a new one when none is: said once, ``ollama.no_answer``)
        counts it, and the client's knowledge of the server is gone (`_lost`). (its number, its silences so far, whether
        it is new); the log names it."""
        self._lost()
        with self._incident_lock:
            new = self._incident is None
            if new:
                self._incidents += 1
                self._incident = {"n": self._incidents, "silences": 0}
            incident = self._incident
            incident["silences"] += 1
            n, silences = incident["n"], incident["silences"]
        if new:
            self._say(Message("ollama.no_answer", seconds=round(float(waited), 1)))
        LOG.warning("no answer: %s (%s), %.1f s %s (incident %d, silence %d)", kind,
                    threading.current_thread().name, waited, how, n, silences)
        return n, silences, new

    def _answer(self, send: Callable[[], Any], cancel: threading.Event | None,
                on_text: Callable[[str], None] | None = None, load: Callable[[], Any] | None = None,
                kind: str = "request") -> Any:
        """What *send*() - one request to the model - returns, *load*() before it (the model made sure of,
        `ensure_loaded`); a request that gets no answer (`NoAnswer`) is taken as the module's docstring says
        (`_after_silence`) and asked again on a new connection (*on_text*, a handler that can start again, starts
        again), or ends with ``ollama.not_answering``. A server started again once at most for it."""
        tried = {"restart": False}
        while True:
            try:
                if load is not None:
                    load()
                return send()
            except NoAnswer as e:
                self._after_silence(e, cancel, tried, kind)
            _start_again(on_text)

    def _after_silence(self, e: NoAnswer, cancel: threading.Event | None, tried: dict[str, bool], kind: str) -> None:
        """(a request that got no answer, *e*) Returns when the request is to be asked again on a new connection - the
        incident's first silence and the server answers /health; or the server was started again (``restart``, by
        default the engine's, once for a request: *tried*) -, raises ``ollama.not_answering`` else: the incident is
        ``silent`` then, until the next answer. A cancel ends it as `Cancelled`. That the server is started again
        (``ollama.restarting``) is said once the restart is under way (the hook's *on_restarting*), never when nothing
        is done."""
        how = "after its first events" if e.began else "without an event"
        n, silences, _new = self._silence(e.waited, kind, how)
        alive = self.client.answers()
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        if silences == 1 and alive:
            LOG.warning("no answer: %s asked again on a new connection (the server answers /health)", kind)
            return
        hook = self.restart if self.restart is not None else (
            self.engine.restart if self.engine is not None else None)
        if not tried["restart"] and hook is not None:
            tried["restart"] = True
            began = time.monotonic()
            try:
                done = hook(cancel, on_restarting=lambda: self._say(Message("ollama.restarting")))
            except Exception:  # noqa: BLE001 - a restart that fails ends the request as one that did not come back
                LOG.exception("no answer: starting the translation program again failed")
                done = False
            LOG.warning("no answer: /health %s; the translation program %s (%.1f s)", "answers" if alive else "silent",
                        {True: "was started again", False: "was not started again (it did not come back, or it was "
                         "within ten minutes of the last time)", None: "has nothing to start again"}
                        .get(done, "?"), time.monotonic() - began)
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            if done:
                self._sync()
                self._started()
                self._lost()
                return
        with self._incident_lock:
            self.silent = n
            self.endings += 1
        LOG.warning("no answer: %s ended (/health %s): the reader is told the translation program does not answer",
                    kind, "answers" if alive else "silent")
        raise TranslationError(Message("ollama.not_answering"))

    def release(self, model: str | None = None, wait: bool = False) -> None:
        """The engine's server stopped now when it serves this translator's model for it (the end of a command,
        another model, the window's close; a server another TASlation still uses is left to it: `Engine.stop`). Never
        with a ``keep_alive`` that keeps the model for good, never for a model it never served (a session that read
        only cached pages starts and stops nothing). Never raises; starts nothing. (*wait*: the stop is waited for
        always.)"""
        if never_unloads(self.keep_alive):
            return
        self.release_now()

    def release_now(self) -> list[str]:
        """The engine's server stopped now whatever ``keep_alive`` says (even "-1": the next request starts it again,
        `ensure_loaded`), when it serves this translator's model for it; the ids of what was stopped (this
        translator's model, or nothing). Never raises; starts nothing."""
        engine, launch = self.engine, self.launch
        if engine is None or launch is None or not self._served:
            return []
        self._served = False
        self._unsure()
        self._started()
        try:
            if not engine.serving(launch):
                return []
            engine.stop()
        except Exception:  # noqa: BLE001 - a stop that fails holds nothing more than before
            LOG.exception("the translation engine could not be stopped")
            return []
        return [self.model]

    @staticmethod
    def output_budget(texts: Sequence[str]) -> int:
        """Cap on the tokens a translation of *texts* can need (JSON overhead included).

        A normal reply uses roughly 10 tokens of JSON per bubble plus about one token
        per Japanese character; the cap leaves headroom for that and stops a looping
        reply at well under twice the normal length.
        """
        chars = sum(len(t) for t in texts)
        return max(512, 12 * len(texts) + 2 * chars)

    def _chat(self, messages: list[dict[str, str]], schema: dict[str, Any] | None, max_tokens: int = 0,
              on_text: Callable[[str], None] | None = None, cancel: threading.Event | None = None,
              on_slow: Callable[[float], None] | None = None) -> str:
        """The model's answer to *messages*, held to *schema* (plain JSON where the server refuses it:
        `Client.chat`); with *on_text*, read as it is written (each piece handed over). With *cancel* or *on_slow*
        the answer is streamed as well, so that it can be cancelled or found slow. The model is made sure of first
        (`ensure_loaded`), within the rule for a request without an answer (`_answer`)."""
        stream = on_text is not None or cancel is not None or on_slow is not None

        def send() -> Answer:
            # (counted as the model computes, to its end: `place.plain_beside_requests`)
            with ocr_place.translating(), self._busy():
                return self.client.chat(
                    messages, max_tokens=max_tokens, temperature=self.temperature, seed=self.seed, schema=schema,
                    json_mode=schema is None, thinking=False, sampling=self.sampling, on_piece=on_text, cancel=cancel,
                    on_slow=on_slow, first=self._no_answer_after() if stream else None,
                    between=self._silent_after() if stream else None)

        try:
            answer = self._answer(send, cancel, on_text, load=lambda: self.ensure_loaded(cancel, on_slow))
        except TranslationError:
            self._unsure()
            raise
        self._answered(self.model)
        self.last_stats = dict(answer.stats)
        content = answer.text
        analysis.request(lambda: {"translator": "chat", "messages": [dict(m) for m in messages], "raw": content,
                                  "stats": dict(self.last_stats)})  # (developer measuring alone)
        return content

    # --- translation ----------------------------------------------------------
    def build_messages(self, texts: Sequence[str], context: Sequence[tuple[str, str]], notes: str = "",
                       upcoming: Sequence[str] = (), meta: Sequence[dict[str, Any]] | None = None) -> list[dict[str, str]]:
        items: list[dict[str, Any]] = []
        for i, t in enumerate(texts):
            item: dict[str, Any] = {"id": i + 1, "ja": t}
            if meta and i < len(meta) and meta[i]:
                item.update({k: v for k, v in meta[i].items() if k in ("speaker", "kind", "continues", "note", "room") and v})
            items.append(item)
        cut = request_terms(notes, items)  # (by the speakers as the regions keep them: a key names no one)
        for i, item in enumerate(items):  # the subject the reader chose, written into the bubble's Japanese alone
            # (`subjects.written`: the terms above were looked up in the line as read, and the earlier bubbles and
            # those that come next are the lines as read)
            subject = subject_of(meta[i]) if meta and i < len(meta) else ""
            if subject:
                item["ja"] = written(str(item["ja"]), subject)
        for item in items:  # the region editor's speakers for someone unnamed, as the model is told; a name as ever
            if is_unnamed(str(item.get("speaker", ""))):
                said = for_model(str(item["speaker"]))  # ("a woman", "a man"; a genderless being: no speaker)
                if said:
                    item["speaker"] = said
                else:
                    del item["speaker"]
        system = SYSTEM_PROMPT.format(language=self.target_language)
        parts: list[str] = []
        if notes.strip():
            parts.append("Translator's notes (follow these renderings):")
            parts.append(notes.strip())
            parts.append("")
        if context:
            parts.append("Earlier bubbles, for context only (already translated, do not repeat them):")
            for src, dst in context:
                parts.append(f"- {src} => {dst}")
            parts.append("")
        if upcoming:
            parts.append("Bubbles that come next, for context only (do not translate them):")
            for src in upcoming:
                parts.append(f"- {src}")
            parts.append("")
        parts.append("Bubbles to translate:")
        parts.append(json.dumps(items, ensure_ascii=False))
        parts.extend(request_terms_part(cut))
        return [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(parts)}]

    def translate_page(self, texts: Sequence[str], context: Sequence[tuple[str, str]] = (), notes: str = "",
                       upcoming: Sequence[str] = (), meta: Sequence[dict[str, Any]] | None = None,
                       on_item: Callable[[int, str], None] | None = None,
                       cancel: threading.Event | None = None,
                       on_slow: Callable[[float], None] | None = None) -> list[str]:
        """One translation per text, from one request. With *on_item*, the reply is read as the model writes it and
        on_item(index, translation) is called the moment a bubble's JSON object is complete (an early look: the
        list returned, parsed from the whole reply, is what counts). A reply that is not a list of objects gives no
        early looks; it is only parsed at the end, as without *on_item*. Once *cancel* is set the request ends and
        `Cancelled` is raised; *on_slow*(seconds) is called once when the server has said nothing for ``slow_after``
        seconds."""
        if not texts:
            return []
        messages = self.build_messages(texts, context, notes, upcoming, meta)
        on_text = None
        if on_item is not None:
            count = len(texts)

            def hand_over(obj: dict[str, Any], pos: int) -> None:
                item = item_of(obj, pos, count)
                if item is not None:
                    on_item(*item)

            on_text = ItemStream(hand_over).feed
        content = self._chat(messages, RESPONSE_SCHEMA, self.output_budget(texts), on_text, cancel, on_slow)
        result = parse_translations(content, len(texts))
        if all(not t for t in result):
            # No book text in the message: it may end up in a terminal or a log.
            raise TranslationError(Message("ollama.bad_answer", chars=len(content)))
        from .renderings import learn

        learn(notes, zip(texts, result))  # the book's names: what these lines show of them
        return result

    def translate_aside(self, text: str, context: Sequence[tuple[str, str]] = (), notes: str = "",
                        cancel: threading.Event | None = None,
                        on_slow: Callable[[float], None] | None = None) -> str:
        """One request beside a page's own (`locate_large`: where a bubble's larger lettering is in its translation):
        *text* translated as a page of one bubble after the earlier pairs *context*, with the premises *notes*, and
        nothing of it kept (no name learnt). "" when the answer holds no translation."""
        messages = self.build_messages([text], context, notes, (), None)
        content = self._chat(messages, RESPONSE_SCHEMA, self.output_budget([text]), None, cancel, on_slow)
        result = parse_translations(content, 1)
        return result[0] if result else ""


def _sampling_of(model: str) -> dict[str, Any]:
    from .models import sampling_of

    return sampling_of(model)


def _call(callback: Callable[[float], Any], seconds: float) -> None:
    try:
        callback(seconds)
    except Exception:  # noqa: BLE001 - whoever listens must not end the request
        pass


def request_terms(notes: str, rows: Sequence[dict[str, Any]]) -> list[str]:
    """The sheet's entries for the bubbles in *rows* that the premises *notes* were cut short of
    (`terms.cut_entries`; none unless *notes* carry their sheet, `annotations.Premises`), then the book's names held
    so far that the bubbles name and neither covers (`renderings.BookNames`), as "- Japanese = rendering"."""
    from .renderings import names_of

    sheet = getattr(notes, "sheet", None)
    lines = [str(r.get("ja", "")) for r in rows]
    out: list[str] = []
    if sheet is not None:
        from ..terms import cut_entries  # terms imports this package

        out = cut_entries(sheet, notes, lines, [str(r.get("speaker", "")) for r in rows])
    names = names_of(notes)
    if names is not None:
        shown = "\n".join([str(notes), *out])
        for line in lines:
            for ja, rendering in names.glossary(line):
                entry = f"- {ja} = {rendering}"
                if entry not in out and not (ja in shown and rendering in shown):
                    out.append(entry)
    return out


def request_terms_part(cut: Sequence[str]) -> list[str]:
    """The lines *cut* as the end of a request: after its bubbles, so that all before them stays a stable prefix."""
    return ["", REQUEST_TERMS_HEADING, *cut] if cut else []


def _ignore(_text: str) -> None:
    pass


class ItemStream:
    """Follows a JSON reply piece by piece as the model writes it and hands every object that is an element of a
    list to *on_object*(object, position) the moment its closing brace arrives: {"translations": [{"id": 1, "text":
    ...}, ...]} gives up its translations one by one. Strings are followed (braces, brackets and escaped quotes in
    them change nothing), a reasoning block (<think>...</think>) or a code fence before the JSON is skipped, and
    whatever follows the JSON is ignored, as is everything after a bracket that does not match. A reply that is not
    a list of objects ("1. ...", a list of strings) gives nothing; it is parsed whole at the end in any case."""

    def __init__(self, on_object: Callable[[dict[str, Any], int], None]):
        self.on_object = on_object
        self.reset()

    def reset(self) -> None:
        """Back to before the reply's first piece (the request asked once more: `_start_again`)."""
        self.count = 0  # objects handed over
        self._lead = ""  # what came before the JSON
        self._started = self._done = False
        self._stack: list[str] = []  # the open braces and brackets
        self._in_string = self._escape = False
        self._item: list[str] | None = None  # the text of the object being read, while one is
        self._item_depth = 0  # how many braces and brackets were open around it

    def feed(self, text: str) -> None:
        for ch in text:
            if self._done:
                return
            if not self._started and not self._begins(ch):
                continue
            self._step(ch)

    def _begins(self, ch: str) -> bool:
        """Before the JSON: whether *ch* opens it (not inside a reasoning block)."""
        if ch in "{[":
            lead = self._lead.lstrip()
            if not lead.startswith("<think>") or "</think>" in lead:
                self._started = True
                self._lead = ""
                return True
        self._lead += ch
        return False

    def _step(self, ch: str) -> None:
        if self._item is not None:
            self._item.append(ch)
        if self._in_string:
            if self._escape:
                self._escape = False
            elif ch == "\\":
                self._escape = True
            elif ch == '"':
                self._in_string = False
            return
        if ch == '"':
            self._in_string = True
        elif ch in "{[":
            if ch == "{" and self._item is None and self._stack and self._stack[-1] == "[":
                self._item = [ch]
                self._item_depth = len(self._stack)
            self._stack.append(ch)
        elif ch in "}]":
            if not self._stack or self._stack[-1] != ("{" if ch == "}" else "["):
                self._done = True  # not the JSON it looked like: nothing more from this reply
                return
            self._stack.pop()
            if self._item is not None and len(self._stack) == self._item_depth:
                text, self._item = "".join(self._item), None
                try:
                    obj = json.loads(text)
                except json.JSONDecodeError:
                    obj = None
                if isinstance(obj, dict):
                    self.on_object(obj, self.count)
                    self.count += 1
            if not self._stack:
                self._done = True


def item_of(obj: dict[str, Any], pos: int, count: int) -> tuple[int, str] | None:
    """(index, text) of one object of a translations list - its "id" (else its place) and its "text" - as the whole
    reply is read by `parse_translations`; None when it is not one of the *count* bubbles."""
    try:
        idx = int(obj.get("id", pos + 1)) - 1
    except (TypeError, ValueError):
        idx = pos
    value = obj.get("text", obj.get("en", obj.get("translation", "")))
    if 0 <= idx < count and isinstance(value, str):
        return idx, value.strip()
    return None


def _unwrap(content: str) -> str:
    """A reply without the reasoning block and the code fence a model may put around its JSON."""
    text = _THINK_RE.sub("", content).strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text).strip()
    return text


def drop_trailing_commas(text: str) -> str:
    """*text* without the commas that stand right before a closing bracket or brace (``[1, 2,]``), outside
    strings: the one slip that keeps a list a model wrote by hand from being JSON."""
    out: list[str] = []
    in_string = escape = False
    comma = -1  # where in *out* a comma stands that only whitespace has followed so far
    for ch in text:
        if in_string:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch in "]}":
            if comma >= 0:
                del out[comma]
            comma = -1
        elif ch == ",":
            comma = len(out)
        elif ch == '"':
            in_string = True
            comma = -1
        elif not ch.isspace():
            comma = -1
        out.append(ch)
    return "".join(out)


def _json_values(text: str) -> Iterator[Any]:
    """The JSON values *text* may hold, the likeliest first: the whole text (as it is, else with the commas before
    a closing bracket dropped), then every object or list that reads from where it opens (past a stray prefix,
    before a stray suffix), in order."""
    candidates = list(dict.fromkeys((text, drop_trailing_commas(text))))
    for candidate in candidates:
        try:
            yield json.loads(candidate)
            break
        except json.JSONDecodeError:
            continue
    decoder = json.JSONDecoder()
    for candidate in candidates:
        failures = 0
        for m in re.finditer(r"[\[{]", candidate):
            try:
                value, _end = decoder.raw_decode(candidate, m.start())
            except json.JSONDecodeError:
                failures += 1
                if failures > 50:  # not JSON at all: no point in reading it from every bracket
                    break
                continue
            yield value


TEXT_KEYS = ("text", "en", "translation", "english", "translated", "output")  # where an item's translation may be
_NOT_TEXT_KEYS = frozenset({"id", "ja", "jp", "jpn", "japanese", "source", "src", "original", "source_text",
                            "original_text", "japanese_text", "note", "speaker", "kind", "room", "use", "continues"})


def _numbered(data: dict[str, Any]) -> list[Any]:
    """The items of an object keyed by number ({"1": "Hello", "2": "Bye"}, or objects under the numbers); [] when
    it is not one."""
    if not data or not all(str(k).strip().isdigit() for k in data):
        return []
    items: list[Any] = []
    for k, v in data.items():
        if isinstance(v, str):
            items.append({"id": int(str(k).strip()), "text": v})
        elif isinstance(v, dict):
            items.append({**v, "id": int(str(k).strip())})
    return items


def find_items(data: Any, depth: int = 0) -> list[Any]:
    """The list of translations in a reply's JSON: {"translations": [...]} as asked for; also a bare list, a list
    under "items" or under the one key of an object ({"result": [...]}), the same one level down
    ({"data": {"translations": [...]}}), and objects keyed by number. [] when there is none."""
    if isinstance(data, list):
        return data
    if not isinstance(data, dict) or depth > 2:
        return []
    for key in ("translations", "items"):
        value = data.get(key)
        if isinstance(value, list) and value:
            return value
        if isinstance(value, dict) and value:
            return _numbered(value) or find_items(value, depth + 1)
    numbered = _numbered(data)
    if numbered:
        return numbered
    if len(data) == 1:
        (value,) = data.values()
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            return find_items(value, depth + 1)
    return []


def _text_of(item: dict[str, Any]) -> Any:
    """An item's translation: under "text" (or another key a model uses for it), else its one string that is not
    the id, the Japanese or a fact about the bubble; None when it has none."""
    for key in TEXT_KEYS:
        if key in item:
            return item[key]
    rest = [v for k, v in item.items() if str(k).lower() not in _NOT_TEXT_KEYS and isinstance(v, str)]
    return rest[0] if len(rest) == 1 else None


def _entries(items: Sequence[Any]) -> list[tuple[int | None, Any, Any]]:
    """(id or None, translation, note) of every item that is an object or a string, in the reply's order. An
    object with one numbered key ({"3": "Hello"}) is the item of that id."""
    out: list[tuple[int | None, Any, Any]] = []
    for item in items:
        if isinstance(item, str):
            out.append((None, item, ""))
            continue
        if not isinstance(item, dict):
            continue
        if "id" not in item and len(item) == 1 and str(next(iter(item))).strip().isdigit():
            (key, value), = item.items()
            note = value.get("note", "") if isinstance(value, dict) else ""
            out.append((int(str(key).strip()), _text_of(value) if isinstance(value, dict) else value, note))
            continue
        try:
            ident: int | None = int(item["id"]) if "id" in item else None
        except (TypeError, ValueError):
            ident = None
        out.append((ident, _text_of(item), item.get("note", "")))
    return out


def place_entries(entries: Sequence[tuple[int | None, Any, Any]], count: int) -> list[tuple[int, Any, Any]]:
    """(index, translation, note) of the entries that belong to one of the *count* inputs.

    The ids decide, as they were asked for (1 to *count*); an entry without one takes its place in the reply. Ids
    numbered from 0, or running on from elsewhere (one entry per input, in a row), are moved back to 1 to
    *count*. Where an id comes twice, the first entry has it: the second is most often the next line under a
    wrong number, and a line left without a translation is asked for again, a wrong one would stay."""
    ids = [e[0] for e in entries if e[0] is not None]
    unique = len(set(ids)) == len(ids)
    shift = 0
    if ids and unique and not all(1 <= i <= count for i in ids):
        low, high = min(ids), max(ids)
        if low == 0 and high < count:
            shift = 1  # numbered from 0
        elif high - low + 1 == len(ids) == len(entries) == count:
            shift = 1 - low  # one entry per input, numbered on from somewhere else
    placed: list[tuple[int, Any, Any]] = []
    taken: set[int] = set()
    for pos, (ident, value, note) in enumerate(entries):
        idx = pos if ident is None else ident + shift - 1
        if 0 <= idx < count and idx not in taken:
            taken.add(idx)
            placed.append((idx, value, note))
    return placed


def _list_objects(text: str) -> list[dict[str, Any]]:
    """Every complete object that is an element of a list in *text*, in order (`ItemStream`): what is left of a
    reply cut off by the output cap, or broken further on."""
    got: list[dict[str, Any]] = []
    ItemStream(lambda obj, _pos: got.append(obj)).feed(text)
    return got


def reply_items(content: str) -> list[Any]:
    """The list of translations in a reply, read as leniently as is safe: JSON as asked for, past a reasoning
    block, a code fence, a stray prefix or suffix, with a trailing comma, wrapped in another object or keyed by
    number (`find_items`); else the complete objects of a list cut off (`_list_objects`), or the objects with an
    id and a text that stand on their own (one per line, say). [] when nothing reads."""
    text = _unwrap(content)
    loose: list[dict[str, Any]] = []
    for value in _json_values(text):
        items = find_items(value)
        if items and any(isinstance(it, (dict, str)) for it in items):
            return items
        if isinstance(value, dict) and "id" in value and _text_of(value) is not None:
            loose.append(value)
    listed = _list_objects(text)
    return listed if len(listed) >= len(loose) else loose


def parse_translations(content: str, count: int) -> list[str]:
    """The translations of the model's JSON reply, mapped back onto the input ids (`reply_items`, `place_entries`);
    tolerates sloppy output."""
    out = [""] * count
    placed = place_entries(_entries(reply_items(content)), count)
    for idx, value, _note in placed:
        if isinstance(value, str):
            out[idx] = value.strip()
    if not placed:  # last resort: "1. text" / "1: text" lines
        for m in re.finditer(r"^\s*(\d+)\s*[.:)]\s*(.+)$", _unwrap(content), re.M):
            idx = int(m.group(1)) - 1
            if 0 <= idx < count and not out[idx]:
                out[idx] = m.group(2).strip()
    return out
