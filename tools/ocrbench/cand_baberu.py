# The decoder, its greedy decode with the repetition penalty and the run cap, and the preprocessing here are adapted
# from Baberu OCR (https://huggingface.co/genshiai-daichi/baberu-ocr, revision
# b9868433dbda3ed9ba1357d008599ff4ada873d5; files modeling_baberu.py, inference.py and tokenization_baberu.py), by its
# authors, under the Apache License, Version 2.0: you may not use those parts except in compliance with the License, a
# copy of which is at http://www.apache.org/licenses/LICENSE-2.0. Unless required by applicable law or agreed to in
# writing, software distributed under the License is distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR
# CONDITIONS OF ANY KIND, either express or implied.
# The vision encoder is DINOv2-ViT-B/14 (Apache-2.0) as the ``transformers`` library's Dinov2Model computes it.
# Changed from the original: written anew in plain PyTorch (no ``transformers`` model classes, no generate()), one crop
# at a time in fp32, images taken from memory only; the training paths (losses, z-loss, gradient checkpointing,
# padding masks), the text-only model and the ONNX build are left out.
# The WEIGHTS (Apache-2.0 as well) are never part of this repository.
"""Candidate: Baberu OCR v1.2 (huggingface.co/genshiai-daichi/baberu-ocr, revision
b9868433dbda3ed9ba1357d008599ff4ada873d5). DEVELOPER TOOL, NOT PART OF THE APPLICATION.

Rebuilt for this bench from upstream's ``modeling_baberu.py`` and ``inference.py`` (read as text, nothing of them runs):
a prefix-token reader. A DINOv2-ViT-B/14 encoder (12 blocks, 768 wide, 12 heads, LayerScale, final LayerNorm; its
37 x 37 position table resampled bicubically to the 16 x 16 patches of a 224 px input, as Dinov2Model does) turns the
crop into 256 patch states (the CLS state is dropped), an MLP (Linear 768->512, exact GELU, Linear 512->512) projects
them, and the 256 projected states are the first 256 positions of a 6-layer causal decoder (512 wide, grouped-query
attention with 8 query and 2 key/value heads of 64, 1-D rotary positions with theta 10000 over the whole
[vision | BOS | text] sequence, SwiGLU 1536, RMSNorm 1e-6 before and after each sub-block, final RMSNorm, the output
head tied to the input embedding, logits soft-capped as tanh(x / 30) * 30). The decoder's mask is causal over the
vision prefix too: upstream builds one lower-triangular mask over the whole sequence, so a patch state sees only the
patch states before it; that is kept. Character-level vocabulary of 14,630 (0 pad, 1 BOS, 2 EOS, 3 unk, then the
characters of ``tokenizer/vocab.json`` in order).

Decoding follows upstream's published decode (``inference.py``, ``generation_config.json``): greedy from BOS, at most
256 new tokens, ``repetition_penalty`` 1.2 (as transformers applies it: every token already in the sequence, BOS
included, has its score divided by 1.2 when positive and multiplied by 1.2 when negative), and upstream's run cap
(``CapContentRun``: a letter or digit - Unicode L or N, except ー ｰ 〜 ~ - may not follow a run of 12 of itself, any
other character a run of 16). Upstream's text is the decoded ids with the special tokens dropped (unk included, as
``skip_special_tokens`` drops it); it has no post-normalisation of its own; `written` then gives TASlation's form.
The confidence is the mean, over the steps up to and including the EOS, of the chosen token's probability under the
scores it was chosen from (after the penalty and the cap).

Checked when it was written (CPU, fp32, sample crops): `preprocess` equals transformers' BitImageProcessor with these
settings exactly; the encoder's states equal those of transformers' Dinov2Model given the same weights exactly; the
cached decode gives the same ids as a full recompute of the sequence with an explicit additive causal mask.

Weights: ``<candidates>/baberu/model.safetensors`` (112.8 M parameters, fp32, 451 MB), ``tokenizer/vocab.json``.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import torch
import torch.nn.functional as F
from PIL import Image
from torch import Tensor, nn

from . import Reader, Reading, register, written

SIZE = 224  # the crop resized whole to 224 x 224 (no centre crop: upstream turns it off so tall lines keep their ends)
PATCH = 14
GRID = SIZE // PATCH  # 16 x 16 = 256 vision tokens
MEAN = (0.485, 0.456, 0.406)  # DINOv2's (ImageNet's) normalisation
STD = (0.229, 0.224, 0.225)

VD, VHEADS, VLAYERS, VTABLE = 768, 12, 12, 37  # DINOv2-base; its position table is 37 x 37 (+ CLS), made for 518 px
D, HEADS, KV_HEADS, HEAD_DIM, FFN, LAYERS = 512, 8, 2, 64, 1536, 6
VOCAB, THETA, SOFTCAP, EPS = 14630, 10000.0, 30.0, 1e-6
PAD, BOS, EOS, UNK = 0, 1, 2, 3
NSPEC = 4

MAX_NEW = 256  # generation_config.json: max_new_tokens
PENALTY = 1.2  # generation_config.json / inference.py: repetition_penalty
CONTENT_RUN, SYMBOL_RUN = 12, 16  # inference.py: max_content_run, max_symbol_run


def _box(**children) -> nn.Module:
    """A plain container, so that the modules' names are the checkpoint's own and the weights load strictly."""
    m = nn.Module()
    for name, child in children.items():
        setattr(m, name, child)
    return m


# ---------------------------------------------------------------- the vision encoder (DINOv2-ViT-B/14)


class VisionLayer(nn.Module):
    """One DINOv2 block: x + ls1 * attn(LN(x)), then x + ls2 * MLP(LN(x)); LayerNorm eps 1e-6, exact GELU."""

    def __init__(self):
        super().__init__()
        self.norm1 = nn.LayerNorm(VD, eps=EPS)
        self.attention = _box(attention=_box(query=nn.Linear(VD, VD), key=nn.Linear(VD, VD), value=nn.Linear(VD, VD)),
                              output=_box(dense=nn.Linear(VD, VD)))
        self.layer_scale1 = _box(lambda1=nn.Parameter(torch.ones(VD)))
        self.norm2 = nn.LayerNorm(VD, eps=EPS)
        self.mlp = _box(fc1=nn.Linear(VD, 4 * VD), fc2=nn.Linear(4 * VD, VD))
        self.layer_scale2 = _box(lambda1=nn.Parameter(torch.ones(VD)))

    def forward(self, x: Tensor) -> Tensor:
        b, n, _ = x.shape
        a = self.attention.attention
        h = self.norm1(x)
        q, k, v = (lin(h).view(b, n, VHEADS, VD // VHEADS).transpose(1, 2) for lin in (a.query, a.key, a.value))
        o = F.scaled_dot_product_attention(q, k, v).transpose(1, 2).reshape(b, n, VD)  # scale 1/sqrt(64)
        x = x + self.layer_scale1.lambda1 * self.attention.output.dense(o)
        return x + self.layer_scale2.lambda1 * self.mlp.fc2(F.gelu(self.mlp.fc1(self.norm2(x))))


class Vision(nn.Module):
    """DINOv2-base as Dinov2Model computes it: 14 px patches, a CLS token, the position table resampled to the input's
    grid, 12 blocks, the final LayerNorm. `forward` gives the last hidden state of the 256 patches (CLS dropped)."""

    def __init__(self):
        super().__init__()
        self.embeddings = _box(cls_token=nn.Parameter(torch.zeros(1, 1, VD)),
                               mask_token=nn.Parameter(torch.zeros(1, VD)),  # (a training parameter, unused here)
                               position_embeddings=nn.Parameter(torch.zeros(1, VTABLE * VTABLE + 1, VD)),
                               patch_embeddings=_box(projection=nn.Conv2d(3, VD, PATCH, PATCH)))
        self.encoder = _box(layer=nn.ModuleList(VisionLayer() for _ in range(VLAYERS)))
        self.layernorm = nn.LayerNorm(VD, eps=EPS)
        self.register_buffer("pos", torch.zeros(1, GRID * GRID + 1, VD), persistent=False)

    def resample_positions(self) -> None:
        """The position table at the 224 px input's 16 x 16 grid, computed once after the weights load, the way
        Dinov2Model's interpolate_pos_encoding does on every call: the 37 x 37 patch table resized bicubically
        (align_corners False, no antialiasing) in fp32 to the new grid, the CLS position kept."""
        table = self.embeddings.position_embeddings.detach().float()
        grid = table[:, 1:].reshape(1, VTABLE, VTABLE, VD).permute(0, 3, 1, 2)
        grid = F.interpolate(grid, size=(GRID, GRID), mode="bicubic", align_corners=False)
        self.pos = torch.cat((table[:, :1], grid.permute(0, 2, 3, 1).reshape(1, GRID * GRID, VD)), 1)

    def forward(self, pixels: Tensor) -> Tensor:
        e = self.embeddings
        x = e.patch_embeddings.projection(pixels).flatten(2).transpose(1, 2)
        x = torch.cat((e.cls_token.expand(x.shape[0], -1, -1), x), 1) + self.pos
        for layer in self.encoder.layer:
            x = layer(x)
        return self.layernorm(x)[:, 1:]


# ---------------------------------------------------------------- the decoder


class RMSNorm(nn.Module):
    """weight * x / sqrt(mean(x^2) + eps), computed in fp32 (the weight is not 1 + weight)."""

    def __init__(self, d: int):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(d))

    def forward(self, x: Tensor) -> Tensor:
        xf = x.float()
        return (self.weight * (xf * torch.rsqrt(xf.pow(2).mean(-1, keepdim=True) + EPS))).to(x.dtype)


def rotate_half(x: Tensor) -> Tensor:
    """Llama's layout: the two halves of the head, not interleaved pairs."""
    a, b = x.chunk(2, -1)
    return torch.cat((-b, a), -1)


