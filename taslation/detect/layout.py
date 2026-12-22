"""The layout model: where the lettering and the bubbles are, as a model sees them.

ogkalu/comic-text-and-bubble-detector (RT-DETR v2, 640 px, classes bubble, text in a bubble, free text) runs over each
page unit (`LayoutModel.boxes`), and `model_regions` turns its boxes into regions: a text box inside a bubble box is
that bubble's text, several in one bubble are one region, a bubble without a text box takes its ink, a text box alone
is a text region padded a little. The classical detectors stay: the regions they find beside the model's are read too,
after them (``Pipeline._ocr_regions``: model first, the classical adds what the model missed); one bubble that both
found is one region before any reader runs, the classical one read only where the model's reads as no text
(``Pipeline._one_region_each``, ``TextRegion.spare``).

The OCR reads a model region's plain box; for the erase and the lettering it then takes a classical shape (`Shaper`,
applied after the reading: a rebuilt mask in front of the OCR reads worse). That shape is the mask of a classical region
about the same size where one exists (tier 0), else what the classical detectors make of the box's crop (tier 1), else
the white area around the lettering (tier 2), else the plain box (tier 3).

The model is loaded from local files on first use, on the GPU when torch has one and on the CPU when it has none or the
GPU is full - on Apple silicon's GPU only where this Mac's own check of the model there passed before the session
(`taslation.mpscheck`, EXPERIMENTAL); `LayoutModel.release` gives its memory back and the next page loads it again.
Nothing is fetched: the weights are ``setup_models.py``'s to fetch, ``transformers`` reads the model's two files and no
code comes with them (none of the model's own, no hub kernels: `LOAD_OPTIONS`).
"""

from __future__ import annotations

import copy
import gc
import importlib.util
import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable, Sequence

import cv2
import numpy as np

from .. import analysis, torchdev
from ..config import LAYOUT_MODEL
from ..messages import Cancelled, check_cancel
from ..regions import Box, TextRegion
from ..threads import at_least_normal
from .bubbles import OPEN, BubbleDetector, DetectorConfig, Sides, fill_holes, sides_of
from .textblocks import TextBlockConfig, TextBlockDetector

LOG = logging.getLogger(__name__)

SIZE = 640  # px: the model's input, a page unit resized to a square as it was trained
SMALLEST_UNIT = 32  # px: a page unit narrower than this holds nothing to look at
TEXT_SCORE = 0.7  # a text box counts from this score ...
BUBBLE_SCORE = 0.5  # ... a bubble box from this one ...
LOW_SCORE = 0.05  # ... and what lies under this one is not even kept
SAME_LETTERING = 0.6  # a box this much inside a surer one of its class repeats it; a text this much in a bubble is its text
STRADDLES = 0.3  # ... and a text this much in a bubble with no other text is its text too (lettering over the edge)
TEXT_PAD = 0.08  # a text box alone is padded by this share of its short side, at least `MIN_PAD` px
MIN_PAD = 4
CROP_PAD = 6  # px around a model box when the classical detectors look at its crop
SAME_REGION = 0.5  # IoU with a classical region that makes it the same region, half its text box in the model's
CONFIRMED = 0.5  # a classical block on the crop is the region's when this share of the text box lies in it
COVERED = 0.3  # a box this much inside what was read already reads the same lettering
PAGE_GROUND = 0.9  # a bubble box this share of a page unit is the page's ground, no bubble

TEXT, BUBBLE = "text", "bubble"
CLASSES = {0: BUBBLE, 1: TEXT, 2: TEXT}  # the model's ids: bubble, text in a bubble, free text

Detection = tuple[float, float, float, float, float, str]  # x0, y0, x1, y1 on the page, score, TEXT or BUBBLE


def available(models_dir: Path) -> bool:
    """Whether the model's files and ``transformers`` are here (nothing is imported or loaded for it)."""
    return not LAYOUT_MODEL.missing(models_dir) and importlib.util.find_spec("transformers") is not None


_CODE_LOCK = threading.Lock()  # (one import of the model's code at a time: the start's ahead, a page's load)

# What the load asks of transformers (`_from_pretrained`): the model's two local files alone, as safetensors, no code of
# the model's own, and no hub kernels. transformers 5.25 and later turn hub kernels on by default: they come with the
# ``kernels`` package (not installed here; its kernels are fetched from the Hugging Face Hub), and without it the
# load raised: the classical detectors went on alone for the session (`LayoutModel.boxes`; measured 2026-12-07 with
# 5.26.0 on the sample set: detection F1 97.16 -> 94.76). Kernels give this model nothing (a pass of its takes 0.45 ms
# at the most in the layers they would replace). transformers knows the keyword since 4.54, before the 5.0 the
# project asks for; a version that does not is loaded without it (`_from_pretrained`). The offline guard's
# environment says the same to every load in the process (``USE_HUB_KERNELS``, `netguard`).
LOAD_OPTIONS: dict[str, Any] = {"local_files_only": True, "use_safetensors": True, "trust_remote_code": False,
                                "use_kernels": False}
_NOT_KNOWN = "use_kernels"  # (the keyword a transformers that does not know it names in its TypeError)


def _model_class() -> Any:
    """The model's class, its code imported once (``transformers``' RT-DETR v2): 4.4 s of the 5.2 s a first load
    takes on the development machine - the weights 0.5 s, the move to the GPU 0.1 s, the first run 0.4 s -, all of it
    work for the CPU alone."""
    with _CODE_LOCK:
        from transformers import RTDetrV2ForObjectDetection

        return RTDetrV2ForObjectDetection


