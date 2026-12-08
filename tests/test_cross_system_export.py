"""A reader's translations carried from one system to another by the encrypted export (`taslation.backup`): the saved
files themselves do not move - Windows seals them with DPAPI for one Windows user on one computer, Linux and macOS
with a key the user's secret store keeps (`taslation.protect`) -, so the export is what does, and this is shown with
real files made on each system by its own code: tests/fixtures/export-from-windows.taslation-cache, made on Windows,
export-from-linux.taslation-cache, made on Linux, and export-from-macos.taslation-cache, made on macOS, each read on
every system (its own too; a file not committed yet skips, saying so). The book in them is invented and drawn the same
way everywhere (tests/cross_system_export.py, which made them).

For each file: its format is the one this version writes and reads (the first line, the header's fields, scrypt's
parameters, the salt's and the nonce's lengths, the payload's version and parts), so that a silent change of the
format fails here; its pages drawn here are the maker's very pixels, and the fingerprints computed of them here are
bit for bit the ones the maker's system computed (the cache finds a page by them: a difference is a finding, and its
distance is said); the passphrase typed another way - a Japanese input method's full-width spaces, the accent typed
apart, a no-break space - opens it, and one letter otherwise does not; imported here, its every part is in the stores,
sealed again in this system's way (DPAPI on Windows, the secret store's key elsewhere; a real Secret Service in the
Linux workflow's step that has one, a real keychain in the macOS workflow's), and holds what the same book made here
holds; the cache answers the page drawn here - found by its fingerprint, the invented lines lettered, nothing read and
nothing asked of a model; and with no secret store the import refuses as every save does, writes nothing and says why.

On the Linux workflow's X leg, a measurement: the page shown by a stand-in viewer at half its size and captured
through the X server, against its fingerprint computed directly and the one the Windows file holds (a notice in the
run's log; asserted only within the cache's lookup width). The same on GitHub's macOS runner, captured through the
window server (ScreenCaptureKit's frame, else CGWindowListCreateImage) at the display's backing scale."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("cryptography")

import cross_system_export as made  # noqa: E402
from conftest import x11_reachable  # noqa: E402
from helpers import EN_TEXTS, FakeOcr, store_json  # noqa: E402
from PIL import Image  # noqa: E402

from taslation import backup, fingerprint, netguard, osys, protect  # noqa: E402
from taslation.config import Settings  # noqa: E402
from taslation.osys import keystore  # noqa: E402

LOOKUP_WIDTH = Settings().fingerprint_max_distance  # the bits within which the cache takes a page for one it holds
CORNER_PX = 24  # (macOS) how near a corner of the capture a differing pixel is said to lie
_PAYLOADS: dict[Path, bytes] = {}  # (each file's payload, decrypted once: a key costs about half a second)


def _payload(path: Path) -> bytes:
    if path not in _PAYLOADS:
        _PAYLOADS[path] = backup.decrypt(path.read_bytes(), made.TEST_PASSPHRASE)
    return _PAYLOADS[path]


def _made_with(path: Path) -> dict:
    """What the file at *path* was made with (the maker's note beside it)."""
    return json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))


@pytest.fixture(params=made.SYSTEMS, ids=[f"made-on-{system}" for system in made.SYSTEMS])
def export_file(request) -> Path:
    """The export file made on each system, as the repository keeps it; skipped, saying so, while it is not there."""
    path = made.fixture_path(request.param)
    if not path.is_file():
        pytest.skip(f"the export made on {request.param} is not in the repository yet (tests/fixtures/{path.name}): "
                    f"the workflow of that system writes one at each run, kept with its output, to be committed once "
                    f"(docs/DEVELOPMENT.md, \"An export between systems\")")
    return path


def _systems(path: Path) -> str:
    return f"made on {_made_with(path)['made_on']}, read on {made.this_system()}"


