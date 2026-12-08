"""The window's texts that name a file or a step of Windows' own, and what Linux and macOS say in their place
(`taslation.systemtexts`): every key of every catalogue and every message template, in every language, swept for the
names of Windows' files; every text of Linux and macOS rendered in all the window's languages, with install.sh and
without a Windows file or a double-click on one; Windows' texts as they always were. Runs on every system: the system
is stood in for by patching `osys.family`."""

from __future__ import annotations

import importlib
import string

import pytest

from taslation import i18n, messages, osys, systemtexts
from taslation.i18n import CATALOGS, FEATURES
from taslation.message_texts import LANGUAGES, catalog
from taslation.messages import PARAMS, TEMPLATES, TEMPLATES_ELSEWHERE, Message, english_templates, render
from taslation.systemtexts import DOUBLE_CLICK, ELSEWHERE, INSTALLER, WINDOWS_FILES, WINDOWS_ONLY, for_system

ALL = ("en", *LANGUAGES)
ELSEWHERE_SYSTEMS = (osys.LINUX, osys.MACOS)


def _module(lang: str):
    return importlib.import_module("taslation.message_texts." + lang.replace("-", "_"))


def _fields(template: str) -> set[str]:
    return {name for _lit, name, _spec, _conv in string.Formatter().parse(template) if name}


def _key_text(lang: str, key: str) -> str:
    """*key* in the window language *lang* (English: the key), its placeholders filled."""
    text = key if lang == "en" else CATALOGS[lang][key]
    return text.format(**{name: "Hindi" for name in _fields(text)})


def _params(code: str) -> dict[str, object]:
    return {name: f"<{name}>" for name in PARAMS[code]}


def _says_no_windows_step(text: str) -> bool:
    lower = text.lower()
    return not WINDOWS_FILES.search(text) and not any(word in lower for word in DOUBLE_CLICK)


@pytest.fixture
def system(monkeypatch):
    """Stand in for a system: ``system(name)`` patches `osys.family` (what every text by system reads)."""

    def stand_in(name: str) -> None:
        monkeypatch.setattr(osys, "family", lambda platform=None: name)

    return stand_in


# ---------------------------------------------------------------- the sweep: no text of Windows' files left unpaired
def test_every_window_key_that_names_a_windows_file_is_said_by_system_or_on_windows_alone():
    named: dict[str, list[str]] = {}
    for lang, texts in CATALOGS.items():
        for key, text in texts.items():
            for said in (key, text):
                if WINDOWS_FILES.search(said):
                    named.setdefault(key, []).append(lang)
    assert named, "the sweep finds nothing: its pattern no longer matches the catalogue"
    for key, langs in sorted(named.items()):
        assert key in ELSEWHERE or key in WINDOWS_ONLY, (key, langs)
    assert set(ELSEWHERE) | set(WINDOWS_ONLY) <= set(named)  # (each table names only what names a Windows file)
    for key in ELSEWHERE.values():  # (Linux and macOS: in no language a Windows file or a double-click on one)
        assert key not in named and _says_no_windows_step(key), key


def test_every_message_that_names_a_windows_file_has_a_template_of_linux_and_macos():
    named = {code for code, text in TEMPLATES.items() if WINDOWS_FILES.search(text)}
    for lang in LANGUAGES:
        named |= {code for code, text in _module(lang).TEMPLATES.items() if WINDOWS_FILES.search(text)}
    assert named == set(TEMPLATES_ELSEWHERE), sorted(named ^ set(TEMPLATES_ELSEWHERE))


def test_the_window_says_by_system_every_text_of_the_tables_and_nothing_else_names_install_cmd():
    """The window's code names each paired key through `for_system` (tests/test_i18n.py's scanner reads both sides);
    a key of `WINDOWS_ONLY` is said where Windows alone gets."""
    from test_i18n import _keys_used_in_window

    used = _keys_used_in_window()
    assert set(ELSEWHERE) <= used and set(ELSEWHERE.values()) <= used and set(WINDOWS_ONLY) <= used
    assert all(reason.strip() for reason in WINDOWS_ONLY.values())


# ---------------------------------------------------------------- Linux and macOS: install.sh, never a Windows file
@pytest.mark.parametrize("name", ELSEWHERE_SYSTEMS)
@pytest.mark.parametrize("lang", ALL)
def test_linux_and_macos_say_install_sh_and_no_windows_file_in_every_language(system, name, lang):
    system(name)
    for key in ELSEWHERE:
        shown = for_system(key)
        assert shown == ELSEWHERE[key] != key
        text = _key_text(lang, shown)
        assert INSTALLER in text and _says_no_windows_step(text), (name, lang, text)
    cat = catalog(lang)
    assert cat == catalog(lang, name)
    for code in TEMPLATES_ELSEWHERE:
        text = render(Message(code, _params(code)), cat)
        assert INSTALLER in text and _says_no_windows_step(text), (name, lang, code, text)
    for code in cat:  # (no message of theirs names a Windows file, in any language)
        assert not WINDOWS_FILES.search(render(Message(code, _params(code)), cat)), (name, lang, code)
    if lang == "en":  # (a Message's own text, as the CLI and the logs print it)
        for code in TEMPLATES_ELSEWHERE:
            text = str(Message(code, _params(code)))
            assert text == TEMPLATES_ELSEWHERE[code].format(**_params(code)) and _says_no_windows_step(text)


