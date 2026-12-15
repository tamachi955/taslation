"""The experimental GPUs (`taslation.torchdev`): the Intel GPU of torch's XPU build, which the installer offers on a
computer with an Intel Arc GPU and no NVIDIA one, and the AMD GPU of AMD's ROCm build, offered on one with an AMD GPU of
the installer's list. Which accelerator is asked (CUDA first, the Intel GPU only where torch's XPU build finds one that
says its memory and computes a sum; with AMD's build, torch's CUDA only where the AMD GPU says its name and memory and
computes the sum; none otherwise), the settings that turn them off, the page's models placed on "xpu" or "cuda", the
start's judgement on their memory (what does not fit goes to the processor unasked, the translation model never moved),
any failure there taking that part to the processor for the session, what CUDA alone gets (graphs, the keep-warm, the
GPU's page budget), and where the stages say they run. No test here uses a GPU: torch's XPU side and AMD's build are
stood in for (the suite's torch is neither), and every CUDA answer is checked to be as it always was."""

from __future__ import annotations

import logging
import queue
import threading
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from taslation import devices, errorlog, torchdev
from taslation.config import ConfigError, Settings
from taslation.detect import layout
from taslation.detect.layout import TEXT, LayoutModel
from taslation.messages import Cancelled
from taslation.ocr import place, readers
from taslation.ocr.place import (CPT, LAMA, LAYOUT, READERS, READERS_GRAPHS_MIB, TRANSLATOR, DeviceModels, GpuFacts,
                                 Need, Placement)
from taslation.render import artwork
from taslation.render.artwork import ArtEraser
from taslation.ui import jobs

ARC = "Intel(R) Arc(TM) A770 Graphics"
RADEON = "AMD Radeon RX 9070 XT"
GIB = 1024 ** 3
TRUE_XPU_BUILD = torchdev.__dict__["xpu_build"]  # (taken before the suite's fixture stands it down)
TRUE_ROCM_BUILD = torchdev.__dict__["rocm_build"]


def _intel(monkeypatch, *, name: str = ARC, total: int = 16 * GIB, available: bool = True, cuda: bool = False,
           props: Exception | None = None, probe: Exception | None = None) -> SimpleNamespace:
    """torch's XPU build stood in for: installed (`torchdev.xpu_build`), torch.xpu finding a GPU (*available*) that
    says *name* and *total* bytes (or raises *props*), the start's sum computed (or raising *probe*), torch's CUDA as
    *cuda* says; `artwork.has_cuda` asked afresh. What was asked of it is counted."""
    asked = SimpleNamespace(available=0, props=0, probe=0, emptied=0)

    def is_available():
        asked.available += 1
        return available

    def get_device_properties(device=None):
        asked.props += 1
        if props is not None:
            raise props
        return SimpleNamespace(name=name, total_memory=total)

    def summed(torch_module):
        asked.probe += 1
        if probe is not None:
            raise probe

    monkeypatch.setattr(torchdev, "xpu_build", lambda: True)
    monkeypatch.setattr(torch.xpu, "is_available", is_available)
    monkeypatch.setattr(torch.xpu, "get_device_properties", get_device_properties)
    monkeypatch.setattr(torch.xpu, "empty_cache", lambda: setattr(asked, "emptied", asked.emptied + 1))
    monkeypatch.setattr(torch.cuda, "is_available", lambda: cuda)
    monkeypatch.setattr(torchdev, "_probe", summed)
    monkeypatch.setattr(artwork, "_cuda", None)
    return asked


def _amd(monkeypatch, *, name: str = RADEON, total: int = 16 * GIB, available: bool = True,
         props: Exception | None = None, probe: Exception | None = None) -> SimpleNamespace:
    """AMD's ROCm build stood in for: installed (`torchdev.rocm_build`), torch.cuda finding a GPU (*available*) that
    says *name* and *total* bytes (or raises *props*), the start's sum computed (or raising *probe*), ROCm's version
    said as torch.version.hip; `artwork.has_cuda` asked afresh. What was asked of it is counted, and torch.cuda's
    empty_cache too."""
    asked = SimpleNamespace(available=0, props=0, probe=0, probed_on=[], emptied=0)

    def is_available():
        asked.available += 1
        return available

    def get_device_properties(device=None):
        asked.props += 1
        if props is not None:
            raise props
        return SimpleNamespace(name=name, total_memory=total, gcnArchName="gfx1201")

    def summed(torch_module, device="xpu"):
        asked.probe += 1
        asked.probed_on.append(device)
        if probe is not None:
            raise probe

    monkeypatch.setattr(torchdev, "rocm_build", lambda: True)
    monkeypatch.setattr(torch.cuda, "is_available", is_available)
    monkeypatch.setattr(torch.cuda, "get_device_properties", get_device_properties)
    monkeypatch.setattr(torch.cuda, "empty_cache", lambda: setattr(asked, "emptied", asked.emptied + 1))
    monkeypatch.setattr(torch.version, "hip", "7.13.0", raising=False)
    monkeypatch.setattr(torchdev, "_probe", summed)
    monkeypatch.setattr(artwork, "_cuda", None)
    return asked


def _settings(tmp_path, **kw):
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", **kw)


# ------------------------------------------------------------------ which accelerator
def test_without_the_xpu_build_torch_is_not_asked_of_an_intel_gpu(monkeypatch):
    """Every computer but one with the XPU build (the suite's fixture: the installed torch is another build): no
    answer from torch.xpu is asked for, the GPU's device is "cuda" as it always was, nothing is said."""
    monkeypatch.setattr(torch.xpu, "is_available", lambda: pytest.fail("torch.xpu was asked"))
    assert torchdev.xpu() is False and torchdev.gpu_device() == "cuda"
    assert not torchdev.in_use() and torchdev.name() == "" and torchdev.total_mib() == 0