class DecoderLayer(nn.Module):
    """Sandwich-norm block: x + N(attn(N(x))), then x + N(SwiGLU(N(x))). Rotary GQA self-attention writing its keys
    and values into the caller's cache at *start*."""

    def __init__(self):
        super().__init__()
        self.input_norm = RMSNorm(D)
        self.attn = _box(q_proj=nn.Linear(D, HEADS * HEAD_DIM, bias=False),
                         k_proj=nn.Linear(D, KV_HEADS * HEAD_DIM, bias=False),
                         v_proj=nn.Linear(D, KV_HEADS * HEAD_DIM, bias=False),
                         o_proj=nn.Linear(HEADS * HEAD_DIM, D, bias=False))
        self.post_attn_norm = RMSNorm(D)
        self.pre_ffn_norm = RMSNorm(D)
        self.mlp = _box(gate_proj=nn.Linear(D, FFN, bias=False), up_proj=nn.Linear(D, FFN, bias=False),
                        down_proj=nn.Linear(FFN, D, bias=False))
        self.post_ffn_norm = RMSNorm(D)

    def forward(self, x: Tensor, cos: Tensor, sin: Tensor, cache: tuple[Tensor, Tensor], start: int) -> Tensor:
        b, t, _ = x.shape
        a = self.attn
        h = self.input_norm(x)
        q = a.q_proj(h).view(b, t, HEADS, HEAD_DIM).transpose(1, 2)
        k = a.k_proj(h).view(b, t, KV_HEADS, HEAD_DIM).transpose(1, 2)
        v = a.v_proj(h).view(b, t, KV_HEADS, HEAD_DIM).transpose(1, 2)
        q, k = q * cos + rotate_half(q) * sin, k * cos + rotate_half(k) * sin
        keys, values = cache
        keys[:, :, start:start + t] = k
        values[:, :, start:start + t] = v
        n = HEADS // KV_HEADS  # each key/value head serves n query heads in a row (upstream's _repeat_kv)
        k = keys[:, :, :start + t].repeat_interleave(n, 1)
        v = values[:, :, :start + t].repeat_interleave(n, 1)
        # the prefill (start 0) is causal over the whole [vision | BOS] block; a single new token sees everything before
        o = F.scaled_dot_product_attention(q, k, v, is_causal=t > 1, scale=HEAD_DIM ** -0.5)
        x = x + self.post_attn_norm(a.o_proj(o.transpose(1, 2).reshape(b, t, HEADS * HEAD_DIM)))
        m = self.mlp
        h = self.pre_ffn_norm(x)
        return x + self.post_ffn_norm(m.down_proj(F.silu(m.gate_proj(h)) * m.up_proj(h)))


class Decoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.embed_tokens = nn.Embedding(VOCAB, D)
        self.layers = nn.ModuleList(DecoderLayer() for _ in range(LAYERS))
        self.norm = RMSNorm(D)


class BaberuNet(nn.Module):
    """vision_encoder -> projector -> model (the decoder); parameter names are the checkpoint's."""

    def __init__(self):
        super().__init__()
        self.vision_encoder = Vision()
        self.projector = _box(linear1=nn.Linear(VD, D), linear2=nn.Linear(D, D))
        self.model = Decoder()
        # rotary tables as upstream's BaberuRotaryEmbedding builds them: cat(freqs, freqs), fp32
        positions = GRID * GRID + 1 + MAX_NEW
        inv_freq = 1.0 / (THETA ** (torch.arange(0, HEAD_DIM, 2, dtype=torch.float32) / HEAD_DIM))
        freqs = torch.einsum("i,j->ij", torch.arange(positions, dtype=torch.float32), inv_freq)
        emb = torch.cat((freqs, freqs), -1)
        self.register_buffer("cos", emb.cos(), persistent=False)
        self.register_buffer("sin", emb.sin(), persistent=False)

    def prefix(self, pixels: Tensor) -> Tensor:
        """The projected vision states, [1, 256, 512]."""
        p = self.projector
        return p.linear2(F.gelu(p.linear1(self.vision_encoder(pixels))))

    def run(self, x: Tensor, start: int, cache: list[tuple[Tensor, Tensor]]) -> Tensor:
        """The decoder over the embeddings *x* placed at positions start.. (the cache filled up to *start*): the
        soft-capped logits of the last position, [vocab]."""
        t = x.shape[1]
        cos, sin = self.cos[start:start + t], self.sin[start:start + t]
        for layer, kv in zip(self.model.layers, cache):
            x = layer(x, cos, sin, kv, start)
        h = self.model.norm(x[:, -1])
        logits = F.linear(h, self.model.embed_tokens.weight)[0]  # the output head is the input embedding (tied)
        return torch.tanh(logits / SOFTCAP) * SOFTCAP


