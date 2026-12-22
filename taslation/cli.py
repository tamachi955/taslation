"""Command line entry points.

The network guard is installed first, before any heavy library is imported, so
nothing that follows can reach anything but the port of the translation engine
TASlation starts on this computer (`llama_server`, `netguard.follow_port`).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from . import __version__, errorlog, jurisdictions, netguard, notice, threads
from .config import ConfigError, Settings

LOG = errorlog.LOG.getChild("cli")
# a failed start's box offers the details for a report (Windows' own box: its Yes and No are in Windows' language)
COPY_QUESTION = ("\n\nCopy the details for a report to the clipboard? (The version, the system and the error; "
                 "nothing from your books.)")


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass


def _book_parts(parser: argparse.ArgumentParser) -> None:
    """--series and --volume: the book's name as the window's two fields give it (`_given_book`)."""
    parser.add_argument("--series", help="the book's series: with --volume (or alone, a book of one volume) it names "
                                         "the book, in place of --book")
    parser.add_argument("--volume", help="the book's volume, with --series: a number (3, ３, ③, 三, 第3巻 are all 3; "
                                         "10.5), or 上, 中, 下, 前編, 後編")


def _given_book(args: argparse.Namespace, settings: Settings | None = None) -> str | None:
    """The book the command line names: ``--book NAME`` in the one spelling its series and volume make
    (`bookname.split_name`: "Some Title 3" for "Some Title 第3巻"), else ``--series`` with ``--volume`` (or alone: a
    book of one volume), composed as the window's two fields are (`bookname.compose`; what the parser would split
    otherwise is remembered as the reader's split, `bookname.remember`); found again in the cache folder of
    *settings* under an older spelling of the same name ("Some Title 3巻" kept before: `cache.CacheStore.kept_name`).
    A ``--book`` that names no book, or a temporary name, stays as given. None when none names a book. SystemExit for
    ``--volume`` without ``--series`` or with ``--book``, and for a volume that is no volume."""
    from . import bookname
    from .bookid import generic_book_name
    from .cache import CacheStore

    book, series, volume = (getattr(args, name, None) for name in ("book", "series", "volume"))
    if volume is not None and (not (series or "").strip() or (book or "").strip()):
        raise SystemExit("error: --volume goes with --series (the book's series), not alone nor with --book")
    if book is not None and book.strip():
        if generic_book_name(book) or bookname.is_temporary(book):
            return book  # (refused, or kept as it is, by the command)
        name = bookname.split_name(book).name or book
    elif series is not None and series.strip():
        try:
            name = bookname.remember(series, volume or "")
        except ValueError:
            raise SystemExit(f"error: --volume {volume!r} is no volume: give its number (3, ３, 三, 第3巻), or 上, 中, "
                             "下, 前編, 後編; an edition such as 完全版 belongs to the series") from None
    else:
        return None
    return CacheStore(settings.cache_dir).kept_name(name) if settings is not None else name


def build_parser() -> argparse.ArgumentParser:
    from .i18n import UI_LANGUAGES

    p = argparse.ArgumentParser(
        prog="taslation",
        description="Manga translation on this computer, for books you own. While it reads, the only network peer "
                    "is the translation program TASlation starts on this computer; a translation model is downloaded "
                    "only when you agree.",
    )
    p.add_argument("--version", action="version", version=f"taslation {__version__}")
    p.add_argument("--config", type=Path, help="path to taslation.toml (default: ./taslation.toml, else the one in the state "
                                                "folder, ~/.taslation, when present)")
    p.add_argument("--models-dir", type=Path, help="where setup_models.py put the models")
    p.add_argument("--model", help="translation model (default from the configuration, translator_model = \"auto\": "
                                   "the target language chooses, PLaMo 3 Translate 2B for most, Qwen3.5 4B for "
                                   "Brazilian Portuguese and Turkish)")
    p.add_argument("--margins", help="pixels of the capture to ignore: left,top,right,bottom")
    p.add_argument("--font", help="TTF/OTF font for the rendered text")
    p.add_argument("--uppercase", action="store_true", help="render translations in capitals (scanlation style)")
    p.add_argument("--language", help="target language (default from the configuration, target_language: English)")
    p.add_argument("--ui-language", choices=list(UI_LANGUAGES), metavar="CODE",
                   help=f"language of the window: {', '.join(UI_LANGUAGES)} (default: as chosen on the first start)")
    p.add_argument("--debug", action="store_true")

    sub = p.add_subparsers(dest="command")

    g = sub.add_parser("gui", help="start TASlation over the viewer (default)")
    g.add_argument("--window", help="pick the viewer window whose title contains this text")
    g.add_argument("--book", help="name used for the translation cache (default: derived from the window title)")
    _book_parts(g)
    g.add_argument("--auto", action=argparse.BooleanOptionalAction, default=True,
                   help="Auto-translate (on by default): every page turn in the viewer is translated; --no-auto "
                        "starts with it off")
    # (TASlation's own window went in 2.0.0: these options of 1.0.1 are taken and ignored, said in the log)
    g.add_argument("--on-top", "--full-screen", "--reading", dest="window_options", action="append_const",
                   const=True, help=argparse.SUPPRESS)
    g.add_argument("--role", choices=["reader", "translator"],
                   help="start in Reader mode (reader: every click goes to the viewer) or editing (translator, the "
                        "default: the page's regions edited over the viewer, which takes the keys only)")

    wn = sub.add_parser("windows", help="list capturable windows")
    wn.add_argument("--forget-share", action="store_true",
                    help="(a Wayland session) drop the kept permission to share the same window again without the "
                         "desktop's dialog: the next share asks in the dialog")
    sub.add_parser("doctor", help="check models, fonts, the translation program and the network guard")
    nt = sub.add_parser("notice", help="print the legal notice shown at the start (--reset: show it again on the next start)")
    nt.add_argument("--country", metavar="CODE",
                    help="print the part for this country: a two-letter code such as JP, GB or US, or 'other' "
                         "(default: the country chosen in the window)")
    nt.add_argument("--reset", action="store_true",
                    help="forget that the notice was dismissed in the window or printed on the command line")

    t = sub.add_parser("translate", help="translate an image file of your own (test images, screenshots); nothing is written to disk")
    t.add_argument("image", type=Path)
    t.add_argument("--show", action="store_true", help="show the result in a preview window")
    t.add_argument("--translator", choices=["ollama", "echo", "none"], default="ollama")
    t.add_argument("--no-translate", action="store_true", help="detect and OCR only")
    t.add_argument("--book", help="use/fill the translation cache for this book name")
    _book_parts(t)
    t.add_argument("--json", action="store_true", help="print the full result as JSON")

    r = sub.add_parser("read", help="capture the viewer window once, translate it and show the result")
    r.add_argument("--window", required=True)
    r.add_argument("--book")
    _book_parts(r)
    r.add_argument("--translator", choices=["ollama", "echo", "none"], default="ollama")
    r.add_argument("--json", action="store_true")

    rv = sub.add_parser("review", help="list the cached translations flagged for a second look (set small, a "
                                        "rendering missed, far longer or shorter than the Japanese, the OCR unsure)")
    rv.add_argument("--book", help="the book (see `taslation cache list`); or name it with --series and --volume")
    _book_parts(rv)
    rv.add_argument("--language", default=argparse.SUPPRESS,  # as given before the command, or the configured one
                    help="target language of the cache (default: the configured one)")
    rv.add_argument("--notes", action="store_true", help="also list the notes for the reader kept with the translations")
    rv.add_argument("--corrections", action="store_true",
                    help="list the translations you corrected yourself instead "
                         "(the window's \"Corrected translations\")")
    c = sub.add_parser("cache", help="list, delete, export or import translation caches (text only, never images); "
                                     "imports, undo: the imports made into a book and taking one back; "
                                     "protect: protect the saved files still in plain text, and count them")
    c.add_argument("action", choices=["list", "delete", "path", "export", "import", "imports", "undo", "protect"])
    c.add_argument("target", nargs="?", metavar="BOOK|FILE",
                   help="delete, export, imports, undo: the book; import: the file")
    c.add_argument("--out", type=Path,
                   help="export: the file to write, an open mangamod file (docs/MANGAMOD.md), not encrypted")
    c.add_argument("--kind", choices=["translation", "dictionary"], default="translation",
                   help="export: the book's translations in the target language (--language) with its page "
                        "information (default), or the series dictionary it reads in that language")
    c.add_argument("--translator", action="append", dest="translators", metavar="NAME", default=[],
                   help="export: a translator's name to write in the file (again for several; default: none)")
    c.add_argument("--series", help="export --kind dictionary: this series' dictionary, in place of BOOK's; import: "
                                    "the series dictionary a dictionary file joins (default: the series the file "
                                    "names)")
    c.add_argument("--force", action="store_true", help="export: write over the --out file when it exists")
    c.add_argument("--replace", action="store_true",
                   help="import of a file of the earlier encrypted export: replace the book's cache instead of "
                        "merging the file's pages into it")
    c.add_argument("--list", action="store_true", dest="list_only",
                   help="import: say what the file holds, and import nothing")
    c.add_argument("--book", action="append", dest="books", metavar="NAME",
                   help="import: the book a mangamod file's translations go into (default: the one its series and "
                        "volume name); of a file of the earlier export, only this book (again for several)")
    c.add_argument("--take-file", action="store_true",
                   help="import: where the series dictionaries say otherwise, take the file's values (default: "
                        "yours stay; what the file adds is added); of a file of the earlier export, also its lines "
                        "where you corrected the translation here and its page information and series defaults")
    c.add_argument("--id", dest="import_id", metavar="ID", help="undo: the import to take back (see `cache imports`)")
    c.add_argument("--confirm", action="store_true",
                   help="export, import, undo: after the note on what the command does, ask \"Continue? [y/N]\" "
                        "(without it the note is printed and nothing is asked: scripts)")

    an = sub.add_parser("annotations", help="list the books with local annotations (rectangles, notes, skipped pages, "
                                             "reading orders): counts and files, never page text")
    an.add_argument("action", choices=["list"])
    an.add_argument("--json", action="store_true", help="print the raw list as JSON")

    gl = sub.add_parser("glossary", help="the reader's glossary per series: names and terms with their renderings")
    gl.add_argument("action", choices=["list", "show", "set", "delete", "apply", "font", "lettering", "path"])
    gl.add_argument("series", nargs="?")
    gl.add_argument("term", nargs="?", help="the term as written in the book (set/delete); the font's family name (font); "
                                            "the kind of region (lettering: thought, shout, narration, handwritten, sfx)")
    gl.add_argument("--clear", action="store_true", help="font: suggest no font (the automatic one is used)")
    gl.add_argument("--family",
                    help="lettering: the font family for the kind (\"\" = the series dictionary's lettering font)")
    gl.add_argument("--italic", action=argparse.BooleanOptionalAction, default=None, help="lettering: italic on or off")
    gl.add_argument("--bold", action=argparse.BooleanOptionalAction, default=None, help="lettering: bold on or off")
    gl.add_argument("--reset", action="store_true", help="lettering: back to the built-in style for the kind")
    gl.add_argument("rendering", nargs="?", help="how to write it in the target language (set)")
    gl.add_argument("--note", default="", help="who or what it is, tone (set)")
    gl.add_argument("--book", help="apply: the cached volume to fix (default: every cached volume of the series)")
    gl.add_argument("--volume", help="apply: the cached volume of the series to fix, by its number (as --book "
                                     "\"<series> <volume>\")")
    gl.add_argument("--rename", action="append", default=[], metavar="OLD=NEW",
                    help="apply: an extra rendering to replace, e.g. --rename Hja=Hya (repeatable)")
    gl.add_argument("--dry-run", action="store_true", help="apply: only report what would change")


    a = sub.add_parser("audit", help="run the pipeline on an image and print every network call that happened")
    a.add_argument("image", type=Path)
    a.add_argument("--translator", choices=["ollama", "echo", "none"], default="ollama")
    return p


def load_settings(args: argparse.Namespace) -> Settings:
    settings = Settings.load(args.config)
    overrides: dict[str, Any] = {
        "models_dir": args.models_dir,
        "translator_model": args.model,
        "margins": args.margins,
        "font_path": args.font,
        "target_language": args.language or None,
        "ui_language": getattr(args, "ui_language", None),
        "debug": True if args.debug else None,
    }
    if args.uppercase:
        overrides["uppercase"] = True
    settings = settings.with_overrides(**overrides)
    settings.validate()
    if settings.ignored_keys and sys.stderr is not None:  # (the window names them itself, once)
        print(f"warning: {settings.config_path} has settings this version does not know, left out: "
              f"{', '.join(settings.ignored_keys)}", file=sys.stderr)
    return settings


# --- helpers -------------------------------------------------------------------

def build_translator(settings: Settings, kind: str, model: str | None = None):
    """The translator *kind* ("ollama": the translation model's, "echo", "none") for the settings; for the model with
    *model* (the id `translation_model` chose; decided here when not given). Nothing is started (the engine starts
    with the first request, `ChatTranslator.ensure_loaded`)."""
    from .translate import EchoTranslator, NullTranslator
    from .translate.models import make_translator

    if kind == "echo":
        return EchoTranslator()
    if kind == "none":
        return NullTranslator()
    return make_translator(settings, model or translation_model(settings).name)


def translation_model(settings: Settings) -> Any:
    """What `taslation.translate.models.choose` makes of the settings: the model to translate with (with ``"auto"``,
    the one the target language needs, or Qwen standing in for a PLaMo not installed yet) and what to say of it
    (``translator.model_missing``, ``translator.other_model``), from the models whose files are installed
    (`translate.models.installed_ids`: the disk alone)."""
    from .translate.models import choose, installed_ids

    return choose(settings.translator_model, settings.target_language, installed_ids(settings.models_dir))


TRANSLATING_COMMANDS = ("translate", "read")  # the commands --language gives a translator model to


def _console_yes(question: str) -> bool:
    """A yes at the console (y, yes, or what a Japanese input method gives); no console to ask is a no."""
    if not sys.stdin or not sys.stdin.isatty():
        print(f"{question} n (no console to ask)")
        return False
    try:
        answer = input(question + " ")
    except (EOFError, OSError):
        return False
    return answer.strip().lower() in ("y", "yes", "ｙ", "ｙｅｓ", "はい")


def ensure_translator(settings: Settings, language: str) -> bool:
    """--language asks for a language whose translation model is not installed (only one of PLaMo and Qwen is at a
    time, `translator_install`): the person is asked, in plain words, to download it (its size) and to have the one
    no longer needed removed (the room freed); PLaMo's licence comes first. The install is setup_models.py's, in a
    process of its own (this one stays offline). Whether the model is there now; when not, the command translates
    nothing. (What is installed is read from the model files, `translate.models.installed_ids`; the download and the
    removal are `translator_install`'s.)"""
    from . import translator_install as ti
    from .translate.models import installed_ids

    state_dir = Path(settings.state_dir)
    switch = ti.plan(language, installed_ids(settings.models_dir), settings.translator_model)
    if switch is None:
        return True
    name = ti.shown_name(switch.needed)
    print(f"Translating into {language} needs the translation model {name}, which is not installed: about "
          f"{ti.size_text(switch.needed.size_gb)} GB to download.")
    if switch.unneeded is not None:
        print(f"{ti.shown_name(switch.unneeded)} is not needed for {language} and is then removed, which frees about "
              f"{ti.size_text(switch.freed_gb)} GB.")
    missing = f"Translation is off: {language} needs {name}, which is not installed."
    off = (f"{missing} Run the command again and answer y, "
           + ("or choose File > Download model in TASlation's window" if in_package() else
              f"or run: python setup_models.py --translator-for \"{language}\""))
    if not _console_yes("Download it now? [y/N]"):
        print(off)
        return False
    if switch.needed.id == ti.PLAMO.id and not ti.has_agreed(state_dir):
        print(ti.PLAMO_TERMS)
        if not _console_yes("Do you agree to the PLaMo Community License? [y/N]"):
            print(off)
            return False
        ti.record_agreement(state_dir, "console")
    shown = [-1]

    def progress(data: dict[str, Any]) -> None:
        done, total = float(data.get("done") or 0), float(data.get("total") or 0)
        if total and int(20 * done / total) != shown[0]:
            shown[0] = int(20 * done / total)
            print(f"  {data['phase']}: {int(100 * done / total):3d} %", flush=True)
        elif data.get("phase") == "check":
            print(f"  {data['phase']} ...", flush=True)

    installer = ti.Installer(language, settings.models_dir, state_dir, on_progress=progress, where="console",
                             settings=settings)
    print(f"Installing {name} (Ctrl+C stops; nothing is left half done) ...", flush=True)
    try:
        outcome = installer.run()
    except KeyboardInterrupt:
        installer.cancel()
        outcome = ti.Outcome("cancelled")
    if outcome.state != "done":
        print({"cancelled": "Stopped. Nothing was left on the disk.",
               "no_room": f"There is too little disk space for {name}. Nothing was downloaded.",
               "refused": f"{name} could not be installed: the publisher's server refused the download or no longer "
                          "has this file. Trying again will not help: update TASlation (a newer version names the "
                          "current file), or look at the project's issues page. Nothing was left on the disk."}.get(
            outcome.state, f"{name} could not be installed ({outcome.detail}). Check the network and the disk space, and "
                           "try again. Nothing was left on the disk."))
        print(missing if outcome.state == "refused" else off)  # (running it again would not help then)
        return False
    print(f"{name} is installed.")
    if switch.unneeded is not None:
        if ti.remove_model(switch.unneeded, settings.models_dir):
            print(f"{ti.shown_name(switch.unneeded)} was removed, freeing about {ti.size_text(switch.freed_gb)} GB.")
        else:
            print(f"{ti.shown_name(switch.unneeded)} could not be removed now: a translation program still uses its "
                  f"file. To free about {ti.size_text(switch.freed_gb)} GB, delete the folder "
                  f"{ti.model_dir(switch.unneeded, settings.models_dir)} once no TASlation runs.")
    return True


def _note(message: Any) -> None:
    print(f"note: {message}", file=sys.stderr, flush=True)


def build_ocr(settings: Settings):
    """The OCR engine, where ``ocr_runs_on`` and the room on the GPU put it (`ocr.place.plan_for`: a command asks
    nothing - what does not fit goes to the processor); a model that is not installed ends the command with what to
    do."""
    from .ocr import ModelNotInstalled, Readers
    from .ocr.readers import place_with

    try:
        return place_with(Readers(settings.models_dir, settings.ocr_threads), settings)
    except ModelNotInstalled as e:
        raise SystemExit(f"error: {e}") from e


def warm_translator(settings: Settings, translator: Any) -> bool:
    """The translator's engine started for its model now (`ChatTranslator.warm_up`), when the model's file is
    installed: before the OCR model, for a reader whose ``translator_keep_alive`` keeps it for good (anyone else's is
    started by the first request that needs it). How long it took is said on stderr; nothing when the model or the
    engine is missing (the command says so itself when it needs them); meanwhile the OCR's libraries are imported.
    Whether the model was started."""
    import threading

    from .ocr.charspot import import_libraries
    from .translate import TranslationError
    from .translate.chat import loaded_message, never_unloads

    if not never_unloads(settings.translator_keep_alive):
        return False
    model = getattr(translator, "model", "")
    has_model = getattr(translator, "has_model", None)
    if not model or not callable(has_model) or not has_model(model):
        return False
    importing = threading.Thread(target=import_libraries, name="taslation-import", daemon=True)
    importing.start()
    try:
        seconds = translator.warm_up(model)
    except TranslationError:
        return False
    finally:
        importing.join()
    _note(loaded_message(model, seconds))
    return True


def attach_notes(translator: Any) -> None:
    """*translator* says on stderr what a start of its engine says (`ChatTranslator.ensure_loaded`: a GPU the engine
    could not use, ``ollama.gpu_unusable``) and what a request without an answer does; a server found gone is started
    again, and one that gives no answer restarted, by the engine itself (`Engine.revive`, `Engine.restart`). A server
    started so is TASlation's (recorded in the state folder) and stops when the command ends (`main`:
    `llama_server.finish_all`), unless another TASlation still uses it."""
    translator.on_status = _note


def in_package() -> bool:
    """Whether this program runs from an installed package (TRIAL, `packaged.packaged`): it has no install.cmd, so
    doctor's lines, the "could not start" box and --language's offer name what it has instead (`PACKAGE_REPAIR`, its
    setup window, File > Download model)."""
    from .packaged import packaged

    return packaged()


# an installed package's remedy for a part of the program that is missing or broken: Windows' repair of the package
PACKAGE_REPAIR = "repair or reinstall TASlation in Settings > Apps"
# ... and for the models: its setup window, at the window's next start
PACKAGE_SETUP = "start TASlation's window again: it offers to download what is missing"


def installer(system: str | None = None) -> str:
    """The installer a person runs again where something of the installation lacks, on *system* (`osys.family`'s; the
    one that runs when None): install.cmd on Windows, install.sh in TASlation's folder on Linux and macOS (from a
    terminal; EXPERIMENTAL there) - doctor's lines name it (`engine_missing`, `model_missing_how`, `cmd_doctor`), the
    same words on Windows as before the port."""
    from . import osys

    return "install.cmd" if (system or osys.family()) == osys.WINDOWS else "install.sh"


# doctor's lines on the translation engine (`doctor_engine`); install.ps1's final check and the installation's check on
# GitHub's runners read the first. The missing program and model are said with the system's program name and
# installer (`engine_missing`, `model_missing_how`): on Windows "llama-server.exe" and "install.cmd", install.ps1's
# final check looking for MISSING and NOT INSTALLED in them.
DOCTOR_STARTED = "  (it was not running: it was started for this check, and is stopped again when the check ends)"
ENGINE_MISSING = "Translation program: MISSING ({exe} under {folder}) -> run {installer} again"
MODEL_LINE = "  translation model {model!r} {which}: {state}"
MODEL_MISSING_HOW = "NOT INSTALLED -> run {installer} again"
# ... in an installed package (`in_package`)
ENGINE_MISSING_PACKAGED = "Translation program: MISSING ({exe} under {folder}) -> " + PACKAGE_REPAIR
MODEL_MISSING_PACKAGED = "NOT INSTALLED -> File > Download model in TASlation's window installs it"


def engine_missing(folder: Any, system: str | None = None) -> str:
    """Doctor's line for a translation program not found in *folder*, on *system* (`installer`'s)."""
    from . import llama_server

    if in_package():
        return ENGINE_MISSING_PACKAGED.format(exe=llama_server.exe_name(system), folder=folder)
    return ENGINE_MISSING.format(exe=llama_server.exe_name(system), folder=folder, installer=installer(system))


def model_missing_how(system: str | None = None) -> str:
    """What doctor's line on the translation model says where it is not installed, on *system* (`installer`'s)."""
    if in_package():
        return MODEL_MISSING_PACKAGED
    return MODEL_MISSING_HOW.format(installer=installer(system))


# The DLLs of Microsoft's C++ runtime, the "Microsoft Visual C++ v14 Redistributable (x64)", that PyTorch's DLLs and
# the translation program's load from Windows' System32 (install.ps1's $VcRuntimeDlls: install.cmd offers to install it
# where one is missing or older than they need, and its final check names that), and Microsoft's address of its
# installer. Doctor says it on Windows where one is missing (`vc_runtime_line`); install.ps1 reads MISSING in it.
VC_RUNTIME_DLLS = ("msvcp140.dll", "msvcp140_atomic_wait.dll", "vcruntime140.dll", "vcruntime140_1.dll",
                   "vcruntime140_threads.dll")
VC_RUNTIME_URL = "https://aka.ms/vc14/vc_redist.x64.exe"
VC_RUNTIME_MISSING = ("Microsoft Visual C++ v14 Redistributable (x64): MISSING ({dlls} not in {folder}) -> run "
                      "install.cmd again to install it, or install it from {url}")


def vc_runtime_line(system: Path | None = None) -> str | None:
    """Doctor's line on Windows when a DLL of the C++ runtime (`VC_RUNTIME_DLLS`) is not in *system* (Windows'
    System32 when None), else None: on other systems, and where all are there (their versions are install.ps1's
    look)."""
    from . import osys

    if not osys.is_windows() or in_package():  # (a package names Microsoft's C++ runtime framework package instead:
        return None                             # Windows installs it with the package, not into System32)
    if system is None:
        system = Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32"
    missing = [name for name in VC_RUNTIME_DLLS if not (system / name).is_file()]
    if not missing:
        return None
    return VC_RUNTIME_MISSING.format(dlls=", ".join(missing), folder=system, url=VC_RUNTIME_URL)
# after "the GPU could not be used: <reason>" where the reason is the graphics driver's matter
# (`llama_server.driver_fault_kind`): the advice the window's dialog gives (`ui.dialogs.gpu_driver`) - the CUDA
# build's (an NVIDIA card), the Vulkan build's (a card of any maker)
DOCTOR_DRIVER = ("  -> update the NVIDIA graphics driver (with the NVIDIA app or from NVIDIA's driver download page), "
                 "then start TASlation again")
DOCTOR_DRIVER_ANY = ("  -> update the graphics driver of your graphics card (from the card's maker), then start "
                     "TASlation again")


# which GPU backend file the engine holds (`backend_lines`, after the program's line: ggml-cuda.dll of the CUDA build,
# ggml-vulkan.dll of the Vulkan build): llama.cpp's own, or TASlation's build of it (`llama_server.backend_build`; the
# words for each build by its name)
DOCTOR_BACKEND_RELEASE = "  {dll}: llama.cpp's official build (release {tag})"
DOCTOR_BACKEND_BUILD = ("  {dll}: TASlation's build for {gpus} (llama.cpp {tag} with TASlation's {patch}); every "
                        "other file is llama.cpp's official release")
DOCTOR_BACKEND_CHANGED = ("  {dll}: not the file the installer put there (not TASlation's build {name}) -> run "
                          "{installer} again")
DOCTOR_BACKEND_CHANGED_PACKAGED = ("  {dll}: not the file the package put there (not TASlation's build {name}) -> "
                                   "{remedy}")
DOCTOR_BACKEND_GPU = ("  -> {gpu} is not one of the GPUs this build is for: run {installer} again to put llama.cpp's "
                      "official {dll} back")
BUILD_GPUS = {"tu11x": "Turing GPUs without tensor cores (GeForce GTX 16xx, MX450, MX550, T400, T600, T1000)",
              "vulkan": "every GPU (its changes run on NVIDIA GPUs without matrix cores alone, such as the GeForce GTX "
                        "16 series; every other GPU runs llama.cpp's code)"}
BUILD_PATCHES = {"tu11x": "tu11x.patch", "vulkan": "vulkan-small-n.patch"}  # (the patch of each build, by its name)


def backend_lines(exe: Path, app_dir: Path, gpu: str | None = None) -> list[str]:
    """Doctor's lines on the GPU backend file of the program *exe* (`llama_server.backend_build`: the CUDA build's
    ggml-cuda.dll, the Vulkan build's ggml-vulkan.dll): none for the CPU build, or an engine without the installer's
    stamp; with TASlation's build, a line more where the first GPU
    (*gpu*, NVML's name, `devices.gpu_name` when None) is not one of the GPUs the pin names for it, by its name
    (`llama_server.build_name_fits`; the compute capability is install.ps1's look, through nvidia-smi)."""
    from . import devices, llama_server

    which, value = llama_server.backend_build(exe, app_dir)
    backend = llama_server.stamped_backend(exe, llama_server.installed_release(exe, app_dir)[1])
    dll = backend.name if backend is not None else llama_server.BACKEND_DLL
    if which == "release":
        return [DOCTOR_BACKEND_RELEASE.format(dll=dll, tag=value)]
    if which == "changed":
        if in_package():  # (no install.cmd: Windows' repair of the package puts its own file back)
            return [DOCTOR_BACKEND_CHANGED_PACKAGED.format(dll=dll, name=value, remedy=PACKAGE_REPAIR)]
        return [DOCTOR_BACKEND_CHANGED.format(dll=dll, name=value, installer=installer())]
    if not which:
        return []
    lines = [DOCTOR_BACKEND_BUILD.format(dll=dll, gpus=BUILD_GPUS.get(which, "some GPUs"), tag=value,
                                         patch=BUILD_PATCHES.get(which, f"{which}.patch"))]
    entry = llama_server.pinned_builds(app_dir).get(which)
    name = devices.gpu_name() if gpu is None else gpu
    if entry and name and not llama_server.build_name_fits(entry, name) and not in_package():
        lines.append(DOCTOR_BACKEND_GPU.format(gpu=name, installer=installer(), dll=dll))
    return lines


def doctor_engine(settings: Settings) -> bool:
    """Doctor's look at the translation engine: its program (`llama_server.find_engine`: ``<program folder>\\engine``
    or ``engine_path``), the translation model the target language needs and the ones installed (their files), and -
    both there - the engine started for the model as a command that translates would (`ChatTranslator.ensure_loaded`),
    so that the check says whether translating works on this computer and where (the GPU, or the processor: the GPU
    asked not for, missing, or the engine unable to use it, `llama_server.gpu_unusable`, with `DOCTOR_DRIVER` - the
    Vulkan build's `DOCTOR_DRIVER_ANY` - after the reason where that is the graphics driver's matter). A server started
    for the check is stopped again when doctor ends (`main`: `llama_server.finish_all`); one another TASlation runs for
    the same model is joined and left to it. Whether translating would work."""
    from . import llama_server
    from .config import REPO_DIR
    from .messages import Cancelled
    from .translate import TranslationError
    from .translate.models import choose, installed_ids, is_auto, wanted_name

    explicit = getattr(settings, "engine_path", "") or None
    exe = llama_server.find_engine(REPO_DIR, explicit)
    if exe is None:  # (where it was looked for: the setting's path, else the program folder's engine folder)
        print(engine_missing(explicit or Path(REPO_DIR) / llama_server.ENGINE_FOLDER))
    else:
        print(f"Translation program: {exe}")
        for line in backend_lines(exe, Path(REPO_DIR)):
            print(line)
    installed = installed_ids(settings.models_dir)
    wanted = wanted_name(settings.translator_model, settings.target_language)
    which = (f"for {settings.target_language} (translator_model \"auto\")" if is_auto(settings.translator_model)
             else "configured")
    have = wanted in installed
    print(MODEL_LINE.format(model=wanted, which=which, state="installed" if have else model_missing_how()))
    chosen = choose(settings.translator_model, settings.target_language, installed)
    if not have and chosen.name != wanted and chosen.name in installed:
        print(f"  translating with {chosen.name!r} for now")
    if installed:
        print("  installed: " + ", ".join(installed))
    if exe is None or chosen.name not in installed:
        return False
    translator = build_translator(settings, "ollama", chosen.name)
    attach_notes(translator)
    joined = translator.has_loaded(chosen.name)
    began = time.monotonic()
    try:
        translator.ensure_loaded(quiet=True)
    except (TranslationError, Cancelled) as e:
        print(f"  it did not start: {getattr(e, 'message', None) or e}")
        return False
    where = "the GPU" if translator.gpu_share(chosen.name) == 1.0 else "the processor"
    if joined:
        print(f"  answers: {chosen.name!r} on {where} (started by another TASlation)")
    else:
        print(f"  answers: {chosen.name!r} on {where}, started in {time.monotonic() - began:.1f} s")
        print(DOCTOR_STARTED)
    reason = llama_server.gpu_unusable()
    if reason:
        print(f"  the GPU could not be used: {reason}")
        kind = llama_server.driver_fault_kind(reason)  # (the graphics driver's matter: the window's dialog says it too)
        if kind:
            print(DOCTOR_DRIVER_ANY if kind == llama_server.KIND_VULKAN else DOCTOR_DRIVER)
    return have


def build_pipeline(settings: Settings, translator_kind: str = "ollama", book: str | None = None, with_ocr: bool = True,
                   series: str | None = None, warm_first: bool = False):
    """The pipeline a command runs: the translator (the model's, chosen from the models installed: `translation_model`;
    its engine starts with its first request), the OCR engine (*with_ocr*), the book's stores. *warm_first*: a model
    the settings keep for good is started before the OCR model (`warm_translator`; the model's translator only)."""
    from .cache import CacheStore
    from .notes import sheet_key
    from .pipeline import Pipeline

    name = None
    if translator_kind == "ollama":
        chosen = translation_model(settings)
        name = chosen.name
        if chosen.problem is not None:
            _note(chosen.problem)
    translator = build_translator(settings, translator_kind, name)
    if translator_kind == "ollama":
        attach_notes(translator)
    if warm_first and with_ocr and translator_kind == "ollama":
        warm_translator(settings, translator)
    ocr = build_ocr(settings) if with_ocr else None
    cache = None
    store = CacheStore(settings.cache_dir)
    if book and settings.cache_enabled:
        if translator_kind == "ollama":
            cache = store.open(book, translator.model, settings.target_language)
        else:
            # The echo/none translators produce no translations, so there is nothing worth
            # caching - and the cache must never receive the original text.
            print(f"note: translation cache not used with the {translator_kind!r} translator", file=sys.stderr)
    pipeline = Pipeline(settings, ocr=ocr, translator=translator, cache=cache)
    if book:
        from .annotations import AnnotationStore, GlossaryStore

        annotations = AnnotationStore(settings.annotations_dir).open(book)
        if len(annotations):
            pipeline.set_annotations(annotations)
            print(f"note: using {annotations.box_count} reader-made text rectangle(s) on {len(annotations)} page(s)",
                  file=sys.stderr)
        else:
            pipeline.set_annotations(annotations)
        sheets = GlossaryStore(settings.glossary_dir)
        glossary = sheets.open(series or sheet_key(sheets, book), settings.target_language)
        if cache is not None:  # the short lines the other volumes of its series (*series*: that sheet's) reuse
            from .linememo import series_lines

            pipeline.series_lines = series_lines(store, cache, series or None, sheets=sheets)
        pipeline.glossary = glossary
        pipeline.glossary_text = glossary.format()
        if len(glossary):
            print(f"note: using the reader's glossary ({len(glossary)} term(s))", file=sys.stderr)
        font_name, font_file = pipeline.font_status()
        if font_name:
            print(font_message(font_name, font_file), file=sys.stderr)
    return pipeline


def _print_result(result, as_json: bool) -> None:
    if as_json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=1))
        return
    print(f"page units: {len(result.fingerprints)}  cache hits: {result.cache_hits}  misses: {result.cache_misses}")
    for r in result.regions:
        src = r.source_text or "-"
        dst = r.translated_text or "-"
        tag = " (cache)" if r.from_cache else ""
        print(f"[{r.order:2d}] {r.status:13s} {src}  =>  {dst}{tag}")
    if result.error:
        print(f"error: {result.error}")
    print("timings: " + ", ".join(f"{k} {v:.2f}s" for k, v in result.timings.items()))


