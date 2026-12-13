"""The subject a Japanese line leaves out, chosen by the reader in the region editor (`taslation.subjects`): I, we,
you (familiar or polite), he, she or they, kept as a fixed key with the region's other facts (the book's notes, its
export, Ctrl+Z, a formatting pasted across the book), shown in the window's language. The translators get the line
with the subject's Japanese written before it - PLaMo in its prompt, the chat translator in the bubble's "ja" - and
nowhere else: the earlier pairs, the glossary and the Japanese around it are the lines as read, and a line without
one goes byte for byte as before. The line memo keys it, the lines sent as read compare it, a joined run is parted
by a later member's. The editor's Ask again asks with the subject it shows; Save stores it. "you", the one "you"
before the two forms, is the polite one: kept before, it is asked exactly as then. Headless: no server, no model; the
lines are invented."""

from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pytest
from helpers import EN_TEXTS, FakeOcr
from test_translator_mode import Asker, Window

from taslation import linememo, streaming
from taslation.annotations import (FINGERPRINT_HEX_LEN, BookAnnotations, PageAnnotations, RegionNote, RegionStyle)
from taslation.cache import CacheStore
from taslation.i18n import CATALOGS, set_language
from taslation.linememo import material, scope
from taslation.locales.features.subjects import TEXTS
from taslation.pipeline import Pipeline, manual_region
from taslation.regions import region_meta
from taslation.subjects import JAPANESE, KEYS, WORDS, choices, known, of, shown, stored, written
from taslation.translate import ChatTranslator, DictTranslator
from taslation.translate.base import SentPair
from taslation.translate.plamo import PlamoTranslator
from taslation.ui import formats
from taslation.ui.dialogs import review
from taslation.ui.history import _carry_notes, _same_note
import old_export  # (the earlier encrypted export's writer, for the tests alone)

LINE = "ミレアといったか"  # (invented) said to Mirea; translated as one about "she" without a subject


# ------------------------------------------------------------------ the keys, their words and what is written
def test_the_keys_are_fixed_and_what_each_writes_before_the_line():
    assert KEYS == ("i", "we", "you-familiar", "you", "he", "she", "they") and set(JAPANESE) == set(KEYS)
    assert [written(LINE, k) for k in KEYS] == [
        "私は" + LINE, "私たちは" + LINE, "君は" + LINE, "あなたは" + LINE, "彼は" + LINE, "彼女は" + LINE,
        "彼らは" + LINE]
    assert written("君は" + LINE, "you-familiar") == "君は" + LINE
    assert written("君は" + LINE, "you") == "あなたは君は" + LINE  # (only exactly that word counts)
    assert written(LINE, "") == LINE and written(LINE, None) == LINE and written(LINE, "it") == LINE  # (no key)
    assert written("あなたは" + LINE, "you") == "あなたは" + LINE  # never written twice
    assert written("  " + LINE, "you") == "あなたは" + LINE  # (the spaces before the line left out)
    assert written("私は待って\nいたんだ", "we") == "私たちは私は待って\nいたんだ"  # (only exactly that word counts)
    assert written("ずっと待って\nいたんだ", "i") == "私はずっと待って\nいたんだ"  # (a joined run: before its first line)
    assert known(" you ") == "you" and known("You") == "" and known("thou") == "" and known(None) == ""
    assert known("you-familiar") == "you-familiar" and known("you-polite") == "" and known("you familiar") == ""
    assert of({"subject": "he"}) == "he" and of({}) == "" and of(None) == "" and of({"subject": "x"}) == ""


