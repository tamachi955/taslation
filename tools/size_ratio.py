"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the ratio of a translation's size to its original lettering's, numbers
only - where `render.typeset.SIZE_RATIOS` come from (``size_caps = "original"``: a region's cap is the size of its own
original lettering times its script's ratio, `typeset.region_cap`).

Pages are processed as the program processes them - detection, the three readers, the erase, the typesetting - with
the rule of before (``size_caps = "page"``: the caps from the page's median, `typeset.page_caps`) and a stand-in
translator in place of the model (`tools/audit_render.py`'s: on the sample set the professional English, or with
``--targets zh`` the professional (traditional) Chinese, of the gold box a region matches, in memory only; on the
made-up pages invented English as long as the line's should be; no model, no network), each page on its own (the
book's sizes from nothing), at its own size and fitted into `audit_render.SMALL_HEIGHT` px as a viewer shows it. For
every lettered region it keeps, as numbers: its kind (and whether it is display lettering on the art, or of a kind
that is never capped: neither counts), the size of its original lettering (`pipeline._glyph_of`: the detector's
measure, a layout model region's reading's largest character too; 0 where neither measured it - counted, left out),
the script its translation is set in, the cap the page's median gave it and the size it was set at, the largest size
it fits at with no cap, and the size it is set at under each cap a ratio of `RATIOS` gives it below that.

``merge`` joins the shards and gives, for each script, the ratio the "p90 rule" proposes - the one
`render.typeset.SIZE_RATIOS` are set by: the 90th percentile (`PROPOSE_AT`) of the largest size a region fits at over
its original lettering's, to 0.05 (`PROPOSE_TO`), so that nine regions in ten, set as large as they fit, are not held
by their cap - and what its caps change against the rule of before; beside it the ratio whose caps set each region at
the size closest to the one the rule of before set it at (the mean of the steps between the two on the ladder of sizes
tried, `ladder`: by one up to 24, by two above; ties to the fewer regions more than a step apart, then the middle one
of the ratios still tied), with how many regions come out more than one step larger or smaller than before at it, by
kind; the ratio fitted on the regions alone whose size the cap of before held below the largest they fit at (where a
cap decided anything) and what that one changes of them all; and where the measured ratios lie (the size set before,
and the largest the region fits at, against its original lettering: 10th, 50th and 90th percentiles).

    python tools/size_ratio.py run --shard 0 --of 16 --out sizes-0.json [--sets openmantra,synthetic] [--targets en,zh]
    python tools/size_ratio.py run --only syn:L01,syn:L02 --sets synthetic --targets en --out two.json
    python tools/size_ratio.py merge sizes-*.json --out merged.json --summary summary.md

The output holds numbers only: no pixel of a page and no text. The settings are the program's defaults on a computer
with a CUDA GPU and both page models (``detect_model`` "on", ``art_erase`` "lama"), here on the processor; ``--as-cpu``
takes those of a computer without a GPU. The state folder should be a scratch one (``TASLATION_STATE_DIR``): nothing is
written to it. Like the other tools that read pages with the models, it does not start while TASlation runs on this
computer (`standin_viewer.refuse_beside_running`).
"""

from __future__ import annotations

import argparse
import glob
import json
import statistics
import sys
import time
from collections import deque
from pathlib import Path
from typing import Any, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

VERSION = 1
TOOL = "size_ratio"
# the ratios a region's set size is measured under (each cap of them that is below what it fits at with no cap)
RATIO_LOW, RATIO_HIGH, RATIO_STEP = 0.30, 3.00, 0.01  # (on the made-up pages the fit over every region found 2.0
# with a grid ending there: the grid goes on past it)
TARGETS = {"en": "English", "zh": "Chinese (Traditional)"}  # the gold translations of the sample set (its Chinese is
# traditional, as tools/openmantra_eval.py's --target zh)
PROPOSE_AT = 0.9  # the share of a script's regions that fit at or under their cap: the ratio the "p90 rule" proposes
PROPOSE_TO = 0.05  # ... is that quantile of the largest size they fit at over their original's, rounded to this


def ratios() -> list[float]:
    n = int(round((RATIO_HIGH - RATIO_LOW) / RATIO_STEP))
    return [round(RATIO_LOW + k * RATIO_STEP, 4) for k in range(n + 1)]


RATIOS = ratios()


def ladder(size: int) -> float:
    """*size*'s place on the ladder of sizes the lettering tries (by one up to 24, by two above): two sizes this far
    apart are so many steps apart."""
    return float(size) if size <= 24 else 24.0 + (size - 24) / 2.0


def cap_at(original: float, ratio: float, least: int) -> int:
    """The cap `typeset.region_cap` gives lettering of *original* px at *ratio* (never under *least*, by twos above
    24)."""
    cap = max(least, int(round(original * ratio)))
    return cap - cap % 2 if cap > 24 else cap


class Gold:
    """`audit_render.Canned` for one target: English as it answers (the gold line, else invented English), Chinese the
    gold line alone (none: no translation)."""

    name = "canned"

    def __init__(self, canned: Any) -> None:
        self.canned = canned
        self.target = "en"
        self.zh_of: Any = None

    def translate_page(self, texts: Sequence[str], *args: Any, **kwargs: Any) -> list[str]:
        if self.target == "en":
            return self.canned.translate_page(texts, *args, **kwargs)
        used: set[int] = set()
        out = []
        for t in texts:
            region = None
            for k, r in enumerate(self.canned.regions):
                if k not in used and r.source_text == t:
                    used.add(k)
                    region = r
                    break
            out.append(self.zh_of(region) if region is not None and self.zh_of is not None else "")
        return out


def make_pipeline(as_cpu: bool) -> tuple[Any, Gold, Any]:
    """`audit_render.make_pipeline`'s, with `Gold` for the translator and the caps of before (``size_caps = "page"``:
    what the ratio is fitted to)."""
    import audit_render
    from taslation.config import Settings
    from taslation.ocr import Readers
    from taslation.ocr.readers import place_with
    from taslation.pipeline import Pipeline

    s = Settings()
    if not as_cpu:  # the defaults of a computer with a CUDA GPU and both page models, here on the processor
        s.detect_model = "on"
        s.art_erase = "lama"
    s.size_caps = "page"
    s.validate()
    canned = audit_render.Canned()
    gold = Gold(canned)
    pipe = Pipeline(s, ocr=place_with(Readers(s.models_dir, s.ocr_threads), s), translator=gold, cache=None)
    held = pipe._translate_regions

    def translate_regions(regions, *a, **k):
        canned.regions = [r for r in regions if r.status == "untranslated"]
        return held(regions, *a, **k)

    pipe._translate_regions = translate_regions
    return pipe, gold, canned


def measure_regions(pipe: Any, regions: Sequence[Any], language: str) -> list[dict[str, Any]]:
    """The numbers of every lettered region of a page as the render left them (see the module's docstring)."""
    from taslation import pipeline as pl
    from taslation.render.fonts import script_of
    from taslation.render.typeset import UNCAPPED_KINDS

    s = pipe.settings
    least = s.readable_font_size
    large = pipe._display_size()
    rows = []
    for r in regions:
        if r.status != "translated" or not r.translated_text:
            continue
        text = r.translated_text
        display = pl._art_room(r, None, large) is not r
        kind = r.tag or "speech"
        row: dict[str, Any] = {"kind": kind, "display": display, "uncapped": display or kind in UNCAPPED_KINDS,
                               "set_by_reader": bool(r.style is not None and getattr(r.style, "size", 0)),
                               "from_model": bool(r.from_model), "glyph": round(float(r.glyph), 2),
                               "char_size": round(float(r.char_size), 2), "original": round(pl._glyph_of(r), 2),
                               "script": script_of(text, language), "least": least,
                               "page_cap": int(r.size_cap), "page_size": int(r.font_size)}
        held = r.size_cap
        try:  # (each size below measured alike - on no picture, on white -, the size as set before too: `page_again`)
            row["page_again"] = int(pipe._set_text(None, r, text, (255, 255, 255), r.style).size)
            r.size_cap = 0
            free = pipe._set_text(None, r, text, (255, 255, 255), r.style).size
            row["free"] = int(free)
            at: dict[str, int] = {}
            if not row["uncapped"] and row["original"] > 0:
                for cap in sorted({cap_at(row["original"], k, least) for k in RATIOS}):
                    if cap < free:
                        r.size_cap = cap
                        at[str(cap)] = int(pipe._set_text(None, r, text, (255, 255, 255), r.style).size)
            row["at"] = at
        finally:
            r.size_cap = held
        rows.append(row)
    return rows


def run_item(pipe: Any, gold: Gold, canned: Any, item: str, target: str, root: Path, models_dir: Path
             ) -> dict[str, Any]:
    import audit_render
    from openmantra_eval import match
    from PIL import Image

    got = audit_render.open_item(item, root, models_dir)
    texts = got["texts"]
    if item.startswith("om:") and target == "zh":
        import openmantra

        _om, title, index = item.rsplit("@", 1)[0].split(":")
        pages = openmantra.load(root)
        series = openmantra.series_names(pages)[int(title) - 1]
        page = next(p for p in pages if p.series == series and p.index == int(index))
        for t, b in zip(texts, page.bubbles):
            t["zh"] = "".join(b.zh.split())  # (written without spaces: a line break in the gold is no space)
    pipe._book_sizes = deque(maxlen=pipe._book_sizes.maxlen)  # (each page on its own: the same in any shard)
    pipe.forget_shown()
    canned.key = item
    language = TARGETS[target]
    pipe._base_settings.target_language = language
    gold.target = target

    def pick(region: Any, key: str) -> Any:
        pairs = match([t["text_box"] for t in texts], [(region.bbox, region.text_box)])
        return texts[pairs[0][0]].get(key) if pairs else None

    canned.length_of = lambda region: int(pick(region, "en_len") or 0)
    canned.gold_of = lambda region: str(pick(region, "en") or "")
    gold.zh_of = lambda region: str(pick(region, "zh") or "")
    rgb = got["rgb"]
    t0 = time.monotonic()
    res = pipe.process(Image.fromarray(rgb), translate=True, use_cache=False)
    rows = measure_regions(pipe, res.regions, language)
    h, w = rgb.shape[:2]
    return {"item": item, "target": target, "set": got["kind"], "size": [w, h], "factor": round(got["factor"], 4),
            "seconds": round(time.monotonic() - t0, 1), "regions": rows, "error": str(res.error or "")}


# ====================================================================== the fit
def new_size(row: dict[str, Any], ratio: float) -> int:
    """The size *row*'s region is set at under the cap *ratio* gives it (measured; its free size where the cap is no
    lower)."""
    cap = cap_at(row["original"], ratio, int(row["least"]))
    if cap >= row["free"]:
        return int(row["free"])
    return int(row["at"].get(str(cap), cap))


def changes(rows: Sequence[dict[str, Any]], k: float) -> dict[str, Any]:
    """What the caps of the ratio *k* change of *rows*' sizes, compared as measured alike (`page_again`, not the size
    the page was lettered at: the two differ where the lettering's ground or the page's edge changed the fit,
    counted): the mean steps apart, the regions at the very same size, those more than a step larger or smaller, by
    kind."""
    apart = [ladder(new_size(r, k)) - ladder(r["page_again"]) for r in rows]
    kinds: dict[str, dict[str, int]] = {}
    for r, d in zip(rows, apart):
        row = kinds.setdefault(r["kind"], {"regions": 0, "larger": 0, "smaller": 0})
        row["regions"] += 1
        row["larger"] += int(d > 1)
        row["smaller"] += int(d < -1)
    return {"ratio": k, "regions": len(rows), "mean_steps": round(sum(map(abs, apart)) / max(1, len(apart)), 3),
            "same": sum(1 for d in apart if d == 0), "larger_by_more_than_a_step": sum(1 for d in apart if d > 1),
            "smaller_by_more_than_a_step": sum(1 for d in apart if d < -1), "by_kind": kinds}


def best_ratio(rows: Sequence[dict[str, Any]]) -> tuple[float, dict[str, float]]:
    """The ratio of `RATIOS` whose caps set *rows* nearest the sizes set before (see the module's docstring), and the
    mean steps at every tenth."""
    scores: list[tuple[float, int, float]] = []
    curve: dict[str, float] = {}
    for k in RATIOS:
        steps = [abs(ladder(new_size(r, k)) - ladder(r["page_again"])) for r in rows]
        mean = sum(steps) / len(steps)
        if abs(k * 10 - round(k * 10)) < 1e-6:
            curve[f"{k:.1f}"] = round(mean, 3)
        scores.append((round(mean, 9), sum(1 for d in steps if d > 1), k))
    least = min(s[:2] for s in scores)
    tied = [s[2] for s in scores if s[:2] == least]  # (ratios a step of the grid apart often round to the same caps)
    return tied[len(tied) // 2], curve


def quantile(values: Sequence[float], q: float) -> float:
    """The *q* quantile of *values* as the summary's percentiles take it (the value at the index q x their count)."""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def proposed(rows: Sequence[dict[str, Any]]) -> float:
    """The ratio the "p90 rule" proposes for *rows*: the `PROPOSE_AT` quantile of the largest size each fits at over its
    original lettering's, to `PROPOSE_TO` (within the ratios measured, `RATIO_LOW` to `RATIO_HIGH`)."""
    k = quantile([r["free"] / r["original"] for r in rows], PROPOSE_AT)
    k = round(round(k / PROPOSE_TO) * PROPOSE_TO, 4)
    return min(RATIO_HIGH, max(RATIO_LOW, k))


def fit(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The ratio fitted to the rule of before for *rows* (one script's regions that count) and what it changes
    (`changes`); beside it the ratio the "p90 rule" proposes (``p90_rule``, `proposed`: what `SIZE_RATIOS` are set by)
    and what it changes, and the ratio fitted on the regions alone whose size the cap of before held below the largest
    they fit at (``held``: where a cap decided anything) and what that one changes of them all."""
    k, curve = best_ratio(rows)

    def pct(values: list[float]) -> list[float]:
        if not values:
            return []
        return [round(quantile(values, q), 3) for q in (0.1, 0.5, 0.9)]

    out = changes(rows, k)
    out["p90_rule"] = {"ratio": proposed(rows), "at_it": changes(rows, proposed(rows))}
    held = [r for r in rows if r["page_again"] < r["free"]]
    if held:
        kh, _curve = best_ratio(held)
        out["held"] = {"regions": len(held), "ratio": kh, "set_before_over_original":
                       pct([r["page_again"] / r["original"] for r in held]), "at_it": changes(rows, kh)}
    out.update({"measured_apart_from_as_set": sum(1 for r in rows if r["page_again"] != r["page_size"]),
                "set_before_over_original": pct([r["page_again"] / r["original"] for r in rows]),
                "free_over_original": pct([r["free"] / r["original"] for r in rows]), "mean_steps_at": curve})
    return out


def merge(paths: Sequence[Path], out: Path | None, summary: Path | None) -> int:
    pages: list[dict[str, Any]] = []
    failed: list[Any] = []
    for p in paths:
        data = json.loads(p.read_text(encoding="utf-8"))
        pages.extend(data.get("pages", []))
        failed.extend(data.get("failed", []))
    by_script: dict[str, list[dict[str, Any]]] = {}
    left: dict[str, int] = {"uncapped": 0, "not_measured": 0, "set_by_reader": 0}
    for page in pages:
        for r in page["regions"]:
            if r["uncapped"]:
                left["uncapped"] += 1
            elif r["set_by_reader"]:
                left["set_by_reader"] += 1
            elif r["original"] <= 0:
                left["not_measured"] += 1
            else:
                by_script.setdefault(r["script"], []).append(r)
    result = {"tool": TOOL, "version": VERSION, "pages": len(pages), "failed": len(failed), "left_out": left,
              "scripts": {name: fit(rows) for name, rows in sorted(by_script.items())}}
    text = json.dumps(result, indent=1)
    if out is not None:
        out.write_text(text, encoding="utf-8")
    lines = [f"# Size ratios ({len(pages)} pages, {len(failed)} failed)", "",
             f"Left out: {left['uncapped']} display or uncapped, {left['not_measured']} not measured, "
             f"{left['set_by_reader']} set by the reader.", "",
             f"Proposed by the p90 rule (the {PROPOSE_AT:.0%} quantile of the largest size a region fits at over its "
             f"original, to {PROPOSE_TO}: what render.typeset.SIZE_RATIOS are set by), then fitted to the rule of "
             "before on every region, and on those alone whose size the cap of before held (\"held\"); each row "
             "counts what that ratio changes of every region against the rule of before. The last column is the "
             "size set before over the original, for the p90 rule the largest it fits at over the original.", "",
             "| script | ratio from | regions | ratio | mean steps | same | > 1 step larger | > 1 step smaller "
             "| over original p10 p50 p90 |", "|---|---|---|---|---|---|---|---|---|"]
    for name, f in result["scripts"].items():
        fits = [("p90 rule", f["regions"], f["p90_rule"]["at_it"], f["free_over_original"]),
                ("every region", f["regions"], f, f["set_before_over_original"])]
        if "held" in f:
            fits.append(("held", f["held"]["regions"], f["held"]["at_it"], f["held"]["set_before_over_original"]))
        for label, n, c, ratios_ in fits:
            cells = [name, label, n, f"{c['ratio']:.2f}", c["mean_steps"], c["same"], c["larger_by_more_than_a_step"],
                     c["smaller_by_more_than_a_step"], " ".join(map(str, ratios_))]
            lines.append("| " + " | ".join(map(str, cells)) + " |")
    for name, f in result["scripts"].items():
        lines += ["", f"## {name}", "", f"Largest it fits at over its original: p10 p50 p90 "
                  f"{' '.join(map(str, f['free_over_original']))}; the p90 rule proposes "
                  f"{f['p90_rule']['ratio']:.2f}; measured apart from as set: "
                  f"{f['measured_apart_from_as_set']}.", "", f"By kind at {f['ratio']:.2f}:", "",
                  "| kind | regions | larger | smaller |", "|---|---|---|---|"]
        lines += [f"| {k} | {d['regions']} | {d['larger']} | {d['smaller']} |" for k, d in sorted(f["by_kind"].items())]
        p90 = f["p90_rule"]
        lines += ["", f"By kind at the p90 rule's {p90['ratio']:.2f}:", "", "| kind | regions | larger | smaller |",
                  "|---|---|---|---|"]
        lines += [f"| {k} | {d['regions']} | {d['larger']} | {d['smaller']} |"
                  for k, d in sorted(p90["at_it"]["by_kind"].items())]
        lines += ["", "Mean steps at: " + ", ".join(f"{k} {v}" for k, v in f["mean_steps_at"].items())]
    md = "\n".join(lines) + "\n"
    if summary is not None:
        summary.write_text(md, encoding="utf-8")
    print(md)
    return 0


def main(argv: list[str] | None = None) -> int:
    import standin_viewer as sv

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="process this shard's pages and write its numbers")
    run.add_argument("--shard", type=int, default=0)
    run.add_argument("--of", type=int, default=1)
    run.add_argument("--only", help="items by name, comma-separated (om:<title>:<page>, syn:<name>; @full or @small)")
    run.add_argument("--sets", default="openmantra,synthetic")
    run.add_argument("--scales", default="full,small")
    run.add_argument("--targets", default="en,zh", help="the gold translations: en, zh (zh on the sample set only)")
    run.add_argument("--root", type=Path, default=None, help="the OpenMantra folder (tools/openmantra.py's default)")
    run.add_argument("--out", type=Path, required=True)
    run.add_argument("--as-cpu", action="store_true", help="the defaults of a computer without a GPU")
    run.add_argument(sv.BESIDE, action="store_true", help="start beside a TASlation that runs on this computer")
    mg = sub.add_parser("merge", help="join the shards' files and fit the ratios")
    mg.add_argument("files", nargs="+")
    mg.add_argument("--out", type=Path)
    mg.add_argument("--summary", type=Path)
    args = ap.parse_args(argv)
    if args.cmd == "merge":
        paths = [Path(p) for f in args.files for p in (glob.glob(f) or [f])]
        return merge(paths, args.out, args.summary)
    refused = sv.refuse_beside_running(f"{TOOL} run", args.beside_a_running_one)  # (before any model is loaded)
    if refused is not None:
        return refused

    import audit_render
    import openmantra
    from taslation import netguard
    from taslation.config import Settings

    netguard.install()
    root = args.root or openmantra.DEFAULT_ROOT
    sets = [s.strip() for s in args.sets.split(",") if s.strip()]
    scales = [s.strip() for s in args.scales.split(",") if s.strip()]
    targets = [t.strip() for t in args.targets.split(",") if t.strip() in TARGETS]
    if args.only:
        mine = []
        for name in args.only.split(","):
            name = name.strip()
            mine.extend([name] if "@" in name else [f"{name}@{s}" for s in scales])
    else:
        mine = audit_render.shard_of(audit_render.items(sets, scales, root), args.shard, args.of)
    work = [(item, t) for item in mine for t in targets if t == "en" or item.startswith("om:")]
    models_dir = Settings().models_dir
    t0 = time.monotonic()
    pipe, gold, canned = make_pipeline(args.as_cpu)
    s = pipe.settings
    out: dict[str, Any] = {"tool": TOOL, "version": VERSION, "shard": args.shard, "of": args.of,
                           "settings": {"detect_model": s.detect_model, "art_erase": s.art_erase,
                                        "layout_model": pipe.layout is not None, "lama": pipe.art_eraser is not None,
                                        "readable_font_size": s.readable_font_size, "max_font_size": s.max_font_size},
                           "pages": [], "failed": []}
    print(f"{len(work)} pages; detect_model {s.detect_model}, art_erase {s.art_erase}", flush=True)
    for n, (item, target) in enumerate(work, 1):
        try:
            record = run_item(pipe, gold, canned, item, target, root, models_dir)
        except Exception as e:  # noqa: BLE001 - one page's failure is reported, the rest go on
            out["failed"].append({"item": item, "target": target, "error": type(e).__name__})
            print(f"  [{n}/{len(work)}] {item} {target}: FAILED {type(e).__name__}", flush=True)
            continue
        out["pages"].append(record)
        print(f"  [{n}/{len(work)}] {item} {target}: {len(record['regions'])} regions, {record['seconds']} s",
              flush=True)
        out["seconds"] = round(time.monotonic() - t0, 1)
        args.out.write_text(json.dumps(out), encoding="utf-8")  # (kept as it goes: a timeout keeps the rest)
    out["seconds"] = round(time.monotonic() - t0, 1)
    args.out.write_text(json.dumps(out), encoding="utf-8")
    print(f"done in {out['seconds']} s: {len(out['pages'])} pages, {len(out['failed'])} failed", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
