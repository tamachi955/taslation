"""Apple silicon's GPU (EXPERIMENTAL, NOT VERIFIED on a real Mac - docs/DEVELOPMENT.md, "The GPU on a Mac"): the one
judgement at the start reading the smaller of Metal's working set and two thirds of the computer's memory
(`taslation.applegpu`) instead of NVML, the translation program's Metal build launched as the CUDA and Vulkan builds
are on the GPU (`llama_server.KIND_METAL`), the OCR readers on torch's MPS where it answers and computes alike
(`torchdev.mps`: the platform, torch's build, the start's sum and the sanity check against the processor - any failure
the processor for the session, said once), the layout model and LaMa on the processor there without a pass of this
Mac's own check of each (tests/test_mps_check.py stands in for the check and its pass), one read at a time on it,
``PYTORCH_ENABLE_MPS_FALLBACK`` set before torch is imported, NVML's readers answering "none here" and the keep-warm
off; the System page's and doctor's rows. Everything stands in for the Mac on every system (no test here uses
a GPU, and the suite's torch has no MPS); on macOS (GitHub's runner) the real Metal device and torch's MPS are read
too, and said in the run's log: the runner's virtual GPU is no Apple silicon GPU, and what it shows is no measure of a
real Mac's."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
import torch

from taslation import applegpu, devices, gpuwake, llama_server, osys, torchdev
from taslation.config import Settings
from taslation.ocr import place, readers
from taslation.ocr.place import CPT, LAMA, LAYOUT, READERS, TRANSLATOR, DeviceModels, GpuFacts
from taslation.osys import macos
from taslation.translate import models
from taslation.ui.dialogs import system_page

ROOT = Path(__file__).resolve().parents[1]
MIB = 1024 * 1024
GIB = 1024 ** 3
M2 = "Apple M2"
TRUE_MPS_PLATFORM = torchdev.__dict__["mps_platform"]  # (taken before the suite's fixtures stand them down)
TRUE_READ = applegpu.__dict__["_read"]
TRUE_GATHER = place.__dict__["gather"]
TRUE_SERVER_CACHE = place.__dict__["server_cache"]
darwin_only = pytest.mark.skipif(sys.platform != "darwin", reason="macOS only: Metal and torch's MPS read for real")


def _settings(tmp_path, **kw) -> Settings:
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", **kw)


def _mac(monkeypatch, *, memory_gib: int = 8, working_set_mib: int | None = None, name: str = M2) -> applegpu.AppleGpu:
    """A Mac with Apple silicon stood in for: its GPU as `applegpu` reads it (*memory_gib* of memory, Metal's working
    set two thirds of it unless *working_set_mib*), the one judgement's facts read for real from it (`place.gather`),
    the translation model counted as the Metal build's launch has it (`place.server_cache`, `models.engine_kind`)."""
    memory = memory_gib * 1024
    gpu = applegpu.AppleGpu(name, memory * 2 // 3 if working_set_mib is None else working_set_mib, memory)
    monkeypatch.setattr(applegpu, "_read", lambda: gpu)
    applegpu.forget()
    monkeypatch.setattr(place, "gather", TRUE_GATHER)
    monkeypatch.setattr(place, "server_cache", TRUE_SERVER_CACHE)
    monkeypatch.setattr(models, "engine_kind", lambda settings: llama_server.KIND_METAL)
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 0)  # (no NVML on a Mac: `_nvml_first`)
    monkeypatch.setattr(devices, "nvml_driver_version", lambda: pytest.fail("NVML asked on a Mac"))
    return gpu


