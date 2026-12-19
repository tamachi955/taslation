"""Settings for TASlation.

Defaults are chosen so that nothing leaves the machine and nothing that could
be abused is left behind: translation goes to a llama.cpp server TASlation starts on
this computer's loopback address (`llama_server`), the OCR
model is loaded from a local directory that ``setup_models.py`` filled in
advance, page images only ever live in memory, and the on-disk cache holds
translated text plus bubble geometry keyed by page fingerprints (never images,
never the bubbles' original text).
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_DIR = PACKAGE_DIR.parent


@dataclass(frozen=True)
class OcrModel:
    """One of the OCR's models: where it comes from, its folder under the models folder, the files it cannot read
    without (*required*) and the others that come with it (*notices*), the SHA-256 of its SHA256SUMS at *revision*,
    and its download size. A repository that keeps no SHA256SUMS has its files' own SHA-256 here instead (*sums*:
    name -> SHA-256 at *revision*, every file of *required* and *notices*; *sums_sha256* is then empty)."""

    repo: str
    revision: str
    dirname: str
    required: tuple[str, ...]
    notices: tuple[str, ...]
    sums_sha256: str
    mb: int
    sums: tuple[tuple[str, str], ...] = ()

    def missing(self, models_dir: Path) -> list[str]:
        """The *required* files that are not in this model's folder under *models_dir*."""
        return [name for name in self.required if not (Path(models_dir) / self.dirname / name).is_file()]


# The OCR models. Their weights are CC BY-NC-SA 4.0: never bundled, never fetched by the application; setup_models.py
# fetches them from these exact revisions after a person agreed to the licence (install.ps1).
OCR_CHARSPOT = OcrModel("muscgab/manga-ocr-charspot-small", "72ca29202673880ca9c67b1c02c107535be4472b",
                        "manga-ocr-charspot-small", ("model.safetensors", "vocab.json", "config.json"),
                        ("LICENSE_MODEL", "NOTICE.md"),
                        "4983b5f415556edfbf64cd57385e4520e9ca063dfafc0e58729106df5f2e133e", 44)
OCR_NAR = OcrModel("muscgab/manga-ocr-nar-small", "81ff4f3313263d1da349946a9dd20d14e0fb0e66",
                   "manga-ocr-nar-small", ("model.safetensors", "nar_vocabulary_6817.json", "config.json"),
                   ("LICENSE_MODEL", "NOTICE.md", "THIRD_PARTY_LICENSE_MONKEYOCRV2"),
                   "07b878928bcd4178af6747562680dd7d3cc8c5316d907e9f83e5036bb8727bd4", 217)
# The third reader (`taslation.ocr.cpt`), since 2026-12-07: the mangaOCR network with its input squeezed to 224 x 224
# (docs/OFFLINE_VERIFICATION.md, "The OCR readers against published ones"). Its repository keeps no SHA256SUMS: the
# files' own SHA-256, taken from the files fetched at this revision for the comparison.
OCR_CPT = OcrModel("muscgab/manga-ocr-base-CPT", "783a691a35530dd6d09ca6331b5d58ba9e17bc39",
                   "manga-ocr-base-CPT", ("model.safetensors", "vocab.txt", "config.json"),
                   ("LICENSE_MODEL", "NOTICE.md"), "", 446,
                   (("model.safetensors", "03ba67c51b84d0d87e08055678983f4f9f5ef6e0fc9910302ae39d15d5d77b63"),
                    ("vocab.txt", "a380ec969e2d73858cd84f43cdadb78b8527b12194ea4f797368ac21a24fa98c"),
                    ("config.json", "93a5f3ea83114a3e00e6881d6b17841a637d1783a600a2539c9169ddd13b60df"),
                    ("LICENSE_MODEL", "e66c269d4819aaab34b49ef5220c4ddab6756f21bb5180761a4eb8561f2b7bbd"),
                    ("NOTICE.md", "6e29661fe069208a3539899e47d0b9a32e405912f0b9736111d35bec33d48004")))
# The third reader before it (the same network, its input fitted with the crop's aspect kept). Never fetched any more,
# but read with where an earlier version installed it and manga-ocr-base-CPT is not there yet (`third_reader`): an
# update brings the new one only once the person agreed to the licence again in install.ps1. Its folder is left where
# it is (update.cmd -Back's earlier version reads with it; uninstall.cmd removes the models folder whole).
OCR_CPT_FLEX = OcrModel("muscgab/manga-ocr-base-CPT-flex", "9cc15742f8dc37cb5222a6569839bc774dfc0392",
                        "manga-ocr-base-CPT-flex", ("model.safetensors", "nar_vocabulary_6817.json", "config.json"),
                        ("LICENSE_MODEL", "NOTICE.md"),
                        "6a69b29ea9bbe76b04d9b5beccab994ae82d475a967a32aed7efd089b98c0bab", 444)
OCR_SECOND_READERS = (OCR_NAR, OCR_CPT)
OCR_MODELS = (OCR_CHARSPOT, *OCR_SECOND_READERS)
OCR_MODEL_DIRNAME = OCR_CHARSPOT.dirname
OCR_REQUIRED_FILES = OCR_CHARSPOT.required


def third_reader(models_dir: Path) -> OcrModel | None:
    """The third reader the OCR reads with from *models_dir*: manga-ocr-base-CPT (`OCR_CPT`) where it is complete, else
    the one before it where an earlier version left it (`OCR_CPT_FLEX`), else None."""
    for model in (OCR_CPT, OCR_CPT_FLEX):
        if not model.missing(Path(models_dir)):
            return model
    return None


def reading_models(models_dir: Path) -> tuple[OcrModel, ...]:
    """The second readers *models_dir* holds for the OCR, nar first: (nar, the `third_reader`) - or () where either is
    missing (charspot then reads alone)."""
    third = third_reader(models_dir)
    if third is None or OCR_NAR.missing(Path(models_dir)):
        return ()
    return OCR_NAR, third


@dataclass(frozen=True)
class PagedModel:
    """A model of the page's layout or of its erase: where it comes from, its folder under the models folder, the files
    fetched with their SHA-256 (these repositories keep no sums of their own), its licence as stated and its download
    size; *installed*: what is in the folder once set up, when that is not what was fetched (a checkpoint converted)."""

    repo: str
    revision: str
    dirname: str
    files: tuple[tuple[str, str], ...]
    licence: str
    mb: int
    installed: tuple[str, ...] = ()

    def missing(self, models_dir: Path) -> list[str]:
        """The files of a set-up model that are not in its folder under *models_dir*."""
        names = self.installed or tuple(name for name, _sha in self.files)
        return [name for name in names if not (Path(models_dir) / self.dirname / name).is_file()]


