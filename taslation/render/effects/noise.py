"""What the effects make up at random, from the seed alone: an integer hash and smooth noise in em space.

Nothing here uses a global random generator, Python's ``hash`` or the time: every random number is an integer hash
(``lowbias32``, a published 32-bit integer mixer) of the seed, a stream (which effect asks) and an index or a lattice
point, computed in unsigned 32-bit arithmetic that wraps the same on every machine. So the same settings and seed make
the same choices everywhere (the cracks' paths, the noise's lattice values).

Noise is value noise on a lattice in em space - a lattice point every *scale* em, its value hashed, the field between
them interpolated bicubically (OpenCV's ``remap``) - so that it is a function of where a point lies in the lettering,
measured in em, and not of the pixel grid: the lettering drawn at twice the size samples the same field at twice as
many points. The pixels are the same on one machine and one build of the libraries; between machines OpenCV's vector
code may round an interpolation a level apart.
"""

from __future__ import annotations

import cv2
import numpy as np

_M1 = np.uint32(0x7FEB352D)
_M2 = np.uint32(0x846CA68B)
_KX = np.uint32(0x9E3779B1)
_KY = np.uint32(0x85EBCA77)
_KS = np.uint32(0xC2B2AE3D)


def _mix(x: np.ndarray) -> np.ndarray:
    """lowbias32 (an integer mixer whose every output bit depends on every input bit), on uint32 arrays."""
    x = x.astype(np.uint32, copy=True)
    x ^= x >> np.uint32(16)
    x *= _M1
    x ^= x >> np.uint32(15)
    x *= _M2
    x ^= x >> np.uint32(16)
    return x


def hashed(seed: int, stream: int, ix: np.ndarray, iy: np.ndarray | int = 0) -> np.ndarray:
    """The hash of (*seed*, *stream*, *ix*, *iy*) as uint32, element by element (integers wrapped to 32 bits)."""
    with np.errstate(over="ignore"):
        base = _mix(np.array([(seed & 0xFFFFFFFF) ^ ((stream * 0x27D4EB2F) & 0xFFFFFFFF)], dtype=np.uint32))[0]
        ax = np.asarray(ix, dtype=np.int64).astype(np.uint32)
        ay = np.asarray(iy, dtype=np.int64).astype(np.uint32)
        return _mix(_mix(ax * _KX ^ base) ^ (ay * _KY) ^ (base * _KS))


_W = 0xFFFFFFFF


def _mix_one(x: int) -> int:
    """`_mix` of one number, in Python's integers (a scalar asked of numpy costs many times the arithmetic)."""
    x &= _W
    x ^= x >> 16
    x = (x * 0x7FEB352D) & _W
    x ^= x >> 15
    x = (x * 0x846CA68B) & _W
    return x ^ (x >> 16)


def unit(seed: int, stream: int, index: int) -> float:
    """A number in [0, 1) for (*seed*, *stream*, *index*): `hashed`'s, computed for one index alone."""
    base = _mix_one((seed & _W) ^ ((stream * 0x27D4EB2F) & _W))
    return _mix_one(_mix_one(((index & _W) * 0x9E3779B1) ^ base) ^ ((base * 0xC2B2AE3D) & _W)) / 4294967296.0


def units(seed: int, stream: int, count: int) -> np.ndarray:
    """*count* numbers in [0, 1) for (*seed*, *stream*, 0 .. count - 1)."""
    return hashed(seed, stream, np.arange(count)).astype(np.float64) / 4294967296.0


def noise(gx: np.ndarray, gy: np.ndarray, seed: int, stream: int) -> np.ndarray:
    """Value noise in [-1, 1] (roughly) at the lattice coordinates (*gx*, *gy*) (float arrays of one shape: a lattice
    point at every integer), smooth between the points (bicubic), its lattice values hashed from (*seed*, *stream*)."""
    gx = np.atleast_2d(np.asarray(gx, dtype=np.float64))
    gy = np.atleast_2d(np.asarray(gy, dtype=np.float64))
    if gx.size == 0:
        return np.zeros(gx.shape, np.float32)
    x0, y0 = int(np.floor(gx.min())) - 2, int(np.floor(gy.min())) - 2
    x1, y1 = int(np.floor(gx.max())) + 3, int(np.floor(gy.max())) + 3
    if x1 - x0 > 30000 or y1 - y0 > 30000 or max(gx.shape) > 30000:  # (remap's limits; never at the scales allowed)
        return np.zeros(gx.shape, np.float32)
    ix, iy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
    lattice = (hashed(seed, stream, ix, iy).astype(np.float64) / 2147483648.0 - 1.0).astype(np.float32)
    # (remap's maps are float32: taken relative to the lattice's corner they stay small and exact enough)
    out = cv2.remap(lattice, (gx - x0).astype(np.float32), (gy - y0).astype(np.float32), cv2.INTER_CUBIC,
                    borderMode=cv2.BORDER_REPLICATE)
    return np.clip(out, -1.2, 1.2)


def fbm(gx: np.ndarray, gy: np.ndarray, seed: int, stream: int, octaves: int = 2) -> np.ndarray:
    """*octaves* of `noise`, each at twice the frequency and half the amplitude of the one before, scaled back to
    about [-1, 1]."""
    total = np.zeros(np.shape(gx), np.float32)
    amp, norm = 1.0, 0.0
    for k in range(octaves):
        total += amp * noise(np.asarray(gx) * (2 ** k), np.asarray(gy) * (2 ** k), seed, stream * 16 + k)
        norm += amp
        amp *= 0.5
    return total / norm
