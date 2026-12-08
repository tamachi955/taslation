"""The translation models TASlation knows, where their files are, and which of them a target language is
translated with.

Two models, of which only one need be installed (they take 1.8 and 2.7 GB of disk; the installer fetches the one the
reader's language needs and swaps them when the language changes). Each is one GGUF file, pinned by repository,
revision, SHA-256 and size, at ``<models dir>\\translators\\<folder>\\<file>`` (`model_file`), served by a llama.cpp
server TASlation starts itself, one process per model (`taslation.llama_server`):

* `PLAMO`: PLaMo 3 Translate 2B (Preferred Networks, the PLaMo Community License), Q4_K_M. A translation model, not
  an instruction model: it translates one line at a time, given earlier pairs, reference text and a glossary, through
  the server's raw completion (`taslation.translate.plamo.PlamoTranslator`). On OpenMantra (ja->en, whole book, 3
  runs each) it scored chrF +5.9 above Qwen3.5 4B, twice as fast, in 1.9 GB of GPU memory. It writes no notes and
  does no review, shortening or alternatives of its own.
* `QWEN`: Qwen3.5 4B (Alibaba, Apache-2.0), Q4_K_M, through the server's chat completion
  (`taslation.translate.chat.ChatTranslator`), for the languages PLaMo cannot write: Brazilian Portuguese and Turkish
  (asked for them, it wrote Indonesian, Thai, Spanish or Azerbaijani; Tatoeba chrF 23 to 41 below Qwen).

`model_for_language` is that rule. The setting ``translator_model`` is ``"auto"`` (`AUTO`, the default: the model for
the target language) or the id of one of the two (`TranslatorModel.id`: the names they had under Ollama, kept because
the lines kept for reuse are filed under them, `taslation.linememo`). `choose` is what the window and the commands
use: the model to translate with given the models installed (`installed`: the files, not the installer's record), and
what to tell the reader when the language's own model is not installed (``translator.model_missing`` or, when Qwen
can stand in for PLaMo meanwhile, ``translator.other_model``; both carry ``model``, the id to install, ``name``, the
name a reader knows, and ``language``).

Nothing here starts a server or talks to one; `make_translator` hands the translator the engine that will.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, NamedTuple

from ..messages import Message

AUTO = "auto"  # the setting ``translator_model`` that lets the target language choose
MODEL_MISSING = "translator.model_missing"  # the code of `missing_message` {model, name, language}
OTHER_MODEL = "translator.other_model"  # Qwen translates meanwhile {model, name, language, used}
TRANSLATORS_DIRNAME = "translators"  # the models' folder under the models folder: one subfolder per model


@dataclass(frozen=True)
class TranslatorModel:
    """One translation model: *kind* ("plamo" or "qwen": which translator class drives it), *id* (the name the model is
    known by: the server's ``--alias``, the model of every request, and part of the scope the lines kept for reuse are
    filed under, so it keeps the names Ollama knew them by), *display_name* (what the reader reads), *licence* (an SPDX
    id, or the licence's own name where it has none), *size_gb* (on disk), and its file: *folder* under
    ``<models dir>\\translators``, *file*, fetched from the Hugging Face repository *repo* at *revision* only, its
    *sha256* and *size_bytes* (what the installer checks; the app the size only: `model_file`). *ctx*: the context the
    server is started with (the chat model's may be set: ``translator_num_ctx``); *chat*: whether it is translated
    through the server's chat completion with the model's own chat template (Qwen), else through the raw completion
    with TASlation's own prompt (PLaMo)."""

    kind: str
    id: str
    display_name: str
    licence: str
    size_gb: float
    folder: str
    file: str
    repo: str
    revision: str
    sha256: str
    size_bytes: int
    ctx: int
    chat: bool


PLAMO = TranslatorModel(kind="plamo", id="taslation-plamo3-translate-2b", display_name="PLaMo 3 Translate 2B",
                        licence="PLaMo-Community-License", size_gb=1.8, folder="plamo-3-translate-2b",
                        file="plamo-3-translate-2b-Q4_K_M.gguf", repo="pfnet/plamo-3-translate-2b-GGUF",
                        revision="4f672106b847200bfdc0f6af6c321cd94eba1aed",
                        sha256="1ffd9073afcc70e35ccc942428aa2b73d7aa2b9ea779bf504b775369e0276c13",
                        size_bytes=1_807_203_040, ctx=8192, chat=False)
QWEN = TranslatorModel(kind="qwen", id="qwen3.5:4b", display_name="Qwen3.5 4B", licence="Apache-2.0", size_gb=2.7,
                       folder="qwen3.5-4b", file="Qwen3.5-4B-Q4_K_M.gguf", repo="lmstudio-community/Qwen3.5-4B-GGUF",
                       revision="f9f88ac3e234be915e23811a6d28ea287bdb927e",
                       sha256="25082a7dd3776cc3c741c6347d3bd04523f05796607b3fbc32fa3a25dfa1418c",
                       size_bytes=2_707_513_696, ctx=16384, chat=True)
MODELS = (PLAMO, QWEN)

# The sampling every request of a model carries, by model id. They reproduce what Ollama applied by default (top_k
# 40, top_p 0.9, min_p 0.0, repeat_penalty 1.1 over the last 64 tokens: neither model's Modelfile set any of them -
# PLaMo's set its context and stops only, and nothing of Qwen's is recorded here), so that the engine samples as
# Ollama did; llama.cpp's own defaults differ (top_p 0.95, min_p 0.05, no repeat penalty). To be measured again on the
# engine, model by model. Temperature and seed are the settings' and the caller's (``translator_temperature``).
SAMPLING: dict[str, dict[str, float | int]] = {
    "taslation-plamo3-translate-2b": {"top_k": 40, "top_p": 0.9, "min_p": 0.0, "repeat_penalty": 1.1,
                                      "repeat_last_n": 64},
    "qwen3.5:4b": {"top_k": 40, "top_p": 0.9, "min_p": 0.0, "repeat_penalty": 1.1, "repeat_last_n": 64},
}


def sampling_of(model: "TranslatorModel | str | None") -> dict[str, float | int]:
    """The sampling of *model* (a `TranslatorModel` or its id; `SAMPLING`), a copy; Ollama's defaults for another."""
    key = model.id if isinstance(model, TranslatorModel) else str(model or "")
    return dict(SAMPLING.get(key, SAMPLING[PLAMO.id]))


def model_path(model: TranslatorModel, models_dir: Path | str) -> Path:
    """Where *model*'s file is kept: ``<models_dir>/translators/<folder>/<file>`` (there or not)."""
    return Path(models_dir) / TRANSLATORS_DIRNAME / model.folder / model.file


def model_file(model: TranslatorModel, models_dir: Path | str) -> Path | None:
    """*model*'s file under *models_dir* (`model_path`) when it is there with the pinned size, else None: a file cut
    short by a download that stopped, or another revision's, is no model to start a server with. (The installer checks
    the SHA-256 when it fetches the file; the app does not read 2 GB to start.)"""
    path = model_path(model, models_dir)
    return path if path.is_file() and has_size(path, model.size_bytes) else None


def has_size(path: Path, size: int | None) -> bool:
    """Whether the file *path* has *size* bytes (None: any size); False when it cannot be looked at. The one check of a
    model file's size, `model_file`'s and the translator's before a start (`ChatTranslator._file_fits`)."""
    if size is None:
        return True
    try:
        return Path(path).stat().st_size == int(size)
    except (OSError, TypeError, ValueError):
        return False


def installed(models_dir: Path | str) -> list[TranslatorModel]:
    """The models whose file is under *models_dir* (`model_file`), in `MODELS`' order. What the installer recorded
    (``translator_models.json``) decides nothing here: the files do."""
    return [model for model in MODELS if model_file(model, models_dir) is not None]


def installed_ids(models_dir: Path | str) -> list[str]:
    """The ids of `installed` (what `choose` is given)."""
    return [model.id for model in installed(models_dir)]


# The target languages PLaMo 3 Translate cannot write (the window's names, `taslation.ui.constants.LANGUAGES`, and
# the other ways a settings file may spell them, lower case): they go to Qwen.
QWEN_LANGUAGES = frozenset({"portuguese (brazil)", "portuguese", "brazilian portuguese", "portuguese (brazilian)",
                            "pt", "pt-br", "turkish", "tr"})

# A target language (lower case: the window's names and a few other spellings) -> PLaMo's code for it, as its chat
# template wants one: lower case, two or three letters, a script after a hyphen where it needs one. Every target
# language of the window but the two of `QWEN_LANGUAGES` is here; a language PLaMo has no code for goes to Qwen too.
PLAMO_CODES: dict[str, str] = {
    "english": "en", "spanish": "es", "french": "fr", "german": "de", "italian": "it", "russian": "ru",
    "polish": "pl", "dutch": "nl", "indonesian": "id", "vietnamese": "vi", "thai": "th",
    "chinese (simplified)": "zh-hans", "simplified chinese": "zh-hans", "chinese": "zh-hans",
    "chinese (traditional)": "zh-hant", "traditional chinese": "zh-hant",
    "korean": "ko", "arabic": "ar", "hebrew": "he", "hindi": "hi", "bengali": "bn", "japanese": "ja",
    # beyond the window's list, for a settings file that names them (PLaMo's README, "Supported Languages")
    "azerbaijani": "az", "belarusian": "be", "bulgarian": "bg", "catalan": "ca", "cebuano": "ceb", "estonian": "et",
    "basque": "eu", "persian": "fa", "gujarati": "gu", "croatian": "hr", "hungarian": "hu", "armenian": "hy",
    "javanese": "jv", "georgian": "ka", "kazakh": "kk", "khmer": "km", "lithuanian": "lt", "latvian": "lv",
    "malayalam": "ml", "marathi": "mr", "malay": "ms", "burmese": "my", "nepali": "ne", "punjabi": "pa",
    "sinhala": "si", "slovak": "sk", "slovenian": "sl", "serbian": "sr", "swahili": "sw", "tamil": "ta",
    "telugu": "te", "tagalog": "tl", "urdu": "ur", "uzbek": "uz",
}


def _key(language: Any) -> str:
    return " ".join(str(language or "").split()).lower()


def plamo_code(target_language: str) -> str | None:
    """PLaMo's language code for *target_language* (``"Chinese (Simplified)"`` -> ``"zh-hans"``); None for a language
    PLaMo cannot write or has no code for. A language given as a code PLaMo knows ("en", "zh-hant") is that code."""
    key = _key(target_language)
    if key in QWEN_LANGUAGES:
        return None
    if key in PLAMO_CODES:
        return PLAMO_CODES[key]
    return key if key in PLAMO_CODES.values() else None


def model_for_language(target_language: str) -> TranslatorModel:
    """The model *target_language* is translated with: `QWEN` for Brazilian Portuguese and Turkish (and any language
    PLaMo has no code for), `PLAMO` for every other."""
    return PLAMO if plamo_code(target_language) is not None else QWEN


def is_auto(setting: Any) -> bool:
    """Whether the setting ``translator_model`` leaves the choice to the target language (``"auto"``, or nothing)."""
    return _key(setting) in ("", AUTO)


def by_id(model_id: Any) -> TranslatorModel | None:
    """The known model whose id is *model_id* (with or without a ":latest" tag, as Ollama wrote them); None for any
    other."""
    text = str(model_id or "").strip()
    for model in MODELS:
        if text == model.id or (":" not in model.id and text == f"{model.id}:latest"):
            return model
    return None


def wanted_name(setting: Any, target_language: str) -> str:
    """The id of the model the setting ``translator_model`` asks for with *target_language*: the language's model
    (`model_for_language`) for ``"auto"``, else the setting itself."""
    return model_for_language(target_language).id if is_auto(setting) else str(setting).strip()


def _installed(models: Iterable[str] | None, name: str) -> bool:
    return models is not None and any(by_id(m) is not None and by_id(m) is by_id(name) for m in models)


class Choice(NamedTuple):
    """What `choose` decided: *name*, the id of the model to translate with (the wanted one when nothing can be used:
    the request then says it is missing); *model*, the known model it is; *problem*, what to tell the reader (None
    when all is well)."""

    name: str
    model: TranslatorModel | None
    problem: Message | None = None


def missing_message(model: TranslatorModel, target_language: str) -> Message:
    """``translator.model_missing``: the model *target_language* needs is not installed, and nothing can stand in."""
    return Message("translator.model_missing", model=model.id, name=model.display_name,
                   language=str(target_language))


def choose(setting: Any, target_language: str, installed: Iterable[str] | None) -> Choice:
    """The model to translate *target_language* with, given the setting ``translator_model`` and the ids of the models
    installed (*installed*, `installed_ids`; None decides nothing: the wanted model then).

    With ``"auto"``: the language's model when it is installed; else, for a language PLaMo writes, Qwen when that is
    installed (``translator.other_model``: Qwen writes every language, a little less well); else the language's model
    all the same, and ``translator.model_missing`` (PLaMo cannot stand in for Qwen: it cannot write those languages).
    A model named by the setting is that one, installed or not (``translator.model_missing`` when it is not)."""
    if not is_auto(setting):
        model = by_id(setting)
        if model is None:  # (the settings refuse any other: `Settings.validate`)
            model = model_for_language(target_language)
        if installed is not None and not _installed(installed, model.id):
            return Choice(model.id, model, missing_message(model, target_language))
        return Choice(model.id, model)
    wanted = model_for_language(target_language)
    if installed is None or _installed(installed, wanted.id):
        return Choice(wanted.id, wanted)
    if wanted is PLAMO and _installed(installed, QWEN.id):
        return Choice(QWEN.id, QWEN, Message("translator.other_model", model=PLAMO.id, name=PLAMO.display_name,
                                             language=str(target_language), used=QWEN.display_name))
    return Choice(wanted.id, wanted, missing_message(wanted, target_language))


_engines: dict[tuple[str, str], Any] = {}
_engines_lock = threading.Lock()


def engine_for(settings: Any) -> Any:
    """The translation engine of this process for *settings* (`llama_server.Engine`): one per state folder and
    program, made at the first call - every translator of the process, the window's and its checks, uses it, so that
    one server runs at a time. The program is the one installed with TASlation (``<program folder>\\engine``) unless
    ``engine_path`` names another (`llama_server.find_engine`); none found, every start fails with
    ``engine_missing``."""
    from .. import llama_server
    from ..config import REPO_DIR

    exe = llama_server.find_engine(REPO_DIR, getattr(settings, "engine_path", "") or None)
    key = (str(getattr(settings, "state_dir", "") or ""), str(exe or ""))
    with _engines_lock:
        engine = _engines.get(key)
        if engine is None:
            engine = _engines[key] = llama_server.Engine(getattr(settings, "state_dir", None), exe)
        return engine


def known_engine(settings: Any) -> Any:
    """The engine `engine_for` made for *settings*, None when none was made yet (nothing is made here: the setup checks
    read what it last found, `health.check_engine`)."""
    from .. import llama_server
    from ..config import REPO_DIR

    exe = llama_server.find_engine(REPO_DIR, getattr(settings, "engine_path", "") or None)
    with _engines_lock:
        return _engines.get((str(getattr(settings, "state_dir", "") or ""), str(exe or "")))


def engines() -> list[Any]:
    """Every engine `engine_for` made in this process (the report's and the System page's look at what they serve)."""
    with _engines_lock:
        return list(_engines.values())


def forget_engines() -> None:
    """(the tests) The engines `engine_for` made forgotten (finished first: nothing they serve is left running)."""
    with _engines_lock:
        engines = list(_engines.values())
        _engines.clear()
    for engine in engines:
        try:
            engine.finish()
        except Exception:  # noqa: BLE001 - a test's engine that will not finish is let go all the same
            pass


def engine_kind(settings: Any) -> str:
    """The GPU kind of the translation program *settings* find (`llama_server.engine_kind` of `find_engine`, as
    `engine_for` finds it): "cuda", "vulkan", "metal" or "" - from its files alone."""
    from .. import llama_server
    from ..config import REPO_DIR

    return llama_server.engine_kind(llama_server.find_engine(REPO_DIR, getattr(settings, "engine_path", "") or None))


def on_gpu(settings: Any) -> bool:
    """Whether the translation engine runs on the GPU for *settings*: ``translator_device`` "gpu" always, "cpu"
    never; else (the default) where this computer has an NVIDIA GPU (`devices.nvml_memory_mib`) - or the program is
    the Vulkan build (`engine_kind`: any graphics card; nothing judged of its memory, the engine's fallback decides
    whether it works, `llama_server.Engine._serve_any`), or the Metal build on a Mac whose Apple silicon GPU was found
    (`applegpu.facts`; its memory judged at the start as an NVIDIA card's) - and the judgement at the start did not send
    the model to the processor (`ocr.place.translator_on_processor`, which a GPU the engine could not use makes true
    too: `llama_server.gpu_unusable`)."""
    from ..ocr import place

    device = place.translator_device(settings)
    if device in ("gpu", "cpu"):
        return device == "gpu"
    from .. import applegpu
    from ..devices import nvml_memory_mib
    from ..llama_server import KIND_METAL, KIND_VULKAN

    gpu = nvml_memory_mib() > 0
    if not gpu:
        kind = engine_kind(settings)
        gpu = kind == KIND_VULKAN or (kind == KIND_METAL and applegpu.facts() is not None)
    return gpu and not place.translator_on_processor()


def launch_for(settings: Any, model: TranslatorModel, gpu: bool | None = None) -> Any:
    """The `llama_server.Launch` of *model* for *settings*: its file under the models folder (`model_path`: there or
    not - a start without it fails with ``model_missing``), its context (the chat model's ``translator_num_ctx``, 0 or
    nothing for its own), on the GPU or the processor (*gpu*, else `on_gpu`), the KV cache as the program's GPU kind
    has it (`engine_kind`: the Vulkan and Metal builds' ``q8_0``), the window cache as ``translator_window_cache``
    says ("off": none), the chat template for the chat model."""
    from .. import llama_server

    ctx = model.ctx
    if model.chat:
        try:
            ctx = int(getattr(settings, "translator_num_ctx", 0) or 0) or model.ctx
        except (TypeError, ValueError):
            ctx = model.ctx
    full = str(getattr(settings, "translator_window_cache", "auto") or "auto").strip().lower() != "off"
    return llama_server.Launch.make(model_path(model, settings.models_dir), model.id, ctx,
                                    on_gpu(settings) if gpu is None else bool(gpu), chat=model.chat, full_window=full,
                                    kind=engine_kind(settings))


def make_translator(settings: Any, model: TranslatorModel | str | None = None, *, seed: int | None = None,
                    engine: Any = None) -> Any:
    """The translator for *model* (a `TranslatorModel` or its id; default: the one the settings want for their target
    language, `wanted_name`), set up from *settings* (timeout, temperature, keep_alive, target language) with the
    engine that serves it (*engine*, else the process's: `engine_for`) and its launch (`launch_for`): a
    `PlamoTranslator` for PLaMo, the chat translator (`chat.ChatTranslator`) for Qwen. A model chosen by the language
    carries it as ``auto_model``, so that a missing model is said as ``translator.model_missing``. *seed*: the
    sampling seed for every request (the evaluation tools; the app sends none). Nothing is started here."""
    from .chat import ChatTranslator
    from .plamo import PlamoTranslator

    if model is None:
        model = wanted_name(settings.translator_model, settings.target_language)
    known = model if isinstance(model, TranslatorModel) else by_id(model)
    if known is None:  # (no model of one's own: the settings refuse any other, `Settings.validate`)
        known = model_for_language(settings.target_language)
    launch = launch_for(settings, known)
    common = dict(timeout=settings.translator_timeout, temperature=settings.translator_temperature,
                  target_language=settings.target_language, keep_alive=settings.translator_keep_alive, seed=seed,
                  engine=engine if engine is not None else engine_for(settings), launch=launch,
                  sampling=sampling_of(known))
    if known is PLAMO:
        translator: Any = PlamoTranslator(None, known.id, **common)
    else:
        translator = ChatTranslator(None, known.id, num_ctx=launch.ctx, **common)
    translator.auto_model = known if is_auto(settings.translator_model) else None
    translator.model_size = known.size_bytes  # (a file of another size is no model to start: `ChatTranslator`)
    return translator


def kind_of(translator: Any) -> str:
    """"plamo" for a PLaMo translator, "ollama" for the chat translator (its name, kept from before: the lines kept
    for reuse are filed under it), else the translator's name ("echo", "none", a stand-in's): whether a model change
    needs another translator (`needs_rebuild`)."""
    from .chat import ChatTranslator
    from .plamo import PlamoTranslator

    if isinstance(translator, PlamoTranslator):
        return "plamo"
    if isinstance(translator, ChatTranslator):
        return "ollama"
    return str(getattr(translator, "name", type(translator).__name__))


def follow(translator: Any, settings: Any, name: str, target_language: str) -> Any:
    """The translator to translate *target_language* with the model *name* (an id: what `choose` decided), given the
    one in use, *translator*: that one itself, its ``model`` and ``target_language`` set, while its class is the one
    for *name* (`needs_rebuild`); else a new one (`make_translator`, with *settings* and that language) that takes over
    what the window hung on the old one (``revive``, ``restart``, ``on_status``) and its ``seed``. The
    caller hands a new one to the pipeline (`Pipeline.set_translator`, which lets the old one's model go). A translator
    that is no model's (echo, a test's stand-in) only has ``model`` and ``target_language`` set."""
    if name and needs_rebuild(translator, name):
        fresh = make_translator(settings.with_overrides(target_language=target_language), name,
                                seed=getattr(translator, "seed", None))
        for hook in ("revive", "restart", "on_status"):
            if getattr(translator, hook, None) is not None:
                setattr(fresh, hook, getattr(translator, hook))
        return fresh
    if name:
        translator.model = name
        if kind_of(translator) in ("plamo", "ollama"):
            translator.auto_model = by_id(name) if is_auto(settings.translator_model) else None
    translator.target_language = target_language
    return translator


def needs_rebuild(translator: Any, name: str) -> bool:
    """Whether translating with the model *name* needs another translator than *translator*: one of the models' whose
    class is not the one for *name* (PLaMo or the chat prompts), or that serves another model (its engine's launch is
    its model's). Any other translator (echo, a test's stand-in) is left alone, its ``model`` set as before."""
    kind = kind_of(translator)
    if kind not in ("plamo", "ollama"):
        return False
    if getattr(translator, "launch", None) is not None and by_id(name) is not by_id(getattr(translator, "model", "")):
        return True
    return (kind == "plamo") != (by_id(name) is PLAMO)