# Never bundled, never fetched by the application; setup_models.py fetches them from these exact revisions and checks
# each file after a person agreed (install.ps1). Licences, lineage and what is not stated: docs/THIRD_PARTY.md.
LAYOUT_MODEL = PagedModel("ogkalu/comic-text-and-bubble-detector", "16e8a622f91fabc6b5b65c96d32d1183f8843546",
                          "comic-text-and-bubble-detector",
                          (("model.safetensors", "037930a861e67870eb345be01b28cc70d7e2b7956528e48ee0ebdb0c093df80d"),
                           ("config.json", "b6d707933e12e9593a7025604be1c95add70a6db371fdd1532e8854e2256e072")),
                          "Apache-2.0", 164)
# LaMa: its checkpoint holds tensors only; setup_models.py reads it once (torch.load, weights_only) and keeps the
# generator as safetensors (`render.lama.convert`), which is all the application reads.
LAMA_MODEL = PagedModel("dreMaz/AnimeMangaInpainting", "2953a4e935bf01ad1471f6cbfd26ab81abeeb92d", "lama-manga",
                        (("lama_large_512px.ckpt", "11d30fbb3000fb2eceae318b75d9ced9229d99ae990a7f8b3ac35c8d31f2c935"),),
                        "MIT", 195, installed=("lama-manga.safetensors",))
PAGE_MODELS = (LAYOUT_MODEL, LAMA_MODEL)

CONFIG_FILENAME = "taslation.toml"
MIN_UI_SCALE, MAX_UI_SCALE = 0.5, 3.0  # the bounds of `Settings.ui_scale`
TEXT_SCALE_RANGE = (0.5, 2.0)  # the bounds of `Settings.text_scale` (the dialogs offer 80-200 %)
HOVER_DELAY_RANGE = (0, 3000)  # the bounds of `Settings.hover_delay_ms` (milliseconds)
# what a bubble's lettering may try where it comes out small or hyphenated (`Settings.fit_tries`, `render.typeset`):
# the line turned 90 degrees, narrower letters, hyphens, running over the bubble's outline
FIT_TRIES = ("turn", "condense", "hyphenate", "overrun")
DEFAULT_FIT_TRIES = ("turn", "condense", "hyphenate")


def default_models_dir() -> Path:
    from .packaged import package_data_dir, packaged

    env = os.environ.get("TASLATION_MODELS_DIR") or os.environ.get("SELFTRANS_MODELS_DIR")  # the old name is still read
    if env:
        return Path(env).expanduser()
    if packaged():  # (an installed package, TRIAL: its program folder is read-only - the package's own data folder,
        data = package_data_dir()  # which Windows removes with it; the state folder's where Windows gives no identity)
        return data / "models" if data is not None else default_state_dir() / "models"
    if (REPO_DIR / "setup_models.py").exists():  # running from a checkout / editable install
        return REPO_DIR / "models"
    return Path.home() / ".taslation" / "models"


def default_state_dir() -> Path:
    env = os.environ.get("TASLATION_STATE_DIR") or os.environ.get("SELFTRANS_STATE_DIR")  # the old name is still read
    if env:
        return Path(env).expanduser()
    new = Path.home() / ".taslation"
    if new.exists():
        return new
    for former in (".selftrans", ".cleantrans"):  # the project's former names: an existing state folder is carried over once
        old = Path.home() / former
        if old.is_dir():
            try:
                old.rename(new)
            except OSError:
                return old
            return new
    return new


class ConfigError(ValueError):
    pass


# settings of older versions: a file that has them still loads, and they do nothing. The second line: the model's own
# notes, its review pass and its shorter versions, removed 2026-11-06 (both translators only translate), and the
# prompt styles for translation-only models ("mt", "index"), removed the same day: the chat prompts only; and the
# viewer's full-screen key, which TASlation pressed at the first read (fullscreen_key), and the reload of a viewer that
# stays black (reload_key, black_reload_*), removed the same day: TASlation presses no key the person did not press.
# The last line: the whole-book mode's (its way of reading and translating, its requests' size and look-ahead, its
# limits and memory, its taskbar flash and sound), removed 2026-11-22 with the mode: the pages turned past go on being
# translated behind the reader (`backlog`) instead
DROPPED_SETTINGS: set[str] = {"first_page_key", "fullscreen_key", "reload_key", "black_reload_wait_s",
                              "black_reload_gap_s", "black_reload_max", "ocr_device", "ocr_batch", "ocr_precision", "ocr_reader", "ocr_reread_below",
                              "ocr_upscale", "ocr_upscale_below",
                              "notes_pages_per_request", "series_notes", "revision_flag_distance", "revision_changes_only",
                              "review_pass", "ollama_prompt_style",
                              "scan_mode", "context_mode", "chunk_bubbles", "lookahead_bubbles", "batch_max_pages",
                              "batch_memory_mb", "flash_when_done", "sound_when_done",
                              "ollama_url", "ollama_host", "ollama_port"}
# (the last of them: Ollama's address, which went in 2.0.0 with Ollama - TASlation starts its own server on a port that
# changes at each start, `llama_server`)
# the settings of TASlation's own window, removed 2026-11-24 with it (the lettering is laid over the viewer's window,
# and every key and click is the viewer's): a file that has them loads, and the log names them once (`from_toml`)
WINDOW_SETTINGS: frozenset[str] = frozenset({
    "see_through", "next_page_key", "prev_page_key", "always_on_top", "over_book", "bubble_zoom", "hover_shows",
    "hover_reveal", "side_indicator", "panel_font_size"})
DROPPED_SETTINGS |= WINDOW_SETTINGS

# the translation settings' names while Ollama served the models (before 2.0.0): a file that has them is read as if it
# had the new names (`with_aliases`), the new name winning where a file has both; nothing writes them again (the
# Settings dialog turns such a line into a note when it writes the new one: `write_settings`)
SETTING_ALIASES: dict[str, str] = {
    "ollama_model": "translator_model", "ollama_timeout": "translator_timeout",
    "ollama_temperature": "translator_temperature", "ollama_num_ctx": "translator_num_ctx",
    "ollama_keep_alive": "translator_keep_alive", "ollama_window_cache": "translator_window_cache",
    "ollama_num_gpu": "translator_device"}


