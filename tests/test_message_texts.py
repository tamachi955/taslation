"""The window's message catalogs (`taslation.message_texts`): every language has every code, with exactly the
placeholders of the English template; each renders through `messages.render` with params of every kind and with every
count; what is never translated stays; and a message names the window's buttons as the window itself names them."""
from __future__ import annotations

import importlib
import re
import string

import pytest

from taslation import osys
from taslation.message_texts import LANGUAGES, catalog
from taslation.messages import (FOLLOW_UPS, JOINER, PARAMS, TEMPLATES, TEMPLATES_ELSEWHERE, TEMPLATES_MAC_WORDS,
                                TEMPLATES_WORDS, Message, render)

COUNTS = (0, 1, 2, 5, 21, 1000)
URL = "http://127.0.0.1:11434"
# languages that phrase counts so that no word agrees with the number: no plural, or more than two forms
NO_AGREEMENT = {"ja", "zh", "zh-tw", "ko", "th", "vi", "id", "tr", "ru", "pl"}
# never translated: the product, Ollama, commands, file and protocol names, key names
KEEP = ("TASlation", "Ollama", "> Ollama", "install.cmd", "./install.sh", "ollama pull {model}", "`{command}`",
        "manga-ocr", "OCR", "HTTP", "JSON", "http(s)", "Windows", "hwnd", "Left", "Right", "PageDown", "Space")
# code -> the left pane's controls it names, by their English keys in the window catalogs (taslation.i18n)
BUTTONS = {
    "ollama.slow": ("Stop",),
    **{code: ("Translate",) for code in ("ollama.unreachable", "ollama.http_error", "ollama.timeout",
                                         "ollama.connection_failed", "ollama.bad_json", "ollama.reported_error",
                                         "ollama.broke_off", "ollama.bad_answer", "ollama.not_answering")},
    "pipeline.no_content": ("File", "Set the reading area by hand..."),
    "pipeline.to_review": ("Reader mode", "Review", "Check translations (page)..."),
    **{code: ("File", "Translation bookshelf...", "Export translations...")
       for code in ("store.not_here", "store.set_aside")},
}

MESSAGE_PARAMS = {"error"}
TEXT_PARAMS = {"title", "key", "call", "detail", "translator", "url", "model", "path", "missing", "command", "wanted",
               "used", "unit", "device", "folder", "book", "name", "language", "library"}
FLOAT_PARAMS = {"seconds"}
INT_PARAMS = {"percent", "page", "pages", "bubbles", "new", "cached", "dropped", "done", "total", "characters", "terms", "chunk",
              "chunks", "failed", "limit", "minutes", "pid", "units", "incomplete", "group", "entries",
              "translations", "review", "status", "chars", "hwnd", "problems", "mb", "free", "need", "batch",
              "lines", "kept", "again", "queued", "files"}
TEXTS = {"title": "Store - Browser", "key": "Left", "call": "PrintWindow", "detail": "something broke",
         "translator": "ollama:qwen3.5:4b", "url": URL, "model": "qwen3.5:4b", "path": "/models/manga-ocr",
         "missing": "config.json", "command": "ollama pull qwen3.5:4b", "wanted": "qwen3.5:4b", "used": "gemma3:4b",
         "unit": "0a1b2c3d", "device": "GPU", "folder": "/keep", "book": "A book", "name": "PLaMo 3 Translate 2B",
         "language": "English", "library": "libgomp.so.1"}
NESTED ={"error": Message("ollama.timeout", seconds=900.0)}
ALL = ("en", *LANGUAGES)


def _module(lang: str):
    return importlib.import_module(f"taslation.message_texts.{lang.replace('-', '_')}")


def _fields(template: str) -> list[tuple[str, str, str | None]]:
    """(name, format spec, conversion) of every placeholder in *template*."""
    return [(name, spec or "", conv) for _lit, name, spec, conv in string.Formatter().parse(template) if name is not None]


def _kind(spec: str) -> str:
    return "plural" if "|" in spec else "number" if spec else "plain"


