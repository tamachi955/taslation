"""What the reader and the model made is not lost: a typed translation or one a gate turns down through a run, a temporary
name's sheet, "Translate again" that comes to nothing, a save that fails, a replacement and its undo, the reader's
order on a cached page."""
from __future__ import annotations

import errno
import threading
import time
from types import SimpleNamespace

import pytest
from helpers import EN_TEXTS, FakeOcr, store_json

from taslation import cache as cachemod
from taslation.annotations import AnnotationStore
from taslation.translate.sequence import fatal
from taslation.cache import CachedBubble, CachedPage, CacheStore, TextEdit
from taslation.config import Settings
from taslation.cli import installer
from taslation.messages import Message
from taslation.notes import is_temporary_name, series_key
from taslation.pipeline import Pipeline
from taslation import llama_server
from taslation.llama_server import EngineFailed
from taslation.translate import DictTranslator
from taslation.translate.base import worth_asking_again
from taslation.translate.chat import failed_message
from taslation.translate.models import QWEN
from taslation.ui import app as app_mod
from taslation.ui import jobs, translator as translator_mod
from taslation.ui.history import EditHistory
from taslation.ui.dialogs import caches
from taslation.osys import keystore as _keystore

KEYSTORE_SEALING_KEY = _keystore.sealing_key  # (the real one, put back after a test stood a failing one in)

TYPED = "Typed by the reader."


class BlindOcr(FakeOcr):
    """Reads nothing in crops of *blind* size (a rectangle over lettering the OCR cannot read)."""

    blind: tuple[int, int] | None = None

    def read(self, image):
        if self.blind is not None and image.size == self.blind:
            return ""
        return super().read(image)


def manual_page(settings, sample_page):
    """A page with a rectangle of the reader's the OCR reads nothing in, and a translation typed in it."""
    cache = CacheStore(settings.cache_dir).open("Manual", "m")
    annotations = AnnotationStore(settings.annotations_dir).open("Manual")
    ocr = BlindOcr()
    p = Pipeline(settings, ocr=ocr, translator=DictTranslator(EN_TEXTS, default="ok"), cache=cache, annotations=annotations)
    first = p.process(sample_page)
    box = (30, 30, 110, 70)
    ocr.blind = (box[2] - box[0], box[3] - box[1])
    assert p.add_region(first, box)
    again = p.process(sample_page, complete=True)
    region = next(r for r in again.regions if r.kind.startswith("manual"))
    assert region.status == "ocr-empty" and p.set_translation(again, region, TYPED)
    return p, cache


def on_disk(cache) -> list[str]:
    return [b["text"] for page in store_json(cache.path)["pages"] for b in page["bubbles"]]


# ------------------------------------------------------------------ a run keeps what is stored
def test_a_run_keeps_a_typed_translation_of_a_manual_region_the_ocr_cannot_read(settings, sample_page):
    p, cache = manual_page(settings, sample_page)
    unit = p.scan(sample_page, skip_cached=True).units[0]
    assert unit.dropped == 0 and TYPED in [b.text for b in unit.kept]
    assert TYPED in on_disk(cache)
    assert any(r.translated_text == TYPED for r in p.process(sample_page).regions)


def test_a_gate_on_a_second_pass_drops_no_stored_translation(settings, sample_page, monkeypatch):
    cache = CacheStore(settings.cache_dir).open("Gate", "m")
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS, default="ok"), cache=cache)
    p.process(sample_page)
    stored = sorted(b.text for b in cache.pages[0].bubbles)
    monkeypatch.setattr(Pipeline, "_verdict", lambda *_a: "ocr-noise")  # the book's sizes moved: the gate says no
    unit = p.scan(sample_page, skip_cached=True).units[0]
    assert unit.dropped == 0 and unit.cached and sorted(on_disk(cache)) == stored


def test_a_bubble_no_region_corresponds_to_is_still_stale(settings, sample_page):
    cache = CacheStore(settings.cache_dir).open("Stale", "m")
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS, default="ok"), cache=cache)
    p.process(sample_page)
    page = cache.pages[0]
    stale = CachedBubble(box=(0.94, 0.94, 0.99, 0.99), text="From an old run.")
    p._save_page(page.fingerprint, page.aspect, [*page.bubbles, stale])
    unit = p.scan(sample_page, skip_cached=True).units[0]
    assert unit.dropped == 1 and "From an old run." not in on_disk(cache)