def with_aliases(data: dict[str, Any]) -> dict[str, Any]:
    """*data* (a settings file's keys) with the former names of `SETTING_ALIASES` read as their new ones, where the file
    has not the new one too. ``ollama_num_gpu`` (layers on the GPU) becomes ``translator_device``: "0" the processor,
    any other value the judgement at the start (the engine runs all on the GPU or all on the processor). An
    ``ollama_model`` that is no model TASlation knows (one of the person's own, which the engine cannot serve) is read
    as "auto", and the log says so."""
    out = {k: v for k, v in data.items() if k not in SETTING_ALIASES}
    for old, new in SETTING_ALIASES.items():
        if old not in data or new in data:
            continue
        value = data[old]
        if old == "ollama_num_gpu":
            value = "cpu" if str(value).strip() == "0" else ""
        elif old == "ollama_model":
            from .translate.models import by_id, is_auto

            if not is_auto(value) and by_id(value) is None:
                LOG.info("ollama_model %r is no model TASlation knows: the target language chooses (\"auto\")", value)
                value = "auto"
        out[new] = value
    return out


def _aliases_noted(text: str, values: dict[str, Any]) -> str:
    """*text* of a taslation.toml with each line that sets a former name (`SETTING_ALIASES`) of a key of *values*
    turned into a note, so that the new key the writer sets is the only one."""
    retired = {old for old, new in SETTING_ALIASES.items() if new in values}
    if not retired:
        return text
    lines = text.split("\n")
    for i, line in enumerate(lines):
        m = _ACTIVE_KEY.match(line)
        if m and not line.lstrip().startswith("#") and m.group("key") in retired:
            lines[i] = m.group("lead") + "# " + line[len(m.group("lead")):]
    return "\n".join(lines)