def test_the_xpu_build_s_version_is_read_from_its_package(monkeypatch):
    import importlib.metadata

    for version, build in (("2.15.0+xpu", True), ("2.14.1+cu126", False), ("2.15.0+cpu", False), ("2.15.0", False)):
        monkeypatch.setattr(importlib.metadata, "version", lambda name, v=version: v)
        assert TRUE_XPU_BUILD() is build, version

    def missing(name):
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", missing)
    assert TRUE_XPU_BUILD() is False


def test_an_intel_gpu_torch_finds_is_used_and_asked_once(monkeypatch, caplog):
    asked = _intel(monkeypatch, total=16 * GIB + 5)
    with caplog.at_level(logging.INFO, logger="taslation.torchdev"):
        assert torchdev.xpu() is True and torchdev.xpu() is True
    assert (asked.available, asked.props, asked.probe) == (1, 1, 1)  # (kept for the session)
    assert torchdev.in_use() and torchdev.gpu_device() == "xpu" and torchdev.name() == ARC
    assert torchdev.total_mib() == 16384
    assert any("the Intel GPU (experimental): " + ARC + ", 16384 MiB in all" in m for m in caplog.messages)


def test_cuda_comes_first(monkeypatch):
    """torch with CUDA (an NVIDIA GPU) is never taken for the Intel GPU's: "cuda" as ever, nothing of the Intel GPU
    asked beyond whether there is one."""
    asked = _intel(monkeypatch, cuda=True)
    assert torchdev.xpu() is False and torchdev.gpu_device() == "cuda"
    assert asked.props == 0 and asked.probe == 0
    monkeypatch.setattr(devices, "cuda_available", lambda: True)
    assert artwork.has_cuda() is True and not torchdev.in_use()


@pytest.mark.parametrize("trouble, said", [
    ({"available": False}, "torch's XPU build finds none"),
    ({"total": 0}, "does not say its memory"),
    ({"props": RuntimeError("no Level Zero driver")}, "could not be used (RuntimeError: no Level Zero driver)"),
    ({"probe": RuntimeError("UR_RESULT_ERROR_DEVICE_LOST")}, "could not be used (RuntimeError: UR_RESULT_ERROR"),
    ({"probe": AssertionError("Torch not compiled with XPU enabled")}, "could not be used (AssertionError"),
], ids=["none found", "memory not said", "properties fail", "the sum fails", "an assertion"])
def test_an_intel_gpu_that_cannot_be_used_leaves_everything_on_the_processor(monkeypatch, caplog, trouble, said):
    _intel(monkeypatch, **trouble)
    with caplog.at_level(logging.INFO, logger="taslation.torchdev"):
        assert torchdev.xpu() is False
    assert any(said in m for m in caplog.messages), caplog.messages
    assert torchdev.gpu_device() == "cuda" and not torchdev.in_use() and torchdev.total_mib() == 0
    monkeypatch.setattr(devices, "cuda_available", lambda: False)
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 0)  # (no NVIDIA GPU either)
    assert artwork.has_cuda() is False and place.card_total() is None  # (exactly a computer without a GPU)


def test_intel_gpu_off_keeps_the_processor_without_a_reinstall(monkeypatch, tmp_path):
    asked = _intel(monkeypatch)
    torchdev.use(_settings(tmp_path, intel_gpu="off"))
    assert torchdev.xpu() is False and asked.available == 0
    torchdev.forget()
    torchdev.use(_settings(tmp_path))  # (the default: "auto")
    assert torchdev.xpu() is True
    with pytest.raises(ConfigError):
        _settings(tmp_path, intel_gpu="on").validate()
    _settings(tmp_path, intel_gpu="off").validate()
    root = Path(__file__).resolve().parent.parent
    assert Settings.from_toml(root / "taslation.toml.example").intel_gpu == "auto"
    for manual in ("docs/MANUAL.md", "docs/MANUAL.ja.md"):  # (the settings file's listing in the manual)
        assert 'intel_gpu = "auto"' in (root / manual).read_text(encoding="utf-8")


# ------------------------------------------------------------------ the start's judgement
def test_the_intel_gpu_s_memory_is_the_capacity_and_nvml_is_not_asked(monkeypatch):
    _intel(monkeypatch, total=8 * GIB)
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: pytest.fail("NVML was asked"))
    assert place.card_total() == 8192


def test_the_judgement_on_the_intel_gpu_counts_the_translator_but_never_moves_it(monkeypatch, tmp_path):
    """The translation model (the Vulkan build's, on the same card) is counted, fixed where the translation program
    puts it; the readers have no CUDA graphs to count; what does not fit goes to the processor in the usual order."""
    _intel(monkeypatch, total=4 * GIB)
    monkeypatch.setattr(place, "_translator_need", lambda settings, cache=None: 1970)
    monkeypatch.setattr(place, "page_models_on_gpu", lambda settings: (True, True))
    monkeypatch.setattr(place, "tall_screen", lambda: False)
    monkeypatch.setattr(readers, "missing_readers", lambda models_dir: [])
    s = _settings(tmp_path)
    assert artwork.has_cuda() is True  # (no CUDA, the Intel GPU in use)
    needs = place.needs(s)
    assert needs[0] == Need(TRANSLATOR, 1970, fixed=True)
    assert [n.part for n in needs] == [TRANSLATOR, READERS, CPT, LAMA, LAYOUT] and sum(n.extra for n in needs) == 0
    assert place.readers_graphs() == 0
    plan = place.judge(GpuFacts(place.card_total()), needs, "processor")
    assert TRANSLATOR in plan.gpu and TRANSLATOR not in plan.cpu and plan.cpu and not plan.asks
    assert plan.cpu == (CPT, READERS, LAMA)[:len(plan.cpu)]  # (least loss first, as on an NVIDIA GPU)


