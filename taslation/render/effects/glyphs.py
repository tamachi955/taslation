"""The shape stage and the per-letter stage: the laid-out text of a region drawn as coverage at the working
resolution, whole runs or letter by letter, each letter moved, turned and scaled as the settings say.

A `Run` is what the typesetter draws with one call of its font's ``draw``: a line (or a stacked lettering's cell) as
displayed, its top left where ``draw`` puts it. Without per-letter changes a run is drawn whole with that font, the
glyphs exactly as the lettering without effects has them (at a supersampling factor of 1 the very same coverage).
With them (`Effects.per_letter`) each run is cut into its characters as letter spacing cuts it (`lettering.clusters`,
a character with the marks that combine with it), each drawn alone at its place in the run - the place the font's own
``draw`` gives it, kerning with the letter before it kept - and transformed about its middle: its own adjustment
(`Letter`) and the size ramp (a line's letters spaced out or closed up as they grow or shrink, so that they keep their
gaps and the spaces between words: `ramp_shifts`).

The letters' skew and width (`Effects.skew`, `Effects.width`) shape every piece, whole runs as letters: each leans
about its own middle - a line's letters all about the line's -, and a line is made wider or narrower about its middle
(a stacked lettering's cells each about its own, the columns where they were).

Word room: rims and a shadow grow every letter outward, into the spaces between words, so that two words
drawn with them would run together ("Tothe"). `source` is given how much wider each space is drawn (*room*,
`compose.word_room`) and moves a line's words apart by it about the line's middle: a run with no per-letter change is
then drawn word by word (each word as the font draws it, kerning within it kept), a run cut into letters moves each
letter with its word. Lines without spaces (Japanese, a stacked column) are drawn as they were. The typesetter measures
a line as it is drawn here (`measure.Look`): it places a line's run where the widened line starts (`plain_runs` moves it
to where the plain letters start, the line kept centred). The widened spaces are added after the width is applied:
they are the room the rims take, in pixels, whatever the letters' width.

Coordinates: *output* coordinates are those of the runs (the page's, Pillow's: pixel I covers [I, I + 1)); the working
resolution is *ss* times finer, and a working pixel's index is its centre's working coordinate, so that output
coordinate o is working coordinate o * ss - 0.5. Lengths of the settings are in em (*em* output pixels).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any, Sequence

import cv2
import numpy as np
from PIL import Image

from ..lettering import MARK, _run_length, clusters, split_runs, styled_font
from .settings import Effects


@dataclass(frozen=True)
class Run:
    """What the typesetter draws with one call of its font's ``draw``: *text* as displayed (stressed words marked
    *like this*), drawn by *font* (a `lettering.StyledFont`) with its top left at (*x*, *y*), output coordinates; and
    turned *turn* degrees counter-clockwise about the middle of its box (a stacked lettering's dash turned a quarter
    clockwise: -90)."""

    font: Any
    text: str
    x: float
    y: float
    turn: float = 0.0


@dataclass
class Piece:
    """A run or a letter drawn at the working resolution: its coverage (*patch*, float 0..1) with its top left at
    the working pixel (*left*, *top*); the point it turns and scales about (*pivot*, working coordinates) and its
    advance along the lettering (working pixels); its letter index (-1: a whole run) and the run it came from; and
    how far along its line the spaces between words, widened, move it (*spread*, working pixels: after the size ramp
    and the width, which scale the letters and the room the font gave them, not the room the effects take)."""

    patch: np.ndarray
    left: int
    top: int
    pivot: tuple[float, float]
    advance: float
    index: int
    line: int
    turn: float = 0.0
    spread: float = 0.0


@dataclass
class Source:
    """The lettering's coverage before the warp: *image* (float 0..1) with its top left at the working pixel
    (*left*, *top*); the box of its ink (working coordinates, x0, y0, x1, y1); the em-space anchor (*anchor*,
    output coordinates: the top left of the runs as laid out, which every size scales alike); and the middle of each
    of its lines (*lines*, working points: a line's - a column's - middle, before the letters were moved), which the
    warp's arc keeps from crowding (`warp`)."""

    image: np.ndarray
    left: int
    top: int
    ink: tuple[float, float, float, float]
    anchor: tuple[float, float]
    lines: tuple[tuple[float, float], ...] = ()


