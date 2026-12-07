"""Which accelerator the page's torch models run on this session - the one place that says it: CUDA (an NVIDIA GPU,
torch's CUDA build: everything as it always was), the Intel GPU (torch's XPU build, which the installer offers as an
EXPERIMENTAL choice on a computer with an Intel Arc GPU and no NVIDIA GPU), the AMD GPU (AMD's ROCm build of torch,
offered the same way on a computer with an AMD GPU of the installer's table and no NVIDIA GPU) or none (the processor).
The project could test neither experimental GPU on one. `xpu` answers whether it is the Intel GPU, `amd` whether it is
the AMD GPU, `gpu_device` names torch's device for "the GPU" where the session's plan puts a part there ("xpu" or
"cuda": AMD's build answers as "cuda").

Only the models torch runs are concerned: the OCR readers charspot, nar and CPT (`ocr.readers`), the layout model
(`detect.layout`) and LaMa (`render.artwork`). The translation program chooses its own device (its Vulkan build uses an
Intel or AMD GPU without torch: `llama_server`), and nothing here changes it.

THE INTEL GPU (`xpu`), asked once a session, the first time an answer is needed (`artwork.has_cuda`, which counts it as
the GPU torch has; the start's judgement, `ocr.place.card_total`), and kept:

* the setting ``intel_gpu`` allows it (`use`, at the start: "auto", the default; "off" keeps the processor without a
  reinstall);
* the installed torch is PyTorch's XPU build ("+xpu" in its version, read from its package's files: `xpu_build` - torch
  is not imported for it, so a computer with any other build never imports torch for this question);
* ``torch.xpu.is_available()``, and torch has no CUDA (an NVIDIA GPU comes first: a build has one or the other, but the
  question is asked in that order);
* the GPU says its name and its memory in all (``torch.xpu.get_device_properties(0)``: ``name``, ``total_memory`` in
  bytes - this starts torch's XPU runtime, as the first model put there would); a memory of 0, or properties that
  cannot be read: not used;
* one small sum computed there comes back right, so that a runtime or driver that cannot compute is found before any
  model is put there (the installer checks the same after the build's install).

THE AMD GPU (`amd`), asked and kept the same way (`devices.cuda_available`, which `artwork.has_cuda` asks first; the
start's judgement), by the same steps with AMD's build: the setting ``amd_gpu`` (`use`); the installed torch is AMD's
ROCm build ("+rocm" in its version, from its package's files: `rocm_build`, read once a process); torch's CUDA finds a
GPU (``torch.cuda.is_available()``) that says its name and memory (``torch.cuda.get_device_properties(0)``) and computes
the start's sum on "cuda". How AMD's build for Windows presents itself could not be seen here: torch's own source (its
``version.hip`` and ``version.rocm``, the ROCm notes of ``torch/cuda``, the ``_rocm_init`` of ROCm's runtime wheels in
``torch/__init__.py``) has a ROCm build answer through ``torch.cuda`` with the device "cuda", and that is what is asked;
a build that answers otherwise finds no GPU there, or fails the sum, and the processor reads, as without it.

Because AMD's build answers through ``torch.cuda``, that answer alone would put the page's models on the AMD GPU
whatever the setting or the start's sum said: so with AMD's build installed every "may torch's CUDA be used" goes
through here (`cuda`, and `devices.cuda_available` with it), and is `amd`'s answer; with any other build it is
``torch.cuda.is_available()`` as it always was. The name `devices.gpu_name` gives the translation program's rows is
NVML's alone with AMD's build (`rocm_build`): the AMD GPU is not the NVIDIA GPU those rows speak of.

Any of it failing, or any exception: the processor for the whole session, said once in the log with the reason -
exactly the path of a computer without a GPU. With an experimental GPU in use (`in_use`, `kind`), the start's judgement
(`ocr.place`) reads its memory in all (`total_mib`) as the card's capacity, as it reads an NVIDIA GPU's through NVML,
and what does not fit goes to the processor unasked (the start's box on an NVIDIA GPU's memory, `ui.dialogs.gpu_short`,
never comes for it); the translation model is counted there, its Vulkan build computing on the same card, but never
moved for the room. A model that fails on an experimental GPU - its copy there, its load or any run, whatever the
exception (`on_experimental`) - goes on on the processor for the rest of the session through the same net as on CUDA
(`ocr.place.failed`), and `failed` writes the error's text into the log once a part, for the person who reports it. On
CUDA those nets catch what they always caught.

What CUDA has and the experimental GPUs do not get: the readers' CUDA graphs (`ocr.graphs`, CUDA only and never with
AMD's build; not counted in the readers' need there: `ocr.place.readers_graphs`), the card kept ready between pages and
woken at a turn (`gpuwake`: only with the layout model on NVIDIA's CUDA) and the GPU's shorter page budget
(`budget.gpu_up`: a page has the processor's). The models compute in fp32 there as on CUDA (none uses autocast or half
floats); torch's cached memory on the card is given back as on CUDA (`empty_cache`, `give_back_idle` on the Intel GPU;
torch's CUDA calls themselves on the AMD GPU). Nothing here sends anything anywhere."""

