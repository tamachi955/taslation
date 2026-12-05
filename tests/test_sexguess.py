"""A person's sex guessed from the book's own Japanese lines (`taslation.sexguess`), for the new-name box to propose:
each kind of cue (a form after the name or a title before it, a familiar suffix, the first person of the person's own
lines), the points and their caps, cues pointing both ways giving no guess, the words matched as words (the traps:
僕 in 下僕, 君 as "you" or in 君主, おれ in a verb, オレ in オレンジ, あたし in まあたしかに, ハル in チハル), the speaker rule
and what the guess says it went by. Pure: invented names and lines only."""

from __future__ import annotations

import pytest

from taslation import sexguess as sg
from taslation.speakers import ANOTHER, MAN, WOMAN
from taslation.sexguess import FEMALE, MALE, NO_GUESS, Evidence, Guess, guess


def said(*lines: str, speaker: str = "") -> list[tuple[str, str]]:
    return [(line, speaker) for line in lines]


# ------------------------------------------------------------------ a form after the name, a title before it
@pytest.mark.parametrize("kind", sg.STRONG)
def test_each_form_of_a_strong_kind_after_the_name_says_the_sex_in_one_line(kind):
    for form in kind.after:
        found = guess("柚葉", said("柚葉" + form + "、こっちへ来て"))
        assert found == Guess(kind.sex, Evidence("柚葉" + form, 1)), form


@pytest.mark.parametrize("kind", [k for k in sg.STRONG if k.before])
def test_a_title_before_the_name_says_the_sex_too(kind):
    for form in kind.before:
        assert guess("ユズハ", said(f"{form}ユズハが来た")) == Guess(kind.sex, Evidence(form + "ユズハ", 1)), form


def test_a_kind_counts_once_however_many_lines_or_spellings_and_two_kinds_count_twice(monkeypatch):
    monkeypatch.setattr(sg, "AT_LEAST", sg.KIND_POINTS + 1)
    assert guess("柚葉", said("お嬢様柚葉！", "柚葉お嬢様、お茶です", *["柚葉お嬢さん"] * 4)) == NO_GUESS
    assert guess("竜司", said(*["竜司兄さん、待って"] * 5, "竜司お兄ちゃん")) == NO_GUESS
    assert guess("竜司", said("竜司兄さん", "王子竜司")) == Guess(MALE, Evidence("竜司兄さん", 1))
    # (however many lines it has, a kind outweighs nothing the other way)
    assert guess("竜司", said(*["竜司兄さん、待って"] * 5, "竜司ちゃん")) == NO_GUESS


def test_a_family_name_before_the_given_name_is_no_obstacle_and_spaces_or_line_breaks_are_none():
    assert guess("柚葉", said("樫戸柚葉お嬢様")).sex == FEMALE
    assert guess("柚葉", said("柚葉\nお嬢様、こちらへ")) == Guess(FEMALE, Evidence("柚葉お嬢様", 1))
    assert guess(" 柚葉 ", said("柚葉 姫")).sex == FEMALE


def test_honorifics_that_say_nothing_give_no_guess():
    lines = said("柚葉さん", "柚葉様", "柚葉殿", "柚葉氏", "柚葉先生", "柚葉先輩", "柚葉さん、おはよう")
    assert guess("柚葉", lines) == NO_GUESS


# ------------------------------------------------------------------ the familiar suffixes
def test_a_familiar_suffix_counts_one_point_a_line_two_lines_make_a_guess():
    assert guess("柚葉", said("柚葉ちゃん、おはよう")) == NO_GUESS
    assert guess("柚葉", said("柚葉ちゃん！柚葉ちゃんってば")) == NO_GUESS  # (one line, however often)
    assert guess("柚葉", said("柚葉ちゃん、おはよう", "柚葉ちゃん！")) == Guess(FEMALE, Evidence("柚葉ちゃん", 2))
    assert guess("竜司", said("竜司くん", "竜司君、待って", "竜司くん！")) == Guess(MALE, Evidence("竜司くん", 2))


def test_the_familiar_suffixes_count_at_most_line_cap_lines(monkeypatch):
    lines = said(*["柚葉ちゃん"] * 6)
    assert guess("柚葉", lines) == Guess(FEMALE, Evidence("柚葉ちゃん", 6))  # (the note says every line)
    monkeypatch.setattr(sg, "AT_LEAST", sg.LINE_CAP * sg.WEAK_POINTS + 1)
    assert guess("柚葉", lines) == NO_GUESS  # (six lines are LINE_CAP's points)
    monkeypatch.setattr(sg, "AT_LEAST", sg.LINE_CAP * sg.WEAK_POINTS)
    assert guess("柚葉", lines).sex == FEMALE


# ------------------------------------------------------------------ both ways: no guess
def test_cues_that_point_both_ways_give_no_guess():
    assert guess("柚葉", said("柚葉ちゃん", "柚葉ちゃん", "柚葉くん")) == NO_GUESS
    assert guess("柚葉", said("柚葉お嬢様", "柚葉お嬢様", "柚葉兄さん")) == NO_GUESS
    assert guess("竜司", said("竜司兄ちゃん") + said("あたしが行く", speaker="竜司")) == NO_GUESS
    assert guess("竜司", said("俺も行く", "あたしも", speaker="竜司")) == NO_GUESS


def test_genderless_is_never_guessed_and_nothing_found_is_no_guess():
    assert NO_GUESS == Guess("", Evidence("", 0))
    assert guess("", said("ちゃん", "お嬢様")) == NO_GUESS
    assert guess("柚葉", []) == NO_GUESS
    assert guess("柚葉", said("", "竜司お嬢様")) == NO_GUESS  # (another person's form)


