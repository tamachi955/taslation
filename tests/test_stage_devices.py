"""Where each stage of a page runs (`taslation.devices`): detection, OCR, the translator and the erase on "GPU (its
name)" or "CPU" - the layout model and LaMa on the GPU only where torch has CUDA and they are in use, the classical
detectors on the CPU, the OCR readers where `ocr.place` puts them (tests/test_ocr_place.py), the translation model
where the engine serves it (all on the GPU or all on the processor, `ChatTranslator.gpu_share`; nothing started to find
out; the processor and the note why where the engine could not use the GPU) - and the models that run there by their
public names; the seconds a page from the last pages lettered (`StageTimes`, kept in the state folder when TASlation
closes). Tools > System... shows where and what, `taslation doctor` prints all of it."""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from types import SimpleNamespace

import pytest
from fake_engine import FakeEngine, use_engine
from fake_llama_server import FakeLlamaServer
from helpers import EN_TEXTS, FakeOcr

from taslation import cli, devices, llama_server
from taslation.cache import CacheStore
from taslation.config import Settings
from taslation.detect import layout
from taslation.devices import KEEP_PAGES, TIMINGS_FILE, StageDevice, StageTimes, lines, stage_devices
from taslation.i18n import CATALOGS, FEATURE_LANGUAGES, set_language
from taslation.ocr import place
from taslation.pipeline import Pipeline
from taslation.render import artwork
from taslation.translate import DictTranslator
from taslation.translate.models import make_translator
from taslation.ui import theme
from taslation.ui.dialogs import settings as dlg
from taslation.ui.dialogs import system_page
from taslation.ui.dialogs.system_page import SystemPage

GPU = "NVIDIA Test GPU"
LAYOUT = "comic-text-and-bubble-detector"
CLASSICAL = ("The classical detectors",)
FILL = ("The paper fill",)


class Ps:
    """A translator its engine serves (``engine`` and ``launch``, as `ChatTranslator`'s) whose `gpu_share` says
    *share*: 1.0 all on the GPU, 0.0 all on the processor, None not served now."""

    def __init__(self, share, model="qwen3.5:4b"):
        self.share, self.model = share, model
        self.engine = self.launch = object()

    def gpu_share(self, model=None):
        assert model == self.model
        return self.share


TRUE_AVAILABLE = artwork.__dict__["available"]  # (taken before the suite's fixture stands it down)


@pytest.fixture
def models(monkeypatch):
    """Which page models are installed: the layout model and LaMa, as the test says; whether the erase runs is the
    rule's to say (`artwork.available`, with the *cuda* the test gives)."""
    have = {"layout": False, "lama": False}
    monkeypatch.setattr(layout, "available", lambda models_dir: have["layout"])
    monkeypatch.setattr(artwork, "available", TRUE_AVAILABLE)
    monkeypatch.setattr(artwork, "installed", lambda models_dir: have["lama"])
    return have


def _settings(tmp_path, **kw):
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", **kw)


def _by_stage(rows):
    return {r.stage: r for r in rows}


def _all(widget):
    found, stack = [], [widget]
    while stack:
        w = stack.pop(0)
        found.append(w)
        stack.extend(w.winfo_children())
    return found


# ------------------------------------------------------------------ the seconds a page
def test_a_page_s_laps_become_its_stages_and_the_mean_is_per_stage():
    times = StageTimes()
    times.add({"fingerprint": 0.01, "detect": 0.5, "ocr": 1.0, "translate": 3.0, "render": 0.2})
    times.add({"detect": 0.7, "ocr": 2.0, "render": 0.4})  # from the cache: no translation
    times.add({"fingerprint": 0.01})  # nothing of a stage: no page
    assert len(times) == 2
    assert times.per_page() == pytest.approx({"detect": 0.6, "ocr": 1.5, "translate": 3.0, "erase": 0.3})


def test_only_the_last_pages_count():
    times = StageTimes()
    for n in range(KEEP_PAGES + 5):
        times.add({"detect": float(n)})
    assert len(times) == KEEP_PAGES
    assert times.per_page()["detect"] == pytest.approx(sum(range(5, KEEP_PAGES + 5)) / KEEP_PAGES)


def test_the_seconds_are_kept_in_the_state_folder_as_numbers_alone(tmp_path):
    StageTimes().save(tmp_path)  # none: no file
    assert not (tmp_path / TIMINGS_FILE).exists()
    times = StageTimes()
    times.add({"detect": 0.12345, "ocr": 1.0, "translate": 2.0, "render": 0.5})
    times.save(tmp_path)
    data = json.loads((tmp_path / TIMINGS_FILE).read_text(encoding="utf-8"))
    assert data == {"pages": [{"detect": 0.123, "ocr": 1.0, "translate": 2.0, "erase": 0.5}]}
    again = StageTimes.load(tmp_path)
    assert len(again) == 1 and again.per_page()["erase"] == 0.5


def test_a_damaged_or_missing_file_is_no_seconds(tmp_path):
    assert len(StageTimes.load(tmp_path)) == 0
    (tmp_path / TIMINGS_FILE).write_text("{not json", encoding="utf-8")
    assert len(StageTimes.load(tmp_path)) == 0
    (tmp_path / TIMINGS_FILE).write_text('{"pages": [1, {"ocr": "x"}, {"ocr": -1}, {"ocr": 2}]}', encoding="utf-8")
    assert StageTimes.load(tmp_path).per_page() == {"ocr": 2.0}


def test_the_pipeline_times_each_page_it_letters(tmp_path, sample_page):
    settings = Settings(state_dir=tmp_path / "state")
    cache = CacheStore(settings.cache_dir).open("Timed Book", "fake")
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS), cache=cache)
    p.process(sample_page)
    assert len(p.stage_times) == 1
    assert set(p.stage_times.per_page()) == {"detect", "ocr", "translate", "erase"}
    devices.save_times(p, settings.state_dir)
    assert len(StageTimes.load(settings.state_dir)) == 1
    devices.save_times(SimpleNamespace(), settings.state_dir)  # a window without a pipeline: nothing to keep
    devices.save_times(None, settings.state_dir)


def test_the_list_s_seconds():
    assert devices.seconds_text(None) == "-"
    assert devices.seconds_text(0.43) == "0.4 s"
    assert devices.seconds_text(12.4) == "12 s"


