"""The work behind the reader's read ahead (``behind_read_ahead``, `taslation.backlog._ReadAhead`): while a page turned
past is translated, the page whose read comes next is read on a thread of its own beside it - only when a translation
begins and another page waits to be read, one page at a time -, taken up as the translation ends (the next step
translates it, nothing read again), thrown away whole by a turn or when its page leaves the backlog (read from its
frame later, as ever), the page on show getting the readers within one region's read; "on" is the default since
2.0.0; "off", given, the steps are those before it, one at a time; on, what is read, asked and stored is the very
same. Invented lines only (`helpers`).

What a read reads is followed by `Pipeline._ocr_regions`, called once for a page unit's regions on the thread that
reads them (the readings themselves are memoised by their crops: a page read again asks the reader nothing new)."""
from __future__ import annotations

import threading
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from helpers import EN_TEXTS, FakeOcr
from PIL import ImageOps
from test_backlog import _events, _packed, _pipeline

from taslation import analysis
from taslation import backlog as backlog_mod
from taslation.backlog import Backlog, catch_frame
from taslation.config import ConfigError, Settings
from taslation.messages import Cancelled
from taslation.translate import DictTranslator

ROOT = Path(__file__).resolve().parent.parent
AHEAD = "taslation-backlog-ahead"  # (`_ReadAhead`'s thread)


def _main() -> str:
    return threading.current_thread().name


def _ahead_alive() -> bool:
    return any(t.name == AHEAD and t.is_alive() for t in threading.enumerate())


class Reader(FakeOcr):
    """Reads each region by what its crop holds (the same line for the same crop, in whatever order or on whatever
    thread: `test_backlog.ByCrop`), noting when each call ended. On the read-ahead thread a call sets
    ``ahead_began``, waits for ``gate`` while one is given, then takes ``delay`` seconds."""

    def __init__(self, delay: float = 0.0):
        super().__init__()
        self.ended: list[float] = []
        self.ahead_began = threading.Event()
        self.gate: threading.Event | None = None
        self.delay = delay

    def read(self, image):
        if threading.current_thread().name == AHEAD:
            self.ahead_began.set()
            if self.gate is not None:
                self.gate.wait(10)
            if self.delay:
                time.sleep(self.delay)
        self.calls += 1
        digest = sum(np.asarray(image.convert("L"), dtype=np.int64).ravel()[::7]) + image.width * 31 + image.height
        self.ended.append(time.monotonic())
        return self.texts[int(digest) % len(self.texts)]


class Waiting(DictTranslator):
    """`DictTranslator`, its first request answered only once the read ahead has begun (5 s at most): what the read
    ahead does, it does while a translation is under way."""

    def __init__(self, mapping, ocr: Reader):
        super().__init__(mapping)
        self.ocr = ocr
        self.beside: list[bool] = []

    def translate_page(self, texts, *args, **kwargs):
        if not self.beside:
            self.beside.append(self.ocr.ahead_began.wait(5))
        return super().translate_page(texts, *args, **kwargs)


class Holding(DictTranslator):
    """Answers the first line of its first request, then holds it until the step is stopped (a long line on a slow
    server: `test_backlog.Blocking`); later requests are answered as `DictTranslator` answers them."""

    def __init__(self, mapping):
        super().__init__(mapping)
        self.waiting = threading.Event()
        self.held = False

    def translate_page(self, texts, context=(), notes="", upcoming=(), meta=None, on_item=None, cancel=None,
                       on_slow=None):
        if self.held:
            return super().translate_page(texts, context, notes, upcoming, meta, on_item, cancel, on_slow)
        self.held = True
        self.calls.append(list(texts))
        self.kwargs.append({"context": list(context)})
        if on_item is not None and texts:
            on_item(0, self.mapping.get(texts[0], ""))
        self.waiting.set()
        while not cancel.is_set():
            time.sleep(0.005)
        raise Cancelled()


@pytest.fixture
def pages(sample_page, sample_page2):
    """Three pages of their own (the third the first mirrored: another page to the fingerprint)."""
    return [sample_page, sample_page2, ImageOps.mirror(sample_page)]