# ------------------------------------------------------------------ words as words
def test_a_name_inside_a_longer_name_of_its_script_is_not_that_name():
    assert guess("ハル", said("チハルちゃん", "チハルちゃん！", "チハルお姉ちゃん")) == NO_GUESS
    assert guess("ハル", said("ハルちゃん", "ハルちゃん！")).sex == FEMALE
    assert guess("竜司", said("竜司郎くん", "竜司郎くん")) == NO_GUESS  # (the form is not directly after the name)
    assert guess("ハル", said("ハルカちゃん", "ハルカちゃん")) == NO_GUESS


def test_kun_only_directly_after_the_name_never_as_you_nor_in_a_longer_word():
    lines = said("竜司、君は誰だ", "君主竜司の国", "竜司君主の国", "竜司、君もか")
    assert guess("竜司", lines) == NO_GUESS
    assert sg.name_cues("竜司君主の国", "竜司") == [] and sg.name_cues("竜司君！", "竜司") == [(len(sg.STRONG) + 1, "竜司君")]


def test_siblings_after_a_name_say_nothing_of_it():
    assert guess("芦藤", said("芦藤姉妹", "芦藤兄弟", "芦藤姉弟が来た", "芦藤兄妹")) == NO_GUESS


@pytest.mark.parametrize("line", ["あいつは下僕だ", "公僕として", "見ておれ！", "休んでおれ", "枝がおれた", "おれいを言う",
                                  "オレンジが好き", "まあたしかにそうね", "あたいするね", "ボクサーだ", "わしづかみ",
                                  "根まわしの話", "ぼくじょうへ行く", "私立の学校", "アタシュケース"])
def test_a_first_person_inside_a_longer_word_is_none(line):
    assert [w for w in sg.first_persons(line) if sg.FIRST_PERSON[w][1]] == [], line
    assert guess("竜司", said(line, line, line, speaker="竜司")) == NO_GUESS


@pytest.mark.parametrize("line, word", [("俺は行く", "俺"), ("今俺が行く", "俺"), ("俺様に任せろ", "俺様"),
                                        ("僕達も行く", "僕"), ("それはおれのだ", "おれ"), ("オレが行く", "オレ"),
                                        ("ボク、行くよ", "ボク"), ("ぼくらの町", "ぼく"), ("わしゃ知らん", "わし"),
                                        ("儂が行こう", "儂"), ("あたしってば", "あたし"), ("アタシの番", "アタシ"),
                                        ("あたいの勝ち", "あたい"), ("わたくしが参ります", "わたくし")])
def test_a_first_person_said_as_a_word_is_found(line, word):
    assert sg.first_persons(line) == [word]


# ------------------------------------------------------------------ the person's own lines
def test_the_first_person_counts_only_in_lines_whose_speaker_is_the_name_or_its_rendering():
    assert guess("竜司", said("俺が行く", speaker="竜司")) == Guess(MALE, Evidence("俺", 1))
    assert guess("竜司", said("俺が行く", speaker="Ryuji"), rendering="Ryuji").sex == MALE
    assert guess("竜司", said("俺が行く", speaker="Ryuji")) == NO_GUESS  # (no rendering given)
    assert guess("竜司", said("俺が行く", speaker="竜司さん")) == NO_GUESS  # (exactly the name)
    assert guess("竜司", said("俺が行く", speaker="柚葉")) == NO_GUESS  # (another person's line)
    assert guess("竜司", said("俺が行く")) == NO_GUESS  # (no speaker)
    for key in (WOMAN, MAN, ANOTHER):  # (a speaker without a name names no one)
        assert guess("竜司", said("俺が行く", speaker=key)) == NO_GUESS


def test_a_womans_first_person_is_one_point_a_line_and_the_neutral_ones_none():
    assert guess("柚葉", said("あたしが行く", speaker="柚葉")) == NO_GUESS
    assert guess("柚葉", said("あたしが行く", "あたしの番", speaker="柚葉")) == Guess(FEMALE, Evidence("あたし", 2))
    assert guess("柚葉", said("わたくしが", "アタシは", speaker="柚葉")).sex == FEMALE
    neutral = said("私が行く", "わたしの番", "自分がやる", "うちが行く", "私も", speaker="柚葉")
    assert guess("柚葉", neutral) == NO_GUESS
    assert guess("柚葉", neutral + said("柚葉お姉ちゃん")).sex == FEMALE  # (and they take nothing away)


# ------------------------------------------------------------------ what the guess went by
def test_the_evidence_is_the_cue_with_the_most_points_then_lines_in_its_most_frequent_spelling():
    lines = said("柚葉お嬢様", "柚葉お嬢様、どうぞ", "柚葉姫")
    assert guess("柚葉", lines).evidence == Evidence("柚葉お嬢様", 2)
    lines = said("柚葉姉さん", "柚葉姉さん！", "柚葉お姉ちゃん")
    assert guess("柚葉", lines).evidence == Evidence("柚葉姉さん", 2)
    lines = said("竜司兄さん") + said("俺が行く", speaker="竜司")  # (equal points and lines: the form first)
    assert guess("竜司", lines).evidence == Evidence("竜司兄さん", 1)
    lines = said("柚葉姫") + said(*["柚葉ちゃん"] * 3)  # (LINE_CAP lines of a suffix outweigh one kind)
    assert guess("柚葉", lines).evidence == Evidence("柚葉ちゃん", 3)
