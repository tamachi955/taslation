"""Translation with PLaMo 3 Translate 2B (Preferred Networks) through the translation engine TASlation starts
(`taslation.llama_server`): TASlation's default translator for every target language it writes
(`taslation.translate.models`).

PLaMo 3 Translate is a translation model, not an instruction model. It takes one text at a time in its own prompt
format, PFML3 (its README, "PFML3 Prompt Format"): a ``translation`` dataset tag, optional reference ``context``,
earlier source/translation pairs, a ``glossary`` for the text, then the text and the language to write, and it answers
with the bare translation. The model's own chat template (in the file pinned since 2026-11-14 it takes the target
language from a ``[plamo-translate]`` system message and builds the same prompt as `pfml_prompt`, checked for plain,
context, history and glossary inputs) is not used: the prompt is built here by hand, as PFN recommend for
applications, and sent to the server's raw completion (``POST /completion``, `llama_http.Client.complete`), which
renders no template. `pfml_prompt` begins with the beginning-of-sequence token, as the model's prompt does; the server
puts that token before every prompt itself, so it is taken off at the send (`llama_http.without_bos`) and the model
sees it once. The answer is stopped at the next ``<|plamo:tag|>`` or ``<|plamo:bos|>``. Every request carries the
model's sampling (`models.SAMPLING`: Ollama's defaults, which the requests had before).

What the pipeline hands a translator maps to it like this:

* the premises (the reader's series sheet as text: `Pipeline.premises`) -> ``context``, the same for every line of a
  request, so that the server reuses the cached beginning of the prompt; a speaker the reader gave a line is added to it
  for that line (a name as the reader gave it; the region editor's speakers for someone the line does not name as
  "a woman" or "a man", and a genderless being not at all: `speakers.for_model`) - but into a language of
  `SPEAKER_LINE_TARGETS` a named speaker goes into the line instead (below);
* the earlier bubbles (the ``context`` pairs, the book's own lines before these) and the lines of this request done so
  far -> the earlier pairs, the oldest left out first when the prompt would not fit (`PROMPT_SHARE`). The pipeline and
  the backlog give it pairs that only grow, cut back rarely (``grows_context``, `base.GrowingContext`, cut
  earlier when a request would not fit after them: `context_fits`), so that a request's first prompt extends the
  last prompt of the request before, which the server then does not compute again. A line done holds its pair as its
  request computed it (`_computed`, `base.SentPair`): a joined run one pair, a line per bubble, and the answer as the
  model wrote it; the request's ``computed`` list hands them to the caller's pairs (`base.grown_pairs`, which puts in
  the page's own line where the page sets it otherwise than by spaces and stray asterisks: a name respelt as the
  series sheet spells it). A run split into its lines left the next prompt otherwise than the server held it from
  there on (measured on 2026-11-20, docs/OFFLINE_VERIFICATION.md, "What a PLaMo request costs the server");
* the sheet's renderings that a line names (`terms._sheet_hits`: the reader's terms and names, the forms a speaker
  uses, a name with its honorific: what the review flags check a translation against), the parts of the sheet's
  names (`terms.name_words`), and the book's names held so far (`renderings.BookNames`: a name's first rendering, as
  the book showed it to be a name) -> its ``glossary``, with the Japanese as the line writes it;
* every line of the request -> one request of its own, in reading order; but a run of lines whose sentence goes on
  in the next bubble (the facts' ``continues``: the reader's mark, or the rule of `continuation`) -> one request, a
  line break between bubbles, its answer split back onto them (`continuation.split_back`), or, when it does not
  come back as one line per bubble, each line asked alone with the line after it as ``context``;
* the Japanese after a line (the request's own lines, then ``upcoming``) -> ``context`` for a line that goes on in
  the next bubble (`FOLLOW_OPEN`: the next one) and for a line asked alone, as a line asked again is
  (`FOLLOW_ALONE`: the next two), never past its page; not for the others, whose ``context`` stays the same from line
  to line;
* a region's hint for the model (the facts' ``note``) -> a paragraph of its own in the ``context`` of that line,
  after the speaker (`_hint`; that line's prompt then begins otherwise, and the server works it out anew);
  ``hint_support`` "sometimes", which the region editor says under the hint. Only the
  request of the line itself carries it: a run of bubbles joined into one request carries none (it would be the
  reference of the run's other bubbles as well), but when the joined answer does not split back and each bubble is
  asked by itself, that bubble's request does; and Ask again asks one bubble. No other line's prompt ever holds it:
  the earlier pairs are the Japanese and the translations, the Japanese after a line is the Japanese. The answer to
  a line with a hint is, like any answer, an earlier pair of the lines after it. A line without a hint goes as it
  went before, byte for byte. Measured on 2026-11-15 with invented lines, three seeds each
  (docs/OFFLINE_VERIFICATION.md, "A translator's hint and PLaMo"): the hint alone as a line of ``context``, the best
  of four ways tried, was followed in 38 of 78 answers (17 without it), mended 21 of the 61 the model got wrong and
  spoilt none; it did best for how a name or a term is read (which the series sheet settles every time, as
  ``glossary``) and now and then a pronoun or a number, never the register or the people addressed; and hints that
  should change nothing changed the words of 5 of 30 answers (a synonym, a full stop added): a hint can change the
  wording of its own line where it need not;
* the subject the reader chose for a line Japanese leaves it out of (the facts' ``subject``, `taslation.subjects`)
  -> its Japanese (私は, 私たちは, 君は, あなたは, 彼は, 彼女は, 彼らは) written before the line in that line's request
  alone (`subjects.written`, `_line`): before a joined run's first line, and a run whose later line has one is asked
  line by line, as a run whose speakers differ. The pair it leaves for the lines after it holds the line as read, and so
  do its glossary and the names learnt from it: in the measurement, the rewritten lines among the earlier pairs changed
  the wording of 71 other lines of 1,586. Measured on 2026-12-07 on the sample set (docs/OFFLINE_VERIFICATION.md, "The
  subject a line leaves out"): who speaks to whom in ``context``, in English or in Japanese, changed none of the lines
  whose person the model got wrong; the subject written into the line mended 5 of 5. A line without one goes as
  before, byte for byte;
* the speaker of a line, into French or Russian (`SPEAKER_LINE_TARGETS`), when the reader gave a name (not a woman, a
  man or a genderless being of the region editor) and the line is no sound effect -> the name before the line as a
  script writes it, the series sheet's spelling of the character and a full-width colon (``名前：…``; with a subject
  ``名前：君は…``; a joined run of one speaker: once, before its first line; `speaker_line`), in place of the speaker's
  line in ``context``; the glossary still looked up in the line as read (the name goes into it only where the line
  names it: put there for the label, it doubled the time per line, as it sits between the earlier pairs and the line);
  the answer's label and the one pair of quotation marks round it taken off (`speaker_line.stripped`), and the pair
  it leaves for the lines after it holds the line as read and that answer. Measured on 2026-12-12 on the sample set
  (docs/OFFLINE_VERIFICATION.md, "The speaker's name in the line"): the speaker's own gender went wrong in 5 to 8 of
  50 Russian lines instead of 17 and in 2 to 4 of 19 French ones instead of 6, from the name in the line asked, not
  from the earlier pairs; the meaning and the person addressed within the noise, English none the better; the
  speaker's line in ``context`` mends nothing there and costs about 1.5 s a line (the prompt computed anew from it);
* the region editor's Ask again -> the line asked alone after the earlier pairs the reading asked it after
  (`read_after`, `translate_again`: kept by `PageSession` for each line of a reading's request; the newest of a line
  on several pages, told apart by the line before it), so that the prompt is the reading's own prompt of the line,
  whose beginning the server holds; nothing of it is kept for the next request. Asked with only the page's earlier
  lines (what the pipeline gives where nothing is kept: `Pipeline.ask_again`), the measurement of 2026-12-12 had its
  meaning or person wrong more often than the reading's (French 17 of 76 against 14, English 14 against 9);
* a region's kind and its room -> nothing, but for a sound effect (the kind "sfx": `PROMPT_KINDS`) into a language of
  `SOUND_TARGETS` (every language PLaMo writes that has a table) whose word has a line in that language's table (into
  English: a word the model gets wrong): its rendering in that language's table
  (`soundwords.rendering`, ``taslation/soundword_tables``) -> that line's ``glossary``, after the sheet's (`_sound`; the
  prompt shares its beginning with the lines before it as without it). Measured on 2026-11-28
  (tools/sfx_eval.py, docs/OFFLINE_VERIFICATION.md, "Sound effects, the kind of a line and PLaMo"): a line of
  ``context`` saying the text is a manga's lettering, or what kind of line it is, changed no line of dialogue for the
  better but the case of one narration, made a thought and a narration worse, and the first took 0.34 and 0.07 chrF
  off the two halves of the benchmark's official arm; the kind "sfx" took the romanised answers of the list's 675
  sound words into English from 522 to 316 with no earlier pairs, but after ten earlier pairs, as the app asks, the
  two lines took them from 181 to 169 only, 30 answers better and 22 worse, and the words' meaning there mended about
  one in nine of those the model gets wrong (45 better, 11 worse of 395), while the rendering as glossary was taken in
  all 395; into French neither the meaning nor the English rendering helped, into Chinese the meaning mended 13 of
  the first 149 words and spoiled 3 (not taken on one language and part of the list). Earlier, as a line of
  ``context``, the kind "shout" gave 3 of 30 answers an exclamation mark (1 without it) and the room in characters
  brought none of 30 within it. Into the other 17 languages, measured on 2026-12-13 after ten made-up earlier pairs in
  the language (docs/OFFLINE_VERIFICATION.md, "The sound-word tables of the other languages"), the table's word was
  written in 3,657 of 3,662 answers given it and in 188 without it; of the 1,773 words into a language in Latin
  letters, 820 came back romanised without it.

Translating is all it does, as for the other translator: TASlation has no notes of the model's own, no review pass, no
shortening and no alternatives (removed 2026-11-06). A line whose reply copied the Japanese or came back empty is asked
for again by the pipeline (`base.ask_for_missing`); every request for a line this translator was asked for before goes
with another sampling seed (`_draw`), so that it is a new draw, not the same answer again.

Everything else is `ChatTranslator`'s: the loopback-only connection without proxies, the engine serving the model
on demand and stopped after it (`ensure_loaded`, `release`, `release_now`, `warm_up`, `gpu_share`, ``on_status``,
``keep_alive``), the server started again when a request finds it gone (``revive``), the fixed ``seed`` of the
evaluation tools, and the same `TranslationError` message codes; a model that is not installed is
``translator.model_missing`` when the target language chose it (``auto_model``). A request given ``cancel`` or
``on_slow`` is streamed, so that Stop ends it at once and a server that stopped answering is noticed. No text of a book
is ever put into an error.
"""

