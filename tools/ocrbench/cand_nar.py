# The network and the reading here are adapted from manga-ocr-nar-preview
# (https://huggingface.co/muscgab/manga-ocr-nar-preview, revision d4c6586d04b451685e56ff6d87bfb6e2e034abbd; files
# manga_ocr_nar/model.py, inference.py, position.py and manga_ocr_nar/upstream/modeling_monkeyocrv2_vision.py), by its
# authors, under the Apache License, Version 2.0: you may not use those parts except in compliance with the License, a
# copy of which is at http://www.apache.org/licenses/LICENSE-2.0. Unless required by applicable law or agreed to in
# writing, software distributed under the License is distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS
# OF ANY KIND, either express or implied. Upstream's encoder is the MonkeyOCRv2-B vision transformer (Apache-2.0, see
# the model's NOTICE.md). Changed from the original: one crop at a time in fp32, images taken from memory only, the
# encoder's packed batches, the MPS kernels, the training loss and the occupancy head (unused when reading) left out.
# The License covers code only: the WEIGHTS are CC BY-NC-SA 4.0 and are never part of this repository.
"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the nar family of line readers as bench candidates.

nar-preview: muscgab/manga-ocr-nar-preview at revision d4c6586d04b451685e56ff6d87bfb6e2e034abbd, rebuilt here in plain
PyTorch from upstream's own code (read as text, never run): a MonkeyOCRv2-B vision encoder (768 wide, 12 layers, 12
heads, patches of 14 px, 2-D rotary positions) and an 8-layer non-autoregressive "R2" decoder (768 wide, 12 heads,
SwiGLU 2048, pre-RMSNorm) whose 129 learnt queries are read off in one pass: 128 characters and the end of the line,
vocabulary 6,816 characters, end id 6,816. 195,953,570 parameters (fp32 783.8 MB). Code Apache-2.0, weights CC BY-NC-SA
4.0, in ``<candidates>/nar-preview/`` (never in the repository).

What differs from the application's own nar reader (`taslation.ocr.nar`, manga-ocr-nar-small) and what is shared:
the encoder's blocks, its RMSNorm (eps 1e-5, from config.json), its patch projection and its rotary layout (the row
and column angles interleaved, the 32 of them repeated over both halves of the 64-wide head) are the same and are
imported from there (`EncRMSNorm`, `_Rotary`, `rotate_half`; the decoder's `RMSNorm`, eps 1e-6, too). Everything else
is nar-preview's own: no fixed budget of 324 patches but Qwen2-VL's resize (below); no depth-fused memory, no null
memory slots and no Fourier positions but one linear projection of the encoder's last (post-normed) layer plus a
learnt 32 x 32 table of positions resized bicubically to the crop's grid (position.py); 129 queries that are learnt
positions alone (no token embedding, no rotary positions, no q/k norms, no residual scales); a classifier of its own
with a bias (not tied to an embedding); no refinement loop. The occupancy head is a training loss's and is not loaded.

Upstream's text normalisation (normalization.py) shapes the TRAINING targets only (three to five dots become one "…",
six or more two, runs of "ー" or "〜" are cut to two, full-width ASCII made half-width, some look-alike marks folded
together); inference.py does not apply it to what the model writes, so it is not applied here either. The model
writes those shapes itself, and `written` turns them into the program's.

Further nar-family readers are meant to register in this module too, below nar-preview, each with its own folder.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import torch
import torch.nn.functional as F
from PIL import Image
from safetensors.torch import load_file
from torch import Tensor, nn

from taslation.ocr.nar import EncRMSNorm, RMSNorm, _Rotary, rotate_half

from . import Reader, Reading, register, written

# ---------------------------------------------------------------- shared by the nar family


def _check_files(folder: Path, names: tuple[str, ...], reader: str) -> None:
    missing = [name for name in names if not (folder / name).is_file()]
    if missing:
        raise SystemExit(f"{reader}: {', '.join(missing)} not found in {folder} (the candidates' weights folder)")


