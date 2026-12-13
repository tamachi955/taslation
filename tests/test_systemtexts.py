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
from taslation.messages import (PARAMS, TEMPLATES, TEMPLATES_ELSEWHERE, TEMPLATES_MAC_WORDS, TEMPLATES_WORDS, Message,
                                 english_templates, render)
from taslation.systemtexts import (DOUBLE_CLICK, ELSEWHERE, INSTALLER, MAC_WORDS, WINDOWS_FILES, WINDOWS_ONLY,
                                   WINDOWS_WORDS, WORDS, for_system, paired)

ALL = ("en", *LANGUAGES)
ELSEWHERE_SYSTEMS = (osys.LINUX, osys.MACOS)
# keys that name a part of Windows and are never shown on Linux or macOS by the window, each with why
WORDS_ON_WINDOWS_ALONE = {
    "Windows' high contrast is on: the dialogs take Windows' colours.": (
        "shown while Windows' high contrast is on (`ui.theme.high_contrast`, never off Windows)"),
    "Window capture needs Windows; use `taslation translate IMAGE` on this OS.": (
        "said on a system with no window part at all (`capture.WINDOW_PART`): on Linux outside an X11 session and on a "
        "Mac without its permissions the window does not start, and `cli._no_window_part` says their own lines"),
}
# message codes that name Windows and are said by Windows' own part alone
MESSAGES_ON_WINDOWS_ALONE = {
    "viewer.windows_only": "the guard of capture/windows.py, whose functions no other system calls",
}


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
    assert CATALOGS["ja"]["This file of an earlier version of TASlation needs a part that is not installed: "
                          "double-click install.cmd in the TASlation folder."] == (
        "以前のバージョンの TASlation のこのファイルを読むには、インストールされていない部品が必要です。TASlation "
        "フォルダーの install.cmd をダブルクリックしてください。")
    assert str(Message("layout.classical")) == ("Lettering on the drawing is looked for in the basic way. Double-click "
                                                "install.cmd to find more of it.")
    for key in (*WORDS, *MAC_WORDS):  # (the words of Windows' desktop: Windows' own texts, as ever)
        assert for_system(key) == key
    assert CATALOGS["ja"]["Installed here: {file}"] == "この PC にあります: {file}"
    assert CATALOGS["fr"][next(k for k in WORDS if k.startswith("Move the saved translations"))].count("Corbeille") == 2
    assert str(Message("store.protected", {"files": 2})) == ("Protected 2 saved files: from now on only this Windows "
                                                             "user can open them, on this computer.")
    restart = next(k for k in WORDS if k.endswith("restart your PC."))
    assert CATALOGS["ja"][restart].endswith("それでも直らなければ、PC を再起動してください。")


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


# ---------------------------------------------------------------- the words of Windows' desktop: Linux's and the Mac's
@pytest.mark.parametrize("name", ELSEWHERE_SYSTEMS)
def test_no_text_the_window_shows_off_windows_names_a_part_of_windows(system, name):
    """The sweep: every key of every catalogue as Linux or macOS shows it (`for_system`), and every message there, in
    every language, says none of Windows' Recycle Bin, taskbar, PC, Windows user or the like (`WINDOWS_WORDS`), but
    the keys and codes said on Windows alone (each with why)."""
    system(name)
    keys = set().union(*(set(texts) for texts in CATALOGS.values()))
    apart = set(WINDOWS_ONLY) | set(WORDS_ON_WINDOWS_ALONE)
    shown = {for_system(key) for key in keys} - apart
    for lang in ALL:
        for key in shown:
            text = key if lang == "en" else CATALOGS[lang].get(key, key)
            assert not WINDOWS_WORDS.search(text), (name, lang, key, text)
        cat = catalog(lang, name)
        for code in set(cat) - set(MESSAGES_ON_WINDOWS_ALONE):
            text = render(Message(code, _params(code)), cat)
            assert not WINDOWS_WORDS.search(text), (name, lang, code, text)


def test_the_sweep_s_words_are_those_the_windows_texts_say():
    """Each Windows key of the tables names a part of Windows in some language, each set-apart key in English, each
    code of the Messages' tables in English (else the pattern no longer matches what it is to find)."""
    for key in WORDS:
        assert any(WINDOWS_WORDS.search(key if lang == "en" else CATALOGS[lang][key]) for lang in ALL), key
    for key in WORDS_ON_WINDOWS_ALONE:
        assert WINDOWS_WORDS.search(key) and key in CATALOGS["ja"], key
    for code in (*TEMPLATES_WORDS, *MESSAGES_ON_WINDOWS_ALONE):
        assert WINDOWS_WORDS.search(TEMPLATES[code]), code
    assert all(why.strip() for why in (*WORDS_ON_WINDOWS_ALONE.values(), *MESSAGES_ON_WINDOWS_ALONE.values()))
    for word in ("Recycle Bin", "taskbar", "restart your PC", "この PC にあります", "ごみ箱", "工作列", "Windows ユーザー",
                 "Geri Dönüşüm Kutusu", "barre des tâches", "ถังรีไซเคิล", "รีสตาร์ทพีซี", "панели задач"):
        assert WINDOWS_WORDS.search(word), word
    for word in ("the trash", "the Trash", "ゴミ箱", "Corbeille", "Papierkorb", "回收站", "废纸篓", "your computer",
                 "your Mac", "the Dock", "the desktop's panel", "user account", "keyring"):
        assert not WINDOWS_WORDS.search(word), word


