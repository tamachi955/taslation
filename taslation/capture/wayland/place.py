"""Where the shared window lies on the screen in a Wayland session (stage 2 of the port to Wayland, docs/DEVELOPMENT.md,
"Other operating systems", item 6): a Wayland program is told nothing of another program's window - not its place,
not its size, not what lies over it -, so where the person shares the screen as well (`screen`), the window's place is
found in the screen's picture, and kept watched there. The window stream stays the one source of what is read; the
screen's picture is only compared, here, and dropped.

* The match (`find`): the window frame's drawn part (`drawn_box`: the box of its opaque pixels where the frames carry
  an alpha - a window stream of the output's size leaves the rest clear -, else the whole frame, a stream of the
  window's own size) looked for in the screen's picture, at one common scale (the one of the two at the larger scale
  brought to the other's: `common`, the screen's pixels to the window's at *ratio*), each pixel TASlation's own
  surfaces cover left out (`Covers`: the lettering, the side panes, TASlation's own windows) and every pixel of the
  window that is not opaque. Coarse first - both brought to at most COARSE_SIDE pixels a side, the masked sum of
  squared differences at every place the window lies wholly on the screen, by Fourier transforms (`masked_ssd`) -,
  the CANDIDATES best places apart from each other refined at the full common scale on a sample of the window's edges
  (`_refine`), then the best one compared pixel by pixel (`_verify`).
* One strike and out: the place is FOUND only beyond doubt - the share of the compared pixels that are equal (no
  channel differs by more than TOLERANCE) at least SHARE_MIN, that of its edges (pixels whose grey differs from a
  neighbour's by EDGE_STEP or more: what tells one place from another) at least EDGE_SHARE_MIN, a lead of LEAD_MIN or
  more over the edges' share at the best other place (two places alike: none is taken), at least MIN_COMPARED pixels
  compared, at least MIN_EDGES edges among them (a blank window is found nowhere: it would be found everywhere).
  Anything less is no place: the lettering stays hidden and one line says what to do.
* TASlation's own pixels never make a miss nor a loss (`Covers`): they are left out of every comparison, a match
  compares what of the window they leave - whatever share of it that is, MIN_COMPARED pixels at least: lettering
  over most of a page leaves its margins and the viewer's own parts -, and a place a picture of TASlation's lies over
  all but SECOND_MIN_EDGES of the edges compared there is no other place seen. Each picture is told before it shows,
  and where it was it covers COVER_KEEP_S longer once replaced, moved or hidden, so that a screen's frame drawn with
  it as it was - the frames lag - is never compared there.
* Keeping it right (`Tracker`): every frame of the screen is checked at a sample of the window's points (CHECK_EDGES
  edges and CHECK_FLAT others of CHECK_CANDIDATES drawn once for the place, chosen at each check among those
  TASlation's own pictures leave then - `Place.sample`, `Place.pick`; about a millisecond); the screen's picture lags
  the window's by a frame or two (16 to 18 ms measured), so the check passes where it is equal to one of the window's
  last frames (HISTORY of them, HISTORY_S), and fails at once otherwise - the window moved, sized, covered, gone from
  that screen -: the place is LOST (the lettering hidden at once) and a new match is made. Two cases are not a loss: a
  check where TASlation's pictures leave fewer than CHECK_MIN of the points has nothing of the window to go by
  (unjudged: the place is kept, `checks["unjudged"]`), and a check that fails while the covers changed less than
  COVER_KEEP_S ago may be of a frame drawn in the change (a wait: the frame kept in memory and checked again once they
  have settled, unless a newer frame is checked first; `checks["waited"]`) - a window moved at that very moment is
  lost COVER_KEEP_S later. A window frame of another size or another drawn box is a new match too (`drawn_holds`, a
  look at the box's edges alone). A match that finds nothing leaves NOT_FOUND, tried again when the screen or the
  window sends a new frame or the covers change (`Covers.version`: a picture hidden and kept no longer, on a still
  desktop that sends no frame), MATCH_GAP_S apart and twice that after each miss, MATCH_GAP_MAX_S at most. Where no
  window frame has come yet, nothing is judged (the state stays).
* What is kept of the screen: nothing while the place is found but the check's verdict - and the frame of a wait,
  until it is checked again; a copy of its newest frame in memory only while a match is due, dropped once found or
  SCREEN_KEPT_S after it came. Nothing of it is written, logged or reported: the facts kept (`Match`, `Tracker.facts`)
  are numbers.

What the thresholds stand on. The Wayland probe (one of the runner's compositors, its own streams of a native window
and its monitor): the window frame's drawn part found in the monitor's frame at the compositor's buffer origin exactly,
79 % of the pixels equal with the see-through layer over a part of it and not left out (so the layer must be: `Covers`);
the monitor stream 29.9 frames a second while the window drew 30, none while still, 16 to 18 ms behind. The made-up
frames of tests/test_wayland_place.py (a 900 x 700 window of 16-pixel blocks on a 1280 x 1024 desktop): the window
found compares equal at 1.0 of its pixels and edges, the best other place at 0.0 of its edges (lead 1.0), 630,000
pixels and 39,364 edges compared, in 130 ms on the development computer's processor (1920 x 1080: 230 ms; 3840 x 2160:
0.7 s, once for each move); the same window shown twice has a lead of 0 (not alone), another picture there 0.02
equal, the window with another over 38 % of it 0.62 (unlike); a check 0.3 ms (0.5 at most). So another window over
less than 1 - SHARE_MIN of the viewer is not seen (a known limit). On a real compositor (ci/linux-56: one of the
runner's compositors in its headless session, 1280 x 1024 at the scale 1; the Wayland core workflow's legs print each
match's and check's numbers, "wayland-core: <compositor> stage 2 ..."): a native window normal, moved, maximised,
uncovered and full screen, and an X11 client's window under XWayland, were found at the compositor's frame rect with
a share of 0.993 to 1.0, an edge share of 0.991 to 1.0 and a lead of 0.962 to 1.0, 650,000 to 1,311,000 pixels and
39,000 to 81,000 edges compared, in 98 to 112 ms; the window covered in part by another was not found ("unlike") in
four matches, its best place's share 0.027 to 0.49, edge share 0.017 to 0.49 and lead 0.005 to 0.47 (117 ms at most);
a check of a screen's frame took 0.61 ms on average and 0.82 ms at most. The thresholds stay as they are: SHARE_MIN
(0.95) is 0.043 below the least share found and 0.46 above the most not found, EDGE_SHARE_MIN (0.85) 0.14 below the
least edge share found and 0.36 above the most not found, LEAD_MIN (0.35) 0.61 below the least lead found. What a
lead decides - the window's very picture twice on the screen, a lead near 0 in made-up frames - was measured on the
same compositor (ci/linux-58, the one-strike-out leg: a 600 x 450 viewer and a twin of it beside it, the same picture
but for its title): the viewer looked for again was "not alone", its share and edge share 1.0, the twin's edge share
0.971, the lead 0.029 - 0.32 below LEAD_MIN -, found nowhere, and found again 0.10 s after the twin went. The same leg
put lettering over 71 % of the viewer's page: the check of the very next screen's frame failed and the matches were
"unlike" (share 0.013 in the same case made up) - not of the compositor's making: the check's points had been chosen
at the window's last frame, before the lettering, and a still page sends no frame after it (96 points left where
CHECK_MIN asks 120), and a match left out every place where less than half of the window could be compared. The
points are chosen at the check since, and a match compares what TASlation's pictures leave (in made-up frames, the
same case: kept with no failed check, the fewest points compared 251; a match under the lettering found at its place
with 64,600 pixels and 3,576 edges compared, lead 0.978). A screen at another scale than the window's stream (`ratio`
other than 1) is compared resampled: its tolerance is SCALED_TOLERANCE, and its thresholds are of made-up frames
alone, not measured on a real desktop (docs/DEVELOPMENT.md, the known limits). NumPy and Pillow only: the match runs
on the runner's system Python too, which has no OpenCV."""