from __future__ import annotations

import contextlib
import random
import re
import threading
from collections import OrderedDict, deque
from typing import Any, Callable, Iterator, Sequence

from .. import analysis
from ..messages import Cancelled, Message
from ..ocr import place as ocr_place
from ..speakers import for_model
from ..subjects import of as subject_of
from ..subjects import written
from . import speaker_line
from .base import CONTEXT_GROWS_TO, HINT_SOMETIMES, SentPair, TranslationError
from .chat import KEEP_ALIVE, ChatTranslator, unloads_at_once
from .continuation import MAX_JOINED, joined, runs, split_back
from .llama_http import Answer, without_bos
from .models import PLAMO, plamo_code
from .renderings import learn, names_of

TAG, MSG, KEY, VAL = "<|plamo:tag|>", "<|plamo:msg|>", "<|plamo:key|>", "<|plamo:val|>"
INDEX, ITEM, BOS = "<|plamo:index|>", "<|plamo:item|>", "<|plamo:bos|>"
STOPS = [TAG, BOS]  # where an answer ends: the next element, or the next sequence
SOURCE_LANG = "ja"
NUM_CTX = 8192  # PLaMo's context (its launch's): a line's prompt is ~1,200 tokens with 40 earlier pairs (1.9 GB in all)
# the earlier pairs a request starts from, at most; the lines of the request done so far are added to them, never one
# taken off the front: the prompts of a request then share their beginning, which the server computes once (cutting the
# oldest pair at every line made each prompt new: prompt processing fell from 5,800 to 900 tokens a second). The
# pipeline and the backlog give it pairs that only grow from request to request and are cut back rarely
# (`base.GrowingContext`, ``grows_context``), never more than this
HISTORY_PAIRS = CONTEXT_GROWS_TO
# tokens (reckoned high, `tokens_about`) a request keeps for its own lines after the earlier pairs it is given: a page's
# lines (30 at most were asked at once by the whole-book run of earlier versions) with their answers and a line's room
# for its answer (`GrowingContext.take` cuts the pairs back when they would leave less: `context_fits`)
REQUEST_ROOM = 2400
# A line's prompt is kept within this share of the context, its answer's room taken off first; its length in tokens is
# reckoned high (`tokens_about`): a reserved token one, any other character outside ASCII one (Japanese, Chinese,
# Korean: fewer in fact), three ASCII characters one (English: four in fact). Counting characters instead took
# <|plamo:tag|> for 13 tokens and cut the earlier pairs of almost every line (and with them the shared beginning)
PROMPT_SHARE = 0.9
ASKED_KEPT = 4096  # how many lines `_draw` remembers having been asked for (then it starts again)
# the Japanese after a line given as its ``context`` (`_following`): the next line for a line that goes on in the
# next bubble and was not joined with it, the next two for a line asked for alone (asked again); none for the
# other lines, so that their ``context`` stays the same and the server reuses the prompt's beginning (a context that
# changed from line to line made the run 2.2 times as slow on OpenMantra). Tried there for the subjects and the
# addressees a line leaves out, and not kept: the page's lines as every line's context (+0.20 chrF, 95 % interval
# -0.37 to +0.81, the model's time per page 2.29 -> 4.54 s) and the next two lines as every line's (7 times as slow)
FOLLOW_OPEN = 1
FOLLOW_ALONE = 2
# The beginning the next page's first request will start with (the premises and the earlier pairs: `warm_prefix`) is
# computed while the reader reads when the server does not hold this many tokens of it (reckoned high), about half a
# second of the development machine's GPU; less is not worth a request
WARM_LEAST = 256
# ... in steps of this many tokens at most (reckoned high), each a request of its own that extends the one before: once
# a server has a prompt it computes it to its end, a request cancelled or dropped meanwhile too (measured 2026-11-20 on
# Ollama 0.40.16: a turn would have waited up to 4.9 s), so the reader's turn stops the warming between two steps and
# waits for none (a step takes 0.25 s or so there, while the page is found and read before its first request)
WARM_STEP = 128
WARM_STEP_MOST_S = 0.6  # a step that took longer (a slower machine): the warming stops after it
# ... and what the server may hold is reckoned from this many of the translator's last prompts (`_held_now`): the
# server keeps earlier prompts in RAM (``--cache-ram``, `llama_server.Launch`) and computes a request from the one it
# shares most with; a warming where it held the beginning in one of them made the turn after it slower. A server that
# keeps none (its settings unknown) is warmed less often than it could be, never more
HELD_KEPT = 16
WARM_TIMEOUT = 10.0  # seconds a warming step may take at most
# the time a request's prompt is expected to take (`_expected_s`, the first event's bound `chat.NO_ANSWER_TIMES` it):
# the tokens the server does not hold of it times the seconds a prompt token took, the slowest of the last RATES_KEPT
# requests that computed RATE_LEAST_TOKENS tokens or more
RATES_KEPT = 8
RATE_LEAST_TOKENS = 64
# the kinds of a line (its facts' ``kind``) its request is made otherwise for (`_sound`): a sound effect, whose
# rendering `soundwords.rendering` gives where the model gets the word wrong
PROMPT_KINDS = frozenset({"sfx"})
# the target languages a sound effect's rendering (`soundwords.rendering`: the table of the target language) goes to as
# its ``glossary`` entry, by PLaMo's code: every language with a table that PLaMo writes. English measured on
# 2026-11-28, the other 17 on 2026-12-13 (tools/sfx_eval.py renderings --conditions none,table: the table's word written
# in 3,657 of the 3,662 answers; docs/OFFLINE_VERIFICATION.md, "The sound-word tables of the other languages"). Brazilian
# Portuguese and Turkish have tables too but go to the chat translator, which has no place for a rendering
SOUND_TARGETS: tuple[str, ...] = ("en", "es", "fr", "de", "it", "ru", "pl", "nl", "id", "vi", "th", "zh-hans", "zh-hant",
                                  "ko", "ar", "he", "hi", "bn")
