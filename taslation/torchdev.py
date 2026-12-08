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
floats); torch's cached memory on the card is given back as on CUDA (`empty_cache`, `give_back_idle` on the Intel GPU
and on Apple silicon's; torch's CUDA calls themselves on the AMD GPU). Nothing here sends anything anywhere.

APPLE SILICON'S GPU (`mps`: torch's MPS, EXPERIMENTAL as the two above and NOT VERIFIED on a real Mac -
docs/DEVELOPMENT.md, "The GPU on a Mac"), asked once a session and kept, by the same steps: macOS on an arm64 processor
(`mps_platform`: elsewhere nothing is asked or imported for it); torch built with MPS and finding it
(``torch.backends.mps.is_built()``, ``is_available()`` - GitHub's macOS runner has a virtual GPU on which it is not
available: the processor, said at INFO, no error); the start's sum computed on "mps" (`_probe`); and, beyond what the
other two are asked, the readers' kinds of work computed there and on the processor from the same small inputs and
compared (`_sanity`: matrix products, softmax, layer norm, convolutions, unfold, bilinear grid sampling, attention with
a mask, einsum, argmax, bytes turned into floats), so that an operation that computes otherwise on this GPU keeps the
readers off it before they read a line. No setting of its own: ``ocr_runs_on`` "cpu" keeps them on the processor.
`PYTORCH_ENABLE_MPS_FALLBACK` is set before torch is imported (`TORCH_ENV`, `prepare_environment`, from `use` at the
start of the window and of every command - `import taslation.cli` imports no torch): an operation MPS lacks runs on the
processor instead of failing. Its name is Metal's (`applegpu.name`) and its memory the capacity the start's judgement
counts there (`applegpu.capacity_mib`: the GPU computes in the computer's memory, which the translation model on Metal
shares - one judgement for both, `ocr.place.card_total`).

What runs there, model by model, until a real Mac has shown otherwise:

* the OCR readers - charspot, nar and CPT - on the GPU: their work is what `_sanity` checks, in fp32 as on CUDA (nothing
  in half floats or bfloat16), the page's bytes copied over as bytes and made floats there (as on CUDA since 2.5.3:
  exact on any device), charspot's depthwise convolutions by unfold as on CUDA, no CUDA graphs (CUDA's alone). One read
  at a time on it (`serial`, from `ocr.place.DeviceModels`): torch makes no promise for MPS work from several threads
  at once, and a failure there would end the process, which no net catches. Any failure that raises takes them to the
  processor for the session through the same net as on the other experimental GPUs (`on_experimental`, `failed`).