def test_the_list_and_its_words_in_the_windows_language():
    assert choices() == ["(not set)", "I", "We", "You (familiar)", "You (polite)", "He", "She", "They"]
    assert [stored(w) for w in choices()] == ["", *KEYS] and stored("typed") == "" and stored("she") == "she"
    set_language("ja")
    try:
        assert choices() == ["（指定なし）", "私", "私たち", "あなた（親しい）", "あなた（丁寧）", "彼", "彼女", "彼ら"]
        assert stored("あなた（丁寧）") == "you" and stored("あなた（親しい）") == "you-familiar"
        assert stored("あなた") == "" and stored("You (polite)") == "" and shown("they") == "彼ら"
        set_language("de")
        assert len({shown("she"), shown("they"), shown("you")}) == 3  # (sie, sie and Sie told apart)
    finally:
        set_language("en")


def test_every_word_is_in_every_language():
    languages = [code for code in CATALOGS if code != "en"]
    for english in [*(WORDS[k] for k in KEYS), review.SUBJECT_LABEL, review.SUBJECT_TIP]:
        assert english in TEXTS, english
        for code in languages:
            assert TEXTS[english].get(code, "").strip(), (english, code)
            assert CATALOGS[code][english] == TEXTS[english][code]
    for code in languages:  # each language tells the eight entries of the list apart
        words = [CATALOGS[code].get(WORDS[k], WORDS[k]) for k in ("", *KEYS)]
        assert len(set(words)) == len(KEYS) + 1 == 8, (code, words)
        assert all(len(w) <= 24 for w in words), (code, words)  # (no wider than the Speaker field above it)
    assert WORDS[""] == review.REGION_KIND_WORDS[""]  # (none: the Kind list's word, no new one)


# ------------------------------------------------------------------ a fact of the region, kept with its others
def test_a_note_keeps_the_subject_and_a_note_of_before_loads_as_it_did():
    box = [0.1, 0.1, 0.4, 0.3]
    old = {"box": box, "speaker": "Mirea", "kind": "shout", "continues": True, "note": "said to her teacher"}
    note = RegionNote.from_json(old)
    assert note.subject == "" and note.to_json() == old  # byte for byte as before
    with_it = RegionNote.from_json({**old, "subject": "you"})
    assert with_it.subject == "you" and with_it.to_json() == {**old, "subject": "you"}
    assert RegionNote.from_json({"box": box, "subject": "thou"}).subject == ""  # a key this version does not know
    familiar = RegionNote.from_json({**old, "subject": "you-familiar"})
    assert familiar.subject == "you-familiar" and familiar.to_json() == {**old, "subject": "you-familiar"}
    assert not RegionNote(tuple(box), subject="he").is_empty and RegionNote(tuple(box)).is_empty
    page = {"fp": "0" * FINGERPRINT_HEX_LEN, "aspect": 0.7, "add": [], "ignore": [],
            "notes": [old, {"box": [0.5, 0.5, 0.8, 0.7], "subject": "she"}]}
    loaded = PageAnnotations.from_json(page)
    assert [n.subject for n in loaded.notes] == ["", "she"]
    assert json.loads(json.dumps(loaded.to_json(), ensure_ascii=False))["notes"] == page["notes"]


def test_set_note_keeps_the_subject_unless_it_is_given():
    page = PageAnnotations("0" * FINGERPRINT_HEX_LEN, 0.7)
    box = (0.1, 0.1, 0.4, 0.3)
    page.set_note(box, speaker="Mirea", subject="you")
    page.set_note(box, speaker="Mirea", kind="shout")  # (a caller that does not set it: as it was)
    assert page.note_at(box).subject == "you" and page.note_at(box).kind == "shout"
    page.set_note(box, speaker="Mirea", subject="")
    assert page.note_at(box).subject == ""
    page.set_note(box, subject="we")  # a subject alone is a note
    assert page.note_at(box).subject == "we"
    page.set_note(box, subject="")
    assert page.notes == []


def test_the_facts_given_to_the_model_and_the_region_as_it_was():
    r = manual_region(np.full((300, 400, 3), 255, np.uint8), (20, 20, 198, 199))
    r.speaker = "Mirea"
    assert region_meta(r) == {"speaker": "Mirea"} and "subject" not in r.to_dict()
    r.subject = "you"
    assert region_meta(r) == {"speaker": "Mirea", "subject": "you"} and r.to_dict()["subject"] == "you"


