"""This Mac's own check of LaMa and the layout model on Apple silicon's GPU (`taslation.mpscheck`, EXPERIMENTAL, NOT
VERIFIED on a real Mac - docs/DEVELOPMENT.md, "The GPU on a Mac"): the check's inputs and its comparisons within their
bounds; the check itself with stand-in models and a stand-in "mps" that computes alike, otherwise beyond the bound,
raises or gives values that are not numbers; the pass remembered and found again under the same key alone (the
system's version, torch's, the GPU's name, the model files); nothing moving in a session; the one judgement counting
the two models on the GPU only with a pass and only where they fit; where LaMa and the layout model then run and the
page's flow (the erase at once or after the page); the warm-up that runs the check; nothing asked, checked, written or
said off such a Mac. With the real models (where they are installed) the check runs its processor's half twice - no
GPU is used here - and says its seconds for the run; on macOS (GitHub's runner, whose virtual GPU has no MPS) the real
`torchdev.mps` is asked, and nothing may be checked, written or warned there."""

from __future__ import annotations

import importlib.util
import json
import logging
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch
from conftest import darwin_only

from taslation import applegpu, devices, llama_server, mpscheck, torchdev
from taslation.config import LAMA_MODEL, LAYOUT_MODEL, Settings
from taslation.detect import layout as layout_mod
from taslation.detect.layout import LayoutModel
from taslation.ocr import place, readers
from taslation.ocr.place import CPT, LAMA, LAYOUT, READERS, TRANSLATOR
from taslation.osys import macos
from taslation.pipeline import Pipeline
from taslation.render import artwork, lama
from taslation.translate import models

ROOT = Path(__file__).resolve().parents[1]
MIB = 1024 * 1024
M2 = "Apple M2"
MACOS = "15.1.1 (24B91)"
PARTS = mpscheck.PARTS
TRUE_MPS_PLATFORM = torchdev.__dict__["mps_platform"]  # (taken before the suite's fixtures stand them down)
TRUE_READ = applegpu.__dict__["_read"]
TRUE_GATHER = place.__dict__["gather"]
TRUE_SERVER_CACHE = place.__dict__["server_cache"]
REAL = Settings()
real_models = pytest.mark.skipif(bool(LAMA_MODEL.missing(REAL.models_dir))
                                 or bool(LAYOUT_MODEL.missing(REAL.models_dir))
                                 or importlib.util.find_spec("transformers") is None,
                                 reason="LaMa or the layout model not set up")


# ------------------------------------------------------------------ a Mac, its GPU and the models stood in for
def _settings(tmp_path, **kw) -> Settings:
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", **kw)


def _install(models_dir: Path, content: bytes = b"weights") -> None:
    """The files of both models (what the check's key names), made-up bytes: nothing loads them here."""
    for part in PARTS:
        for path in mpscheck.files_of(part, models_dir):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content + b" of " + path.name.encode())


def _mac(monkeypatch, tmp_path, *, memory_gib: int = 8, working_set_mib: int | None = None, name: str = M2,
         installed: bool = True) -> SimpleNamespace:
    """A Mac with Apple silicon whose torch's MPS answers and computes alike on the start's own check (the readers
    there), its GPU as `applegpu` reads it, its system's version, the three readers installed, both page models'
    files (*installed*), no CUDA; the one judgement read for real (`place.gather`, `place.server_cache`). The
    settings, and torch.mps's cache given back counted."""
    memory = memory_gib * 1024
    gpu = applegpu.AppleGpu(name, memory * 2 // 3 if working_set_mib is None else working_set_mib, memory)
    seen = SimpleNamespace(emptied=0)
    monkeypatch.setattr(applegpu, "_read", lambda: gpu)
    applegpu.forget()
    monkeypatch.setattr(torchdev, "mps_platform", lambda: True)
    monkeypatch.setattr(torch.backends.mps, "is_built", lambda: True)
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: True)
    monkeypatch.setattr(torchdev, "_probe", lambda torch_module, device="xpu": None)
    monkeypatch.setattr(torchdev, "_sanity", lambda torch_module, device: None)
    monkeypatch.setattr(torch.mps, "empty_cache", lambda: setattr(seen, "emptied", seen.emptied + 1))
    monkeypatch.setattr(torchdev, "cuda", lambda: False)
    monkeypatch.setattr(torchdev, "xpu", lambda: False)
    monkeypatch.setattr(devices, "cuda_available", lambda: False)
    monkeypatch.setattr(artwork, "_cuda", False)
    monkeypatch.setattr(macos, "system_version", lambda: MACOS)
    monkeypatch.setattr(readers, "missing_readers", lambda models_dir: [])
    monkeypatch.setattr(place, "gather", TRUE_GATHER)
    monkeypatch.setattr(place, "server_cache", TRUE_SERVER_CACHE)
    monkeypatch.setattr(place, "tall_screen", lambda: False)
    monkeypatch.setattr(models, "engine_kind", lambda settings: llama_server.KIND_METAL)
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 0)
    s = _settings(tmp_path)
    if installed:
        _install(s.models_dir)
    seen.settings = s
    return seen