def _say_unsaved(pipeline: Any) -> None:
    """A save of the book's translations that failed (`Pipeline.save_error`: a full disk, a held file, or files that
    cannot be protected here - never written unprotected instead), said on stderr; the command's result stands."""
    error = getattr(pipeline, "save_error", "")
    if error:
        print(f"warning: the book's translations were not saved ({error})", file=sys.stderr)


def _ui_language(settings: Settings) -> str:
    """The window's language: --ui-language or the config, else the one chosen on the first start, else English."""
    from .i18n import load_ui_language

    return settings.ui_language or load_ui_language(Path(settings.state_dir)) or "en"


def _notice_country(settings: Settings, code: str | None = None) -> str:
    """The country whose part of the notice is printed: *code* (`notice --country`), else the one chosen in the
    window, else the region setting's, else "other" (a code not in the list gets the "other" part too)."""
    if code:
        code = code.strip().upper()
        return code if code in jurisdictions.JURISDICTIONS else jurisdictions.OTHER
    return notice.country(Path(settings.state_dir)) or notice.default_country() or jurisdictions.OTHER


def _notice_once(settings: Settings) -> None:
    """The legal notice on stderr, the first time a command reads a book or an image (`taslation notice` shows it)."""
    notice.print_once(Path(settings.state_dir), _ui_language(settings), _notice_country(settings))


