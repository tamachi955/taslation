"""The translation program's Vulkan build, on the app's side (`llama_server.engine_kind` "vulkan": ``ggml-vulkan.dll``
beside the program): known from its files alone; its launch's environment names no backend; its KV cache is q8_0 on
the GPU whatever the card; without an NVIDIA card it is asked for the GPU unless ``translator_device`` says the
processor (`translate.models.on_gpu`), with nothing judged of the card's memory, while OCR, the detector and the erase
stay as on any computer without one; the engine's fallback decides whether the GPU works; the driver's matter of the
Vulkan build gives the advice for a card of any maker (the dialog, doctor, the System page). The CUDA build with an
NVIDIA card is unchanged: the existing tests stay as they were. Programs, cards and engines are stand-ins: nothing is
started, and no computer's GPU is asked."""

from __future__ import annotations

import queue
from types import SimpleNamespace

import pytest
from fake_engine import FakeEngine, install_model, use_engine

from taslation import cli, devices, llama_server
from taslation.config import Settings
from taslation.i18n import set_language
from taslation.ocr import place
from taslation.translate import models
from taslation.translate.models import PLAMO, launch_for, make_translator
from taslation.ui import jobs, trouble
from taslation.ui.dialogs import gpu_driver

REAL_SERVER_CACHE = place.server_cache  # (taken before conftest's stand-in)
INCOMPATIBLE = "vk::createInstance: ErrorIncompatibleDriver"  # (the Vulkan loader's words: not verified)
OUT_OF_MEMORY = "ggml_vulkan: Device memory allocation of size 268435456 failed."  # (likewise)
PTX = "CUDA error: the provided PTX was compiled with an unsupported toolchain."
ANY_MAKER = "Update the graphics driver of your graphics card from the card's maker, then start TASlation again."


def _program(folder, kind: str):
    """A program folder of the test's own: ``llama-server.exe`` with the GPU part of *kind* ("vulkan": the Vulkan
    build's DLL beside it; "cuda": the CUDA backend; "": the processor's build)."""
    folder.mkdir(parents=True, exist_ok=True)
    exe = folder / llama_server.EXE_NAME
    exe.write_bytes(b"MZ")
    if kind == "vulkan":
        (folder / llama_server.VULKAN_DLL).write_bytes(b"MZ")
    elif kind == "cuda":
        (folder / llama_server.BACKEND_DLL).write_bytes(b"MZ")
    return exe


def _settings(tmp_path, kind: str = "vulkan", **kw) -> Settings:
    _program(tmp_path / "engine", kind)
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models",
                    engine_path=str(tmp_path / "engine"), **kw)


@pytest.fixture
def no_nvidia(monkeypatch):
    """A computer without an NVIDIA card: NVML says nothing (`devices.nvml_memory_mib`, `devices.gpu_name`)."""
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 0)
    monkeypatch.setattr(devices, "gpu_name", lambda: "")


# ------------------------------------------------------------------ the program's kind, from its files
def test_the_kind_of_a_program_is_read_from_its_files(tmp_path):
    assert llama_server.engine_kind(None) == ""
    assert llama_server.engine_kind(_program(tmp_path / "cpu", "")) == ""
    assert llama_server.engine_kind(_program(tmp_path / "cuda", "cuda")) == "cuda"
    vulkan = _program(tmp_path / "vulkan", "vulkan")
    assert llama_server.engine_kind(vulkan) == "vulkan" and llama_server.find_backend(vulkan) is None
    nested = _program(tmp_path / "nested", "")  # (the Vulkan part in a subfolder: llama.cpp would not find it there)
    (nested.parent / "sub").mkdir()
    (nested.parent / "sub" / llama_server.VULKAN_DLL).write_bytes(b"MZ")
    assert llama_server.engine_kind(nested) == ""
    both = _program(tmp_path / "both", "vulkan")
    (both.parent / llama_server.BACKEND_DLL).write_bytes(b"MZ")  # (both parts: the CUDA build's rules)
    assert llama_server.engine_kind(both) == "cuda"


def test_the_vulkan_build_s_environment_names_no_backend(tmp_path):
    exe = _program(tmp_path / "engine", "vulkan")
    base = {"Path": r"C:\Windows", "GGML_BACKEND_PATH": "C:/old/ggml-cuda.dll", "LLAMA_ARG_CACHE_RAM": "1"}
    windows = {"platform": "win32"}  # (the Windows build's: no loader's folders, `llama_server.library_path`)
    assert llama_server.child_env(exe, True, base, **windows) == {"Path": r"C:\Windows"}  # (the GPU: nothing set)
    assert llama_server.child_env(exe, False, base, **windows) == {"Path": r"C:\Windows"}


