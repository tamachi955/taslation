"""The speaker's name in the line (`taslation.translate.speaker_line`, `plamo.SPEAKER_LINE_TARGETS`) and the region
editor's Ask again after the reading's own earlier pairs (`PlamoTranslator.read_after`, `Pipeline.ask_again`).

Into French and Russian a line whose region has a speaker the reader named goes to PLaMo as a script has it
(``名前：…``, the series sheet's spelling of the name), without the speaker's line in its ``context`` and without the name
in its glossary for that reason; the answer comes back without the label and the quotation marks round it, and the pair
it leaves the lines after it is the line as read with that answer. Every other request - every other language, and in
French and Russian a line without a named speaker - is byte for byte the one made before (the fixture
tests/fixtures/plamo_requests_before_speaker_line.json, made at b588f127 by tests/speaker_requests.py). Ask again asks a
line after the pairs the reading asked it after, and as before where nothing earlier is known. Headless: no server, no
model; every line and name is invented."""

from __future__ import annotations

import json

import numpy as np
import pytest
import speaker_requests as sr

from taslation.annotations import CharacterSheet, Glossary, Premises
from taslation.pipeline import Pipeline
from taslation.regions import PageResult, TextRegion
from taslation.speakers import MAN, WOMAN
from taslation.translate import plamo
from taslation.translate.base import SentPair
from taslation.translate.plamo import SPEAKER_LINE_TARGETS, PlamoTranslator, glossary_for
from taslation.translate.speaker_line import label, labelled, names, stripped, unwrapped

FR = ["Yuzuha", "ユズハ"]  # (what an answer's label may spell for the speaker ユズハ)


# ------------------------------------------------------------------ the strip
@pytest.mark.parametrize("answer, kept", [
    ("Yuzuha: Attends.", "Attends."),
    ("Yuzuha : « Attends ! »", "Attends !"),  # (French spacing, the guillemets round the line)
    ("Yuzuha：Attends.", "Attends."),  # (a full-width colon)
    ("ユズハ：Attends.", "Attends."),  # (the sheet's Japanese left as the label)
    ("Yuzuha - Attends.", "Attends."),
    ("Yuzuha — Attends.", "Attends."),
    ("Yuzuha (pensant) : « Zut. »", "Zut."),  # (a short aside between the name and the colon)
    ('Yuzuha: "Wait."', "Wait."),
    ("Yuzuha: “Wait.”", "Wait."),
    ("Юдзуха: «Подожди».", "Подожди."),  # (Russian: the full stop after the closing mark stays)
    ("Юдзуха: «Подожди...».", "Подожди..."),  # (... but not after dots of its own)
    ("Юдзуха: „Подожди“", "Подожди"),
    ("Юдзуха: „Подожди”", "Подожди"),
    ("Yuzuha: ‹ Attends ›", "Attends"),
    ("Yuzuha: ‘I don’t know’", "I don’t know"),  # (an apostrophe inside closes nothing)
    ("Юдзуха: — Подожди.", "Подожди."),  # (a dialogue dash after the label)
    ("Yuzuha : « Il a dit « non » hier. »", "Il a dit « non » hier."),  # (marks inside stay)
    ("Yuzuha : Il a dit « non ».", "Il a dit « non »."),  # (not wrapped whole: as it is)
    ("Юдзуха: «Если что-то будет», — сказала она.", "«Если что-то будет», — сказала она."),
    ('Yuzuha: "A" or "B"', '"A" or "B"'),  # (two quotations, not one pair round the line)
    ("Yuzuha", "Yuzuha"),  # (a name alone is no label)
    ("Yuzuhan est là.", "Yuzuhan est là."),  # (a name followed by a letter begins a word)
    ("Yuzuha's here.", "Yuzuha's here."),  # (... or by an apostrophe and a letter)
    ("Yuzuha:", ""),  # (nothing but the label: nothing)
])
def test_the_strip_takes_off_the_label_and_one_pair_of_quotation_marks(answer, kept):
    assert stripped(answer, ["Юдзуха", *FR]) == kept


def test_a_contraction_that_begins_like_the_name_is_no_label():
    spelt = names("ウォン", "ウォン", None, ["Won"])
    assert stripped("Won: Wait, hold on.\nWon't you stay?", spelt) == "Wait, hold on.\nWon't you stay?"
    assert stripped("Won't you stay?", spelt) == "Won't you stay?"
    assert stripped("Wonda: Non.", spelt) == "Non."  # (another label, the model's own spelling)


