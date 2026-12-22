"""The page's models - the layout model and LaMa - on the graphics card through ggml, where torch has no GPU: each one's
check on this computer, and what the page does with one that passed.

The start's judgement counts them (`ocr.place.needs`); a thread behind the window's start (`Behind`, from
`Pipeline.warm_page_models`) then loads each into the helper of its own (`helper.PAGE`), has it compile what its passes
need (some seconds the first time), and holds it against the very model torch computes on the processor (`_check`):
the layout model on a drawn page - the same boxes that count, each side within `SIDE_PX` and each score within
`SCORE` -, LaMa on a drawn window - the picture within `LEVELS` of 255 -, and either the faster one. Every step waits
until nothing of the page is under way. Until a model is through, the page is read as on a computer without a GPU;
one that is not stays so for the session (the log says why), one that is tells the window, which makes its page models
anew by the rules a GPU has (`ocr.place.page_gpu`). Then LaMa's commonest windows are readied (`WINDOWS`)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

import numpy as np

from .. import place
from . import client, proof

LOG = logging.getLogger(__name__)

SIDE_PX, SCORE, LEVELS = 1.0, 0.01, 2.0  # how far a model may be from the processor's
# LaMa's windows readied after the checks: 512 x 512 is what every region of at most 448 px a side is filled in
# (`render.artwork.window`: `WINDOW`, or the region and 64 px); then a taller and a wider region's by a little
WINDOWS = ((512, 512), (640, 512), (512, 640))
LOOK_S = 0.1  # how often a step looks whether the page's work is over
SECONDS_MPX = 20.0  # s more a million pixels a window of LaMa's may take (a GTX 1660 Ti: 1.9)

_tried: set[str] = set()  # the parts checked this session


class Closed(Exception):
    """The window closed meanwhile."""


class Lama:
    """LaMa in its helper as `render.artwork.ArtEraser` runs a model (`render.lama.LamaInpainter`): `run` fills a mask
    in an RGB picture. Its layers cannot be paused between: *between* is not called."""

    device = place.VULKAN

    def __init__(self, network: client.Network):
        self.network = network

    def raw(self, image: np.ndarray, mask: np.ndarray) -> np.ndarray:
        return self._read(image, mask, raw=True)

    def run(self, image: np.ndarray, mask: np.ndarray, between: Any = None) -> np.ndarray:
        return self._read(image, mask, raw=False)

    def _read(self, image: np.ndarray, mask: np.ndarray, raw: bool) -> np.ndarray:
        seconds = client.READ_S + SECONDS_MPX * mask.size / 1e6
        return self.network.read(np.ascontiguousarray(image), mask.astype(np.uint8), seconds=seconds, raw=raw)[0]


def forget() -> None:
    """Nothing checked (a new session in the same process: the tests)."""
    _tried.clear()


def due() -> list[str]:
    """The parts to check: those the session's plan has on a GPU found through ggml, not checked yet."""
    plan = place.session()
    if plan is None or client.found() is None:
        return []
    return [part for part in (place.LAYOUT, place.LAMA)
            if part in plan.gpu and part not in _tried and not place.failure(part)]


