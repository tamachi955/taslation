"""The writer of the earlier encrypted export, kept for the tests alone: TASlation reads such files still (an import
with their passphrase, `taslation.backup`) but no longer writes them - a book's translations and a series' dictionary
are exported as mangamod files (`taslation.packs`). The tests make the files an earlier version wrote with it, byte
for byte in that version's format (`backup`'s module docstring), to import them; it takes the helpers it shares with
the reader from `backup` itself, so the two cannot drift apart."""
from __future__ import annotations

import base64
import json
import os
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

from taslation import backup
from taslation.atomic import write_atomic

# the note the payload carried, as the earlier version wrote it
PAYLOAD_NOTE = ("The reader's own translations, page information, series sheets and series defaults of the books "
                "listed, for their own computers. No page images, no page text.")


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def encrypt(payload: bytes, passphrase: str) -> bytes:
    """*payload* compressed and encrypted with *passphrase*: the bytes of an export file (`backup.KDF` as it is when
    called, so that a test may make the key cheaper)."""
    aesgcm = backup._aesgcm()
    backup.check_passphrase(passphrase)
    if len(payload) > backup.MAX_PAYLOAD:
        raise backup.TooLarge("the cache is larger than TASlation reads back; it cannot be exported")
    kdf = dict(backup.KDF)
    if not backup._kdf_ok(kdf):  # never write a file the reader would refuse
        raise backup.BackupError("the scrypt parameters are outside what TASlation reads back")
    salt, nonce = os.urandom(backup.SALT_BYTES), os.urandom(backup.NONCE_BYTES)
    header = {"kdf": kdf, "salt": _b64(salt), "nonce": _b64(nonce)}
    sealed = aesgcm(backup._key(passphrase, salt, kdf)).encrypt(nonce, zlib.compress(payload, 9),
                                                                backup._associated(header))
    return backup.MAGIC + b"\n" + json.dumps({**header, "data": _b64(sealed)}).encode("ascii") + b"\n"


@dataclass
class Exported:
    """What an export wrote: the books (a cache in one language each) and their pages, the files of page information,
    the series sheets and the series' defaults that went with them, and how many such files could not be read here and
    were left out."""

    books: int = 0
    pages: int = 0
    annotations: int = 0
    sheets: int = 0
    left_out: int = 0
    defaults: int = 0


def _no_store_file(out: Path, folders: Iterable[tuple[Path, str]]) -> None:
    """BackupError when *out* would take the place of a file of one of the stores' *folders*."""
    for folder, what in folders:
        if out.suffix.lower() == ".json" and out.resolve().parent == Path(folder).resolve():
            raise backup.BackupError(f"{out} would take the place of {what}; write the export somewhere else")