def _answer(part: str, given: tuple) -> object:
    """The processor's answer of a stand-in model: LaMa's picture (the window itself in 0..1), the layout model's
    queries (two sure boxes, one below the bubbles' score, one below the floor)."""
    if part == LAMA:
        image, _hole = given
        return image.astype(np.float32) / np.float32(255)
    scores = np.array([0.93, 0.88, 0.31, 0.01])
    ids = np.array([0, 1, 0, 2])
    boxes = np.array([[100.0, 50.0, 290.0, 290.0], [370.0, 80.0, 570.0, 380.0], [5.0, 5.0, 9.0, 9.0],
                      [0.0, 0.0, 1.0, 1.0]])
    return scores, ids, boxes


class StandIn:
    """A model loaded on *device*: the processor's answer, or on "mps" what *gpu* makes of it."""

    def __init__(self, part: str, device: str, gpu):
        self.part, self.device, self.gpu = part, device, gpu

    def raw(self, *given):
        want = _answer(self.part, given)
        return want if self.device == "cpu" else self.gpu(want)


def _makers(gpu: dict | None = None, raises: BaseException | None = None) -> tuple[dict, list]:
    """Stand-in makers by part (*gpu*: what "mps" makes of the processor's answer, by part; *raises*: the load on "mps"
    raises it), and what was made: (part, device, whether the GPU's lock was held)."""
    made: list[tuple[str, str, bool]] = []

    def maker(part: str):
        def make(device: str) -> StandIn:
            made.append((part, device, torchdev._mps_lock.locked()))
            if device == torchdev.MPS and raises is not None:
                raise raises
            return StandIn(part, device, (gpu or {}).get(part, lambda want: want))

        return make

    return {part: maker(part) for part in PARTS}, made


def _said(caplog, level: int) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "taslation.mpscheck" and r.levelno == level]


def _stored(s) -> dict:
    path = Path(s.state_dir) / mpscheck.FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _new_session(s) -> None:
    """A new start: no answer, no plan; the folders given again (`cli.main`)."""
    mpscheck.forget()
    place.reset()
    mpscheck.use(s)


def _passes_before(s, parts=PARTS) -> None:
    """Passes of *parts* alone remembered by an earlier session under the key each has now, then a new session."""
    (Path(s.state_dir) / mpscheck.FILE).unlink(missing_ok=True)
    _new_session(s)
    assert not any(mpscheck.passed(p) for p in PARTS)  # (settled: the keys known)
    for part in parts:
        mpscheck._remember(Path(s.state_dir), part, mpscheck._key_of(part, Path(s.models_dir), None), "stand-in",
                           {"processor": 0.1, "gpu": 0.1})
    _new_session(s)