def test_on_cuda_the_judgement_s_needs_are_as_they_always_were(monkeypatch, tmp_path):
    monkeypatch.setattr(place, "_translator_need", lambda settings, cache=None: 1970)
    monkeypatch.setattr(readers, "missing_readers", lambda models_dir: [])
    needs = place.needs(_settings(tmp_path), cuda=True)
    assert needs[0] == Need(TRANSLATOR, 1970, fixed=False)
    assert needs[1].part == READERS and needs[1].extra == place.readers_graphs() == READERS_GRAPHS_MIB


class Window:
    """The parts of the App the start's judgement uses; the box on the GPU's memory is only counted, and Quit."""

    _judge_gpu = jobs.JobsMixin._judge_gpu
    _post = jobs.JobsMixin._post

    def __init__(self, settings):
        self.settings = settings
        self._events: queue.Queue = queue.Queue()
        self.asked: list[tuple[int, tuple[str, ...]]] = []

    def _ask_gpu_short(self, short, parts):
        self.asked.append((short, parts))
        return "quit", False


def test_the_start_on_the_intel_gpu_never_shows_the_box(monkeypatch, tmp_path):
    """Short on the Intel GPU: what does not fit goes to the processor unasked, as with gpu_short "processor"; the
    same card judged on CUDA's way would have asked (and Quit there ends the start)."""
    needs = [Need(TRANSLATOR, 1970, fixed=True), Need(READERS, 420), Need(LAMA, 970), Need(LAYOUT, 360)]
    monkeypatch.setattr(place, "gather", lambda settings=None: GpuFacts(3072))
    monkeypatch.setattr(place, "needs", lambda settings, cuda=None: needs)
    _intel(monkeypatch, total=3 * GIB)
    assert torchdev.xpu()
    w = Window(_settings(tmp_path))
    assert w._judge_gpu() is True and w.asked == []
    plan = place.session()
    assert plan.why == place.PROCESSOR and TRANSLATOR in plan.gpu and plan.cpu
    place.reset()
    torchdev.forget()  # (no Intel GPU: CUDA's way, the same card)
    monkeypatch.setattr(place, "needs", lambda settings, cuda=None: [Need(TRANSLATOR, 1970)] + needs[1:])
    w = Window(_settings(tmp_path))
    assert w._judge_gpu() is False and len(w.asked) == 1


# ------------------------------------------------------------------ the page's models on "xpu"
class Copies(DeviceModels):
    """A reader whose networks are names, a copy "net@<device>" that raises *copy_error* while set, a read on the
    GPU that raises *read_error* while set."""

    def __init__(self):
        super().__init__()
        self.name = "fake"
        self._cpu_models = ("net@cpu",)
        self.copy_error: BaseException | None = None
        self.read_error: BaseException | None = None
        self.told: list[tuple[str, str]] = []
        self.on_gpu_failure = lambda reader, why: self.told.append((reader, why))

    def _copy_to(self, device):
        if self.copy_error is not None:
            raise self.copy_error
        return (f"net@{device}",)

    def read(self):
        def on(device, models):
            if device != "cpu" and self.read_error is not None:
                raise self.read_error
            return models[0]

        return self.run(on)


@pytest.fixture
def given_back(monkeypatch):
    calls = []
    monkeypatch.setattr(place, "give_back", lambda: calls.append(1))
    return calls


def test_a_reader_whose_copy_fails_on_the_intel_gpu_in_any_way_reads_on_the_cpu(given_back, caplog):
    m = Copies()
    m.copy_error = AssertionError("Torch not compiled with XPU enabled")  # (not a RuntimeError)
    with caplog.at_level(logging.WARNING, logger="taslation.torchdev"):
        assert m.to("xpu") is False
    assert m.device == "cpu" and m.gpu_failed == "AssertionError" and m.told == [("fake", "AssertionError")]
    assert m.read() == "net@cpu"
    assert any("OCR reader fake failed on the Intel GPU (experimental) (AssertionError: Torch not compiled" in line
               for line in caplog.messages)


def test_on_cuda_a_reader_s_nets_catch_what_they_always_caught(given_back):
    m = Copies()
    m.copy_error = AssertionError("not a CUDA error")
    with pytest.raises(AssertionError):
        m.to("cuda")
    m.copy_error = None
    assert m.to("cuda") and m.read() == "net@cuda"
    m.read_error = ValueError("not a CUDA error")
    with pytest.raises(ValueError):
        m.read()
    m.read_error = RuntimeError("CUDA error: an illegal memory access was encountered")
    assert m.read() == "net@cpu" and m.gpu_failed == "RuntimeError"


def test_a_read_that_fails_on_the_intel_gpu_reads_that_crop_on_the_cpu_and_stays_there(given_back):
    m = Copies()
    assert m.to("xpu") and m.device == "xpu" and m.read() == "net@xpu"
    m.read_error = Cancelled()  # (a page's cancel goes on up: no failure of the GPU)
    with pytest.raises(Cancelled):
        m.read()
    assert m.device == "xpu" and not m.gpu_failed
    m.read_error = NotImplementedError("The operator 'aten::_fft_r2c' is not currently implemented for the XPU device")
    assert m.read() == "net@cpu" and m.device == "cpu" and m.gpu_failed == "NotImplementedError"
    m.read_error = None
    assert m.read() == "net@cpu" and not m.to("xpu")  # (the rest of the session)


