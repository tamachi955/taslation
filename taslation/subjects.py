"""The subject a Japanese line leaves out, as the reader gives it in the region editor: I, we, you (familiar), you
(polite), he, she or they (the owner's decisions of 2026-12-07 and 2026-12-12).

Japanese leaves the subject of a line out where the scene tells it, and the translator (PLaMo 3 Translate above all)
then guesses the person, wrong on about 8 % of such lines of the sample set (a question put to someone translated as
one about "she"). What the model is told beside a line changes nothing (who speaks to whom in its reference text, in
English or in Japanese), and no judge found the lines (docs/OFFLINE_VERIFICATION.md, "The subject a line leaves out");
what mends them is the subject written in the Japanese the model is sent. So the reader, who sees the scene, chooses
it, and nothing here is automatic.

"You" comes in two forms, for the person addressed: familiar (君は: a friend, a child, someone close) and
polite (あなたは). Into French and Russian the familiar or polite "you" of the answer (tu or vous, ты or вы) was the
wrong one in 22 of 254 answers with あなたは written and in 15 of 254 with the form chosen by the relation, the
meaning no worse (docs/OFFLINE_VERIFICATION.md, "You, familiar or polite"). Neither form says the person's sex: a
mark of it written into the line came back in nearly every answer.

A region keeps one of `KEYS` as its ``subject`` (`regions.TextRegion.subject`, `annotations.RegionNote.subject`, its
facts' ``subject``: `regions.region_meta`), the same whatever the window's language, so that a book's notes, its line
memo and a backup mean the same in every language; "" for none, which every region saved before has. A key this
version does not know counts as none. "you", the one "you" before the two forms, is the polite form: a region, a
line memo entry, a backup or a file that has it reads and is asked as before (あなたは), and "you-familiar" is the
familiar one (a version before it reads it as none).

* `shown`: the window's word for a key ("I", "We", ..., and "(not set)" for none, the Kind list's word; through
  `i18n`): the region editor's list (`choices`) and the box's label in translator mode.
* `stored`: the key of a word of the editor's list ("" for any other text).
* `written`: the line as a translator is sent it (`plamo.PlamoTranslator._line`, `chat.ChatTranslator.build_messages`):
  the subject's Japanese (`JAPANESE`: 私は, 私たちは, 君は, あなたは, 彼は, 彼女は, 彼らは) put before the line,
  unless the line already begins with exactly that word. Only the request is written so: the region's reading, the
  "Read as:" field, the earlier (Japanese, translation) pairs the lines after it get, the glossary looked up, the
  names learnt and the line memo's key keep the line as read (rewritten lines in the history changed the wording of
  other lines in the measurement).
* `grouped`, `joined`, `row_subject`: the region editor's Compare, which asks the line once with each key
  (`pipeline.Pipeline.ask_subjects`) and lists the answers side by side - one row per distinct answer, labelled with
  the window's words of the subjects that gave it ("You (familiar) / You (polite)": into English the two forms of
  "you" mostly answer alike), and the subject a row sets when it is clicked. Asked with three subjects written (私は,
  君は, 彼は), an answer with the right person and a sound meaning was among a line's for 14 of the 17 lines whose
  person the reading got wrong in a measurement of 2026-12-13 (docs/OFFLINE_VERIFICATION.md, "The subject a line
  leaves out"); the reader, who sees the picture, picks.

Nothing here reads the book."""

from __future__ import annotations

from typing import Any, Iterable, Mapping

KEYS = ("i", "we", "you-familiar", "you", "he", "she", "they")  # in the order the editor's list has them, after none
# the window's words (`shown`): none as the Kind list says it, the persons as a pronoun each ("you" as its two forms)
WORDS = {"": "(not set)", "i": "I", "we": "We", "you-familiar": "You (familiar)", "you": "You (polite)", "he": "He",
         "she": "She", "they": "They"}
# what is written before the line for the model (`written`): the pronoun and the topic particle, plain and polite
# enough for any speaker, "you" familiar or polite; the measurement put お前は, あなたたちは, 彼は and 僕は before the
# lines by hand, and each answer took the person written
JAPANESE = {"i": "私は", "we": "私たちは", "you-familiar": "君は", "you": "あなたは", "he": "彼は", "she": "彼女は",
            "they": "彼らは"}


def known(subject: Any) -> str:
    """*subject* as a key of `KEYS`, or "" (none, or a key this version does not know)."""
    subject = str(subject or "").strip()
    return subject if subject in JAPANESE else ""


def of(facts: Mapping[str, Any] | None) -> str:
    """The subject in a line's *facts* (``subject``, `regions.region_meta`): a key of `KEYS`, or ""."""
    return known((facts or {}).get("subject"))


def shown(subject: Any) -> str:
    """*subject* as the window shows it: the window's word for its key, "(not set)" for none."""
    from .i18n import _

    return _(WORDS[known(subject)])


def choices() -> list[str]:
    """The region editor's list: none, then the persons of `KEYS`, in the window's words."""
    return [shown(key) for key in ("", *KEYS)]


def stored(word: Any) -> str:
    """The key of *word*, an entry of the editor's list (`choices`) in the window's language, or a key itself; ""
    for none and for any other text."""
    word = str(word or "").strip()
    if word in JAPANESE:
        return word
    return next((key for key in KEYS if shown(key) == word), "")


def written(line: str, subject: Any) -> str:
    """*line* as a translator is sent it with *subject* (a key; else *line* as it is): the subject's Japanese
    (`JAPANESE`) before it, the spaces before the line left out - but *line* as it is where it already begins with
    exactly that word (a written subject is never written twice). A joined run's lines (a line break between bubbles)
    get it before the first."""
    word = JAPANESE.get(known(subject))
    line = str(line)
    if not word:
        return line
    head = line.lstrip()
    return line if head.startswith(word) else word + head


JOIN = " / "  # between the words of the subjects that gave one answer (`joined`)


def grouped(answers: Iterable[tuple[Any, Any]]) -> list[tuple[tuple[str, ...], str]]:
    """The answers of the editor's Compare - (key, the line's translation asked with that subject) - as its rows: one
    per distinct answer (its spaces round it left out), with the keys that gave it in the order of `KEYS`, the rows in
    the order of their first key. An empty answer, and a key this version does not know, are left out."""
    rows: dict[str, list[str]] = {}
    for key, text in answers:
        key, text = known(key), str(text or "").strip()
        if key and text and key not in rows.get(text, ()):
            rows.setdefault(text, []).append(key)
    ordered = [(tuple(sorted(keys, key=KEYS.index)), text) for text, keys in rows.items()]
    return sorted(ordered, key=lambda row: KEYS.index(row[0][0]))


def joined(keys: Iterable[Any]) -> str:
    """A row of Compare labelled: the window's words of its subjects (`shown`), joined ("You (familiar) / You
    (polite)")."""
    return JOIN.join(shown(key) for key in keys if known(key))


def row_subject(keys: Iterable[Any], current: Any = "") -> str:
    """The subject a row of Compare sets when it is clicked: the one chosen now (*current*) where it is among the
    row's *keys*, else the row's first; "" for a row without a key this version knows."""
    keys = [known(key) for key in keys if known(key)]
    current = known(current)
    return current if current in keys else (keys[0] if keys else "")


__all__ = ["JAPANESE", "JOIN", "KEYS", "WORDS", "choices", "grouped", "joined", "known", "of", "row_subject",
           "shown", "stored", "written"]
