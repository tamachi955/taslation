# The network and the reading here are adapted from manga-ocr-charspot-nano
# (https://huggingface.co/muscgab/manga-ocr-charspot-nano, revision 978dc91bde3bcb36eed3cf2de679d607d1d0f30b; files
# manga_ocr_charspot_nano/model.py and core.py), by its authors, under the Apache License, Version 2.0: you may not use
# those parts except in compliance with the License, a copy of which is at http://www.apache.org/licenses/LICENSE-2.0.
# Unless required by applicable law or agreed to in writing, software distributed under the License is distributed on
# an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. Changed from the original:
# one crop at a time in fp32, images from memory only, the masked batch path and the ONNX backend left out.
# The License covers code only: the WEIGHTS are CC BY-NC-SA 4.0 and are never part of this repository.
"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: charspot-nano as a bench candidate (the gate's smaller sibling).

Its dense network is the application's charspot-small network (`taslation.ocr.charspot._build`) at nano's sizes
(channels 48 / 96 / 192, blocks 2 / 3 / 5, one attention block of 3 heads, embeddings of 64) with one difference: its
attention has no layer norms on q and k. Its tail orders 64-wide states through two attention blocks of 4 heads, also
without them, and classifies the embedding and the state through a projection (``cproj``) rather than side by side.
The preprocessing, box decoding, NMS and reading order are the application's (`taslation.ocr.charspot`: core.py is
the same) with nano's budget of 196 cells (small: 256). The confidence is the application's `confidence`.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from torch import Tensor, nn

from . import Reader, Reading, register

BUDGET = 196
EMB = ORD = 64


class _Attn(nn.Module):
    """Pre-norm attention + MLP block without the q/k norms."""

    def __init__(self, d: int, heads: int):
        super().__init__()
        self.h = heads
        self.n1, self.n2 = nn.LayerNorm(d), nn.LayerNorm(d)
        self.qkv, self.proj = nn.Linear(d, 3 * d), nn.Linear(d, d)
        self.fc1, self.fc2 = nn.Linear(d, 2 * d), nn.Linear(2 * d, d)

    def forward(self, t: Tensor) -> Tensor:
        B, N, D = t.shape
        hd = D // self.h
        q, k, v = self.qkv(self.n1(t)).view(B, N, 3, self.h, hd).permute(2, 0, 3, 1, 4).unbind(0)
        a = ((q * hd ** -0.5) @ k.transpose(-1, -2)).softmax(-1) @ v
        t = t + self.proj(a.transpose(1, 2).reshape(B, N, D))
        return t + self.fc2(F.gelu(self.fc1(self.n2(t))))


class _Tail(nn.Module):
    def __init__(self, n_out: int, layers: int = 2):
        super().__init__()
        self.pool = nn.Linear(4 * EMB, EMB)
        self.inp = nn.Linear(EMB + 4, ORD)
        self.blocks = nn.ModuleList(_Attn(ORD, 4) for _ in range(layers))
        self.cproj = nn.Linear(EMB + ORD, EMB)
        self.cls = nn.Linear(EMB, n_out)
        self.pa, self.pb, self.pc = nn.Linear(ORD, ORD), nn.Linear(ORD, ORD, bias=False), nn.Linear(4, ORD, bias=False)
        self.pout = nn.Linear(ORD, 1)
        self.start, self.end = nn.Linear(ORD, 1), nn.Linear(ORD, 1)
        self.register_buffer("qx", torch.tensor([0.25, 0.75, 0.25, 0.75]), persistent=False)
        self.register_buffer("qy", torch.tensor([0.25, 0.25, 0.75, 0.75]), persistent=False)

    def pooled(self, emb: Tensor, boxes: Tensor) -> Tensor:
        B, N = boxes.shape[:2]
        H8, W8 = emb.shape[-2:]
        px = boxes[..., 0:1] + self.qx * (boxes[..., 2:3] - boxes[..., 0:1])
        py = boxes[..., 1:2] + self.qy * (boxes[..., 3:4] - boxes[..., 1:2])
        grid = torch.stack((px / (W8 * 8) * 2 - 1, py / (H8 * 8) * 2 - 1), -1)
        s = F.grid_sample(emb, grid, mode="bilinear", align_corners=False)
        return self.pool(s.permute(0, 2, 3, 1).reshape(B, N, -1))

    def forward(self, e: Tensor, geo: Tensor):
        h = self.inp(torch.cat((e, geo), -1))
        for blk in self.blocks:
            h = blk(h)
        sure, ids = self.cls(self.cproj(torch.cat((e, h), -1))).softmax(-1).max(-1)
        dd = torch.cat((geo[:, None, :, :2] - geo[:, :, None, :2],
                        torch.log(geo[:, None, :, 2:] / geo[:, :, None, 2:])), -1)
        pair = self.pout(F.relu(self.pa(h)[:, :, None] + self.pb(h)[:, None] + self.pc(dd)))[..., 0]
        return sure, ids, pair, self.start(h)[..., 0], self.end(h)[..., 0]