@dataclass
class Settings:
    # --- translation (a llama.cpp server TASlation starts on this computer: `llama_server`) ---
    # "auto": the target language chooses the model (`translate.models`): PLaMo 3 Translate 2B (the PLaMo Community
    # License; 1.8 GB, raw prompts: `translate.plamo`) for every language it writes, Qwen3.5 4B (Apache-2.0, 2.7 GB,
    # the chat prompts) for Brazilian Portuguese and Turkish; or the id of one of the two ("taslation-plamo3-translate-2b",
    # "qwen3.5:4b") for that one whatever the language. See docs/MANUAL.md, the section on choosing the model.
    translator_model: str = "auto"
    translator_timeout: float = 900.0
    translator_temperature: float = 0.2
    translator_num_ctx: int = 16384  # the chat model's context window (0: its own, 16384); PLaMo has its own (8192)
    # How long the translation engine stays loaded after a request: a duration ("30m", "2h") or seconds ("0": it
    # stops after every request). The window's start (`load_model_at_start`) or else the first line to translate
    # starts it, and the window closed stops it; "-1": started at the start, before the OCR model, and never stopped
    # (`translate.chat.never_unloads`). The engine's idle timer (`llama_server.Engine.keep`).
    translator_keep_alive: str = "5m"
    # Where the translation engine runs: "" (the default) where the judgement at the start puts it (`ocr.place`: the
    # GPU when everything fits there, else the processor), "gpu" on the GPU whatever it says, "cpu" on the processor,
    # the GPU left free for something else (several times slower). The engine runs all on the one or all on the other.
    # The file's alone, from the next start: no dialog offers it (an earlier version's System page had "" and "cpu" as
    # Translate on; a file it wrote works as before), and the System page names it where it put the engine where it is
    # (`devices.SET_TEXT`)
    translator_device: str = ""
    # The window loads the translation model at its start, while the OCR model loads (`ui.jobs.loads_at_start`), so
    # that the first page to translate does not wait for it; it then goes as translator_keep_alive says, as after a
    # page. Nothing with translator_keep_alive "0"; the commands never. False: the first line to translate loads it.
    load_model_at_start: bool = True
    # The engine keeps the cache of the translation model's whole window (``--swa-full``) and 256 MiB of earlier
    # prompts in RAM, so that a request goes on from the last one: translation about a quarter faster, for about 130
    # MiB more GPU memory with q8_0 (220 with f16). "auto": unless the OCR readers would leave the GPU for those MiB
    # (`ocr.place`'s rule, asked when the engine starts); "on" always; "off" never.
    translator_window_cache: str = "auto"
    # the llama-server.exe to translate with: empty (the default) for the one installed with TASlation, under
    # <program folder>\engine (`llama_server.find_engine`); else the path of another
    engine_path: str = ""
    target_language: str = "English"
    # live mode: previous pages passed to the model as context (memory only); PLaMo's earlier pairs instead grow from page
    # to page and are cut back rarely (`translate.base.GrowingContext`: 60, then the newest 20); 0: none for either
    context_pages: int = 2

    # the pages turned past, translated behind the reader (`backlog`): previous (source, translation) pairs carried into
    # the next request (PLaMo: as context_pages)
    context_pairs: int = 40

    # --- OCR ---
    models_dir: Path = field(default_factory=default_models_dir)
    ocr_threads: int = 0  # threads the OCR model computes with (0 = torch's default, one per core); while other programs keep the CPU busy, half the cores can be faster
    # where two of the three OCR readers (charspot, nar) run: "auto" (the default) where the judgement at the start puts
    # them (`ocr.place`: on the GPU when everything TASlation puts there fits with a margin), "cpu" always on the CPU,
    # "gpu" on the GPU wherever torch has CUDA. A GPU that fails moves them to the CPU for the session. (A new name:
    # ``ocr_device``, a setting of the OCR before 2026-11-01, is still dropped quietly.)
    ocr_runs_on: str = "auto"
    # what a start does when the GPU's memory is short for everything TASlation puts there (`ocr.place`): "ask" (the
    # default: the start's dialog, `ui.dialogs.gpu_short`) or "processor" (what does not fit runs on the processor, as
    # the dialog's Start on the processor; its "Do not ask again on this computer" sets it)
    gpu_short: str = "ask"
    # the page's models (the OCR readers, the layout model, LaMa) on an Intel GPU - EXPERIMENTAL, where the installer
    # put PyTorch's XPU build in on a person's yes (`taslation.torchdev`): "auto" (the default) uses it where torch
    # finds it, "off" keeps them on the processor without a reinstall. Nothing changes with an NVIDIA GPU or another
    # build
    intel_gpu: str = "auto"
    # the same on an AMD GPU - EXPERIMENTAL, where the installer put AMD's ROCm build of PyTorch in on a person's yes
    # (`taslation.torchdev`): "auto" (the default) uses it where that build finds the GPU and computes there, "off"
    # keeps the page's models on the processor without a reinstall. Nothing changes with an NVIDIA GPU or another
    # build
    amd_gpu: str = "auto"

    # --- detection ---
    white_threshold: int = 225
    dark_threshold: int = 140
    min_bubble_area_ratio: float = 0.0006
    max_bubble_area_ratio: float = 0.20
    min_bubble_size: int = 24  # px, both sides; this and min_short_bubble at the page's scale (render.pagescale)
    min_short_bubble: int = 60  # px; a smaller region read as 1-2 characters is treated as noise (a bubble's short line the OCR is sure of excepted: Pipeline._short_line)
    ocr_min_confidence: float = 0.65  # drop OCR readings whose confidence (the characters' mean heat times their mean classifier probability) is below this: on the gold set 8 of 197 crops without text reach 0.65 alone, lettering about 0.9
    detect_text_blocks: bool = True  # also find text lettered straight onto light areas (no bubble)
    detect_dark_bubbles: bool = True  # also find dark bubbles / light lettering on dark areas
    split_joined_bubbles: bool = True  # bubbles that touch or overlap (one white area): one region per bubble, cut at the neck or at the junction's notches
    take_columns_beyond: bool = False  # dark bubbles: also read a column that goes on past the interior on the bubble's own black (off: speed lines there read as text)
    slant_text: bool = True  # lettering set at a slant: measured, read turned upright and lettered at its slant (off: all upright, as before)
    translate_sfx: bool = True  # also translate short katakana sound effects found outside bubbles
    # the layout model first, the classical detectors adding what it missed: "auto", the default (where lettering on
    # the art is inpainted too, as `art_erase` decides for this computer: the extra regions lie on the art, and the
    # paper fill would damage it; so on a computer without a GPU, or without the two page models installed, the
    # classical detectors alone, as before), "on" (with or without that; on a computer without a GPU, art_erase "auto"
    # then erases with no model, as before: no fill after the page, `Pipeline._build_models`) or "off" (the
    # classical detectors alone, the default of earlier versions)
    detect_model: str = "auto"
    margins: tuple[int, int, int, int] = (0, 0, 0, 0)  # left, top, right, bottom pixels of the capture to ignore

    # --- rendering ---
    font_path: str = ""  # empty = auto-detect (see render.fonts)
    min_font_size: int = 9
    max_font_size: int = 64
    # the lettering's size, book-wide (a book may have its own: `annotations.BOOK_SETTING_KEYS`): under 1.0 every
    # translation smaller by so much, over it larger where the page's sizes held it back, never larger than its bubble
    # holds nor than max_font_size, nor smaller than min_font_size (`Pipeline._scaled_top`); 1.0 sets it as before
    text_scale: float = 1.0
    line_spacing: float = 1.12
    uppercase: bool = False
    # the part of a bubble's lettering the original set larger than the rest is set larger in the translation too:
    # where its counterpart in the translation is found (`locate_large`: one or two requests beside the page's for such
    # a bubble, the words never changed) and the bubble holds both sizes (`render.emphasis`). Off: every translation
    # at one size, and no request for it
    size_emphasis: bool = True
    # the largest size a translation may take: "original" (the default) the size of its own original lettering times
    # the ratio of the script it is set in (`render.typeset.region_cap`; where that was not measured, the book's usual
    # character size so far, else the page's regions measured) - the same lettered alone, as a draft and on the finished
    # page; "page" 1.3 times the page's median for its kind (`typeset.page_caps`), the rule before 2026-11-29, kept for
    # the comparison only and meant to go once it is made. Display lettering, shouts, sound effects and a size the reader
    # set are capped by neither
    size_caps: str = "original"
    readable_font_size: int = 11  # a translation set smaller than this is flagged "small" for review (0 = never)
    # what a bubble's automatic lettering tries where it comes out under readable_font_size or hyphenated, in this
    # order (`FIT_TRIES`; one left out is not tried): "turn" the line turned 90 degrees clockwise in a tall, narrow
    # bubble where that gives clearly larger letters, "condense" letters up to 8 % narrower, "hyphenate" one hyphen a
    # word at the most, never leaving one or two letters, "overrun" the lettering over the bubble's outline, edged in
    # the paper's colour (`render.typeset.fitted_frame`). The translation itself is never shortened to fit. Format >
    # Lettering settings... ticks them, its rows in the order tried; an order of the file's own (by hand, or by an
    # earlier version's arrows) is tried as written and kept by a Save (`ui.dialogs.settings.fit_order`)
    fit_tries: tuple[str, ...] = DEFAULT_FIT_TRIES
    enforce_terms: bool = True  # a translation that misses a rendering from the series sheet is flagged "rendering"
    # flag a translation with a word the dictionary does not know; off by default, as its word lists come from the
    # optional pyspellchecker package, which TASlation does not install (`review.spell_checker`)
    spellcheck: bool = False
    erase_mode: str = "fill"  # "fill" | "inpaint" | "classic" (the erase of before 2026-10-30, byte for byte)
    # with erase_mode "fill", lettering set on the drawing is inpainted by LaMa (bubbles keep their paper): "auto" (the
    # default) as the page is erased where torch has a CUDA GPU, and on a computer without one after the page is shown,
    # on the CPU, while the reader reads (`render.artwork.later_here`, `Pipeline.refine`: the page is shown first as
    # with "off"); "lama" as the page is erased, on the CPU too (about 4 s a screen against 0.6 on a GPU); "off" never.
    # Its weights must be installed for any of it; the rules are `render.artwork.runs_here` and `later_here` (torch is
    # asked only then, never when the settings are read)
    art_erase: str = "auto"

    # --- translation cache (text + geometry only, never images) ---
    state_dir: Path = field(default_factory=default_state_dir)
    cache_enabled: bool = True
    fingerprint_max_distance: int = 36  # Hamming distance (of 320 bits) still considered the same page
    match_min_iou: float = 0.4  # cached bubble vs live bubble overlap needed to reuse a translation
    render_unmatched_cached: bool = False  # draw cached bubbles even where the live page shows no text region
    # a short line translated before in the book or its series (same model and target language) gets that translation
    # again without a request, a person's correction first; kept in the book's cache under a keyed hash of the line,
    # never the Japanese (`linememo`). Off: every line is asked for, and nothing is kept for reuse. Tools > System...,
    # under the translation program's group
    reuse_lines: bool = True

    # --- following the viewer (the reader turns the pages in the viewer: TASlation presses no key) ---
    black_wait_s: float = 30.0  # a viewer black this long may just be loading; then the person is told to reload it
    page_turn_wait_ms: int = 3000  # how long to wait for the viewer to show the next page
    settle_ms: int = 400  # frame must stay unchanged this long before it is processed
    # with follow = "events": a page not in the cache is read from its first new frame and asks the model as soon as a
    # look finds that frame on show still; a frame that changes meanwhile starts it over, and what it stores is kept
    # once the frame has stayed unchanged for twice settle_ms; false: read once the frame has stayed unchanged for
    # settle_ms, as before
    early_start: bool = True
    # a page turned past whose picture was never confirmed (on show too short a time) but that the viewer held - a
    # look after its start still saw it - is read and translated behind the reader all the same, after the pages
    # caught for good and kept apart from the book's cache until the page is shown again and found to be the very
    # same picture (else thrown away and read anew); false: such a page is not caught, as before
    catch_on_sight: bool = True
    # how the reader's page turns are followed with follow = "events" (`ui.turnfollow`): "keys" (the default) - a turn
    # key with the viewer in front, or the wheel over it, seen before the viewer gets it and passed on unchanged, holds
    # the picture on show then as the page left (caught for good behind the reader once the viewer draws another
    # picture), and a new picture is read at once and kept once it has stood still KEEP_SETTLES times settle_ms; no
    # look every auto_interval_ms, no recheck after that (F5 reads the page again) - | "frames" (as before: the
    # viewer's frames watched, early_start and catch_on_sight as above; to be removed once "keys" has been confirmed)
    follow_turns: str = "keys"
    # the work behind the reader (`backlog`): "on" - while it translates a page turned past, the page it would read
    # next is read on a thread of its own beside that translation (`backlog._ReadAhead`: one page at a time, thrown away
    # whole by a turn or when its page leaves the backlog), so that its translation follows at once (the default since
    # 2.0.0, measured with tools/behind_replay.py: docs/DEVELOPMENT.md) - only while the translator runs on the GPU
    # (`backlog.Backlog._reads_ahead`: on the processor it reads after the translation, as "off"); "off" - read after
    # the translation, one step at a time, the order before it
    behind_read_ahead: str = "on"
    # the cut of PLaMo's earlier pairs (past 60, cut back to the newest 20: about one request in 50), after which the
    # server computes everything past the premises again: "on" - the beginning the next request will start from after
    # a cut is computed as soon as the cut is pending - by the translation of the work behind the reader that left it,
    # as it ends (`backlog._CutWarming`), else before that work's next step (`pipeline.Pipeline.warm_cut`), and by a
    # page job that finds it pending while its page is read (`pipeline.Pipeline.warm_for_page`) -, and a request of
    # that work whose beginning the server does not hold has it
    # computed in steps first (`translate.plamo.PlamoTranslator.stepped`), a turn waiting for one step at the most
    # either way (the default since 2.0.0, measured with tools/behind_replay.py: docs/DEVELOPMENT.md) - only while the
    # translator runs on the GPU, as the window's own warming; "off" - neither, the order before it
    warm_cut: str = "on"
    # the graphics card kept ready for the next page (`gpuwake`), so that a card idle while the person read answers the
    # page's work at once (the layout model about 70 instead of 200 to 400 ms a page unit on a 6 GB card, the
    # translation program's prompt part about 60 to 110 instead of 180 to 310 ms, 2026-12-03): "on" - while the viewer
    # is in front and nothing of TASlation's uses the card, the layout model runs on a blank square every 0.15 s (the
    # card at about 95 W instead of 27 on the test card), stopped the moment real work begins; "turn" - only at a
    # turn input (a turn key, a wheel tick, a click on the viewer), back to back until the page's own detection begins
    # (1.5 s at the most); "off" - nothing. Only with the layout model loaded on the GPU (and for "on" the translation
    # program on the GPU too), never on the processor
    wake_gpu: str = "on"

    # --- app ---
    # the mode at the start (the left side pane's Reader mode, `ui.see_edit`): "translator" (editing: the page's
    # regions take the mouse, the viewer the keys only) | "reader" (Reader mode: every click and the wheel the
    # viewer's); a book's own choice, kept as it is switched, comes first (the Settings dialog's "Start in Reader mode")
    role: str = "translator"
    # the key of Add a place to translate (Insert at first; Tools > Shortcut keys... gives it another, `ui.shortcuts`)
    # adds a text area, as Edit > Add a place to translate does (`ui.see_edit`): held only while the viewer is the
    # window in front (`capture.seethrough.SeeThrough.set_add_key`); off, that key stays the viewer's (the key of Drop
    # the chosen regions is held while a region is selected in editing whatever this says: `set_delete_key`). The
    # file's alone: no dialog offers it (an earlier version's View > Appearance... wrote it off); Tools > Shortcut
    # keys... says where it is off (`ui.shortcuts.off_by_file`), and its No key gives the action no key
    add_area_key: bool = True
    ui_language: str = ""  # language of the window (a code from i18n.UI_LANGUAGES); empty = the first-start choice
    # the size of the text of TASlation's dialogs, times what Windows sets for the monitor (1.0 = as Windows has it;
    # `ui.scaling`); the side panes follow the viewer's monitor's scaling
    ui_scale: float = 1.0
    # the colours of TASlation's dialogs and menus (`ui.theme`): "system" (as Windows has its apps: the app mode, read
    # from the registry), "light" (Windows' own look) or "dark"; Windows' high contrast comes first, whatever this says
    theme: str = "system"
    auto_interval_ms: int = 700
    # the right side pane at the right edge of the viewer's area (`ui.seethrough`): the indicators - the state, the
    # pages left, the column of the pages of this sitting -, shown or not; the switch in View and the Settings dialog
    # write it here, kept for the next starts
    see_through_indicators: bool = True
    # how long the pointer rests on a bubble's lettering before it gives way to the original under it
    # (`capture.seethrough.SeeThrough.set_hover_delay`): 0, at once; HOVER_DELAY_RANGE. The file's alone (an earlier
    # version's View > Appearance... had it)
    hover_delay_ms: int = 450
    follow: str = "events"  # how the viewer is followed: "events" (Windows: every auto_interval_ms only while the viewer itself is in front, never while neither is) | "poll" (every auto_interval_ms)
    # whether the window looks for a new version when it starts (`ui.updates`): "off" (the default: only Help > Check
    # for updates... asks, when it is chosen) or "daily" (at most once a day, by check_update.py in a process of its
    # own, which asks GitHub for one small file; the window's own process stays offline). install.ps1 asks once.
    update_check: str = "off"
    # the session's analysis log, numbers only (`taslation.analysis`: <state dir>/analysis.jsonl): "auto" (the default:
    # written when TASlation runs from a source checkout, never in an installed copy), "on" or "off". In no dialog.
    analysis_log: str = "auto"
    debug: bool = False

    # --- where these came from (never keys of the file: `INTERNAL_FIELDS`) ---
    config_path: Path | None = field(default=None, compare=False, repr=False)  # the taslation.toml read (None: none)
    ignored_keys: tuple[str, ...] = field(default=(), compare=False, repr=False)  # its keys this version does not know

    # ------------------------------------------------------------------
    @property
    def ocr_model_dir(self) -> Path:
        return Path(self.models_dir) / OCR_MODEL_DIRNAME

    @property
    def fonts_dir(self) -> Path:
        return Path(self.models_dir) / "fonts"

    @property
    def cache_dir(self) -> Path:
        return Path(self.state_dir) / "cache"

    @property
    def annotations_dir(self) -> Path:
        return Path(self.state_dir) / "annotations"

    @property
    def glossary_dir(self) -> Path:
        return Path(self.state_dir) / "glossary"

    def validate(self) -> None:
        if self.erase_mode not in ("fill", "inpaint", "classic"):
            raise ConfigError("erase_mode must be 'fill', 'inpaint' or 'classic'")
        if self.art_erase not in ("auto", "lama", "off"):
            raise ConfigError("art_erase must be 'auto', 'lama' or 'off'")
        if self.detect_model not in ("auto", "on", "off"):
            raise ConfigError("detect_model must be 'auto', 'on' or 'off'")
        if self.ocr_runs_on not in ("auto", "cpu", "gpu"):
            raise ConfigError("ocr_runs_on must be 'auto', 'cpu' or 'gpu'")
        if self.gpu_short not in ("ask", "processor"):
            raise ConfigError("gpu_short must be 'ask' or 'processor'")
        if self.intel_gpu not in ("auto", "off"):
            raise ConfigError("intel_gpu must be 'auto' or 'off'")
        if self.amd_gpu not in ("auto", "off"):
            raise ConfigError("amd_gpu must be 'auto' or 'off'")
        if self.translator_window_cache not in ("auto", "off", "on"):
            raise ConfigError("translator_window_cache must be 'auto', 'off' or 'on'")
        if self.translator_device not in ("", "gpu", "cpu"):
            raise ConfigError("translator_device must be empty (the judgement at the start decides), 'gpu' or 'cpu'; "
                              f"got {self.translator_device!r}")
        from .translate.models import MODELS, by_id, is_auto
        from .translate.chat import keep_alive_value

        if not is_auto(self.translator_model) and by_id(self.translator_model) is None:
            raise ConfigError("translator_model must be 'auto' or one of: "
                              f"{', '.join(m.id for m in MODELS)}; got {self.translator_model!r}")
        try:
            keep_alive_value(self.translator_keep_alive)
        except ValueError as e:
            raise ConfigError("translator_keep_alive must be a duration such as '30m' or '2h', or seconds such as "
                              "'600' ('-1': never stop, '0': stop after every request); "
                              f"got {self.translator_keep_alive!r}") from e
        if self.min_font_size < 4 or self.max_font_size < self.min_font_size:
            raise ConfigError("font sizes out of range")
        if self.readable_font_size and not self.min_font_size <= self.readable_font_size <= self.max_font_size:
            raise ConfigError("readable_font_size must be 0 or between the minimum and maximum font sizes")
        if self.size_caps not in ("original", "page"):
            raise ConfigError("size_caps must be 'original' or 'page'")
        tries = self.fit_tries
        if (not isinstance(tries, tuple) or any(t not in FIT_TRIES for t in tries)
                or len(set(tries)) != len(tries)):
            raise ConfigError(f"fit_tries must name each of {', '.join(FIT_TRIES)} once at the most, in the order "
                              f"they are tried (none: nothing is tried); got {tries!r}")
        if not TEXT_SCALE_RANGE[0] <= float(self.text_scale) <= TEXT_SCALE_RANGE[1]:
            raise ConfigError(f"text_scale must be between {TEXT_SCALE_RANGE[0]} and {TEXT_SCALE_RANGE[1]} (1.0: as it fits)")
        if any(m < 0 for m in self.margins):
            raise ConfigError("margins must be >= 0")
        if float(self.black_wait_s) <= 0:
            raise ConfigError("black_wait_s must be more than 0")
        if not MIN_UI_SCALE <= float(self.ui_scale) <= MAX_UI_SCALE:
            raise ConfigError(f"ui_scale must be between {MIN_UI_SCALE} and {MAX_UI_SCALE} (1.0: as Windows sets it)")
        if self.theme not in ("system", "light", "dark"):
            raise ConfigError("theme must be 'system', 'light' or 'dark'")
        if self.follow not in ("events", "poll"):
            raise ConfigError("follow must be 'events' or 'poll'")
        if self.follow_turns not in ("keys", "frames"):
            raise ConfigError("follow_turns must be 'keys' or 'frames'")
        if self.behind_read_ahead not in ("on", "off"):
            raise ConfigError("behind_read_ahead must be 'on' or 'off'")
        if self.warm_cut not in ("on", "off"):
            raise ConfigError("warm_cut must be 'on' or 'off'")
        if self.wake_gpu not in ("on", "turn", "off"):
            raise ConfigError("wake_gpu must be 'on', 'turn' or 'off'")
        if self.role not in ("reader", "translator"):
            raise ConfigError("role must be 'reader' or 'translator'")
        if self.update_check not in ("off", "daily"):
            raise ConfigError("update_check must be 'off' or 'daily'")
        if self.analysis_log not in ("auto", "on", "off"):
            raise ConfigError("analysis_log must be 'auto', 'on' or 'off'")
        delay = self.hover_delay_ms
        if (not isinstance(delay, int) or isinstance(delay, bool)
                or not HOVER_DELAY_RANGE[0] <= delay <= HOVER_DELAY_RANGE[1]):
            raise ConfigError(f"hover_delay_ms must be a whole number of milliseconds from {HOVER_DELAY_RANGE[0]} to "
                              f"{HOVER_DELAY_RANGE[1]} (450: as before, 0: at once); got {delay!r}")
        if self.ui_language:
            from .i18n import UI_LANGUAGES

            if self.ui_language not in UI_LANGUAGES:
                raise ConfigError(f"ui_language must be one of: {', '.join(UI_LANGUAGES)}")

    def with_overrides(self, **overrides: Any) -> "Settings":
        clean = {k: v for k, v in overrides.items() if v is not None}
        return replace(self, **_coerce(clean))

    # ------------------------------------------------------------------
    @staticmethod
    def config_file(path: Path | str | None = None) -> Path | None:
        """The ``taslation.toml`` that `load` reads: *path* (``--config``) when given, else the first that exists of
        ``./taslation.toml`` in the working directory, the one at the root of a checkout and
        ``<state dir>/taslation.toml`` (``~/.taslation``, or ``TASLATION_STATE_DIR``: an installed program's place
        for it); None for none (the defaults). ConfigError when *path* is given and is no file."""
        if path is not None:
            if not Path(path).is_file():
                raise ConfigError(f"config file not found: {path}")
            return Path(path)
        from .packaged import packaged

        # (an installed package's program folder, TRIAL, is read-only and holds none: never looked in)
        program = () if packaged() else (REPO_DIR / CONFIG_FILENAME,)
        for cand in (Path.cwd() / CONFIG_FILENAME, *program, default_state_dir() / CONFIG_FILENAME):
            if cand.is_file():
                return cand
        return None

    @classmethod
    def load(cls, path: Path | str | None = None) -> "Settings":
        """Load ``taslation.toml`` (`config_file`: ``--config``, the working directory, a checkout's root, the state
        directory). No file = defaults."""
        found = cls.config_file(path)
        return cls() if found is None else cls.from_toml(found)

    @classmethod
    def from_toml(cls, path: Path) -> "Settings":
        """The settings of the file at *path* (``config_path``). A key this version does not know is no reason to stop:
        it is left out and named in ``ignored_keys`` (the window says so once, the command line on every run); the
        settings of older versions (`DROPPED_SETTINGS`) are left out without a word. A file that is no TOML, or a
        value that does not fit its setting, is a ConfigError."""
        data = with_aliases(_file_table(path))
        window = sorted(set(data) & WINDOW_SETTINGS)
        if window:
            LOG.info("settings of TASlation's former window left out (they do nothing now): %s", ", ".join(window))
        unknown = tuple(sorted(set(data) - setting_names() - DROPPED_SETTINGS))
        values = {k: v for k, v in data.items() if k in setting_names()}
        try:
            return cls(**_coerce(values), config_path=Path(path), ignored_keys=unknown)
        except (TypeError, ValueError) as e:
            raise ConfigError(f"a value in {path} does not fit its setting: {e}") from None

    def changed_from_defaults(self) -> dict[str, Any]:
        """The settings that differ from the defaults (the file's and the command line's), by name."""
        default = Settings(state_dir=self.state_dir, models_dir=self.models_dir)
        return {name: getattr(self, name) for name in sorted(setting_names())
                if getattr(self, name) != getattr(default, name)}


