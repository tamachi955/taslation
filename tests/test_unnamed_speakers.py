"""The region editor's speaker list goes on after the series sheet's names with a woman, a man and another person -
someone the line does not name (`taslation.speakers`). A region keeps a fixed key for them, the same in every window
language, shown in the window's language in the editor and in a box's label in translator mode. PLaMo's reference
text says "Speaker of the line: a woman" or "a man", and nothing for another person; the chat translator's bubble says
the same. The sheet is never looked up by a key. A typed speaker and the sheet's names go as before, byte for byte;
a region saved before loads as it did. Headless: no server, no model."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from taslation.annotations import FINGERPRINT_HEX_LEN, CharacterSheet, Glossary, PageAnnotations, Premises, RegionNote
from taslation.i18n import CATALOGS, set_language
from taslation.locales.features.speakers import TEXTS
from taslation.pipeline import manual_region
from taslation.review import flags_for
from taslation.speakers import (ANOTHER, MAN, MARK, UNNAMED, WOMAN, WORDS, choices, for_model, is_unnamed, named,
                                shown, stored)
from taslation.terms import _sheet_hits, required_renderings, term_misses
from taslation.translate import ChatTranslator
from taslation.translate.plamo import PlamoTranslator, glossary_for, pfml_prompt
from taslation.ui.dialogs import review

PREMISES_LINE = "先輩、魔導書だ"


def _sheet() -> Glossary:
    """A sheet where two characters call 先輩 differently: with no speaker named, neither form is required."""
    g = Glossary(Path("eval.json"), "series", "English")
    g.set("魔導書", "grimoire")
    g.set_character(CharacterSheet.from_json({"name": "柚葉", "rendering": "Yuzuha", "gender": "female",
                                              "addresses": {"先輩": "Senpai"}}))
    g.set_character(CharacterSheet.from_json({"name": "美咲", "rendering": "Misaki", "gender": "female",
                                              "addresses": {"先輩": "Big Sis"}}))
    return g


# ------------------------------------------------------------------ the keys and their words
def test_the_keys_are_fixed_and_no_typed_name_is_one():
    assert UNNAMED == (WOMAN, MAN, ANOTHER) and all(k.startswith(MARK) for k in UNNAMED)
    assert len(set(UNNAMED)) == 3 and all(is_unnamed(k) for k in UNNAMED)
    assert not any(is_unnamed(n) for n in ("", "柚葉", "Yuzuha", "woman", "A woman", "女"))
    assert stored(MARK + "woman") == "woman"  # (a pasted key is a typed word, its mark taken out)
    assert stored("  Aki ") == "Aki" and stored("") == ""


def test_the_list_is_the_sheets_names_then_a_woman_a_man_another_person():
    assert choices(["柚葉", "Yuzuha"]) == ["柚葉", "Yuzuha", "A woman", "A man", "Another person"]
    assert choices([]) == ["A woman", "A man", "Another person"]  # (no book, no sheet: the three all the same)


def test_every_word_is_in_every_language():
    languages = [code for code in CATALOGS if code != "en"]
    for english in WORDS.values():
        assert english in TEXTS
        for code in languages:
            assert TEXTS[english].get(code, "").strip(), (english, code)
    assert TEXTS["A woman"]["ja"] == "女" and TEXTS["A man"]["ja"] == "男"


def test_a_key_is_shown_in_the_windows_language():
    assert [shown(k) for k in UNNAMED] == ["A woman", "A man", "Another person"]
    set_language("ja")
    try:
        assert [shown(k) for k in UNNAMED] == ["女", "男", "その他"]
        assert shown("柚葉") == "柚葉" and shown("") == ""  # a name as it is
        assert stored("女") == WOMAN and stored("その他") == ANOTHER
        assert stored("女", names=["女"]) == "女"  # a name the sheet has comes before the window's word
    finally:
        set_language("en")
    assert shown(MARK + "child") == "child"  # (a later version's key: its word)


# ------------------------------------------------------------------ the region editor
def _region(speaker=""):
    r = manual_region(np.full((300, 400, 3), 255, np.uint8), (20, 20, 198, 199))
    r.status, r.translated_text, r.source_text, r.speaker = "translated", "Nice weather.", "いい天気", speaker
    return r


def _editor(root, region, speakers=("柚葉", "Yuzuha")):
    return review.EditBubbleDialog(root, region, list(speakers), on_save=lambda data: None, on_drop=lambda: None)


def _values(box):
    return [str(v) for v in box.tk.splitlist(box.cget("values"))]


def test_the_editors_list_and_the_key_it_keeps(hidden_root):
    d = _editor(hidden_root, _region())
    assert _values(d.speaker_box) == ["柚葉", "Yuzuha", "A woman", "A man", "Another person"]
    assert d._data()["speaker"] == "" and not d.changed()
    for word, key in zip(("A woman", "A man", "Another person"), UNNAMED):
        d.speaker_var.set(word)
        assert d._data()["speaker"] == key and d.changed()
    d.speaker_var.set("柚葉")
    assert d._data()["speaker"] == "柚葉"
    d.speaker_var.set("  Somebody typed ")
    assert d._data()["speaker"] == "Somebody typed"  # (as before: the text, trimmed)


def test_a_region_with_a_key_reopens_with_the_word_of_the_windows_language(hidden_root):
    d = _editor(hidden_root, _region(WOMAN))
    assert d.speaker_var.get() == "A woman" and d._data()["speaker"] == WOMAN and not d.changed()
    d.destroy()
    set_language("ja")
    d = _editor(hidden_root, _region(WOMAN))
    assert d.speaker_var.get() == "女" and d._data()["speaker"] == WOMAN and not d.changed()
    assert _values(d.speaker_box)[-3:] == ["女", "男", "その他"]
    d.speaker_var.set("男")
    assert d._data()["speaker"] == MAN
    d.destroy()
    d = _editor(hidden_root, _region("柚葉"))  # a name: as before, whatever the language
    assert d.speaker_var.get() == "柚葉" and d._data()["speaker"] == "柚葉" and not d.changed()


def test_the_boxs_label_in_translator_mode_shows_the_word(hidden_root):
    from taslation.ui.live import LiveViewMixin

    def labels():
        regions = [SimpleNamespace(status="translated", kind="auto", flags=[], speaker=s, continues=False,
                                   bbox=(0, 0, 10, 10)) for s in (WOMAN, "柚葉", "")]
        app = SimpleNamespace(role_var=SimpleNamespace(get=lambda: "translator"), last_result=object(),
                              _noted_regions=lambda: [], _page_regions=lambda: regions, _ordering=None)
        return [label for _box, _colour, label in LiveViewMixin._overlay_items(app)]

    assert labels() == ["A woman", "柚葉", ""]
    set_language("ja")
    assert labels() == ["女", "柚葉", ""]


# ------------------------------------------------------------------ what the translators are told
def _prompt(speaker: str, notes: Premises) -> str:
    """The prompt PLaMo would be sent for PREMISES_LINE with *speaker* (no server: the request is caught)."""
    tr = PlamoTranslator("http://127.0.0.1:9", seed=3)
    caught: list[str] = []
    tr._generate = lambda prompt, *_a, **_k: caught.append(prompt) or "T"
    tr._line(PREMISES_LINE, notes, [("前", "Before")], speaker)
    return caught[0]


def test_the_reference_text_for_each_key_and_for_a_name():
    tr = PlamoTranslator("http://127.0.0.1:9")
    notes = "Premises."
    assert tr._context(notes, WOMAN) == "Premises.\n\nSpeaker of the line: a woman"
    assert tr._context(notes, MAN) == "Premises.\n\nSpeaker of the line: a man"
    assert tr._context(notes, ANOTHER) == "Premises." == tr._context(notes)  # kept and shown, never sent
    assert tr._context(notes, "柚葉") == "Premises.\n\nSpeaker of the line: 柚葉"
    assert tr._context(notes, "Aki", ["次だ"], "a hint") == "Premises.\n\nSpeaker of the line: Aki\n\na hint\n\n次だ"
    assert [for_model(k) for k in UNNAMED] == ["a woman", "a man", ""] and for_model("柚葉") == "柚葉"


def test_a_typed_speaker_and_the_sheets_names_go_byte_for_byte_as_before():
    """The prompt for a speaker typed or picked from the sheet is the one the code before the keys built: the premises,
    "Speaker of the line: <name>", and as glossary the sheet's entries with the form that speaker uses."""
    g = _sheet()
    notes = Premises(g.format(), g)
    for speaker, glossary in (("柚葉", [("魔導書", "grimoire"), ("先輩", "Senpai")]),
                              ("Misaki", [("魔導書", "grimoire"), ("先輩", "Big Sis")]),
                              ("Somebody typed", [("魔導書", "grimoire")])):
        before = pfml_prompt(PREMISES_LINE, "en", notes.strip() + f"\n\nSpeaker of the line: {speaker}",
                             [("前", "Before")], glossary)
        assert _prompt(speaker, notes) == before, speaker
    chat = ChatTranslator().build_messages([PREMISES_LINE], [], "", meta=[{"speaker": "柚葉", "kind": "shout"}])
    assert json.dumps([{"id": 1, "ja": PREMISES_LINE, "speaker": "柚葉", "kind": "shout"}],
                      ensure_ascii=False) in chat[1]["content"]