def _mps(monkeypatch, *, built: bool = True, available: bool = True, probe: Exception | None = None,
         sanity: Exception | None = None) -> SimpleNamespace:
    """torch's MPS on Apple silicon stood in for: the platform (`torchdev.mps_platform`), torch built with MPS
    (*built*) and finding it (*available*), the start's sum (or *probe* raised) and the sanity check (or *sanity*
    raised), torch.mps's cache given back; what was asked is counted."""
    asked = SimpleNamespace(built=0, available=0, probe=[], sanity=[], emptied=0, locked=[])

    def is_built():
        asked.built += 1
        return built

    def is_available():
        asked.available += 1
        return available

    def summed(torch_module, device="xpu"):
        asked.probe.append(device)
        asked.locked.append(torchdev._mps_lock.locked())
        if probe is not None:
            raise probe

    def checked(torch_module, device):
        asked.sanity.append(device)
        if sanity is not None:
            raise sanity

    monkeypatch.setattr(torchdev, "mps_platform", lambda: True)
    monkeypatch.setattr(torch.backends.mps, "is_built", is_built)
    monkeypatch.setattr(torch.backends.mps, "is_available", is_available)
    monkeypatch.setattr(torch.mps, "empty_cache", lambda: setattr(asked, "emptied", asked.emptied + 1))
    monkeypatch.setattr(torchdev, "_probe", summed)
    monkeypatch.setattr(torchdev, "_sanity", checked)
    monkeypatch.setattr(readers, "missing_readers", lambda models_dir: [])  # (all three readers installed)
    return asked


def _warnings(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]


# ------------------------------------------------------------------ the capacity the judgement reads
def test_the_capacity_is_the_smaller_of_metal_s_working_set_and_two_thirds_of_the_memory():
    runner = applegpu.AppleGpu("Apple Paravirtual device", 4778, 7168)  # (GitHub's macOS runner, 2026-12-08)
    assert runner.share_mib == 4778 and runner.capacity_mib == 4778
    assert applegpu.AppleGpu(M2, 5461, 8192).capacity_mib == 5461  # (the smallest Mac: two thirds either way)
    assert applegpu.AppleGpu(M2, 12288, 16384).capacity_mib == 10922  # (Metal's three quarters: capped)
    assert applegpu.AppleGpu(M2, 15360, 16384).capacity_mib == 10922  # (a wired limit raised: capped all the same)
    assert applegpu.AppleGpu(M2, 4000, 8192).capacity_mib == 4000  # (Metal says less: Metal's)
    assert applegpu.AppleGpu(M2, 0, 8192).capacity_mib == 5461  # (Metal says nothing: the share)


def test_it_is_read_once_on_macos_with_apple_silicon_and_never_elsewhere(monkeypatch, caplog):
    asked: list[str] = []
    gpu = macos.MetalGpu(f"  {M2} ", 5461 * MIB + 5, True)

    def metal():
        asked.append("metal")
        return gpu

    monkeypatch.setattr(applegpu, "_read", TRUE_READ)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.MACOS)
    monkeypatch.setattr(osys, "machine", lambda: osys.ARM64)
    monkeypatch.setattr(macos, "metal_gpu", metal)
    monkeypatch.setattr(macos, "memory_bytes", lambda: 8 * GIB)
    applegpu.forget()
    with caplog.at_level(logging.INFO, logger="taslation.applegpu"):
        found = applegpu.facts()
        assert applegpu.facts() is found and applegpu.capacity_mib() == 5461 and applegpu.name() == M2
    assert found == applegpu.AppleGpu(M2, 5461, 8192) and asked == ["metal"]  # (read once, kept)
    assert sum("Apple silicon's GPU: Apple M2" in r.getMessage() for r in caplog.records) == 1
    for machine, gpu, memory in (("x86_64", gpu, 8 * GIB),  # (an Intel Mac: none, Metal not asked)
                                 (osys.ARM64, macos.MetalGpu(M2, 5461 * MIB, False), 8 * GIB),  # (not unified)
                                 (osys.ARM64, None, 8 * GIB), (osys.ARM64, gpu, None)):  # (no GPU; no memory)
        monkeypatch.setattr(osys, "machine", lambda m=machine: m)
        monkeypatch.setattr(macos, "metal_gpu", lambda g=gpu: g)
        monkeypatch.setattr(macos, "memory_bytes", lambda m=memory: m)
        applegpu.forget()
        assert applegpu.facts() is None and applegpu.capacity_mib() is None and applegpu.name() == ""
    monkeypatch.setattr(osys, "machine", lambda: osys.ARM64)
    monkeypatch.setattr(macos, "metal_gpu", lambda: macos.MetalGpu("", 0, True))
    monkeypatch.setattr(macos, "memory_bytes", lambda: 8 * GIB)
    applegpu.forget()
    assert applegpu.facts() == applegpu.AppleGpu(applegpu.DEFAULT_NAME, 0, 8192) and applegpu.capacity_mib() == 5461
    monkeypatch.setattr(macos, "metal_gpu", lambda: (_ for _ in ()).throw(OSError("no Metal")))
    applegpu.forget()
    with caplog.at_level(logging.INFO, logger="taslation.applegpu"):
        assert applegpu.facts() is None
    assert any("could not be read (OSError)" in r.getMessage() for r in caplog.records)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    monkeypatch.setattr(macos, "metal_gpu", lambda: pytest.fail("Metal asked off macOS"))
    applegpu.forget()
    assert applegpu.facts() is None


