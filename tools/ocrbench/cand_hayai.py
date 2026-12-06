# The network, the preprocessing and the greedy decoding here are adapted from Hayai OCR v2.7 "supernova"
# (https://huggingface.co/JustANormalTinkerer/hayai-ocr-v2.7-supernova, revision
# 90fc61482c33858ee9ea227cd797f6fdff33345c; files modeling_hayai.py and processing_hayai.py), by its authors, under the
# Apache License, Version 2.0: you may not use those parts except in compliance with the License, a copy of which is
# at http://www.apache.org/licenses/LICENSE-2.0. Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND,
# either express or implied.
# Changed from the original: rewritten as one plain-PyTorch path for one crop at a time in fp32, following upstream's
# inference engine `_FastEngine` (its batching and packing, CUDA graphs, torch.compile, the TPU and training paths left
# out), images taken from memory only, the per-step probability of the chosen token kept as a confidence.
# The weights are Apache-2.0 as well; they are not part of this repository.
"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: Hayai OCR v2.7 "supernova" rebuilt as a bench reader ("hayai27").

Source: JustANormalTinkerer/hayai-ocr-v2.7-supernova at revision 90fc61482c33858ee9ea227cd797f6fdff33345c. Code and
weights Apache-2.0 (the model card); the weights (model.safetensors, tokenizer.json, tokenizer_config.json) are read
from ``<candidates>/hayai27/`` and are never part of the repository. Upstream's code was read as text and its
inference path rewritten here; nothing of it is imported or run.

What it is (the card and modeling_hayai.py): a SigLIP2 NaFlex vision encoder (base, patch 16, 12 layers of 768, 12
heads, GELU-tanh, LayerNorm eps 1e-6; upstream builds it from the config of google/siglip2-base-patch16-naflex, whose
values are transformers' Siglip2VisionConfig defaults and whose shapes the weights confirm) over at most 512 patches;
a projector (`DSCProjector`) that joins each 2x2 block of patches into one token (3072 features, LayerNorm eps 1e-5,
MLP with exact GELU to 512), mixes each token with its 3x3 neighbours (a depthwise mix, edges repeated) and runs one
gated attention over the token grid (`VisualCausalFlow`: four heads causal in row order, four in vertical reading
order, right column first, top to bottom), then RMSNorm; `StaticDepthFusion`, which pools the embedding and the
first eleven encoder layers' outputs 2x2 the same way, RMS-normalises each, projects them to 512 and adds to the
vision tokens before every decoder layer a learnt softmax mix of them times a learnt gain; and a 12-layer decoder of
512 (8 query heads, 2 key/value heads of 64, RMSNorm on queries and keys, SwiGLU of 2048, learnt residual scales) in
which the vision tokens see each other and the text sees all vision tokens and the text before it. Rotary positions
are 2D for the vision tokens (16 frequency pairs of the row, 16 of the column of the 2x2 grid) and 1D for the text,
both halves the same, the text's positions offset by 64; pairs are interleaved (dims 2i, 2i+1). The token and the
output embeddings are separate tensors in the weights (not tied). Vocabulary: a byte-level BPE of 16,004 tokens
(tokenizer.json, parsed as data with the `tokenizers` library); upstream's `generate` takes BOS/EOS/PAD from
tokenizer_config.json: <bos> 16001, <eos> 16002, <pad> 16000.

Left out: the 226-class IDS head on decoder layer 6 (`ids_norm`/`ids_head`: an auxiliary loss on the ideographic
description of the characters during training only; upstream's `drop_ids_head()` removes it for inference and text
decoding never reads it) and SigLIP2's attention-pooling head (`vision_model.head`, unused by Hayai). Upstream's
loader repairs the projector's and the depth fusion's parameters when they are missing, not finite or very large
(`_sanitize_special_modules`); the published weights need none of it (checked: all finite and within its bounds), and
`HayaiReader` refuses weights that would.

Reading one crop as upstream's ``model.ocr(image, processor)`` does with its defaults (``max_patches="auto"``,
``max_new_tokens=128``, no escalation): see `preprocess`, `HayaiNet.read`. Greedy decoding, at most 128 tokens; a
token is 1 to 24 bytes of UTF-8 (one to eight Japanese characters, or part of one), so the limit in characters is
not fixed (`limit` None). Text: upstream's ``tokenizer.decode(ids, skip_special_tokens=True)`` of the tokens before
the first <eos> or <pad>; upstream applies no normalisation of its own in ``ocr`` (the NFKC snippet on its card is an
optional "local cleanup", not applied here), then `written` as for every bench reader. The confidence is the mean of
the softmax probability of each token chosen, the step that chose <eos> included.