def _backlog(settings, pages, translator, ocr, book, ahead="off", device="gpu"):
    """A pipeline and its backlog holding *pages* turned past with no page job on them, as the window catches such a
    frame (`backlog.catch_frame`: caught for good, its frame packed, read behind the reader); ``behind_read_ahead``
    *ahead*, the translator on *device* (``translator_device``: the GPU, where the read ahead runs, on every computer
    the tests run on). The pipeline's ``read_on``: the thread of each page unit's reading (`Pipeline._ocr_regions`)."""
    settings.behind_read_ahead = ahead
    settings.translator_device = device
    posted, post = _events()
    b = Backlog(post)
    p = _pipeline(settings, translator, book, ocr=ocr)
    read_on: list[str] = []
    real = p._ocr_regions

    def spy(*args, **kwargs):
        read_on.append(threading.current_thread().name)
        return real(*args, **kwargs)

    p._ocr_regions = spy
    p.read_on = read_on
    window = SimpleNamespace(pipeline=p, _post=post, _backlog=b)
    for image in pages:
        assert catch_frame(window, image, 7) == "caught"
    _packed(b)
    assert len(b.entries) == len(pages) and all(e.frame is not None for e in b.entries)
    return p, b, posted


def _drain(p, b, limit=30):
    done = []
    for _ in range(limit):
        did = b.step(p)
        if not did:
            break
        done.append(did)
    return done


def _stored(p):
    """What the book's cache holds: each page unit's fingerprint, place in the order of first sight, mark and every
    bubble's box, text and flags."""
    return [(pg.fingerprint, pg.seq, pg.incomplete, [(tuple(bb.box), bb.text, tuple(bb.flags)) for bb in pg.bubbles])
            for pg in p.cache.pages]


def _stage_trace(posted):
    return [(d["seq"], d["stage"], d["state"]) for k, d in posted if k == "page_stage"]


def _final_stages(posted):
    return {(seq, stage): state for seq, stage, state in _stage_trace(posted)}


def _run(settings, pages, ahead, book, translator=None, ocr=None, device="gpu"):
    ocr = ocr or Reader()
    translator = translator or DictTranslator(EN_TEXTS)
    p, b, posted = _backlog(settings, pages, translator, ocr, book, ahead, device)
    steps = _drain(p, b)
    return SimpleNamespace(p=p, b=b, posted=posted, steps=steps, ocr=ocr, translator=translator, stored=_stored(p),
                           asked=[(list(c), list(k["context"])) for c, k in zip(translator.calls, translator.kwargs)])


# ------------------------------------------------------------------ off: today's steps
def test_off_works_step_for_step_as_before_the_read_ahead_was_there(settings, pages, monkeypatch):
    """Off (given: "on" is the default since 2.0.0), the backlog's steps are those of before: read, translate, page by
    page on the worker, no thread of its own, nothing noted of a read ahead - the very trace of the translation step
    without its wrapper."""
    assert Settings().behind_read_ahead == "on" and Settings(behind_read_ahead="off").behind_read_ahead == "off"
    analysis.start(None, "on")
    try:
        off = _run(settings, pages, "off", "Off")
        lines = [ln for ln in analysis.records() if ln.get("type") == "behind"]
    finally:
        analysis.stop()
    assert off.steps == ["read", "translate"] * 3 and off.p.read_on == [_main()] * 3
    assert off.b.aheads == {} and not off.b.ahead_waits and not _ahead_alive()
    assert not any(k in ln for ln in lines for k in ("ahead", "ahead_read", "read_ahead", "ahead_wait_ms"))
    assert all(set(ln["stages"]) == {"translate"} for ln in lines if ln["step"] == "translate")
    # (the translation step as it was before the read ahead: its wrapper and the start left out)
    monkeypatch.setattr(Backlog, "_translate", Backlog._translate_page)
    monkeypatch.setattr(Backlog, "_start_ahead", lambda self, *a: None)
    before = _run(settings, pages, "off", "Before")
    assert before.steps == off.steps and before.p.read_on == off.p.read_on and before.asked == off.asked
    assert before.ocr.calls == off.ocr.calls and [s[1:] for s in before.stored] == [s[1:] for s in off.stored]
    assert _stage_trace(before.posted) == _stage_trace(off.posted)


