"""A person's sex guessed from the book's own Japanese lines, for the box that offers a name new to the series sheet
(`ui.new_names`, `dialogs.new_names.NewNameDialog`) to propose: the radio chosen when the name is shown, with one quiet
line that says what the guess went by. It is a proposal and nothing more. Nothing here writes anything; the sheet gets
a sex only when the reader presses Add with it chosen. (Measured 2026-12-05 on the sample pages: a character's sex in
the series sheet is what reliably mends a "Mr." said of a woman and the like - once the reader has filled it in.)

What counts is how the book's lines write the name, or what the person says of themselves, never a model's guess and
never the name itself (its kanji or its sound say nothing here):

* a form written directly after the name that says its bearer's sex (`STRONG`: 柚葉お嬢様, 竜司兄さん, 柚葉姫), or one of
  a few titles directly before it (お嬢様柚葉, 王子竜司): `KIND_POINTS` for each kind the lines show, however many lines
  show it;
* a familiar suffix directly after the name (`WEAK`: ちゃん for a girl, くん / 君 for a boy, each said of the other sex
  often enough): `WEAK_POINTS` for each line that has one, at most `LINE_CAP` lines;
* the first person of the lines whose speaker, as the region has it, is the name or its rendering (`FIRST_PERSON`: 俺,
  僕, わし ... for a man, two points a line; あたし, わたくし ... for a woman, one point a line, since some men say them
  too; at most `LINE_CAP` lines; 私, 自分, うち say nothing). A speaker the region keeps as a key (`speakers.UNNAMED`: a
  woman, a man, a genderless being) names no one (`speakers.named`).

さん, 様, 殿, 氏, 先生, 先輩 and every other form say nothing. A sex is guessed only when its points are at least
`AT_LEAST` and the other sex has none (`guess`): anything that points both ways is no guess, and "genderless" is never
guessed. Words are matched as words as far as Japanese lets them be: the name not inside a longer word of its own
script (ハル in チハル: `_name_at`), a form only directly against the name (君 as "you", or in 君主, says nothing; a name
before 姉妹, 兄弟 and the like is a family's: `LONGER_WORDS`), a first person not inside a longer word (僕 in 下僕, おれ in
おれい, オレ in オレンジ, あたし in まあたしかに: `_first_person_at`).

Pure: no I/O, no window, nothing logged."""

from __future__ import annotations

from collections import Counter
from typing import Iterable, NamedTuple

from .speakers import named

FEMALE, MALE = "female", "male"
SEXES = (FEMALE, MALE)


class Kind(NamedTuple):
    """One kind of cue in a name's company: the sex it says, the forms that write it directly after the name and those
    that write it directly before it (the longest form found at a place is the one taken)."""

    sex: str
    after: tuple[str, ...]
    before: tuple[str, ...] = ()


class Evidence(NamedTuple):
    """What a guess went by, for the box's note: the cue as the book writes it (the name with its form, or the first
    person word) and how many lines have it so written."""

    cue: str = ""
    lines: int = 0


class Guess(NamedTuple):
    """The sex guessed ("", "female" or "male"; never "genderless") and what it went by (empty with no guess)."""

    sex: str = ""
    evidence: Evidence = Evidence()


NO_GUESS = Guess()

# --- the points (a tuner's knobs; the decision needs AT_LEAST for one sex and none at all for the other, so that the
# caps change no decision today: they are kept for a rule that weighs one sex against the other)
KIND_POINTS = 2  # a kind of `STRONG` found in any line, once however many lines have it
WEAK_POINTS = 1  # a line with a form of `WEAK` after the name ...
LINE_CAP = 3  # ... and with a first person of `FIRST_PERSON`: at most this many lines count
AT_LEAST = 2  # the points a sex needs, the other sex having none

