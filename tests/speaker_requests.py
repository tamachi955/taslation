"""The requests PLaMo is sent for a page of invented lines, with and without a speaker, into every target language
PLaMo writes: the tests hold the translator to them (tests/test_speaker_line.py). The fixture
tests/fixtures/plamo_requests_before_speaker_line.json holds them as the translator made them at b588f127, before a
speaker's name went into a line (`translate.speaker_line`); ``python tests/speaker_requests.py`` writes it again from
the code at hand, which is only right on that commit. Nothing here talks to a server: the model's call is a stand-in
that answers each line of what it is asked by the number of earlier pairs before it ("Answer 5.0", and "Answer 5.1"
for a joined run's second bubble), whatever the words, so that a line asked with a speaker's name before it gets the
answer it got without."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

from taslation.annotations import CharacterSheet, Glossary, Premises  # noqa: E402
from taslation.speakers import ANOTHER, MAN, WOMAN  # noqa: E402
from taslation.translate.base import SentPair  # noqa: E402
from taslation.translate.plamo import PlamoTranslator  # noqa: E402

FIXTURE = HERE / "fixtures" / "plamo_requests_before_speaker_line.json"
KEPT_WHOLE = ("French", "Russian")  # (the languages whose prompts the fixture keeps as text: the ones that change)

# the earlier pairs the page starts from: a line, and a joined run as its request computed it
HISTORY = [("前の行です。", "The line before."), SentPair("一行目で\n二行目だ。", "On the first line\nand the second.")]

# (the line as read, its facts): no speaker; the sheet's Japanese name; the sheet's rendering of a name; a name the
# sheet does not know; a woman, a man, a genderless being; a joined run of one speaker; a run of two speakers; a speaker
# with a subject; a speaker with a hint; a sound effect with a speaker; a line that names the other speaker
PAGE: list[tuple[str, dict[str, Any]]] = [
    ("灯台が見えるか？", {}),
    ("先輩、待ってください！", {"speaker": "ユズハ"}),
    ("もう遅いぞ。", {"speaker": "Toru"}),
    ("誰だ、お前は？", {"speaker": "カイ"}),
    ("ここは危ないわ。", {"speaker": WOMAN}),
    ("早く逃げろ！", {"speaker": MAN}),
    ("グルル……", {"speaker": ANOTHER}),
    ("私はずっと", {"speaker": "ユズハ", "continues": True}),
    ("ここで待っていた。", {"speaker": "ユズハ"}),
    ("あなたが", {"speaker": "ユズハ", "continues": True}),
    ("来るとは。", {"speaker": "トオル"}),
    ("行くよ。", {"speaker": "ユズハ", "subject": "you-familiar"}),
    ("それでいい。", {"speaker": "トオル", "note": "said with a smile"}),
    ("ドン", {"speaker": "ユズハ", "kind": "sfx"}),
    ("ユズハ、こっちだ！", {"speaker": "トオル"}),
]
# a line asked alone, with the Japanese after it as its reference (as a line asked again with its neighbours)
ALONE = ("また明日。", {"speaker": "ユズハ"}, ["うん。", "じゃあね。"])

# per request, in the order they are made: the lines it asks (indices into PAGE; "alone": ALONE), and the name written
# before its first line where the target language takes the speaker into the line (`speaker_line`): the sheet's
# spelling of a name it knows, else the name as given; none for a key, a sound effect, or no speaker
REQUESTS: list[tuple[Any, str]] = [
    ((0,), ""), ((1,), "ユズハ"), ((2,), "トオル"), ((3,), "カイ"), ((4,), ""), ((5,), ""), ((6,), ""),
    ((7, 8), "ユズハ"), ((9,), "ユズハ"), ((10,), "トオル"), ((11,), "ユズハ"), ((12,), "トオル"), ((13,), ""),
    ((14,), "トオル"), ("alone", "ユズハ"),
]


def sheet(language: str) -> Glossary:
    """The series sheet of the invented page: two characters (one with a form for someone she addresses) and a term."""
    g = Glossary(Path("speaker-requests.json"), "Lantern Point", language)
    g.set_character(CharacterSheet(name="ユズハ", rendering="Yuzuha", gender="female", addresses={"先輩": "Senpai"}))
    g.set_character(CharacterSheet(name="トオル", rendering="Toru", gender="male"))
    g.set("灯台", "lighthouse")
    return g


def stand_in() -> tuple[PlamoTranslator, list[dict[str, Any]]]:
    """A PLaMo translator whose model is a stand-in, and the list its requests go into: each one's prompt (the
    beginning-of-sequence token first, as built), its cap and its seed's offset."""
    tr = PlamoTranslator("http://127.0.0.1:9", seed=3)
    asked: list[dict[str, Any]] = []

    def generate(prompt: str, max_tokens: int, offset: int = 0, *_a: Any, **_k: Any) -> str:
        asked.append({"prompt": prompt, "max_tokens": int(max_tokens), "offset": int(offset)})
        source = prompt.rsplit("<|plamo:msg|>", 2)[-2].split("<|plamo:tag|>")[0]
        earlier = prompt.count("<|plamo:tag|>output") - 1
        return "\n".join(f"Answer {earlier}.{k}" for k in range(len(source.split("\n"))))

    tr._generate = generate  # type: ignore[method-assign]
    return tr, asked


def requests(language: str) -> dict[str, Any]:
    """What the translator sends and keeps for the invented page into *language*: its requests, the earlier pairs the
    page's request computed, and the translations."""
    tr, asked = stand_in()
    tr.target_language = language
    g = sheet(language)
    notes = Premises(g.format(), g)
    computed: list[tuple[str, str]] = []
    outs = tr.translate_page([t for t, _f in PAGE], list(HISTORY), notes, meta=[dict(f) for _t, f in PAGE],
                             computed=computed)
    alone = tr.translate_page([ALONE[0]], list(HISTORY), notes, list(ALONE[2]), meta=[dict(ALONE[1])])
    return {"asked": asked, "computed": [list(p) for p in computed], "outs": outs + alone}


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def languages() -> list[str]:
    """Every target language the window offers that PLaMo writes."""
    from taslation.translate.models import plamo_code
    from taslation.ui.constants import LANGUAGES

    return [lang for lang in LANGUAGES if plamo_code(lang) is not None]


def fixture() -> dict[str, Any]:
    """The fixture as the code at hand makes it: per language, each request's prompt (as text for `KEPT_WHOLE`, else
    its SHA-256), cap and offset, the pairs computed and the translations."""
    out: dict[str, Any] = {}
    for language in languages():
        got = requests(language)
        out[language] = {
            "asked": [{"prompt": a["prompt"] if language in KEPT_WHOLE else digest(a["prompt"]),
                       "max_tokens": a["max_tokens"], "offset": a["offset"]} for a in got["asked"]],
            "computed": got["computed"], "outs": got["outs"]}
    return out


if __name__ == "__main__":
    FIXTURE.write_bytes((json.dumps(fixture(), ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    print(f"wrote {FIXTURE}")
