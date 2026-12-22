# The network here is adapted from manga-ocr-nar-small (https://huggingface.co/muscgab/manga-ocr-nar-small, revision
# 81ff4f3313263d1da349946a9dd20d14e0fb0e66; file manga_ocr_nar_small/model.py), by its authors, under the Apache
# License, Version 2.0: you may not use those parts except in compliance with the License, a copy of which is in
# docs/licenses/Apache-2.0-manga-ocr-nar-small.txt and at http://www.apache.org/licenses/LICENSE-2.0. Unless required
# by applicable law or agreed to in writing, software distributed under the License is distributed on an "AS IS"
# BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# Upstream's encoder is its re-implementation of the MonkeyOCRv2-S encoder (Apache-2.0, see the model's NOTICE.md).
# Changed from the original: the network written as a ggml graph, the patches of the crop alone (no padding, no mask).
# The License covers code only: the WEIGHTS are CC BY-NC-SA 4.0 and are not part of this repository.
"""manga-ocr-nar-small as a ggml graph (`taslation.ocr.nar` is torch's, and says what it reads): one graph a grid of
patches, a crop's own h x w patches and no padding, which its attention's mask keeps out of the reading anyway.

*half*: the weights as half floats and ggml's own attention where the device has it - faster, and rounded: of the
sample set's 1,592 crops 2 read otherwise than on the processor (measured on Vulkan, December 2026)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .lib import Cache, Graph, Library, Unsupported, Weights, attention, parted, product

ENC, ENC_HEADS, ENC_HEAD, ENC_LAYERS = 384, 6, 64, 12
DEC, DEC_HEADS, DEC_HEAD, DEC_LAYERS = 512, 8, 64, 4
SLOTS, FEAT, OUT = 65, 588, 6818
THETA = 10000.0
PARTS = 4  # of a long product (`lib.product`)


def _rms(x: np.ndarray, weight: np.ndarray, eps: float) -> np.ndarray:
    return x / np.sqrt((x * x).mean(-1, keepdims=True) + eps) * weight


def _rotated(x: np.ndarray, cos: np.ndarray, sin: np.ndarray) -> np.ndarray:
    half = cos.shape[-1]
    a, rest = x[..., :half], x[..., half:]
    turned = np.concatenate((-a[..., half // 2:], a[..., :half // 2]), -1)
    return np.concatenate((a * cos + turned * sin, rest), -1)


class Nar:
    """The network on *lib*'s device, its weights from *model_dir*."""

    def __init__(self, lib: Library, model_dir: Path, half: bool = True):
        from safetensors.numpy import load_file

        w = load_file(str(Path(model_dir) / "model.safetensors"))
        eps = json.loads((Path(model_dir) / "config.json").read_text(encoding="utf-8"))["reparam"]["norm_eps"]
        self.lib, self.flash = lib, half
        self.weights = store = Weights(lib)

        def matrix(name: str) -> int:
            return store.add(w[name], half)

        def norm(name: str, default: float = 1e-6) -> tuple[int, float]:
            return store.add(w[name + ".weight"]), float(eps.get(name, default))

        def long(name: str) -> tuple:  # (few outputs or rows for the length of its sums)
            return parted(store, w[name], PARTS, half)

        vit = "encoder.vit."
        patch = vit + "patch_embed.patchifier."
        self.patch = store.add(w[patch + "proj.weight"].reshape(ENC, FEAT), half), store.add(w[patch + "proj.bias"])
        self.patch_norm = norm(patch + "norm", 1e-5)
        self.encoder = []
        for i in range(ENC_LAYERS):
            b = f"{vit}blocks.{i}."
            up = np.concatenate((w[b + "mlp.fc1.weight"], w[b + "mlp.fc3.weight"]), 0)
            self.encoder.append((norm(b + "norm1", 1e-5), matrix(b + "attn.qkv.weight"), matrix(b + "attn.proj.weight"),
                                 norm(b + "norm2", 1e-5), store.add(up, half), long(b + "mlp.fc2.weight")))
        self.encoded = norm(vit + "post_trunk_norm", 1e-5)
        self.bridge = (norm("memory.bridge.0"), matrix("memory.bridge.1.weight"), long("memory.bridge.3.weight"),
                       norm("memory.bridge.4"))
        self.pos = store.add(w["memory.pos.weight"])
        self.states = [norm(f"memory.norms.{i}") for i in range(ENC_LAYERS)]
        self.state_out = matrix("memory.wo.weight")
        self.gamma = [store.add(w["memory.gamma"][j]) for j in range(DEC_LAYERS)]
        self.null = store.add(w["memory.null"])
        depth = w["memory.depth_logits"].astype(np.float64)
        depth = np.exp(depth - depth.max(-1, keepdims=True))
        self.depth = store.add(depth / depth.sum(-1, keepdims=True))
        angles = np.outer(np.arange(SLOTS), 1.0 / THETA ** (np.arange(0, DEC_HEAD // 2, 2) / (DEC_HEAD // 2)))
        angles = np.concatenate((angles, angles), -1)
        cos, sin = np.cos(angles).astype(np.float32), np.sin(angles).astype(np.float32)
        self.turn = store.add(cos[:, None]), store.add(sin[:, None])
        self.decoder = []
        for i in range(DEC_LAYERS):
            b, c = f"blocks.{i}.", f"cond.{i}."
            self.decoder.append({
                **{n: matrix(f"{b}{n}.weight") for n in ("kv", "gate_up")},
                **{n: long(f"{b}{n}.weight") for n in ("qkv", "o1", "q", "o2", "down")},
                **{n: norm(b + n) for n in ("sq", "sk", "cq", "ck")}, **{n: norm(c + n) for n in ("n1", "n2", "n3")},
                **{n: store.add(w[c + n]) for n in ("s1", "s2", "s3")}})
        self.start = store.add(self._first_block(w, eps, cos, sin))
        self.final = norm("final_norms.0")
        self.out = store.add(w["tok.weight"][:OUT], half), store.add(w["bias"])
        self.mib = store.load()
        turns = 1.0 / THETA ** (np.arange(0, ENC_HEAD // 2, 2) / (ENC_HEAD // 2))
        self._table = np.outer(np.arange(325), turns).astype(np.float32)
        self.graphs = Cache(lib, self._build)

    @staticmethod
    def _first_block(w: dict, eps: dict, cos: np.ndarray, sin: np.ndarray) -> np.ndarray:
        """The first decoder block's self-attention over the slots, which no crop changes (`NarNet.prepare`)."""
        s = w["slot_pos"] + w["tok.weight"][OUT]
        x = _rms(s, w["cond.0.n1.weight"], eps.get("cond.0.n1", 1e-6)) @ w["blocks.0.qkv.weight"].T
        q, k, v = (t.reshape(SLOTS, DEC_HEADS, DEC_HEAD).transpose(1, 0, 2) for t in np.split(x, 3, -1))
        q = _rotated(_rms(q, w["blocks.0.sq.weight"], eps.get("blocks.0.sq", 1e-6)), cos, sin)
        k = _rotated(_rms(k, w["blocks.0.sk.weight"], eps.get("blocks.0.sk", 1e-6)), cos, sin)
        weights = q @ k.transpose(0, 2, 1) * DEC_HEAD ** -0.5
        weights = np.exp(weights - weights.max(-1, keepdims=True))
        y = (weights / weights.sum(-1, keepdims=True) @ v).transpose(1, 0, 2).reshape(SLOTS, DEC)
        return s + w["cond.0.s1"] * (y @ w["blocks.0.o1.weight"].T)

    def _attention(self, o, q, k, v, head: int, heads: int, n: int):
        if not self.flash:
            return attention(o, q, k, v, head, heads, n)
        q, k, v = (o.permute(t, 0, 2, 1, 3) for t in (q, k, v))
        return o.reshape_2d(o.flash_attn_ext(q, k, v, None, head ** -0.5, 0.0, 0.0), head * heads, n)

    def _build(self, h: int, w: int) -> Graph:
        try:
            return self._built(h, w)
        except Unsupported:
            if not self.flash:
                raise
            self.flash = False  # (a device without what ggml's own attention needs: the plain one)
            return self._built(h, w)

    def _built(self, h: int, w: int) -> Graph:
        n = h * w
        rows, cols = np.arange(n) // w, np.arange(n) % w
        own = Weights(self.lib, 8)
        angles = np.stack((self._table[rows], self._table[cols]), -1).reshape(n, -1)
        angles = np.concatenate((angles, angles), -1)[:, None]
        cos, sin = own.add(np.cos(angles)), own.add(np.sin(angles))
        steps = (np.pi * 2.0 ** np.arange(8)).astype(np.float32)
        where = [((i + 0.5) / of).astype(np.float32)[:, None] * steps for i, of in ((rows, h), (cols, w))]
        waves = own.add(np.concatenate([fn(t) for t in where for fn in (np.sin, np.cos)], -1))
        own.load()
        g = Graph(self.lib, own)
        o = g.ops

        def norm(x, by):
            return o.mul(o.rms_norm(x, by[1]), by[0])

        def turned(x, head, heads, tokens, half, by, row, token):  # x: a view, its heads *row* and tokens *token* apart
            a, b = (o.view_3d(x, half // 2, heads, tokens, row, token, i * half // 2 * 4) for i in (0, 1))
            whole = o.view_3d(x, half, heads, tokens, row, token, 0)
            y = o.add(o.mul(whole, by[0]), o.mul(o.concat(o.neg(b), a, 0), by[1]))
            return y if half == head else o.concat(y, o.view_3d(x, head - half, heads, tokens, row, token, half * 4), 0)

        x = norm(o.add(o.mul_mat(self.patch[0], g.input((n, FEAT))), self.patch[1]), self.patch_norm)
        states = [x]
        for n1, qkv, proj, n2, up, down in self.encoder:
            y, row, token = o.mul_mat(qkv, norm(x, n1)), ENC_HEAD * 4, 3 * ENC * 4
            q, k, v = (o.view_3d(y, ENC_HEAD, ENC_HEADS, n, row, token, i * ENC * 4) for i in range(3))
            q, k = (turned(t, ENC_HEAD, ENC_HEADS, n, ENC_HEAD, (cos, sin), row, token) for t in (q, k))
            x = o.add(x, o.mul_mat(proj, self._attention(o, q, k, v, ENC_HEAD, ENC_HEADS, n)))
            x = o.add(x, product(o, down, o.swiglu(o.mul_mat(up, norm(x, n2))), n))
            states.append(x)
        b = self.bridge
        base = norm(product(o, b[2], o.gelu_erf(o.mul_mat(b[1], norm(norm(x, self.encoded), b[0]))), n), b[3])
        base = o.add(base, o.mul_mat(self.pos, waves))
        stacked = None
        for by, state in zip(self.states, states[:-1]):
            flat = o.reshape_2d(norm(state, by), ENC * n, 1)
            stacked = flat if stacked is None else o.concat(stacked, flat, 1)
        mixed = o.cont(o.transpose(o.mul_mat(self.depth, o.cont(o.transpose(stacked)))))  # [384 n, 4]
        row, token = DEC_HEAD * 4, 2 * DEC * 4
        x = self.start
        for j, c in enumerate(self.decoder):
            layer = o.view_2d(mixed, ENC, n, ENC * 4, j * ENC * n * 4)
            memory = o.concat(self.null, o.add(base, o.mul(o.mul_mat(self.state_out, layer), self.gamma[j])), 1)
            y = o.mul_mat(c["kv"], memory)
            mk, mv = (o.view_3d(y, DEC_HEAD, DEC_HEADS, n + 2, row, token, i * DEC * 4) for i in (0, 1))
            mk = norm(o.cont(mk), c["ck"])
            if j:
                y = product(o, c["qkv"], norm(x, c["n1"]), SLOTS)
                q, k, v = (o.view_3d(y, DEC_HEAD, DEC_HEADS, SLOTS, row, 3 * DEC * 4, i * DEC * 4) for i in range(3))
                q, k = norm(o.cont(q), c["sq"]), norm(o.cont(k), c["sk"])
                q, k = (turned(t, DEC_HEAD, DEC_HEADS, SLOTS, DEC_HEAD // 2, self.turn, row, DEC * 4) for t in (q, k))
                y = self._attention(o, q, k, v, DEC_HEAD, DEC_HEADS, SLOTS)
                x = o.add(x, o.mul(product(o, c["o1"], y, SLOTS), c["s1"]))
            q = norm(o.reshape_3d(product(o, c["q"], norm(x, c["n2"]), SLOTS), DEC_HEAD, DEC_HEADS, SLOTS), c["cq"])
            y = self._attention(o, q, mk, mv, DEC_HEAD, DEC_HEADS, SLOTS)
            x = o.add(x, o.mul(product(o, c["o2"], y, SLOTS), c["s2"]))
            y = o.swiglu(o.mul_mat(c["gate_up"], norm(x, c["n3"])))
            x = o.add(x, o.mul(product(o, c["down"], y, SLOTS), c["s3"]))
        logits = o.add(o.mul_mat(self.out[0], norm(x, self.final)), self.out[1])
        g.output(o.argmax(logits), (SLOTS,), integer=True)
        return g.finish()

    def read(self, patches: np.ndarray, h: int, w: int) -> np.ndarray:
        """The ids of the 65 slots for the *h* x *w* *patches* [h * w, 588] (`taslation.ocr.nar.preprocess`)."""
        return self.graphs.get(h, w).run(patches)[0]