def test_a_label_of_the_models_own_spelling_on_the_first_line_and_the_same_one_again():
    # (a name not in the glossary is spelt the model's way: Yuzu for Yuzuha, a role translated)
    assert stripped("Yuzu: Je vois.", FR) == "Je vois."
    assert stripped("Vieil homme : « Ah ! »", FR) == "Ah !"
    assert stripped("Yuzu: Je vois.\nYuzu: Bon.", FR) == "Je vois.\nBon."
    assert stripped("Yuzu: Je vois.\nVoilà : c'est fini.", FR) == "Je vois.\nVoilà : c'est fini."  # (another: kept)
    assert stripped("Yuzuha: Je vois.\nVoilà : c'est fini.", FR) == "Je vois.\nVoilà : c'est fini."
    assert stripped("Il est 10:30.", FR) == "Il est 10:30."  # (a colon in the line: no label)
    assert stripped("la porte : fermée", FR) == "la porte : fermée"  # (no capital first)
    assert stripped("Un deux trois quatre : non", FR) == "Un deux trois quatre : non"  # (four words)
    assert stripped("A" * 31 + ": non", FR) == "A" * 31 + ": non"  # (longer than 30 characters)


def test_a_joined_runs_answer_line_by_line_and_a_pair_across_its_lines():
    assert stripped("Yuzuha : « J'ai attendu\nici. »", FR) == "J'ai attendu\nici."
    assert stripped("Yuzuha: J'ai attendu\nYuzuha: ici.", FR) == "J'ai attendu\nici."
    assert stripped("Yuzuha: « J'ai attendu »\n« ici »", FR) == "J'ai attendu\nici"
    assert stripped("Yuzuha:\nJ'ai attendu\nici.", FR) == "J'ai attendu\nici."  # (the label alone on its line)


def test_unwrapped_takes_off_one_pair_only():
    assert unwrapped("« Oui »") == "Oui" and unwrapped("«« Oui »»") == "« Oui »"
    assert unwrapped("« Oui ") == "« Oui " and unwrapped("Oui") == "Oui" and unwrapped('""') == '""'


def test_the_label_is_the_sheets_spelling_and_a_key_has_none():
    g = sr.sheet("French")
    assert label("ユズハ", g) == "ユズハ" and label("Toru", g) == "トオル"  # (the sheet's Japanese for its rendering)
    assert label("カイ", g) == "カイ" and label("  Aki  Mori ", None) == "Aki Mori"  # (as given, one line)
    assert label(WOMAN, g) == label(MAN, g) == label("", g) == ""
    assert labelled("待って", "ユズハ") == "ユズハ：待って" and labelled("待って", "") == "待って"
    assert names("トオル", "Toru", g, ["Toru"]) == ["Toru", "トオル"]  # (each once, the longest first)


# ------------------------------------------------------------------ the requests
@pytest.fixture(scope="module")
def before():
    return json.loads(sr.FIXTURE.read_text("utf-8"))


def _spoken(old: str, name: str, said: str) -> str:
    """The request *old* (made before) with the speaker's name in the line: the speaker's line out of its context,
    the name and a full-width colon before its line."""
    assert old.count(f"\n\nSpeaker of the line: {said}") == 1
    head, line = old.replace(f"\n\nSpeaker of the line: {said}", "", 1).rsplit("<|plamo:val|>ja<|plamo:msg|>", 1)
    return f"{head}<|plamo:val|>ja<|plamo:msg|>{name}：{line}"


def test_every_language_but_french_and_russian_is_asked_byte_for_byte_as_before(before):
    from taslation.translate.models import plamo_code

    assert SPEAKER_LINE_TARGETS == ("fr", "ru")
    assert set(before) == set(sr.languages()) and len(before) == 18
    for language in sr.languages():
        if plamo_code(language) in SPEAKER_LINE_TARGETS:
            continue
        now = sr.requests(language)
        assert [{"prompt": sr.digest(a["prompt"]), "max_tokens": a["max_tokens"], "offset": a["offset"]}
                for a in now["asked"]] == before[language]["asked"], language
        assert now["computed"] == before[language]["computed"] and now["outs"] == before[language]["outs"]