class Engine(Copies):
    def __init__(self, model_dir, threads=0):
        super().__init__()
        self.name = Path(model_dir).name


def test_the_readers_go_to_xpu_where_they_would_go_to_cuda(monkeypatch, tmp_path, given_back):
    from taslation.ocr import cpt, nar

    monkeypatch.setattr(readers, "CharspotEngine", Engine)
    monkeypatch.setattr(readers, "missing_readers", lambda models_dir: [])
    monkeypatch.setattr(nar, "NarEngine", Engine)
    monkeypatch.setattr(cpt, "CptEngine", Engine)
    monkeypatch.setattr(place, "readers_placement", lambda settings, cuda=None: Placement("gpu", place.ROOM, 900))
    monkeypatch.setattr(place, "cpt_placement", lambda settings, cuda=None: Placement("gpu", place.ROOM, 900))
    on_cuda = readers.Readers(tmp_path, 0, settings=_settings(tmp_path))
    assert (on_cuda.charspot.device, on_cuda._nar.device, on_cuda._cpt.device) == ("cuda", "cuda", "cuda")
    torchdev.forget()  # (a session on the Intel GPU)
    _intel(monkeypatch)
    on_intel = readers.Readers(tmp_path, 0, settings=_settings(tmp_path))
    assert (on_intel.charspot.device, on_intel._nar.device, on_intel._cpt.device) == ("xpu", "xpu", "xpu")


def test_the_layout_model_loads_on_xpu_and_any_failure_there_takes_it_to_the_cpu(monkeypatch, tmp_path, caplog):
    asked = _intel(monkeypatch)
    model = LayoutModel(tmp_path)
    assert model._planned() == "xpu" and model.uses_gpu()
    loads = []

    def load(device=""):
        loads.append(device)
        model._device = device
        model._net = object()

    def forward(rgb):
        if model._device == "xpu":
            raise NotImplementedError("The operator 'aten::grid_sampler_2d' is not implemented for the XPU device")
        return [(1.0, 2.0, 30.0, 40.0, 0.9, TEXT)]

    monkeypatch.setattr(model, "_load", load)
    monkeypatch.setattr(model, "_forward", forward)
    page = np.zeros((200, 200, 3), np.uint8)
    with caplog.at_level(logging.WARNING, logger="taslation.torchdev"):
        assert model.boxes(page, [(0, 0, 200, 200)]) == [(1.0, 2.0, 30.0, 40.0, 0.9, TEXT)]  # the page all the same
    assert loads == ["xpu", "cpu"] and model._device == "cpu" and not model.failed and asked.emptied == 1
    assert place.failure(LAYOUT) == "NotImplementedError" and not place.on_gpu(LAYOUT)
    assert any("the layout failed on the Intel GPU" in m for m in caplog.messages)
    model.release()
    assert model._planned() == "cpu" and not model.uses_gpu()  # (the rest of the session)


def test_on_cuda_the_layout_model_s_other_errors_still_leave_classical_detection(monkeypatch, tmp_path):
    """CUDA's net is as it was: only the memory running out moves the layout model to the CPU there."""
    model = LayoutModel(tmp_path)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "empty_cache", lambda: None)
    assert model._planned() == "cuda"
    monkeypatch.setattr(model, "_load",
                        lambda device="": (setattr(model, "_device", device), setattr(model, "_net", 1)))
    monkeypatch.setattr(model, "_forward", lambda rgb: (_ for _ in ()).throw(NotImplementedError("x")))
    assert model.boxes(np.zeros((200, 200, 3), np.uint8), [(0, 0, 200, 200)]) is None and model.failed


class Lama:
    def __init__(self, device, fails):
        self.device, self.fails = device, fails

    def run(self, image, mask):
        if self.fails:
            raise RuntimeError("UR_RESULT_ERROR_OUT_OF_DEVICE_MEMORY")
        out = image.copy()
        out[mask] = 128
        return out


def test_lama_on_xpu_falls_back_to_the_cpu_and_the_page_is_lettered(monkeypatch, tmp_path):
    asked = _intel(monkeypatch)
    assert ArtEraser._device() == "xpu"
    fallback = []
    eraser = ArtEraser(tmp_path, "lama", lambda *a: (fallback.append(1), (0, 0, 0))[1])
    monkeypatch.setattr(artwork, "give_back_idle", lambda: False)
    loads = []

    def load(device):
        loads.append(device)
        eraser._model = Lama(device, fails=device == "xpu")

    monkeypatch.setattr(eraser, "_load", load)
    page = np.full((300, 300, 3), 200, np.uint8)
    hole = np.zeros((300, 300), bool)
    hole[100:150, 100:150] = True
    filled = eraser._fill(page, hole)
    assert filled is not None and loads == ["xpu", "cpu"] and not eraser.failed and asked.emptied == 1
    assert place.failure(LAMA) == "RuntimeError" and ArtEraser._device() == "cpu"


def test_the_idle_cache_on_the_intel_gpu_is_given_back_by_its_own_allocator(monkeypatch):
    _intel(monkeypatch)
    assert torchdev.xpu()
    monkeypatch.setattr(torch.cuda, "is_initialized", lambda: False)
    monkeypatch.setattr(torch.xpu, "memory_reserved", lambda device=None: 900 * 2 ** 20)
    monkeypatch.setattr(torch.xpu, "memory_allocated", lambda device=None: 100 * 2 ** 20)
    assert artwork.give_back_idle(128) is True
    monkeypatch.setattr(torch.xpu, "memory_reserved", lambda device=None: 200 * 2 ** 20)
    assert artwork.give_back_idle(128) is False
    torchdev.forget()  # (no Intel GPU: nothing of torch.xpu is asked)
    monkeypatch.setattr(torch.xpu, "memory_reserved", lambda device=None: pytest.fail("torch.xpu was asked"))
    assert artwork.give_back_idle(128) is False


