"""The Translation bookshelf's export and import of translations and dictionaries (`ui/dialogs/pack_dialogs.py`):
what is said of a file, of what importing it would do and did, of an export and of taking an import back, made by
window-free functions from real files and stores; the words of export and import name what the file holds and what
an import does, nothing else; and the three dialogs on the shared hidden root, never mapped (what each shows, in
English and Japanese, and what it gives back). Invented names and lines only; the stores in scratch folders."""
from __future__ import annotations

import gc
from pathlib import Path

import pytest

from taslation import backup, mangamod as mm, packs
from taslation.annotations import AnnotationStore, CharacterSheet, GlossaryStore
from taslation.cache import CacheStore, CachedBubble, CachedPage
from taslation.i18n import CATALOGS, FEATURE_LANGUAGES, set_language
from taslation.locales.features import store_protection, translation_files
from taslation.rename import Stores
from taslation.translate.models import PLAMO
from taslation.ui.dialogs import pack_dialogs as pd

SERIES = "Lantern Quay"
BOOK = f"{SERIES} 1"
FP_A, FP_B = "a" * 80, "b" * 80
BOX_1, BOX_2 = (0.1, 0.1, 0.3, 0.2), (0.4, 0.1, 0.6, 0.2)
TRANSLATOR = "Kei Aoki"


@pytest.fixture(autouse=True)
def _collected_in_the_main_thread():
    yield
    gc.collect()


def _stores(root: Path) -> Stores:
    return Stores(CacheStore(root / "cache"), AnnotationStore(root / "annotations"), GlossaryStore(root / "glossary"))


def _home(root: Path) -> Stores:
    """A book of two pages and three lines in English, translated by PLaMo, with a speaker noted on its first page;
    its series' dictionary with a person and a term."""
    s = _stores(root)
    cache = s.cache.open(BOOK, PLAMO.id, "English")
    cache.add(CachedPage(FP_A, 0.71, [CachedBubble(box=BOX_1, text="Good morning."),
                                      CachedBubble(box=BOX_2, text="Hm.")], seq=0))
    cache.add(CachedPage(FP_B, 0.71, [CachedBubble(box=BOX_1, text="To the lighthouse!")], seq=1))
    cache.save()
    ann = s.annotations.open(BOOK)
    ann.page(FP_A, 0.71).set_note(BOX_1, speaker="Hanako")
    ann.save()
    sheet = s.sheets.open(SERIES, "English")
    sheet.set("灯台", "the lighthouse")
    sheet.set_character(CharacterSheet(name="花子", rendering="Hanako", gender="female"))
    sheet.save()
    return s


def _files(tmp_path: Path) -> tuple[Stores, Path, Path]:
    """The home stores, the book's translations exported with a translator's name, and its series' dictionary."""
    home = _home(tmp_path / "home")
    packs.export_translations(home, BOOK, "English", tmp_path / "book.mangamod", translators=[TRANSLATOR])
    packs.export_dictionary(home, SERIES, "English", tmp_path / "sheet.mangamod")
    return home, tmp_path / "book.mangamod", tmp_path / "sheet.mangamod"


def _info(path: Path) -> packs.Summary:
    return packs.summary(packs.open_pack(path), check_fonts=False)


# ------------------------------------------------------------------ what is said (no window)
def test_what_a_file_holds_is_said_from_the_file(tmp_path):
    _home_stores, book, sheet = _files(tmp_path)
    info = _info(book)
    assert pd.summary_lines(info, "book.mangamod") == [
        f"Translations of {BOOK} in English: 2 page(s), 3 line(s).", f"Translated by {TRANSLATOR}."]
    assert info.license_notice == mm.license_notice(PLAMO.id) != ""  # (shown apart, as the file's own sentence)
    info = _info(sheet)
    assert pd.summary_lines(info, "sheet.mangamod") == [
        f"The dictionary of the series {SERIES} in English: {info.cast} character(s), {info.terms} term(s)."]
    assert info.cast == 1 and info.terms >= 1
    assert pd.missing_fonts_line(["Bangers", "Comic Neue"]) == (
        "Fonts this file asks for that this computer does not have: Bangers, Comic Neue. The lettering uses another "
        "font until they are installed.")


def test_a_file_that_names_no_book_is_called_by_its_name(tmp_path):
    _home_stores, book, _sheet = _files(tmp_path)
    info = _info(book)
    info.book = info.title = ""
    info.series = ""
    assert pd.the_book(info, "C:/somewhere/some file.mangamod") == "some file"
    assert pd.the_series(info, "some file.mangamod") == "some file"
    info.language = ""
    assert pd.the_language(info) == info.language_tag == "en"
    assert pd.unknown_language_text(info) == ("This file is in a language TASlation does not translate into (en); "
                                              "nothing was imported.")