def test_undo_and_a_change_across_the_book_tell_the_subject_apart():
    box = (0.1, 0.1, 0.3, 0.3)
    a, b = RegionNote(box, speaker="A"), RegionNote(box, speaker="A", subject="you")
    assert not _same_note(a, b) and _same_note(b, RegionNote(box, speaker="A", subject="you"))
    assert _carry_notes([a], [a], [b])[0].subject == "you" and _carry_notes([b], [b], [a])[0].subject == ""
    style = RegionStyle(bold=True)
    ann = BookAnnotations.__new__(BookAnnotations)
    fp = "0" * 64
    one = PageAnnotations(fp, 0.7, notes=[RegionNote(box, kind="shout", subject="he")])
    ann.pages = [one]
    pages = formats.style_spots(ann, [(fp, 0.7, [box])], style)
    assert (one.notes[0].style, one.notes[0].subject) == (style, "he")  # formatted, its subject as it was
    assert formats.carry_styles(ann, pages, back=True) == 1
    assert (one.notes[0].style, one.notes[0].subject) == (RegionStyle(), "he")


def test_the_export_takes_it_to_another_computer(tmp_path, monkeypatch):
    pytest.importorskip("cryptography")
    from taslation import backup
    from taslation.annotations import AnnotationStore, GlossaryStore
    from taslation.cache import CachedBubble, CachedPage
    from taslation.rename import Stores

    monkeypatch.setitem(backup.KDF, "n", 2 ** 14)
    book, fp, box = "Lantern Quay 1", "a" * 80, (0.1, 0.1, 0.3, 0.2)

    def stores(root):
        return Stores(CacheStore(root / "cache"), AnnotationStore(root / "annotations"),
                      GlossaryStore(root / "glossary"))

    home, laptop = stores(tmp_path / "home"), stores(tmp_path / "laptop")
    cache = home.cache.open(book, "m", "English")
    cache.add(CachedPage(fingerprint=fp, aspect=0.71, seq=-1, bubbles=[CachedBubble(box=box, text="You're Mirea?")]))
    cache.save()
    ann = home.annotations.open(book)
    ann.page(fp, 0.71).set_note(box, speaker="Gard", subject="you")
    ann.save()
    out = tmp_path / "book.stcache"
    old_export.export_books(home, [(book, "English")], out, "correct horse battery staple")
    backup.apply_import(laptop, backup.open_export(out, "correct horse battery staple"))
    note = laptop.annotations.open(book).page(fp, 0.71).note_at(box)
    assert (note.speaker, note.subject) == ("Gard", "you")


# ------------------------------------------------------------------ the pipeline
def _pipeline(settings, ann=None):
    tr = DictTranslator(EN_TEXTS, default="ok")
    cache = CacheStore(settings.cache_dir).open("Book", "m")
    ann = ann if ann is not None else BookAnnotations(settings.state_dir / "annotations" / "Book.json", "Book")
    return Pipeline(settings, ocr=FakeOcr(), translator=tr, cache=cache, annotations=ann), tr


def _with_subject(metas):
    return [m for m in metas if m.get("subject")]