def _book_name(given: str | None, title: str, settings: Settings | None = None) -> str:
    """The book a command reads the window titled *title* for: *given* (``--book``), else the name its title gives
    (`viewerparts.book_for_title`: the viewer's parts learned on this computer left out, a book kept under a fuller or
    an older name found again in the cache folder of *settings*). SystemExit when that names no book
    (`bookid.generic_book_name`: a browser-based viewer's tab can be titled with the viewer's name whatever book it
    shows) - nothing is ever kept under such a name - and so when ``--book`` itself gives one; and when the title
    may be the viewer's own name (`viewerparts.unconfirmed`, which the window asks about)."""
    from . import viewerparts
    from .bookid import generic_book_name
    from .cache import CacheStore

    if given is not None and given.strip():
        if generic_book_name(given):
            raise SystemExit(f"error: --book {given!r} names no book; pass the book's own name")
        return given
    store = CacheStore(settings.cache_dir) if settings is not None else None
    book = viewerparts.book_for_title(title, store)
    if generic_book_name(book):
        raise SystemExit(f"error: the window is titled {title!r}, which names no book; pass --book NAME")
    if viewerparts.unconfirmed(title, book):
        raise SystemExit(f"error: the window is titled {title!r}, which may be the viewer's name rather than the "
                         "book's; pass --book NAME")
    return book



def _pick_window(query: str):
    """The viewer window *query* names (`capture.match_windows`: its exact title, its tab's title in a browser, the
    start of that, ...). When several match, none is guessed: they are listed and the command ends (exit code 2)
    asking for a fuller title - a chat page whose title begins with the viewer's name must not be driven for the
    reader's tab. When none matches, the windows that can be captured are listed (exit code 2)."""
    from .capture import list_windows, match_windows

    wins = list_windows()
    found = match_windows(query, wins)
    if len(found) == 1:
        return found[0]
    if found:
        print(f"several windows match {query!r}:")
        for w in found:
            print("  " + w.label())
        print("pass a fuller title with --window: the window's whole title, or a browser tab's whole title")
        raise SystemExit(2)
    print(f"no window title contains {query!r}. Capturable windows:")
    for w in wins:
        print("  " + w.label())
    raise SystemExit(2)



# --- commands ------------------------------------------------------------------

def windows_list_missing() -> list[str]:
    """What keeps `taslation windows` from listing the windows here, as the lines that say so (none: it lists them):
    the window's part's own preflights (`window_part_preflight`'s lines), but for what a list does not need. Linux and
    the BSDs without a desktop session (`WINDOW_PART_NEEDS_SESSION`) or with a Wayland one that lacks what the
    window's part needs there (`wayland_window_part_missing`). macOS: the desktop of a person logged in at the Mac
    (`WINDOW_PART_NEEDS_AQUA`) and the Screen Recording permission (`WINDOW_PART_NEEDS_SCREEN_RECORDING`: without it
    the window server gives no other program's window a title, and the list would hold nothing but this process's
    windows, which it has none of) - the Accessibility permission is the turn keys' and the foreground's, which a list
    does not ask: its line is left out. Any other system: `WINDOW_PART_ELSEWHERE`. Windows: none. Only looked at, as
    the preflights are: nothing of the window's part is imported before the session is known, no dialog of the
    system's comes up."""
    return [line for line in window_part_preflight()[1] if line != WINDOW_PART_NEEDS_ACCESSIBILITY]


