"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the OCR readers on the graphics card through ggml's Vulkan backend
(`taslation.ocr.ggml`) against the processor's copies, numbers only.

Each reader is loaded as the program loads it (torch's copy on the processor) and its network put into the program's
own helper process (`client`), whatever GPU torch has. Then every crop is read by both: the annotated boxes of the
OpenMantra pages, 3 px wider on each side (--dataset, by default where tools/openmantra.py keeps it), or, where it is
not there, crops of the two made-up sample pages and the drawn ones of the start's check. Printed: the device; the
seconds until a helper said its device and until a network was loaded; the start's check of each reader
(`proof.check`) and the seconds its usual shapes took to ready; how many crops read otherwise there; for charspot the
largest difference of a reading's score; ms a read there and on the processor (median, p90, max); and what an NVIDIA
card's used memory rose by (NVIDIA's driver library, every program's: close the others), for the figures the start's
judgement counts (`taslation.ocr.place.VULKAN_CHARSPOT_MIB` and on). No line read, no crop and no picture is printed
or kept; nothing is written to the disk.

--busy: a thread busy in Python beside the reads, as the window's threads are beside a page. --exact-nar: nar in full
floats, in the helper of the other two. --backend cpu computes on ggml's processor backend: no GPU is touched.

Close TASlation first: the tool does not start beside a running one (`standin_viewer.refuse_beside_running`).

    python tools/ocr_ggml_bench.py
    python tools/ocr_ggml_bench.py --readers cpt --limit 200 --busy
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import threading
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

TOOL = "ocr_ggml_bench.py"
READERS = ("charspot", "nar", "cpt")
EDGE = 3  # px round an annotated box


def crops_of(dataset: Path | None, limit: int) -> tuple[str, list[Any]]:
    """What is read, in memory, and where it is from; *limit* (0: all) crops spread over it."""
    from PIL import Image

    import openmantra
    from taslation.ocr.ggml import proof

    out: list[Any] = []
    root = dataset or openmantra.DEFAULT_ROOT
    if (root / "annotation.json").is_file():
        said = "the annotated boxes of the OpenMantra pages"
        for page in openmantra.load(root):
            image = Image.open(page.image).convert("RGB")
            for bubble in page.bubbles:
                x0, y0, x1, y1 = bubble.box
                out.append(image.crop((max(0, x0 - EDGE), max(0, y0 - EDGE), x1 + EDGE, y1 + EDGE)))
    else:
        said = "crops of the sample pages and the drawn ones (no OpenMantra dataset)"
        for name in ("sample_page", "sample_page2"):
            image = Image.open(ROOT / "tests" / "fixtures" / f"{name}.png").convert("RGB")
            for left, top, w, h in ((.1, .05, 110, 220), (.4, .3, 90, 260), (.6, .6, 200, 120), (.2, .5, 60, 300),
                                    (.7, .1, 150, 150), (.05, .05, 400, 300)):
                x, y = int(image.width * left), int(image.height * top)
                out.append(image.crop((x, y, x + w, y + h)))
        out += proof.crops()
    step = len(out) / limit if 0 < limit < len(out) else 1
    return said, [out[int(i * step)] for i in range(int(len(out) / step))]


def used_mib() -> int | None:
    from taslation import devices

    found = devices.nvml_usage_mib()
    return found[1] if found is not None else None


def rose(before: int | None) -> str:
    now = used_mib()
    return "?" if before is None or now is None else f"{now - before:+d} MiB"


def times(ms: list[float]) -> str:
    ordered = sorted(ms)
    return f"{statistics.median(ms):.1f} / {ordered[int(0.9 * (len(ms) - 1))]:.1f} / {ordered[-1]:.0f} ms"


def engine_of(name: str, models: Path) -> Any:
    from taslation.config import OCR_CHARSPOT, OCR_NAR, third_reader

    if name == "charspot":
        from taslation.ocr.charspot import CharspotEngine

        return CharspotEngine(models / OCR_CHARSPOT.dirname)
    if name == "nar":
        from taslation.ocr.nar import NarEngine

        return NarEngine(models / OCR_NAR.dirname)
    from taslation.ocr.cpt import CptEngine

    return CptEngine(models / third_reader(models).dirname)


def measure(name: str, engine: Any, crops: list[Any]) -> bool:
    """One reader, there and here; whether every crop read the same."""
    from taslation.ocr.ggml import client, proof
    from taslation.ocr.place import VULKAN

    before, began = used_mib(), time.perf_counter()
    net = client.network(name, engine.model_dir)
    print(f"{name}: loaded in {time.perf_counter() - began:.2f} s, weights {net.sizes['weights_mib']:.0f} MiB in its "
          f"helper, the card {rose(before)}")
    held = {"there": (VULKAN, (net,)), "here": ("cpu", engine._cpu_models)}
    began = time.perf_counter()
    found = proof.check(engine._as(held["there"]), engine._as(held["here"]))
    print(f"  the start's check: {found.there_ms:.1f} ms there, {found.here_ms:.1f} here, "
          f"{found.why or 'it goes there'} ({time.perf_counter() - began:.2f} s in all)")
    began, shapes = time.perf_counter(), [sizes for network, sizes in client.usual() if network == name]
    for sizes in shapes:
        net.warm(*sizes)
    print(f"  {len(shapes)} usual shapes readied in {time.perf_counter() - began:.2f} s; graphs' memory "
          f"{net.sizes['graphs_mib']:.0f} MiB, the card {rose(before)}")

    ms: dict[str, list[float]] = {"there": [], "here": []}
    other, gap = 0, 0.0
    for crop in crops:
        read = {}
        for where, networks in held.items():
            engine._forced.held = networks
            began = time.perf_counter()
            read[where] = engine.read_chars(crop) if name == "charspot" else engine.read(crop)
            ms[where].append(1000 * (time.perf_counter() - began))
        engine._forced.held = None
        if name == "charspot":
            gap = max(gap, abs(read["there"].score - read["here"].score))
            read = {where: reading.text for where, reading in read.items()}
        other += read["there"] != read["here"]
    print(f"  {other} of {len(crops)} crops read otherwise there" +
          (f", the scores within {gap:.1e}" if name == "charspot" else ""))
    print(f"  median / p90 / max: there {times(ms['there'])}, here {times(ms['here'])}; the card {rose(before)}")
    return not other


def main(argv: list[str] | None = None) -> int:
    from taslation import threads
    from taslation.config import Settings

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--readers", nargs="+", choices=READERS, default=list(READERS))
    ap.add_argument("--dataset", type=Path, help="the OpenMantra folder (tools/openmantra.py's by default)")
    ap.add_argument("--limit", type=int, default=0, help="crops at the most, spread over the pages (0: all)")
    ap.add_argument("--models", type=Path, help="the models folder (the settings' by default)")
    ap.add_argument("--engine", default="", help="the folder with llama-server.exe and the ggml DLLs (engine\\ by default)")
    ap.add_argument("--backend", choices=("vulkan", "cpu"), default="vulkan")
    ap.add_argument("--busy", action="store_true", help="a thread busy in Python beside the reads")
    ap.add_argument("--exact-nar", action="store_true", help="nar in full floats")
    ap.add_argument("--beside-a-running-one", action="store_true", help="start beside a running TASlation")
    args = ap.parse_args(argv)
    if args.backend == "vulkan":
        import standin_viewer

        refused = standin_viewer.refuse_beside_running(TOOL, args.beside_a_running_one)
        if refused is not None:
            return refused
    os.environ["TASLATION_OCR_GGML"] = "cpu" if args.backend == "cpu" else ""
    threads.quick_switch()
    from taslation.ocr.ggml import client

    settings = Settings(engine_path=args.engine, **({"models_dir": args.models} if args.models else {}))
    if args.exact_nar:
        client.NETWORKS[client.NAR] = client.EXACT
    said, crops = crops_of(args.dataset, args.limit)
    engines = {name: engine_of(name, settings.models_dir) for name in args.readers}
    stop = threading.Event()
    try:
        before, began = used_mib(), time.perf_counter()
        device = client.device(settings)
        if device is None:
            print("no device: the engine folder without ggml-vulkan.dll, no Vulkan driver, or no graphics card")
            return 1
        print(f"{device.name}{', integrated' if device.integrated else ''}, {device.total_mib} MiB; said "
              f"{time.perf_counter() - began:.2f} s after the helper's start, the card {rose(before)}")
        print(f"{len(crops)} crops: {said}{'; beside a thread busy in Python' if args.busy else ''}")
        if args.busy:
            def busy() -> None:
                while not stop.is_set():
                    sum(range(1000))

            threading.Thread(target=busy, daemon=True).start()
        same = [measure(name, engine, crops) for name, engine in engines.items()]
        print(f"all: the card {rose(before)}")
        return 0 if all(same) else 2
    except client.HelperFailed as e:
        print(f"a helper failed: {e}")
        return 1
    finally:
        stop.set()
        client.close_all()


if __name__ == "__main__":
    raise SystemExit(main())