def test_the_subject_reaches_the_model_and_survives_a_reload(sample_page, settings):
    pipeline, tr = _pipeline(settings)
    res = pipeline.process(sample_page, use_cache=False)
    first = res.translated[0]
    assert not any(m.get("subject") for k in tr.kwargs for m in k["meta"])  # a fresh page has none
    assert pipeline.set_region_note(res, first, speaker="Gard", subject="you")
    assert first.subject == "you" and first.translated_text  # (its translation stays until it is asked)
    assert pipeline.set_region_note(res, first, speaker="Gard", kind="shout")  # (the Kind of several: kept)
    assert first.subject == "you"
    pipeline.save_annotations()
    reloaded = BookAnnotations.load(pipeline.annotations.path)
    pipeline2, tr2 = _pipeline(settings, reloaded)
    res2 = pipeline2.process(sample_page, use_cache=False)
    metas = _with_subject(tr2.kwargs[0]["meta"])
    assert len(metas) == 1 and metas[0]["subject"] == "you" and metas[0]["speaker"] == "Gard"
    again = next(r for r in res2.regions if r.bbox == first.bbox)
    assert again.subject == "you" and region_meta(again)["subject"] == "you"
    scanned = [r for u in pipeline2.scan(sample_page, skip_cached=False).units for r in u.regions]  # (the backlog's)
    assert [r.subject for r in scanned if r.subject] == ["you"]
    assert pipeline2.set_region_note(res2, again, speaker="Gard", subject="")
    unit = res2.units[again.unit]
    note = pipeline2.annotations.lookup(unit.fingerprint, unit.aspect, 36).note_at(unit.normalize(again.bbox))
    assert again.subject == "" and note.subject == "" and note.speaker == "Gard"


def test_a_region_moved_keeps_its_subject(sample_page, settings):
    pipeline, _tr = _pipeline(settings)
    res = pipeline.process(sample_page, use_cache=False)
    region = res.translated[0]
    pipeline.set_region_note(res, region, subject="he")
    x0, y0, x1, y1 = region.bbox
    assert pipeline.move_region(res, region, (x0 + 4, y0 + 4, x1 + 4, y1 + 4))
    unit = res.units[region.unit]
    note = pipeline.annotations.lookup(unit.fingerprint, unit.aspect, 36).note_at(unit.normalize(region.bbox))
    assert note is not None and note.subject == "he"


def test_ask_again_asks_with_the_editors_subject_or_the_regions(sample_page, settings):
    pipeline, tr = _pipeline(settings)
    res = pipeline.process(sample_page, use_cache=False)
    region = res.translated[0]
    pipeline.set_region_note(res, region, subject="she")
    pipeline.ask_again(res, region)
    assert tr.kwargs[-1]["meta"][0]["subject"] == "she"  # the region's own
    pipeline.ask_again(res, region, subject="you")
    assert tr.kwargs[-1]["meta"][0]["subject"] == "you" and region.subject == "she"  # the editor's, nothing kept
    pipeline.ask_again(res, region, subject="")
    assert "subject" not in (tr.kwargs[-1]["meta"] or [{}])[0]


# ------------------------------------------------------------------ what the translators are sent
def _plamo():
    tr = PlamoTranslator("http://127.0.0.1:9", seed=3)
    caught: list[str] = []

    def generate(prompt, *_a, **_k):
        caught.append(prompt)
        source = prompt.rsplit("<|plamo:msg|>", 2)[-2].split("<|plamo:tag|>")[0]
        return "\n".join(f"T{i}" for i, _line in enumerate(source.split("\n")))

    tr._generate = generate
    return tr, caught


def _sent(prompt: str) -> str:
    """The line a PLaMo prompt asks to translate."""
    return prompt.rsplit("<|plamo:msg|>", 2)[-2].split("<|plamo:tag|>")[0]


def test_plamo_writes_the_subject_into_the_line_and_the_history_keeps_it_as_read():
    tr, caught = _plamo()
    computed: list = []
    tr.translate_page([LINE, "次だ"], [("前", "Before")], "Premises.", meta=[{"subject": "you"}, {}],
                      computed=computed)
    assert _sent(caught[0]) == "あなたは" + LINE
    assert f"<|plamo:msg|>{LINE}<|plamo:tag|>output" in caught[1]  # the next line's earlier pair: as read
    assert "あなたは" not in caught[1] and _sent(caught[1]) == "次だ"
    assert [tuple(p) for p in computed] == [(LINE, "T0"), ("次だ", "T0")]
    tr2, plain = _plamo()
    tr2.translate_page([LINE, "次だ"], [("前", "Before")], "Premises.")
    tr3, empty = _plamo()
    tr3.translate_page([LINE, "次だ"], [("前", "Before")], "Premises.", meta=[{"subject": ""}, {}])
    assert plain == empty and plain[1] == caught[1]  # without one: byte for byte as before