def test_what_an_import_would_do_did_and_what_taking_it_back_did(tmp_path):
    _home_stores, book, _sheet = _files(tmp_path)
    pack = packs.open_pack(book)
    here = _stores(tmp_path / "here")
    plan = packs.plan_translations(here, pack, BOOK)
    assert pd.plan_lines(plan, exists=plan.target.is_file()) == [
        f"New on your bookshelf: {BOOK} in English.",
        "Pages: 0 found in the book, 2 added, 0 left out. Lines: 3 added, 0 replaced, 0 kept as yours, 0 already "
        "there.",
        "Page information: 1 taken from the file, 0 kept as yours."]
    done = packs.apply_translations(here, pack, BOOK)
    assert pd.imported_lines(done, "book.mangamod") == [
        f"Imported book.mangamod into {BOOK} in English.", pd.counts_line(plan), _facts(1, 0)]
    again = packs.plan_translations(here, pack, BOOK)
    said = pd.plan_lines(again, exists=again.target.is_file())
    assert said[0] == f"Joins {BOOK} in English on your bookshelf."
    assert "This file was imported into this book before." in said
    twice = packs.apply_translations(here, pack, BOOK)  # nothing to change: nothing written, and said so
    assert not twice.wrote
    assert pd.imported_lines(twice, "book.mangamod")[0] == f"Nothing in {BOOK} in English was changed by book.mangamod."
    (record,) = packs.imports_of(here, BOOK, "English")
    assert pd.import_row(record) == (record.date, "Translations", TRANSLATOR, 2, "3 added, 0 replaced")
    taken = packs.take_back(here, BOOK, "English", record.id)
    lines = pd.taken_back_lines(taken)
    assert lines[0] == (f"Taken back: {taken.lines_removed} line(s) removed, {taken.lines_restored} put back, "
                        f"{taken.lines_kept} kept because you changed them; {taken.pages_dropped} page(s) removed, "
                        f"{taken.pages_to_translate} to translate again.")
    assert taken.lines_removed == 3 and taken.lines_kept == 0
    assert lines[1:] == [f"Page information: {taken.facts_removed} removed, {taken.facts_kept} kept because you "
                         f"changed it."] and taken.facts_removed == 1


def _facts(added: int, kept: int) -> str:
    return f"Page information: {added} taken from the file, {kept} kept as yours."


def test_what_an_export_wrote_is_said(tmp_path):
    home = _home(tmp_path / "home")
    done = packs.export_translations(home, BOOK, "English", tmp_path / "book.mangamod")
    assert pd.exported_lines(done, BOOK, "English", "book.mangamod") == [
        f"Exported the translations of {BOOK} in English to book.mangamod: 2 page(s), 3 line(s)."]
    done.left_out, done.fonts_left_out, done.marks_left_out = 2, 1, True
    assert pd.exported_lines(done, BOOK, "English", "book.mangamod")[1:] == [
        "2 region(s) that the file cannot hold were left out.",
        "1 font name(s) were left out: only a font's family name goes into the file, never a file or a path.",
        "The page information of this book cannot be read on this computer; it was left out."]
    done = packs.export_dictionary(home, SERIES, "English", tmp_path / "sheet.mangamod")
    assert pd.exported_dictionary_lines(done, SERIES, "English", "sheet.mangamod") == [
        f"Exported the dictionary of {SERIES} in English to sheet.mangamod: {done.cast} character(s), {done.terms} "
        f"term(s)."] and done.cast == 1


def test_what_a_dictionary_import_would_do_and_did_is_said(tmp_path):
    home, _book, sheet = _files(tmp_path)
    pack = packs.open_pack(sheet)
    empty = _stores(tmp_path / "empty")
    assert pd.dictionary_plan_line(packs.plan_dictionary(empty, pack, SERIES)) == (
        f"The series {SERIES} has no dictionary in English here; the file's is added.")
    assert pd.dictionary_plan_line(packs.plan_dictionary(home, pack, SERIES)) == (
        f"The dictionary of {SERIES} here already holds everything in the file.")
    here = _stores(tmp_path / "here")
    mine = here.sheets.open(SERIES, "English")
    mine.set("灯台", "the lighthouse tower")  # says otherwise than the file
    mine.save()
    plan = packs.plan_dictionary(here, pack, SERIES)
    assert pd.dictionary_plan_line(plan) == (
        f"It joins the dictionary of {SERIES} here: {plan.review.terms} item(s) added.")
    (conflict,) = plan.review.conflicts
    result = packs.apply_dictionary(here, pack, SERIES, None, {plan.key(conflict): False})  # mine kept
    assert pd.dictionary_lines(result, "sheet.mangamod") == [
        f"Imported the dictionary from sheet.mangamod into the series {SERIES} in English.",
        f"Dictionary: {result.terms} item(s) added, 0 value(s) taken from the file, 1 kept as yours."]
    assert here.sheets.open(SERIES, "English").get("灯台").rendering == "the lighthouse tower"
    again = packs.apply_dictionary(here, pack, SERIES, None, {})
    assert pd.dictionary_lines(again, "sheet.mangamod") in (
        [f"The dictionary of {SERIES} here already holds everything in the file."],
        [f"Imported the dictionary from sheet.mangamod into the series {SERIES} in English.",
         f"Dictionary: 0 item(s) added, 0 value(s) taken from the file, {again.kept} kept as yours."])


