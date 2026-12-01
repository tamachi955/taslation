"""What each stage of a page runs on - detection, OCR, the translator and the erase - "GPU (its name)" or "CPU", the
models that run there by their public names (`StageDevice.models`, with a short note where there is something to say),
and how many seconds a page took there on the last pages lettered (`StageTimes`: numbers alone, kept in
``<state dir>/timings.json`` when the window closes). Tools > System... shows where and what
(`ui.dialogs.system_page`), `taslation doctor` prints all of it (`lines`), and Copy a report gives the seconds
(``stage_seconds``, `ui.report`).

Only CUDA counts as a GPU here. Nothing is started or loaded to find out: torch's CUDA is asked for the GPU's name
only once it is in use (asking first would take video memory the translator needs), else NVIDIA's driver library
(NVML, ``nvml.dll`` in System32, by its full path) is asked for it; the translation engine is not asked at all - what
it serves, and where, is what it was started with (`llama_server.Engine.setup`). Where the stages run:

* detection: the classical detectors on the CPU; with the layout model in use (`detect_model`, installed) the model
  runs on the GPU where torch has CUDA and the judgement at the start put it there (`ocr.place.on_gpu`), else on the
  CPU;
* OCR: where the readers are (`ocr.Readers.placement`: charspot and nar where the judgement at the start put them,
  and why; `ocr.Readers.cpt_placement`: CPT, a part of its own there), each reader named with where it reads when
  any of them is on the GPU; without loaded readers (``taslation doctor``), where the session's plan puts them
  (`ocr.place.readers_placement`, `ocr.place.cpt_placement`, which ask NVML, as above, for a plan not made yet);
* translation: the engine's model all on the GPU or all on the CPU while it is served (`ChatTranslator.gpu_share`),
  by the name the reader knows it by (`translate.models.TranslatorModel.display_name`); a GPU the engine could not use
  this session (`llama_server.gpu_unusable`), on the CPU with the note why (`gpu_unusable_note`, also while none is
  served);
* erasing: the paper fill and the tone fill (`artwork.fill_tone`) on the CPU; LaMa on the art where `art_erase` runs
  it on this computer and it is installed (`artwork.available`: "auto" only where torch has CUDA, "lama" on the CPU
  too), on the GPU where torch has CUDA and the judgement at the start put it there. What the start found short, and
  what it sent to the processor, is `plan_text`."""

from __future__ import annotations

import ctypes
import json
import os
import sys
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

from .atomic import write_atomic
from .config import LAYOUT_MODEL, OCR_CHARSPOT, OCR_CPT, OCR_MODELS, OCR_SECOND_READERS
from .i18n import _

STAGES = ("detect", "ocr", "translate", "erase")
STAGE_LAPS = {"detect": ("detect",), "ocr": ("ocr",), "translate": ("translate",), "erase": ("render",)}  # the
# pipeline's laps (`pipeline._Timer`) a stage's seconds come from; the erase is timed with the lettering
STAGE_NAMES = {"detect": "Finding the text", "ocr": "Reading the text (OCR)", "translate": "Translating",
               "erase": "Erasing and lettering"}
KEEP_PAGES = 20  # the pages the seconds are the mean of
TIMINGS_FILE = "timings.json"
LAMA_NAME = "LaMa"  # the inpainting model's public name (`config.LAMA_MODEL`: its weights' folder is "lama-manga")


