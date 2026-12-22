# The network here follows transformers' RT-DETR v2 (https://github.com/huggingface/transformers,
# models/rt_detr_v2/modeling_rt_detr_v2.py and models/rt_detr/modeling_rt_detr_resnet.py), Copyright 2025 The
# HuggingFace Inc. team, under the Apache License, Version 2.0 (docs/licenses/Apache-2.0-transformers.txt). Unless
# required by applicable law or agreed to in writing, software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# Changed from the original: the network written as one ggml graph for one input size, the batch norms folded into their
# convolutions and each pair of parallel convolutions into one, the bilinear sampling written out as the four cells
# round each point.
"""The layout model as a ggml graph (`taslation.detect.layout` runs it with transformers, and says what it finds): a
page unit's 640 x 640 pixels to its queries' scores and boxes, in one pass without a way back to the processor.

The decoder's deformable attention looks at four places on each feature map for each query and head, places the
network computes on the way. ggml has no operation for it: each place's four cells round it are told by `floor`, turned
into row numbers and fetched as rows (`_sampled`), a cell outside the map with the weight 0. The queries come in the
order the device found the encoder's surest cells in, not by their score; which they are is the same.

In full precision (`helper.PAGE`)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .lib import I32, Cache, Graph, Library, Weights, attention, folded, parted, product

FILE = "model.safetensors"
SIZE, D, HEADS, EPS = 640, 256, 8, 1e-5
STAGES = (3, 4, 6, 3)  # the backbone's layers (a ResNet-50 with a stem of three convolutions)
SIDES = (SIZE // 8, SIZE // 16, SIZE // 32)
TEMPERATURE = 10000.0
CELLS = sum(side * side for side in SIDES)  # 8,400: the three maps' cells, one after another, fine to coarse
QUERIES, LAYERS, POINTS, CLASSES = 300, 6, 4, 3
PARTS = 4  # of a long product (`lib.product`)
WHOLE, MAPS = "whole", "maps"
SAID = "the layout model's file does not hold the tensors this graph is of"


def places(side: int) -> np.ndarray:
    """The position rows [side * side, D] of the encoder's attention: sines and cosines of the row, then of the
    column."""
    omega = 1.0 / TEMPERATURE ** (np.arange(D // 4) / (D // 4))
    rows, cols = np.outer(np.repeat(np.arange(side), side), omega), np.outer(np.tile(np.arange(side), side), omega)
    return np.concatenate((np.sin(rows), np.cos(rows), np.sin(cols), np.cos(cols)), 1)


def anchors() -> tuple[np.ndarray, np.ndarray]:
    """Each cell's box before the network moves it [`CELLS`, 4] (the logits of its middle and of a size that doubles
    from map to map; the largest float where a side is within a hundredth of the edge), and whether it counts
    [`CELLS`, 1]: transformers' ``generate_anchors``, in float32 as it computes them."""
    out = []
    for level, side in enumerate(SIDES):
        middle = (np.arange(side, dtype=np.float32) + np.float32(0.5)) / np.float32(side)
        x, y = np.tile(middle, side), np.repeat(middle, side)
        size = np.full_like(x, np.float32(0.05) * np.float32(2 ** level))
        out.append(np.stack((x, y, size, size), 1))
    boxes = np.concatenate(out)
    counts = ((boxes > np.float32(0.01)) & (boxes < np.float32(0.99))).all(1, keepdims=True)
    return np.where(counts, np.log(boxes / (1 - boxes)), np.finfo(np.float32).max).astype(np.float32), counts