# ------------------------------------------------------------------ where the stages say they run
def test_the_stages_on_the_intel_gpu_say_it_and_experimental(monkeypatch, tmp_path):
    _intel(monkeypatch)
    monkeypatch.setattr(layout, "available", lambda models_dir: True)
    monkeypatch.setattr(artwork, "available", lambda models_dir, setting="auto", cuda=None: bool(cuda))
    monkeypatch.setattr(devices, "gpu_name", lambda: "")  # (no NVIDIA GPU)
    monkeypatch.setattr(place, "readers_placement", lambda settings, cuda=None: Placement("gpu", place.ROOM, 900))
    monkeypatch.setattr(place, "cpt_placement", lambda settings, cuda=None: Placement("cpu", place.PROCESSOR, 900))
    translator = SimpleNamespace(model="qwen3.5:4b", engine=object(), launch=object(), gpu_share=lambda model: 1.0)
    rows = {r.stage: r for r in devices.stage_devices(_settings(tmp_path), translator)}
    said = f"GPU ({ARC}, experimental)"
    assert rows["detect"].where() == rows["erase"].where() == rows["ocr"].where() == said
    assert all(rows[s].experimental for s in ("detect", "ocr", "erase"))
    assert rows["translate"].where() == "GPU" and not rows["translate"].experimental  # (the Vulkan build's own)
    assert devices.StageDevice("ocr", "cpu", experimental=True).where() == "Processor"


def test_on_cuda_the_stages_say_what_they_always_said(monkeypatch, tmp_path):
    monkeypatch.setattr(layout, "available", lambda models_dir: True)
    monkeypatch.setattr(artwork, "available", lambda models_dir, setting="auto", cuda=None: bool(cuda))
    rows = {r.stage: r for r in devices.stage_devices(_settings(tmp_path), SimpleNamespace(
        model="qwen3.5:4b", engine=object(), launch=object(), gpu_share=lambda model: 1.0), cuda=True,
        gpu="NVIDIA Test GPU")}
    assert rows["detect"].where() == rows["erase"].where() == "GPU (NVIDIA Test GPU)"
    assert not any(r.experimental for r in rows.values())


def test_the_experimental_gpu_is_said_in_every_language():
    from taslation.i18n import set_language

    try:
        for code, said in (("ja", "GPU（Arc、試験的）"), ("de", "GPU (Arc, experimentell)"),
                           ("en", "GPU (Arc, experimental)")):
            set_language(code)
            assert devices.StageDevice("ocr", "gpu", gpu="Arc", experimental=True).where() == said
    finally:
        set_language("en")


def test_the_error_log_names_the_intel_gpu_while_it_is_in_use(monkeypatch):
    assert "experimental" not in errorlog.torch_line()  # (none in use: CUDA's lines, as ever)
    _intel(monkeypatch, total=8 * GIB)
    assert torchdev.xpu()
    assert errorlog.gpu_line() == f"{ARC} (Intel GPU, experimental); 8192 MiB in all"
    assert errorlog.torch_line().startswith(f"torch {torch.__version__}, XPU ")
    assert errorlog.torch_line().endswith(f"(experimental): {ARC}")


def test_a_failure_is_said_once_a_part(caplog):
    with caplog.at_level(logging.WARNING, logger="taslation.torchdev"):
        for _ in range(3):
            torchdev.failed("lama", RuntimeError("x " * 400))
        torchdev.failed("layout", ValueError(""))
    lines = [m for m in caplog.messages if "failed on the Intel GPU" in m]
    assert len(lines) == 2 and len(lines[0]) < torchdev.ERROR_CHARS + 120 and lines[1].endswith("(ValueError: -)")