def test_each_reason_a_file_is_refused_is_said():
    assert pd.pack_error_text(mm.NewerFormat("2.0")) == (
        "This file was written in a newer version of its format; update TASlation to import it.")
    assert pd.pack_error_text(mm.TooLarge("x")) == "The file is larger than TASlation reads; nothing was imported."
    assert pd.pack_error_text(backup.NameClash("x")).startswith("Not imported: the file for this book already holds")
    assert pd.pack_error_text(mm.PackError("x")) == (
        "Could not import: the file is damaged or holds no translations or dictionary that TASlation can read.")
    assert pd.pack_error_text(PermissionError("denied")) == "Could not import: denied"


# words that would say something of other people or of the law: the texts of export and import say none of them
NOT_SAID = ("share", "sharing", "distribut", "publish", "permission", "right holder", "rights", " law", "legal",
            "other people", "others", "anyone", "someone", "give it", "upload")
NOT_SAID_JA = ("共有", "配布", "公開", "許可", "権利", "法律", "他の人", "誰か", "アップロード")


def test_the_words_of_export_and_import_name_the_feature_and_nothing_else():
    keys = [*translation_files.TEXTS, *(k for k in store_protection.TEXTS if k.startswith("To keep a spare"))]
    assert len(keys) == len(translation_files.TEXTS) + 1
    for key in keys:
        assert not [w for w in NOT_SAID if w in key.lower()], key
        assert not [w for w in NOT_SAID_JA if w in CATALOGS["ja"][key]], key
        for code in FEATURE_LANGUAGES:
            assert CATALOGS[code].get(key), (code, key[:40])  # every language has it
    assert not [w for w in NOT_SAID if w in mm.license_notice(PLAMO.id).lower()]  # (the model's own sentence too)


# ------------------------------------------------------------------ Export translations
def test_the_export_dialog_shows_what_the_file_holds_and_asks_for_a_translator_only(hidden_root):
    notice = mm.license_notice(PLAMO.id)
    d = pd.ExportTranslationsDialog(hidden_root, BOOK, "English", 2, 3, notice)
    d.withdraw()
    assert d.title() == "Export translations" and d.translator_var.get() == ""  # never filled in
    assert " ".join(str(d.what.cget("text")).split()) == (
        f"{BOOK} in English: 2 page(s), 3 line(s). The file holds the translations, where each goes on its page and "
        "your settings for them; no page image and no Japanese text.")
    # (the sentence broken into lines, its address too if it is longer than a line: the same characters)
    assert d.notice is not None and "".join(str(d.notice.cget("text")).split()) == "".join(notice.split())
    assert str(d.export_btn.cget("text")) == "Export..."
    d.translator_var.set(f"  {TRANSLATOR}   ")
    d.apply()
    assert d.translators == [TRANSLATOR] and not d.winfo_exists()
    d = pd.ExportTranslationsDialog(hidden_root, BOOK, "English", 2, 3)
    d.withdraw()
    assert d.notice is None  # a model whose licence asks no sentence: none is shown
    d.apply()
    assert d.translators == []
    d = pd.ExportTranslationsDialog(hidden_root, BOOK, "English", 2, 3, notice)
    d.withdraw()
    d.destroy()  # Cancel, Esc, the close button
    assert d.translators is None


def test_the_export_dialog_in_japanese(hidden_root):
    set_language("ja")
    d = pd.ExportTranslationsDialog(hidden_root, BOOK, "English", 2, 3, mm.license_notice(PLAMO.id))
    d.withdraw()
    assert d.title() == "訳文の書き出し"
    assert str(d.what.cget("text")).replace("\n", "") == (
        f"{BOOK} の English: 2 ページ、3 行。ファイルに入るのは、訳文と、それぞれのページ上の位置、あなたの設定です。"
        "ページの画像と日本語の原文は入りません。")
    texts = [str(w.cget("text")).replace("\n", "") for w in _widgets(d) if "text" in w.keys()]
    assert "翻訳者（任意）:" in texts and "書き出す..." in texts and "キャンセル" in texts
    assert "ファイルには、翻訳モデルのライセンスに基づく次の表示が入っています:" in texts
    d.destroy()


def _widgets(top) -> list:
    found, stack = [], [top]
    while stack:
        w = stack.pop()
        found.append(w)
        stack.extend(w.winfo_children())
    return found


