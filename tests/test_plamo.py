"""The PLaMo 3 Translate translator (`taslation.translate.plamo`) against a fake llama-server that answers POST
/completion (tests/fake_llama_server.py), and the choice of the model by the target language
(`taslation.translate.models`): the raw PFML3 prompt (the beginning-of-sequence token first as built, left to the server
at the send; the target language's code, the earlier pairs, the series sheet as context and as glossary), one request
per line, the stops, the answer's cap, the temperature and the model's sampling in every request (no model, context or
keep-alive: the launch's), a line asked for again drawn with another seed, a model missing said as
``translator.model_missing``, Stop, the start of the engine on demand and its stop (tests/fake_engine.py); and
Brazilian Portuguese and Turkish going to Qwen."""
from __future__ import annotations

import threading
from pathlib import Path

import pytest
from fake_engine import FakeEngine, install_model, use_engine
from fake_llama_server import FakeLlamaServer

from taslation import health, llama_server, netguard
from taslation.annotations import Glossary, Premises
from taslation.config import Settings
from taslation.messages import Cancelled
from taslation.translate import ChatTranslator, TranslationError
from taslation.translate import models
from taslation.translate.llama_http import without_bos
from taslation.translate.models import (PLAMO, QWEN, choose, follow, make_translator, model_for_language, plamo_code,
                                        wanted_name)
from taslation.translate.plamo import BOS, NUM_CTX, STOPS, PlamoTranslator, glossary_for, pfml_prompt

SOURCE_TAIL = "<|plamo:tag|>output<|plamo:key|>lang<|plamo:val|>"
# what a request names no more: the model, its context, its layers and its keep-alive are the launch's (the server is
# one model in one process), and the raw mode is the path's
NOT_SENT = {"model", "raw", "keep_alive", "options", "num_ctx", "num_gpu", "num_predict"}


@pytest.fixture
def stub():
    """A fake llama-server answering "T:" and a raw prompt's last input (one character a token), the network guard on
    with its port alone: (the server, its address)."""
    with FakeLlamaServer() as server:
        netguard.install(allowed_ports={server.port}, audit_hook=False)
        try:
            yield server, server.url
        finally:
            netguard.uninstall()


def generates(server):
    """The completions the server was asked for (a request's or a warming step's), in order."""
    return [r for r in server.requests if r.get("prompt")]


def by_prompt(answer):
    """The fake's answer hook for a function of the raw prompt alone."""
    return lambda path, body: answer(str(body.get("prompt", "")))


def sent(prompt: str) -> str:
    """*prompt* as it goes to the server: the beginning-of-sequence token left to it."""
    return without_bos(prompt, BOS)


def sheet() -> Glossary:
    g = Glossary(Path("eval.json"), "series", "English")
    g.set("魔導書", "grimoire")
    return g


def on_processor(settings: Settings) -> Settings:
    """*settings* with the translation engine on the processor: no judgement of this computer's GPU for the launch."""
    settings.translator_device = "cpu"
    return settings


# ------------------------------------------------------------------ the prompt
def test_the_prompt_is_the_chat_templates_with_the_bos_first():
    p = pfml_prompt("こんにちは", "en", "ctx", [("前", "Before")], [("樫戸", "Kashidou")])
    assert p.startswith(BOS + "<|plamo:tag|>dataset<|plamo:msg|>translation<|plamo:tag|>context<|plamo:msg|>ctx")
    assert "<|plamo:val|>ja<|plamo:msg|>前<|plamo:tag|>output<|plamo:key|>lang<|plamo:val|>en<|plamo:msg|>Before" in p
    assert "<|plamo:tag|>glossary<|plamo:index|>樫戸<|plamo:item|>Kashidou" in p
    assert p.endswith("<|plamo:msg|>こんにちは" + SOURCE_TAIL + "en<|plamo:msg|>")
    assert "<|plamo:bos|>" not in pfml_prompt("a<|plamo:bos|>b", "en")[1:]  # reserved tokens never pass through
    assert sent(p) == p[len(BOS):] and sent(sent(p)) == sent(p)  # (the server puts the token in front itself)