@pytest.mark.parametrize("name", ELSEWHERE_SYSTEMS)
def test_every_window_text_off_windows_names_no_windows_file(system, name):
    """Every key the window can show on Linux and macOS - each catalogue's, in every language, the paired keys taken
    by their side of Linux and macOS and the keys of Windows alone left out - names no Windows file."""
    system(name)
    keys = set().union(*(set(texts) for texts in CATALOGS.values()))
    shown = {for_system(key) for key in keys} - set(WINDOWS_ONLY)
    for lang in ALL:
        for key in shown:
            text = key if lang == "en" else CATALOGS[lang].get(key, key)
            assert not WINDOWS_FILES.search(text), (name, lang, key, text)


def test_the_window_s_rendering_follows_the_system(system):
    """`ui.progress.rendered` (the window's way to say a Message) keeps a catalog per language and system."""
    from taslation.ui.progress import rendered

    try:
        for code in ("ja", "en", "de"):
            i18n.set_language(code)
            system(osys.LINUX)
            assert INSTALLER in rendered(Message("ocr.one_reader")), code
            system(osys.WINDOWS)
            assert "install.cmd" in rendered(Message("ocr.one_reader")), code
    finally:
        i18n.set_language("en")


# ---------------------------------------------------------------- Windows: what it always said, byte for byte
def test_windows_says_what_it_always_said(system):
    system(osys.WINDOWS)
    for key in ELSEWHERE:
        assert for_system(key) == key and for_system(key, True) == key
    assert english_templates() == TEMPLATES == english_templates(osys.WINDOWS)
    for lang in LANGUAGES:
        assert catalog(lang) == {code: _module(lang).TEMPLATES.get(code) or text for code, text in TEMPLATES.items()}
    assert TEMPLATES["ocr.model_missing"] == (
        "The part that reads Japanese is missing. Double-click install.cmd in the TASlation folder. Pages already "
        "translated still show.")
    assert catalog("ja")["health.ollama_not_installed"] == ("翻訳プログラムがインストールされていません。TASlation "
                                                            "フォルダーの install.cmd をダブルクリックしてください。")
    assert CATALOGS["ja"]["Export and import are not installed. Double-click install.cmd in the TASlation folder."] == (
        "エクスポートとインポートはインストールされていません。TASlation フォルダーの install.cmd をダブルクリックしてください。")
    assert str(Message("layout.classical")) == ("Lettering on the drawing is looked for in the basic way. Double-click "
                                                "install.cmd to find more of it.")


def test_the_side_is_chosen_where_the_caller_knows_it(system):
    system(osys.WINDOWS)
    key = next(iter(ELSEWHERE))
    assert for_system(key, False) == ELSEWHERE[key] and for_system("Close", False) == "Close"
    system(osys.MACOS)
    assert for_system(key, True) == key and for_system(key) == ELSEWHERE[key]
    assert systemtexts.on_windows(osys.WINDOWS) and not systemtexts.on_windows()
    assert messages.on_windows(osys.WINDOWS) and not messages.on_windows()


# ---------------------------------------------------------------- whole sentences in every language
def test_every_pair_is_two_whole_sentences_in_every_language():
    for key, elsewhere in ELSEWHERE.items():
        assert _fields(key) == _fields(elsewhere), key
        module = [name for name, texts in FEATURES.items() if key in texts]
        assert module and module == [name for name, texts in FEATURES.items() if elsewhere in texts], key
        for lang in LANGUAGES:
            windows, other = CATALOGS[lang][key], CATALOGS[lang][elsewhere]
            assert _fields(windows) == _fields(other) == _fields(key), (lang, key)
            assert INSTALLER in other and other != windows and other != elsewhere, (lang, other)


def test_every_message_of_linux_and_macos_is_a_whole_sentence_in_every_language():
    for code, template in TEMPLATES_ELSEWHERE.items():
        assert _fields(template) == _fields(TEMPLATES[code]) and INSTALLER in template, code
    for lang in LANGUAGES:
        module = _module(lang)
        assert set(module.TEMPLATES_ELSEWHERE) == set(TEMPLATES_ELSEWHERE), lang
        assert "Machine-translated; no native review." in (module.__doc__ or ""), lang
        for code, text in module.TEMPLATES_ELSEWHERE.items():
            assert _fields(text) == _fields(TEMPLATES[code]), (lang, code)
            assert INSTALLER in text and text.strip() == text, (lang, code)
            assert text != TEMPLATES_ELSEWHERE[code] and text != module.TEMPLATES[code], (lang, code)