# ------------------------------------------------------------------ Import
def _import_dialog(hidden_root, stores, path: Path, **kwargs) -> pd.PackImportDialog:
    pack = packs.open_pack(path)
    info = packs.summary(pack, check_fonts=False)
    books = sorted({b["book"] for b in stores.cache.list()})
    d = pd.PackImportDialog(hidden_root, stores, pack, info, path.name, books=books, resolve=stores.cache.kept_name,
                            series_of=lambda book: SERIES if book.startswith(SERIES) else book, **kwargs)
    d.withdraw()
    return d


def test_the_import_dialog_shows_the_file_and_what_importing_it_would_do_before_anything_is_written(hidden_root,
                                                                                                    tmp_path):
    _home_stores, book, _sheet = _files(tmp_path)
    here = _stores(tmp_path / "here")
    d = _import_dialog(hidden_root, here, book)
    assert d.title() == "Import from book.mangamod" and d.name_var.get() == BOOK  # the file's book at first
    shown = " ".join(str(d.what.cget("text")).split())
    assert shown == f"Translations of {BOOK} in English: 2 page(s), 3 line(s). Translated by {TRANSLATOR}."
    assert d.notice is not None and d.series_box is None and d.sheet_frame is None  # (a file of translations alone)
    assert " ".join(str(d.plan_line.cget("text")).split()).startswith(f"New on your bookshelf: {BOOK} in English. "
                                                                      "Pages: 0 found in the book, 2 added")
    assert str(d.import_btn.cget("state")) == "normal" and not list((tmp_path / "here").rglob("*.json"))
    d.name_var.set(f"{SERIES} 2")  # another volume: counted again once the typing stops
    d.replan()
    assert d.plan is not None and d.plan.book == f"{SERIES} 2"
    d.name_var.set("")
    d.replan()
    assert str(d.import_btn.cget("state")) == "disabled" and d.plan is None  # no book: Import waits
    d.name_var.set(BOOK)
    d.apply()
    assert d.choice == pd.PackChoice(BOOK, None, {}) and not d.winfo_exists()
    assert not list((tmp_path / "here").rglob("*.json"))  # the dialog writes nothing: the bookshelf imports
    d = _import_dialog(hidden_root, here, book)
    d.cancel()
    assert d.choice is None


def test_a_dictionary_that_says_otherwise_asks_for_each_value(hidden_root, tmp_path):
    _home_stores, _book, sheet = _files(tmp_path)
    here = _stores(tmp_path / "here")
    mine = here.sheets.open(SERIES, "English")
    mine.set("灯台", "the lighthouse tower")
    mine.save()
    d = _import_dialog(hidden_root, here, sheet, series=[SERIES, "Pebble Harbor"])
    assert d.fields is None and d.series_box is not None and d.series_var.get() == SERIES
    assert d.rows == [("Term: 灯台", "the lighthouse tower", "the lighthouse")]  # the values, nothing else
    ((key, var),) = d.choices
    assert var.get() == "mine"  # Keep yours at first
    var.set("theirs")
    d.apply()
    assert d.choice == pd.PackChoice(None, SERIES, {key: True})


# ------------------------------------------------------------------ Imports of this book
def test_the_imports_of_a_book_are_listed_and_one_is_taken_back_after_a_question(hidden_root, tmp_path, monkeypatch):
    _home_stores, book, _sheet = _files(tmp_path)
    here = _stores(tmp_path / "here")
    packs.apply_translations(here, packs.open_pack(book), BOOK)
    asked, done = [], []
    monkeypatch.setattr(pd, "ask", lambda _parent, text, *a, **k: asked.append((text, k)) or True)
    d = pd.ImportsDialog(hidden_root, here, BOOK, "English", on_taken_back=done.append)
    d.withdraw()
    assert d.title() == f"Imports of {BOOK} (English)"
    (item,) = d.tree.get_children()
    record = d.records[item]
    assert d.tree.item(item, "text") == record.date and d.tree.item(item, "values")[:2] == ("Translations", TRANSLATOR)
    assert [d.tree.heading(c, "text") for c in ("#0", "kind", "translators", "pages", "lines")] == [
        "Date", "Kind", "Translator", "Pages", "Lines"]
    assert str(d.back_btn.cget("state")) == "disabled"  # nothing chosen yet
    d.tree.selection_set(item)
    d._sync()
    d.take_back()
    ((text, options),) = asked
    assert text.startswith(f"Take back the import of {record.date}? ") and options == {"no_first": True}
    assert d.tree.get_children() == () and d.empty_var.get() == f"No imports into {BOOK} in English."
    assert d.result_var.get().startswith("Taken back: 3 line(s) removed") and len(done) == 1
    assert packs.imports_of(here, BOOK, "English") == []
    d.destroy()