# ------------------------------------------------------------------ the file
def test_the_file_is_in_the_format_this_version_writes_and_reads(export_file):
    blob = export_file.read_bytes()
    first, _, rest = blob.partition(b"\n")
    assert first == backup.MAGIC == b"TASLATION-CACHE-1"
    assert b"\r" not in blob and rest.endswith(b"\n") and b"\n" not in rest[:-1]  # (one line each, kept byte for byte)
    header = json.loads(rest)
    assert list(header) == ["kdf", "salt", "nonce", "data"]
    assert header["kdf"] == {"name": "scrypt", "n": 2 ** 17, "r": 8, "p": 1} == backup.KDF, _systems(export_file)
    salt, nonce, sealed = (base64.b64decode(header[k], validate=True) for k in ("salt", "nonce", "data"))
    assert (len(salt), len(nonce)) == (16, 12) == (backup.SALT_BYTES, backup.NONCE_BYTES)
    assert len(sealed) > backup.TAG_BYTES
    # what this version writes now has that very form (a key's cost: the real parameters)
    fresh_first, _, fresh_rest = backup.encrypt(b"{}", made.TEST_PASSPHRASE).partition(b"\n")
    fresh = json.loads(fresh_rest)
    assert fresh_first == first and list(fresh) == list(header) and fresh["kdf"] == header["kdf"]
    assert {k: len(base64.b64decode(fresh[k])) for k in ("salt", "nonce")} == {"salt": 16, "nonce": 12}

    data = json.loads(_payload(export_file))
    assert set(data) == {"schema", "app", "kind", "note", "books", "annotations", "sheets", "defaults"}
    assert (data["schema"], data["app"], data["kind"]) == (backup.PAYLOAD_SCHEMA, "taslation", "export") == (
        2, "taslation", "export")
    (entry,) = data["books"]
    assert entry.keys() == {"cache", "annotations", "sheet", "defaults"}  # every part of schema 2
    assert [len(data[k]) for k in ("annotations", "sheets", "defaults")] == [1, 1, 1]
    cache = entry["cache"]
    assert (cache["book"], cache["model"], cache["language"]) == (made.BOOK, made.MODEL, made.LANGUAGE)
    assert len(cache["pages"]) == len(made.PAGES) and cache["lines"]["rings"] and cache["title"] == made.SERIES

    note = _made_with(export_file)
    assert note["made_on"] == export_file.stem.removeprefix("export-from-")  # (the system its name says)
    assert note["kdf"] == header["kdf"] and note["book"] == made.BOOK
    assert made.TEST_PASSPHRASE not in export_file.with_suffix(".json").read_text(encoding="utf-8")


def test_the_pages_drawn_here_are_the_maker_s_pixels_and_fingerprints_bit_for_bit(export_file):
    """The pixels first (drawn in whole numbers: the same everywhere, or the comparison after would mean nothing),
    then the fingerprints OpenCV computes of them here against those the maker's system computed, as the file's cache
    holds them. A difference is a finding about the fingerprint across systems: its distance in bits is said, against
    the cache's lookup width."""
    note = _made_with(export_file)
    cache = json.loads(_payload(export_file))["books"][0]["cache"]
    stored = [(p["fp"], p["aspect"]) for p in sorted(cache["pages"], key=lambda p: p["seq"])]
    for i, page in enumerate(note["pages"]):
        assert made.pixels_sha256(made.frame_pixels(i)) == page["pixels_sha256"], (
            f"page {i} is drawn otherwise here than where the file was made ({_systems(export_file)})")
    here = [made.unit_of(i) for i in range(len(made.PAGES))]
    distances = [fingerprint.hamming(unit.fingerprint, fp) for unit, (fp, _aspect) in zip(here, stored)]
    assert [fp for fp, _aspect in stored] == [p["fingerprint"] for p in note["pages"]]
    assert distances == [0] * len(made.PAGES), (
        f"a finding: the fingerprints of the same pixels differ between systems by {distances} bits of "
        f"{fingerprint.FINGERPRINT_BITS} (the cache's lookup takes up to {LOOKUP_WIDTH}); {_systems(export_file)}, "
        f"there with OpenCV {note['opencv']} and NumPy {note['numpy']}")
    assert [round(unit.aspect, 4) for unit in here] == [aspect for _fp, aspect in stored]
    assert [list(unit.box) for unit in here] == [page["box"] for page in note["pages"]]


