"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the OCR readers, and the page's models, on the graphics card
through ggml's Vulkan backend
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

--readers layout lama: the page's two models instead, each through its helper against torch on the processor. The
layout model on each page (whole, as one unit): the boxes that count (`detect.layout.TEXT_SCORE`, `BUBBLE_SCORE`)
without one of their class there, the largest gap of a side in px and of a score, and ms there and
here. LaMa on windows of the pages at each of --windows px a side, a hole of a quarter
of the side in its middle: the first pass of the size, the largest difference of the picture (of 255), and ms.

--keep-warm WORK:SECONDS ...: what keeps the card ready for the next page (`taslation.gpuwake`), candidates against each
other. For each, --spells times: the work begun every SECONDS (start to start) for --spell seconds and nothing else,
then at once a read of nar's; the same again, then a pass of the layout model's. WORK: "stages1" to "stages4" (the
backbone's first stages on a white page that lies on the card), "layout" (a whole pass), "nar" (a read of an empty
crop). Beside them always: back to back ("none left idle"), and after --spell seconds of nothing. Printed: ms of the
work itself, of the read and of the pass (median and max), and the share of the time the card worked.

--busy: a thread busy in Python beside the reads, as the window's threads are beside a page. --exact-nar: nar in full
floats, in the helper of the other two. --backend cpu computes on ggml's processor backend: no GPU is touched.

Close TASlation first: the tool does not start beside a running one (`standin_viewer.refuse_beside_running`).

    python tools/ocr_ggml_bench.py
    python tools/ocr_ggml_bench.py --readers cpt --limit 200 --busy
    python tools/ocr_ggml_bench.py --readers layout lama
    python tools/ocr_ggml_bench.py --keep-warm stages1:0.15 stages2:0.15 stages3:0.15 stages4:0.15 layout:0.15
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
PAGE_MODELS = ("layout", "lama")
WINDOWS = (256, 512, 768)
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


def pages_of(dataset: Path | None, limit: int) -> Any:
    """The pages as arrays, one at a time from the disk; *limit* (0: all) spread over them."""
    import numpy as np
    from PIL import Image

    import openmantra

    root = dataset or openmantra.DEFAULT_ROOT
    if (root / "annotation.json").is_file():
        files = [page.image for page in openmantra.load(root)]
    else:
        files = [ROOT / "tests" / "fixtures" / f"{name}.png" for name in ("sample_page", "sample_page2")]
    step = len(files) / limit if 0 < limit < len(files) else 1
    for i in range(int(len(files) / step)):
        yield np.asarray(Image.open(files[int(i * step)]).convert("RGB"))


def loaded(name: str, folder: Path) -> tuple[Any, int | None]:
    """The network *name* in its helper, said; and the card's used memory before it."""
    from taslation.ocr.ggml import client

    before, began = used_mib(), time.perf_counter()
    net = client.network(name, folder)
    print(f"{name}: loaded in {time.perf_counter() - began:.2f} s, weights {net.sizes['weights_mib']:.0f} MiB in its "
          f"helper, the card {rose(before)}")
    return net, before


def measure_layout(models: Path, dataset: Path | None, limit: int) -> bool:
    from taslation.config import LAYOUT_MODEL
    from taslation.detect import layout
    from taslation.ocr.ggml import proof

    net, before = loaded("layout", models / LAYOUT_MODEL.dirname)
    model = layout.LayoutModel(models)
    model._load("cpu")
    began = time.perf_counter()
    net.warm(layout.SIZE, layout.SIZE)
    print(f"  the first pass {1000 * (time.perf_counter() - began):.0f} ms; graphs' memory "
          f"{net.sizes['graphs_mib']:.0f} MiB, the card {rose(before)}")
    ms: dict[str, list[float]] = {"there": [], "here": []}

    def least(kind: str) -> float:
        return layout.TEXT_SCORE if kind == layout.TEXT else layout.BUBBLE_SCORE

    count, other, alone, side, score = 0, 0, 0, 0.0, 0.0
    for page in pages_of(dataset, limit):
        found = []
        for where, run in (("there", lambda: model._through_ggml(page, net.read)),
                           ("here", lambda: model._forward(page))):
            began = time.perf_counter()
            found.append(run())
            ms[where].append(1000 * (time.perf_counter() - began))
        gaps = proof.boxes_apart(*found, least)
        count, other, alone = count + 1, other + bool(gaps[0]), alone + gaps[0]
        side, score = max(side, gaps[1]), max(score, gaps[2])
    print(f"  {count} pages: {alone} boxes on {other} of them without one of their class in the other; the others "
          f"within {side:.4f} px and {score:.1e} of a score")
    print(f"  median / p90 / max: there {times(ms['there'])}, here {times(ms['here'])}; "
          f"the card {rose(before)}")
    return not alone