def test_with_the_translator_on_the_processor_on_reads_after_the_translation_as_off(settings, pages, monkeypatch):
    """"on" with the translator on the processor (``translator_device`` "cpu"): the steps of "off", nothing read ahead
    (there it made the page on show slower: tools/behind_replay.py --processor-only, docs/DEVELOPMENT.md); where the
    translator runs is asked once in the backlog's life, and a GPU the engine was found unable to use since ends it."""
    asked: list = []
    real = backlog_mod.translator_on_gpu

    def on_gpu(s):
        asked.append(s.translator_device)
        return real(s)

    monkeypatch.setattr(backlog_mod, "translator_on_gpu", on_gpu)
    cpu = _run(settings, pages, "on", "Processor", device="cpu")
    off = _run(settings, pages, "off", "Off")
    assert cpu.steps == off.steps == ["read", "translate"] * 3 and cpu.p.read_on == off.p.read_on
    assert cpu.b.aheads == {} and not cpu.b.ahead_waits and cpu.b._translator_gpu is False
    assert cpu.asked == off.asked and [s[1:] for s in cpu.stored] == [s[1:] for s in off.stored]
    assert asked == ["cpu"]  # (once for the three translations; "off" never asks)
    assert not backlog_mod.translator_on_gpu(Settings(translator_device="cpu"))
    assert backlog_mod.translator_on_gpu(Settings(translator_device="gpu"))
    from taslation.ocr import place

    monkeypatch.setattr(place, "translator_on_processor", lambda: True)  # (the GPU found unusable meanwhile)
    gpu = _run(settings, pages, "on", "Unusable")
    assert gpu.b.aheads == {} and gpu.steps == off.steps and gpu.b._translator_gpu is True


# ------------------------------------------------------------------ on: beside the translation, taken up
def test_the_next_page_is_read_beside_a_translation_and_its_translation_follows_with_nothing_read_again(settings,
                                                                                                       pages):
    ocr = Reader()
    translator = Waiting(EN_TEXTS, ocr)
    p, b, _posted = _backlog(settings, pages[:2], translator, ocr, "Beside", "on")
    assert b.step(p) == "read"  # (the first page: no translation under way, nothing read ahead)
    assert p.read_on == [_main()]
    second = b.entries[1]
    assert b.step(p) == "translate"
    assert translator.beside == [True]  # (its first request answered while the next page was read)
    assert p.read_on == [_main(), AHEAD] and b.aheads == {"kept": 1} and len(b.ahead_waits) == 1
    assert second in b.entries and second.ahead and second.units and second.frame is None and second.raw is None
    assert second.read and second.found is None and second.screen.stages["read"] == "done"
    calls = ocr.calls
    assert b.step(p) == "translate"  # (straight to its translation: no read step, nothing read again)
    assert p.read_on == [_main(), AHEAD] and ocr.calls == calls and not second.ahead and not b.entries
    assert b._ahead is None and b.step(p) == "" and not _ahead_alive()
    alone = _run(settings, pages[:2], "off", "Alone")  # (each region read once, as reading it after the translation)
    assert ocr.calls == alone.ocr.calls and [s[1:] for s in _stored(p)] == [s[1:] for s in alone.stored]


def test_no_read_ahead_without_another_page_to_read_and_one_page_at_a_time(settings, pages, monkeypatch):
    one = _run(settings, pages[:1], "on", "One")
    assert one.steps == ["read", "translate"] and one.b.aheads == {} and AHEAD not in one.p.read_on
    # (three pages: beside the first page's translation the second is read, never the third)
    p, b, _posted = _backlog(settings, pages, DictTranslator(EN_TEXTS), Reader(), "Three", "on")
    first, second, third = b.entries
    started: list = []
    real = backlog_mod._ReadAhead.start

    def start(self):
        assert not _ahead_alive()  # (one at a time)
        started.append(self.entry)
        return real(self)

    monkeypatch.setattr(backlog_mod._ReadAhead, "start", start)
    assert b.step(p) == "read" and b.step(p) == "translate"
    assert started == [second] and third.frame is not None and third.units is None
    assert b.step(p) == "translate" and started == [second, third]  # (the second's translation: the third beside it)
    assert b.step(p) == "translate" and started == [second, third] and b.step(p) == ""
    assert b.aheads == {"kept": 2} and p.read_on == [_main(), AHEAD, AHEAD]


def test_no_read_ahead_where_the_next_step_is_no_read_from_a_frame(settings, pages):
    """The page after is read already (its translation left), or its read was stopped half-way (taken up where it
    stopped): its step is no read from the frame, and nothing is read ahead - the order of work is never changed."""
    p, b, _posted = _backlog(settings, pages, DictTranslator(EN_TEXTS), Reader(), "Made", "on")
    assert b.step(p) == "read"
    first, second, third = b.entries
    assert b._after(first) is second
    frame = second.frame
    second.units, second.frame = [], None  # (read already: only its translation left)
    assert b._after(first) is None
    second.units, second.frame, second.found = None, frame, []  # (a read stopped half-way)
    assert b._after(first) is None