def _letters(template: str) -> bool:
    """Whether *template* says anything besides its placeholders."""
    return any(re.search(r"[^\W\d_]", lit) for lit, *_rest in string.Formatter().parse(template))


def _params(code: str, count: int = 3) -> dict[str, object]:
    out: dict[str, object] = {}
    for name in PARAMS[code]:
        if name in MESSAGE_PARAMS:
            out[name] = NESTED[name]
        elif name in TEXT_PARAMS:
            out[name] = TEXTS[name]
        elif name in FLOAT_PARAMS:
            out[name] = 12.34
        else:
            out[name] = count
    return out


def _expected(name: str, spec: str, conv: str | None, value: object, cat: dict[str, str]) -> str:
    """What the placeholder (*name*, *spec*, *conv*) shows for *value*."""
    if isinstance(value, Message):
        return render(value, cat)
    if "|" in spec:
        one, _, many = spec.partition("|")
        return f"{value} {one if value == 1 else many}"
    if spec:
        return format(value, spec)
    return repr(value) if conv == "r" else str(value)


@pytest.mark.parametrize("lang", LANGUAGES)
def test_every_code_and_follow_up_has_a_template(lang):
    texts = _module(lang).TEMPLATES
    assert set(texts) - set(TEMPLATES) == set(), f"{lang}: unknown codes"
    assert set(TEMPLATES) - set(texts) == set(), f"{lang}: missing codes"
    follow_ups = {follow for follows in FOLLOW_UPS.values() for _param, follow in follows}
    assert follow_ups <= set(texts)
    for code, template in texts.items():
        assert isinstance(template, str) and template.strip() == template and template, (lang, code)


@pytest.mark.parametrize("lang", LANGUAGES)
def test_the_placeholders_are_those_of_the_english_template(lang):
    for code, template in _module(lang).TEMPLATES.items():
        english = _fields(TEMPLATES[code])
        mine = _fields(template)
        assert {n for n, _s, _c in mine} == {n for n, _s, _c in english}, (lang, code, mine, english)
        for name, spec, conv in mine:
            assert name.isidentifier() and name in PARAMS[code], (lang, code, name)
            theirs = [(s, c) for n, s, c in english if n == name]
            kinds = {_kind(s) for s, _c in theirs}
            if _kind(spec) == "number":  # the same digits as in English (seconds: "{seconds:.1f}")
                assert spec in {s for s, _c in theirs}, (lang, code, name, spec)
            elif "number" in kinds:
                pytest.fail(f"{lang} {code}: {{{name}}} drops the number format of the English template")
            if _kind(spec) == "plural":
                one, _, many = spec.partition("|")
                assert one.strip() and many.strip() and "|" not in many, (lang, code, spec)
            assert conv is None or conv in {c for _s, c in theirs}, (lang, code, name, conv)
        if _letters(TEMPLATES[code]):
            assert template != TEMPLATES[code], f"{lang} {code} is not translated"


@pytest.mark.parametrize("lang", ALL)
def test_what_install_cmd_provides_is_never_a_command(lang):
    """The translation program, the translation models and the reader all come with install.cmd: every line that says
    one is missing names it, and none a command (the pull commands went with Ollama). On Linux and macOS install.sh,
    run in a terminal in TASlation's folder, brings them, and the line names that (`taslation.systemtexts`)."""
    cat = catalog(lang, osys.WINDOWS)
    elsewhere = catalog(lang, osys.LINUX)
    mac = catalog(lang, osys.MACOS)
    for code in ("health.ollama_not_installed", "health.ocr_missing", "ollama.model_missing",
                 "translator.model_missing", "translator.other_model"):
        assert "install.cmd" in cat[code] and "{command}" not in cat[code], (lang, code)
        assert elsewhere[code] == mac[code], (lang, code)  # (install.sh: one text for Linux and macOS)
        assert "./install.sh" in elsewhere[code] and "install.cmd" not in elsewhere[code], (lang, code)
        assert "{command}" not in elsewhere[code], (lang, code)
    for gone in ("health.model_missing", "health.other_model", "health.chosen_model_missing",
                 "health.chosen_other_model", "health.ollama_down", "ollama.partly_on_gpu"):
        assert gone not in cat, (lang, gone)
    assert "{" not in cat["ollama.gpu_unusable"], lang  # (no parameter: the reason is the log's)