# ------------------------------------------------------------------ the devices
def test_without_cuda_everything_is_on_the_cpu(tmp_path, models):
    models.update(layout=True, lama=True)
    settings = _settings(tmp_path, detect_model="on", art_erase="lama")
    rows = _by_stage(stage_devices(settings, Ps(0.0), cuda=False))
    assert [r.stage for r in stage_devices(_settings(tmp_path), Ps(None), cuda=False)] == list(devices.STAGES)
    assert {s: r.device for s, r in rows.items()} == {"detect": "cpu", "ocr": "cpu", "translate": "cpu", "erase": "cpu"}
    assert rows["detect"].models == (LAYOUT, *CLASSICAL)
    assert rows["erase"].models == ("LaMa", *FILL)  # "lama": on the CPU too
    assert rows["detect"].where() == "Processor" and rows["detect"].note == rows["erase"].note == ""


def test_without_cuda_the_default_inpainting_is_the_paper_fill_and_auto_takes_no_layout_model(tmp_path, models):
    models.update(layout=True, lama=True)
    rows = _by_stage(stage_devices(_settings(tmp_path), Ps(None), cuda=False))  # the defaults: both "auto"
    assert rows["erase"].device == "cpu" and rows["erase"].models == FILL
    assert rows["detect"].device == "cpu" and rows["detect"].models == CLASSICAL  # as before
    with_gpu = _by_stage(stage_devices(_settings(tmp_path), Ps(None), cuda=True, gpu=GPU))
    assert with_gpu["erase"].where() == f"GPU ({GPU})" and with_gpu["erase"].models == ("LaMa", *FILL)
    assert with_gpu["detect"].where() == f"GPU ({GPU})"
    assert with_gpu["detect"].models == (LAYOUT, *CLASSICAL)
    off = _by_stage(stage_devices(_settings(tmp_path, detect_model="off"), Ps(None), cuda=True, gpu=GPU))
    assert off["detect"].models == CLASSICAL and off["erase"].where() == f"GPU ({GPU})"
    models.update(layout=False, lama=False)  # a no to the two models at the installation: as before, GPU or none
    for cuda in (True, False):
        declined = _by_stage(stage_devices(_settings(tmp_path), Ps(None), cuda=cuda, gpu=GPU))
        assert declined["detect"].models == CLASSICAL and declined["erase"].models == FILL


TRUE_LATER = artwork.__dict__["later_here"]  # (taken before the suite's fixture stands it down)


def test_without_cuda_the_inpainting_after_the_page_names_lama_on_the_cpu(tmp_path, models, monkeypatch):
    """art_erase "auto" with the model installed and no GPU: LaMa draws after the page is shown (`artwork.later_here`),
    and the list names it, on the CPU, with no layout model; not with detect_model "on", "off" or no weights."""
    monkeypatch.setattr(artwork, "later_here", TRUE_LATER)
    models.update(layout=True, lama=True)
    rows = _by_stage(stage_devices(_settings(tmp_path), Ps(None), cuda=False))
    assert rows["erase"].device == "cpu" and rows["erase"].models == ("LaMa", *FILL)
    assert rows["detect"].models == CLASSICAL
    on = _by_stage(stage_devices(_settings(tmp_path, detect_model="on"), Ps(None), cuda=False))
    assert on["erase"].models == FILL
    off = _by_stage(stage_devices(_settings(tmp_path, art_erase="off"), Ps(None), cuda=False))
    assert off["erase"].models == FILL
    models.update(lama=False)
    assert _by_stage(stage_devices(_settings(tmp_path), Ps(None), cuda=False))["erase"].models == FILL


def test_the_system_page_and_the_pipeline_ask_torch_the_same_question(tmp_path, models, monkeypatch):
    """Without *cuda*, the stages take the rule's answer (`artwork.has_cuda`, asked once a session)."""
    models.update(lama=True)
    monkeypatch.setattr(artwork, "_cuda", None)
    asked = []
    monkeypatch.setattr(devices, "cuda_available", lambda: asked.append(1) or False)
    rows = _by_stage(stage_devices(_settings(tmp_path), Ps(None), gpu=""))
    stage_devices(_settings(tmp_path), Ps(None), gpu="")
    assert rows["erase"].models == FILL and len(asked) == 1


def test_with_cuda_the_page_models_in_use_are_on_the_gpu(tmp_path, models):
    models.update(layout=True, lama=True)
    rows = _by_stage(stage_devices(_settings(tmp_path, detect_model="on", art_erase="auto"),
                                   Ps(1.0), cuda=True, gpu=GPU))
    assert rows["detect"].where() == f"GPU ({GPU})"
    assert rows["erase"].where() == f"GPU ({GPU})"
    assert rows["translate"].where() == f"GPU ({GPU})" and rows["translate"].models == ("Qwen3.5 4B",)
    # (the OCR readers: "auto" judges no facts in the tests, tests/conftest.py; charspot alone in an empty folder)
    assert rows["ocr"].where() == "Processor" and rows["ocr"].models == ("manga-ocr-charspot-small",)
    assert rows["ocr"].note == "The room on the GPU is not known"


def test_models_not_in_use_or_not_installed_leave_it_to_the_cpu(tmp_path, models):
    rows = _by_stage(stage_devices(_settings(tmp_path, detect_model="on", art_erase="auto"), Ps(None), cuda=True,
                                   gpu=GPU))
    assert rows["detect"].device == "cpu" and rows["detect"].models == CLASSICAL
    assert rows["erase"].device == "cpu" and rows["erase"].models == FILL
    models.update(layout=True, lama=True)
    off = _by_stage(stage_devices(_settings(tmp_path, detect_model="off", art_erase="off"), Ps(None), cuda=True,
                                  gpu=GPU))
    assert off["detect"].device == "cpu" and off["erase"].device == "cpu"
    auto = _by_stage(stage_devices(_settings(tmp_path, detect_model="auto", art_erase="auto"), Ps(None), cuda=True,
                                   gpu=""))
    assert auto["detect"].device == "gpu" and auto["detect"].where() == "GPU"  # with LaMa, the layout model too
    classic = _by_stage(stage_devices(_settings(tmp_path, art_erase="auto", erase_mode="classic"), Ps(None), cuda=True,
                                      gpu=GPU))
    assert classic["erase"].device == "cpu"  # the classic erase has no LaMa


