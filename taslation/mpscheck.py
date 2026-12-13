"""LaMa and the layout model on Apple silicon's GPU (torch's MPS, EXPERIMENTAL, NOT VERIFIED on a real Mac): only where
THIS Mac has shown, with the real model, that the GPU gives what the processor gives.

The OCR readers go to the GPU on the start's own check (`torchdev.mps`: a sum, and the readers' kinds of work compared
with the processor's). LaMa (Fourier convolutions on complex numbers: torch.fft's rfftn and irfftn) and the layout model
(RT-DETR's deformable attention: ``grid_sample`` where the model's own offsets say) do work that check does not vouch
for, and a fault there is no exception a net catches: a wrong erase on the art, bubbles lost on every page. So each of
them has a check of its own (`check_due`): the real model, loaded from its file as the page loads it, run once on the
processor and once on "mps" over a fixed input drawn with numpy alone (no font, nothing of a book, the same bytes on
every computer), and the two answers compared within bounds (below). A pass is remembered (`FILE`); a failure is not -
the model stays on the processor, and the next session checks again.

THE RULE: a model runs on the GPU in a session only where a pass was remembered BEFORE that session, under the key it
was found with - the system's version and build (`osys.macos.system_version`), torch's version, the GPU's name and the
model's files (their names, sizes and SHA-256). Any of them changed (an update of macOS, of torch, a new Mac, another
model file): no pass, checked again. The session's answers (`passed`) are settled at the first ask and kept: a pass the
session's own check writes counts from the next start - nothing moves in a session.

WHY BEHIND, AND FROM THE NEXT START (not at the load, before the first use): the one judgement of the GPU's room
(`ocr.place`) comes at the start, before any model is loaded, so that its box can ask before anything is in memory;
a check needs both models loaded twice and run, so a check at the load would either come after the judgement (which
then could not count the model where it goes) or move both loads before it and hold the start. Its cost on a real Mac
is not known (the GPU's half compiles Metal's kernels for every operation it meets the first time; nothing of it was
measured), and it comes again after every update of macOS or of torch. Checked behind the reader instead
(`check_due`, from the window's warm-up of the page's models, `Pipeline.warm_page_models`: at a lower priority, after
the session's own models, on instances of its own - no lock of the page's models is held), the judgement stays the
one place that places them, reading the remembered pass as one more fact of the computer, the same at every start (and
counting a model with a pass only where it fits beside the rest, `ocr.place._room_for_checked`: a pass never makes the
start short). The GPU's half holds the GPU's lock (`torchdev.serial`) for one model's load and run: a page reading on
the GPU meanwhile waits for that at most, once per key.
The first session after a change runs these two models on the processor - as a Mac did before them: LaMa erases after
the page is shown (`render.artwork.later_here`), and the layout model, which on "auto" runs beside an erase at once
alone, does not run.

THE CHECK, model by model (each in turn, both copies let go before the next):

* LaMa: one window of `LAMA_WINDOW` (256 x 264 px: the smallest window the erase runs the model on,
  `render.artwork.SMALLEST`, and not square, so that the network's Fourier units meet a width whose half spectrum is
  odd - 33 columns after the three downsamplings -, which ``irfftn`` with ``s=`` rebuilds, as on real windows) of a
  tone, a gradient and strokes, with an elliptic hole; its picture as the network gives it, before it is made bytes
  (`render.lama.LamaInpainter.raw`). Pass: no value that is not a number, and every value - three channels a pixel,
  taken to the 0-255 levels by `run`'s own arithmetic - within `LAMA_LEVELS` of the processor's.
* the layout model: one page of `LAYOUT_PAGE` (900 x 640 px, scaled to the model's 640 x 640 as a page unit is) with
  three outlined bubbles holding columns of crosses and a toned panel - on the processor 3 bubbles and 3 texts, all
  over 0.84 (measured 2026-12-08, torch 2.14.1); every query's best score, class and box
  (`detect.layout.LayoutModel.raw`), loaded as the page loads it on each device (folded for the processor, as it is
  there; unfolded on the GPU, as an experimental GPU gets it: `detect.layout.fold_norms`). Pass: the processor found a
  box (`LAYOUT_SURE` or more), no value that is not a number, and every query either side keeps (`LAYOUT_FLOOR`, the
  model's own `LOW_SCORE`) of the same class, its box within `LAYOUT_PX` and its score within `LAYOUT_SCORE` -
  so the same boxes, but where a score lies within the bound of the floor itself.

THE BOUNDS, and what they stand on (measured 2026-12-08 on the development computer's processor, the real models, the
check's own inputs; the GPU's side of a Mac never measured): float32 against float64 - how far the processor's own
float32 lies from the exact answer - LaMa 0.00038 levels at the most (9 of 202,752 values a level apart once made
bytes), the layout model's boxes 0.00004 px and scores 2e-7; the processor on one thread against eight (another order
of the sums) LaMa 0.00023 levels; the layout model folded against unfolded 0.00009 px and 1.2e-7. A GPU sums in other
orders and with other kernels, often in a coarser way (CUDA's convolutions may use TF32, 10 bits of mantissa, by
default; how far CUDA lies from the processor on these inputs was not measured here). The bounds sit orders of
magnitude above that noise and below anything the page would show: `LAMA_LEVELS` 2 levels (float noise a thousand times
the processor's own still moves a value by one level at most; an operation that computes wrongly - a spectrum off by a
bin, a padding off by a pixel - moves many by tens), `LAYOUT_PX` 0.05 px (the pipeline keeps a box to 0.1 px,
`LayoutModel.boxes`), `LAYOUT_SCORE` 0.001 (a score so near a threshold may fall either way on any two computers).

WHAT IS SAID: a pass, one INFO line in the log (how far apart, the seconds each side took, loads included); a model
that computes otherwise or that could not run, one WARNING line naming it and by how much or why - nothing more to the
reader than the experimental paths say. Nothing is checked, written or said where MPS is not there or not usable
(`torchdev.mps`: GitHub's macOS runner, an Intel Mac, every other system).

THE FILE (`FILE` in the state folder, plain JSON like ``timings.json``: versions, names, sizes, digests, a date, the
check's figures - nothing of a book): what was found per model, rewritten whole at each pass. A model's file whose size
and modification time are those remembered is taken to have the digest remembered with them; another is read whole to
hash it (some 0.1-0.2 s for LaMa's 200 MB on Apple silicon, not measured) - at the start only where all else of a
remembered pass matches, so that the digest decides; without a pass to compare with, behind the reader, right before
its check (`check_due`). Never exported (an export holds only what the stores give: `packs`), gone with the state
folder; deleting it only makes the next session check again."""

