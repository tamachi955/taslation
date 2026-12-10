"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: how the erase layer and the added-lettering layer of the open
translation file (the mangamod draft 0.4 in docs/research, sections 5 and 8c) hold up when the reader shows another
master of the page - another pixel size, JPEG quality, tone curve, a page box found a little off. A measurement, no
feature: nothing of it is used by the program.

The writer of a translation works on its own copy of the page (here: a sample page, the "1.0 original"); the reader
shows its own master and puts the layers on top, placed by page fractions. Each master is made from the same page
(`MASTERS`): scaled by 0.5, 0.75 (area) and 1.5, 2.0 (Lanczos), JPEG quality 60 and 90, gamma 0.95 and 1.05, moved by
half a pixel, its page box taken 0.3 % of the page's width and height off the writer's, and two mixes of those. The
writer's page is cut to a multiple of `QUANT` px so that every scale gives whole pixels.

Regions: the repository's own reading of the page (`Pipeline.process`, the layout model on, on the processor) and its
own erase (`Pipeline._erase` with LaMa on the processor, art_erase "lama"), for every region set on the page's ground
(`pipeline.ON_ART_KINDS`) and every bubble the erase takes for one on the art (`artwork.on_art`); pages in colour are
left out. The erase mask is what the erase changed and LaMa's hole (`changed_mask`). Each region gets a class from
the ground in a ring round that mask (`classify`): flat white, flat black, line art crossing it, a screentone (a dot
lattice found round it), a gradient (a smooth shading, or a dot tone whose shade changes), a busy drawing.

* A, raster patch: the writer's erase inside the mask as a picture with an alpha edge feathered inwards by
  `FEATHERS` px, scaled onto each master (`place`), with and without a gain and offset the reader fits from three
  percentiles of the ring round the mask the writer stores (`gain_fit`); and the erase of the hole grown by `GROW` px
  into the ground, short of the drawing (`careful_growth`), with the alpha ramped over its outer `GROW_RAMP` px
  (`grown_erase`), with what a plain growth would erase of the drawing. Scored against the ideal - the same erase run
  by the reader on its own master with the same mask (`ideal_fill`) - and against the master's own texture
  (`seam_scores`), and by what the erase took away that the placed layer lets show again.
* B, screentone as parameters: the dot lattice (two vectors, the dots' centre, their radius, ink and paper levels)
  fitted to the ring round the mask on the writer's page (`tone_fit`), kept in page fractions and drawn by the reader
  at its own resolution as an SVG pattern would be (`render_tone`, supersampled), with the phase as stored, and with
  phase and levels fitted again to its own ring (`tone_refit`). Scored as A, plus the dot lattice's phase and
  frequency inside against outside (`tone_phase`) and the dots cut or merged along the mask's edge (`edge_dots`).
* C, vectorising: the dark lines of the writer's erase inside the mask, and the original lettering itself (binarised
  from the page, a stand-in for lettering someone drew), turned into closed outlines - contours with holes, corners,
  cubic Bezier curves fitted within a tolerance in page fractions (`vectorise`, `fit_cubic`), and a polygon of the
  same tolerance - and drawn again at each scale by a supersampled even-odd fill (`render_paths`); scored against the
  bitmap scaled the same way: IoU, boundary distance, points and SVG bytes, and what is lost (grey levels, edge
  length, small pieces).
* D, size: bytes per region and per page for a raster-only layer, parameters and paths, and a mix.

    python tools/layer_bench.py --work DIR detect      # read every sample page (about 10 minutes on the processor)
    python tools/layer_bench.py --work DIR erase       # the writer's erase of every region found (about 12 minutes)
    python tools/layer_bench.py --work DIR plant       # lettering planted on tone, gradient, flat black (~45 minutes)
    python tools/layer_bench.py --work DIR measure     # A-D on the chosen regions over all masters (about 25 minutes)
    python tools/layer_bench.py --work DIR sheets      # contact sheets of two regions per class (--sheets DIR)
    python tools/layer_bench.py --work DIR report      # the report from what measure wrote (--report FILE)
    python tools/layer_bench.py --work DIR all

--work, --report and --sheets must lie outside the repository (they are refused inside it): the cached steps, the
sheets and the report hold crops and numbers of the sample pages (OpenMantra, CC BY-NC, never shipped; no page image
and no page text of it goes into the repository). No page text is kept at all: the reading's
text is dropped before anything is written. The tool sets CUDA_VISIBLE_DEVICES=-1 before torch loads (processor
only), installs the socket guard (`netguard`), opens no window. Standard library, NumPy, OpenCV, Pillow, torch.
"""

from __future__ import annotations

import argparse
import base64
import collections
import copy
import io
import json
import math
import os
import pickle
import sys
import time
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"  # (before torch is imported anywhere: the measurement runs on the processor)

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import openmantra  # noqa: E402
from taslation import netguard  # noqa: E402

CLASSES = ("flat_white", "flat_black", "lines", "tone", "gradient", "busy")
CLASS_TEXT = {"flat_white": "flat white", "flat_black": "flat black", "lines": "line art crossing",
              "tone": "screentone", "gradient": "gradient / graded tone", "busy": "busy drawing"}
QUANT = 4  # px: the writer's page is cut to a multiple of this, so that 0.5, 0.75, 1.5 and 2 give whole pixels
CHANGED = 4  # grey levels: a pixel the erase moved by more than this in a channel is in the erase mask
LEAST_MASK = 40  # px of mask at the least for a region to be measured
RING_IN, RING_OUT = 2, 14  # px round the mask: the ring the ground class is judged on (as artwork.RING_*)
TONE_BAND = 24  # px round the mask: the ground the dot lattice is fitted on (as artwork.TONE_BAND)
# px: the dot lattice's nearest repeat at the least and the most. The least takes in the checkerboard of one-pixel dots
# (a 45-degree tone at 1.41 px, the finest a page can hold, and the commonest on the sample pages); a smooth ground's
# autocorrelation falls from the origin and has no peak there (its (1, 0) neighbour is higher).
LEAST_PITCH, MOST_PITCH = 1.3, 24.0
TONE_CONF = 0.5  # normalised autocorrelation at the lattice's points at the least for a dot tone
TONE_R2 = 0.25  # share of the ground's variance the fitted dots explain at the least
GRADED = 30.0  # grey levels of shade (5th to 95th percentile) across the ring: a dot tone with more is a graded one
FLAT_SPREAD = 14.0  # grey levels (10th to 90th percentile) of a flat ground at the most
SMOOTH_FIT = 9.0  # grey levels (90th percentile) off a plane fitted to the ring: a smooth shading
MARGIN = 48  # writer px round a mask's box in the crop measured (a multiple of QUANT)
FEATHERS = (0, 1, 2, 4)  # writer px the patch's alpha ramps over, inwards from the mask's edge
FEATHER = 1  # the feather the other comparisons use
TOLS = (0.0004, 0.0008, 0.0016)  # of the page's height: the vectorising's tolerance (0.47, 0.93, 1.87 px at 1168)
TOL = 0.0008
UP = 4  # the vectorising's contours are taken on the coverage scaled up this many times
PER_CLASS = 10  # regions chosen per class for the masters (round the series)
SHEET_MASTERS = ("x0.5", "x1.0", "x2.0")
SHEET_SIDE = 76  # writer px: the square of a region a sheet's tile shows (a multiple of QUANT)
TILE = 300  # px: a tile's side at the least, nearest-neighbour


@dataclass(frozen=True)
class Master:
    """A simulated other master of the page: the writer's page scaled, moved, its tone curve and JPEG quality changed;
    *shift* in px of the master and *misreg* as a share of its width and height: where the page's content lies off
    where the reader places the layers by its page box."""

    name: str
    scale: float = 1.0
    jpeg: int = 0
    gamma: float = 1.0
    shift: float = 0.0
    misreg: float = 0.0


MASTERS = (Master("x0.5", 0.5), Master("x0.75", 0.75), Master("x1.0", 1.0), Master("x1.5", 1.5), Master("x2.0", 2.0),
           Master("jpeg60", jpeg=60), Master("jpeg90", jpeg=90), Master("gamma0.95", gamma=0.95),
           Master("gamma1.05", gamma=1.05), Master("shift0.5", shift=0.5), Master("misreg0.3%", misreg=0.003),
           Master("mixB", 0.75, 60, 1.05, 0.0, 0.003), Master("mixC", 1.5, 90, 0.95, 0.5, 0.0))
BY_NAME = {m.name: m for m in MASTERS}


# ------------------------------------------------------------------ small helpers
def luma(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)


def disc(r: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def grow(mask: np.ndarray, r: int) -> np.ndarray:
    return cv2.dilate(mask.astype(np.uint8), disc(r)) > 0 if r > 0 else mask.astype(bool)


def inside_dist(mask: np.ndarray) -> np.ndarray:
    """Each pixel's distance to the nearest pixel outside *mask* (1 on its edge, 0 outside)."""
    return cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5)


def outside_dist(mask: np.ndarray) -> np.ndarray:
    return cv2.distanceTransform((~mask.astype(bool)).astype(np.uint8), cv2.DIST_L2, 5)


def resample(img: np.ndarray, scale: float) -> np.ndarray:
    """*img* scaled by *scale* exactly (its sides are multiples of QUANT): area down, Lanczos up."""
    if scale == 1.0:
        return img.copy()
    h, w = img.shape[:2]
    size = (int(round(w * scale)), int(round(h * scale)))
    out = cv2.resize(img, size, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LANCZOS4)
    return out


def offset_of(m: Master, shape: tuple[int, ...]) -> tuple[float, float]:
    """(dx, dy) px of the master: where its content lies off the reader's placement."""
    return m.shift + m.misreg * shape[1], m.shift + m.misreg * shape[0]


def moved(img: np.ndarray, dx: float, dy: float) -> np.ndarray:
    if not dx and not dy:
        return img
    h, w = img.shape[:2]
    return cv2.warpAffine(img, np.float32([[1, 0, dx], [0, 1, dy]]), (w, h), flags=cv2.INTER_LANCZOS4,
                          borderMode=cv2.BORDER_REPLICATE)