def cmd_windows(_args: argparse.Namespace, settings: Settings) -> int:
    """The windows TASlation can read here, each with its number and its label (`capture.list_windows`, through the
    seam: Windows', X11's or macOS's own - the windows the viewer chooser offers). Where the list cannot be had
    (`windows_list_missing`), the lines that say why, in the window's language, and exit code 1; an error of the
    system's in one line, and exit code 1 too. With --forget-share (a Wayland session: `capture.forget_share`), the
    kept permission to share the same window again without the desktop's dialog dropped instead, said in one line;
    elsewhere none is kept, and nothing of the window's part is imported for it."""
    if getattr(_args, "forget_share", False):
        from . import osys

        dropped = False
        if osys.x11_system() and osys.display_session() == osys.WAYLAND:
            from .capture import forget_share

            dropped = forget_share()
        print("the permission to share a window again without the desktop's dialog: "
              + ("forgotten (the next share asks in the dialog)" if dropped else "none was kept"))
        return 0
    missing = windows_list_missing()
    if missing:
        from .i18n import set_language

        set_language(_ui_language(settings))
        _complain(window_part_text(missing))
        return 1
    from .capture import CaptureError, list_windows

    try:
        found = list_windows()
    except (CaptureError, OSError) as e:  # (an X server that does not answer, a window server that cannot be asked)
        _complain(f"error: the windows could not be listed: {e}")
        return 1
    for w in found:
        print(f"{w.hwnd:>10d}  {w.label()}")
    return 0


def _config_line(path: Path | None) -> str:
    """The taslation.toml the settings were read from (`Settings.config_file`), or what says there is none."""
    try:
        found = Settings.config_file(path)
    except ConfigError as e:
        return str(e)
    return str(found) if found is not None else "none (the defaults)"


def font_line(name: str, settings: Settings) -> str:
    """The font a series sheet suggests and what it is on this computer."""
    from .render import resolve_font

    spec = resolve_font(name, settings.fonts_dir)
    return f"Lettering font: {name} ({'installed here: ' + str(spec.path) if spec else 'NOT installed on this computer; the automatic font is used'})"


def font_message(name: str, file: str | None) -> str:
    """One line on the lettering font the series sheet suggests: where it is on this computer, or a warning."""
    if file:
        return f"note: lettering font {name!r} from the series dictionary: {file}"
    return (f"warning: the series dictionary suggests the lettering font {name!r}, which is not installed on this "
            f"computer; the automatic font is used instead (install it, or set font_path)")


def _readers_through_ggml(settings: Settings) -> dict[str, Any]:
    """(doctor) The readers loaded and put on the GPU through ggml's Vulkan backend where there is one for them
    (`ocr.place.vulkan`), and the page's models checked there (`ocr.ggml.pages`): only the checks on this computer say
    whether a model runs there. Nothing elsewhere."""
    from .ocr import place

    if place.vulkan(settings) is None:
        return {}
    try:
        from .ocr import Readers
        from .ocr.ggml import pages

        readers = Readers(settings.models_dir, settings.ocr_threads, settings)
        pages.Behind(settings, lambda: "", lambda: False, lambda: None).run(ready=False)
        return {"ocr": readers}
    except Exception as e:  # noqa: BLE001 - the models are not there: doctor said so
        print(f"The OCR readers' check on the GPU: not made ({type(e).__name__})")
        return {}


def cmd_doctor(args: argparse.Namespace, settings: Settings) -> int:
    import importlib

    from . import osys
    from .health import page_models_missing
    from .config import OCR_CPT, reading_models
    from .ocr.charspot import check_model_dir
    from .ocr.readers import missing_readers
    from .render import find_font

    ok = True
    windows = osys.is_windows()
    # (the window's part: Windows, an X11 session on Linux and the BSDs, a Wayland one and macOS where their
    # preflights pass - `window_part_preflight`, whose lines are said on macOS and in a Wayland session alone;
    # elsewhere `taslation.capture` is not imported, and on macOS only in a desktop session, for the permissions'
    # look)
    session, lacks = window_part_preflight()
    window_part = not lacks
    wayland = osys.x11_system() and session == osys.WAYLAND
    mac_missing = lacks if osys.family() == osys.MACOS or wayland else []
    print(f"taslation {__version__}  python {sys.version.split()[0]}  {sys.platform}")
    if osys.intel_mac():  # (no translation program is built for it: install.sh and update.sh stop there too)
        print(f"This computer: NOT SUPPORTED - {osys.INTEL_MAC_UNSUPPORTED}")
        ok = False
    print(netguard.describe())
    print(f"Config file: {_config_line(getattr(args, 'config', None))}")
    if window_part:
        try:
            from .capture import capture_route

            print(f"Capture: {capture_route()}")
        except Exception as e:  # noqa: BLE001 - (an X server that does not answer) said, never fatal
            print(f"Capture: error {type(e).__name__}: {e}")
    elif mac_missing:
        for line in mac_missing:
            said = line.format(**_gstreamer_fields) if line == WINDOW_PART_NEEDS_GSTREAMER else line
            print(f"Capture: none here yet - {said}")
    else:
        print("Capture: none here (the window's part of TASlation needs Windows, an X11 or Wayland session on Linux, "
              "or macOS with its permissions; `taslation translate IMAGE` works here)")
    if wayland:  # (the session's facts worth a bug report: `capture.wayland_report`)
        try:
            from .capture import wayland_report

            for line in wayland_report():
                print(f"Wayland: {line}")
        except Exception as e:  # noqa: BLE001 - said, never fatal
            print(f"Wayland: error {type(e).__name__}: {e}")
    if not windows:
        from . import protect

        why = protect.missing()
        if why:
            ok = False
            # (never in plain text instead - `protect`'s docstring: what is translated stays in memory alone)
            if "Keychain" in why:  # (macOS)
                needs = " until the Keychain answers: this user's login keychain unlocked"
            elif "secret store" in why:
                needs = (" until a secret store answers: a desktop keyring (GNOME Keyring, KWallet, KeePassXC) running "
                         "and unlocked")
            else:
                needs = ""
            print(f"Saved files: CANNOT BE PROTECTED here ({why}); nothing with text of a book is saved{needs}")
        else:
            from .osys import keystore

            print(f"Saved files: sealed with a key kept by {keystore.store_name()}")
    runtime = vc_runtime_line()  # (Windows alone, and only where a DLL is missing: what torch's line then fails for)
    if runtime:
        ok = False
        print(runtime)
    for mod in ("torch", "safetensors", "cv2", "numpy", "PIL"):
        try:
            m = importlib.import_module(mod)
            print(f"  {mod:13s} {getattr(m, '__version__', '?')}")
        except Exception as e:  # pragma: no cover
            print(f"  {mod:13s} MISSING ({e})")
            ok = False
    if osys.family() == osys.MACOS:  # (the one judgement's figure there: `applegpu`; where each stage runs: below)
        from . import applegpu

        gpu = applegpu.facts()
        print(f"Apple silicon's GPU (experimental): {gpu.name}, {gpu.capacity_mib} MiB counted for it (the smaller of "
              f"Metal's working set, {gpu.working_set_mib} MiB, and two thirds of the memory, {gpu.memory_mib} MiB)"
              if gpu is not None else "Apple silicon's GPU: none here (an Intel Mac, or no Metal GPU that shares the "
              "computer's memory): nothing is judged or placed on it")
        if gpu is not None:  # (LaMa and the layout model there: this Mac's own check of each, `mpscheck`)
            from . import mpscheck

            for line in mpscheck.describe():
                print(f"  {line}")
    again = installer()  # (install.cmd on Windows, install.sh on Linux and macOS)
    package = in_package()  # (an installed package has none: its setup window downloads the models)
    missing = check_model_dir(settings.ocr_model_dir)
    if missing:
        ok = False
        print(f"OCR model: NOT INSTALLED in {settings.ocr_model_dir} (missing {', '.join(missing)})")
        print(f"  -> {PACKAGE_SETUP}" if package else f"  -> run {again} again to install it")
    else:
        print(f"OCR model: ready in {settings.ocr_model_dir} (non-commercial use only: CC BY-NC-SA 4.0)")
        fewer = missing_readers(settings.models_dir)
        if fewer:
            print(f"  reading with this model alone: {', '.join(fewer)} not installed -> "
                  + (PACKAGE_SETUP if package else f"run {again} again to read better"))
        else:
            second = reading_models(settings.models_dir)
            print(f"  and {', '.join(m.dirname for m in second)} (the same licence)")
            if second[1] is not OCR_CPT:  # (an earlier version's third reader, until the new one is there)
                print(f"  {OCR_CPT.dirname}, the third reader of this version, is not installed: {second[1].dirname}, "
                      "the one before it, reads in its place -> "
                      + (PACKAGE_SETUP if package else f"run {again} again to read better"))
    if page_models_missing(settings) and package:  # (not offered in a package: it has torch's CPU build only)
        print(f"Layout and inpainting models: not in {settings.models_dir} (an installed package does not download "
              "them); pages are read and erased the classical way")
    elif page_models_missing(settings):
        print(f"Layout and inpainting models: not all in {settings.models_dir} -> run {again} again; "
              "until then pages are read and erased the classical way")
    else:
        print(f"Layout and inpainting models: ready in {settings.models_dir} (or not used here: switched off in the "
              "settings, or art_erase \"auto\" on a computer without a CUDA GPU)")
    font = find_font(settings.font_path, settings.fonts_dir)
    redo = PACKAGE_SETUP if package else f"run {again} again"
    print(f"Font: {font if font else f'Pillow default ({redo}, or set font_path)'}")
    try:
        ok = doctor_engine(settings) and ok
    except Exception as e:
        ok = False
        print(f"Translation program: error {e}")
    from .cache import CacheStore

    books = CacheStore(settings.cache_dir).list()
    print(f"Translation cache: {settings.cache_dir} ({len(books)} book(s); text only, no images)")
    print(f"Target language: {settings.target_language}")
    if window_part:
        try:
            from .capture import WINDOW_PART, list_windows

            print(f"Capture: {len(list_windows())} window(s) visible" if WINDOW_PART
                  else "Capture: not available on this OS")
        except Exception as e:  # pragma: no cover
            print(f"Capture: error {e}")
    try:
        from . import devices

        print("Where each stage runs:")
        for line in devices.lines(settings, **_readers_through_ggml(settings)):
            print(line)
    except Exception as e:  # pragma: no cover - said, never fatal
        print(f"Where each stage runs: could not look ({type(e).__name__})")
    from .llama_server import finish_all

    for line in finish_all():  # (the engine started for the check, stopped before the last line)
        print(line)
    print("Result:", "ready" if ok else "something is missing (see above)")
    return 0 if ok else 1


def cmd_notice(args: argparse.Namespace, settings: Settings) -> int:
    """The legal notice the window shows at the start; --reset makes it show (and print) again."""
    if args.reset:
        print("The notice will show again on the next start." if notice.reset(Path(settings.state_dir))
              else "Nothing to reset.")
        return 0
    print(notice.console_text(_ui_language(settings), _notice_country(settings, args.country)))
    return 0


def cmd_translate(args: argparse.Namespace, settings: Settings) -> int:
    from PIL import Image

    _notice_once(settings)
    if not args.image.is_file():
        raise SystemExit(f"error: {args.image} not found")
    book = _given_book(args, settings)
    pipeline = build_pipeline(settings, args.translator, book)
    image = Image.open(args.image)
    result = pipeline.process(image, use_cache=bool(book), translate=not args.no_translate, progress=_progress)
    pipeline.release_translator()
    _print_result(result, args.json)
    _say_unsaved(pipeline)
    if args.show:
        from .ui.preview import show_preview

        show_preview(result.image, f"TASlation - {args.image.name}")
    return 0 if not result.error else 1


def cmd_read(args: argparse.Namespace, settings: Settings) -> int:
    """One page of the viewer's window read as the window is (never enlarged, no key), translated and shown."""
    if _no_window_part(settings):
        return 1
    from .capture import capture_window, enable_dpi_awareness

    _notice_once(settings)
    enable_dpi_awareness()
    win = _pick_window(args.window)
    book = _book_name(_given_book(args, settings), win.title, settings)
    print(f"capturing {win.label()}  (cache: {book})")
    image = capture_window(win.hwnd)
    pipeline = build_pipeline(settings, args.translator, book)
    result = pipeline.process(image, progress=_progress)
    pipeline.release_translator()
    _print_result(result, args.json)
    _say_unsaved(pipeline)
    from .ui.preview import show_preview

    show_preview(result.image, f"TASlation - {win.title}")
    return 0



