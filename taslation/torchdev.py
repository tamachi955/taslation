"""Which accelerator the page's torch models run on this session - the one place that says it: CUDA (an NVIDIA GPU,
torch's CUDA build: everything as it always was), the Intel GPU (torch's XPU build, which the installer offers as an
EXPERIMENTAL choice on a computer with an Intel Arc GPU and no NVIDIA GPU; the project could not test it on an Intel
GPU) or none (the processor). `xpu` answers whether it is the Intel GPU, `gpu_device` names torch's device for "the
GPU" where the session's plan puts a part there ("xpu" or "cuda").

Only the models torch runs are concerned: the OCR readers charspot, nar and CPT (`ocr.readers`), the layout model
(`detect.layout`) and LaMa (`render.artwork`). The translation program chooses its own device (its Vulkan build uses an
Intel GPU without torch: `llama_server`), and nothing here changes it.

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

Any of it failing, or any exception: the processor for the whole session, said once in the log with the reason -
exactly the path of a computer without a GPU. With the Intel GPU in use, the start's judgement (`ocr.place`) reads its
memory in all (`total_mib`) as the card's capacity, as it reads an NVIDIA GPU's through NVML, and what does not fit goes
to the processor unasked (the start's box on an NVIDIA GPU's memory, `ui.dialogs.gpu_short`, never comes for it); the
translation model is counted there, its Vulkan build computing on the same card, but never moved for the room. A model
that fails on the Intel GPU - its copy there, its load or any run, whatever the exception - goes on on the processor for
the rest of the session through the same net as on CUDA (`ocr.place.failed`), and `failed` writes the error's text into
the log once a part, for the person who reports it. On CUDA those nets catch what they always caught.

What CUDA has and the Intel GPU does not get: the readers' CUDA graphs (`ocr.graphs`, CUDA only; not counted in the
readers' need there: `ocr.place.readers_graphs`), the card kept ready between pages (`gpuwake`: only with the layout
model on CUDA) and the GPU's shorter page budget (`budget.gpu_up` asks CUDA: a page has the processor's). The models
compute in fp32 there as on CUDA (none uses autocast or half floats); torch's cached memory on the card is given back as
on CUDA (`empty_cache`, `give_back_idle`). Nothing here sends anything anywhere."""

from __future__ import annotations

import logging
import sys
import threading
from typing import Any

LOG = logging.getLogger(__name__)

CUDA, XPU = "cuda", "xpu"
SETTING_VALUES = ("auto", "off")  # ``intel_gpu``
MiB = 1024 * 1024
PROBE = 8  # the start's sum on the Intel GPU: this many ones, each plus one
ERROR_CHARS = 300  # of a failure's text in the log

_lock = threading.Lock()
_allowed = True  # (`use`: the setting ``intel_gpu``)
_answer: bool | None = None  # `xpu`'s answer, once asked
_name = ""
_total_mib = 0
_said: set[str] = set()  # the parts whose failure on the Intel GPU the log has (`failed`)


def use(settings: Any) -> None:
    """The setting ``intel_gpu`` of *settings* in force (the start of the window and of a command, `cli.main`, before
    anything asks): "off" keeps the page's models on the processor where torch is the XPU build. A change later counts
    from the next start, as the session's answer is kept."""
    global _allowed
    value = str(getattr(settings, "intel_gpu", "auto") or "auto").strip().lower()
    with _lock:
        _allowed = value != "off"


def xpu_build() -> bool:
    """Whether the installed torch is PyTorch's XPU build: "+xpu" in the version its package's files say (nothing is
    imported for it); False where torch is not installed or does not say."""
    try:
        from importlib.metadata import version

        return "+xpu" in version("torch")
    except Exception:  # noqa: BLE001 - no torch, or a package that does not say: not the XPU build
        return False


def xpu() -> bool:
    """Whether the page's torch models may run on the Intel GPU this session (the module's docstring: asked once, and
    kept). Never raises."""
    global _answer
    with _lock:
        if _answer is None:
            _answer = _ask()
        return _answer