def _from_pretrained(model_class: Any, folder: Path) -> Any:
    """The model in *folder*, loaded by *model_class* with `LOAD_OPTIONS`; a transformers that does not know
    ``use_kernels`` (its TypeError names it: an unknown keyword goes on to the model's own ``__init__``) is asked again
    without it - it has no hub kernels to turn off."""
    try:
        return model_class.from_pretrained(str(folder), **LOAD_OPTIONS)
    except TypeError as e:
        if _NOT_KNOWN not in str(e):
            raise
    LOG.info("transformers does not know %s: the layout model is loaded without it", _NOT_KNOWN)
    return model_class.from_pretrained(str(folder), **{k: v for k, v in LOAD_OPTIONS.items() if k != _NOT_KNOWN})


# ------------------------------------------------------------------ the model's arithmetic made shorter
# A byte k of the page as the model takes it, k / 255 as float32: the very numpy division the page went through on
# the processor before the bytes were uploaded as they are (`LayoutModel._pixels`).
UNIT = np.arange(256, dtype=np.uint8).astype(np.float32) / 255.0
# The batch norms of the model compute nothing of a page: frozen (the backbone's, transformers' FrozenBatchNorm2d) or in
# eval (the encoder's and the input projections'), each is a fixed scale and shift per channel of the convolution right
# before it. Folded into that convolution once at the load (`fold_norms`: its weights scaled, the shift its bias, the
# norm an identity), the pass skips all 97 of them. Measured 2026-12-07 on the GTX 1660 Ti, 40 of the sample set's
# pages three times, with the two changes of the pass (`_forward`: inference mode, the page uploaded as bytes): a call
# 55.3 and 55.5 ms (medians of two runs; p10-p90 54.4-56.7) against 62.6, 64.2 and 64.4 ms before (61.7-65.3) in runs
# taken in turn, -13 %; the boxes within 0.0003 px of before and the scores within 1e-6, the same boxes kept; through
# the page pipeline (the readers on the GPU) the same regions, masks and readings on all 17 pages measured, and the
# sample set's detection F1 the same to every page's row (0.9716). An experimental GPU (`torchdev.on_experimental`)
# gets the model as it was tried there, unfolded; the processor gets it folded: 732 ms a call against 761 (median, 8
# threads, 20 pages twice in turn, -3.3 % in all), the boxes within 0.0003 px.
FOLD_NORMS = True
# What keeps an NVIDIA card ready through ggml (`LayoutModel.keep_awake`): so many of the backbone's four stages. A
# whole pass there takes about 100 ms, which a detection that comes meanwhile would wait for; 0 is that whole pass.
WAKE_STAGES = 3
# The modules whose forward is a convolution and then, on its output alone, its batch norm (then an activation, or
# nothing), by class name and the names of the two: transformers' RT-DETR ResNet (its conv layers and shortcuts) and
# RT-DETR v2's encoder (its conv-norm layers), read in transformers 5.24 and 5.26 - the same forwards. In an
# ``nn.Sequential`` a convolution followed by a batch norm is that pair by itself (the input projections). A module of
# another name, a convolution or a norm of another type is left as it is.
CONV_NORM = {"RTDetrResNetConvLayer": ("convolution", "normalization"),
             "RTDetrResNetShortCut": ("convolution", "normalization"),
             "RTDetrV2ConvNormLayer": ("conv", "norm")}
FROZEN_EPS = 1e-5  # a frozen batch norm's epsilon where it keeps none (transformers': a constant of its forward)
FOLD_CHECK = 1e-5  # a norm folds only where its scale and shift give its own output on a probe, to this share


def fold_norms(net: Any) -> int:
    """The batch norms of *net* that follow a convolution directly (`CONV_NORM`, an ``nn.Sequential``'s neighbours)
    folded into it, in place; how many. A norm folds only where it is a ``torch.nn.BatchNorm2d`` in eval with its
    running statistics or a frozen batch norm (a ``...FrozenBatchNorm2d`` with its four buffers), its convolution a
    plain ``torch.nn.Conv2d`` with as many output channels, and the scale and shift found - with the norm's own epsilon:
    its ``eps``, else `FROZEN_EPS` - give the norm's own output on a probe (`FOLD_CHECK`); anything else (and a *net*
    that is no torch module) is left as it is. The scale and shift are computed in float64 and the folded weights
    rounded once to the model's type."""
    from torch import nn

    if not isinstance(net, nn.Module):
        return 0
    taken: set[int] = set()
    count = 0
    for module in list(net.modules()):
        pairs: list[tuple[str, str]] = []
        names = CONV_NORM.get(type(module).__name__)
        if names is not None:
            pairs.append(names)
        if isinstance(module, nn.Sequential):
            keys = list(module._modules)
            pairs += list(zip(keys, keys[1:]))
        for conv_name, norm_name in pairs:
            conv, norm = getattr(module, conv_name, None), getattr(module, norm_name, None)
            if conv is None or norm is None or id(conv) in taken or id(norm) in taken or not _fold(conv, norm):
                continue
            taken.update((id(conv), id(norm)))
            setattr(module, norm_name, nn.Identity())
            count += 1
    return count