INTERNAL_FIELDS = frozenset({"config_path", "ignored_keys"})  # fields of `Settings` that no file sets
EXAMPLE_FILENAME = "taslation.toml.example"


def setting_names() -> frozenset[str]:
    """The keys a taslation.toml may set: the fields of `Settings` but `INTERNAL_FIELDS`."""
    return frozenset(f.name for f in fields(Settings)) - INTERNAL_FIELDS


def _file_table(path: Path | str) -> dict[str, Any]:
    """The keys of the file at *path*: its ``[taslation]`` table when it has one, else its top level."""
    import tomllib

    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path} is not a valid settings file: {e}") from None
    if "taslation" in data and isinstance(data["taslation"], dict):
        data = data["taslation"]
    return data


# ---------------------------------------------------------------- the file written by the Settings dialog

def settings_file(settings: Settings | None = None) -> Path:
    """The taslation.toml the Settings dialog writes and opens: the one *settings* were read from, else the first the
    loader finds (`Settings.config_file`), else ``taslation.toml`` in the state folder - the loader's last place, which
    an update of the program files leaves alone."""
    kept = getattr(settings, "config_path", None)
    if kept is not None:
        return Path(kept)
    found = Settings.config_file()
    if found is not None:
        return found
    state = Path(settings.state_dir) if settings is not None else default_state_dir()
    return state / CONFIG_FILENAME


