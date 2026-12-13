"""Japanese sound words - the giongo and gitaigo a manga letters on its drawing, and the short cries - and the reading
of such lettering set right.

The list is the program's own, written from general knowledge of the language (no dictionary or site was copied):
some 680 base forms in katakana (`BASES`), from which the forms a page letters come by rule. A reading is
compared through its `skeleton`, where the ways lettering stretches and repeats a sound are folded away:

* hiragana is katakana (どきっ is ドキッ), half-width is full width, and the kanji hand lettering is read as when
  it is a kana's look-alike (力 for カ, 口 for ロ, 一 for ー: `LOOKALIKES`);
* a long mark, a small tsu, a wave dash, the marks ! ? and dots are left out (ドッカーーン！！ is ドカン);
* a small vowel is its vowel, and a vowel that only lengthens the one before it is left out (ハァァ, ハアア: ハ;
  ウォオ: ウオ);
* a sound repeated at once is said once (ドキドキ: ドキ; ゴゴゴゴ: ゴ; アハハハ: アハ).

The first sound of every base form is taken voiced, unvoiced and half-voiced as well (カタ, ガタ; ハタ, バタ, パタ),
as lettering voices a sound to make it heavier. A reading is a candidate (`candidate`) when it is short and kana
alone once its look-alikes are read; `find` takes the readers' readings of a region and gives the sound word they
read alike, or - where no two of them read alike - the one that is a sound word, else one a single kana the readers
mix up in hand lettering (`CONFUSABLE`) makes one, which corrects the reading. Nothing here holds a text of a book;
it is used on readings in memory only.

What a sound word is in each target language is a table of its own, a plain text file that a person who reads the
language can correct (``soundword_tables/<code>.txt``: `parse_table`, `table`); `rendering` looks a reading up in the
table of a language.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, Iterable, Mapping, NamedTuple, Sequence

LOG = logging.getLogger(__name__)

# The base forms, katakana, by what they sound like. Each stands for its lengthened, repeated, small-tsu and voiced
# forms (`skeleton`, `_voicings`): ドン is ドーン, ドンッ, ドンドン and トン as well.
BASES = """
ドン ドカン ドゴン ドガン ドスン ドシン ズドン ズシン バン ガン ゴン ゴツン コツン ゴキン ガキン キン カキン カン
コン ポカ ボカ バキ ボキ ベキ ポキ バコ ボコ ドゴ ドガ ズガ ガツン ガシ ビシ パシ ペシ ベチ パチン バチン ビタン
ベタン ドサ ボテ ドテ ゴロン ドム ズン ボン ボム バフ ボフ ダン タン トン コトン ゴトン ガタン ガシャン ガチャン
ガラン カラン ドボン ザブン ジャボン ポチャン チャポン パリン バリン ゴツ ズガン ボガン バゴン ズバン ゴシャ グシャ
ベシャ ビチャ グチャ メキ メリ ミシ パキン ポキン ドグシャ バシッ ドカッ
シュ ヒュン ビュン ブン ブオン ヴン ザシュ ズバ ザク サク ズシャ ズザ ザン スパ スパン シャキン ジャキン チャキ カチャ
ガチャ カチ カチリ チン キイン ギン バシュ プシュ ブシュ シュパ シャッ
ダ タ ザ サ ス バ パ ガバ ムク ヌ ズイ グイ クル クルリ グル グルン クルン ゴロ コロ コロン ヒョイ ピョン ピョコ
ピョコン ポン スタ テク トコ トテ ドタ ドタバタ バタ パタ ノシ ズカ ドス ノソ ソロ コソ ウロ オロ ヨロ ヨタ フラ ユラ
グラ ガク ブル プル ワナ フル ビク ピク ギク ドキ ゾク ゾワ ヒヤ ゾ ハ ギョ バク ドクン ドク トクン トク ザワ ソワ
ウズ ムズ イラ ムカ モヤ ワク ドギマギ ニヤ ニヤリ ニコ ニ ニカ ニパ ム ムス プイ ツン ジロ ジロリ ギロ ギロリ キ
キリ チラ チラリ キョロ ジ ジー パチ パチクリ ポカン ボー ポー ポ カア カ ボ ボウ メラ ゴウ ゴオ ゴ ドド ズゴゴ ズズ
ダダ タタ パラ バラ ガラ ザー シト ポツ ポタ ピチャ ピチャン ピチョン ポチャ チャプ チャポ バシャ ザバ ジャー ジャバ
チョロ ドバ ブク ゴボ グツ コト ジュー ジュワ ジリ ビリ バリ バチ パリ ピシャ ピカ キラ ギラ チカ ドロ ネバ ベタ ヌル
ツル スベ サラ フワ フンワリ モフ モコ プニ ムニ ムニュ プルン ブルン ボヨン ポヨン ブヨ カチコチ コチ ピン ピーン
ピタ ピタリ ピッタリ ギュ ギュウ グ ググ ギリ ギシ キシ ギイ キイ キキー ガタ ゴト コトリ カタ カラ カランコロン
カシャ パシャ ピロ ピロリン ピコ ピコン ピポ ピポパ ピ ピピ ピンポン ブー ブブ ブーン ブロロ ブオオ ヴォン ドルン
キュル キュ キュイ ウイーン ウィン ガー ガガガ チクタク チ チク ジリリ リーン リン チリン シャラン シャラ ジャラ
チャリン チャリ カツ コツ ペタ ヒタ ズル ズリ ザザ ガサ カサ ゴソ モゾ ゴシ フキ スリ ナデ ポンポン トントン
ヒュー ビュー ビュウ ビュオ サワ ソヨ シーン シン ミンミン チュン ピヨ ホー ケロ ゲロ ゲコ ワン ニャー ニャン ニャオ
ゴロゴロ モー メー ブヒ ヒヒーン パカ ガルル グルル ガオ ウー シャー チュー
ア アア ウ ウウ エ オ オオ イ ン ンン フ フフ ウフフ ハハ アハハ ワハハ ガハハ ギャハハ ケケ ヒヒ イヒヒ クク クス
プ ププ ニシシ ヘヘ エヘヘ ウヘヘ ムフ グフ ホホ オホホ キャ キャー キャア ギャ ギャー ギャア ヒイ ヒ ヒャ ヒャア ヒエ
ウワ ウワア ワア ワー ワ オワ ドワ ウオ ウオオ ウガー オラ ムキー キー ゲ ゲゲ ゲホ ゴホ コホ ケホ ゴフ グハ ガハ ブハ
プハ ハア ゼエ ゼイ ハフ フウ ホ ホウ ヘエ ホオ フム ウン ウーン ムム ヌヌ グヌヌ ギギ グス グスン ヒック シク メソ エーン
ワーン ウエーン ウエエ オギャー ハクション クシュン ヘックション ゲップ グウ クー スー スピー スヤ グガー ムニャ
パク モグ ムシャ バリボリ ボリ ポリ カリ シャキ ゴク ゴクン ゴクリ チュ ペロ ペコ ペコリ ハム アム アーン ガブ カプ
ガツ ズキ ズキン ヒリ ジン ジーン クラ タラ ダラ ジワ ポロ ボロ ツー ブワ ゾゾ
ガーン ズーン ドヨーン チーン ポツン ガックリ シュン ショボン ムカッ カチン プチ ブチ ピキ ドーン バーン ババーン
ジャーン ジャジャーン パンパカパーン チャンチャン キラーン ピカーン ビシィ ドヤ ヌウ ニュ ニュル ヒョコ ヒョッコリ
ソ ソー ササ スス ツツツ ガタンゴトン ゴー ピーポー ファン カンカン パフ プップー ブッブー ピピー
バタン パタン ドタン ポトン ポト ストン ドテン コテン ペタン ポテ ボト ドサリ バサ ファサ フサ ヒラ ハラ ヒラリ ハラリ
ユサ ブチン プツン プツ ブツ ボソ ヒソ ガヤ ワイ ジャリ ズボ スポン ボロン ポロン ピロン ペラ ベラ パラリ ズラ ズラリ
ゾロ ゾロリ ギョロ ジタバタ ドギャン バギャ グワ ゴワ ボワ ポワ ホワ ヌク ホカ ジメ ムシ カラッ スカ スッキリ ハキ
シャン ビシャ ポチ ピョイ ニョキ モク プク プー ブス グサ ズブ ジュク ジュル ジュルリ ゴロリ コロリ ドロン ポワン
ホワン フワン ムワ モワ ウギャ ウギャー ギャン キャン キャイン ワオ ワオーン アオーン ヒャッホー イエーイ オリャ
トリャ セイ テヤ デヤ ウリャ ソリャ ドリャ ドキン ムグ クン モソ
"""

# kanji the hand lettering of a kana is read as (and the dash and bar a long mark is read as)
LOOKALIKES = {"力": "カ", "口": "ロ", "一": "ー", "二": "ニ", "八": "ハ", "工": "エ", "夕": "タ", "卜": "ト",
              "|": "ー", "｜": "ー", "-": "ー", "－": "ー", "―": "ー", "—": "ー", "‐": "ー", "ｰ": "ー",
              "〜": "ー", "～": "ー", "~": "ー"}
MARKS = set("ー!！?？…‥・、。.,，♡♥☆★♪〃゛゜")
SMALL_VOWELS = {"ァ": "ア", "ィ": "イ", "ゥ": "ウ", "ェ": "エ", "ォ": "オ", "ヮ": "ワ", "ヵ": "カ", "ヶ": "ケ"}
SMALL_Y = set("ャュョ")
MOST_MORAE = 6  # a candidate's skeleton holds so many sounds at the most ...
MOST_CHARS = 16  # ... and its reading so many characters

_VOWEL_ROWS = {"ア": "アカガサザタダナハバパマヤャラワ", "イ": "イキギシジチヂニヒビピミリ",
               "ウ": "ウクグスズツヅヌフブプムユュルヴ", "エ": "エケゲセゼテデネヘベペメレ",
               "オ": "オコゴソゾトドノホボポモヨョロヲ"}
VOWEL_OF = {k: v for v, ks in _VOWEL_ROWS.items() for k in ks}
_VOICED = dict(zip("カキクケコサシスセソタチツテトハヒフヘホウ", "ガギグゲゴザジズゼゾダヂヅデドバビブベボヴ"))
_HALF = dict(zip("ハヒフヘホ", "パピプペポ"))
_PLAIN = {**{v: k for k, v in _VOICED.items()}, **{v: k for k, v in _HALF.items()}}


def kana_form(text: str) -> str | None:
    """*text* in katakana, its look-alike kanji and bars read as kana and its spaces left out; None when anything in
    it is no kana nor a mark (`MARKS`)."""
    out = []
    for ch in unicodedata.normalize("NFKC", str(text)):
        if ch.isspace():
            continue
        ch = LOOKALIKES.get(ch, ch)
        if "ぁ" <= ch <= "ゖ":
            ch = chr(ord(ch) + 0x60)
        if not ("ァ" <= ch <= "ヺ" or ch in MARKS):
            return None
        out.append(ch)
    return "".join(out)


def _morae(kana: str) -> list[str]:
    """*kana* (katakana, no marks) cut into its sounds: a kana with the small ャ, ュ or ョ after it is one."""
    out: list[str] = []
    for ch in kana:
        if ch in SMALL_Y and out:
            out[-1] += ch
        else:
            out.append(ch)
    return out


def _once(morae: list[str]) -> list[str]:
    """*morae* with every run of a sound or of a few sounds repeated at once said once (ドキドキ: ドキ)."""
    i = 0
    out = list(morae)
    while i < len(out):
        for size in (1, 2, 3, 4):
            unit = out[i:i + size]
            if len(unit) < size:
                break
            j = i + size
            while out[j:j + size] == unit:
                del out[j:j + size]
        i += 1
    return out


def skeleton(text: str) -> str:
    """What is left of the reading *text* once the ways lettering stretches and repeats a sound are folded away (see
    the module); "" when it is no kana or has none."""
    kana = kana_form(text)
    if not kana:
        return ""
    kept: list[str] = []
    for ch in kana:
        if ch in MARKS or ch == "ッ":
            continue
        ch = SMALL_VOWELS.get(ch, ch)
        before = kept[-1][-1] if kept else ""
        if ch in "アイウエオ" and before and VOWEL_OF.get(before) == ch:
            continue  # (a vowel that lengthens the sound before it)
        kept.append(ch)
    return "".join(_once(_morae("".join(kept))))


def _voicings(skel: str) -> set[str]:
    """*skel* with its first sound unvoiced, voiced and half-voiced as well; a sound alone only as it is (the list
    has the ones lettered alone)."""
    if len(skel) < 2:
        return {skel}
    first, rest = skel[0], skel[1:]
    plain = _PLAIN.get(first, first)
    forms = {first, plain, _VOICED.get(plain, plain), _HALF.get(plain, plain)}
    return {f + rest for f in forms}


def _known() -> frozenset[str]:
    out: set[str] = set()
    for base in BASES.split():
        out |= _voicings(skeleton(base))
    out.discard("")
    return frozenset(out)


KNOWN = _known()


def known(text: str) -> bool:
    """Whether the reading *text* is a sound word of the list (its `skeleton`)."""
    return skeleton(text) in KNOWN


def long_form(text: str) -> str:
    """*text* as `skeleton` folds it but with its lengthening kept, as one long mark (ガァーン, ガアーン: ガーン; ザァァ:
    ザー), and its repeats kept (ドキドキ); "" when it is no kana. ガン and ガーン are one skeleton and two sounds (a
    clang, a shock), as ワン and ワーン are (a bark, a wail)."""
    kana = kana_form(text)
    if not kana:
        return ""
    kept: list[str] = []
    for ch in kana:
        if ch == "ー":
            if kept and kept[-1] != "ー":
                kept.append("ー")
            continue
        if ch in MARKS or ch == "ッ":
            continue
        ch = SMALL_VOWELS.get(ch, ch)
        before = kept[-1][-1] if kept else ""
        if ch in "アイウエオ" and before and (before == "ー" or VOWEL_OF.get(before) == ch):
            if before != "ー":
                kept.append("ー")  # (a vowel that lengthens the sound before it)
            continue
        kept.append(ch)
    return "".join(kept)


# The renderings of the sound words, one table a target language: a text file each in TABLES_DIR, named by the
# language's code (`table_code`), which people who read the language can correct (UTF-8; one sound word a line, its
# base form in katakana as `BASES` writes it or its `long_form`, a tab or two spaces or more, the word a comic in the
# language letters for it, " | " and its meaning in English, " | checked" after a line a reader of the language
# checked; ``#`` begins a note: `parse_table`). en.txt holds the base forms PLaMo 3 Translate gets wrong as a sound
# effect into English - romanised (Zugan for ズガン) or made another word (Cotton for コトン) -, measured on 2026-11-28
# on every base form of the list lettered as a page letters it (tools/sfx_eval.py, docs/OFFLINE_VERIFICATION.md,
# "Sound effects, the kind of a line and PLaMo"): the ones it got wrong told that the line is a sound effect drawn on
# the art, with no earlier pairs, and the ones it got wrong after ten earlier pairs with nothing said, as the app asks;
# the cries and laughs it romanised as English letters them (Ah, Ahaha, Kyaa) are not there. The other languages' tables
# hold those words with a word of their own where the language letters one (written for TASlation from general
# knowledge of the languages, no dictionary or site copied, no native review; measured as glossary on 2026-12-13: the
# model writes the table's word). `rendering` looks a reading up; `plamo.PlamoTranslator._sound` gives a sound
# effect's rendering to the model as the line's glossary entry, into the languages of `plamo.SOUND_TARGETS` (every
# language PLaMo writes; Brazilian Portuguese and Turkish go to the chat translator, which takes none).
TABLES_DIR = Path(__file__).resolve().parent / "soundword_tables"
TABLE_SUFFIX = ".txt"
CHECKED = "checked"  # the mark after a line a reader of the language checked
MOST_RENDERING_CHARS = 40  # a rendering longer than this is no word to letter (a line pasted into the wrong place)
# The target languages (the window's names, `ui.constants.LANGUAGES`, lower case, and the other ways a settings file
# may spell them, as `translate.models` reads them) -> the code a table is named by: PLaMo's code
# (`translate.models.PLAMO_CODES`) for the languages it writes, pt-br and tr for the two the chat translator writes
LANGUAGE_CODES: dict[str, str] = {
    "english": "en", "spanish": "es", "french": "fr", "german": "de", "italian": "it", "russian": "ru", "polish": "pl",
    "dutch": "nl", "indonesian": "id", "vietnamese": "vi", "thai": "th", "chinese (simplified)": "zh-hans",
    "simplified chinese": "zh-hans", "chinese": "zh-hans", "chinese (traditional)": "zh-hant",
    "traditional chinese": "zh-hant", "korean": "ko", "arabic": "ar", "hebrew": "he", "hindi": "hi", "bengali": "bn",
    "portuguese (brazil)": "pt-br", "portuguese": "pt-br", "brazilian portuguese": "pt-br",
    "portuguese (brazilian)": "pt-br", "pt": "pt-br", "turkish": "tr",
}
_CODES = frozenset(LANGUAGE_CODES.values())


class TableLine(NamedTuple):
    """An entry of a table (`parse_table`): the sound word as the line writes it (*base*: a base form of `BASES` or
    its `long_form`), its *rendering*, its *meaning* (English), whether a reader of the language *checked* it, and the
    line's *number* in the file."""

    base: str
    rendering: str
    meaning: str
    checked: bool
    number: int