def cmd_annotations(args: argparse.Namespace, settings: Settings) -> int:
    """The books that have local annotation files (`AnnotationStore.list`): counts and the file, never page text."""
    from .annotations import AnnotationStore

    store = AnnotationStore(settings.annotations_dir)
    books = store.list()
    if getattr(args, "json", False):
        print(json.dumps(books, ensure_ascii=False, indent=2))
        return 0
    if not books:
        print(f"no annotations in {store.annotations_dir}")
    for b in books:
        print(f"{b['book']!r}: {b['pages']} page(s) with rectangles or facts; rectangles {b['add']} add, "
              f"{b['ignore']} ignore; {b['region_notes']} note(s), {b['skipped']} skipped page(s), "
              f"{b['orders']} reading order(s); updated {b['updated']}")
        print(f"    {b['file']}")
    _say_not_here(settings)
    return 0


def cmd_glossary(args: argparse.Namespace, settings: Settings) -> int:
    from .annotations import GlossaryStore

    store = GlossaryStore(settings.glossary_dir)
    if args.action == "path":
        print(store.glossary_dir)
        return 0
    if args.action == "list":
        entries = store.list()
        if not entries:
            print(f"no glossaries in {store.glossary_dir}")
        for e in entries:
            print(f"{e['series']!r} [{e['language']}]: {e['entries']} term(s)\n    {e['file']}")
        _say_not_here(settings)
        return 0
    if not args.series:
        raise SystemExit(f"error: glossary {args.action} needs a series name")
    glossary = store.open(args.series, settings.target_language)
    if args.action == "show":
        print(glossary.format(limit_chars=100000) or "(empty glossary)")
        if glossary.style.font:
            print(font_line(glossary.style.font, settings))
        return 0
    if args.action == "lettering":
        from .annotations import LETTERING_KINDS

        kind = (args.term or "").strip()
        if kind not in LETTERING_KINDS:
            raise SystemExit(f"error: glossary lettering needs a kind: {', '.join(LETTERING_KINDS)}")
        if args.reset:
            glossary.style.lettering.pop(kind, None)
            glossary.save()
        elif args.family is not None or args.italic is not None or args.bold is not None:
            ls = glossary.style.lettering_for(kind)
            if args.family is not None:
                ls.font = args.family.strip()[:60]
            if args.italic is not None:
                ls.italic = args.italic
            if args.bold is not None:
                ls.bold = args.bold
            glossary.style.lettering[kind] = ls
            glossary.save()
        ls = glossary.style.lettering_for(kind)
        words = [w for w, on in (("italic", ls.italic), ("bold", ls.bold)) if on] or ["plain"]
        print(f"{kind}: {' '.join(words)}" + (f", font {ls.font}" if ls.font else "")
              + ("" if kind in glossary.style.lettering else " (the built-in style)"))
        if ls.font:
            print(font_line(ls.font, settings))
        return 0
    if args.action == "font":
        if args.clear:
            glossary.style.font = ""
            glossary.save()
        elif args.term and args.term.strip():
            glossary.style.font = args.term.strip()[:60]
            glossary.save()
        if not glossary.style.font:
            print('no suggested font; the automatic font is used (suggest one: taslation glossary font SERIES "Comic Neue")')
        else:
            print(font_line(glossary.style.font, settings))
        return 0
    if args.action == "apply":
        from . import protect
        from .bookid import same_book_name
        from .cache import CacheStore
        from .notes import series_key

        if args.volume is not None:  # the series' volume: the book its two fields name
            if args.book:
                raise SystemExit("error: apply takes --book or --volume, not both")
            from .bookname import volume_of

            if not volume_of(args.volume):
                raise SystemExit(f"error: --volume {args.volume!r} is no volume: give its number (3, ３, 三, 第3巻), or "
                                 "上, 中, 下, 前編, 後編")
            args.book = _given_book(argparse.Namespace(series=args.series, volume=args.volume), settings)
        pairs: list[tuple[str, str]] = []
        for item in args.rename:
            if "=" not in item:
                raise SystemExit(f"error: --rename needs OLD=NEW, got {item!r}")
            old, new = item.split("=", 1)
            if old.strip() and new.strip():
                pairs.append((old.strip(), new.strip()))
        if not pairs:
            print("nothing to rename: give the renderings to change as --rename OLD=NEW")
            return 0
        print("renderings: " + ", ".join(f"{old} -> {new}" for old, new in pairs))
        store = CacheStore(settings.cache_dir)
        books = [b for b in store.list() if (args.book and same_book_name(b["book"], args.book)) or
                 (not args.book and same_book_name(series_key(b["book"]), args.series)
                  and b.get("language", "English") == settings.target_language)]
        for entry in books:
            cache = store.open(entry["book"], "", settings.target_language)
            changed = cache.rename(pairs)
            print(f"{entry['book']!r}: {changed} cached bubble(s) {'would change' if args.dry_run else 'changed'}")
            if changed and not args.dry_run:
                backup = cache.path.with_suffix(time.strftime(".before-apply.%Y%m%d-%H%M%S.json"))
                try:
                    if not backup.exists():  # never overwrite an earlier backup; protected as the cache is
                        protect.write(backup, cache.path.read_bytes())
                except OSError:
                    pass
                cache.save()
        return 0
    if args.action == "set":
        if not args.term or not args.rendering:
            raise SystemExit("error: glossary set needs SERIES TERM RENDERING [--note NOTE]")
        glossary.set(args.term, args.rendering, args.note)
        glossary.save()
        print(f"{len(glossary)} term(s) in {glossary.path}")
        return 0
    if args.term:
        print("removed" if glossary.remove(args.term) else "no such term")
        glossary.save()
        return 0
    print("deleted" if store.delete(args.series) else "no such series")
    return 0


def cmd_review(args: argparse.Namespace, settings: Settings) -> int:
    """List the cached translations that carry review flags, page by page: each reason in the window's language with its code after it, "label (code)" (`review.reason_label`).
    With --corrections, the translations a person wrote instead (`BookCache.corrections`, the window's "My
    corrections"), as the flagged ones are listed."""
    from .cache import CacheStore
    from .names import language_key
    from .review import reason_label

    language = _ui_language(settings)

    store = CacheStore(settings.cache_dir)
    target = args.language or settings.target_language
    book = _given_book(args, settings)
    if book is None:
        raise SystemExit("error: name the book with --book NAME, or with --series and --volume (see `taslation cache "
                         "list`)")
    args.book = book
    cache = store.open(args.book, "", target)
    pages = sorted(cache.pages, key=lambda pg: (pg.seq if pg.seq >= 0 else 10**9, pg.fingerprint))
    if getattr(args, "corrections", False):
        rows = cache.corrections()
        for row in rows:
            where = f"page {row.page}" if row.page else f"page {row.fingerprint[:8]}"
            print(f"{where} bubble {row.bubble + 1}: corrected\n    {row.text}")
        total = sum(len(pg.bubbles) for pg in pages)
        print(f"{len(rows)} of {total} cached translation(s) corrected by you" if total
              else f"no cached translations for {args.book!r} in {target}")
        return 0
    with_notes = getattr(args, "notes", False)
    flagged = total = noted = 0
    for pg in pages:
        for i, b in enumerate(pg.bubbles):
            total += 1
            where = f"page {pg.seq + 1}" if pg.seq >= 0 else f"page {pg.fingerprint[:8]}"
            if with_notes and b.note:
                noted += 1
                print(f"{where} bubble {i + 1}: note for the reader\n    {b.note}")
            if not b.flags:
                continue
            flagged += 1
            reasons = "; ".join(f"{reason_label(code, language)} ({code})" for code in b.flags)
            print(f"{where} bubble {i + 1}: {reasons}\n    {b.text}")
    if total:
        print(f"{flagged} of {total} cached translation(s) flagged")
    else:
        others = sorted({b["language"] for b in store.list() if b["book"] == args.book and b["bubbles"]
                         and language_key(b["language"]) != language_key(target)})
        print(f"no cached translations for {args.book!r}" + (
            f" in {target}; it has some in {', '.join(others)} (--language)" if others else ""))
    if with_notes:
        print(f"{noted} note(s) for the reader")
    return 0


def cmd_cache(args: argparse.Namespace, settings: Settings) -> int:
    from .cache import CacheStore

    store = CacheStore(settings.cache_dir)
    if args.action == "path":
        print(store.cache_dir)
        return 0
    if args.action == "protect":
        return _protect_files(settings)
    if args.action == "list":
        books = store.list()
        if not books:
            print(f"no caches in {store.cache_dir}")
        from .bookname import split_name

        for b in books:
            parts = split_name(b["book"])
            lines = f", {b['lines']} line(s) kept for reuse" if b.get("lines") else ""
            print(f"{b['book']!r}: {b['pages']} page(s), {b['bubbles']} bubble(s){lines}, model {b['model']}, "
                  f"updated {b['updated']}")
            print(f"    series {parts.series!r}, volume {parts.volume or '-'}; {b['file']}")
        _say_not_here(settings)
        return 0
    if args.action in ("export", "import"):
        return _cache_backup(args, settings, store)
    if args.action in ("imports", "undo"):
        return _cache_imports(args, settings, store)
    if not args.target:
        raise SystemExit("error: cache delete needs a book name (see `taslation cache list`)")
    print("deleted" if store.delete(args.target) else "no such cache")
    return 0


def _protect_files(settings: Settings) -> int:
    """`cache protect`: every saved file with text of a book (the caches, annotations and series sheets, with the
    copies kept beside them) still in plain text replaced by its protected form, each in its own atomic step
    (`protect.migrate`, which every start does too), then what the folder holds (`protect.survey`: each protected
    file opened to see whether this Windows user can open it here). Counts only, never a name. Status 1 when a file
    is left in plain text (another program holds it: tried again at the next start); files that cannot be opened here
    are never written over, and the advice says how to bring them here. Where this system cannot protect files, it
    says so and changes nothing (status 1)."""
    from . import protect
    from .names import NOT_HERE_ADVICE

    if not protect.available():  # (Windows: crypt32 missing; elsewhere: no secret store answered, `protect.missing`)
        raise SystemExit(f"error: this system cannot protect saved files "
                         f"({protect.missing() or 'Windows data protection is missing'}); nothing was changed")
    done = protect.migrate(settings.state_dir)
    found = protect.survey(settings.state_dir)
    # the survey counts the files protected now among the protected ones, and opened them again
    found.protected, found.sealed = done.protected, max(0, found.sealed - done.protected)
    found.opened = max(0, found.opened - done.protected)
    for line in found.lines():
        print(line)
    if found.not_here:
        print(f"    {NOT_HERE_ADVICE}")
    return 1 if found.plain or found.unreadable else 0


def _say_not_here(settings: Settings) -> None:
    """After `cache list`: on stderr, how many saved files this Windows user cannot open on this computer (copied
    from another computer or another user's folder, or damaged; `protect.survey`), and what to do; counts only."""
    from . import protect
    from .names import NOT_HERE_ADVICE

    found = protect.survey(settings.state_dir)
    if found.not_here and sys.stderr is not None:
        print(f"note: {found.not_here} saved file(s) {protect.NOT_HERE}; TASlation never writes over them. "
              f"{NOT_HERE_ADVICE[0].upper()}{NOT_HERE_ADVICE[1:]}", file=sys.stderr)


# the commands that read or write the saved files with text of a book: at their start the plain ones are protected
# (`_protect_at_start`; the window does it itself, `ui.app`). `audit` only counts them: it reports what is on disk.
STORE_COMMANDS = frozenset({"translate", "read", "review", "cache", "annotations", "glossary"})


def _protect_at_start(args: argparse.Namespace, settings: Settings) -> None:
    """At the start of a command of `STORE_COMMANDS`, the saved files with text of a book still in plain text (an
    earlier version's) protected for this Windows user, each in its own atomic step (`protect.migrate`): one line on
    stderr when some were, one when some could not be (another program holds them: tried again at the next start),
    counts only. Never stops the command: a file left plain is read as it is and protected at its next save; where
    this system cannot protect files nothing is tried, and a save says so itself."""
    from . import protect
    from .messages import Message

    if args.command not in STORE_COMMANDS or (args.command == "cache" and args.action in ("protect", "path")):
        return
    if not protect.available():
        return
    try:
        tally = protect.migrate(settings.state_dir)
    except Exception as e:  # noqa: BLE001 - the command goes on; the files stay as they were
        LOG.warning("the saved files could not be protected at the start: %s", type(e).__name__)
        return
    if sys.stderr is None:
        return
    if tally.protected:
        print(f"note: {Message('store.protected', files=tally.protected)}", file=sys.stderr)
    if tally.plain or tally.unreadable:
        print(f"note: {Message('store.not_protected', files=tally.plain + tally.unreadable)}", file=sys.stderr)


# What `cache export` and `cache import` say before they go ahead.
EXPORT_NOTE = ("Note: This file will contain the translated text of the book and what TASlation keeps with it, not "
               "encrypted, in the open mangamod format (docs/MANGAMOD.md).")
DICTIONARY_NOTE = ("Note: This file will contain the series dictionary (its names, terms, style guide and lettering), "
                   "not encrypted, in the open mangamod format (docs/MANGAMOD.md).")
IMPORT_NOTE = ("Note: This imports a mangamod file, or a file of TASlation's earlier encrypted export, into the books "
               "here. Each file the import changes is first kept beside it as a copy.")
UNDO_NOTE = ("Note: This takes the import back: its lines go, the lines they replaced come back, and what was changed "
             "since stays. Each file it changes is first kept beside it as a copy.")
