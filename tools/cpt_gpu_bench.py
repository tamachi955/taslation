"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the third reader (CPT: manga-ocr-base-CPT, `config.OCR_CPT`; until
2026-12-07 manga-ocr-base-CPT-flex) on the GPU, numbers only - what it holds on the card and how long a call takes
there against the processor, for the figure the judgement at the start counts it at (`taslation.ocr.place.CPT_MIB`).

CPT alone in this process: the CUDA context made first and measured, then CPT loaded on the CPU and copied to the GPU as
the program copies it (`cpt.CptEngine.to`, `cpt.CptNet.to`), then the crops of the two sample pages (tests/fixtures,
made-up pages: CROPS crops cut around their text boxes as the tests cut them) read --rounds times on the GPU (the first
call apart: its kernels loaded there) and --cpu-rounds times on the CPU. Its input is always 196 patches and its
decoder's slots the model's longest line + 1 (`cpt.CptNet.max_new`), whatever the crop: every crop needs the same
memory, a longer line only more steps, so the peak over these crops is any crop's.

Printed, in MiB and ms: the card's used memory (NVIDIA's driver library, every program's: `devices.nvml_usage_mib`)
before CUDA, with the context, with CPT's copy and the highest after any call; torch's reserved and allocated memory
with the copy and their peaks over the reads; CPT's own part as the judgement counts a part (the card's highest less
what it held with the context alone) beside `CPT_MIB`; the copy's ms, the first call's on the GPU, and ms a call on the
GPU and on the CPU (median, p90, max); how many of the GPU's lines are the CPU's. No line read, no crop and no picture
is printed or kept.

Close TASlation first: the tool does not start beside a running one (`standin_viewer.refuse_beside_running`), so that
the card holds nothing of the program's while it measures; other programs' memory is as it is - what counts is the
difference between the card's figures. The tool's state folder is a temporary one, deleted at the end; no
translation program is started.

    python tools/cpt_gpu_bench.py
    python tools/cpt_gpu_bench.py --rounds 5 --cpu-rounds 2
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import standin_viewer as sv  # noqa: E402

TOOL = "cpt_gpu_bench.py"
FIXTURES = ROOT / "tests" / "fixtures"
PAGES = ("sample_page", "sample_page2")
CROPS = 12  # the text boxes of the two sample pages
NO_CUDA = 2  # the exit code without a CUDA GPU or without CPT installed
MiB = 1024 * 1024


def crops() -> list[Any]:
    """The crops of the sample pages' text boxes, 4 px around each, as the tests cut them."""
    from PIL import Image

    out = []
    for name in PAGES:
        page = Image.open(FIXTURES / f"{name}.png").convert("RGB")
        for bubble in json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))["bubbles"]:
            x0, y0, x1, y1 = bubble["text_box"]
            out.append(page.crop((x0 - 4, y0 - 4, x1 + 4, y1 + 4)))
    return out


def spread(ms: list[float]) -> str:
    """Median, p90 and the largest of *ms*, one decimal."""
    ordered = sorted(ms)
    p90 = ordered[min(len(ordered) - 1, round(0.9 * (len(ordered) - 1)))]
    return f"median {statistics.median(ordered):.1f}, p90 {p90:.1f}, max {ordered[-1]:.1f}"


def tensors(value: Any) -> Iterator[Any]:
    """The tensors in *value* (a network's attributes: tensors, tuples, lists and dicts of them)."""
    import torch

    if isinstance(value, torch.Tensor):
        yield value
    elif isinstance(value, (tuple, list)):
        for v in value:
            yield from tensors(v)
    elif isinstance(value, dict):
        for v in value.values():
            yield from tensors(v)


def weights_mib(net: Any) -> float:
    """The MiB of *net*'s weights (`cpt.CptNet`), a tensor held twice (the tied embedding) once; its position rows
    left out."""
    seen = {id(t): t for name, value in vars(net).items() if name != "_pe" for t in tensors(value)}
    return sum(t.numel() * t.element_size() for t in seen.values()) / MiB


def card_used() -> int | None:
    from taslation.devices import nvml_usage_mib

    found = nvml_usage_mib()
    return found[1] if found is not None else None


def mib(value: int | float | None) -> str:
    return "?" if value is None else f"{value:.0f}"