_ACTIVE_KEY = re.compile(r"^(?P<lead>[ \t]*)(?P<key>[A-Za-z_][A-Za-z0-9_-]*)(?P<eq>[ \t]*=[ \t]*)(?P<rest>.*)$")
_COMMENTED_KEY = re.compile(r"^(?P<lead>[ \t]*)#[ \t]?(?P<key>[A-Za-z_][A-Za-z0-9_-]*)(?P<eq>[ \t]*=[ \t]*)(?P<rest>.*)$")
_TABLE = re.compile(r"^[ \t]*\[\[?[ \t]*(?P<name>[^\]]+?)[ \t]*\]\]?[ \t]*(#.*)?$")

NEW_FILE_HEADER = """# TASlation's settings. Format > Lettering settings..., View > Appearance... and Tools > System...
# change the common ones; this file has them all.
# A line that starts with "#" is a note, or a setting left at its default: delete the "#" before a setting
# to change it. TASlation reads this file when it starts.
"""


def new_settings_text(example: Path | None = None) -> str:
    """The text of a new taslation.toml: `NEW_FILE_HEADER`, then the example (``taslation.toml.example`` of the
    program) with every setting turned into a note that names its default - so that nothing in a new file holds a
    default fast that a later version changes - or the header alone where the program has no example."""
    path = Path(example) if example is not None else REPO_DIR / EXAMPLE_FILENAME
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return NEW_FILE_HEADER
    out = []
    for line in lines:
        if _ACTIVE_KEY.match(line) and not line.lstrip().startswith("#"):
            out.append("# " + line)
        else:
            out.append(line)
    return NEW_FILE_HEADER + "\n" + "\n".join(out) + "\n"