def test_the_vulkan_build_s_kv_cache_is_q8_0_on_the_gpu_whatever_the_card(tmp_path, monkeypatch):
    for small in (True, False):
        monkeypatch.setattr(llama_server, "small_gpu", lambda small=small: small)
        assert llama_server.default_kv_cache(True, "vulkan") == "q8_0"
        assert llama_server.default_kv_cache(False, "vulkan") == "f16"  # (the processor: as ever)
        assert llama_server.default_kv_cache(True, "cuda") == ("q8_0" if small else "f16")  # (the CUDA build's rule)
        launch = llama_server.Launch.make(tmp_path / "m.gguf", "taslation-x", 4096, True, kind="vulkan")
        assert launch.kv_cache == "q8_0" and launch.on_processor().kv_cache == "f16"
        args = launch.at(50200).args(tmp_path / "llama-server.exe")
        assert args[args.index("-ngl") + 1] == "99" and args[args.index("-ctk") + 1] == "q8_0"


# ------------------------------------------------------------------ on the GPU without an NVIDIA card
def test_without_an_nvidia_card_the_vulkan_build_is_asked_for_the_gpu(tmp_path, no_nvidia):
    s = _settings(tmp_path)
    assert models.engine_kind(s) == "vulkan" and models.on_gpu(s)
    launch = launch_for(s, PLAMO)
    assert launch.gpu and launch.kv_cache == "q8_0"
    assert trouble.engine_compute(s) == "gpu"  # (no notice that translation runs on the processor)
    for kind in ("cuda", ""):  # (the CUDA build or the processor's without an NVIDIA card: the processor, as before)
        other = _settings(tmp_path / f"build-{kind or 'cpu'}", kind)
        assert not models.on_gpu(other) and not launch_for(other, PLAMO).gpu


def test_translator_device_cpu_puts_the_vulkan_build_on_the_processor(tmp_path, no_nvidia, monkeypatch):
    """The setting that keeps the translator on the processor (``translator_device = "cpu"`` in taslation.toml)."""
    s = _settings(tmp_path, translator_device="cpu")
    assert not models.on_gpu(s)
    launch = launch_for(s, PLAMO)
    assert not launch.gpu and launch.kv_cache == "f16"
    install_model(monkeypatch, s.models_dir)
    engine = use_engine(monkeypatch, FakeEngine(SimpleNamespace(url="http://127.0.0.1:52013", port=52013)))
    translator = make_translator(s)
    translator.ensure_loaded(quiet=True)
    assert [launch.gpu for launch in engine.asked] == [False] and not engine.launches[0].gpu
    assert models.on_gpu(_settings(tmp_path / "gpu", translator_device="gpu"))  # (and "gpu" asks for it)


def test_the_vulkan_build_follows_the_session_s_fallback_and_the_nvidia_card_s_rule(tmp_path, no_nvidia, monkeypatch):
    s = _settings(tmp_path)
    llama_server.mark_gpu_unusable(OUT_OF_MEMORY)  # (the engine found the GPU not to work: the processor)
    assert not models.on_gpu(s)
    llama_server.forget_gpu_unusable()
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 6144)  # (with an NVIDIA card: as the CUDA build)
    assert models.on_gpu(s)
    place.settle(place.Plan(cpu=(place.TRANSLATOR,), short=100, why=place.PROCESSOR))
    assert not models.on_gpu(s)


def test_nothing_is_judged_of_a_card_that_is_not_nvidia_s_and_the_page_models_stay_off_it(tmp_path, no_nvidia):
    s = _settings(tmp_path)
    assert place.card_total() is None  # (the judgement's figure of the card: NVML's alone, none without NVIDIA)
    plan = place.make_plan(s, facts=lambda settings: None)
    assert plan.why == place.NO_GPU and not plan.asks and not place.translator_on_processor()
    for part in ("readers", "cpt", "lama", "layout"):
        assert part not in plan.gpu
    assert place.readers_placement(s, cuda=False).device == "cpu"  # (no CUDA without an NVIDIA card: the CPU)
    assert models.on_gpu(s)


def test_the_judgement_counts_the_vulkan_build_s_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(llama_server, "small_gpu", lambda: False)  # (a card of more than 6 GB)
    assert REAL_SERVER_CACHE(_settings(tmp_path)) == ("q8_0", True)
    assert REAL_SERVER_CACHE(_settings(tmp_path / "cuda", "cuda")) == ("f16", True)


