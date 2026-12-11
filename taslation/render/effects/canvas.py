"""The canvas the effects are drawn on: its working pixels, their place in em space, and the measures of a shape the
stages share (its signed distance, how far along a direction each of its letters a point lies)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class Canvas:
    """*shape* working pixels, the top left one the working pixel (*left*, *top*), at *ss* working pixels to an
    output pixel and *em* output pixels to the em; *anchor* the em space's origin (output coordinates); *seed* the
    settings' seed; *room* where the filters' decorations - speed tails, a splash's drops - may lie (bool, the
    canvas's shape: the bubble's interior the lettering was fitted to, less the rings round them; None: anywhere)."""

    shape: tuple[int, int]
    left: int
    top: int
    ss: int
    em: float
    anchor: tuple[float, float]
    seed: int
    room: np.ndarray | None = field(default=None, repr=False)
    _uv: tuple[np.ndarray, np.ndarray] | None = field(default=None, repr=False)
    _xy: tuple[np.ndarray, np.ndarray] | None = field(default=None, repr=False)

    @property
    def px(self) -> float:
        """Working pixels to the em."""
        return self.em * self.ss

    def em_of(self, wx: np.ndarray | float, wy: np.ndarray | float) -> tuple[np.ndarray, np.ndarray]:
        """Working coordinates in em space."""
        return ((np.asarray(wx) + 0.5) / self.ss - self.anchor[0]) / self.em, \
            ((np.asarray(wy) + 0.5) / self.ss - self.anchor[1]) / self.em

    def working(self, u: float, v: float) -> tuple[float, float]:
        """An em-space point as working coordinates."""
        return (u * self.em + self.anchor[0]) * self.ss - 0.5, (v * self.em + self.anchor[1]) * self.ss - 0.5

    def xy(self) -> tuple[np.ndarray, np.ndarray]:
        """Each canvas pixel's working coordinates (two 2-D float32 arrays, made once)."""
        if self._xy is None:
            h, w = self.shape
            self._xy = np.meshgrid(np.arange(self.left, self.left + w, dtype=np.float32),
                                   np.arange(self.top, self.top + h, dtype=np.float32))
        return self._xy

    def uv(self) -> tuple[np.ndarray, np.ndarray]:
        """Each canvas pixel's place in em space (two 2-D float32 arrays, made once: float32 holds a point of a
        lettering a few hundred em long to a millionth of an em)."""
        if self._uv is None:
            h, w = self.shape
            us = ((np.arange(self.left, self.left + w, dtype=np.float64) + 0.5) / self.ss - self.anchor[0]) / self.em
            vs = ((np.arange(self.top, self.top + h, dtype=np.float64) + 0.5) / self.ss - self.anchor[1]) / self.em
            self._uv = np.meshgrid(us.astype(np.float32), vs.astype(np.float32))
        return self._uv

    def cropped(self, x0: int, y0: int, x1: int, y1: int) -> "Canvas":
        """The part (x0, y0, x1, y1: canvas pixels, on whole output pixels) of this canvas."""
        room = None if self.room is None else np.ascontiguousarray(self.room[y0:y1, x0:x1])
        return Canvas((y1 - y0, x1 - x0), self.left + x0, self.top + y0, self.ss, self.em, self.anchor, self.seed,
                      room)


def sdf(alpha: np.ndarray) -> np.ndarray:
    """The signed distance of each pixel to the edge of the shape *alpha* (coverage 0..1), in pixels, positive inside:
    Euclidean distance transforms of the shape cut at half coverage, and at the edge itself the coverage's own
    fraction of a pixel (an edge pixel half covered is on the edge)."""
    inside = (alpha >= 0.5).astype(np.uint8)
    d_in = cv2.distanceTransform(inside, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    d_out = cv2.distanceTransform(1 - inside, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    out = np.where(inside > 0, d_in - 0.5, 0.5 - d_out).astype(np.float32)
    edge = (alpha > 0.0) & (alpha < 1.0) & (np.abs(out) <= 0.5)
    out[edge] = alpha[edge] - 0.5
    return out


def grown(dist: np.ndarray, radius: float) -> np.ndarray:
    """The shape of signed distance *dist* grown by *radius* pixels (round corners), as coverage."""
    return np.clip(dist + radius + 0.5, 0.0, 1.0).astype(np.float32)


def progress(alpha: np.ndarray, angle: float, reach: float) -> np.ndarray:
    """How far along the direction *angle* (degrees counter-clockwise as seen) each point lies in its own letter (a
    connected part of the shape *alpha*): 0 where the letter starts, 1 where it ends, measured on the part's box; a
    point outside within *reach* pixels takes the least of the parts round it (where a stroke starts it may grow)."""
    inside = (alpha >= 0.5).astype(np.uint8)
    h, w = inside.shape
    count, labels, stats, _centroids = cv2.connectedComponentsWithStats(inside, connectivity=8)
    dx, dy = math.cos(math.radians(angle)), -math.sin(math.radians(angle))
    x, y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    proj = x * dx + y * dy
    lo = np.zeros(count, np.float32)
    span = np.ones(count, np.float32)
    for k in range(1, count):
        bx, by, bw, bh = stats[k, :4]
        corners = [(bx, by), (bx + bw, by), (bx, by + bh), (bx + bw, by + bh)]
        p = [cx * dx + cy * dy for cx, cy in corners]
        lo[k], span[k] = min(p), max(1.0, max(p) - min(p))
    g = np.clip((proj - lo[labels]) / span[labels], 0.0, 1.0)
    r = max(1, int(math.ceil(reach)))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    spread = 1.0 - cv2.dilate(((1.0 - g) * inside).astype(np.float32), kernel)
    return np.where(inside > 0, g, spread).astype(np.float32)


def shifted(image: np.ndarray, dx: float, dy: float, fill: float = 0.0) -> np.ndarray:
    """*image* moved by (*dx*, *dy*) pixels (bilinear), what comes in from outside *fill*."""
    m = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(image, m, (image.shape[1], image.shape[0]), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=fill)


def blurred(image: np.ndarray, sigma: float) -> np.ndarray:
    """*image* under a Gaussian blur of *sigma* pixels (none under a fifth of a pixel)."""
    if sigma < 0.2:
        return image
    return cv2.GaussianBlur(image, (0, 0), sigmaX=sigma, sigmaY=sigma, borderType=cv2.BORDER_CONSTANT)
