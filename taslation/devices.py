"""What each stage of a page runs on - detection, OCR, the translator and the erase - "GPU (its name)" or "Processor",
the models that run there by their public names (`StageDevice.models`, with a short note where there is something to
say), and how many seconds a page took there on the last pages lettered (`StageTimes`: numbers alone, kept in
``<state dir>/timings.json`` when the window closes). Tools > System... shows where and what
(`ui.dialogs.system_page`), `taslation doctor` prints all of it (`lines`), and Copy a report gives the seconds
(``stage_seconds``, `ui.report`).

Only CUDA counts as a GPU here, but for the experimental GPUs where the page's models may run there: the Intel GPU of
torch's XPU build, and the AMD GPU of AMD's ROCm build, whose torch's CUDA counts only as `torchdev` lets it
(`cuda_available`). Their stages say "GPU (<its name>, experimental)" (`EXPERIMENTAL_GPU`, by the name torch gives it),
and the translation's row stays as on a computer without an NVIDIA GPU (`gpu_name`). Nothing is started or loaded to
find out: torch's CUDA is asked for the GPU's name only once it is in use (asking first would take video memory the
translator needs), else NVIDIA's driver library (NVML: ``nvml.dll`` in System32 by its full path, on Linux
``libnvidia-ml.so.1`` from the system's library folders: `_nvml_first`) is asked for it; the
translation engine is not asked at all - what it serves, and where, is what it was started with
(`llama_server.Engine.setup`). On a Mac with Apple silicon (`applegpu`, EXPERIMENTAL): its GPU is named as Metal says it
(`gpu_name`), the translation program's Metal build may translate there, and torch's MPS may read the OCR there
(`torchdev.mps`, "GPU (Apple ..., experimental)"); detection and the erase stay on the processor there. Where the
stages run:

* detection: the classical detectors on the CPU; with the layout model in use (`detect_model`, installed) the model
  runs on the GPU where torch has CUDA and the judgement at the start put it there (`ocr.place.on_gpu`), else on the
  CPU;
* OCR (where torch has no GPU, perhaps on one all the same, through the translation program's Vulkan libraries:
  `ocr.place.vulkan`): where the readers are (`ocr.Readers.placement`: charspot and nar where the judgement at the start
  put them, and why; `ocr.Readers.cpt_placement`: CPT, a part of its own there), each reader named with where it reads
  when any of them is on the GPU; without loaded readers (``taslation doctor``), where the session's plan puts them
  (`ocr.place.readers_placement`, `ocr.place.cpt_placement`, which ask NVML, as above, for a plan not made yet);
* translation: the engine's model all on the GPU or all on the CPU while it is served (`ChatTranslator.gpu_share`),
  by the name the reader knows it by (`translate.models.TranslatorModel.display_name`); a GPU the engine could not use
  this session (`llama_server.gpu_unusable`), on the CPU with the note why (`gpu_unusable_note`, also while none is
  served);
* erasing: the paper fill and the tone fill (`artwork.fill_tone`) on the CPU; LaMa on the art where `art_erase` runs
  it on this computer and it is installed (`artwork.available`: "auto" only where torch has CUDA, "lama" on the CPU
  too), on the GPU where torch has CUDA and the judgement at the start put it there. What the start found short, and
  what it sent to the processor, is `plan_text`.

The System page's group on the translation program (`engine_facts`, `engine_rows`): the program found or missing, the
release its installer wrote beside it against the one this version names, the graphics card (name and memory) and the
graphics driver's version (NVML: `nvml_driver_version`, read once a session and held), the program's GPU support and
the CUDA it was built for (the names of the libraries beside it), and where it translates this session and why - the
engine's reason where the GPU could not be used, with the advice to update the driver where that is the driver's
matter (`llama_server.driver_fault`). Read from files and values already held: nothing is started or run for it."""

from __future__ import annotations

import ctypes
import functools
import json
import os
import sys
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterable, Mapping

from .atomic import write_atomic
from .config import LAYOUT_MODEL, OCR_CHARSPOT, OCR_CPT, OCR_NAR, OCR_SECOND_READERS, reading_models
from .i18n import _

STAGES = ("detect", "ocr", "translate", "erase")
STAGE_LAPS = {"detect": ("detect",), "ocr": ("ocr",), "translate": ("translate",), "erase": ("render",)}  # the
# pipeline's laps (`pipeline._Timer`) a stage's seconds come from; the erase is timed with the lettering
STAGE_NAMES = {"detect": "Finding the text", "ocr": "Reading the text (OCR)", "translate": "Translating",
               "erase": "Erasing and lettering"}
KEEP_PAGES = 20  # the pages the seconds are the mean of
TIMINGS_FILE = "timings.json"
# where a stage runs on an experimental GPU, the Intel GPU or the AMD GPU (`torchdev`, `StageDevice.where`); the 16
# languages: `locales/features/intel_gpu.py`
EXPERIMENTAL_GPU = "GPU ({name}, experimental)"
LAMA_NAME = "LaMa"  # the inpainting model's public name (`config.LAMA_MODEL`: its weights' folder is "lama-manga")


