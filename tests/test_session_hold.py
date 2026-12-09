"""A session that saves nothing (`protect.hold`): on Linux and macOS, where no secret store answers at the window's
start or a save is refused by it later, the window goes on translating with empty copies in memory, writes nothing -
neither in plain text nor over the files saved earlier -, asks the store nothing more, never moves or deletes a file it
cannot open (a rename is refused), and says it once in the banner, in this system's words and every language. Windows
(DPAPI) is never held. Window-free: the secret store is the memory stand-in or one that never answers."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from helpers import FakeOcr

from taslation import osys, protect
from taslation.annotations import AnnotationStore, GlossaryStore
from taslation.cache import CachedBubble, CachedPage, CacheStore
from taslation.i18n import CATALOGS, set_language
from taslation.osys import keystore
from taslation.pipeline import Pipeline
from taslation.rename import RenameRefused, Stores, rename_book
from taslation.translate import DictTranslator
from taslation.ui import status
from taslation.ui.app import protect_saved_files
from taslation.ui.jobs import JobsMixin

BOOK = "Harbor Lights 3"
SERIES = "Harbor Lights"
LINE = "A line kept in the saved file."
FP_A, FP_B = "a" * 80, "b" * 80


@pytest.fixture
def linux(monkeypatch):
    """Linux, with the memory stand-in of the secret store; the hold let go after the test."""
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    monkeypatch.setattr(keystore, "family", lambda platform=None: osys.LINUX)
    monkeypatch.setenv(keystore.STORE_ENV, keystore.MEMORY)
    keystore.forget()
    yield
    protect.hold("")
    keystore.forget()
    set_language("en")


def _page(fp: str, text: str) -> CachedPage:
    return CachedPage(fingerprint=fp, aspect=0.71, bubbles=[CachedBubble(box=(0.1, 0.1, 0.2, 0.2), text=text)])


def _saved(settings) -> dict:
    """A cache, the book's marks and its series sheet saved sealed; their bytes, by path."""
    cache = CacheStore(settings.cache_dir).open(BOOK, "m")
    cache.add(_page(FP_A, LINE))
    cache.save()
    marks = AnnotationStore(settings.annotations_dir).open(BOOK)
    marks.add_box(FP_A, 0.7, (0.1, 0.1, 0.2, 0.2))
    marks.save()
    sheet = GlossaryStore(settings.glossary_dir).open(SERIES)
    sheet.set("港", "Harbor")
    sheet.save()
    files = {f: f.read_bytes() for f in settings.state_dir.rglob("*.json")}
    assert len(files) == 3 and all(protect.is_protected(data) for data in files.values())
    return files


def _store_down(monkeypatch) -> None:
    """The secret store answers no more (a keyring stopped, a prompt dismissed); the keys read so far forgotten."""
    keystore._known.clear()
    keystore._sealing.clear()
    monkeypatch.setattr(keystore, "backend", lambda: keystore._None("no Secret Service answered (test)"))


def test_a_held_session_reads_its_files_as_none_and_writes_nothing(settings, linux, monkeypatch):
    files = _saved(settings)
    protect.hold("no Secret Service answered (test)")
    monkeypatch.setattr(keystore, "backend", lambda: pytest.fail("the store was asked in a held session"))
    assert not protect.available() and "saves nothing" in protect.missing()
    cache = CacheStore(settings.cache_dir).open(BOOK, "m")
    assert cache.pages == []
    cache.add(_page(FP_B, "This session's line."))
    with pytest.raises(OSError):
        cache.save()
    marks = AnnotationStore(settings.annotations_dir).open(BOOK)
    assert len(marks) == 0
    marks.add_box(FP_B, 0.7, (0.3, 0.3, 0.4, 0.4))
    with pytest.raises(OSError):
        marks.save()
    sheet = GlossaryStore(settings.glossary_dir).open(SERIES)
    assert sheet.is_empty
    sheet.set("灯", "Light")
    with pytest.raises(OSError):
        sheet.save()
    # a rename cannot read the files: refused, nothing moved or deleted
    with pytest.raises(RenameRefused):
        rename_book(Stores.of(settings), BOOK, "Harbor Lights 4")
    assert {f: f.read_bytes() for f in settings.state_dir.rglob("*") if f.is_file()} == files
    # the next session, with its store: everything as it was saved
    protect.hold("")
    monkeypatch.undo()
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    monkeypatch.setattr(keystore, "family", lambda platform=None: osys.LINUX)
    monkeypatch.setenv(keystore.STORE_ENV, keystore.MEMORY)
    again = CacheStore(settings.cache_dir).open(BOOK, "m")
    assert [b.text for page in again.pages for b in page.bubbles] == [LINE]
    assert len(AnnotationStore(settings.annotations_dir).open(BOOK)) == 1
    assert GlossaryStore(settings.glossary_dir).open(SERIES).get("港").rendering == "Harbor"