# ------------------------------------------------------------------ the inputs and the bounds
def test_the_inputs_are_fixed_and_the_bounds_stand_on_the_programs_own_figures():
    image, hole = mpscheck.lama_input()
    again, hole_again = mpscheck.lama_input()
    assert image.dtype == np.uint8 and image.shape == (*mpscheck.LAMA_WINDOW, 3) and hole.dtype == bool
    assert np.array_equal(image, again) and np.array_equal(hole, hole_again)  # (numpy's arithmetic alone)
    assert 0.1 < hole.mean() < 0.4 and len(np.unique(image)) > 50  # (a hole in a drawn window, not a flat one)
    assert min(mpscheck.LAMA_WINDOW) == artwork.SMALLEST  # (the smallest window the erase runs the model on)
    assert all(side % lama.MOD == 0 for side in mpscheck.LAMA_WINDOW)  # (no padding: the window as given)
    assert (mpscheck.LAMA_WINDOW[1] // 8) % 2 == 1  # (an odd width where the Fourier units run: irfftn's s= again)
    page = mpscheck.layout_page()
    assert page.shape == (*mpscheck.LAYOUT_PAGE, 3) and np.array_equal(page, mpscheck.layout_page())
    assert mpscheck.LAYOUT_FLOOR == layout_mod.LOW_SCORE and mpscheck.LAYOUT_SURE == layout_mod.BUBBLE_SCORE
    assert mpscheck.LAMA_LEVELS == 2 and mpscheck.LAYOUT_PX == 0.05 and mpscheck.LAYOUT_SCORE == 1e-3


def test_lama_s_pictures_compare_within_two_levels_of_255():
    want = mpscheck.lama_input()[0].astype(np.float32) / 255
    assert mpscheck.compare_lama(want, want.copy())[0]
    near = want.copy()
    near[10, 10, 0] += np.float32(2 / 255)  # (two levels: the bound itself)
    near[20, 20, 1] += np.float32(0.4 / 255)  # (float noise far above the processor's own: no level at all)
    ok, found = mpscheck.compare_lama(want, near)
    assert ok and "at most 2 of 255 levels apart, 1 of" in found
    far = want.copy()
    far[10, 10, 0] += np.float32(3 / 255)
    ok, found = mpscheck.compare_lama(want, far)
    assert not ok and "at most 3 of 255 levels apart" in found and "the bound 2" in found
    nan = want.copy()
    nan[0, 0, 2] = np.nan
    assert mpscheck.compare_lama(want, nan) == (False, "1 values not a number")
    assert not mpscheck.compare_lama(want, want[:, :-8])[0]  # (another size: no pass)


def test_the_layout_model_s_queries_compare_box_by_box_class_by_class():
    want = _answer(LAYOUT, ())
    scores, ids, boxes = (np.array(a, copy=True) for a in want)
    assert mpscheck.compare_layout(want, (scores, ids, boxes))[0]
    near = boxes.copy()
    near[0] += 0.04
    ok, found = mpscheck.compare_layout(want, (scores + 5e-4, ids, near))
    assert ok and found.startswith("3 boxes, 0 of another class")  # (the query below the floor either side: not kept)
    far = boxes.copy()
    far[1, 2] += 0.1
    assert not mpscheck.compare_layout(want, (scores, ids, far))[0]  # (a tenth of a pixel: beyond the bound)
    assert not mpscheck.compare_layout(want, (scores + 2e-3, ids, boxes))[0]
    other = ids.copy()
    other[1] = 2
    ok, found = mpscheck.compare_layout(want, (scores, other, boxes))
    assert not ok and "1 of another class" in found
    below = boxes.copy()
    below[3] = [50.0, 50.0, 60.0, 60.0]  # (a query neither side keeps: anything goes)
    assert mpscheck.compare_layout(want, (scores, ids, below))[0]
    risen = scores.copy()
    risen[3] = 0.2  # (kept on the GPU's side alone: compared, and its score lies far off)
    assert not mpscheck.compare_layout(want, (risen, ids, boxes))[0]
    nan = boxes.copy()
    nan[0, 0] = np.nan
    assert mpscheck.compare_layout(want, (scores, ids, nan)) == (False, "1 values not a number")
    unsure = scores * 0.4  # (the processor finds no box: nothing to compare is no pass)
    assert not mpscheck.compare_layout((unsure, ids, boxes), (unsure, ids, boxes))[0]


# ------------------------------------------------------------------ the check, with stand-ins
def test_a_gpu_that_computes_alike_passes_and_the_pass_counts_from_the_next_start(monkeypatch, tmp_path, caplog):
    mac = _mac(monkeypatch, tmp_path)
    s = mac.settings
    mpscheck.use(s)
    makers, made = _makers()
    assert mpscheck.due(s) == [LAMA, LAYOUT]
    with caplog.at_level(logging.INFO, logger="taslation.mpscheck"):
        assert mpscheck.check_due(s, makers) == {LAMA: True, LAYOUT: True}
    # the processor's half first, outside the GPU's lock; the GPU's under it, as one piece of work there
    assert made == [(LAMA, "cpu", False), (LAMA, "mps", True), (LAYOUT, "cpu", False), (LAYOUT, "mps", True)]
    assert not torchdev._mps_lock.locked() and mac.emptied == 2  # (the GPU's cache given back after each)
    assert not _said(caplog, logging.WARNING)
    passed = _said(caplog, logging.INFO)
    assert len(passed) == 2 and passed[0].startswith("LaMa computes on Apple silicon's GPU (experimental) as on the "
                                                     "processor (at most 0 of 255 levels apart")
    assert passed[1].startswith("The layout model computes on Apple silicon's GPU")
    assert "from the next start" in passed[1]
    stored = _stored(s)
    assert stored["schema"] == mpscheck.SCHEMA and set(stored["passes"]) == {LAMA, LAYOUT}
    entry = stored["passes"][LAMA]
    assert entry["macos"] == MACOS and entry["torch"] == torch.__version__ and entry["device"] == M2
    assert [f[0] for f in entry["files"]] == [LAMA_MODEL.installed[0]] and len(entry["files"][0][3]) == 64
    assert set(entry["seconds"]) == {"processor", "gpu"} and entry["checked"]
    text = json.dumps(stored)
    assert str(tmp_path) not in text and "/" not in text and "\\\\" not in text  # (no folder: the files' names alone)
    # nothing moves in the session: the answers were settled before the check
    assert not mpscheck.passed(LAMA) and not mpscheck.passed(LAYOUT) and mpscheck.due(s) == []
    assert mpscheck.check_due(s, makers) == {} and len(made) == 4  # (once a session)
    _new_session(s)
    with caplog.at_level(logging.INFO, logger="taslation.mpscheck"):
        assert mpscheck.passed(LAMA) and mpscheck.passed(LAYOUT) and mpscheck.due(s) == []
    assert any("LaMa and the layout model passed this Mac's check there before" in m
               for m in _said(caplog, logging.INFO))


@pytest.mark.parametrize("case", ["beyond the bound", "raises", "not a number"])
def test_a_gpu_that_computes_otherwise_or_fails_keeps_the_model_on_the_processor_said_once(
        monkeypatch, tmp_path, caplog, case):
    mac = _mac(monkeypatch, tmp_path)
    s = mac.settings
    mpscheck.use(s)

    def lama_off(want):
        out = want.copy()
        out[100:110, 100:110] += np.float32(5 / 255) if case == "beyond the bound" else np.float32(np.nan)
        return out

    def layout_off(want):
        scores, ids, boxes = (np.array(a, copy=True) for a in want)
        if case == "beyond the bound":
            boxes[0] += 1.5
        else:
            scores[1] = np.nan
        return scores, ids, boxes

    makers, made = _makers({LAMA: lama_off, LAYOUT: layout_off},
                           raises=RuntimeError("MPSGraph does not support FFT with this shape") if case == "raises"
                           else None)
    with caplog.at_level(logging.INFO, logger="taslation.mpscheck"):
        assert mpscheck.check_due(s, makers) == {LAMA: False, LAYOUT: False}
    warned = _said(caplog, logging.WARNING)
    assert len(warned) == 2 and warned[0].startswith("LaMa ") and warned[1].startswith("The layout model ")
    assert all("it stays on the processor" in w for w in warned) and not _said(caplog, logging.INFO)
    if case == "beyond the bound":
        assert "computes otherwise" in warned[0] and "at most 5 of 255 levels apart, 300 of" in warned[0]
        assert "at most 1.50000 px" in warned[1]
    elif case == "raises":
        assert "could not be checked" in warned[0] and "(RuntimeError: MPSGraph does not support FFT" in warned[0]
        assert [m[1] for m in made] == ["cpu", "mps", "cpu", "mps"]
    else:
        assert "values not a number" in warned[0] and "1 values not a number" in warned[1]
    assert not torchdev._mps_lock.locked() and mac.emptied == 2
    assert not (Path(s.state_dir) / mpscheck.FILE).exists()  # (a failure is not remembered)
    assert mpscheck.due(s) == [] and mpscheck.check_due(s, makers) == {}  # (once a session, whatever came of it)
    _new_session(s)
    assert not mpscheck.passed(LAMA) and not mpscheck.passed(LAYOUT) and mpscheck.due(s) == [LAMA, LAYOUT]


def test_a_pass_for_one_model_alone_is_kept_beside_the_other_s(monkeypatch, tmp_path):
    s = _mac(monkeypatch, tmp_path).settings
    mpscheck.use(s)
    makers, _made = _makers({LAYOUT: lambda want: (want[0], want[1], want[2] + 3.0)})
    assert mpscheck.check_due(s, makers) == {LAMA: True, LAYOUT: False}
    assert set(_stored(s)["passes"]) == {LAMA}
    _new_session(s)
    assert mpscheck.passed(LAMA) and not mpscheck.passed(LAYOUT) and mpscheck.due(s) == [LAYOUT]
    makers, _made = _makers()
    assert mpscheck.check_due(s, makers) == {LAYOUT: True}
    assert set(_stored(s)["passes"]) == {LAMA, LAYOUT}  # (the file rewritten whole, LaMa's pass in it still)


def test_each_change_of_the_key_checks_again(monkeypatch, tmp_path):
    s = _mac(monkeypatch, tmp_path).settings
    hashed: list[str] = []
    real_digest = mpscheck._digest
    monkeypatch.setattr(mpscheck, "_digest", lambda path: hashed.append(path.name) or real_digest(path))
    _new_session(s)
    assert not mpscheck.passed(LAMA) and hashed == []  # (no pass to compare with: no file read at the start)
    makers, _made = _makers()
    assert mpscheck.check_due(s, makers) == {LAMA: True, LAYOUT: True}
    assert len(hashed) == 3  # (LaMa's file, the layout model's two: read behind the reader, before the check)
    assert all(len(f[3]) == 64 for part in PARTS for f in _stored(s)["passes"][part]["files"])
    hashed.clear()
    _passes_before(s)
    assert len(hashed) == 3
    hashed.clear()
    _new_session(s)
    assert mpscheck.passed(LAMA) and mpscheck.passed(LAYOUT) and hashed == []  # (same size and time: not read again)

    def changed(change) -> tuple[bool, bool]:
        _passes_before(s)
        change()
        _new_session(s)
        return mpscheck.passed(LAMA), mpscheck.passed(LAYOUT)

    def rewrite(path: Path, data: bytes) -> None:  # (written later than before, whatever the clock's grain)
        later = path.stat().st_mtime_ns + 2_000_000_000
        path.write_bytes(data)
        os.utime(path, ns=(later, later))

    assert changed(lambda: None) == (True, True)
    assert changed(lambda: monkeypatch.setattr(macos, "system_version", lambda: "15.2 (24C101)")) == (False, False)
    monkeypatch.setattr(macos, "system_version", lambda: MACOS)
    version = torch.__version__
    assert changed(lambda: monkeypatch.setattr(torch, "__version__", "2.99.0")) == (False, False)
    monkeypatch.setattr(torch, "__version__", version)

    def another_mac():
        monkeypatch.setattr(applegpu, "_read", lambda: applegpu.AppleGpu("Apple M4 Pro", 16384, 24576))
        applegpu.forget()
        torchdev.forget()

    assert changed(another_mac) == (False, False)
    monkeypatch.setattr(applegpu, "_read", lambda: applegpu.AppleGpu(M2, 5461, 8192))
    applegpu.forget()
    torchdev.forget()
    assert changed(lambda: None) == (True, True)
    lama_file = mpscheck.files_of(LAMA, s.models_dir)[0]
    assert changed(lambda: rewrite(lama_file, b"other weights, longer")) == (False, True)  # (another size)
    size = lama_file.stat().st_size
    assert changed(lambda: rewrite(lama_file, b"x" * size)) == (False, True)  # (the same size, other bytes)
    assert changed(lambda: rewrite(lama_file, lama_file.read_bytes())) == (True, True)  # (the same bytes again)
    config = mpscheck.files_of(LAYOUT, s.models_dir)[1]
    assert changed(lambda: config.unlink()) == (True, False)  # (not installed: nothing to check either)
    assert mpscheck.due(s) == []


def test_a_file_not_ours_or_unreadable_is_no_pass_and_no_error(monkeypatch, tmp_path, caplog):
    s = _mac(monkeypatch, tmp_path).settings
    path = Path(s.state_dir) / mpscheck.FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    for text in ("{not json", json.dumps({"schema": 99, "passes": {}}), json.dumps([1, 2]),
                 json.dumps({"schema": mpscheck.SCHEMA, "passes": {"lama": "yes", "other": {}}})):
        path.write_text(text, encoding="utf-8")
        _new_session(s)
        with caplog.at_level(logging.INFO, logger="taslation.mpscheck"):
            assert not mpscheck.passed(LAMA) and mpscheck.due(s) == [LAMA, LAYOUT]
        assert not _said(caplog, logging.WARNING)


def test_without_the_folders_or_the_models_nothing_is_checked(monkeypatch, tmp_path):
    s = _mac(monkeypatch, tmp_path, installed=False).settings
    assert mpscheck.due(s) == [] and not mpscheck.passed(LAMA)  # (no `use`: a tool, a test)
    _new_session(s)
    assert mpscheck.due(s) == []  # (nothing installed)
    _install(s.models_dir)
    _new_session(s)
    assert mpscheck.due(_settings(tmp_path, art_erase="off")) == []  # (settings that never run them)
    assert mpscheck.due(_settings(tmp_path, art_erase="off", detect_model="on")) == [LAYOUT]
    assert mpscheck.due(_settings(tmp_path, erase_mode="classic")) == []


def test_off_a_mac_with_apple_silicon_nothing_is_asked_checked_written_or_said(monkeypatch, tmp_path, caplog):
    s = _settings(tmp_path)
    _install(s.models_dir)
    monkeypatch.setattr(torchdev, "mps", lambda: pytest.fail("MPS asked off a Mac"))
    monkeypatch.setattr(mpscheck, "_digest", lambda path: pytest.fail("a model file hashed off a Mac"))
    mpscheck.use(s)
    with caplog.at_level(logging.DEBUG, logger="taslation.mpscheck"):
        assert not mpscheck.passed(LAMA) and not mpscheck.passed(LAYOUT)
        assert mpscheck.due(s) == [] and mpscheck.check_due(s) == {} and mpscheck.describe() == []
        assert Pipeline(s).warm_page_models() is None
    assert not [r for r in caplog.records if r.name == "taslation.mpscheck"]
    assert not (Path(s.state_dir) / mpscheck.FILE).exists()
    if sys.platform != "darwin":
        assert macos.system_version() == ""  # (the system's version: macOS's sysctl alone)


def test_where_mps_is_not_usable_nothing_is_checked_written_or_warned(monkeypatch, tmp_path, caplog):
    s = _mac(monkeypatch, tmp_path).settings
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: False)  # (GitHub's runner: a virtual GPU)
    mpscheck.use(s)
    with caplog.at_level(logging.INFO, logger="taslation.mpscheck"):
        assert mpscheck.due(s) == [] and not mpscheck.passed(LAMA) and mpscheck.check_due(s) == {}
        assert Pipeline(s).warm_page_models() is None
    assert not _said(caplog, logging.WARNING) and not (Path(s.state_dir) / mpscheck.FILE).exists()
    assert mpscheck.describe() == ["LaMa on Apple silicon's GPU: not usable here (torch's MPS); on the processor",
                                   "The layout model on Apple silicon's GPU: not usable here (torch's MPS); on the "
                                   "processor"]


