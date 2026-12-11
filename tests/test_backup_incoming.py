"""What an imported backup file brings is cleaned as a file made elsewhere: a font name that is a path or a font file's
name never reaches the font lookup (a UNC path would have Windows contact that host and hand it the user's NTLM hash),
it is left out and counted, and the import goes on; bidirectional, zero-width and other format characters, and half
characters, are dropped from every string, the two joiners Hindi and Bengali need kept; a bubble larger than any the
program makes is refused with nothing written; and a file of clean content imports exactly as it was exported."""
from __future__ import annotations

import json
import sys
import unicodedata
from types import SimpleNamespace

import pytest

pytest.importorskip("cryptography")

from taslation import backup, speakers, textclean  # noqa: E402
from taslation.annotations import (  # noqa: E402
    LETTERING_KINDS, AnnotationStore, CharacterSheet, GlossaryStore, LetteringStyle, RegionStyle,
)
from taslation.cache import CacheStore, CachedBubble, CachedPage  # noqa: E402
from taslation.cli import main  # noqa: E402
from taslation.rename import Stores  # noqa: E402
from taslation.render.fonts import FONT_SUFFIXES, FontSpec  # noqa: E402
from taslation.textclean import CONTROL_RE, KEPT_JOINERS, clean_incoming, font_family  # noqa: E402
from helpers import store_json  # noqa: E402
import old_export  # noqa: E402 - the earlier encrypted export's writer, for the tests alone

PASSPHRASE = "correct horse battery staple"
MODEL = "unusual-model:7b-test"
SERIES = "Lantern Quay"
VOL1, VOL2 = f"{SERIES} 1", f"{SERIES} 2"
FP_A, FP_B = "a" * 80, "b" * 80
BOX_1, BOX_2, BOX_3 = (0.1, 0.1, 0.3, 0.2), (0.5, 0.5, 0.7, 0.6), (0.1, 0.7, 0.3, 0.8)
UNC = "\\\\attacker.invalid\\share\\comic.ttf"  # (.invalid: no host has the name, were it ever asked)
DRIVE = "C:\\Windows\\Fonts\\evil"
SUFFIXED = "Comic Neue.TTF"
LONG = "Comic Neue " + "x" * 189  # 200 characters, no other fault
BAD_FONTS = (UNC, DRIVE, SUFFIXED, LONG)
# every kind of character an import drops, one each: a bidirectional override, embedding, isolate and mark, the
# zero-width space, the word joiner, the BOM, the soft hyphen, an invisible tag letter, a line separator, half a
# character, an escape and a C1 control
EVIL = "\u202e\u202a\u2066\u2069\u200f\u061c\u200b\u2060\ufeff\u00ad\U000e0041\u2028\ud800\x1b\x9b"
BENGALI = "\u09b0\u200d\u09cd\u09af\u09be\u09ac"  # RAB: ra, ZWJ, virama, ya - the ra with ya-phala
HINDI = "\u0915\u094d\u200c\u0937"  # ka, virama, ZWNJ, ssa: the half form kept apart
FAMILY = "\U0001f469\u200d\U0001f469\u200d\U0001f467"  # an emoji sequence joined by ZWJ


@pytest.fixture(autouse=True)
def _quicker_keys(monkeypatch):
    monkeypatch.setitem(backup.KDF, "n", 2 ** 14)


def _stores(root) -> Stores:
    return Stores(CacheStore(root / "cache"), AnnotationStore(root / "annotations"), GlossaryStore(root / "glossary"))


def _folders(stores: Stores):
    return (stores.cache.cache_dir, stores.annotations.annotations_dir, stores.sheets.glossary_dir,
            stores.annotations.series.folder)


def _files(*folders) -> dict[str, bytes]:
    return {f"{folder.name}/{p.name}": p.read_bytes() for folder in folders if folder.is_dir() for p in folder.iterdir()
            if p.is_file()}


def _sealed(tmp_path, payload: dict, name: str = "crafted.stcache"):
    """An export file of *payload* (JSON with every character escaped: a lone surrogate too, as a file can hold one)."""
    path = tmp_path / name
    path.write_bytes(old_export.encrypt(json.dumps(payload).encode("ascii"), PASSPHRASE))
    return path


