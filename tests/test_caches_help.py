"""The Translation bookshelf as the window explains it and what its export and import say (a row of Export
translations..., Export dictionary..., Import... and Imports of this book..., the line under it saying what an export,
an import or a take-back did, a failure in red; the list's times in local time; Cancel in the export's dialog or the
import's asks for nothing more and writes nothing; the passphrase dialog, which only a file of the earlier encrypted
export asks for, says as it is typed what keeps OK waiting; without the cryptography package such a file is refused in
one sentence, and mangamod files need none), TASlation's own message box, and Help with its About dialog. Dialogs on
the shared hidden root, never mapped where it can be helped."""
from __future__ import annotations

import gc
import re
import sys
import time
import tkinter as tk
import tkinter.font as tkfont
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import needs_windows

import taslation
from taslation import backup, cli, errorlog, packs
from taslation.annotations import AnnotationStore, GlossaryStore
from taslation.cache import CacheStore, CachedBubble, CachedPage
from taslation.config import Settings
from taslation.i18n import UI_LANGUAGES, _, set_language
from taslation.rename import Stores
from taslation.translate.models import PLAMO
from taslation.ui import app as app_mod
from taslation.ui.dialogs import about, caches, pack_dialogs
from taslation.ui.dialogs.caches import ERROR_COLOUR, CachesDialog, PassphraseDialog, WarningBox, shown_time
import old_export  # (the earlier encrypted export's writer, for the tests alone)

ROOT = Path(__file__).resolve().parents[1]
PASSPHRASE = "correct horse battery staple"
BOOK = "Ein Buch mit Umlauten, Band 2"
MODEL = "qwen3.5:4b"
LANGUAGE = "German"
SERIES = "Lantern Quay"
SHELF_BOOK = f"{SERIES} 2"
TRANSLATOR = "Kei Aoki"
BUTTONS = ["Export translations...", "Export dictionary...", "Import...", "Imports of this book..."]
MISSING = ("This file of an earlier version of TASlation needs a part that is not installed: double-click install.cmd "
           "in the TASlation folder.")
TAKE_BACK = ("Take back the import of {date}? Its lines that nothing changed since go and the lines they replaced come "
             "back; what you changed since stays.")


@pytest.fixture(autouse=True)
def _collected_in_the_main_thread():
    """What a test's dialogs leave in reference cycles is collected right after it, in the main thread: a later
    test's worker thread would collect it otherwise and wait a second for each of their variables and images (Tk
    takes no call from another thread while no main loop runs), long enough to break a test that times its thread."""
    yield
    gc.collect()


def _store(path: Path, *fingerprints: str, book: str = BOOK) -> CacheStore:
    store = CacheStore(path)
    cache = store.open(book, MODEL, LANGUAGE)
    for i, fp in enumerate(fingerprints):
        cache.add(CachedPage(fingerprint=fp, aspect=0.7, seq=i,
                             bubbles=[CachedBubble(box=(0.1, 0.1, 0.3, 0.2), text=f"Line {i}")]))
    cache.save()
    return store


def _shelf(root: Path, book: str = SHELF_BOOK, term: bool = True) -> Stores:
    """The window's stores with *book* in English (two pages of a line each, translated by PLaMo) and, with *term*,
    its series' dictionary in English with one term."""
    stores = Stores(CacheStore(root / "cache"), AnnotationStore(root / "annotations"), GlossaryStore(root / "glossary"))
    cache = stores.cache.open(book, PLAMO.id, "English")
    for i, fp in enumerate(("a" * 80, "b" * 80)):
        cache.add(CachedPage(fingerprint=fp, aspect=0.7, seq=i,
                             bubbles=[CachedBubble(box=(0.1, 0.1, 0.3, 0.2), text=f"Line {i}")]))
    cache.save()
    if term:
        sheet = stores.sheets.open(SERIES, "English")
        sheet.set("灯台", "the lighthouse")
        sheet.save()
    return stores


def _dialog(hidden_root, stores: Stores, **kwargs) -> CachesDialog:
    d = CachesDialog(hidden_root, stores.cache, annotations=stores.annotations, sheets=stores.sheets, **kwargs)
    d.withdraw()
    return d