def plain_runs(runs: Sequence[Run]) -> list[Run]:
    """*runs* with their fonts as they draw (`lettering.StyledFont.plain`: a font the typesetter's fit measured with
    the effects - `Lettering.effects` - draws its letters as without them; only the fit's widths are the effects'). Such
    a run's *x* is where the line as measured with the effects starts: the line as drawn is centred in that width (the
    effects widen it about its middle)."""
    out = []
    for r in runs:
        plain = getattr(r.font, "plain", None)
        if plain is None or plain is r.font:
            out.append(r)
            continue
        dx = 0.0 if r.turn else (r.font.width(r.text) - plain.width(r.text)) / 2.0
        out.append(replace(r, font=plain, x=r.x + dx))
    return out


def supersampling(em: float, least: float) -> int:
    """The working resolution's factor: enough for the em to be *least* working pixels (at most 4, at least 1)."""
    return int(min(4, max(1, math.ceil(least / max(1.0, em)))))


def scaled_font(font: Any, ss: int) -> Any:
    """*font* at *ss* times its size (a StyledFont: its lettering at that size, the letter spacing with it); the font
    itself at 1, and None where it cannot be scaled (the coverage is then drawn at its own size and enlarged)."""
    if ss == 1:
        return font
    lettering = getattr(font, "lettering", None)
    size = getattr(font, "size", None)
    if lettering is None or size is None:
        return None
    return styled_font(replace(lettering, tracking=lettering.tracking * ss), int(size) * ss)


def _metrics(font: Any) -> tuple[int, int]:
    try:
        ascent, descent = font.getmetrics()
        return int(ascent), int(descent)
    except Exception:  # pragma: no cover - a font without metrics
        return int(getattr(font, "size", 10)), 0


def _width(font: Any, text: str) -> float:
    try:
        return float(font.width(text))
    except AttributeError:  # (a Pillow font)
        return float(font.getlength(text))


def draw_patch(font: Any, text: str, x: float, y: float, ss: int) -> tuple[np.ndarray, int, int] | None:
    """*text* drawn by *font* with its top left at the output point (*x*, *y*), at *ss* times the size: its coverage
    cut to its ink and the working pixel of the coverage's top left; None where it draws nothing. At *ss* 1 the
    coverage is the very one ``font.draw`` lays on a page there (the fraction of the point kept, the integer part
    moved: what Pillow draws is the same wherever the whole pixels put it)."""
    big = scaled_font(font, ss)
    k = ss if big is not None else 1
    use = big if big is not None else font
    ascent, descent = _metrics(use)
    wide = _width(use, text)
    pad = 4 + int(0.6 * (ascent + descent))  # room for a lean, a synthetic bold, a mark over or under the line
    xs, ys = x * k, y * k
    fx, fy = math.floor(xs), math.floor(ys)
    w, h = int(math.ceil(wide)) + 2 * pad, ascent + descent + 2 * pad
    if w <= 0 or h <= 0 or w * h > 40_000_000:
        return None
    image = Image.new("L", (w, h), 0)
    use.draw(image, pad + (xs - fx), pad + (ys - fy), text, 255)
    arr = np.asarray(image)
    rows = np.flatnonzero(arr.any(axis=1))
    if rows.size == 0:
        return None
    cols = np.flatnonzero(arr.any(axis=0))
    r0, r1, c0, c1 = int(rows[0]), int(rows[-1]) + 1, int(cols[0]), int(cols[-1]) + 1
    patch = arr[r0:r1, c0:c1].astype(np.float32) / 255.0
    left, top = fx - pad + c0, fy - pad + r0
    if big is None and ss > 1:  # (a font that cannot be scaled: its coverage enlarged)
        patch = cv2.resize(patch, (patch.shape[1] * ss, patch.shape[0] * ss), interpolation=cv2.INTER_CUBIC)
        patch = np.clip(patch, 0.0, 1.0)
        left, top = left * ss, top * ss
    return patch, left, top


def letters_of(font: Any, text: str) -> list[tuple[str, float, float]]:
    """The letters of a run as its font draws them: (the letter as drawn alone - a stressed one marked *so* -, its
    pen's offset from the run's left, its advance), output pixels. Spaces are left out. The arithmetic is the font's
    own ``draw``'s (`lettering.StyledFont.draw`): the runs of a stressed word side by side, each run's strokes, the
    letter spacing; without letter spacing a letter's place is the run's advance up to and with it, less its own,
    so that the kerning with the letter before it is kept."""
    lettering = getattr(font, "lettering", None)
    if lettering is None:  # (a Pillow font: its own lengths)
        out = []
        for start, cluster in clusters(text):
            if cluster.isspace():
                continue
            adv = _width(font, cluster)
            out.append((cluster, _width(font, text[:start + len(cluster)]) - adv, adv))
        return out
    if lettering.condense != 1.0:  # the places of the uncondensed letters, narrowed as the line is
        plain = styled_font(replace(lettering, condense=1.0), font.size)
        factor = font.width(text) / max(1.0, float(plain.width(text)))
        return [(piece, dx * factor, adv * factor) for piece, dx, adv in letters_of(plain, text)]
    size = font.size
    tracking = lettering.tracking
    x = 0.0
    out = []
    for run, stressed in split_runs(text):
        face = font.emph if stressed else font.base
        pieces = clusters(run)
        for n, (start, cluster) in enumerate(pieces):
            adv = _run_length(face, size, cluster)
            if tracking:
                dx = _run_length(face, size, run[:start]) + n * tracking
            else:
                dx = _run_length(face, size, run[:start + len(cluster)]) - adv
            if not cluster.isspace():
                out.append((MARK + cluster + MARK if stressed else cluster, x + dx, adv))
        x += _run_length(face, size, run) + 2 * face.stroke + (tracking * len(pieces) if tracking else 0)
    return out


