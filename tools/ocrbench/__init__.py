"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the OCR readers ``tools/ocr_knockout.py`` sets against each other.

Every reader here reads one crop (a PIL image, from memory) and gives a `Reading`: its text as the rest of TASlation
expects it (`taslation.ocr.charspot.written`) and a confidence in [0, 1] of its own kind (charspot's `confidence`,
the mean probability of the characters a sequence reader chose), or None where it has none. The application never
imports this package.

The program's own readers (`program`: charspot, nar, CPT) are its engines, read through the code the application
runs. The candidates (`candidates`) are other published OCR models, each rebuilt here in plain PyTorch from the
published architecture (or loaded with the ``transformers`` in the environment, from local files only, no remote
code), their weights in a folder of their own (``--candidates``; never in the repository). Nothing here downloads,
and every process that loads one installs the network guard first (the tool does).
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from PIL import Image


@dataclass(frozen=True)
class Reading:
    text: str
    conf: float | None = None


class Reader:
    """A reader: `read` a crop on the device it is on (`to`: "cpu" or "cuda"). *limit*: the most characters it can
    give (None: no fixed limit). *program*: one of the application's own readers."""

    name = "reader"
    limit: int | None = None
    program = False
    device = "cpu"

    def to(self, device: str) -> None:
        self.device = device

    def read(self, image: Image.Image) -> Reading:
        raise NotImplementedError

    def read_timed(self, image: Image.Image) -> Reading:
        """`read` as the application would read (the program's readers: through their engines, CUDA graphs and all;
        the default: `read`)."""
        return self.read(image)

    def close(self) -> None:
        self.to("cpu")


Factory = Callable[[Path, Path], Reader]  # (the program's models folder, the candidates' folder) -> a loaded reader
REGISTRY: dict[str, tuple[Factory, str]] = {}  # name -> (factory, what it is)


def register(name: str, what: str) -> Callable[[Factory], Factory]:
    def put(factory: Factory) -> Factory:
        REGISTRY[name] = (factory, what)
        return factory

    return put


def load(name: str, models_dir: Path, candidates_dir: Path) -> tuple[Reader, float]:
    """The reader *name* loaded on the CPU, and the seconds its load took."""
    from . import candidates, program  # noqa: F401 - (they register their readers)

    if name not in REGISTRY:
        raise SystemExit(f"unknown reader {name!r}; known: {', '.join(sorted(REGISTRY))}")
    began = time.perf_counter()
    reader = REGISTRY[name][0](Path(models_dir), Path(candidates_dir))
    reader.name = name
    return reader, time.perf_counter() - began


def known() -> dict[str, str]:
    from . import candidates, program  # noqa: F401

    return {name: what for name, (_f, what) in sorted(REGISTRY.items())}


def written(text: str) -> str:
    from taslation.ocr.charspot import written as program_written

    return program_written(text)


def sync(device: str) -> None:
    if str(device).startswith("cuda"):
        import torch

        torch.cuda.synchronize()


def mean_prob(probs: Any) -> float | None:
    """The mean of *probs* (a list of floats), None when empty."""
    probs = list(probs)
    return float(sum(probs) / len(probs)) if probs else None