def _ask() -> bool:
    """`xpu`'s answer, found now (under `_lock`)."""
    global _name, _total_mib
    if not _allowed:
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
    _name, _total_mib = name or "Intel GPU", total
    LOG.info("the Intel GPU (experimental): %s, %d MiB in all, torch %s (XPU %s); the page's models may run there",
             _name, _total_mib, getattr(torch, "__version__", "?"), getattr(torch.version, "xpu", None) or "?")
    return True


def _probe(torch: Any) -> None:
    """One small sum computed on the Intel GPU and checked (as install.ps1's Test-TorchXpu does); raises where it
    cannot be computed or does not come back right."""
    value = (torch.ones(PROBE, device=XPU) + 1).sum().item()
    if int(round(float(value))) != 2 * PROBE:
        raise RuntimeError(f"the start's sum came back as {value}, not {2 * PROBE}")


def in_use() -> bool:
    """The answer `xpu` gave, without asking: False before it was asked (nothing is imported or started for it)."""
    return bool(_answer)


def name() -> str:
    """The Intel GPU's name as torch says it while it is in use (`in_use`), else ""."""
    return _name if _answer else ""


def total_mib() -> int:
    """The Intel GPU's memory in all, in MiB, while it is in use (`in_use`), else 0: the capacity the start's
    judgement reads (`ocr.place.card_total`)."""
    return _total_mib if _answer else 0


def gpu_device() -> str:
    """Torch's device for "the GPU" where the session's plan puts a part there: "xpu" on the Intel GPU (`xpu`), else
    "cuda" (as it always was)."""
    return XPU if xpu() else CUDA


def is_xpu(device: Any) -> bool:
    """Whether *device* (torch's device, or its name) is the Intel GPU's."""
    return str(device).startswith(XPU)


def failed(part: str, error: BaseException) -> None:
    """*part*'s work failed on the Intel GPU with *error*: its type and text in the log, once a part (the net that
    takes it to the processor is the caller's: `ocr.place.failed`)."""
    with _lock:
        if part in _said:
            return
        _said.add(part)
    LOG.warning("the %s failed on the Intel GPU (experimental) (%s: %s)", part, type(error).__name__, _text(error))


def empty_cache() -> None:
    """The memory torch keeps cached on the Intel GPU given back (its runtime stays); nothing where it is not in
    use. Never raises."""
    torch = sys.modules.get("torch")
    if torch is None or not _answer:
        return
    try:
        torch.xpu.empty_cache()
    except Exception:  # noqa: BLE001 - it stays cached, no more than that
        pass


def give_back_idle(limit_mib: int) -> bool:
    """`artwork.give_back_idle` on the Intel GPU: the memory torch's allocator keeps idle there given back when it is
    more than *limit_mib*. Whether it gave any back; never raises."""
    torch = sys.modules.get("torch")
    if torch is None or not _answer:
        return False
    try:
        if torch.xpu.memory_reserved() - torch.xpu.memory_allocated() <= limit_mib * MiB:
            return False
        torch.xpu.empty_cache()
    except Exception:  # noqa: BLE001 - the memory stays as it is
        return False
    return True


def log_lines(version: str) -> tuple[str, str]:
    """(the error log's GPU line, its torch line: `errorlog.gpu_line`, `errorlog.torch_line`) while the Intel GPU is in
    use, *version* torch's; nothing is started for them."""
    torch = sys.modules.get("torch")
    xpu_version = getattr(getattr(torch, "version", None), "xpu", None) or "?"
    gpu = f"{_name} (Intel GPU, experimental); {_total_mib} MiB in all"
    return gpu, f"torch {version}, XPU {xpu_version} (experimental): {_name}"


def _text(error: BaseException) -> str:
    return " ".join(str(error).split())[:ERROR_CHARS] or "-"


def forget() -> None:
    """No answer and the setting's default, nothing said (a new session in the same process: the tests)."""
    global _allowed, _answer, _name, _total_mib
    with _lock:
        _allowed, _answer, _name, _total_mib = True, None, "", 0
        _said.clear()


__all__ = ["CUDA", "SETTING_VALUES", "XPU", "empty_cache", "failed", "forget", "give_back_idle", "gpu_device",
           "in_use", "is_xpu", "log_lines", "name", "total_mib", "use", "xpu", "xpu_build"]
