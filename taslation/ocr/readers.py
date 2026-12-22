"""The three readers of a page's lettering, and the one rule that takes their word.

charspot (`taslation.ocr.charspot`) finds each character on its own, so it does not lose its way in a long line, and its
boxes and scores say whether something is lettering at all; manga-ocr-nar-small (`.nar`) reads a line in one go, and
manga-ocr-base-CPT (`.cpt`) writes it out from the crop squeezed to a square. They go wrong in different places, so
two of them seldom go wrong the same way. (The third reader was manga-ocr-base-CPT-flex, the same network fitted to the
crop's aspect, until 2026-12-07: manga-ocr-base-CPT read 0.2 points more of the sample set's crops right and 1.8 more
of a book's, docs/OFFLINE_VERIFICATION.md. Where an earlier version left CPT-flex and the new one is not there yet,
CPT-flex is the third reader, `config.third_reader`.)

Charspot stays the gate (`charspot_accepts`, ``Pipeline._verdict``): the others are not asked about what it turned
down, so a crop without text costs what it cost before, but for a short line in a bubble (one or two characters,
``Pipeline._short_line``): whether all three read the same there (`Readers.unanimous`) decides one charspot read as a
single character or was less sure of. `Readers.settle` is what is asked of them, and its rule is
`agree`: charspot and nar reading the same take it, with no third reading; otherwise CPT reads it too and the reading
closest to the other two stands (`medoid`). The chosen text goes with charspot's boxes and scores: they are what the
page's character sizes and the gates are measured on.

All three share one thread setting on the CPU (``ocr_threads``, torch's global). charspot and nar read on the GPU where
the judgement at the start put them (`Readers.place`, `taslation.ocr.place`), reading the same there, and so does CPT,
a part of its own there (`place.CPT`: on the GPU where the start had room for it too, else on the processor as
before). Crops come from memory; nothing here writes an image. The weights of all three are CC BY-NC-SA
4.0: never bundled, never fetched by the application (``setup_models.py``, after a person agreed in ``install.ps1``).

An install from before the three has charspot alone: `Readers` then works with it, `settle` changes nothing, and one
line says so (``ocr.one_reader`` in the window's status line, a line of ``taslation doctor``). So does one without nar
or without any third reader (`missing_readers`). One that reads with CPT-flex for want of the new third reader is told
by ``taslation doctor`` and the log (`Readers.third`), not in the window: it reads with three all the same.
"""

from __future__ import annotations

import dataclasses
import logging
import threading
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image

from ..config import OCR_CHARSPOT, OCR_CPT, OCR_NAR, OCR_SECOND_READERS, reading_models, third_reader
from . import place
from .charspot import CharspotEngine, CharspotReading, written

LOG = logging.getLogger(__name__)

# All three readings at least this far apart (edits over the longer reading's length) are three different lines: the
# region is flagged, whichever was taken.
SPLIT_DISTANCE = 0.2

_MARKS = (("…", "..."), ("‥", ".."), ("～", "~"), ("〜", "~"), ("―", "-"), ("—", "-"))


def normal(text: str) -> str:
    """*text* as readings are compared: compatibility forms folded, one spelling of dots, waves and dashes, no spaces."""
    text = unicodedata.normalize("NFKC", text)
    for mark, plain in _MARKS:
        text = text.replace(mark, plain)
    return "".join(ch for ch in text if not ch.isspace())


def edits(a: str, b: str) -> int:
    """The edit distance between *a* and *b*."""
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (ca != cb))
    return row[-1]


def distance(a: str, b: str) -> float:
    """Edits between two readings over the longer one's length: 0 the same, 1 nothing in common."""
    return edits(a, b) / max(1, len(a), len(b))


def medoid(readings: list[str]) -> str:
    """The reading with the least total distance to the others; a tie goes to the earlier one."""
    texts = [normal(t) for t in readings]
    totals = [sum(distance(t, other) for other in texts) for t in texts]
    return readings[min(range(len(readings)), key=lambda i: (round(totals[i], 9), i))]


def split(readings: list[str]) -> bool:
    """Whether no two of *readings* are close: every pair at least `SPLIT_DISTANCE` apart."""
    texts = [normal(t) for t in readings]
    return all(distance(a, b) >= SPLIT_DISTANCE for i, a in enumerate(texts) for b in texts[i + 1:])