def test_the_sheets_renderings_a_line_names_are_its_glossary():
    premises = Premises(sheet().format(), sheet())
    assert glossary_for(premises, "これは魔導書だ") == [("魔導書", "grimoire")]
    assert glossary_for(premises, "何もない") == []


@pytest.mark.parametrize("language, code", [("English", "en"), ("Chinese (Simplified)", "zh-hans"),
                                            ("Chinese (Traditional)", "zh-hant"), ("Korean", "ko"), ("Thai", "th"),
                                            ("Arabic", "ar"), ("Hebrew", "he"), ("Hindi", "hi"), ("Bengali", "bn")])
def test_every_language_plamo_writes_has_its_code(language, code):
    assert plamo_code(language) == code and model_for_language(language) is PLAMO


def test_every_window_language_has_a_model():
    from taslation.ui.constants import LANGUAGES

    for language in LANGUAGES:
        model = model_for_language(language)
        assert (model is QWEN) == (language in ("Portuguese (Brazil)", "Turkish")), language


@pytest.mark.parametrize("language", ["Portuguese (Brazil)", "Turkish", "pt-BR", "Klingon"])
def test_what_plamo_cannot_write_goes_to_qwen(language):
    assert model_for_language(language) is QWEN and plamo_code(language) is None


# ------------------------------------------------------------------ the requests
def test_one_raw_completion_per_line_with_stops_cap_temperature_and_sampling(stub):
    server, url = stub
    tr = PlamoTranslator(url, target_language="Chinese (Simplified)", seed=7)
    got = []
    out = tr.translate_page(["一", "二"], [("前", "Before")], Premises(sheet().format(), sheet()),
                            meta=[{"speaker": "Aki"}, {}], on_item=lambda i, t: got.append(i))
    assert out == ["T:一", "T:二"] and got == [0, 1]
    first, second = generates(server)
    for r in (first, second):
        assert not NOT_SENT & set(r) and r["cache_prompt"] is True and r["stream"] is False
        assert r["stop"] == list(STOPS) and r["n_predict"] == 128  # (4 a character and 64, 128 at least)
        assert r["temperature"] == 0.2 and r["seed"] == 7
        assert {k: r[k] for k in models.sampling_of(PLAMO)} == models.sampling_of(PLAMO)  # (Ollama's defaults)
        assert not r["prompt"].startswith(BOS) and r["prompt"].startswith("<|plamo:tag|>dataset")
        assert SOURCE_TAIL + "zh-hans<|plamo:msg|>" in r["prompt"]
        assert "grimoire" in r["prompt"]  # the series sheet as context
    assert "Speaker of the line: Aki" in first["prompt"] and "Speaker of the line" not in second["prompt"]
    assert "<|plamo:msg|>一<|plamo:tag|>output" in second["prompt"]  # the line before, as an earlier pair
    assert server.paths == ["/completion", "/completion"]  # (nothing else asked: no load, no look at the models)
    assert tr.num_ctx == NUM_CTX == PLAMO.ctx  # (the context is the launch's: `models.launch_for`)


def _last_input(prompt: str) -> str:
    return prompt.rsplit("<|plamo:msg|>", 2)[-2].split("<|plamo:tag|>")[0]


def _context_block(prompt: str) -> str:
    return prompt.split("<|plamo:tag|>context<|plamo:msg|>")[1].split("<|plamo:tag|>")[0]