@pytest.mark.parametrize("name", ELSEWHERE_SYSTEMS)
def test_linux_and_macos_say_their_own_words(system, name):
    """`WORDS` on Linux, `MAC_WORDS` over them on macOS; the same for the Messages' English (`english_templates` and
    a Message's own text)."""
    system(name)
    for key, linux in WORDS.items():
        assert for_system(key) == (MAC_WORDS.get(key, linux) if name == osys.MACOS else linux) != key
        assert for_system(key, True) == key
    english = english_templates()
    for code, linux in TEMPLATES_WORDS.items():
        want = TEMPLATES_MAC_WORDS.get(code, linux) if name == osys.MACOS else linux
        assert english[code] == want != TEMPLATES[code]
        assert str(Message(code, _params(code))) == render(Message(code, _params(code)), english)
    assert english == english_templates(name)
    ja = catalog("ja", name)
    assert "Windows" not in ja["store.protected"] and ("Mac" in ja["ollama.http_error"]) == (name == osys.MACOS)
    trash = next(k for k in WORDS if k.startswith("Move the saved translations"))
    assert ("the Trash?" in for_system(trash)) == (name == osys.MACOS) and "Recycle Bin" not in for_system(trash)
    assert CATALOGS["zh"][for_system(trash)].count("废纸篓" if name == osys.MACOS else "回收站") == 2


def test_every_pair_of_words_is_two_whole_texts_in_every_language():
    """Each Linux and macOS key with the placeholders of Windows', in system_words.py alone, in every language with the
    same placeholders; macOS's own keys only where Linux's have one too; both sides found by the catalogue's tests
    (`paired`)."""
    assert set(MAC_WORDS) <= set(WORDS) and not set(WORDS) & set(ELSEWHERE)
    said = set(WORDS.values()) | set(MAC_WORDS.values())
    assert set(FEATURES["system_words"]) == said
    for table in (WORDS, MAC_WORDS):
        for key, other in table.items():
            assert other != key and _fields(other) == _fields(key) and other in paired(key), key
            assert [name for name, texts in FEATURES.items() if other in texts] == ["system_words"], other
            for lang in LANGUAGES:
                windows, text = CATALOGS[lang][key], CATALOGS[lang][other]
                assert _fields(windows) == _fields(text) == _fields(key), (lang, other)
                assert text and text.strip() == text and "  " not in text.replace("}  (", ""), (lang, other)
    assert paired("Close") == [] and for_system("Close") == "Close"


def test_every_message_of_the_words_is_whole_in_every_language():
    assert set(TEMPLATES_MAC_WORDS) <= set(TEMPLATES_WORDS) and not set(TEMPLATES_WORDS) & set(TEMPLATES_ELSEWHERE)
    for code, template in (*TEMPLATES_WORDS.items(), *TEMPLATES_MAC_WORDS.items()):
        assert _fields(template) == _fields(TEMPLATES[code]) and template != TEMPLATES[code], code
    for lang in LANGUAGES:
        module = _module(lang)
        assert set(module.TEMPLATES_WORDS) == set(TEMPLATES_WORDS), lang
        assert set(module.TEMPLATES_MAC_WORDS) == set(TEMPLATES_MAC_WORDS), lang
        for code, text in (*module.TEMPLATES_WORDS.items(), *module.TEMPLATES_MAC_WORDS.items()):
            assert _fields(text) == _fields(module.TEMPLATES[code]), (lang, code)
            assert text and text.strip() == text, (lang, code)
        for code, text in module.TEMPLATES_MAC_WORDS.items():
            assert "Mac" in text and text != module.TEMPLATES_WORDS[code], (lang, code)


def test_the_colours_offered_off_windows_follow_the_system_where_it_is_read(system):
    """Off Windows, where the system's light or dark is read (`osys.appearance`), the first choice follows it in words
    of its own; where it is not (a Linux desktop that tells nothing), the colours are Light and Dark and the tip says
    why. No choice and no tip names Windows there; a setting of "system" stays as it is while the box shows what it
    showed."""
    from taslation.ui.dialogs import settings as dialog

    assert dialog.theme_choices(osys.WINDOWS) == dialog.THEME_CHOICES
    assert dialog.theme_tip(osys.WINDOWS) == dialog.THEME_TIP
    assert dialog.theme_setting("Dark", ("As Windows is set", "system"), osys.WINDOWS) == "dark"
    assert dialog.theme_setting("As Windows is set", ("As Windows is set", "system"), osys.WINDOWS) == "system"
    for name in ELSEWHERE_SYSTEMS:
        system(name)
        assert dialog.theme_choices(follows=False) == (("light", "Light"), ("dark", "Dark"))
        assert dialog.theme_tip(follows=False) == dialog.THEME_TIP_FIXED
        assert dialog.theme_setting("Light", ("Light", "system"), follows=False) == "system"  # (nothing chosen)
        assert dialog.theme_setting("Dark", ("Light", "system"), follows=False) == "dark"
        assert dialog.theme_setting("Light", ("Dark", "dark"), follows=False) == "light"
        assert dialog.theme_setting("Light", ("Light", ""), follows=False) == "light"  # (a setting not known)
        follow = dialog.theme_choices(follows=True)
        assert follow == (("system", "As the system is set"), ("light", "Light"), ("dark", "Dark"))
        assert follow[0][1] == WORDS[dialog.THEME_CHOICES[0][1]]
        assert dialog.theme_tip(follows=True) == WORDS[dialog.THEME_TIP] == for_system(dialog.THEME_TIP)
        assert dialog.theme_setting("As the system is set", ("Dark", "dark"), follows=True) == "system"
        assert dialog.theme_setting("Light", ("As the system is set", "system"), follows=True) == "light"
        for lang in ALL:
            for text in (*(label for _value, label in follow), dialog.theme_tip(follows=True), dialog.THEME_TIP_FIXED):
                said = text if lang == "en" else CATALOGS[lang][text]
                assert not WINDOWS_WORDS.search(said), (name, lang, said)