def test_the_suite_s_threads_see_one_answer(monkeypatch):
    asked = _intel(monkeypatch)
    answers = []
    threads = [threading.Thread(target=lambda: answers.append(torchdev.xpu())) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(5)
    assert answers == [True] * 8 and asked.probe == 1


# ------------------------------------------------------------------ the AMD GPU (AMD's ROCm build)
def test_without_amd_s_build_torch_s_cuda_is_asked_as_it_always_was(monkeypatch):
    """Every computer but one with AMD's build (the suite's fixture): `torchdev.cuda` is torch.cuda.is_available(),
    nothing of the AMD GPU is asked, nothing is said, and the nets of "cuda" are CUDA's."""
    monkeypatch.setattr(torch.cuda, "get_device_properties", lambda device=None: pytest.fail("the AMD GPU was asked"))
    for answer in (True, False):
        monkeypatch.setattr(torch.cuda, "is_available", lambda a=answer: a)
        assert torchdev.cuda() is answer and devices.cuda_available() is answer
    assert torchdev.amd() is False and not torchdev.experimental() and torchdev.kind() == ""
    assert not torchdev.on_experimental("cuda") and not torchdev.on_experimental("cuda:0")
    assert torchdev.on_experimental("xpu") and not torchdev.on_experimental("cpu")


def test_amd_s_build_s_version_is_read_from_its_package_once(monkeypatch):
    import importlib.metadata

    for version, build in (("2.11.0+rocm7.13.0", True), ("2.10.0+rocm7.12.0", True), ("2.14.1+cu126", False),
                           ("2.15.0+xpu", False), ("2.15.0+cpu", False), ("2.15.0", False)):
        torchdev.forget()
        monkeypatch.setattr(importlib.metadata, "version", lambda name, v=version: v)
        assert TRUE_ROCM_BUILD() is build, version
    monkeypatch.setattr(importlib.metadata, "version", lambda name: pytest.fail("read again"))
    assert TRUE_ROCM_BUILD() is False  # (kept for the process)

    def missing(name):
        raise importlib.metadata.PackageNotFoundError(name)

    torchdev.forget()
    monkeypatch.setattr(importlib.metadata, "version", missing)
    assert TRUE_ROCM_BUILD() is False


def test_an_amd_gpu_torch_finds_is_used_and_asked_once(monkeypatch, caplog):
    asked = _amd(monkeypatch, total=16 * GIB + 5)
    with caplog.at_level(logging.INFO, logger="taslation.torchdev"):
        assert torchdev.amd() is True and torchdev.amd() is True
    assert (asked.available, asked.props, asked.probe, asked.probed_on) == (1, 1, 1, ["cuda"])  # (kept)
    assert torchdev.in_use() and torchdev.kind() == torchdev.ROCM and torchdev.experimental()
    assert torchdev.gpu_device() == "cuda" and torchdev.name() == RADEON and torchdev.total_mib() == 16384
    assert torchdev.cuda() and devices.cuda_available() and artwork.has_cuda() and not torchdev.xpu()
    assert torchdev.on_experimental("cuda") and torchdev.on_experimental("cuda:0") and not torchdev.is_xpu("cuda")
    said = f"the AMD GPU (experimental): {RADEON} (gfx1201), 16384 MiB in all, torch {torch.__version__} (ROCm 7.13.0)"
    assert any(said in m for m in caplog.messages), caplog.messages


@pytest.mark.parametrize("trouble, said", [
    ({"available": False}, "AMD's ROCm build of torch finds none through torch.cuda"),
    ({"total": 0}, "does not say its memory"),
    ({"props": RuntimeError("hipErrorNoDevice")}, "could not be used (RuntimeError: hipErrorNoDevice)"),
    ({"probe": RuntimeError("HIP error: invalid device function")}, "could not be used (RuntimeError: HIP error"),
    ({"probe": AssertionError("Torch not compiled with CUDA enabled")}, "could not be used (AssertionError"),
    ({"probe": OSError("rocm_sdk_core: a library could not be loaded")}, "could not be used (OSError"),
], ids=["none found", "memory not said", "properties fail", "the sum fails", "an assertion", "the runtime"])
def test_an_amd_gpu_that_cannot_be_used_leaves_everything_on_the_processor(monkeypatch, caplog, tmp_path, trouble,
                                                                            said):
    """The hazard of AMD's build: its torch.cuda may still say there is a GPU (the stand-in's does, but where none was
    found), and nothing of the page's may go to "cuda" for it - exactly a computer without a GPU."""
    _amd(monkeypatch, **trouble)
    with caplog.at_level(logging.INFO, logger="taslation.torchdev"):
        assert torchdev.amd() is False
    assert any(said in m for m in caplog.messages), caplog.messages
    assert not torchdev.in_use() and torchdev.total_mib() == 0 and not torchdev.on_experimental("cuda")
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 0)  # (no NVIDIA GPU either)
    assert torchdev.cuda() is False and devices.cuda_available() is False and artwork.has_cuda() is False
    assert place.card_total() is None
    monkeypatch.setattr(place, "on_gpu", lambda part: True)  # (even with a plan that would put them there)
    assert LayoutModel(tmp_path)._planned() == "cpu" and ArtEraser._device() == "cpu"


def test_amd_gpu_off_keeps_the_processor_without_a_reinstall(monkeypatch, tmp_path, caplog):
    asked = _amd(monkeypatch)
    torchdev.use(_settings(tmp_path, amd_gpu="off"))
    with caplog.at_level(logging.INFO, logger="taslation.torchdev"):
        assert torchdev.amd() is False and torchdev.cuda() is False and devices.cuda_available() is False
    assert asked.available == 0 and asked.props == 0  # (torch's CUDA, which would say yes, is not even asked)
    assert any('amd_gpu is "off"' in m for m in caplog.messages)
    torchdev.forget()
    torchdev.use(_settings(tmp_path))  # (the default: "auto")
    assert torchdev.amd() is True
    with pytest.raises(ConfigError):
        _settings(tmp_path, amd_gpu="on").validate()
    _settings(tmp_path, amd_gpu="off").validate()
    root = Path(__file__).resolve().parent.parent
    assert Settings.from_toml(root / "taslation.toml.example").amd_gpu == "auto"
    for manual in ("docs/MANUAL.md", "docs/MANUAL.ja.md"):  # (the settings file's listing in the manual)
        assert 'amd_gpu = "auto"' in (root / manual).read_text(encoding="utf-8")
    torchdev.forget()  # (intel_gpu "off" is the Intel GPU's alone)
    torchdev.use(_settings(tmp_path, intel_gpu="off"))
    assert torchdev.amd() is True


def test_the_amd_gpu_s_memory_is_the_capacity_and_nvml_is_not_asked(monkeypatch):
    _amd(monkeypatch, total=8 * GIB)
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: pytest.fail("NVML was asked"))
    assert place.card_total() == 8192