def _slots_text(logits: Tensor, chars: list[str], end: int) -> tuple[str, float | None]:
    """The line of a non-autoregressive pass: *logits* [slots, classes] of one crop, greedy (the argmax of every
    slot), read up to the first *end* id (upstream's inference.py), and the mean of the chosen classes' softmax
    probabilities over the slots read and the end's slot (it says the line ends there)."""
    best, ids = logits.float().softmax(-1).max(-1)
    ids, best = ids.tolist(), best.tolist()
    n = ids.index(end) if end in ids else len(ids)
    text = "".join(chars[i] for i in ids[:n] if 0 <= i < end)
    sure = best[:n + 1] if n < len(ids) else best[:n]
    return text, (float(sum(sure) / len(sure)) if sure else None)


# ---------------------------------------------------------------- nar-preview (model.py, inference.py, position.py)

PREVIEW_DIR = "nar-preview"
PREVIEW_FILES = ("model.safetensors", "nar_vocabulary.json", "model_manifest.json")
QUERIES, EOS = 129, 6816  # 128 characters and the end; the vocabulary's 6,816 characters are ids 0..6815
ENC_DIM, ENC_HEADS, ENC_FFN, ENC_LAYERS, PATCH = 768, 12, 3072, 12, 14
DEC_DIM, DEC_HEADS, DEC_FFN, DEC_LAYERS, POS_GRID = 768, 12, 2048, 8, 32
UNUSED = ("occupancy_head.weight", "occupancy_head.bias")  # a training loss's head; inference.py reads "logits" only
CLIP_MEAN = [0.48145466, 0.4578275, 0.40821073]
CLIP_STD = [0.26862954, 0.26130258, 0.27577711]


class _Attn(nn.Module):
    def __init__(self):
        super().__init__()
        self.qkv, self.proj = nn.Linear(ENC_DIM, 3 * ENC_DIM, bias=False), nn.Linear(ENC_DIM, ENC_DIM, bias=False)


class _Mlp(nn.Module):
    """MonkeyOCRv2's SwiGLU: fc2(silu(fc1 x) * fc3 x), no biases (config.json "use_bias": false)."""

    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(ENC_DIM, ENC_FFN, bias=False)
        self.fc2 = nn.Linear(ENC_FFN, ENC_DIM, bias=False)
        self.fc3 = nn.Linear(ENC_DIM, ENC_FFN, bias=False)


class _VitBlock(nn.Module):
    def __init__(self):
        super().__init__()
        self.attn, self.mlp = _Attn(), _Mlp()
        self.norm1, self.norm2 = EncRMSNorm(ENC_DIM), EncRMSNorm(ENC_DIM)


class _Patchifier(nn.Module):
    def __init__(self):
        super().__init__()
        self.proj = nn.Conv2d(3, ENC_DIM, kernel_size=PATCH, stride=PATCH)  # (with a bias: nn.Conv2d's default)
        self.norm = EncRMSNorm(ENC_DIM)


class _PatchEmbed(nn.Module):
    def __init__(self):
        super().__init__()
        self.patchifier = _Patchifier()


