# The network here follows transformers' RT-DETR v2 (https://github.com/huggingface/transformers,
# models/rt_detr_v2/modeling_rt_detr_v2.py and models/rt_detr/modeling_rt_detr_resnet.py), Copyright 2025 The
# HuggingFace Inc. team, under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Unless required by
# applicable law or agreed to in writing, software distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# Changed from the original: the backbone and the hybrid encoder written as one ggml graph for one input size, the batch
# norms folded into their convolutions and each pair of parallel convolutions into one.
"""The layout model's backbone and hybrid encoder as a ggml graph (`taslation.detect.layout` runs the whole model with
transformers, and says what it finds): a page unit's 640 x 640 pixels to the three feature maps its decoder looks
at. The decoder stays transformers' own code on the processor (`taslation.detect.layout`), so that the boxes come from
the very code they always did; its deformable sampling, at places the network itself computes, is what ggml has no
operation for. `maps` is where a decoder here would go on from.

In full precision (`helper.PAGE`)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .lib import Cache, Graph, Library, Weights, attention, folded

FILE = "model.safetensors"
SIZE, D, HEADS, EPS = 640, 256, 8, 1e-5
STAGES = (3, 4, 6, 3)  # the backbone's layers (a ResNet-50 with a stem of three convolutions)
SIDES = (SIZE // 8, SIZE // 16, SIZE // 32)
TEMPERATURE = 10000.0
SAID = "the layout model's file does not hold the tensors this graph is of"


def places(side: int) -> np.ndarray:
    """The position rows [side * side, D] of the encoder's attention: sines and cosines of the row, then of the
    column."""
    omega = 1.0 / TEMPERATURE ** (np.arange(D // 4) / (D // 4))
    rows, cols = np.outer(np.repeat(np.arange(side), side), omega), np.outer(np.tile(np.arange(side), side), omega)
    return np.concatenate((np.sin(rows), np.cos(rows), np.sin(cols), np.cos(cols)), 1)


class Layout:
    """The two on *lib*'s device, their weights from *model_dir*."""

    def __init__(self, lib: Library, model_dir: Path):
        from safetensors import safe_open

        w = {}
        with safe_open(str(Path(model_dir) / FILE), "np") as file:
            for name in file.keys():
                if name.startswith(("model.backbone.", "model.encoder.", "model.encoder_input_proj.")):
                    w[name] = file.get_tensor(name)
        self.lib = lib
        self.weights = store = Weights(lib)
        try:
            self._take(w, store)
        except KeyError:
            raise ValueError(SAID) from None
        self.mib = store.load()
        self.graphs = Cache(lib, self._build, 1)

    def _take(self, w: dict[str, np.ndarray], store: Weights) -> None:
        def conv(weight: np.ndarray, bias: np.ndarray) -> tuple[int, int, int]:
            return store.add(weight), store.add(bias.reshape(-1, 1, 1)), weight.shape[-1]

        def backbone(name: str) -> tuple[int, int, int]:
            name = "model.backbone.model." + name
            return conv(*folded(w, name + ".convolution", name + ".normalization"))

        def encoder(name: str) -> tuple[int, int, int]:
            return conv(*folded(w, f"model.encoder.{name}.conv", f"model.encoder.{name}.norm"))

        def both(name: str) -> tuple[int, int, int]:
            """A RepVGG block's 3 x 3 and 1 x 1 convolutions, whose outputs are added, as one of 3 x 3."""
            name = "model.encoder." + name
            (wide, b), (point, c) = (folded(w, f"{name}.conv{i}.conv", f"{name}.conv{i}.norm") for i in (1, 2))
            wide[:, :, 1, 1] += point[:, :, 0, 0]
            return conv(wide, b + c)

        def blocks(name: str) -> tuple:
            return (encoder(name + ".conv1"), encoder(name + ".conv2"),
                    [both(f"{name}.bottlenecks.{i}") for i in range(3)])

        self.stem = [backbone(f"embedder.embedder.{i}") for i in range(3)]
        self.stages = []
        for s, depth in enumerate(STAGES):
            layers = []
            for i in range(depth):
                name = f"encoder.stages.{s}.layers.{i}"
                short = backbone(name + (".shortcut.1" if s else ".shortcut")) if i == 0 else None
                layers.append(([backbone(f"{name}.layer.{j}") for j in range(3)], short))
            self.stages.append(layers)
        proj = "model.encoder_input_proj."
        self.inputs = [conv(*folded(w, f"{proj}{i}.0", f"{proj}{i}.1")) for i in range(3)]
        layer = "model.encoder.encoder.0.layers.0."
        self.w = {name[len(layer):]: store.add(value) for name, value in w.items() if name.startswith(layer)}
        if len(self.w) != 16:
            raise KeyError(layer)
        self.places = store.add(places(SIDES[2]))
        self.lateral = [encoder(f"lateral_convs.{i}") for i in range(2)]
        self.fpn = [blocks(f"fpn_blocks.{i}") for i in range(2)]
        self.downward = [encoder(f"downsample_convs.{i}") for i in range(2)]
        self.pan = [blocks(f"pan_blocks.{i}") for i in range(2)]

    def _build(self) -> Graph:
        g = Graph(self.lib)
        o = g.ops

        def conv(by, x, stride: int = 1):
            pad = by[2] // 2
            return o.add(o.conv_2d_direct(by[0], x, stride, stride, pad, pad, 1, 1), by[1])

        def linear(name: str, x):
            return o.add(o.mul_mat(self.w[name + ".weight"], x), self.w[name + ".bias"])

        def norm(name: str, x):
            return o.add(o.mul(o.norm(x, EPS), self.w[name + ".weight"]), self.w[name + ".bias"])

        def blocks(by, x):
            y = o.silu(conv(by[0], x))
            for one in by[2]:
                y = o.silu(conv(one, y))
            return o.add(y, o.silu(conv(by[1], x)))

        x = g.input((3, SIZE, SIZE))
        for i, by in enumerate(self.stem):
            x = o.relu(conv(by, x, 2 if i == 0 else 1))
        x = o.pool_2d(x, 0, 3, 3, 2, 2, 1.0, 1.0)  # (0: the largest)
        found = []
        for s, layers in enumerate(self.stages):
            for i, (convs, short) in enumerate(layers):
                stride = 2 if s and i == 0 else 1
                y = conv(convs[2], o.relu(conv(convs[1], o.relu(conv(convs[0], x)), stride)))
                if short is not None:
                    x = conv(short, o.pool_2d(x, 1, 2, 2, 2, 2, 0.0, 0.0) if s else x)  # (1: the mean)
                x = o.relu(o.add(y, x))
            if s:
                found.append(conv(self.inputs[s - 1], x))

        side = SIDES[2]
        n, head = side * side, D // HEADS
        t = o.cont(o.transpose(o.reshape_2d(found[2], n, D)))
        placed = o.add(t, self.places)
        q, k, v = (o.reshape_3d(linear(f"self_attn.{name}_proj", src), head, HEADS, n)
                   for name, src in (("q", placed), ("k", placed), ("v", t)))
        t = norm("self_attn_layer_norm", o.add(t, linear("self_attn.out_proj", attention(o, q, k, v, head, HEADS, n))))
        t = norm("final_layer_norm", o.add(t, linear("fc2", o.gelu_erf(linear("fc1", t)))))
        top = o.reshape_3d(o.cont(o.transpose(t)), side, side, D)

        first = o.silu(conv(self.lateral[0], top))
        middle = blocks(self.fpn[0], o.concat(o.upscale(first, 2, 0), found[1], 2))  # (0: the nearest)
        second = o.silu(conv(self.lateral[1], middle))
        fine = blocks(self.fpn[1], o.concat(o.upscale(second, 2, 0), found[0], 2))
        middle = blocks(self.pan[0], o.concat(o.silu(conv(self.downward[0], fine, 2)), second, 2))
        coarse = blocks(self.pan[1], o.concat(o.silu(conv(self.downward[1], middle, 2)), first, 2))
        for tensor, side in zip((fine, middle, coarse), SIDES):
            g.output(tensor, (D, side, side))
        return g.finish()

    def maps(self, rgb: np.ndarray) -> list[np.ndarray]:
        """The encoder's three outputs [D, side, side] for a page unit of `SIZE` x `SIZE` (uint8 [h, w, 3]), fine to
        coarse."""
        if rgb.shape != (SIZE, SIZE, 3):
            raise ValueError("not a page unit of the model's size")
        return self.graphs.get().run(rgb.transpose(2, 0, 1).astype(np.float32) / np.float32(255))

    read = maps
