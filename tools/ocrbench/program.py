"""The application's own three readers as `Reader`s (DEVELOPER TOOL, NOT PART OF THE APPLICATION).

`read` gives the reading and a confidence: charspot's `confidence` as the pipeline keeps it; for nar and CPT the
mean probability of the characters they chose, from a plain pass of the same networks on the device in force (the
same text as their engines give: the tool checks it on every crop it times). `read_timed` reads through the engines,
as the application does: on the GPU with charspot's and nar's CUDA graphs (`taslation.ocr.graphs`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image

from . import Reader, Reading, register, written


class Charspot(Reader):
    program = True

    def __init__(self, model_dir: Path):
        from taslation.ocr.charspot import CharspotEngine

        self.engine = CharspotEngine(model_dir)

    def to(self, device: str) -> None:
        if not self.engine.to(device):
            raise RuntimeError(f"charspot could not go to {device}")
        self.device = device

    def read(self, image: Image.Image) -> Reading:
        reading = self.engine.read_chars(image)
        return Reading(reading.text, float(reading.score))

    def read_chars(self, image: Image.Image) -> Any:
        return self.engine.read_chars(image)


@register("charspot", "manga-ocr-charspot-small: the application's first reader and its gate")
def _charspot(models: Path, _candidates: Path) -> Reader:
    return Charspot(models / "manga-ocr-charspot-small")


class Nar(Reader):
    program = True
    limit = 65

    def __init__(self, model_dir: Path):
        from taslation.ocr.nar import NarEngine

        self.engine = NarEngine(model_dir)

    def to(self, device: str) -> None:
        if not self.engine.to(device):
            raise RuntimeError(f"nar could not go to {device}")
        self.device = device

    def _net(self) -> Any:
        held = self.engine._gpu
        return held[1][0] if held is not None else self.engine._cpu_models[0]

    def read(self, image: Image.Image) -> Reading:
        import torch

        from taslation.ocr.nar import preprocess

        patches, valid, rows, cols, h, w = preprocess(image)
        net = self._net()
        device = self.device
        with torch.inference_mode():
            logits = net(*(torch.from_numpy(a)[None].to(device) for a in (patches, valid, rows, cols)),
                         torch.tensor([h], device=device), torch.tensor([w], device=device))
            probs = logits.float().softmax(-1)[0]
            best, ids = probs.max(-1)
        ids, best = ids.tolist(), best.tolist()
        chars = self.engine._chars
        end = len(chars)
        n = ids.index(end) if end in ids else len(ids)
        text = "".join(chars[i] for i in ids[:n])
        sure = best[:n + 1] if n < len(ids) else best[:n]  # (the end's slot says the line ends there)
        return Reading(written(text), float(sum(sure) / len(sure)) if sure else None)

    def read_timed(self, image: Image.Image) -> Reading:
        return Reading(written(self.engine.read(image)))


@register("nar", "manga-ocr-nar-small: the application's line reader (65 characters)")
def _nar(models: Path, _candidates: Path) -> Reader:
    return Nar(models / "manga-ocr-nar-small")


class Cpt(Reader):
    """The third reader's engine (`taslation.ocr.cpt.CptEngine`) on either model it reads: manga-ocr-base-CPT, or
    manga-ocr-base-CPT-flex, the third reader before it."""

    program = True
    limit = 64

    def __init__(self, model_dir: Path):
        from taslation.ocr.cpt import CptEngine

        self.engine = CptEngine(model_dir)
        self.limit = self.engine._net.max_new - 1

    def to(self, device: str) -> None:
        if not self.engine.to(device):
            raise RuntimeError(f"CPT could not go to {device}")
        self.device = device

    def _net(self) -> Any:
        held = self.engine._gpu
        return held[1][0] if held is not None else self.engine._cpu_models[0]

    def read(self, image: Image.Image) -> Reading:
        import torch

        from taslation.ocr.cpt import END, HEADS, NSPEC, START, D, _heads, _lin

        patches, valid, gh, gw = self.engine.inputs(image)
        cpu_net = self.engine._cpu_models[0]
        net = self._net()
        device = self.device
        steps = net.max_new
        with torch.inference_mode():
            pe = cpu_net.pe(gh, gw)
            mem, mask = net.encode(torch.from_numpy(patches)[None].to(device), torch.from_numpy(valid)[None].to(device),
                                   pe[None].to(device))
            ckv = [(_heads(_lin(mem, L["ck"]), 1), _heads(_lin(mem, L["cv"]), 1)) for L in net.dec]
            sk = [torch.zeros(1, HEADS, steps + 1, D // HEADS, device=device) for _ in net.dec]
            sv = [torch.zeros(1, HEADS, steps + 1, D // HEADS, device=device) for _ in net.dec]
            slot = torch.arange(steps + 1, device=device)
            xm = mask[:, None, None, :]
            tok = torch.tensor([START], device=device)
            ids: list[int] = []
            sure: list[float] = []
            for t in range(steps):
                pos = slot[t:t + 1]
                p = net.step(tok, pos, sk, sv, ckv, xm, (slot <= pos)[None, None, None, :]).float().softmax(-1)
                best, tok = p.max(-1)
                ids.append(int(tok))
                sure.append(float(best))
                if ids[-1] == END:
                    break
        chars = self.engine._chars
        n = ids.index(END) if END in ids else len(ids)
        text = "".join(chars[k - NSPEC] for k in ids[:n] if k >= NSPEC)
        return Reading(written(text), float(sum(sure) / len(sure)) if sure else None)

    def read_timed(self, image: Image.Image) -> Reading:
        return Reading(written(self.engine.read(image)))


@register("cpt", "manga-ocr-base-CPT: the application's third reader (since 2026-12-07)")
def _cpt(models: Path, _candidates: Path) -> Reader:
    return Cpt(models / "manga-ocr-base-CPT")


@register("cpt-flex", "manga-ocr-base-CPT-flex: the application's third reader until 2026-12-07")
def _cpt_flex(models: Path, _candidates: Path) -> Reader:
    return Cpt(models / "manga-ocr-base-CPT-flex")