# ------------------------------------------------------------------ temporary names
def test_two_temporary_names_have_two_series(tmp_path):
    from taslation.rename import Stores, rename_book

    a, b = "Untitled book 2026-11-01 1430", "無題の本 2026-11-02 0915"
    assert is_temporary_name(a) and is_temporary_name(b)
    assert series_key(a) == a and series_key(b) == b and series_key(a) != series_key(b)
    for name in ("Some Title 3", "Title 2026", "Title 2026-11-01", "Title 2026-13-01 1430", "Title 2026-11-01 2561"):
        assert not is_temporary_name(name)
    assert series_key("Some Title 3") == "Some Title"
    state = Settings(state_dir=tmp_path / "state")
    state.validate()
    stores = Stores.of(state)
    for book in (a, b):
        cache = stores.cache.open(book, "m", "English")
        cache.add(CachedPage(book[-1] * 80, 0.7, [CachedBubble((0, 0, .1, .1), "A line.")], seq=-1))
        cache.save()
    sheet = stores.sheets.open(series_key(b), "English")
    sheet.set("剣", "Blade of book B")
    sheet.save()
    assert stores.sheets.open(series_key(a), "English").is_empty  # the other book's sheet is not this one's
    rename_book(stores, a, "Real Title 3", "English")  # Use on the colophon of book A
    assert "Blade of book B" in stores.sheets.open(series_key(b), "English").format()


def test_a_temporary_name_is_no_viewers_last_name(monkeypatch, tmp_path):
    kept: list[str] = []
    monkeypatch.setattr("taslation.bookid.remember_name", lambda _dir, _title, name: kept.append(name))
    w = SimpleNamespace(selected=SimpleNamespace(title="A browser"), settings=SimpleNamespace(state_dir=tmp_path))
    jobs.JobsMixin._remember_viewer_name(w, "Untitled book 2026-11-01 1430")
    jobs.JobsMixin._remember_viewer_name(w, "Some Title 3")
    assert kept == ["Some Title 3"]


# ------------------------------------------------------------------ "Translate again"
class Again(translator_mod.TranslatorMixin):
    """What `retranslate_page` and `_job_translate` need of the window; the job runs at once."""

    _job_translate = jobs.JobsMixin._job_translate
    _say_failed_save = jobs.JobsMixin._say_failed_save
    _hold_saving = jobs.JobsMixin._hold_saving
    _use_model = jobs.JobsMixin._use_model

    def __init__(self, pipeline, result, cancel=None):
        self.pipeline, self.last_result, self.cancel = pipeline, result, cancel
        self.translator = SimpleNamespace(model="m")
        self.settings = Settings()
        self.busy = False
        self.posted: list[tuple[str, dict]] = []
        self.history = EditHistory()
        self._jobs = SimpleNamespace(put=lambda job: job())  # the worker, at once

    def _result_on_show(self):
        return True

    def _post(self, kind, **data):
        self.posted.append((kind, data))

    def _ensure_cache(self, *_a):
        return True

    def _look_for_colophon(self, *_a):
        pass

    def _start_translate(self, image, complete=None, thumb=None, again=None, replace_edited=False):
        self._job_translate(image, "Book", "m", "English", complete, self.cancel, again, replace_edited=replace_edited)

    def kinds(self):
        return [kind for kind, _data in self.posted]


class Asked(list):
    """The questions asked; *replace*: the answer to "Replace the lines I corrected too" (`caches.ask_choice`)."""

    replace = False


@pytest.fixture
def asked(monkeypatch):
    questions = Asked()
    monkeypatch.setattr(caches, "ask", lambda _parent, text, *_a, **_k: questions.append(text) or True)
    monkeypatch.setattr(caches, "ask_choice",
                        lambda _parent, text, *_a, **_k: questions.append(text) or (True, questions.replace))
    return questions


def translated_page(settings, sample_page, translator=None):
    cache = CacheStore(settings.cache_dir).open("Again", "m")
    p = Pipeline(settings, ocr=FakeOcr(), translator=translator or DictTranslator(EN_TEXTS, default="ok"), cache=cache)
    result = p.process(sample_page)
    p.set_translation(result, result.regions[0], TYPED)
    return p, cache, result


def test_translate_again_cancelled_keeps_the_translations(settings, sample_page, asked):
    p, cache, result = translated_page(settings, sample_page)
    before = sorted(on_disk(cache))
    cancel = threading.Event()
    cancel.set()
    w = Again(p, result, cancel)
    w.retranslate_page()
    assert asked and "page_cancelled" in w.kinds() and w.kinds()[-1] == "translate_done"
    assert sorted(on_disk(cache)) == before and TYPED in before
    assert sorted(b.text for b in CacheStore(settings.cache_dir).open("Again", "m").pages[0].bubbles) == before


