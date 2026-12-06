"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the OCR readers against each other, alone and in combinations.

Every annotated text box is cut as the pipeline cuts it: the page goes through the pipeline's reading path
(`Pipeline.process`, nothing translated, no cache), and the crop the readers were given for each region is kept
(`Pipeline._chosen`: the region's text box padded within the region, a light bubble's `_ocr_view`, a slanted
region turned upright where charspot read it surer so, a dark one inverted) - the crop of `Pipeline._settle`, where
all three read, else of its last `Pipeline._read`. Regions and annotated boxes are paired one to one at an IoU of 0.5
or more (the bubble box or the lettering box, `openmantra_eval.match`); an annotated box no region matched is cut as
it is annotated (``gold-box``). Every reader named reads every crop (``--readers``), and the combinations
(``--combos``) are scored on those readings: exact match and character error rate after `ocr_gold.norm`, and the
share read right in their characters alone (`content`: the marks and the size of kana left out), by length band, by
the region's kind and the rest; how often a combination asks its third reader and how often that changes its answer
for the better or the worse; time a crop and a page (every combination counts charspot, the gate, on every crop), GPU
memory and load time. Numbers only: no text of a page is printed.

    python tools/ocr_knockout.py sample                       # the sample set (OpenMantra), the program's readers
    python tools/ocr_knockout.py sample --crops DIR           # crops kept in DIR and reused (the sample set only)
    python tools/ocr_knockout.py sample --readers charspot,nar,cpt,nar-preview --device cuda --time
    python tools/ocr_knockout.py gold --book "<title> 1巻"     # a book's gold file (ocr_gold.py), numbers only
    python tools/ocr_knockout.py readers                      # the readers it knows

Combinations (``--combos``, comma-separated words joined by ``;``): a reader's name alone; ``pair:A,B`` (today's first
step alone: A's reading, and "asked" counts the crops where A and B differ, which a third reader would settle);
``agree:A,B,C`` (today's rule, `taslation.ocr.readers.agree`: C asked where A and B differ, the medoid of the three,
ties to A then B); ``pick:A,B,C`` (C asked there, and the one of A and B closer to it stands: C a tie-break only);
``third:A,B,C`` (C asked there, and C's reading stands); ``conf:A,C@T`` (A, and C asked where A's own confidence is
under T: C's reading stands). The default: the program's three alone, ``pair:charspot,nar``,
``agree:charspot,nar,cpt``, ``pick:charspot,nar,cpt``, ``third:charspot,nar,cpt``, ``conf:nar,cpt@0.9``.

The candidates' weights are looked for in ``--candidates`` (default: ``TASLATION_OCR_CANDIDATES``, else
``~/.taslation/ocr-candidates``), one folder each; ``--extra DIR`` adds candidate modules kept outside the repository
(``tools/ocrbench/candidates.py``).
A gold file is a real book's text: in ``gold`` mode nothing but numbers is printed or written, no
crop is kept and no reading is cached. The sample set's crops (``--crops``), readings (``--readings``) and
difference sheets (``--sheet``) are its pages' text and pixels (CC BY-NC): keep them in a scratch folder, never in
the repository. The network guard is installed before anything else, and what it saw is said at the end.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from ocr_gold import cer, norm  # noqa: E402 - the gold-set scorer's CER and normalisation
from taslation import netguard  # noqa: E402

BANDS = ((1, 2), (3, 10), (11, 30), (31, 10_000))
BUBBLE_KINDS = ("bubble", "dark-bubble")
BLOCK_KINDS = ("text-on-page", "text-on-dark")
LOOSE_KINDS = ("text", "text-dark")
DEFAULT_COMBOS = ("charspot;nar;cpt;pair:charspot,nar;agree:charspot,nar,cpt;pick:charspot,nar,cpt;"
                  "third:charspot,nar,cpt;conf:nar,cpt@0.9")
WARM = 3  # crops read before the timed ones, on each device


def default_candidates() -> Path:
    """``TASLATION_OCR_CANDIDATES``, else ``~/.taslation/ocr-candidates`` (beside the sample set's ``datasets``)."""
    env = os.environ.get("TASLATION_OCR_CANDIDATES")
    return Path(env) if env else Path.home() / ".taslation" / "ocr-candidates"