def test_the_window_start_holds_where_no_store_answers_and_says_so_in_this_systems_words(settings, linux,
                                                                                        monkeypatch):
    _store_down(monkeypatch)
    assert protect_saved_files(settings.state_dir) is None
    assert protect.held() and "no Secret Service answered" in protect.held()
    assert status.keyring_line() == status.KEYRING_LINUX
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.MACOS)
    assert status.keyring_line() == status.KEYRING_MACOS
    set_language("ja")
    assert status.keyring_line() == CATALOGS["ja"][status.KEYRING_MACOS] and "キーチェーン" in status.keyring_line()
    protect.hold("")
    assert status.keyring_line() == ""


def test_windows_is_never_held(monkeypatch):
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.WINDOWS)
    protect.hold("no data protection (test)")
    try:
        assert protect.held() == ""
    finally:
        protect.hold("")


def test_the_notice_is_in_every_language():
    for english in (status.KEYRING_LINUX, status.KEYRING_MACOS):
        for code, catalog in CATALOGS.items():
            if code != "en":
                assert catalog.get(english), (code, english[:40])
    assert "TASlation" in CATALOGS["zh-tw"][status.KEYRING_MACOS]


class Window:
    """What `JobsMixin._ensure_cache` needs of the window: its stores, a pipeline, the events it posts."""

    _ensure_cache = JobsMixin._ensure_cache
    _open_stores = JobsMixin._open_stores
    _hold_saving = JobsMixin._hold_saving

    def __init__(self, settings):
        self.settings = settings
        self.pipeline = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator({}, default="ok"))
        self.translator = SimpleNamespace(target_language="English")
        self.store = CacheStore(settings.cache_dir)
        self.annotation_store = AnnotationStore(settings.annotations_dir)
        self.glossary_store = GlossaryStore(settings.glossary_dir)
        self.posted: list[tuple[str, dict]] = []

    def _post(self, kind, **data):
        self.posted.append((kind, data))


def test_a_store_that_stops_answering_holds_the_session_and_the_book_opens_empty(settings, linux, monkeypatch):
    files = _saved(settings)
    _store_down(monkeypatch)
    w = Window(settings)
    assert w._ensure_cache(BOOK, "m", "English") is True
    assert protect.held() and [kind for kind, _data in w.posted] == ["held"]
    assert w.pipeline.cache is not None and w.pipeline.cache.book == BOOK and w.pipeline.cache.pages == []
    # (said once: the banner; the files neither set aside nor written)
    assert {f: f.read_bytes() for f in settings.state_dir.rglob("*") if f.is_file()} == files
    w.posted.clear()
    assert w._ensure_cache("Harbor Lights 4", "m", "English") is True and w.posted == []


def test_on_windows_a_book_that_cannot_be_opened_is_said_as_ever(settings, monkeypatch):
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.WINDOWS)
    w = Window(settings)

    def refused(*_a, **_k):
        raise protect.Unavailable("Windows data protection did not answer")

    monkeypatch.setattr(w.store, "open", refused)
    assert w._ensure_cache(BOOK, "m", "English") is False
    assert [kind for kind, _data in w.posted] == ["status"] and not protect.held()