def test_off_macos_metal_and_the_memory_answer_none_here():
    if sys.platform == "darwin":
        pytest.skip("macOS answers for real (test_on_this_mac_metal_and_the_memory_are_read_in_a_child_python)")
    assert macos.metal_gpu() is None and macos.memory_bytes() is None
    assert osys.machine() == ("" if sys.platform == "win32" else os.uname().machine)


def test_nvml_s_readers_answer_none_here_on_a_mac(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert devices.nvml_memory_mib() == 0 and devices.nvml_usage_mib() is None
    assert devices.nvml_driver_version() == ""


# ------------------------------------------------------------------ the translation program's Metal build
def test_the_metal_build_is_told_by_its_library_and_launched_as_the_other_gpu_builds(tmp_path):
    assert llama_server.library_name("metal", osys.MACOS) == "libggml-metal.dylib"
    exe = tmp_path / llama_server.EXE_NAME
    exe.write_bytes(b"")
    assert llama_server.engine_kind(exe) == ""  # (the processor's build)
    (tmp_path / llama_server.METAL_LIB).write_bytes(b"")
    assert llama_server.engine_kind(exe) == llama_server.KIND_METAL
    assert llama_server.default_kv_cache(True, llama_server.KIND_METAL) == "q8_0"
    assert llama_server.default_kv_cache(False, llama_server.KIND_METAL) == llama_server.KV_CACHE_DEFAULT
    f = llama_server.FLAGS
    launch = llama_server.Launch.make(tmp_path / "m.gguf", "plamo", 4096, True, kind=llama_server.KIND_METAL)
    args = launch.at(18080).args(exe)
    assert args[args.index(f["gpu_layers"]) + 1] == str(llama_server.GPU_LAYERS_ALL)
    assert f["device"] not in args  # (no device named: llama.cpp's one GPU device, MTL0, as for CUDA and Vulkan)
    assert args[args.index(f["cache_type_k"]) + 1] == args[args.index(f["cache_type_v"]) + 1] == "q8_0"
    cpu = launch.on_processor().at(18081).args(exe)
    assert cpu[cpu.index(f["gpu_layers"]) + 1] == "0" and cpu[cpu.index(f["device"]) + 1] == "none"
    env = llama_server.child_env(exe, True, base={"PATH": "/usr/bin", "LLAMA_ARG_X": "1"}, platform="darwin")
    assert env == {"PATH": "/usr/bin"}  # (nothing set for Metal, nothing of the loader's: `library_path`)


def test_the_translation_model_goes_to_apple_silicon_s_gpu_as_to_an_nvidia_card(monkeypatch, tmp_path):
    settings = _settings(tmp_path)
    monkeypatch.setattr(place, "translator_on_processor", lambda: False)
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 0)
    monkeypatch.setattr(models, "engine_kind", lambda s: llama_server.KIND_METAL)
    assert not models.on_gpu(settings)  # (no Apple silicon GPU read: the processor)
    _mac(monkeypatch)
    assert models.on_gpu(settings)
    monkeypatch.setattr(place, "translator_on_processor", lambda: True)  # (the judgement sent it there)
    assert not models.on_gpu(settings)
    monkeypatch.setattr(place, "translator_on_processor", lambda: False)
    monkeypatch.setattr(models, "engine_kind", lambda s: "")  # (a build without Metal's library)
    assert not models.on_gpu(settings)
    assert models.on_gpu(_settings(tmp_path, translator_device="gpu"))


# ------------------------------------------------------------------ torch's MPS: asked, checked, kept
def test_off_a_mac_with_apple_silicon_mps_is_never_asked(monkeypatch):
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: pytest.fail("MPS was asked"))
    assert torchdev.mps() is False and torchdev.gpu_device() == "cuda" and not torchdev.in_use()
    if sys.platform != "darwin":
        assert not TRUE_MPS_PLATFORM()
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.MACOS)
    monkeypatch.setattr(osys, "machine", lambda: "x86_64")  # (an Intel Mac: torch has no build for it since 2.3)
    assert not TRUE_MPS_PLATFORM()