NOTE_WIDTH = 78


def _before_backup(note: str, confirm: bool) -> bool:
    """*note* on stderr as a paragraph, before anything is read or written (and before a passphrase is asked for);
    with *confirm* (`--confirm`) then "Continue? [y/N]" there too, and whether the answer was yes: anything else, an
    empty line or no input at all is no. Without *confirm* nothing is asked (scripts) and it is True. The question
    goes to stderr, as getpass's prompt goes to the terminal: stdout keeps the lines of result."""
    import textwrap

    print(textwrap.fill(note, width=NOTE_WIDTH, break_on_hyphens=False) + "\n", file=sys.stderr, flush=True)
    if not confirm:
        return True
    return _continue()


def _continue() -> bool:
    """"Continue? [y/N]" on stderr, and whether the answer on stdin was yes (`_before_backup`)."""
    print("Continue? [y/N] ", end="", file=sys.stderr, flush=True)
    try:
        answer = sys.stdin.readline() if sys.stdin is not None else ""
    except (OSError, ValueError):  # no input to read from (closed, or none at all): as good as no
        answer = ""
    if not answer.endswith("\n"):  # the end of the input: the next line starts on a line of its own
        print(file=sys.stderr, flush=True)
    return answer.strip().lower() in ("y", "yes")


def _passphrase() -> str:
    """The passphrase of a file of the earlier encrypted export: from TASLATION_PASSPHRASE when it is set (scripts),
    else typed unseen, once (a file is only read now, never written); never from the command line, where other
    programs could read it."""
    import getpass

    from .backup import PASSPHRASE_ENV, check_passphrase

    phrase = os.environ.get(PASSPHRASE_ENV) or os.environ.get("SELFTRANS_PASSPHRASE")  # the old name is still read
    if phrase is None:
        phrase = getpass.getpass("Passphrase: ")
    check_passphrase(phrase)
    return phrase


def _import_lines(result: Any, replace: bool, source: str) -> list[str]:
    """`cache import`'s lines of result: one per book (its pages, merged or replacing its cache, with what the merge
    did), then the page information and the series sheets, counts and names only."""
    lines = []
    for book in result.books:
        if replace:
            how = "replacing its cache"
        else:
            how = f"merged: {book.added} added, {book.replaced} replaced, {book.kept} of your correction(s) kept"
        lines.append(f"imported {book.held.pages} page(s) into {book.held.book!r} in {book.held.language} ({how}) "
                     f"from {source}")
    if result.annotations_added or result.annotations_taken or result.annotations_kept:
        kept = (f", {result.annotations_kept} kept as yours (--take-file takes the file's)"
                if result.annotations_kept else "")
        lines.append(f"page information: {result.annotations_added} added, {result.annotations_taken} taken from the "
                     f"file{kept}")
    if result.sheets_added or result.sheets_joined:
        lines.append(f"series dictionaries: {result.sheets_added} added, {result.sheets_joined} joined yours "
                     f"({result.sheet_terms} item(s) added, {result.sheet_taken} taken from the file, "
                     f"{result.sheet_kept} kept as yours)")
    added, taken, kept = (getattr(result, name, 0) for name in ("defaults_added", "defaults_taken", "defaults_kept"))
    if added or taken or kept:
        lines.append(f"series defaults: {added} added, {taken} taken from the file"
                     + (f", {kept} kept as yours (--take-file takes the file's)" if kept else ""))
    fonts = getattr(result, "fonts_left_out", 0)
    if fonts:  # (`backup.ImportResult.fonts_left_out`: a path or a font file's name, never opened)
        lines.append(f"font names left out: {fonts} (not a font's family name: a file or a path; the automatic font "
                     f"is used there)")
    return lines


def _plan_lines(plan: Any, take: bool) -> list[str]:
    """What an import is about to do, for stderr before it does it (and before --confirm asks again)."""
    lines = [f"the import adds {plan.added} page(s), replaces {plan.replaced(not take)} and keeps "
             f"{0 if take else plan.kept} of your correction(s) over the file's lines"]
    if plan.differing:
        lines.append(f"{len(plan.differing)} book(s) have page information of their own here: "
                     + ("the file's is taken" if take else "yours stays (--take-file takes the file's)"))
    if plan.differing_defaults:
        lines.append(f"{len(plan.differing_defaults)} series have other defaults here: "
                     + ("the file's are taken" if take else "yours stay (--take-file takes the file's)"))
    conflicts = plan.keyed()
    if conflicts:
        lines.append(f"the series dictionaries here and the file's say otherwise in {len(conflicts)} place(s): "
                     + ("the file's values are taken" if take else "yours stay (--take-file takes the file's)"))
    return lines


def _cache_backup(args: argparse.Namespace, settings: Settings, store: Any) -> int:
    """`cache export BOOK --out FILE [--kind translation|dictionary] [--translator NAME] [--series NAME] [--force]`
    (`_export_file`) and `cache import FILE [--book NAME] [--series NAME] [--list] [--take-file]`: a mangamod file
    (`_import_file`), or a file of TASlation's earlier encrypted export (`_import_sealed`; such a file is no longer
    written). Errors of the files as one line, never the books' text."""
    from . import backup, mangamod
    from .rename import Stores

    stores = Stores(store, *Stores.of(settings)[1:])
    try:
        if args.action == "export":
            return _export_file(args, settings, stores)
        if not args.target:
            raise SystemExit("error: cache import needs the file to read")
        if not Path(args.target).is_file():
            raise SystemExit(f"error: {args.target} not found")
        found = mangamod.sniff(args.target)
        if found == "mangamod":
            return _import_file(args, settings, stores)
        if found == "stcache":
            return _import_sealed(args, stores)
        raise SystemExit(f"error: {args.target} is neither a mangamod file nor a file of TASlation's earlier export")
    except (backup.BackupError, OSError) as e:
        raise SystemExit(f"error: {e}") from None


def _export_file(args: argparse.Namespace, settings: Settings, stores: Any) -> int:
    """`cache export`: BOOK's translations in the target language with its page information
    (`packs.export_translations`), or with --kind dictionary the series sheet BOOK reads (or --series NAME's) in it
    (`packs.export_dictionary`), as an open mangamod file; a note on stderr says what the file holds first (with
    --confirm, an answer other than yes ends it there with status 1, nothing written). One line of result on stdout;
    an existing --out file is written over only with --force."""
    from . import backup, packs
    from .notes import sheet_key

    language = settings.target_language
    dictionary = args.kind == "dictionary"
    if args.out is None or not (args.target or (dictionary and args.series)):
        raise SystemExit("error: cache export needs a book name (or, with --kind dictionary, --series NAME) and "
                         "--out FILE (see `taslation cache list`)")
    series = ""
    if dictionary:
        series = args.series or sheet_key(stores.sheets, args.target)
    elif args.series:
        raise SystemExit("error: a mangamod file holds the translations of one book: name the book (--series is "
                         "for --kind dictionary)")
    else:
        backup.cache_file(stores.cache, args.target, language)  # BackupError: no cache of it
    if args.out.exists() and not args.out.is_dir() and not args.force:  # a folder: the export says so
        raise SystemExit(f"error: {args.out} exists; pass --force to overwrite")
    if not _before_backup(DICTIONARY_NOTE if dictionary else EXPORT_NOTE, getattr(args, "confirm", False)):
        print("cancelled: nothing was exported", file=sys.stderr)
        return 1
    if dictionary:
        done = packs.export_dictionary(stores, series, language, args.out)
        print(f"exported the series dictionary of {series!r} in {language}: {done.cast} person(s), "
              f"{done.terms} term(s) to {done.path}")
    else:
        done = packs.export_translations(stores, args.target, language, args.out, args.translators)
        print(f"exported {args.target!r} in {language}: {done.pages} page(s), {done.lines} line(s) to {done.path}")
        if done.marks_left_out:
            print("note: the book's page information could not be read here and is not in the file", file=sys.stderr)
        if done.left_out:
            print(f"note: {done.left_out} region(s) lie further off their page than the format holds and are not in "
                  f"the file", file=sys.stderr)
        if done.masks or done.layers:
            print(f"note: {done.masks} lettering mask(s), {done.layers} SVG layer(s)", file=sys.stderr)
        if done.layers_left_out:
            print(f"note: {done.layers_left_out} SVG layer(s) past the file's limits are not in the file",
                  file=sys.stderr)
        if done.lettering_fonts_missing:
            print(f"note: {done.lettering_fonts_missing} line(s) without their lettering as outlines: a font it was "
                  f"drawn with is no longer on this computer", file=sys.stderr)
        if done.lettering_not_kept:
            print(f"note: {done.lettering_not_kept} line(s) with lettering effects or an erase you chose went into the "
                  f"file without their lettering as outlines: show their pages once, then export again",
                  file=sys.stderr)
    if done.fonts_left_out:
        print(f"note: {done.fonts_left_out} font name(s) left out (not a font's family name: a file or a path)",
              file=sys.stderr)
    if done.fonts:
        print(f"note: fonts the file names: {', '.join(done.fonts)}", file=sys.stderr)
    return 0


def _pack_lines(info: Any) -> list[str]:
    """What `cache import --list` says of a mangamod file (`packs.Summary`): counts, names and the manifest's words,
    never a line of the book."""
    lines = [f"{' and '.join(info.kinds) or 'nothing TASlation reads'} (mangamod {info.version}, id {info.id}"
             + (f", made by {info.generator}" if info.generator else "")
             + (f" on {info.created}" if info.created else "") + ")"]
    if "translation" in info.kinds and (info.book or info.title):
        lines.append(f"book: {info.book!r}"
                     + (f", titled {info.title!r}" if info.title and info.title != info.book else ""))
    elif info.series:
        lines.append(f"series: {info.series!r}")
    lines.append(f"language: {info.language or 'none TASlation translates into'} ({info.language_tag})")
    if info.translators:
        lines.append(f"translators: {', '.join(info.translators)}")
    if info.engine:
        lines.append(f"translation model: {info.engine}")
    if info.license_notice:
        lines.append(f"licence notice: {info.license_notice}")
    if "translation" in info.kinds:
        lines.append(f"{info.pages} page(s), {info.regions} region(s), {info.lines} line(s)"
                     + (f", {info.layers} SVG layer(s)" if info.layers else ""))
    if info.cast or info.terms:
        lines.append(f"series dictionary: {info.cast} person(s), {info.terms} term(s)")
    if info.fonts:
        lines.append(f"fonts: {', '.join(info.fonts)}"
                     + (f"; not installed here: {', '.join(info.fonts_missing)}" if info.fonts_missing else ""))
    left = [f"{n} {what}" for n, what in (
        (info.pages_left_out, "page(s) with no fingerprint TASlation finds a page by"),
        (info.regions_left_out, "region(s) with no place on their page"),
        (info.fonts_left_out, "font name(s) that are no family name"),
        (info.layers_left_out, "SVG layer(s) missing or refused by the SVG profile")) if n]
    if left:
        lines.append(f"left out: {', '.join(left)}")
    return lines


