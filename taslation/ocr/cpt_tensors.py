# Not from upstream's code (manga-ocr-CPT): the names of transformers' tensors, written here from manga-ocr-base-CPT's
# published configuration and its file (`taslation.ocr.cpt` says so).
"""The third reader's numbers and its tensors' names, for both ways its network is computed: torch's
(`taslation.ocr.cpt`) and ggml's (`taslation.ocr.ggml.cpt`, whose process imports no torch). The tensors are torch's or
numpy's arrays, whichever the caller loaded."""

from __future__ import annotations

from typing import Any

D, HEADS, EPS = 768, 12, 1e-12
ENC_LAYERS, DEC_LAYERS = 12, 2
START, END, NSPEC = 2, 3, 5
MAX_NEW = 65  # CPT-flex: at most 64 characters + end
# manga-ocr-base-CPT: its generation config's max_length 300 counts the start token, so at most 298 characters + end
VED_MAX_NEW = 299
SQUARE, FLEX = "square", "flex"  # the two models' kinds (`kind_of`)
BUDGET, PATCH, FEAT = 196, 16, 768


def kind_of(w: dict[str, Any]) -> str:
    """`FLEX` for CPT-flex's tensors (named as `cpt.CptNet` reads them), `SQUARE` for manga-ocr-base-CPT's
    (transformers' names); ValueError for anything else."""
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


def from_ved(w: dict[str, Any]) -> dict[str, Any]:
    """manga-ocr-base-CPT's tensors (transformers' VisionEncoderDecoderModel: a ViTModel encoder, a BertLMHeadModel
    decoder with cross-attention) under the names `cpt.CptNet` reads. The encoder's 16 x 16 convolution is the linear
    map of a patch flattened as `square` flattens it; the class token, position table and token type 0 lose their batch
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
