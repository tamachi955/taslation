"""Quick checks of what translating needs: the translation engine and the translation model installed, the OCR model
on disk, and whether the engine started at its last try.

Meant to run when the window starts and every few seconds while a problem stands. They read the disk, and what this
process's engine last found (`translate.models.known_engine`): nothing is started for them and no server is asked (the
engine TASlation starts serves the model when a page needs it, `taslation.llama_server`). `get` is the one quick GET
of a loopback address the engine's look at ``/health`` uses: on Windows a refused connection takes about 2 s to be
reported (the system tries twice more before it gives up), so every address gets a single connection attempt with a
short timeout (`CONNECT_TIMEOUT`) instead; a server on this computer accepts at once.

`check` says what is wrong as `taslation.messages.Message` objects:

* ``health.ocr_missing`` {path}: the OCR model is not in its folder (install.cmd fetches it);
* ``health.ollama_not_installed``: the translation engine (``llama-server.exe``, `llama_server.find_engine`: under the
  program folder's ``engine``, or ``engine_path``) is not installed (install.cmd puts it there);
* ``health.ollama_no_answer``: the engine did not start at its last try in this process (`llama_server.Engine.failure`:
  it ended, or did not answer within its wait), until a start goes through; ``health.engine_library_missing``
  {library} in its place when it ended at once for a library of the system's that is not there (Linux, the BSDs);
* the translation model, as `taslation.translate.models.choose` makes of the setting ``translator_model`` and the
  models whose files are installed (`models.installed_ids`): ``translator.model_missing`` {model, name, language} - the
  model the language needs, or the one the setting names, is not installed and nothing can stand in for it -;
  ``translator.other_model`` {model, name, language, used}: PLaMo is not installed and Qwen translates meanwhile (a
  notice). ``model`` is the id of the model to install, ``name`` the one the reader knows.
"""

from __future__ import annotations

import http.client
import socket
import ssl
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .config import Settings
from .messages import Message
from .netguard import is_loopback_host
from .ocr.charspot import check_model_dir

CONNECT_TIMEOUT = 0.5  # seconds for one connection attempt: a local server accepts at once
MAX_BODY = 1 << 20  # what is read of an answer at most


def _endpoint(url: str) -> tuple[str, str, int, str] | None:
    """(scheme, host, port, path prefix) of a loopback http(s) URL; None for any other."""
    try:
        parsed = urlparse(url)
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https") or not parsed.hostname or not is_loopback_host(parsed.hostname):
        return None
    return parsed.scheme, parsed.hostname, port, parsed.path.rstrip("/")