@pytest.mark.parametrize("share, device, where, note", [
    (1.0, "gpu", f"GPU ({GPU})", ""),
    (0.0, "cpu", "Processor", ""),
    (None, "", "-", "Not loaded now"),
])
def test_the_translation_model_is_where_the_engine_serves_it(tmp_path, models, share, device, where, note):
    row = _by_stage(stage_devices(_settings(tmp_path), Ps(share), cuda=True, gpu=GPU))["translate"]
    assert (row.device, row.where(), row.note, row.models) == (device, where, note, ("Qwen3.5 4B",))


@pytest.mark.parametrize("share", [0.0, None])
def test_a_gpu_the_engine_could_not_use_is_the_processor_and_the_note_says_why(tmp_path, models, share):
    """(`llama_server.gpu_unusable`: a CUDA build the driver is too old for) The translator row says the processor,
    served now or not, with ``ollama.gpu_unusable`` in the window's language as its note (`devices.gpu_unusable_note`),
    in the System page's list and in doctor's lines."""
    assert devices.gpu_unusable_note() == ""
    llama_server.mark_gpu_unusable("CUDA error: the provided PTX was compiled with an unsupported toolchain.")
    row = _by_stage(stage_devices(_settings(tmp_path), Ps(share), cuda=True, gpu=GPU))["translate"]
    note = devices.gpu_unusable_note()
    assert note.startswith("The translation runs on the processor, because the translation program could not use ")
    assert (row.device, row.where(), row.note) == ("cpu", "Processor", note)
    assert lines(_settings(tmp_path), StageTimes(), Ps(share), cuda=False)[2] == \
        f"  Translating: Processor (Qwen3.5 4B; {note}); not timed yet"
    set_language("ja")
    try:
        assert devices.gpu_unusable_note().startswith("翻訳プログラムがグラフィックボードを使えなかったため")
    finally:
        set_language("en")


def test_the_translation_model_goes_by_the_name_the_reader_knows(tmp_path, models):
    """PLaMo by its public name, not the id TASlation gives it (with or without the tag Ollama added), Qwen too."""
    for model, shown in (("taslation-plamo3-translate-2b", "PLaMo 3 Translate 2B"),
                         ("taslation-plamo3-translate-2b:latest", "PLaMo 3 Translate 2B"),
                         ("qwen3.5:4b", "Qwen3.5 4B")):
        row = _by_stage(stage_devices(_settings(tmp_path), Ps(None, model=model), cuda=False))["translate"]
        assert row.models == (shown,) and devices.translator_name(model) == shown


def test_a_translator_that_is_not_the_engine_s_asks_for_the_settings_model(tmp_path, models, monkeypatch):
    monkeypatch.setattr(llama_server, "small_gpu", lambda: True)  # (the launch's KV cache: not this computer's NVML)
    with FakeLlamaServer() as fake:
        engine = use_engine(monkeypatch, FakeEngine(fake))
        settings = _settings(tmp_path, translator_model="qwen3.5:4b", translator_device="gpu")
        engine.serve(make_translator(settings).launch)  # (served for the window's translator)
        row = _by_stage(stage_devices(settings, DictTranslator(EN_TEXTS), cuda=True, gpu=GPU))["translate"]
        assert row.device == "gpu" and row.where() == f"GPU ({GPU})" and row.models == ("Qwen3.5 4B",)
        engine.stop()
        row = _by_stage(stage_devices(settings, None, cuda=False))["translate"]
        assert row.note == "Not loaded now" and engine.starts == 1  # asking starts nothing
        assert not fake.requests  # nor sends a request


def test_the_doctor_s_lines(tmp_path, models):
    settings = _settings(tmp_path)
    out = lines(settings, StageTimes(), Ps(1.0), cuda=False)
    assert out[0] == "  Finding the text: Processor (The classical detectors); not timed yet"
    assert out[2] == "  Translating: GPU (Qwen3.5 4B); not timed yet"  # no name known without CUDA in torch
    assert out[-1].startswith("  (seconds a page: none yet")
    times = StageTimes([{"detect": 0.25, "ocr": 1.5, "translate": 4.0, "erase": 0.5}])
    out = lines(settings, times, Ps(None), cuda=False)
    assert out[1] == "  Reading the text (OCR): Processor (manga-ocr-charspot-small); 1.5 s a page"
    assert out[2] == "  Translating: - (Qwen3.5 4B; Not loaded now); 4.0 s a page"
    assert out[-1] == "  (seconds a page: the mean of the last 1 page(s) lettered)"


def test_doctor_prints_where_each_stage_runs(tmp_path, monkeypatch, capsys):
    got = []
    monkeypatch.setattr(devices, "lines", lambda settings: got.append(settings) or ["  Detection: CPU (x); not timed yet"])
    use_engine(monkeypatch, FakeEngine())  # (no model installed in the test's folder: doctor starts nothing)
    settings = _settings(tmp_path)
    cli.cmd_doctor(argparse.Namespace(), settings)
    out = capsys.readouterr().out
    assert "Where each stage runs:\n  Detection: CPU (x); not timed yet\n" in out and got == [settings]
    assert out.index("Where each stage runs:") < out.index("Result:")


def test_the_gpu_name_needs_no_cuda_context(monkeypatch):
    fake_torch = SimpleNamespace(cuda=SimpleNamespace(is_initialized=lambda: False,
                                                      get_device_name=lambda i: pytest.fail("CUDA asked")))
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    monkeypatch.setattr(devices, "nvml_name", lambda: "From NVML")
    assert devices.gpu_name() == "From NVML"
    fake_torch.cuda.is_initialized = lambda: True
    fake_torch.cuda.get_device_name = lambda i: "From torch"
    assert devices.gpu_name() == "From torch"