class Behind:
    """The checks due for *settings*, on the thread that calls `run`: *busy* says whether the page's work is under way
    ("" for not), *closed* whether the window is gone, *passed* is called once where any model passed."""

    def __init__(self, settings: Any, busy: Callable[[], Any], closed: Callable[[], bool], passed: Callable[[], Any]):
        self.settings, self.busy, self.closed, self.passed = settings, busy, closed, passed

    def idle(self) -> None:
        """Waits until nothing of the page is under way; `Closed` where the window is gone."""
        while True:
            if self.closed():
                raise Closed
            if not self.busy():
                return
            time.sleep(LOOK_S)

    def run(self, ready: bool = True) -> None:
        """The checks, and LaMa's windows *ready* after them."""
        parts = due()
        _tried.update(parts)
        through = []
        try:
            for part in parts:
                if self._prove(part):
                    through.append(part)
            if through:
                self.passed()
            if ready and place.LAMA in through:
                self._ready()
        except Closed:
            pass

    def _prove(self, part: str) -> bool:
        """*part* loaded, readied and checked; in force from now on where it passed."""
        net = None
        try:
            self.idle()
            net = client.network(part, self._folder(part))
            self.idle()
            net.warm(*((640, 640) if part == place.LAYOUT else (256, 264)))
            there_ms, here_ms, why = self._check(part, net)
        except Closed:
            raise
        except Exception as e:  # noqa: BLE001 - the page goes on without it
            LOG.info("the page's model %s could not be checked on the GPU through Vulkan (%s: %s): on the processor",
                     part, type(e).__name__, str(e)[:300])
            why = "failed"
        else:
            LOG.info("the page's model %s: %.0f ms on the GPU through Vulkan, %.0f on the processor%s", part, there_ms,
                     here_ms, f"; it stays on the processor ({why})" if why else "")
        if why:
            if net is not None:
                net.close()
            return False
        place.hold_page(part, net)
        return True

    def _folder(self, part: str) -> Any:
        from ...config import LAMA_MODEL, LAYOUT_MODEL

        return self.settings.models_dir / (LAYOUT_MODEL if part == place.LAYOUT else LAMA_MODEL).dirname

    def _check(self, part: str, net: client.Network) -> tuple[float, float, str]:
        """The fastest pass there and here (ms), and why the model stays here ("": it goes there): a round of one each,
        more only where the card is not `proof.CLEARLY` the faster."""
        there, here, apart = (_layout if part == place.LAYOUT else _lama)(self.settings.models_dir, net)
        ms = [float("inf"), float("inf")]
        why = ""
        for _ in range(proof.ROUNDS):
            made = []
            for way, run in enumerate((there, here)):
                self.idle()
                began = time.perf_counter()
                made.append(run())
                ms[way] = min(ms[way], 1000 * (time.perf_counter() - began))
            why = apart(*made)
            if why or ms[0] * proof.CLEARLY < ms[1]:
                break
        return ms[0], ms[1], why or ("" if ms[0] < ms[1] else "slower there")

    def _ready(self) -> None:
        """LaMa's `WINDOWS`, one at a time while nothing is asked."""
        began = time.perf_counter()
        for size in WINDOWS:
            self.idle()
            net = place.page_network(place.LAMA)
            if net is None:
                return
            try:
                net.warm(*size)
            except client.HelperFailed:
                return  # (the next fill meets it)
        LOG.info("LaMa's usual windows were readied on the GPU within %.1f s", time.perf_counter() - began)


Pair = tuple[Callable[[], Any], Callable[[], Any], Callable[[Any, Any], str]]


def least(kind: str) -> float:
    """The score from which a box of the layout model's counts (`detect.layout.model_regions`)."""
    from ...detect import layout

    return layout.TEXT_SCORE if kind == layout.TEXT else layout.BUBBLE_SCORE


def _layout(models_dir: Any, net: client.Network) -> Pair:
    """The layout model there and here on a drawn page (`mpscheck.layout_page`), and how their boxes differ."""
    from ...detect.layout import LayoutModel
    from ...mpscheck import layout_page

    page, model = layout_page(), LayoutModel(models_dir)
    model._load("cpu")

    def apart(there: Any, here: Any) -> str:
        alone, side, score = proof.boxes_apart(there, here, least)
        if alone or side >= SIDE_PX or score >= SCORE:
            return f"{alone} boxes of one alone, the others within {side:.3f} px and {score:.1e} of a score"
        return "" if any(d[4] >= least(d[5]) for d in here) else "no box on the drawn page"

    return (lambda: LayoutModel._through_ggml(page, net.read)), (lambda: model._forward(page)), apart


def _lama(models_dir: Any, net: client.Network) -> Pair:
    """LaMa there and here on a drawn window (`mpscheck.lama_input`), and how their pictures differ."""
    from ...config import LAMA_MODEL
    from ...mpscheck import lama_input
    from ...render.lama import LamaInpainter

    image, hole = lama_input()
    model, mine = LamaInpainter(models_dir / LAMA_MODEL.dirname / LAMA_MODEL.installed[0], "cpu"), Lama(net)

    def apart(there: np.ndarray, here: np.ndarray) -> str:
        gap = 255 * float(np.abs(there - here).max())
        return "" if gap <= LEVELS else f"the picture {gap:.1f} of 255 apart"  # (a NaN is no less than anything)

    return (lambda: mine.raw(image, hole)), (lambda: model.raw(image, hole)), apart