# ------------------------------------------------------------------ the very same
def test_on_reads_asks_and_stores_the_very_same_as_off(settings, pages):
    off = _run(settings, pages, "off", "Same off")
    on = _run(settings, pages, "on", "Same on")
    assert on.steps == ["read", "translate", "translate", "translate"] and on.b.aheads == {"kept": 2}
    assert on.p.read_on == [_main(), AHEAD, AHEAD] and off.p.read_on == [_main()] * 3
    assert on.stored and [s[1:] for s in on.stored] == [s[1:] for s in off.stored]  # (the same lines, order, marks)
    assert [s[0] for s in on.stored] == [s[0] for s in off.stored]
    assert on.asked == off.asked  # (every request with the same lines and the same pairs before it)
    assert on.ocr.calls == off.ocr.calls
    assert _final_stages(on.posted) == _final_stages(off.posted)
    assert list(on.p._book_sizes) == list(off.p._book_sizes)  # (the character sizes sampled, in the same order)
    assert on.p.last_seq == off.p.last_seq


# ------------------------------------------------------------------ a turn
def _held_step(p, b):
    """The step translating the first page run on a thread of its own (the worker's), its request held."""
    out: dict = {}
    thread = threading.Thread(target=lambda: out.setdefault("did", b.step(p)), daemon=True)
    thread.start()
    return thread, out


def test_a_turn_stops_the_translation_and_the_read_ahead_and_the_page_is_read_again_later(settings, pages):
    ocr = Reader()
    translator = Holding(EN_TEXTS)
    p, b, _posted = _backlog(settings, pages[:2], translator, ocr, "Turned", "on")
    assert b.step(p) == "read"
    second = b.entries[1]
    ocr.gate = threading.Event()
    thread, out = _held_step(p, b)
    assert translator.waiting.wait(5) and ocr.ahead_began.wait(5)  # (its read ahead under way: in a region's read)
    p.stop_warm()  # (a turn: `ui.live._stop_behind`, as a page job's start does)
    ocr.gate.set()
    thread.join(10)
    assert out["did"] == "stopped" and not _ahead_alive()
    assert b.aheads == {"stopped": 1} and b.wait_stats()["n"] == 1
    # (nothing of it kept: its frame waits to be read from the start, as ever)
    assert second.frame is not None and second.found is None and second.read is None and second.units is None
    assert not second.ahead and second.screen.stages["read"] == "waiting" and p.read_on == [_main(), AHEAD]
    ocr.gate = None
    assert _drain(p, b) == ["translate", "translate"]  # (the first page's rest - the second read beside it again -,
    assert b.aheads == {"stopped": 1, "kept": 1} and not b.entries and not b.resumes  # then the second's)
    assert p.read_on == [_main(), AHEAD, AHEAD]  # (read from the start: no read stopped half-way taken up)
    alone = _run(settings, pages[:2], "off", "Turned alone")
    assert [s[1:] for s in _stored(p)] == [s[1:] for s in alone.stored]


def test_the_page_on_show_gets_the_readers_within_one_regions_read(settings, pages):
    """A turn while a page is read ahead: the step ends once the region in hand is read - the readers free, nothing
    read after -, not once the page is."""
    whole = _run(settings, pages[1:2], "off", "Whole").ocr.calls  # (the reader's calls a read of the page takes)
    ocr = Reader(delay=0.05)
    translator = Holding(EN_TEXTS)
    p, b, _posted = _backlog(settings, pages[:2], translator, ocr, "Bound", "on")
    assert b.step(p) == "read"
    p._ocr_memo.clear()  # (the second page's reads asked of the reader: none from the first page's)
    thread, out = _held_step(p, b)
    assert translator.waiting.wait(5) and ocr.ahead_began.wait(5)
    time.sleep(0.02)  # (inside its first region's read)
    turned = time.monotonic()
    p.stop_warm()
    thread.join(10)
    ended = time.monotonic()
    assert out["did"] == "stopped" and not _ahead_alive()
    after = [t for t in ocr.ended if t > turned]
    assert len(after) <= 3 < whole  # (the region in hand - its readers' calls - and no more of the page)
    assert all(t <= ended for t in ocr.ended) and ended - turned < 0.05 * 3 + 0.5
    assert b.waits[-1] < 0.05 * 3 + 0.5


