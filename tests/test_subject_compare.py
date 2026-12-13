"""The region editor's Compare, beside its Subject list (`taslation.subjects`): the line asked of the model once with
each subject - I, we, you familiar and polite, he, she, they -, each exactly as Ask again asks it with that subject
(`Pipeline.ask_subjects`: the reading of "Read as:", the same earlier pairs, nothing kept), and the answers listed
under the Subject row, one row per distinct translation labelled with the subjects that gave it; a click on a row puts
its translation in the box as Ask again's answer is put there and sets the Subject list to its subject. An erase-only
region asks nothing, as Ask again does. Headless: no server, no model; the lines are invented."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from test_subjects import LINE, _plamo, _sent
from test_translator_mode import Asker

from taslation.annotations import ERASE_ONLY
from taslation.i18n import CATALOGS, set_language
from taslation.locales.features.subject_compare import TEXTS
from taslation.pipeline import Pipeline, manual_region
from taslation.regions import PageResult
from taslation.subjects import JOIN, KEYS, grouped, joined, row_subject, written
from taslation.translate import TranslationError
from taslation.ui.dialogs import review

# what a stand-in model answers the invented LINE with each subject written ("they": nothing)
ANSWERS = {"i": "Was I Mirea?", "we": "Were we Mirea?", "you-familiar": "You're Mirea, right?",
           "you": "You're Mirea, right?", "he": "He's Mirea, right?", "she": "She's Mirea, right?", "they": ""}


class BySubject:
    """A translator whose answer is the one of the subject written into the line (the facts' ``subject``); what each
    request was sent is kept."""

    name = "by-subject"

    def __init__(self, answers=ANSWERS):
        self.answers = dict(answers)
        self.asked: list[tuple[list[str], str]] = []

    def translate_page(self, texts, context=(), notes="", upcoming=(), meta=None):
        subject = str(((meta or [{}])[0] or {}).get("subject", ""))
        self.asked.append((list(texts), subject))
        return [self.answers.get(subject, "Was it Mirea?") for _t in texts]


def _region(subject="", source=LINE):
    r = manual_region(np.full((300, 400, 3), 255, np.uint8), (20, 20, 198, 199))
    r.status, r.translated_text, r.source_text, r.subject = "translated", "Was it Mirea?", source, subject
    return r


def _page(region):
    return PageResult(image=None, original=None, regions=[region])


# ------------------------------------------------------------------ the pipeline
def test_compare_asks_the_line_once_with_each_subject_exactly_as_ask_again_would(settings):
    def asked(ask, source=LINE):
        tr, caught = _plamo()
        p = Pipeline(settings, ocr=None, translator=tr)
        region = _region("she", source)
        return ask(p, _page(region), region), caught, p, region

    out, caught, p, region = asked(lambda p, res, r: p.ask_subjects(res, r))
    assert [k for k, _t in out] == list(KEYS) and all(t for _k, t in out)
    assert [_sent(c) for c in caught] == [written(LINE, k) for k in KEYS]  # each key once, in the list's order
    for key, prompt in zip(KEYS, caught):  # byte for byte Ask again's request with that subject
        assert asked(lambda p, res, r, k=key: p.ask_again(res, r, subject=k))[1] == [prompt]
    assert region.subject == "she" and region.translated_text == "Was it Mirea?"  # nothing of it kept
    assert p.context_pairs() == []
    # the reading as the person corrected it in "Read as:", the region's own reading untouched
    out, caught, _p, region = asked(lambda p, res, r: p.ask_subjects(res, r, "君だったのか"))
    assert [_sent(c) for c in caught] == [written("君だったのか", k) for k in KEYS] and region.source_text == LINE


def test_compare_answers_by_subject_and_asks_nothing_where_ask_again_asks_nothing(settings):
    tr = BySubject()
    p = Pipeline(settings, ocr=None, translator=tr)
    region = _region("he")
    assert p.ask_subjects(_page(region), region) == [(k, ANSWERS[k]) for k in KEYS]  # ("they": nothing came)
    assert [subject for _texts, subject in tr.asked] == list(KEYS) and region.subject == "he"
    tr.asked.clear()
    stop_after = 2  # the editor closed after the second request: the others are not asked
    assert p.ask_subjects(_page(region), region, stop=lambda: len(tr.asked) >= stop_after) == [
        (k, ANSWERS[k] if i < stop_after else "") for i, k in enumerate(KEYS)]
    assert len(tr.asked) == stop_after
    tr.asked.clear()
    region.tag = ERASE_ONLY  # erase only: never translated, Ask again asks nothing either
    assert p.ask_subjects(_page(region), region) == [(k, "") for k in KEYS] and not tr.asked
    region.tag = ""
    nothing = _region("", source="")
    assert p.ask_subjects(_page(nothing), nothing) == [(k, "") for k in KEYS] and not tr.asked  # no Japanese
    p.translator = None
    assert p.ask_subjects(_page(region), region) == [(k, "") for k in KEYS]  # no model

    class Failing:
        name = "failing"

        def translate_page(self, *_a, **_k):
            raise TranslationError("cannot reach the model (test)")

    p.translator = Failing()
    with pytest.raises(TranslationError):  # as Ask again's: the editor says why
        p.ask_subjects(_page(region), region)


# ------------------------------------------------------------------ the rows
def test_one_row_per_distinct_answer_labelled_with_its_subjects():
    rows = grouped([("they", " We're late. "), ("i", "I'm late."), ("we", "We're late."), ("he", ""),
                    ("you", "You're late."), ("you-familiar", "You're late."), ("she", "She's late."),
                    ("it", "It's late."), ("i", "I'm late.")])
    assert rows == [(("i",), "I'm late."), (("we", "they"), "We're late."), (("you-familiar", "you"), "You're late."),
                    (("she",), "She's late.")]  # (empty and unknown left out, the rows in the list's order)
    assert grouped([]) == [] and grouped([("he", "  ")]) == []
    assert JOIN == " / " and joined(("you-familiar", "you")) == "You (familiar) / You (polite)"
    assert joined(("he",)) == "He" and joined(("it", "she")) == "She"
    assert row_subject(("you-familiar", "you"), "you") == "you"  # the one chosen, where it is the row's
    assert row_subject(("you-familiar", "you"), "he") == "you-familiar" and row_subject(("we",), "") == "we"
    assert row_subject((), "he") == "" and row_subject(("it",), "") == ""
    set_language("ja")
    try:
        assert joined(("you-familiar", "you")) == "あなた（親しい） / あなた（丁寧）"
    finally:
        set_language("en")


def test_every_word_of_compare_is_in_every_language():
    languages = [code for code in CATALOGS if code != "en"]
    for english in (review.COMPARE_WORD, review.COMPARE_TIP, review.ASKING["compare"], review.COMPARED):
        assert english in TEXTS, english
        for code in languages:
            assert TEXTS[english].get(code, "").strip(), (english, code)
            assert CATALOGS[code][english] == TEXTS[english][code]
    for code in languages:  # a button beside the Subject list: a short word
        assert len(CATALOGS[code][review.COMPARE_WORD]) <= 16, code


# ------------------------------------------------------------------ the window
def test_the_window_asks_every_subject_and_hands_the_editor_the_subject_of_each_answer():
    got = []

    def ask_subjects(result, region, source=None, stop=None):
        got.append((source, stop()))
        return [(k, ANSWERS[k]) for k in KEYS]

    w = Asker(lambda *_a: pytest.fail("Ask again asked for Compare"))
    w.pipeline = SimpleNamespace(ask_subjects=ask_subjects)
    answer = {"source": LINE, "subject": "he"}
    assert w._ask_model(SimpleNamespace(), "compare", answer)
    keys = [k for k in KEYS if ANSWERS[k]]
    assert got == [(LINE, False)] and w.events == [
        ("asked", {"mode": "compare", "texts": [ANSWERS[k] for k in keys], "subjects": keys})]
    w.events.clear()
    w._ask_model(SimpleNamespace(), "compare", {"subject": ""})  # (no reading handed: the region's own)
    assert got[-1] == (None, False)
    w._ask_model(SimpleNamespace(), "compare", {"source": LINE, "closed": "yes"})  # the editor closed meanwhile
    assert got[-1] == (LINE, True)
    # the part to set larger, looked for once for answers that are alike
    looked = []
    w = Asker(None)
    w.pipeline = SimpleNamespace(ask_subjects=ask_subjects,
                                 large_of=lambda result, region, text, source: (looked.append(text), (0, 3, 1.5))[1])
    w._ask_model(SimpleNamespace(size_mix=object()), "compare", {"source": LINE})
    assert sorted(looked) == sorted(set(ANSWERS[k] for k in keys))
    assert w.events[0][1]["larges"] == [(0, 3, 1.5)] * len(keys) and w.events[0][1]["subjects"] == keys

    def failing(*_a, **_k):
        raise TranslationError("cannot reach the model (test)")

    w = Asker(None)
    w.pipeline = SimpleNamespace(ask_subjects=failing)
    answer = {"source": LINE}
    w._ask_model(SimpleNamespace(), "compare", answer)
    assert w.events == [("asked", {"mode": "compare", "texts": [], "subjects": []}),
                        ("status", {"text": "cannot reach the model (test)"})]
    assert answer["error"] == "cannot reach the model (test)"


# ------------------------------------------------------------------ the region editor (window tests: the runners)
def _editor(root, region, **kwargs):
    kwargs.setdefault("on_save", lambda data: None)
    return review.EditBubbleDialog(root, region, [], on_drop=lambda: None, **kwargs)


def _rows(d, column):
    return [str(w.cget("text")) for w in sorted(d.compare_frame.grid_slaves(column=column),
                                                 key=lambda w: int(w.grid_info()["row"]))]


def test_compare_lists_the_answers_under_the_subject_and_a_click_takes_one(hidden_root):
    asked = []
    d = _editor(hidden_root, _region("he"), on_ask=lambda mode, answer: (asked.append((mode, answer)), True)[1])
    assert str(d.compare_btn.cget("text")) == "Compare" and d.compare_btn not in d.ask_btns
    assert d.compare_btn.grid_info()["row"] == d.subject_box.grid_info()["row"]  # beside the Subject list
    assert d.body.holds(d.compare_btn) and d.body.holds(d.compare_frame)  # (in the part that scrolls)
    assert not d.compare_frame.winfo_manager() and not d._compared
    d.compare_btn.invoke()
    assert [(m, dict(a)) for m, a in asked] == [("compare", {"source": LINE, "subject": "he"})]
    assert d.busy_var.get() == "Asking the model with each subject..."
    assert all(str(b.cget("state")) == "disabled" for b in (d.save_btn, d.compare_btn, *d.ask_btns, d.drop_btn))
    keys = [k for k in KEYS if ANSWERS[k]]
    d.show_answers("compare", [ANSWERS[k] for k in keys], subjects=keys)
    assert str(d.save_btn.cget("state")) == "normal" and str(d.compare_btn.cget("state")) == "normal"
    assert d.compare_frame.winfo_manager() == "grid" and d.busy_var.get() == review.COMPARED
    assert _rows(d, 1) == ["I", "We", "You (familiar) / You (polite)", "He", "She"]
    assert _rows(d, 2) == ["Was I Mirea?", "Were we Mirea?", "You're Mirea, right?", "He's Mirea, right?",
                           "She's Mirea, right?"]
    assert all(w.bind("<Button-1>") for c in (1, 2) for w in d.compare_frame.grid_slaves(column=c))  # (rows click)
    assert d.compare_var.get() == "3"  # the row of the subject chosen (He) marked
    assert d.text.get("1.0", "end").strip() == "Was it Mirea?" and not d.changed()  # nothing taken yet
    d._compare_radios[2].invoke()  # a click on the row of both "you"s
    assert d.text.get("1.0", "end").strip() == "You're Mirea, right?" and d._data()["asked"]  # as Ask again's
    assert d._data()["subject"] == "you-familiar" and d.compare_var.get() == "2" and d.changed()
    d.subject_var.set("You (polite)")
    d.subject_box.event_generate("<<ComboboxSelected>>")
    assert d.compare_var.get() == "2"
    d._compare_radios[2].invoke()  # the one chosen is the row's: kept
    assert d._data()["subject"] == "you"
    d.subject_var.set("(not set)")
    d.subject_box.event_generate("<<ComboboxSelected>>")
    assert d.compare_var.get() == review.NO_ROW
    d._compare_radios[0].invoke()
    assert d._data()["subject"] == "i" and d.text.get("1.0", "end").strip() == "Was I Mirea?"
    d.text.insert("end", " Really?")  # typed by the person: no longer the model's line as it came
    assert not d._data()["asked"]
    # a reading changed in "Read as:": the rows, answers to another reading, go
    d.source_field.set_text(LINE + "な")
    d.source_field.event_generate("<<Modified>>")
    assert not d._compared and not d.compare_frame.winfo_manager()
    d.compare_btn.invoke()  # pressed again: asked again, with that reading
    assert asked[-1][0] == "compare" and asked[-1][1]["source"] == LINE + "な"
    d.show_answers("compare", [], subjects=[])  # nothing came
    assert d.busy_var.get() == "The model gave no other translation." and not d.compare_frame.winfo_manager()
    d.compare_btn.invoke()
    d.destroy()  # closed while asking: the window stops asking the subjects not asked yet
    assert asked[-1][1]["closed"] == "yes"


def test_compare_takes_the_part_set_larger_reads_first_and_answers_only_its_own_question(hidden_root):
    asked, reads = [], []
    region = _region(source="")
    d = _editor(hidden_root, region, on_ask=lambda mode, answer: (asked.append(mode), True)[1],
                on_read=lambda done: (reads.append(done), True)[1])
    d.show_answers("compare", ["Not asked."], subjects=["i"])  # (an editor that did not ask: takes none)
    assert not d._compared and d.busy_var.get() == ""
    d.compare_btn.invoke()  # no Japanese yet: read first, then asked
    assert len(reads) == 1 and not asked
    reads[0](LINE, "")
    assert asked == ["compare"]
    d.show_answers("compare", ["You're Mirea, right?", "You're Mirea, right?"], [(7, 12, 1.5), (7, 12, 1.5)],
                   subjects=["you-familiar", "you"])
    assert _rows(d, 1) == ["You (familiar) / You (polite)"] and d.compare_var.get() == review.NO_ROW
    d._compare_radios[0].invoke()
    assert d._data()["large"] == (7, 12, 1.5) and d._data()["subject"] == "you-familiar"
    d.ask_btns[0].invoke()  # Ask again meanwhile: the rows wait with the other buttons
    assert str(d._compare_radios[0].cget("state")) == "disabled"
    d.answer["error"] = "cannot reach the model (test)"
    d.show_answers("again", [])
    assert str(d._compare_radios[0].cget("state")) == "normal" and d._compared  # (the rows stay)
    d.destroy()
    d = _editor(hidden_root, _region())  # no model to ask: no Compare
    assert d.compare_btn is None and not d.ask_btns
    d.destroy()
    set_language("ja")
    d = _editor(hidden_root, _region(), on_ask=lambda mode, answer: True)
    assert str(d.compare_btn.cget("text")) == "比べる"
    d.destroy()