def make_master(page: np.ndarray, m: Master) -> np.ndarray:
    """The master *m* of the writer's *page* (RGB uint8): scaled, moved, its tone curve changed, JPEG last."""
    out = resample(page, m.scale)
    out = moved(out, *offset_of(m, out.shape))
    out = np.clip(np.round(out.astype(np.float32)), 0, 255).astype(np.uint8)
    if m.gamma != 1.0:
        out = np.clip(np.round(255.0 * (out.astype(np.float32) / 255.0) ** m.gamma), 0, 255).astype(np.uint8)
    if m.jpeg:
        ok, data = cv2.imencode(".jpg", cv2.cvtColor(out, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, m.jpeg])
        out = cv2.cvtColor(cv2.imdecode(data, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    return out


def q(values: list[float] | np.ndarray, p: float) -> float:
    v = np.asarray([x for x in values if x is not None and np.isfinite(x)], np.float64)
    return float(np.percentile(v, p)) if v.size else float("nan")


def page_rgb(page: Any) -> np.ndarray:
    """The sample page as the writer has it: RGB, cut to a multiple of `QUANT` px."""
    rgb = np.asarray(page.open()).copy()
    h, w = rgb.shape[:2]
    return np.ascontiguousarray(rgb[:h - h % QUANT, :w - w % QUANT])


def crop_box(mask: np.ndarray, margin: int = MARGIN) -> tuple[int, int, int, int]:
    """The box measured round *mask* (page, bool): its box and *margin* round it, on the `QUANT` grid."""
    ys, xs = np.flatnonzero(mask.any(axis=1)), np.flatnonzero(mask.any(axis=0))
    h, w = mask.shape
    x0, y0 = max(0, (xs[0] - margin) // QUANT * QUANT), max(0, (ys[0] - margin) // QUANT * QUANT)
    x1 = min(w, -(-(xs[-1] + 1 + margin) // QUANT) * QUANT)
    y1 = min(h, -(-(ys[-1] + 1 + margin) // QUANT) * QUANT)
    return int(x0), int(y0), int(x1), int(y1)


# ------------------------------------------------------------------ the reading and the writer's erase
def make_pipeline() -> Any:
    """The program's pipeline as the measurement runs it: the layout model on, LaMa on the processor."""
    from taslation.config import Settings
    from taslation.ocr import Readers
    from taslation.pipeline import Pipeline

    s = Settings(detect_model="on", art_erase="lama")
    s.validate()
    return Pipeline(s, ocr=Readers(s.models_dir, s.ocr_threads), translator=None, cache=None)


def stripped(r: Any) -> Any:
    """A copy of region *r* without any text of the page (what was read, translated, noted)."""
    q_ = copy.copy(r)
    q_.mask = r.mask.copy()
    for name in ("source_text", "translated_text", "reused_text", "remark", "reader_note", "speaker"):
        setattr(q_, name, "")
    q_.ocr_reading = None
    q_.trace = q_.inpainted = q_.spare = q_.repeats = q_.size_mix = q_.ceded = None
    return q_


def detect(work: Path, root: Path, per_series: int) -> None:
    """Read the sample pages (every page, or the first *per_series* of each series) and keep the regions the erase
    may take on the page's ground: `pipeline.ON_ART_KINDS`, and bubbles `artwork.on_art` sends to the art's erase."""
    from taslation.pipeline import ON_ART_KINDS
    from taslation.render import artwork

    pipeline = make_pipeline()
    pages = openmantra.load(root)
    seen: collections.Counter[str] = collections.Counter()
    found: list[dict[str, Any]] = []
    colour = 0
    t0 = time.monotonic()
    for i, page in enumerate(pages):
        if per_series and seen[page.series] >= per_series:
            continue
        seen[page.series] += 1
        rgb = page_rgb(page)
        if artwork.colour_page(rgb, (0, 0, rgb.shape[1], rgb.shape[0])):
            colour += 1
            continue
        res = pipeline.process(Image.fromarray(rgb), translate=False, use_cache=False)
        for k, r in enumerate(res.regions):
            if r.kind in ON_ART_KINDS or (r.kind in ("bubble", "dark-bubble") and artwork.on_art(rgb, r)):
                found.append({"page": i, "series": page.series, "pidx": page.index, "k": k, "kind": r.kind,
                              "status": r.status, "read": bool(r.source_text), "region": stripped(r)})
        if sum(seen.values()) % 20 == 0:
            print(f"  {sum(seen.values())} pages, {len(found)} regions, {time.monotonic() - t0:.0f} s", flush=True)
    with open(work / "detect.pkl", "wb") as f:
        pickle.dump({"regions": found, "colour_pages": colour, "pages": sum(seen.values())}, f)
    print(f"detect: {sum(seen.values())} pages ({colour} in colour, left out), {len(found)} regions")


ENCLOSED = 400  # px: a hole the erase mask encloses up to this size is taken into it (a glyph's counter, its white)


def changed_mask(before: np.ndarray, after: np.ndarray, region: Any = None) -> np.ndarray:
    """The erase mask: the pixels the erase changed by more than `CHANGED`, with LaMa's own hole where the erase kept
    it on the region (`TextRegion.inpainted`: where LaMa painted white on white the page did not change, and a mask of
    the changed pixels alone had holes in every glyph's white), closed by a pixel, with the holes it encloses up to
    `ENCLOSED` px filled."""
    from taslation.render import artwork

    diff = np.abs(after.astype(np.int16) - before.astype(np.int16)).max(axis=2) > CHANGED
    held = getattr(region, "inpainted", None)
    if isinstance(held, tuple) and len(held) == 3 and isinstance(held[2], np.ndarray):
        bx0, by0, bx1, by1 = artwork.box_of(before, region)
        wx0, wy0, wx1, wy1 = artwork.window(before.shape, bx0, by0, by1 - by0, bx1 - bx0)
        if held[2].shape == (wy1 - wy0, wx1 - wx0):
            diff[wy0:wy1, wx0:wx1] |= held[2]
    m = cv2.morphologyEx(diff.astype(np.uint8), cv2.MORPH_CLOSE, disc(1)) > 0
    n, labels, stats, _ = cv2.connectedComponentsWithStats((~m).astype(np.uint8), connectivity=4)
    small = stats[:, 4] <= ENCLOSED
    for edge in (labels[0], labels[-1], labels[:, 0], labels[:, -1]):  # (what reaches the page's edge is no hole)
        small[np.unique(edge)] = False
    small[0] = False  # (the mask itself)
    return m | small[labels]


def engine_of(went: list[str]) -> str:
    """What filled a region, from the counts of `ArtEraser` that moved."""
    for key, name in (("art", "lama"), ("tone", "tone"), ("fine", "fine"), ("telea", "telea"), ("ground", "ground")):
        if key in went:
            return name
    return "paper"


def erase(work: Path, root: Path) -> None:
    """The writer's erase of every region `detect` kept, one region at a time on the page as it was; each region's
    crop (`crop_box`) before and after it, its mask, what filled it and its class (`classify`) go to work/erase."""
    from taslation.detect import is_dark

    with open(work / "detect.pkl", "rb") as f:
        det = pickle.load(f)
    pipeline = make_pipeline()
    eraser = pipeline.art_eraser
    pages = openmantra.load(root)
    out_dir = work / "erase"
    out_dir.mkdir(exist_ok=True)
    index: list[dict[str, Any]] = []
    by_page: dict[int, list[dict[str, Any]]] = collections.defaultdict(list)
    for c in det["regions"]:
        by_page[c["page"]].append(c)
    t0 = time.monotonic()
    done = 0
    for pi, cands in sorted(by_page.items()):
        page = pages[pi]
        rgb = page_rgb(page)
        for c in cands:
            r = c["region"]
            q_ = copy.copy(r)
            q_.mask = r.mask.copy()
            img = rgb.copy()
            before = dict(eraser.counts)
            try:
                pipeline._erase(img, q_)
            except Exception as e:  # noqa: BLE001 - a region the erase cannot take: counted, not measured
                print(f"  {page.series} {page.index} region {c['k']}: {type(e).__name__}")
                continue
            went = [k for k in eraser.counts if eraser.counts[k] > before[k]]
            mask = changed_mask(rgb, img, q_)
            done += 1
            if int(mask.sum()) < LEAST_MASK:
                continue
            x0, y0, x1, y1 = crop_box(mask)
            cls, feats = classify(luma(rgb), mask)
            rid = f"{page.series[:4]}-{page.index:03d}-{c['k']:02d}"
            np.savez_compressed(out_dir / f"{rid}.npz", before=rgb[y0:y1, x0:x1], after=img[y0:y1, x0:x1],
                                mask=mask[y0:y1, x0:x1])
            lb = r.letter_box or r.text_box
            index.append({"rid": rid, "page": pi, "series": page.series, "pidx": page.index, "box": [x0, y0, x1, y1],
                          "page_size": [int(rgb.shape[1]), int(rgb.shape[0])], "kind": c["kind"],
                          "status": c["status"], "read": c["read"], "dark": bool(is_dark(r)),
                          "engine": engine_of(went), "cls": cls, "feats": feats, "mask_px": int(mask.sum()),
                          "glyph": float(r.char_size or r.glyph or 0.0),
                          "letter_short": int(min(lb[2] - lb[0], lb[3] - lb[1]))})
        print(f"  page {pi}: {done} regions erased, {len(index)} kept, {time.monotonic() - t0:.0f} s", flush=True)
    (work / "regions.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    counts = collections.Counter(r["cls"] for r in index)
    print(f"erase: {done} regions erased, {len(index)} with a mask of {LEAST_MASK} px or more: {dict(counts)}")


# ------------------------------------------------------------------ planted regions for the classes the reading lacks
PLANT_WIN = 112  # px: the square of plain ground a lettering mask is planted in
PLANT_STEP = 32
PLANT_ROOM = 60  # px: the planted mask's box at most (the ground round it in the window: the tone fit's band and more)
PLANT_WANT = {"tone": 30, "gradient": 15, "flat_black": 15}  # planted candidates per class, before the classing
PLANT_SCAN = 4  # the pages are scanned (in a fixed random order) until each class has this many times its want


def scan_grounds(g: np.ndarray, need: set[str], seen: list[tuple[float, float, float, float]]
                 ) -> list[tuple[str, int, int, float]]:
    """Squares of `PLANT_WIN` px on the grey page *g* that are one ground alone, of the classes in *need*: flat black
    (within 14 levels, the median 85 or less), a dot tone (`lattice` at 0.5 or more, `tone_fit` explaining half the
    variance or more; a graded one is a gradient), a smooth shading (within 6 levels of a plane spanning 25 or more).
    (class, x, y, the tone's pitch or 0) for each, the squares overlapping none taken before. Every square with a
    lattice's sign (0.5 or more) adds (its autocorrelation, the fit's share of the variance, pitch, shade) to *seen*:
    how often a tone on these pages is a clean lattice."""
    h, w = g.shape
    out: list[tuple[str, int, int, float]] = []
    taken = np.zeros(g.shape, bool)
    ys, xs = np.mgrid[0:PLANT_WIN, 0:PLANT_WIN]
    for y0 in range(0, h - PLANT_WIN + 1, PLANT_STEP):
        for x0 in range(0, w - PLANT_WIN + 1, PLANT_STEP):
            if taken[y0:y0 + PLANT_WIN, x0:x0 + PLANT_WIN].any():
                continue
            win = g[y0:y0 + PLANT_WIN, x0:x0 + PLANT_WIN]
            p10, p50, p90 = (float(np.percentile(win, p_)) for p_ in (10, 50, 90))
            got: tuple[str, float] | None = None
            if p90 - p10 <= FLAT_SPREAD:
                if p50 <= 85 and "flat_black" in need:
                    got = ("flat_black", 0.0)
            else:
                coef = plane_fit(win.ravel(), xs.ravel(), ys.ravel())
                plane = coef[0] + coef[1] * xs + coef[2] * ys
                if float(np.percentile(np.abs(win - plane), 90)) <= 6 and float(np.ptp(plane)) >= 25:
                    if "gradient" in need:
                        got = ("gradient", 0.0)
                elif need & {"tone", "gradient"}:
                    ground = np.zeros(g.shape, bool)
                    ground[y0:y0 + PLANT_WIN, x0:x0 + PLANT_WIN] = True
                    found = lattice(g, ground)
                    if found is not None and found[1] >= 0.5:
                        t = tone_fit(g, ground, w, h, most=800)
                        if t is not None:
                            seen.append((t.conf, t.r2, t.pitch, t.shade))
                            kind = "gradient" if t.shade > GRADED else "tone"
                            if t.r2 >= 0.5 and kind in need:
                                got = (kind, t.pitch)
            if got is not None:
                out.append((got[0], x0, y0, got[1]))
                taken[y0:y0 + PLANT_WIN, x0:x0 + PLANT_WIN] = True
    return out


def _class_of(path: str) -> tuple[str, dict[str, float]]:
    data = np.load(path)
    return classify(luma(data["before"]), data["mask"].astype(bool))


def reclass(work: Path, index: list[dict[str, Any]]) -> None:
    """The class of every region again from its saved crop (the crop's margin holds the ring and the tone's band), in
    a few processes: what `classify` says now, after a change to it, without erasing again."""
    import concurrent.futures

    paths = [str(work / "erase" / f"{r['rid']}.npz") for r in index]
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:
        for r, (cls, feats) in zip(index, pool.map(_class_of, paths, chunksize=8)):
            r["cls"], r["feats"] = cls, feats


def page_of(meta: dict[str, Any], pages: list[Any], work: Path) -> np.ndarray:
    """The writer's page of region *meta*: the sample page, with the lettering planted in it for a planted region."""
    rgb = page_rgb(pages[meta["page"]])
    if meta.get("planted"):
        data = np.load(work / "erase" / f"{meta['rid']}.npz")
        x0, y0, x1, y1 = (int(v) for v in data["plant_box"])
        rgb[y0:y1, x0:x1] = data["plant_px"]
    return rgb


def plant(work: Path, root: Path) -> None:
    """Regions for the classes the program's reading leaves (almost) empty on the sample pages - lettering on a dot
    tone, on a gradient, on flat black: the squares of one ground alone (`scan_grounds`), taken round the series and
    spread over the tone's pitch, each given the lettering of a region read on white paper (its mask and the page's
    pixels in it: the glyphs with their white round them, as lettering set on a tone is outlined), then erased by the
    program's engines (`ideal_fill`: the tone fill, else LaMa, for a tone; LaMa for a gradient; the paper fill of the
    ground's colour for flat black). Added to work/regions.json as planted (the planted ones of an earlier run
    replaced); classed like the others from the ring round the mask. The read regions are classed again first
    (`reclass`: the class as `classify` says now)."""
    from taslation.render import artwork

    index = [r for r in json.loads((work / "regions.json").read_text(encoding="utf-8")) if not r.get("planted")]
    t0 = time.monotonic()
    before = collections.Counter(r["cls"] for r in index)
    reclass(work, index)
    after = collections.Counter(r["cls"] for r in index)
    print(f"plant: the read regions classed again: {dict(before)} -> {dict(after)}, {time.monotonic() - t0:.0f} s",
          flush=True)
    pages = openmantra.load(root)
    eraser = make_eraser()
    rng = np.random.default_rng(20261212)
    found: dict[str, list[tuple[int, int, int, float]]] = collections.defaultdict(list)
    seen: list[tuple[float, float, float, float]] = []
    scanned = 0
    for pi in rng.permutation(len(pages)):
        need = {k for k, v in PLANT_WANT.items() if len(found[k]) < PLANT_SCAN * v}
        if not need:
            break
        rgb = page_rgb(pages[int(pi)])
        if artwork.colour_page(rgb, (0, 0, rgb.shape[1], rgb.shape[0])):
            continue
        scanned += 1
        for cls, x0, y0, pitch in scan_grounds(luma(rgb), need, seen):
            found[cls].append((int(pi), x0, y0, pitch))
    (work / "grounds.json").write_text(json.dumps({"pages": scanned, "lattice_squares": seen}), encoding="utf-8")
    print(f"plant: {scanned} pages scanned, grounds found "
          + ", ".join(f"{k} {len(v)}" for k, v in sorted(found.items()))
          + f", {len(seen)} squares with a lattice's sign, {time.monotonic() - t0:.0f} s", flush=True)
    sources = [r for r in index if r["cls"] == "flat_white" and r["engine"] == "paper" and r["mask_px"] >= 300]
    rng.shuffle(sources)
    shapes = []
    for r in sources:
        m = np.load(work / "erase" / f"{r['rid']}.npz")["mask"].astype(bool)
        ys, xs = np.nonzero(m)
        if np.ptp(xs) + 1 <= PLANT_ROOM and np.ptp(ys) + 1 <= PLANT_ROOM:
            shapes.append((r, ys.min(), xs.min(), ys.max() + 1, xs.max() + 1))
    if not shapes:
        print("plant: no lettering small enough to plant")
        return
    picks: list[tuple[str, int, int, int, float]] = []
    for cls, want in PLANT_WANT.items():
        cands = found.get(cls, [])
        if cls == "tone":  # (spread over the pitch: as many bins as wanted, one from each)
            cands = sorted(cands, key=lambda c: c[3])
            bins = np.array_split(np.arange(len(cands)), min(want, len(cands))) if cands else []
            chosen_c = [cands[int(rng.choice(b))] for b in bins if len(b)]
        else:  # (round the series in turn)
            by_series: dict[str, list[tuple[int, int, int, float]]] = collections.defaultdict(list)
            for c in cands:
                by_series[pages[c[0]].series].append(c)
            for v in by_series.values():
                rng.shuffle(v)
            chosen_c = []
            while len(chosen_c) < want and any(by_series.values()):
                for k in sorted(by_series):
                    if by_series[k] and len(chosen_c) < want:
                        chosen_c.append(by_series[k].pop())
        picks += [(cls,) + c for c in chosen_c]
    added = 0
    for j, (aim, pi, wx, wy, _pitch) in enumerate(picks):
        page = pages[pi]
        rgb = page_rgb(page)
        src, sy0, sx0, sy1, sx1 = shapes[j % len(shapes)]
        data = np.load(work / "erase" / f"{src['rid']}.npz")
        sm = data["mask"].astype(bool)[sy0:sy1, sx0:sx1]
        spx = data["before"][sy0:sy1, sx0:sx1]
        mh, mw = sm.shape
        py0, px0 = wy + (PLANT_WIN - mh) // 2, wx + (PLANT_WIN - mw) // 2
        part = rgb[py0:py0 + mh, px0:px0 + mw]
        part[sm] = spx[sm]
        hole = np.zeros(rgb.shape[:2], bool)
        hole[py0:py0 + mh, px0:px0 + mw] = sm
        engine = {"tone": "tone", "gradient": "lama", "flat_black": "paper"}[aim]
        done, used = ideal_fill(rgb, hole, engine, eraser)
        x0, y0, x1, y1 = crop_box(hole)
        cls, feats = classify(luma(rgb), hole)
        rid = f"plant-{page.series[:4]}-{page.index:03d}-{j:02d}"
        np.savez_compressed(work / "erase" / f"{rid}.npz", before=rgb[y0:y1, x0:x1], after=done[y0:y1, x0:x1],
                            mask=hole[y0:y1, x0:x1], plant_px=rgb[wy:wy + PLANT_WIN, wx:wx + PLANT_WIN],
                            plant_box=np.array([wx, wy, wx + PLANT_WIN, wy + PLANT_WIN]))
        index.append({"rid": rid, "page": pi, "series": page.series, "pidx": page.index, "box": [x0, y0, x1, y1],
                      "page_size": [int(rgb.shape[1]), int(rgb.shape[0])], "kind": "planted", "status": "",
                      "read": False, "dark": False, "engine": used, "cls": cls, "feats": feats,
                      "mask_px": int(hole.sum()), "glyph": float(src.get("glyph", 0.0)),
                      "letter_short": int(src.get("letter_short", 0)), "planted": True, "aim": aim,
                      "source": src["rid"]})
        added += 1
    (work / "regions.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    counts = collections.Counter((r["aim"], r["cls"]) for r in index if r.get("planted"))
    print(f"plant: {added} regions planted (aimed, classed: {dict(counts)}), {time.monotonic() - t0:.0f} s")


# ------------------------------------------------------------------ the ground's class
def ring_of(mask: np.ndarray, inner: int, outer: int) -> np.ndarray:
    return grow(mask, outer) & ~grow(mask, inner)


def plane_fit(vals: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Least-squares plane a + b x + c y through *vals*; its coefficients."""
    a = np.stack([np.ones_like(xs), xs, ys], axis=1).astype(np.float64)
    coef, *_ = np.linalg.lstsq(a, vals.astype(np.float64), rcond=None)
    return coef


def crossing_lines(g: np.ndarray, mask: np.ndarray, level: float) -> tuple[int, float]:
    """Thin strokes of the drawing that run up to the mask from outside (dark on a light ground, light on a dark one)
    and reach 10 px or more out from it (a piece of lettering the erase left beside its mask does not): how many, and
    the spread (10th to 90th percentile) of the ring without them."""
    light = level >= 128
    ink = (g < level - 60) if light else (g > level + 60)
    zone = grow(mask, RING_OUT) & ~mask
    piece = (ink & zone).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(piece, connectivity=8)
    near = grow(mask, 3) & ~mask
    far = ~grow(mask, 10)
    dt = cv2.distanceTransform(piece, cv2.DIST_L2, 3)
    count = 0
    for k in range(1, n):
        x, y, w, h, area = stats[k]
        if area < 6 or max(w, h) < 8:
            continue
        sel = labels[y:y + h, x:x + w] == k
        if not near[y:y + h, x:x + w][sel].any() or not far[y:y + h, x:x + w][sel].any():
            continue
        if 2 * float(dt[y:y + h, x:x + w][sel].max()) > 6.5 or area > 5.0 * max(w, h):
            continue
        count += 1
    ring = ring_of(mask, RING_IN, RING_OUT) & ~grow(ink, 2)
    rest = g[ring]
    spread = float(np.percentile(rest, 90) - np.percentile(rest, 10)) if rest.size > 20 else 255.0
    return count, spread


def classify(g: np.ndarray, mask: np.ndarray) -> tuple[str, dict[str, float]]:
    """The class of the ground round *mask* (bool, the page) on the grey page *g*, and the facts it was told by."""
    ring = ring_of(mask, RING_IN, RING_OUT)
    vals = g[ring]
    if vals.size < 30:
        return "busy", {}
    p10, p50, p90 = (float(np.percentile(vals, p)) for p in (10, 50, 90))
    ys, xs = np.nonzero(ring)
    coef = plane_fit(vals, xs, ys)
    resid = vals - (coef[0] + coef[1] * xs + coef[2] * ys)
    smooth = float(np.percentile(np.abs(resid), 90))
    plane_range = float(np.ptp(coef[0] + coef[1] * xs + coef[2] * ys))
    feats: dict[str, float] = {"p10": p10, "p50": p50, "p90": p90, "smooth": smooth, "plane_range": plane_range}
    tone = tone_fit(g, tone_ground(mask, TONE_BAND), g.shape[1], g.shape[0])
    if tone is not None:
        feats.update({"pitch": tone.pitch, "conf": tone.conf, "r2": tone.r2, "shade": tone.shade,
                      "coverage": tone.coverage})
    crossing, rest_spread = crossing_lines(g, mask, p50)
    feats.update({"crossing": crossing, "rest_spread": rest_spread})
    if tone is not None and tone.conf >= TONE_CONF and tone.r2 >= TONE_R2:
        return ("gradient" if tone.shade > GRADED else "tone"), feats
    if crossing and rest_spread <= 20:
        return "lines", feats
    if p90 - p10 <= FLAT_SPREAD:
        return ("flat_white" if p50 >= 170 else "flat_black" if p50 <= 85 else "gradient"), feats
    if smooth <= SMOOTH_FIT:
        return "gradient", feats
    return "busy", feats


# ------------------------------------------------------------------ B: the dot lattice
@dataclass
class Tone:
    """A dot tone: lattice vectors *v* (rows, px (x, y)), a dot's centre *c* (px, the page's continuous coordinates:
    pixel i spans [i, i + 1)), dot radius *r* (px), white dots on ink when *light*, the *ink* and *paper* grey levels;
    how sure the lattice is (*conf*), the share of the ground's variance the dots explain (*r2*), the ground's shade
    range (*shade*)."""

    v: np.ndarray
    c: np.ndarray
    r: float
    light: bool
    ink: float
    paper: float
    conf: float = 0.0
    r2: float = 0.0
    shade: float = 0.0

    @property
    def pitch(self) -> float:
        return float(np.linalg.norm(self.v, axis=1).min())

    @property
    def coverage(self) -> float:
        cov = math.pi * self.r ** 2 / max(1e-9, abs(float(np.linalg.det(self.v))))
        return 1.0 - cov if self.light else cov

    def scaled(self, sx: float, sy: float) -> "Tone":
        """The tone at another resolution (page fractions times the master's width *sx* and height *sy* over the
        writer's): positions by each side, lengths by the height, as the file's units are."""
        return Tone(self.v * sy, self.c * np.array([sx, sy]), self.r * sy, self.light, self.ink, self.paper,
                    self.conf, self.r2, self.shade)


def tone_ground(mask: np.ndarray, band: int) -> np.ndarray:
    """The ground round *mask* a tone is fitted on: *band* px round it, the mask, a pixel round it and what it encloses
    left out."""
    from taslation.detect.bubbles import fill_holes

    closed = fill_holes(mask.astype(np.uint8) * 255) > 0
    return grow(closed, band) & ~grow(closed, 1)


def _norm_blur(values: np.ndarray, weight: np.ndarray, sigma: float) -> np.ndarray:
    num = cv2.GaussianBlur(values * weight, (0, 0), sigma)
    den = cv2.GaussianBlur(weight, (0, 0), sigma)
    return num / np.maximum(den, 1e-6)


def _peak_sub(ncc: np.ndarray, y: int, x: int) -> tuple[float, float]:
    """The sub-pixel offset (dy, dx) of the peak at (*y*, *x*) by a parabola each way."""
    h, w = ncc.shape
    out = []
    for dy, dx in ((1, 0), (0, 1)):
        if 0 < y < h - 1 and 0 < x < w - 1:
            a, b, c = ncc[y - dy, x - dx], ncc[y, x], ncc[y + dy, x + dx]
            d = a - 2 * b + c
            out.append(float(np.clip(0.5 * (a - c) / d, -0.5, 0.5)) if d < -1e-9 else 0.0)
        else:
            out.append(0.0)
    return out[0], out[1]


def lattice(g: np.ndarray, ground: np.ndarray) -> tuple[np.ndarray, float, np.ndarray] | None:
    """The dot lattice of the grey page *g* on *ground* (bool): (vectors as rows (x, y) px, the normalised
    autocorrelation at its points, the ground's shade), or None. The shade (a blur of the ground alone) is taken out
    and the long pieces far off it (a line of the drawing) left out; the autocorrelation's peaks nearest the origin
    give two vectors, refined by least squares on the peaks at their combinations up to 4 and reduced (Gauss)."""
    ys, xs = np.flatnonzero(ground.any(axis=1)), np.flatnonzero(ground.any(axis=0))
    if not xs.size:
        return None
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    gg = g[y0:y1, x0:x1].astype(np.float32)
    m = ground[y0:y1, x0:x1].astype(np.float32)
    if m.sum() < 300:
        return None
    shade = _norm_blur(gg, m, 6.0)
    z = gg - shade
    mb = m > 0
    mad = 1.4826 * float(np.median(np.abs(z[mb])))
    off = (mb & (np.abs(z) > max(4 * mad, 20))).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(off, connectivity=8)
    long = np.maximum(stats[:, 2], stats[:, 3]) > 14
    long[0] = False
    if long.any():
        mb &= ~grow(long[labels], 2)
    if mb.sum() < 300:
        return None
    m = mb.astype(np.float64)
    z = (z - float(z[mb].mean())) * m
    if float(np.sqrt((z[mb] ** 2).mean())) < 3.0:
        return None
    hh, ww = mb.shape
    size = (2 * hh, 2 * ww)
    fz, fm, fq = np.fft.rfft2(z, size), np.fft.rfft2(m, size), np.fft.rfft2(z * z, size)
    cross = np.fft.irfft2(np.conj(fz) * fz, size)
    there = np.fft.irfft2(np.conj(fm) * fq, size)
    here = np.fft.irfft2(np.conj(fq) * fm, size)
    count = np.fft.irfft2(np.conj(fm) * fm, size)
    least = max(200.0, 0.15 * float(mb.sum()))
    ncc = np.where((count > least) & (here > 1e-6) & (there > 1e-6),
                   cross / np.sqrt(np.maximum(here * there, 1e-12)), -1.0)
    ncc = np.fft.fftshift(ncc).astype(np.float32)
    cy, cx = hh, ww
    dy, dx = np.mgrid[-hh:hh, -ww:ww]
    far = np.hypot(dy, dx)
    around = ncc.copy()
    around[cy, cx] = -1.0  # (the origin is no neighbour: a tone of one-pixel dots repeats at (1, 1), next to it)
    local = ncc >= cv2.dilate(around, np.ones((3, 3), np.uint8))
    cand = local & (ncc >= 0.3) & (far >= LEAST_PITCH) & (far <= MOST_PITCH)
    ks = np.flatnonzero(cand.ravel())
    if not ks.size:
        return None
    ks = ks[np.argsort(far.ravel()[ks], kind="stable")]

    def vec(k: int) -> np.ndarray:
        y, x = divmod(int(k), 2 * ww)
        sy, sx = _peak_sub(ncc, y, x)
        return np.array([x - cx + sx, y - cy + sy])

    v1 = vec(ks[0])
    v2 = None
    for k in ks[1:]:
        v = vec(k)
        sin = abs(v1[0] * v[1] - v1[1] * v[0]) / (np.linalg.norm(v1) * np.linalg.norm(v) + 1e-9)
        if sin > 0.42:
            v2 = v
            break
    if v2 is None:
        return None
    rows, obs = [], []
    lim = 0.8 * min(hh, ww)
    for a in range(-4, 5):
        for b in range(-4, 5):
            if a == 0 and b == 0:
                continue
            p = a * v1 + b * v2
            if np.hypot(*p) > min(lim, 60):
                continue
            x, y = int(round(p[0] + cx)), int(round(p[1] + cy))
            if not (1 <= x < 2 * ww - 1 and 1 <= y < 2 * hh - 1):
                continue
            win = ncc[y - 1:y + 2, x - 1:x + 2]
            j = int(np.argmax(win))
            yy, xx = y - 1 + j // 3, x - 1 + j % 3
            if ncc[yy, xx] < 0.25:
                continue
            sy, sx = _peak_sub(ncc, yy, xx)
            rows.append((a, b))
            obs.append((xx - cx + sx, yy - cy + sy))
    if len(rows) >= 4:
        sol, *_ = np.linalg.lstsq(np.array(rows, np.float64), np.array(obs, np.float64), rcond=None)
        v1, v2 = sol[0], sol[1]
    for _ in range(20):  # Gauss reduction: the two shortest vectors of the lattice
        if np.linalg.norm(v2) < np.linalg.norm(v1):
            v1, v2 = v2, v1
        mu = round(float(v1 @ v2) / float(v1 @ v1))
        if mu == 0:
            break
        v2 = v2 - mu * v1
    if min(np.linalg.norm(v1), np.linalg.norm(v2)) < LEAST_PITCH * 0.9:
        return None
    pts = [v1, v2, v1 + v2, v1 - v2]
    vals = []
    for p in pts:
        x, y = p[0] + cx, p[1] + cy
        if 0 <= x < 2 * ww - 1 and 0 <= y < 2 * hh - 1:
            vals.append(float(cv2.getRectSubPix(ncc, (1, 1), (float(x), float(y)))[0, 0]))
    if not vals:
        return None
    full_shade = np.zeros(g.shape, np.float32)
    full_shade[y0:y1, x0:x1] = shade
    return np.array([v1, v2]), float(np.mean(vals)), full_shade


def _samples(xs: np.ndarray, ys: np.ndarray, ss: int) -> np.ndarray:
    """Sample points (x, y) of the pixels at (*xs*, *ys*), *ss* x *ss* each, the page's continuous coordinates."""
    off = (np.arange(ss) + 0.5) / ss
    ox, oy = np.meshgrid(off, off)
    px = xs[:, None].astype(np.float64) + ox.ravel()[None, :]
    py = ys[:, None].astype(np.float64) + oy.ravel()[None, :]
    return np.stack([px.ravel(), py.ravel()], axis=1)


def dot_cover(points: np.ndarray, v: np.ndarray, c: np.ndarray, r: float) -> np.ndarray:
    """Whether each point lies within *r* of a node of the lattice *v* through *c* (the four nodes round it)."""
    inv = np.linalg.inv(v)
    rel = points - c
    ab = rel @ inv
    f = np.floor(ab)
    best = np.full(len(points), np.inf)
    for da in (0.0, 1.0):
        for db in (0.0, 1.0):
            node = (f + np.array([da, db])) @ v
            d = ((rel - node) ** 2).sum(axis=1)
            best = np.minimum(best, d)
    return best < r * r


def coverage_at(xs: np.ndarray, ys: np.ndarray, t: Tone, ss: int = 4) -> np.ndarray:
    """The share of each pixel (*xs*, *ys*) the tone's dots (or, *light*, its white dots) cover."""
    hit = dot_cover(_samples(xs, ys, ss), t.v, t.c, t.r)
    return hit.reshape(len(xs), ss * ss).mean(axis=1)


def levels_fit(vals: np.ndarray, cov: np.ndarray, light: bool) -> tuple[float, float, float] | None:
    """(ink, paper, residual RMS) of *vals* = paper + (ink - paper) cov (light: ink + (paper - ink) cov), least
    squares; None when the fit makes ink no darker than paper."""
    a = np.stack([np.ones_like(cov), cov], axis=1)
    sol, *_ = np.linalg.lstsq(a, vals, rcond=None)
    base, slope = float(sol[0]), float(sol[1])
    res = float(np.sqrt(np.mean((vals - a @ sol) ** 2)))
    if light:
        ink, paper = base, base + slope
    else:
        paper, ink = base, base + slope
    if paper - ink < 4:
        return None
    return ink, paper, res


def _phase(z: np.ndarray, pts: np.ndarray, v: np.ndarray, light: bool) -> np.ndarray:
    """A dot's centre from the phase of the ground *z* (shade out) at the lattice's two fundamentals."""
    k = np.linalg.inv(v)  # (columns: the reciprocal vectors, v_j . k_i = delta)
    ab = []
    for i in range(2):
        f = np.sum(z * np.exp(-2j * np.pi * (pts @ k[:, i])))
        theta = np.angle(f if light else -f)
        ab.append(-theta / (2 * np.pi))
    return np.array(ab) @ v


def tone_fit(g: np.ndarray, ground: np.ndarray, width: int, height: int, most: int = 3000) -> Tone | None:
    """The dot tone of the grey page *g* on *ground*: `lattice`, then the dots' centre from the phase, their radius,
    white or dark, and the levels by least squares against the ground's pixels (each drawn supersampled, as an SVG
    pattern of circles is drawn), the centre refined round the phase's. None where no lattice is found."""
    found = lattice(g, ground)
    if found is None:
        return None
    v, conf, shade = found
    ys, xs = np.nonzero(ground)
    if xs.size > most:
        pick = np.random.default_rng(xs.size).choice(xs.size, most, replace=False)
        ys, xs = ys[pick], xs[pick]
    vals = g[ys, xs].astype(np.float64)
    z = vals - shade[ys, xs]
    z = z - z.mean()
    pts = np.stack([xs + 0.5, ys + 0.5], axis=1)
    cell = abs(float(np.linalg.det(v)))
    best: tuple[float, Tone] | None = None
    for light in (False, True):
        c0 = _phase(z, pts, v, light)
        for cov in (0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65):
            r = math.sqrt(cov * cell / math.pi)
            t = Tone(v, c0, r, light, 0, 0)
            lv = levels_fit(vals, coverage_at(xs, ys, t), light)
            if lv is not None and (best is None or lv[2] < best[0]):
                best = (lv[2], Tone(v, c0, r, light, lv[0], lv[1]))
    if best is None:
        return None
    t = best[1]
    for _round in range(2):  # the centre on a grid round the phase's, then the radius round the best
        for da in np.linspace(-0.3, 0.3, 7):
            for db in np.linspace(-0.3, 0.3, 7):
                c = t.c + da * v[0] + db * v[1]
                lv = levels_fit(vals, coverage_at(xs, ys, Tone(v, c, t.r, t.light, 0, 0)), t.light)
                if lv is not None and lv[2] < best[0]:
                    best = (lv[2], Tone(v, c, t.r, t.light, lv[0], lv[1]))
        t = best[1]
        for f in (0.85, 0.92, 1.08, 1.15):
            lv = levels_fit(vals, coverage_at(xs, ys, Tone(v, t.c, t.r * f, t.light, 0, 0)), t.light)
            if lv is not None and lv[2] < best[0]:
                best = (lv[2], Tone(v, t.c, t.r * f, t.light, lv[0], lv[1]))
        t = best[1]
    var = float(vals.var())
    sh = shade[ys, xs]
    return Tone(t.v, t.c, t.r, t.light, t.ink, t.paper, conf, 1.0 - best[0] ** 2 / max(var, 1e-6),
                float(np.percentile(sh, 95) - np.percentile(sh, 5)))


def render_tone(shape: tuple[int, int], origin: tuple[float, float], t: Tone, ss: int = 4) -> np.ndarray:
    """The tone drawn on a grey crop of *shape* whose top-left pixel is at *origin* (x, y) of the page, each pixel
    *ss* x *ss* samples (an SVG pattern of circles, anti-aliased)."""
    h, w = shape
    ys, xs = np.mgrid[0:h, 0:w]
    cov = coverage_at(xs.ravel() + origin[0], ys.ravel() + origin[1], t, ss).reshape(h, w)
    if t.light:
        return (t.ink + (t.paper - t.ink) * cov).astype(np.float32)
    return (t.paper + (t.ink - t.paper) * cov).astype(np.float32)


def tone_refit(gl: np.ndarray, ground: np.ndarray, origin: tuple[float, float], t: Tone) -> Tone:
    """The reader's own fit of the stored tone *t* (already at its resolution) to the ring *ground* of its grey crop
    *gl*: the centre from the phase there and a small grid round it, the levels by least squares; lattice and radius
    as stored."""
    ys, xs = np.nonzero(ground)
    if xs.size < 50:
        return t
    if xs.size > 5000:
        pick = np.random.default_rng(xs.size).choice(xs.size, 5000, replace=False)
        ys, xs = ys[pick], xs[pick]
    vals = gl[ys, xs].astype(np.float64)
    pts = np.stack([xs + origin[0] + 0.5, ys + origin[1] + 0.5], axis=1)
    shade = _norm_blur(gl.astype(np.float32), ground.astype(np.float32), max(3.0, 1.5 * t.pitch))
    z = vals - shade[ys, xs]
    z -= z.mean()
    c0 = _phase(z, pts, t.v, t.light)
    best: tuple[float, Tone] | None = None
    for da in np.linspace(-0.2, 0.2, 5):
        for db in np.linspace(-0.2, 0.2, 5):
            c = c0 + da * t.v[0] + db * t.v[1]
            lv = levels_fit(vals, coverage_at(xs + origin[0], ys + origin[1], Tone(t.v, c, t.r, t.light, 0, 0)),
                            t.light)
            if lv is not None and (best is None or lv[2] < best[0]):
                best = (lv[2], Tone(t.v, c, t.r, t.light, lv[0], lv[1], t.conf, t.r2, t.shade))
    return best[1] if best is not None else t


def tone_phase(gl: np.ndarray, mask: np.ndarray, t: Tone | None, origin: tuple[float, float],
               ring: int, freq: bool = True) -> dict[str, float]:
    """The lattice inside the mask against outside it, on the grey crop *gl*: at the two fundamentals of the tone *t*
    (the master's own lattice), the phase difference in periods (0 to 0.5), the amplitude inside over outside, and
    (*freq*) how far the peak inside lies off the outside's frequency (a share of it, searched within 20 % and 10
    degrees; an area a few periods across resolves no better than a period over its width)."""
    if t is None:
        return {}
    inner = cv2.erode(mask.astype(np.uint8), disc(1)) > 0
    outer = grow(mask, ring) & ~grow(mask, 1)
    if inner.sum() < 30 or outer.sum() < 30:
        return {}
    k = np.linalg.inv(t.v)
    out: dict[str, float] = {}
    phases, amps = [], []
    sides = []
    for where in (inner, outer):
        ys, xs = np.nonzero(where)
        if xs.size > 6000:
            pick = np.random.default_rng(xs.size).choice(xs.size, 6000, replace=False)
            ys, xs = ys[pick], xs[pick]
        z = gl[ys, xs].astype(np.float64)
        sides.append((z - z.mean(), np.stack([xs + origin[0] + 0.5, ys + origin[1] + 0.5], axis=1)))
    for i in range(2):
        f = [np.sum(z * np.exp(-2j * np.pi * (pts @ k[:, i]))) / len(z) for z, pts in sides]
        d = np.angle(f[0]) - np.angle(f[1])
        phases.append(abs((d + np.pi) % (2 * np.pi) - np.pi) / (2 * np.pi))
        amps.append(abs(f[0]) / max(abs(f[1]), 1e-9))
    out["phase"] = float(max(phases))
    out["amp"] = float(np.mean(amps))
    if freq:
        z, pts = sides[0]
        k1 = k[:, 0]
        best, best_k = -1.0, k1
        for s in np.linspace(0.8, 1.2, 11):
            for a in np.deg2rad(np.linspace(-10, 10, 9)):
                ca, sa = math.cos(a), math.sin(a)
                kk = s * np.array([ca * k1[0] - sa * k1[1], sa * k1[0] + ca * k1[1]])
                v = abs(np.sum(z * np.exp(-2j * np.pi * (pts @ kk))))
                if v > best:
                    best, best_k = v, kk
        out["freq"] = float(np.linalg.norm(best_k - k1) / np.linalg.norm(k1))
    return out


def edge_dots(gl: np.ndarray, mask: np.ndarray, t: Tone | None) -> dict[str, float]:
    """Dots cut or merged along the mask's edge on the grey crop *gl*: the dots (pieces darker - lighter, for white
    dots - than the middle of ink and paper) that touch the edge, smaller than half or larger than 1.8 times the
    median dot of the ground 5-14 px out, per 100 px of edge; and the same along a line 8 px out on the ground
    itself (what the tone has there by itself). None where the dots are not resolved (a median dot under 3 px)."""
    if t is None:
        return {}
    thr = 0.5 * (t.ink + t.paper)
    dots = (gl > thr) if t.light else (gl < thr)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(dots.astype(np.uint8), connectivity=8)
    din, dout = inside_dist(mask), outside_dist(mask)
    ref = (~mask) & (dout >= 5) & (dout <= 14)
    out_of_ref = np.bincount(labels[~ref].ravel(), minlength=n)
    whole = (out_of_ref == 0) & (np.arange(n) > 0)
    if whole.sum() < 5:
        return {}
    med = float(np.median(stats[whole, 4]))
    if med < 3:
        return {}

    def rate(line: np.ndarray) -> float:
        ids = np.unique(labels[line & dots])
        ids = ids[ids > 0]
        bad = int(((stats[ids, 4] < 0.5 * med) | (stats[ids, 4] > 1.8 * med)).sum())
        return 100.0 * bad / max(1, int(line.sum()))

    edge = mask & (din <= 1.0)
    base = (~mask) & (dout > 7.5) & (dout <= 8.5)
    return {"dots": rate(edge), "dots_base": rate(base)}


# ------------------------------------------------------------------ A: the raster patch and the reader's fits
def feather_alpha(mask: np.ndarray, f: int) -> np.ndarray:
    """The patch's alpha: 1 inside *mask*, ramping to 0 over *f* px inwards from its edge (0: a hard edge)."""
    if f <= 0:
        return mask.astype(np.float32)
    return np.clip((inside_dist(mask) - 0.5) / f, 0.0, 1.0).astype(np.float32)


def place(arr: np.ndarray, m: Master) -> np.ndarray:
    """A writer's layer (float) as the reader puts it on master *m*: scaled by the page's fractions (its page box
    as it believes it), with no knowledge of the master's shift."""
    return resample(arr.astype(np.float32), m.scale)


def place_true(arr: np.ndarray, m: Master) -> np.ndarray:
    """A writer's array where the page's content lies on master *m* (scaled and moved as the master was made)."""
    out = resample(arr.astype(np.float32), m.scale)
    return moved(out, *offset_of(m, out.shape))


RING_Q = (10, 50, 90)  # the percentiles of the ground round the mask the writer stores for the reader's gain fit


def ring_band(mask: np.ndarray, s: float) -> np.ndarray:
    """The ring 2-6 px (writer px, *s* the master's scale) round *mask*: where the gain fit compares the grounds."""
    return grow(mask, max(2, int(round(6 * s)))) & ~grow(mask, max(1, int(round(2 * s))))


def ring_quantiles(grey: np.ndarray, mask: np.ndarray, s: float = 1.0) -> np.ndarray | None:
    ring = ring_band(mask, s)
    return np.percentile(grey[ring], RING_Q).astype(np.float64) if ring.sum() >= 20 else None


def gain_fit(layer: np.ndarray, base_l: np.ndarray, mask: np.ndarray, s: float, stored: np.ndarray | None
             ) -> np.ndarray:
    """The reader's gain and offset for a placed patch (*layer*, straight colour) on its master (*base_l*, grey):
    the writer stores three numbers with the patch, the 10th, 50th and 90th percentile of its page's grey in the ring
    2-6 px round the mask (statistics, no pixels of the page); the reader takes the same of its master's ring at the
    same page fractions and maps the patch through the line that joins them best (least squares, a gain of 0.85 to
    1.18; an offset alone where the writer's ring spreads less than 12 levels). The same content on both sides, so a
    busy ring is no worse a reference than a flat one; what the master's scaling does to the 10th and 90th
    percentile of a ring with thin lines it does to the patch as well."""
    mine = ring_quantiles(base_l, mask, s)
    if stored is None or mine is None:
        return layer
    if stored[2] - stored[0] < 12:
        gain = 1.0
    else:
        x = stored - stored.mean()
        gain = float(np.clip((x * (mine - mine.mean())).sum() / (x * x).sum(), 0.85, 1.18))
    off = float(np.median(mine - gain * stored))
    return np.clip(layer * gain + off, 0, 255)


def over(base: np.ndarray, layer: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    a = alpha[..., None] if layer.ndim == 3 else alpha
    return base.astype(np.float32) * (1 - a) + layer.astype(np.float32) * a


def seam_scores(comp: np.ndarray, ideal: np.ndarray, mask: np.ndarray) -> dict[str, float]:
    """A layer's result *comp* (grey) on the master against the *ideal* (the reader's own erase of its master,
    grey) within the placed erase *mask* (bool):

    * ``mae``: mean absolute difference from the ideal inside the mask (grey levels; made-up content differs from any
      other made-up content, so this is a difference, not an error);
    * ``ring_mae`` and ``ring_bias``: the same, and its signed mean, in the band 1-6 px inside the mask's edge;
    * ``step``: the mean absolute difference of neighbouring pixels across the mask's edge over that of neighbouring
      pixels in the ground 4-10 px outside it (1 = the edge is no busier than the page's own texture; a seam is more);
    * ``energy``: the gradient magnitude within 3 px of the edge, both sides, over that in the same ground."""
    din, dout = inside_dist(mask), outside_dist(mask)
    if mask.sum() < 10:
        return {}
    d = comp - ideal
    band = mask & (din <= 6)
    ref = (~mask) & (dout >= 4) & (dout <= 10)
    out = {"mae": float(np.abs(d[mask]).mean()), "ring_mae": float(np.abs(d[band]).mean()),
           "ring_bias": float(d[band].mean())}
    for name, img in (("", comp), ("_ideal", ideal)):
        across = np.concatenate([np.abs(img[:, 1:] - img[:, :-1])[mask[:, 1:] != mask[:, :-1]],
                                 np.abs(img[1:] - img[:-1])[mask[1:] != mask[:-1]]])
        ref_pairs = np.concatenate([np.abs(img[:, 1:] - img[:, :-1])[ref[:, 1:] & ref[:, :-1]],
                                    np.abs(img[1:] - img[:-1])[ref[1:] & ref[:-1]]])
        texture = max(float(ref_pairs.mean()) if ref_pairs.size else 0.0, 1.0)  # (a level: flat paper)
        out["step" + name] = float(across.mean()) / texture if across.size else float("nan")
        gx, gy = cv2.Sobel(img, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(img, cv2.CV_32F, 0, 1, ksize=3)
        mag = np.hypot(gx, gy)
        edge = (mask & (din <= 3)) | ((~mask) & (dout <= 3))
        out["energy" + name] = float(mag[edge].mean()) / max(float(mag[ref].mean()) if ref.any() else 0.0, 2.0)
    return out


def ideal_fill(master: np.ndarray, hole: np.ndarray, engine: str, eraser: Any) -> tuple[np.ndarray, str]:
    """The reader's own erase of *hole* (bool, the master) on its *master*: the writer's engine (LaMa in the
    program's window, the tone fill, the plain ground's fill), else the paper fill with the colour of the ring 2-6 px
    round the hole (the file's ``fill`` with ``auto``); only the hole is changed. And what filled it."""
    from taslation.render import artwork, pagescale

    img = master.copy()
    ps = pagescale.page_scale(master.shape[0])
    used = engine
    done = False
    if engine == "tone":
        done = artwork.fill_tone(img, hole, ps)
        used = "tone" if done else "lama"
    elif engine == "fine":
        done = artwork.fill_fine(img, hole, ps)
        used = "fine" if done else "lama"
    elif engine == "ground":
        done = artwork.fill_ground(img, hole, scale=ps)
        used = "ground" if done else "paper"
    if not done and used in ("lama", "telea"):
        ys, xs = np.nonzero(hole)
        wx0, wy0, wx1, wy1 = artwork.window(img.shape, int(xs.min()), int(ys.min()), int(ys.max() - ys.min() + 1),
                                            int(xs.max() - xs.min() + 1))
        part, h = img[wy0:wy1, wx0:wx1], hole[wy0:wy1, wx0:wx1]
        if min(part.shape[:2]) >= artwork.SMALLEST:
            filled = eraser._fill(np.ascontiguousarray(part), h) if used == "lama" else artwork.telea(part, h)
            if filled is not None:
                part[h] = filled[h]
                done = True
        if not done:
            used = "paper"
    if not done:
        ring = grow(hole, 6) & ~grow(hole, 2)
        colour = np.median(img[ring], axis=0) if ring.any() else np.array([255, 255, 255])
        img[hole] = np.round(colour).astype(np.uint8)
    out = master.copy()
    out[hole] = img[hole]
    return out, used


# ------------------------------------------------------------------ C: vectorising
def _bez(b: np.ndarray, t: np.ndarray) -> np.ndarray:
    mt = 1 - t
    return ((mt ** 3)[:, None] * b[0] + (3 * mt * mt * t)[:, None] * b[1] + (3 * mt * t * t)[:, None] * b[2]
            + (t ** 3)[:, None] * b[3])


def _bez1(b: np.ndarray, t: np.ndarray) -> np.ndarray:
    mt = 1 - t
    return (3 * mt * mt)[:, None] * (b[1] - b[0]) + (6 * mt * t)[:, None] * (b[2] - b[1]) + (3 * t * t)[:, None] * (
        b[3] - b[2])


def _bez2(b: np.ndarray, t: np.ndarray) -> np.ndarray:
    return (6 * (1 - t))[:, None] * (b[2] - 2 * b[1] + b[0]) + (6 * t)[:, None] * (b[3] - 2 * b[2] + b[1])


def _unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-12 else np.array([1.0, 0.0])


def _generate(d: np.ndarray, u: np.ndarray, t1: np.ndarray, t2: np.ndarray) -> np.ndarray:
    """The cubic through d[0] and d[-1] with tangents *t1* and *t2* (t2 pointing back) whose two handles fit the
    points *d* at the parameters *u* best (least squares, Schneider's)."""
    b0, b1, b2, b3 = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3
    a1, a2 = b1[:, None] * t1, b2[:, None] * t2
    c00, c01, c11 = float((a1 * a1).sum()), float((a1 * a2).sum()), float((a2 * a2).sum())
    tmp = d - (b0 + b1)[:, None] * d[0] - (b2 + b3)[:, None] * d[-1]
    x0, x1 = float((a1 * tmp).sum()), float((a2 * tmp).sum())
    det = c00 * c11 - c01 * c01
    seg = float(np.linalg.norm(d[-1] - d[0]))
    al = ar = seg / 3
    if abs(det) > 1e-12:
        l_, r_ = (x0 * c11 - x1 * c01) / det, (c00 * x1 - c01 * x0) / det
        if l_ > 1e-6 * seg and r_ > 1e-6 * seg:
            al, ar = l_, r_
    return np.array([d[0], d[0] + al * t1, d[-1] + ar * t2, d[-1]])


def fit_cubic(d: np.ndarray, t1: np.ndarray, t2: np.ndarray, tol: float, depth: int = 0) -> list[np.ndarray]:
    """Cubic Bezier curves through the points *d* within *tol* px (Schneider's fit: chord-length parameters, Newton
    steps on them, a split at the worst point with the tangent there)."""
    n = len(d)
    if n <= 2 or depth > 30:
        dist = float(np.linalg.norm(d[-1] - d[0])) / 3
        return [np.array([d[0], d[0] + t1 * dist, d[-1] + t2 * dist, d[-1]])]
    seg = np.linalg.norm(np.diff(d, axis=0), axis=1)
    u = np.concatenate([[0.0], np.cumsum(seg)])
    u = u / max(u[-1], 1e-12)
    b = _generate(d, u, t1, t2)
    err2 = ((_bez(b, u) - d) ** 2).sum(axis=1)
    worst = int(np.argmax(err2[1:-1])) + 1 if n > 2 else 1
    if err2.max() <= tol * tol:
        return [b]
    if err2.max() <= 4 * tol * tol:
        for _ in range(4):
            q_ = _bez(b, u) - d
            q1, q2 = _bez1(b, u), _bez2(b, u)
            num = (q_ * q1).sum(axis=1)
            den = (q1 * q1).sum(axis=1) + (q_ * q2).sum(axis=1)
            u = np.clip(u - np.where(np.abs(den) > 1e-12, num / den, 0.0), 0.0, 1.0)
            b = _generate(d, u, t1, t2)
            err2 = ((_bez(b, u) - d) ** 2).sum(axis=1)
            worst = int(np.argmax(err2[1:-1])) + 1
            if err2.max() <= tol * tol:
                return [b]
    tc = _unit(d[max(0, worst - 3)] - d[min(n - 1, worst + 3)])
    return fit_cubic(d[:worst + 1], t1, tc, tol, depth + 1) + fit_cubic(d[worst:], -tc, t2, tol, depth + 1)


def _smooth_closed(p: np.ndarray, sigma: float) -> np.ndarray:
    k = int(3 * sigma) + 1
    w = np.exp(-0.5 * (np.arange(-k, k + 1) / sigma) ** 2)
    w /= w.sum()
    ext = np.concatenate([p[-k:], p, p[:k]])
    return np.stack([np.convolve(ext[:, i], w, mode="valid") for i in range(2)], axis=1)


def _resample_closed(p: np.ndarray, step: float) -> np.ndarray:
    q_ = np.concatenate([p, p[:1]])
    seg = np.linalg.norm(np.diff(q_, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    n = max(8, int(s[-1] / step))
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(t, s, q_[:, 0]), np.interp(t, s, q_[:, 1])], axis=1)


def corners_of(p: np.ndarray) -> list[int]:
    """The corners of a closed outline *p* (points 0.5 px apart): a turn of 50 degrees or more over 1.5 px each way,
    the sharpest within that."""
    n = len(p)
    k = 3
    a, b = p - np.roll(p, k, axis=0), np.roll(p, -k, axis=0) - p
    cos = (a * b).sum(axis=1) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) + 1e-12)
    turn = np.degrees(np.arccos(np.clip(cos, -1, 1)))
    peak = np.ones(n, bool)
    for s in range(1, k + 1):
        peak &= (turn >= np.roll(turn, s)) & (turn > np.roll(turn, -s))
    return list(np.flatnonzero((turn >= 50) & peak))


def snap_corners(p: np.ndarray, corners: list[int]) -> np.ndarray:
    """*p* with each corner moved to where the lines fitted to its two sides (1 to 4 px from it) meet, when that is
    within 1.5 px: the smoothing and the contour's own pixels round a corner off, and curves fitted from the rounded
    point bulged past the side (polygons cut it)."""
    n = len(p)
    out = p.copy()
    for c in corners:
        lines = []
        for sign in (1, -1):
            pts = p[[(c + sign * j) % n for j in range(2, 9)]]
            centre = pts.mean(axis=0)
            _, _, vt = np.linalg.svd(pts - centre)
            lines.append((centre, vt[0]))
        (p1, d1), (p2, d2) = lines
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 0.2:
            continue
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        hit = p1 + t * d1
        if np.linalg.norm(hit - p[c]) <= 1.5:
            out[c] = hit
    return out


def fit_closed(p: np.ndarray, corners: list[int], tol: float) -> list[np.ndarray]:
    """A closed outline *p* (points 0.5 px apart, its *corners* snapped) as cubic curves: split at the corners, each
    piece fitted within *tol* (`fit_cubic`); an outline without corners is split in two with the tangent kept
    across."""
    n = len(p)
    corners = list(corners)
    smooth = not corners
    if smooth:
        corners = [0, n // 2]
    out: list[np.ndarray] = []
    for j, c in enumerate(corners):
        e = corners[(j + 1) % len(corners)]
        idx = np.arange(c, e + 1) if e > c else np.concatenate([np.arange(c, n), np.arange(0, e + 1)])
        d = p[idx]
        if len(d) < 2:
            continue
        if smooth:
            t1 = _unit(p[(c + 3) % n] - p[(c - 3) % n])
            t2 = -_unit(p[(e + 3) % n] - p[(e - 3) % n])
        else:  # (at a corner, over 3 px of the side: the smoothing rounds the corner's first pixel)
            j = max(1, min(6, len(d) // 3))
            t1 = _unit(d[j] - d[0])
            t2 = _unit(d[-1 - j] - d[-1])
        out += fit_cubic(d, t1, t2, tol)
    return out


@dataclass
class Shape:
    """A shape's outlines in the writer's crop (its continuous coordinates): cubic curves per subpath, and polygons
    of the same tolerance; the share of its area in pieces too small to keep."""

    curves: list[list[np.ndarray]]
    polys: list[np.ndarray]
    dropped: float
    perimeter: float  # px: the outline's length before fitting


def vectorise(cov: np.ndarray, tol: float, least: float = 1.0) -> Shape:
    """The shape where coverage *cov* (0-1, the writer's crop) is half or more, as closed outlines: contours with
    holes (OpenCV, on the coverage scaled up `UP` times by a cubic), each moved half a pixel off its filled side
    (where the coverage crosses a half), smoothed, sampled every 0.5 px, and fitted within *tol* px (`fit_closed`;
    `cv2.approxPolyDP` for the polygons). Pieces and holes under *least* px of area are dropped."""
    big = cv2.resize(cov.astype(np.float32), None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
    binm = (big >= 0.5).astype(np.uint8)
    contours, _ = cv2.findContours(binm, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    total = max(1.0, float(binm.sum()) / UP / UP)
    curves, polys, dropped, perim = [], [], 0.0, 0.0
    h, w = binm.shape
    for cnt in contours:
        area = abs(cv2.contourArea(cnt)) / UP / UP
        p = cnt[:, 0, :].astype(np.float64)
        if len(p) < 6 or area < least:
            dropped += area
            continue
        t = np.roll(p, -2, axis=0) - np.roll(p, 2, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        nrm = np.stack([t[:, 1], -t[:, 0]], axis=1)
        probe = np.round(p + 1.5 * nrm).astype(int)
        probe[:, 0] = np.clip(probe[:, 0], 0, w - 1)
        probe[:, 1] = np.clip(probe[:, 1], 0, h - 1)
        if binm[probe[:, 1], probe[:, 0]].mean() > 0.5:
            nrm = -nrm
        p = _smooth_closed(p + 0.5 * nrm, 1.5)
        p = (p + 0.5) / UP
        p = _resample_closed(p, 0.5)
        perim += float(np.linalg.norm(np.diff(np.concatenate([p, p[:1]]), axis=0), axis=1).sum())
        corners = corners_of(p)
        p = snap_corners(p, corners)
        curves.append(fit_closed(p, corners, tol))
        polys.append(cv2.approxPolyDP(p.astype(np.float32).reshape(-1, 1, 2), tol, True)[:, 0, :].astype(np.float64))
    return Shape(curves, polys, dropped / total, perim)


def flatten(curves: list[np.ndarray], scale: float) -> np.ndarray:
    """A subpath's curves as one polygon at *scale* (a point every px or so)."""
    pts = []
    for b in curves:
        n = int(np.clip(np.ceil(np.linalg.norm(np.diff(b, axis=0), axis=1).sum() * scale), 3, 64))
        pts.append(_bez(b, np.linspace(0, 1, n, endpoint=False)))
    return np.concatenate(pts) if pts else np.zeros((0, 2))


def render_paths(subpaths: list[np.ndarray], shape: tuple[int, int], scale: float, ss: int = 8) -> np.ndarray:
    """The coverage (0-1) of the closed polygons *subpaths* (writer crop coordinates) drawn at *scale* on a crop of
    *shape*, even-odd (holes stay holes), each pixel *ss* x *ss* samples, OpenCV's polygon fill on the fine grid."""
    h, w = shape
    if ss * ss * h * w > 40_000_000:
        ss = 4
    canvas = np.zeros((h * ss, w * ss), np.uint8)
    polys = [np.round((p * scale * ss - 0.5) * 16).astype(np.int32) for p in subpaths if len(p) >= 3]
    if polys:
        cv2.fillPoly(canvas, polys, 255, lineType=cv2.LINE_8, shift=4)
    return cv2.resize(canvas.astype(np.float32) / 255.0, (w, h), interpolation=cv2.INTER_AREA)


def svg_path(subpaths: list[Any], unit: float, curves: bool) -> str:
    """The SVG path data of *subpaths* (curves, or polygons) in whole units of *unit* px, relative steps."""
    parts = []
    for sp in subpaths:
        if curves:
            if not sp:
                continue
            pts = np.round(np.array([sp[0][0]] + [x for b in sp for x in b[1:]]) / unit).astype(int)
            out = [f"M{pts[0][0]} {pts[0][1]}c"]
            cur = pts[0]
            nums = []
            for i in range(1, len(pts), 3):
                c1, c2, e = pts[i] - cur, pts[i + 1] - cur, pts[i + 2] - cur
                nums.append(f"{c1[0]} {c1[1]} {c2[0]} {c2[1]} {e[0]} {e[1]}")
                cur = pts[i + 2]
            out.append(" ".join(nums))
            parts.append("".join(out) + "z")
        else:
            pts = np.round(np.asarray(sp) / unit).astype(int)
            if len(pts) < 3:
                continue
            steps = np.diff(pts, axis=0)
            parts.append(f"M{pts[0][0]} {pts[0][1]}l" + " ".join(f"{a} {b}" for a, b in steps) + "z")
    return "".join(parts)


def boundary_distance(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """The mean and 95th percentile distance (px) between the edges of the binary shapes *a* and *b*, both ways."""
    ea = a & ~(cv2.erode(a.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    eb = b & ~(cv2.erode(b.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    if not ea.any() or not eb.any():
        return float("nan"), float("nan")
    da = cv2.distanceTransform((~ea).astype(np.uint8), cv2.DIST_L2, 5)
    db = cv2.distanceTransform((~eb).astype(np.uint8), cv2.DIST_L2, 5)
    d = np.concatenate([db[ea], da[eb]])
    return float(d.mean()), float(np.percentile(d, 95))


def line_cov(after: np.ndarray, mask: np.ndarray, dark_ground: bool) -> tuple[np.ndarray, float]:
    """The lines of the drawing in the writer's erase inside the mask (C i): the coverage of what is 60 levels or more
    darker (lighter on a dark ground) than the erase's median there, in pieces 6 px long or more joined side to side
    at a third of the ink (4-connected: a fine tone's dots, which touch only at their corners, are no line; an
    anti-aliased diagonal line is joined by its grey); and their ink's grey level."""
    g = luma(after)
    vals = g[mask]
    if vals.size < 20:
        return np.zeros(mask.shape, np.float32), 0.0
    ground = float(np.median(vals))
    if dark_ground:
        ink = max(ground + 60, float(np.percentile(vals, 98)))
        cov = np.clip((g - ground) / max(ink - ground, 1), 0, 1)
    else:
        ink = min(ground - 60, float(np.percentile(vals, 2)))
        cov = np.clip((ground - g) / max(ground - ink, 1), 0, 1)
    cov = np.where(mask, cov, 0).astype(np.float32)
    piece = (cov >= 0.35).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(piece, connectivity=4)
    keep = np.maximum(stats[:, 2], stats[:, 3]) >= 6
    keep[0] = False
    near = cv2.dilate(keep[labels].astype(np.uint8), disc(1)) > 0
    cov = np.where(near, cov, 0).astype(np.float32)
    dark = cov >= 0.9
    level = float(np.median(g[dark])) if dark.any() else ink
    return cov, level


def lettering_cov(before: np.ndarray, mask: np.ndarray, dark: bool) -> np.ndarray:
    """The original lettering inside the mask (C ii, the stand-in for lettering someone drew): its coverage between
    the mask's 3rd and 97th percentiles of grey (dark strokes; light ones for lettering read as light), in the mask
    less its outer 3 px (the erase's growth past the lettering's ring, which holds the drawing round it)."""
    g = luma(before)
    vals = g[mask]
    if vals.size < 20:
        return np.zeros(mask.shape, np.float32)
    lo, hi = float(np.percentile(vals, 3)), float(np.percentile(vals, 97))
    if hi - lo < 40:
        return np.zeros(mask.shape, np.float32)
    cov = (g - lo) / (hi - lo) if dark else (hi - g) / (hi - lo)
    return np.where(inside_dist(mask) > 3, np.clip(cov, 0, 1), 0).astype(np.float32)


def vector_scores(cov: np.ndarray, shape: Shape, scales: tuple[float, ...], page_h: int,
                  grey: np.ndarray | None, ink: float, under: np.ndarray) -> list[dict[str, float]]:
    """A vectorised *shape* against the bitmap *cov* (its coverage, the writer's crop) at each scale: both drawn on
    the master's crop (the bitmap scaled as the masters are), IoU of their halves, boundary distance in px and in
    page fractions, coverage MAE; and at 1.0 what the flat-filled outline loses against the page's grey (*grey*):
    the outline filled with *ink* over *under* (grey: what lies under the shape: the erase for lettering, a flat
    ground for lines), the mean absolute difference where either covers a twentieth of a pixel or more."""
    rows = []
    for curves in (True, False):
        for s in scales:
            h, w = int(round(cov.shape[0] * s)), int(round(cov.shape[1] * s))
            ref = resample(cov, s) if s != 1.0 else cov
            ref = np.clip(ref, 0, 1)
            sub_s = [flatten(sp, s) for sp in shape.curves] if curves else shape.polys
            got = render_paths(sub_s, (h, w), s)
            a, b = got >= 0.5, ref >= 0.5
            union = int((a | b).sum())
            mean, p95 = boundary_distance(a, b)
            row = {"curves": curves, "scale": s, "iou": float((a & b).sum()) / max(1, union), "bd_mean": mean,
                   "bd_p95": p95, "bd_frac": mean / (page_h * s) if np.isfinite(mean) else float("nan"),
                   "cov_mae": float(np.abs(got - ref)[grow(b | a, 2)].mean()) if (a | b).any() else float("nan")}
            if s == 1.0 and grey is not None:
                drawn = under * (1 - got) + ink * got
                near = (got >= 0.05) | (ref >= 0.05)
                row["grey_lost"] = float(np.abs(drawn - grey)[near].mean()) if near.any() else float("nan")
            rows.append(row)
    return rows


# ------------------------------------------------------------------ D: sizes
def png_bytes(rgb: np.ndarray, alpha: np.ndarray) -> int:
    """The bytes of the patch as a PNG (grey and alpha where the patch is grey, else RGBA), cut to its alpha's box."""
    ys, xs = np.nonzero(alpha > 0)
    if not xs.size:
        return 0
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    a = np.round(alpha[y0:y1, x0:x1] * 255).astype(np.uint8)
    c = np.where(a[..., None] > 0, rgb[y0:y1, x0:x1], 0).astype(np.uint8)
    buf = io.BytesIO()
    if int(np.abs(c.astype(np.int16) - c[..., :1].astype(np.int16)).max()) <= 2:
        Image.fromarray(np.dstack([c[..., 0], a]), "LA").save(buf, "PNG", optimize=True)
    else:
        Image.fromarray(np.dstack([c, a]), "RGBA").save(buf, "PNG", optimize=True)
    return len(buf.getvalue())


def deflated(n_or_text: Any) -> int:
    data = n_or_text.encode("ascii") if isinstance(n_or_text, str) else n_or_text
    return len(zlib.compress(data, 9))


def raster_svg(rgb: np.ndarray, alpha: np.ndarray, box: tuple[int, ...]) -> tuple[int, int]:
    """(SVG bytes, the same deflated as in the ZIP) of a raster-only erase layer: one embedded PNG (base64)."""
    n = png_bytes(rgb, alpha)
    ys, xs = np.nonzero(alpha > 0)
    x, y = (int(xs.min()), int(ys.min())) if xs.size else (0, 0)
    wd, ht = (int(np.ptp(xs)) + 1, int(np.ptp(ys)) + 1) if xs.size else (0, 0)
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {box[2] - box[0]} {box[3] - box[1]}">'
            f'<image x="{x}" y="{y}" width="{wd}" height="{ht}" href="data:image/png;base64,')
    b64 = 4 * math.ceil(n / 3)
    raw = len(head) + b64 + len('"/></svg>')
    # (base64 deflates to about the PNG's own size: 6 bits of a byte carry it)
    return raw, int(n * 1.02) + deflated(head) + 20


def runs_bytes(mask: np.ndarray, page_h: int) -> tuple[int, int]:
    """(bytes, deflated) of the mask as the file's ``runs``: the page cut into 2000 rows (and as many columns as its
    aspect gives), each row's runs as start and length."""
    f = 2000.0 / page_h
    small = cv2.resize(mask.astype(np.uint8), None, fx=f, fy=f, interpolation=cv2.INTER_NEAREST)
    rows = []
    for y in range(small.shape[0]):
        r = small[y]
        if not r.any():
            continue
        d = np.diff(np.concatenate([[0], r, [0]]).astype(np.int8))
        st, en = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        rows.append(f"[{y}," + ",".join(f"{a},{b - a}" for a, b in zip(st, en)) + "]")
    text = "[" + ",".join(rows) + "]"
    return len(text), deflated(text)


# ------------------------------------------------------------------ measuring one region on the masters
@dataclass
class Writer:
    """What the writer has for a region: its crop of the page before and after the erase, the mask, the class and
    what it made of the ground (the tone, a plane for the gradient, the lines and their ink), all at 1.0."""

    meta: dict[str, Any]
    before: np.ndarray
    after: np.ndarray
    mask: np.ndarray
    tone: Tone | None
    plane: np.ndarray  # a + b x + c y (grey) over the ring round the mask, x and y in page px
    lines: np.ndarray
    line_ink: float
    line_shape: Shape | None
    letters: np.ndarray
    letter_shape: Shape | None
    tone_found: Tone | None = None  # the lattice fitted whether sure or not (*tone* holds it only when sure)
    ring_q: np.ndarray | None = None  # `RING_Q` of the page's grey round the mask, stored for the reader's gain fit
    grown_mask: np.ndarray | None = None  # the mask grown by `GROW` px (`grown_erase`)
    grown_after: np.ndarray | None = None  # the writer's erase of the grown mask
    grown_q: np.ndarray | None = None
    removed: np.ndarray | None = None  # what the erase took away (0-1: 100 grey levels or more of change)
    grown_lines: Shape | None = None  # the lines of the drawing in the grown erase, as paths (for `vector_g3`)
    grown_ink: float = 0.0


def writer_of(meta: dict[str, Any], work: Path) -> Writer:
    data = np.load(work / "erase" / f"{meta['rid']}.npz")
    before, after, mask = data["before"], data["after"], data["mask"].astype(bool)
    x0, y0 = meta["box"][:2]
    W, H = meta["page_size"]
    g = luma(before)
    found = tone = tone_fit(g, tone_ground(mask, TONE_BAND), W, H)
    if tone is not None and (tone.conf < TONE_CONF or tone.r2 < TONE_R2):
        tone = None  # (no sure lattice: the writer stores no pattern)
    if tone is not None:
        tone.c = tone.c + np.array([x0, y0])  # (to page coordinates)
    ring = ring_of(mask, RING_IN, RING_OUT)
    ys, xs = np.nonzero(ring)
    plane = plane_fit(g[ys, xs], xs + x0 + 0.5, ys + y0 + 0.5)
    dark_ground = meta["feats"].get("p50", 255) < 128
    lines, ink = line_cov(after, mask, dark_ground)
    unit_tol = TOL * H
    line_shape = vectorise(lines, unit_tol) if (lines >= 0.5).sum() >= 15 else None
    letters = lettering_cov(before, mask, meta["dark"])
    letter_shape = vectorise(letters, unit_tol) if (letters >= 0.5).sum() >= 15 else None
    removed = np.where(mask, np.clip(np.abs(luma(after) - g) / 100.0, 0, 1), 0).astype(np.float32)
    return Writer(meta, before, after, mask, tone, plane, lines, ink, line_shape, letters, letter_shape, found,
                  ring_quantiles(g, mask), removed=removed)


TOUCHED = 0.1  # a placed mask's coverage from which the reader takes the pixel into its hole
GROW = 3  # writer px the hole is grown by before the writer's erase in `raster_g3`
GROW_RAMP = 2  # px of that growth the patch's alpha ramps over (inwards from the grown mask's edge)


GROW_DRAWING = 50  # grey levels off the local ground from which a pixel of the growth band can be the drawing's
GROW_LOST = 30  # grey levels a drawing's pixel in the band must lighten by in an erase to count as erased


def careful_growth(before: np.ndarray, mask: np.ndarray, dark_ground: bool) -> tuple[np.ndarray, np.ndarray]:
    """The hole grown by `GROW` px into the ground only: a pixel of the band is left out when it lies within 1 px of a
    stroke (8-connected, `GROW_DRAWING` levels off the median of 15 x 15 px round it) that reaches 2 px or more
    past the band, that is the drawing rather than the lettering's halo. Returns the grown hole and the drawing's
    own pixels in the plain band (where a plain growth would erase it). A tone of one-pixel dots joined corner to
    corner counts as one stroke, so on it the hole stays the tight mask."""
    g = luma(before)
    med = cv2.medianBlur(np.clip(g, 0, 255).astype(np.uint8), 15).astype(np.float32)
    ink = ((g - med) if dark_ground else (med - g)) > GROW_DRAWING
    n, lab = cv2.connectedComponents(ink.astype(np.uint8), connectivity=8)
    reach = np.zeros(n, bool)
    reach[np.unique(lab[ink & ~grow(mask, GROW + 2)])] = True
    reach[0] = False
    drawing = reach[lab]
    band = grow(mask, GROW) & ~mask
    return mask | (band & ~grow(drawing, 1)), band & drawing


def grown_erase(w: Writer, page: np.ndarray, eraser: Any) -> dict[str, float]:
    """The writer's erase again on the hole grown by `GROW` px into the ground (`careful_growth`; the same engine, on
    the page as it was): the patch `raster_g3` ramps its alpha over the outer `GROW_RAMP` px of it, so its soft edge
    lies on ground the engine made rather than on the lettering's halo the tight mask leaves at its edge, and it
    still holds no pixel of the page outside its mask. Returns what a plain growth (every pixel within `GROW` px)
    would have done to the drawing: the share of the band that is drawing and the share of that its erase takes."""
    x0, y0, x1, y1 = w.meta["box"]
    dark_ground = w.meta["feats"].get("p50", 255) < 128
    grown, band_drawing = careful_growth(w.before, w.mask, dark_ground)
    plain_band = grow(w.mask, GROW) & ~w.mask
    facts = {"grow_band_drawing": float(band_drawing.sum() / max(1, plain_band.sum())), "grow_lost_plain": 0.0,
             "grow_band_kept": float((plain_band & ~grown).sum() / max(1, plain_band.sum()))}
    if band_drawing.any():  # (the plain growth's erase, for the report only)
        hole = np.zeros(page.shape[:2], bool)
        hole[y0:y1, x0:x1] = grow(w.mask, GROW)
        done_p, _ = ideal_fill(page, hole, w.meta["engine"], eraser)
        d = luma(done_p[y0:y1, x0:x1].astype(np.float32)) - luma(w.before)
        lost = band_drawing & ((-d if dark_ground else d) > GROW_LOST)
        facts["grow_lost_plain"] = float(lost.sum() / band_drawing.sum())
    hole = np.zeros(page.shape[:2], bool)
    hole[y0:y1, x0:x1] = grown
    done, _ = ideal_fill(page, hole, w.meta["engine"], eraser)
    w.grown_mask, w.grown_after = grown, done[y0:y1, x0:x1].astype(np.float32)
    w.grown_q = ring_quantiles(luma(w.before), grown)
    # (the vector layer on the grown hole needs the lines there too, or a line crossing the hole breaks at its edge)
    lines, w.grown_ink = line_cov(w.grown_after, grown, w.meta["feats"].get("p50", 255) < 128)
    w.grown_lines = vectorise(lines, TOL * w.meta["page_size"][1]) if (lines >= 0.5).sum() >= 15 else None
    return facts


def ground_model(w: Writer, base_l: np.ndarray, mask_m: np.ndarray, origin: tuple[float, float], s: float,
                 tone_refitted: Tone | None) -> np.ndarray:
    """The ground of the vector erase layer on the master's crop (grey): a flat fill of the reader's own ring colour
    (``fill`` ``auto``) for flat grounds and line art, the tone's pattern as the reader fitted it for a dot tone, the
    writer's plane (a linear gradient, page fractions) for gradients and busy drawings."""
    cls = w.meta["cls"]
    h, wd = mask_m.shape
    if cls == "tone" and tone_refitted is not None:
        return render_tone((h, wd), origin, tone_refitted)
    if cls in ("flat_white", "flat_black", "lines"):
        ring = grow(mask_m, max(2, int(round(6 * s)))) & ~grow(mask_m, max(1, int(round(2 * s))))
        return np.full((h, wd), float(np.median(base_l[ring])) if ring.any() else 255.0, np.float32)
    ys, xs = np.mgrid[0:h, 0:wd]
    a, b, c = w.plane
    return (a + b * (xs + origin[0] + 0.5) / s + c * (ys + origin[1] + 0.5) / s).astype(np.float32)


def measure_region(w: Writer, masters: dict[str, np.ndarray], eraser: Any, keep: tuple[str, ...] = ()
                   ) -> tuple[list[dict[str, Any]], dict[str, dict[str, np.ndarray]]]:
    """Every representation of the region *w* on every master in *masters* (name: the master page): its scores
    (`seam_scores`, `tone_phase`, `edge_dots`, the lettering left visible) as rows; and the composites of the masters
    in *keep* (for the sheets)."""
    rows: list[dict[str, Any]] = []
    tiles: dict[str, dict[str, np.ndarray]] = {}
    meta = w.meta
    x0, y0, x1, y1 = meta["box"]
    W, H = meta["page_size"]
    for name, master in masters.items():
        m = BY_NAME[name]
        s = m.scale
        mx0, my0, mx1, my1 = int(round(x0 * s)), int(round(y0 * s)), int(round(x1 * s)), int(round(y1 * s))
        base = master[my0:my1, mx0:mx1].astype(np.float32)
        base_l = luma(base)
        mcov = np.clip(place(w.mask.astype(np.float32), m), 0, 1)
        mask_m = mcov > TOUCHED  # (the hole the reader erases: every pixel the mask touches, as the program takes
        # a hole it scales, `artwork.scaled_part`; at a half a lower resolution leaves the lettering's edge)
        if mask_m.sum() < 8:
            continue
        hole = np.zeros(master.shape[:2], bool)
        hole[my0:my1, mx0:mx1] = mask_m
        ideal_full, used = ideal_fill(master, hole, meta["engine"], eraser)
        ideal = ideal_full[my0:my1, mx0:mx1].astype(np.float32)
        ideal_l = luma(ideal)
        origin = (float(mx0), float(my0))
        comps: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        scored: dict[str, tuple[np.ndarray, np.ndarray]] = {}  # rep: (its mask, its ideal) where not the region's own

        def patch(after: np.ndarray, a_w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            prem = place(after.astype(np.float32) * a_w[..., None], m)
            alpha = np.clip(place(a_w, m), 0, 1)
            colour = np.where(alpha[..., None] > 1e-3, prem / np.maximum(alpha[..., None], 1e-3), base)
            return np.clip(colour, 0, 255), alpha

        # A: the raster patch, each feather; the default feather with the reader's gain fit
        for f in FEATHERS:
            colour, alpha = patch(w.after, feather_alpha(w.mask, f))
            comps[f"raster_f{f}"] = (over(base, colour, alpha), alpha)
            if f == FEATHER:
                comps["raster_gain"] = (over(base, gain_fit(colour, base_l, mask_m, s, w.ring_q), alpha), alpha)
        # A: the patch of the grown hole, with and without the gain fit, scored on its own mask against the reader's
        # own erase of that mask
        if w.grown_after is not None:
            # (opaque on the tight mask: where the growth stopped at the drawing, the edge is a hard one)
            a_w = np.where(w.mask, 1.0, np.clip((inside_dist(w.grown_mask) - 0.5) / GROW_RAMP, 0.0, 1.0))
            a_w = a_w.astype(np.float32)
            colour, alpha = patch(w.grown_after, a_w)
            comps["raster_g3"] = (over(base, colour, alpha), alpha)
            comps["raster_g3_gain"] = (over(base, gain_fit(colour, base_l, mask_m, s, w.grown_q), alpha), alpha)
            g_m = np.clip(place(w.grown_mask.astype(np.float32), m), 0, 1) > TOUCHED
            g_hole = np.zeros(master.shape[:2], bool)
            g_hole[my0:my1, mx0:mx1] = g_m
            g_ideal = luma(ideal_fill(master, g_hole, meta["engine"], eraser)[0][my0:my1, mx0:mx1].astype(np.float32))
            scored["raster_g3"] = scored["raster_g3_gain"] = (g_m, g_ideal)
        # B: the tone by its parameters, as stored and as the reader fits it again
        t_stored = t_refit = None
        if w.tone is not None:
            t_stored = w.tone.scaled(s, s)
            ring = grow(mask_m, max(3, int(round(TONE_BAND * s)))) & ~grow(mask_m, 1)
            t_refit = tone_refit(base_l, ring, origin, t_stored)
            for key, t in (("tone_stored", t_stored), ("tone_refit", t_refit)):
                drawn = render_tone(mask_m.shape, origin, t)
                comps[key] = (over(base, np.repeat(drawn[..., None], 3, axis=2), mcov), mcov)
        # the vector layer: its ground and the lines of the drawing as paths
        ground = ground_model(w, base_l, mask_m, origin, s, t_refit)
        if w.line_shape is not None:
            lc = render_paths([flatten(sp, s) for sp in w.line_shape.curves], mask_m.shape, s)
            ground = ground * (1 - lc) + w.line_ink * lc
        comps["vector"] = (over(base, np.repeat(ground[..., None], 3, axis=2), mcov), mcov)
        # the same layer clipped to the grown hole (its edge as an SVG renderer draws a path: anti-aliased, no
        # ramp), scored like `raster_g3` on the grown mask against the reader's erase of it
        if w.grown_after is not None:
            g_cov = np.clip(place(w.grown_mask.astype(np.float32), m), 0, 1)
            g_ground = ground_model(w, base_l, g_m, origin, s, t_refit)
            if w.grown_lines is not None:
                g_lc = render_paths([flatten(sp, s) for sp in w.grown_lines.curves], mask_m.shape, s)
                g_ground = g_ground * (1 - g_lc) + w.grown_ink * g_lc
            comps["vector_g3"] = (over(base, np.repeat(g_ground[..., None], 3, axis=2), g_cov), g_cov)
            scored["vector_g3"] = (g_m, g_ideal)
        # what the erase took away that the placed layer lets show again (where the master's content truly lies)
        letters_true = np.clip(place_true(w.removed, m), 0, 1)
        own_t = None
        if w.tone is not None and meta["cls"] in ("tone", "gradient"):
            found = tone_fit(base_l, grow(mask_m, max(3, int(round(TONE_BAND * s)))) & ~grow(mask_m, 1),
                             base_l.shape[1], base_l.shape[0])
            if found is not None and found.conf >= TONE_CONF:
                own_t = found
                own_t.c = own_t.c + np.array(origin)
        ring_px = max(3, int(round(12 * s)))
        for rep, (comp, alpha) in list(comps.items()) + [("ideal", (ideal, mask_m.astype(np.float32)))]:
            cl = luma(comp)
            row: dict[str, Any] = {"rid": meta["rid"], "cls": meta["cls"], "series": meta["series"], "master": name,
                                   "rep": rep, "ideal_engine": used}
            row.update(seam_scores(cl, *scored[rep][::-1]) if rep in scored else seam_scores(cl, ideal_l, mask_m))
            if letters_true.sum() > 1:
                row["left"] = float((letters_true * (1 - np.clip(alpha, 0, 1))).sum() / letters_true.sum())
            if own_t is not None:
                row.update(tone_phase(cl, mask_m, own_t, origin, ring_px,
                                      freq=rep in ("ideal", "raster_f1", "tone_stored", "tone_refit")))
                row.update(edge_dots(cl, mask_m, own_t))
                row["master_pitch"] = own_t.pitch
                if t_stored is not None:  # (the stored lattice against the one the master's own ring shows)
                    row["pitch_err"] = abs(own_t.pitch - t_stored.pitch) / max(t_stored.pitch, 1e-6)
            elif w.tone is not None and meta["cls"] in ("tone", "gradient"):
                row["lattice_lost"] = 1.0  # (the master's ring shows no sure lattice: too fine, blurred, moire)
            rows.append(row)
        if name in keep:
            tiles[name] = {k: v[0] for k, v in comps.items()} | {"ideal": ideal, "original": base}
    return rows, tiles


def vector_rows(w: Writer) -> list[dict[str, Any]]:
    """C for region *w*: its lines and its lettering at each tolerance and scale (`vector_scores`), with points,
    SVG bytes, the share of its area dropped and the outline's length kept."""
    rows = []
    H = w.meta["page_size"][1]
    g = luma(w.after)
    for what, cov, grey in (("lines", w.lines, g), ("lettering", w.letters, luma(w.before))):
        if (cov >= 0.5).sum() < 15:
            continue
        b = cov >= 0.5
        ink = float(np.median(grey[cov >= 0.9])) if (cov >= 0.9).any() else float(grey[b].mean())
        if what == "lettering":  # (redrawn over the writer's erase, which is the page without it)
            under = g
        else:  # (the lines over a flat ground of the erase's colour round them)
            ring = grow(b, 3) & ~grow(b, 1)
            under = np.full(g.shape, float(np.median(grey[ring])) if ring.any() else 255.0, np.float32)
        for tol in TOLS:
            shape = vectorise(cov, tol * H)
            for r in vector_scores(cov, shape, (0.5, 0.75, 1.0, 1.5, 2.0), H, grey, ink, under):
                d_curve = svg_path(shape.curves, H / 10000.0, True)
                d_poly = svg_path(shape.polys, H / 10000.0, False)
                d = d_curve if r["curves"] else d_poly
                r.update({"rid": w.meta["rid"], "cls": w.meta["cls"], "what": what, "tol": tol,
                          "points": (sum(3 * len(sp) for sp in shape.curves) if r["curves"]
                                     else sum(len(p) for p in shape.polys)),
                          "bytes": len(d) + 24, "bytes_z": deflated(d) + 20, "dropped": shape.dropped,
                          "large": w.meta.get("letter_short", 0) >= 40, "px": int(b.sum())})
                if r["curves"]:
                    length = sum(float(np.linalg.norm(np.diff(flatten(sp, 1.0), axis=0), axis=1).sum())
                                 for sp in shape.curves)
                    r["perimeter"] = length / max(shape.perimeter, 1e-6)
                rows.append(r)
    return rows


def size_row(w: Writer) -> dict[str, Any]:
    """D for region *w*: the bytes of its erase layer as a raster (one PNG, feather `FEATHER`), as parameters and
    paths (`ground_model`'s kind, the lines' paths), of its mask as runs and as a polygon, of its lettering's paths."""
    H = w.meta["page_size"][1]
    unit = H / 10000.0
    raw, z = raster_svg(w.after, feather_alpha(w.mask, FEATHER), tuple(w.meta["box"]))
    # (the grown patch's PNG, its band past the mask taken from the page as it was: the engine's fill there is not
    # made for every region, only for the regions measured; its grain is the page's, so its bytes are near)
    grown = grow(w.mask, GROW)
    g_raw, g_z = raster_svg(w.after, np.clip((inside_dist(grown) - 0.5) / GROW_RAMP, 0, 1), tuple(w.meta["box"]))
    cls = w.meta["cls"]
    x0, y0, x1, y1 = w.meta["box"]
    bw, bh = round((x1 - x0) / unit), round((y1 - y0) / unit)
    head = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {bw} {bh}">'

    def grey(v: float) -> str:
        return "#" + f"{int(np.clip(round(v), 0, 255)):02x}" * 3

    if cls == "tone" and w.tone is not None:  # (the lattice as the pattern's transform of a unit tile, in units)
        t = w.tone
        (a, b), (c, d) = t.v / unit
        e, f = (t.c - np.array([x0, y0])) / unit
        dot, ground_c = (t.paper, t.ink) if t.light else (t.ink, t.paper)
        r = t.r / unit / max(1e-6, float(np.linalg.norm(t.v[0]) / unit))
        circles = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r:.3f}"/>' for cx in (0, 1) for cy in (0, 1))
        ground = (head + f'<defs><pattern id="t" patternUnits="userSpaceOnUse" width="1" height="1" '
                  f'patternTransform="matrix({a:.2f} {b:.2f} {c:.2f} {d:.2f} {e:.1f} {f:.1f})">'
                  f'<rect width="1" height="1" fill="{grey(ground_c)}"/><g fill="{grey(dot)}">{circles}</g></pattern>'
                  f'</defs><rect width="{bw}" height="{bh}" fill="url(#t)"/>')
    elif cls in ("gradient", "busy"):  # (the plane as a linear gradient between its values at two corners)
        pa, pb, pc = w.plane
        v0 = pa + pb * x0 + pc * y0
        v1 = pa + pb * x1 + pc * y1
        ground = (head + f'<defs><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{bw}" '
                  f'y2="{bh}"><stop offset="0" stop-color="{grey(v0)}"/><stop offset="1" stop-color="{grey(v1)}"/>'
                  f'</linearGradient></defs><rect width="{bw}" height="{bh}" fill="url(#g)"/>')
    else:
        ground = head + f'<rect width="{bw}" height="{bh}" fill="{grey(w.meta["feats"].get("p50", 255))}"/>'
    paths = ""
    if w.line_shape is not None:
        paths = f'<path fill="#141414" fill-rule="evenodd" d="{svg_path(w.line_shape.curves, unit, True)}"/>'
    vec = ground + paths + "</svg>"
    mask_poly = vectorise(w.mask.astype(np.float32), TOL * H)
    md = svg_path(mask_poly.polys, unit, False)
    runs, runs_z = runs_bytes(w.mask, H)
    letters = svg_path(w.letter_shape.curves, unit, True) if w.letter_shape is not None else ""
    return {"rid": w.meta["rid"], "cls": cls, "series": w.meta["series"], "page": w.meta["page"],
            "raster": raw, "raster_z": z, "raster_g3": g_raw, "raster_g3_z": g_z,
            "vector": len(vec), "vector_z": deflated(vec), "has_lines": bool(paths),
            "mask_runs": runs, "mask_runs_z": runs_z, "mask_shapes": len(md), "mask_shapes_z": deflated(md),
            "lettering": len(letters) + 60 if letters else 0, "lettering_z": deflated(letters) + 40 if letters else 0}


# ------------------------------------------------------------------ choosing the regions, the steps
def chosen(index: list[dict[str, Any]], per_class: int) -> list[dict[str, Any]]:
    """*per_class* regions of each class (a mask of 150 to 60,000 px), taken round the series in turn, a page not
    taken yet first, in an order fixed by a seed; the tones spread over their pitch instead (as many bins of pitch as
    regions, from each the region of the series taken least so far)."""
    rng = np.random.default_rng(20261211)
    out = []
    for cls in CLASSES:
        pool = [r for r in index if r["cls"] == cls and 150 <= r["mask_px"] <= 60000]
        picked: list[dict[str, Any]] = []
        if cls == "tone" and pool:
            pool.sort(key=lambda r: r["feats"].get("pitch", 0))
            taken: collections.Counter[str] = collections.Counter()
            for part in np.array_split(np.arange(len(pool)), min(per_class, len(pool))):
                if not part.size:
                    continue
                r = min((pool[i] for i in part), key=lambda r: (taken[r["series"]], r["rid"]))
                taken[r["series"]] += 1
                picked.append(r)
            out += picked
            continue
        by_series: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        for i in rng.permutation(len(pool)):
            by_series[pool[i]["series"]].append(pool[i])
        pages: set[tuple[str, int]] = set()
        while len(picked) < per_class and any(by_series.values()):
            for series in sorted(by_series):
                lst = by_series[series]
                if not lst or len(picked) >= per_class:
                    continue
                j = next((k for k, r in enumerate(lst) if (r["series"], r["pidx"]) not in pages), 0)
                r = lst.pop(j)
                picked.append(r)
                pages.add((r["series"], r["pidx"]))
        out += picked
    return out


def make_eraser() -> Any:
    from taslation.config import Settings
    from taslation.pipeline import Pipeline
    from taslation.render import artwork

    return artwork.ArtEraser(Settings().models_dir, "lama", Pipeline._paper_erase)


def measure(work: Path, root: Path, per_class: int, names: tuple[str, ...]) -> None:
    """A-D: the chosen regions (`chosen`) on every master; C and D on every region erased."""
    index = json.loads((work / "regions.json").read_text(encoding="utf-8"))
    pages = openmantra.load(root)
    eraser = make_eraser()
    picked = chosen(index, per_class)
    print(f"measure: {len(picked)} regions on {len(names)} masters; C and D on all {len(index)}", flush=True)
    rows: list[dict[str, Any]] = []
    vrows: list[dict[str, Any]] = []
    srows: list[dict[str, Any]] = []
    info: list[dict[str, Any]] = []
    picked_ids = {r["rid"] for r in picked}
    t0 = time.monotonic()
    by_page: dict[tuple[int, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for r in index:  # (a planted region on a page of its own: the page with its lettering planted)
        by_page[(r["page"], r["rid"] if r.get("planted") else "")].append(r)
    for _key, metas in sorted(by_page.items()):
        need = [r for r in metas if r["rid"] in picked_ids]
        masters = {}
        if need:
            page = page_of(metas[0], pages, work)
            masters = {n: make_master(page, BY_NAME[n]) for n in names}
        for meta in metas:
            w = writer_of(meta, work)
            srows.append(size_row(w))
            t = w.tone_found
            info.append({"rid": meta["rid"], "cls": meta["cls"], "picked": meta["rid"] in picked_ids,
                         "tone": None if t is None else {"pitch": t.pitch, "conf": t.conf, "r2": t.r2,
                                                         "shade": t.shade, "coverage": t.coverage, "light": t.light,
                                                         "angle": float(np.degrees(np.arctan2(t.v[0][1], t.v[0][0]))),
                                                         "sure": w.tone is not None},
                         "engine": meta["engine"], "series": meta["series"], "kind": meta["kind"],
                         "lines_px": int((w.lines >= 0.5).sum()), "letters_px": int((w.letters >= 0.5).sum())})
            if meta["rid"] not in picked_ids:
                continue
            vrows += vector_rows(w)
            info[-1].update(grown_erase(w, page, eraser))
            got, _ = measure_region(w, masters, eraser)
            rows += got
            print(f"  {meta['rid']} {meta['cls']:10} {meta['engine']:6} {time.monotonic() - t0:.0f} s", flush=True)
    (work / "measure.json").write_text(json.dumps({"rows": rows, "vector": vrows, "sizes": srows, "info": info,
                                                   "picked": sorted(picked_ids)}, default=float), encoding="utf-8")
    print(f"measure: {len(rows)} rows, {len(vrows)} vector rows, {len(srows)} size rows, "
          f"{time.monotonic() - t0:.0f} s")


# ------------------------------------------------------------------ contact sheets
def _label(img: np.ndarray, text: str, x: int, y: int, size: float = 0.5) -> None:
    cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, size, (0, 0, 0), 1, cv2.LINE_AA)


def sheet_centre(w: Writer) -> tuple[int, int]:
    """Where a sheet's tiles look (writer crop px): a point on the mask's edge with the busiest ground round it whose
    square of `SHEET_SIDE` holds a quarter or more of mask and of ground."""
    edge = w.mask & (inside_dist(w.mask) <= 1)
    g = luma(w.before)
    out = (~w.mask).astype(np.float32)
    texture = (g - cv2.blur(g, (5, 5))) ** 2 * out
    busy = cv2.blur(texture, (15, 15)) / np.maximum(cv2.blur(out, (15, 15)), 1e-3)
    frac = cv2.blur(w.mask.astype(np.float32), (SHEET_SIDE, SHEET_SIDE))
    ok = edge & (frac >= 0.25) & (frac <= 0.75)
    if not ok.any():
        ok = edge
    ys, xs = np.nonzero(ok)
    j = int(np.argmax(busy[ys, xs]))
    return int(xs[j]), int(ys[j])


def sheet(w: Writer, tiles: dict[str, dict[str, np.ndarray]], path: Path, title: str) -> None:
    """One region's sheet: rows x0.5, x1.0, x2.0; columns ideal, raster patch (the tight mask, 1 px feather), raster
    patch of the grown hole with the gain fit, tone by its parameters (stored phase), (re-fitted phase), the vector
    layer clipped to the grown hole; each tile the same square of the page, magnified nearest-neighbour to `TILE` px
    or more."""
    cols = (("ideal", "ideal (reader's own erase)"), ("raster_f1", "raster patch, tight, feather 1"),
            ("raster_g3_gain", "raster, grown 3 + gain fit"), ("tone_stored", "tone params, stored phase"),
            ("tone_refit", "tone params, refitted"), ("vector_g3", "vector, grown 3 (ground + lines)"))
    cx, cy = sheet_centre(w)
    tile = TILE + 8
    gap, left, top = 6, 70, 58
    width = left + len(cols) * (tile + gap)
    height = top + len(SHEET_MASTERS) * (tile + 26)
    canvas = np.full((height, width, 3), 255, np.uint8)
    _label(canvas, title, 8, 20, 0.55)
    for j, (_, label) in enumerate(cols):
        _label(canvas, label, left + j * (tile + gap), top - 10, 0.42)
    for i, name in enumerate(SHEET_MASTERS):
        s = BY_NAME[name].scale
        side = int(round(SHEET_SIDE * s))
        k = max(1, math.ceil(TILE / side))
        y = top + i * (tile + 26)
        _label(canvas, name, 8, y + tile // 2, 0.55)
        got = tiles.get(name, {})
        for j, (key, _) in enumerate(cols):
            x = left + j * (tile + gap)
            img = got.get(key)
            if img is None:
                cv2.rectangle(canvas, (x, y), (x + TILE, y + TILE), (200, 200, 200), 1)
                _label(canvas, "n/a (no lattice)" if key.startswith("tone") else "n/a", x + 10, y + TILE // 2, 0.5)
                continue
            h, wd = img.shape[:2]
            sx0 = int(np.clip(round(cx * s) - side // 2, 0, max(0, wd - side)))
            sy0 = int(np.clip(round(cy * s) - side // 2, 0, max(0, h - side)))
            part = np.clip(np.round(img[sy0:sy0 + side, sx0:sx0 + side]), 0, 255).astype(np.uint8)
            big = cv2.resize(part, (part.shape[1] * k, part.shape[0] * k), interpolation=cv2.INTER_NEAREST)
            big = big[:tile, :tile]
            canvas[y:y + big.shape[0], x:x + big.shape[1]] = big
        _label(canvas, f"{side} px of the master each side, x{k}", left, y + tile + 16, 0.4)
    Image.fromarray(canvas).save(path, optimize=True)


def sheets(work: Path, root: Path, out_dir: Path) -> None:
    """Two regions per class into *out_dir*: the one whose raster patch at x0.5 has the median seam step of its class
    (typical) and the one with the largest (hard), drawn on the three sheet masters (`sheet`)."""
    data = json.loads((work / "measure.json").read_text(encoding="utf-8"))
    index = {r["rid"]: r for r in json.loads((work / "regions.json").read_text(encoding="utf-8"))}
    pages = openmantra.load(root)
    eraser = make_eraser()
    out_dir.mkdir(parents=True, exist_ok=True)
    reps: list[tuple[str, str]] = []
    for cls in CLASSES:
        cand = [(r["step"], r["rid"]) for r in data["rows"] if r["cls"] == cls and r["master"] == "x0.5"
                and r["rep"] == "raster_f1" and np.isfinite(r.get("step", np.nan))]
        if not cand:
            continue
        cand.sort()
        typical = cand[len(cand) // 2][1]
        hard = cand[-1][1] if cand[-1][1] != typical else cand[0][1]
        reps += [(typical, "typical"), (hard, "hard")]
    for rid, why in reps:
        meta = index[rid]
        w = writer_of(meta, work)
        page = page_of(meta, pages, work)
        masters = {n: make_master(page, BY_NAME[n]) for n in SHEET_MASTERS}
        grown_erase(w, page, eraser)
        _, tiles = measure_region(w, masters, eraser, keep=SHEET_MASTERS)
        tone = "" if w.tone is None else f", pitch {w.tone.pitch:.1f} px"
        title = f"{rid} - {CLASS_TEXT[meta['cls']]} ({why}), erase: {meta['engine']}{tone}"
        sheet(w, tiles, out_dir / f"{meta['cls']}-{why}-{rid}.png", title)
        print(f"  sheet {meta['cls']} {why} {rid}", flush=True)


# ------------------------------------------------------------------ tables
SEAMLESS = 1.5  # a seam step at or under this counts as no seam in the report's shares
LEFT_MAX = 1.0  # % of the erased lettering a candidate may let show on the masters with the box off, to be chosen


def _fmt(v: float, digits: int = 2) -> str:
    return "-" if v is None or not np.isfinite(v) else f"{v:.{digits}f}"


REPORT_METHOD = """\
## How it was measured

1. **Regions.** The program's own reading (`Pipeline.process`, the layout model on, on the processor) of every sample
   page, pages in colour left out. Kept: every region set on the page's ground (`text`, `text-dark`, `text-on-page`,
   `text-on-dark`), read or not (sound effects are mostly read as low confidence or noise and the program would leave
   them; a writer of a translation may erase them), and every bubble the erase sends to the art (`artwork.on_art`).
   The reading finds almost no lettering on a dot tone, a gradient or flat black in this sample, so those classes are
   filled with **planted** regions (`plant`): squares of 112 px of that ground alone found on the pages, each given
   the lettering of a region read on white paper (its mask and the page's pixels in it: glyphs with their white round
   them, as lettering set on a tone is outlined), erased by the program's engines (the tone fill, else LaMa, on a
   tone; LaMa on a gradient; the paper fill of the ground's colour on flat black) and classed like the others.
2. **The writer's erase.** The program's erase (`Pipeline._erase`, LaMa on the processor), one region at a time on the
   page as it was. The **erase mask** is what the erase changed (over 4 levels in a channel) and LaMa's own hole where
   LaMa filled (white painted on white changes nothing), closed by a pixel, the holes it encloses up to 400 px (a
   glyph's counter) taken in. What filled it is recorded: LaMa, the tone fill (a copy of the tone round the hole), the
   plain-ground fill, or the paper fill.
3. **The class**, from the ground 2-14 px round the mask: a dot lattice found round it (normalised autocorrelation of
   0.5 or more at its points, the fitted dots explaining 25 % or more of the ground's variance) is a screentone, or a
   graded tone (counted with the gradients) when its shade changes by more than 30 levels across the ring; thin strokes
   of the drawing that run up to the mask from 10 px or more out, on an otherwise flat ground, are line art (the
   pieces of lettering an erase leaves beside its mask are not); a ring within 14 levels (10th to
   90th percentile) is flat white (median 170 or more), flat black (85 or less) or a flat grey (a gradient); a ring
   within 9 levels of a plane is a gradient; the rest is a busy drawing.
4. **Masters**, made from the writer's page (cut to a multiple of 4 px): x0.5, x0.75 (area), x1.5, x2.0 (Lanczos);
   JPEG 60 and 90; gamma 0.95 and 1.05; the content moved by 0.5 px; the page box off by 0.3 % of the page's width and
   height (2.5 and 3.5 px at 1.0: the content moved, the reader places by its own box); mixB = x0.75, JPEG 60, gamma
   1.05, box off 0.3 %; mixC = x1.5, JPEG 90, gamma 0.95, moved 0.5 px. The writer always works on the 1.0 page.
5. **The ideal** on each master: the same erase engine run by the reader on its own master with the same mask placed
   by page fractions (LaMa in the program's window, the tone fill, the plain-ground fill, or the paper fill with the
   colour of the ring 2-6 px round the hole: the file's `fill` with `auto`). What `erase.method: "inpaint"` gives.
6. **Representations**, placed by page fractions (premultiplied; area down, Lanczos up, as the masters):
   `raster_f0/1/2/4`: the writer's erase inside the mask as a picture, its alpha ramping to 0 over f writer px inwards
   from the mask's edge (the layer stays inside the mask). `raster_gain`: `raster_f1` with a gain and offset the reader
   fits: the writer stores three numbers, the 10th, 50th and 90th percentile of its page's grey in the ring 2-6 px
   round the mask (statistics, no pixel of the page); the reader takes the same of its master's ring and maps the patch
   through the line joining them (least squares, the gain held to 0.85-1.18, an offset alone on a ring spreading less
   than 12 levels). `raster_g3`: the writer erases again with the hole grown by 3 px into the ground (the same
   engine; the growth stops 1 px short of a stroke that reaches past the band, the drawing) and the patch's alpha
   ramps over the outer 2 px of the grown mask (opaque on the tight mask), so the soft edge lies on ground the engine
   made, not on the lettering's halo at the tight mask's edge; scored on the grown mask against the reader's own erase
   of it.
   `raster_g3_gain`: that with the gain fit. `tone_stored` (only where the writer's fit is sure: autocorrelation 0.5
   and 25 % of the variance explained): the dot lattice fitted round the mask on the writer's page (two
   lattice vectors, a dot's centre, the radius, dark or white dots, ink and paper levels) in page fractions, drawn at
   the master's resolution as an SVG pattern of circles (4 x 4 samples a pixel), clipped by the mask's anti-aliased
   edge. `tone_refit`: the same with the centre (phase) and the two levels fitted again by the reader to its own ring
   (the phase at the lattice's two fundamentals, then a 5 x 5 grid of +-0.2 periods, levels by least squares); lattice
   and radius as stored. `vector`: a vector erase layer as the writer would choose it per class - the reader's own ring
   colour (`fill auto`) for flat grounds and line art, the refitted pattern for screentones, the writer's plane (a
   2-stop linear gradient) for gradients and busy drawings - with the dark lines of the writer's erase inside the mask
   on top as fitted Bezier outlines in their median grey. `vector_g3`: the same layer clipped to the grown hole of
   `raster_g3` instead of the tight mask, its lines taken from the writer's erase of that hole, its edge
   anti-aliased as an SVG renderer draws a path (no ramp), scored like `raster_g3`.
7. **Vectorising (C)**: (i) the lines of the drawing in the writer's erase inside the mask (60 levels or more darker
   than its median there, lighter on dark grounds, in pieces 6 px long or more); (ii) the original lettering inside the
   mask less its outer 3 px, as a stand-in for drawn lettering. Closed outlines: contours with holes on the coverage
   scaled up 4 times, moved half a pixel onto the 50 % crossing, smoothed (0.375 px), sampled every 0.5 px, corners (a
   turn of 50 degrees or more over 1.5 px) snapped to where their sides meet, cubic Beziers fitted between corners
   within the tolerance (Schneider's method), and a polygon (Douglas-Peucker) of the same tolerance. Tolerances 0.0004,
   0.0008, 0.0016 of the page's height (0.47, 0.93, 1.87 px at 1168 px). Drawn again at each scale by a supersampled
   even-odd fill (8 x 8 samples a pixel) and compared with the bitmap's coverage scaled as the masters are.
8. **Sizes (D)** on every erased region: the raster layer as one PNG (grey and alpha where grey), base64 in an SVG; the
   vector layer as SVG text (a rect fill, a linearGradient or a pattern, and the line paths, in units of 1/10000 of the
   page's height, relative steps); the mask as the file's `runs` (2000 rows) and as a polygon; the lettering's paths.
   Raw and deflated (the file is a ZIP).
"""

REPORT_LIMITS = """\
## Limits of this measurement

- The masters are simulated from the writer's own page: the same drawing, the same scan, the same detail. A real other
  master (another scan, another publisher's file, a cleaned or re-screened edition) differs in what is drawn at the
  pixel level, and its tone may be re-screened at another pitch; none of that is measured here.
- The sample pages are 1170 px high. The masters at 1.5 and 2.0 are scaled up from them and hold no more detail; on a
  real high-resolution master a patch made at 1170 px is softer than the page round it, which these numbers do not
  show (x2.0 shows only the resampling).
- The misregistration is a plain offset of the page box by 0.3 % (no rotation, no scale error, no crop that differs on
  one side); the 0.5 px shift is the same offset made small.
- The ideal is the same engine on the reader's master, so it is made-up content as well: MAE against it is a
  difference between two made-up fills, not an error; the step against the page's texture is the measure of a seam.
- Each class is decided from the ring round the mask by thresholds set by hand; a region on mixed ground goes to one
  class only. Classes with few regions in the sample (see the sample table) give medians of few numbers.
- The regions are the program's own reading of the pages; regions it does not find (and lettering it leaves) are not
  in the sample. Colour pages are left out. The screentone, gradient and flat-black regions are mostly planted: real
  grounds and real lettering masks, but put together by the tool, in squares of one ground alone, so they are cleaner
  cases than lettering set over a toned drawing (where the tone meets lines, other tones and the panel's edge).
- The lettering vectorised is the printed lettering of the pages (a stand-in for drawn lettering), binarised; lettering
  someone draws for a translation may be cleaner or rougher.
- The tone fit models round dots on a lattice; line tones, sand tones, gradated dots and hand hatching are fitted as
  well as they go, and counted as found or not.
- Sizes: PNG with Pillow's optimiser and zlib level 9 stand for the file's ZIP; the grown patch's bytes in the size
  table use the page's pixels in its band (the engine's fill there was made only for the regions measured);
  `vector_g3` is given `vector`'s bytes (its clip path is counted with the masks, its lines are those of a hole 3 px
  larger).
- One processor run, LaMa on the processor; the GPU's LaMa may differ in the last digits.
"""

GLOSSARY = (  # (number, its plain meaning): the report's table of what each number means
    ("`step`",
     "Mean absolute difference of neighbouring pixels across the mask's edge over the same in the page's "
     "ground 4-10 px outside (taken as 1 level at least). 1 = the edge is no busier than the page's own "
     "texture there; 2 = twice the "
     "change of anything near it: a seam, clearly seen on flat or smooth ground, less on a busy one. Read it "
     "against `step ideal`, the reader's own erase."),
    ("`energy`",
     "Gradient magnitude within 3 px of the edge (both sides) over that of the ground near it; like `step`, "
     "smoother."),
    ("`ring_mae`",
     "Mean absolute difference (grey levels, 0-255) from the ideal in the band 1-6 px inside the edge. Made-up"
     " content differs from other made-up content, so for LaMa it is a difference, not an error: x1.0 shows "
     "its floor (the same engine in another window)."),
    ("`ring_bias`",
     "The signed mean of that: + = lighter than the reader's own erase along the edge (a light rim), - = "
     "darker."),
    ("`mae`",
     "Mean absolute difference from the ideal over the whole mask."),
    ("`left %`",
     "Share of what the erase took away (its change, counted in full from 100 levels) that the placed layer "
     "lets show again where the master's content truly lies: misregistration, a feathered edge."),
    ("`phase`",
     "Where the master's own fit finds a dot lattice: phase difference between the lattice inside the mask and"
     " in the ring outside, in periods (0 = the dots go on exactly; 0.5 = they sit between the surroundings' "
     "dots)."),
    ("`amp`",
     "The lattice's amplitude inside over outside (1 = same contrast; under 1 = weaker dots, a grey smear; "
     "over 1 = harder dots)."),
    ("`freq`",
     "How far the strongest frequency inside lies from the outside's, as a share (0 = same pitch and angle; "
     "resolved only to about one period over the mask's width)."),
    ("`dots-base`",
     "Dots touching the mask's edge that are cut (under half the median dot) or merged (over 1.8 times), per "
     "100 px of edge, less the same along a line 8 px outside on untouched tone. Only where the master's "
     "median dot is 3 px or more in area."),
    ("IoU",
     "Intersection over union of the redrawn vector and the bitmap scaled the same way (each at coverage 0.5)."),
    ("bd mean / p95",
     "Mean and 95th percentile distance between the two edges, px of that master; `bd frac` = the mean over "
     "the master's page height."),
    ("cov MAE",
     "Mean absolute difference of coverage (0-1) near the shape between vector and scaled bitmap (anti-aliased"
     " edges)."),
    ("grey lost",
     "Mean absolute grey difference (0-255) near the shape between the page's real lines or lettering and a "
     "two-level drawing of the vector: what a flat-filled outline cannot carry (grey ink, texture, dry brush)."),
    ("edge kept",
     "Length of the fitted outline over that of the traced contour (1 = every wiggle kept; under 1 = rough "
     "edges smoothed)."),
    ("dropped %",
     "Share of the shape's area in pieces under 1 px the vectoriser dropped (dust, grain)."),
)


def tables(work: Path, report: Path) -> None:
    """The report at *report*: how it was measured, what each number means, and the numbers `measure` wrote as
    medians and worst cases (90th percentile, or the 10th where less is worse), per class and per master."""
    data = json.loads((work / "measure.json").read_text(encoding="utf-8"))
    index = json.loads((work / "regions.json").read_text(encoding="utf-8"))
    det = None
    if (work / "detect.pkl").exists():
        with open(work / "detect.pkl", "rb") as f:
            det = pickle.load(f)
    rows, vrows, srows, info = data["rows"], data["vector"], data["sizes"], data["info"]
    out: list[str] = ["# Erase layer and added-lettering layer on other masters (tools/layer_bench.py)", "",
                      "Simulated masters are made from the writer's own page: they share its drawing, its scan and its "
                      "detail, which a real other master does not (see the limits at the end).", "",
                      REPORT_METHOD, "## What the numbers mean", "", "| number | plain meaning |", "|---|---|"]
    out += [f"| {name} | {text} |" for name, text in GLOSSARY]
    out.append("")

    def line(cells: list[Any]) -> None:
        out.append("| " + " | ".join(str(c) for c in cells) + " |")

    def head(cells: list[str]) -> None:
        line(cells)
        line(["---"] * len(cells))

    # the sample
    out += ["## The sample", ""]
    if det is not None:
        out.append(f"Pages read: {det['pages']} ({det['colour_pages']} in colour, left out); regions on the page's "
                   f"ground or a bubble on the art: {len(det['regions'])}; erased with a mask of {LEAST_MASK} px or "
                   f"more: {len(index)}.")
        out.append("")
    series = sorted({r["series"] for r in index})
    head(["class"] + [s[:12] for s in series] + ["all", "of them planted", "chosen (planted)", "erase engines (all)"])
    picked = set(data["picked"])
    for cls in CLASSES:
        rs = [r for r in index if r["cls"] == cls]
        eng = collections.Counter(r["engine"] for r in rs)
        ch_ = [r for r in rs if r["rid"] in picked]
        line([CLASS_TEXT[cls]] + [sum(1 for r in rs if r["series"] == s) for s in series]
             + [len(rs), sum(1 for r in rs if r.get("planted")),
                f"{len(ch_)} ({sum(1 for r in ch_ if r.get('planted'))})",
                ", ".join(f"{k} {v}" for k, v in eng.most_common())])
    out.append("")
    ch = [r for r in index if r["rid"] in picked]
    head(["chosen per series"] + [s[:12] for s in series])
    line(["regions"] + [sum(1 for r in ch if r["series"] == s) for s in series])
    out.append("")

    def stat(sel: list[dict[str, Any]], key: str, how: str = "med") -> float:
        vals = [r.get(key) for r in sel if r.get(key) is not None]
        if how == "med":
            return q(vals, 50)
        if how == "p90":
            return q(vals, 90)
        return q(vals, 100)

    reps = ["ideal", "raster_f0", "raster_f1", "raster_gain", "raster_g3", "raster_g3_gain", "tone_stored",
            "tone_refit", "vector", "vector_g3"]
    keys =[("mae", 1), ("ring_mae", 1), ("ring_bias", 1), ("step", 2), ("energy", 2)]

    # A per master: all regions, each representation
    out += ["## A. Per master, all chosen regions (median / 90th percentile)", ""]
    for rep in reps:
        out += [f"### {rep}", ""]
        head(["master", "n", "mae", "ring_mae", "ring_bias", "step (ideal)", "energy (ideal)", "left %"])
        for m in MASTERS:
            sel = [r for r in rows if r["master"] == m.name and r["rep"] == rep]
            if not sel:
                continue
            line([m.name, len(sel)] + [f"{_fmt(stat(sel, k), d)} / {_fmt(stat(sel, k, 'p90'), d)}"
                                       for k, d in keys[:3]]
                 + [f"{_fmt(stat(sel, 'step'))} / {_fmt(stat(sel, 'step', 'p90'))} ({_fmt(stat(sel, 'step_ideal'))})",
                    f"{_fmt(stat(sel, 'energy'))} / {_fmt(stat(sel, 'energy', 'p90'))} "
                    f"({_fmt(stat(sel, 'energy_ideal'))})",
                    _fmt(100 * stat(sel, 'left'), 1)])
        out.append("")

    # A per class: a representation a row, a master a column
    names = [m.name for m in MASTERS]
    out += ["## A and B per class (a representation a row, a master a column)", "",
            "Each cell: the median over the class's chosen regions, the 90th percentile (the worst tenth) in brackets. "
            "`raster_g3`, `raster_g3_gain` and `vector_g3` are scored on their own grown mask against the reader's "
            "erase of it.", ""]
    for cls in CLASSES:
        sel_c = [r for r in rows if r["cls"] == cls]
        if not sel_c:
            out += [f"### {CLASS_TEXT[cls]}", "", "No region of this class was measured.", ""]
            continue
        n_reg = len({r["rid"] for r in sel_c})
        for key, title, d in (("step", "seam step", 2), ("ring_mae", "ring MAE against the ideal", 1),
                              ("ring_bias", "ring bias (+ lighter)", 1), ("left", "lettering left visible, %", 1)):
            out += [f"### {CLASS_TEXT[cls]}: {title} ({n_reg} regions)", ""]
            head(["rep"] + names)
            for rep in reps:
                cells = [rep]
                for mname in names:
                    sel = [r for r in sel_c if r["master"] == mname and r["rep"] == rep]
                    vals = [r.get(key) for r in sel if r.get(key) is not None]
                    if key == "left":
                        vals = [100 * v for v in vals]
                    cells.append(f"{_fmt(q(vals, 50), d)} ({_fmt(q(vals, 90), d)})" if vals else "-")
                line(cells)
            out.append("")

    # feathers
    out += ["## A. Feather of the patch's alpha (median / 90th percentile of the seam step; ring MAE)", ""]
    feathered = [f"raster_f{f}" for f in FEATHERS] + ["raster_g3"]
    head(["master"] + [f"{rep}: step" for rep in feathered] + [f"{rep}: ring_mae" for rep in feathered])
    for m in MASTERS:
        cells = [m.name]
        for key in ("step", "ring_mae"):
            for rep in feathered:
                sel = [r for r in rows if r["master"] == m.name and r["rep"] == rep]
                cells.append(f"{_fmt(stat(sel, key), 2)} / {_fmt(stat(sel, key, 'p90'), 2)}")
        line(cells)
    out.append("")
    # how often each representation's seam is within reach of the reader's own erase
    out += [f"## A. Share of regions without a seam: step {SEAMLESS} or less (the edge no busier than 1.5 times the "
            "page's own texture next to it)", ""]
    head(["class", "rep"] + names)
    for cls in CLASSES:
        for rep in reps:
            cells = [CLASS_TEXT[cls], rep]
            any_ = False
            for mname in names:
                sel = [r for r in rows if r["cls"] == cls and r["master"] == mname and r["rep"] == rep
                       and np.isfinite(r.get("step", np.nan))]
                if not sel:
                    cells.append("-")
                    continue
                any_ = True
                ok = sum(1 for r in sel if r["step"] <= SEAMLESS)
                cells.append(f"{100 * ok / len(sel):.0f} %")
            if any_:
                line(cells)
    out.append("")

    # A: what growing the hole does to the drawing next to the lettering
    grown_info = [i for i in info if i.get("picked") and "grow_lost_plain" in i]
    if grown_info:
        out += ["## A. The grown hole and the drawing (the regions measured, at 1.0)", "",
                f"The plain growth takes every pixel within {GROW} px of the mask; the growth used by `raster_g3`, "
                "`raster_g3_gain` and `vector_g3` stops 1 px short of a stroke that reaches past the band (the "
                "drawing). Drawing in band: the share of the band that is drawing; erased by the plain growth: the "
                f"share of those pixels the engine's erase of the plain hole lightens by {GROW_LOST} levels or more; "
                "band left out: the share of the band the growth used does not take.", ""]
        head(["class", "regions", "with drawing in the band", "drawing in band med (p90)",
              "erased by the plain growth med (p90)", "regions losing 25 % or more", "band left out med (p90)"])
        for cls in CLASSES:
            sel = [i for i in grown_info if i["cls"] == cls]
            if not sel:
                continue
            drawn = [i for i in sel if i["grow_band_drawing"] > 0]
            lost = [100 * i["grow_lost_plain"] for i in drawn]
            share = [100 * i["grow_band_drawing"] for i in sel]
            kept = [100 * i["grow_band_kept"] for i in sel]
            line([CLASS_TEXT[cls], len(sel), len(drawn), f"{_fmt(q(share, 50), 1)} % ({_fmt(q(share, 90), 1)} %)",
                  f"{_fmt(q(lost, 50), 0)} % ({_fmt(q(lost, 90), 0)} %)" if lost else "-",
                  sum(1 for v in lost if v >= 25), f"{_fmt(q(kept, 50), 1)} % ({_fmt(q(kept, 90), 1)} %)"])
        out.append("")

    # B
    out += ["## B. Screentone as parameters", ""]
    for cls in CLASSES:
        tl = [i for i in info if i["cls"] == cls]
        found = [i for i in tl if i["tone"] is not None]
        good = [i for i in found if i["tone"]["conf"] >= TONE_CONF and i["tone"]["r2"] >= TONE_R2]
        out.append(f"- {CLASS_TEXT[cls]}: {len(tl)} regions, a lattice found round {len(found)}, sure "
                   f"(conf >= {TONE_CONF}, r2 >= {TONE_R2}) round {len(good)}")
    tones = [i["tone"] for i in info if i["cls"] == "tone" and i["tone"]]
    if tones:
        pitches, covers = [t["pitch"] for t in tones], [t["coverage"] for t in tones]
        out.append(f"- tone class: pitch px median {q(pitches, 50):.2f} (10th {q(pitches, 10):.2f}, 90th "
                   f"{q(pitches, 90):.2f}); coverage median {q(covers, 50):.2f}; white dots "
                   f"{sum(1 for t in tones if t['light'])}; angle (deg) "
                   + ", ".join(f"{a:.0f}" for a in sorted(t["angle"] % 90 for t in tones)[:40]))
    out.append("")
    if (work / "grounds.json").exists():
        gr = json.loads((work / "grounds.json").read_text(encoding="utf-8"))
        sq = gr["lattice_squares"]
        if sq:
            r2s = np.array([x[1] for x in sq])
            good = [x for x in sq if x[1] >= 0.5]
            out += ["", f"Squares of {PLANT_WIN} px with a lattice's sign (autocorrelation 0.5 or more) on "
                    f"{gr['pages']} pages scanned: {len(sq)}. The dot model explains half the variance or more in "
                    f"{100 * (r2s >= 0.5).mean():.0f} % (a clean dot tone), 0.3-0.5 in "
                    f"{100 * ((r2s >= 0.3) & (r2s < 0.5)).mean():.0f} %, less in {100 * (r2s < 0.3).mean():.0f} % "
                    "(a tone aliased by the page's resolution into a moire, a tone under lines or hatching, a line or "
                    "sand tone, a gradated tone)."
                    + (f" Pitch of the clean ones: median {q([x[2] for x in good], 50):.2f} px (10th "
                       f"{q([x[2] for x in good], 10):.2f}, 90th {q([x[2] for x in good], 90):.2f}); "
                       f"{sum(1 for x in good if x[2] < 2.0)} of them under 2 px (one-pixel dots)." if good else "")]
    out += ["", "Where the master's own ring shows the lattice again (a sure fit on the master): share of the tone "
            "regions measured, and how far its pitch lies from the stored one scaled.", ""]
    head(["master", "class", "regions", "lattice seen again", "pitch error med (p90)"])
    for mname in names:
        for cls in ("tone", "gradient"):
            sel = [r for r in rows if r["master"] == mname and r["rep"] == "ideal" and r["cls"] == cls
                   and ("master_pitch" in r or "lattice_lost" in r)]
            if not sel:
                continue
            seen = [r for r in sel if "master_pitch" in r]
            errs = [r["pitch_err"] for r in seen if "pitch_err" in r]
            line([mname, cls, len(sel), f"{100 * len(seen) / len(sel):.0f} %",
                  f"{_fmt(100 * q(errs, 50), 1)} % ({_fmt(100 * q(errs, 90), 1)} %)" if errs else "-"])
    out.append("")
    head(["master", "class", "rep", "n", "phase med (p90)", "amp med", "freq med", "dots-base med (p90)", "step med",
          "ring_mae med"])
    for mname in names:
        for cls in ("tone", "gradient"):
            for rep in ("ideal", "raster_f1", "raster_g3", "tone_stored", "tone_refit", "vector", "vector_g3"):
                sel = [r for r in rows if r["master"] == mname and r["rep"] == rep and r["cls"] == cls and "phase" in r]
                if not sel:
                    continue
                dots = [r["dots"] - r["dots_base"] for r in sel if "dots" in r]
                line([mname, cls, rep, len(sel), f"{_fmt(stat(sel, 'phase'))} ({_fmt(stat(sel, 'phase', 'p90'))})",
                      _fmt(stat(sel, "amp")), _fmt(stat(sel, "freq")),
                      f"{_fmt(q(dots, 50))} ({_fmt(q(dots, 90))}) n={len(dots)}" if dots else "-",
                      _fmt(stat(sel, "step")), _fmt(stat(sel, "ring_mae"), 1)])
    out.append("")

    # C
    out += ["## C. Vectorising (median; worst = 90th percentile or 10th for IoU)", ""]
    for what in ("lines", "lettering"):
        out += [f"### {what}", ""]
        head(["tol", "kind", "scale", "n", "IoU (p10)", "bd mean px (p90)", "bd p95 px", "bd mean frac", "cov MAE",
              "points", "bytes", "bytes deflated", "grey lost", "edge kept", "dropped %"])
        for tol in TOLS:
            for curves in (True, False):
                for s in (0.5, 1.0, 2.0):
                    sel = [r for r in vrows if r["what"] == what and r["tol"] == tol and r["curves"] == curves
                           and r["scale"] == s]
                    if not sel:
                        continue
                    line([tol, "bezier" if curves else "polygon", s, len(sel),
                          f"{_fmt(stat(sel, 'iou'), 3)} ({_fmt(q([r['iou'] for r in sel], 10), 3)})",
                          f"{_fmt(stat(sel, 'bd_mean'))} ({_fmt(stat(sel, 'bd_mean', 'p90'))})",
                          _fmt(stat(sel, "bd_p95")), f"{stat(sel, 'bd_frac'):.5f}", _fmt(stat(sel, "cov_mae"), 3),
                          _fmt(stat(sel, "points"), 0), _fmt(stat(sel, "bytes"), 0), _fmt(stat(sel, "bytes_z"), 0),
                          _fmt(stat(sel, "grey_lost"), 1) if s == 1.0 else "",
                          _fmt(stat(sel, "perimeter"), 3) if curves else "",
                          _fmt(100 * stat(sel, "dropped"), 2)])
        out.append("")
    sel = [r for r in vrows if r["what"] == "lettering" and r["tol"] == TOL and r["curves"] and r["scale"] == 1.0]
    for large in (True, False):
        ss = [r for r in sel if r["large"] == large]
        if ss:
            out.append(f"- lettering, {'large (box 40 px or more across)' if large else 'small'}: n={len(ss)}, IoU "
                       f"{_fmt(stat(ss, 'iou'), 3)}, bd mean {_fmt(stat(ss, 'bd_mean'))} px, points "
                       f"{_fmt(stat(ss, 'points'), 0)}, bytes {_fmt(stat(ss, 'bytes'), 0)}, grey lost "
                       f"{_fmt(stat(ss, 'grey_lost'), 1)}")
    out.append("")

    # D
    out += ["## D. Size (bytes; raw SVG / deflated in the ZIP)", ""]
    head(["class", "n", "raster med", "raster p90", "raster grown 3 med", "vector med", "vector p90", "mask runs med",
          "mask shapes med", "lettering paths med"])
    for cls in CLASSES:
        sel = [r for r in srows if r["cls"] == cls]
        if not sel:
            continue
        line([CLASS_TEXT[cls], len(sel), f"{_fmt(stat(sel, 'raster'), 0)} / {_fmt(stat(sel, 'raster_z'), 0)}",
              f"{_fmt(stat(sel, 'raster', 'p90'), 0)} / {_fmt(stat(sel, 'raster_z', 'p90'), 0)}",
              f"{_fmt(stat(sel, 'raster_g3'), 0)} / {_fmt(stat(sel, 'raster_g3_z'), 0)}",
              f"{_fmt(stat(sel, 'vector'), 0)} / {_fmt(stat(sel, 'vector_z'), 0)}",
              f"{_fmt(stat(sel, 'vector', 'p90'), 0)} / {_fmt(stat(sel, 'vector_z', 'p90'), 0)}",
              f"{_fmt(stat(sel, 'mask_runs'), 0)} / {_fmt(stat(sel, 'mask_runs_z'), 0)}",
              f"{_fmt(stat(sel, 'mask_shapes'), 0)} / {_fmt(stat(sel, 'mask_shapes_z'), 0)}",
              f"{_fmt(stat([r for r in sel if r['lettering']], 'lettering'), 0)}"])
    out.append("")
    # the writer's choice, computed: per class, each candidate's share without a seam over every master, its ring MAE
    # and its bytes; the smallest within reach of the best (shown after the sizes, used by their "as chosen" line)
    off = {"misreg0.3%", "mixB"}
    size_of = {"raster_f0": "raster_z", "raster_g3_gain": "raster_g3_z", "tone_refit": "vector_z",
               "vector": "vector_z", "vector_g3": "vector_z"}
    choice: list[tuple[str, list[Any], str]] = []  # (class, candidate's numbers, the pick)
    picks: dict[str, str] = {}
    for cls in CLASSES:
        sz = [r for r in srows if r["cls"] == cls]
        cands = []
        for rep_, size_key in size_of.items():
            sel = [r for r in rows if r["cls"] == cls and r["rep"] == rep_ and np.isfinite(r.get("step", np.nan))]
            if not sel:
                continue
            al = [r for r in sel if r["master"] not in off]
            bo = [r for r in sel if r["master"] in off]
            share = 100 * sum(1 for r in al if r["step"] <= SEAMLESS) / max(1, len(al))
            share_off = 100 * sum(1 for r in bo if r["step"] <= SEAMLESS) / max(1, len(bo)) if bo else float("nan")
            cands.append([rep_, share, share_off, stat(al, "ring_mae"),
                          100 * stat(bo, "left") if bo else float("nan"), q([r[size_key] for r in sz], 50)])
        if not cands:
            continue
        best_share = max(c[1] for c in cands)
        maes = [c[3] for c in cands if np.isfinite(c[3])]
        best_mae = min(maes) if maes else float("nan")
        fit = [c for c in cands if c[1] >= best_share - 5 and np.isfinite(c[3]) and c[3] <= best_mae + 3
               and not c[4] > LEFT_MAX]
        picks[cls] = min(fit, key=lambda c: c[5])[0] if fit else max(cands, key=lambda c: c[1])[0]
        choice += [(cls, c, picks[cls]) for c in cands]

    pages_n = det["pages"] if det is not None else len({r["page"] for r in srows})
    vector_ok = {"flat_white", "flat_black", "lines", "tone", "gradient"}
    totals = {"raster": sum(r["raster_z"] for r in srows), "raster grown 3": sum(r["raster_g3_z"] for r in srows),
              "vector": sum(r["vector_z"] for r in srows),
              "mixed": sum(r["vector_z"] if r["cls"] in vector_ok else r["raster_g3_z"] for r in srows),
              "mixed, as chosen": sum(r[size_of[picks.get(r["cls"], "raster_g3_gain")]] for r in srows),
              "mask_runs": sum(r["mask_runs_z"] for r in srows), "mask_shapes": sum(r["mask_shapes_z"] for r in srows),
              "lettering": sum(r["lettering_z"] for r in srows)}
    out.append(f"Over all {len(srows)} regions on {pages_n} pages (deflated, as in the ZIP; mixed = vector for flat "
               "grounds, line art, screentones and gradients, the grown raster patch for busy drawings; mixed, as "
               "chosen = each class's pick in the next section):")
    out.append("")
    head(["layer", "all regions, KiB", "a page, KiB", "200 pages, MiB"])
    for k, v in totals.items():
        line([k, f"{v / 1024:.0f}", f"{v / pages_n / 1024:.2f}", f"{200 * v / pages_n / 1024 / 1024:.2f}"])
    out.append("")

    out += ["## The writer's choice per class, computed from the numbers above", "",
            "Candidates: the tight raster patch with a hard edge (`raster_f0`), the grown patch with the gain fit "
            "(`raster_g3_gain`), the pattern with the phase re-fitted (`tone_refit`, screentones only), the vector "
            "layer clipped to the tight mask (`vector`) and to the grown one (`vector_g3`; its bytes are taken as "
            "`vector`'s, the clip path being counted with the masks). Share = regions x masters with a seam step of "
            f"{SEAMLESS} or less; the masters with the page box off (misreg0.3%, mixB) counted apart, as nothing in "
            "the layer can mend them. Chosen: the smallest whose share lies within 5 points of the best and whose "
            f"ring MAE median lies within 3 levels of the best, and which lets {LEFT_MAX:g} % or less of the erased "
            "lettering show on the masters with the box off (median); none such: the best share.", ""]
    head(["class", "candidate", "share, aligned masters", "share, box off", "ring MAE med", "left % med (box off)",
          "bytes deflated med", "chosen"])
    for cls, c, pick in choice:
        line([CLASS_TEXT[cls], c[0], f"{c[1]:.0f} %", f"{c[2]:.0f} %" if np.isfinite(c[2]) else "-",
              _fmt(c[3], 1), _fmt(c[4], 1), _fmt(c[5], 0), "yes" if c[0] == pick else ""])
    out.append("")
    out += [REPORT_LIMITS]
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"report: {report}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("detect", "erase", "plant", "measure", "sheets", "report", "all"))
    ap.add_argument("--root", type=Path, default=openmantra.DEFAULT_ROOT, help="the sample set's folder")
    ap.add_argument("--work", type=Path, required=True, help="where everything is written (outside the repository)")
    ap.add_argument("--pages", type=int, default=0, help="only the first N pages of each series (default: all)")
    ap.add_argument("--per-class", type=int, default=PER_CLASS, help="regions per class measured on the masters")
    ap.add_argument("--masters", default="", help="only these masters, comma-separated (default: all)")
    ap.add_argument("--report", type=Path, default=None, help="the report's file (default: WORK/report.md)")
    ap.add_argument("--sheets", type=Path, default=None, help="the contact sheets' folder (default: WORK/sheets)")
    args = ap.parse_args(argv)
    work = args.work.resolve()
    report = (args.report or work / "report.md").resolve()
    sheet_dir = (args.sheets or work / "sheets").resolve()
    for path in (work, report, sheet_dir):
        if path == ROOT or ROOT in path.parents:
            ap.error("--work, --report and --sheets must lie outside the repository: they hold sample pages' crops")
    work.mkdir(parents=True, exist_ok=True)
    netguard.install()
    names = tuple(n for n in args.masters.split(",") if n) or tuple(m.name for m in MASTERS)
    for n in names:
        if n not in BY_NAME:
            ap.error(f"no master {n!r}: {', '.join(BY_NAME)}")
    steps = ("detect", "erase", "plant", "measure", "sheets", "report") if args.step == "all" else (args.step,)
    for step in steps:
        t0 = time.monotonic()
        if step == "detect":
            detect(work, args.root, args.pages)
        elif step == "erase":
            erase(work, args.root)
        elif step == "plant":
            plant(work, args.root)
        elif step == "measure":
            measure(work, args.root, args.per_class, names)
        elif step == "sheets":
            sheets(work, args.root, sheet_dir)
        else:
            tables(work, report)
        print(f"{step}: {time.monotonic() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
