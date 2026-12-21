"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the introduction video of TASlation (made for 2.0.0, the erase shown
close since 2.2.1) for posts - the opening (the four steps of a page turned, TASlation's layers, its speed in real
time), a run of feature beats (the first of them lettering on the drawing erased and the drawing filled in, close), an
end card - made from recordings of the stand-in viewer with TASlation's see-through layer and panes over it, over
public sample pages, in English. Never part of a release; the videos and the recordings show CC BY-NC pages and are
never committed or shipped.

    python tools/promo_video.py record --out SPEED.zip [--turns 1]                    (the speed, Reader mode)
    python tools/promo_video.py opening-record --out ASSETS.zip                       (the opening's pictures)
    python tools/promo_video.py features-record --out FEATURES.zip                    (the feature run's scenes)
    python tools/promo_video.py features-record --out BACKGROUND.zip --beat background
    python tools/promo_video.py features-record --out DRAWN.zip --beat drawn [--dry]
    python tools/promo_video.py features-record --out COMPARE.zip --beat compare [--dry]
    python tools/promo_video.py features-record --out LIGHT.zip --beat light [--dry]          (the GPU's take)
    python tools/promo_video.py features-record --out LIGHT-CPU.zip --beat light-cpu [--dry]  (the processor's)
        every recorder also takes [--fps 12] [--standin-size 1500x900] [--standin-monitor 2] [--browser auto|chrome|
        edge] [--series 1] [--first N] [--models DIR] [--beside-a-running-one]
    python tools/promo_video.py features --out NAME.mp4 (--sample | --recording FEATURES.zip --assets ASSETS.zip
                                         --speed SPEED.zip) [--with background=BACKGROUND.zip] [--no-opening]
                                         [--stills FOLDER] [--turn-stills FOLDER] [--stills-only] [--parts a,b]
                                         [--bitrate 2.5] [--profile baseline|main|high] [--keep-recording]
    python tools/promo_video.py features --only --with drawn=DRAWN.zip [--with compare=COMPARE.zip]
                                         [--with light=LIGHT.zip] [--with light-cpu=LIGHT-CPU.zip] --out NAME.mp4
                                         [--stills FOLDER] [--stills-only] [--keep-recording]
                                                                                     (a beat alone, --sample too)
    python tools/promo_video.py light-card --out CARD.png (--sample | [--with light=LIGHT.zip]
                                           [--with light-cpu=LIGHT-CPU.zip] [--notes light=TAKE.json])
                                                                  (the light beat's opening card alone, no window)
    python tools/promo_video.py opening --out NAME.mp4 (--sample | --assets ASSETS.zip) [--speed SPEED.zip |
                                        --no-speed] [--size 1280x720] [--fps 30] [--end-card [--news LINE]]
                                        [--stills FOLDER]
    python tools/promo_video.py render REC.zip [REC_B.zip] --out NAME.mp4 [--title TEXT] [--fmt auto|mp4|gif]
    python tools/promo_video.py info REC.zip [REC_B.zip]
    python tools/promo_video.py sample --out FOLDER [--fmt auto|mp4|gif]

**The recorders** (*record*, *opening-record*, *features-record*) are runs of `tools/intro_video.py`'s record with a
plan of this tool's (`intro_video.RecordPlan`), and so of `tools/standin_e2e.py` in its real mode:

* the stand-in: `standin_viewer`'s page in a throwaway Chrome or Edge window of its own (a scratch profile, deleted
  at the end) at the top left of monitor *--standin-monitor* (no window of another program may lie there), sharp from
  the start (no wait of the viewer's in the figures). Its pages are OpenMantra's ("Towards Fully Automated Manga
  Translation", Ryota Hinami, Shonosuke Ishiwatari, Kazuhiko Yasuda, Yusuke Matsui, AAAI 2021; published by Mantra
  Inc., CC BY-NC 4.0), read in place from the public sample set ``~/.taslation/datasets/openmantra`` by file URL: the
  *--series*-th series of the sorted list (never named here), from *--first*. The stand-in turns its pages BY ITSELF
  from its script (each hold let go by the scenes through the control file in the scratch folder): no key, no click
  of the system's is ever sent to any window;
* TASlation in this process as `tools/standin_e2e.py` starts it: its see-through layer and panes over the stand-in
  (its window picked by the token in its title, never by the viewer chooser), in English, on a scratch state folder,
  the offline guard on, the real OCR models (TASLATION_MODELS_DIR) and the translation engine TASlation starts itself
  on a free port of its own (and stops at its end); in Reader mode (*record*, *opening-record*, the background beat)
  or editing (*features-record*);
* the pictures: copies of the screen in the stand-in's client area, about *--fps* a second, each kept only after the
  intro tool's checks (no window of another program over the copy, the foreground never taken) - so the see-through
  layer and the panes are in them as a person sees them. The pointer in them is the tool's own drawing; its clicks
  and drags are messages POSTED to TASlation's own windows, and its dialogs' buttons are called by their own actions:
  never the system's pointer or keyboard;
* what the scenes note goes into the recording beside the pictures - moments, boxes of regions and of dialogs' parts
  (the copy's pixels), counts - numbers and ids only (`intro_video.check_no_text`); nothing of the pages' text is
  printed, logged or kept.

**record** (`speed_program`): the first page translated and at rest, then *--turns* turns, each let go by the scene,
its page translated, the window at rest before and after; timed as the README's figures are (`speed_meta`:
`tools/standin_e2e.py`'s turn rows, from the stand-in's sharp frame of the turn to the first picture of the page with
lettering, and to the finished page), with the GPU the computer reports; the figures printed.
**opening-record** (`opening_program`): the stand-in's own picture and the see-through layer before a turn and as the
page turned to fills in, and that page's capture, regions (with, for each, whether the render judges it lettering on
the drawing, which LaMa fills in: `artwork.on_art`), lines (in memory, drawn into a picture), lettered page and erased
page (erased as the render erased it), into an assets file; the recording made on the way is deleted. The page that
shows the erase best is one with lettering on the drawing on the screen turned to: *--first* picks it (the stand-in
pairs the pages from *--first* on two by two, the first of a pair on the right).
**features-record** (`feature_program`, editing): a box put back onto its bubble (dragged off it first), one resized,
one drawn on the empty ground (dropped first), one rewritten in the region editor, one given bold, italic and a font,
a name of the page put in the series sheet, a word found and replaced, Reader mode checked in the left pane, the
original under the pointer. A scene of `FEATURE_NEEDED` that fails ends the recording; another that fails is noted
and its tile is left out of the video (the report says which). *--beat background* (`behind_program`, Reader mode):
three screens turned past, each on show for 0.9 s, the page on show translated first, the pages turned past done in
the background while the right pane counts them down, then one turned back to - there lettered (shown in real time
from the turn to its lettering: `behind_plan`). *--beat drawn* (`drawn_program`, editing; its page by default
DRAWN_SERIES and DRAWN_FIRST, chosen for a large word drawn into the picture outside any bubble): the regions found
over the word dropped, the page held in Reader mode, then a rectangle dragged round the word (a region added, read,
translated as a sound effect where its reading is a sound word of the program's list, and lettered: the take notes
its kind, ``kind``, the program's answer, ``auto_text``, and its size, ``read_size``), its region editor opened (its
Kind in sight): Erase set to "Redraw the picture", the translation DRAWN_WORD typed in place of the program's, the
effects' preset DRAWN_PRESET chosen and Adjust...'s number boxes stepped (DRAWN_ADJUST), Bold pressed in the format
bar, the size left automatic where it fills the place (``auto_size``; DRAWN_AUTO_FILLS) and typed only where it does
not (DRAWN_SIZE_SHARE of the region's height, ``size_typed``), the page following each change, Save, then Reader mode
checked: the finished page as a reader sees it, with no box, held. The window's session has art_erase "lama"
(DRAWN_SETTINGS: as a computer with a GPU erases by default, the inpainting model at once for every region and the
layout model with it, here on the processor), and the take notes what drew the word's place again (``erased_with``:
"model", "later", "none"). Its lists are chosen with their own selection event, its buttons by their
own actions; what the take did is printed (``drawn_take``: numbers and ids). *--dry* prints the take's steps, the
page, the word's box, the session's settings and the video's moments, and opens nothing. *--beat compare*
(`compare_program`, editing, in the drawn beat's session; its page by default COMPARE_SERIES and COMPARE_FIRST, chosen
for a line whose translation the program gives with the wrong person and whose right one Compare lists, more than one
word changing - looked at without a window, the translator on the GPU and on the processor): the page held in Reader
mode with that line on it as the program translated it (``answer_before``), the line's region editor opened with a
double click (its Subject row and Compare in sight), Compare pressed and its rows waited for (``rows``,
``row_subjects``, ``compare_s``: the take fails where no row of the subject COMPARE_SUBJECT holds a translation other
than the line's own), that row clicked - its translation in the box, the Subject list set to it (``answer_taken``,
``subject_after``), the rows held with it marked -, the page following, Save
(``answer_after``), then Reader mode checked, held; printed as ``compare_take``. *--beat light* (`light_program`,
the GPU's take, Reader mode, the session's default settings; its pages by default LIGHT_SERIES from LIGHT_FIRST, the
screens the feature run and the background beat show; `LIGHT_SCRIPT`): one screen turned by the stand-in, then three
fast (the first two on show 0.9 s) to the page in front, the pages turned past waited for done (the right pane's
counts), then two turns back, each screen waited for lettered (LIGHT_PAGE_S at the most, or the take fails with a
line saying which); noted, numbers only (`light_meta`): per turn its role, the stand-in's sharp frame of it, the first
bubble and the page done as the window showed them (standin_e2e's turn rows) and the regions translated; the right
pane's counts, and its stack of the pages in play with each picture kept (`stack_now`: its box and its cards' states; a
take whose pane showed none fails); the most dedicated card memory of this process and of the translation program it
started, and the card's size, as tools/gpu_room_bench.py reads them (none without an NVIDIA card; never the card's
name); where the window placed its work (``ran_on``); what its figures bear out (``claims``, `light_claims`); printed as
``light_take``. *--beat light-cpu*, the processor's take: the one turn, recorded as the GPU's, with the settings
``ocr_runs_on`` and ``translator_device`` set to cpu and the card hidden from it (`LIGHT_CPU_SETTINGS`, `hide_gpu`),
failing where any part was placed on the GPU all the same; printed as ``light-cpu_take``. Every wait of the drawn and
the compare take ends on its
state, at the most a slow computer's (DRAWN_FIRST_S, DRAWN_WORK_S, DRAWN_FOLLOW_S: the page until it shows the
editor's newest change, `preview_caught_up`), so that it holds on GitHub's runners, the CPU doing it all
(.github/workflows/promo-record.yml, with *--standin-monitor 1*, *--timeout*, *--tidy-runner-desktop* and
*--evidence-dir*, the last two refused on any other computer).

**features** makes the whole video (1280x720, 30 frames a second, an MP4 at 2.5 Mbit/s through Media Foundation's
own sink writer): the opening (*--assets*, *--speed*), the run of feature beats (`FEATURES`: data, in the order of
the README's Features list, each beat a picture composed for the frame from close cuts of the recorded window,
arrows, labels and rings, or a drawing; *--with background=REC* puts the background beat first), and an end card of
facts (the name, the version from the code, the README's idea, its Free line, the address). Before them all, where
the opening's assets hold lettering on the drawing, the erase beat (`ERASE_BEAT`, the README's sentence of the
erase): a cut close round that lettering and the translation lettered for it (`erase_close`, never cutting it off at
the page's edge) in the assets' own pictures, in three states one after
another in one place - the page as the viewer shows it, the lettering erased with the drawing filled in by LaMa, the
translation lettered on it - each with its step at the right (assets that hold none, or say nothing of it, leave the
beat out, and the report says so). Each cut runs in real time; the waits between its moments are cut, never shown
faster. *--only* makes the beats *--with* names alone, each with its headline, then the end card (no opening, no
feature run, no *--recording*): the drawn beat (`drawn_plan`) shows the page close round the word at the left as each
step is taken, the region editor's part in use at the right under the steps, then the page before and after one above
the other; the report says what the take did and how much the word's place changed between them (``word_changed``:
about 0 where nothing was done). The compare beat (`compare_plan`) shows the page close round the line at the left,
the steps and the region editor's part in use at the right - its Subject row and Compare, the rows, the translation's
box -, then the line before and after side by side (``line_changed``). The light beat ("Lightweight", `light_plan`)
with one take opens on a card of its own figures held LIGHT_CARD_S (`light_card_of`, `draw_light_card`: a column for
the GPU's take, *--with light*, or the processor's, *--with light-cpu* - the first bubble and the screen's pages in
seconds, the most card memory with the card's size); with both takes on none, scene 1 showing their figures as they
come. Its scenes, each opened by a card of its own (`LightScene`: its number and title over the whole frame,
LIGHT_SCENE_S), are in real time with a stopwatch from each turn stopping at its page done, never faster and never cut
inside a turn: with both takes their single turns side by side from one moment after their turns (`light_sbs`, each
its spread, `light_spread`), the GPU's resting on its page done while the processor's fills in, the words of each
moment under them (`LightSay`: the GPU's pace only once its screen is done and as the README says it only where its
figures agree, ``reading_pace``; then that it runs on the processor alone, its first bubble, its screen done), with
the processor's take alone its single turn whole, its first bubble and its screen done marked as they come; then of
the GPU's take the fast turns to the page in front and the background work after it, the right pane from its top
(the state, the pages left, `light_insets`) to its stack of the pages in play enlarged beside the window from the
take's own pictures (`draw_light_stack`, its words only what it shows, the card memory under the window where no card
opened; the background work cut only where the video would run past LIGHT_VIDEO_MOST_S, its seconds said), and each
turn back to a page passed (with both takes the first alone, LIGHT_BACKS_BOTH); a caption or a scene's title is said
only where the take's figures bear it out (`light_claims`), plain words elsewhere, and the report's ``light_take``
holds the figures, the claims and the captions refused. *--stills* writes frames of the opening's parts, a frame of
each beat at its fullest (of the erase beat, each state; of the drawn and the compare beat, each step's end; of the
light beat, its card as ``light_card.png`` where it opens on one, each scene's card, the side by side's words each in
the middle of its time, the processor's turn alone, the stack paused, following and done, each turn back) and one of
the end card, *--turn-stills* the frames where texts take their turns, *--parts* a preview of some parts; *--sample*
draws made-up pictures (no window, no model, no manga page). The recordings are deleted once the video is written
(*--keep-recording* keeps them).

**light-card** draws the light beat's opening card alone into a PNG, as the video's frame shows it (with both takes
the video opens on none: drawn all the same), from the light takes' recordings' notes (*--with light=*,
*--with light-cpu=*), their printed takes (*--notes light=TAKE.json*) or the made-up takes (*--sample*): no window, no
model, no page; its look can be judged before a video is made.

**opening** makes the opening alone (with *--end-card*, a whole video of its own). The speed in it: TASlation's
see-through layer over the stand-in in real time while a recording of *record*'s is turned, a clock from the turn's
sharp frame, and the recording's own times to the first bubble and to the whole screen; the README's figures (for a
screen of one page or of two) said only where every turn agrees with them; the caption names the GPU the recording's
computer reported; once the screen is finished, a line that it runs without a GPU too.

Every text of the video follows a sentence of README.md, docs/MANUAL.md or docs/LEGAL.md (`Cite`, checked by the
tests word for word) or is marked as the tool's own words (`Said.own`). On every frame that shows a page, small but
readable, the credit the dataset's licence asks for (`CREDIT`). The video may be written into a repository only where
git ignores the path (``promo/`` of the main checkout).

**render** puts recordings of *record*'s side by side at real speed with a stopwatch a page (the comparison video of
1.x, kept for recordings made with it); **info** prints a recording's facts (numbers only); **sample** proves that
rendering without a window, a model or a manga page."""

from __future__ import annotations

import argparse
import bisect
import contextlib
import hashlib
import io
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Container, Iterable, Iterator, Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
REAL_STATE = Path.home() / ".taslation"
CREDIT = "Sample pages: OpenMantra dataset (Mantra Inc., CC BY-NC 4.0), modified"
PROJECT = "github.com/tamachi955/taslation"
FORMAT = 1  # the recording file's
LETTERED_KINDS = ("filling", "final", "translated")  # what the window's page shows when it shows lettering
MAX_END_LINES = 4
CUT_TOLERANCE_MS = 60.0  # a pause shown this much shorter than it was is one cut
NOTE_REAL = "Real time"
NOTE_SIDES = "Real time. Both sides start each page at the same moment"
NOTE_START = "Real time. The clock starts as the window appears"
NOTE_START_SIDES = "Real time. Both clocks start as each window appears"
MODES = ("turns", "start", "turn_at_ready")  # a recording of turns after the start-up; from the start; a turn at ready
MIN_SPED_MS = 1000.0  # a stretch of the start shorter than this is shown as it was
END_HOLD_S = 2.5  # a made-up recording goes on this long after its last page finished

# colours of the video
BG = (16, 16, 18)
HEADER_BG = (30, 31, 34)
CAPTION_BG = (22, 22, 24)
TEXT = (242, 242, 242)
DIM = (150, 152, 158)
GREEN = (86, 211, 120)
AMBER = (240, 180, 60)


def now_ms() -> float:
    return time.time() * 1000.0


def speed_text(factor: float) -> str:
    return f"x{factor:g}"


def sped_note(factor: float) -> str:
    """The caption while a stretch is shown *factor* times faster."""
    return f"Shown {factor:g} times faster ({speed_text(factor)}). The clocks show real seconds"


# ---------------------------------------------------------------------------------------------------- the files
def git_ignored(path: Path) -> bool | None:
    """Whether *path* lies in a git work tree: None when it does not; else whether git ignores it there."""
    path = Path(path).resolve()
    folder = path.parent
    while not folder.exists():
        folder = folder.parent
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=folder, capture_output=True, text=True,
                             timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None if not path.is_relative_to(ROOT) else False
    if top.returncode != 0:
        return None
    check = subprocess.run(["git", "check-ignore", "-q", str(path)], cwd=folder, capture_output=True, timeout=20)
    return check.returncode == 0


def check_video_path(path: Path) -> Path:
    """A video goes outside every repository, or where git ignores it (``promo/``): never where it could be
    committed."""
    path = Path(path).resolve()
    if path.is_relative_to(REAL_STATE.resolve()):
        raise SystemExit("a video never goes into ~/.taslation")
    if git_ignored(path) is False:
        raise SystemExit(f"{path} could be committed: write videos where git ignores them (promo/, excluded in "
                         ".git/info/exclude) or outside the repository")
    return path


def check_scratch_path(path: Path) -> Path:
    """A recording, and the scratch of a run, go outside every repository and outside ``~/.taslation``."""
    path = Path(path).resolve()
    if path.is_relative_to(REAL_STATE.resolve()) or path.is_relative_to(ROOT) or git_ignored(path) is not None:
        raise SystemExit(f"{path}: recordings go into a scratch folder, not into a repository nor ~/.taslation")
    return path


# ---------------------------------------------------------------------------------------------------- the recording
class RecordingWriter:
    """A recording file being written: the pictures as they come (JPEG; one the same as the picture before it is
    kept once, its time noted all the same), then its facts (`finish`, ``meta.json``)."""

    def __init__(self, path: Path, quality: int = 92):
        self.path = Path(path)
        self.quality = quality
        self.zip = zipfile.ZipFile(self.path, "w", compression=zipfile.ZIP_STORED)
        self.frames: list[tuple[float, str]] = []
        self.stored = 0
        self.size: tuple[int, int] | None = None  # the first picture's
        self.last_size: tuple[int, int] | None = None  # ... and the last one's
        self._digest = b""
        self.lock = threading.Lock()

    def add(self, t: float, image: Image.Image) -> bool:
        """The picture *image* taken at *t* (ms since the epoch); False when it is the one before again."""
        rgb = image if image.mode == "RGB" else image.convert("RGB")
        digest = hashlib.blake2b(rgb.tobytes() + repr(rgb.size).encode(), digest_size=16).digest()
        with self.lock:
            if self.frames and digest == self._digest:
                self.frames.append((t, self.frames[-1][1]))
                return False
            name = f"frames/{self.stored:06d}.jpg"
            buffer = io.BytesIO()
            rgb.save(buffer, format="JPEG", quality=self.quality, subsampling=0)
            self.zip.writestr(name, buffer.getvalue())
            self.stored += 1
            self.size = self.size or rgb.size
            self.last_size = rgb.size
            self._digest = digest
            self.frames.append((t, name))
            return True

    def put(self, name: str, image: Image.Image) -> str:
        """*image* kept beside the pictures as the PNG file *name* (a page as the window lettered it, which a video
        is composed from); its name."""
        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="PNG")
        with self.lock:
            self.zip.writestr(name, buffer.getvalue())
        return name

    def finish(self, meta: dict[str, Any]) -> Path:
        with self.lock:
            data = dict(meta)
            data["format"] = FORMAT
            data.setdefault("picture", list(self.size) if self.size else None)
            data["frames"] = [[round(t, 1), name] for t, name in self.frames]
            self.zip.writestr("meta.json", json.dumps(data, indent=0, default=str))
            self.zip.close()
        return self.path

    def abandon(self) -> None:
        with contextlib.suppress(Exception):
            self.zip.close()
        with contextlib.suppress(OSError):
            self.path.unlink()


class Recording:
    """A recording file read back: its facts (`meta`), its pictures by time (`at`, `picture`) and its pages' times
    (`pages`)."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.zip = zipfile.ZipFile(self.path, "r")
        self.meta: dict[str, Any] = json.loads(self.zip.read("meta.json").decode("utf-8"))
        if self.meta.get("format") != FORMAT:
            raise SystemExit(f"{self.path}: not a recording of this tool's (format {self.meta.get('format')})")
        self.frames = [(float(t), str(name)) for t, name in self.meta.get("frames", [])]
        if not self.frames:
            raise SystemExit(f"{self.path}: the recording holds no picture")
        self.times = [t for t, _name in self.frames]
        self.mode = str(self.meta.get("mode") or "turns")
        if self.mode not in MODES:
            raise SystemExit(f"{self.path}: a recording of an unknown kind ({self.mode})")
        turns = list(self.meta.get("turns", []))
        if self.mode == "start":  # the page on show at the launch, timed from the window's appearance
            turns = [start_turn(self.meta, self.appeared)] + turns
        self.pages = page_times(turns, self.meta.get("displays", []), self.meta.get("results", []), self.end)
        self._lettered = [lettered_line(turn, self.meta.get("displays", [])) for turn in self.pages]

    @property
    def label(self) -> str:
        return str(self.meta.get("label") or "")

    @property
    def first(self) -> float:
        return self.times[0]

    @property
    def from_start(self) -> bool:
        return self.mode != "turns"

    @property
    def appeared(self) -> float:
        """The window's appearance (``appeared_t``: its first picture not of one colour); the first picture where the
        recording does not say."""
        value = self.meta.get("appeared_t")
        return float(value) if value is not None else self.times[0]

    @property
    def ready_t(self) -> float | None:
        value = self.meta.get("ready_t")
        return float(value) if value is not None else None

    @property
    def end(self) -> float:
        return float(self.meta.get("end_t") or self.times[-1])

    @property
    def size(self) -> tuple[int, int]:
        size = self.meta.get("picture") or Image.open(io.BytesIO(self.zip.read(self.frames[0][1]))).size
        w, h = size
        return int(w), int(h)

    def at(self, t: float) -> str:
        """The picture on show at *t*: the last one taken at *t* or before (the first one before it)."""
        i = bisect.bisect_right(self.times, t) - 1
        return self.frames[max(0, i)][1]

    def picture(self, name: str) -> Image.Image:
        return Image.open(io.BytesIO(self.zip.read(name))).convert("RGB")

    def lettered(self, index: int, t: float) -> int:
        """How many bubbles page *index* (of `pages`) showed lettered at *t*, by the window's own page events."""
        times, counts = self._lettered[index]
        i = bisect.bisect_right(times, t) - 1
        return counts[i] if i >= 0 else 0

    def close(self) -> None:
        self.zip.close()


def start_turn(meta: dict[str, Any], appeared: float) -> dict[str, Any]:
    """A recording from the start: its first page is the one the stand-in showed at the launch, its "turn" the
    window's appearance (no turn was made: the clock of the start begins there)."""
    return {"k": 0, "t": float(appeared), "screen": meta.get("start_screen") or [0, 0], "start": True,
            "sharp_t": None, "released_t": None}


def start_facts(rec: Recording) -> dict[str, Any] | None:
    """The start of a recording from the start, in seconds: the appearance after the launch, ready after the
    appearance (and after the launch); from the start: the first page's first bubble and last from the appearance;
    at ready: the turn after ready, its first bubble and last from the turn, and from its sharp frame."""
    if not rec.from_start:
        return None

    def s(ms: float | None) -> float | None:
        return None if ms is None else round(ms / 1000, 2)

    meta, appeared, ready = rec.meta, rec.appeared, rec.ready_t
    launch = meta.get("launch_t")
    out: dict[str, Any] = {"mode": rec.mode,
                           "appeared_after_launch_s": s(appeared - float(launch)) if launch is not None else None,
                           "ready_after_appeared_s": s(ready - appeared) if ready is not None else None,
                           "ready_after_launch_s": s(ready - float(launch)) if ready is not None and launch else None}
    if not rec.pages:
        return out
    page = rec.pages[0]
    if rec.mode == "start":
        out.update(first_bubble_after_appeared_s=s(page.get("first_ms")),
                   last_bubble_after_appeared_s=s(page.get("page_ms")),
                   finished_after_appeared_s=s(page.get("result_ms")), bubbles=page.get("bubbles"))
    else:
        sharp = page.get("sharp_t")
        out.update(turn_after_ready_s=s(page["t"] - ready) if ready is not None else None,
                   turn_after_appeared_s=s(page["t"] - appeared),
                   first_bubble_after_turn_s=s(page.get("first_ms")),
                   last_bubble_after_turn_s=s(page.get("page_ms")),
                   finished_after_turn_s=s(page.get("result_ms")),
                   first_bubble_after_sharp_s=s(page["first_t"] - float(sharp))
                   if sharp is not None and page.get("first_t") is not None else None,
                   last_bubble_after_sharp_s=s(page["stop_t"] - float(sharp))
                   if sharp is not None and page.get("stop_t") is not None else None,
                   bubbles=page.get("bubbles"))
    return out


def _screen(value: Any) -> tuple[int, bool] | None:
    if value is None:
        return None
    try:
        page, spread = value
        return int(page), bool(int(spread))
    except (TypeError, ValueError):
        return None


def _mine(turn: dict[str, Any], displays: Sequence[dict[str, Any]], end: float) -> list[dict[str, Any]]:
    """The window's page events of the page *turn* turned to (from its turn to the next, ``turn["until"]``): those
    whose picture is of that screen; where the window's pictures carry no readable code at all (another stand-in),
    those after the first picture of the viewer's own (``live``) after the turn."""
    a, c, screen = turn["t"], turn.get("until", end), _screen(turn.get("screen"))
    spell = [d for d in displays if a <= float(d["t"]) < c]
    if any(d.get("screen") is not None for d in displays):
        return [d for d in spell if _screen(d.get("screen")) == screen]
    live = next((i for i, d in enumerate(spell) if d.get("kind") == "live"), None)
    return spell[live + 1:] if live is not None else []


def page_times(turns: Sequence[dict[str, Any]], displays: Sequence[dict[str, Any]],
               results: Sequence[dict[str, Any]], end: float) -> list[dict[str, Any]]:
    """Each turn's times (ms since the epoch; ``*_ms`` from the turn): ``t`` the stand-in's draw of the new page, the
    first bubble lettered on it, the last (``stop_t``: the first page event that shows as many lettered as the
    finished page holds; the finished page's own time when none did, or when it holds none), the finished page
    (``result_t``, the window's result on the page) and its bubbles; ``finished`` False when no result came before the
    next turn."""
    displays = sorted(displays, key=lambda d: float(d["t"]))
    out: list[dict[str, Any]] = []
    for i, raw in enumerate(turns):
        if raw.get("t") is None:
            continue
        turn = dict(raw)
        turn["t"] = float(turn["t"])
        nxt = next((float(u["t"]) for u in turns[i + 1:] if u.get("t") is not None), float(end))
        turn["until"] = nxt
        screen = _screen(turn.get("screen"))
        mine = [d for d in _mine(turn, displays, end) if d.get("kind") in LETTERED_KINDS]
        result = next((r for r in sorted(results, key=lambda r: float(r["t"]))
                       if turn["t"] <= float(r["t"]) < nxt
                       and (_screen(r.get("screen")) in (screen, None))), None)
        first = next((float(d["t"]) for d in mine if int(d.get("lettered") or 0) >= 1), None)
        stop = bubbles = None
        if result is not None:
            bubbles = int(result.get("bubbles") or 0)
            reached = next((float(d["t"]) for d in mine if bubbles and int(d.get("lettered") or 0) >= bubbles), None)
            stop = min(reached, float(result["t"])) if reached is not None else float(result["t"])
            if bubbles and first is None:
                first = stop
        turn.update(first_t=first, stop_t=stop, result_t=float(result["t"]) if result else None, bubbles=bubbles,
                    finished=result is not None)
        a = turn["t"]
        turn.update(first_ms=None if first is None else round(first - a, 1),
                    page_ms=None if stop is None else round(stop - a, 1),
                    result_ms=None if result is None else round(float(result["t"]) - a, 1))
        out.append(turn)
    return out


def lettered_line(turn: dict[str, Any], displays: Sequence[dict[str, Any]]) -> tuple[list[float], list[int]]:
    """The bubbles page *turn* showed lettered, as its page events came: (times, counts); the finished page's count
    from its stop on."""
    mine = _mine(turn, sorted(displays, key=lambda d: float(d["t"])), turn.get("until", math.inf))
    times, counts = [turn["t"]], [0]
    for d in mine:
        n = int(d.get("lettered") or 0) if d.get("kind") in LETTERED_KINDS else 0
        if turn.get("stop_t") is not None and float(d["t"]) >= turn["stop_t"]:
            n = max(n, int(turn.get("bubbles") or 0))
        times.append(float(d["t"]))
        counts.append(n)
    if turn.get("stop_t") is not None:
        times.append(turn["stop_t"])
        counts.append(int(turn.get("bubbles") or 0))
        order = sorted(range(len(times)), key=lambda k: (times[k], k))
        times, counts = [times[k] for k in order], [counts[k] for k in order]
        # from the stop on the page holds its bubbles (a later event of the page may count them otherwise)
        counts = [max(c, int(turn.get("bubbles") or 0)) if t >= turn["stop_t"] else c for t, c in zip(times, counts)]
    return times, counts


# ---------------------------------------------------------------------------------------------------- the plan
@dataclass
class Options:
    """How the video is cut (ms): *lead* the time before a turn shown at a page's start (*first_lead* for the first
    page: the page before it is the one the start-up translated), *max_pause* the longest pause between two pages
    shown as it was, *end_hold* after the last page, the cards."""

    lead_ms: float = 500.0
    first_lead_ms: float = 0.0
    max_pause_ms: float = 2500.0
    end_hold_ms: float = 2000.0
    title_ms: float = 2500.0
    end_ms: float = 4500.0
    pages: tuple[int, int] | None = None  # FROM-TO, 1-based, of the recorded turns
    # a recording from the start: its quiet stretch shown *start_speed* times faster (1: in full), from *start_head*
    # after the appearance to *real_before* before the first of the first bubbles (from the start) or the turn (at
    # ready)
    start_speed: float = 4.0
    start_head_ms: float = 1000.0
    real_before_ms: float = 1500.0
    # the feature's name in the caption of every page frame (a video after the opening has no title card: its
    # feature is named in its own part)
    feature: str = ""


@dataclass
class Segment:
    """A stretch of the video: a card, or a page (*index* into each recording's pages, *number* its place in the
    video), shown from *lead* ms before its turn to *body* + *tail* ms after it (*body*: the slowest side's page);
    *cut_before* / *cut_after*: the pause before / after it was shortened (real and shown ms of the side whose page
    took longest); *speeds*: stretches of it shown faster, each (from, to, how many times faster), in ms from the
    turn (*ms* is what the video shows: those stretches take their real time divided by their factor)."""

    kind: str
    ms: float
    number: int = 0
    index: int = 0
    lead: float = 0.0
    body: float = 0.0
    tail: float = 0.0
    cut_before: tuple[float, float] | None = None
    cut_after: tuple[float, float] | None = None
    speeds: tuple[tuple[float, float, float], ...] = ()

    def u_at(self, local: float) -> float:
        """The real time (ms from the turn) shown *local* ms into the segment."""
        u, left = -self.lead, local
        for a, b, factor in self.speeds:
            if left <= a - u:
                return u + left
            left -= a - u
            if left <= (b - a) / factor:
                return a + left * factor
            left -= (b - a) / factor
            u = b
        return u + left

    def factor_at(self, local: float) -> float:
        """How many times faster than real time the video runs *local* ms into the segment (1.0: real time)."""
        u = self.u_at(local)
        return next((factor for a, b, factor in self.speeds if a <= u < b), 1.0)


def shown_ms(real: float, speeds: Sequence[tuple[float, float, float]]) -> float:
    """What *real* ms with *speeds* in them take in the video."""
    return real - sum((b - a) * (1.0 - 1.0 / factor) for a, b, factor in speeds)


def sped(a: float, b: float, factor: float) -> tuple[tuple[float, float, float], ...]:
    """The stretch from *a* to *b* (ms from the turn) shown *factor* times faster: none where the factor is 1 or less,
    or the stretch shorter than MIN_SPED_MS."""
    return ((a, b, float(factor)),) if factor > 1.0 and b - a >= MIN_SPED_MS else ()


def kind_of(recs: Sequence[Recording]) -> str:
    """The kind of the recordings of one video (`MODES`): two side by side are of one kind."""
    modes = {r.mode for r in recs}
    if len(modes) != 1:
        raise SystemExit("two recordings side by side are of one kind (both from the start, both a turn at ready, "
                         "or both of turns)")
    return modes.pop()


def page_span(rec: Recording, index: int) -> float:
    """How long page *index* of *rec* is timed: from its turn to its last bubble lettered; to the next turn when it
    never finished."""
    page = rec.pages[index]
    return float(page["page_ms"]) if page.get("page_ms") is not None else float(page["until"] - page["t"])


def plan(recs: Sequence[Recording], opts: Options) -> list[Segment]:
    """The video's segments: the title card, the pages, the end card (see `Segment`). A recording from the start
    whose first page is shown: from the start, that page from the appearance on (no lead: nothing was there before
    it); at ready, the turn's lead the longest stretch from a side's appearance to its turn; the stretch of it the
    options say shown faster (`Options.start_speed`)."""
    mode = kind_of(recs)
    count = min(len(r.pages) for r in recs)
    if count == 0:
        raise SystemExit("the recording holds no timed page")
    lo, hi = opts.pages or (1, count)
    if not 1 <= lo <= hi <= count:
        raise SystemExit(f"--pages is a stretch within 1-{count}")
    indexes = list(range(lo - 1, hi))
    spans = [[page_span(r, i) for r in recs] for i in indexes]
    bodies = [max(s) for s in spans]
    slowest = [max(range(len(recs)), key=lambda s, row=row: row[s]) for row in spans]
    pauses: list[tuple[float, float]] = []  # (real, shown) after each page but the last, of its slowest side
    for j, i in enumerate(indexes[:-1]):
        rec = recs[slowest[j]]
        real = rec.pages[i + 1]["t"] - (rec.pages[i]["t"] + spans[j][slowest[j]])
        pauses.append((max(0.0, real), max(0.0, min(opts.max_pause_ms, real))))
    first = indexes[0]

    def room_before(r: Recording) -> float:  # from the page before's last bubble (or the first picture) to the turn
        before = r.pages[first - 1].get("stop_t") if first > 0 else None
        return r.pages[first]["t"] - (before if before is not None else r.first)

    # (the first page of the recording: the page before it is the start-up's, shown for *first_lead* at most)
    lead0 = min([opts.first_lead_ms if first == 0 else opts.lead_ms] + [room_before(r) for r in recs])
    leads = [max(0.0, lead0)] + [min(opts.lead_ms, shown * 0.4) for _real, shown in pauses]
    speeds0: tuple[tuple[float, float, float], ...] = ()
    if mode == "start" and first == 0:  # the clock at the appearance: the stretch before the first bubbles
        leads[0] = 0.0
        firsts = [float(r.pages[0]["first_ms"]) if r.pages[0].get("first_ms") is not None else page_span(r, 0)
                  for r in recs]
        speeds0 = sped(opts.start_head_ms, min(firsts) - opts.real_before_ms, opts.start_speed)
    elif mode == "turn_at_ready" and first == 0:  # each window from its appearance to the turn
        leads[0] = max(0.0, max(r.pages[0]["t"] - r.appeared for r in recs))
        speeds0 = sped(-leads[0] + opts.start_head_ms, -opts.real_before_ms, opts.start_speed)
    last = indexes[-1]
    end_room = min(r.end - (r.pages[last]["t"] + page_span(r, last)) for r in recs)
    tails = [shown - leads[j + 1] for j, (_real, shown) in enumerate(pauses)]
    tails.append(max(0.0, min(opts.end_hold_ms, end_room)))
    cuts: list[tuple[float, float] | None] = []
    for j, (real, shown) in enumerate(pauses):
        # the real time a side's pictures skip between this page's end and the next page's start: its own pause
        # less what is shown of it (its wait for the slowest side, then the pause shown)
        i = indexes[j]
        skipped = [(r.pages[i + 1]["t"] - (r.pages[i]["t"] + spans[j][s])) - (bodies[j] - spans[j][s] + shown)
                   for s, r in enumerate(recs)]
        cuts.append((real, shown) if max(skipped) > CUT_TOLERANCE_MS else None)
    segments: list[Segment] = []
    if opts.title_ms > 0:
        segments.append(Segment("title", opts.title_ms))
    for j, i in enumerate(indexes):
        speeds = speeds0 if j == 0 else ()
        segments.append(Segment("page", shown_ms(leads[j] + bodies[j] + tails[j], speeds), number=j + 1, index=i,
                                lead=leads[j], body=bodies[j], tail=tails[j],
                                cut_before=cuts[j - 1] if j > 0 else None,
                                cut_after=cuts[j] if j < len(cuts) else None, speeds=speeds))
    if opts.end_ms > 0:
        segments.append(Segment("end", opts.end_ms))
    return segments


@dataclass
class SideState:
    """One side of a page's frame: the picture on show (*name*, taken at *source_t*), the stopwatch (*watch_ms*,
    *watch*: "ready" before the turn, "running", "stopped" at the last bubble, "unfinished") and the bubbles
    lettered. A recording from the start also has: *present* (False before the window appeared: nothing to show),
    *first_ms* (the page's first bubble on the stopwatch's clock, from the moment it was lettered on), *start_ms* (the
    start's own clock: from the appearance, stopped at the window's ready) and *ready* (the window said it is ready)."""

    name: str
    source_t: float
    watch_ms: float
    watch: str
    lettered: int
    present: bool = True
    first_ms: float | None = None
    start_ms: float | None = None
    ready: bool = False


def side_state(rec: Recording, index: int, u: float) -> SideState:
    """Side *rec* at *u* ms from page *index*'s turn (negative: before it): its own time, never before the page before
    was finished nor at its next turn or after (a side that waits holds its last picture before it); a recording from
    the start never before the window appeared."""
    page = rec.pages[index]
    a = page["t"]
    src = a + u
    if u < 0 and index > 0 and rec.pages[index - 1].get("stop_t") is not None:
        src = max(src, rec.pages[index - 1]["stop_t"])
    floor = rec.appeared if rec.from_start else rec.first
    present = src >= floor
    src = max(floor, min(src, page["until"] - 1.0))
    span = page_span(rec, index)
    if u < 0:
        watch, ms = "ready", 0.0
    elif page.get("page_ms") is not None and u >= span:
        watch, ms = "stopped", span
    elif page.get("page_ms") is None and u >= span:
        watch, ms = "unfinished", span
    else:
        watch, ms = "running", u
    state = SideState(rec.at(src), src, ms, watch, rec.lettered(index, src) if u >= 0 else 0)
    if rec.from_start:
        first, ready = page.get("first_t"), rec.ready_t
        state.present = present
        state.first_ms = float(first) - a if present and first is not None and u >= 0 and src >= first else None
        state.start_ms = (min(src, ready) if ready is not None else src) - rec.appeared if present else None
        state.ready = present and ready is not None and src >= ready
    return state


@dataclass
class FrameFacts:
    """What one frame of the video shows (for the drawing and the tests)."""

    index: int
    ms: float
    kind: str
    number: int = 0
    of: int = 0
    sides: list[SideState] = field(default_factory=list)
    note: str = ""
    speed: float = 1.0  # how many times faster than real time this frame's stretch is shown


class Video:
    """The video of *recs* (one or two recordings) at *fps*, at most *max_width* pixels wide: its segments (`plan`),
    its layout and its frames (`facts`, `image`)."""

    def __init__(self, recs: Sequence[Recording], opts: Options, title: str = "", end_lines: Sequence[str] = (),
                 labels: Sequence[str] | None = None, fps: float = 30.0, max_width: int = 1280):
        if not 1 <= len(recs) <= 2:
            raise SystemExit("one recording, or two side by side")
        if len(end_lines) > MAX_END_LINES:
            raise SystemExit(f"the end card holds {MAX_END_LINES} lines at most")
        self.recs, self.opts, self.fps = list(recs), opts, float(fps)
        self.title = title.replace("\\n", "\n")
        self.end_lines = [line.replace("\\n", " ") for line in end_lines]
        self.labels = list(labels) if labels else [r.label for r in recs]
        if len(self.labels) != len(recs):
            raise SystemExit("one label for each recording")
        self.mode = kind_of(self.recs)
        self.segments = plan(self.recs, opts)
        self.starts = [0.0]
        for seg in self.segments:
            self.starts.append(self.starts[-1] + seg.ms)
        self.ms = self.starts[-1]
        self.count = max(1, int(math.floor(self.ms * self.fps / 1000.0 + 1e-6)))
        self.pages = sum(1 for s in self.segments if s.kind == "page")
        # (a recording from the start whose first page, the start's, is in the video)
        self.shows_start = self.mode != "turns" and next(s.index for s in self.segments if s.kind == "page") == 0
        self.layout = Layout(self, max_width)
        self._scaled: dict[tuple[int, str], Image.Image] = {}

    def __len__(self) -> int:
        return self.count

    def segment_at(self, ms: float) -> tuple[Segment, float]:
        k = max(0, min(len(self.segments) - 1, bisect.bisect_right(self.starts, ms) - 1))
        return self.segments[k], ms - self.starts[k]

    def note(self, seg: Segment, u: float, speed: float = 1.0) -> str:
        return self.named(self._note(seg, u, speed))

    def named(self, note: str) -> str:
        """*note* after the feature's name, where the video has one (`Options.feature`)."""
        feature = " ".join(self.opts.feature.replace("\\n", " ").split())
        return f"{feature}. {note}" if feature else note

    def _note(self, seg: Segment, u: float, speed: float = 1.0) -> str:
        if speed > 1.0:
            return sped_note(speed)
        two = len(self.recs) == 2
        if self.mode == "start" and seg.index == 0:
            base = NOTE_START_SIDES if two else NOTE_START
        else:
            base = NOTE_SIDES if two else NOTE_REAL
        cut = seg.cut_before if u < 0 else seg.cut_after if u >= seg.body else None
        if cut is None:
            return base
        real, shown = cut
        if len(self.recs) == 2:
            return f"{base}. Pause between pages shortened"
        return f"{base}. Pause between pages shortened from {real / 1000:.1f} s to {shown / 1000:.1f} s"

    def facts(self, i: int) -> FrameFacts:
        ms = i * 1000.0 / self.fps
        seg, local = self.segment_at(ms)
        if seg.kind != "page":
            return FrameFacts(i, ms, seg.kind)
        u, speed = seg.u_at(local), seg.factor_at(local)
        sides = [side_state(r, seg.index, u) for r in self.recs]
        return FrameFacts(i, ms, "page", seg.number, self.pages, sides, self.note(seg, u, speed), speed)

    def notes(self) -> set[str]:
        """Every caption the video's page frames can say (to lay the caption strip out once)."""
        out = {self.named(NOTE_SIDES if len(self.recs) == 2 else NOTE_REAL)}
        for seg in self.segments:
            if seg.kind == "page":
                for u in (-1.0, 1.0, seg.body + 1.0):
                    out.add(self.note(seg, u))
                out.update(self.note(seg, 0.0, factor) for _a, _b, factor in seg.speeds)
        return out

    def scaled(self, side: int, name: str) -> Image.Image:
        key = (side, name)
        picture = self._scaled.get(key)
        if picture is None:
            if len(self._scaled) > 64:
                self._scaled.clear()
            rec = self.recs[side]
            raw = rec.picture(name)
            w, h = self.layout.pictures[side]
            if rec.from_start and raw.size != rec.size:  # (the window still being laid out: at the same scale)
                k = w / rec.size[0]
                shrunk = raw.resize((max(1, round(raw.width * k)), max(1, round(raw.height * k))), Image.LANCZOS)
                picture = Image.new("RGB", (w, h), BG)
                picture.paste(shrunk.crop((0, 0, min(w, shrunk.width), min(h, shrunk.height))), (0, 0))
            else:
                picture = raw if raw.size == (w, h) else raw.resize((w, h), Image.LANCZOS)
            self._scaled[key] = picture
        return picture

    def image(self, facts: FrameFacts) -> Image.Image:
        return self.layout.draw(facts)

    def frames(self) -> Iterator[Image.Image]:
        for i in range(self.count):
            yield self.image(self.facts(i))

    def summary(self) -> dict[str, Any]:
        cuts = [s.number for s in self.segments if s.kind == "page" and s.cut_after is not None]
        out = {"seconds": round(self.ms / 1000, 2), "frames": self.count, "fps": self.fps, "pages": self.pages,
               "size": list(self.layout.size), "pauses_shortened_after_pages": cuts,
               "page_seconds": [[round(page_span(r, s.index) / 1000, 2) for r in self.recs]
                                for s in self.segments if s.kind == "page"],
               "labels": self.labels}
        if self.mode != "turns":
            out["kind"] = self.mode
            out["start"] = [start_facts(r) for r in self.recs]
            out["sped"] = [{"page": s.number, "from_s": round(a / 1000, 2), "to_s": round(b / 1000, 2), "factor": f,
                            "real_s": round((b - a) / 1000, 2), "shown_s": round((b - a) / f / 1000, 2)}
                           for s in self.segments for a, b, f in s.speeds]
        return out


# ---------------------------------------------------------------------------------------------------- the drawing
@lru_cache(maxsize=64)
def font(size: int, bold: bool = False, mono: bool = False) -> Any:
    # (Windows' files, then Linux's, then macOS's, which Pillow looks for in the system's font folders: without any,
    # Pillow's own font, whose letters lie apart enough to be taken for words by `lines_layout`)
    names = (("consolab.ttf", "courbd.ttf", "DejaVuSansMono-Bold.ttf", "Courier New Bold.ttf") if mono else
             ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf") if bold else
             ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "Arial.ttf"))
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size)
    except TypeError:  # (an older Pillow)
        return ImageFont.load_default()


def text_width(text: str, face: Any) -> float:
    return ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(text, font=face)


def fitting_size(texts: Sequence[str], largest: int, smallest: int, width: float) -> int:
    """The largest size from *largest* down to *smallest* at which every one of *texts* is at most *width* wide
    (*smallest* where none is: those are wrapped)."""
    size = largest
    while size > smallest and max((text_width(t, font(size)) for t in texts), default=0) > width:
        size -= 1
    return size


def wrap(text: str, face: Any, width: float) -> list[str]:
    """*text* in lines no wider than *width* (its own line breaks kept; a word longer than that alone on a line)."""
    out: list[str] = []
    for part in text.split("\n"):
        line = ""
        for word in part.split():
            trial = f"{line} {word}".strip()
            if line and text_width(trial, face) > width:
                out.append(line)
                line = word
            else:
                line = trial
        out.append(line)
    return out


def even(n: float) -> int:
    return max(2, int(round(n)) // 2 * 2)


class Layout:
    """Where everything goes: one column per recording (the window's picture, scaled to the column, under a header
    with its label, the page, the stopwatch and the bubbles), a caption strip across the bottom (the note on the
    left, the dataset's credit on the right, or each on a line of its own where they do not fit side by side)."""

    def __init__(self, video: Video, max_width: int):
        self.video = video
        n = len(video.recs)
        self.gap = 12 if n == 2 else 0
        sizes = [r.size for r in video.recs]
        column = min(min(w for w, _h in sizes), (max_width - self.gap * (n - 1)) // n)
        self.column = even(column)
        self.pictures = [(self.column, even(h * self.column / w)) for w, h in sizes]
        self.picture_h = max(h for _w, h in self.pictures)
        width = self.column * n + self.gap * (n - 1)
        self.k = max(0.75, min(1.5, self.column / 640))
        k = self.k
        self.pad = round(12 * k)
        self.label_font, self.page_font = font(round(20 * k), bold=True), font(round(17 * k))
        self.watch_font, self.bubble_font = font(round(40 * k), mono=True), font(round(19 * k))
        self.tag_font = font(round(15 * k), bold=True)
        # a recording from the start: a third row (the first bubble, the start's own clock) and the speed's badge
        self.extra = video.mode != "turns"
        self.extra_font, self.badge_font = font(round(19 * k)), font(round(38 * k), bold=True)
        self.header_h = even(self.pad * 2 + round(24 * k) + round(6 * k) + round(44 * k)
                             + (round(30 * k) if self.extra else 0))
        s = max(1.0, width / 1280)
        size = max(14, round(16 * s))  # (small, but never too small to read)
        self.credit_font = self.note_font = font(size)
        self.margin = round(12 * s)
        widest = max(text_width(note, self.note_font) for note in video.notes())
        self.credit_lines = wrap(CREDIT, self.credit_font, width - 2 * self.margin)
        self.one_line = (len(self.credit_lines) == 1
                         and widest + text_width(CREDIT, self.credit_font) + 3 * self.margin <= width)
        self.row = round(size * 1.55)
        self.caption_pad = round(size * 0.3)
        rows = 1 if self.one_line else 1 + len(self.credit_lines)
        self.caption_h = even(size * 2.1) if self.one_line else even(2 * self.caption_pad + rows * self.row)
        self.size = (even(width), even(self.header_h + self.picture_h + self.caption_h))
        self._captions: dict[str, Image.Image] = {}

    def caption(self, note: str) -> Image.Image:
        """The strip under the pictures: the note, and the dataset's credit (beside it, or under it on lines of its
        own, wrapped where the video is too narrow for it on one line)."""
        strip = self._captions.get(note)
        if strip is None:
            w, h = self.size[0], self.caption_h
            strip = Image.new("RGB", (w, h), CAPTION_BG)
            draw = ImageDraw.Draw(strip)
            if self.one_line:
                draw.text((self.margin, h / 2), note, fill=TEXT, font=self.note_font, anchor="lm")
                draw.text((w - self.margin, h / 2), CREDIT, fill=DIM, font=self.credit_font, anchor="rm")
            else:
                y = self.caption_pad + self.row / 2
                draw.text((self.margin, y), note, fill=TEXT, font=self.note_font, anchor="lm")
                for line in self.credit_lines:
                    y += self.row
                    draw.text((self.margin, y), line, fill=DIM, font=self.credit_font, anchor="lm")
            self._captions[note] = strip
        return strip

    def credit_box(self) -> tuple[int, int, int, int]:
        """Where the credit is on every frame (and nothing else is)."""
        w, h = self.size
        top = h - self.caption_h
        if self.one_line:
            return (int(w - self.margin - text_width(CREDIT, self.credit_font) - 4), top, w, h)
        return (0, top + self.caption_pad + self.row, w, h)

    def card(self, kind: str) -> Image.Image:
        w, h = self.size
        frame = Image.new("RGB", (w, h), BG)
        draw = ImageDraw.Draw(frame)
        room = h - self.caption_h
        s = max(0.7, w / 1280)
        if kind == "title":
            parts = self.video.title.split("\n", 1) if self.video.title else [""]
            big, small = font(round(52 * s), bold=True), font(round(30 * s))
            lines = [(line, big, TEXT) for line in wrap(parts[0], big, w * 0.86)]
            if len(parts) > 1:
                lines += [(line, small, DIM) for line in wrap(parts[1], small, w * 0.86)]
        else:  # (each line on one line where a smaller face, down to 24 points at this scale, holds it)
            face = font(fitting_size(self.video.end_lines, round(34 * s), max(14, round(24 * s)), w * 0.86))
            lines = [(line, face, TEXT if PROJECT not in line else GREEN) for text in self.video.end_lines
                     for line in wrap(text, face, w * 0.86)]
        heights = [round(face.size * 1.5) for _line, face, _c in lines]
        y = (room - sum(heights)) / 2
        for (line, face, colour), lh in zip(lines, heights):
            draw.text((w / 2, y + lh / 2), line, fill=colour, font=face, anchor="mm")
            y += lh
        frame.paste(self.caption(""), (0, h - self.caption_h))
        return frame

    def page_text(self, facts: FrameFacts) -> str:
        if self.extra and facts.number == 1 and self.video.shows_start:
            return {"start": "The page on show at the start",
                    "turn_at_ready": "Turned to as the window became ready"}[self.video.mode]
        return f"Page {facts.number} of {facts.of}"

    def header(self, draw: ImageDraw.ImageDraw, x: int, label: str, facts: FrameFacts, side: SideState) -> None:
        k, pad, w = self.k, self.pad, self.column
        draw.rectangle((x, 0, x + w - 1, self.header_h - 1), fill=HEADER_BG)
        top = pad + round(12 * k)
        page = self.page_text(facts)
        if label:
            draw.text((x + pad, top), label, fill=TEXT, font=self.label_font, anchor="lm")
            draw.text((x + w - pad, top), page, fill=DIM, font=self.page_font, anchor="rm")
        else:
            draw.text((x + pad, top), page, fill=DIM, font=self.page_font, anchor="lm")
        row = top + round(12 * k) + round(6 * k) + round(22 * k)
        colour = {"ready": DIM, "running": TEXT, "stopped": GREEN, "unfinished": AMBER}[side.watch]
        watch = f"{side.watch_ms / 1000:.2f} s"
        draw.text((x + pad, row), watch, fill=colour, font=self.watch_font, anchor="lm")
        tag = {"stopped": "last bubble lettered", "unfinished": "not finished"}.get(side.watch, "")
        if tag:
            tx = x + pad + text_width(watch, self.watch_font) + round(12 * k)
            draw.text((tx, row), tag, fill=colour, font=self.tag_font, anchor="lm")
        bubbles = f"Bubbles lettered: {side.lettered}"
        draw.text((x + w - pad, row), bubbles, fill=TEXT if side.watch != "ready" else DIM, font=self.bubble_font,
                  anchor="rm")
        if self.extra:  # the first bubble on the stopwatch's clock, and the start's own clock
            third = row + round(22 * k) + round(14 * k)
            first = "First bubble: -" if side.first_ms is None else f"First bubble: {side.first_ms / 1000:.2f} s"
            draw.text((x + pad, third), first, fill=GREEN if side.first_ms is not None else DIM, font=self.extra_font,
                      anchor="lm")
            if not side.present:
                start, colour = "Not started yet", DIM
            elif side.ready:
                start, colour = f"Ready after {side.start_ms / 1000:.2f} s", TEXT
            else:
                start, colour = f"Starting: {(side.start_ms or 0.0) / 1000:.2f} s", DIM
            draw.text((x + w - pad, third), start, fill=colour, font=self.extra_font, anchor="rm")

    def badge(self, draw: ImageDraw.ImageDraw, x: int, speed: float) -> None:
        """The speed on the picture while its stretch is shown faster: "x4" in a box at the picture's top left."""
        k, text = self.k, speed_text(speed)
        pad = round(10 * k)
        tw = text_width(text, self.badge_font)
        left, top = x + round(14 * k), self.header_h + round(14 * k)
        box = (left, top, left + tw + 2 * pad, top + self.badge_font.size + 2 * pad)
        draw.rounded_rectangle(box, radius=round(8 * k), fill=(20, 20, 22), outline=AMBER, width=max(2, round(3 * k)))
        draw.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, fill=AMBER, font=self.badge_font, anchor="mm")

    def draw(self, facts: FrameFacts) -> Image.Image:
        if facts.kind != "page":
            return self.card(facts.kind)
        w, h = self.size
        frame = Image.new("RGB", (w, h), BG)
        draw = ImageDraw.Draw(frame)
        for s, side in enumerate(facts.sides):
            x = s * (self.column + self.gap)
            self.header(draw, x, self.video.labels[s], facts, side)
            if side.present:  # (a window not there yet: the ground alone)
                frame.paste(self.video.scaled(s, side.name), (x, self.header_h))
            if facts.speed > 1.0:
                self.badge(draw, x, facts.speed)
        frame.paste(self.caption(facts.note), (0, h - self.caption_h))
        return frame


# ---------------------------------------------------------------------------------------------------- MP4
class VideoError(RuntimeError):
    """An MP4 that could not be made or did not read back as H.264."""


def boxes(data: bytes | bytearray, start: int, end: int) -> Iterator[tuple[str, int, int, int]]:
    """The MP4 boxes in *data* from *start* to *end*: (kind, start, payload start, end)."""
    i = start
    while i + 8 <= end:
        size, kind = struct.unpack(">I4s", bytes(data[i:i + 8]))
        head = 8
        if size == 1:
            size = struct.unpack(">Q", bytes(data[i + 8:i + 16]))[0]
            head = 16
        elif size == 0:
            size = end - i
        if size < head or i + size > end:
            raise VideoError("a broken MP4 box")
        yield kind.decode("latin-1"), i, i + head, i + size
        i += size


CONTAINERS = {"moov", "trak", "mdia", "minf", "stbl", "edts", "dinf"}


def find_box(data: bytes | bytearray, path: Sequence[str], start: int = 0, end: int | None = None
             ) -> tuple[int, int, int] | None:
    """The first box at *path* (kinds from the top): (start, payload start, end)."""
    end = len(data) if end is None else end
    for kind, at, payload, stop in boxes(data, start, end):
        if kind != path[0]:
            continue
        if len(path) == 1:
            return at, payload, stop
        found = find_box(data, path[1:], payload, stop)
        if found:
            return found
    return None


def video_trak(data: bytes) -> tuple[int, int] | None:
    """The payload of the first video track (its handler ``vide``)."""
    moov = find_box(data, ["moov"])
    if moov is None:
        return None
    for kind, _at, payload, stop in boxes(data, moov[1], moov[2]):
        if kind == "trak":
            hdlr = find_box(data, ["mdia", "hdlr"], payload, stop)
            if hdlr is not None and bytes(data[hdlr[1] + 8:hdlr[1] + 12]) == b"vide":
                return payload, stop
    return None


def mp4_facts(path: Path) -> dict[str, Any]:
    """What an MP4 file holds, read from its boxes: the video track's sample entry (``avc1`` for H.264), its profile
    and level, its size, its frames (samples) and seconds, and whether ``moov`` comes before ``mdat``."""
    data = Path(path).read_bytes()
    top = [kind for kind, *_rest in boxes(data, 0, len(data))]
    out: dict[str, Any] = {"bytes": len(data), "boxes": top,
                           "moov_first": "moov" in top and "mdat" in top and top.index("moov") < top.index("mdat")}
    trak = video_trak(data)
    if trak is None:
        out["entry"] = None
        return out
    stsd = find_box(data, ["mdia", "minf", "stbl", "stsd"], *trak)
    if stsd is not None:
        entry_at = stsd[1] + 8
        size, kind = struct.unpack(">I4s", data[entry_at:entry_at + 8])
        out["entry"] = kind.decode("latin-1")
        out["width"], out["height"] = struct.unpack(">HH", data[entry_at + 32:entry_at + 36])
        avcc = find_box(data, ["avcC"], entry_at + 8 + 78, entry_at + size)
        if avcc is not None:
            profile, _compat, level = data[avcc[1] + 1:avcc[1] + 4]
            out["profile"] = {66: "Baseline", 77: "Main", 88: "Extended", 100: "High"}.get(profile, str(profile))
            out["level"] = level / 10
    stsz = find_box(data, ["mdia", "minf", "stbl", "stsz"], *trak)
    if stsz is not None:
        out["frames"] = struct.unpack(">I", data[stsz[1] + 8:stsz[1] + 12])[0]
    mdhd = find_box(data, ["mdia", "mdhd"], *trak)
    if mdhd is not None:
        version = data[mdhd[1]]
        if version == 1:
            scale, duration = struct.unpack(">IQ", data[mdhd[1] + 20:mdhd[1] + 32])
        else:
            scale, duration = struct.unpack(">II", data[mdhd[1] + 12:mdhd[1] + 20])
        out["seconds"] = round(duration / scale, 3) if scale else None
    return out


def _shift_chunks(moov: bytearray, start: int, end: int, shift: int) -> int:
    """Every chunk offset (``stco``, ``co64``) in the boxes of *moov* from *start* to *end* moved by *shift*."""
    n = 0
    for kind, _at, payload, stop in boxes(moov, start, end):
        if kind in CONTAINERS:
            n += _shift_chunks(moov, payload, stop, shift)
        elif kind in ("stco", "co64"):
            count = struct.unpack(">I", moov[payload + 4:payload + 8])[0]
            width, code = (4, ">I") if kind == "stco" else (8, ">Q")
            for k in range(count):
                at = payload + 8 + k * width
                value = struct.unpack(code, moov[at:at + width])[0] + shift
                if kind == "stco" and value >= 1 << 32:
                    raise VideoError("a chunk offset beyond 4 GB")
                moov[at:at + width] = struct.pack(code, value)
                n += 1
    return n


def faststart(path: Path) -> bool:
    """``moov`` put before ``mdat`` (the chunk offsets moved with it), so that a player can start before the whole
    file is there; False when it was there already."""
    path = Path(path)
    data = path.read_bytes()
    top = list(boxes(data, 0, len(data)))
    kinds = [kind for kind, *_rest in top]
    if "moov" not in kinds or "mdat" not in kinds or kinds.index("moov") < kinds.index("mdat"):
        return False
    _k, moov_at, _p, moov_end = top[kinds.index("moov")]
    _k, mdat_at, _p, _e = top[kinds.index("mdat")]
    moov = bytearray(data[moov_at:moov_end])
    _shift_chunks(moov, 8, len(moov), len(moov))
    moved = data[:mdat_at] + bytes(moov) + data[mdat_at:moov_at] + data[moov_end:]
    temporary = path.with_name(path.name + ".fast")
    temporary.write_bytes(moved)
    os.replace(temporary, path)
    return True


MF_GUIDS = {  # (Media Foundation's own names for what an H.264 stream and its input are told)
    "MF_MT_MAJOR_TYPE": "48eba18e-f8c9-4687-bf11-0a74c9f96a8f", "MF_MT_SUBTYPE": "f7e34c9a-42e8-4714-b74b-cb29d72c35e5",
    "MF_MT_AVG_BITRATE": "20332624-fb0d-4d9e-bd0d-cbf6786c102e",
    "MF_MT_INTERLACE_MODE": "e2724bb8-e676-4806-b4b2-a8d6efb44ccd",
    "MF_MT_FRAME_SIZE": "1652c33d-d6b2-4012-b834-72030849a37d",
    "MF_MT_FRAME_RATE": "c459a2e8-3d2c-4e44-b132-fee5156c7bb0",
    "MF_MT_PIXEL_ASPECT_RATIO": "c6376a1e-8d0a-4027-be45-6d9a0ad39bb6",
    "MF_MT_DEFAULT_STRIDE": "644b4e48-1e02-4516-b0eb-c01ca9d49ac6",
    "MF_READWRITE_ENABLE_HARDWARE_TRANSFORMS": "a634a91c-822b-41b9-a494-4de4643612b0",
    "MF_MT_MPEG2_PROFILE": "ad76a80b-2d5c-4e0b-b375-64e520137036",
    "CODECAPI_AVEncCommonRateControlMode": "1c0608e9-370c-4710-8a58-cb6181c42423",
    "CODECAPI_AVEncCommonMeanBitRate": "f7222374-2144-4815-b550-a37f8e12ee52",
    "MFMediaType_Video": "73646976-0000-0010-8000-00aa00389b71",
    "MFVideoFormat_H264": "34363248-0000-0010-8000-00aa00389b71",
    "MFVideoFormat_RGB32": "00000016-0000-0010-8000-00aa00389b71"}
H264_PROFILES = {"baseline": 66, "main": 77, "high": 100}  # eAVEncH264VProfile
RATE_CONTROL_VBR = 2  # eAVEncCommonRateControlMode_UnconstrainedVBR: the bits go where the pictures change, the mean
# kept (CBR, 0, the encoder's own default, spends them evenly: a still picture as much as a cut)


def write_frames_mf(frames: Iterable[Image.Image], path: Path, size: tuple[int, int], fps: float, bitrate: int,
                    profile: str = "baseline", vbr: bool = False) -> int:
    """The frames into the H.264 MP4 *path* through Windows Media Foundation's sink writer, as OpenCV's writer does it
    (RGB32 rows in, the system's software encoder) but at *bitrate* bits a second: OpenCV gives the encoder no say in
    it, and its files of moving pages come out several times larger. *profile*: the H.264 profile (`H264_PROFILES`);
    *vbr*: a variable rate of that mean, else a constant one. Returns the frames written; `VideoError` where Media
    Foundation refuses."""
    if profile not in H264_PROFILES:
        raise VideoError(f"no H.264 profile {profile!r}")
    import ctypes
    import uuid
    from ctypes import POINTER, byref, c_uint32, c_uint64, c_void_p, wintypes

    import cv2

    class GUID(ctypes.Structure):
        _fields_ = [("a", ctypes.c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort), ("d", ctypes.c_ubyte * 8)]

    g = {name: GUID.from_buffer_copy(uuid.UUID(value).bytes_le) for name, value in MF_GUIDS.items()}

    def call(obj: c_void_p, index: int, *args: Any, types: Sequence[Any] = ()) -> None:
        table = ctypes.cast(obj, POINTER(POINTER(c_void_p)))[0]
        ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *types)(table[index])(obj, *args)

    def release(obj: c_void_p) -> None:
        if obj:
            table = ctypes.cast(obj, POINTER(POINTER(c_void_p)))[0]
            ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(table[2])(obj)

    ref = POINTER(GUID)

    def set_guid(obj: c_void_p, key: str, value: str) -> None:
        call(obj, 24, byref(g[key]), byref(g[value]), types=(ref, ref))  # IMFAttributes::SetGUID

    def set_u32(obj: c_void_p, key: str, value: int) -> None:
        call(obj, 21, byref(g[key]), c_uint32(value), types=(ref, c_uint32))  # ::SetUINT32

    def set_u64(obj: c_void_p, key: str, hi: int, lo: int) -> None:
        call(obj, 22, byref(g[key]), c_uint64((hi << 32) | lo), types=(ref, c_uint64))  # ::SetUINT64

    w, h = size
    num, den = (int(round(fps * 1000)), 1000) if abs(fps - round(fps)) > 1e-6 else (int(round(fps)), 1)
    mfplat, mfrw, ole32 = ctypes.WinDLL("mfplat"), ctypes.WinDLL("mfreadwrite"), ctypes.WinDLL("ole32")
    ole32.CoInitializeEx(None, 0)  # (S_FALSE or another mode already: Media Foundation runs either way)
    objs: list[c_void_p] = []

    def made(fn: Any, *args: Any) -> c_void_p:
        obj = c_void_p()
        fn(*args, byref(obj))
        objs.append(obj)
        return obj

    for fn in (mfplat.MFStartup, mfplat.MFCreateAttributes, mfplat.MFCreateMediaType, mfplat.MFCreateSample,
               mfplat.MFCreateMemoryBuffer, mfrw.MFCreateSinkWriterFromURL):
        fn.restype = ctypes.HRESULT
    written = 0
    try:
        mfplat.MFStartup(wintypes.ULONG(0x00020070), wintypes.DWORD(0))
        try:
            attrs = c_void_p()
            mfplat.MFCreateAttributes(byref(attrs), c_uint32(1))  # (its pointer first, unlike the others)
            objs.append(attrs)
            set_u32(attrs, "MF_READWRITE_ENABLE_HARDWARE_TRANSFORMS", 0)  # (the software encoder, as OpenCV asks)
            writer = made(mfrw.MFCreateSinkWriterFromURL, wintypes.LPCWSTR(str(path)), c_void_p(), attrs)
            out = made(mfplat.MFCreateMediaType)
            set_guid(out, "MF_MT_MAJOR_TYPE", "MFMediaType_Video")
            set_guid(out, "MF_MT_SUBTYPE", "MFVideoFormat_H264")
            set_u32(out, "MF_MT_AVG_BITRATE", int(bitrate))
            if profile != "baseline":  # (the encoder's default)
                set_u32(out, "MF_MT_MPEG2_PROFILE", H264_PROFILES[profile])
            set_u32(out, "MF_MT_INTERLACE_MODE", 2)  # progressive
            set_u64(out, "MF_MT_FRAME_SIZE", w, h)
            set_u64(out, "MF_MT_FRAME_RATE", num, den)
            set_u64(out, "MF_MT_PIXEL_ASPECT_RATIO", 1, 1)
            stream = wintypes.DWORD()
            call(writer, 3, out, byref(stream), types=(c_void_p, POINTER(wintypes.DWORD)))  # IMFSinkWriter::AddStream
            inp = made(mfplat.MFCreateMediaType)
            set_guid(inp, "MF_MT_MAJOR_TYPE", "MFMediaType_Video")
            set_guid(inp, "MF_MT_SUBTYPE", "MFVideoFormat_RGB32")
            set_u32(inp, "MF_MT_INTERLACE_MODE", 2)
            set_u32(inp, "MF_MT_DEFAULT_STRIDE", 4 * w)  # (rows top down)
            set_u64(inp, "MF_MT_FRAME_SIZE", w, h)
            set_u64(inp, "MF_MT_FRAME_RATE", num, den)
            set_u64(inp, "MF_MT_PIXEL_ASPECT_RATIO", 1, 1)
            params = c_void_p()
            if vbr:  # (the encoder told through the attributes SetInputMediaType hands it)
                mfplat.MFCreateAttributes(byref(params), c_uint32(2))
                objs.append(params)
                set_u32(params, "CODECAPI_AVEncCommonRateControlMode", RATE_CONTROL_VBR)
                set_u32(params, "CODECAPI_AVEncCommonMeanBitRate", int(bitrate))
            call(writer, 4, stream, inp, params, types=(wintypes.DWORD, c_void_p, c_void_p))  # ::SetInputMediaType
            call(writer, 5)  # ::BeginWriting
            length = 4 * w * h
            step = 10_000_000 * den / num  # (100 ns units)
            for frame in frames:
                if frame.size != size:
                    raise VideoError("a frame of another size")
                bgra = np.ascontiguousarray(cv2.cvtColor(np.asarray(frame), cv2.COLOR_RGB2BGRA))
                buffer = c_void_p()
                mfplat.MFCreateMemoryBuffer(wintypes.DWORD(length), byref(buffer))
                sample = c_void_p()
                try:
                    data = POINTER(ctypes.c_ubyte)()
                    call(buffer, 3, byref(data), None, None, types=(c_void_p, c_void_p, c_void_p))  # ::Lock
                    ctypes.memmove(data, bgra.ctypes.data, length)
                    call(buffer, 4)  # ::Unlock
                    call(buffer, 6, wintypes.DWORD(length), types=(wintypes.DWORD,))  # ::SetCurrentLength
                    mfplat.MFCreateSample(byref(sample))
                    call(sample, 42, buffer, types=(c_void_p,))  # IMFSample::AddBuffer
                    start = int(round(written * step))
                    call(sample, 36, ctypes.c_int64(start), types=(ctypes.c_int64,))  # ::SetSampleTime
                    call(sample, 38, ctypes.c_int64(int(round((written + 1) * step)) - start),
                         types=(ctypes.c_int64,))  # ::SetSampleDuration
                    call(writer, 6, stream, sample, types=(wintypes.DWORD, c_void_p))  # IMFSinkWriter::WriteSample
                finally:
                    release(sample)
                    release(buffer)
                written += 1
            call(writer, 11)  # ::Finalize
        finally:
            for obj in reversed(objs):
                release(obj)
            objs.clear()
            mfplat.MFShutdown()
    except OSError as e:
        raise VideoError(f"Media Foundation refused the H.264 file ({e})") from e
    return written


def write_mp4(frames: Iterator[Image.Image], path: Path, size: tuple[int, int], fps: float, count: int,
              bitrate: int | None = None, profile: str = "baseline", vbr: bool = False) -> dict[str, Any]:
    """The frames as an H.264 MP4 through OpenCV's Windows Media Foundation writer (software: no hardware encoder is
    asked for; with *bitrate*, bits a second, through Media Foundation's own sink writer at that rate, in *profile*,
    variable with *vbr*: `write_frames_mf`), then checked: the sample entry ``avc1``, *count* frames, read back by
    another decoder (OpenCV's FFmpeg) frame by frame; ``moov`` moved first. Raises `VideoError` when any of it fails
    (nothing is left)."""
    try:
        import cv2
    except ImportError as e:
        raise VideoError("OpenCV is not installed") from e
    path = Path(path)
    temporary = path.with_name(path.stem + ".part.mp4")
    if bitrate:
        try:
            written = write_frames_mf(frames, temporary, size, fps, bitrate, profile, vbr)
        except BaseException:
            with contextlib.suppress(OSError):
                temporary.unlink()
            raise
        writer, hardware = None, 0.0
    else:
        params = [cv2.VIDEOWRITER_PROP_HW_ACCELERATION, cv2.VIDEO_ACCELERATION_NONE]
        writer = cv2.VideoWriter(str(temporary), cv2.CAP_MSMF, cv2.VideoWriter_fourcc(*"H264"), float(fps), size,
                                 params)
    try:
        if writer is not None:
            if not writer.isOpened():
                raise VideoError("Media Foundation's H.264 writer did not open")
            hardware = writer.get(cv2.VIDEOWRITER_PROP_HW_ACCELERATION)
            written = 0
            for frame in frames:
                if frame.size != size:
                    raise VideoError("a frame of another size")
                writer.write(cv2.cvtColor(np.asarray(frame), cv2.COLOR_RGB2BGR))
                written += 1
            writer.release()
        facts = mp4_facts(temporary)
        if facts.get("entry") not in ("avc1", "avc3"):
            raise VideoError(f"the file holds {facts.get('entry')!r}, not H.264")
        if facts.get("frames") != written or written != count:
            raise VideoError(f"{facts.get('frames')} frames in the file, {written} written, {count} meant")
        facts["moved_moov_first"] = faststart(temporary)
        facts.update(mp4_facts(temporary))
        capture = cv2.VideoCapture(str(temporary), cv2.CAP_FFMPEG)
        read = 0
        try:
            while True:
                ok, picture = capture.read()
                if not ok:
                    break
                if read == 0 and picture.shape[:2] != (size[1], size[0]):
                    raise VideoError("it reads back at another size")
                read += 1
        finally:
            capture.release()
        if read != written:
            raise VideoError(f"{read} frames read back of {written}")
        facts.update(format="mp4", codec="H.264", read_back_frames=read, hardware_acceleration=hardware,
                     writer="OpenCV Media Foundation (MSMF)" if writer is not None else
                     f"Media Foundation's sink writer at {int(bitrate or 0) / 1e6:.2f} Mbit/s"
                     + (" (variable)" if vbr else ""))
        os.replace(temporary, path)
        return facts
    except BaseException:
        if writer is not None:
            with contextlib.suppress(Exception):
                writer.release()
        with contextlib.suppress(OSError):
            temporary.unlink()
        raise


# ---------------------------------------------------------------------------------------------------- GIF
GIF_STEPS = ((1.0, 10.0), (0.8, 10.0), (0.65, 10.0), (0.5, 10.0), (0.4, 8.0))  # (width, frames a second)


def gif_durations(count: int, fps: float) -> list[int]:
    """Each frame's time in a GIF (ms, in tens: a GIF keeps hundredths of a second) so that they add up as the
    frames' times do."""
    marks = [10 * round(i * 1000.0 / fps / 10) for i in range(count + 1)]
    return [max(10, b - a) for a, b in zip(marks, marks[1:])]


def write_gif(make: Callable[[float, float], Video], path: Path, limit: int, width: int,
              steps: Sequence[tuple[float, float]] = GIF_STEPS) -> dict[str, Any]:
    """An animated GIF of at most *limit* bytes: the video made by *make(width, fps)* at the first of *steps* whose
    GIF fits (one adaptive palette from a sample of the frames, no dither, a frame the same as the one before shown
    longer instead, optimised)."""
    path = Path(path)
    tried: list[dict[str, Any]] = []
    for scale, fps in steps:
        video = make(max(160, int(width * scale)), fps)
        sample_at = sorted({int(i) for i in np.linspace(0, len(video) - 1, min(len(video), 24))})
        sample = [video.image(video.facts(i)) for i in sample_at]
        w, h = sample[0].size
        montage = Image.new("RGB", (w // 2 * min(4, len(sample)), h // 2 * ((len(sample) + 3) // 4)))
        for k, frame in enumerate(sample):
            montage.paste(frame.resize((w // 2, h // 2), Image.BOX), ((k % 4) * (w // 2), (k // 4) * (h // 2)))
        palette = montage.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        frames: list[Image.Image] = []
        durations: list[int] = []
        last = b""
        for frame, ms in zip(video.frames(), gif_durations(len(video), fps)):
            paletted = frame.quantize(palette=palette, dither=Image.Dither.NONE)
            raw = paletted.tobytes()
            if frames and raw == last:
                durations[-1] += ms
                continue
            frames.append(paletted)
            durations.append(ms)
            last = raw
        temporary = path.with_name(path.stem + ".part.gif")
        frames[0].save(temporary, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True,
                       disposal=1)
        size = temporary.stat().st_size
        tried.append({"width": w, "fps": fps, "bytes": size})
        if size <= limit:
            os.replace(temporary, path)
            return {"format": "gif", "bytes": size, "width": w, "height": h, "fps": fps, "frames": len(video),
                    "distinct_frames": len(frames), "seconds": round(sum(durations) / 1000, 2), "limit_bytes": limit,
                    "tried": tried}
        temporary.unlink()
    raise VideoError(f"no GIF of {limit} bytes or less: {tried}")


# ---------------------------------------------------------------------------------------------------- render
def render(recs: Sequence[Recording], out: Path, opts: Options, title: str = "", end_lines: Sequence[str] = (),
           labels: Sequence[str] | None = None, fps: float = 30.0, width: int = 1280, fmt: str = "auto",
           gif_limit: int = 15 * 1024 * 1024, opening: OpeningAssets | None = None,
           opening_speed: Recording | None = None) -> dict[str, Any]:
    """The video of *recs* into *out* (see the module's docstring); what was made. With *opening* (`OpeningAssets`)
    the opening comes first, at the video's size (and its speed from *opening_speed*): an MP4 only."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    def make(w: float, f: float) -> Video:
        return Video(recs, opts, title, end_lines, labels, f, int(w))

    video = make(width, fps)
    report: dict[str, Any] = {"video": video.summary()}
    seconds = video.ms / 1000
    if not 20 <= seconds <= 40:
        report["length_note"] = f"{seconds:.1f} s: aimed at 20 to 40 s (--pages, --max-pause, the cards' times)"
    if opening is not None:
        if fmt == "gif":
            raise SystemExit("the opening goes into an MP4 only")
        first = Opening(opening, video.layout.size, fps, opening_speed)
        report["opening"] = first.summary()
        frames, count = with_opening(first, video.frames(), len(video))
        target = out.with_suffix(".mp4")
        report["result"] = write_mp4(frames, target, video.layout.size, fps, count, bitrate=OPENING_BITRATE)
        report["result"]["path"] = str(target)
        report["result"]["megabytes"] = round(target.stat().st_size / 2 ** 20, 2)
        report["result"]["seconds"] = round(count / fps, 2)
        return report
    if fmt in ("auto", "mp4"):
        target = out.with_suffix(".mp4")
        try:
            report["result"] = write_mp4(video.frames(), target, video.layout.size, fps, len(video))
            report["result"]["path"] = str(target)
            return report
        except VideoError as e:
            report["mp4_failed"] = str(e)
            if fmt == "mp4":
                raise SystemExit(f"no MP4: {e}") from e
    target = out.with_suffix(".gif")
    report["result"] = write_gif(make, target, gif_limit, width)
    report["result"]["path"] = str(target)
    return report


# ---------------------------------------------------------------------------------------------------- made-up frames
def made_up_window(size: tuple[int, int], page: int, total: int, lettered: int, soft: bool, status: str,
                   seed: int = 1) -> Image.Image:
    """A drawn stand-in for TASlation's window (no manga page, no real window): a toolbar, a page of panels and
    bubbles (marks for text not translated, lines for text lettered), the page's number, a status line."""
    w, h = size
    s = w / 720  # (drawn for a window 720 wide, and in proportion at any other width)
    image = Image.new("RGB", size, (240, 240, 242))
    draw = ImageDraw.Draw(image)
    bar, foot = max(12, round(44 * s)), max(10, round(30 * s))
    draw.rectangle((0, 0, w, bar), fill=(226, 227, 230))
    for k in range(5):
        draw.rounded_rectangle((10 * s + 78 * s * k, bar * 0.2, 78 * s * (k + 1), bar * 0.8), radius=max(1, 5 * s),
                               fill=(206, 208, 212))
    draw.text((w - 12 * s, bar / 2), "MADE-UP FRAMES", fill=(90, 90, 96), font=font(max(8, round(15 * s)), bold=True),
              anchor="rm")
    draw.rectangle((0, bar, w, h - foot), fill=(43, 43, 43))
    room_w, room_h = w - 40 * s, h - foot - bar - 40 * s
    pw = max(20, int(min(room_w, room_h * 830 / 1170)))
    ph = max(28, int(pw * 1170 / 830))
    x0, y0 = int((w - pw) // 2), int(bar + 20 * s + (room_h - ph) // 2)
    sheet = Image.new("RGB", (pw, ph), (255, 255, 255))
    sd = ImageDraw.Draw(sheet)
    rng = np.random.default_rng(seed * 1009 + page)
    line = max(1, round(3 * s))
    cut = int(ph * rng.uniform(0.38, 0.55))
    m = max(2, round(12 * s))
    panels = ((m, m, pw - m, cut - m // 2), (m, cut + m // 2, pw // 2 - m // 2, ph - m),
              (pw // 2 + m // 2, cut + m // 2, pw - m, ph - m))
    for x1, y1, x2, y2 in panels:
        sd.rectangle((x1, y1, x2, y2), outline=(20, 20, 20), width=line)
        for _ in range(3):  # shapes of a drawing, in grey
            fx, fy = rng.uniform(0.1, 0.6), rng.uniform(0.1, 0.6)
            gw, gh = rng.uniform(0.1, 0.3), rng.uniform(0.08, 0.25)
            bx, by = x1 + fx * (x2 - x1), y1 + fy * (y2 - y1)
            sd.rectangle((bx, by, bx + gw * (x2 - x1), by + gh * (y2 - y1)), fill=(196, 196, 196))
    sd.text((pw - 18 * s, ph - 22 * s), f"p. {page}", fill=(170, 170, 170), font=font(max(8, round(26 * s)), bold=True),
            anchor="rm")
    bw, bh = pw * 0.22, ph * 0.12
    for b in range(total):
        cx = pw * 0.05 + bw / 2 + (b % 3) * (pw * 0.9 - bw) / 2 + rng.uniform(-0.02, 0.02) * pw
        cy = ph * 0.04 + bh / 2 + (b // 3) * (bh * 1.35) + rng.uniform(-0.01, 0.01) * ph
        sd.ellipse((cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2), fill=(255, 255, 255), outline=(10, 10, 10),
                   width=line)
        if b < lettered:  # lines across: text lettered
            for r in range(3):
                y = cy - bh * 0.2 + r * bh * 0.2
                sd.line((cx - bw * 0.28, y, cx + bw * 0.28, y), fill=(60, 60, 60), width=max(1, round(4 * s)))
        else:  # strokes down: text not translated yet
            for c in range(3):
                x = cx - bw * 0.15 + c * bw * 0.15
                sd.line((x, cy - bh * 0.28, x, cy + bh * 0.28), fill=(10, 10, 10), width=max(1, round(5 * s)))
    if soft:
        sheet = sheet.filter(ImageFilter.GaussianBlur(max(1, 3 * s)))
    image.paste(sheet, (x0, y0))
    draw.rectangle((0, h - foot, w, h), fill=(226, 227, 230))
    draw.text((10 * s, h - foot / 2), status, fill=(40, 40, 44), font=font(max(8, round(15 * s))), anchor="lm")
    return image


def made_up(path: Path, label: str, pages: Sequence[tuple[float, int]], pauses: Sequence[float] | float = 2000.0,
            size: tuple[int, int] = (720, 900), fps: float = 15.0, seed: int = 1, start: float = 1.8e12,
            soft_ms: float = 260.0, seen_ms: float = 90.0) -> Path:
    """A recording of made-up frames (`made_up_window`), as a record would leave it: *pages* (ms from the turn to
    the last bubble, bubbles) turned one after another, each *pauses* ms after the page before finished; the window
    sees a turn *seen_ms* after it, soft until *soft_ms*, then letters the bubbles one by one from 45 % of the page's
    time to its end."""
    writer = RecordingWriter(path)
    states: list[tuple[float, dict[str, Any]]] = []
    turns, displays, results = [], [], []
    t = start
    states.append((t, {"page": 0, "total": 4, "lettered": 4, "soft": False, "status": "Translated: 4 lines"}))
    t += 1000.0
    for k, (page_ms, n) in enumerate(pages, 1):
        a = t
        turns.append({"k": k, "t": a, "screen": [k, 0], "sharp_t": a + soft_ms, "released_t": a - 60})
        states.append((a + seen_ms, {"page": k, "total": n, "lettered": 0, "soft": True,
                                     "status": "Looking at the page..."}))
        displays.append({"t": a + seen_ms, "screen": [k, 0], "kind": "live", "lettered": 0})
        states.append((a + soft_ms + seen_ms, {"page": k, "total": n, "lettered": 0, "soft": False,
                                               "status": "Translating..."}))
        displays.append({"t": a + soft_ms + seen_ms, "screen": [k, 0], "kind": "live", "lettered": 0})
        for j in range(n):
            tj = a + page_ms * (0.45 + 0.55 * (j / (n - 1) if n > 1 else 1.0))
            states.append((tj, {"page": k, "total": n, "lettered": j + 1, "soft": False,
                                "status": f"Translating... {j + 1} of {n} line(s) done"}))
            displays.append({"t": tj, "screen": [k, 0], "kind": "filling", "lettered": j + 1})
        done = a + page_ms + 35.0
        states.append((done, {"page": k, "total": n, "lettered": n, "soft": False, "status": f"Translated: {n} lines"}))
        displays.append({"t": done, "screen": [k, 0], "kind": "translated", "lettered": n})
        results.append({"t": done + 1.0, "screen": [k, 0], "bubbles": n})
        pause = pauses[k - 1] if isinstance(pauses, (list, tuple)) else float(pauses)
        t = done + 1.0 + pause
    end = results[-1]["t"] + END_HOLD_S * 1000
    times = [s[0] for s in states]
    step = 1000.0 / fps
    shot = start
    drawn: dict[tuple[Any, ...], Image.Image] = {}
    while shot <= end:
        state = states[max(0, bisect.bisect_right(times, shot) - 1)][1]
        key = (state["page"], state["total"], state["lettered"], state["soft"], state["status"])
        if key not in drawn:
            drawn.clear()
            drawn[key] = made_up_window(size, *key, seed=seed)
        writer.add(shot, drawn[key])
        shot += step
    writer.finish({"label": label, "made_up": True, "version": "made-up", "fps": fps, "picture": list(size),
                   "start_t": start, "end_t": end, "turns": turns, "displays": displays, "results": results})
    return Path(path)


def made_up_start(path: Path, label: str, mode: str, appear_ms: float = 900.0, ready_ms: float = 4800.0,
                  first_ms: float = 6000.0, page_ms: float = 9000.0, bubbles: int = 6, turn_ms: float = 120.0,
                  soft_ms: float = 260.0, size: tuple[int, int] = (720, 900), fps: float = 15.0, seed: int = 1,
                  start: float = 1.8e12) -> Path:
    """A recording from the start of made-up frames (`made_up_window`), as a record with *--from-start* (*mode*
    "start") or *--turn-at-ready* ("turn_at_ready") would leave it: the window made at *start*, pictures of one colour
    until it appears *appear_ms* later, ready *ready_ms* after its appearance; from the start, the page on show
    letters its bubbles one by one from *first_ms* to *page_ms* after the appearance; at ready, the stand-in turns
    *turn_ms* after the ready (soft for *soft_ms*) and the turned-to page letters from *first_ms* to *page_ms* after
    the turn."""
    if mode not in ("start", "turn_at_ready") or not 0 < first_ms <= page_ms:
        raise ValueError("a made-up recording from the start: from the start or at ready, the first bubble first")
    writer = RecordingWriter(path)
    step = 1000.0 / fps
    first_shot = start + 20.0
    # (the appearance is a picture's time: the first one taken from *appear_ms* on)
    appeared = first_shot + math.ceil(max(0.0, start + appear_ms - first_shot) / step - 1e-9) * step
    ready = appeared + ready_ms
    states: list[tuple[float, dict[str, Any] | None]] = [(start, None)]  # (None: the window not drawn yet)
    turns, displays, results = [], [], []
    states.append((appeared, {"page": 0, "total": 0, "lettered": 0, "soft": False, "status": "Starting..."}))
    states.append((ready, {"page": 0, "total": bubbles, "lettered": 0, "soft": False, "status": "Ready."}))
    displays.append({"t": ready, "screen": [0, 0], "kind": "live", "lettered": 0})
    if mode == "start":
        a, screen, page = appeared, [0, 0], 0
    else:
        a, screen, page = ready + turn_ms, [1, 0], 1
        turns.append({"k": 1, "t": a, "screen": screen, "sharp_t": a + soft_ms, "released_t": ready + 5.0})
        states.append((a + 60.0, {"page": 1, "total": bubbles, "lettered": 0, "soft": True, "status": "Reading..."}))
        displays.append({"t": a + 60.0, "screen": screen, "kind": "live", "lettered": 0})
        states.append((a + soft_ms + 60.0, {"page": 1, "total": bubbles, "lettered": 0, "soft": False,
                                            "status": "Translating..."}))
    for j in range(bubbles):
        tj = a + first_ms + (page_ms - first_ms) * (j / (bubbles - 1) if bubbles > 1 else 1.0)
        states.append((tj, {"page": page, "total": bubbles, "lettered": j + 1, "soft": False,
                            "status": f"Translating... {j + 1} of {bubbles} line(s) done"}))
        displays.append({"t": tj, "screen": screen, "kind": "filling", "lettered": j + 1})
    done = a + page_ms + 35.0
    states.append((done, {"page": page, "total": bubbles, "lettered": bubbles, "soft": False,
                          "status": f"Translated: {bubbles} lines"}))
    displays.append({"t": done, "screen": screen, "kind": "translated", "lettered": bubbles})
    results.append({"t": done + 1.0, "screen": screen, "bubbles": bubbles})
    end = done + END_HOLD_S * 1000
    times = [s[0] for s in states]
    blank = Image.new("RGB", size, (0, 0, 0))
    drawn: dict[tuple[Any, ...], Image.Image] = {}
    for k in range(int((end - first_shot) // step) + 1):
        shot = first_shot + k * step
        state = states[max(0, bisect.bisect_right(times, shot + 1e-6) - 1)][1]
        if state is None:
            writer.add(shot, blank)
        else:
            key = (state["page"], state["total"], state["lettered"], state["soft"], state["status"])
            if key not in drawn:
                drawn.clear()
                drawn[key] = made_up_window(size, *key, seed=seed)
            writer.add(shot, drawn[key])
    writer.finish({"label": label, "made_up": True, "version": "made-up", "fps": fps, "picture": list(size),
                   "start_t": first_shot, "end_t": end, "turns": turns, "displays": displays, "results": results,
                   "mode": mode, "launch_t": start, "constructed_t": start + 10.0, "appeared_t": appeared,
                   "ready_t": ready, "start_screen": [0, 0]})
    return Path(path)


def sample(out: Path, fmt: str = "auto") -> dict[str, Any]:
    """Made-up recordings rendered alone and side by side (and as a GIF), into *out*."""
    out = check_scratch_path(out)
    out.mkdir(parents=True, exist_ok=True)
    a = made_up(out / "made_up_a.zip", "Set-up A", [(3400, 6), (2900, 5), (4100, 8), (3000, 4), (3600, 7)],
                pauses=[2000, 2000, 4600, 2000, 2000])
    b = made_up(out / "made_up_b.zip", "Set-up B", [(2300, 6), (2000, 5), (2700, 8), (2100, 4), (2400, 7)],
                pauses=2000, seed=1)
    title = "Made-up frames\\nThe stopwatch starts at the turn and stops at the last bubble"
    end = ["Made-up frames, to check the video's layout", "Measured on: no computer (drawn)",
           "Every frame says where the pages come from", PROJECT]
    report: dict[str, Any] = {}
    recs = [Recording(a), Recording(b)]
    try:
        report["side_by_side"] = render(recs, out / "sample_side_by_side.mp4", Options(), title, end, fmt=fmt)
        report["single"] = render(recs[:1], out / "sample_single.mp4", Options(), title, end, fmt=fmt)
        report["gif"] = render(recs, out / "sample_side_by_side_gif.gif", Options(), title, end, fmt="gif")
    finally:
        for rec in recs:
            rec.close()
    for mode in ("start", "turn_at_ready"):  # recordings from the start: the stretch before the bubbles sped up
        slow = made_up_start(out / f"made_up_{mode}_a.zip", "Set-up A", mode, ready_ms=4900.0,
                             first_ms=8000.0 if mode == "start" else 7000.0, page_ms=11000.0)
        fast = made_up_start(out / f"made_up_{mode}_b.zip", "Set-up B", mode, appear_ms=1000.0, ready_ms=4700.0,
                             first_ms=6000.0 if mode == "start" else 2600.0, page_ms=8000.0 if mode == "start" else
                             6600.0)
        recs = [Recording(slow), Recording(fast)]
        try:
            report[mode] = render(recs, out / f"sample_{mode}.mp4", Options(), title, end, fmt=fmt)
        finally:
            for rec in recs:
                rec.close()
    return report


# ---------------------------------------------------------------------------------------------------- the opening
# What TASlation is, before a video's feature: the viewer alone, from the front; seen from the side on a monitor, with
# TASlation between it and you; the four steps of a page turned; then TASlation taken apart into its layers, each
# coming forward as it is named; then the speed, while two pages of a recording are turned in real time. Every picture
# of a window or a page is real (an assets file, `save_opening_assets`, and a recording of `record`'s) or, with
# `opening --sample`, made up; the monitor, the arrows, the finger, the eye, the numbers and the texts are drawings,
# drawn after the pictures at full sharpness.
OPENING_FORMAT = 1  # an assets file's ``opening_format``
OPENING_SIZE = (1280, 720)  # the size the opening is laid out for: every place below is in these pixels
OPENING_FPS = 30.0
OPENING_BITRATE = 1_800_000  # bits a second: about 8 MB for the opening's half minute at most
README = "README.md"
MANUAL = "docs/MANUAL.md"
LEGAL = "docs/LEGAL.md"
CONCEPT = "A see-through translator for the viewer you already use"  # the owner's name for the idea, in English
OWNER = "the owner's wording"
LABEL = "a label of the drawing"


@dataclass(frozen=True)
class Cite:
    """A sentence of a document that a text follows: *doc* is its path from the checkout's root, and *quote* stands in
    it word for word (a run of white space reading as one space, bold marks ``**`` left out of both). The
    tests check that every quote still stands, so that a text cannot go stale silently when its document changes."""

    doc: str
    quote: str


def cites(doc: str, *quotes: str) -> tuple[Cite, ...]:
    return tuple(Cite(doc, quote) for quote in quotes)


@dataclass(frozen=True)
class Said:
    """A text of the opening, and the sentences of a document it follows (`follows`) or, for the tool's own words,
    whose words they are (`own`)."""

    text: str
    follows: tuple[Cite, ...] = ()
    own: str = ""


# the README's times: the first bubble, and a screen of one page and of two
README_FIRST_ONE = "the first bubble comes about 0.8 seconds after the turn on a screen showing one page or two"
README_FIRST_TWO = README_FIRST_ONE  # (one figure for both screens since the measurement of 2026-12-21)
README_FASTER = "and from there the translation generally moves faster than you read"
README_NO_GPU = "It runs without a GPU too"
README_ROW_ONE = "| One screen showing one page (about 7 lines) | about 2 s |"
README_ROW_TWO = "| One screen showing two pages (about 17 lines) | about 4 s |"
TURN_IN_VIEWER = (cites(MANUAL, "Read in the viewer as it is: turn the pages there, with its own keys, buttons or clicks.")
                  + cites(README, "**Read as you always do**: in your usual viewer, turning pages with its usual keys."))
SAID: dict[str, Said] = {
    # the viewer alone
    "viewer_title": Said("Your viewer", own=LABEL),
    "viewer_note": Said("any app or browser a screenshot can be taken of",
                        follows=cites(README, "It works with every viewer that a screenshot can be taken of.",
                                      "| Viewer | An app or a browser that shows the book |")),
    # TASlation between you and your viewer, and the four steps of a page turned
    "title": Said(CONCEPT, own=OWNER + " (the idea's name, in English)"),
    "sub": Said("TASlation sits between you and your viewer and translates in real time.", own=OWNER),
    "viewer": Said("YOUR VIEWER", own=LABEL),
    "tas": Said("TASLATION", own=LABEL),
    "tas_note": Said("a see-through layer over the viewer",
                     follows=cites(README, "It has no window of its own: a see-through layer over the viewer and two "
                                           "panes beside the page are all there is.")),
    "you": Said("YOU", own=LABEL),
    "key": Said("key or click", own=LABEL),
    "shot": Said("screenshot", own=LABEL),
    "shown": Said("translation", own=LABEL),
    "step1": Said("You turn the page in your viewer, with its own keys or clicks.", follows=TURN_IN_VIEWER),
    "step2": Said("TASlation takes a screenshot of the viewer's window.",
                  follows=cites(README, "TASlation reads the viewer's window as the screen shows it.",
                                "It works with every viewer that a screenshot can be taken of.")),
    "step3": Said("It translates the page on this computer.",
                  follows=cites(README, "reads the manga page your viewer is showing, translates it on this computer")),
    "step4": Said("It shows the translation over the page, on its see-through layer.",
                  follows=cites(README, "**Laid over the viewer**: the translations appear as a see-through layer over "
                                        "the page the viewer shows.")),
    # inside TASlation
    "inside": Said("Inside TASlation: read, erase, translate, letter", own="the four layers' names"),
    "inside_sub": Said("All four steps run on this computer.",
                       follows=cites(README, "**Fully local**: the reading and the translating happen on this "
                                             "computer, and no page and no translation is sent outside.")),
    "screenshot": Said("SCREENSHOT", own=LABEL),
    "from_viewer": Said("← YOUR VIEWER", own=LABEL),
    "before": Said("BEFORE", own=LABEL),
    "after": Said("AFTER", own=LABEL),
    "credit": Said(CREDIT, own="the credit the dataset's licence asks for"),
    # the speed, while a page is really turned
    "speed": Said("Fast on a modest computer",
                  follows=cites(README, "**Runs on a modest computer**: an NVIDIA GPU with 6 GB of memory is enough.")),
    "speed_sub": Said("Real time. Measured on a {computer}.", own="what the recording is; the GPU as its computer "
                                                                  "reported it"),
    "speed_sub_cpu": Said("Real time. Measured without a GPU.", own="what the recording is"),
    "speed_sub_made_up": Said("Made-up frames: measured on no computer.", own="what the sample is"),
    "speed_key": Said("page turn", own=LABEL),
    "speed_key_note": Said("You turn the page in the viewer", follows=TURN_IN_VIEWER),
    "speed_first": Said("The first bubble is translated",
                        follows=cites(README, "On the recommended computer the first bubble comes about 0.8 seconds "
                                              "after the turn on a screen showing one page or two")),
    "speed_page": Said("The whole page is translated ({bubbles} bubbles)", follows=cites(README, README_ROW_ONE)),
    "speed_page_two": Said("Both pages are translated ({bubbles} bubbles)", follows=cites(README, README_ROW_TWO)),
    "speed_first_readme": Said("about 0.8 s in the README", follows=cites(README, README_FIRST_ONE)),
    "speed_first_readme_two": Said("about 0.8 s in the README", follows=cites(README, README_FIRST_TWO)),
    "speed_page_readme": Said("about 2 s in the README", follows=cites(README, README_ROW_ONE)),
    "speed_page_readme_two": Said("about 4 s in the README", follows=cites(README, README_ROW_TWO)),
    "speed_note": Said("{turns} at its real speed: nothing sped up, nothing cut.", own="what the video shows"),
    "speed_clock": Said("since the page turn", own=LABEL),
    "speed_cpu": Said("No GPU? It runs on the CPU alone too.", follows=cites(README, "It runs without a GPU too")),
    # the end card (`opening --end-card`): facts only; {languages} is the code's own count (`code_languages`)
    "end_name": Said("TASlation", own="the program's name"),
    "end_concept": Said(CONCEPT, own=OWNER + " (the idea's name, in English)"),
    "end_idea": Said("A tool for reading your own manga on your own computer, translating as you read",
                     follows=cites(README, "**A tool for reading your own manga on your own computer, translating as "
                                           "you read**")),
    "end_free": Said("Free. Everything runs on your own computer.",
                     follows=cites(README, "It is free, with no advertising, no donations and no paid version.",
                                   "**Fully local**: the reading and the translating happen on this computer")),
    "end_languages": Said("{languages} languages to translate into",
                          follows=cites(README, "**Many languages**: {languages} languages to translate into")),
    "end_free_plain": Said("Free: no advertising, no donations, no paid version.",
                           follows=cites(README, "**Free**: the author makes no profit from this program.",
                                         "It is free, with no advertising, no donations and no paid version.")),
    "end_address": Said(PROJECT, own="the project's address"),
    "end_version": Said("Version {version}", own="the version from the code (taslation.__version__)"),
    # the background beat's: each page turned back to as measured (none shown in the beat itself)
    "back_figure": Said("Turn back {k}: translation shown {s} s after the turn",
                        own="measured in the recording: from the turn back to the first picture of the page lettered"),
    # the light beat's (`features-record --beat light` and `--beat light-cpu`): the line under its headline, its card
    # (each value the takes', put in by the code: `light_card_of`), its scenes' cards, the processor's turn, then the
    # GPU take's parts and its stopwatch's rows
    "light_sub": Said("Real time. Nothing sped up.",
                      own=OWNER + " (what the recordings are: the takes' figures and turns as they came)"),
    "light_col_gpu": Said("With a graphics card", own=LABEL + " (the take the program placed on the GPU)"),
    "light_col_cpu": Said("Processor alone", own=LABEL + " (the take the program placed on the processor)"),
    "light_row_first": Said("First bubble", own="measured in the take: from the turn to the first bubble lettered"),
    "light_row_two": Said("Two pages", own="measured in the take: from the turn to the screen of two pages done"),
    "light_row_page": Said("Whole page", own="measured in the take: from the turn to the page done"),
    "light_memory": Said("of a {card} GB graphics card at its peak",
                         own="measured in the take: the most dedicated card memory TASlation's own processes (the "
                             "program and its translator) used at once, and the card's size"),
    "light_note_cpu": Said("Processor alone: the same page, no graphics card used.",
                           own=OWNER + " (what the processor's take is: the program's work placed on the processor, "
                                       "the card hidden from it)"),
    "light_scene_cpu": Said("No graphics card needed", follows=cites(README, "It runs without a GPU too"),
                            own=OWNER + " (the processor's take ran with no part on the GPU, or it fails)"),
    "light_scene_fast": Said("With a graphics card: turn as fast as you like",
                             follows=cites(MANUAL, "turning a page, and the page you are on, come first"),
                             own=OWNER + " (said only where the take's figures bear it out: `light_claims`)"),
    "light_scene_fast_plain": Said("With a graphics card: turning fast",
                                   own=LABEL + " (where the take's figures do not bear out more)"),
    "light_cpu_first": Said("First bubble: {s} s", own="measured in the take: from the turn to the first bubble"),
    "light_cpu_alone": Said("on the processor alone", own=OWNER + " (where the take placed its work)"),
    "light_cpu_read": Said("You read on while the page fills in",
                           follows=cites(README, "its bubbles are replaced by their translations there and then, in "
                                                 "reading order"),
                           own=OWNER),
    "light_cpu_two": Said("Two pages: {s} s", own="measured in the take: from the turn to the screen of two pages done"),
    "light_cpu_page": Said("Whole page: {s} s", own="measured in the take: from the turn to the page done"),
    "light_part_fast": Said("Turning fast: the page in front comes first",
                            follows=cites(MANUAL, "turning a page, and the page you are on, come first"),
                            own=OWNER + " (said only where the take's figures bear it out: `light_claims`)"),
    "light_part_fast_plain": Said("Turning fast", own=LABEL + " (where the take's figures do not bear out more)"),
    "light_part_back": Said("The pages passed were translated in the background",
                            follows=cites(README, "goes on being read and translated in the background")
                            + cites(MANUAL, "Back on a page done behind you, its lettering shows as soon as the "
                                            "viewer shows it."),
                            own=OWNER + " (said only where the take's figures bear it out: `light_claims`)"),
    "light_part_back_plain": Said("Turning back", own=LABEL + " (where the take's figures do not bear out more)"),
    "light_inset": Said("The right pane, enlarged", own=LABEL + " (the column of the pages in play, cut from the "
                                                               "take's own pictures)"),
    "light_stack_wait": Said("The page in front first: the pages passed wait",
                             follows=cites(MANUAL, "The page on show is worked first"),
                             own=OWNER + " (said while the take's right pane shows pages passed paused and none "
                                         "working, the page in front at work or done: `light_stack_said`)"),
    "light_stack_follow": Said("Page in front done: the pages passed follow",
                               follows=cites(MANUAL, "once it is done, the pages behind follow in that order"),
                               own=OWNER + " (said while the take's right pane shows the page in front done and a page "
                                           "passed working)"),
    "light_stack_done": Said("Every page passed done",
                             own=OWNER + " (said while the take's right pane shows each page passed done)"),
    "light_later": Said("{s} s later", own="measured in the take: the background work the video cuts, from the moment "
                                           "it leaves to the one it comes back at"),
    "light_first": Said("first bubble", own=LABEL),
    "light_done": Said("whole page", own=LABEL),
    "light_done_two": Said("two pages", own=LABEL),
    "light_vs": Said("one turn alone: {s} s", own="measured in the take: the single turn's figure (the card's) beside "
                                                  "the page in front's"),
    "light_regions": Said("{n} lines lettered", own=LABEL + " (the regions the program translated on the screen)"),
    # the side by side of both takes' single turns (scene 1 where both takes are given), and the card before it
    "light_scene_sbs": Said("One page turn, with and without a graphics card",
                            own=LABEL + " (both takes' single turns side by side; where they are of other screens, "
                                        "light_scene_sbs_plain)"),
    "light_scene_sbs_plain": Said("A page turn with a graphics card, and one without",
                                  own=LABEL + " (the takes' single turns of other screens)"),
    "light_sbs_same": Said("The same page turn on both sides, each from its turn",
                           own=LABEL + " (the takes' single turns of one screen; both stopwatches from their turns)"),
    "light_sbs_turns": Said("A page turn on each side, each from its turn",
                            own=LABEL + " (where the takes turned to other screens)"),
    "light_sbs_gpu": Said("With a graphics card: translated about as fast as you read",
                          follows=cites(README, README_FASTER),
                          own=OWNER + " (said only where the GPU take's single turn agrees with the README's figures "
                                      "for its screen - the computer that sentence is about -: `light_claims`' "
                                      "reading_pace)"),
    "light_sbs_gpu_plain": Said("With a graphics card: {what} in {s} s",
                                own="measured in the take: from the turn to its screen done (where its figures do not "
                                    "agree with the README's)"),
    "light_sbs_pace": Said("{What} in {s} s, a line every {l} s after the first bubble",
                           own="measured in the take: from the turn to its screen done, and the seconds from its "
                               "first bubble to its screen done over the lines after the first"),
    "light_sbs_lines": Said("A line every {l} s after the first bubble",
                            own="measured in the take: the seconds from its first bubble to its screen done over the "
                                "lines after the first"),
    "light_sbs_cpu": Said("Works on the processor alone, too", follows=cites(README, README_NO_GPU),
                          own=OWNER + " (the processor's take ran with no part on the GPU, or it is refused)"),
    "light_sbs_read": Said("You read on while the page fills in: first bubble after {s} s",
                           follows=cites(README, "its bubbles are replaced by their translations there and then, in "
                                                 "reading order"),
                           own=OWNER + " (the first bubble's seconds measured in the take)"),
    "light_sbs_cpu_done": Said("Processor alone: {what} in {s} s",
                               own="measured in the take: from the turn to its screen done"),
    "light_sbs_note": Said("The same page, no graphics card used",
                           own=OWNER + " (what the processor's take is: the program's work placed on the processor, "
                                       "the card hidden from it; said where both takes turned to the same screen)"),
    # the feature run's
    "your_computer": Said("YOUR COMPUTER", own=LABEL),
}
README_FIRST_S = {False: (0.55, 1.1), True: (0.55, 1.1)}  # the README's about 0.8 s (one page or two)
# to the first bubble, said where every screen agrees ...
README_PAGE_S = {False: (1.3, 3.0), True: (2.5, 5.5)}  # ... and its about 2 s a page, about 4 s two (with a GPU)
LAYERS: tuple[tuple[str, Said], ...] = (  # the layers after the screenshot, in the order they work: (name, line)
    ("OCR", Said("Accurate bubble reading by a majority vote of three OCR models", own=OWNER)),
    ("ERASE", Said("Not just erasing the text: the drawing underneath is filled in", own=OWNER)),
    ("TRANSLATE", Said("Accurate, fast translation by PLaMo 3 Translate", own=OWNER)),
    ("LETTER", Said("Set along each bubble, keeping the sizes and emphasis of the original", own=OWNER)),
)


@dataclass(frozen=True)
class Beat:
    """A part of the opening: its id, how many seconds it takes, and what it shows."""

    id: str
    seconds: float
    shows: str


OPENING_BEATS: tuple[Beat, ...] = (
    Beat("viewer", 1.8, "the viewer alone, large and from the front, its page on show"),
    Beat("together", 2.2, "it turns to be seen from the side on a monitor; TASlation's see-through layer comes in "
                          "between it and you"),
    Beat("steps", 5.0, "the four steps of a page turned, each lit in turn"),
    Beat("inside", 2.0, "the view moves in on TASlation, which comes apart into its layers"),
    Beat("layers", 8.4, "each layer comes forward as it is named and does its work again, a bubble at a time; the "
                        "erase shown before and after"),
    Beat("hold", 0.6, "a short hold before the feature"),
)
OPENING_SECONDS = round(sum(b.seconds for b in OPENING_BEATS), 3)
# the steps (seconds into "steps"): 1 the turn - your finger, its way through the see-through layer to the viewer,
# which turns its page (the layer's lettering of the page before going with it); 2 the screenshot, its way from the
# viewer to the layer; 3 the page translated on this computer (rings on the layer's page); 4 the layer filling in,
# a bubble at a time, and its way to you
STEP_AT = (0.0, 1.5, 2.45, 3.4)  # each step lit
STEP_MOMENTS = {"pressed": 0.5, "key_arrives": 1.15, "turned": 1.4, "screenshot": 1.6, "shot_arrives": 2.3,
                "work_from": 2.5, "work_to": 3.35, "filled_from": 3.45, "filled_to": 4.35, "to_you": 3.9,
                "seen": 4.5}
TAG_AT = {"key": STEP_MOMENTS["pressed"] + 0.1, "shot": STEP_MOMENTS["screenshot"] + 0.3,
          "shown": STEP_MOMENTS["to_you"] + 0.2}  # each arrow's name lit as its arrow goes
LISTED = (1.6, 2.2)  # the steps and the arrows' names come up, dimmed, in this (seconds into "together")
# each layer named: from, for how long (into "layers"); the read, the translation and the lettering a little longer
# than a layer's turn needs, for their work to be seen a bubble at a time (the read fast, as on a GPU: its boxes
# added one by one)
NAMED = ((0.45, 1.6), (2.05, 2.3), (4.35, 2.0), (6.35, 1.7))
FORWARD_S = 0.4  # a layer named comes forward in this long, and goes back in this long
ERASE_SHOWS = ((0.15, 0.4, 0.0), (0.85, 1.0, 1.0), (1.4, 1.5, 0.0), (1.7, 1.8, 1.0))  # (from, to, erased) into ERASE
TO_EYE_AT = 8.05  # the arrow from the lettered layer to the eye (into "layers")
COLUMN_IN = (1.4, 1.95)  # the layers' names and lines come up, dimmed, in this (seconds into "inside")
# A layer that works a bubble at a time (the read, the translation, the lettering) shows its result in its place, as
# the erase does; named, it goes back to its start as it comes forward and does its work again: its parts (a box
# found and read, a word of a translation, a bubble's lettering) one after another in reading order, each in its
# WORK_TAKE, from WORK_FROM after it is named to WORK_HOLD before it goes back.
WORK_RESET = (0.05, 0.25)  # back to its start in this (seconds after it is named)
WORK_FROM = 0.3
WORK_HOLD = 0.15
WORK_TAKE = {1: 0.24, 3: 0.08, 4: 0.25}  # (by layer: a box, a word, a bubble's lettering)
LINE_PAUSE = 1.5  # between two lines of the translation, this many words' room

# colours of the opening
O_BG = (14, 16, 20)
O_INK = (236, 238, 242)
O_DONE = (190, 194, 204)
O_DIM = (150, 156, 168)
O_FAINT = (92, 98, 110)
O_CREDIT = (128, 134, 146)
O_KEY = (245, 166, 35)  # the turn's way: you -> the viewer
O_SHOT = (74, 158, 255)  # the screenshot's way: the viewer -> TASlation -> you
O_GREEN = (72, 190, 120)
O_VIOLET = (170, 130, 255)
LAYER_COLOURS = (O_DIM, O_SHOT, O_GREEN, O_VIOLET, O_KEY)
STEP_COLOURS = (O_KEY, O_SHOT, O_GREEN, O_SHOT)  # the four steps' (the turn, the screenshot, the work, to you)
GROUND_RGB = (0x2B, 0x2B, 0x2B)  # the stand-in's ground round its pages (`demo_video.GROUND`)

# the world the planes stand in (units: pixels at the viewer's screen in the first part; x right, y down, z away)
SCREEN_W, SCREEN_H = 720.0, 450.0  # the viewer's screen
BEZEL = 16.0
NECK = (92.0, 60.0)  # the monitor's stand: its neck and its base (width, height)
BASE = (300.0, 14.0)
GAP = 420.0  # from the viewer's screen to TASlation's see-through layer (the screen's size: its lettering in front of
# the bubbles it is made for); you are about as far again in front of it
GLASS = (196, 214, 238)  # the see-through layer's tint and edge
GLASS_TINT = 0.08
LAYER_GAP = 240.0  # between two layers once TASlation has come apart
INSIDE = (440.0, 430.0, 300.0)  # the layers apart: where their middle is on the frame, and how high the middle one is
EYE_RIGHT = 74.0  # the eye, this far right of the lettered layer once TASlation has come apart
EYE_AHEAD = 1.7  # you, this many GAPs in front of the viewer's screen (seen from the side)
EDGE_GAP = 6.0  # an arrow stops this many pixels short of a page's edge (it never lies over lettering)
KEY_V = 0.97  # the turn's arrow goes this far down the screens (under the pages' bubbles) ...
FINGER_AHEAD = 1.35  # ... from your finger, this many GAPs in front of the viewer's screen
FRONT = (470.0, 408.0, 500.0)  # a layer named: where it comes forward to (its centre, its height)

# the fixed texts' places
TITLE_AT, SUB_AT = (56.0, 30.0), (58.0, 82.0)
TITLE_SIZE, SUB_SIZE = 36, 18
STEPS_X, STEPS_Y, STEPS_W, STEP_SIZE, STEP_LINE, STEP_GAP = 878.0, 236.0, 362.0, 18, 26, 18
COLUMN_X, COLUMN_Y, COLUMN_W, COLUMN_SIZE, COLUMN_LINE = 992.0, 196.0, 270.0, 17, 23
CREDIT_SIZE = 14
NOTE_W = 210.0  # the viewer's note beside the monitor, wrapped at this width


def ease(u: float) -> float:
    """Slow in, slow out (0 to 1)."""
    u = min(1.0, max(0.0, u))
    return u * u * (3.0 - 2.0 * u)


def ease_out(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return 1.0 - (1.0 - u) ** 3


def ramp(t: float, a: float, b: float) -> float:
    return min(1.0, max(0.0, (t - a) / (b - a))) if b > a else float(t >= b)


def lerp(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


def mix(a: Sequence[int], b: Sequence[int], u: float) -> tuple[int, int, int]:
    return tuple(int(round(lerp(x, y, u))) for x, y in zip(a, b))  # type: ignore[return-value]


# A text of a part that has a turn (a step, a layer's line, a tile's label...) is on the screen from the part's first
# frame, dimmed so that it can be read; at its turn a short pulse of its accent colour, then full ink with its accent
# mark (a badge, a frame, a ring), while its picture plays.
DIM_INK = 0.58  # a text before its turn: this much of its full ink over the ground
FLASH_S = 0.25  # its turn's pulse: up to its accent at its brightest in the first FLASH_PEAK of this, then to full ink
FLASH_PEAK = 1.0 / 3.0


def lit(t: float, at: float) -> float:
    """How far a text whose turn is at *at* is lit at *t*: 0 before its turn (dimmed), 1 from its flash's end on."""
    return ease(ramp(t, at, at + FLASH_S))


def pulse(t: float, at: float) -> float:
    """The flash of a text whose turn is at *at*, at *t*: 0 outside its FLASH_S, 1 at its brightest."""
    if not at < t < at + FLASH_S:
        return 0.0
    u = (t - at) / FLASH_S
    return ease(u / FLASH_PEAK) if u < FLASH_PEAK else 1.0 - ease((u - FLASH_PEAK) / (1.0 - FLASH_PEAK))


def dimmed(ink: Sequence[int], ground: Sequence[int] = O_BG) -> tuple[int, int, int]:
    """*ink* before its turn: DIM_INK of it over *ground*."""
    return mix(ground, ink, DIM_INK)


def turn_colour(ink: Sequence[int], accent: Sequence[int], t: float, at: float,
                ground: Sequence[int] = O_BG) -> tuple[int, int, int]:
    """The colour of a text whose turn is at *at*, at *t*: *ink* dimmed over *ground* before it, *accent* at its
    brightest in its flash, *ink* after it."""
    base = mix(dimmed(ink, ground), ink, lit(t, at))
    return mix(base, mix(accent, (255, 255, 255), 0.3), pulse(t, at))


def work_starts(i: int, places: Sequence[float]) -> list[float]:
    """When each part of layer *i*'s work begins (seconds into "layers"; i: 1 the read, 3 the translation, 4 the
    lettering), its parts at *places* (0 for the first, then one more for each next one; a pause between two lines
    has a room of its own): spread from WORK_FROM after the layer is named to its last part done WORK_HOLD before it
    goes back."""
    a, d = NAMED[i - 1]
    first, last = a + WORK_FROM, a + d - FORWARD_S - WORK_HOLD - WORK_TAKE[i]
    top = max(places) if places and max(places) > 0 else 1.0
    return [first + (last - first) * p / top for p in places]


def beat_spans() -> dict[str, tuple[float, float]]:
    """Each part's start and end, in seconds from the opening's start."""
    out: dict[str, tuple[float, float]] = {}
    t = 0.0
    for beat in OPENING_BEATS:
        out[beat.id] = (round(t, 6), round(t + beat.seconds, 6))
        t += beat.seconds
    return out


@lru_cache(maxsize=16)
def ja_font(size: int) -> Any:
    """A face with Japanese letters (the lines layer, drawn where the texts are)."""
    # (macOS's Hiragino Sans by its whole path, which does not hang on how the folder writes a Japanese file name -
    # Pillow compares a bare name with the folder's names as they are written, and macOS may keep them decomposed.
    # With no name of macOS's here the lines fell to `font`'s Arial, which drew nothing for them on GitHub's macOS
    # runner)
    for name in ("YuGothM.ttc", "meiryo.ttc", "msgothic.ttc", "NotoSansCJK-Regular.ttc",
                 "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc", "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return font(size)


@lru_cache(maxsize=8)
def emoji_font(size: int) -> Any:
    try:
        return ImageFont.truetype("seguiemj.ttf", size)
    except OSError:
        return None


def wrap_chars(text: str, face: Any, width: float) -> list[str]:
    """*text* in lines no wider than *width*, broken between any two characters (Japanese)."""
    out, line = [], ""
    for ch in text:
        if line and text_width(line + ch, face) > width:
            out.append(line)
            line = ch
        else:
            line += ch
    return out + ([line] if line else [])


def steps_layout() -> tuple[list[tuple[int, float, list[str]]], float]:
    """The four steps at the right: (step, top, lines) each, and where the last one ends."""
    out, y = [], STEPS_Y
    for k in range(4):
        lines = wrap(SAID[f"step{k + 1}"].text, font(STEP_SIZE), STEPS_W - 40)
        out.append((k, y, lines))
        y += len(lines) * STEP_LINE + STEP_GAP
    return out, y - STEP_GAP


def column_layout() -> tuple[list[tuple[int, float, list[str]]], float]:
    """The four layers' names and lines at the right: (layer, top, lines) each, and where the last one ends."""
    out, y = [], COLUMN_Y
    for i, (_name, said) in enumerate(LAYERS):
        lines = wrap(said.text, font(COLUMN_SIZE), COLUMN_W - 36)
        out.append((i + 1, y, lines))
        y += 27 + len(lines) * COLUMN_LINE + 16
    return out, y - 16


def opening_turns() -> dict[str, list[tuple[str, float]]]:
    """Every text of the opening that has a turn, by the part it is in: its name and its turn (seconds into the part).
    Each is on the screen, dimmed, from the part's first frame: the steps and the arrows' names come up in LISTED, the
    layers' names and lines in COLUMN_IN, before the part."""
    return {"steps": [(f"step{k + 1}", at) for k, at in enumerate(STEP_AT)] + list(TAG_AT.items()),
            "layers": [(f"layer {name}", NAMED[i][0]) for i, (name, _said) in enumerate(LAYERS)]}


def opening_problems() -> list[str]:
    """Every fixed text of the opening that would not fit where it goes (none, as it should be)."""
    problems = []
    width = OPENING_SIZE[0]
    for key, size, bold in (("title", TITLE_SIZE, True), ("sub", SUB_SIZE, False), ("inside", TITLE_SIZE, True),
                            ("inside_sub", SUB_SIZE, False), ("viewer_title", TITLE_SIZE, True),
                            ("viewer_note", SUB_SIZE, False)):
        if TITLE_AT[0] + text_width(SAID[key].text, font(size, bold=bold)) > width - 40:
            problems.append(f"{key} is too wide")
    steps, end = steps_layout()
    if end > STEPS_Y + 4 * 2 * STEP_LINE + 3 * STEP_GAP or end > 660:
        problems.append("the steps run too low")
    for k, _y, lines in steps:
        if len(lines) > 2 or any(STEPS_X + 40 + text_width(line, font(STEP_SIZE)) > width - 20 for line in lines):
            problems.append(f"step {k + 1} does not fit")
    column, end = column_layout()
    if end > OPENING_SIZE[1] - 40:
        problems.append("the layers' lines run into the credit")
    for i, _y, lines in column:
        name = LAYERS[i - 1][0]
        if len(lines) > 3 or any(COLUMN_X + 36 + text_width(line, font(COLUMN_SIZE)) > width - 12 for line in lines):
            problems.append(f"{name}'s line does not fit")
    note = wrap(SAID["viewer_note"].text, font(15), NOTE_W)
    if len(note) > 3:
        problems.append("the viewer's note takes too many lines")
    if text_width(CREDIT, font(CREDIT_SIZE)) > width - 40:
        problems.append("the credit is too wide")
    return problems


# the pictures
class Picture:
    """A picture on a plane, as an array with an edge of 2 px that is transparent but of the picture's own colour (so
    that its sides come out smooth when it is warped, never dark), made smaller in steps as it is shown smaller (from
    a cache: no picture is scaled afresh every frame). A picture with an alpha channel (RGBA: the see-through layer)
    keeps it: clear where it is clear."""

    STEP = 1.15

    def __init__(self, image: Image.Image):
        self.rgb = np.ascontiguousarray(np.asarray(image.convert("RGB")))
        self.alpha = (np.ascontiguousarray(np.asarray(image.getchannel("A"))) if image.mode == "RGBA" else None)
        self.h, self.w = self.rgb.shape[:2]
        self.cache: dict[int, np.ndarray] = {}

    def at(self, w_px: float, h_px: float) -> np.ndarray:
        k = min(1.0, 1.3 * max(w_px / self.w, h_px / self.h, 1e-3))
        n = 0 if k >= 1.0 else int(math.floor(math.log(1.0 / k) / math.log(self.STEP)))
        padded = self.cache.get(n)
        if padded is None:
            import cv2

            kb = self.STEP ** -n
            size = (max(2, round(self.w * kb)), max(2, round(self.h * kb)))
            rgb = self.rgb if n == 0 else cv2.resize(self.rgb, size, interpolation=cv2.INTER_AREA)
            edge = cv2.copyMakeBorder(rgb, 2, 2, 2, 2, cv2.BORDER_REPLICATE)
            alpha = np.zeros(edge.shape[:2], np.uint8)
            if self.alpha is None:
                alpha[2:-2, 2:-2] = 255
            else:
                alpha[2:-2, 2:-2] = self.alpha if n == 0 else cv2.resize(self.alpha, size, interpolation=cv2.INTER_AREA)
            padded = np.ascontiguousarray(np.dstack([edge, alpha]))
            if len(self.cache) > 12:
                self.cache.clear()
            self.cache[n] = padded
        return padded


class Canvas:
    """A frame being drawn: the planes warped on it with a real perspective, their shadows, then the drawings (lines,
    arrows, rings; antialiased, at a sixteenth of a pixel) and last the texts (Pillow). Places are in the 1280x720
    layout's pixels, scaled by *s* and moved by *off* onto the frame."""

    def __init__(self, size: tuple[int, int], s: float, off: tuple[float, float]):
        self.w, self.h = size
        self.s, self.off = s, off
        self.a = np.empty((self.h, self.w, 3), np.uint8)
        self.a[:] = O_BG
        self.texts: list[tuple[Any, ...]] = []

    def px(self, pts: Any) -> np.ndarray:
        p = np.asarray(pts, float).reshape(-1, 2)
        return p * self.s + np.asarray(self.off)

    def _box(self, q: np.ndarray, pad: float) -> tuple[int, int, int, int] | None:
        x0 = max(0, int(math.floor(q[:, 0].min() - pad)))
        y0 = max(0, int(math.floor(q[:, 1].min() - pad)))
        x1 = min(self.w, int(math.ceil(q[:, 0].max() + pad)))
        y1 = min(self.h, int(math.ceil(q[:, 1].max() + pad)))
        return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None

    def warp(self, pic: Picture, quad: Any, alpha: float = 1.0, dim: float = 0.0) -> None:
        """*pic* on the plane whose corners show at *quad* (top left, top right, bottom right, bottom left)."""
        import cv2

        if alpha <= 0.003:
            return
        q = self.px(quad)
        box = self._box(q, 1.0)
        if box is None:
            return
        x0, y0, x1, y1 = box
        wq = max(np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[3]))
        hq = max(np.linalg.norm(q[3] - q[0]), np.linalg.norm(q[2] - q[1]))
        src = pic.at(wq, hq)
        h, w = src.shape[0] - 4, src.shape[1] - 4
        sp = np.float32([[1.5, 1.5], [w + 1.5, 1.5], [w + 1.5, h + 1.5], [1.5, h + 1.5]])
        dp = np.float32(q - 0.5 - np.array([x0, y0]))
        m = cv2.getPerspectiveTransform(sp, dp)
        out = cv2.warpPerspective(src, m, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                                  borderValue=(0, 0, 0, 0))
        a = out[..., 3:4].astype(np.float32) * (min(1.0, alpha) / 255.0)
        colour = out[..., :3].astype(np.float32)
        if dim > 0:
            colour += (np.asarray(O_BG, np.float32) - colour) * min(1.0, dim)
        roi = self.a[y0:y1, x0:x1].astype(np.float32)
        self.a[y0:y1, x0:x1] = np.clip(roi + (colour - roi) * a + 0.5, 0, 255).astype(np.uint8)

    def shadow(self, quad: Any, alpha: float = 0.5, shift: tuple[float, float] = (14.0, 18.0), blur: float = 13.0
               ) -> None:
        """A soft shadow of the plane at *quad*, a little below and to the right of it."""
        import cv2

        if alpha <= 0.003:
            return
        q = self.px(np.asarray(quad, float) + np.asarray(shift))
        r = blur * self.s * 3
        box = self._box(q, r)
        if box is None:
            return
        x0, y0, x1, y1 = box
        k = 4
        mw, mh = (x1 - x0) // k + 2, (y1 - y0) // k + 2
        mask = np.zeros((mh, mw), np.uint8)
        pts = np.round((q - np.array([x0, y0])) / k * 16).astype(np.int32)
        cv2.fillPoly(mask, [pts], 255, cv2.LINE_AA, shift=4)
        soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), max(0.5, blur * self.s / k))
        soft = cv2.resize(soft, (mw * k, mh * k), interpolation=cv2.INTER_LINEAR)[: y1 - y0, : x1 - x0]
        roi = self.a[y0:y1, x0:x1].astype(np.float32)
        roi *= 1.0 - (soft[..., None] / 255.0) * min(1.0, alpha)
        self.a[y0:y1, x0:x1] = np.clip(roi + 0.5, 0, 255).astype(np.uint8)

    # the drawings
    def _vec(self, pts: Any, pad: float, alpha: float, draw: Callable[[np.ndarray, Callable[..., Any]], None]
             ) -> None:
        """*draw*(image, fix) at *alpha*: *fix* turns a layout point into the drawing's fixed-point pixels."""
        if alpha <= 0.003:
            return
        q = self.px(pts)

        def fix_at(x0: int, y0: int) -> Callable[..., Any]:
            def fix(p: Any) -> tuple[int, int]:
                x = p[0] * self.s + self.off[0] - 0.5 - x0
                y = p[1] * self.s + self.off[1] - 0.5 - y0
                return int(round(x * 16)), int(round(y * 16))

            return fix

        if alpha >= 0.997:
            draw(self.a, fix_at(0, 0))
            return
        box = self._box(q, pad * self.s + 3)
        if box is None:
            return
        x0, y0, x1, y1 = box
        roi = self.a[y0:y1, x0:x1]
        work = np.ascontiguousarray(roi.copy())
        draw(work, fix_at(x0, y0))
        import cv2

        self.a[y0:y1, x0:x1] = cv2.addWeighted(work, float(alpha), roi, 1.0 - float(alpha), 0.0)

    def thick(self, width: float) -> int:
        return max(1, int(round(width * self.s)))

    def line(self, a: Any, b: Any, colour: Sequence[int], width: float = 2.0, alpha: float = 1.0) -> None:
        import cv2

        self._vec([a, b], width, alpha, lambda im, fix: cv2.line(im, fix(a), fix(b), tuple(colour), self.thick(width),
                                                                 cv2.LINE_AA, 4))

    def dashed(self, a: Any, b: Any, colour: Sequence[int], dash: float = 9.0, alpha: float = 1.0) -> None:
        import cv2

        a, b = np.asarray(a, float), np.asarray(b, float)
        n = max(2, int(np.linalg.norm(b - a) / dash))

        def draw(im: np.ndarray, fix: Callable[..., Any]) -> None:
            for i in range(0, n, 2):
                cv2.line(im, fix(a + (b - a) * i / n), fix(a + (b - a) * min(n, i + 1) / n), tuple(colour),
                         self.thick(1.2), cv2.LINE_AA, 4)

        self._vec([a, b], 2, alpha, draw)

    def poly(self, pts: Any, colour: Sequence[int], width: float = 0.0, alpha: float = 1.0) -> None:
        """A polygon filled (*width* 0) or its outline."""
        import cv2

        pts = np.asarray(pts, float)

        def draw(im: np.ndarray, fix: Callable[..., Any]) -> None:
            p = np.array([fix(x) for x in pts], np.int32)
            if width > 0:
                cv2.polylines(im, [p], True, tuple(colour), self.thick(width), cv2.LINE_AA, 4)
            else:
                cv2.fillPoly(im, [p], tuple(colour), cv2.LINE_AA, 4)

        self._vec(pts, width + 2, alpha, draw)

    def circle(self, c: Any, r: float, colour: Sequence[int], width: float = 0.0, alpha: float = 1.0) -> None:
        import cv2

        c = np.asarray(c, float)

        def draw(im: np.ndarray, fix: Callable[..., Any]) -> None:
            cv2.circle(im, fix(c), int(round(r * self.s * 16)), tuple(colour),
                       self.thick(width) if width > 0 else -1, cv2.LINE_AA, 4)

        self._vec([c - r, c + r], width + 2, alpha, draw)

    def arrow(self, a: Any, b: Any, colour: Sequence[int], width: float = 5.0, head: float = 17.0,
              alpha: float = 1.0) -> None:
        """A line from *a* to *b* with its head at *b* (none where it is too short to have one)."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        n = float(np.linalg.norm(d))
        if n < 2:
            return
        u = d / n
        head = min(head, n)
        base = b - u * head
        side = np.array([-u[1], u[0]]) * head * 0.55
        self.line(a, base + u * 2, colour, width, alpha)
        self.poly([b, base + side, base - side], colour, alpha=alpha)

    def round_box(self, box: Sequence[float], r: float, fill: Sequence[int] | None,
                  outline: Sequence[int] | None = None, width: float = 1.0, alpha: float = 1.0) -> None:
        x0, y0, x1, y1 = box
        r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for k in range(7):
                ang = math.radians(a0 + 15 * k)
                pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        if fill is not None:
            self.poly(pts, fill, alpha=alpha)
        if outline is not None:
            self.poly(pts, outline, width=width, alpha=alpha)

    def badge(self, c: Any, text: str, colour: Sequence[int], r: float = 13.0, alpha: float = 1.0) -> None:
        self.circle(c, r, colour, alpha=alpha)
        self.text(c, text, 15 * r / 13, bold=True, colour=(12, 14, 18), alpha=alpha, anchor="mm")

    def eye(self, c: Any, size: float, alpha: float = 1.0) -> None:
        """An eye, drawn: an almond of white, its iris and pupil."""
        x, y = float(c[0]), float(c[1])
        w, h = size, size * 0.56
        top = [(x + w / 2 * math.cos(math.pi * k / 16), y - h / 2 * math.sin(math.pi * k / 16) ** 0.8)
               for k in range(17)]
        bottom = [(x - w / 2 * math.cos(math.pi * k / 16), y + h / 2 * math.sin(math.pi * k / 16) ** 0.8)
                  for k in range(1, 16)]
        self.poly(top + bottom, (238, 240, 244), alpha=alpha)
        self.circle((x, y), h * 0.42, (78, 128, 196), alpha=alpha)
        self.circle((x, y), h * 0.2, (16, 18, 22), alpha=alpha)
        self.circle((x - h * 0.13, y - h * 0.13), h * 0.08, (255, 255, 255), alpha=alpha)
        self.poly(top + bottom, (120, 126, 138), width=1.5, alpha=alpha)

    def camera_icon(self, c: Any, size: float, alpha: float = 1.0) -> None:
        """A camera, drawn: a body, its top and its lens."""
        x, y = float(c[0]), float(c[1])
        w, h = size, size * 0.66
        self.round_box((x - w * 0.18, y - h / 2 - size * 0.14, x + w * 0.18, y - h / 2 + 2), 3, (196, 200, 210),
                       alpha=alpha)
        self.round_box((x - w / 2, y - h / 2, x + w / 2, y + h / 2), size * 0.12, (210, 214, 222), alpha=alpha)
        self.circle((x, y + 1), h * 0.34, (36, 40, 48), alpha=alpha)
        self.circle((x, y + 1), h * 0.2, O_SHOT, alpha=alpha)

    def fill(self, quad: Any, colour: Sequence[int], alpha: float) -> None:
        self.poly(quad, colour, alpha=alpha)

    # the texts (drawn last, over everything)
    def text(self, xy: Any, text: str, size: float, bold: bool = False, colour: Sequence[int] = O_INK,
             alpha: float = 1.0, anchor: str = "la", ja: bool = False) -> None:
        if alpha > 0.003 and text:
            self.texts.append(("text", (float(xy[0]), float(xy[1])), text, size, bold, tuple(colour), alpha, anchor))

    def glyph(self, xy: Any, glyph: str, size: float, alpha: float = 1.0) -> bool:
        """A colour glyph of the emoji face (False where this computer has none)."""
        if emoji_font(max(8, round(size * self.s))) is None:
            return False
        if alpha > 0.003:
            self.texts.append(("glyph", (float(xy[0]), float(xy[1])), glyph, size, False, (255, 255, 255), alpha, "mm"))
        return True

    def icon(self, xy: Any, glyph: str, size: float, alpha: float = 1.0) -> bool:
        """A colour glyph of the emoji face centred on *xy* by what it draws (a variation selector after it adds to
        its width, so the face's own middle is not its picture's); False where this computer has none."""
        if emoji_font(max(8, round(size * self.s))) is None:
            return False
        if alpha > 0.003:
            self.texts.append(("icon", (float(xy[0]), float(xy[1])), glyph, size, False, (255, 255, 255), alpha, "la"))
        return True

    def image(self) -> Image.Image:
        frame = Image.fromarray(self.a)
        draw = ImageDraw.Draw(frame)
        for kind, (x, y), text, size, bold, colour, alpha, anchor in self.texts:
            face = (emoji_font(max(8, round(size * self.s))) if kind in ("glyph", "icon")
                    else font(max(8, round(size * self.s)), bold=bold))
            at = (x * self.s + self.off[0], y * self.s + self.off[1])
            extra = {"embedded_color": True} if kind in ("glyph", "icon") else {}
            if kind == "icon":
                text = text.replace("\ufe0f", "")  # (the face draws these glyphs in colour without it)
                b = draw.textbbox((0, 0), text, font=face, anchor="la", **extra)
                at = (at[0] - (b[0] + b[2]) / 2, at[1] - (b[1] + b[3]) / 2)
            if alpha >= 0.997:
                draw.text(at, text, fill=colour, font=face, anchor=anchor, **extra)
                continue
            x0, y0, x1, y1 = draw.textbbox(at, text, font=face, anchor=anchor, **extra)
            box = (max(0, int(x0) - 2), max(0, int(y0) - 2), min(self.w, int(x1) + 3), min(self.h, int(y1) + 3))
            if box[2] <= box[0] or box[3] <= box[1]:
                continue
            under = frame.crop(box)
            over = under.copy()
            ImageDraw.Draw(over).text((at[0] - box[0], at[1] - box[1]), text, fill=colour, font=face, anchor=anchor,
                                      **extra)
            frame.paste(Image.blend(under, over, float(alpha)), box[:2])
        return frame


# the world seen through a camera
@dataclass(frozen=True)
class Camera:
    """A camera looking at *pivot* from *dist* away, turned *yaw* degrees round it to your left (0: from straight in
    front), *focal* its image distance, the pivot shown at *at* (layout pixels): a real perspective."""

    pivot: tuple[float, float, float]
    yaw: float
    dist: float
    focal: float
    at: tuple[float, float]

    def project(self, points: Any) -> np.ndarray:
        p = np.asarray(points, float).reshape(-1, 3)
        a = math.radians(self.yaw)
        d = np.array([math.sin(a), 0.0, math.cos(a)])
        right = np.array([math.cos(a), 0.0, -math.sin(a)])
        rel = p - (np.asarray(self.pivot, float) - self.dist * d)
        z = np.maximum(rel @ d, 1.0)
        return np.stack([self.at[0] + self.focal * (rel @ right) / z, self.at[1] + self.focal * rel[:, 1] / z], axis=1)


def camera_between(a: Camera, b: Camera, u: float) -> Camera:
    pivot = tuple(lerp(x, y, u) for x, y in zip(a.pivot, b.pivot))
    return Camera(pivot, lerp(a.yaw, b.yaw, u),  # type: ignore[arg-type]
                  lerp(a.dist, b.dist, u), lerp(a.focal, b.focal, u), (lerp(a.at[0], b.at[0], u),
                                                                       lerp(a.at[1], b.at[1], u)))


CAM_FRONT = Camera((0.0, 10.0, 0.0), 0.0, 1800.0, 2070.0, (640.0, 404.0))
# (the figure seen from the side takes the left three fifths of the frame, its pages large enough to tell the English
# bubbles from the Japanese ones, the viewer's page clear of TASlation's window)
CAM_SIDE = Camera((0.0, 0.0, -GAP), 58.0, 2300.0, 1900.0, (537.0, 410.0))


def rect3(c: Sequence[float], w: float, h: float) -> np.ndarray:
    """The corners of an upright plane of *w* by *h* centred at *c*, facing you: top left, top right, bottom right,
    bottom left."""
    x, y, z = c
    return np.array([[x - w / 2, y - h / 2, z], [x + w / 2, y - h / 2, z], [x + w / 2, y + h / 2, z],
                     [x - w / 2, y + h / 2, z]], float)


def on_rect(c: Sequence[float], w: float, h: float, u: float, v: float) -> np.ndarray:
    return np.array([c[0] + (u - 0.5) * w, c[1] + (v - 0.5) * h, c[2]], float)


VIEWER_SCREEN = (1080, 675)  # the viewer's screen's picture


def screen_fit(capture: tuple[int, int], size: tuple[int, int] = VIEWER_SCREEN) -> tuple[float, int, int]:
    """How a capture of *capture* pixels is shown on the viewer's screen's picture (`viewer_screen`): its scale and
    the top left corner it is put at (under the title bar)."""
    w, h = size
    bar = round(24 * w / SCREEN_W)
    room_h = h - bar
    scale = min(w / capture[0], room_h / capture[1])
    shown_w, shown_h = max(1, round(capture[0] * scale)), max(1, round(capture[1] * scale))
    return scale, (w - shown_w) // 2, bar + (room_h - shown_h) // 2


def page_on_screen(capture: Image.Image, size: tuple[int, int] = VIEWER_SCREEN) -> tuple[float, float, float, float]:
    """Where the page of a capture of the stand-in (`page_box`) is on the viewer's screen, as parts of its width and
    height (0 to 1)."""
    scale, left, top = screen_fit(capture.size, size)
    x0, y0, x1, y1 = page_box(capture)
    return ((left + x0 * scale) / size[0], (top + y0 * scale) / size[1], (left + x1 * scale) / size[0],
            (top + y1 * scale) / size[1])


def viewer_screen(capture: Image.Image, size: tuple[int, int] = VIEWER_SCREEN) -> Image.Image:
    """The viewer's screen: its window filling it, a title bar over what TASlation captured of it (the capture fitted on
    the stand-in's ground, as the stand-in shows its pages)."""
    w, h = size
    k = w / SCREEN_W
    bar = round(24 * k)
    screen = Image.new("RGB", size, GROUND_RGB)
    scale, left, top = screen_fit(capture.size, size)
    shown = capture.convert("RGB").resize((max(1, round(capture.width * scale)), max(1, round(capture.height * scale))),
                                          Image.LANCZOS)
    screen.paste(shown, (left, top))
    d = ImageDraw.Draw(screen)
    d.rectangle((0, 0, w, bar), fill=(236, 237, 240))
    d.text((round(12 * k), bar / 2), "Sample Viewer - OpenMantra sample", fill=(52, 54, 60), font=font(round(13 * k)),
           anchor="lm")
    for i, glyph in enumerate(("–", "□", "×")):
        d.text((w - round((86 - 28 * i) * k), bar / 2), glyph, fill=(80, 82, 88), font=font(round(13 * k)), anchor="mm")
    return screen


def layer_screen(layer: Image.Image, size: tuple[int, int] = VIEWER_SCREEN) -> Image.Image:
    """TASlation's see-through layer over the viewer's screen (`viewer_screen`): *layer* (RGBA, of the capture's size:
    the lettering and the panes, clear elsewhere) fitted as the capture is, clear round it."""
    screen = Image.new("RGBA", size, (0, 0, 0, 0))
    scale, left, top = screen_fit(layer.size, size)
    shown = layer.convert("RGBA").resize((max(1, round(layer.width * scale)), max(1, round(layer.height * scale))),
                                         Image.LANCZOS)
    screen.paste(shown, (left, top))
    return screen


def monitor_frame(k: float = 1.5) -> Image.Image:
    """The monitor round the viewer's screen (its bezel and its stand), the screen itself left clear."""
    w = round((SCREEN_W + 2 * BEZEL) * k)
    h = round((SCREEN_H + 2 * BEZEL + NECK[1] + BASE[1]) * k)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    face = round((SCREEN_H + 2 * BEZEL) * k)
    d.rounded_rectangle((0, 0, w - 1, face - 1), radius=round(10 * k), fill=(58, 62, 70, 255))
    inner = round(4 * k)
    d.rounded_rectangle((inner, inner, w - 1 - inner, face - 1 - inner), radius=round(7 * k), fill=(44, 47, 54, 255))
    neck = round(NECK[0] * k / 2)
    d.rectangle((w // 2 - neck, face, w // 2 + neck, h - round(BASE[1] * k)), fill=(46, 50, 58, 255))
    base = round(BASE[0] * k / 2)
    d.rounded_rectangle((w // 2 - base, h - round(BASE[1] * k), w // 2 + base, h - 1), radius=round(5 * k),
                        fill=(58, 62, 70, 255))
    return im


def found_picture(page: Image.Image, boxes: Sequence[Sequence[float]]) -> Image.Image:
    """The page with each text region found framed (the OCR layer)."""
    a = np.ascontiguousarray(np.asarray(page.convert("RGB")).copy())
    for box in boxes:
        found_box(a, box, page.height)
    return Image.fromarray(a)


def found_box(a: np.ndarray, box: Sequence[float], height: int, q: float = 1.0, alpha: float = 1.0) -> None:
    """A text region found, drawn on the picture *a* (of a page *height* pixels high) as the read has come to it
    (*q*: 0 to 1): its frame comes up a little larger and settles, a light runs down it as it is read and goes; at 1
    the frame alone, as `found_picture` draws it. *alpha*: how much of it is drawn."""
    import cv2

    width = max(2, round(height / 240))
    x0, y0, x1, y1 = (float(v) for v in box)
    frame_a = ease(ramp(q, 0.0, 0.35)) * alpha
    if frame_a <= 0.003:
        return
    grow = 0.12 * (1.0 - ease(ramp(q, 0.0, 0.35)))
    gx, gy = (x1 - x0) * grow / 2, (y1 - y0) * grow / 2
    corners = ((int(round(x0 - 2 - gx)), int(round(y0 - 2 - gy))), (int(round(x1 + 2 + gx)), int(round(y1 + 2 + gy))))
    light = 0.3 * (1.0 - ease(ramp(q, 0.8, 1.0))) * alpha
    down = ramp(q, 0.2, 0.8)
    if light > 0.003 and down > 0:  # (the light, down to where the read is)
        ly0, ly1 = max(0, int(round(y0))), min(a.shape[0], int(round(y0 + (y1 - y0) * down)))
        lx0, lx1 = max(0, int(round(x0))), min(a.shape[1], int(round(x1)))
        if ly1 > ly0 and lx1 > lx0:
            roi = a[ly0:ly1, lx0:lx1].astype(np.float32)
            a[ly0:ly1, lx0:lx1] = np.clip(roi + (np.asarray(O_SHOT, np.float32) - roi) * light + 0.5, 0, 255
                                          ).astype(np.uint8)
    if frame_a >= 0.997:
        cv2.rectangle(a, corners[0], corners[1], O_SHOT, width, cv2.LINE_AA)
        return
    bx0, by0 = max(0, corners[0][0] - width - 2), max(0, corners[0][1] - width - 2)
    bx1, by1 = min(a.shape[1], corners[1][0] + width + 3), min(a.shape[0], corners[1][1] + width + 3)
    if bx1 <= bx0 or by1 <= by0:
        return
    roi = a[by0:by1, bx0:bx1]
    work = np.ascontiguousarray(roi.copy())
    cv2.rectangle(work, (corners[0][0] - bx0, corners[0][1] - by0), (corners[1][0] - bx0, corners[1][1] - by0), O_SHOT,
                  width, cv2.LINE_AA)
    a[by0:by1, bx0:bx1] = cv2.addWeighted(work, float(frame_a), roi, 1.0 - float(frame_a), 0.0)


LINES_GROUND = (24, 27, 33)  # the lines picture's ground (`lines_picture`)


@dataclass(frozen=True)
class LinesLayout:
    """Where the parts of a lines picture (`lines_picture`) are, found by their colours (boxes in its pixels): for each
    line it shows, the rows of the line as it was read (*sources*) and the words of its translation in reading order
    (*words*); the "..." that says the page has more (*more*, or None)."""

    sources: tuple[tuple[tuple[int, int, int, int], ...], ...]
    words: tuple[tuple[tuple[int, int, int, int], ...], ...]
    more: tuple[int, int, int, int] | None


def lines_layout(picture: Image.Image) -> LinesLayout:
    """The layout of *picture*, a lines picture (`lines_picture`): its bands of rows apart from its ground, each told
    by its colours - a line as read (light grey), an arrow (violet), a translation (white, its words apart where the
    gap is wider than a sixth of the row's height), the "..." (dim) - in order down the picture."""
    a = np.asarray(picture.convert("RGB")).astype(np.int16)
    off = np.abs(a - np.asarray(LINES_GROUND, np.int16)).max(axis=2) > 6
    rows = off.any(axis=1)
    bands, y = [], 0
    while y < len(rows):
        if rows[y]:
            y0 = y
            while y < len(rows) and rows[y]:
                y += 1
            bands.append((y0, y))
        y += 1
    sources: list[list[tuple[int, int, int, int]]] = []
    words: list[list[tuple[int, int, int, int]]] = []
    more = None
    state = "before"
    for y0, y1 in bands:
        mask = off[y0:y1]
        cols = np.flatnonzero(mask.any(axis=0))
        px = a[y0:y1][mask]
        white = int((px.min(axis=1) >= 245).sum())
        violet = int(((px[:, 2] - px[:, 0]) > 50).sum())
        box = (int(cols[0]), y0, int(cols[-1]) + 1, y1)
        if violet > max(5, white):
            state = "arrow"
        elif white > 20:
            if not words:  # (a translation with no line above it: a line of its own)
                sources.append([])
                words.append([])
            state = "target"
            gap = max(3, (y1 - y0) / 6)
            runs, x = [], int(cols[0])
            on = mask.any(axis=0)
            while x <= int(cols[-1]):
                if on[x]:
                    x0 = x
                    while x <= int(cols[-1]) and on[x]:
                        x += 1
                    runs.append([x0, x])
                else:
                    x += 1
            merged: list[list[int]] = []
            for r in runs:
                if merged and r[0] - merged[-1][1] < gap:
                    merged[-1][1] = r[1]
                else:
                    merged.append(r)
            words[-1].extend((x0, y0, x1, y1) for x0, x1 in merged)
        elif int(px.max()) >= 190:
            if state != "source":  # (a new line)
                sources.append([])
                words.append([])
            state = "source"
            sources[-1].append(box)
        else:
            more = box
    return LinesLayout(tuple(tuple(s) for s in sources), tuple(tuple(w) for w in words), more)


def letter_masks(erased: Image.Image, lettered: Image.Image, boxes: Sequence[Sequence[float]]) -> list[np.ndarray]:
    """Where each bubble's lettering is on the lettered page: what differs from the erased page, each patch of it given
    to the text region nearest to it (*boxes*, in reading order), a little grown and softened; one float array (0 to
    1) for each box."""
    import cv2

    if not boxes:
        return []
    e = np.asarray(erased.convert("RGB")).astype(np.int16)
    letters = np.asarray(lettered.convert("RGB")).astype(np.int16)
    diff = (np.abs(letters - e).max(axis=2) > 18).astype(np.uint8)
    diff = cv2.dilate(diff, np.ones((5, 5), np.uint8))
    n, labels, _stats, centres = cv2.connectedComponentsWithStats(diff, connectivity=8)
    owner = np.full(n, -1, np.int32)
    for k in range(1, n):
        cx, cy = centres[k]
        owner[k] = int(np.argmin([math.hypot(max(b[0] - cx, 0.0, cx - b[2]), max(b[1] - cy, 0.0, cy - b[3]))
                                  for b in boxes]))
    out = []
    for j in range(len(boxes)):
        mask = np.isin(labels, np.flatnonzero(owner == j)).astype(np.float32)
        out.append(np.clip(cv2.GaussianBlur(mask, (0, 0), 1.2) * 1.25, 0.0, 1.0))
    return out


def lines_picture(pairs: Sequence[tuple[str, str]], size: tuple[int, int], more: bool = False) -> Image.Image:
    """Some of a page's lines and their translations, as a picture (the TRANSLATE layer): each line as it was read, an
    arrow, its translation in bold; "..." where the page has more. Drawn where the texts are (in memory: the record
    keeps this picture alone, never the texts)."""
    w, h = size
    k = w / 540
    im = Image.new("RGB", size, (24, 27, 33))
    d = ImageDraw.Draw(im)
    source_face, target_face, arrow_face = ja_font(round(30 * k)), font(round(34 * k), bold=True), font(round(28 * k),
                                                                                                       bold=True)
    x, y, room = round(40 * k), round(52 * k), w - round(80 * k)
    shown = 0
    for source, target in pairs:
        src = wrap_chars("".join(source.split()), source_face, room)[:2]
        dst = wrap(" ".join(target.replace("*", "").split()), target_face, room)[:3]
        need = (len(src) * 42 + 40 + len(dst) * 46 + 40) * k
        if y + need > h - 80 * k:
            break
        for line in src:
            d.text((x, y), line, font=source_face, fill=(200, 204, 212))
            y += round(42 * k)
        d.text((x, y), "↓", font=arrow_face, fill=O_VIOLET)
        y += round(40 * k)
        for line in dst:
            d.text((x, y), line, font=target_face, fill=(255, 255, 255))
            y += round(46 * k)
        y += round(40 * k)
        shown += 1
    if more or shown < len(pairs):
        d.text((x, h - round(70 * k)), "…", font=font(round(40 * k), bold=True), fill=O_DIM)
    return im


@dataclass
class OpeningAssets:
    """What the opening shows of real windows and pages (made-up ones where *made_up*), in memory: the viewer's own
    picture of its window before the turn and after it (*viewer*, RGB, of the screen copies' size); TASlation's
    see-through layer over it (RGBA of the same size: the lettering and the side panes as the screen showed them,
    clear elsewhere) before the turn (*window_before*) and from the turn on (*window_after*: the layer as the new page
    came - its lettering gone with the page before, then the new page lettered bubble by bubble, in that order, the
    last one finished); where the page is in those pictures (*page_in_window*, pixels); the layers' pictures, all of one
    size - the page as captured (*screenshot*), erased (*erased*), some of its lines and their translations (*lines*),
    lettered (*lettered*) - and the text regions found on it (*found*, in the layers' pixels), with, for each, whether
    the render judged it lettering on the drawing, which LaMa fills in (*art*: `artwork.on_art`; empty in an assets
    file recorded before 2.2.1, where `erase_close` judges by the pictures)."""

    viewer: list[Image.Image]
    window_before: Image.Image
    window_after: list[Image.Image]
    page_in_window: tuple[float, float, float, float]
    screenshot: Image.Image
    erased: Image.Image
    lines: Image.Image
    lettered: Image.Image
    found: list[tuple[float, float, float, float]]
    made_up: bool = True
    facts: dict[str, Any] = field(default_factory=dict)
    art: list[bool] = field(default_factory=list)

    def check(self) -> None:
        if self.art and len(self.art) != len(self.found):
            raise ValueError("a judgement of the drawing for each region found, or none")
        if len(self.viewer) != 2:
            raise ValueError("the viewer's window before the turn and after it")
        if len(self.window_after) < 2:
            raise ValueError("TASlation's layer after the turn: the page as it came, and at least the page finished")
        if any(p.size != self.window_after[0].size for p in [*self.viewer, self.window_before, *self.window_after]):
            raise ValueError("the viewer's pictures and TASlation's layer of one size")
        if any(p.size != self.screenshot.size for p in (self.erased, self.lines, self.lettered)):
            raise ValueError("the layers' pictures of one size")
        x0, y0, x1, y1 = self.page_in_window
        w, h = self.window_before.size
        if not (0 <= x0 < x1 <= w + 1 and 0 <= y0 < y1 <= h + 1):
            raise ValueError("the page is not inside TASlation's window")


OPENING_PICTURES = ("viewer/before", "viewer/after", "window/before", "layers/screenshot", "layers/erased",
                    "layers/lines", "layers/lettered")


def save_opening_assets(assets: OpeningAssets, path: Path) -> Path:
    """The assets into a file (a ZIP in a scratch folder: it holds pictures of the sample pages): the pictures, and
    their facts in ``meta.json`` - numbers only."""
    assets.check()
    path = Path(path)
    pictures = dict(zip(OPENING_PICTURES, (*assets.viewer, assets.window_before, assets.screenshot, assets.erased,
                                           assets.lines, assets.lettered)))
    for i, picture in enumerate(assets.window_after):
        pictures[f"window/after_{i:03d}"] = picture
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as z:
        for name, picture in pictures.items():
            buffer = io.BytesIO()
            if name.startswith("window/"):  # (the see-through layer: clear where it is clear)
                picture.convert("RGBA").save(buffer, format="PNG", optimize=False)
                z.writestr(name + ".png", buffer.getvalue())
            elif name.startswith("layers/"):
                picture.convert("RGB").save(buffer, format="PNG", optimize=False)
                z.writestr(name + ".png", buffer.getvalue())
            else:
                picture.convert("RGB").save(buffer, format="JPEG", quality=92, subsampling=0)
                z.writestr(name + ".jpg", buffer.getvalue())
        meta = {"opening_format": OPENING_FORMAT, "made_up": bool(assets.made_up),
                "page_in_window": [round(float(v), 2) for v in assets.page_in_window],
                "found": [[round(float(v), 1) for v in b] for b in assets.found],
                "art": [bool(a) for a in assets.art], "window_after": len(assets.window_after), "facts": assets.facts}
        z.writestr("meta.json", json.dumps(meta, indent=0, default=str))
    return path


def load_opening_assets(path: Path) -> OpeningAssets:
    """An assets file read back into memory (`save_opening_assets`)."""
    with zipfile.ZipFile(Path(path), "r") as z:
        meta = json.loads(z.read("meta.json").decode("utf-8"))
        if meta.get("opening_format") != OPENING_FORMAT:
            raise SystemExit(f"{path}: not an opening's assets file of this tool's")
        names = set(z.namelist())

        def picture(name: str) -> Image.Image:
            for suffix in (".png", ".jpg"):
                if name + suffix in names:
                    return Image.open(io.BytesIO(z.read(name + suffix))).convert(
                        "RGBA" if name.startswith("window/") else "RGB")
            raise SystemExit(f"{path}: {name} is missing")

        got = {name: picture(name) for name in OPENING_PICTURES}
        after = [picture(f"window/after_{i:03d}") for i in range(int(meta["window_after"]))]
    assets = OpeningAssets(viewer=[got["viewer/before"], got["viewer/after"]], window_before=got["window/before"],
                           window_after=after, page_in_window=tuple(meta["page_in_window"]),  # type: ignore[arg-type]
                           screenshot=got["layers/screenshot"], erased=got["layers/erased"], lines=got["layers/lines"],
                           lettered=got["layers/lettered"],
                           found=[tuple(b) for b in meta["found"]],  # type: ignore[misc]
                           made_up=bool(meta.get("made_up")), facts=dict(meta.get("facts") or {}),
                           art=[bool(a) for a in meta.get("art") or []])
    assets.check()
    return assets


# made-up pictures (no window, no model, no manga page)
def made_up_page(seed: int, state: str = "read", lettered: int | None = None, size: tuple[int, int] = (600, 846)
                 ) -> tuple[Image.Image, list[tuple[int, int, int, int]]]:
    """A drawn page, no manga: a sky with a tower and clouds under two big lines of lettering, two panels under it
    with shapes and three bubbles of text (blocks for its letters). *state*: "read" (as the viewer shows it), "erased"
    (no lettering, the drawing whole under the big lines, the bubbles empty) or "lettered" (lines across in place of
    the text: in the first *lettered* text regions, or all). Its text regions, in reading order."""
    w, h = size
    rng = np.random.default_rng(seed)
    m = round(w * 0.05)
    cut = round(h * 0.52)
    sky = np.linspace(196, 250, cut - m)[:, None].repeat(w - 2 * m, 1)
    page = Image.new("RGB", size, (255, 255, 255))
    page.paste(Image.fromarray(sky.astype(np.uint8)).convert("RGB"), (m, m))
    d = ImageDraw.Draw(page)
    for _ in range(6):  # clouds
        cx, cy, r = rng.uniform(m, w - m), rng.uniform(m + 40, cut - 120), rng.uniform(30, 70)
        d.ellipse((cx - r * 1.6, cy - r * 0.6, cx + r * 1.6, cy + r * 0.6), fill=(238, 240, 242))
    tx = w * rng.uniform(0.38, 0.5)  # a tower with a rocket
    d.polygon([(tx - 46, cut - 40), (tx - 14, m + 70), (tx + 14, m + 70), (tx + 46, cut - 40)], fill=(128, 130, 136))
    for k in range(9):
        y = m + 90 + k * (cut - m - 150) / 9
        d.line((tx - 40 + k * 2, y, tx + 40 - k * 2, y + 14), fill=(84, 86, 92), width=3)
    d.ellipse((tx - 9, m + 40, tx + 9, m + 120), fill=(220, 222, 226), outline=(70, 72, 78), width=3)
    d.rectangle((m, cut - 46, w - m, cut), fill=(70, 72, 78))
    for k in range(14):
        x = m + k * (w - 2 * m) / 14
        d.ellipse((x, cut - 64, x + 52, cut - 30), fill=(96, 98, 104))
    d.rectangle((m, m, w - m, cut), outline=(20, 20, 20), width=3)
    lower = ((m, cut + m // 2, w // 2 - m // 4, h - m), (w // 2 + m // 4, cut + m // 2, w - m, h - m))
    for x0, y0, x1, y1 in lower:
        d.rectangle((x0, y0, x1, y1), outline=(20, 20, 20), width=3)
        for _ in range(3):
            gx, gy = rng.uniform(x0 + 10, x1 - 80), rng.uniform(y0 + 80, y1 - 90)
            d.rounded_rectangle((gx, gy, gx + rng.uniform(40, 90), gy + rng.uniform(50, 80)), radius=10,
                                fill=(190, 192, 196))
    regions: list[tuple[int, int, int, int]] = []
    big = round(w * 0.085)
    for k in range(2):  # two big lines over the sky, the right one first
        x1 = w - m - round(w * 0.05) - k * round(big * 1.4)
        y0 = m + round(h * 0.03) + k * round(h * 0.05)
        regions.append((x1 - big, y0, x1, y0 + round(h * (0.30 - 0.05 * k))))
    bubbles = ((0.79, 0.68, 0.13, 0.10), (0.58, 0.83, 0.11, 0.09), (0.24, 0.70, 0.13, 0.11))
    for fx, fy, rw, rh in bubbles:
        cx, cy, bw, bh = fx * w, fy * h, rw * w, rh * h
        d.ellipse((cx - bw, cy - bh, cx + bw, cy + bh), fill=(255, 255, 255), outline=(10, 10, 10), width=3)
        regions.append((round(cx - bw * 0.45), round(cy - bh * 0.62), round(cx + bw * 0.45), round(cy + bh * 0.62)))
    for n, (x0, y0, x1, y1) in enumerate(regions):
        on = state == "lettered" and (lettered is None or n < lettered)
        if state == "erased" or on:
            if n >= 2 or state == "erased":
                pass  # (the drawing under the big lines stays as it was drawn: filled in)
            if on:  # lines across, as a translation set in the region
                rows = 3 if n >= 2 else 4
                for r in range(rows):
                    y = y0 + (y1 - y0) * (r + 1) / (rows + 1)
                    half = (x1 - x0) * (0.42 if n >= 2 else 0.7) * (0.75 + 0.25 * ((r + n) % 2))
                    cx = (x0 + x1) / 2
                    d.line((cx - half, y, cx + half, y), fill=(24, 24, 24), width=max(3, round((y1 - y0) / 22)))
            continue
        cols = 1 if n < 2 else 2  # letters: blocks in columns, from the right
        cw = (x1 - x0) / cols
        for c in range(cols):
            cx0 = x1 - (c + 1) * cw
            step = cw * 1.05
            y = y0
            while y + cw * 0.8 <= y1:
                pad = cw * 0.12
                if n < 2:  # big lettering on the drawing: white edged
                    d.rounded_rectangle((cx0 + pad - 3, y - 3, cx0 + cw - pad + 3, y + cw * 0.8 + 3), radius=6,
                                        fill=(255, 255, 255))
                d.rounded_rectangle((cx0 + pad, y, cx0 + cw - pad, y + cw * 0.8), radius=max(2, round(cw / 10)),
                                    fill=(18, 18, 18))
                y += step
    return page, regions


def made_up_capture(page: Image.Image, size: tuple[int, int] = (1600, 900)
                    ) -> tuple[Image.Image, tuple[float, float, float]]:
    """The viewer's window as TASlation would capture it: *page* fitted with 20 px round it and centred on the
    stand-in's ground; where it went (x, y, scale)."""
    w, h = size
    k = min((w - 40) / page.width, (h - 40) / page.height)
    shown = page.resize((round(page.width * k), round(page.height * k)), Image.LANCZOS)
    capture = Image.new("RGB", size, GROUND_RGB)
    x, y = (w - shown.width) // 2, (h - shown.height) // 2
    capture.paste(shown, (x, y))
    return capture, (float(x), float(y), k)


def made_up_layer(size: tuple[int, int], at: tuple[float, float, float], regions: Sequence[Sequence[float]],
                  lettered: int | None = None) -> Image.Image:
    """TASlation's see-through layer as a drawing over a made-up capture of *size* whose page went to *at* (x, y,
    scale): the first *lettered* of the page's *regions* (page pixels; all with None) lettered - a white patch with
    lines across -, the two side panes at the capture's sides (rows of grey, marked MADE-UP), clear elsewhere."""
    w, h = size
    x, y, k = at
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for n, (x0, y0, x1, y1) in enumerate(regions):
        if lettered is not None and n >= lettered:
            break
        box = (x + x0 * k, y + y0 * k, x + x1 * k, y + y1 * k)
        d.rectangle(box, fill=(252, 252, 252, 255))
        rows = 3
        for r in range(rows):
            yy = box[1] + (box[3] - box[1]) * (r + 1) / (rows + 1)
            half = (box[2] - box[0]) * 0.36
            d.line(((box[0] + box[2]) / 2 - half, yy, (box[0] + box[2]) / 2 + half, yy), fill=(24, 24, 24, 255),
                   width=max(2, round((box[3] - box[1]) / 14)))
    pane_w = max(60, round(w * 0.13))
    for left in (12, w - 12 - pane_w):
        d.rounded_rectangle((left, 40, left + pane_w, h - 40), radius=8, fill=(28, 29, 33, 236))
        for r in range(9):
            yy = 60 + r * 34
            d.rounded_rectangle((left + 10, yy, left + pane_w - 10 - (r % 3) * 12, yy + 14), radius=4,
                                fill=(92, 96, 106, 255))
        d.text((left + pane_w / 2, h - 60), "MADE-UP", fill=(150, 152, 158, 255), font=font(13, bold=True),
               anchor="mm")
    return layer


def sample_opening_assets() -> OpeningAssets:
    """Made-up assets: drawn pages in a drawn viewer under a drawn see-through layer (no window, no model, no manga
    page)."""
    page_b, regions = made_up_page(1, "read")
    capture_b, (bx, by, bk) = made_up_capture(page_b)
    page_a, regions_a = made_up_page(2, "read")
    capture_a, at_a = made_up_capture(page_a)
    margin = 8
    crop = (bx - margin, by - margin, bx + page_b.width * bk + margin, by + page_b.height * bk + margin)
    crop_i = tuple(int(round(v)) for v in crop)
    on_capture = [(bx + x0 * bk, by + y0 * bk, bx + x1 * bk, by + y1 * bk) for x0, y0, x1, y1 in regions]
    found = [(x0 - crop_i[0], y0 - crop_i[1], x1 - crop_i[0], y1 - crop_i[1]) for x0, y0, x1, y1 in on_capture]
    window_before = made_up_layer(capture_a.size, at_a, regions_a)
    window_after = [made_up_layer(capture_b.size, (bx, by, bk), regions, k) for k in range(0, len(regions) + 1)]
    screenshot = capture_b.crop(crop_i)
    erased = made_up_capture(made_up_page(1, "erased")[0])[0].crop(crop_i)
    lettered = made_up_capture(made_up_page(1, "lettered")[0])[0].crop(crop_i)
    pairs = [("作り事の一行目", "A made-up first line"), ("作り事の二行目", "The second line, made up"),
             ("三行目", "Third"), ("四行目", "Fourth")]
    lines = lines_picture(pairs, screenshot.size, more=True)
    return OpeningAssets(viewer=[capture_a, capture_b], window_before=window_before, window_after=window_after,
                         page_in_window=tuple(float(v) for v in crop_i),  # type: ignore[arg-type]
                         screenshot=screenshot, erased=erased, lines=lines, lettered=lettered, found=found,
                         made_up=True, facts={"made_up": True},
                         art=[n < 2 for n in range(len(found))])  # (the two big lines lie on the drawing)


# the frames
def label_box(corner: Any, i: int, label: str) -> tuple[float, float, float, float]:
    """The box of the *i*-th layer's name over its top left *corner* (`Opening.layer_label`)."""
    x, y = float(corner[0]), float(corner[1])
    return (x - 4, y - 46, x + (32 if i else 8) + text_width(label, font(16, bold=True)) + 10, y - 14)


def quad_box(quad: Any) -> tuple[float, float, float, float]:
    """The box around a quad's corners."""
    q = np.asarray(quad, float)
    return (float(q[:, 0].min()), float(q[:, 1].min()), float(q[:, 0].max()), float(q[:, 1].max()))


def boxes_meet(a: Sequence[float], b: Sequence[float]) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class Opening:
    """The opening's frames from *assets* at *size* (laid out at 1280x720 and scaled to fit any other size, centred on
    the dark ground), *fps* a second: ``len()``, `frame` (the i-th) and `frames` (all, in order). With *speed* (a
    recording of `record`'s, SPEED_PAGES turns or more) the speed follows the layers (`Speed`). Every frame carries the
    dataset's credit in the same place (`credit_box`)."""

    def __init__(self, assets: OpeningAssets, size: tuple[int, int] = OPENING_SIZE, fps: float = OPENING_FPS,
                 speed: Recording | None = None, end_card: bool = False, news: str = ""):
        assets.check()
        self.assets = assets
        self.size = (int(size[0]), int(size[1]))
        self.fps = float(fps)
        w, h = self.size
        self.s = min(w / OPENING_SIZE[0], h / OPENING_SIZE[1])
        self.off = ((w - OPENING_SIZE[0] * self.s) / 2, (h - OPENING_SIZE[1] * self.s) / 2)
        self.parts = max(1, int(round(OPENING_SECONDS * self.fps)))  # the frames before the speed
        self.speed = Speed(speed, self.fps) if speed is not None else None
        self.end_from = self.parts + (len(self.speed) if self.speed is not None else 0)  # the end card's first frame
        self.end = end_lines(news) if end_card else None  # (an opening that is the whole video ends on a card)
        self.end_count = int(round(END_CARD_S * self.fps)) if end_card else 0
        self.count = self.end_from + self.end_count
        self._last: Image.Image | None = None  # the layers' last frame, which the speed comes in over
        self._before_end: Image.Image | None = None  # the frame the end card comes in over
        self.spans = beat_spans()
        self.screens = [Picture(viewer_screen(v)) for v in assets.viewer]
        self.viewer_page = [page_on_screen(v) for v in assets.viewer]  # (the arrows stop at the pages' edges)
        self.monitor = Picture(monitor_frame())
        self.window_before = Picture(layer_screen(assets.window_before))
        self.window_after = [Picture(layer_screen(p)) for p in assets.window_after]
        found = found_picture(assets.screenshot, assets.found)
        self.layers = [Picture(p) for p in (assets.screenshot, found, assets.erased, assets.lines, assets.lettered)]
        # (the work a bubble at a time: the boxes found, the translation's words, each bubble's lettering)
        self.rgb = {name: np.ascontiguousarray(np.asarray(p.convert("RGB")))
                    for name, p in (("screenshot", assets.screenshot), ("lines", assets.lines))}
        self.lines = lines_layout(assets.lines)
        self.masks = letter_masks(assets.erased, assets.lettered, assets.found)
        self.erased_f = np.asarray(assets.erased.convert("RGB")).astype(np.float32)
        self.letters_f = np.asarray(assets.lettered.convert("RGB")).astype(np.float32) - self.erased_f
        places: list[float] = []  # (the translation's words, a pause between two lines; the "..." after the last)
        for words in self.lines.words:
            start = places[-1] + 1 + LINE_PAUSE if places else 0.0
            places += [start + k for k in range(len(words))]
        if self.lines.more is not None:
            places.append(places[-1] + 1 if places else 0.0)
        self.starts = {1: work_starts(1, list(range(len(assets.found)))), 3: work_starts(3, places),
                       4: work_starts(4, list(range(len(self.masks))))}
        self._pictures: dict[Any, Picture] = {}
        # (the layer lies over the viewer's screen at its size, in front of it: its page where the viewer's is)
        ww, wh = VIEWER_SCREEN
        self.tas_w, self.tas_h = SCREEN_W, SCREEN_H
        scale, left, top = screen_fit(assets.window_before.size)
        x0, y0, x1, y1 = (left + assets.page_in_window[0] * scale, top + assets.page_in_window[1] * scale,
                          left + assets.page_in_window[2] * scale, top + assets.page_in_window[3] * scale)
        self.page_wh = (self.tas_w * (x1 - x0) / ww, self.tas_h * (y1 - y0) / wh)
        self.page_c = (-self.tas_w / 2 + self.tas_w * (x0 + x1) / 2 / ww,
                       -self.tas_h / 2 + self.tas_h * (y0 + y1) / 2 / wh, -GAP)
        ix, iy, ih = INSIDE
        self.cam_inside = Camera(self.page_c, 50.0, 2100.0, 2100.0 * ih / self.page_wh[1], (ix, iy))
        self.tas_page_u = (x0 / ww, x1 / ww)
        self.eye_side = (0.0, -self.tas_h * 0.2, -GAP * EYE_AHEAD)
        self.steps, _ = steps_layout()
        self.column, _ = column_layout()
        n = len(self.window_after)
        lo, hi = STEP_MOMENTS["filled_from"], STEP_MOMENTS["filled_to"]
        self.after_at = [STEP_MOMENTS["turned"]] + [lo + (hi - lo) * j / max(1, n - 2) for j in range(n - 1)]

    def __len__(self) -> int:
        return self.count

    def frames(self) -> Iterator[Image.Image]:
        for i in range(self.count):
            yield self.frame(i)

    def frame(self, i: int) -> Image.Image:
        if i >= self.end_from and self.end is not None:
            return self.end_frame(i - self.end_from)
        if self.speed is None or i < self.parts:
            return self.at(i / self.fps)
        return self.speed_frame(i - self.parts)

    @property
    def seconds(self) -> float:
        return self.count / self.fps

    def speed_frame(self, j: int) -> Image.Image:
        """Frame *j* of the speed: for its first SPEED_FADE_S the layers' last frame goes dark (but for the credit),
        and the speed comes up out of it (never the one seen through the other)."""
        assert self.speed is not None
        u = j / self.fps
        half = SPEED_FADE_S / 2

        def credit_only() -> Image.Image:
            c = Canvas(self.size, self.s, self.off)
            c.text((OPENING_SIZE[0] - 18, OPENING_SIZE[1] - 12), CREDIT, CREDIT_SIZE, colour=O_CREDIT, anchor="rd")
            return c.image()

        if u < half:
            if self._last is None:
                self._last = self.at((self.parts - 1) / self.fps)
            return Image.blend(self._last, credit_only(), ease(u / half))
        c = Canvas(self.size, self.s, self.off)
        self.speed.draw(c, j)
        c.text((OPENING_SIZE[0] - 18, OPENING_SIZE[1] - 12), CREDIT, CREDIT_SIZE, colour=O_CREDIT, anchor="rd")
        image = c.image()
        if u < SPEED_FADE_S:
            image = Image.blend(credit_only(), image, ease((u - half) / half))
        return image

    def credit_box(self) -> tuple[int, int, int, int]:
        """Where the credit is on every frame (and nothing else is)."""
        face = font(max(8, round(CREDIT_SIZE * self.s)))
        x1, y1 = (OPENING_SIZE[0] - 18) * self.s + self.off[0], (OPENING_SIZE[1] - 12) * self.s + self.off[1]
        return (int(x1 - text_width(CREDIT, face)) - 3, int(y1 - face.size * 1.3) - 2, int(math.ceil(x1)) + 3,
                int(math.ceil(y1)) + 3)

    def local(self, t: float, beat: str) -> float:
        return t - self.spans[beat][0]

    def camera(self, t: float) -> Camera:
        together, inside = self.local(t, "together"), self.local(t, "inside")
        first = self.spans["viewer"][1]
        front_end = Camera(CAM_FRONT.pivot, 0.0, CAM_FRONT.dist * 1.03, CAM_FRONT.focal, CAM_FRONT.at)
        if together < 0:  # (the viewer drawn back a little as it is shown)
            return camera_between(CAM_FRONT, front_end, ease(t / first))
        if inside < 0:
            return camera_between(front_end, CAM_SIDE, ease(ramp(together, 0.0, 1.5)))
        return camera_between(CAM_SIDE, self.cam_inside, ease(ramp(inside, 0.0, 1.4)))

    def window_picture(self, steps: float) -> Picture:
        if steps < self.after_at[0]:
            return self.window_before
        k = max(j for j, at in enumerate(self.after_at) if at <= steps)
        return self.window_after[k]

    def forward(self, layers: float, i: int) -> float:
        """How far layer *i* (1 to 4) has come forward (0: in its place, 1: forward)."""
        a, d = NAMED[i - 1]
        return ease(ramp(layers, a, a + FORWARD_S)) * (1.0 - ease(ramp(layers, a + d - FORWARD_S, a + d)))

    def erased_shown(self, layers: float) -> float:
        """How much of the erased page the erase layer shows (1) against the screenshot (0): before and after in turn
        while it is forward, the erased page in its place."""
        u = layers - NAMED[1][0]
        value = 1.0
        for a, b, to in ERASE_SHOWS:
            value = lerp(value, to, ease(ramp(u, a, b)))
        return value

    def work(self, i: int, layers: float) -> tuple[float, list[float]]:
        """Layer *i*'s work at *layers* seconds into "layers" (1: the read, 3: the translation, 4: the lettering): how
        far it has gone back to its start as it came forward (0 to 1), and how far each of its parts has come since
        (0 to 1, one after another)."""
        a = NAMED[i - 1][0]
        back = ease(ramp(layers, a + WORK_RESET[0], a + WORK_RESET[1]))
        take = WORK_TAKE[i]
        return back, [ease(ramp(layers, s, s + take)) for s in self.starts[i]]

    def shown(self, i: int, layers: float) -> list[float]:
        """How much of each part of layer *i*'s work it shows at *layers*: all of its result in its place before it is
        named, none once it has gone back to its start, then each part as it comes."""
        back, parts = self.work(i, layers)
        return [(1.0 - back) + back * p for p in parts]

    def layer_picture(self, i: int, layers: float) -> Picture:
        """Layer *i*'s picture at *layers* seconds into "layers": its result, or its work part of the way."""
        if i not in self.starts:
            return self.layers[i]
        back, parts = self.work(i, layers)
        if back <= 0.0 or all(p >= 1.0 for p in parts):
            return self.layers[i]
        key = (i, round(back, 3), tuple(round(p, 3) for p in parts))
        picture = self._pictures.get(key)
        if picture is None:
            if len(self._pictures) > 16:
                self._pictures.clear()
            picture = self._pictures[key] = Picture(self.work_image(i, back, parts))
        return picture

    def work_image(self, i: int, back: float, parts: Sequence[float]) -> Image.Image:
        """Layer *i*'s picture with its work part of the way (`work`): the boxes found and read so far on the page as
        captured; the lines as read, with the words of their translations that have come; the erased page with the
        bubbles lettered so far."""
        if i == 1:
            a = self.rgb["screenshot"].copy()
            for box, p in zip(self.assets.found, parts):
                if p > 0:
                    found_box(a, box, a.shape[0], p)
                elif back < 1:
                    found_box(a, box, a.shape[0], 1.0, 1.0 - back)
            return Image.fromarray(a)
        if i == 3:
            a = self.rgb["lines"].copy()
            boxes = [w for words in self.lines.words for w in words]
            boxes += [self.lines.more] if self.lines.more is not None else []
            ground = np.asarray(LINES_GROUND, np.float32)
            for (x0, y0, x1, y1), p in zip(boxes, parts):
                s = (1.0 - back) + back * p
                if s >= 0.997:
                    continue
                x0, x1 = max(0, x0 - 1), min(a.shape[1], x1 + 1)
                roi = a[y0:y1, x0:x1].astype(np.float32)
                a[y0:y1, x0:x1] = np.clip(ground + (roi - ground) * s + 0.5, 0, 255).astype(np.uint8)
            return Image.fromarray(a)
        weight = np.zeros(self.erased_f.shape[:2], np.float32)
        for mask, p in zip(self.masks, parts):
            s = (1.0 - back) + back * p
            if s > 0:
                weight += mask * s
        np.clip(weight, 0.0, 1.0, out=weight)
        return Image.fromarray(np.clip(self.erased_f + self.letters_f * weight[..., None] + 0.5, 0, 255
                                       ).astype(np.uint8))

    def column_in(self, layers: float) -> float:
        """How far the layers' names and lines have come up (dimmed) at *layers* seconds into "layers"."""
        inside = layers + self.spans["layers"][0] - self.spans["inside"][0]
        return ease(ramp(inside, *COLUMN_IN))

    def stack(self, cam: Camera, apart: float, layers: float) -> list[np.ndarray]:
        """The five layers' corners on the frame: in their places along the axis, the one named coming forward."""
        out = []
        pw, ph = self.page_wh
        for i in range(5):
            c = (self.page_c[0], self.page_c[1], self.page_c[2] + (2 - i) * LAYER_GAP * apart)
            quad = cam.project(rect3(c, pw, ph))
            if i:
                f = self.forward(layers, i)
                if f > 0:
                    fx, fy, fh = FRONT
                    fw = fh * pw / ph
                    left, top, right, bottom = fx - fw / 2, fy - fh / 2, fx + fw / 2, fy + fh / 2
                    front = np.array([[left, top], [right, top], [right, bottom], [left, bottom]])
                    quad = quad + (front - quad) * f
            out.append(quad)
        return out

    def at(self, t: float) -> Image.Image:
        """The frame *t* seconds into the opening."""
        return self.canvas_at(t).image()

    def canvas_at(self, t: float) -> Canvas:
        """The frame *t* seconds into the opening, drawn but for its texts (`Canvas.texts`)."""
        c = Canvas(self.size, self.s, self.off)
        together, steps = self.local(t, "together"), self.local(t, "steps")
        inside, layers = self.local(t, "inside"), self.local(t, "layers")
        cam = self.camera(t)
        gone = ease(ramp(inside, 0.0, 0.35))  # the steps' drawings and texts, gone as the view moves in
        monitor = 1.0 - ease(ramp(inside, 0.1, 1.0))
        bezel = ease(ramp(together, 0.2, 1.0)) * monitor
        slide = ease_out(ramp(together, 0.45, 1.6))
        chrome = ease(ramp(inside, 0.15, 0.75))  # TASlation's window giving way to its page
        apart = ease(ramp(inside, 0.7, 2.0))
        eye = cam.project(np.asarray(self.eye_side))[0]
        if inside > 0:  # (to the right of the layers apart)
            last = self.stack(self.cam_inside, 1.0, -10.0)[4]
            there = np.array([last[:, 0].max() + EYE_RIGHT, (last[1][1] + last[2][1]) / 2])
            eye = eye + (there - eye) * ease(ramp(inside, 0.0, 1.4))
        tas_c = (lerp(900.0, 0.0, slide), 0.0, -GAP)

        # the viewer's monitor
        screen_q = cam.project(rect3((0.0, 0.0, 0.0), SCREEN_W, SCREEN_H))
        frame_h = SCREEN_H + 2 * BEZEL + NECK[1] + BASE[1]
        frame_q = cam.project(rect3((0.0, -SCREEN_H / 2 - BEZEL + frame_h / 2, 0.0), SCREEN_W + 2 * BEZEL, frame_h))
        if monitor > 0:
            c.shadow(screen_q, 0.5 * monitor * (1 - bezel))
            c.shadow(frame_q, 0.5 * bezel)
            c.warp(self.monitor, frame_q, bezel)
            turned = ease(ramp(steps, STEP_MOMENTS["key_arrives"], STEP_MOMENTS["turned"]))
            if turned < 1:
                c.warp(self.screens[0], screen_q, monitor)
            if turned > 0:
                c.warp(self.screens[1], screen_q, monitor * turned)
            if steps >= STEP_MOMENTS["screenshot"]:  # the screenshot taken: a flash
                c.fill(screen_q, (255, 255, 255), 0.5 * monitor * (1 - ramp(steps, STEP_MOMENTS["screenshot"],
                                                                              STEP_MOMENTS["screenshot"] + 0.35)))
        # TASlation, and the lines from corner to corner
        tas_q = cam.project(rect3(tas_c, self.tas_w, self.tas_h))
        tas = slide * (1 - chrome)
        dashes = ease(ramp(together, 1.3, 1.8)) * monitor * (1 - chrome)
        for a, b in zip(screen_q, tas_q):
            c.dashed(a, b, (100, 106, 118), alpha=dashes)
        if tas > 0:  # (a sheet of glass: the viewer seen through it, its lettering and panes on it)
            c.fill(tas_q, GLASS, GLASS_TINT * tas)
            c.warp(self.window_picture(steps), tas_q, tas)
            c.poly(tas_q, GLASS, width=1.5, alpha=tas)
            if steps >= STEP_MOMENTS["shot_arrives"]:
                c.fill(tas_q, (255, 255, 255), 0.25 * tas * (1 - ramp(steps, STEP_MOMENTS["shot_arrives"],
                                                                       STEP_MOMENTS["shot_arrives"] + 0.3)))
        # the layers
        quads = self.stack(cam, apart, layers) if chrome > 0 else []
        if quads:
            fwd = [0.0] + [self.forward(layers, i) for i in range(1, 5)]
            order = sorted(range(5), key=lambda i: fwd[i])
            for i in order:
                others = max(f for j, f in enumerate(fwd) if j != i)
                c.shadow(quads[i], 0.45 * chrome * (1 + 0.4 * fwd[i]), shift=(10 + 10 * fwd[i], 14 + 12 * fwd[i]))
                if i == 2:
                    shown = self.erased_shown(layers)
                    if shown < 1:
                        c.warp(self.layers[0], quads[i], chrome, dim=0.55 * others)
                    c.warp(self.layers[2], quads[i], chrome * shown, dim=0.55 * others)
                else:
                    c.warp(self.layer_picture(i, layers), quads[i], chrome, dim=0.55 * others)
                named = 1.0 if i == 0 else ease(ramp(layers, NAMED[i - 1][0], NAMED[i - 1][0] + 0.3))
                colour = mix(O_FAINT, LAYER_COLOURS[i], max(named, 0.35))
                c.poly(quads[i], colour, width=1.5 + 1.0 * fwd[i], alpha=chrome * (1 - 0.6 * others))
        self.drawings(c, t, cam, tas_c, quads, eye, gone)
        self.words(c, t, screen_q, frame_q, tas_q, quads, gone, slide)
        c.text((OPENING_SIZE[0] - 18, OPENING_SIZE[1] - 12), CREDIT, CREDIT_SIZE, colour=O_CREDIT, anchor="rd")
        return c

    def drawings(self, c: Canvas, t: float, cam: Camera, tas_c: Sequence[float], quads: list[np.ndarray],
                 eye: np.ndarray, gone: float) -> None:
        """The arrows, the finger, the camera, the rings, the eye and the numbers."""
        together, steps, layers = self.local(t, "together"), self.local(t, "steps"), self.local(t, "layers")
        shown = 1.0 - gone
        eye_a = ease(ramp(together, 1.4, 1.9))
        m = STEP_MOMENTS
        listed = ease(ramp(together, *LISTED)) * shown  # (the arrows' names there, dimmed, before their arrows)
        if listed > 0:
            def on_screen(u: float, v: float) -> np.ndarray:
                return cam.project(on_rect((0, 0, 0), SCREEN_W, SCREEN_H, u, v))[0]

            def on_tas(u: float, v: float) -> np.ndarray:
                return cam.project(on_rect(tas_c, self.tas_w, self.tas_h, u, v))[0]

            # (the arrows stop short of the pages' edges, so that none lies over lettering: the turn's under the pages
            # to the viewer's, the screenshot's from the right of the viewer's page to the left of the layer's, the
            # camera between the two; the translation's from the right of the layer's page to you)
            edge = np.array([EDGE_GAP, 0.0])
            low = KEY_V
            u_right = self.viewer_page[0][2]
            key_to = on_screen(u_right, low)
            finger3 = on_rect(tas_c, self.tas_w, self.tas_h, u_right + 0.06, low)
            finger3[2] = -GAP * FINGER_AHEAD  # (your finger in front of the layer, between it and you)
            press = cam.project(finger3)[0]
            shot_from = on_screen(self.viewer_page[1][2], 0.3) + edge
            shot_to = on_tas(self.tas_page_u[0], 0.3) - edge
            shot_at = (shot_from + shot_to) / 2 - np.array([0.0, 44.0])
            out_from = on_tas(min(1.0, self.tas_page_u[1] + 0.02), 0.3)
            seen = eye - np.array([46.0, -2.0])
            # 1: your finger turns the page in the viewer: its way through the see-through layer, the page turning
            came = ease_out(ramp(steps, 0.0, m["pressed"]))
            finger = press + (np.array([150.0, 46.0]) * (1 - came)) + np.array([30.0, 4.0])
            if not c.glyph(finger, "\U0001F448", 46, alpha=came * shown):
                c.circle(finger, 14, O_KEY, alpha=came * shown)
            c.badge(finger + np.array([52.0, -4.0]), "1", O_KEY, alpha=ease(ramp(steps, 0.5, 0.75)) * shown)
            go = ease(ramp(steps, m["pressed"], m["key_arrives"]))
            if go > 0:
                c.arrow(press, press + (key_to - press) * go, O_KEY, alpha=shown)
            ring = ramp(steps, m["key_arrives"], m["key_arrives"] + 0.45)
            if 0 < ring < 1:
                c.circle(key_to, lerp(8, 30, ring), O_KEY, width=3, alpha=(1 - ring) * shown)
            # 2: the screenshot of the viewer's window, its way to the layer
            cam_a = ease(ramp(steps, m["screenshot"] - 0.1, m["screenshot"] + 0.1)) * shown
            c.camera_icon(shot_at, 30, alpha=cam_a)
            c.badge(shot_at + np.array([0.0, -34.0]), "2", O_SHOT, alpha=cam_a)
            go = ease(ramp(steps, m["screenshot"] + 0.1, m["shot_arrives"]))
            if go > 0:
                c.arrow(shot_from, shot_from + (shot_to - shot_from) * go, O_SHOT, alpha=shown)
            # 3: the page translated on this computer: rings going out from the layer's page
            work = ramp(steps, m["work_from"], m["work_to"])
            middle = on_tas((self.tas_page_u[0] + self.tas_page_u[1]) / 2, 0.5)
            if 0 < work < 1:
                for k in range(3):
                    u = (work * 2.0 + k / 3) % 1.0
                    c.circle(middle, lerp(14, 70, u), O_GREEN, width=3, alpha=(1 - u) * shown)
            c.badge(middle + np.array([0.0, -86.0]), "3", O_GREEN,
                    alpha=ease(ramp(steps, m["work_from"], m["work_from"] + 0.2)) * shown)
            # 4: the translation shown over the page, to you
            go = ease(ramp(steps, m["to_you"], m["seen"]))
            if go > 0:
                c.arrow(out_from, out_from + (seen - out_from) * go, O_SHOT, alpha=shown)
            c.badge(eye + np.array([42.0, -30.0]), "4", O_SHOT, alpha=ease(ramp(steps, m["seen"] - 0.1,
                                                                                m["seen"] + 0.15)) * shown)
            # the arrows' names, over them: each there (dimmed) with the steps, lit as its arrow goes
            for key, colour, at in (("key", O_KEY, (press + key_to) / 2 + np.array([0.0, 14.0])),
                                    ("shot", O_SHOT, (shot_from + shot_to) / 2 + np.array([0.0, 12.0])),
                                    ("shown", O_SHOT, (out_from + seen) / 2 + np.array([10.0, -34.0]))):
                self.tag(c, at, SAID[key].text, colour, listed, turn=(steps, TAG_AT[key]))
        if quads:  # the way out of the layers to you
            go = ease(ramp(layers, TO_EYE_AT, TO_EYE_AT + 0.35))
            if go > 0:
                a = (quads[4][1] + quads[4][2]) / 2 + np.array([10.0, 0.0])
                b = eye - np.array([42.0, 0.0])
                c.arrow(a, a + (b - a) * go, O_KEY, width=4)
        c.eye(eye, 58, alpha=eye_a)

    def tag(self, c: Canvas, centre: Any, text: str, colour: Sequence[int], alpha: float,
            turn: tuple[float, float] | None = None) -> None:
        """A word on a dark pill (an arrow's name); with *turn* (the time, and the word's turn) dimmed before its turn,
        its edge and the word flashing at it."""
        w = text_width(text, font(15, bold=True))
        x, y = float(centre[0]), float(centre[1])
        box = (x - w / 2 - 9, y - 2, x + w / 2 + 9, y + 24)
        c.round_box(box, 7, (14, 16, 20), alpha=alpha * 0.92)
        if turn is not None:
            p = pulse(*turn)
            if p > 0:
                c.round_box(box, 7, None, mix(colour, (255, 255, 255), 0.3), 1.0 + 2.0 * p, alpha=alpha * p)
            colour = turn_colour(colour, colour, *turn)
        c.text((x, y + 11), text, 15, bold=True, colour=colour, alpha=alpha, anchor="mm")

    def words(self, c: Canvas, t: float, screen_q: np.ndarray, frame_q: np.ndarray, tas_q: np.ndarray,
              quads: list[np.ndarray], gone: float, slide: float) -> None:
        """The titles, the names of the three places, the steps, and the layers' names and lines."""
        together, steps = self.local(t, "together"), self.local(t, "steps")
        inside, layers = self.local(t, "inside"), self.local(t, "layers")
        shown = 1.0 - gone
        # the titles
        first = ease(ramp(t, 0.15, 0.55)) * (1 - ease(ramp(together, 0.0, 0.35)))
        note = SAID["viewer_note"].text
        c.text(TITLE_AT, SAID["viewer_title"].text, TITLE_SIZE, bold=True, alpha=first)
        c.text(SUB_AT, note[0].upper() + note[1:], SUB_SIZE, colour=O_DIM, alpha=first)
        c.text(TITLE_AT, SAID["title"].text, TITLE_SIZE, bold=True, alpha=ease(ramp(together, 0.9, 1.4)) * shown)
        c.text(SUB_AT, SAID["sub"].text, SUB_SIZE, colour=O_DIM, alpha=ease(ramp(together, 1.1, 1.6)) * shown)
        c.text(TITLE_AT, SAID["inside"].text, TITLE_SIZE, bold=True, alpha=ease(ramp(inside, 0.45, 0.95)))
        c.text(SUB_AT, SAID["inside_sub"].text, SUB_SIZE, colour=O_DIM, alpha=ease(ramp(inside, 0.6, 1.1)))
        # the three places
        named = ease(ramp(together, 1.5, 2.0)) * shown
        x, y = frame_q[0]
        c.text((x - 6, y - 74), SAID["viewer"].text, 17, bold=True, alpha=named)
        for k, line in enumerate(wrap(note, font(15), NOTE_W)):
            c.text((x - 6, y - 50 + 20 * k), line, 15, colour=O_DIM, alpha=named)
        x, y = tas_q[3]
        c.text((x + 6, y + 16), SAID["tas"].text, 17, bold=True, alpha=named * slide)
        c.text((x + 6, y + 40), SAID["tas_note"].text, 15, colour=O_DIM, alpha=named * slide)
        eye = self.camera(t).project(np.asarray(self.eye_side))[0]
        c.text((eye[0], eye[1] + 56), SAID["you"].text, 17, bold=True, alpha=ease(ramp(together, 1.5, 2.0)) * shown,
               anchor="mm")
        # the steps: all there (dimmed) from the part's start, each lit in its turn
        listed = ease(ramp(together, *LISTED)) * shown
        if listed > 0:
            for k, top, lines in self.steps:
                done = ease(ramp(steps, STEP_AT[k + 1], STEP_AT[k + 1] + 0.25)) if k < 3 else 0.0
                own = STEP_COLOURS[k]
                ink = mix(turn_colour(O_INK, own, steps, STEP_AT[k]), O_DONE, done)
                p = pulse(steps, STEP_AT[k])
                if p > 0:
                    c.round_box((STEPS_X - 6, top - 7, STEPS_X + STEPS_W, top + len(lines) * STEP_LINE + 3), 9, own,
                                alpha=0.2 * p * listed)
                c.badge((STEPS_X + 14, top + 13), str(k + 1), turn_colour(own, own, steps, STEP_AT[k]), r=14,
                        alpha=listed)
                for j, line in enumerate(lines):
                    c.text((STEPS_X + 40, top + j * STEP_LINE), line, STEP_SIZE, colour=ink, alpha=listed)
        # the layers' names, and their lines at the right: all there (dimmed) from the part's start
        if not quads:
            return
        fwd = [0.0] + [self.forward(layers, i) for i in range(1, 5)]
        column_in = self.column_in(layers)
        for i, (label, a) in enumerate(self.labels(layers, quads)):
            self.layer_label(c, quads[i][0], i, label, a, pulse(layers, NAMED[i - 1][0]) if i else 0.0)
        x, y = quads[0][3]
        c.text((x, y + 14), SAID["from_viewer"].text, 15, bold=True, colour=O_DIM, alpha=column_in)
        if fwd[2] > 0:  # the erase: before and after, in the same place
            erased = self.erased_shown(layers)
            q = quads[2]
            x, y = (q[2][0] + q[3][0]) / 2, max(q[2][1], q[3][1]) + 18
            which = SAID["after"].text if erased >= 0.5 else SAID["before"].text
            colour = O_GREEN if erased >= 0.5 else O_DIM
            self.tag(c, (x, y), which, colour, fwd[2])
        for i, top, lines in self.column:
            a, _d = NAMED[i - 1]
            done = ease(ramp(layers, NAMED[i][0], NAMED[i][0] + 0.3)) if i < 4 else 0.0
            colour = LAYER_COLOURS[i]
            ink = mix(turn_colour(O_INK, colour, layers, a), O_DONE, done)
            own = turn_colour(colour, colour, layers, a)
            p = pulse(layers, a)
            if p > 0:
                c.round_box((COLUMN_X - 8, top - 7, COLUMN_X + COLUMN_W, top + 27 + len(lines) * COLUMN_LINE + 3), 9,
                            colour, alpha=0.2 * p * column_in)
            c.badge((COLUMN_X + 13, top + 12), str(i), own, alpha=column_in)
            c.text((COLUMN_X + 36, top), LAYERS[i - 1][0], COLUMN_SIZE, bold=True, colour=own, alpha=column_in)
            for j, line in enumerate(lines):
                c.text((COLUMN_X + 36, top + 27 + j * COLUMN_LINE), line, COLUMN_SIZE, colour=ink, alpha=column_in)

    def labels(self, layers: float, quads: list[np.ndarray]) -> list[tuple[str, float]]:
        """The layers' names and how much of each is drawn at *layers* seconds into the layers: each there (dimmed)
        from the layers' start, lit from its turn; a name dims while another layer is in front, and goes where that
        layer's card would cover it."""
        fwd = [0.0] + [self.forward(layers, i) for i in range(1, 5)]
        front = int(np.argmax(fwd))
        card = quad_box(quads[front]) if fwd[front] > 0 else None
        column_in = self.column_in(layers)
        out = []
        for i, quad in enumerate(quads):
            if i == 0:
                label, a = SAID["screenshot"].text, column_in
            else:
                label = LAYERS[i - 1][0]
                a = column_in * (DIM_INK + (1.0 - DIM_INK) * lit(layers, NAMED[i - 1][0]))
            a *= 1 - 0.7 * max(f for j, f in enumerate(fwd) if j != i)
            if card is not None and i != front and boxes_meet(label_box(quad[0], i, label), card):
                a *= 1 - fwd[front]
            out.append((label, a))
        return out

    def layer_label(self, c: Canvas, corner: Any, i: int, label: str, alpha: float, flash: float = 0.0) -> None:
        """A layer's name in a box over its top left corner (with its number after the screenshot); *flash*: its
        turn's pulse (`pulse`)."""
        if alpha <= 0.003:
            return
        x, y = float(corner[0]), float(corner[1])
        left = x + (32 if i else 8)
        colour = LAYER_COLOURS[i]
        box = label_box(corner, i, label)
        if flash > 0:
            c.round_box((box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4), 11, colour, alpha=0.3 * flash * alpha)
        c.round_box(box, 8, (14, 16, 20), outline=colour, alpha=alpha)
        if i:
            c.badge((x + 13, y - 30), str(i), colour, r=12, alpha=alpha)
        c.text((left, y - 30), label, 16, bold=True, colour=colour, alpha=alpha, anchor="lm")

    def summary(self) -> dict[str, Any]:
        return {"seconds": round(self.seconds, 2), "frames": self.count, "fps": self.fps, "size": list(self.size),
                "made_up": self.assets.made_up, "beats": {b.id: b.seconds for b in OPENING_BEATS},
                "before_the_speed_s": OPENING_SECONDS,
                "speed": self.speed.facts() if self.speed is not None else None,
                "end_card_s": round(self.end_count / self.fps, 2) if self.end is not None else None}

    def end_frame(self, j: int) -> Image.Image:
        """Frame *j* of the end card: what came before it gives way to its ground in END_IN_S (the credit kept), and its
        lines come up one after another."""
        assert self.end is not None

        def before() -> Image.Image:
            if self._before_end is None:
                self._before_end = self.frame(self.end_from - 1)
            return self._before_end

        return end_card_frame(self.size, self.s, self.off, self.end, j / self.fps, before)


END_CARD_S = 5.0  # the end card (`opening --end-card`): this long, the last frames' crossfade into it included
END_IN_S = 0.4  # what came before gives way to it in this long
END_STAGGER_S = 0.15  # its lines come up this far apart
END_NEWS_Y = 640.0  # the news line, small and dim at the bottom


def code_languages() -> int:
    """How many languages TASlation translates into: the code's own list, as the intro tool counts them."""
    from taslation.ui.constants import LANGUAGES

    return len(LANGUAGES)


END_ROWS = ("end_name", "end_concept", "end_free", "end_languages", "end_address")  # the opening's own end card
END_LOOK = {"end_name": (64, True, O_INK, 0.0), "end_concept": (28, False, O_INK, 74.0),
            "end_free": (24, False, O_DONE, 62.0), "end_languages": (24, False, O_DONE, 40.0),
            "end_free_plain": (24, False, O_DONE, 52.0), "end_idea": (27, False, O_INK, 66.0),
            "end_version": (20, False, O_DIM, 52.0),
            "end_address": (24, True, GREEN, 62.0)}  # each line's size, boldness, colour and gap above it


def end_lines(news: str = "", languages: int | None = None, rows: Sequence[str] = END_ROWS, version: str = ""
              ) -> list[tuple[str, int, bool, tuple[int, int, int], float]]:
    """The end card's lines, each (text, size, bold, colour, where its middle is): *rows* of `SAID` (the name, the idea,
    free and local, the languages, the address by default; the address a little apart from what is above it), and
    *news* small and dim at the bottom (left out when empty); *version* in place of ``{version}``."""
    n = code_languages() if languages is None else int(languages)
    picked = []
    for k, key in enumerate(rows):
        size, bold, colour, gap = END_LOOK[key]
        text = SAID[key].text.replace("{languages}", str(n)).replace("{version}", version)
        picked.append((text, size, bold, colour, 0.0 if k == 0 else gap))
    height = sum(gap for *_rest, gap in picked)
    y = 330.0 - height / 2
    out = []
    for text, size, bold, colour, gap in picked:
        y += gap
        out.append((text, size, bold, colour, y))
    if news.strip():
        out.append((" ".join(news.split()), 16, False, O_DIM, END_NEWS_Y))
    return out


def end_card_frame(size: tuple[int, int], s: float, off: tuple[float, float], lines: Sequence[Any], u: float,
                   before: Callable[[], Image.Image], credit: bool = True) -> Image.Image:
    """The end card *u* seconds in: what came before (*before*, asked for once it is needed) gives way to its ground
    in END_IN_S (the credit kept; or, with *credit* False, going with the page it was for), and its lines come up one
    after another."""
    c = Canvas(size, s, off)
    for k, (text, tsize, bold, colour, y) in enumerate(lines):
        a = ease(ramp(u, END_IN_S * 0.6 + END_STAGGER_S * k, END_IN_S * 0.6 + END_STAGGER_S * k + 0.4))
        if a > 0:
            c.text((OPENING_SIZE[0] / 2, y), text, tsize, bold=bold, colour=colour, alpha=a, anchor="mm")
    if credit:
        c.text((OPENING_SIZE[0] - 18, OPENING_SIZE[1] - 12), CREDIT, CREDIT_SIZE, colour=O_CREDIT, anchor="rd")
    card = c.image()
    if u >= END_IN_S:
        return card
    return Image.blend(before(), card, ease(u / END_IN_S))


def end_card_problems(news: str = "") -> list[str]:
    """Every line of the end card that would not fit (none, as it should be)."""
    return [f"{text!r} is too wide" for text, size, bold, _colour, _y in end_lines(news, 20)
            if text_width(text, font(size, bold=bold)) > OPENING_SIZE[0] - 120]


SPEED_PAGES = 1  # the turns the speed shows (at the stand-in's size each to a screen of two pages)
SPEED_LEAD_S = 0.6  # the window shown this long before the first turn (the still wait before it is cut)
SPEED_HOLD_S = 2.5  # ... and this long after the last page's last bubble (the CPU's line shown in it)
SPEED_CPU_IN_S = 0.3  # the CPU's line comes up in this long once the last page is finished ...
SPEED_CPU_DOWN = 52.0  # ... this far under the "Page n of m" line
SPEED_FADE_S = 0.4  # the layers give way to the speed in this long
SPEED_BOX = (56.0, 128.0, 820.0, 690.0)  # where TASlation's window is shown (fitted, its shape kept)
SPEED_X = 862.0  # the moments at the right
SPEED_GREEN = (86, 211, 120)


def gpu_name(name: str) -> str:
    """A GPU's name as a person says it ("GeForce GTX 1660 Ti", without the maker's name before it)."""
    name = " ".join(str(name).split())
    return name[len("NVIDIA "):] if name.upper().startswith("NVIDIA ") else name


def computer_facts() -> dict[str, Any]:
    """The GPU this computer reports (its name and memory; None without one, or with the GPU hidden from this process
    as a run on the CPU hides it), for the speed's caption: what the recording was measured on. Nothing else of the
    computer is kept."""
    if os.environ.get("CUDA_VISIBLE_DEVICES", "x").strip() in ("", "-1"):
        return {"gpu": None, "gpu_memory_gb": None}
    try:
        import torch

        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            return {"gpu": gpu_name(props.name), "gpu_memory_gb": int(round(props.total_memory / 2 ** 30))}
    except Exception:  # noqa: BLE001 - asked of the driver's own tool below
        pass
    try:
        done = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=20)
        if done.returncode == 0 and done.stdout.strip():
            name, memory = done.stdout.strip().splitlines()[0].rsplit(",", 1)
            return {"gpu": gpu_name(name), "gpu_memory_gb": int(round(float(memory) / 1024))}
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return {"gpu": None, "gpu_memory_gb": None}


def computer_text(rec: Recording, said: Said | None = None) -> str:
    """The speed's caption under its title: real time, and the GPU the recording's computer reported (into *said*'s
    ``{computer}``, `SAID`'s speed_sub by default)."""
    if rec.meta.get("made_up"):
        return SAID["speed_sub_made_up"].text
    computer = rec.meta.get("computer") or {}
    if not computer.get("gpu") or (rec.meta.get("settings_asked") or {}).get("ocr_runs_on") == "cpu":
        return SAID["speed_sub_cpu"].text
    memory = computer.get("gpu_memory_gb")
    name = f"{computer['gpu']} ({memory} GB)" if memory else str(computer["gpu"])
    return (said or SAID["speed_sub"]).text.replace("{computer}", name)


def speed_pages(rec: Recording, count: int = SPEED_PAGES) -> list[dict[str, Any]]:
    """The first *count* pages of *rec* that were finished, each timed from its turn - the stand-in's sharp frame of
    it, or its draw where none is noted - to its first lettered bubble and to its last (the recording's own figures,
    in seconds)."""
    out = []
    for page in rec.pages:
        if page.get("start") or not page.get("finished") or page.get("stop_t") is None:
            continue
        zero = float(page["sharp_t"]) if page.get("sharp_t") is not None else float(page["t"])
        first = page.get("first_t")
        out.append({**page, "zero_t": zero, "first_s": None if first is None else round((first - zero) / 1000, 1),
                    "page_s": round((float(page["stop_t"]) - zero) / 1000, 1)})
        if len(out) == count:
            break
    if len(out) < count:
        raise SystemExit(f"the speed needs {count} finished pages in its recording, it holds {len(out)}")
    return out


def two_pages(page: dict[str, Any]) -> bool:
    """Whether a page of the speed was a screen showing two pages (the stand-in's spread)."""
    screen = _screen(page.get("screen"))
    return bool(screen[1]) if screen is not None else False


def readme_agrees(pages: Sequence[dict[str, Any]]) -> tuple[bool, bool]:
    """Whether every page agrees with the README's figures for its screen (one page or two): about 0.8 s to the first
    bubble, and about 2 s (4 s) the screen (`README_FIRST_S`, `README_PAGE_S`)."""
    first = all(p["first_s"] is not None and README_FIRST_S[two_pages(p)][0] <= p["first_s"]
                <= README_FIRST_S[two_pages(p)][1] for p in pages)
    whole = all(README_PAGE_S[two_pages(p)][0] <= p["page_s"] <= README_PAGE_S[two_pages(p)][1] for p in pages)
    return first, whole


class Speed:
    """The opening's last part: TASlation's real window large, in real time, while the recording's pages are turned
    (nothing sped up, nothing cut but the still wait before the first turn), a clock from each turn, and at the right
    the page key, the first bubble's time and the whole page's - the recording's own figures, lit as they happen."""

    def __init__(self, rec: Recording, fps: float = OPENING_FPS, pages: int = SPEED_PAGES):
        self.rec, self.fps = rec, float(fps)
        self.pages = speed_pages(rec, pages)
        self.t0 = self.pages[0]["t"] - SPEED_LEAD_S * 1000
        self.t1 = min(rec.end, float(self.pages[-1]["stop_t"]) + SPEED_HOLD_S * 1000)
        self.count = max(1, int(round((self.t1 - self.t0) / 1000 * self.fps)))
        self.agrees = readme_agrees(self.pages)
        self.sub = computer_text(rec)
        w, h = rec.size
        # (a copy of the stand-in's window: the rows above its page - its title and band - cut off, as the render of
        # a recording cuts them)
        self.top = min(max(0, int(rec.meta.get("crop_top") or 0)), h // 3)
        h -= self.top
        x0, y0, x1, y1 = SPEED_BOX
        k = min((x1 - x0) / w, (y1 - y0) / h)
        self.box = (x0, y0, x0 + w * k, y0 + h * k)
        self._pictures: dict[str, Picture] = {}

    def __len__(self) -> int:
        return self.count

    @property
    def seconds(self) -> float:
        return self.count / self.fps

    def picture(self, name: str) -> Picture:
        pic = self._pictures.get(name)
        if pic is None:
            if len(self._pictures) > 8:
                self._pictures.clear()
            image = self.rec.picture(name)
            if self.top:
                image = image.crop((0, self.top, image.width, image.height))
            pic = self._pictures[name] = Picture(image)
        return pic

    def facts(self) -> dict[str, Any]:
        return {"seconds": round(self.seconds, 2), "frames": self.count,
                "pages": [{k: p.get(k) for k in ("first_s", "page_s", "bubbles")} for p in self.pages],
                "readme_first_agrees": self.agrees[0], "readme_page_agrees": self.agrees[1], "caption": self.sub}

    def real(self, i: int) -> float:
        """The recording's moment frame *i* shows (ms since the epoch): one frame is 1/fps s of it, nothing faster."""
        return self.t0 + i * 1000.0 / self.fps

    def draw(self, c: Canvas, i: int) -> None:
        """Frame *i* of the speed onto *c*."""
        real = self.real(i)
        x0, y0, x1, y1 = self.box
        quad = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
        c.shadow(quad, 0.5)
        c.warp(self.picture(self.rec.at(real)), quad)
        c.poly(quad, (96, 102, 114), width=1.5)
        c.text(TITLE_AT, SAID["speed"].text, TITLE_SIZE, bold=True)
        c.text(SUB_AT, self.sub, SUB_SIZE, colour=O_DIM)
        k = max([j for j, p in enumerate(self.pages) if p["t"] <= real] or [-1])
        page = self.pages[max(0, k)]
        # the clock, from the turn: running to the last bubble, then stopped there
        if k < 0 or real < page["zero_t"]:
            value, colour = 0.0, O_DIM
        elif real < page["stop_t"]:
            value, colour = (real - page["zero_t"]) / 1000, O_KEY
        else:
            value, colour = page["page_s"], SPEED_GREEN
        cx, cy = x1 - 150, y1 - 86
        c.round_box((cx, cy, cx + 138, cy + 74), 10, (14, 16, 20), outline=colour, width=2, alpha=0.94)
        c.text((cx + 16, cy + 6), f"{value:.1f} s", 34, bold=True, colour=colour)
        c.text((cx + 16, cy + 50), SAID["speed_clock"].text, 12, colour=O_DIM)
        # the moments at the right, lit as they happen
        turned = k >= 0
        firsted = turned and page.get("first_t") is not None and real >= float(page["first_t"])
        stopped = turned and real >= float(page["stop_t"])
        width = OPENING_SIZE[0] - SPEED_X - 30
        two = "_two" if two_pages(page) else ""
        rows = [(SAID["speed_key"].text, SAID["speed_key_note"].text, O_KEY, turned, ""),
                (f"{page['first_s']:.1f} s" if firsted else "–", SAID["speed_first"].text, O_SHOT, firsted,
                 SAID[f"speed_first_readme{two}"].text if self.agrees[0] else ""),
                (f"{page['page_s']:.1f} s" if stopped else "–",
                 SAID[f"speed_page{two}"].text.replace("{bubbles}", str(page.get("bubbles") or 0)), SPEED_GREEN,
                 stopped, SAID[f"speed_page_readme{two}"].text if self.agrees[1] else "")]
        y = 176.0
        pressed = (real - page["t"]) / 600.0 if turned else -1.0
        if 0 <= pressed < 1:  # the key pressed: a ring beside its row
            c.circle((SPEED_X - 18, y + 20), lerp(4.0, 15.0, pressed), O_KEY, width=2.5, alpha=1.0 - pressed)
        for big, note, colour, lit, readme in rows:
            c.text((SPEED_X, y), big, 30, bold=True, colour=colour if lit else O_FAINT)
            y += 44
            for line in wrap(note, font(18), width):
                c.text((SPEED_X, y), line, 18, colour=O_INK if lit else O_FAINT)
                y += 26
            if readme:
                c.text((SPEED_X, y + 2), readme, 15, colour=O_DIM if lit else O_FAINT)
                y += 22
            y += 28
        note = SAID["speed_note"].text.replace("{turns}", turns_said(len(self.pages)))
        for line in wrap(note, font(15), width):
            c.text((SPEED_X, y + 6), line, 15, colour=O_DIM)
            y += 22
        if len(self.pages) > 1:
            c.text((SPEED_X, y + 18), f"Turn {max(1, k + 1)} of {len(self.pages)}", 15, colour=O_DIM)
        shown = self.cpu_shown(real)
        if shown > 0:  # (once the last page is finished, to the end of the part)
            c.text((SPEED_X, y + 18 + SPEED_CPU_DOWN), SAID["speed_cpu"].text, 18, colour=O_INK, alpha=shown)

    def cpu_shown(self, real: float) -> float:
        """How far the CPU's line has come up at the recording's moment *real* (0 until the last page is finished)."""
        stop = float(self.pages[-1]["stop_t"])
        return ease(ramp(real, stop, stop + SPEED_CPU_IN_S * 1000))


NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def turns_said(n: int) -> str:
    """"One page turn", "Two page turns"...: the speed's note's ``{turns}``."""
    word = NUMBER_WORDS.get(n, str(n))
    return f"{word[:1].upper()}{word[1:]} page turn{'' if n == 1 else 's'}"
SAMPLE_SPEED_PAGES = ((5600.0, 7), (6100.0, 9))  # the made-up speed's pages (ms from the turn to the last bubble)


def sample_speed(folder: Path) -> Path:
    """A made-up recording for the speed (`made_up`: drawn frames, no page, no window), two pages turned, at about
    TASlation's window's shape; into the scratch *folder*."""
    return made_up(Path(folder) / "opening_speed_made_up.zip", "Made-up frames", SAMPLE_SPEED_PAGES, pauses=1000.0,
                   size=(930, 645), fps=15.0, seed=3)


def still_moments(opening: Opening) -> list[float]:
    """Six moments that show the opening's parts (seconds): the viewer, the steps, the layers apart, the erase before
    and after, and the speed (or the lettered layer forward, without one)."""
    spans = opening.spans
    steps, layers = spans["steps"][0], spans["layers"][0]
    erase = layers + NAMED[1][0]
    out = [spans["viewer"][0] + 1.2, steps + 4.6, spans["inside"][1] - 0.1, erase + 0.5, erase + 1.2]
    if opening.speed is not None:
        page = opening.speed.pages[0]
        out.append(OPENING_SECONDS + (float(page["first_t"] or page["stop_t"]) - opening.speed.t0) / 1000 + 0.8)
    else:
        out.append(layers + NAMED[3][0] + 0.9)
    if opening.end is not None:  # (and the end card, all its lines up)
        out.append(opening.end_from / opening.fps + END_CARD_S * 0.7)
    return [round(s, 2) for s in out]


def speed_problems(pages: int = SPEED_PAGES) -> list[str]:
    """Every fixed text of the speed that would not fit (none, as it should be)."""
    problems = []
    width = OPENING_SIZE[0] - SPEED_X - 30
    for key in ("speed_key_note", "speed_first", "speed_page", "speed_page_two"):
        text = SAID[key].text.replace("{bubbles}", "88")
        if len(wrap(text, font(18), width)) > 2:
            problems.append(f"{key} takes too many lines")
    for key in ("speed_first_readme", "speed_page_readme", "speed_first_readme_two", "speed_page_readme_two"):
        if text_width(SAID[key].text, font(15)) > width:
            problems.append(f"{key} is too wide")
    if text_width(SAID["speed_cpu"].text, font(18)) > width:
        problems.append("the CPU's line is too wide")
    sub = SAID["speed_sub"].text.replace("{computer}", "GeForce RTX 4090 Laptop GPU (16 GB)")
    if TITLE_AT[0] + text_width(sub, font(SUB_SIZE)) > OPENING_SIZE[0] - 40:
        problems.append("the speed's caption is too wide for a long GPU name")
    return problems


def with_opening(opening: Opening, frames: Iterable[Image.Image], count: int) -> tuple[Iterator[Image.Image], int]:
    """*opening*'s frames, then *frames* (*count* of them, of the opening's size): what a writer (`write_mp4`) is
    given, and how many there are in all."""
    import itertools

    return itertools.chain(opening.frames(), frames), len(opening) + int(count)


def write_opening(opening: Opening, out: Path) -> dict[str, Any]:
    """The opening alone into the MP4 *out*; what was made."""
    report = {"opening": opening.summary()}
    report["result"] = write_mp4(opening.frames(), Path(out), opening.size, opening.fps, len(opening),
                                 bitrate=OPENING_BITRATE)
    report["result"]["path"] = str(out)
    report["result"]["megabytes"] = round(Path(out).stat().st_size / 2 ** 20, 2)
    return report


def opening_command(args: argparse.Namespace) -> dict[str, Any]:
    """`opening`: the opening alone into *args.out* (made-up pictures with *--sample*), its stills where asked."""
    out = check_video_path(args.out)
    if out.suffix.lower() != ".mp4":
        raise SystemExit("the opening is an MP4: --out NAME.mp4")
    if args.news and not args.end_card:
        raise SystemExit("--news is a line of the end card: give --end-card too")
    stills = check_scratch_path(args.stills) if args.stills else None
    assets = sample_opening_assets() if args.sample else load_opening_assets(args.assets)
    with tempfile.TemporaryDirectory(prefix="opening-") as tmp:
        path = args.speed
        if path is None and args.sample and not args.no_speed:
            path = sample_speed(Path(tmp))
        rec = Recording(path) if path is not None and not args.no_speed else None
        try:
            opening = Opening(assets, args.size, args.fps, rec, end_card=args.end_card, news=args.news or "")
            out.parent.mkdir(parents=True, exist_ok=True)
            report = write_opening(opening, out)
            if stills is not None:
                report["stills"] = opening_stills(opening, stills, still_moments(opening))
        finally:
            if rec is not None:
                rec.close()
    seconds = report["opening"]["seconds"] - (END_CARD_S if args.end_card else 0.0)
    if report["result"]["megabytes"] > 8:
        report["size_note"] = "over 8 MB"
    if rec is not None and not 25 <= seconds <= 36:
        report["length_note"] = f"{seconds:.1f} s before the end card: aimed at about 30 s"
    return report


def opening_stills(opening: Opening, folder: Path, seconds: Sequence[float]) -> list[str]:
    """Frames at *seconds* as PNG files in *folder* (to look at; a scratch folder: those of real assets show the sample
    pages)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for s in seconds:
        i = min(len(opening) - 1, max(0, int(round(s * opening.fps))))
        path = folder / f"opening_{s:05.2f}s.png"
        opening.frame(i).save(path)
        out.append(str(path))
    return out


def intro_tool() -> Any:
    """`tools/intro_video.py`, whose record (its stand-in viewer, its guard, its pictures) the opening's assets are
    recorded with (imported here: it imports this tool)."""
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    import intro_video

    return intro_video


def page_box(capture: Image.Image, ground: Sequence[int] = GROUND_RGB) -> tuple[int, int, int, int]:
    """Where the page is on a capture of the stand-in (its client area: the page on the dark *ground*): the rows and
    columns that are not of the ground; the whole capture where none is found."""
    a = np.asarray(capture.convert("RGB"), np.int16)
    off = np.abs(a - np.asarray(ground, np.int16)).max(axis=2) > 40
    cols, rows = np.flatnonzero(off.mean(axis=0) > 0.02), np.flatnonzero(off.mean(axis=1) > 0.02)
    if len(cols) < 2 or len(rows) < 2:
        return (0, 0, capture.width, capture.height)
    return (int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1)


def erased_page(pipeline: Any, page: Image.Image, regions: Sequence[Any]) -> np.ndarray:
    """*page* with *regions* erased in their order as the window's render erases them (the paper fill, and LaMa on
    the art when the settings have it), the regions erased as copies (nothing of them changes): the pipeline's own
    `erase_page` where the package has one, else its erase of one region (`_erased_record`, keyed by `erase_key` on
    the page before any erase, as the render keys it) region after region, as that method did."""
    import copy

    if hasattr(pipeline, "erase_page"):
        return pipeline.erase_page(page, regions)[0]
    out = np.array(page.convert("RGB"), dtype=np.uint8, copy=True)
    keys = [pipeline.erase_key(out, r) for r in regions]
    for region, key in zip(regions, keys):
        pipeline._erased_record(out, copy.copy(region), key)
    return out


# ---------------------------------------------------------------------------------------------------- the feature run
# After the opening, the features one after another, FEATURE_S each unless a beat says otherwise (`FEATURES`: data,
# in the order of the README's Features list for what the opening has not shown, then what the list does not name; a
# new day's feature goes where its weight puts it), then an end card. A beat is a picture composed for the frame in
# the opening's style: close cuts of the real window (a bubble, a region with its frame, a part of a dialog) placed
# and sized for it, with arrows, labels and rings, or a drawing. Each cut runs in real time through its moments
# (before, the action, after); a wait between them is cut, never shown faster, and nothing says or suggests how long
# the program took. In a beat of tiles, every tile is on the screen from the beat's start, dimmed with its label, each
# one's picture before held until its action begins - its turn: the first TILE_FIRST_S into the beat, each next one
# TILE_STAGGER_S later, left to right, the top row first, its frame and label flashing (`turn_colour`) - and its picture
# after held from its last moment to the beat's end; the last BEAT_STILL_S of every beat is still.
FEATURE_S = 2.0
FEATURES_END_S = 3.5
SLIDE_S = 0.15  # a beat slides in over the one before in this long (part of its own seconds)
TILE_FIRST_S = 0.35  # a beat's first tile begins its action this far into the beat (the slide in over, a moment to
# see the tiles as they are)
TILE_STAGGER_S = 0.3  # ... each next tile this much later
TILE_ACT_S = 1.65  # a tile's moments take this long in all (`tile_cuts`): the picture before a moment, the action at
# its own pace, the picture after
BEAT_STILL_S = 0.5  # the last part of every beat, where nothing moves
FEATURES_BITRATE = 2_500_000  # bits a second: about 13 MB for the whole video (--bitrate another: a smaller file, for a
# page that takes videos up to a size, the same frames)
FEATURES_BITRATES = (0.5, 8.0)  # --bitrate, in Mbit/s, within these
FEATURES_END_ROWS = ("end_name", "end_version", "end_idea", "end_free_plain", "end_address")
HEADLINE_SIZE = 40
SUB_LINE_SIZE = 19
MAX_ZOOM = 1.6  # a cut is never shown larger than this (a picture of the screen grows soft)
O_CARD = (25, 28, 35)  # a tile's ground
O_EDGE = (62, 68, 80)
O_NO = (232, 86, 86)  # a thing barred: its ring and stroke
O_FENCE = (120, 190, 140)  # your computer's fence
MARK = O_KEY  # a tile's arrows and rings
@dataclass(frozen=True)
class Tile:
    """A part of a beat: what it shows (*kind*: a cut `tile_cuts` knows, or a thing barred's icon in NOT_ICONS), its
    label under it (or beside it), a small note under that (or none) and its width against the others' in a row."""

    kind: str
    label: Said
    note: Said | None = None
    weight: float = 1.0


@dataclass(frozen=True)
class Feature:
    """A beat of the feature run: its headline, the entry of the README's Features list it follows (its bold name; None
    where the list does not name it), how it is laid out ("not_done", "background", "erase", "drawn", "compare",
    "light": drawn each in a way of its own; "row", "grid": its tiles side by side, or two by two), its tiles, the line
    under its headline (or none) and how long it takes (the light beat's: its take's, `light_plan`); for a beat the run
    leaves out unless asked (`OPTIONAL_FEATURES`), the beat it goes before."""

    id: str
    headline: Said
    place: str | None
    layout: str
    tiles: tuple[Tile, ...] = ()
    sub: Said | None = None
    seconds: float = FEATURE_S
    before: str | None = None


LOCAL = ("**Fully local**: the reading and the translating happen on this computer, and no page and no translation is "
         "sent outside.")
NOT_DONE = "TASlation has none of these:"
NOT_ICONS = {"outside": "☁", "saving": "\U0001F4BE", "operating": "\U0001F5B1", "protection": "\U0001F513",
             "commercial": "\U0001F4B0"}  # a cloud, a floppy disk, a mouse, an open lock, a bag of money
EDITING = "Tools for editing a translation"
MOVE_RESIZE = "Like shapes in office software, a region is moved by dragging and resized with its corner handles"
READER = ("In Reader mode, put the pointer on a translation and that bubble alone shows the original, while the pane "
          "beside the page shows the original and the translation, to copy or to ask for again.")
ADD_REGION = "While editing, a rectangle dragged on the page's empty ground adds a text area in the same way."
FEATURES: tuple[Feature, ...] = (
    # (the README's "What it does not do" stands under its Features list; the beat goes where "Fully local" is, the
    # first of the entries it speaks of)
    Feature("not_done", Said("What it does not do", follows=cites(README, "## What it does not do")), "Fully local",
            "not_done", seconds=3.0,
            tiles=(Tile("outside", Said("sending pages outside", follows=cites(README, LOCAL))),
                   Tile("saving", Said("saving page images", follows=cites(README, NOT_DONE, "* saving page images"))),
                   Tile("operating", Said("operating the viewer by itself",
                                          follows=cites(README, NOT_DONE, "* operating the viewer by itself"))),
                   Tile("protection", Said("getting round capture protection",
                                           follows=cites(README, NOT_DONE, "* getting round capture protection"))),
                   Tile("commercial", Said("commercial use", follows=cites(LEGAL, "use of TASlation is limited to "
                                                                                  "non-commercial use"))))),
    Feature("regions", Said("Easy region editing", follows=cites(README, "a drag moves or resizes it", "add regions")),
            EDITING, "row", seconds=3.5,
            tiles=(Tile("move", Said("Move", follows=cites(MANUAL, MOVE_RESIZE))),
                   Tile("resize", Said("Resize", follows=cites(MANUAL, MOVE_RESIZE))),
                   Tile("add", Said("Add", follows=cites(MANUAL, ADD_REGION))))),
    Feature("editing", Said("Rich translation editing",
                            follows=cites(README, "rewrite a translation; choose its font, bold and italic; choose how "
                                                  "lettering drawn on the picture is erased and the effects of its new "
                                                  "lettering; keep a list of names and terms (the series dictionary); "
                                                  "find and replace.")),
            EDITING, "grid", seconds=4.0,
            tiles=(Tile("rewrite", Said("Rewrite", follows=cites(README, "rewrite a translation"))),
                   Tile("font", Said("Font and emphasis", follows=cites(README, "choose its font, bold and italic"))),
                   Tile("names", Said("Names and terms",
                                      follows=cites(README, "keep a list of names and terms (the series dictionary)"))),
                   Tile("find", Said("Find and replace", follows=cites(README, "find and replace."))))),
    Feature("more", Said("And more", own=OWNER), None, "row", seconds=3.5,
            tiles=(Tile("original", weight=1.4,  # (the bubble and the pane beside the page: wider than the other)
                        label=Said("See the original", follows=cites(README, READER))),
                   Tile("reader", Said("Reader mode: every click to the viewer",
                                       follows=cites(README, "Check \"Reader mode\" in the left pane and every click "
                                                             "and the wheel go to the viewer as well."))))),
)
TILE_SCENES = {"move": "move", "resize": "resize", "add": "add_region", "rewrite": "edit", "font": "font",
               "names": "sheet", "find": "find_replace", "original": "original", "reader": "reader"}  # the scene of
# the features recording each tile is cut from

# Beats whose pictures come from a recording of their own (`features-record --beat ID`), put in the run with
# `features --with ID=RECORDING` (the run leaves them out without one) before the beat they name, or shown alone with
# `features --only` (each with its headline, then the end card).
BACKGROUND = ("**Background translation**: a page you turn past before its translation is finished goes on being read "
              "and translated in the background")
# The drawn beat (`features-record --beat drawn`): a word drawn into the picture of a sample page, outside any bubble,
# framed with a rectangle on the page's empty ground (a region added, which the program reads, translates as a sound
# effect - the word is a sound word of its list - and letters itself), erased with the drawing drawn again ("Redraw
# the picture"), its translation rewritten in the region editor and lettered with an effect chosen to look like the
# original (a preset, then Adjust..., then Bold), saved and seen in Reader mode; then the page before and after, one
# above the other (`drawn_plan`).
DRAWN_S = 24.5  # the beat's seconds (`DRAWN_SHOW` and the before and after after them; `features_problems` checks)
DRAWN_MANUAL = ("**Lettering drawn on the picture**: for lettering drawn into the art, such as a sound effect or a "
                "sign")
DRAWN_README = "choose how lettering drawn on the picture is erased and the effects of its new lettering"
REDRAW = "\"Redraw the picture\" (the drawing is drawn again where the lettering was"
SAVED = "a change shows in the lettering over the viewer a moment later; \"Save\" keeps it"
SOUND_RECT = ("A rectangle you drew with no kind set is translated as a sound effect too when its text is a sound word "
              "of that list")
# The compare beat (`features-record --beat compare`): a line of a sample page whose Japanese leaves out who does what
# it says and whose translation the program gave with the wrong person, its region editor opened with a double click,
# Compare pressed (the model asked for the line once with each subject, the translations listed under the Subject
# row), the row of the right subject clicked (its translation in the box, the Subject list set to it), the page
# following, saved and seen in Reader mode; then the line before and after, side by side (`compare_plan`).
COMPARE_S = 20.5  # the beat's seconds (`COMPARE_SHOW` and the before and after after them; `features_problems` checks)
SUBJECT_MANUAL = ("is for a line whose Japanese leaves out who does what it says and whose translation got the person "
                  "wrong")
COMPARE_MANUAL = ("**Compare**, beside the subject's list, has the model translate the line once with each subject (all "
                  "seven) and lists the translations under it")
PICK_MANUAL = ("Click the row that fits the picture: its translation goes into the box as an answer to \"Ask again\" "
               "does, and the subject becomes the row's.")
OPEN_MANUAL = "a double click on its box opens the region editor beside it"
# The light beat ("Lightweight", owner 2026-12-14; `features-record --beat light` and `--beat light-cpu`): first a
# card of the takes' own figures - the first bubble and the screen's pages with a GPU and on the processor alone, the
# most card memory TASlation's own processes used (`light_card_of`) -, then as their proof the GPU take's turns in
# Reader mode in real time with a stopwatch from each turn (`light_plan`): one page turn; three fast turns to the page
# in front; two turns back to the pages passed, translated meanwhile in the background. Its length is the take's.
MODEST = "**Runs on a modest computer**: an NVIDIA GPU with 6 GB of memory is enough."
OPTIONAL_FEATURES: tuple[Feature, ...] = (
    Feature("background", Said("Background translation", follows=cites(README, "**Background translation**")),
            "Background translation", "background", seconds=5.5,
            sub=Said("A page you turn past goes on being translated in the background.",
                     follows=cites(README, BACKGROUND)),
            tiles=(Tile("turning", Said("You keep turning pages.", follows=TURN_IN_VIEWER)),
                   Tile("on_show", Said("The page on show is translated first.",
                                        follows=cites(MANUAL, "so that turning a page, and the page you are on, come "
                                                              "first"))),
                   Tile("behind", Said("The pages you turned past go on being read and translated.",
                                       follows=cites(README, BACKGROUND)),
                        note=Said("the right pane",
                                  follows=cites(README, "The right pane shows how far the pages have come."))),
                   Tile("back", Said("Turn back: the translation is there.",
                                     follows=cites(README, "When you turn back to it, the translation is there.")))),
            before="not_done"),
    Feature("drawn", Said("Lettering drawn on the picture", follows=cites(MANUAL, DRAWN_MANUAL)), EDITING, "drawn",
            seconds=DRAWN_S,
            sub=Said("Choose how it is erased and the effects of its new lettering.",
                     follows=cites(README, DRAWN_README)),
            tiles=(Tile("frame", Said("Frame the drawn word: translated as a sound effect",
                                      follows=cites(MANUAL, ADD_REGION, SOUND_RECT))),
                   Tile("erase", Said("Erase: the drawing drawn again", follows=cites(MANUAL, REDRAW))),
                   Tile("type", Said("Rewrite the translation", follows=cites(README, "rewrite a translation"))),
                   Tile("effects", Said("Lettered with an effect like the original", own=LABEL)),
                   Tile("save", Said("Saved: lettered over the viewer", follows=cites(MANUAL, SAVED)))),
            before="editing"),
    Feature("compare", Said("A line with no subject: compare all seven",
                            follows=cites(MANUAL, SUBJECT_MANUAL, COMPARE_MANUAL)), EDITING, "compare",
            seconds=COMPARE_S,
            sub=Said("Its translation got the person wrong? Pick the one that fits the picture.",
                     follows=cites(MANUAL, SUBJECT_MANUAL, PICK_MANUAL)),
            tiles=(Tile("line", Said("A line whose translation got the person wrong",
                                     follows=cites(MANUAL, SUBJECT_MANUAL))),
                   Tile("open", Said("A double click opens its region editor", follows=cites(MANUAL, OPEN_MANUAL))),
                   Tile("compare", Said("Compare: the line translated with each subject",
                                        follows=cites(MANUAL, COMPARE_MANUAL))),
                   Tile("pick", Said("Click the row that fits the picture", follows=cites(MANUAL, PICK_MANUAL))),
                   Tile("save", Said("Saved: lettered over the viewer",
                                     follows=cites(MANUAL, SAVED, "Nothing is kept until \"Save\".")))),
            before="editing"),
    # (its line under the headline is `light_plan`'s, SAID's light_sub - speed_sub_made_up for made-up takes -; its
    # seconds are its takes' too)
    Feature("light", Said("Lightweight", follows=cites(README, MODEST),
                          own=OWNER + " (the beat's title, for the README's entry it follows)"),
            "Runs on a modest computer", "light", seconds=0.0, sub=None, before="more"),
)
BEHIND_PARTS = ("turning", "on_show", "behind", "back")  # the background beat's steps' parts, in the tiles' order
DRAWN_PARTS = ("frame", "erase", "type", "effects", "save")  # the drawn beat's steps' parts, in the tiles' order
COMPARE_PARTS = ("line", "open", "compare", "pick", "save")  # the compare beat's steps' parts, in the tiles' order

# The erase, close: the run's first beat whenever the video has the opening's assets (`features --assets`, or
# `--sample`) and they hold lettering on the drawing - what the opening's ERASE layer shows small, large enough to
# see the drawing go on where the lettering was. Its pictures are the assets' own (the page as TASlation captured it,
# the page erased as the render erased it, the page lettered): one cut of them close round the lettering on the
# drawing (`erase_close`: the render's own judgement, `OpeningAssets.art`), shown in three states one after another
# in one place - the page as the viewer shows it, erased with the drawing filled in, the translation lettered on it -
# each coming in over the one before at its turn (ERASE_AT), when its step at the right is lit.
ERASE_README = ("Lettering is erased in two ways (a white bubble is filled with the colour of its paper; under "
                "lettering on the drawing, the inpainting model LaMa fills the drawing in).")
ERASE_BEAT = Feature(
    "erase", Said("Lettering erased, the drawing filled in", follows=cites(README, ERASE_README)),
    "Accurate translation", "erase", seconds=4.6,
    sub=Said("Under lettering on the drawing, the inpainting model LaMa fills the drawing in.",
             follows=cites(README, "under lettering on the drawing, the inpainting model LaMa fills the drawing in")),
    tiles=(Tile("viewer", Said("The page as your viewer shows it", own=LABEL)),
           Tile("erased", Said("The lettering erased, the drawing filled in by LaMa",
                               follows=cites(README, ERASE_README))),
           Tile("lettered", Said("The translation lettered on it", own=LABEL))))
ERASE_STATES = ("viewer", "erased", "lettered")  # the beat's states in the tiles' order: the assets' screenshot,
# erased and lettered pictures
ERASE_AT = (0.2, 1.45, 3.0)  # each state's turn (seconds into the beat): its step lit, its picture coming in over the
# one before (the first one's on show from the beat's start)
ERASE_FADE_S = 0.3  # ... in this long
ERASE_SLOT = (48.0, 132.0, 812.0, 652.0)  # the close cut fills this (its box is made of its shape)
ERASE_STEPS_GAP, ERASE_STEPS_Y = 44.0, 210.0  # the steps: this far right of the picture, from this high
ERASE_PAD = (28.0, 0.04)  # the cut shows this many pixels and this much of the lettering's larger side round it at
# least (where its page leaves room)
ERASE_JOIN_ZOOM = 1.25  # regions on the drawing of one page are shown together while the cut stays this much larger
# than the screen (a close cut: the opening shows the page smaller than the screen)
ERASE_DRAWN_DIFF, ERASE_DRAWN_JOIN = 40, 7  # the lettered picture's lettering: where it differs from the erased one by
# more than this (0-255, its largest colour), its glyphs joined into words over this many pixels
PANEL_DARK, PANEL_LINE, PANEL_THICK = 96, 0.95, 10  # a panel's frame round the lettering (`panel_round`): a line this
# dark (0-255) along this share of the lettering's side, at most this many pixels thick, ...
PANEL_LIGHT, PANEL_GUTTER, PANEL_SOFT = 200, 0.8, 3  # ... with the gutter outside it: this light along this share of
# that side, within this many pixels (the line's soft edge in a picture of the screen)
ERASE_COLOURS = (O_SHOT, O_GREEN, O_KEY)  # the states' (the screenshot's way, the ERASE layer's, the LETTER layer's)


def features_of(asked: Sequence[str] = (), left_out: Sequence[str] = (), erase: bool = False,
                only: bool = False) -> list[Feature]:
    """The run's beats: `FEATURES`, with each beat of `OPTIONAL_FEATURES` that *asked* names before the one it goes
    before (none unless asked), and without the tiles of the kinds *left_out* names; with *erase*, the erase beat
    (`ERASE_BEAT`) first. With *only*, the beats *asked* names alone (in `OPTIONAL_FEATURES`' order), nothing else."""
    optional = {f.id: f for f in OPTIONAL_FEATURES}
    unknown = [a for a in asked if a not in optional]
    if unknown:
        raise SystemExit(f"no beat {', '.join(unknown)} to add (there are: {', '.join(optional)})")
    if only:
        if not asked:
            raise SystemExit("--only shows the beats --with names: name one (--with drawn=RECORDING)")
        return [f for f in OPTIONAL_FEATURES if f.id in asked]
    out = list(FEATURES)
    for f in OPTIONAL_FEATURES:
        if f.id in asked:
            at = next((k for k, g in enumerate(out) if g.id == f.before), len(out))
            out.insert(at, f)
    if erase:
        out.insert(0, ERASE_BEAT)
    if left_out:
        out = [replace(f, tiles=tuple(t for t in f.tiles if t.kind not in left_out)) for f in out]
    return out


@dataclass(frozen=True)
class EraseClose:
    """The erase beat's cut of the assets' layers' pictures (their pixels): the box it shows (*box*, of the slot's
    shape), the lettering on the drawing in it (*lettering*: its regions' boxes together), the page it is kept on
    (*within*: of a spread, the page that holds the lettering) and the translation the render lettered there (*drawn*:
    its box, which may be set wider than the lines it stands for, and over the page's edge; None where none is
    seen) and the panel that holds it (*panel*: `panel_round`, its frame line in it; the page's side where it has
    none)."""

    box: tuple[float, float, float, float]
    lettering: tuple[float, float, float, float]
    within: tuple[float, float, float, float]
    drawn: tuple[float, float, float, float] | None = None
    panel: tuple[float, float, float, float] | None = None  # the panel round the lettering, its frame line and all


def lettering_drawn(assets: OpeningAssets, box: Sequence[float]) -> tuple[float, float, float, float] | None:
    """The box of the translation the render lettered for the region *box*: where the lettered picture differs from
    the erased one (ERASE_DRAWN_DIFF), its glyphs joined into words (ERASE_DRAWN_JOIN), the words that touch *box*,
    kept within the region's larger side round it (a neighbour's lettering never pulls it far). None where nothing
    lettered touches it or the pictures differ in size."""
    import cv2

    a = np.asarray(assets.lettered.convert("RGB"), np.int16)
    b = np.asarray(assets.erased.convert("RGB"), np.int16)
    if a.shape != b.shape:
        return None
    h, w = a.shape[:2]
    mask = (np.abs(a - b).max(axis=2) > ERASE_DRAWN_DIFF).astype(np.uint8)
    mask = cv2.dilate(mask, np.ones((ERASE_DRAWN_JOIN, ERASE_DRAWN_JOIN), np.uint8))
    _n, labels, stats, _c = cv2.connectedComponentsWithStats(mask, connectivity=8)
    x0, y0 = max(0, int(math.floor(box[0]))), max(0, int(math.floor(box[1])))
    x1, y1 = min(w, int(math.ceil(box[2]))), min(h, int(math.ceil(box[3])))
    if x1 <= x0 or y1 <= y0:
        return None
    touched = [int(i) for i in np.unique(labels[y0:y1, x0:x1]) if i]
    if not touched:
        return None
    near = grown(box, max(box[2] - box[0], box[3] - box[1]))
    words = []
    for i in touched:
        x, y, ww, hh = (int(v) for v in stats[i, :4])
        words.append((max(float(x), near[0]), max(float(y), near[1]),
                      min(float(x + ww), near[2]), min(float(y + hh), near[3])))
    return union(*words)


def panel_round(picture: Image.Image, box: Sequence[float], within: Sequence[float]
                ) -> tuple[float, float, float, float]:
    """The panel of *picture* that holds *box* (its pixels), its frame line in it: on each side, the first line out
    from *box* within *within* that is dark (PANEL_DARK) along PANEL_LINE of *box*'s side, at most PANEL_THICK thick,
    with the gutter's light (PANEL_LIGHT) along PANEL_GUTTER of it within PANEL_SOFT pixels outside (or *within*'s
    edge), the line's soft edge before the gutter in the panel; *within*'s side where there is none (a panel drawn to
    the page's edge, a frame broken there)."""
    g = np.asarray(picture.convert("L"), np.int16)
    h, w = g.shape
    lo_x, lo_y = max(0, int(math.floor(within[0]))), max(0, int(math.floor(within[1])))
    hi_x, hi_y = min(w, int(math.ceil(within[2]))), min(h, int(math.ceil(within[3])))
    x0, y0 = min(max(int(math.floor(box[0])), lo_x), hi_x), min(max(int(math.floor(box[1])), lo_y), hi_y)
    x1, y1 = max(min(int(math.ceil(box[2])), hi_x), x0), max(min(int(math.ceil(box[3])), hi_y), y0)
    whole = (float(lo_x), float(lo_y), float(hi_x), float(hi_y))
    if x1 <= x0 or y1 <= y0:
        return whole

    def side(line: Callable[[int], Any], start: int, stop: int, step: int, lo: int, hi: int) -> int | None:
        """The outer pixel of the frame line met going from *start* towards *stop* (*line*(i): the pixels along
        *box*'s side at i; *lo*, *hi*: the bounds of i), None where none."""
        steps = list(range(start, stop, step))
        dark = [float(np.mean(line(i) < PANEL_DARK)) >= PANEL_LINE for i in steps]
        k = 0
        while k < len(steps):
            if not dark[k]:
                k += 1
                continue
            run = k
            while run < len(steps) and dark[run]:
                run += 1
            outer = steps[run - 1]  # (the line's last dark pixel outward)
            if run - k <= PANEL_THICK:
                for soft in range(PANEL_SOFT + 1):
                    after = outer + (soft + 1) * step
                    if not lo <= after < hi or float(np.mean(line(after) > PANEL_LIGHT)) >= PANEL_GUTTER:
                        return outer + soft * step  # (the gutter: the line and its soft edge are the panel's)
            k = run
        return None

    left = side(lambda i: g[y0:y1, i], x0 - 1, lo_x - 1, -1, lo_x, hi_x)
    right = side(lambda i: g[y0:y1, i], x1, hi_x, 1, lo_x, hi_x)
    top = side(lambda i: g[i, x0:x1], y0 - 1, lo_y - 1, -1, lo_y, hi_y)
    bottom = side(lambda i: g[i, x0:x1], y1, hi_y, 1, lo_y, hi_y)
    return (whole[0] if left is None else float(left), whole[1] if top is None else float(top),
            whole[2] if right is None else float(right + 1), whole[3] if bottom is None else float(bottom + 1))


def erase_close(assets: OpeningAssets, slot: Sequence[float] = ERASE_SLOT) -> EraseClose | None:
    """Where the erase beat cuts the assets' pictures: round the largest region the render judged lettering on the
    drawing (`OpeningAssets.art`) with the translation lettered for it (`lettering_drawn`), joined by the other
    regions on the drawing of the same page, the nearest first, as long as all of them still fit the slot
    ERASE_JOIN_ZOOM times as large as the screen or larger; the cut of the *slot*'s shape (layout pixels), never larger
    than MAX_ZOOM, kept on that page (of a spread: the half the lettering is on) and in the panel round that region
    (`panel_round`; only the regions in that panel are joined) but where the translation is lettered over its edge -
    made smaller rather than show more of the next page or panel. None where no region is on the drawing (or the
    assets say nothing of it: recorded before 2.2.1)."""
    on = [tuple(float(v) for v in b) for b, art in zip(assets.found, assets.art) if art]
    if not on:
        return None
    w, h = assets.screenshot.size
    picture = (0.0, 0.0, float(w), float(h))
    pages = ([(0.0, 0.0, w / 2, float(h)), (w / 2, 0.0, float(w), float(h))] if w > h * 1.05
             else [picture])  # (a spread: its two pages side by side, alike)

    def page_of(b: Sequence[float]) -> tuple[float, float, float, float]:
        cx = (b[0] + b[2]) / 2
        return next((p for p in pages if p[0] <= cx <= p[2]), pages[-1])

    def area(b: Sequence[float]) -> float:
        return (b[2] - b[0]) * (b[3] - b[1])

    def gap(a: Sequence[float], b: Sequence[float]) -> float:
        return math.hypot(max(0.0, b[0] - a[2], a[0] - b[2]), max(0.0, b[1] - a[3], a[1] - b[3]))

    def fits(b: Sequence[float]) -> bool:  # (shown ERASE_JOIN_ZOOM times as large as seen, with the cut's pad round)
        g = grown(b, *ERASE_PAD)
        return (g[2] - g[0]) * ERASE_JOIN_ZOOM <= room[0] and (g[3] - g[1]) * ERASE_JOIN_ZOOM <= room[1]

    room = (slot[2] - slot[0], slot[3] - slot[1])
    first = max(on, key=area)
    within = page_of(first)
    drawn_of = {b: lettering_drawn(assets, b) for b in on if page_of(b) == within}
    group: tuple[float, float, float, float] = first  # type: ignore[assignment]
    drawn = drawn_of[first]
    shown = union(group, drawn)
    assert shown is not None
    panel = panel_round(assets.screenshot, first, within)

    def in_panel(b: Sequence[float]) -> bool:
        return panel[0] <= (b[0] + b[2]) / 2 <= panel[2] and panel[1] <= (b[1] + b[3]) / 2 <= panel[3]

    for b in sorted((b for b in drawn_of if b != first and in_panel(b)), key=lambda b: gap(first, b)):
        both = union(shown, b, drawn_of[b])
        assert both is not None
        if fits(both):
            group, drawn, shown = union(group, b), union(drawn, drawn_of[b]), both  # type: ignore[assignment]
    assert shown is not None
    bounds = panel  # (and past it where the translation is lettered over its edge, with half a pad round it there)
    if drawn is not None:
        d, m = drawn, ERASE_PAD[0] / 2
        bounds = (min(panel[0], d[0] - m) if d[0] < panel[0] else panel[0],
                  min(panel[1], d[1] - m) if d[1] < panel[1] else panel[1],
                  max(panel[2], d[2] + m) if d[2] > panel[2] else panel[2],
                  max(panel[3], d[3] + m) if d[3] > panel[3] else panel[3])
    bounds = (max(bounds[0], 0.0), max(bounds[1], 0.0), min(bounds[2], float(w)), min(bounds[3], float(h)))
    x0, y0, x1, y1 = shaped(grown(shown, *ERASE_PAD), room)
    k = max(min(1.0, (bounds[2] - bounds[0]) / (x1 - x0), (bounds[3] - bounds[1]) / (y1 - y0)),  # (on its page,)
            (shown[2] - shown[0]) / (x1 - x0), (shown[3] - shown[1]) / (y1 - y0),  # (never losing the lettering,)
            room[0] / MAX_ZOOM / (x1 - x0))  # (nor larger than MAX_ZOOM)
    cx, cy, hw, hh = (shown[0] + shown[2]) / 2, (shown[1] + shown[3]) / 2, k * (x1 - x0) / 2, k * (y1 - y0) / 2
    box = kept_in(kept_in((cx - hw, cy - hh, cx + hw, cy + hh), bounds), picture)
    return EraseClose(box, group, within, drawn, panel)


def filled(text: str) -> str:
    return text.replace("{languages}", str(code_languages()))


def readme_features(readme: str) -> list[str]:
    """The bold names of the README's Features list, in its order."""
    out, inside = [], False
    for line in readme.splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## Features"
            continue
        m = re.match(r"\*\s+\*\*(.+?)\*\*:", line) if inside else None
        if m:
            out.append(m.group(1))
    return out


# the pictures a beat is cut from
class WindowClips:
    """The pictures of a recording of the feature run (`features-record`; an `intro_video.ZipSource`: screen copies
    of the stand-in's window with TASlation's see-through layer and panes over it, all in the copy's pixels): a cut of
    them by time and a box, the tool's pointer, and what the scenes noted - their moments (``beats``), the boxes of
    dialogs' parts (``cuts``) and of regions (``regions``), and where the page is (``page``)."""

    def __init__(self, src: Any):
        self.src = src
        meta = src.meta
        self.beats: dict[str, dict[str, float]] = meta.get("beats") or {}
        self.cut_notes: list[dict[str, Any]] = meta.get("cuts") or []
        self.region_notes: list[dict[str, Any]] = meta.get("regions") or []
        self.scenes = {s["id"]: s for s in meta.get("scenes", []) if s.get("t0") is not None and not s.get("failed")}
        w, h = (meta.get("client") or [0, 0])[:2] or (0, 0)
        if not w or not h:
            first = src.frame_at(src.frames[0][0]) if getattr(src, "frames", None) else None
            w, h = src.image(first).size if first else (1, 1)
        self.size = (int(w), int(h))
        page = meta.get("page")
        self.page = tuple(float(v) for v in page) if page else None
        self._cuts: OrderedDict[Any, Image.Image] = OrderedDict()

    def has(self, scene: str) -> bool:
        return scene in self.scenes

    def moment(self, scene: str, name: str, part: float) -> float:
        """The moment *name* the scene noted (ms), else *part* of the way through the scene."""
        got = self.beats.get(scene, {}).get(name)
        if got is not None:
            return float(got)
        s = self.scenes.get(scene)
        if s is None:
            raise SystemExit(f"the recording has no scene {scene!r}")
        return float(s["t0"]) + part * (float(s["t1"]) - float(s["t0"]))

    def box(self, scene: str, what: str, last: bool = True) -> tuple[float, float, float, float] | None:
        """The box (the copy's pixels) of a part of a dialog or a region the scene noted as *what* (its last one, or
        its first)."""
        found = [n for n in self.cut_notes + self.region_notes if n.get("what") == what
                 and n.get("scene", scene) == scene]
        if not found:
            return None
        return tuple(float(v) for v in (found[-1] if last else found[0])["box"])  # type: ignore[return-value]

    def boxes_of(self, scene: str, what: str) -> list[tuple[float, float, float, float]]:
        """Every box (the copy's pixels) the scene noted as *what*, in the order noted."""
        return [tuple(float(v) for v in n["box"]) for n in self.cut_notes + self.region_notes  # type: ignore[misc]
                if n.get("what") == what and n.get("scene", scene) == scene]

    def need(self, scene: str, what: str, last: bool = True) -> tuple[float, float, float, float]:
        got = self.box(scene, what, last)
        if got is None:
            raise SystemExit(f"the recording's scene {scene!r} noted no {what!r}: record it again")
        return got

    def press_after(self, t: float) -> tuple[float, float]:
        """When the pointer was first pressed after *t* (ms), and when it was let go again."""
        down = next((float(p[0]) for p in self.src.pointer if p[0] >= t and p[3]), None)
        if down is None:
            raise SystemExit("the recording has no press of the pointer where a scene drags")
        up = next((float(p[0]) for p in self.src.pointer if p[0] > down and not p[3]), down + 1000.0)
        return down, up

    def page_box_at(self, _t: float) -> tuple[float, float, float, float] | None:
        """Where the page is (the copy's pixels; the stand-in's window never moves in a recording)."""
        return self.page  # type: ignore[return-value]

    def ground(self) -> tuple[float, float, float, float]:
        """The copy below the rows above the stand-in's page (``crop_top``: its title and band, never in a tile)."""
        top = min(max(0, int(self.src.meta.get("crop_top") or 0)), self.size[1] // 3)
        return (0.0, float(top), float(self.size[0]), float(self.size[1]))

    def page_picture(self) -> Image.Image:
        """The whole window at the page lettered: the frame at the moment the recording noted (``page`` of the
        scene ``page``), else its first scene's start; without the rows above the stand-in's page (``crop_top``)."""
        t = self.beats.get("page", {}).get("lettered")
        if t is None:
            starts = sorted(float(s["t0"]) for s in self.scenes.values())
            t = starts[0] if starts else self.src.frames[0][0]
        picture = self.picture(self.src.frame_at(float(t)))
        top = min(max(0, int(self.src.meta.get("crop_top") or 0)), picture.height // 3)  # (the stand-in's title and
        return picture.crop((0, top, picture.width, picture.height)) if top else picture  # band cut off)

    def where(self, t: float) -> tuple[str | None, tuple[float, float, float, float]]:
        """The picture shown at *t* and where it is (the copy's own pixels: from its top left)."""
        return self.src.frame_at(t), (0.0, 0.0, float(self.size[0]), float(self.size[1]))

    def picture(self, name: str) -> Image.Image:
        return self.src.image(name)

    def cut(self, t: float, box: Sequence[float], size: tuple[int, int]) -> Image.Image:
        """The part *box* (the copy's pixels) of the picture at *t*, *size* pixels large (the ground of a tile where it
        is off the picture)."""
        name, at = self.where(t)
        key = (name, tuple(round(v, 1) for v in box), size)
        got = self._cuts.get(key)
        if got is None:
            got = cut_of(self.picture(name) if name else None, [box[0] - at[0], box[1] - at[1], box[2] - at[0],
                                                                 box[3] - at[1]], size)
            self._cuts[key] = got
            while len(self._cuts) > 400:
                self._cuts.popitem(last=False)
        else:
            self._cuts.move_to_end(key)
        return got

    def pointer(self, t: float) -> tuple[float, float, bool] | None:
        p = self.src.pointer_at(t)
        return None if p is None else (float(p[0]), float(p[1]), bool(p[2]))

    def screen(self, t: float) -> tuple[float, float, float, float]:
        return self.where(t)[1]

    def close(self) -> None:
        self.src.close()


def cut_of(image: Image.Image | None, box: Sequence[float], size: tuple[int, int]) -> Image.Image:
    """*box* (pixels of *image*) at *size*: a picture of the screen made smaller smoothly or larger sharply; what lies
    off *image* is a tile's ground."""
    w, h = max(1, int(size[0])), max(1, int(size[1]))
    x0, y0, x1, y1 = (float(v) for v in box)
    if image is None or x1 <= x0 or y1 <= y0:
        return Image.new("RGB", (w, h), O_CARD)
    ix0, iy0, ix1, iy1 = math.floor(x0), math.floor(y0), math.ceil(x1), math.ceil(y1)
    part = Image.new("RGB", (ix1 - ix0, iy1 - iy0), O_CARD)
    part.paste(image.convert("RGB").crop((max(0, ix0), max(0, iy0), min(image.width, ix1), min(image.height, iy1))),
               (max(0, -ix0), max(0, -iy0)))
    k = w / max(1e-6, x1 - x0)
    return part.resize((w, h), Image.LANCZOS if k < 1 else Image.BICUBIC,
                       box=(x0 - ix0, y0 - iy0, x1 - ix0, y1 - iy0))


# the cuts of a tile
@dataclass
class Cut:
    """A cut of a clip: the box it shows (the copy's pixels), its moments - (ms where it begins, seconds it is shown)
    - a box it rings in its last moment (or none), whether the pointer is drawn over it, the box it is kept inside
    where it is made larger to fit its place (the page, for a cut of the page), how much larger than the screen it may
    be shown, and *delay*: the seconds into the beat its first moment begins (its first picture held until then; its
    last one is held after its moments, to the beat's end)."""

    clip: Any
    box: tuple[float, float, float, float]
    segments: tuple[tuple[float, float], ...]
    ring: tuple[float, float, float, float] | None = None
    pointer: bool = True
    within: tuple[float, float, float, float] | None = None
    zoom: float = MAX_ZOOM
    delay: float = 0.0

    def clock(self, u: float) -> float:
        """The clip's time (ms) *u* seconds into the beat."""
        at = self.delay
        if u < at:
            return self.segments[0][0]
        for start, seconds in self.segments:
            if u < at + seconds:
                return start + (u - at) * 1000.0
            at += seconds
        start, seconds = self.segments[-1]
        return start + seconds * 1000.0 - 1.0

    @property
    def seconds(self) -> float:
        """How long its moments take (its delay not counted)."""
        return sum(seconds for _start, seconds in self.segments)

    @property
    def ends(self) -> float:
        """Seconds into the beat where its moments end (its last picture held from then)."""
        return self.delay + self.seconds

    def last_from(self) -> float:
        """Seconds into the beat where its last moment begins."""
        return self.delay + sum(seconds for _start, seconds in self.segments[:-1])


def grown(box: Sequence[float], pad: float, more: float = 0.0) -> tuple[float, float, float, float]:
    """*box* grown by *pad* pixels and *more* of its larger side on every side."""
    x0, y0, x1, y1 = (float(v) for v in box)
    m = pad + more * max(x1 - x0, y1 - y0)
    return (x0 - m, y0 - m, x1 + m, y1 + m)


def union(*boxes: Sequence[float] | None) -> tuple[float, float, float, float] | None:
    got = [b for b in boxes if b is not None]
    if not got:
        return None
    return (min(b[0] for b in got), min(b[1] for b in got), max(b[2] for b in got), max(b[3] for b in got))


def shaped(box: Sequence[float], slot: tuple[float, float], anchor: str = "centre",
           max_zoom: float = MAX_ZOOM) -> tuple[float, float, float, float]:
    """*box* made the shape of *slot* (w, h) - grown round its middle, or to the right from its left edge with
    *anchor* "start" - and grown again where the slot would show it larger than *max_zoom*."""
    x0, y0, x1, y1 = (float(v) for v in box)
    w, h = max(1.0, x1 - x0), max(1.0, y1 - y0)
    sw, sh = slot
    k = min(sw / w, sh / h, max_zoom)
    nw, nh = sw / k, sh / k
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if anchor == "start":
        return (x0, cy - nh / 2, x0 + nw, cy + nh / 2)
    return (cx - nw / 2, cy - nh / 2, cx + nw / 2, cy + nh / 2)


def kept_in(box: Sequence[float], bounds: Sequence[float] | None) -> tuple[float, float, float, float]:
    """*box* moved (never made smaller) to lie inside *bounds* where it fits, centred on them where it does not."""
    x0, y0, x1, y1 = (float(v) for v in box)
    if bounds is None:
        return (x0, y0, x1, y1)
    out = []
    for a, b, lo, hi in ((x0, x1, bounds[0], bounds[2]), (y0, y1, bounds[1], bounds[3])):
        size = b - a
        if size >= hi - lo:
            a = (lo + hi) / 2 - size / 2
        else:
            a = min(max(a, lo), hi - size)
        out.append((a, a + size))
    (x0, x1), (y0, y1) = out
    return (x0, y0, x1, y1)


def field(box: Sequence[float], label: float, width: float | None = None) -> tuple[float, float, float, float]:
    """A field of a dialog with its label at its left (*label* pixels), *width* pixels wide in all (or to the
    field's own end)."""
    x0, y0, x1, y1 = (float(v) for v in box)
    left = x0 - label
    return (left - 2, y0 - 3, (left + width) if width else x1 + 3, y1 + 3)


FIELD_W = 245.0  # a dialog's field is cut this wide (the copy's pixels): its label and the start of what is typed


def tile_cuts(kind: str, clips: Any) -> list[Cut]:
    """The cuts of a tile of *kind* from the feature run's recording *clips* (`WindowClips`): for a tile of a dialog
    and a bubble, the dialog's parts first and the bubble last. Each cut's moments: before, the action, after - the
    time between them cut - TILE_ACT_S in all, at a pace the eye can follow (the run gives each tile its delay)."""
    scene = TILE_SCENES.get(kind)
    if scene is None:
        raise SystemExit(f"no such tile: {kind}")

    def m(name: str) -> float:
        return clips.moment(scene, name, 0.5)

    def on_page(box: Sequence[float], segments: tuple[tuple[float, float], ...], pad: float = 14.0,
                more: float = 0.1, **kw: Any) -> Cut:
        return Cut(clips, grown(box, pad, more), segments, within=clips.page_box_at(segments[-1][0]), **kw)

    if kind == "move":  # a box off its bubble dragged back onto it by its middle (the drag's first second), then
        # the bubble lettered again (`act_move`)
        down, _up = clips.press_after(m("handle"))
        box = union(clips.need(scene, "moving"), clips.need(scene, "moved"))
        return [on_page(box, ((down - 250, 0.25), (down, 1.0), (m("done") + 100, 0.4)), 26, 0.12)]
    if kind == "resize":  # a corner's handle dragged (the drag's first second), then the region lettered again
        down, _up = clips.press_after(m("handle"))
        box = union(clips.need(scene, "resizing"), clips.need(scene, "resized"))
        return [on_page(box, ((down - 250, 0.25), (down, 1.0), (m("done") + 100, 0.4)), 26, 0.12)]
    if kind == "add":  # a rectangle drawn where no text was found; then read and translated
        down, _up = clips.press_after(m("drawing"))
        return [on_page(clips.need(scene, "added"), ((down - 200, 0.25), (down + 600, 0.9), (m("done") + 100, 0.5)),
                        30, 0.15)]
    if kind == "rewrite":  # the editor's text selected, a rewording typed a word at a time, the bubble following
        typing = m("typing")
        typed = clips.beats.get(scene, {}).get("typed", typing + 3000.0)
        mid = max(typing + 600.0, typing + 0.6 * (typed - typing))  # (part of it typed)
        seg = ((m("selected") + 50, 0.3), (typing + 100, 0.5), (mid, 0.35), (m("followed") - 100, 0.5))
        text = clips.need(scene, "text")
        line = (text[0] + 2, text[1], text[0] + 2 + FIELD_W, text[1] + 24)  # (its first line)
        return [Cut(clips, line, seg), on_page(clips.need(scene, "edited"), seg, pointer=False)]
    if kind == "font":  # bold, italic and a font set in the region editor; the bubble lettered again
        bold, italic = m("bold"), m("italic")
        seg = ((bold - 300, 0.3), (bold + 50, 0.35), (italic + 50, 0.35), (m("followed") - 200, 0.65))
        faces = union(clips.need(scene, "bold"), clips.need(scene, "italic"))
        return [Cut(clips, grown(faces, 4), seg), Cut(clips, field(clips.need(scene, "font"), 38), seg),
                on_page(clips.need(scene, "styled", last=False), seg, pointer=False)]
    if kind == "names":  # the series sheet: a term and its rendering added; the bubble that carries it
        typing, added = m("typing"), m("added")
        seg = ((typing + 300, 0.4), (m("typed") - 150, 0.45), (added + 100, 0.8))
        named = clips.need(scene, "named")
        start = float(clips.scenes[scene]["t0"]) if scene in clips.scenes else typing - 3000
        return [Cut(clips, field(clips.need(scene, "term_entry"), 36), seg),
                Cut(clips, field(clips.need(scene, "rendering_entry"), 64), seg),
                on_page(named, ((start + 300, 0.85), (m("done") + 100, 0.8)), ring=named, pointer=False)]
    if kind == "find":  # find and replace: a word and its replacement, the bubble it changed
        seg = ((m("opened") + 300, 0.35), (m("typed") + 100, 0.5), (m("done") + 150, 0.8))
        rows = union(clips.need(scene, "find"), clips.need(scene, "replace"))
        bubble = clips.need(scene, "replacing")
        return [Cut(clips, field(rows, 82, FIELD_W), seg),
                on_page(bubble, seg, ring=bubble, pointer=False)]
    if kind == "original":  # the pointer rests on a bubble: that bubble shows its original (the right pane beside)
        on, panel = m("on"), m("panel")
        box = grown(union(clips.need(scene, "hovered"), clips.need(scene, "panel")), 10)
        return [Cut(clips, box, ((on - 500, 0.5), (panel - 200, 0.5), (panel + 300, 0.65)), within=clips.ground())]
    if kind == "reader":  # "Reader mode" checked in the left pane: the page's boxes go
        clicked = m("clicked")
        seg = ((clicked - 700, 0.45), (clicked - 250, 0.4), (m("done") + 200, 0.8))
        control = clips.need(scene, "control")
        box = union(control, clips.need(scene, "boxes"))
        return [Cut(clips, grown(box, 10), seg, ring=grown(control, 4), within=clips.ground())]
    raise SystemExit(f"no such tile: {kind}")


# the composition
ROW_TOP, ROW_BOTTOM, GRID_TOP = 112.0, 594.0, 96.0
NOT_FENCE = (52.0, 168.0, 410.0, 640.0)  # your computer's fence
NOT_COLS = (476.0, 880.0)  # the things barred: two columns of three, their icons' left edges
NOT_ROW0, NOT_ROW_GAP = 232.0, 152.0
NOT_R = 46.0  # a thing barred: its ring's radius
NOT_LABEL_W = 270.0  # ... its words wrapped at this width
NOT_TRAVEL = (0.3, 0.8)  # a page leaves the computer and is stopped at the fence (seconds into the beat)
NOT_MARKS = (0.95, 0.25)  # the first ring comes down at this, the next ones this far apart
NOT_CAMERA = Camera((0.0, 39.0, 0.0), 40.0, 1800.0, 900.0, (244.0, 408.0))  # the computer, turned to the things


def headline(c: Canvas, f: Feature, alpha: float = 1.0) -> None:
    """A beat's headline and the line under it (or none), where every beat has them (*alpha*: under a light beat's
    scene card, as much as is on show)."""
    c.text((56.0, 30.0), filled(f.headline.text), HEADLINE_SIZE, bold=True, colour=O_INK, alpha=alpha)
    if f.sub is not None:
        c.text((58.0, 88.0), f.sub.text, SUB_LINE_SIZE, colour=O_DIM, alpha=alpha)


class FeatureRun:
    """The run's beats (*features*) at *size* (laid out at 1280x720), *fps* a second, from the feature run's recording
    (*clips*, `WindowClips`): ``len()``, `beat_image` (a beat's frame, without the credit), `frame` (with the beat
    before sliding out under the first SLIDE_S of each, and the credit). *extra*: the recordings of the beats of
    `OPTIONAL_FEATURES` among *features*, by id (`WindowClips`); *plans*: a background beat's moments made already, by
    id, instead of `behind_plan`'s; *erase*: the opening's assets, whose pictures the erase beat (`ERASE_BEAT`) is cut
    from."""

    def __init__(self, features: Sequence[Feature], clips: Any, size: tuple[int, int] = OPENING_SIZE,
                 fps: float = OPENING_FPS, extra: dict[str, Any] | None = None,
                 plans: dict[str, BehindPlan] | None = None, erase: OpeningAssets | None = None):
        self.features = list(features)
        self.clips = clips
        self.extra = dict(extra or {})
        plans = dict(plans or {})
        lacking = [f.id for f in self.features if f.layout in ("background", "drawn", "compare", "light")
                   and f.id not in self.extra and not (f.layout == "light" and LIGHT_CPU in self.extra)]
        if lacking:
            raise SystemExit(f"the beat {', '.join(lacking)} needs its own recording (--with ID=RECORDING)")
        # (the light beat: from the GPU's take and/or the processor's, as long as the shown take's turns)
        self.light = {f.id: light_plan(self.extra.get(f.id), self.extra.get(LIGHT_CPU)) for f in self.features
                      if f.layout == "light"}
        self.features = [replace(f, seconds=self.light[f.id].seconds, sub=self.light[f.id].sub)
                         if f.layout == "light" else f for f in self.features]
        self.behind = {f.id: plans[f.id] if f.id in plans else behind_plan(self.extra[f.id], f.seconds)
                       for f in self.features if f.layout == "background"}
        self.drawn = {f.id: drawn_plan(self.extra[f.id], f.seconds) for f in self.features if f.layout == "drawn"}
        self.compare = {f.id: compare_plan(self.extra[f.id], f.seconds) for f in self.features
                        if f.layout == "compare"}
        self._compare_words: dict[str, tuple[list[tuple[str, bool]], list[tuple[str, bool]]]] = {}
        self.size, self.fps = (int(size[0]), int(size[1])), float(fps)
        w, h = self.size
        self.s = min(w / OPENING_SIZE[0], h / OPENING_SIZE[1])
        self.off = ((w - OPENING_SIZE[0] * self.s) / 2, (h - OPENING_SIZE[1] * self.s) / 2)
        self.erase: EraseClose | None = None
        self.erase_cuts: list[np.ndarray] = []  # (the three states' pictures at the slot's size, as floats to blend)
        if any(f.layout == "erase" for f in self.features):
            self.erase = erase_close(erase) if erase is not None else None
            if erase is None or self.erase is None:
                raise SystemExit("the erase beat needs the opening's assets (--assets) with lettering on the drawing")
            px = (max(1, round((ERASE_SLOT[2] - ERASE_SLOT[0]) * self.s)),
                  max(1, round((ERASE_SLOT[3] - ERASE_SLOT[1]) * self.s)))
            self.erase_cuts = [np.asarray(cut_of(p, self.erase.box, px), np.float32)
                               for p in (erase.screenshot, erase.erased, erase.lettered)]
        self.lengths = [max(1, int(round(f.seconds * self.fps))) for f in self.features]
        self.starts = [sum(self.lengths[:k]) for k in range(len(self.lengths))]
        self.count = sum(self.lengths)
        self.tiles = {f.id: staggered(f, [(t, tile_cuts(t.kind, clips)) for t in f.tiles])
                      for f in self.features if f.layout in ("row", "grid")}
        self._computer: tuple[Picture, Picture] | None = None
        self._last: dict[int, Image.Image] = {}

    def __len__(self) -> int:
        return self.count

    @property
    def seconds(self) -> float:
        return self.count / self.fps

    def beat_of(self, i: int) -> tuple[int, float]:
        k = max(0, bisect.bisect_right(self.starts, i) - 1)
        return k, (i - self.starts[k]) / self.fps

    def frame(self, i: int, before: Callable[[], Image.Image] | None = None) -> Image.Image:
        """Frame *i* of the run; *before*: the frame the first beat slides in over (the opening's last, its credit
        left out)."""
        k, u = self.beat_of(i)
        image = self.beat_image(k, u)
        if u < SLIDE_S:
            prev = self.last_image(k - 1) if k > 0 else (before() if before is not None else None)
            if prev is not None:
                e = ease(u / SLIDE_S)
                both = Image.new("RGB", self.size, O_BG)
                both.paste(prev, (int(round(-self.size[0] * e)), 0))
                both.paste(image, (int(round(self.size[0] * (1 - e))), 0))
                image = both
        return with_credit(image, self.s, self.off)

    def last_image(self, k: int) -> Image.Image:
        if k not in self._last:
            self._last[k] = self.beat_image(k, (self.lengths[k] - 1) / self.fps)
        return self._last[k]

    def beat_image(self, k: int, u: float) -> Image.Image:
        """Beat *k* at *u* seconds, without the credit."""
        return self.beat_canvas(k, u).image()

    def beat_canvas(self, k: int, u: float) -> Canvas:
        """Beat *k* at *u* seconds, drawn but for its texts (`Canvas.texts`), without the credit."""
        f = self.features[k]
        c = Canvas(self.size, self.s, self.off)
        getattr(self, f"draw_{f.layout}")(c, f, u)
        headline(c, f, 1.0 - self.light[f.id].scene_alpha(u) if f.layout == "light" else 1.0)
        return c

    def turns(self, k: int) -> list[tuple[str, float]]:
        """Every text of beat *k* that has a turn: its words and its turn (seconds into the beat). Each is on the
        screen, dimmed, from the beat's first frame, and lit at its turn."""
        f = self.features[k]
        if f.layout == "not_done":
            return [(tile.label.text, NOT_MARKS[0] + NOT_MARKS[1] * i) for i, tile in enumerate(f.tiles)]
        if f.layout == "background":
            parts = self.behind[f.id].parts
            return [(tile.label.text, parts[part][0]) for tile, part in zip(f.tiles, BEHIND_PARTS)]
        if f.layout == "erase":
            return [(tile.label.text, at) for tile, at in zip(f.tiles, ERASE_AT)]
        if f.layout == "drawn":
            parts = self.drawn[f.id].parts
            return [(tile.label.text, parts[part][0]) for tile, part in zip(f.tiles, DRAWN_PARTS)]
        if f.layout == "compare":
            parts = self.compare[f.id].parts
            return [(tile.label.text, parts[part][0]) for tile, part in zip(f.tiles, COMPARE_PARTS)]
        if f.layout == "light":  # (no steps: its stopwatch's rows light as each turn's moments come)
            return []
        return [(tile.label.text, tile_turn(cuts)) for tile, cuts in self.tiles[f.id]]

    # the drawn beats
    def fitted(self, picture: Image.Image, slot: Sequence[float], max_zoom: float = MAX_ZOOM, valign: str = "middle"
               ) -> tuple[float, float, float, float]:
        """Where *picture* goes fitted into *slot* (layout pixels; never larger than *max_zoom*), centred across, and
        at the slot's middle, "top" or "bottom"."""
        sw, sh = slot[2] - slot[0], slot[3] - slot[1]
        k = min(sw / picture.width, sh / picture.height, max_zoom)
        w, h = picture.width * k, picture.height * k
        top = {"top": slot[1], "bottom": slot[3] - h}.get(valign, (slot[1] + slot[3] - h) / 2)
        return ((slot[0] + slot[2] - w) / 2, top, (slot[0] + slot[2] + w) / 2, top + h)

    def picture_card(self, c: Canvas, picture: Image.Image, slot: Sequence[float], alpha: float,
                     max_zoom: float = MAX_ZOOM) -> tuple[float, float, float, float]:
        """*picture* fitted into *slot* with a thin edge; where it went."""
        box = self.fitted(picture, slot, max_zoom)
        put(c, picture, box, alpha)
        c.round_box((box[0] - 1, box[1] - 1, box[2] + 1, box[3] + 1), 3, None, O_EDGE, 1.5, alpha)
        return box

    def computer(self) -> tuple[Picture, Picture]:
        """The monitor's frame and its screen: the viewer with the page lettered over it and the panes beside it (the
        recording's own picture, `WindowClips.page_picture`), on a dark ground."""
        if self._computer is None:
            page = self.clips.page_picture()
            w, h = VIEWER_SCREEN
            screen = Image.new("RGB", (w, h), (32, 33, 36))
            k = min(w / page.width, h / page.height)
            pw, ph = max(1, round(page.width * k)), max(1, round(page.height * k))
            screen.paste(page.convert("RGB").resize((pw, ph), Image.LANCZOS), ((w - pw) // 2, (h - ph) // 2))
            frame = monitor_frame()  # (on the ground: a Picture has no transparency)
            ground = Image.new("RGBA", frame.size, (*O_BG, 255))
            self._computer = (Picture(Image.alpha_composite(ground, frame)), Picture(screen))
        return self._computer

    def draw_not_done(self, c: Canvas, f: Feature, u: float) -> None:
        """Your computer (the opening's monitor with a page lettered on it) inside a dashed fence; at the right the
        things TASlation does not do, each an icon and its words. A page leaves the computer and is stopped at the
        fence; then a ring and a stroke come down on each thing, one after another."""
        frame_pic, screen_pic = self.computer()
        cam = NOT_CAMERA
        screen_q = cam.project(rect3((0.0, 0.0, 0.0), SCREEN_W, SCREEN_H))
        frame_h = SCREEN_H + 2 * BEZEL + NECK[1] + BASE[1]
        frame_q = cam.project(rect3((0.0, -SCREEN_H / 2 - BEZEL + frame_h / 2, 0.0), SCREEN_W + 2 * BEZEL, frame_h))
        face_q = cam.project(rect3((0.0, 0.0, 0.0), SCREEN_W + 2 * BEZEL, SCREEN_H + 2 * BEZEL))
        c.shadow(face_q, 0.5)
        c.warp(frame_pic, frame_q)
        c.warp(screen_pic, screen_q)
        fence(c, NOT_FENCE, SAID["your_computer"].text)
        # the page that would leave
        x_stop = NOT_FENCE[2] - 16
        start = cam.project(on_rect((0, 0, 0), SCREEN_W, SCREEN_H, 0.62, 0.42))[0]
        stop = np.array((x_stop, NOT_ROW0))
        a, b = NOT_TRAVEL
        go = ease_out(ramp(u, a, b))
        hit = ramp(u, b, b + 0.18)
        if u >= a:
            at = start + (stop - start) * go - np.array((10.0, 0.0)) * math.sin(math.pi * hit)
            k = lerp(0.45, 1.0, go)
            sheet(c, at, k, alpha=min(1.0, ramp(u, a, a + 0.08)))
        if u >= b:
            x = NOT_FENCE[2]
            c.line((x, NOT_ROW0 - 18), (x, NOT_ROW0 + 18), O_NO, 7)
        # the things barred: all there (dimmed) from the beat's start, each lit as its ring comes down
        for i, tile in enumerate(f.tiles):
            col, row = i // 3, i % 3
            cx, cy = NOT_COLS[col] + NOT_R + 2, NOT_ROW0 + row * NOT_ROW_GAP
            at = NOT_MARKS[0] + NOT_MARKS[1] * i
            on = DIM_INK + (1.0 - DIM_INK) * lit(u, at)
            lines = wrap(tile.label.text, font(23, bold=True), NOT_LABEL_W)
            p = pulse(u, at)
            if p > 0:
                w = max(text_width(line, font(23, bold=True)) for line in lines)
                c.round_box((cx + NOT_R + 10, cy - 15.5 * len(lines) - 8, cx + NOT_R + 30 + w, cy + 15.5 * len(lines)
                             + 8), 9, O_NO, alpha=0.2 * p)
            if not c.icon((cx, cy), NOT_ICONS[tile.kind], 54, alpha=on):
                c.circle((cx, cy), 24, O_DIM, alpha=on)
            for j, line in enumerate(lines):
                c.text((cx + NOT_R + 20, cy - 15.5 * len(lines) + 31 * j + 15.5), line, 23, bold=True,
                       colour=turn_colour(O_INK, O_NO, u, at), anchor="lm")
            down = ease_out(ramp(u, at, at + 0.16))
            if down > 0:
                y = cy - 26 * (1 - down)
                c.circle((cx, y), NOT_R * lerp(1.2, 1.0, down), O_NO, width=6, alpha=down)
                stroke = ease(ramp(u, at + 0.1, at + 0.22))
                if stroke > 0:
                    d = NOT_R * math.sqrt(0.5)
                    c.line((cx - d, y - d), (cx - d + 2 * d * stroke, y - d + 2 * d * stroke), O_NO, 6)

    def erase_shown(self, u: float) -> list[float]:
        """How much of each state's picture is on show *u* seconds into the erase beat: the first one from the beat's
        start, each next one coming in over the one before from its turn (ERASE_AT) in ERASE_FADE_S."""
        weights = [1.0, 0.0, 0.0]
        for i in (1, 2):
            come = ease(ramp(u, ERASE_AT[i], ERASE_AT[i] + ERASE_FADE_S))
            weights = [w * (1.0 - come) for w in weights]
            weights[i] += come
        return weights

    def draw_erase(self, c: Canvas, f: Feature, u: float) -> None:
        """The close cut round the lettering on the drawing (`erase_close`) filling ERASE_SLOT, its three states one
        after another in that place - the page as the viewer shows it, erased with the drawing filled in, lettered -
        its frame and number in the colour of the state on show; at the right the three steps, each lit at its turn."""
        weights = self.erase_shown(u)
        if max(weights) >= 0.999:
            picture = self.erase_cuts[weights.index(max(weights))]
        else:
            picture = sum(cut * w for cut, w in zip(self.erase_cuts, weights))
        put(c, Image.fromarray(np.clip(picture + 0.5, 0, 255).astype(np.uint8)), ERASE_SLOT, 1.0, exact=True)
        x0, y0, x1, y1 = ERASE_SLOT
        now = max(i for i, at in enumerate(ERASE_AT) if u >= at or i == 0)
        at = ERASE_AT[now]
        edge = turn_colour(ERASE_COLOURS[now], ERASE_COLOURS[now], u, at)
        if now:  # (from the colour of the state before, as its picture gives way)
            edge = mix(ERASE_COLOURS[now - 1], edge, ease(ramp(u, at, at + ERASE_FADE_S)))
        c.round_box((x0 - 3, y0 - 3, x1 + 3, y1 + 3), 6, None, edge, lerp(2.5, 4.0, lit(u, at)) + 2.0 * pulse(u, at))
        c.badge((x0 + 24, y0 + 24), str(now + 1), edge, 15.0)
        # the steps: all there (dimmed) from the beat's start, each lit at its turn
        x, y = x1 + ERASE_STEPS_GAP, ERASE_STEPS_Y
        width = OPENING_SIZE[0] - x - 36 - 44
        face = font(21)
        for i, (tile, colour, turn) in enumerate(zip(f.tiles, ERASE_COLOURS, ERASE_AT)):
            lines = wrap(tile.label.text, face, width)
            p = pulse(u, turn)
            if p > 0:
                c.round_box((x - 6, y - 7, x + 44 + width + 6, y + 30 * len(lines) + 1), 9, colour, alpha=0.2 * p)
            c.badge((x + 15, y + 14), str(i + 1), turn_colour(colour, colour, u, turn), 15.0)
            for line in lines:
                c.text((x + 44, y), line, 21, colour=turn_colour(O_INK, colour, u, turn))
                y += 30
            y += 26

    def draw_background(self, c: Canvas, f: Feature, u: float) -> None:
        """The viewer's page and the right pane beside it (a cut of the beat's own recording, `behind_plan`), at the
        right the beat's steps, each coming as its moment does: pages turned (the finger on the page, a key or a
        click), the page on show translated (its frame), the pages turned past going on (the right pane's frame and
        name), then a turn back: the page there at once, its translation on it (the page's frame)."""
        plan = self.behind[f.id]
        x0, y0, x1, y1 = BEHIND_SLOT
        page, side = plan.page, plan.side
        pw, ph = page[2] - page[0], page[3] - page[1]
        sw = 0.0 if side is None else side[2] - side[0]
        low, high = (page[1], page[3]) if side is None else (min(page[1], side[1]), max(page[3], side[3]))
        gap = 0.0 if side is None else BEHIND_GAP
        k = min((x1 - x0 - gap) / (pw + sw), (y1 - y0) / (high - low), MAX_ZOOM)
        top = y0 + ((y1 - y0) - (high - low) * k) / 2
        page_x = x0  # (the right pane at the right of the page, as on the screen)
        side_x = x0 + pw * k + gap

        def on(x: float, y: float, of: Sequence[float] = page) -> tuple[float, float]:
            left = page_x if of is page else side_x
            return left + (x - of[0]) * k, top + (y - low) * k

        def turn_of(part: str) -> float:  # (each step's turn: its frame and its words there, dimmed, before it)
            return plan.parts[part][0]

        def frame_colour(colour: Sequence[int], part: str) -> tuple[int, int, int]:
            return turn_colour(colour, colour, u, turn_of(part))

        def frame_width(part: str) -> float:
            return lerp(2.5, 4.0, lit(u, turn_of(part))) + 2.0 * pulse(u, turn_of(part))

        t = plan.cut.clock(u)
        for cut in (plan.cut, plan.side_cut):
            if cut is None:
                continue
            a, b = on(cut.box[0], cut.box[1], cut.box), on(cut.box[2], cut.box[3], cut.box)
            px = (max(1, round((b[0] - a[0]) * self.s)), max(1, round((b[1] - a[1]) * self.s)))
            put(c, cut.clip.cut(t, cut.box, px), (a[0], a[1], b[0], b[1]), 1.0, exact=True)
            c.round_box((a[0] - 2, a[1] - 2, b[0] + 2, b[1] + 2), 3, None, (96, 102, 114), 2.0)
        right = on(side[2], side[3], side)[0] if side is not None else on(page[2], page[3])[0]
        # 2: the page on show, translated first; 4: the page turned back to, its translation there (the frame turns
        # to its colour)
        p0, p1 = on(page[0], page[1]), on(page[2], page[3])
        back = lit(u, turn_of("back"))
        edge = mix(frame_colour(O_SHOT, "on_show"), frame_colour(O_BACK, "back"), back)
        c.round_box((p0[0] - 3, p0[1] - 3, p1[0] + 3, p1[1] + 3), 6, None, edge,
                    frame_width("back") if back > 0 or pulse(u, turn_of("back")) > 0 else frame_width("on_show"))
        c.badge((p1[0] - 22, p0[1] + 24), "2", frame_colour(O_SHOT, "on_show"), 15.0)
        c.badge((p0[0] + 22, p0[1] + 24), "4", frame_colour(O_BACK, "back"), 15.0)
        # 3: the pages turned past, going on in the background (the right pane says how far)
        if side is not None:
            s0, s1 = on(side[0], side[1], side), on(side[2], side[3], side)
            box = (s0[0] - 3, s0[1] - 3, s1[0] + 3, s1[1] + 3)
            c.round_box(box, 8, None, frame_colour(O_BEHIND, "behind"), frame_width("behind"))
            c.badge((box[2], box[1] + 4), "3", frame_colour(O_BEHIND, "behind"), 15.0)
            name = f.tiles[2].note.text if len(f.tiles) > 2 and f.tiles[2].note is not None else ""
            if name:
                face = font(15, bold=True)
                lines = wrap(name, face, box[2] - box[0] - 8)
                for j, line in enumerate(reversed(lines)):
                    tw = text_width(line, face)
                    mid, yy = (box[0] + box[2]) / 2, box[3] - 17 - 21 * j
                    c.round_box((mid - tw / 2 - 6, yy - 11, mid + tw / 2 + 6, yy + 10), 5, (14, 16, 20), alpha=0.92)
                    c.text((mid, yy), line, 15, bold=True, colour=frame_colour(O_BEHIND, "behind"), anchor="mm")
        # 1: the finger on the page, pressing at each turn
        press = on(page[2] - 60.0, page[3] - 80.0)
        came = ease(ramp(u, 0.0, 0.15))
        for at in plan.presses:
            ring = ramp(u, at, at + 0.3)
            if 0 < ring < 1:
                c.circle(press, lerp(8, 30, ring), O_KEY, width=3, alpha=1 - ring)
        c.circle(press, 14, O_KEY, width=3, alpha=came)
        finger = (press[0] + 38, press[1] - 2)
        if not c.glyph(finger, "\U0001F448", 44, alpha=came):
            c.circle(finger, 12, O_KEY, alpha=came)
        c.badge((press[0] - 34, press[1] - 2), "1", O_KEY, 15.0, came)
        tag = SAID["key"].text  # (the turn: a key or a click in the viewer)
        tw = text_width(tag, font(15, bold=True))
        c.round_box((press[0] - tw / 2 - 9, press[1] + 22, press[0] + tw / 2 + 9, press[1] + 48), 7, (14, 16, 20),
                    alpha=0.92 * came)
        c.text((press[0], press[1] + 35), tag, 15, bold=True, colour=O_KEY, alpha=came, anchor="mm")
        # the steps
        x = right + BEHIND_STEPS_GAP
        y = BEHIND_STEPS_Y
        width = OPENING_SIZE[0] - x - 36 - 44
        face = font(21)
        for tile, colour, part in zip(f.tiles, (O_KEY, O_SHOT, O_BEHIND, O_BACK), BEHIND_PARTS):
            lines = wrap(tile.label.text, face, width)
            p = pulse(u, turn_of(part))
            if p > 0:
                c.round_box((x - 6, y - 7, x + 44 + width + 6, y + 30 * len(lines) + 1), 9, colour, alpha=0.2 * p)
            c.badge((x + 15, y + 14), str(f.tiles.index(tile) + 1), frame_colour(colour, part), 15.0)
            for line in lines:
                c.text((x + 44, y), line, 21, colour=turn_colour(O_INK, colour, u, turn_of(part)))
                y += 30
            y += 26
        # under the last step: each page turned back to, how soon it was there lettered (measured in the recording)
        y -= 18
        for j, (at, ms) in enumerate(plan.backs):
            came = ease(ramp(u, at, at + 0.25))
            if came > 0:
                words = SAID["back_figure"].text.format(k=j + 1, s=f"{ms / 1000.0:.1f}")
                c.text((x + 44, y), words, 18, colour=mix(O_INK, O_BACK, 0.45), alpha=came)
            y += 27

    def draw_drawn(self, c: Canvas, f: Feature, u: float) -> None:
        """The drawn beat (`drawn_plan`): at the left a cut of the page close round the drawn word, its moments in
        real time (the waits between them cut), its frame in the colour of the step under way; at the right the
        steps, each lit at its turn, and under them the part of the region editor in use (with the tool's pointer);
        at the end the page before and after, one above the other, coming in over the cut (DRAWN_SPLIT_IN_S) and
        still to the beat's end."""
        plan = self.drawn[f.id]
        split = ease(ramp(u, plan.split_at, plan.split_at + DRAWN_SPLIT_IN_S))
        x0, y0, x1, y1 = DRAWN_PAGE_SLOT
        turns = [plan.parts[part][0] for part in DRAWN_PARTS]
        now = max((i for i, at in enumerate(turns) if u >= at), default=-1)
        if split < 1.0:
            self.draw_cut(c, plan.page, DRAWN_PAGE_SLOT, u)
            if now >= 0:
                at, colour = turns[now], DRAWN_COLOURS[now]
                edge = turn_colour(colour, colour, u, at)
                if now:  # (from the colour of the step before)
                    edge = mix(DRAWN_COLOURS[now - 1], edge, ease(ramp(u, at, at + FLASH_S)))
                c.round_box((x0 - 3, y0 - 3, x1 + 3, y1 + 3), 6, None, edge,
                            lerp(2.5, 4.0, lit(u, at)) + 2.0 * pulse(u, at), 1.0 - split)
        if split > 0.0:  # the page before and after
            for (word, colour, t), slot in zip(((SAID["before"].text, O_SHOT, plan.before_t),
                                                (SAID["after"].text, O_KEY, plan.after_t)), DRAWN_HALVES):
                px = (max(1, round((slot[2] - slot[0]) * self.s)), max(1, round((slot[3] - slot[1]) * self.s)))
                put(c, plan.page.clip.cut(t, plan.half, px), slot, split, exact=True)
                c.round_box((slot[0] - 3, slot[1] - 3, slot[2] + 3, slot[3] + 3), 6, None, colour, 3.0, split)
                tw = text_width(word, font(18, bold=True))
                c.round_box((slot[0] + 10, slot[1] + 10, slot[0] + 30 + tw, slot[1] + 42), 8, (14, 16, 20),
                            alpha=0.9 * split)
                c.text((slot[0] + 20, slot[1] + 26), word, 18, bold=True, colour=colour, alpha=split, anchor="lm")
        box = plan.editor_at(u)
        if box is not None and split <= 0.0:  # the region editor's part in use
            self.draw_cut(c, replace(plan.page, box=box, within=None, zoom=PART_ZOOM), DRAWN_EDITOR_SLOT, u)
        # the steps: all there (dimmed) from the beat's start, each lit at its turn
        x, y = DRAWN_STEPS_X, DRAWN_STEPS_Y
        width = DRAWN_STEPS_W
        face = font(21)
        for i, (tile, colour, turn) in enumerate(zip(f.tiles, DRAWN_COLOURS, turns)):
            lines = wrap(tile.label.text, face, width)
            p = pulse(u, turn)
            if p > 0:
                c.round_box((x - 6, y - 7, x + 44 + width + 6, y + 30 * len(lines) + 1), 9, colour, alpha=0.2 * p)
            c.badge((x + 15, y + 14), str(i + 1), turn_colour(colour, colour, u, turn), 15.0)
            for line in lines:
                c.text((x + 44, y), line, 21, colour=turn_colour(O_INK, colour, u, turn))
                y += 30
            y += DRAWN_STEPS_GAP

    def draw_compare(self, c: Canvas, f: Feature, u: float) -> None:
        """The compare beat (`compare_plan`): at the left a cut of the page close round the line, its moments in real
        time (the waits between them cut), its frame in the colour of the step under way and a ring round the line
        while the first step is; at the right the steps, each lit at its turn, and under them the part of the region
        editor in use (with the tool's pointer), larger than the drawn beat's so that its rows can be read; at the end
        the line before and after side by side, coming in over all of it (DRAWN_SPLIT_IN_S) and still to the beat's
        end."""
        plan = self.compare[f.id]
        split = ease(ramp(u, plan.split_at, plan.split_at + DRAWN_SPLIT_IN_S))
        rest = 1.0 - split  # (what the before and after come in over goes as they come)
        turns = [plan.parts[part][0] for part in COMPARE_PARTS]
        now = max((i for i, at in enumerate(turns) if u >= at), default=-1)
        before, after = self.compare_words(f.id)
        if split < 1.0:
            x0, y0, x1, y1 = COMPARE_PAGE_SLOT
            self.draw_cut(c, plan.page, COMPARE_PAGE_SLOT, u)
            if now >= 0:
                at, colour = turns[now], COMPARE_COLOURS[now]
                edge = turn_colour(colour, colour, u, at)
                if now:  # (from the colour of the step before)
                    edge = mix(COMPARE_COLOURS[now - 1], edge, ease(ramp(u, at, at + FLASH_S)))
                c.round_box((x0 - 3, y0 - 3, x1 + 3, y1 + 3), 6, None, edge,
                            lerp(2.5, 4.0, lit(u, at)) + 2.0 * pulse(u, at), rest)
            ring = lit(u, turns[0]) * (1.0 - ramp(u, turns[1], turns[1] + COMPARE_RING_S))
            if ring > 0 and plan.mark is not None:  # the line whose translation got the person wrong
                a = slot_point(plan.page, COMPARE_PAGE_SLOT, plan.mark[:2])
                b = slot_point(plan.page, COMPARE_PAGE_SLOT, plan.mark[2:])
                c.round_box((a[0] - 8, a[1] - 8, b[0] + 8, b[1] + 8), 12, None, COMPARE_COLOURS[0],
                            4.0 + 2.0 * pulse(u, turns[0]), ring * rest)
            shown = ease(ramp(u, COMPARE_CHANGED_AT, COMPARE_CHANGED_AT + 0.3)) * rest
            if shown > 0 and any(changed for _w, changed in before + after):  # what changed, over the page's cut
                mark = plan.mark
                low = mark is not None and slot_point(plan.page, COMPARE_PAGE_SLOT, mark[2:])[1] \
                    > y1 - COMPARE_CHANGE_H - 8
                band = (x0, y0, x1, y0 + COMPARE_CHANGE_H) if low else (x0, y1 - COMPARE_CHANGE_H, x1, y1)
                c.round_box(band, 0, (14, 16, 20), alpha=0.88 * shown)
                for row, (words, colour) in enumerate(((before, O_NO), (after, O_GREEN))):
                    top = band[1] + 5 + row * (COMPARE_CHANGE_H - 10) / 2
                    gist = changed_gist(words, band[2] - band[0] - 20, COMPARE_CHANGE_SIZES)
                    self.said(c, gist, colour, (band[0] + 10, top, band[2] - 10, top + (COMPARE_CHANGE_H - 10) / 2),
                              shown, COMPARE_CHANGE_SIZES, 1, dim=row == 0)
            box = plan.editor_at(u)
            if box is not None and split <= 0.0:  # the region editor's part in use
                self.draw_cut(c, replace(plan.page, box=box, within=None, zoom=COMPARE_PART_ZOOM),
                              COMPARE_EDITOR_SLOT, u)
            # the steps: all there (dimmed) from the beat's start, each lit at its turn
            x, y = COMPARE_STEPS_X, COMPARE_STEPS_Y
            face = font(21)
            for i, (tile, colour, turn) in enumerate(zip(f.tiles, COMPARE_COLOURS, turns)):
                lines = wrap(tile.label.text, face, COMPARE_STEPS_W)
                p = pulse(u, turn)
                if p > 0:
                    c.round_box((x - 6, y - 7, x + 44 + COMPARE_STEPS_W + 6, y + 30 * len(lines) + 1), 9, colour,
                                alpha=0.2 * p * rest)
                c.badge((x + 15, y + 14), str(i + 1), turn_colour(colour, colour, u, turn), 15.0, rest)
                for line in lines:
                    c.text((x + 44, y), line, 21, colour=turn_colour(O_INK, colour, u, turn), alpha=rest)
                    y += 30
                y += COMPARE_STEPS_GAP
        if split > 0.0:  # the line before and after
            for (word, colour, t), slot in zip(((SAID["before"].text, O_NO, plan.before_t),
                                                (SAID["after"].text, O_GREEN, plan.after_t)), COMPARE_HALVES):
                px = (max(1, round((slot[2] - slot[0]) * self.s)), max(1, round((slot[3] - slot[1]) * self.s)))
                put(c, plan.page.clip.cut(t, plan.half, px), slot, split, exact=True)
                c.round_box((slot[0] - 3, slot[1] - 3, slot[2] + 3, slot[3] + 3), 6, None, colour, 3.0, split)
                tw = text_width(word, font(18, bold=True))
                c.round_box((slot[0] + 10, slot[1] + 10, slot[0] + 30 + tw, slot[1] + 42), 8, (14, 16, 20),
                            alpha=0.9 * split)
                c.text((slot[0] + 20, slot[1] + 26), word, 18, bold=True, colour=colour, alpha=split, anchor="lm")
            # under each the line as the program translated it, the words that differ coloured and underlined
            for words, colour, slot in ((before, O_NO, COMPARE_HALVES[0]), (after, O_GREEN, COMPARE_HALVES[1])):
                self.said(c, words, colour, (slot[0] + 12, COMPARE_SAID_Y[0], slot[2] - 12, COMPARE_SAID_Y[1]), split)

    def light_window(self, box: Sequence[float], slot: Sequence[float]) -> tuple[float, float, float, float]:
        """Where a light take's window goes: *box* (the copy's pixels shown) fitted into *slot* (never larger than
        MAX_ZOOM), from the slot's left, at its middle."""
        x0, y0, x1, y1 = (float(v) for v in slot)
        k = min((x1 - x0) / max(1.0, box[2] - box[0]), (y1 - y0) / max(1.0, box[3] - box[1]), MAX_ZOOM)
        w, h = (box[2] - box[0]) * k, (box[3] - box[1]) * k
        top = y0 + ((y1 - y0) - h) / 2
        return (x0, top, x0 + w, top + h)

    def light_show(self, c: Canvas, plan: LightPlan, take: str, t: float, slot: Sequence[float],
                   alpha: float) -> None:
        """*take*'s window at its recording's moment *t*, fitted into *slot*, framed."""
        clip, box = plan.windows[take]
        a0, a1, b0, b1 = self.light_window(box, slot)
        px = (max(1, round((b0 - a0) * self.s)), max(1, round((b1 - a1) * self.s)))
        put(c, clip.cut(t, box, px), (a0, a1, b0, b1), alpha, exact=True)
        c.round_box((a0 - 2, a1 - 2, b0 + 2, b1 + 2), 3, None, (96, 102, 114), 2.0, alpha)

    @staticmethod
    def light_stopwatch(c: Canvas, x: float, y: float, value: float, stopped: bool, alpha: float) -> None:
        """A stopwatch from the turn, in the opening's speed's style: running, then stopped (green) at the page done."""
        colour = SPEED_GREEN if stopped else O_KEY
        c.round_box((x, y, x + 138, y + 74), 10, (14, 16, 20), outline=colour, width=2, alpha=0.94 * alpha)
        c.text((x + 16, y + 6), f"{value:.1f} s", 34, bold=True, colour=colour, alpha=alpha)
        c.text((x + 16, y + 50), SAID["speed_clock"].text, 12, colour=O_DIM, alpha=alpha)

    @staticmethod
    def light_rows(turn: LightTurn, t: float) -> list[tuple[str, str, Sequence[int], bool, str]]:
        """A turn's two rows at its recording's moment *t*: the first bubble's seconds and the page done's ("–" until
        they come), their labels, colours, whether lit, and the single turn's figure beside them (the page in
        front's)."""
        firsted = turn.first_t is not None and t >= turn.first_t
        done = turn.done_t is not None and t >= turn.done_t
        vs = SAID["light_vs"].text
        return [(f"{turn.first_s:.1f} s" if firsted else "–", SAID["light_first"].text, O_SHOT, firsted,
                 vs.replace("{s}", f"{turn.vs_first:.1f}") if turn.vs_first is not None else ""),
                (f"{turn.done_s:.1f} s" if done else "–",
                 SAID["light_done_two" if turn.spread else "light_done"].text, SPEED_GREEN, done,
                 vs.replace("{s}", f"{turn.vs_done:.1f}") if turn.vs_done is not None else "")]

    def draw_light(self, c: Canvas, f: Feature, u: float) -> None:
        """The light beat (`light_plan`): first its card (`draw_light_card`: the takes' figures; none where both takes
        are given), held LIGHT_CARD_S, then its scenes, each opened by its card (`draw_light_scene`) and proved part by
        part (`LightPart`): both takes' single turns side by side (`draw_light_sbs`); the processor's
        turn alone (`draw_light_cpu`); the GPU's fast turns and background work with its stack enlarged
        (`draw_light_stack`); each turn back (`draw_light_part`): one window at the left - the stand-in's window with
        TASlation's layer over it, in real time - and at the right the part's caption (plain words where the take's
        figures do not bear it out, `light_claims`), the stopwatch from the turn on show (running, then stopped at its
        page done), the first bubble's and the page done's seconds under it as they come, the lines lettered."""
        plan = self.light[f.id]
        card, alpha = plan.card_alpha(u), plan.window_alpha(u)
        if card > 0.0 and plan.card_s > 0.0:
            draw_light_card(c, plan.card, card)
        scene = plan.scene_at(u)
        if alpha > 0.0 and plan.parts:
            part, k, turn = plan.at(u)
            if part.kind == "sbs":
                self.draw_light_sbs(c, plan, part, u, alpha)
            elif part.kind == "cpu":
                self.draw_light_cpu(c, plan, part, u, alpha)
            elif part.kind == "stack" or turn is None:
                self.draw_light_stack(c, plan, part, u, alpha)
            else:
                self.draw_light_part(c, plan, part, k, turn, u, alpha)
        if scene is not None and scene.alpha(u) > 0.0:
            draw_light_scene(c, scene, scene.alpha(u))

    def draw_light_memory(self, c: Canvas, plan: LightPlan, alpha: float) -> None:
        """Where both takes are given (no card): the GPU take's card memory under its window in its parts
        (`LightPlan.memory_line`: "3.6 GB" and "of a 6 GB graphics card at its peak"), LIGHT_MEMORY_GAP under it."""
        said = plan.memory_line()
        if said is None or LIGHT_SCENE not in plan.windows:
            return
        _clip, ground = plan.windows[LIGHT_SCENE]
        a0, _a1, _b0, b1 = self.light_window(ground, plan.gpu_slot)
        big, rest = said
        y = b1 + LIGHT_MEMORY_GAP
        c.text((a0, y), big, 24, bold=True, colour=O_KEY, alpha=alpha)
        c.text((a0 + text_width(big, font(24, bold=True)) + 10, y + 5), rest, 19, colour=O_INK, alpha=alpha)

    def draw_light_part(self, c: Canvas, plan: LightPlan, part: LightPart, k: int, turn: LightTurn, u: float,
                        alpha: float) -> None:
        """A turn back of the GPU's take (`draw_light`): its window, its caption, its stopwatch and rows."""
        show = part.shows[0]
        t = show.clock(u - part.from_u)
        self.light_show(c, plan, show.take, t, plan.gpu_slot, alpha)
        self.draw_light_memory(c, plan, alpha)
        width = OPENING_SIZE[0] - LIGHT_X - 36
        y = LIGHT_CAPTION_Y
        for line in wrap(part.caption, font(20, bold=True), width):
            c.text((LIGHT_X, y), line, 20, bold=True, colour=O_INK, alpha=alpha)
            y += 27
        value, stopped = turn.clock(t)
        self.light_stopwatch(c, LIGHT_X, LIGHT_CLOCK_Y, value, stopped, alpha)
        y = LIGHT_ROWS_Y
        for big, label, accent, lit_now, beside in self.light_rows(turn, t):
            c.text((LIGHT_X, y), big, 30, bold=True, colour=accent if lit_now else O_FAINT, alpha=alpha)
            y += 40
            c.text((LIGHT_X, y), label, 18, colour=O_INK if lit_now else O_FAINT, alpha=alpha)
            y += 24
            if beside:
                c.text((LIGHT_X, y), beside, 15, colour=O_DIM, alpha=alpha)
            y += 22 + 12
        if turn.done_t is not None and t >= turn.done_t and turn.regions:
            c.text((LIGHT_X, y), SAID["light_regions"].text.replace("{n}", str(turn.regions)), 15, colour=O_DIM,
                   alpha=alpha)
        y += 34
        for line in wrap(part.footer, font(15), width):
            c.text((LIGHT_X, y), line, 15, colour=O_DIM, alpha=alpha)
            y += 21

    def draw_light_stack(self, c: Canvas, plan: LightPlan, part: LightPart, u: float, alpha: float) -> None:
        """The GPU's fast turns and the background work (`draw_light`): its window at the left in real time, the
        right pane's column of the pages in play marked on it, and at the right that column enlarged - its plate and
        the pane's rows above it (the state and the pages left: `light_insets`) cut from the same picture, its box as
        the screen showed it at that moment (`LightPlan.stack_at`), within the
        copy (`light_plate`), at the top of a frame of the same size through the scene (the plan's *inset_w* x
        *inset_h*) filled with the viewer's ground beside the pane (`light_ground`), LIGHT_INSET_PAD of it round the
        plate -, under it in words what it shows (`light_stack_said`; the part's caption where it shows nothing said
        so), and where the background work was cut, its seconds."""
        show = part.shows[0]
        t = show.clock(u - part.from_u)
        self.light_show(c, plan, show.take, t, plan.gpu_slot, alpha)
        self.draw_light_memory(c, plan, alpha)
        note = plan.stack_at(t)
        width = OPENING_SIZE[0] - LIGHT_X - 36
        c.text((LIGHT_X, LIGHT_INSET_LABEL_Y), SAID["light_inset"].text, 15, colour=O_DIM, alpha=alpha)
        if note is not None and note.shown is not None:
            clip, ground = plan.windows[show.take]
            a0, a1, b0, b1 = self.light_window(ground, plan.gpu_slot)
            k = (b0 - a0) / max(1.0, ground[2] - ground[0])
            box = light_plate(note.shown, getattr(clip, "size", None))
            mark = (a0 + (box[0] - ground[0]) * k, a1 + (box[1] - ground[1]) * k,
                    a0 + (box[2] - ground[0]) * k, a1 + (box[3] - ground[1]) * k)
            c.round_box((mark[0] - 3, mark[1] - 3, mark[2] + 3, mark[3] + 3), 4, None, O_KEY, 2.0, alpha)
            z, pad = plan.inset_zoom, LIGHT_INSET_PAD
            frame = (LIGHT_X, LIGHT_INSET_Y, LIGHT_X + plan.inset_w, LIGHT_INSET_Y + plan.inset_h)
            slot = (frame[0] + pad, frame[1] + pad, frame[0] + pad + (box[2] - box[0]) * z,
                    frame[1] + pad + (box[3] - box[1]) * z)
            px = (max(1, round((slot[2] - slot[0]) * self.s)), max(1, round((slot[3] - slot[1]) * self.s)))
            c.line((mark[2] + 3, (mark[1] + mark[3]) / 2), (frame[0] - 4, (frame[1] + frame[3]) / 2), O_KEY, 1.5,
                   0.6 * alpha)
            name = clip.where(t)[0]
            beside = light_ground(clip.picture(name), box) if name else None
            c.round_box(frame, 6, beside or O_BG, None, alpha=alpha)
            put(c, clip.cut(t, box, px), slot, alpha, exact=True)
            c.round_box((frame[0] - 3, frame[1] - 3, frame[2] + 3, frame[3] + 3), 6, None, O_KEY, 2.0, alpha)
        said = light_stack_said(note)
        y = LIGHT_INSET_Y + plan.inset_h + LIGHT_STATE_GAP
        for line in wrap(said.text if said is not None else part.caption, font(22, bold=True), width):
            c.text((LIGHT_X, y), line, 22, bold=True, colour=O_INK, alpha=alpha)
            y += 30
        if part.footer:  # (where the background work was cut: its seconds, under the words)
            c.text((LIGHT_X, y + LIGHT_LATER_GAP), part.footer, 20, bold=True, colour=O_KEY, alpha=alpha)

    def draw_light_sbs(self, c: Canvas, plan: LightPlan, part: LightPart, u: float, alpha: float) -> None:
        """Scene 1 with both takes (`light_sbs`): the GPU take's spread at the left and the processor's at the right
        (LIGHT_SBS_SLOTS, each fitted, never past MAX_ZOOM), in real time from the same moment after each one's turn,
        each framed - green once its screen is done -, over each its column's name and its stopwatch from its turn
        (stopped, green, at its screen done), under each its first bubble's and its screen done's seconds as they come
        (faint "-" before, coming up in LIGHT_MARK_S); across the frame under them the words of the moment
        (`LightPart.said`), a mark of the side they speak of at their left."""
        du = u - part.from_u
        for show, slot in zip(part.shows, LIGHT_SBS_SLOTS):
            turn = show.turns[0]
            t = show.clock(du)
            clip, _ground = plan.windows[show.take]
            spread = (plan.spreads or {}).get(show.take) or clip.ground()
            w, h = max(1.0, spread[2] - spread[0]), max(1.0, spread[3] - spread[1])
            k = min((slot[2] - slot[0]) / w, (slot[3] - slot[1]) / h, MAX_ZOOM)
            a0, a1 = (slot[0] + slot[2] - w * k) / 2, (slot[1] + slot[3] - h * k) / 2
            b0, b1 = a0 + w * k, a1 + h * k
            px = (max(1, round((b0 - a0) * self.s)), max(1, round((b1 - a1) * self.s)))
            put(c, clip.cut(t, spread, px), (a0, a1, b0, b1), alpha, exact=True)
            value, stopped = turn.clock(t)
            c.round_box((a0 - 3, a1 - 3, b0 + 3, b1 + 3), 4, None, SPEED_GREEN if stopped else (96, 102, 114),
                        3.0 if stopped else 2.0, alpha)
            c.text((slot[0], LIGHT_SBS_LABEL_Y), plan.name_of(show.take), 22, bold=True, colour=O_INK, alpha=alpha,
                   anchor="lm")
            colour = SPEED_GREEN if stopped else O_KEY
            x1 = slot[2]
            c.round_box((x1 - LIGHT_SBS_CLOCK_W, LIGHT_SBS_LABEL_Y - 19, x1, LIGHT_SBS_LABEL_Y + 19), 8, (14, 16, 20),
                        outline=colour, width=2, alpha=0.94 * alpha)
            c.text((x1 - 12, LIGHT_SBS_LABEL_Y), f"{value:.1f} s", 26, bold=True, colour=colour, alpha=alpha,
                   anchor="rm")
            c.text((x1 - LIGHT_SBS_CLOCK_W - 10, LIGHT_SBS_LABEL_Y), SAID["speed_clock"].text, 14, colour=O_DIM,
                   alpha=alpha, anchor="rm")

            def lit(moment: float | None) -> float:
                return 0.0 if moment is None else ease(ramp(t, moment, moment + LIGHT_MARK_S * 1000.0))

            marks = ((turn.first_t, turn.first_s, SAID["light_first"].text, O_SHOT, 0.0),
                     (turn.done_t, turn.done_s, SAID["light_done_two" if turn.spread else "light_done"].text,
                      SPEED_GREEN, LIGHT_SBS_DONE_X))
            for moment, s, label, accent, dx in marks:
                on = lit(moment)
                value_text = f"{s:.1f} s" if on > 0.0 and s is not None else "-"
                x = slot[0] + dx
                c.text((x, LIGHT_SBS_MARKS_Y), value_text, 22, bold=True, colour=accent if on > 0.0 else O_FAINT,
                       alpha=alpha)
                c.text((x + max(text_width(value_text, font(22, bold=True)), 64.0) + 10, LIGHT_SBS_MARKS_Y + 5), label,
                       17, colour=O_INK if on > 0.0 else O_FAINT, alpha=alpha)
        for say, much in part.said(du):
            a = alpha * much
            c.round_box((LIGHT_SBS_SLOTS[0][0], LIGHT_SBS_SAY_Y[0] - 2, LIGHT_SBS_SLOTS[0][0] + 5,
                         LIGHT_SBS_SAY_Y[1] + LIGHT_SBS_SAY_SIZES[1] + 4), 2, say.colour, alpha=a)
            c.text((LIGHT_SBS_SLOTS[0][0] + 18, LIGHT_SBS_SAY_Y[0]), say.text, LIGHT_SBS_SAY_SIZES[0], bold=True,
                   colour=O_INK, alpha=a)
            if say.under:
                c.text((LIGHT_SBS_SLOTS[0][0] + 18, LIGHT_SBS_SAY_Y[1]), say.under, LIGHT_SBS_SAY_SIZES[1],
                       colour=O_DIM, alpha=a)

    def draw_light_cpu(self, c: Canvas, plan: LightPlan, part: LightPart, u: float, alpha: float) -> None:
        """The processor's scene: its single turn whole, at the left in real time, and at the right its column's name,
        the stopwatch from the turn, and as they come the first bubble marked ("First bubble: 1.2 s", "on the
        processor alone"), the reading on while the rest fills in, and the screen done ("Two pages: 21.0 s") with
        its lines lettered; each faint before its moment, coming up with its box in LIGHT_MARK_S."""
        show = part.shows[0]
        turn = show.turns[0]
        t = show.clock(u - part.from_u)
        self.light_show(c, plan, show.take, t, LIGHT_SLOT, alpha)
        width = OPENING_SIZE[0] - LIGHT_X - 36
        c.text((LIGHT_X, LIGHT_CAPTION_Y), part.caption, 22, bold=True, colour=O_INK, alpha=alpha)
        value, stopped = turn.clock(t)
        self.light_stopwatch(c, LIGHT_X, LIGHT_CPU_CLOCK_Y, value, stopped, alpha)

        def lit(moment: float | None) -> float:
            return 0.0 if moment is None else ease(ramp(t, moment, moment + LIGHT_MARK_S * 1000.0))

        first, done = lit(turn.first_t), lit(turn.done_t)
        right = OPENING_SIZE[0] - 24
        key = "light_cpu_two" if turn.spread else "light_cpu_page"
        rows = ((LIGHT_CPU_FIRST_Y, first, O_SHOT, SAID["light_cpu_first"].text, turn.first_s,
                 SAID["light_cpu_alone"].text, 20, O_INK),
                (LIGHT_CPU_DONE_Y, done, SPEED_GREEN, SAID[key].text, turn.done_s,
                 SAID["light_regions"].text.replace("{n}", str(turn.regions)) if turn.regions else "", 16, O_DIM))
        for y, moment, colour, words, s, under, size, ink in rows:
            if moment > 0.0:
                c.round_box((LIGHT_X - 14, y - 12, right, y + 84), 12, colour, alpha=0.16 * moment * alpha)
                c.round_box((LIGHT_X - 14, y - 12, LIGHT_X - 8, y + 84), 3, colour, alpha=moment * alpha)
            value = f"{s:.1f} s" if moment > 0.0 and s is not None else "–"
            c.text((LIGHT_X, y), words.replace("{s} s", value), 30, bold=True,
                   colour=colour if moment > 0.0 else O_FAINT, alpha=alpha)
            c.text((LIGHT_X, y + 44), under, size, colour=ink, alpha=alpha * moment)
        y = LIGHT_CPU_READ_Y
        for line in wrap(SAID["light_cpu_read"].text, font(20), width):
            c.text((LIGHT_X, y), line, 20, colour=O_INK, alpha=alpha * first)
            y += 27

    def compare_words(self, fid: str) -> tuple[list[tuple[str, bool]], list[tuple[str, bool]]]:
        """The compare beat's line before and after as the take noted them, word by word (`changed_words`)."""
        if fid not in self._compare_words:
            facts = self.compare[fid].facts
            self._compare_words[fid] = changed_words(str(facts.get("answer_before") or ""),
                                                     str(facts.get("answer_after") or ""))
        return self._compare_words[fid]

    def said(self, c: Canvas, words: Sequence[tuple[str, bool]], colour: Sequence[int], box: Sequence[float],
             alpha: float, sizes: Sequence[int] | None = None, most: int = 2, dim: bool = False) -> None:
        """*words* (`changed_words`) set in the middle of *box* (`said_lines`): the words that changed bold, in
        *colour* and underlined, the others in the ink (*dim*: greyed)."""
        if not words:
            return
        size, lines = said_lines(words, box[2] - box[0], sizes or COMPARE_SAID_SIZES, most)
        step = size * 1.3
        y = (box[1] + box[3]) / 2 - step * len(lines) / 2
        space = text_width(" ", font(size))
        for line in lines:
            widths = [text_width(w, font(size, bold=changed)) for w, changed in line]
            x = (box[0] + box[2]) / 2 - (sum(widths) + space * (len(line) - 1)) / 2
            for (word, changed), w in zip(line, widths):
                ink = colour if changed else (O_DIM if dim else O_INK)
                c.text((x, y + step / 2), word, size, bold=changed, colour=ink, alpha=alpha, anchor="lm")
                if changed:
                    c.round_box((x, y + step / 2 + size * 0.52, x + w, y + step / 2 + size * 0.52 + 3), 1, colour,
                                alpha=alpha)
                x += w + space
            y += step

    # the beats of tiles
    def draw_row(self, c: Canvas, f: Feature, u: float) -> None:
        x = 40.0
        for (tile, cuts), w in zip(self.tiles[f.id], row_widths(f.tiles)):
            self.draw_tile(c, tile, cuts, (x, ROW_TOP, x + w, ROW_BOTTOM), u)
            x += w + ROW_GAP

    def draw_grid(self, c: Canvas, f: Feature, u: float) -> None:
        tiles = self.tiles[f.id]
        w, h, gap_x, gap_y = 590.0, GRID_H, 20.0, GRID_GAP
        for j, (tile, cuts) in enumerate(tiles):
            col, row = j % 2, j // 2
            x, y = 40.0 + col * (w + gap_x), GRID_TOP + row * (h + gap_y)
            self.draw_tile(c, tile, cuts, (x, y, x + w, y + h), u, pair=True)

    def draw_tile(self, c: Canvas, tile: Tile, cuts: list[Cut], box: Sequence[float], u: float,
                  pair: bool = False) -> None:
        x0, y0, x1, y1 = box
        at = tile_turn(cuts)
        on, p = lit(u, at), pulse(u, at)
        c.round_box(box, 14, O_CARD, None)
        label_y = y1 + 9
        size = 22 if not pair else 21
        if p > 0:
            w = text_width(tile.label.text, font(size, bold=True))
            c.round_box(((x0 + x1) / 2 - w / 2 - 10, label_y - 5, (x0 + x1) / 2 + w / 2 + 10, label_y + size + 11), 8,
                        MARK, alpha=0.2 * p)
        c.text(((x0 + x1) / 2, label_y), tile.label.text, size, bold=True, colour=turn_colour(O_INK, MARK, u, at),
               anchor="ma")
        if tile.note is not None:
            for k, line in enumerate(wrap(tile.note.text, font(14), x1 - x0)):
                c.text(((x0 + x1) / 2, label_y + 34 + 18 * k), line, 14, colour=turn_colour(O_DIM, MARK, u, at),
                       anchor="ma")
        pad = 14.0
        inner = (x0 + pad, y0 + pad, x1 - pad, y1 - pad)
        if pair and len(cuts) >= 2:
            self.draw_pair(c, cuts, inner, u)
        elif len(cuts) >= 2:  # (parts of one dialog, one under the other)
            self.draw_stack(c, cuts, inner, u)
        else:
            self.draw_cut(c, cuts[0], inner, u)
        if on < 1:  # (before its turn the tile is dimmed as its words are)
            c.round_box((x0 + 1, y0 + 1, x1 - 1, y1 - 1), 13, O_CARD, alpha=(1.0 - DIM_INK) * (1.0 - on))
        edge = mix(mix(O_EDGE, MARK, TILE_MARK * on), mix(MARK, (255, 255, 255), 0.3), p)
        c.round_box(box, 14, None, edge, 1.5 + 2.5 * p)

    def draw_cut(self, c: Canvas, cut: Cut, slot: Sequence[float], u: float, anchor: str = "centre"
                 ) -> tuple[float, float, float, float]:
        """*cut* at *u* in *slot* (layout pixels), its ring and the pointer over it where they are on it."""
        sw, sh = slot[2] - slot[0], slot[3] - slot[1]
        box = kept_in(shaped(cut.box, (sw, sh), anchor, cut.zoom), cut.within)
        t = cut.clock(u)
        px = (max(1, round(sw * self.s)), max(1, round(sh * self.s)))
        put(c, cut.clip.cut(t, box, px), slot, 1.0, exact=True)
        k = sw / (box[2] - box[0])

        def on(x: float, y: float) -> tuple[float, float]:
            return slot[0] + (x - box[0]) * k, slot[1] + (y - box[1]) * k

        if cut.ring is not None and u >= cut.last_from():
            a = ease(ramp(u, cut.last_from() + 0.1, cut.last_from() + 0.35))
            r0, r1 = on(cut.ring[0], cut.ring[1]), on(cut.ring[2], cut.ring[3])
            c.round_box((r0[0] - 7, r0[1] - 7, r1[0] + 7, r1[1] + 7), 10, None, MARK, 4.0, a)
        if cut.pointer:
            p = cut.clip.pointer(t)
            if p is not None and box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]:
                draw_pointer(c, on(p[0], p[1]), p[2])
        c.round_box((slot[0] - 1, slot[1] - 1, slot[2] + 1, slot[3] + 1), 4, None, O_EDGE, 1.2)
        return (float(slot[0]), float(slot[1]), float(slot[2]), float(slot[3]))

    def parts_at(self, cuts: Sequence[Cut], width: float, gap: float, zoom: float) -> list[tuple[float, float]]:
        """Each part's width and height (layout pixels) as wide as *width* at most, at *zoom* at most."""
        out = []
        for cut in cuts:
            w, h = cut.box[2] - cut.box[0], cut.box[3] - cut.box[1]
            k = min(zoom, width / w)
            out.append((w * k, h * k))
        return out

    def draw_stack(self, c: Canvas, cuts: list[Cut], inner: Sequence[float], u: float) -> None:
        """Parts of a dialog one under another, centred, each as large as the tile's width lets it be."""
        x0, y0, x1, y1 = inner
        gap = 26.0
        sizes = self.parts_at(cuts, x1 - x0, gap, PART_ZOOM)
        y = (y0 + y1) / 2 - (sum(h for _w, h in sizes) + gap * (len(cuts) - 1)) / 2
        for cut, (w, h) in zip(cuts, sizes):
            self.draw_cut(c, cut, ((x0 + x1) / 2 - w / 2, y, (x0 + x1) / 2 + w / 2, y + h), u)
            y += h + gap

    def draw_pair(self, c: Canvas, cuts: list[Cut], inner: Sequence[float], u: float) -> None:
        """A dialog's parts at the left, one under another and started from their left, the bubble they change at the
        right, an arrow between."""
        x0, y0, x1, y1 = inner
        parts, bubble = cuts[:-1], cuts[-1]
        right_w = (x1 - x0) * 0.36
        left_w = (x1 - x0) - right_w - 64
        gap = 16.0
        sizes = self.parts_at(parts, left_w, gap, PART_ZOOM)
        y = (y0 + y1) / 2 - (sum(h for _w, h in sizes) + gap * (len(parts) - 1)) / 2
        for cut, (w, h) in zip(parts, sizes):
            self.draw_cut(c, cut, (x0, y, x0 + w, y + h), u, anchor="start")
            y += h + gap
        mid = (y0 + y1) / 2
        c.arrow((x0 + left_w + 12, mid), (x1 - right_w - 12, mid), MARK, 4, 13)
        self.draw_cut(c, bubble, (x1 - right_w, y0, x1, y1), u)



GRID_H, GRID_GAP = 242.0, 50.0  # the two by two tiles' height, and the room between their rows (for the labels)
ROW_GAP = 30.0


TILE_MARK = 0.5  # a tile's frame after its turn: this much of the way from its edge colour to the accent


def tile_turn(cuts: Sequence[Cut]) -> float:
    """A tile's turn: when its action begins (seconds into its beat; `staggered`)."""
    return min((cut.delay for cut in cuts), default=0.0)


def staggered(f: Feature, tiles: list[tuple[Tile, list[Cut]]]) -> list[tuple[Tile, list[Cut]]]:
    """The tiles of the beat *f* with their cuts' delays: the first tile's action TILE_FIRST_S into the beat, each next
    one's TILE_STAGGER_S later (in the tiles' order: left to right, the top row first); the beat's last BEAT_STILL_S
    has to be still."""
    out = []
    for j, (tile, cuts) in enumerate(tiles):
        delay = TILE_FIRST_S + TILE_STAGGER_S * j
        cuts = [replace(cut, delay=delay) for cut in cuts]
        if max(cut.ends for cut in cuts) > f.seconds - BEAT_STILL_S + 1e-6:
            raise SystemExit(f"the beat {f.id!r} is too short for its tile {tile.kind!r}: it would still move in "
                             f"the beat's last {BEAT_STILL_S} s")
        out.append((tile, cuts))
    return out


def row_widths(tiles: Sequence[Tile]) -> list[float]:
    """The widths of tiles side by side across the frame (layout pixels), by their weights."""
    room = 1200.0 - ROW_GAP * (len(tiles) - 1)
    total = sum(t.weight for t in tiles) or 1.0
    return [room * t.weight / total for t in tiles]
PART_ZOOM = 1.25  # a part of a dialog is shown at most this much larger than on the screen
def put(c: Canvas, image: Image.Image, box: Sequence[float], alpha: float = 1.0, exact: bool = False) -> None:
    """*image* onto the canvas into *box* (layout pixels): resized to it (or as it is, *exact*: made for it)."""
    x0, y0 = int(round(box[0] * c.s + c.off[0])), int(round(box[1] * c.s + c.off[1]))
    w = max(1, int(round((box[2] - box[0]) * c.s)))
    h = max(1, int(round((box[3] - box[1]) * c.s)))
    im = image if (exact and image.size == (w, h)) else image.convert("RGB").resize((w, h), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"))
    cx0, cy0, cx1, cy1 = max(0, x0), max(0, y0), min(c.w, x0 + w), min(c.h, y0 + h)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    part = a[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
    if alpha >= 0.997:
        c.a[cy0:cy1, cx0:cx1] = part
    else:
        roi = c.a[cy0:cy1, cx0:cx1].astype(np.float32)
        c.a[cy0:cy1, cx0:cx1] = np.clip(roi + (part.astype(np.float32) - roi) * alpha + 0.5, 0, 255).astype(np.uint8)


def draw_pointer(c: Canvas, at: Sequence[float], down: bool, k: float = 1.25) -> None:
    """The pointer, drawn (the intro tool's arrow), *k* times its size, a ring round it while pressed."""
    x, y = float(at[0]), float(at[1])
    shape = [(0, 0), (0, 17), (4, 13), (7, 20), (10, 19), (7, 12), (12, 12)]
    if down:
        c.circle((x, y), 12 * k, MARK, width=2.5)
    c.poly([(x + px * k, y + py * k) for px, py in shape], (255, 255, 255))
    c.poly([(x + px * k, y + py * k) for px, py in shape], (0, 0, 0), width=1.2)


def fence(c: Canvas, box: Sequence[float], name: str) -> None:
    """A dashed fence round *box* (layout pixels), its *name* over its top edge at the left."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    around = 2 * (w + h)

    def at(d: float) -> tuple[float, float]:
        d %= around
        if d < w:
            return x0 + d, y0
        if d < w + h:
            return x1, y0 + d - w
        if d < 2 * w + h:
            return x1 - (d - w - h), y1
        return x0, y1 - (d - 2 * w - h)

    d = 0.0
    while d < around:
        # (a dash round a corner is drawn as two)
        ends = sorted({d, min(d + 12.0, around)} | {e for e in (w, w + h, 2 * w + h) if d < e < d + 12.0})
        for a, b in zip(ends, ends[1:]):
            c.line(at(a), at(b - 1e-6), O_FENCE, 3)
        d += 22.0
    face = font(15, bold=True)
    c.poly([(x0 + 12, y0 - 12), (x0 + 28 + text_width(name, face), y0 - 12), (x0 + 28 + text_width(name, face),
                                                                            y0 + 12), (x0 + 12, y0 + 12)], O_BG)
    c.text((x0 + 20, y0), name, 15, bold=True, colour=O_FENCE, anchor="lm")


def sheet(c: Canvas, at: Sequence[float], k: float, alpha: float = 1.0) -> None:
    """A page, drawn small (white, a few lines on it), its middle at *at*, *k* times its size."""
    x, y = float(at[0]), float(at[1])
    w, h = 26 * k, 34 * k
    c.round_box((x - w / 2, y - h / 2, x + w / 2, y + h / 2), 3 * k, (240, 242, 246), alpha=alpha)
    for j in range(4):
        yy = y - h / 2 + h * (0.24 + 0.17 * j)
        c.line((x - w * 0.3, yy), (x + w * (0.3 if j < 3 else 0.05), yy), (150, 156, 168), 2.0 * k, alpha=alpha)


def with_credit(image: Image.Image, s: float, off: tuple[float, float]) -> Image.Image:
    """*image* with the dataset's credit where the opening has it."""
    c = Canvas(image.size, s, off)
    c.a[:] = np.asarray(image.convert("RGB"))
    c.text((OPENING_SIZE[0] - 18, OPENING_SIZE[1] - 12), CREDIT, CREDIT_SIZE, colour=O_CREDIT, anchor="rd")
    return c.image()


# the background beat: the moments of its recording (`features-record --beat background`, its scene
# ``background``), cut close round the viewer's page and the right pane beside it
BEHIND_SCENE = "background"
BEHIND_SLOT = (48.0, 132.0, 686.0, 692.0)  # the page and the right pane are fitted in here (their shape kept)
BEHIND_STEPS_GAP, BEHIND_STEPS_Y = 44.0, 190.0  # the steps: this far right of the picture, from this high
BEHIND_GAP = 14.0  # the right pane's cut and the page's, this far apart (on the screen, the viewer's ground is between)
BEHIND_TURN_S = (1.2, 0.45)  # the pages turned are shown this long in all, each at most the second, from just
# before the window shows its new page
BEHIND_SHOW_S = (0.16, 0.26)  # the page on show half lettered, then lettered
BEHIND_BACK_S = 0.5  # the turn back at the least: the key, and the page there - in real time until it is lettered,
# however long that took (`behind_plan`) - then held for the beat's still end, BEAT_STILL_S
BEHIND_BAR_MIN_S = 0.1  # a bar filled is shown this long at least (where more filled than that leaves room for, some
# are left out, evenly)
O_BEHIND = (72, 190, 120)  # the pages turned past
O_BACK = O_VIOLET  # the page turned back to


@dataclass
class BehindPlan:
    """The background beat's cuts of its recording - the page on show (*cut*) and the right pane beside it
    (*side_cut*, or none), at the same moments, each close round its box (the copy's pixels) -, its parts ("turning",
    "on_show", "behind", "back") as (from, to) seconds into the beat, and when a page was turned in it (seconds)."""

    cut: Cut
    side_cut: Cut | None
    parts: dict[str, tuple[float, float]]
    presses: list[float]
    backs: tuple[tuple[float, float], ...] = ()  # each page turned back to: when it is lettered (seconds into the
    # beat) and how long after its turn, measured in the recording (ms); shown under the last step (none in the beat)

    @property
    def page(self) -> tuple[float, float, float, float]:
        return self.cut.box

    @property
    def side(self) -> tuple[float, float, float, float] | None:
        return None if self.side_cut is None else self.side_cut.box


def frame_after(clips: Any, t: float) -> float | None:
    """When the window's first picture taken after *t* (ms) was taken (one that was not the one before again)."""
    last = clips.src.frame_at(t)
    for ft, name in clips.src.frames:
        if ft > t + 20.0 and name != last:
            return float(ft)
    return None


def small_grey(clips: Any, t: float, box: Sequence[float]) -> np.ndarray:
    """The window's picture in *box* (screen pixels) at *t* (ms), small and grey, to tell pictures apart."""
    return np.asarray(clips.cut(t, box, (64, 64)).convert("L"), np.float32)


def picture_change(clips: Any, t0: float, t1: float, box: Sequence[float], threshold: float = 6.0) -> float | None:
    """The first moment after *t0* (up to *t1*, ms) the window's picture in *box* (screen pixels) differs from what it
    was at *t0*: a new page on show."""
    before, last = small_grey(clips, t0, box), clips.src.frame_at(t0)
    for ft, name in clips.src.frames:
        if not t0 < ft <= t1 or name == last:
            continue
        last = name
        if float(np.abs(small_grey(clips, ft, box) - before).mean()) > threshold:
            return float(ft)
    return None


def lettered_at(clips: Any, t0: float, t1: float, box: Sequence[float], final: float) -> float | None:
    """The first moment from *t0* (up to *t1*, ms) the window's picture in *box* (screen pixels) is as it is at *final*
    (within BEHIND_SAME_PAGE): the page turned back to, lettered."""
    want, last = small_grey(clips, final, box), None
    for ft, name in clips.src.frames:
        if not t0 <= ft <= t1 or name == last:
            continue
        last = name
        if float(np.abs(small_grey(clips, ft, box) - want).mean()) <= BEHIND_SAME_PAGE:
            return float(ft)
    return None


def forward(segments: Sequence[tuple[float, float]]) -> tuple[tuple[float, float], ...]:
    """*segments* with each one's start moved on to where the one before it ends, where it would show that again."""
    out: list[tuple[float, float]] = []
    for start, seconds in segments:
        if out:
            start = max(start, out[-1][0] + out[-1][1] * 1000.0)
        out.append((float(start), float(seconds)))
    return tuple(out)


def behind_plan(clips: Any, seconds: float) -> BehindPlan:
    """The background beat's moments in its recording *clips* (`WindowClips`; `features-record --beat background`),
    *seconds* in all: each page turned (from just before the viewer showed its new page), the page on show half
    lettered and lettered, the right pane as the pages turned past went down (from the picture before each step of
    its count), then the turn back and the page there lettered, held for the beat's last BEAT_STILL_S. The turn back
    is shown in real time from the key to the page lettered, nothing of it cut: in 2.0.0 the lettering of a page done
    behind the reader fills in as the window draws it (on the stand-in, 2026-12-04: its first bubble 0.18 s after the
    turn, the page 1.6 s, no request to the translator). A page that took longer than BEHIND_AT_ONCE_MS from the
    turn to its lettering, or whose wait leaves the count no room, makes no beat."""
    scene = BEHIND_SCENE
    beats = clips.beats.get(scene, {})
    meta = clips.src.meta

    def m(name: str) -> float:
        got = beats.get(name)
        if got is None:
            raise SystemExit(f"the background recording noted no {name!r}: record it again")
        return float(got)

    page = grown(clips.need(scene, "page", last=False), 4.0)
    side = clips.box(scene, "side", last=False)
    turns = sorted(int(k.split("_")[1]) for k in beats if re.fullmatch(r"turn_\d+", k))
    if not turns:
        raise SystemExit("the background recording turned no page")
    segments: list[tuple[float, float]] = []
    parts: dict[str, tuple[float, float]] = {}
    presses: list[float] = []
    u = 0.0
    each = min(BEHIND_TURN_S[1], BEHIND_TURN_S[0] / len(turns))
    for k in turns:
        t = m(f"turn_{k}")
        shown_at = picture_change(clips, t, t + 1500.0, page) or t + 200.0
        segments.append((shown_at - 140.0, each))
        presses.append(u)
        u += each
    parts["turning"] = (0.0, u)
    shown, last_turn = m("shown"), m(f"turn_{turns[-1]}")
    fills = sorted(float(t) for t, n in meta.get("fill", []) if last_turn <= float(t) <= shown and int(n) > 0)
    half = fills[len(fills) // 2] if fills else shown - 1500.0
    a, b = BEHIND_SHOW_S
    start = u
    segments += [(half - 80.0, a), (shown - 220.0, b)]
    u += a + b
    parts["on_show"] = (start, u)
    back, result = m("back_1"), m("back_shown_1")
    back_shown = picture_change(clips, back, result + 1000.0, page) or result
    lettered = lettered_at(clips, back_shown, result + 1000.0, page, result + 400.0)
    back_s = BEHIND_BACK_S if lettered is None else max(BEHIND_BACK_S, (lettered + 40.0 - (back - 60.0)) / 1000.0)
    if (back_shown - back > BEHIND_AT_ONCE_MS or lettered is None or lettered - back > BEHIND_AT_ONCE_MS
            or seconds - u - back_s - BEAT_STILL_S < BEHIND_BAR_MIN_S):
        # (a page that long without its lettering was not done behind the reader; the beat shows the turn back in
        # real time, and it would not fit)
        raise SystemExit(f"the page turned back to took {(result - back) / 1000:.1f} s to show lettered: it was not "
                         "done behind the reader; record the beat again")
    room = seconds - u - back_s - BEAT_STILL_S
    counts = sorted(([float(t), int(lines)] for t, _pages, lines in meta.get("backlog", [])), key=lambda r: r[0])
    filled = [t for (t, lines), (_t0, before) in zip(counts[1:], counts[:-1])
              if lines < before and shown - 500.0 < t <= back]  # (each step down of the lines to go)
    fit = max(1, min(len(filled), int(room / BEHIND_BAR_MIN_S + 1e-9)))
    picked = [filled[round(i * (len(filled) - 1) / max(1, fit - 1))] for i in range(fit)] if filled else []
    start = u
    if picked:
        each = room / len(picked)
        for t in picked:  # (the picture before the count went down, then the one after)
            seen = frame_after(clips, t) or t + 100.0
            segments.append((seen - each * 400.0, each))
    else:
        segments.append((m("behind") - room * 1000.0, room))
    u += room
    parts["behind"] = (start, u)
    start = u
    segments.append((back - 60.0, back_s))  # (the turn and the page lettered, in real time)
    presses.append(u)
    parts["back"] = (start, seconds)
    segments = list(forward(segments))
    return BehindPlan(Cut(clips, page, tuple(segments), pointer=False),
                      None if side is None else Cut(clips, side, tuple(segments), pointer=False), parts, presses)


# The drawn beat's composition: the page's cut at the left, the steps and the region editor's part at the right, the
# page before and after one above the other at the end.
DRAWN_SCENE = "drawn"
DRAWN_PAGE_SLOT = (40.0, 132.0, 780.0, 660.0)  # the cut of the page close round the drawn word fills this
DRAWN_HALVES = ((40.0, 132.0, 780.0, 390.0), (40.0, 402.0, 780.0, 660.0))  # ... the page before and after, at the end
DRAWN_STEPS_X, DRAWN_STEPS_Y, DRAWN_STEPS_W, DRAWN_STEPS_GAP = 812.0, 146.0, 384.0, 22.0  # the steps: where, their
# words wrapped this wide, this far apart
DRAWN_EDITOR_SLOT = (812.0, 486.0, 1240.0, 664.0)  # the region editor's part in use, under the steps
DRAWN_COLOURS = (O_KEY, O_GREEN, O_SHOT, O_VIOLET, O_KEY)  # the steps' (the frame, the ERASE layer's, ...)
DRAWN_CLOSE = (30.0, 0.12)  # the page's cut shows this many pixels and this much of the word's larger side round it
DRAWN_HALF_PAD = (16.0, 0.05)  # ... and the pictures before and after
DRAWN_SPLIT_IN_S = 0.5  # the page before and after come in over the cut in this long
# Each moment of the beat, one after another, in real time (`drawn_plan`): the moment the recording noted, shown from
# this many ms before it, for this many seconds; the region editor's part shown meanwhile (a box the recording noted,
# or none: the editor is not open); the step whose turn it begins (or none). A change in the editor is shown as it is
# made, then again from just before the page followed it (`page_follows`): the wait between, which the erase's model
# takes, is left out.
DrawnMoment = tuple[str, float, float, str | None, str | None]  # (`DRAWN_SHOW`'s rows)
DRAWN_SHOW: tuple[DrawnMoment, ...] = (
    ("before", -200.0, 1.3, None, None),  # the page as the viewer shows it (Reader mode, no box on it)
    ("drawing", 250.0, 1.45, None, "frame"),  # the rectangle dragged round the word (1 s) and let go
    ("read", 150.0, 1.3, None, None),  # the region read, translated and lettered by the program itself
    ("opened", 150.0, 1.0, "kind", None),  # its editor open: its Kind, as the program found it
    ("erase", 550.0, 0.8, "erase", "erase"),  # Erase: Redraw the picture chosen ...
    ("erased", 100.0, 1.2, "erase", None),  # ... the page followed
    ("typing", 650.0, 1.7, "text", "type"),  # the program's translation selected, the word typed in its place ...
    ("retyped", 100.0, 1.0, "text", None),  # ... the page followed
    ("effects", 550.0, 0.8, "effects", "effects"),  # a preset chosen ...
    ("styled", 100.0, 1.0, "effects", None),  # ... the page followed
    ("adjust_go", 150.0, 0.8, "adjust_btn", None),  # Adjust... pressed
    ("width_go", 100.0, 1.9, "shape_row", None),  # the letters' width stepped, the page following each step
    ("skew_go", 100.0, 1.2, "shape_row", None),  # ... their skew
    ("tremble_go", 100.0, 1.9, "treatment_row", None),  # ... the tremble's strength
    ("adjusted", 300.0, 0.5, "treatment_row", None),
    ("format_go", 100.0, 0.9, "format", None),  # Bold pressed ...
    ("formatted", 300.0, 0.8, "format", None),  # ... the page followed, the size automatic
    ("size_go", 100.0, 1.1, "format", None),  # (DRAWN_OPTIONAL) the size's Auto unticked and a size typed ...
    ("sized", 300.0, 0.7, "format", None),  # ... the page followed
    ("save", 450.0, 0.6, "save", "save"),  # Save pressed
    ("done", 100.0, 1.2, None, None),  # the editor closed, Reader mode: the finished page with no box on it
)
DRAWN_OPTIONAL = ("size_go", "sized")  # moments shown only where the take noted them: the size typed by hand, where
# the automatic one did not fill the place (``size_typed``)


def drawn_moments(noted: Container[str] | None = None) -> tuple[DrawnMoment, ...]:
    """The moments of `DRAWN_SHOW` a recording that *noted* these moments shows: all but those of DRAWN_OPTIONAL it
    did not note (None: all of them, the longest the beat can be)."""
    return tuple(m for m in DRAWN_SHOW if noted is None or m[0] not in DRAWN_OPTIONAL or m[0] in noted)


@dataclass
class DrawnPlan:
    """The cuts of the recording of a beat of the region editor (the drawn beat's, the compare beat's;
    `editor_beat_plan`): the page close round the region (*page*: all the beat's moments, its segments), the region
    editor's part shown (*editor*: from, to - seconds into the beat - and the box, or None), the steps' parts (*parts*:
    from, to), where the page before and after come in (*split_at*), the moments (ms) of the pictures before and after
    and the box they are cut to (*half*), what the recording says of the take (*facts*: numbers and ids only) and the
    region's box (*mark*, the copy's pixels)."""

    page: Cut
    editor: list[tuple[float, float, tuple[float, float, float, float] | None]]
    parts: dict[str, tuple[float, float]]
    split_at: float
    before_t: float
    after_t: float
    half: tuple[float, float, float, float]
    facts: dict[str, Any]
    mark: tuple[float, float, float, float] | None = None  # the region the beat is about (the copy's pixels)

    def editor_at(self, u: float) -> tuple[float, float, float, float] | None:
        """The box of the region editor's part shown *u* seconds into the beat, or None."""
        return next((box for a, b, box in self.editor if a <= u < b), None)


def drawn_timeline(moments: Sequence[DrawnMoment] = DRAWN_SHOW) -> tuple[list[float], float]:
    """Where each of *moments* (`drawn_moments`; all of `DRAWN_SHOW`, the longest the beat can be) begins (seconds
    into the beat), and where the page before and after come in (after the last)."""
    starts, u = [], 0.0
    for _beat, _lead, seconds, _cut, _part in moments:
        starts.append(round(u, 6))
        u += seconds
    return starts, round(u, 6)


def drawn_plan(clips: Any, seconds: float) -> DrawnPlan:
    """The drawn beat's moments in its recording *clips* (`WindowClips`; `features-record --beat drawn`), *seconds*
    in all: each of `DRAWN_SHOW` in real time from the moment the recording noted (where it would show again what the
    one before showed, from where that one ends), the page close round the word the region was added on (DRAWN_CLOSE,
    kept on the page); then the page before (Reader mode, before anything was done) and after (Reader mode, saved), cut
    alike, one above the other, to the beat's end. A recording that noted none of a moment it needs makes no beat."""
    return editor_beat_plan(clips, seconds, DRAWN_SCENE, drawn_moments(clips.beats.get(DRAWN_SCENE, {})),
                            DRAWN_PARTS, DRAWN_PAGE_SLOT, DRAWN_CLOSE, DRAWN_HALVES[0], DRAWN_HALF_PAD, "word_changed")


def editor_beat_plan(clips: Any, seconds: float, scene: str, moments: Sequence[DrawnMoment], steps: Sequence[str],
                     page_slot: Sequence[float], close_pad: tuple[float, float], half_slot: Sequence[float],
                     half_pad: tuple[float, float], changed: str,
                     part_box: Callable[[Any, str], tuple[float, float, float, float]] | None = None,
                     lettered: str = "") -> DrawnPlan:
    """A beat of the region editor (the drawn beat's, `drawn_plan`, and the compare beat's, `compare_plan`) from its
    recording *clips* (the scene *scene*), *seconds* in all: each of *moments* in real time from the moment the
    recording noted (where it would show again what the one before showed, from where that one ends), with the box of
    the editor's part it names (*part_box*: how a part's box is made of the boxes noted, else the one noted last), the
    steps *steps* each from its moment to the next one's, the last to the page before and after; the page close round
    the region the recording noted (*close_pad*, shaped as *page_slot*, kept on the page), the pictures before (the
    moment ``before``) and after (``after``) cut alike round it (*half_pad*, shaped as *half_slot*), and the take's
    facts with *changed*: how much the region's place differs between them (0-255: nothing done, about 0). Where the
    recording noted the page's lettered regions (*lettered*: what they were noted as), both cuts are made so that none
    of them is cut through (`clean_crop`; the facts say how many still are: ``close_cuts``, ``half_cuts``). A recording
    that noted none of a moment it needs makes no beat."""
    beats = clips.beats.get(scene, {})

    def m(name: str) -> float:
        got = beats.get(name)
        if got is None:
            raise SystemExit(f"the {scene} beat's recording noted no {name!r}: record it again")
        return float(got)

    region = clips.need(scene, "region")
    page = clips.page_box_at(0.0)
    starts, split_at = drawn_timeline(moments)
    if split_at + DRAWN_SPLIT_IN_S + BEAT_STILL_S > seconds + 1e-9:
        raise SystemExit(f"the {scene} beat's moments take {split_at:.2f} s: no room for the page before and after in "
                         f"{seconds:.2f} s")
    segments, editor, parts = [], [], {}
    for (beat, lead, show, cut, part), at in zip(moments, starts):
        segments.append((m(beat) - lead, show))
        box = None if cut is None else part_box(clips, cut) if part_box is not None else clips.need(scene, cut)
        editor.append((at, at + show, box))
        if part is not None:
            parts[part] = (at, at)
    turns = [parts[p][0] for p in steps]
    for p, end in zip(steps, [*turns[1:], split_at]):
        parts[p] = (parts[p][0], end)
    close = shaped(grown(region, *close_pad), (page_slot[2] - page_slot[0], page_slot[3] - page_slot[1]))
    half = kept_in(shaped(grown(region, *half_pad), (half_slot[2] - half_slot[0], half_slot[3] - half_slot[1])), page)
    others = clips.boxes_of(scene, lettered) if lettered else []
    if others:
        close = clean_crop(kept_in(close, page), region, others, page, (page_slot[2] - page_slot[0]) / MAX_ZOOM)
        half = clean_crop(half, region, others, page, (half_slot[2] - half_slot[0]) / COMPARE_HALF_MOST_ZOOM)
    before_t, after_t = m("before") + 300.0, m("after") + 300.0
    facts = dict(clips.src.meta.get(scene) or {})
    a, b = small_grey(clips, before_t, region), small_grey(clips, after_t, region)
    facts[changed] = round(float(np.abs(a - b).mean()), 1)
    if others:
        facts["close_cuts"], facts["half_cuts"] = (sum(cuts_through(box, o) for o in others_of(region, others))
                                                   for box in (close, half))
    return DrawnPlan(Cut(clips, close, forward(segments), within=page), editor, parts, split_at, before_t, after_t,
                     half, facts, region)


def others_of(region: Sequence[float], lettered: Sequence[Sequence[float]]) -> list[Sequence[float]]:
    """The lettered regions but *region* itself (a box sharing more than half of the smaller one with it)."""
    def area(b: Sequence[float]) -> float:
        return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])

    out = []
    for b in lettered:
        shared = area((max(b[0], region[0]), max(b[1], region[1]), min(b[2], region[2]), min(b[3], region[3])))
        if shared <= 0.5 * max(1.0, min(area(b), area(region))):
            out.append(b)
    return out


def cuts_through(crop: Sequence[float], box: Sequence[float]) -> bool:
    """Whether the edge of *crop* runs through *box* (a lettered region): more than CLEAN_TOUCH of it on each side."""
    inside = all(box[k] >= crop[k] - CLEAN_TOUCH for k in (0, 1)) and all(box[k] <= crop[k] + CLEAN_TOUCH
                                                                         for k in (2, 3))
    apart = (box[2] <= crop[0] + CLEAN_TOUCH or box[0] >= crop[2] - CLEAN_TOUCH or box[3] <= crop[1] + CLEAN_TOUCH
             or box[1] >= crop[3] - CLEAN_TOUCH)
    return not inside and not apart


CLEAN_SCALES = (1.0, 0.94, 1.08, 0.88, 1.16, 0.82, 1.25, 0.76, 1.35, 1.5, 1.7, 1.9)  # `clean_crop` tries these sizes
CLEAN_SHIFTS = (0.0, -0.08, 0.08, -0.16, 0.16, -0.24, 0.24, -0.32, 0.32)  # ... moved this much of its size


def clean_crop(crop: Sequence[float], region: Sequence[float], lettered: Sequence[Sequence[float]],
               bounds: Sequence[float] | None, least_w: float = 0.0) -> tuple[float, float, float, float]:
    """*crop* (a cut of the page round *region*, the copy's pixels) made one that runs through no other lettered
    region of *lettered* (`cuts_through`: its edge through the region's text): of *crop*'s shape, as near its size and
    place as can be - larger to take such a region whole, smaller or moved to leave it out (CLEAN_SCALES,
    CLEAN_SHIFTS) -, kept on *bounds* (one no larger than them first), *region* in it with CLEAN_MARGIN round it,
    never narrower than *least_w*. Where every one tried still cuts one, the one that cuts the fewest."""
    others = others_of(region, lettered)
    x0, y0, x1, y1 = (float(v) for v in crop)
    w0, h0, cx, cy = x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2
    need = grown(region, CLEAN_MARGIN)
    best: tuple[tuple[int, int, float], tuple[float, float, float, float]] | None = None
    for scale in CLEAN_SCALES:
        w, h = w0 * scale, h0 * scale
        if w < least_w - 1e-6:
            continue
        for dx in CLEAN_SHIFTS:
            for dy in CLEAN_SHIFTS:
                box = kept_in((cx + dx * w - w / 2, cy + dy * h - h / 2, cx + dx * w + w / 2, cy + dy * h + h / 2),
                              bounds)
                if not (box[0] <= need[0] and box[1] <= need[1] and box[2] >= need[2] and box[3] >= need[3]):
                    continue
                beyond = bounds is not None and (box[2] - box[0] > bounds[2] - bounds[0] + 1e-6
                                                 or box[3] - box[1] > bounds[3] - bounds[1] + 1e-6)
                key = (sum(cuts_through(box, o) for o in others), int(beyond),
                       abs(math.log(scale)) + 0.6 * math.hypot(dx, dy))
                if best is None or key < best[0]:
                    best = (key, box)
    return best[1] if best is not None else (x0, y0, x1, y1)


def changed_words(before: str, after: str) -> tuple[list[tuple[str, bool]], list[tuple[str, bool]]]:
    """The words of the line *before* and *after*, each with whether it is one that differs between them (compared a
    word at a time, case and the marks at a word's ends aside: `difflib.SequenceMatcher`)."""
    import difflib

    a, b = str(before or "").split(), str(after or "").split()

    def key(word: str) -> str:
        return word.strip(".,!?;:\"'()[]-").lower()

    marks_a, marks_b = [True] * len(a), [True] * len(b)
    match = difflib.SequenceMatcher(None, [key(w) for w in a], [key(w) for w in b], autojunk=False)
    for tag, i1, i2, j1, j2 in match.get_opcodes():
        if tag == "equal":
            marks_a[i1:i2] = [False] * (i2 - i1)
            marks_b[j1:j2] = [False] * (j2 - j1)
    return list(zip(a, marks_a)), list(zip(b, marks_b))


def changed_span(words: Sequence[tuple[str, bool]]) -> list[tuple[str, bool]]:
    """*words* (`changed_words`) from the first that changed to the last that did (none where none did)."""
    at = [i for i, (_w, changed) in enumerate(words) if changed]
    return list(words[at[0]:at[-1] + 1]) if at else []


def changed_gist(words: Sequence[tuple[str, bool]], width: float, sizes: Sequence[int]) -> list[tuple[str, bool]]:
    """What of *words* (`changed_words`) the band over the page's cut shows on its one line *width* wide: the span
    from the first word that changed to the last (`changed_span`) where it fits at the last of *sizes*; else the words
    that changed each with the word just before it, "..." for the others between them (so that no word that changed
    is the one left out at the line's end)."""
    span = changed_span(words)
    size = sizes[-1]

    def width_of(line: Sequence[tuple[str, bool]]) -> float:
        return sum(text_width(w, font(size, bold=c)) for w, c in line) + text_width(" ", font(size)) * (len(line) - 1)

    if width_of(span) <= width:
        return span
    kept = {i for i, (_w, changed) in enumerate(span) if changed}
    kept |= {i - 1 for i in kept if i > 0}
    gist: list[tuple[str, bool]] = []
    for i, word in enumerate(span):
        if i in kept:
            gist.append(word)
        elif not gist or gist[-1] != ("...", False):
            gist.append(("...", False))
    return gist


def said_lines(words: Sequence[tuple[str, bool]], width: float, sizes: Sequence[int] | None = None,
               most: int = 2) -> tuple[int, list[list[tuple[str, bool]]]]:
    """*words* (`changed_words`: the words that changed bold) set in lines *width* wide: the first of *sizes*
    (COMPARE_SAID_SIZES) that takes them in *most* lines, else the last with the words that do not fit left out and
    "..." at the end."""
    def lines_at(size: int) -> list[list[tuple[str, bool]]]:
        lines: list[list[tuple[str, bool]]] = [[]]
        used, space = 0.0, text_width(" ", font(size))
        for word, changed in words:
            w = text_width(word, font(size, bold=changed))
            if lines[-1] and used + space + w > width:
                lines.append([])
                used = 0.0
            used += (space if lines[-1] else 0.0) + w
            lines[-1].append((word, changed))
        return lines

    for size in sizes or COMPARE_SAID_SIZES:
        lines = lines_at(size)
        if len(lines) <= most:
            return size, lines
    sizes = sizes or COMPARE_SAID_SIZES
    lines = lines_at(sizes[-1])[:most]
    lines[-1] = [*lines[-1][:-1], ("...", False)]
    return sizes[-1], lines


def slot_point(cut: Cut, slot: Sequence[float], point: Sequence[float]) -> tuple[float, float]:
    """Where *point* (the copy's pixels) of *cut* is in *slot* (layout pixels), as `FeatureRun.draw_cut` puts the cut
    there."""
    sw, sh = slot[2] - slot[0], slot[3] - slot[1]
    box = kept_in(shaped(cut.box, (sw, sh), "centre", cut.zoom), cut.within)
    k = sw / (box[2] - box[0])
    return slot[0] + (float(point[0]) - box[0]) * k, slot[1] + (float(point[1]) - box[1]) * k


# The compare beat's composition: the page's cut round the line at the left (a bubble is taller than wide), the steps
# at the right and the region editor's part in use under them, larger than the drawn beat's so that the rows' words
# can be read in the video; at the end the line before and after side by side, over all of it.
COMPARE_SCENE = "compare"
COMPARE_PAGE_SLOT = (40.0, 132.0, 400.0, 660.0)  # the cut of the page close round the line fills this
COMPARE_HALVES = ((40.0, 132.0, 630.0, 548.0), (650.0, 132.0, 1240.0, 548.0))  # ... the line before and after, at the
# end (as large as the frame leaves room for: what the beat is about), ...
COMPARE_SAID_Y = (562.0, 664.0)  # ... and under each the line as the program translated it, set large, the words that
# differ between them in the half's colour (`changed_words`)
COMPARE_SAID_SIZES = (32, 30, 28, 26, 24, 22, 20)  # ... the first of these sizes that sets it in two lines at the most
COMPARE_CHANGE_H = 64.0  # once the page has followed the row taken: a band this high over the page's cut, the words
# that changed, before and after, a line each (`changed_gist`) ...
COMPARE_CHANGE_SIZES = (22, 20, 18, 16)  # ... at the first of these sizes that takes it
COMPARE_HALF_MOST_ZOOM = 2.5  # the pictures before and after shown at most this much larger than the copy
CLEAN_MARGIN = 6.0  # a cut of the page keeps this many pixels round the line at the least ...
CLEAN_TOUCH = 2.0  # ... and counts a lettered region as cut where more than this of it is on either side of an edge
COMPARE_STEPS_X, COMPARE_STEPS_Y, COMPARE_STEPS_W, COMPARE_STEPS_GAP = 432.0, 146.0, 764.0, 14.0  # the steps: where,
# their words wrapped this wide, this far apart
COMPARE_EDITOR_SLOT = (432.0, 368.0, 1240.0, 664.0)  # the region editor's part in use, under the steps
COMPARE_PART_ZOOM = 1.5  # ... shown at most this much larger than on the screen (within MAX_ZOOM): the rows' words some
# 18 px high in the video
COMPARE_COLOURS = (O_NO, O_SHOT, O_VIOLET, O_GREEN, O_KEY)  # the steps' (the line got wrong, the editor, ...)
COMPARE_CLOSE = (30.0, 0.12)  # the page's cut shows this many pixels and this much of the line's larger side round it
COMPARE_HALF_PAD = (16.0, 0.05)  # ... and the pictures before and after
COMPARE_RING_S = 0.3  # the ring round the line goes in this long once the next step begins
# Each moment of the beat, one after another, in real time (`compare_plan`; rows as `DRAWN_SHOW`'s): the moment the
# recording noted, shown from this many ms before it, for this many seconds; the region editor's part shown meanwhile
# (a box the recording noted, or none: the editor is not open); the step whose turn it begins (or none). The wait for
# Compare's answers - the model asked seven times, some seconds on a computer without a GPU - is left out, as the
# page's following the editor's change is shown from just before it came.
COMPARE_SHOW: tuple[DrawnMoment, ...] = (
    ("before", -200.0, 0.8, None, None),  # the page as the viewer shows it (Reader mode, no box on it) ...
    ("translated", 0.0, 1.6, None, "line"),  # ... the line as the program translated it, ringed
    ("double", 900.0, 1.5, None, "open"),  # editing: the pointer on the line's box, the double click
    ("opened", 150.0, 1.0, "subject", None),  # its editor open: the Subject row, "(not set)", and Compare
    ("compare", 700.0, 1.2, "subject", "compare"),  # Compare pressed ...
    ("compared", 150.0, 4.0, "rows", None),  # ... its rows under the Subject row, held to be read
    ("picked", 800.0, 2.0, "pick_rows", "pick"),  # the right subject's row clicked: its button marked, the Subject list
    # set to its subject, the pointer on it, held (COMPARE_PICKED_S) before the box is shown
    ("taken", 0.0, 1.0, "text", None),  # its translation in the box
    ("followed", 100.0, 1.4, "text", None),  # the page followed: the line lettered anew (what changed set over it)
    ("save", 450.0, 0.6, "save", "save"),  # Save pressed
    ("done", 100.0, 1.0, None, None),  # the editor closed, Reader mode: the finished page with no box on it
)
COMPARE_CHANGED_AT = drawn_timeline(COMPARE_SHOW)[0][[b for b, *_r in COMPARE_SHOW].index("followed")]  # what changed
# is set over the page's cut from here (seconds into the beat) to the line before and after


def compare_part(clips: Any, cut: str) -> tuple[float, float, float, float]:
    """The box of the compare beat's editor part *cut* as noted, but the Subject row's before the rows came
    (``subject``): as large as the rows' box (``rows``, the Subject row and the rows under it) from the row's own top
    left, so that the view stays where it is as the rows come in under it."""
    box = clips.need(COMPARE_SCENE, cut)
    rows = clips.box(COMPARE_SCENE, "rows") if cut == "subject" else None
    if rows is not None:
        box = (box[0], box[1], box[0] + rows[2] - rows[0], box[1] + rows[3] - rows[1])
    return box


def compare_plan(clips: Any, seconds: float) -> DrawnPlan:
    """The compare beat's moments in its recording *clips* (`WindowClips`; `features-record --beat compare`),
    *seconds* in all: each of `COMPARE_SHOW` in real time from the moment the recording noted, the page close round the
    line (COMPARE_CLOSE), the region editor's parts (`compare_part`), then the line before (Reader mode, before
    anything was done) and after (Reader mode, saved) side by side to the beat's end, both cuts running through no
    other lettered region the take noted (``lettered``); ``line_changed`` says how much the line's place differs
    between them (`editor_beat_plan`)."""
    return editor_beat_plan(clips, seconds, COMPARE_SCENE, COMPARE_SHOW, COMPARE_PARTS, COMPARE_PAGE_SLOT,
                            COMPARE_CLOSE, COMPARE_HALVES[0], COMPARE_HALF_PAD, "line_changed", compare_part,
                            "lettered")


# The light beat's composition: first a card of the takes' own figures - a small table, a column for each take (the
# GPU's, the processor's alone), a row for the first bubble and one for the screen's pages, the card's memory under
# it -; then its scenes, each opened by a card of its own (its number and title, the whole frame): the processor's
# single turn, the stand-in's window with the see-through layer over it, whole and in real time, a stopwatch from the
# turn and the first bubble's and the screen's moments at the right as they come; then, of the GPU's take, the fast
# turns to the page in front and the background work after it in real time, the right pane's stack of the pages in
# play enlarged at the right (cut from the take's own pictures: "paused" becoming "working" as the page in front is
# done), and the turns back to the pages passed. The GPU take's single turn is not shown: its figures are the card's.
LIGHT_SCENE = "light"
LIGHT_CPU = "light-cpu"  # the processor's take: the card's second column, and the scene of its turn
LIGHT_CARD_S = 3.0  # the card alone, held this long (long enough to read), then the first scene's card comes over it
LIGHT_TABLE_X = 72.0  # the card's table: its rows' names from here ...
LIGHT_COLUMNS_X = (430.0, 790.0)  # ... its columns' values from these (the GPU's take first) ...
LIGHT_COLUMN_W = 330.0  # ... each this wide
LIGHT_HEAD_Y = 182.0  # the columns' names
LIGHT_ROW_Y = (236.0, 318.0)  # the first bubble's row, the screen's
LIGHT_MEMORY_Y = 418.0  # the card's memory under the table
LIGHT_NOTES_Y = 492.0  # the line under that (what the processor's column is)
LIGHT_SCENE_S = 1.3  # a scene's card, the whole frame: coming over what was before, held, giving way to its window
LIGHT_SCENE_FADE_S = 0.3  # ... in this long each way (the window's first picture held, nothing running)
LIGHT_SCENE_BADGE = (640.0, 262.0, 34.0)  # its number in a disc: the middle, the radius
LIGHT_SCENE_TITLE_Y = 350.0  # its title's first line (the middle), LIGHT_SCENE_STEP apart, at most two
LIGHT_SCENE_STEP = 62.0
LIGHT_SCENE_SIZE = 50  # its title's size where it fits in one line across LIGHT_SCENE_W, else the largest that does,
LIGHT_SCENE_MIN_SIZE = 36  # this at the least (each system's face measures its own; below it, two lines)
LIGHT_SCENE_W = 1080.0
LIGHT_SLOT = (40.0, 132.0, 872.0, 664.0)  # the window (below the stand-in's title and band) fitted into this
LIGHT_X = 904.0  # the part's caption, the stopwatch and its rows, at the right of it
LIGHT_CAPTION_Y = 140.0
LIGHT_CLOCK_Y, LIGHT_ROWS_Y = 236.0, 330.0  # the stopwatch's top, its rows' top
LIGHT_CPU_CLOCK_Y = 180.0  # the processor's scene: its stopwatch, ...
LIGHT_CPU_FIRST_Y = 282.0  # ... the first bubble's line and the line under it, ...
LIGHT_CPU_READ_Y = 384.0  # ... the reading on, ...
LIGHT_CPU_DONE_Y = 468.0  # ... and the screen done's line, the lines lettered under it
LIGHT_MARK_S = 0.3  # a line of the processor's scene coming up, its box with it, in this long from its moment
LIGHT_HOLD_S = 0.8  # each screen shown this long more once done (the window at rest; the next turn comes later)
LIGHT_END_S = 0.7  # the last screen's last picture held this long more, still, before the end card comes
LIGHT_SLACK = 1.25  # the page in front "comes first" where its first bubble came within this many times the single
LIGHT_SLACK_S = 0.2  # turn's (and this many seconds more), and its lines lettered at no more than this many times the
# single turn's seconds a line: two screens of other lines differ that much without anything in the way of either
LIGHT_ROLES = {LIGHT_SCENE: ("single", "fast", "fast", "front", "back", "back"), LIGHT_CPU: ("single",)}
LIGHT_INSET_LABEL_Y = 18.0  # the GPU's scene: the inset's label, ...
LIGHT_INSET_Y = 44.0  # ... the right pane's column of the pages in play cut from the take's pictures, enlarged from
LIGHT_INSET_W, LIGHT_INSET_H = 340.0, 480.0  # here (its frame: its largest plate and LIGHT_INSET_PAD round it fitted
LIGHT_INSET_PAD = 8.0  # into this, never past MAX_ZOOM; the plate at its top, the pane's ground round it and under it:
# taller than wide, as the column is, the right side's height above its words down to LIGHT_FOOT_Y),
LIGHT_EDGE_CORNER = 8  # a plate's edge looked for on the screen past its rounded corners (the copy's pixels), ...
LIGHT_EDGE_STEP = 4  # ... a step of this many greys at the least from the ground's row to the plate's, ...
LIGHT_EDGE_GROUND = 3  # ... the ground's row within this many of the ground beside the pane, ...
LIGHT_ALIGN_MS = 1500.0  # ... from a note of the stack to this long after it
LIGHT_STATE_GAP = 22.0  # ... what it shows in words this far under it, ...
LIGHT_LATER_GAP = 14.0  # ... and where the background work is cut, its seconds, this far under those, ...
LIGHT_FOOT_Y = 684.0  # ... all of it above this (the credit's line under it: `credit_box`)
LIGHT_BEHIND_SHOW_S = 6.0  # the background work shown in real time from the page in front done, at the least, ...
LIGHT_BEHIND_TAIL_S = 1.5  # ... and before the last page passed done; what lies between is cut where the video would
LIGHT_VIDEO_MOST_S = 55.0  # run past this (the end card's seconds in it), as much as it would (LIGHT_CUT_MIN_S at the
LIGHT_CUT_MIN_S = 1.0  # least: no cut shorter than that)
LIGHT_STILL_PAUSED_S = 0.3  # the stills of the stack: the pages passed paused, this long before the page in front done,
LIGHT_STILL_FOLLOW_S = 3.0  # ... and following, this long after it
LIGHT_MEMORY_SLOT = (40.0, 132.0, 872.0, 628.0)  # with both takes (no card): the GPU take's window in scene 2 fitted
LIGHT_MEMORY_GAP = 12.0  # into this, the card memory's line this far under it (above the credit's line)
LIGHT_BACKS_BOTH = 1  # with both takes, this many turns back shown (the first; the video within LIGHT_VIDEO_MOST_S)
LIGHT_SBS_SLOTS = ((40.0, 162.0, 630.0, 578.0), (650.0, 162.0, 1240.0, 578.0))  # scene 1 with both takes: the GPU
# take's spread fitted into the first, the processor's into the second (each its own size: the same page, as large)
LIGHT_SBS_LABEL_Y = 136.0  # each side's name and stopwatch (the middle), over its spread ...
LIGHT_SBS_CLOCK_W = 116.0  # ... the stopwatch this wide, at the spread's right ...
LIGHT_SBS_MARKS_Y = 586.0  # ... and the first bubble's and the screen done's seconds under it, ...
LIGHT_SBS_DONE_X = 270.0  # ... the second this far right of the first
LIGHT_SBS_SAY_Y = (618.0, 654.0)  # the words of the moment across the frame: a line, a smaller one under it, ...
LIGHT_SBS_SAY_SIZES = (26, 18)  # ... at these sizes
LIGHT_SBS_GPU_S = 3.5  # the GPU take's words held this long from its screen done before the processor's come
LIGHT_SBS_READ_S = 2.5  # the last words held this long after the last screen done (both pictures still)
LIGHT_SBS_FADE_S = 0.4  # words giving way to the next: the last going in its first half, the next coming in the second
LIGHT_SPREAD_GREY = 110  # a take's spread found in its pictures: columns brighter than this on the mean, ...
LIGHT_SPREAD_SHARE = 0.2  # ... then rows with this share of their pixels brighter than it, ...
LIGHT_SPREAD_GAP = 0.02  # ... each in one run (gaps up to this share of the copy's width or height let through)


@dataclass(frozen=True)
class LightTurn:
    """A turn of the light beat as the video shows it: where it begins and ends in the beat (*from_u*, *to_u*:
    seconds), the recording's moments (ms) of the turn (*zero_t*: the stand-in's sharp frame, where its stopwatch
    starts), of the first bubble lettered (*first_t*) and of the page done (*done_t*: the last line; None for a page
    turned past before), the take's seconds to the two, the regions the program translated on the screen, whether it
    showed two pages, its *role* ("single", "fast", "front", "back") and, for the page in front, the single turn's
    seconds beside its own (*vs_first*, *vs_done*)."""

    from_u: float
    to_u: float
    zero_t: float
    first_t: float | None
    done_t: float | None
    first_s: float | None
    done_s: float | None
    regions: int
    spread: bool
    role: str
    vs_first: float | None = None
    vs_done: float | None = None

    def clock(self, t: float) -> tuple[float, bool]:
        """The stopwatch at the recording's moment *t* (ms): its seconds since the turn, and whether it has stopped
        (at the page done, on the take's own figure)."""
        if self.done_t is not None and self.done_s is not None and t >= self.done_t:
            return self.done_s, True
        return max(0.0, (t - self.zero_t) / 1000.0), False


@dataclass(frozen=True)
class LightShow:
    """A take's window in a part of the light beat: the take (``light``, ``light-cpu``), its recording's moment (ms)
    where the part begins - the first picture of its first turn's new screen -, the seconds it runs from there in
    real time (to LIGHT_HOLD_S after its last page done; its last picture held after that, to the part's end: never
    faster, never cut inside a turn) and its turns."""

    take: str
    start: float
    runs: float
    turns: tuple[LightTurn, ...]

    def clock(self, du: float) -> float:
        """The recording's moment (ms) *du* seconds into the part: in real time, then held."""
        return self.start + max(0.0, min(float(du), self.runs)) * 1000.0


@dataclass(frozen=True)
class LightSay:
    """Words of the side by side (scene 1 with both takes) from *du* seconds into its part: what they say of
    (*key*: "turn", "gpu", "cpu", "cpu_done"), a line (*text*) and a smaller one under it (*under*, or ""), the colour
    of its mark (the side it speaks of)."""

    du: float
    key: str
    text: str
    under: str
    colour: tuple[int, int, int]


@dataclass(frozen=True)
class LightPart:
    """A part of the light beat's proof: *kind* ("sbs": both takes' single turns side by side; "cpu": the processor's
    single turn alone; "stack": the GPU's fast turns and the background work, its stack enlarged; "back": a turn
    back), where it begins and ends in the beat, its words (*caption*: over its stopwatch, or where its stack shows
    nothing said in words), its last line (*footer*, or ""), the takes' windows it shows (`LightShow`: one, or the
    GPU's and the processor's side by side) and, side by side, the words of each moment (*says*, `LightSay`)."""

    kind: str
    from_u: float
    to_u: float
    caption: str
    footer: str
    shows: tuple[LightShow, ...]
    says: tuple[LightSay, ...] = ()

    @property
    def turns(self) -> tuple[LightTurn, ...]:
        """The turns of its window."""
        return self.shows[0].turns

    def said(self, du: float) -> list[tuple[LightSay, float]]:
        """The words on show *du* seconds into the part (its *says*), with how much of each: the last one come, all of
        it, but in the first half of LIGHT_SBS_FADE_S from its moment the one before going, in the second half it
        coming."""
        come = [k for k, say in enumerate(self.says) if say.du <= du]
        if not come:
            return []
        k = come[-1]
        half = LIGHT_SBS_FADE_S / 2
        into = du - self.says[k].du
        if k == 0 or into >= LIGHT_SBS_FADE_S:  # (the first with the part's window: `LightPlan.window_alpha`)
            return [(self.says[k], 1.0)]
        if into < half:
            return [(self.says[k - 1], 1.0 - ease(into / half))]
        return [(self.says[k], ease((into - half) / half))]


@dataclass(frozen=True)
class LightStack:
    """The right pane's stack of the pages in play as a GPU take noted it (`light_program`, numbers only): from the
    recording's moment *t* (ms) its plate's box in the copy's pixels (None: no stack shown), the states its cards
    showed, the page in front first ("working", "waiting", "done", "failed"), the pages past those shown, and the box
    enlarged (*inset*: the plate and the pane's rows above it, from the right pane's top where the recording noted
    the pane - its state and the pages left -; None: the plate alone)."""

    t: float
    box: tuple[float, float, float, float] | None
    states: tuple[str, ...]
    more: int = 0
    inset: tuple[float, float, float, float] | None = None

    @property
    def shown(self) -> tuple[float, float, float, float] | None:
        """The box enlarged: *inset*, else the plate's."""
        return self.inset if self.inset is not None else self.box


def light_plate(box: Sequence[float], size: Sequence[int] | None) -> tuple[float, float, float, float]:
    """A stack's plate *box* within the copy (*size*: none, as it is): a pane may reach past the copy's edges (the
    window's rounded corners are left out of it), and what is not in the copy is not shown."""
    x0, y0, x1, y1 = (float(v) for v in box)
    if not size:
        return x0, y0, x1, y1
    return max(0.0, x0), max(0.0, y0), min(float(size[0]), x1), min(float(size[1]), y1)


def light_stack_notes(take: dict[str, Any]) -> list[LightStack]:
    """A GPU take's notes of its stack (``stack``: [t, box or [], states, more] each time it changed), in time order."""
    out = []
    for row in take.get("stack") or []:
        if len(row) < 3:
            continue
        box = tuple(float(v) for v in row[1]) if row[1] and len(row[1]) == 4 else None
        out.append(LightStack(float(row[0]), box, tuple(str(s) for s in row[2] or ()),  # type: ignore[arg-type]
                              int(row[3]) if len(row) > 3 else 0))
    return sorted(out, key=lambda n: n.t)


def light_ground(picture: Image.Image, box: Sequence[float]) -> tuple[int, int, int] | None:
    """The colour of the viewer's ground beside the pane whose plate *box* is (the copy's pixels): the strip left of
    its plates, between the pane and the page (`panes.GAP`), as its median (None where it is off the picture)."""
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    a, b = max(0, x0 - 6), max(0, x0 - 2)
    top, bottom = max(0, y0), min(picture.height, y1)
    if b - a < 2 or bottom - top < 2:
        return None
    strip = np.asarray(picture.convert("RGB").crop((a, top, b, bottom))).reshape(-1, 3)
    return tuple(int(v) for v in np.median(strip, axis=0))  # type: ignore[return-value]


def plate_edge(picture: Image.Image, box: Sequence[float], edge: str) -> bool:
    """Whether *picture* shows a plate's *edge* ("top" or "bottom") where *box* (the copy's pixels) puts it: across
    the plate's straight part (past LIGHT_EDGE_CORNER at each end) the row just outside it the viewer's ground
    (within LIGHT_EDGE_GROUND of it beside the pane, `light_ground`) and the row just inside it the plate's, apart by
    LIGHT_EDGE_STEP at the least - each row by its median, so that a glyph across it changes nothing. A step from a
    pane's ground to a plate's at that row and nowhere else: another layout's rows there are in a plate (no step) or
    in the ground (no plate)."""
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    xa, xb = max(0, x0 + LIGHT_EDGE_CORNER), min(picture.width, x1 - LIGHT_EDGE_CORNER)
    inside, outside = (y0, y0 - 1) if edge == "top" else (y1 - 1, y1)
    if xb - xa < 8 or not (0 <= min(inside, outside) and max(inside, outside) < picture.height):
        return False
    grey = picture.convert("L")
    rows = np.asarray(grey.crop((xa, min(inside, outside), xb, max(inside, outside) + 1)), dtype=np.int16)
    a, b = (float(np.median(rows[0])), float(np.median(rows[1])))
    plate, ground = (b, a) if inside > outside else (a, b)
    beside = light_ground(picture, box)
    if beside is not None and abs(ground - float(np.mean(beside))) > LIGHT_EDGE_GROUND:
        return False
    return abs(plate - ground) >= LIGHT_EDGE_STEP


def light_stack_shown(notes: Sequence[LightStack], clips: Any) -> tuple[list[LightStack], dict[str, Any]]:
    """*notes* (`light_stack_notes`) at the moments the screen showed them: the recording notes the window's picture
    of the pane with each copy kept, read after the copy was taken, and the see-through window draws a new picture
    after the window made it - so a note can come before its picture on the screen. Each note whose plate moved
    (its top or its bottom: the status above or the stack's words took another line) is moved to the first copy
    from it on, within LIGHT_ALIGN_MS, that shows the plate's moved edges (`plate_edge`); every other note (its
    cards' states alone, or the stack shown or gone) by the copies those lagged by at the median (none: not moved).
    In time order still; with what was found (``lags``: copies, per note whose plate moved; ``lag``: their median,
    the others'; ``unseen``: those whose edges were never found, left by that median)."""
    src = getattr(clips, "src", None)
    times = list(getattr(src, "frame_times", None) or [t for t, _ in getattr(src, "frames", [])])
    found: dict[int, int] = {}
    unseen = 0
    if times:
        before: LightStack | None = None
        for k, note in enumerate(notes):
            if note.box is not None and before is not None and before.box is not None and note.box != before.box:
                moved = [e for e, i in (("top", 1), ("bottom", 3)) if note.box[i] != before.box[i]]
                i = bisect.bisect_left(times, note.t)
                j = i
                while moved and j < len(times) and times[j] <= note.t + LIGHT_ALIGN_MS:
                    picture = clips.picture(src.frames[j][1])
                    if all(plate_edge(picture, note.box, e) for e in moved):
                        found[k] = j - i
                        break
                    j += 1
                else:
                    unseen += bool(moved)
            before = note
    lags = sorted(found.values())
    lag = lags[len(lags) // 2] if lags else 0
    out: list[LightStack] = []
    for k, note in enumerate(notes):
        t = note.t
        if times:
            i = bisect.bisect_left(times, note.t)
            j = i + found.get(k, lag)
            if i < len(times) and j != i:
                t = times[min(j, len(times) - 1)]
        if out and t < out[-1].t:
            t = out[-1].t
        out.append(replace(note, t=t))
    return out, {"lags": [found[k] for k in sorted(found)], "lag": lag, "unseen": unseen}


def light_stack_said(note: LightStack | None) -> Said | None:
    """What a stack shows in words, said only where it shows that: pages passed paused and none working, the page in
    front at work or finished (``light_stack_wait``: so in the moment between the page in front done and the next
    step's start too); the page in front finished and a page passed working (``light_stack_follow``); each page passed
    done (``light_stack_done``); None otherwise (the part's caption)."""
    if note is None or note.box is None or len(note.states) < 2:
        return None
    front, behind = note.states[0], note.states[1:]
    if "working" in behind:
        return SAID["light_stack_follow"] if front in ("done", "failed") else None
    if front in ("working", "done", "failed") and ("waiting" in behind or note.more):
        return SAID["light_stack_wait"]
    if all(s == "done" for s in behind) and not note.more:
        return SAID["light_stack_done"]
    return None


def light_insets(notes: Sequence[LightStack], src: Any) -> list[LightStack]:
    """*notes* with the box each is enlarged at (*inset*): its plate and the right pane's rows above it - the state
    and the pages left -, from the pane's top as the recording noted the right pane at that moment (``panes``: [t,
    the left pane's box, the right's], -1 each where hidden; `intro_video`'s `Recorder.keep`), where that pane holds
    the plate; the plate alone where none was noted."""
    rows = sorted(getattr(src, "panes", None) or [], key=lambda r: r[0])
    times = [float(r[0]) for r in rows]
    out = []
    for note in notes:
        inset = None
        i = bisect.bisect_right(times, note.t) - 1
        if note.box is not None and rows:
            row = rows[max(0, i)]
            if len(row) >= 9:
                x0, y0, x1, y1 = (float(v) for v in row[5:9])
                if x1 > x0 and y1 > y0 and x0 <= note.box[0] + 1 and note.box[2] - 1 <= x1 and y0 <= note.box[1]:
                    inset = (note.box[0], y0, note.box[2], note.box[3])
        out.append(replace(note, inset=inset))
    return out


def bright_run(mask: np.ndarray, gap: int) -> tuple[int, int] | None:
    """The longest run of True in *mask* (its start, its end past it), gaps of up to *gap* False let through."""
    runs: list[list[int]] = []
    for k in np.flatnonzero(mask):
        if runs and k - runs[-1][1] <= gap:
            runs[-1][1] = int(k) + 1
        else:
            runs.append([int(k), int(k) + 1])
    if not runs:
        return None
    a, b = max(runs, key=lambda r: r[1] - r[0])
    return a, b


def light_spread(clips: Any, t: float) -> tuple[float, float, float, float]:
    """Where a take's spread is in its copy (the copy's pixels): as the recording noted it (``page``), else found in
    its picture at *t* (a screen shown whole) under the stand-in's bars (`WindowClips.ground`) - the longest run of
    columns brighter than LIGHT_SPREAD_GREY on the mean (a page is mostly paper; the viewer's ground and the side
    panes are dark), then of rows within those with LIGHT_SPREAD_SHARE of their pixels brighter than that (a dark
    panel's row still has some paper; the ground's none), gaps of up to LIGHT_SPREAD_GAP of the copy let through -;
    the whole copy under the bars where none is found."""
    page = getattr(clips, "page", None)
    if page is not None:
        return tuple(float(v) for v in page)  # type: ignore[return-value]
    ground = clips.ground()
    name = clips.src.frame_at(t)
    if name is None:
        return ground
    grey = np.asarray(clips.picture(name).convert("L"), dtype=np.float32)
    top = int(ground[1])
    area = grey[top:, :]
    if area.size == 0:
        return ground
    cols = bright_run(area.mean(axis=0) > LIGHT_SPREAD_GREY, int(LIGHT_SPREAD_GAP * area.shape[1]))
    if cols is None or cols[1] - cols[0] < area.shape[1] // 4:
        return ground
    rows = bright_run((area[:, cols[0]:cols[1]] > LIGHT_SPREAD_GREY).mean(axis=1) > LIGHT_SPREAD_SHARE,
                      int(LIGHT_SPREAD_GAP * area.shape[0]))
    if rows is None or rows[1] - rows[0] < area.shape[0] // 4:
        return ground
    return float(cols[0]), float(top + rows[0]), float(cols[1]), float(top + rows[1])


@dataclass(frozen=True)
class LightScene:
    """A scene of the light beat: its card's *number* (in the order shown) and *title*, where the card begins in the
    beat (*from_u*; it lasts LIGHT_SCENE_S, its parts following) and its parts' kind."""

    number: int
    title: str
    from_u: float
    kind: str

    @property
    def to_u(self) -> float:
        return self.from_u + LIGHT_SCENE_S

    def alpha(self, u: float) -> float:
        """How much of its card is on show *u* seconds into the beat."""
        return (ease(ramp(u, self.from_u, self.from_u + LIGHT_SCENE_FADE_S))
                * (1.0 - ease(ramp(u, self.to_u - LIGHT_SCENE_FADE_S, self.to_u))))


@dataclass
class LightPlan:
    """The light beat from its takes (`light_plan`): the card (*card*, `light_card_of`), each shown take's recording
    and the box of it shown (*windows*: take -> (`WindowClips`, box), cut below the stand-in's title and band), its
    scenes (`LightScene`) and their parts (`LightPart`), the beat's seconds, the line under its headline (*sub*), each
    take's figures (*figures*, `light_figures`), what the figures bear out (*claims*, `light_claims`), what the
    recordings say of the takes (*facts*: numbers only), the GPU take's stack notes (*stack*, `light_stack_notes`),
    at the moments the screen showed them (`light_stack_shown`) with the box each is enlarged at (`light_insets`), the
    inset's zoom (its largest box, within the copy, and LIGHT_INSET_PAD round it fitted into LIGHT_INSET_W x
    LIGHT_INSET_H, never past MAX_ZOOM) and its frame's width and height (the same through the scene), the moment (ms)
    the page in front was done (*front_done*: None without the GPU's take), the card's seconds (*card_s*) and, side by
    side, each take's spread in its copy (*spreads*, `light_spread`)."""

    card: dict[str, Any]
    windows: dict[str, tuple[Any, tuple[float, float, float, float]]]
    scenes: list[LightScene]
    parts: list[LightPart]
    seconds: float
    sub: Said
    figures: dict[str, Any]
    claims: dict[str, Any]
    facts: dict[str, Any]
    stack: tuple[LightStack, ...] = ()
    inset_zoom: float = 1.0
    inset_h: float = 0.0
    front_done: float | None = None
    inset_w: float = 0.0
    card_s: float = LIGHT_CARD_S
    spreads: dict[str, tuple[float, float, float, float]] | None = None

    @property
    def turns(self) -> list[LightTurn]:
        return [turn for part in self.parts for turn in part.turns]

    def scene_at(self, u: float) -> LightScene | None:
        """The scene whose card holds *u* seconds into the beat (None between the cards)."""
        return next((s for s in self.scenes if s.from_u <= u < s.to_u), None)

    def scene_alpha(self, u: float) -> float:
        """How much of a scene's card is on show (the headline is not, as much)."""
        scene = self.scene_at(u)
        return 0.0 if scene is None else scene.alpha(u)

    def card_alpha(self, u: float) -> float:
        """How much of the opening card is on show: all of it to the first scene's card (to the end where there is
        none), then going as that card comes over it."""
        if not self.scenes:
            return 1.0
        first = self.scenes[0]
        return 1.0 - ease(ramp(u, first.from_u, first.from_u + LIGHT_SCENE_FADE_S))

    def window_alpha(self, u: float) -> float:
        """How much of the window on show and its stopwatch is: none before the first scene's card has gone, then all
        of it but while a scene's card comes over the part before (going) and gives way to its own (coming): the
        two never over each other."""
        if not self.parts or u < self.scenes[0].from_u:
            return 0.0
        scene = self.scene_at(u)
        if scene is None:
            return 1.0
        if u < (scene.from_u + scene.to_u) / 2:
            return 0.0 if scene is self.scenes[0] else 1.0 - ease(ramp(u, scene.from_u,
                                                                      scene.from_u + LIGHT_SCENE_FADE_S))
        return ease(ramp(u, scene.to_u - LIGHT_SCENE_FADE_S, scene.to_u))

    def part_at(self, u: float) -> LightPart:
        """The part on show *u* seconds into the beat: in a scene's card's first half the one before (its last
        picture held), in its second half its own (its first picture held); the first before it, the last after it."""
        scene = self.scene_at(u)
        if scene is not None and u >= (scene.from_u + scene.to_u) / 2:
            u = scene.to_u
        return ([p for p in self.parts if p.from_u <= u] or self.parts[:1])[-1]

    def at(self, u: float) -> tuple[LightPart, int, LightTurn | None]:
        """The part on show *u* seconds into the beat, and its turn on show with its index (None: a part of the
        background work alone)."""
        part = self.part_at(u)
        if not part.turns:
            return part, 0, None
        k = max([j for j, turn in enumerate(part.turns) if turn.from_u <= u] or [0])
        return part, k, part.turns[k]

    def stack_at(self, t: float) -> LightStack | None:
        """The GPU take's stack as its right pane showed it at its recording's moment *t* (ms): its last note by then
        (None before the first)."""
        found = None
        for note in self.stack:
            if note.t > t:
                break
            found = note
        return found

    def u_of(self, t: float, kind: str = "stack") -> float | None:
        """Where the GPU take's moment *t* (ms) is shown in the beat, in a part of *kind* (None: not shown)."""
        for part in self.parts:
            show = part.shows[0]
            if part.kind == kind and show.take == LIGHT_SCENE and show.start <= t <= show.start + show.runs * 1000.0:
                return part.from_u + (t - show.start) / 1000.0
        return None

    def stills(self) -> list[tuple[float, str]]:
        """The beat's stills, in time order: each scene's card at its middle, the side by side's words each at the
        middle of its time (``sbs_turn``, ``sbs_gpu``, ``sbs_cpu``; ``sbs_cpu_done`` at the part's end: the page
        filling in while they stand), the processor's turn alone at its end, the stack with the pages passed paused
        (LIGHT_STILL_PAUSED_S before the page in front done) and following (LIGHT_STILL_FOLLOW_S after it) and the last
        of the background work at its end, each turn back at its end."""
        out = [((s.from_u + s.to_u) / 2, f"scene{s.number}") for s in self.scenes]
        for part in self.parts:
            if part.kind == "sbs":
                ends = [part.from_u + say.du for say in part.says[1:]]
                out += [((part.from_u + say.du + end) / 2, f"sbs_{say.key}") for say, end in zip(part.says, ends)]
                out.append((part.to_u, f"sbs_{part.says[-1].key}"))
        stacks = [p for p in self.parts if p.kind == "stack"]
        if self.front_done is not None and stacks:
            for at, name in ((self.front_done - LIGHT_STILL_PAUSED_S * 1000.0, "paused"),
                             (self.front_done + LIGHT_STILL_FOLLOW_S * 1000.0, "following")):
                u = self.u_of(at)
                if u is not None:
                    out.append((u, name))
            out.append((stacks[-1].to_u, "passed_done"))
        backs = 0
        for part in self.parts:
            if part.kind == "cpu":
                out.append((part.to_u, "processor"))
            elif part.kind == "back":
                backs += 1
                out.append((part.to_u, f"back{backs}"))
        return sorted(out)

    def clock(self, u: float, take: str = LIGHT_SCENE) -> float | None:
        """The moment (ms) of *take*'s recording on show *u* seconds into the beat (None where the part on show is
        not of it)."""
        part = self.part_at(u)
        show = next((s for s in part.shows if s.take == take), None)
        return None if show is None else show.clock(u - part.from_u)

    def memory_line(self) -> tuple[str, str] | None:
        """The GPU take's card memory as said under its window (its figure, the words after it) where the beat opens
        on no card (both takes given) and the take read the card; None elsewhere (the card says it)."""
        memory = self.card.get("memory")
        if self.card.get("opens", True) or memory is None:
            return None
        return (f"{memory['peak_gb']:.1f} GB",
                SAID["light_memory"].text.replace("{card}", str(memory["card_gb"])))

    @property
    def gpu_slot(self) -> tuple[float, float, float, float]:
        """Where the GPU take's window goes in its parts: LIGHT_SLOT, or LIGHT_MEMORY_SLOT where its card memory is
        said under it (`memory_line`)."""
        return LIGHT_MEMORY_SLOT if self.memory_line() is not None else LIGHT_SLOT

    def name_of(self, take: str) -> str:
        """The card's name of *take*'s column ("With a graphics card", "Processor alone")."""
        return next((c["name"] for c in self.card["columns"] if c["take"] == take), "")


def light_turns_of(take: dict[str, Any], role: str) -> list[dict[str, Any]]:
    """The turns of a light take's notes in *role*, in their order."""
    return [t for t in take.get("turns") or [] if t.get("role") == role and t.get("turn_t") is not None]


def light_screen(turn: dict[str, Any] | None) -> dict[str, Any] | None:
    """A lettered turn's figures: the seconds to its first bubble and to its page done, its regions, its pages; None
    where either moment was not noted."""
    if turn is None or turn.get("first_ms") is None or turn.get("done_ms") is None:
        return None
    return {"first_s": round(float(turn["first_ms"]) / 1000.0, 3), "done_s": round(float(turn["done_ms"]) / 1000.0, 3),
            "regions": int(turn.get("regions") or 0), "two_pages": bool(turn.get("spread"))}


def light_figures(take: dict[str, Any]) -> dict[str, Any]:
    """A light take's figures, from its notes alone (``meta["light"]``, `light_meta`): the single turn's seconds to the
    first bubble and to its page done (the card's), and in the GPU's take the page in front after the fast turns, the
    pages turned past (how many the right pane counted, the seconds from the page in front done to the last of them
    done), each turn back's seconds, and - where the take ran on the GPU and read the card - the most dedicated card
    memory TASlation's own processes used at once, in GB (one place), and the card's size in GB (whole). Nothing here
    is a figure of the tool's own."""
    single = light_screen((light_turns_of(take, "single") or [None])[0])
    if single is None:
        raise SystemExit("the light recording noted no single turn lettered: record it again")
    front = light_screen((light_turns_of(take, "front") or [None])[0])
    back = [light_screen(t) for t in light_turns_of(take, "back")]
    rows = [r for r in take.get("backlog") or [] if len(r) >= 3]
    behind_t, front_t = take.get("behind_done_t"), take.get("front_done_t")
    memory = take.get("memory") or {}
    ran_on = str(take.get("ran_on") or "")
    peak, card = memory.get("peak_mib"), memory.get("card_mib")
    on_card = ran_on == "gpu" and bool(peak) and bool(card) and float(peak) > 0 and float(card) > 0
    return {"take": str(take.get("take") or LIGHT_SCENE), "ran_on": ran_on, "single": single, "front": front,
            "passed": len(light_turns_of(take, "fast")), "back": back,
            "behind_pages": max([int(r[1]) for r in rows] or [0]),
            "behind_s": (round((float(behind_t) - float(front_t)) / 1000.0, 1)
                         if behind_t is not None and front_t is not None else None),
            "peak_gb": round(float(peak) / 1024.0, 1) if on_card else None,
            "card_gb": int(round(float(card) / 1024.0)) if on_card else None}


def light_claims(figures: dict[str, Any]) -> dict[str, Any]:
    """What a GPU take's figures bear out (None where it took no such turns): ``front_first`` - the page in front after
    the fast turns came no slower than the single turn (its first bubble within LIGHT_SLACK times the single turn's
    and LIGHT_SLACK_S more, its lines at no more than LIGHT_SLACK times the single turn's seconds a line) -, and
    ``behind_at_once`` - the right pane counted pages turned past, and each turned back to came lettered within
    BEHIND_AT_ONCE_MS, as the background beat's turn back must -, and ``reading_pace`` - a take that ran on the GPU,
    its single turn's first bubble and its screen done within the README's figures for its screen (README_FIRST_S,
    README_PAGE_S: the recommended computer, the one its "faster than you read" is said of). The video says each only
    where it holds; elsewhere the take's notes say so and the render puts plain words in its place."""
    single, front, back = figures["single"], figures.get("front"), figures.get("back") or []
    out: dict[str, Any] = {"front_first": None, "behind_at_once": None, "reading_pace": None}
    if figures.get("ran_on") == "gpu":
        two = bool(single.get("two_pages"))
        out["reading_pace"] = bool(README_FIRST_S[two][0] <= single["first_s"] <= README_FIRST_S[two][1]
                                   and README_PAGE_S[two][0] <= single["done_s"] <= README_PAGE_S[two][1])
    if front is not None:
        a = single["done_s"] / max(1, single["regions"])
        b = front["done_s"] / max(1, front["regions"])
        out["front_first"] = bool(front["first_s"] <= single["first_s"] * LIGHT_SLACK + LIGHT_SLACK_S
                                  and b <= a * LIGHT_SLACK)
    if back:
        out["behind_at_once"] = bool(figures.get("behind_pages") and all(
            s is not None and s["done_s"] * 1000.0 <= BEHIND_AT_ONCE_MS for s in back))
    return out


LIGHT_RAN_ON = {LIGHT_SCENE: ("gpu", "light_col_gpu", "the GPU"), LIGHT_CPU: ("cpu", "light_col_cpu", "the processor")}


def light_card_of(takes: dict[str, dict[str, Any]], pictures: bool) -> dict[str, Any]:
    """What the light beat's card shows, from the takes' notes (*takes*: ``light``, the GPU's take, and
    ``light-cpu``, the processor's, either or both): a column for each - "With a graphics card", "Processor alone";
    refused where the take's own placement says otherwise or nothing - with its single turn's seconds to the first
    bubble and to its page done; the card's memory of the GPU's take, where it read it; whether both columns are of
    the same screen; whether the processor's column is there; whether the takes' turns follow as pictures
    (*pictures*); whether the video opens on it (*opens*: not where both takes' turns follow as pictures - their
    scene shows them side by side with those figures, and the card memory goes under the GPU take's window)."""
    columns = []
    memory = None
    screens = []
    for kind in (LIGHT_SCENE, LIGHT_CPU):
        take = takes.get(kind)
        if take is None:
            continue
        figures = light_figures(take)
        ran_on, name, where = LIGHT_RAN_ON[kind]
        if figures["ran_on"] != ran_on:
            raise SystemExit(f"the {kind} take did not run on {where} (its placement: {figures['ran_on'] or 'not noted'})"
                             f": record it again (features-record --beat {kind})")
        columns.append({"take": kind, "name": SAID[name].text, "first_s": figures["single"]["first_s"],
                        "done_s": figures["single"]["done_s"], "two_pages": figures["single"]["two_pages"],
                        "ran_on": figures["ran_on"]})
        single = (light_turns_of(take, "single") or [{}])[0]
        screens.append(tuple(single.get("screen") or ()))
        if memory is None and figures["peak_gb"] is not None:
            memory = {"peak_gb": figures["peak_gb"], "card_gb": figures["card_gb"]}
    if not columns:
        raise SystemExit("the light beat needs a take: --with light=LIGHT.zip and/or --with light-cpu=LIGHT-CPU.zip")
    return {"columns": columns, "two_pages": all(c["two_pages"] for c in columns), "memory": memory,
            "same_turn": len(columns) > 1 and len(set(screens)) == 1 and bool(screens[0]),
            "processor": any(c["ran_on"] == "cpu" for c in columns), "pictures": bool(pictures),
            "opens": not (pictures and len(columns) > 1)}


def light_card_lines(card: dict[str, Any]) -> list[str]:
    """The line under the card's table where the processor's column is there: what that column is."""
    return [SAID["light_note_cpu"].text] if card["processor"] else []


def draw_light_card(c: Canvas, card: dict[str, Any], alpha: float = 1.0) -> None:
    """The light beat's opening card (`light_card_of`): a small table - the columns' names, the first bubble's row and
    the screen's, each value the take's own -, the card's memory under it where the GPU's take read it, and the lines
    under it that says what the processor's column is (`light_card_lines`)."""
    columns = card["columns"]
    right = LIGHT_COLUMNS_X[len(columns) - 1] + LIGHT_COLUMN_W - 30
    for column, x in zip(columns, LIGHT_COLUMNS_X):
        c.text((x, LIGHT_HEAD_Y), column["name"], 24, bold=True, colour=O_DIM, alpha=alpha)
    c.round_box((LIGHT_TABLE_X, LIGHT_HEAD_Y + 40, right, LIGHT_HEAD_Y + 42), 1, O_EDGE, alpha=alpha)
    rows = ((SAID["light_row_first"].text, "first_s", O_SHOT),
            (SAID["light_row_two" if card["two_pages"] else "light_row_page"].text, "done_s", SPEED_GREEN))
    for (name, key, colour), y in zip(rows, LIGHT_ROW_Y):
        c.text((LIGHT_TABLE_X, y + 14), name, 28, colour=O_INK, alpha=alpha)
        for column, x in zip(columns, LIGHT_COLUMNS_X):
            c.text((x, y), f"{column[key]:.1f} s", 50, bold=True, colour=colour, alpha=alpha)
    if card["memory"] is not None:
        big = f"{card['memory']['peak_gb']:.1f} GB"
        c.text((LIGHT_TABLE_X, LIGHT_MEMORY_Y), big, 40, bold=True, colour=O_KEY, alpha=alpha)
        rest = SAID["light_memory"].text.replace("{card}", str(card["memory"]["card_gb"]))
        c.text((LIGHT_TABLE_X + text_width(big, font(40, bold=True)) + 14, LIGHT_MEMORY_Y + 12), rest, 26,
               colour=O_INK, alpha=alpha)
    for line in light_card_lines(card):
        c.text((LIGHT_TABLE_X, LIGHT_NOTES_Y), line, 22, colour=O_DIM, alpha=alpha)


def light_scene_size(title: str) -> int:
    """The size a scene's *title* is drawn at (`light_scene_lines`): LIGHT_SCENE_SIZE where it fits in one line across
    LIGHT_SCENE_W, else the largest size that does, LIGHT_SCENE_MIN_SIZE at the least. The same rule on every
    system: their faces differ in width, and a title that fits one line on one would wrap on another."""
    size = LIGHT_SCENE_SIZE
    while size > LIGHT_SCENE_MIN_SIZE and text_width(title, font(size, bold=True)) > LIGHT_SCENE_W:
        size -= 1
    return size


def light_scene_lines(title: str) -> tuple[int, list[str]]:
    """A scene's *title* as its card draws it: its size (`light_scene_size`) and its lines - one, but where it does
    not fit even at LIGHT_SCENE_MIN_SIZE (`light_problems` says so: two then)."""
    size = light_scene_size(title)
    return size, wrap(title, font(size, bold=True), LIGHT_SCENE_W)


def draw_light_scene(c: Canvas, scene: LightScene, alpha: float) -> None:
    """A light scene's card over the whole frame (the headline gone under it, `FeatureRun.beat_canvas`): its number
    in a disc, its title in large words under it, in one line (`light_scene_lines`)."""
    x, y, r = LIGHT_SCENE_BADGE
    c.badge((x, y), str(scene.number), O_KEY, r, alpha)
    size, lines = light_scene_lines(scene.title)
    for k, line in enumerate(lines):
        c.text((OPENING_SIZE[0] / 2, LIGHT_SCENE_TITLE_Y + LIGHT_SCENE_STEP * k), line, size, bold=True,
               colour=O_INK, alpha=alpha, anchor="mm")


def light_sub(made_up: bool) -> Said:
    """The line under the light beat's headline: what the takes are, or that the frames are made up."""
    return SAID["speed_sub_made_up"] if made_up else SAID["light_sub"]


def shown_from(clips: Any, t: float) -> float | None:
    """When the window's first picture at or after *t* (ms) that is not the one shown just before *t* was taken: a
    turn's new screen on show."""
    before = clips.src.frame_at(t - 1.0)
    for ft, name in clips.src.frames:
        if ft >= t and name != before:
            return float(ft)
    return None


def take_meta(path: Path) -> dict[str, Any]:
    """The notes of the recording at *path* (`intro_video.ZipSource`'s meta.json; its pictures are not read)."""
    src = intro_tool().ZipSource(path)
    try:
        return dict(src.meta)
    finally:
        getattr(src, "close", lambda: None)()


def light_take_of(meta: dict[str, Any], kind: str) -> dict[str, Any]:
    """The light take *kind* ("light", "light-cpu") in a recording's notes *meta*: refused where the recording holds
    the other take (or none)."""
    take = dict(meta.get(LIGHT_SCENE) or {})
    if str(take.get("take") or "") != kind:
        other = str(take.get("take") or "no light take")
        raise SystemExit(f"--with {kind}=RECORDING: that recording holds {other!r} (features-record --beat {kind})")
    return take


def light_plan(clips: Any, cpu: Any = None) -> LightPlan:
    """The light beat from its takes' recordings (`WindowClips`): *clips*, `features-record --beat light` (the GPU's),
    and *cpu*, `features-record --beat light-cpu` (the processor's), either or both. First the card (LIGHT_CARD_S;
    none with both takes: the beat opens on scene 1's card, the card memory said under the GPU take's window in
    scene 2, `draw_light_memory`); then its scenes, each opened by its card (LIGHT_SCENE_S, numbered in the order
    shown). With both takes, both single turns side by side (`light_sbs`), else the processor's single turn alone in
    real time from the window's first picture of its new screen to LIGHT_HOLD_S after its page done (the program's
    own moments, `light_meta`), never faster and never cut inside the turn; then, of the GPU's take, in one scene,
    the fast turns from the first to the page in front done and the background work after it in real time to the
    last page passed done (its right pane's stack enlarged beside it: `draw_light_stack`) - cut where the video
    would run past LIGHT_VIDEO_MOST_S, as much as it would: shown at the least LIGHT_BEHIND_SHOW_S from the page in
    front done and LIGHT_BEHIND_TAIL_S before the last page passed done, its seconds said -, then each turn back
    (with both takes the first LIGHT_BACKS_BOTH), the rests between them cut; the last picture held still
    LIGHT_END_S. Without the processor's take the GPU take's single turn is the card's alone. The captions and the
    fast scene's title say what the figures bear out (`light_claims`), the words by the stack only what it shows
    (`light_stack_said`), plain words elsewhere."""
    takes: dict[str, dict[str, Any]] = {}
    given: dict[str, Any] = {}
    made_up = False
    for kind, recording in ((LIGHT_SCENE, clips), (LIGHT_CPU, cpu)):
        if recording is None:
            continue
        takes[kind] = light_take_of(recording.src.meta, kind)
        given[kind] = recording
        made_up = made_up or bool(recording.src.meta.get("made_up"))
    card = light_card_of(takes, pictures=bool(given))
    figures = {kind: light_figures(take) for kind, take in takes.items()}
    claims = light_claims(figures[LIGHT_SCENE]) if LIGHT_SCENE in figures else {}
    scenes: list[LightScene] = []
    parts: list[LightPart] = []
    card_s = LIGHT_CARD_S if card["opens"] else 0.0
    u = card_s

    def turn_of(t: dict[str, Any], from_u: float, to_u: float, vs: bool = False) -> LightTurn:
        zero = float(t["turn_t"])
        first = None if t.get("first_ms") is None else float(t["first_ms"])
        done = None if t.get("done_ms") is None else float(t["done_ms"])
        single = figures[LIGHT_SCENE]["single"] if vs else None
        return LightTurn(from_u, to_u, zero, None if first is None else zero + first,
                         None if done is None else zero + done, None if first is None else first / 1000.0,
                         None if done is None else done / 1000.0, int(t.get("regions") or 0),
                         bool(t.get("spread")), str(t.get("role") or ""),
                         single["first_s"] if single else None, single["done_s"] if single else None)

    def show_of(kind: str, noted: list[dict[str, Any]], until: float | None = None) -> LightShow:
        """*kind*'s *noted* turns in one run of real time from *u*: from the first one's new screen to the last
        one's page done and LIGHT_HOLD_S more (or to the recording's moment *until*, ms)."""
        last = noted[-1]
        if last.get("done_ms") is None:
            raise SystemExit(f"the {kind} recording noted no page done for its {last.get('role')} turn: record it "
                             f"again")
        start = shown_from(given[kind], float(noted[0]["turn_t"])) or float(noted[0]["turn_t"])
        if noted[0].get("first_ms") is not None:
            start = min(start, float(noted[0]["turn_t"]) + float(noted[0]["first_ms"]))
        end = (float(last["turn_t"]) + float(last["done_ms"]) + LIGHT_HOLD_S * 1000.0) if until is None else until
        runs = max(0.05, (end - start) / 1000.0)
        froms = [u + max(0.0, (float(t["turn_t"]) - start) / 1000.0) for t in noted]
        froms[0] = u
        return LightShow(kind, start, runs, tuple(turn_of(t, a, b, vs=t.get("role") == "front")
                                                  for t, a, b in zip(noted, froms, [*froms[1:], u + runs])))

    def scene_of(kind: str, title: str) -> None:
        nonlocal u
        scenes.append(LightScene(len(scenes) + 1, title, u, kind))
        u += LIGHT_SCENE_S

    def part_of(kind: str, show: LightShow, caption: str, footer: str) -> None:
        nonlocal u
        parts.append(LightPart(kind, u, u + show.runs, caption, footer, (show,)))
        u += show.runs

    spreads: dict[str, tuple[float, float, float, float]] = {}
    side: dict[str, Any] = {}
    if LIGHT_SCENE in given and LIGHT_CPU in given:
        scene_of("sbs", SAID["light_scene_sbs" if card["same_turn"] else "light_scene_sbs_plain"].text)
        part, spreads, side = light_sbs(given, takes, figures, claims, card, u, turn_of)
        parts.append(part)
        u = part.to_u
    elif LIGHT_CPU in given:
        scene_of("cpu", SAID["light_scene_cpu"].text)
        part_of("cpu", show_of(LIGHT_CPU, light_turns_of(takes[LIGHT_CPU], "single")[:1]), card["columns"][-1]["name"],
                "")
    stack: list[LightStack] = []
    aligned: dict[str, Any] = {}
    front_done: float | None = None
    cut = shown_behind = 0.0
    if LIGHT_SCENE in given:
        take = takes[LIGHT_SCENE]
        fast = light_turns_of(take, "fast") + light_turns_of(take, "front")
        backs = light_turns_of(take, "back")
        stack, aligned = light_stack_shown(light_stack_notes(take), clips)
        stack = light_insets(stack, clips.src)
        if fast and not any(note.box is not None for note in stack):
            raise SystemExit("the light recording noted no stack of the pages in play in its right pane (a take made "
                             "before 2.9.0, or its pane hidden): record it again (features-record --beat light)")
        back_caption = SAID["light_part_back" if claims.get("behind_at_once") else "light_part_back_plain"].text
        if not card["opens"]:  # (both takes: the first turn back alone, the video within LIGHT_VIDEO_MOST_S)
            backs = backs[:LIGHT_BACKS_BOTH]
        if fast:
            scene_of("stack", SAID["light_scene_fast" if claims.get("front_first") else "light_scene_fast_plain"].text)
            caption = SAID["light_part_fast" if claims.get("front_first") else "light_part_fast_plain"].text
            show = show_of(LIGHT_SCENE, fast)  # (to the page in front done)
            front = fast[-1]
            front_done = float(front["turn_t"]) + float(front["done_ms"])
            behind_t = take.get("behind_done_t")
            if behind_t is not None and float(behind_t) > front_done:
                behind_t = float(behind_t)
                whole = show_of(LIGHT_SCENE, fast, behind_t + LIGHT_HOLD_S * 1000.0)
                after = sum(show_of(LIGHT_SCENE, [b]).runs for b in backs)
                over = u + whole.runs + after + LIGHT_END_S + FEATURES_END_S - LIGHT_VIDEO_MOST_S
                room = (behind_t - front_done) / 1000.0 - LIGHT_BEHIND_SHOW_S - LIGHT_BEHIND_TAIL_S
                if over > 0.0 and room >= LIGHT_CUT_MIN_S:
                    cut = min(room, max(over, LIGHT_CUT_MIN_S))
                    leaves = behind_t - (LIGHT_BEHIND_TAIL_S + cut) * 1000.0
                    shown_behind = (leaves - front_done) / 1000.0
                    part_of("stack", show_of(LIGHT_SCENE, fast, leaves), caption, "")
                    later = SAID["light_later"].text.replace("{s}", f"{cut:.0f}" if cut >= 10 else f"{cut:.1f}")
                    tail = LightShow(LIGHT_SCENE, behind_t - LIGHT_BEHIND_TAIL_S * 1000.0,
                                     LIGHT_BEHIND_TAIL_S + LIGHT_HOLD_S, ())
                    part_of("stack", tail, caption, later)
                else:
                    shown_behind = (behind_t - front_done) / 1000.0
                    part_of("stack", whole, caption, "")
            else:
                part_of("stack", show, caption, "")
        for back in backs:
            part_of("back", show_of(LIGHT_SCENE, [back]), back_caption, "")
    seconds = u + LIGHT_END_S
    refused = [name for name, holds in claims.items() if holds is False]
    facts = {"figures": figures, "claims": claims, "captions_refused": refused, "card": card,
             "shown": list(given), "scenes": [scene.title for scene in scenes],
             "memory": {kind: dict(take.get("memory") or {}) for kind, take in takes.items()},
             "runs_on": {kind: dict(take.get("runs_on") or {}) for kind, take in takes.items()},
             "made_up": made_up, "card_s": card_s, "side_by_side": side, "beat_s": round(seconds, 2),
             "behind_shown_s": round(shown_behind, 2), "behind_cut_s": round(cut, 2), "stack_notes": len(stack),
             "stack_shown": aligned}
    windows = {kind: (recording, recording.ground()) for kind, recording in given.items()}
    size = getattr(clips, "size", None)
    boxes = [light_plate(note.shown, size) for note in stack if note.shown is not None]
    zoom, high, wide = 1.0, 0.0, 0.0
    if boxes:
        w = max(b[2] - b[0] for b in boxes)
        h = max(b[3] - b[1] for b in boxes)
        zoom = min(MAX_ZOOM, (LIGHT_INSET_W - 2 * LIGHT_INSET_PAD) / max(1.0, w),
                   (LIGHT_INSET_H - 2 * LIGHT_INSET_PAD) / max(1.0, h))
        wide, high = w * zoom + 2 * LIGHT_INSET_PAD, h * zoom + 2 * LIGHT_INSET_PAD
    return LightPlan(card, windows, scenes, parts, round(seconds, 6), light_sub(made_up), figures, claims, facts,
                     tuple(stack), zoom, high, front_done, wide, card_s, spreads)


def light_sbs(given: dict[str, Any], takes: dict[str, dict[str, Any]], figures: dict[str, Any],
              claims: dict[str, Any], card: dict[str, Any], u: float,
              turn_of: Callable[..., LightTurn]) -> tuple[LightPart, dict[str, tuple[float, float, float, float]],
                                                         dict[str, Any]]:
    """Scene 1 with both takes (`light_plan`, from *u* seconds into the beat): the two single turns side by side, in
    real time, from the same moment after each one's turn - the later of the two first pictures of the new screen
    (the screen before is never shown) -, each to LIGHT_HOLD_S after its screen done and its last picture held
    after that (the GPU's at rest while the processor goes on), to LIGHT_SBS_READ_S after the later screen done;
    each take's spread (`light_spread`, found in its picture of the screen done); and the words of each moment
    (`LightSay`): from the turn "The same page turn on both sides" (no claim before a screen is done); at the GPU's
    screen done the GPU's line - "about as fast as you read" where its figures agree with the README's
    (`light_claims`' reading_pace), its seconds elsewhere - with its seconds a line after the first bubble;
    LIGHT_SBS_GPU_S later, the processor's first bubble come, that it works on the processor alone too, the reading
    on and its first bubble's seconds; at the processor's screen done its seconds. With the part, the spreads and
    the facts (numbers and keys only)."""
    singles = {kind: light_turns_of(takes[kind], "single")[:1] for kind in (LIGHT_SCENE, LIGHT_CPU)}
    for kind, noted in singles.items():
        if not noted or noted[0].get("first_ms") is None or noted[0].get("done_ms") is None:
            raise SystemExit(f"the {kind} recording noted no single turn lettered: record it again "
                             f"(features-record --beat {kind})")
    leads = []
    for kind, (t,) in singles.items():
        turn_t = float(t["turn_t"])
        shown = shown_from(given[kind], turn_t) or turn_t
        leads.append(min(shown, turn_t + float(t["first_ms"])) - turn_t)
    lead = max(0.0, *leads)
    shows, dones, spreads = [], {}, {}
    for kind, (t,) in singles.items():
        turn_t = float(t["turn_t"])
        start, done = turn_t + lead, turn_t + float(t["done_ms"])
        runs = max(0.05, (done + LIGHT_HOLD_S * 1000.0 - start) / 1000.0)
        dones[kind] = (done - start) / 1000.0
        shows.append(LightShow(kind, start, runs, (turn_of(t, u, u + runs),)))
        spreads[kind] = light_spread(given[kind], done + LIGHT_HOLD_S * 500.0)
    gpu, cpu = figures[LIGHT_SCENE]["single"], figures[LIGHT_CPU]["single"]

    def what(fig: dict[str, Any]) -> str:
        return SAID["light_done_two" if fig["two_pages"] else "light_done"].text

    def filled_in(key: str, fig: dict[str, Any], pace: float | None = None) -> str:
        words = what(fig)
        return (SAID[key].text.replace("{What}", words[:1].upper() + words[1:]).replace("{what}", words)
                .replace("{s}", f"{fig['done_s']:.1f}").replace("{l}", f"{pace:.2f}" if pace is not None else ""))

    pace = (gpu["done_s"] - gpu["first_s"]) / (gpu["regions"] - 1) if gpu["regions"] > 1 else None
    if claims.get("reading_pace"):
        said, under = SAID["light_sbs_gpu"].text, filled_in("light_sbs_pace", gpu, pace) if pace else ""
    else:
        said, under = filled_in("light_sbs_gpu_plain", gpu), filled_in("light_sbs_lines", gpu, pace) if pace else ""
    says = [LightSay(0.0, "turn", SAID["light_sbs_same" if card["same_turn"] else "light_sbs_turns"].text, "",
                     O_DIM),
            LightSay(dones[LIGHT_SCENE], "gpu", said, under, SPEED_GREEN),
            LightSay(dones[LIGHT_CPU], "cpu_done", filled_in("light_sbs_cpu_done", cpu),
                     SAID["light_sbs_note"].text if card["same_turn"] else "", SPEED_GREEN)]
    cpu_from = max(dones[LIGHT_SCENE] + LIGHT_SBS_GPU_S, cpu["first_s"] - lead / 1000.0 + LIGHT_MARK_S)
    if cpu_from < dones[LIGHT_CPU]:
        says.append(LightSay(cpu_from, "cpu", SAID["light_sbs_cpu"].text,
                             SAID["light_sbs_read"].text.replace("{s}", f"{cpu['first_s']:.1f}"), O_KEY))
    says.sort(key=lambda say: say.du)
    length = max(dones.values()) + LIGHT_SBS_READ_S
    part = LightPart("sbs", u, u + length, "", "", tuple(shows), tuple(says))
    facts = {"lead_s": round(lead / 1000.0, 3), "done_s": {k: round(v, 2) for k, v in dones.items()},
             "says": [[round(say.du, 2), say.key] for say in says], "line_every_s": None if pace is None else
             round(pace, 3), "spreads": {k: [round(v, 1) for v in box] for k, box in spreads.items()},
             "seconds": round(length, 2)}
    return part, spreads, facts


class FeaturesVideo:
    """The whole video: the opening (or none), the feature run, the end card (FEATURES_END_S, the `SAID` lines *rows*,
    with *version* in place of ``{version}``): ``len()``, `frame`, `frames`; every frame that shows a page with the
    dataset's credit in the same place (the end card shows none, and has none once the run's last frame has given way
    to it)."""

    def __init__(self, opening: Opening | None, run: FeatureRun, rows: Sequence[str] = FEATURES_END_ROWS,
                 version: str = ""):
        self.opening, self.run = opening, run
        self.size, self.fps, self.s, self.off = run.size, run.fps, run.s, run.off
        self.n_open = len(opening) if opening is not None else 0
        self.end = end_lines(rows=rows, version=version)
        self.n_end = int(round(FEATURES_END_S * self.fps))
        self.count = self.n_open + len(run) + self.n_end
        self._open_last: Image.Image | None = None
        self._run_last: Image.Image | None = None

    def __len__(self) -> int:
        return self.count

    @property
    def seconds(self) -> float:
        return self.count / self.fps

    def frames(self) -> Iterator[Image.Image]:
        for i in range(self.count):
            yield self.frame(i)

    def opening_last(self) -> Image.Image:
        """The opening's last frame without its credit (the first beat slides in over it; the credit stays put)."""
        if self._open_last is None:
            assert self.opening is not None
            image = self.opening.frame(self.n_open - 1).copy()
            ImageDraw.Draw(image).rectangle(self.opening.credit_box(), fill=O_BG)
            self._open_last = image
        return self._open_last

    def frame(self, i: int) -> Image.Image:
        if i < self.n_open:
            assert self.opening is not None
            return self.opening.frame(i)
        j = i - self.n_open
        if j < len(self.run):
            return self.run.frame(j, self.opening_last if self.opening is not None else None)

        def before() -> Image.Image:
            if self._run_last is None:
                self._run_last = self.run.frame(len(self.run) - 1)
            return self._run_last

        # (no page on the card: the credit goes with the run's last frame as the card comes up)
        return end_card_frame(self.size, self.s, self.off, self.end, (j - len(self.run)) / self.fps, before,
                              credit=False)

    def beat_starts(self) -> list[float]:
        """Where each beat of the run begins (seconds into the video)."""
        return [round((self.n_open + start) / self.fps, 3) for start in self.run.starts]

    def part_frames(self, ids: Sequence[str]) -> list[int]:
        """The frames of the parts *ids* (the opening's beats, "speed" for the opening's speed, the run's beats by id,
        "end" for the end card), in the video's order."""
        spans: dict[str, tuple[int, int]] = {}
        if self.opening is not None:
            for beat, (a, b) in self.opening.spans.items():
                spans[beat] = (int(round(a * self.fps)), int(round(b * self.fps)))
            spans["speed"] = (self.opening.parts, self.n_open)
        for k, f in enumerate(self.run.features):
            spans[f.id] = (self.n_open + self.run.starts[k], self.n_open + self.run.starts[k] + self.run.lengths[k])
        spans["end"] = (self.n_open + len(self.run), self.count)
        unknown = [i for i in ids if i not in spans]
        if unknown:
            raise SystemExit(f"no part {', '.join(unknown)} (there are: {', '.join(spans)})")
        return sorted({i for part in ids for i in range(*spans[part])})

    def summary(self) -> dict[str, Any]:
        return {"seconds": round(self.seconds, 2), "frames": self.count, "fps": self.fps, "size": list(self.size),
                "opening_s": round(self.n_open / self.fps, 2), "run_s": round(len(self.run) / self.fps, 2),
                "end_card_s": round(self.n_end / self.fps, 2), "beats": [f.id for f in self.run.features],
                "beat_starts_s": self.beat_starts()}


def features_problems() -> list[str]:
    """Every fixed text of the run that would not fit where it goes (none, as it should be)."""
    problems = []
    for f in (ERASE_BEAT, *FEATURES, *OPTIONAL_FEATURES):
        if f.layout == "erase":
            if [t.kind for t in f.tiles] != list(ERASE_STATES) or len(ERASE_AT) != len(ERASE_STATES):
                problems.append(f"{f.id} has not its three states")
            last = ERASE_AT[-1] + max(ERASE_FADE_S, FLASH_S)
            if list(ERASE_AT) != sorted(ERASE_AT) or last > f.seconds - BEAT_STILL_S:
                problems.append(f"{f.id}'s states do not come one after another before its still end")
            width = OPENING_SIZE[0] - ERASE_SLOT[2] - ERASE_STEPS_GAP - 36 - 44
            for tile in f.tiles:
                if len(wrap(tile.label.text, font(21), width)) > 3:
                    problems.append(f"{tile.label.text!r} takes more than three lines")
        if f.layout == "background":
            if [t.kind for t in f.tiles] != list(BEHIND_PARTS) or f.tiles[2].note is None:
                problems.append(f"{f.id} has not its four steps and the column's name")
            for tile in f.tiles:  # (the steps at the right of a picture at least 520 px wide)
                if len(wrap(tile.label.text, font(21), OPENING_SIZE[0] - BEHIND_SLOT[0] - 520 - BEHIND_STEPS_GAP
                            - 80)) > 3:
                    problems.append(f"{tile.label.text!r} takes more than three lines")
        if f.layout == "drawn":
            if [t.kind for t in f.tiles] != list(DRAWN_PARTS) or len(DRAWN_COLOURS) != len(DRAWN_PARTS):
                problems.append(f"{f.id} has not its five steps")
            starts, split_at = drawn_timeline()
            shown = [part for *_rest, part in DRAWN_SHOW if part is not None]
            if shown != list(DRAWN_PARTS):
                problems.append(f"{f.id}'s moments do not begin its steps in their order")
            if split_at + DRAWN_SPLIT_IN_S + BEAT_STILL_S > f.seconds + 1e-9:
                problems.append(f"{f.id}'s moments leave the page before and after no room before its still end")
            y = DRAWN_STEPS_Y
            for tile in f.tiles:
                y += 30 * len(wrap(tile.label.text, font(21), DRAWN_STEPS_W)) + DRAWN_STEPS_GAP
            if y - DRAWN_STEPS_GAP > DRAWN_EDITOR_SLOT[1] - 12:
                problems.append(f"{f.id}'s steps run into the region editor's part under them")
        if f.layout == "compare":
            if [t.kind for t in f.tiles] != list(COMPARE_PARTS) or len(COMPARE_COLOURS) != len(COMPARE_PARTS):
                problems.append(f"{f.id} has not its five steps")
            starts, split_at = drawn_timeline(COMPARE_SHOW)
            shown = [part for *_rest, part in COMPARE_SHOW if part is not None]
            if shown != list(COMPARE_PARTS):
                problems.append(f"{f.id}'s moments do not begin its steps in their order")
            if split_at + DRAWN_SPLIT_IN_S + BEAT_STILL_S > f.seconds + 1e-9:
                problems.append(f"{f.id}'s moments leave the line before and after no room before its still end")
            y = COMPARE_STEPS_Y
            for tile in f.tiles:
                lines = wrap(tile.label.text, font(21), COMPARE_STEPS_W)
                if len(lines) > 1:  # (a step a line: the editor's part under them as large as it can be)
                    problems.append(f"{tile.label.text!r} takes more than one line")
                y += 30 * len(lines) + COMPARE_STEPS_GAP
            if y - COMPARE_STEPS_GAP > COMPARE_EDITOR_SLOT[1] - 12:
                problems.append(f"{f.id}'s steps run into the region editor's part under them")
            if COMPARE_STEPS_X + 44 + COMPARE_STEPS_W > OPENING_SIZE[0] - 36 or COMPARE_PART_ZOOM > MAX_ZOOM:
                problems.append(f"{f.id}'s steps or the editor's part go past what the frame shows well")
            if not (COMPARE_HALVES[0][3] + 10 <= COMPARE_SAID_Y[0] < COMPARE_SAID_Y[1] <= 664
                    and COMPARE_SAID_Y[1] - COMPARE_SAID_Y[0] >= 2 * 1.3 * COMPARE_SAID_SIZES[-1]):
                problems.append(f"{f.id}'s lines under the pictures before and after do not fit under them")
            if COMPARE_CHANGED_AT + 1.0 > split_at or COMPARE_CHANGE_H < 2 * 1.3 * COMPARE_CHANGE_SIZES[-1] + 8:
                problems.append(f"{f.id}'s words that changed are not shown a second before the line before and "
                                f"after, or do not fit their band")
        if f.layout == "light":
            problems += light_problems()
        if 56 + text_width(filled(f.headline.text), font(HEADLINE_SIZE, bold=True)) > OPENING_SIZE[0] - 40:
            problems.append(f"{f.id}'s headline is too wide")
        if f.sub is not None and 58 + text_width(f.sub.text, font(SUB_LINE_SIZE)) > OPENING_SIZE[0] - 40:
            problems.append(f"{f.id}'s line under its headline is too wide")
        widths = {"row": row_widths(f.tiles), "grid": [590.0] * len(f.tiles)}.get(f.layout, [])
        for tile, width in zip(f.tiles, widths):
            if text_width(tile.label.text, font(22, bold=True)) > width - 20:
                problems.append(f"{tile.kind}'s label is too wide")
            if tile.note is not None and len(wrap(tile.note.text, font(14), width)) > 3:
                problems.append(f"{tile.kind}'s note takes too many lines")
        if f.layout == "not_done":
            if len(f.tiles) > 2 * 3:
                problems.append("more things barred than two columns of three")
            for tile in f.tiles:
                if tile.kind not in NOT_ICONS:
                    problems.append(f"{tile.kind} has no icon")
                if len(wrap(tile.label.text, font(23, bold=True), NOT_LABEL_W)) > 2:
                    problems.append(f"{tile.label.text!r} takes more than two lines")
    return problems


def light_problems() -> list[str]:
    """Every text of the light beat that would not fit where it goes, with the widest values a take can give (none, as
    it should be)."""
    problems = []
    width = OPENING_SIZE[0] - LIGHT_X - 36
    if LIGHT_SLOT[2] + 24 > LIGHT_X or LIGHT_X + 138 > OPENING_SIZE[0] - 36:
        problems.append("the light beat's window and stopwatch run into each other or past the frame")
    if 58 + text_width(SAID["light_sub"].text, font(SUB_LINE_SIZE)) > OPENING_SIZE[0] - 40:
        problems.append("light_sub is too wide for the line under the headline")
    # the scenes' cards: each title in one line across the frame, under its number (`light_scene_lines`)
    for key in ("light_scene_cpu", "light_scene_fast", "light_scene_fast_plain", "light_scene_sbs",
                "light_scene_sbs_plain"):
        if len(light_scene_lines(SAID[key].text)[1]) > 1:
            problems.append(f"{key} does not fit one line even at {LIGHT_SCENE_MIN_SIZE}")
    if (LIGHT_SCENE_BADGE[1] + LIGHT_SCENE_BADGE[2] + 20 > LIGHT_SCENE_TITLE_Y - LIGHT_SCENE_SIZE / 2
            or LIGHT_SCENE_TITLE_Y + LIGHT_SCENE_STEP + LIGHT_SCENE_SIZE / 2 > OPENING_SIZE[1] - 60
            or LIGHT_SCENE_W > OPENING_SIZE[0] - 120):
        problems.append("a scene's card runs into its number or past the frame")
    # the processor's scene: its name, the stopwatch, the first bubble's lines, the reading on in two lines, the
    # screen done's lines, each under the one before and above the window's foot
    if text_width(SAID["light_col_cpu"].text, font(22, bold=True)) > width:
        problems.append("light_col_cpu is too wide for the processor's scene")
    for key in ("light_cpu_first", "light_cpu_two", "light_cpu_page"):
        if text_width(SAID[key].text.replace("{s}", "888.8"), font(30, bold=True)) > width:
            problems.append(f"{key} is too wide for the processor's scene")
    if text_width(SAID["light_cpu_alone"].text, font(20)) > width:
        problems.append("light_cpu_alone is too wide for the processor's scene")
    reading = wrap(SAID["light_cpu_read"].text, font(20), width)
    if len(reading) > 2:
        problems.append("light_cpu_read takes more than two lines")
    if (LIGHT_CAPTION_Y + 32 > LIGHT_CPU_CLOCK_Y or LIGHT_CPU_CLOCK_Y + 74 + 24 > LIGHT_CPU_FIRST_Y
            or LIGHT_CPU_FIRST_Y + 84 + 14 > LIGHT_CPU_READ_Y or LIGHT_CPU_READ_Y + 27 * len(reading) + 24 > LIGHT_CPU_DONE_Y
            or LIGHT_CPU_DONE_Y + 84 > LIGHT_SLOT[3]):
        problems.append("the processor's scene's lines run into each other or past the window's foot")
    # the GPU's parts: each part's caption in at most three lines, the rows, the part's last line in two
    for key in ("light_part_fast", "light_part_fast_plain", "light_part_back", "light_part_back_plain"):
        if len(wrap(SAID[key].text, font(20, bold=True), width)) > 3:
            problems.append(f"{key} takes more than three lines")
    if LIGHT_CAPTION_Y + 3 * 27 + 12 > LIGHT_CLOCK_Y:
        problems.append("the light beat's captions run into its stopwatch")
    for key in ("light_first", "light_done", "light_done_two"):
        if text_width(SAID[key].text, font(18)) > width:
            problems.append(f"{key} is too wide for the stopwatch's rows")
    for key, value in (("light_regions", "88"), ("light_vs", "888.8")):
        said = SAID[key].text.replace("{n}", value).replace("{s}", value)
        if text_width(said, font(15)) > width:
            problems.append(f"{key} is too wide for the stopwatch's rows")
    # the stack's scene: the inset's label in a line, the inset, its words in at most three lines, the cut's line
    if text_width(SAID["light_inset"].text, font(15)) > width or LIGHT_INSET_W > width + 0.5:
        problems.append("the light beat's inset or its label is too wide")
    most = max(len(wrap(SAID[key].text, font(22, bold=True), width))
               for key in ("light_stack_wait", "light_stack_follow", "light_stack_done", "light_part_fast",
                           "light_part_fast_plain"))
    if most > 3:
        problems.append("a light stack's words take more than three lines")
    if (LIGHT_INSET_LABEL_Y + 20 > LIGHT_INSET_Y
            or LIGHT_INSET_Y + LIGHT_INSET_H + LIGHT_STATE_GAP + 30 * most + LIGHT_LATER_GAP + 28 > LIGHT_FOOT_Y):
        problems.append("the light stack's inset, its words and the cut's line run into each other or past the foot")
    if text_width(SAID["light_later"].text.replace("{s}", "88.8"), font(20, bold=True)) > width:
        problems.append("light_later is too wide")
    y = LIGHT_ROWS_Y + 2 * (40 + 24 + 22 + 12) + 34 + 2 * 21  # (the two rows, the lines lettered, the last line)
    if y > LIGHT_SLOT[3]:
        problems.append("the light beat's stopwatch rows run past the window's foot")
    # the card: the columns' names and the widest values in their columns, the rows' names left of them, the memory's
    # line and the line under it across the frame
    for key in ("light_col_gpu", "light_col_cpu"):
        if text_width(SAID[key].text, font(24, bold=True)) > LIGHT_COLUMN_W - 30:
            problems.append(f"{key} is too wide for its column")
    if text_width("888.8 s", font(50, bold=True)) > LIGHT_COLUMN_W - 30:
        problems.append("the card's values are too wide for their columns")
    for key in ("light_row_first", "light_row_two", "light_row_page"):
        if LIGHT_TABLE_X + text_width(SAID[key].text, font(28)) + 24 > LIGHT_COLUMNS_X[0]:
            problems.append(f"{key} runs into the card's first column")
    memory = (LIGHT_TABLE_X + text_width("88.8 GB", font(40, bold=True)) + 14
              + text_width(SAID["light_memory"].text.replace("{card}", "88"), font(26)))
    if memory > OPENING_SIZE[0] - 40:
        problems.append("the card's memory line is too wide")
    if LIGHT_TABLE_X + text_width(SAID["light_note_cpu"].text, font(22)) > OPENING_SIZE[0] - 40:
        problems.append("light_note_cpu is too wide for the card")
    if LIGHT_HEAD_Y < 88.0 + SUB_LINE_SIZE + 30 or LIGHT_ROW_Y[0] < LIGHT_HEAD_Y + 48:
        problems.append("the card's table runs into the line under the headline or its rows into its head")
    if LIGHT_NOTES_Y < LIGHT_MEMORY_Y + 56 or LIGHT_NOTES_Y + 40 > LIGHT_SLOT[3]:
        problems.append("the card's line runs into its memory line or past the window's foot")
    # with both takes: the card memory under the GPU take's window, whatever the window's shape, above the credit's
    # line, within the window's width at its narrowest (a window fitted by its height in LIGHT_MEMORY_SLOT)
    said = (text_width("88.8 GB", font(24, bold=True)) + 10
            + text_width(SAID["light_memory"].text.replace("{card}", "88"), font(19)))
    if (LIGHT_MEMORY_SLOT[:3] != LIGHT_SLOT[:3] or LIGHT_MEMORY_SLOT[3] + LIGHT_MEMORY_GAP + 32 > LIGHT_FOOT_Y
            or said > LIGHT_MEMORY_SLOT[2] - LIGHT_MEMORY_SLOT[0]):
        problems.append("the card memory under the GPU take's window runs past the credit's line or the window")
    # the side by side: the slots side by side within the frame, the names and stopwatches over them, the seconds
    # under them, the words of each moment under those in a line each (the widest values), above the credit's line
    (l0, t0, r0, b0), (l1, t1, r1, b1) = LIGHT_SBS_SLOTS
    if not (36.0 <= l0 < r0 + 12 <= l1 < r1 <= OPENING_SIZE[0] - 36 and t0 == t1 and b0 == b1):
        problems.append("the side by side's spreads are not side by side within the frame")
    slot_w = r0 - l0
    for key in ("light_col_gpu", "light_col_cpu"):
        if (text_width(SAID[key].text, font(22, bold=True)) + 16 + text_width(SAID["speed_clock"].text, font(14))
                + 10 + LIGHT_SBS_CLOCK_W > slot_w):
            problems.append(f"{key} and the stopwatch are too wide over the side by side's spread")
    if text_width("888.8 s", font(26, bold=True)) + 24 > LIGHT_SBS_CLOCK_W:
        problems.append("the side by side's stopwatch is too narrow")
    if (LIGHT_SBS_LABEL_Y - 19 < 88.0 + SUB_LINE_SIZE + 4 or LIGHT_SBS_LABEL_Y + 19 + 6 > t0
            or b0 + 6 > LIGHT_SBS_MARKS_Y or LIGHT_SBS_MARKS_Y + 30 > LIGHT_SBS_SAY_Y[0]
            or LIGHT_SBS_SAY_Y[1] - LIGHT_SBS_SAY_Y[0] < 1.3 * LIGHT_SBS_SAY_SIZES[0]
            or LIGHT_SBS_SAY_Y[1] + 1.3 * LIGHT_SBS_SAY_SIZES[1] > LIGHT_FOOT_Y):
        problems.append("the side by side's rows run into each other, the line under the headline or the credit's line")
    for key in ("light_first", "light_done", "light_done_two"):
        if (LIGHT_SBS_DONE_X * (key != "light_first") + 74 + text_width(SAID[key].text, font(17))
                > (LIGHT_SBS_DONE_X if key == "light_first" else slot_w)):
            problems.append(f"{key} is too wide under the side by side's spread")
    width = OPENING_SIZE[0] - 2 * l0 - 18
    big, small = (font(size, bold=k == 0) for k, size in enumerate(LIGHT_SBS_SAY_SIZES))
    for key, value in (("light_sbs_same", ""), ("light_sbs_turns", ""), ("light_sbs_gpu", ""),
                       ("light_sbs_gpu_plain", "two pages"), ("light_sbs_cpu", ""), ("light_sbs_cpu_done", "two pages"),
                       ("light_sbs_pace", "Two pages"), ("light_sbs_lines", ""), ("light_sbs_read", ""),
                       ("light_sbs_note", "")):
        said = (SAID[key].text.replace("{what}", value).replace("{What}", value).replace("{s}", "888.8")
                .replace("{l}", "8.88"))
        under = key in ("light_sbs_pace", "light_sbs_lines", "light_sbs_read", "light_sbs_note")
        if text_width(said, small if under else big) > width:
            problems.append(f"{key} is too wide for the side by side's line")
    return problems


def write_features(video: FeaturesVideo, out: Path, bitrate: int = FEATURES_BITRATE,
                   profile: str = "baseline") -> dict[str, Any]:
    """*video* as an MP4 at *bitrate* bits a second in the H.264 *profile* (Media Foundation's sink writer), its
    facts."""
    report = {"video": video.summary()}
    report["result"] = write_mp4(video.frames(), Path(out), video.size, video.fps, len(video), bitrate=int(bitrate),
                                 profile=profile)
    report["result"]["path"] = str(out)
    report["result"]["megabytes"] = round(Path(out).stat().st_size / 2 ** 20, 2)
    return report


def features_stills(video: FeaturesVideo, folder: Path) -> list[str]:
    """The opening's moments (`still_moments`, where the video has an opening), one frame of each beat at its fullest
    (all its tiles at their last moment, all its bubbles up; of the erase beat, each state at its fullest, just before
    the next one comes) and one of the end card, as PNG files in the scratch *folder* (they show the sample pages)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    if video.opening is not None:
        for s in still_moments(video.opening):
            path = folder / f"opening_{s:05.2f}s.png"
            video.frame(min(video.n_open - 1, max(0, int(round(s * video.fps))))).save(path)
            out.append(str(path))
    for k, f in enumerate(video.run.features):
        start = video.n_open + video.run.starts[k]
        if f.layout == "erase":  # (each state at its fullest, just before the next one comes)
            at = [int(round(turn * video.fps)) - 1 for turn in ERASE_AT[1:]]
            names = [f"beat_{k + 1}_{f.id}_{state}.png" for state in ERASE_STATES]
        elif f.layout in ("drawn", "compare"):  # (each step at its end, just before the next one's turn; then before
            # and after)
            plan, steps = ((video.run.drawn[f.id], DRAWN_PARTS) if f.layout == "drawn"
                           else (video.run.compare[f.id], COMPARE_PARTS))
            at = [int(round(plan.parts[part][1] * video.fps)) - 1 for part in steps]
            names = [f"beat_{k + 1}_{f.id}_{part}.png" for part in steps] + [f"beat_{k + 1}_{f.id}.png"]
        elif f.layout == "light":  # (its card, as `light-card` draws it, at its middle - where it opens on one -;
            # then `LightPlan.stills`: each scene's card at its middle, the side by side's words each at its fullest,
            # the processor's turn done, the stack paused, following and done, each turn back done, just before the
            # next; its end)
            plan = video.run.light[f.id]
            moments = plan.stills()
            card = plan.card_s > 0.0
            at = [int(round(plan.card_s / 2 * video.fps))] * card + [int(round(u * video.fps)) - (
                0 if name.startswith("scene") else 1) for u, name in moments]
            names = [LIGHT_CARD_STILL] * card + [f"beat_{k + 1}_{f.id}_{name}.png" for _u, name in moments]
            if plan.parts:
                names.append(f"beat_{k + 1}_{f.id}.png")
        else:
            at, names = [], [f"beat_{k + 1}_{f.id}.png"]
        at.append(video.run.lengths[k] - int(round(0.2 * video.fps)))
        for name, i in zip(names, at):
            path = folder / name
            video.frame(start + i).save(path)
            out.append(str(path))
    path = folder / "end_card.png"
    video.frame(video.count - int(round(0.6 * video.fps))).save(path)
    return out + [str(path)]


TURN_STILL_AT = (0.35, 0.7)  # a layer's work shown part of the way: this far through it


LIGHT_CARD_STILL = "light_card.png"  # the light beat's card among the stills (`features_stills`)


def light_card_image(takes: dict[str, dict[str, Any]], made_up: bool = False,
                     size: tuple[int, int] = OPENING_SIZE) -> Image.Image:
    """The light beat's opening card alone, as the video's frame shows it (its headline, the line under it,
    `draw_light_card`, the dataset's credit), from the light takes' notes *takes* (``light``, ``light-cpu``: their
    ``meta["light"]``) alone: no recording's picture, no window. The takes' turns are taken to follow, as they do
    in the video. With both takes the video opens on no card (scene 1 shows their figures side by side): the card
    is drawn all the same, for a post."""
    card = light_card_of(takes, pictures=bool(takes))
    beat = next(f for f in OPTIONAL_FEATURES if f.layout == "light")
    w, h = int(size[0]), int(size[1])
    s = min(w / OPENING_SIZE[0], h / OPENING_SIZE[1])
    off = ((w - OPENING_SIZE[0] * s) / 2, (h - OPENING_SIZE[1] * s) / 2)
    c = Canvas((w, h), s, off)
    draw_light_card(c, card, 1.0)
    headline(c, replace(beat, sub=light_sub(made_up)))
    return with_credit(c.image(), s, off)


def light_card_command(args: argparse.Namespace) -> dict[str, Any]:
    """`light-card`: the light beat's card alone into *args.out* (a PNG), from the made-up takes (*args.sample*), the
    takes' recordings (*args.with_takes*: ``light=LIGHT.zip``, ``light-cpu=LIGHT-CPU.zip``; their notes, no picture
    read) or their printed notes (*args.notes*: ``light=TAKE.json``, as features-record prints them - ``{"light_take":
    {...}}`` - or the notes themselves); the card's figures."""
    out = check_video_path(args.out)
    if out.suffix.lower() != ".png":
        raise SystemExit("the card is a PNG: --out NAME.png")
    given = [*(getattr(args, "with_takes", None) or []), *(getattr(args, "notes", None) or [])]
    if bool(args.sample) == bool(given):
        raise SystemExit("--sample, or the takes: --with light=LIGHT.zip, --with light-cpu=LIGHT-CPU.zip, "
                         "--notes light=TAKE.json")
    takes: dict[str, dict[str, Any]] = {}
    made_up = False
    if args.sample:
        for kind in (LIGHT_SCENE, LIGHT_CPU):
            clips = sample_light_source(take=kind)
            try:
                takes[kind] = dict(clips.src.meta[LIGHT_SCENE])
            finally:
                clips.close()
        made_up = True
    for item in getattr(args, "with_takes", None) or []:
        kind, path = light_given(item)
        meta = take_meta(check_scratch_path(path))
        takes[kind] = light_take_of(meta, kind)
        made_up = made_up or bool(meta.get("made_up"))
    for item in getattr(args, "notes", None) or []:
        kind, path = light_given(item)
        got = json.loads(Path(path).read_text(encoding="utf-8"))
        got = got if isinstance(got, dict) else {}
        printed = {k: v for k, v in got.items() if k.endswith("_take") and isinstance(v, dict)}
        take = dict(printed.get(f"{kind}_take") or (next(iter(printed.values())) if len(printed) == 1 else got))
        takes[kind] = light_take_of({LIGHT_SCENE: take}, kind)
        made_up = made_up or bool(take.get("made_up"))
    out.parent.mkdir(parents=True, exist_ok=True)
    light_card_image(takes, made_up).save(out)
    card = light_card_of(takes, pictures=bool(takes))
    return {"card": str(out), "columns": card["columns"], "memory": card["memory"], "made_up": made_up}


def light_given(item: str) -> tuple[str, Path]:
    """A take named on light-card's command line: ``light=PATH`` or ``light-cpu=PATH``."""
    kind, _eq, path = str(item).partition("=")
    if kind.strip() not in (LIGHT_SCENE, LIGHT_CPU) or not path.strip():
        raise SystemExit(f"{item!r}: light=PATH or light-cpu=PATH")
    return kind.strip(), Path(path.strip())


def turn_stills(video: FeaturesVideo, folder: Path) -> list[str]:
    """For each part whose texts take turns, a frame at its first moment (every text there, dimmed) and one at the
    brightest of its middle text's flash; for the read, the translation and the lettering of the opening's layers a
    frame at their work's start (gone back, nothing of it done again yet) and two of it part of the way
    (TURN_STILL_AT), as PNG files in the scratch *folder* (they show the sample pages)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = []

    def save(name: str, image: Image.Image) -> None:
        path = folder / f"{name}.png"
        image.save(path)
        out.append(str(path))

    peak = FLASH_S * FLASH_PEAK

    def middle(turns: Sequence[tuple[str, float]]) -> float:  # (the middle turn in time)
        return sorted(at for _text, at in turns)[len(turns) // 2]

    op = video.opening
    if op is not None:
        for part, turns in opening_turns().items():
            start = op.spans[part][0]
            save(f"opening_{part}_start", op.at(start))
            save(f"opening_{part}_flash", op.at(start + middle(turns) + peak))
        start = op.spans["layers"][0]
        for i, name in ((1, "read"), (3, "translate"), (4, "letter")):
            first, last = op.starts[i][0], op.starts[i][-1] + WORK_TAKE[i]
            save(f"opening_layers_{name}_start", op.at(start + first))
            for j, part in enumerate(TURN_STILL_AT):
                save(f"opening_layers_{name}_{j + 1}", op.at(start + lerp(first, last, part)))
    run = video.run
    for k, f in enumerate(run.features):
        turns = run.turns(k)
        if not turns:
            continue
        save(f"beat_{k + 1}_{f.id}_start", with_credit(run.beat_image(k, 0.0), run.s, run.off))
        save(f"beat_{k + 1}_{f.id}_flash", with_credit(run.beat_image(k, middle(turns) + peak), run.s, run.off))
    return out


def features_command(args: argparse.Namespace) -> dict[str, Any]:
    """`features`: the whole video - the opening, the feature run, the end card - into *args.out*, from the feature
    run's recording (deleted afterwards unless kept) and the opening's assets and speed; made-up ones with
    *args.sample*. A tile whose scene the recording lacks (one that failed while recording) is left out, and said.
    The erase beat is cut from the opening's assets, or with *args.erase_from* from another opening-record's (a page
    whose lettering on the drawing shows the erase better than the opening's page, which may hold none)."""
    out = check_video_path(args.out)
    if out.suffix.lower() != ".mp4":
        raise SystemExit("the video is an MP4: --out NAME.mp4")
    rate = float(getattr(args, "bitrate", FEATURES_BITRATE / 1e6))
    low, high = FEATURES_BITRATES
    if not low <= rate <= high:
        raise SystemExit(f"--bitrate is in Mbit/s, from {low:g} to {high:g}")
    stills = check_scratch_path(args.stills) if args.stills else None
    turn_folder = check_scratch_path(args.turn_stills) if getattr(args, "turn_stills", None) else None
    parts = [p.strip() for p in (getattr(args, "parts", "") or "").split(",") if p.strip()]
    asked: dict[str, Path | None] = {}
    for item in getattr(args, "with_beats", None) or []:
        beat, _eq, path = str(item).partition("=")
        asked[beat.strip()] = Path(path) if path.strip() else None
    only = bool(getattr(args, "only", False))  # (the beats --with names alone: no opening, no feature run)
    # (the light beat's processor take is no beat of its own: its card's second column and the scene of its turn,
    # or with no GPU take the beat alone)
    named = [LIGHT_SCENE if beat == LIGHT_CPU else beat for beat in asked]
    named = [beat for j, beat in enumerate(named) if beat not in named[:j]]
    features_of(named, only=only)  # (a beat it has not, or --only with none: said before anything is read)
    recording = None
    speed = None
    extra: dict[str, Any] = {}
    kept: list[Path] = []
    clips: WindowClips | None = None
    if args.sample:
        clips = None if only else sample_feature_sources()
        assets = None if args.no_opening or only else sample_opening_assets()
        extra = {beat: sample_beat_source(beat) for beat in asked}
    else:
        if args.recording is None and not only:
            raise SystemExit("--recording (or --sample, or --only with --with ID=RECORDING)")
        lacking = [beat for beat, path in asked.items() if path is None]
        if lacking:
            raise SystemExit(f"--with {lacking[0]}=RECORDING: the beat's own recording")
        recording = check_scratch_path(args.recording) if args.recording is not None and not only else None
        for beat, path in asked.items():
            kept.append(check_scratch_path(path))  # type: ignore[arg-type]
            extra[beat] = WindowClips(intro_tool().ZipSource(kept[-1]))
        clips = WindowClips(intro_tool().ZipSource(recording)) if recording is not None else None
        assets = None if args.no_opening or only or args.assets is None else load_opening_assets(args.assets)
        speed = Recording(args.speed) if args.speed is not None and assets is not None else None
    cut_from = assets  # (the erase beat: from the opening's assets, or from --erase-from's)
    if getattr(args, "erase_from", None) is not None and assets is not None:
        cut_from = load_opening_assets(check_scratch_path(args.erase_from))
    missing = [] if clips is None else sorted({kind for kind, scene in TILE_SCENES.items() if not clips.has(scene)})
    erase = cut_from is not None and erase_close(cut_from) is not None
    beats = features_of(named, missing, erase=erase, only=only)
    try:
        opening = Opening(assets, OPENING_SIZE, OPENING_FPS, speed) if assets is not None else None
        run = FeatureRun(beats, clips, OPENING_SIZE, OPENING_FPS, extra=extra, erase=cut_from if erase else None)
        video = FeaturesVideo(opening, run, version=code_version())
        report: dict[str, Any] = {"made_up": bool(args.sample), "tiles_left_out": missing}
        whose = "the opening's assets" if cut_from is assets else "the assets of --erase-from"
        if cut_from is not None and not erase:
            report["erase_left_out"] = f"{whose} hold no lettering on the drawing (or say nothing of it)"
        elif erase:
            report["erase_cut"] = [round(v, 1) for v in run.erase.box]  # type: ignore[union-attr]
            report["erase_from"] = "opening" if cut_from is assets else "erase-from"
        for beat, plan in [*run.drawn.items(), *run.compare.items(), *run.light.items()]:  # (what the recording
            report[f"{beat}_take"] = plan.facts  # says of the take: the notes of `drawn_program`, `compare_program`,
            # `light_program` - for the light beat its figures as the video shows them, `light_figures`)
        if stills is not None:
            report["stills"] = features_stills(video, stills)
        if turn_folder is not None:
            report["turn_stills"] = turn_stills(video, turn_folder)
        if parts and not args.stills_only:  # (a preview of some parts: the recording kept)
            frames = video.part_frames(parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            report["parts"] = {"ids": parts, "frames": len(frames), "seconds": round(len(frames) / video.fps, 2)}
            report["result"] = write_mp4((video.frame(i) for i in frames), out, video.size, video.fps, len(frames),
                                         bitrate=round(rate * 1e6), profile=getattr(args, "profile", "baseline"))
            report["result"]["megabytes"] = round(out.stat().st_size / 2 ** 20, 2)
        elif not args.stills_only:
            out.parent.mkdir(parents=True, exist_ok=True)
            report.update(write_features(video, out, round(rate * 1e6), getattr(args, "profile", "baseline")))
        if opening is not None and opening.speed is not None:
            report["speed"] = opening.speed.facts()
    finally:
        if clips is not None:
            clips.close()
        for more in extra.values():
            more.close()
        if speed is not None:
            speed.close()
    recordings = [p for p in [recording, *kept] if p is not None]
    if recordings and not args.stills_only and not parts and not args.keep_recording:
        for path in recordings:
            path.unlink(missing_ok=True)
        report["recording_deleted"] = not any(p.exists() for p in recordings)
    return report


def code_version() -> str:
    """TASlation's version, from the code (the end card's)."""
    from taslation import __version__

    return str(__version__)


BEHIND_AT_ONCE_MS = 2500.0  # the page turned back to, done behind the reader, shows and comes lettered this soon after
# the turn, or there is no beat (`behind_plan`)
BEHIND_SAME_PAGE = 1.0  # ... a picture of it as it is once lettered (64 x 64 grey, mean difference: the page there
# without its lettering differs by about 2)


# ---------------------------------------------------------------------------------------------------- made-up sources
SAMPLE_WINDOW = (960, 540)  # the made-up recordings' copies of the stand-in's client area
SAMPLE_MOMENTS = {  # each made-up scene's moments (ms from its start) and where its pointer is pressed
    "move": ({"handle": 1000, "done": 3000}, (1400, 2400)),
    "resize": ({"handle": 1000, "done": 3000}, (1400, 2400)),
    "add_region": ({"drawing": 1000, "done": 3000}, (1300, 2500)),
    "edit": ({"selected": 1000, "typing": 1500, "typed": 3000, "followed": 4000}, None),
    "font": ({"bold": 1000, "italic": 1600, "followed": 3200}, None),
    "sheet": ({"typing": 1000, "typed": 2000, "added": 2600, "done": 3200}, None),
    "find_replace": ({"opened": 700, "typed": 1800, "done": 2800}, None),
    "original": ({"on": 1000, "panel": 1600}, None),
    "reader": ({"clicked": 1500, "done": 2200}, None),
}


def sample_window(lettered: int | None, size: tuple[int, int] = SAMPLE_WINDOW, seed: int = 1
                  ) -> tuple[Image.Image, tuple[float, float, float, float], list[tuple[float, float, float, float]]]:
    """A made-up copy of the stand-in's window with the see-through layer over it (`made_up_layer`: its first
    *lettered* bubbles lettered, all with None; the two panes): the picture, where its page is and its bubbles (the
    copy's pixels)."""
    page, regions = made_up_page(seed, "read")
    capture, (x, y, k) = made_up_capture(page, size)
    layer = made_up_layer(capture.size, (x, y, k), regions, lettered)
    picture = Image.alpha_composite(capture.convert("RGBA"), layer).convert("RGB")
    boxes = [(x + a * k, y + b * k, x + c * k, y + d * k) for a, b, c, d in regions]
    return picture, (x, y, x + page.width * k, y + page.height * k), boxes


def sample_feature_sources() -> WindowClips:
    """A made-up recording of the feature run (drawn pages under a drawn see-through layer, its panes marked MADE-UP;
    no window, no model, no manga page)."""
    iv = intro_tool()
    a, page, boxes = sample_window(2)
    b, _page, _boxes = sample_window(None)
    images = {"frames/a.png": a, "frames/b.png": b}
    bubble = boxes[0] if boxes else (420.0, 120.0, 520.0, 240.0)
    pane = (SAMPLE_WINDOW[0] - 12 - max(60, round(SAMPLE_WINDOW[0] * 0.13)), 40.0, SAMPLE_WINDOW[0] - 12.0,
            SAMPLE_WINDOW[1] - 40.0)
    t = 1_700_000_000_000.0
    meta: dict[str, Any] = {"intro_format": iv.FORMAT, "made_up": True, "client": list(SAMPLE_WINDOW),
                            "page": [round(v, 1) for v in page], "scenes": [], "beats": {"page": {"lettered": t}},
                            "cuts": [], "regions": [], "pointer": [], "frames": [], "panes": [], "foot": []}
    for scene, (moments, press) in SAMPLE_MOMENTS.items():
        meta["scenes"].append({"id": scene, "t0": t, "t1": t + 6000.0, "failed": ""})
        meta["beats"][scene] = {k: t + v for k, v in moments.items()}
        meta["frames"] += [[t, "frames/a.png"], [t + 2500.0, "frames/b.png"]]
        for what in ("moving", "moved", "resizing", "resized", "added", "edited", "styled", "named", "replacing",
                     "hovered", "boxes"):
            meta["regions"].append({"t": t, "what": what, "box": list(bubble), "scene": scene})
        for what in ("text", "bold", "italic", "font", "term_entry", "rendering_entry", "find", "replace", "control"):
            meta["cuts"].append({"t": t, "what": what, "box": [pane[0] + 6, 60.0, pane[2] - 6, 82.0], "scene": scene})
        meta["cuts"].append({"t": t, "what": "panel", "box": list(pane), "scene": scene})
        for step in range(0, 6000, 100):
            down = press is not None and press[0] <= step < press[1]
            meta["pointer"].append([t + step, 300 + step // 30, 200 + step // 60, int(down)])
        t += 7000.0
    return WindowClips(iv.MemorySource(meta, images))


BEHIND_TURNS = 3  # the background recording's pages turned past (`BEHIND_SCRIPT`)


def sample_behind_source(raw_ms: float | None = None) -> WindowClips:
    """A made-up recording of the background beat's (a drawn page and the right pane beside it whose line of pages to
    go counts down, marked MADE-UP FRAMES; no window, no model, no manga page; a picture at least every 200 ms, as the
    record keeps the one before when nothing changed); *raw_ms*: the page turned back to stands this long as captured
    before it is lettered (lettered at once without)."""
    iv = intro_tool()
    size, page, side = (900, 620), (120.0, 40.0, 560.0, 600.0), (640.0, 30.0, 780.0, 610.0)
    images: dict[str, Image.Image] = {}

    def window(name: str, shade: int, togo: int, lines: int) -> str:
        image = Image.new("RGB", size, (32, 32, 32))
        d = ImageDraw.Draw(image)
        d.rectangle(page, fill=(shade, shade, shade))
        for j in range(lines):
            d.rectangle((page[0] + 60, page[1] + 60 + 40 * j, page[2] - 80, page[1] + 76 + 40 * j), fill=(40, 40, 46))
        d.rounded_rectangle(side, radius=8, fill=(28, 29, 33))
        for j in range(togo):
            y = side[1] + 40 + 30 * j
            d.rounded_rectangle((side[0] + 10, y, side[2] - 10 - (j % 3) * 12, y + 14), radius=4, fill=(92, 96, 106))
        d.text((page[0] + 16, page[3] - 16), "MADE-UP FRAMES", fill=(90, 90, 96), font=font(15, bold=True),
               anchor="ld")
        images[f"frames/{name}.png"] = image
        return f"frames/{name}.png"

    t0 = 1_700_000_000_000.0
    beats: dict[str, float] = {}
    frames = [[t0, window("start", 230, 0, 6)]]
    for k in range(1, BEHIND_TURNS + 1):
        beats[f"turn_{k}"] = t0 + 1000.0 * k
        frames.append([t0 + 1000.0 * k + 150.0, window(f"turn{k}", 120 if k % 2 else 230, k - 1, 0)])
    last = t0 + 1000.0 * BEHIND_TURNS
    shade = 120 if BEHIND_TURNS % 2 else 230
    fill = [[last + 400.0 + 300.0 * j, j + 1] for j in range(6)]
    for j in range(6):
        frames.append([last + 400.0 + 300.0 * j, window(f"show{j}", shade, BEHIND_TURNS - 1, j + 1)])
    beats["shown"] = last + 2400.0
    backlog = [[beats["shown"], BEHIND_TURNS - 1, 2 * (BEHIND_TURNS - 1) * 3]]
    togo = 2 * (BEHIND_TURNS - 1) * 3
    for j in range(2 * (BEHIND_TURNS - 1)):
        t = beats["shown"] + 400.0 + 350.0 * j
        togo -= 3
        backlog.append([t, (togo + 5) // 6, togo])
        frames.append([t + 120.0, window(f"bar{j}", shade, max(0, (togo + 2) // 3), 6)])
    beats["behind"] = beats["shown"] + 400.0 + 350.0 * (2 * BEHIND_TURNS - 2)
    beats["back_1"] = beats["behind"] + 1500.0
    beats["back_shown_1"] = beats["back_1"] + 350.0 + (raw_ms or 0.0)
    if raw_ms:
        frames.append([beats["back_1"] + 250.0, window("back_raw", 200, 0, 0)])
    frames.append([beats["back_1"] + 250.0 + (raw_ms or 0.0), window("back", 200, 0, 6)])
    end = beats["back_shown_1"] + 2000.0
    kept = []  # (the picture before again where none came for 200 ms)
    for (t, name), (t_next, _next) in zip(frames, frames[1:] + [[end, ""]]):
        kept.append([t, name])
        kept += [[t + 200.0 * j, name] for j in range(1, math.ceil((t_next - t) / 200.0))]
    meta: dict[str, Any] = {
        "intro_format": iv.FORMAT, "made_up": True, "client": list(size), "page": list(page),
        "scenes": [{"id": BEHIND_SCENE, "t0": t0, "t1": end, "failed": "", "fast": []}],
        "beats": {BEHIND_SCENE: beats}, "regions": [], "pointer": [], "panes": [], "foot": [],
        "cuts": [{"t": beats["shown"], "what": "page", "box": list(page), "scene": BEHIND_SCENE},
                 {"t": beats["shown"], "what": "side", "box": list(side), "scene": BEHIND_SCENE}],
        "frames": kept, "fill": fill, "backlog": backlog}
    return WindowClips(iv.MemorySource(meta, images))


SAMPLE_DRAWN = {  # the made-up drawn recording's moments (ms from its start), in the order `drawn_program` notes them
    "before": 1000, "editing": 3000, "drawing": 4000, "drawn": 5050, "read": 6400, "double": 7300, "opened": 8300,
    "erase_go": 9600, "erase": 10100, "erased": 11900, "selected": 12900, "typing": 13500, "typed": 14410,
    "retyped": 15000, "effects_go": 15700, "effects": 16200, "styled": 16600, "adjust_go": 17400, "adjust": 18000,
    "width_go": 18400, "width": 20800, "skew_go": 21000, "skew": 22200, "tremble_go": 22400, "tremble": 24800,
    "adjusted": 25300, "format_go": 26200, "format": 26600, "formatted": 27100, "save": 28100, "saved": 28800,
    "done": 30000, "after": 30600}
SAMPLE_DRAWN_END = 33100.0
SAMPLE_DRAWN_SIZE = (800, 450)
SAMPLE_AUTO = "Ribbit"  # the made-up program's own translation of the framed word (the English sound-word table's)
SAMPLE_DRAWN_BOXES = {  # where the made-up window has the word, the region and the region editor's parts (copy px)
    "page": (250, 30, 550, 440), "wall": (250, 112, 550, 250), "target": (275, 140, 525, 200),
    "added": (268, 132, 532, 208), "editor": (14, 40, 236, 430), "kind": (24, 46, 160, 64), "text": (24, 70, 226, 116),
    "format": (24, 222, 226, 242), "bold": (24, 222, 44, 242), "size_auto": (120, 222, 170, 242),
    "size": (176, 222, 226, 242), "erase": (24, 250, 226, 270), "effects": (24, 278, 226, 298),
    "adjust_btn": (24, 306, 104, 324), "shape_row": (24, 332, 226, 352), "width": (120, 332, 170, 352),
    "skew": (60, 332, 110, 352), "treatment_row": (24, 358, 226, 378), "tremble": (120, 358, 170, 378),
    "save": (160, 400, 226, 420), "left": (14, 40, 110, 200), "right": (690, 40, 786, 160)}


def sample_drawn_window(t: float) -> tuple[tuple[Any, ...], Callable[[], Image.Image]]:
    """The made-up drawn recording's window *t* ms after its start: what it shows (a key: the same key, the same
    picture) and how to draw it - a drawn page with a word drawn on a grey wall, two boxes of bubbles, the
    rectangle dragged round the word, the region translated as a sound effect and lettered by itself, erased, typed
    again, given an effect and adjusted, set bold, the region editor at the left while it is open, then Reader mode;
    marked MADE-UP FRAMES (no window, no model, no manga page)."""
    m, b = SAMPLE_DRAWN, SAMPLE_DRAWN_BOXES
    reader = m["before"] - 200 <= t < m["editing"] - 200 or t >= m["done"] - 300
    drag = None
    if m["drawing"] <= t < m["drawn"]:
        u = min(1.0, (t - m["drawing"]) / 1000.0)
        x0, y0, x1, y1 = b["added"]
        drag = (x0, y0, round(x0 + (x1 - x0) * u), round(y0 + (y1 - y0) * u))
    region = t >= m["drawn"]
    lettered = t >= m["read"] - 100
    erased = t >= m["erased"]  # (the made-up page follows the editor as the recording noted it: a while later)
    typed = 0 if t < m["typing"] else min(len(DRAWN_WORD), int((t - m["typing"]) // 70) + 1)
    shown_text = DRAWN_WORD if t >= m["retyped"] else (SAMPLE_AUTO if lettered else "")
    effect = t >= m["styled"]
    width = 100 - 10 * sum(1 for k in range(4) if t >= m["width_go"] + 600 * k + 400)
    skew = 4 * sum(1 for k in range(2) if t >= m["skew_go"] + 600 * k + 400)
    tremble = 80 - 10 * sum(1 for k in range(4) if t >= m["tremble_go"] + 600 * k + 400)
    bold = t >= m["format_go"] + 400
    formatted = t >= m["formatted"]  # (the page followed)
    editor = m["opened"] - 600 <= t < m["save"] + 200
    adjust = editor and t >= m["adjust"]
    selected = editor and m["selected"] <= t < m["typing"]  # (the program's translation selected)
    key = (reader, drag, region, lettered, erased, typed if editor else -1, shown_text, effect, width, skew, tremble,
           bold and editor, formatted, editor, adjust, selected)

    def middle_of(box: Sequence[float]) -> tuple[float, float]:
        return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2

    def draw() -> Image.Image:
        w, h = SAMPLE_DRAWN_SIZE
        image = Image.new("RGB", (w, h), (32, 32, 32))
        d = ImageDraw.Draw(image)
        d.rectangle((0, 0, w, 20), fill=(52, 54, 60))  # (the stand-in's band, cut off by the render)
        d.rectangle(b["page"], fill=(236, 236, 236))
        d.rectangle(b["wall"], fill=(150, 150, 154))
        for k in range(8):  # (the drawing behind the word)
            x = b["wall"][0] + 20 + 36 * k
            d.line((x, b["wall"][1], x + 24, b["wall"][3]), fill=(110, 110, 116), width=2)
        if not erased:  # the word drawn into the picture: thick strokes, a white rim
            x0, y0, x1, y1 = b["target"]
            for k in range(6):
                xa = x0 + 10 + k * (x1 - x0 - 20) / 6
                points = [(xa, y0 + 6), (xa + 26, y0 + 18), (xa + 8, y1 - 18), (xa + 30, y1 - 4)]
                d.line(points, fill=(255, 255, 255), width=17, joint="curve")
                d.line(points, fill=(12, 12, 12), width=9, joint="curve")
        if lettered:  # the region lettered: by the program first (erased flat), then as the editor says
            x0, y0, x1, y1 = b["added"]
            if not erased:
                d.rectangle((x0 + 4, y0 + 4, x1 - 4, y1 - 4), fill=(236, 236, 236))
            letters = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
            ld = ImageDraw.Draw(letters)
            face = font(36 if shown_text == SAMPLE_AUTO else 30, bold=True)  # (the program's own: as large as it fits)
            mid = ((x1 - x0) / 2, (y1 - y0) / 2)
            rim = 5 if effect else 2
            ld.text(mid, shown_text, font=face, fill=(10, 10, 10), anchor="mm", stroke_width=rim,
                    stroke_fill=(255, 255, 255))
            if formatted:  # (bold: the strokes heavier)
                ld.text(mid, shown_text, font=face, fill=(10, 10, 10), anchor="mm", stroke_width=1,
                        stroke_fill=(10, 10, 10))
            if width != 100 or skew:
                k = width / 100.0
                letters = letters.transform(letters.size, Image.AFFINE,
                                            (1 / k, math.tan(math.radians(skew)), (1 - 1 / k) * mid[0] - mid[1] *
                                             math.tan(math.radians(skew)), 0, 1, 0), Image.BICUBIC)
            image.paste(letters, (x0, y0), letters)
        d.text((b["page"][0] + 12, b["page"][3] - 10), "MADE-UP FRAMES", fill=(120, 120, 126), font=font(14, bold=True),
               anchor="ld")
        if not reader:  # editing: the boxes of the page's regions, the one added among them (Reader mode: none)
            boxes = [(270, 290, 340, 400), (470, 290, 540, 400)] + ([b["added"]] if region else [])
            for k, box in enumerate(boxes):
                d.rectangle(box, outline=O_KEY, width=2)
                d.rectangle((box[0], box[1] - 14, box[0] + 16, box[1]), fill=O_KEY)
                d.text((box[0] + 8, box[1] - 7), str(k + 1), fill=(0, 0, 0), font=font(11, bold=True), anchor="mm")
        if drag is not None:
            d.rectangle(drag, outline=(255, 255, 255), width=2)
        for side in ("left", "right"):
            d.rounded_rectangle(b[side], radius=8, fill=(28, 29, 33))
        d.rectangle((24, 56, 36, 68), outline=(200, 200, 206), width=2, fill=(72, 160, 255) if reader else None)
        d.text((42, 62), "Reader mode", fill=(200, 200, 206), font=font(12), anchor="lm")
        if editor:  # the region editor (a made-up one)
            d.rounded_rectangle(b["editor"], radius=6, fill=(44, 46, 52), outline=(90, 94, 104))
            d.text((b["kind"][0] + 2, middle_of(b["kind"])[1]), "Kind:", fill=(230, 230, 236), font=font(12),
                   anchor="lm")
            d.rectangle((b["kind"][0] + 40, b["kind"][1], b["kind"][2], b["kind"][3]), fill=(60, 62, 70))
            d.text((b["kind"][0] + 46, middle_of(b["kind"])[1]), "Sound effect", fill=(230, 230, 236), font=font(12),
                   anchor="lm")
            d.rectangle(b["text"], fill=(250, 250, 250))
            words = DRAWN_WORD[:typed] if typed else SAMPLE_AUTO
            if selected:
                d.rectangle((b["text"][0] + 4, b["text"][1] + 4, b["text"][0] + 8 + text_width(words, font(15)),
                             b["text"][1] + 24), fill=(72, 120, 200))
            d.text((b["text"][0] + 6, b["text"][1] + 6), words, fill=(255, 255, 255) if selected else (0, 0, 0),
                   font=font(15))
            d.rectangle(b["format"], fill=(60, 62, 70))  # (the format bar: B, the size and its Auto)
            d.rectangle(b["bold"], fill=(72, 160, 255) if bold else (90, 94, 104))
            d.text(middle_of(b["bold"]), "B", fill=(255, 255, 255), font=font(12, bold=True), anchor="mm")
            ax, ay = b["size_auto"][0] + 4, middle_of(b["size_auto"])[1]  # (Auto ticked: the size its own)
            d.rectangle((ax, ay - 5, ax + 10, ay + 5), outline=(200, 200, 206), fill=(72, 160, 255))
            d.text((ax + 14, ay), "Auto", fill=(230, 230, 236), font=font(12), anchor="lm")
            d.rectangle(b["size"], fill=(250, 250, 250))
            d.text((b["size"][0] + 6, middle_of(b["size"])[1]), "30" if t >= m["retyped"] else "36", fill=(0, 0, 0),
                   font=font(12), anchor="lm")
            rows = (("erase", "Erase: " + ("Redraw the picture" if t >= m["erase"] else "Automatic")),
                    ("effects", "Effects: " + ("Custom" if t >= m["width_go"] + 400 else "Tremble" if t >= m["effects"]
                                               else "None")))
            for name, words in rows:
                d.rectangle(b[name], fill=(60, 62, 70))
                d.text((b[name][0] + 6, (b[name][1] + b[name][3]) / 2), words, fill=(230, 230, 236), font=font(12),
                       anchor="lm")
            d.rectangle(b["adjust_btn"], fill=(90, 94, 110) if adjust else (60, 62, 70))
            d.text((b["adjust_btn"][0] + 6, b["adjust_btn"][1] + 9), "Adjust...", fill=(230, 230, 236),
                   font=font(12), anchor="lm")
            if adjust:
                d.rectangle(b["shape_row"], fill=(60, 62, 70))
                d.text((b["shape_row"][0] + 6, b["shape_row"][1] + 10), f"Skew: {skew}   Width: {width}",
                       fill=(230, 230, 236), font=font(12), anchor="lm")
                d.rectangle(b["treatment_row"], fill=(60, 62, 70))
                d.text((b["treatment_row"][0] + 6, b["treatment_row"][1] + 10), f"Tremble: {tremble} %",
                       fill=(230, 230, 236), font=font(12), anchor="lm")
            d.rectangle(b["save"], fill=(72, 120, 200))
            d.text(((b["save"][0] + b["save"][2]) / 2, b["save"][1] + 10), "Save", fill=(255, 255, 255),
                   font=font(12, bold=True), anchor="mm")
        return image

    return key, draw


def sample_drawn_source() -> WindowClips:
    """A made-up recording of the drawn beat's (`sample_drawn_window`'s pictures, a picture every 100 ms, the tool's
    pointer going where `drawn_program` takes it and pressed where it presses; no window, no model, no manga page)."""
    iv = intro_tool()
    m, b = SAMPLE_DRAWN, SAMPLE_DRAWN_BOXES
    t0 = 1_700_000_000_000.0
    images: dict[str, Image.Image] = {}
    names: dict[tuple[Any, ...], str] = {}
    frames = []
    for step in range(0, int(SAMPLE_DRAWN_END), 100):
        key, draw = sample_drawn_window(float(step))
        if key not in names:
            names[key] = f"frames/d{len(names)}.png"
            images[names[key]] = draw()
        frames.append([t0 + step, names[key]])

    def middle(box: Sequence[float]) -> tuple[float, float]:
        return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2

    a = b["added"]
    ways = [(0, (60, 62), 0), (m["before"] - 300, (30, 62), 1), (m["before"] - 200, (30, 62), 0),
            (m["before"] + 300, (60, 230), 0), (m["editing"] - 300, (30, 62), 1), (m["editing"] - 200, (30, 62), 0),
            (m["drawing"] - 300, (a[0], a[1]), 0), (m["drawing"], (a[0], a[1]), 1), (m["drawn"] - 50, (a[2], a[3]), 1),
            (m["drawn"], (a[2], a[3]), 0), (m["drawn"] + 400, (a[2] + 40, a[3] - 40), 0),
            (m["double"] - 400, middle(a), 0), (m["double"], middle(a), 1), (m["double"] + 120, middle(a), 0),
            (m["opened"], middle(b["kind"]), 0), (m["erase_go"], middle(b["kind"]), 0),
            (m["erase"] - 100, middle(b["erase"]), 1), (m["erase"], middle(b["erase"]), 0),
            (m["selected"], middle(b["text"]), 0), (m["effects_go"], middle(b["text"]), 0),
            (m["effects"] - 100, middle(b["effects"]), 1), (m["effects"], middle(b["effects"]), 0),
            (m["adjust_go"], middle(b["effects"]), 0), (m["adjust"] - 100, middle(b["adjust_btn"]), 1),
            (m["adjust"], middle(b["adjust_btn"]), 0), (m["width_go"], middle(b["width"]), 0),
            (m["width"], middle(b["width"]), 0), (m["skew_go"], middle(b["skew"]), 0),
            (m["skew"], middle(b["skew"]), 0), (m["tremble_go"], middle(b["tremble"]), 0),
            (m["tremble"], middle(b["tremble"]), 0), (m["format_go"] + 250, middle(b["bold"]), 0),
            (m["format_go"] + 350, middle(b["bold"]), 1), (m["format_go"] + 470, middle(b["bold"]), 0),
            (m["save"] - 600, middle(b["bold"]), 0), (m["save"] - 100, middle(b["save"]), 1),
            (m["save"], middle(b["save"]), 0), (m["saved"] + 300, (60, 62), 0), (m["done"] - 400, (30, 62), 1),
            (m["done"] - 300, (30, 62), 0), (m["done"] + 200, (60, 230), 0), (SAMPLE_DRAWN_END, (60, 230), 0)]
    pointer = []
    for (ta, pa, down), (tb, pb, _d) in zip(ways, ways[1:]):
        for step in range(int(ta), int(tb), 50):
            u = (step - ta) / max(1.0, tb - ta)
            pointer.append([t0 + step, round(lerp(pa[0], pb[0], u), 1), round(lerp(pa[1], pb[1], u), 1), down])
    beats = {name: t0 + at for name, at in m.items()}
    meta: dict[str, Any] = {
        "intro_format": iv.FORMAT, "made_up": True, "client": list(SAMPLE_DRAWN_SIZE), "crop_top": 20,
        "page": list(b["page"]), "scenes": [{"id": DRAWN_SCENE, "t0": t0, "t1": t0 + SAMPLE_DRAWN_END, "failed": ""}],
        "beats": {DRAWN_SCENE: beats}, "pointer": pointer, "frames": frames, "panes": [], "foot": [],
        "regions": [{"t": t0 + m[when], "what": what, "box": list(b[box]), "scene": DRAWN_SCENE}
                    for what, box, when in (("target", "target", "editing"), ("added", "added", "drawn"),
                                            ("region", "added", "read"))],
        "cuts": [{"t": t0 + m["opened"], "what": what, "box": list(b[what]), "scene": DRAWN_SCENE}
                 for what in ("editor", "kind", "text", "erase", "effects", "adjust_btn", "shape_row", "width", "skew",
                              "treatment_row", "tremble", "format", "save")],
        "drawn": {"made_up": 1, "dropped": 0, "kind": "sfx", "sound": "read", "auto_text": SAMPLE_AUTO,
                  "read_size": 36, "erase": "inpaint", "erased_with": "model", "art_erase": "lama",
                  "preset": DRAWN_PRESET, "preset_taken": 1, "adjusted": [v for _k, v, _by in DRAWN_ADJUST],
                  "bold": 1, "auto_size": 30, "size_typed": 0, "size": 30, "size_share": 0.39, "size_kept": 1,
                  "size_fits": 1, "reader_mode": 1, "fallbacks": []}}
    return WindowClips(iv.MemorySource(meta, images))


SAMPLE_COMPARE = {  # the made-up compare recording's moments (ms from its start), in the order `compare_program`
    # notes them
    "before": 1000, "translated": 1600, "editing": 4400, "double": 5800, "opened": 6700, "compare_go": 7700,
    "compare": 8300, "compared": 9900, "pick_go": 14300, "picked": 14900, "taken": 16300, "followed": 16400,
    "save": 19400, "saved": 20000, "done": 21200, "after": 21800}
SAMPLE_COMPARE_END = 24300.0
SAMPLE_COMPARE_FOLLOWS = 400  # the made-up page shows the row taken this many ms after the click (during the hold)
SAMPLE_COMPARE_ROWS = (  # the made-up model's answers, a row each (`subjects.grouped`: the subjects that gave the same
    # one on one row); made-up words, none of a page's
    (("i",), "Did I lose my key?"), (("we",), "Did we lose our key?"),
    (("you-familiar", "you"), "Did you lose your key?"), (("he",), "Did he lose his key?"),
    (("she",), "Did she lose her key?"), (("they",), "Did they lose their key?"))
SAMPLE_COMPARE_TAKEN = 2  # the row of COMPARE_SUBJECT, which the made-up take clicks
SAMPLE_COMPARE_BEFORE = "Did he lose his key?"  # the made-up program's line: the wrong person (two words change)
SAMPLE_COMPARE_BOXES = {  # where the made-up window has the page, the line and the region editor's parts (copy px;
    # the editor beside the page, as the take keeps it off the page's cut)
    "page": (320, 30, 620, 440), "bubble": (506, 96, 604, 264), "region": (510, 100, 600, 260),
    "other": (350, 200, 420, 320), "editor": (14, 40, 300, 430), "subject": (20, 50, 294, 68),
    "subject_box": (78, 50, 160, 68), "compare_btn": (214, 50, 294, 68), "frame": (20, 72, 294, 182),
    "text": (20, 300, 294, 350), "save": (230, 400, 294, 420), "left": (14, 40, 110, 200),
    "right": (690, 40, 786, 160)}
SAMPLE_ROW_Y = (74, 90, 106, 134, 150, 166)  # each made-up row's top (the third one two lines high)


def sample_compare_window(t: float) -> tuple[tuple[Any, ...], Callable[[], Image.Image]]:
    """The made-up compare recording's window *t* ms after its start: what it shows (a key: the same key, the same
    picture) and how to draw it - a drawn page with a tall bubble lettered with a made-up line, another bubble
    lettered beside it (where a cut of the page round the line made without the lettered regions runs through it), the
    region editor at the left while it is open (its Subject row, Compare, the rows once the made-up model answered,
    the translation's box lit a moment when a row is taken, Save), the line lettered anew when the page follows, then
    Reader mode; marked MADE-UP FRAMES (no window, no model, no manga page)."""
    from taslation import subjects

    m, b = SAMPLE_COMPARE, SAMPLE_COMPARE_BOXES
    reader = m["before"] - 200 <= t < m["editing"] - 200 or t >= m["done"] - 300
    editor = m["double"] + 400 <= t < m["save"] + 200
    asking = m["compare"] <= t < m["compared"]
    rows = editor and t >= m["compared"]
    picked = t >= m["picked"]
    lit_box = editor and m["picked"] <= t < m["picked"] + 1200  # (`review.FLASH_MS`)
    followed = t >= m["picked"] + SAMPLE_COMPARE_FOLLOWS
    key = (reader, editor, asking, rows, picked, lit_box, followed)

    def draw() -> Image.Image:
        w, h = SAMPLE_DRAWN_SIZE
        image = Image.new("RGB", (w, h), (32, 32, 32))
        d = ImageDraw.Draw(image)
        d.rectangle((0, 0, w, 20), fill=(52, 54, 60))  # (the stand-in's band, cut off by the render)
        d.rectangle(b["page"], fill=(236, 236, 236))
        for k in range(6):  # (the drawing round the bubbles)
            y = b["page"][1] + 30 + 66 * k
            d.line((b["page"][0] + 10, y, b["page"][0] + 160, y + 40), fill=(150, 150, 156), width=3)
        d.ellipse(b["bubble"], fill=(252, 252, 252), outline=(20, 20, 20), width=3)
        d.ellipse(grown(b["other"], 4), fill=(252, 252, 252), outline=(20, 20, 20), width=3)
        for k, word in enumerate(("WAIT", "FOR", "ME!")):  # (the other bubble's made-up lettering)
            d.text(((b["other"][0] + b["other"][2]) / 2, (b["other"][1] + b["other"][3]) / 2 + 22 * (k - 1)), word,
                   fill=(10, 10, 10), font=font(17, bold=True), anchor="mm")
        words = (SAMPLE_COMPARE_ROWS[SAMPLE_COMPARE_TAKEN][1] if followed else SAMPLE_COMPARE_BEFORE).upper().split()
        mid = ((b["region"][0] + b["region"][2]) / 2, (b["region"][1] + b["region"][3]) / 2)
        for k, word in enumerate(words):  # (the line lettered a word a row, as in a tall bubble)
            d.text((mid[0], mid[1] + 22 * (k - (len(words) - 1) / 2)), word, fill=(10, 10, 10),
                   font=font(17, bold=True), anchor="mm")
        d.text((b["page"][0] + 12, b["page"][3] - 10), "MADE-UP FRAMES", fill=(120, 120, 126), font=font(14, bold=True),
               anchor="ld")
        if not reader:  # editing: the boxes of the page's regions (Reader mode: none)
            for k, box in enumerate((b["other"], b["region"])):
                d.rectangle(box, outline=O_KEY, width=2)
                d.rectangle((box[0], box[1] - 14, box[0] + 16, box[1]), fill=O_KEY)
                d.text((box[0] + 8, box[1] - 7), str(k + 1), fill=(0, 0, 0), font=font(11, bold=True), anchor="mm")
        for side in ("left", "right"):
            d.rounded_rectangle(b[side], radius=8, fill=(28, 29, 33))
        d.rectangle((24, 56, 36, 68), outline=(200, 200, 206), width=2, fill=(72, 160, 255) if reader else None)
        d.text((42, 62), "Reader mode", fill=(200, 200, 206), font=font(12), anchor="lm")
        if editor:  # the region editor (a made-up one)
            ink, field_bg = (230, 230, 236), (60, 62, 70)
            d.rounded_rectangle(b["editor"], radius=6, fill=(44, 46, 52), outline=(90, 94, 104))
            sy = (b["subject"][1] + b["subject"][3]) / 2
            d.text((b["subject"][0] + 2, sy), "Subject:", fill=ink, font=font(12), anchor="lm")
            d.rectangle(b["subject_box"], fill=field_bg)
            d.text((b["subject_box"][0] + 6, sy), subjects.WORDS[COMPARE_SUBJECT if picked else ""], fill=ink,
                   font=font(12), anchor="lm")
            d.rectangle(b["compare_btn"], fill=(56, 58, 64) if asking else (90, 94, 110))
            d.text(((b["compare_btn"][0] + b["compare_btn"][2]) / 2, sy), "Compare",
                   fill=(130, 132, 140) if asking else ink, font=font(12), anchor="mm")
            if rows:  # Compare's rows: a button, the subjects, the translation
                for k, ((keys, said), y) in enumerate(zip(SAMPLE_COMPARE_ROWS, SAMPLE_ROW_Y)):
                    on = picked and k == SAMPLE_COMPARE_TAKEN
                    d.ellipse((24, y + 2, 34, y + 12), outline=ink, width=1, fill=(72, 160, 255) if on else None)
                    who = " / ".join(subjects.WORDS[key] for key in keys)
                    if len(keys) > 1:
                        who = who.replace(" / ", " /\n")
                    d.multiline_text((40, y), who, fill=ink, font=font(11), spacing=2)
                    d.text((132, y), said, fill=ink, font=font(11))
            for k in range(2):  # (the hint and the reader's note: their boxes)
                d.rectangle((20, 196 + 40 * k, 294, 212 + 40 * k), fill=field_bg)
            d.rectangle(b["text"], fill=(255, 236, 150) if lit_box else (250, 250, 250))
            d.text((b["text"][0] + 6, b["text"][1] + 6),
                   SAMPLE_COMPARE_ROWS[SAMPLE_COMPARE_TAKEN][1] if picked else SAMPLE_COMPARE_BEFORE, fill=(0, 0, 0),
                   font=font(13))
            d.rectangle(b["save"], fill=(72, 120, 200))
            d.text(((b["save"][0] + b["save"][2]) / 2, b["save"][1] + 10), "Save", fill=(255, 255, 255),
                   font=font(12, bold=True), anchor="mm")
        return image

    return key, draw


def sample_compare_source() -> WindowClips:
    """A made-up recording of the compare beat's (`sample_compare_window`'s pictures, a picture every 100 ms, the
    tool's pointer going where `compare_program` takes it and pressed where it presses; no window, no model, no manga
    page)."""
    iv = intro_tool()
    m, b = SAMPLE_COMPARE, SAMPLE_COMPARE_BOXES
    t0 = 1_700_000_000_000.0
    images: dict[str, Image.Image] = {}
    names: dict[tuple[Any, ...], str] = {}
    frames = []
    for step in range(0, int(SAMPLE_COMPARE_END), 100):
        key, draw = sample_compare_window(float(step))
        if key not in names:
            names[key] = f"frames/c{len(names)}.png"
            images[names[key]] = draw()
        frames.append([t0 + step, names[key]])

    def middle(box: Sequence[float]) -> tuple[float, float]:
        return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2

    line, row = middle(b["region"]), (200, SAMPLE_ROW_Y[SAMPLE_COMPARE_TAKEN] + 6)
    ways = [(0, (60, 230), 0), (m["before"] - 600, (30, 62), 0), (m["before"] - 300, (30, 62), 1),
            (m["before"] - 200, (30, 62), 0), (m["before"] + 300, (60, 230), 0), (m["editing"] - 600, (30, 62), 0),
            (m["editing"] - 300, (30, 62), 1), (m["editing"] - 200, (30, 62), 0), (m["editing"] + 300, (60, 230), 0),
            (m["double"] - 1500, line, 0), (m["double"], line, 1), (m["double"] + 50, line, 0),
            (m["double"] + 100, line, 1), (m["double"] + 150, line, 0), (m["opened"], (150, 120), 0),
            (m["compare_go"], (150, 120), 0), (m["compare"] - 120, middle(b["compare_btn"]), 1),
            (m["compare"], middle(b["compare_btn"]), 0), (m["pick_go"], middle(b["compare_btn"]), 0),
            (m["picked"] - 120, row, 1), (m["picked"], row, 0), (m["save"] - 700, row, 0),
            (m["save"] - 120, middle(b["save"]), 1), (m["save"], middle(b["save"]), 0),
            (m["saved"] + 300, (60, 62), 0), (m["done"] - 400, (30, 62), 1), (m["done"] - 300, (30, 62), 0),
            (m["done"] + 200, (60, 230), 0), (SAMPLE_COMPARE_END, (60, 230), 0)]
    pointer = []
    for (ta, pa, down), (tb, pb, _d) in zip(ways, ways[1:]):
        for step in range(int(ta), int(tb), 50):
            u = (step - ta) / max(1.0, tb - ta)
            pointer.append([t0 + step, round(lerp(pa[0], pb[0], u), 1), round(lerp(pa[1], pb[1], u), 1), down])
    beats = {name: t0 + at for name, at in m.items()}
    rows = union(b["subject"], b["frame"])
    meta: dict[str, Any] = {
        "intro_format": iv.FORMAT, "made_up": True, "client": list(SAMPLE_DRAWN_SIZE), "crop_top": 20,
        "page": list(b["page"]),
        "scenes": [{"id": COMPARE_SCENE, "t0": t0, "t1": t0 + SAMPLE_COMPARE_END, "failed": ""}],
        "beats": {COMPARE_SCENE: beats}, "pointer": pointer, "frames": frames, "panes": [], "foot": [],
        "regions": [{"t": t0 + m["before"], "what": what, "box": list(box), "scene": COMPARE_SCENE}
                    for what, box in (("target", b["region"]), ("region", b["region"]), ("lettered", b["other"]),
                                      ("lettered", b["region"]))],
        "cuts": [{"t": t0 + m[when], "what": what, "box": list(box), "scene": COMPARE_SCENE}
                 for what, box, when in (("editor", b["editor"], "opened"), ("subject", b["subject"], "opened"),
                                         ("rows", rows, "compared"), ("pick_rows", rows, "pick_go"),
                                         ("text", b["text"], "taken"), ("save", b["save"], "followed"))],
        COMPARE_SCENE: {
            "made_up": 1, "index": 1, "answer_before": answer_of(SAMPLE_COMPARE_BEFORE, COMPARE_ANSWER_MOST),
            "subject_before": "", "rows": len(SAMPLE_COMPARE_ROWS),
            "row_subjects": [list(keys) for keys, _t in SAMPLE_COMPARE_ROWS], "wanted": COMPARE_SUBJECT,
            "answer_wanted": answer_of(SAMPLE_COMPARE_ROWS[SAMPLE_COMPARE_TAKEN][1], COMPARE_ANSWER_MOST),
            "compare_s": 1.6, "row_taken": SAMPLE_COMPARE_TAKEN,
            "answer_taken": answer_of(SAMPLE_COMPARE_ROWS[SAMPLE_COMPARE_TAKEN][1], COMPARE_ANSWER_MOST),
            "box_changed": 1, "subject_after": COMPARE_SUBJECT, "subject_changed": 1, "page_followed": 1,
            "saved_new_set": 1,
            "answer_after": answer_of(SAMPLE_COMPARE_ROWS[SAMPLE_COMPARE_TAKEN][1], COMPARE_ANSWER_MOST),
            "subject_saved": COMPARE_SUBJECT, "reader_mode": 1}}
    return WindowClips(iv.MemorySource(meta, images))


SAMPLE_LIGHT = (  # the made-up GPU take's turns, in LIGHT_ROLES' order: its role, its screen's first page, ms from the
    # turn to the first bubble and to the page done (None: turned past before), the regions translated there, and how
    # long the made-up window stays on the screen after the turn (to the next turn)
    ("single", 4, 700.0, 4900.0, 15, 6400.0), ("fast", 6, 720.0, None, 16, 900.0), ("fast", 8, 760.0, None, 13, 900.0),
    ("front", 10, 760.0, 5100.0, 17, 6600.0 + 9000.0), ("back", 8, 180.0, 1500.0, 13, 3000.0),
    ("back", 6, 170.0, 1400.0, 16, 2500.0))
SAMPLE_LIGHT_BEHIND = 9000.0  # ... the made-up pages passed done this long after the page in front
SAMPLE_LIGHT_CPU = (("single", 4, 2600.0, 17400.0, 15, 18900.0),)  # the made-up processor's take: its single turn
# (about 3.5 times the GPU's 4.9 s; the README says about 4 times of a screen of two pages)
SAMPLE_LIGHT_MEMORY = {"card_mib": 6144, "peak_mib": 3170, "python_mib": 1580, "engine_mib": 1650, "samples": 24,
                       "engines": 1}  # ... and what the GPU take says of the card (made up)
SAMPLE_LIGHT_SIZE = (900, 540)
SAMPLE_LIGHT_PAGE = (60.0, 40.0, 720.0, 520.0)  # the made-up window's spread (the copy's pixels), and beside it ...
SAMPLE_LIGHT_STACK = (736.0, 30.0, 884.0, 330.0)  # ... the made-up right pane's column (the copy's pixels): the first
# page passed paused from the second fast turn, then the page in front working and two pages passed paused, one
# following after the other once it is done, all done, and none 2.5 s later (`sample_light_source`), drawn a page a
# row with its state under it in
SAMPLE_LIGHT_STATE_COLOURS = {"working": (245, 166, 35), "waiting": (120, 124, 132), "done": (0, 178, 130),
                              "failed": (230, 80, 70)}  # these colours


def sample_light_source(memory: dict[str, Any] | None = None, ran_on: str = "gpu",
                        front: tuple[float, float] | None = None, back_ms: float | None = None,
                        take: str = LIGHT_SCENE, stack: bool = True,
                        behind: float = SAMPLE_LIGHT_BEHIND) -> WindowClips:
    """A made-up recording of a light take (a drawn window of two pages, the lines lettered one after another from
    each turn's first bubble to its page done, marked MADE-UP FRAMES; a picture every 100 ms; no window, no model, no
    manga page): of the GPU's take `SAMPLE_LIGHT`'s turns, the right pane's counts of the pages passed going down after
    the page in front is done; of the processor's (*take* ``light-cpu``) `SAMPLE_LIGHT_CPU`'s one turn, no card read,
    every part on the processor. *memory*, *ran_on*: what the GPU take's notes say of the card and of where its work
    ran; *front*, *back_ms*: other times for the page in front (first, done ms) and for each turn back's page done;
    *stack*: the GPU take's right pane's stack of the pages in play drawn at SAMPLE_LIGHT_STACK and noted (False:
    none, as a take made before it); *behind*: the pages passed done this long (ms) after the page in front."""
    iv = intro_tool()
    cpu = take == LIGHT_CPU
    if cpu:
        memory, ran_on = light_memory([], 0, (), 0.0, 0.0, None), "cpu"
    w, h = SAMPLE_LIGHT_SIZE
    top = 20
    page = SAMPLE_LIGHT_PAGE
    images: dict[str, Image.Image] = {}
    stacks: list[list[Any]] = []  # (the made-up stack's notes: [t, box or [], states, more])

    def states_at(when: float) -> list[str]:
        found: list[str] = []
        for row in stacks:
            if row[0] > when:
                break
            found = list(row[2]) if row[1] else []
        return found

    def window(screen: int, lettered: int, regions: int, states: Sequence[str] = ()) -> str:
        name = f"frames/l{screen}_{lettered}{'_' + '-'.join(states) if states else ''}.png"
        if name not in images:
            image = Image.new("RGB", (w, h), (32, 32, 32))
            d = ImageDraw.Draw(image)
            d.rectangle((0, 0, w, top), fill=(54, 56, 62))  # (the stand-in's title and band)
            shade = (226, 222, 214) if screen % 4 else (206, 214, 226)
            mid = (page[0] + page[2]) / 2
            d.rectangle((page[0], page[1], mid - 4, page[3]), fill=shade)
            d.rectangle((mid + 4, page[1], page[2], page[3]), fill=shade)
            for j in range(regions):
                x = page[0] + 24 + (j % 4) * 156
                y = page[1] + 24 + (j // 4) * 80
                d.rounded_rectangle((x, y, x + 140, y + 52), radius=8,
                                    fill=(250, 250, 250) if j < lettered else (180, 180, 186))
                if j < lettered:
                    d.rectangle((x + 16, y + 20, x + 124, y + 30), fill=(40, 40, 46))
            d.text((page[0] + 16, page[3] - 16), f"MADE-UP FRAMES {screen}", fill=(90, 90, 96),
                   font=font(15, bold=True), anchor="ld")
            if states:  # (the made-up column: a page a row, the page in front at the top, each with its state's
                # mark and word under it, the page at work framed)
                x0, y0, x1, y1 = SAMPLE_LIGHT_STACK
                d.rectangle((x0, y0, x1, y1), fill=(24, 26, 30))
                for j, state in enumerate(states):
                    colour = SAMPLE_LIGHT_STATE_COLOURS.get(state, (200, 200, 200))
                    y = y0 + 10 + 72 * j
                    d.rectangle((x0 + 10, y, x1 - 10, y + 46), fill=(214, 212, 206) if state != "waiting"
                                else (150, 150, 150), outline=colour if state == "working" else (90, 90, 96),
                                width=3 if state == "working" else 1)
                    d.ellipse((x0 + 10, y + 52, x0 + 24, y + 66), fill=colour)
                    word = {"working": "working", "waiting": "paused", "done": "done"}.get(state, "not done")
                    d.text((x0 + 30, y + 66), word, fill=(236, 238, 242), font=font(13, bold=True), anchor="ld")
            images[name] = image
        return name

    t0 = 1_700_000_000_000.0
    beats: dict[str, float] = {}
    frames: list[list[Any]] = []
    turns: list[dict[str, Any]] = []
    backlog: list[list[float]] = [[t0, 0, 0]]
    step, t = 100.0, t0
    frames.append([t, window(2, 99, 12)])  # (the start's screen, lettered)
    t += 1000.0
    backs = 0
    for k, (role, screen, first, done, regions, stay) in enumerate(SAMPLE_LIGHT_CPU if cpu else SAMPLE_LIGHT,
                                                                    start=1):
        if role == "front" and front is not None:
            first, done = front
        if role == "back" and back_ms is not None:
            done = back_ms
        if done is not None:
            stay = max(stay, float(done) + 1500.0)  # (the window at rest on the screen done before the next turn)
        if role == "front":
            stay = max(stay, float(done) + behind + 1500.0)  # (... and on the page in front until the pages passed are)
        zero = t + 30.0  # (the stand-in's sharp frame: between two pictures)
        name = {"single": "single", "front": "front"}.get(role)
        if role == "back":
            backs += 1
            name = f"back_{backs}"
        if role == "fast" and k == 2:
            beats["fast_asked"] = zero - 20.0
        if name is not None:
            beats[f"{name}_asked"] = zero - 20.0
        turns.append({"k": k, "role": role, "turn_t": zero, "first_ms": first, "done_ms": done,
                      "first_t": zero + first, "done_t": None if done is None else zero + done,
                      "regions": regions if done is not None else 0, "spread": 1, "screen": [screen, 1]})
        if role == "fast" and k == 2:
            backlog.append([zero + 200.0, 0, 0])
        if role == "fast" and k == 3 and stack:  # (the first page passed: paused while the page on show is worked)
            stacks.append([zero + 200.0, list(SAMPLE_LIGHT_STACK), ["working", "waiting"], 0])
        if role == "front" and stack:
            done_at = zero + float(done)
            stacks.extend([[zero + 300.0, list(SAMPLE_LIGHT_STACK), ["working", "waiting", "waiting"], 0],
                           [done_at + 100.0, list(SAMPLE_LIGHT_STACK), ["done", "working", "waiting"], 0],
                           [done_at + behind * 5 / 9, list(SAMPLE_LIGHT_STACK), ["done", "done", "working"], 0],
                           [done_at + behind, list(SAMPLE_LIGHT_STACK), ["done", "done", "done"], 0],
                           [done_at + behind + 2500.0, [], [], 0]])
        end = zero + stay - 30.0
        while t < end:
            t += step
            u = t - zero
            fill = done if done is not None else first + 3000.0
            lettered = (0 if u < first else regions if u >= fill
                        else 1 + int((regions - 1) * (u - first) / (fill - first)))
            frames.append([t, window(screen, lettered, regions, states_at(t))])
        if role == "front":
            done_at = zero + float(done)
            beats["front_done"] = done_at + 120.0
            backlog += [[zero + 300.0, 2, 26], [done_at + behind * 2 / 9, 2, 14], [done_at + behind * 5 / 9, 1, 6],
                        [done_at + behind, 0, 0]]
            beats["behind_done"] = done_at + behind + 50.0
        elif name is not None and done is not None:
            beats[f"{name}_done"] = zero + float(done) + 120.0
    meta: dict[str, Any] = {
        "intro_format": iv.FORMAT, "made_up": True, "client": [w, h], "crop_top": top, "page": list(page),
        "scenes": [{"id": LIGHT_SCENE, "t0": t0, "t1": t + step, "failed": ""}],
        "beats": {LIGHT_SCENE: beats}, "pointer": [], "frames": frames, "panes": [], "foot": [], "regions": [],
        "cuts": [],
        LIGHT_SCENE: {"made_up": 1, "take": take, "turns": turns, "backlog": [] if cpu else backlog,
                      "stack": [] if cpu else [[round(r[0], 1), r[1], r[2], r[3]] for r in stacks],
                      "front_done_t": beats.get("front_done"), "behind_done_t": beats.get("behind_done"),
                      "memory": dict(SAMPLE_LIGHT_MEMORY if memory is None else memory),
                      "runs_on": {"readers": ran_on, "translator": ran_on, "page_models": ran_on}, "ran_on": ran_on}}
    meta[LIGHT_SCENE]["claims"] = light_claims(light_figures(meta[LIGHT_SCENE]))
    return WindowClips(iv.MemorySource(meta, images))


def sample_beat_source(beat: str) -> Any:
    """A made-up recording of the optional beat *beat* (`features --sample --with ID`; ``light-cpu``: the light
    beat's processor take)."""
    makers = {"background": sample_behind_source, "drawn": sample_drawn_source, "compare": sample_compare_source,
              LIGHT_SCENE: sample_light_source, LIGHT_CPU: lambda: sample_light_source(take=LIGHT_CPU)}
    if beat not in makers:
        raise SystemExit(f"no made-up recording of the beat {beat} (there are: {', '.join(makers)})")
    return makers[beat]()


# ---------------------------------------------------------------------------------------------------- the recorders
# Every recording is a run of the stand-in viewer with the engine TASlation starts (`intro_video.record` with a plan
# of this tool's, `intro_video.RecordPlan`): the stand-in's window on its monitor, its pages turned by the stand-in
# itself (its script's holds let go by the scenes), TASlation's see-through layer and panes over it; the frames are
# copies of the screen in the stand-in's client area, kept only after the intro tool's checks (no window of another
# program on it, the foreground never taken), and the tool's pointer, clicks and drags are its own drawing and
# messages POSTED to TASlation's own windows - never the system's pointer or keyboard. What the scenes note is
# numbers and ids only (`intro_video.check_no_text`).
RECORD_FPS = 12.0  # the recorders' copies of the screen a second
SPEED_TURNS = 1  # the speed recording's turns (at the stand-in's size a screen shows two pages)
SPEED_REST_S = 2.0  # before each turn of the speed recording and after its last page, the window at rest
FONT_CHOICES = ("Georgia", "Times New Roman", "Comic Sans MS")  # the font scene chooses the first one installed
FEATURE_SCENES = ("move", "resize", "add_region", "edit", "font", "sheet", "find_replace", "reader", "original")
FEATURE_NEEDED = ("move", "resize", "edit", "font", "original", "reader")  # a recording without one of these is not
# kept; the others' tiles are left out of the video where their scene failed (`features_command` says which)
BEHIND_SCRIPT = ("h1", "n", "w900", "n", "w900", "n", "h2", "p", "h3")  # three screens turned past, each on show
# 0.9 s (a page the viewer showed for 0.8 s or more goes on in the background), held on the third; then one back
BEHIND_DRAIN_S = 120.0  # the background recording waits so long at the most for the pages turned past to be done
TYPE_PAUSE_S = (0.12, 0.45)  # the rewrite scene types a word at a time: after each, and after every third


class Notes:
    """What a recording's scenes note for the video, numbers and ids only: their moments (``beats``), the boxes of
    dialogs' parts (``cuts``) and of regions (``regions``) in the copy's pixels, where the page is (``page``) and what
    more a recording keeps (``extra``: the fill of the page on show, the backlog's counts, the pages' times)."""

    def __init__(self) -> None:
        self.beats: dict[str, dict[str, float]] = {}
        self.cuts: list[dict[str, Any]] = []
        self.regions: list[dict[str, Any]] = []
        self.page: list[float] | None = None
        self.extra: dict[str, Any] = {}
        self.failed: dict[str, str] = {}

    def beat(self, scene: str, name: str, t: float | None = None) -> None:
        self.beats.setdefault(scene, {})[name] = round(now_ms() if t is None else float(t), 1)

    def box(self, kind: str, scene: str, what: str, box: Sequence[float] | None) -> None:
        if box is not None:
            getattr(self, kind).append({"t": round(now_ms(), 1), "what": what, "scene": scene,
                                        "box": [round(float(v), 1) for v in box]})

    def meta(self) -> dict[str, Any]:
        return {"beats": self.beats, "cuts": self.cuts, "regions": self.regions, "page": self.page,
                "scenes_failed": dict(self.failed), **self.extra}


class Stage:
    """The scenes' hands on a stand-in run (*director*, *run*: `intro_video`'s): TASlation's see-through window, the
    copy's pixels, the waits a scene can catch (`wait`: a time-out raised inside the scene), the tool's pointer and
    its posted clicks and drags, and the latest copy kept (`last`)."""

    def __init__(self, director: Any, run: Any, notes: Notes) -> None:
        self.iv = intro_tool()
        self.director, self.run, self.notes, self.app = director, run, notes, director.app
        self.last: tuple[float, Any] | None = None
        self.name_seen: tuple[tuple[str, str], tuple[int, ...]] | None = None  # (`find_name` at the start; memory)
        keep = run.keep

        def kept(t: float, copy: Any, point: Any, area: Any, over: Any, started: float) -> None:
            keep(t, copy, point, area, over, started)
            self.last = (t, copy)

        run.keep = kept

    def over(self) -> Any:
        o = self.run.watch.over() if self.run.watch is not None else None
        if o is None:
            raise self.iv.SceneFailed("the see-through window is gone")
        return o

    def wait(self, until: Callable[[], bool], limit: float, what: str) -> Iterator[Any]:
        """A wait the scene's own try can catch: ticks until *until*, SceneFailed after *limit* seconds."""
        end = time.monotonic() + float(limit)
        while not until():
            if time.monotonic() > end:
                raise self.iv.SceneFailed(f"timed out: {what}")
            yield self.iv.TICK_S

    def first_page(self, limit: float | None = None) -> Iterator[Any]:
        """The stand-in's first screen translated and the window at rest, waited for *limit* seconds at the most
        (the intro tool's FIRST_PAGE_S by default)."""
        iv = self.iv

        def ready() -> bool:
            o = self.run.watch.over() if self.run.watch is not None else None
            return o is not None and iv.held(self.director, 1) and iv.page_done(self.director, o)

        yield from self.wait(ready, iv.FIRST_PAGE_S if limit is None else limit, "the first page translated")

    def copy_xy(self) -> tuple[int, int]:
        """Where the copy's top left is on the screen."""
        from taslation.capture import windows

        cx, cy, _cw, _ch = windows._client_box(self.run.watch.hwnd)
        return cx + self.iv.EDGE, cy

    def copy_size(self) -> tuple[int, int]:
        from taslation.capture import windows

        _cx, _cy, cw, ch = windows._client_box(self.run.watch.hwnd)
        return cw - 2 * self.iv.EDGE, ch - self.iv.EDGE

    def origin(self) -> tuple[int, int]:
        """Where the lettering's page area's top left is on the screen."""
        look = getattr(self.over(), "_last_look", None)
        if look is None:
            raise self.iv.SceneFailed("the see-through window has not looked at the viewer")
        return int(look[5][0]), int(look[5][1])

    def screen(self, point: Sequence[float]) -> tuple[int, int]:
        """A point of the page area on the screen."""
        ox, oy = self.origin()
        return int(ox + point[0]), int(oy + point[1])

    def page_to_copy(self, box: Sequence[float]) -> tuple[float, float, float, float]:
        (ox, oy), (cx, cy) = self.origin(), self.copy_xy()
        return (ox + box[0] - cx, oy + box[1] - cy, ox + box[2] - cx, oy + box[3] - cy)

    def screen_to_copy(self, box: Sequence[float] | None) -> tuple[float, float, float, float] | None:
        if box is None:
            return None
        cx, cy = self.copy_xy()
        return (box[0] - cx, box[1] - cy, box[2] - cx, box[3] - cy)

    def widget_copy(self, widget: Any) -> tuple[float, float, float, float] | None:
        return self.screen_to_copy(self.iv.widget_box(widget))

    def viewer_frame(self) -> Image.Image:
        """The stand-in's own picture of its client area (no layer over it), cut as the copies are."""
        frame = self.run.watch._viewer_frame()
        if frame is None:
            raise self.iv.SceneFailed("no frame of the viewer")
        w, h = self.copy_size()
        return Image.fromarray(np.ascontiguousarray(frame[:h, self.iv.EDGE:self.iv.EDGE + w]))

    def note_page(self) -> None:
        """Where the page is (the copy's pixels): found below the rows the render cuts off (`intro_video.crop_of`:
        the stand-in's title and band, which are not of its ground)."""
        frame = self.viewer_frame()
        top = max(0, int(self.run.crop_top or 0))
        x0, y0, x1, y1 = page_box(frame.crop((0, top, frame.width, frame.height)))
        self.notes.page = [float(x0), float(y0 + top), float(x1), float(y1 + top)]

    def glide(self, point: Sequence[int], seconds: float) -> Iterator[Any]:
        yield from self.iv.glide(self.run, (int(point[0]), int(point[1])), seconds)

    def park(self) -> tuple[int, int]:
        """A point beside the page (the viewer's ground, above the left pane) for the pointer to rest at."""
        left = self.over().pane_shown("left")
        if left is None:
            x, y = self.copy_xy()
            return x + 30, y + 30
        return (left[0] + left[2]) // 2, max(left[1] - 24, 0)

    def drag_point(self, start: Sequence[int], by: Sequence[int], seconds: float = 0.8,
                   box: Sequence[int] | None = None, how: str = "draw") -> Iterator[Any]:
        """A press at *start* (page-area px), the moves by *by* and the release, POSTED to the lettering's own window,
        the tool's pointer following (pressed). What the drag sweeps is told to the copies' check
        (``run.drag_box``: Edit draws the box and its number plate where they are going, which the stand-in's frame
        does not hold - `drag_sweep`): *box* moved ("move"), grown from its lower right corner ("corner"), or the
        rectangle drawn from *start* ("draw"). The press is taken as one made while the viewer is the window in
        front, as a reader's is: the stand-in's window never has the foreground in a recording (it opens without
        taking it, and `intro_video.ForegroundGuard` refuses what would give it), so `SeeThrough._wake_viewer` would
        take every press as the way back to the book - one on the empty ground then does nothing else ("woke_only"),
        and no rectangle is drawn. The sweep stays noted until the scene puts it away (once the page has it)."""
        import standin_seethrough as ss

        iv, run, o = self.iv, self.run, self.over()
        ox, oy = self.origin()
        x, y = int(start[0]), int(start[1])
        o._edit_held = lambda: None  # (a posted press holds no button of the system's: not given up for that)
        o._wake_viewer = lambda why: False  # (no foreground to hand on: see above)
        run.watch.fake_point = (ox + x, oy + y)
        run.down = True
        iv.post(o.hwnd, ss.WM_LBUTTONDOWN, ss.MK_LBUTTON, x, y)
        yield 0.12
        n = max(2, round(seconds / iv.TICK_S))
        for k in range(1, n + 1):
            u = iv.ease(k / n)
            dx, dy = round(by[0] * u), round(by[1] * u)
            run.drag_box = drag_sweep(how, (x, y), box, (dx, dy))
            iv.post(o.hwnd, ss.WM_MOUSEMOVE, ss.MK_LBUTTON, x + dx, y + dy)
            run.watch.fake_point = (ox + x + dx, oy + y + dy)
            yield iv.TICK_S
        iv.post(o.hwnd, ss.WM_LBUTTONUP, 0, x + int(by[0]), y + int(by[1]))
        run.down = False
        yield iv.TICK_S

    def click_widget(self, widget: Any, seconds: float = 0.5, invoke: Callable[[], Any] | None = None
                     ) -> Iterator[Any]:
        """The tool's pointer glided to a widget of TASlation's own, drawn pressed, and the widget's own action
        called (*invoke*, else its ``invoke``): no click of the system's."""
        box = self.iv.widget_box(widget)
        if box is None:
            raise self.iv.SceneFailed("a widget the scene needs is gone")
        yield from self.glide(self.iv.middle(box), seconds)
        self.run.down = True
        yield 0.12
        (invoke or widget.invoke)()
        self.run.down = False
        yield self.iv.TICK_S

    def settled(self) -> bool:
        return self.iv.edit_settled(self.director, self.over())

    def boxes(self) -> list[tuple[int, int, int, int]]:
        marks = getattr(self.over(), "_marks_live", None)
        return [tuple(int(v) for v in b) for b in (marks.boxes if marks is not None else ())]  # type: ignore[misc]

    def select(self, index: int, box: Sequence[int]) -> Iterator[Any]:
        """A click on Edit's box *box*: selected, its corner handles on it."""
        iv = self.iv
        inside = iv.middle(box)
        yield from self.glide(self.screen(inside), 0.7)
        yield 0.2
        yield from iv.click_at(self.run, self.over(), inside)
        yield from self.wait(lambda: iv.selected(self.app, self.over(), index, box), 10.0, "the box selected")
        yield 0.5

    def lettered_after(self, before: int | None) -> Callable[[], bool]:
        """Whether the page on show was lettered again (a finished set of another serial than *before*) and is at
        rest, editing."""
        iv = self.iv

        def done() -> bool:
            chosen = iv.final_set(self.over())
            return chosen is not None and chosen.serial != before and self.settled()

        return done

    def serial(self) -> int | None:
        chosen = self.iv.final_set(self.over())
        return chosen.serial if chosen is not None else None

    def regions(self) -> list[Any]:
        """The translated regions of the page on show, in reading order (memory only)."""
        result = getattr(self.app, "last_result", None)
        found = [r for r in (getattr(result, "regions", None) or ()) if getattr(r, "status", "") == "translated"
                 and (getattr(r, "translated_text", "") or "").strip()]
        return sorted(found, key=lambda r: getattr(r, "order", 0))

    def box_of(self, region: Any) -> tuple[int, Sequence[int]] | None:
        """Edit's box of *region* (its index and box, page-area px), or None."""
        return self.box_at(region.bbox)

    def box_at(self, bbox: Sequence[float]) -> tuple[int, Sequence[int]] | None:
        """Edit's box within 2 px of *bbox* (a region's, page-area px): its index and box, or None."""
        target = tuple(int(v) for v in bbox)
        for i, b in enumerate(self.boxes()):
            if max(abs(a - c) for a, c in zip(b, target)) <= 2:
                return i, b
        return None

    def find_name(self) -> tuple[tuple[str, str], tuple[int, ...]] | None:
        """The first translated region of the page on show that reads as a name (`note_name`): (term, rendering) and
        its box, or None (memory only). The page's regions can come without their readings once it has been read again
        (seen after the add scene: every region's reading empty, its translation there), so the feature run looks for
        the name once at its start (``name_seen``) as well as in the sheet's scene."""
        for r in self.regions():
            pair = note_name(getattr(r, "source_text", "") or "", getattr(r, "translated_text", "") or "")
            if pair is not None:
                return pair, tuple(int(v) for v in r.bbox)
        return None

    def toplevel(self, kind: type) -> Any:
        return next((w for w in self.app.winfo_children() if isinstance(w, kind) and w.winfo_exists()), None)

    def beside_page(self, dialog: Any, region_box: Sequence[float] | None = None) -> None:
        """*dialog* (a window of TASlation's own) moved over the stand-in's window, on the side of the page away from
        *region_box* (page-area px), so that it is in the copies and the bubble stays in sight."""
        with contextlib.suppress(Exception):
            dialog.update_idletasks()
            (cx, cy), (w, h) = self.copy_xy(), self.copy_size()
            dw, dh = dialog.winfo_width(), dialog.winfo_height()
            right = region_box is not None and self.screen(region_box)[0] < cx + w // 2
            x = cx + w - dw - 24 if right else cx + 24
            dialog.geometry(f"+{int(x)}+{int(cy + max(8, (h - dh) // 3))}")


def name_ends(text: str) -> str:
    """*text* without the punctuation and symbols before and after it (`note_name`)."""
    import unicodedata

    def mark(c: str) -> bool:
        return unicodedata.category(c)[0] in "PSZ" and c != "ー"

    start, end = 0, len(text)
    while start < end and mark(text[start]):
        start += 1
    while end > start and mark(text[end - 1]):
        end -= 1
    return text[start:end]


def name_shape(region: Any) -> str:
    """Why a region with a short reading or translation is no name (`note_name`), in letters and numbers only - never
    a character of the page's - for a scene's failure: the reading's length, "k" where it is all kanji or katakana
    (else "x"), the translation's words, "c" where each is a capitalised word (else "x"), "s" plus its status where
    that is not "translated"; "" for a region with a longer reading and translation."""
    term = name_ends("".join((getattr(region, "source_text", "") or "").split()))
    words = (getattr(region, "translated_text", "") or "").strip().rstrip(".,;:!?…").split()
    if len(term) > 6 and len(words) > 3:
        return ""
    kanji = term and all(0x4E00 <= ord(c) <= 0x9FFF or 0x30A1 <= ord(c) <= 0x30FA or c == "ー" for c in term)
    caps = words and all(w[:1].isupper() and all(p.isalpha() for p in re.split(r"[-']", w)) for w in words)
    status = str(getattr(region, "status", ""))
    return (f"{len(term)}{'k' if kanji else 'x'}{len(words)}{'c' if caps else 'x'}"
            + ("" if status == "translated" else "s" + "".join(c for c in status if c.isalnum())[:12]))


def note_name(source: str, translated: str) -> tuple[str, str] | None:
    """(term, rendering) where a region reads as a name: two to six kanji or katakana in its Japanese (what stands
    before or after them - brackets, a stop, a comma of either width - left out), one to three capitalised words in
    its translation (the stop or comma after it left out - a name the speaker goes on from is translated with a
    comma -, a word's parts joined by a hyphen or an apostrophe each a word); else None (memory only)."""
    term = name_ends("".join(source.split()))
    words = translated.strip().rstrip(".,;:!?…").split()
    if not (2 <= len(term) <= 6 and all(0x4E00 <= ord(c) <= 0x9FFF or 0x30A1 <= ord(c) <= 0x30FA or c == "ー"
                                        for c in term)):
        return None
    if not (1 <= len(words) <= 3 and all(w[:1].isupper() and all(p.isalpha() for p in re.split(r"[-']", w))
                                         for w in words)):
        return None
    return term, " ".join(words)


def feature_program(notes: Notes) -> Callable[[Any, Any], Iterator[Any]]:
    """The feature run's scenes (`FEATURE_SCENES`) on the first page, editing: a box put back onto its bubble, one
    resized, one dropped
    and drawn again on the empty ground, one rewritten in the region editor, one given bold, italic and a font, a name
    of the page put in the series sheet, a word found and replaced, the original under the pointer in Reader mode."""

    def program(director: Any, run: Any) -> Iterator[Any]:
        stage = Stage(director, run, notes)
        iv, app = stage.iv, stage.app
        yield from stage.first_page()
        yield from stage.wait(lambda: iv.edit_ready(director, stage.over()), iv.PAGE_S, "editing, the page's boxes")
        yield 1.0
        run.crop_top = iv.crop_of(director)
        o = stage.over()
        if o.pane_shown("left") is None or o.pane_shown("right") is None:
            raise iv.SceneFailed("a side pane has no room beside the page")
        run.watch.fake_point = stage.park()
        run.on.set()
        yield 0.6
        stage.note_page()
        stage.name_seen = stage.find_name()
        notes.beat("page", "lettered")
        acts = {"move": act_move, "resize": act_resize, "add_region": act_add, "edit": act_rewrite,
                "font": act_font, "sheet": act_sheet, "find_replace": act_find, "original": act_original,
                "reader": act_reader}
        for scene in FEATURE_SCENES:
            run.begin(scene)
            try:
                yield from acts[scene](stage, scene)
            except iv.SceneFailed as e:
                if scene in FEATURE_NEEDED:
                    raise
                entry = next(s for s in reversed(run.scenes) if s["id"] == scene)
                entry["failed"] = str(e)[:iv.LONGEST_VALUE]
                notes.failed[scene] = str(e)[:iv.LONGEST_VALUE]
                yield from settle_after_failure(stage)
            run.end(scene)
            yield 0.4
        run.on.clear()
        run.watch.fake_point = None
        yield 0.2

    return program


def settle_after_failure(stage: Stage) -> Iterator[Any]:
    """After an optional scene that failed: TASlation's dialogs it opened closed (its own windows), the page at rest."""
    from taslation.ui.dialogs.find_replace import FindReplaceDialog
    from taslation.ui.dialogs.glossary import GlossaryDialog

    stage.run.drag_box = None  # (a drag's sweep the scene left noted)
    for kind in (GlossaryDialog, FindReplaceDialog):
        dialog = stage.toplevel(kind)
        if dialog is not None:
            with contextlib.suppress(Exception):
                dialog.destroy()
    editor = getattr(stage.app, "_editor", None)
    if editor is not None:
        with contextlib.suppress(Exception):
            if editor.winfo_exists():
                editor.destroy()
    with contextlib.suppress(Exception):
        yield from stage.wait(stage.settled, 30.0, "the page at rest")
    yield 0.5


def pick_box(stage: Stage, skip: Sequence[int] = ()) -> tuple[int, tuple[int, int, int, int]]:
    """A box the scenes can take (`intro_video.drag_box_pick`'s rules), another than those at *skip* where there is."""
    iv = stage.iv
    o = stage.over()
    picked = iv.drag_box_pick(o)
    if picked is None:
        raise iv.SceneFailed("no box the scene can take")
    if picked[0] not in skip:
        return picked
    panes = [b for b in (o.pane_shown(s) for s in ("left", "right")) if b is not None]
    origin = stage.origin()
    least = 40
    best = None
    for i, b in enumerate(stage.boxes()):
        if i in skip or i in o._left_out or b[2] - b[0] < least or b[3] - b[1] < least:
            continue
        cx, cy = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
        if any(p[0] <= origin[0] + cx < p[2] and p[1] <= origin[1] + cy < p[3] for p in panes):
            continue
        area = (b[2] - b[0]) * (b[3] - b[1])
        if best is None or area > best[0]:
            best = (area, i, b)
    if best is None:
        return picked
    return best[1], best[2]


def act_move(stage: Stage, scene: str) -> Iterator[Any]:
    """A box put right: first dragged off its bubble by its middle (the region read and lettered there, part of its
    words lost - the scene's start, which the tile does not show), then dragged back onto it by its middle, the
    bubble lettered again with its own line - as a box found a little off its bubble is put right. The page is as it
    was for the scenes after it."""
    from taslation import seethrough as st

    iv = stage.iv
    index, box = pick_box(stage)
    yield from stage.select(index, box)
    dpi = getattr(stage.over(), "_dpi", st.BASE_DPI)
    by = (st.scaled(iv.DRAG[0], dpi), st.scaled(iv.DRAG[1], dpi))
    off = (box[0] + by[0], box[1] + by[1], box[2] + by[0], box[3] + by[1])
    before = stage.serial()
    yield from stage.drag_point(iv.middle(box), by, box=box, how="move")
    yield from stage.wait(lambda: iv.box_near(stage.over(), off, 4) is not None and stage.lettered_after(before)(),
                          iv.PAGE_S, "the box off its bubble, lettered there")
    stage.run.drag_box = None
    off = iv.box_near(stage.over(), off, 4) or off
    yield 1.0
    yield from stage.glide(stage.screen(iv.middle(off)), 0.5)
    yield 0.3
    stage.notes.box("regions", scene, "moving", stage.page_to_copy(off))
    before = stage.serial()
    stage.notes.beat(scene, "handle")
    back = (box[0] - off[0], box[1] - off[1])
    yield from stage.drag_point(iv.middle(off), back, box=off, how="move")
    yield from stage.glide(stage.screen(beside(stage, box)), 0.4)  # (off the bubble: its lettering in sight)
    yield from stage.wait(lambda: iv.box_near(stage.over(), box, 4) is not None and stage.lettered_after(before)(),
                          iv.PAGE_S, "the box back on its bubble, lettered again")
    stage.notes.beat(scene, "done")
    stage.notes.box("regions", scene, "moved", stage.page_to_copy(iv.box_near(stage.over(), box, 4) or box))
    stage.run.drag_box = None
    yield 1.2
    found = iv.index_near(stage.over(), box, 4)
    stage.notes.extra["moved_index"] = int(found if found is not None else index)


def beside(stage: Stage, box: Sequence[int], gap: int = 36) -> tuple[int, int]:
    """A point *gap* px beside *box* (page-area px) - right of it, else left, below, above - on the page area and in
    no box of Edit's, for the pointer to go to once a drag is let go: the bubble under the pointer shows its original
    (`act_original`), so a pointer left on the box would hide the lettering the scene shows. The box's right side
    where every side is taken."""
    w, h = stage.over()._last_look[6]
    boxes = stage.boxes()
    cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    for x, y in ((box[2] + gap, cy), (box[0] - gap, cy), (cx, box[3] + gap), (cx, box[1] - gap)):
        if 0 <= x < w and 0 <= y < h and not any(b[0] - 4 <= x <= b[2] + 4 and b[1] - 4 <= y <= b[3] + 4
                                                     for b in boxes):
            return int(x), int(y)
    return int(min(w - 1, box[2] + gap)), int(cy)


def act_resize(stage: Stage, scene: str) -> Iterator[Any]:
    """The lower right corner of a box dragged out; the region read again and lettered."""
    from taslation import seethrough as st

    iv = stage.iv
    index, box = pick_box(stage)
    if not iv.selected(stage.app, stage.over(), index, box):
        yield from stage.select(index, box)
    stage.notes.box("regions", scene, "resizing", stage.page_to_copy(box))
    dpi = getattr(stage.over(), "_dpi", st.BASE_DPI)
    by = (st.scaled(26, dpi), st.scaled(18, dpi))
    corner = (box[2] - 1, box[3] - 1)
    marks = stage.over()._marks_live
    reach = st.scaled(st.GRIP_PX, dpi)
    if st.edit_grip(marks, corner, reach, stage.over()._left_out) != (index, "se"):
        raise iv.SceneFailed("no corner handle the scene can take")
    yield from stage.glide(stage.screen(corner), 0.6)
    yield 0.2
    before = stage.serial()
    stage.notes.beat(scene, "handle")
    yield from stage.drag_point(corner, by, box=box, how="corner")
    grown_box = (box[0], box[1], box[2] + by[0], box[3] + by[1])
    yield from stage.glide(stage.screen(beside(stage, grown_box)), 0.4)  # (off the bubble: its lettering in sight)
    yield from stage.wait(lambda: iv.box_near(stage.over(), grown_box, 6) is not None
                          and stage.lettered_after(before)(), iv.PAGE_S, "the box resized, lettered again")
    stage.run.drag_box = None
    stage.notes.beat(scene, "done")
    stage.notes.box("regions", scene, "resized", stage.page_to_copy(iv.box_near(stage.over(), grown_box, 6)
                                                                     or grown_box))
    yield 1.2


def drag_sweep(how: str, start: Sequence[int], box: Sequence[int] | None, by: Sequence[int]
               ) -> tuple[int, int, int, int]:
    """What a drag has swept so far (page-area px; `Stage.drag_point`): *box* and where it is moved to by *by*
    ("move"), *box* and itself grown by *by* from its lower right corner ("corner"), or the rectangle from *start* to
    *start* moved by *by* ("draw", and wherever *box* is None)."""
    dx, dy = int(by[0]), int(by[1])
    if box is None or how == "draw":
        x, y = int(start[0]), int(start[1])
        return min(x, x + dx), min(y, y + dy), max(x, x + dx), max(y, y + dy)
    x0, y0, x1, y1 = (int(v) for v in box)
    if how == "move":
        return min(x0, x0 + dx), min(y0, y0 + dy), max(x1, x1 + dx), max(y1, y1 + dy)
    if how == "corner":
        return x0, y0, max(x1, x1 + dx), max(y1, y1 + dy)
    raise ValueError(f"no such drag: {how}")


def free_corner(stage: Stage, box: Sequence[int], pad: int) -> tuple[tuple[int, int], tuple[int, int]] | None:
    """A rectangle round *box* (page-area px) *pad* wider, from a corner on the empty ground (`seethrough.edit_grip`
    takes nothing there) to the corner across; None where every corner takes something."""
    from taslation import seethrough as st

    o = stage.over()
    marks = o._marks_live
    reach = st.scaled(st.GRIP_PX, getattr(o, "_dpi", st.BASE_DPI)) + 4
    x0, y0, x1, y1 = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
    w, h = o._last_look[6]
    for start, end in (((x0, y0), (x1, y1)), ((x1, y1), (x0, y0)), ((x1, y0), (x0, y1)), ((x0, y1), (x1, y0))):
        if not (0 <= start[0] < w and 0 <= start[1] < h and 0 <= end[0] < w and 0 <= end[1] < h):
            continue
        near = [(start[0] + dx, start[1] + dy) for dx in (-reach, 0, reach) for dy in (-reach, 0, reach)]
        if all(st.edit_grip(marks, p, 1, o._left_out) is None for p in near):
            return (int(start[0]), int(start[1])), (int(end[0]), int(end[1]))
    return None


def act_add(stage: Stage, scene: str) -> Iterator[Any]:
    """A box selected and dropped (Delete's action, the app's own), then a rectangle drawn round where it was on the
    empty ground: the region read, translated and lettered."""
    iv = stage.iv
    used = [int(stage.notes.extra.get("moved_index", -1))]
    index, box = pick_box(stage, used)
    yield from stage.select(index, box)
    yield 0.3
    count = len(stage.boxes())
    stage.app._drop_chosen()
    yield from stage.wait(lambda: len(stage.boxes()) == count - 1 and stage.settled(), iv.PAGE_S, "the box dropped")
    stage.notes.beat(scene, "dropped")
    yield 1.0
    corners = free_corner(stage, box, 8)
    if corners is None:
        raise iv.SceneFailed("no free corner to draw the rectangle from")
    start, end = corners
    yield from stage.glide(stage.screen(start), 0.6)
    yield 0.2
    before = stage.serial()
    stage.notes.beat(scene, "drawing")
    yield from stage.drag_point(start, (end[0] - start[0], end[1] - start[1]), 1.0)
    stage.notes.beat(scene, "drawn")
    drawn = (min(start[0], end[0]), min(start[1], end[1]), max(start[0], end[0]), max(start[1], end[1]))
    stage.notes.box("regions", scene, "added", stage.page_to_copy(drawn))
    yield from stage.glide(stage.screen(beside(stage, drawn)), 0.4)  # (off the bubble: its lettering in sight)
    yield from stage.wait(lambda: len(stage.boxes()) >= count and stage.lettered_after(before)(), iv.PAGE_S,
                          "the new region read and lettered")
    stage.run.drag_box = None
    stage.notes.beat(scene, "done")
    yield 1.5


def open_editor(stage: Stage, index: int, box: Sequence[int], clicking: Callable[[], None] | None = None
                ) -> Iterator[Any]:
    """The region editor opened on Edit's box with a double click (posted), beside its region; the editor.
    *clicking*: called just before the double click (a scene notes its moment)."""
    iv = stage.iv
    inside = iv.middle(box)
    yield from stage.glide(stage.screen(inside), 0.7)
    yield 0.3
    rest = iv.double_click_s() + 0.2  # (no double click with a click before it)
    yield rest
    if clicking is not None:
        clicking()
    yield from iv.double_click_at(stage.run, stage.over(), inside)
    yield from stage.wait(lambda: getattr(stage.app, "_editor", None) is not None
                          and stage.app._editor.winfo_exists() and stage.run.watch._editor_window() != 0, 20.0,
                          "the region editor")
    editor = stage.app._editor
    yield 0.8
    return editor


def close_editor(stage: Stage, editor: Any, scene: str, before: int | None) -> Iterator[Any]:
    iv = stage.iv
    yield from stage.click_widget(editor.save_btn, 0.6)
    yield from stage.wait(lambda: not editor.winfo_exists() and stage.run.watch._editor_window() == 0, 10.0,
                          "the region editor closed")
    yield from stage.wait(stage.lettered_after(before), iv.PAGE_S, "the page lettered")
    stage.notes.beat(scene, "done")
    yield from stage.glide(stage.park(), 0.6)
    yield 1.0


def act_rewrite(stage: Stage, scene: str) -> Iterator[Any]:
    """The region editor on a bubble: its text selected and typed again a word at a time (the model's own words), the
    bubble following on the page; saved."""
    iv = stage.iv
    index, box = pick_box(stage)
    stage.notes.box("regions", scene, "edited", stage.page_to_copy(box))
    before = stage.serial()
    editor = yield from open_editor(stage, index, box)
    stage.notes.beat(scene, "opened")
    stage.notes.box("cuts", scene, "editor", stage.widget_copy(editor))
    stage.notes.box("cuts", scene, "text", stage.widget_copy(editor.text))
    new = " ".join(editor.text.get("1.0", "end-1c").split())  # (memory only)
    if not new:
        raise iv.SceneFailed("the region has no translation to type")
    box_t = iv.widget_box(editor.text)
    yield from stage.glide(iv.middle(box_t) if box_t else stage.park(), 0.5)
    editor.text.tag_add("sel", "1.0", "end-1c")
    stage.notes.beat(scene, "selected")
    yield 0.6
    editor.text.delete("1.0", "end")
    stage.notes.beat(scene, "typing")
    words = new.split(" ")
    for i, word in enumerate(words):
        editor.text.insert("end", word if i == len(words) - 1 else word + " ")
        yield TYPE_PAUSE_S[1] if i % 3 == 2 else TYPE_PAUSE_S[0]
    stage.notes.beat(scene, "typed")
    yield 1.2
    stage.notes.beat(scene, "followed")
    yield from close_editor(stage, editor, scene, before)


def act_font(stage: Stage, scene: str) -> Iterator[Any]:
    """The region editor on a bubble, its formatting bar unfolded: Bold and Italic ticked and another installed
    family chosen as the Font, the page following each; saved."""
    import tkinter.font as tkfont

    iv = stage.iv
    index, box = pick_box(stage)
    stage.notes.box("regions", scene, "styled", stage.page_to_copy(box))
    before = stage.serial()
    editor = yield from open_editor(stage, index, box)
    if not editor.bar.winfo_ismapped():
        yield from stage.click_widget(editor.format_btn, 0.5)
        yield 0.8
    stage.notes.beat(scene, "opened")
    stage.notes.box("cuts", scene, "editor", stage.widget_copy(editor))
    for name in ("bold", "italic"):
        widget = editor.face_boxes[name]
        stage.notes.box("cuts", scene, name, stage.widget_copy(widget))
        yield from stage.click_widget(widget, 0.5)
        stage.notes.beat(scene, name)
        yield 1.0
    families = set(tkfont.families(stage.app))
    family = next((f for f in FONT_CHOICES if f in families), None)
    if family is None:
        raise iv.SceneFailed("none of the fonts to choose is installed")
    stage.notes.box("cuts", scene, "font", stage.widget_copy(editor.font_box))
    yield from stage.click_widget(editor.font_box, 0.5, lambda: editor.font_var.set(family))
    stage.notes.beat(scene, "font")
    yield 1.6
    stage.notes.beat(scene, "followed")
    yield from close_editor(stage, editor, scene, before)


def act_sheet(stage: Stage, scene: str) -> Iterator[Any]:
    """The series sheet (Review > Series dictionary..., the app's own action) beside the page: a name the page holds
    and its rendering typed in a character at a time and added; the bubble that carries it ringed."""
    from taslation.ui.dialogs.glossary import GlossaryDialog

    iv = stage.iv
    seen = stage.find_name() or stage.name_seen
    if seen is None:
        regions = stage.regions()
        shapes = sorted((s for s in (name_shape(r) for r in regions) if s), key=lambda s: "k" not in s)
        raise iv.SceneFailed(f"no name on the page ({len(regions)} regions; {' '.join(shapes)})")
    pair, bbox = seen
    found = stage.box_at(bbox)
    if found is None:
        raise iv.SceneFailed("no box for the name's region")
    stage.app.open_glossary()
    yield from stage.wait(lambda: stage.toplevel(GlossaryDialog) is not None, 10.0, "the series sheet")
    dialog = stage.toplevel(GlossaryDialog)
    stage.beside_page(dialog, found[1])
    yield 1.0
    stage.notes.beat(scene, "opened")
    stage.notes.box("cuts", scene, "dialog", stage.widget_copy(dialog))
    entries = [w for w in walk(dialog) if w.winfo_class() == "TEntry"]
    if len(entries) < 2:
        raise iv.SceneFailed("the sheet has no term and rendering fields")
    stage.notes.box("cuts", scene, "term_entry", stage.widget_copy(entries[0]))
    stage.notes.box("cuts", scene, "rendering_entry", stage.widget_copy(entries[1]))
    stage.notes.beat(scene, "typing")
    for var, text, entry in ((dialog.term_var, pair[0], entries[0]), (dialog.rend_var, pair[1], entries[1])):
        box = iv.widget_box(entry)
        if box is not None:
            yield from stage.glide(iv.middle(box), 0.5)
        for i in range(1, len(text) + 1):
            var.set(text[:i])
            yield 0.06
        yield 0.3
    stage.notes.beat(scene, "typed")
    add = find_button(dialog, _("Add / update"))
    if add is None:
        raise iv.SceneFailed("no button to add the term")
    yield from stage.click_widget(add, 0.5)
    stage.notes.beat(scene, "added")
    yield 1.0
    with contextlib.suppress(Exception):
        dialog.destroy()
    yield from stage.wait(lambda: stage.toplevel(GlossaryDialog) is None, 5.0, "the series sheet closed")
    yield from stage.wait(stage.settled, iv.PAGE_S, "the page at rest")
    stage.notes.beat(scene, "done")
    stage.notes.box("regions", scene, "named", stage.page_to_copy(found[1]))
    stage.notes.extra["name_found"] = True
    stage._name = pair  # type: ignore[attr-defined]  (memory only, for the find scene)
    yield from stage.glide(stage.park(), 0.6)
    yield 1.0


def act_find(stage: Stage, scene: str) -> Iterator[Any]:
    """Find and replace (Edit > Find and replace..., the app's own action) beside the page: a word of a bubble's
    translation looked for and the same word in capitals put in its place in that bubble alone (its row selected,
    Replace selected); the bubble lettered again."""
    from taslation.ui.dialogs.find_replace import FindReplaceDialog

    iv = stage.iv
    pick = None
    for r in stage.regions():
        words = [w.strip(".,!?…\"'") for w in (getattr(r, "translated_text", "") or "").split()]
        word = next((w for w in words if len(w) >= 4 and w.isalpha() and not w.isupper()), None)
        if word is not None and stage.box_of(r) is not None:
            pick = (r, word)
            break
    if pick is None:
        raise iv.SceneFailed("no word to find")
    region, word = pick
    found = stage.box_of(region)
    assert found is not None
    stage.notes.box("regions", scene, "replacing", stage.page_to_copy(found[1]))
    before = stage.serial()
    stage.app.open_find_replace()
    yield from stage.wait(lambda: stage.toplevel(FindReplaceDialog) is not None, 10.0, "find and replace")
    dialog = stage.toplevel(FindReplaceDialog)
    stage.beside_page(dialog, found[1])
    yield 1.0
    stage.notes.beat(scene, "opened")
    stage.notes.box("cuts", scene, "dialog", stage.widget_copy(dialog))
    stage.notes.box("cuts", scene, "find", stage.widget_copy(dialog.find_entry))
    stage.notes.box("cuts", scene, "replace", stage.widget_copy(dialog.replace_entry))
    for entry, var, text in ((dialog.find_entry, dialog.find_var, word), (dialog.replace_entry, dialog.replace_var,
                                                                          word.upper())):
        box = iv.widget_box(entry)
        if box is not None:
            yield from stage.glide(iv.middle(box), 0.5)
        for i in range(1, len(text) + 1):
            var.set(text[:i])
            yield 0.06
        yield 0.3
    stage.notes.beat(scene, "typed")
    yield from stage.wait(lambda: bool(dialog.hits), 10.0, "the matches listed")
    yield 0.4
    wanted = " ".join((getattr(region, "translated_text", "") or "").split())
    row = next((i for i, h in enumerate(dialog.hits[:len(dialog.rows)]) if " ".join(h.text.split()) == wanted), None)
    if row is None:
        raise iv.SceneFailed("the bubble's match is not listed")
    dialog.tree.see(str(row))
    yield 0.2
    dialog.tree.selection_set(str(row))
    stage.notes.beat(scene, "selected")
    yield 0.5
    yield from stage.click_widget(dialog.selected_btn, 0.5)
    stage.notes.beat(scene, "replaced")
    yield from stage.wait(stage.lettered_after(before), iv.PAGE_S, "the page lettered again")
    stage.notes.beat(scene, "done")
    yield 1.5
    with contextlib.suppress(Exception):
        dialog.destroy()
    yield from stage.wait(lambda: stage.toplevel(FindReplaceDialog) is None, 5.0, "find and replace closed")
    yield from stage.glide(stage.park(), 0.6)
    yield 0.6


def act_reader(stage: Stage, scene: str) -> Iterator[Any]:
    """"Reader mode" checked in the left pane (a click posted to the pane): the page's boxes go."""
    from taslation.ui import see_edit

    iv, app = stage.iv, stage.app
    at = iv.pane_point(app, stage.over(), "left", "edit")
    if at is None:
        raise iv.SceneFailed("no Reader mode in the left pane")
    left = stage.over().pane_shown("left")
    hit = dict(app._see_pane_memo["left"][1].hits).get("edit")
    stage.notes.box("cuts", scene, "control", stage.screen_to_copy((left[0] + hit[0], left[1] + hit[1],
                                                                    left[0] + hit[2], left[1] + hit[3])))
    boxes = [stage.page_to_copy(b) for b in stage.boxes()]
    page = stage.notes.page
    if page and boxes:  # (those of the half of the page beside the left pane: the tile shows them and the control
        # large enough to read, below the stand-in's title)
        middle = (page[0] + page[2]) / 2
        boxes = [b for b in boxes if (b[0] + b[2]) / 2 < middle] or boxes
    if boxes:
        stage.notes.box("regions", scene, "boxes", (min(b[0] for b in boxes), min(b[1] for b in boxes),
                                                    max(b[2] for b in boxes), max(b[3] for b in boxes)))
    yield from stage.glide(at[0], 0.8)
    yield 0.4
    stage.notes.beat(scene, "clicked")
    yield from iv.click_pane(stage.run, stage.over(), "left", at[1])
    yield from stage.wait(lambda: not getattr(stage.over(), "_edit_takes", False) and see_edit.reader_mode(app)
                          and stage.director.idle(), 15.0, "Reader mode")
    stage.notes.beat(scene, "done")
    yield 1.4


def act_original(stage: Stage, scene: str) -> Iterator[Any]:
    """Reader mode first (the left pane's control); the pointer rests on the biggest bubble: that bubble shows its
    original (the bubble Edit's first three entries then name; since 2.9.0 the right pane shows none of it - the
    "panel" beat's box is the right pane as it is)."""
    from taslation.ui import see_edit

    iv, app = stage.iv, stage.app
    if not see_edit.reader_mode(app):
        at = iv.pane_point(app, stage.over(), "left", "edit")
        if at is None:
            raise iv.SceneFailed("no Reader mode in the left pane")
        yield from stage.glide(at[0], 0.7)
        yield from iv.click_pane(stage.run, stage.over(), "left", at[1])
        yield from stage.wait(lambda: not getattr(stage.over(), "_edit_takes", False) and see_edit.reader_mode(app)
                              and stage.director.idle(), 15.0, "Reader mode")
        yield 1.0
    o = stage.over()
    picked = iv.biggest_patch(o, [b for b in (o.pane_shown("left"), o.pane_shown("right")) if b is not None])
    if picked is None:
        raise iv.SceneFailed("no bubble lettered on the page")
    serial, index, spot = picked
    chosen = iv.final_set(o)
    patch_box = chosen.patches[index].box
    stage.notes.box("regions", scene, "hovered", stage.page_to_copy(patch_box))
    yield from stage.glide(spot, 0.9)
    stage.notes.beat(scene, "on")
    yield float(getattr(o, "_hover_delay", 0.0) or 0.0) + iv.HOVER_REST_S
    yield from stage.wait(lambda: (lambda s: s is not None and s[0] == serial and index not in s[1])(
        stage.over().shown()) and getattr(app, "_see_bubble", None) is not None, 6.0,
        "the original under the pointer")
    stage.notes.beat(scene, "panel")
    stage.notes.box("cuts", scene, "panel", stage.screen_to_copy(stage.over().pane_shown("right")))
    yield 2.0
    yield from stage.glide(stage.park(), 0.6)
    yield 1.0


def walk(widget: Any) -> Iterator[Any]:
    """*widget* and every widget under it."""
    yield widget
    for child in widget.winfo_children():
        yield from walk(child)


def find_button(dialog: Any, label: str) -> Any:
    return next((w for w in walk(dialog) if w.winfo_class() == "TButton" and str(w.cget("text")) == label), None)


def _(text: str) -> str:
    """A label as TASlation's dialogs show it (they are made in the session's language: English in the recordings)."""
    try:
        from taslation.i18n import _ as tr

        return tr(text)
    except Exception:  # noqa: BLE001 - as written
        return text


def layer_now(stage: Stage) -> Image.Image:
    """TASlation's see-through layer as it is now, in the copy's pixels (RGBA): the side panes (their pixels from the
    latest copy kept) and the patches shown, clear elsewhere."""
    o = stage.over()
    w, h = stage.copy_size()
    cx, cy = stage.copy_xy()
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if stage.last is not None:
        copy = Image.fromarray(stage.last[1])
        for side in ("left", "right"):
            b = o.pane_shown(side)
            if b is not None:
                box = (max(0, b[0] - cx), max(0, b[1] - cy), min(w, b[2] - cx), min(h, b[3] - cy))
                if box[2] > box[0] and box[3] > box[1]:
                    layer.paste(copy.crop(box).convert("RGBA"), box[:2])
    shown = o.shown()
    if shown is None:
        return layer
    serial, indices, origin, _size = shown
    with o._lock:
        sets = list(o._store.sets)
    chosen = next((s for s in sets if s.serial == serial), None)
    if chosen is None:
        return layer
    for i in indices:
        patch = chosen.patches[i]
        bgra = np.asarray(patch.bgra, np.float32)
        a = bgra[..., 3:4]
        rgb = np.where(a > 0, bgra[..., 2::-1] * 255.0 / np.maximum(a, 1.0), 0.0)
        rgba = np.concatenate([np.clip(rgb + 0.5, 0, 255), a], axis=2).astype(np.uint8)
        x, y = int(origin[0] + patch.box[0] - cx), int(origin[1] + patch.box[1] - cy)
        piece = Image.fromarray(rgba, "RGBA")
        left, top = max(0, -x), max(0, -y)
        piece = piece.crop((left, top, min(piece.width, w - x), min(piece.height, h - y)))
        if piece.width > 0 and piece.height > 0:
            layer.alpha_composite(piece, (x + left, y + top))
    return layer


def frame_crop(stage: Stage, image: Image.Image) -> Image.Image:
    """A picture of the viewer's frame (`PageResult.original`, `.image`: the frame the lettering's page area shows)
    in the copy's pixels."""
    (ox, oy), (cx, cy), (w, h) = stage.origin(), stage.copy_xy(), stage.copy_size()
    dx, dy = cx - ox, cy - oy
    return image.convert("RGB").crop((dx, dy, dx + w, dy + h))


OPENING_LAYERS = 24  # the layer filling in is kept at this many moments at the most (evenly)


def opening_program(kept: dict[str, Any], notes: Notes) -> Callable[[Any, Any], Iterator[Any]]:
    """The opening's pictures, Reader mode: the first page translated (the viewer's picture and the layer kept), the
    stand-in let turn, the layer as it fills in on the page turned to (each change kept), that page's viewer picture,
    its result's regions, lines and lettered page, and the page erased as the render erased it (in a thread). Memory
    only until `opening_record` saves the assets."""

    def program(director: Any, run: Any) -> Iterator[Any]:
        from taslation.pipeline import erases
        from taslation.render import artwork

        stage = Stage(director, run, notes)
        iv, app = stage.iv, stage.app
        yield from stage.first_page()
        yield 1.5
        run.crop_top = iv.crop_of(director)
        kept["crop_top"] = int(run.crop_top)
        run.on.set()
        yield from stage.wait(lambda: stage.last is not None, 10.0, "a copy kept")
        yield 0.6
        run.begin("before")
        kept["before"] = {"viewer": stage.viewer_frame(), "layer": layer_now(stage)}
        run.end("before")
        run.begin("turn")
        first = iv.final_set(stage.over())
        before = first.serial if first is not None else None
        since = len(director.events)
        layers: list[Image.Image] = []
        last_shown: list[Any] = [None]

        def note_layer() -> None:
            shown = stage.over().shown()
            key = None if shown is None else (shown[0], tuple(shown[1]))
            if key != last_shown[0]:
                last_shown[0] = key
                turned = any(e.get("ev") == "draw" and e.get("why") in TURNED for e in director.events[since:])
                if turned:
                    layers.append(layer_now(stage))

        iv.release_hold(director, 1)
        yield from stage.wait(lambda: any(e.get("ev") == "draw" and e.get("why") in TURNED
                                          for e in director.events[since:]), 10.0, "the stand-in's turn")
        yield from stage.wait(lambda: (note_layer(), iv.page_done(director, stage.over(), before))[1], iv.PAGE_S,
                              "the page turned to, translated")
        yield 1.2
        layers.append(layer_now(stage))
        result = getattr(app, "last_result", None)
        if result is None or not getattr(result, "regions", None):
            raise iv.SceneFailed("no page translated to keep")
        done = sorted(result.regions, key=lambda r: r.order)
        found = [r for r in done if r.status in ("translated", "untranslated")]
        (ox, oy), (cx, cy) = stage.origin(), stage.copy_xy()
        dx, dy = ox - cx, oy - cy
        kept["after"] = {
            "viewer": stage.viewer_frame(), "layers": layers, "lettered": frame_crop(stage, result.image),
            "found": [(r.text_box[0] + dx, r.text_box[1] + dy, r.text_box[2] + dx, r.text_box[3] + dy) for r in found],
            "pairs": [(" ".join(r.source_text.split()), " ".join(r.translated_text.split())) for r in done
                      if r.status == "translated" and r.translated_text]}
        run.end("turn")
        run.on.clear()
        run.begin("erase")
        out: dict[str, Any] = {}

        def work() -> None:
            try:
                page = erased_page(app.pipeline, result.original, [r for r in result.regions if erases(r)])
                out["art"] = [bool(erases(r) and artwork.on_art(np.asarray(result.original.convert("RGB")), r))
                              for r in found]  # (the render's own judgement: lettering on the drawing, LaMa's)
                out["erased"] = Image.fromarray(page)
            except Exception as e:  # noqa: BLE001 - said by its type
                out["error"] = type(e).__name__

        yield from stage.wait(lambda: not app.busy, 120.0, "the window idle before the erase")
        threading.Thread(target=work, name="opening-erase", daemon=True).start()
        yield from stage.wait(lambda: bool(out), 900.0, "the page erased")
        if "erased" not in out:
            raise iv.SceneFailed(f"the erase failed ({out.get('error')})")
        kept["after"]["erased"] = frame_crop(stage, out["erased"])
        kept["after"]["art"] = out["art"]
        kept["after"]["erased_with"] = str(getattr(app.pipeline.settings, "art_erase", ""))
        run.end("erase")
        yield 0.2

    return program


def opening_assets_of(kept: dict[str, Any]) -> OpeningAssets:
    """The opening's assets from what `opening_program` kept (the copy's pixels throughout), without the rows above the
    stand-in's page (``crop_top``: its title and band, as the render of a recording cuts them off)."""
    before, after = kept["before"], kept["after"]
    top = max(0, int(kept.get("crop_top", 0) or 0))

    def cut(picture: Image.Image) -> Image.Image:
        return picture.crop((0, top, picture.width, picture.height)) if top else picture

    viewer_b = cut(after["viewer"])
    page = page_box(viewer_b)
    found = [(x0 - page[0], y0 - top - page[1], x1 - page[0], y1 - top - page[1])
             for x0, y0, x1, y1 in after["found"]]
    screenshot = viewer_b.crop(page)
    lines = lines_picture(after["pairs"], screenshot.size)
    layers = list(after["layers"])
    if len(layers) > OPENING_LAYERS:
        layers = [layers[round(i * (len(layers) - 1) / (OPENING_LAYERS - 1))] for i in range(OPENING_LAYERS)]
    layers = [cut(p) for p in layers]
    empty = Image.new("RGBA", viewer_b.size, (0, 0, 0, 0))
    art = [bool(a) for a in after.get("art") or []]
    facts = {"regions_found": len(found), "lines": len(after["pairs"]), "window_after": len(layers) + 1,
             "page": list(page), "capture": list(viewer_b.size), "cut_above": top,
             "erased_with": after.get("erased_with"), "on_the_drawing": sum(art)}
    return OpeningAssets(viewer=[cut(before["viewer"]), viewer_b], window_before=cut(before["layer"]),
                         window_after=[empty, *layers], page_in_window=tuple(float(v) for v in page),  # type: ignore
                         screenshot=screenshot, erased=cut(after["erased"]).crop(page), lines=lines,
                         lettered=cut(after["lettered"]).crop(page), found=found, made_up=False, facts=facts, art=art)


def speed_program(notes: Notes, holder: dict[str, Any], turns: int = SPEED_TURNS, back: bool = False
                  ) -> Callable[[Any, Any], Iterator[Any]]:
    """The speed's turns, Reader mode, the stand-in sharp from the start: the first page translated and the window at
    rest, then *turns* turns, each let go by the scene and its page translated, the window at rest before each and
    after the last; the bubbles of each page counted once it is done (its result's translated regions: the layer's
    patches are pieces of changed pixels, not bubbles). The turns are the next screen's, or with *back* the one
    before (``notes.extra["turned"]``: the stand-in's why= of them, which `speed_meta` times)."""
    way = "previous" if back else "next"

    def program(director: Any, run: Any) -> Iterator[Any]:
        stage = Stage(director, run, notes)
        iv = stage.iv
        holder["director"] = director
        yield from stage.first_page()
        yield 2.0
        run.crop_top = iv.crop_of(director)
        run.on.set()
        counts: list[int] = []
        notes.extra.update(bubbles=counts, turned=way)
        run.begin("speed")
        yield SPEED_REST_S
        for k in range(1, turns + 1):
            first = iv.final_set(stage.over())
            before = first.serial if first is not None else None
            prior = getattr(stage.app, "last_result", None)
            since = len(director.events)
            iv.release_hold(director, k)
            yield from stage.wait(lambda: any(e.get("ev") == "draw" and e.get("why") == way
                                              for e in director.events[since:]), 10.0, "the stand-in's turn")
            yield from stage.wait(lambda: iv.page_done(director, stage.over(), before), iv.PAGE_S,
                                  "the page turned to, translated")
            yield from stage.wait(lambda: getattr(stage.app, "last_result", None) is not prior, 10.0,
                                  "the page's result in the window")
            counts.append(len(stage.regions()))
            notes.beat("speed", f"done_{k}")
            yield SPEED_REST_S
        run.end("speed")
        run.on.clear()
        yield 0.2

    return program


def speed_meta(notes: Notes, holder: dict[str, Any]) -> dict[str, Any]:
    """The speed recording's pages in the recording's own format (`Recording`: ``turns``, ``displays``, ``results``),
    timed as the README's figures are: standin_e2e's turn rows (`standin_e2e.turn_rows`: from the stand-in's sharp
    frame of the turn to the first picture of the page with lettering, and to the finished page), and the computer's
    GPU. The turns timed are the script's (``notes.extra["turned"]``: next, or previous with --back), no other.
    """
    import standin_e2e as e2e

    director = holder.get("director")
    out: dict[str, Any] = {"mode": "turns", "turns": [], "displays": [], "results": [], "computer": computer_facts(),
                           "label": "TASlation"}
    if director is None:
        return out
    events = list(director.events)
    lat = [e["recv"] - e["t"] for e in events]
    offset = min(lat) if lat else 0.0
    end = now_ms()
    way = notes.extra.get("turned", "next")
    turns = [t for t in e2e.turns_of(events, offset, end) if t.get("why") == way]
    rows = [r for r in e2e.turn_rows(turns, director.notes, end)]
    counts = list(notes.extra.get("bubbles", []))
    figures = []
    for k, (turn, row) in enumerate(zip(turns, rows)):
        sharp = turn["sharp_t"] if turn["sharp_t"] is not None else turn["soft_t"]
        screen = [int(turn["screen"][0]), int(bool(turn["screen"][1]))]
        first, finished = row.get("first_lettered_ms"), row.get("finished_ms")
        bubbles = counts[k] if k < len(counts) else 0
        out["turns"].append({"k": k + 1, "t": round(sharp, 1), "screen": screen, "sharp_t": round(sharp, 1)})
        figures.append({"first_ms": first, "finished_ms": finished, "bubbles": bubbles, "spread": bool(screen[1])})
        if first is None or finished is None:
            continue
        a, b = sharp + float(first), sharp + float(finished)
        out["displays"].append({"t": round(a, 1), "screen": screen, "kind": "filling", "lettered": 1})
        out["displays"].append({"t": round(b, 1), "screen": screen, "kind": "final", "lettered": max(1, bubbles)})
        out["results"].append({"t": round(b, 1), "screen": screen, "bubbles": max(1, bubbles)})
    out["figures"] = figures
    out["end_t"] = round(end, 1)
    return out


def behind_program(notes: Notes) -> Callable[[Any, Any], Iterator[Any]]:
    """The background beat, Reader mode: the stand-in turns three screens on, each on show 0.9 s, and holds on the
    third (each turn noted); the page on show translated first (its bubbles counted as they come); the pages turned
    past going on in the background (the right pane's counts noted) until done; then the stand-in turns back one and
    the page is there, lettered."""

    def program(director: Any, run: Any) -> Iterator[Any]:
        stage = Stage(director, run, notes)
        iv, app = stage.iv, stage.app
        scene = BEHIND_SCENE
        yield from stage.first_page()
        yield 1.5
        run.crop_top = iv.crop_of(director)
        run.on.set()
        yield 0.6
        stage.note_page()
        fill: list[list[float]] = []
        backlog: list[list[float]] = []
        notes.extra.update(fill=fill, backlog=backlog)

        def sample() -> None:
            shown = stage.over().shown()
            n = len(shown[1]) if shown is not None else 0
            if not fill or fill[-1][1] != n:
                fill.append([round(now_ms(), 1), n])
            model = getattr(getattr(app, "_side", None), "model", None)
            told = getattr(model, "backlog", None)
            if told is not None:
                row = [int(getattr(told, "pages", 0) or 0), int(getattr(told, "lines", 0) or 0)]
                if not backlog or backlog[-1][1:] != row:
                    backlog.append([round(now_ms(), 1), *row])

        def drawn_next(since: int, count: int) -> list[float]:
            return [float(e["recv"]) for e in director.events[since:]
                    if e.get("ev") == "draw" and e.get("why") == "next"][:count]

        run.begin(scene)
        o = stage.over()
        notes.box("cuts", scene, "page", notes.page)
        right = o.pane_shown("right")
        notes.box("cuts", scene, "side", stage.screen_to_copy(right))
        yield 0.8
        first = iv.final_set(o)
        before = first.serial if first is not None else None
        since = len(director.events)
        iv.release_hold(director, 1)
        yield from stage.wait(lambda: (sample(), len(drawn_next(since, 3)) >= 3 and iv.held(director, 2))[1], 20.0,
                              "the stand-in's three turns")
        for k, t in enumerate(drawn_next(since, 3), start=1):
            notes.beat(scene, f"turn_{k}", t)
        yield from stage.wait(lambda: (sample(), iv.page_done(director, stage.over(), before))[1], iv.PAGE_S,
                              "the page on show translated")
        notes.beat(scene, "shown")
        shown_serial = stage.serial()
        yield from stage.wait(lambda: (sample(), bool(backlog) and backlog[-1][1] == 0 and backlog[-1][2] == 0
                                       and len(backlog) > 1)[1], BEHIND_DRAIN_S, "the pages turned past done")
        notes.beat(scene, "behind")
        yield 1.5
        since = len(director.events)
        iv.release_hold(director, 2)
        yield from stage.wait(lambda: (sample(), bool([e for e in director.events[since:] if e.get("ev") == "draw"
                                                       and e.get("why") == "previous"]))[1], 10.0, "the turn back")
        back = next(float(e["recv"]) for e in director.events[since:] if e.get("ev") == "draw"
                    and e.get("why") == "previous")
        notes.beat(scene, "back_1", back)
        yield from stage.wait(lambda: (sample(), iv.page_done(director, stage.over(), shown_serial))[1], 30.0,
                              "the page turned back to, lettered")
        notes.beat(scene, "back_shown_1")
        yield 2.0
        run.end(scene)
        run.on.clear()
        yield 0.2

    return program


# The drawn beat's take (`features-record --beat drawn`): its page, the word drawn on it and what is done to it. The
# page is chosen among the public sample set's by looking at its pictures (the series by its place in the sorted list
# only, as everywhere in this tool): a large word drawn in brush strokes with a white rim across a grey wall, outside
# any bubble, over the drawing; LaMa redraws the wall and the drawing under it whole (seen offscreen on the processor).
DRAWN_SERIES, DRAWN_FIRST = 4, 7  # --series and --first of the drawn beat when they are not given
DRAWN_SIDE = "right"  # the page --first opens on, on a screen of two (the stand-in puts the first of a pair right)
DRAWN_BOX = (0.355, 0.30, 0.91, 0.414)  # the word's box on that page (x0, y0, x1, y1: shares of the page's width and
# height): the rectangle dragged round it. "Redraw the picture" gives the model the lettering found in the rectangle
# (`own_erase.lettering_hole`: the dark strokes and their white rim, followed past its edges), not the rectangle: the
# strokes and rims are some 60 % of this one. Its lower edge clears the figure under the word and takes the word's
# lowest stroke whole: at 0.43 the edge crossed the figure's head, which was followed as a stroke and taken into the
# hole (some 600 px of a page 859 px high); at 0.414 nothing of it at page heights of 760 to 1170 px, nor anything of
# that stroke left out (at 0.41 the end of the stroke, cut off by a speed line, stayed: some 10 px; at 0.416 the head
# went in again from 960 px on; looked at offscreen)
DRAWN_SETTINGS = ("art_erase=lama",)  # the window's session for the take (standin_e2e --set): the program erases as
# it does by default on a computer with a GPU ("auto" there) - the inpainting model fills every region at once, before
# the page is shown, and the layout model, which finds more on the drawing, comes with it (`Pipeline._build_detectors`)
# -, here on the processor. "auto" on a computer without a GPU, such as GitHub's runners, shows the page first with
# the fill without the model and fills it after the page, in the window's pass, without the layout model; only an
# erase the region editor asks for is made there at once as here (`artwork.editing`). The editor's erase is the same
# either way: at the page's own resolution, by the model at once (`erased_with`)
DRAWN_WORD = "RIBBIT RIBBIT"  # the translation typed in place of the program's (the drawn word's sound is repeated)
DRAWN_PRESET = "tremble"  # the effects' preset chosen (`drawn_lettering.PRESET_WORDS`: "Tremble", a white rim and a
# jagged edge, as the brush strokes and their rim are drawn) ...
DRAWN_ADJUST = (("width", 60, 10), ("skew", 8, 4), ("tremble", 40, 10))  # ... then in Adjust...: each number box
# stepped from where the preset has it to this value by this much: the letters narrower and leaning, as the original's
# are, and trembling half as much - the original's strokes are solid with a rough edge, and at 80 % the narrow
# letters' strokes came apart (an I in two)
DRAWN_BOLD = True  # ... then in the format bar: Bold (heavy strokes, as the brush's) ...
DRAWN_SIZE_SHARE = 0.56  # ... and, only where the automatic size does not fill the place (DRAWN_AUTO_FILLS), the
# size's Auto unticked and this share of the region's height typed as the size (px of the page as shown): the line
# across the box, as the word it replaces. With these effects the largest size the typesetter takes whole there is 0.59
# to 0.60 of it at page heights of 700 to 1040 px (its fit line says nothing: `size_fits`; looked at offscreen); this
# leaves some 3 px
DRAWN_AUTO_FILLS = 0.85  # the automatic size is left as it is where it is at least this share of the size above: a
# sound effect is lettered as large as it fits (`typeset.UNCAPPED_KINDS`, up to the settings' largest size), and with
# these effects and Bold it came to 0.90 to 1.03 of the size above at page heights of 700 to 1060 px (looked at
# offscreen); a rectangle read as another kind is held near the book's usual size (some third of the box), and there
# the size is typed
DRAWN_TYPE_S = 0.07  # a letter of the translation typed this often
DRAWN_DIGIT_S = 0.12  # a digit of the size typed this often (the page follows the last: `review.PREVIEW_MS` after it)
DRAWN_STEP_S = 0.6  # a number box stepped this often (the page follows each step: `review.PREVIEW_MS` after it)
DRAWN_FOLLOW_S = 120.0  # the page waited for so long at the most after a change in the editor until it shows the
# newest one (`preview_caught_up`; LaMa on the processor takes a few seconds, behind the worker's other jobs more)
DRAWN_FIRST_S = 600.0  # the stand-in's first screen translated and the window at rest (the models loaded, on a
# computer without a GPU some minutes: the intro tool's FIRST_PAGE_S doubled)
DRAWN_WORK_S = 300.0  # the most the take waits for the program's own work - a page or a region read, translated,
# erased and lettered, the window at rest -, every such wait ending as soon as the state is there: on a computer
# without a GPU (GitHub's runners: some 20 to 30 s a page, the inpainting after the page) it all comes later
DRAWN_DROP_SHARE = 0.3  # a region found over the word (this much of its box on the word, or its middle there) is
# dropped before the word is framed
DRAWN_HOLD_S = (1.6, 2.0)  # the page held before (as the viewer shows it) and after (saved)
DRAWN_STEPS = (  # what the take does, in its order (`features-record --beat drawn --dry` lists it)
    ("first_page", "the stand-in's first screen translated (the models loaded), editing, the page's boxes at rest"),
    ("target", "the word's box: DRAWN_BOX on --first's page of the screen (the right one of a spread)"),
    ("drop", "each region over the word selected and dropped (Delete's action): a region found there and lettered "
             "would hide the word"),
    ("before", "Reader mode checked in the left pane (no boxes): the page as the viewer shows it, held"),
    ("editing", "Reader mode unchecked: editing again"),
    ("frame", "a rectangle dragged round the word from a corner on the empty ground: a region added, read, translated "
              "and lettered by the program (a sound word of its list: the kind sfx, its own answer and size; noted: "
              "kind, auto_text, read_size)"),
    ("open", "its region editor opened with a double click, moved over the stand-in on the side away from the word, "
             "its Kind in sight"),
    ("formatting", "Formatting unfolded where it is folded"),
    ("erase", "Erase: Redraw the picture (its list's own selection); the page follows, the word's strokes drawn again "
              "by the inpainting model (DRAWN_SETTINGS; what drew them is noted: erased_with)"),
    ("type", "the program's translation selected and DRAWN_WORD typed in its place a letter at a time; the page "
             "follows"),
    ("effects", "Effects: the preset (its list's own selection); the page follows"),
    ("adjust", "Adjust... pressed (its own action), its number boxes stepped; the page follows each step"),
    ("format", "in the format bar Bold pressed (its own action); the page follows. The size left automatic where it "
               "fills the place (DRAWN_AUTO_FILLS; noted: auto_size), else the size's Auto unticked and the size "
               "typed (DRAWN_SIZE_SHARE of the region's height; noted: size_typed); the page follows"),
    ("save", "Save (its own action): the editor closed, the page lettered"),
    ("done", "Reader mode checked in the left pane: the finished page as a reader sees it (no box, no selection), "
             "held: the last moment and the picture after"),
)


def drawn_target(page: Sequence[float] | None, shares: Sequence[float] = DRAWN_BOX, side: str = DRAWN_SIDE
                 ) -> tuple[float, float, float, float] | None:
    """The word's box (the copy's pixels) on the screen's page *page* (`Stage.note_page`: the pages together), from
    its *shares* of its page - the *side* half of a screen wider than high (two pages side by side), else the whole -,
    or None without a page."""
    if not page:
        return None
    x0, y0, x1, y1 = (float(v) for v in page)
    w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0:
        return None
    if w > h:  # (a spread: the pages side by side, each half of it)
        w /= 2
        if side == "right":
            x0 += w
    a, b, c, d = (float(v) for v in shares)
    return (x0 + a * w, y0 + b * h, x0 + c * w, y0 + d * h)


def over_word(box: Sequence[float], word: Sequence[float], share: float = DRAWN_DROP_SHARE) -> bool:
    """Whether Edit's box *box* lies over the *word* (both page-area px): *share* of its area on it, or its middle."""
    ix = max(0.0, min(box[2], word[2]) - max(box[0], word[0])) * max(0.0, min(box[3], word[3]) - max(box[1], word[1]))
    area = max(1.0, (box[2] - box[0]) * (box[3] - box[1]))
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return ix >= share * area or (word[0] <= cx <= word[2] and word[1] <= cy <= word[3])


def stepped(start: int, end: int, by: int) -> list[int]:
    """The values a number box goes through from *start* to *end*, *by* at a time (the last one *end*)."""
    by = max(1, abs(int(by)))
    sign = 1 if end >= start else -1
    out = list(range(int(start) + sign * by, int(end), sign * by)) if start != end else []
    return [v for v in out if (v - end) * sign < 0] + ([int(end)] if start != end else [])


def drawn_dry(args: argparse.Namespace) -> dict[str, Any]:
    """What `features-record --beat drawn` would do, without a window: the page, the word's box, what is typed and
    chosen, the take's steps and the video's moments (`DRAWN_SHOW`: as where the size is left automatic, and those a
    take that types it adds, DRAWN_OPTIONAL) - for a look before a recording."""
    series, first = recorder_page(args)
    moments = drawn_moments(())
    starts, split_at = drawn_timeline(moments)
    return {"beat": DRAWN_SCENE, "series": series, "first": first, "side": DRAWN_SIDE, "box": list(DRAWN_BOX),
            "settings": list(DRAWN_SETTINGS), "typed": DRAWN_WORD, "preset": DRAWN_PRESET,
            "adjust": [{"knob": k, "to": v, "by": by} for k, v, by in DRAWN_ADJUST],
            "bold": DRAWN_BOLD, "size_share": DRAWN_SIZE_SHARE, "auto_fills": DRAWN_AUTO_FILLS,
            "steps": [{"step": s, "does": what} for s, what in DRAWN_STEPS],
            "video": [{"from_s": round(at, 2), "seconds": show, "moment": beat, "editor_part": cut, "step": part}
                      for (beat, _lead, show, cut, part), at in zip(moments, starts)]
                     + [{"from_s": round(split_at, 2), "seconds": round(DRAWN_S - split_at, 2),
                         "moment": "before and after", "editor_part": None, "step": None}],
            "where_the_size_is_typed": [{"moment": beat, "seconds": show, "editor_part": cut}
                                        for beat, _lead, show, cut, _part in DRAWN_SHOW if beat in DRAWN_OPTIONAL],
            "beat_s": DRAWN_S, "end_card_s": FEATURES_END_S}


def reader_mode(stage: Stage, on: bool) -> Iterator[Any]:
    """"Reader mode" in the left pane checked (*on*) or unchecked (a click posted to the pane, as `act_reader`), the
    pointer then parked beside the page; waited for until the window is at rest in it (editing: the page's boxes
    there again)."""
    from taslation.ui import see_edit

    iv, app = stage.iv, stage.app
    if bool(see_edit.reader_mode(app)) == on:
        return
    at = iv.pane_point(app, stage.over(), "left", "edit")
    if at is None:
        raise iv.SceneFailed("no Reader mode in the left pane")
    yield from stage.glide(at[0], 0.6)
    yield 0.2
    yield from iv.click_pane(stage.run, stage.over(), "left", at[1])
    if on:
        yield from stage.wait(lambda: not getattr(stage.over(), "_edit_takes", False) and see_edit.reader_mode(app)
                              and stage.director.idle(), DRAWN_WORK_S, "Reader mode")
    else:
        yield from stage.wait(lambda: not see_edit.reader_mode(app) and iv.edit_ready(stage.director, stage.over()),
                              DRAWN_WORK_S, "editing again")
    yield from stage.glide(stage.park(), 0.5)


def drawn_close(word: Sequence[float]) -> tuple[float, float, float, float]:
    """The drawn beat's cut of the page round the region *word* (the copy's pixels; `drawn_plan`, before it is kept
    on the page)."""
    return shaped(grown(word, *DRAWN_CLOSE), (DRAWN_PAGE_SLOT[2] - DRAWN_PAGE_SLOT[0],
                                              DRAWN_PAGE_SLOT[3] - DRAWN_PAGE_SLOT[1]))


def move_window(window: Any, dx: int, dy: int) -> None:
    """A window of TASlation's own moved by *dx*, *dy* (as its geometry has its place)."""
    got = re.match(r"^\d+x\d+\+(-?\d+)\+(-?\d+)$", str(window.geometry()))
    if got is not None and (dx or dy):
        window.geometry(f"+{int(got.group(1)) + int(dx)}+{int(got.group(2)) + int(dy)}")
        window.update_idletasks()


def editor_in_sight(stage: Stage, editor: Any, region: Sequence[int], widget: Any,
                    close_of: Callable[[Sequence[float]], tuple[float, float, float, float]] | None = None,
                    scene: str = DRAWN_SCENE) -> tuple[float, ...] | None:
    """The region editor over the stand-in on the side of the page away from the word (`Stage.beside_page`), *widget*
    of it scrolled into sight in its middle part (`ScrolledPage.show`, as when the keyboard goes to it), the editor
    moved up or down where that widget would be off the copy (below the stand-in's bottom, or above its page), and
    away from the page's cut round the word (*close_of*: the beat's cut of a region, the drawn beat's `drawn_close` by
    default) as far as the widget stays on the copy (whether it still meets the cut is noted among the take's notes of
    *scene*: ``editor_over_cut``); the widget's box (the copy's pixels), or None where it is gone."""
    iv = stage.iv
    with contextlib.suppress(Exception):
        editor.update_idletasks()
        editor.body.show(widget)
        editor.update_idletasks()
    stage.beside_page(editor, region)
    with contextlib.suppress(Exception):
        editor.update_idletasks()
        box = iv.widget_box(widget)
        if box is not None:
            (cx, cy), (w, h) = stage.copy_xy(), stage.copy_size()
            low, high = cy + h - 10, cy + int(stage.run.crop_top or 0) + 10
            move_window(editor, 0, low - box[3] if box[3] > low else high - box[1] if box[1] < high else 0)
            close = (close_of or drawn_close)(stage.page_to_copy(region))
            close = (close[0] + cx, close[1] + cy, close[2] + cx, close[3] + cy)
            ed, box = iv.widget_box(editor), iv.widget_box(widget)
            if ed is not None and box is not None:
                if ed[0] + ed[2] < close[0] + close[2]:  # (the editor at the cut's left: moved left)
                    dx = min(0, max(close[0] - 8 - ed[2], cx + 4 - box[0]))
                else:
                    dx = max(0, min(close[2] + 8 - ed[0], cx + w - 4 - box[2]))
                move_window(editor, dx, 0)
                ed = iv.widget_box(editor)
                take = stage.notes.extra.setdefault(scene, {})
                over = int(ed is not None and boxes_meet(ed, close))
                take["editor_over_cut"] = max(int(take.get("editor_over_cut", 0)), over)
    return stage.widget_copy(widget)


def preview_caught_up(app: Any) -> bool:
    """Whether the region editor's newest change is on the page: none waiting for its moment
    (`EditBubbleDialog._changed`'s job, `review.PREVIEW_MS` after the last change) and the newest preview asked for
    shown (`LivePreview`: its number shown; none, or the editor closed, counts as shown). A preview that waited behind
    the worker's other jobs takes what the editor shows by then, so the one shown is the newest."""
    editor = getattr(app, "_editor", None)
    if editor is not None and getattr(editor, "_preview_job", None) is not None:
        return False
    preview = getattr(getattr(app, "_editor_held", None), "preview", None)
    return preview is None or not getattr(preview, "open", False) or int(preview.shown) >= int(preview.serial)


def page_follows(stage: Stage, before: int | None, step: str, beat: str | None = None,
                 pause: float = 0.5, scene: str = DRAWN_SCENE) -> Iterator[Any]:
    """The page shown again after a change in the editor (a set of another serial than *before*, None: any) with the
    editor's newest change on it (`preview_caught_up`: on a slow computer the first preview after a change may not
    be the last), noted as the moment *beat* of *scene*, then *pause* for the eye; where it does not come in
    DRAWN_FOLLOW_S the take goes on and says so (``not_followed``, among *scene*'s notes)."""
    try:
        yield from stage.wait(lambda: (lambda s: s is not None and s != before)(stage.serial())
                              and preview_caught_up(stage.app), DRAWN_FOLLOW_S, f"the page after {step}")
    except stage.iv.SceneFailed:
        stage.notes.extra.setdefault(scene, {}).setdefault("not_followed", []).append(step)
    if beat is not None:
        stage.notes.beat(scene, beat)
    if pause > 0:
        yield pause


def picked(box: Any, var: Any, word: str, took: Callable[[], bool], handler: Callable[[], Any], step: str,
           notes: Notes) -> Callable[[], None]:
    """A choice of a list made as the person's is: its word set and the list's own ``<<ComboboxSelected>>`` sent to
    it; where that did not take (*took*), its handler called (noted among the take's fallbacks)."""

    def choose() -> None:
        var.set(word)
        box.event_generate("<<ComboboxSelected>>")
        if not took():
            notes.extra.setdefault("drawn", {}).setdefault("fallbacks", []).append(step)
            handler()

    return choose


def spin_of(drawn: Any, knob: str) -> Any:
    """Adjust...'s number box of *knob* (`DrawnLettering.vars`: the box whose variable it is)."""
    var = drawn.vars[knob]
    return next((w for w in walk(drawn.adjust) if w.winfo_class() == "TSpinbox"
                 and str(w.cget("textvariable")) == str(var)), None)


def check_of(parent: Any, var: Any) -> Any:
    """The check box under *parent* whose variable *var* is (the format bar's Auto beside the size)."""
    return next((w for w in walk(parent) if w.winfo_class() == "TCheckbutton"
                 and str(w.cget("variable")) == str(var)), None)


def knob_row(knob: str) -> str:
    """The cut of Adjust...'s row that holds *knob*'s number box: a treatment's (dry brush, tremble, cracks) or the
    letters' shape's."""
    from taslation import drawn_lettering as dl

    return "treatment_row" if knob in dl.TREATMENT_WORDS else "shape_row"


def drawn_size(height: float) -> int:
    """The size typed for the region *height* px high (the page's pixels as shown): DRAWN_SIZE_SHARE of it, within
    the size box's bounds."""
    from taslation.annotations import STYLE_SIZES

    return max(STYLE_SIZES[0], min(STYLE_SIZES[1], int(round(DRAWN_SIZE_SHARE * float(height)))))


def erased_with(app: Any, region: Any, before: Any) -> str:
    """What drew the picture again where the word was, as the editor's page shows it once Erase is set to "Redraw the
    picture" (`artwork.ArtEraser.fill_hole`): "model" - the inpainting model's fill, new on the region
    (`TextRegion.inpainted` holds its record, not *before*, what it held before: the program's own erase of the
    rectangle; or `artwork.FILLED` where it did not hold that before: filled by the model at once for the editor in a
    session that fills the page's regions after the page, `Pipeline._filled_now`), "later" - the model's fill owed to
    the pass after the page (the page shows the fill without it, `own_erase.redraw`; the editor's own erase is made at
    once since 2.6.0, so this says the erase was not asked as the editor's), "none" - no model here (none installed,
    art_erase "off", it failed) or nothing filled."""
    from taslation.render import artwork

    now = getattr(region, "inpainted", None)
    if isinstance(now, tuple) and now is not before:
        return "model"
    if isinstance(now, str) and now == artwork.FILLED and before != artwork.FILLED:
        return "model"
    eraser = getattr(getattr(app, "pipeline", None), "art_eraser", None)
    return "later" if eraser is not None and getattr(eraser, "later", False) else "none"


ASCII_MARKS = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2026": "...",
                             "\u2013": "-", "\u2014": "-", "\xa0": " "})  # (typographic marks an answer may have)


def answer_of(text: Any, most: int = 40) -> str:
    """The program's own translation *text* as the take notes it (``auto_text``): on one line, its printable ASCII as
    it is, the typographic quotes, dashes and ellipsis as their ASCII and every other character a "?" (nothing of the
    page's Japanese goes into the notes, `intro_video.check_no_text`), *most* characters at the most."""
    plain = " ".join(str(text or "").translate(ASCII_MARKS).split())
    return "".join(c if " " <= c <= "~" else "?" for c in plain)[:most]


COMPARE_ANSWER_MOST = 100  # the compare take's answers are noted this long (the video sets the line before and after
# in full; `check_no_text` takes strings of 120 characters at the most)


def kind_cut(stage: Stage, editor: Any) -> tuple[float, float, float, float] | None:
    """The region editor's Kind - its label and its list (`EditBubbleDialog.kind_box`) - as a cut (the copy's
    pixels), or None where it is gone."""
    labels = editor.kind_box.master.grid_slaves(row=0, column=2)  # (the "Kind:" label, left of the list)
    box = stage.widget_copy(editor.kind_box)
    return None if box is None else union(box, *(stage.widget_copy(label) for label in labels))


def act_drawn(stage: Stage, scene: str) -> Iterator[Any]:
    """The drawn beat's take (`DRAWN_STEPS`)."""
    from taslation import drawn_lettering as dl

    iv, notes = stage.iv, stage.notes
    take: dict[str, Any] = notes.extra.setdefault("drawn", {})
    target = drawn_target(notes.page)
    if target is None:
        raise iv.SceneFailed("no page found on the screen")
    notes.box("regions", scene, "target", target)
    (ox, oy), (cx, cy) = stage.origin(), stage.copy_xy()
    word = (int(target[0] + cx - ox), int(target[1] + cy - oy), int(target[2] + cx - ox), int(target[3] + cy - oy))
    # the regions over the word dropped
    dropped = 0
    for _round in range(8):
        hit = next(((i, b) for i, b in enumerate(stage.boxes()) if over_word(b, word)), None)
        if hit is None:
            break
        count = len(stage.boxes())
        yield from stage.select(*hit)
        stage.app._drop_chosen()
        yield from stage.wait(lambda: len(stage.boxes()) == count - 1 and stage.settled(), DRAWN_WORK_S,
                              "a region over the word dropped")
        dropped += 1
        yield 0.5
    take["dropped"] = dropped
    yield from stage.glide(stage.park(), 0.5)
    # the page as the viewer shows it
    yield from reader_mode(stage, True)
    yield 0.6
    notes.beat(scene, "before")
    yield DRAWN_HOLD_S[0]
    yield from reader_mode(stage, False)
    notes.beat(scene, "editing")
    yield 0.6
    # the word framed: a region added round it, read and lettered by the program
    corners = free_corner(stage, word, 0)
    if corners is None:
        raise iv.SceneFailed("no free corner to frame the word from")
    start, end = corners
    yield from stage.glide(stage.screen(start), 0.7)
    yield 0.3
    before = stage.serial()
    count = len(stage.boxes())
    notes.beat(scene, "drawing")
    yield from stage.drag_point(start, (end[0] - start[0], end[1] - start[1]), 1.0)
    notes.beat(scene, "drawn")
    framed = (min(start[0], end[0]), min(start[1], end[1]), max(start[0], end[0]), max(start[1], end[1]))
    notes.box("regions", scene, "added", stage.page_to_copy(framed))
    yield from stage.glide(stage.screen(beside(stage, framed)), 0.4)  # (off the region: its lettering in sight)
    yield from stage.wait(lambda: len(stage.boxes()) >= count + 1 and stage.lettered_after(before)(), DRAWN_WORK_S,
                          "the framed word read and lettered")
    stage.run.drag_box = None
    notes.beat(scene, "read")
    found = iv.box_near(stage.over(), framed, 8)
    index = iv.index_near(stage.over(), framed, 8)
    if found is None or index is None:
        raise iv.SceneFailed("no region where the word was framed")
    notes.box("regions", scene, "region", stage.page_to_copy(found))
    yield 1.0
    # its region editor
    notes.beat(scene, "double")
    editor = yield from open_editor(stage, index, found)
    d = editor.drawn
    region = editor.region  # (what the program made of the framed word: its kind, its translation, its size)
    take["kind"] = str(getattr(region, "tag", "") or "")
    take["sound"] = str(getattr(region, "sound", "") or "")
    take["auto_text"] = answer_of(getattr(region, "translated_text", ""))
    take["read_size"] = int(getattr(editor, "_auto_size", 0) or 0)
    if not editor.bar.winfo_manager():  # (Formatting folded: unfolded)
        yield from stage.click_widget(editor.format_btn, 0.5)
        yield 0.8
    editor_in_sight(stage, editor, found, editor.kind_box)
    yield 0.4
    notes.box("cuts", scene, "editor", stage.widget_copy(editor))
    notes.box("cuts", scene, "kind", kind_cut(stage, editor))
    yield from stage.glide(iv.middle(iv.widget_box(editor.kind_box) or (0, 0, 0, 0)), 0.5)
    notes.beat(scene, "opened")
    yield 1.0
    # Erase: Redraw the picture
    notes.box("cuts", scene, "erase", editor_in_sight(stage, editor, found, d.erase_box.master))
    yield 0.3
    notes.beat(scene, "erase_go")
    shown = stage.serial()
    held = getattr(editor.region, "inpainted", None)  # (the program's own erase of the rectangle, or none)
    yield from stage.click_widget(d.erase_box, 0.5, picked(
        d.erase_box, d.erase_var, _(dl.ERASE_WORDS["inpaint"]), lambda: d.erase == "inpaint", d._erase_picked,
        "erase", notes))
    notes.beat(scene, "erase")
    yield from page_follows(stage, shown, "erase", "erased")
    take["erased_with"] = erased_with(stage.app, editor.region, held)
    take["art_erase"] = str(getattr(getattr(getattr(stage.app, "pipeline", None), "settings", None), "art_erase", ""))
    # the translation typed
    notes.box("cuts", scene, "text", editor_in_sight(stage, editor, found, editor.text))
    yield from stage.glide(iv.middle(iv.widget_box(editor.text) or (0, 0, 0, 0)), 0.5)
    editor.text.tag_add("sel", "1.0", "end-1c")
    notes.beat(scene, "selected")
    yield 0.6  # (the program's translation, selected, in sight a moment)
    shown = stage.serial()
    editor.text.delete("1.0", "end")
    notes.beat(scene, "typing")
    for letter in DRAWN_WORD:
        editor.text.insert("end", letter)
        yield DRAWN_TYPE_S
    notes.beat(scene, "typed")
    yield from page_follows(stage, shown, "type", "retyped")
    # Effects: the preset
    notes.box("cuts", scene, "effects", editor_in_sight(stage, editor, found, d.preset_box.master))
    yield 0.3
    notes.beat(scene, "effects_go")
    shown = stage.serial()
    yield from stage.click_widget(d.preset_box, 0.5, picked(
        d.preset_box, d.preset_var, _(dl.PRESET_WORDS[DRAWN_PRESET]), lambda: dl.preset_of(d.effects) == DRAWN_PRESET,
        d._preset_picked, "effects", notes))
    notes.beat(scene, "effects")
    take["preset"] = DRAWN_PRESET
    take["preset_taken"] = int(dl.preset_of(d.effects) == DRAWN_PRESET)
    yield from page_follows(stage, shown, "effects", "styled")
    # Adjust...: its number boxes stepped
    notes.box("cuts", scene, "adjust_btn", editor_in_sight(stage, editor, found, d.adjust_btn.master))
    yield 0.3
    notes.beat(scene, "adjust_go")
    if not d.adjust_var.get():
        yield from stage.click_widget(d.adjust_btn, 0.5)
    yield 0.7  # (the editor grown: kept on the screen, `EditBubbleDialog._keep_on_screen`)
    notes.beat(scene, "adjust")
    shown = stage.serial()
    rows_noted: set[str] = set()
    for knob, value, by in DRAWN_ADJUST:
        spin = spin_of(d, knob)
        if spin is None:
            raise iv.SceneFailed(f"no number box for {knob} in Adjust...")
        box = editor_in_sight(stage, editor, found, spin)
        if knob_row(knob) not in rows_noted:
            notes.box("cuts", scene, knob_row(knob), stage.widget_copy(spin.master))
            rows_noted.add(knob_row(knob))
        notes.box("cuts", scene, knob, box)
        yield from stage.glide(iv.middle(iv.widget_box(spin) or (0, 0, 0, 0)), 0.35)
        notes.beat(scene, f"{knob}_go")
        try:
            start = int(float(str(d.vars[knob].get()).strip() or 0))
        except ValueError:
            start = 0
        for v in stepped(start, value, by):
            d.vars[knob].set(str(v))
            yield DRAWN_STEP_S
        notes.beat(scene, knob)
        yield from page_follows(stage, None, knob, pause=0.0)  # (a slow computer: the page caught up before the next)
    knobs = dl.knobs_of(d.effects)
    take["adjusted"] = [int(knobs.get(knob, 0)) for knob, _v, _by in DRAWN_ADJUST]
    yield from page_follows(stage, shown, "adjust")
    notes.beat(scene, "adjusted")
    yield 0.6
    # the format bar: Bold; the size left automatic where that fills the place (a sound effect's is as large as it
    # fits), else typed
    auto = check_of(editor.bar, editor.size_auto)
    if auto is None:
        raise iv.SceneFailed("no Auto beside the size in the format bar")
    height = int(getattr(editor.region, "y1", 0) or 0) - int(getattr(editor.region, "y0", 0) or 0)
    if height <= 0:
        raise iv.SceneFailed("the region has no height to size its lettering by")
    size = drawn_size(height)
    bold = editor.face_boxes["bold"]
    spin = editor.size_spin
    editor_in_sight(stage, editor, found, spin.master)
    notes.box("cuts", scene, "format", union(stage.widget_copy(bold.master), stage.widget_copy(spin.master)))
    yield 0.3
    notes.beat(scene, "format_go")
    shown = stage.serial()
    for _press in range(2):  # (B forced on: pressed again where the first press forced it off, the sheet's being on)
        if not DRAWN_BOLD or editor._faces.get("bold") is True:
            break
        yield from stage.click_widget(bold, 0.35)
    notes.beat(scene, "format")
    yield from page_follows(stage, shown, "format", "formatted")
    automatic = int(editor._auto_size or 0) if editor.size_auto.get() else 0  # (the size the page's lettering took)
    take["auto_size"] = automatic
    typed = automatic < DRAWN_AUTO_FILLS * size
    take["size_typed"] = int(typed)
    if typed:  # (the automatic size short of the place: the size's Auto unticked, the size typed)
        notes.beat(scene, "size_go")
        shown = stage.serial()
        if editor.size_auto.get():
            yield from stage.click_widget(auto, 0.3)
        spin_box = iv.widget_box(spin)
        if spin_box is None:
            raise iv.SceneFailed("the size's box is gone")
        yield from stage.glide(iv.middle(spin_box), 0.25)
        spin.selection_range(0, "end")
        yield 0.1
        spin.delete(0, "end")
        for digit in str(size):
            spin.insert("end", digit)
            yield DRAWN_DIGIT_S
        notes.beat(scene, "size")
        yield from page_follows(stage, shown, "size", "sized")
    take["bold"] = int(editor._faces.get("bold") is True)
    take["size"] = int(editor.style().size or editor._auto_size or 0)  # (the size the lettering has: typed, or its own)
    take["size_share"] = round(take["size"] / float(height), 2)
    take["size_kept"] = int(not editor.size_auto.get() and editor.style().size == size) if typed else int(
        bool(editor.size_auto.get()))
    take["size_fits"] = int(not str(editor.fit_var.get()).strip())  # (its fit line says nothing it could not do)
    yield 0.4
    take["erase"] = str(d.erase or "auto")
    take["effects_set"] = int(bool(d.effects))
    yield from editor_saved(stage, editor, scene, take)
    yield from finished_page(stage, scene, take, DRAWN_HOLD_S[1])


def editor_saved(stage: Stage, editor: Any, scene: str, take: dict[str, Any]) -> Iterator[Any]:
    """The region editor's Save pressed (its own action; the moment ``save``), the editor waited for until it has
    closed and the page until it is lettered again (``saved_new_set``: 1, else 0 and the page at rest; ``saved``)."""
    iv, notes = stage.iv, stage.notes
    notes.box("cuts", scene, "save", stage.widget_copy(editor.save_btn))
    shown = stage.serial()
    box = iv.widget_box(editor.save_btn)
    if box is None:
        raise iv.SceneFailed("the region editor's Save is gone")
    yield from stage.glide(iv.middle(box), 0.6)
    yield 0.1
    stage.run.down = True
    yield 0.12
    notes.beat(scene, "save")
    editor.save_btn.invoke()
    stage.run.down = False
    yield from stage.wait(lambda: not editor.winfo_exists() and stage.run.watch._editor_window() == 0, DRAWN_WORK_S,
                          "the region editor closed")
    try:
        yield from stage.wait(stage.lettered_after(shown), DRAWN_WORK_S, "the page lettered")
        take["saved_new_set"] = 1
    except iv.SceneFailed:
        take["saved_new_set"] = 0
        yield from stage.wait(stage.settled, DRAWN_WORK_S, "the page at rest")
    notes.beat(scene, "saved")


def finished_page(stage: Stage, scene: str, take: dict[str, Any], hold: float) -> Iterator[Any]:
    """The finished page as a reader sees it: Reader mode checked (no box, the region no longer selected; noted:
    ``reader_mode``), the moment ``done``, then the picture after (``after``), held *hold* seconds."""
    from taslation.ui import see_edit

    yield from reader_mode(stage, True)
    take["reader_mode"] = int(bool(see_edit.reader_mode(stage.app)))
    stage.notes.beat(scene, "done")
    yield 0.6
    stage.notes.beat(scene, "after")
    yield hold


def beat_program(notes: Notes, scene: str, act: Callable[[Stage, str], Iterator[Any]]
                 ) -> Callable[[Any, Any], Iterator[Any]]:
    """The recording of a beat of its own taken on the first screen, editing (`drawn_program`, `compare_program`):
    the screen translated and at rest, the page noted, then *act* as the one scene *scene*, which must not fail."""

    def program(director: Any, run: Any) -> Iterator[Any]:
        stage = Stage(director, run, notes)
        iv = stage.iv
        yield from stage.first_page(DRAWN_FIRST_S)
        yield from stage.wait(lambda: iv.edit_ready(director, stage.over()), DRAWN_WORK_S,
                              "editing, the page's boxes")
        yield 1.0
        run.crop_top = iv.crop_of(director)
        if stage.over().pane_shown("left") is None:
            raise iv.SceneFailed("the left pane has no room beside the page")
        run.watch.fake_point = stage.park()
        run.on.set()
        yield 0.6
        stage.note_page()
        run.begin(scene)
        yield from act(stage, scene)
        run.end(scene)
        run.on.clear()
        run.watch.fake_point = None
        yield 0.2

    return program


def drawn_program(notes: Notes) -> Callable[[Any, Any], Iterator[Any]]:
    """The drawn beat's recording (`act_drawn`, `DRAWN_STEPS`) on the first screen, editing; one scene, which must
    not fail (`beat_program`)."""
    return beat_program(notes, DRAWN_SCENE, act_drawn)


# The compare beat's take (`features-record --beat compare`): its page, the line on it and what is done to it. The
# line is chosen among the public sample set's (the series by its place in the sorted list only, as everywhere in this
# tool) where the program's translation has the wrong person, Compare lists the right one and more than one word
# changes between them: looked at without a window on 2026-12-13 (2.7.0, English, the drawn beat's session, the screen
# as the stand-in shows it at heights of 760, 807 and 860 px; the translator on the GPU as the program places it by
# default, Compare 1.3 to 1.4 s, and on the processor at 807 px, 5.8 s) - the program's line spoke of a third person
# where the speaker addresses the one before him, the row of "you" (the familiar and the polite one alike) addressed
# him, its subject and the possessive at the line's end changed, the other rows the other persons (six rows), each of
# the three heights and both places alike (the page on the right of the screen of --first, on the left of the one a
# page earlier). Lines looked at before it: the first take's (series 5 from page 43) changes one word only; others
# with a wrong person were put right by the reading itself under these conditions, came out wrong-then-right on one
# side of a spread only, or are on pages not fit to be shown (a scan of the series' screens on the GPU, 2026-12-13).
COMPARE_SERIES, COMPARE_FIRST = 5, 18  # --series and --first of the compare beat when they are not given
COMPARE_SIDE = "right"  # the page --first opens on, on a screen of two (the stand-in puts the first of a pair right)
COMPARE_BOX = (0.414, 0.126, 0.598, 0.341)  # the line's bubble on that page (x0, y0, x1, y1: shares of the page's
# width and height), as the program found it at those heights (within 0.002)
COMPARE_SUBJECT = "you-familiar"  # the subject whose row is clicked (`subjects.KEYS`): the one the line leaves out
COMPARE_SETTINGS = DRAWN_SETTINGS  # the window's session for the take: the drawn beat's (the page as a computer with
# a GPU erases it by default), in which the line was chosen
COMPARE_HOLD_S = (1.8, 2.0)  # the page held with the line as the program translated it (Reader mode), and after
COMPARE_OPEN_S = 1.2  # the editor's Subject row and Compare in sight this long before Compare is pressed
COMPARE_ROWS_S = 4.2  # Compare's rows on the screen this long before the row is clicked (the video holds them 4 s)
COMPARE_PICKED_S = 1.3  # the rows held this long after the click, the row taken marked, before the box is shown (the
# video shows 1.2 s of it)
COMPARE_AFTER_S = 0.8  # the page with the line lettered anew in sight this long more before Save at the least ...
COMPARE_SAVE_GO_S = 0.82  # ... Save's press this long after the pointer sets off for it (`editor_saved`: its glide,
# then the button down)
COMPARE_STEPS = (  # what the take does, in its order (`features-record --beat compare --dry` lists it)
    ("first_page", "the stand-in's first screen translated (the models loaded), editing, the page's boxes at rest"),
    ("target", "the line's box: COMPARE_BOX on --first's page of the screen (the right one of a spread); Edit's box "
               "over it and its region, translated (noted: answer_before), and every lettered region of the screen "
               "(noted: lettered, the boxes the video's cuts run through none of)"),
    ("before", "Reader mode checked in the left pane (no boxes): the page as the viewer shows it, the line as the "
               "program translated it, held"),
    ("editing", "Reader mode unchecked: editing again"),
    ("open", "the line's region editor opened with a double click, moved over the stand-in on the side away from the "
             "line, its Subject row and Compare in sight (noted: subject_before)"),
    ("compare", "Compare pressed (its own action) and its rows waited for: the line asked once with each subject "
                "(noted: rows, row_subjects, compare_s); no row of COMPARE_SUBJECT with a translation other than the "
                "program's line fails the take (noted: answer_wanted)"),
    ("pick", "the row of COMPARE_SUBJECT clicked on its translation (its button's own action): its translation in "
             "the box, the Subject list set to it (noted: row_taken, answer_taken, box_changed, subject_after, "
             "subject_changed); the rows held with the row marked (COMPARE_PICKED_S), then the box brought into "
             "sight; the page follows (page_followed)"),
    ("save", "Save (its own action): the editor closed, the page lettered (noted: answer_after, subject_saved)"),
    ("done", "Reader mode checked in the left pane: the finished page as a reader sees it (no box, no selection), "
             "held: the last moment and the picture after"),
)


def shown_until(beats: dict[str, float], moments: Sequence[DrawnMoment]) -> float:
    """Where *moments* of a take that noted *beats* end in its recording (ms) when shown one after another as the
    beat shows them (`editor_beat_plan`: each from just before its moment, or from where the one before ends): a
    moment after them whose lead begins earlier is shown from there, its start cut off. 0 where none was noted."""
    segments = forward([(float(beats[b]) - lead, show) for b, lead, show, _cut, _part in moments if b in beats])
    return segments[-1][0] + segments[-1][1] * 1000.0 if segments else 0.0


def compare_dry(args: argparse.Namespace) -> dict[str, Any]:
    """What `features-record --beat compare` would do, without a window: the page, the line's box, the subject whose
    row is taken, the take's steps and the video's moments (`COMPARE_SHOW`) - for a look before a recording."""
    series, first = recorder_page(args)
    starts, split_at = drawn_timeline(COMPARE_SHOW)
    return {"beat": COMPARE_SCENE, "series": series, "first": first, "side": COMPARE_SIDE, "box": list(COMPARE_BOX),
            "subject": COMPARE_SUBJECT, "settings": list(COMPARE_SETTINGS),
            "steps": [{"step": s, "does": what} for s, what in COMPARE_STEPS],
            "video": [{"from_s": round(at, 2), "seconds": show, "moment": beat, "editor_part": cut, "step": part}
                      for (beat, _lead, show, cut, part), at in zip(COMPARE_SHOW, starts)]
                     + [{"from_s": round(split_at, 2), "seconds": round(COMPARE_S - split_at, 2),
                         "moment": "before and after", "editor_part": None, "step": None}],
            "beat_s": COMPARE_S, "end_card_s": FEATURES_END_S}


def compare_close(line: Sequence[float], lettered: Sequence[Sequence[float]] = (),
                  bounds: Sequence[float] | None = None) -> tuple[float, float, float, float]:
    """The compare beat's cut of the page round the region *line* (the copy's pixels) as `compare_plan` makes it:
    with the page's *lettered* regions, the cut that runs through none of them, kept on the page *bounds*
    (`clean_crop`); without, before it is kept on the page."""
    slot = (COMPARE_PAGE_SLOT[2] - COMPARE_PAGE_SLOT[0], COMPARE_PAGE_SLOT[3] - COMPARE_PAGE_SLOT[1])
    close = shaped(grown(line, *COMPARE_CLOSE), slot)
    if lettered:
        close = clean_crop(kept_in(close, bounds), line, lettered, bounds, slot[0] / MAX_ZOOM)
    return close


def line_box(boxes: Sequence[Sequence[int]], line: Sequence[float]) -> tuple[int, Sequence[int]] | None:
    """Edit's box over the *line* (page-area px; `over_word`), the one that shares the most of it where more do: its
    index and box, or None."""
    def shared(b: Sequence[int]) -> float:
        return (max(0.0, min(b[2], line[2]) - max(b[0], line[0]))
                * max(0.0, min(b[3], line[3]) - max(b[1], line[1])))

    found = [(shared(b), i, b) for i, b in enumerate(boxes) if over_word(b, line)]
    if not found:
        return None
    _shared, i, b = max(found, key=lambda x: x[0])
    return i, b


def region_at(stage: Stage, box: Sequence[int]) -> Any:
    """The translated region of the page on show whose box is Edit's *box* (within 2 px), or None."""
    return next((r for r in stage.regions() if max(abs(int(a) - int(c)) for a, c in zip(r.bbox, box)) <= 2), None)


def subject_cut(stage: Stage, editor: Any) -> tuple[float, float, float, float] | None:
    """The region editor's Subject row - its label, its list and Compare beside it - as a cut (the copy's pixels), or
    None where it is gone."""
    labels = editor.subject_box.master.grid_slaves(row=1, column=0)  # (the "Subject:" label, left of the list)
    box = stage.widget_copy(editor.subject_box)
    others = [stage.widget_copy(w) for w in (*labels, editor.compare_btn) if w is not None]
    return None if box is None else union(box, *others)


def rows_cut(stage: Stage, editor: Any) -> tuple[float, float, float, float] | None:
    """The Subject row and Compare's rows under it (`EditBubbleDialog.compare_frame`) as a cut (the copy's pixels)."""
    return union(subject_cut(stage, editor), stage.widget_copy(editor.compare_frame))


def wanted_row(rows: Sequence[tuple[Sequence[str], str, Any]], before: str, subject: str = COMPARE_SUBJECT
               ) -> tuple[int | None, str]:
    """Which of Compare's *rows* (`EditBubbleDialog._compared`: the subjects' keys, the translation, its part set
    larger) the take clicks: the row of *subject*, where its translation is not the program's line *before* (spaces
    aside) - its index and translation; else None and the row's translation ("" where no row is the subject's)."""
    row = next((i for i, (keys, _text, _large) in enumerate(rows) if subject in keys), None)
    answer = "" if row is None else str(rows[row][1]).strip()
    if not answer or " ".join(answer.split()) == " ".join(str(before or "").split()):
        return None, answer
    return row, answer


def act_compare(stage: Stage, scene: str) -> Iterator[Any]:
    """The compare beat's take (`COMPARE_STEPS`)."""
    iv, notes = stage.iv, stage.notes
    take: dict[str, Any] = notes.extra.setdefault(COMPARE_SCENE, {})
    target = drawn_target(notes.page, COMPARE_BOX, COMPARE_SIDE)
    if target is None:
        raise iv.SceneFailed("no page found on the screen")
    notes.box("regions", scene, "target", target)
    (ox, oy), (cx, cy) = stage.origin(), stage.copy_xy()
    line = (target[0] + cx - ox, target[1] + cy - oy, target[2] + cx - ox, target[3] + cy - oy)
    hit = line_box(stage.boxes(), line)
    region = None if hit is None else region_at(stage, hit[1])
    if hit is None or region is None:
        raise iv.SceneFailed("no translated region where the line is (COMPARE_BOX)")
    index, box = hit
    before = str(getattr(region, "translated_text", "") or "").strip()
    take["index"] = index
    take["answer_before"] = answer_of(before, COMPARE_ANSWER_MOST)
    notes.box("regions", scene, "region", stage.page_to_copy(box))
    lettered = [stage.page_to_copy(r.bbox) for r in stage.regions()]  # (the cuts of the page run through none of them:
    # `clean_crop`; the editor is kept off the page's cut as the video makes it)
    for each in lettered:
        notes.box("regions", scene, "lettered", each)

    def close_of(line: Sequence[float]) -> tuple[float, float, float, float]:
        return compare_close(line, [b for b in lettered if b is not None], notes.page)

    yield from stage.glide(stage.park(), 0.5)
    # the page as the viewer shows it, the line as the program translated it
    yield from reader_mode(stage, True)
    yield 0.6
    notes.beat(scene, "before")
    yield 0.6
    notes.beat(scene, "translated")
    yield COMPARE_HOLD_S[0]
    yield from reader_mode(stage, False)
    notes.beat(scene, "editing")
    yield 0.6
    # its region editor (the line's box as editing shows it again)
    hit = line_box(stage.boxes(), line)
    if hit is None:
        raise iv.SceneFailed("no box over the line once editing again")
    index, box = hit
    editor = yield from open_editor(stage, index, box, lambda: notes.beat(scene, "double"))
    if getattr(editor, "compare_btn", None) is None:
        raise iv.SceneFailed("the region editor has no Compare")
    subject_before = editor._subject()
    take["subject_before"] = subject_before
    editor_in_sight(stage, editor, box, editor.subject_box, close_of, COMPARE_SCENE)
    yield 0.4
    notes.box("cuts", scene, "editor", stage.widget_copy(editor))
    notes.box("cuts", scene, "subject", subject_cut(stage, editor))
    notes.beat(scene, "opened")
    yield COMPARE_OPEN_S
    # Compare: the line asked once with each subject, the rows under the Subject row
    in_box = editor.text.get("1.0", "end").strip()
    notes.beat(scene, "compare_go")
    yield from stage.click_widget(editor.compare_btn, 0.5)
    asked = time.monotonic()
    notes.beat(scene, "compare")
    # (asking: at once where the line has its Japanese; once it is read where it has none yet, `_ask_after`; then the
    # answers, or none where the model cannot be asked)
    yield from stage.wait(lambda: not editor.winfo_exists() or editor._asking is not None
                          or getattr(editor, "_ask_after", None) is None, DRAWN_WORK_S, "Compare asking")
    yield from stage.wait(lambda: not editor.winfo_exists() or editor._asking is None, DRAWN_WORK_S,
                          "Compare's rows")
    if not editor.winfo_exists():
        raise iv.SceneFailed("the region editor closed while Compare asked")
    take["compare_s"] = round(time.monotonic() - asked, 1)
    rows = list(editor._compared)
    take["rows"] = len(rows)
    take["row_subjects"] = [list(keys) for keys, _text, _large in rows]
    take["wanted"] = COMPARE_SUBJECT
    wanted, answer = wanted_row(rows, before)
    take["answer_wanted"] = answer_of(answer, COMPARE_ANSWER_MOST)
    if not rows:
        take["model_error"] = int(bool((getattr(editor, "answer", None) or {}).get("error")))
        raise iv.SceneFailed("Compare listed no rows: the model was not asked or gave no answer")
    if wanted is None:
        raise iv.SceneFailed(f"Compare gave the subject {COMPARE_SUBJECT} no translation other than the program's "
                             f"line: choose another line (COMPARE_BOX)")
    editor_in_sight(stage, editor, box, editor.compare_frame, close_of, COMPARE_SCENE)
    notes.box("cuts", scene, "rows", rows_cut(stage, editor))
    notes.beat(scene, "compared")
    yield COMPARE_ROWS_S
    # the right subject's row clicked (on its translation, the rows still in sight; the row's button's own action):
    # the row marked, its translation in the box, the Subject list set to its subject
    notes.box("cuts", scene, "pick_rows", rows_cut(stage, editor))
    radio = editor._compare_radios[wanted]
    said = next(iter(editor.compare_frame.grid_slaves(row=wanted, column=2)), None)  # (the row's translation)
    shown = stage.serial()
    notes.beat(scene, "pick_go")
    yield from stage.click_widget(said if said is not None else radio, 0.5, radio.invoke)
    notes.beat(scene, "picked")
    now = editor.text.get("1.0", "end").strip()
    take["row_taken"] = wanted
    take["answer_taken"] = answer_of(now, COMPARE_ANSWER_MOST)
    take["box_changed"] = int(now != in_box)
    take["subject_after"] = editor._subject()
    take["subject_changed"] = int(take["subject_after"] != subject_before)
    yield COMPARE_PICKED_S  # (the row marked, the Subject list showing its subject, the pointer on it: seen)
    # the translation's box, scrolled into sight only now where the editor is too short to show it with the rows
    notes.box("cuts", scene, "text", editor_in_sight(stage, editor, box, editor.text, close_of, COMPARE_SCENE))
    notes.beat(scene, "taken")
    yield from page_follows(stage, shown, "pick", "followed", scene=COMPARE_SCENE)
    take["page_followed"] = int("pick" not in take.get("not_followed", []))
    # (Save's moment is shown from just before its press: pressed once the moments before it, as the beat shows them
    # one after another, have ended - a page that followed at once shows its moment after the box's, later)
    k = [beat for beat, *_rest in COMPARE_SHOW].index("save")
    end = shown_until(notes.beats.get(scene, {}), COMPARE_SHOW[:k])
    yield max(COMPARE_AFTER_S, (end + COMPARE_SHOW[k][1] - now_ms()) / 1000.0 - COMPARE_SAVE_GO_S + 0.2)
    # Save, then the finished page as a reader sees it
    yield from editor_saved(stage, editor, scene, take)
    after = region_at(stage, box) or getattr(editor, "region", None)  # (the page's region, else the editor's)
    take["answer_after"] = answer_of(getattr(after, "translated_text", "") if after is not None else "",
                                     COMPARE_ANSWER_MOST)
    take["subject_saved"] = str(getattr(after, "subject", "") or "") if after is not None else ""
    yield from finished_page(stage, scene, take, COMPARE_HOLD_S[1])


def compare_program(notes: Notes) -> Callable[[Any, Any], Iterator[Any]]:
    """The compare beat's recording (`act_compare`, `COMPARE_STEPS`) on the first screen, editing; one scene, which
    must not fail (`beat_program`)."""
    return beat_program(notes, COMPARE_SCENE, act_compare)


# The light beat's takes (`features-record --beat light`, the GPU's; `--beat light-cpu`, the processor's, one turn):
# Reader mode, the stand-in sharp from the start (no wait of the viewer's in the figures). Their pages:
# series 1, the one the published videos show (the README credits it), from page 2 at the stand-in's size (1500x900:
# screens of two pages, paired from --first, the first of a pair on the right); the start's screen 2-3 is translated
# before the take and never shown (each turn is shown from its new screen's first picture). Both takes turn once to
# 4-5 (the card's figures, of the same page turn). The GPU's then turns fast past 6-7 and 8-9 to 10-11 and back to 8-9
# and 6-7 - the screens the other beats' recordings of that series show: the feature run's (its default --first, 4)
# and the three the background beat turns past, as this one does (6-7 and 8-9 for 0.9 s, 10-11 translated) - and no
# other.
LIGHT_SERIES, LIGHT_FIRST = 1, 2  # --series and --first of the light takes when they are not given
LIGHT_SCRIPT = ("h1", "n", "h2", "n", "w900", "n", "w900", "n", "h3", "p", "h4", "p", "h5")  # the GPU take's stand-in:
# one turn; three fast ones, the first two screens on show 0.9 s (a page the viewer showed for 0.8 s or more goes on
# in the background, as the background beat's are); two back
LIGHT_CPU_SCRIPT = ("h1", "n", "h2")  # the processor's take: the one turn
LIGHT_FAST = 3  # the GPU take's fast turns (the last one's screen the page in front)
LIGHT_CPU_SETTINGS = ("ocr_runs_on=cpu", "translator_device=cpu")  # the processor's take: the program's own settings
# for the OCR readers and the translation program (both the settings file's alone); the inpainting and the layout model
# follow whether the computer has a GPU, which has no setting: the take hides the card from the program as on a
# computer without one (CUDA_VISIBLE_DEVICES=-1 in the recorder's process before the window starts, standin_e2e's way
# to a computer without a GPU), and fails where any part was placed on the GPU all the same
LIGHT_PAGE_S = DRAWN_WORK_S  # a screen not lettered within this long fails the take (a slow computer's processor)
LIGHT_DRAIN_S = 300.0  # the pages turned past done within this long, or the take fails
LIGHT_NONE_MS = 3000.0  # no page turned past counted this long after the page in front was done: none went behind
LIGHT_REST_S = SPEED_REST_S  # the window at rest before each turn and after the last page
LIGHT_STEPS = (  # what the GPU take does, in its order (`features-record --beat light --dry` lists it)
    ("first_page", "the stand-in's first screen translated (the models loaded), Reader mode, the window at rest"),
    ("watch", "the card's size read (NVIDIA's driver library) and Windows' per-process card memory sampled every "
              "second, as tools/gpu_room_bench.py reads them; with no NVIDIA card nothing is read and the video shows "
              "no card memory"),
    ("single", "one screen turned by the stand-in (its hold let go) and waited for lettered (LIGHT_PAGE_S at the most, "
               "else the take fails), its regions counted, the window at rest LIGHT_REST_S"),
    ("fast", "three screens turned by the stand-in, the first two on show 0.9 s each, the third - the page in front - "
             "waited for lettered, its regions counted; the right pane's counts of the pages turned past noted until "
             "they are done (LIGHT_DRAIN_S at the most), or none was counted LIGHT_NONE_MS after the page in front"),
    ("back", "two screens turned back, each waited for lettered and its regions counted, the window at rest between"),
    ("placement", "where the program placed its work: the OCR readers, the translator and the page's models "
                  "(`ui.seethrough._readers_at`, `ui.trouble.engine_compute`, `render.artwork.has_cuda`)"),
    ("notes", "per turn its role, the stand-in's sharp frame of it, the first bubble and the page done as the window "
              "showed them (standin_e2e's turn rows) and the regions; the right pane's counts, and its stack of the "
              "pages in play with each picture kept (its box in the copy's pixels and its cards' states, where it "
              "changed); the most card memory "
              "of this process and of the translation program it started (dedicated, MiB) and the card's size; what "
              "the figures bear out (`light_claims`); numbers only"),
)
LIGHT_CPU_STEPS = (  # the processor's take (`--beat light-cpu --dry`)
    ("hidden", "the card hidden from the program (CUDA_VISIBLE_DEVICES=-1 in this process, before the window "
               "starts) and its settings ocr_runs_on and translator_device set to cpu"),
    ("first_page", "the stand-in's first screen translated (the models loaded), Reader mode, the window at rest; the "
                   "take fails where the program placed any part on the GPU"),
    ("single", "one screen turned by the stand-in and waited for lettered (LIGHT_PAGE_S at the most, else the take "
               "fails), its regions counted, the window at rest LIGHT_REST_S (its pictures recorded throughout, as "
               "the GPU take's)"),
    ("notes", "the turn's sharp frame, first bubble and page done (standin_e2e's turn rows), its regions and the "
              "placement; no card memory; numbers only"),
)


def light_screens(first: int, size: str) -> dict[str, Any]:
    """The light takes' screens: the one the stand-in opens on, the single turn's, the fast turns' (the last the page
    in front) and the turns back's - pairs of pages from *first* where the window is wider than high (the stand-in's
    own rule), else single pages."""
    per = 2 if back_at(size) == 2 else 1

    def screen(k: int) -> list[int]:
        return [first + per * k + j for j in range(per)]

    return {"start_screen": screen(0), "single": screen(1), "fast": [screen(k) for k in range(2, 2 + LIGHT_FAST)],
            "back": [screen(LIGHT_FAST), screen(LIGHT_FAST - 1)]}


LIGHT_PANE_AT = (1500, 900, 1076, 758, 188, 573)  # the 2.9.0 GPU takes at the stand-in's 1500x900: the spread's
# width and height in the copy, the right pane's width (the room beside the spread) and its height (`light_pane`)
LIGHT_PANE_PAGES = 6  # the pages of the sitting the column has there (the take's: the page on show, five more)


def light_pane(size: str, dpi: float = 96.0) -> dict[str, Any]:
    """The right pane a light take's stand-in of *size* gives, estimated from LIGHT_PANE_AT (no window): the
    window's height goes to the page's (the stand-in fits a spread, or a single page where the window is not wider
    than high, to the height), the page's width with it by its shape, and what is left beside it to the pane's room
    (half of it each side) - the pane as wide as that room up to `panes.INDICATORS_W`; the pane as high as the steady
    band (`seethrough.steady_box`'s share of the height, less its gaps). With the state, the pages left and the
    foot's rows as the window gives them (`ui.seethrough.state_row`, `left_row`, `foot_rows`' words), the column as
    `panes.render_column` fits it (LIGHT_PANE_PAGES pages of the sitting): how many pages it shows whole, whether it
    scrolls, how large the pictures are and where their states are."""
    from taslation import panes as pn
    from taslation import seethrough as st
    from taslation.frames import Thumb
    from taslation.ui import seethrough as ui

    w, h = (int(v) for v in str(size).lower().split("x"))
    at_w, at_h, page_w, page_h, room_at, high_at = LIGHT_PANE_AT
    spread = back_at(size) == 2
    shape = page_w / page_h / (1 if spread else 2)
    tall = page_h + (h - at_h)
    wide = min(shape * tall, page_w + (w - at_w) + (room_at - 2 * pn.GAP) * 2)
    room = room_at + ((w - at_w) - (wide - (page_w if spread else page_w / 2))) / 2
    width = int(max(0, min(pn.scaled(pn.INDICATORS_W, dpi), room)))
    height = int(round(high_at + (1.0 - st.STEADY_TOP - st.STEADY_BOTTOM) * (h - at_h)))
    out: dict[str, Any] = {"estimated_from": f"the 2.9.0 takes at {at_w}x{at_h}: pane {room_at} x {high_at} px",
                           "width_px": width, "height_px": height}
    if width < pn.scaled(120, dpi):
        out["column"] = "the pane too narrow for the column's pictures: give the stand-in more width"
        return out
    rows = [pn.Row(ui.STATE_ROW, ui.STATE_BEHIND, "text", lines=ui.FOOT_LINES, alike=ui.STATES_SAID),
            pn.Row(ui.LEFT_ROW, ui.LEFT_PAGES_TIME.format(n=2, time=ui.time_left(25)), "text", lines=ui.FOOT_LINES,
                   alike=(ui.LEFT_PAGES_TIME.format(n=888, time=ui.time_left(3555)), ui.LEFT_NONE))]
    foot = [pn.Row("", ui.PROGRESS.format(done=22, total=22), "text", lines=ui.FOOT_LINES,
                   alike=(ui.PROGRESS.format(done=888, total=888),)),
            pn.Row("", "Reader mode", "text", lines=ui.FOOT_LINES, alike=(ui.MODE_EDITING, "Reader mode")),
            pn.Row("", ui.TRANSLATOR_AT["gpu"], "text", lines=ui.FOOT_LINES,
                   alike=(ui.TRANSLATOR_NOT_YET, *ui.TRANSLATOR_AT.values(), *ui.TRANSLATOR_READERS_AT.values())),
            pn.Row("", "Viewer: Stand-in reader", "text", lines=1),
            pn.Row("", ui.BOOK_PAGES.format(n=23), "text", lines=1),
            pn.Row("", "English · Stand-in sample", "text", lines=1, spare=True)]
    thumb = Thumb(int(round(shape * 120)), 120, bytes(int(round(shape * 120)) * 120 * 3))
    pages = tuple(pn.Card(thumb, "waiting", "paused") for _ in range(LIGHT_PANE_PAGES))
    rows.append(pn.Row("", "", "stack", cards=pages, alike=ui.stack_words_alike(22)))
    picture = pn.render_column([], rows, foot, width, height, "en", dpi, pn.DARK)
    if picture is None or picture.stack is None:
        out["column"] = "none: no room for the column"
        return out
    scroll = picture.scroll
    if scroll is None:
        whole = len(pages)
    else:
        view = scroll.view[3] - scroll.view[1]
        whole = sum(1 for nxt in (*scroll.tops[1:], scroll.content) if nxt - pn.scaled(pn.PAGE_GAP, dpi) <= view)
    face = pn.font("en", pn.scaled(pn.FONT_PX, dpi))
    fitted = pn.fit_column(rows[-1], width, dpi, face, picture.stack[3] - picture.stack[1])
    out["column"] = (f"the page on show and {whole - 1} more whole of {len(pages)} pages in play"
                     + (", the column scrolling for the rest" if scroll is not None else "")
                     + f"; their states {fitted.states_at} the pictures")
    out["picture_px"] = [round(fitted.page_h * thumb.w / thumb.h), fitted.page_h]  # (each page's picture)
    return out


def light_dry(args: argparse.Namespace) -> dict[str, Any]:
    """What `features-record --beat light` (or ``light-cpu``) would do, without a window: the pages, the take's steps
    and the video's moments - for a look before a recording."""
    series, first = recorder_page(args)
    screens = light_screens(first, args.standin_size)
    cpu = args.beat == LIGHT_CPU
    out: dict[str, Any] = {
        "beat": args.beat, "series": series, "first": first, "standin_size": args.standin_size,
        "right_pane": light_pane(args.standin_size),
        "start_screen": screens["start_screen"], "single": screens["single"], "mode": "Reader mode",
        "settings": list(LIGHT_CPU_SETTINGS if cpu else ()),
        "environment": {"CUDA_VISIBLE_DEVICES": "-1"} if cpu else {},
        "script": list(LIGHT_CPU_SCRIPT if cpu else LIGHT_SCRIPT), "first_page_limit_s": DRAWN_FIRST_S,
        "page_limit_s": LIGHT_PAGE_S, "rest_s": LIGHT_REST_S,
        "steps": [{"step": s, "does": what} for s, what in (LIGHT_CPU_STEPS if cpu else LIGHT_STEPS)]}
    card = {"moment": "card", "seconds": LIGHT_CARD_S,
            "shows": "the takes' figures from their notes, a column each (light-card draws it alone)"}

    def scene(key: str, **more: str) -> dict[str, Any]:
        return {"moment": "scene card", "seconds": LIGHT_SCENE_S, "title": SAID[key].text, **more}

    out["with_both_takes"] = {  # (the beat made from this take and the other one: `light_sbs`)
        "card": "none: the beat opens on scene 1's card; the card memory under the GPU take's window in scene 2",
        "scene_1": SAID["light_scene_sbs"].text,
        "sides": [SAID["light_col_gpu"].text, SAID["light_col_cpu"].text],
        "from": "the same moment after each one's turn: the later of the two first pictures of the new screen",
        "to": f"each its screen done + {LIGHT_HOLD_S:g} s, then held; the scene {LIGHT_SBS_READ_S:g} s after the "
              f"later one", "speed": "real time, never cut",
        "words": [SAID["light_sbs_same"].text, SAID["light_sbs_gpu"].text, SAID["light_sbs_cpu"].text,
                  SAID["light_sbs_cpu_done"].text],
        "unless": "the GPU take's single turn does not agree with the README's figures (light_claims' reading_pace): "
                  + SAID["light_sbs_gpu_plain"].text,
        "turns_back": LIGHT_BACKS_BOTH}

    if cpu:
        out["video"] = [{**card, "column": SAID["light_col_cpu"].text}, scene("light_scene_cpu"),
                        {"moment": "processor", "pages": screens["single"], "from": "the first picture of its new screen",
                         "to": f"its page done + {LIGHT_HOLD_S:g} s", "speed": "real time, never cut inside the turn",
                         "label": SAID["light_col_cpu"].text,
                         "marks": [SAID["light_cpu_first"].text, SAID["light_cpu_alone"].text,
                                   SAID["light_cpu_read"].text, SAID["light_cpu_two"].text]},
                        {"moment": "end", "seconds": LIGHT_END_S, "shows": "the turn's last picture, still"}]
        out.update(beat_s="the card's seconds + the scene's card + the turn's + the end's (+ the GPU take's scenes "
                          "where it is given)", end_card_s=FEATURES_END_S)
        return out
    out.update(fast=screens["fast"], front=screens["fast"][-1], back=screens["back"], drain_limit_s=LIGHT_DRAIN_S)
    out["video"] = [
        {**card, "column": SAID["light_col_gpu"].text,
         "single": f"its single turn ({screens['single']}): the card's figures, not shown"},
        scene("light_scene_fast", unless="the figures do not bear it out (light_claims): "
                                         + SAID["light_scene_fast_plain"].text),
        {"moment": "fast", "pages": screens["fast"], "from": "the first fast turn's new screen",
         "to": "the page in front done", "speed": "real time",
         "inset": SAID["light_inset"].text + ": the right pane's column of the pages in play, cut from the take's "
                                             "pictures where it noted the column's box",
         "words": [SAID["light_stack_wait"].text, SAID["light_stack_follow"].text, SAID["light_stack_done"].text],
         "unless": "the stack does not show it at that moment: " + SAID["light_part_fast"].text},
        {"moment": "behind", "from": "the page in front done", "to": f"the last page passed done + {LIGHT_HOLD_S:g} s",
         "speed": "real time",
         "cut": f"only where the video would run past {LIGHT_VIDEO_MOST_S:g} s: from {LIGHT_BEHIND_SHOW_S:g} s after "
                f"the page in front done to {LIGHT_BEHIND_TAIL_S:g} s before the last page passed done at the most, "
                f"its seconds said ({SAID['light_later'].text})"},
        *[{"moment": f"back {k}", "pages": screen, "from": "the first picture of its new screen",
           "to": f"its page done + {LIGHT_HOLD_S:g} s", "speed": "real time", "caption": SAID["light_part_back"].text,
           "unless": "the figures do not bear it out (light_claims)"}
          for k, screen in enumerate(screens["back"], start=1)],
        {"moment": "end", "seconds": LIGHT_END_S, "shows": "the last screen's last picture, still"}]
    out.update(beat_s="the takes': the card's seconds + each scene's card + each shown part's + the end's (the "
                      "processor take's scene first where it is given)", end_card_s=FEATURES_END_S)
    return out


def placement_of(app: Any) -> dict[str, str]:
    """Where the window placed its work (its own state, as its placement lines say): the OCR readers ("gpu", "cpu"; ""
    not yet placed), the translator ("gpu", "cpu"; "" not known) and the page's models, the inpainting and the layout
    model ("gpu" where the program has a CUDA GPU to put them on, else "cpu")."""
    out = {"readers": "", "translator": "", "page_models": ""}
    with contextlib.suppress(Exception):
        from taslation.ui.seethrough import _readers_at

        out["readers"] = _readers_at(app)
    with contextlib.suppress(Exception):
        from taslation.ui.trouble import engine_compute

        out["translator"] = engine_compute(getattr(app, "settings", None))
    with contextlib.suppress(Exception):
        from taslation.render.artwork import has_cuda

        out["page_models"] = "gpu" if has_cuda() else "cpu"
    return out


def ran_on_of(placed: dict[str, str]) -> str:
    """"gpu" where any of the work was placed on the GPU, "cpu" where it all was on the processor, "" not known."""
    values = {str(v or "") for v in placed.values()}
    return "gpu" if "gpu" in values else "cpu" if "cpu" in values else ""


def hide_gpu() -> str | None:
    """The card hidden from this process's CUDA from now on (CUDA_VISIBLE_DEVICES=-1; the translation program it
    starts inherits it), as on a computer without a GPU: the processor's take. Refused where torch is loaded already
    (its CUDA may have seen the card). The value before, to put back."""
    if "torch" in sys.modules:
        raise SystemExit("the processor's take hides the GPU before torch is loaded: run it in a process of its own")
    before = os.environ.get("CUDA_VISIBLE_DEVICES")
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    return before


def show_gpu(before: str | None) -> None:
    if before is None:
        os.environ.pop("CUDA_VISIBLE_DEVICES", None)
    else:
        os.environ["CUDA_VISIBLE_DEVICES"] = before


def light_watch() -> tuple[int, Any] | None:
    """The card's size (MiB) and Windows' per-process card memory sampled from now on, as tools/gpu_room_bench.py
    reads them (NVIDIA's driver library, `gpu_room_bench.Card`; the counters, `gpu_room_bench.ProcessWatch`); None
    where no NVIDIA card can be read (the processor's take: no card memory). The card's name is never read."""
    import gpu_room_bench as grb

    try:
        card = grb.Card()
    except (OSError, AttributeError):  # (no NVIDIA driver library, or no Windows)
        return None
    try:
        total = int(card.memory()[0])
    finally:
        card.close()
    try:
        return total, grb.ProcessWatch()
    except OSError:
        return total, None


def own_engines() -> set[int]:
    """The translation programs this process started (their numbers): the processes named as the engine in its tree."""
    import gpu_room_bench as grb
    import standin_viewer as sv

    table = sv.process_names()
    tree = sv.process_tree(os.getpid(), [(pid, parent) for pid, parent, _name in table])
    return {pid for pid, _parent, name in table if pid in tree and Path(name).stem.lower() == grb.ENGINE_NAME}


def light_memory(samples: Sequence[tuple[float, dict[int, tuple[str, int, int]]]], python: int, engines: Iterable[int],
                 start_s: float, end_s: float, card_mib: int | None) -> dict[str, Any]:
    """The most dedicated card memory (MiB) TASlation's own processes used at once while the take turned its pages:
    of the samples (`gpu_room_bench.parse_counter_lines`: wall s, {process: (name, dedicated, shared MiB)}) from
    *start_s* to *end_s*, the sum of *python*'s (this process: the readers, the layout model, the inpainting) and the
    *engines*' (the translation program it started); the most of each alone too, how many samples there were, and the
    card's size. None where nothing was read."""
    engines = set(int(p) for p in engines)
    rows = [s for t, s in samples if start_s <= t <= end_s]
    out: dict[str, Any] = {"card_mib": None if card_mib is None else int(card_mib), "peak_mib": None,
                           "python_mib": None, "engine_mib": None, "samples": len(rows), "engines": len(engines)}
    if card_mib is None or not rows:
        return out
    mine = [(s.get(python, ("", 0, 0))[1], sum(s[p][1] for p in engines if p in s)) for s in rows]
    peak = max(a + b for a, b in mine)
    if peak <= 0:
        return out
    out.update(peak_mib=int(peak), python_mib=int(max(a for a, _b in mine)), engine_mib=int(max(b for _a, b in mine)))
    return out


def light_drained(rows: Sequence[Sequence[float]], since: float, now: float) -> bool:
    """Whether the pages turned past are done, by the right pane's counts (*rows*: [ms, pages, lines]): its last count
    is none, and pages were counted before - or none was counted at all LIGHT_NONE_MS after *since* (the page in
    front done)."""
    if not rows or rows[-1][1] or rows[-1][2]:
        return False
    return any(r[1] or r[2] for r in rows) or now - since >= LIGHT_NONE_MS


def light_program(notes: Notes, holder: dict[str, Any], beat: str = LIGHT_SCENE
                  ) -> Callable[[Any, Any], Iterator[Any]]:
    """A light take (`LIGHT_STEPS`; `LIGHT_CPU_STEPS` for *beat* ``light-cpu``), Reader mode, the stand-in sharp
    from the start: the first screen translated and the window at rest, the card's memory watched (`light_watch`, the
    GPU's take), one turn let go and its screen waited for lettered; in the GPU's take then the three fast turns
    (`LIGHT_SCRIPT`: the stand-in turns them itself, 0.9 s apart) and the page in front waited for lettered, the
    pages turned past for done (the right pane's counts, as the background beat reads them), and two turns back, each
    waited for lettered. A screen not lettered within LIGHT_PAGE_S fails the take, and says which. Each screen's
    regions are counted once it is done (its result's, memory only), the translation programs this process started
    looked up, and where the window placed its work noted; the processor's take fails where any of it was placed on
    the GPU. `light_meta` times the turns."""

    def program(director: Any, run: Any) -> Iterator[Any]:
        stage = Stage(director, run, notes)
        iv, app = stage.iv, stage.app
        holder["director"] = director
        yield from stage.first_page(DRAWN_FIRST_S)
        yield 2.0
        run.crop_top = iv.crop_of(director)
        run.on.set()
        take = notes.extra.setdefault(LIGHT_SCENE, {})
        counts: dict[str, int] = {}
        backlog: list[list[float]] = []
        stacks: list[list[Any]] = []
        take.update(take=beat, regions=counts, backlog=backlog)
        if beat == LIGHT_SCENE:
            take["stack"] = stacks
            keep = run.keep

            def kept(t: float, copy: Any, point: Any, area: Any, over: Any, started: float) -> None:
                """Each picture kept, the right pane's stack noted with it where it changed (`stack_now`: its box
                in the copy's pixels, [] while none shows, and its cards' states)."""
                keep(t, copy, point, area, over, started)
                with contextlib.suppress(Exception):
                    box, states, more = stack_now(app, over)
                    where = [] if box is None else [round(box[0] - area[0], 1), round(box[1] - area[1], 1),
                                                    round(box[2] - area[0], 1), round(box[3] - area[1], 1)]
                    if not stacks or stacks[-1][1:] != [where, states, more]:
                        stacks.append([round(t, 1), where, states, more])

            run.keep = kept
        holder["engines"] = set()
        holder["watch"] = light_watch() if beat == LIGHT_SCENE else None
        run.begin(LIGHT_SCENE)

        def sample() -> bool:  # (the right pane's counts of the pages turned past: pages, lines)
            model = getattr(getattr(app, "_side", None), "model", None)
            told = getattr(model, "backlog", None)
            if told is not None:
                row = [int(getattr(told, "pages", 0) or 0), int(getattr(told, "lines", 0) or 0)]
                if not backlog or backlog[-1][1:] != row:
                    backlog.append([round(now_ms(), 1), *row])
            return True

        def drawn(since: int, why: str) -> list[float]:
            return [float(e["recv"]) for e in director.events[since:] if e.get("ev") == "draw" and e.get("why") == why]

        def lettered(name: str, hold: int, why: str, turns: int, what: str) -> Iterator[Any]:
            """Hold *hold* let go (*turns* turns made by the stand-in), the last screen waited for lettered."""
            first = iv.final_set(stage.over())
            before = first.serial if first is not None else None
            prior = getattr(app, "last_result", None)
            since = len(director.events)
            notes.beat(LIGHT_SCENE, f"{name}_asked")
            iv.release_hold(director, hold)
            yield from stage.wait(lambda: sample() and len(drawn(since, why)) >= turns, 20.0, f"the stand-in's {what}")
            yield from stage.wait(lambda: sample() and iv.page_done(director, stage.over(), before), LIGHT_PAGE_S,
                                  f"{what}: its screen lettered within {LIGHT_PAGE_S:g} s")
            yield from stage.wait(lambda: sample() and getattr(app, "last_result", None) is not prior, 10.0,
                                  f"{what}: its result in the window")
            counts[name] = len(stage.regions())
            notes.beat(LIGHT_SCENE, f"{name}_done")
            with contextlib.suppress(Exception):
                holder["engines"] |= own_engines()

        try:
            if beat == LIGHT_CPU:
                placed = placement_of(app)
                if any(v == "gpu" for v in placed.values()):
                    raise iv.SceneFailed(f"the processor's take placed work on the GPU: {placed}")
            with contextlib.suppress(Exception):
                holder["engines"] |= own_engines()
            yield LIGHT_REST_S
            yield from lettered("single", 1, "next", 1, "single turn")
            yield LIGHT_REST_S
            if beat == LIGHT_SCENE:
                yield from lettered("front", 2, "next", LIGHT_FAST, "fast turns")
                done_at = now_ms()
                yield from stage.wait(lambda: sample() and light_drained(backlog, done_at, now_ms()), LIGHT_DRAIN_S,
                                      "the pages turned past done")
                notes.beat(LIGHT_SCENE, "behind_done")
                yield LIGHT_REST_S
                for k in (1, 2):
                    yield from lettered(f"back_{k}", 2 + k, "previous", 1, f"turn back {k}")
                    yield LIGHT_REST_S
                if not any(row[1] for row in stacks):
                    raise iv.SceneFailed("the right pane showed no stack of the pages in play (its indicators "
                                         "hidden, or no room for the pane)")
        finally:
            take["runs_on"] = placement_of(app)
        run.end(LIGHT_SCENE)
        run.on.clear()
        yield 0.2

    return program


def stack_now(app: Any, over: Any) -> tuple[tuple[float, float, float, float] | None, list[str], int]:
    """The right pane's column of the pages of the sitting as it shows now: its plate's box on the screen
    (`panes.Picture.stack` of the column shown, as `intro_video.foot_box` finds the foot; None: no column shown), its
    cards' states (the page in front first) and the pages past those shown - 0 since 2.9.0: the column scrolls, no
    page is left out (the field kept, the recordings' form unchanged) -, from the row the picture was made of (the
    window's own state: numbers and states only)."""
    if app is None or over is None:
        return None, [], 0
    memo = (getattr(app, "_see_pane_memo", None) or {}).get(str(getattr(app, "_see_right_used", "right") or "right"))
    shown = over.pane_shown("right")
    box = getattr(memo[1], "stack", None) if memo is not None else None
    if shown is None or box is None:
        return None, [], 0
    row = next((r for part in memo[0][:3] if isinstance(part, tuple) for r in part
                if getattr(r, "kind", "") == "stack"), None)
    states = [str(getattr(card, "state", "")) for card in getattr(row, "cards", ())]
    return ((shown[0] + box[0], shown[1] + box[1], shown[0] + box[2], shown[1] + box[3]), states,
            int(getattr(row, "more", 0) or 0))


def light_meta(notes: Notes, holder: dict[str, Any]) -> dict[str, Any]:
    """The light take's notes for the recording (``meta["light"]``, numbers only): which take it is (``take``); per
    turn its role (`LIGHT_ROLES`), the stand-in's sharp frame of the turn (``turn_t``, on this process's clock), the
    ms from it to the first bubble lettered and to the page done as the window showed them (standin_e2e's turn rows,
    `standin_e2e.turn_rows`: the window's own display records, not pixels; ``first_ms``, ``done_ms``, and the moments
    ``first_t``, ``done_t``), the regions translated, whether the screen showed two pages; the right pane's counts of
    the pages turned past (``backlog``) and its stack of the pages in play (``stack``: [t, box in the copy's pixels or
    [], the cards' states, the pages past those shown] each time it changed, `stack_now`) and the moments the page in
    front and they were done; the card memory
    (`light_memory`, from the single turn to a second after the last page done; the sampler stopped here); where the
    window placed its work (``runs_on``) and so where the take ran (``ran_on``: "gpu", "cpu"); what its figures bear
    out (``claims``, `light_claims`: the video says no more). Kept in *holder* too (``light``) for the printout."""
    import standin_e2e as e2e

    take = dict(notes.extra.get(LIGHT_SCENE) or {})
    kind = str(take.get("take") or LIGHT_SCENE)
    counts = dict(take.get("regions") or {})
    placed = dict(take.get("runs_on") or {})
    beats = notes.beats.get(LIGHT_SCENE, {})
    out: dict[str, Any] = {"take": kind, "turns": [], "backlog": [list(r) for r in take.get("backlog") or []],
                           "stack": [list(r) for r in take.get("stack") or []],
                           "front_done_t": beats.get("front_done"), "behind_done_t": beats.get("behind_done"),
                           "runs_on": placed, "ran_on": ran_on_of(placed)}
    director = holder.get("director")
    if director is not None:
        events = list(director.events)
        lat = [e["recv"] - e["t"] for e in events]
        offset = min(lat) if lat else 0.0
        end = now_ms()
        turns = [t for t in e2e.turns_of(events, offset, end) if t.get("why") in ("next", "previous")]
        roles = LIGHT_ROLES[kind]
        backs = 0
        for k, (turn, row) in enumerate(zip(turns, e2e.turn_rows(turns, director.notes, end))):
            role = roles[k] if k < len(roles) else "more"
            if role == "back":
                backs += 1
            name = f"back_{backs}" if role == "back" else role
            sharp = turn["sharp_t"] if turn["sharp_t"] is not None else turn["soft_t"]
            first, done = row.get("first_lettered_ms"), row.get("finished_ms")
            if role == "fast":
                done = None  # (turned past before its page was done: never a page done of its own)
            spread = int(bool(turn["screen"][1]))
            out["turns"].append({"k": k + 1, "role": role, "turn_t": round(float(sharp), 1), "first_ms": first,
                                 "done_ms": done,
                                 "first_t": None if first is None else round(float(sharp) + float(first), 1),
                                 "done_t": None if done is None else round(float(sharp) + float(done), 1),
                                 "regions": int(counts.get(name, 0)), "spread": spread,
                                 "screen": [int(turn["screen"][0]), spread]})
    watch = holder.pop("watch", None)
    samples: list[Any] = []
    if watch is not None and watch[1] is not None:
        samples = watch[1].samples()
        watch[1].close()
    dones = [float(v) for name, v in beats.items() if name.endswith("_done")]
    start = beats.get("single_asked")
    if watch is None or start is None or not dones:
        out["memory"] = light_memory([], os.getpid(), (), 0.0, 0.0, None if watch is None else watch[0])
    else:
        out["memory"] = light_memory(samples, os.getpid(), holder.get("engines") or (), float(start) / 1000.0,
                                     max(dones) / 1000.0 + 1.0, watch[0])
    single = light_turns_of(out, "single")
    out["claims"] = light_claims(light_figures(out)) if single and light_screen(single[0]) else {}
    holder["light"] = out
    return {LIGHT_SCENE: out}


def light_take(out: dict[str, Any] | None) -> dict[str, Any]:
    """What a light take did, printed by the recorder (numbers only): its notes (`light_meta`) and, where its single
    turn was lettered, the figures the card shows of it (`light_figures`). `light-card --notes` takes it as it is."""
    shown = dict(out or {})
    single = light_turns_of(shown, "single")
    if single and light_screen(single[0]):
        shown["figures"] = light_figures(shown)
    return shown


def recorder_page(args: argparse.Namespace) -> tuple[int, int]:
    """The sample's series and first page a recorder opens: --series and --first where given, else the drawn beat's
    own (DRAWN_SERIES, DRAWN_FIRST), the compare beat's (COMPARE_SERIES, COMPARE_FIRST) or the light beat's
    (LIGHT_SERIES, LIGHT_FIRST) for it, else series 1 from the intro tool's first page."""
    own = {DRAWN_SCENE: (DRAWN_SERIES, DRAWN_FIRST), COMPARE_SCENE: (COMPARE_SERIES, COMPARE_FIRST),
           LIGHT_SCENE: (LIGHT_SERIES, LIGHT_FIRST), LIGHT_CPU: (LIGHT_SERIES, LIGHT_FIRST)}.get(
        getattr(args, "beat", ""), (1, int(intro_tool().FIRST_PAGE)))
    series = getattr(args, "series", None)
    first = getattr(args, "first", None)
    return (int(series) if series is not None else own[0], int(first) if first is not None else own[1])


def record_args(out: Path, args: argparse.Namespace, fps: float = RECORD_FPS) -> argparse.Namespace:
    """The intro tool's record options for *out*, from this tool's (the stand-in's size and monitor, the browser,
    the sample's series and first page - `recorder_page` -, the models; on one of GitHub's runners the first rest's
    timeout, the tidy of the image's windows and the evidence's folder)."""
    series, first = recorder_page(args)
    argv = ["record", "--out", str(out), "--fps", str(fps), "--standin-size", args.standin_size,
            "--standin-monitor", str(args.standin_monitor), "--browser", args.browser, "--series", str(series),
            "--first", str(first)]
    if getattr(args, "back", False):
        argv += ["--standin-at", str(back_at(args.standin_size))]
    if getattr(args, "state_from", None):
        argv += ["--state-from", str(args.state_from)]
    if args.models:
        argv += ["--models", args.models]
    if getattr(args, "beside_a_running_one", False):
        argv.append("--beside-a-running-one")
    if getattr(args, "timeout", None):
        argv += ["--timeout", f"{float(args.timeout):g}"]
    if getattr(args, "tidy_runner_desktop", False):
        argv.append("--tidy-runner-desktop")
    if getattr(args, "evidence_dir", None) is not None:
        argv += ["--evidence-dir", str(args.evidence_dir)]
    return intro_tool().parse(argv)


def speed_record(args: argparse.Namespace) -> int:
    """`record`: the speed's recording (`speed_program`) into *args.out*, in the recording format `Speed` reads; its
    figures printed."""
    iv = intro_tool()
    out = check_scratch_path(args.out)
    notes, holder = Notes(), {}
    turns = int(args.turns)
    script = turn_script(turns, getattr(args, "back", False))
    plan = iv.RecordPlan(speed_program(notes, holder, turns, getattr(args, "back", False)), ("speed",),
                         script=script, editing=False,
                         chooser=False, title="the promotional video's speed (tools/promo_video.py)",
                         meta=lambda: {**notes.meta(), **speed_meta(notes, holder)})
    code = iv.record(record_args(out, args, args.fps), plan)
    if code == 0 and out.exists():
        rec = Recording(out)
        try:
            print(json.dumps({"speed": [{k: p.get(k) for k in ("first_ms", "page_ms", "bubbles", "finished")}
                                        for p in rec.pages], "figures": rec.meta.get("figures"),
                              "computer": rec.meta.get("computer")}, indent=1))
        finally:
            rec.close()
    return code


def opening_record(args: argparse.Namespace) -> int:
    """`opening-record`: the opening's real pictures (`opening_program`) into the assets file *args.out*; the
    recording made on the way deleted; numbers printed."""
    iv = intro_tool()
    out = check_scratch_path(args.out)
    if out.exists():
        raise SystemExit(f"{out} is there already: give another --out")
    raw = out.with_name(out.stem + ".recording.zip")
    if raw.exists():
        raise SystemExit(f"{raw} is there already")
    kept: dict[str, Any] = {}
    notes = Notes()
    plan = iv.RecordPlan(opening_program(kept, notes), ("before", "turn", "erase"),
                         script=turn_script(1, getattr(args, "back", False)),
                         editing=False, chooser=False, title="the promotional video's opening (tools/promo_video.py)",
                         meta=notes.meta)
    report: dict[str, Any] = {}
    try:
        code = iv.record(record_args(raw, args, args.fps), plan)
        if code != 0 or "after" not in kept or "erased" not in kept["after"]:
            report["failed"] = plan.report.get("failed") or "the page turned to was not kept"
            print(json.dumps(report, indent=1, default=str))
            return 1
        assets = opening_assets_of(kept)
        save_opening_assets(assets, out)
    finally:
        raw.unlink(missing_ok=True)  # (the pictures go on in the assets file alone)
    report.update(assets=str(out), recording_deleted=not raw.exists(), facts=assets.facts, bytes=out.stat().st_size)
    print(json.dumps(report, indent=1, default=str))
    return 0


def features_record(args: argparse.Namespace) -> int:
    """`features-record`: the feature run's recording (`feature_program`, editing), or with ``--beat background`` the
    background beat's (`behind_program`, Reader mode), or with ``--beat drawn`` the drawn beat's (`drawn_program`,
    editing), or with ``--beat compare`` the compare beat's (`compare_program`, editing), or with ``--beat light`` the
    light beat's GPU take (`light_program`, Reader mode) and with ``--beat light-cpu`` its processor's take (the same,
    one turn, the card hidden from the program and its OCR and translator set to the processor: `LIGHT_CPU_SETTINGS`;
    what a light take did printed, ``light_take``, and on a failure one line that says why), into *args.out*; with
    ``--dry`` what the drawn, the compare or a light take would do, printed, and no window."""
    iv = intro_tool()
    if getattr(args, "back", False):
        raise SystemExit("--back is the opening's and the speed's (one turn back to --first's page)")
    beats = ("background", DRAWN_SCENE, COMPARE_SCENE, LIGHT_SCENE, LIGHT_CPU)
    if args.beat not in ("", *beats):
        raise SystemExit(f"no beat {args.beat} to record (there are: {', '.join(beats)})")
    if getattr(args, "dry", False):
        dry = {DRAWN_SCENE: drawn_dry, COMPARE_SCENE: compare_dry, LIGHT_SCENE: light_dry,
               LIGHT_CPU: light_dry}.get(args.beat)
        if dry is None:
            raise SystemExit("--dry lists the drawn, the compare or a light beat's take (--beat drawn | compare | "
                             "light | light-cpu)")
        print(json.dumps(dry(args), indent=1))
        return 0
    out = check_scratch_path(args.out)
    notes = Notes()
    holder: dict[str, Any] = {}
    if args.beat in (LIGHT_SCENE, LIGHT_CPU):
        cpu = args.beat == LIGHT_CPU
        plan = iv.RecordPlan(light_program(notes, holder, args.beat), (LIGHT_SCENE,),
                             script=LIGHT_CPU_SCRIPT if cpu else LIGHT_SCRIPT, editing=False, chooser=False,
                             title=f"the promotional video's light beat, {'the processor' if cpu else 'the GPU'}'s "
                                   f"take (tools/promo_video.py)",
                             meta=lambda: {**notes.meta(), **light_meta(notes, holder)},
                             settings=LIGHT_CPU_SETTINGS if cpu else ())
        hidden = hide_gpu() if cpu else None
        try:
            code = iv.record(record_args(out, args, args.fps), plan)
        finally:
            if cpu:
                show_gpu(hidden)
            watch = holder.pop("watch", None)  # (the sampler stopped, whatever became of the run)
            if watch is not None and watch[1] is not None:
                watch[1].close()
        print(json.dumps({f"{args.beat}_take": light_take(holder.get("light"))}, indent=1))
        if code != 0:
            print(f"the {args.beat} take failed: {plan.report.get('failed') or 'see the report above'}",
                  file=sys.stderr)
        return code
    if args.beat == "background":
        plan = iv.RecordPlan(behind_program(notes), (BEHIND_SCENE,), script=BEHIND_SCRIPT, editing=False,
                             chooser=False, title="the promotional video's background beat (tools/promo_video.py)",
                             meta=notes.meta)
    elif args.beat == DRAWN_SCENE:
        plan = iv.RecordPlan(drawn_program(notes), (DRAWN_SCENE,), script=("h1",), editing=True, chooser=False,
                             title="the promotional video's drawn beat (tools/promo_video.py)", meta=notes.meta,
                             settings=DRAWN_SETTINGS)
    elif args.beat == COMPARE_SCENE:
        plan = iv.RecordPlan(compare_program(notes), (COMPARE_SCENE,), script=("h1",), editing=True, chooser=False,
                             title="the promotional video's compare beat (tools/promo_video.py)", meta=notes.meta,
                             settings=COMPARE_SETTINGS)
    else:
        plan = iv.RecordPlan(feature_program(notes), FEATURE_NEEDED, script=("h1",), editing=True, chooser=False,
                             title="the promotional video's features (tools/promo_video.py)", meta=notes.meta)
    code = iv.record(record_args(out, args, args.fps), plan)
    if notes.failed:
        print(json.dumps({"scenes_failed": notes.failed}, indent=1))
    if args.beat in (DRAWN_SCENE, COMPARE_SCENE):  # (what the take did: numbers and ids)
        print(json.dumps({f"{args.beat}_take": notes.extra.get(args.beat, {})}, indent=1))
    return code


# ---------------------------------------------------------------------------------------------------- the command line
def size_arg(text: str) -> tuple[int, int]:
    w, h = (int(v) for v in text.lower().split("x"))
    return w, h


def info(paths: Sequence[Path]) -> dict[str, Any]:
    out = {}
    for path in paths:
        rec = Recording(path)
        try:
            out[str(path)] = {"label": rec.label, "version": rec.meta.get("version"),
                              "made_up": rec.meta.get("made_up"), "pictures": len(rec.frames),
                              "seconds": round((rec.end - rec.first) / 1000, 1), "size": list(rec.size),
                              "pages": [{k: p.get(k) for k in ("k", "first_ms", "page_ms", "result_ms", "bubbles",
                                                               "finished")} for p in rec.pages],
                              "figures": rec.meta.get("figures"), "computer": rec.meta.get("computer"),
                              "kind": rec.mode, "start": start_facts(rec)}
        finally:
            rec.close()
    return out


def recorder_options(p: argparse.ArgumentParser, fps: float = RECORD_FPS) -> None:
    """The options every recorder takes: those of the stand-in run (`intro_video record`'s)."""
    iv = intro_tool()
    p.add_argument("--fps", type=float, default=fps, help="copies of the screen a second")
    p.add_argument("--standin-size", default=iv.STANDIN_SIZE, metavar="WxH")
    p.add_argument("--standin-monitor", type=int, default=iv.STANDIN_MONITOR, metavar="N")
    p.add_argument("--browser", default="auto", choices=("auto", "chrome", "edge"))
    p.add_argument("--series", type=int, default=None,
                   help=f"the sample dataset's series, by its place in the sorted list (default 1; the drawn beat's "
                        f"{DRAWN_SERIES}, the compare beat's {COMPARE_SERIES}, the light beat's {LIGHT_SERIES})")
    p.add_argument("--first", type=int, default=None,
                   help=f"its first page, from 1 (default {iv.FIRST_PAGE}; the drawn beat's {DRAWN_FIRST}, the compare "
                        f"beat's {COMPARE_FIRST}, the light beat's {LIGHT_FIRST})")
    p.add_argument("--models", default="", help="the models folder (default: TASLATION_MODELS_DIR)")
    p.add_argument("--back", action="store_true",
                   help="the stand-in opens on the screen after --first's (a book opened where it was left) and the "
                        "turn goes back to --first's: a series' first page, which no page comes before (record and "
                        "opening-record, one turn)")
    p.add_argument("--state-from", default=None, metavar="DIR",
                   help="the run's state folder begins with this scratch state folder's files: a series sheet a "
                        "reader filled in (`taslation glossary set` with TASLATION_STATE_DIR there), so that every "
                        "recording of a video letters the same words")
    p.add_argument("--beside-a-running-one", action="store_true",
                   help="record while another TASlation runs on this computer: without it the recording does not "
                        "start then (exit code 3)")
    # (a recording on one of GitHub's runners: .github/workflows/promo-record.yml; the intro tool's own options)
    p.add_argument("--timeout", type=float, default=None, metavar="S",
                   help="seconds the stand-in run waits for the window's first rest (more on a computer without a GPU)")
    p.add_argument("--tidy-runner-desktop", action="store_true",
                   help="ON GITHUB'S RUNNERS ONLY (refused elsewhere): the windows the runner image leaves minimised "
                        "as the run begins, not counted against the stand-in's place")
    p.add_argument("--evidence-dir", type=Path, default=None, metavar="DIR",
                   help="ON GITHUB'S RUNNERS ONLY (refused elsewhere): pictures of the desktop when the place is not "
                        "clean or another program's window came in front (at most two)")


def back_at(size: str) -> int:
    """With --back, the page of the stand-in's list it opens on (`standin_e2e --standin-at`): the screen after the
    first - the third page where the window shows spreads (wider than high, as the stand-in's own rule), else the
    second."""
    w, h = (int(v) for v in str(size).lower().split("x"))
    return 2 if w > h else 1


def turn_script(turns: int, back: bool = False) -> tuple[str, ...]:
    """The stand-in's script of a recorder's turns: each held until the scene lets it go (hN), then made - the next
    screen (n), or with *back* the one before (p; one turn only: the stand-in opened one screen further on)."""
    if back and turns != 1:
        raise SystemExit("--back turns one screen: back to --first's")
    return tuple(x for k in range(1, turns + 1) for x in (f"h{k}", "p" if back else "n")) + (f"h{turns + 1}",)


TURNED = ("next", "previous")  # a turn's draw of the stand-in's (why=), either way


def parse(argv: Sequence[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="promo_video", description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    rec = sub.add_parser("record", help="record the speed: pages turned on the stand-in viewer, Reader mode")
    rec.add_argument("--out", type=Path, required=True, help="the recording (a .zip in a scratch folder)")
    rec.add_argument("--turns", type=int, default=SPEED_TURNS, help="the pages (screens) turned")
    recorder_options(rec)
    op_rec = sub.add_parser("opening-record", help="record the opening's pictures (the stand-in viewer, one turn)")
    op_rec.add_argument("--out", type=Path, required=True, help="the assets file (a .zip in a scratch folder)")
    recorder_options(op_rec)
    fe_rec = sub.add_parser("features-record",
                            help="record the feature run's scenes (or --beat background | drawn | compare | light | "
                                 "light-cpu)")
    fe_rec.add_argument("--out", type=Path, required=True, help="the recording (a .zip in a scratch folder)")
    fe_rec.add_argument("--beat", default="",
                        help="background | drawn | compare | light | light-cpu: that beat's own recording (light-cpu: "
                             "the light beat's processor take, its one turn)")
    fe_rec.add_argument("--dry", action="store_true",
                        help="with --beat drawn, compare, light or light-cpu: its pages, word or line, steps and the "
                             "video's moments printed, no window")
    recorder_options(fe_rec)
    op = sub.add_parser("opening", help="the opening alone (a video's first part, or a whole video with --end-card)")
    op.add_argument("--out", type=Path, required=True)
    op.add_argument("--assets", type=Path, default=None, help="the assets file opening-record made")
    op.add_argument("--speed", type=Path, default=None, help="the speed's recording (record)")
    op.add_argument("--no-speed", action="store_true")
    op.add_argument("--sample", action="store_true", help="made-up pictures (no window, no model, no page)")
    op.add_argument("--size", type=size_arg, default=OPENING_SIZE)
    op.add_argument("--fps", type=float, default=OPENING_FPS)
    op.add_argument("--end-card", action="store_true")
    op.add_argument("--news", default="", help="a line of the end card (with --end-card)")
    op.add_argument("--stills", type=Path, default=None, help="a scratch folder for PNG stills")
    fe = sub.add_parser("features", help="the whole video: the opening, the feature run, the end card")
    fe.add_argument("--out", type=Path, required=True)
    fe.add_argument("--recording", type=Path, default=None, help="the feature run's recording (features-record)")
    fe.add_argument("--assets", type=Path, default=None, help="the opening's assets (opening-record)")
    fe.add_argument("--speed", type=Path, default=None, help="the speed's recording (record)")
    fe.add_argument("--erase-from", type=Path, default=None, metavar="ASSETS.zip",
                    help="the erase beat cut from this opening-record's assets in place of the opening's (another "
                         "page, whose lettering on the drawing shows the erase; with --assets)")
    fe.add_argument("--with", dest="with_beats", action="append", default=[], metavar="ID=RECORDING",
                    help="an optional beat with its own recording (background=REC.zip, drawn=REC.zip, "
                         "compare=REC.zip, light=REC.zip; light-cpu=REC.zip: the light beat's processor take, its "
                         "card's second column and the scene of its turn)")
    fe.add_argument("--only", action="store_true",
                    help="the beats --with names alone, each with its headline, then the end card (no opening, no "
                         "feature run: no --recording)")
    fe.add_argument("--no-opening", action="store_true")
    fe.add_argument("--no-update", action="store_true", help="(the default: the run has no update tile)")
    fe.add_argument("--sample", action="store_true", help="made-up pictures (no window, no model, no page)")
    fe.add_argument("--stills", type=Path, default=None, help="a scratch folder for a still of each beat")
    fe.add_argument("--turn-stills", type=Path, default=None, help="a scratch folder for the stills of the turns")
    fe.add_argument("--stills-only", action="store_true")
    fe.add_argument("--parts", default="", help="a,b,c: these parts only (a preview; the recording kept)")
    fe.add_argument("--bitrate", type=float, default=FEATURES_BITRATE / 1e6, help="Mbit/s")
    fe.add_argument("--profile", default="baseline", choices=("baseline", "main", "high"))
    fe.add_argument("--keep-recording", action="store_true")
    card = sub.add_parser("light-card", help="the light beat's opening card alone, as a PNG (no window)")
    card.add_argument("--out", type=Path, required=True, help="the card (NAME.png, where git ignores it or outside)")
    card.add_argument("--with", dest="with_takes", action="append", default=[], metavar="ID=RECORDING",
                      help="a light take's recording: light=LIGHT.zip, light-cpu=LIGHT-CPU.zip (its notes alone)")
    card.add_argument("--notes", action="append", default=[], metavar="ID=TAKE.json",
                      help="a light take's notes as features-record printed them: light=TAKE.json, light-cpu=...")
    card.add_argument("--sample", action="store_true", help="the made-up takes' notes (both columns)")
    ren = sub.add_parser("render", help="recordings side by side, with a stopwatch (the comparison video)")
    ren.add_argument("recordings", type=Path, nargs="+")
    ren.add_argument("--out", type=Path, required=True)
    ren.add_argument("--title", default="")
    ren.add_argument("--fmt", default="auto", choices=("auto", "mp4", "gif"))
    smp = sub.add_parser("sample", help="made-up recordings rendered side by side (no window, no model, no page)")
    smp.add_argument("--out", type=Path, required=True, help="a scratch folder")
    smp.add_argument("--fmt", default="auto", choices=("auto", "mp4", "gif"))
    inf = sub.add_parser("info", help="what recordings hold (numbers only)")
    inf.add_argument("recordings", type=Path, nargs="+")
    return ap.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse(argv)
    if args.command == "features-record" and args.dry:  # (no window: nothing to refuse)
        return features_record(args)
    if args.command in ("record", "opening-record", "features-record"):
        import standin_viewer as sv

        refused = sv.refuse_beside_running(f"promo_video {args.command}", args.beside_a_running_one)
        if refused is not None:  # (before any window: another TASlation runs on this computer)
            return refused
        return {"record": speed_record, "opening-record": opening_record,
                "features-record": features_record}[args.command](args)
    if args.command == "opening":
        report = opening_command(args)
    elif args.command == "features":
        report = features_command(args)
    elif args.command == "light-card":
        report = light_card_command(args)
    elif args.command == "render":
        recs = [Recording(p) for p in args.recordings]
        try:
            report = render(recs, check_video_path(args.out), Options(), args.title, fmt=args.fmt)
        finally:
            for rec in recs:
                rec.close()
    elif args.command == "sample":
        report = sample(args.out, args.fmt)
    else:
        report = info(args.recordings)
    print(json.dumps(report, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