class _Encoder(nn.Module):
    """MonkeyOCRv2VisionTransformer as the release builds it (model.py: build_local_encoder_from_config), names as in
    the weights' file ("encoder.*")."""

    def __init__(self):
        super().__init__()
        self.patch_embed = _PatchEmbed()
        self.rotary_pos_emb = _Rotary(ENC_DIM // ENC_HEADS // 2)
        self.blocks = nn.ModuleList(_VitBlock() for _ in range(ENC_LAYERS))
        self.post_trunk_norm = EncRMSNorm(ENC_DIM)


class _SelfAttention(nn.Module):
    def __init__(self):
        super().__init__()
        self.qkv, self.output = nn.Linear(DEC_DIM, 3 * DEC_DIM, bias=False), nn.Linear(DEC_DIM, DEC_DIM, bias=False)


class _CrossAttention(nn.Module):
    def __init__(self):
        super().__init__()
        self.q, self.kv = nn.Linear(DEC_DIM, DEC_DIM, bias=False), nn.Linear(DEC_DIM, 2 * DEC_DIM, bias=False)
        self.output = nn.Linear(DEC_DIM, DEC_DIM, bias=False)


class _SwiGLU(nn.Module):
    def __init__(self):
        super().__init__()
        self.gate_up, self.down = nn.Linear(DEC_DIM, 2 * DEC_FFN, bias=False), nn.Linear(DEC_FFN, DEC_DIM, bias=False)


class _DecoderBlock(nn.Module):
    def __init__(self):
        super().__init__()
        self.self_norm, self.self_attention = RMSNorm(DEC_DIM), _SelfAttention()
        self.cross_norm, self.cross_attention = RMSNorm(DEC_DIM), _CrossAttention()
        self.ffn_norm, self.ffn = RMSNorm(DEC_DIM), _SwiGLU()


def _heads(x: Tensor, n: int) -> Tensor:
    """[B, S, n * hd] -> [B, n, S, hd]."""
    return x.view(x.shape[0], x.shape[1], n, -1).transpose(1, 2)


def _merged(x: Tensor) -> Tensor:
    """[B, n, S, hd] -> [B, S, n * hd]."""
    return x.transpose(1, 2).reshape(x.shape[0], x.shape[2], -1)


class PreviewNet(nn.Module):
    """MonkeyQ129OCR (model.py) for one crop at a time; the dropouts of training are identities when reading and are
    left out."""

    def __init__(self):
        super().__init__()
        self.encoder = _Encoder()
        self.memory_projection = nn.Linear(ENC_DIM, DEC_DIM, bias=False)
        self.spatial_position = nn.Parameter(torch.zeros(1, POS_GRID * POS_GRID, DEC_DIM))
        self.query_position = nn.Parameter(torch.zeros(1, QUERIES, DEC_DIM))
        self.decoder = nn.ModuleList(_DecoderBlock() for _ in range(DEC_LAYERS))
        self.final_norm = RMSNorm(DEC_DIM)
        self.classifier = nn.Linear(DEC_DIM, EOS + 1, bias=True)

    def encode(self, pixels: Tensor, h: int, w: int) -> Tensor:
        """*pixels* [h * w, 588]: the patches in Qwen2-VL's packed order (2 x 2 blocks of patches, row by row of
        blocks), each patch's 3 x 14 x 14 values channel first -> the encoder's last layer, post-normed, [h * w, 768]
        in the same order.

        The patch projection is upstream's LinearPatchEmbed (the 14 x 14 convolution as one matrix product, with its
        bias), then RMSNorm. The rotary positions are MonkeyOCRv2's rot_pos_emb ("mrope-i"): each patch's row and
        column (get_pos_ids_by_grid, in the packed order) index a table of 16 angles each, interleaved row, column,
        row, ... into 32, and apply_rotary_pos_emb_vision repeats them over both halves of the head (rotate_half pairs
        dimension i with i + 32). One image: every patch attends to every other (ImageIsolatedSDPA with one group)."""
        enc = self.encoder
        pe = enc.patch_embed.patchifier
        x = pe.norm(F.linear(pixels, pe.proj.weight.flatten(1), pe.proj.bias))
        rows = torch.arange(h).view(h // 2, 2, 1, 1).expand(h // 2, 2, w // 2, 2).permute(0, 2, 1, 3).flatten()
        cols = torch.arange(w).view(1, 1, w // 2, 2).expand(h // 2, 2, w // 2, 2).permute(0, 2, 1, 3).flatten()
        table = enc.rotary_pos_emb(max(h, w))
        emb = torch.stack((table[rows.to(table.device)], table[cols.to(table.device)]), -1).flatten(-2)  # [N, 32]
        cos = torch.cat((emb.cos(), emb.cos()), -1)[:, None]  # [N, 1, 64]: broadcast over the heads
        sin = torch.cat((emb.sin(), emb.sin()), -1)[:, None]
        n = x.shape[0]
        for blk in enc.blocks:
            q, k, v = blk.attn.qkv(blk.norm1(x)).view(n, 3, ENC_HEADS, -1).unbind(1)  # each [N, heads, 64]
            q = q * cos + rotate_half(q) * sin
            k = k * cos + rotate_half(k) * sin
            att = F.scaled_dot_product_attention(q.transpose(0, 1)[None], k.transpose(0, 1)[None],
                                                 v.transpose(0, 1)[None])  # [1, heads, N, 64]
            x = x + blk.attn.proj(att[0].transpose(0, 1).reshape(n, ENC_DIM))
            y = blk.norm2(x)
            x = x + blk.mlp.fc2(F.silu(blk.mlp.fc1(y)) * blk.mlp.fc3(y))
        return enc.post_trunk_norm(x)

    def forward(self, pixels: Tensor, h: int, w: int) -> Tensor:
        """*pixels* as `encode` takes them, (h, w) the patch grid (both even) -> logits [129, 6817]."""
        visual = self.encode(pixels, h, w)
        projected = self.memory_projection(visual)
        # packed_to_raster: the packed order back to row-major patches, then the position table, a 32 x 32 grid,
        # resized to (h, w) by torch's bicubic interpolation (align_corners False), added (_interpolate_2d_pos)
        raster = projected.reshape(h // 2, w // 2, 2, 2, -1).permute(0, 2, 1, 3, 4).reshape(h * w, -1)
        table = self.spatial_position.transpose(1, 2).reshape(1, DEC_DIM, POS_GRID, POS_GRID)
        position = F.interpolate(table, size=(h, w), mode="bicubic", align_corners=False).flatten(2).transpose(1, 2)
        memory = (raster + position[0])[None]  # [1, M, 768]; one crop, so every memory slot is valid: no mask
        s = self.query_position  # [1, 129, 768]
        for blk in self.decoder:
            y = blk.self_norm(s)
            q, k, v = blk.self_attention.qkv(y).view(1, QUERIES, 3, DEC_HEADS, -1).permute(2, 0, 3, 1, 4).unbind(0)
            s = s + blk.self_attention.output(_merged(F.scaled_dot_product_attention(q, k, v)))
            ca = blk.cross_attention
            q = _heads(ca.q(blk.cross_norm(s)), DEC_HEADS)
            k, v = ca.kv(memory).view(1, memory.shape[1], 2, DEC_HEADS, -1).permute(2, 0, 3, 1, 4).unbind(0)
            s = s + ca.output(_merged(F.scaled_dot_product_attention(q, k, v)))
            gate, up = blk.ffn.gate_up(blk.ffn_norm(s)).chunk(2, -1)
            s = s + blk.ffn.down(F.silu(gate) * up)
        return self.classifier(self.final_norm(s))[0]


class NarPreviewReader(Reader):
    """nar-preview read as upstream's MangaOCRNar.predict reads (inference.py), greedy, one crop at a time, fp32."""

    limit = 128

    def __init__(self, folder: Path):
        folder = Path(folder)
        _check_files(folder, PREVIEW_FILES, "nar-preview")
        manifest = json.loads((folder / "model_manifest.json").read_text(encoding="utf-8"))
        weights, vocab = folder / manifest["model"]["filename"], folder / "nar_vocabulary.json"
        # upstream also hashes the weights against the manifest; their size is checked here (the folder was checked
        # when it was fetched), the vocabulary's hash and length as upstream checks them
        if weights.stat().st_size != manifest["model"]["bytes"]:
            raise SystemExit(f"nar-preview: {weights} is not the size model_manifest.json gives")
        raw = vocab.read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest["contract"]["vocab_sha256"]:
            raise SystemExit(f"nar-preview: {vocab} does not match model_manifest.json")
        self.chars = json.loads(raw.decode("utf-8"))["characters"]
        if len(self.chars) != EOS or len(set(self.chars)) != EOS:
            raise SystemExit(f"nar-preview: {vocab} is not a vocabulary of {EOS} characters")
        net = PreviewNet()
        net.load_state_dict({k: v for k, v in load_file(str(weights)).items() if k not in UNUSED}, strict=True)
        self.net = net.float().eval()
        self.min_pixels = int(manifest["contract"]["image_min_pixels"])  # 50,176 = 224 x 224
        self.max_pixels = int(manifest["contract"]["image_max_pixels"])  # 200,704 = 448 x 448
        from transformers.models.qwen2_vl.image_processing_qwen2_vl import Qwen2VLImageProcessor

        # Preprocessing: upstream's make_image_processor (model.py), the same transformers class with the same
        # arguments, built from them alone (nothing loaded): the crop converted to RGB (grey and RGBA alike, alpha
        # dropped), resized with its aspect kept to sides that are multiples of 28 px and an area within 224^2..448^2
        # (smart_resize: each side rounded to 28, then scaled down or up as a whole where the area is out of range),
        # bicubic (in the transformers installed, 5.24: torchvision's antialiased bicubic on the uint8 image), no
        # padding, scaled to [0, 1] and normalised with CLIP's mean and std, cut into 14 x 14 patches in Qwen2-VL's
        # packed order (2 x 2 blocks), one temporal frame.
        self.processor = Qwen2VLImageProcessor(min_pixels=self.min_pixels, max_pixels=self.max_pixels, patch_size=14,
                                               temporal_patch_size=1, merge_size=2, image_mean=CLIP_MEAN,
                                               image_std=CLIP_STD, do_convert_rgb=True)

    def to(self, device: str) -> None:
        self.net.to(device)
        self.device = device

    def read(self, image: Image.Image) -> Reading:
        if max(image.size) / max(1, min(image.size)) > 200:
            # smart_resize refuses an aspect ratio over 200 (upstream's predict raises); read as nothing here
            return Reading("", None)
        encoded = self.processor(images=[image.convert("RGB")], return_tensors="pt")
        _t, h, w = (int(v) for v in encoded["image_grid_thw"][0])
        with torch.inference_mode():
            logits = self.net(encoded["pixel_values"].to(self.device, torch.float32), h, w)
            text, conf = _slots_text(logits, self.chars, EOS)
        return Reading(written(text), conf)


@register("nar-preview", "muscgab/manga-ocr-nar-preview: MonkeyOCRv2-B encoder + 8-layer non-autoregressive R2 "
                         "decoder, 129 queries in one pass, 128 characters")
def _nar_preview(_models: Path, candidates: Path) -> Reader:
    return NarPreviewReader(candidates / PREVIEW_DIR)


# ---------------------------------------------------------------- nar-small-distil and nar-looped-e4
#
# nar-small-distil (muscgab/manga-ocr-nar-small-distil, revision 573f07297d851cb4d192ebb0d35180a33536c142) and
# mangaocr-nar-looped-e4-exp (muscgab/mangaocr-nar-looped-e4-exp, revision 07247b1a029e1eb3f8f18d1140d12af2b596874f):
# the application's nar-small network (`taslation.ocr.nar`, adapted from manga-ocr-nar-small under the Apache License,
# Version 2.0, as that file's header says) at other sizes, read off the weights' shapes, and, for the looped one,
# upstream's loops (its model.py, Apache-2.0, read as text): its 4 decoder blocks run 3 times, each step j = 4n + i
# (loop n, block i) with norms and residual scales of its own (``cond[j]``) and a memory of its own; loop n >= 2 starts
# from final_norm_{n-1}(s) + inject_{n-1} * s0 + loop_emb_{n-1}, and the text is read after the last loop. The distilled
# one has a 6-layer encoder and a 384-wide decoder; its int8 activation scales (``act_quant``) belong to its ONNX
# variants and are not used (the weights are fp32). The preprocessing is nar-small's (324 patches of 14 px, padded with
# the border's median colour). Code Apache-2.0; WEIGHTS CC BY-NC-SA 4.0, never part of this repository.

_SMALL_UNUSED = ("occ.weight", "occ.bias")


def _qdq(x: Tensor, scale: float, zero: float) -> Tensor:
    """*x* through a uint8 per-tensor quantiser, quantised and dequantised in fp32."""
    return ((torch.round(x.float() / scale) + zero).clamp(0, 255) - zero).mul(scale).to(x.dtype)


def _module(**children: nn.Module) -> nn.Module:
    m = nn.Module()
    for name, child in children.items():
        setattr(m, name, child)
    return m


class _SmallNet(nn.Module):
    """nar-small's network at the sizes of *weights*, with *loops* passes of its decoder blocks."""

    def __init__(self, weights: dict[str, Tensor], loops: int):
        super().__init__()
        enc = weights["encoder.vit.post_trunk_norm.weight"].shape[0]
        enc_layers = weights["memory.depth_logits"].shape[1]
        enc_ffn = weights["encoder.vit.blocks.0.mlp.fc1.weight"].shape[0]
        d = weights["slot_pos"].shape[1]
        layers = len({k.split(".")[1] for k in weights if k.startswith("blocks.")})
        ffn = weights["blocks.0.down.weight"].shape[1]
        heads = d // weights["blocks.0.sq.weight"].shape[0]
        self.enc, self.enc_heads = enc, enc // 64
        self.loops, self.layers = loops, layers
        self.slots, self.classes = weights["slot_pos"].shape[0], weights["bias"].shape[0]
        blocks = nn.ModuleList()
        for _ in range(enc_layers):
            blocks.append(_module(
                attn=_module(qkv=nn.Linear(enc, 3 * enc, bias=False), proj=nn.Linear(enc, enc, bias=False)),
                mlp=_module(fc1=nn.Linear(enc, enc_ffn, bias=False), fc2=nn.Linear(enc_ffn, enc, bias=False),
                            fc3=nn.Linear(enc, enc_ffn, bias=False)),
                norm1=EncRMSNorm(enc), norm2=EncRMSNorm(enc)))
        patchifier = _module(proj=nn.Conv2d(3, enc, kernel_size=14, stride=14), norm=EncRMSNorm(enc))
        self.encoder = _module(vit=_module(patch_embed=_module(patchifier=patchifier),
                                           rotary_pos_emb=_Rotary(enc // self.enc_heads // 2), blocks=blocks,
                                           post_trunk_norm=EncRMSNorm(enc)))
        steps = loops * layers
        self.memory = _module(
            bridge=nn.Sequential(RMSNorm(enc), nn.Linear(enc, 1024, bias=False), nn.GELU(),
                                 nn.Linear(1024, d, bias=False), RMSNorm(d)),
            pos=nn.Linear(32, d, bias=False), norms=nn.ModuleList(RMSNorm(enc) for _ in range(enc_layers)),
            wo=nn.Linear(enc, d, bias=False))
        self.memory.null = nn.Parameter(torch.zeros(2, d))
        self.memory.gamma = nn.Parameter(torch.zeros(steps, d))
        self.memory.depth_logits = nn.Parameter(torch.zeros(steps, enc_layers))
        self.blocks = nn.ModuleList()
        for _ in range(layers):
            blk = _module(qkv=nn.Linear(d, 3 * d, bias=False), o1=nn.Linear(d, d, bias=False),
                          q=nn.Linear(d, d, bias=False), kv=nn.Linear(d, 2 * d, bias=False),
                          o2=nn.Linear(d, d, bias=False), sq=RMSNorm(d // heads), sk=RMSNorm(d // heads),
                          cq=RMSNorm(d // heads), ck=RMSNorm(d // heads), gate_up=nn.Linear(d, 2 * ffn, bias=False),
                          down=nn.Linear(ffn, d, bias=False))
            blk.h, blk.hd = heads, d // heads
            self.blocks.append(blk)
        self.cond = nn.ModuleList()
        for _ in range(steps):
            c = _module(n1=RMSNorm(d), n2=RMSNorm(d), n3=RMSNorm(d))
            c.s1, c.s2, c.s3 = (nn.Parameter(torch.ones(d)) for _ in range(3))
            self.cond.append(c)
        self.final_norms = nn.ModuleList(RMSNorm(d) for _ in range(loops))
        self.inject = nn.Parameter(torch.zeros(max(1, loops - 1), d))  # (nar-small's one row is a training value)
        self.loop_emb = nn.Parameter(torch.zeros(max(1, loops - 1), d))
        self.slot_pos = nn.Parameter(torch.zeros(self.slots, d))
        self.tok = nn.Embedding(self.classes + 1, d)  # the characters, the end of the text and BLANK (input only)
        self.bias = nn.Parameter(torch.zeros(self.classes))
        self.head_q: tuple[float, float] | None = None  # (the distilled one's output head's input quantiser)
        hd = d // heads
        inv = 1.0 / (10000 ** (torch.arange(0, hd // 2, 2).float() / (hd // 2)))
        ang = torch.outer(torch.arange(self.slots).float(), inv)
        self.register_buffer("rope_cos", torch.cat((ang, ang), -1).cos()[None, None], persistent=False)
        self.register_buffer("rope_sin", torch.cat((ang, ang), -1).sin()[None, None], persistent=False)

    @staticmethod
    def _split(blk: nn.Module, x: Tensor) -> Tensor:
        return x.view(x.shape[0], x.shape[1], blk.h, blk.hd).transpose(1, 2)

    def forward(self, P: Tensor, V: Tensor, R: Tensor, C: Tensor, H: Tensor, W: Tensor) -> Tensor:
        """As `taslation.ocr.nar.NarNet.forward` (and upstream's looped decode) -> logits [B, slots, classes] after
        the last loop."""
        from taslation.ocr.nar import Memory, _rope

        vit, mem = self.encoder.vit, self.memory
        B, N, _ = P.shape
        pe = vit.patch_embed.patchifier
        x = pe.norm(F.linear(P, pe.proj.weight.flatten(1), pe.proj.bias))
        table = vit.rotary_pos_emb(N + 1)
        emb = torch.stack((table[R], table[C]), -1).flatten(-2)
        cos = torch.cat((emb.cos(), emb.cos()), -1)[:, :, None]
        sin = torch.cat((emb.sin(), emb.sin()), -1)[:, :, None]
        mask = V[:, None, None, :]
        hd = self.enc // self.enc_heads
        states = [x]
        for blk in vit.blocks:
            q, k, v = blk.attn.qkv(blk.norm1(x)).view(B, N, 3, self.enc_heads, hd).unbind(2)
            q, k = q * cos + rotate_half(q) * sin, k * cos + rotate_half(k) * sin
            att = F.scaled_dot_product_attention(q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2),
                                                 attn_mask=mask)
            x = x + blk.attn.proj(att.transpose(1, 2).reshape(B, N, self.enc))
            h = blk.norm2(x)
            x = x + blk.mlp.fc2(F.silu(blk.mlp.fc1(h)) * blk.mlp.fc3(h))
            states.append(x)
        states[-1] = vit.post_trunk_norm(x)
        base = mem.bridge(states[-1]) + mem.pos(Memory.fourier(R, C, H, W))
        stacked = torch.stack([nm(s) for nm, s in zip(mem.norms, states[:-1])], 0)
        f = torch.einsum("jl,lbnd->jbnd", mem.depth_logits.softmax(-1), stacked)
        mems = base[None] + mem.gamma[:, None, None] * mem.wo(f)
        mems = torch.cat((mem.null.expand(mems.shape[0], B, -1, -1), mems), 2)
        kvs = []
        for j, m in enumerate(mems.unbind(0)):
            blk = self.blocks[j % self.layers]
            k, v = blk.kv(m).chunk(2, -1)
            kvs.append((blk.ck(self._split(blk, k)), self._split(blk, v)))
        km = torch.cat((torch.ones(B, 2, dtype=torch.bool, device=V.device), V), 1)[:, None, None, :]
        s0 = (self.slot_pos + self.tok.weight[self.classes]).expand(B, -1, -1)
        S, Dm = s0.shape[1], s0.shape[2]
        s, hidden = s0, s0
        for n in range(self.loops):
            if n > 0:
                s = hidden + self.inject[n - 1] * s0 + self.loop_emb[n - 1]
            for i, blk in enumerate(self.blocks):
                c, kv = self.cond[n * self.layers + i], kvs[n * self.layers + i]
                half = blk.hd // 2
                q, k, v = blk.qkv(c.n1(s)).chunk(3, -1)
                q, k, v = blk.sq(self._split(blk, q)), blk.sk(self._split(blk, k)), self._split(blk, v)
                att = F.scaled_dot_product_attention(_rope(q, self.rope_cos, self.rope_sin, half),
                                                     _rope(k, self.rope_cos, self.rope_sin, half), v)
                s = s + c.s1 * blk.o1(att.transpose(1, 2).reshape(B, S, Dm))
                q = blk.cq(self._split(blk, blk.q(c.n2(s))))
                att = F.scaled_dot_product_attention(q, *kv, attn_mask=km)
                s = s + c.s2 * blk.o2(att.transpose(1, 2).reshape(B, S, Dm))
                g, u = blk.gate_up(c.n3(s)).chunk(2, -1)
                s = s + c.s3 * blk.down(F.silu(g) * u)
            hidden = self.final_norms[n](s)
        if self.head_q is not None:
            hidden = _qdq(hidden, *self.head_q)
        return F.linear(hidden, self.tok.weight[:self.classes]) + self.bias


class NarSmallFamilyReader(Reader):
    limit = 64

    def __init__(self, folder: Path, loops: int, label: str):
        from taslation.ocr.nar import VOCAB

        _check_files(folder, ("model.safetensors", "config.json", VOCAB), label)
        cfg = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        if cfg.get("loops", 1) != loops or cfg.get("fit", "pad") != "pad" or cfg.get("budgets", [324]) != [324]:
            raise SystemExit(f"{label}: unexpected config {cfg.get('loops')}, {cfg.get('fit')}, {cfg.get('budgets')}")
        weights = {k: v for k, v in load_file(str(folder / "model.safetensors")).items() if k not in _SMALL_UNUSED}
        net = _SmallNet(weights, loops)
        if loops == 1:  # nar-small's "inject" and "loop_emb" are training values; the module keeps its own zeros
            weights["inject"], weights["loop_emb"] = net.inject.detach().clone(), net.loop_emb.detach().clone()
        net.load_state_dict(weights, strict=True)
        modules = dict(net.named_modules())
        for name, eps in cfg.get("reparam", {}).get("norm_eps", {}).items():
            modules[name].eps = eps
        # The distilled one was trained with int8 quantisation: the input of every Linear its config names passes
        # through a uint8 quantiser, quantised and dequantised in fp32 (upstream's QLin and qdq), and so does the output
        # head's ("head"); without them it reads some 15 points worse.
        for name, (scale, zero) in (cfg.get("act_quant") or {}).items():
            if name == "head":
                net.head_q = (scale, zero)
            else:
                modules[name].register_forward_pre_hook(
                    lambda _m, args, s=scale, z=zero: (_qdq(args[0], s, z), *args[1:]))
        self.net = net.float().eval()
        self.chars = json.loads((folder / VOCAB).read_text(encoding="utf-8"))["characters"]
        self.limit = net.slots - 1

    def to(self, device: str) -> None:
        self.net.to(device)
        self.device = device

    def read(self, image: Image.Image) -> Reading:
        from taslation.ocr.nar import preprocess

        patches, valid, rows, cols, h, w = preprocess(image)
        dev = self.device
        with torch.inference_mode():
            logits = self.net(*(torch.from_numpy(a)[None].to(dev) for a in (patches, valid, rows, cols)),
                              torch.tensor([h], device=dev), torch.tensor([w], device=dev))
            text, conf = _slots_text(logits[0], self.chars, len(self.chars))
        return Reading(written(text), conf)


@register("nar-distil", "muscgab/manga-ocr-nar-small-distil: nar-small distilled, 6-layer encoder, 384-wide decoder, "
                        "64 characters")
def _nar_distil(_models: Path, candidates: Path) -> Reader:
    return NarSmallFamilyReader(candidates / "nar-small-distil", 1, "nar-distil")


@register("nar-looped", "muscgab/mangaocr-nar-looped-e4-exp: nar-small's 4 decoder blocks run 3 times, 64 characters")
def _nar_looped(_models: Path, candidates: Path) -> Reader:
    return NarSmallFamilyReader(candidates / "nar-looped-e4", 3, "nar-looped")