from __future__ import annotations

import gc
import hashlib
import json
import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import numpy as np

from . import torchdev
from .atomic import write_atomic

LOG = logging.getLogger(__name__)

LAMA, LAYOUT = "lama", "layout"  # (the parts' names: `ocr.place.LAMA`, `ocr.place.LAYOUT`)
PARTS = (LAMA, LAYOUT)
NAMES = {LAMA: "LaMa", LAYOUT: "the layout model"}  # (the log's words; `_named` at a sentence's start)
FILE = "mps-checks.json"
SCHEMA = 1
LAMA_WINDOW = (256, 264)  # px, height and width (the module's docstring)
LAMA_LEVELS = 2  # of 255: the most a value of LaMa's picture may lie from the processor's
LAYOUT_PAGE = (900, 640)  # px, height and width
LAYOUT_FLOOR = 0.05  # a query either side keeps (`detect.layout.LOW_SCORE`)
LAYOUT_SURE = 0.5  # the processor must find a box this sure (`detect.layout.BUBBLE_SCORE`), or nothing is shown
LAYOUT_PX = 0.05  # the most a box's edge may lie from the processor's, in the page's pixels
LAYOUT_SCORE = 1e-3  # ... and a score
HASH_CHUNK = 1 << 20

Maker = Callable[[str], Any]  # a model loaded on a device ("cpu", "mps"), with `raw`