# the target languages, by PLaMo's code, a line whose region has a speaker the reader named goes into with that name
# before it (`speaker_line`: ``名前：…``, the answer's label taken off again), in place of the speaker's line in its
# ``context``: French and Russian, whose words follow the speaker's sex and where the name mended it (measured
# 2026-12-12, docs/OFFLINE_VERIFICATION.md, "The speaker's name in the line"); into English it mended nothing. A sound
# effect (`PROMPT_KINDS`) and a speaker without a name (a woman, a man, a genderless being) go as before
SPEAKER_LINE_TARGETS: tuple[str, ...] = ("fr", "ru")
# the lines whose earlier pairs a reading's requests keep (`PlamoTranslator.read_after`: what the region editor's Ask
# again asks a line after), at most, and the times one line is kept (the same line on several pages: the newest)
READ_KEPT = 4096
READ_SAME = 4
_RESERVED = re.compile(r"<\|plamo:[a-z_]+\|>")
_NOTE_LINE = re.compile(r"^- (.+?) = (.+?)(?: \(.*\))?$")


def tokens_about(prompt: str) -> int:
    """About how many tokens *prompt* is, reckoned high (see `PROMPT_SHARE`)."""
    rest = _RESERVED.sub("", prompt)
    wide = sum(1 for ch in rest if ord(ch) > 127)
    return len(_RESERVED.findall(prompt)) + wide + (len(rest) - wide + 2) // 3


def clean(text: Any) -> str:
    """*text* without PLaMo's reserved tokens (a text that held one would break the prompt), trimmed."""
    return _RESERVED.sub("", str(text or "")).strip()


def one_line(text: Any) -> str:
    """A line's Japanese as a request gives it to the model, as the line itself and as an earlier pair alike (so that
    the pair a line leaves in a request's history is the pair the next page's request starts from): its spaces and
    line breaks made one space when it has a line break, else as it is."""
    text = str(text)
    return " ".join(text.split()) if "\n" in text else text


def earlier_pairs(pairs: Sequence[tuple[str, str]]) -> list[tuple[str, str]]:
    """*pairs* as a request's earlier pairs: each line's Japanese made one line (`one_line`), but a pair a request
    computed (`base.SentPair`: a joined run, a line per bubble) as it is, so that the prompt holds what the server
    computed."""
    return [p if isinstance(p, SentPair) else (one_line(p[0]), p[1]) for p in pairs]


def request_lines(texts: Sequence[str], meta: Sequence[dict[str, Any] | None] | None) -> tuple[list[str], list[dict[str, Any]]]:
    """A page request's lines as `PlamoTranslator.translate_page` asks them (`one_line`) and a copy of each one's facts
    (*meta*, {} where there is none)."""
    lines = [one_line(t) for t in texts]
    return lines, [dict((meta[i] or {}) if meta and i < len(meta) else {}) for i in range(len(lines))]


class PageSession:
    """`PlamoTranslator.translate_page`'s state between the runs of one page's lines (`continuation.runs`): the earlier
    pairs the next run starts from (the request's *context*, cut to the translator's ``history_pairs``, then each run
    as it computed it: `PlamoTranslator._computed`), and the *computed* list it hands them to. `run` asks one run as
    the page's request asks it; the names it shows are learnt there, before the next run's glossary is made. `mark`
    says where it stands - its pairs, the translator's draws (`PlamoTranslator.draws`) and the book's names
    (`renderings.BookNames`) - and `rewind` puts it back there: runs asked too soon (`streaming`), as though they had
    never been asked. One thread runs it at a time."""

    def __init__(self, translator: "PlamoTranslator", context: Sequence[tuple[str, str]] = (), notes: str = "",
                 computed: list[tuple[str, str]] | None = None, whole: bool = False):
        self.translator = translator
        self.notes = notes
        # (*whole*: the pairs as given, not cut to ``history_pairs`` - the pairs a line was asked after, which grow past
        # it within a page: `PlamoTranslator.translate_again`)
        self.history = earlier_pairs(list(context) if whole else list(context)[-translator.history_pairs:])
        self.computed = computed
        # a reading's request - its pairs go on to the next request: *computed* given - keeps the earlier pairs each of
        # its lines was asked after (`PlamoTranslator.read_after`, the region editor's Ask again); a line asked again,
        # beside the page or from the editor, keeps nothing
        self.heard = computed is not None
        self.requests = 0  # (requests made so far: the tools' count)

    def run(self, lines: Sequence[str], facts: Sequence[dict[str, Any]], follow: Sequence[str],
            took: Callable[[int, str], None], cancel: threading.Event | None = None,
            on_slow: Callable[[float], None] | None = None) -> None:
        """One run of a page's lines (*lines*, `request_lines`' with their *facts*; one line, or the lines whose
        sentence goes on in the next bubble): asked joined when they share their speaker and no line but the first has
        a subject the reader chose (`subjects.of`), and each by itself when that answer does not split back onto them
        or they do not; a line's subject and its speaker's name are written into what is sent for it (`_line`), never
        into the pairs it leaves for the lines after it. A reading's request keeps the pairs each line was asked after
        (`heard`, `PlamoTranslator._heard`). *follow*: the Japanese after the run's last line as
        `PlamoTranslator._following` gives it on the page; the others' is the run's next line. *took*(index in the
        run, translation) for each line, "" for none, after the names it shows were learnt. `Cancelled` once *cancel*
        is set, before a request or during one."""
        t = self.translator
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        lines, facts = list(lines), list(facts)
        last = len(lines) - 1

        def took_one(i: int, got: str) -> None:
            if got:
                learn(self.notes, [(lines[i], got)])  # the book's names: what this line shows of them
            took(i, got)

        speaker = str(facts[0].get("speaker", "") or "")
        if (len(lines) > 1 and all(str(f.get("speaker", "") or "") == speaker for f in facts)
                and not any(subject_of(f) for f in facts[1:])):
            # (no hint: one bubble's hint would be the reference of the run's other bubbles too; the first bubble's
            # subject written before the run, as before its line alone; a later bubble's parts the run, as a speaker
            # does: its subject would stand in the middle of the sentence; the speaker's name, where it is written,
            # once before the run's first line)
            source = joined(lines)
            self.requests += 1
            before = tuple(self.history)
            kind = next((str(f.get("kind")) for f in facts if f.get("kind") in PROMPT_KINDS),
                        str(facts[0].get("kind", "") or ""))
            parts = split_back(t._line(source, self.notes, self.history, speaker, cancel, on_slow, list(follow),
                                       subject=subject_of(facts[0]), kind=kind), len(lines))
            if parts is not None:
                if self.heard:  # (a later bubble: after the run's lines before it as one pair, as it was asked)
                    for i in range(len(lines)):
                        t._heard(lines[i], before, SentPair(joined(lines[:i]), "\n".join(parts[:i])) if i else None)
                t._computed(self.history, source, self.computed)
                for i, part in enumerate(parts):
                    took_one(i, part)
                return
        for i in range(len(lines)):  # one bubble at a time: the run's joined answer could not be split back
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            following = list(follow) if i == last else t._following(lines, facts, lines, i)
            self.requests += 1
            if self.heard:
                t._heard(lines[i], tuple(self.history))
            got = t._line(lines[i], self.notes, self.history, str(facts[i].get("speaker", "") or ""), cancel, on_slow,
                          following, t._hint(facts[i]), t._sound(facts[i], lines[i]), subject=subject_of(facts[i]),
                          kind=str(facts[i].get("kind", "") or ""))
            if got:
                t._computed(self.history, lines[i], self.computed)
            took_one(i, got)

    def mark(self) -> tuple[Any, ...]:
        """Where the session stands now, for `rewind`."""
        names = names_of(self.notes)
        return (len(self.history), None if self.computed is None else len(self.computed), self.translator.draws(),
                names.state() if names is not None else None)

    def rewind(self, mark: tuple[Any, ...]) -> None:
        """The session as it stood at *mark* (`mark`): the pairs and the computed ones added since gone, the draws
        and the book's names as they were."""
        held, computed, draws, names = mark
        del self.history[held:]
        if self.computed is not None and computed is not None:
            del self.computed[computed:]
        self.translator.set_draws(draws)
        book = names_of(self.notes)
        if book is not None and names is not None:
            book.put_back(names)