def create_settings_file(path: Path | str, example: Path | None = None) -> bool:
    """A taslation.toml at *path* made from the example (`new_settings_text`) when there is none; whether one was made."""
    from .atomic import write_atomic

    target = Path(path)
    if target.exists():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(target, new_settings_text(example).encode("utf-8"))
    return True


def toml_value(value: Any) -> str:
    """*value* as TOML writes it: true/false, a number, a string in double quotes (JSON's escapes are TOML's), an
    array of these."""
    import json

    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        text = repr(value)
        return text if any(c in text for c in ".eE") or text in ("inf", "-inf", "nan") else text + ".0"
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(toml_value(v) for v in value) + "]"
    return json.dumps(str(value), ensure_ascii=False)


def _value_end(rest: str) -> int | None:
    """Where the value at the start of *rest* (what follows a key's ``=``) ends; None for one this writer does not
    edit (a multi-line string or array)."""
    if rest.startswith(('"""', "'''")):
        return None
    i, depth, quote = 0, 0, ""
    while i < len(rest):
        c = rest[i]
        if quote:
            if c == "\\" and quote == '"':
                i += 2
                continue
            if c == quote:
                quote = ""
                if depth == 0:
                    return i + 1
        elif c in "\"'":
            quote = c
        elif c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return i + 1
        elif c == "#" and depth == 0:
            return len(rest[:i].rstrip())
        i += 1
    if quote or depth:
        return None
    return len(rest.rstrip())