class Layout:
    """The network on *lib*'s device, its weights from *model_dir*."""

    def __init__(self, lib: Library, model_dir: Path):
        from safetensors import safe_open

        w = {}
        with safe_open(str(Path(model_dir) / FILE), "np") as file:
            for name in file.keys():
                if not name.endswith("num_batches_tracked"):
                    w[name] = file.get_tensor(name)
        self.lib = lib
        self.weights = store = Weights(lib)
        try:
            self._take(w, store)
        except KeyError:
            raise ValueError(SAID) from None
        self.mib = store.load()
        self.graphs = Cache(lib, self._build, 3)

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

        self.sources = [conv(*folded(w, f"model.decoder_input_proj.{i}.0", f"model.decoder_input_proj.{i}.1"))
                        for i in range(3)]
        heads = [f"model.{name}." for name in ("enc_output", "enc_score_head", "enc_bbox_head", "decoder.layers",
                                               "decoder.query_pos_head", "decoder.bbox_embed", "decoder.class_embed")]
        def cells(name: str) -> bool:
            return "value_proj" in name or "enc_output" in name

        self.d = {}
        for name, value in w.items():
            if name.startswith(tuple(heads)):
                # (the queries', few rows of few outputs: `product`; not what every cell goes through)
                long = value.shape[:1] == (D,) and value.ndim == 2 and not value.shape[1] % D and not cells(name)
                self.d[name[6:]] = parted(store, value, PARTS) if long else store.add(value)
        boxes, counts = anchors()
        self.anchors, self.counts = store.add(boxes), store.add(counts)
        sides = np.repeat(np.array(SIDES), POINTS)
        starts = np.repeat(np.cumsum([0] + [side * side for side in SIDES[:2]]), POINTS)
        self.sides, self.starts, self.edges = store.add(sides), store.add(starts), store.add(sides - 0.5)

    # ------------------------------------------------------------------ the decoder
    def _linear(self, o, name: str, x, n: int = QUERIES):
        """*x* of *n* rows through the layer *name*."""
        by = self.d[name + ".weight"]
        y = product(o, by, x, n) if isinstance(by, tuple) else o.mul_mat(by, x)
        return o.add(y, self.d[name + ".bias"])

    def _norm(self, o, name: str, x):
        return o.add(o.mul(o.norm(x, EPS), self.d[name + ".weight"]), self.d[name + ".bias"])

    def _head(self, o, name: str, x, layers: int):
        """Upstream's ``MLPPredictionHead``."""
        for i in range(layers - 1):
            x = o.relu(self._linear(o, f"{name}.layers.{i}", x))
        return self._linear(o, f"{name}.layers.{layers - 1}", x)

    def _sampled(self, o, name: str, x, memory, box):
        """Upstream's deformable attention of the queries *x* [D, `QUERIES`] with their boxes *box* [4, `QUERIES`]
        (middle and size, 0..1) over the three maps' cells *memory* [D, `CELLS`]."""
        n, head, points = QUERIES, D // HEADS, len(SIDES) * POINTS
        value = o.reshape_3d(self._linear(o, name + ".value_proj", memory, CELLS), head, HEADS, CELLS)
        value = o.cont(o.permute(value, 0, 2, 1, 3))  # [head, CELLS, HEADS]
        shares = o.reshape_3d(self._linear(o, name + ".attention_weights", x), points, HEADS, n)
        shares = o.cont(o.permute(o.soft_max_ext(shares, None, 1.0, 0.0), 0, 2, 1, 3))  # [points, n, HEADS]
        # the places, x and then y [points, n, HEADS, 2], in cells of the point's map
        moved = o.reshape_4d(self._linear(o, name + ".sampling_offsets", x), 2, points, HEADS, n)
        moved = o.cont(o.permute(moved, 3, 0, 2, 1))
        by_side = o.cont(o.transpose(box))  # [n, 4]
        middle, size = (o.view_4d(by_side, 1, n, 1, 2, 4, 4 * n, 4 * n, i * 2 * n * 4) for i in (0, 1))
        at = o.add(o.scale(o.mul(moved, size), 0.5 / POINTS), middle)
        at = o.scale_bias(o.mul(at, self.sides), 1.0, -0.5)
        first = o.floor(at)
        past = o.add(at, o.neg(first))
        cells = []
        for cell, near in ((first, o.scale_bias(past, -1.0, 1.0)), (o.scale_bias(first, 1.0, 1.0), past)):
            inside = o.mul(o.step(o.scale_bias(cell, 1.0, 0.5)), o.step(o.add(o.neg(cell), self.edges)))
            cell, near = o.mul(cell, inside), o.mul(near, inside)
            plane = points * n * HEADS * 4
            cells.append([[o.view_3d(t, points, n, HEADS, points * 4, points * n * 4, axis * plane)
                           for t in (cell, near)] for axis in (0, 1)])
        rows = weights = None
        for down in cells:
            for across in cells:
                (cx, nx), (cy, ny) = across[0], down[1]
                row = o.add(o.add(o.mul(cy, self.sides), cx), self.starts)
                weight = o.mul(o.mul(nx, ny), shares)
                rows = row if rows is None else o.concat(rows, row, 0)
                weights = weight if weights is None else o.concat(weights, weight, 0)
        count = 4 * points
        found = o.get_rows(value, o.cast(o.reshape_2d(rows, count * n, HEADS), I32))  # [head, count * n, HEADS]
        found = o.cont(o.permute(o.reshape_3d(found, head, count, n * HEADS), 1, 0, 2, 3))
        y = o.reshape_3d(o.mul_mat(found, o.reshape_3d(weights, count, 1, n * HEADS)), head, n, HEADS)
        return self._linear(o, name + ".output_proj", o.cont_2d(o.permute(y, 0, 2, 1, 3), D, n))

    def _decoded(self, o, maps: list) -> tuple:
        """The queries' class scores [CLASSES, `QUERIES`] (0..1) and boxes [4, `QUERIES`] from the encoder's *maps*."""
        n, head, memory = QUERIES, D // HEADS, None
        for tensor, by, side in zip(maps, self.sources, SIDES):
            flat = o.reshape_2d(o.add(o.conv_2d_direct(by[0], tensor, 1, 1, 0, 0, 1, 1), by[1]), side * side, D)
            flat = o.cont(o.transpose(flat))
            memory = flat if memory is None else o.concat(memory, flat, 1)
        looked = self._norm(o, "enc_output.1", self._linear(o, "enc_output.0", o.mul(memory, self.counts), CELLS))
        scores = self._linear(o, "enc_score_head", looked)
        best = o.get_rows(o.reshape_3d(scores, 1, CLASSES, CELLS), o.reshape_2d(o.argmax(scores), 1, CELLS))
        chosen = o.top_k(o.reshape_1d(best, CELLS), n)
        x = o.get_rows(looked, chosen)
        box = o.sigmoid(o.add(self._head(o, "enc_bbox_head", x, 3), o.get_rows(self.anchors, chosen)))
        for i in range(LAYERS):
            p = f"decoder.layers.{i}."
            place = self._head(o, "decoder.query_pos_head", box, 2)
            placed = o.add(x, place)
            q, k, v = (o.reshape_3d(self._linear(o, f"{p}self_attn.{part}_proj", src), head, HEADS, n)
                       for part, src in (("q", placed), ("k", placed), ("v", x)))
            y = self._linear(o, p + "self_attn.out_proj", attention(o, q, k, v, head, HEADS, n))
            x = self._norm(o, p + "self_attn_layer_norm", o.add(x, y))
            y = self._sampled(o, p + "encoder_attn", o.add(x, place), memory, box)
            x = self._norm(o, p + "encoder_attn_layer_norm", o.add(x, y))
            y = self._linear(o, p + "fc2", o.relu(self._linear(o, p + "fc1", x)))
            x = self._norm(o, p + "final_layer_norm", o.add(x, y))
            # (a box's logits again, no nearer to 0 and 1 than transformers' ``inverse_sigmoid`` lets them)
            before = o.log(o.div(o.clamp(box, 1e-5, 1.0), o.clamp(o.scale_bias(box, -1.0, 1.0), 1e-5, 1.0)))
            box = o.sigmoid(o.add(self._head(o, f"decoder.bbox_embed.{i}", x, 3), before))
        return o.sigmoid(self._linear(o, f"decoder.class_embed.{LAYERS - 1}", x)), box

    # ------------------------------------------------------------------ the whole
    def _build(self, part: str | int) -> Graph:
        """The graph of *part*: `WHOLE`, `MAPS` (up to the encoder's outputs) or a number of the backbone's stages on
        a white page that lies on the device, whose outcome is one number (`wake`)."""
        own = None
        if part not in (WHOLE, MAPS):
            own = Weights(self.lib, 4)
            white = own.add(np.ones((3, SIZE, SIZE)))
            own.load()
        g = Graph(self.lib, own)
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

        x = white if own is not None else g.input((3, SIZE, SIZE))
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
            if s + 1 == part:
                side = SIZE // 4 // 2 ** s
                g.output(o.mean(o.reshape_1d(x, side * side * 256 * 2 ** s)), (1,))
                return g.finish()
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
        if part == WHOLE:
            scores, box = self._decoded(o, [fine, middle, coarse])
            g.output(scores, (QUERIES, CLASSES))
            g.output(box, (QUERIES, 4))
            return g.finish()
        for tensor, side in zip((fine, middle, coarse), SIDES):
            g.output(tensor, (D, side, side))
        return g.finish()

    def _run(self, part: str, rgb: np.ndarray) -> list[np.ndarray]:
        if rgb.shape != (SIZE, SIZE, 3):
            raise ValueError("not a page unit of the model's size")
        return self.graphs.get(part).run(rgb.transpose(2, 0, 1).astype(np.float32) / np.float32(255))

    def maps(self, rgb: np.ndarray) -> list[np.ndarray]:
        """The encoder's three outputs [D, side, side] for a page unit of `SIZE` x `SIZE` (uint8 [h, w, 3]), fine to
        coarse (the tests')."""
        return self._run(MAPS, rgb)

    def read(self, rgb: np.ndarray) -> list[np.ndarray]:
        """Each query's class scores [`QUERIES`, 3] (0..1; the classes the model's own) and box [`QUERIES`, 4]
        (middle, width and height, 0..1 of the page unit), for a page unit of `SIZE` x `SIZE` (uint8 [h, w, 3])."""
        return self._run(WHOLE, rgb)

    def wake(self, stages: int) -> None:
        """Work for the device that keeps it ready (`gpuwake`): the backbone's first *stages* (1 to 4) on a white page,
        nothing sent there and next to nothing back."""
        if stages not in range(1, len(STAGES) + 1):
            raise ValueError("no such part of the backbone")
        self.graphs.get(stages).run()