VARIANTS = {  # the test passphrase as it may be typed on another system: one key (`backup._normal`)
    "full-width-spaces": made.TEST_PASSPHRASE.replace(" ", made.FULL_WIDTH_SPACE),
    "accent-typed-apart": unicodedata.normalize("NFD", made.TEST_PASSPHRASE),
    "no-break-spaces-and-accent-apart": unicodedata.normalize(
        "NFD", made.TEST_PASSPHRASE.replace(" ", made.NO_BREAK_SPACE)),
    "as-typed-when-made": made.TYPED_WHEN_MADE,
}


@pytest.mark.parametrize("typed", list(VARIANTS.values()), ids=list(VARIANTS))
def test_the_passphrase_typed_another_way_opens_the_other_system_s_file(export_file, typed):
    assert typed != made.TEST_PASSPHRASE
    assert backup.decrypt(export_file.read_bytes(), typed) == _payload(export_file), _systems(export_file)


def test_a_passphrase_one_letter_otherwise_does_not_open_it(export_file):
    with pytest.raises(backup.WrongPassphrase):
        backup.decrypt(export_file.read_bytes(), made.TEST_PASSPHRASE.replace("é", "e"))  # (NFC keeps the accent)


# ------------------------------------------------------------------ imported here
def _sealed_this_system_s_way(root: Path) -> list[Path]:
    """The files under *root*, each checked: sealed as this system seals saved files (Windows: DPAPI's header;
    elsewhere: the key format's), and readable through the stores' own reading."""
    header = protect.HEADER if osys.family() == osys.WINDOWS else protect.KEY_HEADER
    files = sorted(p for p in root.rglob("*") if p.is_file())
    for path in files:
        data = path.read_bytes()
        assert data.startswith(header), (path.name, data[:40])
        assert store_json(path)["schema"] == 1
    return files


def test_imported_here_it_is_sealed_this_system_s_way_and_holds_what_the_book_made_here_holds(export_file, tmp_path):
    stores = made.stores_in(tmp_path / "state")
    opened = backup.open_export(export_file, made.TEST_PASSPHRASE)
    (held,) = opened.held
    assert (held.book, held.pages, held.annotations, held.sheet, held.defaults) == (
        made.BOOK, len(made.PAGES), True, made.SERIES, made.SERIES)
    result = backup.apply_import(stores, opened)
    assert (result.added, result.annotations_added, result.sheets_added, result.defaults_added) == (
        len(made.PAGES), 1, 1, 1)
    files = _sealed_this_system_s_way(tmp_path / "state")
    assert {p.parent.name for p in files} == {"cache", "annotations", "glossary", "series"}  # (every part)

    here = made.stores_in(tmp_path / "made-here")
    made.build(here)  # the same book, made by this system's code from the same inputs
    assert made.facts(stores) == made.facts(here), _systems(export_file)