# ------------------------------------------------------------------------------------------------ the crops
@dataclass
class Crop:
    key: str  # where it comes from: "<series>/<page>/<i>" or "screen <n>/<i>"
    page: str  # its page ("<series>/<page>", "screen <n>"): the per-page times
    gold: str  # the annotated text
    kind: str  # the pipeline's region kind, "gold-box" where no region matched
    status: str  # the region's status after the pipeline ("untranslated": charspot's gate let it through)
    turned: bool  # read turned upright (a slanted region)
    gold_kind: str = ""  # the gold file's kind (gold mode)
    image: Any = field(default=None, repr=False)  # PIL image, in memory

    @property
    def length(self) -> int:
        return len(norm(self.gold))


def recording_pipeline(settings: Any, ocr: Any) -> Any:
    """A `Pipeline` that keeps, per region, the crop its readers were given (`Pipeline._chosen`): the one
    `Pipeline._settle` read, else the last one `Pipeline._read` read; ``seen`` maps id(region) to (crop, turned)."""
    from taslation.pipeline import Pipeline

    class Recording(Pipeline):
        def __init__(self, *a: Any, **k: Any):
            super().__init__(*a, **k)
            self.seen: dict[int, tuple[Any, bool, str]] = {}
            self.held: list[Any] = []  # (the regions recorded, so that their ids are not reused meanwhile)

        def _keep(self, r: Any, chosen: Any, how: str) -> None:
            if how == "read" and self.seen.get(id(r), (None, False, ""))[2] == "settled":
                return
            self.seen[id(r)] = (chosen[0].copy(), bool(chosen[2]), how)
            self.held.append(r)

        def _settle(self, rgb: Any, r: Any, box: Any, reading: Any, view: Any = None) -> Any:
            chosen = self._chosen(rgb, r, box, view)
            if chosen is not None:
                self._keep(r, chosen, "settled")
            return super()._settle(rgb, r, box, reading, view)

        def _read(self, rgb: Any, r: Any, box: Any, view: Any = None) -> Any:
            chosen = self._chosen(rgb, r, box, view)
            if chosen is not None:
                self._keep(r, chosen, "read")
            return super()._read(rgb, r, box, view)

    return Recording(settings, ocr=ocr, translator=None, cache=None)


def page_crops(pipe: Any, image: Any, items: Sequence[dict[str, Any]], page: str, iou: float = 0.5) -> list[Crop]:
    """The crops of one page's annotated *items* (``box``, ``text``, ``kind``): through the pipeline (`page_crops`'
    module docstring), or the annotated box where no region matched it."""
    from openmantra_eval import match

    pipe.seen.clear()
    pipe.held.clear()
    res = pipe.process(image, translate=False, use_cache=False)
    regions = [r for r in res.regions if id(r) in pipe.seen]
    pairs = match([tuple(it["box"]) for it in items], [(r.bbox, r.text_box) for r in regions], iou)
    by_item = {gi: regions[ri] for gi, ri, _v in pairs}
    w, h = image.size
    out: list[Crop] = []
    for gi, it in enumerate(items):
        if not norm(it["text"]):
            continue
        r = by_item.get(gi)
        if r is not None:
            crop, turned, _how = pipe.seen[id(r)]
            out.append(Crop(f"{page}/{gi}", page, it["text"], r.kind, r.status, turned, it.get("kind", ""), crop))
            continue
        x0, y0, x1, y1 = (int(v) for v in it["box"])
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        out.append(Crop(f"{page}/{gi}", page, it["text"], "gold-box", "", False, it.get("kind", ""),
                        image.crop((x0, y0, x1, y1))))
    pipe.seen.clear()
    pipe.held.clear()
    return out


def settings_for(args: argparse.Namespace) -> Any:
    from taslation.config import Settings

    s = Settings()
    if getattr(args, "margins", None):
        s.margins = tuple(int(v) for v in args.margins.split(","))
    s.detect_model = args.detect_model
    s.slant_text = not args.no_slant
    s.validate()
    return s


def pipeline_readers(s: Any, device: str) -> Any:
    """The application's `Readers` for the crop pass, on *device* (``ocr_runs_on`` set so: the readings, and so the
    gate and the crops chosen, are the same on either)."""
    from taslation.ocr import Readers

    if device == "cuda":
        s.ocr_runs_on = "gpu"
        return Readers(s.models_dir, s.ocr_threads, settings=s)
    return Readers(s.models_dir, s.ocr_threads)