Checked (2026-12-07, CPU, fp32): the vision encoder against transformers' Siglip2VisionModel built from a default
Siglip2VisionConfig with these weights (last state within 5e-5, the twelve fused states within 4e-4 of values up to
~200); the cached decoding against a full recompute of the sequence (the same tokens); the gold boxes of the first six
pages of each OpenMantra series (230 crops, 4 px margin): 91.3 % exact, CER 2.81 %, about 665 ms a crop on 8 threads.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

from . import Reader, Reading, register, written

FOLDER = "hayai27"

# processor (preprocessor_config.json): patch side, the fewest patches, the largest upscale, the "auto" tiers
PATCH = 16
MIN_PATCHES = 64
MAX_SCALE = 4.0
TIERS = (128, 192, 256, 384, 512)

# network (config.json, configuration_hayai.py, and the SigLIP2 base NaFlex vision config)
D_VISION = 768
VISION_HEADS = 12
VISION_FFN = 3072
VISION_LAYERS = 12
POS_SIDE = 16  # the learnt position grid, 16 x 16 = 256, resized to each crop's patch grid
D_MODEL = 512
D_FFN = 2048
LAYERS = 12
HEADS_Q = 8
HEADS_KV = 2
D_HEAD = 64
FLOW_HEADS = 8
VOCAB = 16004
TEXT_ROPE_OFFSET = 64.0
ROPE_THETA = 10000.0
MAX_NEW = 128  # model.ocr's max_new_tokens default


# ---------------------------------------------------------------- preprocessing (processing_hayai.py)