def _with_value(match: re.Match, value: str) -> str | None:
    """The key's line of *match* with *value* in place of its own, its note kept where it was (when there is room)."""
    rest = match.group("rest")
    end = _value_end(rest)
    if end is None:
        return None
    note = rest[end:].lstrip()
    head = match.group("lead") + match.group("key") + match.group("eq") + value
    if not note:
        return head
    column = match.start("rest") + end + (len(rest[end:]) - len(note))  # where the note began
    return head + " " * max(2, column - len(head)) + note if note.startswith("#") else None


def edit_settings_text(text: str, values: dict[str, Any]) -> str:
    """*text* of a taslation.toml with each of *values* (setting -> value) set: a key's own line gets the new value
    (its note kept), else a line where it is a note (``# key = ...``) becomes the setting, else a line is added at the
    end of the settings (the ``[taslation]`` table when the file has one). Every other line stays as it was."""
    lines = text.splitlines()
    tables = [(i, m.group("name")) for i, line in enumerate(lines) if (m := _TABLE.match(line))]
    named = [i for i, name in tables if name.strip("\"' ") == "taslation"]
    if named:
        first = named[0] + 1
        later = [i for i, _name in tables if i > named[0]]
        last = later[0] if later else len(lines)
    else:
        first, last = 0, tables[0][0] if tables else len(lines)
    for key, value in values.items():
        rendered = toml_value(value)
        done = False
        for pattern in (_ACTIVE_KEY, _COMMENTED_KEY):
            for i in range(first, last):
                if pattern is _ACTIVE_KEY and lines[i].lstrip().startswith("#"):
                    continue
                m = pattern.match(lines[i])
                if m and m.group("key") == key:
                    edited = _with_value(m, rendered)
                    if edited is not None:
                        lines[i] = edited
                        done = True
                        break
            if done:
                break
        if not done:
            at = last
            while at > first and not lines[at - 1].strip():  # before the blank lines that end the part
                at -= 1
            lines.insert(at, f"{key} = {rendered}")
            last += 1
    return "\n".join(lines) + "\n"


def write_settings(path: Path | str, values: dict[str, Any], example: Path | None = None) -> Path:
    """*values* (setting -> value) written into the taslation.toml at *path* (made from the example first when there
    is none: `create_settings_file`), its notes and its other lines kept (`edit_settings_text`). The new text is read
    back before it replaces the file: each value must come back as it was given and the settings must validate, else
    ConfigError and the file is left as it was. The file written."""
    import tomllib

    from .atomic import write_atomic

    target = Path(path)
    unknown = sorted(set(values) - setting_names())
    if unknown:
        raise ConfigError(f"unknown settings: {', '.join(unknown)}")
    create_settings_file(target, example)
    with open(target, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8-sig")
    new = edit_settings_text(_aliases_noted(text, values), values)
    try:
        data = tomllib.loads(new)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"the settings could not be written into {target}: {e}") from None
    if "taslation" in data and isinstance(data["taslation"], dict):
        data = data["taslation"]
    data = with_aliases(data)
    for key, value in values.items():
        if _coerce({key: data.get(key)}).get(key) != _coerce({key: value}).get(key):
            raise ConfigError(f"the setting {key} could not be written into {target}")
    known = {k: v for k, v in data.items() if k in setting_names()}
    Settings(**_coerce(known)).validate()
    if "\r\n" in text:  # a file kept with Windows line ends keeps them
        new = new.replace("\r\n", "\n").replace("\n", "\r\n")
    write_atomic(target, new.encode("utf-8"))
    return target


def _coerce(data: dict[str, Any]) -> dict[str, Any]:
    out = dict(data)
    for key in ("models_dir", "state_dir"):
        if key in out:
            out[key] = Path(str(out[key])).expanduser()
    if "margins" in out:
        m = out["margins"]
        if isinstance(m, str):
            m = [int(x) for x in m.replace(" ", "").split(",") if x]
        m = tuple(int(x) for x in m)
        if len(m) != 4:
            raise ConfigError("margins must be four integers: left, top, right, bottom")
        out["margins"] = m
    if "font_path" in out and out["font_path"] is not None:
        out["font_path"] = str(out["font_path"])
    tries = out.get("fit_tries")
    if isinstance(tries, str):  # (on the command line or in an old note: "turn, condense, hyphenate")
        tries = [t for t in tries.replace(" ", "").split(",") if t]
    if isinstance(tries, list):
        out["fit_tries"] = tuple(str(t).strip().lower() for t in tries)
    keep_alive = out.get("translator_keep_alive")
    if isinstance(keep_alive, (int, float)) and not isinstance(keep_alive, bool):
        out["translator_keep_alive"] = str(keep_alive)  # translator_keep_alive = -1 in the file: seconds, as "-1"
    return out
