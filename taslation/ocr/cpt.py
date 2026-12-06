# The network and the preprocessing here are adapted from manga-ocr-CPT (https://github.com/muscgab/manga-ocr-CPT, files
# manga_ocr_cpt/model.py and preprocess.py, the code of the model manga-ocr-base-CPT-flex), by its authors, under the
# Apache License, Version 2.0: you may not use those parts except in compliance with the License, a copy of which is in
# docs/licenses/Apache-2.0-manga-ocr-CPT.txt and at http://www.apache.org/licenses/LICENSE-2.0. Unless required by
# applicable law or agreed to in writing, software distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# Changed from the original: one crop at a time in fp32 - on the CPU, or on the GPU where `taslation.ocr.place` puts
# it, with a crop's position rows computed on the CPU for either -, images taken from memory only, the "aspect" input
# alone for the model manga-ocr-base-CPT-flex; upstream's own GPU paths and its "square" input are left out.
# Not from upstream's code: the square input of manga-ocr-base-CPT (`square`) and the reading of its tensors under
# transformers' names (`from_ved`), written here from that model's published configuration (config.json,
# preprocessor_config.json, generation_config.json: a ViT-B/16 at 224 x 224, Pillow's bilinear filter, mean and
# standard deviation 0.5, greedy decoding to at most 300 tokens); its repository holds no code.
# The License covers code only: the WEIGHTS are CC BY-NC-SA 4.0 and are not part of this repository.
"""manga-ocr-base-CPT, the third reader: the mangaOCR architecture, a sequence reader.

A ViT-B/16 encoder over at most 196 patches and a two-layer BERT decoder with cross-attention, written in plain PyTorch
on the weights in the model's model.safetensors; no transformers. It writes the line out character by character, and
so can lose its way in a long one: `taslation.ocr.readers` says how it is used. Token ids: 0 pad, 1 unk, 2 start,
3 end, 4 mask, 5 + i = character i. Imports torch: `taslation.ocr.readers` imports this file when it loads the models.

Two models of that network are read here, one `CptNet` for both, told apart by their tensors' names (`kind_of`):

* manga-ocr-base-CPT (`SQUARE`; `config.OCR_CPT`, the third reader since 2026-12-07): its tensors under the names of
  transformers' VisionEncoderDecoderModel (ViTModel and BertLMHeadModel), read under ours (`from_ved`); the crop
  squeezed to 224 x 224, its aspect not kept (`square`: 14 x 14 patches, as manga-ocr reads); its vocabulary BERT's
  vocab.txt (`ved_characters`: the five special tokens, then the same 6,817 characters as CPT-flex's); lines up to
  298 characters (`VED_MAX_NEW`, its generation config's 300 tokens with the start and the end);
* manga-ocr-base-CPT-flex (`FLEX`; `config.OCR_CPT_FLEX`, the third reader before it): its own names, the crop fitted
  with its aspect kept to at most 196 patches (`preprocess`), nar_vocabulary_6817.json, lines up to 64 characters
  (`MAX_NEW`). Read only where an earlier version installed it and manga-ocr-base-CPT is not there yet
  (`config.third_reader`).

The one network reads the first as transformers' own classes read it and the second as before (2026-12-07, on the CPU:
manga-ocr-base-CPT gave the same text as transformers' VisionEncoderDecoderModel with greedy decoding on all 397 of
every 4th annotated box of the sample set and on all 40 crops of four boxes joined side by side, 23 of them over 64
characters and the longest 89; CPT-flex the same text as this file before the change on the 397: docs/DEVELOPMENT.md).

On the CPU, and on the GPU where the judgement at the start has room for it (`taslation.ocr.place`, the part
``place.CPT``; `CptEngine` is a `place.DeviceModels`): the GPU's copy is the CPU's weights copied as they are
(`CptNet.to`, one tensor for the tied input and output embedding there too), every tensor of a read is made on the
weights' device, and the position rows of a crop's grid are the CPU's (`CptNet.pe`: their bicubic interpolation done
there, cached there; the square's 14 x 14 grid is the table itself) copied over with the crop, so that the GPU reads
the same inputs as the CPU. In fp32 there too. Its decoding is the plain pass on either device, no CUDA graph: a line
ends at its end token, so the steps differ from line to line. One crop a call: the pipeline asks it of a region only
once that region's other two readings differ, and the region's line goes to the translator once it is settled
(`taslation.ocr.readers`).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from safetensors.torch import load_file
from torch import Tensor

from .place import DeviceModels

D, HEADS, EPS = 768, 12, 1e-12
ENC_LAYERS, DEC_LAYERS = 12, 2
START, END, NSPEC = 2, 3, 5
MAX_NEW = 65  # CPT-flex: at most 64 characters + end
VOCAB = "nar_vocabulary_6817.json"  # CPT-flex's characters
# manga-ocr-base-CPT: its generation config's max_length 300 counts the start token, so at most 298 characters + end
VED_MAX_NEW = 299
VED_VOCAB = "vocab.txt"
VED_SPECIAL = ("[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]")  # ids 0-4: pad, unk, start, end, mask as above
SQUARE, FLEX = "square", "flex"  # the two models' kinds (`kind_of`)

# ---------------------------------------------------------------- preprocessing (preprocess.py)

BUDGET, PATCH, FEAT = 196, 16, 768
SIDE = 224  # manga-ocr-base-CPT's input: a square of 14 x 14 patches


def grid(height: int, width: int, budget: int = BUDGET) -> tuple[float, int, int]:
    """Largest uniform scale s with ceil(H*s/16) * ceil(W*s/16) <= budget -> (s, grid h, grid w)."""
    lo, hi = 1e-4, 1000.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if math.ceil(height * mid / PATCH) * math.ceil(width * mid / PATCH) <= budget:
            lo = mid
        else:
            hi = mid
    return lo, math.ceil(height * lo / PATCH), math.ceil(width * lo / PATCH)


def preprocess(image: Image.Image) -> tuple[np.ndarray, np.ndarray, int, int]:
    """The crop in grey, fitted with its aspect kept to a grid of at most 196 patches of 16 x 16 px (Pillow bilinear),
    at the top left, the rest filled with the median value of the resized image's border, normalised to [-1, 1]
    -> patches [196, 768], valid [196], grid height and width."""
    image = image.convert("L").convert("RGB")
    s, gh, gw = grid(image.height, image.width)
    rw, rh = max(1, min(gw * PATCH, round(image.width * s))), max(1, min(gh * PATCH, round(image.height * s)))
    small = np.asarray(image.resize((rw, rh), Image.Resampling.BILINEAR), np.uint8)
    border = np.concatenate([small[0], small[-1], small[:, 0], small[:, -1]])
    canvas = np.empty((gh * PATCH, gw * PATCH, 3), np.uint8)
    canvas[:] = np.median(border, axis=0).astype(np.uint8)
    canvas[:rh, :rw] = small
    arr = (canvas.astype(np.float32) / 255.0 - 0.5) / 0.5
    n = gh * gw
    patches = np.zeros((BUDGET, FEAT), np.float32)
    patches[:n] = arr.reshape(gh, PATCH, gw, PATCH, 3).transpose(0, 2, 4, 1, 3).reshape(n, -1)
    valid = np.zeros(BUDGET, bool)
    valid[:n] = True
    return patches, valid, gh, gw


def square(image: Image.Image) -> tuple[np.ndarray, np.ndarray, int, int]:
    """manga-ocr-base-CPT's input (not upstream's code: its preprocessor_config.json, and manga-ocr's way of reading):
    the crop in grey, back to RGB, squeezed to 224 x 224 with Pillow's bilinear filter (its aspect not kept),
    normalised to [-1, 1] -> patches [196, 768] in the order the encoder's 16 x 16 convolution takes them (channel,
    row, column), valid [196] (all), grid height and width (14, 14)."""
    rgb = image.convert("L").convert("RGB").resize((SIDE, SIDE), Image.Resampling.BILINEAR)
    arr = (np.asarray(rgb, np.float32) / 255.0 - 0.5) / 0.5
    g = SIDE // PATCH
    patches = np.ascontiguousarray(arr.reshape(g, PATCH, g, PATCH, 3).transpose(0, 2, 4, 1, 3).reshape(g * g, -1))
    return patches, np.ones(BUDGET, bool), g, g


# ---------------------------------------------------------------- the tensors of each model


def kind_of(w: dict[str, Tensor]) -> str:
    """`FLEX` for CPT-flex's tensors (named as `CptNet` reads them), `SQUARE` for manga-ocr-base-CPT's (transformers'
    names); ValueError for anything else."""
    if "enc.patch.weight" in w:
        return FLEX
    if all(name in w for name in ("encoder.embeddings.patch_embeddings.projection.weight",
                                  "decoder.bert.embeddings.word_embeddings.weight")):
        return SQUARE
    raise ValueError("model.safetensors holds neither manga-ocr-base-CPT's nor manga-ocr-base-CPT-flex's tensors")


_ENC = {"ln1": "layernorm_before", "q": "attention.attention.query", "k": "attention.attention.key",
        "v": "attention.attention.value", "o": "attention.output.dense", "ln2": "layernorm_after",
        "f1": "intermediate.dense", "f2": "output.dense"}
_DEC = {"q": "attention.self.query", "k": "attention.self.key", "v": "attention.self.value",
        "o": "attention.output.dense", "ln1": "attention.output.LayerNorm",
        "cq": "crossattention.self.query", "ck": "crossattention.self.key", "cv": "crossattention.self.value",
        "co": "crossattention.output.dense", "ln2": "crossattention.output.LayerNorm",
        "f1": "intermediate.dense", "f2": "output.dense", "ln3": "output.LayerNorm"}


def from_ved(w: dict[str, Tensor]) -> dict[str, Tensor]:
    """manga-ocr-base-CPT's tensors (transformers' VisionEncoderDecoderModel: a ViTModel encoder, a BertLMHeadModel
    decoder with cross-attention) under the names `CptNet` reads. The encoder's 16 x 16 convolution is the linear map
    of a patch flattened as `square` flattens it; the class token, position table and token type 0 lose their batch
    rows. The output layer's weight is the word embedding (tied: the file has none of its own) and its bias the
    output layer's own, cls.predictions.decoder.bias: the file also holds cls.predictions.bias, with other values,
    and transformers then leaves the two untied and reads with the output layer's (as it says when it loads the
    file). The ViT's pooler is not used. ValueError where a tensor is missing or of another shape."""
    e, d = "encoder.", "decoder.bert."
    try:
        out = {
            "enc.patch.weight": w[e + "embeddings.patch_embeddings.projection.weight"].reshape(D, -1),
            "enc.patch.bias": w[e + "embeddings.patch_embeddings.projection.bias"],
            "enc.cls": w[e + "embeddings.cls_token"].reshape(D),
            "enc.pos": w[e + "embeddings.position_embeddings"].reshape(-1, D),
            "enc.ln.weight": w[e + "layernorm.weight"], "enc.ln.bias": w[e + "layernorm.bias"],
            "dec.word": w[d + "embeddings.word_embeddings.weight"],
            "dec.pos": w[d + "embeddings.position_embeddings.weight"],
            "dec.type0": w[d + "embeddings.token_type_embeddings.weight"][0],
            "dec.ln.weight": w[d + "embeddings.LayerNorm.weight"], "dec.ln.bias": w[d + "embeddings.LayerNorm.bias"],
            "dec.head.weight": w["decoder.cls.predictions.transform.dense.weight"],
            "dec.head.bias": w["decoder.cls.predictions.transform.dense.bias"],
            "dec.head_ln.weight": w["decoder.cls.predictions.transform.LayerNorm.weight"],
            "dec.head_ln.bias": w["decoder.cls.predictions.transform.LayerNorm.bias"],
            "dec.out_bias": w["decoder.cls.predictions.decoder.bias"],
        }
        for i in range(ENC_LAYERS):
            for ours, theirs in _ENC.items():
                for part in ("weight", "bias"):
                    out[f"enc.{i}.{ours}.{part}"] = w[f"{e}encoder.layer.{i}.{theirs}.{part}"]
        for i in range(DEC_LAYERS):
            for ours, theirs in _DEC.items():
                for part in ("weight", "bias"):
                    out[f"dec.{i}.{ours}.{part}"] = w[f"{d}encoder.layer.{i}.{theirs}.{part}"]
    except KeyError as missing:
        raise ValueError(f"model.safetensors has no tensor {missing} of manga-ocr-base-CPT") from None
    if (out["enc.patch.weight"].shape != (D, 3 * PATCH * PATCH) or out["enc.pos"].shape != (BUDGET + 1, D)
            or out["dec.out_bias"].shape[0] != out["dec.word"].shape[0] or out["dec.pos"].shape[0] <= VED_MAX_NEW):
        raise ValueError("manga-ocr-base-CPT's tensors are not of the shapes this reader reads")
    return out


