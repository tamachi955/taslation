"""The faces the side panes and the lettering take for Japanese, Chinese (Simplified and Traditional), Korean and Thai on
the system that runs: there, opened by FreeType, with the script's letters (sample words of each language, none from a
book); Traditional Chinese in a face of Taiwan's region wherever the system has one of the known ones (never a
Simplified face: macOS's Hiragino Sans GB, the first face of Noto Sans CJK's collection). A Linux runner without the
CJK and Thai fonts skips (the workflow installs them where it can); macOS has its own. Where no font has a language's
letters, the banner says so once (Linux and macOS), in English for the window's own language."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from taslation import osys, panes
from taslation.i18n import CATALOGS, set_language
from taslation.render import fonts
from taslation.render.fonts import covers, find_font, split_face
from taslation.ui import status

SAMPLES = {"ja": "日本語のかなとカナ", "zh": "简体中文的字体", "zh-tw": "繁體中文的字體與說明", "ko": "한국어 글꼴",
           "th": "ภาษาไทยสวัสดี"}
TARGETS = {"zh": "Chinese (Simplified)", "zh-tw": "Chinese (Traditional)", "ko": "Korean", "th": "Thai"}


def _postscript(path: str) -> str:
    """The PostScript name of the face at *path* ("path#index")."""
    file, index = split_face(path)
    with open(file, "rb") as f:
        offset = fonts._face_offsets(f)[index]
        off, length = fonts._tables(f, offset)[b"name"]
        return fonts._names(fonts._read_at(f, off, min(length, 1 << 20)), (6,)).get(6, "")


def _none_here(language: str) -> None:
    if sys.platform.startswith("linux"):
        pytest.skip(f"no font with the letters of {language} on this Linux (the workflow installs fonts-noto-cjk and "
                    f"fonts-tlwg-garuda-ttf where it can)")


@pytest.fixture(autouse=True)
def fresh():
    caches = (panes.font_path, panes.font, fonts.letters_missing)
    for cache in caches:
        cache.cache_clear()
    yield
    for cache in caches:
        cache.cache_clear()
    set_language("en")


@pytest.mark.parametrize("language", list(SAMPLES))
def test_the_panes_face_of_each_script_is_there_and_has_its_letters(language):
    path = panes.font_path(language)
    if path is None or not covers(path, SAMPLES[language]):
        _none_here(language)
    assert path is not None and Path(split_face(path)[0]).is_file(), path
    assert covers(path, SAMPLES[language]) and fonts._opens(path), path
    assert not panes.letters_missing(language)


@pytest.mark.parametrize("language", list(TARGETS))
def test_the_lettering_face_of_each_script_is_there_and_has_its_letters(language):
    path = find_font(text=SAMPLES[language], language=TARGETS[language]).path  # (no fonts folder: the system's)
    if path is None or not covers(path, SAMPLES[language]):
        _none_here(language)
    assert path is not None and Path(split_face(path)[0]).is_file(), path
    assert covers(path, SAMPLES[language]) and fonts._opens(path), path
    assert not fonts.letters_missing(TARGETS[language])


@pytest.mark.skipif(sys.platform == "win32", reason="Windows: Microsoft JhengHei, by its file")
def test_traditional_chinese_takes_a_face_of_taiwans_region_where_the_system_has_one():
    known = [file for (file, script), name in fonts._FACES.items()
             if script == "tc" and Path(file).is_file() and fonts._face_named(file, name) is not None]
    if not known:
        pytest.skip("none of the known Traditional faces on this computer")
    lettering = find_font(text=SAMPLES["zh-tw"], language="Chinese (Traditional)").path
    assert lettering is not None and fonts.regional("tc", _postscript(lettering)), lettering
    pane = panes.font_path("zh-tw")
    assert pane is not None and fonts.regional("tc", _postscript(pane)), pane
    assert not fonts.regional("tc", "HiraginoSansGB-W6") and not fonts.regional("tc", "NotoSansCJKjp-Bold")
    assert fonts.regional("tc", "NotoSansCJKtc-Bold") and fonts.regional("tc", "PingFangTC-Semibold")


def test_a_language_no_font_has_is_said_on_linux_and_macos_alone(monkeypatch):
    monkeypatch.setattr(panes, "letters_missing", lambda language: language == "ja")
    monkeypatch.setattr(fonts, "letters_missing", lambda language, fonts_dir=None: language == "Thai")
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.WINDOWS)
    assert status.font_lines("ja", "Thai") == []
    for system in (osys.LINUX, osys.MACOS):
        monkeypatch.setattr(osys, "family", lambda platform=None, system=system: system)
        set_language("ja")
        lines = status.font_lines("ja", "Thai")
        assert lines == [status.NO_FONT.format(language="Japanese"),  # (in English: Japanese would be boxes too)
                         CATALOGS["ja"][status.NO_FONT].format(language=CATALOGS["ja"]["Thai"])]
        assert status.font_lines("ja", "English") == lines[:1]


def test_the_font_line_is_in_every_language():
    for code, catalog in CATALOGS.items():
        if code != "en":
            assert "{language}" in catalog.get(status.NO_FONT, ""), code