def _preprocess(img: Image.Image) -> tuple[np.ndarray, tuple[float, float]]:
    from taslation.ocr.charspot import CELL, pad_grid

    s, gh, gw = pad_grid(img.height, img.width, BUDGET)
    rw, rh = max(1, min(gw * CELL, round(img.width * s))), max(1, min(gh * CELL, round(img.height * s)))
    small = np.asarray(img.resize((rw, rh), Image.Resampling.BICUBIC), np.uint8)
    border = np.concatenate([small[0], small[-1], small[:, 0], small[:, -1]])
    arr = np.empty((gh * CELL, gw * CELL, 3), np.uint8)
    arr[:] = np.median(border, axis=0).astype(np.uint8)
    arr[:rh, :rw] = small
    return np.ascontiguousarray(arr.transpose(2, 0, 1)), (img.width / rw, img.height / rh)


class NanoReader(Reader):
    def __init__(self, folder: Path):
        from safetensors.torch import load_file

        from taslation.ocr.charspot import _build, load_vocab

        for name in ("config.json", "model.safetensors", "vocab.json"):
            if not (folder / name).is_file():
                raise SystemExit(f"charspot-nano: {name} not found in {folder} (the candidates' weights folder)")
        cfg = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        if cfg["input"]["budget_cells"] != BUDGET:
            raise SystemExit("charspot-nano: unexpected budget")
        weights = load_file(str(folder / cfg["weights"]))
        n_out = weights["tail.cls.weight"].shape[0]
        arch = {"c": [48, 96, 192], "n": [2, 3, 5], "att": 1, "heads": 3, "emb": EMB, "d": ORD, "layers": 2,
                "theads": 4}
        dense, _small_tail = _build({"arch": arch}, n_out)
        dense.att = _Attn(192, 3)
        tail = _Tail(n_out)
        dense.load_state_dict({k[6:]: v for k, v in weights.items() if k.startswith("dense.")}, strict=True)
        tail.load_state_dict({k[5:]: v for k, v in weights.items() if k.startswith("tail.")}, strict=True)
        self.dense, self.tail = dense.float().eval(), tail.float().eval()
        self.vocab = load_vocab(folder / cfg["vocab"], cfg["n_cls"])

    def to(self, device: str) -> None:
        self.dense.to(device)
        self.tail.to(device)
        self.device = device

    def read(self, image: Image.Image) -> Reading:
        from taslation.ocr.charspot import CharspotChar, chain, confidence, detect, written

        pixels, (fx, fy) = _preprocess(image.convert("RGB"))
        with torch.inference_mode():
            heat, box, ruby, emb = self.dense(torch.from_numpy(pixels)[None].to(self.device).float())
            found = detect(heat[0].cpu().numpy(), box[0].cpu().numpy(), ruby[0].cpu().numpy())
            if found is None:
                return Reading("", 0.0)
            boxes, scores, geo = found
            e = self.tail.pooled(emb, torch.from_numpy(boxes)[None].to(self.device))
            sure, ids, pair, st, en = self.tail(e, torch.from_numpy(geo)[None].to(self.device))
            order = chain(pair[0].cpu().numpy(), st[0].cpu().numpy(), en[0].cpu().numpy())
            sure, ids = sure[0].tolist(), ids[0].tolist()
        chars = [CharspotChar(self.vocab[int(ids[k])], tuple(float(v) for v in boxes[k] * (fx, fy, fx, fy)),
                              float(scores[k]), sure[k]) for k in order]
        return Reading(written("".join(c.char for c in chars)), confidence(chars))


@register("charspot-nano", "muscgab/manga-ocr-charspot-nano: character spotter, 1.7M parameters, 196 cells")
def _nano(_models: Path, candidates: Path) -> Reader:
    return NanoReader(candidates / "charspot-nano")