# ------------------------------------------------------------------ the engine's fallback, its words and the advice
@pytest.mark.parametrize("reason, kind", [
    (INCOMPATIBLE, "vulkan"), ("no usable GPU found (ggml_vulkan: VK_ERROR_INCOMPATIBLE_DRIVER)", "vulkan"),
    (PTX, "cuda"), (OUT_OF_MEMORY, ""), ("vk::Queue::submit: ErrorDeviceLost", ""), ("no usable GPU found", ""),
    ("it ended during its start on the GPU (exit code 3)", ""), ("", ""), (None, "")])
def test_which_reasons_are_the_driver_s_matter_and_whose(reason, kind):
    assert llama_server.driver_fault_kind(reason) == kind and llama_server.driver_fault(reason) is bool(kind)
    assert devices.driver_advice(reason) == {"vulkan": ANY_MAKER, "cuda": devices.DRIVER_ADVICE}.get(kind, "")


def test_the_vulkan_words_are_one_table():
    assert set(llama_server.VULKAN_LOG) == {"no_device", "error", "driver"}
    assert all(texts and all(isinstance(t, str) and t for t in texts) for texts in llama_server.VULKAN_LOG.values())


def _told(tmp_path, monkeypatch, reason):
    """The Vulkan build's start on the GPU failing with *reason* (the stand-in engine), its messages through the
    window's `_translator_status`: the engine and the events posted."""
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 0)
    s = _settings(tmp_path)
    install_model(monkeypatch, s.models_dir)
    engine = use_engine(monkeypatch, FakeEngine(SimpleNamespace(url="http://127.0.0.1:52014", port=52014),
                                                gpu_fails=reason))
    events: queue.Queue = queue.Queue()
    w = SimpleNamespace(_post=lambda kind, **data: events.put((kind, data)))
    translator = make_translator(s)
    translator.on_status = lambda message: jobs.JobsMixin._translator_status(w, message)
    translator.ensure_loaded(quiet=True)
    out = []
    while not events.empty():
        out.append(events.get_nowait())
    return engine, out


@pytest.mark.parametrize("reason, driver", [(INCOMPATIBLE, True), (OUT_OF_MEMORY, False)])
def test_a_vulkan_start_that_failed_is_served_on_the_processor_and_told_as_the_reason_says(tmp_path, monkeypatch,
                                                                                         reason, driver):
    engine, events = _told(tmp_path, monkeypatch, reason)
    assert engine.asked[0].gpu and engine.asked[0].kv_cache == "q8_0" and not engine.launches[0].gpu
    assert [(d["message"].code, d.get("driver")) for _k, d in events] == [
        ("ollama.gpu_unusable", (reason, "") if driver else None)]  # (no NVIDIA card: no driver's version)


@pytest.mark.usefixtures("gpu_dialog_allowed")
def test_the_dialog_for_the_vulkan_build_s_driver_gives_the_advice_for_any_maker(hidden_root):
    answers: list = []
    d = gpu_driver.GpuDriverDialog(hidden_root, INCOMPATIBLE, "", answers.append)
    assert d.message_text == (gpu_driver.TEXT + "\n\n" + ANY_MAKER + "\n\n" + gpu_driver.MEANWHILE)
    assert "NVIDIA" not in d.message_text and d.details_text == f"Details: {INCOMPATIBLE}"
    d.choose("processor")
    set_language("ja")
    d = gpu_driver.GpuDriverDialog(hidden_root, INCOMPATIBLE, "", answers.append)
    assert d.message_text.split("\n\n")[1] == ("グラフィックボードのメーカーからグラフィックドライバーを更新し、"
                                               "TASlation を起動し直してください。")
    d.choose("processor")
    nvidia = gpu_driver.GpuDriverDialog(hidden_root, PTX, "610.88", answers.append)  # (the CUDA build: as before)
    assert "NVIDIA" in nvidia.message_text.split("\n\n")[1]
    nvidia.choose("processor")


def test_doctor_gives_the_vulkan_build_s_advice(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path, translator_device="gpu")
    install_model(monkeypatch, s.models_dir)
    use_engine(monkeypatch, FakeEngine(SimpleNamespace(url="http://127.0.0.1:52015", port=52015),
                                       gpu_fails=INCOMPATIBLE))
    cli.doctor_engine(s)
    lines = capsys.readouterr().out.splitlines()
    assert lines[-2:] == [f"  the GPU could not be used: {INCOMPATIBLE}", cli.DOCTOR_DRIVER_ANY]
    assert cli.DOCTOR_DRIVER_ANY == ("  -> update the graphics driver of your graphics card (from the card's maker), "
                                     "then start TASlation again")