def test_the_imported_cache_gives_the_invented_lines_of_the_page_drawn_here(export_file, settings):
    """Each page drawn here, read by the pipeline as the window reads a frame of the viewer: found in the imported
    cache by the fingerprint computed here, its lines from the cache, lettered where its bubbles are - no line read,
    nothing asked of the translator. The imported page information is found for it too."""
    from test_page_units import StandInDetector

    from taslation.pipeline import Pipeline
    from taslation.translate import DictTranslator

    stores = made.stores_in(settings.state_dir)
    backup.apply_import(stores, backup.open_export(export_file, made.TEST_PASSPHRASE))
    settings.detect_dark_bubbles = settings.detect_text_blocks = False
    cache = stores.cache.open(made.BOOK, made.MODEL, made.LANGUAGE)
    ocr, tr, detector = FakeOcr(), DictTranslator(EN_TEXTS, default="ok"), StandInDetector([])
    pipeline = Pipeline(settings, ocr=ocr, translator=tr, cache=cache, detector=detector)
    marks = stores.annotations.open(made.BOOK)
    for i, page in enumerate(made.PAGES):
        drawn = [made.frame_box(b.box) for b in page.bubbles]
        detector.boxes = list(drawn)
        result = pipeline.process(Image.fromarray(made.frame_pixels(i)))
        assert (result.cache_hits, result.cache_misses) == (1, 0), (i, result.notes, _systems(export_file))
        got = {}
        for r in result.translated:
            assert r.from_cache, (i, r.translated_text)
            nearest = min(range(len(drawn)), key=lambda k: sum(abs(a - b) for a, b in zip(r.bbox, drawn[k])))
            assert all(abs(a - b) <= 4 for a, b in zip(r.bbox, drawn[nearest])), (i, r.bbox, drawn)
            got[nearest] = r.translated_text
        assert got == {k: b.text for k, b in enumerate(page.bubbles)}, (i, _systems(export_file))
        unit = made.unit_of(i)
        assert (marks.lookup(unit.fingerprint, unit.aspect, 6) is not None) is (i in (0, 1)), i  # (pages 0, 1 marked)
        assert fingerprint.hamming(marks.sequence[i][0], unit.fingerprint) == 0, i  # (the order the pages were seen in)
    assert ocr.calls == 0 and tr.calls == []
    first = made.unit_of(0)
    note = marks.lookup(first.fingerprint, first.aspect, 6).note_at(
        first.normalize(made.frame_box(made.PAGES[0].bubbles[1].box)))
    assert (note.speaker, note.subject) == ("Mina", "she")


def _no_secret_store(monkeypatch, tmp_path) -> None:
    """Linux with no Secret Service (tests/test_keeping_work.py's way): the real store's code asked over a session bus
    that is not there - a path in the test's own folder, so no store of a person's is ever asked."""
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)  # (protect's: the key format)
    monkeypatch.setattr(keystore, "family", lambda platform=None: osys.LINUX)  # (the store's: the Secret Service)
    monkeypatch.delenv(keystore.STORE_ENV, raising=False)
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", f"unix:path={tmp_path / 'no-session-bus'}")
    keystore.forget()


def test_with_no_secret_store_the_import_refuses_as_saves_do_writes_nothing_and_says_why(export_file, monkeypatch,
                                                                                         tmp_path):
    from taslation.cli import main

    _no_secret_store(monkeypatch, tmp_path)
    try:
        assert "no secret store answered" in protect.missing()
        opened = backup.open_export(export_file, made.TEST_PASSPHRASE)  # (reading it needs no store)
        stores = made.stores_in(tmp_path / "state")
        with pytest.raises(protect.Unavailable) as refused:
            backup.apply_import(stores, opened)
        said = str(refused.value)
        assert "cannot protect saved files" in said and "no secret store answered" in said, said
        assert "nothing was written" in said, said
        assert not [p for p in (tmp_path / "state").rglob("*") if p.is_file()]

        # the command: one line on its error output, its exit, and nothing in the stores' folders
        state = tmp_path / "cli-state"
        monkeypatch.setenv("TASLATION_STATE_DIR", str(state))
        monkeypatch.setenv(backup.PASSPHRASE_ENV, made.TEST_PASSPHRASE)
        monkeypatch.setattr("getpass.getpass", lambda *_a, **_k: pytest.fail("asked for a passphrase"))
        with pytest.raises(SystemExit) as ended:
            main(["cache", "import", str(export_file)])
        line = str(ended.value.code)
        assert line.startswith("error: this system cannot protect saved files (no secret store answered"), line
        assert "nothing was written" in line and "\n" not in line, line
        stored = [p for folder in protect.STORE_FOLDERS for p in (state / folder).rglob("*") if p.is_file()]
        assert not stored and not [p for p in (state / "annotations").rglob("*") if p.is_file()], stored
    finally:
        netguard.uninstall()
        keystore.forget()