def measure_lama(models: Path, dataset: Path | None, limit: int, windows: list[int]) -> bool:
    import numpy as np

    from taslation.config import LAMA_MODEL
    from taslation.render.lama import LamaInpainter

    folder = models / LAMA_MODEL.dirname
    net, before = loaded("lama", folder)
    here = LamaInpainter(folder / LAMA_MODEL.installed[0], "cpu")
    close = True
    for size in windows:
        hole = np.zeros((size, size), np.uint8)
        hole[3 * size // 8:5 * size // 8, 3 * size // 8:5 * size // 8] = 1
        began = time.perf_counter()
        net.warm(size, size)
        first = 1000 * (time.perf_counter() - began)
        gap, there_ms, here_ms = 0.0, [], []
        for page in pages_of(dataset, limit or 5):
            tall, wide = max(0, page.shape[0] - size) // 2, max(0, page.shape[1] - size) // 2
            part = page[tall:tall + size, wide:wide + size]
            cut = hole[:part.shape[0], :part.shape[1]]
            began = time.perf_counter()
            filled = net.read(part, cut, raw=True)[0]
            there_ms.append(1000 * (time.perf_counter() - began))
            began = time.perf_counter()
            want = here.raw(part, cut)
            here_ms.append(1000 * (time.perf_counter() - began))
            gap = max(gap, 255 * float(np.abs(filled - want).max()))
        close &= gap <= 2
        print(f"  {size} px: the first pass {first:.0f} ms; the picture within {gap:.4f} of 255 on {len(there_ms)} "
              f"windows; median / p90 / max: there {times(there_ms)}, here {times(here_ms)}; graphs' memory "
              f"{net.sizes['graphs_mib']:.0f} MiB, the card {rose(before)}")
    return close


def measure_keep_warm(models: Path, candidates: list[str], spell: float, spells: int) -> bool:
    import numpy as np

    from taslation.config import LAYOUT_MODEL, OCR_NAR
    from taslation.ocr.ggml import proof
    from taslation.ocr.nar import preprocess

    layout, _ = loaded("layout", models / LAYOUT_MODEL.dirname)
    nar, _ = loaded("nar", models / OCR_NAR.dirname)
    patches, _valid, _rows, _cols, h, w = preprocess(proof.crops()[0])
    blank = np.full((640, 640, 3), 255, np.uint8)

    def read() -> None:
        nar.read(patches[:h * w], h=h, w=w)

    works = {"layout": lambda: layout.read(blank), "nar": read,
             **{f"stages{n}": lambda n=n: layout.wake(n) for n in range(1, 5)}}
    timed = {"nar's read": read, "the layout model's pass": works["layout"]}
    asked = []
    for candidate in candidates:
        name, _, every = candidate.partition(":")
        if name not in works:
            print(f"no such work: {candidate}")
            return False
        asked.append((candidate, works[name], float(every or 0.15)))

    def ms(run: Any) -> float:
        began = time.perf_counter()
        run()
        return 1000 * (time.perf_counter() - began)

    for run in works.values():  # (compiled before anything is timed)
        for _ in range(3):
            run()
    for name, run in timed.items():
        print(f"  {name}, back to back: {times([ms(run) for _ in range(20)])}")
    for candidate, work, every in [(f"{spell:g} s of nothing", None, 0.0), *asked]:
        took: list[float] = []
        found: dict[str, list[float]] = {name: [] for name in timed}
        for _ in range(spells):
            for name, run in timed.items():
                end = time.perf_counter() + spell
                while (began := time.perf_counter()) < end:
                    if work is None:
                        time.sleep(spell)
                        continue
                    took.append(ms(work))
                    time.sleep(max(0.0, every - (time.perf_counter() - began)))
                found[name].append(ms(run))
        share = 100 * sum(took) / 1000 / (2 * spells * spell)
        said = f"work {times(took)}, {share:.0f} % of the time; " if took else ""
        print(f"  {candidate}: {said}" + "; ".join(f"{name} {times(ms_)}" for name, ms_ in found.items()))
    return True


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
    ap.add_argument("--readers", nargs="+", choices=READERS + PAGE_MODELS, default=list(READERS))
    ap.add_argument("--dataset", type=Path, help="the OpenMantra folder (tools/openmantra.py's by default)")
    ap.add_argument("--limit", type=int, default=0, help="crops (or pages) at the most, spread over them "
                    "(0: all; LaMa: 5 windows a size)")
    ap.add_argument("--windows", type=int, nargs="+", default=list(WINDOWS), help="LaMa's window sizes, px")
    ap.add_argument("--keep-warm", nargs="+", metavar="WORK:SECONDS", help="compare what keeps the card ready")
    ap.add_argument("--spell", type=float, default=4.0, help="s of a keep-warm before what it is timed by")
    ap.add_argument("--spells", type=int, default=5, help="how often each is tried")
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
    readers = [] if args.keep_warm else [name for name in args.readers if name in READERS]
    said, crops = crops_of(args.dataset, args.limit) if readers else ("", [])
    engines = {name: engine_of(name, settings.models_dir) for name in readers}
    stop = threading.Event()
    try:
        before, began = used_mib(), time.perf_counter()
        device = client.device(settings)
        if device is None:
            print("no device: the engine folder without ggml-vulkan.dll, no Vulkan driver, or no graphics card")
            return 1
        print(f"{device.name}{', integrated' if device.integrated else ''}, {device.total_mib} MiB; said "
              f"{time.perf_counter() - began:.2f} s after the helper's start, the card {rose(before)}")
        if readers or args.busy:
            print(f"{len(crops)} crops: {said}{'; beside a thread busy in Python' if args.busy else ''}")
        if args.busy:
            def busy() -> None:
                while not stop.is_set():
                    sum(range(1000))

            threading.Thread(target=busy, daemon=True).start()
        same = [measure(name, engine, crops) for name, engine in engines.items()]
        if args.keep_warm:
            return 0 if measure_keep_warm(settings.models_dir, args.keep_warm, args.spell, args.spells) else 1
        if "layout" in args.readers:
            same.append(measure_layout(settings.models_dir, args.dataset, args.limit))
        if "lama" in args.readers:
            same.append(measure_lama(settings.models_dir, args.dataset, args.limit, args.windows))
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