# the request for LINE after one earlier pair, without a subject, as it was made before "you" had two forms (7d849b92)
BEFORE = ("<|plamo:bos|><|plamo:tag|>dataset<|plamo:msg|>translation<|plamo:tag|>context<|plamo:msg|>Premises."
          "<|plamo:tag|>input<|plamo:key|>lang<|plamo:val|>ja<|plamo:msg|>前<|plamo:tag|>output<|plamo:key|>lang"
          "<|plamo:val|>en<|plamo:msg|>Before<|plamo:tag|>input<|plamo:key|>lang<|plamo:val|>ja<|plamo:msg|>"
          f"{LINE}<|plamo:tag|>output<|plamo:key|>lang<|plamo:val|>en<|plamo:msg|>")


def test_plamo_asks_a_line_without_a_subject_and_with_the_polite_you_as_before_and_the_familiar_with_kimi():
    asked = {}
    for subject in (None, "", "you", "you-familiar"):
        tr, caught = _plamo()
        meta = None if subject is None else [{"subject": subject}]
        tr.translate_page([LINE], [("前", "Before")], "Premises.", meta=meta)
        asked[subject] = caught
    assert asked[None] == asked[""] == [BEFORE]  # byte for byte as before
    assert asked["you"] == [BEFORE.replace(f">{LINE}<", f">あなたは{LINE}<")]  # (the one "you" of before)
    assert asked["you-familiar"] == [BEFORE.replace(f">{LINE}<", f">君は{LINE}<")]  # (and no mark of sex)


def test_a_joined_run_takes_its_first_lines_subject_and_a_later_ones_parts_it():
    run = ["ずっと待って", "いたんだ"]
    tr, caught = _plamo()
    computed: list = []
    out = tr.translate_page(run, [], "", meta=[{"continues": True, "subject": "i"}, {}], computed=computed)
    assert len(caught) == 1 and _sent(caught[0]) == "私はずっと待って\nいたんだ" and out == ["T0", "T1"]
    assert computed == [SentPair("ずっと待って\nいたんだ", "T0\nT1")]  # (the run as read)
    tr, caught = _plamo()
    tr.translate_page(run, [], "", meta=[{"continues": True}, {"subject": "you"}])
    assert [_sent(p) for p in caught] == ["ずっと待って", "あなたはいたんだ"]  # line by line, as speakers that differ
    tr, caught = _plamo()
    tr.translate_page(run, [], "", meta=[{"continues": True}, {}])
    assert [_sent(p) for p in caught] == ["ずっと待って\nいたんだ"]  # (none: joined as ever)


def test_the_chat_translator_writes_it_into_the_bubbles_japanese_alone():
    def content(meta):
        return ChatTranslator().build_messages([LINE, "次だ"], [("前", "Before")], "", ["後だ"], meta=meta)[1]["content"]

    sent = content([{"subject": "you", "speaker": "Gard"}, {}])
    items = json.loads(next(t for t in sent.splitlines() if t.startswith("[{")))
    assert items == [{"id": 1, "ja": "あなたは" + LINE, "speaker": "Gard"}, {"id": 2, "ja": "次だ"}]
    assert "- 前 => Before" in sent and "- 後だ" in sent  # the bubbles around it as read
    assert content(None) == content([{}, {}]) == content([{"subject": ""}, {}])  # without one: as before
    familiar = json.loads(next(t for t in content([{"subject": "you-familiar"}, {}]).splitlines()
                               if t.startswith("[{")))
    assert familiar == [{"id": 1, "ja": "君は" + LINE}, {"id": 2, "ja": "次だ"}]