def test_translate_again_with_the_model_gone_keeps_them_and_shows_them(settings, sample_page, asked):
    from taslation.translate import TranslationError

    p, cache, result = translated_page(settings, sample_page)
    before = sorted(on_disk(cache))

    class Down(DictTranslator):
        def translate_page(self, *_a, **_k):
            raise TranslationError(Message("ollama.unreachable", url="http://127.0.0.1:50400"))

    p.translator = Down({})
    w = Again(p, result)
    w.retranslate_page()
    assert sorted(on_disk(cache)) == before
    shown = dict(w.posted)["result"]["result"]
    assert TYPED in [r.translated_text for r in shown.regions] and shown.error


def test_translate_again_that_fails_keeps_them(settings, sample_page, asked):
    p, cache, result = translated_page(settings, sample_page)
    before = sorted(on_disk(cache))
    p.process = lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("the job broke"))
    with pytest.raises(RuntimeError):
        Again(p, result).retranslate_page()
    assert sorted(on_disk(cache)) == before


def test_translate_again_replaces_them_once_something_is_translated_but_the_corrected_line(settings, sample_page, asked):
    p, cache, result = translated_page(settings, sample_page)
    before = len(p.translator.calls)
    w = Again(p, result)
    w.retranslate_page()
    asked_for = [text for call in p.translator.calls[before:] for text in call]
    assert "1 line(s) you corrected" in asked[0]
    assert TYPED in on_disk(cache) and len(cache) == 1 and len(on_disk(cache)) == len(result.translated)
    assert result.regions[0].source_text not in asked_for and asked_for  # the corrected line is not asked for
    [page] = CacheStore(settings.cache_dir).open("Again", "m").pages
    assert not page.incomplete and [b.text for b in page.bubbles if b.edited] == [TYPED]


def test_translate_again_with_the_box_ticked_replaces_the_corrected_line_too(settings, sample_page, asked):
    p, cache, result = translated_page(settings, sample_page)
    asked.replace = True
    Again(p, result).retranslate_page()
    assert TYPED not in on_disk(cache) and len(cache) == 1 and on_disk(cache)
    assert not cache.corrections()


def test_translate_again_on_a_page_without_corrections_asks_the_plain_question(settings, sample_page, asked):
    cache = CacheStore(settings.cache_dir).open("Again", "m")
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS, default="ok"), cache=cache)
    result = p.process(sample_page)
    Again(p, result).retranslate_page()
    assert asked == ["Translate this page again? Its present translations are replaced."]


def test_a_job_begun_or_a_page_turned_while_the_question_was_up_stops_it(settings, sample_page, monkeypatch):
    p, cache, result = translated_page(settings, sample_page)
    before = sorted(on_disk(cache))
    w = Again(p, result)
    for change in (lambda: setattr(w, "busy", True), lambda: setattr(w, "last_result", object())):
        monkeypatch.setattr(caches, "ask", lambda *_a, change=change, **_k: change() or True)
        monkeypatch.setattr(caches, "ask_choice", lambda *_a, change=change, **_k: change() or (True, False))
        w.busy, w.last_result = False, result
        w.retranslate_page()
        assert w.posted == [] and sorted(on_disk(cache)) == before


# ------------------------------------------------------------------ a save that fails
def full_disk(*_a, **_k):
    raise OSError(errno.ENOSPC, "No space left on device")