def _texts(widget: tk.Misc) -> list[str]:
    found, stack = [], [widget]
    while stack:
        w = stack.pop()
        if "text" in w.keys():
            found.append(str(w.cget("text")))
        stack.extend(w.winfo_children())
    return found


def _shows(label, text: str, width: int) -> bool:
    """Whether *label* shows *text* broken into lines that fit *width* (the breaks and the spaces at them aside)."""
    shown = str(label.cget("text"))
    font = tkfont.nametofont("TkDefaultFont")
    same = shown.replace("\n", "").replace(" ", "") == text.replace(" ", "")
    return same and all(font.measure(line) <= width for line in shown.split("\n"))


# ------------------------------------------------------------------ times and the passphrase's length
def test_the_lists_show_times_in_local_time_to_the_minute():
    assert shown_time("2026-10-30T14:05:09") == "2026-10-30 14:05"  # as TASlation writes them: local, no zone
    utc = datetime(2026, 10, 30, 5, 5, 9, tzinfo=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")
    assert shown_time("2026-10-30T05:05:09+00:00") == utc == shown_time("2026-10-30T05:05:09Z")
    for odd in ("", "not a time", "0001-01-01T00:00:00+00:00"):  # shown as they are, never an error
        assert shown_time(odd) == odd
    assert shown_time(None) == "None"


def test_the_passphrase_is_counted_as_the_key_sees_it():
    assert backup.passphrase_length("twelve chars") == 12
    assert backup.passphrase_length("cafe\u0301 au lai") == 11 < len("cafe\u0301 au lai")  # é typed in two parts
    assert backup.passphrase_length("\U0001f642" * 3) == 3  # outside the BMP, whole or as two halves
    assert backup.passphrase_length("\ud83d\ude42" * 3) == 3
    assert backup.passphrase_length("ab\u3000cd") == 5  # a full-width space is one space
    with pytest.raises(backup.BrokenPassphrase):
        backup.passphrase_length("a tab\there")
    with pytest.raises(backup.BackupError, match="at least 12"):
        backup.check_passphrase("cafe\u0301 au lai")  # 12 as typed, 11 for the key


def test_the_command_lines_notes_say_what_its_files_are():
    # the command line writes mangamod files, which are not encrypted, and imports them and the earlier export's
    assert "not encrypted" in cli.EXPORT_NOTE and "mangamod" in cli.IMPORT_NOTE


# ------------------------------------------------------------------ the passphrase dialog (an earlier export's file)
def test_the_passphrase_dialog_says_what_keeps_ok_waiting(hidden_root):
    d = PassphraseDialog(hidden_root)
    ok = lambda: str(d.ok_btn.cget("state")) == "normal"  # noqa: E731
    assert d.intro_text == "Type the passphrase this backup was made with." and len(d.entries) == 1
    assert _shows(d.intro, d.intro_text, d.intro_width)
    assert d.hint_var.get() == "" and not ok()  # nothing typed: nothing said yet
    assert str(d.hint.cget("foreground")) == ERROR_COLOUR
    d.vars[0].set("hello")
    assert d.hint_var.get() == "Too short (5 of 12)" and not ok()
    d.vars[0].set("cafe\u0301 au lai")  # 12 as typed, 11 as the key counts
    assert d.hint_var.get() == "Too short (11 of 12)" and not ok()
    d.vars[0].set(PASSPHRASE)
    assert d.hint_var.get() == "" and ok()  # all is well: the line says nothing
    d.vars[0].set("a tab\tin a long passphrase")
    assert d.hint_var.get() == _("The passphrase holds a broken or control character; type it again.") and not ok()
    d.destroy()


def test_ok_on_an_empty_dialog_says_why_and_show_unmasks_the_field(hidden_root):
    d = PassphraseDialog(hidden_root)
    d._ok()
    assert d.passphrase is None and d.winfo_exists() and d.hint_var.get() == "Too short (0 of 12)"
    assert str(d.entries[0].cget("show")) == "*" and str(d.show_box.cget("text")) == "Show"
    d.show_box.invoke()
    assert d.show_var.get() and str(d.entries[0].cget("show")) == ""
    d.show_box.invoke()
    assert str(d.entries[0].cget("show")) == "*"
    d.vars[0].set(PASSPHRASE)
    d._ok()
    assert d.passphrase == PASSPHRASE


def test_the_passphrase_dialog_in_japanese(hidden_root):
    set_language("ja")
    d = PassphraseDialog(hidden_root)
    assert d.intro_text == "このバックアップを書き出したときのパスフレーズを入力してください。"
    assert _shows(d.intro, d.intro_text, d.intro_width)
    d.vars[0].set("abcde")
    assert d.hint_var.get() == "短すぎます（12文字中5文字）"
    d.destroy()


# ------------------------------------------------------------------ the bookshelf's export and import
def test_the_bookshelf_exports_and_imports_and_says_what_it_did(tmp_path, monkeypatch, hidden_root):
    home = _shelf(tmp_path / "home")
    out, sheet_out = tmp_path / "picked.mangamod", tmp_path / "sheet.mangamod"
    asked: list[str] = []
    monkeypatch.setattr(CachesDialog, "_ask_translators",
                        lambda _self, entry: asked.append(entry["book"]) or [TRANSLATOR])
    monkeypatch.setattr(caches.filedialog, "asksaveasfilename",
                        lambda **k: asked.append(k["initialfile"]) or str(out if "translations" in k["initialfile"]
                                                                          else sheet_out))
    statuses: list[str] = []
    d = _dialog(hidden_root, home, on_status=statuses.append)
    order = d._frame.pack_slaves()
    assert order.index(d.export_btn.master) < order.index(d.backup_line)  # the line under the buttons
    assert [str(b.cget("text")) for b in d.export_btn.master.pack_slaves()] == BUTTONS
    assert d.backup_var.get() == "" and str(d.import_btn.cget("state")) == "normal"
    assert all(str(b.cget("state")) == "disabled" for b in (d.export_btn, d.dictionary_btn, d.imports_btn))
    item = d.tree.get_children()[0]
    entry = d._entries[item]
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d", d.tree.set(item, "updated"))
    assert d.tree.set(item, "updated") == shown_time(entry["updated"]) != entry["updated"]
    d.tree.selection_set(item)
    d._sync_buttons()
    assert all(str(b.cget("state")) == "normal" for b in (d.export_btn, d.dictionary_btn, d.imports_btn))
    d._export_translations()
    assert asked == [SHELF_BOOK, "taslation-translations.mangamod"] and out.is_file()  # what it holds, then where
    said = f"Exported the translations of {SHELF_BOOK} in English to picked.mangamod: 2 page(s), 2 line(s)."
    assert d.backup_var.get() == said and str(d.backup_line.cget("foreground")) == ""  # not a warning
    assert statuses[-1] == said.replace("picked.mangamod", str(out))  # the window's status bar: the whole path
    assert d._selected()["file"] == entry["file"]  # the list filled again, the book still selected
    info = packs.summary(packs.open_pack(out), check_fonts=False)
    assert (info.book, info.language, info.translators, info.pages) == (SHELF_BOOK, "English", [TRANSLATOR], 2)
    d._export_dictionary()
    assert asked[-1] == "taslation-dictionary.mangamod" and sheet_out.is_file()
    assert d.backup_var.get() == (f"Exported the dictionary of {SERIES} in English to sheet.mangamod: 0 character(s), "
                                  "1 term(s).")
    d.destroy()

    other = _shelf(tmp_path / "other", book="Pebble Harbor 1", term=False)
    monkeypatch.setattr(caches.filedialog, "askopenfilename", lambda **_k: str(out))
    previews: list[tuple[str, str]] = []
    monkeypatch.setattr(CachesDialog, "_preview", lambda _self, pack, info, file: previews.append((info.book, file))
                        or pack_dialogs.PackChoice(SHELF_BOOK, None, {}))
    changed: list[str] = []
    d = _dialog(hidden_root, other, on_changed=changed.append, on_status=statuses.append)
    d._import()
    assert previews == [(SHELF_BOOK, "picked.mangamod")] and changed == [SHELF_BOOK]  # shown, then imported
    assert d.backup_var.get() == (f"Imported picked.mangamod into {SHELF_BOOK} in English. Pages: 0 found in the book, "
                                  "2 added, 0 left out. Lines: 2 added, 0 replaced, 0 kept as yours, 0 already there.")
    assert statuses[-1] == f"Imported picked.mangamod into {SHELF_BOOK} in English."
    assert sorted(d._entries[i]["book"] for i in d.tree.get_children()) == sorted(["Pebble Harbor 1", SHELF_BOOK])
    assert d._selected()["book"] == SHELF_BOOK  # the list refreshed, the book imported into selected

    shown: list[tuple[str, str]] = []
    handed: list = []

    class Imports(tk.Toplevel):  # the list of the book's imports, closed as soon as the bookshelf waits for it
        def __init__(self, master, stores, book, language, on_taken_back):
            super().__init__(master)
            self.withdraw()
            shown.append((book, language))
            handed.append(on_taken_back)
            self.after_idle(self.destroy)

    monkeypatch.setattr(pack_dialogs, "ImportsDialog", Imports)
    d._sync_buttons()
    d._show_imports()
    assert shown == [(SHELF_BOOK, "English")]
    (record,) = packs.imports_of(other, SHELF_BOOK, "English")
    handed[0](packs.take_back(other, SHELF_BOOK, "English", record.id))  # as the list does after Take back...
    assert d.backup_var.get() == ("Taken back: 2 line(s) removed, 0 put back, 0 kept because you changed them; "
                                  "2 page(s) removed, 0 to translate again.")
    assert changed == [SHELF_BOOK, SHELF_BOOK]
    d.destroy()


def test_the_bookshelf_in_japanese_names_its_buttons_so(tmp_path, hidden_root):
    set_language("ja")
    d = _dialog(hidden_root, _shelf(tmp_path / "home"))
    assert [str(b.cget("text")) for b in d.export_btn.master.pack_slaves()] == [
        "訳文を書き出す...", "辞書を書き出す...", "取り込む...", "この本の取り込み履歴..."]
    assert not any("パスフレーズ" in text or "暗号" in text for text in _texts(d))  # (nothing is encrypted)
    d.destroy()


def test_cancel_asks_for_nothing_more_and_writes_nothing(tmp_path, monkeypatch, hidden_root):
    home = _shelf(tmp_path / "home")
    asked: list[str] = []
    monkeypatch.setattr(CachesDialog, "_ask_translators", lambda _self, entry: asked.append("what") and None)
    monkeypatch.setattr(caches.filedialog, "asksaveasfilename", lambda **_k: asked.append("save") or "")
    statuses: list[str] = []
    d = _dialog(hidden_root, home, on_status=statuses.append)
    d.tree.selection_set(d.tree.get_children()[0])
    d._sync_buttons()
    d._export_translations()
    assert asked == ["what"] and d.backup_var.get() == "" and statuses == []  # Cancel there: no file dialog
    monkeypatch.setattr(CachesDialog, "_ask_translators", lambda _self, entry: [])
    d._export_translations()
    d._export_dictionary()
    assert asked == ["what", "save", "save"] and d.backup_var.get() == "" and statuses == []  # no file chosen
    d.destroy()

    out = tmp_path / "book.mangamod"
    packs.export_translations(home, SHELF_BOOK, "English", out)
    other = _shelf(tmp_path / "other", book="Pebble Harbor 1", term=False)
    monkeypatch.setattr(caches.filedialog, "askopenfilename", lambda **_k: str(out))
    monkeypatch.setattr(CachesDialog, "_preview", lambda _self, pack, info, file: asked.append("preview") and None)
    changed: list[str] = []
    d = _dialog(hidden_root, other, on_changed=changed.append, on_status=statuses.append)
    files = {p: p.read_bytes() for p in (tmp_path / "other").rglob("*") if p.is_file()}
    d._import()
    assert asked[-1] == "preview" and changed == [] and d.backup_var.get() == "" and statuses == []
    assert {p: p.read_bytes() for p in (tmp_path / "other").rglob("*") if p.is_file()} == files  # nothing imported
    monkeypatch.setattr(caches.filedialog, "askopenfilename", lambda **_k: "")
    d._import()
    assert asked[-1] == "preview" and len(asked) == 4  # no file chosen: nothing read
    d.destroy()


def test_cancel_while_the_export_writes_leaves_no_file_and_says_nothing(tmp_path, monkeypatch, hidden_root):
    """The export runs in a thread of its own under its dialog (`pack_dialogs.ExportProgressDialog`); its Cancel
    stops it before anything is written: no file, none of its own beside it, nothing said."""
    home = _shelf(tmp_path / "home")
    out = tmp_path / "picked" / "book.mangamod"
    out.parent.mkdir()
    monkeypatch.setattr(CachesDialog, "_ask_translators", lambda _self, entry: [])
    monkeypatch.setattr(caches.filedialog, "asksaveasfilename", lambda **_k: str(out))
    real = packs.export_translations
    asked: list[int] = []

    def slow(*a, stop=None, **k):  # (the export held at its first ask until Cancel)
        def held() -> bool:
            asked.append(1)
            while not stop():
                time.sleep(0.01)
            return True

        return real(*a, stop=held, **k)

    made: list = []

    class Cancelling(pack_dialogs.ExportProgressDialog):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            made.append(self)
            self.after(200, self.cancel)

    monkeypatch.setattr(packs, "export_translations", slow)
    monkeypatch.setattr(pack_dialogs, "ExportProgressDialog", Cancelling)
    statuses: list[str] = []
    d = _dialog(hidden_root, home, on_status=statuses.append)
    d.tree.selection_set(d.tree.get_children()[0])
    d._sync_buttons()
    d._export_translations()
    (dialog,) = made
    dialog.worker.join(5)
    assert dialog.stopped and asked and not dialog.worker.is_alive()
    assert list(out.parent.iterdir()) == [] and d.backup_var.get() == "" and statuses == []
    d.destroy()


def test_a_series_without_a_dictionary_in_the_rows_language_says_so(tmp_path, monkeypatch, hidden_root):
    home = _shelf(tmp_path / "home")
    french = home.cache.open(SHELF_BOOK, PLAMO.id, "French")
    french.add(CachedPage(fingerprint="c" * 80, aspect=0.7, bubbles=[CachedBubble(box=(0.1, 0.1, 0.3, 0.2),
                                                                                 text="Bonjour")]))
    french.save()
    monkeypatch.setattr(caches.filedialog, "asksaveasfilename", lambda **_k: pytest.fail("no file is asked for"))
    d = _dialog(hidden_root, home)
    d.tree.selection_set([i for i, e in d._entries.items() if e["language"] == "French"])
    d._sync_buttons()
    d._export_dictionary()
    assert d.backup_var.get() == f"The series of {SHELF_BOOK} has no dictionary in French yet."
    d.destroy()


def test_a_file_that_is_neither_is_refused_in_red(tmp_path, monkeypatch, hidden_root):
    junk = tmp_path / "junk.mangamod"
    junk.write_bytes(b"not a file of TASlation's")
    monkeypatch.setattr(caches.filedialog, "askopenfilename", lambda **_k: str(junk))
    warnings: list[str] = []
    monkeypatch.setattr(caches, "tell", lambda _parent, text, **_k: warnings.append(text))
    d = _dialog(hidden_root, _shelf(tmp_path / "home"))
    d._import()
    said = "Could not import: the file is damaged or holds no translations or dictionary that TASlation can read."
    assert warnings == [said] == [d.backup_var.get()] and str(d.backup_line.cget("foreground")) == ERROR_COLOUR
    d.destroy()


def test_a_file_of_the_earlier_export_is_imported_with_its_passphrase(tmp_path, monkeypatch, hidden_root):
    pytest.importorskip("cryptography")
    monkeypatch.setitem(backup.KDF, "n", 2 ** 14)  # a cheaper key
    home = _store(tmp_path / "home", "a" * 80, "b" * 80)
    other = _store(tmp_path / "other", "c" * 80, book="Another book")
    out = tmp_path / "picked.stcache"
    old_export.export_cache(home, BOOK, out, PASSPHRASE, language=LANGUAGE)
    monkeypatch.setattr(caches.filedialog, "askopenfilename", lambda **_k: str(out))
    monkeypatch.setattr(CachesDialog, "_passphrase", lambda _self: PASSPHRASE)
    statuses: list[str] = []
    changed: list[str] = []
    d = CachesDialog(hidden_root, other, on_changed=changed.append, on_status=statuses.append)
    d.withdraw()
    d._import()
    assert d.backup_var.get() == f"Imported 2 page(s) of {BOOK} from picked.stcache."
    assert sorted(d._entries[i]["book"] for i in d.tree.get_children()) == sorted(["Another book", BOOK])
    assert d._selected()["book"] == BOOK and changed == [BOOK]  # the list refreshed, the book's cache selected
    warnings: list[str] = []
    monkeypatch.setattr(caches, "tell", lambda _parent, text, **_k: warnings.append(text))
    monkeypatch.setattr(CachesDialog, "_passphrase", lambda _self: "not the passphrase")
    d._import()
    assert warnings == ["Wrong passphrase or damaged file."] == [d.backup_var.get()] == statuses[-1:]
    assert str(d.backup_line.cget("foreground")) == ERROR_COLOUR
    d.destroy()


@pytest.mark.parametrize("code, text", [
    ("en", MISSING),
    ("ja", "以前のバージョンの TASlation のこのファイルを読むには、インストールされていない部品が必要です。TASlation フォルダーの "
           "install.cmd をダブルクリックしてください。"),
    ("de", "Diese Datei einer früheren TASlation-Version braucht einen Teil, der nicht installiert ist: Doppelklicken "
           "Sie auf install.cmd im TASlation-Ordner.")])
def test_without_cryptography_an_earlier_file_is_refused_in_one_sentence_and_mangamod_files_need_none(
        tmp_path, monkeypatch, hidden_root, code, text):
    needs_windows("a book's cache read and exported without the cryptography package (Windows protects it with "
                  "DPAPI; elsewhere the cache itself is sealed with that package's cipher, so none is there without it)")
    home = _shelf(tmp_path / "home")
    old = tmp_path / "old.stcache"
    old.write_bytes(backup.MAGIC + b"\n{}\n")  # (the first line says what it is)
    monkeypatch.setitem(sys.modules, "cryptography.hazmat.primitives.ciphers.aead", None)  # the import fails
    with pytest.raises(backup.LibraryMissing):
        backup.require()
    asked: list[str] = []
    warnings: list[str] = []
    monkeypatch.setattr(CachesDialog, "_passphrase", lambda _self: asked.append("passphrase"))
    monkeypatch.setattr(caches, "tell", lambda _parent, said, **_k: warnings.append(said))
    monkeypatch.setattr(caches.filedialog, "askopenfilename", lambda **_k: str(old))
    set_language(code)
    d = _dialog(hidden_root, home)
    assert d.backup_var.get() == "" and str(d.import_btn.cget("state")) == "normal"  # nothing said until it matters
    d._import()
    assert asked == [] and warnings == [text] == [d.backup_var.get()]  # no passphrase asked for
    assert str(d.backup_line.cget("foreground")) == ERROR_COLOUR
    out = tmp_path / "book.mangamod"
    monkeypatch.setattr(CachesDialog, "_ask_translators", lambda _self, entry: [])
    monkeypatch.setattr(caches.filedialog, "asksaveasfilename", lambda **_k: str(out))
    d.tree.selection_set(d.tree.get_children()[0])
    d._sync_buttons()
    d._export_translations()
    assert out.is_file() and str(d.backup_line.cget("foreground")) == ""  # an export needs no such part
    d.destroy()


# ------------------------------------------------------------------ TASlation's own message box
def test_the_warning_box_shows_the_icon_and_the_text_and_waits_for_continue_or_cancel(monkeypatch, hidden_root):
    placed, focused = [], []
    monkeypatch.setattr(caches, "place_window", lambda win, parent=None: placed.append((win, parent)))
    # Tk gives an unmapped window the focus once it maps, so where it goes is seen as it is asked for
    monkeypatch.setattr(caches.ttk.Button, "focus_set", lambda self: focused.append(self))
    parent = tk.Toplevel(hidden_root)  # the bookshelf
    parent.withdraw()
    question = TAKE_BACK.format(date="2026-12-11")

    def box() -> WarningBox:
        made = WarningBox(parent, "TASlation", question)
        made.withdraw()
        return made

    b = box()
    assert placed == [(b, parent)] and focused == [b.continue_btn]  # centred over the bookshelf, Continue focused
    assert b.title() == "TASlation" and b.resizable() == (False, False) and str(b.transient()) == str(parent)
    assert [str(name) for name in b.icon.cget("image")] == [caches.WARNING_ICON]  # the icon of Tk's warning boxes
    assert b.message_text == question and _shows(b.message, question, b.text_width)
    assert str(b.message.cget("text")).count("\n") >= 1  # a paragraph, not one long line
    assert [str(w.cget("text")) for w in (b.continue_btn, b.cancel_btn)] == ["Continue", "Cancel"]
    assert b.continue_btn.master.pack_slaves() == [b.cancel_btn, b.continue_btn]  # Cancel on the right
    assert str(b.continue_btn.cget("default")) == "active" and b.answer is False
    b.continue_btn.invoke()
    assert b.answer is True and not b.winfo_exists()
    b = box()
    b.cancel_btn.invoke()
    assert b.answer is False and not b.winfo_exists()
    b = box()
    assert "_cancel" in b.bind("<Escape>") and "_on_return" in b.bind("<Return>")
    hidden_root.tk.eval(b.protocol("WM_DELETE_WINDOW"))  # the box's close button
    assert b.answer is False and not b.winfo_exists()
    b = box()
    b._on_return()  # Return while Continue has the focus, as it has from the start
    assert b.answer is True and not b.winfo_exists()
    b = box()
    monkeypatch.setattr(b, "focus_get", lambda: b.cancel_btn)  # the reader moved the focus to Cancel
    b._on_return()
    assert b.answer is False and not b.winfo_exists()
    parent.destroy()


@pytest.mark.parametrize("code", sorted(UI_LANGUAGES))
def test_the_take_back_question_fits_its_box_in_every_language(hidden_root, code):
    set_language(code)
    parent = tk.Toplevel(hidden_root)
    parent.withdraw()
    text = _(TAKE_BACK).format(date="2026-12-11")
    b = WarningBox(parent, "TASlation", text)
    b.withdraw()
    shown = str(b.message.cget("text"))
    assert _shows(b.message, text, b.text_width), code
    assert "2026-12-11" in shown  # never broken inside the date
    assert len(shown.split("\n")) >= 2
    b.destroy()
    parent.destroy()


# ------------------------------------------------------------------ Help and About
def _menu_app(root, calls: list[str]) -> SimpleNamespace:
    """The window as the groups (`ui.groups`) see it, each command recording its name."""
    app = SimpleNamespace(ui_lang_var=tk.StringVar(root, value="en"), _see_hidden=True, _see_through=None,
                          auto_var=tk.BooleanVar(root, value=True),
                          settings=SimpleNamespace(see_through_indicators=True))
    for name in ("open_caches", "review_names", "open_help", "open_notice", "open_updates", "open_about",
                 "open_settings", "_on_ui_language", "_on_close", "translate_now", "set_area"):
        setattr(app, name, lambda _n=name: calls.append(_n))
    return app


def _entries(menu: tk.Menu) -> list[tuple[str, str]]:
    return [(menu.type(i), str(menu.entrycget(i, "label")) if menu.type(i) != "separator" else "")
            for i in range(int(menu.index("end")) + 1)]


def _invoke(calls: list[str], menu: tk.Menu, label: str) -> str:
    calls.clear()
    menu.invoke(next(i for i in range(int(menu.index("end")) + 1)
                     if menu.type(i) != "separator" and str(menu.entrycget(i, "label")) == label))
    return calls[-1]


@pytest.mark.parametrize("code", ["en", "ja", "de"])
def test_help_is_the_last_group_and_alone_has_the_notice(hidden_root, code, monkeypatch):
    from taslation import devmeasure
    from taslation.ui import groups, see_menu

    monkeypatch.setattr(devmeasure, "available", lambda root=None: False)
    set_language(code)
    calls: list[str] = []
    app = _menu_app(hidden_root, calls)
    menu = tk.Menu(hidden_root, tearoff=0)
    see_menu.build_button(app, menu)
    assert [label for _kind, label in _entries(menu)][-2:] == [_("Tools"), _("Help")]
    help_menu = menu.nametowidget(menu.entrycget("end", "menu"))
    others = []
    for name in groups.NAMES[:-1]:
        other = tk.Menu(hidden_root, tearoff=0)
        groups.build(app, name, other)
        others += _entries(other)
        other.destroy()
    assert _entries(help_menu) == [("command", _("How to use...")), ("command", _("Legal notice...")),
                                   ("separator", ""), ("command", _("Check for updates...")),
                                   ("command", _("About TASlation"))]
    assert _invoke(calls, help_menu, _("How to use...")) == "open_help"
    assert _invoke(calls, help_menu, _("Legal notice...")) == "open_notice"
    assert _invoke(calls, help_menu, _("Check for updates...")) == "open_updates"
    assert all(_("Legal notice...") != label for _kind, label in _entries(menu) + others)
    assert _invoke(calls, help_menu, _("About TASlation")) == "open_about"
    if code == "ja":
        assert _("Help") == "ヘルプ" and _("About TASlation") == "TASlation について"
    menu.destroy()
    set_language("en")


def test_help_about_opens_with_the_state_folder(tmp_path, monkeypatch):
    made = []
    monkeypatch.setattr(about, "AboutDialog", lambda master, state_dir: made.append((master, state_dir)))
    window = SimpleNamespace(settings=Settings(state_dir=tmp_path / "state"))
    app_mod.App.open_about(window)
    assert made == [(window, tmp_path / "state")]  # (the offline guard's state goes with Copy details)


def test_the_about_dialog(tmp_path, monkeypatch, hidden_root):
    placed = []
    monkeypatch.setattr(about, "place_window", lambda win, parent=None: placed.append((win, parent)))
    state = tmp_path / "state folder"
    d = about.AboutDialog(hidden_root, state, root=ROOT)
    d.withdraw()
    assert placed == [(d, hidden_root)]  # centred over the window
    assert d.title() == "About TASlation" and d.resizable() == (False, False)
    assert d.version_text == f"Version {taslation.__version__}" and d.version_text in _texts(d)
    assert d.lines == ["Free software under the MIT licence", "Built with PLaMo",
                       "Your translations, notes and settings are kept in this folder:",
                       "More in the README and in docs/THIRD_PARTY.md (the projects TASlation uses and their licences):"]
    assert not any("offline" in text.lower() or "Ollama" in text for text in [*d.lines, *_texts(d)])
    # the licence and the credit together, the folder a block of its own below them
    assert [tuple(label.pack_info()["pady"]) for label in d._labels[:3]] == [(12, 0), (2, 0), (12, 2)]
    assert all(_shows(label, text, d.text_width) for label, text in zip(d._labels, d.lines))
    assert d.paths == [str(state), str(ROOT / "README.md"), str(ROOT / "PRIVACY.md"), str(ROOT / "docs" / "THIRD_PARTY.md")]
    assert [field.get() for field in d._fields] == d.paths  # each path in a line of its own ...
    assert all(str(field.cget("state")) == "readonly" for field in d._fields)  # ... selectable, never edited
    source = Path(about.__file__).read_text(encoding="utf-8")
    assert "webbrowser" not in source and "startfile" not in source  # nothing opens a browser or a file
    d.destroy()
    assert about.documents(tmp_path) == []  # an installed package without the source: the sentence names them
    d = about.AboutDialog(hidden_root, state, root=tmp_path)
    assert d.paths == [str(state)]
    assert d.lines[2] == "Your translations, notes and settings are kept in this folder:"
    d.destroy()


def test_the_version_is_that_of_the_program_files_that_run():
    # (not an installation's record: one of an earlier build beside the program said the old version after an update)
    assert about.version() == taslation.__version__ == errorlog.program_version()


def test_the_about_dialog_in_japanese_and_russian(tmp_path, hidden_root):
    for code, sentence in (("ja", "MIT ライセンスのフリーソフトウェアです"),
                           ("ru", "Свободная программа под лицензией MIT")):
        set_language(code)
        d = about.AboutDialog(hidden_root, tmp_path, root=ROOT)
        d.withdraw()
        assert sentence in d.lines and d.title() == _("About TASlation") != "About TASlation"
        assert all(_shows(label, text, d.text_width) for label, text in zip(d._labels, d.lines))
        assert _("Close") in _texts(d)
        d.destroy()
    set_language("en")