def _addresses(host: str, port: int) -> list[tuple[Any, ...]]:
    """Where *host* is, IPv4 first (the engine listens on 127.0.0.1)."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        return []
    return sorted(infos, key=lambda info: 0 if info[0] == socket.AF_INET else 1)


def _connect(host: str, port: int, deadline: float) -> socket.socket | None:
    """A connected socket, trying each address once with a short timeout, until *deadline*; None when nothing
    accepts."""
    for family, kind, proto, _name, address in _addresses(host, port):
        left = deadline - time.monotonic()
        if left <= 0:
            break
        sock = socket.socket(family, kind, proto)
        sock.settimeout(min(CONNECT_TIMEOUT, left))
        try:
            sock.connect(address)
            return sock
        except OSError:
            sock.close()
    return None


class _Quick(http.client.HTTPConnection):
    """An HTTP connection that connects as `_connect` does and gives up at *deadline*."""

    def __init__(self, host: str, port: int, deadline: float, tls: bool = False):
        super().__init__(host, port, timeout=max(0.05, deadline - time.monotonic()))
        self._deadline = deadline
        self._tls = tls

    def connect(self) -> None:
        sock = _connect(self.host, self.port, self._deadline)
        if sock is None:
            raise ConnectionRefusedError("nothing accepts the connection")
        sock.settimeout(max(0.05, self._deadline - time.monotonic()))
        if self._tls:
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=self.host)
        self.sock = sock


def get(url: str, path: str, timeout: float = 1.0) -> tuple[int, bytes] | None:
    """GET *path* of the server at *url* (the engine's ``/health``: `llama_server.health`): (status, body), or None
    when nothing answers within *timeout* seconds (or the URL is not a loopback one). Public paths alone: it carries
    no key."""
    endpoint = _endpoint(url)
    if endpoint is None:
        return None
    scheme, host, port, prefix = endpoint
    conn = _Quick(host, port, time.monotonic() + max(0.05, timeout), tls=scheme == "https")
    try:
        conn.request("GET", prefix + path, headers={"Accept": "application/json", "Connection": "close"})
        resp = conn.getresponse()
        return resp.status, resp.read(MAX_BODY)
    except (OSError, http.client.HTTPException):
        return None
    finally:
        conn.close()


def ocr_available(model_dir: str | Path | None = None) -> bool:
    """Whether the OCR model's files are in *model_dir* (the test `taslation.ocr.charspot` makes before loading; by
    default the folder of the default settings, ``Settings().ocr_model_dir``)."""
    if model_dir is None:
        model_dir = Settings().ocr_model_dir
    return not check_model_dir(Path(model_dir))


def check_ocr(model_dir: str | Path) -> list[Message]:
    """``health.ocr_missing`` when the OCR model that reads alone (charspot) is not in *model_dir*; empty when it is.
    The two other readers missing is no problem: `Readers` goes on without them and ``ocr.one_reader`` says so."""
    if ocr_available(model_dir):
        return []
    return [Message("health.ocr_missing", path=str(model_dir))]


def page_models_missing(settings: Any) -> bool:
    """Whether the layout model or an inpainting model the settings ask for on this computer is not here (`ArtEraser`,
    `LayoutModel`): pages are read and erased the classical way then. No problem, and never a banner: a line says so.
    The inpainting is asked for as `artwork.runs_here` says (art_erase "auto", the default, only where torch has a
    CUDA GPU): a computer without one is told nothing about models it would not use."""
    from .detect import layout
    from .render import artwork

    wants_erase = settings.erase_mode == "fill" and artwork.runs_here(settings.art_erase)
    wants_layout = settings.detect_model == "on" or (settings.detect_model == "auto" and wants_erase)
    return ((wants_erase and not artwork.available(settings.models_dir, settings.art_erase))
            or (wants_layout and not layout.available(settings.models_dir)))


def check_engine(settings: Any) -> list[Message]:
    """What stands in the way of the translation engine: ``health.ollama_not_installed`` when its program is not where
    it is looked for (`llama_server.find_engine`), ``health.ollama_no_answer`` when it did not start at its last try in
    this process (its engine's ``failure``: it ended, or did not answer; a model's file missing is the model's line,
    `check_translation_model`) - ``health.engine_library_missing`` when a library of the system's kept it from
    starting -; empty when all is well. Nothing is started, nothing asked."""
    from . import llama_server
    from .config import REPO_DIR
    from .translate.models import known_engine

    if llama_server.find_engine(REPO_DIR, getattr(settings, "engine_path", "") or None) is None:
        return [Message("health.ollama_not_installed")]
    engine = known_engine(settings)
    failure = getattr(engine, "failure", None) if engine is not None else None
    if failure is not None and failure.code == llama_server.CODE_NO_LIBRARY:
        return [Message("health.engine_library_missing", library=str(failure.detail))]
    if failure is not None and failure.code not in (llama_server.CODE_NO_MODEL, llama_server.CODE_NO_ENGINE):
        return [Message("health.ollama_no_answer")]
    return []


def check_translation_model(settings: Any, language: str, model: str | None = None) -> list[Message]:
    """What stands in the way of translating into *language* with the setting ``translator_model`` (*model*: that
    one in its place, a command's ``--model``): what `taslation.translate.models.choose` makes of it and the models
    whose files are installed (``translator.model_missing``, ``translator.other_model``); empty when all is well."""
    from .translate.models import choose, installed_ids

    problem = choose(model or settings.translator_model, language, installed_ids(settings.models_dir)).problem
    return [problem] if problem is not None else []


def check(settings: Any, model: str | None = None, language: str | None = None) -> list[Message]:
    """Everything translating new pages needs, in the order the pipeline needs it: the OCR model, the translation
    engine (`check_engine`), then the model (*model*, by default the settings' ``translator_model``; with ``"auto"``,
    the model the target language - *language*, by default the settings' - needs: `check_translation_model`). Empty
    when all is well; the disk alone is read."""
    return (check_ocr(settings.ocr_model_dir) + check_engine(settings)
            + check_translation_model(settings, language or settings.target_language, model))