def preprocess(image: Image.Image) -> Tensor:
    """Upstream's preprocessing (inference.py: ``image.convert("RGB")``, then the DINOv2 image processor of
    ``facebook/dinov2-base`` with ``do_center_crop=False`` and size 224 x 224, which transformers 5 runs on its
    torchvision backend): the RGB crop as uint8 resized whole to 224 x 224, bicubic with antialiasing (no aspect kept,
    no padding), then (x / 255 - mean) / std with ImageNet's mean and std (fused as transformers fuses it: (x - 255 *
    mean) / (255 * std)). [1, 3, 224, 224] fp32."""
    from torchvision.transforms.v2 import functional as tvF

    x = tvF.pil_to_tensor(image.convert("RGB"))
    x = tvF.resize(x, [SIZE, SIZE], interpolation=tvF.InterpolationMode.BICUBIC, antialias=True)
    mean = torch.tensor(MEAN) * 255.0
    std = torch.tensor(STD) * 255.0
    return ((x.float() - mean[:, None, None]) / std[:, None, None])[None]


class BaberuReader(Reader):
    limit = MAX_NEW

    def __init__(self, folder: Path):
        from safetensors.torch import load_file
        # (torchvision imported with the model, so that its import is not timed with the first read)
        import torchvision.transforms.v2.functional  # noqa: F401

        folder = Path(folder)
        weights = folder / "model.safetensors"
        vocab = folder / "tokenizer" / "vocab.json"
        if not weights.is_file() or not vocab.is_file():
            raise SystemExit(f"Baberu OCR's weights are not in {folder} (model.safetensors, tokenizer/vocab.json)")
        self.net = BaberuNet()
        self.net.load_state_dict(load_file(str(weights)), strict=True)  # every tensor used, none missing
        self.net.vision_encoder.resample_positions()
        self.net.float().eval()
        # tokenization_baberu.py: the special tokens first, then the characters in the file's order (repeats skipped)
        chars: list[str] = []
        seen: set[str] = set()
        for ch in json.loads(vocab.read_text(encoding="utf-8")):
            if ch not in seen and ch not in ("<pad>", "<bos>", "<eos>", "<unk>"):
                seen.add(ch)
                chars.append(ch)
        self.chars = ["", "", "", ""] + chars  # the special tokens decode to nothing (skip_special_tokens)
        if len(self.chars) != VOCAB:
            raise SystemExit(f"Baberu OCR's vocabulary has {len(self.chars)} entries, the model {VOCAB}")
        # inference.py's _build_content_ids: one character, Unicode category L* or N*, and not a long-vowel mark
        self.content = {i for i, ch in enumerate(self.chars) if i >= NSPEC and len(ch) == 1 and ch not in "ーｰ〜~"
                        and unicodedata.category(ch)[0] in "LN"}
        self.device = "cpu"

    def to(self, device: str) -> None:
        self.net.to(device)
        self.device = device

    def read(self, image: Image.Image) -> Reading:
        net, device = self.net, self.device
        with torch.inference_mode():
            prefix = net.prefix(preprocess(image).to(device))
            cache = [(torch.zeros(1, KV_HEADS, GRID * GRID + 1 + MAX_NEW, HEAD_DIM, device=device),
                      torch.zeros(1, KV_HEADS, GRID * GRID + 1 + MAX_NEW, HEAD_DIM, device=device))
                     for _ in range(LAYERS)]
            embed = net.model.embed_tokens
            x = torch.cat((prefix, embed(torch.tensor([[BOS]], device=device))), 1)
            logits = net.run(x, 0, cache)
            pos = x.shape[1]
            ids = [BOS]  # the sequence the processors see, the prompt included (as generate's input_ids)
            sure: list[float] = []
            for _ in range(MAX_NEW):
                scores = logits.float().clone()
                # repetition_penalty: every token already in the sequence, by its score's sign
                seen = torch.tensor(sorted(set(ids)), device=device)
                s = scores[seen]
                scores[seen] = torch.where(s < 0, s * PENALTY, s / PENALTY)
                # CapContentRun: the last token may not extend its run past its cap (none for the special tokens)
                last = ids[-1]
                cap = CONTENT_RUN if last in self.content else SYMBOL_RUN if last >= NSPEC else 0
                if cap:
                    run = 0
                    for t in reversed(ids):
                        if t != last or run >= cap:
                            break
                        run += 1
                    if run >= cap:
                        scores[last] = float("-inf")
                # greedy; the confidence is the chosen token's probability under the scores it was chosen from
                best, tok = scores.softmax(-1).max(-1)
                tok = int(tok)
                ids.append(tok)
                sure.append(float(best))
                if tok == EOS or len(sure) == MAX_NEW:
                    break
                logits = net.run(embed(torch.tensor([[tok]], device=device)), pos, cache)
                pos += 1
        text = "".join(self.chars[i] for i in ids[1:] if i < len(self.chars))
        return Reading(written(text), float(sum(sure) / len(sure)) if sure else None)


@register("baberu", "genshiai-daichi/baberu-ocr v1.2: DINOv2-B/14 224 px prefix + 6-layer GQA char decoder, 256 chars")
def _baberu(_models: Path, candidates: Path) -> Reader:
    return BaberuReader(candidates / "baberu")
