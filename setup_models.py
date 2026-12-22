#!/usr/bin/env python
"""One-time model download for TASlation.

This is the ONLY part of TASlation that uses the network, and it is a separate
script you run once, by hand. It fetches:

* the three OCR models (muscgab/manga-ocr-charspot-small, muscgab/manga-ocr-nar-small, muscgab/manga-ocr-base-CPT)
  from Hugging Face, each into its folder under ``<models>`` (about 700 MB in all), at fixed revisions and checked
  against their SHA256SUMS (manga-ocr-base-CPT's repository keeps none: against its files' SHA-256 pinned in
  taslation/config.py); one already there stays. Their weights are CC BY-NC-SA 4.0: non-commercial use only, so a
  person agrees first (install.ps1 asks; run by hand, this script asks). The third reader before manga-ocr-base-CPT,
  manga-ocr-base-CPT-flex, is never fetched any more; a folder of it an earlier version left stays where it is, and
  TASlation reads with it until manga-ocr-base-CPT is there;
* the layout model and the inpainting model (ogkalu/comic-text-and-bubble-detector, Apache-2.0;
  dreMaz/AnimeMangaInpainting, LaMa, MIT; about 360 MB), each into its folder under ``<models>``, at fixed revisions and
  checked file by file, after a person agreed too (Enter agrees where torch has a CUDA GPU, which both models then run
  on by default, and does not elsewhere: there LaMa only fills in after the page is shown, and the layout model is not
  used by default). LaMa's checkpoint is read once, as tensors only, and kept as
  safetensors (``taslation.render.lama.convert``); the checkpoint is then deleted. Without them TASlation reads and
  erases as it did before them;
* optionally (``--font``) the OFL-licensed Comic Neue Bold and Bold Italic fonts from the
  google/fonts repository on GitHub, for nicer lettering, and (``--fonts``)
  the Noto Sans family for non-Latin target languages;
* with ``--translator-for LANGUAGE``, the translation model translating into LANGUAGE needs, and nothing else: PLaMo 3
  Translate 2B (pfnet/plamo-3-translate-2b-GGUF, the PLaMo Community License, about 1.8 GB) for every language but two,
  after a person agreed to its licence (its licence texts, from the same revision, saved beside it), or for Portuguese
  (Brazil) and Turkish Qwen3.5 4B (lmstudio-community/Qwen3.5-4B-GGUF, Apache-2.0, about 2.7 GB): one GGUF file at a
  fixed revision, checked against its size and SHA-256 and put at ``<models>\\translators\\<folder>\\<file>``
  (`taslation.translate.models`), where TASlation's translation program reads it;
* with ``--engine cpu|cuda|vulkan``, the translation program: llama.cpp's server from the release ``engine-pin.json``
  names (llama.cpp's own GitHub releases) in that build (on Windows Vulkan's for a GPU of any maker, with TASlation's
  ggml-vulkan.dll in place of the release's, else the CPU build; on Linux CUDA's for an NVIDIA GPU, Vulkan's for another
  maker's, else the CPU build: install.ps1 chooses, install.sh on Linux and macOS), the variant's files checked against their size and
  SHA-256, unpacked into a folder of its own and put in place as ``<app folder>\\engine`` only when complete, without
  the programs TASlation never runs (`install_engine`); on Linux and macOS the build the pin names for that system
  (its ``systems``: the CPU build everywhere, the Vulkan build on Linux, the CUDA build on Linux x64).

The TASlation application itself never imports this file and never touches the
network; it loads the model from the local directory this script fills.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import http.client
import json
import os
import re
import shutil
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))
from taslation import llama_server, osys  # noqa: E402
from taslation import translator_install as tinstall  # noqa: E402
from taslation.config import (OCR_CPT, OCR_CPT_FLEX, OCR_MODELS, PAGE_MODELS, ConfigError, OcrModel,  # noqa: E402
                              PagedModel, Settings, default_models_dir, default_state_dir)
from taslation.translate.models import (AUTO, MODELS, PLAMO, TranslatorModel, by_id, model_file,  # noqa: E402
                                        model_for_language, model_path, wanted_name)

OCR_TERMS = f"""The OCR models ({', '.join(m.dirname for m in OCR_MODELS)}; about {sum(m.mb for m in OCR_MODELS) // 100 * 100} MB) are free for non-commercial use only.
Their weights are licensed under CC BY-NC-SA 4.0: https://creativecommons.org/licenses/by-nc-sa/4.0/
TASlation cannot read pages without them."""
PAGE_TERMS = f"""The layout and inpainting models ({', '.join(m.dirname for m in PAGE_MODELS)}; about {sum(m.mb for m in PAGE_MODELS) // 10 * 10} MB)
find lettering on the drawing and take it out. The layout model is tagged Apache-2.0, the inpainting model (LaMa) MIT.
Neither says where its training images come from. See docs/THIRD_PARTY.md.
TASlation works without them, as it did before them."""

GOOGLE_FONTS = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FONT_BASE = GOOGLE_FONTS + "comicneue/"
FONT_FILES = ("ComicNeue-Bold.ttf", "ComicNeue-BoldItalic.ttf", "OFL.txt")
# Noto Sans per script (variable fonts, SIL Open Font License 1.1): directory -> file name.
NOTO_FONTS = {
    "notosans": "NotoSans[wdth,wght].ttf",
    "notosanssc": "NotoSansSC[wght].ttf",
    "notosanstc": "NotoSansTC[wght].ttf",
    "notosansjp": "NotoSansJP[wght].ttf",
    "notosanskr": "NotoSansKR[wght].ttf",
    "notosansthai": "NotoSansThai[wdth,wght].ttf",
    "notosansarabic": "NotoSansArabic[wdth,wght].ttf",
    "notosanshebrew": "NotoSansHebrew[wdth,wght].ttf",
    "notosansdevanagari": "NotoSansDevanagari[wdth,wght].ttf",
    "notosansbengali": "NotoSansBengali[wdth,wght].ttf",
}


_brief = False  # install.ps1's run: only the downloads themselves are said
# The person's language, in install.ps1's run (--texts, --language): every line a --brief run prints goes through `_t`
# (English -> the text in that language, from installer-texts.json); empty, every line is English as it always was.
# The window's run (--progress) and a run by hand pass neither, so their lines stay English byte for byte, and the
# window reads only the JSON lines of `_report` anyway (`tinstall.parse_progress`). A cause put into a line (an error's
# own words, a file's or a model's name, a size) stays as it is.
_texts: dict[str, str] = {}
TIMEOUT_S = 120  # a connection that gives nothing for this long counts as dropped
RETRIES = 3  # a dropped connection is taken up again so many times in one run, from where it stopped (HTTP Range)
RETRY_WAIT_S = 2.0  # ... after a wait this long times the try
RETRIED_HTTP = frozenset({408, 429, 500, 502, 503, 504})  # the server's own trouble: tried again (a 404 is not)
CHUNK = 1 << 20
QUIET_BYTES = 2 << 20  # a file smaller than this downloads without progress lines


class IncompleteDownload(OSError):
    """The connection ended before the whole file came (the part stays, to be taken up again)."""


def load_texts(path: Path, language: str) -> dict[str, str]:
    """installer-texts.json's texts in *language* (TASlation's code: "ja", "zh-tw", ...): English text -> its
    translation, for each text the file has in that language. Nothing (every line English) when the file cannot be read
    or is not such a file. check_update.py has the same function (it imports nothing of TASlation)."""
    try:
        data = json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    found = {}
    for english, translations in data.items():
        text = translations.get(language) if isinstance(translations, dict) else None
        if isinstance(english, str) and isinstance(text, str) and text:
            found[english] = text
    return found


def _t(english: str, *values: Any) -> str:
    """*english* in the person's language (`_texts`) when installer-texts.json has it, else as it is; with *values*,
    formatted as str.format does ({0}, {1:,.1f}). A translation whose placeholders do not fit the values gives the
    English line instead (the tests keep them alike). Always called with the English text itself, or a constant holding
    it: the tests check installer-texts.json against these calls.

    A translation keeps a space between a value and the words after it ("{0} をインストールしました。", for a name in
    Latin letters as "PLaMo 3 Translate 2B"); a value that is itself a translation ending in a full-width bracket
    ("翻訳プログラム（llama.cpp b1、cpu）") takes no space before those words, so that one space is dropped
    (`_AFTER_BRACKET`). English is never touched."""
    text = _texts.get(english, english)
    if not values:
        return text
    try:
        said = text.format(*values)
    except (IndexError, KeyError, ValueError):
        return english.format(*values)
    return said if text is english else _AFTER_BRACKET.sub("", said)


# One space between a full-width closing bracket and a character outside ASCII (see `_t`).
_AFTER_BRACKET = re.compile("(?<=[）」』】]) (?=[^\x00-\x7f])")


def _progress_text(percent: int | None, done_mb: float | None = None, total_mb: float | None = None) -> str:
    """`tinstall.progress_text` in the person's language: "  45 %  (12.3 of 27.0 MB)" in English, the same text."""
    if not _texts:
        return tinstall.progress_text(percent, done_mb, total_mb)
    parts = []
    if percent is not None:
        parts.append(f"{max(0, min(100, int(percent))):3d} %")
    if done_mb is not None and total_mb and percent is not None:
        parts.append(_t("({0:,.1f} of {1:,.1f} MB)", done_mb, total_mb))
    elif done_mb is not None and total_mb:
        parts.append(_t("{0:,.1f} of {1:,.1f} MB", done_mb, total_mb))
    elif done_mb is not None:
        parts.append(f"{done_mb:,.1f} MB")
    return "  " + "  ".join(parts)


class _Shown:
    """A download's progress for the person at the console (`_progress_text`: percent and MB, in the person's
    language): in a console one line written over at every percent, else a line every *step* percent; nothing in the
    window's run (which reads its own lines, `_report`) or for a file under `QUIET_BYTES`."""

    def __init__(self, step: int = 10, stream=None):
        self.stream = stream if stream is not None else sys.stdout
        try:
            self.over = bool(self.stream.isatty())
        except (AttributeError, ValueError, OSError):
            self.over = False
        self.step = 1 if self.over else max(1, int(step))
        self.last: tuple | None = None
        self.written = False

    def show(self, percent: int | None, done_mb: float | None = None, total_mb: float | None = None) -> None:
        if _progress:
            return
        if percent is not None:
            key: tuple = ("%", min(100, int(percent)) // self.step)
        elif done_mb is not None:
            key = ("MB", int(done_mb // 10))  # every 10 MB
        else:
            return
        if key == self.last:
            return
        self.last = key
        text = _progress_text(percent, done_mb, total_mb)
        try:
            if self.over:
                self.stream.write("\r" + text.ljust(40))
                self.written = True
            else:
                self.stream.write(text + "\n")
            self.stream.flush()
        except (OSError, ValueError):  # a console gone: the download goes on
            pass

    def update(self, done: int, total: int | None) -> None:
        """*done* of *total* bytes (None: a size the server did not say)."""
        if total is not None and total < QUIET_BYTES:
            return
        if total:
            self.show(done * 100 // total, done / 1e6, total / 1e6)
        else:
            self.show(None, done / 1e6)

    def end(self) -> None:
        if self.over and self.written:
            try:
                self.stream.write("\n")
                self.stream.flush()
            except (OSError, ValueError):
                pass
            self.written = False


def _say(text: str) -> None:
    if not _brief:
        print(text)


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _base(model: OcrModel) -> str:
    return f"https://huggingface.co/{model.repo}/resolve/{model.revision}/"


def report_dir(model: OcrModel, models_dir: Path) -> bool:
    model_dir = models_dir / model.dirname
    _say(f"\nOCR model directory: {model_dir}")
    if not model_dir.is_dir():
        _say("  (missing)")
        return False
    ok = True
    for name in model.required:
        p = model_dir / name
        if p.is_file():
            _say(f"  {name:28s} {p.stat().st_size:>12,d} bytes  sha256 {sha256_of(p)[:16]}...")
        else:
            _say(f"  {name:28s} MISSING")
            ok = False
    _say("  status: " + ("ready" if ok else "incomplete"))
    return ok


def agreed_to_ocr_licence() -> bool:
    """Whether the person at the console agrees to the OCR models' licence."""
    print(OCR_TERMS)
    if not sys.stdin.isatty():
        return False
    return input("Do you agree to these terms? [y/N] ").strip().lower() in ("y", "yes", "\uff59", "\uff59\uff45\uff53", "\u306f\u3044")


YES = ("y", "yes", "\uff59", "\uff59\uff45\uff53", "\u306f\u3044")  # (also what a Japanese input method gives)


def gpu_here() -> bool:
    """Whether TASlation finds and erases lettering on the drawing with the two page models by default on this computer:
    torch has a CUDA GPU (`devices.cuda_available`, the answer art_erase "auto" asks for, and detect_model "auto" goes
    with it; no torch, or a CPU build, is no - with AMD's ROCm build, the experimental AMD GPU as `torchdev.amd` finds
    it), or the experimental Intel GPU of torch's XPU build (`torchdev.xpu`, as `artwork.has_cuda` counts it), or, on
    Windows, the installer chose the translation program's Vulkan build for a GPU of any maker: the models run on it
    through that build's libraries where their check on the computer passes (`taslation.ocr.ggml`).
    Elsewhere an installed LaMa only fills in after the page is shown (`artwork.later_here`) and the layout model is
    not used by default, so Enter does not install them there. install.ps1 decides the same before torch is there,
    from the NVIDIA GPU and the GPU build it installs for it, from the Vulkan build it chose (and from the person's yes
    to the Intel GPU's or the AMD GPU's build)."""
    from taslation import torchdev
    from taslation.devices import cuda_available

    if cuda_available() or torchdev.xpu():
        return True
    engine = llama_server.find_engine(APP_DIR)
    return sys.platform == "win32" and llama_server.engine_kind(engine) == llama_server.KIND_VULKAN


def agreed_to_page_models(default_yes: bool | None = None) -> bool:
    """Whether the person at the console wants the layout and inpainting models on what is known of them. Enter is yes
    where TASlation would use them by default (*default_yes*; `gpu_here` when None), else no; without a console nobody
    agreed, whatever the default."""
    print(PAGE_TERMS)
    if not sys.stdin.isatty():
        return False
    if default_yes is None:
        default_yes = gpu_here()
    if default_yes:
        print("With this computer's GPU TASlation uses both models by default, so Enter here means yes.")
    answer = input(f"Download them on these terms? {'[Y/n]' if default_yes else '[y/N]'} ").strip().lower()
    return answer in YES or (default_yes and not answer)


def _ocr_sums(model: OcrModel, folder: Path, cancel: threading.Event | None = None,
              tally: "_Tally | None" = None) -> dict[str, str]:
    """File name -> sha256 from the model's SHA256SUMS, fetched into *folder* and itself checked; for a repository
    that keeps none, the files' own sums pinned with the model (`OcrModel.sums`), and nothing fetched."""
    if model.sums:
        return dict(model.sums)
    path = folder / "SHA256SUMS"
    _fetch_for(_base(model) + "SHA256SUMS", path, cancel, tally)
    if sha256_of(path) != model.sums_sha256:
        raise SystemExit(_t("The SHA256SUMS of {0} is not the expected one; it was not installed.", model.dirname))
    return {name.lstrip("*"): digest for digest, name in (line.split() for line in path.read_text("utf-8").splitlines() if line.strip())}


def download_ocr(model: OcrModel, models_dir: Path, cancel: threading.Event | None = None,
                 tally: "_Tally | None" = None) -> Path:
    """*model* into a folder of its own, moved into place once every file has its checksum: a stopped download
    leaves no model that looks installed, and what is left is picked up by the next run. *cancel* and *tally*: the
    package's setup window's run (`setup_package`)."""
    target = models_dir / model.dirname
    part = models_dir / (model.dirname + ".part")
    part.mkdir(parents=True, exist_ok=True)
    _say(f"Downloading {model.repo} at {model.revision[:10]} (weights CC BY-NC-SA 4.0) from Hugging Face ...")
    sums = _ocr_sums(model, part, cancel, tally)
    for name in (*model.required, *model.notices):
        path = part / name
        _fetch_for(_base(model) + name, path, cancel, tally)
        if sha256_of(path) != sums[name]:
            path.unlink()
            raise SystemExit(_t("{0} of {1} failed its checksum and was removed; please run this again.", name,
                                model.dirname))
    if target.exists():
        shutil.rmtree(target)
    part.replace(target)
    return target


def download_paged(model: PagedModel, models_dir: Path, cancel: threading.Event | None = None,
                   tally: "_Tally | None" = None) -> Path:
    """*model* into a folder of its own, as `download_ocr` does; these repositories keep no sums: the file's own are here."""
    target = models_dir / model.dirname
    part = models_dir / (model.dirname + ".part")
    part.mkdir(parents=True, exist_ok=True)
    _say(f"Downloading {model.repo} at {model.revision[:10]} ({model.licence}) from Hugging Face ...")
    for name, sha in model.files:
        path = part / name
        _fetch_for(f"https://huggingface.co/{model.repo}/resolve/{model.revision}/{name}", path, cancel, tally)
        if sha256_of(path) != sha:
            path.unlink()
            raise SystemExit(_t("{0} of {1} failed its checksum and was removed; please run this again.", name,
                                model.dirname))
    if model.installed:  # a checkpoint, checked above, kept as safetensors
        from taslation.render.lama import convert

        _say(f"Converting {model.files[0][0]} to {model.installed[0]} ...")
        convert(part / model.files[0][0], part / model.installed[0])
        for name, _sha in model.files:
            (part / name).unlink()
    if target.exists():
        shutil.rmtree(target)
    part.replace(target)
    return target


def _content_range(value: str | None) -> tuple[int | None, int | None]:
    """Where a part begins and how large the whole file is, from a Content-Range ("bytes 100-999/1000",
    "bytes */1000"); None for what it does not say."""
    if not value or not value.strip().lower().startswith("bytes"):
        return None, None
    span, _, whole = value.strip()[5:].strip().partition("/")
    start = int(span.split("-", 1)[0]) if span and span[0].isdigit() else None
    return start, int(whole) if whole.strip().isdigit() else None


def _hash_file(path: Path, h) -> None:
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            h.update(chunk)


def _download_once(url: str, part: Path, progress: Callable[[int, int | None], None],
                   cancel: threading.Event | None, hashing: bool) -> tuple[int, "hashlib._Hash | None"]:
    """One try of `_download`: what *part* has already is asked for no more (``Range``), and what comes is added to
    it - unless the server sends the whole file (200), which then starts it anew. Its size and, with *hashing*, the
    SHA256 of all of it."""
    have = part.stat().st_size if part.is_file() else 0
    h = hashlib.sha256() if hashing else None
    request = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
    try:
        resp = urllib.request.urlopen(request, timeout=TIMEOUT_S)
    except urllib.error.HTTPError as e:
        if e.code == 416 and have:  # nothing after what is there: the whole file, or a part of another one
            _start, whole = _content_range(e.headers.get("Content-Range") if e.headers else None)
            if whole == have:
                if h is not None:
                    _hash_file(part, h)
                return have, h
            part.unlink()
            return _download_once(url, part, progress, cancel, hashing)
        raise
    with resp:
        start, total = 0, None
        if have and resp.status == 206:
            start, total = _content_range(resp.headers.get("Content-Range"))
            if start != have:  # a part that begins elsewhere: not ours to add to
                resp.close()
                part.unlink()
                return _download_once(url, part, progress, cancel, hashing)
        else:
            length = resp.headers.get("Content-Length")
            total = int(length) if length and length.strip().isdigit() else None
        if start and h is not None:
            _hash_file(part, h)
        done = start
        with open(part, "ab" if start else "wb") as out:
            while True:
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
                piece = resp.read(CHUNK)
                if not piece:
                    break
                out.write(piece)
                if h is not None:
                    h.update(piece)
                done += len(piece)
                progress(done, total)
    if total is not None and done != total:
        name = part.name[:-len(".part")] if part.name.endswith(".part") else part.name
        raise IncompleteDownload(f"{name} arrived incomplete ({done:,d} of {total:,d} bytes)")
    return done, h


# what a connection that drops raises (a full disk or a file that cannot be written is no reason to try again)
_DROPPED = (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, IncompleteDownload)


def refused_code(error: BaseException) -> int | None:
    """The HTTP status of a download the server refused or no longer has (`tinstall.REFUSED_HTTP`: 401, 403, 404,
    410), which trying again does not change; None for any other error (the network, the disk)."""
    if isinstance(error, urllib.error.HTTPError) and error.code in tinstall.REFUSED_HTTP:
        return int(error.code)
    return None


def refused_text(what: str, code: int) -> str:
    """What a person reads when *what* could not be downloaded because the server refused it (`refused_code`)."""
    return _t("{0} was not installed: the publisher's server refused the download or no longer has this file "
              "(HTTP {1}). Running this again will not help: update TASlation (a newer version names the current "
              "file), or look at the project's issues page. Nothing was left behind.", what, code)


def _on_a_line_of_its_own() -> str:
    try:
        return "\n" if sys.stdout.isatty() else ""  # (after a progress line written over)
    except (AttributeError, ValueError, OSError):
        return ""


def _download(url: str, part: Path, progress: Callable[[int, int | None], None],
              cancel: threading.Event | None = None, hashing: bool = False) -> tuple[int, "hashlib._Hash | None"]:
    """*url* into the file *part*, taken up from where it stopped: a part already there (an earlier run) is asked for
    no more than the rest, and a connection that drops is taken up again so, `RETRIES` times, where the server allows
    it (HTTP Range; else the file starts anew). *progress* hears done and total bytes. The size, and the SHA256 of
    the whole file with *hashing*. What stays after a failure is the part, for the next run."""
    tries = 0
    while True:
        try:
            return _download_once(url, part, progress, cancel, hashing)
        except Cancelled:
            raise
        except urllib.error.HTTPError as e:
            if e.code not in RETRIED_HTTP or tries >= RETRIES:
                raise
            error: Exception = e
        except _DROPPED as e:
            if tries >= RETRIES:
                raise
            error = e
        tries += 1
        have = part.stat().st_size if part.is_file() else 0
        print(_on_a_line_of_its_own() + "  " + _t("the connection broke off ({0}); going on from {1:,.1f} MB (try {2} "
                                                  "of {3}) ...", type(error).__name__, have / 1e6, tries + 1,
                                                  RETRIES + 1), flush=True)
        time.sleep(RETRY_WAIT_S * tries)


def _fetch(url: str, dest: Path, cancel: threading.Event | None = None, tally: "_Tally | None" = None) -> None:
    """*url* into *dest*, in place only once it is whole: a connection that drops mid-file ends a read like the end of
    the file does, and a short file left in place would count as present on every later run. It comes as
    ``<name>.part`` first, with its percent and MB as it comes (`_Shown`), taken up from where it stopped
    (`_download`); the callers then check its SHA256 (a file taken up included) and remove it when it is wrong.
    *cancel* stops it between two pieces (`Cancelled`: the part stays); *tally* hears how far it is and its size once
    it is whole (the package's setup window's run, `setup_package`)."""
    if dest.is_file() and dest.stat().st_size > 0:
        _say(f"already present: {dest.name}")
        if tally is not None:
            tally.ended(dest.stat().st_size)
        return
    print(_t("Downloading {0} ...", dest.name), flush=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    shown = _Shown()

    def progress(done: int, total: int | None) -> None:
        shown.update(done, total)
        if tally is not None:
            tally.coming(done)

    try:
        _download(url, tmp, progress, cancel)
    finally:
        shown.end()
    tmp.replace(dest)
    if tally is not None:
        tally.ended(dest.stat().st_size)


def _fetch_for(url: str, dest: Path, cancel: threading.Event | None = None, tally: "_Tally | None" = None) -> None:
    """`_fetch`, given the package's setup window's *cancel* and *tally* only where there are some (as before
    otherwise)."""
    if cancel is None and tally is None:
        _fetch(url, dest)
    else:
        _fetch(url, dest, cancel, tally)


def comic_downloads(models_dir: Path) -> list[tuple[str, Path]]:
    """Comic Neue Bold and Bold Italic and their licence text: (address, file in the models folder's ``fonts``)."""
    fonts_dir = models_dir / "fonts"
    return [(FONT_BASE + name, fonts_dir / name) for name in FONT_FILES]


def noto_downloads(models_dir: Path) -> list[tuple[str, Path]]:
    """Noto Sans for every script and its licence text, as `comic_downloads`."""
    fonts_dir = models_dir / "fonts"
    return [(GOOGLE_FONTS + directory + "/" + urllib.parse.quote(name), fonts_dir / name)
            for directory, name in NOTO_FONTS.items()] + [(GOOGLE_FONTS + "notosans/OFL.txt",
                                                            fonts_dir / "OFL-NotoSans.txt")]


def download_font(models_dir: Path) -> None:
    (models_dir / "fonts").mkdir(parents=True, exist_ok=True)
    for url, path in comic_downloads(models_dir):
        _fetch(url, path)
    _say("Fonts installed (Comic Neue Bold and Bold Italic, SIL Open Font License 1.1; license text saved alongside).")


def download_noto_fonts(models_dir: Path) -> None:
    """Noto Sans for every script TASlation can render (about 55 MB in total)."""
    (models_dir / "fonts").mkdir(parents=True, exist_ok=True)
    for url, path in noto_downloads(models_dir):
        _fetch(url, path)
    _say("Noto Sans fonts installed (SIL Open Font License 1.1; license text saved alongside).")


# ---------------------------------------------------------------- the translation model


_progress = False  # the window's run: progress lines (`tinstall.progress_line`) and "cancel" on stdin


class Cancelled(Exception):
    """The window asked to stop (or went away)."""


def _report(phase: str, done: float = 0, total: float = 0, **extra) -> None:
    if _progress:
        print(tinstall.progress_line(phase, done, total, **extra), flush=True)


class _Tally:
    """How far the package's setup window's run is over all its files together (`setup_package`): the bytes of the
    files that are whole (`ended`) and of the one coming (`coming`), of *total* (an estimate: no line says more than
    it), said as "download" progress lines (`_report`) about every thousandth of the whole."""

    def __init__(self, total: int):
        self.total = max(1, int(total))
        self.finished = 0
        self._said = -1

    def coming(self, done: int) -> None:
        self._say(self.finished + int(done))

    def ended(self, size: int) -> None:
        self.finished += int(size)
        self._say(self.finished)

    def _say(self, done: int, always: bool = False) -> None:
        done = max(0, min(int(done), self.total))
        step = done * 1000 // self.total
        if always or step != self._said:
            self._said = step
            _report("download", done, self.total)


def _watch_for_cancel() -> threading.Event:
    """Set when the window writes "cancel" on our stdin, or closes it (it went away)."""
    cancel = threading.Event()

    def watch() -> None:
        try:
            for line in sys.stdin:
                if line.strip() == "cancel":
                    break
        except (OSError, ValueError):
            pass
        cancel.set()

    if _progress:
        threading.Thread(target=watch, name="setup-cancel", daemon=True).start()
    return cancel


def agreed_to_plamo() -> bool:
    """Whether the person at the console agrees to the PLaMo Community License."""
    print(tinstall.PLAMO_TERMS)
    if not sys.stdin.isatty():
        return False
    return input("Do you agree to the PLaMo Community License? [y/N] ").strip().lower() in YES


def _check(path: Path, sha: str, what: str) -> None:
    if sha256_of(path) != sha:
        path.unlink()
        raise OSError(f"{what} failed its checksum and was removed")


def _download_checked(url: str, target: Path, size: int, sha: str, cancel: threading.Event | None, step: int,
                      on_bytes: Callable[[int], None] | None = None) -> None:
    """*url* into *target* through ``<target>.part``, hashed as it comes (a connection that drops is taken up from
    where it stopped, the part hashed again first: `_download`), with its percent and MB (`_Shown`), and put in place
    only with the *size* bytes and the SHA-256 *sha* pinned for it; else the part is removed and OSError says why.
    *cancel* stops it between two pieces (`Cancelled`: the part stays, for the caller to remove or keep)."""
    part = target.with_name(target.name + ".part")
    shown = _Shown(step=step)

    def progress(done: int, _total: int | None) -> None:
        if on_bytes is not None:
            on_bytes(done)
        shown.update(done, size)

    try:
        done, h = _download(url, part, progress, cancel, hashing=True)
    finally:
        shown.end()
    assert h is not None
    if done != size:
        part.unlink(missing_ok=True)
        raise OSError(f"{target.name} arrived with {done:,d} bytes, not the {size:,d} pinned for it, and was removed")
    _report("check", 0, 0)
    if h.hexdigest() != sha:
        part.unlink(missing_ok=True)
        raise OSError(f"{target.name} failed its checksum and was removed")
    part.replace(target)


def download_model(model: TranslatorModel, models_dir: Path, cancel: threading.Event | None = None,
                   tally: _Tally | None = None) -> Path:
    """*model*'s GGUF into its folder, ``<models>\\translators\\<folder>\\<file>`` (`translate.models.model_path`),
    checked against its pinned size and SHA-256 (`_download_checked`); for PLaMo its licence texts beside it first,
    each checked against its SHA-256. A stop or a failure leaves the ``.part`` file; the caller removes it (or keeps it
    for its next try: `install_translator`'s *keep_partial*, `setup_package`). With *tally* (`setup_package`) the
    progress lines count it with the other files."""
    target = model_path(model, models_dir)
    folder = target.parent
    folder.mkdir(parents=True, exist_ok=True)
    if model.id == PLAMO.id:
        for path, sha, name in tinstall.PLAMO_LICENCE_FILES:
            licence = folder / name
            if not licence.is_file() or sha256_of(licence) != sha:
                licence.unlink(missing_ok=True)
                _fetch_for(tinstall.plamo_url(path), licence, cancel)
                _check(licence, sha, name)
    print(_t("Downloading {0} ({1:.1f} GB) from {2} at {3} ...", model.file, model.size_bytes / 1e9, model.repo,
             model.revision[:10]), flush=True)
    _download_checked(tinstall.model_url(model), target, model.size_bytes, model.sha256, cancel, 5,
                      tally.coming if tally is not None else lambda done: _report("download", done, model.size_bytes))
    if tally is not None:
        tally.ended(model.size_bytes)
    return target


def download_plamo(models_dir: Path, cancel: threading.Event | None = None) -> Path:
    """PLaMo's file and licence texts (`download_model`)."""
    return download_model(PLAMO, models_dir, cancel)


def _room(needed_gb: float, *folders: Path) -> str | None:
    """What stands in the way when *needed_gb* do not fit (on a disk shared by *folders*, or on each), else None."""
    drives: dict[str, Path] = {}
    for folder in folders:
        drives.setdefault(Path(folder).resolve().anchor.lower(), Path(folder))
    share = needed_gb if len(drives) == 1 else needed_gb / len(drives)
    for folder in drives.values():
        free = tinstall.free_gb(folder)
        if free is not None and free < share:
            return _t("{0:.1f} GB free on {1}, about {2:.1f} GB needed", free, Path(folder).resolve().anchor or folder,
                      share)
    return None


def model_needed(language: str, setting: Any = AUTO) -> TranslatorModel:
    """The translation model translating into *language* needs, with the setting ``translator_model`` (*setting*:
    ``"auto"``, or one of TASlation's two by id; a model TASlation does not know counts as ``"auto"`` here)."""
    return by_id(wanted_name(setting, language)) or model_for_language(language)


def install_translator(language: str, models_dir: Path, state_dir: Path, agreed: str | None = None,
                       cancel: threading.Event | None = None, keep_partial: bool = False, setting: Any = AUTO) -> int:
    """The translation model translating into *language* needs (`model_needed`), installed as a file
    (`download_model`): PLaMo after the person agreed to its licence (*agreed*: where they did, "install" or
    "window", or "TASLATION_AGREE_PLAMO_LICENCE" for an automated check's install whose variable said so; else asked
    here), Qwen3.5 4B as it is. A model whose file is there with its pinned size is left as it is. Nothing is left half
    done: a stopped or failed install removes its ``.part`` file - but with *keep_partial* (install.ps1, which tries a
    failed download again) a failure that is no refusal keeps it, and the next try goes on from there. The exit code:
    0 ready, 1 failed, CANCELLED, NO_ROOM, REFUSED (the server refused the file or no longer has it: running this again
    does not help, `refused_text`). Nothing here starts the translation program."""
    cancel = cancel or threading.Event()
    needed = model_needed(language, setting)
    name = tinstall.shown_name(needed)
    if model_file(needed, models_dir) is not None:
        print(_t("{0} is already installed.", name))
        _report("done", already=True)
        return 0
    try:
        if needed.id == PLAMO.id:
            if not agreed and not tinstall.has_agreed(state_dir):
                if not agreed_to_plamo():
                    print(_t("Not agreed: PLaMo was not downloaded. TASlation cannot translate without a translation "
                             "model."))
                    return 1
                agreed = "console"
            tinstall.record_agreement(state_dir, agreed or "console")
        short = _room(tinstall.room_gb(needed), models_dir)
        if short:
            print(_t("Too little disk space for {0}: {1}. Nothing was downloaded.", name, short))
            _report("error", text=short)
            return tinstall.NO_ROOM
        _report("download", 0, needed.size_bytes)
        download_model(needed, models_dir, cancel)
    except (Cancelled, KeyboardInterrupt) as e:
        tinstall.remove_leftovers(models_dir, needed)
        print(_t("Stopped: nothing was left behind."))
        if isinstance(e, Cancelled):
            _report("cancelled")
        return tinstall.CANCELLED
    except (OSError, http.client.HTTPException) as e:
        refused = refused_code(e)
        # a refused file does not come on a next try: its part goes too
        tinstall.remove_leftovers(models_dir, needed, keep_parts=keep_partial and refused is None)
        if refused is not None:  # the file this version names is gone: a newer TASlation names the current one
            print(refused_text(name, refused))
            _report("error", text=f"HTTP {refused}", refused=refused)
            return tinstall.REFUSED
        folder = tinstall.model_dir(needed, models_dir)
        if keep_partial and folder.is_dir() and any(folder.glob("*.part")):
            print(_t("{0} was not installed: {1}. What was downloaded is kept, and the next try goes on from there; "
                     "check the network and the disk space.", name, e))
        else:
            print(_t("{0} was not installed: {1}. Nothing was left behind; check the network and the disk space, and "
                     "run this again.", name, e))
        _report("error", text=str(e))
        return 1
    print(_t("{0} is installed.", name))
    _report("done")
    return 0


def check_translators(models_dir: Path) -> None:
    """--check: each translation model whose file is there, checked against its pinned size and SHA-256 (the whole
    file read: what the app itself never does, `translate.models.model_file`)."""
    for model in MODELS:
        path = model_path(model, models_dir)
        name = tinstall.shown_name(model)
        if not path.is_file():
            print(f"{name}: not installed")
        elif path.stat().st_size != model.size_bytes:
            print(f"{name}: {path.name} has {path.stat().st_size:,d} bytes, not the {model.size_bytes:,d} pinned; run "
                  "the install again")
        elif sha256_of(path) != model.sha256:
            print(f"{name}: {path.name} failed its checksum; delete it and run the install again")
        else:
            print(f"{name}: ready ({path.name}, checksum right)")


def _settings_for_translator() -> tuple[Path, Any, str]:
    """The data folder, the setting ``translator_model`` and the target language of the settings (the defaults when
    they do not load)."""
    try:
        settings = Settings.load()
        return Path(settings.state_dir), settings.translator_model, settings.target_language
    except (ConfigError, OSError, ValueError):
        return default_state_dir(), AUTO, Settings.target_language


# ---------------------------------------------------------------- the package's setup window


def _optional_page_model(model: PagedModel, models_dir: Path, cancel: threading.Event, tally: "_Tally") -> bool:
    """(`setup_package`) *model* downloaded, or said and left out, whatever went wrong but a cancel; whether it is
    there. What a broken connection left stays for the next try, what a server refused does not."""
    try:
        download_paged(model, models_dir, cancel, tally)
        return not model.missing(models_dir)
    except Cancelled:
        raise
    except (SystemExit, Exception) as e:  # noqa: BLE001 - (a checksum that failed; torch's, in LaMa's conversion)
        if refused_code(e) is not None:
            shutil.rmtree(models_dir / (model.dirname + ".part"), ignore_errors=True)
        _say(f"{model.dirname} was not installed: {e}. TASlation works without it.")
        return False


def setup_package(language: str, models_dir: Path, state_dir: Path, ocr_agreed: bool = False,
                  plamo_agreed: str | None = None, cancel: threading.Event | None = None, setting: Any = AUTO,
                  page_models: bool = False) -> int:
    """--package-setup LANGUAGE, the run of an installed package's setup window (`taslation.package_setup`): what
    TASlation cannot read and letter pages without, in one run with one progress over it all (`_Tally`) - the OCR
    models that are missing (only with *ocr_agreed*: the person ticked their licence in the window), the lettering
    fonts that are missing (`taslation.package_setup.FONT_FILES`: what --font --fonts fetch), and the translation model
    translating into *language* needs (`model_needed`) when its file is not there: PLaMo only when the person agreed to
    its licence, in the window now (*plamo_agreed*: "window", recorded here as `install_translator` records it) or
    before (`translator_install.has_agreed`). Nothing is asked at a console, and nothing is downloaded before both
    agreements that are needed. Each file is checked as by install.cmd's run (the OCR models' sums, the translation
    model's pinned size and SHA-256); a file the server refused (`refused_code`) ends the run, the translation model's
    part of what it was downloading removed with it. What a stop or another failure leaves stays - the ``.part`` files and folders, every
    file already checked - and the next run goes on from there. With *page_models* (--page-models: the window found a
    GPU that runs them) the layout model and LaMa come last; one of them that fails, however, is said and left out, and
    the run is a success without it: TASlation works without them. The exit code: 0 ready, 1 failed or not agreed,
    CANCELLED, NO_ROOM, REFUSED."""
    from taslation import package_setup

    cancel = cancel or threading.Event()
    models_dir = Path(models_dir)
    ocr = [model for model in OCR_MODELS if model.missing(models_dir)]
    fonts = [(url, path) for url, path in comic_downloads(models_dir) + noto_downloads(models_dir)
             if not path.is_file()]
    pages = [model for model in PAGE_MODELS if model.missing(models_dir)] if page_models else []
    needed = model_needed(language, setting)
    translator = needed if model_file(needed, models_dir) is None else None
    if ocr and not ocr_agreed:
        _say("Not agreed: nothing was downloaded. TASlation cannot read pages without the OCR models.")
        _report("error", text="The licence of the OCR models was not agreed to.")
        return 1
    if translator is not None and translator.id == PLAMO.id:
        if plamo_agreed:
            tinstall.record_agreement(state_dir, plamo_agreed)
        elif not tinstall.has_agreed(state_dir):
            _say("Not agreed: PLaMo was not downloaded. TASlation cannot translate without a translation model.")
            _report("error", text="The licence of PLaMo was not agreed to.")
            return 1
    switch = tinstall.Switch(language, translator) if translator is not None else None
    names = tuple(path.name for _url, path in fonts)
    total = (sum(model.mb * 1_000_000 for model in ocr) + sum(package_setup.FONT_SIZES.get(n, 0) for n in names)
             + sum(model.mb * 1_000_000 for model in pages)
             + (translator.size_bytes if translator is not None else 0))
    if not total:
        _say("Everything TASlation needs is installed already.")
        _report("done", already=True)
        return 0
    have = package_setup.part_bytes(models_dir, tuple(ocr), names, switch, tuple(pages))
    short = _room(max(0, total - have) / 1e9 + tinstall.ROOM_SPARE_GB, models_dir)
    if short:
        _say(f"Too little disk space: {short}. Nothing was downloaded.")
        _report("error", text=short)
        return tinstall.NO_ROOM
    tally = _Tally(total)
    tally._say(0, always=True)
    stage = ""
    try:
        for model in ocr:
            stage = model.dirname
            download_ocr(model, models_dir, cancel, tally)
            if not report_dir(model, models_dir):
                raise OSError(f"{model.dirname} is incomplete")
        if fonts:
            stage = "fonts"
            (models_dir / "fonts").mkdir(parents=True, exist_ok=True)
            for url, path in fonts:
                _fetch(url, path, cancel, tally)
        if translator is not None:
            stage = "translator"
            download_model(translator, models_dir, cancel, tally)
        for model in pages:
            _optional_page_model(model, models_dir, cancel, tally)
    except (Cancelled, KeyboardInterrupt) as e:
        _say("Stopped. What was downloaded is kept, and the next try goes on from there.")
        if isinstance(e, Cancelled):
            _report("cancelled")
        return tinstall.CANCELLED
    except SystemExit as e:  # (an OCR model's file or sums that failed its checksum: removed, said in its words)
        text = str(e.code) if e.code is not None else "failed"
        _say(text)
        _report("error", text=text)
        return 1
    except (OSError, http.client.HTTPException) as e:
        refused = refused_code(e)
        if refused is not None:  # the file this version names is gone: a newer TASlation names the current one
            if stage == "translator" and translator is not None:  # (a refused file does not come on a next try:
                tinstall.remove_leftovers(models_dir, translator)  # what it began goes, as install.cmd's run does)
            elif stage in {model.dirname for model in ocr}:
                shutil.rmtree(models_dir / (stage + ".part"), ignore_errors=True)
            elif stage == "fonts":
                for _url, path in fonts:
                    path.with_suffix(path.suffix + ".part").unlink(missing_ok=True)
            _say(refused_text(stage or "TASlation", refused))
            _report("error", text=f"HTTP {refused}", refused=refused)
            return tinstall.REFUSED
        _say(f"{stage or 'TASlation'} was not installed: {e}. What was downloaded is kept, and the next try goes on "
             "from there; check the network and the disk space.")
        _report("error", text=str(e))
        return 1
    _say("Everything TASlation needs is installed.")
    _report("done")
    return 0


# ---------------------------------------------------------------- the translation program (llama.cpp's server)


ENGINE_PIN = "engine-pin.json"  # beside this script: the release of llama.cpp TASlation installs, and its files
ENGINE_STAMP = "engine-installed.json"  # in the engine folder: the release and variant installed (install.ps1 reads it)
ENGINE_DOWNLOADS = ".engine-download"  # under the app folder: the release's files while they come, taken up from there
ENGINE_NEW = ".engine-new"  # ... unpacked there until complete
ENGINE_OLD = ".engine-old"  # ... the engine it replaces, there until deleted
# room for the unpacked files beside the downloads, as a multiple of the downloads, for a pin without the variant's
# disk_bytes (`engine_disk_bytes`; an estimate above the 2.75 times the Vulkan build's zip unpacked to before the
# pruning; measured on 2026-12-02: CUDA's 1.2 times after it, the CPU build's 2.5 times before it)
ENGINE_UNPACKED_FACTOR = 3.0
# The builds: on Windows "vulkan" for a GPU of any maker (NVIDIA, AMD, Intel, ...; since 2.13.0 its pin has no "cuda"),
# "cpu" without one (install.ps1 chooses); on Linux "cuda" for an NVIDIA GPU, "vulkan" for a GPU of another maker,
# "cpu" without either (install.sh chooses). Each GPU build carries the CPU backends too, and TASlation runs it on the
# processor where its start's judgement says so ("-dev none"): an engine of a GPU build the pin still names serves
# where the CPU build is wanted, never where the other GPU build is (`engine_serves`).
ENGINE_VARIANTS = ("cpu", "cuda", "vulkan")
# the backend a GPU build must hold (looked for at the top of the unpacked files, or below it as llama_server finds it)
ENGINE_BACKENDS = {"cuda": llama_server.BACKEND_DLL, "vulkan": llama_server.VULKAN_DLL}
# The systems a pin file may hold builds for besides Windows' (`engine_system`): the top level's ``variants`` and
# ``disk_bytes`` are Windows' (x64), as they always were - install.ps1 and update.ps1 read them there -, and another
# system's are under ``systems`` -> its name -> ``variants`` / ``disk_bytes`` (`pin_for_system`). The pin names the
# release's builds of Linux (its "ubuntu" archives) and macOS there, with the sizes and sums GitHub lists for them:
# the CPU build of each; Linux's Vulkan builds (x64 and arm64); for linux-x64 the CUDA build of the newest CUDA the
# release has and its CUDA runtime, a second archive (``cudart-<the build's archive>``), as for Windows - not arm64's
# CUDA build, nor the older CUDA, ROCm, SYCL or OpenVINO builds. Each archive holds its files in one folder - the
# build's ``llama-<tag>/``, the runtime's named after its own archive (three plain libraries, libcudart.so.13 and
# its kin, to lie beside the program: the builds' run path is their own folder, $ORIGIN) -, left out when it is
# unpacked (`_unpack`, each archive's own), so that a variant's archives land together in one flat folder, as
# Windows' ZIPs do. (Their layouts from llama.cpp's release workflow and the asset list, read on 2026-12-08; the CPU
# and Vulkan builds of linux-x64 are installed and started by the Linux workflow, the CUDA pair is never downloaded
# there: tests/test_osys.py lays it out with stand-ins.) The macOS archive (the release's one build, for Apple silicon,
# with Metal) is under "cpu": the choice of a GPU build is install.ps1's and install.sh's, on Windows and Linux
# (install.sh takes that one build on a Mac with Apple silicon). It is installed and started by the macOS workflow
# (.github/workflows/macos-core.yml: its libraries by @rpath, the run path @loader_path), and measured there unpacked:
# 34,001,965 bytes on 2026-12-08 (release b12894), its disk_bytes rounded up. An Intel Mac is not supported
# (`ENGINE_INTEL_MAC`, `osys.intel_mac`).
ENGINE_WINDOWS = "windows-x64"
ENGINE_SYSTEMS = (ENGINE_WINDOWS, "linux-x64", "linux-arm64", "macos-arm64")
# a Mac with an Intel processor: no longer supported (llama.cpp builds nothing for it after b13171), said as such
ENGINE_INTEL_MAC = "macos-x64"


def _refuse_intel_mac(before: str, stream: Any) -> int:
    """On a Mac with an Intel processor: says `osys.INTEL_MAC_UNSUPPORTED` (after *before*) on *stream*, and the exit
    code, 1. In English alone: it is never said in a run of install.ps1 or update.ps1, whose texts installer-texts.json
    holds."""
    print(before + osys.INTEL_MAC_UNSUPPORTED, file=stream)
    return 1
# TASlation's own builds of one file of the release (the pin's `llama_server.BUILDS_KEY`, "gpu_builds"; Windows'
# alone: read alike on every system, never taken on another, `pin_for_system`): name -> its entry, ``variant`` (the
# Windows build whose file it replaces), ``tag`` (the release it is made from: the pin's own, else it is never
# installed), ``file``, ``url`` (TASlation's release on GitHub), ``bytes`` and ``sha256`` (the ZIP's), ``dll`` (the one
# file of the release it replaces, `ENGINE_BUILD_DLLS`) and ``dll_sha256``, and the GPUs it is for: ``gpus`` "all"
# (every computer that gets its variant, `llama_server.BUILD_ALL_GPUS`), or ``compute_cap`` and ``names`` (NVIDIA
# GPUs, `llama_server.build_fits`); install.ps1 chooses. One build since 2.13.0: `llama_server.BUILD_VULKAN`,
# ggml-vulkan.dll with .github/engine-vulkan/vulkan-small-n.patch (.github/workflows/engine-vulkan.yml), for every
# Windows computer with a GPU. (TASlation's ggml-cuda.dll for Turing GPUs without tensor cores, tu11x, went with
# Windows' CUDA build: .github/workflows/engine-tu11x.yml still builds it, nothing installs it.) Its ZIP holds the DLL,
# llama.cpp's licence text and TASlation's notice (`build_files`), which go beside the release's files; a build that
# does not come whole, or fails its checks, leaves the release's own file in place (`install_engine`: one line says so,
# and the installation goes on). A build whose values are still placeholders (`build_placeholder`) is never installed.
ENGINE_BUILD_HOST = "https://github.com/tamachi955/taslation/releases/download/"
ENGINE_BUILD_TEXTS = ("LICENSE-llama.cpp.txt", "TASLATION-BUILD.txt")  # (beside the DLL in a build's ZIP)
# a SHA-256 that stands for one not yet known (engine-pin.json's placeholder before the build's run is read)
PLACEHOLDER_SHA256 = "0" * 64
# the file of Windows' GPU build a build of TASlation's may replace (`ENGINE_BACKENDS` as Windows names them, whatever
# system reads the pin)
ENGINE_BUILD_DLLS = {"cuda": "ggml-cuda.dll", "vulkan": "ggml-vulkan.dll"}


def build_files(dll: str) -> tuple[str, ...]:
    """The entries of a build's ZIP whose DLL is *dll*: the DLL, llama.cpp's licence text and TASlation's notice."""
    return (dll, *ENGINE_BUILD_TEXTS)


def build_placeholder(entry: Any) -> bool:
    """Whether the pin's build *entry* still holds placeholders where the build's values go (a ``placeholder`` field,
    or a SHA-256 of zeros, `PLACEHOLDER_SHA256`): such a build is never installed (`engine_build`; install.ps1's
    Select-EngineBuild alike), and tests/test_engine_build.py and tools/version_check.py fail on it."""
    if not isinstance(entry, dict):
        return False
    return ("placeholder" in entry or entry.get("sha256") == PLACEHOLDER_SHA256
            or entry.get("dll_sha256") == PLACEHOLDER_SHA256)


def _say_first(text: str) -> str:
    return text[:1].upper() + text[1:]


def _check_variants(name: str, variants: Any, disk: Any, where: str = "") -> None:
    """*variants* and *disk* (a pin's, or one system's under ``systems``: *where*) as `read_engine_pin` describes
    them; ValueError when they are not so."""
    if not isinstance(variants, dict) or not variants:
        raise ValueError(f"{name}: {where}no variants")
    for variant, files in variants.items():
        if not isinstance(files, list) or not files:
            raise ValueError(f"{name}: {where}variant {variant} has no files")
        for item in files:
            ok = (isinstance(item, dict) and isinstance(item.get("file"), str) and item["file"]
                  and "/" not in item["file"] and "\\" not in item["file"] and isinstance(item.get("bytes"), int)
                  and item["bytes"] > 0 and isinstance(item.get("sha256"), str) and len(item["sha256"]) == 64)
            if not ok:
                raise ValueError(f"{name}: {where}variant {variant} has a file without its name, bytes or sha256")
    if not isinstance(disk, dict) or any(
            variant not in variants or isinstance(size, bool) or not isinstance(size, int) or size <= 0
            for variant, size in disk.items()):
        raise ValueError(f"{name}: {where}disk_bytes is no whole size above 0 for each of its variants")


def read_engine_pin(path: Path) -> dict[str, Any]:
    """The pin file (`ENGINE_PIN`): ``tag``, ``base_url`` (an https address that ends with ``/``) and ``variants``,
    each a list of files with ``file``, ``bytes`` and ``sha256``, and optionally ``disk_bytes``, what a variant takes
    on disk unpacked (variant -> a whole number above 0, for variants the pin has) - Windows' builds -, and optionally
    ``systems``: another system's (`ENGINE_SYSTEMS`) ``variants`` and ``disk_bytes`` alike, of the same release;
    ValueError when it is not so."""
    data = json.loads(Path(path).read_text("utf-8"))
    name = Path(path).name
    if not isinstance(data, dict) or not isinstance(data.get("tag"), str) or not data["tag"]:
        raise ValueError(f"{name}: no tag")
    base = data.get("base_url")
    if not isinstance(base, str) or not base.startswith("https://") or not base.endswith("/"):
        raise ValueError(f"{name}: base_url is no https address ending with /")
    _check_variants(name, data.get("variants"), data.get("disk_bytes", {}))
    systems = data.get("systems", {})
    if not isinstance(systems, dict):
        raise ValueError(f"{name}: systems is no table of systems")
    for system, entry in systems.items():
        if system not in ENGINE_SYSTEMS or system == ENGINE_WINDOWS or not isinstance(entry, dict):
            raise ValueError(f"{name}: systems has {system!r}, which is no system it may hold")
        _check_variants(name, entry.get("variants"), entry.get("disk_bytes", {}), f"{system}'s ")
    builds = data.get(llama_server.BUILDS_KEY, {})
    if not isinstance(builds, dict):
        raise ValueError(f"{name}: {llama_server.BUILDS_KEY} is no table of builds")
    for build, entry in builds.items():
        _check_build(name, build, entry, data["variants"])
    return data


def _check_build(name: str, build: str, entry: Any, variants: dict) -> None:
    """One of the pin's builds of TASlation's own (`ENGINE_BUILD_HOST`) as `read_engine_pin` describes them;
    ValueError when it is not so. (Its ``tag`` is not held against the pin's here: a build of another release is
    never installed, `engine_build`, and tests/test_engine_build.py fails on it.)"""
    def text(key: str) -> bool:
        return isinstance(entry.get(key), str) and bool(entry[key])

    def digest(key: str) -> bool:
        return text(key) and re.fullmatch(r"[0-9a-f]{64}", entry[key]) is not None

    ok = (isinstance(entry, dict) and re.fullmatch(r"[a-z0-9]+", build) is not None and text("tag")
          and entry.get("variant") in variants and entry.get("dll") == ENGINE_BUILD_DLLS.get(entry.get("variant"))
          and text("file") and "/" not in entry["file"] and "\\" not in entry["file"]
          and text("url") and entry["url"].startswith(ENGINE_BUILD_HOST) and entry["url"].endswith("/" + entry["file"])
          and isinstance(entry.get("bytes"), int) and not isinstance(entry["bytes"], bool) and entry["bytes"] > 0
          and digest("sha256") and digest("dll_sha256"))
    every = ok and entry.get("gpus") == llama_server.BUILD_ALL_GPUS
    if every:  # (for every computer of its variant: no list of GPUs beside it)
        ok = "compute_cap" not in entry and "names" not in entry
    elif ok:
        ok = ("gpus" not in entry and text("compute_cap") and re.fullmatch(r"\d+\.\d+", entry["compute_cap"]) is not None
              and isinstance(entry.get("names"), list) and bool(entry["names"]))
    if ok and not every:
        for pattern in entry["names"]:
            try:
                ok = ok and isinstance(pattern, str) and pattern.startswith("^") and re.compile(pattern) is not None
            except re.error:
                ok = False
    if not ok:
        raise ValueError(f"{name}: {llama_server.BUILDS_KEY} has {build!r} without its variant, tag, file, address "
                         "(TASlation's releases), bytes, sha256, dll, dll_sha256, or its GPUs (gpus \"all\", or "
                         "compute_cap and names)")


def engine_system(platform: str | None = None, machine: str | None = None) -> str:
    """The name the pin file gives this system's builds (`ENGINE_SYSTEMS`): ``windows-x64`` on Windows (whatever its
    processor: its builds are the top level's, as always), else ``linux-x64``, ``macos-arm64`` and so on, from
    *platform* (`sys.platform`) and *machine* (`platform.machine`); "" for a system the pin cannot name."""
    import platform as _platform

    platform = sys.platform if platform is None else platform
    if platform == "win32":
        return ENGINE_WINDOWS
    machine = (_platform.machine() if machine is None else machine).lower()
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(machine, "")
    system = {"linux": "linux", "darwin": "macos"}.get("linux" if platform.startswith("linux") else platform, "")
    return f"{system}-{arch}" if system and arch else ""


def pin_for_system(pin: dict[str, Any], system: str | None = None) -> dict[str, Any]:
    """*pin* as *system* (`engine_system`; this one when None) reads it: the pin itself for Windows; for another
    system its ``variants`` and ``disk_bytes`` from ``systems`` in place of Windows' - none when the pin has no builds
    for it (`install_engine` then installs nothing and says which build it lacks) -, and none of TASlation's builds of
    one file (`llama_server.BUILDS_KEY`: Windows' DLLs)."""
    system = engine_system() if system is None else system
    if system == ENGINE_WINDOWS:
        return pin
    entry = pin.get("systems", {}).get(system) or {}
    return {**pin, "variants": entry.get("variants", {}), "disk_bytes": entry.get("disk_bytes", {}),
            llama_server.BUILDS_KEY: {}}


def engine_disk_bytes(pin: dict[str, Any], variant: str) -> int:
    """What *variant* takes on disk unpacked: the pin's ``disk_bytes`` (measured with its release), else its downloads
    times `ENGINE_UNPACKED_FACTOR`. install.ps1's Get-EngineDiskGB reads it alike."""
    measured = pin.get("disk_bytes", {}).get(variant)
    if measured:
        return int(measured)
    return round(sum(item["bytes"] for item in pin["variants"][variant]) * ENGINE_UNPACKED_FACTOR)


def engine_stamp(engine_dir: Path) -> dict[str, Any] | None:
    """What the engine folder says it holds (`ENGINE_STAMP`: ``tag`` and ``variant``); None without a readable one."""
    try:
        data = json.loads((Path(engine_dir) / ENGINE_STAMP).read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def engine_serves(installed: Any, wanted: str, variants: Any = None) -> bool:
    """Whether an engine of the build *installed* (its stamp's variant) serves where *wanted* is: the same build, or a
    GPU build (`ENGINE_VARIANTS`; where *variants* is given, the pin's variants for this system, one of them - Windows'
    CUDA build, which its pin no longer names since 2.13.0, is replaced) where the CPU build is wanted - it runs on the
    processor too. A GPU build never stands in for the other one: CUDA's runs on NVIDIA's GPUs alone, Vulkan's is what
    another maker's GPU needs. (install.ps1's Get-EngineState keeps the same rule.)"""
    if installed == wanted:
        return True
    return wanted == "cpu" and installed in ENGINE_VARIANTS and (variants is None or installed in variants)


def engine_current(engine_dir: Path, pin: dict[str, Any], variant: str, build: dict[str, Any] | None = None) -> bool:
    """Whether *engine_dir* holds the pinned release in a build that serves *variant* (`engine_serves`: its stamp says
    so) and llama-server.exe is there - and, where its build is *variant* itself, with TASlation's build *build* of one
    of its files (`engine_build`: the stamp's ``build`` of the same name and ZIP) where one is wanted, and with none
    where none is (the release's own file). A GPU build kept where the CPU build is wanted is current whatever file
    it holds."""
    stamp = engine_stamp(engine_dir) or {}
    if not (stamp.get("tag") == pin["tag"] and engine_serves(stamp.get("variant"), variant, pin["variants"])
            and (Path(engine_dir) / llama_server.EXE_NAME).is_file()):
        return False
    return stamp.get("variant") != variant or build_installed(stamp) == _build_key(build)


def engine_build(pin: dict[str, Any], name: str, variant: str) -> dict[str, Any] | None:
    """The pin's build *name* of TASlation's own (`llama_server.BUILDS_KEY`) for *variant*, with its name as
    ``name``; None where the pin has none, or one of another release or variant (never installed: the release's own
    file stays), and one whose values are still placeholders (`build_placeholder`)."""
    entry = (pin.get(llama_server.BUILDS_KEY) or {}).get(name) if name else None
    if not isinstance(entry, dict) or entry.get("tag") != pin["tag"] or entry.get("variant") != variant:
        return None
    if build_placeholder(entry):
        return None
    return {**entry, "name": name}


def _build_key(build: dict[str, Any] | None) -> tuple[str, str] | None:
    return (build["name"], build["sha256"]) if build else None


def build_installed(stamp: dict[str, Any]) -> tuple[str, str] | None:
    """The build of TASlation's own the stamp *stamp* records (its name and ZIP's SHA-256), None for none."""
    build = stamp.get("build")
    if not isinstance(build, dict) or not isinstance(build.get("name"), str):
        return None
    return build["name"], str(build.get("sha256", ""))


def engine_backend(folder: Path, variant: str) -> Path | None:
    """The backend *variant*'s build must hold (`ENGINE_BACKENDS`) in *folder*: at its top (the official ZIPs unpack
    flat), else in a subfolder at most `llama_server.SEARCH_DEPTH` levels down, the shallowest first. None when it is
    not there, and for the CPU build, which has none of its own."""
    name = ENGINE_BACKENDS.get(variant)
    if name is None:
        return None
    folder = Path(folder)
    found = [p for p in folder.rglob(name) if p.is_file()
             and len(p.relative_to(folder).parts) <= llama_server.SEARCH_DEPTH + 1]
    return min(found, key=lambda p: (len(p.parts), str(p).lower())) if found else None


def one_folder(names: list[tuple[str, bool]]) -> str:
    """The one folder every entry of an archive lies in, from its entries' names and whether each is a folder
    (*names*): llama.cpp packs its builds for Linux and macOS under one, ``llama-<tag>/`` (its release workflow's
    ``tar --transform "s,^\\.,llama-<tag>,"``), and the CUDA runtime for Linux under one named after its archive,
    where its ZIPs for Windows are flat. "" where they do not all lie in
    one folder, a file lies at the top, or a name begins with "/", "." or ".." (the names are then checked as they
    are, `_unpack`)."""
    top = ""
    for name, is_dir in names:
        parts = name.rstrip("/").split("/")
        if parts[0] in ("", ".", "..") or (len(parts) == 1 and not is_dir):
            return ""
        if top and parts[0] != top:
            return ""
        top = parts[0]
    return top


def _unpack(archive: Path, folder: Path) -> None:
    """*archive* into *folder*; an archive with a name that would land outside it (an absolute path, a drive, ``..``)
    is refused before anything of it is unpacked. A ``.tar.gz`` (a build for another system than Windows, where the
    release has one) goes through tarfile's "data" filter, which refuses a link pointing outside the folder and a
    device file too, and keeps the files' modes; its one folder, where all of it lies in one (`one_folder`: llama.cpp's
    ``llama-<tag>/``), is left out - its files go to the top of *folder*, as a Windows ZIP's do -, the names checked as
    they are then. A ZIP keeps the modes too off Windows (`_zip_modes`)."""
    root = folder.resolve()
    if archive.name.lower().endswith((".tar.gz", ".tgz", ".tar.xz")):
        import tarfile

        try:
            with tarfile.open(archive) as tf:
                members = tf.getmembers()
                top = one_folder([(member.name, member.isdir()) for member in members])
                if top:
                    kept = []
                    for member in members:
                        name = member.name.rstrip("/")
                        if name == top:  # (the folder itself)
                            continue
                        member.name = name[len(top) + 1:]
                        if member.islnk() and member.linkname.startswith(top + "/"):  # (a hard link: by its name)
                            member.linkname = member.linkname[len(top) + 1:]
                        kept.append(member)
                    members = kept
                for member in members:
                    try:
                        tarfile.data_filter(member, str(root))
                    except tarfile.FilterError as e:
                        raise OSError(f"{archive.name} holds a file outside its folder or of a kind refused "
                                      f"({member.name}: {e}); nothing was unpacked") from e
                tf.extractall(folder, members=members, filter="data")
        except tarfile.TarError as e:
            raise OSError(f"{archive.name} cannot be unpacked ({e})") from e
        return
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            outside = (name.startswith("/") or ":" in name or ".." in name.split("/")
                       or not (root / name).resolve().is_relative_to(root))
            if outside:
                raise OSError(f"{archive.name} holds a file outside its folder ({info.filename}); nothing was unpacked")
        zf.extractall(folder)
        if os.name != "nt":
            _zip_modes(zf, folder)


def _zip_modes(zf: zipfile.ZipFile, folder: Path) -> None:
    """(Off Windows) The permission bits a ZIP made on a POSIX system keeps for its files (the upper half of
    ``external_attr``) given to them once unpacked - zipfile leaves them out, and llama-server could not be run
    without its own. The set-user and set-group bits are never given."""
    for info in zf.infolist():
        mode = (info.external_attr >> 16) & 0o777
        if mode and info.create_system == 3 and not info.is_dir():  # (3: made on Unix)
            try:
                os.chmod(folder / info.filename, mode)
            except OSError:
                pass


_PROGRAM_MAGIC = (b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xfe\xed\xfa\xcf",
                  b"\xfe\xed\xfa\xce")  # ELF (Linux), Mach-O 64/32 and universal (macOS)


def _a_program(path: Path) -> bool:
    """Whether *path* is a program to run on the system: on Windows an ``.exe``; elsewhere a file of a program's
    format (`_PROGRAM_MAGIC`) that is no library (``.so``, ``.so.<n>``, ``.dylib``)."""
    if os.name == "nt":
        return path.suffix.lower() == ".exe"
    if ".so" in path.suffixes or path.name.endswith((".so", ".dylib")):
        return False
    try:
        with open(path, "rb") as f:
            return f.read(4) in _PROGRAM_MAGIC
    except OSError:
        return False


def prune_engine(folder: Path) -> list[str]:
    """Every program in *folder* that TASlation never runs deleted: every ``.exe`` but llama-server.exe (the release
    comes with about 25 other tools, a server for remote computation among them); off Windows every program file but
    llama-server (`_a_program`). The DLLs (shared libraries), the licence files and everything else stay. The names
    deleted."""
    gone = []
    for path in sorted(Path(folder).rglob("*")):
        if path.is_file() and path.name.lower() != llama_server.EXE_NAME.lower() and _a_program(path):
            path.unlink()
            gone.append(path.name)
    return gone


# macOS's quarantine mark: the extended attribute a file gets where the program that writes it asks for it - an
# application that declares LSFileQuarantineEnabled (a browser, a mail program) and, by what is reported, programs
# started inside some of them (a terminal within an editor) -; at the first start of a marked program Gatekeeper
# assesses it, and refuses one that is not notarised, as llama.cpp's builds for macOS are not (ad-hoc signed, as the
# linker signs every program for Apple silicon). Python's urllib and tarfile ask for no mark, so the files
# `install_engine` downloads and unpacks carry none where Python runs in a plain terminal - the macOS workflow's runner
# shows what it gives (.github/workflows/macos-core.yml, "What Gatekeeper sees of the translation program"). Where
# they carry it all the same, it is taken off the unpacked files of the release alone, after their archives were
# checked against the pin's sizes and SHA-256 (`unquarantine`): the mark asks whether these files are the ones meant,
# which the pin answers; nothing of the system's policy is changed, and no other file is touched.
QUARANTINE = "com.apple.quarantine"
ON_MACOS = sys.platform == "darwin"
_XATTR_NOFOLLOW = 0x0001  # (the mark of a link itself, never of what it points to)


def _xattr_lib() -> Any:
    """(macOS) libSystem's ``getxattr`` and ``removexattr``, declared."""
    import ctypes

    lib = ctypes.CDLL(None, use_errno=True)  # (the program's own namespace: libSystem is in it)
    lib.getxattr.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32,
                             ctypes.c_int]
    lib.getxattr.restype = ctypes.c_ssize_t
    lib.removexattr.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
    lib.removexattr.restype = ctypes.c_int
    return lib


def unquarantine(folder: Path, lib: Any = None) -> list[str]:
    """(macOS) `QUARANTINE` taken off every file, link and folder in *folder* that carries it (*lib*: libSystem's
    functions, `_xattr_lib`); the names it was taken off, in the order of their paths. Only that one attribute, only
    there: a link's own, never what it points to."""
    lib = lib if lib is not None else _xattr_lib()
    name = QUARANTINE.encode("ascii")
    gone = []
    for path in sorted(Path(folder).rglob("*")):
        where = os.fsencode(path)
        if lib.getxattr(where, name, None, 0, 0, _XATTR_NOFOLLOW) >= 0 and \
                lib.removexattr(where, name, _XATTR_NOFOLLOW) == 0:
            gone.append(path.name)
    return gone


class EngineInUse(OSError):
    """The engine folder could not be moved: a program in it runs (TASlation, or a server it left running)."""


def _swap_engine(new: Path, engine_dir: Path, old: Path, keep_previous: Path | None) -> None:
    """*new* put in place as *engine_dir*: the engine there moved aside first - to *keep_previous* (update.ps1's way
    back, ``.previous\\engine``) when given and free, else to *old*, deleted after - and put back when *new* cannot
    take its place. `EngineInUse` when the engine there cannot be moved."""
    aside: Path | None = None
    if engine_dir.exists():
        aside = keep_previous if keep_previous is not None and not keep_previous.exists() else old
        if aside == old and old.exists():
            shutil.rmtree(old)
        aside.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.replace(engine_dir, aside)
        except OSError as e:
            raise EngineInUse(f"the translation program in {engine_dir} is in use ({e.strerror or e}): close "
                              "TASlation and run this again") from e
    try:
        os.replace(new, engine_dir)
    except OSError:
        if aside is not None:
            os.replace(aside, engine_dir)
        raise
    if aside == old:
        shutil.rmtree(old, ignore_errors=True)


BUILD_DOWNLOADING = "Downloading {0} ({1:,.0f} MB), TASlation's build of {2} for this GPU, from TASlation's release ..."
BUILD_INSTALLED = "{0} is TASlation's build for this GPU now; the other files are llama.cpp's release {1}."
BUILD_NOT_INSTALLED = ("TASlation's build of {0} for this GPU was not installed ({1}): llama.cpp's own file stays, and "
                       "the installation goes on.")


def _link_tree(source: Path, target: Path, leave_out: set[str]) -> None:
    """Every file of *source* into *target* (made), each a hard link of its file (the same folder's disk: nothing is
    copied), else a copy; the names of *leave_out* at *source*'s top left out."""
    for path in sorted(Path(source).rglob("*")):
        rel = path.relative_to(source)
        if len(rel.parts) == 1 and rel.name in leave_out:
            continue
        there = target / rel
        if path.is_dir():
            there.mkdir(parents=True, exist_ok=True)
            continue
        there.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(path, there)
        except OSError:
            shutil.copy2(path, there)


def _apply_build(folder: Path, build: dict[str, Any], variant: str, app_dir: Path,
                 cancel: threading.Event) -> dict[str, Any] | None:
    """TASlation's build *build* (`engine_build`) of one file put into the engine files in *folder*: its ZIP
    downloaded into `ENGINE_DOWNLOADS` (deleted again after) and checked against the pin's size and SHA-256, its
    entries checked (`build_files`, no other) and its DLL against ``dll_sha256``, the notice and licence text
    written beside the release's DLL (each a file of its own: one there may be a hard link of the engine it replaces)
    and the DLL put in its place last, in one move. What the stamp records of it; None, with the line
    `BUILD_NOT_INSTALLED`, when anything of it fails - the release's own file is then the one in *folder*.
    `Cancelled` goes to the caller."""
    downloads = app_dir / ENGINE_DOWNLOADS
    archive = downloads / build["file"]
    dll_name = build["dll"]
    written: list[Path] = []

    def forget() -> None:  # (the build's ZIP alone: the release's downloads beside it are install_engine's)
        archive.unlink(missing_ok=True)
        archive.with_name(archive.name + ".part").unlink(missing_ok=True)
        with contextlib.suppress(OSError):
            downloads.rmdir()
    try:
        short = _room(build["bytes"] * 3 / 1e9 + 0.1, app_dir)
        if short:
            raise OSError(short)
        target_dll = engine_backend(folder, variant)
        if target_dll is None or target_dll.name != dll_name:
            raise OSError(f"the release's files hold no {dll_name}")
        downloads.mkdir(parents=True, exist_ok=True)
        whole = (archive.is_file() and archive.stat().st_size == build["bytes"]
                 and sha256_of(archive) == build["sha256"])
        if not whole:
            archive.unlink(missing_ok=True)
            print(_t(BUILD_DOWNLOADING, build["file"], build["bytes"] / 1e6, dll_name), flush=True)
            _download_checked(build["url"], archive, build["bytes"], build["sha256"], cancel, 10)
        with zipfile.ZipFile(archive) as zf:
            names = sorted(zf.namelist())
            if names != sorted(build_files(dll_name)):
                raise OSError(f"{build['file']} holds {', '.join(names)}, not {', '.join(build_files(dll_name))}")
            data = {name: zf.read(name) for name in names}
        if hashlib.sha256(data[dll_name]).hexdigest() != build["dll_sha256"]:
            raise OSError(f"{dll_name} in {build['file']} is not the one the pin names")
        for name, content in data.items():
            if name != dll_name:
                path = target_dll.parent / name
                path.unlink(missing_ok=True)
                written.append(path)
                path.write_bytes(content)
        staged = target_dll.with_name(dll_name + ".new")
        staged.unlink(missing_ok=True)
        written.append(staged)
        staged.write_bytes(data[dll_name])
        os.replace(staged, target_dll)  # (the one step that changes the release's file: whole, or not at all)
    except (Cancelled, KeyboardInterrupt):
        for path in written:
            path.unlink(missing_ok=True)
        forget()
        raise
    except (OSError, ValueError, KeyError, http.client.HTTPException, zipfile.BadZipFile) as e:
        for path in written:
            path.unlink(missing_ok=True)
        forget()
        print(_t(BUILD_NOT_INSTALLED, dll_name, e))
        return None
    forget()
    return {"name": build["name"], "file": build["file"], "sha256": build["sha256"], "dll": dll_name,
            "dll_sha256": build["dll_sha256"]}


def _switch_build(engine_dir: Path, build: dict[str, Any], variant: str, app_dir: Path,
                  keep_previous: Path | None, cancel: threading.Event) -> int:
    """The pinned release in *engine_dir* as it is, with TASlation's build *build* of one of its files in place of the
    file there: a new engine folder made of hard links to the files there (`_link_tree`), the build put into it
    (`_apply_build`) and the stamp with it, then put in place as the release is (`_swap_engine`: the engine there goes
    to *keep_previous* when given, update.ps1's way back). Where anything of it fails the engine there stays as it is,
    with the line `BUILD_NOT_INSTALLED`: 0 either way (the installation goes on); `Cancelled` to the caller."""
    new = app_dir / ENGINE_NEW
    try:
        if new.exists():
            shutil.rmtree(new)
        _link_tree(engine_dir, new, {ENGINE_STAMP})
    except OSError as e:
        shutil.rmtree(new, ignore_errors=True)
        print(_t(BUILD_NOT_INSTALLED, build["dll"], e))
        return 0
    try:
        got = _apply_build(new, build, variant, app_dir, cancel)
    except (Cancelled, KeyboardInterrupt):
        shutil.rmtree(new, ignore_errors=True)
        raise
    if got is None:
        shutil.rmtree(new, ignore_errors=True)
        return 0
    stamp = {**(engine_stamp(engine_dir) or {}), "build": got,
             "installed": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        (new / ENGINE_STAMP).write_text(json.dumps(stamp, indent=1) + "\n", encoding="utf-8")
        _swap_engine(new, engine_dir, app_dir / ENGINE_OLD, keep_previous)
    except OSError as e:
        shutil.rmtree(new, ignore_errors=True)
        print(_t(BUILD_NOT_INSTALLED, build["dll"], e))
        return 0
    print(_t(BUILD_INSTALLED, build["dll"], stamp.get("tag")))
    return 0


def install_engine(variant: str, app_dir: Path = APP_DIR, pin_path: Path | None = None,
                   keep_previous: Path | None = None, keep_partial: bool = False,
                   cancel: threading.Event | None = None, build: str = "") -> int:
    """The translation program in *variant* (`ENGINE_VARIANTS`: "cpu", "cuda", "vulkan") of the release the pin file
    names (`read_engine_pin`; on another system than Windows the build its ``systems`` entry names, `pin_for_system`),
    installed as ``<app_dir>\\engine`` (where `taslation.llama_server.find_engine` looks): each of the variant's files
    downloaded into `ENGINE_DOWNLOADS` (taken up from where it stopped) and checked against its pinned size and
    SHA-256 before anything is unpacked, all of them unpacked together into `ENGINE_NEW` (`_unpack`: an archive's one
    folder left out), the programs TASlation never runs deleted (`prune_engine`), on macOS the quarantine mark taken
    off the files where they carry it (`unquarantine`), llama-server.exe (and a GPU build's backend,
    `ENGINE_BACKENDS`: ggml-cuda.dll, ggml-vulkan.dll) looked for, the release and variant written into it
    (`ENGINE_STAMP`), and only then put in place (`_swap_engine`; the engine there goes to *keep_previous* when given,
    update.ps1's way back). An engine of the pinned release that serves *variant* already (`engine_current`: the same
    build, or a GPU build where the CPU build is wanted) is left as it is. The downloads are deleted at the end; after a
    failure with *keep_partial* (install.ps1's attempts) they stay for the next try, unless the server refused them.
    *build*: TASlation's build of one of the files the pin names for this GPU (`engine_build`, install.ps1's choice;
    "" for none) - put into the new engine before it takes its place (`_apply_build`), or into the release there as it
    is (`_switch_build`); the release's own file where it fails, with one line, and the installation goes on. An engine
    with such a build where none is wanted is installed anew from the release. The exit code: 0, 1, CANCELLED, NO_ROOM,
    REFUSED."""
    app_dir = Path(app_dir)
    pin_file = Path(pin_path) if pin_path else app_dir / ENGINE_PIN
    try:
        pin = read_engine_pin(pin_file)
    except (OSError, ValueError) as e:
        print(_t("The translation program was not installed: its pin file cannot be read ({0}).", e))
        return 1
    system = engine_system()
    if system == ENGINE_INTEL_MAC:
        return _refuse_intel_mac("The translation program was not installed: ", sys.stdout)
    pin = pin_for_system(pin, system)  # (Windows: the pin as it is)
    if variant not in pin["variants"]:
        named = repr(variant) if system == ENGINE_WINDOWS else repr(f"{variant} for {system or sys.platform}")
        print(_t("The translation program was not installed: {0} has no variant {1}.", pin_file.name, named))
        return 1
    files = pin["variants"][variant]
    engine_dir = app_dir / llama_server.ENGINE_FOLDER
    what = _t("the translation program (llama.cpp {0}, {1})", pin["tag"], variant)
    wanted = engine_build(pin, build, variant) if build else None
    if build and wanted is None:
        entry = (pin.get(llama_server.BUILDS_KEY) or {}).get(build)
        why = (f"{pin_file.name} holds placeholders for the build {build!r}" if build_placeholder(entry) else
               f"{pin_file.name} names no build {build!r} of llama.cpp {pin['tag']} ({variant})")
        print(_t(BUILD_NOT_INSTALLED, ENGINE_BACKENDS.get(variant) or build, why))
    cancel = cancel or threading.Event()
    stamp = engine_stamp(engine_dir) or {}
    if (wanted is not None and stamp.get("tag") == pin["tag"] and stamp.get("variant") == variant
            and (engine_dir / llama_server.EXE_NAME).is_file() and build_installed(stamp) != _build_key(wanted)):
        try:  # (the release is there: its one file replaced, nothing else downloaded)
            return _switch_build(engine_dir, wanted, variant, app_dir, keep_previous, cancel)
        except (Cancelled, KeyboardInterrupt):
            print(_t("Stopped: nothing was left behind."))
            return tinstall.CANCELLED
    if engine_current(engine_dir, pin, variant, wanted):
        there = (engine_stamp(engine_dir) or {}).get("variant")
        if there == variant:
            print(_t("{0} is already installed.", _say_first(what)))
        else:  # (a GPU build where the CPU build is wanted)
            print(_t("The translation program (llama.cpp {0}, {1}) is already installed; it runs on the processor "
                     "too.", pin["tag"], there))
        return 0
    # the room it needs while it is installed: the downloads and the unpacked files beside them (an engine there is
    # moved aside, or into .previous\engine for update.cmd -Back, in the same folder: it takes no more room than it
    # takes now)
    total = sum(item["bytes"] for item in files) + (wanted["bytes"] if wanted else 0)
    short = _room((total + engine_disk_bytes(pin, variant)) / 1e9 + 0.1, app_dir)
    if short:
        print(_t("Too little disk space for {0}: {1}. Nothing was downloaded.", what, short))
        return tinstall.NO_ROOM
    downloads = app_dir / ENGINE_DOWNLOADS
    new = app_dir / ENGINE_NEW
    try:
        downloads.mkdir(parents=True, exist_ok=True)
        archives = []
        for item in files:
            target = downloads / item["file"]
            whole = (target.is_file() and target.stat().st_size == item["bytes"]
                     and sha256_of(target) == item["sha256"])
            if not whole:
                target.unlink(missing_ok=True)
                print(_t("Downloading {0} ({1:,.0f} MB) from llama.cpp's release {2} ...", item["file"],
                         item["bytes"] / 1e6, pin["tag"]), flush=True)
                _download_checked(pin["base_url"] + item["file"], target, item["bytes"], item["sha256"], cancel, 10)
            archives.append(target)
        if new.exists():
            shutil.rmtree(new)
        new.mkdir(parents=True)
        for archive in archives:
            _unpack(archive, new)
        pruned = prune_engine(new)
        _say(f"Left out {len(pruned)} programs TASlation never runs: {', '.join(pruned) or 'none'}")
        if ON_MACOS:  # (the release's files alone, checked against the pin: `QUARANTINE`)
            marked = unquarantine(new)
            if marked:
                _say(f"The quarantine mark taken off {len(marked)} of the release's files: {', '.join(marked)}")
        exe = new / llama_server.EXE_NAME
        if not exe.is_file():
            raise OSError(f"the release's files hold no {llama_server.EXE_NAME} at their top")
        if os.name != "nt" and not os.access(exe, os.X_OK):  # (an archive that kept no modes: it is to run)
            exe.chmod(exe.stat().st_mode | 0o111)
        if variant in ENGINE_BACKENDS and engine_backend(new, variant) is None:
            raise OSError(f"the release's files hold no {ENGINE_BACKENDS[variant]}")
        stamp = {"tag": pin["tag"], "variant": variant, "files": [item["file"] for item in files],
                 "installed": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        got = _apply_build(new, wanted, variant, app_dir, cancel) if wanted else None
        if got is not None:
            stamp["build"] = got
        (new / ENGINE_STAMP).write_text(json.dumps(stamp, indent=1) + "\n", encoding="utf-8")
        _swap_engine(new, engine_dir, app_dir / ENGINE_OLD, keep_previous)
    except (Cancelled, KeyboardInterrupt):
        shutil.rmtree(new, ignore_errors=True)
        shutil.rmtree(downloads, ignore_errors=True)
        print(_t("Stopped: nothing was left behind."))
        return tinstall.CANCELLED
    except (OSError, http.client.HTTPException, zipfile.BadZipFile) as e:
        shutil.rmtree(new, ignore_errors=True)
        refused = refused_code(e)
        if refused is not None:
            shutil.rmtree(downloads, ignore_errors=True)
            print(refused_text(_say_first(what), refused))
            return tinstall.REFUSED
        if keep_partial and not isinstance(e, EngineInUse):
            print(_t("{0} was not installed: {1}. What was downloaded is kept, and the next try goes on from there.",
                     _say_first(what), e))
        else:
            shutil.rmtree(downloads, ignore_errors=True)
            print(_t("{0} was not installed: {1}.", _say_first(what), e))
        return 1
    shutil.rmtree(downloads, ignore_errors=True)
    print(_t("{0} is installed.", _say_first(what)))
    if wanted and stamp.get("build"):
        print(_t(BUILD_INSTALLED, wanted["dll"], pin["tag"]))
    return 0


def check_engine(app_dir: Path) -> None:
    """--check: what the engine folder holds against the pin file (no network; nothing read but the stamp)."""
    engine_dir = Path(app_dir) / llama_server.ENGINE_FOLDER
    try:
        pin = read_engine_pin(Path(app_dir) / ENGINE_PIN)
    except (OSError, ValueError) as e:
        print(f"Translation program: the pin file cannot be read ({e})")
        return
    stamp = engine_stamp(engine_dir)
    if not (engine_dir / llama_server.EXE_NAME).is_file():
        print(f"Translation program: not installed (no {llama_server.EXE_NAME} in {engine_dir})")
    elif stamp is None:
        print(f"Translation program: {engine_dir}, of no known release")
    else:
        variant = stamp.get("variant")
        notes = []
        if variant not in ENGINE_VARIANTS:
            notes.append("a build this version of TASlation does not know")
        elif variant in ENGINE_BACKENDS and engine_backend(engine_dir, variant) is None:
            notes.append(f"its {ENGINE_BACKENDS[variant]} is missing")
        if stamp.get("tag") != pin["tag"]:
            notes.append(f"this version of TASlation names {pin['tag']}")
        built = build_installed(stamp)
        if built is not None:
            notes.append(f"{(stamp.get('build') or {}).get('dll', 'one file')} is TASlation's build {built[0]}")
        print(f"Translation program: llama.cpp {stamp.get('tag')} ({variant})" + "".join("; " + n for n in notes))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models-dir", type=Path, default=None,
                    help=f"where to put the models (default: {default_models_dir()}; env TASLATION_MODELS_DIR)")
    ap.add_argument("--check", action="store_true",
                    help="only verify what is installed (no network; the translation models' checksums are read)")
    ap.add_argument("--skip-ocr", action="store_true", help="do not download the OCR models")
    ap.add_argument("--skip-page-models", action="store_true", help="do not download the layout and inpainting models")
    ap.add_argument("--agreed", action="store_true", help=argparse.SUPPRESS)  # install.ps1: the person has agreed there
    ap.add_argument("--brief", action="store_true", help=argparse.SUPPRESS)  # install.ps1: no paths, sizes or checksums
    ap.add_argument("--font", action="store_true", help="also download Comic Neue Bold and Bold Italic (OFL-1.1) for lettering")
    ap.add_argument("--fonts", action="store_true",
                    help="also download Noto Sans (OFL-1.1) for Chinese, Korean, Thai, Arabic, Hebrew, Hindi, Bengali, "
                         "Cyrillic, Greek and Vietnamese targets (~55 MB)")
    ap.add_argument("--translator-for", metavar="LANGUAGE",
                    help="only install the translation model for translating into LANGUAGE (English, Turkish, ...): "
                         "PLaMo 3 Translate 2B, after you agree to its licence, or for Portuguese (Brazil) and Turkish "
                         "Qwen3.5 4B")
    ap.add_argument("--engine", choices=ENGINE_VARIANTS,
                    help="only install the translation program (llama.cpp's server, the release engine-pin.json "
                         "names) in this variant: on Windows vulkan for a GPU of any maker, else cpu; on Linux cuda "
                         "for an NVIDIA GPU, vulkan for a GPU of another maker (AMD, Intel, ...), else cpu")
    ap.add_argument("--app-dir", type=Path, default=APP_DIR, help=argparse.SUPPRESS)  # (the tests: another folder)
    ap.add_argument("--engine-build", metavar="NAME", default="",
                    help="with --engine: TASlation's build NAME of one of its files, as engine-pin.json's gpu_builds "
                         "names it (install.ps1 chooses it: vulkan, TASlation's ggml-vulkan.dll, for every GPU)")
    # update.ps1's run of install.ps1: the engine replaced goes there (update.cmd -Back puts it back)
    ap.add_argument("--engine-keep", type=Path, default=None, help=argparse.SUPPRESS)
    ap.add_argument("--plamo-agreed", metavar="WHERE", nargs="?", const="install",
                    help=argparse.SUPPRESS)  # install.ps1 or the window: the person agreed to PLaMo's licence there
    ap.add_argument("--progress", action="store_true", help=argparse.SUPPRESS)  # the window: progress lines, cancel
    # an installed package's setup window (taslation.package_setup): the OCR models (with --agreed), the fonts and the
    # translation model LANGUAGE needs (PLaMo with --plamo-agreed, or agreed to before), in one run
    ap.add_argument("--package-setup", metavar="LANGUAGE", help=argparse.SUPPRESS)
    ap.add_argument("--page-models", action="store_true", help=argparse.SUPPRESS)  # ... the layout model and LaMa too
    # install.ps1, which tries a failed download again: what was downloaded so far stays for that try
    ap.add_argument("--keep-partial", action="store_true", help=argparse.SUPPRESS)
    # install.ps1 in a language other than English: its installer-texts.json and the language (`_t`)
    ap.add_argument("--texts", type=Path, default=None, help=argparse.SUPPRESS)
    ap.add_argument("--language", default="", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if osys.intel_mac():  # (before anything is downloaded)
        return _refuse_intel_mac("", sys.stderr)
    global _brief, _progress, _texts
    _brief = args.brief
    _progress = args.progress
    _texts = load_texts(args.texts, args.language) if args.texts and args.language else {}
    for stream in (sys.stdout, sys.stderr):  # a path this console's code page has no letters for
        try:
            stream.reconfigure(errors="backslashreplace")  # type: ignore[union-attr]
        except Exception:
            pass

    models_dir = (args.models_dir or default_models_dir()).expanduser().resolve()

    if args.engine:
        return install_engine(args.engine, args.app_dir, keep_previous=args.engine_keep, keep_partial=args.keep_partial,
                              build=args.engine_build)

    if args.package_setup:
        state_dir, setting, _language = _settings_for_translator()
        return setup_package(args.package_setup, models_dir, state_dir, args.agreed, args.plamo_agreed,
                             _watch_for_cancel(), setting, args.page_models)

    if args.translator_for:
        state_dir, setting, _language = _settings_for_translator()
        return install_translator(args.translator_for, models_dir, state_dir, args.plamo_agreed, _watch_for_cancel(),
                                  args.keep_partial, setting)

    if args.check:
        ok = all([report_dir(model, models_dir) for model in OCR_MODELS])
        earlier = OCR_CPT_FLEX.dirname
        if OCR_CPT.missing(models_dir) and not OCR_CPT_FLEX.missing(models_dir):
            print(f"{earlier} (the third reader before {OCR_CPT.dirname}) is there: TASlation reads with it until "
                  f"{OCR_CPT.dirname} is installed")
        elif not OCR_CPT.missing(models_dir) and (models_dir / earlier).is_dir():
            print(f"{earlier} is no longer read ({OCR_CPT.dirname} reads in its place): it is kept for an earlier "
                  f"version (update.cmd -Back); you may delete it ({OCR_CPT_FLEX.mb} MB)")
        for paged in PAGE_MODELS:
            lacking = paged.missing(models_dir)
            print(f"{paged.dirname}: " + (f"not installed ({', '.join(lacking)}); TASlation works without it" if lacking else "ready"))
        fonts = sorted((models_dir / "fonts").glob("*.ttf")) if (models_dir / "fonts").is_dir() else []
        print(f"Fonts in {models_dir / 'fonts'}: {', '.join(f.name for f in fonts) or '(none; system fonts will be used)'}")
        check_translators(models_dir)
        check_engine(args.app_dir)
        return 0 if ok else 1

    _say("TASlation model setup - this step uses the network; nothing else in TASlation does.")
    try:
        wanted = [model for model in OCR_MODELS if model.missing(models_dir)] if not args.skip_ocr else []
        if wanted:
            if not args.agreed and not agreed_to_ocr_licence():
                print(_t("Not agreed: nothing was downloaded. TASlation cannot read pages without the OCR models."))
                return 1
            for model in wanted:
                download_ocr(model, models_dir)
                if not report_dir(model, models_dir):
                    print(_t("The OCR model download is incomplete; please re-run this script."))
                    return 1
        paged = [model for model in PAGE_MODELS if model.missing(models_dir)] if not args.skip_page_models else []
        if paged and (args.agreed or agreed_to_page_models()):
            for model in paged:
                download_paged(model, models_dir)
        elif paged:
            print(_t("Not agreed: the layout and inpainting models were not downloaded. TASlation works without "
                     "them."))
        if args.font:
            download_font(models_dir)
        if args.fonts:
            download_noto_fonts(models_dir)
    except (OSError, http.client.HTTPException) as e:
        refused = refused_code(e)
        if refused is not None:
            print(_t("The download failed: the server refused it or no longer has the file (HTTP {0}). Running this "
                     "again will not help: update TASlation (a newer version names the current files), or look at the "
                     "project's issues page.", refused))
            return tinstall.REFUSED
        print(_t("The download failed: {0}. Check the network and the disk space, and run this again.", e))
        return 1
    _say("\nDone. You can go offline now; TASlation itself never needs the network again.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