# Forms that say their bearer's sex, written directly after the name (and a few titles directly before it): a title, a
# kinship word used as the address, the word for a young lady or a young master. Each kind gives KIND_POINTS once. The
# spellings in kana and with お of a kinship word are the same kind as its kanji. "母さん" and "父さん" only as written
# (a name before お母さん can be the child's: a parent called by the child's name).
STRONG: tuple[Kind, ...] = (
    Kind(FEMALE, ("嬢",)),
    Kind(FEMALE, ("お嬢様", "お嬢さん"), ("お嬢様", "お嬢さん")),
    Kind(FEMALE, ("姫",)),
    Kind(FEMALE, ("王女",), ("王女",)),
    Kind(FEMALE, ("女王",), ("女王",)),
    Kind(FEMALE, ("夫人",)),
    Kind(FEMALE, ("姉", "姉さん", "姉ちゃん", "姉様", "姉貴", "お姉ちゃん", "お姉さん", "お姉様", "ねえさん", "ねえちゃん",
                  "ねーちゃん")),
    Kind(FEMALE, ("婆", "ばあちゃん", "ばあさん", "おばあちゃん", "おばあさん", "おばさん", "おばちゃん")),
    Kind(FEMALE, ("母さん",)),
    Kind(MALE, ("兄", "兄さん", "兄ちゃん", "兄様", "兄貴", "お兄ちゃん", "お兄さん", "お兄様", "にいさん", "にいちゃん",
                "にーちゃん")),
    Kind(MALE, ("王子",), ("王子",)),
    Kind(MALE, ("爺", "じいちゃん", "じいさん", "おじいちゃん", "おじいさん", "おじさん", "おじちゃん")),
    Kind(MALE, ("父さん",)),
    Kind(MALE, ("坊", "坊ちゃん")),
)

# Familiar suffixes directly after the name, each said of the other sex often enough (a boy's nickname with ちゃん, a
# woman a superior calls くん): WEAK_POINTS for each line that has one, at most LINE_CAP lines
WEAK: tuple[Kind, ...] = (
    Kind(FEMALE, ("ちゃん",)),
    Kind(MALE, ("くん", "君")),
)

# Words that begin where a form would and make it no form of the name: a ruler (君主, 君臨), and siblings, whose name
# before them is the family's (姉妹, 兄弟, 姉弟, 兄妹: both sexes, or a family name said of them all)
LONGER_WORDS = ("君主", "君臨", "姉妹", "兄弟", "姉弟", "兄妹")

# The first person of a line whose speaker is the person: (sex, points for each line). 私, わたし, 自分 and うち are said
# by both sexes (no points: kept so that they are matched whole, and to be tuned); あたし and わたくし by some men too
# (one point: two lines make a guess)
FIRST_PERSON: dict[str, tuple[str, int]] = {
    "俺": (MALE, 2), "俺様": (MALE, 2), "オレ": (MALE, 2), "おれ": (MALE, 2), "僕": (MALE, 2), "ボク": (MALE, 2),
    "ぼく": (MALE, 2), "わし": (MALE, 2), "儂": (MALE, 2),
    "あたし": (FEMALE, 1), "アタシ": (FEMALE, 1), "あたい": (FEMALE, 1), "わたくし": (FEMALE, 1),
    "私": ("", 0), "わたし": ("", 0), "自分": ("", 0), "うち": ("", 0),
}

# --- what may stand beside a first person in kana or kanji for it to be the word (not part of a longer one)
# the particles a first person in hiragana may follow (any other hiragana before it: inside a word, まあたしかに); not
# て, で, と (見ておれ, 休んでおれ, とおれ: a verb's おれ)
PARTICLES_BEFORE = "はがもをにねよさぞぜかやな"
# what a first person in hiragana may be followed by when a hiragana follows it (not か: まあたしかに; not る, た, い:
# 折れる, 折れた, お礼)
FOLLOWERS = ("は", "が", "の", "も", "に", "を", "へ", "と", "で", "や", "よ", "ね", "さ", "ぞ", "ぜ", "だ", "じゃ", "ゃ",
             "って", "っち", "ら", "たち", "なら", "なんか", "なんて", "しか", "だけ", "まで", "から", "より", "こそ", "んち",
             "んとこ")
