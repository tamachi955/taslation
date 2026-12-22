"""LaMa, the inpainting network, as a ggml graph (`taslation.render.lama` is torch's, and says whose it is and what it
computes): one graph a window size, `KEPT` of them.

Written from the same structure and the checkpoint's own tensor names. What differs is how, not what:

* a layer's local and global channels lie in one tensor, the local ones first: the two convolutions into the local
  branch are one over both, and so are the reflected edges;
* the Fourier units' real FFT along both axes is a product with constant matrices of cosines and sines (`Waves`: a
  window's features are at most some hundred cells a side), the real and the imaginary part side by side, and the
  inverse alike, the mirrored half of each row counted twice;
* the batch norms are folded into the convolutions before them.

In full precision (`helper.PAGE`): the spectra reach far past what a half float holds to a byte of the picture."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .lib import Cache, Graph, Library, Weights, affine, folded

FILE = "lama-manga.safetensors"  # (`config.LAMA_MODEL`'s)
BASE, DOWN, BLOCKS, MOD = 64, 3, 18, 8
WIDTH = BASE * 2 ** DOWN  # 512: a residual block's channels ...
LOCAL = WIDTH // 4  # ... 128 of them the local branch's
HALF = (WIDTH - LOCAL) // 2  # 192: the spectral branch between its two 1 x 1 convolutions
KEPT = 4  # window sizes


class Waves:
    """The real Fourier transform of rows of *h* x *w* cells as matrices, float32 rounded from float64 (ortho norm).

    A row's transform is `along`: [w] -> its *f* = w // 2 + 1 real parts and then the imaginary ones; a column's,
    `down`: [real parts, imaginary parts] -> the same; `up` and `back` are their inverses. `back` reads a row as torch's
    irfft does: the bins that a real row mirrors count twice, the first and (for an even *w*) the last once, their
    imaginary parts for nothing."""

    def __init__(self, h: int, w: int):
        self.f = f = w // 2 + 1
        turn = 2 * np.pi / w * np.outer(np.arange(f), np.arange(w)) % (2 * np.pi)
        self.along = np.concatenate((np.cos(turn), -np.sin(turn))) / np.sqrt(w)
        twice = np.full(f, 2.0)
        twice[0] = 1
        if w % 2 == 0:
            twice[-1] = 1
        self.back = np.concatenate((np.cos(turn.T) * twice, -np.sin(turn.T) * twice), 1) / np.sqrt(w)
        turn = 2 * np.pi / h * np.outer(np.arange(h), np.arange(h)) % (2 * np.pi)
        c, s = np.cos(turn) / np.sqrt(h), np.sin(turn) / np.sqrt(h)
        self.down, self.up = np.block([[c, s], [-s, c]]), np.block([[c, -s], [s, c]])


def reflected(n: int, pad: int) -> np.ndarray:
    """The rows 0..*n* - 1 with *pad* more at each end, mirrored at the edge row."""
    return np.pad(np.arange(n), pad, mode="reflect").astype(np.int32)


class Lama:
    """The network on *lib*'s device, its weights from *model_dir*."""

    def __init__(self, lib: Library, model_dir: Path):
        from safetensors.numpy import load_file

        w = load_file(str(Path(model_dir) / FILE))
        self.lib = lib
        self.weights = store = Weights(lib)

        def conv(weight: np.ndarray, bias: np.ndarray) -> tuple[int, int]:
            return store.add(weight), store.add(bias.reshape(-1, 1, 1))

        def ffc(name: str) -> dict[str, tuple[int, int]]:
            """A residual block's half: [local, global] -> local, local -> global, and the spectral branch."""
            scale, shift = affine(w, name + ".bn_l")
            both = np.concatenate((w[name + ".ffc.convl2l.weight"], w[name + ".ffc.convg2l.weight"]), 1)
            to_local = conv(both * scale.reshape(-1, 1, 1, 1), shift)
            # (the global branch's norm is of a sum: its scale in both terms, its shift in one)
            scale, shift = affine(w, name + ".bn_g")
            to_global = conv(w[name + ".ffc.convl2g.weight"] * scale.reshape(-1, 1, 1, 1), shift)
            g = name + ".ffc.convg2g."
            inner, bias = folded(w, g + "fu.conv_layer", g + "fu.bn")
            return {"local": to_local, "global": to_global, "in": conv(*folded(w, g + "conv1.0", g + "conv1.1")),
                    "unit": (store.add(inner[:, :, 0, 0]), store.add(bias)),
                    "out": store.add(w[g + "conv2.weight"] * scale.reshape(-1, 1, 1, 1))}

        self.stem = conv(*folded(w, "model.1.ffc.convl2l", "model.1.bn_l"))
        self.down = []
        for i in range(2, 2 + DOWN):
            weight, bias = folded(w, f"model.{i}.ffc.convl2l", f"model.{i}.bn_l")
            if i == 1 + DOWN:
                more = folded(w, f"model.{i}.ffc.convl2g", f"model.{i}.bn_g")
                weight, bias = np.concatenate((weight, more[0])), np.concatenate((bias, more[1]))
            self.down.append(conv(weight, bias))
        first = 2 + DOWN
        self.blocks = [(ffc(f"model.{i}.conv1"), ffc(f"model.{i}.conv2")) for i in range(first, first + BLOCKS)]
        first += BLOCKS + 1  # (upstream's concatenation of the two branches has a place of its own)
        self.up = [conv(*folded(w, f"model.{i}", f"model.{i + 1}", transposed=True))
                   for i in range(first, first + 3 * DOWN, 3)]
        self.last = conv(w[f"model.{first + 10}.weight"], w[f"model.{first + 10}.bias"])
        self.mib = store.load()
        self.graphs = Cache(lib, self._build, KEPT)

    # ------------------------------------------------------------------ the graph
    def _build(self, height: int, width: int) -> Graph:
        own = Weights(self.lib, 32)
        h, w = height // MOD, width // MOD
        waves = Waves(h, w)
        f = waves.f
        along, down, up, back = (own.add(m) for m in (waves.along, waves.down, waves.up, waves.back))
        channels = {(height, 3): (4, BASE), (h, 1): (WIDTH,)}  # what is mirrored: (rows, pad) -> channels
        channels |= {(height // 2 ** i, 1): (BASE * 2 ** i,) for i in range(DOWN)}
        rows = {(n, pad, c): own.add(np.tile(reflected(n, pad), (c, 1)), integer=True)
                for (n, pad), counts in channels.items() for c in counts}
        own.load()
        g = Graph(self.lib, own)
        o = g.ops

        def mirrored(x, n: int, pad: int, c: int):
            """*x* [*, n, c] with *pad* cells more on each side, mirrored."""
            return o.get_rows(o.pad_reflect_1d(x, pad, pad), rows[n, pad, c])

        def conv(by, x, stride: int = 1):
            return o.add(o.conv_2d_direct(by[0], x, stride, stride, 0, 0, 1, 1), by[1])

        def spectral(by, x):
            """Upstream's ``SpectralTransform`` of *x* [w, h, 2 * HALF]."""
            x = o.relu(conv(by["in"], x))
            y = o.reshape_4d(o.mul_mat(along, x), f, 2, h, HALF)
            y = o.reshape_3d(o.cont(o.permute(y, 2, 1, 0, 3)), 2 * h, f, HALF)
            y = o.reshape_4d(o.mul_mat(down, y), h, 2, f, HALF)
            y = o.reshape_2d(o.cont(o.permute(y, 2, 0, 3, 1)), 2 * HALF, h * f)  # (a cell's channels, side by side)
            y = o.relu(o.add(o.mul_mat(by["unit"][0], y), by["unit"][1]))
            y = o.cont(o.permute(o.reshape_4d(y, 2, HALF, h, f), 1, 3, 0, 2))
            y = o.reshape_4d(o.mul_mat(up, o.reshape_3d(y, 2 * h, f, HALF)), h, 2, f, HALF)
            y = o.reshape_3d(o.cont(o.permute(y, 2, 1, 0, 3)), 2 * f, h, HALF)
            return o.conv_2d_direct(by["out"], o.add(x, o.mul_mat(back, y)), 1, 1, 0, 0, 1, 1)

        def ffc(by, x):
            """Upstream's ``FFCBlock`` of a residual block, both branches in *x* [w, h, WIDTH]."""
            wide = mirrored(x, h, 1, WIDTH)
            row = (w + 2) * 4
            local = o.view_3d(wide, w + 2, h + 2, LOCAL, row, row * (h + 2), 0)
            rest = o.view_3d(x, w, h, WIDTH - LOCAL, w * 4, w * h * 4, w * h * LOCAL * 4)
            to_global = o.add(conv(by["global"], local), spectral(by, rest))
            return o.relu(o.concat(conv(by["local"], wide), to_global, 2))

        x = o.relu(conv(self.stem, mirrored(g.input((4, height, width)), height, 3, 4)))
        for i, by in enumerate(self.down):
            x = o.relu(conv(by, mirrored(x, height // 2 ** i, 1, BASE * 2 ** i), 2))
        for first, second in self.blocks:
            x = o.add(x, ffc(second, ffc(first, x)))
        for i, (weight, bias) in enumerate(self.up, 1):
            # torch's padding 1 and output padding 1 of a kernel of 3 at stride 2: the first row and column cut off
            nh, nw, c = h * 2 ** i, w * 2 ** i, WIDTH // 2 ** i
            x = o.conv_transpose_2d_p0(weight, x, 2)
            row = (nw + 1) * 4
            x = o.relu(o.add(o.view_3d(x, nw, nh, c, row, row * (nh + 1), row + 4), bias))
        out = o.sigmoid(conv(self.last, mirrored(x, height, 3, BASE)))
        g.output(out, (3, height, width))
        return g.finish()

    # ------------------------------------------------------------------ a window
    def raw(self, image: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """`taslation.render.lama.LamaInpainter.raw`: *image* [h, w, 3] (bytes) with the hole *mask* [h, w] (1, else 0)
        filled, [h, w, 3] in 0..1."""
        h, w = image.shape[:2]
        more = (0, -h % MOD), (0, -w % MOD)
        x = np.pad(image, (*more, (0, 0)), mode="reflect").transpose(2, 0, 1).astype(np.float32) / 255
        hole = np.pad(mask, more).astype(np.float32)[None]
        out, = self.graphs.get(*hole.shape[1:]).run(np.concatenate((x * (1 - hole), hole)))
        return out[:, :h, :w].transpose(1, 2, 0)

    def read(self, image: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """`taslation.render.lama.LamaInpainter.run`: the same as bytes."""
        return np.rint(self.raw(image, mask) * 255).clip(0, 255).astype(np.uint8)