def export_books(stores: Any, books: Sequence[tuple[str, str]], path: Path | str, passphrase: str) -> Exported:
    """Write the caches of *books* ((book, language) pairs; one given twice is written once) to *path*, encrypted with
    *passphrase*, in one file, as the earlier version did: with *stores* a `rename.Stores`, each with the book's page
    information, the series sheet the book reads in that language and its series' defaults, where it has such files;
    a `cache.CacheStore` alone carries the caches alone. BackupError (TooLarge over the caps), and nothing written,
    when a book has no cache in its language or it cannot be read, or the books are more than one file takes; a file
    of page information, a sheet or a series' defaults that cannot be read here is left out and counted."""
    from taslation.annotations import series_id, series_of
    from taslation.cache import BookCache, language_key
    from taslation.notes import sheet_key

    backup.require()
    backup.check_passphrase(passphrase)
    out = Path(path)
    if out.is_dir():
        raise backup.BackupError(f"{out} is a folder; give the name of the file to write")
    cache_store, marks_store, sheet_store = backup._parts(stores)
    defaults_store = backup._defaults_store(marks_store)
    wanted: dict[tuple[str, str], tuple[str, str]] = {}
    for book, language in books:
        wanted.setdefault((book, language_key(language)), (book, language))
    if not wanted:
        raise backup.BackupError("nothing to export")
    if len(wanted) > backup.MAX_BOOKS:
        raise backup.TooLarge(f"more than {backup.MAX_BOOKS} books cannot go in one file; export fewer at a time")
    sources = [(book, language, backup.cache_file(cache_store, book, language)) for book, language in wanted.values()]
    if any(out.resolve() == source.resolve() for _book, _language, source in sources):
        raise backup.BackupError(f"{out} is the cache itself; write the export somewhere else")
    _no_store_file(out, [(cache_store.cache_dir, "a cache in the cache folder"),
                         *([(marks_store.annotations_dir, "a book's page information in its folder")] if marks_store
                           else []),
                         *([(sheet_store.glossary_dir, "a series sheet in its folder")] if sheet_store else [])])
    done = Exported()
    entries: list[dict[str, Any]] = []
    marks: list[dict[str, Any]] = []
    sheets: list[dict[str, Any]] = []
    defaults: list[dict[str, Any]] = []
    marks_at: dict[str, int | None] = {}
    sheets_at: dict[tuple[str, str], int | None] = {}
    defaults_at: dict[str, int | None] = {}
    for book, _language, source in sources:
        try:
            cache = BookCache.load(source)
        except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as e:
            raise backup.BackupError(f"the cache of {book!r} cannot be read: {e}") from None
        if len(cache.pages) > backup.MAX_PAGES or any(
                len(page.bubbles) > backup.MAX_BUBBLES_PER_PAGE or any(backup._bubble_over(b) for b in page.bubbles)
                for page in cache.pages):
            raise backup.TooLarge(f"the cache of {book!r} holds more than TASlation imports; it cannot be exported")
        done.pages += len(cache)
        if done.pages > backup.MAX_TOTAL_PAGES:
            raise backup.TooLarge(f"more than {backup.MAX_TOTAL_PAGES} pages cannot go in one file")
        entry: dict[str, Any] = {"cache": cache.to_json()}
        if marks_store is not None:
            if book not in marks_at:
                marks_at[book] = None
                try:
                    _path, found = backup._marks_here(marks_store, book)
                except backup._LeftOut:
                    found, done.left_out = None, done.left_out + 1
                if found is not None and not backup._marks_empty(found):
                    marks_at[book] = len(marks)
                    marks.append(found.to_json())
            if marks_at[book] is not None:
                entry["annotations"] = marks_at[book]
        if sheet_store is not None:
            series = sheet_key(sheet_store, book)
            key = (series, language_key(cache.language))
            if key not in sheets_at:
                sheets_at[key] = None
                try:
                    _path, sheet = backup._sheet_here(sheet_store, series, cache.language)
                except backup._LeftOut:
                    sheet, done.left_out = None, done.left_out + 1
                if sheet is not None and not sheet.is_empty:
                    sheets_at[key] = len(sheets)
                    sheets.append(sheet.to_json())
            if sheets_at[key] is not None:
                entry["sheet"] = sheets_at[key]
        own_series = series_of(book) if defaults_store is not None else ""
        if own_series:
            defaults_key = series_id(own_series)
            if defaults_key not in defaults_at:
                defaults_at[defaults_key] = None
                try:
                    _path, found_defaults = backup._defaults_here(defaults_store, own_series)
                except backup._LeftOut:
                    found_defaults, done.left_out = None, done.left_out + 1
                if found_defaults is not None and not found_defaults.is_empty:
                    defaults_at[defaults_key] = len(defaults)
                    defaults.append(found_defaults.to_json())
            if defaults_at[defaults_key] is not None:
                entry["defaults"] = defaults_at[defaults_key]
        entries.append(entry)
    payload = json.dumps({"schema": backup.PAYLOAD_SCHEMA, "app": "taslation", "kind": "export", "note": PAYLOAD_NOTE,
                          "books": entries, "annotations": marks, "sheets": sheets, "defaults": defaults},
                         ensure_ascii=False).encode("utf-8")
    if len(payload) > backup.MAX_PAYLOAD and len(entries) > 1:
        raise backup.TooLarge("these books are larger than TASlation reads back from one file; export fewer at a time")
    write_atomic(out, encrypt(payload, passphrase))
    done.books, done.annotations, done.sheets, done.defaults = len(entries), len(marks), len(sheets), len(defaults)
    return done


def export_cache(stores: Any, book: str, path: Path | str, passphrase: str, language: str = "English") -> int:
    """Write the cache of *book* in *language* to *path*, encrypted with *passphrase* (`export_books`); returns its
    page count."""
    return export_books(stores, [(book, language)], path, passphrase).pages


def import_cache(stores: Any, path: Path | str, passphrase: str, replace: bool = False,
                 keep_corrections: bool = True) -> tuple[str, int]:
    """Read an export file into *stores*, all of it (`backup.open_export`, `backup.apply_import`); returns the first
    book and the number of pages read."""
    opened = backup.open_export(path, passphrase)
    backup.apply_import(stores, opened, replace=replace, keep_corrections=keep_corrections)
    return opened.held[0].book, sum(h.pages for h in opened.held)


__all__ = ["PAYLOAD_NOTE", "encrypt", "Exported", "export_books", "export_cache", "import_cache"]