# the kanji a first person in kanji may be followed by (any other: a longer word, 私立, 僕婢)
KANJI_FOLLOWERS = ("達", "等", "様", "自身", "的", "一人", "以外")
# first persons in kanji that no longer word ends with: a kanji before them is another word's end (今俺は), not theirs
NO_COMPOUND = ("俺", "俺様", "儂")


def _script(ch: str) -> str:
    """"hira", "kata", "kanji" or "" for any other character. The long-vowel mark goes on a word in either kana."""
    if "ぁ" <= ch <= "ゖ" or ch in "ゝゞ":
        return "hira"
    if "ァ" <= ch <= "ヺ" or ch in "ヽヾ":
        return "kata"
    if "一" <= ch <= "鿿" or ch in "々〆":
        return "kanji"
    return ""


def _kana_on(ch: str, script: str) -> bool:
    """Whether *ch* would go on a word in the kana *script* ("hira" or "kata"): a kana of it or the long-vowel mark."""
    return ch == "ー" or _script(ch) == script


def _name_at(line: str, start: int, name: str) -> bool:
    """Whether the name *name* found at *start* of *line* is not the end of a longer word of its own script: no
    katakana before a katakana name (ハル in チハル), no hiragana but a particle before a hiragana one. A kanji name may
    follow a kanji (a family name before a given name)."""
    if start == 0:
        return True
    first, before = _script(name[0]), line[start - 1]
    if first == "kata":
        return not _kana_on(before, "kata")
    if first == "hira":
        return not _kana_on(before, "hira") or before in PARTICLES_BEFORE
    return True


def _first_person_at(line: str, start: int, word: str) -> bool:
    """Whether the first person *word* found at *start* of *line* is that word, not part of a longer one (see the
    tables above `_script`)."""
    end = start + len(word)
    before = line[start - 1] if start > 0 else ""
    after = line[end] if end < len(line) else ""
    script = _script(word[0])
    if script == "kata":
        return not (before and _kana_on(before, "kata")) and not (after and _kana_on(after, "kata"))
    if script == "hira":
        if before and _kana_on(before, "hira") and before not in PARTICLES_BEFORE:
            return False
        return not (after and _kana_on(after, "hira")) or line.startswith(FOLLOWERS, end)
    if before and _script(before) == "kanji" and word not in NO_COMPOUND:
        return False  # (下僕, 公私)
    return not (after and _script(after) == "kanji") or line.startswith(KANJI_FOLLOWERS, end)


def first_persons(line: str) -> list[str]:
    """The first persons of `FIRST_PERSON` that *line* says, as written, in order (the longest at each place: 俺様, not
    俺; each a word, `_first_person_at`)."""
    words = sorted(FIRST_PERSON, key=len, reverse=True)
    out: list[str] = []
    at = 0
    while at < len(line):
        found = next((w for w in words if line.startswith(w, at) and _first_person_at(line, at, w)), "")
        if found:
            out.append(found)
            at += len(found)
        else:
            at += 1
    return out


def name_cues(line: str, name: str) -> list[tuple[int, str]]:
    """(the index of the kind in `STRONG` + `WEAK`, the cue as written: the name with its form) for each place *line*
    writes *name* with a form of a kind directly after it or before it (the longest form at a place; none where one of
    `LONGER_WORDS` begins after the name)."""
    kinds = STRONG + WEAK
    out: list[tuple[int, str]] = []
    at = line.find(name) if name else -1
    while at >= 0:
        # (a title right before the name ends there: the name is no longer word's end then)
        before = [(len(f), k, f) for k, kind in enumerate(kinds) for f in kind.before
                  if at >= len(f) and line[at - len(f):at] == f]
        if before or _name_at(line, at, name):
            end = at + len(name)
            if not line.startswith(LONGER_WORDS, end):
                after = [(len(f), k, f) for k, kind in enumerate(kinds) for f in kind.after if line.startswith(f, end)]
                if after:
                    _n, k, form = max(after)
                    out.append((k, name + form))
            if before:
                _n, k, form = max(before)
                out.append((k, form + name))
        at = line.find(name, at + 1)
    return out