# ------------------------------------------------------------------ reuse, and the lines sent as read
def test_the_line_memo_keys_the_subject_only_where_there_is_one():
    assert material("待って！") == "1\x1f待って!\x1f\x1f"  # (the key of before, byte for byte)
    assert material("待って！", {"subject": ""}) == material("待って！")
    keys = {material("待って！", {"subject": k}) for k in KEYS}
    assert len(keys) == 7 and material("待って！") not in keys
    assert material("待って！", {"subject": "you"}) == "1\x1f待って!\x1f\x1f\x1fyou"  # (the polite form keys as "you" did)
    assert material("待って！", {"subject": "you", "speaker": "Rio"}) != material("待って！", {"subject": "you"})


def test_a_line_with_a_subject_is_never_answered_from_one_without_nor_the_other_way(settings):
    settings.reuse_lines = True
    tr = DictTranslator({})
    tr.model = "m1"
    cache = CacheStore(settings.cache_dir).open("Harbor Lights 1", "m1", settings.target_language)
    pipeline = Pipeline(settings, ocr=FakeOcr(), translator=tr, cache=cache)
    where = scope(tr, settings.target_language)
    cache.lines.put(where, material("待って！"), "Wait!")
    plan = linememo.plan_for(pipeline, ["待って！", "待って！", "待って！"], [{}, {"subject": "you"}, {"subject": "you"}])
    assert plan.served == {0: "Wait!"} and plan.asked == [1] and plan.copies == {2: 1}
    cache.lines.put(where, material("待って！", {"subject": "you"}), "You wait!")
    plan = linememo.plan_for(pipeline, ["待って！", "待って！"], [{"subject": "you"}, {"subject": "i"}])
    assert plan.served == {0: "You wait!"} and plan.asked == [1]


def test_a_streamed_run_carries_the_subject_and_a_changed_one_is_another_request():
    assert "subject" in streaming.REQUEST_FACTS
    plain = streaming.RunSpec([LINE], [{"page": 0}], [])
    chosen = streaming.RunSpec([LINE], [{"page": 0, "subject": "you"}], [])
    assert plain != chosen and chosen.dicts() == [{"page": 0, "subject": "you"}]
    assert streaming.why_differs(plain, chosen, {LINE}) == "facts"
    assert plain == streaming.RunSpec([LINE], [{"page": 0}], [])  # (a fresh page: as before)


# ------------------------------------------------------------------ the region editor and the window
def _region(subject=""):
    r = manual_region(np.full((300, 400, 3), 255, np.uint8), (20, 20, 198, 199))
    r.status, r.translated_text, r.source_text, r.subject = "translated", "Nice weather.", "いい天気", subject
    return r


def _values(box):
    return [str(v) for v in box.tk.splitlist(box.cget("values"))]


def test_the_editors_list_the_key_it_keeps_and_ask_again(hidden_root):
    asked = []
    d = review.EditBubbleDialog(hidden_root, _region(), [], on_save=lambda data: None, on_drop=lambda: None,
                                on_ask=lambda mode, answer: (asked.append(dict(answer)), True)[1])
    assert _values(d.subject_box) == ["(not set)", "I", "We", "You (familiar)", "You (polite)", "He", "She", "They"]
    assert str(d.subject_box.cget("state")) == "readonly"
    assert d.subject_var.get() == "(not set)" and d._data()["subject"] == "" and not d.changed()
    for word, key in zip(("I", "We", "You (familiar)", "You (polite)", "He", "She", "They"), KEYS):
        d.subject_var.set(word)
        assert d._data()["subject"] == key and d.changed()
    d.subject_var.set("You (polite)")
    d.ask_btns[0].invoke()  # Ask again: with the subject the list shows, before Save stores it
    assert asked == [{"source": "いい天気", "subject": "you"}]
    d.destroy()
    set_language("ja")
    d = review.EditBubbleDialog(hidden_root, _region("he"), [], on_save=lambda data: None, on_drop=lambda: None)
    assert d.subject_var.get() == "彼" and d._data()["subject"] == "he" and not d.changed()
    assert _values(d.subject_box) == ["（指定なし）", "私", "私たち", "あなた（親しい）", "あなた（丁寧）", "彼", "彼女",
                                      "彼ら"]
    d.subject_var.set("（指定なし）")
    assert d._data()["subject"] == "" and d.changed()
    d.destroy()
    d = review.EditBubbleDialog(hidden_root, _region("you"), [], on_save=lambda data: None, on_drop=lambda: None)
    assert d.subject_var.get() == "あなた（丁寧）" and d._data()["subject"] == "you"  # (a "you" kept before)
    assert not d.changed()
    d.subject_var.set("あなた（親しい）")
    assert d._data()["subject"] == "you-familiar" and d.changed()
    d.destroy()


