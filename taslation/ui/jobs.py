"""The worker thread and its jobs (`_job_*`: every heavy step runs there; Tk only draws), the events they post and
how the window takes them (`_handle_event`), and the requests - Translate (F5), a page Auto found - which wait
while the models load or a job runs (`_queue`, `_run_queued`).

Around them:

* the translation engine (`taslation.llama_server`: a llama.cpp server TASlation starts for the one model it serves,
  `translate.models.engine_for`) started when a page needs its model, and again when a request finds it gone
  (`_revive_engine`) or gets no answer (`_restart_engine`); what stands in the way is on the banner (`health.check`:
  not installed, not started), with Start translator again (`restart_translator`). The engine the window started is
  stopped once the window has closed (`run_app`: `llama_server.finish_all`), unless another TASlation still uses it.
  A GPU the engine could not use is said once, in the status line, and the banner's line on the processor comes
  (`_model_status`: ``ollama.gpu_unusable``); where that is the graphics driver's matter (`llama_server.driver_fault`)
  a dialog says it instead of the status line, once a session (`_tell_driver`, `ui.dialogs.gpu_driver`);
* the model in memory only while pages need it (`taslation.translate.chat`): its engine started at the start, while
  the OCR model loads (``load_model_at_start``: `_load_at_start`, which says nothing), or else by the first page that
  needs it, which the status line and the badge say (`_model_status`); the window's close stops it
  (`_release_model`);
* the setup checks: `health.check` at the start and, while a problem stands, every `HEALTH_RECHECK_MS` in a thread
  of their own (never on the Tk thread); the setup banner shows what they find and loses a line by itself once it is
  fixed (`_set_health`);
* the start of a book (`_begin_book`, from Auto's first page of a book whose Book box names no book): the start
  dialog asks for the book's name;
* the book's name: a Book box that names no book (`bookid.generic_book_name`: a viewer's name, a browser, nothing) never
  reaches a store - `_ensure_cache` opens none for it, and F5, Series dictionary... and Book settings... ask for the
  name first (`_ask_name`); the start dialog offers the books whose caches hold the page on screen
  (`bookid.recognise`, looked for in the worker: `_recognise_then`; the dialog opens once they are known), and the
  colophon of the book, found on a page with no text to translate (`_look_for_colophon`), offers its name once
  (`_offer_colophon`; with files kept under the book's name, Use renames them: `_plan_rename`, where the book's
  series sheet says otherwise than the sheet of the new name's series the review asks first, `RenameReviewDialog`,
  then `_rename_book`) and leaves its details in the cache's header; a name given is the one spelling its Series and
  Volume make, or the older one a cache of the same book is kept under (`book_fields.kept_name`), and a book kept
  under an older spelling is offered once a session to be renamed to the one spelling, the same way
  (`book_fields.offer_standard_name`);
* a page translation that Stop and Esc cancel (`Pipeline.process(cancel=...)`; nothing of it is cached), that a new
  page Auto sees meanwhile cancels and replaces (`_watch_page`), and whose silent model turns the badge to say so
  (``on_slow``);
* a book's stores whose file exists but cannot be opened now (locked, no permission, another book's): said in the
  status line, and the page that needed them reads nothing (`_ensure_cache`)."""

from __future__ import annotations

import collections
import itertools
import logging
import queue
import threading
import time
import tkinter as tk
from contextlib import nullcontext
from pathlib import Path
from typing import Any, Callable, NamedTuple

import numpy as np
from PIL import Image

from .. import health, linememo, viewerparts
from ..frames import frames_differ, thumbnail
from ..bookid import generic_book_name, identity_of, recognise, same_book_name
from ..cache import CacheStore, language_key
from ..capture import CaptureError, frames_anew, is_black
from ..colophon import MAX_READS as COLOPHON_READS
from ..colophon import Colophon, find_colophon
from ..colophon import precheck as colophon_precheck
from ..i18n import _, load_ui_table, save_ui_entry
from ..messages import Cancelled, Message, message_of
from ..name_variants import PageLines, find_variants
from ..notes import is_temporary_name, sheet_key
from ..backlog import (drop_backlog, go_on_after_silence, holds_warming, in_step as in_backlog_step, pause_backlog,
                       reading_event, tick as backlog_tick, tracking_for)
from ..pipeline import keeps_answered, turn_away
from . import area, name_check, refine, status_slot, updates
from .constants import EVENTS_BUSY_MS, EVENTS_IDLE_MS, QUEUE_RANK, READY, VIEWER_BLACK, VIEWER_LOADING
from .dialogs import caches as boxes
from .dialogs.rename_review import RenameReviewDialog
from .dialogs.review import review_rows
from .book_fields import kept_name, offer_standard_name
from .dialogs.start import ColophonOffer, StandardNameOffer, StartDialog
from .trouble import DOWN_CODES, cpu_page_seconds, engine_compute
from .turnfollow import pump as turns_pump
from .progress import LOADING, SLOW, Filling, asks_model, code_of, progress_line, reads_page, rendered

LOG = logging.getLogger(__name__)

HEALTH_RECHECK_MS = 10_000  # while a setup problem stands, it is looked at again this often
# the start's dialog on the GPU's memory and the book's name wait for each other, and that dialog for the viewer
# chooser, looked at again so often (`JobsMixin._show_gpu_short`, `_ask_book`)
GPU_HOLD_MS = 200
GPU_CLOSED_S = 0.5  # the start waiting for that dialog's answer looks so often whether the window closed meanwhile
# what a request without an answer says (`ChatTranslator`'s rule), in the status line (`JobsMixin._model_status`)
NO_ANSWER_CODES = frozenset({"ollama.no_answer", "ollama.restarting", "ollama.not_answering"})
# ui.json: how many saved files this Windows user cannot open here the window last said in a box ("not_here"), so
# that the box comes again only when that number changes (`JobsMixin._tell_not_here`)
SAVED_FILES = "saved_files"


class Recognition(NamedTuple):
    """What recognising the book on screen needs (`JobsMixin._recognition`, taken on the Tk thread; the worker reads
    it in `recognised_books`)."""

    cached: bool  # the cache is on: the caches are looked at
    store: CacheStore
    language: str  # the target language read in
    colophon: Colophon | None  # the colophon found on a page of this book under its generic name
    frames: tuple[Any, ...]  # the captures to fingerprint, each once
    areas: list[tuple[int, int, int, int]]  # the capture areas to fingerprint them in (`bookid.page_groups` adds more)


class Recognising:
    """The start dialog while the book on screen is being recognised in the worker (`JobsMixin._recognise_then`): a
    dialog of the start asks already, and the start's next page waits for it; the dialog itself opens once the
    books are known."""


def recognised_books(request: Recognition) -> tuple[list[str], str]:
    """The books *request* finds, and how: the one book whose cache header has the colophon's ISBN ("colophon");
    else the books whose caches hold a page of *request*'s frames (`bookid.recognise`, best first: "recognised", or
    "several"), those with the colophon's ISBN first; ([], "") for none. The heavy part of recognising a book (the
    frames fingerprinted in every area, every cache's pages looked through), safe in the worker: it reads only
    *request* and the caches' files (`CacheStore.identities`). A store that cannot be read recognises nothing."""
    found = request.colophon
    try:
        by_isbn = [m.book for m in recognise(request.store, [], request.language, isbn=found.isbn)] \
            if found is not None and found.isbn else []
        if len(by_isbn) == 1:
            return by_isbn, "colophon"
        names = by_isbn or [m.book for m in recognise(request.store, list(request.frames), request.language,
                                                      margins=request.areas)]
    except Exception:  # noqa: BLE001 - a store that cannot be read recognises nothing; the name is typed
        names = []
    if not names:
        return [], ""
    return names, ("several" if len(names) > 1 else "recognised")


def keep_page_names(window: Any, result: Any, book: str, model: str, language: str) -> None:
    """After a page read page by page (`JobsMixin._job_translate`), in the worker once the page is on its way: the lines
    read on it in this session (a page drawn from the cache alone has no Japanese to look at, which is never stored)
    kept for the session's name check (`name_variants.PageLines`, *window*'s ``_page_lines``: in memory only, never
    written, at most `PAGE_LINES_MAX`, for one book, model and language at a time), their texts as the cache holds them
    now; when the page brought a line new or changed, the names all of them render in more than one way go to the
    window (``page_names``, with the lines without their Japanese), which offers a name once
    (`name_check.keep_page_found`). Nothing is said or logged; a failure here leaves the page as it is."""
    pipeline = getattr(window, "pipeline", None)
    if pipeline is None or getattr(pipeline, "cache", None) is None:
        return
    memo = getattr(window, "_page_lines", None)
    if memo is None:
        memo = window._page_lines = PageLines()
    try:
        if not memo.add((book, model, language), pipeline.page_lines(result)):
            return
        memo.retext(pipeline.stored_text())
        lines = memo.lines()
        found = find_variants(lines, pipeline.check_sheet())
    except Exception:  # noqa: BLE001 - the name check is an offer: the page is shown already
        return
    if found:
        window._post("page_names", book=book, language=language or "English", variants=found,
                     lines=[line._replace(source="") for line in lines])


def next_job(window: Any) -> Callable[[], None]:
    """*window*'s worker's next job (`JobsMixin._worker_loop`). A page job kept for now (`Pipeline.decide_kept`: its
    stores put back still, should a sharper picture of its page come) is decided before it - but for the backlog's
    read in its hold (`_read_in_hold`) -, and once its time is up while none comes."""
    while True:
        pipeline = getattr(window, "pipeline", None)
        left = pipeline.kept_open_left() if hasattr(pipeline, "kept_open_left") else None
        try:
            job = window._jobs.get() if left is None else window._jobs.get(timeout=left)
        except queue.Empty:
            job = None
        pipeline = getattr(window, "pipeline", None)  # (made by the first job)
        stop = getattr(pipeline, "stop_warm", None)
        if job is not None and stop is not None:
            stop()  # (the warming while the reader read sends nothing more; the job does not wait for it)
        if hasattr(pipeline, "decide_kept") and not _read_in_hold(pipeline, job):
            pipeline.decide_kept()
        if job is not None:
            return job


def _read_in_hold(pipeline: Any, job: Any) -> bool:
    """Whether *job* is the backlog's read in the hold of a page job kept for now (`backlog.Backlog.tick`: a read
    changes nothing a take-back puts back) while that hold's time is not up: that job is left undecided for it."""
    if not getattr(job, "in_hold", False):
        return False
    left = pipeline.kept_open_left() if hasattr(pipeline, "kept_open_left") else None
    return left is not None and left > 0.0


JOBS_KEPT = 8  # the newest page jobs' times kept for a report (`job_times`)


def job_times(window: Any) -> list[dict[str, Any]]:
    """The newest page jobs of *window* (JOBS_KEPT, the oldest first), each when it began and its steps came
    (monotonic s): "start" (`JobsMixin._start_translate`), "first_request" (the first request to the translator),
    "first_lettered" (the first line on the page), "finished" (its page shown) or "cancelled" with "why" ("page": a
    new page; "stop"), and "frame" (the id of the frame it read). Numbers only, for a report (`ui.report`)."""
    return [dict(job) for job in (window.__dict__.get("_job_times") or ())]


def _job_began(window: Any, image: Any, early: bool) -> None:
    jobs = window.__dict__.get("_job_times")
    if jobs is None:
        jobs = window.__dict__["_job_times"] = collections.deque(maxlen=JOBS_KEPT)
    jobs.append({"start": time.monotonic(), "frame": id(image), "early": bool(early)})


def _log_page(result: Any) -> None:
    """A finished page's head sentence in English, for the log (`pipeline.summary`: its lines translated and the
    seconds they took, or from earlier translations, its lines worth a look): the right pane says no more than its
    state, and the person who sends a log in says how the pages went. Counts alone: nothing of the page's words."""
    try:
        from ..pipeline import summary

        LOG.info("the page: %s", summary(result))
    except Exception:  # noqa: BLE001 - (a page as the tests make it)
        LOG.debug("the page's line could not be logged", exc_info=True)


def _job_mark(window: Any, step: str, **facts: Any) -> None:
    """The newest page job's *step* (its first time only), unless it has ended."""
    jobs = window.__dict__.get("_job_times")
    if not jobs:
        return
    job = jobs[-1]
    if "finished" in job or "cancelled" in job or step in job:
        return
    job[step] = time.monotonic()
    job.update(facts)


def job_news(window: Any, data: dict[str, Any]) -> None:
    """(a page job's "result" or "page_cancelled", on the Tk thread) What *window*'s live view keeps of it: the page
    units it stored anew (`LiveViewMixin._page_stored`), and a page started early whose frame was never confirmed
    (*discarded*: `LiveViewMixin._early_gone`)."""
    stored = getattr(window, "_page_stored", None)
    if stored is not None:
        stored(data)
    gone = getattr(window, "_early_gone", None)
    if data.get("discarded") and gone is not None:
        gone(data)


def pump_soon(window: Any) -> None:
    """A job has started: *window*'s worker events are looked at EVENTS_BUSY_MS from now, not at the idle pace
    (`JobsMixin._poll_events`)."""
    job = getattr(window, "_events_job", None)
    if job is None:
        return
    try:
        window.after_cancel(job)
    except tk.TclError:
        pass
    window._events_job = window.after(EVENTS_BUSY_MS, window._poll_events)


def prepare_layout_code(settings: Any) -> threading.Thread | None:
    """At the window's start, while the OCR model loads: the layout model's code imported on a thread of its own when
    *settings* use the model (`pipeline.layout_wanted`; `layout.prepare`: nothing is loaded, no GPU memory taken), so
    that a page turned as the window becomes ready does not wait for that import in its detection, where no cancel
    reaches it: 4.4 s of the 5.2 s such a page waited on the stand-in viewer, its first bubble 7.1 s after the turn, and
    a frame dropped meanwhile kept the worker from the next one as long. The weights load with the other models once
    the pipeline is there (`JobsMixin._warm_page_models`), or in the first page that needs the model. The thread."""
    def run() -> None:
        try:
            from ..detect import layout
            from ..pipeline import layout_wanted

            if layout_wanted(settings):
                layout.prepare()
        except Exception:  # noqa: BLE001 - only a matter of speed: the first page imports it
            pass

    thread = threading.Thread(target=run, name="taslation-layout-code", daemon=True)
    thread.start()
    return thread


