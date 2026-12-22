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
ROUNDS = 3  # reads of a crop, each way
CLEARLY = 2.0  # times as fast: no second round (a busy processor's read of a crop can take a second)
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


@dataclass(frozen=True)
class Proof:
    """What `check` found: the median crop's fastest read there and here (ms), and why the reader
    stays here ("": it goes there)."""

    there_ms: float
    here_ms: float
    why: str = ""


def check(there: Callable[[Image.Image], str], here: Callable[[Image.Image], str]) -> Proof:
    """The crops read by *there* (the graphics card) and by *here* (the processor), each way readied by reads that
    are not timed - on the card one of each crop, whose shape its programs may be compiled for. A crop's time is the
    fastest of its reads, the two ways in turn: what else the computer does at the start only ever adds to one. One
    round where the card is `CLEARLY` the faster, else `ROUNDS`."""
    pictures = crops()
    here(pictures[0])
    for picture in pictures:
        there(picture)
    otherwise: set[int] = set()
    times: dict[tuple[int, int], float] = {}
    first: list[str] = [""] * len(pictures)
    for _ in range(ROUNDS):
        for way, read in enumerate((here, there)):
            for i, picture in enumerate(pictures):
                began = time.perf_counter()
                text = read(picture)
                took = 1000 * (time.perf_counter() - began)
                times[way, i] = min(took, times.get((way, i), took))
                if not way:
                    first[i] = text
                elif text != first[i]:
                    otherwise.add(i)
        here_ms, there_ms = (statistics.median(times[way, i] for i in range(len(pictures))) for way in (0, 1))
        if otherwise or there_ms * CLEARLY < here_ms:
            break
    why = "" if there_ms < here_ms else "slower there"
    if otherwise:
        why = f"{len(otherwise)} of {len(pictures)} crops read otherwise there"
    return Proof(there_ms, here_ms, why)


def boxes_apart(a: Sequence[Sequence[Any]], b: Sequence[Sequence[Any]], least: Callable[[str], float]
                ) -> tuple[int, float, float]:
    """How the layout model's boxes *a* and *b* of one page unit (`detect.layout.Detection`: x0, y0, x1, y1, score,
    class) differ, those of *least*(class) or surer alone: how many have no box of their class in the other, and of
    the others the largest gap of a side (px) and of a score. Each of *a* is held to the nearest of *b*."""
    mine, others = ([d for d in boxes if d[4] >= least(d[5])] for boxes in (a, b))
    alone, side, score = max(0, len(others) - len(mine)), 0.0, 0.0
    for d in mine:
        near = [(max(abs(x - y) for x, y in zip(d[:4], e[:4])), i) for i, e in enumerate(others) if e[5] == d[5]]
        if not near:
            alone += 1
            continue
        gap, i = min(near)
        side, score = max(side, gap), max(score, abs(d[4] - others.pop(i)[4]))
    return alone, side, score