def _import_file(args: argparse.Namespace, settings: Settings, stores: Any) -> int:
    """`cache import` of a mangamod file: read and checked whole first (`packs.open_pack`); with --list what it holds
    (`_pack_lines`); else its translations into --book NAME (default: the book its series and volume name) in its
    language (or --language), and its dictionary into the series sheet (--series, else the series it names), as
    `packs` says: lines a person wrote here stay, the machine's are replaced, and what the person says of a region or
    page stays theirs; with --take-file the file's values where the series dictionaries say otherwise. What it is about
    to do goes to stderr first, and with --confirm it asks again where that touches the person's own."""
    from . import packs

    if args.replace:
        raise SystemExit("error: --replace is for files of the earlier encrypted export; a mangamod file joins the "
                         "book's translations (`taslation cache undo` takes an import back)")
    confirm = getattr(args, "confirm", False)
    if not _before_backup(IMPORT_NOTE, confirm):
        print("cancelled: nothing was imported", file=sys.stderr)
        return 1
    pack = packs.open_pack(args.target)
    info = packs.summary(pack, settings.fonts_dir)
    if args.list_only:
        for line in _pack_lines(info):
            print(line)
        return 0
    books = args.books or []
    if len(books) > 1:
        raise SystemExit("error: a mangamod file's translations go into one book: give --book once")
    book = (books or [info.book])[0] if pack.has_translations else ""
    if pack.has_translations and not book:
        raise SystemExit("error: the file names no book: name the book to import into with --book NAME")
    language = args.language or None
    tplan = packs.plan_translations(stores, pack, book, language) if pack.has_translations else None
    series = args.series or (pack.sheet.series if pack.sheet is not None else "")
    dplan = packs.plan_dictionary(stores, pack, series or None, language) if pack.has_dictionary else None
    if tplan is None and dplan is None:
        raise SystemExit(f"error: the file holds neither translations nor a dictionary TASlation reads "
                         f"({' and '.join(info.kinds) or 'no kind named'})")
    take = bool(args.take_file)
    conflicts = dplan.review.conflicts if dplan is not None and dplan.review is not None else []
    if tplan is not None:
        print(f"note: the import finds {tplan.pages_matched} of the file's page(s) in {book!r} and adds "
              f"{tplan.pages_added}; it adds {tplan.lines_added} line(s), replaces {tplan.lines_replaced} and keeps "
              f"{tplan.lines_kept} of yours" + ("; the file was imported into this book before" if tplan.again else ""),
              file=sys.stderr)
    if conflicts:
        print(f"note: the series dictionary here and the file's say otherwise in {len(conflicts)} place(s): "
              + ("the file's values are taken" if take else "yours stay (--take-file takes the file's)"),
              file=sys.stderr)
    if info.fonts_missing:
        print(f"note: fonts the file names that are not installed here: {', '.join(info.fonts_missing)}",
              file=sys.stderr)
    if confirm and ((tplan is not None and tplan.yours) or conflicts) and not _continue():
        print("cancelled: nothing was imported", file=sys.stderr)
        return 1
    if tplan is not None:
        done = packs.apply_translations(stores, pack, book, language)
        if not done.wrote:
            print(f"nothing imported: {book!r} in {done.language} has what the file holds"
                  + (f" ({done.lines_kept} of your lines kept)" if done.lines_kept else ""))
        else:
            print(f"imported {done.pages_matched + done.pages_added} page(s) into {book!r} in {done.language}: "
                  f"{done.lines_added} line(s) added, {done.lines_replaced} replaced, {done.lines_kept} of yours "
                  f"kept (import {pack.id}; `taslation cache undo` takes it back)")
        if done.facts_added or done.facts_kept:
            print(f"page information: {done.facts_added} added, {done.facts_kept} kept as yours")
        if done.marks_left_out:
            print("note: the book's page information cannot be read here: the file's is not taken", file=sys.stderr)
    if dplan is not None:
        answers = {dplan.key(c): True for c in conflicts} if take else None
        joined = packs.apply_dictionary(stores, pack, series or None, language, answers)
        if joined.added:
            print(f"series dictionary of {joined.series!r} in {joined.language}: added")
        elif joined.joined:
            print(f"series dictionary of {joined.series!r} in {joined.language}: joined yours ({joined.terms} item(s) "
                  f"added, {joined.taken} taken from the file, {joined.kept} kept as yours)")
        else:
            print(f"series dictionary of {joined.series!r} in {joined.language}: already as the file has it")
    if pack.fonts_left_out:
        print(f"font names left out: {pack.fonts_left_out} (not a font's family name: a file or a path; the automatic "
              f"font is used there)")
    return 0


def _import_sealed(args: argparse.Namespace, stores: Any) -> int:
    """`cache import` of a file of TASlation's earlier encrypted export (`backup.open_export`, with its passphrase;
    the cryptography package reads it): books' translations with their page information, series sheets and series'
    defaults, merged (or with --replace replacing a book's cache), as before mangamod files. A note on stderr says
    what the import is for before the passphrase is asked for; with --confirm an answer other than yes ends it there
    with status 1. It says on stderr what it is about to do and, with --confirm, asks again where that touches the
    reader's own (a correction, page information, a sheet's value)."""
    from . import backup

    confirm = getattr(args, "confirm", False)
    backup.require()
    if not _before_backup(IMPORT_NOTE, confirm):
        print("cancelled: nothing was imported", file=sys.stderr)
        return 1
    opened = backup.open_export(args.target, _passphrase())
    if args.list_only:
        for held in opened.held:
            parts = [f"{held.pages} page(s)", f"{held.bubbles} bubble(s)"]
            if held.corrections:
                parts.append(f"{held.corrections} corrected by you")
            if held.annotations:
                parts.append("with its page information")
            if held.sheet:
                parts.append(f"with the series dictionary of {held.sheet!r}")
            if getattr(held, "defaults", ""):
                parts.append(f"with the series defaults of {held.defaults!r}")
            print(f"{held.book!r} in {held.language}: {', '.join(parts)}")
        return 0
    chosen = None
    if args.books:
        chosen = [h.index for h in opened.held if h.book in set(args.books)]
        missing = sorted(set(args.books) - {h.book for h in opened.held})
        if missing:
            raise SystemExit(f"error: the file holds no book {missing[0]!r} (see --list)")
    take = bool(args.take_file)
    plan = backup.plan_import(stores, opened, chosen)
    for line in _plan_lines(plan, take):
        print(f"note: {line}", file=sys.stderr)
    # something of the reader's own that stays or goes
    yours = plan.kept or plan.differing or plan.differing_defaults or plan.keyed()
    if confirm and yours and not _continue():
        print("cancelled: nothing was imported", file=sys.stderr)
        return 1
    answers = {key: True for key, _sheet, _c in plan.keyed()} if take else None
    result = backup.apply_import(stores, opened, chosen, replace=args.replace, keep_corrections=not take,
                                 take_annotations=take, answers=answers, take_defaults=take)
    for line in _import_lines(result, args.replace, args.target):
        print(line)
    return 0


def _cache_imports(args: argparse.Namespace, settings: Settings, store: Any) -> int:
    """`cache imports BOOK`: the mangamod files imported into BOOK's cache in the target language, oldest first, one
    line each (its id, date, translators, model and counts); `cache undo BOOK --id ID`: that import taken back
    (`packs.take_back`: its lines that nothing changed since go, the lines they replaced come back, the rest stays),
    after a note on stderr (with --confirm, asked first)."""
    from . import backup, packs
    from .rename import Stores

    stores = Stores(store, *Stores.of(settings)[1:])
    language = settings.target_language
    if not args.target:
        raise SystemExit(f"error: cache {args.action} needs a book name (see `taslation cache list`)")
    try:
        if args.action == "imports":
            found = packs.imports_of(stores, args.target, language)
            if not found:
                print(f"no imports into {args.target!r} in {language}")
            for record in found:
                who = f", translators {', '.join(record.translators)}" if record.translators else ""
                model = f", model {record.engine}" if record.engine else ""
                counts = record.counts
                print(f"{record.id}  {record.date or '?'}  {record.kind}{who}{model}: "
                      f"{counts.get('pages_matched', 0) + counts.get('pages_added', 0)} page(s), "
                      f"{counts.get('lines_added', 0)} line(s) added, {counts.get('lines_replaced', 0)} replaced")
            return 0
        if not args.import_id:
            raise SystemExit("error: cache undo needs the import's --id (see `taslation cache imports BOOK`)")
        if not _before_backup(UNDO_NOTE, getattr(args, "confirm", False)):
            print("cancelled: nothing was taken back", file=sys.stderr)
            return 1
        done = packs.take_back(stores, args.target, language, args.import_id)
    except (backup.BackupError, OSError) as e:
        raise SystemExit(f"error: {e}") from None
    print(f"took back import {done.import_id} from {args.target!r} in {language}: {done.lines_removed} line(s) "
          f"removed, {done.lines_restored} put back, {done.lines_kept} changed since kept; page information: "
          f"{done.facts_removed} removed, {done.facts_kept} changed since kept")
    return 0


def cmd_audit(args: argparse.Namespace, settings: Settings) -> int:
    """Evidence run: process an image and list every network call the process made."""
    from PIL import Image

    netguard.record_allowed(True)
    pipeline = build_pipeline(settings, args.translator, None, warm_first=True)
    result = pipeline.process(Image.open(args.image), use_cache=False, progress=_progress)
    pipeline.release_translator()
    _print_result(result, False)
    st = netguard.state()
    assert st is not None
    print("\n--- network audit ---")
    print(netguard.describe())
    seen: list[str] = []
    for ev in st.allowed:
        if not seen or seen[-1] != ev:
            seen.append(ev)
    if seen:
        print("allowed calls (all loopback):")
        for ev in seen:
            print("  " + ev)
    else:
        print("allowed calls: none (no network call at all)")
    if st.blocked:
        print("blocked attempts:")
        for b in st.blocked:
            print("  " + b)
    else:
        print("blocked attempts: none")
    _audit_saved_files(settings)
    return 0


def _audit_saved_files(settings: Settings) -> None:
    """The audit's second part: whether a saved file with text of a book is left in plain text in the state folder
    (`protect.survey`, nothing changed: the audit reports what is on disk), counts only, never a name."""
    from . import protect

    found = protect.survey(settings.state_dir)
    print("\n--- saved files (at rest) ---")
    if not protect.available():
        print(f"this system cannot protect saved files ({protect.missing() or 'Windows data protection is missing'})")
    for line in found.lines():
        print(line)
    if not found.plain and not found.unreadable:
        print("plain files with text of a book: none")


WINDOW_PART_ELSEWHERE = "Window capture needs Windows; use `taslation translate IMAGE` on this OS."
# Linux and the BSDs: no desktop session at all (a console, a remote shell); in a Wayland session (Wayland's stage 1:
# the viewer shared through the desktop's portal, read full screen), what the window's part lacks there - XWayland (Tk's
# windows), the desktop's ScreenCast portal able to share one window, GStreamer's PipeWire source and base plugins
# (`wayland_window_part_missing`; {missing} and {packages} filled in as the line is said: `window_part_text`)
WINDOW_PART_NEEDS_SESSION = ("Window capture needs a desktop session here (X11, or Wayland with XWayland), and none "
                             "was found. Start TASlation from the desktop, or use `taslation translate IMAGE`.")
WINDOW_PART_NEEDS_XWAYLAND = ("TASlation needs XWayland under Wayland, and this session has none (no DISPLAY). "
                              "Turn XWayland on in the desktop's settings, or use `taslation translate IMAGE`.")
WINDOW_PART_NEEDS_PORTAL = "This desktop has no screen-sharing portal, which TASlation needs under Wayland."
WINDOW_PART_NEEDS_WINDOW_SOURCE = ("This desktop shares whole screens only, not one window, which TASlation needs "
                                   "under Wayland.")
WINDOW_PART_NEEDS_GSTREAMER = ("TASlation needs GStreamer's PipeWire source and base plugins under Wayland ({missing} "
                               "missing): install {packages}.")
# the packages of GStreamer's PipeWire source and base plugins, by the system's package manager (`gstreamer_packages`)
GSTREAMER_PACKAGES = {"apt-get": "gstreamer1.0-pipewire gstreamer1.0-plugins-base",
                      "dnf": "pipewire-gstreamer gstreamer1-plugins-base",
                      "pacman": "gst-plugin-pipewire gst-plugins-base"}
GSTREAMER_PACKAGES_ELSE = "the packages of GStreamer's PipeWire plugin and of its base plugins"
# macOS (stage 3b of the port): the window's part needs the desktop of a person logged in at the Mac, and two of the
# permissions of Privacy & Security (each named in its line; both missing: both lines, one after the other on one line)
WINDOW_PART_NEEDS_AQUA = ("Window capture on macOS needs the desktop of a person logged in at this Mac, not a login "
                          "over the network; use `taslation translate IMAGE` here.")
WINDOW_PART_NEEDS_SCREEN_RECORDING = (
    "TASlation needs the Screen Recording permission: in System Settings, Privacy & Security, Screen & System "
    "Audio Recording, turn it on for the program TASlation runs in (Terminal, or Python), then start TASlation again.")
WINDOW_PART_NEEDS_ACCESSIBILITY = (
    "TASlation needs the Accessibility permission: in System Settings, Privacy & Security, Accessibility, "
    "turn it on for the program TASlation runs in (Terminal, or Python), then start TASlation again.")
# ... and started by TASlation.app (`osys.start_entries`: its program runs TASlation.sh, which starts TASlation in the
# same process), the program a missing permission goes to is the Python that runs TASlation - its Python.app, named by its
# path (`python_app_path`), which the person adds to the list where it is not there (EXPERIMENTAL, unverified on a real
# Mac: macOS's TCC is thought to name the process's own program, Python, as the one responsible)
WINDOW_PART_PYTHON_FROM_APP = (
    "Started from TASlation.app, TASlation runs in Python: turn the permission on for Python, adding it with the + "
    "button below the list where it is missing ({path}; in that window Shift-Command-G takes a path).")
# how TASlation.sh says it started `taslation gui` (TASLATION_STARTED_BY: the desktop's menu, TASlation.app), with no
# terminal to show what is said on stderr: a failure at the start is said in a box as well (`_show_in_a_box`)
STARTED_BY_LAUNCHER = ("desktop", "app")


def macos_window_part_missing() -> list[str]:
    """(macOS) What the window's part lacks on this Mac, as the lines that say so (`_no_window_part`; none: it runs):
    the desktop of a person logged in at the Mac (`osys.display_session`: "aqua"), the Screen Recording permission
    (another program's window listed, titled and captured: `capture.macos.desktop`) and the Accessibility permission
    (the turn keys seen first, `capture.macos.keys`; the program in front, `quartz.front_pid`; the viewer given the
    foreground, `desktop.give_foreground`). Each is only looked at (``CGPreflightScreenCaptureAccess``,
    ``AXIsProcessTrusted``, through the seam: `capture.permissions_missing`): no dialog of the system's is brought
    up, nothing is asked for."""
    from . import osys

    if osys.display_session() != osys.AQUA:
        return [WINDOW_PART_NEEDS_AQUA]
    from . import capture

    lines = {capture.SCREEN_RECORDING: WINDOW_PART_NEEDS_SCREEN_RECORDING,
             capture.ACCESSIBILITY: WINDOW_PART_NEEDS_ACCESSIBILITY}
    return [lines[name] for name in capture.permissions_missing()]