def test_the_stage_names_are_in_the_window_s_language(tmp_path, models):
    set_language("ja")
    try:
        assert StageDevice("ocr", "cpu", ("x",)).where() == "CPU"
        assert StageDevice("x", "both", ("x",), share=0.25).where() == "GPU と CPU（25 % が GPU）"
        row = _by_stage(stage_devices(_settings(tmp_path), Ps(None), cuda=False))["translate"]
        assert row.note == "今は読み込まれていません" and row.models == ("Qwen3.5 4B",)
        assert lines(_settings(tmp_path), StageTimes(), Ps(None), cuda=False)[0].startswith("  文字の検出: CPU (従来の検出)")
    finally:
        set_language("en")


# ------------------------------------------------------------------ Tools > System...
OCR_ON_GPU = ("manga-ocr-charspot-small (GPU)", "manga-ocr-nar-small (GPU)", "manga-ocr-base-CPT (Processor)")


def _rows():
    return [StageDevice("detect", "gpu", (LAYOUT, *CLASSICAL), GPU),
            StageDevice("ocr", "gpu", OCR_ON_GPU, GPU),
            StageDevice("translate", "", ("PLaMo 3 Translate 2B",), note="Not loaded now"),
            StageDevice("erase", "cpu", FILL)]


def test_the_system_page_lists_the_stages_with_where_they_run_and_their_models(hidden_root, tmp_path):
    times = StageTimes([{"detect": 0.5, "ocr": 2.0, "erase": 0.25}])
    page = SystemPage(hidden_root, _settings(tmp_path), 400, pipeline=lambda: SimpleNamespace(stage_times=times),
                      look=_rows)
    assert not page.shown_rows and not page._cells  # nothing looked at before it is shown
    page.refresh(wait=True)
    assert page.shown_rows == [
        ("Finding the text", f"GPU ({GPU})", f"{LAYOUT}\nThe classical detectors", ""),
        ("Reading the text (OCR)", f"GPU ({GPU})", "\n".join(OCR_ON_GPU), ""),
        ("Translating", "-", "PLaMo 3 Translate 2B", "Not loaded now"),
        ("Erasing and lettering", "Processor", "The paper fill", "")]
    headings = sorted(str(w.cget("text")) for w in page.table.grid_slaves(row=0))
    assert headings == ["Model", "Runs on", "Stage"]  # (the seconds a page are not on the page: Copy a report has them)
    note = page.note_var.get().replace("\n", " ")
    assert note == "Only an NVIDIA GPU with CUDA counts here; nothing is loaded to find out."
    assert str(page.again_btn.cget("state")) == "normal" and page.state_var.get() == ""
    cell = page.table.grid_slaves(row=3, column=2)[0]  # the translator's: its name, the note under it in grey
    name, line = cell.winfo_children()
    assert str(name.cget("text")) == "PLaMo 3 Translate 2B" and str(line.cget("text")) == "Not loaded now"
    assert str(line.cget("foreground")) == str(theme.colour("note"))


def test_the_system_page_says_why_the_translation_runs_on_the_processor(hidden_root, tmp_path, models):
    """A GPU the engine could not use this session: the translator's row says CPU, ``ollama.gpu_unusable`` under the
    model's name in grey."""
    llama_server.mark_gpu_unusable("CUDA error: the provided PTX was compiled with an unsupported toolchain.")
    settings = _settings(tmp_path)
    page = SystemPage(hidden_root, settings, 400, look=lambda: stage_devices(settings, Ps(0.0), cuda=False))
    page.refresh(wait=True)
    note = devices.gpu_unusable_note()
    assert note and page.shown_rows[2] == ("Translating", "Processor", "Qwen3.5 4B", note)
    name, line = page.table.grid_slaves(row=3, column=2)[0].winfo_children()
    assert str(name.cget("text")) == "Qwen3.5 4B"
    assert str(line.cget("text")).replace("\n", " ") == note  # (wrapped to the column's width)
    assert str(line.cget("foreground")) == str(theme.colour("note"))


def test_below_the_list_only_the_start_short_of_memory_and_the_update_check(hidden_root, tmp_path):
    page = SystemPage(hidden_root, _settings(tmp_path, gpu_short="processor"), 400, look=_rows)
    checks = [w for w in _all(page) if w.winfo_class() == "TCheckbutton"]
    assert [str(c.cget("text")).replace("\n", " ") for c in checks] == [system_page.GPU_SHORT_LABEL,
                                                                        system_page.UPDATE_CHECK_LABEL]
    # (the one box of choices: Translate on, under the translation program's group)
    assert [w for w in _all(page) if w.winfo_class() in ("TCombobox", "TEntry", "TSpinbox")] == [page.device_box]
    assert (page.gpu_short_value(), page.update_check_value()) == ("processor", "off")


def test_long_names_take_another_line_instead_of_running_off_the_page(hidden_root, tmp_path):
    long_gpu = "NVIDIA GeForce RTX 4090 Laptop GPU with a long name"
    rows = [StageDevice("detect", "gpu", (LAYOUT, *CLASSICAL), long_gpu),
            StageDevice("ocr", "cpu", ("manga-ocr-charspot-small",)),
            StageDevice("translate", "both", ("a-reader-s-own-model-with-a-very-long-name:latest",), long_gpu, 0.4),
            StageDevice("erase", "cpu", FILL)]
    page = SystemPage(hidden_root, _settings(tmp_path), 360, look=lambda: rows)
    page.refresh(wait=True)
    page.update_idletasks()
    assert page.table.winfo_reqwidth() <= 360
    texts = [str(w.cget("text")) for cell in page._cells for w in (cell.winfo_children() or [cell])]
    assert any(len(text.splitlines()) > 1 and "NVIDIA" in text for text in texts)
    assert any(len(text.splitlines()) > 1 and "a-reader-s-own" in text for text in texts)


def test_the_three_columns_share_the_page():
    from taslation.ui.dialogs.system_page import GAP, column_widths

    widths = column_widths(400)
    assert sum(widths) == 400 - 3 * GAP and widths[2] == max(widths)  # (the models' the widest)


def test_the_system_page_says_a_failure_to_look(hidden_root, tmp_path):
    page = SystemPage(hidden_root, _settings(tmp_path), 400, pipeline=lambda: None, look=_rows)
    page.refresh(wait=True)
    assert len(page.shown_rows) == 4

    def broken():
        raise OSError("no")

    page.look = broken
    page.refresh(wait=True)
    assert not page.shown_rows and not page._cells and page.state_var.get() == "Could not look: OSError"
    page.look = _rows
    page.refresh(wait=True)
    assert len(page.shown_rows) == 4 and page.state_var.get() == ""


