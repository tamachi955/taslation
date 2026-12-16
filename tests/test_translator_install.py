"""The translation model's install (`taslation.translator_install`, setup_models.py --translator-for): one GGUF from a
fake Hugging Face, checked against its pinned size and SHA-256 and put at ``<models>\\translators\\<folder>\\<file>``;
the record of the licence agreed to; the switch a language change needs; the removal of the model no longer needed;
a stopped or failed install leaving nothing behind."""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from taslation import translator_install as ti
from taslation.translate import models as tm
from taslation.translate.models import PLAMO, QWEN, model_for_language, model_path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("setup_models_translator", ROOT / "setup_models.py")
setup_models = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup_models)

GGUF = b"GGUF" + bytes(range(256)) * 40  # a small stand-in for PLaMo's file
QWEN_GGUF = b"GGUF" + bytes(range(255, -1, -1)) * 30  # ... and for Qwen's
LICENCES = {"LICENSE/en": b"PLaMo Community License Agreement\n", "LICENSE/ja": "PLaMoコミュニティ\n".encode()}


class _Answer(io.BytesIO):
    status = 200

    def __init__(self, data: bytes):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _pin(monkeypatch, plamo=None, qwen=None):
    """The two models with *plamo* and *qwen* (`dataclasses.replace` of them) in every module that names them."""
    plamo = plamo or tm.PLAMO
    qwen = qwen or tm.QWEN
    for module in (tm, ti, setup_models):
        for name, value in (("PLAMO", plamo), ("QWEN", qwen), ("MODELS", (plamo, qwen))):
            if hasattr(module, name):
                monkeypatch.setattr(module, name, value)
    return plamo, qwen


