"""Fonts by name: the names in the font files, glyph coverage, the series sheet's suggestion, and the pipeline's use of it."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from taslation.annotations import Glossary, StyleGuide
from taslation.pipeline import Pipeline
from taslation.render import covers, face_of, find_font, font_faces, load_font, resolve_font, split_face


def _installed_font() -> str:
    spec = find_font()
    if not spec.path:
        pytest.skip("no font file on this computer")
    return spec.path


def test_names_and_glyph_coverage_come_from_the_font_file():
    path = _installed_font()
    face = face_of(path)
    assert face is not None and face.family and face.file == path
    assert covers(path, "Hello, world! 123") and covers(path, " \n")
    assert not covers(path, "\U0010FFFD") and not covers(None, "x") and not covers(path + "#9", "x")
    assert split_face("C:/f/a.ttc#2") == ("C:/f/a.ttc", 2) and split_face("a#b.ttf") == ("a#b.ttf", 0)


def test_resolve_font_by_the_names_in_the_files_or_the_file_name(tmp_path):
    path = _installed_font()
    face = face_of(path)
    found = resolve_font(face.family)
    assert found and face_of(found.path).family == face.family
    assert not resolve_font("No Such Font 12345") and not resolve_font("")
    fonts = tmp_path / "fonts"
    fonts.mkdir()
    mine = fonts / "MyLetter-Bold.ttf"
    shutil.copy(path, mine)
    assert resolve_font("MyLetter", fonts).path == str(mine)  # the file's name, when the family inside differs
    assert resolve_font("my letter bold", fonts).path == str(mine)
    assert resolve_font(str(mine)).path == str(mine)  # a path works, on this computer
    assert str(mine) in [f.file for f in font_faces(fonts)]


def test_find_font_takes_the_suggestion_only_where_installed_and_covering(tmp_path):
    path = _installed_font()
    fonts = tmp_path / "fonts"
    fonts.mkdir()
    mine = fonts / "MyLetter-Bold.ttf"
    shutil.copy(path, mine)
    pref = tmp_path / "pref.ttf"
    shutil.copy(path, pref)
    assert find_font(str(pref), fonts, "Hello", "English", suggested="MyLetter").path == str(mine)  # the sheet's font first
    assert find_font(str(pref), fonts, "", "English", suggested="MyLetter").path == str(mine)
    assert find_font(str(pref), fonts, "\U0010FFFD", "English", suggested="MyLetter").path == str(pref)  # no glyph: the reader's file
    assert find_font(str(pref), fonts, "Hello", "English", suggested="No Such Font 12345").path == str(pref)
    assert find_font("", fonts, "Hello", "English").path == str(mine)  # no suggestion: as before


@pytest.mark.skipif(sys.platform != "win32" or not Path(r"C:\Windows\Fonts\YuGothB.ttc").is_file(),
                    reason="Yu Gothic UI is a face of a Windows font collection")
def test_a_face_of_a_collection_is_named_by_its_index():
    spec = resolve_font("Yu Gothic UI")
    assert spec.path.lower().endswith("yugothb.ttc#1")
    assert load_font(spec.path, 20).getname() == ("Yu Gothic UI", "Bold")
    assert covers(spec.path, "日本語 Hello")


def test_the_pipeline_uses_the_sheets_font_and_reports_a_missing_one(settings, tmp_path):
    path = _installed_font()
    settings.models_dir = tmp_path / "models"
    settings.fonts_dir.mkdir(parents=True)
    mine = settings.fonts_dir / "MyLetter-Bold.ttf"
    shutil.copy(path, mine)
    p = Pipeline(settings, ocr=None, translator=None)
    assert p.suggested_font == "" and p.font_status() == ("", None)
    g = Glossary(tmp_path / "sheet.json", "Series")
    g.style = StyleGuide(font="MyLetter")
    p.glossary = g
    assert p.font_status() == ("MyLetter", str(mine)) and p.font_for("Hello").path == str(mine) and p.font_path == str(mine)
    g.style.font = "No Such Font 12345"
    assert p.font_status() == ("No Such Font 12345", None)
    assert p.font_for("Hello").path  # the automatic choice


# ------------------------------------------------------------------ the system's fonts through fontconfig (Linux)
JAPANESE_FONTS = (Path(r"C:\Windows\Fonts\msgothic.ttc"), Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"))
LATIN_FONTS = (Path(r"C:\Windows\Fonts\arial.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))


@pytest.fixture
def fontconfig_names(monkeypatch):
    """fontconfig's answer made the test's (`osys.fontconfig.match`), on a system taken for Linux; what it was asked
    is kept, and the caches of what it answered are emptied before and after."""
    from taslation import panes
    from taslation.osys import fontconfig
    from taslation.render import fonts

    japanese = next((p for p in JAPANESE_FONTS if p.is_file()), None)
    latin = next((p for p in LATIN_FONTS if p.is_file()), None)
    if japanese is None or latin is None:
        pytest.skip("no Japanese and Latin font of the known ones on this computer")
    named = SimpleNamespace(value=str(japanese) + "#1", asked=[], japanese=japanese, latin=latin)
    monkeypatch.setattr(fontconfig, "match", lambda pattern: named.asked.append(pattern) or named.value)
    caches = (fonts._fontconfig_font, panes.font_path, panes.font)
    for cache in caches:
        cache.cache_clear()
    yield named
    for cache in caches:
        cache.cache_clear()


def test_on_linux_a_script_s_font_fontconfig_names_comes_after_the_known_files_and_only_with_the_script(
        fontconfig_names, monkeypatch):
    from taslation.render import fonts

    monkeypatch.setattr(fonts.sys, "platform", "linux")
    candidates = fonts._system_candidates("jp")
    assert candidates[:-1] == [Path(p) for p in fonts._LINUX["jp"]] and candidates[-1] == Path(fontconfig_names.value)
    assert fontconfig_names.asked == ["sans-serif:lang=ja:weight=bold"]
    first = next(str(c) for c in candidates if fonts._present(c))  # (a face of a collection: its file is there)
    assert find_font(text="あいう", language="Japanese").path == first
    fontconfig_names.value = str(fontconfig_names.latin)  # (fontconfig's nearest font, without the script)
    fonts._fontconfig_font.cache_clear()
    assert fonts._system_candidates("jp") == [Path(p) for p in fonts._LINUX["jp"]]
    assert fonts._system_candidates("symbols") == [Path(p) for p in fonts._LINUX["symbols"]]  # (no ask for signs)
    monkeypatch.setattr(fonts.sys, "platform", "win32")
    assert all("Fonts" in str(c) for c in fonts._system_candidates("jp"))  # (Windows: its files alone)


def test_on_linux_the_panes_take_the_font_fontconfig_names_for_the_window_s_language(fontconfig_names):
    from taslation import panes

    assert panes.font_path("ja") == fontconfig_names.value and fontconfig_names.asked == ["sans-serif:lang=ja"]
    assert panes.font("ja", 14).getname()[0]  # (the face of the collection, not Pillow's own)
    assert panes.has_glyph("ja", "あ")
    panes.has_glyph.cache_clear()
    panes.font_path("zh")
    assert fontconfig_names.asked[-1] == "sans-serif:lang=zh-cn"
    fontconfig_names.value = str(fontconfig_names.latin)  # (no Korean letter: not taken)
    assert panes.font_path("ko") != str(fontconfig_names.latin)
    assert panes.font_path("") == str(fontconfig_names.latin) and fontconfig_names.asked[-1] == "sans-serif:lang=en"


def test_fontconfig_is_asked_on_linux_alone(monkeypatch):
    from taslation import osys
    from taslation.osys import fontconfig

    for name, value in (("_tried", False), ("_lib", None), ("_config", None)):
        monkeypatch.setattr(fontconfig, name, value)
    monkeypatch.setattr(fontconfig, "family", lambda platform=None: osys.WINDOWS)
    fontconfig.match.cache_clear()
    try:
        assert not fontconfig.available() and fontconfig.match("sans-serif") is None
    finally:
        fontconfig.match.cache_clear()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux only: the system's libfontconfig")
def test_fontconfig_names_the_desktop_s_fonts_on_linux():
    from taslation import panes
    from taslation.osys import fontconfig

    if not fontconfig.available():
        pytest.skip("no libfontconfig.so.1 in the system's library folders")
    sans = fontconfig.match("sans-serif:weight=bold")
    assert sans and Path(split_face(sans)[0]).is_file() and covers(sans, "Hello")
    if JAPANESE_FONTS[1].is_file():  # (the workflow installs Noto Sans CJK)
        japanese = fontconfig.match("sans-serif:lang=ja:weight=bold")
        assert japanese and covers(japanese, "あいう日本")
        assert covers(panes.font_path("ja"), "あいう") and panes.has_glyph("ja", "あ")