def test_doctor_s_lines(monkeypatch, tmp_path):
    s = _mac(monkeypatch, tmp_path).settings
    _passes_before(s, [LAMA])
    lines = mpscheck.describe()
    assert lines[0].startswith("LaMa on Apple silicon's GPU (experimental): passed this Mac's check there on ")
    assert lines[0].endswith("(stand-in); on the GPU")
    assert lines[1].startswith("The layout model on Apple silicon's GPU (experimental): no pass of this Mac's check")
    assert "checked behind the window's first page" in lines[1]
    mpscheck.files_of(LAYOUT, s.models_dir)[0].unlink()
    _new_session(s)
    assert mpscheck.describe()[1] == "The layout model on Apple silicon's GPU: not installed"


def test_the_file_is_never_exported_and_is_listed_where_the_state_folder_s_files_are(tmp_path):
    """An export holds only what the stores give of the book (`packs.export_translations`) or of its series
    (`packs.export_dictionary`): the checks' file, which lies in the same state folder, goes into neither file."""
    import zipfile

    from taslation import packs
    from taslation.annotations import AnnotationStore, GlossaryStore
    from taslation.cache import CacheStore, CachedBubble, CachedPage
    from taslation.rename import Stores

    state = tmp_path / "state"
    stores = Stores(CacheStore(state / "cache"), AnnotationStore(state / "annotations"),
                    GlossaryStore(state / "glossary"))
    cache = stores.cache.open("Lantern Quay 1", "fake", "English")
    cache.add(CachedPage(fingerprint="a" * 80, aspect=0.7, bubbles=[CachedBubble(box=(0.1, 0.1, 0.2, 0.2), text="Hi")]))
    cache.save()
    sheet = stores.sheets.open("Lantern Quay", "English")
    sheet.set("灯台", "the lighthouse")
    sheet.save()
    (state / mpscheck.FILE).write_text(json.dumps({"marker": "MARKMPSCHECK"}), encoding="utf-8")
    book, series = tmp_path / "book.mangamod", tmp_path / "series.mangamod"
    packs.export_translations(stores, "Lantern Quay 1", "English", book)
    packs.export_dictionary(stores, "Lantern Quay", "English", series)
    for path, wanted in ((book, "Hi"), (series, "the lighthouse")):
        with zipfile.ZipFile(path) as z:
            held = "".join(z.read(name).decode("utf-8") for name in z.namelist())
        assert wanted in held and "MARKMPSCHECK" not in held and mpscheck.FILE not in held
    assert f"`~/.taslation/{mpscheck.FILE}`" in (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------ the warm-up runs it
def test_the_window_s_warm_up_runs_the_checks_due_behind_and_once(monkeypatch, tmp_path):
    s = _mac(monkeypatch, tmp_path).settings
    mpscheck.use(s)
    makers, made = _makers()
    monkeypatch.setattr(mpscheck, "_maker", lambda part, models_dir: makers[part])
    pipeline = Pipeline(s)
    assert pipeline.layout is None and pipeline.art_eraser is None  # (no model of the page's to warm here)
    thread = pipeline.warm_page_models()
    assert thread is not None
    thread.join(30)
    assert [m[:2] for m in made] == [(LAMA, "cpu"), (LAMA, "mps"), (LAYOUT, "cpu"), (LAYOUT, "mps")]
    assert set(_stored(s)["passes"]) == {LAMA, LAYOUT}
    assert not mpscheck.passed(LAMA) and pipeline.art_eraser is None  # (nothing moved in the session)
    assert pipeline.warm_page_models() is None and len(made) == 4  # (checked once a session)


# ------------------------------------------------------------------ the judgement, where the models run, the flow
@pytest.mark.page_models
def test_without_a_pass_the_two_models_stay_on_the_processor_and_lama_fills_later(monkeypatch, tmp_path):
    s = _mac(monkeypatch, tmp_path).settings
    _new_session(s)
    assert set(n.part for n in place.needs(s, cuda=False)) == {TRANSLATOR, READERS, CPT}
    place.settle(place.make_plan(s, "ask", cuda=False))
    assert not artwork.on_apple_gpu() and artwork.later_here(s.models_dir) and not artwork.available(s.models_dir)
    assert artwork.ArtEraser._device() == "cpu" and LayoutModel._planned() == "cpu"
    pipeline = Pipeline(s)
    assert pipeline.art_eraser is not None and pipeline.art_eraser.later and pipeline.layout is None
    rows = {r.stage: r for r in devices.stage_devices(s, _translator())}
    assert rows["detect"].where() == rows["erase"].where() == "Processor"
    assert rows["ocr"].where() == f"GPU ({M2}, experimental)"


def _translator() -> SimpleNamespace:
    return SimpleNamespace(model="plamo", engine=object(), launch=object(), gpu_share=lambda model: 1.0)


@pytest.mark.page_models
def test_with_both_passes_the_judgement_counts_them_and_they_run_on_the_gpu_at_once(monkeypatch, tmp_path):
    s = _mac(monkeypatch, tmp_path).settings
    _new_session(s)
    before = {n.part: n.mib for n in place.needs(s, cuda=False)}
    _passes_before(s)
    needs = {n.part: n.mib for n in place.needs(s, cuda=False)}
    assert needs == {**before, LAMA: place.LAMA_MIB, LAYOUT: place.LAYOUT_MIB}
    plan = place.settle(place.make_plan(s, "ask", cuda=False))
    total = sum(needs.values()) + place.CONTEXT_MIB + place.MARGIN_MIB
    assert plan.why == place.ROOM and set(plan.gpu) == set(needs) and not plan.short
    assert plan.left == 5461 - sum(needs.values()) - place.CONTEXT_MIB and total <= 5461, total  # (the 8 GB Mac)
    assert artwork.on_apple_gpu() and not artwork.later_here(s.models_dir) and artwork.available(s.models_dir)
    assert artwork.ArtEraser._device() == "mps" and LayoutModel._planned() == "mps"
    pipeline = Pipeline(s)  # (the page's flow as on CUDA: the erase at once, the layout model beside it)
    assert pipeline.art_eraser is not None and not pipeline.art_eraser.later and pipeline.layout is not None
    assert pipeline.layout.uses_gpu()
    rows = {r.stage: r for r in devices.stage_devices(s, _translator())}
    assert rows["detect"].where() == rows["erase"].where() == f"GPU ({M2}, experimental)"
    assert rows["detect"].experimental and rows["erase"].experimental
    place.failed(place.LAMA, "RuntimeError")  # (a failure there this session: the processor, at once as on CUDA)
    assert artwork.ArtEraser._device() == "cpu" and not pipeline.art_eraser.later


@pytest.mark.page_models
def test_one_pass_alone(monkeypatch, tmp_path):
    s = _mac(monkeypatch, tmp_path).settings
    _passes_before(s, [LAMA])  # (LaMa alone: at once on the GPU, the layout model beside it on the processor)
    needs = {n.part for n in place.needs(s, cuda=False)}
    assert LAMA in needs and LAYOUT not in needs
    place.settle(place.make_plan(s, "ask", cuda=False))
    assert artwork.ArtEraser._device() == "mps" and LayoutModel._planned() == "cpu"
    pipeline = Pipeline(s)
    assert not pipeline.art_eraser.later and pipeline.layout is not None and not pipeline.layout.uses_gpu()
    _passes_before(s, [LAYOUT])  # (the layout model alone: on "auto" it runs beside an erase at once alone - none)
    assert {n.part for n in place.needs(s, cuda=False)} & {LAMA, LAYOUT} == set()
    place.settle(place.make_plan(s, "ask", cuda=False))
    pipeline = Pipeline(s)
    assert pipeline.art_eraser.later and pipeline.layout is None
    s.detect_model = "on"  # (asked for: on the GPU by its pass, the erase after the page as before)
    assert LAYOUT in {n.part for n in place.needs(s, cuda=False)}


@pytest.mark.page_models
def test_a_pass_never_makes_the_start_short(monkeypatch, tmp_path, caplog):
    s = _mac(monkeypatch, tmp_path).settings
    _new_session(s)
    rest = sum(n.mib for n in place.needs(s, cuda=False)) + place.CONTEXT_MIB + place.MARGIN_MIB
    for room, kept in ((place.LAMA_MIB + place.LAYOUT_MIB, {LAMA, LAYOUT}), (place.LAMA_MIB + 100, {LAMA}),
                       (place.LAMA_MIB - 1, set()), (-200, set())):
        place.reset()
        _mac(monkeypatch, tmp_path, memory_gib=32, working_set_mib=rest + room)
        torchdev.forget()
        _passes_before(s)
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="taslation.ocr.place"):
            plan = place.make_plan(s, "ask", cuda=False)
        assert set(plan.gpu) & {LAMA, LAYOUT} == kept and not set(plan.cpu) & {LAMA, LAYOUT}
        assert {TRANSLATOR, READERS} <= set(plan.gpu) or room < 0
        if room >= 0:
            assert plan.why == place.ROOM and not plan.short and not plan.asks  # (no box for a pass)
        dropped = [m for m in caplog.messages if "passed this Mac's check there, but the start would be short" in m]
        assert len(dropped) == 2 - len(kept)
        place.settle(plan)
        assert artwork.on_apple_gpu() == (LAMA in kept) and artwork.later_here(s.models_dir) == (LAMA not in kept)