@dataclass
class StageDevice:
    """Where one stage runs: *device* "gpu", "cpu", "both" (a model partly in video memory, *share* on the GPU) or
    "" (not known now: *note* says why); *gpu* the GPU's name when known; *models* what runs there, a line each (a
    model's public name, or the program's own work in the window's language); *note* a short line under them in the
    window's language, "" where there is nothing to say."""

    stage: str
    device: str
    models: tuple[str, ...] = ()
    gpu: str = ""
    share: float | None = None
    note: str = ""

    def where(self) -> str:
        """Where it runs, in the window's language: "GPU (NVIDIA ...)", "CPU", "GPU and CPU (60 % on the GPU)"; "-"
        where it is not known now."""
        if self.device == "gpu":
            return _("GPU ({name})").format(name=self.gpu) if self.gpu else _("GPU")
        if self.device == "cpu":
            return _("CPU")
        if self.device == "both":
            return _("GPU and CPU ({percent} % on the GPU)").format(percent=round(100 * (self.share or 0)))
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
    """Whether torch has CUDA (torch is imported when it is not yet: `taslation doctor`; the window has it)."""
    try:
        import torch

        return bool(torch.cuda.is_available())
    except Exception:  # noqa: BLE001 - no torch, or a broken CUDA: no GPU here
        return False


def gpu_name() -> str:
    """The first CUDA GPU's name: from torch where CUDA is in use already, else from NVML; "" when not known."""
    torch = sys.modules.get("torch")
    if torch is not None:
        try:
            if torch.cuda.is_initialized():
                return str(torch.cuda.get_device_name(0))
        except Exception:  # noqa: BLE001
            pass
    return nvml_name()


def nvml_name() -> str:
    """The first GPU's name as NVIDIA's driver library says it (Windows: ``System32\\nvml.dll`` by its full path,
    nothing else is loaded), "" when there is none."""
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