@pytest.mark.skipif(sys.platform != "linux" or os.environ.get("TASLATION_TEST_SECRET_SERVICE") != "1",
                    reason="Linux only, with a Secret Service of the run's own (TASLATION_TEST_SECRET_SERVICE=1)")
def test_imported_with_the_real_secret_service_its_files_open_in_another_process(export_file, monkeypatch, tmp_path):
    """(The Linux workflow's step with a GNOME Keyring of the run's own) The import's files sealed with the key the
    Secret Service keeps: another process, which has nothing of this one's memory, opens each of them."""
    _imported_files_open_in_another_process(export_file, monkeypatch, tmp_path, keystore.SECRET_SERVICE)


@pytest.mark.skipif(sys.platform != "darwin" or os.environ.get("TASLATION_TEST_KEYCHAIN") != "1",
                    reason="macOS only, with a keychain of the run's own (TASLATION_TEST_KEYCHAIN=1)")
def test_imported_with_the_real_keychain_its_files_open_in_another_process(export_file, monkeypatch, tmp_path):
    """(The macOS workflow's step with a keychain of the run's own, its default and only one) The import's files
    sealed with the key the Keychain keeps: another process opens each of them."""
    _imported_files_open_in_another_process(export_file, monkeypatch, tmp_path, keystore.KEYCHAIN)


def _imported_files_open_in_another_process(export_file: Path, monkeypatch, tmp_path: Path, store: str) -> None:
    monkeypatch.setenv(keystore.STORE_ENV, store)
    keystore.forget()
    try:
        stores = made.stores_in(tmp_path / "state")
        backup.apply_import(stores, backup.open_export(export_file, made.TEST_PASSPHRASE))
        files = _sealed_this_system_s_way(tmp_path / "state")
        assert len(files) == 4
        code = ("import json, sys; from taslation import protect; "
                "print(json.dumps([json.loads(protect.read(p))['schema'] for p in sys.argv[1:]]))")
        env = {**os.environ, keystore.STORE_ENV: store}
        done = subprocess.run([sys.executable, "-c", code, *map(str, files)], env=env, capture_output=True, text=True,
                              timeout=60)
        assert done.returncode == 0 and json.loads(done.stdout) == [1] * len(files), done.stderr[-2000:]
        assert made.facts(stores)["cache"]["pages"][0]["bubbles"][0]["text"] == made.PAGES[0].bubbles[0].text
    finally:
        keystore.forget()


# ------------------------------------------------------------------ on the X leg: a measurement
STANDIN = r"""
import json, sys, tkinter as tk

root = tk.Tk(className="standin")
root.title(sys.argv[1])
image = tk.PhotoImage(file=sys.argv[2])
root.geometry(f"{image.width()}x{image.height()}+60+60")
canvas = tk.Canvas(root, width=image.width(), height=image.height(), highlightthickness=0, borderwidth=0,
                   background="#2b2b2b")
canvas.create_image(0, 0, image=image, anchor="nw")
canvas.pack()
root.update()
for _ in range(1000):
    if canvas.winfo_viewable():
        break
    root.after(10)
    root.update()
root.update()
print(json.dumps({"canvas": canvas.winfo_id(), "width": canvas.winfo_width(), "height": canvas.winfo_height()}),
      flush=True)
root.tk.createfilehandler(sys.stdin, tk.READABLE, lambda *_args: root.destroy())
root.mainloop()
"""