@pytest.mark.parametrize("lang", ALL)
def test_every_template_renders_with_params_of_its_kind(lang):
    cat = catalog(lang)
    for code, template in cat.items():
        params = _params(code)
        text = render(Message(code, params), cat)
        assert "{" not in text and "}" not in text, (lang, code, text)
        for name, spec, conv in _fields(template):
            assert _expected(name, spec, conv, params[name], cat) in text, (lang, code, name, text)


@pytest.mark.parametrize("lang", ALL)
def test_every_count_renders(lang):
    cat = catalog(lang)
    for code, template in cat.items():
        counted = [f for f in _fields(template) if f[0] in INT_PARAMS]
        if not counted:
            continue
        for n in COUNTS:
            params = _params(code, n)
            text = render(Message(code, params), cat)
            assert "{" not in text and "}" not in text, (lang, code, n, text)
            for name, spec, conv in counted:
                assert _expected(name, spec, conv, n, cat) in text, (lang, code, n, text)


def test_counts_need_no_agreement_where_the_language_has_none_or_several_forms():
    for lang in NO_AGREEMENT:
        for code, template in _module(lang).TEMPLATES.items():
            assert not [f for f in _fields(template) if "|" in f[1]], f"{lang} {code}: a plural word in {template!r}"


def test_every_param_has_a_kind():
    names = {name for params in PARAMS.values() for name in params}
    assert names <= MESSAGE_PARAMS | TEXT_PARAMS | FLOAT_PARAMS | INT_PARAMS, names - (
        MESSAGE_PARAMS | TEXT_PARAMS | FLOAT_PARAMS | INT_PARAMS)


@pytest.mark.parametrize("lang", LANGUAGES)
def test_what_is_never_translated_stays(lang):
    for code, template in _module(lang).TEMPLATES.items():
        for token in KEEP:
            if token in TEMPLATES[code]:
                assert token in template, f"{lang} {code}: {token!r} is missing from {template!r}"
    module = _module(lang)
    for own, english in ((module.TEMPLATES_ELSEWHERE, TEMPLATES_ELSEWHERE), (module.TEMPLATES_WORDS, TEMPLATES_WORDS),
                         (module.TEMPLATES_MAC_WORDS, TEMPLATES_MAC_WORDS)):  # (Linux, macOS: `taslation.systemtexts`)
        for code, template in own.items():
            for token in KEEP:
                if token in english[code]:
                    assert token in template, f"{lang} {code}: {token!r} is missing from {template!r}"


def test_messages_name_the_buttons_as_the_window_does():
    from taslation import i18n

    for lang in ALL:
        window = i18n.CATALOGS.get(lang, {})
        for system in (osys.WINDOWS, osys.LINUX, osys.MACOS):
            cat = catalog(lang, system)
            for code, keys in BUTTONS.items():
                for key in keys:
                    label = window.get(key) or key
                    assert label in cat[code], f"{lang} {system} {code}: the window calls it {label!r}: {cat[code]!r}"


def test_the_lines_worth_a_look_say_what_to_open_first_and_reader_mode_after_it():
    """The status line's sentence on the lines worth a look names the menu and the entry that list them before the
    rest (the right pane gives it a row of its own: `ui.seethrough.review_apart`), Reader mode last."""
    from taslation import i18n

    for lang in ALL:
        window = i18n.CATALOGS.get(lang, {})
        text = catalog(lang)["pipeline.to_review"]
        menu, entry, reader = (window.get(key) or key for key in BUTTONS["pipeline.to_review"][1:] + ("Reader mode",))
        assert text.index(menu) < text.index(entry) < text.index(reader), (lang, text)
        assert text.index("{review") < text.index(menu), (lang, text)