def pfml_ends(target: str, context: str = "", history: Sequence[tuple[str, str]] = (),
              source_lang: str = SOURCE_LANG) -> list[str]:
    """The beginning every `pfml_prompt` with this *context* and *history* shares, as it stands at the end of the
    ``context`` element (the dataset tag alone without one) and then at the end of each earlier pair kept: each one
    the one before it and more, the last one the whole beginning, the line's glossary and the line itself after it
    (the same parts `pfml_prompt` puts first)."""
    parts = [BOS, TAG, "dataset", MSG, "translation"]
    if clean(context):
        parts += [TAG, "context", MSG, clean(context)]
    ends = ["".join(parts)]
    for src, dst in history:
        src, dst = clean(src), clean(dst)
        if src and dst:
            ends.append(ends[-1] + "".join([TAG, "input", KEY, "lang", VAL, source_lang, MSG, src,
                                            TAG, "output", KEY, "lang", VAL, target, MSG, dst]))
    return ends


def common_length(a: str, b: str) -> int:
    """How many characters *a* and *b* share from their start."""
    n = min(len(a), len(b))
    lo, step = 0, 1024
    while lo < n:  # (in blocks, then character by character)
        hi = min(n, lo + step)
        if a[lo:hi] == b[lo:hi]:
            lo = hi
            continue
        while lo < hi and a[lo] == b[lo]:
            lo += 1
        return lo
    return lo


def warm_steps(ends: Sequence[str], held: int, step: int = WARM_STEP) -> list[str]:
    """The prompts a warming sends, in order, so that the server holds the last of *ends* (`pfml_ends`) when it holds
    its first *held* characters now: each one ends where an element ends, extends the one before it, and adds about
    *step* tokens (reckoned high) at most - more only where a single element is longer (the premises, a long pair)."""
    out: list[str] = []
    at = held
    for i, end in enumerate(ends):
        if len(end) <= at:
            continue
        nxt = ends[i + 1] if i + 1 < len(ends) else None
        if nxt is not None and tokens_about(nxt[at:]) <= step:
            continue  # (the next end still fits in this step)
        out.append(end)
        at = len(end)
    return out


def pfml_prompt(source: str, target: str, context: str = "", history: Sequence[tuple[str, str]] = (),
                glossary: Sequence[tuple[str, str]] = (), source_lang: str = SOURCE_LANG) -> str:
    """The PFML3 prompt the model's chat template builds for these inputs, with the beginning-of-sequence token first
    (as the model's prompt has it; the server puts it in itself, so the request takes it off: `without_bos`): *source*
    to translate into the language *target* (PLaMo's code, "en"), the
    reference *context*, the earlier (source, translation) pairs *history* and the (source, rendering) pairs of the
    *glossary*. A pair with an empty side is left out. It begins with the last of `pfml_ends`."""
    parts = [BOS, TAG, "dataset", MSG, "translation"]
    if clean(context):
        parts += [TAG, "context", MSG, clean(context)]
    for src, dst in history:
        src, dst = clean(src), clean(dst)
        if src and dst:
            parts += [TAG, "input", KEY, "lang", VAL, source_lang, MSG, src,
                      TAG, "output", KEY, "lang", VAL, target, MSG, dst]
    pairs = [(clean(s), clean(d)) for s, d in glossary]
    pairs = [(s, d) for s, d in pairs if s and d]
    if pairs:
        parts += [TAG, "glossary"]
        for src, dst in pairs:
            parts += [INDEX, src, ITEM, dst]
    parts += [TAG, "input", KEY, "lang", VAL, source_lang, MSG, clean(source),
              TAG, "output", KEY, "lang", VAL, target, MSG]
    return "".join(parts)


def glossary_for(notes: str, source: str, speaker: str = "") -> list[tuple[str, str]]:
    """(the Japanese as *source* writes it, the rendering) for every entry of the premises' sheet (``notes.sheet``,
    `annotations.Premises`) that *source* names, as the term check finds them (`terms._sheet_hits`: terms, the forms
    *speaker* uses - none for a speaker the line does not name, `speakers.named` -, names, a name with its honorific),
    and the parts of its names it knows (`terms.name_words`, as
    the chat translator's cut entries have them: 樫戸 alone where the sheet has 樫戸 as a part of a full name); without
    a sheet, the "- Japanese = rendering" lines of *notes* whose Japanese stands in *source*. Then the book's names
    held so far (`renderings.BookNames`, when *notes* carry them) that none of these covers. The longer Japanese
    first (樫戸さん before 樫戸), no pair twice."""
    from ..terms import FOLD_MIN_CHARS, _sheet_hits, find_term, name_words, occurs  # terms imports this package
    from .renderings import names_of

    out: list[tuple[str, str]] = []
    sheet = getattr(notes, "sheet", None)
    if sheet is not None and not sheet.is_empty:
        hits = _sheet_hits(sheet, source, speaker)
        for h in hits:
            src = source[h.at:h.end] or h.ja
            if src and h.rendering.strip():
                out.append((src, h.rendering.strip()))
        spans = [(h.at, h.end) for h in hits]
        for ja, word in name_words(sheet)[0].items():
            at = find_term(ja, source) if len(ja) >= FOLD_MIN_CHARS else -1
            if at >= 0 and word.strip() and not any(a <= at and at + len(ja) <= b for a, b in spans):
                spans.append((at, at + len(ja)))
                out.append((source[at:at + len(ja)], word.strip()))
    else:
        for line in str(notes or "").splitlines():
            m = _NOTE_LINE.match(line.strip())
            if m and occurs(m.group(1), source):
                out.append((m.group(1), m.group(2)))
    names = names_of(notes)
    if names is not None:
        out += names.glossary(source, [src for src, _dst in out])
    seen: set[tuple[str, str]] = set()
    return [p for p in sorted(out, key=lambda p: -len(p[0])) if not (p in seen or seen.add(p))]