def test_a_failed_save_is_said(settings, sample_page, sample_page2, monkeypatch):
    cache = CacheStore(settings.cache_dir).open("Full", "m")
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS, default="ok"), cache=cache)
    assert p.save_error == ""
    real = cachemod.write_atomic
    monkeypatch.setattr(cachemod, "write_atomic", full_disk)
    # the window: the status line, after the page
    w = Again(p, None)
    w._job_translate(sample_page, "Full", "m", "English")
    assert p.save_error == "No space left on device" and p.pages_not_saved and cache.dirty
    said = [data for kind, data in w.posted if kind == "status"]
    assert len(said) == 1 and said[0]["values"] == {"error": "No space left on device"}
    own = [kind for kind, data in w.posted if not data.get("reading")]
    assert own[-3:] == ["result", "status", "translate_done"]
    # (beside them, normal reading's: the page told as it goes, `backlog.Tracking` - its small picture for the right
    # pane's column once its first line is on its way to the window, its end after the result)
    reading = [(kind, data.get("stage"), data.get("state")) for kind, data in w.posted if data.get("reading")]
    assert reading == [("page_stage", "read", "working"), ("page_on_show", None, None),
                       ("page_stage", "read", "done"), ("page_stage", "translate", "working"),
                       ("page_thumb", None, None), ("page_stage", "translate", "done")]
    kinds = w.kinds()
    assert kinds.index("result") < kinds.index("page_stage", kinds.index("result"))  # (done: after it)
    assert kinds.index("translated") < kinds.index("page_thumb")  # (the first line first, then the picture)
    # closing the window: one more try, and a warning when it fails too
    warned: list[str] = []
    monkeypatch.setattr(caches, "tell", lambda _parent, text, **_k: warned.append(text))
    app_mod.last_save(p, object())
    assert len(warned) == 1 and "No space left on device" in warned[0]
    # a save that works writes what waited, and all is well again
    monkeypatch.setattr(cachemod, "write_atomic", real)
    app_mod.last_save(p)
    assert len(warned) == 1 and not cache.dirty and on_disk(cache)
    p._save_page(cache.pages[0].fingerprint, cache.pages[0].aspect, cache.pages[0].bubbles)
    assert p.save_error == ""
    w.posted.clear()
    w._job_translate(sample_page, "Full", "m", "English")
    assert "status" not in w.kinds()


def test_annotations_that_cannot_be_saved_are_said_too(settings, sample_page, monkeypatch):
    annotations = AnnotationStore(settings.annotations_dir).open("Locked")
    p = Pipeline(settings, ocr=FakeOcr(), translator=None, annotations=annotations)
    monkeypatch.setattr(annotations, "save", lambda: full_disk())
    p.save_annotations()
    assert p.save_error and not p.pages_not_saved


def test_with_no_secret_store_nothing_is_written_and_the_session_saves_nothing(settings, sample_page, as_system,
                                                                                monkeypatch, tmp_path):
    """Linux with no Secret Service (a server, the runners, a desktop without a keyring): the real store's code asked
    over a session bus that is not there (on Windows, where the package is not installed, the same refusal for that
    reason). The page is translated and shown all the same, quickly; nothing is written - no file, no temporary one,
    nothing in plain text instead. The first refused save holds the session (`protect.hold`): the banner says once that
    this session saves nothing ("held"), no status line repeats it at every page, the store is not asked again (no
    prompt at every page), and the close adds no box. The memory stand-in of the secret store (TASLATION_KEYSTORE,
    tests/conftest.py) is off for this test alone, and no store of a person's is ever asked: the bus named is a path
    in the test's own folder."""
    from taslation import osys, protect
    from taslation.osys import keystore

    as_system(osys.LINUX)  # (protect's: the key format; the store's: the Secret Service)
    monkeypatch.delenv(keystore.STORE_ENV, raising=False)
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", f"unix:path={tmp_path / 'no-session-bus'}")
    keystore.forget()
    try:
        started = time.monotonic()
        why = protect.missing()
        assert not protect.available() and "no secret store answered" in why, why
        cache = CacheStore(settings.cache_dir).open("Unkeyed", "m")
        p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS, default="ok"), cache=cache)
        w = Again(p, None)
        w._job_translate(sample_page, "Unkeyed", "m", "English")
        assert time.monotonic() - started < 10  # (a refusal, not a wait for a bus)
        result = next(data["result"] for kind, data in w.posted if kind == "result")
        assert any(r.translated_text in EN_TEXTS.values() for r in result.regions)  # (shown all the same)
        assert p.save_unprotected and "cannot protect saved files" in p.save_error and cache.dirty
        assert protect.held() and w.kinds().count("held") == 1
        assert "status" not in w.kinds()  # (the banner says it, once: `status.keyring_line`)
        written = [f for f in settings.state_dir.rglob("*") if f.is_file()]
        for f in written:  # (what the window's start may leave, ui.json and the like: no line of the page in it)
            data = f.read_bytes()
            assert not any(text.encode("utf-8") in data for text in (*EN_TEXTS, *EN_TEXTS.values())), f
        assert not [f for f in written if f.is_relative_to(settings.cache_dir)], written
        # the next page: nothing asked of the store, nothing said again
        monkeypatch.setattr(keystore, "sealing_key", lambda: pytest.fail("the store was asked again"))
        w.posted.clear()
        w._job_translate(sample_page, "Unkeyed", "m", "English")
        assert "held" not in w.kinds() and "status" not in w.kinds()
        warned: list[str] = []
        monkeypatch.setattr(caches, "tell", lambda _parent, text, **_k: warned.append(text))
        app_mod.last_save(p, object())  # the window's close: refused too, and nothing more said
        assert warned == [] and cache.dirty
        assert not [f for f in settings.cache_dir.rglob("*") if f.is_file()]
        # a full disk in a session that saves (another start, its store answering) is said in its own words again
        protect.hold("")
        monkeypatch.setenv(keystore.STORE_ENV, keystore.MEMORY)
        monkeypatch.setattr(keystore, "sealing_key", KEYSTORE_SEALING_KEY)
        monkeypatch.setattr(cachemod, "write_atomic", full_disk)
        assert not p._save_store("cache", cache) and not p.save_unprotected
        w.posted.clear()
        w._say_failed_save()
        said = [data for kind, data in w.posted if kind == "status"]
        assert len(said) == 1 and "disk space" in said[0]["key"], said
    finally:
        protect.hold("")
        keystore.forget()