def _affine(norm: Any) -> tuple[Any, Any] | None:
    """(scale, shift) per channel of *norm*, float64, or None where it is no batch norm `fold_norms` knows."""
    import torch
    from torch import nn

    if type(norm) is nn.BatchNorm2d:
        if norm.training or not norm.track_running_stats:
            return None
        eps = float(norm.eps)
    elif type(norm).__name__.endswith("FrozenBatchNorm2d"):
        eps = float(getattr(norm, "eps", FROZEN_EPS))
    else:
        return None
    mean, var = getattr(norm, "running_mean", None), getattr(norm, "running_var", None)
    weight, bias = getattr(norm, "weight", None), getattr(norm, "bias", None)
    if not (torch.is_tensor(mean) and torch.is_tensor(var) and mean.dim() == 1 and var.shape == mean.shape):
        return None
    if any(t is not None and (not torch.is_tensor(t) or t.shape != mean.shape) for t in (weight, bias)):
        return None
    scale = torch.rsqrt(var.detach().double() + eps)
    if weight is not None:
        scale = scale * weight.detach().double()
    shift = -mean.detach().double() * scale
    if bias is not None:
        shift = shift + bias.detach().double()
    return scale, shift


def _fold(conv: Any, norm: Any) -> bool:
    """*norm* folded into *conv* (the caller puts an identity in its place); whether it was (`fold_norms`)."""
    import torch
    from torch import nn

    if type(conv) is not nn.Conv2d:
        return False
    found = _affine(norm)
    if found is None:
        return False
    weight = conv.weight
    scale, shift = (t.to(weight.device) for t in found)
    channels = scale.numel()
    if weight.dim() != 4 or weight.shape[0] != channels or not weight.is_floating_point():
        return False
    with torch.no_grad():
        probe = torch.linspace(-4.0, 4.0, channels * 6, dtype=weight.dtype, device=weight.device)
        probe = probe.reshape(1, channels, 2, 3)
        own = norm(probe)
        mine = probe.double() * scale.view(1, -1, 1, 1) + shift.view(1, -1, 1, 1)
        if not torch.is_tensor(own) or own.shape != mine.shape:
            return False
        if float((own.double() - mine).abs().max()) > FOLD_CHECK * (1.0 + float(mine.abs().max())):
            return False
        bias = conv.bias.detach().double() if conv.bias is not None else torch.zeros_like(shift)
        weight.copy_((weight.detach().double() * scale.view(-1, 1, 1, 1)).to(weight.dtype))
        folded = (bias * scale + shift).to(weight.dtype)
        if conv.bias is None:
            conv.bias = nn.Parameter(folded, requires_grad=weight.requires_grad)
        else:
            conv.bias.copy_(folded)
    return True


def prepare() -> bool:
    """The model's code imported ahead (`_model_class`), on the calling thread: nothing is loaded and no GPU memory
    taken, so it may run beside anything, the translation engine's start too. The window's start does it on a thread of
    its own while the OCR model loads (`ui.jobs.prepare_layout_code`), so that the first page that needs the model
    pays for its weights and its first run alone (about 1 s): before, a page turned as the window became ready waited
    5.2 s in its detection, where no cancel reaches it, and the page after it as long. Never raises: whether it
    worked."""
    try:
        _model_class()
    except Exception as e:  # noqa: BLE001 - the first page imports it, and says what is wrong
        LOG.info("the layout model's code could not be imported ahead (%s)", type(e).__name__)
        return False
    return True