def test_every_window_language_has_a_catalog():
    from taslation import i18n

    assert set(LANGUAGES) == set(i18n.UI_LANGUAGES) - {"en"}
    for lang in LANGUAGES:
        module = _module(lang)
        assert catalog(lang, osys.WINDOWS) == {**TEMPLATES, **module.TEMPLATES}
        elsewhere = {**TEMPLATES, **module.TEMPLATES, **module.TEMPLATES_ELSEWHERE, **module.TEMPLATES_WORDS}
        assert catalog(lang, osys.LINUX) == elsewhere  # (install.sh in a terminal, the words of Linux)
        assert catalog(lang, osys.MACOS) == {**elsewhere, **module.TEMPLATES_MAC_WORDS}  # (and the Mac's own)
        assert catalog(lang) == catalog(lang, osys.family())  # (the system that runs)


def test_english_for_en_and_for_any_other_code():
    before = dict(TEMPLATES)
    for lang in ("en", "xx", "", None, "ja-xx"):
        assert catalog(lang, osys.WINDOWS) == TEMPLATES
        assert catalog(lang, osys.LINUX) == {**TEMPLATES, **TEMPLATES_ELSEWHERE, **TEMPLATES_WORDS}
        assert catalog(lang, osys.MACOS) == {**TEMPLATES, **TEMPLATES_ELSEWHERE, **TEMPLATES_WORDS,
                                             **TEMPLATES_MAC_WORDS}
    english = catalog("en")
    english["pipeline.translated"] = "changed"
    assert TEMPLATES == before and catalog("en", osys.WINDOWS) == before  # a copy every time, the registry untouched
    assert catalog("ZH_TW") == catalog("zh-tw") != catalog("zh")
    assert catalog("ja") is not catalog("ja")


@pytest.mark.parametrize("lang", LANGUAGES)
def test_a_message_and_its_nested_messages_render_in_one_language(lang):
    cat = catalog(lang)
    error = Message("ollama.unreachable", url=URL)
    page = render(Message("pipeline.translated", bubbles=3, seconds=4.0, cached=0, new=1, review=2, error=error), cat)
    assert JOINER + render(Message("pipeline.to_review", review=2), cat) + JOINER in page  # the follow-ups, in order
    assert page.endswith(JOINER + render(error, cat)) and str(error) not in page  # nothing of it in English
    note = render(Message("batch.note_retry_failed", bubbles=4, error=error), cat)
    assert render(error, cat) in note and str(error) not in note


def test_japanese_reads_as_the_review_asked():
    ja = catalog("ja")
    page = dict(cached=1, new=0, review=0, error="")
    assert render(Message("pipeline.from_cache", bubbles=6, seconds=0.1, **page), ja) == "6 行を以前の翻訳から表示しました。"
    assert render(Message("pipeline.translated", bubbles=6, seconds=2.1, **{**page, "review": 2}), ja) == (
        "6 行を翻訳しました（2 秒）。" + JOINER + "確認するとよいものが 2 件: 「レビュー」>「訳文確認（ページ）...」（読者モードはオフに）。")
    assert ja["translator.model_missing"].startswith("この言語の翻訳モデル")


def test_plural_words_follow_the_count():
    es = catalog("es")
    page = dict(seconds=1.0, cached=0, new=1, review=0, error="")
    assert render(Message("pipeline.translated", bubbles=1, **page), es) == "1 línea traducida en 1 s."
    assert render(Message("pipeline.translated", bubbles=5, **page), es) == "5 líneas traducidas en 1 s."
    ru = render(Message("pipeline.translated", bubbles=21, seconds=2.0, cached=0, new=1, review=0, error=""),
                catalog("ru"))
    assert ru == "Переведено строк: 21 (2 с)."
    de = catalog("de")
    assert render(Message("pipeline.to_review", review=1), de).startswith("1 Zeile ist einen Blick wert")
    assert render(Message("pipeline.to_review", review=2), de).startswith("2 Zeilen sind einen Blick wert")
    assert render(Message("batch.note_retry_unusable", bubbles=1), de).startswith("Anfrage für 1 Zeile kam")
    assert render(Message("batch.note_retry_unusable", bubbles=3), de).startswith("Anfrage für 3 Zeilen kam")