from __future__ import annotations

import logging
import math
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

import numpy as np
from PIL import Image

LOG = logging.getLogger(__name__)

Box = tuple[int, int, int, int]  # (left, top, right, bottom), right and bottom exclusive

ALPHA_OPAQUE = 250  # a window frame's pixel is the window's (compared, in its drawn box) where its alpha is this or up
COVER_ALPHA = 8  # a picture of TASlation's covers the screen where its alpha is this or more (editing's 1 does not)
COVER_BLOCK = 8  # a picture's cover is kept in blocks of this many logical pixels, grown by one block all round
COVER_KEEP_S = 0.5  # a picture hidden, moved or replaced still covers as it was this long (the frames lag the surfaces)
OWN_MARGIN = 48  # TASlation's own windows cover their rectangle and this many logical pixels round it (a frame, shadow)
OWN_EVERY_S = 0.5  # TASlation's own windows asked of the X server this often at most while a place is watched
COARSE_SIDE = 400  # the coarse search: both pictures brought to at most this many pixels a side
TOLERANCE = 32  # two pixels are equal where no channel differs by more (0..255; the same scale)
SCALED_TOLERANCE = 48  # ... at another scale than the window stream's (a picture resampled)
EDGE_STEP = 48  # an edge: a pixel whose grey differs from its right or lower neighbour's by this or more
SHARE_MIN = 0.95  # a place: the compared pixels' share that is equal, at least
SCALED_SHARE_MIN = 0.85  # ... at another scale
EDGE_SHARE_MIN = 0.85  # ... the edges' share that is equal, at least
SCALED_EDGE_SHARE_MIN = 0.6  # ... at another scale
LEAD_MIN = 0.35  # ... ahead of the best other place's edges' share by this much at least
MIN_COMPARED = 4000  # ... at least this many pixels compared (where TASlation's own pictures leave them: any share)
MIN_EDGES = 300  # ... at least this many edges among them
SECOND_MIN_EDGES = 100  # the best other place counts where TASlation's own pictures leave this many of its edges
CANDIDATES = 6  # the coarse search's best places refined
NMS_COARSE = 2  # ... each at least this many coarse pixels from a better one
BASIN_PX = 12  # the best other place lies farther than this from the best (three coarse pixels at least)
REFINE_EDGES, REFINE_FLAT = 1200, 400  # the points a place is refined on
VERIFY_EDGES = 6000  # the best other place's edges compared, at most
CHECK_CANDIDATES = 4000  # the points drawn once for a place, of which each window frame gives the check's
CHECK_EDGES, CHECK_FLAT = 400, 200  # ... its edges and its other points, at most
CHECK_SHARE = 0.95  # the check: the share of the points that are equal, at least
SCALED_CHECK_SHARE = 0.85  # ... at another scale
CHECK_MIN = 120  # ... over at least this many points the covers leave
HISTORY, HISTORY_S = 8, 1.0  # the window frames' samples the check compares the screen with (the newest always)
MATCH_GAP_S, MATCH_GAP_MAX_S = 0.15, 2.0  # a match after a miss: this long after the last at least, doubled each miss
SCREEN_KEPT_S = 3.0  # a copy of the screen's frame kept for a match due, at most this long after it came
RATIO_RANGE = (0.25, 4.0)  # the screen's pixels to the window stream's tried
SEED = 20261214  # the points drawn (the same for the same window: a check is repeatable)

# the tracker's states (`Tracker.state`)
SEARCHING, FOUND, LOST, NOT_FOUND = "searching", "found", "lost", "not found"
# a check's verdicts (`Tracker._check`)
PASS, FAIL, UNJUDGED = "pass", "fail", "unjudged"


# ------------------------------------------------------------------ the window frame's drawn part
def drawn_box(bgra: np.ndarray | None, alpha: bool) -> Box | None:
    """The box of the window's own pixels in a window frame: where the frames carry an alpha (*alpha*), the box of its
    opaque pixels (ALPHA_OPAQUE: a window's shadow and the clear rest of an output-sized stream left out), else the
    whole frame. None: no frame, or nothing opaque in it."""
    if bgra is None or bgra.ndim != 3 or bgra.shape[0] == 0 or bgra.shape[1] == 0:
        return None
    h, w = bgra.shape[:2]
    if not alpha or bgra.shape[2] < 4:
        return 0, 0, w, h
    opaque = bgra[:, :, 3] >= ALPHA_OPAQUE
    rows = np.flatnonzero(opaque.any(axis=1))
    if rows.size == 0:
        return None
    cols = np.flatnonzero(opaque[rows[0]:rows[-1] + 1].any(axis=0))
    return int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1


def drawn_holds(bgra: np.ndarray, alpha: bool, box: Box) -> bool:
    """Whether *box* is still the frame's drawn box (`drawn_box`), from its edges alone: each of its four edge lines
    holds an opaque pixel, and the line just outside each is clear across the frame. (A look at a few rows and columns:
    each window frame is looked at so.)"""
    h, w = bgra.shape[:2]
    left, top, right, bottom = box
    if not alpha or bgra.shape[2] < 4:
        return box == (0, 0, w, h)
    if not (0 <= left < right <= w and 0 <= top < bottom <= h):
        return False
    a = bgra[:, :, 3]
    if not ((a[top, left:right] >= ALPHA_OPAQUE).any() and (a[bottom - 1, left:right] >= ALPHA_OPAQUE).any()
            and (a[top:bottom, left] >= ALPHA_OPAQUE).any() and (a[top:bottom, right - 1] >= ALPHA_OPAQUE).any()):
        return False
    return not ((top > 0 and (a[top - 1] >= ALPHA_OPAQUE).any()) or (bottom < h and (a[bottom] >= ALPHA_OPAQUE).any())
                or (left > 0 and (a[:, left - 1] >= ALPHA_OPAQUE).any())
                or (right < w and (a[:, right] >= ALPHA_OPAQUE).any()))


def cut_by_edge(before: Box, now: Box, size: tuple[int, int]) -> bool:
    """Whether the drawn box *now* of a window frame of *size* (width, height) is the box *before* of a frame of the
    same size cut by the frame's edge (`stream._Session._cut`): no larger either way, and against an edge of the frame
    on a side where *before* was not, smaller across that side (narrower against the left or right edge, lower
    against the top or bottom). A box that shrinks away from the edges (a window made smaller), or reaches an edge
    while it grows the other way (maximised, full screen, snapped to a half of the screen), is not."""
    width, height = size
    wide, high = before[2] - before[0], before[3] - before[1]
    now_wide, now_high = now[2] - now[0], now[3] - now[1]
    if now_wide > wide or now_high > high:
        return False
    sides = ((now[0] <= 0 < before[0], now_wide < wide), (now[1] <= 0 < before[1], now_high < high),
             (now[2] >= width > before[2], now_wide < wide), (now[3] >= height > before[3], now_high < high))
    return any(reached and smaller for reached, smaller in sides)


# ------------------------------------------------------------------ small helpers of the pictures
def _grey(bgr: np.ndarray) -> np.ndarray:
    bgr = np.asarray(bgr, np.float32)
    return bgr[..., 0] * 0.114 + bgr[..., 1] * 0.587 + bgr[..., 2] * 0.299


