"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: screens read as the window reads them, numbers only.

For a case reproduced on pictures of the viewer's screen kept on this computer (the frames of a developer measuring
session, `taslation.devmeasure`'s ``pNNNN-frame.png``, or any folder of screen pictures): each picture is taken as
the viewer's frame at its own pixel size (nothing scaled), read and translated by the pipeline as the page on show is
(`Pipeline.page_on_show`: a spread's next page unit read beside while the one before is translated, the lines sent to
the translator as they are read), one after the other in the order given and again in the reverse order, and the
analysis log's numbers printed (`taslation.analysis`): per screen its time and its stages, each unit's reading, the
time from the first unit's last request to the next unit's first, the readers' calls on the processor and on the
GPU; then the summary's tables of the page units and of the watch (`analysis.unit_lines`, `analysis.watch_lines`).

    python tools/screens_read.py FOLDER --glob "p*-frame.png" --pick 12,30,7 --margins beside --engine
    python tools/screens_read.py a.png b.png --margins 0,85,0,0 --canned 300 --watch compare

NUMBERS ONLY. No reading, no translation and no file's name is printed or kept by the tool: a screen is named by its
place in the list and the first number in its file's name; the program's log goes to the tool's own state folder
(made in the computer's temporary folder unless --state), which is deleted at the end unless --keep-state; there is no
cache. The pictures are read by the program alone, never shown.

* --margins: the capture area's margins (left,top,right,bottom), or "beside": each picture's from the measuring
  session's page file beside it (``pNNNN.json``: its analysis line's ``margins``), else the settings' default.
* the translator, one of two: --engine, TASlation's own engine as the window has it (`translate.models.engine_for`
  with the tool's state folder: llama-server started for the run by the translator's first request, on a free
  loopback port of its own, with the program and the model installed on this computer; stopped at the end by
  `llama_server.finish_all`, as TASlation's own end stops it), or --canned MS (`tools/canned_engine.py`: a canned
  server in its place that answers each line after MS ms, no model - what the readers do while a request is under
  way, without the model's work on the GPU).
* --watch compare|same|off: a thread doing the see-through window's look at the screen on show --watch-rate times a
  second while each screen is read, each time with a fresh copy of the frame as the capture makes it: "compare" -
  `seethrough.visible` of the last three screens' signs at every look; "same" - the window's own look
  (`SeeThrough._decide`: a frame of the same bytes as the one compared last is not compared again).
* --gate FILE: a lock file the tools of this computer share the GPU by (made with the tool's name and pid, waited for
  while another holds it and it is under 15 minutes old), taken before the models load and dropped at the end.
* --order given,reversed and --reps N: the list read so, each order N times (the readers' memos emptied before every
  screen, so each is read whole).