def test_a_hint_goes_once_into_its_own_lines_context_and_nowhere_else(stub):
    """A region's hint for the model is a paragraph of its line's ``context``, after the speaker, the hint alone (the
    way measured best: docs/OFFLINE_VERIFICATION.md, "A translator's hint and PLaMo"): once, in that block, and in no
    other part of the prompt, which is otherwise the prompt without it; the next line's prompt holds the hinted line
    and its answer as an earlier pair, never the hint. A kind and a room change nothing."""
    from taslation.translate import DictTranslator
    from taslation.translate.base import hint_support

    server, url = stub
    premises = Premises(sheet().format(), sheet())
    hint = "said to her teacher"
    PlamoTranslator(url, seed=3).translate_page(["魔導書だ", "次だ"], [("前", "Before")], premises,
                                                meta=[{"speaker": "Aki", "kind": "shout", "room": 12}, {}])
    PlamoTranslator(url, seed=3).translate_page(["魔導書だ", "次だ"], [("前", "Before")], premises,
                                                meta=[{"speaker": "Aki", "note": "  said to her\nteacher ",
                                                       "kind": "shout", "room": 12}, {}])
    plain, plain_next, hinted, after = generates(server)
    p = hinted["prompt"]
    assert p.count(hint) == 1 and _context_block(p).endswith("Speaker of the line: Aki\n\n" + hint)
    assert p == plain["prompt"].replace("Speaker of the line: Aki", "Speaker of the line: Aki\n\n" + hint, 1)
    assert hint not in after["prompt"] and after["prompt"] == plain_next["prompt"]  # (the fake answers alike)
    assert "<|plamo:msg|>魔導書だ<|plamo:tag|>output" in after["prompt"]  # the hinted line: an earlier pair only
    assert hint_support(PlamoTranslator(url)) == "sometimes"  # what the region editor says under the hint
    assert hint_support(ChatTranslator()) == "follows" and hint_support(DictTranslator({})) == "follows"


def test_a_line_without_a_hint_goes_as_it_went_and_one_with_a_hint_as_measured(stub):
    """Without a hint (none, empty, blank) a line's prompt is the one it was before hints went to PLaMo, byte for
    byte, a kind and a room or not; a line with nothing but a hint goes as `tools/hint_eval.py` measured it (``bare``:
    the hint alone as the ``context``)."""
    server, url = stub
    premises = Premises(sheet().format(), sheet())
    for facts in ({"speaker": "Aki"}, {"speaker": "Aki", "note": ""}, {"speaker": "Aki", "note": "  "},
                  {"speaker": "Aki", "kind": "shout", "room": 12}):
        PlamoTranslator(url, seed=3).translate_page(["魔導書だ"], [("前", "Before")], premises, meta=[facts])
    before = pfml_prompt("魔導書だ", "en", premises.strip() + "\n\nSpeaker of the line: Aki", [("前", "Before")],
                         glossary_for(premises, "魔導書だ", "Aki"))
    assert [r["prompt"] for r in generates(server)] == [sent(before)] * 4
    hint = "光 is a girl's name, read Hikari."
    PlamoTranslator(url, seed=3).translate_page(["光、こっちに来て"], meta=[{"note": hint}])
    assert generates(server)[-1]["prompt"] == sent(pfml_prompt("光、こっちに来て", "en", hint))


def test_a_sound_effect_the_model_gets_wrong_has_its_rendering_as_glossary_and_nothing_else_changes(stub):
    """A line of the kind "sfx" (a sound word the reading found, or the reader's kind) whose word has a rendering
    (`soundwords.rendering`) goes into English with that rendering as its glossary entry, after the sheet's; its
    ``context`` and earlier pairs are what they are without it (docs/OFFLINE_VERIFICATION.md, "Sound effects, the kind
    of a line and PLaMo"). The same line of another kind, a word without a rendering, another target language and a
    sheet entry for the same Japanese go as before, byte for byte."""
    server, url = stub
    premises = Premises(sheet().format(), sheet())
    history = [("前", "Before")]
    PlamoTranslator(url, seed=3).translate_page(["ズガンッ", "ズガンッ", "ドーン"], history, premises,
                                                meta=[{"kind": "sfx"}, {"kind": "shout"}, {"kind": "sfx"}])
    sfx, shout, known = generates(server)
    plain = sent(pfml_prompt("ズガンッ", "en", premises.strip(), history, []))
    assert sfx["prompt"] == plain.replace(
        "<|plamo:tag|>input<|plamo:key|>lang<|plamo:val|>ja<|plamo:msg|>ズガンッ",
        "<|plamo:tag|>glossary<|plamo:index|>ズガンッ<|plamo:item|>Blam"
        "<|plamo:tag|>input<|plamo:key|>lang<|plamo:val|>ja<|plamo:msg|>ズガンッ")
    assert "glossary" not in shout["prompt"] and "glossary" not in known["prompt"]  # (ドーン: the model's Boom)
    server.requests.clear()
    g = sheet()
    g.set("ズガンッ", "Ka-blam")
    PlamoTranslator(url, seed=3).translate_page(["ズガンッ"], meta=[{"kind": "sfx"}], notes=Premises(g.format(), g))
    p = generates(server)[0]["prompt"]
    assert "Ka-blam" in p and "<|plamo:item|>Blam" not in p  # the sheet's rendering, not the program's