def test_a_read_ahead_whose_page_left_the_backlog_is_thrown_away(settings, pages):
    class Drops(DictTranslator):
        def __init__(self, mapping, b_of, ocr):
            super().__init__(mapping)
            self.b_of, self.ocr = b_of, ocr

        def translate_page(self, texts, *args, **kwargs):
            if not self.calls:
                assert self.ocr.ahead_began.wait(5)
                self.b_of().drop("another viewer window")  # (the window's thread, as the translation goes on)
            return super().translate_page(texts, *args, **kwargs)

    holder: dict = {}
    ocr = Reader()
    p, b, _posted = _backlog(settings, pages[:2], Drops(EN_TEXTS, lambda: holder["b"], ocr), ocr, "Left", "on")
    holder["b"] = b
    assert b.step(p) == "read"
    second = b.entries[1]
    assert b.step(p) == "translate"
    assert b.aheads == {"left": 1} and not b.entries and not second.ahead and second.units is None


def test_a_read_ahead_whose_page_left_before_its_first_look_never_tells_it_at_work(settings, pages):
    """A page let go (`_make_room`: told "missed", its entry gone, its screen kept) between the start of its read ahead
    and the read ahead's first look is never told "working" after that: its screen would stay told at work, for nothing
    of the backlog's tells it again."""
    from taslation.backlog import Preempt, _ReadAhead

    p, b, posted = _backlog(settings, pages[:2], DictTranslator(EN_TEXTS), Reader(), "Left", "on")
    entry = b.entries[1]
    with b._lock:
        b.entries.remove(entry)  # (let go: its frame not yet released - the moment between the two)
    b.tell(entry.screen, "read", "missed")
    ahead = _ReadAhead(b, p, entry, Preempt()).start()
    ahead.thread.join(10)
    assert not ahead.thread.is_alive() and ahead.why == "no_frame" and not ahead.complete
    assert entry.screen.stages.get("read") == "missed" and p.read_on == []  # (nothing read, nothing told)
    assert ("working" not in [d["state"] for k, d in posted if k == "page_stage" and d["seq"] == entry.screen.seq])


@pytest.mark.parametrize("change", ["sizes", "settings"])
def test_a_read_ahead_is_not_taken_once_what_a_read_depends_on_changed(settings, pages, change):
    """The book's character sizes (a page read meanwhile) or a setting changed after it was read: the page is read
    from its frame as ever, after the translation."""
    class Changes(DictTranslator):
        def __init__(self, mapping, p_of, ocr):
            super().__init__(mapping)
            self.p_of, self.ocr = p_of, ocr

        def translate_page(self, texts, *args, **kwargs):
            if not self.calls:
                assert self.ocr.ahead_began.wait(5)
                while _ahead_alive():
                    time.sleep(0.01)  # (read whole: what is compared is what it read with)
                if change == "sizes":
                    self.p_of()._add_sizes([12.0])
                else:
                    self.p_of()._base_settings.white_threshold -= 1
            return super().translate_page(texts, *args, **kwargs)

    holder: dict = {}
    ocr = Reader()
    p, b, _posted = _backlog(settings, pages[:2], Changes(EN_TEXTS, lambda: holder["p"], ocr), ocr, "Changed", "on")
    holder["p"] = p
    assert b.step(p) == "read"
    second = b.entries[1]
    assert b.step(p) == "translate"
    assert b.aheads == {change: 1} and second.frame is not None and second.units is None and second.found is None
    assert second.screen.stages["read"] == "waiting" and p.read_on == [_main(), AHEAD]
    assert b.step(p) == "read" and p.read_on == [_main(), AHEAD, _main()]  # (read from its frame, as ever)
    assert b.step(p) == "translate" and not b.entries