def _clusters_of(font: Any, text: str) -> list[tuple[str, bool]]:
    """The characters of a run in the order `letters_of` goes through them, spaces included: (each with the marks
    that combine with it, whether it is stressed)."""
    if getattr(font, "lettering", None) is None:  # (a Pillow font: no stressed words)
        return [(cluster, False) for _start, cluster in clusters(text)]
    return [(cluster, stressed) for run, stressed in split_runs(text) for _start, cluster in clusters(run)]


def words_of(font: Any, text: str) -> list[int]:
    """Which word of the run each letter `letters_of` gives is in (0, 1, ...: a space, or several, between two
    letters starts the next)."""
    out: list[int] = []
    word = 0
    gap = False
    for cluster, _stressed in _clusters_of(font, text):
        if cluster.isspace():
            gap = bool(out)
            continue
        if gap:
            word += 1
            gap = False
        out.append(word)
    return out


def _word_texts(font: Any, text: str) -> list[str]:
    """The words of a run as drawn alone (its stressed parts marked *so*), in order."""
    words: list[list[tuple[str, bool]]] = []
    gap = True
    for cluster, stressed in _clusters_of(font, text):
        if cluster.isspace():
            gap = True
            continue
        if gap:
            words.append([])
            gap = False
        words[-1].append((cluster, stressed))
    out = []
    for word in words:
        parts: list[tuple[str, bool]] = []
        for cluster, stressed in word:
            if parts and parts[-1][1] == stressed:
                parts[-1] = (parts[-1][0] + cluster, stressed)
            else:
                parts.append((cluster, stressed))
        out.append("".join(MARK + part + MARK if stressed else part for part, stressed in parts))
    return out


def _turn(deg: float) -> np.ndarray:
    """The 2 x 2 matrix turning a vector *deg* degrees counter-clockwise as seen (y down)."""
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, s], [-s, c]])


def _pieces(runs: Sequence[Run], effects: Effects, ss: int, room: float = 0.0) -> list[Piece]:
    """The runs drawn at the working resolution: whole, or letter by letter where the settings move letters. With
    *room* (output pixels), each space between two words of a run across (one not turned) is that much wider, the
    run's middle where it was: a run of several words is then drawn word by word, each whole."""
    per_letter = effects.per_letter
    out: list[Piece] = []
    index = 0
    for line, run in enumerate(runs):
        if not run.text or not run.text.strip():
            continue
        ascent, descent = _metrics(run.font)
        mid_y = run.y + (ascent + descent) / 2.0
        spread = room if room > 0 and not run.turn else 0.0
        letters = letters_of(run.font, run.text) if per_letter or spread else []
        words = words_of(run.font, run.text) if spread else []
        gaps = max(words) if words else 0
        if gaps == 0:
            spread = 0.0
        if not per_letter and not spread:
            drawn = draw_patch(run.font, run.text, run.x, run.y, ss)
            if drawn is None:
                continue
            wide = _width(run.font, run.text)
            out.append(Piece(drawn[0], drawn[1], drawn[2], ((run.x + wide / 2.0) * ss - 0.5, mid_y * ss - 0.5),
                             wide * ss, -1, line, run.turn))
            continue
        moved = [(w - gaps / 2.0) * spread for w in words] if spread else [0.0] * len(letters)
        if not per_letter:  # (each word whole, from its first letter's place; moved apart by `_adjustments`)
            texts = _word_texts(run.font, run.text)
            for w, text in enumerate(texts):
                ks = [k for k, n in enumerate(words) if n == w]
                if not ks:
                    continue
                dx = letters[ks[0]][1]
                drawn = draw_patch(run.font, text, run.x + dx, run.y, ss)
                if drawn is None:
                    continue
                wide = letters[ks[-1]][1] + letters[ks[-1]][2] - letters[ks[0]][1]
                out.append(Piece(drawn[0], drawn[1], drawn[2], ((run.x + dx + wide / 2.0) * ss - 0.5,
                                                                mid_y * ss - 0.5), wide * ss, -1, line, run.turn,
                                 moved[ks[0]] * ss))
            continue
        for (text, dx, adv), shift in zip(letters, moved):
            drawn = draw_patch(run.font, text, run.x + dx, run.y, ss)
            if drawn is None:
                continue
            pivot = ((run.x + dx + adv / 2.0) * ss - 0.5, mid_y * ss - 0.5)
            out.append(Piece(drawn[0], drawn[1], drawn[2], pivot, adv * ss, index, line, run.turn, shift * ss))
            index += 1
    return out