def test_every_english_sound_effect_is_asked_as_before_the_tables(stub):
    """Every sound word the English renderings held before they moved into soundword_tables/en.txt
    (tests/fixtures/soundword_renderings_en_before.txt) goes into English with that very rendering as its glossary
    entry: the request byte for byte the one made before."""
    server, url = stub
    tr = PlamoTranslator(url, seed=3)
    lines = (Path(__file__).parent / "fixtures" / "soundword_renderings_en_before.txt").read_text("utf-8").split("\n")
    for line in filter(None, lines):
        base, rest = line.split(" ", 1)
        english = rest.split("|", 1)[0].strip()
        assert tr._sound({"kind": "sfx"}, base + "ッ") == [(base + "ッ", english)], base
    for line in filter(None, lines[:40]):
        word = line.split(" ", 1)[0] + "ッ"
        server.requests.clear()
        tr.translate_page([word], meta=[{"kind": "sfx"}])
        english = line.split(" ", 1)[1].split("|", 1)[0].strip()
        assert generates(server)[0]["prompt"] == sent(pfml_prompt(word, "en", "", (), [(word, english)])), word


def test_every_language_plamo_writes_gets_its_own_tables_rendering_and_nothing_else_changes(stub):
    """Every target language PLaMo writes has a table (soundword_tables/<code>.txt) and is in `plamo.SOUND_TARGETS`
    (measured on 2026-12-13: docs/OFFLINE_VERIFICATION.md, "The sound-word tables of the other languages"): a sound
    effect whose word has a line there goes with that language's own rendering - never the English one - as its
    glossary entry; the same line of another kind, and a sound effect whose word the table has no line for, go as
    before, byte for byte. Brazilian Portuguese and Turkish, which have tables, are not PLaMo's."""
    from taslation import soundwords
    from taslation.translate import plamo
    from taslation.translate.models import plamo_code

    server, url = stub
    server.answer = by_prompt(lambda prompt: "OK")
    written = {code for code in soundwords.table_codes() if plamo_code(code)}
    assert set(plamo.SOUND_TARGETS) == written and len(written) == 18 and not {"pt-br", "tr"} & written
    for code in sorted(written):
        table = soundwords.table(code)
        base = next(iter(table))
        word = base + "ッ"
        rendering = soundwords.rendering(word, code)[0]
        assert rendering == table[base][0]
        missing = next(b for b in soundwords.BASES.split() if soundwords.rendering(b + "ッ", code) is None)
        server.requests.clear()
        PlamoTranslator(url, target_language=code, seed=3).translate_page(
            [word, word, missing + "ッ"], meta=[{"kind": "sfx"}, {"kind": "shout"}, {"kind": "sfx"}])
        sfx, shout, none = generates(server)
        assert sfx["prompt"] == sent(pfml_prompt(word, code, "", (), [(word, rendering)])), code
        earlier = [(word, "OK"), (word, "OK")]  # (the stub's answers, as the pairs the next lines get)
        assert shout["prompt"] == sent(pfml_prompt(word, code, "", earlier[:1], [])), code
        assert none["prompt"] == sent(pfml_prompt(missing + "ッ", code, "", earlier, [])), code