def test_a_key_goes_as_who_it_is_and_names_no_one_of_the_sheet():
    g = _sheet()
    g.set_character(CharacterSheet.from_json({"name": WOMAN, "addresses": {"先輩": "Not looked up"}}))
    notes = Premises(g.format(), g)
    unnamed = pfml_prompt(PREMISES_LINE, "en", notes.strip() + "\n\nSpeaker of the line: a woman",
                          [("前", "Before")], [("魔導書", "grimoire")])
    assert _prompt(WOMAN, notes) == unnamed  # no form of anyone's for 先輩: no speaker named
    assert _prompt(ANOTHER, notes) == pfml_prompt(PREMISES_LINE, "en", notes.strip(), [("前", "Before")],
                                                  [("魔導書", "grimoire")])
    for key in UNNAMED:
        assert glossary_for(notes, PREMISES_LINE, key) == glossary_for(notes, PREMISES_LINE, "")
        assert _sheet_hits(g, PREMISES_LINE, key) == _sheet_hits(g, PREMISES_LINE, "")
        assert required_renderings(g, PREMISES_LINE, key) == required_renderings(g, PREMISES_LINE, "")
        assert term_misses(g, PREMISES_LINE, "Hey, a grimoire", key) == []  # (the review checks: no form required)
        assert named(key) == ""
    assert required_renderings(g, PREMISES_LINE, "柚葉") == ["grimoire", "Senpai"]  # (a name: its form, as ever)
    settings = SimpleNamespace(readable_font_size=0, spellcheck=False)
    assert "rendering" in flags_for(PREMISES_LINE, "Hey, a grimoire", 0, settings, g, "柚葉")
    assert "rendering" not in flags_for(PREMISES_LINE, "Hey, a grimoire", 0, settings, g, WOMAN)