def _captured(png: Path, size: tuple[int, int], errors: Path) -> np.ndarray:
    """The stand-in viewer (`STANDIN`, a process of its own) showing *png*, captured through the X server as the
    window captures the viewer (`capture.x11.desktop.capture_window`: the window's own pixels), once two captures in a
    row agree and the paper is in them; the stand-in is closed after."""
    import select

    from taslation.capture import CaptureError
    from taslation.capture.x11 import desktop

    with errors.open("w+", encoding="utf-8") as err:
        proc = subprocess.Popen([sys.executable, "-c", STANDIN, "Stand-in reader - export check", str(png)],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True)
        try:
            ready, _, _ = select.select([proc.stdout], [], [], 30)
            line = proc.stdout.readline() if ready else ""
            err.flush()
            err.seek(0)
            assert line, f"the stand-in said nothing (exit code {proc.poll()}): {err.read()[-3000:]}"
            facts = json.loads(line)
            last, end = None, time.monotonic() + 15
            while time.monotonic() < end:
                try:
                    shot = np.asarray(desktop.capture_window(facts["canvas"]).convert("RGB"))
                except CaptureError:
                    shot = None
                if (shot is not None and last is not None and shot.shape[1::-1] == size
                        and np.array_equal(shot, last) and (shot > 200).mean() > 0.2):
                    return shot
                last = shot
                time.sleep(0.25)
            raise AssertionError(f"no settled capture of the stand-in in 15 s: {facts}, the last one "
                                 f"{None if last is None else last.shape}")
        finally:
            try:
                proc.stdin.write("quit\n")
                proc.stdin.flush()
                proc.wait(10)
            except (OSError, subprocess.TimeoutExpired):
                proc.kill()
                proc.wait(5)
            for pipe in (proc.stdin, proc.stdout):
                try:
                    pipe.close()
                except OSError:
                    pass


@pytest.mark.skipif(not x11_reachable(),
                    reason="no X server (the page captured through X is measured on the Linux workflow's Xvfb)")
def test_on_x11_a_page_captured_from_a_stand_in_viewer_is_found_within_the_lookup_width(tmp_path, capsys):
    """A measurement rather than a gate: each page at half its size (the viewer in a smaller window) shown by a Tk
    stand-in viewer and captured through the X server; its fingerprint against the same half-size drawing's computed
    directly (what the capture changes) and against the page as the export made on Windows holds it, at its full
    size (what the cache finds a page by, made on the other system at another window size). The distances are said
    in the run's log (a notice); only that they lie within the cache's lookup width is asserted."""
    from taslation.capture.x11 import stream

    source = made.fixture_path("windows")
    data = json.loads(_payload(source))
    held = sorted(data["books"][0]["cache"]["pages"], key=lambda p: p["seq"])
    cache = backup.open_export(source, made.TEST_PASSPHRASE).caches[0]
    said, worst = [], 0
    try:
        for i in range(len(made.PAGES)):
            drawing = made.half_size(made.frame_pixels(i))
            png = tmp_path / f"page-{i}.png"
            Image.fromarray(drawing).save(png)
            shot = _captured(png, drawing.shape[1::-1], tmp_path / f"standin-{i}-errors.txt")
            differ = np.abs(shot.astype(np.int16) - drawing.astype(np.int16)).max(axis=2)
            direct, captured = made.unit_of(i, drawing), made.unit_of(i, shot)
            to_direct = fingerprint.hamming(captured.fingerprint, direct.fingerprint)
            to_held = fingerprint.hamming(captured.fingerprint, held[i]["fp"])
            found = cache.lookup(captured.fingerprint, captured.aspect, LOOKUP_WIDTH)
            said.append(f"page {i}: {int((differ > 0).sum())} of {differ.size} pixels differ from the drawing "
                        f"(by {int(differ.max())} at most); fingerprint {to_direct}/{fingerprint.FINGERPRINT_BITS} "
                        f"from the same drawing computed directly, {to_held} from the export made on Windows at full "
                        f"size; found in its cache: {'page ' + str(found[0].seq) if found else 'no'}")
            worst = max(worst, to_direct, to_held)
    finally:
        stream.close(wait=True)  # (the frames of the stand-in a capture began: `capture.x11.stream`)
    with capsys.disabled():  # (on the run's own output, at a line's start: the runner takes it for a notice)
        print("\n::notice title=Pages captured through X (lookup width "
              f"{LOOKUP_WIDTH} of {fingerprint.FINGERPRINT_BITS} bits)::" + " | ".join(said), flush=True)
    assert worst <= LOOKUP_WIDTH, said