def test_the_judgement_on_the_amd_gpu_counts_the_translator_but_never_moves_it(monkeypatch, tmp_path):
    """As on the Intel GPU: the translation model (the Vulkan build's) counted and fixed, no CUDA graphs counted for
    the readers, what does not fit to the processor in the usual order."""
    _amd(monkeypatch, total=4 * GIB)
    monkeypatch.setattr(place, "_translator_need", lambda settings, cache=None: 1970)
    monkeypatch.setattr(place, "page_models_on_gpu", lambda settings: (True, True))
    monkeypatch.setattr(place, "tall_screen", lambda: False)
    monkeypatch.setattr(readers, "missing_readers", lambda models_dir: [])
    s = _settings(tmp_path)
    assert artwork.has_cuda() is True
    needs = place.needs(s)
    assert needs[0] == Need(TRANSLATOR, 1970, fixed=True)
    assert [n.part for n in needs] == [TRANSLATOR, READERS, CPT, LAMA, LAYOUT] and sum(n.extra for n in needs) == 0
    assert place.readers_graphs() == 0
    plan = place.judge(GpuFacts(place.card_total()), needs, "processor")
    assert TRANSLATOR in plan.gpu and TRANSLATOR not in plan.cpu and plan.cpu and not plan.asks


def test_the_start_on_the_amd_gpu_never_shows_the_box(monkeypatch, tmp_path):
    needs = [Need(TRANSLATOR, 1970, fixed=True), Need(READERS, 420), Need(LAMA, 970), Need(LAYOUT, 360)]
    monkeypatch.setattr(place, "gather", lambda settings=None: GpuFacts(3072))
    monkeypatch.setattr(place, "needs", lambda settings, cuda=None: needs)
    _amd(monkeypatch, total=3 * GIB)
    assert torchdev.amd()
    w = Window(_settings(tmp_path))
    assert w._judge_gpu() is True and w.asked == []
    plan = place.session()
    assert plan.why == place.PROCESSOR and TRANSLATOR in plan.gpu and plan.cpu


def test_a_reader_whose_copy_fails_on_the_amd_gpu_in_any_way_reads_on_the_cpu(monkeypatch, given_back, caplog):
    _amd(monkeypatch)
    assert torchdev.amd()
    m = Copies()
    m.copy_error = AssertionError("HIP error: no kernel image is available")  # (not a RuntimeError)
    with caplog.at_level(logging.WARNING, logger="taslation.torchdev"):
        assert m.to("cuda") is False
    assert m.device == "cpu" and m.gpu_failed == "AssertionError" and m.told == [("fake", "AssertionError")]
    assert m.read() == "net@cpu"
    assert any("OCR reader fake failed on the AMD GPU (experimental) (AssertionError: HIP error" in line
               for line in caplog.messages)


def test_a_read_that_fails_on_the_amd_gpu_reads_that_crop_on_the_cpu_and_stays_there(monkeypatch, given_back):
    _amd(monkeypatch)
    assert torchdev.amd()
    m = Copies()
    assert m.to("cuda") and m.device == "cuda" and m.read() == "net@cuda"
    m.read_error = Cancelled()  # (a page's cancel goes on up: no failure of the GPU)
    with pytest.raises(Cancelled):
        m.read()
    assert m.device == "cuda" and not m.gpu_failed
    m.read_error = NotImplementedError("Could not run 'aten::_fft_r2c' with arguments from the 'CUDA' backend")
    assert m.read() == "net@cpu" and m.device == "cpu" and m.gpu_failed == "NotImplementedError"
    m.read_error = None
    assert m.read() == "net@cpu" and not m.to("cuda")  # (the rest of the session)


def test_the_readers_go_to_cuda_on_the_amd_gpu(monkeypatch, tmp_path, given_back):
    from taslation.ocr import cpt, nar

    monkeypatch.setattr(readers, "CharspotEngine", Engine)
    monkeypatch.setattr(readers, "missing_readers", lambda models_dir: [])
    monkeypatch.setattr(nar, "NarEngine", Engine)
    monkeypatch.setattr(cpt, "CptEngine", Engine)
    monkeypatch.setattr(place, "readers_placement", lambda settings, cuda=None: Placement("gpu", place.ROOM, 900))
    monkeypatch.setattr(place, "cpt_placement", lambda settings, cuda=None: Placement("gpu", place.ROOM, 900))
    _amd(monkeypatch)
    assert torchdev.amd()  # (the start's judgement asked it)
    on_amd = readers.Readers(tmp_path, 0, settings=_settings(tmp_path))
    assert (on_amd.charspot.device, on_amd._nar.device, on_amd._cpt.device) == ("cuda", "cuda", "cuda")
    assert torchdev.on_experimental(on_amd.charspot.device)  # (its nets take any failure there to the processor)


def test_the_layout_model_on_the_amd_gpu_goes_to_the_cpu_on_any_failure(monkeypatch, tmp_path, caplog):
    asked = _amd(monkeypatch)
    model = LayoutModel(tmp_path)
    assert model._planned() == "cuda" and model.uses_gpu()
    loads = []

    def load(device=""):
        loads.append(device)
        model._device = device
        model._net = object()

    def forward(rgb):
        if model._device == "cuda":
            raise NotImplementedError("Could not run 'aten::grid_sampler_2d_backward' on the 'CUDA' backend")
        return [(1.0, 2.0, 30.0, 40.0, 0.9, TEXT)]

    monkeypatch.setattr(model, "_load", load)
    monkeypatch.setattr(model, "_forward", forward)
    page = np.zeros((200, 200, 3), np.uint8)
    with caplog.at_level(logging.WARNING, logger="taslation.torchdev"):
        assert model.boxes(page, [(0, 0, 200, 200)]) == [(1.0, 2.0, 30.0, 40.0, 0.9, TEXT)]  # the page all the same
    assert loads == ["cuda", "cpu"] and model._device == "cpu" and not model.failed and asked.emptied == 1
    assert place.failure(LAYOUT) == "NotImplementedError" and not place.on_gpu(LAYOUT)
    assert any("the layout failed on the AMD GPU" in m for m in caplog.messages)