def ramp_scale(ramp: float, t: float) -> float:
    """The size ramp's scale of a letter at the share *t* of the lettering's letters (0 the first, 1 the last): from
    1 / sqrt(*ramp*) to sqrt(*ramp*), geometrically."""
    return ramp ** (t - 0.5) if ramp != 1.0 else 1.0


def ramp_shifts(letters: Sequence[tuple[int, float, float]], scales: dict[int, float]) -> dict[int, float]:
    """How far each letter of one line moves along it as the size ramp scales it (*letters*: its index, the middle
    of its advance and the advance, working pixels; *scales*: each index's scale): the letters set side by side at
    their scaled advances, the room between two of them - a space between words, a kerning pair's overlap, the letter
    spacing - kept, scaled as the two letters round it are, and the line centred where it was. (The room was once
    left out: a ramp's line lost the spaces between its words.)"""
    mine = sorted(letters, key=lambda q: q[1])
    if not mine:
        return {}
    first = mine[0][1] - mine[0][2] / 2.0
    last = mine[-1][1] + mine[-1][2] / 2.0
    rooms = [(b[1] - b[2] / 2.0) - (a[1] + a[2] / 2.0) for a, b in zip(mine, mine[1:])]
    scale = [scales.get(q[0], 1.0) for q in mine]
    steps = [scale[k] * mine[k][2] for k in range(len(mine))]
    kept = [rooms[k] * (scale[k] + scale[k + 1]) / 2.0 for k in range(len(rooms))]
    total = sum(steps) + sum(kept)
    shift = (first + last) / 2.0 - (first + total / 2.0)
    out = {}
    x = first
    for k, q in enumerate(mine):
        out[q[0]] = x + steps[k] / 2.0 + shift - q[1]
        x += steps[k] + (kept[k] if k < len(kept) else 0.0)
    return out


def _adjustments(pieces: list[Piece], effects: Effects, em: float, ss: int,
                 vertical: bool) -> list[tuple[np.ndarray, np.ndarray]]:
    """Each piece's transform: (the 2 x 2 matrix about its pivot, the working point the pivot goes to)."""
    E = em * ss
    letters = [p for p in pieces if p.index >= 0]
    count = len(letters)
    own = {a.index: a for a in effects.letters}
    along = 1 if vertical else 0  # the axis the lettering runs along (y for stacked lettering)
    ramp = effects.ramp
    scales = {}  # the ramp's scale of each letter
    for p in letters:
        scales[p.index] = ramp_scale(ramp, p.index / (count - 1) if count > 1 else 0.5)
    shift_along = {}  # a line's letters spaced out or closed up as the ramp scales them (horizontal lines)
    if ramp != 1.0 and not vertical:
        by_line: dict[int, list[Piece]] = {}
        for p in letters:
            by_line.setdefault(p.line, []).append(p)
        for mine in by_line.values():
            shift_along.update(ramp_shifts([(q.index, q.pivot[0], q.advance) for q in mine], scales))
    # the letters' shape: made wider or narrower, then leant (a positive skew takes their tops to the right)
    width = effects.width
    shape = np.array([[1.0, -math.tan(math.radians(effects.skew))], [0.0, 1.0]]) @ np.diag([width, 1.0])
    middles: dict[int, float] = {}  # each line's middle along it (a line is made wider or narrower about it)
    if width != 1.0 and not vertical:
        spans: dict[int, tuple[float, float]] = {}
        for p in pieces:
            lo, hi = spans.get(p.line, (math.inf, -math.inf))
            spans[p.line] = (min(lo, p.pivot[0] - p.advance / 2.0), max(hi, p.pivot[0] + p.advance / 2.0))
        middles = {line: (lo + hi) / 2.0 for line, (lo, hi) in spans.items()}
    out = []
    for p in pieces:
        dx = dy = 0.0
        rot = 0.0
        sx = sy = 1.0
        if p.index >= 0:
            i = p.index
            sx *= scales.get(i, 1.0)
            sy *= scales.get(i, 1.0)
            if vertical:
                dy += shift_along.get(i, 0.0)
            else:
                dx += shift_along.get(i, 0.0)
            mine = own.get(i)
            if mine is not None:
                dx += mine.dx * E
                dy += mine.dy * E
                rot += mine.rotate
                sx *= mine.sx
                sy *= mine.sy
        pivot = np.array([p.pivot[0] + dx, p.pivot[1] + dy])
        if p.line in middles:
            pivot[0] = middles[p.line] + (pivot[0] - middles[p.line]) * width
        pivot[along] += p.spread  # (the room the rims take: pixels, whatever the letters' width)
        matrix = shape @ _turn(rot) @ np.diag([sx, sy]) @ _turn(p.turn)
        out.append((matrix, pivot))
    return out


