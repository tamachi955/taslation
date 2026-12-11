"""The lines of a drawing, found in a grey picture: round 3 of the developer measurement of the translation file's
layers (`tools/layer_bench_r3.py`), its line finder moved here unchanged, with round 2's thinning
(`tools/layer_bench_r2.py`).

* `tophat`: how much darker (lighter on a dark ground) each pixel is than the ground closed over a line's width;
* `tile_dark`: the same against a screentone's own tile (`tone.tile_predict`): on a tone a line is what is darker
  than the tile there, and the tone's dots are no line;
* `find_lines`: the pieces that reach `LINE_LO` levels of that darkness joined to a core of `LINE_HI`
  (`hysteresis`), kept where their skeleton (`thin`, Zhang-Suen) is `LINE_LEAST` px long or more.

On the measurement's planted line art the finder kept 80 to 93 % of the true lines' skeleton (round 1's: 29 to 52 %).
The program uses it for the lines its erase drew again inside a hole on a tone, which an erase layer carries over
the tile (`layerdraw.tone_lines`)."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from . import tone

LINE_HI, LINE_LO = 45.0, 25.0  # grey levels of darkness: a line's core, and how far its piece reaches
LINE_LEAST = 4.0  # px of skeleton a piece needs (at 1.0)


def thin(b: np.ndarray) -> np.ndarray:
    """Zhang-Suen thinning of the binary *b*."""
    img = np.pad(b.astype(np.uint8), 1)
    while True:
        changed = False
        for step in (0, 1):
            p = np.pad(img, 1)
            n = [p[:-2, 1:-1], p[:-2, 2:], p[1:-1, 2:], p[2:, 2:], p[2:, 1:-1], p[2:, :-2], p[1:-1, :-2], p[:-2, :-2]]
            nb = sum(x.astype(np.int32) for x in n)
            seq = n + [n[0]]
            a = sum(((seq[i] == 0) & (seq[i + 1] == 1)).astype(np.int32) for i in range(8))
            if step == 0:
                c = (n[0] * n[2] * n[4] == 0) & (n[2] * n[4] * n[6] == 0)
            else:
                c = (n[0] * n[2] * n[6] == 0) & (n[0] * n[4] * n[6] == 0)
            rm = (img == 1) & (nb >= 2) & (nb <= 6) & (a == 1) & c
            if rm.any():
                img[rm] = 0
                changed = True
        if not changed:
            return img[1:-1, 1:-1].astype(bool)


def tophat(g: np.ndarray, dark_ground: bool, s: float, r: float = 3.5) -> np.ndarray:
    """How much darker (lighter on a dark ground) each pixel is than the ground closed over a line's width: the
    grey closed (opened) by a disc of 2 *r* + 1 px at 1.0 (scaled), less the grey."""
    k = 2 * max(2, int(round(r * s))) + 1
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    g = g.astype(np.float32)
    if dark_ground:
        return np.maximum(g - cv2.morphologyEx(g, cv2.MORPH_OPEN, disc), 0)
    return np.maximum(cv2.morphologyEx(g, cv2.MORPH_CLOSE, disc) - g, 0)


def find_lines(g: np.ndarray, dark_ground: bool, s: float, d: np.ndarray | None = None
               ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The lines of grey *g*: (darkness, the pieces' pixels, their skeleton). A piece is what reaches `LINE_LO` levels
    joined to a core of `LINE_HI` (hysteresis; both times the scale below 1.0, where a line of one pixel keeps that
    share of its darkness), kept when its skeleton is `LINE_LEAST` px long or more (scaled). *d*: the darkness, where
    the caller has it (`tile_dark` on a tone; else `tophat`)."""
    if d is None:
        d = tophat(g, dark_ground, s)
    weak = (d >= LINE_LO * min(1.0, s)).astype(np.uint8)
    n, lab = cv2.connectedComponents(weak, connectivity=8)
    if n <= 1:
        z = np.zeros(g.shape, bool)
        return d, z, z
    core = np.zeros(n, bool)
    core[np.unique(lab[d >= LINE_HI * min(1.0, s)])] = True
    core[0] = False
    keep = core[lab]
    skel = thin(keep)
    length = np.bincount(lab[skel], minlength=n)
    ok = length >= LINE_LEAST * max(s, 1.0)
    ok[0] = False
    keep = ok[lab] & keep
    return d, keep, skel & keep


def tile_dark(g: np.ndarray, fit: tuple[Any, ...], dark_ground: bool) -> np.ndarray:
    """The darkness of grey *g* against a tile's own prediction (*fit*: tile, lattice, centre, gain, offset as
    `tone.tile_refit` gives them, in *g*'s pixels): on a tone a line is what is darker than the tile there, and the
    tone's dots are no line."""
    tl, v, c, gain, off = fit[:5]
    hh, ww = g.shape
    ys, xs = np.mgrid[0:hh, 0:ww]
    pred = (gain * tone.tile_predict(tl, v, c, xs.ravel(), ys.ravel()) + off).reshape(hh, ww).astype(np.float32)
    return np.maximum(g - pred, 0) if dark_ground else np.maximum(pred - g, 0)


def hysteresis(d: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """Where *d* reaches *lo*, in pieces (8-connected) that reach *hi* somewhere."""
    n, lab = cv2.connectedComponents((d >= lo).astype(np.uint8), connectivity=8)
    core = np.zeros(n, bool)
    core[np.unique(lab[d >= hi])] = True
    core[0] = False
    return core[lab]


__all__ = ["LINE_HI", "LINE_LEAST", "LINE_LO", "find_lines", "hysteresis", "thin", "tile_dark", "tophat"]