* the layout model and LaMa only where THIS Mac has shown, with the real model, that the GPU gives what the processor
  gives (`taslation.mpscheck`): a check run behind the session's first page, its pass remembered under the system's
  version, torch's, the GPU's name and the model file, the model on the GPU from the next start on. Until then, and
  wherever the check finds otherwise, they stay on the processor: the layout model's deformable attention samples the
  image where the model's own offsets say (``grid_sample`` with zeros outside), beyond what `_sanity` vouches for, and
  a box gone wrong there loses bubbles on every page - a fault no net catches; LaMa's Fourier convolutions compute in
  complex numbers (torch.fft's rfftn and irfftn on complex64), which MPS took up late and not for every shape. Without
  a pass LaMa erases after the page is shown (`render.artwork.later_here`), so the page does not wait for it, and the
  layout model, which runs beside an erase at once alone ("auto"), does not run. With a pass the layout model loads
  unfolded there (`detect.layout.fold_norms` is the processor's and CUDA's) and both go through `serial` as the readers
  do.

Without a pass the GPU torch has for those two is asked through `cuda` and `xpu` alone (`artwork.has_cuda`,
`artwork.ArtEraser._device`, `detect.layout.LayoutModel._planned`), which on a Mac say no; with one they ask `mps` too,
through `mpscheck.passed`. The card kept warm (`gpuwake`) never runs there: it needs the layout model on NVIDIA's
CUDA."""

from __future__ import annotations

import contextlib
import logging
import os
import sys
import threading
from typing import Any, Iterator, MutableMapping

from . import osys

LOG = logging.getLogger(__name__)

CUDA, XPU, ROCM, MPS = "cuda", "xpu", "rocm", "mps"
SETTING_VALUES = ("auto", "off")  # ``intel_gpu`` and ``amd_gpu``
MiB = 1024 * 1024
PROBE = 8  # the start's sum on an experimental GPU: this many ones, each plus one
ERROR_CHARS = 300  # of a failure's text in the log
GPU_WORDS = {XPU: "the Intel GPU", ROCM: "the AMD GPU", MPS: "Apple silicon's GPU"}  # (the log's words for each)
# the parts of `ocr.place` torch's MPS takes on the start's own check (`_sanity`); LaMa and the layout model only after
# this Mac's check of each model there (`taslation.mpscheck`, the module's docstring)
MPS_PARTS = ("readers", "cpt")
# set in this process's environment on macOS before torch is imported (`prepare_environment`): an operation torch's MPS
# lacks runs on the processor instead of raising (torch reads it as its library loads, not later)
TORCH_ENV = {"PYTORCH_ENABLE_MPS_FALLBACK": "1"}
SANITY_TOLERANCE = 1e-4  # `_sanity`: the GPU's results against the processor's, absolute and relative (fp32 both)

_lock = threading.Lock()
_mps_lock = threading.Lock()  # one read on Apple silicon's GPU at a time (`serial`)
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
    A change later counts from the next start, as the session's answer is kept. On macOS `TORCH_ENV` is set first
    (`prepare_environment`): this is called before torch is imported."""
    prepare_environment()
    intel = str(getattr(settings, "intel_gpu", "auto") or "auto").strip().lower()
    amd_setting = str(getattr(settings, "amd_gpu", "auto") or "auto").strip().lower()
    with _lock:
        _allowed[XPU] = intel != "off"
        _allowed[ROCM] = amd_setting != "off"


def prepare_environment(system: str | None = None, environ: MutableMapping[str, str] | None = None) -> bool:
    """`TORCH_ENV` set in *environ* (this process's when None) on macOS (*system*, ``sys.platform`` when None: the
    family `osys.family` gives), as the offline guard sets its variables (`netguard.OFFLINE_ENV`): whether it was set.
    Torch reads ``PYTORCH_ENABLE_MPS_FALLBACK`` as its library loads, so it must come before torch's import - `use`
    calls this at the start of the window and of every command, before anything imports torch (`import taslation.cli`
    imports none). Elsewhere nothing is set: the variable means nothing to torch's other builds."""
    if osys.family(system) != osys.MACOS:
        return False
    env = os.environ if environ is None else environ
    for name, value in TORCH_ENV.items():
        env[name] = value
    if environ is None and "torch" in sys.modules:
        LOG.info("torch was imported before %s was set: an operation MPS lacks may raise instead",
                 ", ".join(TORCH_ENV))
    return True


def mps_platform() -> bool:
    """Whether this is macOS on Apple silicon, where torch's MPS may be asked (`mps`); nothing is imported for it."""
    return osys.family() == osys.MACOS and osys.machine() == osys.ARM64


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


def mps() -> bool:
    """Whether the OCR readers may run on Apple silicon's GPU this session, torch's device "mps" (the module's
    docstring: asked once, and kept; nothing asked off macOS on Apple silicon). Never raises."""
    with _lock:
        if MPS not in _answers:
            _answers[MPS] = _ask_mps()
        return _answers[MPS]


def experimental() -> bool:
    """Whether the page's torch models may run on an experimental GPU this session, the Intel GPU or the AMD GPU (each
    asked as `xpu` and `amd` ask it: nothing more than a read of torch's version where its build is not installed).
    Apple silicon's GPU is asked apart (`mps`): it takes the readers (LaMa and the layout model only after this Mac's
    own check of each, `taslation.mpscheck`), and the translation model beside them is the judgement's to place there
    or not, as on an NVIDIA card - not the Vulkan build's own choice."""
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


def _ask_mps() -> bool:
    """`mps`'s answer, found now (under `_lock`)."""
    global _kind, _name, _total_mib
    if not mps_platform():
        return False  # (every other computer: nothing said, nothing imported)
    if _kind:  # (another accelerator in use: a torch is one build)
        return False
    try:
        import torch

        found = getattr(getattr(torch, "backends", None), "mps", None)
        if found is None or not found.is_built():
            LOG.info("Apple silicon's GPU (experimental): this torch was built without MPS; the processor")
            return False
        if not found.is_available():
            LOG.info("Apple silicon's GPU (experimental): torch's MPS is not available here; the processor")
            return False
        with _mps_lock:
            _probe(torch, MPS)
            _sanity(torch, MPS)
    except Exception as e:  # noqa: BLE001 - a GPU that does not compute, or not alike: the processor, as without it
        LOG.warning("Apple silicon's GPU (experimental) could not be used (%s: %s): the processor this session",
                    type(e).__name__, _text(e))
        return False
    from . import applegpu

    _kind, _name, _total_mib = MPS, applegpu.name() or applegpu.DEFAULT_NAME, applegpu.capacity_mib() or 0
    LOG.info("Apple silicon's GPU (experimental): %s, %d MiB counted for it, torch %s (MPS); the OCR readers may run "
             "there", _name, _total_mib, getattr(torch, "__version__", "?"))
    return True


def _sanity(torch: Any, device: str) -> None:
    """The readers' kinds of work (the module's docstring) computed on *device* and on the processor from the same small
    inputs, and compared within `SANITY_TOLERANCE` (whole numbers exactly); raises RuntimeError naming the first that
    came back otherwise. A few milliseconds, once a session; nothing of a page is in it."""
    import torch.nn.functional as F

    g = torch.Generator().manual_seed(0)

    def made(*shape: int) -> Any:
        return torch.randn(*shape, generator=g)

    a, b = made(5, 16), made(16, 9)
    image, depthwise, dense = made(1, 8, 12, 12), made(8, 1, 3, 3), made(4, 8, 3, 3)
    emb, grid = made(1, 8, 6, 6), torch.rand(1, 3, 4, 2, generator=g) * 2 - 1
    q, k, v = made(1, 2, 5, 8), made(1, 2, 7, 8), made(1, 2, 7, 8)
    mask = torch.rand(1, 1, 5, 7, generator=g) > 0.3
    mask[..., 0] = True  # (every row attends to something)
    alpha, stacked = made(3, 3), made(3, 1, 2, 4)
    data = torch.arange(256, dtype=torch.uint8)
    checks: dict[str, Any] = {
        "matrix product": lambda d: a.to(d) @ b.to(d),
        "softmax": lambda d: (a.to(d) @ b.to(d)).softmax(-1),
        "layer norm": lambda d: F.layer_norm(a.to(d), (16,)),
        "convolution": lambda d: F.conv2d(image.to(d), dense.to(d), padding=1),
        "depthwise convolution": lambda d: F.conv2d(image.to(d), depthwise.to(d), padding=1, groups=8),
        "unfold": lambda d: F.unfold(image.to(d), 3, padding=1),
        "grid sampling": lambda d: F.grid_sample(emb.to(d), grid.to(d), mode="bilinear", align_corners=False),
        "attention": lambda d: F.scaled_dot_product_attention(q.to(d), k.to(d), v.to(d), attn_mask=mask.to(d)),
        "einsum": lambda d: torch.einsum("jl,lbnd->jbnd", alpha.to(d), stacked.to(d)),
        "argmax": lambda d: (a.to(d) @ b.to(d)).argmax(-1),
        "bytes to floats": lambda d: data.to(d).float() / 255,
    }
    with torch.inference_mode():
        for what, compute in checks.items():
            want, got = compute("cpu"), compute(device).to("cpu")
            if want.shape != got.shape or want.dtype != got.dtype:
                raise RuntimeError(f"the {what} came back as {tuple(got.shape)} {got.dtype} on the GPU")
            same = (torch.equal(want, got) if not want.is_floating_point()
                    else torch.allclose(want, got, atol=SANITY_TOLERANCE, rtol=SANITY_TOLERANCE))
            if not same:
                raise RuntimeError(f"the {what} came back otherwise on the GPU than on the processor")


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
    """Whether an experimental GPU (`kind`) is in use, as `xpu`, `amd` or `mps` answered, without asking: False before
    they were asked (nothing is imported or started for it)."""
    return bool(_kind)


def kind() -> str:
    """The experimental GPU in use, without asking: `XPU`, `ROCM`, `MPS`, or "" (none, or not asked yet)."""
    return _kind


def name() -> str:
    """The experimental GPU's name as torch says it while it is in use (`in_use`; Apple silicon's as Metal says it),
    else ""."""
    return _name if _kind else ""


def total_mib() -> int:
    """The experimental GPU's memory in all, in MiB, while it is in use (`in_use`), else 0: the capacity the start's
    judgement reads (`ocr.place.card_total`; on Apple silicon the capacity it reads there, `applegpu.capacity_mib`)."""
    return _total_mib if _kind else 0


def gpu_device() -> str:
    """Torch's device for "the GPU" where the session's plan puts a part there: "xpu" on the Intel GPU (`xpu`), "mps"
    on Apple silicon's GPU (`mps`: asked only there, and only the readers' placing asks this), else "cuda" (as it
    always was; AMD's build answers as "cuda" too)."""
    if xpu():
        return XPU
    return MPS if mps() else CUDA


def is_xpu(device: Any) -> bool:
    """Whether *device* (torch's device, or its name) is the Intel GPU's."""
    return str(device).startswith(XPU)


def on_experimental(device: Any) -> bool:
    """Whether *device* (torch's device, or its name) is an experimental GPU's, whose nets take any failure there to
    the processor: the Intel GPU's "xpu", Apple silicon's "mps", or "cuda" while the AMD GPU is in use (`kind`: its
    ROCm build answers as "cuda"). "cuda" otherwise is CUDA's, whose nets are as they always were."""
    text = str(device)
    return text.startswith((XPU, MPS)) or (_kind == ROCM and text.startswith(CUDA))


@contextlib.contextmanager
def serial(device: Any) -> Iterator[None]:
    """One piece of work at a time on Apple silicon's GPU (*device* "mps": a reader's read or its copy made there,
    `ocr.place.DeviceModels`; LaMa's load and window, `render.artwork.ArtEraser._try`; the layout model's load and
    pass, `detect.layout.LayoutModel.detect`; the check of those two, `mpscheck`), whatever thread asks - the page's,
    the work behind the reader, the read beside -: torch makes no promise for MPS work encoded from several threads at
    once, and a failure there would end the process. Not reentrant: what holds it calls nothing that takes it again.
    Any other device: nothing (CUDA's reads overlap as they always did)."""
    if not str(device).startswith(MPS):
        yield
        return
    with _mps_lock:
        yield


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
    """The memory torch keeps cached on the Intel GPU or Apple silicon's GPU given back (its runtime stays); nothing
    where neither is in use (on the AMD GPU torch's CUDA calls give it back, as on CUDA). Never raises."""
    torch = sys.modules.get("torch")
    if torch is None or _kind not in (XPU, MPS):
        return
    try:
        if _kind == MPS:
            with _mps_lock:
                torch.mps.empty_cache()
        else:
            torch.xpu.empty_cache()
    except Exception:  # noqa: BLE001 - it stays cached, no more than that
        pass


def give_back_idle(limit_mib: int) -> bool:
    """`artwork.give_back_idle` on the Intel GPU and on Apple silicon's: the memory torch's allocator keeps idle there
    given back when it is more than *limit_mib* (on Apple silicon's GPU what Metal's driver holds for torch beyond the
    tensors alive, ``torch.mps.driver_allocated_memory`` less ``current_allocated_memory``: the computer's own memory,
    which LaMa's windows of every size would otherwise pile up there). Whether it gave any back; never raises. (On the
    AMD GPU torch's CUDA calls do it.)"""
    torch = sys.modules.get("torch")
    if torch is None or _kind not in (XPU, MPS):
        return False
    try:
        if _kind == MPS:
            with _mps_lock:
                if torch.mps.driver_allocated_memory() - torch.mps.current_allocated_memory() <= limit_mib * MiB:
                    return False
                torch.mps.empty_cache()
            return True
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
    if _kind == MPS:
        gpu = f"{_name} (Apple silicon's GPU, experimental); {_total_mib} MiB counted for it"
        return gpu, f"torch {version}, MPS (experimental): {_name}"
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


__all__ = ["CUDA", "MPS", "MPS_PARTS", "ROCM", "SETTING_VALUES", "TORCH_ENV", "XPU", "amd", "cuda", "empty_cache",
           "experimental", "failed", "forget", "give_back_idle", "gpu_device", "in_use", "is_xpu", "kind", "log_lines",
           "mps", "mps_platform", "name", "on_experimental", "prepare_environment", "rocm_build", "serial", "total_mib",
           "use", "xpu", "xpu_build"]