# ------------------------------------------------------------------ on macOS: the same measurement
# (Tk's stand-in in a child Python of its own: Cocoa makes a process's windows on its main thread, and the suite's own
# process opens none on macOS. Its facts are the canvas's place in points and its process, by which its window is
# found.)
MAC_STANDIN = r"""
import json, os, select, sys, tkinter as tk

root = tk.Tk(className="standin")
root.title(sys.argv[1])
image = tk.PhotoImage(file=sys.argv[2])
root.geometry(f"{image.width()}x{image.height()}+60+60")
canvas = tk.Canvas(root, width=image.width(), height=image.height(), highlightthickness=0, borderwidth=0,
                   background="#2b2b2b")
canvas.create_image(0, 0, image=image, anchor="nw")
canvas.pack()
root.update()
for _ in range(1000):
    if canvas.winfo_viewable():
        break
    root.after(10)
    root.update()
root.update()
print(json.dumps({"pid": os.getpid(), "x": canvas.winfo_rootx(), "y": canvas.winfo_rooty(),
                  "width": canvas.winfo_width(), "height": canvas.winfo_height()}), flush=True)


def look():  # (any line, or the end of stdin, ends it)
    if select.select([sys.stdin], [], [], 0)[0]:
        root.destroy()
        return
    root.after(50, look)


root.after(50, look)
root.mainloop()
"""


def _captured_on_macos(png: Path, size: tuple[int, int], errors: Path) -> tuple[np.ndarray, str, float]:
    """The stand-in viewer (`MAC_STANDIN`) showing *png*, captured as the window captures the viewer on macOS
    (`capture.macos.desktop.capture_window`: all of its window at its display's backing scale), its canvas cut from it
    and brought to *size* where the scale is not 1 (a mean of each scale x scale pixels: what doubling undoes), once two
    captures in a row agree and the paper is in them: (the pixels, the route that gave them, the scale). The stand-in is
    closed after."""
    import select

    from taslation.capture import CaptureError
    from taslation.capture.macos import desktop

    with errors.open("w+", encoding="utf-8") as err:
        proc = subprocess.Popen([sys.executable, "-c", MAC_STANDIN, "Stand-in reader - export check", str(png)],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True)
        try:
            ready, _, _ = select.select([proc.stdout], [], [], 30)
            line = proc.stdout.readline() if ready else ""
            err.flush()
            err.seek(0)
            assert line, f"the stand-in said nothing (exit code {proc.poll()}): {err.read()[-3000:]}"
            facts = json.loads(line)
            found: list = []
            end = time.monotonic() + 15
            while not found and time.monotonic() < end:
                found = [w for w in desktop.list_windows() if w.pid == facts["pid"]]
                time.sleep(0.1)
            assert found, f"the stand-in's window is not listed: {facts}"
            hwnd = found[0].hwnd
            last, end = None, time.monotonic() + 15
            while time.monotonic() < end:
                try:
                    image = desktop.capture_window(hwnd)
                    left, top, right, _bottom = desktop.window_rect(hwnd)
                    scale = image.width / (right - left)
                    x, y = facts["x"] - left, facts["y"] - top
                    box = tuple(round(v * scale) for v in (x, y, x + facts["width"], y + facts["height"]))
                    cut = image.crop(box)
                    if cut.size != size:
                        cut = cut.resize(size, Image.Resampling.BOX)
                    shot = np.asarray(cut.convert("RGB"))
                except CaptureError:
                    shot = None
                if (shot is not None and last is not None and np.array_equal(shot, last)
                        and (shot > 200).mean() > 0.2):
                    route = "ScreenCaptureKit" if desktop.captured_frame(hwnd) is not None else \
                        "CGWindowListCreateImage"
                    return shot, route, scale
                last = shot
                time.sleep(0.25)
            raise AssertionError(f"no settled capture of the stand-in in 15 s: {facts}, the last one "
                                 f"{None if last is None else last.shape}")
        finally:
            try:
                proc.stdin.write("quit\n")
                proc.stdin.flush()
                proc.wait(10)
            except (OSError, subprocess.TimeoutExpired):
                proc.kill()
                proc.wait(5)
            for pipe in (proc.stdin, proc.stdout):
                try:
                    pipe.close()
                except OSError:
                    pass


