"""The speaker's name written into a line for PLaMo, in the form a script has it (``名前：…``), and taken off its
answer again: what mends the speaker's own forms where the target language marks the speaker's sex
(`plamo.SPEAKER_LINE_TARGETS`: French and Russian).

Measured on 2026-12-12 (PLaMo 3 Translate 2B, two titles of the public sample set with every line's speaker,
docs/OFFLINE_VERIFICATION.md, "The speaker's name in the line"): with the name written before the line, the speaker's
own gender came out wrong in 5 to 8 of 50 Russian lines instead of 17, and in 2 to 4 of about 20 French lines instead of
6; the meaning and the person were within the noise, and English gained nothing. It comes from the name in the line
asked, not from the earlier pairs: an earlier pair stays the line as read and the answer as stripped. Put into the
line's ``glossary`` the name doubled the time per line (the glossary sits between the earlier pairs and the line, so the
server's cached prompt ends before it); left out, a line costs 0.06 to 0.10 s more. Known: in Russian the speaker's sex
leaks into a few forms meant for the person addressed.

* `label`: the name written before the line - the series sheet's own spelling of a character it knows by its name or
  its rendering (`annotations.Glossary.get_character`: the Japanese as the book writes it), else the speaker as the
  reader gave it; "" for a speaker the region editor offers for someone the line does not name (a woman, a man, a
  genderless being: `speakers.named`), which has no name to write.
* `labelled`: the line as it is sent: the name, a full-width colon, the line (a joined run's lines after it, the name
  once, before the first).
* `names`: what the answer's label may be: the name as the sheet and the glossary render it, the sheet's Japanese, the
  speaker as given, longest first.
* `stripped`: the answer without its label and the quotation marks the script form wraps it in, line by line (see the
  function). Only an answer to a line sent with a name is stripped: a line sent plain keeps its answer as written (a
  caption answered "Shop owner: ..." is the caption's own words).

Counted over the 8,100 answers of the measurement, the rule took every label off and lost no word once a name
followed by an apostrophe and a letter ("Won't" for a speaker named Won) was no label."""

from __future__ import annotations

import re
from typing import Any, Iterable, Sequence

from ..speakers import named

COLON = "："  # (what the name and the line are parted by in what is sent: a script's full-width colon)
# the pairs of quotation marks the answer may be wrapped in, opening -> its closing marks
QUOTES: dict[str, str] = {'"': '"', "“": "”", "«": "»", "„": "“”", "‹": "›", "‘": "’"}
SPACES = " \t   　"  # (spaces round a label and inside French quotation marks)
DASHES = "-–—"  # (a label's dash, ``Name - …``, and a dialogue dash after a label, ``Name: — …``)
TRAIL = ".!?…,"  # what may follow the closing mark of a line wrapped whole («…». in Russian), at most three of them
LABEL_MOST = 30  # characters a label the sheet does not give may have at most ...
LABEL_WORDS = 3  # ... and words
_ASIDE = re.compile(r"^[ \t   ]*[(（][^)）\n]{1,24}[)）]")  # ("Aki (thinking): …")
_NOT_IN_LABEL = set(":：«»\"“”„()（）") | set(SPACES)


def label(speaker: Any, sheet: Any = None) -> str:
    """The name written before a line whose speaker is *speaker* (the region's ``speaker``): the series *sheet*'s own
    spelling of a character it knows by *speaker* (its name or its rendering), else *speaker* as given, on one line;
    "" for none and for a key of `speakers` (a woman, a man, a genderless being)."""
    name = " ".join(named(str(speaker or "")).split())
    if not name:
        return ""
    found = sheet.get_character(name) if sheet is not None and hasattr(sheet, "get_character") else None
    own = " ".join(str(getattr(found, "name", "") or "").split()) if found is not None else ""
    return own or name


def labelled(text: str, name: str) -> str:
    """*text* (a line, or a joined run's lines) as it is sent with the speaker's *name* before it."""
    return f"{name}{COLON}{text}" if name else str(text)


def names(name: str, speaker: Any = "", sheet: Any = None, renderings: Iterable[str] = ()) -> list[str]:
    """What an answer's label may spell: the label *name*, the *speaker* as given, the sheet's character (its Japanese
    and its rendering) and the glossary's *renderings* of the name, each once, the longest first."""
    out = [name, " ".join(named(str(speaker or "")).split()), *renderings]
    found = sheet.get_character(name) if sheet is not None and hasattr(sheet, "get_character") and name else None
    if found is not None:
        out += [found.name, found.rendering]
    clean = {" ".join(str(n or "").split()) for n in out}
    return sorted((n for n in clean if n), key=lambda n: (-len(n), n))


def _after_name(rest: str) -> str | None:
    """What follows a label in the rest of a line after a name (*rest*): the text after its colon or its dash, or
    None when the name begins a word ("Wonda", "Won't") or no colon or dash follows it."""
    if rest[:1].isalpha() or (rest[:1] in "'’" and rest[1:2].isalpha()):
        return None
    aside = _ASIDE.match(rest)
    if aside:
        rest = rest[aside.end():]
    r = rest.lstrip(SPACES)
    if r[:1] and r[0] in ":：":  # (the name alone, "Yuzuha", is the answer, not a label)
        return r[1:]
    if r[:1] and r[0] in DASHES and r[1:2] and r[1] in SPACES:
        return r[1:]
    return None