# ------------------------------------------------------------------ the analysis log
def test_the_read_ahead_has_its_own_line_and_the_translation_says_it_found_the_page_read(settings, pages):
    analysis.start(None, "on")
    try:
        on = _run(settings, pages[:2], "on", "Lines")
        lines = [ln for ln in analysis.records() if ln.get("type") == "behind"]
        summary = analysis.behind_lines(lines)
    finally:
        analysis.stop()
    assert on.steps == ["read", "translate", "translate"]
    reads = [ln for ln in lines if ln["step"] == "read"]
    assert [bool(ln.get("ahead")) for ln in reads] == [False, True]
    ahead = reads[1]
    assert ahead["did"] == "read" and ahead["outcome"] == "done" and "requests" not in ahead and ahead["units"] >= 1
    assert {"fingerprint", "detect", "ocr"} <= set(ahead["stages"]) and ahead["ms"] > 0
    first, second = [ln for ln in lines if ln["step"] == "translate"]
    assert first["ahead_read"] == "kept" and first["ahead_wait_ms"] >= 0 and first["ahead_taken_ms"] > 0
    assert set(first["stages"]) == {"translate", "ahead_wait", "ahead_taken"} and not first.get("read_ahead")
    assert second["read_ahead"] is True and "ahead_read" not in second
    said = next(s for s in summary if "read ahead:" in s)
    assert "1 reads beside a translation" in said and "kept 1" in said and "found their page read 1" in said
    assert "pages finished as taken up 0" in said and not first.get("ahead_page_done")


class Silent(Reader):
    """`Reader`, reading nothing once ``silent`` is set: the pages read from then on hold no line to translate."""

    silent = False

    def read(self, image):
        if self.silent:
            self.calls += 1
            return ""
        return super().read(image)


@pytest.mark.parametrize("ahead", ["off", "on"])
def test_a_page_with_no_line_to_translate_read_ahead_is_finished_and_counted_once(settings, pages, ahead):
    """(the replay of 2026-12-02: "pages finished 39" on against 40 off, with the same steps) A page read ahead with
    nothing on it to translate is finished as its read is taken up, within the translation before it - its read
    ahead's line is written by then -: that translation's line says so (``ahead_page_done``), and the summary counts
    it with the pages finished as off counts it on that page's read."""
    ocr = Silent()
    analysis.start(None, "on")
    try:
        p, b, _posted = _backlog(settings, pages[:2], DictTranslator(EN_TEXTS), ocr, f"Silent {ahead}", ahead)
        assert b.step(p) == "read"  # (the first page: its lines)
        ocr.silent = True  # (the second: none)
        done = _drain(p, b)
        lines = [ln for ln in analysis.records() if ln.get("type") == "behind"]
        summary = analysis.behind_lines(lines)
    finally:
        analysis.stop()
    assert not b.entries  # (both pages finished, in either way)
    assert done == (["translate"] if ahead == "on" else ["translate", "read"])
    finished = [ln for ln in lines if ln.get("page_done")] + [ln for ln in lines if ln.get("ahead_page_done")]
    assert len(finished) == 2 and any("pages finished 2" in s for s in summary)
    if ahead == "on":
        translate, = [ln for ln in lines if ln["step"] == "translate"]
        assert translate["page_done"] is True and translate["ahead_page_done"] is True  # (its own page, and the next)
        assert translate["ahead_read"] == "kept" and b.aheads == {"kept": 1}
        assert any("pages finished as taken up 1" in s for s in summary)
    else:
        assert not any(ln.get("ahead_page_done") for ln in lines)


# ------------------------------------------------------------------ the setting
def test_the_setting_is_read_from_the_file_alone_and_documented(tmp_path):
    path = tmp_path / "taslation.toml"
    path.write_text('behind_read_ahead = "on"\n', encoding="utf-8")
    loaded = Settings.from_toml(path)
    assert loaded.behind_read_ahead == "on" and loaded.ignored_keys == ()
    assert backlog_mod.reads_ahead(SimpleNamespace(settings=loaded))
    assert backlog_mod.reads_ahead(SimpleNamespace(settings=Settings()))  # ("on" by default since 2.0.0)
    path.write_text('behind_read_ahead = "off"\n', encoding="utf-8")
    assert not backlog_mod.reads_ahead(SimpleNamespace(settings=Settings.from_toml(path)))  # (the order before it)
    assert not backlog_mod.reads_ahead(SimpleNamespace(settings=SimpleNamespace()))  # (a stand-in's settings: none)
    with pytest.raises(ConfigError):
        Settings(behind_read_ahead="yes").validate()
    example = (ROOT / "taslation.toml.example").read_text(encoding="utf-8")
    assert 'behind_read_ahead = "on"' in example
    for manual in ("docs/MANUAL.md", "docs/MANUAL.ja.md"):
        text = (ROOT / manual).read_text(encoding="utf-8")
        assert "`behind_read_ahead" in text and 'behind_read_ahead = "on"' in text, manual
    from taslation.ui.dialogs import settings as dialog

    assert "behind_read_ahead" not in dialog.KEYS  # (the file's alone)