from __future__ import annotations

import logging
import sys
import threading
from typing import Any

LOG = logging.getLogger(__name__)

CUDA, XPU, ROCM = "cuda", "xpu", "rocm"
SETTING_VALUES = ("auto", "off")  # ``intel_gpu`` and ``amd_gpu``
MiB = 1024 * 1024
PROBE = 8  # the start's sum on an experimental GPU: this many ones, each plus one
ERROR_CHARS = 300  # of a failure's text in the log
GPU_WORDS = {XPU: "the Intel GPU", ROCM: "the AMD GPU"}  # (the log's words for each)

_lock = threading.Lock()
_allowed = {XPU: True, ROCM: True}  # (`use`: the settings ``intel_gpu`` and ``amd_gpu``)
_answers: dict[str, bool] = {}  # `xpu`'s and `amd`'s answers, once asked
_kind = ""  # the experimental GPU in use: XPU, ROCM, or "" (none)
_name = ""
_total_mib = 0
_rocm: bool | None = None  # `rocm_build`'s answer, once read
_said: set[str] = set()  # the parts whose failure on an experimental GPU the log has (`failed`)


def use(settings: Any) -> None:
    """The settings ``intel_gpu`` and ``amd_gpu`` of *settings* in force (the start of the window and of a command,
    `cli.main`, before anything asks): "off" keeps the page's models on the processor where torch is that GPU's build.
    A change later counts from the next start, as the session's answer is kept."""
    intel = str(getattr(settings, "intel_gpu", "auto") or "auto").strip().lower()
    amd_setting = str(getattr(settings, "amd_gpu", "auto") or "auto").strip().lower()
    with _lock:
        _allowed[XPU] = intel != "off"
        _allowed[ROCM] = amd_setting != "off"


def xpu_build() -> bool:
    """Whether the installed torch is PyTorch's XPU build: "+xpu" in the version its package's files say (nothing is
    imported for it); False where torch is not installed or does not say."""
    try:
        from importlib.metadata import version

        return "+xpu" in version("torch")
    except Exception:  # noqa: BLE001 - no torch, or a package that does not say: not the XPU build
        return False


def rocm_build() -> bool:
    """Whether the installed torch is AMD's ROCm build: "+rocm" in the version its package's files say (AMD's index
    names its wheels so: torch-2.11.0+rocm7.13.0-...; nothing is imported for it), read once a process and kept (`cuda`
    asks it wherever a model may go to the GPU: some 3 ms a read); False where torch is not installed or does not
    say."""
    global _rocm
    if _rocm is None:
        try:
            from importlib.metadata import version

            _rocm = "+rocm" in version("torch")
        except Exception:  # noqa: BLE001 - no torch, or a package that does not say: not AMD's build
            _rocm = False
    return _rocm


def xpu() -> bool:
    """Whether the page's torch models may run on the Intel GPU this session (the module's docstring: asked once, and
    kept). Never raises."""
    with _lock:
        if XPU not in _answers:
            _answers[XPU] = _ask_xpu()
        return _answers[XPU]


def amd() -> bool:
    """Whether the page's torch models may run on the AMD GPU this session, on torch's device "cuda" (the module's
    docstring: asked once, and kept). Never raises."""
    with _lock:
        if ROCM not in _answers:
            _answers[ROCM] = _ask_amd()
        return _answers[ROCM]


def experimental() -> bool:
    """Whether the page's torch models may run on an experimental GPU this session, the Intel GPU or the AMD GPU (each
    asked as `xpu` and `amd` ask it: nothing more than a read of torch's version where its build is not installed)."""
    return xpu() or amd()


def cuda() -> bool:
    """Whether the page's models may use torch's device "cuda" this session: with AMD's ROCm build installed
    (`rocm_build`), which answers through torch's CUDA, `amd`'s answer - the setting, the GPU's name and memory and the
    start's sum, so that ``amd_gpu`` "off" or a GPU that failed them keeps them on the processor; with any other build
    ``torch.cuda.is_available()``, asked as it always was. Torch is imported for it."""
    if rocm_build():
        return amd()
    import torch

    return bool(torch.cuda.is_available())


