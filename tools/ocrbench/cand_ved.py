"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the manga-ocr family of vision-encoder-decoder readers as bench
candidates - a ViT encoder over the crop squeezed to 224 x 224 and a BERT decoder writing the line character by
character (``transformers``' own VisionEncoderDecoderModel, ViTModel and BertLMHeadModel, built here from each
folder's config.json - read as data - and loaded with the weights' tensors; nothing of the repositories runs, no remote
code, no network).

* cpt-v2: muscgab/manga-ocr-base-CPT, revision 783a691a35530dd6d09ca6331b5d58ba9e17bc39 (the CPT reader before the
  program's CPT-flex: a square input; weights CC BY-NC-SA 4.0), greedy as its generation_config says.
* mangaocr-base: kha-white/manga-ocr-base, revision aa6573bd10b0d446cbf622e29c3e084914df9741 (the original manga-ocr;
  Apache-2.0; its weights are a pickle, checked opcode by opcode before ``torch.load(weights_only=True)``).
* mangaocr-mayo: mayocream/manga-ocr, revision 4380edba990b959c508752350955350c1c80c31c (a fine-tune of it, Apache-2.0).
* mangaocr-2025: jzhang533/manga-ocr-base-2025, revision 1e64d5beb41ee6bee72c200838ddb93ad541482a (a DeiT-tiny encoder,
  192 wide, with the same decoder; Apache-2.0).

The last three are read as the manga-ocr package reads (its ``MangaOcr.__call__``): the crop made grey and back to RGB,
resized to 224 x 224 with Pillow's bilinear filter (``resample`` 2 of the preprocessor_config; the aspect is not kept),
scaled to [-1, 1], and ``generate(max_length=300)`` with the decoding settings of the model's own config (beam search of
4, no repeated 3-gram, length penalty 2.0). The text is the tokens up to the end, special tokens dropped, the spaces
between them taken out; `written` does the rest of the package's post-processing (dots, full-width ASCII). The
confidence is the mean probability of the chosen tokens (``compute_transition_scores``), the end's included.
The weights are never part of this repository.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch
from PIL import Image

from . import Reader, Reading, register, written

MAX_LENGTH = 300


class VedReader(Reader):
    limit = MAX_LENGTH - 2

    def __init__(self, folder: Path):
        import os

        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        from transformers import GenerationConfig, VisionEncoderDecoderConfig, VisionEncoderDecoderModel

        if not (folder / "config.json").is_file():
            raise SystemExit(f"no config.json in {folder} (the candidates' weights folder)")
        raw = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        if "auto_map" in raw or any("auto_map" in raw.get(part, {}) for part in ("encoder", "decoder")):
            raise SystemExit(f"{folder.name}: the config asks for code of its own; not loaded")
        if not any((folder / name).is_file() for name in ("model.safetensors", "pytorch_model.bin")):
            raise SystemExit(f"no weights in {folder} (the candidates' weights folder)")
        # (transformers renames the old ViT keys as it loads them; a pickle it loads with weights_only=True, and this
        # one was checked opcode by opcode before the bench first loaded it)
        model, info = VisionEncoderDecoderModel.from_pretrained(
            str(folder), config=VisionEncoderDecoderConfig.from_dict(raw), local_files_only=True,
            trust_remote_code=False, output_loading_info=True)
        missing = [k for k in info["missing_keys"] if "pooler" not in k]
        if missing or info["unexpected_keys"]:
            raise SystemExit(f"{folder.name}: missing {missing[:5]}, unexpected {list(info['unexpected_keys'])[:5]}")
        self.model = model.float().eval()
        settings = {}
        gen_file = folder / "generation_config.json"
        source = json.loads(gen_file.read_text(encoding="utf-8")) if gen_file.is_file() else raw
        for key in ("decoder_start_token_id", "bos_token_id", "eos_token_id", "pad_token_id", "num_beams",
                    "no_repeat_ngram_size", "length_penalty", "early_stopping"):
            if key in source:
                settings[key] = source[key]
            elif key in raw:
                settings[key] = raw[key]
        settings.update(max_length=MAX_LENGTH, output_scores=True, return_dict_in_generate=True)
        self.generation = GenerationConfig(**settings)
        self.beams = int(settings.get("num_beams", 1))
        vocab = (folder / "vocab.txt").read_text(encoding="utf-8").split("\n")
        self.vocab = [t[2:] if t.startswith("##") and len(t) > 2 else t for t in vocab]
        specials = json.loads((folder / "special_tokens_map.json").read_text(encoding="utf-8")) \
            if (folder / "special_tokens_map.json").is_file() else {}
        names = {v if isinstance(v, str) else v.get("content") for v in specials.values()}
        names |= {"[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]"}
        self.special = {i for i, t in enumerate(vocab) if t in names}

    def to(self, device: str) -> None:
        self.model.to(device)
        self.device = device

    @staticmethod
    def pixels(image: Image.Image) -> torch.Tensor:
        """manga-ocr's input: grey, back to RGB, 224 x 224 by Pillow's bilinear filter, [-1, 1], [1, 3, 224, 224]."""
        rgb = image.convert("L").convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
        x = np.asarray(rgb, np.float32) / 255.0
        return torch.from_numpy((x - 0.5) / 0.5).permute(2, 0, 1)[None]

    def read(self, image: Image.Image) -> Reading:
        with torch.inference_mode():
            out = self.model.generate(self.pixels(image).to(self.device), generation_config=self.generation)
            seq = out.sequences[0].tolist()
            steps = self.model.compute_transition_scores(out.sequences, out.scores, getattr(out, "beam_indices", None),
                                                         normalize_logits=True)[0]
        probs = [float(p) for p in steps.exp().tolist() if p == p and p > 0]  # (beam padding is 0 / nan)
        end = self.generation.eos_token_id
        ids = seq[1:]
        if end in ids:
            ids = ids[:ids.index(end)]
        text = "".join(self.vocab[i] for i in ids if i not in self.special and i < len(self.vocab))
        return Reading(written("".join(text.split())), sum(probs) / len(probs) if probs else None)


def _ved(folder: str):
    def factory(_models: Path, candidates: Path) -> Reader:
        return VedReader(candidates / folder)

    return factory


register("cpt-v2", "muscgab/manga-ocr-base-CPT: ViT-B/16 224 x 224 + 2-layer BERT, greedy")(_ved("cpt-v2"))
register("mangaocr-base", "kha-white/manga-ocr-base: ViT-B/16 224 x 224 + 2-layer BERT, beam 4")(_ved("mangaocr-base"))
register("mangaocr-mayo", "mayocream/manga-ocr: manga-ocr-base fine-tuned, beam 4")(_ved("mangaocr-mayo"))
register("mangaocr-2025", "jzhang533/manga-ocr-base-2025: DeiT-tiny 224 x 224 + 2-layer BERT, beam 4")(
    _ved("mangaocr-2025"))