# ------------------------------------------------------------------ the real models, on the processor alone
@pytest.mark.page_models
@real_models
def test_the_real_models_pass_their_own_check_on_the_processor_against_itself(monkeypatch, tmp_path, capsys):
    """The check with the real models, its GPU's half run on the processor too (no GPU is used here; the layout
    model's second copy unfolded, as a GPU of this kind gets it): the inputs give what the check needs (the page three
    sure boxes on the processor, the window a filled hole), the two halves alike within the bounds, and the seconds
    of the processor's half said for the run - what the check costs on a Mac's processor is of that order; its GPU's
    half has never been measured."""
    seconds: dict[str, float] = {}
    for part in PARTS:
        answers: list = []
        real = mpscheck._maker(part, REAL.models_dir)

        class Seen:
            def __init__(self, model):
                self.model = model

            def raw(self, *given):
                answers.append(self.model.raw(*given))
                return answers[-1]

        def make(device, real=real, part=part):
            if part == LAYOUT and device == torchdev.MPS:
                monkeypatch.setattr(layout_mod, "FOLD_NORMS", False)
            return Seen(real("cpu"))

        assert mpscheck._check(part, {"stand-in": part}, tmp_path, make), part
        entry = json.loads((tmp_path / mpscheck.FILE).read_text(encoding="utf-8"))["passes"][part]
        seconds[part] = entry["seconds"]["processor"]
        if part == LAMA:
            image, hole = mpscheck.lama_input()
            picture = answers[0]
            assert picture.shape == image.shape and np.isfinite(picture).all()
            # the drawing kept around the hole (2.0 levels apart on average, measured 2026-12-08) and the hole filled
            # with a drawing of its own, not one flat tone (a standard deviation of 0.18 there)
            assert np.abs(picture[~hole] * 255 - image[~hole]).mean() < 6 and picture[hole].std() > 0.02
        else:
            scores, ids, _boxes = answers[0]
            assert int((scores >= mpscheck.LAYOUT_SURE).sum()) >= 3, scores.max()
            assert layout_mod.CLASSES.get(int(ids[int(np.argmax(scores))]))
    with capsys.disabled():  # (on the run's own output, at a line's start: the runner takes it for a notice)
        print(f"\n::notice title=The check of the page's models, the processor's half::LaMa {seconds[LAMA]:.2f} s, "
              f"the layout model {seconds[LAYOUT]:.2f} s (loads included; {torch.get_num_threads()} threads, "
              f"torch {torch.__version__}, {sys.platform}); the GPU's half on a Mac not known", flush=True)