def _plain(text: object) -> str:
    """*text* with its spaces and line breaks taken out (a line read in columns, or joined with spaces)."""
    return "".join(str(text or "").split())


def guess(name: str, lines: Iterable[tuple[str, str]], rendering: str = "") -> Guess:
    """The sex of the person called *name* (as the book writes it) by *lines*: (a Japanese line of the book, its
    speaker as the region has it or "") - `NO_GUESS` unless one sex has `AT_LEAST` points and the other none (see the
    module's docstring). A line whose speaker is *name* or its *rendering* counts its first person. The guess's
    evidence is its sex's cue with the most points (then the most lines, then the first in the tables): as written,
    the most frequent spelling of it, and the lines that have that spelling."""
    name, rendering = _plain(name), str(rendering or "").strip()
    if not name:
        return NO_GUESS
    persons = {name} | ({rendering} if rendering else set())
    kinds = STRONG + WEAK
    kind_lines: Counter[int] = Counter()  # kind -> lines with it
    written: dict[int, Counter[str]] = {}  # kind -> its spellings as written -> lines with each
    person_points: dict[str, list[int]] = {sex: [] for sex in SEXES}  # sex -> the points of each of the person's lines
    person_words: dict[str, Counter[str]] = {sex: Counter() for sex in SEXES}  # sex -> first person -> lines
    for text, speaker in lines:
        text = _plain(text)
        if not text:
            continue
        seen: dict[int, set[str]] = {}
        for k, cue in name_cues(text, name):
            seen.setdefault(k, set()).add(cue)
        for k, spelt in seen.items():
            kind_lines[k] += 1
            written.setdefault(k, Counter()).update(spelt)
        if named(speaker).strip() in persons:
            said = [w for w in dict.fromkeys(first_persons(text)) if FIRST_PERSON[w][1] > 0]
            for sex in SEXES:
                mine = [w for w in said if FIRST_PERSON[w][0] == sex]
                if mine:  # (a line counts once for a sex, with its strongest word)
                    person_points[sex].append(max(FIRST_PERSON[w][1] for w in mine))
                    person_words[sex].update(mine)
    # (sex, points, lines, order, spellings) of each cue found
    cues: list[tuple[str, int, int, int, Counter[str]]] = []
    for k, n in kind_lines.items():
        points = KIND_POINTS if k < len(STRONG) else WEAK_POINTS * min(n, LINE_CAP)
        cues.append((kinds[k].sex, points, n, k, written[k]))
    for order, sex in enumerate(SEXES, start=len(kinds)):
        got = sorted(person_points[sex], reverse=True)
        if got:
            cues.append((sex, sum(got[:LINE_CAP]), len(got), order, person_words[sex]))
    totals = {sex: sum(points for s, points, *_rest in cues if s == sex) for sex in SEXES}
    sex = next((s for s in SEXES if totals[s] >= AT_LEAST and all(totals[o] == 0 for o in SEXES if o != s)), "")
    if not sex:
        return NO_GUESS
    _s, _points, _n, _order, spellings = min((c for c in cues if c[0] == sex), key=lambda c: (-c[1], -c[2], c[3]))
    cue, count = min(spellings.items(), key=lambda item: (-item[1], item[0]))
    return Guess(sex, Evidence(cue, count))


__all__ = ["AT_LEAST", "Evidence", "FEMALE", "FIRST_PERSON", "FOLLOWERS", "Guess", "KANJI_FOLLOWERS", "KIND_POINTS",
           "Kind", "LINE_CAP", "LONGER_WORDS", "MALE", "NO_COMPOUND", "NO_GUESS", "PARTICLES_BEFORE", "SEXES",
           "STRONG", "WEAK", "WEAK_POINTS", "first_persons", "guess", "name_cues"]