_lock = threading.Lock()
_file_lock = threading.Lock()
_folders: tuple[Path, Path] | None = None  # (the models folder, the state folder) of `use`
_session: dict[str, bool] | None = None  # the parts' answers this session, settled at the first ask (`passed`)
_keys: dict[str, dict[str, Any]] = {}  # the key each installed part has this session (settled with the answers)
_checked: set[str] = set()  # the parts checked this session, passed or not


def use(settings: Any) -> None:
    """The folders of *settings* in force (the start of the window and of every command, `cli.main`, before anything
    asks): the models' and the state's. Nothing is read for it. Without it nothing is remembered or checked: a tool, a
    test - the models stay on the processor."""
    global _folders
    with _lock:
        _folders = (Path(settings.models_dir), Path(settings.state_dir))


def passed(part: str) -> bool:
    """Whether *part* (`LAMA`, `LAYOUT`) runs on Apple silicon's GPU this session as far as this Mac's checks go: a
    pass remembered before the session under the key the part has now (the module's docstring). Settled for every part
    at the first ask (torch imported and MPS asked then, on a Mac with Apple silicon alone: `torchdev.mps`) and kept for
    the session. False off such a Mac, without MPS, without `use`. Never raises. (Where the session's plan puts the
    part is `ocr.place`'s: the judgement counts the part on the GPU where this is true.)"""
    if not torchdev.mps_platform():
        return False
    with _lock:
        return _settled().get(part, False)


def _settled() -> dict[str, bool]:
    """(under `_lock`) The session's answers, settled now where they are not yet."""
    global _session
    if _session is not None:
        return _session
    answers = {part: False for part in PARTS}
    try:
        if _folders is not None and torchdev.mps():
            models_dir, state_dir = _folders
            stored = _read(state_dir)
            for part in PARTS:
                entry = stored.get(part)
                key = _key_of(part, models_dir, entry, digest=False)
                if key is not None and _same(key, entry, digests=False) and not _hashed(key):
                    key = _key_of(part, models_dir, entry)  # (all else as remembered: the digests decide)
                if key is not None:
                    _keys[part] = key
                    answers[part] = _same(key, entry)
    except Exception as e:  # noqa: BLE001 - nothing known: the processor, as without a pass
        LOG.info("the checks of the page's models on Apple silicon's GPU could not be read (%s): the processor",
                 type(e).__name__)
    _session = answers
    if any(answers.values()):
        LOG.info("Apple silicon's GPU (experimental): %s passed this Mac's check there before; on the GPU this session",
                 " and ".join(NAMES[p] for p in PARTS if answers[p]))
    return answers


def _named(part: str) -> str:
    """*part*'s name at the start of a sentence."""
    name = NAMES[part]
    return name[:1].upper() + name[1:]


def files_of(part: str, models_dir: Path) -> list[Path]:
    """The files *part*'s model is loaded from (`config.LAMA_MODEL`, `config.LAYOUT_MODEL`): what its key names."""
    from .config import LAMA_MODEL, LAYOUT_MODEL

    if part == LAMA:
        return [Path(models_dir) / LAMA_MODEL.dirname / LAMA_MODEL.installed[0]]
    return [Path(models_dir) / LAYOUT_MODEL.dirname / name for name, _sha in LAYOUT_MODEL.files]


def _key_of(part: str, models_dir: Path, stored: Mapping[str, Any] | None,
            digest: bool = True) -> dict[str, Any] | None:
    """*part*'s key now: the system's version and build, torch's version, the GPU's name, its files as [name, size,
    modification time in ns, SHA-256] (a file whose size and time are *stored*'s taken to have *stored*'s digest; any
    other read whole to hash it, or "" without *digest*: `_hashed`); None where a file is not there (the model is not
    installed: nothing to check)."""
    import sys

    from . import applegpu
    from .osys import macos

    known = {tuple(f[:3]): f[3] for f in (stored or {}).get("files", []) if isinstance(f, list) and len(f) == 4}
    files = []
    for path in files_of(part, models_dir):
        try:
            facts = path.stat()
        except OSError:
            return None
        seen = (path.name, int(facts.st_size), int(facts.st_mtime_ns))
        files.append([*seen, known.get(seen) or (_digest(path) if digest else "")])
    torch = sys.modules.get("torch")
    return {"macos": macos.system_version(), "torch": str(getattr(torch, "__version__", "")),
            "device": torchdev.name() or applegpu.name(), "files": files}