def load_readers(settings: Any, placed: threading.Event | None = None) -> Callable[[], tuple[Any, BaseException | None]]:
    """The OCR model of *settings* loaded in a thread of its own, put where the session's plan has it once *placed* is
    set (`place_with`, *settings* the window's own: the judgement at the start, `JobsMixin._judge_gpu`), and one crop
    read by each of its readers there (`first_reads`); what is returned waits for that, and gives the readers (None
    when they did not load) and what their load raised. Loaded once, for the window's start (`JobsMixin._job_init`),
    which waits for it before the pipeline is made - and so does every job after the start, a page asked for early
    among them."""
    from ..ocr import Readers
    from ..ocr.readers import place_with

    done: list[tuple[Any, BaseException | None]] = []

    def load() -> None:
        try:
            ocr = Readers(settings.models_dir, settings.ocr_threads)
            if placed is not None:
                placed.wait()
            ocr = place_with(ocr, settings)
        except BaseException as e:  # noqa: BLE001 - the start says it as it always did
            done.append((None, e))
            return
        first_reads(ocr)
        done.append((ocr, None))

    thread = threading.Thread(target=load, name="taslation-load-ocr", daemon=True)
    thread.start()

    def wait() -> tuple[Any, BaseException | None]:
        thread.join()
        return done[0] if done else (None, None)

    return wait


def loads_at_start(settings: Any) -> bool:
    """Whether the window loads the translation model at its start (``load_model_at_start``, `JobsMixin._load_at_start`):
    the setting on, and an ``translator_keep_alive`` that neither unloads it after every request (nothing loaded ahead
    would stay) nor keeps it for good (that one is loaded at the start already, before the OCR model, as ever)."""
    from ..translate.chat import never_unloads, unloads_at_once

    keep = getattr(settings, "translator_keep_alive", "5m")
    try:
        return bool(getattr(settings, "load_model_at_start", False)) and not (unloads_at_once(keep) or never_unloads(keep))
    except ValueError:  # (a keep_alive the settings refuse: the first page says what is wrong)
        return False


def driver_fault_found() -> tuple[str, str] | None:
    """(in the thread of the request that found it, never Tk's) The GPU the engine could not use this session for a
    matter of the graphics driver (`llama_server.driver_fault` of `llama_server.gpu_unusable`): (the engine's reason,
    the driver's version - `devices.nvml_driver_version`, NVIDIA's driver library asked once a session, "" where it
    does not say); None for any other reason, or none (the status line's sentence then, as before)."""
    from .. import devices, llama_server

    reason = llama_server.gpu_unusable()
    if not llama_server.driver_fault(reason):
        return None
    try:
        version = devices.nvml_driver_version()
    except Exception:  # noqa: BLE001 - the dialog then says no version
        version = ""
    return str(reason), version


def first_reads(ocr: Any) -> None:
    """One small crop (a stroke on white, made here) read by each of *ocr*'s readers, what they read thrown away: a
    reader's first read takes longer than the next ones (torch readies itself then), and the first page's crops are
    not it now. A read changes nothing of what the next ones read. What goes wrong is left for the first page to
    meet."""
    crop = Image.new("RGB", (32, 32), "white")
    crop.paste((0, 0, 0), (12, 6, 20, 26))
    for name in ("charspot", "_nar", "_cpt"):  # (the readers `ocr.Readers` asks: charspot, and the two beside it)
        read = getattr(getattr(ocr, name, None), "read", None)
        if read is None:
            continue
        try:
            read(crop)
        except Exception:  # noqa: BLE001 - the first page reads as ever
            LOG.debug("a first read of %s failed", name.strip("_"))


def open_stores(window: Any, book: str, model: str, language: str) -> tuple[Any, Any, Any]:
    """*window*'s files of *book*: its cache, its marks and its series sheet (`JobsMixin._ensure_cache`, which opens
    them again once the session saves nothing). A function, not a method of the window, so that a window made of the
    single methods it is tested with opens them as the real one does."""
    cache = window.store.open(book, model, language)
    annotations = window.annotation_store.open(book)
    glossary = window.glossary_store.open(sheet_key(window.glossary_store, book), language)
    return cache, annotations, glossary