def test_the_system_page_looks_on_a_thread_once_shown(hidden_root, tmp_path):
    seen = []

    def look():
        seen.append(threading.current_thread() is threading.main_thread())
        return _rows()

    page = SystemPage(hidden_root, _settings(tmp_path), 400, look=look)
    page.shown()
    assert page.state_var.get() == "Looking..." and str(page.again_btn.cget("state")) == "disabled"
    page._thread.join(5)
    end = time.monotonic() + 5
    while not page.shown_rows and time.monotonic() < end:  # the page looks every POLL_MS
        hidden_root.update()
        time.sleep(0.02)
    assert seen == [False] and len(page.shown_rows) == 4 and len(page._cells) == 12
    page.shown()  # shown again: no second look
    assert seen == [False]


def test_the_settings_dialog_has_a_system_page_that_looks_when_chosen(hidden_root, tmp_path, monkeypatch):
    monkeypatch.setattr(dlg, "place_window", lambda win, parent=None: None)
    looked, program = [], []
    monkeypatch.setattr(devices, "stage_devices",
                        lambda settings, translator=None, ocr=None: looked.append((translator, ocr)) or _rows())
    monkeypatch.setattr(devices, "engine_facts",
                        lambda settings, translator=None: program.append(translator) or devices.EngineFacts())
    settings = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models",
                        config_path=tmp_path / "taslation.toml")
    window_translator, window_ocr = object(), object()
    d = dlg.SettingsDialog(hidden_root, settings, pipeline=lambda: SimpleNamespace(
        translator=window_translator, ocr=window_ocr, stage_times=StageTimes()))
    assert [d.pages.tab(t, "text") for t in d.pages.tabs()] == ["General", "System"]
    assert not d.system.looked
    d.pages.select(d.system_tab)
    hidden_root.update()
    assert d.system.looked
    d.system._thread.join(5)
    assert looked == [(window_translator, window_ocr)]  # the window's own translator is asked, and its OCR readers
    assert program == [window_translator]  # (the translation program's group: the same translator, the same look)


# ------------------------------------------------------------------ Tools > System...: the translation program
PIN, OLDER = "b2", "b1"  # made-up releases (never the pinned one's name: tests/test_engine_install.py)
PTX = "CUDA error: the provided PTX was compiled with an unsupported toolchain."
ADVICE = ("Update the NVIDIA graphics driver, with the NVIDIA app or from NVIDIA's driver download page, then start "
          "TASlation again.")
# CUDA 13's libraries beside the backend as the system names them (`llama_server._CUDA_DLL`: Windows' DLLs, the shared
# objects elsewhere)
CUDA_13 = ("cudart64_13.dll", "cublas64_13.dll", "cublasLt64_13.dll") if sys.platform == "win32" else (
    "libcudart.so.13", "libcublas.so.13", "libcublasLt.so.13")


def _app(tmp_path, monkeypatch, program=True, stamp=(PIN, "cuda"), pin=PIN, backend=True, libraries=CUDA_13):
    """An app folder of the test's own as the installer leaves it (`config.REPO_DIR`): the pin file naming *pin*, the
    engine folder with the program, the installer's stamp (*stamp*: release, variant; None none), the CUDA backend and
    the CUDA libraries beside it - each there or not as the test says."""
    app = tmp_path / "app"
    engine = app / llama_server.ENGINE_FOLDER
    engine.mkdir(parents=True)
    if program:
        (engine / llama_server.EXE_NAME).write_bytes(b"MZ")
    if stamp is not None:
        (engine / llama_server.STAMP_FILE).write_text(json.dumps(
            {"tag": stamp[0], "variant": stamp[1], "files": [], "installed": "2026-12-02T00:00:00Z"}), "utf-8")
    if pin:
        (app / llama_server.PIN_FILE).write_text(json.dumps({"tag": pin, "variants": {}}), "utf-8")
    if backend:
        (engine / llama_server.BACKEND_DLL).write_bytes(b"MZ")
        for name in libraries:
            (engine / name).write_bytes(b"MZ")
    monkeypatch.setattr("taslation.config.REPO_DIR", app)
    return app


def _facts(tmp_path, share=1.0, gpu=GPU, mib=6144, driver="621.47", **kw):
    """The facts of the test's app folder for a translator served *share* on the GPU (`Ps`), a card of *gpu* and *mib*
    (none: "" and 0) and a driver of *driver* - NVML never asked."""
    return devices.engine_facts(_settings(tmp_path, **kw), Ps(share), gpu=gpu, gpu_mib=mib, driver=driver)


def test_the_group_says_the_program_its_release_the_card_the_driver_its_gpu_support_and_this_session(tmp_path,
                                                                                                  monkeypatch):
    app = _app(tmp_path, monkeypatch)
    facts = _facts(tmp_path)
    assert facts == devices.EngineFacts(str(app / "engine" / llama_server.EXE_NAME), PIN, "cuda", PIN, GPU, 6144,
                                        "621.47", True, "13", "gpu", "", "", "cuda")
    assert devices.engine_rows(facts) == [
        ("Program", "Installed", ""),
        ("Release", "installed b2 (CUDA), expected b2", ""),
        ("Graphics card", f"{GPU}, 6 GB", ""),
        ("Graphics driver", "621.47", ""),
        ("GPU support", "Present (CUDA 13)", ""),
        ("This session", "On the GPU", "")]
    assert devices.memory_gb(5939) == "5.8" and devices.memory_gb(8192) == "8"


def test_a_translator_not_served_yet_is_not_started_yet(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch)
    facts = _facts(tmp_path, share=None)
    assert facts.state == "" and devices.engine_rows(facts)[-1] == ("This session", "Not started yet", "")


def test_without_the_installer_s_stamp_the_release_is_unknown(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch, stamp=None)  # (an engine unpacked by hand)
    facts = _facts(tmp_path)
    assert (facts.installed, facts.variant) == ("", "")
    assert devices.engine_rows(facts)[1] == ("Release", "installed unknown, expected b2", "")