@dataclass
class StageDevice:
    """Where one stage runs: *device* "gpu", "cpu", "both" (a model partly in video memory, *share* on the GPU) or
    "" (not known now: *note* says why); *gpu* the GPU's name when known; *models* what runs there, a line each (a
    model's public name, or the program's own work in the window's language); *note* a short line under them in the
    window's language, "" where there is nothing to say; *experimental*: the GPU is an experimental one, the Intel GPU
    or the AMD GPU (`torchdev`), which `where` says."""

    stage: str
    device: str
    models: tuple[str, ...] = ()
    gpu: str = ""
    share: float | None = None
    note: str = ""
    experimental: bool = False

    def where(self) -> str:
        """Where it runs, in the window's language: "GPU (NVIDIA ...)", "GPU (Intel ..., experimental)", "GPU (AMD
        ..., experimental)", "Processor", "GPU and processor (60 % on the GPU)"; "-" where it is not known now."""
        if self.device == "gpu" and self.experimental:
            return _(EXPERIMENTAL_GPU).format(name=self.gpu or "Intel")
        if self.device == "gpu":
            return _("GPU ({name})").format(name=self.gpu) if self.gpu else _("GPU")
        if self.device == "cpu":
            return _("Processor")
        if self.device == "both":
            return _("GPU and processor ({percent} % on the GPU)").format(percent=round(100 * (self.share or 0)))
        return "-"


class StageTimes:
    """The seconds of each stage on the last `KEEP_PAGES` pages lettered (`add`: a page's laps); `per_page` is their
    mean, per stage, over the pages that had that stage (a page from the cache has no translation)."""

    def __init__(self, pages: Iterable[Mapping[str, float]] = ()):
        self.pages: deque[dict[str, float]] = deque(maxlen=KEEP_PAGES)
        for page in pages:
            self.add(page, laps=False)

    def add(self, timings: Mapping[str, float], laps: bool = True) -> None:
        """A page's seconds: the pipeline's laps (*laps*) or already by stage."""
        page: dict[str, float] = {}
        for stage in STAGES:
            names = STAGE_LAPS[stage] if laps else (stage,)
            seconds = [float(timings[n]) for n in names if isinstance(timings.get(n), (int, float))]
            if seconds and all(s >= 0 for s in seconds):
                page[stage] = sum(seconds)
        if page:
            self.pages.append(page)

    def __len__(self) -> int:
        return len(self.pages)

    def per_page(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for stage in STAGES:
            seen = [page[stage] for page in self.pages if stage in page]
            if seen:
                out[stage] = sum(seen) / len(seen)
        return out

    def save(self, state_dir: Path | str) -> None:
        if not self.pages:
            return
        path = Path(state_dir) / TIMINGS_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"pages": [{k: round(v, 3) for k, v in page.items()} for page in self.pages]}
        write_atomic(path, (json.dumps(data) + "\n").encode("utf-8"))

    @classmethod
    def load(cls, state_dir: Path | str) -> "StageTimes":
        """The seconds kept the last time the window closed (none where there is no file, or a damaged one)."""
        try:
            data = json.loads((Path(state_dir) / TIMINGS_FILE).read_text(encoding="utf-8"))
            pages = [p for p in data.get("pages", []) if isinstance(p, dict)]
        except (OSError, ValueError, AttributeError):
            return cls()
        return cls(pages)


def save_times(pipeline: Any, state_dir: Path | str) -> None:
    """The window closes: the seconds of this session's pages kept for the next look (`StageTimes.save`), as they
    were before a page job whose frame was not confirmed (`Pipeline.to_save`: none of its seconds)."""
    times = getattr(pipeline, "stage_times", None)
    to_save = getattr(pipeline, "to_save", None)
    if times is not None and to_save is not None:
        times = to_save(times)
    if times is not None:
        try:
            times.save(state_dir)
        except OSError:
            pass


# ------------------------------------------------------------------ the GPU
def cuda_available() -> bool:
    """Whether torch has CUDA (torch is imported when it is not yet: `taslation doctor`; the window has it): with AMD's
    ROCm build, which answers through torch's CUDA, only where the experimental AMD GPU may be used this session
    (`torchdev.cuda`, `torchdev.amd`)."""
    try:
        from . import torchdev

        return torchdev.cuda()
    except Exception:  # noqa: BLE001 - no torch, or a broken CUDA: no GPU here
        return False


def gpu_name() -> str:
    """The first CUDA GPU's name: from torch where CUDA is in use already, else from NVML; "" when not known. With AMD's
    ROCm build (`torchdev.rocm_build`) from NVML alone: torch's CUDA is the AMD GPU there, not the NVIDIA GPU this name
    is for (the translation program's rows; the stages of the page's models name the AMD GPU by `torchdev.name`). On a
    Mac with Apple silicon its GPU's name as Metal says it (`applegpu.name`: the GPU the translation program's Metal
    build computes on; there is no NVML there)."""
    from . import applegpu, torchdev

    apple = applegpu.name()
    if apple:
        return apple
    torch = sys.modules.get("torch")
    if torch is not None and not torchdev.rocm_build():
        try:
            if torch.cuda.is_initialized():
                return str(torch.cuda.get_device_name(0))
        except Exception:  # noqa: BLE001
            pass
    return nvml_name()


def nvml_name() -> str:
    """The first GPU's name as NVIDIA's driver library says it (Windows: ``System32\\nvml.dll`` by its full path,
    Linux: ``libnvidia-ml.so.1``, `_nvml_first`; nothing else is loaded), "" when there is none."""
    name = ctypes.create_string_buffer(96)
    found = _nvml_first(lambda nvml, handle: nvml.nvmlDeviceGetName(handle, name, 96) == 0)
    return name.value.decode("utf-8", "replace").strip() if found else ""


class _NvmlMemory(ctypes.Structure):
    _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]