@pytest.mark.parametrize("language", ["French", "Russian"])
def test_french_and_russian_put_a_named_speaker_into_the_line_and_nothing_else_changes(before, language):
    now = sr.requests(language)
    was = before[language]
    assert len(now["asked"]) == len(was["asked"]) == len(sr.REQUESTS)
    for (lines, name), new, old in zip(sr.REQUESTS, now["asked"], was["asked"]):
        if not name:  # (no speaker, a woman, a man, a genderless being, a sound effect: as before)
            assert new == old, lines
            continue
        facts = sr.ALONE[1] if lines == "alone" else sr.PAGE[lines[0]][1]
        assert new["prompt"] == _spoken(old["prompt"], name, facts["speaker"]), lines
        assert "Speaker of the line" not in new["prompt"]
        sent = new["prompt"].rsplit("<|plamo:msg|>", 2)[-2].split("<|plamo:tag|>")[0]
        assert new["max_tokens"] == max(128, 4 * len(sent) + 64) and new["offset"] == old["offset"] == 0
    # the pairs the lines after them get and the translations: the lines as read, the answers as before
    assert now["computed"] == was["computed"] and now["outs"] == was["outs"]
    asked = [a["prompt"] for a in now["asked"]]
    assert "ユズハ：私はずっと\nここで待っていた。<|plamo:tag|>output" in asked[7]  # (a joined run: the name once)
    assert asked[8].endswith("ユズハ：あなたが" + asked[8][asked[8].index("<|plamo:tag|>output", -200):])
    assert "ユズハ：君は行くよ。<|plamo:tag|>output" in asked[10]  # (the name, then the subject the reader chose)
    assert "\n\nsaid with a smile<|plamo:tag|>input" in asked[11]  # (a hint stays, after the premises)
    assert "\n\n来るとは。<|plamo:tag|>input" in asked[8]  # (and the Japanese that follows a line going on)


def test_the_name_goes_into_no_glossary_for_its_label():
    g = sr.sheet("French")
    notes = Premises(g.format(), g)
    tr, asked = sr.stand_in()
    tr.target_language = "French"
    tr.translate_page(["待って！", "ユズハ、待って！"], [], notes, meta=[{"speaker": "ユズハ"}, {"speaker": "トオル"}])
    assert "<|plamo:tag|>glossary" not in asked[0]["prompt"]  # (the line names no one: none, as before)
    assert glossary_for(notes, "ユズハ、待って！", "トオル") == [("ユズハ", "Yuzuha")]  # (one that does: as ever)
    assert "<|plamo:tag|>glossary<|plamo:index|>ユズハ<|plamo:item|>Yuzuha<|plamo:tag|>input" in asked[1]["prompt"]


def _labelling(answer):
    """A stand-in PLaMo whose model answers every line with *answer*(the line as sent); the prompts it was sent."""
    tr = PlamoTranslator("http://127.0.0.1:9", seed=3, target_language="French")
    prompts: list[str] = []

    def generate(prompt, *_a, **_k):
        prompts.append(prompt)
        return answer(prompt.rsplit("<|plamo:msg|>", 2)[-2].split("<|plamo:tag|>")[0])

    tr._generate = generate
    return tr, prompts


def test_the_answer_comes_back_without_its_label_and_the_pair_holds_the_line_as_read():
    g = sr.sheet("French")
    notes = Premises(g.format(), g)

    def answer(sent):
        if sent.startswith("ユズハ："):
            return "Yuzuha : « " + ("Attends\nici. »" if "\n" in sent else "Attends ! »")
        return "Caption: the harbour, 1920"  # (a line sent plain: its answer as written, label or not)

    tr, prompts = _labelling(answer)
    computed: list = []
    out = tr.translate_page(["待って！", "港、千九百二十年", "私はずっと", "ここで待っていた。"], [], notes,
                            meta=[{"speaker": "ユズハ"}, {}, {"speaker": "ユズハ", "continues": True},
                                  {"speaker": "ユズハ"}], computed=computed)
    assert out == ["Attends !", "Caption: the harbour, 1920", "Attends", "ici."]
    assert [tuple(p) for p in computed] == [("待って！", "Attends !"), ("港、千九百二十年", "Caption: the harbour, 1920"),
                                            ("私はずっと\nここで待っていた。", "Attends\nici.")]
    assert "<|plamo:msg|>待って！<|plamo:tag|>output<|plamo:key|>lang<|plamo:val|>fr<|plamo:msg|>Attends !" in prompts[1]
    assert "ユズハ：待って！" not in prompts[1] and "Yuzuha :" not in prompts[1]  # (the next prompt: the plain pair)
    # into English the same line goes as ever: the speaker in the context, the answer as written
    en = PlamoTranslator("http://127.0.0.1:9", seed=3)
    en._generate = lambda prompt, *_a, **_k: "Yuzuha: Wait!"
    assert en.translate_page(["待って！"], [], notes, meta=[{"speaker": "ユズハ"}]) == ["Yuzuha: Wait!"]