def test_a_release_other_than_the_pinned_one_is_said(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch, stamp=(OLDER, "cuda"))
    assert devices.engine_rows(_facts(tmp_path))[1] == ("Release", "installed b1 (CUDA), expected b2",
                                                        "Not the release this version of TASlation expects.")
    _app(tmp_path / "nopin", monkeypatch, pin="")  # (no pin file: nothing to set against)
    assert devices.engine_rows(_facts(tmp_path))[1] == ("Release", "installed b2 (CUDA), expected unknown", "")


def test_a_program_without_its_gpu_part_says_so(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch, stamp=(PIN, "cpu"), backend=False)  # (the processor's build)
    facts = _facts(tmp_path, share=0.0)
    assert not facts.backend and facts.cuda == ""
    rows = dict((what, value) for what, value, _note in devices.engine_rows(facts))
    assert rows["Release"] == "installed b2 (CPU), expected b2" and rows["GPU support"] == "Not installed"


@pytest.mark.parametrize("libraries", [(), ("cudart64_110.dll",), ("cudart64_12.dll", "cublas64_13.dll")])
def test_the_cuda_version_is_left_out_where_the_libraries_do_not_say_one(tmp_path, monkeypatch, libraries):
    _app(tmp_path, monkeypatch, libraries=libraries)
    facts = _facts(tmp_path)
    assert facts.backend and facts.cuda == ""
    assert devices.engine_rows(facts)[4] == ("GPU support", "Present", "")


def test_a_missing_program_is_missing_and_has_no_gpu_support_row(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch, program=False, stamp=None, backend=False)
    facts = _facts(tmp_path, share=None)
    assert facts.program == "" and not facts.backend
    assert [what for what, _v, _n in devices.engine_rows(facts)] == ["Program", "Release", "Graphics card",
                                                                     "Graphics driver", "This session"]
    assert devices.engine_rows(facts)[0] == ("Program", "Missing", "")


def test_without_an_nvidia_gpu_no_driver_is_read_and_the_session_says_why(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch)

    def never():
        raise AssertionError("the driver is read without an NVIDIA GPU")

    monkeypatch.setattr(devices, "nvml_driver_version", never)
    facts = devices.engine_facts(_settings(tmp_path), Ps(0.0), gpu="", gpu_mib=0)
    assert (facts.state, facts.why, facts.driver) == ("processor", devices.WHY_NO_GPU, "")
    rows = devices.engine_rows(facts)
    assert [what for what, _v, _n in rows] == ["Program", "Release", "Graphics card", "GPU support", "This session"]
    assert rows[2] == ("Graphics card", "No NVIDIA GPU found", "")
    assert rows[-1] == ("This session", "On the processor", "No NVIDIA GPU found")


def test_a_driver_whose_version_is_not_known_is_unknown(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch)
    monkeypatch.setattr(devices, "nvml_driver_version", lambda: "")  # (conftest's: as NVML that does not say)
    facts = devices.engine_facts(_settings(tmp_path), Ps(1.0), gpu=GPU, gpu_mib=6144)
    assert devices.engine_rows(facts)[3] == ("Graphics driver", "unknown", "")
    monkeypatch.setattr(devices, "nvml_driver_version", lambda: "621.47")
    assert devices.engine_facts(_settings(tmp_path), Ps(1.0), gpu=GPU, gpu_mib=6144).driver == "621.47"


def test_the_processor_by_the_setting_and_for_the_gpu_s_memory(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch)
    facts = _facts(tmp_path, share=0.0, translator_device="cpu")
    assert devices.engine_rows(facts)[-1] == ("This session", "On the processor", 'As chosen in "Translate on"')
    place.settle(place.Plan(gpu=("readers",), cpu=("translator",), short=300, why=place.PROCESSOR))
    facts = _facts(tmp_path, share=0.0)
    assert facts.why == devices.WHY_SHORT
    assert devices.engine_rows(facts)[-1] == ("This session", "On the processor",
                                              "The GPU's memory is too small for all of TASlation's parts")


def test_a_gpu_that_could_not_be_used_gives_the_reason_and_for_the_driver_the_advice(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch)
    llama_server.mark_gpu_unusable(PTX)
    facts = _facts(tmp_path, share=0.0, driver="610.88")
    assert (facts.state, facts.why, facts.reason, facts.driver_fault) == ("processor", devices.WHY_GPU_UNUSABLE, PTX,
                                                                          True)
    assert devices.engine_rows(facts)[-1] == ("This session", "On the processor",
                                              f"The graphics card could not be used: {PTX}\n{ADVICE}")
    assert ADVICE == devices.DRIVER_ADVICE
    llama_server.forget_gpu_unusable()
    llama_server.mark_gpu_unusable("CUDA error: out of memory")  # (not the driver's matter: no advice)
    facts = _facts(tmp_path, share=0.0)
    assert not facts.driver_fault and devices.engine_rows(facts)[-1] == (
        "This session", "On the processor", "The graphics card could not be used: CUDA error: out of memory")


def test_the_group_in_japanese(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch, stamp=(OLDER, "cuda"))
    llama_server.mark_gpu_unusable(PTX)
    set_language("ja")
    try:
        rows = devices.engine_rows(_facts(tmp_path, share=0.0, driver="610.88"))
    finally:
        set_language("en")
    assert CATALOGS["ja"][devices.ENGINE_GROUP] == "翻訳プログラム"
    assert rows == [
        ("プログラム", "インストール済み", ""),
        ("リリース", "インストール済み: b1 (CUDA)、想定: b2", "この版の TASlation が想定しているリリースではありません。"),
        ("グラフィックボード", f"{GPU}、6 GB", ""),
        ("グラフィックドライバー", "610.88", ""),
        ("GPU 対応", "あり（CUDA 13）", ""),
        ("この起動中", "CPU で動作", f"グラフィックボードを使えませんでした: {PTX}\nNVIDIA アプリ、または NVIDIA のドライバー"
                                    "ダウンロードページから NVIDIA のグラフィックドライバーを更新し、TASlation を起動し直してください。")]


