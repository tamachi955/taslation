"""A reader's check on this computer before it reads on the graphics card through ggml: a few crops drawn here
(`crops`), read there and by the processor's copy (`check`). It reads there only where every line is the same and the
card is the faster one."""

from __future__ import annotations

import os
import statistics
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

# Fonts with Japanese that every Windows has; without one the crops are digits, which the readers read too.
FONTS = ("YuGothM.ttc", "YuGothB.ttc", "msgothic.ttc", "meiryo.ttc")
SIZE = 28  # px: a character of the crops
# a line, two columns and a wide box, the longest over eight characters (`cpt.STEPS`: a second graph of its decoder)
LINES = ((("今日はいい天気ですね",), True), (("それは本当", "なのか"), True), (("ありがとう",), False))
PLAIN = ((("1234567890",), True), (("24680", "135"), True), (("97531",), False))


def _font() -> tuple[Any, bool]:
    folder = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts"
    for name in FONTS:
        try:
            return ImageFont.truetype(str(folder / name), SIZE), True
        except OSError:
            continue
    return ImageFont.load_default(SIZE), False


def drawn(lines: Sequence[str], upright: bool, font: Any) -> Image.Image:
    """*lines* in black on white: columns from the right where *upright*, else rows; in memory alone."""
    step, edge = SIZE + 4, 10
    long, across = max(map(len, lines)) * step + 2 * edge, len(lines) * (step + 6) + 2 * edge
    crop = Image.new("RGB", (across, long) if upright else (long, across), "white")
    draw = ImageDraw.Draw(crop)
    for i, line in enumerate(lines):
        for j, char in enumerate(line):
            along, side = edge + j * step, edge + i * (step + 6)
            at = (crop.width - side - step, along) if upright else (along, side)
            draw.text(at, char, fill="black", font=font)
    return crop


def crops() -> list[Image.Image]:
    """The crops of the check, drawn anew."""
    font, japanese = _font()
    return [drawn(lines, upright, font) for lines, upright in (LINES if japanese else PLAIN)]