def _shrunk(picture: np.ndarray, k: float) -> np.ndarray:
    """*picture* (uint8, 2 or 3 channels) at 1/*k* of its size, each pixel the mean of those it stands for (Pillow's
    box filter: exact block means at an integer *k*); itself at *k* 1."""
    if abs(k - 1.0) < 1e-6:
        return picture
    h, w = picture.shape[:2]
    size = (max(1, int(round(w / k))), max(1, int(round(h / k))))
    return np.asarray(Image.fromarray(np.ascontiguousarray(picture)).resize(size, Image.Resampling.BOX))


def _shrunk_mask(mask: np.ndarray, k: float, every: bool) -> np.ndarray:
    """A mask at 1/*k* of its size: a pixel set where each of those it stands for is (*every*) or any is."""
    if abs(k - 1.0) < 1e-6:
        return mask
    small = _shrunk(mask.astype(np.uint8) * 255, k)
    return small == 255 if every else small > 0


def common(ratio: float) -> tuple[float, float]:
    """(the screen's factor, the window's factor) that bring both to one scale: the screen's pixels to the window
    stream's at *ratio* - the one at the larger scale brought down to the other's."""
    return (float(ratio), 1.0) if ratio >= 1.0 else (1.0, 1.0 / float(ratio))


def _gather(bgra: np.ndarray, ox: int, oy: int, xs: np.ndarray, ys: np.ndarray, k: float) -> np.ndarray:
    """The colours (float32, N x 3) at the points (*xs*, *ys*) of the common scale of a picture whose origin there is
    (*ox*, *oy*) of its own pixels and whose factor to the common scale is *k*: its own pixels at 1, the mean of a
    k x k block at an integer *k*, the nearest pixel otherwise. Points off the picture take its edge's."""
    h, w = bgra.shape[:2]
    if abs(k - 1.0) < 1e-6:
        return bgra[np.clip(oy + ys, 0, h - 1), np.clip(ox + xs, 0, w - 1), :3].astype(np.float32)
    whole = int(round(k))
    if abs(k - whole) < 0.02 and whole > 1:
        total = np.zeros((xs.size, 3), np.float32)
        for dy in range(whole):
            for dx in range(whole):
                total += bgra[np.clip(oy + ys * whole + dy, 0, h - 1), np.clip(ox + xs * whole + dx, 0, w - 1),
                              :3].astype(np.float32)
        return total / (whole * whole)
    px = np.clip(ox + np.floor((xs + 0.5) * k).astype(np.int64), 0, w - 1)
    py = np.clip(oy + np.floor((ys + 0.5) * k).astype(np.int64), 0, h - 1)
    return bgra[py, px, :3].astype(np.float32)


def _edges(grey: np.ndarray, ok: np.ndarray) -> np.ndarray:
    """The edges of a grey picture (`EDGE_STEP`), among the pixels *ok* says may be compared (both of a pair)."""
    out = np.zeros(grey.shape, bool)
    if grey.shape[1] > 1:
        step = (np.abs(np.diff(grey, axis=1)) >= EDGE_STEP) & ok[:, :-1] & ok[:, 1:]
        out[:, :-1] |= step
    if grey.shape[0] > 1:
        step = (np.abs(np.diff(grey, axis=0)) >= EDGE_STEP) & ok[:-1, :] & ok[1:, :]
        out[:-1, :] |= step
    return out


def _blocks(grey: np.ndarray, ok: np.ndarray, c: int) -> tuple[np.ndarray, np.ndarray]:
    """A grey picture in blocks of c x c: each block's mean, and whether every pixel of it may be compared."""
    if c <= 1:
        return grey.astype(np.float64), ok
    h, w = grey.shape[0] // c, grey.shape[1] // c
    g = grey[:h * c, :w * c].reshape(h, c, w, c)
    o = ok[:h * c, :w * c].reshape(h, c, w, c)
    full = o.all(axis=(1, 3))
    return np.where(full, g.mean(axis=(1, 3)), 0.0).astype(np.float64), full


def _fast(n: int) -> int:
    """The least size from *n* on whose only prime factors are 2, 3 and 5 (a Fourier transform's quick sizes)."""
    m = max(1, n)
    while True:
        k = m
        for p in (2, 3, 5):
            while k % p == 0:
                k //= p
        if k == 1:
            return m
        m += 1


def masked_ssd(image: np.ndarray, image_ok: np.ndarray, template: np.ndarray, template_ok: np.ndarray
               ) -> tuple[np.ndarray, np.ndarray]:
    """For every place (u, v) the template lies wholly on the image (u from 0 to the widths' difference, v likewise):
    the mean squared difference of the pixels both masks allow, and their count. Four correlations of the masked
    terms by Fourier transforms: sum mT mI (T - I)^2 = corr(mI I^2, mT) - 2 corr(mI I, mT T) + corr(mI, mT T^2)."""
    ih, iw = image.shape
    th, tw = template.shape
    shape = (_fast(ih), _fast(iw))
    m_i, m_t = image_ok.astype(np.float64), template_ok.astype(np.float64)
    i_v, t_v = image * m_i, template * m_t
    fft, ifft = np.fft.rfft2, np.fft.irfft2
    f_i2, f_i, f_m = fft(i_v * image, shape), fft(i_v, shape), fft(m_i, shape)
    g_m, g_t, g_t2 = (np.conj(fft(a, shape)) for a in (m_t, t_v, t_v * template))
    rows, cols = ih - th + 1, iw - tw + 1
    a = ifft(f_i2 * g_m, shape)[:rows, :cols]
    b = ifft(f_i * g_t, shape)[:rows, :cols]
    c = ifft(f_m * g_t2, shape)[:rows, :cols]
    n = ifft(f_m * g_m, shape)[:rows, :cols]
    n = np.rint(n)
    ssd = np.maximum(a - 2 * b + c, 0.0) / np.maximum(n, 1.0)
    return ssd, n


def _minima(score: np.ndarray, count: int, radius: int) -> list[tuple[int, int]]:
    """The *count* best places (least *score*), each at least *radius* from a better one."""
    s = score.copy()
    out: list[tuple[int, int]] = []
    for _ in range(count):
        i = int(np.argmin(s))
        if not np.isfinite(s.flat[i]):
            break
        y, x = divmod(i, s.shape[1])
        out.append((x, y))
        s[max(0, y - radius):y + radius + 1, max(0, x - radius):x + radius + 1] = np.inf
    return out