class LayoutModel:
    """The model in *models_dir*, loaded on first use."""

    def __init__(self, models_dir: Path):
        self.folder = Path(models_dir) / LAYOUT_MODEL.dirname
        self.failed = False  # it could not run: the classical detectors work alone from then on
        self._net: Any = None
        self._device = ""
        self._release_asked = False  # a release that came while the model was at work: done once it is free
        self._lock = threading.Lock()
        self._warming: int | None = None  # the thread that warms it (`warm`), while it does
        self._holder = ""  # what holds the lock now, for a wait's line: "warm_up" (`warm`), else "other"
        self._units: Any = None  # `UNIT` on the model's device (`_pixels`), once a pass needed it
        self.folded = 0  # the batch norms folded into their convolutions at the last load (`fold_norms`)

    def uses_gpu(self) -> bool:
        """Whether the model runs on the GPU: where it is loaded, else where it would load (torch is imported only
        when it is loaded or when nothing else imported it yet)."""
        if self.failed:
            return False
        if self._device:
            return self._device != "cpu"
        return self._planned() != "cpu"

    @staticmethod
    def _planned() -> str:
        """Where the model loads: the GPU where torch has CUDA and the session's plan has it there
        (`ocr.place.on_gpu`: not sent to the processor for the room, no failure there this session) - torch's CUDA as
        `torchdev.cuda` counts it, so that AMD's ROCm build answers "cuda" only where the experimental AMD GPU is in
        use; else, the same way, the experimental Intel GPU ("xpu": `torchdev.xpu`); else Apple silicon's GPU ("mps")
        where this Mac's own check of the model there was passed before this session (`mpscheck.passed`: a pass
        remembered under this system, torch, GPU and model file) - never on the session's own check; else, where torch
        has no GPU, the graphics card through ggml once the model passed its check there (`place.page_network`)."""
        from .. import mpscheck
        from ..ocr import place

        if torchdev.cuda() and place.on_gpu(place.LAYOUT):
            return "cuda"
        if torchdev.xpu() and place.on_gpu(place.LAYOUT):
            return torchdev.XPU
        if place.page_network(place.LAYOUT) is not None:
            return place.VULKAN
        return torchdev.MPS if mpscheck.passed(mpscheck.LAYOUT) and place.on_gpu(place.LAYOUT) else "cpu"

    def _load(self, device: str = "") -> None:
        """The model loaded on *device* (where it is planned when none is given), its batch norms folded into their
        convolutions first (`fold_norms`, `FOLD_NORMS`) unless *device* is an experimental GPU's
        (`torchdev.on_experimental`); ``folded`` says how many. `place.VULKAN`: the model lies in its helper process
        already, and nothing of torch's or transformers' is loaded."""
        from ..ocr import place

        device = device or self._planned()
        if device == place.VULKAN:
            self._net, self._device, self.folded = place.page_network(place.LAYOUT), device, 0
            if self._net is None:
                raise RuntimeError("the layout model's helper process is gone")
            LOG.info("the layout model on the GPU through Vulkan")
            return
        model_class = _model_class()  # (imported ahead at the window's start: `prepare`)
        from transformers.utils import logging as hf_logging

        hf_logging.disable_progress_bar()  # (a window has no console for it)
        self._device = device  # (what a failed load has to free)
        self._units = None
        with analysis.timing("layout_model.load"):
            net = _from_pretrained(model_class, self.folder).eval()
            self.folded = fold_norms(net) if FOLD_NORMS and not torchdev.on_experimental(device) else 0
            self._net = net.to(device)
        LOG.info("the layout model on %s, %d batch norms folded into their convolutions", device, self.folded)
        self._device = device

    def _pixels(self, rgb: np.ndarray) -> Any:
        """*rgb* (a page unit, uint8) as the model takes it, on the model's device: resized to `SIZE` x `SIZE` on the
        processor, uploaded as its bytes and each byte k turned into k / 255 there - by the table `UNIT`, made of the
        very numpy division that ran on the processor before, so the values are those bit for bit on any device
        (CUDA divides by a number as a product with its reciprocal, a last bit apart now and then). The channels lie
        as before too (the bytes' (h, w, 3) seen as (1, 3, h, w)), and with them the convolutions' choices. A quarter
        of the bytes cross to a GPU."""
        import torch

        small = cv2.resize(rgb, (SIZE, SIZE), interpolation=cv2.INTER_LINEAR)
        if self._units is None:
            self._units = torch.from_numpy(UNIT).to(self._device)
        codes = torch.from_numpy(np.ascontiguousarray(small)).to(self._device)
        return self._units[codes.long()].permute(2, 0, 1)[None]

    def _forward(self, rgb: np.ndarray) -> list[Detection]:
        """The boxes of one page unit *rgb* (`detect`): the model's pass in inference mode (no autograd's bookkeeping;
        the same arithmetic as under ``torch.no_grad``) on `_pixels`, its scores and boxes taken there too."""
        from ..ocr.place import VULKAN

        if self._device == VULKAN:
            return self._through_ggml(rgb, self._net.read)
        import torch

        with torch.inference_mode():
            out = self._net(pixel_values=self._pixels(rgb))
            scores, ids = out.logits.sigmoid()[0].max(-1)
            keep = scores >= LOW_SCORE
            scores, ids = scores[keep].cpu().numpy(), ids[keep].cpu().numpy()
            boxes = out.pred_boxes[0][keep].cpu().numpy()
        return _detections(scores, ids, boxes, *rgb.shape[:2])

    def raw(self, rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """What `_forward` makes its boxes of, for every one of the model's queries, none left out: each query's best
        score (float64), its class id and its box in *rgb*'s pixels (x0, y0, x1, y1, float64), by the very pass
        `_forward` runs (loaded first where it is not: `_load`, on its planned device). For the check on Apple
        silicon's GPU (`taslation.mpscheck`), which compares query by query: the boxes as they come, a NaN with them."""
        import torch

        if self._net is None:
            self._load()
        h, w = rgb.shape[:2]
        with torch.inference_mode():
            out = self._net(pixel_values=self._pixels(rgb))
            scores, ids = out.logits.sigmoid()[0].max(-1)
            scores, ids = scores.double().cpu().numpy(), ids.cpu().numpy()
            boxes = out.pred_boxes[0].double().cpu().numpy()
        cx, cy, bw, bh = boxes.T
        return scores, ids, np.stack(((cx - bw / 2) * w, (cy - bh / 2) * h, (cx + bw / 2) * w, (cy + bh / 2) * h), -1)

    @staticmethod
    def _through_ggml(rgb: np.ndarray, read: Callable[[np.ndarray], Sequence[np.ndarray]]) -> list[Detection]:
        """`_forward` by the model's graph in a helper process (`ocr.ggml.layout`): *read* takes the page unit's bytes
        at `SIZE` x `SIZE` and gives each query's class scores and box."""
        scores, boxes = read(np.ascontiguousarray(cv2.resize(rgb, (SIZE, SIZE), interpolation=cv2.INTER_LINEAR)))
        ids, best = scores.argmax(1), scores.max(1)
        keep = best >= LOW_SCORE
        return _detections(best[keep], ids[keep], boxes[keep], *rgb.shape[:2])

    def keep_awake(self) -> None:
        """(`gpuwake`, under the model's lock) A pass thrown away that keeps the graphics card ready: of a blank page,
        or, through ggml, of the backbone's first `WAKE_STAGES` on one that lies there already."""
        from ..ocr.place import VULKAN

        if self._device == VULKAN and WAKE_STAGES:
            self._net.wake(WAKE_STAGES)
        else:
            self._forward(np.full((SIZE, SIZE, 3), 255, np.uint8))

    @analysis.timed("layout_model")
    def detect(self, rgb: np.ndarray, cancel: Any = None) -> list[Detection]:
        """The boxes of one page unit, in its coordinates. With the GPU full (loading or running: `place.out_of_memory`)
        it goes on on the CPU for the rest of the session (`place.failed`); on an experimental GPU, the Intel GPU or
        the AMD GPU (`torchdev.on_experimental`), any failure does (its text in the log once: `torchdev.failed`); the
        failed step's tensors are let go first
        (the exception, whose traceback holds them, is left behind). *cancel* (the page's event, `boxes`) set while
        it waited for the model (another thread loading or running it) raises `Cancelled` before it runs. The lock is
        held at normal priority at least (`threads.at_least_normal`: the start's warm-up, below normal, loads it under
        the lock), and a wait for it is counted on the page (`analysis.lock_wait`: ``layout_model.wait_ms``, its sum,
        ``.waits``, ``.wait_longest_ms``, and ``.waits.warm_up`` / ``.waits.other`` by what held it)."""
        from ..ocr import place
        from ..ocr.place import out_of_memory

        asked = time.perf_counter()
        holder = self._holder  # (what held it as this wait began)
        with self._lock, at_least_normal():
            # (the start's warm-up loading it meanwhile, or another thread running it)
            analysis.lock_wait("layout_model", time.perf_counter() - asked, holder)
            self._holder = "warm_up" if self._warming == threading.get_ident() else "other"
            device = self._device or self._planned()
            full = False
            why = "OutOfMemoryError"
            try:
                check_cancel(cancel)  # (in the try: a release asked meanwhile is still done, below)
                with torchdev.serial(device):  # (Apple silicon's GPU: one piece of work there at a time)
                    if self._net is None:
                        self._load(device)
                    return self._forward(rgb)
            except Cancelled:
                raise
            except Exception as e:  # noqa: BLE001 - only the memory running out on the GPU is handled here (and on
                # an experimental GPU any failure: `torchdev`)
                # (through ggml any failure too: a helper process that is gone, whatever ended it)
                experimental = torchdev.on_experimental(device)
                if device == "cpu" or not (out_of_memory(e) or experimental or device == place.VULKAN):
                    raise
                if device == place.VULKAN:
                    why = type(e).__name__
                elif experimental:
                    torchdev.failed("layout", e)
                    why = "OutOfMemoryError" if out_of_memory(e) else type(e).__name__
                full = True
            finally:
                if self._release_asked and not full:
                    self._release_asked = False
                    self._drop()
            place.failed(place.LAYOUT, why)
            self._drop(device)
            self._load("cpu")
            return self._forward(rgb)

    def warm(self) -> bool:
        """Loaded, and run once on a blank square, ahead of the first page (`Pipeline.warm_page_models`): the load
        (about 5 s with the GPU's start) and the first run's set-up (0.4 s) are then paid before a page waits for them.
        A release asked meanwhile is done once it is over (`release`). Never raises: whether it worked. (A page that
        waits for it meanwhile counts the wait as one for the warm-up: ``layout_model.waits.warm_up``.)"""
        if self.failed:
            return False
        self._warming = threading.get_ident()
        try:
            self.detect(np.full((SMALLEST_UNIT * 2, SMALLEST_UNIT * 2, 3), 255, np.uint8))
        except Exception as e:  # noqa: BLE001 - the first page tries again, and says what is wrong
            LOG.info("the layout model could not be loaded ahead (%s)", type(e).__name__)
            return False
        finally:
            self._warming = None
        return True

    def boxes(self, rgb: np.ndarray, units: Sequence[Box], cancel: Any = None) -> list[Detection] | None:
        """The boxes of the page units *units* of the page *rgb*, in page coordinates; None when the model cannot run
        (said in the log; the classical detectors work alone from then on). *cancel* (the page's event: a page on
        show, a read behind the reader, `Pipeline._detect`) set raises `Cancelled` before each unit and once the model
        was waited for (`detect`), never in the middle of a unit's run - no failure of the model, and nothing of the
        page kept: a page is detected whole or not at all (the units found before are dropped with it). Without it a
        spread's second unit ran (some 110 ms on the GPU, more on the processor) for a page turned past already."""
        if self.failed:
            return None
        found: list[Detection] = []
        given = {"cancel": cancel} if cancel is not None else {}  # (a stand-in's detect(rgb) is called as ever)
        try:
            for x0, y0, x1, y1 in units:
                check_cancel(cancel)
                if x1 - x0 < SMALLEST_UNIT or y1 - y0 < SMALLEST_UNIT:
                    continue
                found.extend((round(a + x0, 1), round(b + y0, 1), round(c + x0, 1), round(d + y0, 1), round(s, 4), kind)
                             for a, b, c, d, s, kind in self.detect(rgb[y0:y1, x0:x1], **given))
        except Cancelled:
            raise
        except Exception as e:  # noqa: BLE001 - the page matters more than the model: classical detection goes on
            LOG.warning("the layout model failed (%s): classical detection from now on", type(e).__name__)
            self.failed = True
            return None
        return found

    def _drop(self, device: str = "") -> None:
        import torch

        self._net = None
        self._units = None
        gc.collect()
        if (device or self._device) == "cuda":
            torch.cuda.empty_cache()
        elif torchdev.is_xpu(device or self._device) or str(device or self._device).startswith(torchdev.MPS):
            torchdev.empty_cache()  # (the experimental Intel GPU's own cache, or Apple silicon's GPU's)
        self._device = ""

    def release(self) -> None:
        """Give the model's memory back; the next page loads it again. Never waits: while the model is at work the
        release is done as soon as it is free."""
        if not self._lock.acquire(blocking=False):
            self._release_asked = True
            return
        try:
            if self._net is not None:
                self._drop()
        finally:
            self._lock.release()


def _detections(scores: np.ndarray, ids: np.ndarray, boxes: np.ndarray, h: int, w: int) -> list[Detection]:
    """The model's queries (each its best score, that class's id and its box: middle, width and height, 0..1) as boxes
    on a page unit of *h* x *w* px."""
    cx, cy, bw, bh = boxes.T
    return [(float(a), float(b), float(c), float(d), float(s), CLASSES[int(i)])
            for a, b, c, d, s, i in zip((cx - bw / 2) * w, (cy - bh / 2) * h, (cx + bw / 2) * w, (cy + bh / 2) * h,
                                        scores, ids) if int(i) in CLASSES]


# ------------------------------------------------------------------ boxes to regions
def _inter(a: Sequence[float], b: Sequence[float]) -> float:
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def _area(a: Sequence[float]) -> float:
    return max(0, a[2] - a[0]) * max(0, a[3] - a[1])


def _dark_ground(gray: np.ndarray, box: Sequence[float]) -> bool:
    x0, y0, x1, y1 = (int(v) for v in box[:4])
    crop = gray[y0:y1, x0:x1]
    if crop.size < 16:
        return False
    level, _ = cv2.threshold(crop, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return bool((crop > level).mean() < 0.5)


def _ink_box(gray: np.ndarray, box: Sequence[float], dark: bool) -> tuple[int, int, int, int]:
    """The lettering's box inside a bubble that has no text box of its own."""
    x0, y0, x1, y1 = (int(v) for v in box[:4])
    ix, iy = int(0.08 * (x1 - x0)), int(0.08 * (y1 - y0))
    crop = gray[y0 + iy:y1 - iy, x0 + ix:x1 - ix]
    if crop.size == 0:
        return x0, y0, x1, y1
    ink = ((crop > 170) if dark else (crop < 110)).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    ch, cw = crop.shape
    edge = [i for i in range(1, n) if stats[i, 0] == 0 or stats[i, 1] == 0 or stats[i, 0] + stats[i, 2] == cw
            or stats[i, 1] + stats[i, 3] == ch]  # the bubble's outline, which the inset can take in at a curve
    if edge:
        ink[np.isin(labels, edge)] = 0
    ys, xs = np.nonzero(ink)
    if len(xs) < 8:
        return x0 + ix, y0 + iy, x1 - ix, y1 - iy
    return x0 + ix + int(xs.min()), y0 + iy + int(ys.min()), x0 + ix + int(xs.max()) + 1, y0 + iy + int(ys.max()) + 1


def _region(shape: tuple[int, ...], gray: np.ndarray, box: Sequence[float], text: Sequence[float],
            bubble: bool) -> TextRegion | None:
    h, w = shape[:2]
    x0, y0, x1, y1 = max(0, int(box[0])), max(0, int(box[1])), min(w, int(box[2] + 0.999)), min(h, int(box[3] + 0.999))
    tb = (max(x0, int(text[0])), max(y0, int(text[1])), min(x1, int(text[2] + 0.999)), min(y1, int(text[3] + 0.999)))
    if x1 - x0 < 6 or y1 - y0 < 6 or tb[2] - tb[0] < 3 or tb[3] - tb[1] < 3:
        return None
    dark = _dark_ground(gray, tb)
    kind = ("dark-bubble" if dark else "bubble") if bubble else ("text-dark" if dark else "text")
    return TextRegion(x0=x0, y0=y0, x1=x1, y1=y1, mask=np.full((y1 - y0, x1 - x0), 255, np.uint8), text_box=tb,
                      kind=kind, from_model=True)


def _surest(boxes: list[Detection]) -> list[Detection]:
    """*boxes*, surest first, without those that repeat a surer one."""
    kept: list[Detection] = []
    for d in sorted(boxes, key=lambda d: -d[4]):
        if not any(_inter(d, k) > SAME_LETTERING * min(_area(d), _area(k)) for k in kept):
            kept.append(d)
    return kept


def page_ground(box: Sequence[float], units: Sequence[Sequence[float]]) -> bool:
    """Whether a bubble's *box* is the ground of one of the page *units* (page boxes): `PAGE_GROUND` of the unit or
    more. A bubble is never a page: what the model takes for one there is a page's plate (an explanation page's white
    panel, cut out of a dark ground as a unit of its own), and as a bubble it would swallow every line on it."""
    return any(_inter(box, u) >= PAGE_GROUND * max(1.0, _area(u)) for u in units)


def model_regions(rgb: np.ndarray, detections: Sequence[Detection], units: Sequence[Sequence[float]] = ()) -> list[TextRegion]:
    """The regions the model's *detections* (page coordinates) make; the bubbles first. A bubble that is the ground
    of one of the page *units* (`page_ground`) is none: its texts stand alone."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    texts = _surest([d for d in detections if d[5] == TEXT and d[4] >= TEXT_SCORE])
    bubbles = _surest([d for d in detections if d[5] == BUBBLE and d[4] >= BUBBLE_SCORE and not page_ground(d, units)])
    inside: list[list[Detection]] = [[] for _ in bubbles]
    alone: list[Detection] = []
    straddling: list[tuple[Detection, int]] = []
    for d in texts:
        best, at = 0.0, -1
        for i, b in enumerate(bubbles):
            share = _inter(d, b) / max(1.0, _area(d))
            if share > best:
                best, at = share, i
        if best >= SAME_LETTERING:
            inside[at].append(d)
        elif best >= STRADDLES:
            straddling.append((d, at))
        else:
            alone.append(d)
    for d, at in straddling:  # lettering over a bubble's edge: the bubble's, unless the bubble has text of its own
        if inside[at]:
            alone.append(d)
            continue
        inside[at].append(d)
        b = bubbles[at]  # the region reaches as far as its lettering does
        bubbles[at] = (min(b[0], d[0]), min(b[1], d[1]), max(b[2], d[2]), max(b[3], d[3]), b[4], b[5])
    out: list[TextRegion] = []
    for b, held in zip(bubbles, inside):
        if held:
            tb: Sequence[float] = (min(t[0] for t in held), min(t[1] for t in held),
                                   max(t[2] for t in held), max(t[3] for t in held))
        else:
            clipped = (max(0, b[0]), max(0, b[1]), min(gray.shape[1], b[2]), min(gray.shape[0], b[3]))
            tb = _ink_box(gray, clipped, _dark_ground(gray, (max(0, b[0]), max(0, b[1]), b[2], b[3])))
        r = _region(rgb.shape, gray, b, tb, True)
        if r is not None:
            out.append(r)
    for d in alone:
        pad = max(MIN_PAD, int(TEXT_PAD * min(d[2] - d[0], d[3] - d[1])))
        r = _region(rgb.shape, gray, (d[0] - pad, d[1] - pad, d[2] + pad, d[3] + pad), d, False)
        if r is not None:
            out.append(r)
    return out


def cover_of(region: TextRegion, read: Sequence[TextRegion]) -> TextRegion | None:
    """The first of *read* (regions read as text) whose lettering *region*'s repeats: their text boxes share `COVERED` of
    either one, or *region*'s text box lies mostly (`SAME_LETTERING`) in the other's shape (its mask, the classical shape
    it is to take where it has one); None when none does."""
    t = region.text_box
    for r in read:
        shared = _inter(t, r.text_box)
        if shared >= COVERED * max(1, _area(t)) or shared >= COVERED * max(1, _area(r.text_box)):
            return r
        mask = (r.after or r).mask
        x0, y0, x1, y1 = max(t[0], r.x0), max(t[1], r.y0), min(t[2], r.x1), min(t[3], r.y1)
        if x1 > x0 and y1 > y0 and mask.shape == (r.height, r.width):
            inside = int((mask[y0 - r.y0:y1 - r.y0, x0 - r.x0:x1 - r.x0] > 0).sum())
            if inside >= SAME_LETTERING * max(1, _area(t)):
                return r
    return None


def covered(region: TextRegion, read: Sequence[TextRegion]) -> bool:
    """Whether *region* repeats what one of *read* holds (`cover_of`)."""
    return cover_of(region, read) is not None


# ------------------------------------------------------------------ the classical shape of a model region
class Shaper:
    """Rebuilds the classical shape of a model region (the thresholds are the settings')."""

    def __init__(self, white_threshold: int = 225, dark_threshold: int = 140):
        self.white = white_threshold
        self.bubbles = BubbleDetector(DetectorConfig(white_threshold=white_threshold, dark_threshold=dark_threshold,
                                                     max_area_ratio=1.0, min_area_ratio=0.0))  # the crop is nearly all bubble
        self.blocks = TextBlockDetector(TextBlockConfig(white_threshold=white_threshold, dark_threshold=dark_threshold))

    @staticmethod
    def _adopt(r: TextRegion, classical: Sequence[TextRegion]) -> bool:
        """Tier 0: the classical region about the same as *r* gives it its mask."""
        for c in classical:
            x0, y0, x1, y1 = max(r.x0, c.x0), max(r.y0, c.y0), min(r.x1, c.x1), min(r.y1, c.y1)
            if x1 <= x0 or y1 <= y0:
                continue
            i = (x1 - x0) * (y1 - y0)
            if (i / (max(1, _area(r.bbox)) + max(1, _area(c.bbox)) - i) < SAME_REGION
                    or _inter(c.text_box, r.text_box) < SAME_REGION * max(1, _area(c.text_box))):
                continue
            mask = c.mask
            if mask.shape != (c.height, c.width):
                mask = cv2.resize(mask, (c.width, c.height), interpolation=cv2.INTER_NEAREST)
            canvas = np.zeros((r.height, r.width), np.uint8)
            canvas[y0 - r.y0:y1 - r.y0, x0 - r.x0:x1 - r.x0] = mask[y0 - c.y0:y1 - c.y0, x0 - c.x0:x1 - c.x0]
            r.mask, r.tier, r.adopted = canvas, 0, c
            return True
        return False

    def rebuilt(self, rgb: np.ndarray, region: TextRegion, classical: Sequence[TextRegion],
                scale: float = 1.0, bounds: tuple[int, int, int, int] | None = None) -> TextRegion:
        """A copy of *region* with the classical shape; its ``adopted`` is the classical region that gave it. *scale*:
        the page's, at which the classical detectors take their measures in px (`render.pagescale.page_scale`).
        *bounds*: the capture area where the frame goes on beyond it (`TextRegion.bounds`): the crop looked at stays
        inside it, and its edges close a bubble cut by them."""
        from ..render import pagescale  # (here: the render package imports the detectors)

        r = copy.copy(region)
        if self._adopt(r, classical):
            return r
        h, w = rgb.shape[:2]
        pad = pagescale.px(CROP_PAD, scale)
        bx0, by0, bx1, by1 = bounds if bounds is not None else (0, 0, w, h)
        x0, y0, x1, y1 = max(bx0, r.x0 - pad), max(by0, r.y0 - pad), min(bx1, r.x1 + pad), min(by1, r.y1 + pad)
        if x1 - x0 < 2 or y1 - y0 < 2:
            r.tier = 3  # (nothing of it inside the area: the plain box stays its mask)
            return r
        sides = sides_of((x0, y0, x1, y1), bounds, (w, h))
        sub = rgb[y0:y1, x0:x1]
        gray = cv2.cvtColor(sub, cv2.COLOR_RGB2GRAY)
        tb = (r.text_box[0] - x0, r.text_box[1] - y0, r.text_box[2] - x0, r.text_box[3] - y0)
        try:
            found = self.bubbles.detect(sub, inverted=r.dark, scale=scale, closed=sides)
            if r.kind not in ("bubble", "dark-bubble"):
                found = self.blocks.detect(sub, inverted=r.dark, taken=[], scale=scale) + found
        except Exception:  # noqa: BLE001 - a crop the classical detectors cannot take: the white area or the plain box
            found = []
        best, score = None, 0.0
        for c in found:
            share = _inter(c.text_box, tb) / max(1, _area(tb))
            if share > score:
                best, score = c, share
        canvas = np.zeros((y1 - y0, x1 - x0), np.uint8)
        if best is not None and score >= CONFIRMED:
            mask = best.mask
            if mask.shape != (best.height, best.width):
                mask = cv2.resize(mask, (best.width, best.height), interpolation=cv2.INTER_NEAREST)
            canvas[best.y0:best.y1, best.x0:best.x1] = mask
            r.tier = 1
        else:
            area = self._white_area(255 - gray if r.dark else gray, tb, scale, sides)
            if area is None:
                r.tier = 3  # the plain box stays its mask
                return r
            canvas, r.tier = area, 2
        if (x0, y0, x1, y1) == (max(0, r.x0 - pad), max(0, r.y0 - pad), min(w, r.x1 + pad), min(h, r.y1 + pad)):
            r.mask = np.ascontiguousarray(canvas[r.y0 - y0:r.y1 - y0, r.x0 - x0:r.x1 - x0])
            return r
        mask = np.zeros((r.height, r.width), np.uint8)  # (a crop the area cut: what of the box lies in it)
        ox0, oy0, ox1, oy1 = max(r.x0, x0), max(r.y0, y0), min(r.x1, x1), min(r.y1, y1)
        if ox1 > ox0 and oy1 > oy0:
            mask[oy0 - r.y0:oy1 - r.y0, ox0 - r.x0:ox1 - r.x0] = canvas[oy0 - y0:oy1 - y0, ox0 - x0:ox1 - x0]
        r.mask = mask
        return r

    def _white_area(self, gray: np.ndarray, tb: tuple[int, int, int, int], scale: float = 1.0,
                    closed: Sides = OPEN) -> np.ndarray | None:
        """Tier 2: the white area most of the text box lies on, its holes filled and drawn in a little (as a bubble's
        interior is, `DetectorConfig.outline_erosion` at the page's *scale*); None when there is none as large as
        the text box. *closed*: the crop's sides that are the capture area's edge (`fill_holes`)."""
        from ..render import pagescale  # (here: the render package imports the detectors)

        white = cv2.erode(((gray >= self.white) * 255).astype(np.uint8), np.ones((3, 3), np.uint8))
        _n, labels, _stats, _ = cv2.connectedComponentsWithStats(white, connectivity=4)
        x0, y0, x1, y1 = (max(0, v) for v in tb)
        ids, counts = np.unique(labels[y0:y1, x0:x1], return_counts=True)
        counts, ids = counts[ids > 0], ids[ids > 0]
        if not len(ids):
            return None
        filled = fill_holes(((labels == int(ids[counts.argmax()])) * 255).astype(np.uint8), closed)
        inner = cv2.erode(filled, pagescale.disc(2 * self.bubbles.cfg.outline_erosion + 1, scale))
        return inner if cv2.countNonZero(inner) >= 0.8 * max(1, _area(tb)) else None


def take_shape(r: TextRegion) -> None:
    """*r* takes the classical shape kept for it; the classical region it agreed with gives it its kind too, and its
    lettering box as far as it lies in *r* (a classical region may reach into the next bubble)."""
    shaped = r.after
    if shaped is None:
        return
    r.after = None
    r.mask, r.tier = shaped.mask, shaped.tier
    c = shaped.adopted
    r.adopted = c
    if c is not None:
        r.kind, r.glyph, r.pieces = c.kind, c.glyph, c.pieces
        lb = c.letter_box or c.text_box
        lb = (max(lb[0], r.x0), max(lb[1], r.y0), min(lb[2], r.x1), min(lb[3], r.y1))
        r.letter_box = lb if lb[2] > lb[0] and lb[3] > lb[1] else r.text_box


__all__ = ["BUBBLE_SCORE", "LayoutModel", "PAGE_GROUND", "SIZE", "Shaper", "TEXT_SCORE", "available", "cover_of",
           "covered", "fold_norms", "model_regions", "page_ground", "take_shape"]