def _base_forms() -> frozenset[str]:
    bases = BASES.split()
    return frozenset(bases) | frozenset(long_form(b) for b in bases)


def table_code(language: Any) -> str | None:
    """The code the table of the target *language* is named by (``"French"`` -> ``"fr"``, `LANGUAGE_CODES`); a code
    itself (``"zh-hant"``) is that code; None for any other."""
    key = " ".join(str(language or "").split()).lower()
    if key in LANGUAGE_CODES:
        return LANGUAGE_CODES[key]
    return key if key in _CODES else None


def parse_table(text: str) -> tuple[list[TableLine], list[str]]:
    """The entries of a table's *text* (`TableLine`), in order, and what is wrong with each line that is none (its
    number and why), which is left out: a sound word that is no base form of the list nor its `long_form`, one whose
    `long_form` an earlier line has (the same sound), no rendering or no meaning, a rendering with a control character
    or longer than `MOST_RENDERING_CHARS`, a third part that is not `CHECKED`. A line splits at the first space or
    tab (the sound word has none), the rest at " | ". Blank lines and lines that begin with ``#`` are notes."""
    known = _base_forms()
    out: list[TableLine] = []
    problems: list[str] = []
    seen: dict[str, int] = {}
    for number, raw in enumerate(str(text).splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        base = unicodedata.normalize("NFC", parts[0])
        fields = [f.strip() for f in parts[1].split("|")] if len(parts) > 1 else []
        why = ""
        if base not in known:
            why = "no sound word of the list"
        elif len(fields) < 2 or not fields[0] or not fields[1]:
            why = "no rendering or no meaning"
        elif len(fields) > 3 or (len(fields) == 3 and fields[2].lower() != CHECKED):
            why = f'a third part other than "{CHECKED}"'
        elif any(unicodedata.category(ch) == "Cc" for ch in fields[0]) or len(fields[0]) > MOST_RENDERING_CHARS:
            why = "no word to letter"
        elif long_form(base) in seen:
            why = f"the same sound as line {seen[long_form(base)]}"
        if why:
            problems.append(f"line {number}: {why}")
            continue
        seen[long_form(base)] = number
        out.append(TableLine(base, fields[0], fields[1], len(fields) == 3, number))
    return out, problems


def table_path(language: Any) -> Path | None:
    """Where the table of *language* is (there or not), None for a language without a code (`table_code`)."""
    code = table_code(language)
    return TABLES_DIR / f"{code}{TABLE_SUFFIX}" if code else None


def read_table(language: Any) -> tuple[list[TableLine], list[str]]:
    """`parse_table` of the table of *language* as its file stands now; ([], []) when it has none. Raises what reading
    the file raises (the tests and the tools; the app goes through `table`)."""
    path = table_path(language)
    if path is None or not path.is_file():
        return [], []
    return parse_table(path.read_text("utf-8-sig"))


def table_codes() -> list[str]:
    """The codes of the languages that have a table, sorted."""
    return sorted(p.stem for p in TABLES_DIR.glob(f"*{TABLE_SUFFIX}") if p.stem in _CODES)


@lru_cache(maxsize=None)
def _table(folder: str, code: str) -> Mapping[str, tuple[str, str]]:
    path = Path(folder) / f"{code}{TABLE_SUFFIX}"
    try:
        lines, problems = parse_table(path.read_text("utf-8-sig"))
    except FileNotFoundError:
        return MappingProxyType({})
    except (OSError, ValueError) as e:  # (UnicodeDecodeError is a ValueError)
        LOG.warning("sound-word table %s not read: %s", path.name, type(e).__name__)
        return MappingProxyType({})
    for problem in problems:
        LOG.warning("sound-word table %s, %s: left out", path.name, problem)
    return MappingProxyType({long_form(line.base): (line.rendering, line.meaning) for line in lines})


def table(language: Any = "en") -> Mapping[str, tuple[str, str]]:
    """The table of the target *language* (a name or a code, `table_code`): the `long_form` of each sound word ->
    (its rendering, its meaning in English); read once, and empty for a language without one. Never raises: a line
    that is wrong is left out and logged (`parse_table`), a file that cannot be read is an empty table."""
    code = table_code(language)
    return _table(str(TABLES_DIR), code) if code else MappingProxyType({})


def rendering(text: str, language: Any = "en") -> tuple[str, str] | None:
    """(the rendering into *language*, its meaning in English) of the sound word *text* when that language's table
    (`table`) gives its base form one: its `long_form` is that base form's, or is once its repeats are said once
    (ドキドキッ: ドキ); a voicing of a base form is another sound (ガン is not カン). None for any other text, and for a
    language without a table."""
    if not candidate(text):
        return None
    found = table(language)
    if not found:
        return None
    form = long_form(text)
    return found.get(form) or found.get("".join(_once(_morae(form))))


def candidate(text: str) -> bool:
    """Whether the reading *text* may be a sound word: kana alone (`kana_form`), at most MOST_CHARS characters and
    MOST_MORAE sounds."""
    if not text or len(text) > MOST_CHARS:
        return False
    skel = skeleton(text)
    return bool(skel) and len(_morae(skel)) <= MOST_MORAE


# Kana the readers mix up in hand lettering: each reads as any of the others (`find` tries one at a time, only where
# no two readers read alike). Measured on the sample set's 214 pages at full size: the kana one reader read for
# another's in the 33 regions of hand-lettered sound words among those the readers read as short kana (judged by eye;
# ウ and カ 4 times, ジ and バ twice), and a reader's against the gold lines' sound words (ウ and ラ twice, ワ and ア
# once); a small vowel for a large one, as common (5 times between readers, 3 against the gold), `skeleton` folds
# already. The other pairs between readers came from drawing read as kana.
CONFUSABLE_GROUPS = ("ウカ", "ジバ", "ウラ", "ワア")
CONFUSABLE: dict[str, tuple[str, ...]] = {}
for _group in CONFUSABLE_GROUPS:
    for _ch in _group:
        CONFUSABLE[_ch] = tuple(sorted(set(CONFUSABLE.get(_ch, ())) | (set(_group) - {_ch})))


@dataclass(frozen=True)
class Found:
    """A sound word found among a region's readings: its *text* as it is to stand (a reading, its look-alikes written
    as kana, or a reading with one kana changed), and *how*: "read" (as a reader read it, look-alikes aside) or
    "changed" (one kana changed)."""

    text: str
    how: str
    readers: int  # how many of the readings come to it


def _form(reading: str) -> str:
    """*reading* with its look-alike kanji and bars written as kana and its spaces left out, all else as it was
    (hiragana stays, and so do its dots)."""
    return "".join(LOOKALIKES.get(ch, ch) for ch in reading if not ch.isspace())


def find(readings: Sequence[str]) -> Found | None:
    """The sound word among *readings* (a region's, the first reader's first). Readers that come to one skeleton -
    two of them, or the one reading there is - are taken at their word: it stands when it is a sound word of the list
    (the first reader's reading when it is among them, else the one most of them read; "read"), and nothing is found
    when it is none: a short line in kana that they read alike is no reading to set right. Only where no two of them
    come to one skeleton is a reading that is a sound word taken (the earlier first), else the one most of them come
    to with a single kana changed for one it is mixed up with (`CONFUSABLE`, "changed"). None when nothing is (or no
    reading is a `candidate`)."""
    readings = [r for r in readings if r and candidate(r)]
    if not readings:
        return None
    groups: dict[str, list[str]] = {}
    for text in readings:
        groups.setdefault(skeleton(text), []).append(text)
    best = max(groups, key=lambda k: (len(groups[k]), -readings.index(groups[k][0])))
    if len(groups[best]) >= 2 or len(readings) == 1:
        if best not in KNOWN:
            return None
        group = groups[best]
        text = readings[0] if readings[0] in group else max(group, key=lambda t: (group.count(t), -group.index(t)))
        return Found(_form(text), "read", len(group))
    for text in readings:
        if skeleton(text) in KNOWN:
            return Found(_form(text), "read", 1)
    votes: dict[str, list[str]] = {}
    for text in readings:
        seen: set[str] = set()
        for form in _variants(_form(text)):
            skel = skeleton(form)
            if skel in KNOWN and skel not in seen:
                seen.add(skel)
                votes.setdefault(skel, []).append(form)
    if not votes:
        return None
    best = max(votes, key=lambda k: len(votes[k]))  # (ties: the earlier reading's, as dicts keep their order)
    return Found(votes[best][0], "changed", len(votes[best]))


def _variants(text: str) -> list[str]:
    """*text* with one kana changed for one it is mixed up with (`CONFUSABLE`), each way once; *text* itself not."""
    out = []
    for i, ch in enumerate(text):
        k = LOOKALIKES.get(ch, ch)
        hira = "ぁ" <= k <= "ゖ"
        kata = chr(ord(k) + 0x60) if hira else k
        for other in CONFUSABLE.get(kata, ()):
            other = chr(ord(other) - 0x60) if hira and "ァ" <= other <= "ヶ" else other
            out.append(text[:i] + other + text[i + 1:])
    return out


def agree(readings: Iterable[str]) -> bool:
    """Whether two of the readers read alike, or one alone read (their readings compared once spaces and
    compatibility forms are folded); not where each read another thing."""
    texts = [re.sub(r"\s+", "", unicodedata.normalize("NFKC", t)) for t in readings if t is not None]
    return len(texts) <= 1 or len(set(texts)) < len(texts)