def test_torch_without_mps_or_finding_none_is_the_processor_without_a_warning(monkeypatch, caplog):
    for built, available, said in ((False, True, "built without MPS"), (True, False, "not available here")):
        torchdev.forget()
        asked = _mps(monkeypatch, built=built, available=available)
        with caplog.at_level(logging.INFO, logger="taslation.torchdev"):
            assert torchdev.mps() is False and torchdev.mps() is False  # (asked once, kept)
        assert asked.built == 1 and asked.probe == [] and not torchdev.in_use() and torchdev.gpu_device() == "cuda"
        assert any(said in r.getMessage() for r in caplog.records) and not _warnings(caplog)
        caplog.clear()


def test_a_failed_sum_or_sanity_check_keeps_the_readers_on_the_processor_said_once(monkeypatch, caplog, tmp_path):
    for failure in ({"probe": RuntimeError("MPS backend out of memory")},
                    {"sanity": RuntimeError("the softmax came back otherwise on the GPU than on the processor")}):
        torchdev.forget()
        place.reset()
        _mac(monkeypatch)
        asked = _mps(monkeypatch, **failure)
        with caplog.at_level(logging.INFO, logger="taslation.torchdev"):
            assert torchdev.mps() is False and torchdev.mps() is False
        warned = _warnings(caplog)
        assert len(warned) == 1 and "Apple silicon's GPU (experimental) could not be used (RuntimeError" in warned[0]
        assert asked.probe == ["mps"] and asked.locked == [True] and not torchdev.in_use()
        assert place.readers_placement(_settings(tmp_path), cuda=False) == place.Placement("cpu", place.NO_CUDA)
        caplog.clear()


def test_a_gpu_that_computes_alike_takes_the_readers_and_is_named_as_metal_names_it(monkeypatch, caplog, tmp_path):
    _mac(monkeypatch)
    asked = _mps(monkeypatch)
    with caplog.at_level(logging.INFO, logger="taslation.torchdev"):
        assert torchdev.mps() is True
    assert asked.probe == ["mps"] and asked.sanity == ["mps"] and asked.locked == [True] and not _warnings(caplog)
    assert torchdev.kind() == torchdev.MPS and torchdev.in_use() and not torchdev.experimental()
    assert torchdev.name() == M2 and torchdev.total_mib() == 5461 and torchdev.gpu_device() == "mps"
    assert torchdev.on_experimental("mps") and torchdev.on_experimental("mps:0")
    assert not torchdev.on_experimental("cuda")
    torchdev.empty_cache()
    assert asked.emptied == 1
    # (what Metal's driver holds for torch beyond the tensors alive: LaMa's windows' idle blocks, given back above the
    # limit - `artwork.give_back_idle`, after a window there)
    monkeypatch.setattr(torch.mps, "driver_allocated_memory", lambda: 900 * MIB)
    monkeypatch.setattr(torch.mps, "current_allocated_memory", lambda: 100 * MIB)
    assert not torchdev.give_back_idle(800) and asked.emptied == 1  # (800 MiB idle: kept)
    assert torchdev.give_back_idle(128) and asked.emptied == 2
    assert torchdev.log_lines("2.99") == (f"{M2} (Apple silicon's GPU, experimental); 5461 MiB counted for it",
                                          f"torch 2.99, MPS (experimental): {M2}")
    assert gpuwake._experimental()  # (the keep-warm: none on it)
    placed = place.readers_placement(_settings(tmp_path), cuda=False)
    assert placed.device == "gpu" and placed.why == place.ROOM
    assert place.cpt_placement(_settings(tmp_path)).device == "gpu"


def test_another_accelerator_in_use_keeps_mps_unasked(monkeypatch):
    asked = _mps(monkeypatch)
    monkeypatch.setattr(torchdev, "_kind", torchdev.XPU)
    assert torchdev.mps() is False and asked.built == 0