def test_a_run_of_two_speakers_is_asked_line_by_line_each_with_its_name():
    tr, prompts = _labelling(lambda sent: "Toru: Oui." if sent.startswith("トオル") else "Yuzuha: Non.")
    g = sr.sheet("French")
    out = tr.translate_page(["あなたが", "来るとは。"], [], Premises(g.format(), g),
                            meta=[{"speaker": "ユズハ", "continues": True}, {"speaker": "トオル"}])
    assert out == ["Non.", "Oui."] and len(prompts) == 2
    assert [p.rsplit("<|plamo:msg|>", 2)[-2].split("<|plamo:tag|>")[0] for p in prompts] == ["ユズハ：あなたが",
                                                                                                "トオル：来るとは。"]


# ------------------------------------------------------------------ Ask again after the reading's own pairs
LINES = 5


def _line(page: int, k: int) -> str:
    return f"第{page}頁の{k}行目です。"


def _regions(page: int, n: int = LINES, speaker: str = "") -> list[TextRegion]:
    out = []
    for k in range(n):
        r = TextRegion(0, 300 * k, 400, 300 * k + 300, np.full((300, 400), 255, np.uint8),
                       (100, 300 * k + 100, 300, 300 * k + 200), status="untranslated", source_text=_line(page, k))
        r.speaker = speaker
        out.append(r)
    return out


def _reading(settings, language="English"):
    """A pipeline with a stand-in PLaMo (each line answered by the number of earlier pairs before it), and the prompts
    it was sent."""
    tr = PlamoTranslator("http://127.0.0.1:9", seed=1, target_language=language)
    prompts: list[str] = []

    def generate(prompt, *_a, **_k):
        prompts.append(prompt)
        source = prompt.rsplit("<|plamo:msg|>", 2)[-2].split("<|plamo:tag|>")[0]
        n = prompt.count("<|plamo:tag|>output") - 1
        return "\n".join(f"Line {n}.{k}" for k in range(len(source.split("\n"))))

    tr._generate = generate
    settings.target_language = language
    return Pipeline(settings, ocr=None, translator=tr), tr, prompts


def _read_pages(p, prompts, pages, speaker=""):
    """Each page of *pages* read as a page job reads it; its regions and each line's prompt by its Japanese."""
    asked: dict[str, str] = {}
    read: dict[int, list[TextRegion]] = {}
    for page in pages:
        regions = _regions(page, speaker=speaker)
        start = len(prompts)
        assert p._translate_regions(regions, lambda _m: None) == ""
        for r, prompt in zip(regions, prompts[start:]):
            asked[r.source_text] = prompt
        read[page] = regions
    return asked, read


def _ask(p, prompts, regions, k):
    start = len(prompts)
    p.ask_again(PageResult(image=None, original=None, regions=regions), regions[k])
    (prompt,) = prompts[start:]
    return prompt


def test_ask_again_asks_the_line_after_the_pairs_the_reading_asked_it_after(settings):
    p, tr, prompts = _reading(settings)
    asked, read = _read_pages(p, prompts, range(3))
    held = p.context_pairs()
    # the line just read, a line of an earlier page and the first page's: the very prompt the reading sent
    assert _ask(p, prompts, read[2], 3) == asked[_line(2, 3)]
    assert _ask(p, prompts, read[0], 2) == asked[_line(0, 2)]
    assert _ask(p, prompts, read[0], 0) == asked[_line(0, 0)]  # (the book's first line: no pair at all)
    assert asked[_line(0, 0)].count("<|plamo:tag|>input") == 1
    assert _ask(p, prompts, read[2], 3) == asked[_line(2, 3)]  # (asked twice: the same pairs again)
    assert p.context_pairs() == held  # nothing of it kept for the reading's next request
    assert tr.read_after(_line(2, 3)) == tr.read_after(_line(2, 3), _line(2, 2))


def test_ask_again_after_a_cut_takes_the_pairs_each_page_had(settings):
    p, _tr, prompts = _reading(settings)
    asked, read = _read_pages(p, prompts, range(14))  # 13 pages of 5 lines make 65 pairs (> 60): page 13 after a cut
    assert p._grown.cuts == 1
    first_after = asked[_line(13, 0)]
    assert first_after.count("<|plamo:tag|>input") == 21 and _line(9, 0) in first_after
    assert _ask(p, prompts, read[13], 4) == asked[_line(13, 4)]  # (the 20 pairs kept and the page's 4)
    assert _ask(p, prompts, read[12], 4) == asked[_line(12, 4)]  # (before the cut: the 60 pairs and the page's 4)
    assert asked[_line(12, 4)].count("<|plamo:tag|>input") == 65  # (more than `history_pairs`: taken whole)


