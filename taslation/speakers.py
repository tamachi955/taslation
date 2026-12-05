"""The speakers the region editor offers besides the series sheet's names: a woman, a man and a genderless being (a monster, say), for a line
whose speaker the reader knows to be no one the sheet names, or no one named at all (the owner's decision of
2026-12-05).

A region keeps one of them as a fixed key in its ``speaker`` (`WOMAN`, `MAN`, `ANOTHER`), the same whatever the
window's language, so that a book's notes, its line memo and a backup mean the same in every language: a character of
the Unicode private use area (`MARK`) before a plain word. No keyboard types that character, the text cleaning of the
premises keeps it (`textclean.clean_text` takes out controls, not private use), and the editor takes it out of a speaker
typed or pasted (`stored`), so that no name a reader types is ever read as a key. A speaker saved before has none and
loads, is shown and is sent to the model as before.

* `shown`: the window's word for a key ("A woman", "A man", "Genderless", through `i18n`: the region editor's list
  and field, the box's label in translator mode); a name as it is.
* `stored`: what the editor's field keeps: the speaker it opened with while the field still shows it, the sheet's name
  where the field holds one, a key where it holds the window's word for it, else the text typed, `MARK` taken out.
* `named`: the speaker as a character of the series sheet may be looked up by (`terms._sheet_hits`, and through it the
  term check, the review flags, the line memo and the translators' glossaries): "" for a key, which names no one.
* `for_model`: what a translator is told of the speaker (`plamo.PlamoTranslator._context`, `chat.ChatTranslator.
  build_messages`): "a woman", "a man", nothing for a genderless being (kept and shown, never sent), a name as it is, byte
  for byte as before. Whether a woman or a man so told changes a translation was not measured; it can matter where the
  target language's words follow the speaker's sex.

Nothing here reads the book or the series sheet."""

from __future__ import annotations

from typing import Iterable

MARK = ""  # (U+E000, private use: in no font, on no keyboard; `clean_text` keeps it)
WOMAN = MARK + "woman"
MAN = MARK + "man"
ANOTHER = MARK + "another"
UNNAMED = (WOMAN, MAN, ANOTHER)  # in the order the editor's list has them, after the sheet's names
WORDS = {WOMAN: "A woman", MAN: "A man", ANOTHER: "Genderless"}  # the window's words (`shown`)
FOR_MODEL = {WOMAN: "a woman", MAN: "a man", ANOTHER: ""}  # what a translator is told ("": nothing)


def is_unnamed(speaker: str) -> bool:
    """Whether *speaker* is a key of this module's (one of `UNNAMED`, or a key of a later version's: `MARK` first)."""
    return str(speaker or "").strip().startswith(MARK)


def named(speaker: str) -> str:
    """*speaker* as a name the series sheet may know: "" for a key."""
    return "" if is_unnamed(speaker) else str(speaker or "")


def for_model(speaker: str) -> str:
    """What a translator is told of *speaker*: the plain English of a key ("" for a genderless being, and for a key this
    version does not know), a name as it is."""
    if not is_unnamed(speaker):
        return str(speaker or "")
    return FOR_MODEL.get(str(speaker).strip(), "")


def shown(speaker: str) -> str:
    """*speaker* as the window shows it: the window's word for a key, a name as it is (a later version's key: its word
    after `MARK`)."""
    speaker = str(speaker or "")
    if not is_unnamed(speaker):
        return speaker
    from .i18n import _

    key = speaker.strip()
    return _(WORDS[key]) if key in WORDS else key.replace(MARK, "")


def choices(names: Iterable[str]) -> list[str]:
    """The region editor's list: the series sheet's *names* (`annotations.Glossary.speaker_names`), then the window's
    words for `UNNAMED` in their order, none twice."""
    return list(dict.fromkeys([*(str(n) for n in names if n), *(shown(k) for k in UNNAMED)]))


def stored(text: str, before: str = "", names: Iterable[str] = ()) -> str:
    """What the region editor keeps of the speaker field's *text*: *before* (the region's speaker when the editor
    opened) while the field still shows it (`shown`); the series sheet's name where *text* is one of *names* (a name
    the sheet has comes before the window's word for a key); the key where *text* is the window's word for one; else
    *text* as typed, trimmed, `MARK` taken out (no typed name is ever a key)."""
    text = str(text or "").strip()
    before = str(before or "")
    if text == shown(before).strip():
        return before
    if text in {str(n) for n in names}:
        return text
    key = next((k for k in UNNAMED if text == shown(k)), None)
    if key is not None:
        return key
    return text.replace(MARK, "").strip()


__all__ = ["ANOTHER", "FOR_MODEL", "MAN", "MARK", "UNNAMED", "WOMAN", "WORDS", "choices", "for_model", "is_unnamed",
           "named", "shown", "stored"]