def test_the_system_page_shows_the_group_under_the_list(hidden_root, tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch)
    settings = _settings(tmp_path)
    page = SystemPage(hidden_root, settings, 400, look=_rows, engine_look=lambda: _facts(tmp_path))
    page.refresh(wait=True)
    assert page.engine_rows == devices.engine_rows(page.facts) and len(page.engine_rows) == 6
    heading = page.engine_box.grid_slaves(row=0, column=0)[0]
    assert str(heading.cget("text")) == "Translation program" and str(heading.cget("font")) == page.bold.name
    shown = []
    for n in range(1, 7):
        what = page.engine_box.grid_slaves(row=n, column=0)[0]
        value, *note = page.engine_box.grid_slaves(row=n, column=1)[0].winfo_children()
        shown.append((str(what.cget("text")), str(value.cget("text")), [str(x.cget("text")) for x in note]))
    assert shown[0] == ("Program", "Installed", []) and shown[-1] == ("This session", "On the GPU", [])
    page.update_idletasks()
    assert page.engine_box.winfo_reqwidth() <= 400  # (laid out in the page's width, as the list)
    page.engine_look = lambda: None  # (could not be found: no group, the list stays)
    page.refresh(wait=True)
    assert page.engine_rows == [] and not page.engine_box.grid_slaves() and len(page.shown_rows) == 4


def test_the_group_says_once_that_the_gpu_could_not_be_used_and_the_list_does_not_repeat_it(hidden_root, tmp_path,
                                                                                         monkeypatch, models):
    _app(tmp_path, monkeypatch)
    llama_server.mark_gpu_unusable(PTX)
    settings = _settings(tmp_path)
    page = SystemPage(hidden_root, settings, 400, look=lambda: stage_devices(settings, Ps(0.0), cuda=False),
                      engine_look=lambda: _facts(tmp_path, share=0.0, driver="610.88"))
    page.refresh(wait=True)
    assert page.shown_rows[2] == ("Translating", "Processor", "Qwen3.5 4B", "")  # (no note of its own: the group says it)
    assert page.note_var.get().replace("\n", " ") == ("Only an NVIDIA GPU with CUDA counts here; nothing is loaded to "
                                                      "find out.")
    what, value, note = page.engine_rows[-1]
    assert (what, value) == ("This session", "On the processor") and note.endswith(ADVICE) and PTX in note
    cell = page.engine_box.grid_slaves(row=len(page.engine_rows), column=1)[0]
    _value, note_label = cell.winfo_children()
    assert str(note_label.cget("foreground")) == str(theme.colour("note"))
    assert str(note_label.cget("text")).replace("\n", " ").endswith(ADVICE.replace("\n", " "))

    def broken():
        raise OSError("no")

    page.engine_look = broken  # (the facts could not be read: said in the log, no group)
    page.refresh(wait=True)
    assert page.engine_rows == [] and page.shown_rows[2][3] == devices.gpu_unusable_note()  # (the row says it again)


# ------------------------------------------------------------------ ... and its Vulkan build
VULKAN_NOTE = "The translation program uses the GPU through Vulkan, which is not limited to NVIDIA."


def _vulkan_app(tmp_path, monkeypatch, **kw):
    """The test's app folder with the Vulkan build: ``ggml-vulkan.dll`` beside the program, no CUDA backend."""
    app = _app(tmp_path, monkeypatch, stamp=(PIN, "vulkan"), backend=False, **kw)
    (app / "engine" / llama_server.VULKAN_DLL).write_bytes(b"MZ")
    return app


def test_the_vulkan_build_s_group_without_an_nvidia_card(tmp_path, monkeypatch):
    _vulkan_app(tmp_path, monkeypatch)
    facts = _facts(tmp_path, gpu="", mib=0, driver="")
    assert (facts.kind, facts.backend, facts.cuda, facts.state) == ("vulkan", True, "", "gpu")
    assert devices.engine_rows(facts) == [
        ("Program", "Installed", ""),
        ("Release", "installed b2 (Vulkan), expected b2", ""),
        ("Graphics card", "No NVIDIA GPU found", ""),  # (no name read of another maker's card: nothing is run for it)
        ("GPU support", "Present (Vulkan)", ""),
        ("This session", "On the GPU", "")]
    facts = _facts(tmp_path, share=0.0, gpu="", mib=0, driver="")  # (on the processor: not for want of NVIDIA)
    assert (facts.state, facts.why) == ("processor", "")
    assert devices.engine_rows(facts)[-1] == ("This session", "On the processor", "")
    with_nvidia = _facts(tmp_path, driver="621.47")  # (the Vulkan build on an NVIDIA card: its card and driver said)
    assert [what for what, _v, _n in devices.engine_rows(with_nvidia)][2:5] == ["Graphics card", "Graphics driver",
                                                                              "GPU support"]


def test_the_vulkan_build_s_driver_matter_gives_the_advice_for_any_maker(tmp_path, monkeypatch):
    _vulkan_app(tmp_path, monkeypatch)
    reason = "vk::createInstance: ErrorIncompatibleDriver"
    llama_server.mark_gpu_unusable(reason)
    facts = _facts(tmp_path, share=0.0, gpu="", mib=0, driver="")
    assert facts.driver_fault and devices.engine_rows(facts)[-1] == (
        "This session", "On the processor", f"The graphics card could not be used: {reason}\nUpdate the graphics "
        "driver of your graphics card from the card's maker, then start TASlation again.")


def test_the_vulkan_build_s_group_in_japanese(tmp_path, monkeypatch):
    _vulkan_app(tmp_path, monkeypatch)
    set_language("ja")
    try:
        rows = devices.engine_rows(_facts(tmp_path, gpu="", mib=0, driver=""))
    finally:
        set_language("en")
    assert rows == [("プログラム", "インストール済み", ""), ("リリース", "インストール済み: b2 (Vulkan)、想定: b2", ""),
                    ("グラフィックボード", "NVIDIA の GPU が見つかりません", ""), ("GPU 対応", "あり（Vulkan）", ""),
                    ("この起動中", "GPU で動作", "")]
    assert CATALOGS["ja"][VULKAN_NOTE] == "翻訳プログラムは Vulkan で GPU を使います。Vulkan は NVIDIA に限りません。"


