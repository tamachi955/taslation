"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: contact sheets of the lettering effects' presets.

Every preset of `taslation.render.effects.PRESETS` (and the lettering without effects, for comparison) set on one
word in each of four scripts - Latin, Cyrillic, Hangul across, Japanese stacked - over white paper and over a grey
dot screentone, through the typesetter's own path (`render.letter_text` with its *effects*), each in a cell of its
own labelled with the preset's name and the milliseconds it took. One sheet for each script and ground, each under
2000 pixels a side, written to the folder given:

    python tools/effects_sheet.py OUT_FOLDER
    python tools/effects_sheet.py OUT_FOLDER --fonts C:/path/to/models/fonts --size 80 --presets impact,arch

The words are made-up sound effects, the pages drawn here: nothing is read from a book. No window, no network.
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from taslation.regions import TextRegion  # noqa: E402
from taslation.render import find_font, letter_text  # noqa: E402
from taslation.render.effects import PRESETS, Effects  # noqa: E402

# (name, the word, the language the font is chosen for, the direction, a cell's width and height)
SCRIPTS = [
    ("latin", "KABOOM!", "English", "", (300, 170)),
    ("cyrillic", "БАБАХ!", "Russian", "", (300, 170)),
    ("hangul", "두근두근", "Korean", "", (300, 170)),
    ("japanese", "ゴゴゴ", "Japanese", "stacked", (170, 300)),
]
GROUNDS = ("white", "tone")
LABEL = 20  # the label's strip over each cell (pixels)
GAP = 4  # between cells
LIMIT = 2000  # a sheet's largest side


def ground(kind: str, w: int, h: int) -> Image.Image:
    """White paper, or a grey dot screentone (dots on a 45-degree grid, about 30 % ink) on it."""
    image = Image.new("RGB", (w, h), (255, 255, 255))
    if kind == "tone":
        pitch = 7.0
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) + 0.5
        u, v = (xx + yy) / np.sqrt(2.0) / pitch, (xx - yy) / np.sqrt(2.0) / pitch
        d = np.hypot(u - np.round(u), v - np.round(v)) * pitch
        cover = np.clip(0.31 * pitch - d + 0.5, 0.0, 1.0)
        grey = (255.0 - cover * 165.0).astype(np.uint8)
        image = Image.fromarray(np.dstack([grey] * 3))
    return image


def label_font(fonts_dir: Path | None) -> ImageFont.ImageFont:
    spec = find_font("", fonts_dir, "Label", "English")
    try:
        return ImageFont.truetype(spec.path, 13) if spec and spec.path else ImageFont.load_default()
    except OSError:
        return ImageFont.load_default()


def cell(word: str, language: str, direction: str, size: tuple[int, int], kind: str, effects: Effects | None,
         font: str, max_size: int) -> tuple[Image.Image, float]:
    """One word lettered with *effects* in a cell of *size* on *kind* of ground: the picture and the milliseconds the
    lettering took."""
    w, h = size
    image = ground(kind, w, h)
    margin = 0.14
    x0, y0 = int(w * margin), int(h * margin)
    x1, y1 = w - x0, h - y0
    mask = np.full((y1 - y0, x1 - x0), 255, np.uint8)
    region = TextRegion(x0, y0, x1, y1, mask, (x0, y0, x1, y1), kind="text", source_text="x", translated_text=word,
                        status="translated", tag="sfx")
    clock = time.perf_counter()
    letter_text(image, region, word, font, 9, max_size, 1.05, False, (255, 255, 255), True, language, None, None,
                direction=direction, effects=effects)
    return image, (time.perf_counter() - clock) * 1000.0


def sheet(script: tuple[str, str, str, str, tuple[int, int]], kind: str, names: list[str], fonts_dir: Path | None,
          max_size: int, label: ImageFont.ImageFont) -> tuple[Image.Image, list[float]]:
    """The sheet of one script on one ground: the lettering without effects first, then each preset."""
    _name, word, language, direction, (w, h) = script
    font = find_font("", fonts_dir, word, language).path
    entries = [("none", None)] + [(n, PRESETS[n]) for n in names]
    cw, ch = w + GAP, h + LABEL + GAP
    cols = max(1, min(len(entries), (LIMIT - GAP) // cw))
    rows = -(-len(entries) // cols)
    out = Image.new("RGB", (GAP + cols * cw, GAP + rows * ch), (200, 200, 200))
    draw = ImageDraw.Draw(out)
    times = []
    for k, (name, effects) in enumerate(entries):
        picture, ms = cell(word, language, direction, (w, h), kind, effects, font, max_size)
        if effects is not None:
            times.append(ms)
        x, y = GAP + (k % cols) * cw, GAP + (k // cols) * ch
        draw.rectangle([x, y, x + w - 1, y + LABEL - 1], fill=(40, 40, 40))
        draw.text((x + 5, y + 3), f"{name}  {ms:.0f} ms", fill=(255, 255, 255), font=label)
        out.paste(picture, (x, y + LABEL))
    assert max(out.size) < LIMIT, out.size
    return out, times


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path, help="the folder the sheets are written to")
    ap.add_argument("--fonts", type=Path, default=None,
                    help="a folder of lettering fonts (default: the models folder's, where TASLATION_MODELS_DIR "
                         "names one; else the system's)")
    ap.add_argument("--size", type=int, default=72, help="the largest lettering size tried (pixels)")
    ap.add_argument("--presets", default="", help="the presets shown, separated by commas (default: all)")
    args = ap.parse_args(argv)
    fonts_dir = args.fonts
    if fonts_dir is None and os.environ.get("TASLATION_MODELS_DIR"):
        fonts_dir = Path(os.environ["TASLATION_MODELS_DIR"]) / "fonts"
    if fonts_dir is not None and not fonts_dir.is_dir():
        fonts_dir = None
    names = [n.strip() for n in args.presets.split(",") if n.strip()] or list(PRESETS)
    unknown = [n for n in names if n not in PRESETS]
    if unknown:
        ap.error(f"no such preset: {', '.join(unknown)} (there are: {', '.join(PRESETS)})")
    args.out.mkdir(parents=True, exist_ok=True)
    label = label_font(fonts_dir)
    every: list[float] = []
    for script in SCRIPTS:
        for kind in GROUNDS:
            picture, times = sheet(script, kind, names, fonts_dir, args.size, label)
            every.extend(times)
            path = args.out / f"effects-{script[0]}-{kind}.png"
            picture.save(path, optimize=True)
            print(f"{path}  {picture.width}x{picture.height}  median {statistics.median(times):.0f} ms, "
                  f"most {max(times):.0f} ms a lettering with effects")
    print(f"{len(every)} letterings with effects: median {statistics.median(every):.0f} ms, most {max(every):.0f} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
