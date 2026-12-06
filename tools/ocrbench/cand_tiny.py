"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: tiny-manga-ocr (tinylens/tiny-manga-ocr-base, revision
94ce52f117a0d0426005cc66dc32c15b3e45070a, and tinylens/tiny-manga-ocr-small, revision
623e12e62883fc7be1e4ec223ffec170b1ce7844; code and weights Apache-2.0) as bench candidates.

Rebuilt here in plain PyTorch from the published architecture (upstream's model.py, read as text, builds it with timm,
which this environment does not have): a ConvNeXt backbone (timm's convnext_nano / convnext_atto, its 1x1-convolution
MLP and channel-wise LayerNorm, eps 1e-6) cut after its third stage (stride 16: 14 x 14 features of a 224 x 224
input), a linear projection plus learnt positions as the memory, and a pre-norm torch TransformerDecoder (ReLU, as
torch's default layer has it) whose output head is its token embedding, read greedily to at most 63 tokens. The input
is upstream's: grey, stretched to 224 x 224 with Pillow's bicubic filter (the aspect is not kept), [-1, 1], the grey
channel repeated three times. The vocabulary is manga-ocr-base's (characters from id 15). The weights are never part
of this repository.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from torch import Tensor, nn

from . import Reader, Reading, register, written

BOS, EOS, PAD, FIRST_CHAR = 2, 3, 0, 15


class LayerNorm2d(nn.LayerNorm):
    def forward(self, x: Tensor) -> Tensor:
        return F.layer_norm(x.permute(0, 2, 3, 1), self.normalized_shape, self.weight, self.bias, self.eps) \
            .permute(0, 3, 1, 2)


class Block(nn.Module):
    def __init__(self, c: int):
        super().__init__()
        self.conv_dw = nn.Conv2d(c, c, 7, padding=3, groups=c)
        self.norm = LayerNorm2d(c, eps=1e-6)
        self.mlp = nn.Module()
        self.mlp.fc1, self.mlp.fc2 = nn.Conv2d(c, 4 * c, 1), nn.Conv2d(4 * c, c, 1)
        self.gamma = nn.Parameter(torch.ones(c))

    def forward(self, x: Tensor) -> Tensor:
        y = self.mlp.fc2(F.gelu(self.mlp.fc1(self.norm(self.conv_dw(x)))))
        return x + y * self.gamma.view(1, -1, 1, 1)


class Stage(nn.Module):
    def __init__(self, ci: int, co: int, depth: int, down: bool):
        super().__init__()
        if down:
            self.downsample = nn.Sequential(LayerNorm2d(ci, eps=1e-6), nn.Conv2d(ci, co, 2, stride=2))
        self.blocks = nn.Sequential(*(Block(co) for _ in range(depth)))

    def forward(self, x: Tensor) -> Tensor:
        if hasattr(self, "downsample"):
            x = self.downsample(x)
        return self.blocks(x)


class Backbone(nn.Module):
    """timm's ConvNeXt with features_only, out to its stride-16 stage (names as timm's)."""

    def __init__(self, dims: list[int], depths: list[int]):
        super().__init__()
        self.stem_0 = nn.Conv2d(3, dims[0], 4, stride=4)
        self.stem_1 = LayerNorm2d(dims[0], eps=1e-6)
        self.stages_0 = Stage(dims[0], dims[0], depths[0], False)
        self.stages_1 = Stage(dims[0], dims[1], depths[1], True)
        self.stages_2 = Stage(dims[1], dims[2], depths[2], True)

    def forward(self, x: Tensor) -> Tensor:
        return self.stages_2(self.stages_1(self.stages_0(self.stem_1(self.stem_0(x)))))


class TinyNet(nn.Module):
    def __init__(self, weights: dict[str, Tensor], cfg: dict):
        super().__init__()
        dims = [weights[f"encoder.stages_{i}.blocks.0.gamma"].shape[0] for i in range(3)]
        depths = [len({k.split(".")[3] for k in weights if k.startswith(f"encoder.stages_{i}.blocks.")})
                  for i in range(3)]
        d = cfg["d"]
        self.encoder = Backbone(dims, depths)
        self.proj = nn.Linear(dims[2], d)
        self.enc_pos = nn.Parameter(torch.zeros(1, (cfg["size"] // 16) ** 2, d))
        self.embed = nn.Embedding(cfg["vocab_size"], d)
        self.pos = nn.Parameter(torch.zeros(1, cfg["max_len"], d))
        layer = nn.TransformerDecoderLayer(d, cfg["heads"], 4 * d, dropout=0.0, batch_first=True, norm_first=True)
        self.decoder = nn.TransformerDecoder(layer, cfg["layers"])
        self.norm = nn.LayerNorm(d)
        self.max_len = cfg["max_len"]

    def encode(self, x: Tensor) -> Tensor:
        return self.proj(self.encoder(x).flatten(2).transpose(1, 2)) + self.enc_pos

    def logits(self, mem: Tensor, ids: Tensor) -> Tensor:
        n = ids.shape[1]
        mask = torch.triu(torch.full((n, n), float("-inf"), device=ids.device), 1)
        h = self.decoder(self.embed(ids) + self.pos[:, :n], mem, tgt_mask=mask, tgt_is_causal=True)
        return F.linear(self.norm(h[:, -1]), self.embed.weight)


class TinyReader(Reader):
    def __init__(self, folder: Path):
        from safetensors.torch import load_file

        for name in ("config.json", "model.safetensors", "onnx/vocab.json"):
            if not (folder / name).is_file():
                raise SystemExit(f"tiny-manga-ocr: {name} not found in {folder} (the candidates' weights folder)")
        cfg = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        weights = load_file(str(folder / "model.safetensors"))
        self.net = TinyNet(weights, cfg)
        weights.setdefault("head.weight", weights["embed.weight"])
        weights.pop("head.weight")  # (the head is the embedding; tied, upstream's note says)
        self.net.load_state_dict(weights, strict=True)
        self.net.float().eval()
        self.vocab = json.loads((folder / "onnx/vocab.json").read_text(encoding="utf-8"))
        self.limit = cfg["max_len"] - 1

    def to(self, device: str) -> None:
        self.net.to(device)
        self.device = device

    def read(self, image: Image.Image) -> Reading:
        g = np.asarray(image.convert("L").resize((224, 224), Image.Resampling.BICUBIC), np.float32) / 255.0
        x = torch.from_numpy(np.repeat(((g - 0.5) / 0.5)[None, None], 3, axis=1)).to(self.device)
        ids, sure = [BOS], []
        with torch.inference_mode():
            mem = self.net.encode(x)
            for _ in range(self.net.max_len - 1):
                p = self.net.logits(mem, torch.tensor([ids], device=self.device)).softmax(-1)[0]
                best, nxt = p.max(-1)
                sure.append(float(best))
                if int(nxt) == EOS:
                    break
                ids.append(int(nxt))
        text = "".join(self.vocab[i] for i in ids[1:] if i >= FIRST_CHAR)
        return Reading(written(text), sum(sure) / len(sure) if sure else None)


@register("tiny-base", "tinylens/tiny-manga-ocr-base: ConvNeXt-nano + 6-layer decoder 384, 224 x 224 grey, 63 tokens")
def _tiny_base(_models: Path, candidates: Path) -> Reader:
    return TinyReader(candidates / "tiny-base")


@register("tiny-small", "tinylens/tiny-manga-ocr-small: ConvNeXt-atto + 4-layer decoder 256, 224 x 224 grey, 63 tokens")
def _tiny_small(_models: Path, candidates: Path) -> Reader:
    return TinyReader(candidates / "tiny-small")