def _strings(value) -> list[str]:
    """Every string of a JSON value, keys too."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for k, v in value.items() for s in (k, *_strings(v))]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


# ------------------------------------------------------------------ the two cleanings themselves
def test_a_font_name_from_a_file_is_a_plain_family_name_or_nothing():
    for name in ("Comic Neue", "Noto Sans JP", "Anime Ace 2.0 BB", "MingLiU_HKSCS-ExtB", "Lato (Bold) & Co.",
                 "O'Reilly Sans, Inc. +", "\uff2d\uff33 \u30b4\u30b7\u30c3\u30af", "\uff2d\uff33\u3000\u660e\u671d",
                 "\u0e18\u0e19\u0e1a\u0e38\u0e23\u0e35", "\u092e\u0902\u0917\u0932", "x" * 60):
        assert font_family(name) == name, name
        assert font_family(f"  {name} ") == name
    for nothing in (None, "", "   "):
        assert font_family(nothing) == ""
    for bad in (UNC, DRIVE, SUFFIXED, LONG, "x" * 61, "\\\\?\\C:\\x", "//host/share/x", "fonts/comic",
                "C:comic", "~/comic", "~comic", "comic.otf", "comic.woff2", "comic.ttc ", "Comic\x00Neue",
                "Comic\tNeue", "Comic\u202eNeue", "Comic\u200bNeue", "Comic\u2066Neue", "Comic\uff3cNeue",
                "Comic\u2215Neue", "Comic|Neue", "Comic*Neue", "Comic?Neue", "Comic\"Neue", "Comic<Neue>", "%TEMP%",
                "$HOME", 3, 3.5, True, ["Comic Neue"], {"name": "Comic Neue"}):
        assert font_family(bad) is None, bad
    assert set(FONT_SUFFIXES) <= set(textclean.FONT_FILE_SUFFIXES)  # every file the lookup would open


def test_an_incoming_text_loses_every_format_character_but_the_two_joiners():
    format_like = [chr(c) for c in range(sys.maxunicode + 1)
                   if unicodedata.category(chr(c)) in ("Cf", "Cs", "Zl", "Zp")]
    assert len(format_like) > 2000 and set(KEPT_JOINERS) <= set(format_like)
    gone = "".join(c for c in format_like if c not in KEPT_JOINERS)
    for lines in (False, True):
        assert clean_incoming("a" + gone + "b", lines) == "ab"
        assert clean_incoming("a" + KEPT_JOINERS + "b", lines) == "a" + KEPT_JOINERS + "b"
    controls = "".join(map(chr, [*range(0x20), *range(0x7F, 0xA0)]))
    assert clean_incoming(controls) == ""
    assert clean_incoming(controls, lines=True) == "\t\n"  # a translation's own tabs and line breaks
    # whatever the cleaning of the reader's own premises drops, an import drops too (but the joiners)
    assert all(clean_incoming(c) == "" for c in map(chr, range(0x10000))
               if CONTROL_RE.match(c) and c not in KEPT_JOINERS)
    # letters, marks, signs and spaces stay as they are: Bengali's ra with ya-phala, a half form, an emoji family,
    # the speakers' private-use key, the full-width space, variation selectors
    kept = f"{BENGALI} {HINDI} {FAMILY} {speakers.WOMAN} \u3000\u2764\ufe0f \u00e9t\u00e9 \u05e9\u05dc\u05d5\u05dd"
    assert clean_incoming(kept) == kept and clean_incoming(kept, lines=True) == kept


# ------------------------------------------------------------------ fonts: left out, counted, never looked up
MARKS = {"schema": 1, "kind": "annotations", "book": VOL1, "settings": {}, "sequence": [], "reading_direction": "rtl",
         "pages": [{"fp": FP_A, "aspect": 0.71, "add": [], "ignore": [], "notes": [
             {"box": list(BOX_1), "speaker": "Hanako", "style": {"font": UNC}},
             {"box": list(BOX_2), "kind": "shout", "style": {"font": DRIVE, "bold": True, "size": 30}},
             {"box": list(BOX_3), "speaker": "Taro", "style": {"font": "Comic Neue", "italic": True}}]}]}
SHEET = {"schema": 1, "kind": "glossary", "series": SERIES, "language": "English", "characters": [],
         "entries": [{"term": "\u82b1\u5b50", "rendering": "Hanako"}],
         "style": {"honorifics": "keep", "font": SUFFIXED, "lettering": {
             "thought": {"font": LONG, "italic": True}, "shout": {"font": "Bangers", "bold": True}}}}
CACHE = {"schema": 1, "book": VOL1, "model": MODEL, "language": "English",
         "pages": [{"fp": FP_A, "aspect": 0.71, "seq": 0, "bubbles": [{"box": list(BOX_1), "text": "Theirs"}]}]}


def _font_bundle() -> dict:
    return {"schema": 2, "books": [{"cache": CACHE, "annotations": 0, "sheet": 0}], "annotations": [MARKS],
            "sheets": [SHEET], "defaults": []}


def test_font_names_that_are_paths_or_files_are_left_out_and_counted_and_the_import_goes_on(tmp_path):
    laptop = _stores(tmp_path / "laptop")
    opened = backup.open_export(_sealed(tmp_path, _font_bundle()), PASSPHRASE)
    assert (opened.marks_fonts, opened.sheet_fonts) == ([2], [2])
    result = backup.apply_import(laptop, opened)
    assert (result.annotations_added, result.sheets_added, result.fonts_left_out) == (1, 1, 4)
    page = laptop.annotations.open(VOL1).page(FP_A, 0.71)
    # the rest of each line is taken: the speaker, the kind, the faces and the size; the automatic font in its place
    assert page.note_at(BOX_1).speaker == "Hanako" and page.note_at(BOX_1).style == RegionStyle()
    assert page.note_at(BOX_2).kind == "shout" and page.note_at(BOX_2).style == RegionStyle(bold=True, size=30)
    assert page.note_at(BOX_3).style == RegionStyle(font="Comic Neue", italic=True)
    sheet = laptop.sheets.open(SERIES, "English")
    assert sheet.style.font == "" and sheet.style.honorifics == "keep" and sheet.get("\u82b1\u5b50")
    assert sheet.style.lettering == {"thought": LetteringStyle(italic=True),
                                     "shout": LetteringStyle("Bangers", bold=True)}
    for path in (laptop.annotations.path_for(VOL1), laptop.sheets.path_for(SERIES)):
        written = _strings(store_json(path))
        assert not any(bad in s for bad in BAD_FONTS for s in written) and not any("\\" in s for s in written)
    # a second import of the same file finds the same: nothing new to add, nothing left out of what it writes
    again = backup.apply_import(laptop, backup.open_export(_sealed(tmp_path, _font_bundle()), PASSPHRASE))
    assert (again.annotations_added, again.sheets_added, again.fonts_left_out) == (0, 0, 0)


def test_no_font_name_of_the_file_ever_reaches_the_font_lookup(tmp_path, settings, monkeypatch):
    """Where the imported page information and sheet are used - the lettering of each kind, a region's own font, the
    sheet's font the window shows - the font lookup is asked for the plain names alone (recorded here, never looked up:
    a path is never opened, not even by this test)."""
    from taslation import pipeline, render
    from taslation.render import fonts
    from taslation.pipeline import Pipeline

    asked: list[str] = []

    def record(name, fonts_dir=None):
        asked.append(name)
        return FontSpec(None)

    for module in (fonts, render, pipeline):
        monkeypatch.setattr(module, "resolve_font", record)
    laptop = _stores(tmp_path / "laptop")
    backup.apply_import(laptop, backup.open_export(_sealed(tmp_path, _font_bundle()), PASSPHRASE))
    assert asked == []  # an import looks nothing up
    settings.models_dir = tmp_path / "models"  # (no model, no font folder: the system's fonts)
    p = Pipeline(settings, ocr=None, translator=None)
    p.glossary = laptop.sheets.open(SERIES, "English")
    for kind in ("", *LETTERING_KINDS):
        p.lettering_for("Hello", kind)
    for note in laptop.annotations.open(VOL1).page(FP_A, 0.71).notes:
        p.region_lettering("Hello", note.kind, note.style)
    p.font_status()
    assert asked and set(asked) == {"Comic Neue", "Bangers"}
    assert not any(bad in name or "\\" in name for bad in BAD_FONTS for name in asked)


def test_the_window_and_the_command_line_say_how_many_font_names_were_left_out(tmp_path, monkeypatch, capsys):
    from taslation import netguard
    from taslation.i18n import set_language
    from taslation.ui.dialogs.caches import CachesDialog

    done = SimpleNamespace(replaced=0, kept=0, annotations_added=1, annotations_taken=0, annotations_kept=0,
                           sheets_added=1, sheets_joined=0, sheet_taken=0, sheet_kept=0, defaults_added=0,
                           defaults_taken=0, defaults_kept=0, fonts_left_out=4)
    said = CachesDialog._import_details(done)
    assert said[-1] == ("4 font name(s) in the file were left out: only a font's family name is taken, never a file or "
                        "a path. The automatic font is used there.")
    try:
        set_language("ja")
        assert CachesDialog._import_details(done)[-1].startswith("\u30d5\u30a1\u30a4\u30eb\u5185\u306e\u30d5\u30a9")
    finally:
        set_language("en")
    assert all("font" not in line for line in CachesDialog._import_details(SimpleNamespace(**{**vars(done),
                                                                                              "fonts_left_out": 0})))
    monkeypatch.setenv("TASLATION_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv(backup.PASSPHRASE_ENV, PASSPHRASE)
    monkeypatch.setattr("getpass.getpass", lambda *_a, **_k: pytest.fail("asked for a passphrase"))
    try:
        assert main(["cache", "import", str(_sealed(tmp_path, _font_bundle()))]) == 0
    finally:
        netguard.uninstall()
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[-1] == ("font names left out: 4 (not a font's family name: a file or a path; the automatic font is "
                         "used there)")


# ------------------------------------------------------------------ every string: no format character
def _evil_bundle() -> dict:
    e = EVIL
    memo = {"v": 1, "rings": [{"key": "c" * 64, "scopes": {
        f"{MODEL}{e}|English": {"d" * 32: [f"Kept{e} line\ntwo"], "e" * 32: [f"{BENGALI}{e}", 1]}}}]}
    cache = {"schema": 1, "book": VOL1 + e, "model": MODEL + e, "language": "English" + e,
             "created": "2026-12-01T10:00:00" + e, "updated": "2026-12-01T11:00:00" + e,
             "title": "Lantern" + e, "volume": "1" + e, "author": "Someone" + e, "publisher": "Press" + e,
             "isbn": "978-4-06-123456-7" + e, "lines": memo,
             "pages": [{"fp": FP_A, "aspect": 0.71, "seq": 0, "bubbles": [
                 {"box": list(BOX_1), "text": f"Hi{e}\nthere\t{HINDI}", "note": f"a pun{e}\nhere",
                  "flags": [f"small{e}", e]},
                 {"box": list(BOX_2), "text": f"{FAMILY}{e} {BENGALI}"}]}]}
    marks = {"schema": 1, "kind": "annotations", "book": VOL1 + e, "updated": "2026-12-01" + e,
             "settings": {"erase_mode": "classic" + e}, "sequence": [], "reading_direction": "rtl" + e,
             "pages": [{"fp": FP_A, "aspect": 0.71, "add": [], "ignore": [], "notes": [
                 {"box": list(BOX_1), "speaker": "Hanako" + e, "note": "who" + e, "kind": "shout" + e,
                  "style": {"font": "Comic Neue", "colour": "#ff0000" + e}},
                 {"box": list(BOX_2), "speaker": speakers.WOMAN + e}]}]}
    sheet = {"schema": 1, "kind": "glossary", "series": SERIES + e, "language": "English" + e,
             "updated": "2026-12-01" + e, "not_names": ["\u6e2f" + e],
             "entries": [{"term": "\u82b1\u5b50" + e, "rendering": "Hanako" + e, "note": "the heroine" + e}],
             "characters": [{"name": "\u706f\u53f0\u5b88" + e, "rendering": "the Keeper" + e, "gender": "male" + e,
                             "pronoun": "\u308f\u3057" + e, "role": "mentor" + e, "style": "gruff" + e,
                             "addresses": {"\u82b1\u5b50" + e: "girl" + e}}],
             "style": {"honorifics": "keep" + e, "tone": "light" + e, "rules": ["no puns" + e],
                       "lettering": {"thought": {"font": "Bangers", "italic": True}}}}
    defaults = {"schema": 1, "kind": "series_defaults", "key": "lanternquay", "series": SERIES + e,
                "updated": "2026-12-01" + e, "settings": {"erase_mode": "fill" + e}, "reading_direction": "ltr" + e,
                "areas": []}
    return {"schema": 2, "books": [{"cache": cache, "annotations": 0, "sheet": 0, "defaults": 0}],
            "annotations": [marks], "sheets": [sheet], "defaults": [defaults]}


@pytest.mark.parametrize("replace", [False, True])
def test_every_string_an_import_brings_loses_its_format_characters_and_keeps_the_joiners(tmp_path, replace):
    laptop = _stores(tmp_path / "laptop")
    opened = backup.open_export(_sealed(tmp_path, _evil_bundle()), PASSPHRASE)
    (held,) = opened.held
    assert (held.book, held.language, held.sheet, held.defaults) == (VOL1, "English", SERIES, SERIES)
    result = backup.apply_import(laptop, opened, replace=replace)
    assert (result.annotations_added, result.sheets_added, result.defaults_added, result.fonts_left_out) == (1, 1, 1, 0)
    written = {path: store_json(path) for folder in _folders(laptop) for path in folder.glob("*.json")}
    assert len(written) == 4  # the cache, the page information, the sheet, the series' defaults
    for path, data in written.items():
        for s in _strings(data):
            assert not set(s) & set(EVIL), (path.name, ascii(s))
    cache = laptop.cache.open(VOL1, MODEL)
    assert (cache.model, cache.language) == (MODEL, "English")
    assert cache.details == {"title": "Lantern", "volume": "1", "author": "Someone", "publisher": "Press",
                             "isbn": "978-4-06-123456-7"}
    first, second = cache.pages[0].bubbles
    assert first.text == f"Hi\nthere\t{HINDI}" and first.note == "a pun\nhere" and first.flags == ["small"]
    assert second.text == f"{FAMILY} {BENGALI}"  # the joiners Hindi, Bengali and an emoji sequence need stay
    (ring,) = cache.lines.rings
    assert {name: {d: (e.text, e.edited) for d, e in entries.items()} for name, entries in ring.scopes.items()} == {
        f"{MODEL}|English": {"d" * 32: ("Kept line\ntwo", False), "e" * 32: (BENGALI, True)}}
    marks = laptop.annotations.open(VOL1)
    notes = marks.page(FP_A, 0.71).notes
    assert [(n.speaker, n.kind, n.note, n.style.font, n.style.colour) for n in notes] == [
        ("Hanako", "shout", "who", "Comic Neue", "#ff0000"), (speakers.WOMAN, "", "", "", "")]
    assert marks.settings == {"erase_mode": "classic"} and marks.reading_direction == "rtl"
    sheet = laptop.sheets.open(SERIES, "English")
    (character,) = sheet.characters
    assert (character.name, character.rendering, character.pronoun, character.addresses) == (
        "\u706f\u53f0\u5b88", "the Keeper", "\u308f\u3057", {"\u82b1\u5b50": "girl"})
    assert sheet.get("\u82b1\u5b50").note == "the heroine" and sheet.not_names == ["\u6e2f"]
    assert (sheet.style.tone, sheet.style.rules) == ("light", ["no puns"])
    defaults = laptop.annotations.series.open(SERIES)
    assert (defaults.series, defaults.settings, defaults.reading_direction) == (SERIES, {"erase_mode": "fill"}, "ltr")


def test_half_a_character_in_one_book_no_longer_stops_an_import_halfway(tmp_path):
    """A lone surrogate cannot be written to a file: it once broke the save of the second book after the first was
    written. Now it is dropped like any format character, and both books are imported."""
    second = {**CACHE, "book": VOL2, "pages": [{"fp": FP_B, "aspect": 0.71, "seq": 0, "bubbles": [
        {"box": list(BOX_1), "text": "Broken \ud800half"}]}]}
    payload = {"schema": 2, "books": [{"cache": CACHE}, {"cache": second}], "annotations": [], "sheets": []}
    laptop = _stores(tmp_path / "laptop")
    old_export.import_cache(laptop, _sealed(tmp_path, payload), PASSPHRASE)
    assert sorted(b["book"] for b in laptop.cache.list()) == [VOL1, VOL2]
    assert laptop.cache.open(VOL2, MODEL).pages[0].bubbles[0].text == "Broken half"


# ------------------------------------------------------------------ a bubble larger than any: refused, nothing written
def _bubble(**fields) -> dict:
    return {"box": list(BOX_1), "text": "Theirs", **fields}


@pytest.mark.parametrize("bubble", [
    pytest.param(_bubble(text="x" * (backup.MAX_TEXT + 1)), id="text-too-long"),
    pytest.param(_bubble(text=["x" * (backup.MAX_TEXT + 1)]), id="text-a-list-too-long"),
    pytest.param(_bubble(note="x" * (backup.MAX_TEXT + 1)), id="note-too-long"),
    pytest.param(_bubble(poly=[[0.1, 0.1]] * (backup.MAX_POINTS + 1)), id="outline-too-long"),
    pytest.param(_bubble(flags=["small"] * (backup.MAX_FLAGS + 1)), id="too-many-marks"),
    pytest.param(_bubble(flags="s" * (backup.MAX_FLAGS + 1)), id="marks-a-long-string"),
    pytest.param(_bubble(flags=["s" * (backup.MAX_NAME + 1)]), id="a-mark-too-long"),
])
def test_a_bubble_larger_than_any_the_program_makes_is_refused_and_nothing_is_written(tmp_path, bubble):
    laptop = _stores(tmp_path / "laptop")
    cache = laptop.cache.open(VOL1, MODEL)
    cache.add(CachedPage(FP_A, 0.71, [CachedBubble(box=BOX_1, text="Mine", edited=True)]))
    cache.save()
    before = _files(*_folders(laptop))
    theirs = {**CACHE, "pages": [{"fp": FP_A, "aspect": 0.71, "seq": 0, "bubbles": [bubble]}]}
    for payload in (theirs, {"schema": 2, "books": [{"cache": theirs}], "annotations": [], "sheets": []}):
        for replace in (False, True):
            with pytest.raises(backup.TooLarge, match="nothing was imported"):
                old_export.import_cache(laptop, _sealed(tmp_path, payload), PASSPHRASE, replace=replace)
            assert _files(*_folders(laptop)) == before
    at_the_caps = _bubble(text="x" * backup.MAX_TEXT, note="y" * backup.MAX_TEXT,
                          poly=[[0.1, 0.1]] * backup.MAX_POINTS, flags=["s" * backup.MAX_NAME] * backup.MAX_FLAGS)
    at_most = {**CACHE, "pages": [{**theirs["pages"][0], "bubbles": [at_the_caps]}]}
    old_export.import_cache(laptop, _sealed(tmp_path, at_most), PASSPHRASE, replace=True)
    assert laptop.cache.open(VOL1, MODEL).pages[0].bubbles[0].text == "x" * backup.MAX_TEXT


def test_an_export_of_a_bubble_its_import_would_refuse_is_refused(tmp_path, monkeypatch):
    home = _stores(tmp_path / "home")
    cache = home.cache.open(VOL1, MODEL)
    cache.add(CachedPage(FP_A, 0.71, [CachedBubble(box=BOX_1, text="Twelve chars")]))
    cache.save()
    out = tmp_path / "x.stcache"
    monkeypatch.setattr(backup, "MAX_TEXT", 11)
    with pytest.raises(backup.TooLarge, match="cannot be exported"):
        old_export.export_books(home, [(VOL1, "English")], out, PASSPHRASE)
    assert not out.exists()
    monkeypatch.setattr(backup, "MAX_TEXT", 12)
    assert old_export.export_books(home, [(VOL1, "English")], out, PASSPHRASE).pages == 1


def test_a_number_that_is_not_finite_in_the_short_lines_is_refused(tmp_path):
    memo = {"v": 1, "rings": [{"key": "c" * 64, "scopes": {"m|English": {"d" * 32: ["Line", float("nan")]}}}]}
    laptop = _stores(tmp_path / "laptop")
    with pytest.raises(backup.BackupError, match="damaged"):
        old_export.import_cache(laptop, _sealed(tmp_path, {**CACHE, "lines": memo}), PASSPHRASE)
    assert _files(*_folders(laptop)) == {}


# ------------------------------------------------------------------ clean content: exactly as it was exported
def _body(data: dict) -> dict:
    return {k: v for k, v in data.items() if k not in ("updated", "created")}


def _without_origin(data: dict) -> dict:
    """A cache file's JSON without where its lines came from (`CachedBubble.origin`: "backup" for every line an
    import of an earlier export brought), the rest as it is."""
    for page in data.get("pages", []):
        for bubble in page.get("bubbles", []):
            bubble.pop("origin", None)
    return data


def test_a_file_of_clean_content_imports_exactly_as_it_was_exported(tmp_path):
    """Everything the program itself writes - Japanese, Hindi and Bengali with their joiners, an emoji sequence, a
    speaker's private-use key, line breaks and tabs, a part set larger, the short lines kept for reuse, the fonts by
    family name, a full-width space - comes through the import as it was: the files written equal the files exported
    (their dates aside)."""
    home, laptop = _stores(tmp_path / "home"), _stores(tmp_path / "laptop")
    cache = home.cache.open(VOL1, MODEL)
    cache.add(CachedPage(FP_A, 0.71, [
        CachedBubble(box=BOX_1, text="HELLO there,\nHanako!\tReally.", large=(0, 5, 1.6), flags=["small"],
                     note="a pun on her name", edited=True),
        CachedBubble(box=BOX_2, text=f"{BENGALI} {HINDI} {FAMILY}\u3000\u2764\ufe0f", poly=[(0.5, 0.5), (0.7, 0.5),
                                                                                           (0.6, 0.6)], angle=12.5)]))
    cache.lines.put(f"{MODEL}|English", "\u3053\u3093\u306b\u3061\u306f", "Hello\nthere")
    cache.set_details(title="\u79d8\u5bc6\u306e\u672c", volume="1", isbn="978-4-06-123456-7")
    cache.save()
    marks = home.annotations.open(VOL1)
    marks.page(FP_A, 0.71).set_note(BOX_1, speaker=speakers.WOMAN, kind="shout", note="who is addressed",
                                    style=RegionStyle(font="\uff2d\uff33 \u30b4\u30b7\u30c3\u30af", bold=True))
    marks.page(FP_A, 0.71).set_note(BOX_2, speaker="Hanako", style=RegionStyle(font="Comic Neue", size=24))
    marks.set_settings({"text_scale": 1.2, "erase_mode": "classic"})
    marks.save()
    sheet = home.sheets.open(SERIES, "English")
    sheet.set("\u82b1\u5b50", "Hanako", "the heroine")
    sheet.set_character(CharacterSheet(name="\u706f\u53f0\u5b88", rendering="the Keeper", pronoun="\u308f\u3057",
                                       addresses={"\u82b1\u5b50": "kid"}))
    sheet.style.font = "Noto Sans JP"
    sheet.style.lettering = {"thought": LetteringStyle("Comic Neue", italic=True), "sfx": LetteringStyle("Bangers")}
    sheet.save()
    defaults = home.annotations.series.open(SERIES)
    defaults.settings, defaults.reading_direction = {"text_scale": 1.1}, "ltr"
    defaults.save()
    out = tmp_path / "x.stcache"
    old_export.export_books(home, [(VOL1, "English")], out, PASSPHRASE)
    result = backup.apply_import(laptop, backup.open_export(out, PASSPHRASE), replace=True)
    assert (result.annotations_added, result.sheets_added, result.defaults_added, result.fonts_left_out) == (1, 1, 1, 0)
    for there, here in ((home.cache.path_for(VOL1), laptop.cache.path_for(VOL1)),
                        (home.annotations.path_for(VOL1), laptop.annotations.path_for(VOL1)),
                        (home.sheets.path_for(SERIES), laptop.sheets.path_for(SERIES)),
                        (home.annotations.series.path_for(SERIES), laptop.annotations.series.path_for(SERIES))):
        assert here.name == there.name
        assert _body(_without_origin(store_json(here))) == _body(store_json(there)), here.name
    brought = laptop.cache.open(VOL1, MODEL).pages[0].bubbles
    assert {b.origin for b in brought} == {"backup"}  # (where the lines came from: an import of such a file)
    assert brought[0].large == (0, 5, 1.6) and brought[1].text == f"{BENGALI} {HINDI} {FAMILY}\u3000\u2764\ufe0f"
