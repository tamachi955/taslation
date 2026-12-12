"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: what the start's judgement of the GPU's memory by the card's capacity
(`taslation.ocr.place`) gives beside the programs of the desktop, numbers only - with the real translator working
while made-up pages are read, each plan alone, and beside a process of the tool's own that holds dummy memory on the
card, idle or computing on it.

The plans (each round a process of its own, as each start of the window is one; the plan settled before any model
loads, as the window's start settles it: `place.settle`, nothing in the program changed for it; the readers' CUDA
graphs on in A, B and L; each with its room at the peak as the judgement counts it, `place.left_at_peak`):

* ``A``: CPT, the third reader, on the processor, everything else on the GPU (the translation model, charspot and nar
  with their CUDA graphs, LaMa, the layout model) - as the judgement placed them on the owner's ordinary desktop while
  it counted other programs' memory;
* ``B``: every part on the GPU, CPT too;
* ``L``: every part on the GPU but LaMa, which erases on the processor;
* ``T``: the judgement itself, as a command settles it (what does not fit goes to the processor in the judgement's
  order, nothing asked; the window would ask where it is short) - on the 6 GB card, B.

What the judgement would have done is said beside each round (``today``), and what everything on the GPU leaves by
its count (``counted_left``, ``counted_short``).

``--pages art`` reads spreads of lettering over drawn and toned art (noise blotches, hair, white-stroked lettering on
the drawing: `art_page`), where LaMa erases several windows a spread, instead of the layouts' plain pages; ``--tall``
puts the spreads on a screen of 3840 x 2160 and counts LaMa at its tall figure (`place.LAMA_TALL_MIB`), as on such a
screen.