def _nvml_first(ask: Any) -> bool:
    """*ask* (nvml, the first GPU's handle) -> whether it answered, run with NVML open; False without NVML or a GPU."""
    if sys.platform != "win32":
        return False
    path = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "nvml.dll"
    if not path.is_file():
        return False
    try:
        nvml = ctypes.WinDLL(str(path))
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
    where *ocr* (the window's readers) is (`ocr_device`)."""
    from .detect import layout
    from .render import artwork

    from .ocr import place

    cuda = artwork.has_cuda() if cuda is None else cuda
    if cuda:
        place.plan_for(settings)  # (the session's plan; a command's, ``taslation doctor``'s, made now as it would be)
    name = (gpu_name() if cuda else "") if gpu is None else gpu
    models_dir = settings.models_dir
    detect_model = getattr(settings, "detect_model", "auto")
    art_erase = getattr(settings, "art_erase", "auto")
    lama = getattr(settings, "erase_mode", "fill") == "fill" and artwork.available(models_dir, art_erase, cuda=cuda)
    model = (detect_model == "on" or (detect_model == "auto" and lama)) and layout.available(models_dir)
    layout_gpu = bool(cuda and model and place.on_gpu(place.LAYOUT))  # (the session's plan: `ocr.place`)
    lama_gpu = bool(cuda and lama and place.on_gpu(place.LAMA))
    classical = _("The classical detectors")
    out = [StageDevice("detect", "gpu" if layout_gpu else "cpu",
                       (LAYOUT_MODEL.dirname, classical) if model else (classical,), name if layout_gpu else ""),
           ocr_device(settings, ocr, cuda, name)]
    out.append(_translator_device(settings, translator, name))
    fill = _("The paper fill")
    out.append(StageDevice("erase", "gpu" if lama_gpu else "cpu", (LAMA_NAME, fill) if lama else (fill,),
                           name if lama_gpu else ""))
    return out


OCR_NOTES = {  # the short note under the OCR readers, by why they are where they are (`ocr.place.Placement.why`;
    # none where the GPU had room, or there is none); the 16 languages: `locales/features/ocr_on_gpu.py`
    "processor": "The GPU's memory is too small for all of TASlation's parts",
    "unknown": "The room on the GPU is not known",
    "failed": "On the CPU since the GPU failed ({error})",
    "set": "As set in ocr_runs_on",
}
# the parts of `ocr.place` by name (the note under the System page's list, `plan_text`, and the start's dialog,
# `ui.dialogs.gpu_short`), and that note's lines; the 16 languages: `locales/features/gpu_start.py`
PART_NAMES = {"readers": "the OCR readers", "lama": "the erase model on the art (LaMa)",
              "layout": "the layout model", "translator": "the translation model"}
# the parts named by a model's public name, the same in every language: CPT alone (`ocr.place.CPT`; with the readers
# among the parts named, "the OCR readers" says all three: CPT goes to the processor before them)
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
    parts = list(parts)
    named = [_(PART_NAMES[p]) if p in PART_NAMES else PART_MODELS[p] for p in parts
             if p in PART_NAMES or (p in PART_MODELS and "readers" not in parts)]
    return _(", ").join(named)


def plan_text() -> str:
    """The note on the session's GPU plan (`ocr.place.session`), in the window's language: how much the start was short
    by and what went to the processor for it, or that the settings fixed it; what failed on the GPU since (the net);
    "" when the start had room and nothing failed, or no plan was made."""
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
    failed = [p for p in place.TO_PROCESSOR if place.failure(p) or (p == place.TRANSLATOR and gpu_unusable())]
    if failed:
        lines.append(_(PLAN_FAILED).format(parts=parts_text(failed)))
    return "\n".join(lines)


def ocr_readers(ocr: Any, settings: Any) -> tuple[str, ...]:
    """The OCR readers that read, by their public names: the three, or charspot alone where a second one is missing
    (*ocr*'s ``missing``, the window's `Readers`; without readers, the models folder of *settings*)."""
    missing = getattr(ocr, "missing", None)
    if missing is None:
        try:
            missing = [m.dirname for m in OCR_SECOND_READERS if m.missing(Path(settings.models_dir))]
        except (OSError, AttributeError, TypeError):
            missing = []
    return (OCR_CHARSPOT.dirname,) if missing else tuple(m.dirname for m in OCR_MODELS)


def ocr_device(settings: Any, ocr: Any, cuda: bool, gpu: str) -> StageDevice:
    """Where the OCR readers run: where *ocr* (the window's `Readers`) has them (its ``placement`` for charspot and
    nar, its ``cpt_placement`` for CPT); without readers that decide, where the session's plan puts them with
    *settings* (`ocr.place.readers_placement`, `ocr.place.cpt_placement`, *cuda* as known; a command that has none
    makes it). Each reader is named (`ocr_readers`), with where it reads when any of them is on the GPU; the note says
    why they are where they are (`OCR_NOTES`): charspot's and nar's why, else CPT's (on the processor while the other
    two are on the GPU: the start was short with it there, it failed there, ...)."""
    from .ocr import place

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
    cpt = where("cpt_placement", place.cpt_placement) if OCR_CPT.dirname in names else placement
    cpt_gpu = cpt.device == "gpu"
    if on_gpu or cpt_gpu:
        names = tuple(f"{n} ({_('GPU') if (cpt_gpu if n == OCR_CPT.dirname else on_gpu) else _('CPU')})"
                      for n in names)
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


def _translator_device(settings: Any, translator: Any, gpu: str) -> StageDevice:
    """Where the translation engine serves the translator's model (*translator*, the window's; one is made for the
    settings when None or not the engine's - nothing is started for it): all of it on the GPU or all on the processor
    (`Engine.setup`); a GPU the engine could not use this session, the processor and the note why
    (`gpu_unusable_note`); not served now, said in the note."""
    model = ""
    try:
        if getattr(translator, "engine", None) is None or getattr(translator, "launch", None) is None:
            from .translate.models import make_translator, wanted_name

            translator = make_translator(settings, wanted_name(settings.translator_model, settings.target_language))
        model = getattr(translator, "model", "")
        share = translator.gpu_share(model)
    except (OSError, AttributeError, ValueError, TypeError):
        share = None
    names = (translator_name(model),) if model else ()
    note = gpu_unusable_note()
    if share is None:
        return StageDevice("translate", "cpu" if note else "", names, note=note or _("Not loaded now"))
    if share >= 0.995:
        return StageDevice("translate", "gpu", names, gpu)
    return StageDevice("translate", "cpu", names, note=note)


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
