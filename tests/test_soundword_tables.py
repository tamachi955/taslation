"""The sound-word tables (`taslation.soundwords`: ``taslation/soundword_tables/<code>.txt``, one a target language): a
line's parts, the lines the loader leaves out and why (strict here, skipped and logged in the app, never raised), the
English table giving every reading what the renderings gave before they moved out of the source
(tests/fixtures/soundword_renderings_en_before.txt), a table for every target language the window offers, and each
table well formed: sound words of the list and of the English table, meanings in English, renderings in the script of
their language and no copy of the English word but those listed here."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from taslation import soundwords as sw
from taslation.translate.models import plamo_code
from taslation.ui.constants import LANGUAGES

BEFORE = Path(__file__).parent / "fixtures" / "soundword_renderings_en_before.txt"
# the entries the English table has beyond the fixture, added since: the one exception to "as before" (the fixture
# stays as it was; ゲコ, a frog's call, was read as no sound word and its line romanised, 2026-12-13)
ADDED_EN = {"ゲコ": ("Ribbit", "a frog's croak")}
NOT_REVIEWED = "Machine-made; no native review."
LATIN = ("en", "es", "pt-br", "fr", "de", "it", "pl", "nl", "tr", "id", "vi")
SCRIPTS = {"ru": ((0x0400, 0x04FF),), "zh-hans": ((0x3400, 0x4DBF), (0x4E00, 0x9FFF)),
           "zh-hant": ((0x3400, 0x4DBF), (0x4E00, 0x9FFF)),
           "ko": ((0xAC00, 0xD7AF), (0x1100, 0x11FF), (0x3130, 0x318F)), "th": ((0x0E00, 0x0E7F),),
           "ar": ((0x0600, 0x06FF),), "he": ((0x0590, 0x05FF),), "hi": ((0x0900, 0x097F),), "bn": ((0x0980, 0x09FF),)}
# Renderings that are the English table's word for the same sound, because the language's comics letter that very word
# (a growl, sleep, a bounce, slurping, a hiccup are lettered alike across them; Italian comics took the English sound
# words in as their own; Dutch krak and hup, French and Turkish hop, Polish hm are their languages' own words)
SAME_AS_ENGLISH = {
    "de": {"Grrr", "Zzz"},
    "es": {"Boing", "Grrr", "Zzz", "Slurp"},
    "fr": {"Hop", "Splash", "Boing", "Ding", "Grrr", "Zzz", "Slurp", "Hic"},
    "id": {"Grrr", "Zzz"},
    "it": {"Splash", "Boing", "Vrooom", "Grrr", "Sob", "Zzz", "Crunch", "Slurp", "Bonk", "Hic"},
    "nl": {"Boing", "Zzz", "Krak", "Slurp", "Hup", "Bonk"},
    "pl": {"Grr", "Hm"},
    "pt-br": {"Grrr", "Zzz", "Slurp", "Hic"},
    "tr": {"Hop"},
}
# (Simplified, Traditional) forms of characters sound words are lettered with: each table keeps to its own
CHINESE_FORMS = ("轰轟 哗嘩 噜嚕 锵鏘 响響 颤顫 摇搖 转轉 闪閃 铃鈴 叽嘰 呜嗚 鸣鳴 喷噴 飕颼 铮錚 铛鐺 击擊 扑撲 齿齒 荡蕩 飘飄 "
                 "痒癢 软軟 湿濕 热熱 烁爍 钟鐘 声聲 叹嘆 吗嗎 飒颯 沥瀝 哒噠 晕暈 红紅 脸臉 跃躍 冲衝 挥揮 斩斬 哔嗶 "
                 "枪槍 弹彈 烧燒 滚滾 静靜 发發 颠顛 动動 头頭 泪淚 闷悶 兴興 奋奮 惊驚 吓嚇 铿鏗 嘤嚶 嘘噓 当噹 门門 "
                 "开開 铁鐵 风風 电電 车車 鸟鳥 猫貓 马馬 鸡雞 喽嘍 绷繃 坠墜 蹿躥 窜竄 闹鬧 杂雜 丧喪 动動 涌湧")


def entries(code: str) -> list[sw.TableLine]:
    lines, problems = sw.read_table(code)
    assert not problems, (code, problems)  # (the app leaves such a line out; a table here must have none)
    return lines


# ------------------------------------------------------------------ the format
def test_a_line_is_the_sound_word_its_rendering_its_meaning_and_whether_it_was_checked():
    text = ("# a note\n\n"
            "ドゴン\tBoom | a heavy blow or crash\n"
            "  ポンポン   Pat pat |  a light pat  \n"  # (spaces round it; two words)
            "ズガン Blam | a heavy shot or blow | checked\n"  # (one space does too)
            "キーン\tKeeen | a high ringing\n"  # (the long form of the list's キイン)
            "ﾄﾞｺﾞﾝ x | y\n")  # (half width: no base form as written, `kana_form` aside)
    lines, problems = sw.parse_table(text)
    assert [(l.base, l.rendering, l.meaning, l.checked, l.number) for l in lines] == [
        ("ドゴン", "Boom", "a heavy blow or crash", False, 3), ("ポンポン", "Pat pat", "a light pat", False, 4),
        ("ズガン", "Blam", "a heavy shot or blow", True, 5), ("キーン", "Keeen", "a high ringing", False, 6)]
    assert problems == ["line 7: no sound word of the list"]


def test_a_wrong_line_is_left_out_and_said_with_its_number():
    text = "\n".join([
        "ドゴン\tBoom | a heavy blow",
        "ゲコゲコ\tCroak | a frog",  # (a repeated form of the list's ゲコ is no base form as written)
        "ドガン\t | an explosion",  # no rendering
        "ガン\tClang",  # no meaning
        "カン\tClang | a knock | maybe",  # a third part that is not "checked"
        "キン\tCl\x07ink | a ring",  # a control character
        "コン\t" + "K" * 41 + " | a knock",  # longer than a word
        "ドゴーン\tBoom | again",  # (a lengthened form of the list's ドゴン is another sound, no base form)
        "キイン\tKeeen | a high ringing",
        "キーン\tKiin | the same sound",  # the long form of the line before
    ])
    lines, problems = sw.parse_table(text)
    assert [l.base for l in lines] == ["ドゴン", "キイン"]
    assert problems == ["line 2: no sound word of the list", "line 3: no rendering or no meaning",
                        "line 4: no rendering or no meaning", 'line 5: a third part other than "checked"',
                        "line 6: no word to letter", "line 7: no word to letter", "line 8: no sound word of the list",
                        "line 10: the same sound as line 9"]


def test_at_run_time_a_wrong_line_is_skipped_and_logged_and_an_unreadable_table_is_none(tmp_path, monkeypatch, caplog):
    (tmp_path / "fr.txt").write_text("﻿# notes\nズガン\tVlan | a heavy shot\nホゲ\tCoâ | no sound of the list\n", "utf-8")
    (tmp_path / "de.txt").write_bytes(b"\xff\xfe\x00broken")
    monkeypatch.setattr(sw, "TABLES_DIR", tmp_path)
    with caplog.at_level(logging.WARNING, logger="taslation.soundwords"):
        assert sw.rendering("ズガンッ", "French") == ("Vlan", "a heavy shot")  # (the BOM a Windows editor writes: read)
        assert sw.rendering("ズガンッ", "German") is None and sw.rendering("ズガンッ", "Thai") is None
        assert dict(sw.table("fr")) == {"ズガン": ("Vlan", "a heavy shot")}
    said = [r.getMessage() for r in caplog.records]
    assert "sound-word table fr.txt, line 3: no sound word of the list: left out" in said
    assert "sound-word table de.txt not read: UnicodeDecodeError" in said
    assert sw.rendering("ズガンッ", None) is None and sw.rendering("ズガンッ", "Klingon") is None


def test_a_language_s_table_is_found_by_its_name_or_its_code():
    assert sw.table_code("French") == sw.table_code(" french ") == sw.table_code("fr") == "fr"
    assert sw.table_code("Portuguese (Brazil)") == sw.table_code("pt-BR") == "pt-br" and sw.table_code("x") is None
    assert sw.rendering("ズガンッ", "French") == sw.rendering("ズガンッ", "fr") is not None
    assert sw.rendering("ズガンッ") == sw.rendering("ズガンッ", "English") == ("Blam", "a heavy shot or blow")


# ------------------------------------------------------------------ English, as before
def test_english_gives_every_reading_what_it_gave_before_the_tables():
    """The renderings as soundwords.py held them before they moved into en.txt (the fixture, as it was, one space
    after the sound word), looked up as `rendering` looked them up then: the same table, and the same answer for every
    base form of the list and every form a page letters it in."""
    before: dict[str, tuple[str, str]] = {}
    for line in BEFORE.read_text("utf-8").strip().splitlines():
        base, rest = line.split(" ", 1)
        english, meaning = (part.strip() for part in rest.split("|", 1))
        before.setdefault(sw.long_form(base), (english, meaning))

    def then(text: str) -> tuple[str, str] | None:
        if not sw.candidate(text):
            return None
        form = sw.long_form(text)
        return before.get(form) or before.get("".join(sw._once(sw._morae(form))))

    assert len(before) == 395 and dict(sw.table("en")) == {**before, **ADDED_EN}
    bases = sw.BASES.split() + [line.split(" ", 1)[0] for line in BEFORE.read_text("utf-8").strip().splitlines()]
    for base in bases:
        hira = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in base)
        for text in (base, base + "ッ", base + base, base + "ー！", base + base + "ッ", hira, "ド" + base):
            now = sw.rendering(text)
            assert now == sw.rendering(text, "English") == sw.rendering(text, "en"), text
            if now != then(text):  # (only a reading of the entry added since: ゲコゲコ, ゲコッ, げこ, ...)
                assert base in ADDED_EN and then(text) is None and now == ADDED_EN[base], text
    fixture = [line.split(" ", 1)[0] for line in BEFORE.read_text("utf-8").strip().splitlines()]
    at = fixture.index("ゲロ") + 1
    assert [l.base for l in entries("en")] == fixture[:at] + list(ADDED_EN) + fixture[at:]
    assert sw.rendering("ゲコゲコゲコ") == sw.rendering("げこげこ") == ("Ribbit", "a frog's croak")


# ------------------------------------------------------------------ the tables
def test_every_target_language_of_the_window_has_a_table_named_by_plamos_code():
    codes = {language: sw.table_code(language) for language in LANGUAGES}
    for language, code in codes.items():
        assert code == (plamo_code(language) or {"Portuguese (Brazil)": "pt-br", "Turkish": "tr"}[language]), language
        assert sw.table_path(language).is_file() and entries(code), language
    assert set(sw.table_codes()) == set(codes.values())


@pytest.mark.parametrize("code", sorted(set(LATIN) | set(SCRIPTS)))
def test_a_table_is_well_formed(code):
    english = {line.base: line.rendering for line in entries("en")}
    lines = entries(code)
    head = sw.table_path(code).read_text("utf-8").split("\n\n", 1)[0]
    assert ("\n# " + NOT_REVIEWED + "\n" in head) == (code != "en")  # (the header says so, in those words)
    assert "Checked by a reader of" in head and "issue tracker" in head
    same = set()
    for line in lines:
        r = line.rendering
        assert line.base in english, (code, line.base)  # (the English table's sound words)
        assert line.meaning.isascii() and line.meaning[0].islower(), (code, line.base)  # (in English, for the reader)
        assert not any("぀" <= ch <= "ヿ" for ch in r), (code, r)  # (no kana copied)
        if code in SCRIPTS:
            assert any(lo <= ord(ch) <= hi for ch in r for lo, hi in SCRIPTS[code]), (code, r)
            assert not any("a" <= ch.lower() <= "z" for ch in r), (code, r)  # (no Latin word in another script)
        else:
            assert all(ord(ch) < 0x0250 or 0x1E00 <= ord(ch) <= 0x1EFF for ch in r if ch.isalpha()), (code, r)
            assert r[0].isupper() or not r[0].isalpha(), (code, r)  # (capitalised as the English ones)
        if code != "en" and r.casefold() == english[line.base].casefold():
            same.add(r)
    assert same <= SAME_AS_ENGLISH.get(code, set()), (code, same - SAME_AS_ENGLISH.get(code, set()))
    if code.startswith("zh-"):
        wrong = {pair[1] if code == "zh-hans" else pair[0] for pair in CHINESE_FORMS.split()}
        assert not [(line.base, line.rendering) for line in lines if wrong & set(line.rendering)], code


def test_the_measuring_tool_asks_a_languages_own_table_as_the_app_would_send_it(tmp_path, monkeypatch, capsys):
    """tools/sfx_eval.py ``renderings --conditions none,table`` (no model here: a stand-in answers): each word of the
    target language's table asked after the made-up earlier pairs in that language, with nothing and with its rendering
    as the word's glossary entry - the prompt `PlamoTranslator._sound` would make, the line's own pairs aside; a
    language PLaMo does not write is skipped; every language PLaMo writes has its ten earlier pairs."""
    import argparse
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
    import sfx_eval

    from taslation.config import Settings
    from taslation.translate.plamo import pfml_prompt

    asked: list[str] = []

    class Model:  # (a stand-in for the model: the prompt kept; the glossary's rendering as the answer, else "...")
        def __init__(self, settings, model, seed=None):
            self.target_language, self.last_stats = settings.target_language, {}

        def _generate(self, prompt, max_tokens, offset):
            asked.append(prompt)
            item = "<|plamo:item|>"
            return prompt.split(item, 1)[1].split("<|plamo:tag|>", 1)[0] + " !" if item in prompt else "..."

    monkeypatch.setattr(sfx_eval, "make_translator", Model)
    args = argparse.Namespace(mode="renderings", seeds=1, language=["French", "Turkish"], conditions="none,table",
                              out=tmp_path / "sfx.json", show=False)
    assert sfx_eval._run(args, Settings()) == 0
    own = sfx_eval.renderings_of("fr")
    assert len(asked) == 2 * len(own) == 2 * len(entries("fr"))
    history = sfx_eval.HISTORIES["fr"]
    for base, (french, _meaning) in own.items():
        ja = sfx_eval.lettered(base)
        assert pfml_prompt(ja, "fr", "", history) in asked
        assert pfml_prompt(ja, "fr", "", history, [(ja, french)]) in asked
    said = capsys.readouterr().out
    assert "Turkish: not written by PLaMo, skipped" in said
    n = len(own)
    assert "fr none     romanised 0, the table's rendering 0, other than none 0 (of %d)" % n in said
    assert "fr table    romanised " in said  # (a rendering that sounds like the Japanese counts there: Tac for タッ)
    assert ", the table's rendering %d, other than none %d (of %d)" % (n, n, n) in said
    for code in sw.table_codes():
        if code not in ("pt-br", "tr"):
            assert len(sfx_eval.HISTORIES[code]) == 10, code


def test_the_meanings_are_the_english_tables():
    """Each table's meanings are the English table's for the same sound word (what the person correcting reads)."""
    english = {line.base: line.meaning for line in entries("en")}
    for code in sw.table_codes():
        assert all(line.meaning == english[line.base] for line in entries(code)), code


def test_the_tables_are_installed_with_the_package():
    import tomllib

    data = tomllib.loads((Path(__file__).resolve().parent.parent / "pyproject.toml").read_text("utf-8"))
    assert "soundword_tables/*.txt" in data["tool"]["setuptools"]["package-data"]["taslation"]
    assert sw.TABLES_DIR == Path(sw.__file__).resolve().parent / "soundword_tables"
    assert all(p.suffix == sw.TABLE_SUFFIX for p in sw.TABLES_DIR.iterdir() if p.is_file())