def _ask_xpu() -> bool:
    """`xpu`'s answer, found now (under `_lock`)."""
    global _kind, _name, _total_mib
    if not _allowed[XPU]:
        if xpu_build():
            LOG.info("the Intel GPU (experimental) is not used: intel_gpu is \"off\"; the processor")
        return False
    if not xpu_build():
        return False  # (the ordinary case: nothing said)
    name = ""
    try:
        import torch

        found = getattr(torch, "xpu", None)
        if found is None or not found.is_available():
            LOG.info("the Intel GPU (experimental): torch's XPU build finds none; the processor")
            return False
        if torch.cuda.is_available():
            LOG.info("the Intel GPU (experimental) is not used: torch has CUDA")
            return False
        props = found.get_device_properties(0)
        name = str(getattr(props, "name", "") or "").strip()
        total = int(getattr(props, "total_memory", 0) or 0) // MiB
        if total <= 0:
            LOG.warning("the Intel GPU (experimental) %s does not say its memory: the processor this session",
                        name or "?")
            return False
        _probe(torch)
    except Exception as e:  # noqa: BLE001 - a runtime or driver that does not work: the processor, as without it
        LOG.warning("the Intel GPU (experimental) %s could not be used (%s: %s): the processor this session",
                    name or "?", type(e).__name__, _text(e))
        return False
    _kind, _name, _total_mib = XPU, name or "Intel GPU", total
    LOG.info("the Intel GPU (experimental): %s, %d MiB in all, torch %s (XPU %s); the page's models may run there",
             _name, _total_mib, getattr(torch, "__version__", "?"), getattr(torch.version, "xpu", None) or "?")
    return True


def _ask_amd() -> bool:
    """`amd`'s answer, found now (under `_lock`)."""
    global _kind, _name, _total_mib
    if not _allowed[ROCM]:
        if rocm_build():
            LOG.info("the AMD GPU (experimental) is not used: amd_gpu is \"off\"; the processor")
        return False
    if not rocm_build():
        return False  # (the ordinary case: nothing said)
    if _kind:  # (the Intel GPU in use: a torch is one build or the other)
        return False
    name = ""
    try:
        import torch

        if not torch.cuda.is_available():
            LOG.info("the AMD GPU (experimental): AMD's ROCm build of torch finds none through torch.cuda; the "
                     "processor")
            return False
        props = torch.cuda.get_device_properties(0)
        name = str(getattr(props, "name", "") or "").strip()
        arch = str(getattr(props, "gcnArchName", "") or "").strip()  # (the GPU's own family, as ROCm names it)
        total = int(getattr(props, "total_memory", 0) or 0) // MiB
        if total <= 0:
            LOG.warning("the AMD GPU (experimental) %s does not say its memory: the processor this session",
                        name or "?")
            return False
        _probe(torch, CUDA)
    except Exception as e:  # noqa: BLE001 - a runtime or driver that does not work: the processor, as without it
        LOG.warning("the AMD GPU (experimental) %s could not be used (%s: %s): the processor this session",
                    name or "?", type(e).__name__, _text(e))
        return False
    _kind, _name, _total_mib = ROCM, name or "AMD GPU", total
    LOG.info("the AMD GPU (experimental): %s (%s), %d MiB in all, torch %s (ROCm %s); the page's models may run there",
             _name, arch or "?", _total_mib, getattr(torch, "__version__", "?"), _rocm_version(torch))
    return True


def _rocm_version(torch: Any) -> str:
    """The ROCm (HIP) version *torch* was built with, as it says it, "?" where it does not."""
    said = getattr(torch, "version", None)
    return str(getattr(said, "hip", None) or getattr(said, "rocm", None) or "?")


def _probe(torch: Any, device: str = XPU) -> None:
    """One small sum computed on the experimental GPU's *device* and checked (as install.ps1's Test-TorchXpu and
    Test-TorchRocm do); raises where it cannot be computed or does not come back right."""
    value = (torch.ones(PROBE, device=device) + 1).sum().item()
    if int(round(float(value))) != 2 * PROBE:
        raise RuntimeError(f"the start's sum came back as {value}, not {2 * PROBE}")


def in_use() -> bool:
    """Whether an experimental GPU (`kind`) is in use, as `xpu` or `amd` answered, without asking: False before they
    were asked (nothing is imported or started for it)."""
    return bool(_kind)