* --seed N: the translator's sampling seed for every request (`make_translator`'s *seed*; the app sends none), so that
  two runs - on two computers too - draw the same tokens where they are given the same lines. --translator-device
  cpu|gpu: the setting ``translator_device`` (auto: TASlation's judgement at the start).
* --run-out FILE: what the run had, as JSON (numbers and the program's own names; `run_record`): the translator's
  class, its model and seed, the seconds its first request took (the model's start), the server's statistics of every
  request after it (`openmantra_eval.speed_of`: tokens and tokens a second), where the readers read; with --engine the
  program's release, its command line, its backends and its lines about the processor (`openmantra_eval.launch_record`)
  and where it serves the model. tools/port_speed.py reads it.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOOLS = Path(__file__).resolve().parent
for _p in (ROOT, TOOLS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

GATE_STALE_S = 900.0
REAL_STATES = (".taslation", ".selftrans", ".cleantrans")  # the program's own state folders: never the tool's
NUMBER = re.compile(r"\d+")
BEHIND = "-behind"  # (`taslation.devmeasure.BEHIND`: a step of the work behind the reader, ``pNNNN-behind*``)


# ------------------------------------------------------------------ the screens
def number_of(path: Path) -> int:
    """The first number in *path*'s name (-1 for none)."""
    found = NUMBER.search(path.stem)
    return int(found.group()) if found else -1


def screens_of(given: list[str], glob: str, pick: list[int]) -> list[Path]:
    """The pictures of *given* (folders: their files matching *glob*, sorted by name; files as they are), those whose
    first number is in *pick* only and in its order when it is given."""
    found: list[Path] = []
    for item in given:
        path = Path(item)
        if path.is_dir():
            found.extend(sorted(p for p in path.glob(glob) if p.is_file()))
        elif path.is_file():
            found.append(path)
        else:
            raise SystemExit(f"no such folder or picture: the {len(found) + 1}. given")
    if pick:
        by = {}
        for p in found:
            by.setdefault(number_of(p), p)
        missing = [n for n in pick if n not in by]
        if missing:
            raise SystemExit(f"no picture numbered {missing}")
        found = [by[n] for n in pick]
    if not found:
        raise SystemExit("no pictures")
    return found


def margins_beside(path: Path) -> tuple[int, int, int, int] | None:
    """The margins the measuring session's page file beside *path* holds (``<stem up to its first '-'>.json``; for a
    frame the work behind the reader read, ``pNNNN-behind-frame.png``, its step's ``pNNNN-behind.json``: its analysis
    line's ``margins``, four numbers), None where there is none. Nothing else of the file is used."""
    stem = path.stem
    head = stem.split("-")[0]
    if stem.startswith(head + BEHIND + "-"):
        head += BEHIND
    beside = path.with_name(head + ".json")
    try:
        data = json.loads(beside.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    got = (data.get("analysis") or {}).get("margins") if isinstance(data, dict) else None
    if isinstance(got, list) and len(got) == 4 and all(isinstance(v, (int, float)) for v in got):
        return tuple(int(v) for v in got)  # type: ignore[return-value]
    return None


def margins_arg(text: str) -> tuple[int, int, int, int] | str | None:
    if not text:
        return None
    if text == "beside":
        return "beside"
    parts = [int(v) for v in text.split(",")]
    if len(parts) != 4 or any(v < 0 for v in parts):
        raise argparse.ArgumentTypeError("left,top,right,bottom: four numbers of 0 or more")
    return tuple(parts)  # type: ignore[return-value]


# ------------------------------------------------------------------ the gate
def take_gate(gate: Path, name: str) -> None:
    said = 0.0
    while True:
        try:
            fd = os.open(str(gate), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                age = time.time() - gate.stat().st_mtime
            except FileNotFoundError:
                continue
            if age > GATE_STALE_S:
                try:
                    gate.unlink()
                except FileNotFoundError:
                    pass
                continue
            if time.monotonic() - said > 60:
                print(f"[gate] held ({age:.0f} s old): waiting", flush=True)
                said = time.monotonic()
            time.sleep(5)
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(f"{name} {time.strftime('%Y-%m-%d %H:%M:%S')} pid {os.getpid()}\n")
        return


def drop_gate(gate: Path, name: str) -> None:
    try:
        text = gate.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return
    if text.startswith(name) and f"pid {os.getpid()}" in text:
        gate.unlink()


# ------------------------------------------------------------------ the watch
class Watch:
    """The see-through window's look at the screen on show, *rate* times a second on a thread of its own: a fresh copy
    of the frame (BGRA, as the capture makes it) each time, then `visible` of the last three screens' signs
    ("compare") or the window's own look (`SeeThrough._decide`, "same")."""

    def __init__(self, mode: str, rate: float) -> None:
        self.mode, self.rate = mode, rate
        self.frame: Any = None
        self.box: tuple[int, int, int, int] | None = None
        self.sets: list[Any] = []
        self.stop = threading.Event()
        self.looks = 0
        self.ms = 0.0
        self.copy_ms = 0.0
        self.thread = threading.Thread(target=self._run, name="screens-watch", daemon=True)
        self._window: Any = None

    def show(self, rgb: Any, margins: tuple[int, int, int, int]) -> None:
        """The screen *rgb* on show now, its page's sign kept among the last three."""
        import numpy as np

        from taslation import seethrough as st

        height, width = rgb.shape[:2]
        bgra = np.empty((height, width, 4), np.uint8)
        bgra[..., :3] = rgb[..., ::-1]
        bgra[..., 3] = 255
        left, top, right, bottom = margins
        area = (left, top, width - right, height - bottom)
        sign = st.page_sign(rgb, area, (area[0], area[2]))
        store = getattr(self, "_store", None) or st.SetStore()
        self._store = store
        store.put(store.serial + 1, (width, height), (), final=True, sign=sign)
        self.sets = list(store.sets)
        self.frame, self.box = bgra, (0, 0, width, height)

    def _run(self) -> None:
        import numpy as np

        from taslation import seethrough as st
        from taslation.capture import seethrough as window

        if self.mode == "same":
            self._window = window.SeeThrough()
            self._window._dpi = 96
        period = 1.0 / max(1.0, self.rate)
        while not self.stop.is_set():
            began = time.perf_counter()
            frame, box, sets = self.frame, self.box, self.sets
            if frame is not None and box is not None:
                fresh = np.array(frame, copy=True)  # (the capture's copy of each frame it is sent)
                t = time.perf_counter()
                self.copy_ms += 1000 * (t - began)
                if self._window is not None:
                    self._window._decide(sets, fresh, box)
                else:
                    st.visible(sets, fresh[box[1]:box[3], box[0]:box[2]], st.BAR_REACH, st.MARGIN,
                               least=st.STRIP_PX)
                self.ms += 1000 * (time.perf_counter() - t)
                self.looks += 1
            self.stop.wait(max(0.0, period - (time.perf_counter() - began)))

    def __enter__(self) -> "Watch":
        self.thread.start()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.stop.set()
        self.thread.join(10)


# ------------------------------------------------------------------ one screen read
def unit_row(line: dict[str, Any]) -> str:
    """One screen's numbers: its time, ocr stage, each unit's reading (start - end, ms), the readers' processor calls
    (for a request under way) and their GPU calls through a request, CPT's calls and ms, and the spread's gap from the
    first unit's last request."""
    from taslation import analysis

    units = [u for u in line.get("read_units") or [] if int(u.get("unit", -1)) >= 0]
    parts = []
    for u in units:
        readers = u.get("readers") or {}
        cpu = sum(int(r.get("cpu", 0)) for r in readers.values() if isinstance(r, dict))
        req = sum(int(r.get("cpu_translating", 0)) for r in readers.values() if isinstance(r, dict))
        through = sum(int(r.get("gpu_translating", 0)) for r in readers.values() if isinstance(r, dict))
        cpt = readers.get("cpt") or {}
        parts.append(f"u{int(u['unit'])}{'b' if u.get('beside') else ''} {float(u.get('read_start_ms', 0)):6.0f}-"
                     f"{float(u.get('read_end_ms', 0)):6.0f} ({float(u.get('read_ms', 0)):6.0f} ms, "
                     f"{int(u.get('crops', 0)):3d} crops, cpu {cpu:3d}/{req:3d} req, gpu req {through:3d}, "
                     f"cpt {int(cpt.get('calls', 0))} "
                     f"{float(cpt.get('ms', 0.0)):5.0f} ms, wait {float(u.get('wait_ms', 0.0)):4.0f})")
    outside = [u for u in line.get("read_units") or [] if int(u.get("unit", -1)) < 0]
    for u in outside:  # (the readers' calls outside any unit's reading: a unit's lines judged again as it is translated)
        readers = [r for r in (u.get("readers") or {}).values() if isinstance(r, dict)]
        parts.append(f"outside: {sum(int(r.get('calls', 0)) for r in readers)} calls, "
                     f"{sum(float(r.get('ms', 0.0)) for r in readers):5.0f} ms, wait {float(u.get('wait_ms', 0.0)):4.0f}")
    gap = analysis._spread_gap(line)
    stages = line.get("stages") or {}
    said = (f"{float(line.get('ms') or 0):7.0f} ms, ocr {float(stages.get('ocr') or 0):6.0f}, translate "
            f"{float(stages.get('translate') or 0):6.0f}; ")
    said += "; ".join(parts) if parts else "no unit read"
    if gap is not None:
        said += f"; gap {gap['gap_ms']:5.0f} ms, idle {gap['idle_ms']:5.0f} ms"
    if line.get("cached"):
        said += " (from a cache)"
    return said


def _placed(placement: Any) -> dict[str, Any] | None:
    """A reader's `ocr.place.Placement` as numbers and names (None for none)."""
    if placement is None:
        return None
    return {"device": str(getattr(placement, "device", "") or ""), "why": str(getattr(placement, "why", "") or ""),
            "room": getattr(placement, "room", None), "error": str(getattr(placement, "error", "") or "")}


# the lines of the server's log about its start kept in a run's record (`start_lines`): the backends' and Metal's (its
# library: "ggml_metal_library_init: loaded in 26.5 sec" where it compiles its shaders), the model's loading (mmap,
# buffers, the tensors), the warm-up and the threads - llama.cpp's own wording, each file's name cut to its last part
START_LINE = re.compile(r"(ggml_metal|\bMTL|\bMetal\b|load_backend|load_tensors:|\bllama_model_load:|warm(?:ing)? ?up|"
                        r"\bmmap\b|\bmlock\b|loaded in|n_threads|model loaded|listening)", re.IGNORECASE)
START_LINES_KEPT = 40
START_LINE_MOST = 240
PATHLIKE = re.compile(r"(?:[A-Za-z]:)?[\\/][^\s'\"]*[\\/]([^\s\\/'\"]+)")


def start_lines(engine: Any) -> list[str] | None:
    """The lines of the log of the server *engine* started (`START_LINE`; at the most `START_LINES_KEPT`, each cut to
    `START_LINE_MOST` characters, a path cut to its file's name), None where it keeps no log (it joined a server)."""
    log = getattr(engine, "_last_log", None)
    if log is None:
        return None
    from taslation import llama_server

    try:
        with open(log, "rb") as f:
            head = f.read(llama_server.LOG_SCAN_BYTES).decode("utf-8", "replace")
    except OSError:
        return None
    kept: list[str] = []
    for line in head.splitlines():
        if START_LINE.search(line) and len(kept) < START_LINES_KEPT:
            kept.append(PATHLIKE.sub(lambda m: m.group(1), " ".join(line.split()))[:START_LINE_MOST])
    return kept


def run_record(translator: Any, settings: Any, readers: Any, load_s: float, first_request: int,
               canned_ms: int = 0) -> dict[str, Any]:
    """What the run had (--run-out): the translator, the seconds its first request took (the model's start), the
    server's statistics of the requests after it (`openmantra_eval.speed_of`), where the readers read; for TASlation's
    own engine (not *canned_ms*) also its program's release, its launch (`openmantra_eval.launch_record`: the command
    line with the files' names alone, the sampling, the backends and the processor's lines of its log), why it cannot
    use the GPU (None while it can) and where it serves the model (``gpu_share``). No text of a page."""
    import openmantra_eval  # (tools/)

    stats = list(getattr(translator, "stats_log", None) or [])
    record: dict[str, Any] = {
        "translator": type(translator).__name__, "model": str(getattr(translator, "model", "") or ""),
        "seed": getattr(translator, "seed", None), "load_s": round(float(load_s), 2),
        "speed": openmantra_eval.speed_of(stats[first_request:]),
        "translator_device": str(getattr(settings, "translator_device", "") or "auto"),
        "readers": {"charspot_nar": _placed(getattr(readers, "placement", None)),
                    "cpt": _placed(getattr(readers, "cpt_placement", None)),
                    "third": str(getattr(readers, "third", "") or "")},
        "ocr_threads": getattr(settings, "ocr_threads", None)}
    if canned_ms:
        record["canned_ms"] = int(canned_ms)
        return record
    from taslation import llama_server

    engine = getattr(translator, "engine", None)
    record["launch"] = openmantra_eval.launch_record(translator, engine)  # (its own failures kept in it)
    started = getattr(engine, "started_s", None)
    record["started_s"] = round(float(started), 2) if isinstance(started, (int, float)) else None
    record["start_lines"] = start_lines(engine)
    try:
        record["program"] = openmantra_eval.engine_release(settings)
        record["gpu_unusable"] = llama_server.gpu_unusable()
        record["served"] = openmantra_eval._loaded(translator, translator.model)
    except Exception as e:  # noqa: BLE001 - a record, never the run's end
        record["served"] = {"error": type(e).__name__}
    return record


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("screens", nargs="+", help="folders of screen pictures, or pictures")
    ap.add_argument("--glob", default="*.png", help="a folder's pictures (default *.png)")
    ap.add_argument("--pick", default="", help="the pictures whose first number is one of these, in this order")
    ap.add_argument("--margins", type=margins_arg, default=None, metavar="L,T,R,B|beside")
    ap.add_argument("--order", default="given,reversed", help="given, reversed or both (default)")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--engine", action="store_true",
                    help="TASlation's own engine (llama-server, started for the run and stopped at its end)")
    ap.add_argument("--canned", type=int, default=0, metavar="MS",
                    help="a canned engine answering each line after MS ms (tools/canned_engine.py)")
    ap.add_argument("--ocr-runs-on", default="auto", choices=("auto", "cpu", "gpu"))
    ap.add_argument("--translator-device", default="auto", choices=("auto", "cpu", "gpu"),
                    help="the setting translator_device (auto: the judgement at the start)")
    ap.add_argument("--seed", type=int, default=None, help="the translator's sampling seed (default: none, as the app)")
    ap.add_argument("--run-out", type=Path, default=None,
                    help="what the run had (translator, its start, its requests' speed, the readers' place) as JSON")
    ap.add_argument("--models", type=Path, default=None, help="the models folder (default: TASLATION_MODELS_DIR, "
                                                              "else the program's own)")
    ap.add_argument("--watch", default="off", choices=("off", "compare", "same"))
    ap.add_argument("--watch-rate", type=float, default=40.0)
    ap.add_argument("--gate", type=Path, default=None, help="the lock file the GPU is shared by")
    ap.add_argument("--state", type=Path, default=None, help="the tool's state folder (default: a temporary one)")
    ap.add_argument("--keep-state", action="store_true", help="keep the state folder (it holds the program's log)")
    ap.add_argument("--out", type=Path, default=None, help="the analysis lines (numbers only) copied there")
    ap.add_argument("--beside-a-running-one", action="store_true",
                    help="read while another TASlation runs on this computer (a person's own window, another run of "
                         "a tool): without it the tool does not start then (exit code 3)")
    args = ap.parse_args(argv)
    if args.canned < 0 or bool(args.engine) == bool(args.canned):
        raise SystemExit("one translator: --engine (TASlation's own engine) or --canned MS")
    pick =[int(v) for v in args.pick.split(",") if v.strip()]
    screens = screens_of(args.screens, args.glob, pick)
    orders = [o.strip() for o in args.order.split(",") if o.strip()]
    if not orders or any(o not in ("given", "reversed") for o in orders):
        raise SystemExit("--order: given, reversed or both")
    state = args.state or Path(tempfile.mkdtemp(prefix="taslation-screens-"))
    home = Path.home().resolve()
    if any(state.resolve() == home / n or home / n in state.resolve().parents for n in REAL_STATES):
        raise SystemExit("the tool's state folder is never the program's own")
    import standin_viewer as sv  # (tools/: the look at what else runs)

    refused = sv.refuse_beside_running("screens_read", args.beside_a_running_one)  # (before a translator or a reader)
    if refused is not None:
        if args.state is None:
            shutil.rmtree(state, ignore_errors=True)
        return refused
    state.mkdir(parents=True, exist_ok=True)
    os.environ["TASLATION_STATE_DIR"] = str(state)
    os.environ.pop("SELFTRANS_STATE_DIR", None)
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
    root.addHandler(logging.FileHandler(state / "log.txt", encoding="utf-8"))
    root.setLevel(logging.INFO)
    logging.captureWarnings(True)
    name = f"screens_read {os.getpid()}"
    if args.gate is not None:
        take_gate(args.gate, name)
    try:
        return _run(args, screens, orders, state, name)
    finally:
        try:  # (the engine's server stopped as TASlation's own end stops it: --engine's; nothing with --canned)
            from taslation import llama_server

            llama_server.finish_all()
        except Exception:  # noqa: BLE001 - nothing of the tool's own left to stop
            pass
        if args.gate is not None:
            drop_gate(args.gate, name)
        if not args.keep_state and args.state is None:
            shutil.rmtree(state, ignore_errors=True)


def _run(args: argparse.Namespace, screens: list[Path], orders: list[str], state: Path, name: str) -> int:
    import numpy as np
    from PIL import Image

    from taslation import analysis, netguard
    from taslation.config import Settings
    from taslation.ocr import Readers
    from taslation.pipeline import Pipeline
    from taslation.translate import models
    from taslation.translate.models import make_translator

    s = Settings(ocr_runs_on=args.ocr_runs_on, **({"models_dir": args.models} if args.models else {}))
    device = getattr(args, "translator_device", "auto")
    if device in ("cpu", "gpu"):
        s.translator_device = device
    s.validate()
    default_margins = tuple(s.margins)
    canned: Any = None
    undo: Any = None
    if args.canned:  # (the canned engine in the place of the process's engine: every translator of the run uses it)
        import canned_engine

        canned = canned_engine.CannedEngine(canned_engine.CannedServer(args.canned), load_s=0.0)
        undo = canned_engine.use(canned)
    else:  # (the program and the model said missing at once, before the readers load: the start would fail on them)
        from taslation import llama_server
        from taslation.config import REPO_DIR

        if llama_server.find_engine(REPO_DIR, getattr(s, "engine_path", "") or None) is None:
            raise SystemExit("--engine: the translation program is not installed on this computer")
        wanted = models.by_id(models.wanted_name(s.translator_model, s.target_language))
        if wanted is None or models.model_file(wanted, s.models_dir) is None:
            raise SystemExit("--engine: the translation model's file is not in the models folder")
    # nothing but the engine's port on this computer (none until its server has one: `netguard.follow_port`, which
    # the engine and the canned one call at their start)
    netguard.install()
    try:
        translator = make_translator(s, seed=getattr(args, "seed", None))
        run_out = getattr(args, "run_out", None)
        if run_out is not None:
            import openmantra_eval  # (tools/: the server's statistics of every request kept, `_keep_stats`)

            openmantra_eval._keep_stats(translator)
        began = time.monotonic()
        translator.translate_page(["こんにちは"])  # (the model loaded before the first screen)
        load_s = time.monotonic() - began
        first_request = len(getattr(translator, "stats_log", None) or [])
        readers = Readers(s.models_dir, s.ocr_threads, settings=s)
        pipeline = Pipeline(s, ocr=readers, translator=translator, cache=None)
        analysis.start(state, "on")
        print(f"{len(screens)} screens; readers on {getattr(readers, 'placement', None)}; translator "
              f"{'canned ' + str(args.canned) + ' ms' if canned is not None else 'engine'}; watch {args.watch}",
              flush=True)
        watch = Watch(args.watch, args.watch_rate) if args.watch != "off" else None
        if watch is not None:
            watch.__enter__()
        lines: list[dict[str, Any]] = []
        try:
            for order in orders:
                listed = list(enumerate(screens)) if order == "given" else list(reversed(list(enumerate(screens))))
                for rep in range(max(1, args.reps)):
                    print(f"-- order {order}, round {rep + 1}", flush=True)
                    for place, path in listed:
                        rgb = np.asarray(Image.open(path).convert("RGB"))
                        margins = args.margins
                        if margins == "beside":
                            margins = margins_beside(path) or default_margins
                        elif margins is None:
                            margins = default_margins
                        pipeline.set_margins(margins)
                        pipeline._ocr_memo.clear()
                        pipeline._unanimous_memo.clear()
                        if watch is not None:
                            watch.show(rgb, margins)
                            time.sleep(0.5)  # (the screen on show a moment before it is read, as in the window)
                        before = max([int(ln.get("n") or 0) for ln in analysis.records()
                                      if ln.get("type") == "page"] or [0])
                        try:
                            with pipeline.page_on_show():
                                pipeline.process(Image.fromarray(rgb), use_cache=False, cancel=threading.Event(),
                                                 events=lambda kind, data: None, progress=lambda m: None)
                        except Exception as e:  # noqa: BLE001 - said by its class, the next screen read
                            print(f"  {place + 1:3d} #{number_of(path):5d}: failed ({type(e).__name__})", flush=True)
                            continue
                        new = [ln for ln in analysis.records()
                               if ln.get("type") == "page" and int(ln.get("n") or 0) > before]
                        if not new:
                            print(f"  {place + 1:3d} #{number_of(path):5d}: no line", flush=True)
                            continue
                        line = new[-1]
                        lines.append(line)
                        print(f"  {place + 1:3d} #{number_of(path):5d} {rgb.shape[1]}x{rgb.shape[0]} "
                              f"units {int(line.get('units') or 0)}: {unit_row(line)}", flush=True)
        finally:
            if watch is not None:
                watch.__exit__()
        if watch is not None and watch.looks:
            print(f"watch ({args.watch}): {watch.looks} looks, {watch.ms / watch.looks:.2f} ms a look, the frame's "
                  f"copy {watch.copy_ms / watch.looks:.2f} ms", flush=True)
        for said in analysis.unit_lines(lines):
            print(said)
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with open(args.out, "w", encoding="utf-8") as f:
                for line in lines:
                    f.write(json.dumps(analysis.clean(line)) + "\n")
        if run_out is not None:
            record = run_record(translator, s, readers, load_s, first_request, args.canned)
            run_out.parent.mkdir(parents=True, exist_ok=True)
            run_out.write_text(json.dumps(record, indent=1, default=str), encoding="utf-8")
        return 0
    finally:
        analysis.stop()
        if canned is not None:
            canned.finish()
            canned.server.stop()
            undo()


if __name__ == "__main__":
    raise SystemExit(main())