def _points(mask: np.ndarray, count: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    ys, xs = np.nonzero(mask)
    if xs.size > count:
        pick = rng.choice(xs.size, count, replace=False)
        xs, ys = xs[pick], ys[pick]
    return xs.astype(np.int64), ys.astype(np.int64)


# ------------------------------------------------------------------ the match
@dataclass
class Match:
    """A match's verdict and its numbers (never a pixel): *found*, or *why* not ("no window", "larger than the screen",
    "too few pixels", "no edges", "unlike", "not alone"); *at*, the drawn part's top-left corner in the screen's
    pixels, *size* its size there, *ratio* the screen's pixels to the window stream's; the equal share of the compared
    pixels and of their edges, the best other place's edges' share (*second*: 0 where there is no other place) and
    the lead over it, the counts, the coarse factor and the milliseconds it took."""

    found: bool
    why: str = ""
    at: tuple[int, int] | None = None
    size: tuple[int, int] | None = None
    ratio: float = 1.0
    offset: tuple[int, int] | None = None  # (the place at the common scale)
    share: float = 0.0
    edge_share: float = 0.0
    second: float = 0.0
    lead: float = 0.0
    compared: int = 0
    edges: int = 0
    opaque: int = 0
    coarse: int = 1
    ms: float = 0.0

    def facts(self) -> dict[str, Any]:
        return {"found": self.found, "why": self.why, "ratio": round(self.ratio, 3), "share": round(self.share, 4),
                "edge_share": round(self.edge_share, 4), "second": round(self.second, 4), "lead": round(self.lead, 4),
                "compared": self.compared, "edges": self.edges, "coarse": self.coarse, "ms": round(self.ms, 1),
                "at": self.at, "size": self.size}


def _thresholds(ratio: float) -> tuple[int, float, float]:
    """(tolerance, share, edges' share) at the screen's pixels to the window stream's *ratio*."""
    if abs(ratio - 1.0) < 1e-6:
        return TOLERANCE, SHARE_MIN, EDGE_SHARE_MIN
    return SCALED_TOLERANCE, SCALED_SHARE_MIN, SCALED_EDGE_SHARE_MIN


def _refine(t_bgr: np.ndarray, i_bgr: np.ndarray, i_ok: np.ndarray, guess: tuple[int, int], c: int,
            pts: tuple[np.ndarray, np.ndarray], tol: int) -> tuple[int, int, float]:
    """The best place within *c* pixels of *guess* (the common scale), on the points *pts* of the template: the one
    where most of them are equal. (u, v, the share)."""
    xs, ys = pts
    th, tw = t_bgr.shape[:2]
    ih, iw = i_bgr.shape[:2]
    us = np.arange(max(0, guess[0] - c), min(iw - tw, guess[0] + c) + 1)
    vs = np.arange(max(0, guess[1] - c), min(ih - th, guess[1] + c) + 1)
    if us.size == 0 or vs.size == 0:
        return guess[0], guess[1], 0.0
    grid_u, grid_v = np.meshgrid(us, vs)
    grid_u, grid_v = grid_u.ravel(), grid_v.ravel()
    at_y, at_x = ys[None, :] + grid_v[:, None], xs[None, :] + grid_u[:, None]
    got = i_bgr[at_y, at_x].astype(np.int16)
    want = t_bgr[ys, xs].astype(np.int16)
    equal = np.abs(got - want[None]).max(axis=2) <= tol
    valid = i_ok[at_y, at_x]
    share = (equal & valid).sum(axis=1) / np.maximum(valid.sum(axis=1), 1)
    best = int(np.argmax(share))
    return int(grid_u[best]), int(grid_v[best]), float(share[best])


def _verify(t_bgr: np.ndarray, t_ok: np.ndarray, t_edges: np.ndarray, i_bgr: np.ndarray, i_ok: np.ndarray,
            u: int, v: int, tol: int) -> tuple[float, float, int, int]:
    """(the equal share of the compared pixels, of their edges, how many compared, how many edges) at (u, v)."""
    th, tw = t_bgr.shape[:2]
    ok = t_ok & i_ok[v:v + th, u:u + tw]
    equal = np.abs(i_bgr[v:v + th, u:u + tw].astype(np.int16) - t_bgr.astype(np.int16)).max(axis=2) <= tol
    compared = int(ok.sum())
    edges = t_edges & ok
    n_edges = int(edges.sum())
    share = float(equal[ok].mean()) if compared else 0.0
    edge_share = float(equal[edges].mean()) if n_edges else 0.0
    return share, edge_share, compared, n_edges


def _edge_share_at(t_bgr: np.ndarray, edge_pts: tuple[np.ndarray, np.ndarray], i_bgr: np.ndarray, i_ok: np.ndarray,
                   u: int, v: int, tol: int) -> float:
    xs, ys = edge_pts
    if xs.size == 0:
        return 0.0
    ok = i_ok[ys + v, xs + u]
    if int(ok.sum()) < SECOND_MIN_EDGES:  # (TASlation's own pictures over nearly all of it: no place seen there)
        return 0.0
    equal = np.abs(i_bgr[ys + v, xs + u].astype(np.int16) - t_bgr[ys, xs].astype(np.int16)).max(axis=1) <= tol
    return float(equal[ok].mean())


def find(window: np.ndarray, drawn: Box, alpha: bool, screen: np.ndarray, covered: np.ndarray | None = None,
         ratios: Sequence[float] = (1.0,)) -> Match:
    """The window frame *window*'s drawn part *drawn* found in the screen's frame *screen* (see the module), at the
    first of *ratios* (the screen's pixels to the window stream's) where it is found; *covered*, the screen's pixels
    TASlation's own surfaces cover (True: left out). The miss that says most where none is found ("not alone" at one
    ratio ends the search: the window is there, twice)."""
    best: Match | None = None
    for ratio in ratios:
        got = _find_at(window, drawn, alpha, screen, covered, float(ratio))
        if got.found:
            return got
        if best is None or (got.share, got.edge_share) > (best.share, best.edge_share):
            best = got
        if got.why == "not alone":
            return got
    return best if best is not None else Match(False, "no window")


def _find_at(window: np.ndarray, drawn: Box, alpha: bool, screen: np.ndarray, covered: np.ndarray | None,
             ratio: float) -> Match:
    started = time.perf_counter()

    def miss(why: str, **facts: Any) -> Match:
        return Match(False, why, ratio=ratio, ms=(time.perf_counter() - started) * 1000, **facts)

    left, top, right, bottom = drawn
    if window is None or right <= left or bottom <= top:
        return miss("no window")
    k_screen, k_window = common(ratio)
    tol, share_min, edge_min = _thresholds(ratio)
    crop = window[top:bottom, left:right]
    opaque = crop[:, :, 3] >= ALPHA_OPAQUE if alpha and crop.shape[2] >= 4 else np.ones(crop.shape[:2], bool)
    t_bgr = _shrunk(np.ascontiguousarray(crop[:, :, :3]), k_window)
    t_ok = _shrunk_mask(opaque, k_window, every=True)
    i_bgr = _shrunk(np.ascontiguousarray(screen[:, :, :3]), k_screen)
    i_ok = (~_shrunk_mask(covered, k_screen, every=False) if covered is not None
            else np.ones(i_bgr.shape[:2], bool))
    th, tw = t_bgr.shape[:2]
    ih, iw = i_bgr.shape[:2]
    if th > ih or tw > iw:
        return miss("larger than the screen")
    n_opaque = int(t_ok.sum())
    if n_opaque < MIN_COMPARED:
        return miss("too few pixels", opaque=n_opaque)
    t_grey, i_grey = _grey(t_bgr), _grey(i_bgr)
    t_edges = _edges(t_grey, t_ok)
    if int(t_edges.sum()) < MIN_EDGES:
        return miss("no edges", opaque=n_opaque, edges=int(t_edges.sum()))
    c = max(1, math.ceil(max(iw, ih) / COARSE_SIDE))
    tc, tc_ok = _blocks(t_grey, t_ok, c)
    ic, ic_ok = _blocks(i_grey, i_ok, c)
    if tc.shape[0] > ic.shape[0] or tc.shape[1] > ic.shape[1] or not tc_ok.any():
        return miss("too few pixels", opaque=n_opaque)
    ssd, overlap = masked_ssd(ic, ic_ok, tc, tc_ok)
    # (a place counts where MIN_COMPARED of the window's pixels may be compared there - whatever share of the window
    # that is: where TASlation's own lettering lies over most of it, the rest is what shows it)
    ssd[overlap < max(1.0, MIN_COMPARED / float(c * c))] = np.inf
    guesses = _minima(ssd, CANDIDATES, NMS_COARSE)
    if not guesses:
        return miss("too few pixels", opaque=n_opaque, coarse=c)
    rng = np.random.default_rng(SEED)
    edge_pts = _points(t_edges, REFINE_EDGES, rng)
    flat_pts = _points(t_ok & ~t_edges, REFINE_FLAT, rng)
    pts = (np.concatenate([edge_pts[0], flat_pts[0]]), np.concatenate([edge_pts[1], flat_pts[1]]))
    refined: list[tuple[float, int, int]] = []
    for gx, gy in guesses:
        u, v, share = _refine(t_bgr, i_bgr, i_ok, (gx * c, gy * c), c, pts, tol)
        refined.append((share, u, v))
    refined.sort(key=lambda r: -r[0])
    u, v = refined[0][1], refined[0][2]
    # the best other place: one beyond the best's own basin (a place a few pixels off is the same place, whose edges
    # along the shift stay equal - the refinement chose among them)
    basin = max(BASIN_PX, 3 * c)
    others = [(pu, pv) for _share, pu, pv in refined[1:] if max(abs(pu - u), abs(pv - v)) > basin]
    share, edge_share, compared, n_edges = _verify(t_bgr, t_ok, t_edges, i_bgr, i_ok, u, v, tol)
    sample_edges = _points(t_edges, VERIFY_EDGES, rng)
    second = max((_edge_share_at(t_bgr, sample_edges, i_bgr, i_ok, pu, pv, tol) for pu, pv in others), default=0.0)
    facts = {"offset": (u, v), "share": share, "edge_share": edge_share, "second": second,
             "lead": edge_share - second, "compared": compared, "edges": n_edges, "opaque": n_opaque, "coarse": c}
    if compared < MIN_COMPARED or n_edges < MIN_EDGES:
        return miss("too few pixels", **facts)
    if share < share_min or edge_share < edge_min:
        return miss("unlike", **facts)
    if edge_share - second < LEAD_MIN:
        return miss("not alone", **facts)
    at = (int(round(u * k_screen)), int(round(v * k_screen)))
    size = (int(round((right - left) * ratio)), int(round((bottom - top) * ratio)))
    return Match(True, "", at, size, ratio, ms=(time.perf_counter() - started) * 1000, **facts)


def ratios_for(screen_size: tuple[int, int], output: Any) -> list[float]:
    """The screen's pixels to the window stream's to try, likeliest first: the same scale (both streams in the
    output's pixels), then a window stream at the logical size, then one at the output's integer scale."""
    factor = screen_size[0] / output.width if output is not None and output.width > 0 else 1.0
    out: list[float] = []
    for r in (1.0, factor, factor / max(1, int(getattr(output, "scale", 1) or 1))):
        if RATIO_RANGE[0] <= r <= RATIO_RANGE[1] and all(abs(r - o) > 1e-3 for o in out):
            out.append(float(r))
    return out


# ------------------------------------------------------------------ TASlation's own surfaces and windows
@dataclass
class _Cover:
    origin: tuple[int, int]  # (logical units of the desktop)
    size: tuple[int, int]
    blocks: np.ndarray | None  # (COVER_BLOCK's blocks, grown by one all round; None: the whole rectangle)
    until: float = math.inf  # (a picture hidden: when it stops covering)


def _cover_blocks(alpha: np.ndarray) -> np.ndarray:
    """The blocks of a picture's alpha that cover the screen (COVER_ALPHA), on a grid one block larger all round and
    grown by one block (its edges' anti-aliasing, a frame's lag)."""
    h, w = alpha.shape[:2]
    b = COVER_BLOCK
    rows, cols = -(-h // b), -(-w // b)
    padded = np.zeros((rows * b, cols * b), bool)
    padded[:h, :w] = alpha >= COVER_ALPHA
    blocks = np.zeros((rows + 2, cols + 2), bool)
    blocks[1:-1, 1:-1] = padded.reshape(rows, b, cols, b).any(axis=(1, 3))
    grown = blocks.copy()
    grown[1:, :] |= blocks[:-1, :]
    grown[:-1, :] |= blocks[1:, :]
    wide = grown.copy()
    wide[:, 1:] |= grown[:, :-1]
    wide[:, :-1] |= grown[:, 1:]
    return wide


class Covers:
    """What of the screen TASlation's own surfaces and windows cover, in the desktop's logical units: each picture on
    show (`put`: the lettering, a side pane - its pixels of COVER_ALPHA or more, in blocks), and TASlation's own windows
    (*extra*: their rectangles, OWN_MARGIN round each, asked OWN_EVERY_S apart at most). Its pixels are left out of
    every match and check. The screen's frames come after the surfaces' (16 to 18 ms measured, more on a busy desktop),
    so a picture covers where it is told before it shows, and where it was COVER_KEEP_S longer: one replaced
    (`put` again), moved (`move`) or hidden (`drop`) still covers as it was for that long, beside the new one. Each
    change is counted (`version`, the end of such a keep too) and its moment kept (`settling`: a check that fails
    then may be of a frame made in the change, `Tracker`). Thread-safe: the layer's thread puts, the screen's reads."""

    def __init__(self, extra: Callable[[], Sequence[Box]] | None = None, clock: Callable[[], float] = time.monotonic):
        self.extra = extra
        self._clock = clock
        self._lock = threading.Lock()
        self._covers: dict[str, _Cover] = {}
        self._own: tuple[float, list[_Cover]] = (-math.inf, [])
        self._version = 0  # (each change of what covers the screen, and each keep ended)
        self._changed = -math.inf  # (the newest change's moment)
        self._kept = 0  # (the names of the covers kept as they were: one each)

    def _keep(self, name: str) -> None:
        """(the lock held) The cover of *name*, if any, kept as it is for COVER_KEEP_S (one hidden already keeps its
        own end) under a name of its own; the change noted."""
        cover = self._covers.pop(name, None)
        if cover is not None:
            self._kept += 1
            until = min(cover.until, self._clock() + COVER_KEEP_S)
            self._covers[f"{name}~{self._kept}"] = _Cover(cover.origin, cover.size, cover.blocks, until)
        self._note()

    def _note(self) -> None:
        """(the lock held) A change of what covers the screen."""
        self._version += 1
        self._changed = self._clock()

    def put(self, name: str, origin: tuple[int, int], alpha: np.ndarray | None = None,
            size: tuple[int, int] | None = None) -> None:
        """The picture *name* on show at *origin*: its alpha (*alpha*: the pixels that cover), else its whole box of
        *size*; the picture it replaces kept a moment (see the class). Called before the picture shows."""
        if alpha is not None:
            h, w = alpha.shape[:2]
            blocks: np.ndarray | None = _cover_blocks(alpha)
            at = (int(origin[0]) - COVER_BLOCK, int(origin[1]) - COVER_BLOCK)
            dims = (w + 2 * COVER_BLOCK, h + 2 * COVER_BLOCK)
        else:
            blocks, at, dims = None, (int(origin[0]), int(origin[1])), tuple(int(s) for s in (size or (0, 0)))
        made = _Cover(at, dims, blocks)  # type: ignore[arg-type]
        with self._lock:
            old = self._covers.get(name)
            if old is not None and old.until == math.inf and old.origin == made.origin and old.size == made.size \
                    and ((old.blocks is None and blocks is None) or (old.blocks is not None and blocks is not None
                                                                     and np.array_equal(old.blocks, blocks))):
                return  # (the very same: nothing changes)
            self._keep(name)
            self._covers[name] = made

    def move(self, name: str, origin: tuple[int, int]) -> None:
        """The picture *name* moved to *origin*, where it was kept a moment (see the class)."""
        with self._lock:
            cover = self._covers.get(name)
            if cover is not None:
                grow = COVER_BLOCK if cover.blocks is not None else 0
                moved = _Cover((int(origin[0]) - grow, int(origin[1]) - grow), cover.size, cover.blocks)
                if moved.origin != cover.origin or cover.until != math.inf:
                    self._keep(name)
                    self._covers[name] = moved

    def drop(self, name: str) -> None:
        """The picture *name* hidden: it covers COVER_KEEP_S longer (see the class)."""
        with self._lock:
            cover = self._covers.get(name)
            if cover is not None and cover.until == math.inf:
                cover.until = self._clock() + COVER_KEEP_S
                self._note()

    def clear(self) -> None:
        with self._lock:
            self._covers.clear()
            self._own = (-math.inf, [])
            self._note()

    def version(self) -> int:
        """A count of the changes of what covers the screen - a picture told, moved, hidden, or kept no longer -: a
        match due again where it changed (`Tracker.step`)."""
        self._sweep(self._clock())
        with self._lock:
            return self._version

    def settling(self, now: float | None = None) -> bool:
        """Whether a change of what covers the screen is less than COVER_KEEP_S old: a screen's frame then may have
        been made in the change (see the class)."""
        now = self._clock() if now is None else now
        with self._lock:
            return now - self._changed < COVER_KEEP_S

    def _sweep(self, now: float) -> None:
        """The covers kept no longer let go (each a change)."""
        with self._lock:
            ended = [n for n, c in self._covers.items() if c.until <= now]
            for name in ended:
                del self._covers[name]
            if ended:
                self._version += 1

    def items(self, own_now: bool = False) -> list[_Cover]:
        """The covers that count now: the pictures on show or kept as they were less than COVER_KEEP_S ago,
        TASlation's windows (asked again where OWN_EVERY_S has passed, or *own_now*)."""
        now = self._clock()
        self._sweep(now)
        with self._lock:
            found = list(self._covers.values())
            at, own = self._own
        if self.extra is not None and (own_now or now - at >= OWN_EVERY_S):
            try:
                rects = list(self.extra())
            except Exception as e:  # noqa: BLE001 - the X server's answer is a help, never a fault of the match
                LOG.debug("TASlation's own windows not read: %s", e)
                rects = []
            fresh = [_Cover((r[0] - OWN_MARGIN, r[1] - OWN_MARGIN),
                            (r[2] - r[0] + 2 * OWN_MARGIN, r[3] - r[1] + 2 * OWN_MARGIN), None)
                     for r in rects if r[2] > r[0] and r[3] > r[1]]
            with self._lock:
                if [(c.origin, c.size) for c in fresh] != [(c.origin, c.size) for c in own]:
                    for cover in own:  # (TASlation's windows moved: where they were kept a moment, as a picture's)
                        self._kept += 1
                        kept = _Cover(cover.origin, cover.size, None, now + COVER_KEEP_S)
                        self._covers[f"own~{self._kept}"] = kept
                        found.append(kept)
                    self._note()
                self._own = (now, fresh)
            own = fresh
        return found + own

    def refresh(self) -> bool:
        """TASlation's own windows asked again now, whenever they were last asked: whether they changed (a check that
        failed is made again then, `Tracker`)."""
        if self.extra is None:
            return False
        before = self.version()
        self.items(own_now=True)
        return self.version() != before

    def mask(self, output: Any, factor: float, shape: tuple[int, int]) -> np.ndarray | None:
        """The screen's pixels covered (True), for a screen's frame of *shape* (rows, columns) showing *output* at
        *factor* pixels to a logical unit; None where nothing covers it."""
        covers = self.items()
        if not covers:
            return None
        out = np.zeros(shape, bool)
        ox, oy = (output.x, output.y) if output is not None else (0, 0)
        for cover in covers:
            x0 = int(math.floor((cover.origin[0] - ox) * factor))
            y0 = int(math.floor((cover.origin[1] - oy) * factor))
            x1 = int(math.ceil((cover.origin[0] + cover.size[0] - ox) * factor))
            y1 = int(math.ceil((cover.origin[1] + cover.size[1] - oy) * factor))
            cx0, cy0, cx1, cy1 = max(0, x0), max(0, y0), min(shape[1], x1), min(shape[0], y1)
            if cx1 <= cx0 or cy1 <= cy0:
                continue
            if cover.blocks is None:
                out[cy0:cy1, cx0:cx1] = True
                continue
            full = np.asarray(Image.fromarray(cover.blocks.astype(np.uint8) * 255).resize(
                (max(1, x1 - x0), max(1, y1 - y0)), Image.Resampling.NEAREST)) > 0
            out[cy0:cy1, cx0:cx1] |= full[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
        return out if out.any() else None

    def hit(self, output: Any, factor: float, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
        """Whether each of the screen's pixels (*xs*, *ys*) is covered."""
        out = np.zeros(xs.shape, bool)
        covers = self.items()
        if not covers:
            return out
        ox, oy = (output.x, output.y) if output is not None else (0, 0)
        lx = ox + (xs + 0.5) / factor
        ly = oy + (ys + 0.5) / factor
        for cover in covers:
            inside = ((lx >= cover.origin[0]) & (lx < cover.origin[0] + cover.size[0])
                      & (ly >= cover.origin[1]) & (ly < cover.origin[1] + cover.size[1]))
            if cover.blocks is not None and inside.any():
                bx = np.clip(((lx[inside] - cover.origin[0]) // COVER_BLOCK).astype(np.int64), 0,
                             cover.blocks.shape[1] - 1)
                by = np.clip(((ly[inside] - cover.origin[1]) // COVER_BLOCK).astype(np.int64), 0,
                             cover.blocks.shape[0] - 1)
                inside[inside] = cover.blocks[by, bx]
            out |= inside
        return out


COVERS = Covers()  # (the program's: the Wayland layer puts its pictures here, the screen's tracker reads them)


# ------------------------------------------------------------------ a place found, and its check
@dataclass
class Place:
    """The window's place found (`Tracker`): *rect*, its drawn part in the desktop's logical units (left, top, right,
    bottom); *output*, the output of the screen shared; *crop*, the drawn part in the window frame's pixels; the
    window frame's size it is of, the screen frame's, the screen's factor (pixels to a logical unit), the match; and
    the check's points (`sample`)."""

    rect: Box
    output: Any
    crop: Box
    frame_size: tuple[int, int]
    screen_size: tuple[int, int]
    factor: float
    match: Match
    xs: np.ndarray = field(repr=False, default_factory=lambda: np.zeros(0, np.int64))
    ys: np.ndarray = field(repr=False, default_factory=lambda: np.zeros(0, np.int64))

    @property
    def scales(self) -> tuple[float, float]:
        return common(self.match.ratio)

    def sample(self, bgra: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """A window frame's sample for the check: at each of the place's points, whether it is an edge and its colour
        (each frame its own, as the page on show has its own edges). Which of them a check compares is chosen when
        it is made (`pick`), among those TASlation's own pictures leave then: a still page sends no new frame when
        its lettering shows (ci/linux-58)."""
        k_window = self.scales[1]
        left, top = self.crop[0], self.crop[1]
        values = _gather(bgra, left, top, self.xs, self.ys, k_window)
        grey = _grey(values)
        right = _grey(_gather(bgra, left, top, self.xs + 1, self.ys, k_window))
        below = _grey(_gather(bgra, left, top, self.xs, self.ys + 1, k_window))
        edge = (np.abs(right - grey) >= EDGE_STEP) | (np.abs(below - grey) >= EDGE_STEP)
        return edge, values

    @staticmethod
    def pick(edge: np.ndarray, free: np.ndarray) -> np.ndarray:
        """The points a check compares (indices into the place's points): edges first (CHECK_EDGES), then others
        (CHECK_FLAT), among the *free* ones."""
        return np.concatenate([np.flatnonzero(edge & free)[:CHECK_EDGES], np.flatnonzero(~edge & free)[:CHECK_FLAT]])

    def screen_pixels(self) -> tuple[np.ndarray, np.ndarray]:
        """The place's points as the screen frame's own pixels (the covers' and the check's)."""
        k_screen = self.scales[0]
        sx, sy = self.screen_points()
        return (np.floor((sx + 0.5) * k_screen).astype(np.int64), np.floor((sy + 0.5) * k_screen).astype(np.int64))

    def screen_points(self) -> tuple[np.ndarray, np.ndarray]:
        """The place's points at the common scale of the screen."""
        u, v = self.match.offset or (0, 0)
        return self.xs + u, self.ys + v


def _place_of(match: Match, window_size: tuple[int, int], drawn: Box, screen_size: tuple[int, int], output: Any,
              ok_common: np.ndarray | None) -> Place:
    """The place of a match found, in the desktop's logical units, with the check's points drawn
    (CHECK_CANDIDATES of the window's opaque pixels at the common scale, one row and column short of its edge)."""
    factor = screen_size[0] / output.width if output is not None and output.width > 0 else 1.0
    ox, oy = (output.x, output.y) if output is not None else (0, 0)
    ax, ay = match.at or (0, 0)
    sw, sh = match.size or (drawn[2] - drawn[0], drawn[3] - drawn[1])
    left, top = ox + ax / factor, oy + ay / factor
    width, height = sw / factor, sh / factor
    rect = (int(round(left)), int(round(top)), int(round(left)) + int(round(width)),
            int(round(top)) + int(round(height)))
    xs = ys = np.zeros(0, np.int64)
    if ok_common is not None and ok_common.size:
        inner = ok_common.copy()
        inner[-1, :] = False
        inner[:, -1] = False
        xs, ys = _points(inner, CHECK_CANDIDATES, np.random.default_rng(SEED))
    return Place(rect, output, drawn, window_size, screen_size, factor, match, xs, ys)


# ------------------------------------------------------------------ the tracker
class Tracker:
    """The window's place on the screen shared, found and kept watched (see the module). Fed by two threads: the
    window stream's (`window_frame`, each frame as it comes, before it is handed on) and the screen stream's
    (`screen_frame` with each frame, `step` after it - the match runs there). Asked by any: `place`, `state`,
    `wait_known`. *window_of* gives the window stream's newest frame (a `frames.Frame`), *alpha_of* whether its
    frames carry an alpha, *output_of* the output a screen frame of a size shows; *listeners* are told of every change
    of the state or the place (the layer's look, at once)."""

    def __init__(self, window_of: Callable[[], Any], alpha_of: Callable[[], bool],
                 output_of: Callable[[tuple[int, int]], Any], covers: Covers | None = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._window_of, self._alpha_of, self._output_of = window_of, alpha_of, output_of
        self.covers = covers if covers is not None else COVERS
        self._clock = clock
        self._cond = threading.Condition()
        self._state = SEARCHING
        self._why = ""
        self._place: Place | None = None
        self._screen: np.ndarray | None = None  # (a copy of the newest screen frame, only while a match is due)
        self._screen_at = -math.inf
        self._window_n = 0  # (window frames taken)
        self._screen_n = 0  # (screen frames taken)
        self._tried: tuple[int, int, int] = (-1, -1, -1)
        self._tried_at = -math.inf
        self._misses = 0
        # (each window frame's sample: its moment, whether each point is an edge, its colours there)
        self._samples: deque[tuple[float, np.ndarray, np.ndarray]] = deque(maxlen=HISTORY)
        # (a copy of a screen frame whose check failed while the covers changed: checked again once they have
        # settled, unless a newer frame is checked first - in memory alone, dropped then)
        self._pending: np.ndarray | None = None
        self._listeners: list[Callable[[], None]] = []
        self.output: Any = None  # (the output the screen shows, as the newest match found it)
        self.last: Match | None = None  # (the newest match's numbers)
        self.matches: list[dict[str, Any]] = []  # (the last matches' numbers and moments, for the tests and a report)
        # (the checks: made, failed - the place lost -, waited - failed while the covers changed -, unjudged - too
        # few points left by the covers -, their times, and the fewest points a check that judged compared)
        self.checks = {"count": 0, "failed": 0, "waited": 0, "unjudged": 0, "ms": 0.0, "most_ms": 0.0,
                       "fewest": None}
        self.transitions: deque[tuple[float, str]] = deque(maxlen=64)
        self.transitions.append((clock(), SEARCHING))

    # ------------------------------------------------------------------ asked by any thread
    def state(self) -> str:
        with self._cond:
            return self._state

    def why(self) -> str:
        with self._cond:
            return self._why

    def place(self) -> Place | None:
        """The place found, None while it is not (searching, lost, not found)."""
        with self._cond:
            return self._place if self._state == FOUND else None

    def wait_known(self, timeout: float) -> str:
        """The state once it is known - FOUND or NOT_FOUND -, waited for up to *timeout* seconds."""
        end = time.monotonic() + max(0.0, timeout)
        with self._cond:
            while self._state in (SEARCHING, LOST):
                left = end - time.monotonic()
                if left <= 0:
                    break
                self._cond.wait(min(left, 0.05))
            return self._state

    def add_listener(self, listener: Callable[[], None]) -> None:
        if listener not in self._listeners:
            self._listeners.append(listener)

    def remove_listener(self, listener: Callable[[], None]) -> None:
        if listener in self._listeners:
            self._listeners.remove(listener)

    def facts(self) -> dict[str, Any]:
        """Numbers alone: the state, why, the newest match's, the checks' counts and times."""
        with self._cond:
            checks = dict(self.checks)
            state, why, last = self._state, self._why, self.last
        if checks["count"]:
            checks["mean_ms"] = round(checks["ms"] / checks["count"], 3)
        return {"state": state, "why": why, "match": last.facts() if last is not None else None, "checks": checks}

    def _tell(self) -> None:
        for listener in tuple(self._listeners):
            try:
                listener()
            except Exception:  # noqa: BLE001 - a listener's fault never stops the watch
                pass

    def _set(self, state: str, why: str = "", place: Place | None = None) -> None:
        """(the lock held) The state, why and the place; the transition noted."""
        changed = state != self._state or place is not self._place
        self._state, self._why, self._place = state, why, place
        if changed:
            self.transitions.append((self._clock(), state))
            self._cond.notify_all()

    # ------------------------------------------------------------------ the window stream's thread
    def window_frame(self, bgra: np.ndarray) -> None:
        """A window frame as it comes (valid during the call alone): a frame of another size or drawn box loses the
        place (a new match); with the place found, its check's sample taken."""
        alpha = bool(self._alpha_of())
        told = False
        with self._cond:
            self._window_n += 1
            place = self._place if self._state == FOUND else None
        if place is None:
            return
        h, w = bgra.shape[:2]
        if (w, h) != place.frame_size or not drawn_holds(bgra, alpha, place.crop):
            with self._cond:
                if self._place is place:
                    self._set(LOST, "the window's size or shape changed")
                    self._samples.clear()
                    self._pending = None
                    told = True
        else:
            edge, values = place.sample(bgra)
            with self._cond:
                if self._place is place:
                    self._add_sample(edge, values)
        if told:
            self._tell()

    def _add_sample(self, edge: np.ndarray, values: np.ndarray) -> None:
        """(the lock held) A window frame's sample kept, unless the newest is the very same."""
        if self._samples:
            _at, last_edge, last_values = self._samples[-1]
            if np.array_equal(last_edge, edge) and np.array_equal(last_values, values):
                self._samples[-1] = (self._clock(), last_edge, last_values)
                return
        self._samples.append((self._clock(), edge, values))

    # ------------------------------------------------------------------ the screen stream's thread
    def screen_frame(self, bgra: np.ndarray) -> None:
        """A screen frame as it comes (valid during the call alone): checked where the place is found (see the
        module) - a check that fails while the covers change is a wait (a copy kept, checked again once they have
        settled, `step`) -; otherwise, or where the check fails, copied for the match `step` makes."""
        started = time.perf_counter()
        lost = False
        with self._cond:
            self._screen_n += 1
            place = self._place if self._state == FOUND else None
        if place is not None:
            verdict, points = self._check(place, bgra)
            if verdict == FAIL and self.covers.refresh():  # (TASlation's own windows moved since they were asked)
                verdict, points = self._check(place, bgra)
            waits = verdict == FAIL and self.covers.settling()
            ms = (time.perf_counter() - started) * 1000
            with self._cond:
                self._count_check(ms, points)
                if verdict != FAIL:
                    if verdict == UNJUDGED:
                        self.checks["unjudged"] += 1
                    self._pending = None  # (a newer frame checked: the one kept goes)
                    return
                if waits:
                    self.checks["waited"] += 1
                    if self._place is place:
                        self._pending = np.array(bgra, copy=True)
                    return
                self.checks["failed"] += 1
                self._pending = None
                if self._place is place:
                    self._set(LOST, "the screen no longer shows the window there")
                    self._samples.clear()
                    lost = True
        with self._cond:
            if self._state != FOUND:
                self._screen = np.array(bgra, copy=True)
                self._screen_at = self._clock()
        if lost:
            self._tell()

    def _count_check(self, ms: float, points: int | None) -> None:
        """(the lock held) A check counted: its time, the points it compared."""
        self.checks["count"] += 1
        self.checks["ms"] += ms
        self.checks["most_ms"] = max(self.checks["most_ms"], ms)
        if points is not None:
            fewest = self.checks["fewest"]
            self.checks["fewest"] = points if fewest is None else min(fewest, points)

    def _check(self, place: Place, bgra: np.ndarray) -> tuple[str, int | None]:
        """The check of a screen frame (see the module) and the fewest points a sample it judged by compared: PASS
        where it shows the window at its place - equal at CHECK_SHARE of the points compared to one of the window's
        last frames -, FAIL where it does not, UNJUDGED where TASlation's own pictures leave fewer than CHECK_MIN of
        the place's points free (nothing of the window seen to go by: the place is kept). The points compared are
        chosen at the check, among those the covers leave then (`Place.pick`): a sample taken before a picture showed
        - a still page sends no frame when its lettering shows - is compared where the picture leaves it."""
        h, w = bgra.shape[:2]
        if (w, h) != place.screen_size or place.xs.size == 0:
            return FAIL, None
        now = self._clock()
        with self._cond:
            samples = [s for i, s in enumerate(self._samples)
                       if i == len(self._samples) - 1 or now - s[0] <= HISTORY_S]
        if not samples:
            return FAIL, None
        k_screen = place.scales[0]
        sx, sy = place.screen_points()
        px, py = place.screen_pixels()
        free = ~self.covers.hit(place.output, place.factor, px, py)
        tol = _thresholds(place.match.ratio)[0]
        least = CHECK_SHARE if abs(place.match.ratio - 1.0) < 1e-6 else SCALED_CHECK_SHARE
        judged: int | None = None
        for _at, edge, values in reversed(samples):
            pick = Place.pick(edge, free)
            if pick.size < CHECK_MIN:
                continue
            got = _gather(bgra, 0, 0, sx[pick], sy[pick], k_screen)
            equal = np.abs(got - values[pick]).max(axis=1) <= tol
            judged = pick.size if judged is None else min(judged, pick.size)
            if float(equal.mean()) >= least:
                return PASS, judged
        return (FAIL if judged is not None else UNJUDGED), judged

    def wants_frame(self) -> bool:
        """Whether a match is due with no screen frame to make it with (the screen's stream made anew gives one)."""
        with self._cond:
            return self._state in (SEARCHING, LOST) and self._screen is None

    def _recheck(self, now: float) -> None:
        """(FOUND) The screen frame kept from a check that failed while the covers changed, checked again once they
        have settled (no newer frame came: it is how the screen looks): passed, the wait is over; failed, the place is
        lost and the frame kept for the match."""
        with self._cond:
            pending, place = self._pending, self._place
        if pending is None or place is None or self.covers.settling(now):
            return
        verdict, points = self._check(place, pending)
        with self._cond:
            if self._pending is not pending or self._place is not place or self._state != FOUND:
                return
            self._pending = None
            self._count_check(0.0, points)
            if verdict != FAIL:
                return
            self.checks["failed"] += 1
            self._set(LOST, "the screen no longer shows the window there")
            self._samples.clear()
            self._screen, self._screen_at = pending, now
        self._tell()

    def step(self) -> Match | None:
        """(the screen stream's thread, after a frame or none) The match due made, with the newest screen frame kept
        and the window stream's newest frame (see the module); its result, None where none was due. Where the place
        is found, a frame kept from a wait checked again (`_recheck`)."""
        now = self._clock()
        with self._cond:
            found = self._state == FOUND
            if found:
                self._screen = None
        if found:
            self._recheck(now)
            with self._cond:
                if self._state == FOUND:
                    return None
        version = self.covers.version()  # (what covers the screen changed: the match is due again)
        with self._cond:
            if self._state == FOUND:
                return None
            screen = self._screen
            if screen is None:
                return None
            if now - self._screen_at > SCREEN_KEPT_S:
                self._screen = None
                return None
            news = (self._window_n, self._screen_n, version)
            if self._state == NOT_FOUND:
                gap = min(MATCH_GAP_MAX_S, MATCH_GAP_S * 2 ** min(self._misses - 1, 6))
                if news == self._tried or now - self._tried_at < gap:
                    return None
            self._tried, self._tried_at = news, now
        frame = self._window_of()
        bgra = getattr(frame, "bgra", None)
        alpha = bool(self._alpha_of())
        drawn = drawn_box(bgra, alpha) if bgra is not None else None
        if bgra is None or drawn is None:
            # (no window frame yet, or nothing of the window drawn in it: nothing to judge - the state stays as it is,
            # the screen's copy kept for the window's first frame; a "not found" here would be said before the share's
            # first window frame has come)
            with self._cond:
                self._why = "no window"
            return None
        sh, sw = screen.shape[:2]
        output = self._output_of((sw, sh))
        self.output = output
        if output is None:
            match = Match(False, "no output of the screen's size")
        else:
            factor = sw / output.width if output.width > 0 else 1.0
            covered = self.covers.mask(output, factor, (sh, sw))
            match = find(bgra, drawn, alpha, screen, covered, ratios_for((sw, sh), output))
        place = None
        if match.found and bgra is not None and drawn is not None:
            k_window = common(match.ratio)[1]
            crop = bgra[drawn[1]:drawn[3], drawn[0]:drawn[2]]
            opaque = (crop[:, :, 3] >= ALPHA_OPAQUE) if alpha and crop.shape[2] >= 4 else np.ones(crop.shape[:2],
                                                                                                    bool)
            place = _place_of(match, (bgra.shape[1], bgra.shape[0]), drawn, (sw, sh), output,
                              _shrunk_mask(opaque, k_window, every=True))
        with self._cond:
            self.last = match
            self.matches.append(dict(match.facts(), t=round(self._clock(), 3)))
            del self.matches[:-16]
            if self._state == FOUND:  # (cannot be: this thread alone finds a place)
                return match
            if place is not None:
                self._misses = 0
                self._screen = None  # (found: nothing of the screen kept)
                self._samples.clear()
                self._pending = None
                self._add_sample(*place.sample(bgra))
                self._set(FOUND, "", place)
            else:
                self._misses += 1
                self._set(NOT_FOUND, match.why)
        if place is not None:
            newest = self._window_of()
            if newest is not None and newest is not frame and getattr(newest, "bgra", None) is not None:
                self.window_frame(newest.bgra)  # (a window frame that came during the match: its sample too)
        self._tell()
        return match

    def reset(self) -> None:
        """Everything let go (the screen's share ended): the place, the copies, the samples."""
        with self._cond:
            self._screen = None
            self._pending = None
            self._samples.clear()
            self._set(SEARCHING, "", None)
        self._tell()