def ved_characters(path: Path, vocab_size: int) -> list[str]:
    """manga-ocr-base-CPT's characters from its vocab.txt (one token a line): the five special tokens first
    (`VED_SPECIAL`, checked), then the characters by id - *vocab_size* tokens in all, a trailing empty line not among
    them; a token BERT marks as a word's continuation ("##") read without the mark, as transformers' tokenizer does
    (the file has none). ValueError where the file is not so."""
    tokens = Path(path).read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    if tuple(tokens[:NSPEC]) != VED_SPECIAL or len(tokens) < vocab_size:
        raise ValueError(f"{Path(path).name} is not manga-ocr-base-CPT's vocabulary")
    return [t[2:] if t.startswith("##") and len(t) > 2 else t for t in tokens[NSPEC:vocab_size]]


# ---------------------------------------------------------------- the network (model.py)

Pair = tuple[Tensor, Tensor]


def _lin(x: Tensor, wb: Pair) -> Tensor:
    return F.linear(x, wb[0], wb[1])


def _ln(x: Tensor, wb: Pair) -> Tensor:
    return F.layer_norm(x, (D,), wb[0], wb[1], EPS)


def _heads(x: Tensor, batch: int) -> Tensor:
    return x.view(batch, -1, HEADS, D // HEADS).transpose(1, 2)


class CptNet:
    """The network on tensors named as CPT-flex's are (`from_ved` names manga-ocr-base-CPT's so); *max_new*: the most
    tokens a line is written with, its end among them (`MAX_NEW`, `VED_MAX_NEW`)."""

    def __init__(self, w: dict[str, Tensor], max_new: int = MAX_NEW):
        self.max_new = int(max_new)

        def pair(p: str) -> Pair:
            return w[p + ".weight"].float(), w[p + ".bias"].float()

        self.patch = pair("enc.patch")
        self.cls, self.pos = w["enc.cls"].float(), w["enc.pos"].float()  # [768], [197, 768]
        self.enc = [{n: pair(f"enc.{i}.{n}") for n in ("ln1", "q", "k", "v", "o", "ln2", "f1", "f2")}
                    for i in range(ENC_LAYERS)]
        self.enc_ln = pair("enc.ln")
        self.word, self.posw, self.tt0 = w["dec.word"].float(), w["dec.pos"].float(), w["dec.type0"].float()
        self.ln_e = pair("dec.ln")
        self.dec = [{n: pair(f"dec.{i}.{n}") for n in ("q", "k", "v", "o", "cq", "ck", "cv", "co", "f1", "f2", "ln1", "ln2", "ln3")}
                    for i in range(DEC_LAYERS)]
        self.head_t, self.ln_h = pair("dec.head"), pair("dec.head_ln")
        self.out = (self.word, w["dec.out_bias"].float())  # tied to the input embedding
        self._pe: dict[tuple[int, int], Tensor] = {}

    def to(self, device: str) -> "CptNet":
        """A copy of the network with its weights on *device*, the bits as they are (nothing is recomputed), a tensor
        held in two places (the tied embedding) copied once; the CPU's copy is left as it is. Its position rows are not
        copied: a read takes the CPU's (`pe`)."""
        memo: dict[int, Tensor] = {}
        copy = object.__new__(CptNet)
        copy.__dict__.update({name: _moved(value, device, memo) for name, value in vars(self).items() if name != "_pe"})
        copy._pe = {}
        return copy

    def pe(self, gh: int, gw: int) -> Tensor:
        """Position rows for a gh x gw grid, [196, 768] (zeros on padded patches), cached."""
        key = (gh, gw)
        if key not in self._pe:
            table = self.pos[1:].reshape(14, 14, D).permute(2, 0, 1)[None]
            t = table if key == (14, 14) else F.interpolate(table, size=key, mode="bicubic", align_corners=False)
            out = torch.zeros(196, D)
            out[: gh * gw] = t[0].flatten(1).T
            self._pe[key] = out
        return self._pe[key]

    def encode(self, P: Tensor, V: Tensor, pe: Tensor) -> tuple[Tensor, Tensor]:
        """P [B, 196, 768], V [B, 196] bool, pe [B, 196, 768] -> memory [B, 197, 768], mask [B, 197] bool."""
        B = P.shape[0]
        x = _lin(P, self.patch) + pe
        h = torch.cat([(self.cls + self.pos[0]).expand(B, 1, D), x], 1)
        mask = torch.cat([torch.ones_like(V[:, :1]), V], 1)
        am = mask[:, None, None, :]
        for L in self.enc:
            y = _ln(h, L["ln1"])
            q, k, v = (_heads(_lin(y, L[n]), B) for n in "qkv")
            y = F.scaled_dot_product_attention(q, k, v, attn_mask=am).transpose(1, 2).reshape(B, -1, D)
            h = h + _lin(y, L["o"])
            h = h + _lin(F.gelu(_lin(_ln(h, L["ln2"]), L["f1"])), L["f2"])
        return _ln(h, self.enc_ln), mask

    def step(self, tok: Tensor, pos: Tensor, sk: list[Tensor], sv: list[Tensor], ckv: list[Pair], xm: Tensor,
             live: Tensor) -> Tensor:
        """One greedy decoder step: tok [B] ids being fed, pos [1] their index, sk/sv per layer [B, 12, S, 64] caches
        (written at pos), ckv cross K/V, xm [B, 1, 1, 197] memory mask, live [1, 1, 1, S] cache slots <= pos
        -> logits [B, tokens]."""
        B = tok.shape[0]
        x = _ln(self.word[tok][:, None] + self.posw[pos][None] + self.tt0, self.ln_e)
        for i, L in enumerate(self.dec):
            q, k, v = (_heads(_lin(x, L[n]), B) for n in "qkv")
            sk[i].index_copy_(2, pos, k)
            sv[i].index_copy_(2, pos, v)
            y = F.scaled_dot_product_attention(q, sk[i], sv[i], attn_mask=live)
            x = _ln(_lin(y.transpose(1, 2).reshape(B, 1, D), L["o"]) + x, L["ln1"])
            y = F.scaled_dot_product_attention(_heads(_lin(x, L["cq"]), B), ckv[i][0], ckv[i][1], attn_mask=xm)
            x = _ln(_lin(y.transpose(1, 2).reshape(B, 1, D), L["co"]) + x, L["ln2"])
            x = _ln(_lin(F.gelu(_lin(x, L["f1"])), L["f2"]) + x, L["ln3"])
        return _lin(_ln(F.gelu(_lin(x, self.head_t)), self.ln_h)[:, 0], self.out)

    def greedy(self, P: Tensor, V: Tensor, pe: Tensor) -> list[int]:
        """Greedy decoding of one crop -> ids, at most `max_new`. Every tensor it makes is made on the device of
        *P*, which is the network's (the step's index a view of the slots', so that no step copies one over)."""
        mem, mask = self.encode(P, V, pe)
        device = mem.device
        steps = self.max_new
        ckv = [(_heads(_lin(mem, L["ck"]), 1), _heads(_lin(mem, L["cv"]), 1)) for L in self.dec]
        sk = [torch.zeros(1, HEADS, steps + 1, D // HEADS, device=device) for _ in self.dec]
        sv = [torch.zeros(1, HEADS, steps + 1, D // HEADS, device=device) for _ in self.dec]
        slot = torch.arange(steps + 1, device=device)
        xm = mask[:, None, None, :]
        tok = torch.tensor([START], device=device)
        out: list[int] = []
        for t in range(steps):
            pos = slot[t:t + 1]
            tok = self.step(tok, pos, sk, sv, ckv, xm, (slot <= pos)[None, None, None, :]).argmax(-1)
            out.append(int(tok))
            if out[-1] == END:
                break
        return out


def _moved(value: Any, device: str, memo: dict[int, Tensor]) -> Any:
    """*value* (a tensor, or tuples, lists and dicts of them) with its tensors on *device*; one held twice is moved
    once (*memo*, by the CPU tensor's id)."""
    if isinstance(value, Tensor):
        if id(value) not in memo:
            memo[id(value)] = value.to(device)
        return memo[id(value)]
    if isinstance(value, tuple):
        return tuple(_moved(v, device, memo) for v in value)
    if isinstance(value, list):
        return [_moved(v, device, memo) for v in value]
    if isinstance(value, dict):
        return {k: _moved(v, device, memo) for k, v in value.items()}
    return value


class CptEngine(DeviceModels):
    """The model loaded from *model_dir* (the caller checked that its files are there): manga-ocr-base-CPT or
    manga-ocr-base-CPT-flex, by its tensors (`kind`: `SQUARE` or `FLEX`, `kind_of`), each with its own input, vocabulary
    and longest line. On the CPU and, once `to` asks for it, on the GPU too (`DeviceModels`: the CPU's copy stays where
    it is loaded, the GPU's is made from it, a failure on the GPU reads that crop again on the CPU and keeps it there
    for the session; each call counted in the analysis log by device, `analysis.reader`). The same reading on either
    device is what the real-model test of both devices checks (tests/test_ocr_place.py), on a computer with CUDA."""

    name = "cpt"

    def __init__(self, model_dir: Path):
        super().__init__()
        model_dir = Path(model_dir)
        w = load_file(str(model_dir / "model.safetensors"))
        self.kind = kind_of(w)
        if self.kind == SQUARE:
            w = from_ved(w)
            self._chars = ved_characters(model_dir / VED_VOCAB, w["dec.word"].shape[0])
            self._net = CptNet(w, VED_MAX_NEW)
        else:
            self._chars = json.loads((model_dir / VOCAB).read_text(encoding="utf-8"))["characters"]
            self._net = CptNet(w, MAX_NEW)
        self._cpu_models = (self._net,)

    def _copy_to(self, device: str) -> tuple[Any, ...]:
        return (self._net.to(device),)

    def inputs(self, image: Image.Image) -> tuple[np.ndarray, np.ndarray, int, int]:
        """The crop as this model takes it (`square` or `preprocess`): patches, valid, grid height and width."""
        return square(image) if self.kind == SQUARE else preprocess(image)

    def read(self, image: Image.Image) -> str:
        """The line in *image*, as the model spells it."""
        patches, valid, gh, gw = self.inputs(image)
        with torch.inference_mode():
            pe = self._net.pe(gh, gw)  # (the CPU's rows, cached there: the GPU's copy reads them too)

        def ids_of(device: str, models: tuple[Any, ...]) -> list[int]:
            net, = models
            with torch.inference_mode():
                return net.greedy(torch.from_numpy(patches)[None].to(device), torch.from_numpy(valid)[None].to(device),
                                  pe[None].to(device))

        ids = self.run(ids_of)
        return "".join(self._chars[k - NSPEC] for k in ids[:ids.index(END) if END in ids else len(ids)] if k >= NSPEC)