def test_where_nothing_earlier_is_known_ask_again_asks_as_before(settings):
    p, tr, prompts = _reading(settings)
    _read_pages(p, prompts, range(2))
    regions = _regions(7, 3)  # (a page no reading of this session asked: shown from the cache of another)
    for r in regions[:2]:
        r.status, r.translated_text = "translated", "x"
    prompt = _ask(p, prompts, regions, 2)
    assert prompt.count("<|plamo:tag|>input") == 3 and _line(0, 0) not in prompt  # the page's lines before it
    assert prompt == plamo.pfml_prompt(_line(7, 2), "en", str(p.premises()),
                                       [(_line(7, 0), "x"), (_line(7, 1), "x")], [])
    # another book (or its translations forgotten): nothing is known of the reading any more
    _asked, read = _read_pages(p, prompts, [3])
    p.reset_context()
    assert tr.read_after(_line(3, 2)) is None
    assert _ask(p, prompts, read[3], 2).count("<|plamo:tag|>input") == 3


def test_a_later_bubble_of_a_joined_run_is_asked_after_the_runs_bubbles_before_it(settings):
    p, tr, prompts = _reading(settings)
    _read_pages(p, prompts, [0])
    regions = _regions(1, 3)
    regions[0].continues = True  # (the reader's mark: the sentence goes on in the next bubble)
    start = len(prompts)
    p._translate_regions(regions, lambda _m: None)
    joined_prompt, after = prompts[start:]
    assert f"{_line(1, 0)}\n{_line(1, 1)}<|plamo:tag|>output" in joined_prompt
    second = _ask(p, prompts, regions, 1)
    head = joined_prompt.rsplit("<|plamo:tag|>input", 1)[0]  # (the pairs the run was asked after)
    assert second.startswith(head)
    assert second[len(head):].startswith(f"<|plamo:tag|>input<|plamo:key|>lang<|plamo:val|>ja<|plamo:msg|>{_line(1, 0)}"
                                         f"<|plamo:tag|>output<|plamo:key|>lang<|plamo:val|>en<|plamo:msg|>Line 5.0"
                                         f"<|plamo:tag|>input")
    assert _ask(p, prompts, regions, 2) == after  # (the line after the run: as the reading asked it)
    assert tr.read_after(_line(1, 1))[-1] == SentPair(_line(1, 0), "Line 5.0")


def test_the_same_line_on_two_pages_is_told_apart_by_the_line_before_it(settings):
    p, tr, prompts = _reading(settings)
    first = _regions(0, 3)
    second = _regions(1, 3)
    second[2].source_text = first[2].source_text  # (the same Japanese on both pages)
    prompts_at = []
    for regions in (first, second):
        prompts_at.append(len(prompts))
        p._translate_regions(regions, lambda _m: None)
    assert _ask(p, prompts, first, 2) == prompts[prompts_at[0] + 2]
    assert _ask(p, prompts, second, 2) == prompts[prompts_at[1] + 2]


def test_ask_again_in_french_with_a_speaker_sends_the_name_after_the_readings_pairs(settings):
    g = Glossary(settings.state_dir / "sheet.json", "Lantern Point", "French")
    g.set_character(CharacterSheet(name="ユズハ", rendering="Yuzuha", gender="female"))
    p, _tr, prompts = _reading(settings, "French")
    p.glossary = g
    p.glossary_text = g.format()
    asked, read = _read_pages(p, prompts, range(2), speaker="ユズハ")
    reading = asked[_line(1, 2)]
    assert f"<|plamo:msg|>ユズハ：{_line(1, 2)}<|plamo:tag|>output" in reading and "Speaker of the line" not in reading
    assert f"<|plamo:msg|>{_line(1, 1)}<|plamo:tag|>output" in reading  # (the pairs before it: plain)
    assert _ask(p, prompts, read[1], 2) == reading


def test_the_chat_translator_asks_again_as_before(settings):
    class Chat:
        name = "chat"

        def __init__(self):
            self.contexts = []

        def translate_page(self, texts, context=(), notes="", upcoming=(), meta=None):
            self.contexts.append(list(context))
            return ["Another answer." for _t in texts]

    tr = Chat()
    p = Pipeline(settings, ocr=None, translator=tr)
    regions = _regions(0, 3)
    for k, r in enumerate(regions):
        r.status, r.translated_text = "translated", f"Line {k}."
    assert p.ask_again(PageResult(image=None, original=None, regions=regions), regions[2]) == "Another answer."
    assert tr.contexts[-1] == [(_line(0, 0), "Line 0."), (_line(0, 1), "Line 1.")]