def test_the_chat_translators_bubble_says_who_it_is():
    def item(speaker):
        content = ChatTranslator().build_messages([PREMISES_LINE], [], "", meta=[{"speaker": speaker}])[1]["content"]
        line = next(t for t in content.splitlines() if t.startswith("[{"))
        return json.loads(line)[0]

    assert item(WOMAN) == {"id": 1, "ja": PREMISES_LINE, "speaker": "a woman"}
    assert item(MAN) == {"id": 1, "ja": PREMISES_LINE, "speaker": "a man"}
    assert item(ANOTHER) == {"id": 1, "ja": PREMISES_LINE}
    assert item("Aki") == {"id": 1, "ja": PREMISES_LINE, "speaker": "Aki"}


# ------------------------------------------------------------------ saved regions
def test_a_region_saved_before_loads_as_it_did_and_a_key_is_kept():
    box = [0.1, 0.1, 0.4, 0.3]
    old = {"box": box, "speaker": "柚葉", "kind": "shout", "continues": True, "note": "said to her teacher"}
    note = RegionNote.from_json(old)
    assert (note.speaker, note.kind, note.continues, note.note) == ("柚葉", "shout", True, "said to her teacher")
    assert note.to_json() == old
    assert RegionNote.from_json({"box": box}).speaker == ""
    page = {"fp": "0" * FINGERPRINT_HEX_LEN, "aspect": 0.7, "add": [], "ignore": [],
            "notes": [old, {"box": [0.5, 0.5, 0.8, 0.7], "speaker": WOMAN}]}
    loaded = PageAnnotations.from_json(page)
    assert [n.speaker for n in loaded.notes] == ["柚葉", WOMAN]
    assert loaded.notes[0].to_json() == old
    assert json.loads(json.dumps(loaded.to_json(), ensure_ascii=False))["notes"][1]["speaker"] == WOMAN
