# The networks here are adapted from manga-ocr-charspot-small 1.0.0
# (https://huggingface.co/muscgab/manga-ocr-charspot-small, revision 72ca29202673880ca9c67b1c02c107535be4472b; file
# manga_ocr_charspot_small/model.py), by its authors, under the Apache License, Version 2.0: you may not use those
# parts except in compliance with the License, a copy of which is in
# docs/licenses/Apache-2.0-manga-ocr-charspot-small.txt and at http://www.apache.org/licenses/LICENSE-2.0. Unless
# required by applicable law or agreed to in writing, software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# Changed from the original: the networks written as ggml graphs, one crop at a time; the sampling inside the boxes and
# the pairs' scores computed with numpy.
# The License covers code only: the WEIGHTS are CC BY-NC-SA 4.0 and are not part of this repository.
"""manga-ocr-charspot-small as ggml graphs (`taslation.ocr.charspot` is torch's, and says what it reads): the dense
network, a graph a grid, and the tail, a graph a number of characters. What lies between and after them is numpy's, as
in the program: `charspot.detect` finds the characters in the dense network's maps, the samples inside each box are
taken here (`sampled`), and `charspot.chain` puts them in order by the pairs' scores (`Charspot._pairs`: some dozen
characters a crop, less than a millisecond).

All of it in full precision, on a device that computes so (`helper.EXACT`): the attention's products reach some 7,600,
and in half floats characters change. Of the sample set's 1,592 crops none read otherwise than on the processor
(measured on Vulkan, December 2026, the tail on the processor)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..charspot import MEAN, STD, chain, detect
from .lib import Cache, Graph, Library, Weights, attention

EPS = 1e-5  # torch's LayerNorm


def sampled(maps: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    """*maps* [channels, h, w] at the four quarter points of each of *boxes* [n, 4] (input pixels, 8 to a cell),
    bilinear, nothing outside the map -> [n, 4 * channels] (torch's ``grid_sample``)."""
    channels, h, w = maps.shape
    qx, qy = np.array([0.25, 0.75, 0.25, 0.75], np.float32), np.array([0.25, 0.25, 0.75, 0.75], np.float32)
    x = (boxes[:, 0:1] + qx * (boxes[:, 2:3] - boxes[:, 0:1])) / 8 - 0.5
    y = (boxes[:, 1:2] + qy * (boxes[:, 3:4] - boxes[:, 1:2])) / 8 - 0.5
    left, top = np.floor(x), np.floor(y)
    out = np.zeros((channels, *x.shape), np.float32)
    for dx in (0, 1):
        for dy in (0, 1):
            cx, cy = (left + dx).astype(np.int64), (top + dy).astype(np.int64)
            weight = (1 - np.abs(x - cx)) * (1 - np.abs(y - cy)) * ((cx >= 0) & (cx < w) & (cy >= 0) & (cy < h))
            out += maps[:, cy.clip(0, h - 1), cx.clip(0, w - 1)] * weight.astype(np.float32)
    return out.transpose(1, 2, 0).reshape(len(boxes), 4 * channels)


class Charspot:
    """The two networks on *lib*'s device, their weights from *model_dir*."""

    def __init__(self, lib: Library, model_dir: Path):
        from safetensors.numpy import load_file

        cfg = json.loads((Path(model_dir) / "config.json").read_text(encoding="utf-8"))
        arch = cfg["arch"]
        w = load_file(str(Path(model_dir) / cfg["weights"]))
        self.lib, self.arch = lib, arch
        self.weights = store = Weights(lib)
        self.w: dict[str, int] = {}
        for name, value in w.items():
            if name in ("dense.mean", "dense.std"):
                continue
            if name.endswith(".bias") and w[name[:-4] + "weight"].ndim == 4:
                value = value.reshape(-1, 1, 1)  # (a convolution's: one a channel)
            self.w[name] = store.add(value)
        self.shape = {name: value.shape for name, value in w.items()}
        self.pc, self.pout = w["tail.pc.weight"], w["tail.pout.weight"][0]
        self.pout_bias = float(w["tail.pout.bias"][0])
        self.mean = np.array(MEAN, np.float32)[:, None, None] * 255
        self.std = np.array(STD, np.float32)[:, None, None] * 255
        self.mib = store.load()
        self.dense, self.tail = Cache(lib, self._dense), Cache(lib, self._tail)

    # ------------------------------------------------------------------ layers
    def _linear(self, o, name: str, x):
        y = o.mul_mat(self.w[name + ".weight"], x)
        bias = self.w.get(name + ".bias")
        return y if bias is None else o.add(y, bias)

    def _norm(self, o, name: str, x):
        return o.add(o.mul(o.norm(x, EPS), self.w[name + ".weight"]), self.w[name + ".bias"])

    def _conv(self, o, name: str, x, stride: int = 1, pad: int = 0):
        shape = self.shape[name + ".weight"]
        depthwise = shape[1] == 1 and shape[0] > 1
        conv = o.conv_2d_dw_direct if depthwise else o.conv_2d_direct
        return o.add(conv(self.w[name + ".weight"], x, stride, stride, pad, pad, 1, 1), self.w[name + ".bias"])

    def _attend(self, o, name: str, t, d: int, heads: int, n: int):
        """Upstream's ``Attn``: attention and an MLP, each after a norm, q and k normed a head."""
        head, row, token = d // heads, d // heads * 4, 3 * d * 4
        y = self._linear(o, name + ".qkv", self._norm(o, name + ".n1", t))
        q, k, v = (o.view_3d(y, head, heads, n, row, token, i * d * 4) for i in range(3))
        q, k = self._norm(o, name + ".qn", o.cont(q)), self._norm(o, name + ".kn", o.cont(k))
        t = o.add(t, self._linear(o, name + ".proj", attention(o, q, k, v, head, heads, n)))
        up = o.gelu_erf(self._linear(o, name + ".fc1", self._norm(o, name + ".n2", t)))
        return o.add(t, self._linear(o, name + ".fc2", up))

    # ------------------------------------------------------------------ the graphs
    def _dense(self, height: int, width: int) -> Graph:
        g = Graph(self.lib)
        o = g.ops

        def conv(name, x, stride=1, pad=0):
            return self._conv(o, "dense." + name, x, stride, pad)

        def corner(x):  # one more row and column of zeros, at the end
            return o.pad(x, 1, 1, 0, 0)

        x = o.relu(conv("bb.stem.c1", g.input((3, height, width)), 2, 1))
        b = o.relu(conv("bb.stem.b2", corner(o.relu(conv("bb.stem.b1", corner(x))))))
        m = o.pool_2d(corner(x), 0, 2, 2, 1, 1, 0.0, 0.0)  # (the largest of 2 x 2)
        x = o.relu(conv("bb.stem.c3", o.relu(conv("bb.stem.c2", o.concat(m, b, 2), 2, 1))))
        h, w, fine = height // 4, width // 4, None
        for stage, blocks in enumerate(self.arch["n"], 1):
            channels = self.arch["c"][stage - 1]
            for i in range(blocks):
                name = f"bb.s{stage}.{i}"
                if stage > 1 and i == 0:  # upstream's ``Down``
                    x = conv(name + ".pw2", o.hardswish(conv(name + ".pw1", conv(name + ".dw", x, 2, 1))))
                    h, w = h // 2, w // 2
                    continue
                y = conv(name + ".dw", x, 1, 1)
                if f"dense.{name}.se.a.weight" in self.w:
                    z = o.reshape_4d(o.mean(o.reshape_2d(y, h * w, channels)), 1, 1, channels, 1)
                    y = o.mul(y, o.hardsigmoid(conv(name + ".se.b", o.relu(conv(name + ".se.a", z)))))
                x = o.add(y, conv(name + ".pw2", o.hardswish(conv(name + ".pw1", y))))
            if stage == 2:
                fine = x
        d, n = self.arch["c"][2], h * w
        for cpe, att in [("cpe", "att")] + [(f"extra.{i}.0", f"extra.{i}.1") for i in range(self.arch["att"] - 1)]:
            x = o.add(x, conv(cpe, x, 1, 1))
            t = o.cont(o.transpose(o.reshape_2d(x, n, d)))
            t = self._attend(o, "dense." + att, t, d, self.arch["heads"], n)
            x = o.reshape_4d(o.cont(o.transpose(t)), w, h, d, 1)
        p = o.add(fine, o.upscale(conv("lat", x), 2, 0))  # (0: the nearest)
        p = o.hardswish(conv("mix_pw", conv("mix_dw", p, 1, 1)))
        maps = o.concat(o.sigmoid(conv("heat", p)), conv("box", p), 2)
        maps = o.concat(o.concat(maps, o.sigmoid(conv("ruby", p)), 2), conv("emb", p), 2)
        g.output(maps, (6 + self.arch["emb"], 2 * h, 2 * w))
        return g.finish()

    def _tail(self, n: int) -> Graph:
        g = Graph(self.lib)
        o, d = g.ops, self.arch["d"]
        e = self._linear(o, "tail.pool", g.input((n, 4 * self.arch["emb"])))
        h = self._linear(o, "tail.inp", o.concat(e, g.input((n, 4)), 0))
        for i in range(self.arch["layers"]):
            h = self._attend(o, f"tail.blocks.{i}", h, d, self.arch["theads"], n)
        logits = self._linear(o, "tail.cls", o.concat(e, h, 0))
        ids = o.argmax(logits)
        classes = self.shape["tail.cls.weight"][0]
        # each character's probability of the class it is read as, a row picked for each
        sure = o.get_rows(o.reshape_3d(o.soft_max_ext(logits, None, 1.0, 0.0), 1, classes, n), o.reshape_2d(ids, 1, n))
        rest = o.concat(self._linear(o, "tail.pa", h), self._linear(o, "tail.pb", h), 0)
        for more in (self._linear(o, "tail.start", h), self._linear(o, "tail.end", h), o.reshape_2d(sure, 1, n)):
            rest = o.concat(rest, more, 0)
        g.output(rest, (n, 2 * d + 3))
        g.output(ids, (n,), integer=True)
        return g.finish()

    # ------------------------------------------------------------------ a crop
    def _pairs(self, a: np.ndarray, b: np.ndarray, geo: np.ndarray) -> np.ndarray:
        """[n, n]: how well character j follows character i."""
        apart = np.concatenate((geo[None, :, :2] - geo[:, None, :2], np.log(geo[None, :, 2:] / geo[:, None, 2:])), -1)
        return np.maximum(a[:, None] + b[None] + apart @ self.pc.T, 0) @ self.pout + self.pout_bias

    def maps(self, pixels: np.ndarray) -> np.ndarray:
        """The dense network's maps for *pixels* [3, h, w], 0..255: heat, box (4), furigana, embedding, a cell of 8
        pixels each."""
        return self.dense.get(*pixels.shape[1:]).run((pixels.astype(np.float32) - self.mean) / self.std)[0]

    def read(self, pixels: np.ndarray) -> tuple[np.ndarray, ...]:
        """The characters of *pixels* (uint8 [3, h, w], `taslation.ocr.charspot.preprocess`) in reading order: their
        boxes [n, 4] (input pixels), heat, classifier's probability and class ids; n is 0 where there is none."""
        maps = self.maps(pixels)
        found = detect(maps[:1], maps[1:5], maps[5:6])
        if found is None:
            return np.zeros((0, 4), np.float32), np.zeros(0, np.float32), np.zeros(0, np.float32), np.zeros(0, np.int32)
        boxes, scores, geo = found
        d = self.arch["d"]
        rest, ids = self.tail.get(len(boxes)).run(sampled(maps[6:], boxes), geo)
        order = chain(self._pairs(rest[:, :d], rest[:, d:2 * d], geo), rest[:, 2 * d], rest[:, 2 * d + 1])
        return boxes[order], scores[order].astype(np.float32), rest[order, 2 * d + 2], ids[order]