A round (``--rounds``, in the order given: ``A``, ``B``, ``B@400`` - B beside a process holding 400 MiB of dummy
memory on the card, idle -, ``B@400c`` - the same process computing on its memory all the while, as a game or another
model would): no translation program runs before it (the round before stopped its own, and TASlation's starts with
its process), the filler started and its memory written, then the round's process: the judgement's facts and the
plan, the translation program started for the model as the window's start starts it (TASlation's own engine,
`translate.models.engine_for` and `launch_for`: llama.cpp's server on a free loopback port with a key of its own,
started by the translator's first request, which is the model's load: llama-server loads its model as it starts),
the readers and the page models loaded where the plan has them, a made-up spread read first (not counted: CUDA
graphs, kernels), then ``--spreads`` made-up two-page spreads read and translated as the window reads the page on show
(`Pipeline.page_on_show`: the next unit read beside, lines sent as read), ``PAUSE_S`` between them; then the probe:
the sample pages' text boxes (tests/fixtures) read by each reader alone, then again while the translator answers
lines back to back on a thread (as docs/DEVELOPMENT.md's 2026-11-28 measurement); then the translation program
stopped as a command's end stops it (`llama_server.finish_all`) - which is how the model is let go between two rounds:
llama-server has no unload, its process holds its model until it ends. What the program was started with goes into
the round (``engine``: its start, its launch's setup, the buffers its log names: below).

The pages are made up (tools/audit_render.py's layouts L01.. and tools/make_sample_page.py's page for the spread read
first: drawn, invented lines of no book), each spread two pages of 1240 x 1754 scaled into a browser-like screen of
1920 x 1032 (tools/book_screens.py's), its bar trimmed by the margins. Nothing of a page, a reading or a translation
is printed or kept: the readers' calls (ms, device, whether a request was under way), the requests (ms to the first
event of the answer, the server's counters as the client gives them, `llama_http.Answer.stats` in Ollama's keys and
units: prompt and answer tokens and ms, the prompt's tokens computed and those taken from the server's cache - the
prompt's count is the whole prompt, both together -; no load time, which llama-server's answers do not carry: the
load is the program's start, before the first request), each spread's first lettered line and its time, its units'
reading.

While the rounds run, the card's memory by NVIDIA's driver library every `CARD_S` s (used, free, the GPU's
utilisation; `taslation.devices` reads the same) and Windows' per-process GPU memory every second (the performance
counters ``\\GPU Process Memory(*)\\Dedicated Usage`` and ``Shared Usage``, read by PowerShell's Get-Counter), each
process summed into a role by its name (``dwm`` the window manager, ``shell`` explorer, ``browser`` a browser's
processes, ``ours:engine`` the translation program a round started - a llama-server under the tool -, ``ours:python``
the round's process, ``ours:other`` any other process under the tool, ``filler``, ``engine:other`` a llama-server that
is not the tool's, ``ollama`` an Ollama running on the computer - a program of the person's own, never asked anything
and never stopped -, ``others`` the rest): what the card held before each round, its peak during the pages (the least
free memory) and what each role held then, dedicated and shared. A process that was there before the tool started is
never one of the tool's (`CardWatch`: a process of the tool's given the number of a parent long gone - the desktop's
own processes have such parents - would otherwise take that parent's children into its tree: on 2026-11-30 the window
manager's memory was counted as the round's and then as the server's).

``--loads N`` (after the rounds, or alone with ``--rounds ""``): the translation program started N times for the model
as the window starts it (the translator's `warm_up`, the app's options: `Engine.serve`), stopped between (as a
command's end stops it): the card's used memory before, its highest during the start (every `LOAD_S`), after it, and
after three requests - the method of `place.KNOWN_TRANSLATORS` -, the start's seconds, and the buffers the program's
own log names on the GPU (`log_buffers`: the CUDA device's model, KV cache and compute buffers of
``<state>/engine.log``, summed; None when it names none, a start on the processor). The latter is NOT the figure
Ollama's /api/ps gave before 2.0.0 (its size of the model loaded, as Ollama counted it: 1,955 MiB for PLaMo): that
server is gone, and a figure measured with it cannot be compared with these.

The translation program: TASlation's own engine (`translate.models.engine_for`, one per process and state folder),
started by the translator as the window's and the commands' translators start it - the program installed with
TASlation (``<program folder>\\engine``), on a free loopback port of the system's choosing with a random key, the
network guard following its port (`taslation.netguard.follow_port`; nothing else on the network) - and stopped by
`llama_server.finish_all` at the end of each round's process and of the tool; one a round left running (a round ended
at its time limit never ran its stop) is stopped by the tool after that round (`stop_left`: the servers the engine's
record in the tool's own state folder names, nothing else). An Ollama on the computer is never asked anything, nor
stopped. The state folder is a temporary one, deleted at the end (the engine's record and log in it). The tool
does not start beside a running TASlation (`standin_viewer.refuse_beside_running`, before any GPU work, and again
before each round: it stops where one has started).

    python tools/gpu_room_bench.py --rounds A,B,A,B,A,B --out <scratch>/ab.json
    python tools/gpu_room_bench.py --rounds B@0,B@200,B@400,B@600,B@800,B@1000,B@1200,B@400c
    python tools/gpu_room_bench.py --rounds "" --loads 3
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

ROOT = Path(__file__).resolve().parent.parent
TOOLS = Path(__file__).resolve().parent
for _p in (ROOT, TOOLS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

TOOL = "gpu_room_bench.py"
CARD_S = 0.2  # the card's memory looked at so often
LOAD_S = 0.01  # ... while the translation program starts and loads its model (`--loads`)
PAUSE_S = 3.0  # between two spreads (the reader at a page)
SETTLE_S = 4.0  # after the translation program was stopped and the filler wrote its memory, before a round
ENGINE_NAME = "llama-server"  # the translation program's process name (`llama_server.EXE_NAME` without .exe)
# A buffer the translation program's log names on a CUDA device (llama.cpp's loader and context: "CUDA0 model buffer
# size =  1585.24 MiB", "CUDA0 KV buffer size = ...", "CUDA0 compute buffer size = ..."; the host's own, "CUDA_Host"
# and "CPU", are not the card's). The words are llama.cpp's log lines as they read in its source, not measured on the
# pinned release: a log that names none gives None.
LOG_BUFFER = re.compile(r"(?<![\w])CUDA\d+\s+(?P<kind>\w+)\s+buffer size\s*=\s*(?P<mib>\d+(?:\.\d+)?)\s*MiB")
SPREADS = 6
FILL_BLOCK_MIB = 32  # the filler's memory in tensors of this size, each written (resident)
CHILD_TIMEOUT_S = 1200.0
BROWSERS = ("chrome", "msedge", "firefox", "brave", "opera", "vivaldi")
NO_CUDA = 2
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW
MiB = 1024 * 1024
ROUND = re.compile(r"^(?P<plan>[ABLT])(?:@(?P<fill>\d+)(?P<compute>c?))?$")


# ------------------------------------------------------------------ pure parts
@dataclass(frozen=True)
class Round:
    """A round: its *plan* ("A", "B" or "T"), the MiB of dummy memory a process of the tool holds beside it (*fill*,
    0: none) and whether that process computes on it (*compute*)."""

    plan: str
    fill: int = 0
    compute: bool = False

    @property
    def name(self) -> str:
        return self.plan + (f"@{self.fill}{'c' if self.compute else ''}" if self.fill or self.compute else "")


def parse_rounds(text: str) -> list[Round]:
    """``A,B,L,B@400,B@400c,T@400c`` -> the rounds; "" none. A computing filler needs memory to compute on."""
    out = []
    for token in (t.strip() for t in text.split(",")):
        if not token:
            continue
        found = ROUND.match(token)
        if found is None:
            raise ValueError(f"a round is A, B, L or T, with @MIB for a filler and c for one computing: {token!r}")
        fill, compute = int(found.group("fill") or 0), bool(found.group("compute"))
        if compute and fill <= 0:
            raise ValueError(f"a computing filler holds some memory: {token!r}")
        out.append(Round(found.group("plan"), fill, compute))
    return out


def stats(values: Iterable[float]) -> dict[str, float] | None:
    """n, median, p90 (the value at 90 % of the ordered list, rounded to the nearest place), max; None for none."""
    ordered = sorted(float(v) for v in values)
    if not ordered:
        return None
    p90 = ordered[min(len(ordered) - 1, round(0.9 * (len(ordered) - 1)))]
    return {"n": len(ordered), "median": statistics.median(ordered), "p90": p90, "max": ordered[-1]}


def said(found: dict[str, float] | None, digits: int = 0) -> str:
    """median/p90 (n) of `stats`, "-" for none."""
    if not found:
        return "-"
    return f"{found['median']:.{digits}f}/{found['p90']:.{digits}f} ({found['n']})"


def role_of(pid: int, name: str, mine: set[int], child: set[int], filler: set[int]) -> str:
    """The role of the process *pid* named *name* (its executable's name without .exe) for the tables: the translation
    program a round started (a llama-server under the tool, *mine*, or under the round's process, *child*: the round's
    engine is a child of its process), the round's process, the filler, any other process under the tool, a
    llama-server that is not the tool's, an Ollama (a program of the person's own: TASlation uses none since 2.0.0),
    the window manager, the shell, a browser, or another program."""
    low = (name or "").lower()
    engine = low == ENGINE_NAME or low.startswith(ENGINE_NAME + ".")
    if engine and (pid in mine or pid in child):
        return "ours:engine"
    if pid in child:
        return "ours:python"
    if pid in filler:
        return "filler"
    if pid in mine:
        return "ours:other"
    if engine:
        return "engine:other"
    if low.startswith("ollama"):
        return "ollama"
    if low == "dwm":
        return "dwm"
    if low == "explorer":
        return "shell"
    if low in BROWSERS:
        return "browser"
    return "others"


ROLES = ("dwm", "browser", "shell", "others", "ollama", "engine:other", "ours:engine", "ours:other", "ours:python",
         "filler")


def parse_counter_lines(lines: Iterable[str]) -> list[tuple[float, dict[int, tuple[str, int, int]]]]:
    """The PowerShell sampler's output (`COUNTER_SCRIPT`): a line ``S<tab>unix ms`` starts a sample, then a line
    ``pid<tab>name<tab>dedicated bytes<tab>shared bytes`` for each process -> [(wall s, {pid: (name, dedicated MiB,
    shared MiB)})]. Lines of anything else are left out."""
    out: list[tuple[float, dict[int, tuple[str, int, int]]]] = []
    for raw in lines:
        parts = raw.rstrip("\r\n").split("\t")
        if len(parts) == 2 and parts[0] == "S":
            try:
                out.append((int(parts[1]) / 1000.0, {}))
            except ValueError:
                continue
        elif len(parts) == 4 and out:
            try:
                pid, ded, shared = int(parts[0]), int(float(parts[2])), int(float(parts[3]))
            except ValueError:
                continue
            out[-1][1][pid] = (parts[1], round(ded / MiB), round(shared / MiB))
    return out


def by_role(sample: dict[int, tuple[str, int, int]], mine: set[int], child: set[int],
            filler: set[int]) -> dict[str, tuple[int, int]]:
    """A sample's processes summed by role (`role_of`): {role: (dedicated MiB, shared MiB)}."""
    out: dict[str, list[int]] = {}
    for pid, (name, ded, shared) in sample.items():
        got = out.setdefault(role_of(pid, name, mine, child, filler), [0, 0])
        got[0] += ded
        got[1] += shared
    return {k: (v[0], v[1]) for k, v in out.items()}


def plan_of(letter: str, facts: Any, wanted: Sequence[Any]) -> Any:
    """The round's plan (`place.Plan`) for *letter* on the judgement's *facts* (the card's capacity) and needs
    *wanted*, each with its room as the judgement counts it: "A" every part but CPT on the GPU, CPT on the processor;
    "B" every part on the GPU; "L" every part but LaMa on the GPU, LaMa on the processor; the readers' graphs on in
    all three; "T" the judgement as a command makes it (`place.judge` with "processor": what does not fit goes to the
    processor, nothing asked - in the window the start would ask where it is short)."""
    from taslation.ocr import place

    if letter == "T":
        return place.judge(facts, wanted, "processor")
    parts = tuple(n.part for n in wanted)
    away = {"A": place.CPT, "B": None, "L": place.LAMA}
    if letter not in away:
        raise ValueError(letter)
    kept = [n for n in wanted if n.part != away[letter]]
    return place.Plan(tuple(n.part for n in kept), (away[letter],) if away[letter] in parts else (), 0,
                      place.left_at_peak(facts, kept), place.ROOM, (), False, True)


def plan_said(plan: Any) -> dict[str, Any]:
    return {"gpu": list(plan.gpu), "cpu": list(plan.cpu), "short": plan.short, "left": plan.left, "why": plan.why,
            "graphs": plan.graphs}


def window(rows: Sequence[tuple[float, Any]], start: float, end: float) -> list[tuple[float, Any]]:
    """The rows of (wall s, ...) from *start* to *end*."""
    return [r for r in rows if start <= r[0] <= end]


def nearest(rows: Sequence[tuple[float, Any]], t: float) -> tuple[float, Any] | None:
    return min(rows, key=lambda r: abs(r[0] - t)) if rows else None


def beside(spans: Sequence[tuple[float, float]], start: float, end: float) -> bool:
    """Whether the time from *start* to *end* meets any of *spans* ((start, end) each): a reader's call made while a
    request to the translator was under way, wherever it read (the readers' own flag counts only a GPU copy's)."""
    return any(a < end and start < b for a, b in spans)


# ------------------------------------------------------------------ the card (NVML) and the processes (counters)
class _Memory(ctypes.Structure):
    _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]


class _Utilization(ctypes.Structure):
    _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]


class Card:
    """NVIDIA's driver library held open: the first GPU's (total, used, free) MiB and its utilisation (%). No CUDA."""

    def __init__(self) -> None:
        path = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "nvml.dll"
        self.lib = ctypes.WinDLL(str(path))
        if self.lib.nvmlInit_v2() != 0:
            raise OSError("NVML did not start")
        self.handle = ctypes.c_void_p()
        if self.lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(self.handle)) != 0:
            raise OSError("no first GPU")
        self._lock = threading.Lock()

    def memory(self) -> tuple[int, int, int]:
        m = _Memory()
        with self._lock:
            self.lib.nvmlDeviceGetMemoryInfo(self.handle, ctypes.byref(m))
        return int(m.total // MiB), int(m.used // MiB), int(m.free // MiB)

    def busy(self) -> int:
        u = _Utilization()
        with self._lock:
            if self.lib.nvmlDeviceGetUtilizationRates(self.handle, ctypes.byref(u)) != 0:
                return -1
        return int(u.gpu)

    def close(self) -> None:
        with self._lock:
            self.lib.nvmlShutdown()


class CardWatch(threading.Thread):
    """The card every *period* s: rows (wall s, used, free, utilisation %); and the processes started under this
    one (*mine*), looked at every second (the rounds' processes and the translation program each starts among them)."""

    def __init__(self, card: Card, before: Iterable[int], period: float = CARD_S) -> None:
        super().__init__(name="gpu-room-card", daemon=True)
        self.card, self.period = card, period
        self.rows: list[tuple[float, int, int, int]] = []
        self.mine: set[int] = set()
        self.trees: dict[int, set[int]] = {}  # a process the tool started -> it and the processes under it
        # *before*: the processes there before the tool started any (this one aside; `run` takes them first): never
        # one of the tool's, nor a way into the tree of one (`tree_of`)
        self.before: set[int] = set(before) - {os.getpid()}
        self.stop = threading.Event()

    def track(self, pid: int) -> set[int]:
        """The processes of *pid*'s tree from now on (a venv's python.exe starts the interpreter as a process of its
        own): the set, filled as they are seen."""
        return self.trees.setdefault(int(pid), {int(pid)})

    def tree_of(self, root: int, table: Iterable[tuple[int, int]]) -> set[int]:
        """*root* and the processes under it in *table* ((process, parent) pairs) that were not there before the tool
        started (`before`): Windows gives a process the number of one that ended, and a process of the desktop's whose
        parent ended long ago names that number as its parent - without this, a process of the tool's given it would
        take the desktop's process and its children into its tree."""
        import standin_viewer as sv

        return sv.process_tree(root, [(pid, parent) for pid, parent in table if pid not in self.before])

    def run(self) -> None:
        import standin_viewer as sv

        looked = 0.0
        while not self.stop.is_set():
            _total, used, free = self.card.memory()
            self.rows.append((time.time(), used, free, self.card.busy()))
            if time.monotonic() - looked > 1.0:
                try:
                    table = sv.processes()
                    self.mine |= self.tree_of(os.getpid(), table)
                    for root, tree in list(self.trees.items()):
                        tree |= self.tree_of(root, table)
                except Exception:  # noqa: BLE001 - looked at again in a second
                    pass
                looked = time.monotonic()
            self.stop.wait(self.period)


# Windows' per-process GPU memory every second: one sample a block, a process a line (its name looked up once). A
# wildcard counter path is expanded once a call, so a process started after it would never be counted: the counters
# are asked again every COUNTER_BLOCK samples.
COUNTER_BLOCK = 3
COUNTER_SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
$names = @{}
while ($true) {
  Get-Counter -Counter '\GPU Process Memory(*)\Dedicated Usage','\GPU Process Memory(*)\Shared Usage' -SampleInterval 1 -MaxSamples BLOCK | ForEach-Object {
    $rows = @{}
    foreach ($s in $_.CounterSamples) {
      if ($s.InstanceName -notmatch '^pid_(\d+)_') { continue }
      $p = [int]$matches[1]
      if (-not $rows.ContainsKey($p)) { $rows[$p] = @(0.0, 0.0) }
      if ($s.Path -like '*dedicated usage') { $rows[$p][0] += $s.CookedValue } else { $rows[$p][1] += $s.CookedValue }
    }
    $out = "S`t" + [DateTimeOffset]::Now.ToUnixTimeMilliseconds()
    foreach ($p in $rows.Keys) {
      if (-not $names.ContainsKey($p)) { $n = (Get-Process -Id $p).ProcessName; if (-not $n) { $n = '?' }; $names[$p] = $n }
      $out += "`n" + $p + "`t" + $names[$p] + "`t" + [long]$rows[$p][0] + "`t" + [long]$rows[$p][1]
    }
    [Console]::Out.WriteLine($out)
    [Console]::Out.Flush()
  }
}
""".replace("BLOCK", str(COUNTER_BLOCK))


class ProcessWatch:
    """`COUNTER_SCRIPT` running in a PowerShell of its own (no window), its samples parsed as they come."""

    def __init__(self) -> None:
        self.proc = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", COUNTER_SCRIPT],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                     creationflags=NO_WINDOW, text=True, encoding="utf-8", errors="replace")
        self.lines: list[str] = []
        self.thread = threading.Thread(target=self._read, name="gpu-room-counters", daemon=True)
        self.thread.start()

    def _read(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.lines.append(line)

    def samples(self) -> list[tuple[float, dict[int, tuple[str, int, int]]]]:
        return parse_counter_lines(list(self.lines))

    def close(self) -> None:
        try:
            self.proc.terminate()
            self.proc.wait(10)
        except Exception:  # noqa: BLE001 - a PowerShell of the tool's own, nothing else
            pass


# ------------------------------------------------------------------ the translation program (TASlation's own engine)
def log_buffers(text: str) -> dict[str, float] | None:
    """The buffers the translation program's log *text* names on a CUDA device (`LOG_BUFFER`), in MiB, summed by kind
    ("model", "kv", "compute", any other kind by its own name in lower case) and in all ("total"); None when it names
    none (a start on the processor, or a log of other words). Read from the program's own log: not the size Ollama's
    /api/ps gave before 2.0.0, and not comparable with it (the module's docstring)."""
    out: dict[str, float] = {}
    for found in LOG_BUFFER.finditer(text or ""):
        kind = found.group("kind").lower()
        out[kind] = out.get(kind, 0.0) + float(found.group("mib"))
    if not out:
        return None
    rounded = {k: round(v, 1) for k, v in sorted(out.items())}
    rounded["total"] = round(sum(out.values()), 1)
    return rounded


def engine_log(engine: Any, state: Path) -> Path:
    """The log of the translation program *engine* (a `llama_server.Engine`) started last: the one it names, else
    `llama_server.LOG_FILE` in the state folder *state* (made anew at each start; the round's state folder is its
    own, so no other TASlation's server writes there)."""
    from taslation import llama_server

    named = getattr(engine, "_last_log", None)
    return Path(named) if named else Path(state) / llama_server.LOG_FILE


def engine_log_buffers(log: Path) -> dict[str, float] | None:
    """`log_buffers` of the translation program's log *log*; None without one. Nothing of the log is kept but the
    sums."""
    try:
        text = Path(log).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return log_buffers(text)


def engine_facts(translator: Any, state: Path) -> dict[str, Any]:
    """What the translation program serving *translator* was started with, read once it serves it: the seconds from
    its launch to its first answer (`Engine.started_s`), its launch's setup (`EngineSetup`: the model, the context,
    the KV cache's type, the window and RAM caches, the GPU asked for and whether its log said it found none), the GPU
    found unusable in this process (`llama_server.gpu_unusable`, its reason) and the buffers its log names on the card
    (`engine_log_buffers`). No key, no address."""
    from taslation import llama_server

    engine = getattr(translator, "engine", None)
    if engine is None:
        return {"start_s": None, "setup": None, "gpu_unusable": llama_server.gpu_unusable(), "log_buffers_mib": None}
    setup = engine.setup()
    started = engine.started_s
    return {"start_s": None if started is None else round(float(started), 2),
            "setup": setup.to_record() if setup is not None else None,
            "gpu_unusable": llama_server.gpu_unusable(),
            "log_buffers_mib": engine_log_buffers(engine_log(engine, state))}


def buffers_said(found: dict[str, float] | None) -> str:
    """The buffers `log_buffers` found, in a line: their total and each kind; said as read from the log."""
    if not found:
        return "none named in its log"
    parts = ", ".join(f"{k} {v:g}" for k, v in found.items() if k != "total")
    return f"{found.get('total', 0):g} MiB on the card by its log ({parts})"


def engine_said(e: dict[str, Any]) -> str:
    """The translation program of a round or a load (`engine_facts`, with ``stopped``: what its stop said), in a
    line, numbers and settings only."""
    setup = e.get("setup") or {}
    where = "?" if not setup else ("GPU" if setup.get("gpu") and not setup.get("gpu_missing") else "processor")
    out = (f"started in {e.get('start_s')} s, {setup.get('model_id', '?')} on the {where}, context {setup.get('ctx')}, "
           f"KV cache {setup.get('kv_cache')}; buffers {buffers_said(e.get('log_buffers_mib'))}")
    if e.get("gpu_unusable"):
        out += f"; the GPU found unusable: {e['gpu_unusable']}"
    if e.get("stopped") is not None:
        out += f"; at the end: {' / '.join(e['stopped']) or 'nothing to stop'}"
    return out


NO_PROGRAM = ("no translation program found (llama-server.exe in the program folder's engine folder, or the one the "
              "setting engine_path names): install it first")


def program_of(translator: Any) -> dict[str, Any]:
    """What the rounds' translation program will be, *translator*'s engine and launch (nothing started, nothing asked):
    its model, where it runs, its context and caches; ``missing``: why it cannot start ("" when it can) - no
    llama-server.exe found (`llama_server.find_engine`: `NO_PROGRAM`), or the model's file not there."""
    engine, launch = getattr(translator, "engine", None), getattr(translator, "launch", None)
    missing = ""
    if engine is None or engine.exe is None or not Path(engine.exe).is_file():
        missing = NO_PROGRAM
    elif launch is None or not Path(launch.model).is_file():
        missing = f"the translation model {getattr(translator, 'model', '?')} is not installed"
    return {"model": getattr(translator, "model", None), "gpu": bool(getattr(launch, "gpu", False)),
            "ctx": getattr(launch, "ctx", None), "kv_cache": getattr(launch, "kv_cache", None),
            "full_window": getattr(launch, "full_window", None),
            "cache_ram_mib": getattr(launch, "cache_ram_mib", None), "missing": missing}


def request_row(kind: str, phase: str, ms: float, first_ms: float | None, answer: Any) -> dict[str, Any]:
    """A request to the translation program as the tables count it: *kind* ("completion", "chat" or "warm": the
    client's method), the *phase* it went out in, its whole time and the time to the first event of its answer (None
    for an answer in one piece), and the server's counters as the client gives them (*answer*: a
    `llama_http.Answer`, whose ``stats`` keep Ollama's keys and units, nanoseconds - but its ``prompt_eval_count`` is
    the whole prompt, the tokens taken from the cache with those computed -; ``cached`` the prompt's tokens the server
    took from its cache, ``computed`` those it computed: ``prompt_ms`` is their time)."""
    stats_ = dict(getattr(answer, "stats", None) or {})

    def ms_of(key: str) -> float:
        try:
            return round(float(stats_.get(key) or 0) / 1e6, 1)
        except (TypeError, ValueError):
            return 0.0

    return {"t": time.time(), "phase": phase, "kind": kind, "ms": round(ms, 1),
            "first_ms": None if first_ms is None else round(first_ms, 1),
            "prompt_n": stats_.get("prompt_eval_count"), "prompt_ms": ms_of("prompt_eval_duration"),
            "eval_n": stats_.get("eval_count"), "eval_ms": ms_of("eval_duration"),
            "cached_n": getattr(answer, "cached", None), "computed_n": getattr(answer, "computed", None)}


CLIENT_REQUESTS = (("complete", "completion"), ("chat", "chat"), ("warm", "warm"))  # (the client's method, the kind)


def count_requests(client: Any, phase: Callable[[], str], requests: list[dict[str, Any]],
                   failed: list[dict[str, Any]]) -> None:
    """Every request of *client* (the translator's `llama_http.Client`: its raw completion, its chat and the warming
    steps, `CLIENT_REQUESTS`) counted into *requests* (`request_row`) as it ends, or into *failed* (the phase, the
    exception's class name, its ms) as it raises - a request asked once more on a new connection, or after the
    program was started again, is one request here. The first event of a streamed answer is seen where the client
    reads it (its stream reader's ``event``, per thread). The client's own methods on this instance alone are
    replaced; nothing of a prompt or an answer is kept."""
    local = threading.local()
    once = client._stream_once

    def streamed_once(path: str, payload: dict[str, Any], reader: Any, *a: Any, **kw: Any) -> Any:
        event = reader.event

        def seen(kind: str, data: str) -> None:
            if getattr(local, "first", None) is None:
                local.first = time.perf_counter()
            event(kind, data)

        reader.event = seen
        return once(path, payload, reader, *a, **kw)

    client._stream_once = streamed_once
    for name, kind in CLIENT_REQUESTS:
        original = getattr(client, name)

        def call(*a: Any, _original: Callable[..., Any] = original, _kind: str = kind, **kw: Any) -> Any:
            began = time.perf_counter()
            local.first = None
            try:
                answer = _original(*a, **kw)
            except BaseException as e:
                failed.append({"t": time.time(), "phase": phase(), "kind": _kind, "why": type(e).__name__,
                               "ms": round(1000 * (time.perf_counter() - began), 1)})
                raise
            first = getattr(local, "first", None)
            requests.append(request_row(_kind, phase(), 1000 * (time.perf_counter() - began),
                                        None if first is None else 1000 * (first - began), answer))
            return answer

        setattr(client, name, call)


# ------------------------------------------------------------------ the pages (made up)
PAGES = ("plain", "art")
TALL = (3840, 2160)  # (`--tall`) a screen taller than place.LAMA_SCREEN_PX, as a 4K one
ART_SEED = 3000
# (`art_page`) the lettering set on the drawing: (where in which panel, size, columns, weight, white stroke px)
ART_LETTERING = (("tr", 300, 320, 36, 6, 800, 4), ("tl", 260, 330, 34, 6, 800, 4), ("bt", 230, 330, 40, 6, 800, 4),
                 ("bt", 760, 405, 180, 4, 900, 9))
ART_BIG = "ふざけるなやめろ逃げろ"  # (the largest: its window on a 3840 x 2160 screen past LaMa's largest on the GPU)


def art_page(k: int, font_path: str) -> Any:
    """Made-up page *k* whose lettering lies on the drawing, where the erase model fills it in (`artwork.ArtEraser`):
    tools/audit_render.py's three panels filled with a drawing of no repeat (blotches of grey, strands of hair over
    them: neither a flat or shaded ground, which is painted, nor a tone or hatching, painted from its repeats), invented
    lines in a white stroke on it (`ART_LETTERING`, the largest of `ART_BIG`), and one ordinary bubble. Its RGB image."""
    import numpy as np
    from PIL import Image

    import audit_render as ar

    p = ar.Drawn(ART_SEED + k, font_path)
    panels = dict(zip(("tr", "tl", "bt"), p.frame3(art=False)))
    lines = list(ar.LINES)
    p.rng.shuffle(lines)
    noise = np.random.RandomState(ART_SEED + k)
    page = np.asarray(p.img).astype(np.float32)
    for x0, y0, x1, y1 in panels.values():
        w, h = int(x1 - x0) - 12, int(y1 - y0) - 12
        low = noise.uniform(70, 235, (max(2, h // 40), max(2, w // 40))).astype(np.float32)
        page[int(y0) + 6:int(y0) + 6 + h, int(x0) + 6:int(x0) + 6 + w] = np.asarray(
            Image.fromarray(low).resize((w, h), Image.BICUBIC), np.float32).clip(0, 255)
    p.img = Image.fromarray(page.astype(np.uint8))
    p._draws()
    for i, (x0, y0, x1, y1) in enumerate(panels.values()):
        p.within(p.box_mask((x0 + 6, y0 + 6, x1 - 6, y1 - 6)),
                 lambda b=(x0, y0, x1, y1), down=bool(i % 2): p.hair((b[0] + 10, b[1] + 10, b[2] - 10, b[3] - 10), 26,
                                                                      width=2, down=down))
    for n, (panel, dx, dy, size, rows, weight, stroke) in enumerate(ART_LETTERING):
        x0, y0 = panels[panel][:2]
        text = ART_BIG if size > 100 else lines[2 * n] + lines[2 * n + 1]
        p.centred(text, x0 + dx, y0 + dy, size, rows, weight=weight, kind="onpage", case="art", stroke=stroke)
    x0, y0 = panels["tr"][:2]
    b = p.bubble(x0 + 120, y0 + 120, 90, 80)
    p.centred(lines[-1], x0 + 120, y0 + 120, 26, 4, weight=500, bubble=b, case="normal")
    return np.asarray(p.img.convert("RGB"))


def two_pages(right: Any, left: Any, tall: bool = False) -> Any:
    """A spread of two pages (RGB) on a browser-like screen: tools/book_screens.py's (1920 x 1032), or with *tall*
    one of `TALL` (the viewer's black ground, a bar of the same rows above), the pages as high as the content."""
    import numpy as np
    from PIL import Image

    import audit_render as ar
    import book_screens as bs

    if tall:
        W, H = TALL
        out = np.zeros((H, W, 3), np.uint8)
        out[:bs.BAR_ROWS] = (222, 225, 230)
        top = bs.CONTENT_TOP + 1
        height = H - top
        width = round(ar.PW * height / ar.PH)
        x0, gutter = W // 2 - width, W // 2
    else:
        out, H = bs.blank(), bs.H
        x0, gutter = bs.SPREAD[0], bs.GUTTER
        width = gutter - x0
        height = round(ar.PH * width / ar.PW)
        top = bs.CONTENT_TOP + 1
    for rgb, x in ((left, x0), (right, gutter)):
        page = Image.fromarray(rgb).resize((width, height), Image.LANCZOS)
        out[top:top + height, x:x + width] = np.asarray(page)[:H - top]
    return out


def spreads(models_dir: Path, count: int, pages: str = "plain",
            tall: bool = False) -> tuple[Any, list[Any], tuple[int, int, int, int]]:
    """(the spread read first, *count* spreads, the margins): made-up pages two by two on a browser-like screen -
    *pages* "plain" tools/audit_render.py's layouts L01.. (their lettering in bubbles, on paper, tones and gradients:
    the erase model seldom runs), "art" `art_page`'s (it runs on most of their lettering); *tall*: on a screen of
    `TALL`."""
    import audit_render

    if pages not in PAGES:
        raise SystemExit(f"--pages: one of {', '.join(PAGES)}")
    if not 1 <= count <= audit_render.LAYOUTS // 2:
        raise SystemExit(f"--spreads 1 to {audit_render.LAYOUTS // 2}")

    def made_up(name: str) -> Any:
        return audit_render.synthetic_page(name, models_dir)["rgb"]

    first = two_pages(made_up("S0"), made_up("S1"), tall)
    if pages == "art":
        font = audit_render._jp_font_path(models_dir)
        made = [two_pages(art_page(2 * k, font), art_page(2 * k + 1, font), tall) for k in range(count)]
    else:
        made = [two_pages(made_up(f"L{2 * k + 1:02d}"), made_up(f"L{2 * k + 2:02d}"), tall) for k in range(count)]
    import book_screens as bs

    return first, made, bs.BARS_ONLY


# ------------------------------------------------------------------ a round (its own process)
def child(args: argparse.Namespace) -> int:
    import logging

    state = Path(os.environ["TASLATION_STATE_DIR"])
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
    root.addHandler(logging.FileHandler(state / f"round-{os.getpid()}.log", encoding="utf-8"))
    root.setLevel(logging.INFO)
    logging.captureWarnings(True)

    from taslation import analysis, llama_server, netguard
    from taslation.config import Settings
    from taslation.ocr import place
    from taslation.translate.models import make_translator

    netguard.install()  # (loopback alone, and no port until the translation program's: its engine opens that one)
    phases: dict[str, list[float]] = {}
    phase = ["start"]

    def mark(name: str) -> None:
        phase[0] = name
        phases[name] = [time.time(), 0.0]

    def done(name: str) -> None:
        phases[name][1] = time.time()

    mark("load")
    s = Settings()
    s.validate()
    if args.tall:  # (the frames are as tall as a 4K screen's: LaMa counted at its tall figure, as there)
        place.tall_screen = lambda: True
    facts = place.gather(s)
    if facts is None:
        print("no NVIDIA GPU", file=sys.stderr)
        return NO_CUDA
    wanted = place.needs(s, cuda=True)
    today = place.judge(facts, wanted, "processor")
    plan = place.settle(plan_of(args.child, facts, wanted))
    result: dict[str, Any] = {
        "plan": plan_said(plan), "today": plan_said(today),
        "facts": {"total": facts.total},
        "needs": [[n.part, n.mib, n.extra] for n in wanted],
        "counted_left": place.left_at_peak(facts, wanted), "counted_short": place.short_by(facts, wanted),
        "margin": place.MARGIN_MIB}

    calls: list[list[Any]] = []  # [wall s, phase, reader, ms, device, a request under way]
    original_reader = analysis.reader

    def reader(name: str, seconds: float, device: str = "cpu", translating: bool = False) -> None:
        calls.append([time.time(), phase[0], name, round(1000 * seconds, 2), "gpu" if str(device).startswith("cuda")
                      else "cpu", bool(translating)])
        original_reader(name, seconds, device, translating)

    analysis.reader = reader  # (`place.DeviceModels.run` calls it by the module's name)
    from taslation.render import artwork

    windows: list[list[Any]] = []  # LaMa's windows: [wall s, phase, height, width, hole px, ms, device]
    original_fill = artwork.ArtEraser._fill

    def fill(self: Any, part: Any, hole: Any, **more: Any) -> Any:  # (*full*: an erase asked for in the editor)
        began = time.perf_counter()
        try:
            return original_fill(self, part, hole, **more)
        finally:
            device = str(getattr(getattr(self, "_model", None), "device", "cpu"))
            windows.append([time.time(), phase[0], int(part.shape[0]), int(part.shape[1]), int(hole.sum()),
                            round(1000 * (time.perf_counter() - began), 1), "gpu" if "cuda" in device else "cpu"])

    artwork.ArtEraser._fill = fill

    translator = make_translator(s)
    requests: list[dict[str, Any]] = []
    failed_requests: list[dict[str, Any]] = []  # (a request that raised: no answer, cancelled, ...)
    count_requests(translator.client, lambda: phase[0], requests, failed_requests)
    try:
        measure_round(args, s, state, result, translator, mark=mark, done=done)
    finally:
        stopped = llama_server.finish_all()  # (the round's end, whatever came: its translation program stopped)
    result.setdefault("engine", {})["stopped"] = stopped
    result.update(phases=phases, calls=calls, requests=requests, failed_requests=failed_requests, windows=windows,
                  failures={p: place.failure(p) for p in (place.READERS, place.CPT, place.LAMA, place.LAYOUT)
                            if place.failure(p)})
    Path(args.result).write_text(json.dumps(result), encoding="utf-8")
    return 0


def measure_round(args: argparse.Namespace, s: Any, state: Path, result: dict[str, Any], translator: Any, *,
                  mark: Callable[[str], None], done: Callable[[str], None]) -> None:
    """The round itself (`child`), once its translator is made and its requests counted: the translation program
    started by the translator's first request (as the window's start starts it: `engine_facts` into
    ``result["engine"]``), the page models loaded, the spreads read, the probes, their figures into *result*. The
    translation program's stop is the caller's, whatever happens here."""
    from PIL import Image

    from taslation import analysis
    from taslation.ocr import Readers, place
    from taslation.pipeline import Pipeline

    import audit_render
    import cpt_gpu_bench

    translator.translate_page(["こんにちは"])  # (the translation program started and the model loaded, as at the start)
    result["engine"] = engine_facts(translator, state)
    readers = Readers(s.models_dir, s.ocr_threads, settings=s)
    pipeline = Pipeline(s, ocr=readers, translator=translator, cache=None)
    warming = pipeline.warm_page_models()
    if warming is not None:
        warming.join()
    result["placed"] = {"readers": readers.placement.device, "cpt": readers.cpt_placement.device,
                        "lama": place.on_gpu(place.LAMA), "layout": place.on_gpu(place.LAYOUT),
                        "plain_beside": place.plain_beside_requests(), "graphs": place.graphs_on()}
    done("load")
    analysis.start(state, "on")
    first, made, margins = spreads(s.models_dir, args.spreads, args.pages, args.tall)

    def read(rgb: Any) -> dict[str, Any]:
        pipeline.set_margins(margins)
        pipeline._ocr_memo.clear()
        pipeline._unanimous_memo.clear()
        lettered: list[float] = []
        before = max([int(ln.get("n") or 0) for ln in analysis.records() if ln.get("type") == "page"] or [0])
        began = time.perf_counter()

        def events(kind: str, data: Any) -> None:
            if kind == "translated" and not lettered:
                lettered.append(time.perf_counter())

        failed = ""
        try:
            with pipeline.page_on_show():
                pipeline.process(Image.fromarray(rgb), use_cache=False, cancel=threading.Event(), events=events,
                                 progress=lambda m: None)
        except Exception as e:  # noqa: BLE001 - said by its class
            failed = type(e).__name__
        ms = 1000 * (time.perf_counter() - began)
        new = [ln for ln in analysis.records() if ln.get("type") == "page" and int(ln.get("n") or 0) > before]
        line = new[-1] if new else {}
        units = [{"unit": int(u.get("unit", -1)), "read_ms": float(u.get("read_ms") or 0.0),
                  "crops": int(u.get("crops") or 0), "beside": bool(u.get("beside"))}
                 for u in line.get("read_units") or [] if int(u.get("unit", -1)) >= 0]
        helpers = line.get("helpers") or {}  # (name -> [ms, times]: LaMa's windows and the layout model's runs)
        return {"ms": round(ms, 1), "first_ms": round(1000 * (lettered[0] - began), 1) if lettered else None,
                "units": units, "failed": failed, "lama": helpers.get("lama") or [0, 0],
                "layout": helpers.get("layout_model") or [0, 0],
                "lama_counts": {k: v for k, v in (line.get("counts") or {}).items() if k.startswith("lama.")}}

    mark("warm")
    result["warm"] = read(first)
    done("warm")
    time.sleep(PAUSE_S)
    mark("pages")
    rows = []
    for k, rgb in enumerate(made):
        rows.append(read(rgb))
        if k < len(made) - 1:
            time.sleep(PAUSE_S)
    done("pages")
    result["spreads"] = rows

    pieces = cpt_gpu_bench.crops()

    def read_all() -> None:
        for crop in pieces:
            readers.charspot.read_chars(crop)
            if readers._nar is not None:
                readers._nar.read(crop)
            if readers._cpt is not None:
                readers._cpt.read(crop)

    time.sleep(PAUSE_S)
    read_all()  # (each shape's first call, kernels and graphs, left out)
    mark("probe_alone")
    for _ in range(2):
        read_all()
    done("probe_alone")
    stop = threading.Event()

    def ask() -> None:
        k = 0
        while not stop.is_set():
            lines = [audit_render.LINES[(k + j) % len(audit_render.LINES)] for j in range(3)]
            try:
                translator.translate_page(lines, cancel=threading.Event())
            except Exception:  # noqa: BLE001 - the next lines asked
                pass
            k += 3

    asking = threading.Thread(target=ask, name="gpu-room-ask", daemon=True)
    mark("probe_requests")
    asking.start()
    time.sleep(1.0)  # (the requests under way before the reads)
    for _ in range(3):
        read_all()
    stop.set()
    asking.join(60)
    done("probe_requests")
    analysis.stop()
    try:
        import torch

        result["torch"] = {"version": torch.__version__,
                           "max_reserved_mib": round(torch.cuda.max_memory_reserved() / MiB),
                           "reserved_mib": round(torch.cuda.memory_reserved() / MiB)}
    except Exception:  # noqa: BLE001
        result["torch"] = {}


# ------------------------------------------------------------------ the filler (its own process)
def filler(args: argparse.Namespace) -> int:
    """*args.filler* MiB held on the card in written blocks; computing on them all the while with *args.compute*;
    until standard input closes."""
    import torch

    if not torch.cuda.is_available():
        print("no CUDA", flush=True)
        return NO_CUDA
    blocks = [torch.ones(FILL_BLOCK_MIB * MiB // 4, device="cuda") for _ in range(max(1, args.filler // FILL_BLOCK_MIB))]
    torch.cuda.synchronize()
    stop = threading.Event()
    threading.Thread(target=lambda: (sys.stdin.read(), stop.set()), daemon=True).start()
    print(f"ready {len(blocks) * FILL_BLOCK_MIB}", flush=True)
    while not stop.is_set():
        if args.compute:
            for b in blocks:
                b.mul_(1.0000001).add_(1e-7)
            torch.cuda.synchronize()
        else:
            stop.wait(0.5)
    return 0


def start_filler(spec: Round, env: dict[str, str]) -> subprocess.Popen:
    cmd = [sys.executable, str(Path(__file__).resolve()), "--filler", str(spec.fill)] + (
        ["--compute"] if spec.compute else [])
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                            creationflags=NO_WINDOW, text=True)
    assert proc.stdout is not None
    line = proc.stdout.readline()
    if not line.startswith("ready"):
        proc.kill()
        raise SystemExit("the filler did not start")
    return proc


def stop_filler(proc: subprocess.Popen | None) -> None:
    if proc is None:
        return
    try:
        assert proc.stdin is not None
        proc.stdin.close()
        proc.wait(30)
    except Exception:  # noqa: BLE001 - the tool's own process
        proc.kill()


# ------------------------------------------------------------------ the summary
def round_summary(spec: Round, got: dict[str, Any], card: list[tuple[float, int, int, int]],
                  samples: list[tuple[float, dict[int, tuple[str, int, int]]]], mine: set[int], child_pids: set[int],
                  filler_pids: set[int], before_t: float) -> dict[str, Any]:
    """One round's numbers: what the card held before (NVML's median over the 3 s before, the roles' last sample),
    its peak in the pages (least free; each role then, dedicated and shared, the nearest sample), each role's least
    and most dedicated and most shared over the pages, the readers' ms a call by phase, the requests, the spreads."""
    out: dict[str, Any] = {"round": spec.name, "plan": got.get("plan"), "today": got.get("today"),
                           "facts": got.get("facts"), "counted_left": got.get("counted_left"),
                           "counted_short": got.get("counted_short"), "placed": got.get("placed"),
                           "failures": got.get("failures"), "torch": got.get("torch"), "engine": got.get("engine")}
    before = window(card, before_t - 3.0, before_t)
    if before:
        out["before"] = {"used": statistics.median(r[1] for r in before), "free": statistics.median(r[2] for r in before)}
    earlier = [x for x in samples if x[0] <= before_t]
    if earlier:
        out["before_roles"] = by_role(earlier[-1][1], mine, child_pids, filler_pids)
    phases = got.get("phases") or {}
    out["phase_s"] = {k: round(v[1] - v[0], 1) for k, v in phases.items() if len(v) == 2 and v[1] >= v[0]}
    failed = got.get("failed_requests") or []
    out["failed_requests"] = {ph: sum(1 for f in failed if f.get("phase") == ph) for ph in sorted({f.get("phase")
                                                                                              for f in failed})}
    for name in ("pages", "probe_requests"):
        span = phases.get(name)
        if not span:
            continue
        rows = window(card, span[0], span[1])
        if not rows:
            continue
        peak = min(rows, key=lambda r: r[2])
        got_phase: dict[str, Any] = {"min_free": peak[2], "max_used": max(r[1] for r in rows),
                                     "busy_median": statistics.median(r[3] for r in rows)}
        near = nearest(window(samples, span[0] - 1.0, span[1] + 1.0), peak[0])
        if near is not None:
            got_phase["roles_at_peak"] = by_role(near[1], mine, child_pids, filler_pids)
        spans: dict[str, list[int]] = {}
        for _t, sample in window(samples, span[0], span[1]):
            for role, (ded, shared) in by_role(sample, mine, child_pids, filler_pids).items():
                low_high = spans.setdefault(role, [ded, ded, shared])
                low_high[0], low_high[1], low_high[2] = min(low_high[0], ded), max(low_high[1], ded), max(low_high[2],
                                                                                                          shared)
        got_phase["roles_span"] = spans
        out[name] = got_phase
    calls = got.get("calls") or []
    reqs = got.get("requests") or []
    spans = [(r["t"] - r["ms"] / 1000.0, r["t"]) for r in reqs if "t" in r]
    readers: dict[str, Any] = {}
    for ph in ("pages", "probe_alone", "probe_requests"):
        for name in ("charspot", "nar", "cpt"):
            mine_calls = [c for c in calls if c[1] == ph and c[2] == name]
            met = [beside(spans, c[0] - c[3] / 1000.0, c[0]) for c in mine_calls]
            readers[f"{ph}:{name}"] = {"all": stats(c[3] for c in mine_calls),
                                       "beside": stats(c[3] for c, m in zip(mine_calls, met) if m),
                                       "alone": stats(c[3] for c, m in zip(mine_calls, met) if not m),
                                       "devices": sorted({c[4] for c in mine_calls}),
                                       "translating": sum(1 for c in mine_calls if c[5])}
    out["readers"] = readers
    out["requests"] = {ph: {"first_ms": stats(r["first_ms"] for r in reqs if r["phase"] == ph and r["first_ms"]),
                            "prompt_ms": stats(r["prompt_ms"] for r in reqs if r["phase"] == ph),
                            "prompt_n": stats(r["prompt_n"] or 0 for r in reqs if r["phase"] == ph),
                            "cached_n": stats(r.get("cached_n") or 0 for r in reqs if r["phase"] == ph),
                            "computed_n": stats(r["computed_n"] for r in reqs
                                                if r["phase"] == ph and r.get("computed_n") is not None),
                            "ms": stats(r["ms"] for r in reqs if r["phase"] == ph),
                            "tok_s": stats(1000 * r["eval_n"] / r["eval_ms"] for r in reqs
                                           if r["phase"] == ph and r.get("eval_n") and r.get("eval_ms"))}
                       for ph in ("pages", "probe_requests")}
    rows = got.get("spreads") or []
    out["spreads"] = {"first_ms": stats(r["first_ms"] for r in rows if r.get("first_ms") is not None),
                      "ms": stats(r["ms"] for r in rows),
                      "unit0_read_ms": stats(u["read_ms"] for r in rows for u in r["units"] if u["unit"] == 0),
                      "unit1_read_ms": stats(u["read_ms"] for r in rows for u in r["units"] if u["unit"] == 1),
                      "crops": sum(u["crops"] for r in rows for u in r["units"]),
                      "lama": [round(sum(float((r.get("lama") or [0, 0])[0]) for r in rows)),
                               sum(int((r.get("lama") or [0, 0])[1]) for r in rows)],
                      "lama_spreads": sum(1 for r in rows if int((r.get("lama") or [0, 0])[1]) > 0),
                      "failed": [r["failed"] for r in rows if r.get("failed")]}
    counted: dict[str, float] = {}
    for r in rows:
        for k, v in (r.get("lama_counts") or {}).items():
            if k in ("lama.scaled", "lama.gpu_windows", "lama.cpu_windows_with_gpu") or k.startswith("lama.refused"):
                counted[k] = counted.get(k, 0) + v
    out["spreads"]["lama_counts"] = counted
    windows = [w for w in got.get("windows") or [] if w[1] == "pages"]
    out["lama_windows"] = {"n": len(windows), "ms": stats(w[5] for w in windows),
                           "largest_px": max((w[2] * w[3] for w in windows), default=0),
                           "devices": sorted({w[6] for w in windows})}
    return out


def say_round(r: dict[str, Any]) -> list[str]:
    """A round's lines, numbers only."""
    lines = [f"== {r['round']}: plan gpu {','.join((r.get('plan') or {}).get('gpu') or [])} cpu "
             f"{','.join((r.get('plan') or {}).get('cpu') or []) or '-'}, left {((r.get('plan') or {}).get('left'))}; "
             f"today's judgement: cpu {','.join((r.get('today') or {}).get('cpu') or []) or '-'}, graphs "
             f"{(r.get('today') or {}).get('graphs')}, short {(r.get('today') or {}).get('short')}; all on the GPU "
             f"counted left {r.get('counted_left')} (short {r.get('counted_short')})"]
    f = r.get("facts") or {}
    b = r.get("before") or {}
    roles = r.get("before_roles") or {}
    lines.append(f"   before: card used {b.get('used')} free {b.get('free')} (the card's capacity {f.get('total')});"
                 " roles ded/shared " + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in sorted(roles.items())))
    for ph in ("pages", "probe_requests"):
        p = r.get(ph)
        if not p:
            continue
        lines.append(f"   {ph}: min free {p['min_free']}, max used {p['max_used']}, GPU busy median "
                     f"{p['busy_median']:.0f} %; at the peak " + ", ".join(
                         f"{k} {v[0]}/{v[1]}" for k, v in sorted((p.get("roles_at_peak") or {}).items())))
        lines.append("      roles over it (ded least-most / shared most): " + ", ".join(
            f"{k} {v[0]}-{v[1]}/{v[2]}" for k, v in sorted((p.get("roles_span") or {}).items())))
    rd = r.get("readers") or {}
    for ph in ("pages", "probe_alone", "probe_requests"):
        parts = []
        for n in ("charspot", "nar", "cpt"):
            got = rd.get(f"{ph}:{n}", {})
            parts.append(f"{n} {'+'.join(got.get('devices') or []) or '-'} all {said(got.get('all'), 1)}, beside a "
                         f"request {said(got.get('beside'), 1)}, alone {said(got.get('alone'), 1)}")
        lines.append(f"   readers {ph} (ms median/p90 (n)): " + "; ".join(parts))
    e = r.get("engine") or {}
    if e:
        lines.append(f"   translation program: {engine_said(e)}")
    for ph, q in (r.get("requests") or {}).items():
        lines.append(f"   requests {ph}: first event {said(q['first_ms'])}, prompt {said(q['prompt_ms'], 1)} ms, "
                     f"prompt tokens {said(q['prompt_n'])} (computed {said(q.get('computed_n'))}, from the cache "
                     f"{said(q.get('cached_n'))}), whole {said(q['ms'])}, tokens/s {said(q['tok_s'])}")
    sp = r.get("spreads") or {}
    lines.append(f"   spreads: first lettered {said(sp.get('first_ms'))}, page {said(sp.get('ms'))}, unit 0 read "
                 f"{said(sp.get('unit0_read_ms'))}, unit 1 read {said(sp.get('unit1_read_ms'))}, crops {sp.get('crops')}"
                 f", LaMa {(sp.get('lama') or [0, 0])[1]} times {(sp.get('lama') or [0, 0])[0]} ms on "
                 f"{sp.get('lama_spreads', 0)} spreads" + (f", failed {sp.get('failed')}" if sp.get("failed") else ""))
    lw = r.get("lama_windows") or {}
    if lw.get("n"):
        lines.append(f"   LaMa's windows: {lw['n']} on {'+'.join(lw.get('devices') or [])}, ms {said(lw.get('ms'))}, "
                     f"the largest {lw.get('largest_px')} px; " + (", ".join(
                         f"{k} {v:g}" for k, v in sorted((sp.get('lama_counts') or {}).items())) or "none scaled"))
    lines.append("   phases (s): " + ", ".join(f"{k} {v}" for k, v in (r.get("phase_s") or {}).items())
                 + "; requests that failed: " + (", ".join(f"{k} {v}" for k, v in (r.get("failed_requests") or {})
                                                           .items()) or "none"))
    if r.get("failures"):
        lines.append(f"   failed on the GPU: {r['failures']}")
    return lines


# ------------------------------------------------------------------ --loads
def measure_loads(translator: Any, card: Card, count: int, state: Path) -> list[dict[str, Any]]:
    """The translation program of *translator* started *count* times as the window starts it (the translator's
    `warm_up`: `Engine.serve`, which launches it and waits for its model), stopped between (`release_now`: llama-server
    has no unload, so its stop is how the model is let go) and at the end (see the module). Each: the card's used
    memory before, its highest during the start (every `LOAD_S`), after it and after three requests; the seconds the
    start took for the translator, and for the program from its launch to its first answer; the buffers its log
    names on the card (`engine_log_buffers`: not Ollama's /api/ps size measured before 2.0.0)."""

    def used_over(n: int) -> list[int]:  # (the card's used memory n times, 0.1 s apart)
        found = []
        for _k in range(n):
            time.sleep(0.1)
            found.append(card.memory()[1])
        return found

    out = []
    try:
        for _ in range(count):
            translator.release_now()  # (nothing at the first: none served yet)
            time.sleep(SETTLE_S)
            base = used_over(20)
            peak = [0]
            stop = threading.Event()

            def watch() -> None:
                while not stop.is_set():
                    peak[0] = max(peak[0], card.memory()[1])
                    stop.wait(LOAD_S)

            thread = threading.Thread(target=watch, daemon=True)
            thread.start()
            t0 = time.monotonic()
            try:
                translator.warm_up()
            finally:
                load_s = time.monotonic() - t0
                time.sleep(2.0)
                stop.set()
                thread.join(5)
            after = used_over(20)
            facts = engine_facts(translator, state)
            for line in ("こんにちは", "ありがとう", "どこへ行くの"):
                translator.translate_page([line])
            time.sleep(1.0)
            asked = used_over(10)
            b, a = statistics.median(base), statistics.median(after)
            out.append({"base": b, "peak": peak[0], "after": a, "rise": a - b, "peak_rise": peak[0] - b,
                        "after_requests_rise": statistics.median(asked) - b, "load_s": round(load_s, 2),
                        "engine_start_s": facts["start_s"], "setup": facts["setup"],
                        "gpu_unusable": facts["gpu_unusable"], "log_buffers_mib": facts["log_buffers_mib"]})
    finally:
        translator.release_now()
    return out


def stop_left(state: Path) -> int:
    """The translation programs the rounds' processes started and left running, stopped: a round ended at its time
    limit never ran its own stop. Those the record in the tool's own state folder *state* names
    (`llama_server.RECORD_FILE`) - the folder is the tool's, so every server it names was started by the tool -, each
    only while it is still the process that started then (`llama_server.stop_server`); the record removed. How many
    were stopped. Nothing else is looked at, and an Ollama on the computer never."""
    from taslation import llama_server

    path = llama_server.record_path(state)
    if path is None:
        return 0
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    stopped = 0
    for entry in (data.get("servers") if isinstance(data, dict) else None) or []:
        if not isinstance(entry, dict):
            continue
        pid, started, exe = entry.get("pid"), entry.get("started"), entry.get("exe")
        if not llama_server.same_process(pid, started, exe if isinstance(exe, str) and exe else None):
            continue
        llama_server.stop_server(pid, started)
        stopped += 1
    try:
        path.unlink()
    except OSError:
        pass
    return stopped


# ------------------------------------------------------------------ the run
def run(args: argparse.Namespace, rounds: list[Round]) -> int:
    import standin_viewer as sv

    from taslation import llama_server, netguard
    from taslation.config import Settings
    from taslation.translate.models import make_translator

    before = [pid for pid, _parent in sv.processes()]  # (before the rounds: `CardWatch.tree_of`)
    state = Path(os.environ["TASLATION_STATE_DIR"])
    netguard.install()  # (loopback alone; the translation program's port is opened by its engine, as in the rounds)
    s = Settings()
    s.validate()
    translator = make_translator(s)  # (nothing started: what the rounds start, and the one `--loads` starts)
    program = program_of(translator)
    if program["missing"]:
        raise SystemExit(program["missing"])
    print(f"translation program: {program['model']} on the {'GPU' if program['gpu'] else 'processor'}, context "
          f"{program['ctx']}, KV cache {program['kv_cache']}, started by each round's process and stopped at its end; "
          f"rounds {','.join(r.name for r in rounds) or '-'}; {args.spreads} spreads a round, pages {args.pages}"
          f"{' on a tall screen' if args.tall else ''}", flush=True)
    card = Card()
    total = card.memory()[0]
    watch = CardWatch(card, before)
    watch.start()
    procs = ProcessWatch()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["PYTHONIOENCODING"] = "utf-8"
    summaries: list[dict[str, Any]] = []
    loads: list[dict[str, Any]] = []
    stopped = ""
    try:
        time.sleep(3.0)  # (the counters' first sample)
        for k, spec in enumerate(rounds):
            others = sv.others_running()
            if others is None or others:
                stopped = f"before round {k + 1}: another TASlation runs (or the processes could not be looked at)"
                print(stopped, flush=True)
                break
            fill = start_filler(spec, env) if spec.fill else None
            filler_pids = watch.track(fill.pid) if fill is not None else set()
            time.sleep(SETTLE_S)
            result = state / f"round-{k + 1}.json"
            cmd = [sys.executable, str(Path(__file__).resolve()), "--child", spec.plan, "--spreads", str(args.spreads),
                   "--pages", args.pages, "--result", str(result)] + (["--tall"] if args.tall else [])
            began = time.time()
            proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.PIPE, creationflags=NO_WINDOW, text=True, errors="replace")
            child_pids = watch.track(proc.pid)
            try:
                _out, err = proc.communicate(timeout=CHILD_TIMEOUT_S)
            except subprocess.TimeoutExpired:
                proc.kill()
                _out, err = proc.communicate()
            left = stop_left(state)  # (a round ended at its limit left its translation program running)
            if left:
                print(f"round {k + 1} {spec.name}: {left} translation program(s) it left running stopped", flush=True)
            stop_filler(fill)
            if proc.returncode != 0 or not result.is_file():
                tail = (err or "").strip().splitlines()[-1:] or ["?"]
                print(f"round {k + 1} {spec.name}: failed (exit {proc.returncode}; {tail[0][:200]})", flush=True)
                continue
            got = json.loads(result.read_text(encoding="utf-8"))
            time.sleep(1.5)  # (the counters' sample after the round)
            summary = round_summary(spec, got, watch.rows, procs.samples(), watch.mine, child_pids, filler_pids, began)
            summary["index"] = k + 1
            summary["round_s"] = round(time.time() - began, 1)
            summaries.append(summary)
            print(f"-- round {k + 1} of {len(rounds)} in {summary['round_s']} s", flush=True)
            for line in say_round(summary):
                print(line, flush=True)
        if args.loads:
            loads = measure_loads(translator, card, args.loads, state)
            for k, row in enumerate(loads, 1):
                print(f"load {k}: card used {row['base']:.0f} before, highest {row['peak']} during the start (+"
                      f"{row['peak_rise']:.0f}), {row['after']:.0f} after (+{row['rise']:.0f}), after three requests "
                      f"+{row['after_requests_rise']:.0f}; the start {row['load_s']} s (the program's own, launch to "
                      f"first answer: {row['engine_start_s']} s); buffers {buffers_said(row['log_buffers_mib'])}",
                      flush=True)
    finally:
        watch.stop.set()
        watch.join(5)
        procs.close()
        card.close()
        llama_server.finish_all()  # (`--loads`' translation program, if one still runs)
        stop_left(state)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({"engine": program, "total": total, "rounds": summaries, "loads": loads,
                                        "stopped": stopped, "card": watch.rows,
                                        "counters": procs.samples()}, default=str), encoding="utf-8")
    return 0 if not stopped else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rounds", default="A,B,A,B,A,B", help="A, B, B@MIB (an idle filler), B@MIBc (one computing)")
    ap.add_argument("--spreads", type=int, default=SPREADS, help=f"made-up spreads a round (default {SPREADS})")
    ap.add_argument("--pages", choices=PAGES, default="plain",
                    help="plain: tools/audit_render.py's layouts; art: lettering on the drawing (the erase model runs)")
    ap.add_argument("--tall", action="store_true", help=f"the spreads on a {TALL[0]} x {TALL[1]} screen, LaMa "
                                                        "counted at its tall figure")
    ap.add_argument("--loads", type=int, default=0, help="the translation program started (its model loaded) so many "
                                                          "times at the end, stopped between")
    ap.add_argument("--out", type=Path, default=None, help="the numbers as JSON (a scratch file)")
    ap.add_argument("--child", choices=("A", "B", "L", "T"), default=None, help=argparse.SUPPRESS)
    ap.add_argument("--result", default="", help=argparse.SUPPRESS)
    ap.add_argument("--filler", type=int, default=0, help=argparse.SUPPRESS)
    ap.add_argument("--compute", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.filler:
        return filler(args)
    if args.child:
        return child(args)
    try:
        rounds = parse_rounds(args.rounds)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    if not rounds and not args.loads:
        raise SystemExit("nothing to do: --rounds or --loads")
    import standin_viewer as sv

    refused = sv.refuse_beside_running(TOOL)  # (before any GPU work)
    if refused is not None:
        return refused
    state = Path(tempfile.mkdtemp(prefix="taslation-gpu-room-"))
    os.environ["TASLATION_STATE_DIR"] = str(state)
    os.environ.pop("SELFTRANS_STATE_DIR", None)
    try:
        return run(args, rounds)
    finally:
        shutil.rmtree(state, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