# ------------------------------------------------------------------ on macOS: torch's MPS asked for real
@darwin_only
def test_on_this_mac_nothing_is_checked_where_mps_is_not_usable(monkeypatch, tmp_path, caplog, capsys):
    """torch's MPS as the start asks it here: not available (the runner's virtual GPU) - nothing is due, checked,
    written or warned. Where it is (a real Mac with Apple silicon running the suite), the check runs on the models
    installed and what it found is said for the run: the lines a person with a Mac reports (docs/DEVELOPMENT.md)."""
    monkeypatch.setattr(torchdev, "mps_platform", TRUE_MPS_PLATFORM)
    monkeypatch.setattr(applegpu, "_read", TRUE_READ)
    applegpu.forget()
    torchdev.forget()
    s = Settings(state_dir=tmp_path / "state", models_dir=REAL.models_dir)
    mpscheck.use(s)
    with caplog.at_level(logging.INFO, logger="taslation.mpscheck"):
        usable = torchdev.mps()
        found = mpscheck.check_due(s)
    said = _said(caplog, logging.INFO) + _said(caplog, logging.WARNING)
    version = macos.system_version()
    with capsys.disabled():
        print(f"\n::notice title=The check of the page's models on Apple silicon's GPU::macOS {version}; MPS usable "
              f"{usable}; checked {found or 'nothing'}; said: {' | '.join(said) or 'nothing'}", flush=True)
    assert re.fullmatch(r"\d+(\.\d+){0,2} \(\w+\)", version), version  # (the version and its build, as the key has)
    if not usable:
        assert found == {} and not said and mpscheck.due(s) == [] and not mpscheck.passed(LAMA)
        assert not (tmp_path / "state" / mpscheck.FILE).exists()