def collect_sample(args: argparse.Namespace) -> list[Crop]:
    import openmantra

    pages = openmantra.load(args.root, args.series)
    groups = openmantra.by_series(pages)
    if args.pages:
        groups = {k: v[: args.pages] for k, v in groups.items()}
    s = settings_for(args)
    pipe = recording_pipeline(s, pipeline_readers(s, args.crop_device))
    crops: list[Crop] = []
    began = time.monotonic()
    for series, group in groups.items():
        for page in group:
            image = page.open()
            items = [{"box": b.box, "text": b.ja} for b in page.bubbles]
            crops += page_crops(pipe, image, items, f"{series}/{page.index}", args.iou)
            del image
        print(f"  crops of {series}: {sum(c.page.startswith(series + '/') for c in crops)}", flush=True)
    print(f"{len(crops)} crops from {sum(len(g) for g in groups.values())} pages in {time.monotonic() - began:.0f} s",
          flush=True)
    return crops


def collect_gold(args: argparse.Namespace) -> list[Crop]:
    from dev_frames import screens
    from ocr_gold import load_gold

    gold = load_gold(args.book)
    by_screen: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for it in gold["items"]:
        by_screen[int(it["screen"])].append(it)
    s = settings_for(args)
    pipe = recording_pipeline(s, pipeline_readers(s, args.crop_device))
    crops: list[Crop] = []
    began = time.monotonic()
    n = 0
    for screen, img in screens(args.book):
        if args.limit and n >= args.limit:
            break
        n += 1
        crops += page_crops(pipe, img, by_screen.get(screen, []), f"screen {screen}", args.iou)
    print(f"{len(crops)} crops of gold items with text from {n} screens in {time.monotonic() - began:.0f} s",
          flush=True)
    return crops


def scaled(crops: Sequence[Crop], factor: float) -> list[Crop]:
    """*crops* reduced by *factor* (Lanczos; the stand-in's capture scale is about 0.73)."""
    from PIL import Image

    out = []
    for c in crops:
        w, h = c.image.size
        size = (max(2, round(w * factor)), max(2, round(h * factor)))
        out.append(Crop(c.key, c.page, c.gold, c.kind, c.status, c.turned, c.gold_kind,
                        c.image.resize(size, Image.Resampling.LANCZOS)))
    return out


def save_crops(folder: Path, crops: Sequence[Crop]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, c in enumerate(crops):
        name = f"{i:05d}.png"
        c.image.save(folder / name)
        row = {k: getattr(c, k) for k in ("key", "page", "gold", "kind", "status", "turned", "gold_kind")}
        row["file"] = name
        rows.append(row)
    (folder / "manifest.json").write_text(json.dumps({"crops": rows}, ensure_ascii=False, indent=0), encoding="utf-8")


def load_crops(folder: Path) -> list[Crop]:
    from PIL import Image

    rows = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))["crops"]
    out = []
    for row in rows:
        with Image.open(folder / row.pop("file")) as im:
            out.append(Crop(**row, image=im.convert("RGB")))
    return out


def crops_digest(crops: Sequence[Crop]) -> str:
    h = hashlib.sha1()
    for c in crops:
        h.update(c.key.encode())
        h.update(hashlib.sha1(c.image.tobytes()).digest())
        h.update(repr(c.image.size).encode())
    return h.hexdigest()[:16]


# ------------------------------------------------------------------------------------------------ the readings
@dataclass
class Run:
    """What one reader did on the crops on one device."""

    name: str
    device: str
    texts: list[str]
    confs: list[float | None]
    ms: list[float]  # each crop's read, as `Reader.read`
    load_s: float = 0.0  # loaded on the CPU
    to_s: float = 0.0  # its copy to the GPU (with the CUDA graphs of the program's readers)
    gpu_mib: float = 0.0  # torch's reserved memory at the peak over the reads, above what it held before the copy
    gpu_weights_mib: float = 0.0  # ... right after the copy
    timed_ms: list[float] = field(default_factory=list)  # as `Reader.read_timed` (the program's readers: their engines)
    timed_differ: int = 0  # crops whose `read_timed` text was not `read`'s
    limit: int | None = None
    first_ms: float = 0.0  # the first read after the load (weights mapped in from the disk, kernels made ready)