def nvml_memory_mib() -> int:
    """The first GPU's video memory in MiB as NVIDIA's driver library says it (as `nvml_name`; the number nvidia-smi
    prints as memory.total), 0 when there is none."""
    found = nvml_usage_mib()
    return found[0] if found is not None else 0


def nvml_usage_mib() -> tuple[int, int] | None:
    """(total, used) MiB of the first GPU as NVIDIA's driver library says it, every program's memory counted (on
    Windows torch's ``mem_get_info`` sees its own process's alone); None without NVML or a GPU. No CUDA context is
    made for it."""
    memory = _NvmlMemory()
    found = _nvml_first(lambda nvml, handle: nvml.nvmlDeviceGetMemoryInfo(handle, ctypes.byref(memory)) == 0)
    return (int(memory.total // (1024 * 1024)), int(memory.used // (1024 * 1024))) if found else None


NVML_VERSION_CHARS = 80  # NVML_SYSTEM_DRIVER_VERSION_BUFFER_SIZE: room for the driver's version


@functools.lru_cache(maxsize=1)
def nvml_driver_version() -> str:
    """The NVIDIA graphics driver's version as its driver library says it ("621.47": NVML's
    nvmlSystemGetDriverVersion, as `nvml_name` asks - `_nvml_first`'s library; no program is started,
    no console comes up), read once a session and held (the dialog on a driver the translation program could not use,
    `ui.dialogs.gpu_driver`, and the System page, `engine_facts`); "" where there is no NVIDIA GPU or it does not
    say."""
    version = ctypes.create_string_buffer(NVML_VERSION_CHARS)
    found = _nvml_first(lambda nvml, handle: nvml.nvmlSystemGetDriverVersion(version, NVML_VERSION_CHARS) == 0)
    return version.value.decode("ascii", "replace").strip() if found else ""


NVML_LINUX = "libnvidia-ml.so.1"  # NVML as NVIDIA's driver for Linux installs it, found as the system finds libraries


def _nvml_first(ask: Any) -> bool:
    """*ask* (nvml, the first GPU's handle) -> whether it answered, run with NVML open; False without NVML or a GPU.
    Windows: ``System32\\nvml.dll`` by its full path; Linux: `NVML_LINUX` by its name, from the system's library
    folders (NVIDIA's driver puts it there, nvidia-smi uses it; the same functions); nowhere else."""
    linux = sys.platform.startswith("linux")
    if sys.platform != "win32" and not linux:
        return False
    path = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "nvml.dll"
    if not linux and not path.is_file():
        return False
    try:
        nvml = ctypes.CDLL(NVML_LINUX) if linux else ctypes.WinDLL(str(path))  # (no NVIDIA driver: OSError)
        if nvml.nvmlInit_v2() != 0:
            return False
        try:
            handle = ctypes.c_void_p()
            if nvml.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(handle)) != 0:
                return False
            return bool(ask(nvml, handle))
        finally:
            nvml.nvmlShutdown()
    except (OSError, AttributeError):
        return False


# ------------------------------------------------------------------ the screens
class _DisplayDevice(ctypes.Structure):  # DISPLAY_DEVICEW
    _fields_ = [("cb", ctypes.c_uint32), ("name", ctypes.c_wchar * 32), ("string", ctypes.c_wchar * 128),
                ("flags", ctypes.c_uint32), ("id", ctypes.c_wchar * 128), ("key", ctypes.c_wchar * 128)]


class _DisplayMode(ctypes.Structure):  # DEVMODEW, its display half
    _fields_ = [("device", ctypes.c_wchar * 32), ("spec", ctypes.c_uint16), ("driver", ctypes.c_uint16),
                ("size", ctypes.c_uint16), ("extra", ctypes.c_uint16), ("fields", ctypes.c_uint32),
                ("x", ctypes.c_int32), ("y", ctypes.c_int32), ("orientation", ctypes.c_uint32),
                ("fixed_output", ctypes.c_uint32), ("printer", ctypes.c_int16 * 5), ("form", ctypes.c_wchar * 32),
                ("log_pixels", ctypes.c_uint16), ("bits", ctypes.c_uint32), ("width", ctypes.c_uint32),
                ("height", ctypes.c_uint32), ("flags", ctypes.c_uint32), ("frequency", ctypes.c_uint32),
                ("rest", ctypes.c_uint32 * 8)]


def screen_height_px() -> int | None:
    """The height in pixels of the tallest screen on the desktop, in its current mode (the pixels the screen shows,
    whatever this process's DPI awareness); None where it cannot be read (not Windows). Nothing is loaded for it."""
    if sys.platform != "win32":
        return None
    try:
        user32 = ctypes.WinDLL("user32")
        tallest = 0
        for index in range(64):
            device = _DisplayDevice()
            device.cb = ctypes.sizeof(device)
            if not user32.EnumDisplayDevicesW(None, index, ctypes.byref(device), 0):
                break
            if not device.flags & 0x1:  # DISPLAY_DEVICE_ATTACHED_TO_DESKTOP
                continue
            mode = _DisplayMode()
            mode.size = ctypes.sizeof(mode)
            if user32.EnumDisplaySettingsW(device.name, ctypes.c_uint32(0xFFFFFFFF), ctypes.byref(mode)):
                tallest = max(tallest, int(mode.height))  # (ENUM_CURRENT_SETTINGS)
        return tallest or None
    except (OSError, AttributeError):
        return None


# ------------------------------------------------------------------ the stages
def stage_devices(settings: Any, translator: Any = None, cuda: bool | None = None,
                  gpu: str | None = None, ocr: Any = None) -> list[StageDevice]:
    """Where each of `STAGES` runs with *settings* (the settings in force), the translator *translator* (the window's;
    one is made for the settings when None or not the engine's) looked at for its model;
    *cuda* and *gpu* as `artwork.has_cuda` (`cuda_available`, asked once a session) and `gpu_name` say when None.
    The erase on the art is where the pipeline has it, by the same rule (`artwork.available` with this *cuda*); the OCR
    where *ocr* (the window's readers) is (`ocr_device`). Where the page's models run on an experimental GPU, the
    Intel GPU or the AMD GPU (`torchdev.in_use`: *cuda* then says that GPU), the stages of torch's models name it as
    torch does and say "experimental" (`StageDevice.experimental`); the translation's row is as on a computer without
    an NVIDIA GPU (the translation program's GPU is NVIDIA's alone). On a Mac with Apple silicon (`applegpu`): the
    reading row says "GPU (Apple ..., experimental)" where torch's MPS takes the readers (`torchdev.mps`), the
    translation's row the GPU by its name where the Metal build serves the model there; the layout model and LaMa
    there too only where this Mac's own check of each passed before the session and the plan keeps it there
    (`mpscheck.passed`, `artwork.on_apple_gpu`), else on the processor (LaMa then after the page is shown, as on a
    computer without a GPU)."""
    from . import applegpu, mpscheck, torchdev
    from .detect import layout
    from .render import artwork

    from .ocr import place

    cuda = artwork.has_cuda() if cuda is None else cuda
    apple = torchdev.mps()  # (Apple silicon's GPU under torch: the OCR readers, LaMa and the layout model after this
    # Mac's own check of each; False elsewhere, nothing asked)
    # (torch has none: the GPU the OCR readers may use through ggml's Vulkan backend, None without one)
    through_ggml = None if cuda or apple else place.vulkan(settings, bool(cuda))
    if cuda or apple or through_ggml is not None:
        place.plan_for(settings)  # (the session's plan; a command's, ``taslation doctor``'s, made now as it would be)
    name = (gpu_name() if cuda or applegpu.facts() is not None else "") if gpu is None else gpu
    experimental = (bool(cuda) or apple) and torchdev.in_use()  # (the experimental Intel, AMD or Apple GPU)
    pages = torchdev.name() if experimental else name  # (the GPU of torch's models)
    models_dir = settings.models_dir
    detect_model = getattr(settings, "detect_model", "auto")
    art_erase = getattr(settings, "art_erase", "auto")
    # on a Mac, LaMa and the layout model are on Apple silicon's GPU only where this Mac's own check of each passed
    # before the session (`mpscheck.passed`; False everywhere else, nothing asked) - LaMa as the pipeline has it
    # (`artwork.on_apple_gpu`: the plan keeps it there too, else it fills after the page is shown)
    # - and where torch has no GPU, on the one ggml found once the model passed its check there (`place.page_gpu`)
    lama_cuda = bool(cuda) or (apple and artwork.on_apple_gpu()) or place.page_gpu(place.LAMA)
    layout_cuda = bool(cuda) or (apple and mpscheck.passed(mpscheck.LAYOUT)) or place.page_gpu(place.LAYOUT)
    if through_ggml is not None:
        pages = through_ggml.name
    lama = (getattr(settings, "erase_mode", "fill") == "fill"
            and artwork.available(models_dir, art_erase, cuda=lama_cuda))
    model = (detect_model == "on" or (detect_model == "auto" and lama)) and layout.available(models_dir)
    layout_gpu = bool(layout_cuda and model and place.on_gpu(place.LAYOUT))  # (the session's plan: `ocr.place`)
    lama_gpu = bool(lama_cuda and lama and place.on_gpu(place.LAMA))
    classical = _("The classical detectors")
    reading = ocr_device(settings, ocr, cuda, pages)
    if experimental and reading.device == "gpu":
        reading = replace(reading, experimental=True)
    out = [StageDevice("detect", "gpu" if layout_gpu else "cpu",
                       (LAYOUT_MODEL.dirname, classical) if model else (classical,), pages if layout_gpu else "",
                       experimental=experimental and layout_gpu),
           reading]
    out.append(_translator_device(settings, translator, name))
    fill = _("The paper fill")
    # without a GPU, "auto" with the model installed inpaints after the page is shown (`artwork.later_here`; not with
    # detect_model "on"): LaMa is named there too, on the processor
    later = (not cuda and not lama and detect_model != "on" and getattr(settings, "erase_mode", "fill") == "fill"
             and artwork.later_here(models_dir, art_erase, cuda=lama_cuda))
    out.append(StageDevice("erase", "gpu" if lama_gpu else "cpu", (LAMA_NAME, fill) if lama or later else (fill,),
                           pages if lama_gpu else "", experimental=experimental and lama_gpu))
    return out


OCR_NOTES = {  # the short note under the OCR readers, by why they are where they are (`ocr.place.Placement.why`;
    # none where the GPU had room, or there is none); the 16 languages: `locales/features/ocr_on_gpu.py`
    "processor": "The GPU's memory is too small for all of TASlation's parts",
    "unknown": "The room on the GPU is not known",
    "failed": "On the processor since the GPU failed ({error})",
    "set": "As set in ocr_runs_on",
}
# the parts of `ocr.place` by name (the note under the System page's list, `plan_text`, and the start's dialog,
# `ui.dialogs.gpu_short`), and that note's lines; the 16 languages: `locales/features/gpu_start.py`
PART_NAMES = {"readers": "the OCR readers", "lama": "the erase model on the art (LaMa)",
              "layout": "the layout model", "translator": "the translation model"}
# the parts named by a model's public name, the same in every language: CPT alone (`ocr.place.CPT`; with the readers
# among the parts named, "the OCR readers" says all three: CPT goes to the processor before them) - by the name of the
# third reader the session loaded where it is not this one (`ocr.place.third_loaded`: CPT-flex, left by an earlier
# version, until manga-ocr-base-CPT is installed)
PART_MODELS = {"cpt": OCR_CPT.dirname}
PLAN_SHORT = ("The GPU's memory is {mb} MB too small for all of TASlation's parts: {parts} run on the processor this "
              "session.")
PLAN_FIXED = ("The GPU's memory is {mb} MB too small for all of TASlation's parts; the settings fix what runs on the "
              "GPU, so nothing was moved.")
PLAN_FAILED = "After a failure on the GPU, {parts} run on the processor for the rest of this session."


def short_mb(mib: int) -> int:
    """*mib* as the window says a shortage: MB, rounded up to 10."""
    return max(10, -(-int(mib) // 10) * 10)


def parts_text(parts: Iterable[str]) -> str:
    """*parts* (`ocr.place`'s names) in the window's language, as a list; CPT by its model's name, but with the
    readers among them (then "the OCR readers" are all three)."""
    from .ocr.place import CPT, third_loaded

    parts = list(parts)
    models = {**PART_MODELS, CPT: third_loaded() or PART_MODELS[CPT]}
    named = [_(PART_NAMES[p]) if p in PART_NAMES else models[p] for p in parts
             if p in PART_NAMES or (p in models and "readers" not in parts)]
    return _(", ").join(named)


def plan_text(translator: bool = True) -> str:
    """The note on the session's GPU plan (`ocr.place.session`), in the window's language: how much the start was short
    by and what went to the processor for it, or that the settings fixed it; what failed on the GPU since (the net;
    the translation model among them only with *translator* - the System page says that in the translation program's
    group, `engine_rows`); "" when the start had room and nothing failed, or no plan was made."""
    from .ocr import place

    plan = place.session()
    lines = []
    if plan is not None and plan.short:
        if plan.cpu and plan.why == place.PROCESSOR:
            lines.append(_(PLAN_SHORT).format(mb=short_mb(plan.short), parts=parts_text(plan.cpu)))
        else:  # (short as the settings went on: CPT may be on the processor, unasked - the OCR row says so)
            lines.append(_(PLAN_FIXED).format(mb=short_mb(plan.short)))
    from .llama_server import gpu_unusable

    # (the translation model among them where the engine could not use the GPU: `llama_server.gpu_unusable`)
    failed = [p for p in place.TO_PROCESSOR if (translator or p != place.TRANSLATOR)
              and (place.failure(p) or (p == place.TRANSLATOR and gpu_unusable()))]
    if failed:
        lines.append(_(PLAN_FAILED).format(parts=parts_text(failed)))
    return "\n".join(lines)


def ocr_readers(ocr: Any, settings: Any) -> tuple[str, ...]:
    """The OCR readers that read, by their public names: the three - the third the one *ocr* loaded (its ``third``,
    the window's `Readers`: manga-ocr-base-CPT, or CPT-flex where an earlier version left it and the new one is not
    there yet), else the one the models folder of *settings* holds (`config.third_reader`) -, or charspot alone where a
    second one is missing (*ocr*'s ``missing``; without readers, that folder's)."""
    missing = getattr(ocr, "missing", None)
    third = getattr(ocr, "third", "") or ""
    if missing is None or not third:
        try:
            found = reading_models(Path(settings.models_dir))
        except (OSError, AttributeError, TypeError):
            found = OCR_SECOND_READERS  # (no folder to look in: the three, as before)
        if missing is None:
            missing = [] if found else [OCR_NAR.dirname]
        third = third or (found[1] if found else OCR_CPT).dirname
    return (OCR_CHARSPOT.dirname,) if missing else (OCR_CHARSPOT.dirname, OCR_NAR.dirname, third)


def ocr_device(settings: Any, ocr: Any, cuda: bool, gpu: str) -> StageDevice:
    """Where the OCR readers run: where *ocr* (the window's `Readers`) has them (its ``placement`` for charspot and
    nar, its ``cpt_placement`` for CPT); without readers that decide, where the session's plan puts them with
    *settings* (`ocr.place.readers_placement`, `ocr.place.cpt_placement`, *cuda* as known; a command that has none
    makes it). Each reader is named (`ocr_readers`), with where it reads when any of them is on the GPU; the note says
    why they are where they are (`OCR_NOTES`): charspot's and nar's why, else CPT's (on the processor while the other
    two are on the GPU: the start was short with it there, it failed there, ...)."""
    from .ocr import Readers, place

    def where(attribute: str, rule: Any) -> place.Placement:
        found = getattr(ocr, attribute, None)
        if isinstance(found, place.Placement):
            return found
        if ocr is not None:  # (readers loaded without settings stay on the CPU; a stand-in without CPT's: so too)
            if getattr(ocr, "settings", None) is None or attribute == "cpt_placement":
                return place.Placement("cpu", place.NOT_ASKED)
        try:
            return rule(settings, cuda=cuda)
        except Exception:  # noqa: BLE001 - nothing to judge on
            return place.Placement("cpu", place.UNKNOWN)

    placement = where("placement", place.readers_placement)
    on_gpu = placement.device == "gpu"
    names = ocr_readers(ocr, settings)
    third = names[2] if len(names) > 2 else ""  # (CPT, by the name of the third reader that reads)
    cpt = where("cpt_placement", place.cpt_placement) if third else placement
    cpt_gpu = cpt.device == "gpu"
    if on_gpu or cpt_gpu:
        # (through ggml each reader is there or not for itself: `ocr.Readers.on_gpu`)
        each = ocr.on_gpu() if isinstance(ocr, Readers) else (on_gpu, on_gpu, cpt_gpu)
        names = tuple(f"{n} ({_('GPU') if there else _('Processor')})" for n, there in zip(names, each))
    why = placement if placement.why in OCR_NOTES or cpt_gpu else cpt
    note = _(OCR_NOTES[why.why]).format(error=why.error or "?") if why.why in OCR_NOTES else ""
    return StageDevice("ocr", "gpu" if on_gpu or cpt_gpu else "cpu", names, gpu if on_gpu or cpt_gpu else "",
                       note=note)


def translator_name(model: str) -> str:
    """The translation model whose id is *model* by the name the reader knows it by ("PLaMo 3 Translate 2B"); another
    by its id."""
    from .translate.models import by_id

    known = by_id(model)
    return known.display_name if known is not None else str(model or "")


def gpu_unusable_note() -> str:
    """The note that the translation runs on the processor because the engine could not use the GPU this session
    (``ollama.gpu_unusable``, in the window's language), "" while it could (`llama_server.gpu_unusable`)."""
    from .i18n import current
    from .llama_server import gpu_unusable
    from .message_texts import catalog
    from .messages import Message, render

    if gpu_unusable() is None:
        return ""
    return render(Message("ollama.gpu_unusable"), catalog(current()))


def _served_share(settings: Any, translator: Any) -> tuple[str, float | None]:
    """(the translator's model, how much of it the engine serves on the GPU: 1.0, 0.0, None when not served now) for
    *translator* (the window's; one is made for the settings when None or not the engine's - nothing is started for
    it: `ChatTranslator.gpu_share`)."""
    model = ""
    try:
        if getattr(translator, "engine", None) is None or getattr(translator, "launch", None) is None:
            from .translate.models import make_translator, wanted_name

            translator = make_translator(settings, wanted_name(settings.translator_model, settings.target_language))
        model = getattr(translator, "model", "")
        return model, translator.gpu_share(model)
    except (OSError, AttributeError, ValueError, TypeError):
        return model, None


def _translator_device(settings: Any, translator: Any, gpu: str) -> StageDevice:
    """Where the translation engine serves the translator's model (*translator*, the window's; one is made for the
    settings when None or not the engine's - nothing is started for it): all of it on the GPU or all on the processor
    (`Engine.setup`); a GPU the engine could not use this session, the processor and the note why
    (`gpu_unusable_note`); not served now, said in the note."""
    model, share = _served_share(settings, translator)
    names = (translator_name(model),) if model else ()
    note = gpu_unusable_note()
    if share is None:
        return StageDevice("translate", "cpu" if note else "", names, note=note or _("Not loaded now"))
    if share >= 0.995:
        return StageDevice("translate", "gpu", names, gpu)
    return StageDevice("translate", "cpu", names, note=note)


# ------------------------------------------------------------------ the translation program (the System page's group)
# its words; the 16 languages: `locales/features/engine_facts.py` (DRIVER_ADVICE: `locales/features/gpu_driver.py`,
# the dialog's own)
ENGINE_GROUP = "Translation program"
ENGINE_LABELS = {"program": "Program", "release": "Release", "card": "Graphics card", "driver": "Graphics driver",
                 "backend": "GPU support", "session": "This session"}
PROGRAM_FOUND, PROGRAM_MISSING = "Installed", "Missing"
RELEASE_TEXT = "installed {installed}, expected {expected}"
RELEASE_OTHER = "Not the release this version of TASlation expects."
UNKNOWN = "unknown"
CARD_TEXT = "{name}, {memory} GB"
NO_NVIDIA = "No NVIDIA GPU found"
BACKEND_CUDA, BACKEND_FOUND, BACKEND_MISSING = "Present (CUDA {version})", "Present", "Not installed"
BACKEND_VULKAN = "Present (Vulkan)"
ON_GPU, ON_PROCESSOR, NOT_STARTED = "On the GPU", "On the processor", "Not started yet"
# where the settings file's ``translator_device`` put the translation ("cpu" the processor, "gpu" the GPU): the file's
# key named, as the OCR readers' row names ``ocr_runs_on`` (`OCR_NOTES`; no dialog offers either)
SET_TEXT = "As set in translator_device"
UNUSABLE_TEXT = "The graphics card could not be used: {reason}"
# the advice for the driver's matter (`driver_advice`): the CUDA build's (an NVIDIA card) and the Vulkan build's (a
# card of any maker), the dialog's own words (`ui.dialogs.gpu_driver`)
DRIVER_ADVICE = ("Update the NVIDIA graphics driver, with the NVIDIA app or from NVIDIA's driver download page, then "
                 "start TASlation again.")
DRIVER_ADVICE_ANY = ("Update the graphics driver of your graphics card from the card's maker, then start TASlation "
                     "again.")
# under the System page's list where the program is the Vulkan build: the list's first note speaks of CUDA alone
VULKAN_NOTE = "The translation program uses the GPU through Vulkan, which is not limited to NVIDIA."
VARIANT_NAMES = {"cuda": "CUDA", "cpu": "CPU", "vulkan": "Vulkan",  # the installer's variants, as the page names them
                 "metal": "Metal"}  # (the build for Apple silicon, the pin's macos-arm64 "cpu": named by what it is)
# why the translation runs on the processor this session, and WHY_BY_SETTING too where the file put it on the GPU
# (`EngineFacts.why`)
WHY_NO_GPU, WHY_BY_SETTING, WHY_SHORT, WHY_GPU_UNUSABLE = "no_gpu", "set", "short", "unusable"


@dataclass(frozen=True)
class EngineFacts:
    """What the System page says of the translation program (`engine_facts`, `engine_rows`), each read from a file or
    a value already held - nothing is started, run or asked over the network for it: the program (*program*, its path;
    "" missing), the release the installer wrote into its folder and its variant (*installed*, *variant*: the
    release's tag, "cuda"; "" not known), the release this version of TASlation names (*expected*), the GPU's name and
    memory (*gpu*, *gpu_mib*: NVML; "" and 0 without an NVIDIA GPU), the graphics driver's version (*driver*: NVML,
    read once a session; "" not known), the program's GPU part (*backend*: ``ggml-cuda.dll`` or ``ggml-vulkan.dll``
    beside it, *kind* "cuda" or "vulkan": `llama_server.engine_kind`) and the CUDA major version it was built for
    (*cuda*: `llama_server.backend_cuda`; "" not known or not a CUDA build), and where it translates this session
    (*state*: "gpu", "processor", "" not started yet; *why*, for the processor: `WHY_NO_GPU`, `WHY_BY_SETTING`,
    `WHY_SHORT`, `WHY_GPU_UNUSABLE` or "", for the GPU: `WHY_BY_SETTING` where ``translator_device`` "gpu" put it
    there, else ""; *reason*: the engine's reason the GPU could not be used,
    `llama_server.gpu_unusable`). *apple*: the GPU is Apple silicon's (`applegpu`: *gpu* its name as Metal says it, no
    memory of its own and no driver of its own - macOS's - to name)."""

    program: str = ""
    installed: str = ""
    variant: str = ""
    expected: str = ""
    gpu: str = ""
    gpu_mib: int = 0
    driver: str = ""
    backend: bool = False
    cuda: str = ""
    state: str = ""
    why: str = ""
    reason: str = ""
    kind: str = ""
    apple: bool = False

    @property
    def driver_fault(self) -> bool:
        """Whether the GPU could not be used for a matter of the graphics driver (`llama_server.driver_fault`)."""
        from .llama_server import driver_fault

        return self.why == WHY_GPU_UNUSABLE and driver_fault(self.reason)


def driver_advice(reason: str | None) -> str:
    """The advice for a GPU that could not be used for the graphics driver's matter (`llama_server.driver_fault_kind`
    of *reason*), as an English key: `DRIVER_ADVICE` for the CUDA build's words (an NVIDIA card), `DRIVER_ADVICE_ANY`
    for the Vulkan build's (a card of any maker); "" for any other reason."""
    from .llama_server import KIND_CUDA, KIND_VULKAN, driver_fault_kind

    return {KIND_CUDA: DRIVER_ADVICE, KIND_VULKAN: DRIVER_ADVICE_ANY}.get(driver_fault_kind(reason), "")


def engine_facts(settings: Any, translator: Any = None, gpu: str | None = None, gpu_mib: int | None = None,
                 driver: str | None = None) -> EngineFacts:
    """The translation program's facts for *settings* (`EngineFacts`): the program where the window and doctor look
    for it (`llama_server.find_engine`: the app's engine folder, or ``engine_path``), the installer's stamp beside it
    and the pin file of the app's folder, its backend and the CUDA libraries beside that, the GPU's name and memory and
    the driver's version (NVML, as `gpu_name` and `nvml_memory_mib`; *gpu*, *gpu_mib*, *driver* stand in for them), and
    where *translator* (the window's: `_served_share`) is served now and why there. Files and values already held only:
    nothing is started or run for it."""
    from . import applegpu, llama_server
    from .config import REPO_DIR
    from .ocr import place

    exe = llama_server.find_engine(REPO_DIR, getattr(settings, "engine_path", "") or None)
    installed, variant = llama_server.installed_release(exe, REPO_DIR)
    kind = llama_server.engine_kind(exe)
    backend = llama_server.find_backend(exe) if kind == llama_server.KIND_CUDA else None
    name = gpu_name() if gpu is None else gpu
    mib = nvml_memory_mib() if gpu_mib is None else gpu_mib
    apple = bool(name) and applegpu.name() == name  # (Apple silicon's GPU, by the name Metal gave: `gpu_name`)
    version = (nvml_driver_version() if (name or mib) and not apple else "") if driver is None else driver
    reason = llama_server.gpu_unusable() or ""
    _model, share = _served_share(settings, translator)
    state, why = "", ""
    if reason:
        state, why = "processor", WHY_GPU_UNUSABLE
    elif share is not None and share >= 0.995:
        state = "gpu"
        if place.translator_device(settings) == "gpu":
            why = WHY_BY_SETTING
    elif share is not None:
        state = "processor"
        plan = place.session()
        if place.translator_device(settings) == "cpu":
            why = WHY_BY_SETTING
        elif plan is not None and place.TRANSLATOR in plan.cpu:
            why = WHY_SHORT
        elif not (name or mib) and kind != llama_server.KIND_VULKAN:  # (the Vulkan build needs no NVIDIA GPU)
            why = WHY_NO_GPU
    return EngineFacts(str(exe or ""), installed, variant, llama_server.pinned_release(REPO_DIR), name, int(mib or 0),
                       version, bool(kind), llama_server.backend_cuda(backend), state, why, reason, kind, apple)


def memory_gb(mib: int) -> str:
    """*mib* of video memory as the page says it: GB to one decimal, a whole number without it ("6", "5.8")."""
    return f"{round(int(mib) / 1024, 1):g}"


def engine_rows(facts: EngineFacts) -> list[tuple[str, str, str]]:
    """The translation program's rows of the System page, in the window's language: (what, what it is, a note in grey
    or ""), in this order - the program (installed or missing), its release against the one this version names (the
    note when they differ), the graphics card (name and memory, or none found), the graphics driver's version (with an
    NVIDIA GPU), the program's GPU support (with the program: present, for which CUDA when its libraries say, Vulkan
    for the Vulkan build, or not installed), and where it translates this session with why (the GPU: the setting where
    it put it there; the processor: no NVIDIA GPU, the setting, the GPU's memory, or the graphics card that could not
    be used with the engine's reason - and,
    where that is the driver's matter, its advice, `driver_advice`). Facts only: the advice comes only with a GPU that
    could not be used. On a Mac with Apple silicon (*apple*): the graphics card is its GPU by name alone, no driver row,
    the Metal build's release named "Metal"."""
    label = {key: _(text) for key, text in ENGINE_LABELS.items()}
    rows = [(label["program"], _(PROGRAM_FOUND) if facts.program else _(PROGRAM_MISSING), "")]
    installed = facts.installed or _(UNKNOWN)
    if facts.installed and facts.variant:
        variant = "metal" if facts.kind == "metal" else facts.variant  # (the macos-arm64 build: its GPU part says it)
        installed += f" ({VARIANT_NAMES.get(variant, variant)})"
    other = bool(facts.installed and facts.expected and facts.installed != facts.expected)
    rows.append((label["release"], _(RELEASE_TEXT).format(installed=installed, expected=facts.expected or _(UNKNOWN)),
                 _(RELEASE_OTHER) if other else ""))
    nvidia = bool(facts.gpu or facts.gpu_mib) and not facts.apple
    if facts.apple:  # (Apple silicon's GPU by its name: its memory is the computer's, its driver macOS's)
        card = facts.gpu
    elif not nvidia:
        card = _(NO_NVIDIA)
    elif facts.gpu_mib:
        card = _(CARD_TEXT).format(name=facts.gpu or "NVIDIA", memory=memory_gb(facts.gpu_mib))
    else:
        card = facts.gpu
    rows.append((label["card"], card, ""))
    if nvidia:
        rows.append((label["driver"], facts.driver or _(UNKNOWN), ""))
    if facts.program:
        if not facts.backend:
            backend = _(BACKEND_MISSING)
        elif facts.kind == "vulkan":
            backend = _(BACKEND_VULKAN)
        else:
            backend = _(BACKEND_CUDA).format(version=facts.cuda) if facts.cuda else _(BACKEND_FOUND)
        rows.append((label["backend"], backend, ""))
    if facts.state == "gpu":
        rows.append((label["session"], _(ON_GPU), _(SET_TEXT) if facts.why == WHY_BY_SETTING else ""))
    elif facts.state == "processor":
        notes = {WHY_NO_GPU: NO_NVIDIA, WHY_BY_SETTING: SET_TEXT, WHY_SHORT: OCR_NOTES["processor"]}
        why = _(notes[facts.why]) if facts.why in notes else ""
        if facts.why == WHY_GPU_UNUSABLE:
            why = _(UNUSABLE_TEXT).format(reason=facts.reason)
            if facts.driver_fault:
                why += "\n" + _(driver_advice(facts.reason))
        rows.append((label["session"], _(ON_PROCESSOR), why))
    else:
        rows.append((label["session"], _(NOT_STARTED), ""))
    return rows


def seconds_text(seconds: float | None) -> str:
    """Seconds a page as the doctor's lines show them ("0.4 s", "12 s"), "-" for none."""
    if seconds is None:
        return "-"
    return _("{seconds} s").format(seconds=f"{seconds:.1f}" if seconds < 10 else f"{seconds:.0f}")


def lines(settings: Any, times: StageTimes | None = None, translator: Any = None, **known: Any) -> list[str]:
    """What `taslation doctor` prints: a line per stage, where it runs, what runs there (and the note) and the seconds
    a page; then what the judgement found short and sent to the processor, when it did (`plan_text`)."""
    times = times if times is not None else StageTimes.load(settings.state_dir)
    seconds = times.per_page()
    out = []
    for row in stage_devices(settings, translator, **known):
        took = seconds.get(row.stage)
        timing = f"{seconds_text(took)} a page" if took is not None else "not timed yet"
        what = ", ".join(row.models) + (f"; {row.note}" if row.note else "")
        out.append(f"  {_(STAGE_NAMES[row.stage])}: {row.where()} ({what}); {timing}")
    out += [f"  {line}" for line in plan_text().splitlines()]
    out.append(f"  (seconds a page: the mean of the last {len(times)} page(s) lettered)" if len(times)
               else "  (seconds a page: none yet; they are kept when TASlation closes after translating pages)")
    return out
