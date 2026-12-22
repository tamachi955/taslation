# The network here is adapted from manga-ocr-CPT (https://github.com/muscgab/manga-ocr-CPT, file manga_ocr_cpt/model.py,
# the code of the model manga-ocr-base-CPT-flex), by its authors, under the Apache License, Version 2.0: you may not use
# those parts except in compliance with the License, a copy of which is in docs/licenses/Apache-2.0-manga-ocr-CPT.txt
# and at http://www.apache.org/licenses/LICENSE-2.0. Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either
# express or implied.
# Changed from the original: the network written as ggml graphs, the patches of the crop alone (no padding), `STEPS`
# decoder steps a graph.
# The License covers code only: the WEIGHTS are CC BY-NC-SA 4.0 and are not part of this repository.
"""manga-ocr-base-CPT and manga-ocr-base-CPT-flex as ggml graphs (`taslation.ocr.cpt` is torch's, and says what they
read): the encoder over the crop's own patches with the decoder's first `STEPS` steps, and `STEPS` more steps as often
as the line asks for them, each step feeding the character it chose to the next one on the device: a wait for the
device (which the translation program shares) every `STEPS` characters, not at each. The steps past the end token are
thrown away; what is kept is the same greedy reading, character by character.

The self-attention's keys and values of the characters written lie in weights the graphs write to (a row a character,
those not written yet masked), as do the cross-attention's of the crop. In full precision, as `charspot`."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..cpt_tensors import (D, DEC_LAYERS, ENC_LAYERS, END, EPS, FEAT, HEADS, MAX_NEW, SQUARE, START, VED_MAX_NEW,
                           from_ved, kind_of)
from .lib import Cache, Graph, Library, Weights, attend, attention, parted, product

HEAD = D // HEADS
STEPS = 8  # the decoder's steps a graph
PARTS = 2  # of the products of the crop's tokens (`lib.product`)


class Cpt:
    """The network on *lib*'s device, its weights from *model_dir*: either model (`kind`)."""

    def __init__(self, lib: Library, model_dir: Path):
        from safetensors.numpy import load_file

        w = load_file(str(Path(model_dir) / "model.safetensors"))
        self.lib, self.kind = lib, kind_of(w)
        if self.kind == SQUARE:
            w = from_ved(w)
        self.max_new = VED_MAX_NEW if self.kind == SQUARE else MAX_NEW
        self.slots = -(-(self.max_new + 1) // 64) * 64
        patches = w["enc.pos"].shape[0]  # (the class token's row first)
        self.weights = store = Weights(lib)
        skipped = ("enc.cls", "enc.pos", "dec.type0", "dec.pos")
        # (what the encoder's tokens are multiplied by, 768 x 768: `lib.parted`)
        self.parts = {name: parted(store, w[name + ".weight"], PARTS) for name in
                      [f"enc.{i}.{n}" for i in range(ENC_LAYERS) for n in "qkvo"]
                      + [f"dec.{i}.{n}" for i in range(DEC_LAYERS) for n in ("ck", "cv")]}
        self.w = {name: store.add(value) for name, value in w.items()
                  if name not in skipped and name.removesuffix(".weight") not in self.parts}
        self.first = store.add((w["enc.cls"] + w["enc.pos"][0])[None])
        self.places = store.add(w["dec.pos"][:self.slots] + w["dec.type0"])  # (every token is of type 0)
        self.table = w["enc.pos"][1:]
        live = np.where(np.arange(self.slots) <= np.arange(self.slots)[:, None], 0.0, -np.inf)
        self.live = store.add(live)
        none = np.zeros((self.slots, D), np.float32)
        self.past = [(store.add(none), store.add(none)) for _ in range(DEC_LAYERS)]
        seen = np.zeros(patches * D, np.float32)
        self.seen = [(store.add(seen), store.add(seen)) for _ in range(DEC_LAYERS)]
        self.mib = store.load()
        self.begins, self.goes_on = Cache(lib, self._begin), Cache(lib, self._go_on)

    def _linear(self, o, name: str, x):
        return o.add(o.mul_mat(self.w[name + ".weight"], x), self.w[name + ".bias"])

    def _tokens(self, o, name: str, x, n: int):
        return o.add(product(o, self.parts[name], x, n), self.w[name + ".bias"])

    def _norm(self, o, name: str, x):
        return o.add(o.mul(o.norm(x, EPS), self.w[name + ".weight"]), self.w[name + ".bias"])

    def _steps(self, g: Graph, token, places, crop: list, tokens: int) -> None:
        """`STEPS` greedy steps from *token* on (int32 [1]) at *places* (int32 [`STEPS`]) over the *crop*'s keys and
        values ([head, tokens, heads] and [tokens, head, heads] a layer); the ids are the graph's output."""
        o, s = g.ops, self.slots
        past, ids = list(self.past), None
        for step in range(STEPS):
            place = o.view_1d(places, 1, step * 4)
            x = o.add(o.get_rows(self.w["dec.word"], token), o.get_rows(self.places, place))
            x, live = self._norm(o, "dec.ln", x), o.get_rows(self.live, place)
            for i in range(DEC_LAYERS):
                p = f"dec.{i}."
                keys, values = (o.set_rows(held, self._linear(o, p + n, x), place) for held, n in zip(past[i], "kv"))
                past[i] = keys, values  # (the next step writes to what this one returned: after it)
                q = o.reshape_3d(self._linear(o, p + "q", x), HEAD, HEADS, 1)
                k, v = (o.reshape_3d(t, HEAD, HEADS, s) for t in (keys, values))
                y = self._linear(o, p + "o", attention(o, q, k, v, HEAD, HEADS, 1, live))
                x = self._norm(o, p + "ln1", o.add(y, x))
                q = o.reshape_3d(self._linear(o, p + "cq", x), HEAD, HEADS, 1)
                y = self._linear(o, p + "co", attend(o, q, *crop[i], HEAD, HEADS, 1))
                x = self._norm(o, p + "ln2", o.add(y, x))
                y = self._linear(o, p + "f2", o.gelu_erf(self._linear(o, p + "f1", x)))
                x = self._norm(o, p + "ln3", o.add(y, x))
            x = self._norm(o, "dec.head_ln", o.gelu_erf(self._linear(o, "dec.head", x)))
            token = o.argmax(o.add(o.mul_mat(self.w["dec.word"], x), self.w["dec.out_bias"]))
            ids = token if ids is None else o.concat(ids, token, 0)
        g.output(ids, (STEPS,), integer=True)

    def _begin(self, n: int) -> Graph:
        """The encoder over *n* patches, and the first steps."""
        g = Graph(self.lib)
        o, tokens = g.ops, n + 1
        x = o.add(self._linear(o, "enc.patch", g.input((n, FEAT))), g.input((n, D)))
        x = o.concat(self.first, x, 1)
        for i in range(ENC_LAYERS):
            p = f"enc.{i}."
            y = self._norm(o, p + "ln1", x)
            q, k, v = (o.reshape_3d(self._tokens(o, p + name, y, tokens), HEAD, HEADS, tokens) for name in "qkv")
            x = o.add(x, self._tokens(o, p + "o", attention(o, q, k, v, HEAD, HEADS, tokens), tokens))
            y = o.gelu_erf(self._linear(o, p + "f1", self._norm(o, p + "ln2", x)))
            x = o.add(x, self._linear(o, p + "f2", y))
        x = self._norm(o, "enc.ln", x)
        crop = []
        for i, (keys, values) in enumerate(self.seen):
            k, v = (o.reshape_3d(self._tokens(o, f"dec.{i}.{name}", x, tokens), HEAD, HEADS, tokens)
                    for name in ("ck", "cv"))
            k, v = o.cont(o.permute(k, 0, 2, 1, 3)), o.cont(o.permute(v, 1, 2, 0, 3))
            g.also(o.cpy(k, o.view_1d(keys, tokens * D, 0)))
            g.also(o.cpy(v, o.view_1d(values, tokens * D, 0)))
            crop.append((k, v))
        self._steps(g, g.input((1,), integer=True), g.input((STEPS,), integer=True), crop, tokens)
        return g.finish()

    def _go_on(self, n: int) -> Graph:
        """`STEPS` more steps over the crop of *n* patches that `_begin` read last."""
        g = Graph(self.lib)
        o, tokens = g.ops, n + 1
        crop = [(o.view_3d(k, HEAD, tokens, HEADS, HEAD * 4, HEAD * tokens * 4, 0),
                 o.view_3d(v, tokens, HEAD, HEADS, tokens * 4, HEAD * tokens * 4, 0)) for k, v in self.seen]
        self._steps(g, g.input((1,), integer=True), g.input((STEPS,), integer=True), crop, tokens)
        return g.finish()

    def read(self, patches: np.ndarray, places: np.ndarray | None = None) -> np.ndarray:
        """The ids of the line in the crop of *patches* [n, 768] with the position rows *places* [n, 768] (None: the
        table's own, the square's 14 x 14), its end token last where it has one: `cpt.CptNet.greedy`'s."""
        n = len(patches)
        at = np.arange(STEPS, dtype=np.int32)
        ids = self.begins.get(n).run(patches, self.table[:n] if places is None else places, np.array([START]), at)[0]
        while END not in ids and len(ids) < self.max_new:
            # (the last steps of the longest line may pass its limit: their places are slots that are there)
            more = self.goes_on.get(n).run(ids[-1:], at + len(ids))[0]
            ids = np.concatenate((ids, more))
        ends = np.flatnonzero(ids == END)
        return ids[:ends[0] + 1 if len(ends) else None][:self.max_new]