def test_a_joined_run_carries_no_hint_and_a_bubble_asked_by_itself_carries_its_own(stub):
    """Bubbles whose sentence goes on are one request: one bubble's hint would be the reference of the others too, so
    that request has none. When its answer does not split back, each bubble is asked by itself, and only the hinted
    bubble's request carries the hint (before the Japanese that follows it)."""
    server, url = stub
    hint = "あいつ is a girl."
    lines, meta = ["お前もしかして", "女か?"], [{"continues": True, "note": hint}, {}]
    server.answer = by_prompt(lambda prompt: "Wait, are you...\na girl?" if "\n" in _last_input(prompt) else "EN")
    assert PlamoTranslator(url, seed=1).translate_page(lines, meta=meta) == ["Wait, are you...", "a girl?"]
    (joined_request,) = generates(server)
    assert _last_input(joined_request["prompt"]) == "お前もしかして\n女か?" and hint not in joined_request["prompt"]
    server.requests.clear()
    server.answer = by_prompt(lambda prompt: "Wait, are you a girl?" if "\n" in _last_input(prompt) else "EN")
    assert PlamoTranslator(url, seed=1).translate_page(lines, meta=meta) == ["EN", "EN"]
    joined_request, first, second = generates(server)
    assert hint not in joined_request["prompt"] and hint not in second["prompt"]
    assert _last_input(first["prompt"]) == "お前もしかして" and _context_block(first["prompt"]) == hint + "\n\n女か?"
    assert first["prompt"].count(hint) == 1


def test_a_line_asked_for_again_is_another_draw(stub):
    server, url = stub
    tr = PlamoTranslator(url, seed=1)
    tr.translate_page(["同じ"])
    tr.translate_page(["同じ"])
    assert [r["seed"] for r in generates(server)] == [1, 2]
    app = PlamoTranslator(url)  # the app sends no seed, but one for a line asked for again
    app.translate_page(["また"])
    app.translate_page(["また"])
    first, again = generates(server)[2:]
    assert "seed" not in first and isinstance(again["seed"], int)


def test_a_reply_with_nothing_is_a_bad_answer(stub):
    server, url = stub
    server.answer = by_prompt(lambda prompt: "<|plamo:tag|>")
    with pytest.raises(TranslationError) as e:
        PlamoTranslator(url).translate_page(["一"])
    assert e.value.message.code == "ollama.bad_answer"


def test_streamed_with_cancel_and_stop_ends_it(stub):
    server, url = stub
    tr = PlamoTranslator(url)
    cancel = threading.Event()
    assert tr.translate_page(["一"], cancel=cancel, on_slow=lambda s: None) == ["T:一"]
    assert generates(server)[-1]["stream"] is True
    cancel.set()
    with pytest.raises(Cancelled):
        tr.translate_page(["二"], cancel=cancel)
    server.endless, cancel = True, threading.Event()  # (an answer that never ends: Stop ends the request under way)
    threading.Timer(0.2, cancel.set).start()
    with pytest.raises(Cancelled):
        tr.translate_page(["三"], cancel=cancel)
    assert server.gone.wait(5.0)  # (its connection closed: the server ends the task)


def test_a_missing_model_is_the_languages_model_to_install(stub, settings, tmp_path):
    server, url = stub
    settings.models_dir = tmp_path / "models"  # (nothing installed)
    engine = FakeEngine(server, fail_with=llama_server.CODE_NO_MODEL)  # (the engine finds no file to start with)
    tr = make_translator(on_processor(settings), engine=engine)
    assert isinstance(tr, PlamoTranslator) and tr.auto_model is PLAMO
    with pytest.raises(TranslationError) as e:
        tr.translate_page(["一"])
    assert e.value.message.code == "translator.model_missing"
    assert dict(e.value.message.params) == {"model": PLAMO.id, "name": PLAMO.display_name, "language": "English"}
    assert server.requests == [] and engine.starts == 0
    named = make_translator(settings.with_overrides(translator_model=PLAMO.id), engine=engine)
    with pytest.raises(TranslationError) as e:  # a model named by hand: that one is missing
        named.translate_page(["一"])
    assert e.value.message.code == "ollama.model_missing" and dict(e.value.message.params) == {"model": PLAMO.id}