def test_on_macos_a_page_captured_from_a_stand_in_viewer_is_found_within_the_lookup_width(mac_desktop, tmp_path,
                                                                                          capsys):
    """The X leg's measurement on macOS: each page at half its size shown by a Tk stand-in viewer and captured
    through the window server as the window captures the viewer there, against the same drawing's fingerprint computed
    directly and the page as the export made on Windows holds it. The distances, the route and the backing scale are
    said in the run's log; only that the distances lie within the cache's lookup width is asserted. The runner's
    display is of 1 pixel a point: on a Retina display (2) the capture is twice the drawing's size, Tk draws the page
    doubled, and the cut is brought back to the drawing's size by the mean of each 2 x 2 pixels - the drawing itself
    where the doubling repeated each pixel, a smoothed one where Tk smoothed it."""
    from taslation.capture.macos import stream

    source = made.fixture_path("windows")
    data = json.loads(_payload(source))
    held = sorted(data["books"][0]["cache"]["pages"], key=lambda p: p["seq"])
    cache = backup.open_export(source, made.TEST_PASSPHRASE).caches[0]
    said, worst = [], 0
    try:
        for i in range(len(made.PAGES)):
            drawing = made.half_size(made.frame_pixels(i))
            png = tmp_path / f"page-{i}.png"
            Image.fromarray(drawing).save(png)
            shot, route, scale = _captured_on_macos(png, drawing.shape[1::-1], tmp_path / f"standin-{i}-errors.txt")
            differ = np.abs(shot.astype(np.int16) - drawing.astype(np.int16)).max(axis=2)
            # (where they lie: ci/linux-24 found the same 178 on every page, none near a top corner and all near a
            # bottom one - the window's rounded bottom corners, which the canvas reaches at the window's foot; a
            # viewer's page does not reach them, so nothing is done about them: docs/DEVELOPMENT.md)
            ys, xs = np.nonzero(differ)
            high, wide = differ.shape
            near = (np.minimum(ys, high - 1 - ys) < CORNER_PX) & (np.minimum(xs, wide - 1 - xs) < CORNER_PX)
            top = ys < high // 2
            where = (f"{int((near & top).sum())} within {CORNER_PX} pixels of a top corner, "
                     f"{int((near & ~top).sum())} of a bottom one")
            direct, captured = made.unit_of(i, drawing), made.unit_of(i, shot)
            to_direct = fingerprint.hamming(captured.fingerprint, direct.fingerprint)
            to_held = fingerprint.hamming(captured.fingerprint, held[i]["fp"])
            found = cache.lookup(captured.fingerprint, captured.aspect, LOOKUP_WIDTH)
            said.append(f"page {i} ({route}, {scale:g} pixels a point): {int((differ > 0).sum())} of {differ.size} "
                        f"pixels differ from the drawing (by {int(differ.max())} at most; {where}); fingerprint "
                        f"{to_direct}/{fingerprint.FINGERPRINT_BITS} from the same drawing computed directly, "
                        f"{to_held} from the export made on Windows at full size; found in its cache: "
                        f"{'page ' + str(found[0].seq) if found else 'no'}")
            worst = max(worst, to_direct, to_held)
    finally:
        stream.close(wait=True)  # (the frames of the stand-in a capture began: `capture.macos.stream`)
    with capsys.disabled():  # (on the run's own output, at a line's start: the runner takes it for a notice)
        print("\n::notice title=Pages captured through the window server of macOS (lookup width "
              f"{LOOKUP_WIDTH} of {fingerprint.FINGERPRINT_BITS} bits)::" + " | ".join(said), flush=True)
    assert worst <= LOOKUP_WIDTH, said