def source(runs: Sequence[Run], effects: Effects, em: float, ss: int, vertical: bool = False, room: float = 0.0,
           line: int | None = None) -> Source | None:
    """The lettering's coverage after the per-letter stage, at *ss* times the size (see the module); None where it
    draws nothing. *room* (output pixels) widens every space between two words of a line (not in stacked lettering).
    With *line*, the coverage of that run alone, placed as among all of them (what keeps two lines apart is measured
    so)."""
    pieces = _pieces(runs, effects, ss, 0.0 if vertical else room)
    if not pieces:
        return None
    anchor = (min(r.x for r in runs), min(r.y for r in runs))
    placed: list[tuple[np.ndarray, int, int]] = []
    for piece, (matrix, target) in zip(pieces, _adjustments(pieces, effects, em, ss, vertical)):
        if line is not None and piece.line != line:
            continue
        ph, pw = piece.patch.shape
        if np.allclose(matrix, np.eye(2), atol=1e-9):
            moved = target - np.asarray(piece.pivot)
            if np.allclose(moved, np.round(moved), atol=1e-6):
                placed.append((piece.patch, piece.left + int(round(moved[0])), piece.top + int(round(moved[1]))))
                continue
        offset = target - matrix @ np.asarray(piece.pivot)  # (working point = matrix @ point + offset)
        corners = np.array([[piece.left - 0.5, piece.top - 0.5], [piece.left + pw - 0.5, piece.top - 0.5],
                            [piece.left - 0.5, piece.top + ph - 0.5], [piece.left + pw - 0.5, piece.top + ph - 0.5]])
        moved = corners @ matrix.T + offset
        dl, dt = int(math.floor(moved[:, 0].min())) - 1, int(math.floor(moved[:, 1].min())) - 1
        dr, db = int(math.ceil(moved[:, 0].max())) + 2, int(math.ceil(moved[:, 1].max())) + 2
        if (dr - dl) * (db - dt) > 40_000_000:
            continue
        m = np.zeros((2, 3))
        m[:, :2] = matrix
        m[:, 2] = matrix @ np.array([piece.left, piece.top]) + offset - np.array([dl, dt])
        warped = cv2.warpAffine(piece.patch, m, (dr - dl, db - dt), flags=cv2.INTER_LINEAR,
                                borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        placed.append((warped, dl, dt))
    if not placed:
        return None
    left = min(l for _p, l, _t in placed)
    top = min(t for _p, _l, t in placed)
    right = max(l + p.shape[1] for p, l, _t in placed)
    bottom = max(t + p.shape[0] for p, _l, t in placed)
    if (right - left) * (bottom - top) > 60_000_000:
        return None
    image = np.zeros((bottom - top, right - left), np.float32)
    for patch, l, t in placed:
        view = image[t - top:t - top + patch.shape[0], l - left:l - left + patch.shape[1]]
        np.maximum(view, patch, out=view)
    rows = np.flatnonzero(image.max(axis=1) > 0.0)
    cols = np.flatnonzero(image.max(axis=0) > 0.0)
    if rows.size == 0:
        return None
    ink = (float(left + cols[0]), float(top + rows[0]), float(left + cols[-1] + 1), float(top + rows[-1] + 1))
    middles: dict[float, list[float]] = {}  # each line's place across: the middle of its pieces along it
    for p in pieces:
        middles.setdefault(round(p.pivot[0 if vertical else 1], 1), []).append(p.pivot[1 if vertical else 0])
    lines = tuple(((sum(v) / len(v), k) if not vertical else (k, sum(v) / len(v))) for k, v in sorted(middles.items()))
    return Source(image, left, top, ink, anchor, lines)