@lru_cache(maxsize=4096)
def naflex_size(height: int, width: int, max_patches: int) -> tuple[int, int, int, int]:
    """Upstream's `_naflex_target_size`: the largest scale (at most MAX_SCALE, found by bisection) at which the crop,
    each side rounded up to whole patches, holds at most *max_patches* patches; where that is under MIN_PATCHES
    patches, the scale is raised (bisection again, up to 100) to hold at most min(MIN_PATCHES, max_patches). Gives
    (target height, target width, patch rows, patch columns). The aspect ratio is kept up to the rounding to 16 px."""
    ps = PATCH

    def sides(scale: float) -> tuple[int, int]:
        th = max(ps, int(math.ceil(height * scale / ps)) * ps)
        tw = max(ps, int(math.ceil(width * scale / ps)) * ps)
        return th, tw

    lo, hi = 1e-5, MAX_SCALE
    while (hi - lo) >= 1e-5:
        mid = 0.5 * (lo + hi)
        th, tw = sides(mid)
        if (th // ps) * (tw // ps) <= max_patches:
            lo = mid
        else:
            hi = mid
    th, tw = sides(lo)
    nh, nw = th // ps, tw // ps
    if nh * nw < MIN_PATCHES:
        s_lo, s_hi = lo, 100.0
        target = min(MIN_PATCHES, max_patches)
        while (s_hi - s_lo) >= 1e-5:
            s = 0.5 * (s_lo + s_hi)
            th, tw = sides(s)
            if (th // ps) * (tw // ps) <= target:
                s_lo = s
            else:
                s_hi = s
        th, tw = sides(s_lo)
        nh, nw = th // ps, tw // ps
    return th, tw, nh, nw


@lru_cache(maxsize=4096)
def auto_tier(height: int, width: int) -> int:
    """Upstream's `_select_best_max_patches` (``max_patches="auto"``, the default of ``model.ocr``): the patch budget
    in TIERS chosen from the crop's geometry alone, in one pass. As published, its step 3 (the p512 choice) is
    indented inside step 2's ``if not is_square:`` block, so its square branch never runs: square crops never get
    p512 there, other crops get it by the non-square rule. Reproduced as it runs."""
    info = {}
    for mp in TIERS:
        th, tw, nh, nw = naflex_size(height, width, mp)
        info[mp] = (nh * nw, min(th / max(1, height), tw / max(1, width)))
    n128, s128 = info[128]
    n192, s192 = info[192]
    n256, s256 = info[256]
    n384, s384 = info[384]
    n512, _ = info[512]

    if n128 == n512:  # already at MAX_SCALE within p128: every tier gives the same pixels
        return 128
    h, w = max(1, height), max(1, width)
    aspect = max(h, w) / min(h, w)
    w_over_h = w / h
    is_square = 0.77 <= w_over_h <= 1.30
    is_horizontal = w_over_h > 1.30

    if not is_square:
        if not is_horizontal and s128 >= 1.65 and aspect < 3.8:
            return 128
        if is_horizontal and s128 >= 2.35 and aspect < 3.2:
            return 128
        # (upstream's step 3, as it runs: the non-square branch only)
        if s384 < 1.05 or (aspect >= 5.5 and s384 < 1.55) or (aspect >= 7.5 and s384 < 2.00):
            return 512

    if n384 > n256:
        if (s256 < 1.28 or (is_square and s256 < 2.20) or (is_horizontal and s256 < 1.45)
                or (aspect >= 3.8 and s256 < 1.75) or (aspect >= 5.0 and s256 < 2.20)):
            return 384

    if n192 == n128:
        return 128
    if n256 == n192:
        return 192
    if not is_square:
        if not is_horizontal and s192 >= 1.55 and aspect < 3.6:
            return 192
        if is_horizontal and s192 >= 1.85 and aspect < 3.0:
            return 192
    return 256


def preprocess(image: Image.Image) -> tuple[np.ndarray, int, int]:
    """The crop as upstream's processor gives it to the model, for one crop: RGB (PIL ``convert("RGB")`` when the mode
    is another; alpha dropped, not composited), the patch budget by `auto_tier`, resized with PIL's BILINEAR filter
    (which widens its support when it shrinks) to `naflex_size`'s whole-patch size (not resized when it already is
    that size; no padding: the aspect ratio is kept up to the rounding), cut into 16 x 16 patches in row order, each
    flattened in (row, column, channel) order: uint8 (patches, 768). The model takes them as value * 2/255 - 1 in
    fp32 (`HayaiNet.read`), i.e. [-1, 1] with mean and std 0.5. Upstream pads the patch list to a multiple of 8 and
    its engine slices the padding off again before the encoder: none here."""
    img = image if image.mode == "RGB" else image.convert("RGB")
    w, h = img.size
    th, tw, nh, nw = naflex_size(h, w, auto_tier(h, w))
    if (tw, th) != (w, h):
        img = img.resize((tw, th), resample=Image.Resampling.BILINEAR)
    arr = np.asarray(img, dtype=np.uint8)
    patches = arr.reshape(nh, PATCH, nw, PATCH, 3).transpose(0, 2, 1, 3, 4).reshape(nh * nw, PATCH * PATCH * 3)
    return np.ascontiguousarray(patches), nh, nw


# ---------------------------------------------------------------- the network (modeling_hayai.py)
# Module and parameter names follow the weights' file, so that the state dict loads strictly.


class RMSNorm(nn.Module):
    def __init__(self, dim: int, eps: float = 1e-6):
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(dim))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return F.rms_norm(x, (x.shape[-1],), self.weight, self.eps)


class _VisionAttention(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.q_proj = nn.Linear(D_VISION, D_VISION)
        self.k_proj = nn.Linear(D_VISION, D_VISION)
        self.v_proj = nn.Linear(D_VISION, D_VISION)
        self.out_proj = nn.Linear(D_VISION, D_VISION)


class _VisionMlp(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.fc1 = nn.Linear(D_VISION, VISION_FFN)
        self.fc2 = nn.Linear(VISION_FFN, D_VISION)


class _VisionLayer(nn.Module):
    """A SigLIP2 encoder layer: pre-LayerNorm attention (12 heads, no mask: one crop, no padding) and MLP with
    GELU-tanh ("gelu_pytorch_tanh")."""

    def __init__(self) -> None:
        super().__init__()
        self.layer_norm1 = nn.LayerNorm(D_VISION, eps=1e-6)
        self.self_attn = _VisionAttention()
        self.layer_norm2 = nn.LayerNorm(D_VISION, eps=1e-6)
        self.mlp = _VisionMlp()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        b, n, d = x.shape
        at = self.self_attn
        h = self.layer_norm1(x)

        def heads(t: torch.Tensor) -> torch.Tensor:
            return t.view(b, n, VISION_HEADS, d // VISION_HEADS).transpose(1, 2)

        a = F.scaled_dot_product_attention(heads(at.q_proj(h)), heads(at.k_proj(h)), heads(at.v_proj(h)))
        x = x + at.out_proj(a.transpose(1, 2).reshape(b, n, d))
        return x + self.mlp.fc2(F.gelu(self.mlp.fc1(self.layer_norm2(x)), approximate="tanh"))


class _VisionEmbeddings(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.patch_embedding = nn.Linear(PATCH * PATCH * 3, D_VISION)
        self.position_embedding = nn.Embedding(POS_SIDE * POS_SIDE, D_VISION)


class _VisionModel(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.embeddings = _VisionEmbeddings()
        self.encoder = nn.Module()
        self.encoder.layers = nn.ModuleList(_VisionLayer() for _ in range(VISION_LAYERS))
        self.post_layernorm = nn.LayerNorm(D_VISION, eps=1e-6)

    def forward(self, pixels: torch.Tensor, nh: int, nw: int) -> tuple[torch.Tensor, list[torch.Tensor]]:
        """*pixels* (1, nh*nw, 768) in [-1, 1] -> the last layer after the post-LayerNorm, (nh*nw, 768), and the
        twelve states the depth fusion pools: the embedding and the outputs of layers 1 to 11 (each taken before
        the next layer runs, as upstream's `_FastVision` keeps them). The position grid is resized to (nh, nw)
        bilinearly with antialiasing, align_corners False, in fp32 (`_FastVision.pos_embed`; transformers'
        Siglip2 does the same)."""
        emb = self.embeddings
        x = emb.patch_embedding(pixels)
        pe = emb.position_embedding.weight.float().view(POS_SIDE, POS_SIDE, -1).permute(2, 0, 1)[None]
        pe = F.interpolate(pe, size=(nh, nw), mode="bilinear", align_corners=False, antialias=True)
        x = x + pe.reshape(D_VISION, nh * nw).t().to(x.dtype)
        states = []
        for layer in self.encoder.layers:
            states.append(x[0])
            x = layer(x)
        return self.post_layernorm(x)[0], states


class _VisionEncoder(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.vision_model = _VisionModel()


def pool_indices(nh: int, nw: int, device: torch.device) -> tuple[torch.Tensor, ...]:
    """Upstream's `_unshuffle_2x2_gather` for one crop: for each cell (oy, ox) of the (ceil(nh/2), ceil(nw/2)) grid,
    in row order, the patch indices of its 2x2 block (top-left, top-right, bottom-left, bottom-right), an odd last
    row or column repeating its own patches."""
    ho, wo = (nh + 1) // 2, (nw + 1) // 2
    p = torch.arange(ho * wo, device=device)
    oy, ox = p // wo, p % wo
    y0, y1 = torch.clamp(oy * 2, max=nh - 1), torch.clamp(oy * 2 + 1, max=nh - 1)
    x0, x1 = torch.clamp(ox * 2, max=nw - 1), torch.clamp(ox * 2 + 1, max=nw - 1)
    return y0 * nw + x0, y0 * nw + x1, y1 * nw + x0, y1 * nw + x1


class VisualCausalFlow(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.norm = RMSNorm(D_MODEL)
        self.wqkv = nn.Linear(D_MODEL, 3 * D_MODEL, bias=False)
        self.wo = nn.Linear(D_MODEL, D_MODEL, bias=False)
        self.flow_gate = nn.Parameter(torch.zeros(D_MODEL))

    @staticmethod
    def mask(ho: int, wo: int, device: torch.device) -> torch.Tensor:
        """`build_dual_causal_mask` for one crop with no padding (True = may attend), (1, 8, L, L): heads 0-3 see the
        tokens at or before their own in row order (left to right, top to bottom); heads 4-7 those at or before it in
        vertical reading order, rank (wo - 1 - x) * ho + y: right column first, each top to bottom."""
        n = ho * wo
        p = torch.arange(n, device=device)
        horiz = p[:, None] >= p[None, :]
        rank = (wo - 1 - p % wo) * ho + p // wo
        vert = rank[:, None] >= rank[None, :]
        half = FLOW_HEADS // 2
        return torch.cat([horiz[None].expand(half, n, n), vert[None].expand(FLOW_HEADS - half, n, n)])[None]

    def forward(self, x: torch.Tensor, ho: int, wo: int) -> torch.Tensor:
        b, n, d = x.shape
        dh = d // FLOW_HEADS
        q, k, v = self.wqkv(self.norm(x)).view(b, n, 3, FLOW_HEADS, dh).unbind(2)
        a = F.scaled_dot_product_attention(q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2),
                                           attn_mask=self.mask(ho, wo, x.device))
        return x + self.wo(a.transpose(1, 2).reshape(b, n, d)) * self.flow_gate


class DSCProjector(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.norm = nn.LayerNorm(D_VISION * 4)  # eps 1e-5, torch's default, as upstream's
        self.mlp = nn.Sequential(nn.Linear(D_VISION * 4, D_MODEL, bias=False), nn.GELU(),
                                 nn.Linear(D_MODEL, D_MODEL, bias=False))
        self.dw_weight = nn.Parameter(torch.zeros(9, D_MODEL))
        self.dw_bias = nn.Parameter(torch.zeros(D_MODEL))
        self.causal_flow = VisualCausalFlow()
        self.out_norm = RMSNorm(D_MODEL)

    def forward(self, last: torch.Tensor, idx: tuple[torch.Tensor, ...], ho: int, wo: int) -> torch.Tensor:
        """*last* (nh*nw, 768) -> the vision tokens (1, ho*wo, 512). Each token's 3072 features are its block's four
        patches interleaved feature by feature (feature c of patch k at c * 4 + k: upstream's gather is viewed as
        (4, L, d), permuted to (L, d, 4) and flattened)."""
        x = torch.stack([last.index_select(0, i) for i in idx], dim=-1).reshape(1, ho * wo, D_VISION * 4)
        x = self.mlp(self.norm(x))
        # the 3x3 depthwise mix (`_dw_gather_mix_compiled`): x + sum over the nine neighbours (edges repeated, k =
        # (dy + 1) * 3 + (dx + 1)) of neighbour * dw_weight[k], + dw_bias
        p = torch.arange(ho * wo, device=x.device)
        oy, ox = p // wo, p % wo
        rows = [torch.clamp(oy - 1, min=0), oy, torch.clamp(oy + 1, max=ho - 1)]
        cols = [torch.clamp(ox - 1, min=0), ox, torch.clamp(ox + 1, max=wo - 1)]
        flat = x[0]
        acc = sum(flat.index_select(0, r * wo + c) * self.dw_weight[k]
                  for k, (r, c) in enumerate((r, c) for r in rows for c in cols))
        x = (flat + acc + self.dw_bias)[None]
        x = self.causal_flow(x, ho, wo)
        return self.out_norm(x)


class StaticDepthFusion(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.norms = nn.ModuleList(RMSNorm(D_VISION) for _ in range(VISION_LAYERS))
        self.wo = nn.Linear(D_VISION, D_MODEL, bias=False)
        self.gamma = nn.Parameter(torch.zeros(LAYERS, D_MODEL))
        self.depth_logits = nn.Parameter(torch.zeros(LAYERS, VISION_LAYERS))

    def forward(self, states: list[torch.Tensor], idx: tuple[torch.Tensor, ...]) -> torch.Tensor:
        """The twelve encoder states, each averaged over the 2x2 blocks (`_pool_2x2_enc_state`), RMS-normalised with
        its own weight and projected to 512, mixed for each decoder layer j by softmax(depth_logits[j]) and scaled by
        gamma[j]: (12 decoder layers, ho*wo, 512)."""
        projected = []
        for s, norm in zip(states, self.norms):
            pooled = (s.index_select(0, idx[0]) + s.index_select(0, idx[1]) + s.index_select(0, idx[2])
                      + s.index_select(0, idx[3])) * 0.25
            projected.append(self.wo(norm(pooled)))
        mixed = torch.einsum("jl,lmd->jmd", self.depth_logits.softmax(dim=-1), torch.stack(projected))
        return mixed * self.gamma[:, None, :]


class GroupedQueryAttention(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.w_q = nn.Linear(D_MODEL, HEADS_Q * D_HEAD, bias=False)
        self.w_k = nn.Linear(D_MODEL, HEADS_KV * D_HEAD, bias=False)
        self.w_v = nn.Linear(D_MODEL, HEADS_KV * D_HEAD, bias=False)
        self.w_o = nn.Linear(HEADS_Q * D_HEAD, D_MODEL, bias=False)
        self.q_norm = RMSNorm(D_HEAD)
        self.k_norm = RMSNorm(D_HEAD)


class SwiGLU(nn.Module):  # down(silu(gate(x)) * up(x)), run from the joined weights (`DecoderLayer.fuse`)
    def __init__(self) -> None:
        super().__init__()
        self.w_gate = nn.Linear(D_MODEL, D_FFN, bias=False)
        self.w_up = nn.Linear(D_MODEL, D_FFN, bias=False)
        self.w_down = nn.Linear(D_FFN, D_MODEL, bias=False)


def rope(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    """Upstream's `apply_rotary_emb_2d` / `_norm_rope`: dims (2i, 2i+1) rotated by angle i; *x* (b, s, heads, 64),
    *cos*/*sin* (s, 32)."""
    c, s = cos[None, :, None, :], sin[None, :, None, :]
    x1, x2 = x.unflatten(-1, (-1, 2)).unbind(-1)
    return torch.stack((x1 * c - x2 * s, x1 * s + x2 * c), dim=-1).flatten(-2)


class DecoderLayer(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.attn_norm = RMSNorm(D_MODEL)
        self.attn = GroupedQueryAttention()
        self.ffn_norm = RMSNorm(D_MODEL)
        self.ffn = SwiGLU()
        self.attn_res_scale = nn.Parameter(torch.ones(D_MODEL))
        self.ffn_res_scale = nn.Parameter(torch.ones(D_MODEL))

    def fuse(self) -> None:
        """The weights joined as upstream's `_FastEngine` joins them, once, after loading (buffers, so that `to`
        moves them; not in the state dict): q, k, v in one projection, the query and key norms' weights per head,
        the residual scales folded into the output and down projections (x + W(a) * r = x + (W * r)(a))."""
        at, ff = self.attn, self.ffn
        joined = {
            "w_qkv": torch.cat([at.w_q.weight, at.w_k.weight, at.w_v.weight]),
            "qk_norm": torch.cat([at.q_norm.weight.expand(HEADS_Q, -1), at.k_norm.weight.expand(HEADS_KV, -1)]),
            "w_out": at.w_o.weight * self.attn_res_scale[:, None],
            "w_gu": torch.cat([ff.w_gate.weight, ff.w_up.weight]),
            "w_down": ff.w_down.weight * self.ffn_res_scale[:, None],
        }
        for name, t in joined.items():
            self.register_buffer(name, t.detach().contiguous(), persistent=False)

    def forward(self, x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor, cache: list, mask: torch.Tensor | None
                ) -> torch.Tensor:
        """*x* (1, s, 512): the new positions; *cache*: [keys, values] of the positions before them (None at the
        start), extended here. Queries and keys are RMS-normalised per head (eps 1e-6), then rotated; query head i
        uses key/value head i // 4 (one new position: its eight query heads folded onto the two key/value heads as
        upstream's decode step does)."""
        b, s, _ = x.shape
        nqk = HEADS_Q + HEADS_KV
        qkv = F.linear(self.attn_norm(x), self.w_qkv)
        qk = qkv[..., :nqk * D_HEAD].unflatten(-1, (nqk, D_HEAD))
        qk = rope(F.rms_norm(qk, (D_HEAD,), None, 1e-6) * self.qk_norm, cos, sin)
        q, k = qk[:, :, :HEADS_Q].transpose(1, 2), qk[:, :, HEADS_Q:].transpose(1, 2)
        v = qkv[..., nqk * D_HEAD:].unflatten(-1, (HEADS_KV, D_HEAD)).transpose(1, 2)
        if cache[0] is not None:
            k, v = torch.cat([cache[0], k], dim=2), torch.cat([cache[1], v], dim=2)
        cache[0], cache[1] = k, v
        rep = HEADS_Q // HEADS_KV
        if s == 1 and mask is None:
            a = F.scaled_dot_product_attention(q.reshape(b, HEADS_KV, rep, D_HEAD), k, v).reshape(b, 1, -1)
        else:
            a = F.scaled_dot_product_attention(q, k.repeat_interleave(rep, dim=1), v.repeat_interleave(rep, dim=1),
                                               attn_mask=mask).transpose(1, 2).reshape(b, s, -1)
        x = x + F.linear(a, self.w_out)
        g, u = F.linear(self.ffn_norm(x), self.w_gu).chunk(2, dim=-1)
        return x + F.linear(F.silu(g) * u, self.w_down)


class VisualCausalOCRDecoder(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.projector = DSCProjector()
        self.depth_fusion = StaticDepthFusion()
        self.token_embeddings = nn.Embedding(VOCAB, D_MODEL)
        self.layers = nn.ModuleList(DecoderLayer() for _ in range(LAYERS))
        self.final_norm = RMSNorm(D_MODEL)
        self.output_head = nn.Linear(D_MODEL, VOCAB, bias=False)


def rope_tables(ho: int, wo: int, n_text: int, device: torch.device) -> tuple[torch.Tensor, torch.Tensor]:
    """`compute_batch_2d_mrope_freqs` and `_text_tables`: 16 frequencies 1 / 10000^(2i/32); a vision token at (y, x)
    of the (ho, wo) grid, row order, gets angles [y * f, x * f]; text position t (0 = BOS) gets [(t + 64) * f] twice.
    (ho*wo + n_text, 32) cos and sin."""
    freqs = 1.0 / (ROPE_THETA ** (torch.arange(0, D_HEAD // 2, 2, device=device).float() / (D_HEAD // 2)))
    p = torch.arange(ho * wo, device=device)
    y, x = (p // wo).float(), (p % wo).float()
    vis = torch.cat([y[:, None] * freqs, x[:, None] * freqs], dim=-1)
    t = torch.outer(torch.arange(n_text, device=device, dtype=torch.float32) + TEXT_ROPE_OFFSET, freqs)
    ang = torch.cat([vis, torch.cat([t, t], dim=-1)])
    return ang.cos(), ang.sin()


class HayaiNet(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.vision_encoder = _VisionEncoder()
        self.decoder = VisualCausalOCRDecoder()

    def fuse(self) -> None:
        for layer in self.decoder.layers:
            layer.fuse()

    def read(self, patches: np.ndarray, nh: int, nw: int, bos: int, stops: tuple[int, ...]
             ) -> tuple[list[int], list[float]]:
        """Greedy reading of one preprocessed crop, as upstream's `_FastEngine.run` with batch 1: the token ids before
        the first stop token, and the probability of every token chosen (the stop's included).

        Prefill: the vision tokens plus the depth fusion's share for layer 0, then BOS; before every decoder layer
        its depth-fusion share is added to the vision positions; vision tokens attend to vision tokens only, BOS to
        all. Then one token a step from the key/value cache, at most MAX_NEW tokens in all."""
        dev = next(self.parameters()).device
        dec = self.decoder
        pixels = torch.from_numpy(patches).to(dev, torch.float32)[None] * (2.0 / 255.0) - 1.0
        last, states = self.vision_encoder.vision_model(pixels, nh, nw)
        ho, wo = (nh + 1) // 2, (nw + 1) // 2
        m = ho * wo
        idx = pool_indices(nh, nw, dev)
        vis = dec.projector(last, idx, ho, wo)
        depth = dec.depth_fusion(states, idx)
        cos, sin = rope_tables(ho, wo, MAX_NEW + 1, dev)

        x = torch.cat([vis, dec.token_embeddings(torch.tensor([[bos]], device=dev))], dim=1)
        allowed = torch.ones(m + 1, m + 1, dtype=torch.bool, device=dev)
        allowed[:m, m] = False  # vision queries do not see the text
        caches = [[None, None] for _ in dec.layers]
        for j, layer in enumerate(dec.layers):
            x = torch.cat([x[:, :m] + depth[j], x[:, m:]], dim=1)
            x = layer(x, cos[:m + 1], sin[:m + 1], caches[j], allowed)
        ids: list[int] = []
        probs: list[float] = []
        h = x[:, -1:]
        for step in range(1, MAX_NEW + 1):
            p = dec.output_head(dec.final_norm(h))[0, -1].float().softmax(-1)
            best, tok = p.max(-1)
            probs.append(float(best))
            tok = int(tok)
            if tok in stops:
                break
            ids.append(tok)
            if step == MAX_NEW:
                break
            h = dec.token_embeddings(torch.tensor([[tok]], device=dev))
            row = m + step  # text position `step` sits after the m vision tokens
            for layer, cache in zip(dec.layers, caches):
                h = layer(h, cos[row:row + 1], sin[row:row + 1], cache, None)
        return ids, probs


# ---------------------------------------------------------------- the reader


class HayaiReader(Reader):
    limit = None  # 128 byte-level BPE tokens, not a fixed number of characters

    def __init__(self, folder: Path):
        from safetensors.torch import load_file
        from tokenizers import Tokenizer

        folder = Path(folder)
        weights = folder / "model.safetensors"
        if not weights.is_file():
            raise SystemExit(f"hayai27: no weights at {weights} (Hayai OCR v2.7 supernova, revision 90fc614...)")
        state = load_file(str(weights))
        unused = ("decoder.ids_norm.", "decoder.ids_head.", "vision_encoder.vision_model.head.")
        state = {k: v for k, v in state.items() if not k.startswith(unused)}
        _refuse_repairs(state)
        net = HayaiNet()
        net.load_state_dict(state, strict=True)
        net.fuse()
        self.net = net.float().eval()

        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        config = json.loads((folder / "tokenizer_config.json").read_text(encoding="utf-8"))

        def token(name: str) -> int:
            i = self.tokenizer.token_to_id(config[name])
            if i is None:
                raise SystemExit(f"hayai27: {name} {config[name]!r} is not in tokenizer.json")
            return i

        # upstream's generate: bos/eos from the tokenizer, pad falling back to eos; it stops at eos or pad
        self.bos = token("bos_token")
        eos = token("eos_token")
        self.stops = (eos, token("pad_token") if config.get("pad_token") else eos)
        self.device = "cpu"

    def to(self, device: str) -> None:
        self.net.to(device)
        self.device = device

    def read(self, image: Image.Image) -> Reading:
        patches, nh, nw = preprocess(image)
        with torch.inference_mode():
            ids, probs = self.net.read(patches, nh, nw, self.bos, self.stops)
        text = self.tokenizer.decode(ids, skip_special_tokens=True)
        return Reading(written(text), float(sum(probs) / len(probs)) if probs else None)


def _refuse_repairs(state: dict) -> None:
    """Upstream's loader (`_sanitize_special_modules`) zeroes or re-initialises (at random, for the depth fusion's
    projection) the projector's and the depth fusion's parameters when they are not finite or exceed fixed bounds.
    The published weights are within them; weights that are not would read differently there: refused."""
    bounds = {"decoder.projector.dw_weight": 10.0, "decoder.projector.dw_bias": 10.0,
              "decoder.projector.causal_flow.flow_gate": 10.0, "decoder.depth_fusion.gamma": 10.0,
              "decoder.depth_fusion.depth_logits": 100.0, "decoder.depth_fusion.wo.weight": 10.0}
    bounds.update({f"decoder.depth_fusion.norms.{i}.weight": 100.0 for i in range(VISION_LAYERS)})
    for name, bound in bounds.items():
        t = state.get(name)
        if t is None or not bool(torch.isfinite(t).all()) or float(t.abs().max()) > bound:
            raise SystemExit(f"hayai27: {name} is missing or out of the range upstream's loader keeps")


@register("hayai27", "JustANormalTinkerer/hayai-ocr-v2.7-supernova: SigLIP2 NaFlex (<=512 patches) + 2x2 projector "
                     "with causal flow + depth fusion + 12-layer GQA decoder, byte BPE, 128 tokens (no fixed "
                     "character limit)")
def _hayai27(_models: Path, candidates: Path) -> Reader:
    return HayaiReader(candidates / FOLDER)