def test_the_window_asks_with_the_editors_subject():
    got = []

    def ask_again(result, region, source=None, subject=None):
        got.append((source, subject))
        return "You're Mirea, right?"

    w = Asker(ask_again)
    w._ask_model(SimpleNamespace(), "again", {"source": LINE, "subject": "you"})
    assert got == [(LINE, "you")] and w.events[0][1]["texts"] == ["You're Mirea, right?"]
    w._ask_model(SimpleNamespace(), "again", {"source": LINE})  # (no subject handed: the region's own)
    assert got[-1] == (LINE, None)
    w = Asker(lambda *_args: "Other.")  # a pipeline of before, without the argument: asked as it was
    w._ask_model(SimpleNamespace(), "again", {"subject": "you"})
    assert w.events == [("asked", {"mode": "again", "texts": ["Other."]})]


def test_save_stores_it_with_the_answer_and_ctrl_z_takes_both_back(sample_page, settings):
    pipeline, _tr = _pipeline(settings)
    w = Window(pipeline, pipeline.process(sample_page, complete=True))
    region = w.last_result.translated[0]
    start = w.state()
    data = {"text": "You're Mirea, right?", "speaker": "", "subject": "you", "kind": "", "continues": False,
            "note": "", "reader_note": "", "style": None, "asked": True}
    w._edit_region(region, data)
    unit = w.last_result.units[region.unit]
    note = pipeline.annotations.lookup(unit.fingerprint, unit.aspect, 36).note_at(unit.normalize(region.bbox))
    assert note.subject == "you" and region.subject == "you" and region.translated_text == "You're Mirea, right?"
    made = w.state()
    w.undo_edit()
    assert w.state() == start and region.subject == "" and not any(
        n.subject for n in pipeline.annotations.lookup(unit.fingerprint, unit.aspect, 36).notes)
    w.redo_edit()
    assert w.state() == made and region.subject == "you"
    w._edit_region(region, {**data, "subject": ""})  # (not set) again
    assert region.subject == ""
    w._edit_region(region, {**data, "subject": "he"})
    w._edit_region(region, {k: v for k, v in data.items() if k != "subject"})  # data without it: kept as it is
    assert region.subject == "he"


def test_the_boxs_label_in_translator_mode_shows_it(hidden_root):
    from taslation.ui.live import LiveViewMixin

    def labels():
        regions = [SimpleNamespace(status="translated", kind="auto", flags=[], speaker=s, subject=k, continues=False,
                                   bbox=(0, 0, 10, 10)) for s, k in (("Gard", "you"), ("", "i"), ("", ""))]
        app = SimpleNamespace(role_var=SimpleNamespace(get=lambda: "translator"), last_result=object(),
                              _noted_regions=lambda: [], _page_regions=lambda: regions, _ordering=None)
        return [label for _box, _colour, label in LiveViewMixin._overlay_items(app)]

    assert labels() == ["Gard [You (polite)]", "[I]", ""]
    set_language("ja")
    assert labels() == ["Gard [あなた（丁寧）]", "[私]", ""]