@pytest.fixture
def hf(monkeypatch):
    """A fake Hugging Face for setup_models.py: the pinned repositories' licence texts and GGUFs, the pins set to
    them (sizes and SHA-256 of the stand-ins); ``plamo`` and ``qwen`` the models so pinned."""
    plamo, qwen = _pin(monkeypatch, dataclasses.replace(PLAMO, sha256=hashlib.sha256(GGUF).hexdigest(),
                                                        size_bytes=len(GGUF)),
                       dataclasses.replace(QWEN, sha256=hashlib.sha256(QWEN_GGUF).hexdigest(),
                                           size_bytes=len(QWEN_GGUF)))
    files = {ti.plamo_url(path): data for path, data in LICENCES.items()}
    files[ti.model_url(plamo)] = GGUF
    files[ti.model_url(qwen)] = QWEN_GGUF
    asked: list[str] = []
    monkeypatch.setattr(ti, "PLAMO_LICENCE_FILES", tuple(
        (path, hashlib.sha256(data).hexdigest(), name) for (path, _sha, name), data in
        zip(ti.PLAMO_LICENCE_FILES, LICENCES.values())))
    monkeypatch.setattr(ti, "free_gb", lambda path: 999.0)

    def urlopen(request, timeout=None):
        url = getattr(request, "full_url", request)
        asked.append(url)
        if url not in files:
            raise OSError(f"404 {url}")
        return _Answer(files[url])

    monkeypatch.setattr(setup_models.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(setup_models, "_progress", False)
    return SimpleNamespace(files=files, asked=asked, plamo=plamo, qwen=qwen)


def _install(tmp_path, language="English", agreed="window", cancel=None, keep_partial=False, setting="auto"):
    return setup_models.install_translator(language, tmp_path / "models", tmp_path / "state", agreed, cancel,
                                           keep_partial, setting)


# ---- the pins


def test_the_pins_are_the_repositories_default_files():
    assert PLAMO.repo == "pfnet/plamo-3-translate-2b-GGUF" and PLAMO.file == "plamo-3-translate-2b-Q4_K_M.gguf"
    assert QWEN.repo == "lmstudio-community/Qwen3.5-4B-GGUF" and QWEN.file == "Qwen3.5-4B-Q4_K_M.gguf"
    for model in (PLAMO, QWEN):
        assert len(model.revision) == 40 and len(model.sha256) == 64
        assert round(model.size_bytes / 1e9, 1) == model.size_gb
    assert (PLAMO.size_gb, QWEN.size_gb) == (1.8, 2.7)
    assert ti.plamo_url("LICENSE/en") == f"https://huggingface.co/{PLAMO.repo}/resolve/{PLAMO.revision}/LICENSE/en"
    assert ti.model_url(QWEN) == f"https://huggingface.co/{QWEN.repo}/resolve/{QWEN.revision}/{QWEN.file}"


def test_the_pin_is_the_revision_of_2026_11_17():
    """The licence texts of revision 78472351 (2026-11-17, the licence revised again), downloaded whole and hashed; its
    model file is that of 4f672106 (2026-11-09), the same SHA-256 and size. The revision pinned before 4f672106,
    f2b4599d, is refused by Hugging Face's storage since 2026-11-09."""
    assert PLAMO.revision == "784723518cc5a92bdca184a79b4b9934c9543b2d"
    assert PLAMO.sha256 == "1ffd9073afcc70e35ccc942428aa2b73d7aa2b9ea779bf504b775369e0276c13"
    assert PLAMO.size_bytes == 1_807_203_040
    assert dict((path, sha) for path, sha, _name in ti.PLAMO_LICENCE_FILES) == {
        "LICENSE/en": "0a91796807d0f1641a0543f2ace9a973190d3acd71a6336251988af410d6c2f7",
        "LICENSE/ja": "835e967f5a744c4a337e474f9f23a4cb879a6ac442fcc3e3a557df07d561c68a"}
    assert ti.PLAMO_LICENCE_REVISED == "November 17, 2026"


def test_qwen_s_pin_is_one_copy_in_the_models_table():
    assert QWEN.revision == "f9f88ac3e234be915e23811a6d28ea287bdb927e"
    assert QWEN.sha256 == "25082a7dd3776cc3c741c6347d3bd04523f05796607b3fbc32fa3a25dfa1418c"
    assert QWEN.size_bytes == 2_707_513_696
    for path in (ROOT / "setup_models.py", ROOT / "taslation" / "translator_install.py", ROOT / "install.ps1"):
        assert QWEN.sha256 not in path.read_text("utf-8") and PLAMO.sha256 not in path.read_text("utf-8"), path.name


def test_the_terms_say_what_matters_in_plain_words():
    terms = ti.PLAMO_TERMS
    for words in ("non-commercial use is free", "18 or older", "PLaMo's output", "article 5", "without any warranty",
                  *ti.PLAMO_LICENCE_URLS):
        assert words in terms


def test_the_terms_are_the_revised_licence_s_with_its_articles():
    terms = " ".join(ti.PLAMO_TERMS.split())  # (its lines joined)
    assert f"as revised on {ti.PLAMO_LICENCE_REVISED}" in terms
    for words in ("registering with PFN first (article 3)", "guardian's consent (article 2)",
                  "the rights to what you put into it and to what comes out of it",
                  "no rights to other people's works (article 9)", "without a note that it is PLaMo's output",
                  "a book or another long publication must say that PLaMo was used",
                  "make it public for training or in a form usable for training, you must tell them",
                  "models trained on it fall under this licence (article 5)", "your responsibility (article 7)"):
        assert words in terms, words
    assert "only with a clear note" not in terms  # (the text before the revision of 2026-11-09)
    assert "make it public, you must tell them" not in terms  # (... and before that of 2026-11-17)


def test_install_ps1_shows_the_same_revision_and_knows_the_refusal_s_exit_code():
    install = (ROOT / "install.ps1").read_text("ascii")
    assert f"as revised on {ti.PLAMO_LICENCE_REVISED}:" in install and "(article 9)" in install
    assert "make it public for training or in a form')" in install and "    usable for training, you must" in install
    assert f"$RefusedCode = {ti.REFUSED}" in install
    # a run stopped at a no ends as a stop that left nothing behind does
    assert f"$DeclinedCode = {ti.CANCELLED}" in install
    # the translation program's and the model's downloads both go on from where an attempt broke off
    assert install.count("'--brief', '--keep-partial')") == 2


# ---- the install


def test_plamo_is_downloaded_checked_and_put_in_its_folder(tmp_path, hf):
    assert _install(tmp_path) == 0
    target = model_path(hf.plamo, tmp_path / "models")
    assert target == tmp_path / "models" / "translators" / "plamo-3-translate-2b" / PLAMO.file
    assert target.read_bytes() == GGUF and not list(target.parent.glob("*.part"))
    assert (target.parent / "PLaMo-Community-License-en.txt").read_bytes() == LICENCES["LICENSE/en"]
    assert all(u.startswith(f"https://huggingface.co/{PLAMO.repo}/resolve/{PLAMO.revision}/") for u in hf.asked)
    assert tm.installed_ids(tmp_path / "models") == [PLAMO.id]
    record = ti.load_record(tmp_path / "state")
    assert record["agreed"][ti.PLAMO_LICENCE]["where"] == "window" and ti.has_agreed(tmp_path / "state")
    assert "installed" not in record  # (1.x's table of what it put into Ollama: not written any more)


def test_a_gguf_that_fails_its_checksum_is_removed(tmp_path, hf, monkeypatch):
    _pin(monkeypatch, dataclasses.replace(hf.plamo, sha256="0" * 64), hf.qwen)
    assert _install(tmp_path) == 1
    folder = ti.model_dir(PLAMO, tmp_path / "models")
    assert not list(folder.glob("*.gguf")) and not list(folder.glob("*.part"))


def test_a_download_of_another_size_leaves_no_part_file(tmp_path, hf, monkeypatch, capsys):
    _pin(monkeypatch, dataclasses.replace(hf.plamo, size_bytes=len(GGUF) + 10), hf.qwen)
    assert _install(tmp_path) == 1
    assert "not the" in capsys.readouterr().out
    assert not list(ti.model_dir(PLAMO, tmp_path / "models").glob("*.part"))


class _Pieces(_Answer):
    def read(self, n=-1):
        return super().read(min(n, 1000) if n and n > 0 else 1000)


def test_a_stopped_download_leaves_nothing(tmp_path, hf, monkeypatch):
    cancel = threading.Event()
    real = setup_models._report

    def report(phase, done=0, total=0, **extra):
        if phase == "download" and done:
            cancel.set()  # the window's Cancel, after the first piece
        real(phase, done, total, **extra)

    monkeypatch.setattr(setup_models, "_report", report)
    big = GGUF * 3
    plamo, _qwen = _pin(monkeypatch, dataclasses.replace(hf.plamo, sha256=hashlib.sha256(big).hexdigest(),
                                                         size_bytes=len(big)), hf.qwen)
    hf.files[ti.model_url(plamo)] = big
    monkeypatch.setattr(setup_models.urllib.request, "urlopen",
                        lambda request, timeout=None: _Pieces(hf.files[request.full_url]))
    assert _install(tmp_path, cancel=cancel) == ti.CANCELLED
    folder = ti.model_dir(PLAMO, tmp_path / "models")
    assert not list(folder.glob("*.part")) and not list(folder.glob("*.gguf"))


def test_a_model_already_there_is_left_as_it_is(tmp_path, hf):
    target = model_path(hf.plamo, tmp_path / "models")
    target.parent.mkdir(parents=True)
    target.write_bytes(GGUF)
    assert _install(tmp_path) == 0 and hf.asked == []


def test_a_file_of_another_size_is_no_model_and_is_downloaded_again(tmp_path, hf):
    target = model_path(hf.plamo, tmp_path / "models")
    target.parent.mkdir(parents=True)
    target.write_bytes(b"GGUF cut short")
    assert tm.installed_ids(tmp_path / "models") == []
    assert _install(tmp_path) == 0 and target.read_bytes() == GGUF


def test_without_an_agreement_a_console_without_a_person_downloads_nothing(tmp_path, hf, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert _install(tmp_path, agreed=None) == 1
    out = capsys.readouterr().out
    assert "PLaMo Community License" in out and "Not agreed" in out
    assert hf.asked == [] and not ti.has_agreed(tmp_path / "state")


def test_an_agreement_recorded_before_is_not_asked_again(tmp_path, hf):
    ti.record_agreement(tmp_path / "state", "install")
    assert _install(tmp_path, agreed=None) == 0


def test_a_changed_licence_is_asked_about_again(tmp_path, monkeypatch):
    ti.record_agreement(tmp_path, "install")
    assert ti.has_agreed(tmp_path)
    monkeypatch.setattr(ti, "PLAMO_LICENCE_FILES", (("LICENSE/en", "1" * 64, "x.txt"),))
    assert not ti.has_agreed(tmp_path)


def test_an_agreement_to_the_texts_of_2026_11_09_is_asked_about_again(tmp_path):
    """An agreement recorded before the revision of 2026-11-17 names the texts of 4f672106: the revised ones are asked
    about the next time PLaMo is installed. A PLaMo already installed is no install: its file is the same."""
    record = {"agreed": {ti.PLAMO_LICENCE: {
        "when": "2026-11-20T00:00:00+00:00", "where": "install", "revision": "4f672106b847200bfdc0f6af6c321cd94eba1aed",
        "texts": {"LICENSE/en": "ca0c5e90f6de6799fc2d2d4f2b2647cc088444c19f286f689e525d4ad28f9ed6",
                  "LICENSE/ja": "7dd74339bbf9a39fe33e271a89657aacf06f452b082fcb1273fb792b8d6b7db2"}}}}
    ti.record_path(tmp_path).write_text(json.dumps(record), "utf-8")
    assert not ti.has_agreed(tmp_path)
    ti.record_agreement(tmp_path, "window")
    assert ti.has_agreed(tmp_path) and ti.load_record(tmp_path)["agreed"][ti.PLAMO_LICENCE]["revision"] == PLAMO.revision


def _refusing(hf, monkeypatch, code: int, url: str) -> None:
    """The fake Hugging Face answers *url* with the HTTP error *code*, as its storage did for the old revision's file."""
    import urllib.error

    answer = setup_models.urllib.request.urlopen

    def urlopen(request, timeout=None):
        if getattr(request, "full_url", request) == url:
            hf.asked.append(url)
            raise urllib.error.HTTPError(url, code, "Forbidden", {}, None)
        return answer(request, timeout)

    monkeypatch.setattr(setup_models.urllib.request, "urlopen", urlopen)


@pytest.mark.parametrize("code", sorted(ti.REFUSED_HTTP))
def test_a_file_the_server_refuses_ends_with_its_own_code_and_no_advice_to_try_again(tmp_path, hf, monkeypatch,
                                                                                     capsys, code):
    url = ti.model_url(hf.plamo)
    _refusing(hf, monkeypatch, code, url)
    assert _install(tmp_path) == ti.REFUSED
    out = capsys.readouterr().out
    assert f"(HTTP {code})" in out and "Running this again will not help: update TASlation" in out
    assert "issues page" in out and "check the network" not in out
    assert hf.asked.count(url) == 1  # not tried again
    folder = ti.model_dir(PLAMO, tmp_path / "models")
    assert not list(folder.glob("*.part")) and not list(folder.glob("*.gguf"))


def test_a_dropped_connection_still_says_to_check_the_network(tmp_path, hf, monkeypatch, capsys):
    monkeypatch.setattr(setup_models, "RETRIES", 0)
    _refusing(hf, monkeypatch, 503, ti.model_url(hf.plamo))  # (a 5xx is no refusal: tried again, then 1)
    assert _install(tmp_path) == 1
    out = capsys.readouterr().out
    assert "check the network and the disk space" in out and "will not help" not in out


class _Drops(_Answer):
    """An answer whose connection breaks off after its first 1000 bytes."""

    def read(self, n=-1):
        if self.tell() >= 1000:
            raise ConnectionResetError("the connection broke off")
        return super().read(1000)


class _Rest(_Answer):
    """A 206 answer to a request for *data* from *start* on."""
    status = 206

    def __init__(self, data: bytes, start: int):
        super().__init__(data[start:])
        self.headers = {"Content-Length": str(len(data) - start),
                        "Content-Range": f"bytes {start}-{len(data) - 1}/{len(data)}"}


@pytest.mark.parametrize("keep", [True, False], ids=["install.ps1's attempts", "the window"])
def test_a_broken_off_download_keeps_its_part_only_for_install_ps1_s_next_attempt(tmp_path, hf, monkeypatch,
                                                                                    capsys, keep):
    """install.ps1 tries a failed download again (`--keep-partial`): the part downloaded so far stays, and the next try
    asks only for the rest (HTTP Range) and installs the whole file; elsewhere (the window) nothing is left behind."""
    monkeypatch.setattr(setup_models, "RETRIES", 0)
    url = ti.model_url(hf.plamo)
    answer = setup_models.urllib.request.urlopen
    ranges: list[str | None] = []

    def urlopen(request, timeout=None):
        if getattr(request, "full_url", request) != url:
            return answer(request, timeout)
        asked = request.headers.get("Range")
        ranges.append(asked)
        return _Rest(GGUF, int(asked[6:-1])) if asked else _Drops(GGUF)

    monkeypatch.setattr(setup_models.urllib.request, "urlopen", urlopen)
    folder = ti.model_dir(PLAMO, tmp_path / "models")
    assert _install(tmp_path, agreed="install", keep_partial=keep) == 1
    out = capsys.readouterr().out
    parts = list(folder.glob("*.part"))
    if not keep:
        assert parts == [] and "Nothing was left behind" in out
        return
    assert [p.stat().st_size for p in parts] == [1000] and "What was downloaded is kept" in out
    assert _install(tmp_path, agreed="install", keep_partial=True) == 0
    assert ranges == [None, "bytes=1000-"]  # the rest only
    assert model_path(PLAMO, tmp_path / "models").read_bytes() == GGUF and not list(folder.glob("*.part"))


def test_a_refused_file_leaves_no_part_even_for_install_ps1(tmp_path, hf, monkeypatch):
    folder = ti.model_dir(PLAMO, tmp_path / "models")
    folder.mkdir(parents=True)
    (folder / (PLAMO.file + ".part")).write_bytes(GGUF[:1000])  # (an earlier try's)
    _refusing(hf, monkeypatch, 404, ti.model_url(hf.plamo))
    assert _install(tmp_path, agreed="install", keep_partial=True) == ti.REFUSED
    assert not list(folder.glob("*.part"))


def test_the_switches_reach_the_install(tmp_path, monkeypatch):
    seen: list[tuple] = []
    monkeypatch.setattr(setup_models, "_settings_for_translator", lambda: (tmp_path / "state", "qwen3.5:4b", "English"))
    monkeypatch.setattr(setup_models, "install_translator", lambda *a, **k: seen.append(a) or 0)
    assert setup_models.main(["--translator-for", "English", "--brief", "--keep-partial"]) == 0
    assert setup_models.main(["--translator-for", "Turkish", "--brief", "--plamo-agreed"]) == 0
    assert [(a[0], a[3], a[5], a[6]) for a in seen] == [("English", None, True, "qwen3.5:4b"),
                                                        ("Turkish", "install", False, "qwen3.5:4b")]


def test_the_reading_model_refused_ends_the_script_with_the_same_code(tmp_path, monkeypatch, capsys):
    import urllib.error

    def refused(model, models_dir):
        raise urllib.error.HTTPError("https://huggingface.co/x", 403, "Forbidden", {}, None)

    monkeypatch.setattr(setup_models, "download_ocr", refused)
    monkeypatch.chdir(tmp_path)
    assert setup_models.main(["--agreed", "--skip-page-models", "--models-dir", str(tmp_path / "models")]) == ti.REFUSED
    out = capsys.readouterr().out
    assert "(HTTP 403)" in out and "will not help" in out and "Check the network" not in out


def test_the_window_s_runner_reads_the_refusal(tmp_path):
    script = tmp_path / "setup_models.py"
    script.write_text("import sys\nprint('refused', flush=True)\n"
                      f"sys.exit({ti.REFUSED})\n", "utf-8")
    installer = ti.Installer("English", tmp_path / "models", tmp_path / "state", script=script, python=sys.executable)
    assert installer.run().state == "refused"


def test_too_little_disk_downloads_nothing(tmp_path, hf, monkeypatch):
    monkeypatch.setattr(ti, "free_gb", lambda path: 0.0001)
    assert _install(tmp_path) == ti.NO_ROOM
    assert hf.asked == []


@pytest.mark.parametrize("language", ["Turkish", "Portuguese (Brazil)"])
def test_qwen_is_downloaded_for_its_two_languages(tmp_path, hf, language):
    assert _install(tmp_path, language, agreed=None) == 0  # (no licence to agree to)
    target = model_path(hf.qwen, tmp_path / "models")
    assert target.read_bytes() == QWEN_GGUF and hf.asked == [ti.model_url(hf.qwen)]
    assert sorted(p.name for p in target.parent.iterdir()) == [QWEN.file]
    assert tm.installed_ids(tmp_path / "models") == [QWEN.id]


def test_a_model_named_by_the_setting_is_the_one_installed(tmp_path, hf):
    assert _install(tmp_path, "English", agreed=None, setting=QWEN.id) == 0
    assert tm.installed_ids(tmp_path / "models") == [QWEN.id]


def test_the_progress_lines_round_trip(tmp_path, hf, monkeypatch, capsys):
    monkeypatch.setattr(setup_models, "_progress", True)
    assert _install(tmp_path) == 0
    seen = [ti.parse_progress(line) for line in capsys.readouterr().out.splitlines()]
    phases = [d["phase"] for d in seen if d]
    assert phases[0] == "download" and "check" in phases and phases[-1] == "done"
    assert set(phases) == {"download", "check", "done"}
    last = [d for d in seen if d and d["phase"] == "download"][-1]
    assert last["done"] == last["total"] == len(GGUF)
    assert ti.parse_progress("Downloading x ...") is None and ti.parse_progress(ti.PROGRESS_PREFIX + "{") is None


def test_the_command_line_of_setup_models_installs_only_the_translator(tmp_path, hf, monkeypatch):
    monkeypatch.setenv("TASLATION_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.chdir(tmp_path)  # no taslation.toml of the checkout
    monkeypatch.setattr(setup_models, "download_ocr", lambda *a: pytest.fail("OCR models fetched"))
    monkeypatch.setattr(setup_models, "install_engine", lambda *a, **k: pytest.fail("translation program fetched"))
    assert setup_models.main(["--translator-for", "English", "--plamo-agreed", "--models-dir",
                              str(tmp_path / "models")]) == 0
    assert ti.load_record(tmp_path / "state")["agreed"][ti.PLAMO_LICENCE]["where"] == "install"
    assert model_path(PLAMO, tmp_path / "models").is_file()


def test_the_old_ollama_switches_are_gone():
    with pytest.raises(SystemExit):
        setup_models.main(["--ollama-model", "gemma3:4b", "--skip-ocr", "--skip-page-models"])


def test_check_reads_each_model_s_whole_file(tmp_path, hf, capsys):
    assert _install(tmp_path, "Turkish", agreed=None) == 0
    capsys.readouterr()
    setup_models.check_translators(tmp_path / "models")
    out = capsys.readouterr().out
    assert "PLaMo 3 Translate 2B: not installed" in out and "Qwen3.5 4B: ready" in out
    target = model_path(hf.qwen, tmp_path / "models")
    target.write_bytes(bytes(len(QWEN_GGUF)))  # (the right size, other bytes)
    setup_models.check_translators(tmp_path / "models")
    assert "failed its checksum" in capsys.readouterr().out


# ---- the record and the switch


def test_the_switch_names_what_to_download_and_what_to_free():
    assert ti.plan("English", None) is None  # nothing could be looked at: nothing to say
    assert ti.plan("English", [PLAMO.id]) is None
    s = ti.plan("Turkish", [PLAMO.id])
    assert s.needed == QWEN and s.unneeded == PLAMO and s.freed_gb == PLAMO.size_gb
    s = ti.plan("English", [QWEN.id])
    assert s.needed == PLAMO and s.unneeded == QWEN and s.freed_gb == QWEN.size_gb
    s = ti.plan("German", [])
    assert s.needed == PLAMO and s.unneeded is None and s.freed_gb == 0


def test_plan_offers_nothing_for_a_model_taslation_does_not_know():
    assert ti.plan("English", [], "gemma3:4b") is None
    assert ti.plan("English", [], "auto").needed == PLAMO
    assert ti.plan("English", [], QWEN.id).needed == QWEN  # a known model named by hand


def test_the_record_survives_a_broken_file_and_keeps_what_it_does_not_know(tmp_path):
    ti.record_path(tmp_path).write_text("not json", "utf-8")
    assert ti.load_record(tmp_path) == {"agreed": {}}
    ti.record_path(tmp_path).write_text(json.dumps({"installed": {"qwen3.5:4b": {}}}), "utf-8")
    ti.record_agreement(tmp_path, "window")
    data = ti.load_record(tmp_path)
    assert data["installed"] == {"qwen3.5:4b": {}} and ti.has_agreed(tmp_path)


def _place(model, models_dir: Path, data: bytes = b"GGUF") -> Path:
    target = model_path(model, models_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    (target.parent / "PLaMo-Community-License-en.txt").write_text("licence", "utf-8")
    return target


def test_remove_model_removes_its_file_and_folder(tmp_path):
    target = _place(QWEN, tmp_path)
    assert ti.remove_model(QWEN, tmp_path) and not target.parent.exists()
    assert (tmp_path / "translators").is_dir()  # (the other model's place stays)
    assert ti.remove_model(QWEN, tmp_path)  # (not there: nothing to do)


def test_remove_model_first_stops_this_process_s_server_of_that_file(tmp_path, monkeypatch):
    target = _place(QWEN, tmp_path)
    stopped: list[str] = []
    other = SimpleNamespace(launch=SimpleNamespace(model=tmp_path / "elsewhere.gguf"),
                            stop=lambda: stopped.append("other"))
    serving = SimpleNamespace(launch=SimpleNamespace(model=target), stop=lambda: stopped.append("serving"))
    idle = SimpleNamespace(launch=None, stop=lambda: stopped.append("idle"))
    monkeypatch.setattr(tm, "engines", lambda: [other, serving, idle])
    assert ti.remove_model(QWEN, tmp_path) and stopped == ["serving"]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows keeps an open file")
def test_a_file_another_program_holds_is_not_removed(tmp_path):
    target = _place(QWEN, tmp_path)
    with open(target, "rb"):
        assert not ti.remove_model(QWEN, tmp_path)
    assert target.is_file()


def test_remove_leftovers_takes_parts_and_with_model_too_the_file(tmp_path):
    folder = ti.model_dir(PLAMO, tmp_path)
    folder.mkdir(parents=True)
    (folder / (PLAMO.file + ".part")).write_bytes(b"half")
    assert ti.remove_leftovers(tmp_path, PLAMO, keep_parts=True) == [] and folder.is_dir()
    assert [p.name for p in ti.remove_leftovers(tmp_path, PLAMO)] == [PLAMO.file + ".part"]
    assert not folder.exists()  # (left empty: gone too)
    _place(PLAMO, tmp_path)
    ti.remove_leftovers(tmp_path, PLAMO, model_too=True)
    assert not model_path(PLAMO, tmp_path).exists() and folder.is_dir()  # (the licence text stays)


def test_the_two_languages_of_qwen():
    assert model_for_language("Turkish") == QWEN and model_for_language("Portuguese (Brazil)") == QWEN
    assert model_for_language("English") == PLAMO and model_for_language("Portuguese") == QWEN


# ---- the window's runner


def test_the_installer_runs_setup_models_and_reads_its_progress(tmp_path):
    """`Installer` runs a stand-in setup_models.py (the real one would go to Hugging Face): its command, its progress
    lines, and its end."""
    script = tmp_path / "setup_models.py"
    script.write_text(
        "import json, sys\n"
        f"open(r'{tmp_path / 'args.json'}', 'w').write(json.dumps(sys.argv[1:]))\n"
        "for i in (0, 50, 100):\n"
        f"    print({ti.PROGRESS_PREFIX!r} + json.dumps({{'phase': 'download', 'done': i, 'total': 100}}), flush=True)\n"
        "print('a line for people', flush=True)\n"
        f"print({ti.PROGRESS_PREFIX!r} + json.dumps({{'phase': 'done'}}), flush=True)\n", "utf-8")
    seen: list[dict] = []
    installer = ti.Installer("English", tmp_path / "models", tmp_path / "state", on_progress=seen.append, script=script,
                             python=sys.executable)
    assert installer.run().state == "done"
    assert [d.get("done") for d in seen] == [0, 50, 100, None] and seen[-1]["phase"] == "done"
    args = json.loads((tmp_path / "args.json").read_text())
    assert args[:4] == ["--translator-for", "English", "--plamo-agreed", "window"] and "--progress" in args
    assert args[args.index("--models-dir") + 1] == str(tmp_path / "models")


def test_a_stopped_installer_cleans_what_its_process_left(tmp_path, monkeypatch):
    """A setup_models.py that does not stop when told: its process is ended, and what it left (a .part file, and the
    model file that came in just then, not there before) is removed."""
    monkeypatch.setattr(ti, "CANCEL_WAIT_S", 0.5)
    target = model_path(PLAMO, tmp_path / "models")
    script = tmp_path / "setup_models.py"
    script.write_text(
        "import json, sys, time\nfrom pathlib import Path\n"
        f"Path(r'{target.parent}').mkdir(parents=True, exist_ok=True)\n"
        f"Path(r'{target}.part').write_bytes(b'half')\n"
        f"Path(r'{target}').write_bytes(b'whole')\n"
        f"print({ti.PROGRESS_PREFIX!r} + json.dumps({{'phase': 'download', 'done': 1, 'total': 9}}), flush=True)\n"
        "time.sleep(30)\n", "utf-8")
    installer = ti.Installer("English", tmp_path / "models", tmp_path / "state", script=script, python=sys.executable)
    installer.on_progress = lambda data: threading.Timer(0.2, installer.cancel).start()
    started = time.monotonic()
    assert installer.run().state == "cancelled" and time.monotonic() - started < 15
    assert not target.exists() and not (target.parent.exists() and list(target.parent.glob("*.part")))


@pytest.mark.parametrize("before", [b"12345", b"cut"], ids=["a model", "a file of another size"])
def test_a_failed_install_leaves_a_model_that_was_there_before(tmp_path, monkeypatch, before):
    """(a file of another size is no model: a failed install removes it, as one it brought)"""
    _pin(monkeypatch, dataclasses.replace(PLAMO, size_bytes=5), QWEN)
    target = _place(tm.PLAMO, tmp_path / "models", before)
    script = tmp_path / "setup_models.py"
    script.write_text("raise SystemExit(1)\n", "utf-8")
    assert ti.Installer("English", tmp_path / "models", tmp_path / "state", script=script,
                        python=sys.executable).run().state == "failed"
    assert target.exists() == (len(before) == 5)


def test_the_window_runs_setup_models_with_a_console_python(monkeypatch, tmp_path):
    pythonw = tmp_path / "pythonw.exe"
    pythonw.write_bytes(b"")
    (tmp_path / "python.exe").write_bytes(b"")
    monkeypatch.setattr(sys, "executable", str(pythonw))
    assert ti._console_python() == str(tmp_path / "python.exe")


def test_nothing_here_uses_the_network():
    text = Path(ti.__file__).read_text("utf-8")
    assert "urllib" not in text and "http.client" not in text and "socket" not in text


def test_subprocess_is_never_given_a_shell():
    text = Path(ti.__file__).read_text("utf-8")
    assert "shell=True" not in text and subprocess  # (the names of models and paths go as arguments)


def test_nothing_here_talks_to_ollama():
    text = Path(ti.__file__).read_text("utf-8")
    assert "ollama.exe" not in text and "find_ollama" not in text and "11434" not in text


def test_the_credit_and_the_disclosures_are_where_the_licence_asks():
    third = (ROOT / "docs" / "THIRD_PARTY.md").read_text("utf-8")
    assert ti.CREDIT == "Built with PLaMo" and ti.CREDIT in third
    for name in ("README.md", "README.ja.md"):  # the English README and its Japanese original
        readme = (ROOT / name).read_text("utf-8")
        assert ti.CREDIT in readme, name
        assert f"{PLAMO.size_gb} GB" in readme, name
    for words in ("PLaMo 3 NICT", "NICT", "Preferred Networks", "not stated", PLAMO.revision[:8], PLAMO.id,
                  "Apache-2.0", "article 5", *ti.PLAMO_LICENCE_URLS):
        assert words in third, words