class JobsMixin:
    """The worker, its events and the requests. A part of `app.App` (no `__init__`: the state it uses is made by
    `App.__init__` and `_init_flow_state`; the other parts are reached through ``self``)."""

    def _init_flow_state(self) -> None:
        """The state of the setup checks, a book's start, the band and a page translation that can be cancelled (made
        by `App.__init__`, and by a test's stand-in)."""
        self._before_loading: Any = None  # what the page was doing when the translation engine began to start
        self._start_load: threading.Thread | None = None  # the model's load at the start (`_load_at_start`)
        self._start_load_cancel = threading.Event()  # ends that load (the window closes)
        self._models_loading = False  # what loads at the start is under way ("Loading the models...": `_watch_loads`)
        self._gpu_dialog: Any = None  # the start's dialog on the GPU's memory, while it is open (`_show_gpu_short`)
        self._gpu_held: Any = None  # ... its answer while it waits for the chooser or the book's name to be answered
        self._driver_dialog: Any = None  # the dialog on a driver the engine could not use, while open (`_tell_driver`)
        self._driver_held: Any = None  # ... what it says while it waits for the chooser or the book's name
        self._driver_told = False  # ... it came (or waits to come) in this session: once a session
        self._health: list[Any] = []  # the setup's problems and notices on show (health.check's Messages)
        self._health_after: str | None = None  # the next look at them while one stands
        self._health_checking = False  # a check runs (in a thread of its own)
        self._ocr_loading = False  # the OCR model, missing at the start and there now, is loaded
        self._ocr_failed = False  # the OCR model is there and could not be loaded: not tried again by itself
        self._check_ids = itertools.count(1)  # the books being recognised, by their tokens
        # books being recognised in the worker (`_recognise_then`) -> what was asked and what follows
        self._recognising: dict[int, tuple[Recognition, Callable[[list[str], str], None]]] = {}
        self._start_pending: tuple[Image.Image, np.ndarray | None] | None = None  # a book's start is under way
        self._start_dialog: Any = None  # the start dialog on show (a book's start, or a name asked for: `_ask_name`)
        self._start_first: Image.Image | None = None  # the frame a book's start began with (the later one waits)
        self._start_waits = False  # a book's start waits for the name being asked for
        self._colophon_found: tuple[str, str, str, Colophon] | None = None  # (book, model, language, colophon) to offer
        self._colophon_asked: set[str] = set()  # books whose colophon's name was offered (or said) this session
        self._standard_asked: set[str] = set()  # books under an older spelling offered the one spelling this session
        self._colophon_reads: dict[str, int] = {}  # book -> its pages read in full as a colophon this session (worker)
        self._page_cancel: threading.Event | None = None  # the page translation that runs (Stop cancels it)
        self._cancel_why = ""  # "stop" or "page": why it was cancelled
        # the gate of a page started before its frame settled (`pipeline.PageGate`, `ui.live`'s early start): the one
        # the next `_start_translate` takes, and the running job's
        self._early_gate: Any = None
        self._page_gate: Any = None
        self._watch_due = 0.0  # when Auto looks at the viewer again while a page is translated ...
        self._watch_candidate: np.ndarray | None = None  # ... and the new page it saw last time
        self._job_area: np.ndarray | None = None  # the capture area's thumbnail of the frame being translated
        self._slow_before: Any = None  # the stage before the model was found slow
        self._busy_signs = False  # the title and the bar say busy (only after BUSY_SIGNS_S)
        self._band: dict[str, Any] | None = None  # what the band shows (None: nothing)
        # the lines of the pages read one by one, for the name check (the worker's; in memory only: `keep_page_names`)
        self._page_lines = PageLines()
        # (book, language, name) offered as rendered in more than one way this session, by the pages read
        self._names_offered: set[tuple[str, str, str]] = set()

    # ------------------------------------------------------------------ worker
    def _post(self, kind: str, **data: Any) -> None:
        self._events.put((kind, data))

    def _worker_loop(self) -> None:
        while True:
            job = next_job(self)
            try:
                job()
            except Cancelled:
                pass  # a stop, not a failure: the job has told the window
            except Exception as e:  # noqa: BLE001 - surface anything unexpected in the UI
                carried = getattr(e, "message", None)
                if isinstance(carried, Message):
                    self._post("error", message=carried)
                else:
                    LOG.exception("a job of the window failed")  # (the reader gets what to do; the log what happened)
                    self._post("error", text=_("Something went wrong on this page. Press Translate to try again; if it repeats, restart TASlation."))
            finally:
                self._post("idle")

    def _check_setup(self) -> tuple[list[Message], list[str]]:
        """`health.check` of the settings and the ids of the translation models whose files are installed
        (`translate.models.installed_ids`): the disk alone, nothing started or asked."""
        from ..translate.models import installed_ids

        s = self.settings
        problems = health.check(s, language=getattr(self, "_check_language", "") or None)
        return problems, installed_ids(s.models_dir)

    def _engine(self) -> Any:
        """The translation engine of the window's settings (`translate.models.engine_for`: one for the process, the
        one every translator the window makes is served by)."""
        from ..translate.models import engine_for

        return engine_for(self.settings)

    def _revive_engine(self, cancel: threading.Event | None = None) -> bool:
        """A request found the engine's server gone (`ChatTranslator.revive`, in the thread of the request): it is
        started again (`Engine.revive`: one try a minute at most after a failed one). Whether it answers again; when it
        does not, the setup is checked again (the banner says so from now on), and what asked fails as it always
        did."""
        if self._engine().revive(cancel):
            return True
        self._check_in_background()
        return False

    def _restart_engine(self, cancel: threading.Event | None = None,
                        on_restarting: Callable[[], Any] | None = None) -> bool | None:
        """A request got no answer twice, or the server was silent (`ChatTranslator.restart`, in the thread of the
        request): the engine's server is stopped and started again (`Engine.restart`: at most once in ten minutes,
        *on_restarting* called once it is under way; None when it serves nothing). Whether it answers again; when it
        was not started again, or did not come back, the setup is checked again (the banner)."""
        done = self._engine().restart(cancel, on_restarting)
        if done is False:
            self._check_in_background()
        return done

    def restart_translator(self) -> None:
        """The banner's Start translator again: the engine made to serve the translator's model now (its
        `ensure_loaded`, quietly: `Engine.serve` starts it whatever the gap between the window's own tries), in a
        thread of its own; the setup is checked again after it, and the status line says how it went
        ("translator_restarted")."""
        if getattr(self, "_restarting", False):
            return
        self._restarting = True
        self.say("Starting the translation program...")
        translator = getattr(self, "translator", None)

        def run() -> None:
            from ..translate import TranslationError

            failed = None
            try:
                ensure = getattr(translator, "ensure_loaded", None)
                if callable(ensure):
                    ensure(quiet=True)
            except TranslationError as e:  # said; the banner stays
                failed = e.message
            except Cancelled:
                pass
            except Exception as e:  # noqa: BLE001 - said; the banner stays
                failed = message_of(f"{type(e).__name__}: {e}")
            self._post("translator_restarted", message=failed)
            self._check_in_background()

        threading.Thread(target=run, name="taslation-start-engine", daemon=True).start()

    def _job_init(self) -> None:
        """The start, behind the viewer chooser (on the screen at the window's first tick: `see_menu.chooser_tick`;
        the person chooses the viewer, and is asked the book's name, while all of this runs): the right pane says
        "Loading the models..." from the first moment until all of it is loaded (`_watch_loads`). The OCR model loads
        in a thread of its own (`load_readers`) while, in this order, the setup is checked (the banner from the start
        on: the disk alone) and the GPU's
        memory is judged for everything TASlation puts there (`_judge_gpu`: short, the start asks first - once the
        chooser and the book's name are answered, `_show_gpu_short`). Then everything loads where the judgement put
        it, the window usable all the while: the start waits for the OCR model, says what went wrong with it as ever,
        and makes the pipeline (the window is ready: a page asked for meanwhile is read now, `_run_queued`); the
        translation model, when its file is installed (``load_model_at_start``, on by default: `_load_at_start`, the
        engine started for it; with the setting off it is left for the first page that needs it,
        `ChatTranslator.ensure_loaded`, its room
        counted all the same), and the page models (`_warm_page_models`) load on threads of their own. An
        ``translator_keep_alive`` that keeps the model for good loads it here, and once ready the status line says what
        loaded where; one that unloads it after every request loads nothing ahead. Quit at the GPU's dialog, or the
        window closed before the judgement was made (Quit in the chooser): nothing loads after it."""
        from ..ocr import ModelNotInstalled
        from ..pipeline import Pipeline
        from ..translate import TranslationError
        from ..translate.chat import loaded_message, never_unloads
        from ..translate.models import choose, make_translator

        s = self.settings
        closed = getattr(self, "_start_load_cancel", None) or threading.Event()  # (set as the window closes)
        self._post("models_loading", on=True)  # (the right pane says so while the chooser is on the screen)
        placed = threading.Event()  # the judgement is made: the readers go where it put them (`load_readers`)
        readers = load_readers(s, placed)
        prepare_layout_code(s)  # (beside the OCR model's load: the CPU's work alone)
        going = True
        try:
            problems, models = self._check_setup()  # the setup banner from the start on (nothing is loaded for it)
            self._post("health", problems=problems)
            going = not closed.is_set() and self._judge_gpu()
        finally:
            placed.set()
        if not going or closed.is_set():  # Quit at the GPU's dialog or in the chooser: the window closes, nothing loads
            self._post("models_loading", on=False)
            return
        # the model the target language needs (or Qwen for a PLaMo not installed yet: `translate.models.choose`); the
        # translator follows the language from here on (`_use_model`)
        chosen = choose(s.translator_model, s.target_language, models)
        self.translator = make_translator(s, chosen.name)
        self.translator.revive = self._revive_engine
        self.translator.restart = self._restart_engine
        self.translator.on_status = self._translator_status
        loaded: list[Message] = []  # what loaded where: said once, when the window is ready
        model = chosen.name if chosen.name in models else None
        if model and never_unloads(s.translator_keep_alive):
            self._post("status", key="Getting the translator ready...")
            try:  # (an engine another TASlation keeps serving the model for good is only looked at)
                kept = self.translator.has_loaded(model, for_good=True)
                loaded.append(loaded_message(model, 0.0 if kept else self.translator.warm_up(model)))
            except TranslationError:
                pass  # the first page's request loads it, or says what is wrong
        elif model and loads_at_start(s):
            self._load_at_start()
        self._post("status", key="Getting the Japanese reader ready (the first time takes a few seconds)...")
        ocr, error = readers()
        if error is not None and not isinstance(error, Exception):
            raise error  # (what is no error of the load's, as it always went)
        if isinstance(error, ModelNotInstalled):
            self._post("error", message=message_of(error, "ocr.error"))
        elif error is not None:  # said; the window starts all the same, as without the model
            self._ocr_failed = True
            self._post("error", message=message_of(f"{type(error).__name__}: {error}", "ocr.error"), cached_note=True)
        self.pipeline = Pipeline(s, ocr=ocr, translator=self.translator)
        # (the page's models on a GPU through ggml, once their checks passed behind the start: made anew by the worker)
        self.pipeline.page_models_passed = lambda: self._jobs.put(self._job_settings_changed)
        self._warm_page_models()
        self._watch_loads()
        if s.cache_enabled:
            try:  # the caches' fingerprints read once here, so that recognising a book later reads only what changed
                self.store.identities()
            except Exception:  # noqa: BLE001 - recognising then reads them itself
                pass
        self._post("models", models=models or [])
        self._post("ready", ocr=ocr is not None)
        self._tell_protection(loaded)  # (after ready: opening each protected file to count takes a moment)
        if not problems or not any(code_of(m) in DOWN_CODES for m in problems):
            self._post("compute", where=engine_compute(s))  # the translator on the processor: one line at the start
        if getattr(ocr, "missing", ()):
            loaded.append(Message("ocr.one_reader"))
        if health.page_models_missing(s):
            loaded.append(Message("layout.classical"))
        if loaded:
            self._post("status", text=self._loaded_line(loaded))

    def _tell_protection(self, loaded: list[Message]) -> None:
        """At the start, in the worker: what the window's start did to the saved files with text of a book still in
        plain text (``_protection``, `protect.migrate` in `App.__init__`), for the status line once the window is
        ready (*loaded*), counts only; then how many saved files this Windows user cannot open on this computer
        (`protect.survey`, each protected file opened: a few milliseconds for a cache of 200 pages), which the
        "not_here" event says in a box when that number is new (`_tell_not_here`)."""
        from .. import protect

        done = getattr(self, "_protection", None)
        if done is not None:
            if done.protected:
                loaded.append(Message("store.protected", files=done.protected))
            if done.plain or done.unreadable:
                loaded.append(Message("store.not_protected", files=done.plain + done.unreadable))
        if protect.held():  # (Linux, macOS: no secret store answered at the start - the banner says what that means)
            self._post("held")
            return
        if not protect.available():
            return
        try:
            found = protect.survey(self.settings.state_dir)
            told = load_ui_table(self.settings.state_dir, SAVED_FILES).get("not_here")
        except Exception as e:  # noqa: BLE001 - a store that opens such a file says so itself (`_watch_set_aside`)
            LOG.warning("the saved files could not be looked at: %s", type(e).__name__)
            return
        if found.not_here or told:  # (none now, and none said before: nothing to say or to forget)
            self._post("not_here", files=found.not_here)

    def _tell_not_here(self, files: int) -> None:
        """The saved files this Windows user cannot open on this computer (*files*, from `_tell_protection`): copied
        from another computer or another Windows user's folder, or damaged. Said in a box (`store.not_here`: what
        happened, that they are never written over, how to bring the translations here) when the number differs from
        the one said last (ui.json `SAVED_FILES`), so that the same files do not bring the box at every start; nothing
        when there are none."""
        state_dir = self.settings.state_dir
        try:
            told = load_ui_table(state_dir, SAVED_FILES).get("not_here", "0")
        except OSError:
            told = "0"
        if str(files) == told:
            return
        try:
            save_ui_entry(state_dir, SAVED_FILES, "not_here", str(files) if files else None)
        except OSError:  # (a state folder that cannot be written: the box comes again at the next start)
            pass
        if files:
            self._warn_unasked(rendered(Message("store.not_here", files=files)))

    def _watch_set_aside(self) -> None:
        """A store of this window set aside a file this Windows user cannot open here (`names.take_set_aside`: the
        book starts afresh, the file kept beside it under a new name): said in a box, once, with where it is kept."""
        from ..names import take_set_aside

        taken = take_set_aside()
        if taken:
            self._warn_unasked(rendered(Message("store.set_aside", path=", ".join(str(t.copy) for t in taken))))

    def _judge_gpu(self) -> bool:
        """(worker, at the start, before anything is loaded) The one judgement of the session (`ocr.place`): the
        card's capacity for everything the settings put on the GPU - nothing else is read of the card, neither its
        free memory nor what other programs hold there. Enough, or short with ``gpu_short`` "processor" (what does not
        fit goes to the processor), or short with nothing that could go: settled as it is. Short otherwise: the window
        asks once (the "gpu_short" event, `ui.dialogs.gpu_short`) and this waits for the answer - Start on the
        processor settles the plan that sends what does not fit there (said in numbers too; and, with Do not ask again
        on this computer ticked, ``gpu_short`` "processor" is kept in the settings), Quit closes the window. There is
        no second look: the same card with the same settings is short by the same. No NVIDIA GPU (NVML does not
        answer): nothing is judged or asked. Each judgement is said in the log and the analysis log
        (`place.say_judgement`). Nothing is asked or started for it. Whether the start goes on. On an experimental
        GPU, the Intel GPU or the AMD GPU (`torchdev`: its memory in all is the capacity, `place.card_total`), what
        does not fit goes to the processor unasked, as with ``gpu_short`` "processor": the box is never shown for
        it. Where torch has no GPU and the OCR readers may use one through ggml (`place.vulkan`), that card is asked for
        here, in a helper process, and the readers are judged beside the translation model, the first to go to the
        processor and unasked. On a Mac with Apple silicon the capacity is the part of the computer's memory its GPU is
        counted at (`applegpu`), judged as an NVIDIA card's, and the box may come as there, its words true there too -
        on no Apple silicon Mac with the defaults: the smallest, 8 GB, is counted at most at 5,461 MiB against 3,450 for
        every part and the margin (4,610 with Qwen)."""
        from .. import torchdev
        from ..ocr import place

        s = self.settings
        choice = str(getattr(s, "gpu_short", "ask") or "ask")
        try:
            facts = place.gather(s)
            if facts is None:  # (no NVIDIA GPU: nothing judged, nothing asked)
                place.settle(place.Plan(why=place.NO_GPU))
                return True
            if torchdev.kind() in (torchdev.XPU, torchdev.ROCM):  # (Intel's or AMD's, asked by `gather`: never the box;
                choice = "processor"  # Apple silicon's GPU under torch, asked or not by now, is judged as NVIDIA's)
            needs = place.needs(s)
            plan = place.judge(facts, needs, choice)
            place.say_judgement(facts, needs, plan, choice)
        except Exception as e:  # noqa: BLE001 - nothing to judge on: as the settings say
            LOG.info("the GPU's room could not be judged at the start (%s)", type(e).__name__)
            place.settle(place.Plan(why=place.NO_GPU))
            return True
        if plan.asks:
            offer = place.judge(facts, needs, "processor")
            answer, remember = self._ask_gpu_short(plan.short, offer.cpu)
            if answer != "processor":  # (Quit, the box closed, the window closed)
                return False
            if remember:
                self._post("gpu_short_kept")
            plan = offer
            place.say_judgement(facts, needs, plan, "processor")
        place.settle(plan)
        return True

    def _ask_gpu_short(self, short: int, parts: tuple[str, ...]) -> tuple[str, bool]:
        """(worker) The start's dialog on the GPU's memory short by *short* MiB, *parts* the ones Start on the
        processor sends there: the "gpu_short" event, its answer waited for ("processor" or "quit"; the dialog gone
        without one, the window closed: "quit", also when it closes before the dialog came) and whether Do not ask
        again on this computer was ticked."""
        answered = threading.Event()
        reply: list[tuple[str, bool]] = []
        closed = getattr(self, "_start_load_cancel", None) or threading.Event()  # (set as the window closes)
        lock = threading.Lock()

        def answer(choice: str, remember: bool = False) -> None:
            with lock:
                if not answered.is_set():
                    reply.append((choice, remember))
                    answered.set()

        self._post("gpu_short", short=short, parts=parts, answer=answer)
        while not answered.wait(GPU_CLOSED_S):
            if closed.is_set():  # (the window closed before its dialog came: nothing is to come)
                answer("quit")
        return reply[0]

    def _gpu_waits(self) -> bool:
        """Whether the start's dialog on the GPU's memory waits before it comes (`_show_gpu_short`): while the viewer
        chooser is on the screen or comes there by itself (`see_menu.chooser_due`), and while the book's name is asked
        for, or about to be (``_start_dialog``: the books the page holds being recognised)."""
        from . import see_menu

        return see_menu.chooser_due(self) or getattr(self, "_start_dialog", None) is not None

    def _gpu_box_up(self) -> bool:
        """Whether the start's dialog on the GPU's memory (`_show_gpu_short`) or the one on the graphics driver
        (`_tell_driver`) is on the screen: the book's name waits for its answer (`_ask_book`, `_ask_name`), looked at
        again every GPU_HOLD_MS - never two of them together."""
        for dialog in (getattr(self, "_gpu_dialog", None), getattr(self, "_driver_dialog", None)):
            if dialog is None:
                continue
            try:
                if dialog.winfo_exists():
                    return True
            except (tk.TclError, AttributeError):
                pass
        return False

    def _show_gpu_short(self, short: int, parts: tuple[str, ...], answer: Callable[..., None],
                        held: bool = False) -> None:
        """The "gpu_short" event on the Tk thread: the start's dialog (`ui.dialogs.gpu_short.GpuShortDialog`), kept as
        ``_gpu_dialog`` while it is open (a tool answers it through it), the answer handed to *answer*; Quit closes the
        window. It never comes under the viewer chooser nor the book's name: while they are due or on the screen
        (`_gpu_waits`) it waits (``_gpu_held``, looked at again every GPU_HOLD_MS; the judgement and the loads wait
        with it), and comes alone once they are answered - as a box that comes by itself, once the viewer is chosen
        (`GpuShortDialog`: the keys stay with the viewer, a click gives them to it). The window closed meanwhile (Quit
        in the chooser) answers it Quit (`_release_model`). *held*: a look again."""
        from .dialogs.gpu_short import GpuShortDialog

        if held and self._gpu_held is not answer:
            return  # (answered meanwhile: the window closed)
        if self._gpu_waits():
            self._gpu_held = answer
            self.after(GPU_HOLD_MS, lambda: self._show_gpu_short(short, parts, answer, held=True))
            return
        self._gpu_held = None

        def done(choice: str, remember: bool) -> None:
            self._gpu_dialog = None
            answer(choice, remember)
            if choice == "quit":
                self.after(0, self._on_close)

        self._gpu_dialog = GpuShortDialog(self, short, parts, done)

    def _keep_gpu_short(self) -> None:
        """The "gpu_short_kept" event: Do not ask again on this computer was ticked - ``gpu_short`` "processor" kept
        in the settings file the window's settings were read from, as the Settings dialog saves it (the System page's
        box); settings read from no file write the state folder's (`config.settings_file`'s last place)."""
        from .. import config

        s = self.settings
        path = getattr(s, "config_path", None) or Path(s.state_dir) / config.CONFIG_FILENAME
        try:
            s.gpu_short = "processor"
            config.write_settings(path, {"gpu_short": "processor"})
        except Exception as e:  # noqa: BLE001 - the next start asks again, no more than that
            LOG.warning("the choice for a GPU that is short could not be kept (%s)", type(e).__name__)

    def _tell_driver(self, reason: str, version: str) -> bool:
        """(Tk thread, `_model_status`) The engine could not use the graphics card for a matter of the graphics driver
        (*reason*, `llama_server.driver_fault`; *version* the driver's, "" not known): its dialog
        (`ui.dialogs.gpu_driver.GpuDriverDialog`) once in the session, in place of the status line's sentence. It
        waits as the start's dialog on the GPU's memory does - never under the viewer chooser nor the book's name, nor
        beside that dialog (`_show_gpu_driver`). Whether it is said so (True also when it was, earlier in the
        session: nothing more is said)."""
        if getattr(self, "_driver_told", False):
            return True
        self._driver_told = True
        LOG.info("the graphics driver could not run the translation program's GPU build: the dialog says so")
        self._show_gpu_driver((str(reason), str(version or "")))
        return True

    def _show_gpu_driver(self, said: tuple[str, str], held: bool = False) -> None:
        """The dialog on the graphics driver (*said*: the reason and the driver's version), on the Tk thread, kept as
        ``_driver_dialog`` while it is open (a tool answers it through it). While the viewer chooser or the book's name
        is due or on the screen, or the start's dialog on the GPU's memory is (`_gpu_waits`, `_gpu_box_up`), it waits
        (``_driver_held``, looked at again every GPU_HOLD_MS) and comes alone once they are answered - as a box that
        comes by itself once the viewer is chosen (the keys stay with the viewer). Continue on the processor leaves
        everything as it is (the engine serves the model there already); Quit closes the window. The window closed
        meanwhile (`_release_model`) drops it. *held*: a look again."""
        from .dialogs.gpu_driver import GpuDriverDialog

        if held and getattr(self, "_driver_held", None) is not said:
            return  # (dropped meanwhile: the window closed)
        if self._gpu_waits() or self._gpu_box_up():
            self._driver_held = said
            self.after(GPU_HOLD_MS, lambda: self._show_gpu_driver(said, held=True))
            return
        self._driver_held = None

        def done(choice: str) -> None:
            self._driver_dialog = None
            if choice == "quit":
                self.after(0, self._on_close)

        self._driver_dialog = GpuDriverDialog(self, said[0], said[1], done)

    def _watch_loads(self) -> None:
        """(worker, at the start, the pipeline made) What loads at the start - the translation model's load at the
        start, the page models' warm-up - waited for on a thread of its own; the "models_loading" event with *on*
        False once all of it is over, however it ended (the status bar's "Loading the models..." goes)."""
        start_load = getattr(self, "_start_load", None)
        pipeline = getattr(self, "pipeline", None)
        warming = getattr(pipeline, "_warming", None)

        def run() -> None:
            for thread in (start_load, warming):
                if thread is not None:
                    thread.join()
            self._post("models_loading", on=False)

        threading.Thread(target=run, name="taslation-watch-loads", daemon=True).start()

    def _load_at_start(self) -> None:
        """(worker, at the start) The translation model loaded on a thread of its own while the OCR model loads
        (`loads_at_start`), its file installed, its engine started where the judgement at the start put it; nothing
        of it is said but a GPU the engine could not use (`ChatTranslator.ensure_loaded` *quiet*), and it goes as
        ``translator_keep_alive`` says, as after a page. It is the one load of the model: a page that needs the model
        meanwhile waits for it and says that it loads (`ensure_loaded`, one at a time). The page models load beside it
        (the judgement counted the model whole beside them). A load that fails says nothing: the first page that needs
        the model says what is wrong, as ever. The window's close ends it (`_release_model`)."""
        translator, cancel = self.translator, self._start_load_cancel

        def run() -> None:
            try:
                translator.ensure_loaded(cancel, quiet=True)
            except BaseException:  # noqa: BLE001 - the window closed, or a load that failed: a page says it
                pass

        self._start_load = threading.Thread(target=run, name="taslation-load-model", daemon=True)
        self._start_load.start()

    def _warm_page_models(self) -> None:
        """The page models (layout, erase) loaded ahead of the first page, where the session's plan has them, once the
        pipeline is there (`Pipeline.warm_page_models`: cheap, safe to repeat, returns at once; any thread): at the
        start, with the other models, and again after a change of what they are (a book's settings)."""
        pipeline = getattr(self, "pipeline", None)
        if pipeline is None:
            return
        try:
            pipeline.warm_page_models()
        except Exception:  # noqa: BLE001 - the first page loads them as ever
            pass

    def _loaded_line(self, messages: list[Message]) -> Callable[[], str]:
        """The status line that says what loaded where: *messages* in the window's language, then what the line said
        when the window became ready ("Ready...", a hint; taken at the first look, so that it stays, in the window's
        language after a switch too)."""
        from ..messages import JOINER

        before: list[Callable[[], str] | None] = []

        def line() -> str:
            if not before:
                before.append(self._status_render)
            head = JOINER.join(rendered(m) for m in messages)
            earlier = before[0]
            tail = earlier() if callable(earlier) else ""
            return f"{head}  {tail}" if tail else head

        return line

    # ------------------------------------------------------------------ the translation engine
    def _translator_status(self, message: Message) -> None:
        """(`ChatTranslator.on_status`, in the thread of the request) The "model_status" event; *behind* when the
        request is one of the backlog's (`backlog.in_step`): what it tells is then no page on show's. With a GPU the
        engine could not use (``ollama.gpu_unusable``) for a matter of the graphics driver, *driver*: the reason and
        the driver's version (`driver_fault_found`, read here, never on the Tk thread)."""
        data: dict[str, Any] = {"message": message, "behind": in_backlog_step()}
        if code_of(message) == "ollama.gpu_unusable":
            found = driver_fault_found()
            if found is not None:
                data["driver"] = found
        self._post("model_status", **data)

    def _model_status(self, message: Message, behind: bool = False, driver: tuple[str, str] | None = None) -> None:
        """What a start of the translation engine says (`ChatTranslator.on_status`, the "model_status" event), on the
        Tk thread: the start shows as the page's stage and hands back to the stage it interrupted; a GPU the engine
        could not use (``ollama.gpu_unusable``, said once in the session) is said in the status line (no box comes up
        over the book: `_warn_unasked`) - or, where that is the graphics driver's matter (*driver*: the reason and the
        driver's version, `_translator_status`), by the dialog on the driver instead (`_tell_driver`) -, and the
        banner's line on the processor comes ("compute"). A request without an answer (`ChatTranslator`'s rule: asked
        again, the server started again, or the sentence that it does not answer) is said in the status line; the
        page's own line comes back with its next step. What a request of the backlog's tells (*behind*: a page turned
        past, read on behind the reader) is said in the status line alone - never as the page on show's stage, badge or
        slot, nor in place of the stage a load interrupted."""
        code = code_of(message)
        if code == "ollama.gpu_unusable":
            if driver is None or not self._tell_driver(*driver):
                self.status(message)
            self._handle_event("compute", {"where": "cpu"})
            return
        if behind:
            self.status(message)
            return
        if code in NO_ANSWER_CODES:
            if code == "ollama.not_answering":
                self._before_loading = None  # (a load under way ended with it)
            self.status(message)
            return
        if code == "ollama.loading":
            self._before_loading = self._progress
            self._handle_event("progress", {"text": message})
        else:
            earlier, self._before_loading = self._before_loading, None
            if earlier:
                self._handle_event("progress", {"text": earlier})
            else:  # a request of its own (a dialog's), with no page's stage to go back to
                self._progress = ""
                self.status(message)

    def _release_model(self) -> None:
        """The window closes: a page being translated is cancelled, and the engine's server is stopped (the
        translator's `release`; a server another TASlation still uses is left to it). Takes a moment at most
        (`llama_server.STOP_WAIT_S` and `KILL_WAIT_S`); what is left is ended after the window has gone
        (`llama_server.finish_all`, `run_app`). The start's dialog on the GPU's memory, waiting for the viewer chooser
        (Quit there: `_show_gpu_short`), is answered Quit: nothing loads."""
        if self._page_cancel is not None:
            self._page_cancel.set()
        cancel = getattr(self, "_start_load_cancel", None)
        if cancel is not None:
            cancel.set()  # (a load at the start under way ends; what it loaded is released below)
        held, self._gpu_held = getattr(self, "_gpu_held", None), None
        if held is not None:
            held("quit", False)
        self._driver_held = None  # (the dialog on the graphics driver, waiting to come: it never comes)
        if self.pipeline is not None:
            self.pipeline.release_translator()

    def _job_load_ocr(self) -> None:
        """The OCR model was missing at the start and is there now: it is loaded for the pipeline. An "ocr_loaded"
        event says how that went, whatever went wrong."""
        from ..ocr import ModelNotInstalled, Readers
        from ..ocr.readers import place_with

        s = self.settings
        ocr = None
        error: Message | None = None
        try:
            self._post("status", key="Getting the Japanese reader ready (the first time takes a few seconds)...")
            ocr = place_with(Readers(s.models_dir, s.ocr_threads), s)
        except ModelNotInstalled as e:
            error = message_of(e, "ocr.error")
        except Exception as e:  # noqa: BLE001 - said in the status line; the window goes on without it
            error = message_of(f"{type(e).__name__}: {e}", "ocr.error")
            self._ocr_failed = True
        if ocr is not None and self.pipeline is not None:
            self.pipeline.ocr = ocr
        self._post("ocr_loaded", ok=ocr is not None, error=error)

    def _ensure_cache(self, book: str, model: str, language: str) -> bool:
        """The pipeline takes the book's stores (its cache, the reader's marks, the series sheet, the short lines its
        series' other volumes reuse: `linememo.series_lines`) when the book or the language has changed. False, and
        the status line says why, when one of them cannot be opened now (its file is locked or cannot be read, or
        holds another book's): the pipeline then has no cache, and the job that asked translates nothing."""
        language = language.strip() or "English"
        changed_language = language != self.settings.target_language
        self.settings.target_language = language
        self.translator.target_language = language
        if not self.settings.cache_enabled or not book:
            self.pipeline.set_cache(None)
            return True
        if generic_book_name(book):  # a name that names no book: nothing is read or kept under it (the page is
            self.pipeline.set_cache(None)  # still translated, and its name asked for at the start of the book)
            self.pipeline.set_annotations(None)
            self.pipeline.glossary, self.pipeline.glossary_text = None, ""
            return True
        current = self.pipeline.cache
        if current is not None and current.book != book:
            drop_backlog(self, "another book")
            forget = getattr(self.pipeline, "forget_shown", None)
            if forget is not None:
                forget()  # another book: this session's lettered pages and erases of the last one go
        if current is None or current.book != book or changed_language or current.language != language:
            from .. import protect

            try:
                try:
                    cache, annotations, glossary = open_stores(self, book, model, language)
                except protect.Unavailable as e:  # (Linux, macOS: no secret store answers - this session saves
                    if not self._hold_saving(str(e)):  # nothing, and each store starts an empty copy in memory)
                        raise
                    cache, annotations, glossary = open_stores(self, book, model, language)
            except OSError as e:  # a file that exists but cannot be opened now is never replaced: said, and left
                self.pipeline.set_cache(None)
                self._post("status", key="Could not open the files TASlation keeps for {book}: {error}. Nothing was translated; close what holds the file (another TASlation, a backup tool), then try again.",
                           values={"book": book, "error": str(e)})
                return False
            self.pipeline.set_cache(cache)
            # the lines its series (as the series sheet has it: `notes.sheet_key`) reuses
            self.pipeline.series_lines = linememo.series_lines(self.store, cache, sheets=self.glossary_store)
            self.pipeline.reset_context()
            self.pipeline.set_annotations(annotations)
            self.pipeline.glossary = glossary
            self.pipeline.glossary_text = glossary.format()
        return True

    def _job_translate(self, image: Image.Image, book: str, model: str, language: str, complete: bool = False,
                       cancel: threading.Event | None = None, again: Any = None, replace_edited: bool = False,
                       gate: Any = None) -> None:
        """The page *image* read and translated, in the worker. *again* (a page's `PageResult`): "Translate again",
        every line asked of the model (none reused: `linememo`), its cached translations forgotten first and put back
        when this translates nothing new: Stop, a new page, the engine down, a job that fails. They may be the reader's
        own, and no undo brings them back. The lines the person corrected (`CachedBubble.edited`) stay and are not
        asked for (`Pipeline.forget_page`'s *keep_edited*), unless *replace_edited*. A save that failed is said after
        the page (`Pipeline.save_error`). The page is shown first and saved right after (`Pipeline.saves_held`).

        *gate* (`pipeline.PageGate`): the page was started on a frame the viewer may still be drawing (`ui.live`'s
        early start). The model is asked nothing before the window has found the frame on show after the job asked
        (`PageGate.on_show`), and the page, shown as soon as it is done and its frame confirmed, is kept only then:
        what it stored is saved, its names checked, its colophon looked for and its next showing lettered. A frame
        dropped instead (it changed - its request in flight cancelled -, the follow ended), and a cancel before the
        confirmation, put back everything the job did (`Pipeline.page_on_show`): "page_cancelled" says so
        (*discarded*). The page units a job stored anew go to the window with its "result" or "page_cancelled"
        (*stored*), for a sharper picture of the page to come (`_take_retake`)."""
        held: list[Any] = []

        def saved() -> None:  # the page's cache save, held back while it was read, made now (`Pipeline.flush_saves`)
            flush = getattr(self.pipeline, "flush_saves", None)
            if flush is not None:
                flush()

        work: Any = None
        tracking: Any = None
        try:
            self._use_model(model, language)
            tracking = tracking_for(self, image, gate, again, replace_edited)  # (normal reading: `backlog`)
            if not self._ensure_cache(book, model, language):
                if gate is not None:
                    gate.close()  # (nothing read: the window takes the page as ever once its frame settles)
                return  # the status line says which file could not be opened
            if again is not None:
                held = self.pipeline.pages_of(again)
                self.pipeline.forget_page(again, keep_edited=not replace_edited)
            # (the page on show: the cache saved once it is shown, below; the model loaded while it is read)
            on_show = getattr(self.pipeline, "page_on_show", None)
            hold = on_show or getattr(self.pipeline, "saves_held", None)
            try:
                with (on_show(gate) if gate is not None and on_show is not None
                      else hold() if hold is not None else nullcontext()) as work:
                    if tracking is not None:
                        tracking.attach(work)

                    def told(kind: str, data: dict[str, Any]) -> None:
                        self._post(kind, **data)
                        if kind == "translated" and tracking is not None and not tracking.made:
                            tracking.lettered()  # (the first line on its way to the window: the page's picture now)

                    result = self.pipeline.process(image, progress=lambda m: self._post("progress", text=m),
                                                   complete=complete, events=told, cancel=cancel,
                                                   on_slow=lambda seconds: self._post("slow", seconds=seconds),
                                                   **({"reuse": False} if again is not None else {}))  # (again: all)
            except Cancelled:  # Stop, or a new page: nothing of this page reached the cache (but what a new page keeps)
                if tracking is not None:  # (turned past: caught by the backlog, or not; when: the analysis log's)
                    # (how the turn came, the following of the turns': its turned_past line's, `ui.turnfollow`)
                    tracking.turn_facts = dict(getattr(cancel, "turn_facts", None) or {})
                    tracking.cancelled(keeps_answered(cancel), work, at=getattr(cancel, "turned_at", None))
                self._post("page_cancelled", gate=gate, discarded=getattr(work, "kept", True) is False,
                           stored=list(getattr(work, "stored", None) or ()),
                           replaced=list(getattr(work, "replaced", None) or ()))
                return
            if held and not [r for r in result.translated if not r.from_cache]:  # nothing translated anew (a corrected
                # line that stayed is no new translation)
                self.pipeline.restore_pages(held)
                error = result.error
                # the page as it is kept: nothing was replaced (the job's render taken where it is made from the very
                # same, `Pipeline.kept_page`)
                kept = getattr(self.pipeline, "kept_page", None)
                result = kept(image) if kept is not None else self.pipeline.process(image, translate=False)
                result.error = error
            held = []
            self._post("result", result=result, gate=gate, stored=list(getattr(work, "stored", None) or ()),
                       replaced=list(getattr(work, "replaced", None) or ()))
            if work is not None and getattr(work, "waits", False) and not work.settle(cancel):
                # (shown, and never confirmed: nothing of it lasts)
                if tracking is not None:
                    tracking.cancelled(False, work)
                self._post("page_cancelled", gate=gate, discarded=True, result=result, stored=[])
                return
            if tracking is not None:
                tracking.finished(result)
            saved()  # (shown first, then saved: before anything else of this job, or another job)
            self._say_failed_save()
            self._look_for_colophon(image, result, book, model, language)
            keep_page_names(self, result, book, model, language)
            keep_shown = getattr(self.pipeline, "keep_shown", None)
            if keep_shown is not None and cancel is not None and result.cache_misses and not result.error:
                # (a page read afresh, on show: lettered as its next showing letters it, from the cache, and kept in
                # memory, so that showing is at once; a new page or Stop ends it, with the job's cancel)
                keep_shown(image, complete=complete, cancel=cancel)
        finally:
            if held:
                self.pipeline.restore_pages(held)
            forget = getattr(self.pipeline, "forget_render", None)
            if forget is not None:
                forget()  # (the job's render, kept for the lettering of the page after it: let go)
            if tracking is not None:
                tracking.over()  # (a failure too: what the backlog held for the page goes back to it)
            saved()  # (a save held back is never left to another job)
            self._post("translate_done")

    def _say_failed_save(self) -> None:
        """The status line says that a save failed, while the job that met it is still the latest news: a full disk
        or a held file in the words that say what to do, and files that could not be protected
        (`Pipeline.save_unprotected`: on Linux no secret store answered) in words of their own - nothing was written
        unprotected instead, and no disk space or closed file would help; the reason (`protect`'s) names what is
        missing. On Linux and macOS (no secret store answered, or it refused the save: a keyring not running, its
        prompt dismissed) the session saves nothing from then on (`_hold_saving`), and the banner says so once."""
        error = getattr(self.pipeline, "save_error", "")
        if error and getattr(self.pipeline, "save_unprotected", False) and self._hold_saving(error):
            return  # (Linux, macOS: the session saves nothing from now on, which the banner says once)
        if error and getattr(self.pipeline, "save_unprotected", False):
            self._post("status", key="Could not save the translations ({error}). TASlation saves them protected or not at all: they stay in memory until a save works.",
                       values={"error": error})
        elif error:
            self._post("status", key="Could not save the translations ({error}). They stay in memory until a save works: free some disk space, or close what holds the file.",
                       values={"error": error})

    def _hold_saving(self, why: str) -> bool:
        """Off Windows, where a secret store keeps the key of the saved files: the rest of the session saves nothing
        (`protect.hold`: the store is not asked again, no prompt comes back at every page, and no file saved earlier
        is written over by a copy of this session's pages alone), and the banner says so, once ("held"). True when
        the session saves nothing (held now or before); False on Windows, where DPAPI is never held."""
        from .. import protect

        if not protect.keyed():
            return False
        if not protect.held():
            protect.hold(why)
            self._post("held")
        return True

    def _look_for_colophon(self, image: Image.Image, result: Any, book: str, model: str, language: str) -> None:
        """After a page, in the worker: a page with a unit that has no text to translate (the pipeline's detector
        cuts a colophon's columns into pieces it does not keep) and that passes the colophon's cheap test is read as
        a colophon in a job of its own, so that the page is done first; what is found comes back as a "colophon"
        event. At most `colophon.MAX_READS` pages of a book are read so, and none once its colophon is found."""
        ocr = getattr(self.pipeline, "ocr", None)
        units = list(getattr(result, "units", []) or [])
        if ocr is None or not units or self._colophon_reads.get(book, 0) >= COLOPHON_READS:
            return
        texted = {r.unit for r in result.regions if r.status in ("translated", "untranslated")}
        if all(u.index in texted for u in units):
            return
        margins = tuple(self.settings.margins)
        if not colophon_precheck(image, margins):  # type: ignore[arg-type]
            return
        self._colophon_reads[book] = self._colophon_reads.get(book, 0) + 1

        def job() -> None:
            found = find_colophon(image, ocr, margins)  # type: ignore[arg-type]
            if found is not None:
                self._colophon_reads[book] = COLOPHON_READS  # found: no other page is read for it
                self._post("colophon", colophon=found, book=book, model=model, language=language)

        self._jobs.put(job)

    def _job_refresh_premises(self, book: str, language: str) -> None:
        """The reader changed the series sheet: hand the pipeline the new state. A store that cannot be opened now is
        said in the status line; the pipeline keeps what it had."""
        if self.pipeline is None or not book or generic_book_name(book):
            return
        try:
            glossary = self.glossary_store.open(sheet_key(self.glossary_store, book), language)
            annotations = self.annotation_store.open(book)
        except OSError as e:  # locked, cannot be read now, or another book's file (FileExistsError)
            self._post("status", key="Could not open the files TASlation keeps for {book}: {error}. The translations go on with the book's premises as they were.",
                       values={"book": book, "error": str(e)})
            return
        self.pipeline.glossary = glossary
        self.pipeline.glossary_text = glossary.format()
        self.pipeline.set_annotations(annotations)

    def _job_forget_cache(self, book: str) -> None:
        if self.pipeline is not None and self.pipeline.cache is not None and self.pipeline.cache.book == book:
            self.pipeline.set_cache(None)

    def _warm_when_idle(self) -> None:
        """(the Tk thread, the worker's job done) While nothing of the window's runs - no page job, no job or request
        waiting - the beginning of the next page's first request is computed while the reader
        reads (`Pipeline.warm_soon`, when the server does not hold it: after the pairs were cut back, a load, a
        request with a context of its own). The next page stops it (`_start_translate`, `Pipeline.process`, and the
        worker before any job: `next_job`), and never waits for it."""
        pipeline = self.pipeline
        if (pipeline is None or not self.ready or self.busy or getattr(self, "_queued", None) is not None
                or not self._jobs.empty()):
            return
        if holds_warming(self):
            return  # (the pages turned past first: `backlog`; the warming after them)
        warm = getattr(pipeline, "warm_soon", None)
        if warm is not None:
            warm()

    # ------------------------------------------------------------------ events
    def _poll_events(self) -> None:
        """The worker's events handled on the Tk thread: every EVENTS_BUSY_MS while a job runs (a page from the cache
        is drawn the moment it is done), every EVENTS_IDLE_MS otherwise; and a wake of the following of the turns that
        did not reach the Tk thread (`turnfollow.pump`)."""
        try:
            while True:
                kind, data = self._events.get_nowait()
                try:
                    self._handle_event(kind, data)
                except tk.TclError:
                    pass  # a dialog or canvas vanished under us; never stop the event pump
        except queue.Empty:
            pass
        finally:
            for step in (self._flush_fill, self._flush_busy, self._watch_page, self._watch_trouble,
                         self._watch_set_aside, lambda: backlog_tick(self), lambda: refine.tick(self),
                         lambda: turns_pump(self)):
                try:
                    step()
                except Exception:  # noqa: BLE001 - never stop the event pump
                    pass
            self._events_job = self.after(EVENTS_BUSY_MS if self.busy else EVENTS_IDLE_MS, self._poll_events)

    def _show_held(self, gate: Any) -> None:
        """The frame of *gate* is confirmed (`LiveViewMixin._early_confirm`): the page its job finished before that,
        held back ("result" while the gate was pending), is shown now as any page done."""
        held = getattr(self, "_held_result", None)
        if held is None or held.get("gate") is not gate:
            return
        self._held_result = None
        self._handle_event("result", held)

    def _warn_unasked(self, text: str, said: bool = False) -> None:
        """A warning nobody asked for (the worker's: a page that failed, a GPU the engine could not use, the engine not
        started). The reader reads in the viewer: no box comes up over the book to take its keys; the status line
        says it (*said*: it says it already), which the right side pane shows (`seethrough.right_rows`)."""
        if not said:
            self.status(text)

    def _flush_fill(self) -> None:
        """Page events came in since the last look at the queue: the page is drawn again, once for all of them."""
        if self._fill_dirty:
            self._fill_dirty = False
            self._redisplay()

    def _handle_event(self, kind: str, data: dict[str, Any]) -> None:
        if kind == "status":
            if "key" in data:  # in the window's language, also after a switch
                self.say(data["key"], **data.get("values", {}))
            else:
                self.status(data["text"])
        elif kind == "progress":  # the pipeline at work: the busy badge shows once it reads or translates the page
            self._progress = progress = data["text"]
            self._slow_before = None
            self._job_line(lambda: progress_line(progress))
            asking = asks_model(progress)
            if asking:
                _job_mark(self, "first_request")
            if self._fill is not None and asking:
                self._fill.mark = self._fill.filled  # the badge counts this request's bubbles
            self._busy_shown = self._busy_shown or reads_page(self._progress)
            if self._busy_shown:
                self._show_badge()
        elif kind == "model_status":  # the translation engine is being started
            self._model_status(data["message"], bool(data.get("behind", False)), data.get("driver"))
        elif kind == "slow":  # the model has said nothing for a while: the badge says so, and that Stop cancels
            if self._page_cancel is None:
                return
            if code_of(self._progress) != SLOW:
                self._slow_before = self._progress
            self._progress = slow = Message("ollama.slow", seconds=round(float(data.get("seconds", 0))))  # = SLOW
            self._job_line(lambda: progress_line(slow))
            self._busy_shown = True
            self.canvas.set_busy(self._busy_text)
        elif kind in ("regions", "read", "translated", "page"):
            if kind == "translated":
                _job_mark(self, "first_lettered")
            fill = self._fill
            page = fill.page if fill is not None else None
            self._on_page_event(kind, data)
            box, patch = data.get("box"), data.get("patch")
            if (kind == "translated" and page is not None and self._fill is fill and fill.page is page
                    and box is not None and patch is not None):
                # the page lettered in place: the canvas resamples what changed alone (`_redisplay`)
                x, y = int(box[0]), int(box[1])
                held = getattr(self, "_fill_changed", None)
                boxes = held[1] if held is not None and held[0] is page else []
                self._fill_changed = (page, [*boxes, (x, y, x + patch.width, y + patch.height)])
        elif kind == "error":
            self._hide_busy()
            message = data.get("message")
            text = rendered(message) if message is not None else str(data.get("text", ""))
            if data.get("cached_note"):
                text += _("\n\nPages already translated still show; new pages cannot be read.")
            if message is not None:
                self.status(message)
            else:
                self.status(text.splitlines()[0] if text else "")
            self._warn_unasked(text, said=True)
        elif kind == "held":  # Linux, macOS: the session saves nothing from now on (`_hold_saving`): the banner says it
            self._show_banner()
        elif kind == "not_here":  # saved files this Windows user cannot open here, found at the start
            self._tell_not_here(int(data.get("files", 0)))
        elif kind == "gpu_short":  # the start: the GPU's memory short for everything (`_judge_gpu` waits)
            self._show_gpu_short(int(data["short"]), tuple(data["parts"]), data["answer"])
        elif kind == "gpu_short_kept":
            self._keep_gpu_short()
        elif kind == "models_loading":  # the start's loads under way, or over (`_watch_loads`)
            self._models_loading = bool(data.get("on"))
            status_slot.again(self)
        elif kind == "models":
            self._take_models(data["models"])
        elif kind == "health":  # a setup check: the banner, and the next check while a problem stands
            if data.get("checked"):
                self._health_checking = False
            self._set_health(data.get("problems"), data.get("models"))
        elif kind == "recognised":  # the books whose caches hold the page on screen: the dialog that waited for them
            waiting = self._recognising.pop(data.get("token"), None)
            if waiting is not None:
                request, then = waiting
                then(*self._recognition_hint(request, data.get("names")))
        elif kind == "ocr_loaded":
            self._ocr_loading = False
            if data.get("ok"):
                self.say(READY)
            else:
                self.say("Could not load the OCR model: {error}", error=data.get("error") or "?")
        elif kind == "ready":
            self.ready = True
            # the chosen viewer's frames showed no page panel: File > Set the reading area by hand... is the way
            if self._area_hint_due():
                self._area_hinted = True
                self.status(lambda: _(READY) + "\n"
                            + _("No area is set for this viewer: File > Set the reading area by hand... lets you drag a rectangle around the page."))
            else:
                self.say(READY)
            self._load_ocr_if_due()
            self._run_queued()
            if getattr(self, "_find", None) is not None:
                self._refresh_find()
            updates.on_ready(self)  # the look for a new version, for who turned it on: later, while nothing is read
        elif kind == "result":
            gate = data.get("gate")
            state = getattr(gate, "state", "confirmed") if gate is not None else "confirmed"
            if state == "pending":
                # a page started on its first frame, done before that frame was confirmed (a page with nothing for
                # the model, or nothing found on a soft frame): shown once its frame is confirmed (`_show_held`), never
                # once it is dropped - the viewer shows another picture by then, and a page "translated" for a moment
                # with none of its lines was that picture's
                self._held_result = data
                return
            if state == "dropped":
                # its frame dropped, or its confirmation taken back, before this came off the queue (posted while the
                # frame was pending, or by a job with nothing to ask that never looked): neither shown nor held -
                # nothing of the job is kept, the frame there is is the page (its "page_cancelled", discarded, ends it)
                return
            self._hide_busy()
            if data.get("edited") and data["result"] is not self.last_result:
                if not data.get("quiet"):  # (a bubble asked again from the right pane of see-through mode: no editor)
                    self.say("Saved on the page the editor was opened on.")  # the page on show stays
                return
            # (the page job's page is on show: what the job does after it gives way to another page at once,
            # `LiveViewMixin._tail_gives_way`)
            self._result_shown_of = getattr(self, "_page_cancel", None)
            self._fill = None
            _job_mark(self, "finished")
            job_news(self, data)
            self._settle_live(data["result"])
            # (its regions are another page's)
            order_gone = getattr(self, "_ordering", None) is not None and data["result"] is not self.last_result
            if order_gone:
                self._end_order()
            from . import measure

            measure.on_result(self, data["result"])  # (the analysis log: what was seen of the page before)
            self.last_result = data["result"]
            pick_read = getattr(self, "_pick_read", None)  # (a browser window picked, on trial: `viewers`)
            if pick_read is not None:
                pick_read(self.last_result)
            self._viewer_unread = None  # a page read: the viewer chosen last was the one (`_learn_viewer`)
            self._grip_box = None
            if not any(r is self._chosen_region for r in self.last_result.regions):
                self._chosen_region = None
            carry_editor = getattr(self, "_carry_editor", None)  # (the editor's page taken again: it follows)
            if carry_editor is not None:
                carry_editor()
            self._redisplay()
            self._show_notes()
            result = self.last_result
            self._page_status(lambda: self._page_line(result) + self._font_note(), result.original)
            self._status_follows_page()  # (a page read from a frame the viewer has turned from meanwhile)
            _log_page(result)
            if order_gone:
                self.say("Reading order cancelled: another page came.")
            if self._review is not None and self._review.winfo_exists():
                self._review.fill(review_rows(self.last_result.regions))
            if getattr(self, "_find", None) is not None:
                self._refresh_find()
            refresh = getattr(self, "_refresh_corrections", None)  # ("Corrected translations": an edit, a page again)
            if refresh is not None:
                refresh()
        elif kind == "page_cancelled":  # Stop, or a new page: the page was not translated
            self._hide_busy()
            held = getattr(self, "_held_result", None)
            if held is not None and held.get("gate") is data.get("gate"):
                self._held_result = None  # (its frame was never confirmed: never shown)
            _job_mark(self, "cancelled", why=self._cancel_why or "stop")
            job_news(self, data)
            if self._cancel_why != "page":
                self.say("Stopped: this page was not translated, and nothing of it was kept. Translate translates it again.")
                self._status_page = self._job_frame  # (about that page: `_page_status`)
                self._status_follows_page()
        elif kind == "asked":
            editor = self._editor
            if editor is not None and editor.winfo_exists():
                # (with the part of each answer to set larger, where one was found, and Compare's subjects of the
                # answers: `TranslatorMixin._ask_model`)
                editor.show_answers(data["mode"], data["texts"], **({"larges": data["larges"]} if data.get("larges")
                                                                    else {}),
                                    **({"subjects": data["subjects"]} if "subjects" in data else {}))
            if data["texts"] and self.last_result is not None:
                result = self.last_result
                self._page_status(lambda: self._page_line(result), result.original)
                self._status_follows_page()
            else:
                self.say("The model gave no other translation.")
        elif kind == "propose":
            self._propose_renderings(data["changes"])
        elif kind == "names_applied":  # a name's renderings made one (`name_check.apply_name`)
            name_check.names_applied(self, data)
        elif kind == "page_names":  # the pages read one by one render a name in more than one way
            self._offer_page_names(name_check.keep_page_found(self, data))
        elif kind == "find":  # the book's text changed, or its cache is there: what the list of matches shows
            self._book_text_changed(data.get("lines", ()))
            # (and "Corrected translations": a replacement, its undo)
            refresh = getattr(self, "_refresh_corrections", None)
            if refresh is not None:
                refresh()
        elif kind == "colophon":  # a page of the book was its colophon: its name is offered (once the window can)
            self._colophon_found = (data["book"], data.get("model", ""), data.get("language", ""), data["colophon"])
            self._offer_colophon()
        elif kind == "renamed":  # the book's files moved to the colophon's name, or the move was refused
            self._book_renamed(data)
        elif kind == "translate_done":
            self.busy = False
            self._page_cancel = None
            self._page_gate = None
            self._held_result = None
            self._slow_before = None
            self._set_busy(False)
            self._sync_stop()
            self._apply_found_margins()  # a page panel found while the job ran
            self._job_frame = self._job_thumb = self._job_area = None
            if self._fill is not None:  # the job ended without its page (it failed): the viewer's picture again
                self._fill = None
                self._redisplay()
            if self._colophon_found is not None:  # one that waited for the job to end
                self._offer_colophon()
            offer_standard_name(self)  # a book kept under an older spelling of its name (`book_fields`)
            self._run_queued()
        elif kind == "compute":  # where the engine translates: the processor gets a line on the banner
            self._compute_where = str(data.get("where") or "")  # (see-through mode's indicators say it too)
            if data.get("where") == "cpu":
                self._on_cpu = cpu_page_seconds()
                self._show_banner()
        elif kind == "translator_restarted":  # Start translator again: the engine answers, or what stands in the way
            self._restarting = False
            failed = data.get("message")
            if failed is None:
                self.say("The translation program is running again.")
            else:
                self.say(failed)
        elif kind == "refined":  # a step of the inpainting after the page (no GPU): its page shown in place
            refine.shown(self, data)
        elif kind in ("page_on_show", "backlog", "page_stage", "page_thumb", "page_progress"):
            reading_event(self, kind, data)  # (normal reading's screens: `backlog`)
        elif kind == "start_role":  # the book in the Book box is counted: the role it opens in
            self._start_role_known(data)
        elif kind == "idle":
            self._sync_guard()
            if not self.ready and self._queued is not None:  # the start ended without the models: nothing can run
                self._queued = None
                self._hide_busy()
                self._show_progress(self.busy)
            self._warm_when_idle()

    def _on_page_event(self, kind: str, data: dict[str, Any]) -> None:
        """The page filling in while it is translated (`pipeline.PageFill`): the regions found are kept with the frame
        being read (`progress.Filling`: each one's box and how far it is, for the right pane's progress rows and
        what a look finds; nothing outlines them meanwhile - `Filling.outlines` has none of a region not read yet or
        read as no text -, editing outlines the finished page's regions once it is the result on show:
        `see_edit.marks_for`, `App._page_regions`), each one is lettered as its translation comes in, and the
        finished page takes over - once its frame is confirmed: a page started on its first frame and finished before
        that (nothing for the model, or nothing found on a soft frame) stays filling in, as its result waits
        (`_show_held`). Meanwhile the busy band is a badge in the corner. The page is drawn again after the queue is
        empty (`_flush_fill`)."""
        fill = self._fill
        if kind == "regions":
            frame = self._job_frame
            if frame is None or tuple(data.get("size", frame.size)) != tuple(frame.size):
                return
            result = self.last_result
            base = result.image if result is not None and frame is result.original else frame
            self._fill = Filling(frame, base, [tuple(b) for b in data["boxes"]])
            self._busy_shown = True
            self._show_badge()
        elif fill is None:
            return
        elif kind == "read":
            i = int(data["index"])
            if 0 <= i < len(fill.states):
                if data.get("box") is not None:
                    fill.boxes[i] = tuple(data["box"])
                if fill.states[i] == "found":
                    fill.states[i] = "read" if data.get("status") == "untranslated" else "skipped"
        elif kind == "translated":
            i = int(data["index"])
            if 0 <= i < len(fill.states):
                fill.letter(i, data["box"], data["patch"], str(data.get("text", "")))
            if code_of(self._progress) == SLOW and self._slow_before is not None:  # the model answers after all
                self._progress, self._slow_before = self._slow_before, None
        elif kind == "page":
            gate = getattr(self, "_page_gate", None)
            if gate is not None and getattr(gate, "state", "confirmed") == "pending":
                return  # (finished on a frame not confirmed yet: no finished page on show before its result)
            fill.final = data["image"]
        self._fill_dirty = True

    # ------------------------------------------------------------------ the setup checks
    def _take_models(self, models: list[str]) -> None:
        """The models whose files are installed (ids): the model the window translates with follows them
        (`_choose_model`)."""
        self._models = list(models)
        self._choose_model()

    def _choose_model(self) -> None:
        """The model the window translates with (the Model variable every job takes, on the Tk thread): what
        `translate.models.choose` makes of the setting ``translator_model``, the target language of the "To:" box and the
        models installed - the language's own model, or Qwen standing in for a PLaMo not installed yet."""
        from ..translate.models import choose

        language = self.lang_var.get().strip() or "English"
        name = choose(self.settings.translator_model, language, self._models or None).name
        if self.model_var.get() != name:
            self.model_var.set(name)

    def _follow_target(self) -> None:
        """The "To:" box has another language (on the Tk thread): the model follows it (`_choose_model`; the worker
        makes the translator for it with the next job, `_use_model`), and the setup is checked again for it in a
        thread of its own, so that the banner says at once when the language's model is not installed; the banner
        says at once too whether its script can be shaped here (`StatusMixin._show_banner`)."""
        language = self.lang_var.get().strip() or "English"
        if language == getattr(self, "_check_language", None):
            return
        self._check_language = language
        self._choose_model()
        if getattr(self, "setup_banner", None) is not None:
            self._show_banner()
        if self.ready and not self._health_checking:
            self._health_checking = True
            threading.Thread(target=self._check_in_background, name="taslation-setup-check", daemon=True).start()

    def _use_model(self, model: str, language: str) -> None:
        """In the worker, before a job translates: the translator is the one for the model *model* (its id: the Model
        variable when the job was asked for) and the target language *language*: the same one with its model set,
        or a new one when the model needs the other kind (PLaMo's raw prompts or the chat), which the pipeline takes
        (`translate.models.follow`, `Pipeline.set_translator`: the old one's model leaves the GPU)."""
        from ..translate.models import follow

        language = language.strip() or "English"
        fresh = follow(self.translator, self.settings, model, language)
        if fresh is not self.translator:
            self.translator = fresh
            if self.pipeline is not None:
                self.pipeline.set_translator(fresh)

    def _set_health(self, problems: list[Any] | None, models: list[str] | None = None) -> None:
        """A setup check's result: the banner shows its problems (None: the check failed, the banner stays), the
        model in use follows the models when they changed, and while a problem stands it is looked at again in
        `HEALTH_RECHECK_MS`."""
        if problems is not None:
            self._health = list(problems)
            self._show_banner()
            seen = getattr(self, "_model_missing_seen", None)
            if seen is not None:  # the translator model the language needs: offered (ui.model_switch)
                seen(self._health)
        if models is not None and list(models) != list(self._models):
            self._take_models(models)
        self._load_ocr_if_due()
        if self._health and self._health_after is None:
            self._health_after = self.after(HEALTH_RECHECK_MS, self._health_tick)

    def _health_tick(self) -> None:
        """While a setup problem stands: the setup is checked again in a thread of its own (never on the Tk thread);
        its result comes back as a "health" event."""
        self._health_after = None
        if not self._health or self._health_checking:
            return
        self._health_checking = True
        threading.Thread(target=self._check_in_background, name="taslation-setup-check", daemon=True).start()

    def _check_in_background(self) -> None:
        try:
            problems, models = self._check_setup()
        except Exception:  # noqa: BLE001 - a check that fails changes nothing; the next one looks again
            problems, models = None, None
        self._post("health", problems=problems, models=models, checked=True)

    def _load_ocr_if_due(self) -> None:
        """The OCR model was missing at the start and is there now: the worker loads it."""
        pipeline = self.pipeline
        if any(code_of(m) == "health.ocr_missing" for m in self._health):
            self._ocr_failed = False  # a model put there later is tried afresh
            return
        if (not self.ready or pipeline is None or getattr(pipeline, "ocr", None) is not None or self._ocr_loading
                or self._ocr_failed):
            return
        self._ocr_loading = True
        self._jobs.put(self._job_load_ocr)

    # ------------------------------------------------------------------ the start of a book
    def _name_needed(self) -> bool:
        """Whether the Book box holds a name that names no book (`bookid.generic_book_name`: a viewer's name, a browser,
        nothing), as the window's title gives it or as typed: nothing is kept under such a name, so it is asked for."""
        return generic_book_name(self.book_var.get())

    def _begin_book(self, image: Image.Image, thumb: np.ndarray | None) -> None:
        """Auto's first page of a book whose Book box names no book: the book's name is asked for (`_ask_book`).
        Meanwhile the latest page Auto finds waits (`_start_pending`), and so does the start while the name is being
        asked for already (`_ask_name`: it goes on once the name is given)."""
        self._start_pending = (image, thumb)
        self._start_first = image
        if self._start_dialog is not None:
            self._start_waits = True
            return
        self._ask_book()

    def _ask_book(self) -> None:
        """The start dialog: the book's name, while the Book box names none (offering the books recognised by the
        page: `_recognise_then`); a book with a name goes on at once."""
        if self._start_dialog is not None:  # the name is being asked for (Series dictionary..., F5): the start waits
            self._start_waits = True
            return
        if not self._name_needed():
            self._book_answer("ok", self.book_var.get().strip())
            return

        def answer(choice: str | None, name: str) -> None:
            self._book_answer(choice, name, True)

        pending = self._start_pending
        waiting = self._start_dialog = Recognising()

        def show(matches: list[str], hint: str) -> None:
            if self._start_dialog is not waiting:  # the window was rebuilt meanwhile: the next page asks again
                return
            if self._gpu_box_up():  # (the start's dialog on the GPU's memory first: never the two together)
                self.after(GPU_HOLD_MS, lambda: show(matches, hint))
                return
            name, still = self.book_var.get().strip(), self._name_needed()  # a name typed meanwhile stays
            self._start_dialog = StartDialog(self, name, still, answer, matches=matches if still else (),
                                             hint=hint if still else "", first=self._first_book_dialog())

        self._recognise_then(show, pending[0] if pending else None, self._start_first)

    def _first_book_dialog(self) -> bool:
        """Whether the book's name is asked for the first time in the session (a dialog of the start: it takes the
        keys as ever); a later one came by itself with a new book (`StartDialog`'s *first*)."""
        count = self._book_dialogs = int(getattr(self, "_book_dialogs", 0) or 0) + 1
        return count == 1

    def _recognition(self, *frames: Any) -> Recognition:
        """What recognising the book on screen needs, taken from the window (on the Tk thread): the target language,
        the colophon found on a page of this book under its generic name, the frames - *frames* (the page Auto found,
        the one the start began with) and the frame on show, each once - and the capture areas they are
        fingerprinted in: the one read now, and the reader's own when one is set (the page panel found inside it may
        have narrowed it; `bookid.page_groups` adds the whole capture and the page panel found in it, so that a page
        translated under another capture area is recognised all the same). With the cache off nothing is looked
        at (*cached* False)."""
        book, language = self.book_var.get().strip(), self.lang_var.get().strip() or "English"
        found = self._colophon_found[3] if self._colophon_found is not None and self._colophon_found[0] == book \
            else None
        shown: list[Any] = []
        for frame in (*frames, getattr(self, "_live", None)):
            if frame is not None and all(frame is not other for other in shown):
                shown.append(frame)
        areas = [tuple(self.settings.margins)]
        hand = getattr(self, "_hand_area", None) if getattr(self, "_manual_area", False) else None
        if hand is not None:
            areas.append(tuple(hand))
        return Recognition(bool(self.settings.cache_enabled), self.store, language, found, tuple(shown), areas)

    def _recognise_then(self, then: Callable[[list[str], str], None], *frames: Any) -> None:
        """*then(matches, hint)* with what the start dialog offers (`_recognition`, `recognised_books` and
        `_recognition_hint`), the heavy part in the worker: the
        frames fingerprinted in their areas and every cache's pages looked through (`recognised_books`: some 150 ms
        for two full-HD frames, nearly all of it the fingerprints) never hold up the window. While the window is not
        ready yet - the worker busy with the start, `_job_init`: the book's name is asked for as soon as the viewer is
        chosen, the models loading meanwhile - in a thread of its own instead (the caches' reads are locked,
        `CacheStore`). The books come back as a "recognised" event and *then* follows on the Tk thread; at once when the
        cache is off (nothing to look at)."""
        request = self._recognition(*frames)
        if not request.cached:
            then(*self._recognition_hint(request, None))
            return
        token = next(self._check_ids)
        self._recognising[token] = (request, then)

        def job() -> None:
            self._post("recognised", token=token, names=recognised_books(request))

        if getattr(self, "ready", True):
            self._jobs.put(job)
        else:
            threading.Thread(target=job, name="taslation-recognise", daemon=True).start()

    def _recognition_hint(self, request: Recognition, books: tuple[list[str], str] | None) -> tuple[list[str], str]:
        """The start dialog's *matches* and *hint* from what `recognised_books` found for *request* (None: the caches
        were not looked at): the book whose cache has the colophon's ISBN ("colophon"); else the books whose caches
        hold a page on screen, best first ("recognised", "several"); else the colophon's own name ("colophon"). When
        none of these names the book and the window's title names none either: the name last given to a book read
        in this viewer under such a title (`bookid.last_name`, "last")."""
        from ..bookid import last_name
        from ..cache import book_key_from_title

        if books is not None:
            names, how = books
            if names:
                return list(names), how
            if request.colophon is not None:
                return [request.colophon.name], "colophon"
        win = getattr(self, "selected", None)
        generic = win is not None and generic_book_name(book_key_from_title(win.title))
        last = last_name(self.settings.state_dir, win.title) if generic else ""
        return ([last], "last") if last else ([], "")

    def _remember_viewer_name(self, name: str) -> None:
        """*name* is the viewer's last book from now on (`bookid.remember_name`: offered at the next start in this
        viewer that recognises nothing; generic names are never kept, nor is a temporary one: it holds one book's
        files until the colophon names it)."""
        from ..bookid import remember_name

        win = getattr(self, "selected", None)
        if win is not None and not is_temporary_name(name):
            remember_name(self.settings.state_dir, win.title, name)

    def _ask_name(self, then: Callable[[str], None], *frames: Any) -> None:
        """A name for the book before anything is kept under it: while the Book box names no book, the start dialog
        asks for it (offering the books recognised by *frames* and the frame on show, or the viewer's last name:
        `_recognise_then`), and *then(name)* follows once a real name is in the Book box; at once with the Book box's name
        when it has one. Closed without a name, nothing follows. The name given is the viewer's last name from then on
        (`_remember_viewer_name`). A book's start that Auto began meanwhile goes on once the name is given."""
        if not self._name_needed():
            then(self.book_var.get().strip())
            return
        if self._start_dialog is not None:  # a dialog of the start asks already
            return

        def answer(choice: str | None, name: str) -> None:
            self._start_dialog = None
            name = kept_name(self, name)  # the one spelling, or an older one the book's files are kept under
            if choice is None or (generic_book_name(name) and not viewerparts.held(name)):
                self._start_pending, self._start_waits = None, False  # the start that waited asks at the next page
                self.say("Give the book a name first (File > Series and Volume...).")
                return
            before = self.book_var.get().strip()
            self._book_named(name)  # (a name held back for the title's is released: the reader's answer stands)
            self.book_var.set(name)
            self._book_edited = True
            self._remember_viewer_name(name)
            self._carry_colophon(before, name)
            self._resume_start()
            then(name)

        waiting = self._start_dialog = Recognising()

        def show(matches: list[str], hint: str) -> None:
            if self._start_dialog is not waiting:  # the window was rebuilt meanwhile: nothing follows
                return
            if self._gpu_box_up():  # (the start's dialog on the GPU's memory first: never the two together)
                self.after(GPU_HOLD_MS, lambda: show(matches, hint))
                return
            name, still = self.book_var.get().strip(), self._name_needed()  # a name typed meanwhile stays
            self._start_dialog = StartDialog(self, name, still, answer, matches=matches if still else (),
                                             hint=hint if still else "", first=self._first_book_dialog())

        self._recognise_then(show, *frames)

    def _resume_start(self) -> None:
        """A book's start that waited for the name being asked for goes on with the page Auto found meanwhile."""
        pending, waits = self._start_pending, self._start_waits
        self._start_waits = False
        if pending is None or not waits:
            return
        self._start_pending = None
        self._begin_book(pending[0], pending[1])

    def _book_answer(self, answer: str | None, name: str, generic: bool = False) -> None:
        """The start dialog's answer: the name goes into the Book box (the cache uses it) and the page that waited is
        translated; closed (None) while the book has no name yet, nothing is read and the next page asks again
        (nothing can be kept under no name). A name asked for because the title named none (*generic*) is the
        viewer's last name from then on (`_remember_viewer_name`)."""
        self._start_dialog = None
        pending, self._start_pending = self._start_pending, None
        if answer is None:
            if generic or self._name_needed():
                self.say("Nothing was read yet: TASlation asks again at the next page. Translate translates this page now.")
                return
            if pending is not None:
                self._translate_pending(pending)
            return
        # the one spelling, or an older one the book's files are kept under (`book_fields.kept_name`)
        name = kept_name(self, " ".join(str(name).split()) or self.book_var.get().strip())
        before = self.book_var.get().strip()
        if generic or name != before:
            self._book_named(name)  # what the name says of the title (a name held back is released)
            self.book_var.set(name)
            self._book_edited = True
            self._carry_colophon(before, name)
        if generic:
            self._remember_viewer_name(name)
        if pending is not None:
            self._translate_pending(pending)

    def _translate_pending(self, pending: tuple[Image.Image, np.ndarray | None]) -> None:
        """The page that waited for a book's start, translated now (or once the job that runs is done)."""
        image, thumb = pending
        if self.ready and not self.busy:
            self._start_translate(image, thumb=thumb)
        else:
            self._auto_last = None  # Auto takes the page again once it can
            self._queue("auto")

    # ------------------------------------------------------------------ the colophon's name for the book
    def _offer_colophon(self) -> None:
        """The colophon found on a page of the book (`_colophon_found`): when the Book box holds another name than
        the colophon's - typed, generic, or the window title's - its name is offered once per book, [Use] [Keep]
        (`ColophonOffer`). While nothing is kept under the book's name, Use only puts the colophon's name into the
        Book box; with files kept under it (a cache with pages or the reader's annotations, also an old cache kept
        under a name that names no book), the offer asks to rename the book, and Use moves its translations,
        annotations, series sheet and notes to the new name (`_plan_rename`: where the new name's series has a sheet
        that says otherwise, after the review; `_rename_book`). Keep leaves the name. The colophon's
        details go into the header of the cache of the name the book ends up with (`_keep_details`, or the rename
        itself), which keeps the offer from being made again in a later session. It waits while a dialog of the start
        is on."""
        from .banner import break_lines
        from .dialogs.start import WRAP
        from .layout import place_window

        found = self._colophon_found
        if found is None or self._start_dialog is not None:
            return
        self._colophon_found = None
        book, model, language, col = found
        current = self.book_var.get().strip()
        if book != current or not col.title:
            return  # read for a name the Book box no longer holds
        if same_book_name(col.name, current):
            self._keep_details(current, model, language, col)
            return
        if current in self._colophon_asked:
            return
        self._colophon_asked.add(current)
        generic = generic_book_name(current)
        if not generic and identity_of(self.store, current, language):
            return  # offered in an earlier session: the cache's header has the colophon's details
        rename = self._kept_under(current)
        offer = ColophonOffer(self, col.title, col.volume, lambda use, name=None: self._colophon_answer(
            use, current, model, language, col, rename, name))
        self._start_dialog = offer
        label = getattr(offer, "label", None)
        if rename and label is not None:  # the question is the rename's
            if col.volume:
                question = _("The last page of the book says this is {title} ({volume}). Rename {book} to it? Its translations, notes and series dictionary move along.")
            else:
                question = _("The last page of the book says this is {title}. Rename {book} to it? Its translations, notes and series dictionary move along.")
            label.configure(text=break_lines(question.format(title=col.title, volume=col.volume, book=current), WRAP,
                                             label))
            place_window(offer, self)  # centred again, with its new size

    def _colophon_answer(self, use: bool, book: str, model: str, language: str, col: Colophon,
                         rename: bool = False, name: str | None = None) -> None:
        """The colophon's name offered: Use renames the book's files kept under the old name (*rename*:
        `_plan_rename`; the Book box follows once they have moved), or puts the name into the Book box when nothing
        was kept; Keep leaves the name. *name* is what the offer's Series and Volume fields made of the colophon's
        (corrected by the reader, maybe); without it, the colophon's own. Put into the Book box, it is the spelling
        a cache of the same book is kept under already, if one is (`book_fields.kept_name`). The details go to the
        cache of the name the book ends up with. A start that waited goes on (after the rename). The name used is
        the viewer's last book too (`_remember_viewer_name`)."""
        self._start_dialog = None
        given = " ".join(str(name or "").split()) or col.name
        if use and rename:
            self._plan_rename(book, given, model, language, col)
            return
        target = book
        if use:
            target = kept_name(self, given)
            self._book_named(target)
            self.book_var.set(target)
            self._book_edited = True
            self._colophon_asked.add(target)
            self._remember_viewer_name(target)
            self.say("This book is now called {book}.", book=target)
        self._keep_details(target, model, language, col)
        self._resume_start()

    def _plan_rename(self, old: str, new: str, model: str, language: str, col: Colophon | None) -> None:
        """Before the book *old* is renamed to *new*, the colophon's name (*col*; None: the one spelling its Series
        and Volume make, `book_fields.offer_standard_name`): the rename's plan (`rename.plan_rename`,
        on the Tk thread: every check made, the book's files and the new series' sheet read, nothing
        written; 20 to 75 ms for two caches of 200 pages). A rename that cannot be made is said, and the book keeps
        its name. Where the book's series sheet says otherwise than the sheet the new
        name's series has already, the Translator role's review asks first (`RenameReviewDialog`, kept as the start's
        dialog so that a start that waits goes on afterwards): Rename renames with the answers, Cancel keeps the name -
        nothing of the colophon kept, so that it is offered again in a later session. In the Reader role each conflict
        takes the review's own first choice, unasked. Otherwise the book is renamed at once, what its sheet adds joining
        the new series' as it is (`_rename_book`)."""
        from ..rename import RenameRefused, Stores, plan_rename

        stores = Stores(self.store, self.annotation_store, self.glossary_store)
        try:
            plan = plan_rename(stores, old, new)
        except (RenameRefused, OSError) as e:
            self.say("{book} was not renamed: {error}", book=old, error=message_of(e))
            self._resume_start()
            return
        except Exception:  # noqa: BLE001 - said in the status line; the book keeps its name
            LOG.exception("the rename was not planned")
            self.say("{book} was not renamed: {error}", book=old, error=_("Something went wrong; nothing was changed."))
            self._resume_start()
            return
        if not plan.conflicts or self.role_var.get() != "translator":
            self._colophon_asked.add(new)
            self._rename_book(old, new, model, language, col, {key: c.take for key, _language, c in plan.keyed()})
            return

        def rename(answers: dict[tuple[str, ...], bool]) -> None:
            self._start_dialog = None
            self._colophon_asked.add(new)
            self._rename_book(old, new, model, language, col, answers)

        def keep() -> None:
            self._start_dialog = None
            if col is None:
                self.say("{book} keeps its name for now; its translations are found under it as before.", book=old)
            else:
                self.say("{book} keeps its name; the name on the last page of the book is offered again next time.", book=old)
            self._resume_start()

        self._start_dialog = RenameReviewDialog(self, plan, on_apply=rename, on_cancel=keep)

    def _rename_book(self, old: str, new: str, model: str, language: str, col: Colophon | None,
                     answers: dict[tuple[str, ...], bool] | None = None) -> None:
        """Rename the book *old* to *new*, the colophon's name (*col*; None: the one spelling of its name, with no
        details to keep) (`rename.rename_book`, with the review's *answers*), in
        the worker: its caches, annotations and series sheet move (or join the new series' sheet),
        the colophon's details go into the renamed cache, and the pipeline takes the renamed files
        (`_follow_rename`). Meanwhile the window is busy, so no page is read under the old name; the outcome comes
        back as a "renamed" event (`_book_renamed`)."""
        from ..rename import RenameRefused, Stores, rename_book

        stores = Stores(self.store, self.annotation_store, self.glossary_store)
        details, language = (col.details() if col is not None else None), language.strip() or "English"
        answers = dict(answers or {})
        self._go_busy()
        self.say("Renaming {book} to {name}...", book=old, name=new)

        def job() -> None:
            result, error = None, ""
            try:
                try:
                    cache = getattr(self.pipeline, "cache", None)
                    if cache is not None and cache.book == old and cache.dirty:
                        cache.save()  # what the pipeline changed and has not saved yet moves along
                    result = rename_book(stores, old, new, language, details=details, answers=answers)
                except (RenameRefused, OSError) as e:
                    error = message_of(e)
                except Exception:  # noqa: BLE001 - said in the status line; the book keeps its name
                    LOG.exception("the rename failed")
                    error = _("Something went wrong; nothing was changed.")
                if result is not None:
                    try:
                        self._follow_rename(old, new, model, language)
                    except Exception:  # noqa: BLE001 - the next page takes the book's stores anew (`_ensure_cache`)
                        pass
            finally:
                self._post("renamed", old=old, new=new, result=result, error=error)
                self._post("translate_done")

        self._jobs.put(job)

    def _follow_rename(self, old: str, new: str, model: str, language: str) -> None:
        """In the worker, once the book's files have moved: when the pipeline holds the old name's stores (its cache,
        its annotations), it takes the new name's instead - the cache, the annotations, the series sheet (the joined
        one, where the new series had a sheet already) (`_ensure_cache`, `_job_refresh_premises`) - so
        that nothing is saved under the old name again."""
        pipeline = self.pipeline
        if pipeline is None:
            return
        cache, annotations = pipeline.cache, getattr(pipeline, "annotations", None)
        if cache is not None and cache.book == old:
            pipeline.set_cache(None)
            self._ensure_cache(new, cache.model or model, cache.language)
        elif annotations is not None and getattr(annotations, "book", None) == old:
            self._job_refresh_premises(new, language)

    def _book_renamed(self, data: dict[str, Any]) -> None:
        """The rename's outcome (`_rename_book`): the Book box takes the new name (unless another was typed
        meanwhile) and the status line says what moved - and what joined the new series' sheet (added, taken from
        this book, kept as the series had them) -, or why nothing did: the book keeps its
        name, and nothing of the colophon is kept, so that its name is offered again in a later session. A start
        that waited goes on."""
        old, new, result = data["old"], data["new"], data.get("result")
        if result is None:
            self.say("{book} was not renamed: {error}", book=old, error=data.get("error") or "?")
        else:
            if self.book_var.get().strip() == old:
                self._book_named(new)  # the title's name renamed to the colophon's: what that says of the title
                self.book_var.set(new)
                self._book_edited = True
            self._colophon_asked.add(new)
            self._remember_viewer_name(new)
            counts = {"book": new, "caches": result.caches, "marks": result.annotations, "sheets": result.sheets}
            left = list(result.left)
            sheets_merged = int(getattr(result, "sheets_merged", 0) or 0)  # joined the new series' sheet
            joined = {"series": result.new_series, "added": getattr(result, "added", 0),
                      "taken": getattr(result, "taken", 0), "kept": getattr(result, "kept", 0)}

            def moved() -> str:  # in the window's language, also after a switch
                line = _("This book is now called {book}. Moved along: {caches} translation file(s), {marks} file(s) of page marks, {sheets} series dictionary file(s).").format(**counts)
                if sheets_merged:
                    line += " " + _("The series dictionary joined that of {series}: {added} added, {taken} taken from this book, {kept} kept as the series had them.").format(**joined)
                if left:
                    line += " " + _("{count} old file(s) could not be deleted and are still there: {files}").format(
                        count=len(left), files=", ".join(left))
                return line

            self.status(moved)
        self._resume_start()

    def _carry_colophon(self, before: str, name: str) -> None:
        """A name given (at a book's start, or asked for) while a colophon read under the old name, one that names
        no book, waits to be offered: the start dialog offered the colophon's name already, so it is not offered
        again, and its details go to the cache of the name given."""
        found = self._colophon_found
        if found is None or found[0] != before or not generic_book_name(before) or generic_book_name(name):
            return
        self._colophon_found = None
        self._colophon_asked.add(name)
        self._keep_details(name, found[1], found[2], found[3])

    def _kept_under(self, book: str) -> bool:
        """Whether anything is kept under *book* already: a cache with pages (in any language) or the reader's
        annotations."""
        try:
            if any(entry.book == book and entry.pages for entry in self.store.identities()):
                return True
            return self.annotation_store.path_for(book).is_file()
        except OSError:
            return True  # a file that cannot be read now: something is kept, for all anyone can tell

    def _keep_details(self, book: str, model: str, language: str, col: Colophon) -> None:
        """The colophon's details into the header of *book*'s cache in *language* (`BookCache.set_details`), in the
        worker; never for a name that names no book, nor with the cache off."""
        if generic_book_name(book) or not self.settings.cache_enabled:
            return
        details, language = col.details(), language.strip() or "English"

        def job() -> None:
            current = getattr(self.pipeline, "cache", None)
            try:
                if current is not None and current.book == book and language_key(current.language) == language_key(language):
                    cache = current
                else:
                    cache = self.store.open(book, model, language)
                if cache.set_details(**details):
                    cache.save()
            except OSError:  # a file that cannot be opened now: the details are kept the next time
                pass

        self._jobs.put(job)

    # ------------------------------------------------------------------ Stop and Esc
    def _set_stop(self, enabled: bool) -> None:
        """Stop (the toolbar's) works while a page is translated."""
        button = getattr(self, "stop_btn", None)
        if button is not None:
            button["state"] = "normal" if enabled else "disabled"

    def _sync_stop(self) -> None:
        cancel = self._page_cancel
        self._set_stop(bool(cancel is not None and not cancel.is_set()))

    def _on_escape(self) -> None:
        """Esc, one thing at a time: a drag taken back, the reading order cancelled, the selected region let go; then
        Stop."""
        if self._cancel_drag():  # a region being dragged, turned or drawn: back as it was
            return
        if self._ordering is not None:
            self._end_order()
            self.say("Reading order cancelled.")
            self._redisplay()
            return
        if self._chosen_region is not None:
            self._choose(None)
            return
        self.stop_page()

    def stop_page(self) -> None:
        """Stop (Esc): the page being translated is cancelled (nothing of it is cached), and the pages turned past
        wait for the next page (`backlog.pause_backlog`)."""
        pause_backlog(self, "stop")
        cancel = self._page_cancel
        if cancel is not None and not cancel.is_set():
            self._cancel_why = "stop"
            cancel.set()
            self._sync_stop()

    # ------------------------------------------------------------------ actions
    def translate_now(self) -> None:
        """Translate (the left pane's row, its key - Shift+F2 at first, `shortcuts` -, the taskbar button's menu): the
        page in the viewer read and translated now (from the cache when it is there), whether or not Auto has taken it.
        While the models load or a job runs it waits, and runs after. A viewer not read yet is looked at first
        (`_enlarge_first`). In a Wayland session the shared window's frames are asked anew first
        (`capture.frames_anew`): a compositor that sent a running stream no frame of a turned page sends a new one the
        page on show. A Book box that names no book gets its name first (`_ask_name`). The pages turned past that wait
        for a translator that did not answer go on too (`backlog.go_on_after_silence`). A browser window picked, on
        trial, has the frame on show read whatever its layout was judged (`viewers.ViewerMixin._pick_lets`, *asked*; one
        captured as another tab came is not)."""
        go_on_after_silence(self)
        if not self.ready or self.busy:
            self._queue("translate")
            return
        win = self._current_window()
        if win is None:
            return
        if not self._book_in_front():
            self._say_waiting()  # the live view's line: bring the tab back, or give it a window of its own
            return
        self._enlarge_first()
        frames_anew(win.hwnd)
        try:
            image = self._capture(win.hwnd)
        except CaptureError as e:
            self._capture_failed(e)
            return
        thumb = thumbnail(image)
        lets = getattr(self, "_pick_lets", None)
        if lets is not None and not lets(image, asked=True):
            self._show_live(image, thumb)
            return
        if generic_book_name(self.book_var.get()):  # `_name_needed`: the name first
            self._show_live(image, thumb)
            self._ask_name(lambda _name: self.translate_now(), image)
            return
        self._auto_last = thumb
        self._auto_candidate = None
        self._show_live(image, thumb)
        self._start_translate(image, thumb=thumb)

    def _queue(self, kind: str, *args: Any) -> None:
        """A request that cannot run yet - "translate" (F5) or "auto" (Auto's new page) - waits, and runs as soon as
        the models are loaded and no job runs (`_run_queued`); a later one takes its place unless it ranks lower.
        While the models load, the busy band says so."""
        if self._queued is not None and QUEUE_RANK[kind] < QUEUE_RANK[self._queued[0]]:
            return
        self._queued = (kind, args)
        if not self.ready and not self.busy:
            if not self._busy_shown:
                self._busy_since = time.monotonic()
            self._progress = LOADING
            self._busy_shown = True
            self.canvas.set_busy(self._busy_text)  # the badge says the models are loading
            self._show_progress(True)

    def _run_queued(self) -> None:
        """The request that waited, carried out now that it can be."""
        if self._queued is None or not self.ready or self.busy:
            return
        kind, _args = self._queued
        self._queued = None
        self._hide_busy()
        self._show_progress(False)
        if kind == "translate":
            self.translate_now()
        else:  # Auto: the page in front is looked at again at once
            self._tick()

    def _start_translate(self, image: Image.Image, complete: bool | None = None, thumb: np.ndarray | None = None,
                         again: Any = None, replace_edited: bool = False) -> None:
        """The page *image* read and translated in the worker; Stop and Esc cancel it, and so does a new page Auto
        sees meanwhile (`_watch_page`). A black frame is no page: nothing is read from it. *again*, *replace_edited*:
        `_job_translate`. A page the live view starts before its frame has settled hands its gate over in
        ``_early_gate`` (`ui.live`'s early start: `pipeline.PageGate`), taken here; ``_page_gate`` is the job's."""
        gate, self._early_gate = getattr(self, "_early_gate", None), None
        stop = getattr(self.pipeline, "stop_warm", None)
        if stop is not None:
            stop()  # (a page to read: the warming while the reader read sends nothing more)
        if is_black(image, self.settings.margins):
            self.say(VIEWER_BLACK if getattr(getattr(self, "_black_watch", None), "told", False)
                     else VIEWER_LOADING)
            return
        self._go_busy()
        self._job_frame, self._job_thumb, self._job_area = image, thumb, None  # the page fills in on this frame
        self._page_gate = gate if again is None and not replace_edited else None
        self._page_cancel = cancel = threading.Event()
        _job_began(self, image, self._page_gate is not None)
        self._cancel_why = ""
        self._watch_candidate = None
        self._watch_due = time.monotonic() + self.settings.auto_interval_ms / 1000.0
        self._sync_stop()
        self.say("Looking at the page...")  # (a page from the cache is only looked at: "Translating..." once it is read)
        book, model, language = self.book_var.get().strip(), self.model_var.get().strip(), self.lang_var.get().strip()
        if complete is None:
            complete = self.role_var.get() == "translator"
        if replace_edited:
            self._jobs.put(lambda: self._job_translate(image, book, model, language, complete, cancel, again,
                                                       replace_edited=True))
        elif self._page_gate is not None:
            early = self._page_gate
            self._jobs.put(lambda: self._job_translate(image, book, model, language, complete, cancel, again,
                                                       gate=early))
        else:
            self._jobs.put(lambda: self._job_translate(image, book, model, language, complete, cancel, again))
        pump_soon(self)

    def _area_of(self, image: Image.Image) -> np.ndarray:
        """The thumbnail of *image*'s capture area (the margins it is read by: `_margins_of`)."""
        box = area.margins_to_box(self._margins_of(image), image.size)
        whole = box == (0, 0, image.width, image.height) or box[2] <= box[0] or box[3] <= box[1]
        return thumbnail(image if whole else image.crop(box))

    def _turned_from_job(self, image: Image.Image, thumb: np.ndarray) -> bool:
        """Whether the viewer's frame *image* (*thumb*: its thumbnail) shows a new page that has settled while a page
        is translated: its capture area unlike the page being translated (`_job_frame`), and alike with the frame
        of the look before (`_watch_candidate`; on one look alone the page may still be turning)."""
        frame = self._job_frame
        if frame is None:
            return False
        if self._job_area is None:
            self._job_area = self._area_of(frame)
        if image.size == frame.size and not frames_differ(self._job_area, self._area_of(image)):
            self._watch_candidate = None  # still the page being translated
            return False
        if self._watch_candidate is not None and not frames_differ(self._watch_candidate, thumb, 0.5):
            return True
        self._watch_candidate = thumb
        return False

    def _watch_page(self, now: float | None = None) -> None:
        """Follow = "poll", while a page is translated with Auto on: every auto_interval_ms a look at the viewer. Its
        frame goes on the page (`_show_live`: the page filling in while the viewer shows its page, else the viewer's
        frame as it is); a new page there (its capture area unlike the page being translated, alike on two looks)
        cancels the translation, and Auto takes the new page as soon as the job is gone (`_tick`, at once: it is its
        candidate already). Whether a frame shows a new page is `_turned_from_job`'s. With follow = "events" the live
        view watches the page itself, at each new frame (`_look_over_job`), and this looks at nothing."""
        cancel = self._page_cancel
        if cancel is None or cancel.is_set() or not self.auto_var.get():
            return
        if self._follows_events() or self._black_open():
            return
        now = time.monotonic() if now is None else now
        if now < self._watch_due:
            return
        self._watch_due = now + self.settings.auto_interval_ms / 1000.0
        win, frame = self.selected, self._job_frame
        if win is None or frame is None or not self._book_in_front():
            return
        try:
            image = self._capture(win.hwnd)
        except CaptureError:
            return
        thumb = thumbnail(image)
        if self._drew_nothing(thumb):  # the viewer drew nothing
            return
        self._show_live(image, thumb)
        if self._turned_from_job(image, thumb):
            self._auto_candidate = thumb  # settled: Auto takes it once the job is gone
            self._cancel_why = "page"
            turn_away(cancel)  # (what its request answered by then is kept: `pipeline.turn_away`)
            self._sync_stop()
            self._queue("auto")

    # ------------------------------------------------------------------ the names
    def review_names(self) -> None:
        """The band's Check name spellings... and Review > Check name spellings...: the names the pages read
        of the book in the boxes rendered in more than one way, to make one (`name_check`)."""
        name_check.review_names(self)

    def _offer_page_names(self, names: int) -> None:
        """*names* names (0: none new) found rendered in more than one way in the pages read one by one: offered
        quietly on the band, with Check name spellings... No box opens, and the focus stays where it is."""
        if not names:
            return
        self._band = {"kind": "names", "page_names": names}
        self._show_band()

    def close_band(self) -> None:
        """The band's Close: it goes."""
        self._band = None
        self._show_band()