def kind() -> str:
    """The experimental GPU in use, without asking: `XPU`, `ROCM`, or "" (none, or not asked yet)."""
    return _kind


def name() -> str:
    """The experimental GPU's name as torch says it while it is in use (`in_use`), else ""."""
    return _name if _kind else ""


def total_mib() -> int:
    """The experimental GPU's memory in all, in MiB, while it is in use (`in_use`), else 0: the capacity the start's
    judgement reads (`ocr.place.card_total`)."""
    return _total_mib if _kind else 0


def gpu_device() -> str:
    """Torch's device for "the GPU" where the session's plan puts a part there: "xpu" on the Intel GPU (`xpu`), else
    "cuda" (as it always was; AMD's build answers as "cuda" too)."""
    return XPU if xpu() else CUDA


def is_xpu(device: Any) -> bool:
    """Whether *device* (torch's device, or its name) is the Intel GPU's."""
    return str(device).startswith(XPU)


def on_experimental(device: Any) -> bool:
    """Whether *device* (torch's device, or its name) is an experimental GPU's, whose nets take any failure there to
    the processor: the Intel GPU's "xpu", or "cuda" while the AMD GPU is in use (`kind`: its ROCm build answers as
    "cuda"). "cuda" otherwise is CUDA's, whose nets are as they always were."""
    text = str(device)
    return text.startswith(XPU) or (_kind == ROCM and text.startswith(CUDA))


def failed(part: str, error: BaseException) -> None:
    """*part*'s work failed on the experimental GPU with *error*: its type and text in the log, once a part (the net
    that takes it to the processor is the caller's: `ocr.place.failed`)."""
    with _lock:
        if part in _said:
            return
        _said.add(part)
    LOG.warning("the %s failed on %s (experimental) (%s: %s)", part, GPU_WORDS.get(_kind, GPU_WORDS[XPU]),
                type(error).__name__, _text(error))


def empty_cache() -> None:
    """The memory torch keeps cached on the Intel GPU given back (its runtime stays); nothing where it is not in
    use (on the AMD GPU torch's CUDA calls give it back, as on CUDA). Never raises."""
    torch = sys.modules.get("torch")
    if torch is None or _kind != XPU:
        return
    try:
        torch.xpu.empty_cache()
    except Exception:  # noqa: BLE001 - it stays cached, no more than that
        pass


def give_back_idle(limit_mib: int) -> bool:
    """`artwork.give_back_idle` on the Intel GPU: the memory torch's allocator keeps idle there given back when it is
    more than *limit_mib*. Whether it gave any back; never raises. (On the AMD GPU torch's CUDA calls do it.)"""
    torch = sys.modules.get("torch")
    if torch is None or _kind != XPU:
        return False
    try:
        if torch.xpu.memory_reserved() - torch.xpu.memory_allocated() <= limit_mib * MiB:
            return False
        torch.xpu.empty_cache()
    except Exception:  # noqa: BLE001 - the memory stays as it is
        return False
    return True


def log_lines(version: str) -> tuple[str, str]:
    """(the error log's GPU line, its torch line: `errorlog.gpu_line`, `errorlog.torch_line`) while an experimental GPU
    is in use, *version* torch's; nothing is started for them."""
    torch = sys.modules.get("torch")
    if _kind == ROCM:
        gpu = f"{_name} (AMD GPU, experimental); {_total_mib} MiB in all"
        return gpu, f"torch {version}, ROCm {_rocm_version(torch)} (experimental): {_name}"
    xpu_version = getattr(getattr(torch, "version", None), "xpu", None) or "?"
    gpu = f"{_name} (Intel GPU, experimental); {_total_mib} MiB in all"
    return gpu, f"torch {version}, XPU {xpu_version} (experimental): {_name}"


def _text(error: BaseException) -> str:
    return " ".join(str(error).split())[:ERROR_CHARS] or "-"


def forget() -> None:
    """No answer and the settings' defaults, nothing said, torch's build read afresh (a new session in the same
    process: the tests)."""
    global _kind, _name, _total_mib, _rocm
    with _lock:
        _allowed[XPU] = _allowed[ROCM] = True
        _answers.clear()
        _kind, _name, _total_mib, _rocm = "", "", 0, None
        _said.clear()


__all__ = ["CUDA", "ROCM", "SETTING_VALUES", "XPU", "amd", "cuda", "empty_cache", "experimental", "failed", "forget",
           "give_back_idle", "gpu_device", "in_use", "is_xpu", "kind", "log_lines", "name", "on_experimental",
           "rocm_build", "total_mib", "use", "xpu", "xpu_build"]
