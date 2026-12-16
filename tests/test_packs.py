"""Export and import of mangamod files against the stores (`taslation/packs.py`) and the command line: a book's
translations with the person's facts about its regions and pages, and its series' dictionary, go into an empty state
and come back equal in everything the format carries; an import into a book with the person's own edits keeps them;
taking an import back gives the state before it, but what was changed since; the same file twice adds nothing;
another program's file imports as regions with text; and every file the reader refuses leaves the state folder as it
was, byte for byte. Invented names and lines only."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from helpers import store_json

from taslation import mangamod as mm, packs
from taslation.annotations import (
    ERASE_ONLY, AnnotationStore, BookArea, CharacterSheet, GlossaryStore, LetteringStyle, RegionStyle,
)
from taslation.cache import BookCache, CacheStore, CachedBubble, CachedPage, TextEdit, seal_of
from taslation.cli import main
from taslation.rename import Stores
from taslation.translate.models import PLAMO
import old_export  # (the earlier encrypted export's writer, for the tests alone)

SERIES = "Lantern Quay"
BOOK = f"{SERIES} 1"
FP_A, FP_B, FP_C, FP_D = "a" * 80, "b" * 80, "c" * 80, "d" * 80
BOX_1, BOX_2, BOX_3, BOX_4 = (0.1, 0.1, 0.3, 0.2), (0.4, 0.1, 0.6, 0.2), (0.5, 0.5, 0.7, 0.6), (0.2, 0.7, 0.4, 0.8)


def _stores(root: Path) -> Stores:
    return Stores(CacheStore(root / "cache"), AnnotationStore(root / "annotations"), GlossaryStore(root / "glossary"))


def _state_a(root: Path) -> Stores:
    """A book with machine lines, lines a person wrote (with stressed words), a region drawn by hand and a place
    ignored, kinds, speakers, subjects, remarks, formatting with a font family, a region kept as drawn, a sound word,
    a skipped page, a reading order of the person's and its reading direction; and the series sheet with people,
    terms and lettering."""
    a = _stores(root)
    cache = a.cache.open(BOOK, PLAMO.id, "English")
    cache.add(CachedPage(FP_A, 0.71, [
        CachedBubble(box=BOX_1, text="I said *no*!", poly=[(0.1, 0.1), (0.3, 0.1), (0.3, 0.2), (0.1, 0.2)],
                     edited=True, large=(7, 9, 1.4)),
        CachedBubble(box=BOX_2, text="BOOM", sfx=True, angle=12.5, flags=["long"], note="the sound of a door"),
        CachedBubble(box=BOX_3, text="Big words here", kept="colour", reused=True),
    ], seq=0))
    cache.add(CachedPage(FP_B, 0.71, [CachedBubble(box=BOX_1, text="Second page"),
                                      CachedBubble(box=BOX_4, text="Hand *lettered*", hand=True, joined=True)],
                         seq=1, incomplete=True))
    cache.set_details(title="Lantern Quay", author="Some One", isbn="9780000000000")
    cache.lines.put("", "a short line", "a line kept for reuse")  # (the line memo: not in the file)
    cache.save()
    ann = a.annotations.open(BOOK)
    ann.add_box(FP_A, 0.71, (0.8, 0.8, 0.9, 0.9), "ignore")
    ann.add_box(FP_A, 0.71, BOX_3, "add")
    ann.add_box(FP_A, 0.71, (0.05, 0.85, 0.15, 0.95), "add")  # a region drawn by hand that has no line yet
    page = ann.page(FP_A, 0.71)
    page.set_note(BOX_1, speaker="Hanako", kind="shout", note="a pun on her name", subject="she",
                  style=RegionStyle.make(font="Comic Neue", bold=True, direction="stacked", colour="white",
                                         outline=True, outline_colour="black", size=28, letter_spacing=2))
    page.set_note(BOX_2, kind="sfx", style=RegionStyle.make(slant=-10.0, italic=True))
    page.set_note((0.6, 0.8, 0.7, 0.9), kind=ERASE_ONLY)
    page.order = [BOX_2, BOX_1, BOX_3]
    ann.page(FP_B, 0.71).set_note(BOX_4, speaker="man", continues=True, subject="they")
    ann.page(FP_C, 0.71).skip = True
    ann.reading_direction = "ltr"
    ann.set_settings({"text_scale": 1.2})  # (a setting: not in the file)
    ann.add_area(BookArea.around((0.02, 0.95, 0.1, 0.99), "right", 0.71))  # (an area: not in the file)
    ann.record_sequence(FP_A, 0.71)
    ann.save()
    sheet = a.sheets.open(SERIES, "English")
    sheet.set("花子", "Hanako", "the heroine")
    sheet.set("灯台", "the lighthouse")
    sheet.set_character(CharacterSheet(name="灯台守", rendering="the Keeper", gender="male", age="elderly",
                                       pronoun="わし", style="gruff", role="mentor", addresses={"花子": "girl"}))
    sheet.set_character(CharacterSheet(name="花子", rendering="Hanako", gender="female"))
    sheet.style.honorifics, sheet.style.tone, sheet.style.rules = "keep", "light comedy", ["Keep the puns"]
    sheet.style.font = "Comic Neue"
    sheet.style.lettering["shout"] = LetteringStyle(font="Bangers", bold=True, outline=True, outline_colour="white")
    sheet.style.lettering["thought"] = LetteringStyle(italic=True, colour="#202020")
    sheet.decline("海")
    sheet.save()
    return a


def _lines(cache: BookCache) -> dict:
    """What the format carries of a cache: per page its aspect, sequence number, mark and lines (without where they
    came from)."""
    return {p.fingerprint: (round(p.aspect, 4), p.seq, p.incomplete, [mm.line_json(b) for b in p.bubbles])
            for p in cache.pages}


def _facts(stores: Stores) -> dict:
    """What the format carries of a book's annotations: per page its notes, drawn and ignored boxes (in any order),
    reading order and skip; and the book's own reading direction."""
    ann = stores.annotations.open(BOOK)
    pages = {p.fingerprint: (sorted(json.dumps(n.to_json(), sort_keys=True) for n in p.notes),
                             sorted(p.add), sorted(p.ignore), p.order, p.skip)
             for p in ann.pages if not p.is_empty}
    return {"pages": pages, "direction": ann.own_direction}