def run_reader(name: str, crops: Sequence[Crop], device: str, models_dir: Path, candidates_dir: Path,
               timed: bool) -> Run:
    import ocrbench

    reader, load_s = ocrbench.load(name, models_dir, candidates_dir)
    run = Run(name, device, [], [], [], load_s=load_s, limit=reader.limit)
    try:
        if device == "cuda":
            import torch

            from taslation.ocr.place import give_back

            give_back()
            before = torch.cuda.memory_reserved()
            torch.cuda.reset_peak_memory_stats()
            t0 = time.perf_counter()
            reader.to("cuda")
            ocrbench.sync("cuda")
            run.to_s = time.perf_counter() - t0
            run.gpu_weights_mib = (torch.cuda.memory_reserved() - before) / 2**20
        for k, c in enumerate(crops[:WARM]):
            t0 = time.perf_counter()
            reader.read(c.image)
            ocrbench.sync(device)
            if k == 0:
                run.first_ms = 1000 * (time.perf_counter() - t0)
        for c in crops:
            t0 = time.perf_counter()
            got = reader.read(c.image)
            ocrbench.sync(device)
            run.ms.append(1000 * (time.perf_counter() - t0))
            run.texts.append(got.text)
            run.confs.append(got.conf)
        if timed and reader.program:
            for c in crops[:WARM]:
                reader.read_timed(c.image)
            for c, text in zip(crops, run.texts):
                t0 = time.perf_counter()
                got = reader.read_timed(c.image)
                ocrbench.sync(device)
                run.timed_ms.append(1000 * (time.perf_counter() - t0))
                run.timed_differ += got.text != text
        if device == "cuda":
            import torch

            run.gpu_mib = (torch.cuda.max_memory_reserved() - before) / 2**20
    finally:
        reader.close()
        del reader
        if device == "cuda":
            from taslation.ocr.place import give_back

            give_back()
    return run


def runs_for(names: Sequence[str], crops: Sequence[Crop], args: argparse.Namespace,
             cache: Path | None) -> dict[str, Run]:
    digest = crops_digest(crops)
    out: dict[str, Run] = {}
    for name in names:
        path = cache / f"{name}-{args.device}-{digest}.json" if cache is not None else None
        if path is not None and path.exists() and not args.fresh:
            data = json.loads(path.read_text(encoding="utf-8"))
            out[name] = Run(**data)
            print(f"  {name}: readings from {path.name}", flush=True)
            continue
        t0 = time.monotonic()
        run = run_reader(name, crops, args.device, Path(args.models), Path(args.candidates), args.time)
        print(f"  {name} on {args.device}: {len(crops)} crops in {time.monotonic() - t0:.0f} s, "
              f"{statistics.mean(run.ms):.1f} ms a crop, loaded in {run.load_s:.1f} s"
              + (f", to the GPU in {run.to_s:.1f} s, {run.gpu_mib:.0f} MiB at the peak"
                 if args.device == "cuda" else "")
              + (f"; engines {statistics.mean(run.timed_ms):.1f} ms a crop, {run.timed_differ} texts differ"
                 if run.timed_ms else ""), flush=True)
        out[name] = run
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(run), ensure_ascii=False), encoding="utf-8")
    return out


# ------------------------------------------------------------------------------------------------ the combinations
@dataclass
class Answer:
    """A combination's answers: its text per crop, the readers it used per crop (charspot, the gate, always), whether it
    asked its third reader, and its answer without that reader (the first step's)."""

    spec: str
    texts: list[str]
    used: list[tuple[str, ...]]
    asked: list[bool] | None = None
    before: list[str] | None = None


def _medoid(readings: list[str]) -> str:
    from taslation.ocr.readers import medoid

    return medoid(readings)


def _same(a: str, b: str) -> bool:
    from taslation.ocr.readers import normal

    return normal(a) == normal(b)


def _closer(a: str, b: str, c: str) -> str:
    """Of *a* and *b*, the one closer to *c* (`readers.distance`); a tie goes to *b*."""
    from taslation.ocr.readers import distance, normal

    return a if distance(normal(a), normal(c)) < distance(normal(b), normal(c)) else b


