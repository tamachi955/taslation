"""A region of a translation file placed on the reader's page: its stored lettering mask registered against the page.

A translation file places each region by the page's content box. The reader's content box can be a little off the
writer's (another viewer, a page shown at another size, a box found a pixel or two otherwise): half a per cent of the
page is 6 px on a page 1170 px high, enough for an erase made by the writer to miss its lettering's edge. Where the file
holds the region's tight lettering mask (`erase.mask.shapes`), the reader registers it: the mask placed by the box is
correlated with the reader's page over small shifts and scales, and moved where it matches. The rule is round 2's of
the developer measurement of the translation file's layers (`tools/layer_bench_r2.py`), unchanged:

* `register`: the placed mask's coverage (blurred by 1.5 px of the file's page) against how far the reader's blurred
  page lies from its ground either way (`deviation`: dark glyphs and the white round them alike), normalised and with
  the mean taken out (`cv2.TM_CCOEFF_NORMED`), over shifts of `REG_RANGE` of the page's height each way and scales of
  `REG_SCALE` each way in steps of `REG_STEP` round the mask's centre; the peak refined to a sub-pixel and the scale
  between its steps by parabolas; a best scale at the range's end left at 1 (a halo or an outline makes the shape seen
  a little larger than the mask); its correlation (*ncc*) and its ratio to the best other local peak outside its lobe
  (a repeated shape - two like lines of lettering - gives a second peak near the first); a peak on the search's
  border is never trusted;
* `self_register`: the writer registers each region on its own page, where the answer is known to be none: what it
  finds is the estimator's bias for that region (a halo, an outline, a white ground round the glyphs) and whether the
  lock is sure at all (a ratio of `REG_RATIO` and a correlation of `REG_NCC` or more, not on the border) - the file's
  ``erase.mask.lock``;
* `place`: the reader's registration less the writer's bias (`corrected`), trusted where its own lock is sure and the
  writer's was, and used only where it moves the region by more than `REG_MOVE` px of the file's page.

On the sample set's regions registered on simulated other masters of their pages, 58 % were trusted (flat white 90 %,
flat black 100 %, screentone 88 %, line art 10 %, busy drawing none) and none of the trusted ones lay more than 2 px
off; loosening the trust rule gave 4 to 8 % wrong locks."""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

REG_RANGE = 0.01  # of the page's height: the registration's search each way
REG_SCALE = 0.02  # the registration's scale search each way
REG_STEP = 0.005
REG_RATIO = 1.1  # the best correlation over the best one outside its lobe, at the least, for a trusted registration
REG_NCC = 0.5  # the best correlation at the least (true locks on the trial regions: 0.56 to 0.99)
REG_MOVE = 1.0  # px of the file's page: a trusted registration that moves the region less is not used (the box is)
IDENTITY = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])