def test_a_language_plamo_cannot_write_is_refused_before_a_request(stub):
    server, url = stub
    with pytest.raises(TranslationError) as e:
        PlamoTranslator(url, target_language="Turkish").translate_page(["一"])
    assert e.value.message.code == "plamo.cannot_write" and not generates(server)


def test_the_engine_starts_on_demand_and_stops_at_the_release(stub, settings):
    server, url = stub
    engine = FakeEngine(server)
    tr = make_translator(on_processor(settings), engine=engine)
    statuses = []
    tr.on_status = lambda m: statuses.append(m.code)
    assert tr.translate_page(["一"]) == ["T:一"]
    assert engine.starts == 1 and engine.launches[0].ctx == NUM_CTX and engine.launches[0].model_id == PLAMO.id
    assert not engine.launches[0].chat  # (the raw completion: no chat template)
    assert statuses[:2] == ["ollama.loading", "ollama.loaded"] and tr.base == server.url
    tr.translate_page(["二"])
    assert engine.starts == 1  # (served: nothing started again)
    tr.release()
    assert engine.stops == 1 and engine.url is None and not tr.has_loaded()
    tr.release()  # (nothing served for it any more: nothing stopped)
    assert engine.stops == 1


# ------------------------------------------------------------------ the choice
def test_the_setting_auto_follows_the_language():
    assert Settings().translator_model == "auto"
    assert wanted_name("auto", "English") == PLAMO.id
    assert wanted_name("auto", "Portuguese (Brazil)") == QWEN.id == wanted_name("auto", "Turkish")
    assert wanted_name("gemma3:4b", "English") == "gemma3:4b"


def test_choose_with_the_models_installed():
    both = [PLAMO.id + ":latest", QWEN.id]
    assert choose("auto", "English", both) == (PLAMO.id, PLAMO, None)
    assert choose("auto", "Turkish", both) == (QWEN.id, QWEN, None)
    stand_in = choose("auto", "English", [QWEN.id])  # only Qwen: it translates meanwhile, and says so
    assert stand_in.name == QWEN.id and stand_in.problem.code == "translator.other_model"
    missing = choose("auto", "Turkish", [PLAMO.id])  # PLaMo cannot write Turkish: nothing stands in
    assert missing.name == QWEN.id and missing.problem.code == "translator.model_missing"
    assert dict(missing.problem.params)["language"] == "Turkish"
    assert choose("auto", "English", None) == (PLAMO.id, PLAMO, None)  # nothing known: the wanted one
    named = choose(QWEN.id, "English", [PLAMO.id])  # a model named by the setting: that one, installed or not
    assert named.name == QWEN.id and named.problem.code == "translator.model_missing"
    assert choose(QWEN.id, "English", [QWEN.id]) == (QWEN.id, QWEN, None)


def test_make_translator_gives_the_right_class(settings):
    s = on_processor(settings)
    engine = FakeEngine()
    plamo = make_translator(s, engine=engine)
    assert isinstance(plamo, PlamoTranslator) and plamo.engine is engine and not plamo.launch.chat
    s.target_language = "Portuguese (Brazil)"
    qwen = make_translator(s, engine=engine)
    assert type(qwen) is ChatTranslator and qwen.model == QWEN.id and qwen.auto_model is QWEN
    assert qwen.launch.chat and qwen.launch.model_id == QWEN.id
    s.translator_model = QWEN.id
    s.target_language = "English"
    named = make_translator(s, engine=engine)
    assert type(named) is ChatTranslator and named.model == QWEN.id and named.auto_model is None
    assert engine.starts == 0  # (nothing is started by making one)