def combine(spec: str, runs: dict[str, Run], n: int) -> Answer:
    def texts(name: str) -> list[str]:
        if name not in runs:
            raise SystemExit(f"--combos {spec}: the reader {name} was not run (--readers)")
        return runs[name].texts

    def gate(*names: str) -> tuple[str, ...]:
        return tuple(dict.fromkeys(("charspot", *names)))

    if ":" not in spec:
        t = texts(spec)
        return Answer(spec, list(t), [gate(spec)] * n)
    how, rest = spec.split(":", 1)
    if how == "conf":
        pair, threshold = rest.split("@")
        a, c = pair.split(",")
        ta, tc, conf = texts(a), texts(c), runs[a].confs
        asked = [(conf[i] is None or conf[i] < float(threshold)) for i in range(n)]
        return Answer(spec, [tc[i] if asked[i] else ta[i] for i in range(n)],
                      [gate(a, c) if asked[i] else gate(a) for i in range(n)], asked, list(ta))
    names = rest.split(",")
    if how == "pair":
        a, b = names
        ta, tb = texts(a), texts(b)
        return Answer(spec, list(ta), [gate(a, b)] * n, [not _same(ta[i], tb[i]) for i in range(n)], list(ta))
    a, b, c = names
    ta, tb, tc = texts(a), texts(b), texts(c)
    asked = [not _same(ta[i], tb[i]) for i in range(n)]
    out = []
    for i in range(n):
        if not asked[i]:
            out.append(ta[i])
        elif how == "agree":
            out.append(_medoid([ta[i], tb[i], tc[i]]))
        elif how == "pick":
            out.append(_closer(ta[i], tb[i], tc[i]))
        elif how == "third":
            out.append(tc[i])
        else:
            raise SystemExit(f"unknown combination {how!r} in {spec!r}")
    return Answer(spec, out, [gate(a, b, c) if asked[i] else gate(a, b) for i in range(n)], asked, list(ta))


# ------------------------------------------------------------------------------------------------ scoring
def band_of(length: int) -> str:
    for lo, hi in BANDS:
        if lo <= length <= hi:
            return f"{lo}-{hi}" if hi < 10_000 else f"{lo}+"
    return "0"


def kind_group(c: Crop) -> str:
    if c.kind in BUBBLE_KINDS:
        return "bubble"
    if c.kind in BLOCK_KINDS:
        return "closed block"
    if c.kind in LOOSE_KINDS:
        return "loose text"
    if c.kind == "gold-box":
        return "no region (gold box)"
    return c.kind


def subsets(crops: Sequence[Crop]) -> list[tuple[str, list[int]]]:
    """The subsets every combination is scored on: all, by length band, by kind group, by the gate, the hard ones."""
    idx = list(range(len(crops)))
    out = [("all", idx)]
    for lo, hi in BANDS:
        out.append((f"len {band_of(lo)}", [i for i in idx if lo <= crops[i].length <= hi]))
    for group in sorted({kind_group(c) for c in crops}):
        out.append((f"kind {group}", [i for i in idx if kind_group(crops[i]) == group]))
    if any(c.gold_kind for c in crops):
        for gk in sorted({c.gold_kind for c in crops if c.gold_kind}):
            out.append((f"gold kind {gk}", [i for i in idx if crops[i].gold_kind == gk]))
    out.append(("gate passed", [i for i in idx if crops[i].status == "untranslated"]))
    out.append(("gate not passed",
                [i for i in idx if crops[i].kind != "gold-box" and crops[i].status != "untranslated"]))
    out.append(("outside bubbles", [i for i in idx if kind_group(crops[i]) in ("closed block", "loose text")]))
    out.append(("slanted (turned)", [i for i in idx if crops[i].turned]))
    return [(name, sub) for name, sub in out if sub]


_SMALL_KANA = str.maketrans("ぁぃぅぇぉっゃゅょゎゕゖァィゥェォッャュョヮヵヶ", "あいうえおつやゆよわかけアイウエオツヤユヨワカケ")
_MARKS = re.compile(r"[!?.\-~ー・。、,「」『』()\[\]─━]")


def content(text: str) -> str:
    """*text*'s characters alone: `norm`, small kana as large ones, and the marks a line is written with left out (! ?
    dots, long marks and dashes, waves, brackets) - what is read, whatever the counts and sizes of its marks. A sample
    set's annotation and the readers write those marks by conventions of their own: on 98 crops where the leading
    readers differed and were looked at by eye, 13 gold lines were wrong, 11 of them in the count of their marks."""
    return _MARKS.sub("", norm(text).translate(_SMALL_KANA))


def score(texts: Sequence[str], crops: Sequence[Crop], sub: Sequence[int]) -> dict[str, float]:
    cers = [cer(texts[i], crops[i].gold) for i in sub]
    exact = sum(norm(texts[i]) == norm(crops[i].gold) for i in sub)
    same = sum(content(texts[i]) == content(crops[i].gold) for i in sub)
    n = len(sub)
    if not n:
        return {"n": 0, "exact": 0.0, "cer": 0.0, "cer_raw": 0.0, "content": 0.0}
    return {"n": n, "exact": 100 * exact / n, "cer": 100 * sum(min(1.0, c) for c in cers) / n,
            "cer_raw": 100 * sum(cers) / n, "content": 100 * same / n}