_gstreamer_fields = {"missing": "", "packages": ""}  # ({missing} and {packages} of WINDOW_PART_NEEDS_GSTREAMER)


def gstreamer_packages(which: Any = None) -> str:
    """The packages to install for GStreamer's PipeWire source and base plugins, by the package manager the system
    has (`GSTREAMER_PACKAGES`: apt, dnf, pacman), else what they are."""
    import shutil

    which = which or shutil.which
    return next((names for tool, names in GSTREAMER_PACKAGES.items() if which(tool)), GSTREAMER_PACKAGES_ELSE)


def wayland_window_part_missing() -> list[str]:
    """(a Wayland session on Linux and the BSDs) What the window's part lacks here, as the lines that say so (none: it
    runs), each only looked at - no dialog: XWayland (TASlation's windows are Tk's, X11's: DISPLAY), the desktop's
    ScreenCast portal on the session bus and its window source (`capture.wayland_lacks`), GStreamer's PipeWire source
    and base plugins (named, and the packages to install by the package manager: `gstreamer_packages`)."""
    lines = [] if os.environ.get("DISPLAY") else [WINDOW_PART_NEEDS_XWAYLAND]
    from . import capture

    lacks = capture.wayland_lacks()
    why = str(lacks.get("portal") or "")
    if why == "no-window-source":
        lines.append(WINDOW_PART_NEEDS_WINDOW_SOURCE)
    elif why:
        lines.append(WINDOW_PART_NEEDS_PORTAL)
    missing = [str(name) for name in lacks.get("gstreamer") or []]
    if missing:
        named = [name for name in missing if " " not in name] or ["GStreamer"]  # (a sentence: its libraries)
        _gstreamer_fields.update(missing=", ".join(named), packages=gstreamer_packages())
        lines.append(WINDOW_PART_NEEDS_GSTREAMER)
    return lines


def window_part_text(lines: list[str]) -> str:
    """*lines* (`window_part_preflight`'s) in the window's language, in one line, their fields filled in."""
    from .i18n import tr

    return " ".join(tr(line).format(**_gstreamer_fields) if line == WINDOW_PART_NEEDS_GSTREAMER else tr(line)
                    for line in lines)


def window_part_preflight() -> tuple[str, list[str]]:
    """The one judgement of whether the window's part of TASlation may run here (`_no_window_part`, doctor's
    "Capture:" lines, `windows_list_missing`): the kind of desktop session here (`osys.display_session`'s kinds; ""
    where none is looked at) and the lines that say what the window's part lacks (none: it runs). Windows: ("", none)
    at once - its desktop is its own, nothing is looked at. Linux and the BSDs (`osys.x11_system`): the session
    `osys.display_session` reads, read once - an X11 one runs it, a Wayland one where `wayland_window_part_missing`
    finds nothing lacking, none says it needs one (`WINDOW_PART_NEEDS_SESSION`). macOS: `macos_window_part_missing`'s
    lines, the session "aqua" unless they say it lacks (it asks `osys.display_session` itself). Any other system:
    ("", `WINDOW_PART_ELSEWHERE`). Only looked at: nothing of the window's part is imported before the session is
    known (on macOS and in a Wayland session its preflights are the first of it), no dialog of the system's comes
    up."""
    from . import osys

    if osys.is_windows():
        return "", []
    if osys.x11_system():
        session = osys.display_session()
        if session == osys.X11:
            return session, []
        if session == osys.WAYLAND:
            return session, wayland_window_part_missing()
        return session, [WINDOW_PART_NEEDS_SESSION]
    if osys.family() != osys.MACOS:
        return "", [WINDOW_PART_ELSEWHERE]
    lines = macos_window_part_missing()
    return ("" if lines == [WINDOW_PART_NEEDS_AQUA] else osys.AQUA), lines


def python_app_path() -> str:
    """(macOS) The program this process runs as: the Python.app bundle its program lies in (a framework build's
    Python, python.org's or Homebrew's), else that program's own path."""
    program = ""
    try:
        from .osys import macos

        program = macos.program_of(os.getpid()) or ""
    except Exception:  # noqa: BLE001 - libproc not there: the path Python knows
        program = ""
    program = program or os.path.realpath(sys.executable)
    marker = ".app/Contents/MacOS/"
    return program[: program.index(marker) + len(".app")] if marker in program else program


def _started_without_terminal() -> bool:
    """(Linux, macOS) Whether `taslation gui` was started by TASlation.sh (`STARTED_BY_LAUNCHER`) with no terminal
    showing its stderr."""
    if sys.platform == "win32" or os.environ.get("TASLATION_STARTED_BY") not in STARTED_BY_LAUNCHER:
        return False
    try:
        return not (sys.stderr is not None and sys.stderr.isatty())
    except (AttributeError, ValueError):
        return True


def _show_in_a_box(text: str) -> None:
    """(Linux, macOS) *text* in a box with one OK, for a start without a terminal (`_started_without_terminal`: its
    callers ask); nothing where no box can be made (no display, no tkinter). Made of Tk's plain widgets in a Tk of its
    own, as TASlation's own boxes are (`ui.dialogs.caches.WarningBox`), not with that box itself: it comes with the
    window's part (`taslation.capture`), which is what failed here, or what its preflights found lacking
    (`_no_window_part`: nothing of it is imported before them); tkinter's message boxes are used nowhere
    (tests/test_message_boxes.py)."""
    try:
        import tkinter as tk

        root = tk.Tk()
    except Exception:  # noqa: BLE001 - no box here: stderr has it
        return
    try:
        root.title("TASlation")
        root.resizable(False, False)
        frame = tk.Frame(root, padx=16, pady=12)
        frame.pack(fill="both", expand=True)
        tk.Label(frame, text=text, justify="left", anchor="w", wraplength=480).pack(fill="x")
        ok = tk.Button(frame, text="OK", width=8, default="active", command=root.destroy)
        ok.pack(side="right", pady=(12, 0))
        for key in ("<Return>", "<KP_Enter>", "<Escape>"):
            root.bind(key, lambda _event: root.destroy())
        root.attributes("-topmost", True)
        ok.focus_set()
        root.mainloop()
    except Exception:  # noqa: BLE001 - the box could not be shown: stderr has it
        pass
    finally:
        try:
            root.destroy()
        except Exception:  # noqa: BLE001 - closed by its OK already
            pass


def _no_window_part(settings: Settings) -> bool:
    """Whether the window's part of TASlation (the viewer's frames, the see-through layer, the keys: `taslation.capture`,
    `taslation.ui`) is missing on this system, said in one line in the window's language when it is (the status line's
    own text for it, `ui.viewers`). It is there on Windows, on Linux and the BSDs in an X11 session
    (`osys.display_session`; stage 2 of the port, docs/DEVELOPMENT.md: an X server that does not answer, or one without
    a compositing manager, is the see-through layer's to tell as the window starts) and in a Wayland session where its
    preflights pass (Wayland's stage 1: `wayland_window_part_missing` - XWayland, the desktop's portal able to share a
    window, GStreamer's pieces; what lacks is named), and on macOS where its preflights pass (stage 3b:
    `macos_window_part_missing` - a desktop session, the Screen Recording and the Accessibility permissions; what
    lacks is named). Missing on Linux and the BSDs without a desktop session, which is said to need one
    (`WINDOW_PART_NEEDS_SESSION`), and on the other systems, said to need Windows
    (`WINDOW_PART_ELSEWHERE`): `window_part_preflight`'s judgement. Nothing of the window's part is imported before
    this is asked (on macOS its preflights are the first of it)."""
    from . import osys

    session, lines = window_part_preflight()
    if not lines:
        return False
    from .i18n import set_language, tr

    set_language(_ui_language(settings))
    text = window_part_text(lines)
    # (a Mac's desktop session with a permission lacking, started from TASlation.app: the program it goes to)
    if session == osys.AQUA and os.environ.get("TASLATION_STARTED_BY") == "app":
        text += " " + tr(WINDOW_PART_PYTHON_FROM_APP).format(path=python_app_path())
    _complain(text)
    if _started_without_terminal():
        _show_in_a_box(text)
    return True


def cmd_gui(args: argparse.Namespace, settings: Settings) -> int:
    if _no_window_part(settings):
        return 1
    from .capture import enable_dpi_awareness

    enable_dpi_awareness()
    from .ui.app import run_app

    role = getattr(args, "role", None)
    if role:
        settings = settings.with_overrides(role=role)
        settings.validate()
    if getattr(args, "window_options", None):
        LOG.info("--on-top, --full-screen and --reading were for TASlation's own window, which is gone: ignored")
    return run_app(settings, window_query=args.window, book=_given_book(args, settings),
                   auto=getattr(args, "auto", True))


def _complain(text: str, details: bool = False) -> None:
    """*text* where the person who started this looks: stderr, or a message box from the Start menu, where ``pythonw``
    has neither stderr nor anything else that shows. *details*: the box asks whether to copy the details for a report
    (`errorlog.details_text`: the version, the system, the last error; nothing of the books) and copies them on Yes."""
    if sys.stderr is not None:
        print(text, file=sys.stderr)
    elif sys.platform == "win32":
        import ctypes

        if not details:
            ctypes.windll.user32.MessageBoxW(None, text, "TASlation", 0x10)  # MB_ICONERROR
            return
        answer = ctypes.windll.user32.MessageBoxW(None, text + COPY_QUESTION, "TASlation", 0x10 | 0x4)  # MB_YESNO
        if answer == 6:  # IDYES
            errorlog.copy_to_clipboard(errorlog.details_text())


def _gui(args: argparse.Namespace, settings: Settings) -> int:
    """`cmd_gui`, with a failure said aloud when no console would show its traceback."""
    try:
        return cmd_gui(args, settings)
    except netguard.NetworkBlocked:
        raise
    except Exception as e:
        LOG.exception("the window could not start")
        if sys.stderr is not None and not _started_without_terminal():
            raise
        remedy = PACKAGE_REPAIR[0].upper() + PACKAGE_REPAIR[1:] if in_package() else f"Run {installer()} again"
        text = f"TASlation could not start.\n\n{type(e).__name__}: {e}\n\n{remedy}."
        _complain(text, details=True)
        if _started_without_terminal():  # (Linux, macOS: TASlation.sh's start; stderr may be nobody's)
            _show_in_a_box(text)
        return 1


def _progress(msg: str) -> None:
    print("  " + msg, file=sys.stderr, flush=True)


COMMANDS = {
    "gui": _gui,
    "windows": cmd_windows,
    "doctor": cmd_doctor,
    "notice": cmd_notice,
    "translate": cmd_translate,
    "read": cmd_read,
    "cache": cmd_cache, "review": cmd_review,
    "annotations": cmd_annotations,
    "glossary": cmd_glossary,
    "audit": cmd_audit,
}


def main(argv: list[str] | None = None) -> int:
    _utf8_console()
    threads.quick_switch()  # (every command: a reader's many small steps beside a thread busy in Python)
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        args.command = "gui"
        args.window = None
        args.book = args.series = args.volume = None
        args.auto = True
        args.window_options = None
        args.role = None
    try:
        settings = load_settings(args)
    except ConfigError as e:
        _complain(f"config error: {e}")
        return 2
    if args.command == "gui":  # <state dir>/log.txt: what went wrong and on what, never what is read
        errorlog.setup(settings)
    from . import bookname, mpscheck, torchdev, viewerparts

    viewerparts.use(settings.state_dir)  # what was learned of the viewers on this computer (`_book_name`)
    bookname.use(settings.state_dir)  # the books whose two fields the reader split unlike the parser
    torchdev.use(settings)  # intel_gpu, amd_gpu: the experimental GPUs allowed, or not (nothing is asked of torch here)
    # this Mac's checks of LaMa and the layout model on Apple silicon's GPU: where they are remembered and where the
    # models are (nothing is read here; asked on a Mac with Apple silicon alone, at the start's judgement)
    mpscheck.use(settings)
    # Nothing but the loopback port of the translation engine TASlation starts, from here on (none until it has one:
    # `netguard.follow_port`).
    netguard.install()
    try:
        _protect_at_start(args, settings)
        if (args.command in TRANSLATING_COMMANDS and args.language and getattr(args, "translator", "ollama") == "ollama"
                and not getattr(args, "no_translate", False) and not ensure_translator(settings, settings.target_language)):
            return 1
        return COMMANDS[args.command](args, settings)
    except netguard.NetworkBlocked as e:
        _complain(f"\n{e}\nThis should never happen in normal use; please report it.")
        return 3
    except KeyboardInterrupt:
        return 130
    finally:
        _finish_engine(args.command)


def _finish_engine(command: str) -> None:
    """The command ends (Ctrl+C included): the translation engine it started stopped when no other TASlation uses it
    (`llama_server.finish_all`), said on stderr; the window's end is in its log. Never raises."""
    from .llama_server import finish_all

    try:
        said = finish_all()
    except KeyboardInterrupt:  # (a second Ctrl+C: the interpreter's exit tries again)
        return
    if command != "gui":
        for line in said:
            _note(line)