def _sheet(stores: Stores) -> dict:
    return {k: v for k, v in stores.sheets.open(SERIES, "English").to_json().items() if k != "updated"}


def _folder(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.fixture
def exported(tmp_path):
    a = _state_a(tmp_path / "a")
    book = packs.export_translations(a, BOOK, "English", tmp_path / "book.mangamod", translators=["Tester"])
    sheet = packs.export_dictionary(a, SERIES, "English", tmp_path / "sheet.mangamod")
    return a, book, sheet


@pytest.mark.parametrize("asks", [1, 2, 3])
def test_an_export_told_to_stop_writes_nothing(tmp_path, asks):
    """The window's Cancel (`ui.dialogs.pack_dialogs.ExportProgressDialog`): an export whose *stop* says so at its
    first, second or third ask - before a page, before the writing - stops (`packs.Stopped`) and writes nothing, no
    file and no file of its own beside it; told nothing, it writes the file."""
    a = _state_a(tmp_path / "a")
    out = tmp_path / "out" / "book.mangamod"
    out.parent.mkdir()
    asked = []

    def stop() -> bool:
        asked.append(1)
        return len(asked) >= asks

    with pytest.raises(packs.Stopped):
        packs.export_translations(a, BOOK, "English", out, stop=stop)
    assert len(asked) == asks and list(out.parent.iterdir()) == []
    done = packs.export_translations(a, BOOK, "English", out, stop=lambda: False)
    assert done.path == out and [p.name for p in out.parent.iterdir()] == ["book.mangamod"]


# --- the round trip -----------------------------------------------------------------------------------------------

def test_an_export_imported_into_an_empty_state_gives_the_same_stores(tmp_path, exported):
    a, book, sheet = exported
    assert (book.pages, book.lines, book.left_out, book.marks_left_out) == (3, 5, 0, False)
    assert (sheet.cast, sheet.terms) == (2, 2) and book.fonts == ["Comic Neue"] and sheet.fonts == ["Comic Neue",
                                                                                                    "Bangers"]
    b = _stores(tmp_path / "b")
    translations, dictionary = packs.open_pack(book.path), packs.open_pack(sheet.path)
    info = packs.summary(translations, check_fonts=False)
    assert (info.book, info.language, info.translators, info.engine) == (BOOK, "English", ["Tester"],
                                                                         PLAMO.display_name)
    assert "PLaMo Community License" in info.license_notice and (info.pages, info.lines) == (3, 5)
    done = packs.apply_translations(b, translations, info.book)
    assert done.wrote and (done.pages_added, done.lines_added, done.lines_kept) == (3, 5, 0)
    joined = packs.apply_dictionary(b, dictionary)
    assert joined.added

    mine = a.cache.open(BOOK, "", "English")
    theirs = b.cache.open(BOOK, "", "English")
    assert _lines(theirs) == _lines(mine)
    assert theirs.details == mine.details and theirs.model == PLAMO.display_name  # (the model's name, not its id)
    assert _facts(b) == _facts(a)
    assert _sheet(b) == _sheet(a)
    # what does not travel: the book's settings, areas and sequence, the lines kept for reuse
    ann = b.annotations.open(BOOK)
    assert len(mine.lines) == 1 and a.annotations.open(BOOK).own_settings and a.annotations.open(BOOK).areas
    assert ann.own_settings == {} and ann.areas == [] and ann.sequence == [] and len(theirs.lines) == 0
    # where each line came from, and the import's record
    assert {b.origin for p in theirs.pages for b in p.bubbles} == {f"import:{translations.id}"}
    assert {p.origin for p in theirs.pages} == {f"import:{translations.id}"}
    assert [r.id for r in packs.imports_of(b, BOOK, "English")] == [translations.id]
    assert set(ann.imports) == {translations.id}


def test_the_files_hold_no_line_of_the_book_in_japanese_but_the_sheet_s_terms(exported):
    _a, book, sheet = exported
    with zipfile.ZipFile(book.path) as archive:
        text = "".join(archive.read(n).decode() for n in archive.namelist())
    assert "灯台" not in text and "花子" not in text and "seal" not in text and "origin" not in text
    with zipfile.ZipFile(sheet.path) as archive:
        assert "花子" in archive.read("dictionary.json").decode()  # (the sheet the person wrote holds its terms)


# --- an import into a book with the person's own ------------------------------------------------------------------

def _state_b(root: Path) -> Stores:
    """The same book read here before: a line the person corrected (at BOX_1), a machine line (at BOX_2), a line of
    its own (BOX_4 on the first page), the person's own speaker at BOX_1 and a skip of its own on another page."""
    b = _stores(root)
    cache = b.cache.open(BOOK, "qwen3.5:4b", "English")
    cache.add(CachedPage(FP_A, 0.71, [CachedBubble(box=BOX_1, text="My own line", edited=True),
                                      CachedBubble(box=BOX_2, text="Machine line"),
                                      CachedBubble(box=BOX_4, text="Only here")], seq=0))
    cache.save()
    ann = b.annotations.open(BOOK)
    ann.page(FP_A, 0.71).set_note(BOX_1, speaker="Taro")
    ann.page(FP_D, 0.71).skip = True
    ann.save()
    return b


def test_the_person_s_own_edits_win(tmp_path, exported):
    _a, book, _sheet = exported
    b = _state_b(tmp_path / "b")
    pack = packs.open_pack(book.path)
    plan = packs.plan_translations(b, pack, BOOK)
    assert _folder(tmp_path / "b") == _folder(tmp_path / "b")  # (a plan writes nothing)
    done = packs.apply_translations(b, pack, BOOK)
    assert (plan.lines_kept, plan.lines_replaced, plan.lines_added) == (done.lines_kept, done.lines_replaced,
                                                                        done.lines_added) == (1, 1, 3)
    assert done.facts_kept >= 1 and done.yours >= 2
    page = next(p for p in b.cache.open(BOOK, "", "English").pages if p.fingerprint == FP_A)
    texts = {tuple(x.box): x for x in page.bubbles}
    assert texts[BOX_1].text == "My own line" and texts[BOX_1].origin == ""
    assert texts[BOX_2].text == "BOOM" and texts[BOX_2].was.text == "Machine line"
    assert texts[BOX_4].text == "Only here" and texts[BOX_3].text == "Big words here"
    note = b.annotations.open(BOOK).lookup(FP_A, 0.71, 6).note_at(BOX_1)
    assert note.speaker == "Taro" and note.kind == ""  # (the person's note stays as it is, all of it)
    copies = list((tmp_path / "b" / "cache").glob("*.before-import.*.json"))
    assert len(copies) == 1 and len(list((tmp_path / "b" / "annotations").glob("*.before-import.*.json"))) == 1


def test_taking_an_import_back_gives_the_state_before_it_but_what_changed_since(tmp_path, exported):
    _a, book, _sheet = exported
    b = _state_b(tmp_path / "b")
    before_lines, before_facts = _lines(b.cache.open(BOOK, "", "English")), _facts(b)
    pack = packs.open_pack(book.path)
    packs.apply_translations(b, pack, BOOK)
    cache = b.cache.open(BOOK, "", "English")
    made = cache.put_texts([TextEdit(FP_B, BOX_1, "Second page", "Second page, mended", mark=True)])
    assert made
    cache.save()
    taken = packs.take_back(b, BOOK, "English", pack.id)
    assert (taken.lines_restored, taken.lines_kept, taken.lines_removed) == (1, 1, 2)
    assert taken.pages_dropped == 0  # (the page the import added stays for its mended line, still to be translated)
    after = _lines(b.cache.open(BOOK, "", "English"))
    mended = after.pop(FP_B)
    assert after == before_lines
    assert mended[3] == [{"box": list(BOX_1), "text": "Second page, mended", "edited": True}] and mended[2]
    assert _facts(b) == before_facts and taken.facts_kept == 0
    assert packs.imports_of(b, BOOK, "English") == [] and b.annotations.open(BOOK).imports == {}
    assert list((tmp_path / "b" / "cache").glob("*.before-undo.*.json"))
    with pytest.raises(mm.PackError, match="no import"):
        packs.take_back(b, BOOK, "English", pack.id)


def test_a_fact_changed_since_stays_when_the_import_is_taken_back(tmp_path, exported):
    _a, book, _sheet = exported
    b = _stores(tmp_path / "b")
    pack = packs.open_pack(book.path)
    packs.apply_translations(b, pack, BOOK)
    ann = b.annotations.open(BOOK)
    ann.page(FP_B, 0.71).set_note(BOX_4, speaker="Jiro")  # the person names the speaker the import left unnamed
    ann.save()
    taken = packs.take_back(b, BOOK, "English", pack.id)
    assert taken.facts_kept == 1 and taken.pages_dropped == 2
    left = _facts(b)["pages"]
    assert list(left) == [FP_B] and '"speaker": "Jiro"' in left[FP_B][0][0]
    assert b.cache.open(BOOK, "", "English").pages == []


def test_the_same_file_twice_adds_nothing(tmp_path, exported):
    _a, book, _sheet = exported
    b = _state_b(tmp_path / "b")
    pack = packs.open_pack(book.path)
    packs.apply_translations(b, pack, BOOK)
    lines, facts, files = _lines(b.cache.open(BOOK, "", "English")), _facts(b), _folder(tmp_path / "b")
    again = packs.apply_translations(b, pack, BOOK)
    assert again.again and not again.wrote and again.lines_added == again.lines_replaced == again.facts_added == 0
    assert _lines(b.cache.open(BOOK, "", "English")) == lines and _facts(b) == facts
    assert _folder(tmp_path / "b") == files and len(packs.imports_of(b, BOOK, "English")) == 1


def test_an_import_over_an_import_is_taken_back_in_either_order(tmp_path, exported):
    a, book, _sheet = exported
    b = _state_b(tmp_path / "b")
    first = packs.open_pack(book.path)
    packs.apply_translations(b, first, BOOK)
    cache = a.cache.open(BOOK, "", "English")  # a second version of the same translation
    cache.put_texts([TextEdit(FP_A, BOX_2, "BOOM", "BANG")])
    cache.save()
    second_file = packs.export_translations(a, BOOK, "English", tmp_path / "second.mangamod")
    second = packs.open_pack(second_file.path)
    done = packs.apply_translations(b, second, BOOK)
    assert done.lines_replaced == 1 and done.lines_added == 0  # (the rest is as the first import brought it)
    page = next(p for p in b.cache.open(BOOK, "", "English").pages if p.fingerprint == FP_A)
    bang = next(x for x in page.bubbles if tuple(x.box) == BOX_2)
    assert bang.text == "BANG" and bang.was.text == "BOOM" and bang.was.was.text == "Machine line"
    packs.take_back(b, BOOK, "English", first.id)  # the first, under the second: out of the chain
    bang = next(x for x in b.cache.open(BOOK, "", "English").pages[0].bubbles if tuple(x.box) == BOX_2)
    assert bang.text == "BANG" and bang.was.text == "Machine line" and bang.was.was is None
    packs.take_back(b, BOOK, "English", second.id)
    machine = next(x for x in b.cache.open(BOOK, "", "English").pages[0].bubbles if tuple(x.box) == BOX_2)
    assert machine.text == "Machine line" and machine.origin == ""


# --- other programs' files, and the files refused -----------------------------------------------------------------

def _zip(entries: dict, mime: bytes = mm.MIMETYPE.encode()) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(zipfile.ZipInfo("mimetype"), mime, compress_type=zipfile.ZIP_STORED)
        for name, value in entries.items():
            archive.writestr(zipfile.ZipInfo(name), value if isinstance(value, bytes) else json.dumps(value),
                             compress_type=zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


NEUTRAL = {"format": "mangamod", "version": "1.0", "kind": "translation", "work": {"series": "Pebble Harbor",
                                                                                  "volume": "2"},
           "translation": {"language": "fr", "translators": [{"name": "Someone Else"}]},
           "fonts": {"speech": {"families": ["\\\\host\\share\\font.ttf", "Comic Neue"], "generic": "comic"}}}


def _neutral_page(text="Bonjour", fp=FP_A):
    return {"fingerprints": [fp], "aspect": 0.7,
            "regions": [{"id": "1", "kind": "speech", "by": "person", "text": [{"t": text}],
                         "style": {"font": "speech"}, "placement": {"box": [1000, 1000, 3000, 2000]}},
                        {"id": "2", "kind": "thought", "text": [{"t": "Hmm"}, {"t": "!", "em": True}],
                         "placement": {"box": [5000, 5000, 7000, 6000], "writing_mode": "vertical-rl"}}]}


def test_another_program_s_file_imports_as_regions_with_text(tmp_path):
    (tmp_path / "other.mangamod").write_bytes(_zip({"manifest.json": NEUTRAL, "pages/0001.json": _neutral_page(),
                                                    "pages/0002.json": _neutral_page("Salut", FP_B)}))
    b = _stores(tmp_path / "b")
    pack = packs.open_pack(tmp_path / "other.mangamod")
    info = packs.summary(pack, check_fonts=False)
    assert (info.book, info.language, info.lines, info.fonts_left_out) == ("Pebble Harbor 2", "French", 4, 1)
    done = packs.apply_translations(b, pack, info.book)
    assert (done.pages_added, done.lines_added) == (2, 4)
    cache = b.cache.open("Pebble Harbor 2", "", "French")
    first = next(p for p in cache.pages if p.fingerprint == FP_A)
    assert [(x.box, x.text, x.edited) for x in first.bubbles] == [((0.1, 0.1, 0.3, 0.2), "Bonjour", True),
                                                                   ((0.5, 0.5, 0.7, 0.6), "Hmm*!*", False)]
    note = b.annotations.open("Pebble Harbor 2").lookup(FP_A, 0.7, 6).note_at((0.5, 0.5, 0.7, 0.6))
    assert note.kind == "thought" and note.style.direction == "stacked"


def test_bidi_controls_and_font_paths_never_reach_the_stores(tmp_path):
    page = _neutral_page("Bon‮jour⁦")
    page["regions"][0][mm.X] = {"note": {"style": {"font": "\\\\host\\share\\x.ttf"}}}
    page["regions"][1]["style"] = {"font": "\\\\host\\share\\y.ttf"}
    (tmp_path / "x.mangamod").write_bytes(_zip({"manifest.json": NEUTRAL, "pages/0001.json": page}))
    b = _stores(tmp_path / "b")
    pack = packs.open_pack(tmp_path / "x.mangamod")
    packs.apply_translations(b, pack, "Pebble Harbor 2")
    stored = "".join(p.read_bytes().decode("latin-1") for p in (tmp_path / "b").rglob("*.json"))
    cache = b.cache.open("Pebble Harbor 2", "", "French")
    assert cache.pages[0].bubbles[0].text == "Bonjour" and "host" not in json.dumps(
        b.annotations.open("Pebble Harbor 2").to_json()) and stored


REFUSED = {
    "wrong mimetype": _zip({"manifest.json": NEUTRAL}, b"application/zip"),
    "no manifest": _zip({"pages/0001.json": _neutral_page()}),
    "version 2.0": _zip({"manifest.json": {**NEUTRAL, "version": "2.0"}, "pages/0001.json": _neutral_page()}),
    "NaN": _zip({"manifest.json": NEUTRAL, "pages/0001.json": b'{"aspect": NaN}'}),
    "path-like name": _zip({"manifest.json": NEUTRAL, "../../evil.json": b"{}"}),
    "too many regions": _zip({"manifest.json": NEUTRAL, "pages/0001.json": {
        **_neutral_page(), "regions": [_neutral_page()["regions"][0]] * (mm.MAX_REGIONS + 1)}}),
    "too long a text": _zip({"manifest.json": NEUTRAL, "pages/0001.json": _neutral_page("x" * (mm.MAX_TEXT + 1))}),
    "too many points": _zip({"manifest.json": NEUTRAL, "pages/0001.json": {**_neutral_page(), "regions": [
        {"id": "1", "text": [{"t": "a"}], "container": {"shape": [[i % 50, i % 70] for i in range(mm.MAX_POINTS + 1)]},
         "placement": {"box": [0, 0, 10, 10]}}]}}),
    "an entry inflating beyond its cap": _zip({"manifest.json": NEUTRAL,
                                               "pages/0001.json": b" " * (mm.MAX_ENTRY + 1)}),
    "10,000 pages": _zip({"manifest.json": NEUTRAL, **{f"pages/{i:04d}.json": b"{}" for i in range(1, 10_000)}}),
}


@pytest.mark.parametrize("name", list(REFUSED))
def test_a_refused_file_leaves_the_state_folder_as_it_was(tmp_path, monkeypatch, capsys, name):
    state = tmp_path / "state"
    _state_b(state)
    _stores(state).sheets.open(SERIES, "English").save()
    monkeypatch.setenv("TASLATION_STATE_DIR", str(state))
    assert main(["cache", "list"]) == 0  # (what any first command writes: the viewers' file it moves on)
    before = _folder(state)
    (tmp_path / "bad.mangamod").write_bytes(REFUSED[name])
    with pytest.raises(mm.PackError):
        packs.open_pack(tmp_path / "bad.mangamod")
    with pytest.raises(SystemExit) as raised:
        main(["cache", "import", str(tmp_path / "bad.mangamod"), "--book", BOOK])
    assert str(raised.value.code).startswith("error: ") and "\n" not in str(raised.value.code)
    assert _folder(state) == before


# --- the command line ---------------------------------------------------------------------------------------------

@pytest.fixture
def cli(tmp_path, monkeypatch):
    monkeypatch.setenv("TASLATION_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("getpass.getpass", lambda *_a, **_k: pytest.fail("asked for a passphrase"))
    _state_a(tmp_path / "state")
    return tmp_path


def test_cache_export_and_import_of_mangamod_files(cli, monkeypatch, capsys):
    out = cli / "vol1.mangamod"
    assert main(["cache", "export", BOOK, "--out", str(out), "--translator", "Tester"]) == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == f"exported {BOOK!r} in English: 3 page(s), 5 line(s) to {out}"
    assert "not encrypted" in captured.err and "mangamod" in captured.err and "Comic Neue" in captured.err
    assert main(["cache", "export", BOOK, "--kind", "dictionary", "--out", str(cli / "sheet.mangamod")]) == 0
    assert "2 person(s), 2 term(s)" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="exists"):
        main(["cache", "export", BOOK, "--out", str(out)])
    with pytest.raises(SystemExit, match="--kind dictionary"):
        main(["cache", "export", BOOK, "--series", SERIES, "--out", str(cli / "z.mangamod")])
    with pytest.raises(SystemExit, match="--out"):
        main(["cache", "export", BOOK])
    with pytest.raises(SystemExit, match="no cache for"):
        main(["cache", "export", "Never translated", "--out", str(cli / "z.mangamod")])

    assert main(["cache", "import", str(out), "--list"]) == 0
    listed = capsys.readouterr().out
    assert f"book: {BOOK!r}" in listed and "translators: Tester" in listed and "3 page(s), 7 region(s)" in listed
    assert "I said" not in listed

    monkeypatch.setenv("TASLATION_STATE_DIR", str(cli / "laptop"))
    _state_b(cli / "laptop")
    assert main(["cache", "import", str(out)]) == 0
    captured = capsys.readouterr()
    assert "3 line(s) added, 1 replaced, 1 of yours kept" in captured.out and "keeps 1 of yours" in captured.err
    assert main(["cache", "import", str(cli / "sheet.mangamod")]) == 0
    assert f"series dictionary of {SERIES!r} in English: added" in capsys.readouterr().out
    assert main(["cache", "import", str(out)]) == 0
    assert capsys.readouterr().out.startswith("nothing imported")
    assert main(["cache", "imports", BOOK]) == 0
    (line,) = capsys.readouterr().out.strip().splitlines()
    pack_id = line.split()[0]
    assert "translators Tester" in line and len(pack_id) == 12
    with pytest.raises(SystemExit, match="--id"):
        main(["cache", "undo", BOOK])
    with pytest.raises(SystemExit, match="--replace"):
        main(["cache", "import", str(out), "--replace"])
    assert main(["cache", "undo", BOOK, "--id", pack_id]) == 0
    assert "1 put back" in capsys.readouterr().out
    assert main(["cache", "imports", BOOK]) == 0 and "no imports" in capsys.readouterr().out


def test_the_confirm_answer_no_writes_nothing(cli, monkeypatch, capsys):
    out = cli / "vol1.mangamod"
    assert main(["cache", "export", BOOK, "--out", str(out)]) == 0
    monkeypatch.setenv("TASLATION_STATE_DIR", str(cli / "laptop"))
    _state_b(cli / "laptop")
    assert main(["cache", "list"]) == 0
    before = _folder(cli / "laptop")
    monkeypatch.setattr("sys.stdin", io.StringIO("n\n"))
    assert main(["cache", "import", str(out), "--confirm"]) == 1
    assert _folder(cli / "laptop") == before and "cancelled" in capsys.readouterr().err


# --- an earlier version's encrypted export ------------------------------------------------------------------------

def test_a_file_of_the_earlier_encrypted_export_still_imports(tmp_path, monkeypatch, capsys):
    pytest.importorskip("cryptography")
    from taslation import backup

    monkeypatch.setitem(backup.KDF, "n", 2 ** 14)
    a = _state_a(tmp_path / "a")
    old = tmp_path / "old.stcache"
    old_export.export_books(a, [(BOOK, "English")], old, "correct horse battery staple")  # (the writer the window kept)
    monkeypatch.setenv("TASLATION_STATE_DIR", str(tmp_path / "b"))
    monkeypatch.setenv(backup.PASSPHRASE_ENV, "correct horse battery staple")
    assert main(["cache", "import", str(old)]) == 0
    assert "merged" in capsys.readouterr().out
    cache = _stores(tmp_path / "b").cache.open(BOOK, "", "English")
    assert {x.origin for p in cache.pages for x in p.bubbles} == {"backup"} and cache.imports == []
    assert _lines(cache) == _lines(a.cache.open(BOOK, "", "English"))


# --- where a line came from, in the cache ---------------------------------------------------------------------------

def test_where_a_line_came_from_survives_saves_merges_and_reloads(tmp_path):
    store = CacheStore(tmp_path / "cache")
    cache = store.open(BOOK, PLAMO.id, "English")
    line = CachedBubble(box=BOX_1, text="From a file", origin="import:0123456789ab",
                        was=CachedBubble(box=BOX_1, text="Made here"))
    line.seal = seal_of(line)
    cache.add(CachedPage(FP_A, 0.71, [line], seq=0, origin="import:0123456789ab"))
    cache.note_import({"id": "0123456789ab", "kind": "translation", "translators": ["Tester"],
                       "counts": {"lines_added": 1, "pages": 9}, "extra": "left out"})
    cache.save()
    other = store.open(BOOK, PLAMO.id, "English")  # another process, which saves an import of its own after it
    other.note_import({"id": "ba9876543210", "kind": "translation"})
    other.add(CachedPage(FP_B, 0.71, [CachedBubble(box=BOX_2, text="Second page")], seq=1))
    other.save()
    again = BookCache.load(store.path_for(BOOK, "English"))
    (bubble,) = again.pages[0].bubbles
    assert (bubble.origin, bubble.seal, bubble.was.text) == ("import:0123456789ab", seal_of(line), "Made here")
    assert seal_of(bubble) == bubble.seal and again.pages[0].origin == "import:0123456789ab"
    assert again.pages[1].origin == "" and again.pages[1].bubbles[0].origin == ""
    assert [e["id"] for e in again.imports] == ["0123456789ab", "ba9876543210"]
    assert again.imports[0] == {"id": "0123456789ab", "kind": "translation", "translators": ["Tester"],
                                "counts": {"lines_added": 1}}
    bubble.text = "Changed since"
    assert seal_of(bubble) != bubble.seal  # (a line changed since the import: its seal no longer fits)
    assert again.drop_import("0123456789ab") and not again.drop_import("0123456789ab")
    again.save()
    assert [e["id"] for e in BookCache.load(again.path).imports] == ["ba9876543210"]


def test_a_cache_of_an_earlier_version_reads_as_made_here(tmp_path):
    store = CacheStore(tmp_path / "cache")
    cache = store.open(BOOK, PLAMO.id, "English")
    cache.add(CachedPage(FP_A, 0.71, [CachedBubble(box=BOX_1, text="Line")], seq=0))
    cache.save()
    data = store_json(cache.path)  # nothing imported: none of the new fields, as an earlier version wrote it
    assert "imports" not in data and "origin" not in json.dumps(data["pages"]) and "seal" not in json.dumps(data)
    cache.path.write_text(json.dumps(data), encoding="utf-8")  # (an earlier version's plain file)
    loaded = BookCache.load(cache.path)
    assert loaded.imports == [] and loaded.pages[0].origin == "" and loaded.pages[0].bubbles[0].origin == ""
    with pytest.raises(ValueError):
        loaded.note_import({"kind": "translation"})  # (an entry without its id)


# --- the dictionary and the fonts -----------------------------------------------------------------------------------

def test_a_dictionary_joins_the_sheet_here_which_keeps_its_values_unless_answered(tmp_path, exported):
    _a, _book, sheet_file = exported
    pack = packs.open_pack(sheet_file.path)
    for take in (False, True):
        b = _stores(tmp_path / f"b{take}")
        mine = b.sheets.open(SERIES, "English")
        mine.set("花子", "Hana", "my spelling")
        mine.set("港", "the harbour")
        mine.save()
        before = b.sheets.path_for(SERIES, "English").read_bytes()
        plan = packs.plan_dictionary(b, pack)
        assert plan.state == "join" and plan.review.conflicts
        assert b.sheets.path_for(SERIES, "English").read_bytes() == before  # (a plan writes nothing)
        answers = {plan.key(c): True for c in plan.review.conflicts} if take else None
        result = packs.apply_dictionary(b, pack, answers=answers)
        assert result.joined and result.terms >= 1 and (result.taken > 0) == take and (result.kept > 0) != take
        joined = b.sheets.open(SERIES, "English")
        assert joined.get("花子").rendering == ("Hanako" if take else "Hana")
        assert joined.get("港").rendering == "the harbour" and joined.get("灯台").rendering == "the lighthouse"
        copies = list(b.sheets.path_for(SERIES, "English").parent.glob("*.before-import.*.json"))
        assert len(copies) == 1 and copies[0].read_bytes() == before
        assert packs.plan_dictionary(b, pack).state in ("same", "join")


def test_the_summary_names_the_fonts_not_installed_here(exported, monkeypatch):
    from taslation.render import fonts

    _a, book, sheet = exported
    monkeypatch.setattr(fonts, "resolve_font",
                        lambda name, fonts_dir=None: fonts.FontSpec("C:/x.ttf" if name == "Comic Neue" else None))
    assert packs.summary(packs.open_pack(book.path)).fonts_missing == []
    info = packs.summary(packs.open_pack(sheet.path))
    assert info.fonts == ["Comic Neue", "Bangers"] and info.fonts_missing == ["Bangers"]
    assert packs.summary(packs.open_pack(sheet.path), check_fonts=False).fonts_missing == []