def agree(charspot: str, nar: str, cpt: Callable[[], str]) -> tuple[str, bool]:
    """The rule: the text it takes, and whether the readers were split. *charspot* and *nar* the same, it; else the
    `medoid` of the three, *cpt* read only now, ties to charspot, then nar."""
    if normal(charspot) == normal(nar):
        return charspot, False
    readings = [charspot, nar, cpt()]
    return medoid(readings), split(readings)


def missing_readers(models_dir: Path) -> list[str]:
    """The names of the second readers not in *models_dir*: nar's, and manga-ocr-base-CPT's where no third reader is
    there (`config.third_reader`: CPT-flex, left by an earlier version, reads in its place until it is); nothing missing
    means all three read."""
    models_dir = Path(models_dir)
    missing = [OCR_NAR.dirname] if OCR_NAR.missing(models_dir) else []
    if third_reader(models_dir) is None:
        missing.append(OCR_CPT.dirname)
    return missing


def place_with(ocr: Any, settings: Any) -> Any:
    """*ocr* (`Readers`, as loaded) deciding where it reads with *settings* from now on (`Readers.use`), returned as it
    is; anything else (a test's stand-in) untouched."""
    if isinstance(ocr, Readers):
        ocr.use(settings)
    return ocr


class Readers:
    """The OCR models in *models_dir*. Raises `ModelNotInstalled` without charspot. Without either of the others
    (`missing`) charspot reads alone, as an install from before them did. The third reader is the one
    `config.third_reader` finds (`third`: its folder's name, "" without one): manga-ocr-base-CPT, else CPT-flex.

    Where they run (`taslation.ocr.place`): given the *settings* in force (here, or later by `use` / `place_with`: the
    window's own object), charspot and nar go where the session's plan has them (`place.readers_placement`: the
    judgement at the start; ``ocr_runs_on`` "cpu" or "gpu" from the next read), and stay there - placed again only
    when that setting changed. A failure on the GPU puts them on the CPU for the rest of the session (`_gpu_failed`).
    `placement` says where they are and why. CPT goes where the plan has it (`place.cpt_placement`, `cpt_placement`),
    by the same rules, on its own: its failure on the GPU puts it alone on the CPU (`_cpt_failed`). Without *settings*
    they all stay on the CPU, as before."""

    # (as the class has them: readers made without `__init__`, a test's, read on the CPU and decide nothing)
    settings: Any = None
    placement = place.Placement("cpu", place.NOT_ASKED)
    cpt_placement = place.Placement("cpu", place.NOT_ASKED)
    third = ""
    _placing = False  # the readers are being put on the GPU through ggml: a failure is judged once all were tried

    def __init__(self, models_dir: Path, threads: int = 0, settings: Any = None):
        models_dir = Path(models_dir)
        self.charspot = CharspotEngine(models_dir / OCR_CHARSPOT.dirname, threads)
        self.missing = missing_readers(models_dir)
        self._nar: Any = None
        self._cpt: Any = None
        self.third = ""  # the third reader's folder name ("" while charspot reads alone)
        self.settings = settings
        self.placement = place.Placement("cpu", place.NOT_ASKED)  # where charspot and nar read now, and why
        self.cpt_placement = place.Placement("cpu", place.NOT_ASKED)  # where CPT reads now, and why
        self._placed_for: str | None = None  # ``ocr_runs_on`` the placement was made with (None: place them again)
        self._lock = threading.RLock()  # one placing at a time
        if self.missing:
            LOG.info("reading with charspot alone: %s not installed (install.cmd adds them)", ", ".join(self.missing))
        else:
            from .cpt import CptEngine
            from .nar import NarEngine

            # (the folder's, as `missing_readers` found them; this version's two where a test's stand-in for it said
            # all three are there)
            nar_model, cpt_model = reading_models(models_dir) or OCR_SECOND_READERS
            self._nar = NarEngine(models_dir / nar_model.dirname)
            self._cpt = CptEngine(models_dir / cpt_model.dirname)
            self.third = place.third_loaded(cpt_model.dirname)
            if cpt_model is not OCR_CPT:
                LOG.info("the third reader is %s, the one before %s: %s not installed (install.cmd adds it)",
                         cpt_model.dirname, OCR_CPT.dirname, OCR_CPT.dirname)
        for engine in self._movable():
            engine.on_gpu_failure = self._gpu_failed
        if isinstance(self._cpt, place.DeviceModels):
            self._cpt.on_gpu_failure = self._cpt_failed
        if settings is not None:
            self.use(settings)

    # ------------------------------------------------------------------ where they run
    def _movable(self) -> list[Any]:
        """The readers that go to the GPU: charspot, and nar where it is installed (a test's stand-in stays put)."""
        return [e for e in (self.charspot, self._nar) if isinstance(e, place.DeviceModels)]

    def use(self, settings: Any) -> place.Placement:
        """Charspot and nar placed with *settings* from now on (the window's own object), now; the placement."""
        with self._lock:
            self.settings = settings
        return self.place()

    def gpu_mib(self) -> int:
        """What charspot and nar need on the GPU, in MiB (`place.CHARSPOT_MIB`, `place.NAR_MIB`), their CUDA graphs with
        them where they capture them (`place.readers_graphs`); CPT's is its own part's (`place.CPT_MIB`)."""
        return place.CHARSPOT_MIB + (place.NAR_MIB if self._nar is not None else 0) + place.readers_graphs()

    def place(self) -> place.Placement:
        """Charspot and nar put where `place.readers_placement` has them (the session's plan, made now where none
        was: a command), but after their failure on the GPU this session; then CPT where `place.cpt_placement` has it;
        the placement of charspot and nar. A copy to the GPU that fails leaves that one on the CPU (`_gpu_failed`,
        `_cpt_failed`)."""
        with self._lock:
            settings = self.settings
            if settings is None:
                return self.placement
            self._placed_for = str(getattr(settings, "ocr_runs_on", "auto") or "auto")
            if self.placement.why != place.FAILED:
                decided = self._decided(place.readers_placement, settings)
                device = place.gpu_device() if decided.device == "gpu" else "cpu"  # ("cuda" - the AMD GPU's too)
                # (or the Intel GPU's "xpu", or `place.VULKAN`)
                if device == place.VULKAN:
                    self._place_through_ggml(decided)
                elif all(engine.to(device) for engine in self._movable()):  # (one that failed: `_gpu_failed` said why)
                    before, self.placement = self.placement, decided
                    if (before.device, before.why) != (decided.device, decided.why):
                        LOG.info("the OCR readers run on the %s (%s, %s MiB left at the peak)", decided.device.upper(),
                                 decided.why, decided.room)
            self._place_cpt(settings)
            self._ready_through_ggml()
            return self.placement

    def _place_through_ggml(self, decided: place.Placement) -> None:
        """Charspot and nar on the GPU through ggml (under `_lock`), each for itself: one the check at the start
        refuses, or that fails, stays on the processor and leaves the other there."""
        from .ggml import client

        client.start([engine.name for engine in self._movable()])
        self._placing = True
        try:
            for engine in self._movable():
                engine.to(place.VULKAN)
        finally:
            self._placing = False
        self._through_ggml_now(decided)

    def _through_ggml_now(self, decided: place.Placement) -> None:
        """`placement` as charspot and nar are now (under `_lock`): *decided* while either reads on the GPU, else on
        the processor, for the failure of one (`place.FAILED`) or the check's refusal (`place.REFUSED`)."""
        if any(engine.device == place.VULKAN for engine in self._movable()):
            now = decided
        elif why := next((engine.gpu_failed for engine in self._movable() if engine.gpu_failed), ""):
            place.failed(place.READERS, why)
            now = place.Placement("cpu", place.FAILED, error=why)
        else:
            now = place.Placement("cpu", place.REFUSED)
        before, self.placement = self.placement, now
        if (before.device, before.why) != (now.device, now.why):
            there = [engine.name for engine in self._movable() if engine.device == place.VULKAN]
            LOG.info("the OCR readers on the GPU through Vulkan: %s (%s)", ", ".join(there) or "none", now.why)

    def on_gpu(self) -> tuple[bool, ...]:
        """Whether charspot, nar and CPT read on the GPU now, in this order (a stand-in as its placement says)."""
        said = (self.placement, self.placement, self.cpt_placement)
        return tuple(engine.device != "cpu" if isinstance(engine, place.DeviceModels) else placed.device == "gpu"
                     for engine, placed in zip((self.charspot, self._nar, self._cpt), said))

    def _ready_through_ggml(self) -> None:
        """What reads on the GPU through ggml readied for the crops' usual shapes in a thread of its own (a shape's
        programs are compiled at its first pass, up to a second), one pass at a time between the reads; helpers no
        reader uses ended."""
        from .ggml import client

        if client.found() is None:
            return
        client.let_go()
        copies = {}
        for engine in (*self._movable(), self._cpt):
            held = engine._gpu if isinstance(engine, place.DeviceModels) else None
            if held is not None and held[0] == place.VULKAN and not held[1][0].readied:
                copies[engine.name] = held[1][0]
        todo = [(copies[name], sizes) for name, sizes in client.usual() if name in copies]
        for copy in copies.values():
            copy.readied = True
        if todo:
            threading.Thread(target=client.ready, args=(todo,), name="taslation-ocr-ready", daemon=True).start()

    def _place_cpt(self, settings: Any) -> None:
        """CPT put where `place.cpt_placement` has it (under `_lock`); a copy that fails leaves it on the CPU
        (`_cpt_failed`)."""
        engine = self._cpt
        if not isinstance(engine, place.DeviceModels) or self.cpt_placement.why == place.FAILED:
            return
        decided = self._decided(place.cpt_placement, settings)
        if not engine.to(place.gpu_device() if decided.device == "gpu" else "cpu"):
            if not engine.refused:
                return  # (`_cpt_failed` put it on the CPU, and why)
            decided = place.Placement("cpu", place.REFUSED)  # (through ggml: the check at the start)
        before, self.cpt_placement = self.cpt_placement, decided
        if (before.device, before.why) != (decided.device, decided.why):
            LOG.info("the OCR reader CPT runs on the %s (%s, %s MiB left at the peak)", decided.device.upper(),
                     decided.why, decided.room)

    @staticmethod
    def _decided(rule: Callable[[Any], place.Placement], settings: Any) -> place.Placement:
        try:
            return rule(settings)
        except Exception as e:  # noqa: BLE001 - nothing to judge on: the CPU, as before
            LOG.info("where the OCR runs could not be decided (%s): on the CPU", type(e).__name__)
            return place.Placement("cpu", place.UNKNOWN)

    def _gpu_failed(self, reader: str, why: str) -> None:
        """Charspot or nar failed on the GPU (`place.DeviceModels.run`): both on the CPU for the rest of the session
        (`place.failed`). Through ggml, the one that failed alone (`_through_ggml_now`)."""
        with self._lock:
            if place.gpu_device() == place.VULKAN:
                if not self._placing:
                    self._through_ggml_now(self.placement)
                return
            place.failed(place.READERS, why)
            for engine in self._movable():
                engine.to("cpu")
            self.placement = place.Placement("cpu", place.FAILED, error=why)

    def _cpt_failed(self, reader: str, why: str) -> None:
        """CPT failed on the GPU (`place.DeviceModels.run`, which read that crop again on the CPU): on the CPU for the
        rest of the session (`place.failed`), charspot and nar left where they are - a CUDA error that is the card's,
        not CPT's, meets them at their next read, and their own net takes them off it then."""
        with self._lock:
            place.failed(place.CPT, why)
            self.cpt_placement = place.Placement("cpu", place.FAILED, error=why)

    def _check(self) -> None:
        """Before a read: placed again after a release, or when ``ocr_runs_on`` changed (`place`)."""
        settings = self.settings
        if settings is None:
            return
        if self._placed_for != str(getattr(settings, "ocr_runs_on", "auto") or "auto"):
            self.place()

    # ------------------------------------------------------------------ reading
    def read_chars(self, image: Image.Image) -> CharspotReading:
        self._check()
        return self.charspot.read_chars(image)

    def read(self, image: Image.Image) -> str:
        self._check()
        return self.charspot.read(image)

    def read_with_confidence(self, image: Image.Image) -> tuple[str, float]:
        self._check()
        return self.charspot.read_with_confidence(image)

    def settle(self, image: Image.Image, reading: CharspotReading) -> CharspotReading:
        """Charspot's *reading* of *image* with the text the readers `agree` on, and what each read (``readings``).
        Its boxes and scores stay."""
        if self._nar is None:
            return reading
        self._check()
        nar, third = written(self._nar.read(image)), []

        def cpt() -> str:
            third.append(written(self._cpt_read(image)))
            return third[0]

        text, parted = agree(reading.text, nar, cpt)
        return dataclasses.replace(reading, text=text, split=parted, readings=(reading.text, nar, *third))

    def unanimous(self, image: Image.Image, text: str) -> bool:
        """Whether nar and CPT both read charspot's *text* in *image*, as readings are compared (`normal`); False
        without them."""
        if self._nar is None or not text:
            return False
        self._check()
        want = normal(text)
        return normal(written(self._nar.read(image))) == want and normal(written(self._cpt_read(image))) == want

    def _cpt_read(self, image: Image.Image) -> str:
        """CPT's reading of *image*, where its placement has it (`cpt_placement`); its call is counted in the analysis
        log by device as the others' are (`place.DeviceModels.run`, `analysis.reader`)."""
        return self._cpt.read(image)