def _named_label(line: str, spellings: Sequence[str]) -> tuple[str, str] | None:
    """(the label, the rest) where *line* begins with one of *spellings* (longest first, case as written) and a colon
    or a dash; None otherwise."""
    for name in spellings:
        if name and line.startswith(name):
            rest = _after_name(line[len(name):])
            if rest is not None:
                return name, rest
    return None


def _any_label(line: str) -> tuple[str, str] | None:
    """(the label, the rest) where *line* begins with a label the sheet does not give - the model's own spelling of a
    name it was not given: a capital letter first, `LABEL_WORDS` words and `LABEL_MOST` characters at most, no colon,
    quotation mark or bracket in it, then a colon and a space, a quotation mark, a dash or the line's end (never the
    colon of "10:30") -; None otherwise."""
    m = re.match(r"^([^:：\n]{1,%d}?)[ \t   ]*[:：]" % LABEL_MOST, line)
    if not m:
        return None
    head = m.group(1).strip(SPACES)
    words = head.split()
    after = line[m.end():m.end() + 1]
    if (not head or not head[0].isupper() or len(words) > LABEL_WORDS or len(head) > LABEL_MOST
            or any(ch in _NOT_IN_LABEL for word in words for ch in word)
            or (after and after not in SPACES and after not in QUOTES and after not in DASHES)):
        return None
    return head, line[m.end():]


def _closing_at(text: str, opening: str) -> int:
    """Where the mark that closes *opening* (at *text*'s start) stands in *text*, -1 when it stands nowhere: the first
    closing mark not taken by an opening one inside (for a mark that opens and closes alike, the next of it; an
    apostrophe between two letters closes nothing)."""
    closes = QUOTES[opening]
    depth = 1
    for i in range(1, len(text)):
        ch = text[i]
        if ch in "’'" and 0 < i < len(text) - 1 and text[i - 1].isalpha() and text[i + 1].isalpha():
            continue  # (an apostrophe: "don’t")
        if ch in closes:
            depth -= 1
            if depth == 0:
                return i
        elif ch == opening:
            depth += 1
    return -1


def unwrapped(text: str) -> str:
    """*text* without one pair of quotation marks of `QUOTES` it is wholly wrapped in - the opening mark first, the one
    that closes it last, or before up to three of `TRAIL` (``«…».``) -, the spaces inside them taken out with them;
    *text* as it is otherwise (marks inside it stay)."""
    t = text.strip(SPACES)
    if len(t) < 2 or t[0] not in QUOTES:
        return text
    at = _closing_at(t, t[0])
    if at < 0:
        return text
    tail = t[at + 1:].strip(SPACES)
    if tail and (len(tail) > 3 or any(ch not in TRAIL for ch in tail)):
        return text  # (more after the closing mark: a quotation inside the line)
    inner = t[1:at].strip(SPACES)
    if not inner:
        return text
    if tail == "." and inner[-1] in TRAIL:
        tail = ""  # («Подожди...». : the full stop after the mark goes with it)
    return inner + tail


def stripped(answer: str, spellings: Sequence[str]) -> str:
    """The answer to a line sent with its speaker's name (`labelled`) as the line keeps it, each of its lines (a joined
    run: one a bubble) on its own:

    1. a label at its start taken off: one of *spellings* (`names`: the name as the sheet and the glossary render it,
       the sheet's Japanese, longest first, case as written) followed by spaces or none and a colon (``:`` ``：``) or a
       dash and a space (``Name - …``, ``Name — …``), a short aside in brackets allowed between (``Aki (thinking):``);
       a name followed directly by a letter, or by an apostrophe and a letter ("Won't"), is no label. On the first
       line, also a label of the model's own spelling (`_any_label`: a capital first, at most three words and 30
       characters, then a colon), and on a later line the same label again; then a dialogue dash after the label;
    2. one pair of quotation marks the rest is wholly wrapped in taken off (`unwrapped`: " " “ ” « » „ “ „ ” ‹ › ‘ ’),
       on each line, or once across the lines when the first opens it and the last closes it; marks inside stay.

    A line that comes to nothing is left out. Spaces inside a line are kept as written."""
    lines = str(answer or "").split("\n")
    out: list[str] = []
    first_label = ""
    for k, line in enumerate(lines):
        s = line.strip(SPACES)
        found = _named_label(s, spellings)
        if found is None:
            own = _any_label(s)
            if own is not None and (k == 0 or (first_label and own[0] == first_label)):
                found = own
        if found is not None:
            if k == 0:
                first_label = found[0]
            s = found[1].lstrip(SPACES)
            if s[:1] and s[0] in DASHES and s[1:2] and s[1] in SPACES:
                s = s[1:].lstrip(SPACES)
        out.append(unwrapped(s).strip(SPACES))
    if len(out) > 1:
        whole = unwrapped("\n".join(out))
        if whole != "\n".join(out):
            out = whole.split("\n")
    return "\n".join(line.strip(SPACES) for line in out if line.strip(SPACES))


__all__ = ["COLON", "LABEL_MOST", "LABEL_WORDS", "QUOTES", "label", "labelled", "names", "stripped", "unwrapped"]