def _digest(path: Path) -> str:
    """The SHA-256 of the file at *path*, read in chunks."""
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(HASH_CHUNK), b""):
            sha.update(chunk)
    return sha.hexdigest()


def _hashed(key: Mapping[str, Any]) -> bool:
    """Whether every file of *key* has its digest (`_key_of` without *digest* leaves "" where it would read a file)."""
    return all(f[3] for f in key["files"])


def _same(key: Mapping[str, Any], stored: Mapping[str, Any] | None, digests: bool = True) -> bool:
    """Whether *stored* (a remembered pass) was found under *key*: the system, torch, the GPU and every file's name,
    size and digest the same (a file's time is only the digest's shortcut; without *digests*, all but the digests -
    whether reading the files could still find the pass). An empty part of the key never matches."""
    if not isinstance(stored, Mapping):
        return False
    if any(not key.get(k) or stored.get(k) != key[k] for k in ("macos", "torch", "device")):
        return False
    files = stored.get("files")
    if not isinstance(files, list) or len(files) != len(key["files"]):
        return False
    return all(isinstance(f, list) and len(f) == 4 and [f[0], f[1]] == [k[0], k[1]] and (not digests or f[3] == k[3])
               for f, k in zip(files, key["files"]))


def _read(state_dir: Path) -> dict[str, dict[str, Any]]:
    """The passes remembered in the state folder, by part ({} where there is no file, or one not ours)."""
    try:
        data = json.loads((Path(state_dir) / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    passes = data.get("passes") if isinstance(data, dict) and data.get("schema") == SCHEMA else None
    if not isinstance(passes, dict):
        return {}
    return {part: entry for part, entry in passes.items() if part in PARTS and isinstance(entry, dict)}


def _remember(state_dir: Path, part: str, key: Mapping[str, Any], found: str, seconds: Mapping[str, float]) -> None:
    """*part*'s pass kept in the state folder under *key*, with what was found and the check's seconds; the other
    parts' passes as they were. A file that cannot be written: said, and the next session checks again."""
    with _file_lock:
        passes = _read(state_dir)
        passes[part] = {**key, "checked": time.strftime("%Y-%m-%d"), "found": found,
                        "seconds": {k: round(float(v), 3) for k, v in seconds.items()}}
        try:
            Path(state_dir).mkdir(parents=True, exist_ok=True)
            write_atomic(Path(state_dir) / FILE,
                         (json.dumps({"schema": SCHEMA, "passes": passes}, indent=1) + "\n").encode("utf-8"))
        except OSError as e:
            LOG.info("the check of %s on Apple silicon's GPU could not be kept (%s): checked again next time",
                     NAMES[part], type(e).__name__)


# ------------------------------------------------------------------ what is due, and the check
def wanted(part: str, settings: Any) -> bool:
    """Whether *settings* use *part*'s model at all (nothing is checked for a model they never run): LaMa with
    ``erase_mode`` "fill" and ``art_erase`` not "off"; the layout model with ``detect_model`` "on", or "auto" where
    LaMa is used (on "auto" it runs beside an erase at once alone - which a pass of LaMa's brings), its code there."""
    erase = getattr(settings, "erase_mode", "fill") == "fill" and getattr(settings, "art_erase", "auto") != "off"
    if part == LAMA:
        return erase
    detect = getattr(settings, "detect_model", "auto")
    if detect == "on" or (detect == "auto" and erase):
        import importlib.util

        return importlib.util.find_spec("transformers") is not None
    return False


def due(settings: Any) -> list[str]:
    """The parts whose check is due this session: Apple silicon's GPU usable (`torchdev.mps`), no pass under their
    key, not checked yet this session, installed, used by *settings* (`wanted`). [] off such a Mac without asking
    anything; never raises."""
    if not torchdev.mps_platform():
        return []
    with _lock:
        answers = _settled()
        parts = [p for p in PARTS if not answers.get(p) and p not in _checked and p in _keys]
    return [p for p in parts if wanted(p, settings)]


class Behind:
    """The checks due for *settings* as one more piece of the window's warm-up of the page's models
    (`Pipeline.warm_page_models`, which runs them on its thread after the session's own models, at a lower priority):
    `warm` runs them, `release` has nothing to let go."""

    def __init__(self, settings: Any, makers: Mapping[str, Maker] | None = None):
        self.settings = settings
        self.makers = makers

    def warm(self) -> bool:
        return all(check_due(self.settings, self.makers).values())

    def release(self) -> None:
        pass


def check_due(settings: Any, makers: Mapping[str, Maker] | None = None) -> dict[str, bool]:
    """Every check due now (`due`) run in turn, on this thread (the warm-up's, below normal: the module's docstring);
    by part, whether it passed. Each part is checked once a session whatever comes of it. *makers*: a model loaded on
    a device, by part (the tests' stand-ins; the real models from their files when None). Never raises."""
    out: dict[str, bool] = {}
    for part in due(settings):
        with _lock:
            if part in _checked or _folders is None or part not in _keys:
                continue
            _checked.add(part)
            key, (models_dir, state_dir) = _keys[part], _folders
        if not _hashed(key):  # (no pass to compare with at the start: the files are read to hash them now, behind)
            try:
                key = _key_of(part, models_dir, None)
            except OSError as e:
                LOG.info("%s's files could not be read for its check on Apple silicon's GPU (%s)", NAMES[part],
                         type(e).__name__)
                continue
            if key is None:  # (gone since the start)
                continue
        out[part] = _check(part, key, state_dir, (makers or {}).get(part) or _maker(part, models_dir))
    return out


def _maker(part: str, models_dir: Path) -> Maker:
    """The real model of *part* loaded on a device as the page loads it there (`render.lama.LamaInpainter`;
    `detect.layout.LayoutModel._load`: folded for the processor, unfolded for an experimental GPU)."""
    if part == LAMA:
        def lama(device: str) -> Any:
            from .render.lama import LamaInpainter

            return LamaInpainter(files_of(LAMA, models_dir)[0], device)

        return lama

    def layout(device: str) -> Any:
        from .detect.layout import LayoutModel

        model = LayoutModel(models_dir)
        model._load(device)
        return model

    return layout


def _check(part: str, key: Mapping[str, Any], state_dir: Path, make: Maker) -> bool:
    """*part*'s check (the module's docstring): its model made by *make* on the processor and run on the check's input,
    let go, then made on "mps" and run there - the GPU's half as one piece of work there (`torchdev.serial`) -, the
    two compared; a pass remembered under *key* in *state_dir*. Whether it passed; said in the log either way."""
    name = _named(part)
    given = lama_input() if part == LAMA else (layout_page(),)
    compare = compare_lama if part == LAMA else compare_layout
    seconds: dict[str, float] = {}
    try:
        started = time.perf_counter()
        model = make("cpu")
        want = model.raw(*given)
        seconds["processor"] = time.perf_counter() - started
        del model
        gc.collect()
        with torchdev.serial(torchdev.MPS):
            started = time.perf_counter()
            model = make(torchdev.MPS)
            got = model.raw(*given)
            seconds["gpu"] = time.perf_counter() - started
            del model
        ok, found = compare(want, got)
    except Exception as e:  # noqa: BLE001 - it could not run there: the processor, as without a pass
        LOG.warning("%s could not be checked on Apple silicon's GPU (experimental) (%s: %s): it stays on the "
                    "processor", name, type(e).__name__, " ".join(str(e).split())[:300] or "-")
        return False
    finally:
        gc.collect()
        torchdev.empty_cache()
    if not ok:
        LOG.warning("%s computes otherwise on Apple silicon's GPU (experimental) than on the processor (%s): it stays "
                    "on the processor", name, found)
        return False
    _remember(state_dir, part, key, found, seconds)
    LOG.info("%s computes on Apple silicon's GPU (experimental) as on the processor (%s): on the GPU from the next "
             "start; the check took %.2f s on the processor and %.2f s on the GPU, loads included", name, found,
             seconds["processor"], seconds["gpu"])
    return True


# ------------------------------------------------------------------ the inputs and the comparisons
def lama_input() -> tuple[np.ndarray, np.ndarray]:
    """LaMa's window for the check (`LAMA_WINDOW`): a fine tone over a gradient with five dark strokes, in three
    slightly different channels (uint8), and an elliptic hole in its middle (bool) - numpy's arithmetic alone, the same
    bytes on every computer."""
    h, w = LAMA_WINDOW
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    ground = 200 + 40 * np.sin(x / 3.1) * np.sin(y / 2.7) - 60 * (x / w)
    grey = np.clip(ground, 0, 255)
    for k in range(5):
        grey[np.abs((y - 20 - 45 * k) - 0.6 * (x - 30)) < 2.5] = 30
    image = np.stack([grey, grey * 0.95, grey * 0.9], -1).round().astype(np.uint8)
    hole = ((y - h / 2) / (h * 0.3)) ** 2 + ((x - w / 2) / (w * 0.22)) ** 2 <= 1.0
    return image, hole


def layout_page() -> np.ndarray:
    """The layout model's page for the check (`LAYOUT_PAGE`, RGB uint8): white, a panel border and a toned panel below
    it, three outlined bubbles holding columns of crosses where lettering would stand - numpy's arithmetic alone."""
    h, w = LAYOUT_PAGE
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    grey = np.full((h, w), 255.0)
    grey[y > 600] = (150 + 50 * np.sin(x / 2.0))[y > 600]
    grey[np.abs(y - 590) < 3] = 0
    for cy, cx, ry, rx in ((170, 200, 120, 90), (230, 470, 150, 100), (430, 300, 90, 140)):
        r = ((y - cy) / ry) ** 2 + ((x - cx) / rx) ** 2
        grey[r <= 1.0] = 255
        grey[np.abs(np.sqrt(r) - 1.0) * min(ry, rx) < 2.5] = 0
        for col in range(-2, 3):
            xc = cx + col * 22
            for row in range(-3, 4):
                yc = cy + row * 20
                if ((yc - cy) / ry) ** 2 + ((xc - cx) / rx) ** 2 < 0.55:
                    grey[int(yc - 7):int(yc + 7), int(xc - 7):int(xc + 7)] = 255
                    grey[int(yc - 6):int(yc + 6), int(xc - 1):int(xc + 2)] = 0
                    grey[int(yc - 1):int(yc + 2), int(xc - 6):int(xc + 6)] = 0
    return np.repeat(grey.round().astype(np.uint8)[..., None], 3, -1)


def _levels(picture: np.ndarray) -> np.ndarray:
    """A picture in 0..1 made 0-255 levels by `render.lama.LamaInpainter.run`'s own arithmetic: times 255 in float32,
    rounded half to even, clamped."""
    return np.clip(np.round(picture.astype(np.float32) * np.float32(255)), 0, 255)


def compare_lama(want: np.ndarray, got: np.ndarray) -> tuple[bool, str]:
    """LaMa's picture on the GPU (*got*) against the processor's (*want*), both (h, w, 3) in 0..1: whether it passes
    (the module's docstring) and what was found, in words for the log."""
    want, got = np.asarray(want), np.asarray(got)
    if want.shape != got.shape:
        return False, f"a picture of {tuple(got.shape)} against {tuple(want.shape)}"
    bad = int(np.count_nonzero(~np.isfinite(got))) + int(np.count_nonzero(~np.isfinite(want)))
    if bad:
        return False, f"{bad} values not a number"
    apart = np.abs(_levels(want) - _levels(got))
    worst, moved = int(apart.max(initial=0)), int(np.count_nonzero(apart >= 1))
    return worst <= LAMA_LEVELS, (f"at most {worst} of 255 levels apart, {moved} of {apart.size} values; the bound "
                                  f"{LAMA_LEVELS}")


Raw = Sequence[np.ndarray]  # (scores, class ids, boxes x0 y0 x1 y1) of every query (`detect.layout.LayoutModel.raw`)


def compare_layout(want: Raw, got: Raw) -> tuple[bool, str]:
    """The layout model's queries on the GPU (*got*) against the processor's (*want*): whether it passes (the module's
    docstring) and what was found, in words for the log."""
    (s1, i1, b1), (s2, i2, b2) = (tuple(np.asarray(a) for a in want), tuple(np.asarray(a) for a in got))
    if s1.shape != s2.shape or b1.shape != b2.shape or i1.shape != i2.shape:
        return False, f"{len(s2)} queries against {len(s1)}"
    bad = int(np.count_nonzero(~np.isfinite(s2)) + np.count_nonzero(~np.isfinite(b2))
              + np.count_nonzero(~np.isfinite(s1)) + np.count_nonzero(~np.isfinite(b1)))
    if bad:
        return False, f"{bad} values not a number"
    if not np.any(s1 >= LAYOUT_SURE):
        return False, "no box on the processor's page: nothing to compare"
    keep = np.maximum(s1, s2) >= LAYOUT_FLOOR
    other = int(np.count_nonzero(i1[keep] != i2[keep]))
    px = float(np.abs(b1[keep] - b2[keep]).max(initial=0.0))
    score = float(np.abs(s1[keep] - s2[keep]).max(initial=0.0))
    ok = other == 0 and px <= LAYOUT_PX and score <= LAYOUT_SCORE
    return ok, (f"{int(np.count_nonzero(keep))} boxes, {other} of another class, at most {px:.5f} px and {score:.1e} "
                f"in score apart; the bounds {LAYOUT_PX} px and {LAYOUT_SCORE}")


# ------------------------------------------------------------------ for doctor, and the tests
def describe() -> list[str]:
    """Lines for ``taslation doctor`` on a Mac with Apple silicon: per model, whether it runs on the GPU this session
    by a pass remembered, and when it is checked otherwise; [] elsewhere."""
    if not torchdev.mps_platform():
        return []
    lines = []
    with _lock:
        answers, known = dict(_settled()), set(_keys)
        stored = _read(_folders[1]) if _folders is not None else {}
    for part in PARTS:
        if answers.get(part):
            entry = stored.get(part, {})
            lines.append(f"{_named(part)} on Apple silicon's GPU (experimental): passed this Mac's check there on "
                         f"{entry.get('checked', '?')} ({entry.get('found', '?')}); on the GPU")
        elif not torchdev.in_use():
            lines.append(f"{_named(part)} on Apple silicon's GPU: not usable here (torch's MPS); on the processor")
        elif part not in known:
            lines.append(f"{_named(part)} on Apple silicon's GPU: not installed")
        else:
            lines.append(f"{_named(part)} on Apple silicon's GPU (experimental): no pass of this Mac's check under "
                         "this system, torch and model; on the processor - checked behind the window's first page, on "
                         "the GPU from the start after a pass")
    return lines


def forget() -> None:
    """No folders, no answer, nothing checked (a new session in the same process: the tests)."""
    global _folders, _session
    with _lock:
        _folders, _session = None, None
        _keys.clear()
        _checked.clear()


__all__ = ["Behind", "FILE", "LAMA", "LAMA_LEVELS", "LAMA_WINDOW", "LAYOUT", "LAYOUT_PAGE", "LAYOUT_PX", "LAYOUT_SCORE",
           "PARTS", "check_due", "compare_lama", "compare_layout", "describe", "due", "files_of", "forget",
           "lama_input", "layout_page", "passed", "use", "wanted"]