def test_lama_on_the_amd_gpu_falls_back_to_the_cpu_and_the_page_is_lettered(monkeypatch, tmp_path, caplog):
    asked = _amd(monkeypatch)
    assert ArtEraser._device() == "cuda"
    eraser = ArtEraser(tmp_path, "lama", lambda *a: (0, 0, 0))
    monkeypatch.setattr(artwork, "give_back_idle", lambda: False)
    loads = []

    def load(device):
        loads.append(device)
        eraser._model = Lama(device, fails=device == "cuda")

    monkeypatch.setattr(eraser, "_load", load)
    page = np.full((300, 300, 3), 200, np.uint8)
    hole = np.zeros((300, 300), bool)
    hole[100:150, 100:150] = True
    with caplog.at_level(logging.WARNING, logger="taslation.torchdev"):
        filled = eraser._fill(page, hole)
    assert filled is not None and loads == ["cuda", "cpu"] and not eraser.failed and asked.emptied == 1
    assert place.failure(LAMA) == "RuntimeError" and ArtEraser._device() == "cpu"
    assert any("the lama failed on the AMD GPU" in m for m in caplog.messages)


def test_the_amd_gpu_gets_no_cuda_graphs_no_keep_warm_and_the_processor_s_page_budget(monkeypatch, tmp_path):
    from taslation import budget, gpuwake
    from taslation.ocr import graphs

    monkeypatch.setattr(place, "graphs_on", lambda: True)
    monkeypatch.setattr(torch.cuda, "is_initialized", lambda: True)
    monkeypatch.setattr(gpuwake, "_planned_on_gpu", lambda: True)
    model = LayoutModel(tmp_path)
    model._net, model._device = object(), "cuda"
    wake = gpuwake.GpuWake(SimpleNamespace(settings=SimpleNamespace(wake_gpu="turn", detect_model="on"),
                                           layout=model, art_eraser=None, behind_stop=None))
    try:
        # NVIDIA's CUDA (the suite's torch is no ROCm build): as it always was
        assert graphs.wanted("cuda") and budget.gpu_up() and budget.seconds_now() == budget.PAGE_BUDGET_S
        assert wake.refusal() == ""
        torchdev.forget()  # (a session with AMD's build)
        _amd(monkeypatch)
        assert torchdev.amd()
        assert not graphs.wanted("cuda") and not budget.gpu_up()
        assert budget.seconds_now() == budget.PAGE_BUDGET_CPU_S
        assert wake.refusal() == "processor"
    finally:
        wake.close()


def test_the_stages_on_the_amd_gpu_say_it_and_experimental(monkeypatch, tmp_path):
    _amd(monkeypatch)
    monkeypatch.setattr(layout, "available", lambda models_dir: True)
    monkeypatch.setattr(artwork, "available", lambda models_dir, setting="auto", cuda=None: bool(cuda))
    monkeypatch.setattr(devices, "nvml_name", lambda: "")  # (no NVIDIA GPU)
    monkeypatch.setattr(place, "readers_placement", lambda settings, cuda=None: Placement("gpu", place.ROOM, 900))
    monkeypatch.setattr(place, "cpt_placement", lambda settings, cuda=None: Placement("cpu", place.PROCESSOR, 900))
    translator = SimpleNamespace(model="qwen3.5:4b", engine=object(), launch=object(), gpu_share=lambda model: 1.0)
    rows = {r.stage: r for r in devices.stage_devices(_settings(tmp_path), translator)}
    said = f"GPU ({RADEON}, experimental)"
    assert rows["detect"].where() == rows["erase"].where() == rows["ocr"].where() == said
    assert all(rows[s].experimental for s in ("detect", "ocr", "erase"))
    assert rows["translate"].where() == "GPU" and not rows["translate"].experimental  # (the Vulkan build's own)


def test_the_translation_program_s_gpu_name_is_never_the_amd_gpu_s(monkeypatch):
    """With AMD's build torch's CUDA is the AMD GPU: the name of the GPU the translation program's rows speak of comes
    from NVIDIA's library alone (here none), never from torch's CUDA; with any other build, from torch as ever."""
    monkeypatch.setattr(torch.cuda, "is_initialized", lambda: True)
    monkeypatch.setattr(torch.cuda, "get_device_name", lambda device=None: RADEON)
    monkeypatch.setattr(devices, "nvml_name", lambda: "")
    assert devices.gpu_name() == RADEON  # (no ROCm build: torch's CUDA is NVIDIA's)
    _amd(monkeypatch)
    assert devices.gpu_name() == ""


def test_the_error_log_names_the_amd_gpu_while_it_is_in_use(monkeypatch, caplog):
    _amd(monkeypatch, total=8 * GIB)
    assert torchdev.amd()
    assert errorlog.gpu_line() == f"{RADEON} (AMD GPU, experimental); 8192 MiB in all"
    assert errorlog.torch_line() == f"torch {torch.__version__}, ROCm 7.13.0 (experimental): {RADEON}"
    with caplog.at_level(logging.WARNING, logger="taslation.torchdev"):
        torchdev.failed("lama", RuntimeError("HIP out of memory"))
    assert caplog.messages == ["the lama failed on the AMD GPU (experimental) (RuntimeError: HIP out of memory)"]


def test_the_amd_gpu_is_never_asked_while_the_intel_gpu_is_in_use(monkeypatch):
    """One torch is one build: should both stand-ins say yes, the first asked keeps the session."""
    _intel(monkeypatch)
    asked = _amd(monkeypatch)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)  # (the Intel GPU's way: no CUDA)
    assert torchdev.xpu() and not torchdev.amd() and torchdev.kind() == torchdev.XPU
    assert asked.props == 0 and torchdev.gpu_device() == "xpu"