def warp(arr: np.ndarray, mat: np.ndarray) -> np.ndarray:
    """*arr* (float32 after) moved by the 2 x 3 matrix *mat*, the same size, zero outside."""
    if np.allclose(mat, IDENTITY):
        return arr
    h, w = arr.shape[:2]
    return cv2.warpAffine(arr.astype(np.float32), mat.astype(np.float32), (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def apply(mat: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """The points *pts* (n x 2, x and y) moved by the 2 x 3 matrix *mat*."""
    return pts @ mat[:, :2].T + mat[:, 2]


def _sub(a: float, b: float, c: float) -> float:
    den = a - 2 * b + c
    return 0.0 if abs(den) < 1e-9 else float(np.clip(0.5 * (a - c) / den, -0.5, 0.5))


def deviation(win: np.ndarray, tmpl: np.ndarray, r: int) -> np.ndarray:
    """How far each pixel of the (blurred) window lies from the ground, either way, 0-1: the ground the median of a
    band of 16 px just past where the placed mask can reach (its growth by the search's reach); scaled by the 98th
    percentile of the deviation inside that reach."""
    th, tw = tmpl.shape
    reach = np.zeros(win.shape, np.uint8)
    reach[r:r + th, r:r + tw] = tmpl > 0.05
    inner = cv2.dilate(reach, np.ones((2 * r + 1, 2 * r + 1), np.uint8)) > 0
    band = (cv2.dilate(reach, np.ones((2 * r + 33, 2 * r + 33), np.uint8)) > 0) & ~inner
    ground = float(np.median(win[band])) if band.sum() >= 20 else float(np.median(win))
    dev = np.abs(win - ground)
    top = float(np.percentile(dev[inner], 98))
    return np.clip(dev / max(top, 8.0), 0, 1).astype(np.float32)


def register(ml: np.ndarray, tmpl: np.ndarray, mx0: int, my0: int, light_letters: bool, s: float,
             page_height: int | None = None) -> dict[str, float]:
    """The reader's registration of a region: the placed tight mask's coverage *tmpl* (the crop at mx0, my0 of the
    master's grey *ml*) correlated (normalised, mean taken out) with the master's ink, over shifts of +-`REG_RANGE` of
    the page's height and scales +-`REG_SCALE` round the crop's centre. Both are blurred by 1.5 px of the file's
    page (a screentone's dots, 3 px apart, become their mean grey; the lettering stays); the ink is how far the
    blurred page lies from its ground either way (`deviation`: dark glyphs and the white round them alike). The peak
    is refined to a sub-pixel and the scale between its steps by parabolas. Returns the transform of the placed crop
    (dx, dy, k), the peak's correlation and its ratio to the best other local peak outside the main lobe (the
    connected pixels round the peak above halfway from the median to it): a repeated shape (two like lines of
    lettering) gives a second peak near the first, and a low ratio. *s* is the master's scale against the file's
    page; *light_letters* is kept for the measurement's calls (the ink is taken either way). *page_height*: the
    page's height where *ml* is a window of it (by default *ml*'s own; a window must hold every pixel of the page
    within the search's reach of the crop, or the page's edge)."""
    th, tw = tmpl.shape
    r = int(math.ceil(REG_RANGE * (page_height or ml.shape[0]))) + 2
    sigma = max(1.0, 1.5 * s)
    # (the template is the mask's box and a little ground round it, not the whole crop: the drawing farther out
    # would only dilute the correlation)
    ys, xs = np.nonzero(tmpl > 0.05)
    if not xs.size:
        return {"dx": 0.0, "dy": 0.0, "k": 1.0, "ncc": 0.0, "ratio": 0.0}
    mg = max(3, int(round(4 * s))) + int(math.ceil(REG_SCALE * max(th, tw) / 2)) + int(math.ceil(2 * sigma))
    bx0, by0 = max(0, xs.min() - mg), max(0, ys.min() - mg)
    bx1, by1 = min(tw, xs.max() + 1 + mg), min(th, ys.max() + 1 + mg)
    e = 3 * int(math.ceil(sigma))  # (blurred with its own surroundings, then cut to the search's reach)
    pad = r + e
    big = cv2.copyMakeBorder(ml.astype(np.float32), pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    win = big[my0 + by0:my0 + by1 + 2 * pad, mx0 + bx0:mx0 + bx1 + 2 * pad]
    win = cv2.GaussianBlur(win, (0, 0), sigma)[e:-e, e:-e]
    ink = deviation(win, tmpl[by0:by1, bx0:bx1], r)
    tmpl_b = cv2.GaussianBlur(tmpl.astype(np.float32), (0, 0), sigma)
    found = []
    for k in np.arange(1 - REG_SCALE, 1 + REG_SCALE + 1e-9, REG_STEP):
        t = warp(tmpl_b, np.array([[k, 0, (1 - k) * tw / 2], [0, k, (1 - k) * th / 2]]))[by0:by1, bx0:bx1]
        if float(t.std()) < 1e-3:
            found.append((-1.0, float(k), None, 0, 0))
            continue
        res = cv2.matchTemplate(ink, t.astype(np.float32), cv2.TM_CCOEFF_NORMED)
        y, x = np.unravel_index(int(np.argmax(res)), res.shape)
        found.append((float(res[y, x]), float(k), res, int(x), int(y)))
    one = int(np.argmin([abs(f[1] - 1.0) for f in found]))
    at_box = float(found[one][2][r, r]) if found[one][2] is not None else -1.0  # (the box's own place, no scale)
    i = int(np.argmax([f[0] for f in found]))
    scale_end = len(found) > 1 and i in (0, len(found) - 1) and found[one][2] is not None
    if scale_end:
        # the best scale at the range's end is no maximum: the visible shape is a little larger or smaller than the
        # mask (a halo, an outline), which pulls every region to the end of the range (on the identity master:
        # 0.98 or 1.02 and a shift of 1-3 px with it); the scale is then left at 1
        i = one
    v, k, res, x, y = found[i]
    if res is None or not np.isfinite(v):
        return {"dx": 0.0, "dy": 0.0, "k": 1.0, "ncc": 0.0, "ratio": 0.0}
    if not scale_end and 0 < i < len(found) - 1 and found[i - 1][0] > -1 and found[i + 1][0] > -1:
        k = k + REG_STEP * _sub(found[i - 1][0], v, found[i + 1][0])
    fx = _sub(res[y, x - 1], v, res[y, x + 1]) if 0 < x < res.shape[1] - 1 else 0.0
    fy = _sub(res[y - 1, x], v, res[y + 1, x]) if 0 < y < res.shape[0] - 1 else 0.0
    level = 0.5 * (v + float(np.median(res)))
    _n, lab = cv2.connectedComponents((res >= level).astype(np.uint8), connectivity=8)
    lobe = lab == lab[y, x]
    peaks = (res >= cv2.dilate(res, np.ones((5, 5), np.uint8))) & ~lobe
    second = float(res[peaks].max()) if peaks.any() else float(np.median(res))
    # a best place on the search's border is no maximum, only the slope's end (seen on a line-art region whose
    # mask the drawing round it outweighs: a ratio of 9 at 13 px off) - never trusted
    edge = not (0 < x < res.shape[1] - 1 and 0 < y < res.shape[0] - 1)
    return {"dx": x + fx - r, "dy": y + fy - r, "k": k, "ncc": v, "ratio": 0.0 if edge else v / max(second, 1e-3),
            "edge": float(edge), "ncc_box": at_box, "scale_end": float(scale_end)}


def sure(reg: dict[str, float]) -> bool:
    """Whether a registration's lock is sure: a ratio of `REG_RATIO` and a correlation of `REG_NCC` at the least (a
    peak on the border has none)."""
    return bool(reg["ratio"] >= REG_RATIO and reg["ncc"] >= REG_NCC and not reg.get("edge"))


def self_register(page_l: np.ndarray, mask: np.ndarray, box: tuple[int, int, int, int], light_letters: bool,
                  page_height: int | None = None) -> dict[str, float]:
    """The writer's own registration of a region on its own page, where the answer is known to be none: what it
    finds is the estimator's bias for this region (the visible shape is not centred on the mask: a halo, an
    outline, a white ground round the glyphs), two numbers the file can hold, and whether the lock is sure at all.
    The reader subtracts the bias from its own result and registers only the regions the writer found sure. *mask*
    is the region's crop at *box*'s top left (its first two numbers) on the grey page *page_l*."""
    reg = register(page_l, np.clip(mask.astype(np.float32), 0, 1), box[0], box[1], light_letters, 1.0, page_height)
    reg["sure"] = float(sure(reg))
    return reg


def corrected(reg: dict[str, float], own: dict[str, float], s: float) -> dict[str, float]:
    """The reader's registration *reg* on a master of scale *s* less the writer's own bias *own*."""
    out = dict(reg)
    out["dx"] = reg["dx"] - own["dx"] * s
    out["dy"] = reg["dy"] - own["dy"] * s
    out["k"] = reg["k"] / own["k"]
    return out


def reg_matrix(reg: dict[str, float], shape: tuple[int, int]) -> np.ndarray:
    """The registration *reg* as the 2 x 3 matrix that moves the placed crop of *shape* (its scale round its
    centre)."""
    th, tw = shape
    k = reg["k"]
    return np.array([[k, 0, (1 - k) * tw / 2 + reg["dx"]], [0, k, (1 - k) * th / 2 + reg["dy"]]], np.float64)


@dataclass
class Placement:
    """Where the reader puts a region: *matrix* (2 x 3, the placed crop's pixels to the reader's), whether the
    registration was *trusted* and *used* (else the matrix is the identity: the box), its correlation, ratio and how
    far it moves the mask (*move*, reader px)."""

    matrix: np.ndarray
    trusted: bool
    used: bool
    ncc: float
    ratio: float
    move: float


def place(page_l: np.ndarray, cov: np.ndarray, x0: int, y0: int, own: dict[str, float] | None, s: float,
          page_height: int | None = None) -> Placement:
    """The reader's placement of a region whose tight mask, placed by the box, is *cov* (coverage 0-1, the crop at
    (*x0*, *y0*) of its grey page *page_l*): registered (`register`), less the writer's bias *own* (its lock: dx, dy
    in the file's page px, k, sure; None: no lock stored, no registration trusted), on a page *s* times the file's.
    Trusted where both locks are sure; used where trusted and it moves the mask's pixels by more than `REG_MOVE` px
    of the file's page on average. *page_height* as for `register`."""
    if own is None or not own.get("sure") or not (cov > 0.5).any():
        return Placement(IDENTITY.copy(), False, False, 0.0, 0.0, 0.0)
    raw = register(page_l, cov, x0, y0, False, s, page_height)
    reg = corrected(raw, own, s)
    mat = reg_matrix(reg, cov.shape)
    trusted = sure(raw)
    ys, xs = np.nonzero(cov > 0.5)
    pts = np.stack([xs + 0.5, ys + 0.5], axis=1).astype(np.float64)
    move = float(np.linalg.norm(apply(mat, pts) - pts, axis=1).mean())
    used = trusted and move > REG_MOVE * max(1.0, s)
    return Placement(mat if used else IDENTITY.copy(), trusted, used, float(raw["ncc"]), float(raw["ratio"]), move)
