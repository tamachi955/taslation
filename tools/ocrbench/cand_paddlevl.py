"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: PaddleOCR-VL-For-Manga (jzhang533/PaddleOCR-VL-For-Manga, revision
1e8aa5f1dd90cc86fe9137c9c0b26ebde613cfe8; Apache-2.0, a fine-tune of PaddleOCR-VL on Manga109-s and synthetic text) as
a bench candidate.

A 0.96-billion-parameter vision-language model (a NaViT-style SigLIP encoder and an ERNIE-4.5 0.3B language model),
loaded with the ``transformers`` installed (its own PaddleOCR-VL classes, ``trust_remote_code=False``: the
repository's code named in its config's auto_map never runs) from the local folder only. Its weights are bfloat16; it
reads in float16 on the GPU (the GTX 1660 Ti has no bfloat16 arithmetic) and in float32 on the processor. The prompt
is PaddleOCR-VL's "OCR:" task through the folder's chat template, greedy, at most 256 new tokens; the image processor
is transformers' PaddleOCR-VL one with the folder's settings (patches of 14 px, 2 x 2 merge, between 147,384 and
2,822,400 pixels, bicubic, [-1, 1]). Its lines come out separated by newlines; they are joined. The weights are never
part of this repository.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import torch
from PIL import Image

from . import Reader, Reading, register, written

MAX_NEW = 256


class PaddleVlReader(Reader):
    limit = None

    def __init__(self, folder: Path):
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        from transformers import AutoModelForImageTextToText, AutoTokenizer
        from transformers.models.paddleocr_vl import PaddleOCRVLImageProcessor, PaddleOCRVLProcessor

        if not (folder / "model.safetensors").is_file():
            raise SystemExit(f"PaddleOCR-VL-For-Manga is not in {folder}")
        self.folder = folder
        tokenizer = AutoTokenizer.from_pretrained(str(folder), local_files_only=True, trust_remote_code=False)
        # (the base model's tokenizer config names its image token; this folder's does not, the processor needs it)
        tokenizer.image_token = "<|IMAGE_PLACEHOLDER|>"
        tokenizer.image_token_id = tokenizer.convert_tokens_to_ids(tokenizer.image_token)
        pre = json.loads((folder / "preprocessor_config.json").read_text(encoding="utf-8"))
        images = PaddleOCRVLImageProcessor(min_pixels=pre["min_pixels"], max_pixels=pre["max_pixels"],
                                           patch_size=pre["patch_size"], merge_size=pre["merge_size"],
                                           temporal_patch_size=pre["temporal_patch_size"], image_mean=pre["image_mean"],
                                           image_std=pre["image_std"])
        template = (folder / "chat_template.jinja").read_text(encoding="utf-8")
        self.processor = PaddleOCRVLProcessor(image_processor=images, tokenizer=tokenizer, chat_template=template)
        self.model = AutoModelForImageTextToText.from_pretrained(str(folder), local_files_only=True,
                                                                 trust_remote_code=False, dtype=torch.float32).eval()
        self.eos = json.loads((folder / "generation_config.json").read_text(encoding="utf-8"))["eos_token_id"]

    def to(self, device: str) -> None:
        self.model.to(device, dtype=torch.float16 if device.startswith("cuda") else torch.float32)
        self.device = device

    def read(self, image: Image.Image) -> Reading:
        messages = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": "OCR:"}]}]
        prompt = self.processor.apply_chat_template(messages, add_generation_prompt=True)
        inputs = self.processor(images=[image.convert("RGB")], text=[prompt], return_tensors="pt")
        dtype = next(self.model.parameters()).dtype
        inputs = {k: (v.to(self.device, dtype) if v.is_floating_point() else v.to(self.device))
                  for k, v in inputs.items()}
        with torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=MAX_NEW, do_sample=False, output_scores=True,
                                      return_dict_in_generate=True, use_cache=True)
        new = out.sequences[0, inputs["input_ids"].shape[1]:]
        probs = [float(s[0].float().softmax(-1).max()) for s in out.scores]
        text = self.processor.decode(new, skip_special_tokens=True)
        return Reading(written("".join(text.split())), sum(probs) / len(probs) if probs else None)


@register("paddleocr-vl-manga", "jzhang533/PaddleOCR-VL-For-Manga: 0.96B VLM (SigLIP NaViT + ERNIE 0.3B), fp16 on GPU")
def _paddle(_models: Path, candidates: Path) -> Reader:
    return PaddleVlReader(candidates / "paddleocr-vl-manga")