class PlamoTranslator(ChatTranslator):
    """PLaMo 3 Translate through raw PFML3 prompts (see the module's docstring). Takes what `ChatTranslator` takes,
    with its own context size (`NUM_CTX`); *history_pairs*: the earlier pairs a line carries at most."""

    name = "plamo"
    hint_support = HINT_SOMETIMES  # a region's hint is in its line's context, followed about half the time (above)
    uses_room = False  # a line goes with its context alone: nothing of a bubble's room (`translate_page`)
    # the earlier pairs it is given only grow and are cut back rarely (`base.GrowingContext`): the server reuses a
    # prompt's beginning only for a prompt that extends the one before it
    grows_context = True

    def __init__(self, url: str | None = None, model: str = PLAMO.id, timeout: float = 900.0,
                 temperature: float = 0.2, num_ctx: int = NUM_CTX, target_language: str = "English",
                 slow_after: float = 20.0, keep_alive: Any = KEEP_ALIVE, seed: int | None = None,
                 history_pairs: int = HISTORY_PAIRS, engine: Any = None, launch: Any = None,
                 sampling: dict[str, Any] | None = None):
        super().__init__(url, model, timeout, temperature, num_ctx or NUM_CTX, target_language, slow_after, keep_alive,
                         seed, engine=engine, launch=launch, sampling=sampling)
        self.history_pairs = history_pairs
        self._asked: dict[str, int] = {}  # line -> how often it was asked for (`_draw`)
        self._asked_lock = threading.Lock()
        self._wrote = threading.local()  # (the last answer of this thread's request, as the model wrote it: `_written`)
        # the evaluation tools' record of every request (its statistics, in Ollama's keys and units): None in the
        # app, a list to fill there
        self.stats_log: list[dict[str, Any]] | None = None
        # what the server may hold of this translator's requests, as far as it can tell (`_held_now`): the prompts of
        # the last HELD_KEPT of them that did not extend the one before, each with the answer the server wrote (a
        # request cancelled: its prompt, which the server computes to its end); none after a load or a request that
        # failed. What a warming looks at (`warm_prefix`), in memory only, never written
        self._holds: list[tuple[str, str]] = []  # (prompt, prompt and answer), the newest last
        self._holds_lock = threading.Lock()
        self._warm_halt: threading.Event | None = None  # what ends the warming under way: any request sets it
        self.warm_log: list[dict[str, Any]] | None = None  # (the tools' record of each warming step, as `stats_log`)
        self._stepping = threading.local()  # (``on``: this thread's requests are stepped first, `stepped`)
        self._rates: deque[float] = deque(maxlen=RATES_KEPT)  # seconds a prompt token took (`_expected_s`)
        # the earlier pairs each line a reading's request asked was asked after (`_heard`, `read_after`), by the line as
        # read, the newest `READ_SAME` of each, `READ_KEPT` lines at most: memory only, never written; what the region
        # editor's Ask again asks a line after. The pairs are the ones the requests hold anyway (shared, not copied)
        self._read: OrderedDict[str, list[tuple[tuple[str, str], ...]]] = OrderedDict()
        self._read_lock = threading.Lock()

    # --- the language ------------------------------------------------------------------------------------------
    @property
    def target_code(self) -> str:
        """PLaMo's code for the target language ("en", "zh-hans"). `TranslationError` (``plamo.cannot_write``) for a
        language it cannot write: Brazilian Portuguese and Turkish go to Qwen (`models.model_for_language`)."""
        code = plamo_code(self.target_language)
        if code is None:
            raise TranslationError(Message("plamo.cannot_write", language=str(self.target_language)))
        return code

    # --- requests ----------------------------------------------------------------------------------------------
    def _draw(self, source: str) -> int:
        """How many times *source* was asked for before (0 the first time), counted: the seed offset of this
        request, so that a line asked for again is drawn anew."""
        with self._asked_lock:
            if len(self._asked) >= ASKED_KEPT:
                self._asked.clear()
            n = self._asked.get(source, 0)
            self._asked[source] = n + 1
            return n

    def draws(self) -> dict[str, int]:
        """A copy of what `_draw` counts (each line's requests so far): a page job whose frame may yet change holds it
        (`pipeline.Provisional`), and puts it back when the frame does (`set_draws`)."""
        with self._asked_lock:
            return dict(self._asked)

    def set_draws(self, draws: dict[str, int]) -> None:
        """What `_draw` counts, as `draws` gave it."""
        with self._asked_lock:
            self._asked = dict(draws)

    def _seed(self, offset: int = 0) -> int | None:
        """The sampling seed of a request: the fixed ``seed`` plus *offset* (the tools), else none for the first draw
        of a line and a random one for a line asked for again (another draw than the one before, whatever the server's
        default)."""
        if self.seed is not None:
            return int(self.seed) + int(offset)
        if offset:
            return random.randrange(1, 2**31)
        return None

    def _generate(self, prompt: str, max_tokens: int, offset: int = 0, cancel: threading.Event | None = None,
                  on_slow: Callable[[float], None] | None = None, beginning: Sequence[str] = ()) -> str:
        """The model's answer to the raw *prompt*, at most *max_tokens* tokens, reserved tokens taken out (``POST
        /completion``, the prompt's beginning-of-sequence token left to the server: `without_bos`). Streamed when
        there is a *cancel* or an *on_slow* to serve (as `ChatTranslator._chat` does). *beginning* (a request asked
        `stepped`: `pfml_ends` of its prompt): computed in steps first where the server does not hold it (`_step_to`),
        `Cancelled` when *cancel* was set meanwhile."""
        halt = self._warm_halt
        if halt is not None:
            halt.set()  # (a request: a warming under way sends no more steps, `warm_prefix`)
        if beginning:
            self._step_to(beginning, cancel)
            if cancel is not None and cancel.is_set():
                raise Cancelled()  # (a turn between two steps: the request is given up before it is sent)
        seed = self._seed(offset)
        sent = [False]  # (whether the prompt went out after the last start: what the server may hold of it)

        def load() -> None:
            sent[0] = False
            self.ensure_loaded(cancel, on_slow)

        def send() -> Answer:
            sent[0] = True
            streamed = cancel is not None or on_slow is not None
            # (counted as the model computes, to its end: `place.plain_beside_requests`)
            with ocr_place.translating(), self._busy():
                return self.client.complete(
                    without_bos(prompt, BOS), max_tokens=int(max_tokens), temperature=self.temperature, seed=seed,
                    stop=STOPS, sampling=self.sampling, cancel=cancel, on_slow=on_slow,
                    first=self._no_answer_after(self._expected_s(prompt)) if streamed else None,
                    between=self._silent_after() if streamed else None)

        try:
            # (the model made sure of first; no answer: asked again as the module `chat` says)
            answer = self._answer(send, cancel, load=load)
        except TranslationError:
            self._held_now(None)
            self._unsure()  # (the next request looks at the server)
            raise
        except BaseException:
            if sent[0]:  # (cancelled: the server computes a prompt it has to its end, WARM_STEP)
                self._held_now(prompt, prompt)
            raise
        raw = answer.text
        self._held_now(prompt + raw, prompt)
        self._answered(self.model)
        self.last_stats = dict(answer.stats)
        self._learn_rate(answer)
        if self.stats_log is not None:
            self.stats_log.append(dict(self.last_stats))
        self._wrote.text = clean(raw)
        # each line's spaces made one; the line breaks kept (a joined request answers one line per bubble)
        return "\n".join(" ".join(line.split()) for line in clean(raw).splitlines() if line.strip())

    def _learn_rate(self, answer: Answer) -> None:
        """The seconds a prompt token took in a request (*answer*: the tokens the server computed, not the whole
        prompt, and its time for them), kept for `_expected_s` when it computed `RATE_LEAST_TOKENS` or more."""
        try:
            count = int(answer.computed or 0)
            ns = float(answer.stats.get("prompt_eval_duration") or 0)
        except (TypeError, ValueError):
            return
        if count >= RATE_LEAST_TOKENS and ns > 0:
            self._rates.append(ns / 1e9 / count)

    def _expected_s(self, prompt: str) -> float | None:
        """The seconds the server is expected to take for *prompt* before its first byte: the tokens it does not hold
        of it (`held_of`, `tokens_about`) times the slowest rate of the last requests (`_learn_rate`); None before one
        was measured."""
        rates = list(self._rates)
        if not rates:
            return None
        return tokens_about(prompt[self.held_of(prompt):]) * max(rates)

    def _lost(self) -> None:
        """(`ChatTranslator._lost`) And nothing is taken to be held by the server any more (`_holds`)."""
        super()._lost()
        self._held_now(None)

    def _started(self) -> None:
        """(`ChatTranslator._started`) A server started anew holds no prompt of this translator's."""
        self._held_now(None)

    def _written(self) -> str:
        """The answer of this thread's last request as the model wrote it (reserved tokens out, trimmed): what the
        server holds after the prompt, so what an earlier pair of the next prompt holds for that line - but for a line
        sent with its speaker's name (`_kept`)."""
        return str(getattr(self._wrote, "text", "") or "")

    def _kept(self) -> str:
        """The answer of this thread's last request as the earlier pair it leaves holds it (`_computed`): as the model
        wrote it (`_written`), but for a line sent with its speaker's name (`SPEAKER_LINE_TARGETS`) without the label
        and the quotation marks round it (`speaker_line.stripped`), so that the pairs the lines after it get are what
        they would be without the name; the next prompt then parts from what the server holds at that pair."""
        kept = getattr(self._wrote, "kept", None)
        return kept if isinstance(kept, str) else self._written()

    @staticmethod
    def _hint(facts: dict[str, Any]) -> str:
        """The reader's hint for the model on a line (its facts' ``note``) as it goes into that line's ``context``:
        the hint alone, on one line ("" for none)."""
        return " ".join(str(facts.get("note", "") or "").split())

    def _sound(self, facts: dict[str, Any], source: str) -> list[tuple[str, str]]:
        """The ``glossary`` entry of a sound effect (the facts' ``kind`` "sfx") the model gets wrong: (*source*, its
        rendering in the target language's table: `soundwords.rendering`) into a language of `SOUND_TARGETS`; nothing
        for any other line, word or language."""
        from .. import soundwords

        if facts.get("kind") not in PROMPT_KINDS or self.target_code not in SOUND_TARGETS:
            return []
        found = soundwords.rendering(source, self.target_code)
        return [(source, found[0])] if found is not None else []

    def _context(self, notes: str, speaker: str = "", following: Sequence[str] = (), hint: str = "") -> str:
        """The reference text of a line: the premises; for a line the reader gave a speaker, who says it (a name as
        the reader gave it, byte for byte as ever; "a woman" or "a man" for the region editor's keys, and no line for
        a genderless being: `speakers.for_model`) - not for a line sent with its speaker's name in it (`_line`,
        `SPEAKER_LINE_TARGETS`), whose *speaker* the caller leaves out; the reader's hint for the model on the line
        (*hint*: `_hint`, for the request of that line alone); and the Japanese that follows it (*following*), as the
        surrounding text the format's ``context`` is for. The speaker's line stands before the earlier pairs, so that a
        line with one has its whole prompt computed anew (about 1.5 s; measured to mend nothing in French, Spanish,
        Russian and German)."""
        parts = [str(notes or "").strip()]
        said = for_model(speaker) if speaker else ""
        if said:
            parts.append(f"Speaker of the line: {said}")
        if hint:
            parts.append(hint)
        after = "\n".join(" ".join(str(t).split()) for t in following if str(t).strip())
        if after:
            parts.append(after)
        return "\n\n".join(p for p in parts if p)

    def context_fits(self, pairs: Sequence[tuple[str, str]], notes: str = "") -> bool:
        """Whether a request may start from the earlier *pairs* with the premises *notes*: the prompt up to them, reckoned
        high (`tokens_about`), leaves `REQUEST_ROOM` tokens of the share of the context a prompt keeps within
        (`PROMPT_SHARE`). What `base.GrowingContext.take` asks before it gives the pairs to a request."""
        try:
            target = self.target_code
        except TranslationError:
            target = "en"
        head = pfml_prompt("", target, self._context(notes), earlier_pairs(pairs))
        return tokens_about(head) + REQUEST_ROOM <= int(self.num_ctx * PROMPT_SHARE)

    def _fit(self, source: str, target: str, context: str, history: list[tuple[str, str]],
             glossary: list[tuple[str, str]], max_tokens: int) -> str:
        """The prompt for *source*, kept within the context (`PROMPT_SHARE`): the oldest earlier pairs left out first,
        then the end of the reference text."""
        limit = max(512, int(self.num_ctx * PROMPT_SHARE) - max_tokens)
        pairs = list(history)
        prompt = pfml_prompt(source, target, context, pairs, glossary)
        while tokens_about(prompt) > limit and pairs:
            pairs = pairs[max(1, len(pairs) // 8):]
            prompt = pfml_prompt(source, target, context, pairs, glossary)
        if tokens_about(prompt) > limit:
            keep = max(0, len(context) - (tokens_about(prompt) - limit))
            prompt = pfml_prompt(source, target, context[:keep], pairs, glossary)
        return prompt

    def _speaker_name(self, notes: Any, speaker: str, kind: str = "") -> str:
        """The name a line of *speaker* is sent with before it (`speaker_line.label`: the series sheet's own spelling of
        a character it knows, else the speaker as given), into a language of `SPEAKER_LINE_TARGETS`; "" for any other
        language, no speaker, a speaker without a name (a woman, a man, a genderless being) and a sound effect (the kind
        of `PROMPT_KINDS`), which go as before."""
        if not speaker or kind in PROMPT_KINDS or self.target_code not in SPEAKER_LINE_TARGETS:
            return ""
        return clean(speaker_line.label(speaker, getattr(notes, "sheet", None)))

    def _spellings(self, notes: Any, speaker: str, name: str) -> list[str]:
        """What the label of an answer to a line sent with *name* may spell (`speaker_line.names`): the name, the
        *speaker* as given, the sheet's character and the renderings the line's glossary would give the name."""
        found = [dst for _src, dst in glossary_for(notes, name, speaker)]
        return speaker_line.names(name, speaker, getattr(notes, "sheet", None), found)

    def _line(self, source: str, notes: str, history: Sequence[tuple[str, str]], speaker: str = "",
              cancel: threading.Event | None = None,
              on_slow: Callable[[float], None] | None = None, following: Sequence[str] = (), hint: str = "",
              sound: Sequence[tuple[str, str]] = (), subject: str = "", kind: str = "") -> str:
        """One line translated (or a joined run of them, a line break between bubbles), after the earlier pairs
        *history*, with the premises *notes*, the reader's *hint* for this line and the Japanese *following* it as
        reference and the sheet's renderings it names as glossary, then a sound effect's rendering (*sound*:
        `_sound`) where the sheet gives the same Japanese none; another seed when it was asked for before (`_draw`).
        A single line comes back on one line. *subject*: the subject the reader chose for the line (a key of
        `subjects.KEYS`), its Japanese written before the line in the prompt alone (`subjects.written`: before a joined
        run's first line); the glossary is looked up in *source* as read, and the caller keeps *source* as read for the
        pair it leaves (`_computed`), so that no other line's prompt holds the line rewritten. Without one the prompt
        is what it ever was, byte for byte.

        Into a language of `SPEAKER_LINE_TARGETS`, a line whose *speaker* has a name (`_speaker_name`; not a sound
        effect, the facts' *kind*) is sent with the name before it, after the subject's place (``名前：君は…``,
        `speaker_line.labelled`; a joined run: once, before its first line), without the speaker's line in its
        ``context``; the glossary is still looked up in *source* as read, so that the name goes into it only where the
        line itself names it, as ever; and the answer comes back without its label (`speaker_line.stripped`), which
        the pair it leaves holds too (`_kept`). Every other request is what it was, byte for byte."""
        target = self.target_code
        name = self._speaker_name(notes, speaker, kind)
        sent = written(source, subject) if subject else source  # (what the model is asked to translate)
        if name:
            sent = speaker_line.labelled(sent, name)
        max_tokens = max(128, 4 * len(sent) + 64)
        glossary = glossary_for(notes, source, speaker)
        glossary += [pair for pair in sound if all(pair[0] != ja for ja, _r in glossary)]
        context = self._context(notes, "" if name else speaker, following, hint)
        prompt = self._fit(sent, target, context, list(history), glossary, max_tokens)
        stepped: dict[str, Any] = {}  # (`stepped`: its beginning as the prompt has it, `_fit` and all; else nothing,
        # so that a tool's or a test's `_generate` of its own, without *beginning*, serves as ever)
        if getattr(self._stepping, "on", False):
            stepped["beginning"] = [end for end in pfml_ends(target, context, history) if prompt.startswith(end)]
        self._wrote.text = None
        self._wrote.kept = None
        got = self._generate(prompt, max_tokens, self._draw(sent), cancel, on_slow, **stepped)
        wrote = getattr(self._wrote, "text", None)
        self._wrote.text = wrote if isinstance(wrote, str) else got  # (a stand-in for the model keeps none: its answer)
        if name:  # (the label and the quotation marks round the answer taken off: the line's and its pair's)
            spellings = self._spellings(notes, speaker, name)
            got = speaker_line.stripped(got, spellings)
            self._wrote.kept = speaker_line.stripped(self._wrote.text, spellings)
        analysis.request(lambda: {"translator": "plamo", "source": sent, "target": target, "speaker": speaker,
                                  "hint": hint, "following": list(following), "notes": notes,
                                  "history": [list(pair) for pair in history], "glossary": [list(g) for g in glossary],
                                  "prompt": prompt, "raw": self._wrote.text, "answer": got,
                                  "stats": dict(getattr(self, "last_stats", None) or {})})
        return got if "\n" in source else " ".join(got.split())

    def _computed(self, history: list[tuple[str, str]], source: str, computed: list[tuple[str, str]] | None) -> None:
        """The request this thread just made for *source* as an earlier pair of the next one, added to *history* (and
        to *computed*, a list when given): the Japanese as it was sent (a joined run as one pair, a line per bubble;
        a line the reader gave a subject or sent with its speaker's name as read, without them: `_line`, the next
        prompt then sharing the server's computation up to that line only) and the answer as the model wrote it
        (`_kept`: without the label of a line sent with its speaker's name), so that the next prompt holds what the
        server computed and extends this one. None for an answer with nothing in it."""
        answer = self._kept()
        if not answer:
            return
        pair = SentPair(source, answer)
        history.append(pair)
        if computed is not None:
            computed.append(pair)

    # --- computed while the reader reads ----------------------------------------------------------------------
    def _held_now(self, state: str | None, prompt: str | None = None) -> None:
        """What the server may hold after a request of this translator (`_holds`): *state* (the request's *prompt*, or
        all of *state* when not given, and what the server wrote after it) beside what it held before - in place of
        the last one when *prompt* extends it (the server's prompt grew) -, HELD_KEPT at most, the oldest going first
        (as the server keeps a few earlier prompts in RAM and computes a request from the one it shares most with);
        None: nothing (a start, a request that failed)."""
        with self._holds_lock:
            if state is None:
                self._holds = []
                return
            prompt = state if prompt is None else prompt
            held = self._holds
            if held and prompt.startswith(held[-1][0]):
                held.pop()
            held.append((prompt, state))
            del held[:-HELD_KEPT]

    def held_of(self, prompt: str) -> int:
        """How much of the start of *prompt* (characters) the server holds, as far as `_holds` tells: the most any of
        what it may hold shares with it."""
        with self._holds_lock:
            held = list(self._holds)
        return max((common_length(prompt, state) for _p, state in held), default=0)

    def warm_prefix(self, notes: str, pairs: Sequence[tuple[str, str]],
                    stop: threading.Event | None = None) -> dict[str, Any]:
        """(while the reader reads: no page job - or, a cut of the pairs pending, the work behind the reader, and a page
        job while its page is read, `Pipeline.warm_cut`, `Pipeline.warm_for_page`) The beginning the next page's first
        request will start with - the premises *notes* and the earlier *pairs* that request will be given
        (`GrowingContext.peek`) - computed by the server now, when it does not hold `WARM_LEAST` tokens of it or more in
        any of what it may hold (`held_of`: after the pairs were cut back, or a load): that request then extends it, as
        it extends the last request when nothing came between. A warming where the server holds it would only take its
        place, and one stopped after a step would leave the server a short beginning that the next request extends
        rather than the longer one it held (measured: a turn's first request computed in full, 1.2 to 3.3 s). Its
        prompt and its answer are what they are without it: the warming sends
        what any request sends, asks for one token and keeps nothing of it, and draws nothing (`_draw`). In steps
        (`warm_steps`): *stop* set ends it before the next step, and the step under way, which the server computes to
        its end whatever is done, is never waited for by anything but the warming. Only for a model the engine serves
        on the GPU (nothing is started for it, and none is warmed on the processor) and a ``keep_alive`` that keeps it
        after a request. What it did, for the tools: why it did nothing (``why``), or its steps; never raises."""
        facts: dict[str, Any] = {"why": "", "steps": 0, "tokens": 0, "left": 0, "ms": 0.0}
        stop = stop if stop is not None else threading.Event()
        self._warm_halt = stop  # (a request of this translator's sets it: `_generate`)
        try:
            if unloads_at_once(self.keep_alive):
                facts["why"] = "keep_alive"
                return facts
            target = self.target_code
            ends = pfml_ends(target, self._context(notes), earlier_pairs(list(pairs)[-self.history_pairs:]))
            self._warm_through(ends, stop, facts)
        except Exception as e:  # noqa: BLE001 - a warming that fails costs the next request its prompt, no more
            self._held_now(None)
            facts["why"] = f"failed: {type(e).__name__}"
        return facts

    def _warm_through(self, ends: Sequence[str], stop: Any, facts: dict[str, Any]) -> None:
        """The steps of a warming (`warm_prefix`, `_step_to`) up to the last of *ends* (`pfml_ends`: where the
        prompt's elements end), *facts* filled in: nothing when the server holds all but `WARM_LEAST` tokens of it
        (``why`` "held", ``left`` what it does not hold), while the model loads, after a request that went without an
        answer, or for a model the engine does not serve wholly on the GPU (nothing is started for it); else in steps
        (`warm_steps`), *stop* looked at before each ("stopped"), ended after a step slower than `WARM_STEP_MOST_S`
        ("slow"). A step's failure is raised."""
        held = self.held_of(ends[-1])
        facts["left"] = tokens_about(ends[-1][held:])
        if facts["left"] < WARM_LEAST:
            facts["why"] = "held"
            return
        if self._loading.locked():
            facts["why"] = "loading"
            return
        if self.silent:  # (a request was ended for want of an answer, and none came since: nothing is sent)
            facts["why"] = "not answering"
            return
        share = self.gpu_share()  # (the engine's: nothing is started for a warming)
        if share is None or share < 1.0:
            facts["why"] = "not loaded" if share is None else "not on the GPU"
            return
        for prompt in warm_steps(ends, held):
            if stop.is_set():
                facts["why"] = "stopped"
                break
            took = self._warm_step(prompt)
            facts["steps"] += 1
            facts["tokens"] += int(took.get("prompt_n") or 0)
            facts["ms"] += float(took.get("ms") or 0.0)
            if self.warm_log is not None:
                self.warm_log.append(dict(took))
            if float(took.get("ms") or 0.0) > WARM_STEP_MOST_S * 1000.0:
                facts["why"] = "slow"
                break

    @contextlib.contextmanager
    def stepped(self) -> Iterator[None]:
        """(a step of the work behind the reader, `backlog.Backlog._translate_page`, with ``warm_cut`` "on") What this
        thread asks meanwhile has its beginning computed in steps first where the server does not hold it
        (`_step_to`), so that a turn waits for one step, never for one long prompt."""
        before = getattr(self._stepping, "on", False)
        self._stepping.on = True
        try:
            yield
        finally:
            self._stepping.on = before

    def _step_to(self, ends: Sequence[str], cancel: Any) -> dict[str, Any]:
        """(a request asked `stepped`, before it is sent) The beginning of its prompt up to its last earlier pair
        (the last of *ends*: the line's glossary and the line come after it) computed in the warming's steps
        (`_warm_through`) where the server does not hold `WARM_LEAST` tokens of it or more - after a cut of the earlier
        pairs, a context of another request's, a load -, *cancel* (the step's stop: a turn, any job) looked at before
        each step, so that a turn waits for the step under way alone; the request then computes its glossary and its
        line. Only for a model the engine serves wholly on the GPU, as a warming: on the processor nothing changes. The
        request's prompt, seed and sampling are what they are without it (a step sends a request's body and one token
        asked for); the answer may differ a little all the same, as the server computes the same beginning in other
        batches (docs/DEVELOPMENT.md). What it did, as `warm_prefix` says it; never raises."""
        facts: dict[str, Any] = {"why": "", "steps": 0, "tokens": 0, "left": 0, "ms": 0.0}
        if unloads_at_once(self.keep_alive):
            facts["why"] = "keep_alive"
            return facts
        try:
            self._warm_through(ends, cancel if cancel is not None else threading.Event(), facts)
        except Exception as e:  # noqa: BLE001 - the request computes what the steps did not
            self._held_now(None)
            facts["why"] = f"failed: {type(e).__name__}"
        return facts

    def _warm_step(self, prompt: str) -> dict[str, Any]:
        """One step of `warm_prefix`: *prompt* to the raw completion as a request sends it (`llama_http.Client.warm`:
        the same sampling, one token asked for - 0 still wrote text, measured on the engine 2026-12-02 -) and nothing
        kept but what the server holds now. On this thread's own connection, never sent again (a server gone is left to
        the next request, which starts it). The server's counts of it (the tokens it computed: `Answer.computed`) and
        its time."""
        import time

        t0 = time.monotonic()
        try:
            with ocr_place.translating(), self._busy():  # (as any request: `place.plain_beside_requests`)
                answer = self.client.warm(without_bos(prompt, BOS), temperature=self.temperature,
                                          seed=self._seed(0), stop=STOPS, sampling=self.sampling,
                                          timeout=WARM_TIMEOUT)
        except BaseException as e:
            self._held_now(None)
            self._unsure()
            if isinstance(e, TranslationError) and e.message.code == "ollama.timeout":
                # (no answer: a silence of the incident, said as any; the warming is not asked again, the next
                # request is - `chat.ChatTranslator._after_silence`)
                self._silence(time.monotonic() - t0, "warming step", "without an answer")
            raise
        self._held_now(prompt + answer.text, prompt)
        self._answered(self.model)
        return {"ms": (time.monotonic() - t0) * 1000.0, "prompt_n": answer.computed,
                "prompt_ms": float(answer.stats.get("prompt_eval_duration") or 0) / 1e6,
                "answer_n": answer.stats.get("eval_count")}

    # --- the translator's interface ----------------------------------------------------------------------------
    def translate_page(self, texts: Sequence[str], context: Sequence[tuple[str, str]] = (), notes: str = "",
                       upcoming: Sequence[str] = (), meta: Sequence[dict[str, Any]] | None = None,
                       on_item: Callable[[int, str], None] | None = None,
                       cancel: threading.Event | None = None,
                       on_slow: Callable[[float], None] | None = None,
                       computed: list[tuple[str, str]] | None = None) -> list[str]:
        """One translation per text, one request each, in order: each line after the earlier pairs (*context*, then
        the lines of this request already done, each as its request computed it: `_computed`). *on_item*(index,
        translation) gets each as soon as it is there. A run of lines that go on in the next bubble is one request
        (see the module's docstring); *upcoming* is context for a line asked alone (`_following`). *computed*, a list
        when given, gets the earlier pairs this request added, in order: what the caller's next request starts from
        after *context*, so that its first prompt extends this request's last one. Once *cancel* is set `Cancelled`
        is raised, between two lines or during one; *on_slow* as for `ChatTranslator.translate_page`.
        ``ollama.bad_answer`` when not one line got a translation."""
        if not texts:
            return []
        self.target_code  # noqa: B018 - a language PLaMo cannot write fails before any request
        session = self.page_session(context, notes, computed)
        lines, facts = request_lines(texts, meta)
        after = list(lines) + [str(t) for t in upcoming]  # what follows each line: the request's, then upcoming
        out: list[str] = [""] * len(lines)

        def took_in(run: list[int]) -> Callable[[int, str], None]:
            def took(i: int, got: str) -> None:
                out[run[i]] = got
                if got and on_item is not None:
                    on_item(run[i], got)
            return took

        for run in runs(facts, len(lines), MAX_JOINED):
            session.run([lines[k] for k in run], [facts[k] for k in run], self._following(lines, facts, after, run[-1]),
                        took_in(run), cancel, on_slow)
        if not any(out):
            raise TranslationError(Message("ollama.bad_answer", chars=0))
        return out

    def page_session(self, context: Sequence[tuple[str, str]] = (), notes: str = "",
                     computed: list[tuple[str, str]] | None = None) -> "PageSession":
        """What `translate_page` carries from one run of a page's lines to the next, as an object of its own
        (`PageSession`): the pipeline's line sender (`streaming`) asks a page's runs with it one by one as their lines
        are read, as `translate_page` would have asked them, and takes back runs it asked too soon (`PageSession.mark`,
        `PageSession.rewind`)."""
        return PageSession(self, context, notes, computed)

    def translate_aside(self, text: str, context: Sequence[tuple[str, str]] = (), notes: str = "",
                        cancel: threading.Event | None = None,
                        on_slow: Callable[[float], None] | None = None) -> str:
        """One request beside a page's own (`locate_large`: where a bubble's larger lettering is in its translation):
        *text* translated after the earlier pairs *context* with the premises *notes*, as a line of the page is
        (`_line`, without the Japanese after it), and nothing of it kept - no pair for the next request, no name
        learnt, no draw counted (a line asked for later is drawn as it would have been). Cancelled as a page is.
        *context* is taken whole, as the caller gives it (the pairs the next request starts from, never cut there):
        cut to the newest `HISTORY_PAIRS`, a request after a page that took the pairs past it began otherwise than
        the page's last prompt, and the server computed it all again (`_fit` still leaves the oldest out when they
        would not fit)."""
        target = self.target_code
        source = one_line(text)
        history = earlier_pairs(list(context))
        max_tokens = max(128, 4 * len(source) + 64)
        prompt = self._fit(source, target, self._context(notes), history, glossary_for(notes, source), max_tokens)
        return " ".join(self._generate(prompt, max_tokens, 0, cancel, on_slow).split())

    # --- a line asked again in the region editor ---------------------------------------------------------------
    def _heard(self, line: str, pairs: Sequence[tuple[str, str]], within: tuple[str, str] | None = None) -> None:
        """(a reading's request, `PageSession.run`) *line* (as read) is asked after the earlier *pairs* (the request's
        history as it stands: the pairs that only grow as the page's request was given them, then the page's lines
        before it as their requests computed them), and, for a later bubble of a joined run, the run's bubbles before
        it as one pair (*within*): kept for `read_after`, the newest `READ_SAME` times of the line, `READ_KEPT` lines
        at most (the line asked longest ago goes first)."""
        key = " ".join(str(line).split())
        held = tuple(pairs) + ((within,) if within is not None else ())
        with self._read_lock:
            times = self._read.setdefault(key, [])
            times.append(held)
            del times[:-READ_SAME]
            self._read.move_to_end(key)
            while len(self._read) > READ_KEPT:
                self._read.popitem(last=False)

    def read_after(self, line: str, before: str = "") -> list[tuple[str, str]] | None:
        """The earlier pairs the reading asked *line* (its Japanese as read) after, as its request had them (`_heard`):
        what the region editor's Ask again asks it after (`translate_again`), so that the line is asked as the reading
        asked it and the server takes the beginning of the prompt from what it holds of the reading. Of a line asked on
        several pages, the newest whose last pair ends with *before* (the Japanese of the line before it on its page,
        when known), else the newest. None for a line no reading of this translator asked (a line read in another
        session or by another translator, one the line memo answered, a line asked only beside a page)."""
        key = " ".join(str(line or "").split())
        with self._read_lock:
            times = list(self._read.get(key, ()))
        if not times:
            return None
        last = " ".join(str(before or "").split())
        if last:
            for pairs in reversed(times):
                if pairs and " ".join(str(pairs[-1][0]).split("\n")[-1].split()) == last:
                    return list(pairs)
        return list(times[-1])

    def forget_read(self) -> None:
        """What `read_after` keeps goes (another book, or its translations forgotten: `Pipeline.reset_context`)."""
        with self._read_lock:
            self._read.clear()

    def translate_again(self, text: str, context: Sequence[tuple[str, str]], notes: str = "",
                        meta: dict[str, Any] | None = None, cancel: threading.Event | None = None,
                        on_slow: Callable[[float], None] | None = None) -> str:
        """The region editor's Ask again of one line: *text* asked alone, as a page's line asked alone is (its facts
        *meta*: the speaker, the subject, the hint, the kind; nothing after it), after the earlier pairs *context*
        taken whole - the pairs the reading asked the line after (`read_after`), which pass ``history_pairs`` within a
        page; `_fit` still leaves the oldest out where the prompt would not fit -, with another seed where the line was
        asked before (`_draw`). Nothing of it is kept for the next request: no pair, no line for `read_after`; the
        book's names it shows are learnt, as a page's line's are. ``ollama.bad_answer`` without an answer."""
        self.target_code  # noqa: B018 - a language PLaMo cannot write fails before any request
        session = PageSession(self, context, notes, None, whole=True)
        lines, facts = request_lines([text], [meta] if meta else None)
        out = [""]

        def took(_i: int, got: str) -> None:
            out[0] = got

        session.run(lines, facts, self._following(lines, facts, lines, 0), took, cancel, on_slow)
        if not out[0]:
            raise TranslationError(Message("ollama.bad_answer", chars=0))
        return out[0]

    @staticmethod
    def _following(lines: Sequence[str], facts: Sequence[dict[str, Any]], after: Sequence[str], k: int) -> list[str]:
        """The Japanese given as the context of line *k* (or of the run that ends with it): the lines that follow it,
        `FOLLOW_OPEN` of them when it goes on in the next bubble, `FOLLOW_ALONE` when it is the request's only line
        (a line asked for again, with its neighbours), none otherwise; never past its page."""
        page = facts[k].get("page")
        n = FOLLOW_OPEN if facts[k].get("continues") else FOLLOW_ALONE if len(lines) == 1 else 0
        if n <= 0:
            return []
        out = []
        for j in range(k + 1, min(len(after), k + 1 + n)):
            if page is not None and j < len(facts) and facts[j].get("page") != page:
                break
            out.append(after[j])
        return out