def third_effect(ans: Answer, crops: Sequence[Crop]) -> dict[str, int]:
    """How often the third reader was asked, and how its answer compares with the first step's (better: a lower CER
    against the gold, worse: higher, changed: a different text; gained: its characters now right and not before, by
    `content`, lost: the other way)."""
    if ans.asked is None or ans.before is None:
        return {}
    asked = [i for i, a in enumerate(ans.asked) if a]
    changed = [i for i in asked if not _same(ans.texts[i], ans.before[i])]
    better = sum(cer(ans.texts[i], crops[i].gold) < cer(ans.before[i], crops[i].gold) for i in changed)
    worse = sum(cer(ans.texts[i], crops[i].gold) > cer(ans.before[i], crops[i].gold) for i in changed)
    right = [(content(ans.texts[i]) == content(crops[i].gold), content(ans.before[i]) == content(crops[i].gold))
             for i in changed]
    return {"asked": len(asked), "changed": len(changed), "better": better, "worse": worse,
            "even": len(changed) - better - worse, "gained": sum(now and not was for now, was in right),
            "lost": sum(was and not now for now, was in right)}


def times(ans: Answer, runs: dict[str, Run], crops: Sequence[Crop], engines: bool) -> dict[str, float]:
    """A combination's time: a crop's mean, a page's mean (the crops of a page summed), from each reader's reads of the
    crops it was used on (*engines*: the engines' times where they were taken)."""
    def ms(name: str, i: int) -> float:
        run = runs[name]
        return run.timed_ms[i] if engines and run.timed_ms else run.ms[i]

    per_crop = [sum(ms(name, i) for name in ans.used[i] if name in runs) for i in range(len(crops))]
    pages: dict[str, float] = defaultdict(float)
    for i, c in enumerate(crops):
        pages[c.page] += per_crop[i]
    return {"crop_ms": statistics.mean(per_crop), "crop_p90_ms": sorted(per_crop)[int(0.9 * (len(per_crop) - 1))],
            "page_ms": statistics.mean(pages.values()), "pages": len(pages)}


def report(crops: Sequence[Crop], runs: dict[str, Run], combos: Sequence[str], engines: bool) -> dict[str, Any]:
    n = len(crops)
    answers = [combine(spec, runs, n) for spec in combos]
    subs = subsets(crops)
    out: dict[str, Any] = {"crops": n, "pages": len({c.page for c in crops}),
                           "subsets": {name: len(sub) for name, sub in subs}, "combos": {}}
    print(f"\n{n} crops on {out['pages']} pages; kinds: "
          + ", ".join(f"{k} {v}" for k, v in sorted(Counter(kind_group(c) for c in crops).items()))
          + f"; {sum(c.status == 'untranslated' for c in crops)} passed charspot's gate; "
          f"{sum(c.turned for c in crops)} read turned upright", flush=True)
    width = max(len(a.spec) for a in answers)
    for name, sub in subs:
        print(f"\n[{name}] n {len(sub)}    exact %  /  CER % (capped at 1 a line)  /  content %")
        for a in answers:
            sc = score(a.texts, crops, sub)
            out["combos"].setdefault(a.spec, {})[name] = sc
            print(f"  {a.spec:{width}}  {sc['exact']:6.1f}  {sc['cer']:6.2f}  {sc['content']:6.1f}")
    print("\nthird reader: asked / changed (CER better, worse, even; content gained, lost); time a crop, a crop at the "
          "90th percentile and a page (ms, charspot counted on every crop)")
    for a in answers:
        eff = third_effect(a, crops)
        tm = times(a, runs, crops, engines)
        out["combos"][a.spec]["third"] = eff
        out["combos"][a.spec]["time"] = tm
        said = (f"asked {eff['asked']:4} ({100 * eff['asked'] / n:4.1f} %), changed {eff['changed']:3} "
                f"(+{eff['better']} -{eff['worse']} ={eff['even']}; +{eff['gained']} -{eff['lost']})"
                if eff else " " * 56)
        print(f"  {a.spec:{width}}  {said}   {tm['crop_ms']:7.1f} {tm['crop_p90_ms']:7.1f} {tm['page_ms']:8.1f}")
    print("\nreaders: load s (CPU), first read ms, to the GPU s, torch GPU MiB (after the copy / at the peak), ms a "
          "crop (mean, median), engines' ms, limit")
    out["readers"] = {}
    for name, run in runs.items():
        row = {"device": run.device, "load_s": round(run.load_s, 2), "first_ms": round(run.first_ms),
               "to_s": round(run.to_s, 2),
               "gpu_weights_mib": round(run.gpu_weights_mib), "gpu_mib": round(run.gpu_mib),
               "ms_mean": round(statistics.mean(run.ms), 2), "ms_median": round(statistics.median(run.ms), 2),
               "engine_ms_mean": round(statistics.mean(run.timed_ms), 2) if run.timed_ms else None,
               "engine_texts_differ": run.timed_differ, "limit": run.limit,
               "over_limit": sum(1 for c in crops if run.limit and c.length > run.limit)}
        out["readers"][name] = row
        print(f"  {name:22} {row['load_s']:6.1f} {row['first_ms']:6} {row['to_s']:6.1f} {row['gpu_weights_mib']:6} "
              f"{row['gpu_mib']:6} "
              f"{row['ms_mean']:8.1f} {row['ms_median']:8.1f} "
              f"{row['engine_ms_mean'] if row['engine_ms_mean'] is not None else '-':>8} "
              f"{run.limit or '-':>4}" + (f" ({row['over_limit']} crops longer)" if row["over_limit"] else ""))
    return out