def test_follow_rebuilds_only_for_the_other_kind(settings, monkeypatch):
    s = on_processor(settings)
    use_engine(monkeypatch, FakeEngine())
    tr = make_translator(s)
    tr.revive = revive = lambda cancel=None: True
    tr.restart = restart = lambda cancel=None, on_restarting=None: None
    same = follow(tr, s, PLAMO.id, "Korean")
    assert same is tr and tr.target_language == "Korean"
    other = follow(tr, s, QWEN.id, "Turkish")
    assert type(other) is ChatTranslator and other.target_language == "Turkish" and other.revive is revive
    assert other.restart is restart  # (a request without an answer starts TASlation's server again as before)
    assert other.launch.model_id == QWEN.id
    back = follow(other, s, PLAMO.id, "English")
    assert isinstance(back, PlamoTranslator)


def test_health_says_which_model_the_language_needs(monkeypatch, settings, tmp_path):
    s = settings
    s.models_dir = tmp_path / "models"
    monkeypatch.setattr(health, "check_ocr", lambda _dir: [])
    monkeypatch.setattr(health, "check_engine", lambda settings: [])  # (the engine's own line: not this test's)
    plamo = install_model(monkeypatch, s.models_dir, PLAMO)
    assert health.check(s) == []
    assert health.check(s, language="Turkish")[0].code == "translator.model_missing"
    plamo.unlink()
    qwen = install_model(monkeypatch, s.models_dir, QWEN)
    notice = health.check(s)
    assert [m.code for m in notice] == ["translator.other_model"]
    from taslation.ui.banner import is_notice

    assert all(is_notice(m) for m in notice) and health.check(s, language="Turkish") == []  # Qwen writes Turkish
    qwen.unlink()
    assert health.check(s)[0].code == "translator.model_missing"


def test_the_interface_the_installer_codes_against():
    assert (PLAMO.kind, PLAMO.id) == ("plamo", "taslation-plamo3-translate-2b")
    assert (QWEN.kind, QWEN.id) == ("qwen", "qwen3.5:4b")
    assert PLAMO.size_gb > 0 and QWEN.size_gb > 0 and PLAMO.licence and QWEN.display_name
    assert models.MODEL_MISSING == "translator.model_missing" and "turkish" in models.QWEN_LANGUAGES


def test_a_long_history_is_kept_whole_while_it_fits(stub):
    """Sixty earlier pairs of manga lines fit in the context: none is cut, so the prompts of a request share their
    beginning (the server computes it once: the second request takes it from its cache); only a history beyond the
    context loses its oldest pairs."""
    from taslation.translate.plamo import tokens_about

    server, url = stub
    pairs = [(f"これは{i}番目の台詞です", f"This is line number {i}.") for i in range(60)]
    tr = PlamoTranslator(url)
    tr.translate_page(["一", "二"], pairs)
    first, second = generates(server)
    assert "これは0番目の台詞です" in first["prompt"] and "これは0番目の台詞です" in second["prompt"]
    head = first["prompt"].rsplit("<|plamo:tag|>input", 1)[0]
    assert second["prompt"].startswith(head)  # the shared beginning
    assert tr.last_stats["prompt_eval_count"] == len(second["prompt"])  # (the whole prompt, as Ollama counted it)
    # (what the translator takes the server to hold of it: of the prompt as built, the token first)
    assert tr.held_of(BOS + second["prompt"]) >= len(BOS + head)
    assert tokens_about("<|plamo:tag|>") == 1 and tokens_about("漢字") == 2 and tokens_about("abcdef") == 2
    long = [("長" * 200, "long " * 100)] * 80
    PlamoTranslator(url).translate_page(["三"], long)
    assert tokens_about(generates(server)[-1]["prompt"]) <= NUM_CTX