def test_on_windows_a_save_data_protection_refuses_is_said_at_every_page(settings, monkeypatch):
    """Windows (DPAPI) is never held: a refused save is said in the status line, the translations kept in memory until
    a save works, as ever."""
    from taslation import osys, protect

    monkeypatch.setattr(osys, "family", lambda platform=None: osys.WINDOWS)
    p = SimpleNamespace(save_error="Windows data protection did not answer", save_unprotected=True)
    w = Again(p, None)
    for _ in range(2):
        w._say_failed_save()
    said = [data for kind, data in w.posted if kind == "status"]
    assert len(said) == 2 and "protected or not at all" in said[0]["key"] and not protect.held()


# ------------------------------------------------------------------ a replacement and its undo
def test_the_undo_gives_a_replacement_its_text_back(settings):
    cache = CacheStore(settings.cache_dir).open("Undo", "m")
    bubble = CachedBubble(box=(0.1, 0.1, 0.3, 0.3), text="Old.", flags=["long"])
    cache.add(CachedPage("a" * 80, 0.7, [bubble], seq=-1))
    made = cache.put_texts([TextEdit("a" * 80, bubble.box, "Old.", "New.")])
    assert bubble.text == "New." and bubble.flags == ["long"]
    cache.put_texts([e.undone() for e in made])
    assert bubble.text == "Old."
    cache.put_texts(made)  # made again
    assert bubble.text == "New."


# ------------------------------------------------------------------ the reader's order
def test_a_cached_page_keeps_the_readers_order(settings, sample_page):
    cache = CacheStore(settings.cache_dir).open("Order", "m")
    annotations = AnnotationStore(settings.annotations_dir).open("Order")
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS, default="ok"), cache=cache, annotations=annotations)
    first = p.process(sample_page)
    wanted = list(reversed(first.regions))
    assert p.set_reading_order(first, wanted)
    again = p.process(sample_page)
    assert again.cache_hits and [r.bbox for r in again.regions] == [r.bbox for r in wanted]


# ------------------------------------------------------------------ a model or an engine that is not installed
def test_a_model_not_installed_goes_to_install_cmd(settings):
    """(install.cmd on Windows, install.sh on Linux and macOS: `taslation.systemtexts`)"""
    error = failed_message(EngineFailed(llama_server.CODE_NO_MODEL), "qwen3.5:4b")
    assert error.code == "ollama.model_missing" and installer() in str(error)
    assert fatal(error) and not worth_asking_again(error)  # the next request fails the same
    chosen = failed_message(EngineFailed(llama_server.CODE_NO_MODEL), QWEN.id, QWEN, "Turkish")  # (by the language)
    assert chosen.code == "translator.model_missing" and installer() in str(chosen) and fatal(chosen)


def test_an_engine_not_installed_or_that_does_not_start_ends_the_run(settings):
    for code, said in ((llama_server.CODE_NO_ENGINE, "health.ollama_not_installed"),
                       (llama_server.CODE_EXITED, "health.ollama_no_answer"),
                       (llama_server.CODE_NO_ANSWER, "health.ollama_no_answer"),
                       (llama_server.CODE_NO_LIBRARY, "health.engine_library_missing")):
        error = failed_message(EngineFailed(code), QWEN.id)
        assert error.code == said and fatal(error) and not worth_asking_again(error)
    lacking = failed_message(EngineFailed(llama_server.CODE_NO_LIBRARY, "libssl.so.3"), QWEN.id)
    assert dict(lacking.params) == {"library": "libssl.so.3"} and "libssl.so.3" in str(lacking)