def measure(models: Path, rounds: int, cpu_rounds: int) -> int:
    import torch

    from taslation.config import OCR_CPT as model
    from taslation.ocr import cpt, place

    if not torch.cuda.is_available():
        print(f"{TOOL}: no CUDA GPU in this torch: nothing to measure", file=sys.stderr)
        return NO_CUDA
    if model.missing(models):
        print(f"{TOOL}: {model.dirname} is not installed in the models folder given", file=sys.stderr)
        return NO_CUDA
    pieces = crops()
    before = card_used()
    torch.zeros(1, device="cuda")
    torch.cuda.synchronize()
    context = card_used()
    engine = cpt.CptEngine(models / model.dirname)
    began = time.perf_counter()
    if not engine.to("cuda"):
        print(f"{TOOL}: the copy to the GPU failed ({engine.gpu_failed})", file=sys.stderr)
        return 1
    torch.cuda.synchronize()
    copy_ms = (time.perf_counter() - began) * 1000
    copied = card_used()
    reserved, allocated = torch.cuda.memory_reserved() / MiB, torch.cuda.memory_allocated() / MiB
    torch.cuda.reset_peak_memory_stats()
    began = time.perf_counter()
    engine.read(pieces[0])
    torch.cuda.synchronize()
    first_ms = (time.perf_counter() - began) * 1000
    highest = card_used()
    gpu_ms: list[float] = []
    gpu_lines: list[str] = []
    for round_ in range(rounds):
        for crop in pieces:
            began = time.perf_counter()
            line = engine.read(crop)
            torch.cuda.synchronize()
            gpu_ms.append((time.perf_counter() - began) * 1000)
            if round_ == 0:
                gpu_lines.append(line)
            used = card_used()
            if used is not None:
                highest = used if highest is None else max(highest, used)
    failed = engine.gpu_failed
    peak_reserved, peak_allocated = torch.cuda.max_memory_reserved() / MiB, torch.cuda.max_memory_allocated() / MiB
    engine.to("cpu")
    cpu_ms: list[float] = []
    cpu_lines: list[str] = []
    for round_ in range(cpu_rounds):
        for crop in pieces:
            began = time.perf_counter()
            line = engine.read(crop)
            cpu_ms.append((time.perf_counter() - began) * 1000)
            if round_ == 0:
                cpu_lines.append(line)
    weights = weights_mib(engine._net)
    own = None if highest is None or context is None else highest - context
    print(f"crops {len(pieces)}, rounds on the GPU {rounds}, on the CPU {cpu_rounds}; torch {torch.__version__}")
    print(f"{model.dirname}: weights {weights:.1f} MiB (fp32); CPT_MIB {place.CPT_MIB}")
    print(f"card used: before CUDA {mib(before)}, with the context {mib(context)}, with the copy {mib(copied)}, "
          f"highest after a call {mib(highest)} MiB")
    print(f"CPT's part as the judgement counts it (highest less the context's): {mib(own)} MiB"
          + ("" if own is None else f" ({own - place.CPT_MIB:+.0f} against CPT_MIB)"))
    print(f"torch with the copy: reserved {reserved:.0f}, allocated {allocated:.0f} MiB; peak over the reads: reserved "
          f"{peak_reserved:.0f}, allocated {peak_allocated:.0f} MiB")
    print(f"ms: the copy {copy_ms:.0f}, the first call on the GPU {first_ms:.0f}")
    print(f"ms a call on the GPU: {spread(gpu_ms)}")
    if cpu_ms:
        print(f"ms a call on the CPU: {spread(cpu_ms)}")
        print(f"the same line on both: {sum(a == b for a, b in zip(gpu_lines, cpu_lines))} of {len(pieces)}")
    if failed:
        print(f"the GPU failed during the reads ({failed}): the calls after it were the CPU's")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rounds", type=int, default=3, help="the crops read so many times on the GPU (default 3)")
    ap.add_argument("--cpu-rounds", type=int, default=1, help="... and on the CPU (default 1; 0: not on the CPU)")
    ap.add_argument("--models", type=Path, default=None,
                    help="the models folder (default: TASLATION_MODELS_DIR, else the program's own)")
    ap.add_argument(sv.BESIDE, dest="beside", action="store_true",
                    help="measure while another TASlation runs on this computer (its memory then moves the card's "
                         f"figures): without it the tool does not start then (exit code {sv.REFUSED})")
    args = ap.parse_args(argv)
    if args.rounds < 1 or args.cpu_rounds < 0:
        raise SystemExit("--rounds 1 or more, --cpu-rounds 0 or more")
    refused = sv.refuse_beside_running(TOOL, args.beside)  # (before CUDA is asked anything)
    if refused is not None:
        return refused
    state = Path(tempfile.mkdtemp(prefix="taslation-cpt-bench-"))
    os.environ["TASLATION_STATE_DIR"] = str(state)
    os.environ.pop("SELFTRANS_STATE_DIR", None)
    try:
        if args.models is not None:
            models = args.models
        else:
            from taslation.config import Settings

            models = Settings().models_dir
        return measure(Path(models), args.rounds, args.cpu_rounds)
    finally:
        shutil.rmtree(state, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