def test_the_sanity_check_compares_the_gpu_s_answers_with_the_processor_s(monkeypatch):
    torchdev._sanity(torch, "cpu")  # (the processor against itself: alike, every check run)
    import torch.nn.functional as F

    calls: list[int] = []
    real = F.layer_norm

    def otherwise(*args, **kwargs):  # (the second of each pair: "the GPU's" answer, a little off)
        calls.append(1)
        out = real(*args, **kwargs)
        return out + 1e-2 if len(calls) % 2 == 0 else out

    monkeypatch.setattr(F, "layer_norm", otherwise)
    with pytest.raises(RuntimeError, match="the layer norm came back otherwise"):
        torchdev._sanity(torch, "cpu")


def test_one_piece_of_work_at_a_time_on_mps_and_none_held_elsewhere():
    with torchdev.serial("mps"):
        assert torchdev._mps_lock.locked()
    for device in ("cuda", "cpu", "xpu", torch.device("cpu")):
        with torchdev.serial(device):
            assert not torchdev._mps_lock.locked()

    class Reader(DeviceModels):
        def __init__(self):
            super().__init__()
            self._cpu_models = ("on the processor",)
            self.copied: list[bool] = []

        def _copy_to(self, device):
            self.copied.append(torchdev._mps_lock.locked())
            return ("on the GPU",)

    reader = Reader()
    assert reader.to("mps") and reader.copied == [True] and reader.device == "mps"
    held = reader.run(lambda device, nets: (device, nets, torchdev._mps_lock.locked()))
    assert held == ("mps", ("on the GPU",), True)
    results: list[tuple] = []
    threads = [threading.Thread(target=lambda: results.append(reader.run(lambda d, n: (d, n)))) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert results == [("mps", ("on the GPU",))] * 4


def test_a_failure_on_mps_reads_on_the_processor_for_the_session_said_once(monkeypatch, caplog):
    _mac(monkeypatch)
    _mps(monkeypatch)
    assert torchdev.mps()

    class Reader(DeviceModels):
        def __init__(self):
            super().__init__()
            self._cpu_models = ("on the processor",)

        def _copy_to(self, device):
            return ("on the GPU",)

    def read(device, nets):
        if device == "mps":
            raise ValueError("MPSGraph does not support this shape")  # (not a RuntimeError: the net takes it all)
        return device

    reader, told = Reader(), []
    reader.on_gpu_failure = lambda name, why: told.append((name, why))
    assert reader.to("mps")
    with caplog.at_level(logging.WARNING, logger="taslation.torchdev"):
        assert reader.run(read) == "cpu" and reader.run(read) == "cpu"
    assert reader.gpu_failed == "ValueError" and told == [("reader", "ValueError")] and reader.device == "cpu"
    warned = _warnings(caplog)
    assert len(warned) == 1 and "failed on Apple silicon's GPU (experimental) (ValueError" in warned[0]


# ------------------------------------------------------------------ the variable torch reads as it loads
def test_the_fallback_variable_is_set_on_macos_alone_and_by_use(monkeypatch):
    env: dict[str, str] = {}
    assert torchdev.prepare_environment("darwin", env) and env == {"PYTORCH_ENABLE_MPS_FALLBACK": "1"}
    for system in ("win32", "linux"):
        other: dict[str, str] = {}
        assert not torchdev.prepare_environment(system, other) and other == {}
    called: list[int] = []
    monkeypatch.setattr(torchdev, "prepare_environment", lambda *a, **k: called.append(1) or False)
    torchdev.use(SimpleNamespace())
    assert called == [1]


CHILD_START = r"""
import sys
from taslation import cli, torchdev
assert "torch" not in sys.modules, "import taslation.cli imported torch"
seen = []
def stop(settings):  # (torchdev.use, where it is called: torch imported by then or not; the start goes no further)
    seen.append("torch" in sys.modules)
    raise SystemExit(0)
torchdev.use = stop
for argv in ([], ["doctor"]):  # (the window's start, a command's)
    try:
        cli.main(argv)
    except SystemExit:
        pass
print(seen)
"""


def test_the_start_sets_it_before_anything_imports_torch(tmp_path):
    """`torchdev.use` (which sets ``PYTORCH_ENABLE_MPS_FALLBACK`` on macOS) is called at the start of the window and
    of a command before torch is imported: in a Python of its own, ``import taslation.cli`` imports no torch, and
    neither does anything `cli.main` runs before it."""
    env = {**os.environ, "TASLATION_STATE_DIR": str(tmp_path / "state"), "PYTHONIOENCODING": "utf-8",
           "CUDA_VISIBLE_DEVICES": "-1"}
    done = subprocess.run([sys.executable, "-c", CHILD_START], cwd=ROOT, env=env, capture_output=True, text=True,
                          encoding="utf-8", timeout=300)
    assert done.returncode == 0, done.stderr[-3000:]
    assert done.stdout.strip().splitlines()[-1] == "[False, False]", done.stdout[-2000:] + done.stderr[-2000:]


# ------------------------------------------------------------------ the one judgement on a Mac
def test_the_judgement_on_the_smallest_mac_puts_everything_there(monkeypatch, tmp_path):
    _mac(monkeypatch)
    _mps(monkeypatch)
    settings = _settings(tmp_path)
    assert place.card_total() == 5461 and place.gather(settings) == GpuFacts(5461)
    assert place.server_cache(settings) == ("q8_0", True)  # (the Metal build's KV cache, the full window)
    needs = {n.part: n for n in place.needs(settings, cuda=False)}
    assert set(needs) == {TRANSLATOR, READERS, CPT}  # (LaMa and the layout model on the processor: no pass there)
    assert needs[READERS].mib == place.CHARSPOT_MIB + place.NAR_MIB and needs[READERS].extra == 0  # (no graphs)
    assert not needs[TRANSLATOR].fixed  # (judged as on an NVIDIA card, not the Vulkan build's own choice)
    plan = place.judge(place.gather(settings), needs.values())
    total = sum(n.mib for n in needs.values())
    assert plan.why == place.ROOM and set(plan.gpu) == set(needs) and not plan.cpu and not plan.short
    assert total + place.CONTEXT_MIB + place.MARGIN_MIB < 5461, total  # (3,450 MiB with PLaMo, 2026-12-08)


def test_a_mac_too_small_asks_as_an_nvidia_card_does(monkeypatch, tmp_path):
    _mac(monkeypatch, memory_gib=4)  # (no Mac with Apple silicon has so little: the box's arithmetic all the same)
    _mps(monkeypatch)
    settings = _settings(tmp_path)
    facts, needs = place.gather(settings), place.needs(settings, cuda=False)
    asked = place.judge(facts, needs, "ask")
    assert facts == GpuFacts(2730) and asked.short and asked.asks
    moved = place.judge(facts, needs, "processor")
    assert moved.why == place.PROCESSOR and moved.cpu and not set(moved.cpu) & {LAMA, LAYOUT}
    assert torchdev.kind() == torchdev.MPS  # (asked by the needs: the box comes all the same - `jobs._judge_gpu`)


# ------------------------------------------------------------------ what the System page and doctor say
def test_the_stages_on_a_mac_say_apple_silicon_s_gpu_and_the_processor_for_the_rest(monkeypatch, tmp_path):
    _mac(monkeypatch)
    _mps(monkeypatch)
    translator = SimpleNamespace(model="plamo", engine=object(), launch=object(), gpu_share=lambda model: 1.0)
    rows = {r.stage: r for r in devices.stage_devices(_settings(tmp_path), translator)}
    assert rows["ocr"].where() == f"GPU ({M2}, experimental)" and rows["ocr"].experimental
    assert rows["detect"].where() == rows["erase"].where() == "CPU"
    assert rows["translate"].where() == f"GPU ({M2})" and not rows["translate"].experimental
    assert devices.gpu_name() == M2


def test_the_translation_program_s_rows_on_a_mac_name_the_gpu_and_no_driver(monkeypatch, tmp_path):
    _mac(monkeypatch)
    monkeypatch.setattr(llama_server, "find_engine", lambda *a, **k: None)
    facts = devices.engine_facts(_settings(tmp_path))
    assert facts.apple and facts.gpu == M2 and facts.gpu_mib == 0 and facts.driver == ""
    # (a made-up release: engine-pin.json alone names the real one, tests/test_engine_install.py)
    mac = devices.EngineFacts(program="llama-server", installed="b1", variant="cpu", expected="b1", gpu=M2,
                              backend=True, state="gpu", kind=llama_server.KIND_METAL, apple=True)
    rows = devices.engine_rows(mac)
    said = {label: (text, note) for label, text, note in rows}
    assert said["Release"][0] == "installed b1 (Metal), expected b1"
    assert said["Graphics card"] == (M2, "") and "Graphics driver" not in said
    assert said["GPU support"][0] == "Present" and said["This session"][0] == "On the GPU"
    nvidia = devices.engine_rows(devices.EngineFacts(gpu="NVIDIA GeForce GTX 1660 Ti", gpu_mib=6144, driver="621.47"))
    assert ("Graphics driver", "621.47", "") in nvidia  # (as it always was)


def test_the_first_note_under_the_list_is_not_said_on_a_mac(monkeypatch):
    assert system_page.first_notes("win32") == [system_page.CUDA_NOTE]
    assert system_page.first_notes("linux") == [system_page.CUDA_NOTE] and system_page.first_notes("darwin") == []
    monkeypatch.setattr(torchdev, "_kind", torchdev.MPS)
    assert system_page.first_notes("win32") == []  # (an experimental GPU's rows say so themselves)


# ------------------------------------------------------------------ on macOS: the real Metal device and torch's MPS
CHILD_READ = r"""
import json
from taslation import applegpu, osys
from taslation.osys import macos
gpu = macos.metal_gpu()
found = applegpu.facts()
print(json.dumps({"machine": osys.machine(), "memory": macos.memory_bytes(),
                  "metal": None if gpu is None else [gpu.name, gpu.working_set, gpu.unified],
                  "facts": None if found is None else [found.name, found.working_set_mib, found.memory_mib,
                                                       found.capacity_mib]}))
"""


def read_this_mac() -> dict:
    """What a Python of its own reads of this Mac's Metal device and memory (`osys.macos.metal_gpu`, `applegpu`): the
    suite's own process stands the reading down (tests/conftest.py)."""
    done = subprocess.run([sys.executable, "-c", CHILD_READ], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(done.stdout.strip().splitlines()[-1])


@darwin_only
def test_on_this_mac_metal_and_the_memory_are_read_in_a_child_python(capsys):
    read = read_this_mac()
    with capsys.disabled():  # (on the run's own output, at a line's start: the runner takes it for a notice)
        print(f"\n::notice title=Metal's device and the memory as a child Python read them::{json.dumps(read)}",
              flush=True)
    assert read["memory"] and read["memory"] > GIB
    if read["machine"] == osys.ARM64 and read["metal"] is not None and read["metal"][2]:
        name, working, memory, capacity = read["facts"]
        assert name and memory == read["memory"] // MIB and working == read["metal"][1] // MIB
        assert capacity == (min(working, memory * 2 // 3) if working else memory * 2 // 3)
    else:  # (no Apple silicon GPU that shares the memory: nothing judged, as on a computer without NVIDIA's)
        assert read["facts"] is None


@darwin_only
def test_on_this_mac_torch_s_mps_is_asked_and_answers_without_an_error(monkeypatch, caplog, capsys):
    """torch's MPS as the start asks it here (`torchdev.mps`: the platform, torch's build, the start's sum and the
    sanity check): whatever it answers is said in the run's log; where it is not available (the runner's virtual GPU),
    the processor without a word above INFO - and where it is, the sum and every check came back alike."""
    monkeypatch.setattr(torchdev, "mps_platform", TRUE_MPS_PLATFORM)
    monkeypatch.setattr(applegpu, "_read", TRUE_READ)
    applegpu.forget()
    torchdev.forget()
    with caplog.at_level(logging.INFO, logger="taslation.torchdev"):
        answer = torchdev.mps()
    said = [r.getMessage() for r in caplog.records if r.name == "taslation.torchdev"]
    backend = getattr(torch.backends, "mps", None)
    with capsys.disabled():
        print(f"\n::notice title=torch's MPS here::platform {TRUE_MPS_PLATFORM()}, built "
              f"{backend.is_built() if backend else None}, available {backend.is_available() if backend else None}; "
              f"the readers on it: {answer}; said: {' | '.join(said) or 'nothing'}", flush=True)
    assert not _warnings(caplog), said
    if answer:
        assert torchdev.kind() == torchdev.MPS and torchdev.gpu_device() == "mps"
    else:
        assert not torchdev.in_use() and torchdev.gpu_device() == "cuda"