# ------------------------------------------------------------------------------------------------ sheets (sample only)
def sheets(folder: Path, crops: Sequence[Crop], runs: dict[str, Run], names: Sequence[str], scale: int = 3,
           only_differ: bool = True, limit: int = 400) -> int:
    """Per crop where *names* do not all read alike: the crop at *scale* and every reading under it, with the gold
    (`folder`/NNNNN.png, and ``index.json``). The sample set only."""
    from PIL import Image, ImageDraw, ImageFont

    from taslation.config import Settings

    font_path = Path(Settings().models_dir) / "fonts" / "NotoSansJP[wght].ttf"
    font = ImageFont.truetype(str(font_path), 22) if font_path.exists() else ImageFont.load_default()
    folder.mkdir(parents=True, exist_ok=True)
    index = []
    made = 0
    for i, c in enumerate(crops):
        texts = [runs[n].texts[i] for n in names]
        if only_differ and len({norm(t) for t in texts}) <= 1:
            continue
        w, h = c.image.size
        big = c.image.resize((w * scale, h * scale), Image.Resampling.NEAREST)
        lines = [f"gold  {c.gold}"] + [f"{n:14} {t}   (cer {cer(t, c.gold):.2f})" for n, t in zip(names, texts)]
        lines.append(f"{c.key} kind {c.kind} status {c.status} turned {c.turned}")
        text_w = max(int(font.getlength(line)) for line in lines) + 20
        sheet = Image.new("RGB", (max(big.width, text_w) + 20, big.height + 30 * len(lines) + 30), "white")
        sheet.paste(big, (10, 10))
        draw = ImageDraw.Draw(sheet)
        for k, line in enumerate(lines):
            draw.text((10, big.height + 20 + 30 * k), line, fill="black", font=font)
        sheet.save(folder / f"{made:05d}.png")
        index.append({"file": f"{made:05d}.png", "crop": i, "key": c.key, "gold": c.gold,
                      "readings": dict(zip(names, texts)), "kind": c.kind})
        made += 1
        if made >= limit:
            break
    (folder / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return made


# ------------------------------------------------------------------------------------------------ the command
def _common(p: argparse.ArgumentParser) -> None:
    from taslation.config import Settings

    p.add_argument("--readers", default="charspot,nar,cpt", help="the readers to run, comma-separated (see 'readers')")
    p.add_argument("--combos", default=DEFAULT_COMBOS, help="the combinations to score, ';'-separated (module doc)")
    p.add_argument("--device", choices=("cpu", "cuda"), default="cpu", help="where the readers read (default cpu)")
    p.add_argument("--crop-device", choices=("cpu", "cuda"), default="cpu",
                   help="where the pipeline reads for the crops (the same crops either way)")
    p.add_argument("--time", action="store_true",
                   help="also time the program's readers through their engines (CUDA graphs on the GPU)")
    p.add_argument("--engines", action="store_true", help="the combinations' times from the engines' reads (--time)")
    p.add_argument("--scale", type=float, default=0.0, help="read the crops reduced by this factor (e.g. 0.73)")
    p.add_argument("--detect-model", choices=("auto", "on", "off"), default="on",
                   help="the setting of that name for the pipeline's pass (default on: the layout model, as the "
                        "application on a computer with a GPU; ocr_gold.py's default is off)")
    p.add_argument("--no-slant", action="store_true", help="slant_text off")
    p.add_argument("--iou", type=float, default=0.5, help="least overlap for a region to count as an annotated box")
    p.add_argument("--models", default=str(Settings().models_dir), help="the program's models folder")
    p.add_argument("--candidates", default=str(default_candidates()), help="the candidates' weights")
    p.add_argument("--extra", type=Path, help="a folder of more candidate modules (cand_*.py) kept outside the "
                                              "repository (TASLATION_OCR_EXTRA)")
    p.add_argument("--json", type=Path, help="write the numbers here (no text)")


def main(argv: list[str] | None = None) -> int:
    netguard.install()
    netguard.record_allowed(True)
    # the candidates loaded through transformers read their local folders only, never the hub (set before any of them
    # imports it: they are imported when the first reader loads)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sample", help="the sample set (OpenMantra)")
    _common(p)
    p.add_argument("--root", type=Path, default=None, help="the dataset folder (openmantra.py's default)")
    p.add_argument("--series", action="append", help="only this series (repeatable)")
    p.add_argument("--pages", type=int, default=0, help="only the first N pages of every series")
    p.add_argument("--crops", type=Path, help="keep the crops here and reuse them (a scratch folder)")
    p.add_argument("--readings", type=Path, help="keep each reader's readings here and reuse them (a scratch folder)")
    p.add_argument("--fresh", action="store_true", help="read again even where --readings has the readings")
    p.add_argument("--sheet", type=Path, help="difference sheets of the readers named in --sheet-readers here")
    p.add_argument("--sheet-readers", default="", help="the readers the sheets compare (default: all run)")
    p = sub.add_parser("gold", help="a book's gold file (tools/ocr_gold.py), numbers only")
    _common(p)
    p.add_argument("--book", required=True)
    p.add_argument("--margins", default="0,85,0,0", help="capture margins the snapshots were taken with")
    p.add_argument("--limit", type=int, default=0, help="only the first N screens")
    sub.add_parser("readers", help="the readers this tool knows").add_argument("--extra", type=Path)
    args = ap.parse_args(argv)
    if args.extra:
        os.environ["TASLATION_OCR_EXTRA"] = str(args.extra)
    if args.cmd == "readers":
        import ocrbench

        for name, what in ocrbench.known().items():
            print(f"{name:24} {what}")
        return 0
    args.fresh = getattr(args, "fresh", False)
    if args.cmd == "sample":
        import openmantra

        args.root = args.root or openmantra.DEFAULT_ROOT
        kept = args.crops is not None and (args.crops / "manifest.json").exists()
        crops = load_crops(args.crops) if kept else collect_sample(args)
        if args.crops is not None and not kept:
            save_crops(args.crops, crops)
        cache = args.readings
    else:
        crops = collect_gold(args)
        cache = None
    if args.scale:
        crops = scaled(crops, args.scale)
    names = [n for n in args.readers.split(",") if n]
    combos = [c for c in args.combos.split(";") if c]
    needed = {w for spec in combos for w in spec.split(":")[-1].split("@")[0].split(",")}
    names += sorted(needed - set(names))
    if "charspot" not in names:
        names.insert(0, "charspot")
    print(f"readers: {', '.join(names)} on {args.device}" + (f", crops at {args.scale}" if args.scale else ""),
          flush=True)
    runs = runs_for(names, crops, args, cache)
    combos = combos + [n for n in names if n not in combos]
    result = report(crops, runs, combos, args.engines)
    result["device"], result["scale"], result["detect_model"] = args.device, args.scale, args.detect_model
    if args.cmd == "sample" and args.sheet:
        compared = [n for n in (args.sheet_readers.split(",") if args.sheet_readers else names) if n]
        made = sheets(args.sheet, crops, runs, compared)
        print(f"\n{made} difference sheets in {args.sheet}")
    st = netguard.state()
    result["network"] = {"blocked": len(st.blocked) if st else None, "allowed": len(st.allowed) if st else None}
    print(f"\nnetwork guard: {result['network']['blocked']} attempt(s) blocked, {result['network']['allowed']} "
          "loopback connection(s) let through")
    if args.json:
        args.json.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