def test_the_note_under_the_list_says_the_vulkan_build_is_not_limited_to_nvidia(hidden_root, tmp_path, monkeypatch):
    _vulkan_app(tmp_path, monkeypatch)
    page = SystemPage(hidden_root, _settings(tmp_path), 400, look=_rows,
                      engine_look=lambda: _facts(tmp_path, gpu="", mib=0, driver=""))
    page.refresh(wait=True)
    assert page.note_var.get().replace("\n", " ") == ("Only an NVIDIA GPU with CUDA counts here; nothing is loaded to "
                                                      f"find out. {VULKAN_NOTE}")
    assert VULKAN_NOTE == devices.VULKAN_NOTE
    page.engine_look = lambda: _facts(tmp_path / "cuda", driver="621.47")  # (another program's facts: no such line)
    _app(tmp_path / "cuda", monkeypatch)
    page.refresh(wait=True)
    assert "Vulkan" not in page.note_var.get() and page.facts.kind == "cuda"


# ------------------------------------------------------------------ Translate on (``translator_device``)
def _choice(page):
    """Translate on as the page shows it: its name, the choice shown, the choices offered, and its line."""
    box = page.device_box
    name = box.master.grid_slaves(row=0, column=0)[0]
    line = box.master.grid_slaves(row=1, column=1)[0]
    return (str(name.cget("text")), page.device_var.get(), list(page.tk.splitlist(box.cget("values"))),
            str(line.cget("text")))


def test_translate_on_is_under_the_group_with_automatic_and_the_processor_and_its_line(hidden_root, tmp_path):
    page = SystemPage(hidden_root, _settings(tmp_path), 400, look=_rows)
    name, shown, offered, line = _choice(page)
    # (the name in lines of its column's width: one line in Windows' font, two in a wider one)
    assert (name.replace("\n", " "), shown, offered) == ("Translate on", "Automatic", ["Automatic", "The processor"])
    assert line.replace("\n", " ") == system_page.DEVICE_TEXT == (
        "Automatic: on the GPU where TASlation can use it, else on the processor. The processor: for a graphics card "
        "that translates more slowly than the processor. From the next start of TASlation.")
    label = page.device_box.master.grid_slaves(row=1, column=1)[0]
    assert str(label.cget("foreground")) == str(theme.colour("note"))
    assert str(page.device_box.cget("state")) == "readonly" and page.translator_device_value() == ""
    packed = page.pack_slaves()
    assert packed.index(page.device_box.master) == packed.index(page.engine_box) + 1  # (right under the group's rows)
    page.device_var.set("The processor")
    assert page.translator_device_value() == "cpu"
    page.device_var.set("Automatic")
    assert page.translator_device_value() == ""
    on_cpu = SystemPage(hidden_root, _settings(tmp_path, translator_device="cpu"), 400, look=_rows)
    assert on_cpu.device_var.get() == "The processor" and on_cpu.translator_device_value() == "cpu"
    saved = SystemPage(hidden_root, _settings(tmp_path), 400, look=_rows, device="cpu")  # (saved this session)
    assert saved.device_var.get() == "The processor" and saved.translator_device_value() == "cpu"


def test_the_settings_file_s_gpu_is_shown_as_it_is_never_offered_and_kept_while_left_alone(hidden_root, tmp_path):
    page = SystemPage(hidden_root, _settings(tmp_path, translator_device="gpu"), 400, look=_rows)
    _name, shown, offered, _line = _choice(page)
    assert shown == system_page.DEVICE_GPU == "The GPU (as the settings file says)"
    assert offered == ["Automatic", "The processor"] and page.translator_device_value() == "gpu"
    page.device_var.set("The processor")
    assert page.translator_device_value() == "cpu"
    page.device_var.set("Automatic")
    assert page.translator_device_value() == ""


def test_the_choice_stays_as_the_group_is_drawn_anew(hidden_root, tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch)
    page = SystemPage(hidden_root, _settings(tmp_path), 400, look=_rows, engine_look=lambda: _facts(tmp_path))
    page.device_var.set("The processor")
    page.refresh(wait=True)
    page.refresh(wait=True)
    assert len(page.engine_rows) == 6 and page.device_box.winfo_exists() and page.translator_device_value() == "cpu"


def test_the_session_s_reason_names_translate_on_in_every_language(tmp_path, monkeypatch):
    """Where the processor is this session's by the setting, the group's reason names the page's choice, not the file's
    key: in every language with the choice's own name, as Save's sentences do; its line names the two choices."""
    _app(tmp_path, monkeypatch)
    facts = _facts(tmp_path, share=0.0, translator_device="cpu")
    assert facts.why == devices.WHY_BY_SETTING
    assert devices.engine_rows(facts)[-1] == ("This session", "On the processor", 'As chosen in "Translate on"')
    said = (devices.SET_TEXT, dlg.NEXT_START_TEXT, dlg.SAVED_NEXT_START)
    for code in FEATURE_LANGUAGES:
        catalog = CATALOGS[code]
        name = catalog[system_page.DEVICE_LABEL]
        assert all(name in catalog[text] and "translator_device" not in catalog[text] for text in said), code
        assert all(catalog[label] in catalog[system_page.DEVICE_TEXT] for _v, label in system_page.DEVICE_CHOICES), code
    set_language("ja")
    try:
        row = devices.engine_rows(facts)[-1]
    finally:
        set_language("en")
    assert row == ("この起動中", "CPU で動作", "「翻訳の実行場所」の選択どおり")


def test_translate_on_in_japanese(hidden_root, tmp_path):
    set_language("ja")
    try:
        page = SystemPage(hidden_root, _settings(tmp_path, translator_device="cpu"), 400, look=_rows)
        name, shown, offered, line = _choice(page)
        value = page.translator_device_value()
        gpu = SystemPage(hidden_root, _settings(tmp_path, translator_device="gpu"), 400, look=_rows).device_var.get()
    finally:
        set_language("en")
    assert ("".join(name.split()), shown, offered, value, gpu) == ("翻訳の実行場所", "CPU", ["自動", "CPU"], "cpu",
                                                                   "GPU（設定ファイルの指定）")
    assert "".join(line.split()) == "".join((
        "自動: TASlation が GPU を使える場合は GPU、使えない場合は CPU で翻訳します。CPU: CPU より翻訳が遅いグラフィック"
        "ボード向けです。TASlation の次の起動から適用されます。").split())
